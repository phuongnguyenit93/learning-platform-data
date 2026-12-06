# Managing Endpoint Authentication Policies, CORS, and Production Access Channels

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Security  
> **Objective:** Design secure access paths for Backstage by combining authentication, authorization, endpoint auth policies, CORS, and network ingress. This lesson explains how to classify access channels from browsers, backend plugins, CI/CD, and operators; configure CORS with exact origins; protect endpoints in the New Backend System; and deploy a production portal behind a reverse proxy/TLS.

## 1. Backstage Must Sit Within Clear Trust Boundaries

Backstage is a developer portal capable of accessing multiple internal data sources: Software Catalog, SCM, CI/CD, cloud, Kubernetes, technical documentation, and administrative systems. An authenticated user may view data or trigger actions they cannot invoke directly against each source system.

Therefore, portal security must protect all three layers:

- **Identity and privileges:** identify who the caller is, verify token validity, and check what the caller is allowed to do.
- **HTTP access paths:** which endpoints can be called from browsers, services, or external callers; which origins browsers are allowed to read responses from.
- **Production network boundaries:** permit only necessary traffic through ingress/reverse proxies, restrict backend entry points, and protect supporting services.

Backstage is designed to run in a protected environment. The project's threat model assumes external users do not have direct access to the instance. An authenticating reverse proxy, VPN, or access gateway such as AWS ALB, GCP IAP, or Cloudflare Access provides an additional protective layer.

Never treat the Sign In screen as a network boundary. Endpoints and infrastructure must be protected even before users load the portal UI.

## 2. Distinguishing Authentication, Authorization, CORS, and Network Access

Four mechanisms are frequently confused:

| Mechanism | Question answered | Example |
| --- | --- | --- |
| Authentication | Who is the caller? Are credentials valid? | OIDC sign-in, Backstage user token, service token |
| Authorization | Which actions may the caller perform on which resources? | Is the user allowed to create a production deployment? |
| CORS | Which browser origins' JavaScript may read cross-origin responses? | Portal at `https://portal.example.com` calling an API at another origin |
| Network access | Are connections allowed to a host/port/service? | Public ingress, private backend service, internal-only database |

CORS does not authenticate callers and does not replace permission policies. Requests from `curl`, server-to-server clients, or non-browser scripts are not blocked by browser CORS enforcement. Conversely, a CORS-compliant request can still receive `401` or `403` from Backstage.

Network policies/firewalls decide who can connect to the backend. Authentication and authorization decide what connected callers are permitted to do. Production requires both layers.

## 3. Understanding the New Backend System Default Authentication Policy

The Backstage New Backend System applies a default auth policy to HTTP routes: requests must carry valid Backstage credentials and by default accept user or service credentials, rejecting limited access tokens on standard routes.

This protects new backend plugins even when routers do not write manual token-checking middleware. Plugins register routes via `coreServices.httpRouter`; the framework enforces the authentication policy before requests reach handlers.

Default behavior can be disabled via configuration:

~~~yaml
backend:
  auth:
    dangerouslyDisableDefaultAuthPolicy: true
~~~

Never enable this flag in production. When disabled, unauthenticated requests can reach plugins and every plugin becomes responsible for guarding all of its routes. Disabling it also affects service-to-service tokens between plugins.

Applications using the legacy backend or unmigrated plugins may behave differently. Verify your Backstage version and actual backend model before concluding a route is protected.

## 4. Configuring Sign-In Providers and User Identities

Backstage supports multiple authentication providers such as GitHub, GitLab, Google, Microsoft, Okta, and OIDC. Providers can be used to sign in to Backstage or grant delegated access to third-party resources. Both purposes may share a provider yet operate as separate flows.

A production configuration requires:

- Selecting an enterprise provider aligned with the organization's identity provider.
- Configuring exact callback/redirect URLs matching the origin users visit.
- Using a sign-in resolver mapping provider identities to stable Backstage User entities.
- Enabling only genuinely required providers.
- Storing client secrets via environment variables/secret managers.
- Verifying User entities and memberships before relying on Catalog ownership.

Example skeleton config for the GitHub provider:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
~~~

This covers only provider configuration; install the auth backend module and configure the sign-in resolver per the provider documentation. Do not use email or display name as the sole identifier when the organization has an immutable subject/ID.

The guest provider is suitable only for local development or isolated demo environments. Disable guest in production:

~~~yaml
auth:
  providers:
    guest: null
~~~

If guest login remains enabled, multiple users share a single guest identity and ownership/permission decisions lose meaning.

## 5. Protecting Endpoints with `httpRouter` Auth Policies

Plugins register routers under `/api/<pluginId>`. Auth policies declare paths relative to the plugin's router, excluding the `/api/<pluginId>` prefix.

Example exposing only a public health endpoint:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',

  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },

      async init({ httpRouter, logger }) {
        httpRouter.use(createRouter({ logger }));

        httpRouter.addAuthPolicy({
          path: '/health',
          allow: 'unauthenticated',
        });
      },
    });
  },
});
~~~

The full endpoint is `/api/deployment/health`. All remaining routes retain the default auth policy. The `path` in `addAuthPolicy` must match the route, including placeholders such as `/:id` if present.

Expose only routes containing no sensitive data and performing no mutations. Public health checks should return minimal status such as `{"status":"ok"}`; never return environment variables, database URLs, version secrets, plugin configs, or internal info.

## 6. When to Use `user-cookie` on Endpoints

Some rare routes require browsers to fetch static resources using a cookie carrying a limited user access token. For instance, TechDocs uses cookie-based flows to serve static assets scoped to user identity.

Declare the explicit policy:

~~~typescript
httpRouter.addAuthPolicy({
  path: '/static/:id',
  allow: 'user-cookie',
});
~~~

When retrieving credentials for this route, code must allow limited access tokens:

~~~typescript
const credentials = await httpAuth.credentials(request, {
  allowLimitedAccess: true,
});
~~~

Do not enable `user-cookie` for standard business APIs. A limited token proves user identity at a restricted level; it is not a full access token. If an endpoint has no cookie-based requirement, keep the default policy requiring user/service credentials.

Cookie-based access must also evaluate `SameSite`, `Secure`, CSRF, and origins. CORS is not a CSRF defense.

## 7. Authentication Does Not Equal Business Authorization

The default auth policy confirms the caller holds a valid credential. It does not imply every user is allowed to create deployments, delete entities, or read all resources.

The Backstage Threat Model notes that authenticated internal users typically hold broad read/action access unless an organization configures the Permission Framework. When granular control is needed, enable the Permission Framework and require plugins to enforce appropriate permissions.

Example checking permissions before creating a deployment:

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

await deploymentService.create(input);
~~~

For resource-dependent rights, use resource permissions/policies to check specific Components, environments, or ownership. Never rely solely on whether a Deploy button renders on the frontend; callers can hit APIs directly.

To use the Permission Framework, enable the permission backend and install the organization's policy:

~~~yaml
permission:
  enabled: true
~~~

Enabling the framework does not automatically grant or restrict permissions in every plugin. Plugins must declare corresponding permissions, invoke the backend permission service, and combine them with organizational policy/resource rules.

Catalog's `spec.owner` identifies software responsibility, yet the field itself grants no runtime privileges. Plugins must enforce authorization using permission policies and resource data.

## 8. Backend-to-Backend and Service-to-Service Channels

Plugins running in the New Backend System include built-in service-to-service auth. When one plugin calls another using the `auth`/`httpAuth` services, Backstage automatically issues signed service tokens verified using the target plugin's public key. Standard configurations do not require sharing a single static token across all plugins.

Keep this mechanism enabled. Do not disable the default auth policy to bypass credential handling in a plugin; inject `coreServices.auth` and `coreServices.httpAuth` and pass credentials using Backstage APIs.

When a backend plugin calls another plugin on a user's behalf, the framework can carry user identity in a limited token wrapped within the caller's service token. The receiving plugin should accept limited user tokens only on endpoints needing that behavior.

Never forward a user's full token arbitrarily to an external system. Use OAuth delegated access or a dedicated credential service scoped to exact grants.

## 9. Authorizing CI/CD, Webhooks, and External Automation

External callers such as CI/CD pipelines, webhooks, or operational tools do not use internal plugin-to-plugin auth. Backstage supports `backend.auth.externalAccess` with static tokens or JWKS.

Example static token restricted strictly to the Events plugin:

~~~yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: cicd-events-publisher
        accessRestrictions:
          - plugin: events
~~~

Tokens must be long, random, stored in a secret manager, and rotated on schedule. `subject` identifies the caller inside the credentials object.

JWKS can be used when the caller issues JWTs:

~~~yaml
backend:
  auth:
    externalAccess:
      - type: jwks
        options:
          url: https://identity.example.com/.well-known/jwks.json
          issuer: https://identity.example.com
          algorithm: RS256
          audience: backstage
        accessRestrictions:
          - plugin: events
~~~

Always declare `accessRestrictions` scoped to the target plugin. Omitting this allows the access method to call every plugin. Never use a single CI/CD token holding portal-wide administrative privileges.

## 10. Classifying Production Access Channels

| Channel | Identity/credential | Rules |
| --- | --- | --- |
| User accessing UI | OIDC/SAML/OAuth sign-in and Backstage user token | Resolver maps user accurately; permissions control actions |
| Frontend calling backend plugin | Backstage token attached by Fetch API | Endpoint retains default auth; checks permissions as needed |
| Plugin calling plugin | Backstage-issued service token | Keep default service-to-service auth enabled |
| CI/CD or webhook | Static token or JWT/JWKS | `externalAccess` restricts plugin and subject |
| Health probe | Unauthenticated only if intentionally exposed | Return minimal status only |
| Operator/admin | SSO/VPN/access gateway and separate admin roles | Separate operational privileges from normal user privileges |
| Upstream API via proxy | Backstage credential and/or upstream credential | Restrict methods, headers, targets, and caller permissions |

Every channel requires an owner, credential rotation, logging, and scoped privileges. Never reuse CI/CD tokens in browsers or treat GitHub integration credentials as Backstage user identities.

~~~mermaid
flowchart LR
  User["Browser user<br/>OIDC + user token"] --> Ingress["HTTPS ingress / access gateway"]
  Ingress --> Frontend["Frontend bundle"]
  Ingress --> API["Backstage backend<br/>endpoint auth + permission"]
  CI["CI/CD webhook<br/>static token or JWKS"] --> API
  PluginA["Backend plugin A"] -->|"signed service token"| PluginB["Backend plugin B"]
  API --> Data["Database / cache / internal APIs"]
~~~

## 11. What Is CORS and When Does Backstage Need It?

CORS (Cross-Origin Resource Sharing) is a browser mechanism checking whether JavaScript from one origin may read responses from another origin.

An origin consists of scheme, host, and port. For example, these two addresses are distinct origins:

- `https://portal.example.com`
- `https://api.example.com`

Even on the same root domain, differing subdomains or ports are cross-origin. If frontend and backend are served under the same origin behind a reverse proxy, browsers do not require CORS for those requests.

CORS middleware responds with headers such as `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Credentials`. For requests requiring preflight, the browser sends `OPTIONS` ahead of the actual request to ask whether the server permits the origin, method, and headers.

CORS does not block server-to-server clients, replace firewalls, or replace authentication. A request whose response is blocked from being read by the browser may still have reached the server and triggered side effects if the API is poorly designed.

## 12. Configuring `backend.cors` for Cross-Origin Frontend and Backend

Example with frontend at `https://portal.example.com` and backend API at `https://api.example.com`:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.example.com
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
~~~

`origin` must be the exact frontend origin users open in their browser, never a URL containing a path such as `/catalog`. Use HTTPS in production.

Enable `credentials: true` only when the browser must send credentials under credentialed mode—typically cookies/sessions or HTTP authentication. If cross-origin credentials are unnecessary, do not enable it "just in case." When `credentials` is enabled, never use wildcard origin `*`; browsers require a specific origin.

The `methods` list should match HTTP methods the frontend actually invokes. CORS config is backend-level, applying to backend routes per instance configuration.

## 13. CORS for Local Development vs. Same-Origin Production

In local development, frontend and backend commonly run on separate ports:

~~~yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
~~~

This is a local development configuration. Never copy `http://localhost:3000` into production config.

A simpler production architecture uses a reverse proxy serving frontend and API under the same origin:

~~~text
Browser
  |
  | HTTPS https://portal.example.com
  v
Ingress / Reverse proxy
  |-- /, static assets ------> Frontend
  |
  |-- /api/* ----------------> Backstage backend (private service)
                                  |
                                  +--> PostgreSQL / Redis / internal APIs
~~~

In a same-origin model, the frontend calls same-origin `/api/...` and normally needs no CORS configuration. If architecture mandates separate origins, configure explicit allowlists as shown above.

## 14. CORS with Credentials: Avoid Wildcards and Origin Reflection

If a response sets `Access-Control-Allow-Credentials: true`, never return `Access-Control-Allow-Origin: *`. Browsers refuse to expose responses to JavaScript in that case. Specify exact origins instead.

Common mistakes:

- Allowing all origins when endpoints return user-specific data.
- Enabling credentials alongside wildcards.
- Setting origins with paths or trailing slashes that mismatch actual origins.
- Having both ingress and Backstage emit conflicting CORS headers.
- Adding `Access-Control-Allow-Origin` in custom middleware while forgetting preflight handling.
- Opening CORS to fix `401`/`403` errors that are actually authentication/authorization failures.
- Treating CORS as an API defense against `curl` or automation.

Designate a single layer responsible for emitting CORS headers—typically either the Backstage backend or the gateway. Avoid duplicate configuration in both places without an explicit design.

## 15. Designing Production Base URLs and Reverse Proxies

`app.baseUrl` is the URL users actually see when opening the portal. `backend.baseUrl` is the URL the frontend uses to call the backend. When using one hostname via ingress, both values share the same origin; when splitting frontend/backend, they differ.

Same-origin example:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
~~~

Ingress routes `/` to frontend and `/api/*` to backend. Backend port `7007` is open only inside the private network/service mesh; never expose it directly to the Internet just because the process binds `0.0.0.0`.

Split-origin example:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
~~~

Register auth provider callback URLs using the real public URL and ensure `app.baseUrl` matches the origin users see. If callback origins mismatch, sign-in can fail with disallowed-origin errors.

## 16. TLS, Proxy Headers, and `trustProxy`

Production should terminate TLS at a managed ingress/load balancer or reverse proxy. Enforce HTTPS for browser-facing origins and inter-component traffic per organizational network policy.

Reverse proxies commonly pass `Host`, `X-Forwarded-Proto`, and client metadata. Backstage may need `backend.trustProxy` to identify accurate client IPs for rate limiting behind a proxy:

~~~yaml
backend:
  trustProxy: true
~~~

Enable `trustProxy` only when the backend receives traffic strictly from trusted proxies and proxies overwrite forwarded headers securely. If the backend remains directly reachable from untrusted networks, clients can spoof forwarded headers and bypass IP-based rate limits or distort URL detection.

At the ingress tier, configure HSTS and security headers appropriate for the domain. Never forward unencrypted HTTP requests to production endpoints handling credentials when infrastructure allows enforcing HTTPS.

## 17. Protecting the Proxy Plugin and Upstream Credentials

The Backstage proxy plugin enables the frontend to call external APIs via the backend, especially when upstreams lack CORS support or are reachable only from internal networks. The proxy must not become an open gateway to every internal system.

Each proxy endpoint specifies `credentials`:

| Value | Behavior |
| --- | --- |
| `require` | Default; caller needs Backstage user/service credentials, which are not forwarded upstream |
| `forward` | Caller must authenticate; Backstage credentials are forwarded upstream |
| `dangerously-allow-unauthenticated` | No Backstage credentials required; target handles authentication itself |

Read-only endpoint example:

~~~yaml
proxy:
  endpoints:
    /build-status:
      target: https://ci.example.com/api/
      credentials: require
      allowedMethods: [GET]
~~~

Restrict `allowedMethods` and `allowedHeaders` to actual needs. Do not permit forwarding `Authorization` or `Cookie` unless required.

Exercise extreme caution when configuring fixed upstream headers such as service tokens. Anyone permitted to call the proxy endpoint exercises the credential attached to upstream requests. For sensitive APIs, write a backend plugin enforcing per-caller and per-resource authorization instead of injecting broad tokens into the proxy.

## 18. Content Security Policy and CORS Solve Opposite Directions

CORS controls whether browsers may read responses from other origins. Content Security Policy (CSP) controls where the Backstage page itself may load scripts, images, connections, frames, and assets from.

Backstage configures CSP under `backend.csp`, following Helmet format:

~~~yaml
backend:
  csp:
    connect-src: ["'self'", 'https://api.example.com']
    img-src: ["'self'", 'data:', 'https://assets.example.com']
    frame-src: ['https://video.example.com']
~~~

Add only required hosts. When a plugin must call a new API, explicitly add its origin to `connect-src` and verify upstream CORS too. Never loosen `script-src` with `unsafe-inline` or `unsafe-eval` to fix asset loading issues without understanding the root cause.

CSP does not replace authentication/authorization, nor does it replace backend network egress policies.

## 19. Rate Limiting and Endpoint Abuse Prevention

Backstage includes rate limiting in the HTTP router service. It can be enabled globally or tuned per plugin:

~~~yaml
backend:
  rateLimit:
    global: true
    window: 6s
    incomingRequestLimit: 100
    plugin:
      catalog:
        window: 3s
        incomingRequestLimit: 50
~~~

By default, rate-limit counters reside in memory per backend instance. When running multiple replicas and shared quotas are needed, configure a shared store such as Redis:

~~~yaml
backend:
  rateLimit:
    global: true
    store:
      type: redis
      connection: ${REDIS_URL}
~~~

Set limits based on real traffic patterns, resource-heavy APIs, and upstream capacity. Health checks, webhooks, search, and resource-creation endpoints may warrant distinct policies.

Backstage rate limiting does not replace WAFs, DDoS protection, or ingress connection limits. When behind a proxy, trust only properly configured proxies; otherwise client IPs can be spoofed.

## 20. Protecting Frontend Bundles and Public Configuration

The default auth policy protects backend routes in the New Backend System, yet frontend bundles are not automatically protected from download. Bundles contain built frontend code and static assets; never place secrets, private keys, client secrets, or tokens in frontend configuration.

If only authenticated users may download the main frontend bundle, Backstage offers a public entry point separating the sign-in bundle from the main bundle. This feature is currently Experimental and requires the app backend with corresponding configuration.

`app.publicConfig` can restrict which configuration keys are injected into the public entry point. This filters public frontend config, not a secret vault. Everything delivered to the frontend must be assumed readable by users.

## 21. Managing Secrets and Per-Environment Configuration

Separate local, staging, and production configurations. Use `app-config.production.yaml` or deployment config management so each environment receives its own URLs, providers, CORS, and databases.

Principles:

- Retrieve OAuth client secrets, static tokens, database passwords, and private keys from a secret manager/environment.
- Never commit secrets to Git, Docker images, or frontend config.
- Scope credentials to the specific plugins/upstreams they serve.
- Rotate tokens and keys on schedule with clear owners and replacement plans.
- Never log `Authorization`, cookies, OAuth codes, access tokens, or full request bodies.
- Inspect merged configs across environment files; array configs can be completely replaced by higher-precedence files.
- Run `yarn backstage-cli config:docs` to view config schemas for your exact app and installed packages.

Never reuse a local development config file in production without auditing guest login, CORS origins, databases, proxies, providers, and secrets.

## 22. Monitoring and Auditing Access Paths

Monitor at minimum:

- Rates of `401`, `403`, `429`, and `5xx` responses per plugin/route.
- Public request volume to unauthenticated endpoints.
- Auth provider callback failures and origin mismatch errors.
- CORS preflight failures by origin/method.
- Rate-limit rejections and upstream latency.
- External access token subjects, target plugins, and authorization outcomes.
- Configuration changes to auth, permissions, ingress, and proxy endpoints.

Logs should record request ID, plugin ID, route, actor/subject, status code, and duration. Never log tokens or cookies. For sensitive actions such as creating/deleting deployments, store audit events durably per retention policy.

## 23. Troubleshooting Authentication, CORS, and Production Ingress Issues

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| API returns `401` | Missing token, expired token, or route requires credentials | Check `Authorization`, auth provider, and default auth policy |
| API returns `403` | Authenticated yet denied by permission policy | Check permissions and resource rules |
| Health check returns `401` | Public auth policy missing or path mismatch | Match relative route path in `addAuthPolicy` |
| Sign-in reports disallowed origin | `app.baseUrl` mismatches browser origin | Compare scheme/host/port and callback URLs |
| Browser reports CORS error | Incorrect `backend.cors.origin` or preflight unhandled | Inspect `Origin`, `OPTIONS`, and response headers |
| CORS succeeds yet API returns `401` | CORS only allows browser reading; authentication still failed | Check credentials independently of CORS |
| Browser works locally yet fails in production | Production config retains `localhost` or wrong public URL | Inspect per-environment config and ingress routing |
| Cookies not sent cross-origin | Mismatched `credentials` mode, CORS credentials, or cookie attributes | Check request credentials, `Secure`, `SameSite`, and response headers |
| Backend sees wrong client IP | Proxy headers untrusted or `trustProxy` overly broad | Check proxy chain and `backend.trustProxy` |
| Plugin-to-plugin call returns `401` | Auth service disabled or caller skips credentials service | Check default auth policy and request construction |
| CI/CD calls unintended plugins | External access token lacks access restrictions | Constrain `accessRestrictions` per plugin |
| Proxy permits overly broad upstream access | `dangerously-allow-unauthenticated`, open methods/headers, or injected token | Tighten `credentials`, `allowedMethods`, and `allowedHeaders` |
| Frontend bundle downloads unauthenticated | Bundles are unprotected by default | Evaluate Experimental public entry point and keep secrets out of bundles |
| Rate limits vary across replicas | Counters stored in per-instance memory | Configure shared Redis store and verify proxy IP |

When diagnosing CORS, use browser DevTools to inspect `OPTIONS` requests and response headers. `curl` helps inspect headers returned by the server, yet does not simulate browser CORS enforcement.

## 24. Hands-On Exercise: Preparing Production Access Channels for DEVOPS_BACKSTAGE

### Scenario

The portal is deployed at `https://portal.example.com`. Users sign in via an enterprise IdP. CI/CD needs to send deployment events to the Events plugin. The backend runs multiple replicas behind ingress; only ingress may connect to the backend service.

### Step 1 — Configure URLs and Sign-In

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  auth:
    # Keep default auth policy; never set dangerouslyDisableDefaultAuthPolicy.
    dangerouslyDisableDefaultAuthPolicy: false

auth:
  environment: production
  providers:
    guest: null
~~~

Install and configure the enterprise provider and sign-in resolver per provider documentation. Ensure callback URLs use the exact public origin.

### Step 2 — Keep Internal Endpoints Protected

- Deployment creation endpoints require user/service credentials.
- `deployment.create` permission is enforced on the backend.
- Only `/health` is exposed unauthenticated if probes must call it from ingress/orchestrator.
- Health responses return no secrets or infrastructure details.

### Step 3 — Issue Scoped CI/CD Token

~~~yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: cicd-events-publisher
        accessRestrictions:
          - plugin: events
~~~

CI/CD sends a Bearer token to the Events endpoint. Never use this token to call Catalog, Scaffolder, or deployment APIs.

### Step 4 — Configure Ingress and CORS

In a same-origin architecture, ingress forwards `/` to frontend and `/api/*` to backend; CORS is unnecessary for same-origin browser requests. The backend service accepts connections strictly from ingress/private networks.

If frontend and backend must use separate origins, set `backend.cors.origin` to the exact frontend origin and enable `credentials` only when needed.

### Step 5 — Enable Rate Limiting and Observability

- Enable global or per-plugin rate limiting.
- Use a Redis store if shared quotas across replicas are needed.
- Enable `trustProxy` only after ingress is configured and direct backend access is blocked.
- Monitor `401`/`403`/`429`, external token subjects, and sign-in errors.
- Restart a replica and confirm service-to-service calls continue working.

### Test Matrix

| Scenario | Expected result |
| --- | --- |
| Unauthenticated browser calls deployment API | `401` |
| Authenticated user lacking permission | `403` |
| User with deployment creation permission | Succeeds |
| Probe calls `/health` | `200`, no sensitive data |
| CI/CD uses valid token on Events plugin | Authenticated |
| CI/CD token calls Catalog plugin | Rejected by access restriction |
| Origin outside CORS allowlist | Browser blocked from reading response |
| Valid origin calls API with proper credential | CORS passes; auth/permission still enforced |
| Backend replica restarts | Endpoints and service-to-service auth remain operational |
| Proxy upstream permits `GET` only | `POST`/`DELETE` blocked |
| External token rotated | Old token revoked per schedule |
| Direct public connection to backend port | Blocked by network layer |

## 25. Pre-Launch Production Checklist

- [ ] Confirm New Backend System is active and default auth policy is enabled.
- [ ] `backend.auth.dangerouslyDisableDefaultAuthPolicy: true` is not set.
- [ ] Guest provider is disabled in production.
- [ ] Sign-in provider has a resolver mapping identities accurately and stably.
- [ ] Callback URLs match the origin users visit.
- [ ] Endpoints are public only with explicit justification.
- [ ] Public health routes return minimal data.
- [ ] Sensitive endpoints verify authentication and permissions on the backend.
- [ ] `user-cookie` is used strictly for routes needing limited access.
- [ ] Plugin-to-plugin service auth remains active.
- [ ] Static/JWKS external access entries define `subject` and `accessRestrictions`.
- [ ] CORS origins specify exact scheme/host/port, never wildcards with credentials.
- [ ] Same-origin deployments do not enable unnecessary CORS.
- [ ] `app.baseUrl` and `backend.baseUrl` reflect actual production URLs.
- [ ] TLS is enabled at ingress/reverse proxy.
- [ ] Backend port is not publicly exposed directly.
- [ ] `trustProxy` is enabled only behind controlled proxies.
- [ ] Proxy endpoints constrain `credentials`, `allowedMethods`, and `allowedHeaders`.
- [ ] Broad upstream credentials are not injected into open proxies.
- [ ] CSP permits only required script/connect/image/frame sources.
- [ ] Rate limits are configured and shared across replicas as needed.
- [ ] Secrets live in secret manager/environment, never in frontend bundles.
- [ ] Experimental public entry point evaluated if bundle protection is required.
- [ ] Logs/audits capture auth, permissions, and external access.
- [ ] Tests cover `401`, `403`, CORS preflight, webhook tokens, and direct network access.

## References

- [Backstage — Authentication](https://backstage.io/docs/auth/): auth providers, sign-in identities, resolvers, and frontend identity.
- [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/): default auth policy, `addAuthPolicy`, and rate limiting.
- [Backstage — Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/): handling request credentials and limited user access.
- [Backstage — Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): plugin-to-plugin tokens, static tokens, JWKS, and access restrictions.
- [Backstage — Permissions Overview](https://backstage.io/docs/permissions/overview/): permission framework and authorization.
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/): trust model, protected environment, frontend bundles, and operator responsibilities.
- [Backstage — Deploying to Production](https://backstage.io/docs/next/golden-path/deployment/): production database, authentication, deployment, and monitoring.
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/next/deployment/k8s/): backend service, public URLs, database, and deployment config.
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/): proxy credentials, allowed methods/headers, and upstream access.
- [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/): environment config, public config, and secret substitution.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): origins, preflight, credentialed requests, and wildcard restrictions.

> **Version Note:** Examples focus on the New Backend System. Default auth policy, external access, proxy config, CSP, and rate-limit schemas depend on the Backstage release and installed packages. Run `yarn backstage-cli config:docs` to verify your application's schema; inspect the corresponding threat model and APIs before applying.

# Restricting Proxy Endpoints, URL Readers, and Permitted Destinations

## Learning Objectives

After this lesson, you will be able to:

- Explain SSRF risks when the backend accepts URLs or forwards outbound requests.
- Declare proxy endpoints with fixed upstream targets.
- Restrict HTTP methods, request headers, and credentials forwarded through the proxy.
- Understand the differences among proxy credential modes.
- Configure `backend.reading.allow` to restrict permitted hosts and paths for reading.
- Distinguish hosts belonging to configured integrations from hosts requiring an explicit allowlist.
- Protect the URL Reader from redirect chains leading to destinations outside the allowlist.
- Combine application-layer allowlists with network egress policies.
- Test the proxy and URL Reader with allowed, denied, and redirect cases.

## 1. Why Restrict Target Destinations?

The Backstage backend routinely calls external systems: Git providers, CI/CD systems, deployment services, internal documentation, or cloud provider APIs. Two common mechanisms performing these requests are:

- **Proxy backend:** enables the frontend to call external APIs through a Backstage route.
- **UrlReaderService:** enables backend plugins to read files or directory trees from URLs, typically repository content used by Catalog and TechDocs.

If the destination can be controlled by a request or user-registered data, the backend can become an intermediary for reaching internal services. This is the Server-Side Request Forgery (SSRF) risk category.

For instance, a user registers a URL pointing to a service reachable from the backend's network. If UrlReader or the proxy fetches that URL using Backstage's network privileges, the request could reach administrative APIs, database gateways, or cloud provider metadata endpoints.

In **DEVOPS_BACKSTAGE**, the proxy may serve deployment or CI/CD APIs, while UrlReader fetches `catalog-info.yaml`, TechDocs, and configuration files from SCM. Each flow requires an explicit allowlist of destinations and clear restrictions on methods, paths, and credentials.

## 2. Two Allowlist Mechanisms with Distinct Scopes

| Mechanism | Configuration | Restricts | Where used |
| --- | --- | --- | --- |
| Proxy endpoints | `proxy.endpoints` | Declared proxy routes and upstream targets | Frontend calling external APIs through Backstage |
| URL Reader | `backend.reading.allow` | Hosts and paths allowed to be read | Backend reading content from URLs |

`backend.reading.allow` is not a universal allowlist for all HTTP requests in Backstage. It controls `UrlReader`. The proxy backend maintains its own list of endpoints and targets under `proxy.endpoints`.

Do not build a generic proxy endpoint that accepts `targetUrl` from a query string or request body. Declare each specific upstream in configuration so users can call only operator-approved destinations.

~~~mermaid
flowchart TD
    USER[Developer]
    USER --> FRONT[Backstage Frontend]
    FRONT --> PROXY[Proxy Backend]
    PROXY --> P_ALLOW[Configured proxy endpoint]
    P_ALLOW --> API[Approved upstream API]
    USER --> CATALOG[Software Catalog]
    CATALOG --> URLR[UrlReaderService]
    URLR --> R_ALLOW[backend.reading.allow]
    R_ALLOW --> SCM[Approved SCM or documentation host]
    P_ALLOW -. blocked .-> INTERNAL[Internal metadata or admin endpoint]
    R_ALLOW -. blocked .-> INTERNAL
~~~

## 3. Declaring Proxy Endpoints with Fixed Targets

The Proxy plugin is configured under the root `proxy` key in `app-config.yaml`. Each key in `proxy.endpoints` creates a route under the prefix where the proxy plugin is mounted. With the default backend, routes typically take the form `/api/proxy/<endpoint>`.

Example:

~~~yaml
proxy:
  endpoints:
    /deployment-read:
      target: https://deployments-api.internal.example
      credentials: require
      allowedMethods:
        - GET
      allowedHeaders:
        - Accept
      changeOrigin: true
~~~

The frontend can call:

~~~ts
const response = await fetch('/api/proxy/deployment-read/v1/services/orders-api');
~~~

The proxy forwards the request to the declared upstream. The path suffix after the route may be forwarded according to default rewrite rules or configured `pathRewrite`.

In the example, `target` is fixed to `deployments-api.internal.example`. The frontend cannot swap the target to an arbitrary host by supplying a new URL. However, the suffix after the proxy route is still forwarded to the upstream via path rewriting. A fixed target does not automatically create a path allowlist: if the upstream exposes multiple APIs, callers could probe other paths within the exposed scope.

If only specific operations should be exposed, create dedicated endpoints per API function or implement a backend plugin that maps fixed routes to validated upstream requests. Do not rely on `allowedMethods` to restrict paths, as that property only restricts HTTP verbs. The upstream must still enforce authorization per resource and action.

### 3.1. Do Not Accept Targets from User Input

Do not design endpoints like:

~~~text
/api/proxy?target=https://some-host.example
~~~

Nor create a backend route that fetches URLs taken from query parameters, entity annotations, or Scaffolder forms without independent validation and an allowlist.

If users can choose URLs, they may attempt to reach:

- `localhost` or loopback addresses.
- Organization private network addresses.
- Cloud instance metadata endpoints.
- Kubernetes API or internal admin services.
- A valid host that redirects to a sensitive address.

Map business choices onto a fixed set of configured targets. For example, `environment=staging` and `environment=production` select strictly between two approved endpoints in configuration; never allow clients to supply arbitrary hostnames or schemes.

### 3.2. Restricting HTTP Methods

Proxy endpoints can restrict forwarded methods via `allowedMethods`:

~~~yaml
proxy:
  endpoints:
    /deployment-status:
      target: https://deployments-api.internal.example
      credentials: require
      allowedMethods:
        - GET
~~~

If the frontend only reads status, allow `GET` only. Do not enable `POST`, `PUT`, `PATCH`, or `DELETE` when the feature does not need them.

If an endpoint genuinely requires write operations, declare only the needed methods and enforce authorization at the upstream or inside a dedicated backend plugin. Allowing a method at the proxy only restricts HTTP verbs; it does not verify whether a user has permission to restart, deploy, or delete any workload.

### 3.3. Restricting Request and Response Headers

The proxy forwards a safe default set of headers. To forward additional headers, such as `Authorization`, declare them explicitly in `allowedHeaders`.

~~~yaml
proxy:
  endpoints:
    /deployment-read:
      target: https://deployments-api.internal.example
      credentials: require
      allowedMethods:
        - GET
      allowedHeaders:
        - Accept
        - Content-Type
~~~

Do not add sensitive headers to the list if the upstream does not need them:

- `Cookie`
- `X-Auth-Request-User`
- `Authorization`
- Internal reverse-proxy headers carrying identity or session info

`allowedHeaders` applies to headers sent upstream and headers returned to the frontend. Allow only headers required in both directions to avoid inadvertently forwarding authentication data or internal metadata.

## 4. Understanding Proxy Credentials Policy

Proxy endpoints have a `credentials` property with three options:

| Value | Requirement | Forwards Backstage credentials upstream? |
| --- | --- | --- |
| `require` | Caller must have user or service credentials | No |
| `forward` | Caller must have user or service credentials | Yes |
| `dangerously-allow-unauthenticated` | Does not require Backstage credentials | No, unless `Authorization` forwarding is enabled |

If omitted, the proxy defaults to `require`.

### 4.1. Prefer `require`

~~~yaml
proxy:
  endpoints:
    /build-status:
      target: https://ci.example.internal
      credentials: require
      allowedMethods:
        - GET
~~~

`require` verifies that the caller holds Backstage user or service credentials. The proxy does not send those credentials upstream. This is usually the right choice when the proxy route must be protected by Backstage authentication while the upstream uses its own authentication mechanism.

Note: `require` only checks that the request carries valid credentials. It does not replace permission policies for individual services, projects, or actions.

### 4.2. Use `forward` Only When the Upstream Understands Backstage Credentials

~~~yaml
proxy:
  endpoints:
    /backstage-aware-api:
      target: https://api.example.internal
      credentials: forward
      allowedMethods:
        - GET
~~~

`forward` requires an authenticated caller and forwards Backstage credentials upstream. Use this only when the upstream actually knows how to verify and interpret Backstage tokens.

Do not use `forward` to substitute for GitHub, GitLab, or cloud provider OAuth tokens. A Backstage token does not automatically become a token for external systems.

### 4.3. Restrict `dangerously-allow-unauthenticated`

~~~yaml
proxy:
  endpoints:
    /public-status:
      target: https://status.example.com
      credentials: dangerously-allow-unauthenticated
      allowedMethods:
        - GET
~~~

This option removes the Backstage credential requirement for the route. Use it only for truly public data with no sensitive operations and no need for user-identity protection.

If `allowedHeaders: ['Authorization']` is configured, a caller-supplied Backstage token could be forwarded upstream. Therefore, do not enable this header on unauthenticated routes without a clear reason.

**Important warning:** if `backend.auth.dangerouslyDisableDefaultAuthPolicy: true` is set, the proxy `credentials` property loses effect; the proxy behaves as if every endpoint uses `dangerously-allow-unauthenticated`. Never use this setting in production as a quick fix for authentication errors. [Proxying](https://backstage.io/docs/plugins/proxying/)

## 5. Be Careful When Injecting Secrets into Proxy Headers

The proxy supports declaring static headers from configuration:

~~~yaml
proxy:
  endpoints:
    /pagerduty:
      target: https://api.pagerduty.com
      credentials: require
      allowedMethods:
        - GET
      headers:
        Authorization: Token token=${PAGERDUTY_TOKEN}
~~~

The secret is injected into requests sent to the upstream. Anyone allowed to call this route can cause Backstage to use the injected credential to make upstream requests.

This means:

- Callers do not need to know the secret to exercise the privileges the secret represents.
- If the upstream allows write operations, users could perform them through the proxy.
- If the route forwards multiple paths, users can invoke multiple upstream functions using the same credential.

Therefore:

1. Use minimally scoped tokens.
2. Restrict methods via `allowedMethods`.
3. Expose only required upstream paths.
4. Do not use admin tokens or broadly privileged tokens.
5. Never log secrets or return them to the frontend.
6. For sensitive operations, build a dedicated backend plugin that authenticates the user, checks permissions, and maps individual actions to upstream APIs.

The Backstage Threat Model recommends avoiding injecting authentication headers into the proxy whenever possible. If still necessary, strictly minimize allowed methods and token scopes. [Threat Model — Proxy](https://backstage.io/docs/next/overview/threat-model/)

## 6. Restricting Hosts and Paths with `backend.reading.allow`

`UrlReaderService` enables backend plugins to read files or directories from URLs. Integrations such as GitHub, GitLab, and Bitbucket provide dedicated readers that can use configured integration credentials.

For hosts outside standard integration points, operators must declare entries in `backend.reading.allow`.

Example:

~~~yaml
backend:
  reading:
    allow:
      - host: git.example.internal
        paths:
          - /platform/backstage-catalog/
          - /platform/techdocs/
      - host: '*.trusted-docs.example.org'
        paths:
          - /public/
~~~

Each entry contains:

| Field | Meaning |
| --- | --- |
| `host` | Exact hostname or permitted wildcard subdomain |
| `paths` | List of permitted paths; if omitted, all paths on that host are allowed |

Wildcard hosts such as `*.trusted-docs.example.org` broaden scope to matching subdomains. Avoid broad wildcards when only a specific hostname is needed. Path restrictions narrow the area of data UrlReader can access on that host.

Example when reading only Catalog descriptors from one repository:

~~~yaml
backend:
  reading:
    allow:
      - host: git.example.internal
        paths:
          - /platform/catalog-descriptors/
~~~

Do not add `*`, entire public domains, or user-controlled domains just to make URL imports work. The allowlist is an operator trust decision: the Backstage backend is permitted to read data from these destinations on users' behalf.

## 7. Using UrlReaderService in a Backend Plugin

Backend plugins receive `UrlReader` via dependency injection:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const repositoryDocsPlugin = createBackendPlugin({
  pluginId: 'repository-docs',
  register(env) {
    env.registerInit({
      deps: {
        urlReader: coreServices.urlReader,
      },
      async init({ urlReader }) {
        const response = await urlReader.read(
          'https://git.example.internal/platform/catalog-descriptors/blob/main/catalog-info.yaml',
        );

        const content = await response.buffer();
        // Parse and process content after the reader has validated the URL.
      },
    });
  },
});
~~~

Use `coreServices.urlReader` instead of an arbitrary `fetch()` whenever a feature needs to read URL content subject to Backstage's integrations and allowlists. If implementing a custom URL reader, enforce the same level of host/path checks and equivalent safeguards.

### 7.1. URL Reader Operates in a Service Context

`UrlReader` does not automatically apply the Backstage Permission Framework or per-user access rights.

For example, a Catalog descriptor can use placeholders:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-platform
  definition:
    $text: https://git.example.internal/platform/private-api/openapi.yaml
~~~

When the Catalog processes the placeholder, the backend reads the file using the configured integration/service privileges. A user could indirectly bring that content into the Catalog even if they themselves lack read access to that repository on the Git provider.

If security policy requires each user to read only documents they personally have access to, do not rely on the UrlReader service context to enforce that control. Use resolvers or backend flows with per-user authorization, or disable/replace placeholder resolvers capable of reading data beyond the user's privileges.

## 8. Defense in Depth Against SSRF

Application allowlists are one layer of defense. For production Backstage, combine them with network and infrastructure controls.

### 8.1. Keep the Allowlist Small

- Add only hostnames genuinely needed for Catalog, TechDocs, and plugins.
- Prefer exact hostnames over multi-level wildcards.
- Restrict `paths` to specific repositories or API prefixes.
- Never allow cloud metadata endpoints or hosts containing administrative interfaces.
- Remove entries that are no longer used.

### 8.2. Control Network Egress

Network policies or egress firewalls should block Backstage from reaching sensitive addresses and ports not serving business needs:

- Loopback and link-local ranges.
- Cloud instance metadata endpoints.
- Database management ports.
- Unnecessary Kubernetes control plane or service account endpoints.
- Admin interfaces and internal control APIs.
- Private network segments outside the approved integration list.

If Backstage needs to read SCM or call internal APIs, open connections strictly to approved endpoints. Egress controls limit impact if a URL reader, plugin, or configuration is abused.

### 8.3. Beware of Redirect Chains

An initially valid URL may return an HTTP redirect to another host. Without checking every redirect destination, an attacker can exploit an allowlisted host to bounce requests to disallowed internal addresses.

On 21-01-2026, Backstage published advisory `GHSA-q2x5-4xjx-c6p9`: `FetchUrlReader` in certain versions of `@backstage/backend-defaults` automatically followed redirects, allowing redirects to bypass `backend.reading.allow`. Patched versions announced include:

| Package branch | Patched version |
| --- | --- |
| 0.12.x | 0.12.2 |
| 0.13.x | 0.13.2 |
| 0.14.x | 0.14.1 |
| 0.15.x | 0.15.0 or higher |

Backstage v1.47.0 also noted changes so `coreServices.urlReader` validates redirect chains against the allowlist. Every destination in the redirect chain must be permitted. When upgrading, check the actual resolved version of `@backstage/backend-defaults` in the lockfile and use a patched version matching the deployed release train.

While handling upgrades:

- Allowlist only organization-controlled hosts free of open redirects.
- Block egress to sensitive internal endpoints via network policy.
- Inspect redirects on permitted domains.

Do not assume an entire redirect chain is safe simply because the initial URL is in the allowlist. [GHSA-q2x5-4xjx-c6p9](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9) · [Backstage v1.47.0 Release Notes](https://backstage.io/docs/releases/v1.47.0/)

## 9. Writing a Secure Custom URL Reader

Some organizations need to read documentation from internal systems lacking a built-in integration reader. Backstage allows providing a custom `UrlReaderService` via a service factory.

A custom reader must:

1. Validate protocol, hostname, port, and path before sending requests.
2. Accept only configured or operator-controlled hosts.
3. Validate every redirect destination, not just the initial URL.
4. Reject URLs targeting loopback, metadata, or internal admin endpoints.
5. Enforce timeouts, response size limits, and error handling.
6. Never leak integration credentials to an unintended host.
7. Pair with network egress policies as an additional defense layer.

Simple predicate example for a reader serving a single hostname:

~~~ts
const predicate = (url: URL) =>
  url.protocol === 'https:' &&
  url.hostname === 'docs.example.internal' &&
  (url.port === '' || url.port === '443');
~~~

This predicate illustrates only host/protocol checking. A complete implementation still needs validation of paths, redirects, response sizes, and documentation-system-specific requirements. Do not treat a hostname predicate as a complete SSRF solution.

## 10. Testing Proxy Endpoints and URL Reader

Test actual runtime configuration and behavior, not merely that Backstage boots successfully.

| Test case | Expected result |
| --- | --- |
| Call declared proxy route with user token | Processed according to credentials policy |
| Call `require` proxy route without credentials | Rejected |
| Send method not in `allowedMethods` | Rejected by proxy |
| Send header not in allowlist | Header is not forwarded |
| Call endpoint with fixed target and valid path | Request reaches expected upstream |
| Attempt passing new target URL via query/body | Cannot alter upstream target |
| URL Reader reads permitted host and path | Succeeds |
| URL Reader reads non-allowlisted hostname | Rejected |
| URL Reader reads out-of-scope path | Rejected |
| Initial URL valid but redirects to disallowed host | Redirect is blocked |
| Catalog placeholder reads private repository | Works only within configured service/integration context |
| Network egress to metadata endpoint | Blocked by firewall/network policy |

### 10.1. Auditing Proxy Configuration

For each proxy endpoint, document:

- Public route called by the frontend.
- Upstream target and port.
- Required HTTP methods.
- Permitted request/response headers.
- Credentials policy.
- Injected secret (if any), owner, and scope.
- Person responsible for approving configuration changes.

### 10.2. Auditing URL Reader

For each allowlist entry, document:

- Hostname and owner.
- Integration or plugin using that host.
- Required path prefixes to read.
- Type of data accessible.
- Redirect behavior.
- Corresponding network egress rules.

## 11. Common Mistakes and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Proxy returns 404 | Route key does not match path called by frontend | Check `proxy.endpoints` and `/api/proxy` prefix |
| Proxy returns 401 | `credentials: require` but caller lacks Backstage credentials | Check sign-in and auth policy |
| Proxy returns 403 or method error | Method not in `allowedMethods` | Add method only if business logic truly requires it |
| Upstream does not receive `Authorization` | Header not declared in `allowedHeaders` | Allow `Authorization` only if upstream needs it and token is appropriate |
| Upstream unexpectedly receives cookies | Overly broad header forwarding or custom proxy config | Restrict `allowedHeaders`, review response headers |
| Proxy endpoint with secret can be abused | Many users can invoke the route using the injected credential | Reduce token scope, limit methods/paths, or move to a backend plugin |
| All proxy routes suddenly allow anonymous calls | `backend.auth.dangerouslyDisableDefaultAuthPolicy` is enabled | Restore default auth policy and check each endpoint |
| UrlReader reports host not allowed | Missing entry in `backend.reading.allow` or wrong hostname | Add exact host and minimal path |
| UrlReader reads too much content | Entry lacks `paths` or wildcard is too broad | Narrow host/path and remove unused entries |
| URL Reader retrieves data user lacks permission to view | Reader uses service context | Use resolver/flow with per-user authorization or disable resolver |
| Redirect leads to internal host | Unpatched dependency or custom reader skips redirect checks | Upgrade packages and validate every redirect destination |
| URL Reader still reaches private network | Relying solely on application allowlist | Add firewall or network egress policy |

## 12. Allowlist Design Workflow

1. **Identify use cases:** which APIs must the frontend call, and which repositories or docs must the backend read?
2. **Select the mechanism:** proxy for frontend-to-upstream routes; UrlReader for file/tree reads.
3. **List destinations:** record exact hostname, port, path, and upstream owner.
4. **Lock down proxy routes:** declare fixed targets and expose only required paths.
5. **Restrict proxy behavior:** choose `credentials: require`, minimal `allowedMethods`, and minimal `allowedHeaders`.
6. **Restrict URL Reader:** declare exact hosts and required path prefixes in `backend.reading.allow`.
7. **Check redirects:** ensure dependencies are patched and redirect chains obey the allowlist.
8. **Add egress controls:** block metadata, loopback, and unnecessary internal control planes.
9. **Test:** confirm valid requests succeed and out-of-scope destinations/methods/headers are rejected.
10. **Review periodically:** remove unused endpoints, secrets, and hosts.

## 13. Hands-On Exercises

### Exercise A — Restricting Proxy for a Deployment API

The frontend needs to read deployment status for a Component. The upstream API only needs `GET`.

Requirements:

1. Declare a proxy endpoint with a fixed target.
2. Allow `GET` only.
3. Allow only required request headers.
4. Use `credentials: require`.
5. Explain why the frontend must not select the upstream hostname.

### Exercise B — Distinguishing Credentials Policies

A proxy endpoint calls an internal API that may accept either a Backstage user token or a secret injected from configuration.

Requirements:

1. Compare `require`, `forward`, and `dangerously-allow-unauthenticated`.
2. Identify when an upstream can verify a Backstage token.
3. Explain the risk of injecting a broadly privileged `Authorization` header.
4. Propose method and token scope restrictions.

### Exercise C — Building a URL Reader Allowlist

The Catalog needs to read descriptors from two repositories on an internal SCM and documentation from a separate host.

Requirements:

1. Declare specific hosts in `backend.reading.allow`.
2. Restrict paths per repository or directory.
3. Explain the impact of omitting `paths`.
4. Identify why overly broad subdomain wildcards increase risk.

### Exercise D — Checking SSRF and Redirects

An allowlisted host has an endpoint redirecting to an internal IP.

Requirements:

1. Describe how a redirect chain can bypass the allowlist if the reader does not check each destination.
2. Check the version of `@backstage/backend-defaults`.
3. Identify the appropriate patch version for the active package branch.
4. Propose a network egress policy blocking metadata endpoints.

### Exercise E — Portal Security Review

A developer portal proxies to CI/CD and uses UrlReader to read TechDocs.

Requirements:

1. Inventory proxy routes, methods, headers, and credentials.
2. Inventory UrlReader hosts and paths.
3. Identify which data is read in a service context.
4. Write tests for unauthorized proxy requests, disallowed hosts, and redirects outside the allowlist.
5. Propose a schedule for reviewing and retiring unnecessary allowlist entries.

## 14. Key Takeaways

Proxy endpoints must have operator-declared upstream targets, with methods, headers, and credentials restricted by function. `credentials: require` is the right default for most routes requiring authenticated users; `forward` is strictly for upstreams that understand Backstage tokens; anonymous access and secret injection require very narrow scopes.

UrlReader requires a minimal host/path allowlist via `backend.reading.allow`. Because the reader operates in a service context, it does not automatically ensure users read only data they have permissions for on the source system. Always validate redirect chains, keep dependencies patched against SSRF, and add network egress controls to prevent access to metadata or internal endpoints.

## Official Reference Documentation

- [Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Url Reader Service](https://backstage.io/docs/backend-system/core-services/url-reader/)
- [Catalog Descriptor Format — URL allowlist](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/descriptor-format.md)
- [GHSA-q2x5-4xjx-c6p9 — URL Reader SSRF advisory](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9)
- [Backstage v1.47.0 Release Notes — Redirect validation](https://backstage.io/docs/releases/v1.47.0/)

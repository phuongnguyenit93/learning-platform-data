# Dashboard SSO and Access Control for Service Management Pages

Cloud Foundry lets users open a service instance's management page from Apps Manager or a compatible client via the **dashboard_url** field. So users do not have to create separate accounts for each provider, a service dashboard can integrate **Dashboard Single Sign-On (SSO)** with User Account and Authentication (UAA). Users sign in with their Cloud Foundry identity, while the dashboard receives a scoped OAuth token and verifies permissions on the exact service instance before displaying management functionality.

In the **SPRING_CLOUD_SERVICE_BROKER** module, the dashboard is an additional interface alongside OSB API endpoints. The broker is responsible for advertising the dashboard client in the catalog, returning the dashboard URL during provisioning, storing the required platform/instance mappings, and providing a secure management interface. The dashboard must complete the OAuth Authorization Code flow, verify read or manage permissions on the instance via Cloud Controller, and enforce those permissions across both the UI and server-side APIs.

## 1. What Is a Service Broker Dashboard?

A service instance created via the OSB API may need a web UI for operators to view status, configuration, diagnostics, or manage resources. For example:

- A PostgreSQL dashboard shows databases, storage usage, backups, connections, and failover details.
- A Redis dashboard shows memory usage, key statistics, replication, and maintenance.
- A message broker dashboard shows queues, consumers, throughput, and policies.
- A search service dashboard shows indexes, shards, query metrics, and cluster status.

Cloud Foundry does not build a custom UI for every provider itself. The broker can return a URL to a provider-operated dashboard. The platform stores this URL with the service instance and displays the link to authorized users.

Dashboard SSO reuses Cloud Foundry identities. Users open the dashboard, are redirected to UAA to sign in or reuse an existing session, and return to the dashboard with an authorization code. The dashboard exchanges the code for an access token and uses that token to ask Cloud Controller what permissions the user has on the opened instance.

Dashboard SSO is a **Cloud Foundry-specific extension**, not a mandatory OSB API field applied uniformly across all platforms. A broker can implement a dashboard URL without SSO, yet if advertising Dashboard SSO it must comply with Cloud Foundry's UAA contract and mechanisms.

## 2. Distinguishing dashboard_url and dashboard_client

The two fields serve distinct roles:

| Field | Where Published | Meaning |
|---|---|---|
| dashboard_url | Service instance provision response | Dashboard URL for a specific instance |
| dashboard_client | Service-level catalog extension | OAuth client ID, secret, and redirect URI for the dashboard to authenticate with UAA |

**dashboard_url** tells the platform which page users should open. The URL must contain enough information for the dashboard to identify the instance to manage. It is normally generated during provisioning and persisted alongside the instance.

**dashboard_client** provides OAuth client details for the dashboard. Cloud Controller reads this information when registering a broker or updating the catalog and creates/updates the corresponding UAA client. The dashboard uses that client ID and secret when exchanging an authorization code for a token.

Catalog extension example:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "dashboard_client": {
        "id": "postgresql-dashboard",
        "secret": "<dashboard-client-secret>",
        "redirect_uri": "https://dashboard.example.com"
      },
      "plans": [
        {
          "id": "plan-production",
          "name": "production",
          "description": "PostgreSQL production"
        }
      ]
    }
  ]
}
~~~

Values in the example are illustrative only. Never use dummy secrets or shared secrets in production environments.

### Dashboard Client Is a Service-Level Attribute

Cloud Foundry requires one `dashboard_client` entry per service using SSO. The client ID must be unique within a Cloud Foundry deployment. If the ID is already in use, Cloud Controller may reject broker registration or update.

Do not create a different dashboard client per instance in the catalog. One service definition declares the client used by that service's dashboard; each dashboard URL identifies the specific instance the user is opening.

## 3. Two OAuth Client Types in Cloud Foundry Configuration

When configuring Dashboard SSO, distinguish Cloud Controller's administrative client from the dashboard client declared by the broker.

| Client | Who Uses It? | Purpose |
|---|---|---|
| cc-service-dashboards | Cloud Controller | Creates, updates, and deletes UAA clients for service dashboards |
| service's dashboard_client | Dashboard application | Initiates OAuth flow and exchanges authorization code for tokens |

Cloud Controller needs a UAA client with authority to manage other clients. A Cloud Foundry deployment configuration may declare:

~~~yaml
properties:
  uaa:
    clients:
      cc-service-dashboards:
        secret: <cloud-controller-dashboard-management-secret>
        scope: openid,cloud_controller_service_permissions.read
        authorities: clients.read,clients.write,clients.admin
        authorized-grant-types: authorization_code,client_credentials
~~~

This is an example configuration in a Cloud Foundry deployment manifest; exact property names and secret management must follow the `cf-deployment`/`cf-release` version in operation.

This client enables Cloud Controller to manage the UAA clients requested by brokers. If this client or its authorities are missing, Cloud Controller cannot create/update dashboard clients and may raise warnings when registering or updating broker catalogs.

Never use the `cc-service-dashboards` secret inside the dashboard application. The dashboard uses only the client ID and secret corresponding to the service advertised in the catalog.

## 4. Overall Dashboard SSO Flow

A common flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant CF as Cloud Foundry Apps Manager
    participant D as Service Dashboard
    participant UAA as UAA
    participant CC as Cloud Controller
    participant B as Service Broker

    U->>CF: Open service instance
    CF-->>U: Display dashboard_url
    U->>D: GET dashboard_url
    D->>D: Resolve instance and platform
    D-->>U: Redirect to UAA Authorization Endpoint
    U->>UAA: Login / consent
    UAA-->>U: Redirect callback with authorization code
    U->>D: GET callback?code=...
    D->>UAA: Exchange code for token (client authentication)
    UAA-->>D: Access token + refresh token
    D->>CC: GET /v3/service_instances/{guid}/permissions
    CC-->>D: manage / read
    D-->>U: Render dashboard according to permissions
    D->>B: Read service instance data (if needed)
~~~

Steps:

1. The user opens the dashboard link from the platform.
2. The dashboard resolves the service instance and corresponding Cloud Foundry foundation.
3. The dashboard redirects the browser to the UAA Authorization Endpoint.
4. UAA authenticates the user and handles consent according to configuration.
5. UAA redirects the browser back to the callback URL with an authorization code.
6. The dashboard server exchanges the code for a token at the UAA Token Endpoint.
7. The dashboard uses the access token to call the Cloud Controller permissions endpoint.
8. The dashboard checks `manage`/`read` permissions and creates an appropriate session.
9. Every sensitive operation continues to enforce authorization on the backend.

UAA authenticates identity; Cloud Controller answers what permissions the user holds on the specific service instance. Never treat a successful OAuth login alone as sufficient to allow managing any instance.

## 5. Discovering the UAA Endpoint of the Right Cloud Foundry Foundation

A broker may be registered with multiple Cloud Foundry foundations. Each foundation may use its own UAA. The dashboard must call the exact Authorization Endpoint and Token Endpoint of the foundation that created the instance.

Cloud Controller provides this information via its info endpoint. The `authorization_endpoint` and `token_endpoint` fields in the response identify the UAA URLs.

Simplified info response example:

~~~json
{
  "name": "vcap",
  "authorization_endpoint": "https://login.cf.example.com",
  "token_endpoint": "https://uaa.cf.example.com"
}
~~~

Cloud Foundry sends the **X-Api-Info-Location** header on requests to the service broker. This header contains the info endpoint URL of the originating foundation. The service broker can persist this value alongside the platform registration or service instance so the dashboard locates the right UAA later.

Example:

~~~http
PUT /v2/service_instances/instance-guid-123?service_id=svc-postgresql&plan_id=plan-production
X-Api-Info-Location: https://api.cf-east.example.com/v2/info
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
~~~

The broker must:

- Capture the header on requests sent by the platform.
- Verify that the URL belongs to an authorized platform registration.
- Store platform identity and API info location with the instance.
- When the dashboard opens an instance, retrieve the exact stored info URL.
- Read `authorization_endpoint` and `token_endpoint` from the info response.
- Never assume all instances share a single fixed UAA.

Current Cloud Foundry documentation notes that CAPI V2 is deprecated, yet Cloud Controller still sends the `/v2/info` URL via the `X-Api-Info-Location` header; `/v2/info` continues to be served for this purpose in the documented configurations. Verify behavior on the actual Cloud Foundry version you are integrating with.

### Do Not Trust Arbitrary URLs from the Browser

If the dashboard accepts an info URL from a user-supplied query parameter or header, an attacker could trick the server into calling an internal address. That is an SSRF risk.

The dashboard should use only URLs persisted by the broker from authenticated platform requests or a governed platform registry. Validate HTTPS scheme, host allowlists, DNS/IP policies, and redirect behavior. Never allow caller-chosen URLs to trigger server-side HTTP requests.

## 6. Configuring dashboard_client in Spring Cloud Service Broker

Spring Cloud Open Service Broker provides the **DashboardClient** model in its catalog package. This model contains ID, secret, and redirect URI. `ServiceDefinition` can attach a dashboard client so the framework serializes the extension into the catalog.

Java configuration example:

~~~java
import org.springframework.cloud.servicebroker.model.catalog.DashboardClient;
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;

DashboardClient dashboardClient = DashboardClient.builder()
    .id("postgresql-dashboard")
    .secret(dashboardClientSecret)
    .redirectUri("https://dashboard.example.com")
    .build();

ServiceDefinition service = ServiceDefinition.builder()
    .id("svc-postgresql")
    .name("postgresql")
    .description("Managed PostgreSQL")
    .bindable(true)
    .dashboardClient(dashboardClient)
    .plans(plans)
    .build();
~~~

Builder and model names must match the dependency version in use. In Spring Cloud Open Service Broker 4.4.x, the catalog model includes `DashboardClient` and `ServiceDefinition` builder supports `dashboardClient(...)`.

Points to keep in mind:

- Attach a dashboard client only for services with Dashboard SSO.
- Client ID must be unique within the Cloud Foundry deployment.
- Secret must come from a secret manager or secure configuration.
- Redirect URI must point to a callback domain controlled by the dashboard.
- Never log secrets in catalog logs or request logs.
- When rotating secrets, update the catalog/broker registration per rotation procedure.

Because the catalog endpoint may be read periodically by Cloud Controller or when an operator updates the broker, keep the dashboard client stable and consistent with the active UAA configuration.

## 7. Returning dashboard_url During Provisioning

Cloud Foundry needs to know the management URL for each service instance. The broker returns the `dashboard_url` field in the provision response.

Example:

~~~json
{
  "dashboard_url": "https://dashboard.example.com/instances/opaque-instance-reference"
}
~~~

The URL must carry enough information for the dashboard to identify the resource being accessed. You can use a randomly generated opaque reference mapped in the state store to the internal instance ID. Never place passwords, access tokens, provider credentials, or sensitive information in the URL.

In Spring Cloud Open Service Broker:

~~~java
@Override
public Mono<CreateServiceInstanceResponse> createServiceInstance(
        CreateServiceInstanceRequest request) {

    return provisionService.start(request)
        .map(result -> CreateServiceInstanceResponse.builder()
            .dashboardUrl(result.dashboardUrl())
            .async(result.async())
            .operation(result.operationId())
            .build());
}
~~~

This illustrates response construction; `ProvisionService` is an application-defined domain service. The dashboard URL is derived from the persisted instance identity and platform registration.

### Must Return dashboard_url in the Initial Response

If the broker wants Cloud Foundry to display a dashboard, `dashboard_url` must be returned in the initial provision response, even when provisioning is handled asynchronously. Do not wait until the worker completes to add the URL if the platform needs to store the link from the initial request.

That does not mean the dashboard must allow managing a resource that is not ready yet. When a user opens the URL while the instance is still `PROVISIONING`, the dashboard can show an in-progress status and disable management actions until the backend is ready.

If the broker supports retrieving service instances, the retrieve response should also return the stored dashboard URL so the platform can display the link per contract. When an update changes the URL, apply OSB API update response semantics; if no new URL is returned, the platform may retain the previous value per contract.

## 8. Designing Secure Dashboard URLs

A URL might look like:

~~~text
https://dashboard.example.com/instances/7f4a9b0c2e...
~~~

The trailing segment should be an opaque identifier or signed reference with sufficient entropy. The dashboard uses it to look up the instance in the database.

Avoid constructing URLs like:

~~~text
https://dashboard.example.com/manage?tenant=tenant-a&instance=orders-db&admin=true
~~~

Query parameters can be tampered with, recorded in browser history, proxy logs, or analytics. The dashboard must never trust tenant, role, or permission flags passed in the URL.

A secure design:

1. Generate a random reference during provisioning.
2. Store the hash/reference alongside internal instance ID, platform ID, and tenant ID.
3. Return the URL containing the reference.
4. When accessed, look up the instance by reference.
5. Resolve the stored platform registration and UAA endpoint.
6. Display no sensitive data before OAuth and permission checks succeed.
7. Rate-limit reference probing and audit failed access attempts.

If using signed tokens in URLs, enforce expiration, audience, signature verification, and never embed long-lived privileges. Even so, an opaque reference looked up server-side is usually easier to revoke and avoids turning the URL into a bearer credential.

## 9. OAuth Authorization Code Grant

Cloud Foundry Dashboard SSO requires the dashboard to implement the OAuth Authorization Code Grant. UAA provides the Authorization Endpoint and Token Endpoint.

The dashboard redirects the browser to the Authorization Endpoint with key parameters:

| Parameter | Meaning |
|---|---|
| response_type | Value `code` to request an authorization code |
| client_id | ID of the registered dashboard client |
| redirect_uri | Dashboard callback URL |
| scope | Minimum permissions needed by the dashboard |
| state | Random value binding request and callback |
| client-specific context | Information needed by the dashboard to identify the instance/platform |

Conceptual URL example:

~~~text
https://login.cf.example.com/oauth/authorize
  ?response_type=code
  &client_id=postgresql-dashboard
  &redirect_uri=https%3A%2F%2Fdashboard.example.com%2Fauth%2Fcallback
  &scope=openid%20cloud_controller_service_permissions.read
  &state=RANDOM_CSRF_VALUE
~~~

This is an illustrative URL; endpoints and parameters must match the UAA deployment. The dashboard must protect the callback with `state` to prevent login CSRF and correlate the callback with the browser session that initiated the flow.

### Step 1 — Initiate Login

The user opens the dashboard URL. The dashboard generates a random `state`, saves it in a temporary session or secure cookie, and redirects the browser to the Authorization Endpoint corresponding to the instance's foundation.

### Step 2 — User Authenticates

UAA authenticates the user using the Cloud Foundry identity store or configured identity provider. If a UAA session already exists, the user may not need to re-enter credentials.

### Step 3 — Receive Authorization Code

If the user approves the requested permissions, UAA redirects back to the callback URL with an authorization code. The dashboard validates `state`, expiration, and session correlation before using the code.

### Step 4 — Exchange Code for Token

The dashboard server calls the Token Endpoint, sending the authorization code, redirect URI, and client authentication per UAA configuration. Cloud Foundry documentation describes the dashboard client authenticating with client ID/secret via HTTP Basic Authentication in the token request.

~~~http
POST /oauth/token
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fdashboard.example.com%2Fauth%2Fcallback
~~~

UAA validates the code, client, and redirect URI. If valid, UAA returns an access token and refresh token according to configuration.

### Step 5 — Establish Dashboard Session

The dashboard stores tokens in a server-side session or protected token store. The browser receives only a random session cookie, never the client secret or refresh token.

Never place access tokens in query strings, URL fragments, `localStorage`, or logs. Tokens passed via URLs can leak into browser history, `Referer` headers, or monitoring systems.

## 10. Checking Permissions on the Exact Service Instance

After login, the dashboard must verify user permissions on the specific instance via the Cloud Controller endpoint:

~~~http
GET /v3/service_instances/{service_instance_guid}/permissions
Authorization: Bearer <user-access-token>
Content-Type: application/json
~~~

Example response:

~~~json
{
  "manage": true,
  "read": true
}
~~~

Meaning of the two flags:

| Permission | Meaning |
|---|---|
| manage | User has permission to modify or manage the service instance |
| read | User has permission to view diagnostics/monitoring in read-only mode |

UAA authenticates the user and issues a token with the requested scopes. The Cloud Controller permissions endpoint determines permissions for the service instance. The dashboard must use this result to decide what UI and actions are permitted.

Never infer `manage` permission solely from roles shown in a JWT or from a successful user login. Service instance permissions can change whenever administrators update memberships or roles.

### Check on Every SSO Entry

Cloud Foundry requires the dashboard to check the permissions endpoint every time a user uses SSO to enter the service UI. Administrators can change permissions at any moment; therefore, do not rely on an indefinitely cached `allow` result.

For critical operations, the dashboard must also check permissions on the server before executing the action. Hiding a button in the UI is merely UX, not an authorization boundary.

## 11. Rendering the Dashboard According to manage and read Permissions

After receiving the permissions response:

| manage | read | Dashboard Handling |
|---|---|---|
| true | true | Allow viewing and executing supported management features |
| false | true | Render read-only dashboard only |
| true | false | Expose only actions confirmed by policy/API; do not assume diagnostics read access |
| false | false | Deny access to instance content |

The `manage=true`/`read=false` case must be handled according to platform permission semantics and product design. Never automatically promote `read` to `true` simply because `manage` is granted. If a management operation requires reading data to execute, the backend must verify appropriate permissions or use an explicitly authorized endpoint.

### Read-Only Dashboard

Users with `read` permission may view:

- Instance status.
- Metrics and health information.
- Readable event history.
- Non-sensitive configuration.
- Backup/replication status.
- Filtered diagnostic details.

Never display passwords, private keys, or binding secrets simply because a user has dashboard `read` permission. Cloud Controller `read` permission does not automatically grant permission to read all backend secrets.

### Manage Dashboard

Users with `manage` permission may be offered:

- Modifying supported configuration.
- Performing maintenance operations.
- Creating or deleting auxiliary resources.
- Triggering backups or restores if policy permits.
- Viewing required administrative details.
- Performing service-specific actions.

Every dashboard API endpoint must still authenticate the session, verify instance ownership, and check `manage` permission. Never restrict permission checks to the route rendering the HTML page.

## 12. Minimum Scopes and Least Privilege

Cloud Foundry Dashboard SSO specifies two minimum scopes:

| Scope | Purpose |
|---|---|
| openid | Grants access to basic identity information |
| cloud_controller_service_permissions.read | Allows calling the permissions endpoint to check permissions on service instances |

The dashboard may request additional scopes for extended features:

| Scope | Capability |
|---|---|
| cloud_controller.read | Read resources the user is already permitted to read |
| cloud_controller.write | Create, update, or delete resources the user is permitted to modify |

Scopes limit which APIs a token may call; they do not grant privileges beyond what the user already holds. The dashboard should request only the scopes it genuinely needs.

For example, if the dashboard only renders status and triggers management actions through the provider's backend API, requesting `cloud_controller.write` is unnecessary. Overly broad token scopes increase blast radius if a token is compromised.

Do not confuse the dashboard client's scopes with the Cloud Controller management client's authorities. The `cc-service-dashboards` client has authority to manage UAA clients; the dashboard client should receive only scopes serving the dashboard experience.

## 13. Redirect URI and Protecting the OAuth Callback

The redirect URI is a critical security boundary. UAA uses the redirect URI to verify that the authorization code is returned to the exact registered dashboard client.

Principles:

- Use HTTPS for both the dashboard and callback in production.
- Register a stable callback domain controlled by the broker.
- Never take the redirect URI from a user-supplied query parameter.
- Disallow open redirects after the callback.
- Verify `state` before exchanging the code.
- Never reuse authorization codes.
- Reject callbacks missing `code` or carrying a mismatched `state`.
- Limit the lifetime of `state` and temporary sessions.
- Never log authorization codes, tokens, or client secrets.

Cloud Foundry documentation notes that UAA validates the callback URI's domain against the `redirect_uri` declared in `dashboard_client`; path matching depends on UAA behavior. Even if a deployment allows multiple paths on the same domain, configure a specific, stable callback to minimize attack surface.

If the dashboard runs behind a reverse proxy, configure trusted forwarded headers properly. Never use `Host` or `X-Forwarded-Host` from untrusted callers to dynamically construct redirect URIs.

## 14. Managing Client Secrets and Tokens

The dashboard client is a confidential OAuth client in the flow described by Cloud Foundry. The client secret must stay server-side.

Never:

- Bundle the client secret into JavaScript.
- Render the secret in HTML.
- Return the secret over an API to the browser.
- Log the secret in catalog logs, traces, or exceptions.
- Store the secret in source control.
- Reuse one fixed secret across all environments.
- Substitute Cloud Controller's management client secret for the dashboard client.

Always:

1. Store secrets in a secret manager or secure configuration system.
2. Allow only the dashboard server and catalog management process to read needed secrets.
3. Encrypt at rest and restrict access permissions.
4. Plan rotations so catalog and UAA client stay synchronized.
5. Scope access tokens and refresh tokens to the session.
6. Revoke sessions/tokens on logout or detected compromise.
7. Never store tokens in browser `localStorage`.
8. Redact `Authorization` headers and token bodies from logs.

If a dashboard client secret is leaked, an attacker could impersonate the client during token exchange if other OAuth conditions are met. Rotate promptly and investigate tokens/sessions issued during the exposure window.

## 15. Sessions, Cookies, and CSRF in the Dashboard

After OAuth completes, the dashboard typically establishes its own web session. This session does not replace Cloud Foundry permission checks; it only maintains authenticated login state.

Session cookies should have:

- `HttpOnly` so JavaScript cannot read them.
- `Secure` so they are sent only over HTTPS.
- `SameSite` suited to the redirect flow and deployment setup.
- Restricted `Path`/`Domain`.
- Reasonable lifetime and post-login rotation.
- A fresh session ID upon authentication to prevent session fixation.

State-changing requests must enforce CSRF protection when using cookie-based authentication. OAuth `state` protects the authorization request/callback link; it does not automatically replace CSRF tokens on dashboard forms or API mutations.

On logout:

- Invalidate the server-side session.
- Clear cookies with matching `Path`/`Domain` attributes.
- Remove tokens from the server-side store per policy.
- If needed, call UAA's revocation endpoint per deployment capabilities.
- Never assume logging out of the dashboard automatically logs the browser out of Cloud Foundry/UAA sessions.

## 16. Dashboard Backend APIs Must Check Permissions on Every Action

A common mistake is checking `manage`/`read` on initial page load and treating all subsequent requests as authorized. Users might keep a tab open after an administrator revokes permissions, or invoke APIs directly without using the UI.

Every management endpoint must:

1. Authenticate the dashboard session.
2. Retrieve the instance identity from the server-side session or opaque reference.
3. Load the instance and verify platform/tenant ownership.
4. Verify permissions remain valid per policy.
5. Verify the specific requested action is allowed.
6. Write an audit record.
7. Execute business logic through the service/domain layer.
8. Return data filtered according to permissions.

Pseudo-controller example:

~~~java
@PostMapping("/instances/{reference}/backup")
public Mono<ResponseEntity<Void>> createBackup(
        @PathVariable String reference,
        Principal principal) {

    return dashboardAccessService
        .requireManage(principal, reference)
        .then(backupService.start(reference))
        .thenReturn(ResponseEntity.accepted().build());
}
~~~

This is a structural example; `DashboardAccessService` must verify session, instance ownership, and permissions. Do not check only a static role on `Principal`.

If the permissions endpoint or Cloud Controller is temporarily unreachable, sensitive actions should fail closed or transition into a temporarily unmanageable state. Never treat connectivity failures as `manage=true`.

## 17. Supporting Multiple Cloud Foundry Foundations

One broker can be registered across multiple Cloud Foundry instances. In that case, the dashboard must know which foundation provisioned the instance because each foundation may use a different UAA and different Cloud Controller GUIDs.

Cloud Foundry offers two common ways to distinguish platforms:

- Register the broker with a dedicated URL or dedicated credentials per foundation.
- Use the `X-Api-Info-Location` header to identify the info endpoint of the originating foundation.

Spring Cloud Open Service Broker supports platform instance IDs in the broker path so the broker distinguishes platform registrations. For example, a single broker can be registered at different paths:

~~~text
https://broker.example.com/east/v2/catalog
https://broker.example.com/west/v2/catalog
~~~

In request models, the framework can expose platform instance ID and API info location depending on version. The broker should persist these values alongside the instance rather than guessing from the dashboard hostname.

Each instance should retain:

| Field | Purpose |
|---|---|
| platform_instance_id | Broker registration/path scope |
| api_info_location | Foundation's info endpoint URL |
| authorization_endpoint | Resolved and verified UAA endpoint |
| token_endpoint | Resolved and verified UAA endpoint |
| cloud_controller_instance_guid | Service instance identifier in the foundation |
| internal_instance_id | Broker's internal key |
| dashboard_reference | Opaque reference in the dashboard URL |

Never use one global UAA endpoint for all foundations when supporting multi-CF. Also never call an endpoint taken from browser requests without verifying registration and allowlists.

## 18. Organizing Implementation in Spring Cloud Service Broker

You can split the OSB API and web dashboard into two areas:

~~~text
broker/
  catalog/
    ServiceCatalogConfiguration
    DashboardClientConfiguration
  instance/
    ServiceInstanceServiceImpl
    DashboardUrlFactory
    PlatformInfoLocationRepository
  dashboard/
    DashboardController
    DashboardSessionService
    DashboardOAuthClient
    DashboardAccessService
    DashboardInstanceRepository
  security/
    BrokerApiSecurityConfiguration
    DashboardWebSecurityConfiguration
    OAuthStateStore
    SecretProvider
  cloudfoundry/
    CloudFoundryInfoClient
    CloudControllerPermissionClient
  audit/
    DashboardAuditService
~~~

Responsibilities:

- Catalog configuration publishes `dashboard_client`.
- Provision service generates and stores the dashboard reference.
- `DashboardUrlFactory` constructs stable URLs for instances.
- Platform info repository stores verified foundation details.
- OAuth client performs the authorization code flow.
- `DashboardAccessService` calls the permissions endpoint.
- Controllers only render data or dispatch commands after access checks.
- Audit service logs accesses and actions without storing tokens/secrets.

Never pack the entire OAuth flow and permission checks into one long controller method. Separate components so redirects, token exchanges, permission lookups, and policies can be tested independently.

## 19. Example Integrating Dashboard URL in the Provision Service

A provisioning service can generate the URL after identifying the instance and saving metadata:

~~~java
@Service
public class BrokerServiceInstanceService
        implements ServiceInstanceService {

    private final ProvisionService provisionService;
    private final DashboardUrlFactory dashboardUrlFactory;

    public BrokerServiceInstanceService(
            ProvisionService provisionService,
            DashboardUrlFactory dashboardUrlFactory) {
        this.provisionService = provisionService;
        this.dashboardUrlFactory = dashboardUrlFactory;
    }

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {

        return provisionService.accept(request)
            .map(result -> {
                String dashboardUrl =
                    dashboardUrlFactory.forInstance(result.dashboardReference());

                return CreateServiceInstanceResponse.builder()
                    .dashboardUrl(dashboardUrl)
                    .async(result.async())
                    .operation(result.operationId())
                    .build();
            });
    }
}
~~~

This illustrates the reactive API. `ProvisionService` must durably persist the instance, platform identity, API info location, and dashboard reference before returning the response. If provisioning is asynchronous, the dashboard URL can still point to a page displaying creation-in-progress status.

When an instance is retrieved, the broker reads the dashboard URL from the persisted record:

~~~java
GetServiceInstanceResponse.builder()
    .dashboardUrl(dashboardUrl)
    .build();
~~~

Do not generate a new random URL on every retrieve if the platform expects a stable link. If rotating a dashboard reference is necessary, follow a transition and old-reference revocation procedure.

## 20. Checking the Permissions Endpoint

A client service can call Cloud Controller:

~~~http
GET https://api.cf.example.com/v3/service_instances/instance-guid-123/permissions
Authorization: Bearer <user-access-token>
~~~

Example response:

~~~json
{
  "manage": false,
  "read": true
}
~~~

The dashboard can map the result into an internal object:

~~~java
public record InstancePermissions(
    boolean manage,
    boolean read
) {}
~~~

Policy:

~~~java
public Mono<DashboardAccess> resolveAccess(
        InstancePermissions permissions) {

    if (permissions.manage()) {
        return Mono.just(DashboardAccess.MANAGE);
    }

    if (permissions.read()) {
        return Mono.just(DashboardAccess.READ_ONLY);
    }

    return Mono.error(new AccessDeniedException(
        "User cannot access this service instance"
    ));
}
~~~

The example above assumes `manage=true` includes permission to display the necessary management UI. If the product has distinct read actions or independent `manage`/`read` semantics, retain both flags and decide per capability instead of collapsing them into a single simple enum.

Never cache the permissions response indefinitely. Cloud Foundry administrators can alter roles/memberships; the dashboard must re-verify when a user starts an SSO session and before sensitive actions per policy.

## 21. Distinguishing Cloud Foundry Permissions from Service-Internal Permissions

The permissions endpoint indicates whether a user has `manage`/`read` access to the service instance according to Cloud Controller. It does not automatically define every business permission inside the service.

For example:

- Cloud Foundry allows a user to manage a PostgreSQL instance.
- The dashboard may allow changing the maintenance window.
- Yet deleting a backup might require another internal policy or approval.
- A user with `read` access to the service instance still should not necessarily view passwords or private keys.
- One instance may contain multiple databases/schemas with distinct internal permissions.

Accordingly, the dashboard should combine Cloud Foundry permissions with service-internal policies. Cloud Foundry permissions are a prerequisite for entering the instance management area; the provider's authorization domain still governs each specific action.

## 22. Handling SSO and Permission Errors

| Scenario | Handling |
|---|---|
| Missing `dashboard_client` in catalog | Cloud Foundry cannot set up Dashboard SSO for the service |
| `cc-service-dashboards` client lacks authority | Cloud Controller fails to create/update dashboard UAA client |
| Duplicate `dashboard_client` ID | Broker registration/update may be rejected |
| Mismatched `redirect_uri` | UAA rejects token exchange or callback |
| Expired/reused authorization code | Restart a fresh flow |
| Mismatched `state` | Reject callback; do not create session |
| Token exchange fails | Do not render protected dashboard |
| Token expired | Refresh per policy or require re-login |
| Permissions endpoint returns `manage=false`/`read=false` | Deny access to instance |
| Permissions endpoint unavailable | Never grant management rights from an indefinite cache |
| UAA endpoint cannot be resolved | Check platform mapping and info endpoint |
| Nonexistent dashboard URL reference | Return not found; do not probe other instances |
| User loses permission while session is open | Reject subsequent operations and refresh access state |
| Broker supports multiple CFs but uses wrong UAA | Reject tokens/permissions from another foundation |

Never display tokens, authorization codes, client secrets, or detailed provider errors on error pages. Log a correlation ID so operations teams can locate redacted logs.

## 23. Auditing Dashboard Access

A resource management dashboard can perform operations affecting production data. Audits should record:

| Field | Meaning |
|---|---|
| event_id | Audit event ID |
| timestamp | Timestamp |
| user_subject | User identity from UAA |
| platform_instance_id | Cloud Foundry foundation/registration |
| service_instance_id | Service instance GUID |
| internal_instance_id | Broker internal key |
| action | VIEW, UPDATE_CONFIG, BACKUP, RESTORE, DELETE_RESOURCE |
| permission | Checked `manage`/`read` flags |
| decision | ALLOW or DENY |
| correlation_id | Links requests and operations |
| source_ip | IP per proxy trust policy if needed |

Never log access tokens, refresh tokens, authorization codes, client secrets, database passwords, or URIs with credentials.

Audits must be protected against unauthorized modification/deletion and governed by a retention policy. Emit metrics for login success/failure, permission denied, token exchange errors, and administrative actions. Do not use tokens or user emails as high-cardinality metric labels.

## 24. Testing Dashboard SSO

The test suite should cover catalog, OAuth flow, permission lookups, and every management API.

| Test Case | Input | Expected Result |
|---|---|---|
| Catalog with `dashboard_client` | Service with SSO enabled | JSON includes `id`, `secret`, and `redirect_uri` |
| Catalog without SSO | Service without dashboard | Does not publish `dashboard_client` |
| Duplicate client ID | Broker registration | Detects UAA client registration error |
| Sync provision | New instance | Response includes `dashboard_url` |
| Async provision | Operation in progress | Initial response still includes `dashboard_url` |
| Dashboard URL | Valid reference | Resolves exact instance |
| Forged URL | Nonexistent reference | No resource accessed |
| Foundation A/B | Two different UAAs | Dashboard selects the instance's exact UAA |
| Fake `X-Api-Info-Location` | URL not in allowlist | Rejected or not stored |
| OAuth `state` | Callback with matching `state` | Proceeds to token exchange |
| OAuth CSRF | Wrong/missing `state` | Callback rejected |
| Wrong `redirect_uri` | Callback differs from config | UAA/token exchange fails |
| Token exchange | Valid code | Receives token server-side |
| Secret handling | Inspect browser/logs | Client secret not exposed |
| `manage`/`read` permissions | `manage=true`, `read=true` | Dashboard enables corresponding features |
| Read-only | `manage=false`, `read=true` | Hides/locks mutations and API rejects mutations |
| No access | Both false | Instance access denied |
| Permission revoked | Admin revokes role | Next SSO entry or mutation is denied |
| Token expired | Access token expired | Valid refresh or re-login required |
| CSRF dashboard API | POST missing CSRF token | Rejected |
| Logout | Session ends | Cookie/session destroyed |
| SSRF | Info URL pointing to internal IP | Blocked by allowlist/policy |

Use mock UAA and Cloud Controller servers for unit/integration tests, plus contract tests against an appropriate Cloud Foundry test foundation. Verify server-side APIs as well, not merely UI screenshots or button states.

## 25. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing `dashboard_url` with `dashboard_client` | Platform lacks instance URL or OAuth client is not created | Separate instance URL and service client |
| Returning `dashboard_url` only after async completion | Platform lacks link in initial response | Return URL immediately in provision response |
| Using one UAA endpoint for all foundations | Tokens/permissions checked against wrong platform | Store `X-Api-Info-Location` per instance |
| Trusting info URL from browser | SSRF into internal network | Use platform-verified URLs and allowlists |
| Putting client secret in JavaScript | Exposes OAuth client credentials | Perform token exchange server-side |
| Checking only OAuth login | Users can access instances they do not own | Call the permissions endpoint |
| Hiding buttons only in UI | Mutation APIs can still be called directly | Enforce authorization on every server-side endpoint |
| Caching `manage=true` indefinitely | Revoked users can still manage resources | Re-check on SSO entry and sensitive actions |
| Requesting overly broad scopes | Tokens hold more power than needed | Request minimum scopes only |
| Omitting `state` | Login CSRF or callback injection | Generate and verify `state` |
| Logging tokens | Exposes user sessions | Redaction and secret-safe logging |
| Treating dashboard reference as bearer token | Anyone knowing URL could access data | Reference is only an ID; always require OAuth and permission checks |
| Mishandling read-only users | Read-only users can invoke mutations | Check `manage`/`read` separately |
| Omitting action audits | Hard to investigate production changes | Audit actions and decisions |

## 26. Principles to Remember

Cloud Foundry Dashboard SSO combines three parts: **dashboard_client** to register an OAuth client for the service, **dashboard_url** to open an instance's management page, and UAA/Cloud Controller to authenticate users and check permissions on that instance.

When implementing in **SPRING_CLOUD_SERVICE_BROKER**, adhere to these principles:

- Dashboard SSO is a Cloud Foundry-specific extension.
- Declare `dashboard_client` in the catalog for each service supporting SSO.
- Distinguish Cloud Controller's `cc-service-dashboards` client from the service's dashboard client.
- Return `dashboard_url` in the initial provision response, including async provisioning.
- Store platform identity and `X-Api-Info-Location` to locate the right UAA when supporting multiple foundations.
- Use the OAuth Authorization Code Grant and protect callbacks with `state`.
- Keep client secrets and tokens server-side.
- Request minimum scopes: `openid` and `cloud_controller_service_permissions.read`.
- Call the permissions endpoint to determine `manage`/`read` on the exact service instance.
- Check permissions server-side for every API mutation; UI merely reflects permissions.
- Use HTTPS, secure session cookies, CSRF protection, SSRF allowlists, and redacted audits.
- Never treat a dashboard URL or OAuth login as proof of resource access rights.

When these pieces are combined properly, Cloud Foundry users can open service management UIs with their platform identity while the broker and dashboard retain strict control over each instance, action, and foundation.

## References

- [Cloud Foundry — Dashboard Single Sign-on](https://docs.cloudfoundry.org/services/dashboard-sso.html)
- [Cloud Foundry — Supporting multiple instances](https://docs.cloudfoundry.org/services/supporting-multiple-cf-instances.html)
- [Cloud Foundry — Managing Service Brokers](https://docs.cloudfoundry.org/services/managing-service-brokers.html)
- [Spring Cloud Open Service Broker 4.4.1 Reference](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [Spring Cloud Open Service Broker — DashboardClient API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/catalog/DashboardClient.html)
- [Spring Cloud Open Service Broker — CreateServiceInstanceResponse API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/instance/CreateServiceInstanceResponse.html)

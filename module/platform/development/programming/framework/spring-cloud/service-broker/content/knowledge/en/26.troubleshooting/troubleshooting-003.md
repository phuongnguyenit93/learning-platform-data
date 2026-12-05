# Requests Rejected Due to Protocol Version, Authentication, or Authorization

## Objectives and Context

When Cloud Foundry or another platform calls a Spring Cloud Service Broker, a request can be rejected before business logic for provision, update, bind, or deprovision is executed. Three common causes are that the platform sends an Open Service Broker API (OSB API) version not supported by the broker, the credentials between the platform and the broker are invalid, or the caller is authenticated but lacks permission on the resource.

These causes exhibit different symptoms and require distinct troubleshooting approaches:

- **Unsupported protocol version:** the broker cannot process the request according to the OSB API version declared by the platform. For a declared but unsupported version, the broker returns HTTP 412 Precondition Failed.
- **Authentication failure:** the broker cannot verify the platform's credentials. The response is typically HTTP 401 Unauthorized.
- **Authorization failure:** the broker identifies the caller, but the caller is not permitted to perform that action or access that tenant/resource. The response is typically HTTP 403 Forbidden; 404 may be used under a policy that conceals resource existence.

A TLS connection error, misconfigured route, or a provider rejecting the broker's own credentials can also cause an operation to fail, but those are not the same category of error as the platform being rejected by the broker. This lesson helps distinguish these layers so you can locate the exact component to fix.

After this lesson, you will be able to:

- Troubleshoot `X-Broker-API-Version` errors and HTTP 412.
- Distinguish HTTP 401, 403, and 404 by root cause.
- Verify the credentials Cloud Foundry uses to call the broker.
- Verify ownership and permissions on service instances/bindings.
- Identify errors caused by reverse proxies, TLS, routes, or provider credentials.
- Configure exception handling in Spring Security/WebFlux.
- Test OSB API responses and ensure rejected requests do not create side effects.

## 1. Identifying Which Layer Rejected the Request

Do not begin by changing credentials or editing provision logic as soon as a request fails. First determine whether the request reached the broker and at which layer the broker rejected it.

~~~mermaid
flowchart TD
    A[Platform sends request] --> B{TLS / DNS / Route succeeded?}
    B -->|No| NET[Connection, TLS, or routing error]
    B -->|Yes| C{OSB API version supported?}
    C -->|No| V412[412 Precondition Failed]
    C -->|Yes| D{Authentication succeeded?}
    D -->|No| A401[401 Unauthorized]
    D -->|Yes| E{Authorization succeeded?}
    E -->|No| A403[403 or 404 per policy]
    E -->|Yes| F[Validate business rules and execute]
    F --> G{Provider succeeded?}
    G -->|No| PERR[Dependency / operation error]
    G -->|Yes| OK[Return OSB API result]
~~~

The exact execution order depends on how the broker and framework organize filters, yet the diagnostic questions remain valid. For example, if the TLS handshake fails, the broker cannot yet return HTTP 401 or 412 because the request never reached the application's HTTP layer.

Collect the following information before modifying any configuration:

- Timestamp and correlation/trace ID.
- HTTP method, path, and status code.
- Received `X-Broker-API-Version` value, if present.
- Caller/platform registration being used.
- Sanitized response body with sensitive data redacted.
- Security filter and application service logs.
- Whether the request reached the provider.

Do not log the `Authorization` header or passwords for diagnostics.

## 2. OSB API Version Errors: X-Broker-API-Version and HTTP 412

The platform sends the `X-Broker-API-Version` header to inform the broker which OSB API version is used for the request. The broker must validate this version against the range supported by its implementation.

Example request:

~~~http
GET /v2/catalog HTTP/1.1
Host: broker.example.com
Authorization: Basic <platform-credentials>
X-Broker-API-Version: <major>.<minor>
Accept: application/json
~~~

If the platform declares a version that the broker does not support, the broker returns HTTP 412 Precondition Failed. This is a protocol compatibility error, not a username/password error and not a service plan error.

### 2.1. Symptoms of a Version Mismatch

Common symptoms:

- Catalog calls are rejected even when credentials have been verified.
- Response status is 412.
- Error body contains a `description` stating the API version is not supported.
- Logs record that the version header is outside the supported range.
- Lifecycle operations are also rejected before reaching business handlers.

Illustrative response:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json
~~~

~~~json
{
  "description": "The requested Open Service Broker API version is not supported by this broker."
}
~~~

The OSB error body uses the `description` field to explain the error. Do not include dependency lists, stack traces, or internal details in the response.

### 2.2. Checking the Header Value

When investigating a version mismatch:

1. Confirm the platform actually sends `X-Broker-API-Version`.
2. Record the header value received by the application after any reverse proxy.
3. Check the supported versions declared by the broker.
4. Check the major/minor version parsing logic.
5. Verify the framework adapter does not inadvertently strip or alter the header.
6. Compare the version sent by the platform with the versions implemented by the broker.
7. Run contract tests for versions within the supported range.

Do not compare versions using simple string comparison. For instance, lexicographical comparison can order `"2.9"` higher than `"2.10"` even though the actual version order is the reverse. Parse into numeric components according to the version format defined by the OSB API.

### 2.3. Designing an Explicit Supported Range

The broker should define an inspectable and testable supported version policy. Illustrative example:

~~~java
public record ApiVersion(int major, int minor) {}

public boolean supports(ApiVersion requested) {
    ApiVersion minimum = new ApiVersion(2, 14);
    ApiVersion maximum = new ApiVersion(2, 17);

    return requested.major() == 2
            && requested.minor() >= minimum.minor()
            && requested.minor() <= maximum.minor();
}
~~~

The numbers in this example only illustrate how to represent a range; replace them with the versions your broker actually implements and has tested. If the broker supports multiple major versions, the policy must describe compatibility separately for each major version.

Do not simply bump the maximum version in configuration just to let requests pass. The broker must genuinely understand the new semantics, new fields, and response rules of that version.

### 2.4. When the Header Is Missing or Stripped by a Proxy

OSB API platform requests carry the version header. If the broker does not receive the header, determine whether it was omitted by the client or stripped in transit:

- Check request logs at the ingress/reverse proxy.
- Check header forwarding configuration.
- Check whether middleware or a gateway enforces a header allowlist.
- Compare a request from the platform against a direct test request.

Do not automatically default to a latest version when the header is missing. Handling must follow the OSB API contract and broker policy. Clearly distinguish a missing header from a present header carrying an unsupported version.

### 2.5. Do Not Confuse API Version with Service Plan Version

`X-Broker-API-Version` is the protocol version between the platform and the broker. It is not:

- The Spring Boot version.
- The Spring Cloud Open Service Broker dependency version.
- The service offering version.
- The service plan version.
- The parameter schema version of a database product.

When a 412 response appears, inspect the protocol header first. Changing the plan or service offering will not fix a version mismatch error.

## 3. Authentication Errors: HTTP 401 Unauthorized

Authentication verifies whether the platform/caller holds valid credentials to call the broker. In many Cloud Foundry deployments, an administrator registers the broker with a username and password. Cloud Controller uses those credentials when sending requests to broker endpoints.

Example registration command:

~~~bash
cf create-service-broker spring-cloud-broker broker-cf-user "<broker-password>" https://broker.example.com
~~~

If the broker uses HTTP Basic, credentials are sent in the `Authorization` header. When the broker cannot verify the credentials, the response is typically HTTP 401 Unauthorized.

### 3.1. Symptoms of a 401 Error

- Broker logs show a missing `Authorization` header.
- Username does not exist or password does not match.
- Password was rotated on the broker but not yet updated in Cloud Controller.
- Broker reads the wrong environment variable or secret.
- Reverse proxy strips the `Authorization` header.
- Security filter uses an authentication provider different from the expected configuration.

Illustrative response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="service-broker"
Content-Type: application/json
~~~

~~~json
{
  "description": "Authentication credentials are missing or invalid."
}
~~~

Do not distinguish which password/field was wrong in public responses. Do not disclose whether a username exists, hash values, or identity provider configuration.

### 3.2. Distinguishing Platform-to-Broker from Broker-to-Provider Credentials

This is a frequent point of confusion:

| Credentials | Purpose | When Invalid |
|---|---|---|
| Cloud Controller → Broker | Authenticates the platform calling the OSB API | Broker returns 401 to the platform request |
| Broker → Cloud Provider | Authenticates the broker calling provider APIs | Provider returns 401/403 to the broker |
| Workload → Service | Application uses binding credentials to access database/queue | Backend rejects the workload |

If a provider rejects the broker's API token, the platform caller may still have authenticated successfully with the broker. Do not mechanically convert a provider error into a 401 for the OSB request. Record a dependency failure, fix the provider credentials, and update the operation according to the synchronous/asynchronous model.

### 3.3. Checking Cloud Foundry Broker Registration

Use the CLI with an appropriate administrative account:

~~~bash
cf service-brokers
~~~

Confirm the exact broker registration and endpoint. If credentials have changed, update the registration:

~~~bash
cf update-service-broker spring-cloud-broker broker-cf-user "<new-broker-password>" https://broker.example.com
~~~

Verify the broker name and target foundation carefully. Do not confuse the operator's CLI login credentials with the credentials Cloud Controller uses to call the broker.

Verification steps:

1. Confirm the broker app is running.
2. Confirm the security configuration reads the right secret.
3. Call the catalog directly using the provisioned credentials.
4. Confirm Cloud Controller holds the matching username/password.
5. Update the registration if there is a discrepancy.
6. Call the catalog again and inspect security logs.

Example direct endpoint check:

~~~bash
curl -i \
  --user "$BROKER_USER:$BROKER_PASSWORD" \
  -H "X-Broker-API-Version: $OSB_API_VERSION" \
  -H "Accept: application/json" \
  "$BROKER_URL/v2/catalog"
~~~

Use dummy credentials in documentation and test environments. Avoid leaving real passwords in shell history, CI output, or shared command logs.

### 3.4. Rotating Credentials Without Downtime

When changing passwords, both the broker and Cloud Controller must transition to the same value. A safe process can be:

1. Configure the broker to accept the new credentials; if possible, support a brief overlap between old and new credentials.
2. Update the Cloud Foundry registration using `cf update-service-broker`.
3. Call the catalog and verify a safe request.
4. Monitor logs for 401 errors.
5. Revoke the old credentials once you confirm the platform is using the new configuration.

If you change the password on the broker first and immediately revoke the old value, Cloud Controller may receive 401s during the window before the registration is updated.

## 4. Authorization Errors: HTTP 403 Forbidden

Authorization determines whether an already-authenticated caller is permitted to perform an action on a resource.

For example, Cloud Controller uses valid credentials to call the broker, but a deprovision request references an instance owned by another tenant/platform. The broker identifies the platform, yet does not allow that platform to delete the instance.

This is an authorization error. Changing passwords will not resolve the problem.

### 4.1. Permission Scopes to Check

| Scope | Question |
|---|---|
| Broker registration | Which platforms are allowed to call the broker? |
| Tenant/organization | Does the platform manage this tenant? |
| Service instance | Does the instance belong to the calling platform/tenant? |
| Binding | Does the binding belong to the exact instance and consumer? |
| Operation | Is the caller allowed to run update/deprovision while another operation is in progress? |
| Administrative action | Does the caller have permission for administrative operations outside the OSB API? |

Information such as `organization_guid`, `space_guid`, `instance_id`, or `binding_id` may appear in requests depending on the operation and platform. The broker must verify them against stored ownership records. Do not trust a client-supplied tenant ID as proof of access permission.

### 4.2. HTTP 403 or 404?

HTTP 403 indicates the caller is authenticated but lacks permission. However, for multi-tenant resources, returning 403 can confirm that an instance ID exists.

If security policy requires concealing resource existence, the broker may return 404 both when the resource does not exist and when the caller is not permitted to see it.

| Situation | Behavior |
|---|---|
| Caller lacks permission on a public endpoint | 403 |
| Instance exists but belongs to another tenant and existence must be hidden | 404 per policy |
| Instance genuinely does not exist | 404 |
| Caller has permission but state transition is invalid | Business conflict, typically 409 |

If using 404 to hide ownership, the response body and handling must be consistent. Internal audit logs must still distinguish `RESOURCE_NOT_FOUND` from `RESOURCE_ACCESS_DENIED` so operations can investigate.

### 4.3. Checking Ownership in the Repository

Queries can be scoped by the authenticated platform and tenant:

~~~sql
SELECT instance_id,
       service_id,
       current_plan_id,
       tenant_id,
       state
FROM service_instance
WHERE instance_id = :instanceId
  AND platform_id = :authenticatedPlatformId
  AND tenant_id = :authorizedTenantId;
~~~

If no row is returned, the application service handles it according to the not-found/forbidden policy. This reduces the risk of reading another tenant's data before performing the permission check.

For bindings, check the instance/binding pair and ownership. Do not check `binding_id` in isolation.

### 4.4. Per-Operation Authorization

A platform may be allowed to read the catalog but not allowed to call administrative endpoints. In a multi-tenant broker or one with separate admin APIs, differentiate permissions for:

- Reading the catalog.
- Provisioning an instance.
- Updating a plan/parameters.
- Deprovisioning an instance.
- Binding a consumer.
- Unbinding a binding.
- Reconciling or intervening in an operation.

Do not infer permission for one action simply because the caller is authenticated or holds permission for another action.

## 5. Distinguishing 401, 403, 404, and 412

These four statuses are frequently confused when investigating platform-to-broker failures.

| Status | Meaning | First Question |
|---|---|---|
| 401 Unauthorized | Broker cannot verify the caller | Are the `Authorization` header and credentials valid? |
| 403 Forbidden | Caller is authenticated but not permitted | Does the caller have permission for the endpoint/tenant/resource? |
| 404 Not Found | Resource does not exist or is hidden by policy | Are the ID, namespace, and ownership scope right? |
| 412 Precondition Failed | Declared OSB API version is not supported by the broker | Is `X-Broker-API-Version` within the supported range? |

Do not treat status codes as a generic label for every rejected request. Clients/platforms handle each status differently:

- 401: inspect or re-issue credentials.
- 403: fix permissions or scope.
- 404: inspect resource identity and visibility policy.
- 412: align compatibility between the platform and the broker.

### 5.1. Keeping Error Bodies Safe and Consistent

The OSB API uses a JSON error response with a `description` field. Example:

~~~json
{
  "description": "The requested API version is not supported."
}
~~~

Do not return:

- `Authorization` headers or passwords.
- Stack traces.
- SQL queries and database hostnames.
- Provider access tokens.
- Tenant/resource metadata the caller is not permitted to view.
- Internal Spring Security configuration details.

You can record an internal error code and correlation ID in logs. If returning a correlation ID to the caller, it should only be used to correlate logs and must not contain secret data.

## 6. Troubleshooting Reverse Proxies, Ingress, and TLS

Not every request rejection originates in the broker application. A reverse proxy or ingress may modify headers, paths, or TLS before the request reaches Spring Boot.

### 6.1. Authorization Header Stripped

Some proxies require explicit configuration to forward the `Authorization` header. If the header is removed:

- The broker sees a request without credentials.
- The security filter returns 401.
- Calling the broker directly may succeed, while calling through the platform route fails.

Compare the request at the ingress and at the broker app using redacted logs. Only log whether the header was present and the authentication scheme, not the header value itself.

### 6.2. X-Broker-API-Version Stripped or Modified

If a proxy's header allowlist does not include `X-Broker-API-Version`, the broker may see a missing header and reject the request as a protocol error.

Check:

- Ingress header allowlist.
- Gateway transformation rules.
- Whether middleware renames the header.
- Whether there are multiple proxy hops with different policies on each hop.

HTTP headers are case-insensitive per specification, yet header names and values must preserve their exact semantics. Do not overwrite the version value at the proxy to mask compatibility errors.

### 6.3. TLS and Routing

Symptoms:

| Symptom | Check |
|---|---|
| TLS handshake failure | Certificate chain, hostname, expiry, CA trust |
| DNS lookup failure | DNS records and network namespace |
| Connection refused | Route, port, service endpoint, and pod readiness |
| 404 from ingress | Host/path rules and base path |
| 502/503 from gateway | Upstream service, health, and timeouts |
| 401 only via ingress | `Authorization` forwarding and auth middleware |
| 412 only via ingress | Version header forwarding |

A TLS failure occurs before an HTTP request is processed. Therefore, do not try to fix `AuthenticationEntryPoint` if the client cannot complete the TLS handshake.

## 7. Structuring Handling in Spring Security and WebFlux

In WebFlux, Spring Security normally handles authentication/authorization in the security filter chain before a request reaches the OSB handler. Filter-chain errors must be mapped separately from business exceptions in the application service.

Conceptual configuration example:

~~~java
@Bean
SecurityWebFilterChain brokerSecurity(
        ServerHttpSecurity http,
        ServerAuthenticationEntryPoint osbEntryPoint,
        ServerAccessDeniedHandler osbDeniedHandler) {

    return http
            .authorizeExchange(exchanges -> exchanges
                    .pathMatchers("/v2/**").authenticated()
                    .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .exceptionHandling(exceptions -> exceptions
                    .authenticationEntryPoint(osbEntryPoint)
                    .accessDeniedHandler(osbDeniedHandler)
            )
            .build();
}
~~~

Actual configuration must be adjusted to match your security mechanism, health/management endpoints, Spring Security version, and TLS topology. Do not copy verbatim if your project has multiple filter chains.

### 7.1. AuthenticationEntryPoint Returning 401

`ServerAuthenticationEntryPoint` handles unauthenticated requests. With HTTP Basic, a 401 response needs an appropriate `WWW-Authenticate` challenge.

~~~java
@Component
public class OsbAuthenticationEntryPoint
        implements ServerAuthenticationEntryPoint {

    private final OsbErrorWriter errorWriter;

    public OsbAuthenticationEntryPoint(OsbErrorWriter errorWriter) {
        this.errorWriter = errorWriter;
    }

    @Override
    public Mono<Void> commence(
            ServerWebExchange exchange,
            AuthenticationException exception) {

        exchange.getResponse().getHeaders()
                .set(HttpHeaders.WWW_AUTHENTICATE,
                        "Basic realm=\"service-broker\"");

        return errorWriter.write(
                exchange,
                HttpStatus.UNAUTHORIZED,
                "Authentication credentials are missing or invalid."
        );
    }
}
~~~

This is an illustrative example. `OsbErrorWriter` must write JSON containing the `description` field, handle already-committed responses, and avoid letting serialization errors trigger a second response.

### 7.2. AccessDeniedHandler Returning 403

`ServerAccessDeniedHandler` handles callers that are authenticated but not permitted.

~~~java
@Component
public class OsbAccessDeniedHandler
        implements ServerAccessDeniedHandler {

    private final OsbErrorWriter errorWriter;

    public OsbAccessDeniedHandler(OsbErrorWriter errorWriter) {
        this.errorWriter = errorWriter;
    }

    @Override
    public Mono<Void> handle(
            ServerWebExchange exchange,
            AccessDeniedException exception) {

        return errorWriter.write(
                exchange,
                HttpStatus.FORBIDDEN,
                "The authenticated platform is not permitted to perform this operation."
        );
    }
}
~~~

If policy uses 404 to hide resources, that decision should happen at the application/resource authorization layer where the broker knows the resource and tenant scope. Do not turn every `AccessDeniedException` into 404 if public endpoints should return 403.

### 7.3. Checking OSB API Version Before Entering the Handler

Version validation can be placed in middleware or the OSB integration layer if the framework does not already check it automatically. The goal is to guarantee requests carry a supported version before executing business logic.

Pseudo-code:

~~~java
ApiVersion requested =
        ApiVersion.parse(exchange.getRequest()
                .getHeaders()
                .getFirst("X-Broker-API-Version"));

if (requested == null || !supportedVersions.contains(requested)) {
    return errorWriter.write(
            exchange,
            HttpStatus.PRECONDITION_FAILED,
            "The requested Open Service Broker API version is not supported."
    );
}

return chain.filter(exchange);
~~~

This is pseudocode to illustrate where the check sits. Distinguish a missing header from a header with an unsupported version according to the contract you implement. If your current Spring Cloud Open Service Broker version already validates the header, do not add a second filter that might conflict with the framework.

### 7.4. Business Exceptions Are Not Security Exceptions

If the caller has permission but the instance is in a state that disallows updates, that is a business error. The application service can throw `InstanceStateConflictException` and map it to an appropriate response, typically 409.

Do not use `AccessDeniedException` for every situation where an operation cannot run. Proper classification helps the platform and operators know whether to fix permissions or wait for a lifecycle operation.

## 8. Step-by-Step Troubleshooting Workflow

When receiving a ticket that "Cloud Foundry cannot call the service broker," follow this sequence:

### Step 1: Confirm the Request Reaches the Right Endpoint

- Check the broker route and base URL.
- Verify `/v2/catalog` is mapped properly.
- Check DNS, TLS, and ingress.
- Separate connection errors from HTTP responses returned by the broker.

### Step 2: Read the Status and Response Description

- 412: check `X-Broker-API-Version`.
- 401: check platform credentials and the `Authorization` header.
- 403: check caller identity and policy.
- 404: check resource ID, scope, and anti-enumeration policy.

Do not rely solely on CLI messages; pull status/body from sanitized Cloud Controller logs or broker access logs.

### Step 3: Verify Headers Arriving at the Application

Record safely:

- Whether `X-Broker-API-Version` is present and its value.
- Whether the `Authorization` header is present.
- Host and path after proxy.
- Correlation ID.
- HTTP method.

Do not log the content of the `Authorization` header.

### Step 4: Check Registration and Credentials

- Confirm the right Cloud Foundry foundation.
- Run `cf service-brokers`.
- Check the managed broker name, URL, and registration.
- If credentials changed, use `cf update-service-broker`.
- Call the catalog directly with the same credentials to compare.

### Step 5: Check Permissions and Ownership

- Is the platform registration permitted to call the broker?
- Does the instance belong to the right platform/tenant?
- Does the binding belong to the right instance?
- Is the current action allowed by policy?
- Is existence intentionally hidden with 404?

### Step 6: Verify the Provider Was Not Called

For 412, 401, or 403, requests should normally be rejected before any provider side effects occur. Check provider adapter call counts, audits, and operation records. If the backend was invoked before authorization completed, fix the check ordering.

### Step 7: Retest and Observe

After fixing:

- Call the catalog.
- Try a lifecycle request on a test service instance.
- Confirm the status and body are right.
- Check that no duplicate operations or resources were created.
- Monitor logs for 401/403/412 after the update.

## 9. Quick Diagnosis Matrix

| Symptom | Primary Cause | Action |
|---|---|---|
| Catalog returns 412 | Unsupported OSB API version | Compare header against supported range |
| Version header missing at app but present at proxy | Proxy strips the header | Fix header forwarding |
| Catalog returns 401 | Wrong/missing platform credentials | Check registration and Basic Auth |
| 401 appears only after rotation | Cloud Controller and broker passwords out of sync | Update registration |
| 401 only via ingress | `Authorization` header stripped or auth middleware conflicts | Inspect proxy chain |
| Request returns 403 | Caller authenticated but lacks permission | Check platform/tenant/action policy |
| 404 for an existing instance | Ownership policy may be hiding the resource | Check audit logs and tenant scope |
| 403/404 happens after provider was called | Authorization check placed too late | Move permission check before side effects |
| Provider logs show 401, broker access logs show no 401 | Provider rejected broker credentials | Fix broker-to-provider credentials |
| TLS error, no HTTP status | Certificate, DNS, or route | Check TLS/network before security |
| 412 after new deploy | Broker/framework changed supported version range | Check compatibility and regression tests |

## 10. Testing 412, 401, and 403 Responses

Do not test only happy paths. Each rejection category needs its own tests confirming the broker does not invoke the provider.

### 10.1. Testing Version Mismatch

Send a version outside the supported range:

~~~http
GET /v2/catalog
X-Broker-API-Version: 99.99
Authorization: Basic <test-credentials>
~~~

Expectations:

- HTTP 412.
- JSON body contains `description`.
- Application operation or provider adapter is not called.
- Logs record the received version without exposing secrets.

In addition to unsupported versions, test the lowest and highest versions the broker commits to supporting.

### 10.2. Testing Authentication

Use `WebTestClient` or an HTTP test client:

~~~java
webTestClient.get()
        .uri("/v2/catalog")
        .header("X-Broker-API-Version", supportedVersion)
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().exists(HttpHeaders.WWW_AUTHENTICATE)
        .expectBody()
        .jsonPath("$.description").exists();
~~~

Expectations:

- Missing credentials receive 401.
- Wrong credentials receive 401.
- Response does not reveal whether username or password was wrong.
- Catalog/application service is not invoked when the filter chain rejects beforehand.

### 10.3. Testing Authorization

~~~java
webTestClient.delete()
        .uri("/v2/service_instances/{id}?service_id={service}&plan_id={plan}",
                "instance-owned-by-another-tenant",
                "managed-postgresql",
                "standard")
        .headers(headers -> headers.setBasicAuth(
                "valid-platform",
                "valid-password"
        ))
        .header("X-Broker-API-Version", supportedVersion)
        .exchange()
        .expectStatus().isForbidden();
~~~

If policy conceals existence, the test may expect 404 instead of 403. In either case:

- Provider delete is not called.
- No deprovision operation is created.
- No data from the other tenant is returned.
- Audit log records the authorization denial.

### 10.4. Testing Provider Credential Distinction

Simulate the provider returning 401 while platform credentials are valid. Expect the broker to record a dependency authentication failure and handle the operation per policy; do not mistakenly return 401 to ask the platform to log in again. For async operations, the failure is persisted on the operation and reflected via `last_operation`.

## 11. Logs, Audits, and Metrics for Investigation

To find root causes quickly without leaking secrets, logs should include:

- Correlation ID or trace ID.
- Broker registration/platform ID.
- HTTP method and route template.
- Received OSB API version.
- Authentication result: success/failure.
- Authorization result: allowed/denied and policy code.
- Internal error code.
- HTTP status.
- Masked or hashed resource ID if needed.
- Whether a provider call occurred.

Do not log:

- `Authorization` headers.
- Passwords or tokens.
- Binding credentials.
- Raw request parameters containing secrets.
- Details of other tenants that the caller is not permitted to see.

Metrics can include:

| Metric | Meaning |
|---|---|
| `osb_api_version_rejected_total` | Requests rejected due to version |
| `broker_authentication_failure_total` | 401 requests |
| `broker_authorization_denied_total` | Requests denied by authorization |
| `broker_resource_visibility_404_total` | Requests returning 404 per visibility policy |
| `broker_provider_auth_failure_total` | Times the provider rejected the broker's credentials |
| `broker_request_rejected_total` | Total rejected requests by category |

Use low-cardinality labels such as endpoint group, status, and error category. Do not use username, password, tenant ID, or instance ID as metric labels.

## 12. Common Handling Mistakes

- **Returning 401 for version mismatch:** the platform will investigate credentials even though the issue is the protocol header.
- **Returning 412 for a wrong password:** obscures authentication failures and misdirects configuration fixes.
- **Comparing versions as strings:** can mistakenly accept or reject versions.
- **Defaulting to a version when the header is missing:** hides proxy/client bugs and creates inconsistent behavior.
- **Confusing provider 401 with platform 401:** tells the platform to change credentials when broker-to-provider is the broken side.
- **Always returning 403 for cross-tenant resources:** can leak resource existence.
- **Using 404 for every error:** prevents the platform from knowing whether the ID was wrong or denied by policy.
- **Checking permissions after calling the provider:** can cause unauthorized side effects.
- **Checking authentication only at the ingress:** internal requests or alternate routes can bypass protection.
- **Trusting `X-Broker-API-Originating-Identity` as credentials:** this header does not replace platform authentication.
- **Unsynchronized password rotation:** Cloud Controller keeps sending old credentials.
- **Disabling TLS verification to fix connection errors:** weakens security and masks the real cause.

## 13. Recurrence Prevention Process

When deploying or upgrading the broker, maintain the following checks:

1. Explicitly publish the supported OSB API version range.
2. Run contract tests for the lowest, highest, and unsupported versions.
3. Verify reverse proxies preserve `X-Broker-API-Version` and `Authorization`.
4. Store broker registration credentials in a secret store.
5. Maintain a synchronized credential rotation process between broker and platform.
6. Separate authentication, authorization, and business exception mapping.
7. Verify platform/tenant ownership before calling the backend.
8. Apply a consistent 403/404 policy to protect resource visibility.
9. Distinguish provider credentials from platform credentials.
10. Monitor 401/403/412 metrics and alert on unexpected spikes.
11. Test along the actual network path Cloud Controller uses.
12. Retest catalog and lifecycle flows after any security, ingress, or OSB dependency change.

## Conclusion

Requests rejected due to protocol version, authentication, or authorization represent three distinct error groups. HTTP 412 indicates the declared OSB API version is not supported by the broker; HTTP 401 means the broker could not verify the platform's credentials; HTTP 403 means the caller is authenticated but lacks permission. HTTP 404 may be used per policy to conceal the existence of resources belonging to other tenants.

In Spring Cloud Service Broker, inspect `X-Broker-API-Version`, the credentials Cloud Controller uses in the broker registration, the security filter chain, and ownership policies in the right order. Also distinguish platform-to-broker failures from broker-to-provider failures, since the two authentication paths have different credentials and error-handling behavior. OSB responses need a safe `description`, logs need sufficient correlation to investigate, and every rejected request must be verified not to cause unintended side effects.

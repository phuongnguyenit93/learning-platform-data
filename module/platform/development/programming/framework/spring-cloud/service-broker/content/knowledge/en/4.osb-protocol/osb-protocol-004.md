# X-Broker-API-Version and Protocol Version Verification

## Background

A service broker built according to the Open Service Broker API (OSB API) communicates with a platform over HTTP. The platform may be Cloud Foundry or a system integrating brokers to provide services on Kubernetes. Both sides must share the same understanding of the contract: which endpoints are called, how requests are structured, which responses are valid, and which protocol capabilities are permitted.

The OSB API uses the `X-Broker-API-Version` HTTP header so the platform declares the protocol version it is using when sending requests to the broker. The broker uses this information to determine whether the request falls within its compatibility range, especially when the broker relies on a feature introduced in a newer API version.

This header belongs to the **protocol between the Platform and the Service Broker**. It is not the broker application version, Spring Boot version, Spring Cloud Open Service Broker library version, catalog version, or a service plan version. Distinguishing these version types correctly helps avoid upgrading the wrong component or rejecting valid requests.

## 1. Header Structure and Meaning

Every request from the Platform to the Service Broker must include the `X-Broker-API-Version` header. The value follows the `MAJOR.MINOR` format, for example:

~~~http
X-Broker-API-Version: 2.17
~~~

Where:

- `MAJOR` is the major version number. A major change may introduce breaking changes to the contract.
- `MINOR` is the minor version number. Minor increments of the OSB API are designed to be additive, preserving compatibility with earlier minor versions.

The header value indicates the API version the Platform is using to construct the request. It does not assert that the broker has implemented every feature of that version. The broker needs to interpret the request according to the contract and compatibility policy it supports.

A common point of confusion is that the `/v2` path and the `X-Broker-API-Version` header serve different purposes:

| Component | Example | Meaning |
|---|---|---|
| Major version path | `/v2/catalog` | Endpoint group for OSB API major version 2 |
| Full version header | `X-Broker-API-Version: 2.17` | Major and minor version used by the Platform |
| Spring Cloud Open Service Broker version | E.g., dependency version in Gradle/Maven | Version of the library implementing the broker |
| Service plan version | ID or metadata managed by the broker | Configuration of the service tier chosen by the customer |

Therefore, the endpoint remains `GET /v2/catalog` while the Platform sends the header `X-Broker-API-Version: 2.17`. Do not change the path to `/v2.17/catalog` and do not use the dependency version as the header value.

## 2. Which Requests Include This Header?

The header is required on OSB API requests sent by the Platform to the broker, not just state-mutating operations. For example:

| Request Group | Example Endpoint | Version Header |
|---|---|---|
| Read catalog | `GET /v2/catalog` | Required |
| Provision service instance | `PUT /v2/service_instances/{instance_id}` | Required |
| Fetch service instance | `GET /v2/service_instances/{instance_id}` | Required |
| Update service instance | `PATCH /v2/service_instances/{instance_id}` | Required |
| Deprovision service instance | `DELETE /v2/service_instances/{instance_id}` | Required |
| Poll operation | `GET /v2/service_instances/{instance_id}/last_operation` | Required |
| Create binding | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Required |
| Delete binding | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Required |

The header is required even when the request only reads the catalog. Accordingly, version validation should not live solely inside provision or instance update controllers. The validation mechanism should be applied consistently across the entire OSB API endpoint surface.

Example catalog read request:

~~~http
GET /v2/catalog HTTP/1.1
Host: broker.example.internal
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Accept: application/json
~~~

Example provision request:

~~~http
PUT /v2/service_instances/db-instance-42?accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "database-service",
  "plan_id": "standard-plan",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "storage_gb": 20,
    "engine": "postgres"
  }
}
~~~

`2.17` in the examples is an illustrative value. In real integrations, use the value sent by the Platform and cross-check it against the OSB API version implemented by the broker.

## 3. Compatibility Rules Between Major and Minor Versions

### Major Version

The major version defines the contract generation. A major change can alter request/response structures or semantics in non-backward-compatible ways. A broker implementing endpoints under major version 2 must not implicitly treat another major version as equivalent.

When a new major version arrives, clearly evaluate:

- Whether the broker has the corresponding endpoints and data models.
- Whether processing rules, status codes, and error responses have changed.
- Which Platforms are calling the broker and which major versions they support.
- Whether to deploy parallel endpoints, translation adapters, or a coordinated upgrade.

Do not perform simple string comparisons or ignore the major component. If the major version falls outside the contract implemented by the broker, the request must not be processed as if it belonged to the current major version.

### Minor Version

Minor revisions of the OSB API are designed to be additive. A new minor version may add fields, headers, or protocol capabilities without changing the interpretation of parts that existed in prior versions.

This leads to an important principle: a broker should not reject every request solely because the minor number in the header is higher than the minor version the development team remembers or previously implemented. The header indicates the version the Platform is using; it is not a simple equality check against a Java library version number.

However, the broker may depend on a capability defined only in a newer minor version. When the Platform declares a version lower than required, the broker can return `412 Precondition Failed` and explain which API version the Platform needs to use. For example, if a broker business flow strictly relies on a field or behavior introduced in a newer minor version, the broker must verify that the Platform advertises a sufficiently new version before executing that flow.

### Do Not Turn Minor Version Into an Exact Match Key

A policy that accepts only exact `2.17` easily causes integration failures. A Platform running `2.16` may still send requests fully compatible with the broker; conversely, a Platform running `2.18` may send extra optional data that the broker does not need to use.

The policy should define:

1. Which major versions the broker actually supports.
2. The minimum version required for each feature the broker uses.
3. How to handle fields or behaviors added in newer minor versions.
4. Clear error messages when the Platform needs to upgrade its version.

If a feature does not depend on new protocol changes, the broker should continue processing under the compatible contract. If that feature is mandatory, the broker must reject the request before causing side effects and provide concrete upgrade guidance.

## 4. Version Verification Flow in the Broker

Validation should happen at the HTTP boundary or protocol layer, before controllers invoke business services. The goal is to reject non-compliant requests early while avoiding duplicated validation logic across use cases.

Recommended flow:

1. Read `X-Broker-API-Version` from the request.
2. Check whether the header is present.
3. Verify the value matches the `MAJOR.MINOR` format.
4. Parse both components into integers for comparison.
5. Verify the major version falls within the broker's supported range.
6. Verify the Platform meets the minimum version required by the feature the request uses.
7. Only after validation passes, forward the request to the controller/service for business processing.

### Missing or Malformed Header

The header is mandatory per the contract. If a request omits the header, the specification allows the broker to return `400 Bad Request` stating that the header is required. Malformed values must also be treated as invalid request data, with a message clear enough for operators to identify configuration issues on the Platform or proxy side.

Examples of values that do not match the `MAJOR.MINOR` format:

| Value | Issue |
|---|---|
| Missing header | Missing mandatory data |
| `2` | Missing minor component |
| `2.17.1` | Contains a patch component outside the two-part OSB API header format |
| `v2.17` | Contains a prefix not part of the described format |
| `two.seventeen` | Not two numeric components |
| `2.x` | Minor is not an integer |
| Empty string | No version value |

Do not parse this value as a floating-point number. Treating `2.10` as a decimal can misinterpret it as `2.1`, yielding wrong comparison results. Split the string on the dot, parse `major` and `minor` as integers, and verify the component count before comparing.

### Version Does Not Meet Broker Requirements

If the broker requires a capability available only in a newer API version and the Platform sends an older version, the broker can return `412 Precondition Failed`. The response should clearly state the current version and the minimum version required. The broker must run this check before mutating the database, creating provider resources, recording operations, or enqueuing jobs.

Illustrative response example:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{
  "error": "UnsupportedApiVersion",
  "description": "This broker operation requires OSB API version 2.17 or later. Update the Platform API version and retry."
}
~~~

The `UnsupportedApiVersion` error code here is a broker-chosen example; the critical part is that the status code and description help operations recognize the unmet version condition. Do not use `412` as a catch-all for every parse error or authentication failure.

## 5. Distinguishing 400, 401, 403, and 412

Errors at the protocol layer have different causes and require accurate responses so the Platform or operator can act on them:

| HTTP Status | When to Use | Resolution Path |
|---|---|---|
| `400 Bad Request` | Missing required header, malformed header, or malformed request | Fix the request, proxy config, or client |
| `401 Unauthorized` | Missing or invalid broker authentication credentials | Check credentials and authentication mechanism |
| `403 Forbidden` | Caller is authenticated but not permitted to perform the action | Check permissions and access policies |
| `412 Precondition Failed` | Broker requires a newer API version for the capability the request needs | Upgrade or configure the Platform to use an appropriate version |

`X-Broker-API-Version` is not a credential and does not prove caller identity. A request with a valid version must still go through authentication, authorization, and service instance ownership checks. Conversely, valid credentials do not make a request missing the version header valid.

## 6. Designing the Version Validator

Centralize header reading and validation logic into a shared component. Depending on application architecture, that component may be a filter, interceptor, argument resolver, or built-in support in the Spring Cloud Open Service Broker version in use.

A minimal design includes these parts:

- `ApiVersion`: immutable data type containing `major` and `minor`.
- `ApiVersionParser`: validates format and converts the header string into an `ApiVersion`.
- `ApiVersionPolicy`: defines supported major versions and minimum versions per capability.
- `ApiVersionFilter` or equivalent integration layer: reads the header, invokes the parser/policy, and emits the appropriate HTTP error.

The Java example below illustrates version parsing. This is modeling code, not a pre-built API class from Spring Cloud Open Service Broker:

~~~java
public record ApiVersion(int major, int minor)
        implements Comparable<ApiVersion> {

    public ApiVersion {
        if (major < 0 || minor < 0) {
            throw new IllegalArgumentException("Version parts must be non-negative");
        }
    }

    @Override
    public String toString() {
        return major + "." + minor;
    }

    @Override
    public int compareTo(ApiVersion other) {
        int majorComparison = Integer.compare(major, other.major);
        return majorComparison != 0
                ? majorComparison
                : Integer.compare(minor, other.minor);
    }

    public static ApiVersion parse(String value) {
        if (value == null || !value.matches("(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)")) {
            throw new IllegalArgumentException("Expected MAJOR.MINOR");
        }

        String[] parts = value.split("\\.", -1);
        try {
            return new ApiVersion(
                    Integer.parseInt(parts[0]),
                    Integer.parseInt(parts[1]));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Version part is out of range", ex);
        }
    }
}
~~~

Comparing two versions using integers gives accurate results:

~~~java
ApiVersion.parse("2.10").compareTo(ApiVersion.parse("2.9"));
// Positive result: 2.10 is newer than 2.9
~~~

After parsing, the policy can verify a specific capability:

~~~java
void requireVersion(ApiVersion platformVersion, ApiVersion minimum) {
    if (platformVersion.compareTo(minimum) < 0) {
        throw new PreconditionFailedException(
                "This operation requires OSB API " + minimum + " or later");
    }
}
~~~

The snippet above only illustrates the comparison. In a real application, exceptions must be translated into OSB API responses and combined with major version checks per policy. Also decide clearly whether an individual endpoint requires its own minimum version or the entire broker shares one baseline minimum.

### Example Filter at the HTTP Boundary

An illustrative filter can validate the header before requests enter controllers:

~~~java
public class OsbApiVersionFilter extends OncePerRequestFilter {

    private static final String HEADER = "X-Broker-API-Version";
    private final ApiVersionPolicy policy;
    private final ObjectMapper objectMapper;

    public OsbApiVersionFilter(
            ApiVersionPolicy policy,
            ObjectMapper objectMapper) {
        this.policy = policy;
        this.objectMapper = objectMapper;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws IOException, ServletException {

        String value = request.getHeader(HEADER);
        if (value == null || value.isBlank()) {
            writeError(response,
                    HttpServletResponse.SC_BAD_REQUEST,
                    "BadRequest",
                    "Missing required X-Broker-API-Version header");
            return;
        }

        final ApiVersion version;
        try {
            version = ApiVersion.parse(value.trim());
        } catch (IllegalArgumentException ex) {
            writeError(response,
                    HttpServletResponse.SC_BAD_REQUEST,
                    "BadRequest",
                    "X-Broker-API-Version must use MAJOR.MINOR format");
            return;
        }

        try {
            policy.validate(version, request.getRequestURI());
        } catch (PreconditionFailedException ex) {
            writeError(response,
                    HttpServletResponse.SC_PRECONDITION_FAILED,
                    "UnsupportedApiVersion",
                    ex.getMessage());
            return;
        }

        filterChain.doFilter(request, response);
    }

    private void writeError(
            HttpServletResponse response,
            int status,
            String error,
            String description) throws IOException {
        response.setStatus(status);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        objectMapper.writeValue(response.getOutputStream(),
                Map.of("error", error, "description", description));
    }
}
~~~

This is an architectural example and must be adapted for real applications. Imports for `ObjectMapper`, `MediaType`, and `Map` are omitted to focus on the processing flow. Limit the filter to OSB API routes, leave management/health-check routes untouched, and coordinate ordering with Spring Security so authentication error handling is not altered. Ensure the filter does not conflict with filters or version-checking mechanisms already registered by the framework. For brokers using Spring WebFlux, use `WebFilter` and reactive handling instead of Servlet `OncePerRequestFilter`.

## 7. Integrating with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides components to implement OSB API endpoints and contracts on Spring Boot. When integrating version verification, clearly identify which responsibilities the framework already handles and which belong to the application.

Implementation principles:

1. Check the documentation of the exact Spring Cloud Open Service Broker version in use to see how `X-Broker-API-Version` is supported.
2. Do not create custom controllers duplicating endpoints already registered by the framework.
3. If the framework already validates the header and rejects incompatible versions, configure policy at the supported extension point rather than adding a competing filter.
4. If the application needs to enforce feature-specific minimum versions, place the policy at the protocol layer or application boundary before invoking business logic.
5. Keep business services decoupled from HTTP headers. Translate version information into a normalized context or capability object if a use case truly needs to know it.

For example, `CatalogService` should not read `HttpServletRequest` directly to inspect headers. Determining whether a request complies with the protocol belongs to the HTTP/protocol layer. The catalog service simply provides the catalog according to the model managed by the application. Similarly, `ServiceInstanceService` focuses on provisioning, retrieving, updating, and deprovisioning after the request has passed protocol checks.

If a broker uses multiple adapters for Cloud Foundry and Kubernetes, each platform adapter may contribute its own context or policy. However, both must still follow the same OSB API versioning rules across the Platform-to-Broker boundary. The Kubernetes version, Cloud Foundry version, and OSB API version are three independent pieces of information.

## 8. Compatibility During Upgrades

When upgrading the broker or Spring Cloud Open Service Broker, the development team should maintain a compatibility matrix rather than just bumping dependency versions. An upgrade might update Java libraries without changing the OSB API advertised by the broker; it might also add new OSB API capabilities without changing the major version.

An internal policy table can be managed as follows:

| Attribute | Illustrative Example | Usage |
|---|---|---|
| Supported major | `2` | Reject majors outside the implemented contract |
| Lowest minor for core features | `2.13` | Ensure the Platform has the minimum required capabilities |
| Lowest minor for advanced features | `2.17` | Require only when a request actually needs that feature |
| Spring library version | Specific dependency value | Manage compatibility at the Java/framework layer |
| Catalog version | Broker-managed service/plan info | Manage advertised offerings |

The numbers in the table only illustrate how to organize policy, not a claim that every broker must support those versions. Actual values must be based on the OSB API features the broker uses and the capabilities of integrated Platforms.

### Safe Upgrade Principles

- Read release notes and OSB API changes before adopting new features.
- Maintain compatibility with older minor versions when the broker does not depend on new features.
- Raise the minimum version only when there is a specific protocol reason.
- If the minimum version must be raised, notify Platform operations teams clearly before deployment.
- Test requests from every supported Platform version, including catalog, provision, update, deprovision, binding, and polling.
- Roll out environment by environment, monitor `400` and `412` errors, and expand only afterward.
- Prepare a rollback plan in case the Platform cannot upgrade yet or a proxy strips headers.

## 9. Common Implementation Pitfalls

### Proxies or Ingresses Stripping Headers

A request that carries the header at the Platform side but arrives at Spring Boot without it may indicate a reverse proxy is not forwarding custom headers. Check forwarding configuration, gateway routes, and safe metadata logs on both sides. Never log all request headers if they may contain credentials.

### Parsing Versions as Floating-Point Numbers

Comparing `2.10` with `2.9` as `double` values can yield incorrect version comparisons. Parse into two integers and compare major first, then minor.

### Accepting Only a Single Minor Version

Checking exact string equality like `value.equals("2.17")` causes the broker to reject compatible requests. Model supported majors and per-capability minimum requirements instead.

### Returning the Wrong Status Code

Missing headers or malformed requests belong in `400`. When the broker needs a newer API version for a mandatory capability, `412 Precondition Failed` is the appropriate response. Never use `401` or `403` to report version errors.

### Checking Version After Creating Resources

If the broker creates a database or records an operation before discovering the Platform does not meet the required version, the system can leave behind orphaned resources. Validate headers and policy before any business side effects.

### Confusing Library Version with Protocol Version

Upgrading `spring-cloud-open-service-broker` to a newer version does not automatically mean changing the header value sent by the Platform. The two versions are managed independently and must be tracked separately in configuration, deployment docs, and tests.

## 10. Testing and Observability

Version testing should cover valid cases, format errors, and compatibility conditions:

| Case | Expected Outcome to Verify |
|---|---|
| Valid header, compatible features | Request proceeds to controller/service |
| Missing header | `400 Bad Request` per broker policy |
| Empty or malformed header | Request rejected before business logic |
| Unsupported major version | Broker does not process as current major |
| Minor lower than feature requirement | `412 Precondition Failed` with upgrade guidance |
| Newer minor, no dependency on new features | Broker still processes the compatible contract |
| Proxy forwards request | Header reaches the application intact |
| Invalid-version request calls provision | No instance created, no operation recorded, no provider called |

Integration tests should send real HTTP requests through broker endpoints rather than only calling the parser directly. This verifies that headers are read properly after security filters, test reverse-proxy setups, and routers. For resource-mutating flows, inspect repositories and mock providers to confirm rejected requests produce zero side effects.

For observability, record:

- Request counts by major/minor version and endpoint.
- Request counts with missing or malformed headers.
- `412` response counts by endpoint and policy reason.
- Observed Platform versions over time to plan upgrades.
- Trace ID or request identity to correlate requests with logs, if the Platform sends the corresponding header.

Do not place `instance_id`, tenant IDs, or arbitrary header values into high-cardinality metric labels. Do not log credentials, tokens, or full sensitive headers. Version information can support operations and metrics, but it does not replace authentication or authorization.

## 11. Implementation Checklist

- [ ] All OSB API endpoints receive and validate `X-Broker-API-Version`.
- [ ] The header is parsed in `MAJOR.MINOR` format using integers.
- [ ] The policy distinguishes major versions from minor versions.
- [ ] Compatible minor versions are handled according to the additive principle of the OSB API.
- [ ] `412` is returned only when the Platform requires a newer version for a capability the broker depends on.
- [ ] Missing headers or malformed requests are handled with `400`.
- [ ] Version validation occurs before any side effects.
- [ ] Proxies and ingresses preserve headers when forwarding requests.
- [ ] The OSB API version is never conflated with library or catalog versions.
- [ ] Integration tests cover valid requests, missing headers, malformed headers, and unsupported versions.
- [ ] Safe metrics and logs exist to detect older Platforms before raising the minimum version.

## Conclusion

`X-Broker-API-Version` is the signal allowing the broker to understand which contract version the Platform is using. The broker must require this header on all OSB API requests, parse `MAJOR.MINOR` accurately, check compatibility before invoking business logic, and return appropriate errors when conditions are not met. A sound policy preserves compatibility across minor versions and only requires Platform upgrades when a feature genuinely depends on a newer version, making integrations with Cloud Foundry, Kubernetes, and other platforms more reliable.

## References

- [Open Service Broker API Specification — API Version Header](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#api-version-header)
- [Spring Cloud Open Service Broker — GitHub project](https://github.com/spring-cloud/spring-cloud-open-service-broker)

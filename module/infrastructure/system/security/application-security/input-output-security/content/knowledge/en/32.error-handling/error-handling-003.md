# Preventing Disclosure of Stack Traces, Paths, and Dependency Versions

When an application encounters an error, technical details help developers find the root cause faster. Stack traces, filesystem paths, package names, and dependency versions are often very useful during internal investigation. However, if those details are returned directly to users or written to an unprotected observability channel, the application can expose system architecture, data locations, underlying technologies, and components that may carry known vulnerabilities.

Secure error handling must separate caller-facing information from operations-facing information. Public responses should contain only a stable error code, an appropriate message, and a correlation ID for support. Stack traces and technical details are stored in internal systems with access control, retention, and redaction. Paths and dependency versions should only be provided in authenticated administrative or support contexts when genuinely necessary.

This lesson falls within the scope of application output data controls. The focus is on preventing stack traces, paths, and dependency versions from leaking through APIs, error pages, headers, logs, source maps, diagnostic endpoints, or messages, while retaining enough internal information for incident investigation.

## Expected Outcomes

After this lesson, developers can:

- Distinguish public error information from internal diagnostic information.
- Design stable error responses free of stack traces or environment details.
- Map internal exceptions to appropriate HTTP statuses and error codes.
- Protect filesystem paths, source paths, storage paths, and query paths.
- Reduce dependency version leakage through headers, error pages, metadata, and diagnostic endpoints.
- Log stack traces internally with proper redaction and access controls.
- Use correlation IDs to link responses to logs without sending sensitive data.
- Handle errors consistently across REST, GraphQL, WebSocket, webhooks, and background jobs.
- Test responses, headers, logs, and production artifacts to detect leaks.

## 1. Why Are Stack Traces, Paths, and Dependency Versions Sensitive?

An improperly handled error can expose a great deal of unintended information.

### 1.1 Stack Traces

Stack traces typically contain:

- Internal class, method, function, and module names.
- Source code paths and deployment directory layouts.
- Package and dependency names.
- Framework, runtime, or library versions.
- Function call order and boundaries between services.
- Internal query, template, or operation names.
- Sometimes input values, tokens, or data inside exception messages.

This information can help outsiders understand the architecture, identify frameworks, discover endpoints, or spot vulnerable versions. Stack traces can also contain request-influenced data if an exception is constructed from input.

### 1.2 Filesystem Paths and Source Paths

Paths such as:

~~~text
D:\apps\customer-portal\releases\2026-12\src\billing\invoice-service.ts
/opt/company/service/current/app/controllers/export.py
/home/build-agent/work/project/node_modules/some-library/index.js
~~~

can disclose:

- The operating system and filesystem organization.
- Product, project, tenant, or environment names.
- User accounts or build machine names.
- Locations of source code, deployment directories, and dependencies.
- Storage layouts or where user files reside.
- Internal paths that may appear in configuration or logs.

Paths can also contain usernames, IDs, private filenames, or client-supplied segments. Returning paths in responses can disclose much more than a simple error notice.

### 1.3 Dependency Versions

Framework and library versions can help attackers cross-reference public advisories or CVEs. Common leak sources:

- Server or X-Powered-By headers.
- Default error pages from frameworks or reverse proxies.
- Exception messages containing package names and versions.
- HTML comments, asset metadata, or debug banners.
- Source maps and chunk names.
- Health, diagnostics, or environment endpoints.
- Public APIs returning unrestricted build manifests, package metadata, or SBOMs.
- Logs or traces shared externally.

Exposing a version does not automatically prove a system is exploitable. Nevertheless, it lowers reconnaissance effort and helps attackers narrow attack paths. The goal is to minimize unnecessary information on public surfaces while maintaining a complete inventory in internal management systems.

## 2. Separating Public Error Responses from Internal Diagnostics

Do not use an exception object directly as a response. Exceptions are created for technical purposes, not as API contracts.

A public error response should have a small, stable structure:

~~~json
{
  "error": {
    "code": "request_failed",
    "message": "Unable to complete the request.",
    "requestId": "req_01JEV8Q2H5M6"
  }
}
~~~

Fields may include:

- A stable code for client handling.
- A short message containing no internal details.
- A request ID or correlation ID for lookup support.
- Filtered validation fields if the error is invalid input and the contract permits it.

Do not include in default responses:

- Stack traces.
- Exception classes or package names.
- Absolute paths or source file paths.
- SQL queries, connection strings, or internal hostnames.
- Dependency versions or runtime versions.
- Environment variables.
- Tokens, cookies, API keys, or secrets.
- Full request/response contents.
- Internal table, schema, or storage key names.

### 2.1 Public Error Codes and Messages

Error codes should reflect the contract-level error category, for example:

| Scenario | Typical HTTP Status | Public Error Code |
|---|---:|---|
| Invalid input | 400 or 422 | invalid_request |
| Unauthenticated | 401 | authentication_required |
| Insufficient permission | 403 or 404 per policy | access_denied |
| Resource not found | 404 | resource_not_found |
| State conflict | 409 | state_conflict |
| Too many requests | 429 | rate_limited |
| Unexpected error | 500 | internal_error |
| Dependent service temporarily unavailable | 502, 503, or 504 | dependency_unavailable |

Select statuses per HTTP semantics and the API contract. Do not return 200 with an error object for server errors merely to avoid displaying errors on the client. Do not return 500 for every case if callers need to know whether input was invalid or permission was denied.

Public messages should help callers understand the next step without revealing sensitive technical causes. For example, "Unable to complete the request. Please try again later." suits unexpected internal errors; validation errors can indicate the field and validation rule if doing so does not expose internal policies.

### 2.2 Do Not Echo Exception Messages

Exception messages may contain:

- Non-existent file paths.
- Table or column names.
- Input values.
- Dependent service URLs.
- Hostnames or ports.
- Package versions.
- Content from external systems.

Do not use err.message directly as the response message. Map known exception types to application-defined public messages. Unrecognized exceptions must fall through to a generic internal error.

## 3. Centralized Exception Handler

Applications should have a centralized error-handling point per transport. The handler performs these tasks:

1. Receive exceptions from routes, middleware, or services.
2. Classify known errors.
3. Determine HTTP status and public error code.
4. Generate or retrieve the correlation ID.
5. Record internal diagnostics per policy.
6. Build the public response DTO.
7. Never return stack traces or exception objects.

Express-style example:

~~~ts
app.use((err, req, res, next) => {
  const requestId = req.id ?? createRequestId();

  if (res.headersSent) {
    return next(err);
  }

  const publicError = mapToPublicError(err);

  logger.error({
    requestId,
    error: err,
    route: req.route?.path,
    method: req.method
  }, "Request failed");

  res.status(publicError.status).json({
    error: {
      code: publicError.code,
      message: publicError.message,
      requestId
    }
  });
});
~~~

This is an illustrative example. Ensure the logger does not automatically serialize requests, headers, or contexts containing secrets; internal error objects must only be written to controlled sinks. If the response has already started sending, do not attempt to append an error JSON to the same response; handle the connection per the framework.

### 3.1 Handling Known and Unexpected Errors

Define business error types with stable codes:

- ValidationError.
- AuthenticationError.
- AuthorizationError.
- NotFoundError.
- ConflictError.
- RateLimitError.
- DependencyUnavailableError.

The handler maps known types to public statuses and messages. For unexpected exceptions, return internal_error and record internal diagnostics.

Do not rely on string matching against err.message to decide permissions or statuses. Use error types, internal error codes, or explicit results from services.

### 3.2 Prevent Exceptions from Hitting Default Fallbacks

Many frameworks include very detailed development error pages. If production accidentally leaves debug mode enabled or lacks an exception handler, the framework may return stack traces, source snippets, and environment metadata.

Verify:

- Debug mode is disabled in production.
- Error handlers are registered in the proper order.
- Errors occurring before the router, inside the router, and after the response are all handled.
- Reverse proxies and API gateways do not replace responses with debug pages.
- Static error pages do not contain build paths or versions.
- Fallback handlers do not serialize raw exceptions.

## 4. Never Expose Filesystem Paths

Paths frequently appear in exceptions from file APIs, template engines, archive extractors, image processors, upload/download services, and third-party libraries.

Dangerous response example:

~~~json
{
  "error": "ENOENT: no such file or directory, open '/srv/app/releases/42/private/tenant-a/invoice.pdf'"
}
~~~

This response discloses the storage layout, release directory, tenant name, and filename. Replace it with a public error:

~~~json
{
  "error": {
    "code": "resource_unavailable",
    "message": "The requested document cannot be accessed.",
    "requestId": "req_01JEV8Q2H5M6"
  }
}
~~~

### 4.1 Do Not Simply Strip a Path Prefix with Replace

A weak fix is searching for and removing a prefix like /srv/app and returning the rest. Paths can take many forms, separators, symlinks, encodings, or contain other sensitive information. Exception messages also contain components beyond the path.

Do not try to turn technical exceptions into public messages using regex. Generate separate public messages by error code and keep raw diagnostics in internal channels.

### 4.2 User-Supplied Paths

If an error occurs while processing a client-sent filename or path, do not echo raw input in the response. Filenames can contain CR/LF, control characters, path traversal payloads, or personal data.

If you need to indicate the erroneous field, return a fixed schema field name, such as fileName, along with code invalid_value. Do not return raw paths, absolute paths, or server-canonicalized strings.

### 4.3 Prevent Path Leaks Across All Surfaces

Audit places that may contain paths:

- API error bodies.
- HTML error pages.
- Headers or redirect URLs.
- Download responses and Content-Disposition.
- GraphQL errors/extensions.
- WebSocket error frames.
- Webhook delivery failures.
- Logs sent to SaaS or partners.
- Trace attributes and exception telemetry.
- Admin dashboards, support exports, and audit records.

An endpoint may be safe in its primary response while still leaking paths in error details or externally sent telemetry.

## 5. Never Expose Dependency Versions and Runtime Metadata

Dependency versions can leak unintentionally when frameworks or middleware automatically add headers, error pages, or diagnostics.

### 5.1 HTTP Headers

Check common headers:

- Server.
- X-Powered-By.
- X-AspNet-Version or similar platform headers.
- Custom headers containing framework/build versions.
- Proxy or gateway headers disclosing product/version.

Disable or minimize unnecessary details in web server, framework, and reverse proxy configurations. Do not patch only application code if a proxy still injects headers.

Do not strip security headers because they are not version disclosures. Retain protective headers such as Content-Security-Policy, Strict-Transport-Security, X-Content-Type-Options, and Referrer-Policy per policy.

### 5.2 Error Pages and Debug Endpoints

Check default error pages of:

- Application frameworks.
- Reverse proxies.
- Web servers.
- API gateways.
- Database adapters.
- Message broker dashboards.
- Object storage gateways.

Do not leave endpoints such as environment dumps, debug toolbars, runtime diagnostics, actuator environments, package listings, or dependency reports publicly accessible without proper authentication and authorization.

Public health endpoints should return only the minimal status needed for load balancers. Version details, build commits, dependency inventories, and environment metadata belong in protected operational endpoints or internal inventory systems.

### 5.3 Hiding Versions Does Not Replace Patch Management

Hiding versions does not remove vulnerabilities from dependencies. If a package has a CVE, attackers can infer versions via behavior, fingerprinting, or errors even when headers are stripped.

Simultaneously ensure:

- Maintain an internal dependency inventory/SBOM.
- Track advisories and CVEs.
- Update dependencies through a defined process.
- Scan artifacts and lockfiles.
- Remove unused packages.
- Control transitive dependencies.
- Run regression tests after upgrades.

Do not rely on security through obscurity as a primary control. Reducing version disclosure limits reconnaissance; patching and secure configuration address the root cause.

## 6. Where Should Stack Traces Be Stored?

Stack traces are highly valuable in incident investigation, but belong in internal observability systems.

Options:

- Access-controlled application logs.
- Dedicated error tracking services.
- Distributed tracing backends.
- Incident management systems.
- Purpose-built secure support bundles.

Do not send stack traces by default to clients, public notification emails, analytics, or message consumers that do not need them.

### 6.1 Structured Logging

Logging by structured fields aids filtering and redaction:

~~~json
{
  "timestamp": "2026-12-12T12:00:00Z",
  "level": "error",
  "event": "request_failed",
  "requestId": "req_01JEV8Q2H5M6",
  "route": "/api/invoices/:invoiceId",
  "method": "GET",
  "errorCode": "STORAGE_READ_FAILED",
  "exceptionType": "StorageReadError"
}
~~~

Internal sinks can store full stack traces per policy. The illustrative log event above omits paths and parameter values. If paths are needed for investigation, store them in protected, redacted fields with appropriate retention.

### 6.2 Redaction Before Shipping Logs

Redact fields that could contain:

- Authorization headers, cookies, and bearer tokens.
- Passwords, API keys, session IDs, and reset tokens.
- Sensitive query parameters.
- Request bodies or response bodies.
- Filenames, paths, or personal data.
- Dependency connection strings and credentials.

Redaction should occur near log creation or at a collector with explicit policies. Never rely on human log readers to manually ignore sensitive data.

### 6.3 Access Control and Retention

Stack traces can disclose source paths, dependency versions, and business logic. Protect logs with:

- SSO/MFA and role-based access.
- Access scoped by service/team.
- Auditing of log views or exports.
- Retention aligned with investigation purpose.
- Encryption in transit and at rest.
- Controls on exporting and sharing support bundles.
- Redaction before sending to vendors.
- Procedures for handling logs that accidentally capture secrets.

Do not retain diagnostics indefinitely simply because storage is cheap. Retention periods must match data and investigation policies.

## 7. Correlation IDs: Supporting Investigation Without Exposing Details

Correlation IDs or request IDs allow callers to provide a reference code when reporting errors. Operators use that code to locate the corresponding internal logs.

Response:

~~~json
{
  "error": {
    "code": "internal_error",
    "message": "An error occurred while processing the request.",
    "requestId": "req_01JEV8Q2H5M6"
  }
}
~~~

Rules:

- Generate a new ID at a trusted edge if the request lacks a valid ID.
- If accepting an ID from outside, validate length and character set.
- Do not use client-sent IDs as proof of authentication or access rights.
- Propagate the ID across services and message metadata per contract.
- Do not embed paths, emails, tokens, or personal data inside IDs.
- Do not return stack traces simply because the caller provided a request ID.

Correlation IDs must be unique enough for lookup without carrying business data. Disallow CR/LF or control characters to prevent log forging.

## 8. Error Handling Across Different Transports

REST APIs are not the only surface capable of leaking diagnostics.

### 8.1 Server-Rendered HTML Pages

Production error pages should display a generic message, a support code, and appropriate navigation links. Never render exception messages or debug template pages.

Do not place stack traces inside HTML comments, hidden elements, or JavaScript state. Users can inspect page source and DOM.

### 8.2 GraphQL

GraphQL typically has an errors field and possibly extensions. Never return exception objects, stack traces, or debug extensions in production.

Public errors can include a generic message, a stable code, and a request ID. Resolver details, SQL, or paths stay exclusively in internal logs.

Check partial data responses as well: a failing field resolver may return errors alongside data. Ensure extensions do not accidentally include dependency versions or stack traces.

### 8.3 WebSocket and Server-Sent Events

Error frames need a clear schema containing only code/message/request ID. Do not send raw exceptions or stack traces over sockets.

Do not allow clients to enable debug mode via query parameters or message fields. Debug channels, if needed, must be separately authenticated and authorized.

### 8.4 Webhooks and Message Queues

When reporting errors to consumers or partners, include only the information they need to retry or handle the failure. Do not include stack traces, internal paths, connection strings, or dependency versions in error payloads.

For dead-letter queues, diagnostics can reside in access-controlled internal metadata. Original payloads may contain sensitive data; apply retention, encryption, and redaction per policy.

### 8.5 Background Jobs

Job failures are often displayed on operational dashboards. Dashboards require authentication, authorization, and auditing. Do not include stack traces in notifications sent to end users or public emails.

If a user needs to know an export failed, return a generic status and a request/job ID. Operators investigate details in internal systems.

## 9. Source Maps, Debug Artifacts, and Build Metadata

Source maps allow error monitoring to map minified stack traces back to source code. If exposed publicly without control, they can disclose source paths, filenames, internal code, and dependency structures.

- Do not publish source maps publicly unless required.
- Upload source maps to private error monitoring with restricted access.
- Do not allow public URLs to access .map files outside policy.
- Check sourceMappingURL comments in bundles.
- Strip sourceRoot or metadata containing build agent paths when unnecessary.
- Do not include secrets or environment variables in source maps.
- Inspect production artifacts, not just source repositories.

Build metadata such as commit hashes, build timestamps, or release IDs can be helpful for operations. Expose only what is necessary without package inventories or paths. Detailed endpoints must be protected.

## 10. Dependency Inventory and SBOM

Operations teams need to know exactly which dependencies are running to assess vulnerabilities. Maintaining an internal inventory is essential, but does not require publicly exposing the full list.

Good practices:

- Generate SBOMs from artifacts or the build process.
- Store SBOMs in an access-controlled artifact repository.
- Track direct and transitive dependencies.
- Associate versions with releases/deployments.
- Scan advisories and CVEs.
- Manage support lifecycles of runtimes and frameworks.
- Do not expose public endpoints returning package lists or lockfiles.
- Grant permissions to security/operations based on duty.

If a customer requires an SBOM by contract or regulation, deliver it through an authenticated channel scoped accurately to the product. Do not let version disclosure reduction hinder transparency or compliance.

## 11. Error Details Can Create Information Oracles

Even without returning stack traces, overly detailed differences between responses can help attackers infer internal state.

Examples:

- One ID returns "file does not exist," while another returns "file exists, but access denied."
- An endpoint clearly distinguishes database timeout, missing table, and connection refused.
- A message reveals a tenant, account, or dependent service name.
- A response indicates whether a specific package or feature is installed.

Not every difference needs to be hidden. Evaluate whether the information enables enumeration, resource discovery, or security state inference.

For sensitive resources, returning 404 for both non-existent and unauthorized objects can reduce ID probing. For ordinary validation errors, clear messages may be necessary for UX. Policies must be consistent and grounded in the threat model.

Do not turn every error into "Internal Server Error"; provide sufficient public semantics without disclosing implementation details.

## 12. Example Error Mapping Design

A mapper layer can classify internal errors:

~~~ts
type PublicError = {
  status: number;
  code: string;
  message: string;
};

function mapToPublicError(err: unknown): PublicError {
  if (err instanceof ValidationError) {
    return {
      status: 400,
      code: "invalid_request",
      message: "Invalid request data."
    };
  }

  if (err instanceof NotFoundError) {
    return {
      status: 404,
      code: "resource_not_found",
      message: "Resource not found."
    };
  }

  if (err instanceof AuthorizationError) {
    return {
      status: 403,
      code: "access_denied",
      message: "You do not have permission to perform this action."
    };
  }

  if (err instanceof DependencyUnavailableError) {
    return {
      status: 503,
      code: "dependency_unavailable",
      message: "Service temporarily unavailable."
    };
  }

  return {
    status: 500,
    code: "internal_error",
    message: "An error occurred while processing the request."
  };
}
~~~

The mapper never puts err.message into the response. The handler can log the full exception to an internal sink after redaction, then return the public error with the request ID.

If an error contains sensitive data or paths, do not forward the raw object to SaaS logs before applying policy. Build a separate log event with selected fields, or use a tested redacting serializer/logger.

## 13. Testing for Non-Disclosure of Diagnostics

Testing must inspect multiple surfaces, not just JSON bodies.

### 13.1 Response Bodies

Use error-inducing fixtures containing fake stack traces, fake paths, and fake dependency versions. Assert those strings do not appear in:

- JSON responses.
- HTML responses.
- GraphQL errors/extensions.
- WebSocket error frames.
- Webhook failure payloads.
- Job status APIs.

Example assertions:

~~~ts
expect(response.body.error).toMatchObject({
  code: "internal_error",
  requestId: expect.any(String)
});

const serialized = JSON.stringify(response.body);
expect(serialized).not.toContain("node_modules");
expect(serialized).not.toContain("C:\\");
expect(serialized).not.toContain("at Object.");
expect(serialized).not.toContain("version");
~~~

Test strings should be dedicated sentinels, never real secrets. Do not check only a single fixed phrase; test multiple path styles and stack formats.

### 13.2 HTTP Headers and Error Pages

Verify:

- No Server/X-Powered-By containing detailed versions outside policy.
- Error pages contain no framework debug banners.
- No stack traces in HTML source or comments.
- Required security headers remain present.
- Proxies/gateways do not inject default error pages with versions.
- Content-Type and status codes are accurate.

### 13.3 Internal Logs

Verify the converse: necessary diagnostics must be logged to configured internal sinks with request IDs and proper access controls.

- Stack traces are logged for internal errors per policy.
- Tokens/cookies/passwords do not appear.
- Sensitive paths are redacted or protected.
- Sensitive query parameters are not logged.
- Log events include error code, service, and timestamp.
- Correlation IDs link responses to traces.
- No CR/LF can forge log lines.

Never test by requesting production to return stack traces. Use test environments and sentinel data.

### 13.4 Build and Dependency Disclosure

- Scan public assets for source maps.
- Check sourceMappingURL and sourceRoot.
- Verify public endpoints do not serve package.json, lockfiles, or internal SBOMs.
- Check headers from both application servers and reverse proxies.
- Verify debug/diagnostic endpoints require authentication.
- Confirm dependency inventory remains stored internally.
- Verify dependency errors do not leak versions in responses.

## 14. Common Implementation Mistakes

- **Returning err.message directly:** exceptions may contain paths, SQL, hosts, or versions.
- **Returning stack traces only in staging:** staging may still be externally accessible or hold real data.
- **Only disabling debug banners:** other handlers may still return exceptions.
- **Stripping one path prefix via regex:** misses other path styles and sensitive info outside paths.
- **Hiding Server header while keeping X-Powered-By:** versions can still leak through other headers.
- **Checking only JSON APIs:** HTML, GraphQL, WebSocket, and job status may still leak.
- **Logging full requests/responses:** tokens, cookies, and personal data can appear.
- **Sending stack traces to error SaaS without redaction:** unexpectedly widens diagnostic recipients.
- **Public source maps:** expose source paths and internal code.
- **Uncontrolled public SBOMs or lockfiles:** aids dependency fingerprinting.
- **Stripping all diagnostics:** makes incidents hard to investigate and lengthens resolution time.
- **Using a generic response for all errors:** can hide status codes and semantics needed by clients.
- **Believing version hiding replaces patching:** dependencies can still contain vulnerabilities.
- **Allowing clients to toggle debug via query/header:** creates a self-service disclosure mechanism.

## 15. Pre-Release Checklist

- [ ] Production debug mode is disabled.
- [ ] Centralized exception handler covers all request paths.
- [ ] Public responses use error DTOs and stable codes.
- [ ] No stack traces, exception objects, or raw exception messages returned.
- [ ] No absolute filesystem paths, source paths, or storage paths returned.
- [ ] Raw user paths/filenames are not echoed in error responses.
- [ ] No SQL, connection strings, hostnames, or environment variables returned.
- [ ] No dependency/runtime versions leaked via headers or error pages outside policy.
- [ ] Servers, proxies, and gateways checked for header disclosure.
- [ ] Debug, environment, diagnostics, and package endpoints are protected.
- [ ] Source maps and build metadata are governed by an access policy.
- [ ] SBOM/dependency inventory is kept internal and accessible to security/operations.
- [ ] Internal logs capture necessary stack traces with redaction applied.
- [ ] Logs/traces contain no tokens, cookies, passwords, or sensitive request bodies.
- [ ] Correlation IDs are validated and safely propagated.
- [ ] REST, GraphQL, WebSocket, webhooks, and background jobs apply appropriate error policies.
- [ ] Caches and error pages do not leak another user's responses.
- [ ] Sentinel tests exist for stack traces, paths, and dependency versions.
- [ ] Tests exist for headers, HTML source, source maps, and diagnostic endpoints.
- [ ] Access control, auditing, and retention are enforced on logs/error tracking.
- [ ] Dependencies are patched per inventory rather than relying on version hiding.

## Conclusion

Stack traces, paths, and dependency versions are necessary for operations but should not automatically appear in public responses. Map exceptions to stable error codes/messages, return a correlation ID, and retain diagnostics in internal logs or tracing with redaction, access control, and retention. Check headers, error pages, GraphQL, WebSockets, webhooks, source maps, build metadata, and diagnostic endpoints. Reducing version disclosure limits reconnaissance, but does not replace inventory management, vulnerability scanning, and patching. The goal is for callers to receive enough information to handle requests while operations retain sufficient evidence to investigate without exposing system structure.
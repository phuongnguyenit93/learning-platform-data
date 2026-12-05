# HeaderHttpSessionIdResolver and Exchanging Session Identifiers via HTTP Headers

Spring Session needs a way to identify the current session on each HTTP request. For traditional browsers, the common approach is sending the session ID via a cookie. For REST applications, mobile apps, or JavaScript clients that manage credentials themselves, the session ID can be transmitted in an HTTP header. Spring Session provides `HeaderHttpSessionIdResolver` to handle this exchange.

The resolver only determines **reading the session ID from the request header and writing the session ID to the response header**. It does not authenticate users, grant access permissions, or replace the session repository. The repository can still be Redis or JDBC; `SessionRepositoryFilter` still connects the Servlet API to the repository. The difference lies in how the client sends and receives the session identifier.

## 1. Role of HttpSessionIdResolver

In Servlet integration, Spring Session uses the `HttpSessionIdResolver` interface to abstract how the session ID is transmitted between the client and the server. This interface defines three main operations:

| Method | Responsibility |
|---|---|
| resolveSessionIds(request) | Read one or more session IDs from the current request |
| setSessionId(request, response, sessionId) | Send the session ID back to the client when the identifier needs to be created or updated |
| expireSession(request, response) | Notify the client that the session identifier should be removed |

`CookieHttpSessionIdResolver` performs these operations using cookies. `HeaderHttpSessionIdResolver` performs them using HTTP headers.

When using headers, the client typically sends a header in the request, such as `X-Auth-Token`, containing the session ID. The server reads that value and uses the repository to look up the session. If the request creates a new session, Spring Session can write the session ID to a response header so the client can store it and use it for subsequent requests.

A header resolver does not store session data. Nor does it turn the session ID into a JWT or OAuth access token. The header value is simply an identifier for Spring Session to find the session in the repository.

## 2. Default Header and Creating the Resolver

`HeaderHttpSessionIdResolver` provides the `xAuthToken()` factory method to use the default `X-Auth-Token` header (HTTP header names are case-insensitive). You can use a custom header name with the `header(String)` factory method.

Java configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class SessionIdConfiguration {

    @Bean
    public HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
~~~

If you want a header name that is more explicit for an internal API, you can choose a custom name:

~~~java
@Bean
public HttpSessionIdResolver httpSessionIdResolver() {
    return HeaderHttpSessionIdResolver.header("X-Session-Id");
}
~~~

When Spring Session detects an `HttpSessionIdResolver` bean, that resolver is used to exchange session IDs in Servlet integration. Therefore, verify that the bean is registered in the application context and configured alongside `SessionRepositoryFilter`.

The example above selects one resolver for the application. When switching from cookies to headers, existing clients must be updated to send and receive the new header. Do not assume Spring Session automatically reads both cookies and headers just because both resolver types exist in the library. If you genuinely need to support multiple client types concurrently, you must design a composite resolver with explicit precedence and conflict-handling rules.

## 3. Session ID Exchange Flow

The flow can be divided into two directions: the server issuing the ID and the client sending the ID back.

### 3.1. Server Issues the ID When Creating a Session

On the first request, the client does not yet have a session ID, so it sends no identifier header. An endpoint calling `request.getSession()` can cause a new Servlet session to be created. Spring Session saves the session via the repository and the resolver writes the ID to the response header.

Controller example:

~~~java
@RestController
@RequestMapping("/api")
public class SessionController {

    @GetMapping("/session")
    public Map<String, Object> getSession(HttpServletRequest request) {
        HttpSession session = request.getSession();

        Integer visits = (Integer) session.getAttribute("visits");
        visits = visits == null ? 1 : visits + 1;
        session.setAttribute("visits", visits);

        return Map.of(
            "sessionCreated", session.isNew(),
            "visits", visits
        );
    }
}
~~~

When the client calls the endpoint for the first time, the response might include:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Auth-Token: <session-id>
~~~

The `session-id` placeholder is illustrative, not a fixed string. The actual session ID is generated by Spring Session/the repository and must be treated as an authentication secret.

### 3.2. Client Sends the ID Back in Subsequent Requests

After receiving the response header, the client stores the ID according to the platform's security policy. Each subsequent request sends the same header back:

~~~http
GET /api/session HTTP/1.1
Host: api.example.test
X-Auth-Token: <session-id>
~~~

`HeaderHttpSessionIdResolver` reads the header value and supplies the ID to Spring Session. `SessionRepositoryFilter` uses that ID to look up the session in Redis or JDBC. The controller receives the same `HttpSession` context and can read the `visits` attribute stored in the previous request.

If the ID does not exist, has an invalid format for the repository, or the session has expired, the request will not restore the old session. The application may create a new session if the endpoint calls `getSession()` and policy allows it. For endpoints that only inspect the current session, use `getSession(false)` to avoid accidentally creating a new session.

### 3.3. Overall Flow

    Client has no session ID yet
             |
             | GET /api/session
             v
    Spring Session filter
             |
             | No ID found in request
             v
    Controller creates HttpSession
             |
             v
    SessionRepository (Redis / JDBC)
             |
             | Save session data
             v
    Response: X-Auth-Token: <session-id>
             |
             v
    Client stores session ID
             |
             | Next request sends X-Auth-Token
             v
    Spring Session filter reads header
             |
             | Load session by ID
             v
    Controller continues using the same HttpSession

The key point is that the response header must be read and retained by the client. If the client does not receive or does not resend the ID, the server cannot associate those requests with the same session.

## 4. Client Configuration

The client must perform two tasks: read the session ID from the response header and send it in the header of the next request. JavaScript example with the Fetch API:

~~~javascript
let sessionId = null;

async function callSessionApi() {
    const headers = {};

    if (sessionId) {
        headers["X-Auth-Token"] = sessionId;
    }

    const response = await fetch("/api/session", {
        method: "GET",
        headers
    });

    const returnedId = response.headers.get("X-Auth-Token");

    if (returnedId !== null) {
        if (returnedId.length === 0) {
            sessionId = null;
        } else {
            sessionId = returnedId;
        }
    }

    if (!response.ok) {
        throw new Error("Session API request failed");
    }

    return response.json();
}
~~~

This example keeps the ID in page memory to illustrate the flow. A real application must choose storage appropriate for its threat model:

- Mobile apps should consider using the operating system's secure storage.
- Browser-based apps should limit the lifetime of the ID and evaluate XSS risks if JavaScript can access the value.
- Never write the session ID to URLs, query strings, analytics, logs, or telemetry data.
- Never embed IDs in source code, static configuration, or publicly shareable data.

The header resolver sends the session ID as a raw value. Do not prepend `Bearer` unless the application defines a custom protocol and the resolver is written to handle that protocol. `HeaderHttpSessionIdResolver` does not parse JWTs or perform OAuth token validation.

## 5. CORS When the Client Runs on a Different Origin

If a browser calls an API on a different origin, a custom header like `X-Auth-Token` usually triggers a CORS preflight request. The server must allow the client to send that header and allow JavaScript to read the header in the response.

Conceptual CORS configuration example:

~~~java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.test"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
    config.setAllowedHeaders(List.of("Content-Type", "X-Auth-Token"));
    config.setExposedHeaders(List.of("X-Auth-Token"));
    config.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
~~~

Two commonly confused settings:

| CORS Setting | Effect |
|---|---|
| allowedHeaders | Allows the browser to send the `X-Auth-Token` header in requests |
| exposedHeaders | Allows JavaScript to read the `X-Auth-Token` header in responses |

If you only allow `allowedHeaders`, the server can receive the request, but JavaScript cannot read the new ID from the response. If you only expose the response header, the preflight request may be rejected because the request header is not allowed.

Allow only the origins, methods, and headers that are needed. Do not use wildcard origins indiscriminately, especially when the application configures credentials or handles sensitive session data. CORS configuration must be ordered properly with Spring Security so preflight requests are handled correctly.

## 6. Logging Out and Clearing the Client Identifier

When a user logs out, the application must invalidate the session on the server side. Simply clearing the `sessionId` variable in JavaScript does not remove the session record from Redis or JDBC.

Illustrative endpoint example:

~~~java
@PostMapping("/logout")
public ResponseEntity<Void> logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session != null) {
        session.invalidate();
    }

    return ResponseEntity.noContent().build();
}
~~~

When a session is invalidated, Spring Session can invoke `expireSession` on the resolver. With `HeaderHttpSessionIdResolver`, the response sets the corresponding header to an empty value to signal the client to discard the stored ID. The client must handle this response and clear the old ID.

Logout flow:

1. The client sends a logout request with `X-Auth-Token`.
2. The server restores the current session.
3. The application or Spring Security clears the `SecurityContext` and invalidates the session.
4. Spring Session deletes the session from the repository according to the repository's mechanism.
5. The resolver writes the expiration header with an empty value.
6. The client receives the response and removes the session ID from memory or secure storage.

In an application using Spring Security, use Spring Security's logout flow to coordinate clearing the `SecurityContext`, invalidating the session, and executing necessary handlers. The illustrative endpoint above only highlights the role of `invalidate`; it is not a complete substitute for secure logout configuration.

If the logout response fails to reach the client, the client may still hold the old ID. Subsequent requests must be rejected because the session has already been deleted or invalidated on the server. Do not rely on the client having cleared the ID to guarantee session revocation.

## 7. Rotating the Session ID After Authentication

Session fixation is the risk where an attacker knows or forces a victim to use a specific session ID before logging in. After successful authentication, Spring Security's protection mechanism can change the session ID to prevent continued use of the old identifier.

With a header resolver, the client must update its stored session ID when the server issues a new ID in the response. If the client continues sending the old ID, it may lose its authenticated state or be treated as unauthenticated.

Therefore, after login or any operation that changes the session ID:

- Read the session ID header from the response.
- Replace the old ID with the new ID in client storage.
- Do not keep both the old ID and the new ID as valid credentials simultaneously.
- Test that the subsequent request actually uses the new ID.
- If the response errors out or a proxy strips the header, treat it as a session synchronization error and require the client to re-authenticate according to policy.

Do not implement ID rotation by generating a random string on the client. Issuing and rotating session IDs must be performed by Spring Session/Spring Security or a trusted server mechanism.

## 8. The Session ID Header Is a Sensitive Credential

Anyone possessing a valid session ID may be able to use that session. Therefore, a session ID in a header must be protected like a bearer credential.

Baseline requirements:

- Transmit only over HTTPS.
- Use random, unpredictable, server-managed session IDs.
- Never log the header value in access logs, application logs, traces, or monitoring tools.
- Configure reverse proxies, API gateways, and WAFs not to store or expose sensitive headers.
- Never put session IDs in URLs or error payloads.
- Revoke sessions on the server on logout, account lockout, or suspected ID exposure.
- Restrict access to the session store and encrypt connections to Redis/JDBC when required by the environment.

Custom headers can reduce certain traditional form-based CSRF risks because third-party sites cannot arbitrarily set custom headers in a standard HTML form. However, this does not make a header resolver a complete CSRF defense. XSS can read or misuse the ID if JavaScript can access it; overly permissive CORS can also enable other origins to send requests or read responses. Apply a CSRF policy appropriate to how the client stores credentials and how origins are configured.

If the session ID is stored in `localStorage`, any script running on the same origin can read it. For sensitive applications, carefully weigh header-based sessions against browser-managed `HttpOnly` cookies. A header resolver fits when the client needs to manage the ID explicitly; cookies are often better when you want the browser to send credentials automatically without exposing them to JavaScript.

## 9. Do Not Confuse the Header Resolver with Authentication and Authorization

`HeaderHttpSessionIdResolver` only helps identify a session. After the session is restored, the application must still verify authentication state and access permissions.

| Component | Responsibility |
|---|---|
| HeaderHttpSessionIdResolver | Read/write the session ID via HTTP headers |
| SessionRepositoryFilter | Connect Servlet request/response to Spring Session |
| SessionRepository (Redis/JDBC) | Store and load session data |
| Spring Security | Restore Authentication, authenticate, and check permissions |
| Controller/service | Execute business logic after access is verified |

A request containing an `X-Auth-Token` header is not valid by default. The ID may be wrong, expired, revoked, or belong to a session lacking permission for the endpoint. The application must protect routes using authorization policies and never treat the mere presence of the header as grounds for granting access.

If the application uses stateless bearer JWTs, that is a different authentication model. Do not use a Spring Session ID as if it were a JWT: a session ID is a lookup key for server-side state, whereas a JWT carries signed claims and has its own verification rules.

## 10. Integrating with Multiple Instances and a Shared Session Store

A header resolver does not change distributed deployment principles. If the first request hits instance A and the next request hits instance B, B must be able to read the same session from a shared data store.

For that to work:

- All instances use the same repository type or compatible configurations.
- Instances connect to the same Redis cluster or the same session database.
- Namespace and serialization are compatible.
- Header name and ID handling are consistent.
- Load balancers and reverse proxies forward custom headers intact.
- No instance accidentally falls back to local Servlet container sessions while other instances use Spring Session.

Sticky sessions on a load balancer do not replace a shared repository. Sticky routing may keep requests on the same instance temporarily, but when an instance restarts or a client is routed to another instance, local sessions will not be shared.

When testing multiple instances, create a session through instance A, grab the session ID from the response, and send a request with that header to instance B. If B restores the session attributes, the ID exchange flow and shared repository are working together properly.

## 11. Common Errors When Using HeaderHttpSessionIdResolver

| Symptom | Possible Cause | How to Check |
|---|---|---|
| First request receives no session ID | Endpoint does not create a session or response header is stripped | Check `getSession()`, response headers, and proxy |
| Subsequent requests create a new session every time | Client does not resend the header or header name is wrong | Inspect actual request and resolver configuration |
| JavaScript cannot read the response ID | Missing `Access-Control-Expose-Headers` | Check CORS response headers |
| Preflight is rejected | Header is not permitted in `Access-Control-Allow-Headers` | Check `allowedHeaders` and `OPTIONS` |
| After logout, client keeps sending the old ID | Client ignores empty header or logout response was not received | Check `expireSession` response and ID-clearing logic |
| Session is lost after login | Client did not replace old ID with new ID after session fixation protection | Inspect response header immediately after authentication |
| Only some instances find the session | Repository, namespace, or resolver mismatch across instances | Check shared configuration and proxy header forwarding |
| Server receives header but authentication fails | Invalid/expired ID or `SecurityContext` is not restored | Check repository, filter order, and Spring Security |

When investigating, inspect both HTTP directions. A response containing a session ID header does not prove the client sent the right value back; a request containing the header does not prove the repository still holds a matching session record.

## 12. End-to-End Testing

Test the full exchange flow rather than only checking that the resolver bean is created.

1. Send a request without a session header to an endpoint that creates a session.
2. Verify that the response returns the session ID in the expected header.
3. Send a second request with that session ID.
4. Verify that the server reads the attribute saved in the first request.
5. Send an invalid random ID and verify access is denied to resources requiring authentication.
6. Log in, check whether the session ID changes according to the session fixation strategy, and send the next request with the new ID.
7. Log out and verify the response sends an empty header per the resolver, the client clears the ID, and the server no longer restores the old session.
8. For cross-origin clients, test preflight, `allowedHeaders`, and `exposedHeaders`.
9. With multiple instances, create a session on A and use the same header to call B.
10. Inspect logs, traces, and proxies to ensure the session ID is never recorded.

You can use MockMvc for fast testing of request/response headers. For CORS, reverse proxies, load balancers, and multiple instances, run integration tests through infrastructure close to the deployment environment.

## 13. When Should You Choose Headers Over Cookies?

| Scenario | Recommendation |
|---|---|
| Traditional browser, want `HttpOnly` cookies and automatic cookie sending | Cookie resolver is usually simpler |
| Mobile app managing credentials itself | Header resolver can be a good fit |
| API client without a cookie jar or preferring not to manage cookies | Header resolver is a direct choice |
| SPA where JavaScript actively manages the session ID | Header resolver works, but evaluate XSS and CORS risks |
| Multiple client types sharing one backend | Define a unified resolver convention or a clearly designed composite resolver |
| Stateless system using JWT | No need to use `HeaderHttpSessionIdResolver` solely to transport JWTs |

Choosing headers does not automatically make sessions more secure. The decision depends on the client's credential-handling capabilities, CORS model, XSS/CSRF risks, cookie policies, and operational requirements.

## Conclusion

`HeaderHttpSessionIdResolver` allows Spring Session to read session IDs from HTTP request headers and return IDs to the client via response headers. The `xAuthToken()` factory uses the `X-Auth-Token` header; the `header(...)` factory lets you choose a custom name. The client must read the ID from the response, send it back in subsequent requests, and delete the ID upon receiving an expiration signal. The resolver only handles identifier transport; the repository still stores the session, and Spring Security remains responsible for authentication and authorization. When deploying, protect the session ID as a sensitive credential, configure CORS properly, update the ID after session fixation protection, and test the flow across multiple instances.

# Deleting Cookies with the Exact Name, Domain, and Path, and Inspecting Duplicate Cookies

A session cookie is the vehicle by which the browser sends the session ID back to the application. With Spring Session, the cookie is typically named SESSION and holds an ID that the repository uses to look up session data in Redis, JDBC, or another store. When logging out, renaming a cookie, changing the context path, or moving an application to a new domain, cookie deletion must match the scope with which the cookie was created. If the name matches but the domain or path differs, the browser may retain the old cookie and continue sending it in requests.

This lesson explains how browsers identify cookie scope, how Spring Session creates and deletes cookies, how to detect multiple cookies with the same name, and how to test real responses. The focus is on handling the name, domain, and path triad accurately while understanding other attributes such as Secure, HttpOnly, and SameSite.

## 1. By What Scope Is a Cookie Identified?

A cookie stored in the browser has multiple attributes. The attributes that determine storage and transmission scope include:

- **Name:** the cookie name, such as SESSION.
- **Domain:** the host or domain to which the cookie applies.
- **Path:** the URL path to which the cookie applies.
- **Expires/Max-Age:** the browser-side storage lifetime.
- **Secure:** send the cookie only over secure HTTPS connections.
- **HttpOnly:** prevent JavaScript from reading the cookie via browser APIs.
- **SameSite:** restrict sending the cookie in certain cross-site navigation contexts.

To replace or delete an existing cookie, the primary triad to match is **name, domain, and path**. A browser can store multiple cookies with the same name if they belong to different domain or path scopes. When emitting Set-Cookie for deletion, the application must emit an expiration directive for the exact scope of each old cookie.

For example, a browser may simultaneously store:

| Name | Domain | Path | Transmission Scope |
|---|---|---|---|
| SESSION | Host-only: app.example.com | / | All requests on the host under path / |
| SESSION | example.com | /admin | Requests to the domain and the /admin branch |
| SESSION | Host-only: app.example.com | /shop | Requests to app.example.com under the /shop branch |

The three cookies above share the same name yet are distinct cookies. Deleting the SESSION cookie at path / does not automatically delete the SESSION cookie at path /admin or /shop.

Cookie names are case-sensitive. SESSION and session are not the same name. Domain and path must also be configured consistently between creation and deletion.

### Host-Only Cookies vs. Domain Cookies

If Set-Cookie omits the Domain attribute, the browser creates a host-only cookie: the cookie is sent only to the host that issued it. For example, if app.example.com issues a cookie without Domain, that cookie applies only to app.example.com.

If a response has Domain=example.com, the cookie can be sent to example.com and matching subdomains such as app.example.com or api.example.com. Do not set Domain broader than necessary because a session cookie is a bearer credential.

In modern browsers, a leading dot in .example.com does not create a separate scope compared to example.com. What matters is whether the cookie is host-only or has a Domain attribute, along with the specified domain.

When deleting a host-only cookie, issue an expired cookie without adding Domain. When deleting a Domain cookie, issue an expired cookie with the exact Domain used at creation. You cannot assume that deleting at host-only scope removes a Domain cookie or vice versa.

### Path Cookies

Path determines which request paths carry the cookie. For example:

- Path=/ applies to the entire application on the host.
- Path=/portal applies to /portal and matching subpaths.
- Path=/admin applies to the admin section.

If Path is not specified when creating a cookie, the browser derives a default-path from the request URL that created the cookie. That inference easily causes differences across endpoints. Therefore, for session cookies, configure path explicitly and use the same value throughout the cookie's lifecycle.

Path is not an authorization mechanism. Another application on the same host may have its own path; the fact that a cookie is not sent to another path does not replace server-side authentication and authorization checks.

## 2. Why Does Deleting a Cookie with the Wrong Path or Domain Fail?

A cookie is deleted by sending a Set-Cookie with the same storage scope, an empty or unused value, and an expired lifetime. The standard approach is:

- Keep the exact cookie name.
- Keep the exact Domain attribute or host-only state of the old cookie.
- Keep the exact Path.
- Set Max-Age=0 or Expires to a timestamp in the past.

Example original cookie:

~~~http
Set-Cookie: SESSION=abc123; Path=/portal; Domain=example.com; Secure; HttpOnly; SameSite=Lax
~~~

Corresponding deletion directive:

~~~http
Set-Cookie: SESSION=; Path=/portal; Domain=example.com; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Secure; HttpOnly; SameSite=Lax
~~~

If the application sends the deletion directive with Path=/, the original cookie at Path=/portal may remain. Likewise, if the old cookie was host-only but the deletion directive adds Domain=example.com, the browser may treat it as a cookie with a different scope and leave the original host-only cookie untouched.

Multiple Set-Cookie headers can be emitted in the same response to delete multiple cookie variants. Do not concatenate multiple cookies into a single Set-Cookie header separated by commas; Set-Cookie follows distinct header rules and each cookie requires its own header.

Do not use the request's Cookie header to infer Domain or Path. Browsers send only name=value pairs in the Cookie header; they do not send back Domain, Path, Expires, Secure, HttpOnly, or SameSite attributes. The server must know old cookie configurations from application config, deployment settings, or migration records.

## 3. How Does Spring Session Create and Delete Cookies?

In Servlet applications, Spring Session uses HttpSessionIdResolver to read the session ID from requests and write/delete the session ID on responses. The default resolver is typically CookieHttpSessionIdResolver. This resolver uses CookieSerializer to translate the session ID into an HTTP cookie.

With DefaultCookieSerializer, commonly configured properties include:

- cookieName: cookie name.
- cookiePath: path.
- domainName or domainNamePattern: domain scope.
- useSecureCookie: Secure attribute.
- useHttpOnlyCookie: HttpOnly attribute.
- sameSite: SameSite policy.
- cookieMaxAge: browser-side cookie storage lifetime.

The default cookie name commonly used by Spring Session is SESSION. When an application changes the name, path, or domain, update the serializer configuration and the plan to delete cookies issued under the old configuration.

Example serializer configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    public CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
~~~

The example above sets path to /, enables HttpOnly and Secure, and uses SameSite=Lax. If the application needs a cookie shared across subdomains, configure domain explicitly, but only when truly required:

~~~java
serializer.setDomainName("example.com");
~~~

When sharing across subdomains is unnecessary, keeping the cookie host-only by omitting Domain is generally a narrower-scoped choice.

In local HTTP development environments, enabling Secure may stop the browser from sending cookies on certain setups. Production should use HTTPS and Secure=true. Use a separate configuration profile for local development, and never let production accidentally disable Secure.

### Spring Session Automatically Expires Cookies on Invalidate

When a session is invalidated or deleted via the repository API, Spring Session can call the resolver to expire the cookie on the current response. The cookie serializer emits a Set-Cookie with the same name and scope it is currently configured with, using an expiration of 0.

This only handles cookies matching the application's current configuration. If a browser still holds an old cookie issued by a prior configuration—for example, the name is still SESSION but the old path was /portal while the current serializer changed to /—the new deletion directive may fail to remove the old cookie. During migration, the application must issue expiration directives for known legacy scopes.

Not every request where the repository returns null automatically causes the browser to delete its cookie. When an old cookie points to an expired session, Spring Session may treat the request as having no valid session; whether a Set-Cookie deletion header is emitted depends on the specific resolver and processing flow. Verify actual responses with integration tests or browser tools.

## 4. Deleting Cookies on Logout

When a user logs out, both sides must be handled:

1. Delete or invalidate the session in the repository so the old ID can no longer be used.
2. Send an expired Set-Cookie so the browser stops sending the old cookie.

Spring Security can invalidate HttpSession and delete cookies in the logout handler. For example:

~~~java
http.logout(logout -> logout
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("SESSION")
);
~~~

deleteCookies("SESSION") is useful for simple cookie setups. However, when a cookie was created with a custom Domain or Path, do not assume deleting by name alone will match every existing variant. Inspect the Set-Cookie header emitted by the logout handler. If Path/Domain does not match the original cookie, the browser retains that cookie.

With Spring Session, letting the resolver handle cookie expiration via the active serializer usually avoids configuration drift. If the application needs to delete additional legacy cookies or cookies with different scopes, add a custom handler with all matching attributes.

### Creating an Expired Set-Cookie with Spring ResponseCookie

Spring Framework provides ResponseCookie to build Set-Cookie headers. Example deleting a cookie with Domain=example.com and Path=/portal:

~~~java
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;

import java.time.Duration;

public void expirePortalSessionCookie(HttpServletResponse response) {
    ResponseCookie expired = ResponseCookie.from("SESSION", "")
            .domain("example.com")
            .path("/portal")
            .maxAge(Duration.ZERO)
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax")
            .build();

    response.addHeader(HttpHeaders.SET_COOKIE, expired.toString());
}
~~~

For a host-only cookie, omit the domain(...) call. You must use the exact path that created the cookie. The example above illustrates only one specific cookie; if the application previously issued SESSION cookies across multiple paths or domains, emit an expiration header for each scope that needs cleanup.

ResponseCookie produces clean headers, but it does not discover and delete all old cookies automatically. The application must know which cookie variants it previously issued. Also avoid sending redundant duplicate deletion headers unnecessarily.

### Cookie and Session Are Two Separate Things

Deleting the cookie in the browser does not delete the session in Redis/JDBC. A user may have copied the cookie earlier or another tab may still hold the old ID. Therefore, logout must invalidate the session in the repository. Conversely, deleting the session in the repository does not remove cookies from other browsers; those browsers only discover the session is gone on their next request.

Never rely on cookie deletion as the sole authentication revocation mechanism. The repository must reject invalidated or expired session IDs.

## 5. Detecting Duplicate Cookie Names

Browsers can send multiple cookies with the same name if they were stored at different paths or domains. For example, a request to /portal/orders may carry both a SESSION cookie at path=/ and a SESSION cookie at path=/portal.

The request header may look like:

~~~http
Cookie: SESSION=old-value; SESSION=new-value
~~~

This header does not tell the server which cookie was created at which path or domain. Domain and Path do not appear in the Cookie request header. Consequently, when duplicate cookie names exist, you cannot rely on the header to determine their origin scope.

In Servlet, request.getCookies() returns a Cookie array. You can iterate to count cookies sharing the same name:

~~~java
int sessionCookieCount = 0;

Cookie[] cookies = request.getCookies();
if (cookies != null) {
    for (Cookie cookie : cookies) {
        if ("SESSION".equals(cookie.getName())) {
            sessionCookieCount++;
        }
    }
}

if (sessionCookieCount > 1) {
    // Record duplicate-name status, do not log cookie values.
}
~~~

Never log cookie values for diagnostics. A session ID is a bearer credential; anyone holding a valid ID can hijack the corresponding session. Log only cookie name, count, endpoint, instance, and a controlled correlation ID.

Spring Session CookieHttpSessionIdResolver reads cookies by the configured name. When a request contains multiple cookies with the same name, the resolver may receive multiple values. Do not depend on the order in which browsers send cookies or assume the first value is always the right cookie. Exact behavior also depends on the resolver and how the Servlet container parses headers.

The sustainable fix is removing duplicate-named cookies in legacy scopes and keeping a single cookie with a clearly defined scope. If migration must be supported, identify the exact legacy paths/domains previously issued and emit an expired Set-Cookie for each of those scopes.

### Cannot Distinguish Domain/Path from Request Cookies

A request Cookie header contains only name=value. It carries no Domain or Path metadata. If two cookies with the same name are sent, the server sees two values but cannot reliably determine which value came from which path based on the header alone.

Therefore, do not write code that picks a cookie by guessing the longer, newer, or first ID is correct. If multiple SESSION cookies appear, resolve the overlapping configuration and clean up legacy cookies in responses.

## 6. Changing Cookie Name, Domain, or Path During Deployment

Changing cookie scope is a migration, especially when the application has logged-in users and multiple open tabs.

For example, previously the application issued:

~~~http
Set-Cookie: SESSION=...; Path=/portal; Domain=example.com; Secure; HttpOnly
~~~

After deployment, the new configuration is:

~~~http
Set-Cookie: SESSION=...; Path=/; Secure; HttpOnly
~~~

The new cookie is host-only at path=/; the old cookie with Domain=example.com and Path=/portal may still remain in the browser. The browser may send both when requesting /portal. If the resolver reads multiple values with the same name, the request can run into ambiguity.

A safe migration plan:

1. Document the old configuration: cookie name, whether a Domain attribute was set, Path, and any variants ever issued.
2. Choose the new configuration and pin cookie name, Domain, and Path across all instances.
3. During the transition period, emit an expired Set-Cookie for each known legacy scope.
4. Issue new cookies only under the new scope.
5. Inspect responses containing multiple Set-Cookie headers and confirm the browser removes old cookies.
6. Monitor the count of requests with duplicate cookie names and drop legacy-variant support once the transition window ends.

If renaming from JSESSIONID to SESSION or vice versa, old cookies under the old name do not disappear automatically. Explicitly expire the old cookie using the exact Domain/Path used originally. Renaming a cookie does not delete server-side session data; decide separately whether old sessions remain accepted or must be revoked.

In multi-instance rolling deployments, all nodes must share compatible cookie configuration during the same phase. If node A emits Path=/portal while node B emits Path=/, browsers can accumulate duplicate-named cookies depending on which node serves each request. Use centralized configuration and coordinated deployments to prevent different instances from emitting different scopes.

## 7. Other Cookie Attributes to Keep Consistent

Name, Domain, and Path determine which cookie gets replaced or deleted. Other attributes do not alter the cookie's identity key in the same way, yet still must be configured properly:

| Attribute | Effect | Deletion Notes |
|---|---|---|
| Secure | Send cookie only over HTTPS | Keep aligned so expiration headers are processed over HTTPS flows |
| HttpOnly | Prevent JavaScript from reading cookie | Keep HttpOnly for session cookies |
| SameSite | Control cookie transmission in cross-site contexts | Must align with SSO/navigation flows and initial configuration |
| Max-Age/Expires | Specify cookie storage duration | Use Max-Age=0 or an Expires in the past to expire |
| Priority | Cookie retention priority hint for supporting browsers | Does not replace Name/Domain/Path |
| Partitioned | Cookie partitioned by top-level site in supporting browsers | Understand partition context when deploying embedded/cross-site flows |

Secure, HttpOnly, and SameSite cannot substitute for matching Domain and Path. A cookie with full Secure and HttpOnly flags that is deleted at the wrong path can still persist in the browser.

For authentication session cookies, generally:

- Enable Secure when the application runs over HTTPS.
- Enable HttpOnly so client-side scripts cannot read the session ID.
- Choose an appropriate SameSite; Lax suits many traditional web applications, while SSO or cross-site flows may require a different design.
- Maintain appropriate CSRF protection; SameSite does not replace full CSRF defenses.
- Keep cookie name and path consistent across the entire instance cluster.

## 8. Inspecting Cookies in Browsers and HTTP Responses

To determine why an old cookie persists, inspect both where the browser stores cookies and request/response headers.

### Using Developer Tools

In Chrome or Edge:

1. Open Developer Tools.
2. Select the Application tab.
3. Expand Storage > Cookies and select the exact origin.
4. Inspect Name, Domain, Path, Expires/Max-Age, Secure, HttpOnly, and SameSite.
5. Look for rows sharing the same SESSION name but differing in Domain or Path.
6. Open the Network tab, select the failing request, and inspect Request Headers/Cookies to see which cookies the browser sent.
7. Select the logout or cookie-changing response and inspect every Set-Cookie header.
8. Reload the page or send another request to confirm the old cookie is gone.

When multiple cookies share the same name, the Application table is more informative than looking at a single value in the request header because the table shows each cookie's Domain and Path. Do not share screenshots or logs containing real cookie values.

### Using curl

You can inspect response headers with curl without printing cookie contents to public logs:

~~~bash
curl -i -X POST https://app.example.com/logout
~~~

To save a cookie jar and resend it on the next request:

~~~bash
curl -c cookies.txt -b cookies.txt -i https://app.example.com/account
~~~

The cookie jar can contain a real session ID. Protect the file, never commit it to Git, and delete it after testing. When debugging, focus on name, Domain, Path, and expiration status; redact cookie values before sharing.

If you need to view Set-Cookie, check response headers on a development machine. A single response may contain multiple Set-Cookie lines; confirm each line deletes exactly one legacy cookie variant. Do not merge lines into one string and parse by splitting on commas because the Expires attribute itself contains a comma.

## 9. Testing Cookie Deletion and Duplicate Cookies

Tests should confirm that Set-Cookie headers are emitted with the exact scope and that browsers/clients remove the right cookie. MockMvc can verify response headers:

~~~java
mockMvc.perform(post("/logout"))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().string(
        HttpHeaders.SET_COOKIE,
        org.hamcrest.Matchers.containsString("Path=/portal")
    ));
~~~

This is an abbreviated example; if the response contains multiple Set-Cookie headers, retrieve the header list rather than assuming a single value. For cookie deletion, verify:

- Cookie name is exact and case-sensitive.
- Domain is present or absent exactly like the original cookie.
- Path matches the original cookie.
- Max-Age equals 0 or Expires is in the past.
- Secure/HttpOnly/SameSite follow cookie policy.
- Response includes a separate Set-Cookie for each legacy scope requiring deletion.

You can test duplicate cookie names by sending two cookies with the same name in a single request:

~~~java
mockMvc.perform(get("/portal")
        .cookie(
            new Cookie("SESSION", "old-id"),
            new Cookie("SESSION", "new-id")
        ))
    .andDo(result -> {
        Cookie[] cookies = result.getRequest().getCookies();
        // Check the count of SESSION cookies; do not write values to logs.
    });
~~~

MockMvc verifies that the application and resolver receive the simulated request. It does not replace real browser testing of Domain/Path cookie storage rules, because Cookie objects passed in tests do not fully emulate a browser cookie jar. For domain/path migrations, run end-to-end tests in a browser or a client with a cookie jar.

### Recommended Test Matrix

| Test Case | Setup | Expected Result |
|---|---|---|
| Delete path=/ cookie | Original cookie path=/ | Response expires SESSION specifically at path=/ |
| Delete path=/portal cookie | Original cookie path=/portal | Response expires SESSION specifically at path=/portal |
| Delete host-only cookie | Original cookie without Domain | Response expires without adding Domain |
| Delete domain cookie | Original cookie Domain=example.com | Response expires with the same Domain |
| Two cookies same name different paths | SESSION at / and /portal | Both variants receive separate expiration directives |
| Cookie name changed | Old SESSION exists, new config APPSESSION | Deletes old SESSION and issues only new APPSESSION |
| Repeated logout | Send logout when no session exists | No invalidate errors; stable response |
| Rolling deployment | Two instances sharing same cookie config | No extra cookie variants with differing scopes created |
| SameSite/HTTPS | Request over HTTPS and real cross-site flows | Cookie is sent according to chosen policy |

## 10. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cookie still appears in Application after logout | Deletion Set-Cookie Path or Domain does not match | Compare original cookie and deletion header |
| Request sends two SESSION cookies | Old cookie with same name remains at another path/domain | Emit expiration header for each legacy scope |
| Logout deletes session in Redis but browser still sends ID | Repository invalidate succeeded, cookie not deleted | Check resolver and Set-Cookie response |
| Browser does not send cookie | Domain/path mismatch, Secure/HTTPS, or SameSite | Check URL, proxy, and cookie attributes |
| Only some instances fail session lookups | Cookie name/path/domain config differs across nodes | Synchronize configuration and rolling deployment |
| New cookie deleted but old cookie remains | Deleted only current scope, missed migration scopes | Inventory all variants ever issued |
| Set-Cookie header overwritten | Code used setHeader instead of addHeader when multiple cookies needed | Use addHeader for each separate Set-Cookie |
| Cookie leaked in logs | Debug logged full Cookie header or Cookie value | Redact values; log only name and count |

A common mistake in Servlet code is calling response.setHeader("Set-Cookie", value) multiple times. setHeader can overwrite the previously set header. When deleting multiple cookies in the same response, use response.addHeader("Set-Cookie", value) or an equivalent API to preserve multiple separate Set-Cookie headers.

## 11. Standard Workflow When Changing or Deleting Session Cookies

Before changing cookie configuration, build a table of existing variants:

| Application | Cookie Name | Domain | Path | Action |
|---|---|---|---|---|
| Main application | SESSION | Host-only | / | Keep or delete per target |
| Legacy portal | SESSION | example.com | /portal | Emit expired Set-Cookie |
| Legacy admin | SESSION | Host-only | /admin | Emit expired Set-Cookie |

Then execute in sequence:

1. Identify which cookies are issued by the current configuration and previous releases.
2. Inspect the browser cookie jar and request headers to detect duplicate names.
3. Determine precisely whether a Domain attribute was set and the Path of each variant.
4. Configure DefaultCookieSerializer consistently across all instances.
5. On logout, invalidate the session in the repository and let the Spring Session resolver expire the active cookie.
6. For legacy cookies with different scopes, emit separate expired Set-Cookie headers matching name/domain/path.
7. Verify responses and the cookie jar via Developer Tools or browser automation.
8. Confirm subsequent requests no longer send the old cookie and the old session ID is no longer accepted by the repository.

When running multiple instances, cookie configuration must be identical across all nodes. During rolling updates, avoid having nodes concurrently issue cookies with the same name but different domains/paths. When changing scope, run an intentional migration phase and test through the load balancer.

A session cookie is the reference key to the server-side session. Deleting the cookie with the exact scope stops the browser from sending the old ID; invalidating the session in the repository is what revokes authority to use that ID. Combining both actions and checking for duplicate cookies keeps logout and cookie migrations reliable.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — CookieHttpSessionIdResolver Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/CookieHttpSessionIdResolver.html)
- [Spring Session — DefaultCookieSerializer Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/DefaultCookieSerializer.html)
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265)

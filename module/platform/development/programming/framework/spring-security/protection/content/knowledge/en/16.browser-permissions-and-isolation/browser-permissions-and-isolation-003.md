# X-Permitted-Cross-Domain-Policies and Its Use Cases

## 1. An Uncommon Security Header That Still Needs to Be Understood Properly

In the **SPRING_SECURITY_HTTP_PROTECTION** module, we build HTTP and browser protection layers with Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection for both **Servlet** and **Reactive/WebFlux** applications. In the **Browser Permissions and Isolation** chapter, one header that is easily misunderstood is **`X-Permitted-Cross-Domain-Policies`**.

Suppose the application `https://api.example.com` already has CORS properly enabled and is auditing files served from its public directory. The security team discovers:

```text
https://api.example.com/crossdomain.xml
https://api.example.com/clientaccesspolicy.xml
```

These may be remnants from legacy integrations using **Adobe Flash** or **Microsoft Silverlight** in the past. For certain older clients/plugins, a cross-domain policy file is unlike CORS: it was used to decide whether a program on another domain could access resources. If the file declares overly broad rules, data access through legacy client environments can exceed original intent.

`X-Permitted-Cross-Domain-Policies` is an **HTTP response header specifying a meta-policy for accepting cross-domain policy files in certain legacy Adobe products**, notably Flash Player and some Acrobat-related scenarios. This header is not a modern browser CORS policy, does not automatically grant API access, and does not directly control camera/microphone, iframes, or JavaScript `fetch`.

A common defensive configuration for applications **with no need to support legacy policy files** is:

```http
X-Permitted-Cross-Domain-Policies: none
```

The `none` value instructs compliant legacy clients **not to allow cross-domain policy files**. This is a useful *defense-in-depth* layer when auditing legacy systems, though its effectiveness depends on whether the client implements the mechanism. Modern browsers do not use this header as the basis for CORS.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain why `crossdomain.xml` exists and how it differs from CORS.
2. Recognize the values `none`, `master-only`, `by-content-type`, `by-ftp-filename`, and `all`, along with the risks of broadening them.
3. Determine when `none` should be used and which legacy exceptions require separate evaluation.
4. Configure and test the header with **Spring Security Servlet** and **Reactive/WebFlux**.
5. Inventory policy files and distinguish this header from Silverlight, CSP, Permissions-Policy, and modern access control layers.

## 2. Origin: How Is a Cross-Domain Policy File Different from CORS?

Today, JavaScript in browsers is bound by the **Same-Origin Policy**; the **CORS** mechanism allows the server to specify when external origins may access responses through CORS-scoped requests. However, in legacy plugin ecosystems, clients had their own mechanisms for reading policy files.

A simple example of a `/crossdomain.xml` file served by a server:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<cross-domain-policy>
    <site-control permitted-cross-domain-policies="master-only"/>
    <allow-access-from domain="legacy-app.partner.example" secure="true"/>
</cross-domain-policy>
```

The intent of this configuration is to specify cross-domain access for a supported client and a specific domain in a legacy environment. **Do not copy the file above into a production app just because a modern SPA needs to call an API**: modern clients use CORS, whereas XML policies serve different historical mechanisms.

An **overly broad pattern to avoid** sometimes seen in legacy systems:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<cross-domain-policy>
    <allow-access-from domain="*" secure="false"/>
    <allow-http-request-headers-from domain="*" headers="*"/>
</cross-domain-policy>
```

Wildcards such as `domain="*"` and `headers="*"` can grant very broad access to clients enforcing this policy. If endpoints contain sensitive data and legacy clients have access with a valid session, this poses a risk that must be assessed. Exact impact depends on the client, policy, authentication, and how the server processes requests.

### Comparing the Two Models

| Criterion | Legacy client XML policy | Modern web CORS |
| --- | --- | --- |
| Primary target | Certain historical runtimes/plugins, e.g., Flash | Web browsers enforcing Fetch/CORS |
| Where configured | Files like `crossdomain.xml` and related meta-policy rules | HTTP response headers such as `Access-Control-Allow-Origin` |
| Example allowing a domain | `<allow-access-from domain="legacy-app.partner.example"/>` | `Access-Control-Allow-Origin: https://app.partner.example` |
| Origin of mechanism | Proprietary convention of legacy product/runtime | Current web platform model |
| When client does not support it | Policy may not be enforced | Permissions are not automatically derived from Flash XML |
| How managed in Spring | Header and public file if the app genuinely supports legacy | Configure CORS for appropriate endpoints/origins |

**There is no one-to-one equivalence:** `X-Permitted-Cross-Domain-Policies: none` **does not** replace `Access-Control-Allow-Origin`, and configuring CORS properly **does not** automatically fix an overly broad `crossdomain.xml` file still being served to a legacy client.

## 3. Distinguishing "Meta-Policy" from Content Access Permissions

The `X-Permitted-Cross-Domain-Policies` header does not say "origin X is allowed to read API Y" like a CORS configuration. It primarily specifies **which types or locations of policy files a legacy Adobe client is permitted to accept**. Having a valid policy file go on to declare which sources are permitted to access resources is a separate step.

```mermaid
flowchart TD
    A["Legacy client needs to<br/>access data from server"] --> B["Client checks cross-domain<br/>policy rules"]
    B --> C{"Does meta-policy allow<br/>reading policy file?"}
    C -- "No" --> D["Do not grant permission<br/>via that policy file"]
    C -- "Yes" --> E["Read valid policy file<br/>e.g., /crossdomain.xml"]
    E --> F{"Does XML policy allow<br/>corresponding client source?"}
    F -- "No" --> D
    F -- "Yes" --> G["Continue client and server checks:<br/>authentication, authorization, data"]
```

The diagram illustrates the **concept** rather than the exact algorithm of each Flash/Acrobat version. Beyond meta-policy and XML, actual access is still governed by environment restrictions, how requests are constructed, and server-side authorization checks.

Example:

```http
HTTP/1.1 200 OK
X-Permitted-Cross-Domain-Policies: none
Content-Type: application/json
```

The header above signals **not to allow cross-domain policy files** to clients enforcing the header; it does **not** say this JSON response is forbidden for a logged-in user. If the server returns data to an unauthorized client, `none` cannot fix that authorization bug.

Similarly, do not conclude that `X-Permitted-Cross-Domain-Policies: none` causes modern browsers to reject all cross-origin requests. **Same-Origin Policy and CORS continue to operate independently.**

## 4. Values of X-Permitted-Cross-Domain-Policies

Several values commonly appear in legacy documentation and configurations:

| Value | Legacy meta-policy intent | Deployment assessment |
| --- | --- | --- |
| `none` | Do not allow using cross-domain policy files. | **Preferred when the system needs no legacy compatibility.** |
| `master-only` | Allow only the **master policy file**, typically `/crossdomain.xml` at the root as defined by the runtime. | Consider only when there is an explicit legacy Flash/Adobe requirement and the master file is tightly locked down. |
| `by-content-type` | Allow policy files served with the dedicated MIME type `text/x-cross-domain-policy` where supported by the client. | Requires controlling response `Content-Type` and file content; not an origin allowlist. |
| `by-ftp-filename` | Accept policy files by filename convention in legacy FTP scenarios. | Almost never any reason to use for modern HTTP/HTTPS applications. |
| `all` | Allow policy files via any mechanism supported by the client. | Risks expanding legacy attack surface; **do not use as a general configuration**. |

Corresponding examples:

```http
X-Permitted-Cross-Domain-Policies: none
```

```http
X-Permitted-Cross-Domain-Policies: master-only
```

```http
X-Permitted-Cross-Domain-Policies: by-content-type
```

```http
X-Permitted-Cross-Domain-Policies: all
```

**Do not confuse these values with CSP.** `master-only` is unrelated to `frame-ancestors 'self'`; `all` is not like `Access-Control-Allow-Origin: *`. This is a historical meta-policy language for clients that implement it.

### What Does "Master" Mean?

In the Flash policy file model, the master policy is typically a file at a special domain-root location, characteristically `https://example.com/crossdomain.xml`. This differs from allowing arbitrary XML files found in subdirectories. Setting `master-only` **does not automatically verify that the master policy's contents are safe**; you must still read and narrow the contents of that file.

A `/crossdomain.xml` file containing `allow-access-from domain="*"` can still grant broad permissions even when the meta-policy only allows a single master file.

## 5. When Is This Header Actually Needed?

### 5.1. Modern Web Applications Without Legacy Flash/Acrobat

For most Spring Boot systems today serving REST APIs, SPAs, server-rendered HTML applications, or WebFlux, there is no reason to grant permissions via `crossdomain.xml`. The clear defensive choice is:

```http
X-Permitted-Cross-Domain-Policies: none
```

At the same time, audit and **remove legacy policy files that no longer serve a real need**. The header is a fallback layer; do not leave an overly permissive XML file around simply assuming modern browsers have stopped running Flash.

### 5.2. Internal Systems with Confirmed Legacy Adobe Components

An organization may still have specialized systems or isolated environments using a legacy runtime. This case must be governed as a **time-bound exception**, not a default:

- Identify the exact product, runtime version, client machines, and functionality requiring access.
- Confirm whether the legacy Flash/client can be replaced with modern protocols.
- If still mandatory, consider a **dedicated hostname or deployment** for legacy content rather than mixing it with sensitive account/admin APIs.
- Use the narrowest meta-policy the client actually supports, such as `master-only` if appropriate.
- Restrict `crossdomain.xml` to **verified client domains**, avoiding broad wildcards.
- Maintain authentication, server-side authorization, access logging, and network restrictions; policy files do not replace any permission check.
- Schedule removal of the exception once the software is retired.

**Lifecycle note:** Adobe Flash Player reached end-of-life at the end of 2020, and modern browsers no longer support running the Flash plugin normally. Installing end-of-life runtimes on developer workstations or bringing them back to production just to test a header is discouraged.

### 5.3. When an Old XML File Is Found with No Remaining Clients

There is no need to keep `master-only` just because `/crossdomain.xml` used to exist. Verify its owner, call flows, last access time, and deprecation plan. If there is no approved need, **remove serving the old XML file and keep meta-policy `none`**.

### 5.4. When Only an SPA Frontend Needs to Call a Cross-Origin API

**Do not use crossdomain.xml.** Configure proper CORS for the modern API, such as restricting `Access-Control-Allow-Origin` to trusted frontend origins, handling credentials/preflight, and enforcing CSRF protection where applicable. `X-Permitted-Cross-Domain-Policies` can remain `none`.

## 6. Silverlight and clientaccesspolicy.xml: Related Topic, Not Identical

Some older applications have the file:

```text
/clientaccesspolicy.xml
```

This file belongs to **Microsoft Silverlight**'s client-access policy model and must be inventoried separately. Do not assume that:

```http
X-Permitted-Cross-Domain-Policies: none
```

**automatically controls every way Silverlight processes `clientaccesspolicy.xml`.** `X-Permitted-Cross-Domain-Policies` serves the meta-policy mechanism of certain Adobe clients; Silverlight uses its own rules and files.

Therefore, a legacy audit should distinguish:

| Artifact | Typically associated ecosystem | Action to take |
| --- | --- | --- |
| `/crossdomain.xml` | Adobe Flash and supporting Adobe clients | Determine if any clients still use it; inspect the XML and meta-policy. |
| `/clientaccesspolicy.xml` | Microsoft Silverlight | Independently inspect contents, restrictions, and necessity; do not assume the Adobe header covers it. |
| `Access-Control-Allow-Origin` | Modern browsers | Evaluate CORS by origin, methods, credentials, and endpoints. |
| `Content-Security-Policy` | Modern browsers | Check script/frame/connect sources and required directives. |

This is why finding an XML file **is not enough to infer** which runtime an application uses; actual clients and integration flows must be verified.

## 7. Attack Surface Inventory in a Spring Project

Before modifying headers, build a minimal **evidence checklist**:

| Item | Verification question | Expected outcome |
| --- | --- | --- |
| `/crossdomain.xml` | Is this URL served on the current domain/API? | Absent unless an approved legacy requirement exists. |
| `/clientaccesspolicy.xml` | Does an old Silverlight file exist? | Absent, or audited separately. |
| Subpaths | Are there other policy files in subdirectories? | No unintended permissive policy files. |
| XML contents | Are there `domain="*"`, `headers="*"`, or overly broad permissions? | Restricted strictly to what is genuinely necessary. |
| MIME type | What `Content-Type` does the XML file have? | Matches security requirements and supported clients; do not rely on MIME type to mask risky XML. |
| HTTP response | Is `X-Permitted-Cross-Domain-Policies` emitted consistently? | `none` on modern applications not requiring legacy support. |
| Proxy/CDN | Is the final response having headers added, replaced, or duplicated? | One consistent policy at the final delivery layer. |
| CORS | Is there an overly broad external frontend origin allowlist? | CORS evaluated **independently** from policy files. |
| Authentication/CSRF | Do sensitive APIs enforce access control? | Permissions checked on the server, not based on XML policies. |

### Do Not Let SPA Fallback Mask XML Policies

Some SPA applications return `index.html` for every unknown path. When testing `GET /crossdomain.xml`, the server might return:

```http
HTTP/1.1 200 OK
Content-Type: text/html
```

This **does not mean a valid XML policy exists**. Check both `Content-Type` and **response body**. Conversely, if the server serves an XML policy from static resources or a reverse proxy, Spring Security at the application layer might not even be generating the response.

**Only test URLs owned by your systems.** Do not use this practice exercise to probe unauthorized external systems.

## 8. Spring Security Servlet: Emitting the Header Explicitly

For Servlet applications, `HttpSecurity` and `SecurityFilterChain` are where HTTP security headers are configured. One explicit way to set the header through Spring Security is using `StaticHeadersWriter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "X-Permitted-Cross-Domain-Policies", "none")))
            .build();
    }
}
```

Expected result on responses through the chain:

```http
X-Permitted-Cross-Domain-Policies: none
```

Here `authenticated()` only illustrates a login requirement. A real application still needs authentication, authorization/tenant rules, CSRF, and session policies matching business requirements. `StaticHeadersWriter` only adds a fixed header value; **it does not delete `crossdomain.xml` itself** and neither grants nor revokes server permissions.

### If Your Spring Security Version Has a Dedicated Header Writer

Some versions of Spring Security provide a dedicated API or header writer for `X-Permitted-Cross-Domain-Policies`; the exact declaration varies by version. **Do not add a static writer alongside a default/dedicated writer without inspecting the final response**, as that can create duplicate headers. Choose **a single policy emission point** in the application and verify it is not overwritten by a proxy.

### Should `securityMatcher` Be Used to Open `master-only` on One URL?

`master-only` should only be used when **truly supporting legacy clients**, and should be treated as a **host/client-scoped meta-policy decision**, not simply "allowing an iframe on one endpoint". A master policy file can affect many resources on the same domain. Thus, do not casually apply `master-only` only on a `/legacy/**` route and assume the entire domain has proper permission isolation.

**A more controllable approach** when legacy support is mandatory is serving it on a **separate hostname/deployment**, with an approved meta-policy and XML, while the modern app retains `none`. When host routing is complex, verify the route to the policy file, the `Host` header, CORS, and user sessions at the actual deployment level.

## 9. Spring Security Reactive / WebFlux

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`; the HTTP header received by the client has the same meaning. A static header writer can be declared in the Reactive configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "X-Permitted-Cross-Domain-Policies", "none")))
            .build();
    }
}
```

This illustrates **setting the header in the chain**. Builder/API names can vary across release lines; before using in a real project, check the API available in the Spring Security version in use rather than assuming the Servlet and Reactive DSLs expose identical methods.

**Preserve other HTTP security headers.** Do not use `headers(headers -> headers.disable())` to resolve a header conflict: it can disable layers such as `X-Content-Type-Options`, `X-Frame-Options`, HSTS, and other headers managed by Spring Security.

### When Is Configuring at the Proxy Better?

If an application consists of multiple Servlet/WebFlux services and static assets served by Nginx/CDN, the security team can set the same meta-policy at the **gateway** to ensure no responses on the host are missed.

Example Nginx configuration scoped to a defined server block:

```nginx
add_header X-Permitted-Cross-Domain-Policies "none" always;
```

When placing it at the proxy, verify Nginx's `add_header` inheritance rules, location overrides, error responses, and how upstreams emit headers. **Do not let multiple layers emit conflicting values.** Test with requests passing through the actual hostname and CDN users reach.

## 10. Testing Headers and Policy Files Over HTTP

### 10.1. Observing Real Responses

In an environment you control, call:

```bash
curl -i https://api.example.com/health
curl -i https://api.example.com/crossdomain.xml
curl -i https://api.example.com/clientaccesspolicy.xml
```

When inspecting results:

- `/health` or an appropriate HTML/API resource should include `X-Permitted-Cross-Domain-Policies: none` if the defensive policy is configured at that layer.
- `/crossdomain.xml` should not return a broadly permissive XML policy if the application no longer supports legacy clients.
- `/clientaccesspolicy.xml` must be inventoried separately; do not infer results from `X-Permitted-Cross-Domain-Policies`.
- When the response is `302`, `401`, `404`, or `200` with an HTML fallback, record the **actual URL, status, content-type, and body** before concluding a policy file exists.

**`curl` cannot verify how legacy Flash/Acrobat enforces policies**, nor does it replace browser CORS tests. It only shows the HTTP headers and content the server emits.

### 10.2. MockMvc for Servlet

With a test controller `/health` returning `200 OK` and `spring-security-test`, the test body can be written as:

```java
mockMvc.perform(get("/health").with(user("viewer")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "X-Permitted-Cross-Domain-Policies", "none"));
```

This is an illustrative snippet: it requires a `MockMvc` fixture, controller, and static imports `get`, `user`, `status`, and `header`. If the endpoint is public in the real application, adjust the authentication rule and test to match business behavior; do not change the policy header just to make testing easier.

Testing separately for the absence of policy XML once removed:

```java
mockMvc.perform(get("/crossdomain.xml").with(user("viewer")))
    .andExpect(status().isNotFound());
```

**Only assert `404` when the system is actually designed to return 404.** If the service uses an SPA fallback, reverse proxy, or custom error handler, replace it with an assertion matching the design and inspect body/MIME to ensure no valid XML file exists.

### 10.3. WebTestClient for Reactive

```java
webTestClient.mutateWith(mockUser("viewer"))
    .get().uri("/health")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "X-Permitted-Cross-Domain-Policies", "none");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`. When using a public route, omit the mock user as appropriate; what matters is **asserting headers on the exact response the client receives**.

### 10.4. Recommended Regression Matrix

| Scenario | What to assert |
| --- | --- |
| Main HTML page | Receives expected meta-policy without duplication or override. |
| Successful API response | Header present on responses traversing the chosen layer. |
| Error or redirect responses | Check policy on the final response, not only `200`. |
| `/crossdomain.xml` on primary host | Does not exist or contains no unintended legacy permissions. |
| `/clientaccesspolicy.xml` | Does not exist or is audited under Silverlight's separate mechanism. |
| CDN/proxy | Does not emit `all` or `master-only` outside approved legacy scope. |
| CORS request from frontend | CORS matches business requirements; independent of this header. |
| New policy on legacy host | Approved, XML inspected, server permissions enforced, deprecation plan in place. |

## 11. Verifying with Modern Browsers: What Is and Isn't Possible?

Modern Chrome, Edge, Firefox, and Safari browsers do not use `X-Permitted-Cross-Domain-Policies` as a policy for JavaScript `fetch`. Therefore, the following test:

```javascript
fetch("https://api.example.com/public-info")
  .then(response => response.json())
  .then(data => console.log(data))
  .catch(error => console.error(error));
```

**does not directly test `X-Permitted-Cross-Domain-Policies`**. If the request is blocked from reading the response, the cause may be **CORS**, connectivity, authentication, or the source page's CSP `connect-src`. If the request succeeds, that likewise does not prove a legacy policy file is safe.

To test legacy mechanisms, organizations should only use **isolated, authorized test environments** with legacy clients within internal support scope; reinstalling end-of-life Flash plugins on workstations just to verify a header is discouraged. Modern security testing must still rely on CORS, CSP, authorization, and corresponding HTTP tests.

## 12. Diagnosing Misconceptions and Deployment Conflicts

### "We have `X-Permitted-Cross-Domain-Policies: none`, so we don't need CORS"

Incorrect. `none` targets legacy policy files processed by compatible clients. Modern frontends calling APIs via `fetch` or XHR are still governed by Same-Origin Policy/CORS. If an API uses credentials, do not use an overly broad origin allowlist and evaluate CSRF separately.

### "Add `crossdomain.xml` to fix React fetch errors"

Wrong direction. React/Angular/Vue running in modern browsers use CORS, not Adobe policy files. This XML file does not grant permission to read `fetch` responses and can needlessly enlarge the legacy compatibility surface.

### "The `none` header is enough; no need to check `crossdomain.xml`"

Not advisable. Different clients have different support levels, and overly permissive XML remains a risk if consumed by an older runtime or served on another host. **Inventorying and removing unused files** is a stronger control than only adding a header.

### "We need an old Flash app, so set `all` for the entire API"

`all` is too broad, especially if the host also contains sensitive resources. Identify the legacy client, create a dedicated host/deployment partition if needed, consider `master-only` with a controlled policy file, and continue enforcing server-side authorization.

### "Setting `none` disables iframes or cameras"

This header does not control UI embedding or device permissions. For iframes, check `X-Frame-Options`, the child page's CSP `frame-ancestors`, and the parent page's `frame-src`. For camera/microphone, check `Permissions-Policy`, secure context, user consent, and OS permissions.

### "`clientaccesspolicy.xml` still exists, but `none` blocks it"

There is no such guarantee. Silverlight uses its own mechanism. Evaluate `clientaccesspolicy.xml` independently and remove it if no approved application still uses it.

### "Header is right in Spring, yet missing in production"

The API might be served through a proxy, CDN, static server, another security chain, or error responses generated outside Spring. Inspect the **final response** and each request path. If a proxy also adds headers, avoid two inconsistent configurations.

### "Header appears twice with `none` and `master-only`"

Do not treat this as a reliable policy-merging mechanism. Depending on the legacy client, handling of duplicate/conflicting values can vary. Consolidate on **a single policy emission source**, eliminate duplicate configurations, and test against the actual target client if legacy requirements remain.

## 13. Relationship with Other Spring Security HTTP Defense Layers

| Mechanism | Primary control | Does it replace X-Permitted-Cross-Domain-Policies? |
| --- | --- | --- |
| CORS | Cross-origin response readability in modern browsers | No; serves a different client/model. |
| CSP `connect-src` | Connection targets scripts may access | No; does not govern legacy policy files. |
| CSP `frame-ancestors` / XFO | Who is allowed to embed a page in a frame | No. |
| CSP `frame-src` | Which sources a page may load iframes from | No. |
| `Permissions-Policy` | Use of browser features such as camera/microphone/geolocation | No. |
| `Referrer-Policy` | Level of source URL information sent in `Referer` | No. |
| `X-Content-Type-Options: nosniff` | Reduces MIME sniffing for protected resource types | No; nor does it fix weak XML policy content. |
| CSRF tokens, authentication, and authorization | Prevents unauthorized actions, enforces user permissions | **Still independently mandatory** regardless of meta-policy. |
| HSTS and HTTPS | Protects connections per applicable rules | No; does not narrow policy files on its own. |

Most importantly, **never treat a historical header as proof that an application's entire cross-origin access surface is secured**. Each layer solves a distinct problem.

## 14. Applied Exercises

**Exercise A — Modern web application.** An SPA at `https://app.example.com` calls a REST API at `https://api.example.com`. The API sends `X-Permitted-Cross-Domain-Policies: none` and no `Access-Control-Allow-Origin`. The SPA still hits a CORS error. Explain why, then outline the proper configuration.

**Exercise B — Auditing old XML.** A server serves:

```xml
<cross-domain-policy>
    <allow-access-from domain="*" secure="false"/>
</cross-domain-policy>
```

Meanwhile, API responses include `X-Permitted-Cross-Domain-Policies: none`. Should you conclude it is completely safe? List at least three steps to verify and eliminate the risk.

**Exercise C — Legacy system with real requirements.** An old Adobe application on an internal network needs to access data from a dedicated domain. State the conditions under which `master-only` can be considered, how to constrain the XML policy, and why switching the whole system to `all` should be avoided.

**Exercise D — Silverlight case.** A project finds `clientaccesspolicy.xml` in static resources, but the team only knows the `X-Permitted-Cross-Domain-Policies` header. Point out the scope error in using the Adobe header to conclude the Silverlight mechanism is blocked.

**Exercise E — Testing.** Write a MockMvc or WebTestClient assertion verifying a response has `X-Permitted-Cross-Domain-Policies: none`, then propose two additional checks to ensure `/crossdomain.xml` does not accidentally contain a permissive policy and proxies do not overwrite the header.

**Answer hints:** A — configure CORS with proper origin/credentials for the API; the legacy header has no effect on `fetch`. B — verify client usage, check where the XML is served and what permissions it grants, remove the file if unneeded, test through proxies. C — client genuinely still managed, dedicated domain, master XML restricted by origin, server continues enforcing authorization. D — Silverlight has its own policy mechanism; `clientaccesspolicy.xml` must be inventoried directly. E — assert header in HTTP tests, issue GET to policy file and inspect content/MIME, check production responses through gateway/CDN.

## 15. Operational Checklist and Legacy Deprecation Roadmap

1. **Confirm actual client usage:** do any legacy Adobe Flash/Acrobat clients still consume `crossdomain.xml`?
2. **Inventory both XML types:** `crossdomain.xml` and `clientaccesspolicy.xml`, distinguishing Adobe vs. Silverlight.
3. **Block by default when unneeded:** send `X-Permitted-Cross-Domain-Policies: none` and remove unused policy files.
4. **Never grant wildcard permissions:** if an exception exists, lock down domains, headers, and scope to approved needs.
5. **Prefer isolation:** serve legacy components on a separate host or environment rather than sharing a domain holding sensitive data when avoidable.
6. **Maintain CORS and server authorization:** do not treat the meta-policy as a substitute for SOP/CORS, CSRF, authentication, authorization, or sessions.
7. **Verify the final response:** check Servlet/WebFlux, proxies, CDNs, static files, and error paths.
8. **Do not rely solely on a modern browser test:** HTTP tests confirm configuration, but do not prove how legacy clients enforce policies.
9. **Record owner and exception expiration:** if `master-only` or an XML policy is still required, assign maintenance responsibility, review cadence, and a retirement date.

## 16. Conclusion

**`X-Permitted-Cross-Domain-Policies` is a meta-policy for a legacy client ecosystem, not another name for CORS.** It limits acceptance of cross-domain policy files in older clients that implement the related mechanism. For modern Spring Security applications that do not need legacy Flash/Adobe support, **`X-Permitted-Cross-Domain-Policies: none`** is a sensible defensive setting, provided it goes hand in hand with **removing or locking down `crossdomain.xml` and `clientaccesspolicy.xml`**, testing responses through proxies, and preserving modern HTTP defenses.

In both **Servlet** and **Reactive/WebFlux**, the right approach is establishing one clear header-emission point, verifying there are no conflicting values, and never using this header as a substitute for CORS, CSP, Permissions-Policy, authentication, or authorization. If an organization must still maintain legacy clients, isolate them, narrow permissions, test in a managed environment, and plan a roadmap to retire the dependency.

### References for Maintenance Comparison

- [MDN — X-Permitted-Cross-Domain-Policies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Permitted-Cross-Domain-Policies): header scope and historical meta-policy values.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): modern browser CORS model.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring security headers in `HttpSecurity`.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): security headers for WebFlux.

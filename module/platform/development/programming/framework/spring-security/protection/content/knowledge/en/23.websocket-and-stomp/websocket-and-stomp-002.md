# Same-Origin Enforcement Differences for WebSocket

## Introduction: Why Is Fetch Blocked by CORS Yet WebSocket Can Still Connect?

A frontend runs at `https://app.example.com` and an API runs at `https://api.example.com`. When JavaScript calls `fetch("https://api.example.com/api/me")`, the browser applies the **Same-Origin Policy (SOP)** and the **Cross-Origin Resource Sharing (CORS)** mechanism to decide whether JavaScript may read a cross-origin response.

However, when the same JavaScript runs:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");
~~~

the browser **does not perform Fetch's CORS flow** with an `OPTIONS` preflight and `Access-Control-Allow-Origin` check on the response. It can attempt a WebSocket handshake to a cross-origin server. If the server accepts the handshake, the script can exchange and read messages received over that connection.

This is not a browser bug. The WebSocket protocol includes **`Origin`** information in the handshake so **the server decides** whether to accept those source web pages. This creates a different division of responsibilities:

- **HTTP Fetch CORS:** the server emits CORS response headers; the browser controls sharing responses with JavaScript and when to send the actual request after preflight.
- **Native WebSocket:** the browser can attempt a cross-origin connection; the server must actively check `Origin`, authentication, and handshake protection requirements. Once the connection opens, message-layer security must also verify data access permissions.
- **Non-browser clients:** can establish a WebSocket connection and set `Origin` themselves; they are not constrained by browser SOP/CORS. Origin cannot replace authentication.

This lesson belongs to the **WebSocket and STOMP** chapter of `SPRING_SECURITY_HTTP_PROTECTION`. Within Spring Security's protection of HTTP, browsers, sessions, CSRF, CORS, security headers, CSP, HSTS, and HTTP firewall, understanding this exact boundary helps prevent **Cross-Site WebSocket Hijacking (CSWSH)** and confusion among HTTP CORS errors, WebSocket handshake errors, and STOMP authorization errors.

### Learning Objectives

By the end of this lesson, learners can:

1. Distinguish **same-origin**, **same-site**, Fetch CORS policy, and Origin validation at the WebSocket handshake.
2. Read an HTTP `GET Upgrade` handshake and understand the roles of `Origin`, `Sec-WebSocket-Key`, and HTTP 101.
3. Explain why native WebSocket does not use OPTIONS preflight or ACAO like Fetch.
4. Identify CSWSH when the browser automatically sends a session cookie in an untrusted page's handshake.
5. Carefully configure `setAllowedOrigins(...)` / `setAllowedOriginPatterns(...)` for Spring WebSocket/STOMP.
6. Protect the HTTP handshake **and** STOMP CONNECT/SEND/SUBSCRIBE using Spring Security.
7. Understand browser WebSocket API limitations regarding HTTP headers, cookies, and bearer tokens.
8. Compare SockJS fallback and WebFlux native WebSocket.
9. Test browsers across two origins, non-browser clients, proxies, CSP, and object-level permissions after connection establishment.

All `example.com`/`example.org` hostnames in this lesson are illustrative, not live service addresses.

## 1. Same-Origin Does Not Mean Same-Site

### 1.1. Origin Is Defined by Scheme, Host, and Port

For ordinary HTTP(S) URLs, an origin is the tuple **scheme + host + port**. Path and query are not parts of the origin.

| Two Addresses | Same-Origin? | Reason |
| --- | --- | --- |
| `https://app.example.com/a` and `https://app.example.com/b` | Yes | Same scheme, host, and default port |
| `https://app.example.com` and `https://api.example.com` | No | Different host |
| `https://app.example.com` and `http://app.example.com` | No | Different scheme |
| `https://app.example.com` and `https://app.example.com:8443` | No | Different port |
| `https://app.example.com` and `https://app.example.com.evil.example.org` | No | Completely different hostname |
| `http://localhost:3000` and `http://localhost:8080` | No | Different port |

With native WebSocket, URLs typically use `ws://` or `wss://`. When a script on `https://app.example.com` opens `wss://api.example.com/ws`, the browser's `Origin` header reflects **the origin of the page running JavaScript** — typically `https://app.example.com` — **not** the string `wss://api.example.com`.

This is why a handshake allowlist usually contains **HTTP(S) frontend origins**, such as `https://app.example.com`, even though the endpoint uses `wss://`.

### 1.2. Same-Site Is Based on Site, Not Origin

Cookie `SameSite` uses the concept of **site**, generally tied to scheme and registrable domain. For example, `https://app.example.com` and `https://api.example.com`:

- Are cross-origin, so standard Fetch is subject to SOP/CORS.
- Are usually **same-site**, because they share the HTTPS scheme and the same registrable domain `example.com`.

Key points when designing sessions:

- A page that is same-site yet cross-origin **is not automatically trustworthy**.
- A user-controlled subdomain or compromised subdomain can still be same-site.
- A `SameSite=Lax` cookie may be sent by the browser in qualifying same-site requests; it does not prove the initiating page is the official frontend.
- `HttpOnly` prevents scripts from reading the cookie directly, **not** the browser from automatically attaching the cookie to requests when cookie-sending conditions are met.

Therefore, **SameSite cookies do not replace an Origin allowlist or WebSocket CSRF/message security protection**.

### 1.3. Comparing the Two Boundaries

~~~text
Same-origin?    Determined by scheme + host + port.
Same-site?      Relates to scheme + registrable domain.
Fetch CORS?     Browser checks response headers and preflight when needed.
WebSocket?      Browser can attempt cross-origin connections; server validates Origin.
Authentication? Verifies who the client/user is, not based on Origin.
Authorization?  Checks action and data permissions, even after HTTP 101.
~~~

A secure design must treat each boundary as a distinct question.

## 2. How Does Fetch CORS Execute in the Browser?

Suppose JavaScript at `https://evil.example.org` wants to read personal data from the API:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});

const body = await response.json();
~~~

If the API **does not** grant CORS read access to `https://evil.example.org`, the browser refuses to share the response with JavaScript. For simple requests, the HTTP request may still have reached the server. For requests requiring preflight, the browser can stop before the actual request if OPTIONS fails.

A valid actual response with credentials for a trusted frontend might include:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"username":"alice"}
~~~

A browser on `https://evil.example.org` will not be allowed to read the body based on the ACAO above, because its origin does not match.

### 2.1. Preflight Is a CORS Feature for HTTP Requests, Not a Login Check

Example actual Fetch `PUT` JSON:

~~~javascript
fetch("https://api.example.com/api/profile", {
  method: "PUT",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ displayName: "Lan" })
});
~~~

The browser typically asks permission first:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

The CORS policy for the HTTP API inspects Origin/method/headers and returns appropriate `Access-Control-Allow-*` headers. Preflight requests usually do not carry the actual request's cookies or tokens. Afterward, the actual PUT is still subject to authentication, CSRF, and authorization.

**Do not transfer this OPTIONS flow onto WebSocket.** A browser's `new WebSocket(...)` does not emit an equivalent CORS preflight and does not need ACAO to let scripts read WebSocket messages once the connection is accepted.

### 2.2. CORS Is Not an Authentication Mechanism

A non-browser HTTP client can send:

~~~bash
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.example.com"
~~~

This client does not enforce SOP/CORS itself and can declare any Origin. Spring's CORS processor can still check Origin and reject the request on the server per policy, but `Origin` must never be treated as proof of login or permission to view data.

The same applies even more strongly to WebSocket: **Origin validation is a mitigation layer against malicious websites in a browser, not a client identification mechanism**.

## 3. What Information Does a Native WebSocket Handshake Carry?

### 3.1. Handshake Over HTTP/1.1

When a browser runs:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");
~~~

a typical HTTP/1.1 handshake looks like:

~~~http
GET /ws HTTP/1.1
Host: api.example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.com
Cookie: SESSION=<session-id-if-browser-allows>
~~~

If the server accepts, the response is:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <value-derived-from-request-key>
~~~

This is the common pattern with HTTP/1.1. Some WebSocket implementations may use other mechanisms such as extended CONNECT over HTTP/2, so do not treat the exact Upgrade/101 lines as the sole mechanism across all infrastructures.

Fields to distinguish:

| Field | Meaning | Does It Replace Authentication? |
| --- | --- | --- |
| `Host` | Target server host of the handshake | No |
| `Origin` | Origin of the script-initiating page according to the browser | No |
| `Sec-WebSocket-Key` | Value for the WebSocket handshake mechanism, proving the server understands the handshake | No; **not** a login token |
| `Sec-WebSocket-Version` | WebSocket protocol version | No |
| `Cookie` | Sent by the browser per cookie policy when applicable | Can supply auth data, but must be verified by the server |
| `Sec-WebSocket-Protocol` | List of subprotocols to negotiate | Not inherently a trusted token/role |

**HTTP 101 only proves the protocol-level handshake was accepted.** It does not prove STOMP CONNECT was accepted, much less that the client is authorized to receive all topics.

### 3.2. Browsers Do Not Automatically Block Cross-Origin Connections

Unlike Fetch, browsers can try opening a native WebSocket to a cross-origin server. If the server permits a handshake from `https://evil.example.org`, JavaScript on that page can send/receive frames over the opened connection.

A 101 response generally **does not need** `Access-Control-Allow-Origin` for the browser to continue using `WebSocket`. Protection depends on whether the server checks Origin, cookies/sessions, tokens, and message permissions.

However, browsers still enforce **other** blocking layers distinct from CORS:

- CSP `connect-src` can prevent JavaScript from connecting to a WebSocket URL.
- Mixed-content/TLS restrictions can block an HTTPS page from using unencrypted `ws://` WebSocket.
- Browser cookie policy can cause the session not to be sent.
- Network, certificate, and proxy issues can fail the handshake.

**Do not equate these errors with Fetch CORS.** When the console says WebSocket connection failed, check CSP, TLS, Origin, HTTP authentication, and gateway before tweaking ACAO.

### 3.3. Browser Origin Is Useful, Yet Not Trustworthy as User Identity

Ordinary scripts cannot set an arbitrary `Origin` value on `new WebSocket(...)`. That is why the server can use Origin validation to defend against malicious websites trying to ride a user's session.

Conversely, a programmatically written WebSocket client can deliberately set Origin to any string. An Origin allowlist alone is insufficient to protect an API from non-browser clients.

## 4. Comparing Same-Origin Enforcement: Fetch vs. WebSocket

| Aspect | Fetch/XHR HTTP | Native WebSocket |
| --- | --- | --- |
| Browser call | `fetch(url, options)` | `new WebSocket(url)` |
| Can cross-origin issue requests? | Yes, subject to CORS/SOP; may preflight | Can attempt cross-origin handshake |
| Does browser automatically run OPTIONS preflight? | Yes when method/headers are not safelisted | **Does not follow Fetch CORS flow** |
| Does server emit ACAO/ACAC for browser to let JS read? | Needed for valid cross-origin responses | **Not the mechanism native WebSocket uses** |
| Does browser send Origin? | Typically included on CORS requests | Typically sent in browser-initiated WebSocket handshakes |
| Who evaluates Origin for handshake permission? | CORS processor/server and browser checking CORS response | **WebSocket server/handshake handler** |
| Are cookies attached automatically? | Per `credentials` and cookie policy | Browser decides per cookie policy; JS WebSocket has no `credentials` option like Fetch |
| Can JavaScript set arbitrary HTTP request headers? | Can set many headers per Fetch rules | **No** in the WebSocket constructor |
| After connection completes | Each HTTP request is handled independently | One connection can carry many frames/messages |
| Protecting business operations | HTTP authentication/authorization/CSRF | Handshake/CONNECT authentication + per-message authorization |
| Are non-browser clients constrained by SOP? | No | No |
| If server grants overly broad Origin | Can leak responses via CORS, especially with credentials | Can let unfamiliar websites read/send WebSocket frames with user's session if attached |

**Key takeaway:** the browser's same-origin boundary does not provide a uniform "default shield" across all protocols. WebSocket is designed for cross-origin communication, so the responsibility for rejecting untrusted origins rests on the server.

## 5. Cross-Site WebSocket Hijacking (CSWSH)

### 5.1. Threat Scenario

Alice is logged into `https://api.example.com` and has a session cookie. She opens another website controlled by an attacker at `https://evil.example.org`. That page runs:

~~~javascript
const socket = new WebSocket("wss://api.example.com/ws");

socket.onopen = () => {
  // If the handshake is accepted by the server,
  // the untrusted page can speak the application protocol.
  socket.send("request-private-data");
};

socket.onmessage = event => {
  // This becomes an issue if the backend sends Alice's private info
  // without protecting Origin, session, and message-layer permissions.
  console.log(event.data);
};
~~~

If Alice's cookie is sent by the browser to the endpoint and the server does not check Origin, the malicious page can use the WebSocket channel in Alice's context. When the app uses STOMP, the attacker still needs to send appropriate frames, such as CONNECT/SUBSCRIBE; missing CSRF CONNECT/message authorization increases the risk.

This is **Cross-Site WebSocket Hijacking**: an untrusted website attempts to abuse the victim's browser and session to establish a bidirectional channel.

### 5.2. Conditions to Distinguish

Not every attacker attempt succeeds. The outcome depends on:

- Whether the browser sends the session cookie: `SameSite`, Domain/Path, `Secure`, and browser policy.
- Whether the HTTP handshake properly requires authentication.
- Whether the server validates `Origin` and rejects unfamiliar origins.
- Whether STOMP CONNECT requires a valid CSRF token/identity.
- Whether SEND/SUBSCRIBE and business services authorize by user/object/tenant.
- Whether the server broadcasts sensitive data to destinations/subscriptions the client has no permission to read.

Just because one layer blocks an attack does not mean the remaining layers can be skipped. Secure design uses **defense in depth**.

### 5.3. Why Is SameSite Not a Complete Solution?

A subdomain like `https://usercontent.example.com` may run user-supplied JavaScript. It is cross-origin from `https://api.example.com` yet usually same-site.

If the session cookie is still sent in a same-site context, SameSite does not block the operation merely because the page originated on a different subdomain. The **Origin allowlist** must include only truly trusted frontends; do not blindly open `https://*.example.com` if there are any customer-controlled subdomains, untrusted previews, or subdomain takeover risks.

## 6. Spring WebSocket/STOMP Controlling Origin at Handshake

In Spring WebSocket Message Broker on the Servlet stack, endpoints are configured via `WebSocketMessageBrokerConfigurer`.

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class WebSocketEndpointConfiguration implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws")
            .setAllowedOrigins("https://app.example.com");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.setUserDestinationPrefix("/user");
        registry.enableSimpleBroker("/topic", "/queue");
    }
}
~~~

### 6.1. Three Origin Policy Options

**Same-origin-only policy:** Spring WebSocket endpoints by default typically restrict origins to same-origin unless configured to expand them. Verify the specific configuration of your version/stack and registered endpoints; do not treat this default as authentication.

**Explicit allowlist policy:**

~~~java
registry.addEndpoint("/ws")
    .setAllowedOrigins(
        "https://app.example.com",
        "https://admin.example.com"
    );
~~~

Include only frontends trusted to run JavaScript and receive WebSocket data. Allowing the admin frontend at the handshake **does not** automatically grant admin permissions in STOMP.

**Controlled pattern policy:**

~~~java
registry.addEndpoint("/ws")
    .setAllowedOriginPatterns("https://*.trusted-ui.example.com");
~~~

Patterns can be useful when infrastructure truly controls every subdomain in that namespace. However, this **expands the trust boundary**: any website matching the pattern can attempt to connect.

Do not use `setAllowedOrigins("*")` or a pattern covering third-party-managed domains for apps using session cookies. If tenant/custom domains must be configured, verify domain ownership and maintain a trusted registry rather than inferring from suffixes.

### 6.2. What the Configuration Above Does and Does Not Do

| Configuration | Effect | Does Not Replace |
| --- | --- | --- |
| `registry.addEndpoint("/ws")` | Defines HTTP handshake endpoint | Login, Origin allowlist, authorization |
| `setAllowedOrigins(...)` | Restricts accepted browser origins during handshake | Authentication token/session |
| `setAllowedOriginPatterns(...)` | Allows origins matching a pattern | Assessing real trustworthiness of all subdomains |
| `setApplicationDestinationPrefixes("/app")` | Routes client messages to application handlers | Authorizing each SEND |
| `enableSimpleBroker("/topic", "/queue")` | Broadcasts messages to subscriptions | Authorizing each SUBSCRIBE or securing an external broker |
| `setUserDestinationPrefix("/user")` | Supports user destinations | Ownership checks and correct user routing |

**Do not confuse `setAllowedOrigins` on a WebSocket endpoint with `allowedOrigins` of HTTP API CORS.** They may share the same frontend list, but they operate in **two different mechanisms**.

### 6.3. Do Not Use Substring Matching for Origin

Manual checks like the following are error-prone:

~~~java
// Anti-pattern: a spoofed host can contain this exact string.
boolean allowed = origin.contains("app.example.com");

// Anti-pattern: prefix matches, yet the host has a dangerous suffix.
boolean allowed2 = origin.startsWith("https://app.example.com");
~~~

`https://app.example.com.evil.example.org` is not `https://app.example.com`. Use Spring's exact allowlist APIs, and test different schemes, different ports, spoofed hostnames, and `null` Origin.

## 7. HTTP Authentication at Handshake: First Boundary

Origin validation reduces risk from unfamiliar websites, yet the server still must determine **who the client/user is**.

Spring Security Servlet example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HandshakeHttpSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/ws", "/ws/**").authenticated()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
~~~

With session login, the browser can carry the session cookie on `GET /ws` if cookie policy permits. Spring Security identifies the principal on handshake and propagates the context appropriately to the WebSocket session/STOMP.

**Limitations of this snippet:**

- `authenticated()` only decides whether the HTTP connection can perform the handshake.
- `SecurityFilterChain` does not automatically inspect each STOMP SEND or SUBSCRIBE after HTTP 101.
- The code does not configure a login mechanism, token/resource server, or real endpoints. This is a **boundary sample**, not a complete deployable application.
- If the project plans to authenticate tokens **only** in STOMP CONNECT, `authenticated()` at the handshake will block clients before the token is checked. A consistent architecture must be chosen.
- Standard HTTP CSRF protection is not a substitute for CSRF on STOMP CONNECT.

### 7.1. Browser WebSocket Constructor Has No Credentials Option

Unlike Fetch:

~~~javascript
fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

WebSocket has no way to call:

~~~javascript
// This WebSocket option DOES NOT EXIST:
new WebSocket("wss://api.example.com/ws", {
  credentials: "include"
});
~~~

The browser manages sending cookies on the handshake according to cookie policy, not via a Fetch credentials mode passed by JavaScript to the constructor. Thus, if WebSocket fails to connect due to a missing session, investigate **Cookie, SameSite, Secure, Domain/Path, third-party-cookie restrictions, and HTTP authentication**, instead of adding a nonexistent option.

### 7.2. Browsers Cannot Set Arbitrary Authorization Headers on Handshake

You cannot directly use:

~~~javascript
// NOT supported by the standard WebSocket API:
new WebSocket("wss://api.example.com/ws", {
  headers: {
    Authorization: "Bearer <token>"
  }
});
~~~

The browser WebSocket constructor supports a URL and a list of subprotocols; it **does not support an arbitrary headers object** like Fetch.

Approaches that must be explicitly designed:

- Use session cookies and authenticate on the HTTP handshake.
- If using STOMP, send the access token in a **STOMP CONNECT native header**, then use an interceptor to verify the token and attach the principal prior to message authorization.
- If using a separate short-lived connection ticket channel, carefully design one-time tickets, TTL, binding, and logging/transport policies.
- Avoid putting long-lived access tokens in URL query strings, as URLs easily appear in logs, tracing, or proxy configurations.
- Do not treat `Sec-WebSocket-Protocol` or a client-declared native header as proof of identity unless the server **actually verifies** the token.

## 8. STOMP CONNECT Is Not HTTP Upgrade

After the HTTP handshake returns 101, applications using STOMP typically exchange a `CONNECT` frame:

~~~text
CONNECT
accept-version:1.2
host:api.example.com
X-CSRF-TOKEN:<csrf-token>

^@
~~~

Followed by `SEND`/`SUBSCRIBE`:

~~~text
SUBSCRIBE
id:sub-1
destination:/user/queue/updates

^@
~~~

~~~text
SEND
destination:/app/orders.lookup
content-type:application/json

{"orderId":1001}
^@
~~~

`^@` represents the NUL terminator of a STOMP frame. These STOMP headers live **inside WebSocket frames**, not HTTP request headers. The browser still does not apply Fetch CORS to frame contents.

### 8.1. CSRF on STOMP CONNECT

With Spring Security WebSocket Messaging using `@EnableWebSocketSecurity`, the CONNECT protection mechanism requires a valid CSRF token on inbound STOMP CONNECT per the corresponding Spring Security policy. This matters because the browser can automatically send session cookies on a cross-origin handshake.

A frontend can fetch the token via a protected HTTP endpoint:

~~~java
import java.util.Map;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenResource {

    @GetMapping("/api/csrf")
    Map<String, String> getToken(
        @RequestAttribute("_csrf") CsrfToken csrfToken
    ) {
        return Map.of(
            "headerName", csrfToken.getHeaderName(),
            "token", csrfToken.getToken()
        );
    }
}
~~~

The endpoint above is an **application-implemented example**, not an endpoint built into every Spring Boot app. If the frontend is cross-origin, the `/api/csrf` HTTP API must have its **own** CORS policy for trusted origins and session authentication. With deferred/masked CSRF tokens or custom request handlers, token delivery must be tested against the specific configuration.

Frontend using `@stomp/stompjs`:

~~~javascript
import { Client } from "@stomp/stompjs";

async function connectRealtime() {
  const response = await fetch(
    "https://api.example.com/api/csrf",
    { credentials: "include" }
  );

  if (!response.ok) {
    throw new Error("Failed to fetch CSRF token");
  }

  const { token, headerName } = await response.json();

  const client = new Client({
    brokerURL: "wss://api.example.com/ws",
    connectHeaders: {
      [headerName]: token
    },
    onConnect: () => {
      client.subscribe("/user/queue/updates", frame => {
        console.log("Realtime event:", frame.body);
      });
    },
    onStompError: frame => {
      console.error("STOMP error:", frame.headers.message);
    }
  });

  client.activate();
  return client;
}
~~~

`connectHeaders` are **STOMP native headers**; they do not make the browser add arbitrary HTTP headers to the handshake. The snippet assumes a valid session and working CSRF endpoint exist, and does not yet handle reconnecting after token rotation or logout.

### 8.2. Why Is Origin Validation Alone Still Not Enough?

A non-browser STOMP client can spoof `Origin` and send CONNECT. An attacker executing XSS inside the trusted frontend also originates from the **exact right Origin**. Therefore:

- Authentication via server-verified token/session is required.
- STOMP CONNECT needs corresponding CSRF protection when using browser-managed credentials.
- Every SEND/SUBSCRIBE needs destination authorization.
- Commands carrying object/tenant IDs must be authorized by the service per principal.
- Logout/revocation needs to control already-open connections.

**Origin validation is an important defense layer, yet it cannot stand alone.**

## 9. Message Authorization in Spring Security: Second Boundary

In Spring WebSocket Messaging, message authorization applies to **inbound messages** from clients. A deny-by-default pattern:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.SimpMessageType;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.config.annotation.web.socket.EnableWebSocketSecurity;
import org.springframework.security.messaging.access.intercept.MessageMatcherDelegatingAuthorizationManager;

@Configuration
@EnableWebSocketSecurity
class StompInboundSecurity {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
        MessageMatcherDelegatingAuthorizationManager.Builder messages
    ) {
        return messages
            .nullDestMatcher().authenticated()
            .simpSubscribeDestMatchers("/app/**").denyAll()
            .simpSubscribeDestMatchers(
                "/user/queue/updates",
                "/topic/public"
            ).authenticated()
            .simpDestMatchers("/app/orders.lookup").hasRole("USER")
            .simpTypeMatchers(
                SimpMessageType.MESSAGE,
                SimpMessageType.SUBSCRIBE
            ).denyAll()
            .anyMessage().denyAll()
            .build();
    }
}
~~~

Explanation:

- `nullDestMatcher().authenticated()` covers messages without a corresponding destination, such as CONNECT once the principal is verified.
- Blocks `SUBSCRIBE` to `/app/**`, because that is usually where clients send commands to handlers.
- Allows subscriptions only to **designated destinations**, not opening `/topic/**` unconditionally.
- Allows SEND to `/app/orders.lookup` only when the principal has role USER.
- Other MESSAGE/SUBSCRIBE frames are denied; **clients cannot SEND directly to broker `/topic/**`**.
- Do not treat these matchers as permissions for individual order IDs/tenants; the service must check further.

### 9.1. Do Not Grant Permissions by Prefix Alone

An easy-to-make mistake:

~~~java
// Do not do this if /topic/orders/* contains private data:
messages.simpSubscribeDestMatchers("/topic/orders/*")
    .authenticated();
~~~

Alice has role USER but does not own Bob's order. If the rule only requires authenticated, Alice can try subscribing to Bob's topic. You need per-object authorization at inbound subscribe and/or a controlled user destinations model, plus verifying the data before broadcasting.

### 9.2. Business Services Must Reconcile Principal and Object

~~~java
import java.security.Principal;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Controller;

record OrderLookup(long orderId) {}
record OrderView(long orderId, String status) {}

interface OrderQueryService {
    // Implementation must verify the order belongs to username/tenant.
    OrderView findAuthorizedOrder(String username, long orderId);
}

@Controller
class OrderMessageController {

    private final OrderQueryService orders;
    private final SimpMessagingTemplate messaging;

    OrderMessageController(
        OrderQueryService orders,
        SimpMessagingTemplate messaging
    ) {
        this.orders = orders;
        this.messaging = messaging;
    }

    @MessageMapping("/orders.lookup")
    void lookup(@Payload OrderLookup input, Principal principal) {
        OrderView result = orders.findAuthorizedOrder(
            principal.getName(), input.orderId()
        );

        messaging.convertAndSendToUser(
            principal.getName(),
            "/queue/updates",
            result
        );
    }
}
~~~

This is **architectural illustrative code**, not a complete order system. `OrderQueryService` must enforce real permissions based on principal and server-side ownership data. `convertAndSendToUser` assists routing to user destinations, but object/tenant verification is still needed before sending.

### 9.3. HTTP 101 Does Not Mean CONNECT or SEND Is Permitted

Separate the three assertions:

~~~text
HTTP handshake:    101 Switching Protocols?
STOMP handshake:   Received CONNECTED after CONNECT with valid token?
Business message:  Can SEND/SUBSCRIBE right destination with right object permission?
~~~

Succeeding at an earlier layer **does not** automatically grant permission to the next layer. If STOMP security rejects CONNECT, the client may receive ERROR or have the connection closed depending on configuration; do not infer success merely from HTTP 101.

## 10. Cookies, Sessions, and Origin in WebSocket: Practice with Same-Site

### 10.1. Example of Two Same-Site Subdomains

Page `https://app.example.com` connects to `wss://api.example.com/ws`:

- Cross-origin under SOP.
- Usually same-site when evaluating the cookie's site.
- The browser may send a host-only cookie belonging to `api.example.com` to this endpoint, even though scripts on `app.example.com` cannot read that cookie via `document.cookie`.
- The server still needs an Origin allowlist; same-site does not mean the frontend is trusted.

An example cookie:

~~~http
Set-Cookie: SESSION=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`HttpOnly` prevents JS from extracting the session ID directly, but does not stop a valid handshake from carrying the cookie. `SameSite=Lax` is a cross-site risk-reduction layer; for untrusted same-site subdomains, Origin validation and other layers are necessary.

### 10.2. Why Might Cross-Site Requests Not Send Cookies?

A page `https://external-partner.example.org` opens `wss://api.example.com/ws` in the browser. If the API session cookie is not sent because of `SameSite` or third-party cookie policies, the server may return 401 even if the origin is allowed.

Do not fix this by immediately turning on `SameSite=None` or opening a wildcard Origin. Clarify:

1. Is there a genuine requirement to support a cross-site frontend?
2. Should authentication use session cookies or a realtime ticket/token?
3. Which model do the browser, proxy, and session store support?
4. When granting access to a partner origin, should JavaScript there be allowed to read data/subscribe to private topics?
5. Are corresponding CSRF CONNECT, message authorization, and logout/revocation measures in place?

With cross-site session cookies, options like `SameSite=None; Secure` and third-party cookie restrictions can still have an impact. HTTP API CORS **does not** force the browser to send cookies on a WebSocket handshake.

### 10.3. Origin Is Not a Principal

If a browser or HTTP client sends `Origin: https://admin.example.com`, that **does not prove the caller has role ADMIN**. Origin describes the script source in a browser, not account privileges.

A regular user on the admin frontend itself must still undergo login and role checks on the server. An HTTP client can spoof Origin in a WebSocket request. Independent identity verification and authorization are mandatory.

## 11. Long-Lived WebSocket Connections Create Unique Risks

Fetch typically issues many independent requests; the server can verify authentication/authorization on each HTTP request. WebSocket keeps a connection open for a long time, and many messages share the same context.

What happens when:

- The user logs out of the website while the WebSocket stays open?
- The session is revoked or the token expires?
- Role ADMIN is removed while the user is subscribed?
- A user leaves a tenant/chat room yet keeps listening to the old topic?
- A client sends too many frames or oversized payloads?
- The backend runs multiple instances and the WebSocket proxy changes routes?

A sensitive system needs to design:

1. **Connection authentication:** verify session/token at handshake or CONNECT per the chosen model.
2. **Per-action authorization:** SEND/SUBSCRIBE must be checked by principal, destination, and object.
3. **Authorization at broadcast time:** never push messages to users/sessions/topics that lost permission.
4. **Revocation:** close connections, cancel subscriptions, or re-check permissions when needed.
5. **Resource limits:** cap message size, subscription count, SEND rate, idle timeout, and heartbeats.
6. **Auditing:** distinguish handshake rejected, STOMP CONNECT failed, SUBSCRIBE denied, and business permission denied.

If a client sends a valid Origin yet spams messages, Origin validation does not stop abuse. Rate limiting, quotas, and size limits are complementary layers.

## 12. SockJS Fallback: Do Not Lump Together with Native WebSocket

Spring WebSocket/STOMP can enable SockJS fallback:

~~~java
registry.addEndpoint("/ws")
    .setAllowedOrigins("https://app.example.com")
    .withSockJS();
~~~

SockJS may select native WebSocket or fallback transports such as XHR streaming/polling depending on client and environment.

**Security differences:**

- **Native WebSocket:** handshake uses the WebSocket mechanism; does not execute Fetch CORS preflight/ACAO.
- **SockJS using XHR/fallback:** HTTP requests may be subject to CORS and corresponding HTTP CSRF, including preflight/response headers on applicable transports.
- **STOMP CONNECT:** remains a separate messaging step requiring CSRF CONNECT and message security as designed.
- **Origin restrictions:** origin configuration can affect which SockJS transports are supported; test the exact transports the application actually uses.

If SockJS XHR POST is rejected by HTTP CSRF while native WebSocket works, do not disable CSRF across the entire app. Scope exceptions only to the required transport paths when required by the framework/version, keeping protection for other API POSTs and STOMP CONNECT.

### 12.1. Successful Fetch CORS Does Not Prove SockJS or WebSocket Is Safe

An app may return proper ACAO for `/api/**` while `/ws` allows any Origin. Conversely, WebSocket may allow only the app origin while SockJS fallback gets OPTIONS rejected by a gateway for not forwarding request headers.

Test **native WebSocket and the fallbacks actually used** separately, from both allowed and disallowed origins.

## 13. WebFlux Native WebSocket: No Default STOMP Message Broker

Spring WebFlux provides `WebSocketHandler` and `WebSocketSession`; this is not equivalent to Servlet STOMP broker configuration `@EnableWebSocketMessageBroker`.

In WebFlux:

- `ServerHttpSecurity` can protect the HTTP handshake route.
- Origin validation is needed at the handshake, e.g., a `WebFilter` or a mechanism integrated into the adapter/handler.
- `WebSocketHandler` must check each text/binary message, principal, and object permissions.
- `CorsWebFilter`/`ServerHttpSecurity.cors(...)` does not automatically become Origin/message authorization checks for native WebSocket.
- If implementing STOMP via a separate Reactive solution, verify security for that specific protocol and broker; Servlet's `@EnableWebSocketSecurity` policy does not exist by default.

### 13.1. HTTP Handshake Security with ServerHttpSecurity

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveWebSocketSecurity {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

The snippet above illustrates **HTTP route authorization**, not specific identity authentication or Origin/message checks. For bearer tokens sent **only** inside WebSocket messages, an authenticated HTTP handshake needs a different model so it does not block before receiving the token.

### 13.2. An Illustrative Origin Guard for WebFlux

~~~java
import java.util.Set;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.WebFilter;

@Configuration
class ReactiveWebSocketOriginGuard {

    private static final Set<String> ALLOWED =
        Set.of("https://app.example.com");

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    WebFilter originGuard() {
        return (exchange, chain) -> {
            if (!"/ws".equals(exchange.getRequest().getPath().value())) {
                return chain.filter(exchange);
            }

            String origin = exchange.getRequest()
                .getHeaders().getOrigin();

            if (origin == null || !ALLOWED.contains(origin)) {
                exchange.getResponse().setStatusCode(HttpStatus.FORBIDDEN);
                return exchange.getResponse().setComplete();
            }

            return chain.filter(exchange);
        };
    }
}
~~~

This is an **illustrative policy** for a route serving browser WebSockets only. It rejects missing Origin by design; a service supporting non-browser clients must have its own authenticated model, rather than dropping all checks. Real apps must account for path rewriting, handshake detection, multiple WebFilters, trusted proxy headers, and Origin canonicalization.

**Do not** use `origin.contains("example.com")` or treat Origin as authentication. The guard controls script source; the security chain controls identity; the handler/service controls per-message permissions.

### 13.3. Per-Message Authorization in WebFlux

~~~java
import java.security.Principal;
import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface RealtimeCommandService {
    Mono<Void> authorizeAndHandle(
        Principal principal,
        String messageText
    );
}

class ReactiveRealtimeHandler {

    static WebSocketHandler secure(RealtimeCommandService commands) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")))
            .flatMap(principal ->
                session.receive()
                    .concatMap(message ->
                        commands.authorizeAndHandle(
                            principal, message.getPayloadAsText()
                        ))
                    .then()
            );
    }
}
~~~

`RealtimeCommandService` must parse/validate content, enforce size limits, role/ownership/tenant checks, and business rules. This is a skeleton to illustrate the checkpoint, **not** a WebFlux app with complete route/handler registration.

If the handler needs to return responses, add a `session.send(...)` stream with backpressure control and data checks before sending to the client. Do not let every message freely invoke sensitive features just because the HTTP handshake was authenticated.

## 14. Test Matrix for Same-Origin, Origin, and Message Layer

### 14.1. Handshake Tests

| Code | Caller Source and Condition | Expectation | Which Protection Is Verified? |
| --- | --- | --- | --- |
| H1 | Browser at `https://app.example.com`, valid session | `/ws` handshake accepted | HTTP auth + Origin allowlist |
| H2 | Browser at `https://evil.example.org`, valid test session if cookie policy allows | Handshake rejected by Origin policy | Blocks untrusted cross-origin browser |
| H3 | Origin `http://app.example.com` | Rejected | Scheme is part of origin |
| H4 | Origin `https://app.example.com:8443` | Rejected if port not declared | Port is part of origin |
| H5 | Origin `https://app.example.com.evil.example.org` | Rejected | No prefix hostname matching |
| H6 | Origin `null`/opaque origin | Denied by default | Do not allow null Origin arbitrarily |
| H7 | Right Origin but not logged in | Handshake blocked by HTTP Security if policy requires auth | Origin does not replace login |
| H8 | Non-browser client spoofing right Origin without auth | Rejected by authentication | Origin is not identity |
| H9 | Same-origin but revoked session | Rejected by authentication | Same-origin does not replace session validation |

**Note on H2:** if cookies are not sent by the browser due to SameSite/third-party policy, the handshake may be blocked by **authentication** before Origin is checked. To confirm the Origin policy truly works, test with a valid auth context or an integration test directly verifying Origin validation.

### 14.2. STOMP Tests After Handshake

| Code | Scenario | Expectation |
| --- | --- | --- |
| M1 | HTTP 101, STOMP CONNECT has valid CSRF and right principal | Receives CONNECTED |
| M2 | HTTP 101, CONNECT missing/invalid CSRF when protected | CONNECT not accepted |
| M3 | CONNECTED, SEND `/app/orders.lookup` with role USER | Passes matcher, still must check order ownership |
| M4 | Direct SEND `/topic/public` | Rejected per MESSAGE policy |
| M5 | SUBSCRIBE `/topic/private` outside allowlist | Rejected |
| M6 | Alice SENDs request to read Bob's order | Bob's data not broadcast |
| M7 | User loses role/session while connection stays open | Revocation/revalidation mechanism applies per policy |
| M8 | Client sends oversized message or too many subscriptions | Limited/rejected appropriately |

Verify **no side effects** or accidental private data broadcasts occur, rather than merely confirming an ERROR frame. This is a commonly missed part of WebSocket testing.

## 15. Hands-On Verification: Browser, Curl, and STOMP Client

### 15.1. Two Cross-Origin Browser Pages

Create two test pages on domains owned by the team:

- `https://app.example.com/ws-test.html`.
- `https://evil.example.org/ws-test.html`.

Same script:

~~~html
<button id="open">Connect WebSocket</button>
<pre id="output"></pre>

<script>
  const output = document.querySelector("#output");

  document.querySelector("#open").addEventListener("click", () => {
    const socket = new WebSocket("wss://api.example.com/ws");

    socket.onopen = () => {
      output.textContent += "WebSocket open\n";
    };

    socket.onmessage = (event) => {
      output.textContent += "Message: " + event.data + "\n";
    };

    socket.onerror = () => {
      output.textContent += "WebSocket error\n";
    };

    socket.onclose = (event) => {
      output.textContent += "Closed: " + event.code + "\n";
    };
  });
</script>
~~~

This tests only **handshake/native WebSocket** and does not automatically send STOMP CONNECT. If the server requires STOMP and closes the connection because it receives no CONNECT within the timeout, use a STOMP library for full testing.

**What to observe:**

1. On the valid app page, does the browser send `Origin: https://app.example.com`?
2. Does the server return HTTP 101 or 401/403?
3. On the evil page, does the server reject the handshake due to Origin or missing session?
4. Is CSP `connect-src` blocking `wss://api.example.com` before the handshake?
5. Do WebSocket messages pass through message-layer authentication/authorization steps?

Never use real user production sessions or data to experiment with untrusted pages.

### 15.2. Curl Only Observes Part of the HTTP Handshake

~~~bash
curl -i --http1.1 "https://api.example.com/ws" \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://evil.example.org"
~~~

This command helps inspect the request route and server/proxy reaction to Origin, **but curl does not become a full STOMP client**. Without a cookie/token, a 401 may come from HTTP auth before the Origin policy. On a different server/proxy version, a handshake failure could be 400/403 due to missing protocol requirements.

Do not interpret HTTP 101 from an HTTP tool as proof that STOMP CONNECT/SEND/SUBSCRIBE are allowed.

### 15.3. Non-Browser WebSocket Clients Can Spoof Origin

An important test uses a dedicated WebSocket client capable of customizing HTTP handshake headers to try:

- Spoofed Origin `https://app.example.com` without a token/session.
- Unfamiliar Origin with valid test credentials, to verify Origin policy.
- Valid Origin, authenticated, but STOMP CONNECT missing CSRF token.
- Valid CONNECT followed by unauthorized SEND/SUBSCRIBE.
- Message containing another user's object ID.

Expected result: **authentication/authorization must hold regardless of what Origin the client declares**. Non-browser clients do not enforce SOP, making this a high-value differentiating test.

### 15.4. Integration Testing with Spring WebSocketStompClient

When the app uses a Servlet STOMP broker, `WebSocketStompClient` combined with `StandardWebSocketClient` can simulate handshakes and STOMP frames in integration tests. Test structure should include:

~~~text
Given:
  - Spring Boot test server running on a random port.
  - An authenticated test account with a valid session/ticket.
  - Test CSRF token issued per the matching repository/session.
  - WebSocketStompClient capable of handshake and STOMP CONNECT.

When:
  1) Handshake with valid Origin, valid principal.
  2) STOMP CONNECT with matching CSRF native header.
  3) SUBSCRIBE destination /user/queue/updates.
  4) SEND destination /app/orders.lookup, orderId owned by the user.

Then:
  - CONNECTED succeeds.
  - Response message reaches the right user, right order, without sending other users' data.

Negative tests:
  - Origin outside allowlist: handshake does not open.
  - Missing CSRF CONNECT: no CONNECTED.
  - SEND to /topic/**: denied.
  - SUBSCRIBE to private destination: denied.
  - Another user's orderId: no data leak/side effect.
~~~

This is a **test design**, not pretending to be test code already executed in a specific project. Handle async results, timeouts, STOMP ERROR/close events, and reconnect policies. `MockMvc` only tests part of HTTP routing/security; it does not replace WebSocket upgrade + STOMP frame tests.

## 16. Common Errors and Categorization

| Symptom | Potential Cause | Diagnostic Direction |
| --- | --- | --- |
| Fetch HTTP returns CORS error, yet WebSocket still opens | Two protocols have different Origin mechanisms | Check `http.cors(...)` and WebSocket endpoint Origin policy separately |
| WebSocket from evil origin opens | Endpoint allows overly broad origins or lacks Origin guard | Check `setAllowedOrigins`, patterns, and gateway |
| WebSocket handshake 403 | Disallowed Origin, HTTP auth/CSRF on special transport, or gateway block | Inspect HTTP request/response before STOMP |
| Handshake 401 | Missing session/token or security matcher requiring auth | Check cookie policy and HTTP SecurityFilterChain |
| HTTP 101 then STOMP CONNECT fails | Missing/wrong CSRF native header, principal, or interceptor | Inspect STOMP CONNECT/ERROR and token source |
| HTTP 101, CONNECTED, SEND rejected | Inbound message authorization | Check `simpDestMatchers`, roles, and types |
| Client receives another user's messages | Misrouting, overly broad topic/subscription, missing object auth | Check `convertAndSendToUser`, ACL/tenant before broadcast |
| Browser does not send cookie despite right Origin | SameSite/Secure/Domain/Path/third-party policy | DevTools Cookies, request headers, and login state |
| Frontend reports CSP `connect-src` | Frontend CSP blocks WebSocket URL | Allow `wss://api.example.com` only when truly trusted |
| HTTPS frontend opening `ws://` blocked | Mixed content/TLS | Use `wss://` and configure proxy TLS |
| Browser works direct only, fails via reverse proxy | Gateway not forwarding upgrade/route/Origin | Check Upgrade, Connection, TLS termination, path |
| Browser succeeds yet non-browser tool accesses improperly | Origin mistaken for authentication | Require real auth/authorization; Origin check is only an extra layer |
| `null` Origin unexpectedly allowed | Overly broad policy or buggy custom Origin guard | Reject opaque Origin unless explicitly required and controlled |
| SockJS fallback fails despite working native WS | Different CORS/CSRF on XHR fallback | Check transport, OPTIONS/POST, cookies, and endpoint |
| Logged out yet WebSocket still receives data | Session alive, subscription/connection not revoked | Close or revalidate permissions and at broadcast time |
| Some "internal" subdomains get unexpected access | `*.example.com` pattern too broad | Review ownership/governance of every hostname |
| Broker receives direct SEND to `/topic/**` | Message rules do not block broker destinations | Deny client MESSAGE to broker destinations |
| Right Origin yet user lacks object permission | CORS does not replace server authorization | Check principal + object ID/tenant in service |

### 16.1. Diagnosis by Three Milestones

~~~text
A. No WebSocket connection yet:
   HTTP TLS/proxy -> CSP -> Origin validation -> HTTP authentication.

B. WebSocket open yet STOMP unusable:
   CONNECT native headers -> CSRF token -> principal/message security.

C. CONNECTED yet command/subscription fails:
   SEND/SUBSCRIBE type + destination -> role -> object/tenant ACL
   -> server routing -> lifecycle/revocation.
~~~

**Never fix an error at milestone A by disabling authorization at milestone C**, and never use HTTP CORS headers to "fix" a STOMP CONNECT missing a CSRF token.

## 17. Pre-Deployment Checklist

- [ ] Distinguished Fetch SOP/CORS from native WebSocket Origin handshake.
- [ ] WebSocket endpoint has a concrete Origin allowlist; does not implicitly trust all same-site subdomains.
- [ ] Tested valid origin, unfamiliar origin, different scheme/port, spoofed hostname, and `Origin: null`.
- [ ] HTTP handshake route has proper authentication; Origin is not treated as a principal.
- [ ] Browser sends cookies under the intended policy without exposing session IDs in URLs/logs.
- [ ] If authenticating tokens on STOMP CONNECT, interceptor and execution order are clearly designed.
- [ ] STOMP CONNECT enforces CSRF when using Spring Security Messaging with browser sessions.
- [ ] HTTP CORS for the CSRF token endpoint is configured separately, only for trusted frontends.
- [ ] Inbound MESSAGE/SUBSCRIBE are deny by default; clients cannot SEND directly to broker destinations.
- [ ] Role/ownership/tenant are checked server-side in handlers/services without trusting payload IDs/roles.
- [ ] Session/logout/role changes have a strategy to revoke or revalidate connections/subscriptions.
- [ ] CSP `connect-src` allows only needed `wss://` endpoints; HTTPS/TLS/HSTS remain intact.
- [ ] Gateway forwards WebSocket handshake/proxy headers properly without stripping Origin validation.
- [ ] SockJS fallback, if enabled, is tested separately for HTTP CORS/CSRF.
- [ ] WebFlux native WebSocket has Origin guard + HTTP authentication + per-message authorization.
- [ ] Browser tests cover allowed and blocked origins, plus non-browser tests spoofing Origin.
- [ ] Verified data is **not leaked** on unauthorized SUBSCRIBE/SEND, not merely checking for an ERROR frame.
- [ ] Enforced limits on message size, send rate, subscription count, and idle connections.

## 18. Practice Questions with Explanations

**Scenario 1 — Fetch Blocked by CORS.** `fetch()` from `evil.example.org` cannot read `/api/me`, yet `new WebSocket("wss://api.example.com/ws")` still reports open. Is this a contradiction?

**Explanation:** No. Native WebSocket does not execute Fetch CORS preflight/ACAO. The WebSocket server must validate Origin independently and protect the handshake/messages.

**Scenario 2 — Same-Site.** Customer-managed `usercontent.example.com` is cross-origin from `api.example.com` yet same-site. Does a `SameSite=Lax` cookie always prevent that connection from using the session?

**Explanation:** No. SameSite is not a trust boundary between same-site subdomains. A specific Origin allowlist and CSWSH/message CSRF defenses are required.

**Scenario 3 — Spoofed Origin.** A non-browser WebSocket client sends `Origin: https://app.example.com`. Can the server trust this is an app user?

**Explanation:** No. Non-browser clients can set Origin arbitrarily; token/session verification, roles, and object-level authorization are required.

**Scenario 4 — Handshake 101.** The backend returns HTTP 101. Does that mean STOMP SEND to `/topic/admin` will be accepted?

**Explanation:** No. 101 is only the handshake result. STOMP CONNECT can be blocked by CSRF, and SEND/SUBSCRIBE have separate message authorization.

**Scenario 5 — Adding ACAO.** A WebSocket handshake from an evil site is rejected. A dev tries adding `Access-Control-Allow-Origin: *` to the response. Does this solve it properly?

**Explanation:** No. ACAO is not the mechanism native WebSocket requires. Inspect the Origin allowlist, authentication, proxy, and message protection; never open wildcards arbitrarily.

**Scenario 6 — Browser Lacks Authorization Header.** An SPA has a bearer token and wants to put it in HTTP Authorization when calling `new WebSocket(...)`. What is the right common approach?

**Explanation:** The browser WebSocket API does not allow setting arbitrary HTTP headers. Choose protected cookie authentication or design token authentication at STOMP CONNECT with a verifying interceptor; avoid putting long-lived tokens in query strings.

**Scenario 7 — CSRF CONNECT.** The browser opens a socket, yet STOMP CONNECT is rejected despite a valid Origin. What should be checked?

**Explanation:** Whether the CSRF token is in the **STOMP native CONNECT header** for the right session, whether the repository/request handler matches, and whether the principal is authenticated.

**Scenario 8 — Subscribing to Private Topic.** Alice is allowed to SUBSCRIBE to Bob's `/topic/orders/2002` merely because she is logged in. Where is the bug?

**Explanation:** Missing object/tenant authorization for SUBSCRIBE and potentially missing routing checks when broadcasting data. CORS/Origin do not protect ownership.

**Scenario 9 — CSP Blocks.** The console reports a `connect-src` violation for `wss://api.example.com/ws`. Does this definitely mean the WebSocket Origin policy is wrong?

**Explanation:** No. Frontend CSP can block the connection before the handshake. Add only trusted endpoints to CSP while keeping server Origin/auth/message security.

**Scenario 10 — SockJS Differs from Native.** Native WebSocket works yet SockJS XHR POST returns 403. Did browser WebSocket suddenly start using CORS preflight?

**Explanation:** No. SockJS fallback uses HTTP/XHR transports that can be subject to separate CORS/HTTP CSRF. Identify the actual transport and protect CONNECT separately.

**Scenario 11 — Logout.** A user logs out over HTTP yet the socket still receives messages from a private topic. Does changing `setAllowedOrigins(...)` fix this?

**Explanation:** No. Lifecycle mechanisms, session revocation, subscription cancellation/connection closing, and permission checks at broadcast time are required.

**Scenario 12 — WebFlux.** A WebFlux app configured `ServerHttpSecurity.pathMatchers("/ws").authenticated()`. Does it automatically get STOMP SEND/SUBSCRIBE authorization like Servlet?

**Explanation:** No. WebFlux native WebSocketHandler is not automatically a STOMP broker. You must parse, validate, and authorize every message, or integrate a separate STOMP solution with matching security.

---

**Remember:** **Fetch CORS and native WebSocket enforce the same-origin boundary differently.** Browsers do not use OPTIONS preflight/ACAO to let JavaScript use an already-accepted WebSocket; the server must check **Origin right at the handshake** to prevent CSWSH. Origin validation is not authentication, SameSite cookies do not mean same-origin, and HTTP 101 does not grant permission to all STOMP frames. With Spring Security, protect **HTTP handshake, STOMP CONNECT/CSRF, SEND/SUBSCRIBE, and object/tenant permissions**; in WebFlux native, protect the handshake and **each message** in the handler/service.

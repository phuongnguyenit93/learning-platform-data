# Distinguishing Between Session, User, Login State, and Network Connection

When a web application needs to remember who is acting, it is very easy to lump several different concepts under the single word "session". In Spring Session, it is essential to separate **user**, **HTTP session**, **login state**, and **network connection**. These four concepts are related, but they represent four distinct types of information. Understanding them properly helps you design authentication, cart storage, logout, and multi-instance deployments without mistakenly depending on a specific connection or server.

## 1. Why Distinguish Between Them?

HTTP is designed around a stateless model at the protocol level: each request can be processed independently. A request arriving at the server does not inherently carry the entire history of previous requests. If an application needs to know who the current request belongs to, what is currently in the shopping cart, or whether that person is logged in, the application must have a way to link requests together.

A common approach is to use a cookie containing a **session ID**. The browser sends the cookie in matching requests; the server uses that ID to look up stored session data. Spring Session provides a mechanism to manage `HttpSession` and store sessions in a data store, such as Redis or JDBC. When multiple instances share a session store, a subsequent request can be handled by a different instance and still find the same session.

This mechanism does not turn the user, session, login state, and network connection into a single object. Each retains its own lifecycle and purpose.

## 2. The Four Core Concepts

| Concept | What Does It Represent? | Example | What Not to Infer |
|---|---|---|---|
| **User** | Business identity in the system | Account with userId = 42, email, and profile | One user has only one session |
| **HTTP Session** | An interaction context maintained by the server across multiple requests, usually identified by a session ID | Session containing a shopping cart, UI preferences, and authentication data | The session is the user or is the TCP connection |
| **Login / Authentication State** | The result of authentication and the identity accepted by the application within a context | `SecurityContext` holding an `Authentication` representing an authenticated user | Having a session ID means being logged in |
| **Network Connection** | The data transport channel between client and server at the network/transport layer | A TCP connection with TLS, or an HTTP/2 connection | While the connection is open the session is valid; closing the connection deletes the session |

### 2.1. A User Is a Business Identity

A user is the entity recognized by the application: a customer account, employee, or administrator. A user usually has a stable identifier such as userId, along with business attributes and granted permissions.

A single user can log in from multiple devices or browsers at the same time. For example, the same account might have a session on a laptop, a session on a phone, and a session in a private browser window. Each session can have its own session ID, activity timestamp, and lifecycle.

Conversely, a session can be created before a user logs in. For instance, a visitor adds items to a shopping cart while not yet having an account. Upon logging in, the application can associate or migrate the anonymous session's cart data to the account according to business policy.

Therefore, you should not use the session ID as a user key, nor treat deleting a session as deleting an account.

### 2.2. A Session Is a Context Maintained Across Multiple Requests

An HTTP session is a server-side state area bound to a client context. In the Servlet API, applications typically interact with a session via `HttpSession`:

    @GetMapping("/cart")
    public CartView getCart(HttpServletRequest request) {
        HttpSession session = request.getSession(false);

        if (session == null) {
            return CartView.empty();
        }

        Cart cart = (Cart) session.getAttribute("cart");
        return cart == null ? CartView.empty() : CartView.from(cart);
    }

`getSession(false)` only retrieves an existing session and returns `null` if the request is not yet associated with any session; it does not automatically create a new session. Using this approach in endpoints that only need to inspect a session helps avoid unintended session creation. If a session needs to be created, the application can use `request.getSession()` or a mechanism suited to the business flow.

A session is typically recognized by the browser via a cookie containing a random, hard-to-guess ID. The cookie does not necessarily contain all of the session data. In the Spring Session model with Redis or JDBC, data is stored in a server-side store; the cookie primarily carries the identifier for the server to look up.

The Session ID is sensitive information because anyone holding a valid session ID may be able to use that session. Do not put passwords, personal information, or permissions directly into the ID. Do not generate predictable IDs on your own.

### 2.3. Login State Is the Result of Authentication

Login is the process of verifying credentials, such as a password, an OTP code, or an SSO mechanism. After successful authentication, the application has an authenticated identity along with related details such as principal and authorities.

In a Spring Security application using session-based authentication, authentication information is typically represented by `Authentication` inside `SecurityContext`. `SecurityContext` can be saved and restored across requests through Spring Security's context storage mechanism; in a stateful Servlet configuration, `HttpSession` is usually the storage location used. Spring Session replaces the container's `HttpSession` storage with its own repository, allowing the context to travel with a session shared across instances.

Crucially, **having a session does not mean being logged in**. A session may simply contain a guest visitor's shopping cart, or continue to exist after authentication credentials have been cleared. Similarly, you should not automatically conclude that a user is logged in just because the browser sends a cookie named session. The application must let the security mechanism verify the session and authentication state.

It is also important to distinguish the login state of a single session from the account state. A user can log out on a phone while remaining logged in on a laptop. If a business requirement mandates locking an account or revoking all sessions after a password change, the application must implement an account-wide session revocation policy; invalidating only the current session is not enough.

Some applications configure Spring Security in a stateless manner, such as authenticating every request with a bearer token. In that case, Spring Security does not need to use an HTTP session to maintain login state. The application can still create an HTTP session for another purpose, but that session does not automatically become the store for authentication state.

### 2.4. A Network Connection Is a Transport Channel

A TCP/TLS connection or HTTP/2 connection carries requests and responses between client and server. A connection may be reused across multiple requests, or closed and re-established due to timeouts, network switches, proxies, or load balancing.

An HTTP session can span multiple network connections. For example, a user logs in on a phone over Wi-Fi, turns off Wi-Fi, and switches to cellular data. The old connection may drop, but as long as the browser still sends a valid session ID cookie and the session has not expired, the new request can still restore the session.

The converse is also true: an open network connection does not prove the user is logged in. A single connection can carry multiple requests with different cookies, or requests without a session cookie. Therefore, never use socket state, IP address, or connection liveness to replace session management and authentication mechanisms.

## 3. How They Relate in a Request Flow

For example, a logged-in user opens an account page. The browser sends the session cookie with the request. The application uses the session ID to load the session, restore security details, and then check access permissions.

    Browser
       | GET /account + session ID cookie
       v
    Load balancer
       | Forward request to instance A
       v
    Spring instance A
       | Look up session by session ID
       v
    Redis / JDBC
       | Return session data and SecurityContext
       v
    Spring instance A
       | Restore Authentication, check permissions
       v
    Browser receives response

Each step has a distinct meaning:

1. **Browser sends cookie:** the cookie indicates which session ID the client is presenting. It does not prove identity on its own unless the server verifies the session.
2. **Load balancer selects instance:** the request can arrive at instance A or B. Instance selection is a routing decision, not session identification.
3. **Spring Session looks up session:** the repository uses the ID to fetch session data from the shared store. If the session does not exist or has expired, the application treats it as having no valid session.
4. **Spring Security restores authentication:** in an appropriate stateful configuration, the context is read from the session so the application knows the current principal and authorities.
5. **Application processes business logic:** checks permissions for the endpoint and builds the response. The network connection merely transports data throughout the entire process.

When the next request is routed to instance B, B can still load the same session if the instances are configured to share the same repository and the same way of interpreting session data. This is the primary benefit of Spring Session in multi-instance environments.

## 4. Lifecycle of a Session and Login State

A common flow can unfold as follows:

1. The user visits a public page. The application might not create a session yet, or it might create an anonymous session to store a shopping cart.
2. The user submits login credentials. The application verifies the credentials and determines the principal.
3. After successful authentication, the application binds the authentication state to the session according to the security configuration. The Session ID must be changed or rotated after authentication to reduce session fixation risk; Spring Security provides session fixation protection strategies.
4. Subsequent requests send the session cookie. Spring Session loads the session data, Spring Security restores the context, and the application checks permissions.
5. When the user logs out, the application clears the authentication state and invalidates the session according to configuration. The browser must also delete the session cookie to stop sending the old ID.
6. If there is no activity within the configured duration, the session expires. A later request must not treat the old session as valid.

It is necessary to distinguish **cookie lifetime** from **server-side session lifetime**. A cookie can be configured to live until the browser closes or have `Max-Age`/`Expires`; meanwhile, the server-side session has a maximum inactivity timeout (`inactivity timeout`) and a corresponding TTL in the repository. These two lifetimes are related but do not necessarily match. Deleting the cookie in the browser removes the ID from the client, but does not necessarily delete the session record in Redis or JDBC immediately. Invalidating the session on the server side is the critical step to revoke a known session.

Spring Session manages the `HttpSession` lifecycle through its repository. Depending on the repository type and configuration, session data can be stored in Redis or a relational database. When running multiple instances, all instances need to share the same session store, namespace, and compatible configurations. If each instance uses an independent store, a request routed to another instance may fail to find the session the client is presenting.

## 5. Example: One User, Multiple Sessions, and Multiple Connections

Suppose account userId = 42 logs in on two devices:

| Context | User | Session ID | Login State | Network Connection |
|---|---|---|---|---|
| Laptop | 42 | S-A | Logged in | May change across multiple connections |
| Phone | 42 | S-B | Logged in | May change across multiple connections |

Both sessions belong to the same user but have separate IDs and lifecycles. If the user logs out on the laptop, the application typically invalidates S-A; S-B can continue working. If policy requires logging out of all devices, the application must track sessions by principal and revoke all associated sessions.

Another example: a user is viewing their account page when the network drops. Upon reconnecting, the browser resends cookie S-A. If the session is still valid and has not been revoked, the server can restore the session. This demonstrates that the session does not depend on keeping a single TCP connection alive.

## 6. Common Misconceptions and Consequences

| Misconception | Consequence | Correct Understanding |
|---|---|---|
| Using userId as the session ID | Multiple sessions of the same user collapse into one; the ID leaks information easily and is hard to protect | A Session ID is a random identifier, unique to each session |
| Treating every session as logged in | Anonymous visitors may mistakenly access features requiring authentication | Check authentication state with Spring Security and enforce authorization |
| Assuming one user has only one session | Logging in on a new device may inadvertently overwrite or drop the old device's session | Design a one-user-to-many-sessions relationship if business rules allow |
| Treating a session as bound to a TCP connection | Network drops or reconnects falsely log users out | Sessions are identified by Session ID and stored independently of connections |
| Only deleting the cookie on logout | The server-side session record may remain valid if the ID was leaked elsewhere | Invalidate the session on the server side and delete the cookie on the client |
| Thinking Redis automatically makes everything secure | Sessions can still be stolen, misconfigured, or accessed without authorization | Protect cookies, Session IDs, the data store, and repository access permissions |

## 7. Design Implications with Spring Session

When designing a Spring Session application, decide clearly which data belongs to the account and which data belongs only to the session. Profile, roles, and account lock status typically belong to the user domain. Temporary shopping carts, the current step in a multi-step wizard, or UI preferences may belong to the session, depending on business requirements. Do not store long-lived data in the session merely because reading and writing it is convenient.

For applications running multiple instances, Spring Session allows instances to access sessions together via a shared repository. Redis is often suitable when fast access and TTL are needed; JDBC may be suitable when you want to store sessions in an existing relational database management system. Either choice requires considering availability, backups, access control, serialization, capacity, and behavior when the data store fails.

Session cookies need to be protected with HTTPS and appropriate attributes. Typically, consider `Secure` to send only over HTTPS, `HttpOnly` so browser-side JavaScript cannot read the cookie, and `SameSite` to control sending cookies in cross-site contexts. The exact configuration depends on login architecture, domains, and navigation flows. After successful authentication, rotate the session ID to mitigate session fixation risks. Never write session IDs to application logs or put them in URLs.

You also need to clearly define the logout scope. Logging out of the current session, logging out of all sessions for an account, locking an account, and revoking tokens are different requirements. If the system needs to limit concurrent sessions or let users view and terminate sessions on other devices, add principal-based session tracking and handle concurrency carefully.

## 8. How to Test This Model in Practice

You can verify the distinctions above with small scenarios:

- Send two consecutive requests with the same cookie: if the session is still valid, the application reads the same session data.
- Send a request without a cookie: the application must not infer that the user is logged in solely from the network connection.
- Create an anonymous session with a cart: confirm the session exists without an authentication state.
- Log in and inspect the session ID: confirm the session fixation protection strategy is applied.
- Use the same cookie to call two instances sequentially: confirm the shared repository allows both instances to restore the same session.
- Log out and resend the old cookie: the server must reject the invalidated session.
- Log in with the same account on two browsers: confirm two independent sessions exist and verify the exact logout policy.
- Disconnect and restore the network while the session has not expired: confirm the session does not depend on the initial TCP connection.
- Wait past the inactivity timeout and resend the cookie: confirm an expired session is no longer accepted.

These scenarios help isolate errors in cookies, repository, authentication, and connectivity. When a request fails, determine whether the session was not found, the session expired, authentication is no longer valid, permissions are missing, or simply the connection to the server failed. Each cause requires its own handling and observability.

## Conclusion

A user is a business identity; a session is a stateful context maintained across multiple requests; login state is the authentication result bound to a context or verified per request; and a network connection is merely a transport channel. Spring Session manages Servlet sessions and allows storing them in a shared store such as Redis or JDBC, enabling multiple instances to handle requests belonging to the same session. When designing, keep the boundaries between these four concepts clear so that login, expiration, logout, multi-device usage, and distributed deployment are handled properly.

# HTTP/1.1-Only, Static Content Limitations, and Choosing Another Tool for HTTPS or Application Processing

## 1. Practical Role of `jwebserver`

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command. It is a minimal HTTP server to quickly serve a directory tree during development, testing, and debugging. The tool remains present in modern JDKs, including JDK 27.

The `jwebserver` command is designed for a narrow purpose: receiving HTTP/1.1 requests and returning static files in the document root. While running, the server can:

- Return a file's content when a URL maps to that file.
- Return an index file when a URL points to a directory with an index.
- Generate a directory listing when a directory lacks an index.
- Accept GET and HEAD requests.
- Auto-select MIME types from a built-in table and log requests.

The tool does not provide HTTPS, HTTP/2, HTTP/3, dynamic content processing, login, sessions, database access, or business workflows. This is an intentional design limitation, not a setting waiting to be enabled.

For example, when you want to quickly preview a static website in the `public` directory:

```sh
jwebserver -d ./public -p 8000
```

Open:

```text
http://127.0.0.1:8000/
```

This command suffices for viewing HTML, CSS, JavaScript, images, and static resources during development.

> **Usage scope:** Oracle describes Simple Web Server as intended for prototyping, testing, and debugging. JDK 27 documentation also confirms only HTTP/1.1 is supported; HTTP/2 and HTTPS are not supported. Do not treat `jwebserver` as a production server.

## 2. What Does HTTP/1.1-Only Mean?

HTTP is the protocol clients and servers use to exchange requests and responses. `jwebserver` supports only HTTP/1.1.

This means clients can send HTTP/1.1 requests such as:

```http
GET /index.html HTTP/1.1
Host: 127.0.0.1:8000
```

The server returns status, headers, and file content over HTTP/1.1.

Other protocol versions have distinct characteristics:

| Protocol | General characteristics | jwebserver |
| --- | --- | --- |
| HTTP/1.1 | Common request/response protocol; can reuse connections. | Yes. |
| HTTP/2 | Multiplexing over a single connection, header compression, binary framing. | Not supported. |
| HTTP/3 | HTTP running over QUIC, using UDP and TLS integrated into QUIC. | Not supported. |
| HTTPS | HTTP secured with TLS. HTTPS is HTTP over a TLS connection, not a separate HTTP version. | Not supported in the CLI. |

HTTP/2 and HTTP/3 can improve connection efficiency in suitable environments, though not every website requires them. If deployment requirements demand a specific protocol version, choose a server or gateway that explicitly documents support for that version.

You cannot turn `jwebserver` into an HTTP/2 or HTTP/3 server by changing ports, adding bind parameters, or altering URL names.

## 3. Static Content Differs from Dynamic Content

### 3.1. Static files

Static files are resources that already exist on the filesystem before a request arrives at the server. Example:

```text
public/
├── index.html
├── about.html
├── css/
│   └── site.css
├── js/
│   └── app.js
└── images/
    └── logo.png
```

When a client requests `/css/site.css`, the server reads the matching file and returns its bytes. The content is not recomputed per user or per request data.

Resources commonly served as static files:

- Built HTML, CSS, and JavaScript.
- Images, fonts, videos, and downloadable documents.
- Pre-prepared JSON files or sample data.
- Documentation and demo pages.

### 3.2. Dynamic content

Dynamic content is generated or processed when a request arrives. Examples:

- `GET /api/orders/123` reading order data from a database.
- `POST /login` verifying login credentials.
- `POST /files` validating and storing an uploaded user file.
- `GET /reports?month=11` computing a report based on parameters.
- A page personalizing content for the current user.

These behaviors require application code, request validation, data access, and constructing responses based on processing outcomes. `jwebserver` does not execute Java code or server-side scripts when a client requests a URL; it only returns static resources.

### 3.3. JavaScript running in the browser does not make the server a dynamic server

A website may have JavaScript running in the browser, calling remote APIs and updating the UI. That does not mean `jwebserver` executes application logic on the server side.

Example:

```html
<script>
  fetch("/api/products")
    .then(response => response.json())
    .then(products => renderProducts(products));
</script>
```

`jwebserver` can serve the HTML/JavaScript file containing the code above. Yet when the browser calls `/api/products`, the server only looks for a matching static file. It does not query a database or dynamically generate JSON.

To give a website dynamic APIs, you need a backend processing requests or a separate API service.

## 4. Limitations to Recognize Before Choosing `jwebserver`

| Need | Does jwebserver satisfy it? | Explanation |
| --- | --- | --- |
| Previewing a static website on a personal machine | Yes. | This is the primary purpose. |
| Serving built HTML/CSS/JS | Yes. | Files are returned as static resources. |
| Browsing directory listings | Yes. | Server generates an HTML page if the directory lacks an index. |
| Handling GET and HEAD | Yes. | These are the two supported methods. |
| Handling POST for login | No. | No default business handler. |
| Uploading, editing, or deleting files over HTTP | No. | No data-writing API. |
| Querying a database | No. | No business layer or data connection. |
| Using HTTPS/TLS in the CLI | No. | CLI has no certificate or TLS options. |
| Using HTTP/2 or HTTP/3 | No. | CLI supports HTTP/1.1 only. |
| Authentication, sessions, user authorization | No. | No account or session mechanism. |
| Load balancing, rate limiting, reverse proxy | No. | Requires separate infrastructure components. |

One distinction to make: the JDK has HTTP server APIs broader than the CLI command. The `HttpServer` and `HttpsServer` APIs can be used to write embedded servers and register handlers. However, that is application programming via APIs, not a configuration option of `jwebserver`.

## 5. When Should You Still Use `jwebserver`?

Choose `jwebserver` when you want a concise, minimal-config tool and only need to serve static content.

Suitable scenarios:

1. Quickly previewing a built frontend website.
2. Checking HTML, CSS, images, and relative paths.
3. Experimenting with MIME types and response headers.
4. Serving documentation or sample data during an internal working session.
5. Testing GET/HEAD behavior and directory listings.
6. Reproducing a static-resource issue in a local environment.
7. Running a temporary server for another device on a test network to reach, once access scope is clearly understood.

Example:

```sh
jwebserver -b 127.0.0.1 -p 8000 -d ./dist -o info
```

The command above serves the `dist` build directory on loopback. The CLI's default bind is also loopback, and the default port is 8000.

If you only need to view content from the development machine itself, keep the loopback bind address. When binding to `0.0.0.0` or `::`, the server listens on all network interfaces and may be reachable from other machines on the network. Oracle's documentation warns to use this only when you are sure the server does not expose sensitive data.

## 6. When You Need HTTPS for a Static Website

HTTPS protects data in transit using TLS. It lets clients verify server identity and protects confidentiality/integrity of data over the connection.

The `jwebserver` CLI does not support HTTPS. When you need to serve a static website over HTTPS, there are two common approaches.

### 6.1. Using a web server or reverse proxy with TLS

A dedicated web server can serve static files directly and manage TLS. A reverse proxy can also accept HTTPS on the client side and then forward requests to a backend service.

Example diagram:

```text
Browser
   |
   | HTTPS
   v
Reverse proxy / web server
   |  - TLS certificate
   |  - HTTP policy
   |  - static file delivery
   |
   v
Application server (if any)
```

Commonly used tools:

- **Caddy:** convenient when you want automatic TLS configuration in many deployment scenarios.
- **Nginx:** commonly used as a web server, reverse proxy, and TLS termination point.
- **Apache HTTP Server:** can serve static files and configure TLS/reverse proxying.

These are examples to choose from based on your operational environment. You must check certificate requirements, DNS, automatic renewal, TLS configuration, and your organization's deployment practices.

For a simple static website, a TLS-enabled web server can serve the build directory directly. There is no need to run `jwebserver` behind it without a specific reason.

### 6.2. Reverse proxy forwarding TLS to an HTTP backend

Another architecture is:

```text
Browser
   |
   | HTTPS
   v
Reverse proxy
   |  TLS termination
   |
   | Internal HTTP
   v
Backend
```

In this model, the client connects over HTTPS to the reverse proxy. The proxy terminates TLS and forwards requests to the backend over an internal HTTP connection.

If the backend sits on the same machine or inside a controlled private network, internal HTTP may be suitable. If traffic traverses untrusted networks or network boundaries, evaluate hop-to-hop encryption and configure internal TLS when needed.

Do not assume that simply enabling HTTPS on a reverse proxy automatically encrypts the entire path behind it.

### 6.3. Testing HTTPS properly

Once the server is configured with a valid certificate, test with:

```sh
curl -I https://example.test/
```

If using an internal CA or test CA, supply the trusted CA to curl:

```sh
curl --cacert ./dev-ca.pem -I https://example.test/
```

Avoid using `-k` or `--insecure` as a long-term configuration habit. This option skips certificate verification and can mask server authentication errors.

## 7. When You Want to Stay in Java and Build Your Own HTTPS Server

The JDK's `jdk.httpserver` module provides the `HttpServer`, `HttpsServer`, `HttpHandler` APIs, and related configuration classes.

- `HttpServer` provides an embedded HTTP server.
- `HttpsServer` extends `HttpServer` to support HTTPS.
- `HttpsConfigurator` configures SSL/TLS for HTTPS connections.
- `HttpHandler` processes requests and produces responses.

This is an option when a Java application needs a small HTTP/HTTPS server embedded inside the application's own process. It lets you control routes and process requests in Java code.

### 7.1. `HttpsServer` requires an `SSLContext`

You cannot simply change the URL from `http://` to `https://` and expect `HttpServer` to enable TLS automatically.

An `HttpsServer` must be configured with an `HttpsConfigurator`, and that configurator uses an `SSLContext` to establish TLS.

A server-side `SSLContext` is typically initialized with key material containing the server's private key and certificate chain. The example below uses a PKCS12 file named `server.p12` and reads the password from an environment variable.

### 7.2. Minimal embedded HTTPS server example

```java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

public class EmbeddedHttpsServer {
    public static void main(String[] args) throws Exception {
        String passwordValue = System.getenv("KEYSTORE_PASSWORD");
        if (passwordValue == null || passwordValue.isBlank()) {
            throw new IllegalStateException(
                "Set the KEYSTORE_PASSWORD environment variable first.");
        }
        char[] password = passwordValue.toCharArray();

        KeyStore keyStore = KeyStore.getInstance("PKCS12");
        try (var input = Files.newInputStream(Path.of("server.p12"))) {
            keyStore.load(input, password);
        }

        KeyManagerFactory keyManagers = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
        keyManagers.init(keyStore, password);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(
            keyManagers.getKeyManagers(),
            null,
            new SecureRandom());

        HttpsServer server = HttpsServer.create(
            new InetSocketAddress("127.0.0.1", 8443), 0);

        server.setHttpsConfigurator(new HttpsConfigurator(sslContext));

        server.createContext("/api/hello", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                exchange.close();
                return;
            }

            byte[] body = "Hello from HttpsServer"
                .getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8");

            exchange.sendResponseHeaders(200, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        server.start();
    }
}
```

In this example:

1. The `server.p12` file holds the server's private key and certificate chain.
2. `KeyManagerFactory` creates key managers from the keystore.
3. `SSLContext` initializes the TLS configuration.
4. `HttpsConfigurator` attaches the SSL context to the server.
5. `createContext` registers the `/api/hello` route.
6. The handler processes GET and returns UTF-8 text.

This is an example for learning the API, not a complete production configuration. A real application needs certificate lifecycle management, private key protection, authentication and authorization, request size limits, error handling, logging, timeouts, concurrency control, and monitoring.

### 7.3. Creating a test keystore

You can generate a PKCS12 keystore for a local environment using `keytool`:

```sh
keytool -genkeypair \
  -alias local-server \
  -keyalg RSA \
  -keysize 3072 \
  -storetype PKCS12 \
  -keystore server.p12 \
  -validity 30 \
  -dname "CN=localhost" \
  -ext "SAN=dns:localhost,ip:127.0.0.1"
```

The command above creates a self-signed certificate for testing. Browsers or curl will not automatically trust this certificate unless the CA is trusted. For real deployments, use certificates issued by an appropriate CA and protect the private key.

The keystore password in the example is read from the `KEYSTORE_PASSWORD` environment variable. Do not commit passwords or private keys to source control.

## 8. When Dynamic Application Processing Is Needed

If an application needs endpoints, validation, a database, authentication, or business workflows, you can write handlers using JDK APIs or choose an application framework.

### 8.1. Using `HttpServer`/`HttpsServer` for small embedded services

The `HttpServer` and `HttpsServer` APIs allow registering `HttpHandler` instances by context path. A handler can:

- Read method, URI, request headers, and body.
- Validate input data.
- Call a service or database.
- Pick status and response headers.
- Send a response body.

This is suitable for an internal endpoint or a small embedded service with simple requirements. You must design components like authentication, authorization, validation, error mapping, logging, request limits, and lifecycle yourself.

The `com.sun.net.httpserver` API has a minimal design. The JDK 27 module docs explicitly state that the API/SPI is designed to support minimal HTTP server functionality and simple HTTP semantics; the default implementation does not aim to be a full-featured or high-performance HTTP server.

### 8.2. Using an application framework for real backends

When an application has many routes and business components, a framework usually helps organize code and integrate infrastructure better.

Some current examples:

- **Spring Boot:** builds web/API applications with the Spring ecosystem and an embedded server.
- **Quarkus:** builds Java services optimized for cloud/containers and multiple deployment modes.
- **Micronaut:** builds Java applications and microservices with dependency injection and an integrated HTTP server.

Choose a framework based on runtime requirements, team skills, ecosystem, deployment model, and operations. Do not pick a framework just because it can return an HTTP response; consider application lifecycle, security, testing, metrics, tracing, and maintainability.

### 8.3. Distinguishing a file server from an application server

| Criterion | jwebserver | HttpServer/HttpsServer API | Application framework |
| --- | --- | --- | --- |
| Goal | Quickly serve static files. | Build small embedded servers yourself. | Organize and operate web/API applications. |
| Static content | Yes. | Can attach a file handler. | Usually includes static resource support or integrated web server. |
| Dynamic routes | No. | Yes via HttpHandler. | Has routing/controller systems. |
| HTTPS | Not in CLI. | Yes via HttpsServer. | Depends on server/runtime and config. |
| Validation/authentication | No. | Implement yourself. | Richer built-in mechanisms and integrations. |
| Database/business logic | No. | Write yourself in handlers/services. | Integrated ecosystem available. |
| Production suitability | No. | Only if built and operated thoroughly within its limits. | Typically more suitable when properly configured and operated. |

## 9. Architecture Selection by Need

The following diagram illustrates how to pick a tool:

```text
What do you need to serve?
        |
        +-- Just a static website/files for quick testing?
        |        |
        |        +-- Yes --> jwebserver
        |
        +-- Static files needing HTTPS/public access?
        |        |
        |        +-- Yes --> Web server / reverse proxy with TLS
        |
        +-- Small embedded Java service needing HTTPS?
        |        |
        |        +-- Yes --> HttpsServer + SSLContext
        |
        +-- Backend with routes, auth, database, workflows?
        |        |
        |        +-- Yes --> Application framework or suitable server
        |
        +-- Need HTTP/2, HTTP/3, scaling, or gateway?
                 |
                 +-- Yes --> Choose a server/proxy documenting support for those requirements
```

Quick decision table:

| Scenario | Option to consider |
| --- | --- |
| Preview frontend build locally | `jwebserver`. |
| Serve static docs in a dev environment | `jwebserver`. |
| Public static website over HTTPS | Dedicated web server with TLS. |
| Embedded Java app with a few HTTPS endpoints | `HttpsServer` if willing to manage missing pieces yourself. |
| REST API with authentication and database | Java application framework. |
| App needing HTTP/2/HTTP/3 or reverse proxy | Server/proxy supporting those protocols and features. |
| Need static content alongside dynamic backend | Reverse proxy/web server in front and backend application behind. |

## 10. Practice: Serving a Static Site and Identifying When to Switch Tools

### 10.1. Create a static website

Create the structure:

```text
demo/
└── public/
    ├── index.html
    ├── about.html
    ├── css/
    │   └── site.css
    └── api/
        └── sample.json
```

Content of `public/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <link rel="stylesheet" href="/css/site.css">
  <title>Static site</title>
</head>
<body>
  <h1>Static Website</h1>
  <a href="/about.html">About</a>
</body>
</html>
```

Content of `public/css/site.css`:

```css
body {
  font-family: sans-serif;
  max-width: 48rem;
  margin: 3rem auto;
}
```

Content of `public/api/sample.json`:

```json
{
  "message": "Static JSON sample",
  "version": 1
}
```

### 10.2. Run `jwebserver`

From the `demo` directory:

```sh
jwebserver -b 127.0.0.1 -p 8000 -d ./public -o info
```

Open `http://127.0.0.1:8000/` in a browser.

### 10.3. Test static resources

```sh
curl -i http://127.0.0.1:8000/
curl -I http://127.0.0.1:8000/css/site.css
curl -i http://127.0.0.1:8000/api/sample.json
```

URLs pointing to existing files are served as static resources. The JSON in the example is a pre-existing file; the server does not generate JSON from a database.

### 10.4. Try dynamic requests

```sh
curl -i http://127.0.0.1:8000/api/products
curl -i -X POST -d "name=demo" http://127.0.0.1:8000/api/products
```

There is no business handler for `/api/products`. The GET request may return 404 if no matching file or directory exists; POST is not served because the CLI supports only GET/HEAD and may return 405 or 501.

This demonstrates that naming a directory `api` does not automatically create a backend API. A static JSON file and a dynamic JSON endpoint are two different resource kinds.

### 10.5. Determine next requirements

After the test, answer:

- If you only need to display `public` content on the local machine, does the current tool suffice?
- If you need to send login credentials over HTTPS, what component must be added?
- If you need to POST data and persist it to a database, what handling layer is needed?
- If HTTP/2 is required, which protocol must the chosen server or proxy advertise support for?
- If you want to use Java APIs to handle HTTPS yourself, which class creates the server and which configures TLS?

When finished, stop the server with **Ctrl+C**.

## 11. Security and Operational Boundaries

### 11.1. HTTP does not encrypt data in transit

Requests to `http://` are not protected by TLS. If sensitive information is transmitted across an untrusted network, data can be observed or altered in transit.

Do not use plain HTTP to send passwords, tokens, or personal data over public networks.

### 11.2. Bind address determines access scope

By default `jwebserver` binds loopback. Example:

```sh
jwebserver -d ./public
```

By default the server listens only on loopback on port 8000.

If you use:

```sh
jwebserver -b 0.0.0.0 -p 8000 -d ./public
```

the server listens on all IPv4 interfaces. Other machines on the network can connect if firewalls and routing allow.

Do not bind all interfaces just to fix a local access error. Check the loopback URL, port, and document root first.

### 11.3. Document root must contain only content allowed to be public

Files inside the document root can be accessed via URL if served by the server. Do not place source secrets, private keys, config files containing passwords, backups, or user data inside this directory.

Hidden files and symbolic links are excluded from default serving behavior, but that rule should not be relied upon as an application authorization mechanism.

### 11.4. TLS does not replace authentication

HTTPS protects the connection and verifies server identity via certificates. It does not by itself determine whether a user is allowed to view an order, download a file, or perform an administrative action.

The application still needs authentication, authorization, validation, and auditing appropriate for the data and actions it provides.

### 11.5. Operational assessment before going public

A public service must consider:

- TLS certificate lifecycle and protocol configuration.
- Authentication, authorization, and sessions if applicable.
- Request size limits, timeouts, and connection limits.
- Logging, metrics, tracing, and alerting.
- Rate limiting and abuse protection.
- Security updates, backups, and recovery procedures.
- Reverse proxying, load balancing, and multi-instance deployment when needed.

`jwebserver` is not designed to provide these operational capabilities.

## 12. Diagnosing Choosing the Wrong Tool

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Browser errors when opening `https://localhost:8000` | CLI supports HTTP only, no TLS listener. | Use HTTP URL for local testing or choose an HTTPS server/proxy. |
| HTTP/2 requests do not work | CLI supports HTTP/1.1 only. | Choose a server/proxy supporting HTTP/2. |
| Calling an API returns 404 | Server is looking for static files; no business route exists. | Create a backend handler or use an application framework. |
| POST returns 405/501 | Method is outside GET/HEAD. | Choose an API server with appropriate handlers. |
| File downloads instead of displaying | Unsuitable MIME type or browser behavior. | Check Content-Type; use a MIME-configurable handler/server if needed. |
| Other users cannot reach the local server | Server bound to loopback or blocked by firewall. | Change bind address only when network access is truly needed and document root is verified. |
| Static site runs fine yet login does not work | File server lacks authentication/sessions. | Integrate an application backend with authentication. |
| Need uploads yet files are not created | CLI does not handle POST/PUT. | Use a backend API with permission checks and storage handling. |
| HttpsServer runs yet client reports untrusted certificate | Certificate is not trusted by client or hostname mismatches SAN. | Use an appropriate certificate/CA and verify hostname. |
| HTTPS works yet users access unauthorized data | TLS only protects transport; app lacks authorization. | Design permission controls per resource and action. |

## 13. Self-Check Exercises

1. Start `jwebserver` and identify the supported HTTP version.
2. Explain why changing the URL from `http://` to `https://` does not enable TLS for the CLI.
3. Distinguish a static JSON file from a dynamic JSON endpoint.
4. Send POST to `jwebserver` and explain the status received.
5. Compare the roles of `HttpServer` and `HttpsServer`.
6. Explain why `HttpsServer` needs `SSLContext` and `HttpsConfigurator`.
7. Describe a reverse proxy terminating TLS and forwarding requests to a backend.
8. State a case where using a static web server with TLS is preferable to writing Java handlers.
9. State a case where an embedded `HttpsServer` may be suitable and what security parts you must implement yourself.
10. List the requirements that call for using a full framework or production server.
11. Explain why HTTPS does not replace authentication and authorization.
12. Explain why you should not bind `0.0.0.0` when only local testing is needed.

**Completion criteria:** you accurately state the limits of `jwebserver` on modern JDKs, distinguish HTTP/1.1 from HTTPS and static content from application processing, choose appropriate deployment approaches for static websites, embedded Java services, or production backends, and explain the roles of `HttpsServer`, TLS, and reverse proxies.

## 14. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): CLI scope, HTTP/1.1, static files only, GET/HEAD, no HTTP/2 or HTTPS support, bind address, and document root.
- [Oracle Java SE 27 — Module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): distinguishes HTTP-only SimpleFileServer from HTTP/HTTPS APIs; notes the API/SPI is designed for minimal servers and not aimed at full-featured, high-performance servers.
- [Oracle Java SE 27 — HttpServer API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): registering HttpHandler per HttpContext and managing embedded servers.
- [Oracle Java SE 27 — HttpsServer API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsServer.html): HttpsServer extends HttpServer to support HTTPS and requires HttpsConfigurator.
- [Oracle Java SE 27 — HttpsConfigurator API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsConfigurator.html): configuring SSL/TLS parameters for HTTPS connections.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): design goals of Simple Web Server introduced in Java 18.
- [Spring Boot Documentation](https://docs.spring.io/spring-boot/index.html): framework documentation for building Java applications and web services.
- [Quarkus Guides](https://quarkus.io/guides/): documentation for building Java applications and cloud-native services.
- [Micronaut Documentation](https://docs.micronaut.io/latest/guide/): framework documentation for building Java applications and HTTP services.

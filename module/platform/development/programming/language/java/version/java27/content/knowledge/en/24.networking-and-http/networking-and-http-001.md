# URIs, Network Addresses, and Domain Name Resolution

## 1. Three Conceptual Layers: URI, Hostname, and IP Address

In a Java 27 application, a string like **https://api.example.com:8443/v1/items?q=java** contains several distinct pieces of information. Some describe an **application resource**, some describe a **network connection target**, and some must be translated through a name resolution system.

- **URI (Uniform Resource Identifier)** identifies a resource using structured syntax. Java represents URIs with **java.net.URI**.
- **Hostname/domain name** is a name such as **api.example.com**, not necessarily a resolved IP address.
- **IP address** is an IPv4 or IPv6 network address, represented in Java by **InetAddress**, **Inet4Address**, or **Inet6Address**.
- **Port** is the service communication port number, for example 443 for HTTPS by common convention.
- **DNS (Domain Name System)** is a source for resolving domain names to addresses and providing many other record types. In Java, **InetAddress** uses the runtime/OS resolver, not necessarily DNS alone.

~~~mermaid
flowchart LR
    U["URI: https://api.example.com:443/orders"] --> P["Parse: scheme / host / port / path"]
    P --> N["Host: api.example.com"]
    N --> R["Name resolution system"]
    R --> I["One or more IPv4 / IPv6 addresses"]
    I --> S["Connect to IP and port"]
    S --> H["TLS and HTTP protocol"]
~~~

**Key distinction:** **URI.create(...)** or **new URI(...)** only processes syntax; it does not open a socket or send a DNS query on its own. Performing an HTTP request with **HttpClient** is what requires network communication and appropriate address resolution.

This lesson belongs to the **Networking and HTTP** chapter of the **Java 27 and Related Knowledge** module. Use only current APIs from **java.net**, **java.net.http**, and still-supported Java SE components; do not rely on older connection mechanisms that have been superseded for new designs.

## 2. How Does a URI Differ from a URL?

URI is the general concept for identifying a resource. A **URL (Uniform Resource Locator)** is an identifier containing resource location/access information, commonly seen in the form of HTTP/HTTPS URLs.

In Java:

| Type | Class / Meaning | Example |
|---|---|---|
| Absolute, hierarchical URI | Has a scheme and components such as authority and path | **https://example.com/docs/** |
| Relative URI | Has no scheme; requires a base URI when resolving | **../images/logo.svg** |
| Opaque URI | Has a scheme but is not parsed into host/path according to hierarchical structure | **mailto:team@example.com** |
| HTTP/HTTPS URL | A URI using a scheme for web resources | **https://example.com:443/api** |
| IP literal | An IP address written directly | **192.0.2.10**, **2001:db8::10** |

The **java.net.URI** class is an immutable value for parsing, constructing, and transforming URIs, suitable for **HttpRequest.Builder.uri(URI)**.

The **java.net.URL** class also exists, but **URL constructors have been deprecated**; in new code, create a **URI** first and convert to URL only if a specific API requires it. Moreover, comparison operations on URL have historical characteristics that are not ideal for comparing network identifiers; use URI to maintain clearer syntactic comparison behavior.

**Do not mistake a URI for an open connection.** A syntactically valid URI does not prove that the host exists, that the address can be resolved, that the port is open, or that the HTTP resource returns 200.

## 3. Components of a Hierarchical URI

Consider the URI:

~~~text
https://api.example.com:8443/v1/products/coffee?q=java%20http&lang=vi#details
│───│  │─────────────│ │──││─────────────────│ │────────────────────││─────│
scheme       host       port           path               query         fragment
~~~

General syntax may also include **user-info** in the authority, but **passwords, API keys, or tokens should not be placed in a URI**.

The structure of a hierarchical URI typically has the form:

~~~text
[scheme:][//authority][path][?query][#fragment]
~~~

A server-based **authority** may include **user-info@host:port**. URI also allows authorities that do not parse into host/port under server-based rules; therefore, sometimes **getAuthority() is non-null while getHost() is null**.

~~~java
import java.net.URI;

URI uri = URI.create(
    "https://api.example.com:8443/v1/products?q=java%20http#details"
);

System.out.println(uri.getScheme());    // https
System.out.println(uri.getHost());      // api.example.com
System.out.println(uri.getPort());      // 8443
System.out.println(uri.getPath());      // /v1/products
System.out.println(uri.getQuery());     // q=java http
System.out.println(uri.getFragment());  // details
~~~

**Absent components may return null**; **getPort()** returns **-1** when no explicit port is present. A port of -1 **does not mean a negative port will be used on the network**: the protocol layer (e.g., HTTPS) determines the appropriate default port.

## 4. Absolute, Relative, and Opaque URIs

A URI is called **absolute** if it has a scheme. A hierarchical URI can have a path, authority, and query; an **opaque** URI has a scheme-specific part that is not parsed into those components.

~~~java
import java.net.URI;

URI absolute = URI.create("https://example.com/a/b");
URI relative = URI.create("../images/logo.svg");
URI opaque = URI.create("mailto:team@example.com");

System.out.println(absolute.isAbsolute()); // true
System.out.println(relative.isAbsolute()); // false
System.out.println(opaque.isOpaque());     // true
System.out.println(opaque.getHost());      // null
~~~

A URI **without a host** is not necessarily invalid. **mailto:**, **urn:**, file URIs, and relative URIs can lack a host because their semantics differ from HTTP URLs.

However, if a function is preparing to send an **HTTP/HTTPS request**, it must **validate the scheme, URI form, host, and other conditions** according to the contract. You cannot accept any arbitrary URI and assume **uri.getHost()** always has a value.

## 5. Creating a URI from a String: URI.create and new URI

Two common creation approaches:

~~~java
import java.net.URI;
import java.net.URISyntaxException;

// Suitable for URI constants controlled by the programmer.
URI known = URI.create("https://example.com/docs");

// Suitable for explicitly catching syntax errors from potentially invalid sources.
static URI parseUserUri(String text) throws URISyntaxException {
    return new URI(text);
}
~~~

**URI.create(String)** wraps syntax errors into **IllegalArgumentException**, convenient when the input must be a valid constant in code. The **new URI(String)** constructor throws **URISyntaxException**, usually preferable when parsing external data and needing to report syntax errors explicitly.

**URI does not enforce application policy on its own.** For example, a URI with scheme **file:** or **mailto:** can parse successfully even when an API only permits **https:**. Policy validation must be performed separately.

Do not treat **URI.create** as a “URL sanitizer” or an anti-SSRF function. It only parses a URI representation according to the rules of the URI class.

## 6. Constructing a URI from Components to Avoid Delimiter Mistakes

Concatenating a URI with arbitrary string addition easily breaks **/**, **?**, **#** delimiters or injects special characters into the wrong component.

With separate components, the parameterized constructor quotes invalid characters:

~~~java
import java.net.URI;

URI uri = new URI(
    "https",
    null,
    "example.com",
    443,
    "/sản phẩm/áo trắng",
    "lang=vi",
    null
);

System.out.println(uri.getPath());    // /sản phẩm/áo trắng
System.out.println(uri.getRawPath()); // Non-ASCII characters are %-encoded
System.out.println(uri.toASCIIString());
~~~

Important notes:

- For a URI with a scheme, the path in a hierarchical constructor must be empty or begin with **/**.
- Component arguments are quoted according to their respective rules, but **the constructor does not interpret a query as name/value pairs**.
- If a **query value** contains **&** or **=**, do not simply concatenate it into the query and expect the system to recognize it as data rather than a delimiter.

Therefore, for URIs with multiple query parameters, use parameter encoding rules appropriate to the protocol or a proven builder from the HTTP library in use.

## 7. Raw Components and Decoded Components

Special characters in a URI are typically represented using **percent-encoding**. For example, a space in a path can become **%20**.

~~~java
URI uri = URI.create(
    "https://example.com/files/hello%20world.txt?q=caf%C3%A9"
);

System.out.println(uri.getRawPath());
// /files/hello%20world.txt

System.out.println(uri.getPath());
// /files/hello world.txt

System.out.println(uri.getRawQuery());
// q=caf%C3%A9

System.out.println(uri.getQuery());
// q=café
~~~

| API | Returns |
|---|---|
| **getRawPath()** | Path still in percent-encoded form |
| **getPath()** | Path with escape octets decoded |
| **getRawQuery()** | Query still in percent-encoded form |
| **getQuery()** | Query with escape octets decoded |
| **getRawFragment()** | Undecoded fragment |
| **getFragment()** | Decoded fragment |
| **toString()** | URI representation that may contain Unicode characters |
| **toASCIIString()** | ASCII representation with quoting/encoding as needed |

**Do not decode twice** accidentally. For example, a string containing **%252F** can turn into **%2F** after the first pass, and then into **/** if another layer decodes it again. Canonicalization bugs like this are especially dangerous when validating paths, checking access permissions, or signing requests.

Clearly choose **one representation (raw or decoded)** for each processing step and avoid passing values across layers with inconsistent decoding rules.

## 8. Percent-Encoding and UTF-8

When converting Unicode characters into an ASCII URI, characters are encoded into UTF-8 bytes and each required byte is represented as **%HH**.

For example:

~~~text
café
  ↓ UTF-8: "é" = C3 A9
caf%C3%A9
~~~

**Percent-encoding is not URL encoding of an arbitrary object under a single uniform rule.** Characters such as **/**, **?**, **&**, **=**, **#** have different meanings across path, query, and fragment. A quoting style valid for a query value is not necessarily appropriate when placing the same string into a path segment.

Java has the **URLEncoder** class, but it is intended for **application/x-www-form-urlencoded**, commonly used for form data and query values under that convention. In this encoding format, spaces become **+**, unlike representing spaces as **%20** in standard URIs.

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String value = "cà phê + Java";
String encoded = URLEncoder.encode(value, StandardCharsets.UTF_8);

URI query = URI.create(
    "https://example.com/search?q=" + encoded
);

System.out.println(encoded);
// c%C3%A0+ph%C3%AA+%2B+Java
~~~

**Do not use URLEncoder on an entire URI**. For instance, encoding all of **https://...** destroys the required delimiters. When a server receives form-encoded queries, use **URLDecoder** for the exact value scope and exact charset; do not apply it arbitrarily to every raw path.

## 9. resolve: Resolving Relative URIs Against a Base URI

**URI.resolve(...)** is useful when handling relative links:

~~~java
import java.net.URI;

URI base = URI.create("https://example.com/docs/");
URI next = base.resolve("intro.html");

System.out.println(next);
// https://example.com/docs/intro.html
~~~

If the base does not end with **/**, the trailing segment is typically treated as a document name component to be replaced:

~~~java
URI directory = URI.create("https://example.com/docs/");
URI document = URI.create("https://example.com/docs");

System.out.println(directory.resolve("chapter.html"));
// https://example.com/docs/chapter.html

System.out.println(document.resolve("chapter.html"));
// https://example.com/chapter.html
~~~

This detail frequently causes bugs when code constructs URLs to API endpoints manually.

Example of a path with **..**:

~~~java
URI base = URI.create("https://example.com/a/b/");
URI resolved = base.resolve("../c/page.html");

System.out.println(resolved);
// https://example.com/a/c/page.html
~~~

**resolve does not guarantee that the result stays within an allowed path or host.** A relative reference like **//other.example/path** can replace the authority, and an absolute URI can replace both scheme and host. If the reference comes from a user, validate **the final URI after resolve** against application policy.

## 10. normalize and relativize Are Not Security Filters

**URI.normalize()** handles certain path segments such as **.**, **..**, and empty segments according to hierarchical URI rules:

~~~java
URI uri = URI.create(
    "https://example.com/a/./b/../c"
);

System.out.println(uri.normalize());
// https://example.com/a/c
~~~

**URI.relativize** creates a relative reference if the two URIs are compatible and the target URI's path lies within the corresponding prefix:

~~~java
URI base = URI.create("https://example.com/docs/");
URI target = URI.create("https://example.com/docs/api/index.html");

System.out.println(base.relativize(target));
// api/index.html
~~~

However, **normalize is not a path-traversal prevention mechanism**. It does not replace canonicalization rules of the filesystem, reverse proxy, or router; encoded separators, double decoding, Unicode normalization, case sensitivity, and symlinks are separate issues.

When building file access policies, use **Path** and perform proper filesystem boundary checks rather than treating a normalized URI as proof of a safe path.

## 11. Fragment Is Not Part of the HTTP Request Address Sent to the Server

A **fragment** is the part after **#**, used to identify a client-side region or state according to URI semantics. It **is not sent as part of the HTTP request-target** when a browser or HTTP client retrieves a resource.

~~~java
URI first = URI.create(
    "https://example.com/guide.html#installation"
);
URI second = URI.create(
    "https://example.com/guide.html#examples"
);

System.out.println(first.getPath().equals(second.getPath())); // true
System.out.println(first.getFragment()); // installation
System.out.println(second.getFragment()); // examples
~~~

For HTTP applications, do not place security parameters, server controls, or mandatory transaction markers solely in the fragment expecting the server to receive them. When sending an HTTP request with Java's HttpClient, the request is processed by scheme/authority/path/query, without using the fragment as a protocol value exchanged with the server.

## 12. Host, Port, and Connection Endpoint

A **host** can be a domain name or an IP literal. A TCP endpoint is typically identified by an **IP address and port**, along with the corresponding protocol type and network environment.

~~~text
api.example.com:443
└────host────┘ └port┘

[2001:db8::10]:443
└──IPv6 literal──┘ └port┘
~~~

When representing **IPv6 in a URI authority**, square brackets **[ ]** distinguish the **:** characters of the IPv6 address from the **:** before the port:

~~~java
URI ipv6Uri = URI.create(
    "https://[2001:db8::10]:8443/status"
);

System.out.println(ipv6Uri.getPort()); // 8443
System.out.println(ipv6Uri.getScheme()); // https
~~~

**2001:db8::/32** and **192.0.2.0/24** are address blocks reserved for documentation/examples, not production server addresses to connect to.

Valid ports for **InetSocketAddress** range from **0 to 65535**; port **0** is commonly used when binding so the OS selects an ephemeral port. When designing a client for a specific service, determine the actual port from the scheme or configuration rather than treating port 0 as a valid external endpoint.

## 13. InetAddress: Representing an IP Address

**java.net.InetAddress** represents a 32-bit (IPv4) or 128-bit (IPv6) IP address. **Inet4Address** and **Inet6Address** are its two concrete forms.

~~~java
import java.net.InetAddress;
import java.net.Inet4Address;
import java.net.Inet6Address;

InetAddress ipv4 = InetAddress.ofLiteral("127.0.0.1");
InetAddress ipv6 = InetAddress.ofLiteral("::1");

System.out.println(ipv4 instanceof Inet4Address); // true
System.out.println(ipv6 instanceof Inet6Address); // true

System.out.println(ipv4.isLoopbackAddress()); // true
System.out.println(ipv6.isLoopbackAddress()); // true
~~~

**InetAddress.ofLiteral(String)** has been an official API since **Java 22** and is available in Java 27. It parses only an **IP literal**, **does not perform DNS lookup**, and **does not block waiting for reverse resolution**. Input that is not a valid IP literal causes the method to throw **IllegalArgumentException**.

~~~java
try {
    InetAddress.ofLiteral("not-an-ip");
} catch (IllegalArgumentException invalid) {
    System.out.println("Invalid IP literal");
}
~~~

If data is only allowed to be an IP literal, **ofLiteral** is clearer in intent and safer in resolution behavior than **getByName**, because getByName also has a branch that resolves hostnames through the resolver system.

## 14. IPv4 and IPv6: Differences in Address Form, Not Upper-Layer Application

**IPv4** has 32 bits, usually written as four decimal octets, e.g., **192.0.2.15**. **IPv6** has 128 bits, usually written as colon-separated hexadecimal groups, e.g., **2001:db8::15**.

| Item | IPv4 | IPv6 |
|---|---|---|
| Address length | 32 bits = 4 bytes | 128 bits = 16 bytes |
| Documentation example | **192.0.2.15** | **2001:db8::15** |
| Common loopback | **127.0.0.1** | **::1** |
| Bind wildcard | **0.0.0.0** | **::** |
| In URI authority with port | **192.0.2.15:8080** | **[2001:db8::15]:8080** |

You can read the address bytes:

~~~java
InetAddress address = InetAddress.ofLiteral("192.0.2.15");
byte[] bytes = address.getAddress();

System.out.println(bytes.length); // 4

for (byte value : bytes) {
    System.out.print((value & 0xFF) + " ");
}
// 192 0 2 15
~~~

Java bytes are signed, so use **value & 0xFF** when you want to represent address bytes as integers 0–255.

Do not parse IPv6 manually with **split(":")**: zero-compressed notation with **::**, scoped addresses, and complex mixed forms make naive string splitting error-prone. Use Java's standard APIs.

## 15. How Does DNS Resolve Domain Names?

DNS maps domain names to many types of data. For ordinary IP connections, two record types are essential:

- **A record**: holds an **IPv4** address.
- **AAAA record**: holds an **IPv6** address.

Records such as **CNAME**, **MX**, **TXT**, and **SRV** have different semantics; **InetAddress.getAllByName** specifically resolves **IP addresses**, and is not a general tool for querying arbitrary DNS record types.

A hostname may return **multiple IPv4 and/or IPv6 addresses**. Results can change over time depending on network, DNS resolver, load-balancing policy, user location, or caching.

~~~mermaid
flowchart TD
    A["Hostname: api.example.com"] --> B["Name resolution system"]
    B --> C["Sources: hosts / DNS / other naming services"]
    C --> D["A: IPv4 address"]
    C --> E["AAAA: IPv6 address"]
    D --> F["Client chooses an appropriate connection path"]
    E --> F
~~~

In Java, **getAllByName** itself does not guarantee that the data source is DNS alone. The built-in resolver may consult local host files and naming services configured by the OS; Java also has a resolver provider mechanism. Consequently, name → IP results can depend on the environment.

## 16. Resolving Names with InetAddress.getAllByName

Live network example:

~~~java
import java.net.InetAddress;
import java.net.UnknownHostException;

static void printResolvedAddresses(String hostname)
        throws UnknownHostException {

    for (InetAddress address : InetAddress.getAllByName(hostname)) {
        System.out.println(address.getHostAddress());
    }
}
~~~

Calling with a valid hostname:

~~~java
printResolvedAddresses("example.com");
~~~

**This example depends on network connectivity and resolver configuration.** The number of addresses, their order, IP version, and specific values may vary. Do not write tests expecting a hostname to always return a fixed IP, or always return both A and AAAA records in the same environment.

**getByName(host)** returns one suitable address; **getAllByName(host)** returns a list of candidates from the resolver. Do not assume the first address is the only one, or that it will always be chosen when an HTTP client connects.

When a hostname cannot be resolved, the method may throw **UnknownHostException**. This error does not always prove the domain permanently does not exist: DNS timeouts, restricted networks, misconfigured resolvers, or negative caching can all be causes.

**Do not pass null or an empty string to test hostname errors.** With **InetAddress.getByName/getAllByName**, null or empty values have special behavior related to loopback; code accepting user hostnames should reject empty strings explicitly before calling the API.

## 17. Forward Name Resolution and Reverse Lookup Are Not the Same

Two directions:

- **Forward lookup:** hostname → one or more IPs.
- **Reverse lookup:** IP → hostname returned by the resolution system, if any.

~~~java
InetAddress address = InetAddress.ofLiteral("127.0.0.1");

System.out.println(address.getHostAddress());
// 127.0.0.1

System.out.println(address.getCanonicalHostName());
// May return a hostname from the resolver or the IP address itself
~~~

An **InetAddress** created from an IP literal does not automatically have a verified hostname. **getCanonicalHostName()** may perform a reverse lookup via the resolver, may block while waiting, and may return the IP string if no name is determined.

**Do not use reverse DNS as proof of a service's identity.** PTR records can be missing, inconsistent with forward records, or fail to reflect application control. With HTTPS, server authentication must rely on TLS certificates and valid protocol hostnames, not reverse DNS results.

**getHostName()** may return a name already attached to the object or trigger a lookup if none exists; when you only need the IP representation for logging, use **getHostAddress()** to avoid unnecessary reverse lookups.

## 18. InetAddress Caching and DNS TTL

To reduce repeated queries, **InetAddress caches both successful and failed lookup results**. Caching policy affects how quickly DNS changes are reflected and the load on the resolution system.

Current **Java security properties**:

| Property | Meaning |
|---|---|
| **networkaddress.cache.ttl** | Duration to cache successful resolution results |
| **networkaddress.cache.negative.ttl** | Duration to cache failed resolution results |
| **networkaddress.cache.stale.ttl** | Duration stale data may be retained when refresh fails, per policy |

Common values:

- **0** generally means no caching for that category.
- **-1** means cache indefinitely for positive/negative TTL where supported per documentation.
- Positive values generally represent seconds.

**Default values can depend on version and implementation**, so do not write code assuming a fixed positive TTL across every Java runtime. According to Java SE 27 documentation, the common default negative TTL is 10 seconds; positive TTL can be implementation-dependent.

These are Java **security properties**, **not** system properties guaranteed to be reliably controlled via **-Dnetworkaddress.cache.ttl=...** in every configuration. If tuning is required, use the runtime's security properties configuration mechanism and test on the target JDK.

**Do not change global TTL just to fix an individual request.** The cache is a process/runtime-wide policy that affects every client inside the same JVM.

## 19. DNS Is Not an HTTP Health Check

Resolving an IP only proves the name had an address result at lookup time; it **does not prove**:

- The host can accept TCP connections on the required port.
- The TLS handshake will succeed or the certificate is valid.
- A reverse proxy routes to the right application.
- The HTTP endpoint is ready or returns a 2xx status.
- The client has a valid route, network permissions, proxy, and firewall path.

~~~text
Hostname resolve OK
        ≠
TCP connect OK
        ≠
TLS validate OK
        ≠
HTTP request successful
~~~

**InetAddress.isReachable(timeout)** is also not an HTTP health check. How reachability is determined can depend on OS, privileges, and network mechanisms (such as ICMP or fallbacks); a working HTTPS service can still fail to respond under this method.

When you need to check API availability, send an HTTP request to an authorized health endpoint with explicit timeouts rather than substituting DNS or ICMP results.

## 20. InetSocketAddress: Combining Hostname/IP with Port

**InetSocketAddress** represents a socket address consisting of a hostname or IP and a port. It is used in TCP/UDP socket APIs and certain proxy configurations.

~~~java
import java.net.InetAddress;
import java.net.InetSocketAddress;

InetSocketAddress resolved =
    new InetSocketAddress("example.com", 443);

System.out.println(resolved.getPort()); // 443
System.out.println(resolved.isUnresolved());
// Depends on whether hostname resolution succeeds in the runtime environment

InetSocketAddress literal =
    new InetSocketAddress(
        InetAddress.ofLiteral("127.0.0.1"), 8080
    );

System.out.println(literal.isUnresolved()); // false
~~~

The constructor taking a **String hostname** attempts to resolve the hostname; if resolution fails, the address may exist in an **unresolved** state.

If you want to create an endpoint **without performing a DNS lookup**:

~~~java
InetSocketAddress unresolved =
    InetSocketAddress.createUnresolved("example.com", 443);

System.out.println(unresolved.isUnresolved()); // true
System.out.println(unresolved.getAddress());   // null
System.out.println(unresolved.getHostString()); // example.com
~~~

**getHostString()** is appropriate for retrieving the hostname string without triggering unintended reverse lookups in appropriate cases, unlike some paths of **getHostName()**.

Do not assume an unresolved socket address can connect automatically in every API. Handling depends on the socket/client/proxy type and where the name is ultimately resolved.

## 21. Internationalized Domain Names with IDN and Punycode

Domain names can contain non-ASCII characters, such as **bücher.example**. Under IDN rules, DNS typically uses an ASCII Compatible Encoding (**ACE**, commonly called Punycode for the encoded label portion).

Java provides **java.net.IDN**:

~~~java
import java.net.IDN;

String unicodeHost = "bücher.example";

String asciiHost = IDN.toASCII(
    unicodeHost,
    IDN.USE_STD3_ASCII_RULES
);

System.out.println(asciiHost);
// xn--bcher-kva.example

System.out.println(IDN.toUnicode(asciiHost));
// bücher.example
~~~

**IDN.toASCII** converts a Unicode domain name into ASCII according to the mechanism described in the Java API, based on the IDNA model in the class documentation. **toUnicode** is used for display/presentation where appropriate.

However:

- **Do not pass an entire URI to IDN.toASCII**; it accepts a **domain name**, not a scheme, path, or query.
- **Do not apply IDN.toASCII to IPv6 literals** or IP literals in general.
- **Java IDN is not a domain ownership verifier**.
- IDNA standard versions and Unicode policies across ecosystems can differ; when interacting with specific infrastructure, check the domain name contract supported by that system.
- Visually similar domains (*homographs*) can be constructed from characters across different scripts. Converting to ACE **does not replace spoofing controls**.

## 22. Building a URI for an Internationalized Hostname

To avoid unintended host parsing behavior, you can normalize the **Unicode hostname to ASCII** first and then build the URI:

~~~java
import java.net.IDN;
import java.net.URI;

String asciiHost = IDN.toASCII(
    "bücher.example",
    IDN.USE_STD3_ASCII_RULES
);

URI endpoint = new URI(
    "https",
    null,
    asciiHost,
    443,
    "/sản phẩm",
    "lang=vi",
    null
);

System.out.println(endpoint.getHost());
// xn--bcher-kva.example

System.out.println(endpoint.getPath());
// /sản phẩm

System.out.println(endpoint.toASCIIString());
// ASCII URI with ACE hostname and percent-encoded path
~~~

**IDN conversion does not mean checking that the domain exists.** In the example, **.example** is a documentation-reserved domain. Do not run a lookup assuming DNS will automatically have matching records.

If the input might contain an IPv4 or IPv6 literal instead of a domain, determine the input type up front. A single code path calling **IDN.toASCII** on every kind of host can corrupt IP addresses, especially IPv6 addresses containing colons.

## 23. Using URIs with HttpClient in Modern Java

After parsing and validating a URI against policy, an application can build a request with **java.net.http.HttpClient**:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

URI endpoint = URI.create("https://example.com/");

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder(endpoint)
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

// The section below performs network I/O; run only when accessing the endpoint is permitted.
// HttpResponse<String> response = client.send(
//     request, HttpResponse.BodyHandlers.ofString()
// );
// System.out.println(response.statusCode());
~~~

Points to remember:

- **URI** specifies the request's scheme/host/port/path/query.
- **HttpClient** handles connections, proxies, TLS, the HTTP protocol, and may use the runtime's DNS/resolver.
- **connectTimeout** governs the time spent establishing a connection within the API contract.
- **HttpRequest.timeout** applies a limit to the request via the client's mechanism; it does not mean a remote API always halts server work the moment the client times out.
- **Redirects** can lead to a different hostname; enabling follow redirects must be paired with an appropriate trust policy.

Do not use **new URL(...).openConnection()** as the default choice for new HTTP code when standard HttpClient provides a better API for requests/responses, timeouts, and asynchronous handling.

## 24. Null URI.getHost() and parseServerAuthority

Some URIs parse at the general syntax level but have an **authority that cannot be separated into host and port** in server-based format. Thus:

~~~java
URI uri = URI.create("https://example.com:badport/path");

System.out.println(uri.getAuthority());
// example.com:badport

System.out.println(uri.getHost());
// null (cannot be parsed as a server-based authority)
~~~

When an API requires a valid HTTP address, you can call:

~~~java
import java.net.URI;
import java.net.URISyntaxException;

static URI requireServerAuthority(URI candidate)
        throws URISyntaxException {

    URI checked = candidate.parseServerAuthority();

    if (checked.getHost() == null || checked.getHost().isBlank()) {
        throw new IllegalArgumentException("Host is required");
    }

    return checked;
}
~~~

**parseServerAuthority()** enforces that the authority satisfies server-based syntax; it still does not check whether the scheme is allowed, whether the host is on an allowlist, where DNS points, or whether the HTTP endpoint is trustworthy.

For user-supplied URIs, catch **URISyntaxException** and return an appropriate input error. For constant URIs owned by code, **URI.create** may suffice for initialization, though separate policy checks are still needed if used to access other systems.

## 25. Security: Avoiding SSRF with User-Controlled Addresses

**Server-Side Request Forgery (SSRF)** occurs when a server system with network access is manipulated into sending requests to an unauthorized target, such as internal network resources or deployment environment metadata services.

**Never send HTTP requests to arbitrary user-supplied URIs without an explicit egress policy.**

Defensive layers to combine:

1. **Restrict schemes**: for an API that only fetches HTTPS content, allow only **https**; reject **file**, **jar**, **mailto**, **ftp**, or arbitrary schemes.
2. **Validate host**: the host must be present, parseable, and in the list of permitted targets. If possible, use an **exact allowlist** instead of regex or suffix matching lacking boundary delimiters.
3. **Validate port**: permit only ports required by the service.
4. **Control DNS and actual target IP**: inspect all resolved addresses, including IPv4, IPv6, loopback, link-local, private/unique-local, and other special ranges per network policy.
5. **Guard against DNS rebinding and TOCTOU**: if you query DNS to check and then let the HTTP client resolve again at connect time, the IP may change between the two steps. Design a control mechanism at **connection time** or a policy-enforcing egress proxy/gateway, rather than a single pre-check.
6. **Inspect redirects**: an initially allowed URI can return a redirect to a forbidden target. Disable automatic following or revalidate every hop.
7. **Limit resources**: timeouts, response size, redirect count, request rate, and downloaded data volume.
8. **Manage trust**: never disable TLS hostname/certificate verification when accessing HTTPS targets.

**Note:** **InetAddress.isSiteLocalAddress()** or **isLoopbackAddress()** can assist certain checks, but **they are not a complete SSRF filter**. Special addresses come in many categories, and systems may involve NAT, proxies, IPv4-mapped IPv6, and multiple address interpretations. Never check only a host string or a single flag and conclude every network destination is safe.

## 26. DNS Rebinding and the Limits of Pre-Checks

An insufficiently secure design:

~~~text
Step 1: resolve hostname → receives allowed IP
Step 2: check IP → PASS
Step 3: HttpClient resolves hostname again on its own
Step 4: connects to an IP that may have changed
~~~

The gap between the check step and the connection step is a form of **time-of-check/time-of-use (TOCTOU)**. DNS TTL, caches, multiple addresses, and load balancing can cause the result to change.

**Do not treat the following snippet as a complete SSRF solution:**

~~~java
// Illustrative only of pre-check limitations.
InetAddress[] candidates = InetAddress.getAllByName(hostname);

for (InetAddress address : candidates) {
    if (address.isLoopbackAddress()) {
        throw new IllegalArgumentException("Forbidden destination");
    }
}

// Connecting separately afterward may resolve again,
// and not all special address types are checked here.
~~~

For systems accepting external URIs, a more reliable approach is typically allowing only **pre-configured targets**, or enforcing egress policy through a layer capable of controlling the IP **selected for connection** and all redirects. Do not build a simple “URL validator” and treat it as the sole security boundary.

## 27. TLS Hostname and Certificates Cannot Be Replaced by DNS

When establishing HTTPS:

- DNS finds candidate IPs for the hostname.
- TCP connects to the network endpoint.
- TLS validates the certificate against the hostname, trust configuration, and protocol rules.
- HTTP sends the request to the resource.

A **valid DNS response does not prove the server is authorized to represent the hostname**. Likewise, a nice-looking reverse DNS name is not proof of a valid TLS certificate.

Therefore:

- Do not disable hostname verification or trust validation just to “make it work” on a misconfigured network.
- Do not embed secrets in URI user-info.
- Do not log full URIs containing query tokens when requests carry sensitive data.
- Do not treat a fixed IP as an automatic substitute for verifying an HTTPS server's identity.

Use **HttpClient** with standard TLS verification and trust configuration matching real infrastructure. When going through a proxy or load balancer, understand clearly where resolution and endpoint control take place.

## 28. Debugging Network Errors Layer by Layer

| Symptom | Suspected Layer | Investigation Direction |
|---|---|---|
| **URISyntaxException** | URI syntax | Scheme, host/authority part, percent-encoding, and delimiters |
| **uri.getHost() == null** | URI parsing / authority | Is the URI opaque/relative? Is the server-based authority valid? |
| **UnknownHostException** | Resolver | Domain name, network config, A/AAAA records, negative cache, internal DNS |
| DNS returns addresses but connect fails | Routing/TCP | Port, firewall, route, proxy, listener |
| **ConnectException** | TCP connection | No listener, connection refused, or network policy |
| **HttpConnectTimeoutException** | HTTP client connection | Connect timeout budget, target address, network |
| **HttpTimeoutException** | HTTP client request | Overall request duration, server latency, resources |
| TLS handshake error | TLS/PKI | Trust store, certificate, hostname, protocol, environment |
| HTTP 401/403 | Application/security | Authentication, authorization; DNS is not the direct cause |
| HTTP 404 | HTTP routing/application | Path, resource, router, context path |
| HTTP 5xx | Server/dependency | Server logs/tracing, downstream failures |
| Fails only on IPv6 | IP/route/DNS | IPv6 infrastructure, AAAA address, firewall, and connection selection |
| Fails only in module/CI runs | Runtime environment | Proxy, DNS resolver, hosts, firewall, container network, JDK configuration |

Do not use a DNS error to conclude an HTTP resource does not exist, and do not use an HTTP 404 to conclude a hostname failed to resolve. Separating layers speeds up investigation and avoids changing configuration in the wrong place.

## 29. Complete Offline Example: Parsing URIs, IDN, and IP Literals

Save the code to **UriAndNetworkDemo.java**. The example intentionally **performs no DNS lookups or HTTP requests**, since the goal is to learn syntax and value types prior to network connections.

~~~java
import java.net.IDN;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.URISyntaxException;

public class UriAndNetworkDemo {
    static void showUri(URI uri) {
        System.out.println("scheme=" + uri.getScheme());
        System.out.println("host=" + uri.getHost());
        System.out.println("port=" + uri.getPort());
        System.out.println("rawPath=" + uri.getRawPath());
        System.out.println("path=" + uri.getPath());
        System.out.println("rawQuery=" + uri.getRawQuery());
        System.out.println("fragment=" + uri.getFragment());
    }

    public static void main(String[] args)
            throws URISyntaxException {

        // 1. Parse a URI without connecting to the network.
        URI resource = URI.create(
            "https://example.com:8443/a%20b?q=java%20http#section"
        );
        showUri(resource);

        // 2. Resolve a relative reference.
        URI base = URI.create("https://example.com/docs/");
        URI article = base.resolve("networking.html");

        System.out.println("resolved=" + article);

        // 3. Convert an internationalized hostname to ASCII.
        String asciiHost = IDN.toASCII(
            "bücher.example",
            IDN.USE_STD3_ASCII_RULES
        );

        URI internationalized = new URI(
            "https", null, asciiHost, 443,
            "/sản phẩm", "lang=vi", null
        );

        System.out.println("idnHost=" + internationalized.getHost());
        System.out.println("idnUri=" + internationalized.toASCIIString());

        // 4. Parse IP literal addresses - no DNS.
        InetAddress loopback4 = InetAddress.ofLiteral("127.0.0.1");
        InetAddress loopback6 = InetAddress.ofLiteral("::1");

        System.out.println("ipv4Loopback="
            + loopback4.isLoopbackAddress());
        System.out.println("ipv6Loopback="
            + loopback6.isLoopbackAddress());

        // 5. Create a hostname + port endpoint without resolving yet.
        InetSocketAddress unresolved =
            InetSocketAddress.createUnresolved("example.com", 443);

        System.out.println("unresolved=" + unresolved.isUnresolved());
        System.out.println("socketHost=" + unresolved.getHostString());
        System.out.println("socketPort=" + unresolved.getPort());
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac -encoding UTF-8 UriAndNetworkDemo.java
java UriAndNetworkDemo
~~~

Expected output lines:

~~~text
scheme=https
host=example.com
port=8443
rawPath=/a%20b
path=/a b
rawQuery=q=java%20http
fragment=section
resolved=https://example.com/docs/networking.html
idnHost=xn--bcher-kva.example
idnUri=https://xn--bcher-kva.example:443/s%E1%BA%A3n%20ph%E1%BA%A9m?lang=vi
ipv4Loopback=true
ipv6Loopback=true
unresolved=true
socketHost=example.com
socketPort=443
~~~

**Explanation:** The URI is only parsed and transformed; the IDN hostname is encoded; the two loopback IPs are parsed directly via ofLiteral; and the endpoint is created in an unresolved state. No DNS network requests occur, so the output does not depend on the Internet or the local machine's DNS.

The **InetAddress.getAllByName** and **HttpClient.send** examples in earlier sections are the operations that may require real network access and should be tested in separate integration tests.

## 30. Testing and Input Contracts

When building a URI-handling library, separate tests into three levels:

**Pure offline tests:**

- Parse absolute/relative and opaque/hierarchical URIs.
- Extract scheme, host, port, path, query, fragment.
- Compare raw vs. decoded forms of percent-encoded paths.
- Test base URIs with and without a trailing **/** in the path.
- Test IPv6 literals in authority with **[ ]** brackets.
- Test **InetAddress.ofLiteral** with valid IPv4/IPv6 and invalid strings.
- Test **IDN.toASCII** conversions and verify full URIs are not passed in.
- Test valid scheme and host allowlists under application policy.

**Controlled network integration tests:**

- Resolver returning multiple addresses, no addresses, or temporary failures.
- Application behind a proxy, DNS changes, IPv4/IPv6.
- Connection refused, HTTP timeout, invalid TLS certificate.
- Redirects to another host and rejection policies.
- Cache, latency, and response size limits.

**Security tests:**

- URIs outside allowed schemes/hosts/ports.
- Confusing domain names via suffixes, Unicode confusables, or casing.
- DNS returning internal addresses or changing addresses between check and connect.
- Multi-encoded paths or paths normalized differently across layers.
- URIs containing credentials or tokens in query/fragment and logging policy.

Not every test needs Internet access. Most parsing logic, IDN conversions, local IP literals, and URI handling policies can be tested completely offline.

## 31. Common Pitfalls

| Mistake or Misconception | Cause | Solution |
|---|---|---|
| Treating a URI as a network connection | A URI is only an identifier structure | Use HttpClient/Socket separately when communicating |
| Concatenating a whole URI then calling URLEncoder.encode | Form encoding breaks **:**, **/**, **?** | Encode each component/value properly |
| Ignoring **getRawPath** and decoding a second time | Double decoding alters structure | Track raw vs. decoded state explicitly |
| **URI.getHost()** is null even with authority | Relative/opaque URI or non-server-based authority | Check scheme/authority and parseServerAuthority |
| resolve produces a URL on a different host | Relative reference carries its own authority/scheme | Revalidate final result after resolve |
| Assuming a path with **..** is safe once normalized | URI normalize does not replace filesystem/security policy | Validate path at the target system |
| IPv6 with port without brackets | **:** is ambiguous inside authority | Use **[IPv6]:port** |
| getByName with empty hostname | Special behavior involving loopback | Check nonblank manually beforehand |
| Using getByName just to validate an IP literal | May trigger DNS lookup | Use **InetAddress.ofLiteral** |
| getAllByName returns only one address on one machine | Resolvers and networks differ | Do not hardcode count or ordering |
| Treating UnknownHostException as HTTP 404 | Name resolution error differs from missing resource | Classify network vs. application layers accurately |
| getCanonicalHostName slows down code | May perform reverse lookup | Use getHostAddress when only IP is needed |
| Assuming isReachable false means server is dead | Reachability is not an HTTP health check | Check endpoint via its protocol |
| Passing whole URI to IDN.toASCII | IDN processes domain names, not scheme/path | Convert only the hostname |
| Using a pre-checked IP as proof of SSRF safety | DNS can change before connect | Enforce egress at connection time |
| Enabling redirects without validating next destination | Redirect can lead to a forbidden host | Disable or revalidate every hop |
| Substituting DNS checks for TLS | DNS does not authenticate application identity | Keep TLS hostname/certificate verification |

## 32. Practice Exercises

**Exercise 1 — Parsing URIs.** Given the URI **https://example.com:8443/a%20b?q=java%20net#top**. Print scheme, host, port, raw path, decoded path, raw query, and fragment. Explain why an already decoded path must not be passed through URLDecoder again.

**Exercise 2 — Resolve.** Given base URI **https://example.com/api/v1/** and references **items**, **../health**, **/status**. Compute the resulting URIs using resolve. Then change the base to **https://example.com/api/v1** and explain why the result for **items** differs.

**Exercise 3 — IDN.** Convert hostname **bücher.example** to ACE using **IDN.toASCII**. Build an HTTPS URI containing that hostname and a Vietnamese path, then print **toASCIIString**.

**Exercise 4 — IP literals.** Use **InetAddress.ofLiteral** on **127.0.0.1**, **::1**, **192.0.2.1**, and a non-address string. Observe IPv4/IPv6 types, loopback status, and the exception for invalid input.

**Exercise 5 — DNS and environment.** In an authorized network environment, call **getAllByName("example.com")** and record the returned addresses. Compare across another machine/network, without writing tests that assert a fixed address or record count.

**Exercise 6 — InetSocketAddress.** Compare **new InetSocketAddress("example.com", 443)** and **createUnresolved("example.com", 443)** regarding resolution timing, **isUnresolved**, and **getHostString**.

**Exercise 7 — HTTP health.** Write an HttpClient request with **connectTimeout**, **request timeout**, and no automatic redirect following. Explain why DNS success alone is insufficient to prove the endpoint returns 200.

**Exercise 8 — Threat model.** Design an image-fetching service for administrator-declared hostnames. Define policies for scheme/host/port, size limits, redirects, post-DNS IPs, and DNS rebinding protections. Explain why **isSiteLocalAddress()** alone is not enough.

## 33. Checklist Before Handling URIs and Network Addresses in Java 27

- [ ] Use **URI** as an identifier value; do not assume URI parsing performs DNS.
- [ ] Distinguish absolute/relative and opaque/hierarchical URIs.
- [ ] Parse scheme, authority, host, port, path, query, and fragment accurately.
- [ ] For HTTP URLs, require an allowed scheme and valid host.
- [ ] Do not treat **getPort() == -1** as a negative port; use protocol rules for defaults.
- [ ] Use component constructors or a proper URI builder; avoid arbitrary string concatenation.
- [ ] Do not use **URLEncoder** on an entire URI or path.
- [ ] Distinguish raw vs. decoded components and avoid double decoding.
- [ ] After **resolve** or a redirect, revalidate the final URI against policy.
- [ ] Do not treat **normalize** as a complete path-traversal filter.
- [ ] Write IPv6 literals in authority with square brackets.
- [ ] Use **InetAddress.ofLiteral** to parse IP literals without DNS lookup.
- [ ] Use **getAllByName** only when hostname resolution is needed; handle multiple IPs.
- [ ] Do not depend on fixed ordering, count, or addresses in DNS responses.
- [ ] Distinguish name resolution, TCP connection, TLS validation, and HTTP status.
- [ ] Do not use reverse DNS or isReachable as proof of identity or HTTP health.
- [ ] Understand positive/negative/stale cache TTLs and runtime configuration scope.
- [ ] Use **IDN.toASCII** only on Unicode hostnames, and account for homograph risks.
- [ ] For user-supplied URIs, enforce SSRF/egress policy, DNS rebinding protection, redirect checks, and resource limits.
- [ ] Keep TLS certificate/hostname verification enabled; never embed credentials in URIs.
- [ ] Separate offline tests for URIs/IP literals from integration tests that use real networking.
- [ ] Use current **HttpClient** for HTTP instead of relying on deprecated URL constructors.
- [ ] Report errors at the right layer: URI syntax, resolver, TCP/TLS, or application HTTP.

**Conclusion:** In Java 27, URI describes the **resource identifier structure**; InetAddress and related resolvers translate hostnames into **IP addresses**; InetSocketAddress pairs an endpoint with a **port**; and HttpClient performs **HTTP communication** over the network. Keeping these layers distinct makes programs easier to test, easier to diagnose, and less reliant on false assumptions about DNS, IPv4/IPv6, or URI syntax. For externally controlled URIs, security policy must also be enforced down to the actual connection time rather than checking only the input string.

## References

- [Java SE 27 — URI](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/URI.html): URI components, parsing, resolve, normalize, raw/decoded, and ASCII representation.
- [Java SE 27 — InetAddress](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): hostname resolution, IP literals, IPv4/IPv6, lookup cache, and reverse lookup.
- [Java SE 27 — Inet4Address](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/Inet4Address.html), [Inet6Address](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/Inet6Address.html): IPv4/IPv6 addresses.
- [Java SE 27 — InetSocketAddress](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetSocketAddress.html): hostname/IP with port, resolved and unresolved.
- [Java SE 27 — IDN](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/IDN.html): Unicode/ASCII domain conversion and safety notes.
- [Java SE 27 — URLEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/URLEncoder.html): UTF-8 form URL encoding.
- [Java SE 27 — HttpClient](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.html): HTTP communication, URI, and timeout.
- [Java SE 27 — URL](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/URL.html): URI/URL relationship and notes on URL constructors.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): protocol-level URI structure and percent-encoding.
- [RFC 5737 — IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737): IPv4 addresses used in examples.
- [RFC 3849 — IPv6 Address Prefix Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc3849): IPv6 prefix reserved for documentation.

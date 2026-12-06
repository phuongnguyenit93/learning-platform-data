# Domain Names, IP Addresses, and the Role of DNS

When an HTTP client calls **https://api.example.com/v1/books/42**, the URL contains the name **api.example.com** rather than the server's IP address. So how does the client know where to connect? **DNS (Domain Name System)** usually finds network addressing information from names used by humans and applications. However, DNS is only one part of the journey: the client still has to choose a port, establish a connection, perform TLS if using HTTPS, and send the HTTP request to the right service.

This lesson belongs to the **Addresses and URLs** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, focusing on how domain names, IPs, and DNS work together to make the HTTP request-response journey happen. Understanding these layers helps distinguish name-resolution errors from connection, TLS, HTTP routing, caching, redirect, and content negotiation errors.

After this lesson, you will be able to:

- Distinguish **domain name**, **hostname**, **IPv4/IPv6 address**, **port**, and **URL**.
- Explain the roles of common DNS records such as **A**, **AAAA**, **CNAME**, **NS**, and **TXT**.
- Describe the DNS resolution process, caching, and the meaning of **TTL**.
- Accurately analyze how DNS relates to **HTTP Host**, **HTTPS/TLS**, origin, and virtual hosting.
- Recognize DNS errors, connection errors, and HTTP response errors.
- Use lookup commands and Java to verify hypotheses when debugging APIs.

## 1. Starting from a URL: domain name, IP, and port are three different concepts

Consider the URL:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi#overview
  |           |           |        |             |       |
scheme      host         port     path          query   fragment
~~~

In this URL:

| Component | Value | Role |
|---|---|---|
| Scheme | **https** | Selects HTTP mechanism over a secure connection |
| Host | **api.example.com** | Identifies the server/service to contact |
| Port | **8443** | Specifies the access port |
| Path | **/v1/books/42** | Request target in the server's address space |
| Query | **lang=vi** | Additional information for the HTTP target |
| Fragment | **overview** | Handled by the client; not sent in HTTP request target |

**Host in a URL is not synonymous with IP.** A host can be a domain name needing resolution to an IP, or an IP address written directly. **Port is not part of the domain name**: **api.example.com:8443** is an authority consisting of host and port, not a single DNS name.

Examples where the URL uses an IP address directly:

~~~text
http://192.0.2.20:8080/health
https://[2001:db8::20]:8443/health
~~~

These are addresses reserved for documentation, not real endpoints. An IPv6 address in a URL must be enclosed in **[ ]** to distinguish colons inside IPv6 from the colon separating the port.

**Key takeaway:** DNS can help find IPs for a named host, yet DNS does not decide whether the URL uses HTTP or HTTPS, whether the method is GET or POST, or what status code the HTTP response has.

## 2. Domain name and hostname

A domain name is a name in the hierarchical namespace managed by DNS. A typical name:

~~~text
api.example.com
|     |    |
api example com
~~~

Hierarchical labels are separated by dots:

- **com** is the top-level domain (TLD) in the example.
- **example.com** is a domain under the **com** branch; **example.com** is reserved for illustrative documentation.
- **api.example.com** is a name beneath **example.com**, commonly called a subdomain.

Depth can be greater, such as **internal.api.example.com**. Domain labels are separated by dots, while the actual role of each name is determined by DNS administration and deployment systems.

### Are domain name and hostname completely identical?

In HTTP discussions, **hostname** is usually the name a client uses to contact an endpoint, such as **api.example.com**. **Domain name** is a broader DNS concept; not every DNS name directly represents a host running HTTP. A name might only be used for DNS delegation, storing a TXT record, or providing service metadata.

In practice:

~~~text
www.example.com       -> may be a hostname for a website
api.example.com       -> may be a hostname for an API
example.com           -> may also be used directly as a URL's host
_acme-challenge...    -> may be a name serving a TXT record
~~~

DNS names are fundamentally case-insensitive when matching names. For example, **API.EXAMPLE.COM** and **api.example.com** resolve as the same DNS name, though applications typically normalize to lowercase for manageability.

### FQDN and the trailing dot

A **Fully Qualified Domain Name (FQDN)** is a domain name fully specified all the way to the root of the DNS space. In DNS notation, it can be written:

~~~text
api.example.com.
~~~

The trailing dot denotes the root of the DNS namespace. When typing a URL in a browser, users normally write **api.example.com** without a trailing dot. Do not arbitrarily add or strip a trailing dot in URLs when checking cookies, certificates, or security policies without understanding how the software handles it.

### Internationalized domain names

Display names shown to users can contain Unicode characters. When handling internationalized domain names (IDNs), applications and DNS systems apply rules such as **IDNA** to produce a suitable ASCII form. This differs from percent-encoding data in path or query. Slicing URL strings ad-hoc to extract a host fails easily on Unicode names, IPv6 addresses, or URLs with userinfo.

## 3. IP address: where data is delivered on the network

**IP (Internet Protocol)** defines how packets are addressed and routed across a network. DNS usually returns IP addresses that a client can use to initiate communication with an endpoint.

Two common address families:

| IP family | Format | Documentation example | DNS record mapping to IP |
|---|---|---|---|
| **IPv4** | 32-bit; typically displayed as four decimal numbers | **192.0.2.20** | **A** |
| **IPv6** | 128-bit; typically written in hexadecimal groups | **2001:db8::20** | **AAAA** |

The ranges **192.0.2.0/24** and **2001:db8::/32** are reserved for documentation and are not used to refer to any real public service.

An IP address answers “which network address can packets be sent to?”, while **port** answers “which service endpoint on that host should be used?”. TCP connections are typically distinguished by source/destination addresses and source/destination ports; HTTP/3 uses QUIC over UDP with its own connection mechanism.

### One name does not have to have only one IP

For example, DNS can easily provide:

~~~text
api.example.com.    A       192.0.2.20
api.example.com.    A       192.0.2.21
api.example.com.    AAAA    2001:db8::20
~~~

From a single name, a client may receive multiple usable addresses and choose which to try connecting to based on resolver, network library, and OS policies. **There is no rule that the first A record is always the server every client will use**. Some clients try IPv6 and IPv4 using strategies to reduce connection latency, such as variants of Happy Eyeballs.

### Multiple names can also point to the same IP

~~~text
api.example.com.      A    192.0.2.20
docs.example.com.     A    192.0.2.20
~~~

Two hostnames can share an IP and still be two distinct services or two distinct **origins**. A reverse proxy or web server can rely on **Host** (HTTP/1.1) or **:authority** (HTTP/2/3) to select the right application. With HTTPS, the hostname can also be used in TLS SNI and during certificate verification.

**Consequence:** Knowing the IP alone may not be enough to send an HTTP request to the right website or verify the right TLS identity.

## 4. What does DNS actually do?

**DNS (Domain Name System)** is a distributed, hierarchical database system allowing queries for **resource records** attached to DNS names.

Saying “DNS turns domain names into IPs” is a helpful memory aid, yet incomplete: DNS can also return information about mail servers, aliases, zone delegation, service connection parameters, and many other record types.

### Common record types

| Record | Primary function | Relation to HTTP |
|---|---|---|
| **A** | DNS name → IPv4 address | Client can find IPv4 to connect |
| **AAAA** | DNS name → IPv6 address | Client can find IPv6 to connect |
| **CNAME** | One name is an alias of another DNS name | Resolver may have to continue resolving the target name's address |
| **NS** | Points to authoritative nameservers for a zone or delegated branch | Supports finding the authoritative source of answers |
| **SOA** | Administrative info and parameters of a zone | Relates to DNS operations and some negative caching mechanisms |
| **TXT** | Stores text information per application conventions | Often used for domain verification, policies, and metadata |
| **MX** | Identifies mail servers for a domain | Serves email; not used in place of A/AAAA for HTTP |

Simulated configuration example:

~~~dns
api.example.com.          300 IN A     192.0.2.20
api.example.com.          300 IN AAAA  2001:db8::20
www.example.com.          600 IN CNAME edge.example.net.
~~~

The numbers **300** and **600** illustrate TTL in seconds in DNS data. **IN** is the Internet record class. The example illustrates syntax only; it does not assert these records exist in reality.

**CNAME is not an IP address.** If **www.example.com** points via CNAME to **edge.example.net**, the resolver must determine the appropriate address of the target name to connect (via cached results or further lookups). CNAME also does not mean the browser will change the URL in the address bar to the target name; a DNS alias is not an HTTP redirect.

Some modern deployments use **HTTPS/SVCB** records to describe additional service parameters such as alternative endpoints or protocol support. This is a supplementary DNS mechanism and does not replace URL, TLS, or HTTP redirect rules.

## 5. From hostname to IP: the DNS resolution process

Suppose a client needs to access:

~~~text
https://api.example.com/v1/books
~~~

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant A as HTTP Application
    participant R as Local Resolver
    participant D as Recursive DNS Resolver
    participant N as Authoritative DNS System
    A->>R: Need address for api.example.com
    R->>D: Query A/AAAA if no suitable cached result
    D->>N: Query through hierarchy as needed
    N-->>D: DNS records or appropriate referrals
    D-->>R: Result and TTL
    R-->>A: Usable IP addresses
    A->>A: Pick address and connect to URL port
~~~

This is a conceptual diagram. In practice, browsers, operating systems, applications, DNS resolvers, proxies, or networks may have different caches and lookup mechanisms; not every access contacts the entire DNS hierarchy.

### Step 1 — Application identifies the hostname to resolve

The HTTP client extracts **api.example.com** from the URL. The client needs a network address to connect, unless it already has a reusable connection, is using a proxy that handles resolution instead, or has another appropriate routing mechanism.

### Step 2 — Local resolver checks available information

The operating system or runtime may consult caches, resolver settings, or static mappings like the **hosts** file. For example, a development environment might map an internal name to **127.0.0.1** without sending Internet queries.

Therefore, “public DNS returns IP X” does not guarantee a user's machine will definitely use IP X if that machine has a hosts override, cache, or custom resolver.

### Step 3 — Recursive resolver finds the answer

When no suitable cached result exists, the recursive resolver can query down the hierarchy: root nameservers, TLD nameservers (like **com**), and authoritative nameservers for the zone managing the target name.

One way to visualize it:

~~~text
Resolver -> root DNS -> .com DNS -> authoritative DNS for example.com
                                          |
                                          +-> Returns A/AAAA/CNAME...
~~~

Root nameservers do not store a prebuilt list of every IP for every website; the system works via **delegation and hierarchy**. A resolver can skip one or more steps if it already has data cached.

### Step 4 — Application receives the result and chooses a connection

Once usable IP addresses are obtained, the client can attempt connecting to **IP + effective port**. For **https://api.example.com** with no explicit port, the effective port is normally **443**. If the URL specifies **:8443**, the client uses port 8443 instead of 443.

**DNS normally does not know and does not need to know the path /v1/books**, query, fragment, or HTTP method of the application. Those details belong to the URL/request and are processed at other layers.

## 6. TTL, caching, and why DNS changes do not take effect simultaneously

Each DNS record can carry a **TTL (Time To Live)** indicating how long an answer may be retained in cache per DNS rules.

Example:

~~~dns
api.example.com.  300 IN A 192.0.2.20
~~~

A **300-second** TTL means a TTL-compliant cache may keep the record for up to roughly five minutes from when it received the result with that TTL. It does not mean all clients update in unison after exactly five minutes:

- Caches receive records at **different times**.
- Applications or runtimes may maintain **their own cache policies**, sometimes differing from the record's TTL.
- Already-established HTTP connections can continue to be **reused** without re-resolving the name.
- Different resolvers may return different answers due to geography, operational policy, or load distribution.
- **Non-existence** answers can also be cached via **negative caching**.

Update example:

~~~text
Before: api.example.com -> 192.0.2.20
After:  api.example.com -> 192.0.2.21
~~~

During the transition window, some clients may call the old IP while others already call the new IP. Hence, during infrastructure changes, plan for **service transition and parallel compatibility** during the update window rather than assuming every request hits the new address immediately.

### DNS cache is not HTTP cache

| Criterion | DNS cache | HTTP cache |
|---|---|---|
| What is cached? | Name resolution results and DNS info | HTTP responses or representations per cache policy |
| Key dimensions | DNS name, record type, TTL, resolver | Method, target URI, relevant headers, cache directives |
| Effect | Selects address to connect to | Whether to send a new request or reuse a response |
| Common mechanisms | DNS TTL, negative caching | Cache-Control, Expires, ETag, Last-Modified, Vary |

A valid cached HTTP response can be served without a new connection; in that case, a DNS lookup might not occur either. Conversely, having a valid DNS cache does not mean the HTTP response is cached.

## 7. How do DNS, TLS, and HTTP Host work together?

This is one of the easiest points to confuse when learning the request-response journey: **the IP used to connect** does not replace the **hostname used for authentication and application routing**.

Suppose:

~~~text
URL:      https://api.example.com/v1/books
DNS:      api.example.com -> 192.0.2.20
Port:     443 (HTTPS default)
~~~

The client may perform:

1. Resolve **api.example.com** to obtain address **192.0.2.20**.
2. Open a connection to **192.0.2.20:443** (for HTTP/1.1/2 usually TCP; HTTP/3 uses QUIC/UDP).
3. For HTTPS, establish TLS security; typically the client uses **api.example.com** to verify server identity against the certificate, and may send this name via **SNI**.
4. Send the HTTP request with the matching authority **api.example.com**.
5. The server or reverse proxy selects the virtual host/route and returns the HTTP response.

HTTP/1.1 example:

~~~http
GET /v1/books HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

With HTTP/2, the corresponding pseudo-headers may be:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/books
accept: application/json
~~~

**DNS lookup does not send HTTP method, path, or Host header to the DNS server**. Host/authority is used within the HTTP exchange, while DNS is solely an information source to establish the network connection endpoint.

### Do SNI and Host serve the same role?

No. In a typical HTTPS model:

- **SNI (Server Name Indication)** informs the server of the desired hostname during the **TLS handshake** so it can select the right configuration and certificate.
- **Host** (HTTP/1.1) or **:authority** (HTTP/2/3) specifies the authority of the **HTTP request target**, helping route to the right application/resource.
- **Certificate verification** is the client checking whether the server is trusted and whether the certificate matches the target endpoint name. SNI does not prove identity by itself.

These layers cooperate without being identical. Changing only the **Host** header does not automatically switch the destination TCP address or the already-negotiated TLS certificate. With HTTP/2 or HTTP/3, there are also mechanisms to coalesce connections across multiple origins under qualifying conditions; you cannot assume every request to a hostname always opens a brand-new network connection.

### Is accessing directly by IP always equivalent to using the domain name?

Not necessarily:

~~~text
https://api.example.com/v1/books
https://192.0.2.20/v1/books
~~~

Even when the hostname currently resolves to **192.0.2.20**, the two URLs have different hosts. The server may route differently; the certificate may be valid for **api.example.com** without listing that IP in its subject alternative name; and their origins differ.

When testing connectivity through an IP, preserve the proper hostname context for Host, SNI, and certificate verification if you want to measure virtual host behavior. HTTP tools support doing this; do not conclude a hostname is “broken” simply because calling the IP directly yields a different result.

## 8. DNS does not define origin and is not a redirect

In the web security model, **origin** is defined by:

~~~text
(scheme, hostname, effective port)
~~~

Examples:

| URL | Origin |
|---|---|
| https://api.example.com/books | (https, api.example.com, 443) |
| https://api.example.com:443/orders | (https, api.example.com, 443) |
| http://api.example.com/books | (http, api.example.com, 80) |
| https://api.example.com:8443/books | (https, api.example.com, 8443) |
| https://docs.example.com/books | (https, docs.example.com, 443) |

Two different hostnames still have different origins even if they resolve to the same IP. A hostname switching to a new IP does not change the URL's origin either, because the scheme/host/effective port tuple remains unchanged.

**A DNS CNAME is not an HTTP 301/302/307/308 redirect.** CNAME merely provides a DNS name mapping per DNS rules; an HTTP redirect is a 3xx response usually carrying a **Location** header pointing to a new URI reference.

Example:

~~~text
DNS CNAME:
www.example.com -> edge.example.net
The user still requests URL https://www.example.com/home

HTTP redirect:
GET https://www.example.com/old
<- 308 + Location: /new
The client may issue the next request to /new
~~~

Therefore, when you see the URL in the address bar change from **/old** to **/new**, the cause can be a redirect or client logic; ordinary A/CNAME records do not change a URL's path on their own.

## 9. How does DNS support load distribution and CDNs?

Large infrastructures often place many servers behind a single domain name, or use CDNs and load balancers:

~~~text
             api.example.com
                   |
              DNS resolver
                   |
          +--------+--------+
          |                 |
       Region A IP       Region B IP
          |                 |
      Edge/Proxy A      Edge/Proxy B
          |                 |
       Backend A         Backend B
~~~

A resolver can return one or more IPs based on configuration, geography, policy, or infrastructure health; exact behavior depends on the DNS/CDN provider. Some architectures also use **a single anycast IP address** announced from many network locations.

Important takeaways:

- **A DNS answer does not promise a single physical machine.**
- DNS can help steer traffic toward an appropriate region/edge, while **load balancing and health checks** may also happen at load balancers, proxies, and the application tier.
- Caches, TTLs, and connection reuse mean DNS changes are not necessarily instantaneous.
- The same URL can reach different backends across connections while preserving the same **host/authority** and API semantics.

Therefore, do not tie session state to an assumption that “one domain name = one server.” Distributed applications generally require unified session, data, and routing management across nodes.

## 10. Common errors: DNS, connection, TLS, or HTTP?

An API failure does not necessarily originate from the HTTP handler. Diagnose accurately by identifying **which layer the error occurs at**.

| Symptom | Suspected layer | What to check |
|---|---|---|
| **NXDOMAIN** | DNS | Name does not exist per DNS answer; typo or unconfigured zone |
| Name exists yet no matching A/AAAA record (**NODATA** in common parlance) | DNS | Record type, IPv4/IPv6, service configuration |
| **SERVFAIL** or query timeout | DNS/resolver/network | Authoritative server, DNSSEC validation, resolver, DNS connectivity |
| **UnknownHostException** in Java | Name resolution | Wrong host, resolver returned no address, name or config error |
| **Connection refused** | Connection | Is there a listener at IP + port; firewall, proxy |
| **Connect timeout** | Connection/network | Address unreachable, network blocked, service not accepting connections |
| **TLS certificate mismatch** | TLS/HTTPS | Did URL use the right hostname; SAN on certificate |
| **TLS handshake failure** | TLS | Wrong scheme/port, TLS version config, certificate |
| **HTTP 404** | HTTP/application | Request received a response; check path, router, permissions, or logic |
| **HTTP 502/504** | Gateway/upstream | Proxy may be unable to reach upstream or timed out waiting |

**Do not confuse NXDOMAIN and 404**:

~~~text
NXDOMAIN (DNS):
  Name could not be resolved per DNS response.
  Usually no HTTP response from the origin yet.

404 Not Found (HTTP):
  An HTTP response was already received from a server/gateway.
  Inspect the request target and resource-handling logic.
~~~

A URL can resolve cleanly while the server is not listening on the requested port. Conversely, a server may be running fine at an IP while a client's resolver returns a broken or stale result.

### Special cases: DNS works yet access still fails

1. **Right IP, wrong port:** DNS returns valid A/AAAA, yet the app mistakenly calls **:8081** while the service listens on **:8080**.
2. **Right IP, wrong scheme:** calling **https://** against a listener expecting plain HTTP can cause a TLS error.
3. **DNS has IPv6 yet network cannot reach it:** the client may fall back to IPv4 or fail depending on configuration and connection-selection algorithms.
4. **CNAME points to the right target yet certificate is invalid for the original hostname:** TLS may be rejected even after an IP is found.
5. **Resolver updated the IP yet the client keeps using an old connection:** check connection pools, DNS caches, and when connections were created.

If **HTTP 401/403** was received, that is an HTTP-layer response; do not conclude DNS is broken just because the API denied access.

## 11. Practical tools to inspect DNS and HTTP

The commands below are examples you can run in a development environment if needed. The domain **example.com** is reserved for examples, so results are not data from any specific business API.

### 11.1. Looking up DNS records

Many operating systems provide **nslookup**:

~~~bash
nslookup example.com
nslookup -type=A example.com
nslookup -type=AAAA example.com
nslookup -type=CNAME www.example.com
~~~

If your environment has **dig**:

~~~bash
dig example.com A
dig example.com AAAA
dig www.example.com CNAME
~~~

Results depend on timing, resolver, network, and live DNS data. Do not assume every hostname always has both A and AAAA or must have a CNAME.

### 11.2. Inspecting HTTP responses separately from DNS

~~~bash
curl -v https://example.com/
~~~

Verbose mode **-v** helps observe the connection and HTTP response details curl can display. If the tool fails before any HTTP response, read the name-resolution, connection, or TLS messages rather than looking only for a status code.

A useful test when you need to force a connection IP while keeping the hostname in the URL is **--resolve**:

~~~bash
curl --resolve example.com:443:192.0.2.20 -v https://example.com/
~~~

This illustrative command binds **example.com:443** to documentation IP **192.0.2.20** for that curl invocation; it is not expected to connect successfully. The key concept is that **the URL still uses example.com**, so curl preserves hostname context for Host, SNI, and certificate verification. This option tests network targeting and does not prove public DNS records point to the specified IP.

**Do not use options that skip certificate verification** to fake a “successful” HTTPS result. If you need to verify an endpoint's certificate, test with the right hostname and trust chain.

### 11.3. Self-check questions when analyzing results

- What is the host extracted from the URL, and which resolver answered?
- Are suitable A/AAAA records present; which IP did the client pick?
- Which scheme and effective port does the URL choose?
- Could a proxy, hosts file, container network, or VPN-specific DNS affect resolution?
- Does TLS use the right hostname and an appropriate certificate?
- Once an HTTP response arrives, what do status and **Location**, **Content-Type**, and **Cache-Control** headers indicate?

**Ping is not an HTTP test**: ICMP may be blocked while HTTPS still works fine. Nor should a successful DNS lookup be used as proof that an API endpoint returned a valid response.

## 12. Resolving hostnames and calling APIs in Java

Java provides **java.net.InetAddress** to work with IP addresses and name resolution, alongside **java.net.URI** and **java.net.http.HttpClient** to represent URLs and send HTTP requests.

### 12.1. Extracting hostname from URL before lookup

~~~java
import java.net.InetAddress;
import java.net.URI;
import java.net.UnknownHostException;

public class DnsLookupDemo {
    public static void main(String[] args) {
        URI uri = URI.create("https://example.com/docs?lang=vi");
        String host = uri.getHost();

        System.out.println("Scheme: " + uri.getScheme());
        System.out.println("Host: " + host);
        System.out.println("Explicit port: " + uri.getPort()); // -1

        try {
            InetAddress[] addresses = InetAddress.getAllByName(host);
            for (InetAddress address : addresses) {
                System.out.println(address.getHostAddress());
            }
        } catch (UnknownHostException e) {
            System.out.println("Khong phan giai duoc host: " + host);
        }
    }
}
~~~

**Explanation:**

- **URI.getHost()** extracts the hostname from the URL; do not pass the entire **https://example.com/docs?lang=vi** string to an API expecting a hostname.
- **URI.getPort()** returns **-1** when no port is explicitly specified; HTTPS uses effective port 443 if the client chooses the default.
- **InetAddress.getAllByName()** retrieves usable addresses per the Java runtime environment's resolution mechanism. Results can be IPv4, IPv6, or vary across runs.
- Name resolution may use caches and OS/runtime settings; do not treat it as proof that Java just sent a direct query to an authoritative DNS server.
- **UnknownHostException** is a name-resolution error; it is not an HTTP status code.

This example may perform a DNS query when run; it does not require a real API to exist at **/docs**.

### 12.2. Calling HTTP while letting the client manage connections

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpViaHostnameDemo {
    public static void main(String[] args) throws Exception {
        URI target = URI.create("https://example.com/");

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
    }
}
~~~

In this example, the program passes a **URI containing a hostname** to **HttpClient**. The library and network environment handle name resolution, address selection, connection creation/reuse, TLS, and sending the HTTP request. You do not have to call **getAllByName()** manually before every HTTP request.

**HttpResponse.statusCode()** is meaningful only once a valid HTTP response is received. When DNS, connection, or TLS fails, **send()** throws an exception instead of returning an HTTP status. Traffic may also go through a proxy depending on the environment, so actual physical connections may not match a simple direct-access diagram.

### 12.3. Do not mechanically replace hostname with the looked-up IP

Logic like “look up the IP of api.example.com and replace the URL with https://IP” can alter **authority, origin, SNI, and the expected certificate**. If an application needs to pin a destination IP for testing or orchestration, use an appropriate client/network mechanism that keeps the original hostname and TLS verification per policy; never lower security checks.

## 13. Foundational security considerations to know

### DNS normally does not encrypt all queries

Traditional DNS commonly uses UDP or TCP on port **53** without transport encryption like HTTPS. Mechanisms like **DNS over TLS (DoT)** and **DNS over HTTPS (DoH)** can encrypt the channel between a DNS client and a supporting resolver.

This differs from HTTPS request security:

- **TLS for HTTPS** protects HTTP exchanges between the participating endpoints.
- **DoT/DoH** protects a hop of DNS query exchange per the corresponding mechanism.
- **DNSSEC** helps authenticate origin and integrity of signed DNS data when a valid validation chain exists; DNSSEC **does not encrypt** DNS data.

Do not confuse “DNS returned an IP” with “that IP is definitely a trusted server.” With HTTPS, **verifying that the certificate matches the hostname** remains essential for endpoint authentication.

### Be careful when a server accepts arbitrary URLs from users

A backend with a “fetch content from user-supplied URL” feature can be steered toward internal addresses or disallowed endpoints. Simple checks on the hostname string are not enough: DNS can return time-varying IPs, multiple addresses, or internal IP ranges; redirects can also lead to new targets.

When designing such features, enforce clear policies on scheme, host, port, connected IP, and redirects, and validate at connection time. This is the principle behind defending against **server-side request forgery (SSRF)**, not a simple DNS tweak.

## 14. Practice exercises

### Exercise 1 — What does DNS receive from a URL?

Given the URL:

~~~text
https://api.example.com:9443/v2/orders?state=paid#recent
~~~

Question: Which name does DNS need to look up an address? Does DNS need to know **/v2/orders**, **state=paid**, or **recent**?

**Answer:** The host to resolve is **api.example.com**. For ordinary address lookups, DNS queries the name and record type (such as A, AAAA); it does not need path, query, or fragment. Port **9443** is used by the URL/client when connecting; fragments are not sent in the HTTP request target.

### Exercise 2 — A, AAAA, and CNAME

Given:

~~~dns
api.example.com.   A      192.0.2.20
api.example.com.   AAAA   2001:db8::20
www.example.com.   CNAME  api.example.com.
~~~

Question: How do A and AAAA differ? Does a CNAME take the place of an IP address?

**Answer:** A provides an IPv4 address; AAAA provides an IPv6 address. CNAME creates a DNS alias from **www.example.com** to **api.example.com** without carrying an IP directly; the resolver needs the corresponding address result for the target name.

### Exercise 3 — One IP, two websites

**api.example.com** and **docs.example.com** both return **192.0.2.20**. Can **https://api.example.com** and **https://docs.example.com** be considered the same origin?

**Answer:** **No.** Origin is based on scheme, hostname, and effective port. Two different hosts still have different origins even when resolving to the same IP. The server can serve distinct virtual hosts.

### Exercise 4 — DNS succeeds, API still fails

**nslookup** returns an IPv4 address for **api.example.com**, yet calling **https://api.example.com:8443/health** gets **connection refused**. Is it reasonable to conclude DNS is wrong?

**Answer:** Not yet substantiated. DNS already provided an IP; check the listener on port **8443**, firewalls, the address the client actually used, and connection settings. Connection refused differs from a name-resolution error.

### Exercise 5 — NXDOMAIN vs. 404

One call returns **NXDOMAIN**, another returns **HTTP 404 Not Found**. Do both errors happen at the same layer?

**Answer:** No. NXDOMAIN is a DNS response reporting that the name does not exist in the queried DNS space. HTTP 404 is an HTTP server/gateway response after the request reached the HTTP layer.

### Exercise 6 — DNS change after 30 seconds

Operations changes an A record from **192.0.2.20** to **192.0.2.21** with a configured TTL of 300 seconds. Can you guarantee every client uses the new IP after 30 seconds?

**Answer:** No. Caches fetch data at different times, resolvers/runtimes have cache policies, and old connections can be reused. IP cutovers must account for convergence and dual-serving overlap.

### Exercise 7 — Replacing hostname with IP when calling HTTPS

A developer sees DNS return **192.0.2.20** for **api.example.com** and changes **https://api.example.com/secure** to **https://192.0.2.20/secure**. Why might the response differ?

**Answer:** The URL's host changed, producing a different authority/origin; the server may pick a different virtual host, and the TLS certificate may not be valid for the IP. Keep the proper hostname and verify TLS instead of assuming IP and hostname are always interchangeable.

### Exercise 8 — DNS cache vs. HTTP cache

A client has a still-valid cached A record, yet the server returned **Cache-Control: no-store**. Can the HTTP response be cached just because the DNS cache is still valid?

**Answer:** No. DNS cache only stores name-resolution results; HTTP caching must obey HTTP semantics and cache directives such as **no-store**. The two caches serve different purposes.

## 15. Journey summary and practical principles

~~~text
HTTP(S) URL
   |
   +-- Scheme (http/https) --------> Connection and security mechanism
   |
   +-- Hostname -------------------> DNS/hosts/cache -> Usable IP
   |                                                       |
   +-- Port (explicit/default) ----------------------------+
                                                           |
                                                 Establish connection
                                                           |
                                                   TLS if HTTPS
                                                           |
   +-- Path and query ------------------------------> HTTP request
                                                           |
                                                 HTTP response
                                            status + headers + body
~~~

**Domain name** is a name in the DNS system; **IP** is a network-layer address; **DNS** helps look up records needed for the client to locate the endpoint. **Port** belongs to the URL and connection selection, not A/AAAA records. **Scheme** selects HTTP or HTTPS and default port; **path/query** define the HTTP target, while **fragment** is handled on the client.

When debugging, ask in sequence: “Did hostname resolution succeed?”, “Are IP and port reachable?”, “Are TLS and certificates valid?”, “Did the HTTP request send the right authority/path/method?”, and only then analyze **status, headers, body, redirects, caching**, and application logic. This sequence pinpoints the root cause instead of lumping every failure into “the API is down.”

### Standard references

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034): domain structure, hierarchy, and resolver mechanics.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035): DNS record formats and messages.
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308): caching negative DNS results.
- [RFC 3986 — URI: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): host, authority, and URL/URI components.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, HTTP semantics, and redirects.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): establishing and protecting TLS connections.
- [RFC 9460 — SVCB and HTTPS DNS Resource Records](https://www.rfc-editor.org/rfc/rfc9460): DNS records describing service parameters.
- [Java SE API — InetAddress](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/InetAddress.html): name resolution and network address representation in Java.

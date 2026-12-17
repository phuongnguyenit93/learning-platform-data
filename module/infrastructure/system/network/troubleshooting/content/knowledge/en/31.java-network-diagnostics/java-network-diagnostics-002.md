# Analyzing UnknownHostException and JVM Name Resolution Caching

## Learning Objectives

In the **Java Applications** chapter of the **NETWORK_TROUBLESHOOTING** module, an incident is often described like this: a Spring Boot service reports `java.net.UnknownHostException: api.internal.example.test`, while `dig` on the same machine returns a valid IP address; or a DNS record has moved to a new IP but some JVMs still hit the old IP. If an operator immediately edits CoreDNS, restarts all Pods, increases TCP timeouts, or opens firewalls, they may destroy evidence without addressing the true cause.

**UnknownHostException** indicates a failure to **determine a host's IP address** during a name resolution flow. It is not synonymous with all network connection errors, and **does not always prove authoritative DNS returned NXDOMAIN**. In Java, resolution results can be cached **inside the JVM**, in addition to OS caches, recursive resolvers, CoreDNS, client frameworks, or proxies. These layers have different lifetimes, error formats, and observation points.

This lesson guides learners to identify **the exact name Java actually requested to resolve**, which layer answered, how positive/negative/stale caches work, and which tests distinguish upstream DNS failures from stale in-process data. The ultimate goal is to **gather timestamped evidence for isolation**, rather than changing configuration by guesswork.

After studying this lesson, you can:

1. Read stack traces to determine whether `UnknownHostException` originated from `InetAddress`, the JVM resolver, a custom DNS library, or is merely wrapped in an HTTP client exception.
2. Distinguish DNS events—**NXDOMAIN, NOERROR/NODATA, SERVFAIL, REFUSED, timeout**—as well as DNS/search suffix errors, proxies, and IPv4/IPv6 addresses.
3. Explain **multi-layer caching**: application/framework, JVM `InetAddress`, libc/OS resolver, local DNS stub/cache, recursive/CoreDNS, and authoritative DNS.
4. Explain the meaning of `networkaddress.cache.ttl`, `networkaddress.cache.negative.ttl`, and—when supported by the JDK—`networkaddress.cache.stale.ttl`.
5. Distinguish a **Java security property** from a **JVM system property**; know why `-Dnetworkaddress.cache.ttl=0` is not the standard configuration method.
6. Run tests **inside the process or in a control JVM**, using bounded Java `InetAddress.getAllByName` calls and comparing against `getent`, `dig`, and `nslookup`.
7. Inspect DNS on Linux, Windows, and Kubernetes Pods: `/etc/hosts`, `nsswitch.conf`, `resolv.conf`, search suffixes, `ndots`, CoreDNS, DNS policy, and NetworkPolicy.
8. Separate successful DNS lookup from **TCP connect, TLS handshake, and HTTP/gRPC** using layer-appropriate logs and timeouts.
9. Investigate **DNS failover**, expired/stale addresses, negative caching after Service creation, dual-stack A/AAAA, and client connection pools.
10. Build timelines, bound packet captures, protect sensitive data, and make risk-bounded TTL/retry recommendations.

> **Principle:** A successful `dig` in the shell does not prove a running JVM has cleared its negative cache. Conversely, an `UnknownHostException` from a Java client does not prove the DNS server is down at the time you inspect the logs.

## 1. Read UnknownHostException Properly Before Touching DNS

Per the Java API, `java.net.UnknownHostException` is an `IOException` thrown to indicate that **the IP address of a host could not be determined**. When you see this exception, ask first:

- What is the hostname in the error—are there extra spaces/characters, an improperly attached port, or a trailing dot?
- Is it the **hostname actually used in the DNS query** or a name wrapped by a library?
- Did the error first occur **at startup**, after a deployment, after a DNS record change, or only on certain replicas?
- Which Pod/container/VM is the JVM running in; do its DNS/search suffixes match the shell used for testing?
- Is there an **HTTP proxy**, sidecar, or client-framework-specific resolver?
- Did the failing requests actually reach the DNS stage, or is the exception logged inside a wrapper such as `WebClientRequestException`?

### 1.1. Abbreviated Stack Trace Example

~~~text
java.net.UnknownHostException: api.internal.example.test
    at java.base/java.net.InetAddress.getAllByName(...)
    at java.base/java.net.InetSocketAddress...
    at ...
~~~

A stack trace like this suggests the **InetAddress/JDK resolver** path; however, exact stack frames vary by Java version and client. If `io.netty.resolver.dns.DnsResolveContext`, `reactor.netty`, or a dedicated DNS library appears in the cause chain, the client may be using a **different resolver/cache**. Do not assume every Java HTTP client hits the exact same cache.

### 1.2. Easily Confused Exceptions

| Exception / symptom | Typical phase | Do not infer |
| --- | --- | --- |
| `UnknownHostException` | Name resolution yielded no IP | TCP SYN reached the server |
| `UnresolvedAddressException` | An unresolved socket address was used improperly | Authoritative DNS definitely returned NXDOMAIN |
| `ConnectException: Connection refused` | TCP connect failure/remote reset on port | DNS is broken |
| `SocketTimeoutException: connect timed out` | TCP connect did not complete within client timeout | Domain does not exist |
| `SocketTimeoutException: Read timed out` | Waiting for data from socket/application | DNS lookup just failed |
| `SSLHandshakeException` | TLS negotiation/trust/certificate | DNS TTL has an issue |
| HTTP 502/503/504 | HTTP proxy/backend/app response or timeout | JVM definitely threw UnknownHostException |
| gRPC `UNAVAILABLE` | Transport/upstream failure from many causes | DNS is the sole cause |
| DNS `NXDOMAIN` | Resolver returned non-existent name for that query | Every name/search suffix or cache behaves the same |

**Rule:** Use the **full (redacted) stack trace** and timestamps to determine which layer the incident reached—never conclude from the last message line alone.

### 1.3. A Hostname Is Not a URL

`InetAddress.getAllByName("api.internal.example.test")` expects a hostname. Calling it with `"https://api.internal.example.test:443/health"` passes a **URL as a hostname**, which is not valid for resolution. HTTP clients usually parse the URL first, but custom code can call it incorrectly. Inspect the original URI/host/port in configuration.

### 1.4. IP Literals Normally Bypass DNS

If an application uses a valid IP literal such as `192.0.2.10` or `2001:db8::10`, the resolver does not need a forward DNS query for that literal itself. HTTP client errors can still occur due to a **proxy hostname**, service discovery, or IP/IPv6 bracket parsing, so find the **actual** hostname inside the exception.

## 2. Name Resolution Flow: Know Which Layer Is Answering

~~~text
Java application / HTTP client
        |
        +---- Framework DNS cache?  (Netty, DNS SDK, custom client)
        |
        v
JDK java.net.InetAddress (when client uses JDK resolver)
        |
        +---- positive / negative / stale cache inside JVM
        |
        v
JDK built-in resolver or InetAddressResolverProvider
        |
        v
OS resolver configuration (hosts, NSS, search suffix, name services)
        |
        +---- local stub/cache (systemd-resolved, nscd, Windows DNS cache...)
        |
        v
Recursive DNS / CoreDNS / corporate resolver
        |
        +---- recursive cache / forwarding / split-horizon policy
        |
        v
Authoritative DNS or another naming source
        |
        v
A / AAAA records or DNS error
~~~

**This is a conceptual diagram.** The actual path depends on OS, JDK implementation/version, `InetAddressResolverProvider` (available in newer JDKs), client libraries, and resolver configuration. Not every JVM sends UDP/53 directly on each `InetAddress.getByName`.

### 2.1. JVM Cache Differs from OS Cache

A JVM can return an old IP from its `InetAddress` cache **without calling OS DNS**, while `getent` or `dig` returns the new IP. Even if `/etc/hosts` is edited, lookups in a JVM that already cached the entry will not necessarily update immediately.

### 2.2. `getent` and `dig` Ask Different Questions

- `getent ahosts` (Linux with glibc/NSS) generally follows the OS name lookup path configured in NSS, which can read `/etc/hosts`.
- `dig` sends a DNS query to a resolver; **it normally does not perform the full NSS lookup** used by applications calling `getaddrinfo`.
- `nslookup` is also a DNS client, not a simulator of Java `InetAddress`.
- `curl` can use the system resolver, c-ares, DoH, or a proxy depending on build/config; it may also reuse connections.
- `InetAddress.getAllByName` uses the JVM/address resolver + JVM cache or configured implementation.

Thus, four tests can return **four different results without any of them being "wrong"**: they are measuring different layers.

### 2.3. Application-Level Resolvers Can Bypass `InetAddress` Cache

For instance, networking stacks using Netty's asynchronous DNS resolver, custom DNS SDKs, service-discovery clients, or HTTP proxies may maintain **their own caches** and not honor `networkaddress.cache.ttl` the way JDK `InetAddress` does. Check the **client class, version, resolver implementation, and effective config**, rather than only editing `java.security`.

### 2.4. DNS and Connection Pools Have Different Lifecycles

A DNS record may change from IP A to IP B, yet an HTTP/2/gRPC/keep-alive client still holds an **active TCP connection to A**. In that case, `InetAddress` cache may have expired while the application still hits A because **it is not opening a new socket**. Investigating DNS caching requires tracking **DNS lookups** and **actual socket destinations** in parallel.

## 3. JVM Positive DNS Cache: Good Names Can Become Stale Addresses

JDK `InetAddress` caches **successful resolution results**. Standard security property:

~~~properties
networkaddress.cache.ttl=30
~~~

The value is the **number of seconds** a successful result is cached in implementations applying this property. This is a **configuration example**, not a claim that every JVM defaults to 30 seconds. Modern JDK documentation describes the default positive TTL as **implementation-specific**; a distribution or security file may define a specific value. Inspect the **actual runtime version/JDK**, rather than assuming defaults from a blog post about another Java generation.

### 3.1. Meaning of Values

| `networkaddress.cache.ttl` value | Meaning in compliant JDK implementations |
| --- | --- |
| `0` | Do not cache positive results for subsequent lookups |
| `30` | Positive cache for approximately 30 seconds |
| `300` | Positive cache for approximately 5 minutes |
| `-1` | Cache positive results indefinitely / never expire by TTL |
| Unset | Uses JDK/runtime default; **do not assume it equals 30 seconds** |

Older versions described different behavior when a **SecurityManager** was present. Since SecurityManager and JDK environments change across versions, do not blindly apply old rules to JDK 21/25 or arbitrary JDK vendors. Check the documentation and runtime configuration of **the exact running version**.

### 3.2. A 30-Second Positive TTL Does Not Mean DNS Is Queried Every 30 Seconds

TTL generally governs **the validity window of a cached value**; upon expiration, only the next lookup triggers a refresh. A JVM with no requests for 5 minutes does not automatically refresh every 30 seconds. Actual DNS query timing also depends on concurrent lookups, libraries, stale policy, and caches outside the JVM.

### 3.3. The JVM Does Not Necessarily Honor Authoritative DNS TTL

JDK `InetAddress` cache policy is governed by Java security properties. Do not assume it always **strictly honors the A/AAAA RRset TTL** returned by authoritative DNS, or that setting JDK TTL to 30 guarantees an exact 30-second end-to-end update time. Recursive DNS, OS caching, custom resolvers, and HTTP connection pooling each have their own timers.

### 3.4. Do Not Call Every Old IP a Positive Cache Bug

If a client still connects to IP A after a DNS cutover, distinguish among:

- JVM positive cache has not expired.
- Local/recursive resolver still returns A due to another layer's TTL.
- Client's dedicated DNS resolver still caches A.
- HTTP/TCP connection pool still reuses an existing connection to A.
- Another Pod/DNS view (split horizon) still advertises A.
- Load balancer/CDN still legitimately routes traffic to A.
- Request routes through a proxy, so the client only resolves the proxy hostname.

Conclude JVM caching is the cause only with evidence that **lookups inside the exact JVM** return old A while external layers return new B, or equivalent proof.

## 4. Negative DNS Cache: `UnknownHostException` Can Repeat After DNS Is Fixed

`InetAddress` also caches **unsuccessful resolution attempts**. Standard security property:

~~~properties
networkaddress.cache.negative.ttl=10
~~~

In modern Oracle/JDK documentation, **the default negative TTL is often stated as 10 seconds**. This is the JVM's cache policy for unsuccessful lookup results; do not equate it directly with **DNS SOA negative TTL** on a recursive resolver.

| Value | Meaning |
| --- | --- |
| `0` | Do not cache failed lookup results at this layer |
| `10` | Cache negative results for approximately 10 seconds |
| `60` | One initial failure can affect subsequent lookups for roughly 60 seconds |
| `-1` | Cache negative results indefinitely / never expire by TTL |
| Unset | Uses JDK default/config; verify on runtime |

### 4.1. Negative-Cache Timeline

~~~text
12:00:00  JVM calls InetAddress.getAllByName("api.demo.internal")
          Resolver returns no address => UnknownHostException
          JVM stores negative cache entry (e.g., TTL = 10 seconds)

12:00:02  DNS record is created/repaired on resolver

12:00:03  dig from shell sees A = 10.80.2.20

12:00:04  Same JVM calls getAllByName("api.demo.internal") again
          May hit negative cache => UnknownHostException
          Does not necessarily emit a new DNS query

12:00:11  Lookup after negative cache expiry can query the resolver again
          Succeeds if DNS/routing layers are working
~~~

**This is an illustrative timeline**, not a guarantee that cache entries expire at second 10 on every JDK/implementation. Observing the pair of timestamps—**when DNS was fixed** and **when the JVM first recovered**—supports a TTL hypothesis, but is not conclusive proof without metrics/traces.

### 4.2. Negative Caching Does Not Strictly Mean NXDOMAIN

A failed Java lookup can involve a bad hostname, no matching address record, resolver failure, search-path issues, NSS configuration, or other failure modes. `UnknownHostException` **does not carry the full DNS RCODE** by default. Therefore, do not write "JVM cached NXDOMAIN" unless you captured NXDOMAIN from the resolver for that exact query and timestamp; describe it as **caching of an unsuccessful resolution result**.

### 4.3. Do Not Set Negative TTL to `-1` to "Stabilize DNS"

Permanent negative caching can turn a brief DNS blip into a prolonged outage until the process or caching state changes. For workloads with frequently changing endpoints, this policy can cause severe impact. Nor should you blindly set negative TTL to `0` across production: disabling negative caching can trigger **DNS query amplification** during an incident. Tune carefully based on SLO/DNS QPS/recovery requirements.

### 4.4. When Errors Repeat Per Request Without Visible DNS Queries

If an app logs hundreds of `UnknownHostException`s while DNS observers see very few queries, there may be **negative caching** or framework caching; alternatively, queries may go to a different resolver, capture may be on the wrong interface, or the app fails before sending DNS. Absence of DNS packets is **not enough** to prove caching until resolver path and capture health are verified.

## 5. Stale DNS Cache: Retaining Old IPs When Refresh Fails

Some modern JDKs support:

~~~properties
networkaddress.cache.stale.ttl=3600
~~~

This property allows keeping a **previous positive result** for use when a refresh after positive TTL expiration **fails**. JDK 25 documentation states that a name is considered stale when its positive TTL has expired and a fresh lookup fails. If stale TTL exceeds positive TTL, positive TTL can act as the **refresh retry interval**, while the stale entry is retained longer.

### 5.1. Using Stale Data Does Not Mean "DNS Is Fixed"

~~~text
T0     api.demo.internal = 10.80.2.20 (successful lookup)
T+30s  positive TTL expires, JVM attempts refresh
       DNS temporarily unavailable or returns error
       stale cache retains 10.80.2.20 (if policy permits)
T+60s  app can continue using old IP
T+90s  resolver recovers, refresh can receive new IP
~~~

This can improve **availability** during brief DNS disruptions, but can also keep the application pinned to a **decommissioned backend**. Stale results are a trade-off; do not treat them as proof the app will always stay connected.

### 5.2. Do Not Apply Stale TTL to Unsupported JDKs

`networkaddress.cache.stale.ttl` only applies according to the documentation and implementation **of supporting JDK versions**. If an older Java version ignores the property, do not infer from a config file that stale caching is active. Verify runtime vendor/version and behavior by testing; avoid assigning the same policy across JDK 8, 11, 17, 21, and 25 without verification.

### 5.3. Value `0` or Unset

Per JDK documentation with stale support, `0` or **leaving the property unset** means stale names are not used; negative values are ignored. Positive TTL and negative TTL continue to have separate semantics. Do not confuse a successfully used stale IP with negative caching; negative caching remembers **failure**, while stale caching retains a **prior positive result**.

### 5.4. Evaluating SLO Trade-Offs for Stale Cache

If a backend IP is changed/reclaimed, retaining stale entries too long can route traffic to a dead endpoint. If the DNS server goes down briefly while the old IP still serves traffic, stale caching can prevent `UnknownHostException`. Deciding on stale TTL requires weighing **DNS availability, backend IP reuse, failover TTL, application retries, load-balancer behavior, and security**. Do not enable a 1-hour stale cache just to mask an undiagnosed CoreDNS failure.

## 6. Java Security Properties Differ from `-D` System Properties

This is the most common configuration mistake when "we changed the JVM TTL and nothing changed":

~~~bash
# WRONG when trying to set the security property via the JDK-supported mechanism:
java -Dnetworkaddress.cache.ttl=0 -jar app.jar

# Also NOT the standard way to configure the security property:
java -Dnetworkaddress.cache.negative.ttl=0 -jar app.jar
~~~

The `networkaddress.cache.*` keys are **security properties**, **not set by `-Dnetworkaddress.cache...` or ordinary `System.setProperty(...)`**. `System.getProperty("networkaddress.cache.ttl")` and `Security.getProperty("networkaddress.cache.ttl")` read from two different stores.

### 6.1. Configuration in `java.security`

In modern JDKs, the default file is typically located at:

~~~text
$JAVA_HOME/conf/security/java.security
~~~

Setting (illustrative example for an approved configuration only):

~~~properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=10
# networkaddress.cache.stale.ttl=300  (only if JDK supports it, evaluate trade-offs)
~~~

**Do not edit production system/JDK image files directly just to test.** Container images may contain multiple JDKs/vendors, `JAVA_HOME` may differ, and a mounted config file may not be the file the live JVM actually reads.

### 6.2. Providing an Override File for a Single JVM

The JDK supports specifying an **additional security properties file** at startup:

~~~text
java -Djava.security.properties=/opt/config/dns-cache.security -jar app.jar
~~~

With example contents:

~~~properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=10
~~~

This mechanism **loads security properties from a supplementary file**; it is **different** from `-Dnetworkaddress.cache.ttl=30`. Adding this option to a production JVM is a **deployment change requiring approval and rollout**, not a read-only diagnostic command. The path must exist, have appropriate permissions, and be compatible with the image.

### 6.3. Single Equals vs Double Equals Has Different Consequences

The single-equals form `-Djava.security.properties=/path/file` **appends/overrides keys** from the supplementary file as permitted by the loader. The double-equals form in **the JVM option value** (`-Djava.security.properties==/path/file`) can **completely replace the master security properties file**—which is very dangerous if it accidentally drops numerous default security settings. **Do not use the double-equals form in runbooks to change DNS TTL.**

### 6.4. `Security.setProperty` Can Be Called, But Is Not a Guaranteed Hot Fix

Java provides:

~~~java
import java.security.Security;

class SecurityPropertyExample {
    static void display() {
        System.out.println(Security.getProperty("networkaddress.cache.ttl"));
        System.out.println(System.getProperty("networkaddress.cache.ttl"));
    }
}
~~~

In initialization code **in a test environment**, `Security.setProperty("networkaddress.cache.ttl", "30")` can set the security value, but if the resolver/cache has already read/latched the property, **runtime changes are not guaranteed to affect** the active cache. Do not propose calling this method after a production application has already performed DNS lookups to "flush cache".

### 6.5. Similarly Named Properties

| Name | Type | Notes |
| --- | --- | --- |
| `networkaddress.cache.ttl` | Java **security** property | Positive `InetAddress` cache |
| `networkaddress.cache.negative.ttl` | Java **security** property | Negative `InetAddress` cache |
| `networkaddress.cache.stale.ttl` | Java **security** property when supported | Use stale result if refresh fails |
| `java.security.properties` | JVM **system** property | Points to supplementary security file |
| `java.net.preferIPv4Stack` | JVM **system** property | Controls IPv4 socket behavior, not TTL |
| `java.net.preferIPv6Addresses` | JVM **system** property | Affects address preference, not TTL |
| `sun.net.inetaddr.ttl` | **Internal/legacy implementation detail** | May appear in old docs; not a portable API |
| `sun.net.inetaddr.negative.ttl` | **Internal/legacy implementation detail** | Do not substitute for standard security properties in docs/runbooks |

### 6.6. Do Not Use Restart as the First Diagnostic Step

Restarting a JVM clears in-process caches, but simultaneously resets connection pools, thread states, service-discovery state, and may schedule the Pod onto another node/DNS resolver. If a restart "fixes" it, that **supports** a process-local cache/runtime state hypothesis, but **does not prove** positive/negative DNS cache was the root cause. Preserve logs and controls first, with owner/approval/canary.

## 7. Default TTL Must Be Verified Against the Running JDK

Some online guides claim "the JVM caches DNS forever," others say "30 seconds," and some even advise `-Dsun.net.inetaddr.ttl=0`. Such claims often conflate **JDK version, vendor, SecurityManager, security files, resolver providers, and client frameworks**.

### 7.1. Accurate Phrasing for Runbooks

> "Per modern JDK APIs, default positive cache duration is **implementation-dependent**, and negative cache typically defaults to 10 seconds. Deployments can configure TTL via security properties. Always verify the running runtime rather than assuming one default value for all JVMs."

Avoid writing "JDK always defaults to 30s" or "JVM always caches until restart." Both statements lack necessary qualifiers.

### 7.2. Check Version and Vendor First

~~~bash
# Read-only on an authorized runtime/container.
java -version

# If java from the exact JDK runtime is available, inspect install path.
command -v java
printf '%s\n' "$JAVA_HOME"
~~~

If `java -version` in a toolbox differs from the `java` running the service, those numbers do not represent the production app. A container may use a **minimal JRE without `javac`, `jcmd`, or a shell**; missing tools are not a DNS error.

### 7.3. Reading Security vs System Values Differently

~~~java
import java.security.Security;

public class DnsCacheConfig {
    public static void main(String[] args) {
        System.out.println("java.version=" + System.getProperty("java.version"));
        for (String key : new String[] {
                "networkaddress.cache.ttl",
                "networkaddress.cache.negative.ttl",
                "networkaddress.cache.stale.ttl"
        }) {
            System.out.println(key + " Security=" + Security.getProperty(key)
                    + " System=" + System.getProperty(key));
        }
    }
}
~~~

If `Security.getProperty("networkaddress.cache.ttl")` returns `null`, it means **no explicit security property was found in the visible map**, **not that positive TTL is 0**. The JDK still applies its default behavior. Results from **a fresh test JVM** are not automatically the cache/state of the production JVM; to measure inside the live process, use authorized deployed diagnostics.

### 7.4. JDK SecurityManager and Historical Changes

Some Java 8/11/17/22 docs describe different behavior when a SecurityManager is present. In newer JDKs, SecurityManager support has changed. During incident analysis, record the **exact JDK build** and apply only the corresponding default/config behavior; do not carry JDK 8 SecurityManager assumptions into a modern Java container.

## 8. OS Resolver: `/etc/hosts`, NSS, `resolv.conf`, and DNS Caches Outside the JVM

When the JDK built-in resolver performs lookups via the OS, underlying configuration can affect results:

~~~text
/etc/hosts (static entries / overrides)
       |
       +-- Linux NSS hosts: files dns resolve ...  (config-dependent)
       |
/etc/resolv.conf (nameserver/search/options)
       |
local DNS stub / daemon (systemd-resolved / nscd if present)
       |
corporate DNS / CoreDNS / recursive resolver
       |
authoritative DNS / split-view policies
~~~

### 8.1. Linux: Read-Only Commands

~~~bash
# On the exact VM/container hosting the JVM if authorized.
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
cat /etc/resolv.conf
cat /etc/hosts

# May not exist on minimal images.
grep '^hosts:' /etc/nsswitch.conf

# Via NSS/glibc; may differ from dig.
getent ahostsv4 api.internal.example.test
getent ahostsv6 api.internal.example.test

# If dig exists: single A and AAAA queries with short timeout.
dig +time=2 +tries=1 api.internal.example.test A
dig +time=2 +tries=1 api.internal.example.test AAAA
~~~

`sudo` is not needed for ordinary read commands; if paths are missing or the image uses a different libc, document the limitation accurately. **Do not edit `/etc/hosts` or `resolv.conf` in production to "test immediately"**: changes can skew results for multiple applications.

### 8.2. Local DNS Stubs Such as `127.0.0.53`

If `resolv.conf` points to `127.0.0.53`, this is usually a **host local stub** using systemd-resolved, but inside a container network namespace, `127.0.0.53` points only to **that namespace's loopback**. Do not assume the host's local resolver is listening inside the Pod. Inspect the effective resolver configuration injected by the container runtime/Kubernetes.

### 8.3. Windows: Hosts and DNS Client Cache

On a Windows service host:

~~~powershell
# Observe DNS resolvers and records, with appropriate permissions.
Get-DnsClientServerAddress

# DNS query in Windows DNS client context.
Resolve-DnsName -Name api.internal.example.test -Type A
Resolve-DnsName -Name api.internal.example.test -Type AAAA

# Windows DNS Client cache (version/permission dependent).
Get-DnsClientCache | Where-Object { $_.Entry -like '*api.internal.example.test*' }
~~~

The Windows DNS Client cache is **separate** from the JVM's `InetAddress` cache. Commands that flush the Windows resolver (such as `ipconfig /flushdns`) are **not a guaranteed way to clear the JVM cache** and also alter host state; do not use them as a first test on shared servers.

### 8.4. Split-Horizon and Search Suffixes

A hostname without a trailing dot or not fully qualified may be expanded by resolver search domains. For example, `api` on a laptop may become `api.corp.example.test`, whereas inside a Kubernetes Pod it becomes `api.shop.svc.cluster.local`. Different DNS responses are expected; record **the exact full name queried by the client** along with `search`/`ndots` configuration.

### 8.5. Do Not Conclude from a Single DNS Server

DNS views can differ by subnet, VPN, corporate resolver, cloud private zone, and record propagation. A successful `dig @resolver-A ...` does not prove **the resolver the JVM actually uses** has the record, or that the JVM's cache has expired. Inspect resolver selection, fallback, DNS forwarding, and individual queries/RCODEs at the exact point of failure.

## 9. Kubernetes: Same Namespace Does Not Imply Same DNS Context

When Java runs in Kubernetes, name resolution involves search suffixes, CoreDNS, and Pod egress policies. Record **the original name, source namespace, Pod UID/IP, DNS policy, address family, and actual resolver** before comparing JVM results against `dig`.

~~~text
Java app / WebClient in Pod web-7a (namespace shop)
        |
        +--- JDK InetAddress or framework DNS cache
        |
        v
Pod's /etc/hosts + /etc/resolv.conf
        |
        v
Cluster DNS / NodeLocal DNSCache (if deployed)
        |
        v
CoreDNS: Kubernetes Service records / forwarding / private zones
        |
        v
A/AAAA, NXDOMAIN, SERVFAIL, or timeout
~~~

### 9.1. Read-Only Commands from the Exact Pod

~~~bash
kubectl config current-context
kubectl -n shop get pod web-7a -o wide
kubectl -n shop get pod web-7a -o yaml

# Only if the app image has tools and exec is authorized:
kubectl -n shop exec web-7a -c app -- cat /etc/resolv.conf
kubectl -n shop exec web-7a -c app -- cat /etc/hosts

# If the hostname is Kubernetes Service "api" in shop:
kubectl -n shop get svc api -o wide
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
~~~

A `distroless` image lacking `cat` or a shell **does not indicate a DNS failure**. A new debug Pod has a different PodIP, node, labels, service account, and NetworkPolicy; it serves only as a control. If the exact network namespace is needed, use an ephemeral container **after approval**, keeping in mind an ephemeral container is still a different process/image/CA/proxy from the app.

### 9.2. `ndots` and Search Suffixes Change the DNS Query Sequence

A Pod may have:

~~~text
nameserver 10.96.0.10
search shop.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

This is an example only. With `ndots:5`, the resolver may try several suffix-appended names before querying the absolute name; an **NXDOMAIN for one candidate is not necessarily the final outcome**. The short name `api` in namespace `billing` differs from `api` in `shop`. Record the real FQDN when debugging.

### 9.3. CoreDNS Answering Correctly Still Does Not Prove the JVM Updated

If a Kubernetes Service was created just after the JVM's first lookup failed, CoreDNS may already return the new IP while the process's **negative cache** still throws `UnknownHostException`. If a DNS record just changed, **positive/stale cache** or pooled TCP connections may retain the old IP. Match exact hostname/JVM/timestamp before modifying CoreDNS without isolating the layer.

### 9.4. DNS Timeout vs DNS NXDOMAIN Point to Different Investigations

| Outcome | What to inspect |
| --- | --- |
| DNS query to resolver times out | Pod egress NetworkPolicy, CNI route, resolver health, UDP/TCP 53 |
| NXDOMAIN for the full name | Service/namespace, search, zone, and actual record |
| SERVFAIL | CoreDNS plugins/upstream resolver/authoritative service |
| A/AAAA returned yet app throws UnknownHost | JVM/framework negative cache, different resolver path, address family |
| A/AAAA right, TCP connect fails | Service endpoint/NetworkPolicy, route, listener, return path |

**NodeLocal DNSCache**, if installed, adds another caching tier. Do not assume every cluster runs it, and do not infer DNS did not happen merely because a pcap on `eth0` sees no UDP/53.

## 10. Java Probe Inside the JVM: Measure Lookups Instead of Only Watching `dig`

To observe JDK `InetAddress` caching behavior, run a small program inside an **authorized test JVM**. It invokes the same API repeatedly, recording UTC timestamps, latency, and addresses. Do not run it continuously on production and do not treat a fresh test JVM as having the old JVM's cache state.

### 10.1. `DnsProbe.java` Code

~~~java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.security.Security;
import java.time.Instant;
import java.util.Arrays;
import java.util.stream.Collectors;

public class DnsProbe {
    public static void main(String[] args) throws InterruptedException {
        String host = args.length > 0
                ? args[0] : "api.internal.example.test";

        System.out.println("java.version="
                + System.getProperty("java.version"));
        for (String key : new String[] {
                "networkaddress.cache.ttl",
                "networkaddress.cache.negative.ttl",
                "networkaddress.cache.stale.ttl"
        }) {
            System.out.println(key + " security="
                    + Security.getProperty(key)
                    + " system=" + System.getProperty(key));
        }

        // Total 6 lookups, 2 seconds apart.
        for (int attempt = 1; attempt <= 6; attempt++) {
            Instant now = Instant.now();
            long t0 = System.nanoTime();
            try {
                InetAddress[] all = InetAddress.getAllByName(host);
                String ips = Arrays.stream(all)
                        .map(InetAddress::getHostAddress)
                        .collect(Collectors.joining(","));

                System.out.printf(
                    "utc=%s try=%d OK ips=%s elapsedMs=%.2f%n",
                    now, attempt, ips,
                    (System.nanoTime() - t0) / 1_000_000.0
                );
            } catch (UnknownHostException e) {
                System.out.printf(
                    "utc=%s try=%d UNKNOWN_HOST %s elapsedMs=%.2f%n",
                    now, attempt, e.toString(),
                    (System.nanoTime() - t0) / 1_000_000.0
                );
            }

            if (attempt < 6) Thread.sleep(2_000);
        }
    }
}
~~~

`getHostAddress()` avoids triggering reverse DNS as `getCanonicalHostName()` might. The program **sends no TCP connect/HTTP requests**, so it only reports Java `InetAddress` lookups in the test JVM.

### 10.2. How to Run

~~~bash
# In a lab with a JDK:
javac DnsProbe.java
java DnsProbe api.internal.example.test

# With JDK 11+ source-file mode:
java DnsProbe.java api.internal.example.test
~~~

Do not write or compile code onto a production filesystem without approval. If executed in a debug container with a different JVM image/vendor than the app, explicitly state that the results are **control data only**.

### 10.3. Interpreting Results

| Observation | Hypothesis to test | Do not infer |
| --- | --- | --- |
| Try 1 UnknownHost, tries 2–5 fail very fast | Negative cache in JVM or another resolver | DNS is currently returning NXDOMAIN |
| Try 1 IP A, still A after DNS cutover | Positive/stale cache or recursive cache | JDK definitely has TTL=-1 |
| After an interval, result flips from A to B | Refresh took effect at some layer | Production app will also switch immediately |
| Security TTL is null | No explicit value in security map | TTL equals 0 |
| System TTL=0 while Security TTL is null | Possible misconfigured `-Dnetworkaddress.cache.ttl` | JVM does not cache |
| Slow lookup followed by UnknownHost | Resolver timeout/fallback or initial query | TCP timeout occurred |

To distinguish TTL=30 from TTL=-1, 6 lookups over 10 seconds are **insufficient**. Test across intervals longer than the TTL against a controlled lab resolver/test DNS.

### 10.4. Evidence-Based Negative Caching Experiment

In a lab: use a test hostname with no A/AAAA records; call `InetAddress.getAllByName` and record the error; create an A record; confirm the DNS resolver sees A; call again **inside the same JVM** before and after the negative TTL. If calls before TTL expiry generate no new DNS queries while calls after TTL succeed, the data supports negative caching. You must still rule out recursive/OS caches and record propagation lag.

## 11. DNS Success Differs from TCP, TLS, and HTTP Success

Separate into four individually observable steps:

~~~text
1. Resolve hostname -> IP?     UnknownHostException happens here
2. TCP connect IP:port?        ConnectException / SocketTimeoutException
3. TLS SNI/verify/ALPN?        SSLHandshakeException / TLS alert
4. HTTP/gRPC method?           HTTP 4xx/5xx, grpc-status, deadline
~~~

### 11.1. Java Code Separating DNS and TCP

~~~java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;
import java.io.IOException;
import java.util.Arrays;

public class DnsThenTcp {
    public static void main(String[] args) {
        String host = args.length > 0
                ? args[0] : "api.internal.example.test";
        int port = args.length > 1
                ? Integer.parseInt(args[1]) : 443;

        try {
            InetAddress[] ips = InetAddress.getAllByName(host);
            System.out.println("DNS_OK " + Arrays.toString(ips));

            // Single connect to first IP, 2-second timeout.
            InetAddress selected = ips[0];
            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress(selected, port), 2000);
                System.out.println("TCP_OK " + socket.getRemoteSocketAddress());
            }
        } catch (UnknownHostException e) {
            System.out.println("DNS_FAILED " + e);
        } catch (IOException e) {
            System.out.println("TCP_OR_IO_FAILED " + e);
        }
    }
}
~~~

Only one IP is attempted for a controlled measurement. Production clients may try multiple IPs, Happy Eyeballs, IPv6, proxies, or pooled connections. `TCP_OK` does not prove TLS/HTTP succeeds.

### 11.2. cURL Supplements Diagnostics But Does Not Equal a Java Client

~~~bash
# Authorized health endpoint only, bounded timing.
curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} connect=%{time_connect} total=%{time_total}\n' \
  https://api.internal.example.test/health

# Test a specific IP while preserving URL hostname for SNI/Host and TLS verify:
curl --resolve api.internal.example.test:443:10.80.2.20 \
  --connect-timeout 3 --max-time 8 -sS -o /dev/null \
  https://api.internal.example.test/health
~~~

`--resolve` only overrides cURL's DNS mapping for that hostname/port; it does not clear Java's cache or guarantee proxies/service meshes take the same path. Never use `curl -k` as evidence of healthy HTTPS.

### 11.3. Why Can `UnknownHostException` Appear Without Any SYN?

If the app stops after name lookup fails, it never sends a TCP SYN to the **destination hostname's IP** for that attempt. However, the process can still emit DNS queries, TCP connections to a proxy, or keep using old sockets for other requests. Therefore, **seeing no SYN to the backend does not prove a firewall blocked traffic** when the underlying error is name resolution.

## 12. IPv4/IPv6, A/AAAA, and Address Ordering

A hostname can return:

~~~text
api.internal.example.test:
  A      10.80.2.20
  AAAA   2001:db8:80::20
~~~

JDK `InetAddress.getAllByName` can return multiple addresses. Resolvers and clients vary in how they pick/try IPv4 vs IPv6. If AAAA is chosen without an IPv6 route, the failure usually occurs at **TCP connect**, not by default as `UnknownHostException`. If the resolver is restricted to one family and no matching address exists, the lookup may fail depending on implementation.

### 12.1. Two System Properties Often Confused with DNS TTL

- `java.net.preferIPv4Stack`: affects socket stack/family preference depending on JDK.
- `java.net.preferIPv6Addresses`: affects IPv6 address ordering preference depending on implementation.

They **do not control cache TTL**. Do not toggle them in production before recording actual A/AAAA records, client-selected remote IP, source route, and NetworkPolicy.

### 12.2. Happy Eyeballs Is Not Uniform Across Java Libraries

Browsers/cURL, JDK HTTP clients, Netty, and gRPC can differ in ordering/racing/fallback. Do not use a browser succeeding over IPv4 to claim a Java client preferring AAAA must also work. Record **client, version, and selected address family** for every test.

## 13. Frameworks and Caches Outside `InetAddress`

| Java stack | What to verify | Limitation of changing `networkaddress.cache.ttl` |
| --- | --- | --- |
| Direct `InetAddress` | JDK security properties, runtime | OS/recursive caches still apply |
| JDK `HttpClient` | JDK resolver behavior, HTTP pool | Pooled sockets can outlive TTL |
| Spring `RestTemplate` | `ClientHttpRequestFactory` and underlying HTTP client | Resolver unknown until factory is inspected |
| Spring `WebClient` | `ClientHttpConnector` (typically Reactor Netty) | Netty resolver can have its own cache |
| Reactor Netty | Async DNS resolver, TTL, retries, address order | Does not go through JDK `InetAddress` by default |
| Apache HttpClient | DNS resolver strategy, routes, connection pool | Pool can hold stale remote endpoints |
| OkHttp | Custom/default `Dns` and pool | Custom resolver has its own logic |
| gRPC Java | Name resolver, channel LB/backoff, and pooled transports | gRPC UNAVAILABLE has many causes |
| HTTP proxy/sidecar | Which side resolves hostname, proxy DNS | Java may only resolve the proxy hostname |

### 13.1. `WebClientRequestException` Alone Does Not Identify the Cache

In Spring WebClient, `WebClientRequestException` can wrap `UnknownHostException` from Netty's resolver. Inspect the **nested cause/stack trace** and Reactor Netty version/config to know which cache is involved. A properly set JDK property may still **not change Netty's DNS cache**.

### 13.2. Pooled TCP Connections Outlive DNS Cutovers

DNS API returns the new IP B, yet the app keeps sending requests over an existing HTTP/2 socket to IP A. This can be **pool lifecycle**, not a broken DNS cache. Observe the remote socket IP, connection age, and DNS lookup time. Do not flush the whole pool or restart the app before distinguishing the two causes.

### 13.3. Two Resolution Paths Inside One JVM

One module uses `InetAddress`, while another uses an asynchronous DNS provider. Two callers inside the same JVM can get different results during a record change. Do not label every library resolver/cache as "the shared JVM cache" without verifying the caller.

### 13.4. When the Error Is the Proxy's Hostname

Some Java clients use `http.proxyHost` or proxy URL/env vars; the hostname causing `UnknownHostException` may belong to the proxy. Record the actual exception hostname, target API, and proxy config—do not inspect only the API's DNS.

## 14. Observing Production JVMs: Limits and Permissions

When identifying which Java binary the live process uses, record Pod/VM, PID, start time, and image/JDK vendor/version. `java -version` in a debug shell may differ from the process binary. Where JDK tools and permissions permit:

~~~bash
# Example: replace 1234 with actual PID in the exact process namespace.
jcmd 1234 VM.command_line

# JVM SYSTEM properties, NOT all SECURITY properties:
jcmd 1234 VM.system_properties
~~~

**Warning:** output can expose secrets, proxy URLs, and credentials. Never dump full output into public tickets. Attach may be disallowed in containers or require special privileges; do not bypass policies.

### 14.1. There Is No Portable Public API to Flush the Entire `InetAddress` Cache

Using reflection on private fields, calling `sun.net.*` internals, or deploying an agent solely to clear caches is not recommended. Those techniques depend on JVM version and can destabilize the system. Restarting the process clears caches but also alters connection pools and runtime state; **it does not prove cache was the root cause** and is a change requiring approval.

### 14.2. JFR/Tracing Only When Actually Present

If the JVM/runtime/tracing agent provides lookup metrics, DNS resolver events, or socket telemetry, use them within authorized scope. Do not assume a specific JFR event exists and is enabled in every JDK. Turning on new profiling/logging incurs overhead and privacy risks.

### 14.3. Strong Control Rule

To attribute an issue to negative caching, look for the evidence pair **failed lookup first → DNS record valid → same JVM still fails within the cache window**. For positive caching, look for **old IP resolved in the same process** while external resolvers return the new one, while ruling out framework caches or pooled connections.

## 15. DNS Packet Captures: What They Show and What They Miss

When authorized:

~~~bash
# Bounded capture: 10 seconds or 100 packets; header-only.
sudo timeout -s INT 10 tcpdump -ni eth0 \
  -c 100 -s 128 \
  '(udp port 53 or tcp port 53)'
~~~

Look at the DNS question (name, A/AAAA), RCODE, query/response timestamps, resolver IP, and retransmissions. **Do not read an NXDOMAIN on a search candidate as the final result.** If timing out, check egress policy, route/replies, and resolver-side logs.

### 15.1. Absence of DNS Packets Does Not Prove JVM Caching

It could be a JVM/framework cache hit, OS cache, `/etc/hosts`, DNS over loopback/NodeLocal DNSCache, DoT/DoH/proxy, request using a pooled socket, wrong interface, or capture drops. Record capture interface/filter/timestamp/drop stats before concluding. Never spin up a privileged debug Pod or run unbounded full-payload captures just to "see DNS".

### 15.2. Capture Shows DNS Requests While JVM Still Fails

Check whether the **hostname and query type** are right, whether responses arrive on time, status NXDOMAIN/SERVFAIL/REFUSED, retries, UDP/TCP fallback, and client deadlines. An answer arriving after the deadline cannot save the original request.

## 16. Ten-Step Analysis Workflow

### Step 1 — Establish the Real Symptom

Collect the exception/cause chain, hostname, URI, UTC timestamp, caller framework, Java version/vendor, Pod/VM/PID, and rollout history. Record error rate and affected replicas.

### Step 2 — Identify the Active Resolver

Distinguish `InetAddress`, Netty/gRPC/custom DNS, or HTTP proxy. Do not alter JDK TTL for a different resolver without evidence.

### Step 3 — Verify DNS Context at the Source

Inspect hosts/`resolv.conf`/search/`ndots`, DNS policy/CoreDNS, A/AAAA, Windows/Linux caches, and NetworkPolicy. Compare exact FQDN/query.

### Step 4 — Collect Three Results in the Same Window

Compare lookup in the actual Java client/JVM, OS `getent`/`Resolve-DnsName`, and DNS `dig`; document which layer each result represents.

### Step 5 — Inspect Security Properties

Record positive/negative/stale TTL, `Security.getProperty`, security file overrides, and whether `-Dnetworkaddress.cache.ttl` was misconfigured. Record the JDK build.

### Step 6 — Construct the Cache Timeline

If the DNS record appeared after the failure, prioritize the negative-caching hypothesis. If the IP cut over yet the app still uses the old IP, examine positive/stale caching and connection pooling.

### Step 7 — Separate DNS from TCP/TLS/HTTP

If DNS is OK, inspect TCP remote IP/port, TLS/SNI/cert, and application status separately; do not edit DNS for TCP timeouts.

### Step 8 — Verify Using Low-Impact Telemetry

Use lookup metrics, DNS logs/counters, short packet captures on the right interface, and flow logs if available; note clock skew, sampling, and capture loss.

### Step 9 — Create a Safe Control Test

A fresh JVM with the same image/config has an empty cache; run it in lab/canary and record differences from the production JVM. Do not change DNS records or restart all replicas for a "quick test".

### Step 10 — Conclude and Apply Controlled Changes

Report **Observed / Configured / Hypothesis** with falsifiability; any changes to TTL, resolver, CoreDNS, negative cache, HTTP connection pool, or rollout require owner/approval/baseline/canary/rollback.

## 17. Eighteen Diagnostic Scenarios With Solutions

### Scenario A — Hostname Typo Mistaken for DNS Outage

**Facts:** Java logs `UnknownHostException: api.interal.example.test`. Ops runs `dig api.internal.example.test` and sees a valid A record.

**Analysis:** The two hostnames **differ**: `interal` vs `internal`. Compare exact exception hostname, URI config, and records at the actual resolver. Do not alter CoreDNS/cache TTL to fix a typo.

### Scenario B — Short Name from Another Kubernetes Namespace

**Facts:** Pod `shop/web` resolves `api`, while Pod `billing/worker` throws `UnknownHostException`. Service `api` is in namespace `shop`.

**Analysis:** Search suffixes differ by namespace. From `billing`, use the proper FQDN `api.shop.svc.cluster.local` and compare `resolv.conf`; do not assume global CoreDNS is broken when only a short name lacks scope.

### Scenario C — Negative Cache Right After Service Creation

**Facts:** The Service did not exist at 02:10:00; the JVM looked it up at startup and threw `UnknownHostException`. The Service was created at 02:10:02; `dig` returned the ClusterIP at 02:10:03, yet the JVM continued failing briefly.

**Analysis:** Consistent with JVM (or client resolver) **negative caching**, but effective TTL/stack must be verified. Measure the same JVM before/after TTL, recording query count and timestamps. Do not restart the Deployment before low-impact observation.

### Scenario D — App Restart Clears `UnknownHostException`

**Facts:** Restarting one replica fixed DNS in that replica. Other replicas keep failing.

**Analysis:** Restart clears in-process cache/runtime state **and** can also change Pod node, resolver, HTTP pool, client instance, or JDK args. It supports a process-local state issue but does not isolate negative caching by itself. Compare effective resolver, JVM version, security file, Pod DNS config, and initial failure timestamp.

### Scenario E — Stale IP After DNS Cutover

**Facts:** Authoritative DNS changed IP A=`10.80.2.20` to B=`10.80.2.30`. Shell `dig` shows B, while the Java process still gets A from `InetAddress` lookups.

**Analysis:** Positive JVM cache, stale policy, or resolver/OS cache are primary hypotheses. Verify `Security.getProperty` and cache timing for the running JDK; measure lookups in the same JVM. If only sockets still use A, inspect the pool first.

### Scenario F — Stale Cache Masks a DNS SERVFAIL Outage

**Facts:** Positive TTL=30s, stale TTL enabled on a supporting JDK; DNS refresh temporarily returns SERVFAIL, yet the app still uses the old IP for a while.

**Analysis:** Stale caching may be retaining the positive entry per policy, preserving availability if the old IP still serves. Do not claim DNS is healthy just because the app runs, and do not assume stale entries last forever; compare JDK/version/TTL and refresh logs.

### Scenario G — JDK TTL Set, Yet Reactor Netty Still Caches DNS Differently

**Facts:** Spring WebClient uses Reactor Netty; an operator added security property `networkaddress.cache.ttl=0`, yet some names are still cached per Netty behavior.

**Analysis:** The client may use its own asynchronous resolver/cache. Read the cause chain, Reactor Netty DNS config/metrics, and client connector. Do not conclude Java "ignored" the security property when the caller does not use `InetAddress` cache.

### Scenario H — OS Resolver Sees New IP, JVM Gets Old Error

**Facts:** `getent hosts api.internal.example.test` and `dig` succeed; production JVM immediately repeats `UnknownHostException`.

**Analysis:** Suspect negative caching or a separate resolver path inside the JVM/framework. Determine exact hostname, version, and query origin; `getent`/`dig` success **does not rule out** in-process caching.

### Scenario I — CoreDNS Returns SERVFAIL, Yet Logs Show Only `UnknownHostException`

**Facts:** JVM throws `UnknownHostException`; resolver logs show SERVFAIL for the exact hostname/time, not NXDOMAIN.

**Analysis:** Failure to resolve a name does not mean the name "does not exist". Investigate CoreDNS upstream/forwarding, private zones, and DNS transport. Do not change the Service name or authoritative record when the actual event is SERVFAIL.

### Scenario J — DNS Egress Policy Blocks UDP/TCP 53

**Facts:** Pod `web` has an egress-isolating NetworkPolicy; traffic to the cluster resolver is disallowed and DNS queries time out. A debug Pod with different labels resolves fine.

**Analysis:** Another Pod working does not prove `web` is permitted. Compare policy labels, resolver IP, and DNS flows from the exact Pod. Request a minimal rule change through the owner; do not delete policies to test.

### Scenario K — `/etc/hosts` Overrides DNS

**Facts:** `dig` returns `10.80.2.30`; `getent` and Java return `10.80.2.20`. The container has an `/etc/hosts` entry for that hostname.

**Analysis:** OS hosts/NSS and Java's resolver path can honor hosts overrides; `dig` only queries DNS. Check Pod spec `hostAliases` and the hosts file; do not conclude `InetAddress` TTL=-1 before checking hosts precedence.

### Scenario L — AAAA Exists, But IPv6 Path Does Not Work

**Facts:** DNS A/AAAA are valid; the Java app prefers IPv6 destination `2001:db8:80::20`, but there is no IPv6 route. Browsers automatically fall back to IPv4.

**Analysis:** This may be an IPv6 TCP/connect issue rather than `UnknownHostException`. Inspect the actual selected IP, IPv6 source route, client fallback behavior, and family preference flags; do not set JDK IPv4-only globally.

### Scenario M — HTTP/2 Connection Pool Still Uses Old Backend IP

**Facts:** Every `DnsProbe` run in a test JVM returns new IP B, yet production HTTP/2 requests still go to IP A.

**Analysis:** A pooled TCP connection to A may still be reused. Observe the remote socket IP/connection age and HTTP client pool; do not conclude JDK caching is broken from the destination of a pre-existing connection.

### Scenario N — `UnknownHostException` Belongs to Proxy Hostname

**Facts:** API target DNS is healthy. The stack trace names `proxy.corp.example.test` rather than `api.internal.example.test`.

**Analysis:** The app uses an outbound HTTP proxy; lookup failed on **the proxy**. Check effective proxy config/`NO_PROXY` and the proxy's DNS—do not alter the API Service record. Proxy hostnames may also come from environment/SDK configuration.

### Scenario O — Misplaced `-Dnetworkaddress.cache.ttl=0`

**Facts:** JVM command line has `-Dnetworkaddress.cache.ttl=0`. `System.getProperty` prints `0` and `Security.getProperty` prints `null`; operators thought caching was disabled.

**Analysis:** That is a **system property** in the wrong store; Java `InetAddress` cache TTL is a **security property**. Use a security override file or standard mechanism via an approved deployment and measure effective runtime behavior. Do not rely on internal `sun.net.*` as a portable solution.

### Scenario P — TLS Certificate Failure Mislabeled as DNS

**Facts:** The app resolved the IP and TCP connect succeeded; then `SSLHandshakeException: No subject alternative DNS name matching ...` occurred.

**Analysis:** Failure happened **after DNS**, at TLS hostname verification. Do not reduce DNS TTL or restart CoreDNS. Check SNI, certificate SAN, trust store, gateway TLS routing, and proxy config.

### Scenario Q — Only One Replica Fails

**Facts:** Three replicas share the same image/Service; replica `web-7a` throws `UnknownHostException`, while `web-7b` and `web-7c` resolve normally.

**Analysis:** Compare start time, first DNS lookup, node/Pod `resolv.conf`, NetworkPolicy labels, resolver instance, JDK args, and client framework. Process-local negative caching is possible, as is a node-specific DNS issue; do not change the global resolver before ruling alternatives out.

### Scenario R — PCAP Shows No DNS Queries, Investigator Concludes JVM Cache

**Facts:** `tcpdump` on Pod `eth0` sees no UDP/53 while the app throws `UnknownHostException`; inside the Pod, resolution goes through a local stub or Netty custom DoH.

**Analysis:** Capturing on the wrong interface/protocol or caching at another layer can both explain it. Check actual resolver path, DoT/DoH/proxy, local loopback, capture drops, and exception timestamps. **Seeing no packets at one point does not prove in-JVM caching.**

## 18. Twenty Self-Assessment Exercises With Answers

### Exercise 1 — Does `UnknownHostException` Mean NXDOMAIN?

The JVM throws `UnknownHostException`. Is it certain authoritative DNS returned NXDOMAIN?

**Answer:** No. It could be a misspelled name, DNS timeout/SERVFAIL, resolver failure, search path, negative cache, or custom resolver. Check the DNS question/RCODE and cause chain.

### Exercise 2 — Positive TTL 0

What does `networkaddress.cache.ttl=0` in security config mean?

**Answer:** Do not store positive results for subsequent lookups in the `InetAddress` cache mechanism applying that policy. It does not disable OS/recursive/framework DNS caches or HTTP connection pooling.

### Exercise 3 — Positive TTL `-1`

What does `networkaddress.cache.ttl=-1` mean?

**Answer:** Cache successful results permanently / do not expire automatically by TTL; carries the risk of sticking to stale IPs if records change. Do not assume every JDK defaults to this setting.

### Exercise 4 — Default Negative TTL

What default negative TTL does modern JDK documentation commonly cite?

**Answer:** Roughly 10 seconds in Oracle/JDK docs; always verify exact runtime/security configuration when attributing production causes.

### Exercise 5 — Negative TTL 0

If you set `networkaddress.cache.negative.ttl=0`, is it guaranteed to reduce DNS errors?

**Answer:** No. It disables negative caching at the applicable JVM layer, which can increase DNS query volume during outages and does not fix the underlying resolver/NXDOMAIN.

### Exercise 6 — When Is Stale TTL Used?

On a stale-supporting JDK: positive TTL expires, refresh fails, stale entry is still valid. What can the JVM use?

**Answer:** It can use the old positive IP per stale policy—never a negative result as an IP. Stale caching trades availability against stale IPs.

### Exercise 7 — Is `-Dnetworkaddress.cache.ttl=30` Valid?

Is `java -Dnetworkaddress.cache.ttl=30 -jar app.jar` the standard way to set the Java security TTL?

**Answer:** No. Cache TTL is a security property; use security config/overrides or verified properly-timed `Security.setProperty` mechanisms, not system properties.

### Exercise 8 — `java.security.properties`

What is the role of `-Djava.security.properties=/opt/dns.security`?

**Answer:** Specifies a supplementary security properties file at startup, unlike `-Dnetworkaddress.cache.ttl`. The file must be managed with proper permissions; production rollout is a change.

### Exercise 9 — Double Equals

Why shouldn't you blindly use `-Djava.security.properties==/opt/dns.security`?

**Answer:** The double-equals form can replace the **entire master security properties file**, affecting other security settings; unnecessary just to adjust DNS TTL.

### Exercise 10 — `Security.getProperty` Returns `null`

`Security.getProperty("networkaddress.cache.ttl")` returns `null`. Does the JVM have TTL=0?

**Answer:** No. `null` simply means no explicit property was set; the JDK still applies an implementation-dependent default.

### Exercise 11 — `dig` OK, JVM Still Fails

`dig api.internal.example.test` returns A, while production JVM throws `UnknownHostException`. Can you conclude JVM DNS is healthy?

**Answer:** Not yet. `dig` bypasses the JVM cache and may hit a different resolver/view. Measure inside the JVM or the same client resolver.

### Exercise 12 — Fresh JVM vs Old JVM Differ

A fresh JVM resolves while the old JVM fails. Is it definitely negative cache?

**Answer:** Not yet. DNS/OS config, JDK args, framework resolver, connection pool, node, or proxy could differ. Negative cache is a hypothesis requiring a control timeline.

### Exercise 13 — Connection Pool and TTL

DNS now returns IP B; HTTP client still uses a TCP connection to IP A. Must JVM positive TTL still be unexpired?

**Answer:** No. A previously opened pooled socket can keep using A without re-resolving.

### Exercise 14 — Netty and JDK Cache

Spring WebClient uses Netty's own DNS resolver. Does changing JDK `networkaddress.cache.ttl` guarantee Netty's cache changes?

**Answer:** No. Inspect Reactor Netty resolver config/version, TTL, and actual client connector.

### Exercise 15 — No DNS Packets Seen

App gets `UnknownHostException`; `eth0` pcap sees no UDP/53. Does that prove JVM negative caching?

**Answer:** No. Could be OS cache, `/etc/hosts`, loopback, DoH/DoT, custom resolver, DNS over TCP/53, wrong interface, or capture drops.

### Exercise 16 — Kubernetes Short Name

A Pod in `billing` calls `api`, while the Service is in `shop`. Which name should be tested?

**Answer:** `api.shop.svc.cluster.local` matching the actual cluster domain; inspect `resolv.conf` and `search`/`ndots` on the exact source Pod.

### Exercise 17 — NXDOMAIN on a Search Suffix

PCAP shows NXDOMAIN for `api.shop.svc.cluster.local`, while another query for the absolute name returns an IP. Can you conclude the overall lookup failed?

**Answer:** No. The resolver may try multiple candidates; correlate the sequence, final answer, and caller behavior.

### Exercise 18 — IPv6 Connection Fails

DNS A/AAAA succeeds; Java client picks AAAA without an IPv6 route. Is this definitely a DNS `UnknownHostException`?

**Answer:** No. Lookup succeeded; the failure may be in connect/routing/timeout. Check selected remote IP and client fallback.

### Exercise 19 — `SSLHandshakeException`

Hostname resolved and TCP established, but TLS certificate SAN does not match. Should you adjust DNS TTL?

**Answer:** Not yet. This is a TLS identity/hostname/SNI failure during handshake; check server certificate and endpoint routing.

### Exercise 20 — Choosing the Next Step

One replica throws `UnknownHostException` repeatedly while others are healthy. An operator suggests restarting all Pods and disabling CoreDNS cache. What is the appropriate approach?

**Answer:** Collect stack traces/timestamps, identify JVM/framework resolver, compare security properties, Pod DNS config/node, and JVM lookups against DNS/OS in the same window, and build a negative/positive cache timeline. Make config changes or canary restarts only with owner, approval, baseline, and rollback.

## 19. Comprehensive Lab: Domain Has a Record Yet One JVM Still Throws `UnknownHostException`

Suppose a system runs three Java replicas in namespace `shop`. Service `payments.shop.svc.cluster.local` is created at 02:10:05 UTC, yet replica `web-7a` still reports `UnknownHostException` for a few seconds. Illustrative records:

~~~text
02:10:00.050Z  web-7a first lookup payments.shop.svc.cluster.local
                 -> UnknownHostException

02:10:05.000Z  Kubernetes Service payments created
                 ClusterIP 10.96.40.25

02:10:06.010Z  query from a toolbox Pod -> A 10.96.40.25

02:10:07.150Z  web-7a request -> UnknownHostException

02:10:11.200Z  web-7a request -> resolves 10.96.40.25; TCP connect OK

02:10:12.000Z  web-7b first lookup -> 10.96.40.25; HTTP 200
~~~

### 19.1. Reading the Timeline Without Jumping to Cache TTL

| Evidence | Observation | What it proves | What it does NOT prove |
| --- | --- | --- | --- |
| O1 | `web-7a` UHE before Service creation | Java could not determine an address in that request | Which DNS RCODE was returned |
| C1 | Service ClusterIP created | Kubernetes control-plane object existed at 02:10:05 | That CoreDNS on every node synced |
| O2 | Toolbox Pod DNS returned A at 02:10:06 | Toolbox's resolver path had the address | That `web-7a`'s JVM ran a new lookup |
| O3 | `web-7a` UHE at 02:10:07 | Same instance still failed to resolve | That positive/negative cache is definitely the cause |
| O4 | `web-7a` succeeded at 02:10:11 | JVM/client recovered within this window | Exact TTL or number of DNS queries |
| O5 | `web-7b` succeeded from the start | Another replica had a working path | That `web-7a` shares the same resolver/cache/pod context |

Hypothesis **H1:** JDK negative cache (e.g., ~10-second TTL) cached the initial failure.

Hypothesis **H2:** Reactor Netty/custom client cached the failure with its own TTL/backoff.

Hypothesis **H3:** `web-7a`'s Pod/node resolver updated later than the toolbox, or queried using a different search suffix.

All three fit parts of the timeline. More data is required to distinguish them.

### 19.2. Least-Invasive Checks in Order

1. Capture the **full cause chain** from `web-7a` in the error window; identify `InetAddress` vs `io.netty.resolver.dns` and the exact hostname.
2. Record `web-7a`'s **Pod UID/node, container image/JDK vendor/version, DNS policy, and `resolv.conf`**.
3. Collect **effective security TTL** or custom resolver parameters from existing config/metrics, distinguishing `System.getProperty` from `Security.getProperty`.
4. Inspect queries/RCODEs in CoreDNS/NodeLocal logs if available and authorized; read logs on the **actual resolver path**, not just a toolbox Pod.
5. If behavior testing is needed, use **a test JVM in lab/canary** with the same JDK/config; test a dedicated test hostname so production DNS is untouched.
6. Compare recovery time against the TTL/negative cache window and event propagation; note potential clock skew across sources.
7. Only with evidence, propose rolling out security/Netty DNS TTL/retry policy on **one canary**, monitoring DNS QPS, UHE rate, connection failures, and load.

### 19.3. A Testable Conclusion

> Within the 02:10–02:11 UTC window, `web-7a` experienced an initial `UnknownHostException` before Service `payments` existed; after Service creation, a DNS query from a toolbox returned the IP, yet `web-7a` continued failing for several seconds before recovering. This is **consistent with negative caching or differing resolver propagation across sources**, though which cache cannot yet be determined due to missing DNS query logs/client cause chain. Next step is identifying `web-7a`'s resolver and correlating negative TTL/runtime logs; do not restart all Pods or disable CoreDNS caching yet.

### 19.4. What If Evidence Shows the Opposite?

If `web-7a` queried DNS after Service creation and CoreDNS returned **SERVFAIL** each time, JVM negative caching may be a **consequence**, while the immediate root cause is upstream DNS/CoreDNS. If Java resolved the right IP and then timed out on TCP connect, pivot to **network path/backend** instead of tuning TTL. If a custom Netty resolver failed while an `InetAddress` probe succeeded, investigate **Netty config/cache**, not JDK TTL.

## 20. `UnknownHostException` Investigation Report Template

~~~text
Incident ID / collector / UTC:
Symptom and verbatim error (redacted full exception cause chain):
Actual hostname/URI/port from app, HTTP proxy if any:
Source service/instance/Pod UID/node/namespace:
JDK vendor, java.version, runtime image digest, process start time:
Client library and version (JDK HttpClient/Netty/OkHttp/gRPC...):
Resolver implementation used by the client:
JVM Security.getProperty positive/negative/stale TTL:
JVM System.getProperty and relevant -D flags:
java.security file and java.security.properties override:
Stale cache support for JDK/version:
First lookup success/failure inside the same JVM:
Intervals of failures/refresh/recovery:
Exact DNS hostname, A/AAAA/query type, search/ndots:
Pod/host /etc/resolv.conf, /etc/hosts, NSS/Windows DNS cache:
Actual resolver IP, CoreDNS/NodeLocal/recursive upstream:
DNS RCODE (NXDOMAIN/NODATA/SERVFAIL/REFUSED/timeout):
Query timestamps, DNS TTL at resolver if known:
getent / dig / Java probe results (record exact layer for each):
Differences between source Pod and control debug Pod:
Actual selected IPv4/IPv6 remote IP and TCP socket state:
HTTP/TLS/gRPC client, proxy/sidecar, connection pool lifetime:
DNS logs/metrics, packet capture point/filter/drops if any:
Application and backend logs, retry/backoff/deadline:
Observed O1/O2/O3 with source and timestamp:
Configured C1/C2 with source and timestamp:
Hypothesis H1/H2, supporting and falsifying evidence:
Limitations: missing in-process lookup, cache state, DNS logs?:
Least-invasive next measurement:
If changing TTL/retry/resolver: owner, approval, canary, rollback:
Scoped conclusion, confidence level, and unknowns:
~~~

### 20.1. Confidence Tagging

- **O — Observed:** actual records collected at the right source/time, e.g., JVM `UnknownHostException` log or DNS SERVFAIL response with query name.
- **C — Configured:** declared security property files, DNSPolicy, CoreDNS config, Service DNS name, connection pool settings. Configuration may not yet be loaded/applied by the JVM.
- **H — Hypothesis:** suspected negative cache, stale cache, framework cache, DNS propagation delay, or proxy hostname failure.

**Never promote H to O** simply because a restart cleared symptoms. Never claim "JVM caches DNS for 30 seconds" without verifying the JDK version/default/explicit config.

### 20.2. Timestamps That Must Be Recorded Clearly

Distinguish **request start**, **actual lookup**, **DNS query/response**, **TTL when record was observed**, **DNS update time**, **JVM recovery**, and **HTTP/TCP connection reuse**. Log ingestion can lag; timestamps across nodes have clock skew. Record error margins rather than demanding artificial millisecond precision.

## 21. Cache TTL Design and Safe Operations

### 21.1. Trade-Off Between Recovery Time and DNS Queries

| Config / cache behavior | Potential benefit | Risks to consider |
| --- | --- | --- |
| Short positive TTL | Picks up new backend IPs faster on new lookups | Increases DNS query load / cache misses |
| Long positive TTL | Reduces lookup overhead for stable endpoints | Sticks to changed IPs longer; depends on pool lifetime |
| Short negative TTL | Faster recovery once a name/record is fixed | Can amplify query storms during DNS incidents |
| Long negative TTL | Reduces repeated failed lookups during real DNS outages | Prolongs `UnknownHostException` after DNS recovers |
| Stale caching enabled | Can retain working addresses during transient resolver errors | Sends traffic to old/reclaimed IPs if backend changes |
| Long HTTP pool lifetime | Saves TCP/TLS handshakes | Keeps hitting old endpoint IPs after DNS cutover |
| Aggressive retries | Can rescue brief random failures | Amplifies DNS/load, latency, and backend pressure |

No single TTL set fits every service. Consider **authoritative DNS TTL, expected failover, recursive cache behavior, frontend/LB design, traffic rate, client retry budget, and IP reuse safety**.

### 21.2. Per-Environment Configuration Rather Than Arbitrary Global JDK Edits

If an organization runs many Java services with varying DNS needs, editing `$JAVA_HOME/conf/security/java.security` host- or image-wide can impact numerous workloads. Consider **per-JVM scoped configuration via a supplementary security file** or supported framework resolver config under version control. Do not edit master security files in production or use non-portable Java internal flags.

### 21.3. Canary Experiments With Measurable Questions

For example, when tuning **negative TTL** from a high value to a lower one: record baseline UHE rate, DNS query rate, resolver CPU/latency, startup success, and time-to-recovery. Roll out one canary—do not simultaneously change positive TTL, stale TTL, and retry policy, which prevents knowing which change worked.

### 21.4. Security Notes

DNS cache is not a firewall; lowering TTL does not fix peer certificate, hostname verification, policy, or DNS poisoning errors. Never bypass TLS verification just because DNS records changed. DNS query names, proxy URLs, JVM command-line flags, and certificate details can reveal internal topology; restrict access to logs/pcaps and redact tokens, passwords, and private endpoints in reports.

### 21.5. Do Not Create a DNS Query Storm to "Force Cache Refresh"

Running loops of thousands of queries/sec does not force JVM cache expiration and can trigger an additional DNS outage. Test with **few requests, explicit timeouts, and known timestamps**, optionally choosing a dedicated lab hostname to observe TTL.

## 22. Pre-Conclusion Checklist for Java DNS Errors

- [ ] Captured verbatim `UnknownHostException` and nested cause chain.
- [ ] Identified exact hostname/URI and did not confuse URL with hostname.
- [ ] Determined whether exception occurred in `InetAddress`, Netty/custom DNS, or HTTP proxy.
- [ ] Recorded JDK vendor, version, image, Pod/VM/PID, and start time.
- [ ] Verified Service has A/AAAA and correct name/namespace/search suffix.
- [ ] Did not label every `UnknownHostException` as authoritative NXDOMAIN.
- [ ] Distinguished NXDOMAIN, NOERROR/NODATA, SERVFAIL, REFUSED, and timeout.
- [ ] Read `/etc/hosts`, NSS/`resolv.conf`, or Windows DNS Client context at the exact source.
- [ ] Did not treat `dig` success as proof JVM cache refreshed.
- [ ] Distinguished JVM positive/negative/stale cache from OS/recursive caches.
- [ ] Recognized `networkaddress.cache.ttl` is a Java security property.
- [ ] Recognized `networkaddress.cache.negative.ttl` governs failed lookup caching in `InetAddress`.
- [ ] Did not set TTL via `-Dnetworkaddress.cache.ttl` assuming it took effect.
- [ ] Distinguished `System.getProperty` from `Security.getProperty`.
- [ ] Did not infer `Security.getProperty=null` means TTL=0.
- [ ] Checked `stale.ttl` only when supported by JDK/runtime.
- [ ] Did not use double-equals `java.security.properties==` solely to adjust DNS.
- [ ] Did not use `sun.net.inetaddr.ttl` as a standard portable API.
- [ ] Inspected framework resolvers and HTTP connection pools separately.
- [ ] Recorded DNS query/response timestamps and actual resolver path.
- [ ] Distinguished debug Pods with different labels/NetworkPolicy from the source Pod.
- [ ] Did not treat absence of DNS packets on one NIC as proof of JVM caching.
- [ ] Checked capture filter/interface/collector drops when using pcap.
- [ ] Determined IPv4/IPv6 address family and actual remote socket IP.
- [ ] Did not confuse successful DNS lookup with TCP/TLS/HTTP success.
- [ ] Did not restart all replicas or flush OS caches without evidence.
- [ ] Did not edit authoritative DNS/CoreDNS merely to test a hypothesis.
- [ ] Used bounded probes in lab/canary, avoiding DNS query storms.
- [ ] Did not paste JVM command lines containing credentials into public tickets.
- [ ] Distinguished observed/configured/hypothesis and stated unknowns.
- [ ] All changes to TTL/resolver/pool/retry have owner, approval, baseline, and rollback.

## 23. Conclusion and References

**Lesson takeaway:** `UnknownHostException` indicates **a Java client failed to obtain a valid IP address for a hostname at that time along its own resolver path**; it does not automatically prove authoritative DNS returned NXDOMAIN. Results **from `InetAddress`** can be governed by positive caching, negative caching, or—on supporting JDKs—stale caching. Caches in the OS/recursive DNS/Netty and HTTP connection pools can produce different observations across shell tools, fresh JVMs, and live production processes. Distinguishing `Security.getProperty` from `System.getProperty`, recording exact **JDK version, hostname, resolver, timestamps, and selected IP**, and checking DNS lookups separately from TCP/TLS/HTTP layer by layer enables root-cause isolation **without guessing configuration changes**.

### 23.1. Official References

The following resources are helpful when verifying the **Java version** and applicable caching policies, as configuration and stale/resolver provider support evolve across JDKs:

1. **Java SE 25 — InetAddress API, caching:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html
2. **Java SE 25 — Networking Properties, Address Cache:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/doc-files/net-properties.html
3. **Java SE 25 — Security Properties File:** https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html
4. **Java SE 25 — UnknownHostException API:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/UnknownHostException.html
5. **Java SE 25 — InetAddressResolverProvider SPI:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html

These links reflect one **reference version**. When working with JDK 8/11/17/21 or other distributions, consult the matching documentation version and verify the effective runtime before changing TTL.

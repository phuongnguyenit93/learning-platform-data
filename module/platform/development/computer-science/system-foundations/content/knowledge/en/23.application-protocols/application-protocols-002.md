# DNS Caching, TTL, Negative Records, and Name Update Latency

When a user visits www.example.com, the computer needs to find the corresponding IP address to establish a connection. Querying DNS servers on every visit would add latency and load to the domain name system. Therefore, DNS resolvers and certain client-side components store answers in a **DNS cache** for reuse over a period of time.

How long an answer is allowed to stay in cache is typically governed by **TTL** (*Time To Live*). TTL directly affects how long an old address may continue to be returned after a record is changed on the authoritative DNS. DNS can also cache negative answers such as NXDOMAIN or NODATA; this mechanism is commonly called **negative caching**.

This lesson belongs to the **Application Protocols** chapter in the computer science system foundations track. Learners will understand how DNS caching operates across multiple layers, distinguish positive records from negative answers, calculate remaining TTL, and explain why DNS updates do not take effect simultaneously everywhere.

## 1. How does DNS resolve domain names?

DNS (*Domain Name System*) is a distributed system that maps domain names and service names to the information applications need to connect. For an A query, the goal is to find the IPv4 address of the queried name; an AAAA query looks up the IPv6 address.

An application typically invokes the resolver on the local machine via system libraries or network configuration. A *recursive resolver* is responsible for finding the answer by checking its cache or querying other DNS servers. When the cache does not yet hold a suitable answer, the resolver may query in sequence:

1. **Root name server:** directs the resolver to the servers managing the top-level domain, such as .com.
2. **TLD name server:** directs the resolver to the authoritative servers for the domain, such as example.com.
3. **Authoritative name server:** provides the official DNS data for that domain zone.

This flow is a general model. A resolver can use cached data, send parallel queries, or apply other optimizations.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Stub as Stub resolver
    participant Rec as Recursive resolver
    participant Root as Root DNS
    participant TLD as TLD DNS
    participant Auth as Authoritative DNS
    App->>Stub: Need to resolve www.example.com
    Stub->>Rec: Query A
    Rec->>Rec: Check cache
    Rec->>Root: Ask direction on cache miss
    Root-->>Rec: Referral to .com
    Rec->>TLD: Query example.com
    TLD-->>Rec: Referral to authoritative DNS
    Rec->>Auth: Query A record
    Auth-->>Rec: Answer and TTL
    Rec-->>Stub: Return IP address
    Stub-->>App: Return resolution result
~~~

Authoritative servers store the authoritative data for a DNS zone. Recursive resolvers typically keep temporary copies of answers to serve subsequent queries without repeating the entire process.

## 2. DNS records and TTL

A DNS record (*resource record*, RR) has basic components such as name, type, TTL, class, and data. Within a DNS zone, records are usually managed in groups sharing the same name and type, called an **RRset**.

Abbreviated example:

~~~text
www.example.com.  300  IN  A     203.0.113.10
www.example.com.  300  IN  AAAA  2001:db8::10
~~~

In this example:

- www.example.com. is the declared name.
- 300 is the TTL, in seconds.
- IN is the Internet class.
- A and AAAA are the record types.
- The final part is the IPv4 or IPv6 address data.

The addresses in the example belong to documentation ranges and are not real server addresses.

**TTL** indicates the maximum duration a resolver may keep an answer in its cache from the time it receives that answer, subject to applicable DNS rules and policies. With a 300-second TTL, a resolver can use the cached data for up to roughly 5 minutes before needing to revalidate with a new query.

TTL is not the lifespan of the server or the domain name. Nor is it a guarantee that the cache will retain the data for the entire duration: a resolver may evict a cache entry early due to memory pressure or internal policy.

### How does TTL count down?

Suppose an authoritative DNS returns a TTL of 300 seconds. A resolver receives the answer and caches it. After 120 seconds, the remaining TTL is approximately:

\[
TTL_{\text{remaining}}=300-120=180\text{ seconds}.
\]

If another resolver queries the first resolver at this point, the forwarded answer usually carries the remaining TTL rather than resetting back to 300 seconds. TTL decreases over time from the moment the cache receives the data.

~~~mermaid
flowchart LR
    A["Authoritative returns TTL 300 s"] --> B["Resolver cache: 300 s"]
    B --> C["After 120 s: 180 s left"]
    C --> D["After another 100 s: 80 s left"]
    D --> E["TTL expired: re-resolution needed"]
~~~

TTL is a caching bound, not a synchronized schedule for every client. Some applications have their own caches, resolvers may enforce minimum/maximum bounds, and certain systems have mechanisms to serve stale data under special conditions.

## 3. DNS caching exists at multiple layers

A DNS answer can be stored in multiple places:

- **Application or runtime cache:** browsers, the JVM, or application libraries may maintain their own caching policies.
- **Operating system or stub resolver cache:** the local name resolution service can store answers.
- **Recursive resolver cache:** resolvers operated by enterprises, ISPs, or public DNS providers typically cache data for many clients.
- **Intermediate layer caches:** proxies, network appliances, or dedicated resolution services may have their own policies.

~~~mermaid
flowchart TD
    APP["Application / browser"]
    OS["OS cache / stub resolver"]
    REC["Recursive resolver"]
    AUTH["Authoritative DNS"]
    APP -->|"Cache miss"| OS
    OS -->|"Cache miss"| REC
    REC -->|"Cache miss"| AUTH
    AUTH --> REC --> OS --> APP
~~~

Each layer may receive an answer at a different time and hold its cache according to its own policy. Consequently, two computers on the same network may temporarily receive different results if one still has an old cache entry while the other has re-queried the authoritative DNS.

Flushing cache on a computer only affects the layers controlled by the user or administrator. Clearing browser cache does not necessarily clear the OS cache; flushing the OS cache does not clear external recursive resolver caches either.

## 4. Positive caching: A, AAAA, and CNAME

**Positive caching** is storing an answer for a name or record type that exists. For example:

- An A query for app.example.com returns an IPv4 address.
- An AAAA query returns an IPv6 address.
- A CNAME query indicates that one name is an alias for another canonical name.

Example of a CNAME chain:

~~~text
shop.example.com.       300 IN CNAME edge.cdn.example.net.
edge.cdn.example.net.   120 IN A     203.0.113.25
~~~

The resolver must track the TTL of each RRset in the chain. The 300-second TTL of the CNAME and the 120-second TTL of the A record are two separate values. Caching the alias does not automatically give the target A record the same cache lifetime.

A name can have multiple A or AAAA records. Resolvers cache data by name, type, class, and related factors; applications may receive one or more addresses depending on the query and policy. When changing an address in an RRset, consider the TTL of the entire RRset and resolver behavior.

## 5. Negative caching

DNS does not only report that a name or record type exists. It can also give negative answers. **Negative caching** is when a resolver stores a negative answer for a period of time to avoid repeating queries that definitely yield no results based on current information.

Two important cases:

- **NXDOMAIN:** the queried domain or name does not exist according to authoritative data. For example, querying missing.example.com and receiving an answer that the name does not exist.
- **NODATA:** the name exists, but has no record of the queried type. For example, api.example.com has an A record, but an AAAA query has no AAAA data.

NXDOMAIN and NODATA are not the same. NXDOMAIN negates the existence of the name; NODATA negates the existence of a specific data type at that name. This distinction matters because a name can have an A record while lacking an AAAA record.

~~~mermaid
flowchart TD
    Q["Resolver receives DNS query"] --> R{"What does authoritative answer?"}
    R -->|"Has RRset"| POS["Positive answer"]
    R -->|"NXDOMAIN"| NX["Name does not exist"]
    R -->|"NODATA"| ND["Name exists, lacks queried RR type"]
    POS --> PC["Cache positive data per TTL"]
    NX --> NC["Cache negative answer"]
    ND --> NC
~~~

### TTL of a negative answer

Negative caching is described in RFC 2308. In the standard case, a resolver determines the negative cache duration from the SOA (*Start of Authority*) information in the Authority section of the response. The negative TTL is bounded by the smaller of the SOA record's TTL and the MINIMUM field in the SOA:

\[
TTL_{\text{negative}}=\min(TTL_{\text{SOA}},SOA.MINIMUM).
\]

This value is used as the negative TTL per RFC 2308 rules. Resolvers may apply local minimum or maximum caps according to their configuration and implementation.

Hypothetical example:

~~~text
example.com.  900 IN SOA ns1.example.com. hostmaster.example.com. (
    2026112901 3600 600 1209600 300
)
~~~

In the example, the SOA TTL is 900 seconds and SOA.MINIMUM is 300 seconds, so the negative TTL by the formula is 300 seconds. This is a data structure example for illustration; actual SOA values must come from the managed DNS zone.

### Why can negative caching make a newly created name unreachable?

Suppose at 09:00, a client queries new-app.example.com. The name has not been created yet, so the resolver receives NXDOMAIN and caches the negative answer for 300 seconds. At 09:01, the administrator creates an A record for that name. The client may still receive NXDOMAIN from the resolver until the negative cache entry expires or is evicted per resolver policy.

This is why creating a new record sometimes does not take effect immediately for users who queried that name before the record was created.

## 6. TTL and domain update latency

When an administrator modifies a record on authoritative DNS, the new answer does not necessarily appear immediately to all clients. There are several independent reasons:

1. **Stale positive cache:** a resolver cached the previous address before the change and still has remaining TTL.
2. **Stale negative cache:** a resolver cached NXDOMAIN or NODATA before the name/record was created.
3. **Authoritative synchronization:** primary and secondary authoritative servers may not yet have received the same data version.
4. **Multi-layer caching:** browsers, operating systems, recursive resolvers, and intermediate services may hold separately stored data.
5. **Delegation and glue:** NS or DNS server address changes may be subject to the TTL of NS records, glue, and parent zone data.
6. **Resolver policy:** some resolvers enforce minimum/maximum TTLs or have a mode to serve stale data when authoritative servers temporarily fail to respond.

~~~mermaid
flowchart TD
    UPDATE["Administrator edits zone"] --> AUTH["Authoritative DNS updates"]
    AUTH --> REPL{"Are authoritative servers synced?"}
    REPL -->|"No"| MIX["Different answers may be received"]
    REPL -->|"Yes"| CACHE["Resolvers may still hold old cache"]
    MIX --> CACHE
    CACHE --> TTL{"Has old TTL expired?"}
    TTL -->|"No"| OLD["Old data may still be returned"]
    TTL -->|"Yes"| REFRESH["Resolver re-queries"]
    REFRESH --> NEW["Receives new data"]
~~~

In practice, this process is often called **DNS propagation**. That phrase can be misleading: DNS does not push a forced notification to every cache so they all switch at once. Updates are published to authoritative servers, while caches elsewhere expire according to TTL or refresh via their own mechanisms.

Therefore, propagation has no fixed duration for every change. If only an A record with a 300-second TTL changes and all authoritative servers are synced, most TTL-compliant resolvers can pick up the new data once the old cache expires. However, if delegation changes, negative caches exist, multiple cache layers are involved, or resolvers retain stale data by policy, the observed time may be longer.

## 7. Lowering TTL before migrating service addresses

Suppose a website migrates from an old server to a new server. If the current TTL is 86,400 seconds (24 hours), a resolver that recently cached the old address could keep using it for nearly a day after the administrator changes the record.

A commonly used cutover procedure:

1. **Prepare in advance:** lower the TTL of the record to be changed, for example from 86,400 seconds down to 300 seconds.
2. **Wait for the old TTL to expire:** wait at least the duration of the old TTL so resolvers holding the old value have a chance to expire.
3. **Perform the cutover:** change the address or CNAME target to the new infrastructure.
4. **Verify:** query multiple recursive resolvers and authoritative servers to confirm the result.
5. **Monitor:** keep the old service running during an appropriate transition window if the application allows.
6. **Restore TTL:** once the system is stable, raise the TTL to reduce DNS query load.

Lowering the TTL right at the moment of changing the address does not automatically shorten the lower TTL on caches that already received the old TTL. Those old cache entries continue using the lifetime originally received. Thus, the TTL must be lowered and waited out before making the actual change.

Example:

| Time | Action | Meaning |
|---|---|---|
| T - 24 hours | Old TTL is 86,400 seconds | Caches may retain old address for up to 24 hours |
| T - 24 hours | Lower TTL to 300 seconds | Authoritative begins returning the new TTL |
| T - 24 hours to T | Wait at least the old TTL | Allow old caches to expire gradually |
| T | Change target address | Resolvers querying anew receive the new data |
| After T | Monitor and raise TTL once stable | Reduce future query volume |

These milestones are illustrative. During implementation, also account for the TTLs of CNAME, A/AAAA, NS, glue, negative caches, and relevant resolver policies.

## 8. Changing A, AAAA, CNAME, and delegation records

Not all DNS changes have the same scope:

- **Changing A or AAAA:** changes the IPv4 or IPv6 address of a name. The cache of that specific RRset is the direct factor, though upstream CNAME caches and application caches can also play a role.
- **Changing CNAME:** changes the alias target. Resolvers must refresh the CNAME; they then also need to resolve the target name's records.
- **Creating a new name:** resolvers may be holding an NXDOMAIN for that name.
- **Adding a new record type:** resolvers may be holding a NODATA for that type, even though the name already exists.
- **Changing NS/delegation:** parent zone, NS, and glue caches may cause resolvers to keep querying the old DNS servers.

For example, www.example.com is a CNAME pointing to edge.cdn.example.net. When the A record on the target name changes, resolvers may still use the cached CNAME but will update the target A RRset according to its own TTL. If the CNAME itself changes, the CNAME's TTL determines how long the old alias can still be used.

In particular, when changing nameservers for an entire domain, updates must be coordinated at the registrar/parent zone and zone configuration on the new authoritative servers. Editing NS records solely inside the child zone will not ensure external resolvers find the new servers if the delegation in the parent zone still points to the old servers.

## 9. A TTL of 0 and the limitations of TTL

A TTL of 0 is typically used to instruct resolvers not to store the answer in cache after the current transaction. This can be useful for rapidly changing data, but it increases query volume and depends on how resolvers and applications enforce policies.

Several limitations to keep in mind:

- Resolvers may enforce minimum or maximum TTLs by policy.
- Applications may retain results longer or shorter than DNS TTL in their own caches.
- A cache entry can be evicted before TTL expiration due to memory pressure.
- Some resolvers support *serve stale*, temporarily returning expired data when authoritative servers are unreachable under specific conditions and policies.
- TTL does not guarantee that authoritative servers have synchronized the new data.

Therefore, TTL is an important parameter, but not the sole mechanism for guaranteeing a DNS change appears across the entire system at an exact moment.

## 10. Observing DNS caches with tools

`dig` can be used to query a resolver or authoritative server and observe the remaining TTL. For example:

~~~sh
# Query a public recursive resolver for the A record
dig @1.1.1.1 www.example.com A

# Query an authoritative server directly; replace placeholder with actual authoritative IP
dig @<authoritative-ip> www.example.com A +norecurse

# Trace resolution from root to authoritative
dig +trace www.example.com A
~~~

In the ANSWER section, the TTL field shows the remaining seconds according to the resolver's response. Querying the same resolver twice at an interval typically shows the TTL decreasing accordingly if the cache entry persists and the resolver has not refreshed it in between.

To investigate negative answers:

~~~sh
dig missing.example.com A
dig existing.example.com AAAA
~~~

Observe the response code (NXDOMAIN or NOERROR with no matching RRset), the AUTHORITY section, and the SOA record if present. Do not look only at an empty ANSWER section and conclude the name does not exist: NODATA also returns no records in ANSWER.

### Flushing local caches

On some systems:

~~~powershell
ipconfig /flushdns
~~~

~~~sh
resolvectl flush-caches
~~~

These commands only affect the local cache managed by the corresponding service. They do not clear caches on ISP recursive resolvers, public DNS, authoritative servers, or every application's private cache. Browsers may require separate actions or restarts depending on the platform.

## 11. Example analysis of a DNS update scenario

Suppose the name api.example.com points to 203.0.113.10 with a TTL of 600 seconds. A recursive resolver caches the answer at 10:00. The administrator changes the record on the authoritative server to 203.0.113.20 at 10:02.

The resolver that cached at 10:00 may continue returning 203.0.113.10 until roughly 10:10, absent special policy or early cache eviction. A resolver that had never queried this name before 10:02 can query the authoritative server and receive the new address immediately. Thus, two users may observe different results during the transition period.

Another scenario: at 10:00, a resolver receives NXDOMAIN for new-api.example.com with a negative TTL of 300 seconds. The administrator creates an A record at 10:01. The resolver that cached NXDOMAIN may continue returning the negative answer until roughly 10:05, even though the authoritative server now holds the new record.

These two scenarios show why it is necessary to distinguish:

- Stale positive cache retaining a previously existing address.
- Negative cache retaining the conclusion that a name or record type does not exist.
- An uncached resolver querying anew and receiving new data immediately once authoritative servers are ready.

## 12. Common misconceptions

1. **Thinking TTL is how long the authoritative server keeps a record.** TTL is the cache lifetime of an answer; data in an authoritative zone is managed differently.
2. **Thinking TTL resets when an answer passes through another resolver.** Resolvers normally pass along the remaining TTL rather than resetting to the original TTL.
3. **Thinking DNS propagation is a push notification to all caches.** Most caches simply expire or refresh according to TTL and their own policies.
4. **Thinking changing an A record immediately affects all users.** Stale caches across multiple layers may still be valid.
5. **Thinking NXDOMAIN and NODATA are the same.** One negates the name; the other negates the record type.
6. **Thinking only A records have TTLs.** Other RRsets such as AAAA, CNAME, NS, and SOA also have TTLs or related parameters.
7. **Thinking flushing cache on a laptop clears DNS caches across the Internet.** Local operations do not control external recursive resolvers.
8. **Thinking a TTL of 0 guarantees no component caches.** Applications and resolvers may apply their own policies.
9. **Thinking a zone change is complete when one authoritative server returns new data.** All relevant authoritative servers and delegations must be confirmed in sync.

## 13. Workflow when users see an old DNS address

When a user still reaches an old server after a DNS change, check in order:

1. **Identify the name and record type:** are we checking A, AAAA, CNAME, or NS?
2. **Query authoritative servers directly:** confirm the new data is present on all authoritative servers.
3. **Check delegation:** if nameservers changed, verify NS and glue in the parent zone.
4. **Query recursive resolvers:** compare remaining TTLs and answers across multiple resolvers.
5. **Check negative cache:** if the name was just created, see whether NXDOMAIN or NODATA was previously cached.
6. **Check local caches:** the OS, browser, runtime, or application may hold separate results.
7. **Compare timelines:** compare the time of change against the old TTL, negative TTL, and TTLs of CNAME/delegation links.
8. **Check special policies:** serve-stale, TTL clamping, or platform internal caches.

Only after identifying which layer is returning stale data should you decide whether to flush caches, wait for TTL expiration, or adjust configuration. Setting a new TTL cannot shorten the expiration of cache entries that already received the old TTL.

## 14. Key takeaways

DNS caches store answers to reduce queries and latency. TTL bounds cache lifetime; remaining TTL typically decreases as data passes through resolvers. Positive caching stores RRsets with answers like A, AAAA, and CNAME. Negative caching stores negative answers such as NXDOMAIN or NODATA, with duration derived from SOA information according to DNS rules.

Name update latency arises because authoritative servers, recursive resolvers, operating systems, and applications do not necessarily refresh data simultaneously. When migrating services, lower TTL early enough, wait for old caches to expire, check both positive and negative answers, and verify delegation if nameservers change. **Understanding TTL at each layer helps predict when users will see new DNS data and properly troubleshoot cases where old addresses are still returned.**

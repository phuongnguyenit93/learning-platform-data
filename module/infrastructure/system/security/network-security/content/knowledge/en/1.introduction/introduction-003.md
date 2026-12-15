# Confidentiality, Integrity, and Availability in Transit

When an application sends a login request, payment information, or internal data over a network, **successfully delivering packets to the destination** is not enough to call the communication secure. Data can be eavesdropped on, altered, or fail to reach the service on time. The three core properties of information security—**confidentiality, integrity, and availability**, known collectively as the **CIA triad**—help define what needs protection in transit and guide the selection of appropriate controls.

In network security, CIA does not apply solely to an isolated packet. You must examine the entire journey: user device, Wi-Fi/LAN, routers, Internet, DNS, load balancers, proxies, internal services, and the final data destination. Every forwarding hop or encryption termination point introduces a boundary that needs evaluation.

## 1. What Does CIA in Transit Mean?

| Property | Question to Answer | Illustrative Incident | Control Objective |
|---|---|---|---|
| **Confidentiality** | Who can **read** the content in transit? | Someone on the same Wi-Fi network captures passwords sent over HTTP. | Only authorized endpoints and components can read the protected content. |
| **Integrity** | Who can **modify, inject, replace, or replay** data without the receiver detecting it? | An attacker alters a bank account number in a message while in transit. | The receiver detects tampered data and verifies the legitimate sending source within the scope of the mechanism used. |
| **Availability** | Do the service and network path **operate on time with sufficient capacity**? | DDoS traffic saturates bandwidth, causing legitimate requests to time out. | Legitimate users reach the service within defined latency and reliability thresholds. |

These three properties are related but do not substitute for one another. An encrypted connection can preserve confidentiality and content integrity, yet still have its network link severed. A highly redundant system may be very available, yet expose data if transmitted over an unencrypted channel.

**Data in transit** is information actively exchanged between two points over a network protocol. This differs from data **at rest** and data **in use** at endpoints. TLS can protect content during transit, but it does not automatically protect information once the server has decrypted it for processing.

## 2. Request Path and Trust Boundaries

Consider an ordering app sending an HTTPS request to an API:

~~~mermaid
flowchart LR
    C["Client App"] -->|"HTTPS / TLS"| G["API Gateway / WAF"]
    G -->|"mTLS if configured"| S["Order Service"]
    S -->|"TLS if configured"| D[("Database")]
~~~

Suppose the gateway terminates TLS to inspect and route the request:

1. **Client app to gateway:** TLS protects content against intermediate observers if the client validates the certificate and the connection is established properly.
2. **At the gateway:** content is decrypted for processing. This is the trusted endpoint of the first TLS hop; gateway permissions, logging, memory, and configuration all carry security implications.
3. **Gateway to internal service:** **a separate protected connection** is needed if you want to protect this hop. Having HTTPS between client and gateway does not mean internal hops are automatically encrypted.
4. **Service to database:** protocol, server authentication, access permissions, the network hosting the database, and encryption needs for that specific hop must all be evaluated.

Never assume a single cryptographic tunnel spans every component end to end. To design properly, map out **each hop**, identify **where data exists in plaintext**, and document **which entities are permitted to read or modify the content**.

On real networks, intermediate forwarding nodes can still observe certain **metadata** such as IP addresses, packet sizes, transmission times, and traffic cadence, even when application payloads are encrypted. How much domain names, DNS queries, and session metadata are hidden depends on the specific protocol, configuration, and path.

## 3. Confidentiality: Preventing Unauthorized Parties from Reading Content

### 3.1. Typical Risks

- **Passive eavesdropping:** someone able to observe traffic on a Wi-Fi network, intermediate device, or network path records packets.
- **Unauthorized access at intermediate points:** a proxy, gateway, or inspection appliance capable of decrypting traffic has overly broad access permissions.
- **Accidental unencrypted hop:** HTTPS on the Internet side, but plaintext HTTP between the reverse proxy and internal application.
- **Leakage outside encrypted payloads:** unprotected DNS, secrets placed in URLs and written to logs, or traffic patterns revealing timing and exchange sizes.

### 3.2. Commonly Used Mechanisms

**TLS (Transport Layer Security)** establishes an encrypted channel between TLS endpoints, most commonly in HTTPS. In modern TLS, server authentication typically relies on certificates and hostname verification; session keys are established during the handshake. Application data is then encrypted using Authenticated Encryption with Associated Data (AEAD).

**IPsec/VPN** can protect traffic across tunnels or between hosts at the network layer, depending on deployment. **MACsec** can protect network frames on supported Ethernet links. **WPA2/WPA3** helps protect Wi-Fi radio links. Each solution has **different protection boundaries**; for example, Wi-Fi encryption protects only one link segment and does not replace TLS to the destination server.

**Application-layer data encryption** can be useful when content must pass through intermediaries authorized to forward messages but not authorized to read them. This requires dedicated design for key management, recipient handling, and message authentication; merely adding another encryption layer does not automatically solve those problems.

**Critical condition:** encryption only prevents server impersonation when the client properly verifies endpoint identity. If an application skips certificate validation or hostname checks, an attacker can stand up a spoofed endpoint and break the connection's confidentiality goal.

### 3.3. Securing Content Does Not Mean Hiding All Traffic

Even when HTTPS is used properly, an observer on the path can still see which two IP addresses are communicating, how much data is exchanged, and when. Traditional DNS queries can expose domain names to observers; DNS over HTTPS (DoH) or DNS over TLS (DoT) protects exchanges with the resolver within that connection's scope, but does not hide all metadata. **DNSSEC** authenticates the origin and integrity of signed DNS data; it **is not a DNS query encryption mechanism**.

Therefore, before claiming "data cannot be exposed," specify whether you mean **application payloads**, **destination identities**, **metadata**, or **data at intermediaries**.

## 4. Integrity: Detecting Modification and Spoofing

### 4.1. Forms of Integrity Violations

- **Tampering:** modifying request or response contents while in transit.
- **Injection:** inserting forged commands, messages, or packets.
- **Impersonation:** masquerading as a legitimate server, device, or service sending data.
- **Replay:** capturing a previously valid request and re-sending it later, such as repeating a funds transfer command.

In modern TLS, data records are protected with **AEAD**: the receiver can verify that received records were not altered while still passing cryptographic authentication. TLS also authenticates the handshake within its trust model. **Valid certificates and hostname verification** help clients confirm they are communicating with the intended server rather than an impostor on the path.

**A bare hash is not enough to defend against an active attacker.** If both the message and its hash travel over a channel controlled by an attacker, the attacker can modify the message and recompute the hash. Authenticating integrity requires a mechanism bound to a **shared secret or trusted key**, such as MAC/HMAC, digital signatures, or AEAD paired with proper key verification procedures.

### 4.2. Limitations of TLS and mTLS

TLS protects the bytes exchanged **between the two TLS endpoints**; it does not guarantee that user-supplied data is truthful, that server-side code is uncompromised, or that a trusted component does not intentionally alter data.

**mTLS (mutual TLS)** lets both sides verify each other's certificates, which is useful for service-to-service communication. However, having a valid service identity does not mean a service is allowed to perform every operation. The system still requires **authorization** and input validation.

**Business-layer replay protection** is a separate responsibility. While TLS handles record sequencing and protection within a session, the application still needs to determine whether a payment request has already been processed—especially when clients retry, networks automatically retry, or messages traverse queues. A common approach uses an **idempotency key**, validity windows, and persisted processing outcomes to avoid duplicate transactions.

Example: a customer submits a purchase request worth 500,000 VND. TLS prevents an eavesdropper on the path from changing the request to 5,000,000 VND. Yet the service must still **compute the total price itself from trusted data**, verify purchase permissions, and prevent duplicate processing; trusting a price field supplied by the client allows business logic abuse despite TLS.

## 5. Availability: Keeping Paths and Services Operational

Confidentiality and integrity mainly protect **exchanged content**. Availability also depends on **processing capacity, bandwidth, routing, DNS, connectivity to dependencies, and recovery capability**.

### 5.1. Ways Services Lose Availability

- **DDoS/DoS:** abnormal traffic volume saturates bandwidth or exhausts connections, CPU, memory, and queues.
- **Infrastructure failures:** network hardware faults, severed links, misrouting, load balancer failures, or DNS outages.
- **Misconfigurations and dependencies:** expired certificates, overly aggressive firewall blocks, MTU misconfigurations causing packet drops, or down authentication/database services.
- **Abuse of valid requests:** resource-intensive requests sent repeatedly slow down or overload the service without altering packet formats.

### 5.2. Layered Protection

| Layer | Control | Effect and Limitations |
|---|---|---|
| Internet edge | DDoS mitigation services, CDNs, upstream provider filtering | Absorbs load before high-volume traffic hits infrastructure; does not replace application controls. |
| Gateway / application | Rate limiting, quotas, connection limits, sensible timeouts, circuit breakers | Limits abuse and cascading failures; must avoid blocking legitimate users. |
| Infrastructure | Load balancing, multiple instances, link/region redundancy, self-healing | Reduces single points of failure; requires testing actual failover behavior. |
| Operations | Monitoring, alerting, capacity planning, chaos/incident drills | Early detection, bottleneck identification, and shorter recovery times. |

**TLS does not guarantee availability**: encrypted packets can still be dropped, links can still saturate, and servers can still stop responding. Some security controls also incur processing overhead; therefore, connection limits, timeouts, and resources must be sized to realistic load.

For example, an API targeting **99.9% uptime minutes per month** must clearly define what counts as "available," where it is measured from, and over what window. Measuring whether the server process is "running" is insufficient: clients might still fail to resolve DNS or fail to complete requests.

## 6. Analyzing Common Scenarios

| Scenario | C Affected? | I Affected? | A Affected? | Reasoning |
|---|---|---|---|---|
| Sending passwords over HTTP on public Wi-Fi | **Yes** | **Possibly** | Uncertain | Observers can read content; an active intermediary can also modify it. |
| Intercepting DNS and returning a fake IP address | **At risk** | **At risk** | **At risk** | If the app validates TLS properly, a fake server usually fails authentication; requests may still fail or be disrupted. |
| Attacker modifies an authenticated TLS packet | Normally no | **Attack attempt** | **Possibly** | Record authentication detects tampering; dropped records may break the session, impacting availability. |
| HTTPS terminates at load balancer, next hop uses HTTP | **At risk on next hop** | **At risk on next hop** | Uncertain | Only the first hop carries TLS guarantees; the boundary and internal network must be evaluated. |
| DDoS saturates the Internet link | Uncertain | Uncertain | **Yes** | Attackers can block exchanges even without reading or modifying content. |
| Server certificate expires | Not directly | Not directly | **Possibly** | Properly validating clients reject the connection; never disable validation to "restore" service. |
| Valid server returns wrong total price due to logic bug | Not necessarily | **Yes, at business level** | Uncertain | Channel integrity does not mean content was computed accurately. |

Cells marked "at risk" depend on attacker capabilities, the protocol in use, and how the system authenticates. CIA analysis should start from a **threat model**, rather than drawing conclusions solely from technology names.

## 7. Applying CIA to an Order API Design

Assume the main flow is **client app → gateway → order-service → database**. The app transmits authentication tokens, product IDs, quantities, and shipping addresses. The business wants outsiders unable to read data, unable to alter requests, and customers still able to place orders if a single instance fails.

**Step 1 — List assets and endpoints.** Identify sensitive content (tokens, addresses, customer data), services allowed to receive it, and where TLS starts/terminates. Specify whether the gateway decrypts requests or passes them through.

**Step 2 — Design confidentiality.** Use HTTPS with certificate and hostname verification from client to gateway. If risk warrants it, use TLS/mTLS on the gateway–order-service hop and TLS to the database. Restrict access to decrypted data, and avoid logging tokens or sensitive fields in logs, URLs, and error messages.

**Step 3 — Design integrity.** Disallow disabling certificate checks. Authenticate identities between services, authorize by action, validate requests at `order-service`, and calculate prices server-side. Use idempotency keys for order creation to handle retries safely. If messages require protection across independent intermediaries, consider adding application-layer digital signatures.

**Step 4 — Design availability.** Apply appropriate rate limits on order creation, bound queues, distribute traffic across multiple instances, and monitor database dependencies. For public APIs, consider edge DDoS mitigation; test failover procedures before declaring readiness.

**Step 5 — Document responsibilities.** The platform team manages network configurations, gateways, and certificates; the development team manages authentication, authorization, input validation, and idempotency; operations monitors service quality and runs incident drills. Roles vary across organizations, but every boundary must have a clear owner.

### Minimum Control Matrix

| Hop / Component | C | I | A |
|---|---|---|---|
| Client ↔ gateway | HTTPS, certificate validation, no logging of secrets | Hostname verification, session protection, request validation | Reliable DNS, load limits, and DDoS protection |
| Gateway ↔ order-service | TLS/mTLS where appropriate, minimal intermediary privileges | Service identity authentication, authorization | Timeouts, load balancing, health checks |
| Order-service ↔ database | TLS for connections, DB permissions | Data constraints, transactions, business validation | Connection pooling, monitoring, recovery plans |
| End-to-end operations | Key/certificate and log access management | Change control, configuration monitoring | Tracking errors, latency, success rates, and recovery |

This matrix is only a starting point. Deciding whether to use mTLS, VPN, segmentation, or a specific security appliance depends on the trust model, risk, performance requirements, and deployment environment.

## 8. Verifying in Systems and in the Lab

Never conclude a connection is secure simply because a padlock icon appears in the browser. Testing must track each CIA property and each mapped hop.

### 8.1. Observing TLS Connections

Handshake and response details can be inspected using read-only commands against an authorized public endpoint:

~~~bash
# Inspect HTTPS connection, certificate, and response headers
curl -Iv https://example.com/

# Verify server certificate/hostname via OpenSSL
openssl s_client -connect example.com:443 -servername example.com \
  -verify_hostname example.com -verify_return_error
~~~

The OpenSSL command illustrates a shell supporting line continuation with backslashes; on Windows, all arguments can be placed on a single line. Perform similar checks with the **actual hostname of each hop** in an authorized test environment.

Verify that the certificate is valid, the hostname matches, the certificate trust chain is trusted, and the protocol/cipher configuration meets system policy. Client-side results **do not prove** that the connection from the gateway to upstream services is encrypted; inspect upstream configurations and connections separately.

### 8.2. Distinguishing Tests for C, I, and A

| Property | Verification Question | Evidence to Collect |
|---|---|---|
| **C** | On each hop, can sensitive payloads be read when observing traffic? Does any point decrypt and over-log data? | TLS termination diagram, connection configs, packet observation in an authorized lab, logging policy. |
| **I** | Are connections to a server with a mismatched hostname or invalid certificate rejected? Do retried actions cause duplicate transactions? | Certificate validation test results, business logic tests, and audit logs. |
| **A** | How does the service respond when an instance fails, DNS is unstable, or load rises within allowed thresholds? | Request success rate, p95/p99 latency, timeouts, packet loss, failover time, and recovery drills. |

In integrity testing, attempting to tamper with TLS records normally results in **authentication errors and dropped data**, rather than delivering corrupted packets to the application. This is the intended behavior of the detection mechanism, even though the disruption can still affect availability.

When assessing availability, track at least **client-perceived request success rate**, **latency**, **failed/timed-out connections**, **gateway and application resource utilization**, **DNS health**, and **recovery time**. Metrics from a single appliance do not represent end-to-end experience.

## 9. Pitfalls to Avoid

1. **"With a VPN, HTTPS is unnecessary."** A VPN protects traffic within a defined tunnel scope; data may still traverse other hops. HTTPS remains valuable for server authentication and application-channel protection.
2. **"Using HTTPS means it is safe from client to database."** HTTPS protects only the corresponding TLS endpoints; proxies and backends may use different connections.
3. **"Encryption equals integrity."** Authenticated encryption or a proper message authentication mechanism must be used; encryption alone does not prove data has not been altered.
4. **"TLS prevents DDoS."** TLS cannot keep networks, DNS, and servers available against congestion or resource exhaustion.
5. **"If certificate checks fail, temporarily disable verification."** Doing so opens the door to server impersonation. Fix the root cause instead: domain name, expiration, trust chain, clock skew, or certificate configuration.
6. **"Network segmentation or firewalls mean data is encrypted."** Those tools control routing and reachability; separate mechanisms are needed to protect payloads in transit.
7. **"TLS guarantees every request is legitimate."** TLS authenticates the transport channel, not the correctness of item prices, user permissions, or transaction uniqueness.

## 10. Self-Check Questions

**Question 1.** An app uses HTTPS from mobile phones to a reverse proxy, after which the proxy uses HTTP to a service in the same VPC. Can you claim that content is always confidential on all hops?

**Answer:** No. TLS protects the phone–proxy hop. The proxy–service hop requires evaluating observation privileges, network trust level, and separate controls; if security requirements call for encryption, TLS or an equivalent mechanism must be configured on that hop.

**Question 2.** A valid request is protected by TLS, but a DDoS attack prevents clients from receiving responses. Which property is directly affected?

**Answer:** Availability. The fact that content was neither read nor modified does not keep the connection usable when links or services are saturated.

**Question 3.** An API accepts item prices from the client over HTTPS. The attacker is the legitimate sender and submits a lower price. Can TLS stop this?

**Answer:** No. TLS protects transmission between endpoints, but cannot validate whether client-supplied values are business-valid. The server must compute prices itself, verify permissions, and enforce constraints.

**Question 4.** A sender includes a SHA-256 hash of a message inside the same unencrypted HTTP packet. Is this enough to stop an active intermediary from modifying the content?

**Answer:** No. An adversary who can alter the message can also recompute the SHA-256 hash. Message authentication requires a secret key, digital signature, or a properly verified TLS channel.

## 11. Takeaways When Designing Network Security

When evaluating any communication flow, answer these questions in order:

1. **What is being protected?** Payloads, identities of both endpoints, metadata, or request completion capability?
2. **At which hop?** Only from user to gateway, or also internal connections, DNS, and dependencies?
3. **Against whom and which attack method?** Eavesdroppers, active intermediaries altering packets, compromised internal services, or adversaries causing disruption?
4. **Verified by what evidence?** Per-hop protection configuration, certificate validation, business logic tests, service quality measurements, and incident testing.

**Confidentiality protects against unauthorized reading; integrity protects against undetected modification; availability protects usability.** Secure network design coordinates cryptography, authentication, authorization, traffic control, segmentation, redundancy, and monitoring. Evaluating hop by hop and against concrete threats avoids both extremes: believing one technology solves all of CIA, or stacking appliances while leaving critical data transmission boundaries exposed.

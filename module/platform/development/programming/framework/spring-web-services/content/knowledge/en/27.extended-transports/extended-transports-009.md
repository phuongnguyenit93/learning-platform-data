# Controlling Out-of-Band Reply Destinations and Message-Triggered Connections

A SOAP client can submit a request and receive the result later through a callback endpoint. WS-Addressing represents logical targets using an Endpoint Reference (EPR), typically via **`ReplyTo`** and **`FaultTo`**. This mechanism is useful for asynchronous integrations, yet introduces a critical security boundary: **an incoming message can cause the server to open a new network connection to a sender-supplied address**.

If the server POSTs a SOAP response to `http://169.254.169.254/`, to loopback, or to an internal network host, the endpoint becomes an **SSRF primitive**. The risk also arises in `wsa:To`, file-download URLs, WSDL/XSD imports, XML DTDs, XSLT `document()`, CRL/OCSP URIs, or any data that causes the application to dereference an address automatically.

This lesson belongs to the **Extended Transports** chapter of the **SPRING_WEB_SERVICES** module. In contract-first SOAP systems, Spring Web Services (Spring-WS) provides endpoints, SOAP clients, JAXB/OXM, interceptors, and WS-Addressing/WS-Security integration; HTTP, JMS, or brokers have separate lifecycles and trust boundaries. This lesson focuses on controlling out-of-band callbacks, preventing SSRF, DNS rebinding, redirects, TLS, callback authentication, correlation, idempotency, and interoperability testing.

Examples use Java 17+, modern Spring-WS, and WS-Addressing 1.0. URIs/IPs/tenants are synthetic data. Code snippets are architectural examples, not complete callback transports to copy verbatim into production.

## 1. Same-Channel vs. Out-of-Band Replies

### 1.1. Same-Channel

In HTTP request-response, the client sends a SOAP request and the server returns the response over the same connection:

```mermaid
sequenceDiagram
    participant C as SOAP Client
    participant S as Spring-WS Server
    C->>S: HTTP POST + SOAP Request
    S->>S: Validate / process
    S-->>C: HTTP response + SOAP Response
```

The server does not pick a new hostname to return the response; the HTTP transport already defines the connection.

### 1.2. Out-of-Band via WS-Addressing

A request may carry `ReplyTo`:

```xml
<wsa:ReplyTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>https://callback.partner.example.org/soap/results</wsa:Address>
</wsa:ReplyTo>
```

Logical flow:

```mermaid
sequenceDiagram
    participant C as Client / Callback Receiver
    participant S as Spring-WS Service
    C->>S: SOAP request + ReplyTo
    S->>S: Authenticate / authorize / accept job
    S-->>C: Acknowledgement per contract
    Note over S: Async work
    S->>C: Outbound SOAP callback
    C->>C: Verify signer / correlation
```

A callback is a new outbound network connection from the server to the receiver. The server must verify **whether calling that target is permitted** before sending. Never assume Spring-WS automatically executes callbacks just because `ReplyTo` appears; WS-Addressing expresses logical addresses, while jobs, workers, retries, and delivery require application/transport architecture.

### 1.3. Distinguishing WS-Addressing Fields

| Field | Role | Risk if used automatically |
| --- | --- | --- |
| `wsa:To` | Logical target of current message | Dispatch/proxy to arbitrary URIs |
| `wsa:ReplyTo` | Address to receive response | Callback SSRF, data leakage |
| `wsa:FaultTo` | Address to receive Fault | Sending internal errors to external hosts |
| `wsa:From` | Sender's logical EPR | Confusing with authenticated identity |
| `wsa:Action` | Operation/action | Misrouting if unconstrained |
| `wsa:MessageID` | Message identifier | Replay/collision |
| `wsa:RelatesTo` | Links response to request | Cross-job/cross-tenant mismatch |

`ReplyTo` may be `anonymous` per binding, in which case the response usually travels on the same HTTP channel. Non-anonymous `ReplyTo`/`FaultTo` indicate out-of-band targets and require dedicated policies.

## 2. An Endpoint Reference Is an Address, Not a Network Permission

```xml
<wsa:EndpointReference
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>https://callback.partner.example.org/soap/results</wsa:Address>
    <wsa:ReferenceParameters>
        <ctx:subscriptionId
            xmlns:ctx="https://example.org/callback/v1">sub-42</ctx:subscriptionId>
    </wsa:ReferenceParameters>
    <wsa:Metadata><!-- Contract metadata --></wsa:Metadata>
</wsa:EndpointReference>
```

`Address` is a URI; `ReferenceParameters` are values carried along per binding; `Metadata` describes the contract/profile. A Reference Parameter is not a credential. Any caller-supplied `subscriptionId` must bind to a registered subscription and pass owner/tenant checks.

### 2.1. Targets That Must Be Rejected

```text
http://localhost:8080/admin
http://127.0.0.1/
http://[::1]/
http://169.254.169.254/
http://10.0.0.12:8080/internal
file:///etc/passwd
gopher://127.0.0.1:25/
```

Valid XML does not mean the server may call the address above. Check IPv4, IPv6, private, loopback, link-local, metadata, multicast, unspecified, reserved ranges, and IPv4-mapped IPv6 forms — do not merely block the string `localhost`.

### 2.2. DNS Rebinding

An allowlisted hostname might resolve to a public IP now, then switch to a private/link-local IP before the worker connects. This is **DNS rebinding/TOCTOU**. If the application checks the hostname once while the HTTP client runs its own DNS lookup when opening the socket, an attacker can swap results between steps. Proxies may also resolve separately from the application.

DNS/IP policies must align with **the component that actually opens the socket**. Checking in the service layer while an HTTP sender performs independent lookups is insufficient against rebinding.

## 3. Sources of Message-Triggered Outbound Requests

| Data source | Triggerable action | Risk |
| --- | --- | --- |
| `wsa:ReplyTo` | Send SOAP response | Callback SSRF |
| `wsa:FaultTo` | Send SOAP Fault | Error leakage |
| `wsa:To` | Dispatch/forward | Proxy into internal network |
| Business `documentUrl` | Download file | SSRF |
| WSDL/XSD `import`/`include` | Fetch schema | External access |
| XML DTD/entity | Resolve entity | XXE/file/network access |
| XSLT `document()`/`include` | Fetch XML/stylesheet | SSRF |
| CRL/OCSP/AIA in certs | Fetch PKI metadata | Arbitrary URI outbound calls |
| HTTP redirects | Switch hosts | Allowlist bypass |
| JMS reply destination | Publish message | Destination injection |

**Every outbound request driven by external data must pass an outbound destination policy.** URIs in SOAP Headers are no more trustworthy than URIs in SOAP Bodies.

Impacts can include reading metadata/private services, scanning internal networks, sending SOAP data to attackers, leaking fault/tenant data, generating load, or causing retry storms. Even when ignoring the response body, merely issuing the request is sensitive.

## 4. Callback Decision Policy

A solid policy evaluates:

1. **Identity:** which authenticated partner/principal sent the request?
2. **Authorization:** which operations and tenants may that partner register/change callbacks for?
3. **Destination:** do scheme, host, port, and path match the allowlist/registration?
4. **Network:** do resolved IPs fall inside private/loopback/link-local/metadata ranges?
5. **Resolution:** is DNS rebinding occurring; do redirects/proxies alter the target?
6. **TLS:** are the callback hostname/certificate verified? Is mTLS required?
7. **Message:** are action, payload, reference parameters, and signatures valid?
8. **Lifecycle:** timeouts, retries, rate limits, idempotency, auditing, cancellation?

### 4.1. Prefer a Callback Registry

Clients register callbacks ahead of time through authenticated onboarding/management APIs. The system stores:

```yaml
partnerId: partner-A
tenantScope: TENANT-A
callbackId: orders-result-v2
scheme: https
host: callback.partner-a.example.org
port: 443
path: /soap/orders/results
tlsPolicy: partner-a-callback-mtls
allowedActions:
  - urn:example:orders:GetOrderResponse
status: ACTIVE
version: 3
```

This is illustrative metadata. The request sends `callbackId`; the server looks up the canonical endpoint and verifies partner/tenant permission. Calling arbitrary URIs from messages is unnecessary.

### 4.2. When Dynamic EPRs Are Unavoidable

Enforce strong authentication, per-partner host/path/port allowlists, HTTPS, hostname verification, DNS/IP policies at the connection boundary, redirects disabled by default, no forwarding of credentials/cookies across origins, and limits on timeouts/bytes/calls/concurrency. If you cannot control DNS and egress where sockets open, **do not allow dynamic callback URIs**.

## 5. URI Normalization and Allowlists

Use a standard URI parser — never split strings on colons or use ad-hoc regexes. Example policy:

| Component | Rule |
| --- | --- |
| Scheme | `https` only |
| User info | Forbid `user:password@host` |
| Host | Registered FQDN, IDN-normalized |
| Port | `443` or approved port |
| Path | Registered exact path or path prefix |
| Query | Reject or allowlist keys/values |
| Fragment | Reject |
| Redirect | Disabled or validate every hop |
| DNS/IP | Reject forbidden ranges |

Example URI shape validation:

```java
import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;
import java.util.Set;

public final class CallbackUriPolicy {
    private static final Set<String> ALLOWED_HOSTS = Set.of(
            "callback.partner-a.example.org",
            "callback.partner-b.example.org");

    private CallbackUriPolicy() { }

    public static URI validateRegisteredShape(String value) {
        final URI uri;
        try {
            uri = new URI(value);
        } catch (URISyntaxException ex) {
            throw new IllegalArgumentException("Invalid callback URI", ex);
        }

        if (!uri.isAbsolute()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || uri.getRawQuery() != null
                || uri.getHost() == null
                || uri.getPort() != 443) {
            throw new IllegalArgumentException("Callback URI rejected");
        }
        String host = uri.getHost().toLowerCase(Locale.ROOT);
        if (!ALLOWED_HOSTS.contains(host)
                || !"/soap/orders/results".equals(uri.getRawPath())) {
            throw new IllegalArgumentException("Destination not registered");
        }
        return uri;
    }
}
```

This is solely a **static allowlist URI shape check**. It does not authenticate principal/tenant, DNS, connected IPs, redirects, TLS, or egress. Production pulls hosts/paths from a partner registry and enforces DNS/IP checks at the connection boundary. Never use loose checks like `endsWith("partner.example.org")`, which `evilpartner.example.org` can bypass.

Canonicalize IDN/punycode, trailing dots, casing, and IPv6 hostnames under one consistent policy. Reject unsupported forms rather than trying multiple interpretations.

## 6. DNS/IP, Redirects, and Network Egress

At the exact point where the TCP connection opens:

1. Resolve both `A` and `AAAA` records using a controlled resolver.
2. Check every returned address, not only the first one.
3. Reject loopback, private, link-local, multicast, unspecified, metadata, and reserved ranges.
4. Connect directly to the validated address, avoiding unintended second lookups.
5. Verify the TLS hostname against the registry; never rewrite identity arbitrarily to an IP.
6. Ensure proxies/other resolvers cannot bypass the policy.

Private IPv4 includes ranges like `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`; IPv6 requires checking `::1/128`, `fc00::/7`, `fe80::/10`, multicast, and IPv4-mapped addresses. Do not hand-roll a short CIDR list claiming to cover every special-purpose range; use maintained libraries/network policies and an egress firewall.

### 6.1. Redirects

An allowlisted callback host could return:

```text
HTTP/1.1 302 Found
Location: http://127.0.0.1:8080/admin
```

Disable redirects by default. If business rules force following them, re-run the entire scheme/host/port/path/DNS/IP/TLS check on every hop, cap hop counts, and never forward `Authorization`/cookies/client credentials to another origin.

### 6.2. Egress Firewall

Egress firewalls/service meshes/proxies should allow outbound traffic only to approved callback hosts/ports, block metadata/private management ranges, isolate callback workers from admin/database subnets, and rate-limit per partner. The network layer still blocks SSRF even if an application bug slips through.

## 7. TLS, mTLS, and Callback Credentials

When the server sends a callback, it acts as a SOAP client in a new exchange. Verify the server TLS certificate and hostname. If the partner requires mTLS, present the client certificate belonging to that partner. WS-Security signing/encryption is a separate layer governed by contract.

Never use `trustAll` or disable hostname verification to work around private CAs. Install managed trust anchors/CAs or pins. Never confuse mTLS client certificates with SOAP signer certificates.

Never attach global `Authorization` headers, cookies, or private-key policies to every URI extracted from messages. Select credentials from the **verified partner + callback registration**, never from self-asserted hostnames or aliases. Never let unverified partner headers pick a truststore or key alias.

## 8. `FaultTo` and Data Leakage

`FaultTo` may differ from `ReplyTo`; Faults can carry sensitive codes, reasons, details, and correlations. Send only sanitized Faults to authorized callback owners. Never send stack traces, SQL, filesystem paths, certificate details, or raw XML. If `FaultTo` is unregistered/unauthorized, do not open a connection; use the agreed fault channel and internal auditing.

| Situation | Behavior |
| --- | --- |
| `FaultTo` anonymous/absent | Per binding/transport |
| `FaultTo` registered | Send sanitized Fault |
| `FaultTo` unregistered | Do not connect; audit |
| Caller unauthenticated | Never trust arbitrary EPRs |
| Callback fails | Bounded retries |

## 9. WS-Addressing, JMS, and Brokers

| Architecture | Response | Security concerns |
| --- | --- | --- |
| HTTP synchronous | Same HTTP response | TLS, authz, timeout |
| WS-A callback | Outbound HTTP(S) to EPR | SSRF, DNS, TLS, callback auth |
| JMS request/reply | Reply destination/correlation | Queue ACLs, destination injection, selectors |
| Broker/event bus | Publish event/job | Topic ACLs, tenant isolation, replay |
| Durable callback worker | Registry + worker | SSRF, retries, outbox, audit |

Never treat `JMSReplyTo` or a client-sent queue name as a trusted destination. Broker ACLs restrict senders/consumers; the server maps destinations into managed namespaces/queues. Scope correlations by partner/tenant/job.

Distinguish `MessageID` (message), `RelatesTo` (response correlation), business job ID (server-generated), partner ID (verified identity), tenant ID (authorization scope), and callback registration ID (registry lookup). Never let a client pick another tenant's ID to receive its responses.

## 10. Safe Async Callbacks: Registry, Outbox, and Workers

```mermaid
flowchart TD
    A["SOAP request: MessageID, ReplyTo/callbackId"] --> B["Authenticate + verify security"]
    B --> C["Authorize partner, tenant, operation"]
    C --> D["Resolve callback from registry"]
    D --> E["Persist job + callback reference + outbox"]
    E --> F["Acknowledgement"]
    E --> W["Outbox worker"]
    W --> G["Destination + DNS/IP + TLS policy"]
    G --> H["Signed SOAP callback"]
    H --> I["Bounded retry / delivery state"]
    I --> J["Recipient verifies signer, RelatesTo, idempotency"]
```

Never enqueue a raw EPR as a permanent permission. Store the callback registration ID/version, owner/expiry, and job correlation. The worker looks up the active policy or approved version/expiry snapshot; DNS/IP must be revalidated at connect time.

A transactional outbox writes the job and event in the same transaction. Delivery states can be `PENDING`, `SENDING`, `DELIVERED`, `RETRY_SCHEDULED`, `UNKNOWN`, `FAILED`, `CANCELLED`, or `DEAD_LETTERED`. A timeout after the partner received the callback while the acknowledgement was lost creates an **unknown** state; use idempotency/reconciliation, never blind retries.

## 11. Outbound SOAP Callbacks with Spring-WS

```java
package com.example.soap.callback;

import java.net.URI;
import org.springframework.stereotype.Service;
import org.springframework.ws.client.core.WebServiceTemplate;

@Service
public final class RegisteredCallbackSender {
    private final CallbackRegistry registry;
    private final CallbackDestinationPolicy policy;
    private final WebServiceTemplate template;

    public RegisteredCallbackSender(
            CallbackRegistry registry,
            CallbackDestinationPolicy policy,
            WebServiceTemplate template) {
        this.registry = registry;
        this.policy = policy;
        this.template = template;
    }

    public void send(
            VerifiedPartner partner,
            String tenantId,
            String callbackId,
            OrderResultPayload payload) {
        CallbackRegistration registration = registry.findActive(
                partner.partnerId(), tenantId, callbackId)
                .orElseThrow(CallbackNotAllowedException::new);
        URI endpoint = policy.requireAllowed(
                partner, tenantId, registration);
        template.marshalSendAndReceive(endpoint.toASCIIString(), payload);
    }
}
```

Illustrative domain contracts:

```java
public record VerifiedPartner(String partnerId) { }
public record CallbackRegistration(
        String registrationId, String partnerId, String tenantId,
        String endpointUri, long version, boolean active) { }
public record OrderResultPayload(
        String jobId, String relatesTo, String orderId, String status) { }
public interface CallbackRegistry {
    java.util.Optional<CallbackRegistration> findActive(
            String partnerId, String tenantId, String callbackId);
}
public interface CallbackDestinationPolicy {
    java.net.URI requireAllowed(
            VerifiedPartner partner, String tenantId,
            CallbackRegistration registration);
}
public final class CallbackNotAllowedException extends RuntimeException { }
```

This is an **application skeleton**, not a complete SSRF-safe transport. The policy must validate URI/registry/DNS-IP; `WebServiceTemplate` must use a sender configured with TLS hostname/mTLS, timeouts, redirects, and egress controls. If the sender performs its own DNS lookup after validation, this policy alone does not stop rebinding.

Never mutate a single shared `WebServiceTemplate`'s truststore/credentials across concurrent partners. Use immutable sender profiles/factories per partner registration, managing caching and certificate rotation.

Callbacks may require `wsa:Action` matching the WSDL and `wsa:RelatesTo` referencing the verified request. These are correlation/routing data, not authorization. Use Spring-WS WS-Addressing support matching your version and inspect wire messages; never assemble XML Headers via string concatenation.

## 12. Inbound Callback Receivers Must Verify Too

A callback is a brand-new SOAP request. The recipient must verify TLS/client authentication, WS-Security signers if required by contract, Body/XSD/Action, `RelatesTo`, partner/tenant/job, idempotency, timestamps/replay protection, and payload limits. The fact that your server originally sent a request to an endpoint does not make every incoming request from that endpoint trustworthy.

Pseudocode:

```java
CallbackJob job = jobs.findByMessageId(
        verifiedPartner.partnerId(),
        verifiedTenant.tenantId(),
        callback.relatesTo())
    .orElseThrow(UnknownCallbackCorrelationException::new);

if (!job.expects(callback.action())
        || !job.callbackRegistrationId().equals(
                callback.registrationId())) {
    throw new CallbackRejectedException();
}

if (!job.markDeliveredOnce(callback.idempotencyKey())) {
    // Duplicate: return idempotent acknowledgement.
}
```

This is pseudocode. `markDeliveredOnce` must be transactional/atomic (unique constraint or compare-and-set); an in-memory `if` check cannot stop two nodes from processing concurrently.

## 13. Timeouts, Retries, and Faults

Timeouts can happen before connect, during the TLS handshake, while sending the body, or after the partner processed the callback when the acknowledgement was lost. Configure connect/TLS/read timeouts, job deadlines, per-partner rate/concurrency limits, bounded exponential backoff with jitter, dead-letter handling, circuit breakers, and cleanup for revoked registrations.

| Failure | Handling |
| --- | --- |
| Temporary DNS failure | Retry a few times with backoff |
| TLS hostname/cert failure | Fail/quarantine; never trust-all |
| HTTP 401/403 | Fix credentials/policy |
| HTTP 429/503 | Retry per quota/`Retry-After` if contract allows |
| HTTP 3xx | Reject by default |
| HTTP 4xx contract/payload | Do not retry as a network error |
| Timeout after partner receipt | `UNKNOWN`; idempotency/reconciliation |
| Revoked registration | Cancel/quarantine |

Public SOAP Faults should expose only stable codes such as `CALLBACK_NOT_REGISTERED`; never reveal blocked IPs, internal hostnames, DNS answers, certificate secrets, stack traces, or network topology. Internal logs must omit `Authorization`, private keys, raw tokens, full SOAP Bodies/PII, or queries with secrets.

## 14. Testing Callbacks and SSRF

### 14.1. URI/IP Negative Tests

| Test | Expectation |
| --- | --- |
| `http://127.0.0.1/`, `http://[::1]/` | Rejected |
| `http://169.254.169.254/`, `http://10.1.2.3/` | Rejected |
| `file:///etc/passwd`, `gopher://127.0.0.1/` | Scheme rejected |
| HTTPS URI with user-info | Rejected |
| Lookalike host outside exact allowlist | Rejected |
| Allowlisted host resolving to private IPv4/IPv6 | Rejected before connect |
| DNS returning both public and private IPs | Rejected under strict policy |
| DNS changes after validation | Blocked at transport/egress |
| Redirect to loopback/private IP | Not followed |
| Port/path/query/fragment outside policy | Rejected |
| IDN/trailing dot | Normalized or rejected |

Run these tests only in a controlled sandbox — never send probes to real metadata endpoints or production networks.

### 14.2. WS-Addressing and Delivery Tests

Test anonymous/non-anonymous `ReplyTo`, unregistered `FaultTo`, EPRs belonging to another partner, duplicate `ReferenceParameters`, mismatched `To`/`Action`, duplicate `MessageID`, nonexistent `RelatesTo`, WS-Security missing signed Headers, wrong partner cert/hostname, callback 302, 401/403/429/503, timeout after receipt, worker crashes, two workers claiming simultaneously, duplicate callback idempotency keys, revoked registrations, and cross-tenant correlation.

### 14.3. Choosing Tools

| Tool | Tests | Does NOT prove |
| --- | --- | --- |
| `MockWebServiceClient` | Inbound SOAP endpoints/WS-A | Real sockets/DNS/TLS |
| `MockWebServiceServer` | Outbound SOAP payloads/headers | SSRF/egress/hostname verification |
| JUnit | URI policy/registry/retries | Real transport |
| HTTP integration test | TLS, hostnames, redirects, egress | Broker ACLs unless broker tested |
| Broker integration test | Queue ACLs/reply destinations/redelivery | WS-Security parts unless tested explicitly |

Mocks do not prove sockets use the validated IP or that firewalls block private networks; those boundaries require integration tests and network policies.

## 15. Common Implementation Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Callback hits `localhost` | Blindly trusting `ReplyTo` | Registry/allowlist/IP/egress |
| SSRF despite host allowlist | DNS rebinding/proxy resolver | Enforce at connection boundary |
| Redirect reaches private host | HTTP client auto-follows | Disable redirects/validate every hop |
| Callback hits wrong partner | Registry not tenant-scoped | Lookup partner+tenant+registration |
| Fault leaks stack trace | Trusting `FaultTo`, sending raw exception | Sanitize Faults |
| Callback TLS fails | Wrong truststore/hostname/SAN/mTLS | Right sender profile; never trust-all |
| Response updates wrong job | Weak `RelatesTo`/tenant correlation | Scope correlation/verify signer |
| Duplicate results | Non-idempotent retries | Atomic delivery/outbox/idempotency |
| Queue writes to arbitrary destination | Trusting `JMSReplyTo` | Broker ACLs/registry |
| Worker uses wrong key | Mutable global template | Immutable per-partner profile |
| SSRF via DTD/XSLT | External access enabled | JAXP secure processing/resolvers |
| Retry storm | Unbounded retries | Retry budget/circuit breaker/DLQ |

Diagnostic path: **message field triggering connection → verified owner → URI normalization → DNS/IP socket → redirect/proxy → TLS principal → payload/action/correlation → retry state**.

## 16. Implementation Checklist

1. Define the response binding: anonymous HTTP, non-anonymous WS-A, JMS, or broker.
2. Never auto-connect to `ReplyTo`/`FaultTo` from messages.
3. Prefer a callback registry keyed by verified partner + tenant + operation.
4. Dynamic URIs require exact scheme/host/path/port allowlists and canonicalization.
5. Prevent DNS rebinding at the connection boundary; check IPv4/IPv6/DNS answers/proxies.
6. Disable redirects by default; revalidate every hop if following is mandatory.
7. Egress firewalls block metadata and private management ranges.
8. Enforce TLS hostname verification; apply mTLS/WS-Security per partner profile.
9. Never let self-declared Headers choose truststores, key aliases, `Authorization`, or tenant authority.
10. Sign/verify critical WS-A headers; enforce exact node checks.
11. Bind `MessageID`/`RelatesTo`/job/tenant/partner; enforce replay/idempotency controls.
12. Use outbox/workers, bounded retries, timeouts, per-partner concurrency, and DLQs.
13. Callback receivers verify sender, correlation, signer, and duplicates.
14. Sanitize Faults/logs/audits; never send secrets to `FaultTo`.
15. Run negative tests for SSRF, rebinding, redirects, TLS mismatches, replay, tenant mismatches, and concurrency on real transports.

## 17. Self-Check Questions

**Q1.** `ReplyTo` is a valid HTTPS URL. Can we POST the callback immediately?

**Answer:** No. Valid syntax does not prove the destination is authorized. You need authentication/authorization, registry/allowlists, DNS/IP/egress checks, and TLS verification.

**Q2.** Why is blocking `localhost` and `127.0.0.1` insufficient against SSRF?

**Answer:** There are IPv6, private/link-local/metadata IPs, hostnames resolving to forbidden IPs, DNS rebinding, redirects, proxies, and other schemes.

**Q3.** Partner A signed `ReplyTo`. Is that enough permission for the server to connect to that host?

**Answer:** No. The signature proves A sent the address, not that A is authorized to make the server connect there.

**Q4.** An allowlisted callback host returns 302 to `169.254.169.254`. What is the safe behavior?

**Answer:** Do not follow redirects; if forced to follow, re-evaluate the entire policy at every hop.

**Q5.** What data can `FaultTo` leak?

**Answer:** Fault details, stack traces, PII, or internal system info; send only sanitized Faults to authorized recipients.

**Q6.** Can `wsa:From` serve as the security principal?

**Answer:** No. It is a logical address, not proof of authentication.

**Q7.** Can client-supplied `JMSReplyTo` point to any destination?

**Answer:** No. Broker ACLs, registries, and per-sender authorization are required.

**Q8.** Is checking DNS when receiving the request enough if the worker connects 30 minutes later?

**Answer:** No. Revalidate at connect time, bind policy to the resolver/socket, and enforce an egress firewall.

**Q9.** Does HTTP 200 prove business logic processed exactly once?

**Answer:** Not necessarily. Application-level acknowledgements, idempotency, and reconciliation are needed.

**Q10.** Does passing `MockWebServiceServer` prove SSRF is blocked?

**Answer:** No. Mocks do not test DNS rebinding, redirects, TLS hostnames, or firewalls; network integration tests are needed.

**Q11.** `RelatesTo` matches a job ID, yet the signer belongs to another partner. Should we accept it?

**Answer:** No. Correlation must be scoped to the verified partner and tenant.

**Q12.** Why does Spring-WS supporting `ReplyTo` not mean a callback scheduler exists automatically?

**Answer:** WS-Addressing models logical addresses; job lifecycles, workers, delivery, retries, and acknowledgements are application/transport responsibilities.

## Key Takeaways

- **WS-Addressing `ReplyTo`/`FaultTo` are logical addresses, not permission for the server to open arbitrary connections.**
- Callbacks are new outbound client operations; enforce URI allowlists, authentication/authorization, DNS/IP, TLS/mTLS, and egress policies.
- SSRF can stem from DNS rebinding, IPv6, redirects, proxies, DTD/XSLT, CRL/OCSP, and queue destinations.
- Prefer a callback registry keyed by verified partner + tenant + operation; dynamic EPRs must be checked at both application and connection boundaries.
- `FaultTo` risks data leakage; send only sanitized Faults to authorized recipients.
- `MessageID`/`RelatesTo` are correlation, not authorization; enforce partner/tenant/job scoping, replay protection, and idempotency.
- `WebServiceTemplate` does not automatically provide a complete async delivery system; build registry, worker/outbox, retry budgets, timeouts, auditing, and receiver validation.
- Test negative cases and real transports: private IPs, DNS rebinding, redirects, TLS mismatches, duplicate deliveries, cross-tenant correlation, and concurrency.

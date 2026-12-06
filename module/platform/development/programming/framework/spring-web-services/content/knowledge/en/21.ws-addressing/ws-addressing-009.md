# Controlling Sender-Supplied `ReplyTo` and `FaultTo` Destinations

> **Chapter:** WS-Addressing  
> **Module:** SPRING_WEB_SERVICES — developing contract-first SOAP services with Spring Web Services (Spring-WS), XSD/WSDL, JAXB/OXM, SOAP endpoints and clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

## 1. Objective: Who Decides Where SOAP Responses Go?

In asynchronous SOAP integrations, a client may send a message to endpoint A while asking to receive the result at endpoint B. **WS-Addressing** defines message-level routing properties in **SOAP messages**, where `ReplyTo` specifies the reply destination and `FaultTo` specifies the error destination.

This is useful for queues, callbacks, ESB/gateway integrations, and long-running workflows. Yet if a server **blindly trusts a caller-supplied address**, a single SOAP request can make the server connect to an arbitrary URL: internal services, metadata services, another tenant's resources, or an external third-party host. This is a critical trust boundary involving **SSRF (Server-Side Request Forgery)**, callback data exfiltration, replay, and SOAP Fault redirection.

### Learning Outcomes

After this lesson, you should be able to:

1. Parse `wsa:ReplyTo`, `wsa:FaultTo`, and Endpoint Reference (EPR) structures from SOAP Headers.
2. Distinguish `anonymous`, `none`, and concrete callback URLs; understand default values.
3. Understand why **callback addresses are untrusted input**, even when XML is XSD-valid.
4. Design a **default-deny** policy permitting only registered, authenticated destinations.
5. Distinguish TLS certificate/hostname verification from authorization to use a URL as `ReplyTo`/`FaultTo`.
6. Structure asynchronous handling, correlation, queues, retries, and SOAP Faults without leaking data.
7. Write positive and negative tests covering WS-Addressing headers, Spring-WS runtime, and network egress.

**Main takeaway:** WS-Addressing states **where the sender wants replies sent**; it does not grant the server permission to call that target. Permission to receive responses/Faults must be governed by the server's contract and trust policy.

## 2. What Is WS-Addressing and How Does It Differ from the HTTP URL?

SOAP messages can travel over HTTP, JMS, or other transports. `wsa:To`, `wsa:Action`, `wsa:MessageID`, `wsa:ReplyTo`, `wsa:FaultTo`, and `wsa:RelatesTo` are addressing properties expressing **message semantics**, not merely copies of the HTTP request line.

Example in SOAP 1.2 with **WS-Addressing 2005/08**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope
    xmlns:s="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
  <s:Header>
    <wsa:To>https://soap.example.org/ws/orders</wsa:To>
    <wsa:Action>urn:example:orders:v1/SubmitOrder</wsa:Action>
    <wsa:MessageID>urn:uuid:5c0cb8c0-6c96-41b6-9d39-b83042d904b9</wsa:MessageID>
    <wsa:ReplyTo>
      <wsa:Address>https://callback.partner.example/soap/orders</wsa:Address>
    </wsa:ReplyTo>
    <wsa:FaultTo>
      <wsa:Address>https://callback.partner.example/soap/faults</wsa:Address>
    </wsa:FaultTo>
  </s:Header>
  <s:Body>
    <ord:SubmitOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:SubmitOrderRequest>
  </s:Body>
</s:Envelope>
~~~

This is an **illustrative SOAP Envelope**, not a request guaranteed to fit every WSDL, WS-Addressing Metadata, or WS-SecurityPolicy. URLs under `example.org`/`partner.example` are documentation placeholders; replace them with authorized endpoints in live environments.

| Property | Role | Source of truth to verify |
|---|---|---|
| HTTP POST URL | Connection address to the SOAP receiver | Client/transport/gateway config |
| `wsa:To` | Logical destination of the message | WSDL/addressing policy and receiver identity |
| `wsa:Action` | SOAP/WS-Addressing action type | WSDL/WS-A metadata and operation mapping |
| `wsa:MessageID` | Message identifier for correlation | Syntax, uniqueness, and replay policy |
| `wsa:ReplyTo` | EPR where sender wants non-fault replies | Callback authorization and delivery policy |
| `wsa:FaultTo` | EPR where sender wants faults | **Independent policy** for error disclosure |
| `wsa:RelatesTo` | Relates reply message to prior message | Stored system correlation state |

### 2.1. An EPR Is More Than a URL String

A `wsa:EndpointReference` always contains `wsa:Address` and may contain `wsa:ReferenceParameters`, `wsa:Metadata`, or extension elements:

~~~xml
<wsa:ReplyTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:m="urn:example:callbacks:meta:v1">
  <wsa:Address>https://callback.partner.example/soap/orders</wsa:Address>
  <wsa:ReferenceParameters>
    <m:RouteToken>route-001</m:RouteToken>
  </wsa:ReferenceParameters>
</wsa:ReplyTo>
~~~

**Never treat caller-sent `ReferenceParameters` as authentication tokens.** In architectures supporting full EPRs, reference parameters may be echoed back onto reply messages as SOAP headers. Copying them blindly lets a server propagate untrusted data, interfere with header processing, or leak state.

A simple, safe policy should **reject undeclared `ReferenceParameters`/`Metadata`**, allowing only an explicit allowlist of QNames/shapes when genuinely required by contract.

### 2.2. Prefixes and WS-Addressing Versions

Examples use the standard namespace:

~~~text
http://www.w3.org/2005/08/addressing
~~~

Some legacy systems use another version, such as:

~~~text
http://schemas.xmlsoap.org/ws/2004/08/addressing
~~~

These two namespaces **are not equivalent**. XML prefix `wsa` can be renamed; what matters is the namespace URI and local name. Special URIs `anonymous`/`none` are also **version-bound**. Never change only prefixes or swap a single URI assuming client/server compatibility; verify the WSDL binding and the Spring-WS implementation used by your partner.

## 3. `ReplyTo`, `FaultTo`, and Special Values

### 3.1. `ReplyTo`: The Normal Reply Path

`ReplyTo` provides the endpoint reference **requested by the sender** for non-fault responses. In WS-Addressing 2005/08, a common special address is:

~~~text
http://www.w3.org/2005/08/addressing/anonymous
~~~

It denotes the *anonymous endpoint*: the response returns via an anonymous reply mechanism defined by transport/binding, such as the current HTTP request-response channel when permitted.

Another special address:

~~~text
http://www.w3.org/2005/08/addressing/none
~~~

represents an endpoint that **receives no messages** per WS-Addressing semantics. Do not confuse `none` with a system-hosted URL; on an operation requiring a response, a caller sending `none` must be checked against MEP/policy before acceptance.

### 3.2. `FaultTo`: A Separate Path for SOAP Faults

`FaultTo` can direct **fault messages** to a different endpoint than successful responses.

Example:

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>
    https://callback.partner.example/soap/results
  </wsa:Address>
</wsa:ReplyTo>

<wsa:FaultTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>
    https://callback.partner.example/soap/faults
  </wsa:Address>
</wsa:FaultTo>
~~~

In production XML, `wsa:Address` should generally carry the URI without extraneous whitespace beyond partner-supported serialization. Under security profiles requiring WS-Security signatures, **never trim or mutate signed XML after verification**. Line breaks above are purely for readability.

**Specific risk:** SOAP Faults may expose contract details, processing states, or business error details. Sending Faults to an arbitrary URL is therefore an **information leakage path**, just as dangerous as leaking normal responses.

### 3.3. Default Values Do Not Grant Permission to Call Outbound

In the common WS-Addressing 2005/08 model:

- If `ReplyTo` is omitted, the reply endpoint defaults to the anonymous endpoint.
- If `FaultTo` is omitted, the fault endpoint inherits the reply endpoint per standard semantics.
- Bindings/MEPs (request-response, one-way, asynchronous) may impose specific rules on anonymous/non-anonymous delivery.
- `none` carries special semantics and is not a callback URL.

**Verify the exact SOAP binding and WS-Addressing specification version** before encoding defaults. In particular, never silently “fall back `FaultTo` to a fixed URL” if that violates partner policy or faulting rules.

### 3.4. Destination Decision Matrix at the Business Level

| Inbound `ReplyTo` | Inbound `FaultTo` | Recommended decision |
|---|---|---|
| Omitted | Omitted | Apply anonymous default **if binding allows** |
| `anonymous` | Omitted | Reply/fault use anonymous response per binding |
| Registered callback URL | Omitted | May use callback for reply and default fault per policy |
| Registered callback URL | Registered fault URL | Allow only when **both** are authorized |
| Unregistered URL | Any | Reject; **never attempt connecting** to that address |
| `anonymous` | Unregistered fault URL | Reject or handle as policy error; never send fault to unknown URL |
| `none` | Any | Check MEP; never silently drop a mandatory response |
| Invalid schema/URI | Any | Reject before scheduling any outbound callback job |

**Never** treat “it is an HTTPS URL” as sufficient permission to call it: HTTPS means TLS can be established with a host, not that the host is **authorized to receive this tenant's data**.

## 4. At Which Layer Does Spring-WS Handle WS-Addressing?

Spring-WS works with WS-Addressing on client/server sides depending on version and configuration. Relevant concepts:

- **Client:** `WebServiceTemplate`, `ActionCallback`, and addressing infrastructure for emitting headers.
- **Server:** `MessageDispatcherServlet`, endpoint mappings/annotations, and WS-Addressing support reading `wsa:Action`, `To`, and related headers per config.
- **Security:** WS-Security/WSS4J and TLS client/server are separate layers; the presence of addressing headers does **not** prove the caller is authenticated.
- **Out-of-band callbacks:** may require a **separate producer/sender service/queue** to POST SOAP messages to non-anonymous `ReplyTo`/`FaultTo`, depending on runtime and integration design.

Never assume simply enabling `@EnableWs` makes Spring-WS **automatically HTTP POST to arbitrary `ReplyTo`/`FaultTo` addresses**. `@Endpoint` itself processes the SOAP payload and returns a response; asynchronous dispatch/outbound messaging behavior depends on framework configuration, bindings, and application code.

### 4.1. Do Not Confuse `ReplyTo` with `@PayloadRoot`

Sample request Body:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
</ord:SubmitOrderRequest>
~~~

`@PayloadRoot(namespace="urn:example:orders:v1", localPart="SubmitOrderRequest")` selects the **method handling the request**. It does not validate URLs in `wsa:ReplyTo`, verify callback host certificates, or guarantee the server sends responses there.

A request with a valid Body QName that unmarshals cleanly via JAXB can still carry **malicious `ReplyTo`/`FaultTo` headers**.

### 4.2. Place Callback Policy at the Trust Boundary

Never read headers and hand them straight to a business service to open connections. Recommended flow:

~~~mermaid
flowchart TD
    A["SOAP request + WS-A headers"] --> B["Parser limits + SOAP binding"]
    B --> C["Authentication / WS-Security verify"]
    C --> D["XSD + WS-A semantic checks"]
    D --> E["Policy: ReplyTo/FaultTo allowlist for principal/tenant"]
    E -->|Allowed| F["Business operation"]
    E -->|Rejected| G["Non-leaking Fault / HTTP policy error"]
    F --> H["Outbox job: approved destination key"]
    H --> I["Egress transport accepts targets only from registry"]
    I --> J["TLS verify + callback SOAP response"]
~~~

Exact ordering of authentication, decryption, signature verification, and schema validation depends on WS-SecurityPolicy/binding. This diagram illustrates **boundaries of responsibility**, not a claim that every Spring-WS version performs all steps out of the box. Most importantly: **destination authorization must happen before the system dispatches any outbound message**.

## 5. Threat Model: Why Callback Addresses Are Sensitive Data

A caller-proposed outbound address can lead to:

1. **SSRF:** server connects to internal hosts the attacker cannot reach directly.
2. **Data exfiltration:** responses containing order/customer data are sent to an attacker-owned domain.
3. **Fault exfiltration:** error details, stack/message metadata, or business data are diverted to another `FaultTo`.
4. **Cross-tenant delivery:** tenant A forces the server to deliver A's or B's results to an endpoint controlled by another tenant.
5. **DNS rebinding / redirect bypass:** initial URL looks valid, yet DNS or an HTTP redirect points to a forbidden IP/host.
6. **Connection exhaustion:** attacker supplies a slow/unresponsive host, tying up threads, pools, retries, and queue storage.
7. **Log injection:** URIs or `ReferenceParameters` logged/metricized verbatim, spiking cardinality or polluting observability systems.
8. **Message integrity failure:** signed addressing headers altered post-verification, or outbound callbacks signed with wrong signed references/policies.
9. **Protocol confusion:** wrong WS-Addressing namespace, SOAP version, HTTP binding, or `anonymous`/`none` causing misdelivery.

### 5.1. Examples of URLs Never Permitted as Callbacks

The following strings are for **policy testing scenarios**, not implementation suggestions:

~~~text
http://127.0.0.1:8080/admin
http://[::1]:8080/metrics
http://169.254.169.254/latest/meta-data/
http://service.namespace.svc.cluster.local/internal
file:///etc/passwd
https://unregistered-attacker.example/collect
https://approved.partner.example/redirect-to-other-host
~~~

Some use link-local addresses or internal hostnames to illustrate **targets to block**, regardless of whether they exist in a current test environment.

Checking with `startsWith("https://approved.partner.example")` is **wrong**: it allows `https://approved.partner.example.attacker.example`. Even checking an **exact hostname** is insufficient if the system permits arbitrary paths, queries, ports, or redirects on that host without data-recipient controls.

### 5.2. Trusting HTTPS Is Not Trusting the Recipient

An attacker can register a public domain with a completely valid TLS certificate. HTTPS hostname verification proves only that the client is talking to that domain—**not that the domain belongs to an authorized partner**.

Therefore, enforce **two checks**:

- **Business destination authorization:** principal/tenant, operation, callback registration, full URI, and message type (reply or fault).
- **Transport identity verification:** TLS certificate chain, DNS/IP SAN matching, mTLS credentials, SNI, and egress restrictions.

Either layer alone is insufficient.

## 6. Reply Destination Policy: Default Deny, Never “Any URL”

A secure design should distinguish **three destination types**:

1. **Anonymous:** return over the HTTP request-response channel per SOAP/WS-Addressing binding.
2. **None:** suppress sending a message type, **only when** allowed by MEP/contract/policy.
3. **Preapproved callback:** send to an endpoint **registered and bound to a trusted identity/tenant/operation**.

There should be no “arbitrary user-supplied URL” category. If partners must self-manage callback URLs, require an **explicit registration, ownership-verification, and approval workflow** separate from SOAP invocation.

### 6.1. Data to Store in a Callback Registry

A governed registry entry may include:

| Attribute | Example | Purpose |
|---|---|---|
| Partner ID | `PARTNER_A` | Resolved from authentication, never raw Body |
| Tenant ID | `TENANT_42` | Isolates data across tenants |
| Operation code | `SUBMIT_ORDER` | Not every operation permits callbacks |
| Allowed reply URI | `https://cb.partner-a.example/ws/results` | Exact organization-approved destination |
| Allowed fault URI | `https://cb.partner-a.example/ws/faults` | May differ from reply endpoint |
| Allowed auth mode | mTLS, WS-Security signed callback | Governs peer authentication |
| Response schema/policy | `OrdersResult v1` | Defines allowed outbound payload |
| Callback SLA | timeout, retry budget, expiry | Prevents unbounded delivery attempts |
| Status | active, suspended, pending verification | Blocks unapproved endpoints |
| Network egress policy | Route/egress gateway ID | Blocks internal network access and SSRF |

The registry must be managed through an **authenticated, audited channel**, never auto-populated from inbound `wsa:ReplyTo`. Whenever a URL changes, re-verify DNS, TLS, ownership, policy, and version.

### 6.2. Policy by Message Type

Example:

| Principal | Operation | Valid `ReplyTo` | Valid `FaultTo` |
|---|---|---|---|
| `PARTNER_A` | `SUBMIT_ORDER` | `anonymous` or registered `/ws/results` | `anonymous` or registered `/ws/faults` |
| `PARTNER_A` | `GET_ORDER` | `anonymous` | `anonymous` |
| `PARTNER_B` | `SUBMIT_ORDER` | B's dedicated callback | B's dedicated fault callback |
| Unauthenticated | Any | Reject non-anonymous callbacks | Reject non-anonymous callbacks |

**Never infer permissions from `wsa:To`, `MessageID`, or `ReplyTo`.** Identity must derive from TLS client certificates, verified WS-Security tokens, or approved authentication mechanisms. When a partner spans multiple tenants, bind authorization in **both directions**: which tenant may submit requests and which tenant owns the callback target.

### 6.3. URL Criteria to Enforce

For HTTP(S) callbacks when policy mandates HTTPS:

- Absolute URI with `https` scheme; disallow `http`, `file`, `ftp`, and custom schemes.
- Host is an approved FQDN with no userinfo/password.
- Hostname is managed in the registry with matching DNS SANs and certificate trust.
- Port matches approved configuration; disallow arbitrary port scanning.
- Path matches the **exact** approved path; avoid prefix path allowlists.
- Query strings and fragments **must not** be injected from requests unless permitted by contract.
- Disable HTTP redirects that switch host/path automatically.
- Block private, loopback, link-local, metadata, and disallowed IP ranges via **connection-time egress controls**, even if DNS changes.
- Never allow callers to override proxy, HTTP `Host`, SNI, certificate alias, or TLS verifier.
- Never reuse one partner's credentials/`Authorization` tokens when calling another partner's endpoint.

**Mandatory:** URL validation in application code **does not replace network egress controls**. Resolving DNS at request time and trusting that IP later is vulnerable to DNS rebinding / TOCTOU; enforce connection-time controls in the HTTP client, egress proxy, or firewall.

## 7. Safe Decision Flow for `ReplyTo`/`FaultTo`

Design a pure **decision function** that performs zero network calls. It transforms untrusted input into an **approved routing decision**, and the transport service executes strictly from that approved object.

~~~mermaid
flowchart TD
  A["SOAP Header: ReplyTo / FaultTo"] --> B["Size limits + namespace-aware parse"]
  B --> C{"EPR/URI/headers match profile?"}
  C -->|No| R["Reject; make no outbound call"]
  C -->|Yes| D["Read trusted partner/tenant from authenticated context"]
  D --> E["Apply ReplyTo and FaultTo defaults per WS-A version"]
  E --> F{"Does MEP allow anonymous/none/external?"}
  F -->|No| R
  F -->|Yes| G{"URI in exact allowlist for identity/operation?"}
  G -->|No| R
  G -->|Yes| H["ApprovedRouting: reply ID + fault ID"]
  H --> I["Persist job + trusted destination key"]
  I --> J["Egress sender: TLS/mTLS + allowlisted network"]
~~~

Semantic checks must occur **before creating a callback job**. Direct anonymous responses require no second outbound HTTP call. For external callbacks, separate “authorized” from “successfully delivered.”

### 7.1. Handling Cases Where Only One Destination Is Valid

Suppose `ReplyTo` is valid while `FaultTo` is invalid. Never:

- Send the success reply normally and silently ignore `FaultTo` without an explicit policy.
- Probe the invalid `FaultTo` to “check if it's a real endpoint.”
- Fall back `FaultTo` to another caller-proposed URL.
- Echo the raw malicious URL into logs or SOAP Fault details.

The clean rule is to **reject the entire request under routing policy** before scheduling side-effecting business work. If the spec/binding defines how to emit an addressing error, send it only over a **known safe channel** (such as the synchronous HTTP response channel or a protocol-safe mechanism)—never to the unauthorized URL itself.

### 7.2. Rejections Must Not Trigger Fault Loops

If `FaultTo` itself is rejected, constructing a SOAP Fault and trying to send it to `FaultTo` **turns a validation error into an SSRF**. Similarly, if a callback fault handler errors out and keeps forwarding fault-of-fault messages to another `FaultTo`, you risk retry storms and infinite loops.

Define an explicit *fault-on-fault policy*: terminate on the active transport response, log minimally, or route to an internal dead-letter/incident queue—**never** use the rejected destination.

## 8. Java 17: Building a Destination Checker Without Making HTTP Calls

The code below shows a **pure Java policy**: it accepts an **authenticated** identity and extracted WS-Addressing header strings, applies anonymous/`FaultTo` defaults, distinguishes `none`, and allows only registered exact HTTPS callbacks.

It focuses on **address authorization**, not implementing a WS-Addressing EPR XML parser, WS-Security, or HTTP client. It assumes an earlier layer has already verified `ReplyTo`/`FaultTo` appear at most once each, use the right namespace, contain no unsupported `ReferenceParameters`/`Metadata`, and meet size/header limits.

~~~java
package com.example.soap.addressing;

import java.net.URI;
import java.util.Map;
import java.util.Set;

public final class CallbackDestinationPolicy {

    public static final String ANONYMOUS =
            "http://www.w3.org/2005/08/addressing/anonymous";
    public static final String NONE =
            "http://www.w3.org/2005/08/addressing/none";

    public enum Kind {
        ANONYMOUS, NONE, APPROVED_CALLBACK
    }

    public record Destination(Kind kind, String exactUri) {}

    public record Routing(Destination reply, Destination fault) {}

    public record PolicyKey(String trustedPartner, String operation) {}

    private final Map<PolicyKey, Set<String>> allowedReplies;
    private final Map<PolicyKey, Set<String>> allowedFaults;

    public CallbackDestinationPolicy(
            Map<PolicyKey, Set<String>> allowedReplies,
            Map<PolicyKey, Set<String>> allowedFaults) {
        // Production: deep-copy/freeze registry and version policies.
        this.allowedReplies = Map.copyOf(allowedReplies);
        this.allowedFaults = Map.copyOf(allowedFaults);
    }

    public Routing authorize(
            PolicyKey trustedKey,
            String replyTo,
            String faultTo,
            boolean externalReplyAllowed,
            boolean suppressReplyAllowed) {

        if (trustedKey == null
                || trustedKey.trustedPartner() == null
                || trustedKey.operation() == null) {
            throw new IllegalArgumentException(
                    "Missing authenticated routing context");
        }

        String effectiveReply =
                replyTo == null ? ANONYMOUS : replyTo;
        String effectiveFault =
                faultTo == null ? effectiveReply : faultTo;

        Destination reply = authorizeOne(
                effectiveReply,
                allowedReplies.getOrDefault(trustedKey, Set.of()),
                externalReplyAllowed,
                suppressReplyAllowed);

        Destination fault = authorizeOne(
                effectiveFault,
                allowedFaults.getOrDefault(trustedKey, Set.of()),
                externalReplyAllowed,
                false); // Strict policy example: disallow suppressing faults.

        return new Routing(reply, fault);
    }

    private static Destination authorizeOne(
            String raw,
            Set<String> approved,
            boolean externalAllowed,
            boolean noneAllowed) {

        if (ANONYMOUS.equals(raw)) {
            return new Destination(Kind.ANONYMOUS, null);
        }

        if (NONE.equals(raw)) {
            if (!noneAllowed) {
                throw new IllegalArgumentException(
                        "None destination not allowed");
            }
            return new Destination(Kind.NONE, null);
        }

        if (!externalAllowed || raw == null
                || raw.length() > 1024) {
            throw new IllegalArgumentException(
                    "External callback not allowed");
        }

        URI uri;
        try {
            uri = URI.create(raw);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Malformed callback URI", ex);
        }

        if (!"https".equals(uri.getScheme())
                || uri.getHost() == null
                || uri.getRawUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || !raw.equals(uri.toASCIIString())
                || !approved.contains(raw)) {
            throw new IllegalArgumentException(
                    "Callback destination not approved");
        }

        return new Destination(Kind.APPROVED_CALLBACK, raw);
    }
}
~~~

**Intentional limitations of this example:**

- `trustedPartner` and `operation` **must come from the authenticated context and verified mapping**, never directly from unverified SOAP headers.
- `Map.copyOf` **does not deep-copy** inner `Set` instances; in production, copy entries with `Set.copyOf(...)` and guard the policy registry against runtime mutation.
- `externalReplyAllowed` and `suppressReplyAllowed` are server-side operation/MEP settings, **never caller-supplied flags**.
- **Exact-string** URI matching rejects syntactically equivalent forms absent from the allowlist. This conservative choice simplifies auditing.
- Percent-encoding, IPv6, IDNs, redirects, and DNS rebinding still require **network egress policies**; a Java allowlist is not a firewall.
- When `FaultTo` is omitted, the policy inherits the reply target per standard WS-A 2005/08 semantics, yet **still authorizes it separately** against the fault allowlist. Never assume a reply endpoint is automatically permitted to receive Faults.
- The strict policy sample rejects `FaultTo=none`. One-way systems or other profiles may require different rules; do not copy this behavior blindly across all MEPs.

### 8.1. Initializing Policy from Approved Configuration

~~~java
import java.util.Map;
import java.util.Set;

var partnerA = new CallbackDestinationPolicy.PolicyKey(
        "PARTNER_A", "SUBMIT_ORDER");

var policy = new CallbackDestinationPolicy(
        Map.of(partnerA, Set.of(
                "https://cb.partner-a.example/ws/results")),
        Map.of(partnerA, Set.of(
                "https://cb.partner-a.example/ws/faults")));

var routing = policy.authorize(
        partnerA,
        "https://cb.partner-a.example/ws/results",
        "https://cb.partner-a.example/ws/faults",
        true,
        false);
~~~

Another partner cannot reuse A's callbacks unless explicitly permitted by the registry; never populate `partnerA` from a `tenantId` field inside the SOAP Body. This creates only a **routing decision**. Because it opens no sockets and sends no SOAP, it can be thoroughly unit-tested before transport integration.

### 8.2. Decoupling Destination Keys from Request XML When Delivering

A production system should persist callback jobs like this:

~~~text
messageId = urn:uuid:...
authenticatedPartner = PARTNER_A
operationCode = SUBMIT_ORDER
approvedReplyDestinationId = PARTNER_A_RESULTS_V1
approvedFaultDestinationId = PARTNER_A_FAULTS_V1
replyPayloadRef = internal-storage-key
expiresAt = ...
status = PENDING
~~~

The job stores only a **destination ID** referencing the trusted registry, never passing an unverified URI from SOAP Headers directly to an HTTP client. When the worker sends, it resolves the destination by ID, applies egress/TLS policies, and confirms the job is still valid. Store a **policy version** or define business rules for registration changes affecting already-queued jobs.

## 9. Safely Reading WS-Addressing Headers in Spring-WS

Before calling Section 8's policy, an adapter layer must extract header values safely while respecting **namespaces, EPR shape, SOAP actor/role, header cardinality, and message integrity**.

### 9.1. Never Use Regex or Prefix-Based Tag Matching

Do not parse SOAP XML via:

~~~java
// Anti-pattern: never slice XML strings by tag name.
String replyUrl = soapXml.split("<wsa:Address>")[1]
                         .split("</wsa:Address>")[0];
~~~

Clients may use prefix `a` instead of `wsa`, declare a default namespace, insert whitespace, or include multiple `wsa:Address` elements in different EPRs. Regex cannot distinguish `ReplyTo/Address` from `FaultTo/Address` and bypasses XML namespace and security semantics.

When reading SOAP Headers via Spring-WS APIs, match **full QNames**:

~~~text
{http://www.w3.org/2005/08/addressing}ReplyTo
{http://www.w3.org/2005/08/addressing}FaultTo
{http://www.w3.org/2005/08/addressing}Address
~~~

Read the `Address` text only after verifying both the parent EPR element and its exact namespace. An `Address` inside another EPR cannot stand in for `ReplyTo`.

### 9.2. Using the SOAP Header API

Spring-WS provides `org.springframework.ws.soap.SoapMessage` and `SoapHeader` for inspecting header elements. Implementations also include WS-Addressing abstractions in `org.springframework.ws.soap.addressing`; prefer those when supported by your version and compatible with the WSDL/binding.

The adapter flow should:

1. Ensure the request passed SOAP parser resource limits.
2. Identify the **exact WS-Addressing version namespace**; if multiple versions are supported, isolate policies and tests per version.
3. Read only headers targeted at the current receiver/role; honor `mustUnderstand` and SOAP actor/role semantics.
4. Enforce **at most one** `ReplyTo` and **at most one** `FaultTo` per profile; reject duplicate or conflicting headers.
5. Require each EPR to carry a valid `wsa:Address`; validate attributes/extensions permitted by contract.
6. Bound URI lengths and sizes of `ReferenceParameters`/`Metadata`.
7. If WS-Security signing policy covers addressing headers, **verify** signatures before trusting contents.
8. Pass **addresses as pure data** with trusted context into the policy; never let the parser trigger HTTP GET/POST to those URLs.

If writing custom Java DOM or XPath, enable namespace awareness; never re-parse raw SOAP XML using a parser that allows XXE, DTDs, or external entities. A callback address is **plain URI text**, not a schema location to fetch.

### 9.3. Separating Untrusted Data from Transport

An internal DTO after parsing might look like:

~~~java
public record UntrustedAddressingInput(
        String messageId,
        String action,
        String replyToAddress,
        String faultToAddress,
        boolean hasUnsupportedReferenceParameters) {
}
~~~

This is an **unauthorized data** layer. It should have no `send()`, `openConnection()`, or `HttpClient` reference. A separate policy layer checks `authenticatedPrincipal`, operation, and EPR semantics before producing `ApprovedRouting`.

If `hasUnsupportedReferenceParameters` is true, **reject** when the contract defines no such extensions. Do not silently strip them if the sender expects forwarding (which creates divergence between request and callback), nor copy them blindly without trust.

### 9.4. Avoid Namespace-Blind `local-name()` XPath

An expression like:

~~~xpath
//*[local-name()='ReplyTo']/*[local-name()='Address']
~~~

can match elements of the same name in unrelated namespaces. When using XPath, bind URIs explicitly:

~~~xpath
./s:Header/wsa:ReplyTo/wsa:Address
~~~

where `s` is the active SOAP version namespace, `wsa` binds to `http://www.w3.org/2005/08/addressing`, and the context node is the SOAP Envelope. If the context node is already `SoapHeader` or a Header node, adjust the path accordingly rather than referencing `s:Header`. XPath only **reads XML**; it never replaces WS-Security, authorization, or outbound URL controls.

## 10. Trust Boundary: Caller, Tenant, and Addressing Header Signatures

### 10.1. A Signed Address Is Not Automatically Authorized

Suppose a client holds a certificate from a partner-trusted CA and signs the SOAP Body and Headers. A valid signature proves only that the holder of that key created the message and the signed portions **were not altered** per validation policy. It **does not authorize** that principal to request callbacks to internal IPs or another tenant's endpoints.

A minimal authorization decision checks:

~~~text
verified identity
+ tenant binding
+ SOAP operation / Action
+ message exchange pattern
+ allowed ReplyTo destination
+ allowed FaultTo destination
+ valid registration status
+ transport/certificate/egress policy
= approved routing decision
~~~

Never treat `partnerId` or `tenantId` from an unverified SOAP Header as a trusted identity. Even signed headers must be mapped to the **signing principal's** permissions and server-side policy.

### 10.2. Signature Wrapping and Header Tampering

WS-Security signatures can cover the SOAP Body, `wsa:To`, `wsa:Action`, `wsa:ReplyTo`, `wsa:FaultTo`, and `wsa:MessageID` depending on profile. If addressing headers are **excluded from signed parts**, an intermediary or untrusted actor can rewrite the address while keeping the Body signature valid.

For asynchronous callbacks carrying sensitive data:

- Specify **which WS-A headers must be signed** in WS-SecurityPolicy whenever message-level integrity is required.
- Use WSS4J/WS-Security with reference ID and policy verification, rather than merely checking for a `ds:Signature` element.
- Guard against XML Signature Wrapping: ensure the verified XML nodes are the exact nodes consumed by the routing parser.
- Never mutate signed `ReplyTo`/`FaultTo` after verification to “normalize” URLs and continue as if the signature still held.
- Avoid logging raw signatures, tokens, certificate chains, or SOAP payloads; log policy outcomes only as metadata.

Notably, using HTTPS/TLS **does not** stop an authenticated client from sending a malicious `ReplyTo`. Callback authorization remains mandatory even with mTLS.

### 10.3. `MessageID`, Replay, and Correlation

`wsa:MessageID` is a sender-supplied identifier, **not a password or proof of ownership**. A callback response can use `wsa:RelatesTo` to link back to the original request:

~~~xml
<wsa:MessageID xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:uuid:ba2a34d4-efbd-4622-b786-5a55d9943382
</wsa:MessageID>

<wsa:RelatesTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:uuid:5c0cb8c0-6c96-41b6-9d39-b83042d904b9
</wsa:RelatesTo>
~~~

In asynchronous processing:

- Enforce format and length limits on `MessageID` per contract; never use arbitrary IDs as file paths or metric labels.
- Scope IDs to **trusted principal/tenant**, operation, and request state.
- Enforce replay/duplicate detection and TTLs; never use `MessageID` alone for authorization.
- When generating callbacks, `RelatesTo` must reference an **accepted, persisted request**, never an out-of-scope caller-supplied ID.
- Ensure identical `MessageID` values from two different tenants never mix results.
- When receiving partner callbacks, authenticate the **callback sender** alongside correlation rather than trusting any matching DB ID.

## 11. Synchronous vs. Asynchronous: Not Every `ReplyTo` Triggers a Second HTTP Call

### 11.1. Anonymous Replies

In traditional SOAP-over-HTTP request-response, `ReplyTo=anonymous` can be answered on the **current HTTP response** as supported by the binding. Benefits:

- Client receives the SOAP response/Fault directly.
- Server opens no outbound connection to a caller-declared URL.
- Simpler timeouts, correlation, and network boundaries.

Still, long-running operations need explicit asynchronous designs. Never use `anonymous` as an excuse to hold HTTP connections open indefinitely for multi-hour workflows.

### 11.2. Non-Anonymous Replies

With an approved callback URL:

~~~mermaid
sequenceDiagram
    participant C as Partner SOAP sender
    participant S as Spring-WS receiver
    participant DB as Internal outbox
    participant W as Callback worker
    participant R as Approved reply endpoint

    C->>S: SOAP request + ReplyTo/FaultTo
    S->>S: Authenticate, validate contract, authorize EPR
    S->>DB: Persist accepted request + approved target ID
    S-->>C: Transport acknowledgment per binding
    DB-->>W: Durable callback task
    W->>W: Resolve approved endpoint + egress/TLS policy
    W->>R: SOAP response + RelatesTo
    R-->>W: Callback transport/protocol acknowledgment
    W->>DB: Delivered / retryable / dead-letter state
~~~

**Do not assume every WS-Addressing implementation returns HTTP 202 here.** Exact transport acknowledgments/statuses and response handling depend on SOAP 1.1/1.2 HTTP bindings, WSDL MEPs, and bilateral agreements. Verify live behavior.

### 11.3. Outbox and Idempotency

If a business operation commits yet the HTTP connection drops before the client gets the acknowledgment, the client may retry. A solid design uses:

- **Transactional outbox:** persist business state and callback job in one transaction when possible.
- **Deduplication key:** bind authenticated principal + operation + request/message identity per agreed rules.
- **Retry budget and exponential backoff:** avoid infinite retries or flooding callback endpoints.
- **Deadline/TTL:** do not transmit sensitive results long after the request expired.
- **Dead-letter queue:** retain undeliverable messages internally for authorized operational handling.
- **No raw URI in jobs:** store destination ID + policy registry reference; re-verify registration is active before sending.
- **Correlation:** callback carries `RelatesTo` matching the request, and the client receiver verifies uniqueness and trusted sender.

Never blindly send and retry side-effecting callbacks without receiver-side idempotency. Asynchronous SOAP responses generally need an explicit contract for callback acknowledgments and duplicate handling.

### 11.4. Mid-Flight Expiration or Registration Changes

Suppose a request's `ReplyTo` was approved at intake, yet before the callback runs, the partner rotates the URL or gets suspended. Workers need a clear rule:

1. Send to the **approved destination snapshot** frozen at acceptance, only if still allowed by policy and expiry; or
2. Re-resolve the destination ID at send time, verifying identity/tenant and policy version remain valid.

Never silently pick the **newest** URL from a caller-editable field without audit. For sensitive data, if registration is suspended or trust policies change, halt the callback and escalate internally.

## 12. `FaultTo`: Error Data Also Requires Recipient Authorization

### 12.1. Faults Are Not “Public Logs”

A SOAP Fault may contain:

- SOAP fault code/reason and operation/action.
- Error correlation ID or business error code.
- Modeled fault details from XSD/WSDL.
- Invalid values or information about the requested resource.
- Sensitive internals if exception handling is misconfigured.

**Never send stack traces, system paths, certificates/private keys, raw tokens, SQL errors, raw SOAP Bodies, or other tenants' data** inside SOAP Faults. Even when `FaultTo` is registered, emit only contractual, data-classified fault details.

### 12.2. Errors Preparing or Sending to `FaultTo`

Distinguish clearly:

| Scenario | Recommended behavior |
|---|---|
| `FaultTo` unauthorized | Policy rejection; never HTTP POST to that URL |
| Malformed WS-A header/URI | Return addressing/protocol fault on a safe channel per binding; never use invalid EPR |
| Business error with approved `FaultTo` | May send modeled fault to approved fault endpoint per contract |
| Fault callback returns HTTP 401/403 | Check auth/certificate policy; never fall back to a new arbitrary URL |
| Fault callback times out | Bounded retries per profile; no fault-of-fault loops |
| Callback expired | Internal dead-letter/incident; do not send stale data |
| Fault contains PII | Redact/minimize details before sending; audit classification |
| `FaultTo` omitted, `ReplyTo` external | Apply WS-A default and authorize fault permission **independently** |

### 12.3. `ReplyTo` and `FaultTo` May Belong to Different Permissions

A partner may operate one endpoint for **business results** and another for **operational errors**. The two endpoints may not be run by the same team, share the same ACLs, or carry the same data sensitivity level.

For instance, orders may put customer details in success responses while error Faults contain credit-check codes. Authorization to receive success replies does not imply authorization to receive Faults. Policies should maintain separate **reply** and **fault destination registries**, or explicit per-message-type permissions.

### 12.4. WS-Addressing Faults Differ from Business Faults

WS-Addressing/transport errors can occur before business endpoint execution—such as mismatched `wsa:Action`, invalid EPRs, or unsupported non-anonymous responses. Business faults such as `OrderNotFound` or `InvalidOrderState` live at the business contract layer.

In SOAP 1.2, Fault format differs from SOAP 1.1. For interoperability, verify **SOAP version, WS-Addressing namespace, and fault subcodes** against the live profile. Never hardcode `soapenv:Client` for SOAP 1.2 or assume `SoapFaultMappingExceptionResolver` handles every fault.

## 13. Egress Transport: Enforce HTTP/TLS Checks at Send Time

### 13.1. Do Not Validate URLs Only on Paper

After policy approves a callback URI, ensure the HTTP client **cannot be diverted by redirects, DNS, or proxies** to another target:

- Allow only **HTTPS** for designated callbacks.
- Enable default **certificate chain** and **hostname verification**; never trust-all.
- Disable automatic HTTP redirects on SOAP POSTs; if policy allows redirects, **re-authorize** every hop and protect credentials/Body.
- Use egress proxies/firewalls or HTTP client network controls to restrict reachable destinations/netblocks.
- Block loopback, link-local, private networks, and metadata endpoints per network policy—covering IPv4/IPv6, DNS resolution, and host aliases.
- Never forward user-supplied `Host` headers or SNI overrides to the HTTP client.
- Never let clients configure proxy URLs via SOAP Headers.
- Enforce connection/read timeouts, size limits, and redirect caps (ideally 0 for fixed SOAP callbacks).

**DNS rebinding:** even an exact-allowlisted domain must be operated by a verified partner; compromised DNS or network config can point it to restricted IPs. Enforce network egress policies **when opening the connection**, not solely at request intake.

### 13.2. Verified HTTPS Still Requires Recipient Authorization

TLS answers: “Does the endpoint truly own this DNS hostname/certificate?” It does **not** answer: “Is Partner A allowed to receive Tenant B's results?” Consider:

~~~text
https://cb.partner-a.example/ws/results
https://cb.partner-b.example/ws/results
~~~

Both may hold valid CA certificates. Yet for a request authenticated as `PARTNER_A`, policy must never allow sending the response to `PARTNER_B` just because TLS succeeded.

### 13.3. mTLS, WS-Security, and Signing Callback Responses

When the callback endpoint requires mTLS:

- Use the client certificate/keystore of the **corresponding integration partner**, rather than sharing one identity across destinations with different policies.
- Validate server certificate chains/SANs and manage truststores and hostnames.
- Rotate certificates and keep secrets out of source code and logs.
- Distinguish TLS identity from the **WS-Security signing identity** for callback SOAP messages.

When callback responses must be signed, security interceptors add WS-Security headers/signatures per WSDL/policy. `wsa:Action`, `wsa:To`, `wsa:RelatesTo`, and permitted `ReferenceParameters` must be populated **before signing** whenever included in signed references. Never assemble `<ds:Signature>` by string concatenation.

### 13.4. Large Payloads and Attachments

Asynchronous responses may carry binary/MTOM payloads. An approved `ReplyTo` does not mean sending unbounded data:

- Define **allowed data types and size caps** per callback registry entry.
- Enforce resource limits on MTOM/XOP, MIME parts, and decoded bytes.
- Never serialize entire SOAP messages for logging, avoiding buffering and leaks.
- Sign/encrypt attachments when required by policy and verify checksums.
- Bound retries and total bytes sent; prevent callbacks from becoming large-file exfiltration channels.

For highly sensitive data, consider **returning an opaque retrieval token or status** and requiring the partner to fetch details over an authenticated API instead of pushing full payloads to sender-declared callback URLs. That design still requires authorization, expiration, and anti-replay controls.

## 14. WSDL, WS-Addressing Metadata, and Callback Contracts

### 14.1. XSD Does Not Express All Addressing Semantics

XSD defines SOAP payload structures, e.g.:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
</ord:SubmitOrderRequest>
~~~

Yet XSD alone does not state whether results return over the HTTP response or which callback URL applies; that belongs to the **message exchange pattern, WS-Addressing metadata/policy, and integration contract**. Thus, generating JAXB classes cleanly does not prove a client handles `ReplyTo`/`FaultTo`.

### 14.2. Items to Agree Upon Up Front with Partners

| Contract question | Explicit decision required |
|---|---|
| SOAP version | SOAP 1.1 or SOAP 1.2, media type, and binding |
| WS-A version | W3C 2005/08 or legacy profile |
| MEP | Synchronous request-response, one-way, or asynchronous callback |
| Anonymous/non-anonymous | Which values are allowed for which operations |
| Action | Action URIs for request, normal reply, and fault |
| `MessageID`/`RelatesTo` | Generation, limits, uniqueness, correlation, and replay policy |
| `ReplyTo`/`FaultTo` | Registrations, allowlist, permissions per principal/tenant |
| `ReferenceParameters` | Valid QNames and whether forwarding is allowed |
| HTTP acknowledgment | Status/Body for async request acceptance |
| Callback authentication | TLS/mTLS, WS-Security keys, identity mapping |
| Data classification | Which payload fields / Fault details may be sent |
| Retry/expiry | Attempt budget, timeouts, dead-lettering, cancellation |
| Version migration | URL/certificate/namespace changes and backward compatibility |

Never rely solely on `wsdl:soap:address` to determine callback targets. `soap:address` identifies the service's listening port; `ReplyTo`/`FaultTo` are addressing properties of individual outbound requests.

### 14.3. SOAP Headers Must Match Namespace and Signatures

An implementation may require:

~~~xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:example:orders:v1/SubmitOrderResponse
</wsa:Action>
<wsa:RelatesTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:uuid:5c0cb8c0-6c96-41b6-9d39-b83042d904b9
</wsa:RelatesTo>
~~~

This is only a **response SOAP Header fragment**. A real callback needs a full SOAP Envelope/Body, the contractual WSDL response global element, contractual actions, and policy-compliant security headers. Never send an HTTP POST containing only these two tags.

### 14.4. Not Every Callback Expects Another SOAP Response

A callback sender may expect an HTTP acknowledgment or a SOAP acknowledgment per contract. If the callback receiver treats that acknowledgment as requiring a **new `ReplyTo`**, a message loop can form.

Clearly define which operations are **terminal notifications**, which expect replies, whether `none` is permitted, and how to separate callback delivery success from **business success**. HTTP 200 from a callback endpoint proves only that the transport/application receiver answered in its own way, not that the partner committed the business outcome.

## 15. Testing Policy, SOAP Dispatch, and Network Egress

A test checking only that a callback URL has valid syntax is **insufficient**. Test caller identity, per-message-type allowlists, SOAP header parsing, and that **zero outbound connections open to rejected targets**.

### 15.1. Pure Java Policy JUnit Tests

Assuming `CallbackDestinationPolicy` from Section 8 is on the test classpath:

~~~java
package com.example.soap.addressing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CallbackDestinationPolicyTest {
    private static final String RESULTS =
            "https://cb.partner-a.example/ws/results";
    private static final String FAULTS =
            "https://cb.partner-a.example/ws/faults";

    private CallbackDestinationPolicy policy;
    private CallbackDestinationPolicy.PolicyKey key;

    @BeforeEach
    void init() {
        key = new CallbackDestinationPolicy.PolicyKey(
                "PARTNER_A", "SUBMIT_ORDER");
        policy = new CallbackDestinationPolicy(
                Map.of(key, Set.of(RESULTS)),
                Map.of(key, Set.of(FAULTS)));
    }

    @Test
    void acceptsRegisteredReplyAndFault() {
        var routing = policy.authorize(
                key, RESULTS, FAULTS, true, false);

        assertEquals(
                CallbackDestinationPolicy.Kind.APPROVED_CALLBACK,
                routing.reply().kind());
        assertEquals(RESULTS, routing.reply().exactUri());
        assertEquals(FAULTS, routing.fault().exactUri());
    }

    @Test
    void rejectsUnknownReply() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.authorize(
                    key, "https://other.example/collect",
                    FAULTS, true, false));
    }

    @Test
    void rejectsUnknownFaultEvenIfReplyIsValid() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.authorize(
                    key, RESULTS, "https://other.example/faults",
                    true, false));
    }

    @Test
    void rejectsHttpAndExtraQuery() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.authorize(
                    key, "http://cb.partner-a.example/ws/results",
                    FAULTS, true, false));

        assertThrows(IllegalArgumentException.class,
                () -> policy.authorize(
                    key, RESULTS + "?next=/internal",
                    FAULTS, true, false));
    }

    @Test
    void defaultsMissingDestinationsToAnonymous() {
        var routing = policy.authorize(
                key, null, null, false, false);

        assertEquals(
                CallbackDestinationPolicy.Kind.ANONYMOUS,
                routing.reply().kind());
        assertEquals(
                CallbackDestinationPolicy.Kind.ANONYMOUS,
                routing.fault().kind());
    }

    @Test
    void defaultFaultStillRequiresSeparateAuthorization() {
        // Omitted FaultTo inherits ReplyTo under this policy.
        // RESULTS is not authorized for Faults and must be rejected.
        assertThrows(IllegalArgumentException.class,
                () -> policy.authorize(
                    key, RESULTS, null, true, false));
    }

    @Test
    void rejectsDifferentPartnerAndNoneInStrictMode() {
        var other = new CallbackDestinationPolicy.PolicyKey(
                "PARTNER_B", "SUBMIT_ORDER");

        assertThrows(IllegalArgumentException.class,
                () -> policy.authorize(
                    other, RESULTS, FAULTS, true, false));

        assertThrows(IllegalArgumentException.class,
                () -> policy.authorize(
                    key, CallbackDestinationPolicy.NONE,
                    FAULTS, true, false));
    }
}
~~~

These are **unit tests for the sample policy**; they do not prove the framework parsed EPRs properly or performed outbound HTTP. In production, `externalReplyAllowed`/`suppressReplyAllowed` must be set server-side per operation/MEP, never supplied by callers.

### 15.2. SOAP Header and Callback Test Matrix

| Input / scenario | Expectation |
|---|---|
| Omitted `ReplyTo` and `FaultTo` | Defaults to anonymous if permitted by binding |
| Anonymous `ReplyTo`/`FaultTo` | Replies via anonymous binding; no callback URL opened |
| `ReplyTo=none` on operation requiring reply | Rejected per operation policy |
| Both Reply and Fault match registry | Both message types permitted under separate permissions |
| Valid Reply, invalid Fault | Reject entire routing; never send error to unknown `FaultTo` |
| `ReplyTo` is link-local/loopback URL | Rejected; no connection opened |
| Spoofed hostname prefix URL | Exact allowlist rejects |
| Unexpected port/path/query | Rejected unless explicitly registered |
| URI with userinfo/fragment | Rejected per callback profile |
| Registered callback HTTP-redirects to internal IP | Auto-follow disabled; egress blocks |
| Registered hostname resolves to private IP | Network policy blocks at connect time |
| Duplicate `ReplyTo`/`FaultTo` headers | Rejected with semantic/WS-A error |
| Legacy WS-A namespace on 2005-only server | Not interpreted as 2005 EPR |
| EPR with unapproved `ReferenceParameters` | Rejected; never forwarded blindly |
| Missing or tampered WS-Security signature on required header | Rejected before business logic |
| Replayed `MessageID` | Deduplicated/rejected per identity/TTL |
| Callback receiver returns 503 | Bounded retries; destination unchanged |
| Callback receiver certificate has wrong SAN | TLS rejects; never disable hostname verifier |
| SOAP callback uses MTOM | Accurate bytes, resource limits, and attachment security enforced |

To prove SSRF protection, tests need an **outbound transport spy or egress gateway**. A SOAP Fault returned to the client does not prove the server did not open a connection to the malicious URL mid-processing.

### 15.3. `MockWebServiceClient` and Network Tests Have Different Scopes

`MockWebServiceClient` is great for testing `@Endpoint`, `@PayloadRoot`, SOAP Headers/Body, and responses inside the Spring application context. Because it opens no real TLS connections or outbound callback HTTP calls, it cannot test DNS rebinding, redirects, hostname verification, or egress rules.

A complete integration test needs an HTTPS test receiver with a valid SAN test certificate, a test-owned destination registry, and network rules blocking other hosts. Verify:

1. A valid request creates **one** outbox job with an approved destination ID.
2. The worker sends the SOAP callback strictly to the registered receiver.
3. `wsa:Action`, `To`, `RelatesTo`, payload QName, and SOAP Faults obey the contract.
4. Callback WS-Security signatures verify when required by policy.
5. Retries do not create duplicate callbacks outside idempotency policy.
6. Raw `ReplyTo`/`FaultTo` and secrets never appear in logs or metrics.
7. For rejected targets, the network spy records **zero outbound attempts**.

Never test SSRF against live metadata services or production internal hosts. Use synthetic addresses and isolated authorized test networks only.

## 16. Diagnosing Common Failures

| Symptom | Possible cause | Check first |
|---|---|---|
| Reply never reaches caller | Receiver supports only sync responses, no callback worker | WSDL MEP and async infrastructure |
| Sent `ReplyTo`, server still replies in HTTP response | Binding requires anonymous or policy forbids external | WS-A policy, anonymous/non-anonymous rules |
| `ReplyTo` unrecognized | Wrong WS-A namespace or EPR shape | QName and WS-A version |
| Valid Reply, Fault rejected by policy | `FaultTo` omitted and inherited `ReplyTo` lacks fault permission | Fault destination registry |
| Server sends Fault to unknown URL | Error handler reads raw `FaultTo` without authorization | Block egress and fix fault-on-fault path |
| Header has duplicate `ReplyTo` | Parser skipped extra header instead of rejecting | Validate cardinality and actor/role |
| Callback hits HTTP 301/302 | Endpoint moved URL or proxy redirected | Disable auto-follow; update reviewed registration |
| Fails in only one region | Regional DNS, TLS cert, or egress firewall differs | Host/SNI/IP/policy per region |
| Callback TLS/hostname error | Wrong SAN/chain/truststore | Verify CA, cert SAN, mTLS |
| WS-Security signature fails | WS-A Header mutated post-signing | Signed references, interceptor order |
| `MessageID` fails to correlate | Missing/duplicate ID or wrong tenant mapping | `RelatesTo`, principal, and TTL |
| Duplicate callbacks | Non-idempotent retry/queue | Outbox ID, deduplication |
| SOAP Fault leaks details | Fault payload includes exceptions/PII | Data classification, fault resolver |
| MTOM callback causes memory pressure | Interceptor buffers attachments | Streaming, limits, spooling/cleanup |

Trace investigations from **SOAP binding/WS-A version → authenticated identity → policy decision → outbox job → actual egress network → TLS/callback SOAP response**. Never randomly tweak XSD, `SOAPAction`, or truststores to mask destination authorization errors.

## 17. Real-World Scenario: `FaultTo` Changed to an Unregistered Target

An asynchronous order service registered for `PARTNER_A`:

~~~text
Reply:
https://cb.partner-a.example/ws/results

Fault:
https://cb.partner-a.example/ws/faults
~~~

A new request carries the right `ReplyTo`, yet `FaultTo` is:

~~~text
https://unregistered.example/collect
~~~

Legacy code checked only `ReplyTo`. When the business service threw an exception, the fault handler used `FaultTo` verbatim to send the SOAP Fault. This both opened an **unauthorized outbound connection** and risked leaking error contents.

### 17.1. Root Cause Analysis

- Authorized only the success reply path, skipping the fault path.
- Transport accepted raw URIs from SOAP Headers instead of approved destination IDs.
- Fault serialization could include sensitive details.
- Outbound network allowed connections to unregistered URLs.
- WS-A Headers could be altered if omitted from mandatory signed references.
- Logs could record raw caller-controlled URLs or exceptions.

### 17.2. Remediation Plan

1. Block all unapproved outbound destinations at egress proxy/firewall.
2. Validate both `ReplyTo` and `FaultTo` before business transactions cause side effects.
3. Enforce policies by authenticated principal, tenant, and operation.
4. Store destination IDs in the outbox, never unverified URIs as transport instructions.
5. Minimize SOAP Fault details; never echo internal exceptions.
6. Prevent fault-of-fault loops and unbounded retries.
7. Where integrity across intermediaries is needed, verify signed WS-A headers per WS-SecurityPolicy.
8. Re-check redirects, DNS, TLS/hostname/mTLS on callback senders.
9. Add tests for malformed/duplicated EPRs, unknown fault URIs, replays, and tenant mismatches.
10. Audit any misdirected data per your organization's incident response process.

### 17.3. Acceptance Criteria

| Criterion | Evidence |
|---|---|
| Unknown `ReplyTo`/`FaultTo` rejected | Unit + SOAP tests |
| Zero network requests sent to unknown URIs | Test egress spy / traffic logs |
| Valid callbacks continue working | HTTPS receiver + WSDL-compatible client |
| Faults expose no PII/tokens/stack traces | Synthetic-secret tests |
| Post-signing WS-A header tampering caught when required by policy | Tampered-message tests |
| Retries/expiry never deliver stale messages | Outbox, deadline, and DLQ tests |

**Lesson:** `FaultTo` is a data-receiving destination too; guard it as strictly as `ReplyTo` rather than treating it as an error-handler afterthought.

## 18. Practice Exercises, Checklists, and Summary

### 18.1. Exercises with Answers

**Exercise 1 — Omitted `ReplyTo` and `FaultTo`**

A SOAP 1.2 request using WS-Addressing 2005/08 declares neither `ReplyTo` nor `FaultTo`. Does the server automatically derive a callback URL from `wsa:To`?

*Answer:* No. Under standard semantics, the reply endpoint defaults to **anonymous**, and the fault endpoint defaults to the reply endpoint. Exact transport response behavior depends on binding/MEP. `To` is the request destination, never automatically the reply target.

**Exercise 2 — Valid `ReplyTo`, Malicious `FaultTo`**

A request from `PARTNER_A` has a registered `ReplyTo` yet points `FaultTo` to `https://other.example/collect`. Should the server run the business logic and block only if a Fault occurs?

*Answer:* No. Authorize **both EPRs up front** before starting any side-effecting business operation. If `FaultTo` is disallowed, reject routing and open no HTTP connection to it, even if the business operation would succeed.

**Exercise 3 — Arbitrary HTTPS URL**

A caller sends `ReplyTo=https://attacker-controlled.example/receive` backed by a valid public CA TLS certificate. May business data be sent there?

*Answer:* Not merely because TLS succeeds. Certificate/hostname verification and recipient authorization are **two separate steps**. The URL must appear in the approved registry for that authenticated partner, tenant, operation, and message type.

**Exercise 4 — Difference Between `anonymous` and `none`**

Do `http://www.w3.org/2005/08/addressing/anonymous` and `.../none` both mean “no callback URL”?

*Answer:* No. `anonymous` denotes an anonymous reply endpoint per binding (usually the HTTP response channel). `none` denotes no message-receiving endpoint under WS-A semantics. Whether `none` is accepted depends on MEP and contract.

**Exercise 5 — Deceptively Valid-Looking URL**

An allowlist uses `startsWith("https://cb.partner-a.example")`. Can `https://cb.partner-a.example.evil.example/ws` slip past?

*Answer:* Yes. String prefixes do not validate hostnames. Use **exact approved URIs** or a strict parser checking host/port/path/query alongside egress policies.

**Exercise 6 — DNS Changes After Validation**

A callback hostname is in the allowlist, yet after job creation its DNS points to an internal IP. Is checking the domain when receiving the SOAP request enough?

*Answer:* No. Enforce egress controls **at connection time**, never trusting cached intake DNS resolutions; block private, loopback, link-local, metadata, and disallowed network ranges while preventing redirect bypasses.

**Exercise 7 — Are Signed Headers Allowed Everywhere?**

A sender uses mTLS and signs the SOAP Body, yet omits `wsa:FaultTo` from signing. Is the client's `FaultTo` path authenticated?

*Answer:* Not yet. mTLS authenticates the peer at transport; signing the Body does not protect unsigned headers. Even when `FaultTo` is validly signed, the server must still authorize destination permissions per partner/tenant/operation.

**Exercise 8 — Caller-Supplied `ReferenceParameters`**

A `ReplyTo` EPR carries `ReferenceParameters` with an arbitrary routing token. Should the server copy every parameter into the outbound response?

*Answer:* No. Accept only QNames and shapes permitted by contract. Check size, trust, signature policy, and whether tokens could act as header controls. Reject unsupported extensions.

**Exercise 9 — Reused `MessageID`**

The same `MessageID` arrives twice, with the second request specifying a different `ReplyTo`. How should it be handled?

*Answer:* Apply identity/tenant scoping and deduplication/replay policy. Never let the second call alter the callback target of an already-processed request. For valid retries, keep correlation/delivery policies deterministic without duplicating side effects.

**Exercise 10 — SOAP Fault Fails Calling `FaultTo`**

A callback fault endpoint returns HTTP 500. Should the server build a new SOAP Fault and keep sending it to the same `FaultTo` until it succeeds?

*Answer:* No. Use bounded retries, backoff, expiration, and dead-letter/internal alerts. Avoid fault-of-fault loops and never switch targets to another sender-proposed URI.

**Exercise 11 — `MockWebServiceClient` Passes**

A Spring-WS unit test passes when `ReplyTo` holds an approved URL. Does that prove the system is fully immune to SSRF?

*Answer:* Not yet. Run **outbound network tests** covering redirects, DNS/private IPs, TLS hostnames, callback receivers, and assert zero HTTP attempts to unapproved URLs. Mock SOAP tests only part of the pipeline.

**Exercise 12 — Another Tenant's `ReplyTo`**

Authenticated Partner A supplies a valid registered `ReplyTo` belonging to Tenant B under the same partner. Should it be sent?

*Answer:* Not unless policy explicitly allows cross-tenant access. The registry must bind **trusted identity + tenant + operation + destination**, not merely a shared partner hostname.

### 18.2. Contract Design Checklist

- [ ] WSDL/binding/WS-Addressing version and MEP explicitly documented per operation.
- [ ] Request, response, and fault `wsa:Action` values aligned with contract.
- [ ] Distinct roles established for `wsa:To`, `ReplyTo`, `FaultTo`, and `RelatesTo`.
- [ ] `anonymous`/`FaultTo` defaults applied per supported WS-A profile.
- [ ] Explicit rules define when `none`/non-anonymous is allowed, without guesswork.
- [ ] All `ReferenceParameters`/extension elements have clear schemas and policies.
- [ ] Version/correlation/retry/acknowledgment contracts agreed with partners.
- [ ] Fault codes/reasons/details and data classifications agreed.

### 18.3. Intake and `ReplyTo`/`FaultTo` Decision Checklist

- [ ] XML parsers and SOAP message factories enforce resource limits and block XXE/DTDs.
- [ ] Headers parsed by **QName namespace URI + local name**, never regex.
- [ ] Duplicate/conflicting WS-A headers and unsupported EPR shapes rejected.
- [ ] Only **trusted principal/tenant/operation** from verified authentication are used.
- [ ] WS-Security signature protection verified on WS-A headers when required by policy.
- [ ] Both `ReplyTo` **and** `FaultTo` authorized independently.
- [ ] Exact callback URIs matched against registry by identity/tenant/operation.
- [ ] Userinfo and non-policy schemes/ports/paths/queries rejected.
- [ ] Network URLs never probed just to “test if callback is valid.”
- [ ] Invalid destinations rejected before business side effects occur.
- [ ] Faults never sent to a rejected `FaultTo` and never cause fault-of-fault loops.
- [ ] Policy errors never echo raw URIs, secrets, or sensitive SOAP details externally.

### 18.4. Outbound Delivery and Security Checklist

- [ ] Outbox stores **approved destination IDs**, never unverified raw URIs.
- [ ] Transport restricts egress network and blocks private/link-local/metadata ranges.
- [ ] HTTP redirects disabled, or every hop re-authorized.
- [ ] HTTPS certificate chains, SAN/hostname verification, and SNI enforced properly.
- [ ] mTLS, WS-Security signing/encryption, and truststores matched per destination policy.
- [ ] `To`/`Action`/`RelatesTo` headers and signed references conform to contract.
- [ ] Responses/Faults data-minimized; MTOM/attachments enforce size caps.
- [ ] Retries enforce budgets, backoff, TTLs, deduplication, and dead-letter handling.
- [ ] Registration suspension/rotation accounted for across pending jobs.
- [ ] Audit metadata logs operation code/destination ID rather than raw SOAP Bodies/Headers.
- [ ] Callback receivers authenticate senders and validate correlation rather than trusting `MessageID` alone.

### 18.5. Testing and Interoperability Checklist

- [ ] Tested `anonymous`, `none`, valid callbacks, and invalid callbacks.
- [ ] Tested valid `ReplyTo` paired with invalid `FaultTo`.
- [ ] Tested cross-tenant and cross-partner unauthorized destinations.
- [ ] Tested duplicate headers, wrong WS-A versions, and unsupported `ReferenceParameters`.
- [ ] Tested tampered signatures and unsigned mandatory addressing headers.
- [ ] Tested URL prefix spoofing, encoded URIs, and unexpected ports/paths/queries.
- [ ] Tested DNS rebinding simulations, HTTP redirects, and invalid TLS SAN/CA certs.
- [ ] Verified **zero outbound connections** when policy rejects a request.
- [ ] Tested callback acknowledgments, retries, crash recovery, TTLs, and duplicate deliveries.
- [ ] Tested SOAP 1.1/1.2, modeled faults, response QNames, and WS-Addressing Actions.
- [ ] Tested MTOM and WS-Security interoperability with independent clients/receivers.
- [ ] Verified synthetic secrets never appear in logs, Fault details, traces, or metrics.

**Key takeaway:** `wsa:ReplyTo` and `wsa:FaultTo` are **sender-proposed message delivery hints**, not authority to steer server network connections. With Spring Web Services, validate version-matched WS-Addressing EPRs, authenticate callers, guard **both destinations independently** via registries/allowlists, prevent SSRF at HTTP egress, and keep SOAP Faults within authorized disclosure limits. Reliable enterprise integrations also require WS-Security, HTTPS/mTLS, an idempotent outbox, correlation, and negative tests proving **unapproved destinations are never contacted**.

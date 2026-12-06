# Signing Outgoing Messages and Choosing Which Parts Must Be Protected

In enterprise SOAP integrations, sending requests over HTTPS does not prove **which parts of the SOAP message were signed by the sender**, whether the signature stays valid across intermediaries, or whether the receiver actually processes **the exact verified content**. A request can carry a SOAP Body, WS-Addressing headers, a Timestamp, tenant metadata, transaction IDs, and attachments. If the application signs the wrong element—or signs only an unrelated header—signature verification can return "valid" while critical data remains exposed to tampering.

This lesson belongs to the **WS-Security** chapter of the **SPRING_WEB_SERVICES** module, along the **contract-first** SOAP development track with XSD/WSDL, JAXB/OXM, endpoints and SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. It focuses on **outbound SOAP message signing** and **accurately choosing which parts must be protected (signed parts)**: the SOAP Body, Timestamp, and security- or routing-relevant SOAP Headers.

We will build a `SubmitPayment` example, dissect XML Signatures in a SOAP Envelope, configure Spring-WS/WSS4J, separate private-key management from verification truststores, enforce signed-parts policies on the receiver, handle MTOM/attachments, and design tests against signature wrapping and replay. Code snippets note version assumptions; **never use real keys, real passwords, or illustrative signatures as cryptographically valid artifacts**.

> **Principle:** do not merely check "is `ds:Signature` present and valid?" Check **who signed, with which key, using which algorithm, which specific XML parts were signed, timestamps/replay, and whether business logic consumes those exact parts**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish HTTPS/mTLS from WS-Security XML Signature, XML Encryption, identity authentication, and authorization.
2. Identify **signed parts** from contracts and threat models: SOAP Body, `wsu:Timestamp`, WS-Addressing, and business headers affecting permissions/routing.
3. Read the structure of `wsse:Security`, `ds:Signature`, `SignedInfo`, `Reference`, `DigestValue`, `SignatureValue`, and `SecurityTokenReference`.
4. Explain ID references, canonicalization, digest/signature algorithms, and the impact of namespace changes when signing XML.
5. Configure outbound signing with `Wss4jSecurityInterceptor`, private keys/certificates, and the list of parts to sign.
6. Separate **outbound signing** configuration from **inbound signature verification** and partner trust policies.
7. Design checks against **signature wrapping**, unsigned elements, replays, invalid timestamps, and weak algorithms.
8. Handle SOAP 1.1/1.2, WS-Addressing, JAXB Bodies, SOAP Faults, and MTOM/attachments with proper interoperability.
9. Write positive/negative test matrices verifying **the exact signed parts**, not merely that a SOAP call succeeded.
10. Operate keys/certificates safely without leaking private keys, tokens, or SOAP payloads into logs.

## 2. Why Sign SOAP Messages?

Suppose a service receives a command:

```xml
<pay:SubmitPaymentRequest
    xmlns:pay="urn:example:payments:v1">
    <pay:requestId>REQ-2026-001</pay:requestId>
    <pay:tenantId>TENANT-A</pay:tenantId>
    <pay:accountId>ACC-100</pay:accountId>
    <pay:amount>2500.00</pay:amount>
    <pay:currency>VND</pay:currency>
</pay:SubmitPaymentRequest>
```

A request may cross gateways, ESBs, or intermediaries before reaching the SOAP server. Common goals include:

- **Integrity:** `amount`, `accountId`, `tenantId`, and other Body elements cannot be altered and still accepted as the original request.
- **Message-level authentication:** the receiver verifies the signature against the public key/certificate of an authorized signer.
- **Protection across intermediaries:** WS-Security signatures bind to the SOAP message rather than a single TLS hop, provided intermediaries avoid unauthorized edits.
- **Routing and context:** when processing decisions rely on `wsa:To`, `wsa:Action`, or a tenant header, those values may also need signing.
- **Anti-replay:** a valid signature on old content can still be replayed; Timestamps, replay caches, idempotency, and timing policies are needed.
- **Verifiable auditing:** systems can log transaction IDs, authenticated signer identities, and safe digests per policy without storing private keys.

**Limitation:** a signature proves the integrity of signed parts and access to the private key; it does not automatically prove the key holder is **authorized** for every operation, does not encrypt data, and does not stop replay without additional controls.

### 2.1. A Case Cryptographically "Valid" Yet Business-Broken

The SOAP Header contains `ctx:TenantContext=TENANT-A`, while the SOAP Body contains `tenantId=TENANT-B`. If the signature covers only the Body, yet the server reads the Header to select the tenant database, an intermediary can alter the unsigned Header and corrupt context.

That is why a policy must never say merely **"Require valid signature"**; it must state **"The Body and all headers trusted for routing/permissions must be signed and must match the authenticated context."** You must also forbid **duplicate headers with the same QName** so one copy is never signed while another is read by business code.

## 3. How WS-Security Differs from HTTPS, mTLS, and XML Encryption

| Mechanism | Protects | Primary guarantee | Does NOT replace |
|---|---|---|---|
| HTTPS/TLS | Network channel between two TLS peers | Confidentiality/integrity on that hop; server auth | Per-message signatures across intermediaries |
| mTLS | TLS channel and client cert | Transport-layer TLS peer authentication | Proving message Body/headers were individually signed |
| WS-Security XML Signature | Signed XML references inside SOAP message | Integrity and proof of signing key possession per trust policy | XML encryption, automatic anti-replay, authorization |
| WS-Security XML Encryption | Encrypted XML elements/parts | Confidentiality of chosen content | Signatures/authentication unless combined |
| Timestamp + replay detection | Message freshness per policy | Limits replay within time window | Body integrity if Timestamp is unprotected |
| Business authorization | Identity, tenant, and business permissions | Permission for operation/resource | Cryptographic integrity of the SOAP message |
| XSD validation | SOAP Body/typed details per contract | XML structure, types, counts, facets | Caller authentication, signature checks, or permissions |

**You may need both TLS and WS-Security**: TLS protects the transport channel while WS-Security protects the message per cross-party policy. Never disable hostname verification because "XML Signature is present"; never drop Body signing because "mTLS authenticated the partner."

### 3.1. Signing Does Not Make XML Confidential

`ds:Signature` adds `DigestValue` and `SignatureValue`, yet the SOAP Body remains **readable XML** without XML Encryption or transport encryption. A validly signed SOAP payload containing account numbers still requires TLS, logging/retention policies, and potentially XML Encryption when crossing intermediaries forbidden from reading the content.

### 3.2. Do Not Conflate Key Possession with Authorization

A signing certificate is useful only when the verifier:

1. Verifies the signature with the right public key.
2. Establishes trust to an approved issuer/certificate/partner.
3. Checks validity dates, key usage, and revocation policies where applicable.
4. Maps identity/trust to permitted roles, tenants, and operations.
5. Ensures the signed Body/header content aligns with that identity and permission.

A valid signature from Partner A's key does not authorize A to act on behalf of every tenant.

## 4. XSD/WSDL Contract for the SubmitPayment Example

Abbreviated schema `payments-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:pay="urn:example:payments:v1"
           targetNamespace="urn:example:payments:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="RequestIdType">
        <xs:restriction base="xs:token">
            <xs:pattern value="REQ-[0-9]{4}-[0-9]{3}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="SubmitPaymentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId"
                            type="pay:RequestIdType"/>
                <xs:element name="tenantId" type="xs:string"/>
                <xs:element name="accountId" type="xs:string"/>
                <xs:element name="amount" type="xs:decimal"/>
                <xs:element name="currency" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitPaymentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId"
                            type="pay:RequestIdType"/>
                <xs:element name="paymentId" type="xs:string"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

The WSDL 1.1 contract defines operation `SubmitPayment`, input part pointing to `pay:SubmitPaymentRequest`, output part pointing to `pay:SubmitPaymentResponse`, document/literal SOAP binding, and action `urn:example:payments:SubmitPayment`.

```text
Business request QName:
  {urn:example:payments:v1}SubmitPaymentRequest

Business response QName:
  {urn:example:payments:v1}SubmitPaymentResponse

SOAP Body:
  {http://schemas.xmlsoap.org/soap/envelope/}Body (SOAP 1.1)

WS-Security Timestamp:
  {http://docs.oasis-open.org/wss/2004/01/
   oasis-200401-wss-wssecurity-utility-1.0.xsd}Timestamp
```

**Valid XSD and valid signatures are two independent checks.** WSDL/XSD do not automatically generate WS-Security Signatures. When a service requires signed parts, parties must agree on policy via WS-SecurityPolicy, integration specs, or explicit profile config, then verify wire messages with tests.

### 4.1. When Business SOAP Headers Are Present

Example extra header:

```xml
<ctx:TenantContext
    xmlns:ctx="urn:example:context:v1">
    <ctx:tenantId>TENANT-A</ctx:tenantId>
    <ctx:channel>FINANCE</ctx:channel>
</ctx:TenantContext>
```

`TenantContext` belongs to a **separate schema/policy**; it is not generated inside the Body XSD above. If the endpoint relies on it for tenant/permission decisions, bind it to the authenticated identity and **sign this header whenever message-level integrity is required**.

### 4.2. Do Not Modify the Body XSD Just to Hold a Signature

`ds:Signature` lives inside `wsse:Security` in the **SOAP Header**, not as a business field like `pay:signature` inside `SubmitPaymentRequest`. Stuffing a custom `signature` string into the Body **is not equivalent to WS-Security XML Signature**, which enforces SignedInfo, Reference, canonicalization, and trust policies.

## 5. SOAP Envelope Model Before and After Signing

Before signing (SOAP 1.1):

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:pay="urn:example:payments:v1">
    <soap:Header/>
    <soap:Body>
        <pay:SubmitPaymentRequest>
            <pay:requestId>REQ-2026-001</pay:requestId>
            <pay:tenantId>TENANT-A</pay:tenantId>
            <pay:accountId>ACC-100</pay:accountId>
            <pay:amount>2500.00</pay:amount>
            <pay:currency>VND</pay:currency>
        </pay:SubmitPaymentRequest>
    </soap:Body>
</soap:Envelope>
```

After signing, a **structural illustration** looks like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    xmlns:pay="urn:example:payments:v1">
    <soap:Header>
        <wsse:Security soap:mustUnderstand="1">
            <wsu:Timestamp wsu:Id="TS-1">
                <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
                <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
            </wsu:Timestamp>
            <ds:Signature>
                <ds:SignedInfo>
                    <ds:CanonicalizationMethod
                        Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#"/>
                    <ds:SignatureMethod
                        Algorithm="http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"/>
                    <ds:Reference URI="#Body-1">
                        <ds:Transforms>
                            <ds:Transform
                                Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#"/>
                        </ds:Transforms>
                        <ds:DigestMethod
                            Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>
                        <ds:DigestValue>BASE64_DIGEST_EXAMPLE</ds:DigestValue>
                    </ds:Reference>
                    <ds:Reference URI="#TS-1">
                        <ds:DigestMethod
                            Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>
                        <ds:DigestValue>BASE64_DIGEST_EXAMPLE</ds:DigestValue>
                    </ds:Reference>
                </ds:SignedInfo>
                <ds:SignatureValue>BASE64_SIGNATURE_EXAMPLE</ds:SignatureValue>
                <ds:KeyInfo>
                    <wsse:SecurityTokenReference>
                        <wsse:Reference URI="#Cert-1"/>
                    </wsse:SecurityTokenReference>
                </ds:KeyInfo>
            </ds:Signature>
        </wsse:Security>
    </soap:Header>
    <soap:Body wsu:Id="Body-1">
        <pay:SubmitPaymentRequest>
            <pay:requestId>REQ-2026-001</pay:requestId>
            <pay:tenantId>TENANT-A</pay:tenantId>
            <pay:accountId>ACC-100</pay:accountId>
            <pay:amount>2500.00</pay:amount>
            <pay:currency>VND</pay:currency>
        </pay:SubmitPaymentRequest>
    </soap:Body>
</soap:Envelope>
```

**Important:** this is an **illustrative XML diagram, not a real signature or cryptographically verifiable WS-Security sample**. Namespace URIs and algorithms are real, yet `DigestValue`/`SignatureValue` are placeholders, `Cert-1` has no matching `BinarySecurityToken`, and transforms/metadata required by a profile may be missing. **Use only WSS4J/XML Security libraries to generate real signatures.**

### 5.1. What Must Be Present in a Real Message?

Per policy:

- `wsse:Security` placed in the SOAP Header for the proper role/node.
- `wsu:Timestamp` with `Created` and `Expires` fitting clock skew/lifetime.
- SOAP Body carrying a reference ID handled per XML ID rules.
- `ds:SignedInfo` containing **one `Reference` per signed part** (or a reference covering the required structure).
- `SignatureValue` computed from the private key using the agreed algorithm.
- `KeyInfo`/`SecurityTokenReference` helping the receiver locate the public key/certificate; reference style follows policy.
- The receiver **not only checks math**, but also certificate trust, time bounds, replay, signed parts, and authorization.

**Never concatenate XML strings above and send them to production.** Rely on frameworks supporting canonicalization, key identifiers, certificate chains, and SOAP version variants.

## 6. Choosing Which Parts Must Be Signed

Replace the question "sign the SOAP Body or the whole Envelope?" with **"which elements, if tampered with, would corrupt reception, routing, security, or business decisions?"**. A sound policy explicitly names QNames or reference paths rather than blindly signing every node "just to be safe" and breaking intermediary compatibility.

| SOAP/message part | Should it be signed? | Why / condition |
|---|---|---|
| **SOAP Body** | **Almost always** for message-secured operations | Protects business request/response, amounts, accounts, related fields |
| **`wsu:Timestamp`** | **Should be signed** when using Timestamps against lifetime tampering | Stops attackers from extending/shortening validity undetected |
| `wsa:To` | When routing/recipient policy relies on it | Blocks altering target inside the message |
| `wsa:Action` | When dispatcher/security relies on Action | Blocks altering logical operation type |
| `wsa:MessageID` | When used for correlation/replay/dedup | Protects message identity |
| `wsa:ReplyTo`/`FaultTo` | When controlling reply or fault delivery channels | Prevents redirecting responses/faults |
| `wsa:RelatesTo` on response | When correlating responses to requests | Prevents correlation mix-ups |
| `ctx:TenantContext` | When affecting tenants, permissions, or data | Protects identity context; source must still be authorized |
| `ctx:BusinessApproval` | When affecting approval workflows | Protects approval meaning |
| `wsse:SecurityTokenReference`/token | Per WS-SecurityPolicy/profile | Binds exact signing identity/token; prevents key/token substitution |
| HTTP `SOAPAction` header | **Cannot be treated as an XML signed part** | Outside SOAP Envelope; cross-check consistency with signed `wsa:Action`/Body and transport |
| HTTP `Host`, request path | Outside standard XML Signature | Protected via TLS, HTTP routing/trust, and gateway policy |
| MTOM/SwA binary attachments | **Must be evaluated separately** if bytes require protection | Requires supported attachment/MTOM signing profile |
| XML namespace prefixes | Never select by prefix string | Policies rely on namespace URI + local name/ID, never hard-coded prefixes |
| Entire `soap:Envelope` | Not by default | Signing exact Body/headers is more controllable and avoids intermediary breakage |

**Signing only the Body** may suffice for a simple operation if all other headers are non-security metadata with no replay risk. For payments or approvals, **Body + Timestamp + specific security/routing headers** is usually a sounder policy. Base final choices on **partner contracts and threat models**, not configuration habit.

### 6.1. Signed Parts Are an Accountability Allowlist, Not Decoration

If a SOAP message carries an unsigned `ctx:TenantContext` while an auth interceptor reads the tenant from it, the server accepts an identity unbound to the signature. Conversely, adding an unused metadata header need not trigger signing; signing headers that intermediaries legitimately update causes interoperability failures. Every header needs an **owner**, **semantics**, an explicit **sign-or-not policy**, and **tests**.

## 7. Sign the Whole SOAP Body or Just the Business Element?

The SOAP Body wraps the business element `pay:SubmitPaymentRequest`. There are two schools of thought:

- **Sign the SOAP Body element**: references `{SOAP-ENVELOPE-NS}Body` (widely supported in WSS4J part selectors), wrapping the Body cleanly per the SOAP processing model.
- **Sign the business payload root**: references `{urn:example:payments:v1}SubmitPaymentRequest` if dictated by profile, while ensuring verifiers/endpoints reject unsigned payloads or sibling business elements of the same name.

In most WS-Security integrations, **signing the Body** is standard because the SOAP Body is what the endpoint dispatches. Signing only a child node while the server accepts alternative wrappers or sibling nodes increases **signature wrapping/element substitution** risk.

**Do not turn this into "sign every descendant with its own Reference"**: an XML Signature reference on an element under proper canonicalization protects its descendants. What matters is that **the verifier checks the exact position/ID of the signed element** and the endpoint consumes that exact node.

### 7.1. SOAP 1.1 and SOAP 1.2 Have Different Body QNames

```text
SOAP 1.1 Body:
{http://schemas.xmlsoap.org/soap/envelope/}Body

SOAP 1.2 Body:
{http://www.w3.org/2003/05/soap-envelope}Body
```

If signed parts specify the SOAP 1.1 namespace while the message factory sends SOAP 1.2, WSS4J may fail to match the Body selector or violate policy. **Never change only `Content-Type`**: update Envelope namespaces, WSDL bindings, and signed-parts selectors together for the target version.

## 8. Why Must `wsu:Timestamp` Be Signed?

A Timestamp can look like:

```xml
<wsu:Timestamp
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="TS-101">
    <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
    <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
</wsu:Timestamp>
```

Timestamps bound message lifetimes. Yet if **the Timestamp is unsigned**, anyone able to edit XML can alter `Created`/`Expires` while the Body signature stays valid. Consequently, whenever Timestamps inform security decisions, policy normally mandates **including Timestamp in signed parts**.

**Signing the Timestamp does not stop replays completely.** An attacker can copy the entire signed request and resend it within the valid window: both signature and Timestamp remain valid. The receiver still needs:

- Reasonable `Created`/`Expires` windows and clock skew.
- Replay detection keyed on message ID, nonce/token/timestamp/digest per profile.
- Signer/tenant identity scoped into replay cache keys.
- **Idempotency** for side-effecting operations like `SubmitPayment`.
- Attempt caps, rate limits, and anomaly auditing.

### 8.1. Who Controls Time?

The sender sets the timestamp from a synchronized clock; the receiver **validates** against its own clock and policy. Never treat sender-supplied `Expires` as an unbounded lifetime. If clock drift causes failures, fix NTP or tune clock skew in a controlled way—never turn off Timestamp validation just to let requests "get through."

## 9. WS-Addressing: When to Sign To, Action, MessageID, and ReplyTo

WS-Addressing headers use standard namespaces per profile (commonly `http://www.w3.org/2005/08/addressing`). Example:

```xml
<wsa:To xmlns:wsa="http://www.w3.org/2005/08/addressing">
    https://partner.example.org/soap/payments
</wsa:To>
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:payments:SubmitPayment
</wsa:Action>
<wsa:MessageID xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:uuid:9f2e-example-id
</wsa:MessageID>
```

This shows header content, **not a complete Envelope**, and MessageID is illustrative. If a gateway routes on `wsa:To` or a backend dispatches operations via `wsa:Action`, those values **must be protected per policy**; signing the Body without signing routing headers leaves destination/operation tampering exposed.

### 9.1. Relationship Between HTTP SOAPAction and WS-Addressing Action

`SOAPAction` (a SOAP 1.1 HTTP header) and `wsa:Action` (a SOAP Header) reside in **two separate places**. An XML Signature on `wsa:Action` **does not sign the HTTP SOAPAction header**. Gateways/endpoints should verify binding consistency and never dispatch operations solely from an HTTP header unbound to signed SOAP content.

### 9.2. ReplyTo/FaultTo Matter If Endpoints Trust Them

In normal request–response calls, responses return over the same HTTP connection. With asynchronous WS-Addressing routing/callbacks, `ReplyTo` or `FaultTo` directs where results/errors go. **If the system honors these headers**, enforce endpoint allowlists/authorization and require header signing per policy; even a signed header **does not** grant unrestricted permission to send data to arbitrary external URLs.

### 9.3. What Should Be Signed on Responses?

When a server signs responses, it typically protects the **SOAP Body**, Timestamp, and headers like `wsa:RelatesTo` when clients correlate responses to requests. Clients must verify the signature issuer and correlation context—not merely mathematical validity.

## 10. Business Headers: Evaluate by Impact, Not Name

Suppose a gateway attaches a header:

```xml
<ctx:PaymentContext
    xmlns:ctx="urn:example:context:v1">
    <ctx:tenantId>TENANT-A</ctx:tenantId>
    <ctx:approvalLevel>2</ctx:approvalLevel>
</ctx:PaymentContext>
```

Policy must answer:

1. **Who creates the header?** Caller, trusted gateway, or server?
2. **Who reads it?** Security filter, tenant resolver, business method, or logging only?
3. **Do its values affect permissions, money, accounts, targets, or operations?**
4. **Can an authorized intermediary modify it?** If so, design role-based message signatures and controlled re-signing.
5. **Can an unsigned copy be accepted?** If not, the verifier must confirm the exact signed instance.
6. **Are its semantics documented in WSDL/policy and checked by clients?**

Never treat a client-supplied `ctx:tenantId` as proof of authenticated identity. Even when **signed**, a header is trustworthy only after the signing identity is verified and authorized for that tenant.

### 10.1. Do Not Sign Data "Expected to Mutate" Across Nodes Without Agreement

Legitimate intermediaries may add tracing headers or update hop-specific metadata. Requiring the original sender to sign those headers guarantees valid intermediary updates will break the signature. Separate:

- **End-to-end protected:** Body, business-critical headers, Timestamp per policy.
- **Hop-by-hop metadata:** HTTP headers/tracing managed at transport/trust zones.
- **Intermediary-signed:** each hop signs its own additions under an explicit policy specifying who signs and verifies.

Never adopt "sign the whole Envelope" as a blanket rule, then break interoperability when proxies touch unrelated SOAP Headers.

## 11. XML Signature Mechanics Inside WS-Security

A `ds:Signature` typically contains:

```text
ds:Signature
  ds:SignedInfo
    ds:CanonicalizationMethod
    ds:SignatureMethod
    ds:Reference URI="#Body-1"
      ds:Transforms
      ds:DigestMethod
      ds:DigestValue
    ds:Reference URI="#TS-1"
      ...
  ds:SignatureValue
  ds:KeyInfo
    wsse:SecurityTokenReference
```

Conceptual steps:

1. Select XML nodes to sign; assign/identify matching IDs (typically `wsu:Id`).
2. Canonicalize each `Reference`'s data per transforms.
3. Compute a digest per Reference (e.g., SHA-256).
4. Canonicalize `SignedInfo`.
5. Use the sender's **private key** to compute `SignatureValue` per signing algorithm.
6. Place signature and key reference/certificate token into `wsse:Security` per profile.
7. Receiver resolves exact References, recomputes digests, verifies `SignatureValue` with public key, and applies **signed-parts/trust/authorization/replay policies**.

### 11.1. Digest vs. SignatureValue

- **DigestValue**: hash of each canonicalized element; not a private-key signature.
- **SignatureValue**: private-key signature over canonicalized `SignedInfo`.
- **KeyInfo/SecurityTokenReference**: hint for locating the key/certificate; its content **does not prove trust**.

A message can carry a valid `SignatureValue` under an unapproved self-signed certificate; the verifier **must reject** whenever certificate/trust policy rejects it.

### 11.2. What Problem Does Canonicalization Solve?

XML allows structurally equivalent text variations: attribute order, namespace declarations, and certain whitespace. **Canonical XML (C14N)** defines a deterministic byte serialization for hashing and signing. WSS4J commonly uses exclusive canonicalization variants per profile.

Even so:

- **Do not assume prefix changes are always harmless to signatures**; namespace declarations and canonicalization context affect canonicalized bytes.
- **Never reformat signed messages** with a DOM pretty-printer or Transformer after signing.
- **Never change whitespace inside payload text nodes** expecting digests to stay intact.
- **Never alter IDs/namespaces/element order** after signing.
- Use standard libraries for transforms; never hand-roll "serialize XML to String then SHA-256."

## 12. ID References and XML Signature Wrapping Risks

When signing the Body, `Reference URI="#Body-1"` usually points to the element with `wsu:Id="Body-1"`. The verifier must resolve **that exact unique element** and guarantee it is **the actual Body processed by the SOAP endpoint**.

A signature wrapping risk (conceptual sketch, not a full exploit payload):

```text
SOAP Header:
    a signed element carrying Id="Body-1"
SOAP Body:
    a different, unsigned business element
Verifier:
    verifies element with Id="Body-1" -> valid
Application:
    processes the unsigned SOAP Body instead
```

Defensive principles:

1. **Never use local-name-only XPath** to pick business nodes; verify namespace URIs and valid position in the SOAP processing model.
2. Reject duplicate IDs or ambiguous ID resolution.
3. Enforce **signed-part coverage**: confirm the actual SOAP Body consumed by the endpoint lies in the signed nodes set.
4. Enforce header `mustUnderstand`/role/actor rules per SOAP.
5. Never pick "the first node named SubmitPaymentRequest" anywhere in the XML tree.
6. Use maintained security libraries and receiver policies; **"signature valid" is insufficient** if business code picks another node.
7. Test that altered Body content, duplicate headers, and unsigned alternatives are rejected.

### 12.1. ID References Are Not Schema Fetch URLs

`URI="#Body-1"` is an **in-document** reference, not an HTTP URL to download schemas. Since XML Signature supports other reference forms, applications must **restrict dereferencing, transforms, and external URIs** by policy—never allowing a partner-sent signature to force the verifier to fetch external resources or pull data outside the SOAP message.

This attack surface is distinct from `xsi:schemaLocation` and requires configuring the XML security engine properly.

## 13. Signing SOAP 1.1 and SOAP 1.2: Never Select Parts by Prefix

SOAP 1.1 uses:

```text
{http://schemas.xmlsoap.org/soap/envelope/}Body
```

SOAP 1.2 uses:

```text
{http://www.w3.org/2003/05/soap-envelope}Body
```

And the WS-Security utility Timestamp is normally:

```text
{http://docs.oasis-open.org/wss/2004/01/
 oasis-200401-wss-wssecurity-utility-1.0.xsd}Timestamp
```

**Line breaks in prose URIs are for readability; when configuring QNames, use one contiguous string with no spaces or newlines.**

For example, a request using prefix `s` instead of `soap` in the same SOAP 1.1 namespace:

```xml
<s:Body
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">
    <p:SubmitPaymentRequest
        xmlns:p="urn:example:payments:v1">
        <p:requestId>REQ-2026-001</p:requestId>
        <p:tenantId>TENANT-A</p:tenantId>
        <p:accountId>ACC-100</p:accountId>
        <p:amount>2500.00</p:amount>
        <p:currency>VND</p:currency>
    </p:SubmitPaymentRequest>
</s:Body>
```

This has the exact same **expanded QName** for Body and payload. WSS4J part selectors should use namespace URIs/local names or standard ID references, never literal `<soap:Body>` text matching.

Never infer from XML prefixes that a signature survives arbitrary rewrites: **QName equivalence** governs schema/routing, whereas **SignatureValue/digests** depend on exact canonicalization.

## 14. Signing Keys, Certificates, and Truststores: Separate Three Responsibilities

A SOAP signer can use a private key in a PKCS#12/JKS keystore or an HSM/KMS via a compatible provider. For outbound signing, the application needs:

- **Private key** controlled by the sender with restricted access.
- **Alias/identifier** locating the signing key in the keystore/provider.
- **Password/unlock callback** when required by key storage.
- **Certificate/public key** paired with the private key per WS-SecurityPolicy.
- **Crypto provider** (e.g., WSS4J `Crypto`) knowing how to retrieve keys/certificates.
- **Rotation** and certificate replacement workflows without leaking key material.

The receiver needs:

- A mechanism to resolve the sender's public key/certificate.
- **Trust anchors/pinning/allowlists** appropriate per partner.
- Validity checks, KeyUsage/EKU policy checks, and revocation if required.
- Controlled **certificate → partner/tenant/role** mapping.
- Support for **multiple certificates** during approved rotation windows without opening blanket trust.
- Rejection of retired keys and disallowed algorithms.

| Component | Role | What must NEVER be done |
|---|---|---|
| Outbound private key | Computes `SignatureValue` | Commit private keys/keystore passwords to Git or logs |
| Signer's certificate/public key | Lets receiver verify | Treat any certificate inside a message as trusted |
| Truststore/anchors | Decides which certificates are trusted | Trust-all / trust any self-signed cert "to pass tests" |
| Key alias | Selects key per partner/operation | Let callers choose aliases from untrusted SOAP Headers |
| Key password callback | Unlocks private key | Return secrets for unknown callback usages |
| Signature algorithm policy | Enforces cryptographic baseline | Allow SHA-1/MD5 or weak algorithms merely for legacy convenience |

**Signing private keys** and **verification truststores** serve two distinct responsibilities. Never place keystore passwords as secrets inside the SOAP Body. Any certificate inside `wsse:BinarySecurityToken` is public metadata that still requires chain/trust checks; its presence never grants access.

### 14.1. Signing and Digest Algorithms

In modern integrations, **SHA-256 digests** and **RSA-SHA256 signatures** with strong keys are a common baseline when supported by both sides and policy. Profiles using ECDSA or RSA-PSS vary in rules and support and must pass interoperability tests before enabling.

Do not force an arbitrary algorithm if a partner supports a specific WS-SecurityPolicy, yet **never downgrade algorithms** upon receiving an untrusted request. Legacy exceptions require formal approval, isolation, sunset dates, and explicit tests.

## 15. Spring-WS/WSS4J: Signing SOAP Requests on the Client

On Spring-WS stacks compatible with Apache WSS4J 2 and Spring Boot 3/Jakarta, a standard interceptor is:

```java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
```

This **WS-Security interceptor** plugs into `WebServiceTemplate`'s client interceptor chain. Verify exact API details against your BOM-resolved Spring-WS/WSS4J versions; avoid mixing legacy `wss4j` packages with `wss4j2` during upgrades.

### 15.1. Illustrative Body + Timestamp Configuration

```java
package org.example.payments.security;

import javax.security.auth.callback.CallbackHandler;

import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class OutboundWsSecurityConfiguration {

    private static final String SOAP11 =
        "http://schemas.xmlsoap.org/soap/envelope/";

    private static final String WSU =
        "http://docs.oasis-open.org/wss/2004/01/" +
        "oasis-200401-wss-wssecurity-utility-1.0.xsd";

    @Bean
    public Wss4jSecurityInterceptor paymentSigningInterceptor(
            Crypto outboundSigningCrypto,
            CallbackHandler signingKeyPasswordCallback) {

        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

        interceptor.setSecurementActions(
            "Timestamp Signature"
        );

        interceptor.setSecurementSignatureUser(
            "payment-client-signing-key"
        );

        interceptor.setSecurementSignatureCrypto(
            outboundSigningCrypto
        );

        interceptor.setSecurementCallbackHandler(
            signingKeyPasswordCallback
        );

        interceptor.setSecurementSignatureKeyIdentifier(
            "DirectReference"
        );

        interceptor.setSecurementSignatureParts(
            "{Element}{" + SOAP11 + "}Body;" +
            "{Element}{" + WSU + "}Timestamp"
        );

        return interceptor;
    }
}
```

This is an **instructional WSS4J2 API configuration sample**: `Crypto` and `CallbackHandler` are injected as separate beans, keeping private keys/passwords out of source code. `payment-client-signing-key` is a **hypothetical alias** that must match your real keystore/provider. `securementSignatureParts` targets **two elements** using WSS4J's `{Element}{namespaceURI}localName` syntax separated by `;`. For SOAP 1.2, update the SOAP Body namespace selector and test against your stack.

**Watch ordering and feature support:** `"Timestamp Signature"` expresses creating Timestamp first and then signing, yet exact semantics depend on engine, version, and outbound policy; inspect the **actual raw SOAP message** to confirm `Reference` entries target both Body and Timestamp. Setting one property on a bean does not prove the full policy succeeded.

### 15.2. Registering the Interceptor with `WebServiceTemplate`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class PaymentClientConfiguration {

    @Bean
    public WebServiceTemplate paymentWebServiceTemplate(
            Jaxb2Marshaller paymentMarshaller,
            Wss4jSecurityInterceptor paymentSigningInterceptor) {

        WebServiceTemplate template =
            new WebServiceTemplate();

        template.setMarshaller(paymentMarshaller);
        template.setUnmarshaller(paymentMarshaller);

        template.setDefaultUri(
            "https://partner.example.org/soap/payments"
        );

        template.setInterceptors(
            new ClientInterceptor[] {
                paymentSigningInterceptor
            }
        );

        return template;
    }
}
```

Configure `Jaxb2Marshaller` and the XSD-generated `SubmitPaymentRequest` separately. **`ClientInterceptor` differs from server `EndpointInterceptor`**; never pass a server `PayloadLoggingInterceptor` into the client array.

When chaining multiple interceptors (WS-Addressing, metadata, signing, logging), **the order of creating/modifying SOAP Headers relative to signing** is critical. Ensure every header requiring a signature exists **before WSS4J computes digests**, and no subsequent interceptor alters signed XML. Framework interceptor/callback ordering varies by stack/version; verify wire output directly.

### 15.3. `SOAPAction` Is Outside the XML Signature

In SOAP 1.1, an app can set `SOAPAction` via callback:

```java
import org.springframework.ws.soap.SoapMessage;

Object result = paymentWebServiceTemplate.marshalSendAndReceive(
    request,
    message -> {
        if (message instanceof SoapMessage soap) {
            soap.setSoapAction(
                "urn:example:payments:SubmitPayment"
            );
        }
    }
);
```

This client call assumes `request` is a JAXB instance and `paymentWebServiceTemplate` is injected. Setting `SOAPAction` **does not sign that HTTP header**. If operation routing requires message-level tamper resistance, add a signed WS-Addressing `Action` and check consistency with binding/Body per policy.

## 16. Implementing `Crypto` and Callbacks Without Exposing Private Keys

Libraries can load PKCS#12/JKS keystores via a `Crypto` provider. Above all, **separate public configuration, credentials, and policies**:

```text
Runtime configuration / secrets manager:
  signingKeyAlias          = payment-client-signing-key
  signingKeyStoreLocation  = protected resource or HSM reference
  signingKeyStoreType      = PKCS12 (if file-backed)
  signingKeyStorePassword  = securely injected secret
  signingPrivateKeyPassword= securely injected secret

Application beans:
  outboundSigningCrypto      -> resolves signing key
  signingKeyPasswordCallback -> returns password only for allowed alias

No secrets in:
  source code, committed YAML,
  exception messages, SOAP Body, structured logs, test fixtures.
```

### 16.1. Alias- and Purpose-Scoped Callback

A WSS4J password callback can look like:

```java
package org.example.payments.security;

import java.io.IOException;

import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;

import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class SigningPasswordCallback
        implements CallbackHandler {

    private final String approvedAlias;
    private final char[] signingKeyPassword;

    public SigningPasswordCallback(
            String approvedAlias,
            char[] signingKeyPassword) {

        this.approvedAlias = approvedAlias;
        this.signingKeyPassword =
            signingKeyPassword.clone();
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (Callback callback : callbacks) {
            if (!(callback instanceof WSPasswordCallback wss)) {
                throw new UnsupportedCallbackException(callback);
            }

            if (!approvedAlias.equals(wss.getIdentifier())
                    || wss.getUsage() !=
                       WSPasswordCallback.SIGNATURE) {

                throw new UnsupportedCallbackException(
                    callback,
                    "Unsupported signing callback"
                );
            }

            wss.setPassword(
                new String(signingKeyPassword)
            );
        }
    }
}
```

**This illustrates alias and purpose scoping on a callback, not a complete secret-storage design.** Different WSS4J providers/callback flows can pass different usage constants during key loading; verify exact `WSPasswordCallback` contracts at runtime. `setPassword` takes a `String` per API so secrets remain in heap memory; keep callbacks/requests out of logs, bound lifetimes, and consider HSM/KMS for higher assurance.

Also guard key-alias selection: never let a SOAP `tenantId` or external `KeyInfo` dictate which private key is used to sign. In multi-partner setups, map **authenticated, authorized targets/tenants** to signing identities via controlled server-side configuration, never self-asserted inputs.

### 16.2. Isolate Keys Across Environments

- **Local/test:** short-lived test keystores containing zero production private keys.
- **Staging:** dedicated keys/certificates, truststores, and permissions.
- **Production:** secret managers/HSMs or hardened keystores with RBAC and rotation.
- **CI:** sign/verify with synthetic test keys; keep keystores/passwords out of build logs.
- **Certificate renewal:** coordinate rotation between both sides; validate new public keys via trust policy rather than disabling validation during cutover.

Never commit `"changeit"` or sample passwords to production YAML. A compromised key may require revocation/rotation and auditing all requests signed under that key.

## 17. Adding Headers to Sign via `securementSignatureParts`

Section 15 signed only **SOAP Body and Timestamp**. When the contract also requires signing `wsa:Action`, `wsa:To`, and `ctx:PaymentContext`, expand the signed-parts list by QName:

```java
private static final String SOAP11 =
    "http://schemas.xmlsoap.org/soap/envelope/";

private static final String WSU =
    "http://docs.oasis-open.org/wss/2004/01/" +
    "oasis-200401-wss-wssecurity-utility-1.0.xsd";

private static final String WSA =
    "http://www.w3.org/2005/08/addressing";

private static final String CTX =
    "urn:example:context:v1";

String parts =
      "{Element}{" + SOAP11 + "}Body"
    + ";{Element}{" + WSU + "}Timestamp"
    + ";{Element}{" + WSA + "}To"
    + ";{Element}{" + WSA + "}Action"
    + ";{Element}{" + CTX + "}PaymentContext";

interceptor.setSecurementSignatureParts(parts);
```

This is a **configuration snippet**, where `interceptor` is the `Wss4jSecurityInterceptor` bean from Section 15. The list works only if the actual request **contains** those headers and WSS4J/WSDL policy supports namespace/local-name selectors as shown. If `wsa:To` is absent when policy mandates it, the system must fail deterministically rather than silently skipping the part or signing a similarly named element elsewhere.

### 17.1. Avoid Overly Broad Selectors

Never write `{Element}{urn:example:context:v1}*` or "any element named TenantContext regardless of namespace" unless clearly specified by API and threat model. Ambiguous selectors lead to:

- Signing the wrong node.
- Missing headers with matching local names in another namespace.
- Failures when partners attach unrelated valid headers.
- Failing to catch duplicate headers/elements.
- Elevated CPU cost proportional to node count.

Keep QName lists as **versioned policy**, never a client-supplied string in requests. Update interoperability tests and partner docs whenever policies change.

### 17.2. Should You Sign the `wsse:Security` Header?

`wsse:Security` contains tokens, Timestamp, Signature, and possibly encryption key references. Do not arbitrarily reference and sign the entire `wsse:Security` block because Signature itself sits inside it and transforms/policies become fragile. Standard WS-Security protects **Timestamps**, **token bindings**, and chosen SOAP Body/headers explicitly. Follow agreed WS-SecurityPolicy/profiles rather than adding a "sign the whole Header" `Reference` hoping it interoperates.

### 17.3. Choosing the Right SOAP Body Namespace

When migrating from SOAP 1.1 to SOAP 1.2:

```java
private static final String SOAP12 =
    "http://www.w3.org/2003/05/soap-envelope";

// When message factory and WSDL binding actually use SOAP 1.2:
String partsSoap12 =
    "{Element}{" + SOAP12 + "}Body"
    + ";{Element}{" + WSU + "}Timestamp";
```

**Never switch the namespace selector while keeping a SOAP 1.1 message factory.** Update HTTP Content-Type `application/soap+xml`, Action bindings, Fault Code/Reason, and SOAP 1.2 role/mustUnderstand together per contract.

## 18. Build Headers First, Sign Later, and Never Edit Signed XML

An outbound Spring-WS request flow:

```mermaid
sequenceDiagram
    participant App as Business code
    participant T as WebServiceTemplate
    participant C as JAXB + Callback
    participant A as Addressing/Header setup
    participant S as WSS4J Signer
    participant H as HTTP/TLS sender
    App->>T: marshalSendAndReceive(request, callback)
    T->>C: Marshal SOAP Body
    C->>A: SOAPAction, To, Action, tenant context
    A-->>T: Message ready for security
    T->>S: Timestamp + Signature
    Note over S: Sign Body + Timestamp + required headers
    S-->>T: Signed SOAP message
    T->>H: Serialize & send over HTTPS
    H-->>T: Response or SOAP Fault
    T-->>App: Verify/handle response per policy
```

The diagram shows **the causal order to enforce**, not a promise of callback execution order across every framework version. In practice, Spring-WS/WSS4J order interceptors, message callbacks, and WS-Addressing differently depending on configuration. Confirm on the **final wire message** that the signature covers all headers and the Body after all legitimate edits.

### Common Ordering Mistakes

| Ordering mistake | Consequence |
|---|---|
| WSS4J signs before `wsa:Action` is added | Action is missing from signature or selector finds nothing |
| Tenant header written after signing | Receiver processes an unsigned header |
| Interceptor modifies `amount` after signing | Digest mismatch; verification fails |
| Gateway pretty-prints/rewrites signed XML | Can alter canonicalized bytes, breaking digests |
| Security registered twice | Duplicate `wsse:Security`/signatures violating policy |
| Callback attaches header with same QName twice | Ambiguous signed/processed header; wrapping risk |
| WS-Addressing and HTTP SOAPAction disagree | Dispatcher/gateway misroutes despite signed Body |

**Solution:** define one clear pipeline, give each header a single owner, write tests asserting header counts/QNames, sign at the right stage, and never mutate signed XML afterward. If a proxy must edit a signed header, redesign the architecture/signing scope rather than turning off validation.

### 18.1. Endpoint Responses Also Have Outbound Signatures

If the server signs SOAP responses, it must likewise marshal the response Body and build signed headers before computing the signature. The client **must verify** inbound signatures per key/trust/policy. Signing requests never implies responses are automatically signed. If the contract mandates two-way message security, configure and test security in both directions.

## 19. Inbound Signature Verification Differs from Outbound Signing

A grave mistake is thinking: **"The client signed the request, so having WSS4J on the server means we can trust it."** The server must configure matching **inbound validation** and enforce a signed-parts policy.

Conceptual sequence:

```text
Incoming SOAP:
    1. Parse SOAP Envelope via hardened XML parser
    2. Locate wsse:Security and token/key references per policy
    3. Verify cryptographic signature and Reference digests
    4. Verify certificate trust / allowed identity
    5. Check Timestamp and replay/idempotency policies
    6. Check Required Signed Parts:
         actual SOAP Body being processed?
         actual Timestamp?
         trusted WS-Addressing/tenant headers?
    7. Map signer identity to authorization rules
    8. Validate XSD/contract and execute business logic
```

Step ordering may vary with framework decryption/verification/validation pipelines; **allow zero business side effects until all security preconditions pass**.

### 19.1. Server Inbound Validation Config Example

```java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class InboundWsSecurityConfiguration {

    @Bean
    public Wss4jSecurityInterceptor paymentValidationInterceptor(
            Crypto trustedPartnerVerificationCrypto) {

        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

        interceptor.setValidationActions(
            "Timestamp Signature"
        );

        interceptor.setValidationSignatureCrypto(
            trustedPartnerVerificationCrypto
        );

        return interceptor;
    }
}
```

This example covers only **declaring validation actions and trusted key material**. It **does not implement full signed-parts coverage, revocation, identity mapping, replay caching, or authorization**. Never assume those two lines (`setValidationActions` and `setValidationSignatureCrypto`) automatically force the SOAP Body to be signed.

On a Spring-WS server, add the interceptor to the `EndpointInterceptor` chain via `WsConfigurer` or equivalent, and verify ordering with validators/callbacks. Requests with malformed XML, no matching endpoint, or HTTP/TLS failures earlier in the stack may never reach the WSS4J interceptor.

### 19.2. Why "Signature Valid" Is Still Not Enough

An XML signature can pass mathematically while:

- Signing only `Timestamp` and **not the Body**.
- Signing a misplaced `Body` while business logic reads a different node.
- Signing the Body while **leaving out tenant/recipient headers** used for authorization.
- Signing with a trusted key in the truststore that **lacks permission** to call `SubmitPayment`.
- Replaying an old signed request still inside the timestamp window.

The server must enforce the set of **required signed elements** and identity/policy, not merely count or verify cryptographic signatures.

### 19.3. Where Is Coverage Enforced?

Depending on your stack, options include:

- **WS-SecurityPolicy/WS-Policy enforcement** if your framework enforces the needed assertions.
- WSS4J's verification/signature data results comparing **validated references** against expected nodes inside a dedicated policy-checking layer.
- Integration tests confirming the server **rejects a valid signature that omits the Body**.
- Supported security-engine defenses against duplicate IDs, wrapping, and element substitution.

Never write custom code scanning `ds:Reference URI` strings to declare the Body signed: rely on **trusted verification results and actual node identity**. Never assume `setValidationSignatureParts(...)` exists in every Spring-WS version; check your actual APIs and policy engine.

## 20. Private Keys, Truststores, and Enterprise Rotation

Outbound, the service may sign with key `payment-client-signing-key` from its keystore. Inbound, the server verifies against a per-partner trust policy. When both requests and responses are signed, the two sides need:

| Role | Key material | Used to |
|---|---|---|
| SOAP client sending requests | Client private key | Sign requests |
| SOAP server receiving requests | Trusted client public key/cert | Verify requests and map permissions |
| SOAP server sending responses | Server private key | Sign responses |
| SOAP client receiving responses | Trusted server public key/cert | Verify responses |
| HTTPS client/server | TLS private keys/trust anchors | Establish/verify TLS channels |
| HSM/KMS | Key handles/signing policies | Protect private keys and audit signing |

A system may share certificates across roles if policy allows, yet **never blindly** reuse TLS keys as WS-Security signing keys. Keep lifecycles, KeyUsage, permissions, and rotation separate to contain blast radius if one key leaks.

### 20.1. Recommended Rotation Workflow

1. Issue new certificate/key in a secure environment with policy-compliant algorithm and usage.
2. Provision/approve the new public key/trust anchor on the partner side.
3. Accept **both old and new keys** during a bounded transition window.
4. Switch outbound signers to the new key via a tested deployment.
5. Monitor signature validation failures, key identifier mismatches, and latency.
6. Retire trust for the old key after in-flight requests and retry windows close.
7. Revoke/remove access to the old key per policy; update runbooks and audit logs.

Never pick new keys from an unverified request's `KeyInfo`. Never auto-import unknown certificates attached by partners into your truststore. If a key is compromised, evaluate replays, message validity, and transactions processed during the exposure window.

## 21. Timestamps, Replay, and Idempotency for `SubmitPayment`

A validly signed SOAP request can still be **re-sent repeatedly**. For `SubmitPayment`, checking only the signature causes duplicate payments.

Same request:

```xml
<pay:SubmitPaymentRequest
    xmlns:pay="urn:example:payments:v1">
    <pay:requestId>REQ-2026-001</pay:requestId>
    <pay:tenantId>TENANT-A</pay:tenantId>
    <pay:accountId>ACC-100</pay:accountId>
    <pay:amount>2500.00</pay:amount>
    <pay:currency>VND</pay:currency>
</pay:SubmitPaymentRequest>
```

When a sender retries after missing a response, distinguish:

- **Message replay attack:** an attacker resends a **verbatim signed SOAP message** to trigger side effects.
- **Legitimate retry:** a client rebuilds/retries the same business operation after timeout using a stable **idempotency key**.
- **New legitimate operation:** a client intends a second transaction despite identical account/amount.

### 21.1. Replay Detection

Policies may rely on `wsu:Timestamp`, `wsa:MessageID`, nonce/token identifiers, signature values, or a safe fingerprint bound to signer identity. The replay cache window must:

- Align with timestamp lifetime and clock skew.
- Scope **per signer/tenant** or appropriate identity boundary.
- Enforce TTLs, entry caps, and explicit behavior when the cache backend is unavailable.
- Prevent races when multiple SOAP server replicas receive the same message concurrently.
- Avoid per-JVM-only caching behind load balancers where replays can hit another replica.
- Emit safe rejection events without logging raw signed Bodies or tokens.

### 21.2. Business-Layer Idempotency

`requestId` must bind to **signer identity/tenant and payload semantics**, with **atomic** deduplication in the database or equivalent transactional layer. A valid retry reusing the same idempotency key can return the stored result (if permitted by policy) without creating a second payment.

Never use `wsa:MessageID` as a business idempotency key when every SOAP retry mints a new MessageID without an explicit contract linking them. One identifies messages/replays; the other identifies business intents.

### 21.3. When a Timestamp Expires Yet the Client Must Retry

The client must generate **a fresh message with a new Timestamp/signature** per policy while keeping **the same business `requestId`** for a retry of the same transaction. Never copy an envelope signed hours ago and edit its Timestamp (that breaks the signature). Never stretch timestamp windows indefinitely just to accommodate retries.

## 22. XML Encryption and Sign–Encrypt Ordering

Some partners mandate **Sign + Encrypt** or **Encrypt + Sign** per WS-SecurityPolicy. Order determines which XML gets signed and how the verifier/decryptor processes it.

| Policy | Concept | What to verify |
|---|---|---|
| Sign then Encrypt | Sign logical content, then encrypt confidential parts | Receiver normally decrypts in order then verifies per profile |
| Encrypt then Sign | Sign encrypted data/ciphertext structure | Signature references and coverage match policy |
| Sign only | Integrity/origin without hiding content | TLS/secret handling still required |
| Encrypt only | Hides selected content | Does not replace signature validation/auth |
| Token + Timestamp + Signature | Time-bound and key-bound | Signed Timestamp, token trust, replay policy |
| Body + Header + Attachment signed | Multi-location integrity | MTOM/attachment profile and transforms |

**Never assume one ordering is "always strongest."** SecurityPolicy/profile, token type, plaintext vs. ciphertext signing, receiver handling, and interoperability dictate the right choice. Signing-then-encrypting when a partner supports only the reverse fails even if both use strong ciphers.

### 22.1. Never Mask PII in Signed Data Before Logging by Mutating the Message

A redaction interceptor might need to mask `accountId` in logs. **Never modify the live SOAP message after signing**, as that breaks digests. Instead:

- Avoid logging entire Envelopes/Bodies in production.
- When diagnostics are needed, build a **redacted observation copy** by QName/policy—never send the redacted copy on the wire.
- Place logging cleanly without leaking private keys, UsernameTokens, or decrypted sensitive plaintext.
- Never assume encrypted payloads make all logs safe: interceptors may have already decrypted content before logging.

## 23. MTOM/XOP and Attachments: Signing the Body May Not Suffice

When SOAP exchanges PDFs, images, or large binaries, XSD payloads often declare `xs:base64Binary` and transmit via **MTOM/XOP**. The wire XML Body may look like:

```xml
<doc:fileContent xmlns:doc="urn:example:documents:v1">
    <xop:Include
        xmlns:xop="http://www.w3.org/2004/08/xop/include"
        href="cid:document-1@example.org"/>
</doc:fileContent>
```

Actual binary bytes live in the MIME part with matching `Content-ID`. **You cannot assume "the PDF is signed" simply because the SOAP Body carries a signature.** Confirm:

1. Does the signature cover the **logical binary value** optimized by MTOM, or only the XML/`cid` tag?
2. Does your security implementation support required **XOP transforms/canonicalization**?
3. Does the partner require **WS-Security SOAP Messages with Attachments Profile** or a specific attachment-signing profile?
4. Is there a signed reference to the binary MIME part per profile?
5. If a gateway converts MTOM ↔ inline Base64, does the signature stay valid?
6. Could an attacker swap the binary part while keeping `xop:Include href` intact and still pass verification? If so, that is a **policy failure**.
7. Are attachment bytes checksum/signature verified and **authorized** for the authenticated tenant?

### 23.1. SwA Differs from MTOM

**SOAP with Attachments (SwA)** packages standalone files inside MIME parts referenced by `cid:` per contract/profile. **MTOM/XOP** is a serialization optimization for logical `xs:base64Binary`. The two mechanisms are not automatically equivalent regarding **what is signed**.

When financial operations require attachment protection:

- Choose an attachment-signing profile supported by both stacks.
- Verify actual MIME bytes and WSS4J attachment callbacks/resource handling.
- Never invent "hand-sign the `cid:...` string" in place of signing binary bytes.
- Cap attachment sizes/counts, verify checksums, enforce Content-ID uniqueness, and manage stream lifecycles.
- Test that **modifying a single byte of the attachment** is rejected per policy.
- Never log raw PDFs or full SOAP Envelopes containing binary data.

### 23.2. Attachment Streams Belong to One Processing Turn

In `WebServiceTemplate` or server requests, attachment streams may tie to transport lifecycles. Never push lazy `DataHandler`/`InputStream` instances onto an async queue to read after the request finishes. For background processing, **copy to protected storage within the request lifecycle**, verify signed content/policy, and only then pass IDs downstream.

A signature returning "valid" while business code reads a different file via a duplicate/unchecked `cid` is a **validated-vs.-consumed mismatch**, analogous to XML signature wrapping.

## 24. WS-Security Faults vs. SOAP Business Faults vs. HTTP Transport Errors

Failures occur across multiple layers:

| Error | Where it originates | Typical response | Should you retry? |
|---|---|---|---|
| Missing `wsse:Security` when required | Security processing | Security SOAP Fault/rejection | Do not retry identical request |
| Signature digest mismatch | WSS4J verification | Security Fault/rejection | No; investigate tampering/canonicalization |
| Untrusted certificate | Crypto/trust validation | Security Fault/rejection | Fix trust/certificate rollout |
| Expired Timestamp | WS-Security validation | Security Fault/rejection | Build fresh message per policy; apply business idempotency |
| Unsigned Body despite valid signature | Signed-parts enforcement | **Must reject** per policy | No |
| Signed `wsa:Action` mismatches Body operation | Routing/authorization policy | Security/contract Fault | Do not retry blindly |
| `SubmitPayment` violates business rules | Endpoint/service | Contract business SOAP Fault | Per business error code |
| XSD-invalid XML Body | Validation interceptor/JAXB | Validation Fault | Fix request |
| HTTP 401/403 before SOAP | HTTP/gateway | May lack SOAP Envelope | Fix credentials/authorization |
| TLS/mTLS handshake fails | Transport | No SOAP Fault | Fix certificate/hostname |
| Read timeout after sending | Transport | Outcome indeterminate | Retry only with idempotency/reconciliation |

### 24.1. Never Reveal Overly Detailed Security Failure Reasons to Callers

A safe SOAP Fault may indicate the category "message security validation failed," never returning private key aliases, truststore entry lists, expected digests, stack traces, or token contents. In access-controlled internal logs, record stable event codes and correlation IDs instead of dumping full XML Signatures/UsernameTokens.

### 24.2. SOAP 1.1/1.2 Differ in Fault Representation

SOAP 1.1 Faults use `faultcode`/`faultstring`/`detail`. SOAP 1.2 uses `Code`/`Reason`/`Detail` with Sender/Receiver classification and distinct HTTP bindings. Security tests must check **both response structure and secret-free content**, never assuming every security failure returns HTTP 500.

### 24.3. Failures Before the Endpoint

HTTP 401, TLS failures, SOAP Envelope parser errors, missing endpoint mappings, or security-interceptor rejections occur **before `@Endpoint` runs**. `@SoapFault` on business exceptions never handles all of these. Add transport/security metrics and assert **zero endpoint side effects** on invalid signatures.

## 25. Interoperability Between Spring-WS/WSS4J and Partners

When two SOAP stacks both claim "WS-Security Signature support" yet fail to interoperate, the cause is usually **policy details**, not XML Signature itself.

| Detail | Questions to align on |
|---|---|
| SOAP version | SOAP 1.1 or 1.2? How is Body QName signed? |
| WS-Security profile | WSS version, WS-I Basic Security Profile, WSS4J policy? |
| Token | X.509 BinarySecurityToken, IssuerSerial, Thumbprint, KeyIdentifier? |
| Key reference | DirectReference / IssuerSerial / SKI per profile? |
| Algorithms | RSA-SHA256, SHA-256 digest, which canonicalization/transforms? |
| Timestamp | Required or not, lifetime/clock skew bounds? |
| Signed parts | Body, Timestamp, wsa:To, Action, MessageID, custom headers? |
| XPath/ID rules | Duplicate ID rejection and signed Body enforcement? |
| Signing order | Timestamp before Signature? Encryption order? |
| Encryption | Which Body/headers encrypted, AES modes, key wrapping? |
| Attachments | MTOM/SwA byte signing per which profile? |
| Responses | Does server sign responses? Does client validate? |
| Trust | Certificate chain/pinning, expiry/revocation, rotation window? |
| Replay | Cache window, IDs, nonces, idempotency semantics? |
| Error handling | Which SOAP Fault details return, HTTP status, timeouts? |

### 25.1. Do Not Pick `KeyIdentifier` by Preference Alone

`DirectReference` points receivers to an embedded certificate token in the message; `IssuerSerial`/`SubjectKeyIdentifier` or other profiles rely on keystore/trust config. **No single option fits every partner.** Verify accepted key identifier types, certificate chains, and security policies. A certificate appearing inside a SOAP Header does not prove it is trusted.

### 25.2. Canonicalization and Namespaces Across Gateways

Some ESB gateways may:

- Add SOAP Headers or update Addressing.
- Translate between SOAP 1.1 and 1.2.
- Rewrite namespace declarations or re-serialize XML.
- Convert MTOM ↔ inline Base64.
- Strip or alter `mustUnderstand`/role/actor.
- Rewrite URIs/actions while routing.

If edits touch **signed data**, signatures break. Carve out intermediary-editable regions or establish a verify-and-re-sign flow via a **trusted intermediary**. Never tell clients to disable signature validation "to satisfy the gateway."

### 25.3. Keep WSDL/XSD and Policy Versions Synchronized

Changing a Body QName from `v1 → v2` while leaving signature part selectors on `v1` causes signing the wrong region or signer failures. When bumping versions, verify:

- WSDL input/output QNames and SOAP version.
- Generated JAXB root QName.
- WSS4J signed-parts expressions.
- WS-Addressing Action URI.
- Certificate/trust role mappings.
- SOAP Fault behavior and clients generated from the live WSDL.
- Tests blocking unsigned Bodies and wrong QNames.

## 26. Testing: Assert More Than "SOAP Request Succeeded"

### 26.1. Unit Testing Signing Configuration

Unit tests should confirm:

- WSS4J interceptor bean configures `Timestamp Signature` outbound actions.
- Key alias is explicitly configured and never taken from request XML.
- `securementSignatureParts` mandates Body + Timestamp plus required operation headers.
- Crypto/password callbacks use test-only material and leak zero secrets.
- Client interceptor chain includes the signer exactly once.
- SOAP 1.1/1.2 message factory matches QName selectors.

Still, **asserting Java setter values does not prove a valid signature**. To verify cryptography and signed parts, build real SOAP messages via the library and verify them with an independent verifier or server validation policy.

### 26.2. Inspecting Signed Messages After Marshalling

For `WebServiceTemplate` clients, `MockWebServiceServer` inspects request Bodies/responses with WSS4J active in the test context. However, `payload(...)` matchers focus on **logical SOAP Bodies** and do not assert `wsse:Security` or signed references.

Conceptual test example:

```java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;

MockWebServiceServer mock =
    MockWebServiceServer.createServer(paymentWebServiceTemplate);

mock.expect(payload(new StringSource("""
    <pay:SubmitPaymentRequest
        xmlns:pay="urn:example:payments:v1">
        <pay:requestId>REQ-2026-001</pay:requestId>
        <pay:tenantId>TENANT-A</pay:tenantId>
        <pay:accountId>ACC-100</pay:accountId>
        <pay:amount>2500.00</pay:amount>
        <pay:currency>VND</pay:currency>
    </pay:SubmitPaymentRequest>
    """)))
    .andRespond(withPayload(successResponseXml));

paymentClient.submitPayment(request);

mock.verify();
```

This is a **test fragment**, not a standalone compilable JUnit class: `paymentWebServiceTemplate`, `successResponseXml`, `paymentClient`, and JAXB `request` belong to the test fixture. It checks the Body contract; to verify signatures, add a **message-level security matcher/verifier** or integration test using an independent WSS4J receiver.

### 26.3. Separate Key Trust Tests from Signing Success Tests

Use at least two test keystores/certificates:

- **Client A**: valid private signing key whose public cert is trusted by the verifier.
- **Client B**: different private key producing a **mathematically valid** signature whose certificate is absent from trust policy.

Test B must fail. That catches "WSS4J validates signatures mathematically yet the service trusts any signer." Never simplify tests by disabling certificate validation.

## 27. Positive/Negative Test Matrix for Signed Parts

| ID | Condition | Expected outcome |
|---|---|---|
| P01 | SOAP Body and Timestamp properly signed | Signature and signed-parts policy pass |
| P02 | Body uses alternate prefix with valid QName, properly re-signed | Verifier passes per canonicalization/profile |
| P03 | Body + `wsa:Action`/`To` per policy | Routing headers properly protected |
| P04 | Signed `TenantContext` and authorized signer for tenant | Authorization passes |
| P05 | Signed response from trusted server | Client verifies response and receives typed JAXB result |
| P06 | New certificate inside rotation window | Verifies via transition allowlist |
| P07 | SOAP 1.2 with SOAP 1.2 Body selector | Signature coverage matches Envelope version |
| P08 | Retry with fresh timestamp/signature, same business `requestId` | Replay/idempotency handles per policy; no duplicate payment |
| N01 | One byte altered in SOAP Body after signing | Digest/signature verification fails |
| N02 | Timestamp altered after signing | Signature/validation fails |
| N03 | Valid signature covering **only Timestamp** | Signed-parts policy rejects |
| N04 | Valid signature omitting required `TenantContext` | Policy rejects |
| N05 | Valid signature omitting contracted `wsa:Action` | Policy rejects |
| N06 | Signature using untrusted certificate | Trust validation fails |
| N07 | Valid cert yet signer unauthorized for `TENANT-A` | Authorization fails |
| N08 | Two nodes sharing the same `wsu:Id` | Ambiguous ID/signature wrapping rejected |
| N09 | Signature references Header node while different Body is processed | Unsigned/wrong Body rejected |
| N10 | Wrong SOAP Body namespace / unmatched Body selector | Signing/verification/contract fails |
| N11 | Expired Timestamp or `Created` beyond future skew | Validation fails |
| N12 | Exact signed envelope replayed within valid window | Replay policy rejects when required |
| N13 | Disallowed SHA-1/MD5 algorithm | Algorithm policy rejects |
| N14 | `KeyIdentifier` differs from partner profile | Interoperability/security fails |
| N15 | Interceptor alters Body after signer runs | Digest mismatch |
| N16 | HTTP `SOAPAction` altered while signed Action/Body valid | Routing consistency check catches mismatch |
| N17 | MTOM attachment bytes altered while XML reference untouched | Signed-attachment policy rejects |
| N18 | Missing/duplicate MTOM attachment `Content-ID` | MIME/attachment processing rejects |
| N19 | Duplicate tenant or Addressing Action SOAP Header | Ambiguity rejected per policy |
| N20 | TLS/mTLS failure before SOAP | No business SOAP Fault expected |
| N21 | Unsigned business Fault from endpoint when responses require signing | Client rejects per response policy |
| N22 | Concurrent requests sharing mutable token/alias state | Test catches cross-talk; design must be stateless |
| N23 | Revoked key after rotation | Trust/revocation policy rejects |
| N24 | Raw SOAP logging leaks `KeyInfo`/tokens/PII | Privacy test fails |

**Key point of N03–N09:** **passing signature verification must never be equated with passing signed-parts policy**. Tests checking only `boolean signatureValid` miss all of these.

## 28. Integration Testing Against a Real SOAP Server

Mock tests validate JAXB and message fragments, yet never replace **real HTTP/TLS/SOAP message factories and security stacks**. An integration suite should send requests from a `WebServiceTemplate` client to a WSS4J-secured server.

### 28.1. Positive Test Flow

1. Create dedicated test keystores/certificates and a truststore trusting only the test client.
2. Client marshals `SubmitPaymentRequest` per XSD and attaches required headers.
3. WSS4J signer generates `Timestamp` and signs Body + required headers.
4. Server receives over HTTP/TLS and runs WSS4J verification per trust policy.
5. Policy layer confirms verified signed nodes match **actual processed Body/headers**.
6. Server validates XSD and authorization, returning `SubmitPaymentResponse`.
7. When contracted, server signs response and client verifies.
8. Assert `requestId`, `paymentId`, and outcomes without logging raw signed Envelopes.
9. Verify signature-validation/timestamp/trust metrics without recording private keys.
10. Verify connections, streams, and crypto resources close cleanly afterward.

### 28.2. The Most Critical Negative Test Flow

Build a request **validly signed only over Timestamp** with a completely unsigned SOAP Body. If the server executes `SubmitPayment`, that is a policy breach **even though `SignatureValue` is cryptographically valid**. Assert:

```text
signature math:       VALID for its references
required Body sign:   MISSING
expected outcome:     REJECT
business side effect: NONE
```

Similarly, build a request with a signed Body and an unsigned, tampered `TenantContext`. If the server reads tenant from that header, it must **reject**. Never rely solely on SOAP Fault strings: assert business services never ran/committed.

### 28.3. Scoping Errors in Tests

Some errors fail before `@Endpoint` at HTTP auth, TLS, XML parsing, or the WS-Security interceptor. Tests should assert the right rejection layer rather than demanding identical SOAP Fault shapes for every error.

## 29. Thread Safety and Performance of Outbound Signers

A `WebServiceTemplate`, WSS4J interceptor, and `Crypto` provider can be shared beans depending on API/version and provider contracts. However, **never store `currentRequest`/`currentTenant`/`currentAlias`/`currentSoapMessage` in mutable singleton fields**.

Anti-pattern example:

```java
class UnsafeSignerState {
    private String currentTenant;
    private String signingAlias;

    void prepare(String tenant, String alias) {
        this.currentTenant = tenant;
        this.signingAlias = alias;
    }
}
```

Thread A prepares `TENANT-A`, then Thread B overwrites `TENANT-B` before A signs. Result: **mixed signing identities and potential cross-tenant leakage**.

Proper approach:

- Instantiate SOAP requests, callbacks, and extractors **per invocation**.
- Resolve signer identity via **dedicated client beans or protected request context**, never mutable global fields.
- When partners have distinct keys/policies, configure **separate client templates/interceptors per partner**.
- Cache configured metadata/schemas/JAXB contexts; never share non-thread-safe mutable `Marshaller`/`Unmarshaller` instances across threads.
- Verify thread safety and state isolation in callback handlers and providers.
- For hardware crypto/HSMs, cap concurrency and set signing timeouts rather than stalling server threads indefinitely.
- Never cache mutable `SoapMessage` or `ds:Signature` objects "to save CPU" and reuse across requests.

### 29.1. Cost of SOAP Signing

Outbound signing involves canonicalization, hashing multiple XML elements, private-key signing, and token/certificate insertion. Large Bodies raise CPU/buffer costs; MTOM attachment coverage adds binary-processing overhead.

Monitor:

- p50/p95/p99 latency for marshal, sign, send, and verify.
- Signed SOAP messages/sec per operation.
- Signature failures by category (digest, trust, timestamp, missing part, algorithm).
- Thread/crypto provider queues and HSM key/signing latency.
- Heap/GC pressure when signing large SOAP Bodies or attachments.
- Retry/replay rejections and retry rates.
- Connection pool leased/pending counts and transport timeouts.

Never optimize by dropping the Body signature; if performance lags, review payload sizes, MTOM, crypto providers, contract design, and scaling—**never weaken signed-parts policies without formal risk review**.

## 30. Logging, Auditing, and Safe Error Responses

WS-Security messages can contain:

- Certificates, key identifiers, signature values.
- UsernameTokens, nonces, timestamps.
- SOAP Bodies holding PII, amounts, account IDs.
- SOAP Headers holding tenant/approval/WS-Addressing metadata.
- Binary MIME attachments.

**Never turn on `SoapEnvelopeLoggingInterceptor` or raw HTTP body logging in production just to inspect `ds:Signature`.** Centralized log pipelines replicate data with longer retention and broader access than transactional databases.

Safe outbound event:

```text
event=soap_signature_outbound
service=payments
operation=SubmitPayment
partner=trusted-partner-A
contractVersion=payments-v1
signedPartsPolicy=Body+Timestamp+Action+TenantContext
signerAliasRef=client-key-v3
signatureAlgorithm=RSA-SHA256
result=SIGNED
durationMs=11
correlationId=corr-7f13
```

This is a **hypothetical log schema**, not Spring-WS default logging. `signerAliasRef` can be a non-sensitive internal reference per policy containing zero private keys/passwords. If aliases themselves are sensitive, use stable internal IDs or redaction.

Safe inbound event:

```text
event=soap_signature_validation
partner=trusted-partner-A
requiredPartsVerified=true
timestampAccepted=true
trustAccepted=true
authorizationAccepted=true
outcome=ACCEPTED
correlationId=corr-7f13
```

**Never log a single `signatureValid=true` boolean** while ignoring required parts/trust/authorization. Equally, never log raw XML Signature library exceptions containing XML fragments or keystore paths. Emit stable error codes and correlation IDs.

### 30.1. Legal Auditing Is Not Debug Logging

Some domains require retaining transaction evidence. When archiving signed SOAP messages for audit, use **a dedicated archive store** with encryption-at-rest, access controls, integrity protection, retention schedules, legal/privacy grounding, and replay-safe controls. Never treat console logs as legally admissible archives.

## 31. Diagnosing Rejected SOAP Signatures

| Symptom | Possible cause | What to check |
|---|---|---|
| WSS4J cannot find Body to sign | Wrong SOAP 1.1/1.2 namespace selector | Check Envelope namespace and `securementSignatureParts` |
| Timestamp present without Reference | Timestamp created yet omitted from signed parts | Inspect `SignedInfo` references |
| `SignatureValue` present yet server rejects unsigned Body | Wrong header/ID signed; coverage policy failed | Compare validated references with actual SOAP Body |
| Digest mismatch | Signed XML mutated afterward, or C14N mismatch | Check interceptor order / gateway rewrites |
| Untrusted certificate | Truststore lacks signer or invalid chain | Check trust policy; never disable validation |
| `KeyIdentifier` unrecognized | DirectReference/IssuerSerial/SKI profile mismatch | Align WS-SecurityPolicy with partner |
| Expired Timestamp | Clock skew, queued request, short TTL | Check NTP, policy, latency; never widen indefinitely |
| Signature algorithm rejected | SHA-1/disallowed algorithm or transform | Check algorithm suite and WSS4J configuration |
| `SOAPAction` differs from signed `wsa:Action` | Inconsistent HTTP/WSA headers | Check callbacks, gateway, action bindings |
| Valid Body signature yet wrong tenant | Unsigned tenant header or bad identity mapping | Check signed header and authorization |
| Passes locally yet fails through gateway | Gateway alters namespaces, headers, or XML | Capture synthetic wire pre/post gateway |
| Unsigned response passes yet signed fails | Client lacks inbound verification trust/keys | Configure response verification policy |
| Enabling MTOM breaks signatures | Incompatible XOP transforms/attachment coverage | Check MTOM profile, bytes, signed references |
| Valid signature yet operation replayed | Missing timestamp window or replay/dedup | Enforce replay cache and idempotency key |
| Fails only when two tenants send concurrently | Mutable interceptor/callback state | Isolate client policies/keys; test concurrently |
| Duplicate `wsu:Id` or body wrapping | Ambiguous reference selection | Reject; upgrade verifier library |
| HTTP 401/mTLS fails before SOAP | Transport authentication | Check TLS/client certificate; do not edit `SignedInfo` |
| Client receives no SOAP Fault | Early transport/parser/security failure | Check HTTP status, Content-Type, response path |

### Step-by-Step Debugging Workflow

1. Confirm request crossed TLS/mTLS with right URI, HTTP, and SOAP version.
2. Confirm XSD root QName/operation and WS-Addressing Action match the contract.
3. Verify `wsse:Security` is sent and Timestamp conforms to policy.
4. Inspect `SignedInfo/Reference` entries for **Body + required headers** on the actual message.
5. Verify each Reference resolves to **the exact node** with zero duplicate IDs.
6. Verify algorithm suite, canonicalization, digests, and key identifiers per profile.
7. Verify signer certificate trust/validity/authorization; never blindly trust embedded certs.
8. Verify timestamp/replay cache and business idempotency.
9. Check whether any interceptor/gateway mutates XML after signing.
10. With MTOM, check attachment bytes, Content-ID, and signed-attachment policy.
11. Separate security Faults, business Faults, and HTTP/TLS transport errors.
12. Add a negative regression test for the exact failure instead of flipping security flags until tests "pass."

## 32. Practice Exercise: Choosing Signed Parts for Three Operations

**Context:** A financial platform exposes three SOAP operations with different rules:

- `GetBalance`: read-only balance query; no business Headers besides `wsa:Action`; response carries sensitive data.
- `SubmitPayment`: side-effecting; SOAP Body carries amount, account, and `requestId`; Headers carry `wsa:To`/`Action`/`MessageID` and `ctx:TenantContext`; policy requires Timestamp.
- `UploadPaymentDocument`: sends a PDF via MTOM; Body holds document metadata and `xop:Include`, while binary bytes live in a MIME part.

### 32.1. Policy Analysis

| Operation | Minimum signed parts per lesson assumptions | Additional checks |
|---|---|---|
| `GetBalance` | Request Body + Timestamp when signed requests required | Sign response Body if contracted; TLS/Encryption for confidentiality |
| `SubmitPayment` | Body + Timestamp + Action/To + TenantContext; MessageID per replay policy | Signer authorization, replay cache, atomic idempotency |
| `UploadPaymentDocument` | Body + Timestamp + mandatory business headers | **Sign binary attachment** per profile if end-to-end file integrity is needed |

This is a **discussion sample policy**, not a substitute for a partner-signed WS-SecurityPolicy. For `GetBalance`, sign WS-Addressing Action if it drives routing; for uploads, sign `wsa:To` if it affects routing.

### 32.2. Implementation Tasks

1. Generate JAXB request/response types from XSD and align with WSDL SOAP binding.
2. Inventory header/body fields used by the server for authorization/routing decisions.
3. Design signed-parts policy by QName, never XML prefix.
4. Configure outbound `Wss4jSecurityInterceptor` with test key alias and appropriate `Crypto`.
5. Add Timestamp and Body to signature parts, then add mandatory headers.
6. Configure inbound validation trust policy on the test server.
7. Add **required signed-parts coverage** enforcement beyond cryptographic signature validity.
8. Test request signing only Timestamp → must be rejected.
9. Test modifying `amount` after signing → must be rejected.
10. Test modifying `ctx:TenantContext` after signing → must be rejected if header is required.
11. Test duplicate IDs and wrapping → must be rejected.
12. Test expired Timestamp and exact message replay → must be rejected.
13. Test Client B using an untrusted certificate → must be rejected.
14. Test client accepting a validly signed response from the right server.
15. Test separate SOAP 1.1/1.2 signed Body selectors if the service supports both.
16. Test flipping one byte in an MTOM binary → must fail signed-attachment policy.
17. Test concurrent multi-tenant requests with zero key/alias/token mix-up and zero duplicate side effects.
18. Test key rotation windows, safe security Faults, and secret-free logs.

### 32.3. Self-Check Questions

1. Does HTTPS replace WS-Security XML Signature when SOAP traverses multiple intermediaries?
2. Does `ds:Signature` automatically protect every node in the SOAP Envelope?
3. Why can signing only Timestamp without the Body still yield a mathematically valid signature?
4. Why should Timestamp be signed?
5. Does signing Timestamp automatically prevent a request from being replayed within the same time window?
6. If `wsa:To` selects the endpoint, should it be signed?
7. Is HTTP `SOAPAction` covered by an XML Signature over `wsa:Action`?
8. Does a client-sent, signed `ctx:TenantContext` automatically grant permission for `TENANT-A`?
9. Is a certificate inside `wsse:BinarySecurityToken` automatically trusted?
10. Distinguish a private signing key from a certificate truststore.
11. If SOAP 1.2 Body uses a different namespace than SOAP 1.1, does the old selector still work?
12. Why is changing XML prefixes after signing not guaranteed to be safe?
13. Once `Reference URI="#Body-1"` verifies, what else must the server check?
14. Does signing the SOAP Body guarantee the PDF in an MTOM attachment is signed?
15. Why does a `SubmitPayment` retry need business idempotency, not just a Timestamp?
16. Is a verifier checking only signature math without checking the signed Body safe enough?
17. If a gateway edits a signed header, is disabling signature validation the solution?
18. When a partner reports a digest mismatch, why should you avoid logging full production Envelopes?

### 32.4. Reference Answers

| Question | Short answer |
|---|---|
| 1 | No; TLS is channel protection, whereas XML Signature is message-level and signed-parts protection. |
| 2 | No; only nodes covered by `Reference`/policy. |
| 3 | The signature can match its own references even if the Body is excluded from the list. |
| 4 | To prevent attackers from altering `Created/Expires` while keeping the Body signature valid. |
| 5 | No; a replay cache and business-level idempotency are required. |
| 6 | Yes, when routing/recipient decisions depend on it. |
| 7 | No; it is an HTTP header outside SOAP XML and needs a consistency check. |
| 8 | No; the signing identity must be authenticated and authorized for that tenant. |
| 9 | No; trust chain/pinning/authorization policies are required. |
| 10 | Private keys sign outbound; truststores/public keys verify inbound signers. |
| 11 | No; update the QName selector, SOAP binding, and message factory. |
| 12 | Canonicalization and namespace context can alter digests. |
| 13 | The Reference must resolve to the exact SOAP Body consumed by the endpoint, with no ambiguous IDs/wrapping. |
| 14 | No; sign logical binaries/attachments per the appropriate profile. |
| 15 | Timeouts/retries can execute a transaction twice even when messages are valid. |
| 16 | No; it lacks signed-parts coverage, trust, authorization, and replay checks. |
| 17 | No; fix the architecture, signing scope, or use authorized intermediary verify-and-re-sign. |
| 18 | Raw logs can expose tokens, financial data, certificates/signatures, and PII. |

### 32.5. Advanced Challenge

One partner uses SOAP 1.1 with `DirectReference`; another uses SOAP 1.2 with `IssuerSerial`. Both invoke `SubmitPayment` yet enforce different signed-header policies. Design **two SOAP client beans** with:

- Explicit JAXB/contract versions and SOAP message factories.
- Per-partner Crypto, key identifiers, and parts expressions.
- Independent truststores and response verification policies.
- Shared business-operation replay/idempotency semantics.
- Zero shared mutable current-partner/current-alias state across calls.
- Per-partner test matrices including wrong-signer, cross-tenant, and wrong-SOAP-version cases.
- Certificate rotation runbooks and secret-free audit logging rules.

## 33. Pre-Production Checklist Before Enabling Outbound SOAP Signing

- [ ] XSD/WSDL/QName contracts and SOAP 1.1/1.2 bindings are aligned.
- [ ] Threat model explicitly identifies which data/headers govern business security.
- [ ] `wsse:Security` is generated per the partner's exact WS-Security profile.
- [ ] `Timestamp` uses a bounded lifetime and **is signed** when informing security decisions.
- [ ] **Actual SOAP Body** is a mandatory signed part, not just any `ds:Signature`.
- [ ] `wsa:To`, `Action`, `MessageID`, and `ReplyTo`/`RelatesTo` are signed when required by policy.
- [ ] Custom tenant/authorization headers are signed **and** bound to signer identity.
- [ ] Signed-parts list uses exact namespace URIs/local names/IDs, never prefixes.
- [ ] `SignedInfo` References verify exact IDs and consumed nodes with zero duplicates/wrapping.
- [ ] Signature/canonicalization/digest algorithms meet current policy with no unapproved downgrades.
- [ ] Private keys/certificates are managed in keystores/HSM/KMS; secrets are never logged or committed.
- [ ] KeyIdentifiers, certificate chains, trust anchors/pinning, validity, revocation, and rotation are tested.
- [ ] Inbound WS-Security validation verifies **cryptographic signature + required parts + trust + authorization**.
- [ ] Replay caches and timestamps/clock skew are bounded; payment retries enforce idempotency.
- [ ] Both WS-Security and TLS/mTLS are verified at their proper boundaries.
- [ ] **Response** signature verification is enabled if contracted.
- [ ] WS-Security `EncryptedData` and protection order match partner policy when Encryption is used.
- [ ] MTOM/SwA binary attachments are signed/verified when file-protection policies apply.
- [ ] XML parsers, external entity/schema access, and MIME size limits are hardened.
- [ ] No interceptor/gateway modifies signed XML post-signing outside policy-permitted transforms.
- [ ] SOAP Faults/security errors hide stack traces, key alias secrets, expected digests, and raw credentials.
- [ ] Mock tests check Bodies; integration tests verify live `wsse:Security` and signed references.
- [ ] Negative tests catch unsigned Bodies, altered tenant headers, expired/replayed messages, untrusted certs, and wrapping.
- [ ] Runbooks exist for key rotation/rollback, observability, performance, concurrent requests, and graceful shutdown.

## 34. Summary

**Signing outgoing SOAP messages** means more than turning on `securementActions="Signature"` or emitting a `ds:Signature` tag. Architects must decide **which parts require protection** from the contract and threat model: normally the **SOAP Body + Timestamp**, plus WS-Addressing and business headers whenever they steer routing, tenants, permissions, or correlation. On the wire, WSS4J uses `SignedInfo/Reference` and XML Signature over specific nodes; **QNames, ID resolution, canonicalization, and coverage enforcement** determine what is actually protected.

In Spring Web Services, `Wss4jSecurityInterceptor` signs outbound using `Crypto`/private keys, `setSecurementSignatureParts(...)`, and Timestamps; the receiver must enforce **cryptographic verification, certificate trust, required signed parts, and replay/identity/authorization checks**. TLS/mTLS, XSD validation, SOAP Fault handling, and WS-Security Signatures are complementary layers—none replaces another. With MTOM/SwA, also verify **binary attachments** per profile rather than extrapolating from SOAP Body signatures.

A secure **contract-first** system goes beyond "SOAP response succeeded": write negative tests for unsigned Bodies, altered tenant headers, untrusted certificates, expired Timestamps, duplicate IDs/signature wrapping, replays, and tampered attachment bytes. Combining **explicit signed-parts policies**, **governed keys/certificates**, **interoperability tests**, and **secret-free observability** keeps enterprise SOAP transactions intact and reliable.

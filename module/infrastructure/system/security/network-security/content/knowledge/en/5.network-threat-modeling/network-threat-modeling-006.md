# Tampering in Transit: Threat Modeling and Defense Design

## 1. What Is Tampering in Transit?

In **network threat modeling**, **tampering** is the modification of data or state outside the intent of an authorized party. **In-transit tampering** focuses on an attacker altering the content, order, destination, or semantics of messages as they travel between system components. The protected object may be a packet, protocol record, API request, inter-service message, or network control data.

In the **STRIDE** model, **T – Tampering** emphasizes **integrity**. The defense goal is for the recipient to **detect or prevent unauthorized modification**, and in many cases verify **who the legitimate sender is**. The transport path must also protect message freshness if replaying an old message causes unintended side effects.

A simple example:

> Service A sends a message "transfer 100,000 VND to account X." If an intermediary component changes the amount to 1,000,000 VND or changes the recipient account before Service B processes it, this is a tampering threat. If B does not verify integrity and business authorization, the result can be a corrupted transaction.

Not every network incident is tampering:

| Phenomenon | Classification / relation to tampering |
| --- | --- |
| Eavesdropping traffic without altering content | Primarily **Information Disclosure** in STRIDE |
| Impersonating a server or forging a MAC address | Primarily **Spoofing**; may create conditions to modify data |
| Altering JSON field values, HTTP headers, or DNS records | **Tampering** if the change exceeds permitted behavior |
| Blocking or dropping all packets | Primarily **Denial of Service**; may accompany selective blocking/editing |
| Resending a previously valid request to trigger a transaction twice | **Replay**: violates freshness and business semantics; requires protections beyond per-message integrity |
| Legitimate proxy normalizing headers by design | Can be an **authorized** transformation; threat modeling must specify who may edit which fields |

In the **SECURITY_NETWORK_SECURITY** module, this topic connects knowledge of network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, and cloud security. A secure architecture must know **where messages can be modified, who is permitted to modify them, how unauthorized changes are detected, and the exact scope each safeguard covers**.

## 2. Where Does Tampering Occur Along the Data Journey?

Consider a typical flow:

~~~mermaid
flowchart LR
    C["User device"] -->|"HTTPS over Internet"| E["Load balancer / API gateway"]
    E -->|"Internal connection"| A["Application service"]
    A -->|"Service connection"| B["Transaction service"]
    B -->|"Data connection"| D[("Database")]
~~~

Each connection segment (*hop*) may have different protections:

1. **Device to access network:** rogue Wi-Fi, unmanaged switches, same-network eavesdroppers, or misconfigured ports can create tampering opportunities. WPA2/WPA3, 802.1X, or MACsec protect different scopes.
2. **Internal networks, ISPs, and the Internet:** misrouting, compromised DNS, intermediary gear, or plaintext links can affect data integrity.
3. **TLS termination points:** load balancers or API gateways may legitimately decrypt HTTPS to enforce policies. Connections **beyond the TLS termination point** must be evaluated separately; TLS from browser to gateway does not protect the gateway → backend leg.
4. **Internal services:** service meshes, proxies, queues, and third-party services may transform messages. Specify trust boundaries, modification permissions, and how integrity is re-verified.
5. **Application layer:** data can still be modified by unauthorized users, compromised services, or flawed business logic lacking checks, even when every hop uses TLS.

**Key distinction:** an attacker who controls a route or sniffs packets cannot necessarily alter messages undetected. If the client properly verifies certificates and the server runs properly configured TLS, TLS authentication and integrity checks prevent silent modification of TLS records by a man-in-the-middle. Conversely, a compromised legitimate endpoint can craft or alter messages before encryption.

### Trust Boundaries

A **trust boundary** is where assumptions about identity, privilege, or protection mechanisms change, for example:

- Unmanaged device → enterprise network.
- Internet → DMZ/API gateway.
- API gateway → internal service network.
- Order service → payment service.
- Corporate network → cloud service provider.

Never assume "once inside the internal network, data is trustworthy." Examine **each party's identity**, permission to create/modify messages, and verification capability at the receiving point.

## 3. Attack Vectors Related to Modifying Data in Transit

| Surface | How the threat forms | Indicators / impact | Limitations to understand |
| --- | --- | --- | --- |
| **ARP spoofing / ARP poisoning** on IPv4 LAN | Attacker corrupts IP–MAC mapping to route traffic through their device | Traffic traverses wrong MAC/port; risk of sniffing or modifying unprotected data | ARP manipulation **cannot break properly verified TLS** |
| **Rogue DHCP** | Assigns malicious gateway/DNS to devices | Host sends traffic through an unintended intermediary | Assess network configuration trust and higher-layer authentication |
| **DNS poisoning / DNS spoofing** | Returns false DNS records directing users to unwanted addresses | Connections to strange IPs, fake servers, TLS validation failures | Altered DNS **does not mean** a TLS client will accept a fake server |
| **Plaintext HTTP or unauthenticated protocols** | On-path device modifies body, URL, headers, scripts, or responses | Altered content, unusual redirects, corrupted business data | Transport encryption with identity verification is a vital control |
| **Misconfigured TLS** | Client skips certificate/hostname checks, allows HTTP fallback, or trusts improper CAs | Fake endpoint may be accepted and decrypt/alter data | Seeing an "HTTPS icon" alone is insufficient to declare the whole flow safe |
| **Compromised proxy/gateway or sidecar** | Component authorized to decrypt and forward alters requests/responses | Mismatch between original data and backend receipt, bad transactions | Hop-to-hop TLS does not protect data from a legitimate intermediary endpoint itself |
| **Routing redirection / BGP hijack** | Data steered through unintended routes or networks | Unusual routes, higher latency, redirected traffic | RPKI validates route origin within supported scope; does not secure all paths or replace TLS |
| **Replay / message reordering** | Old valid message resent or two valid operations executed out of order | Double charges, incorrect state updates | MACs/signatures only verify content and key; need nonces, expiry, sequence numbers, and idempotency |

Techniques can combine. For instance, compromised DNS may direct a client to a fake server; if the client properly checks domain name and TLS certificate chain, connecting to the fake server is typically blocked. Evaluate along **chains of attack conditions**, avoiding the fallacy that controlling one layer means controlling every layer.

### "Modifying a Frame" and "Modifying Application Data" Are Different

In Ethernet, **FCS/CRC** catches most random bit errors in a frame but **is not a cryptographic authentication code**. Any party crafting a new frame can compute a valid FCS. In TCP, checksums detect transmission errors; they likewise do not authenticate identity or prevent deliberate tampering.

By contrast, **TLS**, **IPsec ESP**, **MACsec**, and authenticated encryption protocols use cryptographic secrets to detect unauthorized tampering within **their established scope**. Still, record-level integrity on a connection does not verify that a monetary amount, user role, or business state is valid.

## 4. Threat Modeling Process for In-Transit Tampering

An analysis session should answer five questions: **what data are we protecting; where does it travel; who can alter it; what consequences follow; and what does the receiver verify?**

### Step 1. Identify Assets and Correctness Criteria

Do not list just "API" or "database." State **values that must remain intact**, such as:

- Monetary amount, currency, recipient account, and transaction ID.
- User identity, tenant ID, role, and permitted scope.
- DNS resolution outcomes for service domains.
- Configuration responses from a control plane or network control messages.
- Audit events, IDS/IPS alerts, and policy check results.

For each asset, define **authorized creator**, **authorized modifier**, **verification point**, and **impact if altered**. For instance, a payment service should only accept amounts generated by an authorized order service after consulting the price table; the browser is not a trusted source for final pricing.

### Step 2. Draw a Data Flow Diagram (DFD)

The DFD must depict external entities, processes, data stores, message flows, and **trust boundaries**. Explicitly mark legs protected by HTTPS, mTLS, VPN, MACsec, or still in plaintext. Mark the exact points where TLS terminates.

### Step 3. Determine Threat Actor Capabilities

Do not merge all attackers into a single maximum-privilege group. Distinguish:

| Assumed actor | Capabilities to check | Example security assumptions |
| --- | --- | --- |
| Co-resident on access network | Observe, interfere, or attempt local traffic redirection | Are switch controls, DHCP snooping, and Wi-Fi protections enabled? |
| Untrusted intermediary device | Intercept, replace, or replay unauthenticated traffic | Is data integrity authenticated between actual endpoints? |
| Under-privileged API user | Craft protocol-valid requests with unauthorized values | Does the server independently check permissions and business consistency? |
| Compromised internal service/proxy | Read/modify plaintext at TLS termination points | Are messages bound to trusted origin, privilege scope, and intended recipient? |
| Over-privileged admin or provider | Alter routing, proxies, DNS, or security policies | Are separation of duties, change approvals, and audit logs enforced? |

### Step 4. Write Conditional Threat Scenarios

Template for reviews:

~~~text
ID: T-<number>
Asset: <field/message to protect>
Flow: <source -> intermediary -> destination>
Boundary: <trust transition point>
Actor capability: <observe / redirect / modify / replay>
Condition: <plaintext, broken TLS verification, compromised proxy, ...>
Unauthorized action: <which field can be altered>
Impact: <integrity / business damage>
Current controls: <verified safeguards>
Proposed controls: <preventive / detective mechanisms>
Verification evidence: <tests, configs, logs, traces>
~~~

Stating conditions explicitly is vital: "a man-in-the-middle modifies HTTPS" is unsubstantiated unless you identify skipped client certificate checks, a compromised endpoint, or TLS terminating at an untrusted point.

### Step 5. Rank Risk and Select Controls

A practical method is scoring **likelihood** and **impact** on a 1–3 scale and multiplying them to prioritize **within the exercise**:

| Score | Likelihood | Impact |
| --- | --- | --- |
| 1 | Requires multiple unlikely conditions | Localized impact, easy recovery |
| 2 | Significant, feasible exploitation conditions in environment | Affects a group of services/users |
| 3 | Practical attack path or very weak controls | Financial loss, critical data damage, or major disruption |

This **1–9** scale serves only for **relative comparison**, not real probability or a universal risk standard. Prioritize financial flows, access controls, and infrastructure control planes; after adding controls, re-assess **residual risk**.

## 5. Case Study: Altering Transaction Data After HTTPS Terminates

Suppose a retail system includes:

~~~mermaid
flowchart LR
    U["User app"] -->|"HTTPS"| G["API Gateway"]
    G -->|"mTLS"| O["Order Service"]
    O -->|"mTLS + message integrity check"| P["Payment Service"]
    O -->|"Data query"| DB[("Price table / orders")]
~~~

**Initial system assumptions:** HTTPS from the browser terminates at the gateway, the gateway-to-Order-Service leg is unencrypted; Order Service forwards payment amounts over an unauthenticated internal link; Payment Service trusts everything it receives. Multiple modification opportunities exist that external TLS alone cannot stop.

### Assets and Boundaries

| Asset / message | Authorized decision maker | Boundary to protect |
| --- | --- | --- |
| Product list and quantities chosen by customer | Authenticated user, within account scope | Browser → gateway → Order Service |
| Unit prices, eligible discounts, total amount | Trusted logic and data of Order Service | Order Service ↔ price table source |
| Payment creation command with amount, currency, order_id, payee | Order Service after business checks | Order Service → Payment Service |
| Payment result, transaction ID, status | Verified Payment Service or payment provider | Payment Service → Order Service |

**Attack path T-01: unprotected internal connection.** An actor able to intervene on the network between the gateway and Order Service can try modifying plaintext request bodies. If the backend trusts input fields, business attributes become corrupted. **Controls:** mTLS for gateway ↔ service, per-service authentication and authorization, network restrictions, and server-side validation of all sensitive fields.

**Attack path T-02: modifying amount on the leg to Payment Service.** If messages lack integrity protection, an on-path actor can change the amount or payee. **Controls:** direct mTLS between both services; peer identity verification; if passing through intermediaries allowed to decrypt/transform, use message-level signatures or MACs between trusted parties with keys withheld from intermediaries.

**Attack path T-03: user tampers with amount from client.** TLS protects the message the user sends, yet does not make **client-proposed prices** trustworthy. **Controls:** Order Service recomputes unit prices and totals from server-side data sources, checks user permissions, and reconciles payment amount with stored order ID.

**Attack path T-04: valid payment request replayed.** Even with mTLS/HMAC, two identical valid requests can cause double processing if the app lacks business controls. **Controls:** idempotency keys tightly bound to transaction and caller scope, durable transaction state, atomic processing, and duplicate detection.

### Sample Evaluation Table

| ID | Key condition | Impact | Illustrative pre-control risk | Priority controls |
| --- | --- | --- | ---: | --- |
| T-01 | Gateway → Order Service uses plaintext on network with active actor | Altered order | 2 × 3 = **6** | mTLS, private network, and data validation |
| T-02 | Order → Payment lacks integrity guarantee | Wrong amount/payee | 2 × 3 = **6** | mTLS; message MAC/signature where appropriate |
| T-03 | Server trusts client-supplied amount field | Price fraud | 3 × 3 = **9** | Server-side pricing, authorization, and state checks |
| T-04 | Missing duplicate request controls | Double payment | 2 × 3 = **6** | Idempotency, anti-replay, and transaction state |

Scores are **assumptions for learning purposes**, representing no live product. In real environments, gather configurations, diagrams, attacker capabilities, and impact data before scoring.

## 6. Choosing Safeguards with the Right Scope

**Integrity, authenticity, confidentiality, and freshness are distinct properties.** One solution may protect some properties without automatically providing all of them.

| Mechanism | Scope protected | Points to watch regarding tampering |
| --- | --- | --- |
| Ethernet FCS, TCP/UDP checksum | Detects accidental transmission errors | No secret key; does **not** protect against deliberate modification |
| WPA2/WPA3 for Wi-Fi | Protects wireless link per selected mode and config | Scope generally ends at Wi-Fi infrastructure; higher-layer mechanisms still needed |
| IEEE 802.1X/EAP | Controls network access authentication | Does not imply all post-access data is encrypted and integrity-protected |
| MACsec (IEEE 802.1AE) | Integrity and source auth on established Ethernet links; optional encryption | **Hop-by-hop / link** scope; requires key management and compatible hardware |
| IPsec ESP | Protects IP packets between configured tunnel endpoints with integrity auth | Verify exact tunnel, peer, algorithms, traffic selectors, and alternate paths |
| WireGuard | VPN using modern cryptography, peer auth, and tunnel data protection | Trust depends on key management, allowed peers, and tunnel routing scope |
| TLS 1.2/1.3, preferring TLS 1.3 | Protects connections between TLS endpoints with auth, encryption, and integrity | Must verify certificates and hostnames; **scope stops wherever TLS terminates** |
| mTLS | Both sides present certificates and authenticate during TLS handshake | Requires identity, PKI, and privilege governance; mTLS does not replace business checks |
| HMAC (e.g., HMAC-SHA-256) | Detects message tampering among parties **sharing a secret key** | Does not encrypt; any key holder can generate MACs; does not prevent replay without context |
| Digital signature | Verifies integrity and signer origin via public/private keys | Must check key identity, signed data scope, expiry, and anti-replay |
| DNSSEC | Authenticates origin and integrity of **signed DNS data** when validators check trust chain | Does not encrypt DNS queries and does not authenticate the website itself |
| DoT/DoH | Encrypts and authenticates DNS link between client and resolver per config | Does not replace DNSSEC signature validation of zone-originated data |
| IDS/IPS | Detects/blocks suspicious traffic or behavior per visibility scope | Does not inherently provide integrity; TLS can limit payload inspection in transit |

### 6.1. TLS Must Verify Proper Endpoints

When building applications or configuring HTTP clients:

1. **Enable certificate verification** issued by an appropriate CA; check the exact hostname the application intends to reach.
2. Use modern TLS, preferring **TLS 1.3** and retaining TLS 1.2 only when required by policy; disallow fallback to HTTP for protected data.
3. Manage certificates, private keys, renewal cycles, and trusted CAs; alert on impending expiration or chain errors.
4. Clearly mark TLS termination endpoints and protect backend legs too. If an internal service can terminate TLS, include it in the threat model as an entity able to see plaintext.
5. Verify account/service **permissions** after authenticating **identity**. Do not infer "all operations allowed" from "TLS succeeded."

Avoid shortcuts such as disabling certificate checks, accepting any hostname, or ignoring validation errors to fix connectivity. With mTLS, extract service identity from certificate/SAN and map it to authorization policies; do not treat any certificate from the same CA as sufficient to call every API.

### 6.2. When Are Message-Level HMACs or Signatures Needed?

TLS protects the **connection** between two TLS endpoints. If a message passes through multiple systems allowed to decrypt it, is stored in a queue, processed asynchronously, or requires re-verification at the final consumer, **message-level integrity** may be required.

Minimum design questions:

- **Which exact bytes/fields are authenticated?** Usually payload plus critical metadata like method, path, order ID, amount, currency, tenant ID, or recipient.
- **Who holds keys?** Never give MAC/signing keys to proxies not authorized to craft content on the sender's behalf.
- **Can it be replayed?** Attach request IDs/nonces, expiration timestamps, and reuse tracking; idempotency is a separate business requirement.
- **Is ordering/canonicalization deterministic?** Both sides must sign/verify the exact same byte sequence; for JSON, agree on encoding or sign well-defined **raw body bytes**.
- **Are permissions and state checked?** A message with a valid MAC can still violate business rules if a sender authorized to compute MACs lacks authority for that operation.

**HMAC uses symmetric keys**: if both sides hold the key, HMAC does not prove which key holder created the message. When signers must be distinguished, design digital signatures with separate private keys and suitable public key distribution.

### 6.3. Anti-Replay and Semantic Checks

A validly signed message can still be re-sent in the **wrong context**. Therefore, alongside MACs or signatures:

- Enforce **validity windows** and check clocks within defined tolerances; do not treat a timestamp alone as complete replay protection.
- Use non-repeating **nonces/request IDs** and record used values in a state store shared across instances with appropriate TTL.
- Bind verification to **destination, method, path, session, tenant, and action** to prevent reusing a signature for another operation.
- For payment/write commands, enforce **idempotency** and durable transaction states to avoid double execution.

If services consume queues and may redeliver valid messages via retries, do not automatically treat every duplicate as an attack. Distinguish designed retries, duplicate delivery, and malicious replay via business state.

## 7. Safe Hands-On Practice: Simulating Tamper Detection with HMAC

The following lab runs strictly on sample data on your local machine. It **does not** generate attack traffic, spoof network traffic, or send data to external services.

~~~python
import hashlib
import hmac
import json

# Key for learning ONLY; in real systems retrieve from a managed secret store.
lab_key = b"training-key-do-not-use-in-production"


def canonical_bytes(message: dict) -> bytes:
    # Standardize JSON-to-bytes serialization for both sides of the lab.
    return json.dumps(
        message,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def calculate_mac(message: dict) -> str:
    return hmac.new(
        lab_key,
        canonical_bytes(message),
        hashlib.sha256,
    ).hexdigest()


def verify_mac(message: dict, received_mac: str) -> bool:
    expected_mac = calculate_mac(message)
    return hmac.compare_digest(expected_mac, received_mac)


original = {
    "order_id": "ORDER-100",
    "amount_vnd": 250000,
    "currency": "VND",
    "recipient": "merchant-A",
}

sent_mac = calculate_mac(original)
print("Intact:", verify_mac(original, sent_mac))

changed = dict(original)
changed["amount_vnd"] = 2500000
print("Tampered amount:", verify_mac(changed, sent_mac))

changed_recipient = dict(original)
changed_recipient["recipient"] = "merchant-B"
print("Tampered recipient:", verify_mac(changed_recipient, sent_mac))
~~~

Expected output:

~~~text
Intact: True
Tampered amount: False
Tampered recipient: False
~~~

Explanation: the HMAC of modified data does not match the HMAC computed by the original sender with the same key. `hmac.compare_digest` compares authentication tags to mitigate common comparison timing leaks.

**Limitations of the example:**

- HMAC **does not encrypt** content; observers can still read requests without matching TLS/VPN.
- Any party knowing **lab_key** can compute valid MACs for arbitrary data; key provisioning and protection determine security.
- The demo **lacks** timestamps, nonces, request IDs, replay checks, or business authorization.
- Canonical JSON here works only when **both sides agree completely** on byte generation. Real systems must define strict canonicalization, handle duplicate JSON keys, data types, and encoding shifts; many protocols prefer authenticating exact transmitted raw bytes.
- Caller identity must be authenticated and the server must verify that amount/recipient/order_id are permitted even when the MAC is valid.

### Extension Exercise

Describe (without generating live network traffic) how to add **request_id** and **expires_at** fields to the signed data. On verification, besides checking HMAC, reject expired messages and already-processed request_ids; across multiple instances, store anti-duplication state in an appropriately consistent store. Then explain why idempotency remains vital if the system retries the same valid request.

## 8. Controls by Network Layer

Defense in depth limits opportunities to gain an intermediary position while detecting tampering if one defense layer is bypassed.

### 8.1. LAN and Wi-Fi

- Use port access control such as **802.1X**, managing devices and user/device certificates where infrastructure exists.
- On supporting switches, pair **DHCP Snooping** with **Dynamic ARP Inspection (DAI)** to reduce ARP poisoning risk. Properly configure trusted/untrusted ports and static-IP devices.
- Configure VLANs, trunks, port security, ACLs, and segmentation to limit blast radius; VLANs **are not** an encryption mechanism.
- For Ethernet links needing Layer 2 protection on compatible hardware, evaluate **MACsec**; do not assume one-hop MACsec protects subsequent hops.
- For Wi-Fi, use appropriate authentication and encryption such as WPA3-Enterprise in enterprise settings, control rogue APs, and keep TLS on application paths.

### 8.2. Internet, DNS, and VPN

- Use **TLS** with endpoint identity verification for applications; mTLS between services when mutual authentication is needed.
- Use **IPsec ESP/WireGuard** when VPN tunnels are needed across sites/devices, still treating tunnel endpoints as trust boundaries.
- For DNS, evaluate **DNSSEC validation** for authenticity of signed records; **DoT/DoH** protects client → resolver channels per config. HTTPS must still verify target server certificates.
- Manage routing/BGP configs and monitor path changes; consider **RPKI route origin validation** in BGP environments while understanding its scope and limits.

### 8.3. Cloud, Service Mesh, and Proxies

- Inventory TLS termination at load balancers, ingress controllers, API gateways, sidecars, and egress proxies; verify protection per hop.
- Restrict identities and privileges of service accounts, workload identities, private keys, and permissions to edit proxy/routing configs.
- Apply network policies/security groups/firewall rules allowing only required flows; **segmentation limits reachability**, not data authentication.
- For sensitive operations, enforce authorization and integrity at the **final consumer**; to prevent modification by legitimate intermediaries, use message-level MACs/signatures with keys withheld from intermediaries.
- Enable auditing for policy changes, certificates, ingress/service mesh configs, secret access, and workload deployments.

## 9. Monitoring and Investigating Suspected Tampering

IDS/IPS, DNS logs, flow logs, proxy logs, switch/router telemetry, and application logs provide evidence at different layers. Correlate them using **request ID, timestamp, source/destination, service identity, and trust boundary**.

| Signal | Where observed | Cautious interpretation |
| --- | --- | --- |
| MAC flapping, unusual ARP mapping changes | Switch, ARP table, NDR | Could be loops, roaming, topology changes, or spoofing; investigate context |
| Unexpected DNS answer changes | Resolver logs, DNS monitors | Could be valid CDN/load balancing or misconfig; check origin and DNSSEC if applicable |
| TLS validation errors, hostname mismatch, cert chain failure | Client, reverse proxy, service mesh | Could be expired/misconfigured cert; could also suggest endpoint substitution |
| HTTP/JSON digest or HMAC verification failure | API/application server | Payload/metadata mismatch with key or format; could also be canonicalization bug |
| Same transaction/request ID processed repeatedly | Transactions, payment audits, queue consumers | Check valid retries, idempotency, and replay |
| Unusual route or TLS termination changes | Routers, BGP monitors, cloud audits | Verify whether changes were approved and determine affected flow scope |
| Inconsistent data between upstream and downstream | Distributed tracing, event-level audit logs | Could be valid proxy transforms, app bugs, or unauthorized modification |

### Practical Investigation Flow

1. **Pinpoint the incorrect fact:** e.g., the amount received by Payment Service differs from the amount approved by Order Service; record transaction ID, time, and fields.
2. **Reconstruct the message path:** use traces and configs to identify involved hops, proxies, queues, and TLS termination points.
3. **Locate the first divergence:** compare controlled events at source and destination (do not log secrets, card numbers, or personal data). Determine whether the transform was valid or unauthorized.
4. **Check authentication evidence:** peer certificates, mTLS outcomes, HMAC/signatures, nonces/idempotency, service privileges, and config change logs.
5. **Contain and remediate:** revoke/rotate suspected leaked keys, fix routing or configs, isolate compromised services, disable dangerous APIs if needed, and audit impacted transactions per incident response procedures.
6. **Long-term fixes:** add business invariants, preventive tests, telemetry, and alerts; re-evaluate the threat model.

**Packet capture limitations:** on TLS-encrypted links, packet captures generally show only metadata and encrypted records, not HTTP bodies. To verify payloads across points, use intentional auditing/tracing at authorized endpoints. Protect privacy and secrets when logging.

## 10. Designing Executable Verification Checks

For a threat model to hold value, each control needs **verification evidence**. Focus on authorized lab/staging environments.

| Objective | Safe verification scenario | Passing outcome |
| --- | --- | --- |
| Reject fake TLS servers | Point test client to a test endpoint with a hostname-mismatched cert | Connection fails with explicit certificate validation error |
| Protect every sensitive hop | Inventory ingress/gateway/service configs and check mTLS policies | No plaintext legs remain outside accepted scope |
| Detect body tampering | Modify one field in **local test data** before HMAC verification | HMAC fails; business operation is rejected |
| Distrust client-supplied prices | Send test request with amount differing from server-calculated price | Server ignores client amount in transaction decision |
| Prevent duplicate requests | Replay the same test request ID per permitted API rules | No duplicate business side effects; response matches idempotency contract |
| Block cross-service key misuse | Test service B using unauthorized identity/key to invoke service A commands | Request rejected at receiver |
| Detect config changes | Perform an approved lab edit on gateway or ingress | Audit event records actor/session and change timestamp |

In integration testing, also track authentication failure rates, failure reasons (expired, bad signature, bad permission, duplicate), verification latency, false rejections, and retry impact. Keep secret keys out of test reports and logs.

## 11. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "We use HTTPS so tampering cannot happen." | HTTPS/TLS protects up to the **TLS endpoint**. Data at endpoints, after TLS termination, or via unauthorized actions still needs separate controls. |
| "Firewalls or VLANs guarantee integrity." | They restrict access paths and propagation zones, yet do **not** authenticate the contents of every message. |
| "Valid CRC/checksum proves a packet wasn't attacked." | Checksums use no cryptographic secrets and do not resist deliberate tampering. |
| "A valid MAC/signature means the business action is valid." | You must still verify authorized identity, context, freshness, state, and business rules. |
| "Encryption automatically stops replay." | Freshness, ordering, idempotency, and anti-replay must be handled at the **right layer**; single-message integrity does not ensure once-only processing. |
| "Service mesh mTLS proves every payload came from a valid user." | mTLS authenticates workloads on a connection; services must still authenticate/authorize requests and data sources. |
| "DNSSEC makes DNS private." | DNSSEC authenticates signed DNS data; query privacy is a separate concern. |
| "Packet sniffing alone reads HTTPS contents." | Plaintext cannot be recovered from standard encrypted TLS records; use authorized endpoint telemetry or other appropriate data. |

## 12. Self-Check Questions and Design Exercise

1. **How does Tampering differ from Spoofing?** Tampering targets data/state integrity; Spoofing targets impersonation. Spoofing can serve as a precondition enabling tampering.
2. **Why does an ARP poisoning attack not automatically alter HTTPS contents?** Because TLS with proper identity and integrity verification detects record/endpoint tampering even when traffic is redirected.
3. **How far toward the backend does Internet-to-gateway HTTPS protect?** Only to the gateway if TLS terminates there; evaluate and protect gateway → backend separately.
4. **Is a valid HMAC sufficient to approve a money transfer?** No. You must determine whether the key belongs to an authorized principal and validate context, freshness, limits, accounts, and transaction state.
5. **In a network with multiple VLANs, why are TLS or MACsec/IPsec still needed depending on the leg?** Segmentation controls paths and access domains, while integrity requires proper authentication mechanisms on the data flow itself.
6. **If an app processes a valid request twice, where is the flaw?** Likely in business logic and idempotency/anti-replay controls, even though each request's content remained intact.

**Scenario exercise:** An API exposes HTTPS publicly, yet requests travel from the gateway to the backend over HTTP; the backend accepts a **user_role** field in client-supplied JSON. Draw a two-hop DFD, identify at least **two tampering/privilege-spoofing paths**, propose controls at both gateway and backend, and state test evidence proving the outcome. Hint: protect gateway → backend with mTLS and derive user roles on the backend from a trusted identity source rather than trusting client-asserted `user_role`.

When finishing threat modeling for a transmission path, documentation should explicitly cover **critical data, each trust boundary, decryption/re-encryption points, authorized modifiers, integrity/authentication mechanisms, anti-replay, and evidence verification**. Only after pinning down exact protection scope can operations select proper segmentation, VPN, TLS/mTLS, MACsec, DNS, IDS/IPS, and application-layer controls.

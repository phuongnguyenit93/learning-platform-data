# DNS or TLS Failures Along the Application Access Path

> **Chapter:** Troubleshooting  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Building and operating Spring Boot, ECS/ACK, VPC, OSS, RDS, containers, and Alibaba Cloud services. This lesson focuses on tracing access failures along the DNS → network connectivity → TLS → HTTP path while maintaining safety, availability, observability, and reasonable troubleshooting cost.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish failures in **name resolution**, **TCP/network**, **TLS handshake/certificates**, **HTTP routing**, and **backend application**.
2. Map the actual access path from client through DNS, CDN/WAF, ALB/SLB, and ECS/ACK to the application; recognize that each hop may have its own hostname and TLS session.
3. Use **dig, nslookup, Resolve-DnsName, curl, OpenSSL, and kubectl** in appropriate read/inspection modes to gather evidence.
4. Diagnose **A/AAAA/CNAME/NS/TXT** records, delegation, TTL, negative caching, DNSSEC, split-horizon DNS, and Alibaba Cloud Private Zone.
5. Inspect **certificate SANs, validity, chains, SNI, TLS versions/ciphers, and HTTP Host**, and understand why substituting an IP for a domain skews results.
6. Determine whether a certificate is presented by **ALB**, **CDN/WAF edge**, or **ECS/Nginx origin**, avoiding fixes on the wrong tier.
7. Diagnose **502/503/504**, HTTPS redirect loops, HTTPS origin fetch, mTLS, and Java `SSLHandshakeException`.
8. Apply safe mitigation workflows, re-verify after changes, preserve evidence, and prevent recurrence.
9. Complete a lab without touching someone else's domain, bucket, or production environment.

**Running scenario:** the ordering API `api.shop.example.com` is served by a Spring Boot app on ACK or ECS behind an ALB; CDN/WAF may be enabled for the site. One morning, users report intermittent "server not found," certificate warnings, and 502 responses. These errors look similar to end users yet **require different diagnostic procedures**. This lesson walks through isolating the broken hop before editing configurations.

> **Safety note:** All `example.com` hostnames and `203.0.113.10`, `198.51.100.20` IPs in examples are documentation placeholders. Replace them only with domains/IPs of **systems you are authorized to test**. Inspection commands are observational examples; never disable TLS verification, run broad scans, or alter production DNS just to "try things out."

## 2. Access Path Model: Do Not Lump Everything Under "Network"

A typical HTTPS request traverses multiple stages:

~~~mermaid
flowchart LR
    U["Browser / Mobile / Java Client"] --> R["Recursive DNS Resolver"]
    R --> NS["Authoritative DNS / Alibaba Cloud DNS"]
    U --> EDGE["CDN / WAF / ESA (if present)"]
    EDGE --> ALB["ALB / NLB / Gateway"]
    ALB --> APP["ECS / ACK Spring Boot"]
    APP --> DB["RDS / Tair / OSS"]
    U -. "No edge: direct" .-> ALB
    APP --> PRIV["Private Zone / internal DNS"]
    PRIV --> DB
~~~

**Four stages that must be separated:**

| Stage | What Must Succeed | Symptoms on Failure |
| --- | --- | --- |
| **DNS** | Resolver returns a valid answer for the hostname and record type | `NXDOMAIN`, `SERVFAIL`, `Could not resolve host` |
| **IP/TCP** | Client reaches the target IP and required port | Connection timed out, refused, no route |
| **TLS** | Both sides negotiate version/cipher, server presents a valid cert, client verifies it | `certificate verify failed`, `ERR_CERT_COMMON_NAME_INVALID`, handshake alert |
| **HTTP/app** | Request carries valid Host/path, routes to a healthy backend, returns expected response | Wrong 301/302, 403, 404, 502, 503, 504, 500 |

**HTTP 502 means an HTTP layer already responded** (e.g., CDN or ALB). In that case, DNS/TCP/TLS on the **client → 502-returning layer** hop generally already succeeded. The fault likely lies on the **layer → origin/backend** hop, not necessarily broken public DNS.

**HTTPS timeout is not always "SSL error."** If the TCP handshake never establishes, there is no TLS handshake to analyze; check DNS, routes, listeners, Security Groups, firewalls, NACLs, and network paths first.

### 2.1. A Single Request Can Involve Multiple TLS Sessions

For example, a website using CDN with HTTPS origin fetch:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant DNS as DNS
    participant E as CDN/WAF Edge
    participant ALB as ALB HTTPS Listener
    participant O as Spring Boot Origin
    C->>DNS: Query api.shop.example.com
    DNS-->>C: CNAME / Edge IP
    C->>E: TLS #1, SNI=api.shop.example.com
    E-->>C: Edge certificate
    E->>ALB: TLS #2, matching origin SNI
    ALB-->>E: ALB certificate
    ALB->>O: HTTP or HTTPS depending on backend
    O-->>ALB: HTTP response
    ALB-->>E: Response
    E-->>C: Response
~~~

If the **edge certificate** expires, browsers fail before reaching ALB. If the **origin certificate** fails SNI verification, users may get 502 from CDN even though browsers see a **valid edge certificate**. If ALB talks HTTP to the backend, there is **no TLS between ALB and the app**; end-to-end encryption requires configuring each hop properly within product constraints.

## 3. Initial Triage: Collect Evidence Before Editing

During an incident, record **timestamps, symptoms, and scope** rather than making multiple simultaneous changes.

| Question | Diagnostic Significance |
| --- | --- |
| Who is failing? | All users, or only one ISP, region, VPC, device, or Java client? |
| When did it start? | After DNS/NS edits, cert issuance, ALB deploy, CDN activation, WAF update, or renewal? |
| What is the exact message? | `NXDOMAIN` differs from `ERR_CERT_DATE_INVALID`; `502` differs from `Connection refused` |
| Which domain? | `api.example.com`, `www.example.com`, or an internal hostname? |
| Which access layer is answering? | Edge CDN/WAF, ALB, ECS/Nginx, Ingress, Spring Boot |
| Are logs correlated? | Request ID, trace ID, UTC timestamp, edge/ALB/backend status |
| Where can it be reproduced? | Internet client, VPC ECS, ACK Pod, on-call machine |
| What changed recently? | ActionTrail, deployment pipeline, DNS changes, certificate bindings |

**First 5–10 minute goal:** classify **DNS / TCP / TLS / HTTP / backend**, determine **blast radius**, and identify the **most recent change**. This is a recommended operational target, not a guaranteed resolution SLA.

### 3.1. Quick Symptom Matrix

| Symptom | First Suspect | Initial Check |
| --- | --- | --- |
| `Could not resolve host` | DNS, resolver, record, Private Zone | `dig A/AAAA/CNAME` or `Resolve-DnsName` |
| `NXDOMAIN` | Name absent in answering DNS, delegation, negative cache | Authoritative NS, exact hostname |
| `SERVFAIL` | Resolver/upstream, DNSSEC validation, DNS permissions/fault | Compare resolvers, `dig +dnssec`, authoritative |
| Resolves to stale IP | Resolver cache, old TTL, NS not switched, split DNS | Compare authoritative vs active resolver |
| `Connection timed out` | Network, firewall, unreachable listener | Test TCP 443, route, SG, NACL |
| `Connection refused` | Port not listening or middlebox rejecting | Listener/backend process |
| `ERR_CERT_COMMON_NAME_INVALID` | SAN lacks hostname, wrong SNI/edge cert | `openssl s_client -servername` |
| `ERR_CERT_DATE_INVALID` | Expired/not-yet-valid cert or client clock skew | NotBefore/NotAfter + UTC time |
| `unable to get local issuer certificate` | Missing intermediate/CA trust mismatch | `-showcerts`, chain, and trust store |
| `handshake failure` | TLS protocol/cipher, mTLS, SNI, key/cert, policy | OpenSSL/curl and TLS security policy |
| HTTP `502` | Edge→origin or ALB→backend failure | Layer returning 502 + access/upstream logs |
| HTTP `503` | No healthy backend, maintenance/quota, or upstream unavailable | ALB server group, health checks |
| HTTP `504` | Upstream timeout | Backend response time and timeout chain |
| `ERR_TOO_MANY_REDIRECTS` | Redirect loop across edge, ALB, and origin | `Location` chain, `X-Forwarded-Proto` |
| Fails only from Java | JVM truststore, SNI/TLS policy, proxy | Java exception and compare with `curl` from same host |

HTTP status codes can be generated by the app or a proxy layer. Always identify **which server originated the status**—never assume every 502 comes from ALB.

## 4. DNS Fundamentals Needed for Troubleshooting

### 4.1. Records to Know

| Record | Meaning | Example |
| --- | --- | --- |
| **A** | Hostname → IPv4 address | `api.example.com → 203.0.113.10` |
| **AAAA** | Hostname → IPv6 address | `api.example.com → 2001:db8::10` |
| **CNAME** | Hostname is an alias to another canonical name | `www.example.com → customer-cdn.example.net` |
| **NS** | Authoritative nameservers for zone/delegation | `example.com → ns1...` |
| **SOA** | Zone metadata, governs negative caching | Serial and related TTL fields |
| **TXT** | Domain verification, SPF, some cert challenges | `_acme-challenge.example.com TXT ...` |
| **CAA** | Policy specifying CAs allowed to issue certs | `example.com CAA ...` |
| **DS / DNSKEY** | DNSSEC validation chain | Used to verify chain-of-trust |

**A CNAME cannot coexist with A/AAAA or other records at the same owner name** under standard DNS rules; while some providers offer ALIAS/ANAME variants, never assume Alibaba Cloud DNS shares syntax with every provider. Especially at the zone apex (`example.com`), verify product record support before attempting CNAME-like setups.

### 4.2. Three Frequently Confused DNS Data Layers

1. **Registrar/registry delegation:** Which NS records does the domain point to? Was the DNS provider just changed?
2. **Authoritative zone:** What records and routing lines actually exist at the DNS provider?
3. **Recursive resolver/client cache:** What answer is the user's machine receiving, what TTL remains, and are internal DNS/DoH/hosts files involved?

If the authoritative record is right yet some resolvers return stale data, Alibaba Cloud DNS is not necessarily broken: recursive resolvers cache results up to the **old record's TTL**. If the authoritative zone itself lacks the right record, **waiting for caches to clear will not fix a misconfiguration**.

**"DNS propagation" is not a global switch.** Results can vary across ISPs, corporate networks, recursive resolvers, and browser/OS caches. When changing NS/delegation, parent and registrar caches can outlive a single A record change.

### 4.3. Distinguishing NXDOMAIN, NODATA, and SERVFAIL

- **NXDOMAIN:** the queried name does not exist per the current DNS response.
- **NOERROR with no answer for the requested type:** the name exists, yet **has no A record**, even if AAAA/TXT or other types exist. Do not call this NXDOMAIN.
- **SERVFAIL:** the resolver could not complete resolution; may stem from DNSSEC validation, upstream issues, or transient errors. Do not assume the hostname is deleted.
- **REFUSED:** the server refuses the query by policy; check the target DNS server/zone before suspecting deletion.

**DNSSEC** requires a valid signature chain. A registrar DS record mismatching the authoritative zone's DNSKEY causes SERVFAIL on validating resolvers even when authoritative answers look correct.

## 5. Read-Only Public DNS Inspection Procedure

Run on a Linux/macOS host with `dig` or an authorized ECS instance. These commands only query DNS; avoid tight loops against production.

### 5.1. Inspecting A, AAAA, CNAME, and NS

~~~bash
# Replace with a domain you are authorized to test.
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME

# Identify authoritative nameservers of the parent zone.
dig example.com NS
dig +trace api.example.com A
~~~

**How to read:**

- `status: NOERROR` with an appropriate `ANSWER SECTION`: record exists, though it does not prove IP/backend reachability.
- `status: NXDOMAIN`: re-check **exact FQDN**, delegation, Private Zone, and negative cache.
- `+trace`: inspects delegation path when possible; some networks/firewalls block required queries, producing partial results.
- **Both A and AAAA exist**: one client group may choose IPv6 while another uses IPv4. Always check both.

### 5.2. Comparing Authoritative vs Recursive

~~~bash
# Example public recursive resolvers; use only if network policy permits.
dig @1.1.1.1 api.example.com A
dig @8.8.8.8 api.example.com A

# After verifying the real authoritative NS via delegation:
dig @ns1.example-dns.net api.example.com A
~~~

**`ns1.example-dns.net` is only a placeholder**. Use the **actual** authoritative NS obtained from the zone/registrar rather than picking an arbitrary NS and treating it as Alibaba Cloud DNS. With geolocation/line-based routing, different DNS servers or clients may intentionally receive different answers; compare against the **actual routing policy**.

### 5.3. Checking Target Records and Caching

~~~bash
# Inspect CNAME target and alias chain:
dig www.example.com CNAME
dig www.example.com A

# Inspect TXT for domain/certificate validation:
dig _acme-challenge.example.com TXT

# Check remaining TTL returned by the resolver:
dig api.example.com A +noall +answer
~~~

The TTL returned by a recursive resolver is **the remaining time from that resolver's perspective**, not necessarily the newly configured authoritative TTL. With **negative caching**, a newly created name may still be treated as nonexistent until the negative cache expires.

### 5.4. Windows Tools

~~~powershell
# PowerShell provides Resolve-DnsName on compatible Windows versions.
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
Resolve-DnsName example.com -Type NS

# Test TCP port connectivity; does not validate TLS certificates.
Test-NetConnection api.example.com -Port 443

# Use nslookup if dig is unavailable.
nslookup -type=CNAME www.example.com
~~~

`TcpTestSucceeded: True` shows only that a TCP socket opened; **it does not prove TLS or HTTP works**. Never call the PowerShell `curl` alias blindly: on legacy Windows PowerShell, `curl` aliases `Invoke-WebRequest`; invoke `curl.exe` when actual curl is installed.

## 6. Alibaba Cloud Public DNS: Common Root Causes

According to 2026 Alibaba Cloud DNS documentation, prominent failure groups include:

1. **Domain expired/suspended:** registrar holds the domain or registration lapsed.
2. **Wrong NS delegation:** Alibaba Cloud DNS console holds records, yet the registrar still points to another provider.
3. **Incomplete NS migration:** old and new providers are out of sync on records; users see inconsistent answers.
4. **Subdomain/delegation mismatch:** `shop.example.com` has its own NS delegation and ignores parent zone records.
5. **Missing default DNS line:** some requesters match no specific line and lack a fallback.
6. **Record conflict:** CNAME collides with A/AAAA or duplicate records on the wrong host.
7. **Stale TTL/cache:** authoritative record is updated, yet recursive resolvers still hold prior TTLs.
8. **Invalid or missing CNAME target:** alias points to a changed, disabled, or deleted CDN/ALB endpoint.
9. **Broken DNSSEC chain:** validating resolvers return SERVFAIL while non-validating resolvers succeed.
10. **Broken IPv6 AAAA:** IPv4 hosts work, while IPv6-preferring clients fail to connect.

### 6.1. Distinguishing Record Changes from DNS Provider Changes

**Changing A/CNAME records:** confirm the authoritative zone is right, then monitor recursive caches based on the pre-change TTL.

**Changing NS provider:** configure matching records on **both old and new providers** during transition, checking email MX/TXT, CAA, DNSSEC, CDN CNAMEs, and subdomain delegations. Alibaba Cloud documentation notes NS propagation can take up to roughly **48 hours** depending on cache/delegation chains; do not expect all clients to switch instantly.

### 6.2. Workflow When a Record Appears Ineffective

~~~text
Users get wrong IP / missing record
   ↓
Does registrar NS point to the right management provider?
   ├─ No → fix delegation per change plan, sync both DNS providers
   └─ Yes
       ↓
Check authoritative answer for exact FQDN/record type/routing line
       ├─ Wrong → fix authoritative record/policy with approval
       └─ Right
           ↓
Compare recursive answers in affected area, TTL, and negative cache
           ├─ Stale cache → monitor TTL, avoid repeated edits
           └─ Still failing → DNSSEC, ISP, private resolver, DoH, hosts file
~~~

**Do not repeatedly delete and recreate records before separating authoritative state from caching.** That creates extra churn, complicates rollback, and slows down root-cause isolation.

## 7. Private Zone and Split-Horizon DNS in VPC

Systems on ECS/ACK may use **Alibaba Cloud DNS Private Zone** for internal hostnames. The same name can resolve differently on the Internet vs inside a VPC:

~~~text
Internet:
  db.example.com → public DNS answer or nonexistent

ECS in VPC attached to Private Zone:
  db.example.com → 10.30.2.15

ECS in unattached VPC:
  db.example.com → public answer, NXDOMAIN, or another DNS forwarding path
~~~

This is intentional **split-horizon DNS**, not automatically a bug. However, if a Private Zone lacks a record or has the wrong **effective scope**, apps inside the VPC may fail to resolve even when external machines see the right public record.

### 7.1. What to Check

- Was the zone created in the **right account and region/scope**?
- Is the VPC running ECS/ACK included in the zone's **Effective Scope**?
- Does the record have the exact **type, hostname, and private IP**?
- Do **overlapping private/public zones** exist where the private zone shadows public records?
- Does the system use the default VPC DNS resolver, a custom recursive resolver, CoreDNS, or a DNS forwarder?
- Are queries blocked by network ACLs, security appliances, or IDC forwarding rules?
- In hybrid setups, does on-prem DNS have proper forwarding rules to Alibaba Cloud private DNS?

Private Zone documentation notes that **private records can override public ones within scope** and that **attaching a zone without a matching record** can cause VPC queries to fail depending on recursive fallback configuration. Never use `dig` on an Internet laptop to draw conclusions about DNS inside an ACK Pod.

### 7.2. Test from the Exact Failing Source

~~~bash
# Run inside an authorized ECS within the failing VPC.
getent hosts db.example.com
dig db.example.com A

# Inspect system resolver; do not leak sensitive info to public channels.
cat /etc/resolv.conf
~~~

On Kubernetes, a Pod's `/etc/resolv.conf` usually points to **cluster DNS (CoreDNS)**. DNS policies, search domains, `ndots`, and custom DNSConfig all affect lookups; do not conflate full FQDNs with short Service names.

~~~bash
# Use only a test namespace/Pod you are authorized to access.
kubectl -n shop-dev exec deploy/shop-api -- cat /etc/resolv.conf

# If the image includes DNS utilities:
kubectl -n shop-dev exec deploy/shop-api -- nslookup db.example.com
~~~

**Note:** container images often lack `nslookup`, `dig`, or a shell; missing binaries **do not prove DNS is broken**. Do not add extra privileges or install utilities directly into production containers without approval; use an authorized debug Pod with test data.

## 8. Separating TCP/Network Errors from DNS and TLS

Once DNS returns an IP, the app must connect to the right **destination and port**.

### 8.1. Testing TCP 443

~~~bash
# Inspect HTTPS endpoint without sending business write payloads.
curl -v --connect-timeout 5 --max-time 15 \
  -o /dev/null https://api.example.com/health

# Using a common Linux utility:
nc -vz -w 5 api.example.com 443
~~~

`curl -v` prints the connected IP, ALPN/TLS details, and HTTP exchange; it may display URLs, headers, and cookies if present. Use test endpoints only and **never include Authorization tokens or PII in commands/logs**. `nc` may not be installed everywhere; on Windows use `Test-NetConnection`.

### 8.2. Network Layers to Audit on Alibaba Cloud

| Layer | Typical Failure |
| --- | --- |
| Public domain → endpoint | Wrong EIP, deleted instance, stale CNAME |
| EIP/NAT/network path | Missing route/Internet exposure; outbound NAT does not grant inbound |
| ALB/NLB listener | Missing `443` listener or wrong protocol |
| ECS Security Group | Blocks backend port from the actual ALB source |
| VPC route/NACL | Blocks path to ECS/ACK or return traffic |
| ACK Service/Ingress | Wrong Service `targetPort`, empty endpoints, or failing Ingress controller |
| App process | Spring Boot bound to wrong address/port, crashed, or NotReady |
| Proxy/enterprise egress | Outbound firewall, HTTP proxy, or TLS inspection affecting client |

**Fault classification:** DNS returns right IP yet TCP 443 times out → fix network/listener first. TCP opens yet OpenSSL handshake fails → dive into TLS. TLS succeeds yet HTTP 502 returns → inspect proxy/backend/health checks.

**Ping is not an HTTPS port test.** Blocked ICMP does not mean TCP 443 is down; conversely, ping success does not guarantee a 443 listener works.

## 9. TLS Basics: Know What You Are Testing

A TLS handshake typically follows:

1. Client sends **ClientHello** with versions/ciphers/ALPN and usually the **SNI hostname**.
2. Server selects protocol/cipher, presents the **certificate chain**, proves private key possession, and completes handshake steps per TLS version.
3. Client verifies **hostname in SAN**, validity dates, chain to a trust anchor, CA/trust policies, and security requirements.
4. With **mTLS**, the server also requests and verifies a client certificate.
5. Only after TLS succeeds does HTTP send **Host/`:authority`, path, headers, and body**.

**SNI differs from the Host header:**

- **SNI** belongs to TLS; it tells the server which **certificate** and virtual server to select during handshake.
- **HTTP Host** (HTTP/1.1) or **`:authority`** (HTTP/2) routes the request once TLS is established.
- Both may equal `api.example.com`, yet they are **not automatically identical**.
- Connecting directly to an **IP** without the proper hostname/SNI may receive a **default certificate**, causing misdiagnosis.

### 9.1. Distinguishing Cert Name, Validity, and Chain

| Component | Verification Question |
| --- | --- |
| **SAN (Subject Alternative Name)** | Does the SAN/valid wildcard include the host the user accesses? |
| **NotBefore / NotAfter** | Is the certificate currently valid against UTC time on client/server? |
| **Intermediate chain** | Did the server send all intermediates needed to build a trust path? |
| **Root CA trust** | Does the client/JVM/OS trust the root or internal CA? |
| **Private key match** | Does the deployed certificate match the active private key? |
| **TLS version/cipher** | Do client and server share an allowed protocol/cipher suite? |
| **SNI** | Do client/edge/origin send the right hostname to select the cert? |
| **mTLS** | Does the server demand a client cert, and does the client supply valid cert + key? |

**Wildcards:** `*.example.com` normally covers `api.example.com`, yet **does not** automatically cover `example.com` or `v2.api.example.com`; inspect the actual SAN rather than guessing.

## 10. Inspecting TLS with OpenSSL and curl

### 10.1. View the Actual Certificate Presented

~~~bash
# Use exact hostname for both SNI and hostname verification.
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -showcerts < /dev/null
~~~

Analyze output:

- **Server certificate/SAN**: matches the name users visit?
- **Issuer/chain**: any missing intermediate?
- **Verification/Verify return code**: verification outcome against the local machine's trust store.
- **Protocol / Cipher**: negotiated TLS version and cipher.
- **TLS alert/handshake failure**: inspect versions, SNI, policies, and mTLS.

OpenSSL options vary by version; if `-verify_hostname` is unsupported in an older build, **do not replace it with "skip verification and call it a pass."** Use an up-to-date tool or verify via a client with a managed trust store.

### 10.2. Extract Only Certificate Fields to Check Expiry

~~~bash
# Prints only public metadata of the leaf certificate, never private keys.
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com < /dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Useful for leaf certificate details, yet **does not prove a complete chain** since `openssl x509` parses only one certificate. To inspect the chain, examine `s_client -showcerts` or use a full-chain validator.

### 10.3. Test TLS 1.2 and TLS 1.3

~~~bash
# Test protocol support against an authorized endpoint.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_2 < /dev/null

openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_3 < /dev/null
~~~

**A single failed test** could mean the client's OpenSSL build lacks TLS 1.3, a middlebox interferes, or endpoint policy restricts it—not necessarily that the server lacks support. Never re-enable TLS 1.0/1.1 just to appease legacy devices without security policy review and a client upgrade plan.

### 10.4. Distinguish DNS Errors from TLS Errors with `--resolve`

~~~bash
# TEST-NET-3 IP is a placeholder; replace with an authorized endpoint IP.
curl -v --connect-timeout 5 --max-time 15 \
  --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
~~~

`--resolve` pins the target IP **for that single invocation** while preserving the URL hostname for **SNI/Host and certificate validation**. It separates wrong DNS from broken new endpoints without **editing system-wide hosts files**.

**Important limit:** bypassing CDN/WAF directly to the origin must only target **owner-authorized endpoints**, as it circumvents production edge defenses and may misrepresent real traffic paths. Never use `curl -k` / `--insecure` as a production fix; it skips verification and masks real certificate flaws.

## 11. Certificate Management Service and ALB HTTPS Listeners

On Alibaba Cloud, **Certificate Management Service** manages certificates, while **ALB** HTTPS/QUIC listeners bind them. **An issued certificate is not automatically deployed to every listener.**

### 11.1. ALB Checklist

1. Open **ALB Console → Instances → target instance → Listeners**.
2. Select the HTTPS listener matching **port, region, VPC, and account**.
3. Inspect the **default server certificate** and **additional certificates** (for multi-domain/SNI).
4. Verify SANs, validity dates, issuer, and certificate binding.
5. Check the **TLS security policy** and supported TLS versions/ciphers for clients.
6. If **mTLS** is enabled, verify client CA bundles and edition/feature scope.
7. Inspect forwarding rules to the **server group/backend**, health check, backend protocol, and port.
8. Cross-check external `openssl s_client` results against the listener's bound certificate.

Per 2026 ALB documentation, listeners support a **default certificate** plus additional SNI certificates. ALB uses **SNI** to pick certificates by hostname; **exact matches** typically take precedence over wildcards under selection rules. If a client omits SNI or uses an unmatched hostname, ALB may serve the **default cert**, triggering a domain mismatch.

### 11.2. Why "Renewed" Still Shows the Old Certificate

- You renewed the **subscription/order**, yet the **new certificate has not been issued by the CA**.
- The new cert was issued, yet the **ALB listener still binds the old certificate**.
- Only ALB was updated while clients actually connect through a **CDN/WAF edge** holding another cert.
- **Multiple ALB listeners, regions, or accounts** exist and only one was updated.
- Some clients still hit old IPs/edges due to DNS caching.
- An independent **ECS/Nginx HTTPS terminator** was not reloaded.

Certificate Management Service documentation emphasizes: **renewal does not automatically equal certificate issuance/deployment**; automation depends on managed/hosting features and deployment targets. Check **Issued, Deployed, and Bound Domains** states, and verify the **certificate clients actually receive**.

### 11.3. mTLS Is Not an Ordinary Certificate Error

If an ALB listener supports and enables **mutual TLS**, the server demands a client certificate. A client without a valid cert receives a TLS alert or auth error **even when the server certificate is completely valid**.

Verify:

- Is mTLS enabled on a supported edition/listener?
- Which CA certificate/trust policy does ALB use to validate clients?
- Does the client have a valid, unexpired cert + private key + chain?
- Does the client TLS library actually send the cert when challenged?
- Are **server-side** and **client-side** certificates clearly separated in records?

Never disable mTLS across production as a "quick fix" without security approval.

## 12. CDN/WAF/Edge: Two Certificate Layers and Origin Fetch

When a public domain CNAMEs to **CDN or proxy-mode WAF**, browsers do not always negotiate TLS directly with the ECS/ALB origin.

~~~mermaid
flowchart LR
    C["Browser"] -->|"DNS CNAME / TLS Client→Edge"| E["CDN/WAF Edge"]
    E -->|"Origin fetch HTTP or HTTPS"| O["ALB / Nginx Origin"]
    O --> APP["Application"]
    E -->|"Edge SSL certificate"| CERT1["Edge certificate"]
    O -->|"Origin SSL certificate if HTTPS"| CERT2["Origin certificate"]
~~~

### 12.1. Edge Certificate Failures

**Symptom:** browsers show `ERR_CERT_DATE_INVALID` or `ERR_CERT_COMMON_NAME_INVALID` immediately on access regardless of backend health.

**Checks:**
1. Run `dig` to confirm the domain routes via the expected CNAME/edge.
2. Run `openssl s_client` against the public domain to inspect the **edge** cert.
3. In the CDN/WAF Console, check that the certificate is **bound to the exact accelerated/protected domain**.
4. Check both apex and `www`/`api`; a `www.example.com` cert does not automatically cover `example.com`.
5. After updating a cert, verify from multiple vantage points and allow configuration rollout propagation time.

**Replacing only the origin certificate will not fix an expired edge certificate.**

### 12.2. Origin HTTPS Failures

**Symptom:** browsers see a valid edge cert, yet CDN returns **502** or origin fetch failure when connecting over HTTPS.

**Common causes per CDN docs:**

- Origin listens only on HTTP/80 while edge tries HTTPS/443 origin fetch.
- Incorrect origin fetch port.
- Origin relies on **SNI** virtual hosting, while edge sends the wrong SNI or omits it.
- Origin Host differs from the hostname the web server routes; returns 400/404 or hits wrong site.
- Origin certificate is expired, missing intermediates, untrusted self-signed, or lacks the hostname edge verifies.
- Security Group/firewall allows direct clients yet blocks edge origin-fetch source IPs.
- Timeout/overload at the origin.

### 12.3. Distinguishing Origin Host vs Origin SNI

| Setting | Layer | Purpose |
| --- | --- | --- |
| **Origin SNI** | TLS ClientHello from CDN to origin | Selects TLS certificate/vhost |
| **Origin Host** | HTTP request from CDN to origin | Selects HTTP virtual host and app routing |
| **Origin address** | IP/DNS CDN connects to | Determines TCP destination |
| **Origin protocol** | HTTP or HTTPS | Determines whether origin hop uses TLS |

Suppose the origin actually serves `origin.shop.example.com` with a cert for that name. If the edge sends **SNI=api.shop.example.com** while the origin only holds a cert for `origin.shop.example.com`, TLS verification can fail. **Align SNI with the origin's SAN and vhost**; do not blindly change Host/SNI if app routing depends on another hostname.

### 12.4. Testing Origin Without Crossing the Edge

~~~bash
# Use only when authorized to test origin/IP directly.
curl -v --resolve origin.shop.example.com:443:198.51.100.20 \
  https://origin.shop.example.com/health
~~~

Compare:

- **Public hostname fails, origin succeeds:** investigate CDN/WAF edge, CNAME, origin SNI/Host, edge→origin path.
- **Origin also fails TLS:** investigate cert/listener/Nginx/ALB at origin.
- **Origin TLS succeeds yet 502 persists:** inspect edge source IP allowlists, Host header, backend errors, or timeouts.

**Never publish sensitive origin IPs in public tickets.** Where WAF/CDN protects production, origin tests require approval and must never access customer data.

## 13. HTTPS Termination at ECS/Nginx or ACK Ingress

Not all architectures terminate TLS at ALB. Some use Nginx on ECS or an Ingress controller in ACK.

### 13.1. Nginx: Reference Configuration

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    # Paths managed by the organization's certificate system.
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    # TLS policy must match org/client standards.
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

**This snippet is for study only.** It omits full proxy headers, trusted-header sanitization, timeouts, logging, security hardening, and Nginx version specifics. **Never store private keys in Git or logs.**

When authorized to update a cert on an Nginx host:

1. Verify certificate and private key match, and `fullchain` contains needed intermediates.
2. Check file permissions: web server can read cert/key without overly broad permissions for other users.
3. Run `nginx -t` after config edits on the authorized host.
4. Reload/restart only inside a change window or per operational procedure.
5. Test **externally** with exact SNI/Host; verify active NotAfter and SAN.

**Writing new PEM files to disk without reloading Nginx** leaves the TLS listener serving the old certificate. If SSL terminates at ALB, **updating Nginx at the origin will not change the cert clients receive from ALB**.

### 13.2. ACK Ingress and Kubernetes TLS Secrets

In ACK, controllers can terminate TLS via Ingress or Gateway:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-api
  namespace: shop-dev
spec:
  tls:
    - hosts:
        - api.example.com
      secretName: shop-api-tls
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-api
                port:
                  number: 8080
~~~

**Note:** this shows standard Kubernetes Ingress structure, not a guarantee that every **ALB Ingress Controller** or ACK tier uses the exact same annotations or TLS Secret handling. Pick ingress class/controller and certificate binding per the specific controller docs; when ALB controller terminates TLS at ALB, certificates may be managed via **Certificate Management Service/ALB resources** rather than plain Secrets like Nginx Ingress.

Read-only inspection:

~~~bash
kubectl -n shop-dev get ingress shop-api
kubectl -n shop-dev describe ingress shop-api
kubectl -n shop-dev get service shop-api
kubectl -n shop-dev get endpoints shop-api
~~~

**Never print Kubernetes TLS Secret contents/private keys** into logs or tickets. Verify active certificates via safe metadata/thumbprints and external `openssl s_client`, not by dumping the Secret.

## 14. Backend Returns 502/503/504: DNS and TLS May Have Passed

2026 ALB docs recommend **access logs and `upstream_status`** to separate backend status from what ALB returned to the client.

| Code | General Meaning | Inspection Path |
| --- | --- | --- |
| **400** | Invalid header/SNI/Host or request; possibly origin vhost | Host/Origin SNI, HTTP headers |
| **403** | Rejected by WAF/ACL/app; or backend health check blocked | WAF rules, SG, app auth |
| **404** | Route/path/host mismatch, wrong health path | ALB rule, ingress, Spring Boot mapping |
| **502** | Proxy/ALB received invalid response or backend returned 502 | Originating layer, `upstream_status`, origin TLS |
| **503** | No healthy backends, out of capacity, or maintenance | Server group, health checks, replicas |
| **504** | Proxy timed out waiting for upstream | App latency, DB, network, timeouts |
| **500** | Backend app exception or proxy error | Correlate request ID and application logs |

### 14.1. ALB Health Checks Differ from User Traffic

ALB health checks can use a **separate protocol, port, path, and Host**. A Spring Boot app might return 200 when a client sends `Host: api.example.com` yet return 404 to health checks if the health check domain is wrong.

Checklist:

1. Correct **HTTP vs HTTPS**? Never point an HTTP check at an HTTPS-only backend.
2. Correct **backend port** and VPC/SG path?
3. Correct **health check path**, e.g., `/actuator/health/readiness` if enabled?
4. Correct **Host header/health check domain** if vhost routing requires it?
5. Which HTTP status and latency does the backend return? Is it overloaded?
6. Are health checks passing from all relevant AZs/ALB paths?

**Do not mark 401/403/404 as "healthy" just to turn status green** when the app is actually failing; fix the health endpoint accurately and protect it properly.

### 14.2. Client-Facing TLS OK Yet Backend TLS Fails

If an HTTPS ALB listener forwards to an HTTPS backend, those are **two separate TLS hops**. Inspect the policy between load balancer and backend per current feature support: backend SSL/TLS version, port, certificate expectations, and SNI/host if supported. Never confuse a browser trusting ALB's cert with ALB being able to connect to the backend.

## 15. Redirect Loops, HSTS, and Mixed Content

### 15.1. Redirect Loop from Missing Scheme Info

A common architecture:

~~~text
Browser HTTPS → CDN/ALB HTTPS termination
                       ↓
                HTTP to Nginx/App
                       ↓
App thinks request is HTTP, redirects to HTTPS
                       ↓
Browser requests HTTPS again → loop
~~~

If the app relies on **`X-Forwarded-Proto`**, configure it accurately on load balancers/proxies and trust only authorized proxies. Never let arbitrary Internet clients spoof this header to bypass scheme/security checks.

Run:

~~~bash
# Inspect public headers/redirects only; avoid endpoints with personal data.
curl -sS -D - -o /dev/null --max-redirs 0 https://api.example.com/
curl -sS -L -D - -o /dev/null --max-redirs 5 https://api.example.com/
~~~

Check each `HTTP/1.1 301` or `302` and its `Location`. `-L` follows redirects; use `--max-redirs` to avoid long loops. For POST APIs, redirects can alter methods/bodies; never send real mutating POSTs just to test.

**Specific ALB case:** ALB docs warn that an HTTP→HTTPS redirect rule misusing a `port` variable can produce `https://domain:80/`. For standard HTTPS, configure redirect port **443**, rather than preserving port 80 from the incoming request.

### 15.2. HSTS and Browser Caching

- **HSTS** forces browsers to upgrade HTTP to HTTPS per a previously cached policy, even if the tester types `http://`.
- Browsers cache DNS, connections, HSTS, and 301s; test with a **clean/incognito client** and compare against CLI tools.
- HSTS **preload** is a long-term decision with broad subdomain impact; never enable `includeSubDomains` carelessly if some subdomains lack HTTPS.
- If HTTPS breaks, a preloaded domain cannot easily fall back to HTTP as an emergency workaround; prioritize fixing TLS.
- **Mixed content:** an HTTPS page loading HTTP scripts, images, iframes, or APIs causes browser blocks/warnings; this is not a TLS handshake failure on the main page.

### 15.3. Valid TLS Certificate Yet Browser Shows "Not Secure"

Beyond cert/chain, causes include mixed content, HTTP login forms, redirects to insecure origins, or third-party assets. Check **browser developer tools → Security/Console/Network** to see which request failed; do not replace working certs when a single HTTP asset is at fault.

## 16. Java/Spring Boot: Outbound TLS Failures from the Application

The reverse failure pattern: **clients reach Spring Boot over HTTPS fine**, yet **Spring Boot fails TLS calls to RDS/Redis/partner APIs**.

### 16.1. Notable Java Exceptions

| Java Exception | Suspect | Check |
| --- | --- | --- |
| `UnknownHostException` | Container/JVM DNS resolver, Private Zone, CoreDNS | Check FQDN from inside the Pod and namespace |
| `ConnectException: Connection refused` | Port/service not listening | Endpoint/SG/listener |
| `SocketTimeoutException: connect timed out` | Route, firewall, network | TCP path from app runtime host |
| `SSLHandshakeException: PKIX path building failed` | JVM truststore lacks CA/intermediate | Certificate chain, active truststore |
| `CertificateExpiredException` | Expired server cert or clock skew | NotBefore/NotAfter and system clock |
| `No subject alternative DNS name matching` | SAN does not match hostname | SNI/URL, cert SAN |
| `handshake_failure` | Protocol/cipher, mTLS, client cert | TLS policy, JDK, and endpoint |
| `No appropriate protocol` | Java client lacks or disabled required TLS version | JDK config and TLS security policy |

**Caution:** `PKIX path building failed` can happen even when a laptop browser succeeds because the **JVM truststore differs from the OS/browser trust store**, or the app uses a custom JDK/truststore lacking updated CAs.

### 16.2. Secret-Safe Java Investigation Workflow

1. Record the **full exception class**, primary message, source host, target FQDN/port, and JDK version without credentials.
2. From the **exact failing ECS/Pod**, test DNS and TCP.
3. Run OpenSSL/curl with the exact hostname to inspect the cert/chain visible from that host.
4. Inspect **JVM truststore path**, trusted CAs, proxy/SSL inspection, and Java TLS versions.
5. For private CAs, import the CA into the truststore under change control; never use a trust-all manager or disable hostname verification.
6. Check mTLS if the partner API demands a client certificate.
7. Check connection pooling, JVM DNS caching, and endpoint updates if errors started after DNS cutover.
8. Test in dev/staging with matching certs and paths; redeploy/restart when truststore/runtime updates require it.

**Never leave `javax.net.debug=all` enabled long-term in production**: handshake logs are massive and depending on context may expose metadata/details unsuitable for broad access. If approved for brief capture, keep scope narrow, timeboxed, masked/redacted, and separately retained.

### 16.3. Key Check: Match the Vantage Point

If `curl` on a laptop succeeds while an ACK Pod fails, **do not** conclude the partner API is universally reachable. The Pod may:

- Use a different Private Zone/cluster DNS.
- Egress through a different NAT/IP (if the partner uses an IP allowlist).
- Hit an outbound proxy/TLS inspection appliance.
- Have a different JDK truststore or TLS version.
- Be blocked by NetworkPolicy, Security Group, or egress firewall.

Always reproduce from **where the failing request actually originates**, and compare against a healthy vantage point.

## 17. DNSSEC, IPv6, and Hard-to-Reproduce Failures

### 17.1. DNSSEC Causing Regional SERVFAIL

When DNSSEC is enabled, the **registrar's DS record** and **authoritative DNSKEY/RRSIG** must stay synchronized. During a DNS provider migration, stale DS records fail to match the new provider's keys: validating resolvers return SERVFAIL while non-validating ones still resolve.

~~~bash
dig example.com DS +dnssec
dig example.com DNSKEY +dnssec
dig api.example.com A +dnssec
~~~

**Never disable DNSSEC casually in production.** Follow formal procedures to manage DS records and keys during provider migrations; disabling/enabling out of order can trigger an outage. Alibaba Cloud docs emphasize handling registrar DS records in the right sequence when disabling DNSSEC.

### 17.2. Broken IPv6 AAAA Records

- Modern browsers/OSes race or prefer IPv6 and IPv4 per internal connection policies.
- A valid A record paired with an AAAA record pointing to an unconfigured IP, blocked security rule, or missing route yields inconsistent failures.
- Test IPv4/IPv6 separately and verify **IPv6 support** on CDN/ALB and backends per region/edition.

~~~bash
# Test authorized endpoints only, with timeouts.
curl -4 -v --connect-timeout 5 --max-time 15 https://api.example.com/health
curl -6 -v --connect-timeout 5 --max-time 15 https://api.example.com/health
~~~

A failed `curl -6` can also indicate **the client network lacks IPv6**—do not automatically blame AAAA or the server.

### 17.3. DNS over HTTPS (DoH), VPN, and Hosts Files

When only one machine fails:

- Check which DNS resolver the OS or browser uses.
- Browsers using **DoH** can bypass internal DNS, causing discrepancies.
- VPN/corporate DNS may return private IPs unreachable outside the corporate network.
- A local hosts file can pin a stale IP, bypassing real DNS.
- Proxies can resolve DNS on the proxy side rather than on the client machine.
- TLS/HTTP/301 caches can mask recent DNS updates.

Testing from an independent client helps isolate the problem, yet **never conclude "ISP fault" without resolver/network data from that region**.

## 18. End-to-End Layered Investigation Flow

This is a **read/observation runbook** for an HTTPS incident. Execute write/edit actions only after change approval.

~~~mermaid
flowchart TD
    S["Incident received: domain, time, client, error"] --> DNS{"DNS returns expected A/AAAA/CNAME/NS?"}
    DNS -->|"No"| D1["Check authoritative, TTL, delegation, Private Zone, DNSSEC"]
    DNS -->|"Yes"| TCP{"TCP to endpoint:443 succeeds?"}
    TCP -->|"No"| N1["Route, SG, NACL, listener, public/private path"]
    TCP -->|"Yes"| TLS{"TLS handshake & hostname verify PASS?"}
    TLS -->|"No"| T1["Certificate, SAN, chain, SNI, trust, mTLS, cipher"]
    TLS -->|"Yes"| HTTP{"HTTP status/redirect valid?"}
    HTTP -->|"No"| H1["Edge→origin, ALB health, Host, backend, timeout, app"]
    HTTP -->|"Yes"| OK["Verify business flow, monitor multiple vantage points"]
    D1 --> V["Approved change, re-verify"]
    N1 --> V
    T1 --> V
    H1 --> V
    V --> DNS
~~~

### 18.1. 12-Step Checklist

1. Record **incident ID**, client/vantage point, timezone, exact error, request ID, and timestamp.
2. Identify the **exact hostname** and request path (strip secrets/query PII).
3. Query **NS/delegation** and A/AAAA/CNAME from authoritative and recursive resolvers.
4. For VPC-only errors, inspect **Private Zone effective scope, CoreDNS, and DNS forwarding**.
5. Test TCP to the **exact endpoint** and port.
6. Run `openssl s_client` with the **exact SNI**, verifying SAN, chain, validity, and version/cipher.
7. Identify the **TLS termination tier**: edge, ALB, ECS/Nginx, or Ingress.
8. If behind CDN/WAF, check **origin protocol, port, Host, SNI**, and origin certificate.
9. Once TLS passes, analyze **HTTP status, redirects, and ALB/CDN `upstream_status`**.
10. Inspect **backend health, Service endpoints, Spring Boot health, and DB/dependencies**.
11. Edit **only the single isolated layer**, with rollback/approval; avoid changing NS, certs, and routing simultaneously.
12. Verify from the **failing client, a healthy client, and external locations**; save evidence and update the runbook.

## 19. Four Real-World Incident Scenarios

### 19.1. Case A — Migrated NS to Alibaba Cloud DNS, Users on One ISP Get NXDOMAIN

**Context:** the org switched authoritative DNS providers last night. Operators see the right A record in Alibaba Cloud DNS, yet some customers still cannot connect.

**Testable hypotheses:**

- Registrar/registry delegation is inconsistent; some recursive resolvers still query old NS.
- Old DNS provider dropped records before cache/delegation expired.
- Negative cache still holds NXDOMAIN.
- Old DNSSEC DS fails to match new keys, returning SERVFAIL on validating resolvers while others resolve.
- A subdomain with separate NS delegation was not fully migrated.

**Resolution:**

1. Compare NS at registrar, parent delegation, and live authoritative servers.
2. Query **both old and new authoritative servers** directly from an authorized host.
3. Inspect TTL and actual NXDOMAIN/SERVFAIL responses from the failing ISP.
4. Restore matching records on the old provider during transition if policy allows.
5. If DNSSEC is active, handle DS/keys per approved procedure.
6. Monitor multiple resolvers until converged rather than flipping NS repeatedly.

**Do not conclude:** "TTL is 60 seconds, so the entire Internet updated in 60 seconds." NS/delegation and negative caches behave differently.

### 19.2. Case B — Certificate Renewed, Yet Browsers Receive the Expired Cert

**Context:** Certificate Management Service issued a new cert and ALB listener was updated, yet browsers still report `ERR_CERT_DATE_INVALID`.

**Diagnostic trace:**

~~~text
DNS query:
  api.example.com → CNAME to CDN edge
Browser TLS peer:
  CDN edge certificate (expired)
ALB origin TLS peer:
  ALB certificate (newly updated)
Root cause:
  New certificate not yet deployed to CDN edge
~~~

**Fix:** follow the CDN/WAF certificate deployment workflow for the exact domain; verify SAN, NotAfter, and client-side TLS handshake; assign owners for **every TLS termination point** and add expiry alerts. Stop repeatedly rebinding ALB certs when evidence points to the edge.

### 19.3. Case C — CDN HTTPS Returns 502, Direct ALB Works

**Context:** Edge HTTPS handshake succeeds, CDN returns 502. Backend team verifies app and DB are healthy.

**Likely findings:**

- CDN fetches origin over HTTPS; ALB origin listener 443 holds a cert for `origin.shop.example.com`.
- CDN sends `Origin SNI=api.shop.example.com`; the origin cert lacks that hostname.
- Origin SSL validation fails, so edge returns 502.

**Fix:** check origin SNI/Host and cert SAN; configure the **exact hostname served by origin** while keeping TLS verification enabled, then test from an authorized path. Also check backend health/port and CDN origin logs to separate TLS rejection from timeouts.

**Avoid:** disabling certificate verification or shifting all customer traffic directly to the public origin as a workaround without security review.

### 19.4. Case D — Only ACK Pods Fail to Resolve Internal DB Hostname

**Context:** laptops resolve public `db.example.com` normally, while `shop-api` on ACK throws `UnknownHostException` after a VPC move.

**Findings:**

- Private Zone `example.com` has effective scope bound to the old VPC.
- The ACK cluster sits in a new VPC not attached to the zone.
- Or the zone is attached to the new VPC yet lacks the `db` record, shadowing the public answer.
- CoreDNS/forwarding rules differ due to a DNS policy change.

**Fix:** inspect authoritative Private Zone, effective scope by VPC/account/region, records, and Pod DNS. Apply reviewed changes, test from a **Pod in the same namespace/VPC**, and verify DB TCP/TLS connectivity; never alter public DNS for a private resolution failure.

## 20. Mitigating Incidents Without Introducing New Risk

### 20.1. Prefer Reversible Measures

| Verified Issue | Measure to Consider | Condition |
| --- | --- | --- |
| Wrong authoritative record | Update record to correct endpoint | Owner approval, record before/after and TTL |
| Incomplete NS cutover | Keep compatible zones on old/new providers | Do not delete old records prematurely |
| Expired edge cert | Deploy valid new cert for domain at edge | Valid SAN/chain, verify handshake |
| ALB missing additional cert | Bind cert matching SNI | Verify listener and edition; avoid touching unrelated domains |
| Wrong Origin SNI | Align origin SNI/Host with cert/vhost | Keep TLS validation enabled |
| Overly strict TLS policy for allowed client | Upgrade client; evaluate compatibility policy | Never lower baseline across all production |
| mTLS client missing cert | Issue valid client credential/trust | Never disable mTLS globally |
| Wrong Private Zone scope | Attach correct VPC/forwarder | Test from inside VPC; do not leak private details |
| Redirect loop | Fix scheme/proxy trust/redirect port | Never expose plaintext HTTP |
| ALB backend Unhealthy | Fix path/protocol/port/SG or app health | Never "allow" error status codes |

### 20.2. What to Strictly Avoid in Emergency Fixes

- Never use `curl -k` or Java trust-all as a **long-term fix**.
- Never repeatedly edit DNS at the registrar without backing up the zone.
- Never open `0.0.0.0/0` on admin/backend ports just to test.
- Never bypass WAF/CDN straight to a public origin without equivalent protection.
- Never remove HSTS preload or disable HTTPS without understanding client impact.
- Never paste **private keys, JWTs, DB passwords, cookies, or PII-bearing URLs** into tickets, chats, or pipeline logs.
- Never treat one machine's success as proof for every ISP/VPC/IPv6 client.
- Never mass-restart backends when evidence shows **authoritative DNS** or **edge cert** failure.

## 21. Observability, Logs, and Post-Incident Evidence

### 21.1. Data Sources to Correlate

| Component | Evidence to Capture |
| --- | --- |
| Public DNS | NS, A/AAAA/CNAME, answers, TTL, rcode across resolvers/regions |
| Private Zone | Effective Scope, zone/records, forwarding, query source |
| CDN/WAF | CNAME, edge TLS cert, origin protocol/SNI/Host, response status |
| ALB | Listener/cert/TLS policy, access logs, upstream status, health checks |
| ECS/ACK | Security Group, Service/Ingress/Endpoints, Pod logs, app readiness |
| Spring Boot | Exceptions, latency, correlation ID, outbound DNS/TLS errors |
| Certificate Management | Issued/Deployed, SAN, NotBefore/NotAfter, renewal/hosting |
| ActionTrail/CI | Recent changes, actor, rollback/approval |
| CloudMonitor/SLS/ARMS | Availability, 5xx, TLS failures/health checks, traces, and alerts |

**Evidence archives** should omit sensitive response bodies. Favor read-only tools filtered by time window, request ID, source region, and error codes. Never upload full HAR files containing cookies/Authorization headers unmasked.

### 21.2. Sample Incident Report

~~~yaml
# Internal incident management template, not an Alibaba Cloud API.
incident_id: "INC-DNS-TLS-EXAMPLE-003"
start_time_utc: "2026-11-29T04:15:00Z"
service: "shop-api"
hostname: "api.example.com"
scope:
  affected_clients: "Subset of IPv6 / specific ISP users"
  regions: ["region-A"]
symptom:
  client_error: "ERR_CERT_COMMON_NAME_INVALID"
  http_status: null
  observed_stage: "TLS handshake Client -> CDN"
evidence:
  authoritative_dns: "NS and CNAME match"
  recursive_dns: "Resolver outputs recorded in protected appendix"
  certificate_san: "Does not contain api.example.com"
  tls_peer: "CDN edge"
  last_change: "Certificate binding updated at 04:00 UTC"
hypothesis: "Edge certificate does not cover domain"
remediation:
  change_id: "CHG-EXAMPLE"
  action: "Bind issued cert with matching SAN to CDN"
verification:
  tls_hostname_check: "PASS"
  dns_check: "PASS"
  synthetic_https: "PASS"
  time_to_detect_minutes: 5
  time_to_recover_minutes: 24
follow_up:
  - "Expiry/SAN monitoring for every TLS termination point"
  - "Pre-deploy multi-host SAN check"
owner: "platform-sre"
~~~

Timestamps and details are **illustrative only**. In practice, populate strictly from verified logs/tickets—never mark PASS without observing it. Never store raw private keys, PII, or secrets inside evidence.

## 22. Preventing DNS/TLS Failures Through Controlled Changes

### 22.1. Before Changing DNS/NS

1. Export/copy **all records and routing policies**: A, AAAA, CNAME, MX, TXT, CAA, NS, SRV, DNSSEC.
2. Check **registrar delegation**, subdomain delegations, and DNSSEC policies.
3. Build the new authoritative zone and verify answers **directly** before cutover.
4. Lower TTL **well ahead of the change window** if permitted; old caches still honor old TTLs.
5. Prepare a list of client/ISP/vantage points and business smoke tests.
6. Plan old/new provider coexistence and rollback; avoid unmanaged dual-writer DNS edits.

### 22.2. Before Changing Certificates/TLS Policies

1. Inventory **all termination points**: CDN, WAF, ALB, Nginx, Ingress, gateways, and origins.
2. Verify the full **SAN list** covers apex/`www`/`api`/required subdomains.
3. Check CA chain, algorithms, TLS policy, and approved legacy client compatibility.
4. Identify mTLS/client CAs if applicable.
5. Verify the certificate is both **Issued** and **Deployed**, not merely paid for renewal.
6. Use staged verification and a safe rollback.
7. Test across multiple networks with `openssl s_client`/browser and synthetic requests.
8. Maintain expiry alerts—e.g., **30/14/7 days** as a sample policy; match cadence to CA/Managed Service and on-call workflows.

### 22.3. Proactive Monitoring

| Canary/Monitor | Signal |
| --- | --- |
| Public DNS | NS/A/AAAA/CNAME results across resolvers, rcode, TTL |
| Private DNS | Successful resolution from ECS/ACK inside each critical VPC |
| TLS handshake | Hostname verification result, SAN/chain, and expiration date |
| HTTPS synthetic | Domain/path reachability using real SNI and Host, HTTP status |
| Origin fetch | CDN/WAF 5xx, ALB `upstream_status`, and backend health |
| App | p95/p99, error rate, `SSLHandshakeException`/`UnknownHostException` |
| Security | Edits to DNS records, NS, certificate bindings, TLS policies, SGs |
| Cost | Probe volume, log retention, CDN/WAF HTTPS traffic, and regional probes |

Never configure a monitor to "trust any cert" or merely check TCP 443 and report green. An HTTPS probe should **verify CA/hostname** and run a safe deterministic request.

## 23. Hands-On Lab: Diagnosing DNS and TLS in a Lab Environment

**Goal:** identify the failing layer and gather evidence before proposing a fix. No paid public endpoints are strictly required; parts can be practiced using simulated logs/responses.

### Part A — Map the Access Path

Assume:

- `api.example.com` is the public hostname.
- Public DNS CNAMEs to CDN.
- CDN origin-fetches HTTPS to ALB.
- ALB proxies to Spring Boot on ECS/ACK.
- `db.internal.example.com` resolves in the VPC's Private Zone.
- Some IPv6 clients fail to connect.

Diagram **public/private DNS**, **TLS Client→Edge**, **TLS Edge→ALB**, **HTTP/TLS ALB→App**, and **App→DB**. Document each layer's certificate, DNS owner, and log source.

### Part B — Diagnose from Simulated Evidence

| Test | Simulated Output | Correct Classification |
| --- | --- | --- |
| `dig api.example.com A` | NOERROR, expected CNAME/answer | Basic public DNS works |
| `curl -4` | HTTPS 200 | IPv4 path works |
| `curl -6` | Timeout | Must distinguish client/network IPv6 from AAAA/endpoint |
| `openssl s_client -servername api.example.com` | Cert SAN contains only `www.example.com` | TLS hostname mismatch |
| CDN access log | 502 origin fetch | Edge→origin or backend, not automatically DNS |
| ALB health | Unhealthy, health path returns 404 | Wrong backend health path/Host |
| ECS in VPC B | Private Zone NXDOMAIN | Inspect scope/records/forwarding |
| Java log | PKIX path building failed | JVM truststore/chain differs from browser |

Write **what additional evidence is needed** per row rather than jumping to a fix from a single observation.

### Part C — Non-Destructive Inspection Commands

For **authorized** domains and endpoints:

1. Use `dig/nslookup/Resolve-DnsName` to inspect A/AAAA/CNAME/NS.
2. Compare authoritative vs recursive; record TTL, rcode, resolver name.
3. Use `curl -v` to inspect connected IP and HTTP status.
4. Use `openssl s_client -servername` to verify hostname, NotAfter, issuer/chain.
5. Use `curl --resolve` with a test IP to compare DNS path vs origin path if authorized.
6. Inspect ALB or CDN listeners/certificates in **read-only** mode.
7. For Private Zone checks, run lookups from a lab ECS/Pod **in the same VPC**.
8. Save redacted outputs and document **hypotheses, disproving tests, and conclusions**.

Learners must never use `--insecure`, delete certs, alter production DNS, or disable WAF/TLS for lab work.

### Part D — Tabletop Change and Post-Change Verification Drill

Case 1: Old and new NS hold differing records → draft a sync/cutover plan covering TTL, DNSSEC, and rollback.

Case 2: Cert renewed yet edge returns old cert → locate termination point and deployment steps.

Case 3: CDN origin 502 from wrong SNI → describe setting origin Host/SNI to match cert without disabling verification.

Case 4: Only Java client fails PKIX → separate JVM truststore from browser truststore and test from the same VPC.

Case 5: ALB redirects to `https://domain:80/` → identify likely misconfigured redirect port.

### Part E — Acceptance Criteria

Learners pass when they:

- Correctly separate **DNS vs TCP vs TLS vs HTTP/backend**.
- Pinpoint the exact **layer presenting the certificate or generating the response**.
- Compare **authoritative vs recursive DNS** and explain TTL/negative caching.
- Use SNI in OpenSSL checks and `curl --resolve` when authorized.
- Explain **edge cert vs origin cert** and **Origin SNI vs Origin Host**.
- Propose fixes **without disabling security controls**.
- Record before/after evidence, multi-vantage verification, and a rollback plan.

## 24. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Calling every HTTPS error "DNS issue" | Edits wrong NS/records when cert expired | Separate DNS → TCP → TLS → HTTP |
| Fixing origin cert when edge serves stale cert | Browsers keep failing | Identify actual TLS termination tier |
| Using raw IP in HTTPS URL to test cert | Lacks SNI, Host, and hostname verification | Use domain or `--resolve` |
| Using `curl -k` as a fix | Hides MITM/CA/SAN errors | Fix chain/hostname/trust |
| Querying only one recursive resolver | Misses cache/ISP/split DNS differences | Compare multiple resolvers and authoritative |
| Treating Alibaba console records as authoritative regardless of NS | Edits wrong provider | Check registrar/delegation |
| Lowering TTL after NS change and waiting 60s | No effect on cached old records | Lower ahead of change window; retain old provider |
| Ignoring AAAA records | IPv6 client cohort fails | Test both address families |
| Confusing NXDOMAIN with NODATA | Unnecessary record deletion/edits | Read RCODE and record type |
| Skipping DNSSEC check on SERVFAIL | Misses DS/key mismatch | Verify chain and registrar procedures |
| Using public DNS to declare Private Zone healthy | ECS/ACK still fails resolution | Test inside VPC and inspect effective scope |
| Enabling overlapping Private Zone without records | Shadows public records inside VPC | Check recursive fallback/scope |
| Assuming valid ALB cert means valid CDN cert | Clients still see warnings | Inspect every TLS hop |
| Confusing SNI and Host | 502/400/404 during origin fetch | Check TLS SNI and HTTP Host separately |
| Restarting Spring Boot repeatedly on 502 | Worsens impact when origin TLS is wrong | Check access/upstream logs and health checks |
| Treating open TCP 443 as working HTTPS | Misses cert/redirect failures | Verify TLS + run business smoke tests |
| Accepting HTTP 200 without checking mixed content | Browsers still warn | Inspect DevTools Security/Console |
| Turning off mTLS for legacy clients | Loses mutual authentication | Provision valid client cert/CA |
| Testing only from laptop | Misses PrivateZone/JVM/egress differences | Reproduce from failing vantage point |
| Pasting TLS keys and HARs into tickets | Leaks secrets and sensitive data | Store only metadata/redacted evidence |
| Enabling weak TLS policies permanently | Increases security risk | Upgrade clients; make controlled changes |
| Skipping multi-region post-change checks | One ISP/edge remains broken | Multi-vantage synthetics + monitoring |

## 25. Self-Check Questions

1. Why does an HTTP 502 from CDN usually indicate client→edge DNS/TLS succeeded?
2. Distinguish **NXDOMAIN**, **NOERROR without A**, and **SERVFAIL**.
3. Why might an A record look correct in the console while users still get an old IP?
4. When changing authoritative NS, why keep matching records on both old and new providers during migration?
5. A Private Zone is bound to VPC A while the ACK cluster is in VPC B. What can happen?
6. What happens when a registrar's DNSSEC DS fails to match DNSKEY?
7. Why can `https://203.0.113.10` report a cert error even when `https://api.example.com` is valid?
8. At which layers are SNI and HTTP Host headers used?
9. Does `*.example.com` cover `v2.api.example.com`?
10. Why does a newly issued certificate not guarantee users receive the new cert?
11. If browsers receive a valid CDN cert yet CDN returns 502 on HTTPS origin fetch, what are three suspects?
12. Does checking origin SNI require disabling TLS verification?
13. What should you check when ALB health checks return 404 while direct app requests return 200?
14. Why does `curl -k` defeat the purpose of a TLS check?
15. How do you distinguish a TCP timeout from a TLS handshake failure?
16. Can Java throw `PKIX path building failed` while Chrome works normally? Why?
17. After editing ACK ConfigMap/DNS, why test from a Pod/ECS in the same VPC?
18. What extra evidence is needed when a system fails only on IPv6?
19. Why can HSTS cause browsers to hit HTTPS even when users type HTTP?
20. Is HTTP 200 on one laptop enough to close an incident, or are broader checks needed?
21. When a client receives `https://domain:80/` after a redirect, what should you check in ALB?
22. Should you disable mTLS when one client fails to send a certificate? Why?
23. After fixing a certificate, which alerts help prevent recurrence?
24. Why does a public `nslookup` from the Internet not prove IDC-to-VPC DNS forwarding works?
25. When DNS and certificate changes happen close together, how do you avoid editing the wrong tier?

**Hints:** (1) Edge already returned HTTP. (2) Nonexistent name, name exists without record type, resolver failure. (3) TTL/cache/wrong NS. (4) Unsynchronized delegation/caches. (5) Missing private resolution/NXDOMAIN. (6) Validation SERVFAIL. (7) Missing SNI/hostname. (8) TLS vs HTTP. (9) No. (10) Binding/edge/origin mismatch. (11) Origin protocol, SNI/Host, cert/port. (12) No. (13) Path/Host/protocol. (14) Skips CA/hostname verification. (15) TCP test then OpenSSL. (16) Separate JVM truststore. (17) Different resolver/scope. (18) A/AAAA, client IPv6, route/listener. (19) Browser upgrade policy. (20) Multi-vantage, TLS verification, business flows/logs. (21) Redirect port should be 443. (22) No, issue valid client cert. (23) Expiry/SAN/chain/deployment checks. (24) Private Zone/forwarder path. (25) Layer-by-layer triage, before/after records.

## 26. Official References

Links reflect the **2026 Alibaba Cloud Documentation Center**. Always verify exact region, edition, console paths, listener/SSL capabilities, and org policies before acting. Documentation does not replace production change approvals.

1. [Alibaba Cloud DNS — Troubleshoot DNS resolution issues](https://www.alibabacloud.com/help/en/dns/pubz-quick-troubleshooting-of-problems-not-effective) — authoritative/recursive checks, caching, and regions.
2. [Alibaba Cloud DNS — DNS resolution FAQ](https://www.alibabacloud.com/help/en/dns/pubz-parse-does-not-take-effect-unable-to-access-website-faq) — record errors, TTL, CNAME, TXT, and verification.
3. [Alibaba Cloud DNS — Why is my domain not resolving?](https://www.alibabacloud.com/help/en/dns/why-does-domain-name-resolution-not-take-effect) — domain expiry, NS/delegation, subdomains, default line.
4. [Alibaba Cloud DNS — Private Zone effective scope](https://www.alibabacloud.com/help/en/dns/pvtz-effective-scope-settings) — zone/VPC association.
5. [Alibaba Cloud DNS — Private Zone quick start](https://www.alibabacloud.com/help/en/dns/pvtz-quickly-use-the-built-in-domain-name-resolution) — private authoritative records and fallback.
6. [Alibaba Cloud DNS — DNSSEC](https://www.alibabacloud.com/help/en/dns/pubz-dnssec) — DS/DNSKEY and safe disable ordering during migration.
7. [Alibaba Cloud DNS — Migrate DNS with minimal interruption](https://www.alibabacloud.com/help/en/dns/pubz-how-to-smoothly-migrate-domain-name-resolution-to-alibaba-cloud-dns) — NS/record sync and verification.
8. [Certificate Management Service — Troubleshoot certificate deployment](https://www.alibabacloud.com/help/en/ssl-certificate/troubleshoot-ssl-certificate-deployment-failures) — domain mismatch, chain, keys, and proxies.
9. [Certificate Management Service — Incomplete certificate chain](https://www.alibabacloud.com/help/en/ssl-certificate/the-certificate-chain-is-incomplete) — verifying with OpenSSL `s_client`.
10. [Certificate Management Service — Renewal and expiration](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-official-certificate-renewal) — renewal does not equal deployment.
11. [ALB — Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates) — default/additional certs, SNI, and mTLS.
12. [ALB — Create and manage listeners](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners) — HTTPS/QUIC listeners and security policies.
13. [ALB — TLS security policies](https://www.alibabacloud.com/help/en/slb/application-load-balancer/tls-security-policies) — protocols/ciphers and client compatibility.
14. [ALB — Troubleshoot health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/how-do-i-troubleshoot-health-check-errors) — Host/path/protocol and backend.
15. [ALB — Error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description) — `upstream_status`, 502/503/504.
16. [CDN — HTTPS troubleshooting guide](https://www.alibabacloud.com/help/en/cdn/user-guide/https-troubleshooting-guide) — certs, TLS, mixed content, redirects, and origin fetch.
17. [CDN — Configure origin SNI](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-sni) — Origin SNI vs Origin Host.
18. [CDN — Troubleshoot origin fetch](https://www.alibabacloud.com/help/en/cdn/user-guide/back-to-origin-troubleshooting) — 502 and origin certificates.
19. [CDN — Configure HTTPS certificate](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-an-ssl-certificate) — edge certificates.
20. [CDN — Configure origin protocol](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-origin-protocol-policy) — edge→origin HTTP/HTTPS.
21. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — Pod DNS policy, CoreDNS.
22. [OpenSSL — s_client manual](https://docs.openssl.org/3.0/man1/openssl-s_client/) — SNI and certificate verification options.
23. [curl — Command line options](https://curl.se/docs/manpage.html) — `--resolve`, `-v`, TLS verification, and redirects.

---

**Takeaway:** Troubleshooting DNS/TLS never starts with restarting applications or swapping certificates blindly. Identify the **hostname and vantage point**, check **authoritative/recursive DNS**, **TCP**, **TLS peer/certificate/SNI**, and then **HTTP routes and backends**. Alibaba Cloud architectures can have **multiple TLS termination layers** and **both public and private DNS scopes**; fix only the proven layer, preserve security verification, and confirm resolution with **before/after evidence across multiple vantage points**.

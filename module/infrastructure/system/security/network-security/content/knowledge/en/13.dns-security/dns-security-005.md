# DNSSEC

**DNSSEC (Domain Name System Security Extensions)** is a suite of DNS extensions providing **data origin authentication** and **data integrity verification** through digital signatures and a chain of trust. When DNSSEC is properly deployed and resolvers perform validation, attackers can hardly replace a signed DNS record with forged data and still have the answer pass verification.

DNSSEC solves a specific problem: **how do we know the DNS data received matches what the authoritative DNS zone published and was verified along a chain of trust?** DNSSEC does not encrypt queries, does not hide which domain a user looks up, and does not certify that the target website or IP is safe. Nor does it stop an authorized administrator from accidentally signing a wrong record.

In the **SECURITY_NETWORK_SECURITY** module, DNSSEC is one DNS defensive layer that must work alongside network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, wireless security, cloud controls, query monitoring, and application security. This lesson focuses on how DNSSEC works, how to deploy, test, and monitor it, and how to troubleshoot validation failures.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the security properties DNSSEC provides and those it **does not** provide.
2. Describe the relationships among **authoritative DNS**, **recursive resolvers**, **validating resolvers**, and clients.
3. Identify the roles of **DNSKEY, RRSIG, DS, NSEC, and NSEC3**.
4. Explain the **chain of trust** from root through TLD down to the target domain zone.
5. Distinguish validation outcomes: **secure**, **insecure**, **bogus**, and **indeterminate**.
6. Understand the practical meaning of the **DO, AD, and CD** flags in DNS queries.
7. Plan zone signing, DS publication, key rollovers, and DNS provider migrations without causing resolution outages.
8. Diagnose DNSSEC scenarios causing SERVFAIL, expired signatures, or DS mismatches.
9. Build DNSSEC testing and monitoring in authorized environments.

## 2. Why Does Traditional DNS Need Security Extensions?

DNS translates names like **www.shop.example** into resource data, such as IP addresses, MX, CNAME, or other records. In traditional DNS, receiving a response **carries no digital signature proof** demonstrating the data was published by the authoritative zone.

If an attacker controls a point along the resolution path, exploits a software vulnerability, or poisons a cache, users may receive forged records, such as an IP address outside the real service. **DNS cache poisoning** is one of the risks that drove DNSSEC's creation. DNSSEC uses digital signatures so validating resolvers verify the authenticity of signed data, thereby reducing the risk of accepting answers tampered with in transit or in cache.

However, distinguish three separate questions:

| Question | Appropriate Control Layer |
| --- | --- |
| Was the DNS data signed by the authoritative zone and protected from unauthorized modification? | **DNSSEC** with a valid trust chain and validator |
| Are queries and responses between client and resolver protected from eavesdropping and tampering on that path? | **DoT/DoH**, or an equivalent secure channel depending on architecture |
| Does the HTTPS application connect to the right server and encrypt application data? | **TLS**, checking certificates and service identity |

These three goals are related yet **cannot substitute for one another**. DNSSEC does not protect the confidentiality of queried domain names; DoH/DoT encrypts transit to the resolver but does not itself prove the resolver validated source data with DNSSEC.

## 3. Components in the DNSSEC Resolution Path

| Component | Role | DNSSEC-Related Responsibility |
| --- | --- | --- |
| **Client / stub resolver** | Sends DNS queries for applications | Trusts configured resolvers or validates DNSSEC itself if supported |
| **Recursive resolver** | Queries other DNS servers and caches results | Fetches required data, manages caching, and answers clients |
| **Validating resolver** | Recursive resolver or component performing DNSSEC verification | Checks signatures and trust chains starting from trust anchors |
| **Authoritative nameserver** | Publishes records for zones over which it has authority | Serves RRsets, DNSKEY, RRSIG, and proof of non-existence when signed |
| **DNS operator / DNS provider** | Operates DNS zones and change workflows | Signs zones, manages keys, renews signatures, keeps nameservers consistent |
| **Registrar / registry / parent zone** | Manages domain delegation and parent information | Places the appropriate DS record into the parent zone per procedure |

A resolver capable of recursive queries **does not necessarily have DNSSEC validation enabled**. Likewise, a signed domain **does not guarantee all end devices receive validated results** if clients use a non-validating resolver or if the resolver-to-client path is tampered with.

### 3.1. Where Is Data Signed and Where Is It Validated?

**Zone signing** is typically performed by the authoritative DNS operator or a dedicated signing pipeline. When queried, nameservers serve the signed data. Verification is typically performed by a **validating resolver**, which holds a trusted **trust anchor** and validates the signature chain down to the target zone.

~~~mermaid
flowchart LR
    C["Application / stub resolver"] -->|"Query"| R["Recursive + validating resolver"]
    R -->|"Fetch trusted data"| ROOT["Root DNS"]
    R -->|"Query delegation / DS"| TLD["TLD / parent zone"]
    R -->|"Query RRset, RRSIG, DNSKEY"| AUTH["Zone authoritative DNS"]
    ROOT -. "Chain of trust" .-> TLD
    TLD -. "DS authenticates DNSKEY" .-> AUTH
    R -->|"Validated result or error"| C
~~~

This diagram shows logical roles: in practice there are caches, multiple authoritative servers, forwarding resolvers, and queries are not necessarily re-sent to every component each time.

## 4. Core Record Types

### 4.1. DNSKEY: The Zone's Public Key

**DNSKEY** publishes the public key that validators use to verify DNSSEC signatures. The corresponding private key must be protected by the DNS zone operations system; **never expose private keys in DNS or source repositories**.

In traditional operations, two roles are often distinguished:

- **Zone Signing Key (ZSK):** key used to sign most of the zone's data RRsets.
- **Key Signing Key (KSK):** key commonly used to sign the DNSKEY RRset; the parent DS record typically points to the KSK.

This is an **operational separation of roles**, not a strict mandate that every zone use two distinct physical keys. A zone can use a **Combined Signing Key (CSK)** or other key management schemes, as long as DNSSEC protocol relationships hold.

### 4.2. RRSIG: Signature for a Record Set

DNSSEC signs by **RRset** (*Resource Record Set*): records sharing the same owner name, class, and type form one set. **RRSIG** holds the digital signature and metadata enabling validators to verify that RRset with the matching DNSKEY.

An RRSIG includes fields such as algorithm, key tag, signature inception time (*inception*), expiration time (*expiration*), and the signed RRset type. Hence **skewed clocks or expired signatures** can render a signed zone invalid to validating resolvers.

**DNSSEC proves the authenticity of the entire record set**, not that the record points to the right or healthy system. For instance, an erroneous IP entered and validly signed by an administrator will still pass DNSSEC validation.

### 4.3. DS: Linking Parent Zone to Child Zone

**DS (Delegation Signer)** is published in the **parent zone** and contains a cryptographic digest tied to one of the child zone's DNSKEYs. A DNSSEC-enabled parent zone protects DS so validators can verify that the child's key is authorized from the trust chain above.

Conceptual example:

- Parent zone **example** publishes a DS for child zone **shop.example**.
- Child zone **shop.example** publishes its own DNSKEY and RRSIGs.
- Validators verify the DS authenticated by the parent, then use the DS to link to the child's matching DNSKEY.

These names are **illustrative training models**. On the live Internet, registries/registrars enforce specific DS management workflows. **DS lives at the parent—not as a record you can merely add inside the child zone and assume forms a public trust chain.**

### 4.4. NSEC and NSEC3: Proof of Non-Existence

DNSSEC does not only authenticate records that **exist**. When a name or record type does not exist, resolvers must verify that negative answers (NXDOMAIN or NODATA) were not forged.

- **NSEC** provides signed proof of intervals of non-existent names/types, though it can expose zone name structures via enumeration.
- **NSEC3** uses hashed names to hinder direct enumeration of certain names; however, **it does not guarantee complete domain hiding** against dictionary guessing, public record analysis, or other data sources.

NSEC3 includes deployment options like opt-out with validation and operational trade-offs; follow your signing platform's documentation rather than enabling defaults blindly without understanding their impact.

### 4.5. Summary Table

| Record | Typical Location | Purpose |
| --- | --- | --- |
| DNSKEY | Signed zone | Publishes public keys used for verification |
| RRSIG | Same zone as signed RRset | Digital signature and validity window of the RRset |
| DS | Parent zone of delegated zone | Anchors child zone key into parent's trust chain |
| NSEC | Zone signed with NSEC | Authenticates non-existence of names/record types |
| NSEC3 | Zone signed with NSEC3 | Authenticated denial using hashed names to reduce direct listing |

Terms like **KSK** and **ZSK** describe key roles; **DNSKEY**, **RRSIG**, and **DS** are the actual DNS record types.

## 5. How Does the Chain of Trust Work?

**Chain of trust** is the verification link from a trust anchor trusted by the validator down to the target zone's DNSKEY and signatures.

For public DNS, most validating resolvers start from the **root DNS trust anchor** provisioned and updated through the resolver's trust mechanism. Root signs delegation data validating the TLD; the TLD signs the DS linking to the child zone; finally the child zone signs RRsets containing answer records.

~~~mermaid
flowchart TD
    TA["Trust anchor: trusted root DNSKEY"] --> R["Verify root DNSKEY/RRSIG"]
    R --> D1["Verify DS for TLD"]
    D1 --> K1["Match TLD DNSKEY and signature"]
    K1 --> D2["Verify child zone DS at TLD"]
    D2 --> K2["Match child zone DNSKEY"]
    K2 --> A["Verify RRSIG on A/AAAA/MX/... RRset"]
    A --> OK["Result authenticated along chain of trust"]
~~~

If a **signed** parent zone proves there is **no DS** for a delegation, validators recognize the path to that child zone as an **insecure delegation** under DNSSEC rather than automatically treating it as an attack. Conversely, if the parent publishes a DS and the child's DNSKEY/RRSIG **do not match**, the result can be deemed **bogus** and resolution fails.

### 5.1. Valid Scenario Example

Suppose an administrator signs zone **shop.example** in a training environment with an appropriate parent and trust anchor. The child publishes DNSKEY and RRSIGs for web records, while the parent publishes the matching DS. A validating resolver holding that environment's trust anchor will:

1. Validate the parent's DNSSEC data from the trust anchor.
2. Inspect shop.example's DS and match it against the child DNSKEY.
3. Verify the RRSIG on the RRset holding web addresses.
4. Return the data once all steps validate, per resolver policy.

Names under **.example** are for illustration, not an example of a public DNSSEC chain resolvable on the live Internet.

### 5.2. When DS Exists Without a Matching Key

If a registrar/registry still holds a DS pointing to an old key while a new DNS provider stopped publishing that DNSKEY, resolvers cannot validate the child zone. In a normal validating resolver, validation failure produces **SERVFAIL** or an equivalent resolution error, even while nameservers still serve A/AAAA data.

**This is a critical operational pitfall:** migrating DNS providers, rotating keys, or turning off zone signing must be coordinated with parent DS state, cache lifetimes, and validation policies.

## 6. DNSSEC Validation Outcome States

Common conceptual states:

| State | Meaning | Interpretation |
| --- | --- | --- |
| **Secure** | Valid trust chain exists and data validated cleanly | Signature valid at validation time; does not mean target host is safe |
| **Insecure** | Data lacks a required DNSSEC signing chain, and unsigned state is validly confirmed in delegation model | Not protected end-to-end by DNSSEC; not an error itself |
| **Bogus** | Data expected to validate along trust chain failed verification | Typically leads to SERVFAIL at validating resolvers |
| **Indeterminate** | Insufficient basis or missing suitable trust anchor to reach a validation conclusion | Check resolver configuration and context |

**Secure** does not certify "the website is free of malware"; it only states the DNS data authenticated under DNSSEC. **Insecure** does not prove DNS poisoning; the domain may simply not deploy DNSSEC yet.

### 6.1. SERVFAIL Is Not NXDOMAIN

- **NXDOMAIN:** in DNS semantics, the queried name does not exist; for DNSSEC-signed zones, accompanied by signed proof of non-existence.
- **NOERROR/NODATA:** the name may exist, yet lacks an RRset of the queried type; with DNSSEC, authenticated via NSEC/NSEC3.
- **SERVFAIL:** the resolver encountered a processing, upstream query, or validation error; **never means the domain does not exist**.

Therefore, a DNSSEC-signed domain returning SERVFAIL must not be "fixed" by blindly turning it into NXDOMAIN or editing records before finding the root cause.

## 7. DO, AD, and CD Flags in Queries and Responses

Three flags commonly appear when inspecting DNSSEC:

| Flag | Meaning | Key Reminder |
| --- | --- | --- |
| **DO** (*DNSSEC OK*) | Bit in EDNS extension indicating client/resolver accepts related DNSSEC data | Requests DNSSEC data; **does not itself enable DNSSEC validation** |
| **AD** (*Authenticated Data*) | Bit in DNS header indicating resolver validated relevant data per policy | Trustworthy only if you trust the resolver and response path; not a signature |
| **CD** (*Checking Disabled*) | Requests resolver bypass normal DNSSEC validation checks for the query | Useful for diagnostics; neither a fix nor a security control |

For instance, **`dig +dnssec`** sets the DO bit to request DNSSEC records, yet **`dig` by default does not perform full signature verification merely because this flag is passed**. If you see AD in a response, recognize it as a signal from the resolver you queried—not immutable proof to trust over an unprotected link.

### 7.1. Limitations When Interpreting Responses

- A resolver may have checked DNSSEC without setting AD due to policy or how the client sent the query.
- A response lacking RRSIG in the ANSWER section does not prove a zone is unsigned, depending on query type, caching, or resolver behavior.
- You may set CD to retrieve data while investigating a validation failure, but **never enable CD for end users as a permanent workaround**.
- When using forwarders, know **which component actually performs validation** and whether the path from it to the client is trusted.

## 8. Lifecycle of Deploying DNSSEC for a Zone

Safe DNSSEC deployment requires coordinating **DNS zones, signing keys, parent DS, cache propagation windows, and monitoring**.

### Step 1 – Inventory and Ownership Mapping

Identify managed domains and zones, authoritative DNS providers, registrars, admin accounts, who has permission to edit DS, backup policies, and incident contacts.

Audit DNS-dependent services: web, API, email, VPN, internal DNS resolvers, cloud workloads, and partner integrations. Establish **who owns the zone** and **who can edit records at the parent**.

### Step 2 – Verify Provider Capabilities

Confirm whether authoritative DNS supports DNSSEC signing, DNSKEY/RRSIG, NSEC/NSEC3, automated key rollover, and monitoring. If using multiple DNS providers, establish an appropriate multi-provider signing strategy; never naively combine unsynchronized RRsets across providers.

### Step 3 – Prepare Keys and Sign the Zone

Select key management practices and algorithms supported by the resolver ecosystem, aligned with organizational and provider policies. Private keys must be access-controlled, securely stored, and recoverable if needed. Schedule signature monitoring and automatic re-signing before expiration.

### Step 4 – Verify Signed Contents Before Publishing DS

Verify that DNSKEYs appear cleanly on authoritative nameservers, RRSIGs have valid lifetimes, RRsets are served consistently, and negative responses include NSEC/NSEC3 where needed. During staging, DNSSEC is not yet linked from the parent; public validation results will reflect that delegation state.

### Step 5 – Publish DS at the Parent via Registrar Workflow

Once the child is ready, push the matching DS details to the parent through the registrar or registry. Never assume enabling DNSSEC at the DNS provider automatically publishes an accurate DS at the parent.

**Publishing DS is a critical transition:** once validating resolvers observe the parent-to-child chain, any key or signature error can turn queries for the zone bogus.

### Step 6 – Test from Multiple Validating Resolvers

Test common records, negative queries, IPv4/IPv6, both UDP and TCP DNS, and before/after TTL windows. Inspect authoritative DNS responses and independent validation results to pinpoint whether issues stem from the zone, parent, or network.

### Step 7 – Maintain, Monitor, and Roll Keys

Configure alerts for:

- Expiring or expired RRSIGs.
- Missing, mismatched, or inconsistent DNSKEY and DS records.
- Unexpected changes in parent delegation or nameservers.
- Spikes in SERVFAIL and validation failures.
- TCP/UDP DNS connectivity failures, truncated responses, or resolution outages.

Document procedures for **key rollovers, provider migrations, key compromise, and recovery** before you need them in an incident.

## 9. KSK, ZSK, CSK, and Key Rollover

**Key rollover** is replacing signing keys while preserving verifiability for data that may still reside in resolver caches.

### 9.1. ZSK Rollover

In a split KSK/ZSK model, changing the ZSK primarily affects data RRsets signed by the ZSK. The workflow typically involves:

1. Preparing the new key and validity schedule.
2. Publishing the required DNSKEY so validators can verify new signatures.
3. Transitioning RRset signing per provider mechanism, factoring in cache durations and RRSIG lifetimes.
4. Removing the old key or signatures only after data referencing the old key has aged out.
5. Monitoring validation throughout the process and verifying post-transition.

Details of **pre-publish**, **double-signature**, or other methods vary by platform. Never pick an arbitrary hardcoded wait time without accounting for TTL, propagation time, and your system's signing mechanism.

### 9.2. KSK Rollover and Parent DS

When rotating a key linked by DS, coordinate **child DNSKEY** with **parent DS**. If the parent points to a deleted key or the child has not published the matching key, validating resolvers may treat the zone as bogus.

A conservative plan normally allows an adequate **overlap period** between old and new keys, updates DS through the parent workflow, waits for cached records to expire, and verifies validation before withdrawing the old key completely.

No single sequence fits every provider workflow, especially during provider migrations or CSK setups. **Use a tested provider/registry runbook and perform changes under monitoring.**

### 9.3. Private Key Compromise Risk

DNSSEC only protects as long as signing keys remain protected. If a private key is compromised, an attacker holding it can generate valid signatures within that key's/trust chain's scope and undermine authentication. Maintain a plan to rotate keys, update DS if applicable, preserve evidence and retire old keys, and lock down DNS/registrar accounts with MFA and least privilege.

## 10. Migrating Authoritative DNS Providers and Handling DS

Migrating a DNS zone is one of the easiest ways to trigger a DNSSEC outage.

Suppose a zone is signed at **Provider A**, and the parent has a DS pointing to A's key. The organization switches to **Provider B**, which uses different keys. If nameservers switch to B while the parent DS still points to A's key and B does not publish a trusted matching key, the result can be **SERVFAIL across validating resolvers**.

Approaches depend on provider capabilities and availability requirements:

- **Trust-chain-preserving migration:** coordinate DNSKEY, DS, zone signing, and NS cutover timing via a supported multi-provider signing or key-transfer plan.
- **Migration via an unsigned/unlinked DS phase:** applicable in appropriate circumstances when moving between incompatible platforms; this **temporarily removes public DNSSEC chain protection** and requires careful risk evaluation, cache waiting, approval, and verification.

Do not treat "deleting DS right away" as a risk-free fix: old DS records can linger in caches, and removing DS drops DNSSEC authentication at the delegation. Coordinate with the registrar, DNS providers, SOC/NOC, and service owners.

### 10.1. Migration Checklist

| Item | Questions to Answer |
| --- | --- |
| Parent DS | Which key does current DS point to, who can edit it, what is its TTL? |
| Child DNSKEY | Which keys does the new provider publish and what signs them? |
| RRSIG | When do signatures expire, and do both providers serve consistent data? |
| NS delegation | In what sequence are parent NS and child NS updated? |
| Caching | How long can resolvers retain old data? |
| Monitoring | Are secure/bogus checks running across multiple networks and times? |
| Rollback | Can you revert to a validly signed state without creating a DS mismatch? |

## 11. Checking DNSSEC Operations with Tools

The commands below **only demonstrate how to read outputs**. Substitute a zone you own or are authorized to test, and replace the resolver IP with an **active test resolver**. Do not expect documentation placeholder names to return live data.

### 11.1. Requesting DNSSEC Data with dig

~~~bash
# Query apex DNSKEY and request DNSSEC data.
dig +dnssec +multi @127.0.0.1 your-domain.tld DNSKEY

# Query DS: in DNSSEC, a zone's DS is published by its parent.
dig +dnssec +multi @127.0.0.1 your-domain.tld DS

# Query A record and related DNSSEC records when provided by the resolver.
dig +dnssec +multi @127.0.0.1 www.your-domain.tld A

# Test negative response (chosen name does not exist in test zone).
dig +dnssec +multi @127.0.0.1 missing-label.your-domain.tld A
~~~

**Note:** these commands send real DNS queries to the chosen resolver IP. If there is no resolver at **127.0.0.1**, replace it with your lab resolver. **`dig +dnssec`** sets the DO bit and prints returned DNSSEC records; it **does not execute the full verification workflow** of a validating resolver by itself.

### 11.2. Checking Validation

Where **delv** and an appropriate trust anchor are available, you can verify validation capability:

~~~bash
delv @127.0.0.1 www.your-domain.tld A
~~~

Tool availability and built-in trust anchors vary by machine. For a **private lab zone** outside the public root chain, configure a custom trust anchor per resolver/tool documentation; public Internet resolvers cannot validate arbitrary private zones.

### 11.3. Steps to Read Results

1. Check **response code**: NOERROR, NXDOMAIN, SERVFAIL, or transport error.
2. Check **DO/AD/CD**, which resolver answered, and whether you trust it.
3. Check that **DNSKEY, DS, and RRSIG** are present where expected, within validity windows, and using supported algorithms.
4. For negative results, check **NSEC/NSEC3** proof and signature validity.
5. If only validating resolvers return SERVFAIL while authoritatives still serve data, investigate the validation chain instead of hastily editing A records.

Never rely on a single response to declare an entire deployment healthy. Account for caches, multiple nameservers, multiple networks, IPv4/IPv6, and key rollovers.

## 12. Common DNSSEC Errors and Isolation

| Symptom | Possible Cause | Priority Checks |
| --- | --- | --- |
| Validating resolver returns SERVFAIL; non-validating appears to return A | Invalid signature, DS mismatch, missing DNSKEY, or broken DNSSEC data | Trace DS → DNSKEY → RRSIG chain; inspect validator logs |
| Occurs right after DNS provider change | Parent DS still points to old key; DNSKEY/NS out of sync | Compare parent DS vs. child DNSKEY and cache state |
| Fails only for certain names or record types | Missing or inconsistent RRset/RRSIG; bad denial of existence | Inspect RRset, matching RRSIG, and NSEC/NSEC3 |
| Errors appear near signature expiration | Expired RRSIG or skewed clocks | Check inception/expiration and signer/validator clocks |
| UDP DNS fails while TCP DNS works | Response size, EDNS, MTU, fragmentation, or path filtering | Check resolver, UDP/TCP 53 firewalls, truncated flags |
| Some resolvers fail, others succeed | Differing caches, trust anchors, algorithms, or validation policies | Compare logs, timestamps, and resolver lists |
| Signed NXDOMAIN prevents client access | Name truly missing or app querying wrong name | Distinguish valid denial from misconfigured zone data |
| DNSKEY and RRSIG exist, yet state is not secure | No DS at parent or missing matching trust anchor | Check parent chain and validator configuration |

### 12.1. Why SERVFAIL Alone Is Not a Diagnosis

SERVFAIL can arise from **DNSSEC validation failure**, or from unreachable authoritative servers, timeouts, forwarding bugs, or other resolver issues. To conclude DNSSEC is the cause, inspect **validation logs, signature chains, parent/child state, and nameserver reachability**.

### 12.2. Expired RRSIGs and Clock Issues

DNSSEC signatures carry inception/expiration timestamps. If a signing pipeline stalls and fails to re-sign before expiry, validating resolvers reject records that still sit in the authoritative zone. Skewed clocks on either the signer or the validating resolver can also trigger time-validity errors.

Mitigation: monitor **remaining RRSIG validity** and time synchronization (NTP), alerting early enough to intervene; never wait for users to hit SERVFAIL.

### 12.3. UDP/TCP, EDNS, and Large Responses

DNSSEC responses can be larger than unsigned DNS due to RRSIG, DNSKEY, and denial-of-existence proofs. When a UDP response cannot fit cleanly, DNS relies on **truncated responses** and retrying over **TCP 53**. Firewalls or ACLs blocking TCP 53, mishandled EDNS, or dropped UDP fragments can cause intermittent resolution failures.

Therefore, securing DNS never means "allow UDP 53 only." Test both UDP and TCP paths, response sizes, EDNS buffer sizes, and MTU across managed infrastructure.

## 13. Which Risks Does DNSSEC Not Solve?

| Risk / Requirement | Does DNSSEC Solve It Directly? | Complementary Controls |
| --- | --- | --- |
| Cache poisoning of signed zones when validators work properly | Yes, via origin authentication and integrity within the trust chain | Patch resolvers, protect trust anchors and key operations |
| Eavesdropping on queried domain names | **No** | DoT/DoH or secure channel, plus privacy policies |
| Spoofing replies between stub and untrusted resolver | Does not automatically protect this whole segment | Trusted resolvers, encrypted channels, or client-side validation |
| Compromised DNS provider or registrar account | **No** | MFA, least privilege, auditing, domain locks, and change control |
| Zone owner signing an incorrect or malicious record | **No** | Change control, asset inventory, record validation |
| Website presenting an invalid TLS certificate | **No** | TLS and server identity verification |
| Volumetric DDoS against authoritative DNS | **No** | Anycast/capacity, DDoS mitigation, monitoring, and redundancy |
| DNS tunneling and data exfiltration over valid DNS | Does not block by itself | DNS monitoring, egress policies, IDS/IPS, and investigation |
| Phishing using a separate registered lookalike domain | Does not prevent by itself | Domain detection, browser/email protections, user awareness |
| Internal domains lacking a suitable trust chain | Does not automatically create trust anchors | Design internal trust anchors and DNSSEC if required |

**A valid DNSSEC signature proves the data came from the signed zone under the trust model; it is not a "safe content" badge.** Never use DNSSEC as an excuse to skip HTTPS checks, API authorization, or DNS monitoring.

## 14. Combining DNSSEC with DoH, DoT, DANE, and Network Defenses

### 14.1. DNSSEC and DNS over HTTPS / DNS over TLS

**DoH** and **DoT** protect queries/responses between client and resolver at the transport layer to curb eavesdropping or tampering on that segment. **DNSSEC** protects signed data from authoritative zones along the chain of trust to the validator. An architecture can deploy **both DNSSEC validation at the resolver and DoH/DoT between clients and the resolver**.

If the resolver does not validate DNSSEC, encrypting the link to the resolver still does not verify that returned records are authentic per the authoritative zone.

### 14.2. DANE and TLSA

**DANE (DNS-based Authentication of Named Entities)** is a family of mechanisms using DNSSEC to authenticate TLS-related bindings, typically via **TLSA** records on supporting services. Some email systems use DANE when properly designed.

DANE **is not another name for DNSSEC**. It depends on valid DNSSEC to trust TLSA data and varies by protocol/application support. Do not assume modern web browsers verify TLS via DANE by default.

### 14.3. Segmentation, Firewalls, and VPNs

Internal DNS resolvers must be explicitly modeled in connectivity matrices:

- Clients should query only policy-approved resolvers rather than allowing arbitrary hosts to talk to arbitrary DNS servers.
- Resolvers need appropriate outbound access to authoritative DNS over UDP/TCP 53 or approved forwarders.
- DNS admin interfaces and DS/DNSKEY update permissions must be isolated from guest networks and restricted to authorized admins.
- When DNS traverses VPNs, define where validation executes and the path to authoritative servers.

**Packet filtering cannot verify DNSSEC signatures**; it controls reachability. A rule permitting UDP 53 does not replace validation.

### 14.4. IDS/IPS and DNS Logging

IDS/IPS can flag anomalous DNS query patterns, out-of-policy traffic, or signs of DNS tunneling in observable traffic. However, **a response carrying a valid DNSSEC signature** does not prove the domain is benign or not being abused. Combine DNS logs, vetted threat intelligence, and application telemetry.

### 14.5. Cloud and Wireless Networks

In the cloud, DNS resolvers or zones may be managed services. Clarify how far the provider supports signing, validation, DS delegation, auditing, and rollovers; never confuse zone-signing support with resolver validation.

On Wi-Fi networks, connected clients may receive resolvers via DHCP or equivalent mechanisms. If a client trusts an unmanaged resolver over an unprotected link, DNSSEC at the authoritative zone alone is insufficient to guarantee trusted delivery to the client. Secure network provisioning, restrict DNS egress, and choose safe resolver channels.

## 15. Deployment and Operations Architecture: Synthetic Example

An enterprise operates web, email, and VPN services. Components:

- Public DNS zone **shop.example** signed with DNSSEC in a lab with matching parent/trust anchor.
- Two authoritative nameservers managed by a DNS provider, keeping RRsets and signatures synchronized.
- Recursive validating resolver serving internal applications.
- Edge firewall permitting only required DNS flows, including both UDP and TCP 53 as designed.
- SOC monitoring validation errors, SERVFAIL, DNSKEY/DS, and availability metrics.

~~~mermaid
flowchart TD
    U["Users / applications"] -->|"DNS via managed channel"| V["Validating resolver"]
    V -->|"DNS UDP/TCP 53"| F{"Network policy"}
    F --> P["Parent DNS: DS"]
    F --> A["Authoritative DNS: DNSKEY, RRSIG, RRset"]
    P -. "Chain of trust" .-> V
    A -. "Signed data" .-> V
    V -->|"Secure data or validation error"| U
    P -. "DS updates" .-> S["Registrar / DNS operations"]
    A -. "Zone signing / rollover" .-> S
    V -. "SERVFAIL, validation, latency" .-> M["SOC / Monitoring"]
    A -. "RRSIG expiry, DNSKEY" .-> M
~~~

### 15.1. Sample Operations/Monitoring Profile

~~~yaml
dnssecOperations:
  zone: shop.example
  environment: synthetic-training
  authoritativeDns:
    managedBy: dns-operations
    signingEnabled: true
    expectedRecords:
      - DNSKEY
      - RRSIG
      - NSEC-or-NSEC3
  delegation:
    parentDsRequiredForPublicChain: true
    registrarOwner: domain-operations
    checkDsDnskeyConsistency: true
  validation:
    resolverOwner: network-platform
    trustAnchor: lab-defined
    verifyPositiveResponses: true
    verifyNegativeResponses: true
  monitoring:
    checkSignatureExpiry: true
    checkParentChildKeyMatch: true
    trackServfailAndValidationErrors: true
    checkUdpAndTcp53: true
    checkAuthoritativeConsistency: true
  changeControl:
    requireApprovedRolloverPlan: true
    trackTtlAndCacheWindow: true
    keepRollbackProcedure: true
    limitDnsAndRegistrarAdminAccess: true
~~~

The YAML above is purely an **operational model**, not configuration for BIND, Unbound, PowerDNS, cloud DNS, or any registrar. For real environments, consult vendor documentation and organizational security standards.

## 16. Incident Scenario: Users Get SERVFAIL After Changing DNS Providers

Suppose an organization used DNSSEC at Provider A and then switched authoritative nameservers to Provider B. Users on validating resolvers report they cannot reach the website, while some non-validating resolvers still return the A record.

### 16.1. Facts to Check

1. **Parent:** Does the current DS still point to Provider A's DNSKEY?
2. **Child:** Which DNSKEYs does Provider B publish? Are valid RRSIGs present for the requested RRsets?
3. **Resolver:** Is the validation outcome bogus, insecure, or a network timeout?
4. **Timing:** Have older parent/child records aged out of caches? Are RRSIGs valid against validator clocks?
5. **Network path:** Are UDP/TCP 53 and reachability to all authoritative nameservers healthy?
6. **Scope:** Does the failure occur across all resolvers or only specific resolvers/caches/paths?

### 16.2. Analysis and Decision

If the parent DS matches Key A while the child publishes only Key B, the trust chain is broken. This is an **operational DNSSEC failure**, not automatic proof of an attack on DNS. Operations must restore a valid DS–DNSKEY–RRSIG chain per plan, potentially coordinating with the registrar and providers.

Never "quick-fix" this by disabling validation for all clients or deleting DS without understanding caches and security trade-offs. Emergency changes require authorized approval, a rollback path, and verification from validating resolvers afterward.

### 16.3. Confirming Recovery

Verify critical A/AAAA/MX records, valid negative proofs for NXDOMAIN/NODATA, secure status on trusted resolvers, and declining SERVFAIL rates. Also verify HTTPS websites, email, or VPN operation, because **valid DNSSEC does not automatically verify that the entire business service has recovered**.

## 17. Exercises and Self-Check Questions

### Question 1

Does DNSSEC protect DNS query confidentiality or DNS data authenticity/integrity? What technology protects the client–resolver transport path?

**Hint:** DNSSEC protects origin authentication and integrity of signed data; use DoT/DoH or another suitable secure channel to protect queries/responses on the client–resolver segment.

### Question 2

Why are signing a zone and seeing DNSKEY/RRSIG insufficient to conclude a zone is protected along the public DNS root chain of trust?

**Hint:** A valid link from the parent via DS and properly configured trust anchors on the validator are also required.

### Question 3

Does DS live in the child zone or the parent zone? What happens if a parent DS still points to a key removed from the child?

**Hint:** DS lives at the parent; a mismatch can cause validating resolvers to mark the zone bogus and return resolution errors.

### Question 4

In a DNSSEC-signed zone, how does a resolver verify an answer stating a name or RRset does not exist?

**Hint:** Using signed proof of non-existence via NSEC/NSEC3, per protocol and zone configuration.

### Question 5

What is the difference between **insecure delegation** and **bogus validation**?

**Hint:** Insecure can mean an expected, validly confirmed absence of DS; bogus means data expected to validate failed verification.

### Question 6

Why does `dig +dnssec` not prove data was verified? What are the limitations of the AD bit?

**Hint:** Requesting the DO bit does not perform validation; AD is a flag set by the resolver and is only as trustworthy as the resolver and response channel.

### Question 7

Why does DNSSEC increase the importance of testing DNS TCP 53 as well as UDP 53?

**Hint:** Signatures and DNSKEYs enlarge responses; fallback to TCP may be required when UDP answers truncate or exceed path limits.

### Question 8

If an administrator publishes an incorrect A record and signs it validly, will it pass validation? What limitation does this illustrate?

**Hint:** It can still validate cleanly under DNSSEC; the protocol does not evaluate whether an address is operationally right or safe.

### Paper Design Exercise

Design a DNSSEC activation plan for a zone you manage (or a simulated lab zone). Your plan must include:

1. Inventory of authoritative DNS, recursive validating resolvers, registrar, and owners.
2. Diagram of **root/parent → DS → child DNSKEY/RRSIG → RRset**.
3. DS publication plan, TTL/cache timeline, and pre/post-change chain verification.
4. Positive and negative test cases covering secure/insecure/bogus states.
5. Logs/counters tracking RRSIG expiry, DS mismatches, SERVFAIL, and UDP/TCP 53.
6. Recovery procedure if keys expire or a provider migration breaks the chain.
7. Required complementary controls beyond DNSSEC: TLS, DoH/DoT, MFA, firewalls, VPN, IDS/IPS, and change management.

A plan is complete when it **preserves the chain of trust while maintaining DNS resolution availability**, with assigned owners and test evidence.

## 18. Key Takeaways

- **DNSSEC authenticates origin and integrity of signed DNS data**, without encrypting queries or proving a website/IP is safe.
- **DNSKEY is the public key, RRSIG is the RRset signature, and DS at the parent establishes the trust link**, while NSEC/NSEC3 prove non-existence of names/types.
- **The chain of trust and a validating resolver are decisive.** A zone publishing DNSKEY/RRSIG is not necessarily validated from the public trust anchor.
- **Secure, insecure, bogus, and indeterminate have distinct meanings**; SERVFAIL can stem from DNSSEC errors or from other DNS failures.
- **DO does not equal validation; AD requires trusting the resolver; CD is for diagnostics.**
- **Key rollovers and DNS provider migrations require coordinating DS, DNSKEY, RRSIG, TTL, and caching** to avoid turning a valid zone bogus.
- **Monitor signature expiration, DS mismatches, system clocks, UDP/TCP responses, and authoritative/resolver availability.**
- **DNSSEC is one layer in defense-in-depth**, working alongside TLS, DoH/DoT, IAM/MFA, firewalls, IDS/IPS, monitoring, and change control.

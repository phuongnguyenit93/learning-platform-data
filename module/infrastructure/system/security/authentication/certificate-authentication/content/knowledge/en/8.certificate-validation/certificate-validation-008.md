# Matching DNS Names, IP Addresses, and Wildcards According to Protocol Rules

When verifying a service certificate, the connecting party must check whether the certificate represents the exact name or address it intends to access. A valid certificate signature and valid trust chain are still insufficient if the certificate was issued for another server. Identity matching must be based on the actual identifier type: DNS name, IP address, or another identifier defined by the protocol.

In an X.509 certificate, Subject Alternative Name (SAN) is where alternative identifiers are expressed. DNS names are represented using `dNSName`; IP addresses are represented using `iPAddress`. These two types have different representations and matching rules. Wildcards may be used in some DNS-IDs under restricted protocol rules, but are not arbitrary wildcards for every identifier type.

This lesson focuses on protocol-level service identity verification principles, independent of programming language and deployment platform.

## 1. Determine the Reference Identity Before Inspecting the Certificate

Before matching, the verifier must determine the **reference identity**: the name or address that the user, application, or connection configuration intends to access. This is the value the certificate must represent.

Examples:

- Accessing `https://api.example.org/v1/status`: the server identity to verify is DNS name `api.example.org`.
- Accessing `https://192.0.2.40/health`: the identity to verify is IP address `192.0.2.40`.
- Accessing a service via `payments.example.org` while DNS returns an address of a server with another internal name: the identity to verify remains `payments.example.org`.

The reference identity must be obtained from the connection target determined by the application or protocol context. Do not replace it with an arbitrary value supplied by the server in the certificate. If the party being authenticated could choose the name the verifier checks, the verification mechanism would lose its meaning.

### 1.1. Separating Hostname from Other URL Components

For standard HTTPS connections, the hostname in the URL is the part used to verify server identity. Scheme such as `https`, port such as `443`, path `/v1/status`, and query are not components of DNS-ID in SAN.

For example, the following URLs share the same hostname and therefore use the same reference identity for DNS matching:

```text
https://api.example.org/
https://api.example.org:8443/v1/status
```

Differences in port may affect the service or connection policy, but do not alter the DNS name verified in the certificate. A specialized protocol may define a different identifier type; in that case, follow the corresponding protocol profile.

### 1.2. Do Not Infer Identity from DNS Resolution

DNS resolution locates the network address of a name, but the resolved address does not automatically replace the reference identity. If a user connects to `api.example.org`, the verifier must check that the certificate represents `api.example.org`, even if that name resolves through a CNAME or returns a shared IP address.

Similarly, reverse IP lookup (PTR) does not prove the name for which the service was issued a certificate. Do not use a PTR name as the reference name in place of the original target name. If a service is accessed via an alias, the certificate must contain that alias in SAN, or the application must have a clearly configured and trusted identification rule.

## 2. SAN and Identifier Types

SAN is an X.509 extension that can hold multiple `GeneralName` values. The verifier must choose the exact SAN type corresponding to the reference identity.

| Reference Identity | SAN Type to Match | Interpretation |
| --- | --- | --- |
| DNS name | `dNSName` | Match DNS name per protocol rules. |
| IPv4 address | `iPAddress` | Match IP address as binary octets. |
| IPv6 address | `iPAddress` | Match IPv6 address as 16 octets. |
| URI or specialized identifier | SAN type and rules defined by the protocol | Do not interpret as DNS-ID if the protocol requires another identifier type. |

A certificate can contain both DNS SANs and IP SANs. Having a value in one type does not substitute for a value in the other. The character string `192.0.2.40` in `dNSName` is not equivalent to an `iPAddress`-type SAN containing that address.

### 2.1. DNS SAN (`dNSName`)

`dNSName` represents a DNS domain name. For a server certificate, SAN can contain one or more names the service is authorized to represent:

```text
Subject Alternative Name:
  DNS:api.example.org
  DNS:payments.example.org
```

If an application connects to `payments.example.org`, that value must match an accepted DNS SAN. The certificate having `api.example.org` does not make it valid for `payments.example.org`, even though both names belong to the same organizational domain.

### 2.2. IP SAN (`iPAddress`)

IP addresses in SAN are encoded in binary form: 4 octets for IPv4 and 16 octets for IPv6. The verifier compares the parsed address value against the `iPAddress` value in the certificate.

Illustrative example:

```text
Subject Alternative Name:
  IP Address: 192.0.2.40
  IP Address: 2001:db8::40
```

When connecting directly by IP address, the certificate must have an IP SAN matching that address per the protocol's standard representation. A `dNSName` containing a string that looks like an IP address does not satisfy this requirement. Wildcards also cannot be used to represent an IP address.

For IPv6, multiple textual notations can represent the same address, such as compressed forms with or without omitted zero groups. Therefore, do not compare two text strings arbitrarily. Parse them into IPv6 addresses and compare binary values per protocol rules.

### 2.3. Subject Common Name Is Not a Default Fallback

In modern TLS deployments, service identity must be expressed in SAN. Placing a hostname solely in Subject Common Name (CN) should not be treated as a substitute for SAN. Modern service verification rules such as RFC 9525 prohibit using CN-ID as a fallback identifier for DNS-ID or IP-ID.

An older certificate may contain a CN resembling a hostname without a matching SAN. The verifier must enforce its profile and policy accurately; do not automatically overlook the missing SAN and accept CN, as doing so creates inconsistent verification behavior and can expand acceptance scope unexpectedly.

## 3. DNS Name Matching Rules

DNS names are case-insensitive. Thus, `API.EXAMPLE.ORG` and `api.example.org` represent the same DNS name under standard comparison rules. However, name normalization must follow DNS and IDNA rules rather than arbitrary text transformations.

Basic principles:

1. Compare the full name along DNS label boundaries, rather than only comparing string suffixes.
2. DNS comparisons are case-insensitive.
3. Process internationalized names according to IDNA and appropriate A-label form before matching.
4. Do not strip, add, or alter labels just to make a name match the certificate.
5. Do not replace the reference name with an IP address or PTR name after DNS resolution.
6. Follow the protocol's wildcard rules if the SAN contains a wildcard.

Examples:

| DNS SAN | Reference Identity | Exact Matching Result |
| --- | --- | --- |
| `api.example.org` | `api.example.org` | Match. |
| `API.EXAMPLE.ORG` | `api.example.org` | Match due to DNS case-insensitivity. |
| `api.example.org` | `admin.example.org` | Mismatch. |
| `api.example.org` | `api.other.example.org` | Mismatch. |
| `example.org` | `api.example.org` | Mismatch; apex domain and subdomain are two distinct identifiers. |

### 3.1. Internationalized Names and IDNA

Domain names may contain Unicode characters in user-facing displays. In DNS and certificates, internationalized names are commonly represented in ASCII-compatible encoding (A-label), such as labels beginning with `xn--` per IDNA.

The verifier must use the same IDNA rules specified by the protocol or application for conversion and comparison. Do not perform custom Unicode normalization, strip diacritics, or substitute visually similar characters. Names with lookalike characters but different code points can be distinct identifiers and pose visual spoofing risks.

If a name is invalid under IDNA rules or cannot be safely normalized, reject verification instead of guessing the name's intent.

## 4. Wildcards in DNS SAN

A wildcard is the `*` character used in some DNS SANs to represent a single DNS label. It allows one certificate to serve multiple subdomains at the same level, but is safe only when bounded by protocol rules and administrative scope.

Under modern wildcard rules for DNS-ID, the wildcard must be the entire leftmost label. A wildcard must not replace multiple labels and must not appear partially within a label.

Example SAN:

```text
DNS:*.example.org
```

This wildcard can match `api.example.org` or `shop.example.org`, but does not match `example.org` and does not match `v2.api.example.org`, because the latter two cases do not have exactly one label in the position represented by the wildcard.

### 4.1. Valid and Invalid Wildcard Examples

| Pattern in SAN | Evaluation | Reason |
| --- | --- | --- |
| `*.example.org` | May be accepted per policy | Wildcard is the entire leftmost label. |
| `api*.example.org` | Invalid under modern wildcard rules | Wildcard is only part of a label. |
| `*api.example.org` | Invalid | Wildcard does not stand alone in the leftmost label. |
| `api.*.example.org` | Invalid | Wildcard is not in the leftmost label. |
| `*.*.example.org` | Invalid | Multiple wildcard labels. |
| `api.example.*` | Invalid | Wildcard is in the rightmost label. |

A string containing `*` does not mean it is a valid wildcard. The verifier must enforce the exact protocol rules, rather than expanding wildcards into general string matching.

### 4.2. A Wildcard Represents Only One Label

With SAN `*.example.org`:

| Reference Identity | Result | Explanation |
| --- | --- | --- |
| `api.example.org` | Match | `api` is the exact single label replaced. |
| `shop.example.org` | Match | `shop` is the exact single label replaced. |
| `example.org` | Mismatch | No subdomain label at the wildcard position. |
| `v2.api.example.org` | Mismatch | Two labels precede `example.org`. |
| `api.internal.example.org` | Mismatch | Wildcards do not span multiple DNS levels. |
| `api.example.net` | Mismatch | Different domain suffix. |

The single-label rule prevents a parent-domain wildcard from accidentally covering deeper services or subdomains with different owners. If multiple levels must be served, design identifiers and certificates explicitly rather than assuming a wildcard can cover the entire DNS tree.

### 4.3. Policy Restrictions on Wildcards

Even syntactically valid wildcards should not always be issued or accepted. For example, `*.example.org` may represent many independent services, each with different sensitivity levels and owners. If all share a single private key, an incident on one service can impact the remaining services.

CAs and organizations must decide:

- Does the subject control the entire name scope covered by the wildcard?
- Do services within that scope share the same owner and trust level?
- Is the private key shared across multiple systems?
- Can individual certificates per name be used to limit blast radius?
- Does the verifier have a policy restricting or banning wildcards on certain domains?

Wildcards do not apply to IP SANs. If a service is accessed by IP address, an exact IP SAN is required.

## 5. DNS Names, CNAME Aliases, and Load Balancing

A DNS name may point via CNAME or resolve to multiple IP addresses due to load balancing, CDNs, or distributed service architectures. Changes at the resolution layer do not automatically alter the identity requested by the user.

Example:

```text
Reference identity: api.example.org
       |
       v
DNS CNAME: edge.provider.example
       |
       v
Network address of a serving node
```

In this case, the certificate must represent `api.example.org` if that is the name clients use to connect. A certificate having only `edge.provider.example` does not automatically match the original name. Providers may issue certificates containing the delegated customer name or use another identification mechanism agreed upon by the protocol and participating parties.

With load balancing, every node capable of serving the same hostname must present a certificate satisfying the same verification rules. If one node is misconfigured, connections to that node must fail; the verifier should not bypass checks simply because other nodes have valid certificates.

## 6. SNI and Identity Verification Are Two Separate Steps

In TLS, Server Name Indication (SNI) allows the client to announce the hostname it intends to access during the handshake, helping the server pick an appropriate certificate when serving multiple hostnames on the same network address.

SNI assists certificate selection, but does not prove the selected certificate is right. After receiving the certificate, the client must still verify the trust chain, validity period, purpose, and reference identity. A server returning the right certificate per SNI whose SAN fails to match the name must still be rejected.

Do not use the SNI value sent by the peer to replace the reference name decided by the application. The verifier must preserve the original connection context and check the certificate against the exact hostname it intended to access.

## 7. Service Identity Verification Sequence

A general workflow can proceed in this order:

1. Determine the connection target and reference identity from application configuration or request.
2. Classify the reference identity as a DNS name or IP address; do not mix the two types.
3. Receive the certificate and build a path to an accepted trust anchor.
4. Verify signatures, validity period, CA constraints, intended usage, revocation status, and relevant policies.
5. Locate a SAN of the exact type `dNSName` or `iPAddress`.
6. Match names per DNS/IDNA rules or compare IP addresses by binary value.
7. If a DNS SAN uses a wildcard, check syntax, position, and the single-label limit per protocol rules.
8. Accept the connection only when both path validation and identity verification succeed.

The final decision can be modeled as:

```text
Certificate accepted
    = Valid trust path
    AND Certificate unexpired and valid purpose
    AND Reference identity matches SAN of exact type
    AND All other verification policies pass
```

A name match must never be treated as sufficient to trust a certificate. A self-signed certificate with a matching hostname SAN is still rejected in a system requiring a trust chain to a configured CA. Conversely, a certificate with a valid trust chain whose SAN has the wrong name must also be rejected.

## 8. Verification Examples by Connection Type

### 8.1. Connecting by DNS Name

A user accesses `https://portal.example.org`. The certificate has SAN `DNS:portal.example.org` and a valid trust chain. The DNS name matches, so the identity check passes, provided remaining checks also succeed.

If the certificate only has `DNS:login.example.org`, sharing `example.org` does not make them match. The verifier must reject.

### 8.2. Connecting by IPv4 Address

An application connects directly to `192.0.2.40`. The certificate needs an `iPAddress`-type SAN containing that exact IPv4 address. A `dNSName`-type SAN with text `192.0.2.40` does not satisfy the IP-ID requirement.

### 8.3. Connecting by IPv6 Address

An application connects to IPv6 address `2001:db8::40`. The verifier parses the address into an IPv6 value and compares against the 16-octet IP SAN. Different textual notations with the same binary value can represent the same address; a different address with a similar-looking character string still does not match.

### 8.4. Connecting via Wildcard

A certificate has SAN `DNS:*.example.org`. A connection to `api.example.org` may match under the single-label wildcard rule. A connection to `v2.api.example.org` does not match. A connection to `example.org` also does not match because a wildcard does not represent the apex domain.

## 9. Common Verification Mistakes

| Mistake | Consequence | Correct Handling |
| --- | --- | --- |
| Matching DNS SAN against IP address | Accepts wrong identifier type. | Use `dNSName` for DNS and `iPAddress` for IP. |
| Checking only CN when SAN is missing | Accepts certificates failing modern service identification rules. | Require matching SAN per verification profile. |
| Matching partial name strings | Can mistake `api.example.org.evil.test` for a valid name. | Compare by DNS labels and domain boundaries. |
| Using wildcard mid-label | Expands matching rules outside standards. | Accept wildcards only in proper position and syntax. |
| Allowing wildcards to match multiple levels | One certificate can represent an overly broad name scope. | Limit wildcards to exactly one label. |
| Using wildcards for IP addresses | Misinterprets SAN type and identifier scope. | Require exact IP SAN. |
| Replacing hostname with CNAME or PTR | Verifies a different identity than the user requested. | Keep initial reference identity per protocol. |
| Assuming SNI authenticated the server | Skips checking the certificate after selection. | Verify SAN and trust chain independently of SNI. |
| Arbitrary IDN normalization | Can conflate distinct names or create spoofing risks. | Use the protocol's IDNA rules and reject invalid names. |
| Accepting matching name while skipping trust chain | Fake or self-signed certificates may be accepted. | Enforce both path validation and identity verification. |

## 10. Checklist for Name Verification

Before accepting a certificate for a service, confirm:

1. Reference identity is taken from the exact target hostname or address of the request.
2. DNS name and IP address are distinguished before selecting the SAN type.
3. DNS names are matched by label, case-insensitively, and following IDNA rules.
4. IP addresses are compared against IP SAN by address value, not strings in DNS SAN.
5. SAN is the service identifier source used under modern profiles; do not fall back to CN automatically.
6. Wildcards, if accepted, form the entire leftmost label and represent only one label.
7. Wildcards are not used to verify IPs or span multiple DNS levels.
8. CNAME, DNS resolution, PTR, and SNI do not alter the original reference identity.
9. Any selected SAN aligns with connection purpose and policy.
10. Trust chain, validity period, intended usage, revocation, and other certificate checks all pass.

Matching DNS names, IP addresses, and wildcards is a mandatory part of service identity authentication. DNS names must be matched against DNS SANs, IP addresses against IP SANs, and wildcards applied only within label boundaries and protocol limits. Only when the verifier preserves the reference identity, selects the right SAN type, and combines name checking with the trust chain does the certificate prove the exact service the connection intends to reach.

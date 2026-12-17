# Matching Expected Identity Against SAN According to Protocol Rules

When verifying a certificate, checking the CA signature and validity period is not sufficient to conclude that the certificate belongs to the exact server, service, or subject the connecting party intends to reach. The verifier must also match the **expected identity** against the identifiers published by the certificate in the Subject Alternative Name (SAN) extension.

SAN can contain multiple types of identifiers, such as DNS names, IP addresses, email addresses, or URIs. Each type has its own representation and matching rules. You cannot simply take a string from SAN and compare it arbitrarily against a machine name, connection address, or a name self-declared by the peer. The rules to apply depend on the protocol and the identifier type that protocol uses.

This lesson explains how to determine the expected identity, how to read and match SAN types, common pitfalls, and how to test verification decisions. The content falls within general security, independent of programming language and deployment platform.

## 1. Two Sides of the Comparison

To verify identity via a certificate, distinguish between:

- **Reference identity:** the identity expected by the verifier based on the predetermined connection target or business context.
- **Presented identity:** one or more identifiers advertised by the certificate, usually located in SAN.

For example, a user accesses a service by the name `portal.example.org`. The reference identity is the service name the user intends to reach. The server certificate may contain a DNS-type SAN with the value `portal.example.org`. The verifier compares the two values according to the protocol's rules.

```text
Target selected prior to verification
       |
       v
Reference identity
       |
       | match per protocol rules
       v
SAN in certificate
       |
       +-- DNS name
       +-- IP address
       +-- URI
       +-- email address
       +-- other identifier types supported by protocol
       |
       v
Valid match? ---- Yes ----> Continue other checks
       |
       No
       v
Reject certificate for this purpose
```

The reference identity must be determined from a trustworthy source, such as the hostname in service configuration, target URI chosen by the application, or an administrator-configured identifier. Never take the SAN sent by the connecting party as the expected value and conclude it matches itself.

This comparison only answers the question: "Does this certificate represent the exact identity the verifier requires?". It does not replace verifying the certificate chain, revocation status, validity period, intended usage, or access permissions.

## 2. What Is SAN and Why Is It Preferred?

Subject Alternative Name is an extension in an X.509 certificate used to carry additional subject identifiers. SAN enables a certificate to represent one or more names or identifiers under well-defined data types.

Common SAN types:

| SAN Type | Identifier Form | Example |
|---|---|---|
| dNSName | DNS name | `api.example.org` |
| iPAddress | IPv4 or IPv6 address | `192.0.2.25`, `2001:db8::25` |
| uniformResourceIdentifier | URI | `spiffe://example.org/workload/payments` |
| rfc822Name | Email address | `operator@example.org` |
| otherName | Identifier in a custom-defined format | An identifier type specified by a profile or protocol |
| directoryName | Distinguished Name | X.500 identity per applicable profile |

SAN is designed to express explicit identifier types instead of relying on a generic name field. For modern TLS server verification, the expected DNS or IP identifier must be matched against the corresponding SAN type. Common Name (CN) in Subject should not be relied upon as a fallback when SAN lacks a matching value. Current TLS service verification guidance, including RFC 9525, no longer recommends using CN-ID to verify server identity.

A certificate can have multiple SANs, but that does not mean every value is accepted in every protocol. The verifier must pick the right identifier type and apply the exact matching rules of the protocol in use.

## 3. Determining the Expected Identity Before Inspecting the Certificate

The critical first step is determining whom the verifier actually intends to connect to. The source of the reference identity depends on the protocol and architecture.

| Context | Commonly Used Reference Identity |
|---|---|
| Accessing HTTPS service by name | Hostname in target URL |
| Accessing service by IP address | IP address chosen by application as target identifier |
| Connecting to service by URI identifier | URI or service identifier per protocol profile |
| Authenticating client or workload | Configured or registered client/workload identifier |
| Verifying email address | Email address to verify per application policy |

For instance, an application is configured to access `https://billing.example.org`. The expected identity for server verification is `billing.example.org`. If DNS resolves this name to address `192.0.2.80`, connecting to that address does not automatically change the expected identity to the IP. DNS only locates a network address; it does not replace the service identity required by the application.

Similarly, if a user accesses directly by IP address, the protocol may require matching that IP against an iPAddress-type SAN. A dNSName SAN containing a hostname may not suffice to verify a connection identified by IP.

### Identifiers Must Not Come from Untrusted Data

Some sources can be altered or controlled by untrusted parties:

- Hostnames sent by the server itself in a response.
- Application headers received after connecting.
- Reverse DNS names inferred from an IP address.
- CN or SAN of the very certificate being verified.
- Unverified display names.

The reference source must be predetermined or protected by appropriate configuration, resolution, and authentication workflows. If an attacker can decide the reference value, the matching step becomes meaningless.

## 4. Matching DNS-Type SAN (`dNSName`)

For protocols verifying servers by hostname, the verifier usually matches the expected hostname against a `dNSName` SAN according to protocol rules.

Examples:

| Expected Hostname | dNSName in SAN | Illustrative Result |
|---|---|---|
| `api.example.org` | `api.example.org` | Match |
| `API.EXAMPLE.ORG` | `api.example.org` | Match per case-insensitive DNS rules |
| `api.example.org` | `web.example.org` | Mismatch |
| `example.org` | `api.example.org` | Mismatch |
| `api.dev.example.org` | `api.example.org` | Mismatch |
| `api.example.org` | `*.example.org` | May match if protocol allows wildcards and wildcard rules are met |

DNS names are case-insensitive. However, hostname normalization must follow protocol rules and handle internationalized domain names (IDNs) consistently. Do not write arbitrary normalization rules and use their output as a basis for verification.

### DNS Wildcards

Wildcards may be permitted in some server verification rules, but their scope must be strictly bounded. Under common current rules, a wildcard may appear only as the entire leftmost label and replaces exactly one DNS label.

Example with SAN `*.example.org`:

| Expected Name | Outcome |
|---|---|
| `api.example.org` | Match |
| `www.example.org` | Match |
| `example.org` | Mismatch |
| `a.b.example.org` | Mismatch because there is more than one label on the left |
| `api.dev.example.org` | Mismatch |
| `api-example.org` | Mismatch |

Partial wildcards such as `api*.example.org` or `*api.example.org` should not be accepted in modern TLS hostname verification. Do not expand wildcards to match multiple labels or arbitrary substrings.

Wildcards broaden the range of names a single key can represent. If the private key is compromised, the impact can affect multiple hostnames. Therefore, issuing wildcards requires a clear purpose, owner, and approval; they should not be used merely to reduce certificate counts.

## 5. Matching IP-Type SAN (`iPAddress`)

An `iPAddress` SAN represents an IP address as a binary value per X.509 structure. When the reference identity is an IP, the verifier must compare the IP address against the corresponding `iPAddress` SAN.

Examples:

| Expected Address | iPAddress in SAN | Outcome |
|---|---|---|
| `192.0.2.25` | `192.0.2.25` | Match |
| `192.0.2.25` | `192.0.2.26` | Mismatch |
| `2001:db8::25` | `2001:0db8:0:0:0:0:0:25` | Match after parsing to the same IPv6 address |
| `192.0.2.25` | dNSName `192.0.2.25` | Cannot substitute for iPAddress |

A string that looks like an IP address but is recorded in a DNS-type SAN remains a DNS name, not an IP-type SAN. Similarly, IPv6 strings should not be compared as plain text because one address can have multiple valid textual representations. Parse them into address values and compare per protocol rules.

If a client connects by hostname and the network resolves the hostname to an IP, the reference identity usually remains the hostname. If the client selects an IP as the target identifier, IP verification rules must be applied. Do not freely convert between the two merely because they are linked by DNS resolution.

## 6. Matching URI-Type SAN and Specialized Identifiers

Some systems use URIs to identify services, workloads, or subjects. A `uniformResourceIdentifier` SAN may contain a URI according to a defined profile or policy.

Example:

```text
spiffe://example.org/workload/invoice-api
```

A URI can consist of scheme, authority, host, port, path, query, or fragment. There is no universal rule that every protocol compares URIs identically. The protocol or profile must specify which components carry identifying significance and how normalization and matching work.

For example, in a workload identity system, the entire URI may be the unique identifier. In another protocol, only a specified part is matched. Do not arbitrarily strip paths, alter schemes, normalize ports, or treat two different URIs as equivalent unless the profile permits it.

Other specialized SAN types also require dedicated rules:

- **rfc822Name:** used when verifying email addresses per relevant policy. Do not apply DNS hostname matching rules to an entire email address.
- **otherName:** must understand the format and matching rules defined by the profile.
- **directoryName:** must compare according to appropriate X.500 name rules, not merely display strings.
- **SRV-ID or other service identifiers:** if supported by the protocol, match the identifier type and specific rules of that protocol.

The verifier must not select an arbitrary SAN just because its value "looks like" the expected identity.

## 7. DNS, CNAME, SNI, and Host Header Do Not Replace SAN Verification

Several concepts during connection establishment are easily confused with the identity needing verification.

### DNS Resolution

DNS resolves names to network addresses. If `api.example.org` points to an IP address or another CNAME, that does not automatically change the service name requested by the client. The verifier must normally check the original reference hostname per protocol rules, rather than switching to the resolved target name unless explicitly specified by protocol or policy.

### SNI

Server Name Indication (SNI) is information sent by the client during TLS setup so the server can select a certificate or configuration matching the service name. SNI assists certificate selection; it is not proof that the selected certificate belongs to that name.

The client must still verify the expected identity against the SAN of the received certificate. The server sending the right certificate per SNI does not eliminate this check.

### HTTP Host or :authority

In HTTP, the Host or `:authority` field participates in application-layer request routing. It does not replace TLS identity verification performed for the connection. If routing values and TLS identities are inconsistent, the application must enforce clear policies and avoid treating client-sent headers as evidence in place of certificate verification.

### Port and Network Address

Port is service routing information, typically absent from `dNSName` SANs. A hostname matching SAN does not prove that services on all ports are the same application or have the same permissions. Application policy may also need to verify endpoints, protocols, and access rights.

## 8. SAN Match Does Not Mean the Entire Certificate Is Valid

Matching SAN is only one condition in the verification workflow. A certificate may contain the right hostname yet still must be rejected for other reasons.

| Condition | Question |
|---|---|
| Trust chain | Can a path be built to an accepted trust anchor? |
| Signature | Is the certificate signature valid under the issuer's key? |
| Validity period | Is the certificate valid at verification time? |
| Revocation | Has the certificate or relevant CA been revoked? |
| Basic Constraints / Key Usage | Are the CA and key permitted to perform the corresponding role? |
| EKU / purpose | Does the certificate match the protocol purpose? |
| Name Constraints | Does the SAN lie within the name scope the CA is permitted to certify? |
| Reference identity | Does the SAN match the expected name or identifier? |
| Application policy | Is the subject allowed to access the service or resource? |

For example, a certificate with SAN `login.example.org` signed by an untrusted CA is not accepted. A certificate with a valid trust path and unexpired validity whose SAN only contains `admin.example.org` is also rejected when the client accesses `login.example.org`.

Name Constraints and SAN are related but serve different roles. SAN describes the certified identities; Name Constraints limits the name types or namespaces a CA is allowed to certify along the path. Both must be checked per policy.

## 9. CN Fallback and Certificates Missing Appropriate SAN

In legacy systems, some software may fall back to Common Name (CN) in Subject when no matching SAN is found. This practice creates inconsistencies across verifiers and can cause applications to accept certificates with the wrong identity.

For modern TLS server identity verification, require a SAN matching the identifier type and do not use CN as a fallback. RFC 9525 updates TLS service verification guidance and specifies not using CN-ID for server verification.

When a certificate lacks the necessary SAN:

- Do not derive SAN from CN.
- Do not use server config hostnames in place of proof.
- Do not ignore matching errors to "let it run temporarily."
- Require reissuing the certificate with an appropriate SAN verified by the CA per policy.
- If legacy systems must be supported, document the exception, scope, expiration, and mitigations; never make exceptions the default.

For non-TLS protocols or other identity profiles, apply the corresponding specification. Do not mechanically apply TLS hostname rules to all certificate types.

## 10. Multiple SANs and Selecting the Right Identifier Type

A certificate may contain multiple SANs of the same or different types. The verifier only needs to find one matching identifier per protocol rules, but must not treat all values in the certificate as interchangeable.

Example:

```text
Subject Alternative Name:
  DNS: api.example.org
  DNS: files.example.org
  DNS: *.internal.example.org
  IP: 192.0.2.25
  URI: spiffe://example.org/workload/api
```

A client accessing `api.example.org` can match the corresponding DNS-ID. A client accessing via IP `192.0.2.25` must check IP-ID. A client verifying a workload via URI must follow the rules of that URI profile.

Do not take a URI SAN to prove a DNS hostname, or an IP address written inside `dNSName` to verify an IP. The SAN type and reference identifier type must be compatible.

Putting multiple SANs into one certificate increases the number of identifiers represented by the same key. Evaluate:

- Do all names share the same owner and purpose?
- Does the subject have authority to use each name?
- Do the names belong to the same trust scope?
- When one name changes ownership, must the certificate be reissued?
- If the key is compromised, how wide is the blast radius across names?

Do not bundle unrelated names merely to reduce certificate counts. Separating certificates by subject, environment, or purpose reduces impact during incidents.

## 11. Identifier Normalization and Edge Case Handling

Before matching, apply the normalization rules prescribed by the protocol. Small textual differences may represent the same identifier in one data type while being significant in another.

### DNS and IDN

DNS names are case-insensitive. Internationalized domain names must be handled per appropriate IDNA rules, usually via A-label form when comparing in DNS contexts. Avoid arbitrary character conversions or comparing Unicode strings while skipping IDN normalization.

A trailing dot represents an absolute DNS name in some contexts. Trailing-dot handling must be consistent with the protocol rules and trusted verification library. Do not strip or add characters if doing so alters the identifier per the specification.

### IPv4 and IPv6

IP addresses must be parsed into address values before comparison. Compressed or full IPv6 notations may represent the same address. Do not match as raw strings and do not convert an IP into `dNSName` to produce a false match.

### URI

URIs must be processed according to the profile in use. Scheme may be case-sensitive or case-insensitive per URI rules; host, port, path, and other components have separate rules. Do not normalize the entire URI with one generic rule if the protocol has not defined it.

### Whitespace and Invalid Characters

Identifiers in SAN must be parsed according to exact ASN.1 types and profile rules. Do not trim whitespace, drop characters, fix typos, or substitute lookalike characters to force a match. If a value is invalid, reject or handle per policy.

## 12. Verification Decision Examples

### Case A: Accessing by Hostname

- Configured target: `payments.example.org`.
- Certificate has SAN dNSName: `payments.example.org`.
- Certificate chain, validity period, purpose, and revocation status are all valid.

Result: DNS identity matches; proceed with remaining verification and authorization checks.

### Case B: Accessing Directly by IP

- Configured target: `192.0.2.45`.
- Certificate only has SAN dNSName: `payments.example.org`.
- No corresponding iPAddress SAN exists.

Result: IP identity does not match. The fact that the DNS name can resolve to that IP does not satisfy IP verification.

### Case C: Multi-Level Wildcard

- Target: `api.dev.example.org`.
- Certificate: `*.example.org`.

Result: mismatch under the single-label wildcard rule. Do not expand the wildcard to cover `dev` and `api`.

### Case D: Correct SNI but Wrong Certificate Name

- Client sends SNI: `portal.example.org`.
- Server returns certificate with SAN dNSName: `gateway.example.org`.

Result: reject because SAN does not match expected identity. SNI only helps the server pick a certificate.

### Case E: Correct CN but Wrong SAN

- Subject CN: `portal.example.org`.
- SAN dNSName: `legacy.example.org`.
- Client accesses `portal.example.org`.

Result: reject under modern server verification. Do not use CN to replace an unmatched SAN.

### Case F: Correct SAN but Untrusted CA

- SAN dNSName matches hostname.
- Path does not terminate at an accepted trust anchor.

Result: reject. Identity matching cannot fix a trust error.

## 13. SAN Matching Test Matrix

Testing must confirm both match and mismatch cases while ensuring SAN types are used properly.

| Test Case | Reference Identity | SAN in Certificate | Expected Outcome |
|---|---|---|---|
| Exact DNS match | `api.example.org` | dNSName `api.example.org` | Pass matching step |
| Different DNS name | `api.example.org` | dNSName `web.example.org` | Reject |
| DNS case difference | `API.EXAMPLE.ORG` | dNSName `api.example.org` | Match per DNS rules |
| Single-label wildcard | `api.example.org` | dNSName `*.example.org` | Match if profile permits |
| Multi-label wildcard | `a.b.example.org` | dNSName `*.example.org` | Reject |
| Partial wildcard | `api.example.org` | dNSName `api*.example.org` | Reject per modern TLS rules |
| Exact IP | `192.0.2.45` | iPAddress `192.0.2.45` | Match |
| IP inside DNS SAN | `192.0.2.45` | dNSName `192.0.2.45` | Reject |
| IPv6 different notation | Same IPv6 address | iPAddress same binary value | Match after address parsing |
| Profile-based URI | Registered workload URI | URI SAN same identifier per profile | Match if profile rules permit |
| URI different path | Workload URI A | URI SAN workload B | Reject if path is an identifying component |
| CN only | Hostname to verify | No matching SAN, CN matches | Reject per modern TLS verification |
| Valid SAN but bad chain | Valid hostname | SAN matches, untrusted CA | Reject entire certificate |
| Valid SAN but expired | Valid hostname | SAN matches, certificate expired | Reject entire certificate |
| Valid SAN but wrong EKU | Valid hostname | SAN matches, unsuitable purpose | Reject for that purpose |
| Multiple SANs | Hostname in one valid SAN | Multiple different DNS SANs | Pass matching step if one identifier matches and policy permits |

Test across different verifier types, because libraries or configurations may handle wildcards, IDNs, IPs, and CN fallback differently. Results should record the reference identity, compared SAN type, applied rules, and reasons for acceptance or rejection.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using server-sent SAN as expected identity | Self-verifying a value controlled by the entity being verified | Determine reference identity from a trustworthy connection target |
| Using CN when SAN does not match | Can accept wrong-name certificates and cause inconsistent behavior | Require appropriate SAN per modern protocol |
| Matching IP against dNSName | Confuses identifier types and accepts wrong type | Match IP against `iPAddress` SAN |
| Multi-label wildcard matching | Expands identity scope excessively | Restrict wildcards per protocol rules |
| Assuming SNI verified the server | Server may return certificate for another name | Always verify SAN on the client side |
| Using DNS result instead of original hostname | May verify a different identity than the service requested | Keep initial reference identity unless profile dictates otherwise |
| Arbitrary URI normalization | Two distinct identifiers may be treated as one | Use the profile's URI rules |
| Checking only SAN and skipping chain | Accepts certificates from untrusted CAs | Perform full path validation and purpose checks |
| Bundling unrelated names in one certificate | One key compromise affects multiple domains | Separate certificates by subject and usage scope |
| Auto-fixing malformed SANs | Masks data errors and distorts verification outcomes | Reject invalid values and require reissuance |

## 15. Identity Verification Design Checklist

Before accepting a certificate for a connection or operation, confirm:

1. Reference identity is determined from a trusted source before inspecting the certificate.
2. Reference identifier type matches the protocol.
3. Exact SAN type is selected, e.g., DNS with dNSName and IP with iPAddress.
4. Matching, wildcard, and normalization rules come from the protocol specification or profile.
5. CN is not used as fallback for modern TLS hostname verification.
6. DNS resolution, SNI, Host header, and network address are not confused with SAN verification proof.
7. If the certificate has multiple SANs, accept only an identifier fitting the context and policy.
8. Name Constraints and Certificate Policies are verified during path validation.
9. Trust chain, signatures, validity period, revocation status, and intended usage are all valid.
10. Matching failures result in safe rejection with reasons sufficient for investigation.
11. Logs record identifier type and result without leaking sensitive data.
12. Tests cover DNS, wildcard, IP, URI, CN-only, multiple SANs, and wrong-purpose certificates.

## Conclusion

SAN matching is the step verifying that a certificate represents the exact identity expected by the verifier. The verifier must determine the reference identity from a trusted connection target, select the right SAN type, and apply protocol rules. DNS, IP, URI, email, and specialized identifiers cannot be matched with a single generic string rule.

A SAN match is only one condition in certificate verification. The system must still check trust anchors, paths, signatures, validity periods, revocation, purpose, and policies. By keeping these steps distinct, organizations avoid accepting wrong-name certificates and maintain consistent trust boundaries across environments.

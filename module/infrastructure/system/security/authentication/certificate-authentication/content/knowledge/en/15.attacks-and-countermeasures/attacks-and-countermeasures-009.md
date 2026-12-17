# Confusing User, Device, and Service Identities During Permission Mapping

Digital certificates verify that a public key is bound to an identity according to the issuing organization's policy. Following cryptographic verification, the system typically translates the certificate identity into an internal principal and uses that principal to determine access permissions. This is a critical security boundary: if mapping goes wrong, a valid certificate can still grant permissions to the wrong user, device, or service.

Identity confusion occurs when a system resolves a certificate to the wrong subject, merges multiple distinct subjects into one, or uses a legitimate identity in the wrong context. Causes include selecting the wrong SAN field, comparing names without namespaces, trusting an overly broad CA, mishandling multiple ambiguous SANs, reusing identifiers, or trusting self-asserted identity metadata from an intermediate component.

This lesson analyzes common forms of identity confusion in certificate authentication and permission mapping. The focus is on distinguishing users, devices, and workloads; preserving the boundary between authentication and authorization; detecting ambiguous mappings; and designing controls so a certificate cannot inadvertently represent a subject or privilege outside its issued scope. The content applies to general security, independent of programming language and platform.

## 1. Correctly Verified Certificates Can Still Grant Wrong Permissions

A certificate authentication workflow typically consists of several steps:

1. Verify the signature and certificate path up to an accepted trust anchor.
2. Check validity period, revocation status, algorithms, and intended purpose.
3. Read the identity from SAN or profile-permitted fields.
4. Map that identity to an internal principal.
5. Apply policy to the principal, action, and resource.

These steps answer different questions. Path verification confirms the certificate was issued through an accepted trust domain. Principal mapping determines which subject in the system the certificate represents. Authorization decides what that subject is permitted to do.

For example, a certificate may be validly signed by an internal CA yet belong to a reporting service. If the system checks only that the certificate was signed by the internal CA and maps all certificates from that CA to an administrative role, the reporting service receives privileges far beyond its mandate.

| Control Layer | Question to Answer | Failure If Skipped |
|---|---|---|
| Trust validation | Does the certificate belong to an accepted trust chain? | Accepts unauthorized issuing sources |
| Certificate purpose | Was the certificate issued for this authentication role? | Uses certificate for wrong purpose |
| Identity mapping | Which principal does the certificate represent? | Confuses users, devices, or services |
| Authorization | What is the principal allowed to do on which resources? | Grants excessive or misassigned permissions |
| Context binding | Is the identity used for the right service, tenant, and session? | Reuses identity in the wrong context |

A "valid certificate" result must never be treated as a complete access-grant decision. Every layer must enforce clear, auditable rules.

## 2. Distinguishing Users, Devices, and Services

Users, devices, and services can all authenticate with certificates, yet they represent distinct subject types and typically require different policies.

| Subject Type | Example Identifier | Verification Question | Typical Permissions Applied |
|---|---|---|---|
| User | Employee ID or account identifier in SAN | Who is using the credential, and is the account still permitted? | Role-, group-, and session-context permissions |
| Device | Device ID or managed hardware identifier | Which device is connecting, and what is its management compliance status? | Permissions by device class, compliance status, and purpose |
| Service/workload | Service identity URI within a namespace | Which workload is calling, and which trust domain does it belong to? | Service-to-service permissions by API, action, and resource |

A device certificate should never automatically be treated as a user certificate. A server certificate should not be used as a client identity unless permitted by profile. A workload running on a managed device is also distinct from the device itself.

### One Host Can Contain Multiple Identities

A single server may run multiple independent workloads. If all workloads share a single host certificate, receiving services cannot distinguish which workload initiated a request. If one workload is compromised, other workloads sharing the identity and key are impacted.

Similarly, one user may use multiple devices. If certificates across all devices map straight to the same principal without tracking device context, the system loses the ability to enforce device compliance policies or revoke a single device independently.

Design must define clearly which subject a certificate represents. To model relationships between users and devices, store those relationships in a controlled registry or policy rather than inferring them from an under-specified name field.

## 3. Selecting the Wrong Identity Field in a Certificate

X.509 contains multiple name fields. Subject, Common Name (CN), Subject Alternative Name (SAN), Issuer, and other extensions are not interchangeable.

Common mistakes:

- Using CN as the primary identifier even when the profile specifies SAN.
- Picking whichever SAN appears first rather than selecting the specific name type.
- Using Issuer DN as the principal, collapsing all certificates from the same CA together.
- Treating Key Usage or EKU as though they were user identities.
- Using Key ID, serial, or certificate fingerprint as a long-term principal.
- Using display names instead of profile-normalized identifiers.

### Rules for Selecting the Identity Source

Authentication profiles should define:

1. Accepted certificate type: user, client, server, device, or workload.
2. Field or SAN type used as the primary identifier.
3. Whether multiple values of the same type are permitted.
4. When multiple values exist, selection rules or rejection conditions.
5. Namespace and trust domain to attach to the identifier.
6. Normalization and comparison rules.
7. Handling for missing, invalid, or unsupported fields.

Never silently fall back to CN when SAN lacks a matching value. Silent fallbacks create two divergent ways of resolving identity, causing the same certificate to be interpreted differently across services.

## 4. Identifier Collisions from Missing Namespaces

A short name can be valid across multiple scopes. For instance, two tenants may both have an `operator` account, two environments may both have a `processor` workload, or two different CAs may issue certificates with the same DN.

If a system uses only the bare name as the principal key, distinct subjects can collide.

~~~text
Tenant A                         Tenant B
  operator                         operator
     |                                |
     v                                v
  Certificate A                   Certificate B
     |                                |
     +---------------+----------------+
                     |
                     v
            Mapping by operator only
                     |
                     v
             Principals mistakenly merged
~~~

Mapping keys should include scope-defining components:

~~~text
Principal Mapping Key
  = Trust Domain
  + Identity Type
  + Namespace / Tenant
  + Canonical Identifier
~~~

Trust domain must be a stable, system-managed reference tied to a verified trust source. Do not rely solely on Issuer DN strings as a trust domain, as different CAs can share similar names or a CA can alter its name representation.

Fingerprints and serials are useful to identify a specific certificate instance. They are generally unsuitable as long-term principals because they change whenever certificates are re-issued.

## 5. Confusing Certificate Types and Intended Purposes

A single CA may issue multiple certificate types for different purposes. Checking only the CA signature without verifying profile, Key Usage, and Extended Key Usage can lead to accepting certificates in the wrong role.

Examples:

- A certificate issued for server authentication used as a client authentication certificate.
- A device certificate mapped to a user identity.
- A document-signing certificate accepted for network session authentication.
- A test environment certificate accepted in production.

Countermeasures:

- Maintain separate issuance profiles for each subject type and purpose.
- Verify Key Usage and EKU according to the role being authenticated.
- Scope trusted CAs by service, tenant, and environment.
- Validate SANs against the exact identifier type specified.
- Never infer permissions simply because a certificate was signed by a generally reputable CA.

A certificate should be accepted only when issuing source, purpose, identity, and context all align.

## 6. Multiple SANs and Ambiguous Mappings

A certificate may contain multiple SANs. This helps when a service serves multiple hostnames, yet can cause confusion if SANs point to multiple distinct principals.

For example, a certificate contains multiple DNS names or URIs. If one component takes the first SAN while another picks the SAN matching the request, two components may assign two different identities to the same certificate.

Safe rules:

- Define a single primary SAN type per profile.
- Distinguish primary identifiers from aliases.
- Permit only registered aliases bound to the same principal.
- Reject certificates if matching values resolve to different principals.
- Never depend on SAN ordering inside the certificate.
- Log the selected value and selection rationale.

When verifying server hostnames, all valid hostnames in a certificate are not necessarily distinct business principals. Serving multiple hostnames does not automatically mean the certificate represents multiple accounts or services.

## 7. Unicode, Lookalike Names, and Inconsistent Normalization

Identifiers can be represented in multiple ways. Internationalized DNS, Unicode, email addresses, and URIs each follow different normalization rules. A system that blindly lowercases entire strings or strips punctuation can inadvertently merge distinct subjects.

Common risks:

- Visually identical Unicode characters with different code points (homoglyphs).
- A name having multiple equivalent Unicode representations.
- One component using IDNA A-labels while another uses Unicode.
- Email domains normalized properly while local-parts are altered erroneously.
- Entire URIs lowercased, altering case-sensitive paths.
- DNs compared as display strings instead of X.500 matching rules.

Countermeasures:

1. Determine identifier type before normalizing.
2. Use a versioned IDNA/Unicode profile consistently across components.
3. Preserve raw values for auditing.
4. Apply comparison rules specific to the name type rather than one generic string transformation.
5. Detect invisible characters and risky homoglyphs.
6. Check for post-normalization collisions before issuing or mapping principals.

Normalization does not eliminate all lookalike impersonation risks. Name registration processes and identifier ownership controls remain essential.

## 8. Identifier Reuse and Account Lifecycle

An identifier may be reused after a user leaves the organization, a device is decommissioned, or a workload shuts down. If systems rely solely on names, a new certificate can mistakenly map to the previous subject's stale privileges.

For example, the `service-operator` account is deleted and the name is later reassigned to another user. If registries retain old bindings or permission caches are not refreshed, the new user can inherit prior privileges.

Required controls:

- Stable internal principal IDs that are never reused.
- Synchronized workflows for account closure, certificate revocation, and permission removal.
- Quarantine periods or approval workflows before reusing names.
- Binding certificates to current account or workload state.
- Reviewing aliases, groups, and roles upon ownership changes.
- Never automatically inheriting permissions simply because text identifiers match.

When re-issuing a certificate for an existing workload, verify its relationship to the existing principal. When issuing for a new subject, create or link a new principal through an approved process.

## 9. Overly Broad CA Trust and Misissued Subjects

A CA is a certificate issuer, yet trusting a CA does not mean every certificate it signs suits every service.

If a single CA can issue certificates for users, servers, devices, and workloads without distinct profiles or namespaces, a provisioning mistake can make certificates acceptable in unintended scopes.

Countermeasures:

- Separate CAs by purpose or trust domain when necessary.
- Restrict certificate issuance permissions by subject group.
- Verify authorization to request SANs and principals before signing.
- Enforce profiles with appropriate Key Usage, EKU, Name Constraints, and policies.
- Restrict accepted trust anchors per service.
- Audit issuance activity and detect out-of-profile certificates.
- Maintain emergency procedures to remove CAs or revoke misissued certificates.

In particular, requesters must never be allowed to pick arbitrary principals without proof of ownership or corresponding approval.

## 10. Identity Confusion Through Proxies, Gateways, and Metadata

In architectures using proxies or gateways, TLS may terminate at an intermediary component. That component verifies the peer certificate and forwards identity to downstream services.

If downstream services trust an identity header or metadata field that any client can supply, clients can self-assert another principal. This is a trust boundary failure: identifying metadata is no longer securely anchored to authentication results.

~~~text
Client
  |
  | mTLS
  v
Gateway / Proxy
  |  verify certificate
  |  map principal
  |
  | Protected internal channel
  | authenticated-origin metadata
  v
Backend Service
  | verify gateway origin
  | validate principal format and context
  v
Authorization Policy
~~~

Required controls:

- Only designated gateways/proxies may supply identity metadata.
- Gateway-to-backend channels must be authenticated and protected.
- Backends must reject identity metadata from untrusted origins.
- Strip or overwrite client-sent headers before generating verified metadata.
- Bind principals to target service, tenant, and connection session.
- Log the verifying component and identity mapping.
- Never treat headers like `X-Client-Identity` as standalone cryptographic proof.

If backends can authenticate end entities directly, consider preserving mTLS to the backend. When gateways terminate TLS, establish an explicit trust contract for identity propagation.

## 11. Confusing Authentication with Authorization

A common design mistake is mapping certificate names or attributes directly into privileges. For instance, if a principal contains the word `admin`, a system might inadvertently grant administrative roles. Identifier strings are data, not approved policy.

An authorization decision requires at least:

- Verified principal.
- Subject type: user, device, or workload.
- Target service or resource.
- Requested action.
- Tenant and environment.
- Account, device, or workload status.
- Additional conditions such as MFA, compliance posture, or approval.

Examples:

| Verified Identity | Request | Decision |
|---|---|---|
| User in operations group | View service status | May be allowed |
| User in operations group | Modify trust anchor | Requires separate admin privilege and approval |
| Managed device | Report compliance status | Allowed within device scope |
| Managed device | Read HR data | Deny |
| Reporting workload | Read report store | Allow |
| Reporting workload | Delete billing data | Deny |

Roles and permissions must come from managed registries or policy engines, never inferred from display names or unspecified extensions.

## 12. Identity Confusion Across Protocols and Services

A public key can be represented in multiple formats or used across multiple systems. However, that does not make identities and purposes across protocols equivalent.

Examples:

- An X.509 certificate meant for TLS misused in a context expecting an SSH certificate.
- A certificate issued for server authentication used in a client authentication role.
- An SSH principal treated as an X.509 SAN without mapping rules.
- An identity verified for service A reused to access service B without checking audience or scope.

Countermeasures:

- Clearly define protocols and authentication roles.
- Scope profiles and keys by purpose where appropriate.
- Check Key Usage, EKU, certificate type, and application policy.
- Bind identities to target services or audiences where supported.
- Never infer cross-protocol authority merely from sharing a public key.
- Manage trust anchors separately per ecosystem and scope.

## 13. Caches, Long Sessions, and Changed Identity State

Identities can change while a connection or authenticated session remains active. Users may be locked out, devices flagged non-compliant, workloads have certificates revoked, or access rights withdrawn.

If a system checks the certificate only at session start and preserves privileges indefinitely, it can continue permitting actions after subject state has changed.

Questions to answer:

- How long may a session persist after authentication?
- Are permissions re-verified for each sensitive request?
- How long are principal and permission caches retained?
- When an account or certificate is revoked, how are existing sessions invalidated?
- Are state-change events delivered to enforcement points?

Countermeasures:

- Bound session lifetimes by risk level.
- Refresh status for sensitive operations.
- Set explicit TTLs on principal and permission caches.
- Implement mechanisms to terminate sessions or invalidate tokens upon identity revocation.
- Never use stale status data indefinitely when verification sources are unreachable.
- Log verification timestamps and applied policy versions.

## 14. Illustrative Scenario: Device Certificate Mapped to User Privileges

An organization issues device certificates so devices can report management status to an internal service. Certificates carry device IDs in SAN. Another service shares the same CA and has a rule mapping CN to user account names.

Without profile distinction, device certificates can be interpreted as user identities. If a device name matches a user account name, the system risks granting user privileges to a device.

Defensive workflow:

1. Separate device certificate profiles from user certificate profiles.
2. Check EKU and identifier types according to exact role.
3. Use distinct namespaces for devices and users.
4. Map device SANs exclusively against the device registry.
5. Never use CN as a fallback for user accounts.
6. Verify principal and subject type before applying policy.
7. Reject certificates containing conflicting identity fields or falling outside accepted profiles.
8. Log subject type, trust source, and mapping decision.

As a result, a device certificate can represent only a registered device and receives only permissions to submit status within authorized bounds.

## 15. Illustrative Scenario: Untrusted Identity Forwarding by Proxy

A backend service accepts connections from a proxy. The proxy verifies client certificates and forwards principals in metadata. If the backend also permits clients to directly send metadata using the same field names, the backend can mistake client-asserted values for proxy verification outcomes.

Controls:

1. Backends accept connections only from authenticated proxies.
2. Proxies strip client-supplied incoming identity fields.
3. Proxies generate fresh metadata from certificate verification results.
4. Proxy–backend channels are protected with dedicated authentication.
5. Backends verify principal, audience, tenant, and subject type.
6. Backends enforce independent policy for requested actions.
7. Logs record principal, verifying proxy, and authorization decision.

If any metadata provenance constraint fails, the backend must reject the request or route it to an approved verification flow.

## 16. Anti-Patterns and Countermeasures

| Anti-Pattern | Consequence | Countermeasure |
|---|---|---|
| Trusting CA without checking profile | Wrong-purpose certificates accepted | Verify EKU, Key Usage, SAN, and profile |
| Silent CN fallback | Same certificate maps under conflicting rules | Use only designated identity sources |
| Mapping by bare name | Users or workloads across tenants collide | Include trust domain and namespace |
| Picking first SAN | Order-dependent and ambiguous results | Specify primary SAN and reject conflicts |
| Using fingerprint as long-term principal | Certificate renewal creates a new identity | Separate stable principals from certificate instances |
| Merging user, device, and workload | One subject type receives another's privileges | Maintain separate identity types and registries |
| Inferring privileges from name strings | Names can be registered or misissued | Use managed policies |
| Trusting client-sent identity headers | Clients self-assert principals | Trust metadata only from authenticated proxies |
| Sharing overly broad CAs | Issuance errors spread across domains | Separate CAs/profiles and restrict trust |
| Ignoring name reuse | New subjects inherit stale privileges | Stable principal IDs and transfer workflows |
| Indefinite permission caching | Revoked privileges remain active | TTLs, refresh, and session invalidation |
| Ignoring device/workload status | Non-compliant subjects retain access | Verify status and context conditions |
| Reusing keys across protocols | Blurs purpose boundaries and complicates revocation | Separate keys/profiles by purpose |
| Not logging mapping provenance | Hard to investigate wrong decisions | Log source, namespace, rule version, and principal |

## 17. Designing a Safe Identity Mapping Pipeline

A mapping pipeline should enforce explicit steps and rejection conditions:

~~~text
Receive certificate
     |
     v
Verify CA, path, validity,
status, and purpose
     |
     v
Determine subject type
     |
     v
Select exact identity field
     |
     v
Normalize per profile
     |
     v
Attach trust domain and namespace
     |
     v
Check uniqueness and collisions
     |
     v
Look up registered principal
     |
     v
Check subject status
     |
     v
Evaluate policy per action
     |
     v
Allow or deny
~~~

Cases requiring rejection or special handling:

- Certificate does not chain to an accepted trust anchor.
- Certificate type or EKU does not match.
- Required profile identifier is missing.
- Multiple primary identifiers or conflicting values exist.
- Normalized identifier collides.
- Registered principal is not found.
- Principal is disabled or belongs to the wrong tenant.
- Certificate is expired or revoked.
- Identity metadata originates from an unauthenticated source.
- Policy does not permit the requested action or resource.

Never automatically pick a "best-guess" match when mapping fails. A clear rejection with reason is far safer than misassigning a principal.

## 18. Logging, Auditing, and Investigating Identity Confusion

When a request is allowed or denied, systems must store enough data to reconstruct the decision without logging secrets.

Recommended fields:

| Field | Purpose |
|---|---|
| Certificate fingerprint, or serial and issuer reference | Identify the specific certificate instance |
| Trust domain and identity type | Identify scope and subject type |
| SAN type and identity source | Record which field was used |
| Canonical identifier or reference ID | Reproduce normalization output |
| Principal ID | Identify mapped internal identity |
| Mapping/policy version | Explain rules active at decision time |
| Verification source | Identify the component directly validating the certificate |
| Action and resource | Record which request was evaluated |
| Decision and reason | Support auditing and investigation |

Restrict log read permissions and retention periods for personal data, emails, or device identifiers. Never log private keys, session secrets, or sensitive tokens. When using reference IDs instead of raw values, ensure authorized lookup workflows exist.

Upon detecting mis-mapping:

1. Pause or restrict affected principals and policies.
2. Identify involved certificates, CAs, namespaces, and mapping components.
3. Audit requests accepted under the wrong mapping.
4. Revoke or re-issue certificates if needed.
5. Fix affected registries, aliases, and policies.
6. Refresh caches and invalidate impacted sessions.
7. Review other subjects sharing the same rules or issuing source.
8. Document root cause and recurrence-prevention measures.

## 19. Checklist to Prevent Identity Confusion During Permission Mapping

- [ ] Clearly distinguish users, devices, and workloads.
- [ ] Verify path, validity, status, and certificate purpose prior to mapping.
- [ ] Define primary SAN type or identity field for every profile.
- [ ] Never use CN or other fields as silent fallbacks.
- [ ] Include trust domain, identity type, tenant, and namespace in mapping keys.
- [ ] Normalize DNS, IP, email, URI, and DN according to dedicated rules.
- [ ] Reject conflicting multiple SANs or non-unique mappings.
- [ ] Never use Key ID, serial, or fingerprint as long-term principals.
- [ ] Establish procedures for reissuance, renaming, identifier reuse, and account closure.
- [ ] Scope CAs and profiles by purpose, service, and environment.
- [ ] Never trust identity metadata from clients or unauthenticated proxies.
- [ ] Bind principals to audience, target service, and tenant where appropriate.
- [ ] Separate authentication from authorization; policies must evaluate actions and resources.
- [ ] Bound caches and provide session invalidation upon status changes.
- [ ] Log identity source, rules, principal, policy, and decision.
- [ ] Establish response procedures when mis-mapping or mis-authorization is detected.

## 20. Key Principles to Remember

Identity confusion can happen even after a certificate signature verifies cleanly. Risks lie in picking the wrong name field, omitting namespaces, mixing users with devices or workloads, trusting overly broad CAs, mishandling ambiguous SANs, or relying on metadata lacking authenticated provenance.

To defend, identify subject type and profile first, select identifiers using unambiguous rules, normalize per name type, bind trust domains and namespaces, check collisions, and then look up principals. Next, enforce authorization by action, resource, and current status. Whenever any step lacks sufficient certainty, reject or route to controlled handling rather than guessing an approximate identity.

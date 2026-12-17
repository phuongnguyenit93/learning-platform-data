# Service Mesh, Workload Identity, and the Limits of Infrastructure-Layer Authentication

A service mesh is an infrastructure model that enables services to communicate through intermediary components capable of enforcing connection policies, authentication, encryption, observability, and traffic control. In many architectures, each workload holds a distinct cryptographic identity. Mesh networking components use certificates and mTLS to verify peers, establish protected channels, and enforce inter-service policies.

This approach reduces reliance on an implicitly trusted internal network. However, a successful mTLS connection only proves that the peer at the other end of the session holds a cryptographic identity accepted by policy. It does not by itself prove who the end user is, whether the business request is valid, whether the workload is securely configured, or whether that principal is authorized to access every resource.

This lesson belongs to the SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION module, chapter Applications and Deployment Architectures. The content covers service mesh, workload identity, and the limits of infrastructure-layer authentication at a general security level, independent of programming languages and deployment platforms.

After this lesson, learners can:

- Explain the role of service meshes and workload identities in service communication.
- Distinguish workload identity from network addresses, host identities, and user identities.
- Describe how certificates and mTLS authenticate two workloads.
- Explain trust domains, identity issuance sources, certificate provisioning, and rotation.
- Design inter-service authentication and authorization policies following least privilege.
- Recognize the limits of infrastructure-layer authentication and risks when a workload is compromised.
- Coordinate mTLS with user authentication, application authorization, and data controls.
- Build tests for wrong identities, disallowed trust domains, out-of-scope permissions, and revocation failures.

## 1. What Problem Does a Service Mesh Solve?

In a distributed system, an application typically comprises many independent services. Services communicate over networks and may be deployed across multiple hosts, zones, or clusters. Each service must verify partner services, protect data in transit, and control permitted calls.

If every service implements authentication, encryption, retries, timeouts, telemetry, and traffic policies in its own way, configurations easily diverge. Some connections may use TLS while others do not; one service may thoroughly validate certificates while another skips hostnames or trust chains. Managing identities and certificate lifecycles also becomes fragmented.

A service mesh moves part of service communication functionality into a shared infrastructure layer. Depending on architecture, a mesh may include:

- Components processing traffic near workloads, commonly called the data plane.
- Components managing configurations, policies, and identity issuance, commonly called the control plane.
- Mechanisms verifying workloads or deployment environments before issuing identities.
- Systems issuing, distributing, rotating, and revoking certificates.
- Mechanisms enforcing mTLS and communication policies between workloads.
- Observability tools recording connections, authentication errors, and policy decisions.

A service mesh can help apply consistent policies across services without requiring every development team to build the entire secure-communication stack from scratch. However, the mesh also becomes a critical part of the trust domain. If the control plane, identity issuance system, or traffic-processing components are compromised, the blast radius can be wide.

## 2. What Is a Workload Identity?

A workload is a processing unit performing work in a system—for example, a service, background process, automated job, data processor, or application instance. A workload identity is the identifier assigned to that unit so other components can authenticate it and apply policies.

Workload identity differs from IP addresses or hostnames:

- An IP address describes a routing point at a point in time; it can change or be reused.
- A machine name describes an infrastructure resource, not necessarily the application running on it.
- A workload identity describes a service subject under a governed trust domain and issuance rules.
- A user identity describes an individual or account executing an action; it is not automatically identical to the identity of the workload sending the request.

For example, a workload may carry a logical identity such as:

~~~text
trust-domain: corp.example
namespace: finance
service: invoice-reader
environment: production
workload-id: invoice-reader-v3
~~~

This is an illustrative model. Real systems must define exact syntax and issuance sources. What matters is that the identifier is unique within its defined scope, has an owner, has a lifecycle, and cannot be arbitrarily chosen by any workload to gain higher privileges.

### Identity Should Be Stable by Role, Independent of Ephemeral Location

A workload may move between hosts or be recreated during autoscaling. If identity is tied solely to an IP address or physical machine, migration can alter identity or lead to misassigned permissions when addresses are reused.

Workload identity should reflect the workload's role and administrative domain, while the identity issuer verifies the workload is genuinely deployed within that scope. Stability does not mean sharing one identity indefinitely across many independent workloads. When tracing and blast-radius containment are needed, issue separate identities per workload or instance group per policy.

## 3. Trust Domains and Identity Scope

A trust domain is the domain within which identifiers and authentication evidence are interpreted under a common trust system. Two workloads may use the same certificate format yet belong to different trust domains; that does not make them automatically trust one another.

Trust domains help distinguish:

- Which organization or administrative unit issues identities.
- Which namespaces and workload types are permitted.
- Which CA or certificate issuance system is used.
- Authentication and authorization policies.
- The scope within which an identity holds meaning.

For example, test and production environments may use different trust domains. A test workload must not be accepted in production merely because the service name matches. Similarly, a partner may be trusted for one specific API without being admitted into the shared trust domain of the entire system.

A policy must state clearly:

1. Which trust domains are accepted for each service.
2. Which workload identities are permitted to call the target service.
3. Which CAs or issuers are authorized to mint those identities.
4. Which namespaces and subject types are permitted.
5. Whether cross-trust-domain communication is permitted.
6. If so, how identity mapping and privilege scoping are constrained.

Do not accept every certificate capable of building a path to a broadly trusted CA. Workload authentication must restrict issuers and namespaces to the exact connection purpose.

## 4. Issuing Identities and Verifying Workloads

Before issuing a certificate to a workload, the identity system must verify the workload qualifies for the requested identity. This process is often called attestation or workload provenance verification.

Evidence sources may include:

- Identity of the runtime environment or host.
- Deployed workload metadata from the orchestration system.
- Namespace, service account, or deployment unit.
- Attributes of approved images or artifacts.
- Environment, cluster, or resource metadata.
- Evidence from a security platform or hardware mechanism, if used by the architecture.

Evidence sources and assurance levels vary by environment. Running on a managed host does not automatically prove the workload's image or configuration is secure. Attestation must verify the actual attributes required by policy rather than relying on a workload-declared label or name.

### General Identity Issuance Flow

~~~text
Workload initiates identity request
                |
                v
Identity issuer verifies environment
and workload attributes
                |
                v
Match trust domain, namespace,
service identity, and policy
                |
          +-----+-----+
          |           |
        Pass        Fail
          |           |
          v           v
Generate/issue      Deny identity
cert & private key  issuance
          |
          v
Securely distribute to workload
          |
          v
Workload uses identity in mTLS
~~~

Private keys should be generated and kept within an appropriate protected boundary. When architecture permits, prefer generating keys on the workload or protective device to avoid transmitting private keys across multiple components. If keys are generated or distributed remotely, apply proper protection, access control, and auditing.

### Do Not Let Workloads Choose Arbitrary Identities

Identity issuance requests must be bound to workload evidence and issuance policy. If a workload can self-request the identifier of an admin service or payment workload without verification, certificate issuance becomes a privilege-escalation vector.

Verify eligibility to claim the identity, namespace, service identity, environment, and workload-to-owner relationship. These attributes must originate from authoritative sources, not solely from data inside the issuance request.

## 5. Workload Certificates and mTLS

A workload certificate typically carries a public key and a verified identifier in Subject or SAN per profile. The certificate is signed by an issuer belonging to an accepted trust domain. The workload holds the private key and uses it to prove key control during TLS sessions.

Mutual TLS (mTLS) is TLS in which both sides authenticate each other using certificates or corresponding client-authentication mechanisms. In service communication:

- Workload A verifies Workload B's server certificate.
- Workload B verifies Workload A's client certificate.
- Both sides verify trust chain, identity, purpose, and certificate status per policy.
- After the handshake succeeds, both sides have an encrypted, peer-authenticated channel.

~~~text
Workload A                                      Workload B
    |                                                |
    |------------- TLS ClientHello ----------------->|
    |<------------ ServerHello ----------------------|
    |<------------ Certificate (B) ------------------|
    |<------------ CertificateVerify ----------------|
    |<------------ Certificate request (if needed) --|
    |------------- Certificate (A) ----------------->|
    |------------- CertificateVerify -------------->|
    |<------------ Finished ------------------------>|
    |                                                |
    |      Both sides verify identity and policy     |
    |                                                |
    |========== Protected Data Channel ==============|
~~~

The diagram illustrates only the mutual authentication flow; specific messages and ordering depend on the TLS version and handshake mode. What matters is that each side verifies the peer's certificate against its configured trust domain and purpose.

mTLS helps reduce the risk of an unauthorized workload impersonating another service merely by knowing network addresses. However, it does not decide which APIs the peer may call or which data it may read. After authentication, systems still require authorization.

## 6. Verifying Workload Certificates

A workload certificate must be checked like any PKI certificate while also enforcing workload-specific profiles and namespaces.

Core checks:

- Certificate path terminates at an accepted trust anchor for the current trust domain.
- Issuer is authorized to mint that workload identity type.
- SAN or workload identifier matches the expected principal.
- Certificate is valid at verification time.
- Key Usage and EKU fit client or server roles.
- Algorithms, key sizes, and parameters meet policy.
- Critical extensions are processed properly.
- Revocation status is evaluated per policy.
- Identity does not belong to a prohibited namespace or environment.
- Certificate has not been superseded or removed from allowlists.

When a certificate carries a workload identity URI, verifiers must match the exact URI or profile-defined identifier form. Avoid substring matching or ignoring the trust domain. For instance, a test-environment identity must never be treated as equivalent to a production identity simply because the service name segment matches.

### Peer Authentication Is Not a Workload Health Check

A valid certificate proves a workload can use the private key matching its issued identity. It does not prove the workload is running the latest version, is free of vulnerabilities, has not been compromised, or sends accurate data.

When policy requires workload security posture, use separate verification sources such as deployment status, attestation, configuration checks, or security signals. Those signals must have clear provenance and freshness bounds.

## 7. Inter-Workload Communication Policies

Once mTLS authenticates the peer, the system must decide which workload pairs are allowed to communicate. Policies can be expressed by source, target, action, and context.

Example matrix:

| Source Workload | Target Workload | Permitted Action | Scope |
|---|---|---|---|
| invoice-api | customer-profile | Read minimal customer profile | Customer associated with request |
| invoice-api | payment-service | Create payment request | Transactions belonging to allowed tenant |
| reporting-worker | analytics-store | Read aggregated data | Assigned datasets |
| monitoring-agent | metrics-endpoint | Read metrics | Registered monitoring endpoints |
| test-runner | production-payment | Not allowed | No cross-environment communication |

A communication policy should define:

- Source workload identity.
- Target workload identity.
- Accepted trust domains and issuers.
- Protocol or action types.
- Resource scope.
- Context conditions.
- Behavior when attributes cannot be verified.
- How decisions are recorded and audited.

Avoid rules such as "every workload in the same namespace may call every service". A namespace can host workloads with varying privilege levels and data sensitivities. Restrict by specific service identity or principal when risk demands.

### Default Deny

A secure model typically denies connections not explicitly permitted. Open only required communication flows. When a new service is deployed, permissions to call other services must be granted through governance workflows rather than automatically inheriting all namespace privileges.

## 8. Infrastructure Authentication and Application Authorization

This is the most critical boundary when using a service mesh. mTLS authenticates workloads at the transport connection layer. Application authorization decides what a workload or user is permitted to do.

For example, Service A connects to Service B via mTLS. Service B validates the certificate and identifies the peer as Workload A. That does not mean A is authorized to perform every operation in B.

B may enforce rules such as:

- A may call lookup endpoints.
- A may read data only for assigned tenants.
- A may not call admin endpoints.
- A may not create or delete transactions.
- A may call only under specific business conditions.

Infrastructure-layer authentication can supply the principal to the application layer, yet the application layer must still verify permissions per resource and action. Relying on mTLS as a catch-all authorization mechanism leaves any workload granted connection access with excessive privileges.

### Separating Workload Identity from End-User Identity

A request may originate from a user, pass through a gateway, and traverse multiple workloads. mTLS between workloads authenticates each service along the chain, not the original end user.

Example:

1. User logs into an access gateway.
2. Gateway authenticates the user and mints a token or assertion.
3. Gateway connects to Service A via mTLS.
4. Service A connects to Service B via mTLS.
5. Service B verifies Workload A while simultaneously validating the user token or assertion if business logic requires.

Service B must distinguish:
- The connecting peer workload is Service A.
- The authenticated original user is a separate principal.
- The requested action must be authorized under both contexts when policy requires.

Never forward self-declared user identity headers from clients. The gateway must strip or overwrite untrusted fields and mint signed assertions or equivalent protected constructs. Receiving services must verify issuer, audience, expiration, scope, and integrity.

## 9. RBAC and ABAC in a Service Mesh

RBAC can assign permissions by workload role, while ABAC constrains access by attributes, resources, or context.

### RBAC

Examples:
- Workloads in role `invoice-reader` may read invoices.
- Workloads in role `payment-writer` may create payment requests.
- Workloads in role `metrics-reader` may read only metrics endpoints.

Roles must be governed in an authoritative source. Never extract a self-declared group name from metadata and treat it as a privileged role.

### ABAC

ABAC policies can evaluate:

- Subject: workload identity, trust domain, group, or role.
- Resource: tenant, data type, owner, or classification.
- Action: read, write, approve, delete, or execute.
- Environment: production/test environment, deployment status, timestamp, or risk level.

Logic example:

~~~text
ALLOW invoice.read
WHEN
  source.workload == "invoice-api"
  AND source.environment == "production"
  AND resource.tenant == request.tenant
  AND resource.classification <= "internal"
  AND request.user_assertion_is_valid == true
~~~

This is a conceptual representation, not platform-specific syntax. Systems must identify attribute origins and verify freshness. Never rely on workload-supplied values lacking authentication.

RBAC and ABAC complement each other: roles establish functional capabilities, while attributes bound scope and conditions. Both require least privilege and default-deny enforcement.

## 10. Workload Identity Lifecycle

Workload identities must be managed from creation, active operation, modification, and rotation through termination.

### Provisioning

When a workload is deployed, the system verifies provenance and required attributes, then issues an identity in the right trust domain and namespace. Never issue privileged identities based solely on workload name or self-declared data.

### Distribution and Usage

Private keys and certificates must be delivered to the right workload, protected in the execution environment, and access-restricted. Do not share one private key across multiple independent workloads when tracing and blast-radius limits are required.

### Renewal and Rotation

Workload certificates typically have relatively short lifetimes in automated systems. Renew ahead of expiration, generate or rotate keys per policy, verify the new certificate, and retire the old certificate after an approved transition window.

### Revocation

When a workload is compromised, terminated, moved across environments, or no longer authorized to operate, its identity must be revoked or removed from acceptance policies. Revocation updates must propagate to enforcement points and caches within defined time bounds.

### Termination

When a workload is deleted, remove permissions, revoke active certificates if needed, invalidate related tokens and sessions, and retain audit records. Never leave orphaned principals accepted indefinitely.

Lifecycle table:

| Event | Security Action |
|---|---|
| New workload | Verify provenance, issue least-privilege identity |
| Scale out instances | Issue identities per instance or service policy |
| Namespace change | Re-verify authorization and trust domain |
| Move from test to production | Issue production identity via separate workflow |
| Key nearing expiration | Renew or rotate ahead of expiration |
| Suspected key compromise | Stop usage, revoke, issue new key, and investigate |
| Workload deleted | Revoke identity, permissions, tokens, and sessions |
| Trust anchor change | Update trust bundles under control and test compatibility |

## 11. Limits of Infrastructure-Layer Authentication

Service meshes and mTLS solve an important slice of service authentication, yet do not cover every risk.

### Does Not Authenticate End Users

A workload certificate proves the identity of the connecting service. It does not prove which human or user account initiated the action. If business logic requires user identity, authenticate the user and pass secure assertions.

### Does Not Grant Business Authorization

mTLS does not specify which data a workload may read, modify, delete, or approve. Authorization must be enforced per principal, action, resource, and context.

### Does Not Prove a Workload Is Uncompromised

A workload holding a valid certificate can still be exploited after startup. An attacker may hijack the process or invoke keys via permissions granted to that workload. Runtime protection, vulnerability management, configuration auditing, and behavioral monitoring remain essential.

### Does Not Guarantee Valid Application Data

TLS protects data in transit between peers, yet does not ensure submitted payloads are accurate, legitimate, or safe. Services must still validate inputs, enforce business rules, and protect application-layer data integrity.

### Does Not Prevent Abuse of Overly Broad Privileges

If a workload is granted excessive privileges, mTLS lets it connect authentically without stopping it from exercising privileges beyond necessity. Enforce privilege scoping, quotas, separation of duties, and monitoring.

### Does Not Automatically Protect the Control Plane

A service mesh depends on its control plane, identity issuance system, trust bundles, and policy distribution. If those components are compromised, attackers can mint fake identities, alter policies, or widen trust domains. Administrative components require dedicated strong authentication, authorization, and auditing.

### Does Not Protect Data After TLS Termination

When sidecars, proxies, or gateways terminate TLS, data may appear in plaintext within processing memory. Protect memory, logs, traces, caches, dumps, and observability channels.

### Does Not Automatically Resolve Cross-Trust-Domain Risks

A workload trusted in Domain A is not implicitly trusted in Domain B. Cross-domain communication requires trust federation workflows, identity mapping, issuer constraints, and separate authorization.

## 12. Risks of Sidecars or Intermediary Proxies

Many mesh architectures place proxies alongside workloads to handle inbound and outbound traffic. Others use shared proxies or alternative processing mechanisms. Regardless of implementation, understand that proxies can access data and participate in policy enforcement.

Risks include:

- Compromised proxies can observe or alter decrypted traffic.
- Socket access or proxy admin channels can be abused.
- Misconfigurations may bypass mTLS or enforce inconsistent policies.
- Certificates and keys may be shared more broadly than intended.
- Proxies may write sensitive contents into logs or traces.
- A control plane failure can impact many workloads.
- Workloads may reach network paths outside the mesh to bypass policies if networking is unconstrained.

Protections:

1. Constrain proxy and workload privileges; separate admin channels from application traffic.
2. Protect the control plane and verify all policy changes.
3. Disallow unapproved bypass paths.
4. Monitor proxy versions, configurations, and certificate status.
5. Minimize payload logging and protect telemetry data.
6. Separate identities and permissions per workload.
7. Enforce policies at both network and application layers where needed.
8. Rehearse identity revocation and incident recovery.

## 13. Observability and Auditing

A mesh must provide enough visibility to investigate connections and policy decisions without leaking secrets.

Useful events:

- Source and destination workloads using normalized identifiers.
- Verified trust domains and issuers.
- Certificate validation outcomes and revocation status.
- Applied policy versions.
- Allow or deny decisions and reason codes.
- Timestamps, request IDs, and required connection details.
- Identity issuance, renewal, rotation, and revocation events.
- Trust bundle or control plane configuration changes.

Never log private keys, session secrets, raw tokens, or sensitive payloads. When referencing certificates, use fingerprints or normalized identifiers with appropriate access controls and retention limits.

Telemetry itself is sensitive data. Workload names, communication graphs, and call frequencies reveal system topology. Control who may view, export, or share observability data.

## 14. Practical Scenarios

### Scenario A: Workload Holds Valid Certificate Yet Calls Out-of-Scope API

Service A holds a valid workload identity and completes mTLS to Service B. A calls an admin endpoint its role is not permitted to use.

Outcome: peer authentication succeeds, yet authorization denies the action. Never expand privileges merely because mTLS succeeded.

### Scenario B: Test Workload Presents Certificate to Production

A test workload holds a certificate issued by a test CA and attempts to connect to a production service. The service name may match a production workload name.

Outcome: rejected because the trust domain or namespace is disallowed. Never treat matching names as the same identity.

### Scenario C: Workload Compromised While Certificate Remains Valid

A process is exploited and an attacker uses the workload's key or signing permissions. The certificate remains valid and mTLS still succeeds.

Outcome: infrastructure-layer authentication does not fully detect workload compromise. Isolate the workload, revoke its identity, terminate associated sessions and tokens, investigate, and issue a new identity post-remediation.

### Scenario D: Control Plane Issues Wrong Identity

An authorization flaw lets a workload in a regular namespace request the identity of the payment service. If the identity issuer trusts only the name sent in the request, the workload receives an over-privileged certificate.

Outcome: attestation and issuance policies must verify namespace, owner, workload type, and request authority. Revoke the misissued certificate and investigate all connections that used it.

### Scenario E: Service Mesh Bypassed

A workload opens a direct connection to a backend over a network path bypassing proxies or policy enforcement points.

Outcome: mesh policies may not apply. Control network paths, restrict egress/ingress, and ensure backends accept only policy-authenticated peers.

### Scenario F: Valid Workload Identity Yet Unauthorized User

A logged-in user is not permitted to read data belonging to another tenant. A gateway calls a backend using a valid workload identity and forwards a user token.

Outcome: the backend must verify both the workload identity and the user assertion, then enforce tenant permissions. Gateway mTLS does not replace user authorization.

## 15. Implementation Design Workflow

A general workflow:

1. **Identify workloads.** Inventory services, jobs, environments, and owners needing identities.
2. **Design trust domains.** Define trust domains, namespaces, and permitted CAs.
3. **Select attestation sources.** Specify how environments and workload attributes are verified prior to certificate issuance.
4. **Define profiles.** Specify SAN, EKU, Key Usage, algorithms, lifetimes, and purpose.
5. **Protect keys.** Define where private keys are generated, stored, used, rotated, and destroyed.
6. **Enable scoped mTLS.** Start with priority flows and enforce mutual peer authentication where policy requires.
7. **Establish authorization.** Define which workloads may call which services, actions, and resources.
8. **Integrate user identity.** When business logic requires, pass assertions with clear origin and scope.
9. **Control bypass paths.** Ensure no unprotected network paths bypass policies.
10. **Monitor and audit.** Track issuance, authentication, denials, policy changes, and revocations.
11. **Rehearse incidents.** Test workload revocation, key compromise, control plane outages, and trust bundle updates.
12. **Review periodically.** Remove obsolete principals, permissions, and trust anchors.

Phased rollouts by service group uncover compatibility issues and verify identities before strict global enforcement. However, observation or permissive transition modes must be time-bound; never leave unauthenticated flows open indefinitely.

## 16. Testing Service Mesh and Workload Identity

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Valid workload | Certificate has right trust domain, namespace, and purpose | mTLS authenticates successfully |
| Wrong issuer | Certificate from unaccepted CA | Peer rejected |
| Wrong trust domain | Workload in unfederated domain | Rejected |
| Wrong namespace | Identifier in disallowed namespace | Rejected |
| Spoofed identity | Workload requests privileged service ID without attestation | Certificate not issued |
| Expired certificate | Peer certificate past expiration | Handshake fails |
| Revoked certificate | Certificate status is revoked | Rejected per policy |
| Wrong EKU | Certificate does not fit client/server role | Rejected |
| Key mismatch | Peer fails to prove key possession | Handshake fails |
| Authenticated peer lacking permission | Valid mTLS, yet action outside policy | Authorization deny |
| Test calling production | Test workload accesses production service | Rejected |
| Quarantined workload | Principal marked disallowed | New connections rejected and old sessions handled |
| Control plane outage | Unable to issue or renew identities | Fallback policy applied; no arbitrary identity issuance |
| Certificate rotation | New cert issued and old cert expires | Transitions within controlled window |
| Compromised key | Certificate revoked and workload isolated | Old identity ceases to be accepted |
| Mesh bypass | Workload attempts direct connection bypassing enforcement point | Blocked or still authenticated at backend per policy |
| Fake user header | Client sends self-declared user identity header | Header ignored; only valid assertion accepted |
| Assertion wrong audience | User token intended for another service | Backend rejects |
| Cross-tenant access | Workload has role yet requests another tenant's resource | Authorization deny |
| Secrets in logs | Request contains tokens or sensitive data | Secrets omitted from logs |

Beyond functional testing, verify policy consistency across instances and enforcement points. A workload must not be accepted on one node and rejected on another due to trust bundle or policy version drift outside defined bounds.

## 17. Operational Checklist

Before running a service mesh in production, answer:

1. From what source are workload identities created and who is authorized to issue them?
2. Which attributes does attestation verify before issuing certificates?
3. Are trust domains and namespaces separated by environment and organization?
4. Does each workload have its own identity rather than sharing keys unnecessarily?
5. Do certificates carry appropriate SAN, EKU, Key Usage, validity, and algorithms?
6. Does mTLS mutually authenticate peers on required flows?
7. Do trust stores constrain issuers and namespaces per service?
8. Are communication policies default-deny and bounded by action/resource?
9. Does application authorization separate workloads from end users?
10. Do tokens or assertions have appropriate issuer, audience, lifetime, and scope?
11. Are there any mesh bypass paths or unapproved plaintext paths?
12. How are keys and certificates rotated, revoked, and destroyed?
13. Within what timeframe are stale caches, sessions, and tokens invalidated?
14. Are the control plane and identity issuance system protected, authorized, and audited?
15. Do logs and telemetry avoid storing secrets or sensitive data?
16. Have compromised workloads, wrong CAs, wrong trust domains, and out-of-scope permissions been tested?
17. Are control plane outages and trust bundle changes rehearsed?

## Conclusion

A service mesh can move workload authentication, mTLS, and communication policies into a shared infrastructure layer. Workload identities must be issued from authoritative sources after verifying environment, namespace, and role. Certificates bind identities to public keys; mTLS enables two workloads to verify peers and protect data in transit.

However, infrastructure-layer authentication proves only the cryptographic identity of the session peer. It does not by itself authenticate end users, grant business permissions, prove a workload is uncompromised, or guarantee valid application data. Systems must pair mTLS with authorization by principal, action, resource, and context; protect the control plane, keys, logs, and network paths; and manage identity lifecycles and revocation consistently. Least privilege and default deny limit damage even if an authenticated workload is abused.

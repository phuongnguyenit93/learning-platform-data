# Service authentication audit

**Service authentication audit** is the recording, protection, and analysis of evidence showing how a service, workload, or machine identity proves its identity when communicating with another service. Audits must answer: which service initiated the connection, which credential or mechanism it used, which issuer/authority was trusted, which resource the request targeted, what the authentication decision was, and under which policy version the event occurred.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. For service authentication, the subject may be a containerized workload, backend API, batch job, agent, or device—not necessarily a human. Therefore, audits must accurately capture machine identities, credential issuance sources, trust boundaries, and client-to-resource-server relationships.

Core principle: **authentication audits must prove the decision and identity source accepted by the system, without storing the actual secret used to authenticate**. Logs containing client secrets, private keys, bearer tokens, session cookies, or HMAC keys turn the audit system into a high-value takeover target. Store credential references, key IDs, certificate fingerprints, and required reason codes, then protect them with access controls, integrity protections, and proper retention.

## 1. What is service authentication audit?

Service authentication is the process where a machine identity proves its identity to a service or resource server. Service authentication auditing records events throughout that process—from issuing or rotating credentials to verifying requests and revoking permissions.

Examples:
- A Kubernetes workload uses an X.509 SVID or client certificate to connect to an internal service over mTLS.
- A backend uses OAuth 2.0 Client Credentials to obtain an access token from an authorization server and call an API.
- A service uses a private key to sign a client assertion when authenticating at a token endpoint.
- An integration uses an HMAC request signature to prove the request originated from a party holding the shared secret.
- A workload uses identity federation to exchange a cloud-environment token for a narrowly scoped credential.

Audits must capture the verified identity and decision, not merely "HTTP 200" or "login success."

### 1.1. Goals of auditing

A sound audit system supports:

1. **Accountability:** identifying which workload/client performed an operation.
2. **Incident response:** tracing leaked credentials, token replays, impersonated clients, or unexpected access.
3. **Policy verification:** proving authentication decisions comply with issuer, audience, scope, and trust policies.
4. **Lifecycle management:** tracking issuance, renewal, rotation, expiry, and revocation.
5. **Compliance evidence:** providing tamper-evident audit records with clear provenance and timestamps.
6. **Operational reliability:** spotting expiring certificates, federation errors, clock drift, and token issuance issues.
7. **Least privilege:** surfacing services holding broader scopes, audiences, or credentials than needed.

### 1.2. Audits vs. debug logs and distributed traces

| Data type | Primary question | Characteristics |
| --- | --- | --- |
| **Security audit event** | Who authenticated, with what, to whom, under which policy, and with what result? | Stable schema, clear actor/target, tamper-protected. |
| **Application log** | Which code branches executed and what errors occurred? | Useful for operations; may change across code versions. |
| **Debug log** | Which internal values help troubleshoot bugs? | Very verbose; high risk of accidentally logging secrets. |
| **Distributed trace** | Which services did a request traverse and how long did each take? | Uses trace/span IDs to stitch hops; does not replace audit evidence. |
| **Metrics** | What are request rates, error ratios, and latencies? | Aggregated data; insufficient to pinpoint individual actors/requests. |

These telemetry types can be correlated via request IDs or trace IDs, yet debug logs should never serve as the sole audit source. Trace sampling may drop requests; application logs may rotate quickly or omit actor fields; metrics lack the granularity needed to investigate specific access events.

## 2. Identifying the true service identity

Audits are valuable only if recorded identifiers are verified identities. Process names, pod names, IPs, or client-sent user agents do not prove who a workload is.

### 2.1. Types of machine identities

| Identity type | Example | Available verification source |
| --- | --- | --- |
| **OAuth client** | Integration client ID calling an API. | Client registration, client authentication at authorization server. |
| **Workload identity** | Service running in a cluster or cloud runtime. | Workload identity provider, SPIFFE ID, cloud instance identity. |
| **X.509 client identity** | Service using a certificate in mTLS. | Certificate chain, SAN, issuer, EKU, and trust policy. |
| **Service account** | Principal for automation or batch jobs. | Directory/IAM record and credentials bound to the account. |
| **Device identity** | Device or gateway connecting to backends. | Device certificate, attestation, or enrollment record. |
| **Signing client** | Client signing assertions/requests with a private key. | Registered public key, key ID, and proof of possession. |

Names vary across clouds, container platforms, and IAM products. What matters is that the identity has a clearly managed owner, issuer, namespace, environment, and purpose.

### 2.2. Principals, workload instances, and credential references

A service may run many replicas. Audits should distinguish:
- **Logical principal:** stable service identity, e.g., `payments-api`.
- **Workload instance:** specific pod, VM, or process initiating the request.
- **Credential reference:** certificate serial/fingerprint, key ID, client registration ID, or secret version.
- **Issuer/authority:** system that issued or attested the credential.
- **Target resource:** API, service, tenant, or audience being called.

Do not use an instance ID in place of a logical principal: pods are replaced constantly. Nor should you lump every workload in a team under one shared identity when separate revocation and granular tracing are required.

### 2.3. Provenance and trust boundaries

For every identity, know:
- Who created and approved the identity.
- Namespace, tenant, environment, and owner.
- Which CA, secret manager, IdP, or cloud identity service issued the credential.
- Where public keys or certificates were registered from.
- Which services/resources the identity is permitted to call.
- When credentials were rotated or revoked.
- Which rule maps external identities to internal principals.

If a gateway records client identity from a header like `X-Client-ID`, that header is trustworthy only when the gateway strips client-supplied values and writes the value itself after credential verification. Otherwise, an attacker can spoof principals in audit logs.

## 3. Service authentication mechanisms to audit

Each mechanism produces different evidence. Audit schemas can stay unified at the event level while preserving credential types and mechanism semantics.

### 3.1. Mutual TLS (mTLS)

In mTLS, both client and server validate certificates during the TLS handshake. Client certificates provide proof of workload identity per the trust profile.

Server-side audits can record:
- TLS version and cipher suite if needed for policy.
- Certificate issuer, serial number, and fingerprint.
- Subject/SAN or URI SAN mapped to the principal.
- EKU/key usage and chain validation outcome.
- Validity and revocation check status.
- Trust bundle/CA version or policy version.
- Handshake outcome and failure reason code.

Avoid logging private keys or full certificate chains on every event when fingerprints and metadata suffice. Certificates may contain sensitive info; retain only necessary subject/SAN fields.

A successful mTLS handshake proves the client controls the private key for a certificate accepted by trust policy. It does not grant access to every endpoint. Authorization must still verify principal, audience/resource, action, and policy.

### 3.2. OAuth 2.0 Client Credentials

The Client Credentials Grant is typically used when a confidential client accesses resources on its own behalf rather than an interactive user's.

Audits must distinguish:
- Authenticated client ID.
- Client authentication mechanism: client secret, `private_key_jwt`, mTLS, or another supported method.
- Authorization server/token endpoint.
- Requested scopes and resources/audiences.
- Applied grant/policy.
- Token issuance result, token ID/reference if any, and lifetime.
- Which resource server received the token and its decision.

Never log client secrets or raw access tokens. If a token includes a `jti` or token identifier, record the identifier per policy; otherwise use a reference/hash designed for correlation without turning logs into bearer credentials.

Client Credentials does not prove an end user exists. Never assign an employee ID or user subject to a request just because an upstream user triggered the service. When a service acts on behalf of a user, define a dedicated delegation/on-behalf-of model and audit both actor and delegated subject.

### 3.3. Private key JWT and client assertions

A client can build a JWT assertion and sign it with a private key to authenticate at the token endpoint. Audits should capture:
- Client ID and assertion issuer/subject per profile.
- Token endpoint audience.
- Key ID or public-key fingerprint used.
- Issuance time, expiry, and assertion ID.
- Signature/claim validation outcome.
- Replay detection outcome if assertion IDs are tracked.

Assertions require short lifetimes, accurate audience, and single-use identifiers per profile. Never log raw assertions or private keys. A valid assertion for the token endpoint is not an access token for APIs.

### 3.4. HMAC request authentication

Some APIs use shared secrets to generate request signatures. When supported by the profile, audits can record key ID, canonicalization profile/version, timestamp, nonce reference, body digest reference, and signature validation outcome.

Request signatures should bind HTTP method, target/path, timestamp, nonce, and payload digest under a consistent specification. Servers must prevent replay using time windows and tracking used nonces/request identifiers. Never log shared secrets or reusable signatures while still inside their validity window.

Never invent a custom HMAC protocol out of arbitrary headers. Use an evaluated profile with defined canonicalization, encoding, duplicate-header rules, proxy behavior, nonce stores, clock skew, and key rotation.

### 3.5. Workload identity federation

Workloads can obtain identity tokens from cloud or orchestrator environments and exchange them for tokens/certificates from another authority. Audits should correlate:
- External issuer and subject.
- Verified environment/cluster/namespace/service account.
- Matched federation trust rule.
- Target audience/resource.
- Newly minted credential and lifetime.
- Policy version, outcome, and correlation ID.

Never trust client-submitted claims outside verified tokens. Trust rules must constrain issuer, subject pattern, audience, and environment; overly broad wildcards can allow other workloads to borrow identities.

### 3.6. SPIFFE/SVID and service mesh

In SPIFFE-based architectures, workload identities are represented by SPIFFE IDs and proved via X.509-SVID or JWT-SVID per trust domain. Audits can record SPIFFE ID, trust domain, SVID type, issuer/authority, certificate/key reference, and lifetime.

A service mesh may perform mTLS at sidecars/proxies. Application-layer audits might then observe only proxy identities or mesh-injected headers. Clearly document which proxies are trusted, how principals propagate to apps, and how metadata is protected from spoofing. Block external clients from sending headers mimicking internal identity headers.

## 4. Credential lifecycles and events to log

Audits do not record only successful authentications. Track the credential lifecycle to support investigations when keys leak or owners change.

### 4.1. Credential lifecycle events

| Event | Situation | Evidence to store |
| --- | --- | --- |
| **Created/issued** | Client secret, certificate, SVID, or key reference is issued. | Actor/authority, target identity, key/cert reference, scope, expiry, approval. |
| **Activated** | Credential begins being accepted. | Timestamp, environment, validation outcome, and owner. |
| **Used** | Credential is used to authenticate. | Principal, target, method, outcome, timestamp, correlation. |
| **Renewed/rotated** | New credential replaces old credential. | Old/new references, overlap window, rollout status, actor/automation. |
| **Suspended** | Credential paused for review. | Reason, decision maker, scope, and review deadline. |
| **Revoked** | Credential is no longer trusted. | Effective timestamp, reason, issuer/consumer acknowledgement. |
| **Expired** | Credential passed its lifetime. | Expected expiry, observed rejection, and consumer/resource. |
| **Deleted/retired** | Metadata or registration cleaned up. | Owner, retention basis, and confirmation. |

Not every single use must be logged at every layer if volume is massive. However, the system must define which events are mandatory audit events, which are aggregated, and which live in other traces/telemetry. Base these decisions on risk and investigative needs.

### 4.2. Issuance and usage must be linkable

A certificate issued today without knowing which workload uses it reflects an incomplete inventory. A successful request that cannot be traced back to a key/certificate version is hard to investigate.

Use stable credential references:
- Certificate serial + issuer, or fingerprint.
- KID/public key fingerprint.
- Client registration ID and secret version reference.
- Workload identity subject.
- Token family/grant reference or token ID per policy.

Never use raw secrets as correlation IDs. Never use unsalted/unkeyed hashes of short or predictable secrets as references, as that can enable offline guessing. Prefer issuer/secret-manager IDs or protected keyed references.

## 5. Schema of an authentication audit event

An event needs enough fields to identify actor, target, mechanism, decision, and provenance. Schemas must be versioned so consumers never misinterpret changing fields.

### 5.1. Suggested field groups

| Group | Example fields | Purpose |
| --- | --- | --- |
| **Event envelope** | `event_id`, `event_type`, `schema_version` | Identify event and schema. |
| **Time** | `occurred_at`, `observed_at`, `ingested_at` | Distinguish occurrence, collector observation, and SIEM ingestion. |
| **Actor** | `principal_id`, `principal_type`, `issuer`, `tenant`, `workload_instance` | Identify verified calling service. |
| **Credential** | `auth_method`, `credential_type`, `credential_ref`, `key_id` | Know which credential was used without exposing secrets. |
| **Target** | `resource_server`, `audience`, `service`, `endpoint`, `action` | Identify receiving service/resource. |
| **Decision** | `outcome`, `reason_code`, `policy_id`, `policy_version` | Explain authentication decision. |
| **Context** | `environment`, `cluster`, `namespace`, `source_network` | Add context from trusted sources. |
| **Correlation** | `request_id`, `trace_id`, `span_id`, `transaction_id` | Link events across requests and systems. |
| **Evidence** | `issuer_key_ref`, `certificate_fingerprint`, `validation_flags` | Record minimal verification proof. |
| **Lifecycle** | `credential_expiry`, `rotation_version`, `revocation_state` | Support credential tracking. |

Not every field is mandatory on every event. Inapplicable fields should be represented cleanly per schema, never padded with fake values like `"unknown trusted"`.

### 5.2. Example JSON event

    {
      "event_id": "evt-8b31",
      "schema_version": "1.0",
      "event_type": "service.authentication",
      "occurred_at": "2026-11-22T06:10:12.410Z",
      "observed_at": "2026-11-22T06:10:12.415Z",
      "actor": {
        "principal_id": "spiffe://prod.example/ns/payments/sa/worker",
        "principal_type": "workload",
        "issuer": "https://identity.example/issuer",
        "workload_instance": "pod-7d9c",
        "tenant_id": "org-7"
      },
      "credential": {
        "type": "x509_svid",
        "reference": "cert-fingerprint-ref-71",
        "issuer_key_id": "ca-key-2026-04",
        "expires_at": "2026-11-22T06:25:00Z"
      },
      "target": {
        "service": "ledger-api",
        "audience": "ledger-api",
        "action": "connect"
      },
      "decision": {
        "outcome": "success",
        "reason_code": "CLIENT_CERT_VALID",
        "policy_id": "prod-service-mtls",
        "policy_version": "12"
      },
      "correlation": {
        "request_id": "req-a192",
        "trace_id": "trace-5c01"
      }
    }

This is an illustrative schema, not a protocol standard. Identifiers and timestamps must follow internal conventions; the credential reference here is metadata, not a certificate private key or usable access token.

### 5.3. Record both successes and failures

Logging only successes misses most attack signals. Failure events must include informative reason codes without leaking configuration details that help attackers probe.

Example reason codes:
- `UNKNOWN_CLIENT`
- `ISSUER_MISMATCH`
- `AUDIENCE_MISMATCH`
- `SIGNATURE_INVALID`
- `CERTIFICATE_EXPIRED`
- `CERTIFICATE_REVOKED`
- `CLIENT_NOT_AUTHORIZED`
- `PROOF_OF_POSSESSION_FAILED`
- `ASSERTION_REPLAY`
- `CLOCK_SKEW_EXCEEDED`
- `CREDENTIAL_DISABLED`
- `TRUST_POLICY_MISMATCH`

Error responses returned to clients can be grouped to prevent enumeration, while internal audit logs keep detailed reason codes under restricted access.

## 6. Correlation in multi-service systems

A single request may traverse a gateway, service A, service B, an authorization server, and a resource server. Audits must stitch these events without confusing the initial principal with hop-level principals.

### 6.1. Request IDs and trace IDs

Use:
- Request ID to identify a request at a boundary.
- Trace ID to connect distributed traces.
- Span ID to pinpoint a single hop.
- Transaction ID for a business operation spanning multiple requests.
- Credential reference to tie events to keys/certificates/token families.

Never let clients arbitrarily overwrite trusted trace context if those values drive security correlation. Gateways can accept or mint new IDs per policy, validate formats, and record provenance.

### 6.2. Preserving relationships between callers and delegated services

For instance, service A calls service B on behalf of a user. Distinguish:
- Original actor/user when valid delegation exists.
- Calling workload A.
- Receiving service B.
- Delegation token/claim or authorization context.
- Requested action/resource.

Never log service A as the end user, and never log the end user as if they established a direct mTLS connection to service B. Preserve both actor layers to investigate accountability and verify delegation.

### 6.3. Clocks and event ordering

Use UTC timestamps and synchronize clocks across workloads, gateways, IdPs, CAs, and collectors. Record both `occurred_at` and `ingested_at` to detect delayed events. Never infer distributed request ordering solely from log ingestion order.

Clock drift exceeding tolerance can break `exp`/`nbf`, certificate validity, HMAC timestamps, or replay windows. Audits should capture clock health or reason codes whenever timing causes authentication failures.

## 7. Protecting audit integrity and tamper resistance

Audit logs hold forensic value and must be protected from tampering, deletion, forgery, and unauthorized access. If an attacker compromises a service and can erase local logs, evidence stored solely on that service is untrustworthy.

### 7.1. Collection architecture

Reference architecture:

    Service / Gateway / IdP / CA
                |
                v
        Local audit emitter
                |
                v
        Authenticated transport
                |
                v
        Central collector
                |
          Validate schema
                |
          Durable queue
                |
          Append-only store
                |
       SIEM / alert / reports

Emitters should ship events over authenticated transport to a central collector. Collectors must authenticate sources, validate schemas, cap payload sizes, prevent event injection, and handle retries. Never grant services permission to modify or delete centrally stored audit records.

### 7.2. Tamper resistance

Combine:
- Append-only or immutable/WORM storage.
- Separation of service operations privileges from audit administration privileges.
- Encryption in transit and at rest.
- Hash chaining or signed batches to detect tampering.
- Collector-assigned trusted timestamps/sequences.
- Isolated backups with tested restores.
- Auditing of all query, export, retention-change, and deletion operations.
- Alerts when a log source suddenly goes silent or sequences show gaps.

Hash chains detect tampering only when anchors/checkpoints are stored independently. If an attacker can alter both the logs and the entire hash chain before checkpoints are secured, plain hashing is insufficient. Batch signing requires protected keys and rotation procedures.

### 7.3. Do not confuse immutable with inaccessible

Audits must be immutable against unauthorized actors while remaining accessible for legitimate investigations and legal retention/deletion. Use role-based access, just-in-time approvals, reason/ticket tracking, export logging, and separation of duties. Never let every developer download full production audit logs.

## 8. Never log secrets or sensitive data

Audits must deliver sufficient evidence without becoming a second credential store.

**Never log:**
- Plaintext passwords, client secrets, or API keys.
- Private keys, HMAC shared secrets, or TOTP seeds.
- Raw access tokens, refresh tokens, ID Tokens, or bearer assertions.
- Session cookies, authorization headers, or recovery codes.
- Sensitive request/response payloads unnecessary for auditing.
- Personal data exceeding investigative necessity.

**May log if needed and protected:**
- Credential IDs, secret version references, key IDs.
- Certificate serials/fingerprints, issuers, and validity.
- Token `jti` or keyed references per policy.
- Client IDs, workload identities, and audiences.
- Granted scopes to the level needed.
- Reason codes and validation flags.
- Request/trace IDs.
- Minimized or controlled network metadata.

### 8.1. Redaction must happen before storage

Do not wait for the SIEM to mask data after receiving logs. Secrets may already have replicated to queues, backups, archives, and multiple indexes. Redaction belongs at the emitter/gateway or collector before durable writes.

Test to ensure:
- `Authorization` headers are never logged.
- Query strings containing tokens are never recorded.
- Exceptions never dump objects containing secrets.
- TLS/client libraries never dump private keys or credentials.
- Production debug modes never accidentally enable payload logging.

### 8.2. Pseudonymization and data minimization

If you need to correlate the same client over time without exposing raw identifiers, use references or keyed pseudonyms with managed keys. Never use unkeyed hashes on low-entropy identifiers where offline guessing is feasible. Collect IP/hostname/device metadata only with clear purpose and aligned retention.

## 9. Detecting anomalies from service authentication audits

Audit events help spot abused service identities. Detectors must understand baselines by workload, environment, resource, and deployment schedule.

### 9.1. Signals to monitor

- Newly appearing client IDs or workload identities.
- Services calling previously ungranted audiences/resources.
- Certificate fingerprints or key IDs changing outside rotation schedules.
- One credential used concurrently across disparate environments or unexpected locations.
- Sudden spikes in authentication failures.
- Unusual spikes in token issuance or broader-than-normal scopes.
- mTLS certificates nearing expiry or failing chain validation.
- Refreshes/token exchanges originating from the wrong namespace.
- Repeated HMAC nonces or timestamps outside replay windows.
- Identities staying active after their owner/service was disabled.
- Silent audit emitters, sequence gaps, or mass collector rejections.

### 9.2. Baselines by service and environment

A batch workload may burst at end-of-day; interactive APIs see steady traffic; service meshes may authenticate per connection or per request depending on configuration. Never apply identical thresholds across all workloads.

Baselines should consider:
- Logical principals and workload instances.
- Dev/test/staging/production environments.
- Audience, endpoint, scope, and action.
- Batch, deployment, and autoscaling schedules.
- Key/certificate rotation windows.
- Approved replica counts and network egress.
- Service owner, dependencies, and criticality.

### 9.3. Detection is not automatic proof of compromise

A new certificate fingerprint may reflect a routine rotation; a workload appearing on another node may result from rescheduling. Detection generates signals and evidence. Policies/analysts must cross-check deployments, change requests, owners, and trust state before concluding compromise.

For deterministic failures like revoked certificates, invalid signatures, or audience mismatches, resource servers must reject per policy even if anomaly scores are low. Risk scores must never override hard authentication checks.

## 10. Auditing authentication vs. authorization decisions

Authentication audits and authorization audits are related yet distinct. A service can authenticate cleanly while lacking permission for a specific action.

Authentication audits record:
- Verified principal.
- Mechanism and credential reference.
- Issuer, trust policy, and audience.
- Credential/token validation outcome.
- Timestamp and correlation.

Authorization audits record:
- Actor and subject/delegated identity.
- Action and resource.
- Evaluated policy/rules.
- Relevant permissions or scopes.
- Allow/deny decision and reason.
- Required context or approvals.

One event can contain both outcomes if evaluated within the same request, yet never collapse them into a single boolean `authenticated=true` implying every action is allowed.

### 10.1. Service-to-service delegation

When service A calls service B on behalf of a user, audits must record:
- Authenticated client/workload A.
- Delegated user subject, if any.
- Verified delegation token/claim or context.
- Service B as audience.
- Requested scope/action/resource.
- Authorization decision at service B.

When no delegation exists, explicitly record the request as machine-to-machine from client A. Never attach a user identity from a client-supplied `X-User` header.

## 11. Operating the audit pipeline

### 11.1. Reliability and event delivery

Audit pipelines must handle:
- Retries and duplicate events.
- Out-of-order events.
- Collector or queue outages.
- Backpressure and disk exhaustion.
- New schema versions.
- Malformed or oversized events.
- Disconnected sources.
- Dead-lettering and post-recovery replay.

Use unique event IDs and idempotent ingestion so duplicates do not skew metrics. For critical security events, define whether un-auditable requests fail closed, buffer into a durable local queue, or continue per policy. Never let an audit error cause authentication checks to be bypassed.

### 11.2. Fail-open or fail-closed?

No single choice fits every service:
- If audits serve supplementary analytics and events land safely in a durable local queue, requests may continue per policy.
- For high-privilege actions mandating audit trails, requests may be denied if evidence capture cannot be guaranteed.
- Never skip signature, issuer, audience, expiry, or credential revocation checks just because a collector is down.
- Alert when queues fill up or events drop; never silently drop audits.

Document this decision in your threat model with an owner and runbook. Local queues must be protected against tampering/deletion and bounded in retention age.

### 11.3. Schema evolution

Every event should carry a `schema_version`. When renaming fields or changing semantics:
- Increment the version and document migrations.
- Maintain compatible consumers during transitions.
- Verify dashboards/rules do not misread values.
- Never repurpose an old field with a different meaning.
- Verify historical and new data remain consistently queryable.

## 12. Retention, access control, and privacy

Audits can contain service topology, account IDs, tenants, certificate subjects, IPs, and access histories. These are operationally sensitive and sometimes personal data.

Policies must specify:
- Purpose and retention basis.
- Retention duration by event type and investigative needs.
- Who may read, search, export, or delete.
- How identifiers are masked/pseudonymized.
- Tenant and environment partitioning.
- Encryption key management.
- Legal hold and deletion workflows.
- Auditing of audit-access operations themselves.

Never retain all logs forever "just in case." Retention must balance investigative utility, legal mandates, cost, and data exposure risk. Scheduled deletions must log policies and outcomes without destroying evidence under legal hold.

## 13. Audit-driven incident response

When service credential exposure is suspected, audits establish blast radius and timelines.

### 13.1. Investigative questions

1. Which principal authenticated and which issuer attested it?
2. Which credential reference/key ID/certificate fingerprint was used?
3. When was its last known legitimate use?
4. Which audiences, services, endpoints, and tenants did requests hit?
5. Are there signs the credential was used from another workload/environment?
6. Were there unusual token issuances, exchanges, or refreshes?
7. Has the credential been rotated/revoked, and did consumers receive the update?
8. Did downstream services accept requests from that credential?
9. Were any audit sources missing, delayed, tampered with, or dropping events?
10. Are user delegations or OAuth grants involved?

### 13.2. Containment

Depending on severity and architecture:
- Disable/revoke affected credentials or client registrations.
- Rotate keys/secrets/certificates through a trusted authority.
- Revoke affected token families/grants and related sessions.
- Block compromised workload identities or namespaces.
- Tighten audiences/scopes and egress.
- Isolate compromised instances and preserve evidence.
- Verify key caches, trust bundles, and propagation across all resource servers.
- Monitor for old credential usage past the revocation timestamp.

Never just delete a secret from a vault and assume the attacker lost access. Credentials may have been copied; revoke at verifiers/issuers and address downstream tokens/sessions.

### 13.3. Preserving evidence

Preserve original events, schema versions, collector metadata, integrity checkpoints, and ingest timestamps. Log who queried/exported evidence and every edit to the incident timeline. Never alter raw events to "clean them up"; append separate annotations/case records with actor and timestamp.

## 14. Practice scenario: workload presenting wrong-environment certificate

**Context:** Production billing service uses mTLS to call `ledger-api`. During a deployment, a production pod begins authenticating with a certificate fingerprint issued only for staging. Some requests succeed because both environments share a single trust bundle.

**Analysis:**

1. The chain may be valid, yet the certificate was issued for a different environment.
2. When policy checks only a shared CA without inspecting URI SAN, namespace, or environment, the trust boundary is overly broad.
3. Audits must capture certificate reference, issuer, principal mapping, environment, target audience, and policy version.
4. A succeeding request does not prove the service holds production authority.
5. Sharing trust bundles without environment separation enlarges blast radius.

**Redesign:**

- Use distinct trust domains or CAs/profiles per environment where appropriate.
- Bind principals to URI SAN/namespace/service account and environment.
- Production policy must accept only identities registered for production.
- Audit successes/failures including credential reference, mapped principal, target, and matched rule.
- Alert when staging credentials appear in production.
- Rotate/revoke misused certificates, review accepted requests, and narrow trust bundles.
- Add negative test cases: certificates from a valid CA with wrong namespace/environment must be rejected.

**Exercise:** If a staging certificate has a valid CA signature and is unexpired, should a production service accept it? No, unless trust policy intentionally authorizes that identity. Chain validity is only part of authentication; principal mapping and environment boundaries must still be verified.

## 15. Service authentication audit design checklist

- [ ] Inventory service/client/workload identities, owners, tenants, environments, and purposes.
- [ ] Distinguish logical principals, workload instances, credential references, and target resources.
- [ ] Identify issuers/authorities and trust boundaries for each authentication mechanism.
- [ ] Audit mTLS certificates, OAuth client authentication, `private_key_jwt`, workload federation, and HMAC with mechanism-specific semantics.
- [ ] Log authentication successes, failures, issuance, renewal, rotation, suspension, revocation, and expiry.
- [ ] Include event IDs/schema versions, UTC timestamps, and occurred/observed/ingested times.
- [ ] Record principal, issuer, credential reference, audience/resource, method, decision, reason, and policy version.
- [ ] Correlate via request/trace/transaction IDs without trusting unverified client headers.
- [ ] Distinguish machine identities from delegated users/subjects; never spoof actors via headers.
- [ ] Never log passwords, client secrets, private keys, HMAC secrets, bearer tokens, cookies, assertions, or recovery codes.
- [ ] Redact prior to durable storage; test exceptions, proxies, and debug logging.
- [ ] Protect collectors, queues, and stores with authentication, encryption, append-only/immutable storage, and separation of duties.
- [ ] Maintain integrity checkpoints/signatures or appropriate tamper/deletion detection.
- [ ] Monitor source silence, event loss, queue backlogs, duplicates, and out-of-order arrivals.
- [ ] Build baselines per principal, workload, environment, audience, and deployment window.
- [ ] Alert on new credentials, unfamiliar audiences/scopes, replays, expiry, revoked key usage, and trust mismatches.
- [ ] Separate authentication decisions from authorization decisions; audit delegations where present.
- [ ] Define retention, access, exports, privacy, and legal holds.
- [ ] Maintain runbooks to revoke/rotate credentials, tokens/grants, and downstream sessions.
- [ ] Test wrong issuers, audiences, certificate environments, replays, clock skew, collector outages, and log tampering.

## 16. Self-check questions

**1. What is service authentication audit?**  
Recording and protecting evidence of which service/workload authenticated, using which credential, with which issuer and target, under which policy, and with what outcome.

**2. Why can't pod names or IPs serve as service identities?**  
They can change, be reused, or be spoofed; principals must be verified via credentials and trust mappings.

**3. What should mTLS audits store?**  
Certificate issuer, serial/fingerprint, mapped principal, validity, chain/revocation result, target, and policy version; never private keys.

**4. Does the Client Credentials Grant represent an end user?**  
Not by default. It typically represents a confidential client. When delegation exists, audit the client actor and delegated subject separately.

**5. Why avoid logging access tokens or client secrets?**  
Because logs can be read, copied, or retained long-term; secrets in logs immediately become usable access credentials.

**6. How should audit events link to requests?**  
Via validated/controlled event IDs, request IDs, trace IDs, span IDs, or transaction IDs, paired with appropriate credential references.

**7. Is a valid certificate signature sufficient for production access?**  
No. You must verify principal mapping, SAN, environment, audience, action, and authorization policy.

**8. How do audits differ from distributed traces?**  
Audits capture accountable, integrity-protected security evidence; traces describe request paths/latencies and may be sampled.

**9. If the audit collector temporarily fails, should authentication checks be skipped?**  
No. Follow defined audit fallbacks while keeping mandatory credential, issuer, audience, expiry, and revocation checks active.

**10. When a service credential leaks, is rotating the secret enough?**  
No. You must revoke the old credential at verifiers/issuers, handle downstream tokens/grants/sessions, scope access exposure, and monitor for old credential usage post-revocation.

**Remember:** Service authentication audits must link verified machine identities, credential references, issuers, targets, policies, and outcomes of every key decision. Log both successes and failures, protect logs against tampering, never store secrets, separate authentication from authorization, and prepare traceable revocation/rotation workflows. Strong auditing lets an organization know which services are trusted, why they are trusted, and how to respond when trust breaks.

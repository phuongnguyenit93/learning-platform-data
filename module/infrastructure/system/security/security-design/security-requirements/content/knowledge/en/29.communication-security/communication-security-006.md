# Message confidentiality

## 1. Determining who may know message contents

Message confidentiality is the requirement that only authorized principals can read message contents within a defined scope and timeframe. Messages may be API requests/responses, asynchronous events, broker commands, notifications, or webhooks. Specifications must state explicitly which content is protected, which parties must not read it, and where protection starts and ends.

In the security-requirements module, stating "messages must be encrypted" is insufficient. TLS can protect a connection while content is still decrypted at a proxy or broker; storage encryption does not prevent any consumer with queue-read rights from viewing plaintext; payload encryption does not automatically hide topic names, sizes, or send timestamps.

Consider a learning platform emitting academic-grade update events over a shared messaging infrastructure. The academic service needs to read details, while the broker operations team only needs routing and infrastructure handling. If the threat model forbids broker operators from reading grades or learner data, the design must keep payloads protected while traversing the broker, not just in transit to the broker.

A useful requirement answers: who creates messages, who may decrypt them, who can see metadata, who manages keys, what copies are created, what happens when encryption/decryption fails, and what evidence proves no fallback leaks content.

This lesson uses a hypothetical profile for sensitive academic events. Time, size, and permission limits in the example must be calibrated to real business and architectural needs; they are not default settings for every system.

## 2. Diagram data flows and mark every potential plaintext location

Consider both the primary path and copies created during failures. A message may travel from a business service through an outbox, gateway, broker, retry topic, dead-letter queue, replay tool, and on to a consumer. Payloads can also appear in traces, exceptions, or debug dumps absent from initial diagrams.

```mermaid
flowchart LR
    P[Producer authorized for plaintext] --> E[Protect payload at application]
    E --> O[Outbox stores protected envelope]
    O --> B[Broker and infrastructure replicas]
    B --> C[Authorized consumer]
    C --> D[Verify and decrypt within processing scope]
    B --> Q[Retry or DLQ retains envelope]
    K[Key management system] -. grants access per identity and scope .-> E
    K -. grants access per identity and scope .-> C
```

The diagram places protection before the integration outbox and decryption at the authorized consumer. The source business database has its own protection policy; that does not mean source data ceases to exist in plaintext everywhere. The profile covers messages and their integration copies.

| Location | Is sensitive plaintext payload allowed in profile? | Control to specify |
|---|---|---|
| Producer creating event | Yes, within permitted business scope | Source read rights, data minimization, and memory lifecycle |
| Integration outbox | No; store protected envelope | Transactions/durability and anti-plaintext-fallback |
| Proxy, broker, replicas, queue viewers | No | TLS, message encryption, ACLs, and no decryption-key access |
| Integration retry/DLQ/quarantine | No | Preserve protection, replay rights, and dedicated retention |
| Authorized academic consumer | Yes, after mandatory verification steps | Permissions per message type/tenant/purpose and plaintext bounds |
| Default logs/traces/metrics | No | Metadata allowlist and blocking payloads/keys/tokens |
| External notification service | Only dataset approved for that target | Build a separate minimized message rather than forwarding the full event |

The threat model must state its boundaries. If the producer or authorized consumer suffers execution compromise, message encryption alone will not prevent that process from reading plaintext. If the same administrator can self-grant both broker and KMS rights and alter application code, nominal separation may fail to meet the objective. Evaluate effective privileges across the administrative chain.

## 3. Distinguishing transport, storage, and message-content protection

| Protection layer | What it helps with | Parties that can still see content |
|---|---|---|
| TLS on a connection | Reduces eavesdropping/tampering on that hop when endpoints are properly verified | TLS-terminating endpoints and downstream plaintext processors |
| Server-side broker/storage encryption | Protects stored data within backend scope | The broker service and consumers granted appropriate access by design |
| Application-layer payload encryption | Keeps content protected across intermediaries lacking decryption rights | Producers, recipients, and parties genuinely holding/managing decryption capability |
| Signing/MAC | Protects certain integrity/authenticity properties per key model | Payloads remain readable unless encrypted |
| Base64/encoding | Represents bytes across protocols | Anyone receiving the data can decode it |

[Amazon SQS — Encryption at rest](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-server-side-encryption.html) clearly illustrates feature scope: SSE encrypts message bodies at rest and SQS decrypts them to deliver to authorized consumers; metadata follows a different scope. Consequently, never infer "the broker cannot read payloads" merely from enabling encryption at rest.

The phrase "end-to-end" must name both ends. If service A encrypts and service B decrypts, that is application scope A–B by contract; if a gateway holds decryption keys, it is also a trusted endpoint. If the goal is that only end users hold keys, server-side processing capabilities and architecture differ markedly.

This lesson's profile selects both TLS for supported hops and payload protection from producer to academic consumer. The broker still processes a minimal set of metadata. That is a threat-model decision; not every public message requires the same level of protection.

Never drop ACLs or authentication because payloads are encrypted. A party authorized to receive ciphertext can still copy, delete, replay, or generate load; a party authorized to encrypt is not implicitly authorized to request every business action. Confidentiality must pair with authorization, integrity, and resource bounds.

## 4. Specifying security for every transport hop

[RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html) specifies TLS 1.3 to protect communication against eavesdropping, tampering, and message forgery on a connection. Turning that capability into a system requirement demands naming which hops use TLS, who verifies which identity, and where protection terminates.

The internal profile assumes controlled components support TLS 1.3 and permits only that profile on producer–broker, broker–consumer, admin APIs, and key-service calls. Connections failing the profile or server identity verification must fail; never retry over HTTP/plaintext to preserve throughput.

Verification cases must include certificates outside trust policy, expired certificates, mismatched target identities, and endpoints changed outside allowed configuration. Never use trust-all or disable hostname/endpoint verification. A private CA can be a valid trust anchor when properly configured and managed; never equate internal CA certificates with skipping verification.

With mTLS, map certificate identities to permitted workloads and scopes. mTLS authenticates one side of a connection, without granting access to every topic or decryption across every tenant. When TLS terminates at a sidecar/proxy, the proxy-to-application hop and host-level plaintext access must remain inside diagrams and policy.

Configurations must cover client SDKs, broker replication, connectors, and operational tools that actually carry content or credentials. A packet capture on a public hop proves only what was observed on that hop. Separate management endpoints capable of viewing/replaying messages from routine infrastructure operations rights.

The profile disallows sending sensitive commands over TLS early data / 0-RTT. If there is a need for that feature, evaluate protocol properties and replay separately before permitting it. TLS on one connection does not replace application-layer replay protection when data is stored and re-sent over another connection.

## 5. Protecting payloads with authenticated mechanisms and context binding

When choosing message encryption, use maintained protocols/libraries and approved crypto profiles rather than inventing algorithms. The illustrative profile picks AEAD with AES-256-GCM, 96-bit nonce, and 128-bit tag; that choice must map to a verified implementation and usage bounds rather than just an algorithm string in config.

[RFC 5116](https://www.rfc-editor.org/info/rfc5116/) defines the AEAD interface comprising key, nonce, plaintext, and associated data. Associated data is authenticated but not encrypted. In this design, use it to bind payloads to processing context without placing secrets in visible fields.

Example fields requiring a protected relationship include envelope version, message ID, routing domain, recipient, and schema/profile. If a field governs tenant or processing authority, consumers must never read and trust it prior to verification and reconciliation against authoritative context.

```text
Plaintext:
  Minimal academic content for recipient's task.

Authenticated, visible context:
  Envelope/profile version, message ID, and minimal scope/routing values.

Ciphertext + tag:
  Generated and verified by library per crypto profile.

Exclude from associated data:
  Grades, emails, access tokens, assignment content, or data that must stay secret.
```

Associated data needs deterministic encoding/canonicalization per protocol/library. Never let the producer authenticate one JSON string while the consumer parses a different object due to duplicate fields, numeric types, or key reordering. Enforce schema and structural limits prior to costly processing; data becomes trustworthy for its corresponding properties only after required verification steps.

Valid AEAD does not automatically prove a specific producer across all key models. Any party sharing a symmetric key may be able to create valid messages; standard public-key encryption likewise does not inherently authenticate the sender. If origin proof across an untrusted broker is required, choose a dedicated source-authentication mechanism within an approved protocol/profile—such as an appropriate envelope signature—and verify origin identity/scope.

[RFC 9771](https://www.rfc-editor.org/rfc/rfc9771.html) distinguishes AEAD properties from additional guarantees applications may need. Under this profile, consumers must never release tag-unverified plaintext to logs, business parsers, or side effects. Encryption and tag verification do not replace authorization of the inner action.

## 6. Separating message-receive rights from decryption rights

Queue-consume authority and decryption capability are two distinct layers. Broker operators may need to manage backlogs without reading grades; an academic consumer may decrypt one message domain without decrypting all platform events.

An envelope-encryption model uses a data encryption key (DEK) for payloads and a key encryption key (KEK) to protect DEKs. Wrapped DEKs can travel with ciphertext; plaintext DEKs exist only at endpoints allowed by contract. KEKs live in a suitable KMS/HSM with administrative rights separated from usage rights.

[OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html#key-management) highlights key-lifecycle governance and separating keys from data. Applied to messaging, requirements must specify which workloads may generate/wrap/unwrap keys, in which scope, and how the system responds when that authority is revoked.

| Principal | Illustrative permissions | Limits |
|---|---|---|
| Academic producer | Build payloads and use encryption profile for approved flow | Cannot pick arbitrary recipient/key domain from user requests |
| Routing broker/connector | Receive, store, forward envelopes | Lacks permission to unwrap academic payload DEKs |
| Academic consumer | Decrypt messages belonging to assigned recipient/domain | Checks per-message scope; no broad key role across all tenants |
| Queue support staff | View allowed metadata, request replays | Lacks default rights to export plaintext or fetch keys |
| Key administrator | Manage key policies per authorization | Policy changes audited; evaluate self-grant escalation paths |

The key ID inside an envelope is untrusted input. Resolvers must map through an allowed catalog/scope rather than accepting arbitrary URLs, key ARNs, or paths from messages and calling decrypt with broad privileges. Otherwise, the consumer can be turned into a decryption oracle for out-of-scope data.

If a service may decrypt for multiple tenants, enforce tenant bindings in both key policies and the consumer; a key ID containing a tenant name does not enforce isolation by itself. If the goal is that the broker and its administrators cannot read payloads, they must likewise lack paths to self-grant consumer identities, read process memory, or alter key policies without corresponding controls.

Never store plaintext DEKs in envelopes, source code, logs, or support tickets. Bound key-cache lifetimes, entry counts, scopes, and revocation handling. In managed-memory runtimes like Java, minimize lifetime/copies and use appropriate library features; never claim every heap copy of a key is guaranteed erased merely by setting a variable to null.

## 7. Managing nonces, envelopes, and usage limits

AES-GCM profiles must guarantee nonce uniqueness across distinct encryptions under the same key, alongside profile length/invocation bounds. Multiple instances sharing a key require appropriate design; concatenating timestamps or local counters can collide across restarts/scaling.

One illustrative option is generating a fresh DEK via managed cryptography for each initial message encryption, letting the library handle nonces per profile. This still requires a CSPRNG, key-lifecycle controls, and implementation bounds. Never equate "random" with a mathematical guarantee of zero collisions under all conditions.

When retrying publication of the exact same message, resend the already-built envelope without re-encrypting the payload. That is not a new encryption call reusing an old nonce. If payload/context changes or fresh ciphertext is needed, run the key/nonce generation workflow per profile; never modify the body while reusing the previous key/nonce.

A logical envelope may include the fields below. This is a model for writing requirements, not a proposal to invent a custom wire protocol instead of an approved format/library:

```json
{
  "envelopeVersion": "academic-message-v2",
  "messageId": "msg-a472",
  "routingDomain": "opaque-domain-17",
  "recipient": "academic-consumer",
  "cryptoProfile": "academic-aead-profile-3",
  "keyReference": "approved-key-handle-9",
  "wrappedDataKey": "<encoded protected key material>",
  "nonce": "<encoded nonce>",
  "ciphertextAndTag": "<encoded authenticated ciphertext>",
  "originProof": "<proof required by the approved source-authentication profile>"
}
```

Byte encoding, which fields sit in protected headers/AAD, origin-proof scope, and key selection must all be defined by the protocol/profile. Never merely name a field `protected` and let clients modify it unverified. If using signatures, the profile must bind critical components rather than just a message ID detached from the ciphertext.

Enforce version/algorithm/profile allowlists at consumers. Message-supplied headers must never enable weak algorithms, shorter tags, unsigned modes, or unapproved legacy paths. Migrations need clear multi-version support windows and cutoff dates; never treat `unknown version` as grounds to fall back to plaintext parsing.

The example profile caps business plaintext at 64 KiB, envelopes at 128 KiB, and field counts/depths per schema. These are application bounds to limit resource consumption, not algorithm bounds. Large messages use a separately specified resource flow; converting to an object reference must not expose the referenced object as public plaintext.

## 8. Decrypt and use only within authorized context

A consumer must not act as an arbitrary decryption API. Before invoking unwrap/open, check input format and limits, allowed profile/version, expected recipient, message origin per chosen auth mechanism, and key domain permitted for the current identity. Envelope values are claims to reconcile, not grants of authority.

A consumer reading a shared queue must obtain its allowed routing domain from trusted configuration/authorization. Never take a sender-supplied `tenantId` and grant decryption for that tenant. Both key policy/context and the consumer gate must enforce the relationship among identity, domain, recipient, and processing purpose.

Only after AEAD verifies successfully should plaintext be used to check business schema and consistency with protected context. If the body asserts a tenant/recipient differing from authenticated context, never arbitrarily pick one and proceed. Validly encrypted data can still carry an unauthorized operation or invalid business values.

Specify who is authorized to produce this event type. mTLS from consumer to broker authenticates only the broker on that hop, not that the original producer was the academic service. The profile's origin-proof mechanism and publish permissions per message type must bind the origin the system actually needs to verify.

Confidentiality does not prevent replay. Re-sent valid ciphertext can still decrypt successfully. The profile binds message IDs to protected content/context, authenticated validity windows, and deduplication at the side-effect boundary. Deduplication keys must never rely solely on unverified message ID headers.

The illustrative event profile permits business execution within 24 hours of protected issuance time. Expired messages must not execute automatically merely because they still decrypt. If reprocessing after an incident is needed, use an authorized workflow to reconcile or issue a new message with justification and version; never alter the old envelope's timestamp.

Decrypted plaintext passes only to authorized business components. Never forward the full event automatically to analytics, email, or support tools. If another recipient needs a smaller dataset, construct a minimized message protected specifically for that recipient. Decryption rights do not imply onward-distribution rights.

Minimize in-memory copies, debug dumps, and re-serializations. Do not hold payloads in global caches lacking scope/TTL. For long-lived data needs, persist to a business store with explicit policies rather than keeping plaintext messages indefinitely in a processing cache.

## 9. Preserving confidentiality across retries, dead-letter queues, and ops tools

Designs often handle happy paths well while leaking data on errors. A consumer-decrypted payload can end up in an exception that an error handler serializes into a new DLQ message—leaving ciphertext in the main queue yet plaintext in the DLQ.

| Component | Rule in profile |
|---|---|
| Outbox before publish | Store only protected envelopes; no business JSON in debug fields |
| Retry to same recipient | Keep envelope or create a new one per protocol; never drop encryption to ease retries |
| Dead-letter/quarantine | Keep protected content intact; error metadata strictly allowlisted |
| Replay console | Orchestration rights do not imply plaintext decrypt/export rights |
| Connectors to other systems | Approved targets and datasets; never forward opened payloads arbitrarily |
| Traces/logs/alerts | Required IDs and error categories; no bodies, DEKs, credentials, or plaintext dumps |
| Messaging infrastructure backups | Protect envelopes and restore rights; no auxiliary decrypted debug copies |

Each copy requires dedicated retention, read access, export paths, and deletion mechanisms. Do not assume DLQ rights match main-queue rights if they reside in different accounts/regions. Inventory management tools, tracing agents, service-mesh captures, replay scripts, and human-created support records.

Changing transport metadata need not alter protected envelopes. When routing/context sits in AAD or origin proofs, never edit it directly to replay to another recipient. Changing purpose/recipient requires an authorized action and re-protection per protocol, audited back to the source.

Never re-execute expired messages merely because an operator clicked replay. Replay rights must limit scope, volume, environment, and allowed side effects. Production data must never move to development with broader key permissions to "see what broke". If plaintext inspection is genuinely needed, it requires dedicated authorization and procedures, never a default console mode.

Error observability should classify schema errors, unsupported versions/profiles, invalid identity/scope, unwrap unavailability, cryptographic verification failures, and business errors. Responses to callers should avoid internal details that turn the consumer into a key- or content-probing oracle; authorized operators can inspect needed error codes/correlations over controlled channels.

## 10. Key lifecycle, permission revocation, and recovery

Distinguish keys protecting new messages from capability to decrypt existing messages. When rotating KEKs or changing profiles, backlogs/DLQs/backups may still reference older key versions. Deleting old keys too early makes data unprocessable; retaining all old permissions and keys indefinitely expands exposure.

A plan must specify cryptoperiod/usage limits, new key versions, producer cutover timing, allowed decryption key sets, maximum retention/replay, and retirement of old keys. Changing KEK/wrapping can differ from re-encrypting payloads; rewrap or re-encrypt mechanisms must be supported by the implementation/profile and verified.

The illustrative profile retains queue/DLQ messages for up to seven days per approved data class, while normal business processing expires after 24 hours. The two bounds serve distinct purposes. If backups or investigation archives carry different horizons, decryption-capability retention and usage permissions must be decided separately rather than inferred solely from main-queue retention.

Revoking consumer rights must account for credentials, policy caches, DEK caches, and already-opened plaintext. A profile may target permission changes taking effect at new read/decrypt gates within at most 60 seconds after commit at the authority source, under a published fixture. Achieving that requires corresponding synchronization/cache/identity mechanisms; it is not an automatic guarantee of KMS.

After revocation takes effect, grant no new plaintext to the revoked identity/scope. Bytes previously received by a recipient cannot be "unsent" via an ACL change. KMS denies do not erase cached plaintext DEKs; application mechanisms must meet committed bounds or document accepted exposure windows.

On suspected key compromise or recipient takeover, isolate affected identities/rights, stop using affected keys/profiles for new messages per plan, and assess potentially exposed data. Rotation does not restore confidentiality for ciphertext an attacker already copied alongside decryption capability.

Backup restores must verify keys, policies, and identities alike. Never grant broad permissions to a restore environment just to read all messages. Re-apply processing deadlines, current permissions, and replay protection before creating side effects; successfully decrypting a backlog does not authorize executing the entire backlog.

If the key service temporarily fails, producers must not publish plaintext and consumers must not bypass crypto. Bound retries/waits with still-protected envelopes, holding pending/quarantined state per contract. Quotas, timeouts, and alerts must keep a KMS outage from becoming unbounded retries or backlogs.

## 11. Illustrative processing flow without plaintext fallback

The pseudocode below expresses the contract, not a wire format or crypto implementation. `seal/open` functions must come from an approved protocol/library; origin, scope, key-usage, and version checks require concrete implementations rather than existing only in function names.

```text
prepareMessage(actor, sourceSnapshot, intendedRecipient):
    requirePermissionToReadAndPublishThisData(actor, sourceSnapshot)
    recipient = resolveApprovedRecipientAndPurpose(intendedRecipient)
    payload = buildMinimalAllowedPayload(sourceSnapshot, recipient)
    enforcePlaintextSchemaAndSizeLimits(payload)

    context = buildProtectedContextFromTrustedScopeAndNewMessageIdentity()
    profile = resolveApprovedCryptoAndOriginProfile(context, recipient)
    envelope = managedProtocol.seal(payload, context, profile)
    enforceEnvelopeSchemaAndSizeLimits(envelope)

    persistOnlyProtectedEnvelopeInIntegrationOutbox(envelope)
    publishOverRequiredAuthenticatedTransport(envelope)
    # If seal, persistence, or publish fails, maintain committed state.
    # Never publish plaintext payload as an alternate path.

consumeMessage(workloadIdentity, transportContext, envelope):
    enforceUntrustedInputBoundsAndEnvelopeAllowlist(envelope)
    expectedScope = resolveAllowedScopeFromTrustedWorkloadAndSubscription()
    rejectUnapprovedKeyReferencesAndProfiles(envelope, expectedScope)
    verifyOriginAccordingToApprovedProfile(envelope, expectedScope)
    requireCurrentDecryptAuthority(workloadIdentity, expectedScope)

    plaintext = managedProtocol.openAndVerifyBeforeRelease(
        envelope, expectedScope)
    try:
        requirePayloadSchemaAndProtectedContextConsistency(plaintext, envelope)
        requireMessageWithinAuthenticatedProcessingWindow(envelope, plaintext)
        requireBusinessAuthorityForThisProducerAndAction(plaintext, expectedScope)
        applyBusinessEffectWithVerifiedIdentityAndDeduplication()
        acknowledgeAccordingToDeliveryContract()
    finally:
        releasePlaintextAndKeyMaterialUnderTheLibraryRuntimeContract()
```

Business-event durability and integration outboxes require their own transaction contract. If a business change occurred yet publish outcome is unknown, use durable identifiers/snapshots for reconciliation and retry. Never rebuild a message from a mutated source record while reusing the old message ID/version; confidentiality does not replace event-integrity requirements.

Consumers must ensure `open` never releases unverified plaintext to business parsers, loggers, or downstream systems. For small-message profiles, bounded buffering until verification completes can be used. If streaming is required, use a protocol supporting per-unit authentication with clear semantics rather than assuming bytes returned before the final tag check are safe to use.

Successful decryption grants no authority to execute a command from an out-of-scope producer. After cryptographic steps, still check action type, target, tenant, and business state. An encrypted message from an over-privileged workload can still be an unauthorized command.

Releasing plaintext/keys in pseudocode means honoring practical library/runtime capabilities: minimizing copies, closing scopes, and using supported memory-handling primitives. Never treat clearing a reference as proof all copies were zeroized. Debug dumps and crash reports remain data in scope for control.

## 12. Minimizing metadata and stating what remains unhidden

Payload encryption typically still reveals who communicates with whom to some degree, sizes, timings, counts, topic/queue names, or parts of routing headers. For sensitive messages, metadata alone can disclose academic status or user cohorts even with zero grades in the body.

| Data considered for message | Illustrative decision |
|---|---|
| Grades, email, record-edit reason | Only inside protected payload and only when recipient needs it |
| Learner name in topic/partition key | Disallowed; pick routing keys free of personal content and control linkability |
| Access tokens or signed download URLs | Keep out of headers/AAD/logs; prefer references with access checks at retrieval |
| Random/opaque message ID | Allowed as needed while still controlling correlation and retention |
| Event name revealing private conditions | Evaluate whether public routing is needed or move into payload/coarser categories |
| `keyReference` and recipient | Minimal info required by protocol; no embedded personal names or secrets |

Hashing an email from a predictable domain does not turn it into harmless metadata. Base64 hides nothing either. When pseudonyms or routing handles are needed, specify the mechanism, linkage scope, and mapping permissions; never call opaque identifiers completely anonymous data.

The profile does not promise hiding full traffic patterns from network observers or brokers. If the threat model requires reducing length/frequency leakage, evaluate a padding/batching policy or suitable protocol with measured bounds and costs. Padding does not automatically conceal recipient identities, schedules, or all traffic characteristics.

Identical ciphertext resent on retry can be correlated as the same message. Using a new DEK/nonce per profile for re-encryption does not automatically hide correlation IDs or job schedules. Specifications must state what metadata remains observable rather than listing algorithms alone.

Minimize before encrypting: a consumer needing only to know an update happened so it can call an authorized API does not necessarily need the entire learner record in the event. However, references also need appropriate permissions, expiration, and consistency. Never replace secret payloads with a public URL pointing to the same plaintext.

## 13. Linking risks to measurable requirements

| ID | Risk |
|---|---|
| R-MSG-01 | Observer reads content/credentials on an unprotected transport hop |
| R-MSG-02 | Broker/operator/intermediary reads payloads outside authorized set |
| R-MSG-03 | Consumer or key resolver decrypts wrong tenant/recipient/scope |
| R-MSG-04 | Retry/DLQ/logs/backups create unintended plaintext copies |
| R-MSG-05 | Misconfigured nonce, profile, AAD, or tag verification breaks cryptographic properties |
| R-MSG-06 | Old permissions/keys or legacy paths keep granting plaintext after revocation/migration |
| R-MSG-07 | KMS/crypto failures trigger plaintext fallback, oracles, or resource exhaustion |
| R-MSG-08 | Metadata and forwarding leak data despite encrypted payloads |

| ID | Illustrative requirement | Risks | Acceptance evidence |
|---|---|---|---|
| MC-01 | Maintain inventory of hops, decryption points, recipients, and copies; every plaintext point has an authorization basis | R-MSG-01, R-MSG-02 | Flow diagram and data-visibility permission matrix |
| MC-02 | Sensitive profile protects payload prior to integration outbox; brokers/connectors lack unwrap authority for academic payloads | R-MSG-02, R-MSG-04 | Inspect outbox/queues as operational identity and verify key grants |
| MC-03 | Profile hops use TLS 1.3, endpoint verification, no trust-all/plaintext fallback | R-MSG-01 | Certificate/identity tests and per-hop inspection |
| MC-04 | Payloads use approved AEAD/library/profile; nonce/key usage and tag lengths meet profile across scaling/restarts | R-MSG-05 | Configs, usage bounds, test vectors, and key/nonce lifecycle tests |
| MC-05 | Context-deciding fields are protected and matched against authoritative scope; AAD holds no secrets | R-MSG-03, R-MSG-05, R-MSG-08 | Tamper tenant/recipient/schema/context and inspect metadata |
| MC-06 | Consumers accept only cataloged key references/profiles; never call arbitrary key URLs/domains from messages | R-MSG-03, R-MSG-07 | Out-of-scope key ID tests and outbound resolver traffic checks |
| MC-07 | Origin verified per profile; plaintext released only after required checks | R-MSG-02, R-MSG-05 | Forged origin / bad tag tests confirming zero plaintext/side effects |
| MC-08 | Retry/DLQ/replay retain protected payloads; replay rights do not implicitly include plaintext export | R-MSG-04 | Fault injection in consumers, DLQs, and operational tools |
| MC-09 | Producers/consumers never bypass crypto on KMS/library failures; retries have clear timeouts, quotas, and states | R-MSG-07 | Wrap/unwrap/seal/open fault injection measuring backlog/resources |
| MC-10 | Plaintext cap 64 KiB, envelope cap 128 KiB, and structural limits per schema; overload never enables plaintext mode | R-MSG-07 | Boundary-size and hostile-input tests |
| MC-11 | Processing window 24 hours, queue/DLQ retention seven days; replay/restore re-apply permissions and deadlines | R-MSG-04, R-MSG-06 | Clock-controlled tests and restore drills |
| MC-12 | Permission changes take effect at new read/decrypt gates within at most 60 seconds per published fixture and commit source | R-MSG-03, R-MSG-06 | Cache, credential, and key-authority tests before/after cutoff |
| MC-13 | Rotation/migration defines allowed key/version sets and cutoff times; never silently drop unreadable backlogs | R-MSG-06 | Version-transition drills across queues/DLQs/backups |
| MC-14 | Logs/traces/errors/metrics hold only approved metadata, no payloads/DEKs/tokens; routing minimizes data | R-MSG-04, R-MSG-08 | Canary checks and inspection across inventoried observability points |
| MC-15 | Business authorization, replay protection, and forwarding checked separately after cryptographic verification | R-MSG-03, R-MSG-08 | Valid ciphertext with wrong action/scope or replayed |

A core requirement specification may be written as below. This is a requirements document, not production crypto configuration:

```yaml
id: MC-02
scope: sensitive_academic_event_pipeline
risk_refs: [R-MSG-02, R-MSG-04]
allowed_plaintext_parties:
  - authorized_academic_producer_within_its_source_scope
  - authorized_academic_consumer_within_its_recipient_scope
required_behavior:
  - protect_payload_before_persistence_in_integration_outbox
  - preserve_payload_protection_across_broker_retry_dlq_and_replay
  - deny_broker_and_routing_operator_identities_payload_unwrap_authority
  - release_plaintext_only_after_required_origin_context_and_aead_checks
  - emit_only_approved_nonsecret_diagnostic_metadata
on_crypto_or_key_failure:
  - do_not_publish_or_forward_plaintext
  - do_not_execute_unverified_message_content
  - retain_protected_pending_or_quarantined_state_under_the_delivery_contract
acceptance:
  - queue_outbox_and_dlq_inspection_by_operator_role_exposes_no_plaintext_payload
  - operator_role_cannot_gain_plaintext_through_the_documented_key_apis
  - malformed_or_tampered_envelopes_produce_no_business_side_effect
verification:
  - inspect_all_declared_message_copies_and_observability_paths
  - exercise_real_workload_and_operator_identity_policies_in_test_environment
  - document_endpoint_compromise_and_metadata_visibility_as_model_boundaries
owner: academic_integration_team
```

Fixtures must document library/profile versions, identity/key policies, topology, observed copies, canary data, load limits, and permission-change timestamps. "No canary string found" helps detect leaks at inspected points, yet does not prove algorithm strength or the absence of uninventoried copies. Combine inspection with configurations, test vectors, and boundary reviews.

## 14. Test matrix from transport to incident operations

Tests use synthetic data and dedicated identities in authorized environments. Observe plaintext exposure, key access, and side effects—not merely whether messages reach consumers. The cases below form a requirement-verification plan, not claims already executed on a live system.

| Case | Stimulus | Outcome to prove |
|---|---|---|
| T01 — Happy path | Producer/recipient match scope and profile | Consumer receives expected data post-verification; intermediate copies remain protected |
| T02 — TLS wrong identity | Endpoint/certificate outside trust policy, expired, or mismatched | Connection fails; no trust-all or plaintext fallback |
| T03 — Missed hop | Connectors/proxies/replication and admin APIs in diagram | Every hop meets profile; TLS termination points documented |
| T04 — Broker operator | Inspect outbox/queue and attempt unwrap with operator role | Cannot read payload and lacks unauthorized decryption capability |
| T05 — Wrong-scope consumer | Different tenant/domain/recipient identity | Receives no new out-of-scope plaintext; no self-granted permissions from headers |
| T06 — Key reference | Uncataloged key handle or arbitrary URL | Rejected; consumer never acts as broad-privilege resolver/decrypt oracle |
| T07 — Tampered ciphertext/tag | Flip bytes, truncate tag, or mix parts from another envelope | Verification fails; no plaintext logged or side effects created |
| T08 — Tampered context | Alter protected domain, recipient, schema, or message ID | Not processed as valid message under new context |
| T09 — Nonce/key lifecycle | Scale/restart, retries, and faults in key/nonce source | Meets profile uniqueness/usage strategy; never encrypts new payload with reused pair |
| T10 — Envelope retry | Republish identical envelope after lost ACK | No new encryption call with bad nonce; deduplicated side effects per contract |
| T11 — Mutated content | Retry builder reads updated snapshot while keeping old message ID | Does not pair new content with old evidence/ID out of profile |
| T12 — Forged origin | Validly routed message with missing/invalid origin proof | Broker connection not treated as proof of original producer |
| T13 — Valid crypto, wrong command | Producer/scope unauthorized for that action or target | Business authorization still blocks |
| T14 — Version/downgrade | Unknown profile, shortened tag, legacy plaintext mode | Never enables weaker branch or plaintext parser |
| T15 — Limits | Plaintext/envelope over ceiling, duplicate fields, or excessive depth | Bounded rejection; no unbounded expensive parsing |
| T16 — Sender KMS failure | Wrap/key-gen/seal failure | Never writes/publishes replacement plaintext |
| T17 — Receiver KMS failure | Unwrap/open timeout or authority failure | No bypass; pending/quarantined and retried within budget |
| T18 — Unverified plaintext | Library emits intermediate output prior to final verification | Business parsers/logs/downstream never receive unverified output |
| T19 — Consumer exception | Error after decryption and error handler routes to DLQ | DLQ holds no plaintext payload from exception/context |
| T20 — Replay console | Operator switches recipient, exports body, or replays old message | Scope, permissions, and protected context cannot be bypassed |
| T21 — Processing expiry | Before, at, and after authenticated processing deadline | Not executed past deadline merely because it still decrypts |
| T22 — Revocation | Revoke at source with credential/policy/DEK caches present | New gate blocks within committed 60-second limit |
| T23 — Rotation | New key for producer while backlog/DLQ holds old key | Processes permitted set properly; does not silently lose readability |
| T24 — Restore | Restore queue/backup with altered permissions or deadlines | Policy re-applied; restored messages not blindly executed |
| T25 — Observability | Logs/traces/dumps/alerts on success and failure | No payloads, raw keys, tokens, or non-allowlisted data leaked |
| T26 — Metadata | Topics, routing keys, AAD, metric labels | Free of out-of-policy secrets/PII; exposed traffic metadata documented |
| T27 — Forwarding/reference | Consumer sends notifications or object references elsewhere | Only allowed data/recipients; never swapped for public plaintext URLs |
| T28 — Incident and load | KMS outage under high load followed by backlog recovery | Bounded quotas/retries; no plaintext fallback or global permission widening for speed |

Testing nonces is not merely running a small batch and seeing no duplicates. Evaluate the implementation's mechanism, key scope, usage bounds, and restart/multi-producer scenarios. Test vectors verify cryptographic interoperability; fault and config tests verify how the application uses that mechanism. One successful encrypt/decrypt round-trip does not prove tamper resistance or correct authorization.

Authorization tests must use real producer, broker-operator, support, consumer, and key-admin identities within test scope. Never mock `isAllowed()` returning false and conclude production IAM/KMS is separated. Likewise, run inspections against real fixture brokers/outboxes/DLQs through configured logging pipelines.

An end-to-end drill can emit a synthetic canary message, fail the consumer after opening the payload, route to DLQ, rotate keys, revoke one consumer, then restore and perform controlled replay. Reconcile every copy and log, unwrap permissions, gate cutover timing, and side-effect counts. Cases lacking sufficient observation must be recorded as evidence limitations rather than marked compliant.

Evidence includes application/profile/library versions, topology, policies/identities, timestamps, verified message IDs, inspection sites, and before/after fault-injection results. Never include real plaintext, raw DEKs, or credentials in test records to prove confidentiality.

## 15. Maintaining requirements across the development lifecycle

At the requirements phase, identify assets, recipients, and intermediaries forbidden from reading contents. Document plaintext points, remaining visible metadata, and threat-model limits. Business teams decide what data truly needs sending; security and platform teams specify profiles, key permissions, and evidence.

During design, choose encryption/decryption points, protocols/libraries, and permissions per copy. During implementation, inspect serializers, outboxes, error handlers, tracing, SDKs, key caches, and migrations. A new debug utility or connector can introduce an unmapped plaintext point even when core encryption remains untouched.

When adding recipients or changing tenant scopes, brokers/providers, libraries/profiles, KMS, retention, replay, or restore environments, re-evaluate boundaries and verification cases. Maintain rotation/revocation readiness and drill before incidents occur; never leave backlog protection reliant on a key/identity with no lifecycle plan.

Signs of incomplete specifications include "uses TLS" without termination points; "encrypted queue" where operators still read bodies; "uses AEAD" lacking context/key/nonce policy; "internal DLQ" lacking permissions and retention; or "rotating keys revokes data" ignoring caches and already-delivered copies. Supplement each statement with scope, conditions, failure behavior, and evidence sources.

Message confidentiality achieves its objective when contents open only at authorized endpoints, intermediate copies maintain proper protection, and error/recovery paths introduce no out-of-contract plaintext exceptions. That assurance must be verified alongside authorization, integrity, and data lifecycle across the entire communication chain.

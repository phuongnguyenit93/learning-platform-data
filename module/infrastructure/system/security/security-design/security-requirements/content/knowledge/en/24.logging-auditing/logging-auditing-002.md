# Authentication success

## 1. Why record authentication success?

A system carefully logs failed logins but does not log successful logins. When an account is used unexpectedly, the investigation team knows there were many attempts, but cannot determine when the system accepted the identity, which authentication flow completed, or which session was created afterward.

**Authentication success** is an event indicating that the system has accepted an identity under a defined authentication contract. It is a security event requiring clear semantics, not just a "login OK" log line.

Recording successes links authentication activity to session establishment, account state changes, and subsequent actions. It also supports detecting anomalous successes, reconciling processing paths, and verifying authentication policy enforcement.

In the Logging and Auditing chapter, the goal is to turn that need into measurable requirements: logging at the right time, for the right subject, with enough correlation information, without carrying secrets, and with mechanisms to detect when events fail to reach storage.

After this lesson, learners will be able to:

- Precisely define the conditions for emitting an authentication success event.
- Distinguish authentication, authorization, session establishment, and token issuance.
- Design event schemas and trust boundaries for each field.
- Specify durability, retries, deduplication, and audit protection.
- Write test cases linking business state with audit evidence.

## 2. Defining "success" at a specific boundary

### 2.1. Do not treat an intermediate step as the final outcome

In a login flow requiring a password and OTP, a correct password completes only one step. If the OTP has not been verified or the account is no longer permitted to authenticate, the final success event for the entire flow must not be emitted.

An illustrative contract for a multi-tenant application:

> The `AUTHENTICATION_SUCCEEDED` event is emitted when the application has completed all mandatory verification steps, accepted the principal from a trusted source, applied relevant authentication conditions, and completed the state transition to ACCEPTED for a specific authentication ID.

Mandatory steps depend on the chosen flow and policy. Do not assume every flow requires OTP, or that any use of two mechanisms provides the same assurance level.

If the system needs visibility into individual steps, use a separate event type, such as `AUTHENTICATION_STEP_VERIFIED`. That type must not be counted as an authentication completion.

### 2.2. Choosing a state checkpoint so event semantics stay consistent

A reference model might be:

```text
Start a server-managed attempt
  -> verify credentials and mandatory factors
  -> produce a result eligible to accept the identity
  -> complete the ACCEPTED state transition
     and record the event via the agreed durable mechanism
  -> create session or issue token in its own flow
  -> send response to client
```

In this model, password matching is not the final event emission point. The event represents the ACCEPTED state transition at the application.

Another system may choose to record a narrower fact, such as a verifier confirming a specific piece of evidence. In that case, the event name and description must reflect that narrower scope. Do not use the same name for both "password valid" and "entire flow accepted."

### 2.3. Outcomes that must be distinguished

| Outcome | What can it prove? | What does it not automatically prove? |
|---|---|---|
| One factor verified | One step in the ceremony succeeded | The entire flow completed |
| Authentication accepted | Application accepted the identity per contract | The subject holds all business permissions |
| Session established | Session state was created per contract | The client definitely received and used the session |
| Token issued | Token was issued per the service's definition | The user is currently present or received the token |
| Authorization allowed | An action is permitted within a specific scope | A new authentication just occurred |
| HTTP 200 | A response has a protocol-level success status | The identity was successfully authenticated |

A user may authenticate successfully yet be denied a report export due to missing permissions. Audit logs must reveal those two facts rather than collapsing them into a "login failed" result.

If session creation fails after authentication is ACCEPTED, do not rewrite history as "never authenticated successfully." Emit a session-creation-failed event per contract and link it via the authentication ID. The client may only receive a message that login did not complete, but internal truth must still be described accurately.

## 3. Scope across different authentication flows

### 3.1. Login, step-up, and re-authentication

A user may log in and later perform step-up authentication to change sensitive information. The two ceremonies serve different purposes and should have separate authentication IDs, linked to relevant context if needed.

Do not count step-up as a new login session if it only elevates the assurance level of an existing session. The schema needs a `flow` or equivalent field to distinguish them.

Success of a ceremony also does not mean all subsequent actions are permitted. Authorization and revocation/expiration conditions must still be enforced separately.

### 3.2. Federated login

An identity provider reporting success does not mean the application has accepted the user. The application must still verify protocol messages, bind to the initiated flow, map the correct subject, and check account conditions per policy.

Only upon completing the application's acceptance boundary should the application's success event be recorded. If receiving a callback or external evidence needs to be logged, that is a separate observation type.

External identifiers require appropriate namespaces or mapping relationships. Do not assume the same subject string from two different issuers represents the same account. The audit subject field should come from the trusted mapping result, not directly from callback parameters.

### 3.3. Token refresh and per-request token checks

A successful token refresh does not prove the user just entered credentials or re-authenticated. Similarly, verifying a token on an already logged-in request is not necessarily a new login ceremony completion.

If recording these activities, assign separate event types and purposes. Do not inflate login counts based on API request volume simply because middleware checks tokens on every request.

Conversely, if a service authenticates a workload at a dedicated boundary, clearly document that the subject is a workload, which mechanism was checked, and which context establishment the success event represents. Do not label every machine subject as a user.

## 4. Risks the event must help control

| ID | Situation | Consequence for audit and information security |
|---|---|---|
| R-AUTH-01 | Logging success immediately when password is valid, before MFA | Records falsely assert the flow completed |
| R-AUTH-02 | Taking subject or tenant from unverified input | Attributing events to the wrong user or tenant |
| R-AUTH-03 | Losing events after accepting authentication | Unable to reconcile activities actually accepted |
| R-AUTH-04 | Retries generating new event IDs for the same event | Double-counting and distorting investigation timelines |
| R-AUTH-05 | Logging full credentials, tokens, or assertions | Audit store becomes a credential leakage source |
| R-AUTH-06 | Every component logging the same "login success" type | Cannot distinguish authoritative events from duplicate observations |
| R-AUTH-07 | Users reading events from other tenants | Exposing access history and activity relationships |
| R-AUTH-08 | Using ingestion time as authentication time | Corrupting analysis order when pipeline lags or replays |

A successful event does not prove an activity was legitimate according to the account owner's intent. Someone else may be using compromised credentials. The value of an audit lies in accurately recording what the system accepted and supporting investigation with authorized context.

## 5. Event schema: sufficient for correlation, minimal sensitive data

### 5.1. Core field groups

| Group | Illustrative fields | Meaning |
|---|---|---|
| Contract | `schemaVersion`, `eventType` | Defines event structure and semantics |
| Event identifier | `eventId` | Identifies one logical event; preserved across retransmissions |
| Authentication identifier | `authenticationId` | Links one completed identity acceptance |
| Attempt context | `attemptId`, `requestId` | Distinguishes a ceremony from individual requests within the flow |
| Subject | `subjectRef`, subject type if needed | Points to the verified principal |
| Scope | `tenantRef` if the flow is tenant-scoped | Enables tenant separation and scoped access control |
| Mechanism | `flow`, `methods` | Describes the flow and methods actually used |
| Policy | `policyRevision`, assurance profile if needed | Indicates which acceptance conditions were applied |
| Time | `acceptedAt` or contract event timestamp | Timestamp recorded by producer for the ACCEPTED state transition |
| Source | `sourceService`, `deploymentRevision` | Correlates emitting component and deployment configuration |

This list is a sample, not a requirement to collect every field in every system. Each field needs a purpose, trusted source, and retention condition.

### 5.2. Example composite event

```json
{
  "schemaVersion": 1,
  "eventType": "AUTHENTICATION_SUCCEEDED",
  "eventId": "15c6bc53-c1b5-4be1-b874-94cd7e064b8a",
  "sourceService": "identity-service",
  "deploymentRevision": "candidate-build-18",
  "authentication": {
    "authenticationId": "a411263d-bbf2-4b11-a31d-b94553fc9930",
    "attemptId": "86b2f1ee-140b-47ee-9ad5-bc39dd3124e2",
    "requestId": "e605c9f0-f2f4-49f7-b0e2-d9c0c1f93eef",
    "subjectRef": "40fe7514-01a2-4fc5-9834-47ccca70347b",
    "tenantRef": "7a0821ae-100e-46d4-8d75-d1f9293607bd",
    "flow": "LOGIN",
    "methods": ["PASSWORD", "OTP"],
    "policyRevision": "authn-policy-r7",
    "acceptedAt": "2026-11-27T03:15:00Z"
  }
}
```

All values are illustrative data. No passwords, OTPs, tokens, or session cookies appear in the event.

A list of methods does not automatically produce a universal assurance level across all products. If recording an assurance level, obtain the policy evaluation result of the system, including credential origin and applied conditions. Do not rely on a client-sent flag to assert the user performed MFA.

### 5.3. Do not use authorization-granting identifiers as correlation IDs

`eventId`, `authenticationId`, and `attemptId` should be secret-free identifiers managed by a trusted component. Knowing these IDs must not automatically grant access to audits or sessions.

If linking a session is needed, use a non-authenticating `sessionRef` for auditing instead of a real cookie or token. Do not assume hashing a raw session token yields a safe identifier; sensitivity, linkability, and retention purpose must still be evaluated.

An attempt ID identifies a server-managed flow, not a session credential. A request ID for one request differs from an attempt ID for a multi-request ceremony. A retransmission is also not necessarily the same authentication; rules for identifying logical events must rely on flow state, not solely a client-supplied header.

## 6. Trust boundaries of subject and context

### 6.1. Subject derived from authentication result

Do not use the initially entered username as evidence of the accepted principal. Usernames may differ in normalization, aliases, or linked accounts; users may even attempt to inject confusing strings into input.

The subject field should come from the authentication result or trusted ACCEPTED record. Tenant must also be the scope verified by the flow, not an arbitrary header value.

If a flow has no tenant, the schema must state that clearly. Do not fill in a global default tenant merely to populate a field, as that corrupts both traceability and audit read permissions.

### 6.2. Source address and device are context, not identity

Network addresses, user agents, or device information may aid investigation, but require an appropriate purpose and level of detail. Not every system needs to retain full IPs or entire user-agent strings.

If using reverse-proxy information, trusted configuration is required to separate proxy-managed headers from caller-supplied headers. Do not assume the first element of a header chain is the true address.

Shared IPs, NAT, VPNs, or device changes can affect interpretation. A new address does not automatically prove account takeover; a familiar address also does not prove the operator is the account owner.

If recording inferred context such as network region or client type, store its meaning and provenance. Do not elevate an inference into an authenticated fact.

### 6.3. Assisted login, support, and impersonation

A support staff member accessing under a user's identity should not produce records making history look as if the user just entered credentials.

Distinguish the initiating subject, effective subject, and functional authorization basis. These activities may need separate event types linked to the initiator's authentication. Do not use a single `subjectRef` field to obscure the distinction.

## 7. Data excluded from success events

Categories to exclude from routine audits include:

- Passwords, OTP codes, and account recovery secrets.
- Access tokens, refresh tokens, session cookies, or authenticating raw session IDs.
- Full assertions, authentication proofs, or identity provider responses without an appropriate purpose and data controls.
- Authorization headers, cookie headers, connection strings, and configuration objects containing secrets.
- Entire requests or principal objects merely because a serializer can convert them to JSON.
- Claims, profiles, or personal data unnecessary for the agreed audit purpose.

Code like the following is not sufficiently safe:

```java
logger.info("Authentication success: {}", authenticationObject);
```

An object's `toString()` or serializer may change across library updates, configurations, or newly added fields. Use a dedicated allowlisted event schema rather than relying on the current object happening not to print credentials.

Structured logging also does not automatically remove sensitive data. It only makes field control clearer when value provenance and serializers are actually managed.

For fields from untrusted sources, enforce size limits, contract normalization, and format-appropriate escaping. Newline sequences or control characters must not turn a value into a forged event. Search and export interfaces must also render data as data without executing logged content.

## 8. Java example: constructing an event from an accepted state

This example uses Java 17+ syntax for a multi-tenant flow. It only builds an allowlisted DTO; identity verification, transactions, and event delivery are separate architectural parts.

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class AuthenticationAudit {
    private AuthenticationAudit() {}

    public enum Flow {
        LOGIN,
        STEP_UP,
        SERVICE_AUTH
    }

    public enum Method {
        PASSWORD,
        OTP,
        PASSKEY,
        FEDERATED_ASSERTION,
        CLIENT_CERTIFICATE
    }

    public enum EventType {
        AUTHENTICATION_SUCCEEDED
    }

    public record AcceptedAuthentication(
        UUID authenticationId,
        UUID attemptId,
        UUID requestId,
        UUID subjectRef,
        UUID tenantRef,
        Flow flow,
        List<Method> methods,
        String policyRevision,
        Instant acceptedAt
    ) {
        public AcceptedAuthentication {
            Objects.requireNonNull(authenticationId);
            Objects.requireNonNull(attemptId);
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(subjectRef);
            Objects.requireNonNull(tenantRef);
            Objects.requireNonNull(flow);
            methods = List.copyOf(methods);
            if (methods.isEmpty()) {
                throw new IllegalArgumentException("METHODS_REQUIRED");
            }
            Objects.requireNonNull(policyRevision);
            if (policyRevision.isBlank()) {
                throw new IllegalArgumentException("POLICY_REQUIRED");
            }
            Objects.requireNonNull(acceptedAt);
        }
    }

    public record SuccessEvent(
        int schemaVersion,
        EventType eventType,
        UUID eventId,
        AcceptedAuthentication authentication
    ) {}

    public static SuccessEvent create(
        UUID eventId,
        AcceptedAuthentication accepted
    ) {
        return new SuccessEvent(
            1,
            EventType.AUTHENTICATION_SUCCEEDED,
            Objects.requireNonNull(eventId),
            Objects.requireNonNull(accepted)
        );
    }
}
```

Significant decisions in the example:

- Event fields do not accept passwords, tokens, raw requests, or exceptions.
- Subject and tenant have dedicated identifiers rather than being taken from display login strings.
- The method list is copied into an unmodifiable list to prevent mutation via the input reference.
- `eventId` is passed in from the event record, not regenerated on each exporter retry.
- `acceptedAt` is preserved from the original state transition; retry time is not used as authentication time.

Record names do not automatically prove data was verified. `AcceptedAuthentication` must be constructed by a trusted component and used within the agreed state transition model, not deserialized directly from client JSON.

When using transactions, the DTO may be built during preparation, but the event should be considered emitted only once the state transition and associated durable recording complete. Do not emit events externally before commit and let consumers treat a rolled-back state as success.

The example requires a tenant for the illustrative scenario. Tenantless flows require an appropriate separate contract rather than inventing a dummy tenant to satisfy the constructor.

Source metadata such as service and deployment revision can be added by a trusted producer or envelope. Do not let clients self-declare event source, version, or assurance level.

## 9. Durable recording, outbox, and pipeline failure behavior

### 9.1. "Logger called" does not mean "audit stored"

A logging call may only place data into an in-memory buffer. Process termination before flush, exporter timeouts, or collector schema rejections can all lose events.

Requirements must define the confirmation milestone: enqueued in-process, written to local durable storage, accepted by the collector, or present in the reconcilable audit store. These milestones are not equivalent.

If a project requires durable auditing before granting session usability, an in-memory-only mechanism is insufficient. If auditing for a flow is best-effort, that must also be explicitly documented alongside its risks and data-loss detection mechanisms.

### 9.2. An approach with transactions and an outbox

In a model with durable authentication state, the ACCEPTED record and outbox event can be written within the same local transaction:

```text
Complete mandatory verifications
  -> transaction:
       write AuthenticationRecord = ACCEPTED
       write OutboxEvent with fixed eventId
     commit
  -> worker reads outbox and sends to audit pipeline
  -> consumer records and deduplicates per contract
```

This binds the committed state transition to an event pending delivery. It does not automatically create a transaction spanning every IdP, session store, and remote collector.

If there is no suitable state store for this transaction, the project must choose another mechanism and clearly describe gaps where events may be lost. Do not simply add the word "outbox" to a design and ignore actual atomicity scope.

### 9.3. When durable storage is unavailable

If durable auditing is a mandatory condition of the state transition or session issuance, do not silently drop the event and proceed as if the condition were met. Dependent actions must follow the flow's fail-closed policy.

If the collector is down while a durable outbox still satisfies acceptance conditions, the flow may proceed within defined backlog and policy limits. When capacity, time limits, or durability can no longer be guaranteed, enforce explicit behavior rather than consuming unbounded memory or falling back to logging raw data to console.

Do not use raw tokens or full requests as fallback data when schemas or exporters fail. Error events from the pipeline itself must also be data-minimized and avoid unbounded self-logging loops.

## 10. Retries, duplicates, ordering, and timing

### 10.1. Distinguishing one logical event from multiple deliveries

One accepted authentication can result in multiple transmissions of the same event due to retries. Preserve the `eventId` across deliveries of the same logical event.

Consumers must enforce appropriate deduplication rules, such as by event source and event ID pair within the agreed identifier scope. Deduplication state retention must fit retry and replay windows, not an arbitrary few seconds.

Do not generate a new event ID per send or use timestamps as unique keys. Nor should all authentications by the same person within a timeframe be merged into one event; they may be independent ceremonies.

Retries do not automatically guarantee system-wide "exactly once." Distinguish delivery attempts, logical events, and final consumer processing outcomes.

### 10.2. Do not let multiple layers act as authoritative sources

Gateway, identity service, and application may all observe a flow. Designate an authoritative source for each authentication boundary the schema represents.

Other observations may be logged under distinct types and linked via the authentication ID under the trust model. Do not let three services emit three indistinguishable "login success" events and rely on queries to guess whether they represent one attempt or three.

### 10.3. Keeping original time and ingestion time separate

`acceptedAt` or the event timestamp is preserved from the source. The collector may add `ingestedAt` to represent receipt time. Replaying hours later must not shift authentication time to replay time.

Clocks across producers can skew and pipelines can deliver out of order. Monitor time quality, timestamp origin, and use identifiers and state relationships for causal analysis. Do not merely sort by timestamp and conclusively assert which event caused which.

If strict ordering within a flow is required, specify a sequence or version managed by the state source. That is a distinct property to enforce; it does not arise automatically from UTC formatting.

## 11. Protecting audit integrity and privacy

### 11.1. Who may emit and who may modify?

The collector must authenticate emitting sources and restrict permissions by service or event type. Users must not be able to send JSON directly to the collector to forge authentication history for another account.

Producers should have write permissions scoped as needed, without default permissions to modify or delete stored history. Collector administration, search, export, and retention management permissions should be separated appropriately for the organization.

If tamper detection is required, specify the mechanism and threat model: who could alter data, which evidence detects tampering, and who holds verification capability. Append-only storage or integrity techniques support specific properties; they do not prove the producer recorded truthful facts.

### 11.2. Audits contain human behavior data

Login history can reveal active hours, tenant relationships, devices, and inferred locations. Pseudonymous identifiers may still link back to a person in the system.

Finalize purpose, authorized readers, retention limits, and granularity. If only a client category or network region is needed for a confirmed purpose, do not collect full profiles or device histories by default.

Audit lookup APIs must also enforce tenant and role controls. Knowing an event ID is not enough to read an event; having admin privileges in one tenant does not permit viewing another tenant's history.

### 11.3. Exports, backups, and recovery

Exports, indexes, analytics stores, and backups all receive real data. Retention policies and access rights must accompany copies in proportion to scope.

When restoring or replaying, preserve original identifiers and timestamps; do not turn historical records into new authentications. Also avoid restoring expired data back into a broadly searchable index without reapplying relevant policies.

## 12. Verifiable security requirements set

The following IDs are specification templates for a project, not verification results of an implementation.

| ID | Requirement | Evidence |
|---|---|---|
| AS-01 | Define events to emit only at the agreed authentication acceptance point for each flow | State diagrams and intermediate-step cases |
| AS-02 | Subject, tenant, methods, and policy come from trusted results, not arbitrary client assertions | Field source mapping and context spoofing tests |
| AS-03 | Every accepted authentication in scope has one reconcilable logical event | Reconciliation of ACCEPTED records against events and outbox |
| AS-04 | Events have managed schemas, stable IDs, and immutable source timestamps across retries | Schema, retry, and replay tests |
| AS-05 | No credentials, tokens, cookies, raw proofs, or out-of-purpose personal data logged | Canary fixtures and per-sink inspection |
| AS-06 | Authentication recording separated from session, token issuance, and authorization | Session-failure, permission-denial, and refresh cases |
| AS-07 | Mandatory durability levels and failure behaviors defined per flow | Fault injection on outbox, collector, and capacity |
| AS-08 | Consumers handle duplicate deliveries per contract without counting retries as logins | Retransmitting same event ID and independent ceremonies |
| AS-09 | Emitting sources authenticated; write, read, and export permissions properly scoped | Spoofed source, cross-tenant, and unauthorized role cases |
| AS-10 | Backlogs, rejected events, and reconciliation gaps have secret-free observability signals | Fault injection and aggregated alerts |
| AS-11 | Retention, copies, and recovery preserve semantics and access permissions of audit data | Export, restore, and replay drills |
| AS-12 | Acceptance evidence tied to specific build, schema, config, and flow list | Results record and coverage boundaries |

### 12.1. Detailed specification for a password and OTP flow

```text
Scope:
  LOGIN flow of the multi-tenant application on the candidate build.

Emission point:
  ACCEPTED state transition after all mandatory checks.

Required content:
  Event ID, authentication ID, verified subject and tenant,
  flow, actual methods, policy revision, original timestamp, and source.

Prohibited content:
  Passwords, OTPs, tokens, cookies, and raw authentication requests/responses.

Durability:
  ACCEPTED state and outbox event committed in the same transaction
  within the selected storage model.

Delivery:
  Retries preserve event ID and original timestamp.
  Consumers deduplicate per the agreed contract.

Pass criteria:
  State reconciles with logical events.
  Mandatory failure cases actually triggered.
  Zero canary secrets in listed prohibited sinks.
```

This is an architectural choice for the illustrative scenario. Do not apply local-transaction requirements verbatim to a system lacking those storage components without re-analysis.

## 13. Designing tests by state and data path

### 13.1. Illustrative test matrix

| Case | Trigger condition | Pass condition |
|---|---|---|
| TC-AS-01 | Valid password and OTP, other conditions met | One ACCEPTED authentication and one schema-valid logical event |
| TC-AS-02 | Valid password but incomplete or wrong OTP | No final ceremony success event |
| TC-AS-03 | Valid proof but account not accepted per policy | Do not mark success merely because credential was verified |
| TC-AS-04 | Tampered subject or tenant in request/header | Event uses real subject from trusted source, not spoofed values |
| TC-AS-05 | IdP reports success but application rejects callback | No application success event created |
| TC-AS-06 | Authentication ACCEPTED then session creation fails | History preserves both outcomes without equating success to active session |
| TC-AS-07 | Consumer receives the same event multiple times | Keeps one logical event per dedup contract; login count does not increase |
| TC-AS-08 | Two independent ceremonies by the same subject | Two distinct logical events, not mistakenly merged by username |
| TC-AS-09 | Collector unavailable, then recovers | Behavior follows durability policy; retries keep original ID and timestamp |
| TC-AS-10 | Transaction writing ACCEPTED or outbox fails | No success event emitted for rolled-back state |
| TC-AS-11 | Canaries in credentials, tokens, and upstream objects | No canaries in prohibited logs, exporters, collectors, or exports |
| TC-AS-12 | Input with newlines, oversized fields, or JSON-like content | No forged events or breaches of agreed schema and limits |
| TC-AS-13 | Token refresh or API request using existing token | Not counted as a new LOGIN ceremony outside definition |
| TC-AS-14 | Unauthorized role or different tenant reads audit | Receives no events outside permission scope |
| TC-AS-15 | Replaying or restoring old records | Preserves ID, timestamp, and event meaning; not treated as new auth |
| TC-AS-16 | Pipeline lag, schema errors, or backlog exceeding fixture threshold | Status and signals match contract; data not silently dropped |

### 13.2. Oracles go beyond finding a "success" line

For a completed login case, verify at least:

1. Mandatory factors and conditions were actually executed.
2. ACCEPTED transition belongs to the right authentication and subject.
3. Event ID plus durable record or required confirmation level exist.
4. Schema and provenance of every critical field are valid.
5. Delivery outcomes within the agreed observation window.
6. Duplicate handling, secret exclusion, and read permissions across relevant outputs.

Do not use real credentials to test anti-leakage. Canaries must carry zero real access rights and be placed in explicit fixture locations.

If exporters have latency or sampling, ensure configuration and evidence confirm the test case traversed the observation point. For flows requiring full auditing, arbitrary sampling cannot substitute for recording each mandatory event.

Not finding a secret in the central store immediately does not prove it was not sent. Know which export paths ran, which sinks are in scope, and that the observation window satisfies the contract.

### 13.3. Completeness reconciliation

Simply counting audit lines does not tell how many authentications lacked events, as line counts may include retries and duplicates.

In models with durable ACCEPTED state, reconcile by authentication ID against outbox and consumer logical events. Separate pending-delivery, schema-rejected, delivered, and missing-receipt states.

If the architecture lacks a matching state store for reconciliation, describe how completeness is assessed and its limits. Do not claim "100% complete" merely because the exporter reported zero errors over a period.

## 14. Operations, anomaly detection, and requirement traceability

### 14.1. Observing both events and pipeline

Operational signals may include backlog age, retry counts, schema rejections, ingest latency, and reconciliation gaps. Set thresholds per project needs; do not treat fixture values as universal benchmarks.

Metrics should have a controlled label set, such as flow or pipeline error group. Do not use subject IDs, event IDs, or tokens as per-time-series labels.

In an appropriately authorized analysis layer, success events can be correlated with prior failures, method changes, or related sessions. An anomalous outcome is a signal for review under the threat model, not definitive proof of account takeover.

Automated responses like requiring re-authentication or revoking sessions need separate policies and verification. Presence of a success event does not authorize arbitrary consumers to lock accounts.

### 14.2. Illustrative traceability chain

```text
R-AUTH-01: valid password mistakenly logged as completed login
  -> AS-01, AS-02, AS-06
  -> state machine with ACCEPTED point after mandatory checks
  -> TC-AS-01, TC-AS-02, TC-AS-03, TC-AS-05
  -> state record, logical event, and policy configuration
  -> conclusion within scope of tested build, flows, and fixtures
```

For event-loss risks, the traceability chain must include transaction, outbox, collector, and reconciliation. For secret-leakage risks, trace data paths to every sink and export.

An acceptance record needs schema version, build, policy revision, flow catalog, pipeline config, executed cases, and unobserved parts. Report PASS only within evidenced scope; do not fold untested latency, access control, or platform gaps into a passing result.

## 15. Mistakes that strip events of value

| Mistake | Consequence | Remediation |
|---|---|---|
| Logging success before sufficient factors | False claims about ceremony outcome | Fix a clear semantic ACCEPTED point |
| Using HTTP 200 as evidence | Confuses presentation page with auth outcome | Observe domain state and events |
| Taking username, tenant, or MFA flag from client | Audit attributes wrong subject or assurance | Use trusted results and verified mappings |
| Logging raw principal or authentication objects | May emit tokens, credentials, and profiles | Use a dedicated allowlisted DTO |
| Generating new event ID on each retry | Double-counting and hard reconciliation | Preserve logical event identifier |
| Calling in-memory logs durable audit | Data loss on process failure | Specify confirmation level and storage path |
| Every service logs the same success type | Cannot identify authoritative source | Separate boundaries and observation types |
| Recording retry time as login time | Corrupts history and correlation | Keep original time; separate ingest time |
| Using session token for correlation | Audit store holds credential material | Use independent non-authenticating reference |
| Conflating authn success with business rights | Misinterprets user as authorized for everything | Record and enforce authorization separately |
| Checking only record existence | Misses wrong subject, duplicates, and secrets | Reconcile state, schema, content, and access |

## 16. Specification exercise for a multi-tenant login system

An application supports passwords with OTP and federated login. Some actions require step-up. The backend creates sessions in a separate store, sends logs via an agent, and lets tenant admins view login history. Currently, code logs "success" after a valid password, the agent may retry, and the admin screen counts every log line as one login.

Build a specification covering:

1. Definitions of Authentication success for LOGIN, STEP_UP, and federated flows.
2. State diagram and points where emitting final success events is prohibited.
3. Field schema, trusted sources, and purpose of each identifier.
4. Rules distinguishing authentication, session, token refresh, and authorization.
5. Policy prohibiting passwords, OTPs, tokens, cookies, and raw assertions.
6. Mandatory durability levels and behavior when session store, outbox, or collector fails.
7. Rules for event IDs, deduplication, replay, and original timestamps.
8. Tenant-scoped history read controls and export permissions.
9. Test matrix for valid flows, missing OTP, invalid callbacks, retries, and canary leaks.
10. Reconciliation of accepted authentications against logical events, plus evidence limits.

The documentation should enable others to determine which identity the system accepted, under what conditions, at which boundary, and where evidence is stored or missing, while authentication secrets remain outside audit events.

# Token issuance

## 1. Auditing token issuance to understand granted permissions

**Token issuance** is the process by which an authoritative component issues a token after conditions of the corresponding flow are satisfied. In IAM, this is the transition point from verifying identity, client, and permissions to issuing an artifact a recipient can use for a defined purpose.

Token issuance auditing must help answer:

- Which component issued the token and based on which flow?
- Which client received the token, and on behalf of which subject?
- Which resource or recipient is the token intended for, and what permission scope does it carry?
- Which policy, session, or grant relationship formed the basis of the decision?
- Was the process denied, errored, or successfully issued?
- How do subsequent issuances, renewals, revocations, and usages relate?

The goal is not to store the token so it can be replayed. The goal is to store evidence of the issuance decision and granted scope without turning the log store into an authentication credential source.

A successful token issuance event also does not prove the token was received by the client, used, or accepted by the resource server. Those belong to other stages of the access flow.

## 2. Distinguishing token types and their meanings

| Type | General purpose | Audit details to distinguish |
| --- | --- | --- |
| Access token | Evidence for accessing APIs or resources per authorization model | Client, subject, intended resource/audience, permissions or scopes, lifetime |
| ID token | Convey authentication outcome to client in OIDC flows | Receiving client, authenticated subject, authentication context and time per valid proof |
| Refresh token | Allow client to request new tokens per grant conditions | Client, grant or family reference, lifecycle, and rotation state |
| Internal or system-specific token | Serve a purpose defined by the organization | Type, scope, issuer, and audience per specific policy |

Do not lump all types into a single "login succeeded" event. A workload can receive an access token without an interactive user. One logged-in session can produce many token issuances. One issuance call can return multiple token types.

Access tokens and ID tokens are not interchangeable simply because both are signed strings. Audits must preserve exact types and purposes so investigators do not misunderstand the granted permissions or evidence.

Tokens can be self-contained or opaque values requiring lookup. Audit design must not depend on decoding the token string to read all contents; the issuer already possesses the trustworthy metadata needed for the event.

## 3. Subjects that must be recorded

### 3.1. Issuer and issuing service

The issuer identifies the issuing authority in the trust model. Beyond issuer, events may need service, environment, and corresponding tenant or policy scope.

A token issued in a test environment should not be merged with production tokens merely because of identical client names. When multiple identity sources participate, identifiers must be interpreted within the right source's namespace.

### 3.2. Client receiving the token

The client is the application or workload participating in the issuance flow. Record the client identifier established through the flow's valid mechanism, along with relevant verification status if needed.

Do not assume every client authenticates identically. A public client and a client capable of protecting credentials have different models. Audits must describe what was actually checked, rather than always attaching a "client authenticated with secret" flag.

In failed requests, a caller-declared client ID may be unverified. If stored, represent it as declared information, not an authenticated client identity.

### 3.3. Subject represented by the token

For user-delegated access, the token may involve both user and client. For machine access, the subject may be the workload itself. Do not populate a fake user ID just to make all events share the same shape.

For delegation or token exchange, preserve the relationship of original subject, executing client or workload, and granted scope per the system's supported model. This helps detect a service's broad permissions being used to execute requests beyond the initiator's rights.

Subject info must come from verified context. Do not record a client-sent name as a verified identity or link two accounts solely due to matching email.

## 4. What stages does token issuance go through?

A general flow might include:

```text
Receive token issuance request
          |
          v
Identify flow, client, and input evidence
          |
          v
Verify evidence, grant, status, and policy
          |
          +------ Not met --------> Denied
          |
          v
Determine subject, audience, permissions, and granted lifetime
          |
          v
Complete issuance per system mechanism
          |
          v
Return response to client
          |
          v
Client uses token at resource
```

Define accurately at which milestone the success event is logged. For instance, "issuance completed" may mean the issuing component created the token and finished mandatory issuance state; it does not definitely mean the client persisted the response.

States commonly needing distinction are request received, denied, processing error, issuance completed, and outcome undetermined. Do not log success when starting to sign the token or upon merely receiving a syntactically valid request.

Lost responses after issuance may cause clients to retry. Do not assume two requests equal one issuance, nor assume every retry created a new token; rely on operation identifiers and actual outcomes at the issuer.

Event names, states, and schemas in this article are internal examples, not mandatory formats of any protocol.

## 5. Necessary metadata for an issuance event

| Group | Illustrative fields | Purpose |
| --- | --- | --- |
| Identification | Event ID, schema version, issuance operation ID | Identify event, operation, and handle duplicates |
| Source | Issuer, service, environment | Identify authoritative recording component |
| Timestamps | Issuance time, recording time, log ingestion time | Reconstruct chain and evaluate latency |
| Client | Client ID, client type, or applied verification method | Know recipient and flow context |
| Subject | Principal ID, identity source, subject type | Distinguish users and workloads |
| Scope | Tenant, resource or audience, granted permissions | Understand capabilities token is permitted to carry |
| Flow | Issuance or grant type per system | Distinguish initial issuance, refresh, and variants |
| Outcome | Success, denial, error, and controlled reason code | Explain decision and detect behavior |
| Evidence | Policy ID/version, grant reference, audit session reference | Trace basis without storing secrets |
| Lifecycle | Token type, lifetime, revocation or family reference if any | Link subsequent issuances, revocation, and verification |

Distinguish **requested scope** from **actually granted scope**. If a client requests many permissions yet policy grants only a subset, audits must show the actual grant outcome. Storing requests must also bound length and filter unnecessary data.

OAuth scopes carry meaning per API and system policy. Do not infer a scope is global admin authority, nor conclude it suffices for all business conditions on individual records.

Granted audience or resource must bind to the corresponding namespace. A grant for service A does not prove permission to access service B. Similarly, a role in tenant alpha does not automatically hold validity in tenant beta.

If recording authentication context, distinguish when the user actually authenticated from when the token was issued. Issuing a token via refresh does not by itself prove the user just re-performed MFA.

## 6. Example of a success event without tokens

```json
{
  "schemaVersion": 1,
  "eventId": "audit-event-5101",
  "eventType": "token.issuance.completed",
  "occurredAt": "2030-01-01T09:00:00Z",
  "source": {
    "issuerId": "workforce-issuer",
    "service": "authorization-service",
    "environment": "production"
  },
  "operation": {
    "id": "issuance-7101",
    "flow": "AUTHORIZATION_CODE"
  },
  "client": {
    "id": "reporting-web",
    "validationPolicy": "reporting-web-token-endpoint"
  },
  "subject": {
    "type": "user",
    "principalId": "principal-1042",
    "identitySource": "corporate-identity"
  },
  "authorization": {
    "tenantId": "alpha",
    "resourceId": "reporting-api",
    "grantedScopes": ["reports.read"],
    "grantRef": "audit-grant-2201",
    "policyVersion": 8
  },
  "issuedArtifacts": [
    {
      "type": "ACCESS_TOKEN",
      "auditRef": "audit-token-6101",
      "expiresAt": "2030-01-01T09:10:00Z"
    }
  ],
  "result": {
    "outcome": "SUCCEEDED",
    "reasonCode": "ISSUANCE_COMPLETED"
  },
  "correlationId": "request-9101"
}
```

IDs, scopes, timestamps, and lifetimes above are illustrative; they are not universal configuration values for all systems. The event lists only access token because the example describes only that artifact, not implying every flow issues only one token type.

`auditRef` is a tracing reference with no access-granting capability. It is not a partially masked access token. If the system can link this reference to usage or revocation events, that mapping must be protected.

In one issuance producing multiple artifacts, a summary event with a list as above or child events sharing an operation ID can be used. Either way, avoid counting three artifacts as three user logins.

Signing key info, if needed for investigation, can be logged as the key identifier chosen by the issuer. Do not log private keys or treat an unverified key identifier in input data as trustworthy metadata of the issued token.

## 7. Auditing denied requests and processing errors

Reasons may include invalid evidence, client not permitted to use the flow, expired grant, ungranted scope, inactive account, or out-of-tenant-scope request.

Use controlled reason codes with clear meaning for operators. Do not put raw token values, authorization codes, passwords, or assertion contents into error messages merely for easy debugging.

A denial event might record:

```text
eventType: token.issuance.denied
operationId: issuance-7102
claimedClientId: reporting-web
clientIdentityVerified: false
outcome: DENIED
reasonCode: CLIENT_VALIDATION_FAILED
subject: unestablished
```

This example does not assert `reporting-web` was actually the sender, as client identity was not verified. Lumping all bad requests bearing a client's name into verified behavior metrics for that client can produce false conclusions.

Infrastructure errors must also be separated from policy denials. For example, an unresponsive permission store differs from a verified subject lacking permission. Each case needs appropriate outcomes and system handling.

Details for internal investigation need not be returned verbatim to the client. Protocol responses and audit events can differ in granularity, yet must both accurately describe the outcome and avoid leaking secrets.

## 8. Values that must not be put into logs

Do not log values usable to obtain or exercise access:

- Verbatim access tokens, refresh tokens, and ID tokens.
- Authorization codes, client secrets, or sensitive assertions.
- Authorization headers, session cookies, passwords, and OTPs.
- Signing keys, secret keys, or credential recovery data.
- Full token endpoint requests/responses if containing the above values.

A JWT having readable content does not mean it is safe to log. Signed, unexpired tokens remain access credentials; internal claims can also contain sensitive identity data.

Do not merely mask a few characters and assume data is safe. Use allowlisted metadata and purpose-built audit references. If deriving fingerprints or identifiers from tokens for correlation, evaluate reversibility, collisions, usage scope, and data protection; it must not become an artifact exchangeable for a real token.

From ID tokens or access tokens, do not copy all claims into logs. Record only necessary fields established by the issuer, with appropriate access controls and retention.

Filtering must cover the application, gateway, HTTP client, tracing, error messages, and request trackers. A safe audit event still fails to protect the system if an underlying debug layer logs the full issuance response.

## 9. Linking initial issuance, refresh, and revocation

A sequence might unfold as:

```text
Grant established or approved
                  |
                  v
Initial token issuance
                  |
                  v
Usages and permission evaluations at resources
                  |
                  v
Refresh request -> subsequent token issuance if still eligible
                  |
                  v
Grant / session / token revoked or expired
```

Grant references, operation IDs, audit session references, and token audit references help connect stages. Do not use the refresh token itself as a correlation key in the log store.

If the system rotates refresh tokens, events must accurately describe replacement and link the family or grant per the actual model. Detecting reuse of an invalidated credential can hold investigative value, yet requires understanding concurrent retries and legitimate client behavior before concluding.

Denying refresh does not by itself prove prior access tokens were blocked at all resource servers. Revocation events, state at enforcement points, and token usage logs must be checked separately if protective requirements demand it.

Similarly, issuing a new token does not automatically extend all old permissions. Audits should reflect the actual permission set, scope, and lifetime evaluated and granted at that issuance.

## 10. Durability, ordering, and consistency of evidence

Design must avoid two wrong outcomes: logging success when issuance did not complete, and issuing while completely losing related evidence.

For flows with durable state, such as persisting grants or rotating refresh tokens, state updates can be tied to an audit/outbox record in the same transaction if architecture supports it. When shipping events to a central system, handle retries and monitor backlogs.

A self-contained token issuance design that does not persist issuance transactions still needs to define how to ensure required auditing. One cannot assume merely calling a logger after signing a token yields durable evidence or atomicity with network responses.

Define distinct milestones: issuance completed, event persisted at source, dispatched, ingested at log store, and responded to client. Receipt at the central log store also does not prove the client received the token; the two paths can have different outcomes.

For deduplication, distinguish:

- One event delivered multiple times: retain the same event ID and do not count as new issuances.
- One request creating a genuinely new issuance: carries corresponding operation or artifact references.
- One issuance producing multiple artifacts: link them within the same operation.

Issuance time and collection time can differ. Manage clocks, store explicit timezones, and use operation links to reconstruct timelines; do not infer causal order solely from close timestamps across two sources.

When auditing is unavailable, issuer behavior must be designed according to security requirements and operational capability: durable buffering, throttling, deferring, or denying within appropriate scope. Do not silently drop all evidence while claiming the audit pipeline is complete.

## 11. Analyzing and detecting behavior needing review

Patterns warranting investigation include:

- A client suddenly receives tokens for resources or tenants outside known operational profiles.
- Granted permission set expands following a client configuration or policy edit.
- Multiple denials due to invalid scope or bad proof, followed by a successful issuance through another flow.
- Workload receives tokens on behalf of users in situations mismatched with its assigned function.
- Subsequent issuance appears after account disabling or grant revocation events, exceeding designed latency.
- Issuer remains active while the log store stops receiving corresponding events.

High token traffic is not an attack by itself: workloads and apps have varying renewal cycles, retries, and load patterns. Evaluate by client, flow type, resource scope, and operational state.

An issuance event alone is also insufficient to conclude data was read or exported. Determining actual impact requires joining with API logs, authorization decisions, and corresponding business outcomes.

## 12. Protecting the log store and end-to-end verification

Token issuance metadata can reveal user, client, tenant, and resource relationships. Log write, read, export, and delete permissions must be restricted. One tenant should not read another tenant's audits merely because they share a platform.

Separate issuance operations from the ability to arbitrarily modify trails when governance establishes that boundary. Tamper-resistance mechanisms, storage, and retention periods must align with investigative goals and applicable requirements, not "keep as much as possible".

Verification scenarios:

| Scenario | What must be confirmed |
| --- | --- |
| Access token issued successfully | Accurately records issuer, client, subject, scope, and actual lifetime |
| Single operation issues multiple token types | Artifacts distinguished and linked to exact operation |
| Refresh creates new access token | Not mislogged as new MFA or interactive login |
| Client claims valid name but verification fails | Verified identity not falsely attributed to sender |
| Granted scope narrower than requested scope | Audit reflects actual granted permissions |
| Token intended for one resource or tenant | Not analyzed as global authority |
| Token issuance response lost | Does not assert client received it; retries recognized accurately |
| Event redelivered | Not counted as multiple issuances |
| Token endpoint returns error with sensitive internal data | No secret leakage via exceptions, tracing, or auto-logs |
| Central log store disrupted | Status, recovery, and visibility into missing/delayed data exist |
| Grant revoked while issued access tokens remain | Distinguishes subsequent issuance outcome from resource-side effectiveness |
| Two issuers have subjects with identical ID strings | Preserves right namespace and identity source |

Token issuance auditing is useful when it accurately describes granted permissions and issuance grounds while keeping token secrets out of the log store. Only by linking issuance events with usage, renewal, and revocation can the full access lifecycle in IAM be evaluated.

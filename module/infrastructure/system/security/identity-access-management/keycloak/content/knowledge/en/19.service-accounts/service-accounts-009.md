# Auditing and Tracing Service Account Activity

A service account allows a workload to authenticate without an interactive user login. When a data import process, CI/CD system, or background service uses this identity, operators need to answer: which identity requested a token, from where, what operations it performed, and who modified its permissions beforehand.

In this lesson, we build an audit trail for the `batch-importer` client in the `platform-prod` realm. The client represents a data import process calling `catalog-api`. The principles apply across languages, operating systems, and deployment platforms, independent of application frameworks.

After completing this lesson, you will be able to distinguish evidence layers, choose identifier fields, correlate Keycloak events with API logs, detect anomalous behavior, and define the limits of investigative conclusions.

## 1. Three Questions Require Three Layers of Evidence

A successfully issued access token does not prove a business operation happened. Conversely, an API receiving a valid token does not mean Keycloak just received a new request: the workload can reuse a token for several minutes.

| Question | Primary Evidence Source | Example |
|---|---|---|
| Did the client succeed or fail in requesting a token? | Authentication events in Keycloak | Token issued via `client_credentials`; client credentials rejected |
| Who changed configuration, credentials, or permissions? | Keycloak admin events and deployment history | Credential rotated, role mapping edited, client scope modified |
| Which resources did the identity call and with what outcome? | Gateway, resource server, and business audit logs | Called `POST /imports`, denied delete permission, completed an import batch |

Workload and platform logs are also needed to know which instance, deployment version, schedule run, pod, or host executed the call. Keycloak typically knows only the authenticated identity and connection metadata it receives.

```mermaid
sequenceDiagram
    participant W as batch-importer workload
    participant K as Keycloak
    participant A as catalog-api
    participant L as Central log store
    W->>K: Request access token via client_credentials
    K-->>W: Access token
    K->>L: Token issuance / auth error event
    W->>A: Call API with token and trace context
    A->>A: Verify token and authorization
    A-->>W: Processing outcome
    A->>L: Access log and business audit
    W->>L: Job, instance, trace, and task result
```

If `catalog-api` verifies JWT signatures locally, Keycloak is not involved in each API call. Therefore, Keycloak's event list alone cannot reconstruct every data read or modification.

## 2. Understanding Service Account Events Properly

### 2.1. Do Not Search Only for User Login Events

In Keycloak 26.2.5's `client_credentials` flow, the success event type is `CLIENT_LOGIN`. When this flow records an error, the corresponding type is `CLIENT_LOGIN_ERROR`. Cross-check your running Keycloak version and run a verification request to confirm exact structure; do not filter solely on `LOGIN` and conclude a service account has been inactive. The basis for these event names is [Keycloak 26.2.5's client credentials flow](https://github.com/keycloak/keycloak/blob/26.2.5/services/src/main/java/org/keycloak/protocol/oidc/grants/ClientCredentialsGrantType.java).

`CLIENT_LOGIN` is an identity server trail. It does not by itself represent a browser login session or a user business action.

For early-failing requests, Keycloak may not yet have resolved the service-account user. In that case `userId` may be missing. Do not require all error records to carry both `clientId` and `userId` to be included in investigations: failures from unknown clients or misspelled client names are signals worth retaining.

### 2.2. Session Lists Are Not Activity Logs

By default, service account usage does not maintain a user session like an interactive login. Depending on configuration, sessions and refresh tokens may behave differently. Do not use the Sessions page or a `sessionId` field as a mandatory condition for identifying service account activity. The [service accounts guide](https://www.keycloak.org/docs/26.2.5/server_admin/index.html#_service_accounts) describes the default behavior of this flow.

An empty Sessions table does not prove a client is not requesting tokens. A series of API calls sharing one token also does not generate additional token issuance events for every request.

## 3. Choosing Identifiers to Avoid Misattribution

Display names help humans read quickly, yet investigations need both stable identifiers and environment context.

| Field | Meaning and Usage |
|---|---|
| Environment, cluster, log source | Distinguishes production, staging, and individual Keycloak or API clusters |
| Issuer, realm | Defines identity namespace; identical client names in two realms are two distinct identities |
| Keycloak `clientId` | OAuth client name, e.g. `batch-importer`; used to search token issuance events |
| Client internal ID | Configuration object identifier; often appears in admin resource paths |
| Service-account user ID | User identifier bound to client; may appear in event `userId` and token `sub` under common configs |
| `sub` in verified token | Subject authenticated by resource server; store alongside issuer and identity mapping policy |
| `azp` or client claim per token contract | Supplements calling application identity; do not assume all token types share the same claims |
| `jti`, if present | Token identifier; useful when tracking one token used across multiple requests |
| Trace ID, request ID, job ID | Tracks one distributed call chain, one HTTP handling pass, or one job run |

Common pitfalls:

- Using the client's internal ID to filter event fields that contain the `clientId` name.
- Using `preferred_username`, such as `service-account-batch-importer`, as a unique key across all systems.
- Equating `aud` with the calling client. Audience indicates where the token was issued to be used; it does not replace caller identity.
- Assuming `sub` always equals the internal user ID even when mappers or subject-overriding mechanisms are used.
- Seeing the same IP address and concluding it is the same workload. Multiple instances may traverse shared NAT or proxies.

Maintain a historical mapping across environment, issuer, realm, `clientId`, internal client ID, service-account user ID, and operational owner. If a client is deleted and recreated with the same name, old and new IDs must be distinguished on the timeline.

Claims become identity evidence only after the resource server validates the token: signature or appropriate verification mechanism, issuer, expected audience, and validity window. Base64-decoding a JWT payload performs none of those steps.

## 4. Enabling Collection Before an Investigation Is Needed

### 4.1. Storing Events in the Realm

In the realm's Events configuration, enable saving user events and select types relevant to service accounts, including client login successes and failures. Set retention appropriate for short-term lookup and database load. Tab names and UI locations may vary by version.

Also enable saving admin events if configuration changes need auditing. Separately assess the option to include representations: action representations may contain sensitive data or broader config details than monitoring needs.

Saving events in Keycloak's store and forwarding events via an event listener are two separate collection paths. Enabling one does not guarantee the other is active. Available capabilities are described in [Keycloak's auditing guide](https://www.keycloak.org/docs/26.2.5/server_admin/index.html#configuring-auditing-to-track-events).

### 4.2. Shipping Events to the Log System

The `jboss-logging` listener can write events to server logs for forwarding to a central store. Under the default settings described in Keycloak documentation, success events use level `DEBUG`, while errors use `WARN`. If logs are collected only from `INFO` upward, you may see failures while missing all successful token issuances. Check the level of the `org.keycloak.events` category, the listener level, and filters on every log handler or agent. The [Logging Event Listener documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/events/login.adoc) explains these levels.

Enable verbose levels only for the necessary category and time window. Logging full request bodies or enabling broad debug logging can leak credentials into logs and increase operational cost.

HTTP access logs are a supplementary source showing requests reaching the token endpoint and HTTP status codes; they do not replace semantic authentication events. Similarly, Keycloak logs cover HTTP traffic to Keycloak only, not traffic to every protected API. See [logging and HTTP access logging configuration](https://www.keycloak.org/server/logging).

### 4.3. Verifying Each Log Pipeline Path

In a test environment, use a dedicated client to generate one successful token request, one credential failure, and one reversible non-sensitive role change. Confirm each record appears at its expected destination with the right realm, client, and timestamp.

Successfully saving configuration only confirms the admin action. It does not confirm the collection pipeline received, parsed, and indexed records. Never use production credentials to intentionally trigger test errors.

## 5. Normalizing Records Without Losing Evidence

The following examples are normalized schemas designed by an observability system, not guarantees of raw Keycloak JSON. Field names and values are illustrated so learners see the relationships.

### 5.1. Token Issuance Record

```json
{
  "timestamp": "2026-11-30T02:00:01.120Z",
  "ingested_at": "2026-11-30T02:00:01.640Z",
  "source": "keycloak-event",
  "environment": "production",
  "realm": "platform-prod",
  "event_type": "CLIENT_LOGIN",
  "client_id": "batch-importer",
  "service_account_user_id": "sa-user-7c12",
  "source_ip": "10.20.1.14",
  "outcome": "success"
}
```

Store event time and ingestion time separately. Differences between the two help distinguish a fresh attack spike from a backlog of old logs replayed after a collector disconnect.

For errors, retain structured error codes if provided by the source. Do not jump to conclusions that an error string proves stolen credentials: misconfigurations, deployment glitches, and attacks can emit similar signals.

### 5.2. Record at the Resource Server

```json
{
  "timestamp": "2026-11-30T02:00:02.018Z",
  "source": "application-audit",
  "environment": "production",
  "service": "catalog-api",
  "issuer": "https://identity.example.org/realms/platform-prod",
  "subject": "sa-user-7c12",
  "client_id": "batch-importer",
  "authentication_result": "accepted",
  "authorization_result": "allowed",
  "required_permission": "catalog.import",
  "route": "/imports",
  "method": "POST",
  "status": 202,
  "trace_id": "0af7651916cd43dd8448eb211c80319c",
  "request_id": "req-import-481",
  "job_id": "daily-import-2026-11-30",
  "token_jti": "token-92ac",
  "workload_instance": "import-worker-3"
}
```

A `202` response only shows the request was accepted for processing. If imports run asynchronously, follow-up audits such as `import.completed` or `import.failed`, with job ID and processed record count, are needed. Access logs alone cannot prove a business transaction completed.

Log route templates like `/imports/{id}` where possible, avoiding full URLs containing sensitive data. Authorization denial logs should record the relevant permission or policy, without copying full tokens or every role.

### 5.3. Never Log Credentials or Full Tokens

Exclude fields such as `Authorization`, `client_secret`, client assertions, and raw access/refresh tokens from logs. Apply masking across applications, proxies, collection agents, and support consoles.

If tokens must be linked without a suitable `jti`, an HMAC fingerprint keyed by the observability system can be designed. Store the key version ID for rotation. Fingerprints only correlate records computed under the same convention; they neither verify tokens nor prove who holds them. Fingerprints themselves should still have restricted access and retention.

Do not trust a `client_id` field self-reported by callers in arbitrary headers. The API must derive audit identity from the verified authentication context. External request ID or trace context headers must also be format-validated, size-bounded, and handled per trust-boundary policy.

## 6. Correlating Events with Stated Confidence

### 6.1. Illustrative Timeline

| Time UTC | Evidence | What Can Be Concluded |
|---|---|---|
| 01:58:00 | Admin event modifying role mapping of service-account user | An admin operation affected the identity; inspect actor and change details |
| 02:00:01 | `CLIENT_LOGIN` for `batch-importer` | Keycloak recorded successful token issuance |
| 02:00:02 | API accepted token with verified subject, creating import `481` | Import creation request passed authentication and authorization at API |
| 02:00:04 | Audit `import.completed`, matching job ID | Import job completed per business system evidence |

This sequence suggests a connected chain, yet proximity in time alone does not prove the role change caused the permission to be granted. Compare the exact mapping changed, permissions present in the token at that time, and applied API policy.

### 6.2. Distinguishing Three Correlation Identifiers

- **Event ID** identifies one event record at the source. It is not automatically a token ID.
- **Token ID or fingerprint** can link multiple calls using the same token. It does not automatically tie precisely to the issuance event unless the issuance source carries a verified matching field.
- **Trace ID** connects spans of one distributed handling pass. A workload may fetch a token in one trace and then use that token across hundreds of other traces.

Do not assume Keycloak automatically copies an arbitrary request ID header into all event records. Propagating, recording, and retaining trace context must be designed and tested in each component.

When a confirmed shared token key exists across two sources, correlation can be precise. When only client, realm, time, and source address are available, label the result contextual correlation with an explicit confidence level. One client with multiple instances sharing a secret still cannot reveal which instance fetched a token from client identity alone.

Where per-workload attribution is required, combine separated identities, platform-supplied instance IDs, secret manager logs, or client authentication mechanisms offering stronger differentiation. Do not expect a shared service account name to provide granularity the identity model does not create.

## 7. Searching Events via the Admin REST API

The Admin REST API supports reading events and filtering by client, event type, user, time, IP address, and pagination. Realm paths use the realm name. Cross-check parameters and behavior against your running version in the [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/#_realms_admin).

The example below uses Bash and `curl`. `AUDIT_READER_TOKEN` is provisioned beforehand through a proper administrative workflow with realm event-read permission and is never printed to the terminal. Do not grant extra admin rights to `batch-importer` itself just for investigations.

```bash
curl --fail-with-body --silent --show-error --get \
  'https://identity.example.org/admin/realms/platform-prod/events' \
  --header "Authorization: Bearer ${AUDIT_READER_TOKEN}" \
  --data-urlencode 'client=batch-importer' \
  --data-urlencode 'type=CLIENT_LOGIN' \
  --data-urlencode 'type=CLIENT_LOGIN_ERROR' \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=100'
```

Increment the offset to read subsequent pages; bound queries to the investigation time window. When polling periodically via the API, handle duplicate records, late-arriving data, and shifting result sets during pagination. Do not treat `first=100` as a durable checkpoint for a continuous event stream.

When searching for permission or credential changes, read admin events over the same timeframe:

```bash
curl --fail-with-body --silent --show-error --get \
  'https://identity.example.org/admin/realms/platform-prod/admin-events' \
  --header "Authorization: Bearer ${AUDIT_READER_TOKEN}" \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=100'
```

In admin events, separate the **actor performing the operation** from the **affected resource**. If an administrator edits a service account's permissions, the actor is the administrator; the target resource may be the service-account user or client. Filtering only where the actor is the service account will miss that change.

Conversely, if a service account is permitted to call the Admin REST API and modified a resource, the machine identity itself can be the actor of an admin event. An administrative automation account must therefore be traced in both roles: fetching tokens and performing admin operations.

Resource paths may contain internal IDs. Consult the identity mapping and examine operation, resource path, actor, timestamp, and errors; do not join solely on client display names.

## 8. Designing Context-Aware Anomaly Detection

| Signal | Hypothesis to Check | Additional Data |
|---|---|---|
| Spike in `CLIENT_LOGIN_ERROR` | Stale credential post-rotation, misconfiguration, or credential probing | Deployment schedule, connection source, error codes, secret changes |
| Sharp rise in token request rate | Cache loss, retry loop, replica scale-out, or credential abuse | Instance count, token lifetime, API errors, workload changes |
| Token issued from previously unseen source | Infrastructure migration or credential used outside expected region | NAT, proxies, egress inventory, migration schedule |
| API permission denials rise while token issuance succeeds | Token missing permissions, wrong audience, or out-of-scope calls | Auth outcomes, API policies, permissions in verified tokens |
| Role changed followed by sensitive operations | Planned change or privilege escalation | Admin actor, change ticket, business audit |
| Expected active client stops emitting events | Job halted, log pipeline broken, or collection config altered | Workload heartbeats, collectors, ingestion lag, token endpoint |

Thresholds must reflect normal workload behavior. For instance, token issuance counts depend on caching and instance count, not merely API call volume. Scaling from 2 to 20 replicas can increase legitimate token requests without a security incident.

Do not build alerts from absolute error counts alone. Combine error counts, error rates, success counts, new sources, API behavior, and permission sensitivity. For a low-activity client, one completely new source IP may deserve more scrutiny than hundreds of known errors during a test rollout.

Metrics expose trends; logs and audits support investigating individual events. Avoid placing high-cardinality values like `jti`, trace IDs, or user IDs into metric labels. Those values belong in searchable logs or traces.

## 9. Operating Reliable Audit Trails

### 9.1. Time, Proxies, and Multiple Nodes

Synchronize clocks across Keycloak, workloads, gateways, and APIs. Normalize timestamps to UTC for correlation while preserving original timezones or timestamps when evidentiary fidelity requires it.

With multi-node Keycloak, collect from all nodes and tag the emitting source. Routing requests to another node must not cause events to vanish from searchable storage. Pipelines may replay records after network failures; implement deduplication appropriate for the source data.

IP addresses are affected by reverse proxies and forwarded header settings. Trust these headers only from authorized proxies. Misconfigured trust boundaries allow callers to spoof source metadata; missing proxy configuration causes every event to show only the proxy's IP.

### 9.2. Retention and Access Control

Keycloak's internal event store serves lookup per retention settings; do not assume it is a tamper-evident long-term evidence archive. Forward long-retention records to a centralized system with separated read/write permissions and integrity protections matching organizational requirements.

Retention periods across Keycloak, central logs, traces, and business audits must be designed together. Keeping 90 days of token issuance events but only 2 days of business audits can leave an investigation a month later unable to tell which data was affected.

Monitor parse errors, dropped log volume, ingestion lag, and collector health. A quiet dashboard is meaningful only while the collection pipeline is healthy. Avoid sampling security or mandatory audit events; if sampling exists, document its scope and inferential limits.

### 9.3. Rotation Does Not Replace Investigating Issued Tokens

When potential credential exposure is discovered, rotating credentials helps block continued authentication with the old credential per active configuration. Do not assume this action immediately invalidates all already-issued access tokens at APIs verifying JWTs locally.

Determine the suspected exposure window, token issuances, token lifetimes, and API activity during that window. Further containment depends on token verification architecture and resource server policies. Investigation conclusions must clearly distinguish blocking new token issuance from blocking existing token usage.

## 10. Procedure for Investigating Suspicious Activity

Suppose `batch-importer` normally imports data only at the start of the day, yet at 11:30 UTC the API logs a catalog deletion request.

1. **Start from the API audit.** Identify route, timestamp, authentication outcome, authorization outcome, subject, issuer, token ID if available, trace, and affected resource. Distinguish a rejected attempt from a completed deletion.
2. **Identify the principal.** Cross-reference verified issuer, subject, and client claims against the service account map, including client deletion or recreation history.
3. **Locate token issuance events.** Open a window prior to the action covering token lifetime and potential clock skew. Do not search only a few seconds right before the request, as tokens can be cached.
4. **Review admin changes.** Look for modifications to credentials, roles, scopes, or related policies prior to the event. Identify the actor and justification for changes.
5. **Cross-reference workload telemetry.** Inspect traces, jobs, instances, schedules, deployment history, and platform data. Verify whether the source IP belongs to expected egress.
6. **Assess scope and preserve evidence.** Retain relevant records per organizational procedure, explicitly documenting data gaps and correlation confidence. Without a shared token key, do not claim an exact 1:1 link between an issuance event and a request solely from temporal proximity.

A sound report might conclude: "The API rejected this subject's deletion attempt; a token was issued to the client within the applicable window; which specific instance used the token could not be determined." That is a clearly bounded conclusion, far more useful than extrapolating a token issuance into proof of successful data deletion.

## 11. Expected Outcomes

A complete service account audit design must enable tracing from the identity in a verified token to API requests, business outcomes, authentication events, and related administrative changes. Correlation keys must have clear semantics, log pipelines must be tested, and sensitive data must be stripped prior to storage.

The most important limitation is attribution granularity: trails prove which machine identity was used, not which human or specific instance stood behind a shared credential. To investigate down to that level, the identity model and platform telemetry must be designed accordingly from the start.

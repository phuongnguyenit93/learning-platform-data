# X-Broker-API-Originating-Identity and Originating User Identity

A platform typically calls a service broker on behalf of a user who is creating or managing a service. Consequently, the broker must distinguish **who is connecting to the broker endpoint** from **which user initiated the action on the platform**. These two identities may differ: the direct caller is Cloud Foundry or Kubernetes, whereas the initiator is a user, service account, or identity represented by the platform.

The Open Service Broker API (OSB API) defines the `X-Broker-API-Originating-Identity` header so the platform can pass information about the user initiating the request. The broker can use this information for auditing, applying per-user policies, and associating the acting principal with asynchronous operations. The header is identifying data supplied by the platform; by itself, it does not replace request authentication and does not prove that the sender is the user named in the payload.

In the `SPRING_CLOUD_SERVICE_BROKER` module, this header must be processed at the OSB protocol boundary, converted into an internal identity context, and passed through the application service. Business components should not depend directly on raw HTTP header strings or platform-specific structures.

## 1. Distinguishing Caller and Originating Identity

When a platform calls a broker, there are typically at least two roles to identify:

| Identity | Question Answered | Typical Data Source | Purpose |
|---|---|---|---|
| Request caller | Which component is connecting and permitted to call the broker endpoint? | OSB authentication mechanisms such as client credentials, TLS, or deployment auth | Authenticate the platform, protect endpoints, and scope integration permissions |
| Originating identity | Which user or principal initiated the action on the platform? | `X-Broker-API-Originating-Identity` header forwarded by the platform | Auditing, per-user policies, and tracing delegated actions |

For example, Alice logs into Cloud Foundry and requests creation of a service instance. Cloud Foundry sends an HTTP request to the broker using the platform's integration credentials. The broker authenticates the caller as the Cloud Foundry platform; the originating identity header carries information about the user whom Cloud Foundry identifies as Alice. The broker must keep these two pieces of information separate so it can answer both "which platform did the request come from?" and "who requested this operation?".

Do not read `user_id` from `parameters`, `context`, query strings, or bodies and treat it as the originating identity. Those fields may be configuration data supplied by the caller. Originating identity must come from a channel trusted by the broker and controlled by the platform's authentication boundary.

## 2. Structure of the Header

The OSB header value has two space-separated parts:

```text
X-Broker-API-Originating-Identity: <platform> <base64-encoded-json>
```

- `<platform>` is the name of the platform emitting the identity information, such as `cloudfoundry` or `kubernetes`.
- `<base64-encoded-json>` is a Base64-encoded JSON object. The exact contents and attributes depend on the platform.

Illustrative example with a hypothetical payload:

```http
POST /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
Host: broker.example.test
X-Broker-API-Version: 2.17
X-Broker-API-Originating-Identity: cloudfoundry eyJ1c2VyX2lkIjoiYWxpY2UtMTAwIiwidXNlcm5hbWUiOiJhbGljZUBleGFtcGxlLnRlc3QifQ==
Content-Type: application/json
```

After Base64 decoding, the illustrative JSON above looks like:

```json
{
  "user_id": "alice-100",
  "username": "alice@example.test"
}
```

This is only an example payload to illustrate structure. Never assume every platform sends `user_id`, `username`, `email`, or the same schema. Adapters must understand the schema of their respective platforms and map required attributes into the internal model. If the broker supports multiple platforms, each platform may require its own decoder or mapper.

Base64 is merely a way to represent binary data as text. It does not encrypt secrets, sign payloads, or prove data authenticity. Any client capable of sending raw HTTP requests can craft an arbitrary Base64 string if the broker fails to enforce trust boundaries.

## 3. Identity Propagation Flow Through the Broker

The platform identifies the acting user, constructs the header in OSB format, and sends the request to the broker. The broker authenticates the caller first, and only then treats the header as a source of originating identity asserted by the platform. The OSB layer converts the header into an internal data type; the application service uses that context to enforce policies and record operations.

```mermaid
sequenceDiagram
    actor User as User
    participant Platform as Cloud Foundry / Kubernetes
    participant Auth as Caller Authentication
    participant OSB as OSB endpoint / handler
    participant App as Application service
    participant Store as State store / Audit
    participant Infra as Infrastructure adapter

    User->>Platform: Request service provision
    Platform->>OSB: HTTP request + Originating-Identity
    OSB->>Auth: Authenticate platform caller
    Auth-->>OSB: Valid caller
    OSB->>OSB: Decode and validate originating identity
    OSB->>App: Provision command + ActorContext
    App->>Store: Persist actor and operation
    App->>Infra: Request resource provisioning
    Infra-->>App: Result / running operation
    App->>Store: Update status and audit
    App-->>OSB: Business result
    OSB-->>Platform: OSB response
    Platform-->>User: Operation result
```

This sequence highlights an important point: caller authentication must occur independently of header parsing. If the caller is not authorized to invoke the broker, the broker must not trust the header merely because the payload decodes to valid JSON. The header may also be missing, malformed, or omitted by the platform in certain flows; the broker needs clear policies for each case.

## 4. Receiving the Header at the Spring Cloud Open Service Broker Boundary

Spring Cloud Open Service Broker provides the OSB integration layer and request models for applications to implement catalogs, service instances, and bindings. When integrating, inspect the exact framework version in use to see where the framework populates originating identity in request models and which data type represents it.

The layering principle should be:

1. **OSB adapter** receives requests via the framework, reads the originating identity provided by the framework, or parses the header at the boundary if the integration version requires the application to do so.
2. **Identity mapper** checks the platform, decodes the payload according to its schema, and transforms it into the internal model.
3. **Application service** receives `ActorContext` alongside the business command. It does not read `HttpServletRequest`, WebFlux exchanges, or raw header strings.
4. **Infrastructure adapter** receives only the data required to interact with the backend. It does not need to know how OSB headers were transmitted.

Do not write a global filter to re-parse the header if Spring Cloud Open Service Broker already exposes originating identity on the request. Parsing twice creates two sources of truth and risks inconsistent behavior across endpoints. Use a single unified conversion point at the protocol boundary.

The internal model can hold the platform and normalized attributes:

```java
public record ActorContext(
        String platform,
        String subjectId,
        String username,
        List<String> groups,
        String tenantId,
        boolean present) {
}

public record ProvisionServiceCommand(
        String instanceId,
        String serviceId,
        String planId,
        Map<String, Object> parameters,
        ActorContext actor) {
}
```

These are illustrative internal data types. `subjectId`, `username`, `groups`, and `tenantId` are populated only when the platform's schema provides those attributes and the broker has defined their semantics. Do not infer `tenantId` from a username or email. The `present` field distinguishes a request with an originating identity from one without the header; in production code you can use `Optional<ActorContext>` or an equivalent explicit representation.

Per-platform mappers can be designed using an interface:

```java
public interface OriginatingIdentityMapper {
    String platform();

    ActorContext map(JsonNode identityPayload);
}
```

A registry selects the mapper by platform token. For instance, the Cloud Foundry mapper understands only schemas sent by Cloud Foundry; the Kubernetes mapper understands only Kubernetes schemas. If the platform is not in the allowlist, the broker must apply its configured policy instead of interpreting the payload with an arbitrary mapper.

## 5. Safe Data Parsing and Validation

Header parsing must be treated as handling input across a network boundary. A Base64 string decoding into JSON does not mean its content is trustworthy. Before converting into an `ActorContext`, validate structure and platform policy.

Processing steps typically include:

1. Check whether the header is present and apply policy for missing headers.
2. Enforce header length limits before decoding to avoid unnecessary memory consumption.
3. Split the platform token and Base64 portion per the header format; reject values missing either part or containing invalid delimiters.
4. Verify the platform is in the list of platforms trusted and supported by the broker.
5. Decode Base64 using an appropriate decoder, handle invalid input errors, and enforce post-decode payload size limits.
6. Parse JSON, require the root to be an object, and validate the platform-specific schema.
7. Normalize required attributes, discard unused data, and construct `ActorContext`.

The parser example below illustrates splitting the two parts and decoding. It does not replace per-platform mappers or caller authentication:

```java
public record DecodedOriginatingIdentity(
        String platform,
        JsonNode payload) {
}

public final class OriginatingIdentityHeaderParser {
    private static final int MAX_HEADER_LENGTH = 12_000;
    private static final int MAX_PAYLOAD_BYTES = 8_192;

    private final ObjectMapper objectMapper;
    private final Set<String> supportedPlatforms;

    public OriginatingIdentityHeaderParser(
            ObjectMapper objectMapper,
            Set<String> supportedPlatforms) {
        this.objectMapper = objectMapper;
        this.supportedPlatforms = Set.copyOf(supportedPlatforms);
    }

    public Optional<DecodedOriginatingIdentity> parse(String header) {
        if (header == null || header.isBlank()) {
            return Optional.empty();
        }
        if (header.length() > MAX_HEADER_LENGTH) {
            throw new IllegalArgumentException("Originating identity header is too large");
        }

        String[] parts = header.trim().split("\\s+", 2);
        if (parts.length != 2 || parts[1].isBlank()) {
            throw new IllegalArgumentException("Invalid originating identity format");
        }

        String platform = parts[0];
        if (!supportedPlatforms.contains(platform)) {
            throw new IllegalArgumentException("Unsupported originating identity platform");
        }

        try {
            byte[] decoded = Base64.getDecoder().decode(parts[1]);
            if (decoded.length > MAX_PAYLOAD_BYTES) {
                throw new IllegalArgumentException("Originating identity payload is too large");
            }

            JsonNode payload = objectMapper.readTree(decoded);
            if (payload == null || !payload.isObject()) {
                throw new IllegalArgumentException("Originating identity must be a JSON object");
            }
            return Optional.of(new DecodedOriginatingIdentity(platform, payload));
        } catch (IllegalArgumentException ex) {
            throw ex;
        } catch (IOException ex) {
            throw new IllegalArgumentException("Invalid originating identity JSON", ex);
        }
    }
}
```

To compile this snippet, add the corresponding imports from Jackson and Java `Base64`, `Optional`, `Set`, and `IOException`. Size limits are illustrative values; systems must choose thresholds aligned with contracts and deployment infrastructure. After parsing, the mapper must still validate data types, required fields, and platform-specific rules. Never pass the entire `JsonNode` down into the domain simply because parsing succeeded.

## 6. Trust Boundary: The Header Is Not Proof of Authentication

This is the single most critical security consideration when using originating identity. The header has no built-in cryptographic signature. If a broker accepts direct requests from untrusted clients and honors client-supplied headers, a client can impersonate another user by crafting an arbitrary Base64 payload.

A secure design must guarantee:

- The broker authenticates the caller via the configured OSB endpoint security mechanism. Only after caller authentication succeeds is the header used according to trust policy.
- Trusted platforms or gateways must strip headers sent directly by external clients and set the originating identity value from an authenticated login session.
- Transport between the platform and broker must be protected, typically via TLS; use mTLS or client authentication where appropriate for the deployment model.
- If the broker can be reached via multiple gateways, explicitly define which gateways are allowed to assert originating identity and block paths bypassing trusted gateways.
- The platform token must be checked against an allowlist and integration configuration. Never allow a payload to self-declare an arbitrary platform and invoke a corresponding mapper.
- Never treat Base64 as encryption, signing, or anti-spoofing protection. Never treat this header as a bearer token.

If the platform and broker lack a trusted channel to vouch for the header, the broker should treat the payload only as unverified metadata or refrain from using it for authorization decisions. Deciding whether a user may create, update, or reclaim an instance must rest on a trustworthy authentication and authorization model.

## 7. Using Originating Identity for Authorization and Auditing

Originating identity can support business policies, but the broker must separate **identification** from **authorization**. Knowing `subjectId` is Alice is insufficient to conclude Alice is permitted to update any given instance. The application service must combine `ActorContext` with instance ownership, tenant, service plan, caller permissions, and broker policy.

An authorization decision may evaluate:

| Data | Policy Question |
|---|---|
| Platform | Which platform is representing the user? Is that platform allowed to use this service/plan? |
| Subject ID | Who is the initiator according to the platform's identity system? |
| Groups or roles | Does the user belong to a group permitted to manage services, if the platform supplies and the broker trusts this attribute? |
| Tenant / organization / space | Does the operation fall within an authorized tenant or space scope? |
| Instance owner | Does the initiator have permissions on the existing instance? |
| Caller identity | Is the connecting platform permitted to perform this type of OSB operation? |

For example, Alice can create an instance in a space she manages. When Alice switches to another space, the broker must not allow updating the old instance merely because `username` still matches. Policy must verify the link between actor, tenant/space, and the persisted instance. If the platform does not supply a trustworthy tenant in originating identity, the broker must obtain tenant scope from another verified source or enforce a stricter policy.

For auditing, the broker can record:

- `platform`: platform that forwarded the originating identity;
- `subjectId`: stable identifier of the initiator, if available;
- `tenantId`: verified tenant scope;
- `operationId`, `instanceId`, `bindingId`, and action type;
- timestamp, outcome, correlation ID, and authenticated caller.

Persist normalized required fields rather than storing the raw header or entire JSON payload. Usernames, emails, groups, and extended attributes may constitute personal data. Retain only fields required for auditing or defined policies, and restrict read access and retention duration per system requirements.

## 8. Identity in Asynchronous Operations

Provisioning, updating, deprovisioning, or binding may continue running after the initial HTTP request finishes. If the broker holds originating identity only in request memory, the worker processing the operation later will no longer know who initiated the action.

When creating an operation, the application service should persist a normalized identity snapshot alongside the operation record or audit event. The worker reads the operation from the state store and uses that data when recording subsequent steps. Do not store the raw header as the sole data source, as workers would have to re-parse it and might interpret it differently if schemas evolve.

```mermaid
flowchart TD
    A[OSB request with originating identity] --> B[Authenticate caller and map ActorContext]
    B --> C[Application service checks permissions]
    C --> D[Persist operation + actor snapshot]
    D --> E[Return OSB response accepting work]
    D --> F[Worker picks up operation]
    F --> G[Read actor snapshot and command]
    G --> H[Invoke infrastructure adapter]
    H --> I[Update operation and audit event]
```

The actor snapshot is audit data about the initiator at the time the request was accepted. It is not a credential for the worker to log in on the user's behalf. Workers use the broker's own service credentials with least-privilege permissions to interact with infrastructure; never use the originating identity's username or token as backend authentication credentials.

If an operation is retried, subsequent runs must preserve the original actor. Never replace the initiator with a worker account or operator account merely because another process resumed the job. If manual intervention occurs, record the intervening actor separately in an audit event to distinguish the original initiator from the operator executing remediation.

## 9. Handling Missing, Malformed, or Untrusted Headers

The broker must define explicit behavior for the following situations:

| Situation | Handling to Consider |
|---|---|
| Header not sent | Allow if the operation does not require user identity; if policy requires an actor, reject per authorization rules |
| Missing platform or payload | Treat as a malformed header; do not construct a partial ActorContext |
| Invalid Base64 or JSON not an object | Reject the header and log safely; do not use unparsed data |
| Platform not in allowlist | Do not invoke an unconfigured mapper; reject or ignore per advertised endpoint policy |
| Payload missing required subject | Mark identity as incomplete; do not guess from body or query string |
| Header from unauthenticated caller | Do not trust the header for authorization or audit identity |
| Payload contains unknown fields | Ignore unused fields or reject per schema; never automatically turn arbitrary fields into privileges |

Not every missing header requires returning a protocol error. Some platforms or request types may not correspond to a human user. Deciding whether to allow or reject depends on broker policy and integration requirements, but must remain consistent across provision, update, deprovision, bind, and unbind. In particular, never require a verified actor on one endpoint while another endpoint silently accepts a client-asserted actor.

When rejecting, the OSB response should contain only contract-appropriate error information. Never return the raw payload, stack traces, sensitive attribute names, or authentication data externally. Logs should record the error code, recognized platform if trusted, correlation ID, and relevant operation/instance ID; never log raw headers at INFO level.

## 10. Integration Testing and Operations

Originating identity testing must cover header syntax, per-platform mappers, and trust boundaries:

| Scope | Test Case | Expected Result |
|---|---|---|
| Header parser | Valid platform and Base64 JSON | Splits platform cleanly, decodes into JSON object |
| Header parser | Missing part, invalid Base64, invalid JSON, oversized payload | Fails cleanly with controlled error, no partial identity created |
| Platform mapper | Payload matching supported Cloud Foundry or Kubernetes schema | Maps subject and permitted attributes accurately |
| Platform mapper | Payload from another platform or incompatible schema | Never interpreted using the wrong mapper |
| OSB endpoint | Valid caller, valid header | Request model receives the exact originating identity |
| OSB endpoint | Invalid caller with valid header | Request rejected; header never makes caller valid |
| Authorization | Actor outside tenant or does not own instance | Application service rejects operation |
| Async operation | Worker resumes operation after request completes | Original actor preserved in audit; worker uses dedicated service credentials |
| Logging | Payload contains email or sensitive attributes | Logs do not expose raw payload or credentials |

Maintain contract tests against each integrated platform to verify actual header formats and payload schemas. Unit tests for mappers cannot replace end-to-end path testing from platform through proxy/gateway to broker, because proxies may strip, overwrite, or normalize headers. In deployment environments, verify gateway configuration so external client headers are stripped before the platform injects trusted headers.

## 11. Common Design Mistakes

- **Treating Base64 as security:** Base64 only encodes representation; payloads can be forged and read upon decoding.
- **Using originating identity instead of caller authentication:** The header does not prove the connecting client is permitted to call the broker.
- **Trusting every platform token:** The platform in the header must be constrained by integration configuration and trust boundaries.
- **Assuming uniform schemas:** Each platform may supply different fields and semantics.
- **Using username as the unique identifier key:** Usernames or emails can change; prefer stable subject IDs from the identity system.
- **Leaking HTTP headers into the domain:** Couples business logic to the protocol and complicates testing.
- **Failing to persist actor for asynchronous operations:** Auditing loses traceability to the initiator once workers run later.
- **Storing unbounded raw payloads:** Increases personal data exposure risk and bloats the state store with unneeded data.

## Conclusion

`X-Broker-API-Originating-Identity` enables a platform to forward the identity of the user who initiated a request to a service broker. The broker must distinguish this identity from the connecting caller, verify headers at the trust boundary, decode and map payloads per platform, and pass a normalized `ActorContext` into application services. By persisting the actor alongside operations and audit events, the broker preserves initiator traceability across asynchronous operations while still using dedicated service credentials when calling infrastructure. This architecture lets a Spring Cloud service broker support Cloud Foundry, Kubernetes, and other platforms without turning HTTP headers into an authentication mechanism or a domain dependency.

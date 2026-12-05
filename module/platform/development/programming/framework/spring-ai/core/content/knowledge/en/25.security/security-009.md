# Provider Data Retention Policies and Processing Regions

When integrating AI models into a Spring Boot application, data sent through Spring AI can traverse multiple systems: the application, gateways, model providers, logging services, file stores, vector stores, and subprocessors. Consequently, security is more than protecting an API key. The application needs to know what data is sent, in which region it is processed, how long it is retained, whether it is used to improve models, and how to request data deletion.

Spring AI provides abstractions for calling models and processing content, but it does not decide retention policies or where a provider runs inference. Those depend on contracts, account configurations, models, endpoints, deployment regions, and each provider's current policies. The application must choose appropriate providers/regions, minimize outbound data, and verify commitments using official documentation and applicable terms.

## 1. Distinguishing Storage, Processing, and Data Location

Closely related terms carry distinct meanings:

- **Data residency:** where data is stored, such as object storage, databases, backups, or logs.
- **Data localization:** a requirement that data within a legal or organizational scope remain inside a specific territory/region.
- **Processing region:** the region where requests are processed, such as where model inference runs or where a service decodes files.
- **Data transfer:** data transmitted over a network or accessed from another region, including by support staff or subprocessors.

A provider may store data in one region while running inference in another. An endpoint bearing a region name does not by itself prove that all copies, telemetry, support access, or backups stay within that region.

When evaluating an "in-region data" commitment, clarify the exact scope: which data, which states (in transit, in use, at rest), which services, which account tiers, and which exceptions.

## 2. Identifying All Data Flowing Through the AI System

Prompts and answers are not the only data requiring protection. A Spring AI flow can include:

| Data Type | Examples | Where It May Appear |
|---|---|---|
| Prompt | system/user messages, conversation history | Provider requests, application logs |
| Model response | text, JSON, refusals | Provider responses, databases, caches |
| Multimodal files | images, audio, video, or documents | Object storage, upload services, providers |
| Embeddings | vectors and text used to generate vectors | Embedding providers, vector databases |
| Tool calls | tool names, arguments, tool results | Provider conversations, backend services, audits |
| Metadata | model ID, token usage, request ID, timestamp | Telemetry, billing, provider logs |
| Identifying data | user ID, tenant ID, email, account number | Prompts, tool arguments, application logs |
| Operational data | IP, user agent, traces, HTTP errors | Gateways, monitoring, provider security logs |

A prompt can contain personal data or secrets even when no file is uploaded. Tool results from a database can also leak internal information externally if sent back to the model. Embeddings cannot be treated as anonymous merely because they are no longer raw text; vectors can still link back to documents or individuals via metadata and retrieval capabilities.

Build a data inventory per use case. For each data field, record its purpose, source, sensitivity level, transmission destinations, storage locations, retention duration, and owner.

## 3. Understanding the Lifecycle of an AI Request

A request can pass through many stages before deletion:

~~~mermaid
flowchart TD
    U[User / application] --> A[Spring Boot and Spring AI]
    A --> G[Gateway / proxy]
    G --> P[Provider API and model inference]
    P --> R[Response back to application]
    R --> D[Database / cache / object storage]
    A --> O[Logs / traces / metrics]
    P --> L[Provider operational logs]
    D --> B[Backup / archive]
    P --> S[Subprocessors if any]
~~~

At each stage, answer:

1. What data is transmitted or generated?
2. Who controls that system?
3. In which region is the data processed and stored?
4. Is the processing purpose service delivery, abuse prevention, telemetry, or model improvement?
5. Can retention, deletion, or access limits be configured?
6. Do replicas, backups, and exports follow the same policy?

A provider's policy covers only the services controlled by that provider. It does not automatically extend to your organization's application logs, APM, vector stores, object storage, or customer support tools.

## 4. Distinguishing Retention from Training Data Usage

Verify these two questions separately:

- **Retention:** does the provider retain requests, responses, or metadata after processing, and for how long?
- **Training/improvement:** does the provider use that data to train, fine-tune, or improve models/services?

Opting out of training usage does not mean requests are deleted immediately after inference. A provider may still retain certain data for a period for operations, security, abuse prevention, incident investigation, or legal obligations under applicable terms.

Conversely, a short-retention or zero-retention policy does not automatically prove data is excluded from all other uses. Read separate terms covering training, product improvement, abuse monitoring, service logs, and exceptions.

Never infer a blanket commitment from a plan name, model name, or a single dashboard toggle. Verify:

- Whether the policy applies to API accounts or consumer products.
- Scope across projects, organizations, endpoints, and models.
- Whether settings require explicit opt-in or separate approval.
- Which data types fall outside zero-retention coverage.
- Whether metadata, abuse/security logs, files, batch jobs, fine-tuning, and tool data share the same policy.
- Deletion timelines after account closure or contract termination.

Because provider policies change over time, record the review date, terms version, and approval evidence in your organization's vendor records.

## 5. Where Data and Copies Can Be Stored

When assessing retention, do not ask only "how long does the provider keep prompts?" Separate storage layers:

| Storage Location | Questions to Verify |
|---|---|
| Request/response processing | Is data persisted post-processing or held strictly in volatile memory? |
| Abuse/security monitoring | What content or metadata may be retained for abuse investigations? |
| Application logs | Does the app log prompts, responses, tool arguments, or file URLs? |
| Provider logs/telemetry | How long are request IDs, usage, IPs, latencies, and errors kept? |
| File/object storage | Under what lifecycle are originals, converted files, and temp files deleted? |
| Cache | Are prompts, responses, embeddings, or tool results cached? |
| Vector database | Do vectors, metadata, and source documents share the same retention? |
| Backup/archive | How long are backups retained and on what schedule do they expire? |
| Support/incident records | Can support staff access raw content or excerpts? |

"Deletion" must also be defined. A record may be deleted from the application immediately yet remain in backups until the retention cycle expires. A request's body may not be stored while operational metadata persists. Document primary-system deletion timelines, backup expiration windows, and any legal hold exceptions.

## 6. Verifying Provider Processing Regions

Processing regions can depend on endpoint, model, workload type, and account settings. When evaluating a provider, verify at minimum:

1. The region of the API endpoint the application calls.
2. The region where model inference actually executes.
3. The region storing requests/responses, files, and telemetry.
4. The region for backups, disaster recovery, and failover.
5. The regions from which subprocessors or support personnel can access data.
6. Conditions under which the provider may route requests to another region.

Never rely solely on hostnames or region names in URLs. A regional endpoint may control primary routing without proving the location of every supporting service. Cross-check official documentation, contracts, DPAs, subprocessor lists, and written confirmations from the provider when strict requirements apply.

Ask the provider about data in transit, in processing, and at rest. If data must not leave a territory, verify failover, support access, logs, and backups rather than merely picking the closest endpoint.

## 7. Aligning Provider Regions with Application Regions

Picking an appropriately regional provider endpoint is only part of the picture. Also examine your own application:

- Which region does Spring Boot run in?
- Do gateways, load balancers, and API management layers route traffic through other regions?
- Where are databases, object storage, and vector stores hosted?
- Does the embedding model run in the same region as the vector database?
- Are logs, traces, APM, and alerts shipped to a centralized service in another region?
- Do backups and disaster recovery replicate across borders?
- Do tool callbacks call internal systems in different regions?

A RAG pipeline might keep documents in a permitted regional database yet send excerpts to a model in another region. Similarly, an application might call an in-region model while writing prompts to centralized logs elsewhere. Map the data flow end-to-end rather than inspecting just one endpoint.

## 8. Data Policies Inside the Spring AI Application

Spring AI has no universal property to enforce retention or data residency across all providers. `ChatModel`, `ChatClient`, `EmbeddingModel`, and other abstractions standardize invocation; region and storage policies belong to provider configuration and application architecture.

One way to organize this is defining policies at the use-case layer:

~~~java
public enum DataClassification {
    PUBLIC,
    INTERNAL,
    CONFIDENTIAL,
    RESTRICTED
}

public enum ProcessingRegion {
    VN,
    APAC,
    EU,
    US
}

public record AiDataPolicy(
    DataClassification classification,
    ProcessingRegion requiredRegion,
    boolean allowExternalProvider,
    boolean allowCrossRegionFallback,
    boolean allowPromptLogging
) {
}
~~~

These are application-defined types, not standard Spring AI APIs. Policies should be determined from authenticated use case, tenant, and data classification. Never let models or request bodies self-declare data as `PUBLIC` to bypass controls.

For example, a request containing restricted data may be blocked from reaching external providers. A confidential request may route only to organization-approved endpoints. This decision must occur before building prompts and calling models.

## 9. Routing to ChatClient by Approved Region

If an application configures multiple `ChatClient` beans for different providers or regions, select clients from a policy-driven registry. Each client must be configured with the appropriate endpoint, credentials, and model per provider documentation.

~~~java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class RegionChatClientRegistry {

    private final Map<ProcessingRegion, ChatClient> clients;

    public RegionChatClientRegistry(
            @Qualifier("regionClients") Map<ProcessingRegion, ChatClient> clients) {
        this.clients = Map.copyOf(clients);
    }

    public ChatClient requireClient(ProcessingRegion region) {
        ChatClient client = clients.get(region);
        if (client == null) {
            throw new IllegalStateException(
                "No approved AI client for region: " + region);
        }
        return client;
    }
}
~~~

Build an explicit enum-keyed map via a dedicated configuration bean. Spring's automatic map injection by bean name typically uses `String` keys; therefore, do not expect a constructor to receive a `ProcessingRegion`-keyed map without declaring that bean:

~~~java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RegionChatClientConfiguration {

    @Bean("regionClients")
    Map<ProcessingRegion, ChatClient> regionClients(
            @Qualifier("vnChatClient") ChatClient vnClient,
            @Qualifier("euChatClient") ChatClient euClient) {
        return Map.of(
            ProcessingRegion.VN, vnClient,
            ProcessingRegion.EU, euClient
        );
    }
}
~~~

When declaring beans, use clear qualifiers or bean names to avoid injecting the wrong `ChatClient`. How a `ChatClient` is built depends on the provider's `ChatModel` and starter; conceptual example:

~~~java
@Bean("euChatClient")
ChatClient euChatClient(@Qualifier("euChatModel") ChatModel model) {
    return ChatClient.builder(model).build();
}
~~~

Do not treat a bean name like `euChatClient` as proof the endpoint actually resides in the EU. Configure the model with the region-specific endpoint per provider documentation and verify via configuration audits. This example illustrates only application-layer client separation.

## 10. Fail Closed When No Compliant Region Is Available

If policy mandates a specific region and that region's client is unavailable, the application must never silently fall back to a default client in another region. Doing so violates data policies even though the request technically succeeds.

Routing rules should follow:

1. Determine classification and region from trusted policy.
2. Select the exact approved client for that region.
3. If no client exists or the endpoint is unavailable, reject or queue the request.
4. Fail over to another region only when policy and contracts explicitly allow it.
5. Record the routing decision and fallback reason without logging sensitive content.

Cross-region failover is a data and legal decision, not purely an availability decision. If fallback is allowed, predefine the target region, permitted data types, trigger conditions, and notification/audit handling.

## 11. Minimize Data Before Sending to Providers

The most effective way to reduce retention risk is not sending unnecessary data:

- Put into prompts only fields needed to fulfill the use case.
- Redact emails, phone numbers, account numbers, and direct identifiers when unneeded.
- Pseudonymize IDs with internal codes if the model does not need real identities.
- Bound conversation history and RAG chunk counts placed into context.
- Never place entire database records or tool results into prompts.
- Strip unnecessary file metadata before uploading.
- Use synthetic or anonymized data in test environments.
- Keep identity details decoupled from content processed by the model wherever architecture permits.

Pseudonymization is not anonymization. If the organization still holds a mapping table to re-identify individuals, the data may still count as personal data under applicable policies. Redaction must also happen before sending to the provider; deleting from logs afterward does not recall already-transmitted data.

## 12. Controlling Logging, Tracing, and Observability

Never enable full prompt/response logging in production solely for debugging. Prefer operational metadata instead:

| Log When Appropriate | Avoid Logging by Default |
|---|---|
| Internal correlation ID | Full prompts and responses |
| Provider/model ID | API keys, bearer tokens, auth headers |
| Selected region/client route | Signed file URLs or credentials |
| Latency, status, and retry count | Raw audio/image/document payloads |
| Token usage when needed for billing | Tool arguments/results containing customer data |
| Normalized error code | Stack traces or sensitive payloads in client events |

If content must be logged for investigation, require a clear purpose, restricted read access, short retention, and redaction controls. Check HTTP client, gateway, APM agent, and exception handler logs as well; disabling content logging in one layer does not prevent other layers from recording it.

## 13. Embeddings, RAG, and Vector Databases Are Also in Scope

A RAG architecture has at least three data categories to govern:

1. Source documents and chunks.
2. Embedding vectors generated from content.
3. Metadata linking vectors to tenants, sources, and access permissions.

When using an external embedding provider, chunk content leaves for the provider just like a prompt. If the vector database resides in another region, queries and retrieval results create an additional data transfer flow. When a source document is deleted, delete or invalidate its chunks, vectors, caches, and related copies.

Never share an index across tenants without reliable permission filters. Model-generated or unauthenticated client-supplied tenant metadata must never serve as an authorization boundary.

## 14. Contracts, DPAs, and Subprocessors

Before sending real data to a provider, responsible teams must review relevant agreements and terms:

- Terms of Service or API service agreement.
- Data Processing Addendum (DPA) and controller/processor roles.
- Retention, deletion, and backup policies.
- Terms governing data usage for training/product improvement.
- Subprocessor list and change-notification mechanisms.
- Processing regions, transfer mechanisms, and support access rules.
- Incident notification procedures, data subject request support, and service termination terms.
- Security commitments, encryption, access controls, and audits.

Marketing pages or feature overview docs do not supersede contractual terms. If a data residency requirement is mandatory, obtain evidence matching your actual service tier and configuration, and have legal/security teams assess organizational obligations.

## 15. Managing Retention on the Application Side

Even when a provider offers compliant retention policies, the application still needs its own retention schedule:

| Data | Policy to Define |
|---|---|
| Conversation history | Storage purpose, duration, view and delete permissions |
| Prompt/response cache | TTL, key isolation, and invalidation triggers |
| Uploaded files | Retention for originals, temp files, and derived artifacts |
| Transcripts | Link to source audio and synchronized deletion policy |
| Embeddings/chunks | Deletion by document, tenant, and index |
| Logs/traces | Redaction, retention, and access controls |
| Backups | Rotation cadence, expiration, and restore procedures |
| Audit records | Minimum required fields and retention obligations |

Design a resource-ID-driven deletion workflow capable of tracking down copies. Deleting a conversation row is insufficient if prompts were written into caches, traces, or analytics stores. When immutable backups cannot be purged immediately, document expiration timelines and ensure deleted data is not restored into production without re-applying deletion requests.

## 16. Pre-Release Policy Verification

A checklist for reviewing providers and the system:

- [ ] Data is classified per use case.
- [ ] End-to-end data flows are mapped from client to model, storage, logs, and subprocessors.
- [ ] Retention for prompts, responses, files, and metadata is verified.
- [ ] Data usage for training/product improvement is verified separately.
- [ ] Inference region, storage region, backup region, and support access are verified.
- [ ] Endpoint/model/account scope and commitment exceptions are checked.
- [ ] DPA, subprocessors, and transfer mechanisms are verified.
- [ ] Clients are configured for approved regions.
- [ ] Fail-closed behavior and absence of out-of-policy cross-region fallback are tested.
- [ ] Prompt logging, traces, caches, vector stores, and file storage are reviewed.
- [ ] Retention, deletion, and per-tenant access controls are tested.
- [ ] Evidence, review date, and approver are documented.

## 17. Testing Routing and Preventing Cross-Region Leaks

Do not test only that the service returns a response. Test policy decisions:

1. Public data routes according to its policy.
2. Confidential data uses only approved clients/endpoints.
3. Restricted data is blocked when policy disallows external providers.
4. Missing clients in a required region fail closed.
5. Provider clients never silently fall back to unapproved endpoints.
6. Logs and traces contain no out-of-policy prompts or secrets.
7. Resource deletion cleans up conversations, files, caches, and related vectors per workflow.

Use a mock registry to unit test routing. Integration tests should verify actual endpoints in deployment config and provider audit evidence. Never send real sensitive data merely to test location routing; use non-sensitive canary data and approved procedures.

## 18. Tracking Provider Policy Changes

Retention policies, regions, model availability, and subprocessors can change. A one-time integration review does not last the entire product lifecycle.

Establish a recurring review process:

- Track changes to terms, DPAs, privacy/security docs, and subprocessor lists.
- Periodically re-verify that active models/endpoints retain the same commitments.
- Re-review when switching models, changing service tiers, enabling batch/fine-tuning, or adding multimodal features.
- Record policy versions, review dates, and approval outcomes.
- Assign an owner responsible for decisions when providers alter regions or retention.
- Pause sending affected data categories if required commitments are no longer met.

Never hardcode assumptions about retention or region into code and treat them as permanent facts. Code can only enforce configured routing and bounds; evidence of provider commitments must be maintained outside code.

## 19. Controlled Integration Workflow

1. Define processing purpose and classify input data.
2. Map data flows for prompts, responses, files, embeddings, tools, and telemetry.
3. Select providers/models/regions based on verified contracts and policies.
4. Configure `ChatModel`, `ChatClient`, and other models to approved endpoints.
5. Route by policy at the application layer and fail closed when no compliant target exists.
6. Minimize/redact data before sending externally.
7. Configure retention, deletion, caches, logs, vector stores, and backups across every system.
8. Test routing, access controls, logging, and deletion workflows.
9. Record approval evidence and next review date.
10. Monitor provider changes and re-evaluate whenever architecture or use cases evolve.

Spring AI standardizes how applications invoke models, yet it does not guarantee data is stored or processed in a specific region. Meeting security and residency requirements demands managing the full data lifecycle, verifying retention/training/regions against actual contracts and configurations, routing requests per approved policies, and governing storage, logs, embeddings, backups, and subprocessors together. Only when all these layers are managed cohesively can a Spring Boot application leverage AI while maintaining full control over its data.

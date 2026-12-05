# Distinguishing Provider Model Names, Aliases, and Deployment Names

When configuring Spring AI, a string like `gpt-4o`, `latest`, or `support-chat-prod` can appear in the model selection field. However, these strings do not necessarily refer to the same kind of thing. One name may identify a model family, another is the identifier accepted by the provider's API, an alias may point to a target that changes over time, and a deployment name is usually a resource created inside a provider account or service region.

Properly distinguishing these concepts helps prevent configuration errors, makes clear which model handles each request, and keeps deployment changes under control. Spring AI provides abstractions such as `ChatModel` and `ChatClient`, while model names, aliases, and deployments still follow the specific provider's contract.

## 1. Four Common Concepts

| Concept | Meaning | Illustrative Example |
| --- | --- | --- |
| Model family / name | Human-facing name identifying a model line and its capabilities | GPT-4o, Claude Sonnet, Llama |
| Model ID | Identifier used by the provider API to select a specific model or version | `gpt-4o-2024-08-06` or an ID following the provider's convention |
| Alias | Symbolic name mapped by a party to a target model or deployment | `latest`, `production-chat`, `support-assistant` |
| Deployment name | Name of a model deployment resource in a provider service, project, or region | `support-chat-prod` |

These examples illustrate naming conventions; they do not assert that every provider accepts these exact strings. A provider may use different terminology or formats; consult the corresponding configuration and API documentation.

### Model Family and Model ID

A model family is a product-level or model-line label. One family can include multiple variants, versions, sizes, or configurations. The model ID is the technical value accepted by the API to route a request to a specific target.

For example, product documentation might introduce a model using a memorable display name, while the API requires an ID string with a version suffix. Do not piece together or guess an ID from a display name. Use the exact value published by the provider for your endpoint and account.

A version-pinned ID usually offers better change control than a generic name, though stability guarantees depend on the provider's commitments. Not every provider offers immutable IDs or retains access to every historical snapshot.

### Aliases Can Be Managed at Two Levels

An alias is an alternate name pointing to another target. Distinguish between:

- **Provider-managed alias:** a name defined by the provider's API or service. The provider decides which model or version the alias currently points to. An alias like `latest` can be updated when the provider changes offerings.
- **Application-managed alias:** a logical name assigned by the development team, such as `support-assistant`. The application maps that name to a provider, model ID, or deployment per environment.

Application-level aliases are useful when keeping business code independent of specific model names. However, alias mappings must be managed like deployment configuration with a change history. If an alias is repointed to a different model, quality, cost, latency, or application behavior can change even without code changes.

### Deployment Names Are Provider Resources

Some platforms require users to create a deployment before calling a model. In that case, the application sends the deployment name instead of a model family name. A deployment is typically bound to a model and version along with deployment settings such as region, quota, serving capacity, or network policies.

For example, in a deployment-managed service, the underlying model might be a specific GPT version, while the deployment created by operations is named `support-chat-prod`. The deployment name has meaning within that account's resources and endpoint; another account may use a different name for the same model.

A deployment name can look like an alias, but the two differ in ownership and lifecycle. An alias is a logical name mapping; a deployment is a provider-managed resource. A deployment can still be updated or reconfigured, so keeping the same deployment name does not automatically prove the underlying model has not changed.

## 2. Relationship Between Names in a Request

You can visualize the identifier chain as follows:

```mermaid
flowchart LR
    A[Application\nlogical alias: support-assistant] --> B[Environment-specific mapping]
    B --> C[Provider and endpoint]
    C --> D{Target selection mode}
    D --> E[Model ID]
    D --> F[Deployment name]
    E --> G[Served model or version]
    F --> G
```

In some APIs, aliases are resolved before the request reaches the model. On other platforms, the application sends a model ID or deployment name directly. There is no single rule across all providers.

When investigating a request, determine at least three things: which provider/endpoint the request reached, what value the API's target-selection field carried, and which model or deployment the provider mapped that value to at call time.

## 3. Configuration in Spring AI Depends on the Provider

Spring AI provides shared abstractions, while model-selection configuration lives in the provider starter and implementation. As a result, property names also vary.

### OpenAI Example

With the OpenAI starter, chat configuration typically selects a model via the `model` property:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o}
          temperature: 0.2
```

In this example, `gpt-4o` is an illustrative default value for the model field. In deployment environments, set `OPENAI_CHAT_MODEL` to a model ID supported by your account and API. The API key comes from an environment variable rather than being written directly in the configuration file.

### Azure OpenAI Example

With Azure OpenAI, the application typically connects to a resource endpoint and selects a deployment using the `deployment-name` property:

```yaml
spring:
  ai:
    azure:
      openai:
        endpoint: ${AZURE_OPENAI_ENDPOINT}
        api-key: ${AZURE_OPENAI_API_KEY}
        chat:
          options:
            deployment-name: ${AZURE_OPENAI_DEPLOYMENT}
```

Here, `AZURE_OPENAI_DEPLOYMENT` is the deployment name created inside the corresponding Azure resource. It does not necessarily match the underlying base model name. Endpoint, credentials, and deployment must belong to the same resource or configuration required by the provider.

These two examples illustrate two different target-selection mechanisms. Property names and configuration structure can vary across Spring AI and starter versions. When upgrading libraries, re-check the property reference for the exact version in use.

## 4. Keeping Provider Names at the Configuration Boundary

In large applications, avoid scattering model IDs or deployment names across many services. Use an application-level logical name as the configuration point:

| Environment | Application Alias | Provider | Provider Target |
| --- | --- | --- | --- |
| local | `support-assistant` | Test provider | Model ID suited for development |
| staging | `support-assistant` | Staging provider | Staging model ID or deployment |
| production | `support-assistant` | Production provider | Approved model ID or production deployment |

The business service only needs to know it is using the `support-assistant` capability. The configuration layer decides the concrete provider and target. If the application uses multiple models for different tasks, name aliases by purpose such as `support-assistant`, `document-summary`, or `classification` instead of reusing one generic name for everything.

For instance, a service can receive a `ChatClient` pre-configured for the support task. When switching environments or providers, changes happen in configuration and client wiring. If multiple providers must coexist, define clearly named client/model beans and inject the right bean using qualifiers; do not rely on initialization order or assume a default bean will always be the intended target.

## 5. Criteria for Choosing a Model or Deployment

Before configuring, inspect the following attributes:

- **Capabilities:** does the model support the chat, structured output, tool calling, streaming, image, or audio features needed?
- **Limits:** are the context window, output token limit, request rate, and quota adequate?
- **Quality:** does the model meet language, accuracy, and task-type requirements?
- **Cost and latency:** do input/output pricing, response times, and load capacity fit the budget?
- **Region and data handling:** do endpoint, region, and data retention/processing policies meet system requirements?
- **Lifecycle:** is the model ID version-pinned, can the alias change, who manages the deployment, and what is the update process?

Do not select a model based solely on name or generation. A newer model is not automatically better for every task, and a stable deployment name does not mean the underlying configuration never changes.

## 6. Managing Changes and Preventing Configuration Drift

A configuration can change behavior without modifying source code. Common cases include updated provider aliases, deployments repointed to a newer version, model IDs changing support policies, or endpoints shifting regions.

For production, you should:

1. Document the exact provider, endpoint/region, and model ID or deployment name in use.
2. When allowed by the provider, prefer verified pinned model versions and record the upgrade policy.
3. Manage application aliases in version-controlled configuration; record who changed them, when, and why.
4. Re-test quality, schemas, tool calling, streaming, latency, and cost before switching targets.
5. Maintain a rollback plan to a known configuration if a new model or deployment causes regressions.

Never log secrets such as API keys. You may log the provider, model ID, deployment name, configuration version, and correlation ID for traceability. If the provider returns actual model metadata, store the needed metadata alongside the request; do not assume every provider returns the same level of detail.

## 7. Fallback and Multi-Model Routing

An application can route different tasks to different models, or use a fallback model when the primary provider fails. When designing fallback, clearly specify:

- Which errors permit falling back: transient errors, quota exhaustion, timeouts, or also quality failures?
- Does the fallback model satisfy the same schema, language, tool capabilities, and data constraints?
- Does the system record which target actually served the request for cost and quality investigations?
- Does switching models alter data commitments, region, or security policies?

Fallback should never happen silently if it significantly alters quality, cost, or data processing location. For critical tasks, return an explicit error or require an approval workflow instead of automatically switching to a model with different characteristics.

## 8. Common Configuration Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Provider reports model not found | Display name sent instead of the API-required model ID | Cross-check the model ID in the provider's docs/API |
| Deployment does not exist | Base model name used instead of deployment name, or wrong resource selected | Check deployments in the corresponding project/resource and endpoint |
| Request hits the wrong model | Alias points to an unexpected target or environment variable overrides config | Inspect the final resolved config value and alias mapping |
| Works locally but fails in production | Secrets, endpoint, region, or deployment differ | Compare non-sensitive configuration metadata across environments |
| Results change after deployment | Alias/deployment/model version or parameters changed | Compare actual served model, config version, and prompt version |
| Desired feature does not work | Model or deployment does not support that capability | Check the capability matrix for the exact model and provider |

When handling errors, preserve useful diagnostic information from the provider in access-controlled internal logs, while returning a safe, understandable message to users. Never return API keys, internal endpoints, or authentication details in public responses.

## 9. Self-Check

1. How do a model family and a model ID differ?
2. How do provider-managed aliases differ from application-managed aliases in control and lifecycle?
3. Why might a deployment name differ from the underlying base model name?
4. In the Azure OpenAI configuration example, which value identifies the endpoint resource and which selects the deployment?
5. Why does keeping an alias or deployment name unchanged not guarantee the served model has not changed?
6. When switching a production model, what aspects should be checked beyond whether a request returns success?

When reading a Spring AI configuration, identify the provider first, then see whether the target-selection field expects a model ID, alias, or deployment name. Next, trace the mapping to the actual model and record the configuration version. This reading approach supports deliberate model selection and more reliable application operations.

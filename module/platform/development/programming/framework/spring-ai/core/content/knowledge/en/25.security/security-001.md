# Secret Management and the Principle of Least Privilege

Spring AI applications typically require credentials to call external models or AI services, such as API keys, access tokens, service accounts, or authentication details for private endpoints. These values are operational secrets: if leaked, others can consume quota, incur costs, access data, or invoke services on behalf of the application. Therefore, credentials must be stored, provisioned, rotated, and revoked under a controlled process.

The principle of least privilege requires that each component only has the permissions necessary for its task. A service that only needs to call one model should not have administrative rights over the entire project/provider; a worker processing one tenant should not read another tenant's data; a model must not be allowed to choose endpoints or credentials on its own. Spring AI helps connect the application to models, while protecting secrets, establishing service identities, and enforcing authorization remain the responsibility of the Spring Boot system and deployment platform.

## 1. Identifying What Counts as a Secret to Protect

In an AI-integrated application, the following data must typically be treated as secrets:

- AI provider API keys.
- OAuth client secrets, refresh tokens, or long-lived access tokens.
- Private keys, certificates, or credentials used to authenticate with private endpoints.
- Credentials for databases, message brokers, object storage, and secret managers.
- Webhook signing secrets and keys used to verify callbacks.
- Encryption keys and internal signing keys.

Not every configuration value is a secret. Model IDs, region names, timeouts, or token limits can usually be regular configuration, though they still require control if they expose internal architecture. Separating public configuration from secrets makes managing, reviewing, and rotating credentials clearer.

| Category | Examples | How to Manage |
|---|---|---|
| Regular configuration | Model ID, timeout, max output tokens | application config, profile, or config service |
| Secret | API key, client secret, private key | Secret manager, vault, or platform secret mechanism |
| Sensitive data | Prompts containing customer info, internal documents | Data access policy, encryption, retention, and redaction |
| Operational metadata | Provider request ID, model version, latency | Controlled logs/traces/metrics |

A value does not become secure simply because it is placed in a configuration file instead of source code. If a file containing credentials can be committed, sent over chat, included in artifacts, or exposed in logs, it still carries a leak risk.

## 2. Do Not Hardcode API Keys in Source Code

Do not place API keys directly in Java:

```java
// Do not do this:
String apiKey = "sk-live-real-secret-value";
```

Do not commit credentials into:

- Java source, test fixtures, or build scripts.
- application.yml/application.properties containing real values.
- Dockerfiles, image layers, or configuration files packaged into a JAR.
- Git history, pull requests, issues, documentation, or screenshots.
- Frontend JavaScript, mobile apps, or requests sent from a browser.

Server-side credentials must remain on the backend. If an API key is placed in the frontend, users can inspect it via DevTools, source maps, network requests, or application bundles. Let the backend authenticate users, enforce quotas, and call the provider using the service's credentials.

If a secret is found to have been committed, deleting that line in a new commit is not enough because the value may still exist in Git history, forks, caches, or artifacts. Revoke/rotate the credential first, then clean up history and distribution locations according to your organization's incident process.

## 3. Injecting Secrets into Spring Boot via Externalized Configuration

Spring Boot supports externalized configuration. A simple approach is referencing environment variables instead of writing secret values into configuration files:

```yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY}
```

This example illustrates the OpenAI starter property. The prefix and property name must match the provider starter/version used by the project. For other providers, use the corresponding property in that integration's documentation.

In Linux environments, variables can be provided by the process manager or runtime:

```bash
export SPRING_AI_OPENAI_API_KEY="<secret provided by environment>"
java -jar app.jar
```

In PowerShell:

```powershell
$env:SPRING_AI_OPENAI_API_KEY = "<secret provided by environment>"
java -jar app.jar
```

The commands above only illustrate how to reference environment variables; do not record real secrets in shell history, documentation, or shared scripts. In production, let the orchestrator/secret manager inject values at runtime rather than having staff enter them manually.

Do not commit `.env` files with real values. If a sample file is needed, only list variable names and non-usable placeholder values.

## 4. Using a Secret Manager or Vault in Production

For production, prefer a dedicated secret management platform such as a cloud secret manager, HashiCorp Vault, Kubernetes-integrated secret stores, or an equivalent system approved by the organization.

A secret manager typically provides:

- Encryption at rest and in transit.
- Access policies based on service identity or workload identity.
- Audit logs for read, update, and delete operations on secrets.
- Versioning and rotation.
- Short-lived secrets or dynamic credentials on supported systems.
- Environment and permission isolation across applications.

General flow:

1. The service starts with a workload identity or service account.
2. The runtime authenticates the identity with the secret manager.
3. The secret manager evaluates policies and returns only the secrets the service is permitted to read.
4. The application loads the secret into the client/provider configuration.
5. The secret is never returned in public APIs or written to logs.

Do not grant read access to the entire secret store to every service. Create dedicated paths, namespaces, or policies per application and environment. If a service only needs an API key, its permissions should not include database passwords or signing keys belonging to other systems.

## 5. Kubernetes Secrets, ConfigMaps, and Limitations of Environment Variables

In Kubernetes, ConfigMap is suited for non-sensitive configuration; Kubernetes Secret is intended for more sensitive data, though it does not automatically solve all security requirements. You must configure encryption at rest for the cluster datastore, appropriate RBAC, restricted Secret read permissions, and protected control plane access.

Common deployment options:

- Mount secrets via managed volumes.
- Inject secrets into container environment variables.
- Use a CSI driver or External Secrets Operator to sync from an external secret manager.
- Use workload identity so the service accesses the secret manager directly when supported by the platform.

Environment variables are convenient but can be exposed via process inspection, crash dumps, diagnostic endpoints, or operational tools with overly broad permissions. Mounted files also require proper permissions, ownership, and lifecycle management. Choose the secret delivery method according to your threat model and deployment platform.

Do not place secrets in ConfigMaps, image build arguments, or Docker image layers. Do not dump manifests or command outputs containing sensitive data into support logs if the output could expose secrets.

## 6. Separating Credentials by Environment

Development, test, staging, and production require separate credentials. Do not use production API keys on personal machines or in routine CI tests.

| Environment | Credential | Recommended Permissions |
|---|---|---|
| Local development | Sandbox/dev key or mock provider | Low quota, mock data |
| Automated test | Fake credential or mock server | No permission to call production |
| Staging | Dedicated staging credential | Approved models/deployments and data |
| Production | Runtime-injected secret | Only permissions to call required models/deployments |

Spring Profiles can separate model, endpoint, and feature flag configurations, but profiles are not a secret store. Regardless of which profile is active, credential values must still come from a controlled secret source.

Do not copy production configuration files to local machines if they contain secrets or sensitive information. Use templates and anonymized data instead.

## 7. Granting Least Privilege to Provider Identities

Credentials used to call AI services should belong to a service identity or workload identity; do not use an employee's personal account as a long-lived application credential.

When the provider supports IAM, projects, deployments, or scopes, restrict:

- Only the models/deployments the application needs.
- Only required API operations, e.g., inference rather than administrative rights.
- Only approved projects, subscriptions, resource groups, or regions.
- Quotas and budgets per application or environment.
- Key management permissions separated from key usage permissions.

Some providers only issue API keys with relatively broad permissions. In those cases, mitigate risk by creating separate keys per service/environment, enforcing quotas where available, controlling egress, recording audit metadata, and rotating quickly if compromise is suspected.

Do not share a single key across multiple unrelated applications. When a key is compromised, using separate keys isolates the blast radius and allows revocation without disrupting the entire system.

## 8. Separating Permissions Across Application Components

Not every Spring Boot component needs to know the provider secret. Boundaries can be structured as follows:

| Component | Recommended Permissions |
|---|---|
| Controller/API | Authenticate users, validate requests; do not return or read raw provider keys |
| AI application service | Call configured ChatClient/ChatModel abstractions |
| Provider client/configuration | Receive required credentials from the secret source |
| Background worker | Process only assigned job types and tenants |
| Tool handler | Execute only allowlisted business operations |
| Operations/admin | Manage rotation or configuration within granted permissions |

Use constructor injection to pass a configured ChatClient or service instead of passing API keys through multiple layers. Do not create getters that expose credentials to controllers, DTOs, or logging utilities.

If multiple providers/models are used, separate credentials and clients per provider/deployment. A router selects from pre-configured clients and never accepts keys or endpoints from prompt content.

## 9. Example: Configuring a Provider Without Exposing Secrets

The application.yml file contains only placeholders:

```yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY}
      chat:
        options:
          model: gpt-4.1-mini
```

The model ID in the example is an illustrative configuration value, not a secret. Specify models via an allowlist or approved deployment configuration. Exact properties may vary by starter version.

The application only injects the abstraction:

```java
@Service
class SupportAnswerService {
    private final ChatClient chatClient;

    SupportAnswerService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

The service does not need to read the API key. Provider client initialization and credential binding are handled by auto-configuration or dedicated configuration. In an application with multiple ChatClients, inject the intended bean using `@Qualifier` and never allow user requests to arbitrarily select a bean.

## 10. Never Let Secrets Enter Prompts, Responses, or Logs

API keys and credentials are not model context. Never include them in:

- System prompts, user prompts, or conversation memory.
- Tool arguments, function schemas, or retrieved documents.
- Structured outputs, error responses, or metadata sent back to clients.
- Logs, tracing spans, metric labels, or unnecessary audit records.
- URL query strings or headers logged by the application.

If a user accidentally sends a credential in their input, consider detecting/masking it before storing history or forwarding to the next provider call. Do not rely on prompts to instruct the model to keep a backend-provided value secret.

In particular, prompt injection can ask the model to reveal system prompt contents or provided data. Never put secrets into prompts and expect the model to refuse disclosure. Secrets must be kept outside any data region the model can read.

## 11. Redaction and Safe Log Handling

Logs should aid investigation without becoming a credential store. Ensure you:

- Redact headers such as Authorization, api-key, and tokens before logging requests/responses.
- Never log the entire Spring Environment configuration or beans containing secrets.
- Never serialize provider client objects or credential properties for debugging.
- Normalize exceptions into safe error codes.
- Avoid logging raw prompts/responses if the content may contain sensitive data.
- Restrict log read permissions, enforce retention policies, and audit log access.

| Safe to Log | Avoid Logging |
|---|---|
| provider, modelId, operationId | Full API key |
| Normalized HTTP status | Authorization header |
| latency, retry count, token usage if applicable | Raw request body containing secrets |
| errorCode=PROVIDER_TIMEOUT | Exception messages containing URLs/tokens |
| credential version or key alias | Secret value |

If you need to identify which key was used, log an alias/version ID issued by the secret manager, never the key value itself.

## 12. Credential Rotation, Expiration, and Revocation

Credentials should be rotated periodically per policy and immediately upon signs of compromise. A rotation process should include:

1. Create a new credential with the minimum required permissions.
2. Provision the new credential into the secret manager.
3. Update workloads to load the new version.
4. Verify the application calls the provider successfully using the new credential.
5. Monitor authentication errors and usage during the transition window.
6. Revoke the old credential once confirmed that no consumers remain on it.
7. Record an audit entry noting the timestamp, owner, and changed version.

If the provider supports two active keys simultaneously, you can switch without downtime: deploy the new key, verify, then revoke the old key. If only one key is supported, plan an appropriate rollout/maintenance window.

Do not wait for an incident to determine who owns a key, which workloads use it, and how to rotate it. Every secret needs an owner, purpose, environment, creation date, rotation schedule, and revocation procedure.

## 13. Responding to a Compromised Credential

When a secret is suspected of being exposed:

- Revoke or disable the affected key/token immediately per incident procedures.
- Issue a replacement credential and update legitimate workloads.
- Inspect audit logs, provider usage, billing, and anomalous requests.
- Identify everywhere the secret appeared: Git, CI logs, chat, artifacts, crash dumps, or frontend code.
- Delete/rotate controllable copies and clean Git history as needed.
- Check other secrets that may have been exposed at the same time.
- Document the impact scope and improve detection controls.

Never just delete the secret from the current file and consider the incident resolved. As long as the key remains valid, others can still use it.

## 14. Least Privilege for Tools and Business Permissions

A model can propose tool calls, but the backend executes them. Do not grant broad permissions to a model merely because it can generate function arguments.

For example:

- An order lookup tool may only read orders belonging to the authenticated user/tenant.
- A ticket creation tool may only create tickets with permitted types and statuses.
- A refund tool must verify permissions, limits, order state, and policy approvals.
- A file access tool must verify permissions per resource and never trust model-generated paths.

Tool handlers should receive trusted context passed by the backend, such as authenticated user ID and tenant ID. Never let the model self-declare identity or grant itself permissions via JSON fields.

Provider API keys and tool permissions belong to separate domains. The provider credential authorizes the application to call the model; it must not be used as a credential to access all business systems. Each integration should have its own identity and scope.

## 15. Controlling Outbound Network Traffic and Endpoints

Credentials can be stolen via requests sent to rogue endpoints if the application allows arbitrary endpoints. Therefore:

- Configure base URLs/provider endpoints server-side and allowlist hosts.
- Never accept endpoints from prompts, tool arguments, or user requests.
- Enforce TLS and verify certificates.
- Control proxies, DNS, and egress per environment.
- Do not forward Authorization headers when redirecting to a different host.
- Restrict workload access to unnecessary internal networks.

For OpenAI-compatible endpoints or internal gateways, verify hostname, certificates, access permissions, and the gateway's logging policy. Never assume an endpoint shares the same security posture solely because it uses the same API format.

## 16. Secrets in CI/CD and Testing

CI pipelines may require credentials to run integration tests, but unit tests should not depend on real keys.

- Use mock/fake ChatModel or ChatClient instances for unit tests.
- Use sandbox credentials or dedicated CI secrets for integration tests.
- Provide secrets only to the jobs that need them, not every pipeline step.
- Disable shell tracing when running commands that might expose environment variables.
- Mask secrets in CI logs and avoid printing the environment.
- Never store secrets in artifacts, test reports, or caches.
- Revoke test credentials once the pipeline or test environment is no longer needed.

If an integration test fails due to missing secrets, clearly report that the test was skipped or not run. Never add fake keys formatted like real keys into the repository just to make tests pass.

## 17. Tenant and Credential Isolation Across Multiple Models

A multi-tenant application may use a service-level credential for the model provider, while tenant data permissions are enforced independently. If contracts or policies require per-tenant credentials, use a backend-managed mapping from tenant to secret reference.

Do not allow clients to send arbitrary secret references or provider account IDs. The backend determines the tenant from the authenticated identity, checks the allowlist, and retrieves the corresponding secret from the store. When a tenant is suspended or exceeds its quota, reject the request before calling the provider.

| Route | Provider Identity | Permitted Data |
|---|---|---|
| public-chat | Public workload key/service account | Public content |
| internal-summary | Internal workload identity | Approved internal data |
| restricted-processing | Dedicated deployment/identity | Only policy-permitted data |

This table is only an example of isolation. Route names, identities, and data classifications must be defined according to your application's actual architecture.

## 18. Safe Startup and Handling Missing Secrets

The application should detect missing or invalid credential configurations at startup rather than failing only when the first request arrives. However, error messages must remain safe:

- Log the missing property/secret reference name, never the value.
- Do not print the entire Environment or provider configuration.
- Fail fast if a required capability depends on the credential.
- If the provider is optional, clearly disable the feature and report an appropriate health status.
- Never fall back to a default credential or a key from another environment.

Readiness/health endpoints should only report statuses such as configured/unavailable. Never return credentials, tokens, internal endpoints, or secret manager details to unauthorized clients.

## 19. Security Testing and Review

Recommended checks include:

1. **Repository scan:** detect API key/private key patterns in source, config, test fixtures, and Git history.
2. **Configuration test:** verify the application reads secrets from the provisioned source and fails fast when missing.
3. **Permission test:** ensure the service identity can only read permitted secrets.
4. **Rotation test:** switch secret versions and verify the workload uses the new credential as deployed.
5. **Log test:** verify Authorization headers, API keys, and raw secrets do not appear in logs.
6. **Tool authorization test:** ensure the model cannot escalate user/tenant privileges via arguments.
7. **Egress test:** verify endpoints cannot be overridden with arbitrary client-supplied URLs.
8. **Incident drill:** practice revoking a key, issuing a new key, and verifying operation.

Secret scanning and dependency/security scanning can be integrated into CI. Scanners do not replace review: verify alerts, rotate exposed secrets, and prevent recurrence.

## 20. Hands-on Exercise: Configuring a Provider with External Secrets

Build a Spring Boot service that calls a chat model:

1. Define the provider configuration property with an environment variable placeholder, without putting real values in YAML.
2. Create the secret in your secret manager/dev environment and grant read access to the exact service identity.
3. Configure ChatClient using the auto-configured ChatModel; the service only injects the client and does not read the API key.
4. Separate local, test, staging, and production credentials.
5. Restrict model IDs, provider endpoints, and invocation permissions via an allowlist.
6. Add redaction for HTTP logs and exceptions.
7. Practice rotation: issue a new key, roll out, verify, and revoke the old key.
8. Write unit tests with a fake model requiring no secrets.
9. Write integration tests retrieving credentials solely from the test environment's secret store.
10. Verify that tool handlers use the application's identity/authorization instead of trusting model-generated arguments.

The exercise is complete when the application can call the provider without secrets in source/artifacts/logs, the service only reads necessary credentials, and a verifiable rotation/revocation workflow is in place.

## 21. Self-Assessment Checklist

- [ ] I distinguish between regular configuration, secrets, and sensitive data.
- [ ] I do not hardcode API keys in source code, YAML files with real values, or the frontend.
- [ ] I know how to reference secrets via Spring Boot externalized configuration.
- [ ] I use a secret manager/Vault or platform secret mechanism in production.
- [ ] I separate credentials across local, test, staging, and production.
- [ ] I apply least privilege to service identities and provider credentials.
- [ ] I separate permissions across controllers, AI services, workers, and tool handlers.
- [ ] I keep secrets out of prompts, memory, responses, and logs.
- [ ] I redact headers, exceptions, and traces before logging.
- [ ] I maintain an owner, rotation schedule, and revocation procedure for every secret.
- [ ] I know how to handle incidents when a credential is exposed.
- [ ] I control endpoints, TLS, and outbound network traffic.
- [ ] I use mocks for unit tests and dedicated secrets for integration tests.
- [ ] I enforce authorization/tenant checks independently of provider credentials.

Upon completing this checklist, learners can configure Spring AI without placing credentials in source code, grant each component only the permissions it needs, protect secrets from prompts/logs/frontends, and operate the credential lifecycle from provisioning through rotation and revocation.

# Providing Credentials and Configuration with Environment Variables

In the **SPRING_AI_CORE** module, a Spring Boot application uses Spring AI to call models through abstractions such as `ChatModel` and `ChatClient`. To connect to a provider, the application typically requires credentials (an API key or equivalent), a model name, and several operational options. These values vary by runtime environment and may contain secrets, so they must be supplied through external configuration rather than hardcoded in source code.

Environment variables are a common way to pass configuration into a Spring Boot process. Spring Boot can bind environment variables directly to configuration properties and supports placeholders to resolve values from the environment. As a result, the same application artifact can run on a developer machine, in staging, and in production with separate credentials for each environment.

After this lesson, learners will be able to:

- Distinguish between API keys, Spring Boot configuration properties, and environment variables.
- Configure Spring AI provider credentials using placeholders or directly mapped environment variables.
- Provide environment variables in the terminal, IDE, and deployment environments.
- Protect secrets, rotate credentials, and handle missing or invalid configuration.
- Verify connectivity without exposing API keys in logs or source code.

## 1. Why Not Hardcode API Keys in Source Code?

An API key allows the application to authenticate with an AI provider. If the key is leaked, unauthorized parties can consume quota, incur costs, or access resources within that key's scope. Writing the key directly in Java code, `application.yml`, committed configuration files, or examples pushed to a repository creates a lasting risk: the secret can remain in Git history even after being deleted in a later commit.

Separate these three concepts:

| Concept | Example | Purpose |
|---|---|---|
| Credential | Provider-issued API key | Proves the application's access rights to the provider. |
| Spring Boot property | `spring.ai.openai.api-key` | Configuration key read by Spring AI / the provider starter. |
| Environment variable | `OPENAI_API_KEY` | Channel supplying the configuration value to the application process. |

The environment variable name does not have to match the Spring Boot property name. You can use a placeholder to bridge the two names. Another approach is naming environment variables according to Spring Boot's property binding rules, such as `SPRING_AI_OPENAI_API_KEY` corresponding to `spring.ai.openai.api-key`.

Never place API keys in browser-side JavaScript, mobile apps, HTML markup, URLs, CLI arguments saved in shell history, or error messages. Provider credentials must stay server-side and be supplied only to processes that actually need to call the provider.

## 2. Configure Spring AI with Placeholders

Suppose the application uses OpenAI and has added the corresponding Spring AI starter to the build. In `src/main/resources/application.yml`, declare the API key property using a placeholder:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

In this configuration:

- `spring.ai.openai.api-key` is the provider's credential property.
- `${OPENAI_API_KEY}` tells Spring Boot to read the value from the environment variable named `OPENAI_API_KEY`.
- `spring.ai.openai.chat.options.model` selects a chat model by a name supported by the provider.
- `OPENAI_CHAT_MODEL` lets you swap models across environments without editing the configuration file.

Property names and capabilities per provider depend on the starter and Spring AI version in use. For another provider, use the namespace and configuration documentation of its corresponding starter; do not copy `spring.ai.openai.*` to a different provider and assume it will work.

If the same model can be shared across environments, you can declare the model name directly in the configuration file since it is usually not a secret. If you want to allow a default value, placeholders support the form `${OPENAI_CHAT_MODEL:model-name}`. Do not set a dummy default value for an API key: missing credentials should fail loudly and visibly.

Another option is to omit placeholders and set environment variables directly matching the property names:

```text
SPRING_AI_OPENAI_API_KEY
SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL
```

Spring Boot uses relaxed binding rules to map environment variable names to configuration properties. This approach is helpful when you want to manage all configuration through the deployment environment. Do not declare both mechanisms simultaneously for the same property; multiple configuration sources can override each other and make finding the effective value harder.

## 3. Supply Environment Variables During Development

Environment variables are read from the process environment. Setting a variable in one terminal does not automatically make it visible in another terminal or in an already-open IDE. Supply the variables in the exact environment that launches the application.

### 3.1. Windows PowerShell

In the PowerShell window used to run the application:

```powershell
$env:OPENAI_API_KEY = "<ISSUED_API_KEY>"
$env:OPENAI_CHAT_MODEL = "<PROVIDER_SUPPORTED_MODEL_NAME>"
.\mvnw spring-boot:run
```

Or if the project uses the Gradle Wrapper:

```powershell
$env:OPENAI_API_KEY = "<ISSUED_API_KEY>"
$env:OPENAI_CHAT_MODEL = "<PROVIDER_SUPPORTED_MODEL_NAME>"
.\gradlew bootRun
```

Variables set with `$env:` are scoped to the current PowerShell process and child processes launched from it. Once you close the window, those variables are no longer present in that session. This is a convenient way to test locally without saving keys into project files.

### 3.2. Linux or macOS

In the terminal running the application:

```bash
export OPENAI_API_KEY="<ISSUED_API_KEY>"
export OPENAI_CHAT_MODEL="<PROVIDER_SUPPORTED_MODEL_NAME>"
./mvnw spring-boot:run
```

With the Gradle Wrapper, use `./gradlew bootRun`. The `export` command applies to the current shell and child processes launched from that shell.

Do not take screenshots or share terminal windows showing key values. When verifying that a variable is set, check for the variable's presence without printing the secret value to the screen or logs.

### 3.3. Configuration in an IDE

When running the application from IntelliJ IDEA, Eclipse, or another IDE, the application process is usually spawned by the IDE rather than an open terminal. Therefore, variables set in a separate terminal may not be visible to the IDE.

In the IDE's Run/Debug configuration:

1. Open the run configuration for the Spring Boot application.
2. Locate the Environment variables or runtime environment section.
3. Add `OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` with their corresponding values.
4. Save the configuration locally for personal use, or use your IDE/team's secret mechanism if available.
5. Restart the application so the process picks up the new values.

Avoid committing personal run configuration files if they contain secrets. Variable names and non-secret settings can be documented in onboarding guides so every team member sets them up consistently.

## 4. `.env` Files and Environment-Specific Configuration

Many development tools support `.env` files using `VAR_NAME=value` syntax. However, Spring Boot does not automatically load a `.env` file just because it resides in the project root directory. A runner tool, IDE plugin, Docker Compose, or dotenv library may load it, but that is behavior of the external tool rather than Spring Boot's default behavior.

Example local `.env` file contents:

```dotenv
OPENAI_API_KEY=<ISSUED_API_KEY>
OPENAI_CHAT_MODEL=<PROVIDER_SUPPORTED_MODEL_NAME>
```

If the project chooses to use `.env`, clearly identify which component reads the file and converts the name/value pairs into the process environment. Do not assume that `${OPENAI_API_KEY}` reads `.env` directly on its own.

If storing a `.env` file on a development machine, add files containing secrets to `.gitignore`, for example:

```gitignore
.env
.env.*
!.env.example
```

The `.env.example` file should contain only variable names and sample values that cannot authenticate:

```dotenv
OPENAI_API_KEY=
OPENAI_CHAT_MODEL=
```

Never copy real keys into `.env.example`, documentation, screenshots, or sample config files. `.gitignore` rules do not untrack a file already tracked by Git; if a secret was ever committed, scrub it from history/distribution pipelines per your team's security workflow and revoke or rotate the key immediately.

Spring Boot also supports profile-based configuration such as `application-dev.yml` or `application-prod.yml`. Profiles can vary models, timeouts, or other non-secret options. For credentials, continue using environment variables or a secret store supplied by the deployment environment; avoid creating profile files with real keys and committing them.

## 5. Supply Credentials in Deployment Environments

In production, environment variables are usually managed by the deployment platform or a secret management system. The general workflow is:

1. Create dedicated credentials per application or environment at the provider.
2. Store the credentials in a secret manager or the deployment platform's secret store.
3. Grant least-privilege secret read permissions to the workload/identity running the application.
4. Map the secret to an environment variable or configuration source supported by Spring Boot.
5. Restart or redeploy the workload so the process receives the updated configuration.
6. Monitor authentication errors and usage costs without writing credential values to logs.

A Docker Compose configuration example can reference environment variables from the host running Compose:

```yaml
services:
  spring-ai-app:
    image: spring-ai-app:latest
    environment:
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      OPENAI_CHAT_MODEL: ${OPENAI_CHAT_MODEL}
```

Compose commands and variable loading must be executed in an appropriate deployment environment. The `environment` configuration above passes values into the container; it does not make a secret secure by itself. For production, pull values from the platform's secret mechanism instead of placing keys directly inside a Compose file stored in Git.

Docker Compose's `env_file` can be convenient for development, but the referenced file is still a file containing secrets that must be protected. For Kubernetes or cloud platforms, use Secrets / secret managers along with the RBAC, encryption, auditing, and rotation mechanisms provided by the platform. Restrict the number of people and workloads allowed to read credentials.

## 6. Protect and Manage the API Key Lifecycle

Credentials must be managed as security assets:

- **Least privilege:** create dedicated keys per application or environment if supported by the provider; grant only necessary scopes and spend limits.
- **Environment isolation:** never share keys across development, staging, and production. Separation limits the blast radius if one environment is compromised.
- **Storage:** prefer a secret manager or the platform's built-in secret store. Avoid storing plaintext secrets in files on personal machines.
- **No logging:** never log the full environment, configuration objects, `Authorization` request headers, URLs containing keys, or exceptions embedding authenticated requests.
- **Never expose to clients:** the backend calls the provider and holds the credentials; the frontend only calls your application's API.
- **Rotation:** generate a new key, update the secret store, roll out processes using the new key, verify operation, and revoke the old key per the provider's workflow.
- **Leak response:** revoke an exposed key as soon as possible, review usage/billing history, audit where the key appeared, and issue a replacement credential.

Environment variables separate configuration from source code, but they do not automatically make secrets completely safe. Anyone with access to the process, host, deployment config, or memory dumps might still reach the values. Therefore, combine access controls, secret stores, safe logging, and usage monitoring.

## 7. Verify Configuration and Troubleshoot Errors

When the application fails to call the provider, inspect in this order:

| Symptom | Possible cause | How to check |
|---|---|---|
| Placeholder is not resolved | Environment variable is not supplied to the process or variable name is misspelled. | Check the placeholder name and variable presence in the exact terminal/IDE/container running the app; do not print key values. |
| Authentication error or HTTP 401/403 | Wrong key, revoked key, missing permissions, or wrong account/project. | Verify credential status and permissions at the provider; re-issue via the secret store if needed. |
| Cannot create `ChatModel` | Missing provider starter, wrong property namespace, or invalid configuration. | Check dependencies, property names for your Spring AI version, and startup logs with secrets masked. |
| Model not found or unauthorized | Wrong model name or credential lacks permission to use that model. | Cross-check model ID and project/provider permissions. |
| Works in terminal but fails in IDE | IDE does not see variables set in a separate terminal. | Configure variables in Run/Debug or launch the IDE from an environment where variables are set. |
| Works locally but fails in container | Variables exist only on the host and were not passed into the container or workload. | Check container/workload environment or secret configuration and restart the workload after updating. |

If a required placeholder has no value, Spring may report an error during configuration loading or bean initialization depending on when the property is bound. Let the application fail clearly when required credentials are missing rather than silently falling back to a dummy key or invalid default.

Do not dump environment variable contents into logs for diagnostics. You can verify a variable exists via a boolean check, inspect bound property names without displaying values, or review filtered error messages. Do not enable TRACE/DEBUG logging for provider requests in production without verifying that sensitive headers and payloads are properly masked.

## 8. Testing Without Real Secrets

Not every test needs to call the live provider. Separate testing layers:

| Test type | Objective | Needs a real API key? |
|---|---|---|
| Application logic unit tests | Test prompts, response handling, validators, and error handling with mocks/fakes. | No. |
| Configuration tests | Test property names, placeholders, profiles, and binding. | Usually no; dummy values can be used in the test environment. |
| Provider integration tests | Verify real authentication and model invocation. | Yes, but use a dedicated key, low quota, and a controlled environment. |
| Post-deployment smoke tests | Confirm configuration and connectivity in a bounded way. | May be needed; protect the endpoint and avoid continuous model calls. |

For example, a service unit test can mock `ChatModel` to return a pre-built `ChatResponse`. That test verifies application logic without needing a key or incurring model costs. Integration tests calling the real provider should be categorized separately to avoid running automatically in every build cycle when doing so incurs cost or external network dependencies.

Do not use liveness endpoints to repeatedly call the model. Calling the provider inside health checks can generate costs, trigger rate limits, and mark the application unhealthy during brief provider outages. If provider-dependent readiness is needed, design bounded checks and weigh the impact on the application's ability to serve other features.

## 9. Complete Setup Workflow

A local setup workflow can follow these steps:

1. Add the provider starter compatible with your Spring AI version and configure project dependency management.
2. Declare provider properties in `application.yml`, referencing the API key via `${OPENAI_API_KEY}`.
3. Obtain an API key from an approved source and supply it to the terminal or IDE Run/Debug configuration.
4. Provide a valid model name via `OPENAI_CHAT_MODEL` or declare the non-secret value in the configuration file.
5. Start the application and check startup logs for configuration errors, ensuring logs contain no credentials.
6. Run a controlled integration test or bounded smoke test to confirm the provider accepts the credentials.
7. Clear the key from the shell session when finished if no longer needed; if a key shows signs of exposure, revoke and rotate it.

Before deploying, confirm secrets are stored in an appropriate vault, read permissions are restricted, variables are supplied to the right workload, and key rotation has been tested. Each environment should have its own configuration that can be updated without editing or repackaging source code.

## 10. Security Checklist for Spring AI Configuration

- [ ] Provider starter and property namespace match the Spring AI version in use.
- [ ] API key is sourced from an environment variable or secret store.
- [ ] No real credentials exist in source code, Git, sample files, or documentation.
- [ ] Environment variables are supplied to the exact target process (terminal, IDE, or container).
- [ ] Model name and options are supported by the provider.
- [ ] Credentials are isolated per environment with least-privilege permissions.
- [ ] Logs do not print API keys, `Authorization` headers, or full sensitive configuration dumps.
- [ ] Unit tests do not require real keys; integration tests use dedicated, rate-limited credentials.
- [ ] Key rotation and revocation procedures are in place when needed.
- [ ] Frontend neither receives nor stores provider credentials.

When environment variables and secret stores are used properly, a Spring Boot application can keep its source code stable while credentials and provider options are managed per environment. This is a necessary setup step for using `ChatModel`, `ChatClient`, and Spring AI features in a controlled, deployable, and safer way.

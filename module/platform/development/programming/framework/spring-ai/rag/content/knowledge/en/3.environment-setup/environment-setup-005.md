# Configuring Credentials, Endpoints, and Profiles Outside Source Code

## Why Separate Configuration from Source Code?

A Spring AI RAG application typically connects to multiple services: a chat model, an embedding model, a vector store, a metadata database, and document sources. Each environment—development, testing, and production—may use different endpoints, models, accounts, or access permissions.

If you hardcode API keys, passwords, internal URLs, or model names directly into source code, every environment change may force you to modify and repackage the application. Sensitive information can also easily leak into Git, logs, build artifacts, or container images. When a key is exposed, revoking it and identifying where it was used becomes much harder.

Spring Boot supports **externalized configuration**: the application reads settings from multiple external sources such as configuration files, environment variables, command-line arguments, and secret management systems. Spring AI leverages Spring Boot's configuration mechanism to receive credentials, endpoints, and options for models or vector stores.

The goal is for the exact same application artifact to run across multiple environments using configuration supplied at deployment time. For the **SPRING_AI_RAG** module, this organization lets you switch endpoints, models, and connection details without putting secrets into source code, while laying the groundwork for managing access control, pipeline observability, and cost control.

## Types of Configuration to Manage

Routine operational configuration should be distinguished from credentials.

| Configuration Type | Examples | Characteristics |
|---|---|---|
| Credentials | API keys, database passwords, access tokens | Secret; must restrict which users and processes can read them |
| Endpoints | URLs for chat, embedding, vector store, database services | Can vary by environment; must verify trusted sources |
| Profiles | dev, test, staging, prod | Select the appropriate configuration group at startup |
| Model options | Model name, timeout, token limits, generation parameters | Can vary by environment capacity and budget |
| RAG settings | Top K, similarity threshold, context limits | Should be evaluated and tuned based on retrieval quality |

An application may use multiple separate credentials. For instance, an API key for the chat model does not necessarily need permission to call the embedding model; a vector store account should also have minimal privileges on the schema or collection the application uses. Avoid using one shared admin key across all services.

## Where Does Spring Boot Read Configuration From?

Spring Boot aggregates properties from multiple sources. Commonly used sources in an application include:

- **Packaged configuration files:** application.yml provides non-sensitive default values.
- **External configuration files:** application-dev.yml, application-prod.yml, or files in a configuration directory managed by the deployment environment.
- **Environment variables:** supply endpoints, profiles, and secrets injected into the process by the deployment platform.
- **Command-line arguments:** override specific properties for a single run or specific task.
- **Dedicated secret sources:** secret managers, container platform secret stores, or mounted files with restricted read permissions.

Configuration sources have different precedence levels. Typically, command-line arguments override values from configuration files; environment variables can also override file values. Consult the exact precedence order for your Spring Boot version and configuration source types whenever a property is declared in multiple places.

Spring Boot supports relaxed binding to map property names across YAML, system properties, and environment variables. With placeholder properties, the application can reference environment variable names standardized by the deployment team, such as OPENAI_API_KEY, without writing secret values into files.

Note: Spring Boot does not automatically load every file named .env the way some JavaScript tools do. If you choose to use a .env file, you must have an explicit mechanism to inject its values into the process environment or integrate an appropriate library; do not assume the file will be read automatically.

## Declaring Placeholders in application.yml

You can keep the configuration structure in application.yml and require sensitive values to come from environment variables. The following example uses Spring AI's OpenAI integration; verify namespaces and property names against the Spring AI version and provider your project uses.

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
  # Example for an application using a JDBC database; vector store settings differ by provider.
  datasource:
    url: ${VECTOR_DB_JDBC_URL}
    username: ${VECTOR_DB_USERNAME}
    password: ${VECTOR_DB_PASSWORD}
~~~

In the configuration above:

- OPENAI_API_KEY is the authentication key provided by the environment.
- OPENAI_BASE_URL specifies the model service endpoint. The default value shown is the OpenAI service endpoint; when using an API-compatible server or internal gateway, set the appropriate URL.
- OPENAI_CHAT_MODEL specifies the model the application will call.
- The VECTOR_DB_* variables provide database connection details for the vector store or related data.

Placeholder syntax takes the form ${VAR_NAME:default-value}. The part after the colon is the default value if the variable is unset. For credentials, it is generally best to omit default values so the application fails fast when configuration is missing. Do not put fake API keys or default passwords into packaged files just to make the application start up.

Endpoints must belong to domains or networks approved by your organization. When connecting over the network, prefer HTTPS and verify certificates properly. Never allow end users to pass arbitrary URLs to override model or retriever endpoints; doing so can introduce SSRF vulnerabilities or cause data to be sent to unintended services.

## Supplying Environment Variables When Running the Application

Environment variables are inherited by the process from its launch environment. This is a convenient approach for local development, containers, and deployment platforms.

### On Windows PowerShell

You can set variables in the current PowerShell window before running the application:

~~~powershell
$env:OPENAI_API_KEY = "<provider-issued-api-key>"
$env:OPENAI_BASE_URL = "https://api.openai.com"
$env:OPENAI_CHAT_MODEL = "<model-name>"
$env:VECTOR_DB_JDBC_URL = "jdbc:postgresql://localhost:5432/rag"
$env:VECTOR_DB_USERNAME = "<database-user>"
$env:VECTOR_DB_PASSWORD = "<database-password>"
$env:SPRING_PROFILES_ACTIVE = "dev"

.\mvnw.cmd spring-boot:run
~~~

Variables set this way are scoped to the current PowerShell process and processes launched from it. When the window closes, that window's environment ends. This approach works well for local experimentation, though you should never write real secrets into scripts that get committed or shared.

### On Linux or macOS

You can export variables in the shell before launching:

~~~bash
export OPENAI_API_KEY="<provider-issued-api-key>"
export OPENAI_BASE_URL="https://api.openai.com"
export OPENAI_CHAT_MODEL="<model-name>"
export VECTOR_DB_JDBC_URL="jdbc:postgresql://localhost:5432/rag"
export VECTOR_DB_USERNAME="<database-user>"
export VECTOR_DB_PASSWORD="<database-password>"
export SPRING_PROFILES_ACTIVE="dev"

./mvnw spring-boot:run
~~~

In CI/CD or production environments, configure variables in the platform's secrets management section. Pipelines should pass secrets only to the jobs or services that need them, restrict read permissions, and avoid printing values to logs.

If you change an environment variable after the application has started, the running process will not normally pick up the new value automatically. You must restart the application or use a separately designed and controlled dynamic configuration refresh mechanism.

## Organizing Configuration by Profile

Spring profiles let you select groups of settings per environment. A common organization is keeping shared defaults in application.yml, then creating application-dev.yml, application-test.yml, and application-prod.yml for environment-specific differences.

For example, application.yml can contain shared properties:

~~~yaml
spring:
  application:
    name: rag-service
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

application-dev.yml can define values tailored for development:

~~~yaml
logging:
  level:
    org.springframework.ai: DEBUG

app:
  rag:
    top-k: 3
    similarity-threshold: 0.65
~~~

application-prod.yml can enforce stricter operational limits:

~~~yaml
logging:
  level:
    org.springframework.ai: INFO

app:
  rag:
    top-k: 5
    similarity-threshold: 0.72
~~~

The app.rag properties in the example are application-specific configuration; to use them, map them to an appropriate configuration class, such as via @ConfigurationProperties. They are not built-in Spring AI properties.

Activate a profile via an environment variable:

~~~bash
export SPRING_PROFILES_ACTIVE=dev
~~~

Or pass an argument at launch:

~~~bash
./mvnw spring-boot:run -Dspring-boot.run.arguments="--spring.profiles.active=dev"
~~~

In production, the deployment platform should select the appropriate profile rather than hardcoding a profile in source code. Avoid putting real credentials into application-dev.yml or application-prod.yml and committing them to Git. Profile files should contain non-sensitive environment differences or placeholders pointing to secret sources.

## Placing Configuration Files Outside the Artifact

When configuration needs to be managed as files, you can place files in a directory outside the project or outside the JAR. Spring Boot looks for configuration in default locations, including certain classpath locations and the current working directory such as ./config. External files can override defaults packaged inside the application.

Example deployment directory structure:

~~~text
rag-service/
  rag-service.jar
  config/
    application.yml
    application-prod.yml
~~~

You can instruct Spring Boot to read an additional configuration directory using the SPRING_CONFIG_ADDITIONAL_LOCATION environment variable. For example:

~~~bash
export SPRING_CONFIG_ADDITIONAL_LOCATION=file:/etc/rag-service/
export SPRING_PROFILES_ACTIVE=prod
java -jar rag-service.jar
~~~

The additional path must exist and be readable by the process. With location-based file settings, pay attention to trailing slashes on directory paths and the file: prefix syntax per the Spring Boot documentation. When using additional-location, specified paths are added to the default set of configuration locations; if you want to completely replace the default locations, use Spring Boot's corresponding location mechanism.

External configuration files may still contain plaintext secrets. Therefore, restrict OS-level read permissions, avoid baking the files into container images or repositories, and use a secret manager when the environment requires centralized key lifecycle management.

## Loading Secrets from Mounted Files

In containers or orchestrated environments, the platform can mount each secret as a separate file. Spring Boot supports config trees to map filenames to configuration property names.

For example, a secret directory is mounted at /run/secrets and contains a file named spring.ai.openai.api-key whose content is the API key. You can declare:

~~~yaml
spring:
  config:
    import: optional:configtree:/run/secrets/
~~~

Spring Boot maps the filename to the property name and the file content to the value. This keeps secrets out of application.yml. The optional keyword lets the application continue if the directory does not exist; for mandatory secrets in production, consider omitting optional so the application halts when required configuration is missing.

Filenames inside a config tree must match the exact property names used by the integration library. Also verify file read permissions, how the platform updates secrets, and whether the application requires a restart to pick up a new version.

## Managing Endpoints for Chat, Embeddings, and Vector Store

A RAG application may call several different services. Do not assume all services share a single base URL or single credential.

| Component | Typical Configuration Needed | Points to Verify |
|---|---|---|
| Chat model | API key, base URL, model name, timeout | Endpoint matches provider, model is accessible and supports required features |
| Embedding model | Credential, endpoint, embedding model | Vectors are produced in the same embedding space as indexed data |
| Vector store | Host/port or JDBC URL, database, username, password, TLS | Correct schema/collection, least-privilege permissions, and secure connection |
| Document sources | Endpoint, token, or file/object storage access permissions | Only ingest approved sources and enforce appropriate read permissions |

When changing the embedding model, consider compatibility with stored vectors. Different embedding models can produce vectors with different dimensions or representation spaces. Switching models typically requires regenerating embeddings and re-indexing data; merely changing the model name in configuration while continuing to query old vectors can yield wrong or incompatible search results.

Endpoints also determine where data is sent. If using an internal gateway, verify that the gateway handles data, authentication, and logging according to organizational policy. Do not automatically fail over to an external fallback endpoint when an internal endpoint fails without an explicit decision on data-sharing permissions.

## Validating Configuration at Application Startup

An application should detect missing or invalid configuration as early as possible. You can verify conditions such as:

- The active profile matches the deployment environment.
- Required API keys are provided and non-empty.
- Endpoints have valid schemes and hosts on an allowlist.
- Model names are declared and the account has permission to use them.
- Database URLs, schemas, and vector store access permissions are valid.
- Timeouts and resource limits have reasonable values.

You can use validation on @ConfigurationProperties classes for application-managed properties. For Spring AI-managed provider configurations, rely on the library version's validation and error messages, while adding appropriate connectivity checks. Do not print API keys or passwords in error messages.

A health check should clearly define what it verifies. Checking that the process started successfully does not prove that the model endpoint, embedding service, and vector store are all reachable. You can expose a readiness check or lightweight connectivity check, while avoiding high-frequency calls to paid models just for status polling.

## Protecting Credentials and Configuration

Credentials grant access to services. If an API key leaks, others can consume quota, read, or alter data depending on the key's permissions. Apply the following principles throughout the deployment lifecycle:

1. **Never commit secrets:** add local configuration files containing secrets to .gitignore, while remembering that .gitignore does not remove secrets already committed. If a key was pushed to a repository, revoke or rotate the key and clean history per organizational procedure.
2. **Enforce least privilege:** create separate credentials per application, environment, and service; restrict permissions, network scope, and usage quotas.
3. **Manage lifecycles:** set expiration dates if supported by the service, and maintain rotation and revocation processes when personnel or workloads change.
4. **Redact data in logs:** never log API keys, passwords, tokens, Authorization headers, prompts, or sensitive documents in logs and traces. Also inspect debug logs from HTTP clients and integration libraries.
5. **Restrict configuration read access:** only responsible processes and operators should be able to read secret files or secret stores.
6. **Protect endpoints:** use TLS, verify certificates, and restrict allowed endpoints. Never take endpoints from RAG document contents or user input.
7. **Isolate environments:** use separate keys and databases for dev, test, and production so experiments do not impact production data.
8. **Secure management endpoints:** restrict access to endpoints exposing environment or configuration properties; they can reveal configuration structure and values if left unprotected.

When a secret is compromised, simply deleting it from the current file is not enough. Revoke or rotate the credential, audit logs and storage history, inspect for unusual usage, and deploy the new value through an approved secret channel.

## Common Configuration Errors

**Application starts with an empty API key.** The placeholder may point to a misspelled environment variable or one not passed to the process. Check the property name, variable name, and environment of the exact process running the application; do not print secret values to debug.

**Profile is not activated.** application-prod.yml will not be applied merely because the file exists. Activate the prod profile via SPRING_PROFILES_ACTIVE or the corresponding argument and verify the active profile.

**Endpoints are unexpectedly overridden.** An environment variable or command-line argument may have higher precedence than the YAML file. Inspect configuration sources and precedence order, and avoid declaring the same property in multiple places unnecessarily.

**Wrong endpoint used across environments.** A dev application might accidentally call production or send test data to a live service. Set endpoints per profile and validate allowed hosts before startup.

**Switched embedding model while keeping old vectors.** Vector spaces may be incompatible. Plan to regenerate embeddings, build a new index, and migrate in a controlled manner.

**Assuming .env files are read automatically by Spring Boot.** Spring Boot does not load this file automatically in its default configuration. Pass variables into the process or configure an explicit import mechanism.

**Updated a secret while the application keeps using the old value.** Processes typically retain configuration read at startup. Restart the application or use an explicitly designed refresh mechanism; do not assume every provider client updates credentials automatically.

## Key Takeaways

Spring Boot externalized configuration allows a Spring AI application to receive credentials, endpoints, and profiles from the deployment environment instead of embedding them in source code. Keep non-sensitive defaults in application.yml, use profiles to describe environment differences, and supply secrets via environment variables, mounted files, or a secret manager. Proper configuration must be paired with access controls, endpoint verification, connectivity checks, and log redaction; for RAG, manage chat models, embedding models, vector stores, and document sources independently to avoid sending data to unintended services.

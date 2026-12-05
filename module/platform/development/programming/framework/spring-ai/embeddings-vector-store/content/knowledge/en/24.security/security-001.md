# Managing API Keys, Vector Store Accounts, and Encrypted Connections

Spring AI applications typically connect to at least two external systems: the embedding model provider and the vector store. Each connection has its own identity, credentials, permissions, and trust boundaries. An exposed API key can incur costs or allow unauthorized parties to invoke the model; an overly broad database account can allow reading, modifying, or deleting the entire knowledge base; and a connection without certificate verification can be redirected to a spoofed server.

Therefore, vector application security must be designed end-to-end—from secret retrieval, provider authentication, database connectivity, and Document access authorization through to credential rotation. Spring AI provides abstractions for calling `EmbeddingModel` and `VectorStore`, while identity, secret, and TLS management still depend on Spring Boot, client SDKs, and the specific backend.

This lesson focuses on three asset groups: embedding provider API keys, vector store service accounts, and cryptographic material used to protect connections. The goal is for each component to have only the permissions it needs, for credentials to have a clear lifecycle, and for data never to traverse unauthenticated connections.

After this lesson, you will be able to:

- Identify assets and trust boundaries in the embedding and retrieval pipeline.
- Separate model API keys from database accounts and administrative privileges.
- Remove secrets from source code and committed configuration files.
- Use Spring Boot externalized configuration and configuration trees to load secrets.
- Create database roles following the principle of least privilege.
- Enable TLS and verify server certificates for vector store connections.
- Rotate, revoke, and audit credentials.
- Protect content, embeddings, metadata, and logs in a RAG system.
- Test scenarios involving expired credentials, invalid certificates, and over-privileged access.

## 1. Identifying Assets and Trust Boundaries

A typical pipeline follows this flow:

~~~mermaid
flowchart LR
    U[User or API caller] --> A[Spring Boot application]
    A -->|API key or workload identity| E[Embedding provider]
    A -->|DB account and TLS| V[VectorStore]
    A -->|Workload identity| S[Secret manager]
    O[Operator / migration job] -->|Separate admin credential| V
~~~

Boundaries to evaluate:

| Asset | Risk if exposed or modified | Primary control |
|---|---|---|
| Provider API key | Unauthorized model calls, unexpected costs, quota exhaustion | Secret manager, narrow scope, rotation, quota |
| Database username/password or token | Reading, modifying, or deleting vector data | Dedicated role, least privilege, short-lived credentials |
| TLS private key and client certificate | Client spoofing or traffic decryption/interception depending on key type | Secret storage, ACLs, rotation, and revocation |
| CA certificate/trust material | Trusting a rogue server if the trust store is altered | Issuer management and fingerprint verification |
| Original document content | Exposure of personal data, trade secrets, or internal information | Data classification, access control, encryption |
| Embeddings and metadata | Leakage of sensitive semantics, entities, or relationships | Permission limits, metadata minimization, at-rest protection |
| Queries and retrieved context | Information leakage via logs, traces, or telemetry | Redaction, retention, and access policy |
| Native clients and admin APIs | Bypassing the boundaries of the VectorStore abstraction | Adapter separation, service accounts, and auditing |

Embeddings are derived data from content. Vectors should not be treated as anonymized or non-sensitive data. Vectors and metadata can still reveal topics, entities, relationships, or information about the original documents.

### 1.1. Separating Three Types of Identities

At a minimum, a system should distinguish between:

1. **Model invocation identity**: the API key or workload identity permitted to call the embedding provider.
2. **Vector store runtime identity**: the application account used to search or write Documents.
3. **Administrative identity**: the migration or operator account permitted to create indexes, schemas, users, and policies.

Never use a single administrative credential for all three purposes. If a model API key is exposed, an attacker should not automatically gain database access. If a runtime account is compromised, it should not have permissions to create users, grant privileges, or drop databases.

### 1.2. Determining What Data Is Sent Externally

Before calling `EmbeddingModel`, determine what types of content are permitted to be sent to the provider:

- Public documents may be processed under standard policies.
- Internal documents must be classified and restricted according to contracts, data residency regions, and organizational policies.
- Personal data, authentication secrets, access tokens, and private keys should not be included in embedding requests without a valid requirement and specific safeguards.
- Metadata must also be reviewed; customer names, emails, contract IDs, or classification labels can be sensitive even if the content itself has been sanitized.

Include a redaction or minimization step before creating Documents and embeddings. Do not rely on vectors being unreadable as plain text to skip data controls.

## 2. Managing EmbeddingModel API Keys

Spring AI uses provider-specific properties. For example, with OpenAI, the general property is `spring.ai.openai.api-key`; embedding configuration can use `spring.ai.openai.embedding.api-key` to override the shared key. If the application uses multiple providers, each provider has its own credentials and endpoint.

Never put actual API key values in `application.yml`, `application.properties`, source code, `Dockerfile`, or committed files. Configuration files should only contain property names or placeholders.

### 2.1. Using Environment Variables for Deployment Environments

Example `application.yml`:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

The application receives `OPENAI_API_KEY` from the environment provided by the platform. The secret value is configured in the runtime's secret store or deployment pipeline. Never print environment variable values in logs for debugging.

For local environments, use the developer machine's dedicated secret mechanism or a secret manager. Never commit local files containing keys to Git; add those files to ignore rules and verify before committing.

### 2.2. Loading Secrets with Spring Boot Configuration Trees

Spring Boot supports the `configtree` prefix to read secret files mounted as a directory tree. For example:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
~~~

The platform can mount files such as:

~~~text
/run/secrets/
  spring.ai.openai.api-key
  spring.datasource.username
  spring.datasource.password
~~~

Each filename becomes a property key; the file contents become the value. This approach fits Kubernetes Secret volumes, Docker secrets, or environments with similar secret-mounting mechanisms. Read permissions on the directory and files must be restricted to the process that needs them.

If you use `configtree` for a secret, do not declare an extra placeholder for that same property. Choose a single clear configuration source to avoid accidentally overriding it with an old value.

### 2.3. Using a Secret Manager

For production environments, prefer a dedicated secret management service or the cloud platform's workload identity mechanism. A secret manager should support:

- Fine-grained read permissions per secret or secret version.
- Auditing which user or workload read a secret.
- Rotation, expiration, and revocation.
- Separation of development, staging, and production environments.
- Retrieving secrets at runtime startup or via a supported refresh mechanism.
- Managing metadata such as owner, purpose, consumer, and next rotation date.

Spring Cloud Vault and cloud provider integrations can inject secrets into the Spring `Environment`. Regardless of the tool used, secret access must be granted to the workload identity, not broadly to all developers or all services.

### 2.4. Do Not Confuse Externalized Configuration with Secret Encryption

Spring Boot supports externalized configuration, but Spring Boot itself does not automatically encrypt every property value stored in a file. Moving a password to a file outside the JAR does not automatically make that file secure. You must protect configuration sources with filesystem ACLs, a secret manager, volume encryption, and runtime access controls.

Avoid ways of passing secrets that easily leak them:

- Writing API keys directly in YAML or Java constants.
- Placing secrets in command-line arguments that may appear in process lists.
- Baking secrets into Docker build arguments or image layers.
- Printing the full `Environment`, request headers, or connection URLs into logs.
- Sending secrets through unapproved tickets, chats, or emails.
- Storing keys in test fixtures, screenshots, or CI artifacts.

## 3. API Key Scope and Lifecycle

API keys should be created separately per application, environment, and purpose. For example, a key used for production embeddings should not be used in experimental notebooks or unrelated batch jobs.

When supported by the provider, restrict:

- Allowed projects, organizations, or resources.
- Required models or API operations.
- Allowed IPs, networks, or workloads.
- Quotas and spending limits.
- Expiration validity periods.
- Responsible owner or team.

Not every provider supports every type of restriction. Apply the controls the provider actually offers and supplement them with egress policies, rate limits, and quotas at the application layer.

### 3.1. Secret Lifecycle

~~~mermaid
flowchart TD
    A[Create narrowly scoped credential] --> B[Store in secret manager]
    B --> C[Workload retrieves credential]
    C --> D[Monitor usage and expiry]
    D --> E{Due for rotation or signs of exposure?}
    E -->|No| D
    E -->|Yes| F[Create new credential]
    F --> G[Update secret and roll out]
    G --> H[Verify new connection]
    H --> I[Revoke old credential]
    I --> J[Audit and close lifecycle]
~~~

The lifecycle covers creation, provisioning, usage, rotation, revocation, and expiration. Secrets that are no longer used must be revoked, not merely deleted from configuration files.

### 3.2. API Key Rotation Procedure

When a provider allows multiple active keys simultaneously, you can perform zero-downtime rotation:

1. Create a new key with equivalent or narrower scope and quota.
2. Write the new key to the secret manager under a new version.
3. Roll out the application so instances pick up the new key.
4. Verify embedding requests succeed and confirm the provider records the new key.
5. Monitor authentication errors, quotas, and latency during the transition window.
6. Revoke the old key.
7. Review audit logs and confirm no workloads are still using the old key.

If the provider does not allow two keys to be active in parallel, plan a controlled cutover with rollback capability. Never delete the old key before confirming that all instances are using the new key.

### 3.3. Handling an Exposed Key

When a key is discovered in Git, logs, tickets, or a developer machine:

1. Revoke or disable the key at the provider as soon as possible.
2. Create a replacement key with minimal scope.
3. Update the secret manager, roll out, and verify requests.
4. Search for everywhere the old key appeared: commits, build logs, CI artifacts, shell history, traces, and backups.
5. Delete or restrict access to copies following the incident response procedure; rewriting Git history must be weighed carefully because it alters commits and affects other users.
6. Audit usage, IPs, models, timestamps, and anomalous charges.
7. Document the root cause, blast radius, and preventive measures.

Deleting the key string from the current file does not invalidate the old key. Only the provider can revoke the credential on their side.

## 4. Separating Vector Store Accounts by Role

Database connection accounts must reflect the exact responsibilities of each service.

| Identity | Permissions to grant | Permissions to avoid |
|---|---|---|
| Retrieval runtime | SELECT or required search permissions | CREATE ROLE, DROP, ALTER schema, index administration |
| Ingestion runtime | INSERT, UPDATE, DELETE on designated tables/collections | SUPERUSER, database admin privileges |
| Migration job | Create schemas, extensions, tables, and indexes within database scope | Sharing credentials with the API runtime |
| Operator | Manage users, backups, indexes, or clusters per task | Using this credential inside the application |
| Read-only analyst | Query approved data | Writing or deleting data |

Retrieval and ingestion can be combined if the application is small and there is a clear operational reason, but schema and cluster administrative privileges should still be separated from the runtime.

### 4.1. Least-Privilege Example with PostgreSQL/PGvector

Suppose the vector table resides in schema `rag`. The retrieval account only needs read access:

~~~sql
CREATE ROLE vector_reader LOGIN;
GRANT CONNECT ON DATABASE knowledge TO vector_reader;
GRANT USAGE ON SCHEMA rag TO vector_reader;
GRANT SELECT ON TABLE rag.vector_store TO vector_reader;
~~~

The ingestion account may need write permissions:

~~~sql
CREATE ROLE vector_ingest LOGIN;
GRANT CONNECT ON DATABASE knowledge TO vector_ingest;
GRANT USAGE ON SCHEMA rag TO vector_ingest;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE rag.vector_store TO vector_ingest;
~~~

Credentials are provisioned separately via a secret manager or database authentication mechanism. Do not place passwords in migration scripts or commits.

Runtime roles should not be superusers, database owners, or roles with CREATE privileges across all schemas. If a table uses specific sequences or functions, grant permissions only on those exact objects.

### 4.2. Separating Schema Migration from the Runtime Application

The PGvector integration can initialize extensions, tables, and indexes when `initialize-schema` is enabled. In production, let a migration job or DBA create extensions/schemas/tables/indexes using a controlled administrative account. The runtime application uses `initialize-schema=false` and receives only read/write privileges on existing objects.

This separation reduces the risk that a vulnerability in the runtime API could be exploited to alter the schema or install extensions. It also ensures schema changes have clear review, auditing, and rollback.

### 4.3. Redis ACLs

Redis can use ACL users instead of sharing a single default password across all workloads. Create dedicated users for the application and restrict:

- Key patterns the user is allowed to access.
- Commands required for search, reads, and writes.
- Unnecessary administrative command groups.
- Connections by environment and service.

Do not grant administrative commands such as `CONFIG`, `FLUSHALL`, or user/ACL manipulation to retrieval accounts. The required command list depends on the Redis version, Redis Search, and whether Hash or JSON data types are used; verify the actual commands used by the integration before applying ACLs.

Redis `AUTH` does not encrypt passwords in transit. You must enable TLS and peer verification; enabling a password without TLS still leaves credentials vulnerable to network eavesdropping.

## 5. Configuring Secure PGvector Connections

Spring AI PGVector uses JDBC and Spring Boot `DataSource`. Credentials must be loaded from a secret source, and the URL must enable TLS and verify the server certificate.

Example `application.yml`:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://pgvector.internal.example:5432/knowledge?sslmode=verify-full&sslrootcert=/run/secrets/postgres-ca.crt
    username: ${VECTOR_DB_USERNAME}
    password: ${VECTOR_DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: false
        schema-name: rag
        table-name: vector_store
~~~

In this example:

- `sslmode=verify-full` requires TLS, verifies the certificate chain, and verifies the server hostname.
- `sslrootcert` points to the trusted CA certificate.
- Username/password are supplied from a secret source.
- `initialize-schema=false` prevents the runtime from creating schemas automatically.

The hostname in the JDBC URL must match the name issued in the certificate. Do not switch arbitrarily to an IP address if the certificate lacks a matching SAN.

### 5.1. Distinguishing Encryption from Server Authentication

TLS has multiple levels:

| Configuration | Encryption | CA verification | Hostname verification |
|---|---:|---:|---:|
| No TLS | No | No | No |
| TLS with certificate validation skipped | Yes | No | No |
| verify-ca | Yes | Yes | No |
| verify-full | Yes | Yes | Yes |

With pgJDBC, `verify-full` is the appropriate choice for sensitive environments because it checks both the CA and the hostname. `sslmode=require` only ensures that a TLS connection is used; without proper CA validation, it is not equivalent to `verify-full`.

### 5.2. Client Certificates and Mutual TLS

In environments requiring two-way authentication, the database may require a client certificate. In that case:

- The server certificate is verified against the client's trust material.
- The client certificate is verified by the server against a trusted CA.
- The client's private key must be protected as a high-value secret.
- A certificate issuance, renewal, and revocation process is required.

Mutual TLS does not replace database authorization. After authenticating the connection, PostgreSQL still checks database roles and schema/table permissions.

## 6. TLS for Other Vector Stores

There is no single TLS property that applies to every integration. Each backend has its own client library, trust store mechanism, and property names.

| Backend | What to configure and verify |
|---|---|
| Redis | TLS on client connections, peer verification, ACL users, and CA trust |
| Elasticsearch/OpenSearch | HTTPS, CA trust, hostname verification, service account or API key |
| MongoDB Atlas | Driver-configured TLS, certificate validation, and database users |
| Couchbase | TLS for cluster connections, CA certificate, and RBAC user |
| Neo4j | Bolt TLS/encryption, trust strategy, and database user |
| Cassandra | Client-to-node TLS, truststore, optional client certificate, and CQL role |
| Pinecone/Weaviate Cloud | HTTPS endpoint, API key, and per-index/tenant permissions if supported by provider |
| Azure AI Search | HTTPS, API key or Microsoft Entra identity, and appropriate roles |
| Amazon Bedrock | HTTPS/TLS and scoped AWS IAM credentials or API keys |

Never disable certificate validation to work around connection errors. Check the CA chain, hostname, certificate expiration, system clock, and trust store configuration instead.

### 6.1. Spring Boot SSL Bundles

Spring Boot supports SSL bundles using JKS, PKCS12, or PEM to manage named trust material and key material. Bundles can be referenced by compatible integrations or retrieved as an `SSLContext` to configure clients.

Example PEM trust bundle:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        vector-store:
          truststore:
            certificate: file:/run/secrets/vector-store-ca.crt
~~~

This bundle only defines trust material. It does not automatically enable TLS for every `VectorStore` or every SDK. Check whether the specific integration/client supports SSL bundles or accepts an `SSLContext`, and configure it accordingly.

SSL bundle reload support also depends on the consumer. Do not assume replacing a certificate file will automatically update connection pools or every existing client. If a client does not support reloading, establish a safe client/pool recreation procedure.

### 6.2. TLS and Private Networks

TLS protects data in transit, but it does not replace network controls. You should:

- Place vector databases in private subnets or behind private endpoints when supported by the platform.
- Allow only the application subnet to connect to the required database ports.
- Restrict egress from the application to the embedding provider and secret manager.
- Never expose Redis, PostgreSQL, or vector databases directly to the Internet unnecessarily.
- Separate management endpoints from data endpoints.
- Use stable internal DNS so certificate hostname validation works reliably.

## 7. Protecting Content, Embeddings, and Metadata

API keys and TLS only protect identities and connections. Data inside the vector store still requires classification and access control.

### 7.1. Never Put Secrets in Documents

Before calling `EmbeddingModel`, detect and remove or mask:

- API keys, bearer tokens, session cookies.
- Database passwords and connection strings.
- Private keys and certificate private material.
- User passwords or recovery answers.
- Personal data unnecessary for retrieval purposes.

Do not put secrets into metadata for convenient filtering. Metadata is commonly returned alongside Documents and can be logged or sent into LLM context.

### 7.2. Authorization Must Be Enforced on the Server

Metadata filters such as `tenant_id` or `department_id` are useful for scoping retrieval, but client-supplied filters are not a security boundary. The backend service must obtain the tenant and permissions from the authenticated principal or policy engine, then construct the filter itself.

Do not allow users to submit raw filter expressions or native query DSLs. If the application uses a native client to query, the adapter must enforce the same authorization policy as the standard `VectorStore` path.

For data with strict isolation requirements, consider separate databases, schemas, indexes, namespaces, or dedicated roles rather than relying solely on metadata filters. Test cross-tenant queries, missing metadata, and documents without tenant tags.

### 7.3. Encryption at Rest

Encryption at rest is typically provided by the database, storage volume, or cloud KMS. Verify:

- Whether data files and volume snapshots are encrypted.
- Whether backups and replicas use the same encryption policy.
- Whether KMS keys have dedicated access controls and rotation procedures.
- Whether logs, exports, and temporary files contain content or embeddings.
- Whether data copies in test environments receive equivalent protection.

Encryption at rest does not stop someone with valid query privileges from reading data. Database roles, tenant authorization, auditing, and retention policies are still required.

## 8. Logging, Tracing, and Error Handling

Never log API keys, `Authorization` headers, passwords, full JDBC URLs containing credentials, or private keys. Pay special attention to debug logs from HTTP clients, JDBC drivers, Redis clients, and exceptions containing request details.

Operational logs should prioritize:

- Provider/backend and model/index name.
- Request ID or correlation ID.
- Timestamp, latency, retry count, and error code.
- Pseudonymized identity/role.
- Authorization outcome and denial reason.
- Secret version ID or credential reference, not the secret value.

If you need to log queries or retrieved content for debugging, apply redaction, sampling, restricted access, and short retention. Do not enable full request-body logging in production if bodies may contain internal documents.

Spring Boot Actuator and diagnostic endpoints must also be protected. Never expose endpoints that can reveal `Environment`, configuration properties, heap dumps, or request data to public networks.

## 9. Rotation Procedures for Database Credentials and Certificates

### 9.1. Rotating Database Passwords

If the database supports multiple login roles, use a dual-identity cutover:

1. Create a new role with the same least-privilege permissions as the old role.
2. Put the new credentials into the secret manager.
3. Roll out the application or recreate the connection pool to open connections with the new role.
4. Verify health checks, read queries, and ingestion writes.
5. Monitor the number of connections still using the old role.
6. Revoke the old role once all old connections have closed.
7. Record the timestamp, operator, and outcome.

Changing the password of the same role may affect new connection attempts while existing connection pools retain old sessions. Check the semantics of your database and pool; rotation must include refreshing connections.

### 9.2. Renewing TLS Certificates

Certificate replacement procedure:

1. Issue the new certificate with the correct SAN/hostname.
2. Update the trust store if the CA changed.
3. Install the new certificate on the server or client according to plan.
4. Test the handshake and hostname verification in staging.
5. Roll out clients/servers using a compatible strategy.
6. Confirm new connections use the new certificate.
7. Revoke or remove the old certificate once no dependencies remain.

If old and new CAs must coexist during a transition period, the trust store can temporarily contain both. Once all workloads have migrated, remove the old CA under a change record.

## 10. Consolidated Configuration Example for a Spring AI Application

The following example illustrates a configuration without inline secret values:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"

  datasource:
    url: jdbc:postgresql://pgvector.internal.example:5432/knowledge?sslmode=verify-full&sslrootcert=/run/secrets/postgres-ca.crt
    username: ${VECTOR_DB_USERNAME}
    password: ${VECTOR_DB_PASSWORD}

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
    vectorstore:
      pgvector:
        initialize-schema: false
        schema-name: rag
        table-name: vector_store
~~~

You can use environment variables or `configtree` for each property; avoid maintaining two sources that can override each other. CA certificates are not secrets in the credential sense, but their integrity must be protected because replacing a CA can trick a client into trusting a spoofed server.

In production:

- `OPENAI_API_KEY` only has permission to call the required models.
- `VECTOR_DB_USERNAME` and `VECTOR_DB_PASSWORD` belong to a runtime role, not a migration role.
- PostgreSQL requires TLS and hostname verification.
- The CA certificate is provided from a trusted source.
- The schema is created by a migration job with separate permissions.
- Egress and database ingress are restricted at the network layer.
- Logs do not contain keys, passwords, or sensitive document content.

## 11. Security Testing Checklist

| Test | Expected result |
|---|---|
| Startup when API key is missing | Fail fast or report a clear configuration error; do not fall back to an insecure default key |
| Expired or revoked API key | Request is rejected; error is handled without logging the key |
| Staging key used in production | Blocked by appropriate scope, policy, or quota |
| Runtime DB user attempts CREATE ROLE or DROP TABLE | Rejected |
| Retrieval user attempts INSERT/DELETE | Rejected |
| PostgreSQL connection with wrong CA certificate | TLS handshake fails |
| PostgreSQL connection with mismatched hostname | `verify-full` rejects the connection |
| Redis without TLS in a TLS-required environment | Connection is blocked by policy or network control |
| Cross-tenant query | Does not return Documents outside authorized scope |
| Native client bypassing metadata filter | Adapter still enforces mandatory authorization |
| API key rotation | New instances use the new key before the old key is revoked |
| DB password rotation | Connection pool is refreshed and the old role has no remaining sessions |
| Debug logs or Actuator | No secrets, headers, or sensitive content exposed |
| Backups and snapshots | Encrypted and access-restricted |

Test both happy paths and failure paths. A successful connection does not prove TLS verified the certificate; test with an invalid CA or hostname to ensure the client actually rejects it.

## 12. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Committing API keys to application.yml | Key persists in Git history and build artifacts | Use a secret manager and revoke exposed keys |
| Changing a key only in files without revoking the old key | Old credential remains usable | Revoke at the provider and audit usage |
| Using one key across all environments | Hard to isolate incidents and costs | Separate keys by app, environment, and purpose |
| Using a database admin account at runtime | One application bug can compromise the entire database | Separate runtime and migration roles |
| Enabling TLS without certificate validation | Traffic may be encrypted to a spoofed server | Verify both CA and hostname |
| Using Redis AUTH without TLS | Password can be sniffed over the network | Enable TLS, peer verification, and ACLs |
| Letting the application create schemas with admin privileges | Increases blast radius if runtime is compromised | Separate migration job, `initialize-schema=false` |
| Trusting tenant filters sent by the frontend | Users can alter filters to read other tenants | Build filters from authenticated server context |
| Treating embeddings as harmless data | Information leakage inferred from vectors/metadata | Classify and protect embeddings as derived data |
| Logging full requests for debugging | Secrets and sensitive documents leak into logs | Redaction and minimal metadata logging |
| Rotating passwords without refreshing connection pools | Instances keep old sessions or fail on reconnect | Plan rollout and pool lifecycle |
| Replacing a CA without checking client reload | New connections may fail or keep old trust | Check reload support and recreate clients when needed |

## Key Takeaways

- Protect API keys, database accounts, TLS private keys, certificates, content, embeddings, and metadata as distinct assets.
- Separate identities for model calls, vector store runtime, and migrations/operators.
- Use a secret manager, workload identity, or Spring Boot `configtree` to supply secrets; never commit secrets.
- API keys must have narrow scope, an owner, expiry, quotas, and a rotation/revocation process.
- Runtime database roles should only have permissions required for actual operations; schema migrations use a separate identity.
- TLS must verify both CA and hostname. With PostgreSQL, pgJDBC `verify-full` checks both the certificate chain and hostname.
- Redis `AUTH` does not encrypt credentials; TLS and ACLs are required.
- Spring Boot SSL bundles manage trust/key material, but each client must explicitly support the bundle.
- Metadata filters are generated by the server; never treat client-sent filters as an authorization boundary.
- Embeddings and metadata can still be sensitive; protect them at rest, in backups, in logs, and via access control.
- Test invalid certificates, revoked keys, over-privileged roles, and connection pool rotation.

## References

- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html): API key properties, embedding-specific keys, and provider configuration.
- [Spring AI – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): PGVectorStore configuration and schema initialization.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): environment variables, configtree, and secret volumes.
- [Spring Boot – SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): SSL bundles, JKS/PEM trust material, and SSLContext.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): least privilege, lifecycle, rotation, revocation, and TLS.
- [Redis Security](https://redis.io/docs/latest/management/security/): ACLs, authentication, and TLS.
- [pgJDBC – Using SSL](https://jdbc.postgresql.org/documentation/ssl/): sslmode, verify-ca, and verify-full.
- [PostgreSQL – SSL Support](https://www.postgresql.org/docs/current/libpq-ssl.html): CA verification, hostname verification, and client certificates.
- [Amazon Bedrock – API Keys](https://docs.aws.amazon.com/bedrock/latest/userguide/api-keys-reference.html): API key types, expiration, and API restrictions.
- [Amazon Bedrock – Data Encryption](https://docs.aws.amazon.com/bedrock/latest/userguide/data-encryption.html): data encryption in transit and at rest.

# Secrets Management

## 1. Secrets Management in Configuration DSLs

A Domain-Specific Language (DSL) used for configuration typically describes services, databases, network connections, workflows, technical accounts, and deployment parameters. Some configuration values can be public, while others grant access to critical systems or data—such as database passwords, API tokens, private keys, signing keys, and service credentials.

**Secrets management** is the process of creating, storing, distributing, using, rotating, revoking, and auditing those sensitive values throughout their lifecycle. The goal is to allow authorized components to use secrets when needed while minimizing their appearance in source code, repositories, logs, artifacts, caches, user interfaces, or unnecessary copies.

Example service configuration DSL:

~~~text
service "billing" {
    database {
        host = "db.internal"
        username = "billing_app"
        password = secret_ref("prod/billing/database-password")
    }

    payment_api {
        endpoint = "https://payments.example"
        token = secret_ref("prod/billing/payment-token")
    }
}
~~~

In this example, source code contains only references to secrets. At runtime, the workload uses its identity to retrieve values from a secret manager when needed. Passwords and tokens are never written directly into the DSL file.

Secrets management should be treated as part of configuration semantics and runtime architecture, not merely a string-masking utility. A secure DSL must define who may reference which secrets, when secrets are resolved, which components they may traverse, and how they are protected in storage and transit.

## 2. Distinguishing Configuration Data from Secrets

Not every configuration value is a secret. Accurate classification helps apply proportional safeguards.

### 2.1. Regular Configuration

Examples:

- Service names.
- Listening ports.
- Worker counts.
- Environment names.
- Public endpoint addresses.
- Timeout limits.
- Non-sensitive feature flag names.

These values can usually be stored in source control and printed in logs, subject to system policy.

### 2.2. Authentication Secrets

Examples:

- Passwords.
- API keys.
- Access tokens.
- Refresh tokens.
- Database credentials.
- Client secrets.
- Service account credentials.

These values allow a principal to prove identity or obtain access permissions.

### 2.3. Cryptographic Keys

Examples:

- Private keys used for digital signing.
- Data encryption keys.
- HMAC keys.
- Backup decryption keys.
- Certificate private keys.

Cryptographic keys have dedicated lifecycles and protection requirements. Certain keys should remain inside an HSM or KMS, permitting signing/encryption operations without ever exporting raw key material.

### 2.4. Other Sensitive Data

Some configuration values are not credentials yet remain sensitive: personal data, connection strings containing identifiers, internal hostnames, tenant details, or sensitive operational settings. Protection policies should be driven by sensitivity level rather than field names alone.

### 2.5. Secret Classification

Classification can be tiered by sensitivity:

| Tier | Examples | Recommended Handling |
|---|---|---|
| Public | Product name, public endpoints | Can be stored in source |
| Internal | Internal hostnames, project names | Restrict sharing by workspace |
| Confidential | Customer data, sensitive operational config | Access control and logging |
| Secret | Passwords, tokens, private keys | Secret manager, least privilege, auditing, rotation |

Tier names are illustrative. Organizations must define concrete policies and handling rules for each tier.

## 3. Why Secrets Should Not Be Placed Directly in DSL Source

Unsafe example:

~~~text
database {
    username = "billing_app"
    password = "p@ssword-value"
}
~~~

When a value is written inline, it can spread into many places:

- Git commits and repository history.
- Pull requests, code reviews, and local clones.
- Build logs and diagnostics.
- Generated source or bytecode.
- Container images and deployment bundles.
- Compiler or CI caches.
- Backups and snapshots.
- Screenshots, tickets, and support documentation.
- Telemetry or crash reports.

Deleting the password line in a newer version does not eliminate copies already present in history or artifacts. If a secret has been exposed, it must be revoked or rotated; editing source alone is insufficient.

### 3.1. Placeholders Are Not Protection

Replacing a password with a masked string like `********` in a UI does not secure the underlying value if source files, logs, or APIs still hold the real secret.

### 3.2. Encrypting Source Does Not Solve Everything

Encrypting an entire configuration file protects content at rest, yet the runtime must still decrypt it. If the decryption key sits beside the file or in the same repository, an attacker can obtain both. Moreover, decryption can leave secrets exposed in memory, logs, or process arguments.

### 3.3. Separating Configuration from Secret Values

Source should describe:

- Which secret is required.
- The secret identifier or logical path.
- Provider or namespace if needed.
- Version or reference policy.
- Expected data type.

The secret manager handles storing real values and granting access. This separation lets the same configuration run across environments without embedding credentials in source.

## 4. Secret References in a DSL

A configuration DSL can provide syntax for referencing secrets rather than accepting raw values.

### 4.1. Reference Functions

~~~text
password = secret_ref("prod/billing/db-password")
~~~

The `secret_ref` function produces a typed reference value, not an already-resolved password.

### 4.2. Explicit Structures

~~~text
password = secret {
    provider = "vault-prod"
    path = "billing/database"
    key = "password"
}
~~~

Explicit structures fit cases requiring provider, namespace, key, or version. However, the DSL should avoid letting authors arbitrarily embed credentials for accessing the provider itself.

### 4.3. Versioned References

~~~text
token = secret_ref(
    path = "prod/billing/payment-token",
    version = "7"
)
~~~

Version pinning makes builds or deployments reproducible. Alias references like `current` or `active` are convenient for automatic rotation, though two launches may resolve different values. Choose according to reproducibility requirements and update policies.

### 4.4. Typed References

The compiler can represent distinct reference types:

~~~text
SecretRef<String>
SecretRef<PrivateKey>
SecretRef<DatabaseCredential>
~~~

Distinct types separate secret references from ordinary strings. The semantic analyzer can verify that a password field receives an appropriate credential type and prevent arbitrary string concatenation on a `SecretRef`.

### 4.5. A Secret Reference Is Not a Secret Value

This distinction is essential:

| Component | Content | Can Be Stored in Source? |
|---|---|---|
| Secret reference | ID or path to locate secret | Usually yes, if it reveals no sensitive info |
| Secret value | Actual password, token, or key | No |
| Secret metadata | Version, expiry, owner, policy | Depends on sensitivity |
| Access credential | Identity used to call secret manager | Should not be embedded directly |

Even a path can reveal customer names, environments, or internal systems. Evaluate metadata against the threat model.

## 5. Secrets Management Architecture

A typical architecture separates DSL authoring, the compiler, the secret manager, and the runtime:

~~~text
DSL Source
   |
   | secret_ref("prod/billing/db-password")
   v
Parser / Semantic Analyzer
   |
   | retains SecretRef, does not fetch value
   v
Configuration Artifact
   |
   v
Runtime Workload Identity
   |
   | authenticate
   v
Secret Manager / KMS
   |
   | authorize + resolve
   v
Secret Value
   |
   v
Protected Runtime Use
   |
   v
Database / API / Signing Operation
~~~

Components:

- **DSL source:** stores configuration structure and secret references.
- **Compiler:** parses, type-checks, checks policies, and emits artifacts containing references.
- **Secret manager:** stores and distributes secret values.
- **Identity provider:** issues identities to workloads or users.
- **Policy engine:** determines which identity may read which secret.
- **Runtime resolver:** resolves references at the proper time.
- **Audit system:** logs which user or workload accessed a secret and when.

### 5.1. Keep Secrets Out of the Compiler When Possible

The compiler typically only needs to verify that references are structurally valid and match expected secret types. Fetching actual secret values should occur at runtime or in a separately controlled deployment step. This minimizes the number of systems needing read access to secrets.

### 5.2. Separation of Duties

Responsibilities can be separated:

- Developers create references.
- CI checks artifacts without needing to read all production secrets.
- Deployment controllers are granted access to fetch secrets for specific workloads.
- Runtimes receive only secrets required by their own services.
- Security administrators manage policies and keys.

Never use one all-powerful administrative credential across every stage.

## 6. Secret Managers and Secret Stores

A secret manager is a service or component dedicated to managing secret values, metadata, policies, versions, and lifecycles.

Common system options include:

- Cloud secret managers.
- Self-hosted vault services.
- Kubernetes Secrets combined with encryption and proper access controls.
- HSMs or KMS for cryptographic key operations.
- Internal secret stores integrated with an identity provider.

Choosing a specific product depends on platform and operational needs. Do not assume every secret store offers identical encryption, auditing, rotation, or access policy capabilities.

### 6.1. Capabilities to Evaluate

- Encryption at rest.
- Protection in transit.
- Client authentication.
- Authorization per secret path or resource.
- Versioning.
- Rotation and revocation.
- Audit logging.
- Replication and availability.
- Backup and recovery.
- APIs and SDKs.
- Rate limits and quotas.
- Multi-region or multi-tenant support.

### 6.2. Secret Stores vs. KMS

Secret managers typically store and distribute secret values. KMS focuses on managing keys and performing cryptographic operations. A system may use KMS to encrypt data stored inside a secret manager.

Not every private key needs to leave KMS. If only signing is required, the runtime can request KMS to sign a payload rather than downloading raw private keys into memory.

### 6.3. Availability

If the runtime needs secrets at startup, the secret manager becomes a critical dependency. Specify:

- Behavior when the provider is temporarily unreachable.
- Whether retries and backoff apply.
- Whether short-lived secret caching is enabled.
- Whether existing workloads keep running during provider outages.
- Whether new startups are blocked.

Caching improves availability while extending the window during which old secrets remain in use. Configure this trade-off deliberately.

## 7. Authentication and Workload Identity

The runtime must prove its identity before the secret manager grants data.

### 7.1. Avoid a Single Shared Master Credential

If every service shares one admin token, compromising one service exposes all secrets. Every workload should have its own identity with minimal permissions.

### 7.2. Workload Identity

Workload identity lets a service authenticate using a platform-issued identity, such as a service account, managed identity, or workload identity federation.

Illustrative model:

~~~text
service billing
    identity = "workload:billing-prod"
    secret_access = [
        "prod/billing/database-password",
        "prod/billing/payment-token"
    ]
~~~

This syntax is illustrative. The runtime uses an identity authenticated by the platform; never trust an identity string self-declared in DSL unless bound to a real verified identity.

### 7.3. Human Identity vs. Workload Identity

Users logging in to edit or deploy configuration do not necessarily share the identity used by the running application. Distinguish permissions for developers, CI jobs, deployment controllers, and service runtimes.

### 7.4. Short-Lived Credentials

Short-lived credentials shrink the window of exposure if leaked. Runtimes can obtain short-lived tokens from an identity provider instead of storing long-lived access keys.

### 7.5. Authentication Is Not Authorization

Authentication establishes who a principal is. Authorization decides which actions that principal may perform on which secrets. Both must be checked.

## 8. Authorization and Principle of Least Privilege

Secret access should be granted strictly on a need-to-know basis.

### 8.1. Least Privilege

A billing service should read only the secrets needed for billing operations. It does not need access to HR database credentials or signing keys belonging to other services.

### 8.2. Path-Based Policies

~~~text
allow identity "workload:billing-prod"
    read secret "prod/billing/*"

deny identity "workload:billing-prod"
    read secret "prod/payroll/*"
~~~

This is a hypothetical policy example. Production policies must clearly define wildcards, inheritance, explicit denies, and evaluation precedence.

### 8.3. Per-Environment Permissions

Development, staging, and production should use isolated namespaces or policies. Test credentials must never automatically grant access to production.

### 8.4. Action-Based Permissions

Actions can include:

- Create.
- Read.
- Update.
- Rotate.
- Revoke.
- Delete.
- List metadata.
- Manage policy.

Listing secrets can reveal system structure even without reading values. Grant list permissions separately as needed.

### 8.5. Runtime Permission Checks

Compilers can check policies statically if metadata is available, yet the runtime must still enforce live authorization when resolving secrets. Permissions may be revoked after compile time or vary across environments.

### 8.6. Multi-Tenancy

In multi-tenant systems, tenant A's secrets must never be accessible by tenant B workloads. Bind tenant identity into the authorization context and enforce checks in both API and storage layers.

## 9. Secret Lifecycle

Secrets have a lifecycle from creation until expiration and destruction.

~~~text
Create
  |
  v
Store securely
  |
  v
Grant access
  |
  v
Use
  |
  v
Rotate / Renew
  |
  v
Revoke
  |
  v
Expire / Destroy
~~~

### 9.1. Create

Secrets should be generated using an appropriate cryptographic random source or issued by an authoritative system. Never use guessable passwords or fixed values shared across environments.

### 9.2. Store

Secrets are stored in a secret manager or equivalent protected store. Access to storage and encryption keys must be tightly controlled.

### 9.3. Distribute

Secrets are delivered to workloads over authenticated, encrypted channels. Never send them over tickets, chat, or ordinary logs.

### 9.4. Use

Runtimes keep secrets only within the scope and duration needed. Avoid copying them into extra objects, temporary files, or global environment variables when safer options exist.

### 9.5. Rotate

Replace old values with new values through a controlled workflow. Coordinate provider and consumers to avoid downtime.

### 9.6. Revoke

Revoke access or invalidate old secrets when no longer permitted, compromised, or when the principal is decommissioned.

### 9.7. Destroy

Delete secrets and copies according to retention policies. Recognize that backups, replicas, or snapshots may still hold data for a retention period.

## 10. Secret Rotation and Updates

Rotation replaces secrets periodically or upon events to reduce risk if a credential leaks or ages.

### 10.1. Manual Rotation

Administrators generate a new value, update the secret store, deploy consumers, and revoke the old value. Procedures must confirm all consumers have switched over.

### 10.2. Automated Rotation

A secret manager can generate new credentials, update versions, and notify consumers. Automation reduces manual effort but requires well-designed retries, rollbacks, and state synchronization.

### 10.3. Overlap Periods

Some systems allow two credentials to remain valid simultaneously during transition:

1. Create new credential.
2. Permit both old and new.
3. Update consumers to new.
4. Confirm consumers switched.
5. Revoke old credential.

Not all systems support two active credentials at once. Without overlap, plan maintenance windows or alternative cutover strategies.

### 10.4. Rotation and Connection Pools

Database passwords may already be baked into open connections. Updating the password in the secret store does not automatically change existing open connections. Runtimes may need to open new connections, drain old pools, and close stale connections cleanly.

### 10.5. Dynamic Secrets

Some secret managers generate short-lived credentials on demand, such as database users with a TTL. Runtimes receive lease-bound credentials, use them within the lease window, and renew or re-acquire per policy.

### 10.6. Rotation vs. Reference Changes

If a reference targets a current alias, the resolved value can change without changing source. If a reference pins a version, configuration or deployment updates are required to advance versions. Define clear semantics.

## 11. Versioning, Pinning, and Reproducibility

Secret references can target a concrete version or a dynamic alias.

### 11.1. Version Pinning

~~~text
api_token = secret_ref(
    path = "prod/billing/payment-token",
    version = "12"
)
~~~

Pinning identifies the exact secret version expected by a deployment. It aids auditing and reproducibility, though rotation requires a configuration update.

### 11.2. Dynamic Aliases

~~~text
api_token = secret_ref(
    path = "prod/billing/payment-token",
    version = "current"
)
~~~

Aliases simplify rotation. However, the same artifact can resolve to different values at different times. Record the actual resolved version ID in deployment metadata—never the secret value itself.

### 11.3. Immutable Releases

For reproducible deployments, release manifests can record secret version IDs instead of secret values. When redeploying, the system can request that exact version if policy permits.

### 11.4. Revoked Versions

If a version was revoked due to compromise, pinning must never force the runtime to keep using it. Revocation policies must take precedence over reproducibility requirements.

### 11.5. Secret Metadata

Useful metadata includes owner, purpose, `createdAt`, `expiresAt`, version, rotation policy, and classification. Never store secret values in metadata.

## 12. Protecting Secrets at Rest and in Transit

Secret stores must protect data on disk, in backups, and in replicas.

### 12.1. Encryption at Rest

Encryption at rest reduces risk if storage media or backups are accessed without authorization. Encryption keys must be protected separately, ideally via KMS or HSM as required.

### 12.2. Envelope Encryption

Envelope encryption uses a data encryption key (DEK) to encrypt data, while the DEK itself is encrypted by a key encryption key (KEK) managed in KMS.

~~~text
Secret plaintext
      |
      | encrypt with DEK
      v
Encrypted secret

DEK
 |
 | encrypt with KEK in KMS
 v
Wrapped DEK
~~~

When decrypting, the system asks KMS to unwrap the DEK and uses the DEK to decrypt the secret. Separating data keys from master keys makes key rotation more flexible.

### 12.3. Encryption in Transit

Secrets must travel over authenticated, encrypted channels such as properly configured TLS. Verify server identities and never skip certificate validation.

### 12.4. Backups

Secret store backups contain sensitive data too. Encrypt them, restrict restore permissions, audit access, and test recovery procedures.

### 12.5. Replicas

Replication improves availability while increasing the number of places storing data. Protect every replica and maintain consistent deletion/revocation policies.

### 12.6. Secure Deletion

Deleting a record from a database does not necessarily erase all physical blocks, snapshots, or backups. Establish retention policies and cryptographic erasure where appropriate for the architecture.

## 13. Protecting Secrets in Compilers and Artifacts

The compiler is a critical boundary because it can create many copies of data.

### 13.1. Do Not Resolve Secrets During Parsing

Parsers should only create `SecretRef` AST nodes from source. They do not need to call the secret manager.

### 13.2. Never Embed Secrets in ASTs or IR

ASTs, IR, and generated code are frequently persisted, cached, or printed for debugging. If secret values enter those structures, they can be saved unintentionally.

### 13.3. Artifacts Retain References

Deployment artifacts should retain secret references and needed policy metadata. Only the runtime fetches actual values using its granted identity and permissions.

### 13.4. Compile-Time Secrets

Some builds require secrets, such as for artifact signing. When genuinely needed, use a signing service or KMS to perform the operation without exporting private keys. Restrict CI permissions and credential lifetimes.

### 13.5. Build Caches

Never place secret values into cache keys, cached outputs, or build logs. If a build output depends on a secret, examine whether the secret truly needs to affect build output or can move to runtime.

### 13.6. Generated Source

Never emit passwords or tokens into generated code, scripts, or rendered config files. If a target strictly requires materialized secrets, use a protected temporary location wiped per policy; prefer runtime injection.

## 14. Protecting Secrets at Runtime

Runtime is where secrets are usually resolved and consumed.

### 14.1. Just-in-Time Resolution

Fetching secrets close to when they are used minimizes memory exposure duration and supports picking up rotations. However, calling the provider on every operation adds latency and availability coupling. Choose timing and caching policies thoughtfully.

### 14.2. In-Memory Handling

Key principles:

- Minimize objects holding secrets.
- Do not retain secrets longer than needed.
- Never place secrets in exception messages.
- Avoid creating unnecessary string copies.
- Use clearable buffer APIs when appropriate.
- Do not assume garbage collection immediately erases sensitive data.

In Java, `String` is immutable and may linger in the heap until reclaimed; memory erasure is not guaranteed. When tight lifecycle control is needed, `byte[]` or `char[]` buffers cleared after use can be considered, though intermediate copies and JVM limitations still apply.

### 14.3. Environment Variables

Environment variables are a common config delivery channel, not a secret manager. Values can leak through process inspection, crash dumps, child processes, or tooling depending on OS and deployment setup.

If used, restrict process permissions, avoid logging the environment, and prefer workload identity or protected secret file mounts when supported by the platform.

### 14.4. Command-Line Arguments

Avoid passing secrets directly via command-line arguments whenever possible. Arguments appear in process listings, shell history, and orchestration tool logs.

### 14.5. Temporary Files

If temporary files are unavoidable:

- Create them inside directories with restricted permissions.
- Use unpredictable names without overwriting existing files.
- Keep them outside workspace or artifact directories.
- Delete them immediately after use.
- Protect filesystem backups and snapshots.

Deleting a file does not guarantee every storage-level copy disappears immediately.

### 14.6. Process Isolation

Workloads not needing secrets should not run with the same permissions or process context as workloads authorized to read secrets. Separating processes/containers and identities limits blast radius if a component is compromised.

## 15. Preventing Leaks via Logs, Diagnostics, and Telemetry

A common mistake is keeping secrets out of source yet logging resolved values.

### 15.1. Redaction

Before writing logs, the runtime should strip or mask sensitive fields:

~~~text
database.password = [REDACTED]
payment.token = [REDACTED]
database.host = db.internal
~~~

Redaction should be driven by type or sensitivity metadata rather than simply scanning field names for the word `password`. Tokens can appear in URLs, exceptions, or arbitrary payloads.

### 15.2. Structured Logging

Structured logging helps tag sensitive fields:

~~~text
{
    "event": "database_connection_failed",
    "service": "billing",
    "secret_ref": "prod/billing/database-password",
    "secret_value": "[REDACTED]"
}
~~~

Logging secret references also requires care because paths can reveal internal architecture. Opaque IDs or partial redaction may be used.

### 15.3. Exception Handling

Never concatenate secrets into exception messages. When a provider returns an error, log error codes, request IDs, and sanitized secret references rather than raw response payloads containing sensitive data.

### 15.4. Tracing

Trace spans may carry attributes. Apply the same redaction rules as logging; never attach credentials to span events or baggage.

### 15.5. Metrics and Labels

Never use secret values as metric labels. Labels are retained long-term and replicated across monitoring systems. Record secret type, provider, or status instead of values.

### 15.6. Crash Dumps

Heap dumps and core dumps can capture in-memory secrets. Control permissions for generating, storing, downloading, and retaining dumps. In sensitive environments, consider disabling or restricting dumps per policy.

## 16. Secrets in Editors, CLIs, and CI/CD

Development workflows are also potential leak channels.

### 16.1. Editors

Editors should display references, never fetch secret values merely for autocomplete or hover tooltips. If a value-preview feature exists, enforce explicit authentication and avoid saving values in history or telemetry.

### 16.2. CLIs

CLIs can accept secret references and delegate resolution to the runtime. Never ask users to paste tokens on the command line. Use device login, browser flows, or secret manager integration instead.

### 16.3. CI/CD

CI jobs should only access secrets needed by that specific job. Separate build, test, deploy, and production runtime credentials.

### 16.4. Masked Variables

Some CI platforms support masked variables, though masking only hides values in selected logs. It does not protect against malicious scripts, artifacts, process dumps, or overly broad permissions.

### 16.5. External Pull Requests

Never grant production secrets to pipelines executing untrusted code from forks or unapproved pull requests. A build script can read every secret granted to the job.

### 16.6. Build Logs

Avoid enabling debug flags that print full environments, HTTP headers, or request payloads. Test redaction along failure paths, not just happy-path logs.

## 17. Secret Scanning and Leak Detection

Secret scanning searches for patterns resembling credentials in repositories, commits, artifacts, or logs.

### 17.1. Pattern Scanning

Scanners can recognize:

- Provider-specific token formats.
- Private key headers.
- Connection strings embedding passwords.
- High-entropy strings.
- Known API key patterns.

Pattern scanning can produce false positives and cannot catch every secret. A clean scan never proves source is completely leak-free.

### 17.2. Push Protection

Repositories can block commits containing recognized secrets, reducing the chance of credentials entering Git history.

### 17.3. Historical Scanning

Scan commit history as well, since secrets may linger in older revisions even after the current file was fixed.

### 17.4. Artifact Scanning

Scan packages, container images, generated files, and build artifacts. Secrets can end up embedded inside binaries or rendered config files.

### 17.5. Incident Response Upon Detection

When a secret is found:

1. Identify the secret type and blast radius.
2. Revoke or rotate the credential.
3. Inspect audit logs for unauthorized access.
4. Remove or replace the content from current source.
5. Remediate history and artifacts per organizational procedure.
6. Identify the leak vector and add guardrails.

Never simply rewrite a commit or edit a file and keep using an old credential if exposure is possible.

## 18. Secret Tainting and Data Flow Control

An advanced compiler or runtime can track sensitive data across expressions.

### 18.1. Taint Labels

Values can carry labels:

~~~text
Public<String>
Internal<String>
Secret<String>
~~~

When an expression consumes a secret input, its result inherits the `Secret` label under propagation rules.

### 18.2. Sensitive Sinks

Restricted sinks can include:

- Loggers.
- Diagnostic messages.
- Telemetry.
- File output.
- Public API responses.
- Command-line output.
- Visualization labels.

The compiler or policy engine can warn or error whenever a `Secret` value flows into a forbidden sink.

### 18.3. Declassification

Certain transformations produce safer data, such as checking whether a secret exists or retrieving credential status without returning its value. Declassification must be explicitly defined and narrowly scoped.

### 18.4. Secret References in Expressions

Disallow concatenating a `SecretRef` with arbitrary strings, which could leak or materialize secrets in uncontrolled places. DSLs can require explicit resolution functions or allow passing references only to secret-compatible fields.

### 18.5. Limitations of Static Analysis

Static analysis can miss flows through plugins, native code, dynamic expressions, or runtime data. Taint tracking lowers risk but never replaces runtime access controls and redaction.

## 19. Secrets and Environment-Specific Configuration

A DSL is typically deployed across development, staging, and production.

### 19.1. Same Structure, Different References

~~~text
environment "development" {
    database_password = secret_ref("dev/billing/db-password")
}

environment "production" {
    database_password = secret_ref("prod/billing/db-password")
}
~~~

Each environment has its own secrets. Never copy production credentials into development just for testing convenience.

### 19.2. Environment Overlays

Base configurations can be combined with environment-specific reference overrides. Define merge order and ensure overrides cannot accidentally replace a secret reference with a plaintext value.

### 19.3. Environment Promotion

When promoting an artifact from staging to production, the artifact can retain logical secret names while the runtime resolves them under the production namespace. This avoids packaging secret values inside artifacts.

### 19.4. Configuration Drift

Dynamic aliases or updated secret versions can cause instances running the same release to resolve different values. Monitor resolved version IDs and rollout policies.

### 19.5. Separation of Duties

Developers may edit configuration without having read access to production secrets. Secret administrators manage credentials without necessarily modifying workflow logic. This separation reduces privilege abuse risk.

## 20. Dynamic Secrets, Certificates, and Key Management

Not every secret is a static string.

### 20.1. Dynamic Credentials

Secret managers can mint on-demand credentials with short lifetimes and scoped permissions. Runtimes receive a lease ID or expiry metadata for renewal and revocation.

### 20.2. Certificate Lifecycle

Certificates and private keys carry:

- Subject or service identity.
- Validity period.
- Issuer.
- Chain.
- Renewal policy.
- Revocation status.

Visualizers or validators can warn about expiring certificates without displaying private keys.

### 20.3. Non-Exportable Private Keys

When keys reside in an HSM/KMS, the runtime invokes signing or decryption via API. Key material never leaves the protected hardware/service boundary.

### 20.4. Key Rotation

When rotating encryption keys, older keys may still be needed to decrypt previously encrypted data while new keys encrypt new data. Data-encryption key rotation differs from service-password rotation; keep their semantics distinct.

### 20.5. Certificate Pinning and Trust Roots

If a DSL configures trust roots or certificate pins, establish update procedures to avoid outages when certificates change. Never embed private keys into source merely to establish trust.

## 21. Testing and Developing with Secrets

Test environments must never depend on production credentials.

### 21.1. Fake Secret Providers

In unit tests, a mock provider can return test values:

~~~text
secret_provider = fake {
    "test/billing/db-password" = "test-only-value"
}
~~~

Example values are strictly for tests and must never be reused in production.

### 21.2. Dedicated Test Credentials

Integration tests can use dedicated accounts with least privilege and short lifetimes. Revoke credentials or let leases expire after testing.

### 21.3. Never Snapshot Real Secrets

Golden files, snapshot tests, and fixtures must never contain real secrets. Use placeholders or stable references.

### 21.4. Testing Redaction

Trigger errors containing dummy secret inputs or simulated exceptions and verify that logs, diagnostics, traces, and outputs do not leak values.

### 21.5. Testing Rotation

Verify that consumers pick up new versions, connection pools refresh cleanly, old versions are revoked, and workloads recover when the provider is temporarily unavailable.

### 21.6. Testing Authorization

Test both permitted and denied paths:

- Workload with the right identity reads the right secret.
- Other workloads cannot read it.
- Production identities cannot be used in development.
- Unauthorized users cannot list or resolve secrets.
- Revoked identities are rejected.

## 22. Implementing a Secret Provider in Java

A Java runtime can decouple secret lookup from DSL execution using a provider interface.

### 22.1. Reference Model

~~~java
public record SecretReference(
        String provider,
        String path,
        String version
) {
}
~~~

The reference holds only location metadata. Never store secret values in this object.

### 22.2. Provider Interface

~~~java
import java.util.Optional;

public interface SecretProvider {
    Optional<SecretValue> resolve(SecretReference reference);
}
~~~

`SecretValue` is a dedicated controlled type that should never print its underlying value in `toString`.

### 22.3. Value Wrapper

~~~java
import java.util.Arrays;

public final class SecretValue implements AutoCloseable {
    private final char[] value;

    public SecretValue(char[] value) {
        this.value = value.clone();
    }

    public char[] copyForUse() {
        return value.clone();
    }

    @Override
    public String toString() {
        return "[REDACTED]";
    }

    @Override
    public void close() {
        Arrays.fill(value, '\0');
    }
}
~~~

This example illustrates scoping a buffer's lifetime. Overwriting an array does not guarantee every intermediate copy created by the JVM or underlying libraries is erased. Production APIs should minimize copying and clearly define ownership and closing responsibilities for `SecretValue`.

### 22.4. Runtime Resolution

~~~java
void connect(
        SecretProvider provider,
        SecretReference reference
) {
    try (SecretValue secret = provider.resolve(reference)
            .orElseThrow()) {
        char[] credential = secret.copyForUse();
        try {
            openDatabaseConnection(credential);
        } finally {
            java.util.Arrays.fill(credential, '\0');
        }
    }
}
~~~

This example assumes the database API accepts a `char` array. Many libraries accept only `String`; in such cases, evaluate `String` lifetime and exposure risks. Never write values to exceptions or logs.

### 22.5. Authorization Context

The provider should receive identity from an authenticated runtime security context rather than accepting an arbitrary identity string from DSL:

~~~java
public interface SecretProvider {
    SecretValue resolve(
        WorkloadIdentity identity,
        SecretReference reference
    );
}
~~~

The provider or secret manager must verify the identity's permissions for the specific reference. Compile-time checks do not replace access-time authorization.

### 22.6. Error Handling

Distinguish:

- Secret not found.
- Version not found.
- Access denied.
- Provider unavailable.
- Credential expired.
- Malformed response.

Messages may include sanitized secret references and request IDs, never raw response bodies or secret values.

## 23. Auditing and Observability

Secrets management requires answering who accessed which secret, when, and in what context.

### 23.1. Audit Events

An event can record:

- Principal or workload identity.
- Secret identifier or opaque resource ID.
- Action: read, rotate, revoke, policy change.
- Timestamp.
- Result: allowed or denied.
- Request/correlation ID.
- Source environment.
- Version ID when appropriate.

Never log secret values in audit logs.

### 23.2. Alerting

Alert when:

- An identity accesses secrets outside its normal scope.
- A service reads an unusual volume of secrets.
- A secret is read from an unexpected environment.
- Repeated access-denied events occur.
- A secret is nearing expiration.
- A key or certificate is revoked.
- A policy changes outside standard workflow.

### 23.3. Access Inventory

List which workloads consume which secrets. Inventories aid revoking old credentials and spotting orphaned secrets.

### 23.4. Rotation Status

Track current versions, migrated consumers, active leases, and when old credentials were revoked. Store this status separately from secret values.

### 23.5. Protecting Audit Logs

Audit logs need controlled read/write permissions, suitable retention, and tamper detection. If an attacker can erase access trails, audits lose trustworthiness.

## 24. Incident Response for Secret Leaks

When a secret leak is suspected, prioritize stopping ongoing access and determining scope.

General procedure:

1. Identify the secret, credential type, owner, and consumers.
2. Assess likelihood of unauthorized use.
3. Revoke or invalidate the old credential based on urgency.
4. Generate a new credential and distribute it over trusted channels.
5. Update workloads and confirm healthy operation.
6. Inspect audit logs, access history, and related systems.
7. Search for copies in repositories, CI logs, artifacts, backups, and telemetry.
8. Remediate history and artifacts per organizational policy.
9. Identify root cause and add preventive guardrails.
10. Document timelines, decisions, and impact scope.

### 24.1. Revoke First or Rotate First?

Ordering depends on overlap support and urgency. If a credential is actively abused, immediate revocation may outweigh availability. If dual active credentials are supported, create the new one, migrate consumers, and revoke the old one. Maintain runbooks per secret type.

### 24.2. Secrets in Git History

If a secret was committed, deleting the file in a later commit does not remove it from history, forks, or clones. History rewriting can reduce discoverability but never replaces rotation.

### 24.3. Secrets in Images and Artifacts

Published artifacts may be mirrored or cached. Identify storage locations and revoke access if necessary. Embedded secret values cannot be secured merely by releasing a new manifest.

### 24.4. Incident Evidence

Preserve audits and logs needed for investigation without copying raw secret values into incident reports. Reference secret IDs, version IDs, and access trails.

## 25. Common Mistakes

### 25.1. Writing Passwords Inline in DSL

Source gets committed, reviewed, copied, and retained long-term. Use secret references and let the runtime resolve values.

### 25.2. Treating Environment Variables as a Secret Manager

Environment variables are only a delivery channel. They do not inherently provide versioning, rotation, authorization, auditing, or revocation.

### 25.3. Using One Privileged Credential Across Workloads

Shared credentials widen blast radius. Issue distinct identities and policies per service, environment, and purpose.

### 25.4. Resolving Secrets in the Compiler

This forces compilers and CI to hold secret read permissions and risks embedding values into ASTs, IR, caches, or generated artifacts. Resolve at build time only with explicit justification and dedicated controls.

### 25.5. Logging Full Requests or Exceptions

Secret provider responses or connection strings can contain credentials. Use structured logging, redaction, and safe error codes.

### 25.6. Failing to Rotate Secrets

Long-lived credentials expand an attacker's window if exposed. Establish rotation policies and monitor consumers.

### 25.7. Rotating Without Updating Consumers

The secret store holds a new value while connection pools or services keep using the old credential. Verify rollout and live usage.

### 25.8. Caching Without TTL or Invalidation

Unbounded caching keeps old secrets active past rotation or revocation. Configure TTLs, refresh policies, and provider-failure behavior.

### 25.9. Assuming Secret References Are Harmless

Paths or metadata can leak system names, tenants, or purposes. Restrict list permissions and redact when needed.

### 25.10. Embedding Private Keys in Artifacts

Artifacts are widely copied. For signing operations, prefer KMS/HSM or signing services so private keys never leave protected boundaries.

### 25.11. Scanning Only Current Source

Secrets may hide in Git history, build logs, container images, caches, and backups. Scan all places holding copies.

### 25.12. Lacking an Incident Runbook

When a leak is found, teams need to know who holds revocation rights, how to re-issue credentials, update consumers, and audit access. Never invent incident procedures mid-crisis.

### 25.13. Mistaking UI Masking for Security

Hiding values in a UI does not protect source, APIs, memory, logs, or artifacts. Protection must hold across the entire data path.

## 26. Process for Designing Secrets Management in a DSL

An implementation roadmap may include:

1. **Classify data.** Determine which fields are public, internal, confidential, or secret.
2. **Define the threat model.** Assess who can read source, artifacts, logs, runtime memory, and secret stores.
3. **Design `SecretRef`.** Define syntax, types, providers, paths, versions, and permitted metadata.
4. **Separate compile and resolve.** Keep references in the compiler; resolve values in the runtime or dedicated service.
5. **Choose a secret manager.** Evaluate APIs, encryption, identity, policies, auditing, rotation, and availability.
6. **Design workload identities.** Issue distinct, short-lived, least-privilege identities.
7. **Define authorization.** Scope secrets by workload, environment, tenant, and action.
8. **Design lifecycle.** Create, store, distribute, use, rotate, revoke, and destroy.
9. **Protect storage and transport.** Encryption, key management, backups, and replicas.
10. **Protect compiler artifacts.** Keep secret values out of ASTs, IR, caches, generated sources, and packages.
11. **Protect runtime.** Minimize memory copies, bound TTLs, and manage resources.
12. **Prevent leaks.** Redact logs, diagnostics, traces, metrics, dumps, and outputs.
13. **Add scanning and auditing.** Scan repositories/artifacts and monitor access.
14. **Test.** Cover authorization, rotation, revocation, provider outages, and redaction.
15. **Prepare incident response.** Maintain runbooks for revocation, re-issuance, rollout, and investigation.

Implementation depth depends on the DSL and sensitivity level. Yet every system handling real secrets must know where secrets live, who can fetch them, what components they traverse, and how to revoke them when needed.

## 27. Self-Check Questions

1. What is secrets management and why does it matter for configuration DSLs?
2. Distinguish regular configuration, secrets, cryptographic keys, and other sensitive data.
3. Why should passwords or API tokens never be written directly in DSL source?
4. How does a secret reference differ from a secret value?
5. What components make up a typical secrets management architecture?
6. Distinguish a secret manager from a KMS.
7. How does workload identity support runtime authentication?
8. How does authentication differ from authorization?
9. How do least privilege and separation of duties reduce risk?
10. Describe a secret's lifecycle from creation to destruction.
11. How does rotation with an overlap period prevent downtime?
12. What trade-offs exist between secret version pinning and dynamic aliases?
13. Which stages do encryption at rest, encryption in transit, and envelope encryption protect?
14. Why should compilers retain `SecretRef` rather than resolving secret values during parsing or code generation?
15. What risks arise when secrets traverse environment variables, command-line arguments, temporary files, or the JVM heap?
16. How should redaction be applied across logs, diagnostics, tracing, and metrics?
17. What leaks can secret scanning detect, and what are its limitations?
18. Which sinks can secret taint tracking prevent sensitive data from reaching?
19. When a secret leaks in Git history or artifacts, why is deleting the current file insufficient?
20. Design a workflow to resolve a `SecretRef` for a production service, covering identity, authorization, caching, rotation, and auditing.
21. Propose an incident response runbook for when a workload's API token is leaked.

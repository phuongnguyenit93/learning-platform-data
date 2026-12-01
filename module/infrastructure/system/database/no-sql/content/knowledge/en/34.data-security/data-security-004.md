# User or Service Authentication and Credential Lifecycle Management

A Java application connecting to MongoDB, Cassandra, Redis, or DynamoDB must prove **who it is** before the database allows any operation. However, a user logging into the application, the application authenticating to the database, and a worker obtaining secrets from an identity system sit across **three distinct trust boundaries**. Conflating them can turn one compromised account from permission to view a single profile into permission to read all customer data or drop the database.

For example, a customer-facing Booking API must:

- Authenticate **end users** when they request to view or book rooms.
- Verify whether the user has access to the right booking and tenant.
- Authenticate the **Booking API service** when connecting to the database.
- Restrict the database account to only the operations required.
- Distribute, rotate, revoke, and monitor credentials without bringing down the whole service.

In the **Data Security** chapter of the **Database NoSQL** module, this lesson separates authentication from authorization, models user and service/workload identities, covers passwords/MFA/OIDC, SCRAM, TLS/mTLS, IAM, and short-lived tokens, and designs the **credential lifecycle** from issuance to rotation, revocation, and auditing. The Java examples and operational diagrams focus on common pitfalls when deploying NoSQL in multi-service environments.

> **Core principle:** a service's database credential is the technical identity of the service, **not** the identity of the end user calling the API. Authentication answers "who is connecting?", whereas authorization and ownership checks answer "what may they do with which data?".

## 1. Four Layers to Separate in a Request

~~~text
User
    |
    | (1) Sign in with passkey/MFA/OIDC
    v
Identity Provider (IdP)
    |
    | Access token/session
    v
Java Booking API
    | (2) Verify token/session
    | (3) Check booking/tenant authorization
    |
    | (4) Authenticate with workload identity/DB credentials
    v
NoSQL Database
    |
    +--> Allow only the Booking API's role
~~~

**These four steps do not substitute for one another:**

1. **User authentication:** verifies the subject is a real user or user account.
2. **Application authorization:** checks permissions on the endpoint, resource, tenant, and business state.
3. **Service authentication:** proves the Booking API or worker is an authorized workload permitted to connect.
4. **Database authorization:** the database enforces operation privileges per the connection's user, role, or IAM policy.

If a Java service connects using a broad database account, the database may have no awareness of the end user. In that case, the app **must enforce tenant isolation** properly; the DB account does not automatically perform per-user ownership checks.

## 2. Distinguishing Authentication, Authorization, and Accounting

| Concept | Question | Example |
| --- | --- | --- |
| Authentication (AuthN) | Who is connecting? | SCRAM verifies DB user |
| Authorization (AuthZ) | What may the principal do? | Role may only read the listings collection |
| Accounting/Auditing | What did the principal do, and when? | Audit event records an UPDATE |
| Identification | Self-asserted principal name/ID | Username in request |
| Session management | After login, which sessions remain valid? | 15-minute access token |

A client-supplied username in an HTTP header **is not proof**. Only after verifying a token, session, or equivalent authentication mechanism can the system bind the request to that principal.

**Example:** `userId=U42` in a JSON body does not authorize a client to modify U42's booking; the app must authenticate the principal and verify ownership/tenant against authoritative data.

## 3. Types of Principals

| Principal | Identifying Anchor | Common Credentials |
| --- | --- | --- |
| End user | User/account at IdP | Passkey, password + MFA, session/token |
| Service/workload | Deployment, workload identity | IAM role, service token, mTLS cert |
| Batch/CDC worker | Job or consumer | Service account, workload federation |
| Administrator | Operations staff | SSO/MFA, separate break-glass accounts |
| Automation/CI | Scoped pipeline | Federated OIDC, ephemeral role |
| Database internal node | Cluster member | Certificates, keyfiles, internal auth per DB |

Principle: **never share one credential across all principals**. Each service and environment needs its own identity so revocation can be scoped and actions audited.

## 4. End-User Identities Should Not Connect Directly to the Database

An anti-pattern:

~~~text
Browser → MongoDB/Redis endpoint
          with application DB username/password
~~~

Sending DB credentials to browsers or mobile apps allows users to extract them from the client. They can then connect outside the API, bypassing business checks, rate limits, and tenant authorization.

**More common design:**

~~~text
Browser/Mobile -- user token --> API
API -- app-owned DB credential --> NoSQL
~~~

The API uses the authenticated principal to construct queries and enforce permissions. The database role limits the **blast radius** if the API or its secret leaks. Some architectures propagate user identities to the DB; when doing so, DB support and explicit delegation protocols are mandatory—never pretend an HTTP user token replaces DB credentials.

## 5. Threat Model: What Can Be Attacked?

| Threat | Scenario | Protective Barrier |
| --- | --- | --- |
| Password leak | Password in Git or logs | Secrets manager, secret scanning, rotation |
| Password spraying | Trying common passwords across many accounts | MFA, rate limits, monitoring |
| Credential stuffing | Reusing credentials leaked elsewhere | MFA/passkeys, weak-password checks |
| Token replay | Stolen access token | TLS, short lifetime, audience, revocation strategy |
| Service impersonation | Rogue workload impersonating a real service | Workload identity, mTLS, issuer/audience validation |
| Privilege escalation | App running with an admin account | Least privilege, separation of duties |
| Lateral movement | One secret shared across multiple clusters | Per-service/environment accounts |
| Token confusion | ID token used as an access token | Validate token type/audience/issuer |
| Lost revocation | Token/connection stays valid after account disable | Short TTL, connection recycling, auditing |
| Confused deputy | API exercises strong DB rights for an unauthorized user | Per-request ownership/tenant checks |

No single authentication mechanism replaces the remaining defensive layers. MFA reduces password-leak risk but does not fix overly broad authorization. TLS protects transit but does not decide record-level access.

## 6. Credential Types and Trust Properties

A **credential** is evidence or material used to prove identity, such as:

- Username + password.
- API key or secret token.
- Private key paired with a public-key certificate.
- Access token issued by an IdP or authorization server.
- Cloud workload identity generating short-lived credentials.
- Client certificate in mutual TLS.
- Hardware-backed credential/passkey for users.

These differ in lifecycle and revocation properties:

| Type | Strengths | Risks to Manage |
| --- | --- | --- |
| Long-lived password | Ubiquitous, easy to integrate | Exposure, reuse, painful rotation |
| Static API key | Simple for automation | Hard to attribute if shared, tends to live too long |
| Short-lived access token | Bounded lifetime | Refresh handling, clock skew, bearer theft |
| mTLS certificate | Mutual asymmetric authentication | CA trust, private key protection, expiry/revocation |
| Cloud IAM role | No static keys embedded | Policies, credential chains, trust configs |
| Workload federation | Token tied to deployment identity | Token exchange/issuer/audience, bootstrapping |

**Prefer workload identities and short-lived credentials** whenever infrastructure supports them, rather than placing a database admin password in every container.

## 7. User Passwords: Store and Verify Properly

If a system must manage user passwords itself, **never store plaintext passwords** in NoSQL documents, never use reversible encryption just to compare passwords, and never use plain SHA-256/SHA-1 for password storage.

Appropriate flow:

~~~text
User chooses password
      |
      v
Password hashing function (Argon2id / policy-compliant)
      |
      v
Store encoded hash parameters + unique salt + result
      |
      v
On login: verify candidate against stored representation
~~~

A common modern choice is **Argon2id** with memory, time, and parallelism costs tuned for your infrastructure. Scrypt or PBKDF2 may fit specific environments or compliance mandates. Each password requires its own **unique random salt**; any pepper must be stored and managed separately from the database.

### What to Avoid

~~~text
password: "MyPassword123"
passwordHash: SHA256(password)
passwordHash: MD5(password)
~~~

Single-pass fast hashes are trivial to brute-force at scale if the database leaks. Password hashing requires purpose-built functions with proper cost factors, alongside rate limiting, MFA, and monitoring.

## 8. User Login: SSO, OIDC, and MFA

Modern applications commonly use **OpenID Connect (OIDC)** with an identity provider:

~~~text
User → IdP login (passkey/MFA)
     → application receives validated login result
     → application establishes session
     → API receives access token/session
~~~

Key points:

- **OIDC** authenticates user identities and adds an identity layer over OAuth 2.0.
- **Access tokens** authorize API resource access and are not interchangeable with ID tokens.
- **ID tokens** describe the authentication event for the client application; never pass them indiscriminately as bearer credentials to call arbitrary APIs.
- If tokens are JWTs, APIs must verify signature, issuer, audience, expiry, not-before, and allowed algorithms/keys.
- If tokens are opaque, APIs may require introspection or session lookup per the IdP contract.
- For browsers, configure secure/HttpOnly/SameSite cookies and CSRF defenses appropriate to the flow.

**MFA and passkeys** strengthen resistance to phishing and credential theft; MFA recovery and reset flows must also be tightly controlled so they do not become shortcuts.

## 9. JWT Validation: Never Just Decode the Payload

A JWT-like string typically has three dot-separated segments:

~~~text
header.payload.signature
~~~

Base64URL-decoding the payload **does not verify the signature**.

APIs must:

1. Accept only trusted issuers (`iss` claim).
2. Accept only the API's own audience (`aud`).
3. Check expiration (`exp`), not-before (`nbf`), and reasonable clock skew.
4. Verify the signature with trusted keys; restrict algorithms per policy and never trust arbitrary algorithms declared in the token header.
5. Check required token types, scopes, and permissions.
6. Separate authentication from per-resource authorization.
7. Maintain a JWKS key rotation, caching, and refresh strategy without accepting arbitrary unknown keys.
8. Enforce revocation/session termination policies when required.

Never log full access tokens or refresh tokens. A token with a valid signature **may still lack permission** for a specific booking.

## 10. Database Authentication Differs from Database Authorization

Suppose a service connects to MongoDB using the `booking-api` account. SCRAM or another configured mechanism verifies the username and password. The DB then enforces the role:

~~~text
booking-api
  ├── read: app's reservations
  ├── update: permitted collections
  └── no permission to manage users/cluster
~~~

**Per-user ownership** remains the application's responsibility when the DB principal represents the entire service:

~~~text
Authenticated end user U42
  requests booking R99

API must verify:
  R99 belongs to U42 or U42 is otherwise authorized
~~~

Never treat "the database allowed the query" as proof that "the user is authorized to see the record."

## 11. Least Privilege and Blast Radius

A simple matrix:

| Workload | Required Privileges | Disallowed Privileges |
| --- | --- | --- |
| Catalog reader | Read published listings | User admin, write bookings |
| Booking writer | Read/write exact booking collections | Drop database, manage cluster |
| CDC worker | Read change stream/required data | Mutate business records |
| Analytics ETL | Read/append permitted datasets | Delete entire source |
| DBA/operator | Privileged admin via controlled workflow | Routine request handling |

One shared admin credential across all services turns a localized incident into a cluster-wide breach.

### Tiering Identities

Maintain separate accounts and roles by **service, environment, and function**. Never reuse the same database password between production and staging, or between the Booking API and an analytics notebook.

## 12. NoSQL Authentication Mechanisms by Engine

| System | Common Mechanisms | Scope to Verify |
| --- | --- | --- |
| MongoDB | SCRAM; X.509 and enterprise/cloud options per deployment | auth database, roles, TLS |
| Cassandra | Role/password authentication when configured; TLS and authorizer | Cluster roles, permissions, node-to-node config |
| Redis | ACL username/password; TLS when configured | Command/key patterns, users |
| DynamoDB | AWS IAM credentials/roles, request signing | IAM policies, role trust, region/account |
| Managed NoSQL | Provider IAM/workload federation or service-specific auth | Tenant/project/namespace scope |

**Each product, version, and managed service has distinct semantics.** Never treat a Redis password, a MongoDB database user, and an AWS IAM role as interchangeable credentials.

## 13. MongoDB: Auth Database, SCRAM, and Roles

MongoDB can authenticate database users via SCRAM. Illustrative configuration structure:

~~~text
Application principal: booking-api
Authentication mechanism: SCRAM-SHA-256
Authentication database: admin (example; depends on where the user was created)
Authorized database/collection: booking
Transport: TLS
~~~

The **authentication database** is where the user is registered, not necessarily the database holding business data. A wrong `authSource` causes login failures even with the right username and password.

### Never Hardcode Credentials in URIs Committed to Git

Avoid:

~~~text
mongodb://booking-api:plain-secret@db.example.internal/booking
~~~

This is an example of **how not to store credentials**, not a permitted connection string. If a URI holds credentials, never log or commit it, and percent-encode special characters as required by the driver.

Better: fetch connection details and credentials from a secure secrets provider or identity configuration; enforce TLS, narrow roles, and log redaction.

## 14. MongoDB Java: Authenticated Connection Setup

Example using the MongoDB synchronous driver; dependencies and versions must be configured in the project:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoDatabase;

public final class MongoConnectionExample {
    public static void main(String[] args) {
        // Safely injected from deployment/secrets provider.
        String uri = System.getenv("MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                    "MongoDB connection config is required");
        }

        ConnectionString connectionString =
                new ConnectionString(uri);

        // Never System.out.println(uri):
        // URI may contain username/password.
        try (MongoClient client =
                MongoClients.create(connectionString)) {
            MongoDatabase db =
                    client.getDatabase("booking");

            // Tasks/health checks must match policy
            // and actual privileges of the service identity.
            db.runCommand(new org.bson.Document("ping", 1));
        }
    }
}
~~~

### Key Takeaways

- Environment variables illustrate **runtime injection**, not a complete secrets manager; env vars may leak via process inspection, diagnostics, or dumps depending on environment.
- Production should evaluate workload identities/secrets managers, process isolation, restricted logs, and runtime injection policies.
- TLS certificate verification and hostname validation must be properly configured; never disable them just to "make it connect."
- `ping` may require specific permissions depending on deployment; health checks must never demand admin roles.
- Driver connection pools must be handled when secrets rotate, not just the secret store entry.

## 15. MongoDB: Rotating User Passwords Is Not Changing One Variable

Suppose the service uses password version `v1`:

~~~text
DB user booking-api: password v1
Java pods: pooled connections authenticated with v1
Secret manager: v1
~~~

If the DB password switches to `v2` before the application receives `v2`, **new connections** will fail. Existing connections may stay alive depending on DB/session/driver behavior, masking the outage until pools reconnect.

A rotation plan must manage:

1. New credentials with equivalent required privileges.
2. Distribution of the new credentials.
3. Pool reconnect/rebuild or auth refresh per driver capabilities.
4. Verification that both reads and writes succeed with `v2`.
5. Revoking `v1` and confirming old clients are gone.

**Never declare rotation complete just because the secrets-manager version incremented.**

## 16. Cassandra: Roles, Authentication, and Authorization

Cassandra can use configurable authenticators and authorizers. An application role should hold rights only on needed keyspaces/tables; never grant superuser to a request-handling service.

~~~text
role: booking_writer
permissions:
  - SELECT on required booking tables
  - MODIFY on required booking tables
not:
  - SUPERUSER
  - ALTER/DROP unrelated keyspaces
~~~

In practice, exact syntax, permission models, and role distribution vary by version and vendor. This conceptual outline does not replace cluster-specific security setup procedures.

### Java Driver Example

~~~java
import com.datastax.oss.driver.api.core.CqlSession;

public final class CassandraConnectionExample {
    public static CqlSession openSession() {
        String user = System.getenv("CASSANDRA_USER");
        String password =
                System.getenv("CASSANDRA_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                    "Cassandra credentials missing");
        }

        // Endpoint, local datacenter, TLS,
        // timeouts, and pooling must be configured separately.
        return CqlSession.builder()
                .withAuthCredentials(user, password)
                .build();
    }
}
~~~

This example demonstrates only Java Driver 4's credential API, **not a complete production connection**. Never bypass TLS and trust validation by default, and plan secret lifetimes and pool reconnects when passwords change.

## 17. Redis: ACL Users and Command/Key Scope

Redis supports Access Control Lists (ACL) to constrain both command groups and key patterns per user, depending on version and configuration:

~~~text
User: catalog-reader
Purpose: only read designated catalog cache keys
Allowed: appropriate read commands on catalog namespace
Denied: FLUSHALL, ACL SETUSER, CONFIG, arbitrary keys
Transport: TLS when supported/configured
~~~

### Pitfalls

- One shared Redis password across all services violates least privilege.
- An ACL permitting cache reads does not mean cached data may be exposed to every tenant.
- Never pass Redis passwords in command-line arguments, shell histories, or logs; runtime provisioning must protect credentials.
- In clusters or managed services, ACLs, certificates, and failovers must be configured in vendor-supported ways.
- Redis `AUTH` and TLS are distinct mechanisms: AUTH verifies identity, while TLS encrypts and verifies the transport channel.

## 18. DynamoDB: IAM Instead of Database Usernames/Passwords

DynamoDB uses **AWS IAM credentials and request signing** rather than traditional static database passwords. An IAM principal can be a role attached to a compute workload; request authorization evaluates policies, resources, actions, and conditions.

~~~text
Java service in supported compute environment
    |
    v
Workload/IAM role
    |
    v
Temporary credentials from supported credential provider
    |
    v
Signed DynamoDB API request
    |
    v
IAM authorization + DynamoDB service
~~~

### Illustrative Least Privilege

A read-path role may need only `dynamodb:GetItem` and `dynamodb:Query` on specific tables/indices. Never grant `dynamodb:*` across all resources just to silence `AccessDenied`.

IAM conditions like account scope, VPC endpoints, or leading keys can reinforce tenant/data boundaries in suitable designs, provided you verify each API's support and data layout.

## 19. DynamoDB Java SDK v2: Default Credentials Chain

A Java service should prefer the **credentials provider chain or workload role** instead of embedding access keys in source code:

~~~java
import java.time.Duration;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.auth.credentials
        .DefaultCredentialsProvider;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model
        .DescribeTableRequest;

public final class DynamoRoleExample {
    public static void main(String[] args) {
        try (DynamoDbClient db =
                DynamoDbClient.builder()
                    .region(Region.AP_SOUTHEAST_1)
                    .credentialsProvider(
                        DefaultCredentialsProvider.create())
                    .build()) {

            db.describeTable(DescribeTableRequest.builder()
                    .tableName("Listings")
                    .build());
        }
    }
}
~~~

### Notes

- This is a skeleton for **AWS SDK for Java v2**; add the required dependencies and an IAM role permitting `DescribeTable`. The `Duration` import is unused and can be removed in real projects.
- `DefaultCredentialsProvider` checks multiple credential sources. **Never set static environment access keys in production** when workload identities/roles exist, as static keys can take precedence in the chain and unintentionally shadow the role.
- In managed container/cloud environments, use the right service account, instance role, or federation and verify trust policies.
- Temporary credentials refresh automatically per the provider contract; application code should not manually cache access keys or session tokens outside the provider.
- Never log AWS secret access keys or session tokens.

## 20. TLS and mTLS: Transport-Channel Authentication

**TLS** protects connections against eavesdropping and tampering and typically verifies **server identity** via certificate chains and hostnames. **Mutual TLS (mTLS)** additionally lets the server verify the client's certificate and key.

~~~text
Service A                        NoSQL / Gateway
    |----- ClientHello ---------------->|
    |<---- Server certificate ----------|
    |----- Client certificate (*) ----->|
    |<---- Handshake result ------------|
    |===== Encrypted channel ===========|
~~~

`(*)` is performed when mTLS is configured.

### What to Protect

- Valid trust anchors and CA chains.
- Proper hostname/SAN validation.
- Protected private keys, preferring appropriate keystores, KMS, or HSMs.
- Advance alerts before certificate expiry.
- Overlapping rotation of both leaf certificates and trust bundles/CAs when needed.
- Limits of revocation: CRL/OCSP, session lifetimes, and stack-specific behavior must be verified.

**Never use insecure trust-all certificate managers or disable hostname verification** to work around configuration errors in production.

## 21. Authenticating Services with Workload Identity

Instead of copying static secrets into deployments:

~~~text
Orchestrator / cloud control plane
    |
    | Attests workload identity
    v
Short-lived token or credentials
    |
    v
DB, gateway or cloud API
~~~

Workload identity can rely on instance profiles, service accounts, federated OIDC tokens, workload certificates, or token-issuing agents. Each architecture defines its own trust boundaries.

### Questions to Ask

1. Who attests that the pod/VM/service is that principal?
2. Does the token target the right audience?
3. Do trust policies restrict namespace, service account, or project?
4. Are permissions separated between production and staging?
5. How do token lifetimes and refreshes work?
6. If a workload is compromised, can the identity be revoked or locked?
7. Who has permission to bind this identity to new workloads?

**Workload identity solves credential issuance, yet IAM/DB authorization must still enforce least privilege.**

## 22. Where Should Secrets Never Be Placed?

| Location | Risk |
| --- | --- |
| Git repository / committed configs | Exposed in history, forks, artifacts |
| Container image layers | Extractable even if deleted in a later layer |
| Public CI logs | Exposed in console output |
| Application exception messages | Stack traces may print URIs/tokens |
| Metric labels | Broadcast across monitoring systems |
| Tracing spans | Headers/tokens captured automatically |
| Command-line arguments | Visible in process listings and shell history |
| Shared clipboards/chats/tickets | Copied to uncontrolled environments |
| Browser/mobile binaries | Extractable from clients |

A secret "removed from the latest Git commit" can persist in commit history or CI build caches. Whenever a secret leaks, **revoke and rotate it**, rather than merely deleting the string from source code.

## 23. Secret Storage and Access Controls

A secrets manager should support:

- Encryption at rest and separated key access.
- Least-privilege IAM/role-based read permissions.
- Versioned secret values.
- Audit logs for reads, updates, and deletes.
- Controlled rotation integration or automation.
- Appropriate availability and disaster recovery.
- Policies preventing unnecessary exports.

Still, **a secrets manager does not keep secrets safe automatically** if a service account can read every secret or logs dump plaintext.

### Bootstrap Trust

To read from a secrets manager, an application must prove which service it is. Never solve this by hiding a **long-lived root secret** inside the container image. Prefer workload identities, instance roles, or platform-managed bootstrap mechanisms.

## 24. Environment Variables, File Mounts, and SDKs

Three ways to deliver credentials:

| Method | Pros | Risks / Caveats |
| --- | --- | --- |
| Environment variable | Easy to integrate | Process dumps, debug logs, hard to refresh while running |
| Runtime-mounted file | Replaceable via volume/agent | File permissions, reload semantics, accidental backups |
| SDK secret provider | Fetches versions and refreshes per policy | Identity bootstrap, caching, network failures |

No delivery method is completely immune to process compromise. What matters is **bounding privilege scope, lifetimes, auditing, memory exposure, and rotation mechanics**.

### File Permissions

When delivering secrets via files, restrict owner, mode, and namespace, and never mount them into containers that do not need them. Sidecar containers inside a pod may share filesystems, memory, or trust boundaries; verify your actual configuration.

## 25. Credential Lifecycle Model

~~~text
REQUEST/APPROVAL
      |
      v
GENERATE / ENROLL
      |
      v
PROVISION / DISTRIBUTE
      |
      v
ACTIVE USE
      |
      +------> MONITOR / AUDIT
      |
      v
ROTATE / RENEW
      |
      v
REVOKE / DISABLE
      |
      v
RETIRE / DELETE / AUDIT CLOSEOUT
~~~

Each phase requires an owner, policy, logging, and rollback/recovery conditions.

| Phase | Operational Questions |
| --- | --- |
| Request | Which service genuinely needs access? Who approves? |
| Generate | Does the secret have strong entropy and per-service uniqueness? |
| Provision | Is it distributed through a trusted channel? |
| Use | Do connections and auth operate within intended permission bounds? |
| Monitor | Is there misuse, login failure, and leak detection? |
| Rotate | Is there an overlap/zero-downtime strategy? |
| Revoke | Do old credentials or sessions remain active? |
| Retire | How are copies in backups or logs handled? |

## 26. Generating Service Passwords and Keys

Service credentials must:

- Be generated by a cryptographically secure random source.
- Meet policy length and entropy requirements.
- Never be reused across environments or services.
- Never derive from service names or guessable dates.
- Never "increment a suffix" on an older secret.

**User passwords** can undergo one-way password hashing; **database secrets used by services** usually must be retrieved in usable form to present to the auth system, requiring encryption, secrets managers, and strict access controls rather than storing a hash in the app.

Generate and store private keys according to relevant key standards; protect exports, access, backups, and revocation.

## 27. Never Derive New Passwords from Old Ones During Rotation

A common manual anti-pattern:

~~~text
NewPassword = OldPassword + "2026!"
~~~

This creates a predictable relationship; if the old secret leaks, the new one can be guessed.

Instead, generate **independent credentials via a CSPRNG**, distribute them through the secrets manager, and record version/rotation events. Similarly, never copy a human admin password for service use.

## 28. Rotation: Design Before an Incident Forces You To

Rotation is not simply "changing a secret in the vault."

~~~text
New credential generated
        |
        v
DB/IdP accepts new credential
        |
        v
Service obtains new credential
        |
        v
New connections authenticate successfully
        |
        v
Old connections drained / old token expires
        |
        v
Old credential revoked
~~~

Independent components (databases, secrets backends, Java pods, connection pools, brokers, CDC workers) **do not update instantaneously at the same moment**. Every DB/IdP requires an overlap and rollback plan.

## 29. Dual-Credential Overlap (Dual Identity)

When an engine cannot reliably hold two simultaneous passwords on one user, consider **two service accounts** with identical minimal privileges:

~~~text
booking-api-a (old)  ← existing connections
booking-api-b (new)  ← newly deployed instances
~~~

Runbook:

1. Create `booking-api-b` with the right role and verify permissions.
2. Issue the new secret through the secrets manager.
3. Connect canary instances using B.
4. Roll B out to all instances and workers.
5. Verify no new connections arrive from A; drain old pools.
6. Disable A and confirm auth errors do not spike.
7. Delete A per retention/audit policy.

### Limitations

- Two active identities widen the attack surface **during overlap**; cap the overlap window strictly.
- Not all databases or protocols support this identically.
- If account names affect authorization, audits, or grants, synchronize all required policies.
- Guard against stale configs reintroducing A after restarts.

## 30. Connection Pooling and Credential Rotation

A Java service maintains a connection pool:

~~~text
Pool created with credential v1
    |
    +--> connection 1 authenticated
    +--> connection 2 authenticated
    +--> connection 3 authenticated

Secret manager now returns v2
    |
    +--> old pool may still use v1 or old authenticated sessions
~~~

**Updating the secrets manager does not automatically update existing open connections.**

### Verify

- Does the driver refresh its credential provider?
- Do sessions/connections re-authenticate per request or only on connect?
- Can pools be rebuilt or drained cleanly?
- How are in-flight transactions finished or aborted?
- Do max connection lifetimes or idle timeouts prolong rollouts?
- Can the app recover if a credential expires mid-retry?

For short-lived access tokens, refresh **before expiry** with buffer for clock skew and retries, not only after receiving a `401` or auth failure.

## 31. Clock Skew and Token Expiry

If a token carries `exp` and `nbf`:

~~~text
Issued at t0
Valid from t0
Expires at t0+15 minutes
~~~

Applications can fail early or accept stale tokens if clocks drift. Design for:

- NTP/time synchronization across nodes.
- Refreshing ahead of expiry with a safety margin.
- Allowing only a **small, bounded clock skew** in validators, never widening it freely.
- Never accepting expired tokens when an IdP is temporarily unreachable unless explicitly allowed by security contract.
- Jittering refreshes across pods to prevent stampedes.
- Metrics for token refresh failures and time-to-expiry.

**Never "fix" clock skew errors by disabling expiry checks.**

## 32. Revocation Is Not Always Immediate

Disabling a password in the DB blocks **new authentications**, while existing sessions or connections may remain valid depending on DB and driver semantics. Self-contained JWT access tokens remain valid until expiry unless revocation checks, denylists, or short TTLs exist.

Therefore policies must cover:

1. Revoking the credential at the authority.
2. Terminating/rotating sessions, pools, and tokens as needed.
3. Invalidating related authorization grants/roles.
4. Checking all workers, regions, and replicas.
5. Verifying the old credential cannot open new connections.
6. Monitoring for attempts using the revoked credential.

### Urgency Levels

An exposed high-privilege secret may require immediate revocation even at the cost of downtime; routine rotation prioritizes low-downtime rollouts. These are **two distinct procedures**.

## 33. User Offboarding Differs from Service Revocation

When an employee leaves:

- Disable the user account, active sessions, and refresh tokens.
- Revoke group memberships and privileged access.
- Audit shared accounts and API keys they had access to.
- Review recent access logs.

When a service is compromised:

- Isolate the workload.
- Rotate/revoke the service account, IAM role, or key.
- Check other workloads sharing the secret.
- Inspect active tokens/sessions and suspicious DB operations.
- Redeploy from a clean image if needed.

**Deleting a user from the IdP does not automatically revoke every static database password that user ever saw.** Exposed secrets must also be rotated.

## 34. Break-Glass Access

Emergency administrator access is sometimes required when the IdP, automation, or networking fails. A break-glass identity must:

- Be managed separately with a clear owner.
- Be protected with strong factors and secure storage.
- Be activated only under incident/approval policies.
- Receive dedicated auditing and post-use review.
- Undergo periodic rotation and recovery testing.
- Never serve as default credentials for apps or CI.

Break-glass is never an excuse to keep an admin password inside `application.yml` or a team chat.

## 35. Auditing: Proving Who Did What

A useful audit event:

~~~json
{
  "timestamp": "2026-11-14T08:00:00Z",
  "principal": "service:booking-api",
  "environment": "production",
  "resource": "booking.reservations",
  "action": "UPDATE",
  "result": "ALLOW",
  "correlationId": "req-801"
}
~~~

**Never include passwords, secret keys, or raw bearer tokens.**

### Sufficient Context

- Who: verified service principal/role or user principal.
- What: login success/failure, role change, secret read, credential creation/revocation.
- When: timestamp from a trusted clock.
- Where: environment, cluster, project, source (mindful of privacy).
- Result: allow/deny and reason category.
- Traceability: request/trace correlation, privileged approval ID.

Audit logs also require integrity, retention, access controls, and tamper protection; logging sensitive payloads creates fresh exposure risks.

## 36. Authentication Metrics and Alerts

| Metric | Question |
| --- | --- |
| Auth success/failure rate | Are logins failing abnormally? |
| Distinct principals with failures | Password spraying or misconfiguration? |
| Token refresh errors | Is the credential provider down? |
| Secret fetch failures/latency | Are vault/identity dependencies degraded? |
| Certificate days to expiry | Is renewal approaching? |
| Key/secret version adoption | Have all pods switched to v2? |
| Old credential login attempts | Stale clients or attacker replay? |
| PermissionDenied rate | Missing role grant or active abuse? |
| Privileged actions | Were roles/credentials changed outside a change window? |
| DB connection/auth handshake failures | Is rotation causing an outage? |

**Never use credential values or tokens as metric labels.** Keep labels low-cardinality, such as service name, environment, error category, and *non-sensitive* credential version IDs where needed.

## 37. Distinguishing Authentication Failures from Authorization Failures

In HTTP:

- `401 Unauthorized` typically indicates missing or invalid authentication credentials.
- `403 Forbidden` typically indicates a known principal lacking permission for the resource.

In NoSQL drivers, each engine reports specific error codes or exceptions for login failures, insufficient privileges, TLS handshakes, and network errors. Never collapse all of them into `DB_DOWN`.

### Runbook Snippets

~~~text
Authentication failed after deployment
  → Check credential version, authSource, expiry, trust

Permission denied after role change
  → Check intended grants and resource scope

TLS hostname verification failed
  → Check endpoint, certificate SAN/CA and rotation

Connection timeout without auth result
  → Check network/DNS/endpoint/availability
~~~

Never tell external clients whether a username exists or how close a secret was. External error messages should stay minimal, while internal logs record **categories** for troubleshooting without exposing secrets.

## 38. Secret Rotation Plans: Routine vs. Emergency

| Item | Routine Rotation | Post-Leak Rotation |
| --- | --- | --- |
| Objective | Swap credentials with minimal disruption | Cut off attacker access quickly |
| Priority | Planned overlap, canary | Rapid containment and revocation |
| Old credential | Revoked after migration completes | May be disabled immediately |
| Verification | New auth works, all instances updated | Old attempts fail, misuse audited |
| Communication | Change management | Incident response / on-call |
| Recovery | Controlled rollback if uncompromised | Never reuse leaked keys |

### Never Confuse Rollback with Recovery

During a key leak incident, **rolling back to the leaked credential is unsafe** even if it restores service. Keep clean replacements or protected standby identities ready.

## 39. Step-by-Step Rotation Runbook

~~~text
PREPARE
  Inventory all users/pods/jobs that use old identity
  Create new least-privileged identity/credential
  Test new identity on staging/canary

DEPLOY
  Publish new secret version via trusted system
  Roll pods and rotate connection pools
  Watch auth errors and DB SLOs

VERIFY
  Check new connections use new identity
  Check reads/writes/CDC jobs still work
  Confirm no old workload remains

REVOKE
  Disable old identity
  Verify old login/new connections fail
  Monitor attempts and session behavior

CLOSE
  Audit change
  Update inventory/rotation schedule
  Record incident or rollout learnings
~~~

Steps vary by database: some support in-place password updates, some require dual identities, and cloud roles use short-lived tokens. Never blindly follow one sequence if your engine supports only one active credential per user at a time.

## 40. Credential Inventory

Every credential should carry non-sensitive metadata:

~~~yaml
credentialId: "booking-api-db-prod"
principal: "service:booking-api"
environment: "production"
system: "booking-nosql"
privilegeProfile: "booking-read-write"
ownerTeam: "booking-platform"
issuer: "managed-secret-service"
createdAt: "illustrative-time"
expiresAt: "policy-defined"
rotationPolicy: "managed, with canary and reconnect"
dependentWorkloads:
  - "booking-api"
  - "reservation-worker"
recoveryRunbook: "internal"
breakGlass: false
~~~

Never store **secret values or private keys** in the inventory. The inventory clarifies whom to contact, when to rotate, which workloads need restarts, and which privileges are affected.

## 41. Securing CI/CD and Automation

Never give build pipelines a static production DB admin key just to run tests.

### Better Design

- CI authenticates to the cloud via OIDC federation or runner-provided identities.
- Scope roles strictly to required deployment targets and resources.
- Bind short-lived tokens to repository, environment, branch, and trust policies as appropriate.
- Separate image-building privileges from production data access.
- Never print variables or secrets to logs.
- Review third-party actions/plugins and supply-chain exposure.
- Rotate/revoke role trusts if a pipeline is compromised.

**Anyone allowed to edit CI workflows may indirectly obtain credentials** if trust policies are too broad. CI authorization must guard against this escalation path.

## 42. Backups, Disaster Recovery, and Secrets

A restored database may contain:

- Old accounts and role mappings.
- Password hashes/verifiers.
- User metadata and old sessions.
- Encryption key references.

Meanwhile, the secrets manager or runtime may hold **newer credential versions**. After restoration, the application may fail to authenticate or previously revoked accounts may accidentally reappear.

### Scenario to Drill

1. DB backup predates a rotation.
2. Secrets manager holds the newer credential version.
3. Restore the database into an isolated recovery environment.
4. Synchronize accounts, roles, and credentials per **recovery policy** without reviving leaked secrets.
5. Verify audit trails and revocation states.
6. Allow traffic only after verifying access controls.

Never casually dump plaintext secrets into backups, and never ignore **credential lifecycles** during DR drills.

## 43. Multi-Tenancy and Shared Service Accounts

A service typically uses **one DB principal for the API**, while requests serve different tenants:

~~~text
Request A: user U1 of tenant T1
Request B: user U2 of tenant T2

Both use:
  DB principal booking-api
~~~

Therefore, a DB role permitted to read the collection does not prevent T1 from reading T2.

Controls:

- Authenticate the principal and tenant context at the API.
- Never trust client-supplied `tenantId` without authorization checks.
- Constrain queries and filters by tenant/ownership.
- Use resource-level authorizers and test cross-tenant access.
- Separate databases, collections, or roles when isolation requirements warrant it.
- With cloud IAM conditions supporting resource partitioning, verify exact API constraints.

**Correct AuthN with broken AuthZ is still a data breach.**

## 44. Secrets in Java Memory

Even when fetched from a vault, a Java process may hold secrets temporarily to authenticate.

### Limiting Exposure

- Never place credentials in static logs, exception messages, or object `toString()` methods.
- Never expose unrestricted heap dumps; dumps can contain credentials.
- Minimize plaintext credential lifetimes per SDK/provider support.
- Never cache secrets indefinitely or copy them across unnecessary layers.
- Remember immutable `String`s linger in heap until GC; prefer `char[]` or secure buffers where APIs support them, without treating that as a silver bullet.
- Lock down debug endpoints, Java agents, and process diagnostics.

If an attacker already controls the process, a secrets manager cannot stop them from using privileges the process holds; rely on isolation, detection, least privilege, and incident response.

## 45. Java Example: Application-Layer Token Validator

This is **interface-style pseudocode**, intentionally avoiding hand-rolled cryptographic signature code:

~~~java
record Principal(String subject, String tenantId) {}

interface AccessTokenVerifier {
    // Implementation uses a vetted OIDC/OAuth/JWT library.
    // Verifies signature/issuer/audience/expiry/token type.
    Principal verifyAccessToken(String bearerToken);
}

interface BookingAuthorizer {
    // May query an authoritative source for ownership.
    boolean canRead(Principal principal, String bookingId);
}

final class BookingHandler {
    private final AccessTokenVerifier verifier;
    private final BookingAuthorizer authorizer;

    BookingHandler(AccessTokenVerifier verifier,
                   BookingAuthorizer authorizer) {
        this.verifier = verifier;
        this.authorizer = authorizer;
    }

    void handle(String bearerToken, String bookingId) {
        Principal principal =
                verifier.verifyAccessToken(bearerToken);

        if (!authorizer.canRead(principal, bookingId)) {
            throw new SecurityException("Forbidden");
        }

        // Now the service uses its own DB credential
        // to read the authorized booking.
    }
}
~~~

Never hand-roll JWT validation by decoding Base64 and trusting the payload. Use standard libraries/IdP validation and test forged, expired, and wrong-audience tokens.

## 46. Verifying Rotation Through Fresh Connections

A sensible smoke test:

~~~text
New instance identity = booking-api-v2
    |
    v
Open NEW DB connection
    |
    +--> Authentication success
    +--> Expected read allowed
    +--> Expected write allowed when appropriate
    +--> Forbidden admin action remains denied
~~~

At the same time:

~~~text
Old identity disabled
    |
    +--> NEW auth attempt must fail
    +--> Existing sessions assessed per DB semantics
~~~

Do not test only by pinging an existing pool opened hours ago; that may succeed even while all **new connections** using the old credential fail.

## 47. Fault Matrix: Failure Modes to Test

| ID | Scenario | Expected Behavior |
| --- | --- | --- |
| F1 | Secrets manager temporarily unavailable | Bounded retry/backoff, no secret logged |
| F2 | Credential expires before refresh | Detected, refreshed, expired tokens never reused endlessly |
| F3 | Password changes while old pooled connections remain | New pool uses v2; old pool drained |
| F4 | Old account revoked | New authentication with v1 fails |
| F5 | Partial rollout: 20% of pods still on v1 | Dashboard detects drift before revocation |
| F6 | Wrong MongoDB authSource | Clear auth failure, no privilege escalation |
| F7 | Redis TLS hostname/CA mismatch | Handshake fails closed |
| F8 | IAM policy too narrow | AccessDenied, only evidenced rights added |
| F9 | IAM policy too broad | Unneeded privileged actions restricted |
| F10 | Token carries wrong audience | API rejects |
| F11 | Expired JWT or invalid signature | API rejects |
| F12 | User T1 accesses T2 booking | 403/denial, audited |
| F13 | Secret printed to logs | Logs quarantined/redacted, secret revoked, incident triggered |
| F14 | Key leak on compromised CI | Trust disabled, rotated, audited |
| F15 | DR restore from pre-rotation backup | Old privileged identity not resurrected |
| F16 | mTLS certificate nearing expiry | Alerted ahead of expiry and renewed smoothly |

**Run fault injection only in authorized safe environments**, never intentionally leaking secrets or locking out production outside incident drills.

## 48. Runbook: Auth Failures Spike After Deployment

1. Confirm scope: service, region, DB cluster, new connections vs. existing pooled sessions.
2. Check error category: invalid credentials, permission denied, TLS handshake, network timeout.
3. Verify which credential version the service is using (metadata only, never print secrets).
4. Verify the DB principal is active, grants match, and auth database/issuer/audience are accurate.
5. Check secrets manager access, token expiry, clock sync, and refresh failures.
6. If recently rotated, check how many pods/workers remain on the old version.
7. Open a fresh canary connection with the new credential and expected minimal privileges.
8. Mitigate: roll instances/pools, fix trust/configs, or scale identity providers per runbook.
9. Never "quick-fix" by granting admin roles or disabling TLS.
10. Verify login success, SLO recovery, and revocation of old credentials.

## 49. Runbook: Suspected Credential Leak

1. Identify the credential/principal and potentially affected systems.
2. Contain: isolate workloads, block anomalous access, invoke the security incident process.
3. Revoke or rotate the credential, prioritizing cutting off attacker access.
4. Verify **new authentications** with the old credential fail; assess existing sessions.
5. Review audit logs, DB queries, exfiltration indicators, and privilege changes.
6. Provision a clean identity/credential with minimal grants and restore service.
7. Clean up copies in logs, Git history, CI artifacts, images, and caches per retention/security policy.
8. Reconcile data and handle internal/legal incident notifications as required.
9. Fix processes to prevent recurrence (secret scanning, IAM, code reviews, rotation).

**Never paste a suspected leaked credential into tickets or chats to "verify" it**; use metadata and controlled IR channels.

## 50. Hands-On Exercises

### Exercise 1 — Authentication vs. Authorization

User U1 authenticates validly yet requests a booking belonging to U2. The Java service's DB credential can read the collection. Should the booking be returned?

**Hint:** AuthN succeeded, ownership AuthZ failed.

### Exercise 2 — Two Identities

Diagram the user OIDC token and service DB credential across a Booking API request. Mark where the token is validated, where tenant authorization runs, and where the database authenticates the service.

### Exercise 3 — Credential Inventory

Design an inventory for three workloads: Booking API, CDC worker, and Analytics ETL. Why should they not share an admin credential?

### Exercise 4 — Password Storage

Why is plain SHA-256(password) unsuitable for storing user passwords? Discuss salts, Argon2id, and rate limiting.

### Exercise 5 — MFA

A user learns a colleague's password but lacks MFA. What does the system block? If an attacker steals a session token, does MFA alone stop replay?

### Exercise 6 — JWT

A JWT has a valid signature, yet `aud` belongs to another service. Should the Booking API accept it?

**Hint:** audience validation.

### Exercise 7 — ID Token vs. Access Token

Why should a client's ID token not be used indiscriminately as an access token for every NoSQL-backed API?

### Exercise 8 — Mongo authSource

A MongoDB user is created in `admin`, while the connection authenticates against `booking`. What error occurs, and how do you specify the right auth database?

### Exercise 9 — Mongo Least Privilege

Design a role for a service that only reads listings and a role for a service updating reservations. Why not use `root` for both?

### Exercise 10 — Cassandra

A Cassandra Java worker uses superuser to read one keyspace. Propose a service role with minimal privileges and TLS.

### Exercise 11 — Redis ACL

A catalog reader should read only keys in its dedicated namespace. Design allowed command/key patterns and commands that must be denied.

### Exercise 12 — IAM Roles

A DynamoDB service runs in the cloud with a workload role. Why use the SDK credentials provider chain instead of embedding access keys in application properties?

### Exercise 13 — IAM Denied

A `Query` request receives `AccessDenied`. Should you grant `dynamodb:*` to fix it quickly? Outline the workflow for inspecting resources, actions, and conditions.

### Exercise 14 — TLS/mTLS

Distinguish TLS server authentication from mTLS client authentication. When certificate hostnames mismatch, should verification be disabled?

### Exercise 15 — Secrets Manager Bootstrap

An app must authenticate to a vault to fetch DB secrets. If you embed a root vault password inside the image, what bootstrap problem remains?

### Exercise 16 — Environment Variables

Are environment variables completely safe secret storage by themselves? Name at least three leakage paths.

### Exercise 17 — Rotation Order

A DB password changes before pods receive the new secret, causing new connections to fail. Design a zero-downtime runbook suited to the DB's capabilities.

### Exercise 18 — Dual Identity

Design rotating `booking-api-a` to `booking-api-b`. When is it safe to disable account A?

### Exercise 19 — Pooled Connections

The secrets manager already holds v2, yet 10% of pods retain v1 connections. Why is checking one `ping` insufficient? Which metrics should you track?

### Exercise 20 — Token Expiry

Access tokens expire in 30 seconds with 10 seconds of clock skew. Design refresh buffers and refresh-failure handling.

### Exercise 21 — Revocation

An old password is disabled, yet a pooled connection keeps working. Can full revocation be declared yet? Which semantics must be checked?

### Exercise 22 — Incident Response

A production secret was committed to Git. Is deleting the line and merging a PR enough? Outline revocation, auditing, and cleanup steps.

### Exercise 23 — Tenant Isolation

T1 and T2 share the API's DB principal. Design tests ensuring a T1 user cannot read T2 records.

### Exercise 24 — CI Federation

Propose how to grant CI temporary deploy permissions without storing a static production admin key. What must trust policies restrict?

### Exercise 25 — Audit Logs

Select at least eight fields for a database access or secret rotation audit event without logging plaintext tokens.

### Exercise 26 — False 401/403

A client presents a valid token yet lacks permission to read a booking. Distinguish authentication errors from authorization errors and the status code conditions.

### Exercise 27 — DR Restore

A database is restored from a backup taken before a password rotation. What credential, role, and revocation risks can arise?

### Exercise 28 — Fault Matrix

Design tests for expired tokens, vault outages, wrong MongoDB authSource, Redis TLS mismatch, IAM AccessDenied, and partial credential rollouts, stating expected behaviors and alerts.

### Exercise 29 — Java

Replace `MONGODB_URI` in the example with an app-managed secrets provider. Describe how to refresh MongoDB clients/pools cleanly without logging the URI.

### Exercise 30 — Comprehensive Design

A rental platform has web/mobile users, a Booking API using MongoDB, Redis cache, DynamoDB for certain operations, Cassandra event history, and a CDC worker. Do the following:

1. Diagram user authentication via IdP/MFA.
2. Distinguish user principals from workload principals.
3. Design least privilege per database and service.
4. Select TLS/mTLS/IAM/SCRAM/ACL per connection.
5. Design a secret inventory and issuance flow.
6. Provide a zero/low-downtime rotation plan covering connection pools.
7. Define revocation/incident response for a compromised credential.
8. Include audits, metrics, and pre-expiry certificate alerts.
9. Test cross-tenant authorization and failed authentication.
10. Describe recovery when the vault or identity provider is unavailable.

**Hint:** separate identities at each trust boundary, then attach a concrete lifecycle to every credential instead of placing all passwords in one file.

## 51. Authentication and Credential Lifecycle Design Checklist

1. Do end users and applications have separate principals?
2. Are IdP tokens verified for signature, issuer, audience, and expiry?
3. Are authentication and per-resource authorization clearly separated?
4. Do DB service accounts follow least privilege instead of admin?
5. Does each service and environment have its own identity?
6. Is TLS certificate/hostname verification enabled without trust-all overrides?
7. Are database-specific `authSource`, role/IAM policies, and ACLs confirmed?
8. Are user passwords hashed with a dedicated password hash and unique salt?
9. Are MFA/passkey and recovery policies secure?
10. Are secrets kept out of Git, images, logs, metrics, and tickets?
11. Does the secrets manager enforce minimal IAM, auditing, and safe bootstrap trust?
12. Are credential inventory, owner, expiry, and rotation policies maintained?
13. Are credentials randomly generated and never reused?
14. Does the rotation plan cover old/new credentials, rollouts, and pool reconnects?
15. Are fresh connections tested when verifying rotation?
16. Does revocation account for active sessions, token lifetimes, and driver semantics?
17. Are login failures, permission denials, and expiring certificates monitored?
18. Are alerts set when pods/workers run outdated credential versions?
19. Does CI/CD use workload federation/ephemeral identities instead of static admin keys where possible?
20. Are break-glass accounts protected and audited?
21. Do backup/DR drills verify old account and secret states after restore?
22. Do incident runbooks cover rotation, revocation, auditing, and containment?
23. Do tests cover tenant isolation and wrong-audience tokens?
24. Are insecure fallbacks absent when the IdP or vault fails?
25. Do logs/audits provide traceability without leaking PII or credentials?

## 52. Summary

1. **Authentication verifies identity; authorization checks permissions; auditing records actions.** Never conflate the three.
2. **User identity and service DB identity are distinct trust boundaries.** User tokens do not arbitrarily replace database credentials.
3. **User passwords must be properly hashed**, while service secrets require managed platforms with access control and auditing.
4. **OIDC/MFA/passkeys protect user sign-in**; JWT/access tokens must be fully verified, never trusted just because they decode.
5. **NoSQL systems offer varied authentication mechanisms:** MongoDB SCRAM/roles, Cassandra roles, Redis ACLs, DynamoDB IAM, TLS/mTLS, and workload identities per engine.
6. **Least privilege and per-service identities limit blast radius** when credentials leak.
7. **A secrets manager does not solve every risk alone.** Bootstrap identities, logs, process memory, CI, backups, and role policies all need protection.
8. **Credential rotation is a distributed workflow** spanning issuance, rollout, pool refreshes, fresh-connection verification, and old-identity revocation.
9. **Revocation is not always instantaneous** across sessions, tokens, and pooled connections; check DB/driver/IdP contracts.
10. **Audits, fault injection, break-glass, and incident response** turn credential design into operational resilience rather than just static config.

**Practical principle:** for every NoSQL connection, be ready to answer **"which principal is authenticating?", "what exact permissions does it need?", "where does the credential come from?", "how do we rotate it without breaking the system?", and "if leaked, how do we revoke it and prove old rights no longer work?"**. Only when all five questions are backed by concrete configs, procedures, and tests does a system possess trustworthy authentication and credential lifecycle management.

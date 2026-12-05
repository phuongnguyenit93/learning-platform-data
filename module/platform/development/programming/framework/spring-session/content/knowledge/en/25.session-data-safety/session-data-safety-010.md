# Protecting Backups, Transport Channels, and Data Stored on Devices

Spring Session stores session state in a shared store such as Redis or JDBC so multiple application instances can read and update the same session. That data can contain SecurityContext, principals, access permissions, workflow state, and personal attributes. Therefore, protecting sessions means more than enabling HttpOnly on cookies: you must protect the entire data path from browser to load balancer, from application to Redis/JDBC, inside backups, and on user devices.

A valid session ID typically behaves as a bearer credential: whoever holds the ID and can send it to the application can use the corresponding session. Backups of the session store can contain both session IDs and server-side authentication data. If a backup leaks or is restored improperly, attackers may gain a window to hijack sessions. Consequently, encryption, access control, retention limits, device storage controls, and safe restore procedures must work together.

## 1. Identifying What Data Must Be Protected

In the standard Spring Session model, the browser does not receive the entire HttpSession. The client holds the session identifier, typically a SESSION or JSESSIONID cookie; session attributes live server-side in Redis or a database.

The session store may contain:

- SecurityContext and Authentication details.
- Principal names, roles, or authorization details stored by the application.
- Shopping cart, wizard, or in-progress workflow state.
- User information or temporary business data.
- Creation time, last access time, and session expiration.
- Session IDs and auxiliary indexes managed by the repository.

Not every application stores all of these. Audit the exact attributes your application places into sessions and classify them by sensitivity. Avoid storing passwords, long-lived access tokens, secret keys, full payment details, or unnecessary personal data in sessions.

Distinguish storage locations:

| Location | Typical Data Present | Primary Risk |
| --- | --- | --- |
| Browser cookie | Session ID | Theft or unintended transmission |
| Browser/mobile storage | Client-stored IDs or tokens; possibly app caches | XSS, malware, device backups, or lost devices |
| Redis | Session records, attributes, indexes, and expiration metadata | Unauthorized access, leaked dumps/snapshots |
| JDBC database | Session metadata and serialized attributes | Overly broad DB permissions, leaked backups or exports |
| Backup/snapshot | Point-in-time copy of session data | Data outliving TTL, potential resurrection of old sessions |
| Logs/APM/traces | May accidentally capture cookies, headers, or payloads | Credential leakage through observability systems |

## 2. Protecting the Session ID on the Client

A cookie holding a session ID is a credential. For Servlet applications using a cookie resolver, configure protective cookie attributes appropriately:

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: SESSION
        http-only: true
        secure: true
        same-site: lax
        path: /
~~~

Exact properties vary by Spring Boot version. Verify your project's actual configuration and inspect the Set-Cookie header returned in production.

- Secure instructs the browser to send the cookie only over HTTPS.
- HttpOnly prevents ordinary JavaScript from reading the cookie, reducing the likelihood of XSS directly reading the session ID.
- SameSite helps control when cookies are sent on cross-site navigations or requests; choose Lax, Strict, or None based on actual login and integration flows.
- Path and Domain define where the cookie is sent. Broaden scope only when the application genuinely requires it.

HttpOnly does not prevent XSS from issuing requests on the user's behalf inside a compromised browser. Secure does not protect cookies if TLS is misconfigured or cookies are logged. SameSite does not replace CSRF protection. Combine CSP, output encoding, dependency hygiene, CSRF tokens, and origin checks.

If frontend and backend live on different sites, cookies may require SameSite=None and Secure alongside accurately configured CORS credentials. Never combine wildcard origins with credentials. Specify allowed origins explicitly and keep CSRF protection intact.

## 3. Protecting Identifiers When Using Header Resolvers

Some APIs or mobile apps use HeaderHttpSessionIdResolver instead of cookies. The client sends the session ID in a header, such as x-auth-token. This header is likewise a bearer credential and must be protected just like a cookie:

- Transmit only over HTTPS.
- Never log the header in access logs, reverse proxy logs, APM, or exception reports.
- Never place the ID in URLs, query strings, or analytics events.
- Never share credentials across unrelated applications.
- Remove the ID from client storage upon logout, expiration, or revocation.
- Restrict CORS origins and API access rights.

Mobile applications must store credentials in OS-protected secure storage, such as Keychain on Apple platforms or Android Keystore-backed storage. Avoid storing session IDs in plain text files, unencrypted shared preferences, the clipboard, or uncontrolled device backups.

A header resolver does not automatically defend against XSS if a browser app stores the ID in localStorage or sessionStorage. JavaScript can read those storage areas if XSS strikes. For browsers, HttpOnly cookies are generally preferable when the authentication architecture uses session cookies.

## 4. Encrypting Every Transport Channel

Session IDs and session attributes must be protected across every network boundary:

1. Browser to load balancer/reverse proxy: HTTPS/TLS.
2. Load balancer to Spring instances: TLS if this hop traverses shared networks or separate trust zones.
3. Spring instances to Redis: TLS and client authentication.
4. Spring instances to JDBC database: TLS with server certificate verification.
5. Redis replication, cluster bus, or database replication: use service-supported encryption mechanisms.
6. Backup agent to object storage or backup system: TLS and dedicated authentication.

Enabling HTTPS only at the public edge is insufficient if the proxy forwards sensitive data over an unprotected internal network. Evaluate every hop against your real topology, including Kubernetes node networks, subnets, service meshes, and cross-region links.

### Browser and Reverse Proxy

A load balancer may terminate TLS and forward requests to the application over internal HTTP. This is acceptable only when the internal network is controlled and the risk is explicitly accepted. If nodes sit on shared networks or traverse untrusted infrastructure, enable TLS between proxy and application.

The application must trust forwarded headers only from trusted proxies. Never let external clients spoof X-Forwarded-Proto or X-Forwarded-Host to alter how the application emits Secure cookies, redirects, or URLs. Configure trusted proxies/forwarded headers according to your deployment platform.

### Redis TLS

Example Spring Boot configuration for a TLS-enabled Redis connection:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
      ssl:
        enabled: true
~~~

Exact properties depend on Spring Boot and Redis client versions. In production, verify server certificates, hostnames, trust stores, and certificate rotation policies. Never fall back to plaintext connections merely to work around certificate errors.

### JDBC TLS

With PostgreSQL, the JDBC URL can enforce certificate verification:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/app?sslmode=verify-full
    username: session_runtime
    password: <secret-from-secret-manager>
~~~

sslmode=verify-full enforces TLS and verifies server identity against hostname/certificate. Trust material configuration depends on the driver and environment. Never use sslmode=disable in production; also never treat TLS encryption as a replacement for authentication and least-privilege DB permissions.

## 5. Encrypting Data at Rest

Encryption at rest protects data if disks, volumes, snapshots, or storage hardware are accessed without authorization. Enable encryption across all platform-supported layers:

- Managed Redis services or volumes holding persistence files.
- Database storage, tablespaces, or volumes.
- Database snapshots and backups.
- Redis RDB/AOF files or exports.
- Object storage holding backups.
- Temporary volumes and files used during restores.

Disk encryption does not protect data from an application already granted legitimate read access. If an attacker steals the application runtime credential, they can read sessions through Redis/JDBC even when storage is encrypted at rest. Therefore, combine ACLs, network isolation, authentication, auditing, and access scoping.

### Application-Layer Encryption

If your threat model requires protecting specific attributes even when the data store is read without authorization, sensitive fields can be encrypted before storing in the session. This requires a custom serializer or encryption layer and careful key management.

Never invent custom cryptography. Use maintained cryptographic libraries, authenticated encryption modes such as AES-GCM or ChaCha20-Poly1305 per platform standards, unique nonces/IVs, and integrity verification. Never reuse a nonce with the same key.

Encrypting the entire serialized session can complicate principal lookups, data inspection, and rolling deployment compatibility. Encrypt only necessary fields if the repository needs indexed metadata for functionality. Never encrypt the session ID in a way that breaks Spring Session's lookup mechanism.

When using application-level encryption:

- Store a key identifier alongside ciphertext to know which key decrypts it.
- Keep keys in KMS/HSM or a secret manager, never alongside data backups.
- Support a transition period reading old keys while writing new keys during rotation.
- Plan decryption/data migration before retiring old keys.
- Test backup restoration using the matching key set.

## 6. Protecting Redis and Databases from Unauthorized Access

Every Spring instance with access to the session store can read or modify session state. Runtime accounts need least privilege:

- Redis ACLs permit the application to access only its required key namespace and repository commands.
- Never use a default Redis account holding server-wide admin rights.
- Database runtime accounts hold only SELECT/INSERT/UPDATE/DELETE on the needed session tables.
- Migration/schema admin accounts remain separate from application runtime accounts.
- Restrict network sources permitted to reach Redis/the database.
- Enable authentication and TLS.
- Protect credentials with a secret manager and periodic rotation.
- Audit administrative access without logging session data or credentials.

A Redis namespace separates keys by application, yet is not a security boundary if ACLs still permit every client to read all keys. Similarly, JDBC table prefixes or names do not replace database access permissions.

## 7. What Do Session Backups Contain?

Redis or JDBC backups can hold data equivalent to the session store at backup time. Depending on repository and configuration, this may include:

- Session IDs and metadata.
- Serialized session attributes.
- SecurityContexts or principal information.
- Principal indexes and auxiliary indexes.
- Expiration metadata or time-limited records.
- Temporary data stored in sessions by the application.

Never assume session data is harmless simply because it has a TTL. Backups can outlive the original session's TTL. A snapshot taken today can hold sessions that later expired or were revoked after the snapshot timestamp; if backups are retained for weeks, sensitive data can persist in the backup vault for just as long.

Classify session backups as sensitive data. Apply encryption, read access controls, retention, auditing, and destruction procedures matching authentication data.

## 8. Protecting Backups and Snapshots

A secure backup pipeline must protect data, metadata, and keys alike:

1. Encrypt backups before writing to object storage or backup vaults, or use platform-provided encryption with KMS.
2. Restrict permissions to create, read, download, and delete backups by role.
3. Separate backup accounts from application runtime accounts.
4. Enable versioning/immutability where needed against unauthorized tampering or deletion.
5. Use TLS when transferring backups to storage.
6. Audit who created, downloaded, restored, or deleted backups.
7. Set retention aligned with recovery goals and personal data obligations.
8. Purge expired backups per policy, including disaster-recovery region replicas.
9. Never copy production backups onto laptops or unprotected development environments.
10. Test restoration in isolated environments using managed data and keys.

With Redis, understand RDB, AOF, and managed-service snapshots thoroughly. With JDBC, coordinate full backups, incremental backups, and WAL/transaction logs per database procedures. Never copy live data files manually while ignoring backend consistency rules.

## 9. Risk of Restoring Old Backups: Revoked Sessions Can Resurrect

This is a critical risk when backups hold sessions. Suppose a snapshot is taken at 10:00 while session S is valid. At 10:15, the user logs out and session S is deleted from Redis. At 11:00, the system restores the 10:00 snapshot. Session S data may reappear, even though the user logged out before the incident.

Restoring stale data can resurrect:

- Logged-out sessions.
- Sessions revoked by an administrator after the backup timestamp.
- Sessions of accounts subsequently locked or with changed passwords.
- SecurityContexts containing stale privileges.
- Sessions holding principals or business state that are no longer valid.

Accordingly, restoring a session store is more than restoring raw data. Procedures must ensure old credentials are not accepted post-restore unless the snapshot can be proven to reflect current revocation state.

Measures:

- After restoring, switch the application to a fresh session namespace or purge all restored sessions before opening traffic.
- Require users to re-authenticate if revocation state integrity cannot be guaranteed.
- Maintain account-level authentication versions/session generations and validate that version on requests.
- Maintain a revocation list or audit state outside the session store to reconcile post-restore.
- Never restore old backups directly into live production traffic without assessing which sessions could be resurrected.

Switching namespaces stops the application from looking up old sessions under the new namespace, though it requires coordinating configuration across all instances and planning the cutover. When deleting restored sessions, confirm auxiliary indexes/keys are removed via supported repository APIs or procedures.

## 10. Backup Retention and Session TTL Are Distinct Policies

Redis TTL or JDBC expiration determines how long a session counts as valid in the live store. Backup retention determines how long data copies are kept. Deleting a session from Redis does not erase it from previously created snapshots.

Example:

| Policy | Meaning |
| --- | --- |
| 30-minute session idle timeout | Sessions inactive past 30 minutes expire per repository rules |
| Daily Redis snapshot | Snapshots may retain sessions active at snapshot time |
| 30-day backup retention | Session data may remain inside backups for up to 30 days |
| 7-day immutable backup | Backups cannot be modified/deleted during that window per vault policy |

Base retention on RPO/RTO, audit obligations, and personal data policies. Do not keep session backups indefinitely without clear justification. When regulations mandate personal data deletion, define how backups, DR replicas, and expiration workflows are handled.

## 11. Protecting Session Data on Devices

With Spring Session, full session data typically remains server-side. On devices, the critical elements are the session ID and any data the frontend caches or stores locally.

Browsers:

- Prefer HttpOnly cookies so JavaScript cannot directly read the session ID.
- Never copy the session ID into localStorage, sessionStorage, IndexedDB, or service worker caches.
- Never place the session ID in URLs, fragments, query strings, or analytics.
- Avoid caching responses holding personal or authentication data in service workers without explicit cache policies.
- Use appropriate Cache-Control headers, typically no-store for sensitive responses.
- Clear displayed/cached state on logout and session expiration.

Mobile or desktop applications:

- Use OS-protected secure storage for credentials if the architecture requires persisting tokens.
- Never store session IDs in log files, unencrypted local databases, or clipboards.
- Limit how long credentials are retained and wipe them on logout.
- Protect device backups and screen locks per platform policy.
- Avoid syncing credentials to personal cloud backups unless explicitly required and controlled.

If an application needs offline drafts or data, store minimal business data and encrypt where appropriate. Never turn local caches into long-term replicas of SecurityContext or session attributes.

## 12. Logs, Tracing, and Observability Tools

Session IDs routinely appear in request Cookie headers, Set-Cookie responses, or custom headers. Infrastructure components can record them in logs if defaults are left unfiltered:

- Reverse proxy access logs.
- API gateway logs.
- Application request logging.
- APM agents and distributed tracing.
- Error trackers, crash reports, and support bundles.
- HTTP client debug logs.

Redact Cookie, Set-Cookie, and custom session headers before writing logs. Never log full HttpSession attributes or SecurityContexts. When correlation is needed, generate a request ID that cannot be used for authentication and cannot derive the session ID.

Inspect logs of backup systems, restore jobs, and administrative tools as well. A Redis dump command or database export command can inadvertently land in shell history or CI artifacts.

## 13. Key Management and Rotation

Keys encrypting backups, storage, or session attributes must be managed separately from the data:

- Store keys in KMS/HSM or a secret manager.
- Separate key-usage permissions from backup-read permissions.
- Include a key identifier so systems know which key encrypted each backup.
- Rotate compatibly: applications can read old data while writing new data under the new key.
- Retain old keys as long as needed to restore backups still within retention.
- Destroy old keys only after dependent backups and ciphertexts expire or are re-encrypted.
- Audit every decryption, export, and key-administration action.

If a backup encryption key is lost, data may become unrecoverable. If a key leaks, attackers can decrypt captured backups. Test restores using real key-access workflows, not merely verifying that a snapshot was created.

## 14. Secure Backup and Restore Workflow

An actionable workflow:

1. Determine RPO/RTO and whether session data actually requires restoration.
2. Use Redis- or database-supported snapshot/backup mechanisms to ensure consistency.
3. Encrypt backups and transfer over TLS to a dedicated store.
4. Apply ACLs, immutable retention, and auditing.
5. Test restoration in an isolated environment prior to production.
6. Verify schemas, serializers, application versions, and data readability.
7. Reconcile session revocation states, account locks, and authentication versions.
8. If old session validity cannot be guaranteed, purge/rotate session namespaces and require re-login.
9. Open traffic only after confirming all instances share the same repository and configuration.
10. Record timestamp, snapshot ID, key ID, operator, and verification results.

Never run test restores against a live production session store shared by running instances. Restoring can overwrite fresh sessions, undo recent logouts, or resurrect revoked credentials.

## 15. Testing Data Protection and Backups

Testing must verify protection of both live data and backup copies:

| Scenario | How to Test | Expected Verification |
| --- | --- | --- |
| HTTP transport | Send requests over HTTPS | Secure cookie issued and never sent over HTTP |
| Proxy-to-app | Inspect internal hop | TLS or network boundary protected per design |
| Redis TLS | Connect with valid cert and test invalid cert | Encrypted connection; certificate validation works |
| JDBC TLS | Connect to database with verify-full | Correct hostname/cert; never downgrades to plaintext |
| Cookie flags | Inspect Set-Cookie | HttpOnly, Secure, SameSite, Path, and Domain match policy |
| Header resolver | Inspect request/response headers | ID absent from logs; client deletes ID on logout |
| Backup encryption | Inspect backup artifacts and read permissions | Backups encrypted and accessible only to authorized roles |
| Restore | Restore snapshot in isolated environment | Sessions and serializers read cleanly; revocation workflow applied |
| Session revoked before snapshot restore | Take snapshot, log out, then restore snapshot | Revoked session rejected post-restore per policy |
| Retention | Run backup expiration lifecycle | Expired backups deleted per policy |
| Log redaction | Issue request with session cookie/header | Logs, traces, and error reports contain no credentials |
| Device storage | Inspect browser/mobile client | ID not stored in insecure storage areas |

Do not merely check that a backup file exists. Performing an actual restore, decryption, session read, revoked-session check, and backup access audit proves the workflow can operate safely.

## 16. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Session ID appears in logs | Proxy or application logger records Cookie/headers | Redact before writing and review log retention |
| Backups contain readable data | Unencrypted snapshots or overly broad permissions | Enable encryption, ACLs, auditing, and retention |
| Redis TLS fails to connect | Wrong certificate, hostname, or trust store | Inspect cert chain and hostname; never disable verification |
| Browser still sends cookie over HTTP | Cookie missing Secure or proxy/forwarded scheme wrong | Enable HTTPS and inspect cookie/proxy configuration |
| Logged-out session revives after restore | Backup predates revocation | Switch namespace, purge sessions, or use auth generations |
| Mobile app keeps using old ID | Client fails to wipe secure storage on logout/401 | Fix logout and credential-expiry handling |
| Expired backups persist | Retention not applied to replicas or immutable copies | Audit full lifecycle and replication |
| Unable to decrypt backup | Old KMS key destroyed or missing decrypt permission | Retain keys per retention policy and test restores regularly |
| Session attributes leak in APM | Agent captures unfiltered payloads/headers | Configure redaction and limit capture |

## 17. Implementation Checklist

- [ ] Inventory session attributes and classify sensitive data.
- [ ] Avoid storing passwords, secrets, or long-lived tokens in sessions unnecessarily.
- [ ] Enable HTTPS and appropriate Secure, HttpOnly, SameSite cookie flags.
- [ ] If using a header resolver, protect the header and client secure storage.
- [ ] Encrypt proxy-to-app, app-to-Redis/JDBC, and backup transport hops per trust boundaries.
- [ ] Enable encryption at rest for Redis/databases, snapshots, and object storage.
- [ ] Enforce least-privilege Redis/database ACLs and separate runtime from backup/admin accounts.
- [ ] Redact Cookie, Set-Cookie, and session headers in logs/APM/traces.
- [ ] Manage keys through KMS/HSM/secret managers with a rotation plan.
- [ ] Set appropriate backup retention; recognize backups can outlive session TTLs.
- [ ] Establish restore procedures that prevent resurrecting logged-out or revoked sessions.
- [ ] Test TLS, cookie flags, backup decryption/restoration, retention, and log redaction.

Spring Session enables sharing sessions across instances, yet also turns the session store and its backups into critical security assets. Protect session IDs on clients, encrypt every transport channel and storage tier, restrict Redis/JDBC access, govern backups and keys, and handle restores carefully so revoked sessions cannot be resurrected. A sound security posture must be verified end-to-end from browser to repository and across the entire backup lifecycle—never relying on a single HTTPS flag or disk encryption setting alone.

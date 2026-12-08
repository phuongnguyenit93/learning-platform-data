# Credential Protection and Choosing Password Hashing Mechanisms

Java applications running on Apache Tomcat routinely receive login credentials, create sessions, and enforce access control. User passwords may be verified by a Tomcat `Realm` or by an application framework, yet in either case improper storage means a single database leak can lead to mass account takeover. Beyond passwords, systems must also protect JDBC DataSource credentials, API keys, client secrets, private keys, and Tomcat administrative accounts.

This lesson belongs to the **Authentication and Authorization** chapter of the Tomcat operations module. It explains how to choose an adaptive password hashing algorithm, manage salts/peppers/cost parameters, configure `CredentialHandler` and `Realm` on Tomcat 10.1, migrate legacy verifiers, prevent credential leaks in logs and configuration files, and run staging verification tests.

**Core principle:** Human-chosen passwords should be hashed with a dedicated algorithm such as Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate parameters; never store plaintext, Base64, or a single pass of SHA-256. Password hashing protects data at rest if leaked, but it does not replace HTTPS, MFA, brute-force defenses, or session management.

## 1. Classifying credentials before selecting protections

Not every credential should be handled like a user password.

| Credential type | Example | Appropriate protection |
|---|---|---|
| Human-chosen password | Web login password | Password KDF with unique salt, cost, and algorithm metadata |
| Session ID | `JSESSIONID` cookie | Unpredictable random ID, secure cookies, rotation, and invalidation |
| High-entropy API key | 256-bit random token | Display only at creation; store verifier/hash/HMAC, scopes, and revocation |
| Database connection password | JDBC DataSource password | Secret manager or controlled config injection, least privilege, and rotation |
| OAuth client secret | Application credential | Secret manager/HSM/KMS; never place in WAR or logs |
| TLS private key | HTTPS Connector key | Protected keystore, restricted read permissions, and certificate lifecycle management |
| Password-reset token | Single-use token | Random token, short expiry, stored verifier in DB, revoked after use |
| Tomcat admin account | Manager/Host Manager user | Secure password verifier, network restrictions, dedicated roles, and access controls |

User passwords never need to be decrypted: login only checks whether the submitted candidate produces a verifier matching the stored record. Conversely, Tomcat must recover the database secret at runtime to connect; merely hashing a JDBC password will not let clients authenticate to a database over standard protocols.

### 1.1. Who is responsible for authentication?

~~~mermaid
flowchart TD
    A["Login request over HTTPS"] --> B{"Authentication model"}
    B --> C["Container-managed"]
    B --> D["Application-managed"]
    B --> E["IdP / SSO"]
    C --> F["Tomcat Authenticator + Realm"]
    F --> G["CredentialHandler"]
    G --> H["Credential store"]
    D --> I["Security Framework / Password Encoder"]
    I --> H
    E --> J["OIDC / SAML, external IdP"]
    H --> K["Authentication outcome"]
    J --> K
    K --> L["Session, principal, and authorization"]
~~~

- **Container-managed security:** Tomcat `Realm` reads users, roles, and credentials; `CredentialHandler` matches the stored value.
- **Application-managed security:** a Servlet or framework calls its own password encoder; configuring a handler in Tomcat does not alter the framework's algorithm.
- **Identity provider:** the IdP may hold user passwords; Tomcat/the app must still protect client secrets, tokens, sessions, and IdP connection settings.

Never deploy two independent authentication flows without clearly defining the source of truth and verifier format.

## 2. Why must passwords be hashed with a dedicated algorithm?

Once a user table is exfiltrated, attackers can guess passwords **offline**. Login-endpoint rate limits cannot stop offline guessing on their hardware. If the database stores plaintext, attackers need no guessing at all. If it stores bare single-round SHA-256, they can compute hashes at massive speed across common password lists.

### 2.1. Comparing encoding, encryption, and hashing

| Storage approach | Assessment | Suitable for user passwords? |
|---|---|---|
| Plaintext | Immediately readable if DB/file leaks | **No** |
| Base64, hex | Merely data encoding; trivially reversible | **No** |
| AES encryption | Reversible if key is compromised; adds key-protection burden | Generally **no** |
| Bare MD5/SHA-1/SHA-256 | Fast digests suited to other tasks, weak against offline guessing | **No** |
| SHA-256 plus one fixed salt | Still fast; shared salt reduces defensive value | **No** |
| Argon2id, scrypt, bcrypt, PBKDF2 | Tunable cost, purpose-built verifier | **Yes**, when configured properly |

SHA-256 remains valuable for integrity, HMAC, and digital signatures. Being collision-resistant does not make a single round of SHA-256 suitable for storing guessable passwords.

### 2.2. Hashing does not make passwords invincible

A password KDF only **raises the cost per guess**. Short passwords, passwords on common lists, or previously breached passwords can still be cracked. Complement hashing with:

- Sound password/passphrase policies.
- Blocking passwords known from breach datasets.
- MFA for accounts and high-risk actions.
- Rate limiting and credential-stuffing detection.
- Least-privilege permissions on databases and backups holding verifiers.
- Credential reset and revocation workflows.

## 3. Salt: random and unique per verifier

A salt is random data fed into the KDF alongside the password. Every new verifier needs a fresh salt, even when a user resets to the same password.

~~~text
User A:  password + saltA + cost -> verifierA
User B:  password + saltB + cost -> verifierB

When saltA != saltB, verifierA and verifierB differ
even if both users chose the same password.
~~~

Salts defeat precomputed hash tables and prevent identical hashes from revealing that two accounts share a password. **A salt is not a secret**: it can be stored right alongside the verifier.

Rules:

- Use a CSPRNG such as `java.security.SecureRandom`, or let the KDF library generate the salt.
- Never use username, email, current timestamp, or a constant string as the salt.
- Never reuse one salt across multiple accounts.
- Store the salt and encoding format cleanly so the verifier stays parseable.
- If using 16 bytes of random salt as in this lesson's examples, store all 16 bytes or their encoded representation.

## 4. Work factor: balancing defense and Tomcat capacity

Password hashing algorithms provide parameters to make password verification resource-intensive:

- **Argon2id:** memory size `m`, iterations `t`, parallelism `p`.
- **scrypt:** cost `N`, block size `r`, parallelization `p`.
- **bcrypt:** logarithmic work factor, commonly called cost.
- **PBKDF2:** iteration count and HMAC function such as HMAC-SHA256.

Raising cost forces both defenders and attackers to spend more resources. That slows offline brute force while increasing CPU/RAM usage per login request.

### 4.1. How to benchmark

1. Choose the algorithm, library/JDK version, and security policy.
2. Start from current security guidance reference parameters.
3. Measure p50, p95, and p99 hash/verify durations on production-like hardware.
4. Test concurrent logins and burst scenarios.
5. Monitor CPU, memory, GC, Tomcat busy threads, and credential store lookup time.
6. Set rate limits and a cap on concurrent verifications.
7. Embed cost metadata in verifiers so older records remain readable after raising protection levels.
8. Re-benchmark periodically as hardware, traffic, and policies evolve.

For instance, if each Argon2id verification requires roughly 19 MiB of working memory, 100 concurrent verifications may require nearly 1.9 GiB for working memory alone, before JVM overhead and implementation buffers. That is an illustrative calculation, not a live measurement.

**Do not raise cost unboundedly:** an overly slow algorithm turns the login endpoint into a denial-of-service vector.

## 5. Choosing Argon2id, scrypt, bcrypt, or PBKDF2

At the time of writing, the OWASP Password Storage Cheat Sheet provides these starting points; re-evaluate during deployment and check updates in current documentation.

| Algorithm | Strengths | When to choose | Reference parameters |
|---|---|---|---|
| **Argon2id** | Memory-hard, tunable memory and CPU cost | Preferred for new apps with a trusted library | `m=19456 KiB, t=2, p=1` or equivalent configuration |
| **scrypt** | Memory-hard, widely available in libraries | When Argon2id is unsuitable/unavailable | `N=2^17, r=8, p=1` |
| **bcrypt** | Broadly deployed, compatible with legacy systems | When already using bcrypt with a safe library | Minimum cost 10, tuned to load |
| **PBKDF2-HMAC-SHA256** | Long-standing standard, built into JCA/JDK, easy Tomcat fit | FIPS environments or using `SecretKeyCredentialHandler` | Starting around 600,000 iterations per OWASP |

### 5.1. Argon2id

Argon2id is a strong default for new applications because memory cost makes parallel hardware guessing expensive. When using Argon2id:

- Use a reputable, maintained, well-tested implementation.
- Prefer standard library output formats, typically a **PHC string** encoding algorithm, version, cost, salt, and hash.
- Size memory cost against concurrent authentication load.
- Keep `p` aligned with KDF parallelism; do not confuse it with Connector thread count.
- Never implement cryptographic primitives from scratch.

Tomcat 10.1 does not ship a built-in `Argon2idCredentialHandler` among its standard handlers. If authentication lives in the framework/app, use the framework's Argon2id password encoder. If a Realm must verify Argon2id, either build an audited custom `CredentialHandler` or move authentication to a component supporting it natively.

### 5.2. scrypt

scrypt is also a memory-hard KDF. Its parameters `N`, `r`, and `p` are not comparable to PBKDF2's iteration count; never copy numbers across the two algorithms.

Use scrypt when a vetted library is available and Argon2id cannot be used; persist full cost and salt metadata.

### 5.3. bcrypt and the 72-byte limit

Many bcrypt implementations process at most 72 bytes of input. Do not silently truncate long passwords, as two passwords sharing the same first 72 bytes produce identical verifiers.

Measure length in encoded bytes (usually UTF-8), not Unicode character count. Avoid ad-hoc pre-hashing with SHA-256 before bcrypt to bypass the limit: poorly designed compositions risk null-byte truncation and password-shucking issues.

### 5.4. PBKDF2

PBKDF2-HMAC-SHA256 runs many HMAC rounds rather than a single SHA-256 pass. Where FIPS compliance is required, use a validated provider/cryptographic module; **merely selecting the name PBKDF2 does not prove FIPS compliance**.

In Java, this commonly uses:

~~~java
SecretKeyFactory factory =
    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
~~~

PBKDF2 is not memory-hard like Argon2id/scrypt, yet benefits from built-in JCA support and native compatibility with Tomcat's built-in handler.

## 6. Pepper: an extra defense layer separate from the database

A pepper is a secret additionally applied when creating/verifying verifiers, unlike a salt:

| Property | Salt | Pepper |
|---|---|---|
| Secret? | No | Yes |
| Unique per password? | Yes | Usually shared across many passwords |
| Stored where? | Alongside the verifier | Secret manager/KMS/HSM separate from the DB |
| Easy to rotate? | Regenerated on password change | Typically complex due to rehashing/resetting |
| Replaces a KDF? | No | No |

Approaches include pre-hash peppering or post-hash keyed HMAC. Follow vetted library/policy designs rather than concatenating a pepper onto a password and calling a fast hash.

If an attacker steals both the DB and the pepper, the separation benefit vanishes. Therefore:

- Never store a pepper in `tomcat-users.xml`, the WAR, source code, or shared DB backups.
- Manage key versions and recovery behavior if the secret manager is unavailable.
- Design rotation/revocation procedures before adopting a pepper.
- Losing or mis-rotating a pepper can lock out all users unless a transition path exists.

## 7. Storing verifier formats with algorithm and cost

A verifier must encode enough metadata to verify in the future. Conceptual layout:

~~~text
<algorithm-id>$<parameters-or-version>$<salt>$<derived-hash>
~~~

Illustrative examples, **not real verifiers**:

~~~text
argon2id$v=19$m=19456,t=2,p=1$<salt>$<hash>
pbkdf2-sha256$600000$<salt-base64>$<hash-base64>
~~~

An Argon2id PHC string follows a library-specific format, typically starting with `$argon2id$`. Tomcat's `SecretKeyCredentialHandler` uses its own hex-encoded format for salt and derived key. Two systems both claiming "PBKDF2" may not parse each other's verifiers.

### 7.1. Plan for future upgrades

When policy evolves:

- New users receive verifiers using the new cost/algorithm.
- Older verifiers remain readable during a transition period via compatible migration settings.
- Upon successful login, the application can rehash the password under the new policy.
- For dormant users who never log in, define a deadline forcing resets or restricting access until changed.

You cannot recover the original password from an old verifier to re-run a new KDF directly. Hashing **an old hash string** is not equivalent to hashing the original password.

## 8. Tomcat Realm and CredentialHandler

In container-managed authentication, a Tomcat `Realm` manages the source of usernames, credentials, and roles. A Realm can live inside `Engine`, `Host`, or `Context` with distinct scopes.

Common Realms:

- `UserDatabaseRealm`: uses `UserDatabase`, typically backed by `conf/tomcat-users.xml`.
- `DataSourceRealm`: uses database user/role tables via a JNDI DataSource.
- `JNDIRealm`: integrates LDAP/directory services.
- `JAASRealm`: based on a JAAS `LoginModule`.
- `CombinedRealm` and `LockOutRealm`: compose multiple Realms or add lockout protection.

`CredentialHandler` is declared **nested inside a Realm** to compare user-entered credentials against stored verifiers in that Realm.

### 8.1. Key CredentialHandlers in Tomcat 10.1

| Implementation | Function | Security notes |
|---|---|---|
| `MessageDigestCredentialHandler` | Digests via `MessageDigest`, supports legacy formats | Without an algorithm configured, may compare **plaintext** |
| `SecretKeyCredentialHandler` | Generates/verifies via `SecretKeyFactory` such as PBKDF2 | Must explicitly set algorithm, salt, iterations, and key length |
| `NestedCredentialHandler` | Tries child handlers sequentially | Aids migration; does not auto-rehash or write to DB |
| Custom `CredentialHandler` | Handles custom formats as needed | Requires audit, dependency/classloader care, and thorough testing |

**Warning:** Tomcat may instantiate a default `MessageDigestCredentialHandler` if no handler is declared on a Realm. Never assume a Realm hashes passwords securely by default.

### 8.2. Difference from framework authentication

If an application uses Spring Security or its own password encoder library, Tomcat's `CredentialHandler` does not automatically apply to framework-managed user tables. Trace the exact `login -> verifier -> source of truth` path before making changes.

## 9. Configuring PBKDF2 in Tomcat DataSourceRealm

Illustrative **fragment** for Tomcat 10.1 inside a Context holding a JNDI DataSource named `jdbc/AuthDB` and matching schema:

~~~xml
<Context>
    <Realm
        className="org.apache.catalina.realm.DataSourceRealm"
        dataSourceName="jdbc/AuthDB"
        localDataSource="true"
        userTable="app_users"
        userNameCol="username"
        userCredCol="password_verifier"
        userRoleTable="app_user_roles"
        roleNameCol="role_name">

        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256"
            iterations="600000"
            saltLength="16"
            keyLength="256" />

    </Realm>
</Context>
~~~

This is not a complete Context descriptor to copy onto an unprepared server. `localDataSource="true"` must match where the DataSource is declared; if using a Global JNDI Resource, configure the appropriate scope. Table and column names are illustrative and are not auto-created by Tomcat.

In this configuration:

- `algorithm` must exist in the JCA provider used by Tomcat/JDK.
- `iterations` sets PBKDF2 round count when generating new verifiers.
- `saltLength` is in bytes; `keyLength` is in bits.
- The `password_verifier` column must be wide enough for the encoded salt, iterations, and hash.
- `DataSourceRealm` reads users and roles; it **does not manage registration or password updates**.
- The JDBC account used by the Realm needs only minimal read privileges, never DBA rights.

### 9.1. Tomcat's verifier format

`SecretKeyCredentialHandler` supports the form:

~~~text
<salt-hex>$<iteration-count>$<derived-key-hex>
~~~

Symbolic example:

~~~text
a1b2c3...$600000$9e8f7a...
~~~

This is a placeholder, not usable for login. This format differs from custom framework/app PBKDF2 formats even when the underlying KDF primitive shares the same name. `keyLength` must match the parameter used when generating verifiers.

### 9.2. Generating verifiers with the digest utility

Tomcat provides `digest.sh` on Linux and `digest.bat` on Windows. When generating PBKDF2 verifiers for a Realm, specify matching handler, algorithm, iterations, salt length, and key length.

Illustrative syntax in a **lab environment**:

~~~bash
"$CATALINA_HOME/bin/digest.sh" \
  -h org.apache.catalina.realm.SecretKeyCredentialHandler \
  -a PBKDF2WithHmacSHA256 \
  -i 600000 -s 16 -k 256 \
  -f /secure-lab/password-input.txt
~~~

`-f` reads test passwords from a file, one password per line. Use only restricted test files and delete them after use. Never place real passwords in command lines, shell history, CI outputs, or tickets. Tool output contains verifiers, so restrict access to it too since verifiers enable offline guessing.

Verify login with a test account on the exact target runtime before production use.

## 10. MessageDigestCredentialHandler and legacy credentials

Tomcat provides `MessageDigestCredentialHandler` for compatibility with older formats such as hex digests, `{MD5}`, `{SHA}`, `{SSHA}`, and `salt$iterationCount$digest`.

Example **unrecommended legacy configuration**:

~~~xml
<CredentialHandler
    className="org.apache.catalina.realm.MessageDigestCredentialHandler"
    algorithm="SHA-256"
    iterations="1"
    saltLength="0" />
~~~

A single unsalted round of SHA-256 is vulnerable to offline guessing. Do not treat moving from MD5 to bare SHA-512 as solving password security; all plain digests are designed to be fast.

### 10.1. Avoid confusing with HTTP DIGEST

`DIGEST` is a traditional HTTP authentication scheme. In legacy setups, it imposes specific requirements on HA1 and MD5 verifiers. That is **distinct** from choosing a modern KDF to store user passwords.

`BASIC` sends Base64 credentials in headers; Base64 does not encrypt data. Require HTTPS/TLS for both BASIC and FORM regardless of how securely passwords are hashed in the database.

## 11. NestedCredentialHandler and migration roadmap

A legacy system may hold verifiers from multiple algorithms. `NestedCredentialHandler` tries child handlers in declared order.

Illustrative fragment:

~~~xml
<Realm className="org.apache.catalina.realm.DataSourceRealm"
       dataSourceName="jdbc/AuthDB"
       localDataSource="true"
       userTable="app_users"
       userNameCol="username"
       userCredCol="password_verifier"
       userRoleTable="app_user_roles"
       roleNameCol="role_name">

    <CredentialHandler
        className="org.apache.catalina.realm.NestedCredentialHandler">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256"
            iterations="600000"
            saltLength="16"
            keyLength="256" />
        <!-- Temporary legacy support during migration only. -->
        <CredentialHandler
            className="org.apache.catalina.realm.MessageDigestCredentialHandler"
            algorithm="SHA-256" />
    </CredentialHandler>
</Realm>
~~~

**Do not misunderstand:** `NestedCredentialHandler` validates multiple formats, **it does not automatically upgrade old hashes in the database**. If a user authenticates via the SHA-256 handler, the row stays SHA-256 until an application/account manager performs a password change or rehash.

Sound workflow:

1. Inventory accounts by legacy format.
2. Design a clear version/format parser and test compatibility.
3. Temporarily deploy verification supporting both old and new formats.
4. Generate all new passwords/changes under the new policy.
5. For application-managed auth, rehash upon successful login and update in a controlled manner.
6. For read-only DB Realms, upgrade hashes via the account management service or enforce resets.
7. Monitor the share of remaining legacy credentials and set a cutoff date.
8. Remove the legacy handler and test rollout/rollback across multiple Tomcat instances.

Never leave plaintext or severely weak hashes indefinitely just to avoid password resets. Security plans need a migration end date.

## 12. Java example: PBKDF2 for application-managed passwords

This illustrates **application-level** hashing, not Tomcat `SecretKeyCredentialHandler`'s storage format. When using a framework with a built-in password encoder, prefer the audited encoder over maintaining custom parsers and KDF wrappers.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class PasswordHashes {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int SALT_BYTES = 16;
    private static final int KEY_BITS = 256;
    private static final int CURRENT_ITERATIONS = 600_000;

    private PasswordHashes() {}

    public static String create(char[] password)
            throws GeneralSecurityException {

        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);

        byte[] derived = derive(password, salt, CURRENT_ITERATIONS);
        try {
            Base64.Encoder encoder =
                Base64.getUrlEncoder().withoutPadding();

            return "pbkdf2-sha256$"
                + CURRENT_ITERATIONS + "$"
                + encoder.encodeToString(salt) + "$"
                + encoder.encodeToString(derived);
        } finally {
            Arrays.fill(derived, (byte) 0);
        }
    }

    public static boolean matches(char[] password, String stored)
            throws GeneralSecurityException {

        if (stored == null || stored.length() > 256) {
            return false;
        }

        String[] parts = stored.split("\\$", -1);
        if (parts.length != 4
                || !"pbkdf2-sha256".equals(parts[0])) {
            return false;
        }

        int iterations;
        byte[] salt;
        byte[] expected;

        try {
            iterations = Integer.parseInt(parts[1]);

            // Example bound preventing arbitrary cost from malformed records.
            if (iterations < 100_000 || iterations > 2_000_000) {
                return false;
            }

            Base64.Decoder decoder = Base64.getUrlDecoder();
            salt = decoder.decode(parts[2]);
            expected = decoder.decode(parts[3]);

        } catch (IllegalArgumentException ex) {
            return false;
        }

        if (salt.length != SALT_BYTES
                || expected.length != KEY_BITS / 8) {
            return false;
        }

        byte[] actual = derive(password, salt, iterations);
        try {
            return MessageDigest.isEqual(actual, expected);
        } finally {
            Arrays.fill(actual, (byte) 0);
            Arrays.fill(expected, (byte) 0);
        }
    }

    private static byte[] derive(
            char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {

        PBEKeySpec spec =
            new PBEKeySpec(password, salt, iterations, KEY_BITS);

        try {
            return SecretKeyFactory
                .getInstance("PBKDF2WithHmacSHA256")
                .generateSecret(spec)
                .getEncoded();
        } finally {
            spec.clearPassword();
        }
    }
}
~~~

Limitations of this example:

- Stores `pbkdf2-sha256$iterations$salt-base64$hash-base64`, which **differs** from Tomcat handler's hex format.
- Parser bounds iterations/sizes to prevent verifying corrupted records or triggering unbounded KDF cost.
- Systems carrying legacy records with lower costs need an explicit migration policy rather than rejecting older users automatically.
- Clearing `char[]` wipes one buffer copy, though HTTP/framework/JVM layers may still hold `String` or intermediate copies.
- Never log passwords/verifiers or return them to clients.
- Production still requires rate limiting, MFA, password policies, session management, and integration testing.

### 12.1. Clearing input passwords when owning the buffer

~~~java
char[] password = readPasswordFromRequest(); // Illustrative helper.
try {
    boolean valid = PasswordHashes.matches(password, storedVerifier);
    // Handle authentication state.
} finally {
    java.util.Arrays.fill(password, '\0');
}
~~~

`readPasswordFromRequest()` is not a built-in Servlet API. Do not write a custom HTTP request parser just to avoid `String`; prefer audited frameworks while minimizing plaintext retention in RAM where practical.

## 13. Rehash-on-login, resets, and concurrent updates

When a user logs in with the right password against a verifier using an older cost/algorithm, the system can upgrade it immediately:

~~~text
Read credential record and version
  -> Verify using the record's algorithm
  -> Invalid: return generic error
  -> Valid:
       If verifier meets current policy: complete login
       If verifier is outdated:
          Derive new verifier from entered password
          UPDATE record WHERE id=? AND version/old_hash=?
          If update fails: re-read record and handle concurrency
          Rotate session ID per security policy
~~~

Updating conditionally on `version` or `old_hash` prevents overwriting a password changed concurrently by another request. Use database transactions/CAS appropriate to your persistence model.

### 13.1. Without plaintext, equivalent upgrades are impossible

You cannot invert an existing hash to re-run a stronger KDF on the original password. For dormant accounts that have not logged in for a long time, set a deadline requiring a password reset or restrict access until changed.

### 13.2. Password reset lifecycle

- Return responses that do not reveal whether an account exists.
- Generate random, short-lived, single-use reset tokens.
- Store a verifier of the token with expiry and scope; never log raw tokens.
- Validate the token before accepting a new password.
- Generate a fresh salt and verifier under current cost.
- Revoke the reset token and related sessions/tokens per policy.
- Send a password-change notification without including the password.

## 14. Protecting secrets in Tomcat configuration and JNDI

A Realm may need a database username/password to reach its credential store. This secret **differs** from end-user passwords and must be supplied securely to Tomcat at runtime.

### 14.1. DataSource passwords

Conceptual configuration example:

~~~xml
<Resource name="jdbc/AuthDB"
          auth="Container"
          type="javax.sql.DataSource"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal:5432/auth"
          username="auth_reader"
          password="VALUE_FROM_MANAGED_SECRET_SOURCE"
          maxTotal="20" />
~~~

`VALUE_FROM_MANAGED_SECRET_SOURCE` is only a placeholder. **Tomcat does not automatically substitute arbitrary placeholder strings**: use the exact property source, JNDI, secret injection, or credential provider implemented and tested by your infrastructure.

Never store real passwords in source repositories, WARs, images, widely distributed `server.xml` files, pipeline artifacts, or tickets.

Safeguards:

- The Realm's DB account needs only read access to user/role tables if this path never writes.
- Separate the authentication-reading account from the account-management/password-update account.
- Restrict read permissions on config files and secret mounts.
- Encrypt backups, bound retention, and audit access.
- Plan zero-downtime secret rotation without stalling connection pools unexpectedly.

### 14.2. tomcat-users.xml, Manager, and Host Manager

`$CATALINA_BASE/conf/tomcat-users.xml` can serve both `UserDatabaseRealm` and Manager/Host Manager UIs. Restrict OS file permissions and protect verifiers with your chosen `CredentialHandler`.

- Never enable default accounts or guessable credentials in production.
- Grant Manager/Host Manager roles strictly to those who need them.
- Restrict Manager access via firewall/VPN; never expose it publicly unnecessarily.
- Use separate accounts—never reuse DB passwords or application credentials.
- Never put admin passwords in command lines, CI logs, readable scripts, or deployment guides.

## 15. TLS, form authentication, logging, and credential lifetimes

### 15.1. Hashing in the DB does not protect passwords sent over HTTP

Passwords are hashed on the server after arrival. If a user submits over cleartext HTTP, anyone on the network path can read the password.

Require HTTPS for login and session-handling pages. Example `web.xml` fragment:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Account Pages</web-resource-name>
        <url-pattern>/login</url-pattern>
        <url-pattern>/account/*</url-pattern>
    </web-resource-collection>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>
~~~

This supports container-managed transport guarantees. You still need proper Connector/TLS or reverse proxy settings, secure forwarded-header handling, HSTS, and `Secure` cookies.

### 15.2. Logs must never contain credentials

Never log:

- Request bodies containing passwords.
- `Authorization` headers or bearer/API tokens.
- `JSESSIONID` cookies and reset links.
- Password hashes/verifiers or peppers.
- JDBC connection strings containing passwords.
- Full error stack traces leaking secrets through parameters.

Log request correlation IDs, timestamps, authentication error categories, outcomes, policy-compliant account identifiers, and rate-limit signals. Avoid raw usernames/emails as metric labels due to high cardinality.

### 15.3. Heap dumps are also sensitive data

Heap dumps can contain live passwords in RAM, `String`s, `char[]` buffers, verifiers, tokens, and configuration strings. Restrict read access, encrypt/store securely, and purge per retention policy. Never upload heap dumps to public tools automatically.

## 16. Online attacks: brute force, credential stuffing, and enumeration

Password hashing slows offline cracking; it is **insufficient** to protect live login endpoints from online guessing.

Combine layered defenses:

- Rate limits by account, IP, network range, device risk, and global load.
- Concurrency caps on password hashing to prevent saturating Tomcat worker threads.
- MFA, especially for admin accounts and sensitive operations.
- Password reset protections and breached-password checks.
- Avoid reporting "username not found" differently from "wrong password."
- Minimize large timing discrepancies between existing and nonexistent accounts.
- Validate input length and encoding before running KDFs without silently truncating passwords.
- Monitor login failures, lockouts, and anomalous IPs/accounts.

Tomcat's `LockOutRealm` provides temporary lockouts, yet overly aggressive lockouts can be abused for user denial of service; it does not replace rate limiting, MFA, or KDFs.

### 16.1. Watch out for Unicode passwords

- Allow long passwords per sensible policy; avoid overly rigid composition rules.
- Enforce consistent encoding and normalization between registration and login.
- Never abruptly alter normalization on production data without a migration.
- With bcrypt, test the 72-**byte** limit present in many implementations.
- Never inadvertently trim or lowercase passwords.

## 17. Deploying across multiple Tomcat nodes

When multiple Tomcat instances share a database or session store:

1. All nodes must be able to verify existing formats.
2. KDF providers/JDKs and password policies must be compatible.
3. Cost parameters for generating new verifiers should be consistent cluster-wide.
4. Pepper/secret versions must be distributed securely to all participating nodes.
5. During a format rollout, older nodes must read the format or use a compatible rollout strategy.
6. Application code rollbacks cannot "roll back" verifiers already written in a new format unless older code understands that format.
7. After password changes, verify sessions and cached principals/roles update per policy.

Never verify login on a single node and assume the entire cluster behaves identically.

## 18. Common errors and how to investigate

| Symptom | Likely cause | What to check |
|---|---|---|
| Login fails after enabling PBKDF2 | Legacy hashes do not match new handler format | Check format/version with test data |
| `NoSuchAlgorithmException` | Provider lacks `PBKDF2WithHmacSHA256` | Check instance JDK/JCA providers |
| Realm starts yet users cannot log in | Wrong JNDI resource name, table, or column | Check Realm scope, DataSource, and schema |
| Account works on Node A yet fails on Node B | Config/pepper/provider mismatch | Compare releases and configs per node |
| `UserDatabaseRealm` still has plaintext | Missing handler or unmigrated credentials | Inspect config without logging passwords |
| Verifier truncated | Database column too short | Measure actual record length and alter schema |
| Login p99 spikes sharply | Iterations/cost or concurrency too high | Benchmark and cap concurrency |
| `NestedCredentialHandler` enabled yet hashes stay unchanged | Handler only verifies; does not auto-rehash | Add account management rehash flow |
| Unicode passwords break after deploy | Encoding/normalization changed | Compare code versions and test cases |
| DB access still leaks secrets | Password sitting in config/logs/backups | Secret manager, permissions, and rotation |

### 18.1. Diagnosing without leaking data

In staging, log structured non-secret fields like:

~~~text
auth.result=FAILED
auth.backend=DataSourceRealm
auth.algorithm_family=PBKDF2
auth.error_category=INVALID_CREDENTIAL
auth.request_id=...
~~~

Never include passwords, hashes, session IDs, or `Authorization` headers in logs. When investigating specific accounts, use access-controlled audit stores per policy.

## 19. Lab exercise: configuring and testing PBKDF2 on Tomcat

Goal: configure a stronger Realm handler, validate formats, benchmark performance, and test migration on **synthetic** data.

### Step 1. Preparation

- Tomcat 10.1 and a JDK supporting `PBKDF2-HMAC-SHA256`.
- Test database with `app_users` and `app_user_roles` tables plus a JDBC DataSource.
- Web application with resources protected by container-managed authentication.
- Test accounts granted appropriate roles; never use real passwords.
- Isolated environment without exposing Manager to the Internet.

### Step 2. Configure CredentialHandler

Apply the `DataSourceRealm` + `SecretKeyCredentialHandler` fragment from section 9 with exact JNDI name/scope, tables/columns, and lab cost parameters.

### Step 3. Generate test verifiers

Run `digest.sh`/`digest.bat` specifying algorithm, iterations, salt length, key length, and a protected input file. Verify the `salt$iterations$hash` format and insert the verifier into the column.

Never include input passwords or verifiers in public reports.

### Step 4. Functional logic tests

- Valid password → login succeeds with expected roles.
- Wrong password → rejected with generic message.
- Malformed verifier format → fails safely with zero secret leakage in logs.
- Nonexistent account → reveals no sensitive information.
- Password change/reset → new verifier gets a fresh salt.
- Logout → session invalidated per application/framework.

### Step 5. Benchmark and cap concurrency

Measure p50/p95/p99 verification latency as iterations increase per policy. Generate a small controlled burst while observing CPU, heap, Tomcat busy threads, and error rates; avoid impacting shared systems.

### Step 6. Test legacy migration

Create a legacy SHA-256 test account and a PBKDF2 account. In the lab, configure `NestedCredentialHandler` to verify both, then confirm the SHA-256 row **is not automatically replaced with PBKDF2**. Add reset or rehash-on-login logic in the user management component.

### Step 7. Report

| Check | Expected result | Measured result |
|---|---|---|
| Realm connects to credential store | PASS | Record result |
| Valid PBKDF2 password | Login succeeds | Record result |
| Wrong password | Safely denied | Record result |
| Malformed hash format | Fails safely | Record result |
| Secrets absent from logs | PASS | Record result |
| Concurrent login load | Within SLO and resource budget | Record result |
| Legacy migration | Dedicated update/reset flow exists | Record result |
| TLS and sessions | PASS | Record result |

## 20. Pre-production checklist

### Storage and cryptography

- [ ] No passwords stored as plaintext, Base64, or bare MD5/SHA.
- [ ] Appropriate KDF chosen: Argon2id/scrypt, or PBKDF2 when constrained.
- [ ] Unique random salt per verifier.
- [ ] Cost benchmarked under realistic load.
- [ ] Verifier stores algorithm/version/cost for future upgrades.
- [ ] No silent truncation of long passwords, especially with bcrypt.
- [ ] If using a pepper, secret is isolated from DB and has a rotation plan.

### Tomcat and Realm

- [ ] Clarified container-managed, framework-managed, or IdP authentication.
- [ ] Realm placed at the right `Engine`/`Host`/`Context`.
- [ ] `CredentialHandler` explicitly sets algorithm/cost/salt/key length.
- [ ] Stored verifiers match handler format.
- [ ] Legacy/plaintext handlers have a retirement deadline.
- [ ] User/role store and JNDI resource have least-privilege permissions.
- [ ] Manager/Host Manager restrict access to authorized accounts and admin networks.

### Application and operations

- [ ] Login requires HTTPS and secure session cookies.
- [ ] MFA, rate limits, and credential-stuffing detection are in place.
- [ ] Password resets use single-use tokens and revoke properly.
- [ ] Passwords/verifiers/Authorization absent from logs, traces, and metrics.
- [ ] Secrets managed via protected stores, never bundled inside WARs.
- [ ] Runbooks exist for credential leaks, DB secret rotation, and session revocation.
- [ ] All cluster nodes support active verifier and secret versions.
- [ ] Upgrade/rollback/migration and Unicode passwords tested in staging.

## 21. Expected learning outcomes

Learners can explain why passwords require an adaptive KDF, choose algorithms and parameters based on threat models, distinguish salts from peppers, configure PBKDF2 in Tomcat Realms, and generate correctly formatted verifiers. Additionally, learners understand the limits of `NestedCredentialHandler`, design legacy credential migrations, protect secrets in JNDI/Manager, and verify through testing that authentication, logging, TLS, and multi-node rollouts operate securely.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): algorithms, salts, peppers, work factors, and migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login, anti-enumeration, and password protection.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens and password-change workflows.
- [Apache Tomcat 10.1 — CredentialHandler](https://tomcat.apache.org/tomcat-10.1-doc/config/credentialhandler.html): handlers, attributes, and verifier formats.
- [Apache Tomcat 10.1 — Realm](https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html): Realms and `DataSourceRealm`.
- [Apache Tomcat 10.1 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html): authentication setup and the digest utility.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): runtime hardening, Manager, and applications.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): password and authentication policy reference; check the applicable revision for your organization.

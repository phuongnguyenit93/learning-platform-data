# Detecting Insecure Cryptography, Randomness, and Sensitive Data Handling

## Lesson Objectives

In **Java and Spring** applications, a security flaw can hide in a single line of code: using a cipher mode that does not protect integrity, reusing a nonce, generating password-reset codes with a predictable generator, hashing passwords with an overly fast digest, or logging access tokens. These flaws do not necessarily cause compile errors, HTTP failures, or unit test failures. They typically surface only when examining the **security semantics of APIs**, **data sources**, **usage flows**, and **key/secret management workflows**.

In the **DEVSECOPS_SAST_DAST** module, learners distinguish **SAST** (analyzing code without running the app along live flows) from **DAST** (testing a running application), pick appropriate techniques, read and verify alerts, handle false positives, and integrate **Semgrep**, **CodeQL**, and **ZAP** into CI/CD. This lesson focuses on using SAST to **detect and verify** insecure cryptography, randomness, and sensitive data handling in Java/Spring; dynamic testing plays only a supplementary role within authorized scope and permissions.

After this lesson, you will be able to:

1. Spot signs of using **cryptographic algorithms, modes, and parameters** unsuitable for the security objective.
2. Distinguish **Random/ThreadLocalRandom/Math.random** from **SecureRandom** by use case, and recognize risks of predictable or reused tokens, OTPs, and nonces.
3. Locate leakage paths for **passwords, tokens, keys, and personal data** across source code, config, responses, logs, and traces in Spring.
4. Read alerts from Semgrep/CodeQL, verify context, and distinguish TP/FP and analysis gaps.
5. Write test rules/fixtures and design CI/CD quality gates without equating **0 findings** with **absolute safety**.

> Examples use dummy classes, URLs, accounts, and values only. Never place real keys, real passwords, customer data, or sensitive log excerpts into lab exercises or reports.

## 1. Classify the Security Goal Before Choosing Rules

There is no single "secure crypto" function for every situation. First identify **what the application wants to protect and against whom**.

| Purpose | Java/Spring Example | Properties to Guarantee | Risk-Prone Approaches |
| --- | --- | --- | --- |
| **Data encryption** | Protecting document content or stored data | Confidentiality; often also integrity and authenticity | AES/ECB, custom modes, GCM nonce reuse, keys embedded in code |
| **User password storage** | Spring Security `PasswordEncoder` | Resistant to offline guessing; proper salt and computational cost | Plaintext, MD5/SHA-1, or bare SHA-256 for passwords |
| **Security tokens** | Password reset, sessions, API credentials | Unpredictable, sufficient entropy, expiration, scoped permissions | `new Random()`, `Math.random()`, system time as seed |
| **OTP codes** | Verifying sensitive actions | Unpredictable; expiration, attempt limits, anti-replay | Standard PRNG, no rate limit, no expiration |
| **Nonce/IV** | AES-GCM | Never reused with the same key; proper format and length | Constant bytes, fixed seed, poorly managed counters |
| **Integrity/authentication checks** | Digital signatures, HMAC, AEAD tags | Prevent tampering and verify origin per trust model | Using an unkeyed checksum instead of a MAC |
| **Sensitive data handling** | Controllers, DTOs, loggers, actuators, traces | Minimize collection, disclosure, retention, and access | Logging bearer tokens, passwords, or cookies, or returning them in responses |

A call to `MessageDigest.getInstance("SHA-256")` can be completely reasonable for a non-security checksum, yet is **not a solution for storing user passwords**. Conversely, using `SecureRandom` properly still does not make an OTP safe if the app allows unlimited guesses or never expires tokens.

### 1.1. Separate Risky APIs from Risky Usage

SAST detects algorithm strings and API calls well, yet final conclusions must weigh:

- **The data:** passwords, keys, payment details, confidential content, or non-sensitive data?
- **Role of the data:** is the hash storing passwords, deduplicating files, or signing authentication?
- **Threat actor:** database reader, log reader, someone able to tamper with ciphertext, or token guesser?
- **Key/nonce lifecycle:** generation, storage, distribution, rotation, revocation, and preventing reuse.
- **Execution context:** production, test fixtures, un-deployed sample code, or reachable branches.

A rule matching only an API is an **investigation signal**, not proof an attacker can exploit it. Still, never mark a finding false positive merely because it was "not reproduced" in DAST: many cryptographic flaws never manifest in an easily observable HTTP response.

## 2. Detecting Insecure Algorithms and Cipher Modes

Java Cryptography Architecture/JCE provides APIs such as `Cipher`, `MessageDigest`, `Mac`, `Signature`, and `KeyGenerator`. SAST rules typically start at `getInstance(...)` calls and trace configuration/data flows.

### 2.1. Indicators Requiring Evaluation

| Indicator in Code | Issue to Examine | Classification Notes |
| --- | --- | --- |
| `Cipher.getInstance("DES/...")` or `"DESede/..."` | Legacy block ciphers with design limits; avoid for new systems | Verify whether protecting sensitive data or reading legacy data only |
| `Cipher.getInstance("RC4")` | Legacy stream cipher with known weaknesses | Prioritize removal in new systems |
| `Cipher.getInstance("AES/ECB/PKCS5Padding")` | ECB leaks identical block patterns; provides no authentication | Check data, frequency, and mode migration plan |
| `Cipher.getInstance("AES")` | Mode depends on provider defaults; omits explicit mode/padding | Determine actual provider and transformation; specify mode explicitly |
| `Cipher.getInstance("AES/CBC/PKCS5Padding")` | CBC does not provide message authentication by itself | CBC is not automatically wrong if paired with proper encrypt-then-MAC; audit the full protocol |
| `Cipher.getInstance("AES/GCM/NoPadding")` | Solid AEAD mode when used rightly, yet risks nonce reuse or short tags | Mode name **alone is insufficient** to confirm safe implementation |
| `MessageDigest.getInstance("MD5")`, `"SHA-1"` | Older hashes weak against collision targets | May be a non-security checksum; inspect intent before concluding |
| `MessageDigest.getInstance("SHA-256")` for passwords | Too fast; lacks adaptive cost/salt of password storage schemes | SHA-256 is a useful primitive elsewhere; risk lies in misuse |
| Algorithm or provider read from a config variable | Literal-matching SAST patterns may miss | Inspect config source and permitted runtime values |

**Never invent algorithms or combine primitives without a vetted design.** For new data, prefer trusted libraries and policy-compliant AEAD designs; for legacy data, plan format migration, key management, and backward-compatible decryption.

### 2.2. Java Examples: AES/ECB and AES/GCM

Example **unsuitable** for encrypting recurring confidential data:

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;

class UnsafeEncryption {
    byte[] encrypt(SecretKey key, byte[] plaintext) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/ECB/PKCS5Padding");
        cipher.init(Cipher.ENCRYPT_MODE, key);
        return cipher.doFinal(plaintext);
    }
}
~~~

ECB encrypts identical plaintext blocks into identical ciphertext blocks under the same key, exposing data structure, and provides no authentication tag to detect tampering. Simply swapping `"AES/ECB/..."` for `"AES/GCM/..."` **is not enough** if the IV/nonce stays fixed or keys are mismanaged.

**AEAD encryption pattern** using AES-GCM with a fresh nonce per encryption:

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class GcmEncryption {
    private static final int NONCE_BYTES = 12; // 96-bit nonce
    private static final int TAG_BITS = 128;
    private final SecureRandom random = new SecureRandom();

    // key is provisioned and managed by an appropriate key-management mechanism.
    byte[] encrypt(SecretKey key, byte[] plaintext)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        // Illustrative format: nonce || ciphertext || tag.
        byte[] result = new byte[nonce.length + ciphertextAndTag.length];
        System.arraycopy(nonce, 0, result, 0, nonce.length);
        System.arraycopy(ciphertextAndTag, 0, result, nonce.length,
                ciphertextAndTag.length);
        return result;
    }
}
~~~

Conditions for this example to be valid:

1. **Secret keys** never appear in source code, logs, or public configs; manage via keystore/KMS/secret manager per organizational policy.
2. **Nonces must never repeat under the same key.** Generating 96 random bits is common, yet you must bound encryptions per key, collision risk, and key-rotation policy; high-volume systems may need deterministic nonce allocation schemes.
3. **GCM authenticates ciphertext:** on decryption, verify the tag via `doFinal` and **never accept plaintext** if verification fails. When using AAD, encryption and decryption must supply identical AAD.
4. **Data framing** must carry the nonce and any key/version metadata needed for decryption; nonces need not be secret, yet must be stored/transmitted accurately.
5. **Never reuse keys across unrelated purposes**, truncate tags arbitrarily, or fix nonces to make outputs "deterministic for comparison."

This classroom example illustrates **one aspect** of encryption; production systems also need key-management policies, message size bounds, AAD controls, error handling, migration, and specialist review.

### 2.3. An AES-GCM Flaw Easy to Overlook

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

class BrokenNonce {
    private static final byte[] FIXED_NONCE = new byte[12];

    byte[] encrypt(SecretKey key, byte[] message) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, FIXED_NONCE));
        return cipher.doFinal(message);
    }
}
~~~

This snippet specifies **AES/GCM**, yet a constant nonce will be reused across repeated calls under the same key. **Nonce reuse in GCM is a critical flaw** that breaks confidentiality and authenticity guarantees. A rule matching only `"AES/ECB"` misses this; inspect arguments passed to `GCMParameterSpec`, nonce generation flows, and key lifetimes.

Never assume every `new byte[12]` is a bug: a 12-byte array **subsequently filled via `random.nextBytes(nonce)`** can be a valid nonce. Rules flagging array allocation without tracking `random.nextBytes(nonce)` easily create false positives.

## 3. Password Hashing vs. Data Hashing: Do Not Conflate Them

### 3.1. Unsuitable Password Storage Pattern

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

class UnsafePasswordStorage {
    byte[] passwordDigest(String rawPassword) throws Exception {
        return MessageDigest.getInstance("SHA-256")
                .digest(rawPassword.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

SHA-256 is a valid cryptographic hash across many systems, yet **far too fast** for direct password storage. Anyone obtaining the database can brute-force passwords at high speed; this code offers no adaptive cost factor or per-password salt.

**Do not** patch this by looping SHA-256 thousands of times yourself or sharing a static salt. For user passwords, use a **dedicated password-hashing scheme** configured with cost parameters matched to system capacity and security policy.

### 3.2. Pattern Using Spring Security `PasswordEncoder`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;

@Configuration
class PasswordHashConfiguration {
    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }
}
~~~

When creating accounts, call `passwordEncoder.encode(rawPassword)` to produce the stored value; on authentication, call `passwordEncoder.matches(submittedPassword, storedHash)` rather than re-hashing and comparing strings manually. `DelegatingPasswordEncoder` embeds a scheme identifier in the stored hash, facilitating policy upgrades and migrations.

Choosing among **Argon2id, scrypt, bcrypt, or PBKDF2** depends on policy, library support, and acceptable compute cost. Default settings in a framework version do not automatically meet every requirement; verify the active scheme/cost, operate migrations cleanly, and avoid logging both raw passwords and hashes.

### 3.3. When MD5/SHA-1 Appears in Code

A `MessageDigest.getInstance("MD5")` alert merits attention, yet note:

- If used for **signatures, tamper-resistance against adversaries, certificates, or authentication**, MD5/SHA-1 is unsuitable for modern collision-resistance goals.
- If used to fingerprint duplicate files in a **non-adversarial** task, it may merely be a technical choice to review rather than an exploitable flaw.
- If used as a **password hash**, neither MD5 nor bare SHA-256 is an acceptable password-storage scheme.
- If used in **HMAC**, evaluate the primitive, key, protocol, and goal; an **unkeyed hash** is not equivalent to a MAC.

SAST should point out **locations and usage flows**, while TP/FP verdicts and severity rest on your threat model. Never declare an algorithm "safe" just because its name contains `SHA`.

## 4. Randomness: "Looks Random" Differs from "Unpredictable"

### 4.1. Standard PRNGs vs. CSPRNGs

| API | Typical Use | Use for Secrets/Tokens/Nonces? |
| --- | --- | --- |
| `new java.util.Random()` | Simulations, sampling, non-sensitive test data | **No**; unsuitable where unpredictability against attackers is needed |
| `ThreadLocalRandom.current()` | Fast multi-threaded randomness for non-sensitive tasks | **Not** a cryptographic random source |
| `Math.random()` | Non-sensitive random behavior | **Unsuitable** for generating secrets |
| `new SecureRandom()` | Java's cryptographic random number generator | **Suitable** when used properly with valid entropy and algorithm/provider |
| `UUID.randomUUID()` | UUID v4; JDK implementations use a cryptographically strong PRNG | Do **not** blindly assume weak; evaluate entropy, purpose, and token lifecycle per system |

**Crucial distinction:** safety cannot be judged by data-type name alone. `SecureRandom` used to generate a 4-digit code with unlimited attempts still invites guessing. A UUID used as an **object identifier** does not automatically become authorization. Conversely, `UUID.randomUUID()` in the JDK is not a default example of a predictable generator.

### 4.2. Unsuitable Token Generation Using `Random`

~~~java
import java.util.Random;

class UnsafeResetToken {
    String newResetCode() {
        // Illustrates the flaw only: never use a standard PRNG for security codes.
        int code = new Random().nextInt(1_000_000);
        return String.format("%06d", code);
    }
}
~~~

The code space holds only **one million possibilities** and uses a PRNG not designed against prediction; lacking rate limits, TTL, anti-replay, and user binding magnifies the risk. Not every 6-digit OTP is unusable; they fit only within properly engineered **online verification and rate-limiting controls**.

### 4.3. High-Entropy Reset Token Pattern

~~~java
import java.security.SecureRandom;
import java.util.Base64;

final class ResetTokenGenerator {
    private static final int TOKEN_BYTES = 32;
    private final SecureRandom random = new SecureRandom();

    String newToken() {
        byte[] bytes = new byte[TOKEN_BYTES];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

In this example, the token carries 32 random bytes (256 bits before Base64URL encoding), suited for unpredictable reset tokens **when managed and used properly**. Still, application design also needs:

- Short appropriate TTL, **single-use** enforcement, bound to a specific account and action.
- Storing an appropriate derived hash for token verification instead of retaining raw tokens unnecessarily; constant-time comparison where needed.
- Rate limiting, abuse prevention, and revocation upon use or security state changes.
- Avoiding logging tokens or exposing them in analytics, referrers, or unnecessary responses; secure transport channels.
- Account-recovery safeguards and anomaly alerts.

SAST can catch `new Random()` or `Math.random()` flowing into token creation, yet cannot automatically prove **rate limiting, TTL, or single-use policies** hold across all execution paths.

### 4.4. Seeds, Nonces, and Test Determinism

Patterns worth reviewing:

~~~java
import java.security.SecureRandom;
import java.util.Random;

class RandomPitfalls {
    int predictableCode() {
        return new Random(12345L).nextInt(1_000_000);
    }

    byte[] dangerousNonceForProduction() {
        // Even though named SecureRandom, fixed seeding and initialization
        // design must be audited; never rely on this for fresh nonces.
        SecureRandom random = new SecureRandom();
        random.setSeed(12345L);
        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        return nonce;
    }
}
~~~

**Java semantic note:** Calling `SecureRandom.setSeed(...)` on an already-initialized instance **does not necessarily reset** its state to a purely deterministic sequence; many providers mix the seed into existing entropy state. Hence a rule claiming "fixed `SecureRandom.setSeed` is strictly deterministic" can **overstate the flaw**. The pattern still merits review: manually injecting low-entropy seeds is never something production code should rely on. Evaluate the exact **provider, initialization, and entropy source**.

In **unit tests**, a fixed-seed PRNG is a valid way to make non-security test data repeatable. Never cite a test fixture as proof of a production vulnerability unless a path reaches live runtime.

## 5. Hard-Coded Encryption Keys and Secrets in Java/Spring

Code implementing AES-GCM cleanly is still insecure if keys are committed directly to the repository, reused across environments, or leaked via logs.

### 5.1. Indicators to Look For

| Indicator | Concern | Further Verification Needed |
| --- | --- | --- |
| `new SecretKeySpec("...".getBytes(...), "AES")` | Key may be hardcoded in source or binaries | Is it a real secret, demo placeholder, or test code? Used in production? |
| `private static final String JWT_SECRET = "..."` | Token-signing secret may be exposed in repo/artifacts | Signing algorithm, target environment, key management and rotation policy |
| `application.yml` containing real passwords/keys | Secrets can enter Git, CI artifacts, and images | Repo access scope? Are secrets externalized? |
| `Cipher.init(..., fixedKey, fixedNonce)` | Key/nonce reuse or weak key | Repeated under same key, who allocates nonces, how many messages? |
| Logging entire `Properties` or config objects | May contain keys/passwords/tokens | Which logging is active, and is masking genuinely effective? |

Code that **must not be used** to protect real data:

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.spec.SecretKeySpec;

class HardCodedKeyExample {
    SecretKeySpec key() {
        // Completely dummy string illustrating hardcoded keys in source only.
        byte[] bytes = "EXAMPLE_ONLY_KEY".getBytes(StandardCharsets.UTF_8);
        return new SecretKeySpec(bytes, "AES");
    }
}
~~~

Sample values are unusable in production and **must never encrypt real data**. The core issue is **never packaging secrets statically inside code/artifacts**; AES keys must also have valid lengths and secure generation/distribution.

### 5.2. Provisioning and Using Secrets Across Their Lifecycle

A sound design typically:

1. Provisions keys/secrets via an organization-approved manager (KMS, HSM, keystore, or secret manager), never from a string literal in source.
2. Grants runners/services read access only to keys needed for their environment and role.
3. Never prints keys in exceptions, debug logs, diagnostics, traces, or SAST reports.
4. Enforces rotation/revocation policies, key versioning, and backup/recovery per business needs.
5. Accounts for secret exposure across memory, artifacts, environment variables, volumes, and logs; **putting a secret in an environment variable does not automatically prevent all leaks**.

**Hard-coded keys** and **hard-coded passwords** do not always carry identical impact; prioritize by data sensitivity, environment, source access scope, and reachable paths. Treat `test` or `demo` labels merely as claims until verified against deployment wiring and call paths.

## 6. Sensitive Data in Controllers, DTOs, Loggers, and Traces

### 6.1. Where SAST Should Trace Leakage Flows

In Spring, sensitive data can originate from:

- `@RequestBody` containing passwords, OTPs, account credentials, or personal identifiers.
- `HttpServletRequest.getHeader("Authorization")`, cookies, and sessions.
- Tokens issued by auth components; private keys or access tokens read from a secret manager.
- Entities holding `passwordHash`, `apiKey`, `refreshToken`, or personal data.
- Environment variables and Spring configs such as `@ConfigurationProperties`.

Common **sinks**:

- `log.info/debug/error(...)`, `System.out.println(...)`, and implicit `toString()` calls.
- Exceptions carrying detailed messages/arguments; tracing or APM collectors.
- HTTP responses serializing whole entities containing sensitive fields.
- Temp exports, CI artifacts, queue messages, audit events, or debug endpoints.

SAST data-flow analysis connects sources to sinks, yet **does not automatically understand every custom logger, DTO mapper, Lombok-generated method, or framework interceptor**. Test patterns against your project's real stack.

### 6.2. Unsafe Token Logging Example

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
class UnsafeDiagnosticController {
    private static final Logger log =
            LoggerFactory.getLogger(UnsafeDiagnosticController.class);

    @GetMapping("/internal/diagnostic-example")
    String diagnostic(@RequestHeader("Authorization") String authorization) {
        log.info("Authorization header: {}", authorization); // Unsafe.
        return "ok";
    }
}
~~~

This is an **example to detect**, not an endpoint to deploy. Leaked bearer tokens can allow unauthorized access; logs typically have broader read access and longer retention than requests.

A safer approach is **not logging** tokens or sensitive request bodies. Instead, log essential operational attributes such as **request ID, action type, status code, and summarized authorization outcome**, omitting raw credentials:

~~~java
// Illustrates a log line without tokens or passwords.
log.info("Password reset requested: requestId={}, outcome={}",
        requestId, outcome);
~~~

Never confuse masking a few characters with absolute safety; for short tokens, partial values can remain sensitive. For security investigations, rely on approved telemetry with access controls and strict retention.

### 6.3. DTOs, Lombok, and Serialization

An entity holding `passwordHash` can leak via:

- Logging the raw entity: `log.debug("user={}", user)`.
- Lombok `@Data`/`@ToString` generating strings including sensitive fields depending on configuration.
- Controllers returning entities directly so Jackson serializes unintended fields.
- Unrestricted DTO mappers or exception bodies echoing input objects.

Common mitigations:

1. **Separate response DTOs** from persistence entities; include only required fields, omitting `passwordHash`, secrets, or internal tokens.
2. With Lombok, apply `@ToString.Exclude` or write custom `toString` excluding sensitive fields; remember this **does not protect every serialization path**.
3. With Jackson, `@JsonIgnore`/views can help, yet **do not replace** explicit DTO design and log controls.
4. Audit filters/interceptors logging request/response bodies, Spring Security debug modes, actuators/observability, and tracing.
5. Apply **minimization**: collect only what is needed for the stated purpose, limiting viewers and retention.

An alert noting "entity contains `passwordHash`" does not prove an endpoint leaks it; inspect mappers, DTOs, and actual response paths. Conversely, hiding a field from JSON does not keep it out of logs, metrics, or exceptions.

### 6.4. TLS and Configurations Disabling Certificate Verification

Beyond data-encryption algorithms, SAST must watch for custom TLS code disabling server identity verification:

~~~java
import javax.net.ssl.HostnameVerifier;

class UnsafeTlsExample {
    HostnameVerifier permissiveVerifier() {
        // Wrong for production connections: accepts every hostname.
        return (hostname, session) -> true;
    }
}
~~~

Other variants include `X509TrustManager` implementations whose `checkServerTrusted` skips certificate validation, or HTTP client configurations disabling hostname verification. Some appear in localhost/test fixtures; inspect real usage paths and active deployment state.

With Spring HTTP clients like `RestClient`, `WebClient`, or `RestTemplate`, the proper practice is **keeping default TLS verification enabled**, configuring approved truststores/CAs when needed, and never "fixing" certificate errors by accepting all certificates/hostnames. SAST catches bypass code; DAST checks TLS/connections **of live endpoints** within authorized scope.

## 7. Designing SAST Rules for Java/Spring

### 7.1. Start with High-Signal Syntax Checks

A simple **Semgrep** rule can catch literal AES/ECB transformations:

~~~yaml
# Illustrative rule for Java; test with your actual Semgrep version.
rules:
  - id: java-aes-ecb-transformation
    languages: [java]
    severity: ERROR
    message: "AES/ECB does not protect data structure or integrity; review required."
    pattern-either:
      - pattern: Cipher.getInstance("AES/ECB/PKCS5Padding")
      - pattern: Cipher.getInstance("AES/ECB/NoPadding")
~~~

The rule is clearly scoped yet **narrow**:

- Catches listed literals; misses `Cipher.getInstance(mode)` when `mode` comes from configuration or a variable.
- Does not cover every ECB alias, import style, or provider semantics completely.
- Does not evaluate whether code runs in production or handles sensitive data.
- Does not prove all `AES/GCM` usages are safe.

Matches may warrant **review** rather than automatic confirmation of exploitability. High-risk rulesets should align severity with policy and validate against real project data.

### 7.2. Positive/Negative Fixtures for the Rule

With Semgrep, create a test fixture annotated with `ruleid` and `ok` expectations for the rule above:

~~~java
import javax.crypto.Cipher;

class CipherFixtures {
    void vulnerable() throws Exception {
        // ruleid: java-aes-ecb-transformation
        Cipher.getInstance("AES/ECB/PKCS5Padding");
    }

    void alsoVulnerable() throws Exception {
        // ruleid: java-aes-ecb-transformation
        Cipher.getInstance("AES/ECB/NoPadding");
    }

    void notThisPattern() throws Exception {
        // ok: java-aes-ecb-transformation
        Cipher.getInstance("AES/GCM/NoPadding");
    }
}
~~~

`ok` here means **"should not be flagged by this AES/ECB rule"**, **not** that AES-GCM is completely safely configured. Separate rules must inspect nonces, tags, keys, and key lifecycles.

Additional edge case:

~~~java
class TransformationFromConfig {
    void check(String transformation) throws Exception {
        // Trace the origin of transformation before classifying.
        javax.crypto.Cipher.getInstance(transformation);
    }
}
~~~

When `transformation` comes from runtime config, the literal rule cannot know its value. That is a **rule coverage gap**, not proof of "verified safety."

### 7.3. Why Single-Pattern Rules Are Often Not Enough

| Desired Detection | Simple Pattern | What Else Is Needed to Trust Results? |
| --- | --- | --- |
| Literal AES/ECB | Matches directly | Verify transformation, provider, data, and environment |
| Fixed GCM nonce | Finds constant array or `GCMParameterSpec` | Track nonce variable, random filling, key lifecycle, and reuse potential |
| Token from `Random` | Matches `new Random()` | Distinguish security tokens from UI/test randomness via source–sink |
| Password hashed directly with SHA-256 | Matches `MessageDigest` with SHA-256 | Verify data is a password and how output is stored/verified |
| Hard-coded key | Matches `SecretKeySpec` with literal | Check real source, environment, secret manager, test false positives |
| Authorization header in logs | Matches `log.info(... getHeader(...))` | Trace across variables, SLF4J wrappers, interceptors, and sanitization |
| DTO exposing `passwordHash` | Finds sensitive field in responses | Understand mappers, Jackson, controllers, and actual serialization |
| Always-true TLS hostname verifier | Matches `(host, session) -> true` lambda | Verify whether attached to production HTTP clients |

Avoid cramming everything into one giant variable-name heuristic rule. Build focused rules with **clear purpose, scope, confidence, and test suites**, combining taint/data-flow analysis when the vulnerability depends on data paths.

## 8. CodeQL: Seeing Through Helpers and Frameworks

**CodeQL** builds a database representing the program and runs analytical queries. For Java/Spring crypto and sensitive data, evaluation often requires understanding:

- How `Cipher.getInstance` is invoked through **utility classes** or factories.
- How tokens/secrets traverse controllers, services, repositories, loggers, or HTTP clients.
- Untrusted sources and sensitive sinks, including custom wrappers.
- Modeling Spring annotations, framework libraries, Lombok/generated code, and build modules.

Recommended workflow:

1. Confirm **Java language**, CodeQL version, and compatible installed security query packs.
2. Create the database on the **exact commit and scope**, verifying autobuild/manual/no-build mode supported by your version.
3. Inspect build/extraction logs and processed modules; successful database creation never guarantees total coverage.
4. Run appropriate query suites and triage based on **location, data flow, APIs, sources/sinks, and models**.
5. Add custom queries/models if internal libraries or abstractions break data paths, backed by positive/negative fixtures and regression tests.

Illustrative CLI commands for a **Java repository using Maven Wrapper** and a CodeQL build supporting manual build mode:

~~~sh
# Run only on authorized code and environments; verify CLI syntax for your version.
codeql database create ./codeql-java-db \
  --language=java \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

# Replace <reviewed-query-suite> with a real suite path/identifier
# matching your CodeQL version and team workflow.
codeql database analyze ./codeql-java-db <reviewed-query-suite> \
  --format=sarif-latest --output=codeql-results.sarif
~~~

These commands illustrate analysis organization, not a copy-paste workflow for every project. CodeQL versions, build modes, CLI syntax, and query packs evolve; consult `codeql database create --help`/`codeql database analyze --help` and official docs. Gradle, Kotlin, multi-module projects, or generated Java code require tailored setups and verifying database coverage.

### 8.1. An API-Based Query Differs from a Data-Driven Query

Consider `random.nextBytes(buf)`:

- An **API-based query** flags `new Random()` everywhere without knowing whether the array feeds a UI animation or a reset token.
- A **data-flow query** treats `Random.nextInt(...)` as a suspect source and token storage/transmission APIs as sinks, reducing noise in certain cases.
- A **cryptographic misuse query** needs nonce and key models to separate fresh nonces from reused ones. General static analysis struggles to prove **uniqueness across all executions**, especially when keys/nonces cross storage or multiple instances.

Hence "zero source→sink paths" may reflect either **no real bug** or missing models/coverage. Never cite absence of alerts to prove production nonce uniqueness or key secrecy.

## 9. Reading and Verifying a Finding

~~~mermaid
flowchart TD
    A["Semgrep/CodeQL flags suspicious code"] --> B["Confirm commit, module, rule/query, and scan status"]
    B --> C["Identify security goal of the API/data"]
    C --> D["Trace data source, call flow, and usage site"]
    D --> E{"Are config, environment, and path in risk scope?"}
    E -->|Unclear| F["Needs investigation; add models or controlled tests"]
    E -->|Yes| G{"Verified violation of security condition?"}
    G -->|Yes| H["TP: prioritize, fix root cause, add regression test"]
    G -->|No| I["FP/out of scope: record evidence, narrow suppression if needed"]
    F --> J["Keep needs investigation/coverage gap status"]
    H --> K["Re-scan and verify remediation"]
    I --> K
~~~

### 9.1. Minimum Triage Record

| Field | What to Retain |
| --- | --- |
| Rule ID and engine | Semgrep/CodeQL, query/rule version, configuration |
| Commit/build | Exact code revision and corresponding runtime environment |
| Location | File, class, method, minimal snippet; never paste raw secrets |
| Category | Weak crypto, nonce reuse, predictable token, hard-coded secret, sensitive logging... |
| Security purpose | Which data/key/token/password is being protected? |
| Evidence | Call path, source/sink, configuration, API, reachability/runtime proof |
| Verdict | TP, FP, needs investigation, risk accepted, or coverage incomplete |
| Action | Remediation, owner, severity, regression tests, and due date |

### 9.2. Cases Easily Misclassified

| Finding | Likely TP When... | Exercise Caution When... |
| --- | --- | --- |
| `MessageDigest("MD5")` | Protects integrity against adversaries or hashes passwords | Used strictly as a non-security deduplication checksum; check rule contract |
| `new Random()` | Output acts as security token, OTP, nonce, or key | Used only for animations, simulations, or test fixtures |
| `SecureRandom.setSeed(1L)` | Poor seeding design weakens unpredictability | `setSeed` may mix into existing state; do not claim strict determinism automatically |
| `Cipher("AES/GCM/NoPadding")` | Fixed/reused nonce under same key; broken tag or key lifecycle | GCM mode itself is not an error |
| `AES/CBC` | Lacks authentication while attackers can alter ciphertext | Properly paired with encrypt-then-MAC verified before plaintext use |
| `log.info(user)` | `toString` contains sensitive fields | Slim DTO/`toString` omits protected fields |
| `@JsonIgnore passwordHash` | Other paths like logs/mappers still leak it | Annotation may guard one JSON path, not prove total safety |
| Always-true TLS hostname verifier | Wired into production outbound clients | Test-only fixture not deployed, though still worth scoping strictly |

**FP** means an alert fails the rule contract and verified context; **risk acceptance** is a governance decision for a real risk. Never suppress an entire rule to "cut noise": doing so hides real flaws elsewhere.

### 9.3. Write Remediation Plans from Root Causes, Not Signatures

Quality remediation goes beyond "switch to AES/GCM" or "swap Random for SecureRandom" and specifies concrete conditions:

- For crypto: mode/algorithm, **key management**, nonce/IV uniqueness, tag/AAD handling, ciphertext framing, decryption/tampering tests, and migration.
- For passwords: dedicated scheme, cost factor, migrating legacy hashes, raw-password handling, and log protection.
- For tokens: entropy, TTL, scope, single-use, brute-force controls, hashed storage, and revocation.
- For sensitive data: ingress/egress flows, DTOs, log redaction, telemetry, access control, and retention.
- For TLS: chain, hostname, and truststore validation per policy, with bypasses barred from production.

**Do not lose evidence:** retain redacted details sufficient for review and traceability, while keeping real tokens/keys out of CI artifacts and public tickets.

## 10. Rule Testing and Reproducing with Dummy Data

A rule test suite needs **positive (vulnerable)**, **negative (safe for that rule's goal)**, and **edge cases**:

| Group | Example | Expectation |
| --- | --- | --- |
| Positive | Literal AES/ECB in Java | AES/ECB rule alerts on transformation |
| Negative | AES/GCM with explicit API | **AES/ECB** rule stays silent; says nothing about nonce safety |
| Positive | AES/GCM with fixed IV reused under same key | Dedicated nonce-reuse rule alerts if modeled |
| Negative | GCM generating fresh nonces, framing nonce with ciphertext, managed keys | Nonce-reuse rule stays silent after verification |
| Positive | Using `Random.nextInt` for reset codes | Insecure-token rule alerts when traced to security purpose |
| Negative | `Random` in UI/simulation unrelated to security | Security source→sink rule stays silent |
| Positive | Hashing passwords directly with SHA-256 | Password-storage rule alerts when password flow recognized |
| Negative | `PasswordEncoder.encode` storing policy-compliant hashes | Raw-digest rule stays silent |
| Positive | Logging raw Authorization header | Sensitive-logging rule alerts |
| Negative | Logging requestId/status without tokens | Sensitive-logging rule stays silent |
| Edge | Cipher transformation via `@Value`/config | Document gap if literal rule cannot trace |
| Edge | Secret from KMS later written to debug log | Still requires leakage rule; never safe by default |

Note: failing to match a rule is negative **only for that specific rule**. AES/GCM with a fixed nonce is negative for an ECB rule yet positive for a nonce rule; state the exact rule and conditions in conclusions.

### 10.1. How to Test Semgrep

~~~text
security-rules/
  java-aes-ecb.yml
  java-aes-ecb.java    # fixture with ruleid/ok annotations
~~~

CLI examples in an authorized dev environment:

~~~sh
# Check test-mode syntax against your installed Semgrep version.
semgrep --test --config ./security-rules

# Normal scan to inspect findings and diagnostics.
semgrep scan --config ./security-rules/java-aes-ecb.yml ./src
~~~

In rule-test mode, compare expected vs. actual per fixture; in normal scan mode, inspect processed files/rules and parser errors. **Parser failures, skipped files, or unloaded rules** must be reported as test failures/coverage gaps, never counted as true negatives.

### 10.2. How to Test CodeQL

With CodeQL, write Java test programs covering positive and negative cases, expected golden outputs, and run `codeql test run` per your pack/CLI structure. When extending queries across helpers like `TokenService.createCode()` → `NotificationService.sendReset(...)`, add interprocedural fixtures and verify:

- Does the query extract the relevant Java/Spring code and generated classes?
- Are sources, sinks, wrappers, and sanitizers modeled accurately?
- Are diffs against golden outputs TP/FP/FN, or merely line shifts?
- Could build/extraction failures mask findings as "0 results"?

Never overwrite golden expected files with actual outputs without reviewing semantic diffs. Avoid silently losing recall while trimming false alerts.

## 11. Integrating Semgrep, CodeQL, and ZAP in CI/CD

A strong security workflow separates **rule testing**, **code scanning**, **finding verification**, and **dynamic testing**:

~~~mermaid
flowchart LR
    A["PR/Commit"] --> B["Test Semgrep/CodeQL rules with labeled fixtures"]
    B --> C["SAST Java/Spring code on exact commit"]
    C --> D{"Scan and coverage valid?"}
    D -->|No| E["SCAN_FAILED/COVERAGE_INCOMPLETE; fix pipeline"]
    D -->|Yes| F["Triage crypto/random/secrets/data leakage"]
    F --> G["Fix root cause, add unit/integration regressions"]
    G --> H["Staging: scoped ZAP and behavioral tests"]
    H --> I["Assess risk, store evidence, release decision"]
    E --> I
~~~

### 11.1. Two Scanning Tiers Aligned with Cost

**Pull request tier:** run high-signal rules and rule tests for fast feedback, especially when PRs introduce `Cipher`, `SecureRandom`, `PasswordEncoder`, `RestClient/WebClient`, or sensitive logging. Block merges per policy on high-confidence confirmed critical findings; route unverified alerts to assigned triage.

**Scheduled/pre-release tier:** run deeper query suites (data flow, custom library models), verify full module scope and legacy code, and check cross-module paths. Log parser/extraction errors, excluded paths, rule/query versions, scan duration, and unresolved findings.

Never treat PR delta scans as a full substitute for full scans: modifying a shared crypto helper or logger can impact unchanged callers.

### 11.2. Supplementary Role of DAST/ZAP

ZAP observes running apps and helps inspect TLS/HTTP behavior, cookie flags, headers, responses leaking sensitive data, or endpoint-visible defects. However, **ZAP cannot prove internal AES-GCM nonce uniqueness, password hashing algorithms, or SecureRandom usage** from an HTTP 200 response.

When verifying a SAST finding at runtime:

1. Test only **authorized** staging/targets matching the exact build/commit.
2. Use synthetic test data rather than real tokens/passwords; define methods and request caps.
3. Collect minimal sufficient evidence, controlling storage of requests/responses, proxy history, and logs.
4. If non-reproducible, inspect invocation conditions, feature flags, API mechanics, or DAST gaps; **never automatically mark SAST as FP**.
5. Afterward, clean up test data/accounts and restore approved state.

### 11.3. Distinguishing Report Statuses

| Status | Meaning |
| --- | --- |
| **SCAN_COMPLETED_NO_FINDINGS** | No findings across files/rules actually scanned |
| **FINDING_NEEDS_TRIAGE** | Indicators requiring crypto, randomness, or sensitive-data verification |
| **CONFIRMED_FINDING** | Sufficient evidence to address as a security issue |
| **FALSE_POSITIVE** | Evidenced mismatch with context and rule contract |
| **SCAN_FAILED** | Build/extraction/parser/query error; fix and rerun |
| **COVERAGE_INCOMPLETE** | Some code, frameworks, flows, or rules went unevaluated |
| **NOT_APPLICABLE / NOT_EXECUTED** | Check inapplicable or skipped; record rationale |

Pipelines must never swallow setup failures and report "0 vulnerabilities." Store **source commit, language/build mode, rule/query versions, analyzed file/module coverage, errors, reports, triage evidence, and owners of untested scope**.

### 11.4. Principles for Protecting CI and Reports

- Never print secrets in debug logs of builds, Gradle/Maven, scanners, or artifact upload steps.
- Restrict report read permissions: findings may expose internal paths, code snippets, or sensitive context.
- Never copy CI secrets into test fixtures or tickets to reproduce bugs.
- Pin tools/rules/query packs and validate updates before shifting quality gates.
- Separate **false positive suppressions** from **risk acceptances**; suppressions need rationale, owners, and review dates.
- For genuine leaked secrets, pursue **revocation/rotation** via authorized incident workflows; deleting a string from a new Git commit does not invalidate the exposed secret.

## 12. Practical Scenarios

### Scenario A — AES/GCM Still Triggers Alerts

A team migrates from ECB to GCM, yet still allocates a static `byte[12]` reused under the same key. A team member proposes closing the ticket because the ECB scanner reports zero findings.

**Task:** analyze the flaw and issue-closure criteria.

**Hint:** ECB rules do not cover nonce reuse. Enforce unique nonces per key, tag verification, key lifecycles, nonce framing in ciphertext, and decryption rejection on invalid tags. Add regression tests for fixed-nonce reuse after fixing.

### Scenario B — MD5 Used for File Deduplication

SAST flags `MessageDigest.getInstance("MD5")` in a job computing fingerprints to deduplicate files. The hash is not used for authentication, signatures, or adversarial tamper detection.

**Task:** can this be marked FP?

**Hint:** check the **rule contract**. If the rule targets "MD5 used for security," this may be out of scope once verified; if the rule checks "any MD5 usage," it is a true match whose actual risk requires separate analysis. Record rationale, collision risk if attackers supply files, and future requirements.

### Scenario C — `Random` Used in Two Places

The same `Random` class shuffles product recommendations and generates password-reset codes. A `new Random()` rule emits dozens of alerts in both spots.

**Task:** how to cut FPs without increasing FNs?

**Hint:** define security sources/sinks, write positive fixtures for reset codes and negative fixtures for non-security shuffling. Build data-flow or context-aware rules; never suppress all `Random` calls globally.

### Scenario D — `SecureRandom` Used, Yet OTP Remains Guessable

The app uses `SecureRandom.nextInt(1_000_000)` for a 6-digit OTP, yet the OTP lives for 24 hours, has unlimited guess attempts, and is reusable.

**Task:** does SAST noting "uses SecureRandom" prove safety?

**Hint:** no. You need TTL, account/action binding, attempt caps, single-use enforcement, secure storage, and auditing. API-level SAST cannot prove all business rules; add controlled integration/dynamic tests within authorized scope.

### Scenario E — Sensitive Data Logged Indirectly

A controller never logs `password` directly yet calls `log.info("request={}", requestDto)`. The DTO has Lombok `@Data` and a `password` field; centralized logs are readable by multiple teams.

**Task:** identify the leakage source and fix.

**Hint:** check generated `toString` and logger configuration; stop logging sensitive objects and log safe event metadata instead. Use safe response DTOs and audit all log/serialization paths; `@JsonIgnore` does not protect `toString`.

### Scenario F — Zero Findings on a Critical Module

The CodeQL job reports green, yet the Spring token-handling module failed Gradle extraction; Semgrep scanned only Java sources in a different folder.

**Task:** how should status be reported?

**Hint:** `COVERAGE_INCOMPLETE` or `SCAN_FAILED` per step and policy, listing the missing module, build error, owner, and remediation plan. Never write "no crypto/token issues"; rerun on the right commit and verify observed scope.

## 13. Java/Spring Review Checklist

### Cryptography and Key Management

- [ ] Identified purpose: encryption, password storage, checksum, signing, MAC, or token.
- [ ] Avoided weak or ambiguous default algorithms/modes in sensitive security contexts.
- [ ] For AES-GCM: verified unique nonces per key, tags/AAD, key versioning, and failure handling on decryption.
- [ ] No production keys/secrets embedded in source, images, configs, or logs.
- [ ] Established provisioning, rotation/revocation, and least-privilege key access lifecycles.
- [ ] Password hashing uses dedicated schemes, proper cost, and migration paths; never bare SHA-256.

### Randomness and Tokens

- [ ] Tokens/secrets/nonces come from properly configured CSPRNGs, never `Random`/`Math.random`.
- [ ] Never seeded with timestamps or constants when strong cryptographic entropy is required.
- [ ] Tokens have sufficient entropy, TTL, scope, single-use, brute-force controls, and revocation.
- [ ] Evaluated `UUID.randomUUID()` against actual JDK/runtime and purpose rather than weak-PRNG assumptions.

### Sensitive Data and Spring Applications

- [ ] Controllers/services/loggers never log passwords, hashes, bearer tokens, cookies, or keys.
- [ ] Audited `toString`, Lombok, Jackson mappers, DTOs, exceptions, and HTTP responses.
- [ ] Debug filters, actuators, traces/APM, and CI artifacts do not expose sensitive data unnecessarily.
- [ ] HTTP clients preserve TLS hostname/certificate verification; test bypasses stay out of production.
- [ ] Findings verified against source–sink paths, exact builds, and live conditions.

### SAST Quality and CI/CD

- [ ] Semgrep/CodeQL ran on exact commit with recorded rules/queries and versions.
- [ ] All target Java/Spring modules parsed/extracted cleanly; setup errors never counted as negatives.
- [ ] Maintained positive, negative, and edge fixtures for ECB, nonces, PRNGs, password hashes, log data, and TLS.
- [ ] Clearly separated TP/FP/needs investigation, suppressions, risk acceptances, and coverage gaps.
- [ ] Recorded owners, priorities, fix evidence, regression tests, and re-scan schedules.
- [ ] Used DAST/ZAP strictly for runtime verification within authorized scope, not as a substitute for SAST on internal crypto misuse.

## Key Takeaway

**Detecting cryptographic flaws in Java/Spring requires understanding the security goal, not merely grepping API names.** ECB mode, fixed GCM nonces, fast password hashes, insecure PRNG tokens, hardcoded keys, and sensitive logs are all signals worth inspecting, yet real severity hinges on data flow, configuration, and secret lifecycles. Use Semgrep for syntax patterns and CodeQL for program/data-flow analysis, pair with labeled tests and contextual reviews, and feed results alongside **coverage limits** into CI/CD. ZAP supplies behavioral evidence on running apps, yet a normal HTTP response never proves internal encryption, randomness, or secret handling is secure.

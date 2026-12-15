# PasswordEncoder Integration in Account Recovery Flows

## 1. Placing PasswordEncoder Correctly in Account Recovery

In the SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY module, a user may lose their password, MFA, passkey, or authentication device. Each scenario requires different proof and operation scope. PasswordEncoder participates only when the system actually needs to store or verify a password.

It does not verify account recovery eligibility, issue single-use tokens, decide who may remove MFA, or automatically revoke sessions. For example, a recovery grant that only permits re-registering an authentication device does not implicitly permit setting a new password.

This lesson focuses on connecting three components:

- The recovery service decides whether a subject is allowed to change the password of a specific account.
- PasswordEncoder produces a password representation suitable for storage and verification.
- The credential store and login mechanism both understand that representation, even while the system is migrating algorithms.

The examples use Java 17+ and Spring Security Servlet APIs from the 6.5 release line as a reference baseline. This choice clarifies API usage, not an assertion about dependency versions in an active deployment. Domain classes, repositories, and policies in the examples are contracts for the application to implement.

## 2. Distinguish Passwords, Hashes, and Recovery Proof

A recovery completion request may carry both a recovery token and a new password, but the two values play distinct roles:

| Value | Question to Resolve | Handling at the Application Boundary |
|---|---|---|
| Recovery token or grant | Which operation is the caller authorized to perform, and for which account? | Authoritative verifier, policy, and single-use state |
| User-supplied new password | Does this value satisfy the password-setting policy? | Validate input, then pass to PasswordEncoder |
| Encoded password | What password can be verified at login? | Store the representation intact; use only in authorized components |
| Password credential version | Did a newer change occur? | Concurrency check during update and hash upgrade |
| Authentication/session | What access privileges does the user currently hold? | Separate login mechanism and session controls |

Do not use PasswordEncoder in place of an entire recovery token store. A high-entropy random token, a short OTP code, and a human-chosen password have different threat models; verification cost and guessing protections must be designed per type. This lesson does not prescribe a token storage algorithm.

For passwords, storing a one-way representation limits the impact if credential data leaks. However, a database containing hashes remains sensitive data: anyone with a copy can attempt offline guessing. Therefore, never place hashes into public DTOs, business logs, or recovery notification emails.

## 3. Three Methods to Understand Precisely

According to the [PasswordEncoder](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/crypto/password/PasswordEncoder.html) contract, three operations merit attention:

~~~java
String encode(CharSequence rawPassword);

boolean matches(CharSequence rawPassword, String encodedPassword);

boolean upgradeEncoding(String encodedPassword);
~~~

encode takes an unencoded password. matches takes the user-supplied password as the first argument and the stored representation as the second argument. upgradeEncoding indicates whether the representation should be upgraded under the current encoder; this method does not write to the database itself.

### 3.1. Do Not Compare by Re-Encoding and Calling equals

Common mistake:

~~~java
// Wrong: do not verify passwords this way.
boolean accepted = encoder.encode(candidate).equals(storedPassword);
~~~

An encoder using random salts produces different representations for the same password. The proper integration is:

~~~java
boolean accepted = encoder.matches(candidate, storedPassword);
~~~

Salts and required parameters are normally embedded in the representation produced by the implementation. The application must not concatenate the username as a salt, truncate part of the hash, or attempt to decrypt passwords for comparison.

### 3.2. Do Not Encode an Already-Encoded Representation

If a repository receives an encoded string from the service and calls encode again, the data becomes another layer of hashing. Afterward, the original password will no longer match along the normal login path.

The contract should make clear what kind of data each boundary accepts:

~~~text
Controller → recovery service: user-supplied new password
Recovery service → PasswordEncoder: raw (unencoded) password
Recovery service → credential repository: encoded representation
UserDetailsService → authentication provider: stored representation
~~~

Variable names like rawPassword and encodedPassword help, but they are not an enforcement mechanism. Do not let mappers, entity listeners, or setters automatically encode a second time without the caller knowing.

### 3.3. Hashing Is Not Password Quality Validation

encode will happily produce a valid hash for an easily guessed password. Policies on length, common passwords, or breached passwords must be enforced before persisting the new credential. Running some checker during login later does not guarantee the recovery endpoint also ran that checker.

## 4. Use a Single Format Contract for Login and Recovery

According to [DelegatingPasswordEncoder](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/crypto/password/DelegatingPasswordEncoder.html), the default format takes the form:

~~~text
{id}encodedPassword
~~~

id selects the implementation used to verify stored representations. idForEncode selects the implementation for new encodings. These two decisions allow the application to write using the current profile while still reading explicitly supported legacy profiles.

An illustrative design:

~~~text
New writes after recovery:
    {argon2id-recovery-v1}<Argon2 representation produced by encoder>

Reads during login:
    argon2id-recovery-v1 → configured Argon2 encoder
    bcrypt             → BCrypt encoder for inventoried legacy data
~~~

The string inside braces is an application-chosen key. The name argon2id-recovery-v1 is not an ID Spring recognizes automatically without the corresponding mapping.

Never accept an encodedPassword from the client and write it directly to the password column. If the caller can choose the prefix or cost, they can influence the credential format the server processes. The password-setting endpoint accepts raw passwords, and the server selects the write profile.

### 4.1. An Illustrative Bean with an Explicit Write Profile

The [Argon2PasswordEncoder API](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/crypto/argon2/Argon2PasswordEncoder.html) provides a constructor taking salt length, hash length, parallelism, memory cost, and iterations. In the reference implementation, the corresponding Bouncy Castle dependency must be present. Do not assume having spring-security-crypto means every optional cryptographic provider is already available.

The example below illustrates Argon2id with 19 MiB memory, 2 iterations, and parallelism 1. This is a starting point cited in the [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#argon2id); deployment choices must be checked against current requirements and benchmarked on real infrastructure.

~~~java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.argon2.Argon2PasswordEncoder;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.DelegatingPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration(proxyBeanMethods = false)
public class PasswordEncodingConfiguration {

    @Bean
    PasswordEncoder accountPasswordEncoder() {
        String currentId = "argon2id-recovery-v1";

        PasswordEncoder current = new Argon2PasswordEncoder(
            16,       // saltLength: bytes
            32,       // hashLength: bytes
            1,        // parallelism
            19 * 1024, // memory: KiB
            2         // iterations
        );

        Map<String, PasswordEncoder> readers = Map.of(
            currentId, current,
            "bcrypt", new BCryptPasswordEncoder()
        );

        return new DelegatingPasswordEncoder(currentId, readers);
    }
}
~~~

The bcrypt mapping in the example is appropriate only if legacy data actually carries the bcrypt prefix and originates from a valid source. It does not migrate legacy data, does not automatically prepend prefixes, and does not require recovery to write bcrypt.

Algorithm choice also depends on operational capabilities and environmental requirements. If the system is required to use a validated cryptographic module, merely picking an algorithm name does not prove compliance. Implementation, provider, and configuration must all be evaluated.

### 4.2. Share Beans and Avoid Ad-Hoc Encoders

Both the recovery service and the authentication provider must be wired to the same read/write contract. In applications with multiple PasswordEncoders, use explicit qualifiers everywhere relevant. Never instantiate another encoder with new inside a controller because that example looked convenient.

A single instance used for new writes may contain multiple readers for legacy data. What must remain consistent is the approved write profile, the set of accepted formats, and how unrecognized data is handled; not every class in the application should have permission to call encode.

## 5. Wire into the Actual Login Mechanism

In username/password login architectures, [DaoAuthenticationProvider](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/passwords/dao-authentication-provider.html) retrieves UserDetails from UserDetailsService and uses PasswordEncoder to verify the password. Therefore, the recovery configuration file alone is not enough: the login path must be able to read the hashes recovery produces.

A provider bean for the reference API:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration(proxyBeanMethods = false)
public class PasswordAuthenticationConfiguration {

    @Bean
    DaoAuthenticationProvider passwordAuthenticationProvider(
            UserDetailsService userDetailsService,
            PasswordEncoder accountPasswordEncoder) {

        DaoAuthenticationProvider provider =
            new DaoAuthenticationProvider(userDetailsService);

        provider.setPasswordEncoder(accountPasswordEncoder);
        return provider;
    }
}
~~~

The constructor taking UserDetailsService and the encoder setter are present in the [DaoAuthenticationProvider 6.5 API](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/authentication/dao/DaoAuthenticationProvider.html). If the application constructs an AuthenticationManager manually or has multiple filter chains, register this provider into the exact manager/chain handling username/password authentication. Merely declaring a bean does not prove actual login requests pass through it.

UserDetailsService must return the stored representation intact from getPassword(). It must not decrypt, re-encode, or strip the prefix before returning the data. Tenant and account must be resolved per the application's identity model; duplicate usernames across two tenants must never cause reading the wrong credential.

If the application authenticates against an external identity provider, changing a hash in a local table does not necessarily change the login password. Recovery must invoke the system that actually holds authority over the credential, rather than creating a local password that the login path never uses.

## 6. Input Policy Must Be Consistent Across All Password-Setting Flows

Registration, password change, and recovery may differ in the proof that authorizes the operation, but they must agree on the rules for handling the new password. A value accepted by the recovery endpoint must be verifiable by the login path.

### 6.1. Do Not Silently Transform Passwords

Do not trim, lowercase, or strip characters in an isolated flow. If recovery encodes a trimmed value while login checks the exact value the user typed, the user may be locked out immediately after recovery.

Unicode makes the issue sharper: the number of UTF-16 code units from String.length(), the number of code points, and the number of UTF-8 bytes are not the same quantity. Limit policies must state explicitly what is being counted. If the product chooses Unicode normalization, define and apply it consistently across every password creation and verification path, along with a legacy compatibility plan.

Do not switch to a new normalization rule by editing only the frontend. Backends, other clients, and legacy credentials still exist.

### 6.2. Bound Input Before Expensive Operations

Limit HTTP body size and field length before invoking the encoder. Then apply new-password policy and breached-password checks according to the product's mechanism. If the checker relies on an external service, never transmit the full raw password through an ad-hoc API and never place raw passwords into retry queues.

If BCrypt is still supported, understand the implementation's input limit; the commonly cited limit is 72 bytes, not 72 characters. Do not silently truncate a long password to fit the limit, as two distinct strings could become the same input. [OWASP on BCrypt input limits](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#input-limits-of-bcrypt) is a reference point for policy design and compatibility testing.

### 6.3. Password Recovery Differs from Requiring Proof of the Old Password

A user who forgot their password cannot satisfy a requirement to enter the old password just to perform recovery. Authorization to change must come from policy-accepted recovery proof.

A product may forbid reusing the most recent N passwords. In that case, comparing against historical hashes is a separate, resource-intensive policy that must be bounded. It does not turn into requiring the user to prove knowledge of the old password. Never store plaintext to build password history and never compare new hashes using equals to detect reuse.

## 7. Recovery Completion Order: Authorize, Encode, Then Conditionally Commit

Password hashing is intentionally resource-intensive. Holding database locks across the duration of encode increases contention; conversely, encoding before checking any proof creates a resource-exhaustion vector.

A design can split the work into two phases:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as Recovery service
    participant E as PasswordEncoder
    participant D as Authoritative state store
    C->>R: Recovery token and new password
    R->>R: Input bounds and admission control
    R->>D: Preliminary verification of grant, subject, tenant, purpose
    D-->>R: Verified snapshot and credential version
    R->>R: Validate new password policy
    R->>E: encode(rawPassword)
    E-->>R: encodedPassword
    R->>D: Conditional commit inside transaction
    Note over D: Re-check grant, expiry, policy, and version<br/>Swap hash, consume grant, write event in same transaction
    D-->>R: Commit succeeded or rejected
    R-->>C: Public result per policy
~~~

The verified snapshot only prepares the work. It does not keep the grant valid while encoding runs. The grant may expire, be cancelled, or lose validity if another credential change succeeds in the meantime.

### 7.1. A Service Illustrating Responsibility Boundaries

The following Java snippet is an orchestration structure, not a complete verifier or transaction implementation. The types used are application contracts, not built-in Spring Security APIs.

~~~java
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

@Service
public class PasswordRecoveryCompletionService {

    private final RecoveryAdmission admission;
    private final RecoveryGrantVerifier grantVerifier;
    private final NewPasswordPolicy passwordPolicy;
    private final PasswordEncoder passwordEncoder;
    private final AtomicPasswordRecoveryWriter writer;

    public PasswordRecoveryCompletionService(
            RecoveryAdmission admission,
            RecoveryGrantVerifier grantVerifier,
            NewPasswordPolicy passwordPolicy,
            PasswordEncoder passwordEncoder,
            AtomicPasswordRecoveryWriter writer) {
        this.admission = admission;
        this.grantVerifier = grantVerifier;
        this.passwordPolicy = passwordPolicy;
        this.passwordEncoder = passwordEncoder;
        this.writer = writer;
    }

    public CompletionReceipt complete(PasswordRecoveryInput input) {
        admission.check(input.trustedRequestContext());
        passwordPolicy.validateInputBounds(input.newPassword());

        VerifiedPasswordGrant grant =
            grantVerifier.verifyForPasswordReplacement(
                input.trustedTenant(),
                input.recoveryToken()
            );

        passwordPolicy.validateNewPassword(
            grant.subject(),
            input.newPassword()
        );

        String encodedPassword =
            passwordEncoder.encode(input.newPassword());

        return writer.commitIfStillAuthorized(
            grant,
            encodedPassword
        );
    }
}
~~~

Key contracts in the example:

| Component | What the Implementation Must Guarantee |
|---|---|
| PasswordRecoveryInput | Never writes secrets via toString, logs, or response serialization |
| trustedTenant and trustedRequestContext | Resolved server-side from trusted sources, not merely renamed client-supplied fields |
| RecoveryAdmission | Controls request volume and concurrent hash computations accepted |
| RecoveryGrantVerifier | Verifies proof, tenant, subject, purpose, and state prior to encoding |
| NewPasswordPolicy | Validates the raw password without silently transforming it |
| AtomicPasswordRecoveryWriter | Re-reads authoritative state and writes changes that must be atomic |
| CompletionReceipt | Carries only an appropriate outcome; never raw password, hash, or token |

Records holding secrets must be reviewed carefully: the default toString can leak field values into logs. Overriding toString or using a dedicated wrapper type closes only one leak path; HTTP body logging and APM still need separate configuration.

### 7.2. Conditions to Re-Verify at Write Time

AtomicPasswordRecoveryWriter must not treat the grant snapshot as a permanently approved update command. At commit time, it should verify at minimum:

1. The grant still belongs to the right tenant and subject.
2. Purpose and scope still authorize password replacement.
3. The grant has not expired against authoritative time, has not been used, and has not been revoked.
4. Account state still permits recovery; no administrative action or new policy has invalidated the grant.
5. The credential version or security state bound to the grant has not been altered by another operation.
6. Additional risk-decision conditions remain satisfied per product policy.

If password rules or the encoder profile can change mid-request, the system must specify which policy version is acceptable at commit time. Never silently accept a stale snapshot after an emergency change that policy requires to take effect immediately.

### 7.3. The Transaction Must Encompass Exactly the Core Mutations

A transaction within the same state store can execute:

~~~text
BEGIN
    Lock/read grant and credential in consistent lock order.
    Re-read account state and authoritative time.
    Verify tenant, subject, purpose, expiry, state, version.

    Update encoded password conditioned on old credential version still matching.
    Increment credential version and required security state.
    Transition grant ACTIVE → CONSUMED via conditional update.
    Complete attempt and write outbox event without secrets.

    If any mandatory update did not affect exactly one row:
        ROLLBACK everything.
    Else:
        COMMIT.
END
~~~

Every conditional update must check the number of rows actually affected. Never update the password, discover the token-consumption update returned 0, and commit anyway.

When using Spring transactions, place the transaction boundary on a writer implementation invoked through an appropriate Spring proxy. Do not assume calling a `@Transactional` method on `this` always opens a transaction. Exception types and rollback configuration must also cause any failure in the mandatory update sequence to roll back as expected.

If the password authority and grant store live in two systems without a shared transaction, the diagram above is no longer an automatic atomic guarantee. You must design orchestration, pending states, idempotency, and reconciliation for that architecture. Adding `@Transactional` on a local service alone does not create a distributed transaction.

### 7.4. Two Requests Using the Same Grant Simultaneously

Two requests may both pass preliminary verification and both encode. That does not violate single-use semantics if only one transaction is allowed to commit the change.

~~~text
Request A: reads version 41 → encodes password A → commits version 42
Request B: reads version 41 → encodes password B → rejected at commit
~~~

Request B must fail because the grant was already consumed or the version no longer matches. It must never overwrite password A with password B and then report token-used. Nor must it automatically issue a new grant for retries.

If connection drops after commit but before the response reaches the client, the client might not know the outcome. Retry policy must rely on durable outcomes and designed caller-binding mechanisms, rather than simply allowing every consumed token to be reused. Never write raw passwords to an idempotency table or queue to solve this scenario.

## 8. Distinguish Password Replacement from Hash Upgrades

Two events are very easily conflated:

| Scenario | Secret Provided by the User | What Changes in the Store |
|---|---|---|
| Completing password recovery | A new password accepted by policy | The credential is replaced under recovery authorization |
| Rehash after successful login | Current password successfully verified | The stored representation is upgraded |

In recovery, call encode on the new password using the current write profile. Do not wait for upgradeEncoding on the old hash to return true; even if the old hash is strong, the authorized request is still to replace the password.

In rehashing, the application typically needs the just-verified raw password to produce the new representation. You cannot upgrade all hashes by taking the old hash as a raw password and encoding it again, and you cannot recover the raw password from a hash to run a batch migration.

### 8.1. UserDetailsPasswordService Receives an Already-Encoded Password

Spring provides the [UserDetailsPasswordService.updatePassword](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/core/userdetails/UserDetailsPasswordService.html) hook. By API contract, the newPassword parameter of this method is already encoded by the configured encoder.

~~~java
// Register additionally if the application implements login-time hash upgrades.
provider.setUserDetailsPasswordService(userDetailsPasswordService);
~~~

The implementation of userDetailsPasswordService persists the passed representation intact while handling identity and update concurrency per the application's data model. Never re-encode the argument merely because the method parameter name contains the word Password.

This hook does not grant recovery permission and is not a public API for a controller to change passwords by account ID. It serves a flow with specific invocation conditions and authentication context.

### 8.2. Race Between Login Rehash and Recovery

A dangerous bug can occur as follows:

~~~text
T1  Login reads hash H_old at credential version 41.
T2  Login verifies the old password and starts generating H_upgraded.
T3  Recovery sets the new password, writing H_new at version 42.
T4  Login writes H_upgraded without checking version.
~~~

At T4, the old password has returned if the update filters only by account ID. The prevention is binding the rehash to the verified snapshot and performing a conditional update, for example:

~~~sql
UPDATE password_credential
SET encoded_password = :upgraded_password,
    credential_version = credential_version + 1
WHERE tenant_id = :tenant_id
  AND account_id = :account_id
  AND credential_version = :version_observed_during_authentication;
~~~

The SQL illustrates an optimistic concurrency mechanism. Placeholders are bind parameters. Never log the bound value of upgraded_password. Every credential update path must follow the version rule for the condition to remain meaningful.

If the update returns 0 rows, do not read the new version and overwrite it with the hash generated from the old password. Handle the conflict per policy. UserDetailsPasswordService does not require carrying a version in its interface, so the application may need a custom UserDetails or suitable internal context to carry the snapshot; never infer from the username alone that the record has not changed.

Preventing a hash overwrite also does not stop an in-flight login request from creating a session from the stale snapshot. If policy requires recovery to invalidate competing logins as well, session/token issuance must be bound to current security state, and session-bearing requests must undergo the designed revocation checks.

### 8.3. Separate Version Semantics to Avoid Side Effects

You can use credential_version for storage-representation consistency and a separate auth_epoch/security_version for access invalidation.

Rehashing the same password does not necessarily have to sign out all users. Replacing a password through recovery may require revoking sessions per policy. If a single counter is used for every purpose, the implementation team must understand precisely how each increment affects logins, tokens, caches, and grants.

## 9. Legacy Data and Format Migration

### 9.1. Missing Prefix Is Not a Signal to Fall Back

DelegatingPasswordEncoder by default can throw IllegalArgumentException when an ID has no mapping, including when no ID is found. Do not fix this error by defaulting unrecognized data to plaintext or trying every encoder sequentially until one returns true.

If historical data is unprefixed BCrypt, an inventoried migration can add the exact prefix without altering the inner hash. That is valid only after verifying the data's exact origin and format. Do not prepend bcrypt to arbitrary strings simply because they appear to be a similar length.

Prefix migration is a separately controlled data operation. The recovery endpoint still accepts raw passwords and writes the current format; it does not attempt to repair the entire credential table on every request.

### 9.2. Do Not Open a Plaintext Reader for Testing Convenience

Include only necessary legacy formats in the mapping. Supporting reads for an old profile widens the set of representations the application accepts; it must have a rationale, track remaining record counts, and have a retirement plan.

Never add NoOpPasswordEncoder in production just to pass test-data failures. For data of unknown origin or showing corruption, reject authentication and raise appropriate operational alerts; never treat an encoder exception as a successful login.

### 9.3. Deploy Readers Before Writers

During a rolling deployment, a new node may write a prefix an old node does not recognize yet. After recovery, login success or failure will depend on which node handles the request.

A controlled rollout sequence:

1. Add the reader for the new profile across all nodes and relevant login paths.
2. Verify they read matching test vectors, including cryptographic dependencies.
3. Switch the write profile for registration, password change, recovery, and rehash.
4. Monitor profile distribution and handle legacy credentials according to plan.
5. Remove the old reader only after migration and rollback conditions are met.

Do not change an existing ID's mapping to an incompatible format. When changing algorithms, pepper schemes, or representation structure, a new ID usually makes policy identification clearer. With parameters already embedded in the representation, ID naming must also fit the implementation and product upgrade plan.

## 10. Storage and Secrets: Preserve the Entire Representation

### 10.1. Credential Columns Must Accommodate Current and Next Formats

A schema sized strictly for raw BCrypt strings may not fit the prefix and representation of another algorithm. If the column or mapper truncates data, recovery may report success while the new password cannot log in.

Choose column types and sizes for the actual profile set, then test round-trips through the repository. Do not treat a hardcoded length in a lesson as sufficient for every future encoder. Truncation must be a detected failure, not silent acceptance.

Do not rely on case-insensitive collations to match representations or execute optimistic updates. With numeric versions, race conditions are clearer than string comparisons under default collations; password verification remains the encoder's job.

### 10.2. Salt Differs from Pepper

A salt is per-hash data, typically stored alongside the representation. A pepper is an additional secret, if chosen by the design, managed outside the credential store under a separate plan.

A standard encoder bean does not prove the application has a pepper. Never concatenate a secret onto the password in recovery alone while leaving login unchanged. If adding a pepper, standardize the transformation, version/key identifier, secret access permissions, and response plan if the secret leaks or is lost.

Do not assume changing a pepper is just editing an environment variable and all old hashes remain verifiable. In many designs, regenerating hashes with a new pepper requires the original password to be provided again or a suitable recovery flow.

### 10.3. Minimize the Lifetime of Raw Passwords

The raw password should pass only through components that need it during the active request. Never place it in domain events, outbox records, tracing spans, analytics, or exception messages.

Java Strings do not let the application reliably zero memory in place. Using char[] at one layer does not guarantee JSON layers, frameworks, and encoders avoid creating copies. The practical goal is reducing the number of copies and reference retention duration while controlling heap dumps, crash reports, and debuggers in sensitive environments.

## 11. Hash Cost Is Part of Recovery Abuse Prevention

[Spring Security Password Storage](https://docs.spring.io/spring-security/reference/6.5/features/authentication/password-storage.html) emphasizes the intentionally resource-intensive nature of adaptive password hashing functions. For recovery, this is both credential protection and a cost attackers may try to amplify.

### 11.1. Benchmark Under Real Deployment Conditions

Do not pick a cost solely by encode timing on a developer laptop. Measure both encode and matches on the target instance type, CPU quota, memory limit, and runtime. Examine latency under concurrent load, not just single-request averages.

For example, suppose each computation uses roughly 19 MiB of working memory for the algorithm and the application permits 50 concurrent runs. That multiplication alone corresponds to roughly 950 MiB, excluding other heap usage, auxiliary structures, thread stacks, and runtime memory overhead. This is an estimation to see load relationships, not an exact RSS prediction for an implementation.

Changing cost also impacts login, password change, recovery, and hash upgrade tasks. Do not optimize one endpoint in isolation while accidentally leaving other endpoints on a weaker profile.

### 11.2. Limit Work Before Encoding

Combine controls such as:

- Edge request limits, body size limits, and field length limits.
- Rate limits along appropriate dimensions such as tenant, attempt, resolved account, and request source.
- Bounded concurrent encode/matches executions per instance and system-wide.
- Bounded queues if internal queuing is used; never store raw passwords in durable queues.
- Controlled rejection or retry guidance when capacity is exhausted.

Limiting by IP alone can hurt users behind shared NAT and still be bypassed from multiple sources. Limiting by account alone can be abused to cause denial of service against victims. Rules must align with the product's risk model and apply before expensive work whenever possible.

Do not return distinguishable account-existence responses simply because one branch runs encode while the other returns immediately. However, forcing expensive hashes on every invalid request can increase DoS exposure. Design responses and work limits together; do not treat a single dummy hash as a complete solution to enumeration.

### 11.3. Resource Errors Are Never a Reason to Store Plaintext

If the encoder lacks a dependency, cannot initialize a cryptographic provider, or lacks resources, the endpoint must take an appropriate failure path. Never fall back to plaintext, raw SHA-256, or a weaker encoder simply to let the user finish the form.

When encoding has not succeeded, do not consume the grant and do not modify the credential. When an error occurs inside the write transaction, roll back the mandatory update sequence. Retry handling must never treat an expired token as freshly issued.

## 12. After Saving the Hash: Sessions, MFA, Passkeys, and Notifications

### 12.1. A New Hash Does Not Automatically Invalidate Old Sessions

A session may be validated by session ID, and an access token may be accepted without re-reading the password hash. Changing encoded_password therefore does not prove holders of old sessions have been evicted from the account.

Recovery must invoke or trigger the designed revocation mechanism: session store, refresh-token family, auth epoch, denylist, or equivalent state check. Calling SecurityContextHolder.clearContext() on the current request alone does not revoke sessions across all devices and nodes.

If revocation relies on asynchronous events, understand the window before consumers process the event. If policy requires effect immediately at commit time, access-acceptance points must inspect state updated early enough; an outbox alone does not guarantee every session is invalidated instantaneously.

### 12.2. Enforce Recovery Scope Across Every Service Call

A password reset grant does not implicitly authorize:

- Deleting all MFA factors.
- Enrolling a new passkey.
- Changing notification email or phone number.
- Unlocking an account locked by a separate administrative decision.
- Bypassing MFA steps still required by policy upon re-login.

Those changes require appropriate scope and proof. A strong hash cannot compensate for a scoped grant being interpreted as administrative power over every authenticator.

For accounts using only passkeys or federated login, having a nullable password column does not mean recovery may fabricate a password login method. That is an authentication-method change and must be explicitly authorized by policy.

### 12.3. Emit Notifications Based on Committed Outcomes

An outbox event after a successful transaction may carry tenant ID, internal subject ID, change type, event ID, timestamp, and minimal processing metadata. Never put passwords, hashes, or recovery tokens into events.

Notification consumers must be idempotent so retries do not spam notifications. Notifications must never claim the password changed while the transaction can still roll back. Conversely, an email delivery failure after commit does not mean the password did not change and is no reason to restore the old credential.

Depending on product policy, the user may be required to sign in again through the standard mechanism. If a post-recovery continuation experience exists, granted permissions must be designed specifically; never fabricate a full Authentication merely because encode and update returned successfully.

## 13. Meaningful Integration Test Scenarios

The snippets and table below are test-authoring guidance for applications implementing this lesson. They are not claims that tests have been run on a specific project.

### 13.1. Encoder Contract

A JUnit 5 example using the configuration from section 4, placed in a package with access to the example's bean method and ensuring the Argon2 dependency is available:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.password.PasswordEncoder;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PasswordEncodingContractTest {

    private final PasswordEncoder encoder =
        new PasswordEncodingConfiguration().accountPasswordEncoder();

    @Test
    void aNewEncodingCanBeVerifiedByTheConfiguredReader() {
        String raw = "Vi-du-kiem-thu-rieng-cho-bai-hoc-2026!";

        String encoded = encoder.encode(raw);

        assertTrue(encoded.startsWith("{argon2id-recovery-v1}"));
        assertTrue(encoder.matches(raw, encoded));
        assertFalse(encoder.matches("Mot-gia-tri-khac!", encoded));
    }
}
~~~

The raw value in the test is dummy data, not a sample password to issue to users. Do not assert that the hash equals a fixed snapshot string when salts are generated randomly. The test above verifies the encode/matches contract and new write prefix; it does not test the database, Spring wiring, or recovery authorization.

### 13.2. Round Trip Through the Real Credential Path

An integration test should traverse the credential write path and the application's real UserDetails read path:

~~~text
Create test account and recovery grant for right tenant and scope.
Call recovery completion service with new password.
Read the saved credential using the real repository in the test environment.
Read UserDetails via the path login actually uses.
Verify the authentication provider's encoder matches the new password.
Verify the old password is no longer accepted per policy.
Verify no secret appears in responses or emitted events.
~~~

This check can catch missing prefixes, column truncation, double encoding, and UserDetailsService reading the wrong credential source. A test that mocks the repository and merely asserts save was called cannot detect those bugs.

### 13.3. Authorization Boundaries and Update Concurrency

| Scenario | Outcome to Observe |
|---|---|
| Valid grant with MFA-reset scope only | Password credential is not changed |
| Token belonging to another tenant | Does not read/write wrong account; leaks no cross-tenant data |
| Grant expires during encoding | Commit is rejected; credential and grant state are not partially updated |
| Two requests use the same grant | Only one change commits; the other does not overwrite |
| Account locked by admin prior to commit | New policy applies from authoritative state |
| Recovery concurrent with login rehash | Rehash from stale snapshot does not restore old password |
| Encoder throws before commit | Does not consume grant or persist raw password |
| Transaction fails after hash update step | Rolls back both hash change and grant consumption |
| Response lost after commit | Retry does not perform another unauthorized credential change |
| Old node reads new profile | Compatibility verified before enabling new writer |

Concurrency tests must actively coordinate pauses between steps using barriers or equivalent mechanisms in the test environment. Simply firing many random requests and seeing no failure does not prove races are handled.

### 13.4. Sessions and Multilingual Input

Verify sessions existing before recovery across at least the access paths policy requires revoking; do not test only the browser session running the recovery form.

For passwords, include Vietnamese characters, characters outside the BMP, leading/trailing spaces, and byte limits if the encoder has such limits in the test suite. Expectations must follow published policy; never alter expectations by trimming test inputs just to make tests pass.

## 14. Failure Symptoms and Investigation Directions

| Symptom | Possibilities to Check |
|---|---|
| Recovery succeeds but new password always fails | Double encoding, mapper mutating data, column truncation, login reading wrong store |
| Login reports no encoder for ID | Missing/wrong prefix, reader not deployed, mismatched mappings across nodes |
| Login succeeds intermittently after deploy | Incompatible rolling deployment, stale credential cache or replica |
| Old password works again after recovery | Rehash overwrite, cache not invalidated, in-flight login using stale snapshot |
| New password works but old sessions stay active | Session revocation not invoked or not yet effective |
| Recovery spikes CPU/RAM sharply | Unbounded hash concurrency, unmeasured cost, encoding before admission control |
| MFA lost after password recovery | Scope/policy bug in authenticator replacement service, not an encoder bug |
| Accented or emoji passwords inconsistent | Mismatched normalization, confused character/byte limits, frontend truncating input |

To investigate, use correlation IDs, event IDs, and bounded error codes. Measure encode latency, version conflict counts, format errors, and session revocation lag. Never use passwords, hashes, or tokens as metric labels, log fields, or search keys.

Observed examples are only investigation starting points. Root-cause conclusions must rest on actual wiring, data, and event ordering; never drop prefixes or lower cost merely to suppress symptoms quickly.

## 15. An End-to-End Scenario

Suppose an account in tenant T has password credential version 41, one old session, and one active MFA factor. The user is issued a grant authorizing only PASSWORD_REPLACE after completing the recovery workflow.

The service verifies the grant and checks the new password. The shared encoder creates a representation carrying the current profile. During encoding, another login request might be checking the old password; no component may yet assume the account has completed recovery.

The recovery completion transaction re-reads the grant, account, and version. If still valid, it writes the new hash, increments the version, consumes the grant, and updates state supporting policy-defined revocation. An event containing no secrets is committed alongside the data.

If the old login request tries to write an upgraded hash based on version 41, the conditional update must fail. If that login tries to create a session, access issuance and enforcement must handle the new security state per the designed policy.

The next sign-in uses the new password verified by the provider with a compatible encoder. The active MFA factor continues to be required if policy says so. A password-change notification is sent from the committed event; it contains no password and grants no permission to reset MFA.

This scenario shows that successful PasswordEncoder integration is more than calling encode before save. The required result is a credential representation readable by the login path, written by a valid recovery operation, guarded by concurrency control, and properly coordinated with the account's access-control state.

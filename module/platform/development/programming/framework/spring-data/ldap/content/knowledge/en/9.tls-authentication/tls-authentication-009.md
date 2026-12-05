# Changing Passwords and Server-Specific Requirements

An HR application uses Spring Data LDAP to store employee information. Users want to change their passwords from a web interface. The development team tries calling `ldapTemplate.modifyAttributes(...)` to update `userPassword`, but Active Directory rejects it because the server uses the `unicodePwd` attribute with a specialized format. When switching the test environment to OpenLDAP, the same attribute-writing approach fails to enforce password hashing and password history policies as the team expected.

LDAP defines multiple mechanisms for changing passwords, yet **not every directory server stores or updates passwords in the same way**. RFC 3062 standardizes the Password Modify Extended Operation; Active Directory uses special rules for `unicodePwd`; OpenLDAP can use Password Modify together with the Password Policy overlay. Requirements for TLS, permissions, old passwords, length, history, and account lockout also depend on the server.

In the **TLS and Authentication** chapter of the **SPRING_DATA_LDAP** module, this lesson covers distinguishing password change from password reset, choosing mechanisms per directory server, integrating with Spring LDAP/JNDI, handling password policies, and testing safely. The goal is to build controlled password-change operations that protect secrets in transit and respect server-enforced policies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **user password change** from **administrator password reset**.
2. Explain the RFC 3062 Password Modify Extended Operation and its OID.
3. Check whether a server advertises the Password Modify extension in its Root DSE.
4. Understand how Active Directory handles `unicodePwd`, `User-Change-Password`, and `User-Force-Change-Password` rights.
5. Encode `unicodePwd` properly as quoted UTF-16LE and send it via LDAP Modify.
6. Understand the OpenLDAP Password Policy overlay (`ppolicy`) and common policy attributes.
7. Choose the right Spring LDAP APIs and avoid updating passwords through normal entity saves.
8. Classify password policy, permission, TLS, and connection-state errors.
9. Design server-specific tests and protect passwords from logs, traces, dumps, and unsafe retries.

## 2. Password Change and Password Reset Are Two Different Operations

These two operations have different purposes and permissions:

| Operation | Who Performs It? | Required Inputs | Directory-Side Permissions |
| --- | --- | --- | --- |
| **Change own password** | Authenticated user. | Current password and new password, per server policy. | User is authorized to change their own password. |
| **Reset password** | Helpdesk/admin or authorized provisioning workflow. | Target account DN and new password; usually no old password needed. | Bind identity needs reset/force-change password rights on the target object. |

Do not expose a single endpoint and infer permissions merely from whether the client sent an old password. The service layer must cleanly separate:

- `changeOwnPassword`: caller recently re-authenticated, supplies current password, changes only the caller's own account.
- `adminResetPassword`: caller holds explicit administrative privileges, provides a reason/audit trail, and resets only accounts within authorized scope.

An LDAP service account with directory read rights does not automatically have password-change rights. Granting reset rights to a service account must be treated as a sensitive privilege and scoped to specific OUs/groups.

### 2.1. Why Shouldn't You Update Passwords Like Ordinary Attributes?

Passwords may be stored:

- In an attribute such as `userPassword`.
- In a specialized attribute such as `unicodePwd`.
- Externally from the directory or via an authentication provider.
- As hashes managed and mutated by the server per policy.

If the application hashes a password itself and writes `userPassword`, the server might hash it a second time or fail to recognize the algorithm. If the application tries reading the password attribute to compare it, directories usually forbid reading it or return encrypted/hashed values. Dedicated password operations let the server apply its own storage algorithm, history, and policies.

Therefore, **never place passwords on an ODM entity and call `repository.save(entity)` as if updating a normal profile**. Invoke the server's dedicated password operation through a service with explicit permissions and policies.

## 3. Standard Mechanism: RFC 3062 Password Modify Extended Operation

RFC 3062 defines an LDAPv3 Extended Operation with OID:

~~~text
1.3.6.1.4.1.4203.1.11.1
~~~

The request value has the structure:

~~~text
PasswdModifyRequestValue ::= SEQUENCE {
  userIdentity    [0] OCTET STRING OPTIONAL,
  oldPasswd       [1] OCTET STRING OPTIONAL,
  newPasswd       [2] OCTET STRING OPTIONAL
}
~~~

Meaning:

- `userIdentity`: the user whose password is to be changed; may be a DN or server-understood identity. If omitted, the operation applies to the user currently bound to the LDAP session.
- `oldPasswd`: current password; if sent and incorrect, the server must not change the password.
- `newPasswd`: new password. If omitted, the server may generate a password and return it in the response.

The response may contain `genPasswd` if the server generates a new password. The client must check the result code and treat the operation as successful only when the server returns `success`.

### 3.1. Checking Whether the Server Supports the Extension

RFC 3062 recommends that servers publish the OID in the Root DSE's `supportedExtension` attribute. Clients should check before sending the operation.

Example using `ldapsearch`:

~~~bash
ldapsearch \
  -H ldaps://ldap01.corp.example:636 \
  -x \
  -D "cn=app-reader,ou=services,dc=corp,dc=example" \
  -W \
  -b "" \
  -s base \
  supportedExtension
~~~

If the output contains:

~~~text
supportedExtension: 1.3.6.1.4.1.4203.1.11.1
~~~

then the server advertises the Password Modify Extended Operation. A server may advertise the extension only after the caller is authenticated or has established required channel protection. If the OID is absent, the client should not assume the operation is supported.

### 3.2. Security Requirements of RFC 3062

RFC 3062 explicitly states that the operation does not provide confidentiality or integrity for passwords on its own. Therefore:

- Never invoke this operation over a plaintext LDAP connection.
- Use TLS (LDAPS or successfully established StartTLS) or a sufficiently strong SASL security layer per policy.
- Never invoke the operation anonymously.
- Verify the server's certificate chain and hostname.
- Never put passwords in URLs, filters, DNs, logs, or query strings.

RFC 3062 permits servers to reject the operation when protection is insufficient. That is correct security behavior, not a bug to work around by disabling TLS.

### 3.3. When to Use RFC 3062?

RFC 3062 fits when the directory server supports the extension and you want the server to manage password storage directly. It does not assume the password lives in a specific attribute like `userPassword`.

Before using it:

1. Read the Root DSE and verify OID `1.3.6.1.4.1.4203.1.11.1`.
2. Establish TLS/SASL confidentiality.
3. Bind with the identity suited to the use case.
4. Send `userIdentity`, `oldPasswd`, and `newPasswd` matching the server's change/reset policy.
5. Inspect the result code and response.
6. If the server generates a password, transmit it only over a secure channel to the authorized recipient; never log it.

## 4. Active Directory: `unicodePwd` Has Special Rules

Active Directory Domain Services (AD DS) and Active Directory Lightweight Directory Services (AD LDS) use the `unicodePwd` attribute for passwords on `user` or `inetOrgPerson` objects. This is a special attribute:

- Cannot be read via LDAP search.
- Can only be modified under restricted conditions.
- Requires a connection protected by TLS/SSL or SASL encryption per server requirements.
- Does not use standard UTF-8 encoding directly.

### 4.1. Encrypted Connection Requirement

Microsoft requires modifying `unicodePwd` over a cryptographically protected connection. Active Directory documentation specifies 128-bit or stronger TLS/SSL; Windows Server 2003 and later also allow connections protected by sufficiently strong SASL-layer encryption.

In a Spring Boot application:

- Prefer `ldaps://dc01.corp.example:636` with a valid certificate.
- StartTLS may be used if supported by the domain controller and deployment setup, provided StartTLS is verified complete before binding/sending passwords.
- Never disable hostname verification or accept all certificates.
- Never automatically fall back to plaintext LDAP when TLS fails.

Example endpoint configuration:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://dc01.corp.example:636
    base: dc=corp,dc=example
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

The domain controller's certificate must contain a SAN matching the URL hostname, and its CA must be trusted by the JVM truststore. Test from the actual container/JVM running the application, not just a developer laptop.

### 4.2. Encoding the `unicodePwd` Value

The value sent to `unicodePwd` must be:

1. The password surrounded by double quotes `"` (the quotes are not part of the actual password).
2. The resulting Unicode string encoded as UTF-16LE.
3. Transmitted as an LDAP octet string; the LDAP provider BER-encodes the attribute value on the wire.

Example for a new password `new`:

~~~text
Quoted string: "new"
UTF-16LE bytes:
22 00 6E 00 65 00 77 00 22 00
~~~

Do not manually wrap `byte[]` in an extra BER OCTET STRING layer when using JNDI. The JNDI LDAP provider already encodes attribute values as BER OCTET STRINGs per the LDAP protocol. The application supplies the properly formatted quoted UTF-16LE bytes.

### 4.3. Changing One's Own Password in Active Directory

To change a password, the LDAP Modify request must contain **two modifications in exact order**:

1. `DELETE unicodePwd` with the current password.
2. `ADD unicodePwd` with the new password.

Both modifications are sent in the same LDAP Modify operation:

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public final class ActiveDirectoryPasswordService {

    private final LdapTemplate ldapTemplate;

    public ActiveDirectoryPasswordService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changeOwnPassword(
            String userDnRelativeToBase,
            char[] currentPassword,
            char[] newPassword) {

        byte[] oldValue = null;
        byte[] newValue = null;
        try {
            oldValue = encodeUnicodePwd(currentPassword);
            newValue = encodeUnicodePwd(newPassword);
            ModificationItem[] changes = {
                    new ModificationItem(
                            DirContext.REMOVE_ATTRIBUTE,
                            new BasicAttribute("unicodePwd", oldValue)),
                    new ModificationItem(
                            DirContext.ADD_ATTRIBUTE,
                            new BasicAttribute("unicodePwd", newValue))
            };

            // One LDAP Modify request with DELETE first, then ADD.
            ldapTemplate.modifyAttributes(userDnRelativeToBase, changes);
        } finally {
            if (oldValue != null) Arrays.fill(oldValue, (byte) 0);
            if (newValue != null) Arrays.fill(newValue, (byte) 0);
            Arrays.fill(currentPassword, '\0');
            Arrays.fill(newPassword, '\0');
        }
    }

    private static byte[] encodeUnicodePwd(char[] password) {
        CharBuffer quoted = CharBuffer.allocate(password.length + 2);
        quoted.put('"');
        quoted.put(password);
        quoted.put('"');
        quoted.flip();

        ByteBuffer encoded = StandardCharsets.UTF_16LE.encode(quoted);
        byte[] value = new byte[encoded.remaining()];
        encoded.get(value);

        // Clear accessible temporary buffers after copying.
        Arrays.fill(quoted.array(), '\0');
        if (encoded.hasArray()) {
            Arrays.fill(encoded.array(), (byte) 0);
        }
        return value;
    }
}
~~~

This example assumes `userDnRelativeToBase` has already been resolved from the authenticated identity, never accepted arbitrarily from a request body. `LdapTemplate.modifyAttributes(...)` acquires a read-write context and sends the modifications in order within one request.

With a Spring LDAP `ContextSource` configured with a base DN, the name passed to `modifyAttributes` must be relative to that base. If the application holds a full DN, convert it to a relative DN using `LdapName` structure rather than string concatenation or passing a full DN assuming the context source recognizes it. Additionally, `LdapTemplate` uses the `ContextSource`'s bind identity: a self-service flow must use a context authenticated as the user (or a verified server-specific mechanism), not default to a shared admin service account. `currentPassword` and `newPassword` are wiped inside the method; callers must not reuse those arrays.

`char[]` and `byte[]` let the application actively zero out buffers it allocates once the operation completes. The JVM/provider may keep internal copies, so complete heap erasure cannot be guaranteed. Never log values, enable wire traces containing payloads, or dump request objects to debug logs.

### 4.4. Administrator Password Reset in Active Directory

A password reset does not require sending the old password. The LDAP Modify request must contain **a single `REPLACE unicodePwd` modification** with the new password:

~~~java
public void resetPassword(
        String targetUserDnRelativeToBase,
        char[] newPassword) {

    // Place this method in the same ActiveDirectoryPasswordService
    // to reuse the encodeUnicodePwd helper from Section 4.3.
    byte[] newValue = null;
    try {
        newValue = encodeUnicodePwd(newPassword);
        ModificationItem[] reset = {
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("unicodePwd", newValue))
        };

        // Context must bind with an admin/service identity granted reset rights.
        ldapTemplate.modifyAttributes(targetUserDnRelativeToBase, reset);
    } finally {
        if (newValue != null) Arrays.fill(newValue, (byte) 0);
        Arrays.fill(newPassword, '\0');
    }
}
~~~

This snippet reuses the `encodeUnicodePwd` helper from the previous section. Never expose this reset method from a self-service change endpoint.

### 4.5. Required Active Directory Permissions

Active Directory distinguishes permissions:

| Action | Permission Requirement |
| --- | --- |
| User changes own password | The object must hold the `User-Change-Password` control access right on itself, and the deleted value must match the current password. |
| Administrator resets password | The bind identity must hold the `User-Force-Change-Password` control access right on the target `user`/`inetOrgPerson`. |

If ACLs deny the user self-change rights, the operation can fail even when the old password is accurate. If an admin reset fails, verify permissions on the exact target object and OU; never promote a service account to Domain Admin just to bypass errors.

### 4.6. Common `unicodePwd` Errors

| Symptom / Error Code | Possible Cause | How to Check |
| --- | --- | --- |
| `protocolError` / decoding error | Value not formatted as octet string or payload encoding is wrong. | Verify UTF-16LE bytes and passing `byte[]` to JNDI. |
| `constraintViolation` / password not in quotes | Missing double quotes around the password before encoding. | Wrap the password with U+0022 quotes before UTF-16LE encoding. |
| `unwillingToPerform` | Connection lacks sufficient protection, server policy refuses, or operation shape is wrong. | Check TLS/SASL encryption, policies, and permissions. |
| `insufficientAccessRights` | Missing `User-Change-Password` or `User-Force-Change-Password`. | Check ACLs/control access rights on the user object. |
| `invalidCredentials` | Wrong old password or wrong bind credentials. | Verify the bound identity and old password through a secure flow. |
| Other `constraintViolation` | Password fails length/history/complexity/filter rules. | Check the password policy applied to the domain/user. |

LDAP codes may include diagnostic messages or Windows extended errors. Exact wording depends on server/version; classify via result codes and protected diagnostics rather than returning raw strings to callers.

## 5. OpenLDAP: Password Modify and Password Policy Overlay

OpenLDAP can use the `userPassword` attribute together with the Password Policy overlay (`ppolicy`). The overlay enforces policies such as minimum length, password age, history, account lockout, and mandatory password change on next login.

### 5.1. Using RFC 3062 so the Server Handles Password Hashing

OpenLDAP supports the Password Modify Extended Operation. The operation receives the cleartext password over a protected connection and lets the server apply its `password-hash` setting before storing into `userPassword`.

This avoids forcing the client to know whether the server uses `{SSHA}`, `{PBKDF2}`, `{ARGON2}`, or another hash algorithm. Clients should not hash passwords themselves and write to the directory because that can conflict with server configuration.

Example server directive:

~~~text
password-hash {SSHA}
~~~

This illustrates directive syntax only, not a recommendation to choose SSHA for new systems. Actual hash algorithms must follow organizational security policy and the deployed OpenLDAP version's capabilities.

### 5.2. Password Policy Overlay (`ppolicy`)

OpenLDAP `slapo-ppolicy` can enforce rules such as:

| Policy Attribute | Meaning |
| --- | --- |
| `pwdAllowUserChange` | Whether users are permitted to change their own passwords. |
| `pwdAttribute` | Password attribute managed by the policy; OpenLDAP ppolicy accepts `userPassword`. |
| `pwdCheckQuality` | Password quality checking level; can reject when the server cannot inspect format. |
| `pwdMinLength` | Minimum length. |
| `pwdInHistory` | Number of previous passwords forbidden from reuse. |
| `pwdMinAge` | Minimum interval between changes. |
| `pwdMaxAge` | Password expiration age. |
| `pwdLockout` | Whether to lock the account after repeated failed binds. |
| `pwdMaxFailure` | Failed authentication count before lockout. |
| `pwdLockoutDuration` | Lockout duration. |
| `pwdMustChange` | Whether to force a password change after certain reset/expiry events. |
| `pwdSafeModify` | Whether old password must be supplied on change. |

Example policy entry:

~~~ldif
dn: cn=default,ou=policies,dc=example,dc=com
objectClass: top
objectClass: namedPolicy
objectClass: pwdPolicy
cn: default
pwdAttribute: userPassword
pwdAllowUserChange: TRUE
pwdCheckQuality: 2
pwdMinLength: 12
pwdInHistory: 5
pwdMinAge: 0
pwdMaxAge: 0
pwdLockout: TRUE
pwdMaxFailure: 5
pwdLockoutDuration: 900
pwdMustChange: TRUE
pwdSafeModify: TRUE
~~~

This is an illustrative configuration, not a universal recommendation for every organization. `pwdPolicy` and the password policy response control originated in an expired Internet-Draft implemented by multiple directory servers; verify exact behavior against your OpenLDAP version and live server.

In this example, `pwdCheckQuality: 2` instructs the server to check password syntax; if the server cannot inspect it (e.g., the client sent a pre-hashed/encoded value), the server rejects it. Check remaining attributes and details against `slapo-ppolicy(5)` for your exact running version.

Policies can apply by default via `ppolicy_default` or per-entry via `pwdPolicySubentry`. Thus, two users in the same directory can be governed by different policies.

### 5.3. `ppolicy_hash_cleartext`

OpenLDAP offers the `ppolicy_hash_cleartext` option in the Password Policy overlay. When enabled, the overlay intercepts cleartext LDAP Modify operations on `userPassword` and routes them through the Password Modify hashing mechanism using the server's `password-hash`.

Example:

~~~text
database mdb
suffix "dc=example,dc=com"

overlay ppolicy
ppolicy_default "cn=default,ou=policies,dc=example,dc=com"
ppolicy_hash_cleartext
~~~

Do not assume `ppolicy_hash_cleartext` is enabled simply because the server loads the overlay. Verify the `slapd` config and test with a fixture account. Regardless of where the server hashes, cleartext passwords must still be protected in transit with TLS/SASL confidentiality.

### 5.4. Do Not Confuse OpenLDAP Policies with Universal LDAP Standards

Attributes like `pwdMinLength`, `pwdInHistory`, `pwdSafeModify`, and overlay behaviors belong to a specific password policy implementation. Never assume Active Directory understands these attributes or that another LDAP server behaves identically.

RFC 3062 standardizes the **operation**; it does not standardize every product's password policy. Password policies and response controls can differ across OpenLDAP, Active Directory, 389 Directory Server, Oracle Directory Server, and other products.

## 6. Comparing Mechanisms Across Directory Servers

| Server / Environment | Mechanism to Consider | Distinguishing Details |
| --- | --- | --- |
| Active Directory DS / LDS | LDAP Modify on `unicodePwd`. | Quoted UTF-16LE; LDAP octet string; TLS/SASL encryption; change uses delete + add; reset uses replace; dedicated control access rights. |
| OpenLDAP | RFC 3062 Password Modify Extended Operation. | Server hashes via `password-hash`; `ppolicy` enforces policy; `ppolicy_hash_cleartext` can handle LDAP Modify on `userPassword`. |
| Other RFC 3062 servers | Password Modify Extended Operation. | Check `supportedExtension`, `userIdentity` resolution, old-password requirements, and policies. |
| Servers lacking RFC 3062 | Product-specific API/attribute/extension. | Never guess from `userPassword`; consult server docs and test in a matching environment. |

### 6.1. Decision Matrix

~~~mermaid
flowchart TD
    A["App needs to change/reset password"] --> B["Identify directory server and version"]
    B --> C{"Active Directory DS/LDS?"}
    C -- "Yes" --> D["Use unicodePwd per AD rules"]
    C -- "No" --> E{"Root DSE advertises RFC 3062 OID?"}
    E -- "Yes" --> F["Use Password Modify Extended Operation"]
    E -- "No" --> G["Look up server-specific mechanism"]
    D --> H["Verify TLS/SASL, permissions, and password policy"]
    F --> H
    G --> H
    H --> I["Test change and reset on test directory"]
~~~

Never choose a mechanism solely from an attribute name spotted in a search. Identify the server type, version, extension support, policies, and permissions before implementing.

## 7. Integrating with Spring LDAP

Spring Data LDAP repositories are great for entry CRUD, but password changes are a specialized security operation. Use `LdapTemplate` for specialized LDAP Modify operations or an RFC 3062–capable LDAP SDK for the Extended Operation.

### 7.1. `LdapTemplate.modifyAttributes` for Active Directory

For AD, the Section 4 example uses:

~~~java
ldapTemplate.modifyAttributes(userDn, modificationItems);
~~~

Spring LDAP supplies a read-write context and manages its lifecycle. `ModificationItem` entries must maintain the exact order and operation type:

- User change: old `REMOVE_ATTRIBUTE` then new `ADD_ATTRIBUTE`.
- Admin reset: a single `REPLACE_ATTRIBUTE` with the new value.

Never use `REPLACE_ATTRIBUTE` for self-service changes when the server must verify the old password.

### 7.2. `executeReadWrite` for Specialized JNDI Operations

`LdapTemplate.executeReadWrite(ContextExecutor)` lets you invoke operations on `DirContext` when Spring LDAP lacks a dedicated method. This is the extension point for `LdapContext.extendedOperation(...)` if the application provides a compliant `javax.naming.ldap.ExtendedRequest`:

~~~java
import javax.naming.ldap.ExtendedResponse;
import javax.naming.ldap.LdapContext;
import org.springframework.ldap.core.LdapTemplate;

public ExtendedResponse executePasswordOperation(
        LdapTemplate ldapTemplate,
        javax.naming.ldap.ExtendedRequest request) {

    return ldapTemplate.executeReadWrite(context -> {
        if (!(context instanceof LdapContext ldapContext)) {
            throw new IllegalStateException(
                    "LDAP provider does not expose LdapContext");
        }
        return ldapContext.extendedOperation(request);
    });
}
~~~

This snippet demonstrates how Spring LDAP passes a JNDI `ExtendedRequest` down to the provider; it **does not create** the Password Modify request itself. The request class must accurately ASN.1/BER-encode per RFC 3062 and be independently tested. Avoid writing custom BER encoders in business applications when vetted libraries exist.

### 7.3. Using the UnboundID LDAP SDK for RFC 3062

One option is the UnboundID LDAP SDK, which provides `PasswordModifyExtendedRequest` and `PasswordModifyExtendedResult`:

~~~kotlin
dependencies {
    implementation("com.unboundid:unboundid-ldapsdk:<approved-version>")
}
~~~

Example service accepting a TLS-established connection bound under the appropriate identity:

~~~java
import com.unboundid.ldap.sdk.LDAPConnection;
import com.unboundid.ldap.sdk.ResultCode;
import com.unboundid.ldap.sdk.extensions.PasswordModifyExtendedRequest;
import com.unboundid.ldap.sdk.extensions.PasswordModifyExtendedResult;

public void changeWithRfc3062(
        LDAPConnection tlsBoundConnection,
        String userDn,
        String oldPassword,
        String newPassword) throws Exception {

    PasswordModifyExtendedRequest request =
            new PasswordModifyExtendedRequest(
                    userDn,
                    oldPassword,
                    newPassword);

    PasswordModifyExtendedResult result =
            (PasswordModifyExtendedResult)
                    tlsBoundConnection.processExtendedOperation(request);

    if (!ResultCode.SUCCESS.equals(result.getResultCode())) {
        // PasswordChangeException is an application-defined business exception.
        throw new PasswordChangeException(
                result.getResultCode().toString());
    }
}
~~~

`tlsBoundConnection` is an application-managed connection; it must use verified TLS and bind with the right identity. Never open a plaintext connection just to run a password operation. If passing `newPassword = null` to request server-side password generation, read `getGeneratedPassword()` from the response and deliver it over a secure channel to the intended recipient; never log it or record it in telemetry.

The snippet uses `String` for readability. In real applications, minimize the lifetime of password-holding objects, avoid storing passwords in long-lived fields, and prefer `byte[]`/`char[]` APIs where available. SDKs may retain copies inside request objects until garbage collection; never assume every copy can be wiped.

### 7.4. Never Mix the Two Protocols

Do not pass UTF-16LE `unicodePwd` bytes into RFC 3062 `newPasswd`, or send an RFC 3062 password string into the `unicodePwd` attribute.

| Mechanism | Password Representation |
| --- | --- |
| AD `unicodePwd` | UTF-16LE, enclosed in double quotes, passed as an octet string in LDAP Modify. |
| RFC 3062 | OCTET STRING inside request value; password encoding follows server/SDK conventions, typically UTF-8 for password strings. |
| OpenLDAP `userPassword` Modify with `ppolicy_hash_cleartext` | Cleartext value processed/hashed by the server overlay; still requires TLS/SASL confidentiality. |

## 8. Secure Service Architecture

Separate APIs and services by intent:

~~~text
POST /me/password
  -> re-authenticate caller
  -> obtain DN from authenticated security principal
  -> changeOwnPassword(oldPassword, newPassword)

POST /admin/users/{id}/password-reset
  -> verify admin/helpdesk privileges
  -> resolve user ID to DN within authorized scope
  -> record audit reason
  -> adminResetPassword(newPassword)
~~~

### 8.1. Never Accept Arbitrary DNs from Users

On self-service endpoints, never accept `userDn` from the request body. If a client supplies another person's DN, an authorization bug can turn into unauthorized password changes.

Derive the DN from the authenticated identity or look it up via an immutable identifier bound to the caller. For admin resets, resolve the target through a service enforcing authorization and tenant/OU boundaries.

### 8.2. Re-Authenticate Before Changing Passwords

An older login session is insufficient proof that the user currently knows the existing password. Depending on policy, require:

- Recent re-authentication at password-change time.
- Current password passed to the password operation when supported by the server.
- MFA/step-up authentication if mandated by organizational policy.
- CSRF protection and rate limiting on the endpoint.
- Attempt limits on old-password checks to prevent brute-forcing/lockouts.

Do not verify old passwords via repeated binds if the server already has an operation that checks the old password; repeated binds can trip lockout policies.

### 8.3. Never Store or Log Passwords

Never record any of the following in logs, metric labels, trace attributes, exception messages, audit records, or analytics:

- Old/new passwords.
- `unicodePwd` bytes or RFC 3062 payloads.
- Request/response objects containing passwords.
- HTTP request bodies from password-change endpoints.

Audit records should include only: protected caller ID, target ID, operation type (`SELF_CHANGE`/`ADMIN_RESET`), timestamp, directory alias, result category, correlation ID, and admin reason per policy.

### 8.4. Handling Timeouts and Uncertain Outcomes

If the connection drops after sending a password operation but before receiving the response, the client does not know for sure whether the server committed the change. **Never retry blindly**:

1. Mark the outcome `UNKNOWN` instead of recording a definitive failure.
2. Never persist the password into a durable queue to retry later.
3. Use a controlled verification flow, such as a single authentication attempt with the new password if policy allows.
4. If verification is impossible, ask the user to repeat safely or escalate to admin support.
5. Watch lockout counters and never loop retries automatically.

Password change is not idempotent across all servers/policies. Password history, minimum age, and old-password checks can cause a retry to behave differently from the first attempt.

### 8.5. After Password Change

Once the server confirms success:

- Require the user to sign in again if session policy demands it.
- Revoke or refresh sessions/tokens per identity architecture.
- Invalidate stale authentication caches if the application maintains any.
- Clear reset/force-change flags if business workflows track them.
- Never write a password hash into LDAP or an internal database yourself to "sync" state.

## 9. Server-Enforced Password Policies

Clients can perform UX pre-checks before submitting, but **the server is the final authority**. Policies can vary by domain, OU, user policy subentry, password filters, or server version.

Common rules:

| Policy | Question |
| --- | --- |
| Minimum length | Does the new password meet minimum length? |
| Complexity / quality | What character rules does the server enforce? Are custom password filters present? |
| Password history | Can recent passwords be reused? |
| Minimum age | Is the user permitted to change again yet? |
| Maximum age | Has the current password expired? |
| Lockout | Is the account locked due to repeated failures? |
| Force change | Must the user change the password at next login after reset? |
| Self-service allowed | Is the user allowed to change their own password? |
| Admin reset | Is the caller authorized to reset the target object? |

Never hardcode a single policy in Java and treat passing client validation as sufficient. Show helpful guidance without leaking old passwords, sensitive internal policies, or raw diagnostics.

## 10. Error Classification and User Feedback

| LDAP Result / Symptom | Possible Cause | Service Handling |
| --- | --- | --- |
| `invalidCredentials` (49) | Wrong bind credentials or wrong old password. | Report invalid current credentials; rate limit and track lockouts. |
| `insufficientAccessRights` (50) | Caller/bind identity lacks change/reset permissions. | Audit and report insufficient privileges; never self-escalate. |
| `constraintViolation` (19) | Password violates length/history/complexity or `unicodePwd` format. | Classify via sanitized server diagnostics; guide user to pick another password. |
| `unwillingToPerform` (53) | Server refuses per policy, wrong operation, or insufficient connection protection. | Check TLS, server policy, and operation shape. |
| `confidentialityRequired` (13) | Server requires confidentiality protection. | Establish TLS/SASL encryption; never fall back to plaintext. |
| `unavailableCriticalExtension` (12) | Server lacks required extension/control support. | Check `supportedExtension`/control support and choose compatible mechanism. |
| `noSuchObject` (32) | Target DN missing or wrong base. | Verify target resolution; avoid leaking user existence to unauthorized callers. |
| `busy` (51), `unavailable` (52) | Server busy or unavailable. | Bounded retry only when outcome is clear; post-send timeouts must be marked UNKNOWN. |
| `timeLimitExceeded` / timeout | Connection or server responded too slowly. | Never blindly resend password operations. |

LDAP codes alone may not distinguish every password policy error. Active Directory may send Windows-specific extended errors; OpenLDAP ppolicy may return password policy response controls. Inspect server logs/diagnostics in a protected environment rather than forwarding raw diagnostics in HTTP responses.

## 11. Testing by Directory Server Type

Testing password operations requires a real directory or matching test container. Mocking `LdapTemplate` only confirms which Java method was called—it does not prove the server accepts the encoding, ACLs, or policies.

### 11.1. Core Test Suite

| Test | Setup | Expected Outcome |
| --- | --- | --- |
| Self change with right old password | Valid user bind, right old password, compliant new password. | Server returns success; new password works. |
| Self change with wrong old password | Wrong old password. | Server rejects; password unchanged. |
| Admin reset | Admin has reset rights, target exists. | Server returns success; new password works. |
| Missing reset rights | Bind identity lacks permission. | Access denied; password unchanged. |
| Invalid TLS | Untrusted CA or hostname mismatch. | Handshake fails before password operation. |
| Password too short | New password violates policy. | Server rejects per policy; old password still works. |
| Password in history | New password matches history. | Server rejects when history is enabled. |
| Minimum age | User changes too soon. | Server rejects per policy. |
| Account locked | User is currently locked out. | Server rejects per state/policy. |
| New password works | Authenticate with new password. | New bind succeeds. |
| Old password after change | Authenticate with old password. | Bind fails (unless special policy configured). |
| Timeout after request | Disconnect before response arrives. | Service records UNKNOWN outcome; no blind retry. |

### 11.2. Active Directory–Specific Tests

- Verify LDAPS/StartTLS endpoint and DC certificate.
- Self change sends `DELETE unicodePwd` followed by `ADD unicodePwd` in order.
- Reset sends a single `REPLACE unicodePwd`.
- Verify quoted UTF-16LE encoding using test byte assertions without printing passwords.
- Test `User-Change-Password` and `User-Force-Change-Password` rights.
- Test password history, minimum age, complexity, and password filter errors.
- Confirm `unicodePwd` cannot be read via search.
- Test against AD DS/AD LDS and exact versions if the system supports both.

### 11.3. OpenLDAP-Specific Tests

- Verify Root DSE advertises the RFC 3062 OID.
- Test Password Modify with right and wrong old passwords.
- Test `pwdSafeModify`, `pwdAllowUserChange`, and ACLs.
- Test `pwdMinLength`, `pwdInHistory`, `pwdMinAge`, `pwdMaxAge`, and `pwdLockout`.
- Verify server hashes per `password-hash` and client does not hash manually.
- Test `ppolicy_hash_cleartext` if the application uses LDAP Modify on `userPassword`.
- Test per-user `pwdPolicySubentry` differing from the default policy.

### 11.4. Compatibility Matrix

Every deployment environment should maintain a verified matrix:

| Server/Version | TLS Mode | Password Mechanism | Change | Reset | Policy Response | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Active AD DS version | Verified LDAPS/StartTLS | `unicodePwd` | DELETE + ADD | REPLACE | AD diagnostic/policy | Pending environment test |
| Active AD LDS version | Configured TLS/SASL | `unicodePwd` | DELETE + ADD | REPLACE | Per LDS config | Pending environment test |
| Active OpenLDAP version | LDAPS/StartTLS | RFC 3062 | OID 1.3.6.1.4.1.4203.1.11.1 | Per permissions/policy | ppolicy response/control if configured | Pending environment test |
| Other directory | Per vendor docs | Check Root DSE/vendor API | Per vendor | Per vendor | Per vendor | Unverified |

Never mark a mechanism as compatible simply because the server accepts bind/search. Password operations impose distinct requirements on TLS, rights, controls, and encoding.

## 12. Pre-Release Checklist

- [ ] Self-service change and admin reset separated into two distinct use cases.
- [ ] Target DN resolved from server-side identity/authorization, never accepted arbitrarily from clients.
- [ ] Directory server, version, and password operation mechanism identified.
- [ ] RFC 3062 OID verified in Root DSE when using the extended operation.
- [ ] Active Directory `unicodePwd` uses proper quoted UTF-16LE bytes and exact modification order.
- [ ] OpenLDAP ppolicy and `password-hash` verified on a real server.
- [ ] Connections use TLS/SASL confidentiality with verified certificates and hostnames.
- [ ] Service accounts follow least privilege; reset permissions are scoped separately.
- [ ] Passwords never appear in logs, traces, metrics, URLs, or audit payloads.
- [ ] Request timeouts never trigger blind retries.
- [ ] Tests exist for wrong old password, policy violations, access denied, and TLS failures.
- [ ] Old sessions/tokens/caches are handled after password changes.
- [ ] Operational runbooks exist for UNKNOWN outcomes and account lockouts.

## 13. Scenario Exercise

A company deploys a Spring Boot application using Spring Data LDAP. In development, the directory is OpenLDAP; production uses Active Directory. The team wrote:

~~~java
ldapTemplate.modifyAttributes(
        userDn,
        new ModificationItem[] {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("userPassword", newPassword))
        });
~~~

In production, password updates are rejected. The team tries switching to `unicodePwd`, using UTF-8 and a single `REPLACE` for self-service changes. After partially fixing it, requests occasionally time out and the service retries automatically.

**Questions:**

1. Why can't you assume `userPassword` is the universal password attribute across all servers?
2. With OpenLDAP, how does RFC 3062 let the server handle hashing?
3. What is the OID of the Password Modify Extended Operation, and where do you check support?
4. Why shouldn't RFC 3062 be used over plaintext or anonymous connections?
5. What encoding does Active Directory require for `unicodePwd`?
6. Which modifications and order does self-service change on AD require?
7. Which operation and permission does admin reset on AD use?
8. Why is `REPLACE unicodePwd` unsuitable for self-service changes that must verify the old password?
9. How do OpenLDAP `pwdSafeModify`, `pwdInHistory`, and `pwdCheckQuality` affect behavior?
10. Why can client-side password hashing before sending prevent the server from authenticating users?
11. When a timeout occurs after sending a request, why must the service mark the outcome UNKNOWN?
12. Propose minimum integration tests for both OpenLDAP and Active Directory.

**Answer hints:**

- `userPassword`, `unicodePwd`, and password backends vary by server; there is no single LDAP Modify across all directories.
- RFC 3062 sends the cleartext password inside an extended operation over a protected connection, letting the server apply `password-hash` and policies.
- OID `1.3.6.1.4.1.4203.1.11.1`, checked in Root DSE `supportedExtension`.
- RFC 3062 does not provide confidentiality/integrity on its own and forbids anonymous operations.
- AD requires the password wrapped in double quotes, UTF-16LE encoded, and sent as an LDAP octet string.
- Self change: DELETE old password then ADD new password in a single Modify request.
- Admin reset: a single REPLACE new password; the bind identity needs `User-Force-Change-Password`.
- Self change must verify the old password; AD requires `User-Change-Password` and the deleted value must match the current password.
- OpenLDAP ppolicy can require the old password, enforce history/quality, and reject non-compliant passwords.
- Client-side hashing may use the wrong algorithm or double-hash; the server cannot authenticate against its configured `password-hash`.
- A timeout does not prove the server failed to commit; retrying may violate history/minimum-age rules or leave an ambiguous state.
- Test TLS, right/wrong old passwords, admin rights, policy violations, new/old passwords, Root DSE extensions, and timeout handling.

## 14. Key Takeaways

**LDAP password changes must follow the mechanism supported by the target directory server.** RFC 3062 provides the Password Modify Extended Operation so the server manages password storage and policies. Active Directory uses `unicodePwd` with quoted UTF-16LE values over a protected connection and two distinct flows: self change is DELETE old + ADD new; admin reset is REPLACE new with `User-Force-Change-Password`. OpenLDAP can combine RFC 3062 with the Password Policy overlay to enforce quality, history, age, and account lockout.

In Spring Data LDAP, implement password operations in a dedicated service using `LdapTemplate` for appropriate LDAP Modify operations or an Extended Operation–capable LDAP SDK. Verify TLS, Root DSE extensions, ACLs, and policies per server/version. Never store passwords in entities, never log payloads, never pre-hash when the server manages hashing, and never retry blindly when a timeout leaves the outcome uncertain.

### References

- [RFC 3062 — LDAP Password Modify Extended Operation](https://www.rfc-editor.org/rfc/rfc3062.html)
- [Microsoft Open Specifications — `unicodePwd`](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/6e803168-f140-4d23-b2d3-c3a8ab5917d2)
- [Microsoft Learn — Change Windows Active Directory and LDS User Password Through LDAP](https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/change-windows-active-directory-user-password)
- [Microsoft Open Specifications — General Password Policy](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-samr/bbee5135-3db2-4824-873a-55104c3610ad)
- [OpenLDAP Administrator's Guide — Password Policies](https://www.openldap.org/doc/admin26/overlays.html)
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP Reference — Adding Missing Overloaded API Methods](https://docs.spring.io/spring-ldap/reference/adding-missing-overloaded-api-methods.html)
- [Java SE — LdapContext Extended Operations](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ldap/LdapContext.html)
- [UnboundID LDAP SDK — PasswordModifyExtendedRequest](https://docs.ldap.com/ldap-sdk/docs/javadoc/com/unboundid/ldap/sdk/extensions/PasswordModifyExtendedRequest.html)

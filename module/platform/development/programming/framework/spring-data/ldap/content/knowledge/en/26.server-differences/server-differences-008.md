# Password Changes, Account Status, and Server-Specific Policies

In LDAP, **changing a password**, **resetting a password**, **locking an account**, **disabling an account**, and **forcing a password change at next logon** are distinct operations. The LDAP protocol offers some shared mechanisms, yet how passwords are stored, how policies are enforced, which operational attribute names exist, and how account statuses are represented depend on the directory server. Code that writes a password attribute directly may work on OpenLDAP yet fail on Active Directory, or bypass policies that operators expect to be enforced.

This lesson belongs to the **Server Differences** chapter of the `SPRING_DATA_LDAP` module. You will distinguish password change/reset operations, explore the **LDAP Password Modify Extended Operation (RFC 3062)**, compare **OpenLDAP**, **Active Directory Domain Services (AD DS)**, and **389 Directory Server / Red Hat Directory Server**, read account status, understand password policies and account lockout, integrate with **Spring LDAP / Spring Security**, build capability-driven adapters, and test safely.

> **Design principle:** Do not treat password attributes or account statuses as a portable LDAP schema. Before writing, identify the **server**, **password change mechanism**, **bind identity**, **permissions**, **TLS/SASL protection**, and active **password policy**. Let the directory server enforce policies and store passwords using its own mechanism.

## 1. Distinguishing Five Operations Often Lumped Together as "Password Change"

These requests have different meanings:

| Operation | Typical Actor | Primary Condition | Outcome |
| --- | --- | --- | --- |
| **User password change** | The user themselves | Verify current password or authenticate per policy | New password replaces old password |
| **Administrative password reset** | Authorized helpdesk/administrator | Reset password permission on the entry | Sets a new password without knowing the old password |
| **Force password change** | Administrator or policy | Server has a mechanism requiring change on next logon | User must change password before proceeding per policy |
| **Account lockout** | Automatic password policy | Failed bind count exceeds threshold or lockout condition | Temporarily blocks authentication |
| **Account disable/inactivation** | Administrator or lifecycle workflow | Permission to modify account status | Blocks authentication until re-enabled |

Multiple states can coexist. For example, an account can be both disabled and have an expired password; a locked account might unlock automatically after a lockout duration or require administrator intervention. **Password expired** does not mean **account expired**, and **account locked** does not mean **account disabled**.

### 1.1. Keep Status Models Separate

In your application, avoid collapsing every cause into a single `enabled` boolean:

~~~text
Account:
  enabled                  = true / false
  locked                   = true / false
  passwordExpired          = true / false
  mustChangePassword       = true / false
  accountExpired           = true / false
  passwordChangeAllowed    = true / false
  passwordPolicyReference  = DN or policy code (if any)
~~~

This is an **illustrative domain model**, not a standard set of LDAP attributes. Each server adapter reads the corresponding attributes/controls and translates them into business states. Do not assume every directory can supply all of these fields.

### 1.2. Password Change Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Spring application
    participant S as LDAP server
    U->>A: Send current password + new password over TLS
    A->>A: Authenticate session and authorize operation
    A->>S: Password Modify or server-specific LDAP Modify
    S->>S: Check permissions, policy, history, quality
    alt Policy accepts
        S-->>A: success
        A-->>U: Password changed successfully
    else Policy rejects
        S-->>A: LDAP error / policy response
        A-->>U: Safe notification and appropriate guidance
    end
~~~

The application must not declare a new password valid merely because a UI length check passed. **The directory server is the final authority enforcing password policy.**

## 2. Shared LDAP Features vs. Server-Specific Features

LDAP standardizes many protocol operations, yet it does not define a single portable attribute representing all account states or a uniform password policy across every product.

| Component | Portability |
| --- | --- |
| LDAP Bind, Search, Modify | Standard LDAP protocol |
| LDAP Password Modify Extended Operation | Standardized in **RFC 3062**, but requires server support |
| DN, objectClass, attribute syntax | Defined by LDAP schema and server configuration |
| Attribute named **userPassword** | Common across many directories, though storage and policies differ |
| **unicodePwd** | Active Directory-specific mechanism |
| **userAccountControl**, **pwdLastSet** | Active Directory attributes and semantics |
| OpenLDAP **ppolicy overlay** | Extension based on a password-policy Internet-Draft, not a finalized standard RFC |
| **nsAccountLock**, **passwordRetryCount** | Specific to 389 / Red Hat Directory Server |
| Password history, lockout, expiry | Policy and implementation depend on the server |

Never write a generic Java class assuming that reading attributes literally named **locked**, **disabled**, or **passwordExpired** works across every directory.

## 3. LDAP Password Modify Extended Operation — RFC 3062

**RFC 3062** defines an LDAPv3 Extended Operation dedicated to changing passwords. Its operation OID is:

~~~text
1.3.6.1.4.1.4203.1.11.1
~~~

The operation can carry three fields:

| Field | Meaning |
| --- | --- |
| **userIdentity** | Identity of the user whose password is changing; may be omitted to target the current bind identity |
| **oldPasswd** | Current password; may be omitted if server policy allows |
| **newPasswd** | New password; may be omitted if the server is allowed to generate one |

The server may return a server-generated password in the response. If the client sends **newPasswd**, the server must not substitute a different password. The server returns success only when the change truly succeeded; otherwise it returns a non-success result code and preserves the old password.

### 3.1. Checking Whether the Server Supports It

Servers may advertise extended operations in the **supportedExtension** operational attribute of the **Root DSE**. Look for OID **1.3.6.1.4.1.4203.1.11.1**.

Example with the OpenLDAP CLI client:

~~~bash
export LDAP_URI='ldaps://ldap.lab.example:636'
export READER_DN='uid=reader,ou=services,dc=lab,dc=example'

ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b '' -s base '(objectClass=*)' \
  supportedExtension supportedControl
~~~

The Root DSE uses an empty base DN and **base** scope. Inspect the exact server/endpoint the application actually uses. Some servers advertise certain operations only after the client authenticates or meets security/permission requirements.

**Not seeing the OID does not mean you can substitute an arbitrary Modify call.** Use the specific mechanism documented by that server.

### 3.2. Security of Password Modify

RFC 3062 does not itself encrypt or integrity-protect passwords. The operation must run over a channel with **confidentiality protection**, such as **LDAPS** or **StartTLS** with verified certificates; SASL with encryption can also satisfy this when permitted by the server.

This operation **must not be invoked anonymously**. Servers should reject requests lacking required confidentiality protection; clients must authenticate and hold proper permissions before changing passwords.

- Never send passwords via simple bind over unencrypted connections.
- Never log old/new passwords in logs, traces, exception messages, or audit payloads.
- Never pass passwords in query strings, URLs, command-line arguments, or long-lived LDIF files.
- Never store passwords in entities, caches, sessions, or configuration files.
- Use a least-privilege bind account; do not use Directory Manager / domain admin just to avoid permission errors.

### 3.3. Password Policy Response Control

Some servers support the **Password Policy Request/Response Control** to warn about expiring passwords, remaining grace logins, or specific policy rejection reasons. This is a separate control mechanism, not automatically included in every RFC 3062 response.

Applications must check server capabilities and client library support. Not receiving a policy control does not mean the password never expires or the account is unlocked.

## 4. Password Change and Password Reset Require Different Permissions

A user changing their own password typically must prove they know the current password or satisfy an authentication method accepted by the server. An administrator resetting a password usually does not know the old password but must hold an explicit **reset password permission**.

~~~text
USER CHANGE
  bind/authenticate as user
  provide old password (or server-approved proof)
  provide new password
  server checks old password + change permission + policy

ADMIN RESET
  bind as delegated administrator/helpdesk
  target a user's DN
  provide new password
  server checks reset permission + policy
~~~

Never let a user-facing API call the reset path using a service account permitted to overwrite any user's password. Never use a client-supplied current password to pick a target DN without verifying session identity.

## 5. OpenLDAP: userPassword and the ppolicy Overlay

### 5.1. Common Password Attribute

In OpenLDAP, user entry passwords are usually managed via **userPassword**. The stored value is typically a password hash using a server-supported scheme—never plaintext. Scheme names and algorithms depend on configuration, version, and deployment policy.

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
userPassword: {SCHEME}HASH_VALUE
~~~

**{SCHEME}HASH_VALUE** is an illustrative placeholder, not a usable password. Never place real hashes in documentation, public fixtures, or logs. Password storage should be handled by the server or a dedicated password-management API.

### 5.2. Password Policy Overlay

OpenLDAP provides the **ppolicy overlay** to enforce password policies. Per the Administrator's Guide, the overlay is based on an expired password-policy Internet-Draft, even though several directory servers implement it. Treat it as an **OpenLDAP/server-specific capability**, not an assumption about core LDAP.

The overlay can support:

- Minimum length and password quality checks.
- Minimum and maximum password age.
- Password history preventing reuse of old passwords.
- Expiration warnings and grace authentications.
- Account lockout after failed binds and unlock durations.
- Forcing users to change passwords on next authentication.
- Default policies or per-entry/subtree policies.

### 5.3. Common Policy Attributes

| Attribute | Meaning in ppolicy Implementation |
| --- | --- |
| **pwdPolicySubentry** | DN of the policy applied to the entry, if configured |
| **pwdAttribute** | Attribute holding the password, typically `userPassword` in OpenLDAP |
| **pwdMinLength** | Minimum password length |
| **pwdMaxAge** | Maximum password age |
| **pwdMinAge** | Minimum interval between password changes |
| **pwdInHistory** | Number of old passwords retained to prevent reuse |
| **pwdCheckQuality** | How the server handles password quality checks |
| **pwdMaxFailure** | Maximum consecutive failed bind attempts |
| **pwdLockout** | Whether lockout after failed attempts is enabled |
| **pwdLockoutDuration** | Lockout duration |
| **pwdGraceAuthNLimit** | Number of grace authentications allowed after password expiry |
| **pwdMustChange** | Policy forcing password change after a reset |
| **pwdSafeModify** | Whether the current password is required on user password change |

Exact attributes and behavior depend on the installed schema and overlay. Do not blindly add them to a user entry if the server has not loaded the ppolicy schema or overlay.

### 5.4. Operational Attributes for Password State

OpenLDAP ppolicy can maintain operational attributes such as **pwdChangedTime**, **pwdFailureTime**, **pwdAccountLockedTime**, and **pwdGraceUseTime**. Some attributes appear only when the corresponding state exists and when requested in searches per operational attribute rules.

Do not treat the absence of **pwdAccountLockedTime** in a search result as proof that the account is active: the overlay might be disabled, ACLs might hide the attribute, or the server might use a different policy.

You can request operational attributes when reading an entry:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b 'uid=linh,ou=people,dc=lab,dc=example' -s base \
  '(objectClass=*)' dn pwdPolicySubentry pwdChangedTime \
  pwdAccountLockedTime pwdFailureTime pwdGraceUseTime +
~~~

**+** requests operational attributes the server allows returning. Output depends on the overlay, ACLs, and version; this command is not a portable check for AD.

### 5.5. Server-Side Password Hashing

If a client sends a pre-hashed password instead of cleartext over a secured channel, the server may be unable to run policy quality checks. With **pwdCheckQuality=2**, OpenLDAP may reject passwords whose quality it cannot inspect. The **ppolicy_hash_cleartext** setting allows the overlay to hash cleartext using the configured storage scheme.

This does not mean sending plaintext over unencrypted networks. Passwords must only travel over **TLS/SASL confidentiality protection**, with the server performing hashing on storage.

### 5.6. Unlocking and Inactivating

When ppolicy locks a user after failed binds, the lockout state is managed by the overlay. Administrators must follow the documented procedure for their server version with proper permissions and policy. Never manually delete an operational attribute merely because its name sounds lockout-related.

Long-term account inactivation is distinct from temporary lockout. When inactivation is needed, use the appropriate account lifecycle/ACL mechanism and record the business state explicitly.

## 6. Active Directory: unicodePwd Is a Dedicated Mechanism

Active Directory Domain Services stores passwords for `user` or `inetOrgPerson` objects in **unicodePwd**. This attribute follows special rules:

- It can be **written via LDAP Modify** under strict conditions.
- It is never returned in LDAP Search results.
- Its value must be a **UTF-16** Unicode string enclosed in double quotes around the password, encoded as a BER OCTET STRING.
- The connection must be protected by **TLS/SSL meeting Microsoft's minimum cipher strength** or SASL encryption meeting server version requirements.

Never try to read **unicodePwd** to verify a password. Verify authentication using an approved authentication method in a test environment—never repeatedly probe real accounts.

### 6.1. User Self-Service Password Change on AD

For a user password change, the LDAP ModifyRequest must contain **two modifications in the same request**:

1. **DELETE unicodePwd** with the current password, wrapped in quotes.
2. **ADD unicodePwd** with the new password, wrapped in quotes.

The directory checks the old password and the **User-Change-Password** permission on the object itself. If the old password is wrong or the user lacks change permission, the operation fails.

### 6.2. Helpdesk/Admin Password Reset on AD

For an administrative reset, the ModifyRequest uses a single **REPLACE unicodePwd** operation containing the quoted new password. The bind identity must hold the **User-Force-Change-Password** control access right on the target user/inetOrgPerson.

**Do not confuse reset with change.** Sending DELETE + ADD for a reset, or REPLACE under an identity lacking reset rights, will be rejected by the server.

### 6.3. Encoding the unicodePwd Value

Conceptual password encoding example:

~~~text
desired password: Example-Value
string before encoding: "Example-Value"
encoding: UTF-16LE/Unicode
LDAP value: byte array sent as OCTET STRING
~~~

In JNDI, a **byte[]** passed as an attribute value is encoded by the LDAP provider as an OCTET STRING. The client must construct the byte array from the quoted UTF-16LE string per Microsoft's specification. Never send a UTF-8 Java String directly to this attribute.

### 6.4. Operation-Level JNDI/Spring LDAP Example

The snippet below illustrates a **user change** on AD. The **quotedUtf16Le(...)** helper belongs to the adapter, retrieves passwords from a secure source, and returns `byte[]` per section 6.3; the helper must wipe temporary buffers after encoding. **ldapTemplate** must be configured over a certificate-verified LDAPS/StartTLS connection. **userDn** must be an application-verified target DN formatted as a relative DN matching the ContextSource base:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public final class ActiveDirectoryPasswordChanger {
    private final LdapTemplate ldapTemplate;

    public ActiveDirectoryPasswordChanger(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changeOwnPassword(
            String userDn,
            char[] currentPassword,
            char[] newPassword) {

        byte[] oldValue = null;
        byte[] newValue = null;
        try {
            oldValue = quotedUtf16Le(currentPassword);
            newValue = quotedUtf16Le(newPassword);

            ModificationItem[] changes = {
                new ModificationItem(
                    DirContext.REMOVE_ATTRIBUTE,
                    new BasicAttribute("unicodePwd", oldValue)
                ),
                new ModificationItem(
                    DirContext.ADD_ATTRIBUTE,
                    new BasicAttribute("unicodePwd", newValue)
                )
            };

            ldapTemplate.modifyAttributes(userDn, changes);
        } finally {
            if (oldValue != null) {
                java.util.Arrays.fill(oldValue, (byte) 0);
            }
            if (newValue != null) {
                java.util.Arrays.fill(newValue, (byte) 0);
            }
            java.util.Arrays.fill(currentPassword, '\0');
            java.util.Arrays.fill(newPassword, '\0');
        }
    }

    private byte[] quotedUtf16Le(char[] password) {
        // Helper should create a quoted password string, encode as UTF-16LE,
        // return byte[], and clear intermediate char/byte buffers in finally.
        throw new UnsupportedOperationException(
            "Implement with a reviewed secret-handling helper");
    }
}
~~~

This is an **illustrative skeleton**; the helper is intentionally unimplemented because secret handling and buffer lifetimes require dedicated review. Do not copy this code into production before completing the helper, verifying TLS, checking permissions, and running integration tests. The example uses an application-verified target DN and never takes an arbitrary DN from a request.

### 6.5. Admin Reset on AD

When an adapter is authorized to reset passwords, the modification uses **REPLACE**:

~~~java
byte[] resetValue = quotedUtf16Le(newPassword);
try {
    ModificationItem reset = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("unicodePwd", resetValue)
    );
    ldapTemplate.modifyAttributes(
        targetUserDn, new ModificationItem[]{reset}
    );
} finally {
    java.util.Arrays.fill(resetValue, (byte) 0);
    java.util.Arrays.fill(newPassword, '\0');
}
~~~

This illustrates the operation, not a standalone compilable method without **quotedUtf16Le**, **ldapTemplate**, the **User-Force-Change-Password** permission, and buffer clearing. Expose the reset endpoint only to authorized helpdesk roles; never let users pick arbitrary target DNs. Obtain the target DN from an authorized object rather than concatenating input strings.

## 7. Active Directory: Reading Account Status

AD uses multiple attributes to represent account state. Some values are bitmasks, some are timestamps, and some are server-computed.

| Attribute | Role | Notes |
| --- | --- | --- |
| **userAccountControl** | Bit flags describing account type and options | Flags are combined bitwise; never write a fixed magic integer |
| **msDS-User-Account-Control-Computed** | Computed states such as lockout/password expired in supported AD versions | Operational/computed; never treat as a client-writable field |
| **pwdLastSet** | Timestamp when password was last set | Value 0 requires password change at next logon when applicable |
| **lockoutTime** | Timestamp when lockout occurred | Must be evaluated alongside lockout duration and current state |
| **accountExpires** | Account expiration timestamp | Distinct from password expiration |
| **badPwdCount / badPasswordTime** | Failed bind attempt metadata | Subject to the queried DC and replication semantics |
| **msDS-ResultantPSO** | Effective Password Settings Object applied to the user, if any | Related to Fine-Grained Password Policies |

### 7.1. Selected userAccountControl Bits

Common flags:

| Flag | Hex | Meaning |
| --- | ---: | --- |
| **ACCOUNTDISABLE** | 0x0002 | Account is disabled |
| **LOCKOUT** | 0x0010 | Lockout flag in bit model |
| **PASSWD_NOTREQD** | 0x0020 | Password not required per flag |
| **NORMAL_ACCOUNT** | 0x0200 | Standard user account type |
| **DONT_EXPIRE_PASSWORD** | 0x10000 | Password does not expire per flag |
| **PASSWORD_EXPIRED** | 0x800000 | Legacy flag in flag docs; check computed state per AD version |

The value of `userAccountControl` is a bitwise combination. For instance, **0x0202** combines **NORMAL_ACCOUNT (0x0200)** and **ACCOUNTDISABLE (0x0002)**. Never assign 514 blindly to disable every user, as doing so can wipe out other valid flags.

When reading the numeric value in Java, test bits with bitwise AND:

~~~java
long flags = Long.parseLong(userAccountControlValue);
boolean disabled = (flags & 0x0002L) != 0;
boolean passwordNeverExpires = (flags & 0x10000L) != 0;
~~~

This illustrates reading two configuration bits. Do not use this snippet to infer active lockout; lockout and password-expired states must be read via computed attributes and version-appropriate AD policies.

Microsoft notes that some flags cannot be set or cleared directly via `userAccountControl`. **PASSWD_CANT_CHANGE** is enforced via ACL permissions, not by flipping a bit. In modern AD versions, **LOCKOUT** and **PASSWORD_EXPIRED** are surfaced through the computed **msDS-User-Account-Control-Computed** attribute rather than relying on setting UAC bits as regular attributes.

### 7.2. Password Expired and Force Change at Next Logon

In AD, **pwdLastSet = 0** represents requiring the user to change their password at next logon when related conditions permit. Do not confuse it with an account being disabled. Never treat **pwdLastSet** as a boolean flag; it is a 64-bit timestamp with a special convention for 0.

### 7.3. Non-Zero lockoutTime Does Not Mean Permanent Lockout

AD tracks **lockoutTime** alongside a lockout duration. A non-zero `lockoutTime` must be evaluated against the **lockout duration** and computed state; the lockout window may already have expired per policy. Reading one attribute in isolation and declaring the account locked can cause false positives.

### 7.4. Account Expiration

**accountExpires** represents when the account itself expires, which differs from password expiration. Applications must not merge both into **passwordExpired**. When displaying account state, distinguish account expiration, password expiration, disablement, and lockout.

You can read status attributes using a base search on the user DN:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "$USER_DN" -s base '(objectClass=*)' \
  dn userAccountControl pwdLastSet lockoutTime accountExpires \
  msDS-User-Account-Control-Computed msDS-ResultantPSO
~~~

This assumes **USER_DN** is a verified variable pointing to an AD user object. Some computed/operational attributes may not be returned to every identity or on every server version. Never include `unicodePwd` in the requested attribute list.

## 8. Active Directory: Fine-Grained Password Policies

AD DS supports **Fine-Grained Password Policies (FGPP)** via **Password Settings Objects (PSOs)**. A single domain can enforce stricter password/lockout rules for privileged accounts compared to regular users or global security groups.

Policy attributes can include:

- Minimum length, complexity, and password history.
- Minimum and maximum password age.
- Lockout threshold, lockout duration, and observation window.
- Precedence determining which PSO wins when multiple policies apply.

**Lower precedence numbers take higher priority** when multiple PSOs apply and conflict per AD rules. Never pick a policy solely from an OU or arbitrary group; determine the **resultant policy** actually applied to the user.

In AD DS, Fine-Grained Password Policies apply to user objects and global security groups subject to domain functional level and version requirements. Do not assume this mechanism exists in AD LDS or other LDAP servers.

## 9. 389 Directory Server / Red Hat Directory Server

389 Directory Server and Red Hat Directory Server use their own password policy and account state attributes. Supported capabilities and attribute names depend on version, global policy, local/subtree policy, and instance configuration.

### 9.1. Lockout from Failed Binds

389 DS documentation describes these operational attributes:

| Attribute | Meaning |
| --- | --- |
| **passwordRetryCount** | Consecutive failed bind attempts |
| **retryCountResetTime** | Time when the retry counter resets |
| **accountUnlockTime** | Time when the account unlocks |

A policy may lock an account when failed bind attempts exceed the threshold; the server then either auto-unlocks after the configured duration or keeps the account locked until admin intervention, depending on configuration.

Read state on a user entry in a lab:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "$USER_DN" -s base '(objectClass=*)' \
  dn passwordRetryCount retryCountResetTime accountUnlockTime nsAccountLock
~~~

If an attribute does not appear, check server version, policy, ACLs, and the entry's actual state before concluding it is unsupported.

### 9.2. Account Inactivation

**nsAccountLock: TRUE** is the account inactivation mechanism in Directory Server. When an entry carries this state, the server rejects binds for that account while preserving the entry and data so it can be re-activated later.

This differs from automatic password lockout. Never delete `userPassword` to disable an account, and never replace `nsAccountLock` with AD's `userAccountControl` attribute.

### 9.3. Scoped Password Policies

Directory Server can enforce policies globally, per subtree, or per user depending on configuration. Features may include:

- Password syntax/complexity and minimum length.
- Password history and expiration.
- Lockout after failed bind attempts.
- Account inactivation.
- Custom policies for specific user groups or entries.

Never carry an LDIF containing 389 DS policy attributes over to OpenLDAP or AD expecting identical behavior. Consult the documentation and admin CLI tools for your exact server version.

## 10. Comparing the Three Server Families

| Capability | OpenLDAP | Active Directory DS | 389 / Red Hat Directory Server |
| --- | --- | --- | --- |
| Common password attribute | **userPassword** | **unicodePwd** | **userPassword** (typical) |
| RFC 3062 Password Modify | Check `supportedExtension` on instance | Do not assume; AD has `unicodePwd` rules | Check `supportedExtension` on instance/version |
| Password policy | **ppolicy overlay** if installed/configured | Domain policy and FGPP/PSO | Global/local password policy |
| Password lockout | ppolicy operational state | `lockoutTime` + computed flags/policy | `passwordRetryCount`, `accountUnlockTime` |
| Account disable/inactivation | Depends on policy/ACL or custom schema | `userAccountControl` `ACCOUNTDISABLE` | `nsAccountLock` |
| Force password change | ppolicy attributes/policy | `pwdLastSet = 0` | `passwordMustChange`/policy per version |
| Policy response | Password Policy controls if supported | AD-specific diagnostics/controls | Policy controls/diagnostics per version |
| Reset permission | ACLs and server policy | `User-Force-Change-Password` control access right | ACIs/ACLs and policy |

**This table is an orientation guide**, not a guarantee that every version behaves identically. Always verify Root DSE, schemas, vendor documentation, and integration tests in your target environment.

## 11. Spring Data LDAP and Spring Security: Different Roles

**Spring Data LDAP** focuses on repositories, ODM, and entry access. It does not magically provide a portable password-change API across all directory servers simply via **repository.save(...)**.

**Spring Security LDAP** provides **LdapUserDetailsManager** for user details management and password changes. Its **changePassword(oldPassword, newPassword)** API operates on the current user from `SecurityContext`. This component belongs to Spring Security, not `LdapRepository`.

### 11.1. LdapUserDetailsManager and RFC 3062

`LdapUserDetailsManager` provides an option:

~~~java
manager.setUsePasswordModifyExtensionOperation(true);
~~~

When enabled, **changePassword(...)** uses the Password Modify Extended Operation. When disabled, it modifies the password attribute directly on the entry. **The default is false.** Before enabling it, verify the server supports RFC 3062 and is configured properly.

Per its Javadoc, when not using the extension:

- If **oldPassword** is provided, the manager may rebind as the user to perform the change under the user's own permissions.
- If **oldPassword** is null, the operation runs using the read/write context from `ContextSource`; this path can serve administrative resets when that identity is authorized.

Never let clients pass **oldPassword = null** to turn a self-service password change into an administrative reset. Authorization and actor identity must be enforced in the service layer.

### 11.2. Example Manager Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.security.ldap.userdetails.LdapUserDetailsManager;

@Configuration
public class DirectorySecurityConfiguration {

    @Bean
    LdapUserDetailsManager ldapUserDetailsManager(
            ContextSource contextSource) {
        LdapUserDetailsManager manager =
            new LdapUserDetailsManager(contextSource);

        manager.setUsePasswordModifyExtensionOperation(true);
        return manager;
    }
}
~~~

This example assumes the proper **Spring Security LDAP** dependency is present, `ContextSource` points to the right server, and Root DSE confirmed RFC 3062 support. When targeting AD with **unicodePwd**, do not assume enabling this extension automatically implements AD's UTF-16/quoted-value rules; build an adapter following AD's documented mechanism.

### 11.3. Never Store Passwords in ODM Entities

Avoid entities like:

~~~java
@Attribute(name = "userPassword")
private String password;
~~~

Passwords should never be loaded into object graphs, returned by APIs, logged, or serialized into caches. Use a dedicated password-management component and keep secrets over secure channels only for the minimal required lifetime.

## 12. Designing Adapters Based on Server Capabilities

An application supporting multiple directories should define a **business contract** and implement adapters per server capability.

~~~java
public interface DirectoryPasswordService {
    void changeOwnPassword(
        DirectoryIdentity currentUser,
        char[] oldPassword,
        char[] newPassword
    );

    void resetPassword(
        DirectoryIdentity targetUser,
        char[] newPassword,
        DirectoryOperator operator
    );
}
~~~

**DirectoryIdentity** and **DirectoryOperator** are illustrative domain types. Construct them from authenticated session/authorization contexts—never accept arbitrary DNs from callers.

### 12.1. Separating Capabilities

~~~java
public enum PasswordChangeMechanism {
    RFC3062_PASSWORD_MODIFY,
    ACTIVE_DIRECTORY_UNICODE_PWD,
    SERVER_SPECIFIC_ATTRIBUTE_MODIFY,
    UNSUPPORTED
}
~~~

Determine capabilities from verified and tested server configurations, potentially cross-checked with Root DSE **supportedExtension**. Never probe server behavior by trying real password writes against production and catching errors.

### 12.2. Account Status Contract

~~~java
public record DirectoryAccountStatus(
    boolean enabled,
    boolean locked,
    boolean passwordExpired,
    boolean mustChangePassword,
    boolean accountExpired
) {}
~~~

This is a domain DTO. OpenLDAP, AD DS, and 389 DS adapters read different underlying sources and map into it. If a server does not expose a state reliably, represent **unknown/not-supported** explicitly rather than guessing `false`.

### 12.3. Do Not Use an Attribute Name as Your Strategy

A configuration like:

~~~yaml
directory:
  password-attribute: userPassword
~~~

may suffice for some servers, yet falls short for AD. AD requires the **operation semantics**, encoding, and TLS requirements of `unicodePwd`. A real adapter needs at least:

- Separate change and reset mechanisms.
- Server-specific value encoding.
- Least-privilege permissions for change vs. reset.
- How to read password and account state.
- How to read active policies.
- Version-tested error mapping and tests.

## 13. Password Policies and Error Messages

Common policies:

| Policy | Effect |
| --- | --- |
| Minimum length | Rejects passwords that are too short |
| Complexity/syntax | Checks character classes or formatting rules |
| Password history | Prevents reusing previous passwords |
| Minimum age | Prevents changing passwords too frequently |
| Maximum age | Forces change once password expires |
| Failed bind threshold | Locks account after repeated failed authentications |
| Lockout duration | Automatically unlocks after a cooldown period |
| Grace authentication | Allows a limited number of logins after expiration |
| Must change | Forces change after reset or at next logon |

### 13.1. Result Codes Can Differ

| LDAP Result | Common Meaning | Notes |
| ---: | --- | --- |
| **0 success** | Change/reset succeeded | Report success only when the server returns success |
| **13 confidentialityRequired** | Channel lacks sufficient protection | Configure TLS or SASL encryption |
| **19 constraintViolation** | Policy/constraint rejected the request | May indicate password quality or lockout depending on server |
| **49 invalidCredentials** | Wrong old password or bind credentials | Do not leak overly specific failure details to end clients |
| **50 insufficientAccessRights** | Missing change/reset permission | Verify ACLs and control access rights |
| **53 unwillingToPerform** | Server rejects operation/policy | Inspect diagnostics and vendor documentation |
| **12 unavailableCriticalExtension** | Required extension/control unsupported | Verify server capabilities and version |
| **1 operationsError** | Operation processing failure | Inspect controlled server logs |

Never map one LDAP code globally to "weak password" across all products. For instance, some 389 DS versions return **constraintViolation (19)** on retry-limit lockouts, while AD may attach proprietary diagnostic data when password policy rejects a change.

### 13.2. Do Not Over-Expose Internal Policy Details

The API can inform users "The password does not meet policy requirements" or "Please contact support." Never return raw directory diagnostic strings if they reveal DC hostnames, DNs, OU layout, internal password policies, or operational details.

Internal logs should include:

- Request/trace ID.
- Operation type: user change vs. admin reset.
- Configured server type/version.
- LDAP result code and exception class.
- Processing duration and high-level outcome.

Never log `oldPassword`/`newPassword`, encoded `unicodePwd`, `userPassword` hashes, or raw request/response payloads containing secrets.

## 14. Security: TLS, Permissions, and Secret Handling

Password operations are the most sensitive path in directory integration:

1. **TLS:** use LDAPS or StartTLS with CA/hostname verification; never disable certificate checks.
2. **Bind identity:** user changes should run with appropriate identity/permissions; admin resets should use a least-privilege delegated identity.
3. **Authorization:** verify the caller is allowed to change their own password or holds a properly scoped reset role.
4. **No password readback:** never Search `userPassword`/`unicodePwd` to read passwords.
5. **Secret lifetime:** keep passwords in memory as briefly as possible; zero out char/byte buffers where feasible.
6. **No logs:** disable payload logging or redact sensitive fields in LDAP client/tracing layers.
7. **Rate limiting:** rate-limit change/reset requests to curb abuse; lockout alone does not stop all DoS attacks.
8. **Audit:** record who performed a reset, on which target, when, and the outcome—without logging secrets.
9. **Password encoder:** never pre-hash passwords with BCrypt/SCrypt before sending to LDAP if the server expects cleartext over a password operation so it can enforce policy and hash per its own storage rules.
10. **Connection pool:** never let one user's password or request controls leak to another operation; reset context state cleanly.

### 14.1. Never Change Passwords by Writing Arbitrary Hashes

Writing a **{SSHA}...** or **{PBKDF2}...** string directly into `userPassword` can bypass password quality checks or produce a scheme unsupported by the server. Use the recommended password operation or server policy mechanism. If a system must import pre-hashed credentials, establish a dedicated migration workflow with explicit schema/server support and post-import authentication tests.

### 14.2. Never Treat userAccountControl as an ACL

In AD, **PASSWD_CANT_CHANGE** is not enabled by flipping a bit in `userAccountControl`; it is an object-level permission. Likewise, a user's right to change their own password and a helpdesk agent's right to reset it are separate control access rights/ACLs. Reading and modifying state must follow server semantics rather than treating a bitmask as a universal authorization system.

## 15. Checking Account Status Without Triggering Lockout

When building admin screens, read account state via **read-only searches** or supported administrative APIs. Never probe whether a user is locked out by attempting Binds with fake passwords.

### 15.1. Questions to Answer

| Business Question | Data / Capability to Inspect |
| --- | --- |
| Is the account disabled? | AD `userAccountControl`; 389 `nsAccountLock`; server-specific mechanism |
| Is the account temporarily locked out? | AD `lockoutTime`/computed flags; OpenLDAP ppolicy; 389 lockout attributes |
| Has the password expired? | Effective policy + password change timestamp + server rules |
| Must the user change password? | AD `pwdLastSet`; OpenLDAP ppolicy; 389 policy |
| Has the account expired? | Account expiration, distinct from password expiry |
| Can the user change their own password? | ACL/control access right and policy |
| Can an admin reset the password? | Reset-specific ACL/control access right |

### 15.2. Querying the Right Server and DC

In AD, some state attributes are affected by DC locality and replication. When load-balancing across multiple DCs, reads from one DC may not immediately reflect a change made on another DC. For sensitive workflows, define the write endpoint, replication expectations, and authorized read sources.

Never collapse every "attribute not readable" case into `false`. ACLs may hide operational attributes, the server version may omit a field, or the adapter may not support it yet. **Unknown** is a far more valid state than a guess.

## 16. Testing Password Changes and Account Policies

Never test password lockouts, resets, or password history against production accounts. Create a **lab directory**, dedicated fixture users, test policies, and separate bind permissions.

### 16.1. General Test Matrix

| Test | Scenario | Expectation |
| --- | --- | --- |
| Valid password change | User sends valid old and new passwords | Success |
| Wrong old password | User sends incorrect old password | Password unchanged |
| New password violates policy | Too short / fails complexity / in history | Server rejects |
| Password reuse | Reuses a password from history | Server rejects if policy enabled |
| Admin reset | Helpdesk holds reset permission | Success |
| Unauthorized user tries reset | Calls reset API outside allowed scope | Application/LDAP rejects |
| Unencrypted channel | Password operation lacks confidentiality | Operation disallowed |
| Unsupported extension | Invokes RFC 3062 when server lacks support | Adapter reports capability error |
| Must change | Admin reset with force-change policy | Login flow prompts for change |
| Account disabled | Bind as disabled user | Authentication rejected |
| Lockout | Exceed failed bind threshold in lab | Server locks per policy |
| Unlock | Cooldown expires or admin unlocks | Bind succeeds again if other checks pass |
| Multi-DC | Change password on one DC, inspect another | Verify replication and convergence time |

### 16.2. Testing RFC 3062

1. Read Root DSE and verify OID **1.3.6.1.4.1.4203.1.11.1**.
2. Use a test account over a verified TLS connection.
3. Execute change with the valid old password.
4. Confirm the old password no longer binds and the new password binds.
5. Attempt an invalid old password; confirm the password stays unchanged.
6. Attempt a policy-violating password; inspect the result code and response control.
7. Verify no passwords appear in logs or traces.

Avoid repeated failed-password attempts against the same test user when lockout policy is active; each failure increments the counter and may lock the test account.

### 16.3. Testing AD unicodePwd

In an AD lab:

- Verify LDAPS/SASL encryption and the certificate chain.
- Test user change with **DELETE old + ADD new** in one ModifyRequest.
- Test admin reset with **REPLACE new** under delegated reset rights.
- Confirm `unicodePwd` cannot be read via Search.
- Confirm **pwdLastSet = 0** forces a change at next logon per policy.
- Test disable/enable via **ACCOUNTDISABLE** while preserving all other bits.
- Test lockout via computed flags and lockout duration.

Never overwrite UAC bits with a hardcoded integer without preserving existing flags.

### 16.4. Testing OpenLDAP ppolicy

In an OpenLDAP lab:

- Verify the ppolicy schema, module, and overlay are loaded.
- Test both the default policy and per-entry policies if present.
- Test minimum length, password history, expiration, and grace authentication.
- Test lockout after failed binds, followed by configured unlock.
- Inspect Password Policy Response Controls if enabled on client/server.
- Confirm passwords are hashed according to the expected storage scheme.

If the overlay is not enabled, do not expect `pwd*` attributes to enforce policies on their own.

### 16.5. Testing 389 Directory Server

In a 389 DS lab:

- Inspect global/local password policies with the version-appropriate admin tools.
- Test `passwordRetryCount`, `retryCountResetTime`, and `accountUnlockTime`.
- Test **nsAccountLock** independently of failed-bind lockout.
- Verify password history, expiration, and temporary password rules if enabled.
- Inspect account state after policy changes.

## 17. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| RFC 3062 returns `unavailableCriticalExtension` | Server does not support Password Modify | Check `supportedExtension` and pick the proper adapter |
| RFC 3062 returns `confidentialityRequired` | Channel lacks confidentiality protection | Use LDAPS/StartTLS or supported SASL encryption |
| User change returns `invalidCredentials` | Wrong old password or invalid bind identity | Check session and old password; avoid rapid retries |
| Admin reset returns `insufficientAccessRights` | Missing reset password permission | Grant properly scoped delegated reset rights |
| OpenLDAP rejects password despite sufficient length | ppolicy quality/history/syntax check | Inspect active policy and response control |
| OpenLDAP does not lock after failed attempts | ppolicy overlay not enabled or `pwdLockout` off | Verify overlay and policy configuration |
| AD rejects `unicodePwd` | Bad TLS, encoding, quoting, change/reset op, or rights | Verify UTF-16LE, BER OCTET STRING, op semantics, and ACLs |
| AD omits `unicodePwd` in Search | Intentional by design | Never use Search to verify passwords |
| AD reports password expired | `pwdLastSet` / policy | Check force-change flag and password age |
| AD reports account disabled | `ACCOUNTDISABLE` in `userAccountControl` | Inspect account lifecycle |
| AD account still locked despite non-zero `lockoutTime` | Lockout duration / computed state | Evaluate state per server policy and elapsed time |
| 389 DS returns `constraintViolation` after failed binds | Lockout policy blocking binds | Inspect `passwordRetryCount`/`accountUnlockTime` and policy |
| 389 DS rejects bind even with right password | `nsAccountLock` or policy inactivation | Check account state and unlock privileges |
| Spring Security does not use RFC 3062 | Default setting is `false` | Enable only after verifying server support |
| `LdapUserDetailsManager` writes wrong attribute on AD | Adapter using generic `userPassword` path | Implement dedicated `unicodePwd` strategy |
| Test account locked unexpectedly | Failed-bind test exceeded threshold | Reset/unlock via admin procedure in lab |
| App reports password changed, yet user cannot log in | Read replica lag, disabled/locked user, or wrong bind path | Check target DC/server, account state, and replication |

### 17.1. Safe Error Logging

Never log passwords, Base64/BER payloads, `unicodePwd` byte arrays, `userPassword` hashes, or bind credentials. Log the **LDAP result code**, operation type, server family, trace ID, and a standardized business error code. Keep any detailed diagnostic messages in restricted internal logs with sensitive data scrubbed.

## 18. Pre-Deployment Checklist

~~~text
[ ] Server family and version identified
[ ] Root DSE capabilities checked (if using RFC 3062)
[ ] Password change and admin reset separated into distinct flows
[ ] TLS/SASL confidentiality and certificate validation enabled
[ ] Bind identity holds least privilege for the specific operation
[ ] Effective password policy verified
[ ] Account disabled / locked / expired / must-change states distinguished
[ ] Passwords never mapped into repository entities/DTOs
[ ] Secrets and protocol payloads excluded from logs
[ ] Error mapping does not leak internal details
[ ] Integration tests run on a lab directory of the target server family
[ ] Retry and lockout behavior bounded and controlled
[ ] Read/write DCs and replication expectations documented
~~~

## 19. Hands-On Practice

Set up an isolated lab environment. If only one directory type is available, complete the applicable steps and note which capabilities are absent.

1. Use `ldapsearch` to read Root DSE and inspect **supportedExtension**; record whether the server supports RFC 3062.
2. Create a lab user with its own bind identity; perform a password change via RFC 3062 if supported.
3. Configure a test password policy: minimum length, history, and lockout threshold.
4. Submit a policy-violating password; inspect the result code and policy response if returned.
5. Test both user change and admin reset; document identity and permission differences.
6. On OpenLDAP, enable the ppolicy overlay in the lab and read operational attributes after a few failed binds.
7. On AD, inspect disablement via `userAccountControl`; distinguish `pwdLastSet`, `lockoutTime`, and `accountExpires`.
8. On AD, test user change and admin reset using `unicodePwd` in an LDAPS lab—never against production accounts.
9. On 389 DS, observe `passwordRetryCount`/`accountUnlockTime` and `nsAccountLock`.
10. Implement a `DirectoryPasswordService` interface and an adapter for your available server; keep vendor logic out of repositories.
11. Write an integration test verifying the old password is rejected, the new password works, and no passwords leak into logs.
12. Write a short report detailing which status attributes are readable, which are computed/operational, and which permissions are required for resets.

## 20. Review Questions and Takeaways

### 20.1. Review Questions

1. What is the difference between a **user password change** and an **administrative password reset**?
2. Which OID does RFC 3062 use, and how does a client verify server support via Root DSE?
3. Why must the Password Modify Extended Operation run over a channel with confidentiality protection?
4. Why might one server use `userPassword` while AD uses `unicodePwd`?
5. Why can you not Search `unicodePwd` to read a password?
6. Which two modifications does an AD user password change require in the same ModifyRequest?
7. Which operation does an AD admin reset use, and what permission is required?
8. Is `userAccountControl` a bitmask or a boolean? Why should you never overwrite it with a fixed integer?
9. Distinguish `ACCOUNTDISABLE`, `lockoutTime`, `pwdLastSet`, and `accountExpires`.
10. Is the OpenLDAP ppolicy overlay a core LDAP feature standardized by a current RFC?
11. Are `pwdAccountLockedTime` and `passwordRetryCount` portable across all LDAP servers?
12. What are the differences between OpenLDAP ppolicy and 389 DS password policies?
13. How does Spring Security `LdapUserDetailsManager` relate to Spring Data LDAP repositories?
14. Why should `setUsePasswordModifyExtensionOperation` only be enabled after verifying server support?
15. How should an application represent account state when a server does not expose a given attribute?

### 20.2. Takeaways

LDAP offers a shared password-change mechanism via **RFC 3062**, but the server must support it and clients should verify **supportedExtension**. The operation does not protect passwords on its own; TLS/SASL confidentiality is mandatory. **OpenLDAP** commonly uses **userPassword** and can enforce policies with the **ppolicy overlay**; **Active Directory** relies on the special rules of **unicodePwd**, **userAccountControl**, **pwdLastSet**, **lockoutTime**, and domain/PSO policies; **389 Directory Server** uses its own policies alongside attributes like **passwordRetryCount**, **accountUnlockTime**, and **nsAccountLock**.

**Changing a password, resetting a password, forcing a change, lockout, disablement, and account expiration are separate states and operations.** Spring Data LDAP handles entry access; password management requires server-appropriate APIs and adapters. Never read or log passwords, never modify operational/computed attributes arbitrarily, and never collapse every status into a single `enabled` boolean. Always verify capabilities, permissions, policies, and integration tests on the target directory.

## References

- [RFC 3062 — LDAP Password Modify Extended Operation](https://www.rfc-editor.org/rfc/rfc3062.html): OID, request/response fields, supportedExtension, and security requirements.
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): Bind, Modify, Extended Operation, and LDAP result codes.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html): TLS, SASL, and securing LDAP authentication.
- [OpenLDAP 2.6 Administrator's Guide — Password Policies](https://www.openldap.org/doc/admin26/overlays.html#Password_Policies): ppolicy overlay, password quality, history, expiry, grace login, and lockout.
- [389 Directory Server — Password Reset and Lockout](https://www.port389.org/docs/389ds/howto/howto-passwordreset.html): passwordRetryCount, retryCountResetTime, and accountUnlockTime.
- [Red Hat Directory Server — Account Lockout Policy](https://docs.redhat.com/en/documentation/red_hat_directory_server/13/html/security_and_access_control/managing-access-control): account lockout and operational attributes.
- [Red Hat Directory Server — User Management and Authentication](https://docs.redhat.com/en/documentation/red_hat_directory_server/13/html/security_and_access_control/user-management-and-authentication): global password policies and account policies.
- [Microsoft — Change Windows Active Directory and LDS user password through LDAP](https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/change-windows-active-directory-user-password): unicodePwd, user change, and administrative reset.
- [Microsoft MS-ADTS — unicodePwd](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/6e803168-f140-4d23-b2d3-c3a8ab5917d2): UTF-16/BER rules, TLS/SASL, and change/reset permissions.
- [Microsoft — UserAccountControl flags](https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/useraccountcontrol-manipulate-account-properties): bit flags and account status.
- [Microsoft — msDS-User-Account-Control-Computed](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/b80798ae-1f8c-4d30-9d80-a1f3281e96e2): how AD DS computes lockout and password expired flags.
- [Microsoft — pwdLastSet](https://learn.microsoft.com/en-us/windows/win32/adsi/user-must-change-password-at-next-logon): rules requiring password change at next logon.
- [Microsoft — Configure Fine-Grained Password Policies](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/get-started/adac/fine-grained-password-policies): PSOs and policies applied per user/group.
- [Microsoft — User Account Control Bits](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/dd302fd1-0aa7-406b-ad91-2a6b35738557): definitions of `userAccountControl` bits.
- [Spring Security — LdapUserDetailsManager API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/userdetails/LdapUserDetailsManager.html): changePassword and Password Modify Extension option.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): Modify and accessing directories from Java.

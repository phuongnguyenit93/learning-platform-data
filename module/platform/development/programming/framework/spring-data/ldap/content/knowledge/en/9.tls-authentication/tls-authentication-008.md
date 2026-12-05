# Distinguishing Wrong Passwords, Locked Accounts, and Expired Accounts

In the **TLS and Authentication** chapter of **SPRING_DATA_LDAP**, a failed LDAP login can stem from many causes: the user entered the wrong password, the account was locked after repeated failed attempts, the password expired, the account reached its expiration date, or an administrator disabled the account. These cases may require different handling flows, yet **not every LDAP server returns a distinct, complete error code for every state**.

A typical scenario: an application uses Spring Security LDAP to authenticate employees. A user enters the right username but the wrong password several times. The directory enforces an account lockout policy. On the next attempt, the Bind continues to fail. If the application only records "wrong password" and retries automatically, it can prolong the lockout state. If the application publicly replies "this account exists but is locked," an attacker can use that signal to enumerate valid accounts.

Therefore, you must separate **the LDAP Bind result**, **password state**, **account lifecycle state**, and **the application's display decision**. LDAP result code `49 invalidCredentials` usually only indicates that the credentials were not accepted; the server may provide further details via response controls or vendor-specific diagnostic data. How this is represented depends on the product, schema, configuration, and access permissions.

**Objectives:** distinguish wrong passwords, account lockout, password expiration, account expiration, and disabled accounts; understand LDAP codes and additional signals in OpenLDAP/Active Directory; handle Binds through JNDI/Spring Security; design messages that avoid account enumeration; protect TLS/credentials; and test each state using an appropriate test directory.

## 1. First, Distinguish Five States

These concepts are often lumped together as "account error," yet their operational meanings differ:

| State | What Happened? | Who / What Mechanism Usually Causes It? | Remediation |
| --- | --- | --- | --- |
| **Wrong password** | The secret submitted by the user does not match the credential accepted by the directory | User typo, client sent wrong secret, credential rotated | Allow bounded retries; never log passwords |
| **Account locked** | Directory temporarily or strictly rejects auth under a lockout policy | Failed Bind count, administrator, or protective mechanism | Wait out lockout duration or follow authorized unlock process |
| **Password expired** | Account may still exist/be enabled, but the credential exceeded max age under password policy | Password age policy | Route to a secure password-change flow |
| **Account expired** | Account lifecycle date/condition has elapsed | IAM admin, contract end date, account policy | Require owner/admin renewal or reprovisioning |
| **Account disabled** | Account turned off by admin or policy | Administrator, offboarding flow, incident response | Approved reactivation workflow |

There are also **must change/reset password**, logon-hour restrictions, workstation/client restrictions, stronger-TLS requirements, and states not yet permitted to Bind. They must not be collapsed into "wrong password."

```mermaid
flowchart TD
    A["User submits credentials"] --> B["LDAP Bind over TLS"]
    B --> C{"Server accepts Bind?"}
    C -->|Yes| D["Authentication succeeds"]
    C -->|No| E{"Reliable extra state available?"}
    E -->|No| F["Unclassified authentication failure"]
    E -->|Yes| G{"Internal classification"}
    G --> H["Invalid credentials"]
    G --> I["Account locked"]
    G --> J["Password expired / must change"]
    G --> K["Account expired / disabled"]
    G --> L["Policy, TLS, or other restriction"]
    H --> M["Safe public response"]
    I --> M
    J --> M
    K --> M
    L --> M
    F --> M
```

**Do not infer state solely from a generic "Bind failed" message.** You need server-confirmed data, the right Bind identity, and the exact directory serving the request.

## 2. LDAP Bind and Result Code 49

LDAP verifies credentials using the **Bind operation**. With simple Bind, the client sends a Bind DN and password; the server returns a BindResponse. When credentials are rejected, a common result code is:

```text
49  invalidCredentials
```

This code **does not exclusively mean the user mistyped their password**. Depending on the directory, the same code 49 can cover a non-existent username, wrong password, locked account, expired password, disabled account, or other authentication conditions. A server may intentionally avoid distinguishing them to limit account enumeration.

### 2.1. Easily Confused LDAP Codes

| Code | Name | General Meaning | Do Not Conclude |
| ---: | --- | --- | --- |
| **0** | `success` | Operation succeeded | Does not mean user has all application permissions |
| **8** | `strongerAuthRequired` | Stronger authentication mechanism/level required | Not a wrong password |
| **13** | `confidentialityRequired` | Connection confidentiality required | Not a locked account |
| **32** | `noSuchObject` | DN/base does not exist or is invisible per server policy | Does not always prove user does not exist anywhere in directory |
| **49** | `invalidCredentials` | Bind credentials rejected | Does not uniquely distinguish wrong password/locked/expired |
| **50** | `insufficientAccessRights` | Insufficient permissions for the operation | Does not mean wrong password |
| **51** | `busy` | Server reports busy | Not password expired |
| **52** | `unavailable` | Server reports service unavailable | Not account expired |
| **53** | `unwillingToPerform` | Server refuses due to condition/policy | Does not by itself prove account locked |

TLS handshake failures, DNS failures, TCP refusals, and timeouts before receiving an LDAP response **do not necessarily have an LDAP result code**. Never turn every connection exception into code 49 or "wrong password."

### 2.2. Why Doesn't LDAP Always Return Detailed Errors?

If the server explicitly responds:

```text
user does not exist
password is wrong
account is locked
account is expired
```

then a login endpoint becomes an **enumeration** tool: an attacker can probe usernames in bulk to learn which exist, which are active, and which are locked. Some directories therefore return a uniform authentication failure across multiple states.

The application should separate two layers of information:

- **Public information:** a generic message that neither confirms username existence nor leaks internal state.
- **Internal operational information:** verified error codes/controls/diagnostics stored only in access-controlled logs or audits.

Never trade away security just to display an overly detailed "friendly" error message.

## 3. Wrong Password: Invalid Credentials

When a user enters the wrong password:

1. The application resolves the DN/identity per the designed login flow.
2. The client performs Bind over verified TLS.
3. The server compares credentials using its authentication mechanism.
4. On mismatch, Bind fails; typically result code 49.
5. The server may update its failed-attempt counter or policy state.

Wrong passwords can come from:

- User typo or entering an old password.
- Application sending the wrong secret due to encoding, trimming, character conversion, or configuration bugs.
- User recently changed their password elsewhere while a session/client still holds old credentials.
- Service account secret rotated without synchronized deployment updates.
- Wrong username/DN resolved, causing a valid password to be tested against the wrong identity.

### 3.1. Never Automatically Retry Bind with the Same Password

A loop like this is very dangerous:

```java
while (bindFailed) {
    tryBindAgain(username, password);
}
```

If the server enforces a lockout policy, each failed Bind increments the failure counter, causing an actual account lockout. Infinite retries also amplify load and create denial-of-service conditions.

Rules:

- One login request executes only the Bind attempts needed for a single authentication.
- Never automatically retry with the same credentials after `invalidCredentials`.
- Rate limit per account and source at the application layer, accounting for NAT/proxies and accidental cross-user lockouts.
- Never log passwords, tokens, or full Bind requests.
- When a service account secret is wrong, fix the secret/configuration via secret management rather than asking users to reset personal passwords.

### 3.2. Never Trim or Transform Passwords Arbitrarily

Passwords are sensitive data that can contain leading/trailing spaces or Unicode per system policy. Never blindly call:

```java
password = password.trim();
password = password.toLowerCase();
```

before Bind. Mutating the string can turn a valid password into a wrong one. Only apply encoding/conversions matching the credential source contract; never guess charsets.

## 4. Locked Account

Account lockout defends against password guessing and protects identities. The directory may lock an account when failed authentication attempts exceed a threshold, within a window, or until an administrator unlocks it.

Example policy:

```text
Maximum failed binds: 5
Observation window:   15 minutes
Lockout duration:     20 minutes
Unlock by:            expiry or authorized administrator
```

These values are illustrative only; **there is no universal LDAP threshold**. Policies may be scoped by domain, user, password policy, IP, or identity provider mechanism.

### 4.1. Lockout Differs from Wrong Password

| Wrong Password | Account Locked |
| --- | --- |
| Current attempt's credential does not match | Directory rejects due to lock state |
| May increment the failure counter | Can continue rejecting even when the user enters the right password |
| Resolves once the user enters the right password | Typically requires waiting for lockout expiry or an unlock workflow |
| Does not imply the account is locked | Distinct policy state when confirmed by an authoritative signal |

A user may **enter the right password after the account is locked**, yet Bind still fails. If the application keeps saying "wrong password," the user keeps retrying and may extend the lockout or file misdirected support tickets.

### 4.2. Be Careful with Counters and Lock State

Do not treat `badPwdCount` or a similar attribute as absolute proof that an account is currently locked:

- Counters may reflect timing/replication lag.
- The server may hide the attribute from normal read accounts.
- Active lock state can depend on timestamps, lockout duration, and calculation rules.
- Some servers expose state only via response controls or diagnostics.

For AD, `lockoutTime` and related computed attributes carry specific semantics. For OpenLDAP ppolicy, `pwdAccountLockedTime` belongs to the policy overlay. Do not assume both models share identical read/write rules.

### 4.3. Unlocking Is Not the Login Endpoint's Job

Never clear `pwdAccountLockedTime` or reset `lockoutTime` merely because a user clicked "Try logging in again." Unlocking is a risky administrative action and must follow:

- Verification of the requester's identity through an appropriate support channel.
- Specific administrative authorization for the operator.
- Auditing of who unlocked, when, and why.
- No disclosure of account state to unauthorized parties.
- If an attack is suspected, review source IPs, attempt counts, and incident response policy.

## 5. Password Expiration and Account Expiration Are Two Different Things

### 5.1. Password Expired

A password expires when the credential exceeds its maximum age under password policy or the server marks it for change. The account may still exist and remain enabled. The server may:

- Reject Bind with code 49.
- Return a password-policy response control.
- Allow a limited number of grace Binds per policy.
- Require the client to change the password through a separate flow.
- Require changing the password before allowing application access.

### 5.2. Account Expired

Account expiration is a lifecycle state: contract end date, access end date, or an expiration timestamp managed by the directory/IAM has passed. It **differs** from password expiration. Changing the password does not renew an expired account.

### 5.3. Disabled

A disabled account is an administrative/policy action turning off the account. A disabled account might not have an expired password, might not be locked out, and might not have reached an account expiry date. It is an independent state.

### 5.4. Must Change Password

An account may require changing its password at next login after an administrator reset. This state differs from "password exceeded max age" across many systems. Some servers return specific signals like `changeAfterReset` or vendor diagnostics; the client needs a matching credential-change flow.

| State | Does Changing Password Fix It? | Is Another Action Needed? |
| --- | --- | --- |
| Wrong password | Possibly, if user uses the right current credential | No, if just a typo |
| Account locked | Not necessarily | Wait out lockout or authorized unlock |
| Password expired | Usually requires changing password | Secure password change/reset flow |
| Account expired | **No** | Renew/reactivate account via IAM |
| Disabled | **No** | Administrator must re-enable per policy |
| Must change password | Yes, via mandatory flow | May require old password, reset token, or admin privilege |

## 6. OpenLDAP: Password Policy Overlay and Response Controls

OpenLDAP can enforce password policies via the **ppolicy overlay**. When configured, the overlay can apply rules such as:

- Maximum password age (`pwdMaxAge`).
- Warning period before expiration (`pwdExpireWarning`).
- Allowed failed authentication attempts (`pwdMaxFailure`).
- Lockout duration (`pwdLockoutDuration`).
- Whether to lock after failures (`pwdLockout`).
- Grace authentication limit (`pwdGraceAuthNLimit`).
- Mandatory password change after reset (`pwdMustChange`, `pwdReset`).

These are attributes/settings of the OpenLDAP ppolicy implementation; **not every LDAP server has them**, and not every OpenLDAP deployment enables the overlay.

### 6.1. Password Policy Request/Response Control

OpenLDAP ppolicy can use the password-policy control with OID:

```text
1.3.6.1.4.1.42.2.27.8.5.1
```

The client attaches the appropriate request control to Bind; the server may return a response control indicating policy warnings/errors. Fields may include:

| Response Info | Meaning |
| --- | --- |
| `timeBeforeExpiration` | Time remaining before password expires |
| `graceAuthNsRemaining` | Remaining grace authentications, if supported by policy |
| `passwordExpired` | Password has expired |
| `accountLocked` | Account is locked |
| `changeAfterReset` | Password must be changed after reset |
| `passwordModNotAllowed` | Password modification not permitted under current conditions |
| `insufficientPasswordQuality` | New password fails quality policy |
| `passwordTooShort` / `passwordTooYoung` | Violates minimum length or minimum age |
| `passwordInHistory` | New password matches forbidden history |

Exact enum/encoding details follow the overlay version's implementation and docs. **Do not assume the response control is always present**: the server may not enable ppolicy, the client may not request the control, ACLs or Bind paths may differ, or the provider may not expose response controls as expected.

### 6.2. A Password Policy Warning Is Not Necessarily a Bind Failure

A Bind can succeed while the response control warns that the password is about to expire or only a few grace authentications remain. The application must distinguish:

```text
Bind resultCode = success
Password policy response = warning

Different from:
Bind resultCode = invalidCredentials
Password policy response = error (e.g. passwordExpired)
```

Do not automatically turn a warning into a login failure when policy allows sign-in. Conversely, do not ignore `passwordExpired` or `changeAfterReset` if the application requires users to change passwords before accessing resources.

### 6.3. Ppolicy Attributes Are Not a Universal API

OpenLDAP may store/maintain attributes such as `pwdAccountLockedTime`, `pwdFailureTime`, `pwdChangedTime`, `pwdReset`, or `pwdPolicySubentry`. However:

- They may be operational attributes or protected by ACLs/schema.
- Normal read accounts may not see them.
- Never edit lockout fields directly to bypass policy.
- `pwdAccountLockedTime` reflects lock state under the overlay, not an account expiration date.
- Account lifecycle expiry may be managed by an IAM/custom schema rather than ppolicy.

**Never write generic code assuming "if LDAP has pwdAccountLockedTime, every server follows the same rules."** Only use them in an adapter targeting a verified directory.

## 7. Active Directory: Code 49 and Diagnostic Subcodes

Active Directory commonly returns LDAP result code `49 invalidCredentials` for many Bind errors. Inside the diagnostic message, AD may include a `data` section with an **AD-specific subcode**. Common examples:

| Diagnostic Data | Common Meaning in AD | Distinction |
| --- | --- | --- |
| `525` | User not found | Does not confirm wrong password |
| `52e` | Invalid credentials | Typically invalid username/password |
| `52f` | Account restriction | Inspect restriction conditions |
| `530` | Not permitted to log on at this time | Logon-hours restriction |
| `531` | Not permitted to log on at this workstation | Workstation restriction |
| `532` | Password expired | Password expiry, not account expiry |
| `533` | Account disabled | Account is disabled |
| `701` | Account expired | Account reached expiration date |
| `773` | User must change password | Typically appears after password reset |
| `775` | Account locked | Account is locked out |

These values are **Active Directory diagnostic subcodes**, not standard LDAP result codes. They typically appear in the response diagnostic string; not every client/provider exposes them identically. Never use this table to classify OpenLDAP or another directory.

### 7.1. AD Subcodes Are Not HTTP Status Codes

A failed Bind may be observed as:

```text
LDAP result code: 49 (invalidCredentials)
Diagnostic: ... data 775, ...
```

This is **an LDAP Bind failure with AD supplemental diagnostics**. `775` is not a standalone LDAP result code to map straight into HTTP 775. Likewise, `532` is not a universal HTTP "password expired" code across all systems.

### 7.2. AD Attributes Related to Account State

AD exposes attributes such as:

| Attribute | Role | Caution |
| --- | --- | --- |
| `userAccountControl` | Account status/config bitmask, including disabled flag | Not all states are simple flags readable from this value alone |
| `accountExpires` | Account expiration timestamp in AD time format | Special sentinel values mean never expires; must decode Windows FILETIME accurately |
| `lockoutTime` | Lockout timestamp | A non-zero value alone does not prove the account is currently locked |
| `badPwdCount` | Wrong-password counter in AD context | Carries DC/replication/policy semantics; do not use as standalone proof |
| `pwdLastSet` | Timestamp when password was last set; special values require change | Not the same as account expiry |
| `msDS-User-Account-Control-Computed` | Computed status flags, depending on rights/server | Must read per bit flags and AD specification |

In AD, the disabled flag in `userAccountControl` is typically `ACCOUNTDISABLE` (bit `0x0002`). Lockout, expiration, and must-change-password states follow their own attributes/rules. **Never decode full account state with a naive string comparison or a single bit check**.

### 7.3. Account Expiry Uses FILETIME

AD's `accountExpires` may be represented as a 64-bit integer in Windows FILETIME (100-ns intervals since 1601 UTC). Certain special values signify "never expires," depending on schema/implementation. Therefore:

- Do not parse `accountExpires` as Unix epoch seconds.
- Do not compare against ISO date strings.
- Do not treat `0` or sentinel values as a 1601 date meaning the account expired.
- Use verified conversion libraries/logic and test sentinel values.

**You do not need to read every AD attribute just to handle a Bind failure.** Query account status attributes only when the application has authorization and an approved use case; Bind responses/diagnostics may suffice for internal classification.

## 8. Account Expired, Password Expired, and Disabled in Application Logic

A domain layer can model the states the application needs to distinguish:

```java
public enum DirectoryAuthenticationState {
    AUTHENTICATED,
    INVALID_CREDENTIALS,
    ACCOUNT_LOCKED,
    PASSWORD_EXPIRED,
    PASSWORD_CHANGE_REQUIRED,
    ACCOUNT_EXPIRED,
    ACCOUNT_DISABLED,
    ACCOUNT_RESTRICTED,
    DIRECTORY_UNAVAILABLE,
    TLS_FAILURE,
    UNKNOWN_FAILURE
}
```

This is an **application enum**, not a list of LDAP result codes. Never assign a granular state without an authoritative source:

| Observed Source | What Can Be Concluded? |
| --- | --- |
| Only LDAP code 49 | Authentication failed; specific cause is **UNKNOWN** unless the server gives trustworthy detail |
| LDAP code 49 + verified AD diagnostic subcode | Can classify via internal AD mapping |
| BindResponse with properly decoded ppolicy response control | Can classify warning/error per configured OpenLDAP policy |
| Search shows disabled flag / account expiry | Reflects only readable attributes at query time; must verify semantics, replication, and permissions |
| TLS handshake exception | TLS failure, not wrong password |
| Connect timeout / DNS failure | Directory dependency/transport failure, not account locked |

### 8.1. Do Not Parse Diagnostic Messages Arbitrarily

Never write:

```java
if (exception.getMessage().contains("775")) {
    state = DirectoryAuthenticationState.ACCOUNT_LOCKED;
}
```

Exception strings can vary across JDKs, LDAP providers, server locales, proxies, or Spring LDAP exception wrapping. A string containing `775` could also be unrelated data rather than an AD subcode.

If AD classification is required:

1. Enable the adapter only for a **directory confirmed to be Active Directory**.
2. Extract the LDAP result code and diagnostic data from a reliable provider response source.
3. Parse against verified diagnostic syntax rather than ad-hoc regexes on public messages.
4. Version/endpoint-scope the mapping with an `UNKNOWN_FAILURE` fallback.
5. Never return raw diagnostics to HTTP clients.

If OpenLDAP ppolicy classification is required, decode the **response control** by exact OID/BER via a supporting LDAP library rather than guessing from exception messages.

## 9. Spring Security LDAP: User Bind and Service Bind Are Two Different Identities

Applications commonly have at least two kinds of LDAP connections:

1. **Service Bind:** the application uses a service account to search user DNs, read groups, or perform directory operations.
2. **User Bind:** the application authenticates the user with the DN/password they supplied.

These two identities serve distinct roles:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant APP as Spring Security
    participant DIR as LDAP server
    APP->>DIR: Search DN by username (service Bind if configured)
    DIR-->>APP: User DN, subject to ACLs
    APP->>DIR: Bind with user DN + user password
    DIR-->>APP: BindResponse (success or failure)
    APP->>DIR: Group lookup (service Bind or configured strategy)
    DIR-->>APP: Group data per schema/ACL
    APP-->>U: Authentication result + application policy
```

A Spring Boot configuration:

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=ldap-reader,ou=services,dc=example,dc=org
    password: ${LDAP_SERVICE_BIND_PASSWORD}
```

When configured this way, these properties define the **service Bind** used by `ContextSource`. They are not the logging-in user's password. In a Bind authentication flow, Spring Security can resolve the user DN and then attempt a Bind using the user's credentials.

### 9.1. Service Bind Errors Differ from User Bind Errors

| Scenario | Impact | Handling |
| --- | --- | --- |
| User enters wrong password | Only that user's login attempt fails, per policy | Generic login response; no blind retries |
| User account locked | Directory rejects user Bind | Support/unlock flow per policy |
| Service account password wrong/expired | Search or group lookup may fail for **many users** | Fix secret/config and monitor dependency |
| Service account locked/disabled | Entire application may lose ability to resolve users/authorities | Service credential incident; do not ask individual users to change passwords |
| TLS certificate error | LDAP connection cannot be established securely | Fix truststore/certificate/hostname; no downgrade |

If all users suddenly fail to log in after a secret rotation, do not conclude every user account was locked en masse. Check the **service Bind** and connectivity first.

### 9.2. Exception Mapping Is Not Uniform Across Versions

Spring Security LDAP includes components such as `LdapAuthenticationProvider`, `BindAuthenticator`, and `DefaultLdapAuthoritiesPopulator`. However, do not assume every version/provider automatically translates:

```text
AD data 775 -> LockedException
AD data 532 -> CredentialsExpiredException
AD data 701 -> AccountExpiredException
```

into the corresponding Spring Security exceptions. Translation depends on the authenticator, JNDI/provider, server diagnostics/response controls, and custom code. Many Bind paths emit only a generic authentication error on `invalidCredentials`.

If the application needs detailed statuses:

- Build a **per-server adapter** to parse reliable response controls/diagnostics.
- Classify only with evidence; if only code 49 exists, keep `INVALID_CREDENTIALS` or `UNKNOWN_FAILURE` per contract.
- Keep internal state separate from public exceptions/responses.
- Never synthesize `LockedException` solely because a message contains the word "locked."

## 10. Designing Login Messages to Prevent Account Enumeration

An interface can be exploited if it displays:

```text
Username does not exist
Wrong password
Account is locked
Account has expired
```

to unauthenticated callers. Attackers can test usernames in bulk to discover which employees exist, left the company, or are locked out.

### 10.1. Public Responses Should Be Uniform

Example:

```text
Unable to sign in with the provided credentials.
If you need assistance, please use the organization's account support channel.
```

This message neither confirms whether the username exists, whether the password was right, nor what state the account is in.

Internally, you can log a classified event:

```json
{
  "event": "directory_authentication_failed",
  "directory_id": "corp-directory",
  "bind_type": "user",
  "classification": "ACCOUNT_LOCKED",
  "ldap_result_code": "49",
  "provider_detail_available": true,
  "outcome": "rejected"
}
```

This is an **application-defined log schema**. Never put usernames/DNs/passwords/raw diagnostics into metric labels; if audits require a user identifier, use a secured log store with an appropriate retention policy.

### 10.2. Do Not Leak State via HTTP Status Codes or Timing

If a missing user returns HTTP 404, wrong password returns 401, locked account returns 423, and expired account returns 410, the endpoint leaks state through response codes. Large processing-time differences between states can also become a side channel.

For public login endpoints:

- Use a generic response per the authentication contract.
- Minimize observable timing discrepancies where reasonable; avoid injecting huge artificial delays that invite DoS.
- Rate limit and monitor for credential stuffing.
- Never let clients run parallel Bind variants to "probe" account state.
- Handle detailed unlock/password-change workflows through identity-verified channels.

## 11. Password Change/Reset: Do Not Confuse with Re-Login

When a password has expired or must change after a reset, the application must transition to a directory-appropriate **credential-change flow**:

1. Determine whether the server supports Password Modify Extended Operation or a proprietary mechanism.
2. Use verified TLS; never send new passwords over plaintext connections.
3. Verify whether the caller is authorized to change their own password or reset someone else's.
4. Respect old-password requirements, password quality, history, minimum age, and reset policies.
5. Never log old/new passwords, `requestValue`, or LDIF payloads containing secrets.
6. After a successful change, manage sessions/tokens and require re-authentication per policy.

### 11.1. RFC 3062 Password Modify

The LDAP Password Modify Extended Operation has OID:

```text
1.3.6.1.4.1.4203.1.11.1
```

It defines a dedicated request to change passwords per server capability. OpenLDAP can support this alongside password policy. However, **never assume every LDAP server supports RFC 3062** or handles resets and self-changes identically.

### 11.2. Active Directory Uses Its Own Mechanism

AD typically updates the `unicodePwd` attribute under strict security and encoding rules over a protected connection (TLS/LDAPS or a supported equivalent channel). Do not copy RFC 3062 Password Modify code to AD and expect it to work.

Resetting someone else's password vs. changing one's own password may require different permissions. Use supported APIs/libraries, check reset privileges, enforce TLS, and test against an AD test domain.

### 11.3. Do Not Use `repository.save` Arbitrarily to Change Passwords

`@Attribute(name="userPassword")` or `@Attribute(name="unicodePwd")` is merely a Java mapping if declared; it does not replace directory password policies or APIs. Passwords may be hashed/compared/set via specialized mechanisms, and AD `unicodePwd` is binary/quoted UTF-16LE data governed by product rules.

**Never**:

- Read password hashes and return them in a DTO.
- Log password attributes or LDIF modification requests.
- Call `save(entity)` with a null password because a projection omitted the field.
- Write an arbitrary hash string into `userPassword` without understanding schemes/schema.
- Skip TLS just to make password modification succeed.

## 12. Account States by Server Type

### 12.1. OpenLDAP ppolicy

When the OpenLDAP ppolicy overlay is enabled, attributes commonly inspected in admin/tests include:

| Attribute | Meaning in ppolicy | Note |
| --- | --- | --- |
| `pwdChangedTime` | Timestamp of last password change | Used for computing password age |
| `pwdFailureTime` | Timestamps of failed authentication attempts | Policy state; not a complete login audit |
| `pwdAccountLockedTime` | Account lock timestamp/state under overlay | Managed by policy; do not edit manually to bypass |
| `pwdReset` | Password change required after reset | Depends on overlay/policy |
| `pwdPolicySubentry` | Policy applied to the entry | May point to a specific policy entry |

Password expiry and lockout in ppolicy are not synonymous with date-based account lifecycle expiry. If the organization needs account expiration dates, a separate schema/custom IAM policy may be required.

### 12.2. Active Directory

AD attributes commonly used in diagnostics:

| Attribute | Purpose | Note |
| --- | --- | --- |
| `userAccountControl` | Account flags, including disabled | Decode bit flags per AD docs |
| `accountExpires` | Account expiration date | Windows FILETIME and sentinel values |
| `lockoutTime` | Lockout timestamp | Must evaluate lockout duration and current state |
| `badPwdCount` | Wrong-password counter | Not a universal locked indicator |
| `pwdLastSet` | Last password set timestamp | `0` may require password change |
| `msDS-User-Account-Control-Computed` | Computed status flags | Requires appropriate permissions and supporting server |

To determine effective state, combine account attributes, policies, and Bind diagnostics. Reading an attribute with a service account does not guarantee instant consistency across every domain controller.

### 12.3. Other Directories

389 DS, FreeIPA, OpenDJ/PingDirectory, and managed LDAP services may have:

- Distinct password policy controls or attributes.
- Distinct lockout counters/expiration fields.
- Virtual/computed attributes.
- Different password reset/temporary password mechanisms.
- Configurable detailed vs. generic error reporting.

**Never write a single generic parser keyed on attribute names or diagnostic strings** and apply it across all servers. Maintain explicit per-directory, per-version, per-config adapter capabilities.

## 13. JNDI and Spring LDAP: Handling Bind Failures

JNDI uses `InitialLdapContext`/`InitialDirContext` to create a context and Bind per environment settings. A simple Bind:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.ldap.InitialLdapContext;
import javax.naming.ldap.LdapContext;

public final class UserBindAuthenticator {
    public void authenticate(String userDn, String password)
            throws Exception {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
            "ldaps://directory.example.org:636");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL, userDn);
        env.put(Context.SECURITY_CREDENTIALS, password);
        env.put("com.sun.jndi.ldap.connect.timeout", "2000");
        env.put("com.sun.jndi.ldap.read.timeout", "4000");

        LdapContext context = null;
        try {
            context = new InitialLdapContext(env, null);
            // Context created: Bind succeeded.
            // Proceed with required application steps per policy.
        } finally {
            if (context != null) {
                context.close();
            }
        }
    }
}
```

This example performs a **user DN/password Bind**, not a service Bind to search users. It illustrates LDAPS and timeouts, but does not cover full exception mapping, password policy controls, or session management. Passwords must arrive through a secure authentication flow and never be logged.

### 13.1. A Failed Bind May Not Produce a Context

When Bind fails inside the `InitialLdapContext` constructor, JNDI typically throws an exception without returning a live context on which to call `getResponseControls()`. Thus:

- Never write code assuming response controls are always retrievable from a context after a Bind failure.
- How providers surface LDAP diagnostics/result codes inside exceptions varies.
- If you need password policy response controls or detailed AD diagnostics, check your LDAP provider/library API; a dedicated LDAP SDK may expose Bind results/controls more cleanly than JNDI.
- If you only receive a generic `AuthenticationException`, keep classification generic.

### 13.2. Never Use Service Account Bind to Authenticate User Passwords

A flawed design:

```text
service-reader Bind succeeds
user entry search succeeds
=> conclude user password is valid
```

This is wrong. Service Bind only proves the **service account** holds valid credentials. To verify a user's password, Bind with the user's DN/password or use an approved IdP mechanism. Never read `userPassword` and compare hashes yourself.

## 14. Mapping Results into a Spring Security Application

Spring Security provides exceptions such as `BadCredentialsException`, `LockedException`, `AccountExpiredException`, `CredentialsExpiredException`, and `DisabledException` in its standard authentication hierarchy. Whether `LdapAuthenticationProvider` distinguishes granular LDAP states depends on the authenticator/provider/server response.

A sound design:

```java
public enum InternalAuthFailure {
    INVALID_CREDENTIALS,
    ACCOUNT_LOCKED,
    PASSWORD_EXPIRED,
    PASSWORD_CHANGE_REQUIRED,
    ACCOUNT_EXPIRED,
    ACCOUNT_DISABLED,
    ACCOUNT_RESTRICTED,
    DIRECTORY_UNAVAILABLE,
    TLS_FAILURE,
    UNKNOWN
}

public record DirectoryAuthDecision(
    boolean authenticated,
    InternalAuthFailure failure
) {}
```

This is an **illustrative internal model**. A server-specific adapter constructs the decision based on verified Bind responses/controls/diagnostics. If only LDAP code 49 is present, it must not guess `ACCOUNT_LOCKED` or `PASSWORD_EXPIRED`.

### 14.1. Conceptual Processing Flow

```text
authenticate(username, password):
    resolve user DN via permitted mechanism
    bind with user credentials over TLS

    if Bind succeeds:
        read password policy warning if supported
        build Authentication per policy

    if Bind fails:
        extract reliable LDAP result/control/diagnostic
        if AD adapter + data 775 -> ACCOUNT_LOCKED
        if AD adapter + data 532 -> PASSWORD_EXPIRED
        if ppolicy response -> classify per policy error
        if only LDAP 49 -> INVALID_CREDENTIALS or UNKNOWN
        if TLS/transport failure -> dependency failure

    return generic public response
    record access-controlled internal audit
```

### 14.2. Exception Mapping Must Preserve Boundaries

| Internal Result | Possible Exception / Flow | Note |
| --- | --- | --- |
| Undifferentiated invalid credentials | `BadCredentialsException` | Generic public message |
| Verified account locked | `LockedException` or dedicated lock state | Use only with server evidence |
| Password expired / must change | `CredentialsExpiredException` or password-change flow | Do not grant normal access |
| Account expired | `AccountExpiredException` or support flow | Distinguish from password expiry |
| Disabled | `DisabledException` | Requires trustworthy status source |
| Directory unavailable | Dependency / internal auth error | Never report as wrong password |
| TLS failure | Security / configuration failure | No downgrade |
| Unknown Bind failure | `BadCredentialsException` or generic auth failure per policy | Never guess root cause |

**Never construct granular exceptions solely from message substrings.** Internal exceptions must never be serialized straight into JSON responses; controllers/`AuthenticationFailureHandler` must enforce anti-enumeration policies.

## 15. Protecting Credentials and Lockout Policies

### 15.1. Do Not Duplicate Directory Lockout Logic in Application Code

If LDAP already enforces a lockout policy, avoid adding a second independent counter without a unified design. Two separate lockout layers can cause:

- Application locks out before the directory does.
- Directory locks out while an app cache still permits attempts.
- One app resets its counter while another app still sees the account locked.
- NAT/proxies causing multiple users to share one IP bucket.

If rate limiting is needed, define clear goals: curb credential stuffing, protect the endpoint, avoid locking out innocent users, and stay aligned with directory policy.

### 15.2. Information That Must Never Be Logged

Never log:

- Plaintext passwords or old/new passwords.
- Reset tokens, OTPs, or recovery codes.
- Full Bind requests/responses carrying sensitive data.
- Raw `diagnosticMessage` strings if they contain DNs, account details, or internal data.
- Full LDAP filters containing usernames/emails if logs are not authorized for PII.

Safe to log:

- Directory endpoint alias (without credentials).
- Bind type: user/service.
- Success/failure outcome and verified classification.
- LDAP result code when a reliable response exists.
- Normalized AD subcode/ppolicy state in controlled internal fields.
- Correlation IDs containing no direct identifying data.

### 15.3. TLS Is a Prerequisite for Protecting Credentials

Simple Bind transmits the password in the LDAP payload. Therefore:

- Use **LDAPS** or **StartTLS** per supported configuration.
- Verify CA chains and hostnames; never use a trust-all manager.
- If StartTLS fails, abort the Bind; never fall back to plaintext simple Bind.
- Never pass passwords in URLs, query strings, command-line arguments, or logs.
- Use a secret manager/protected config for service Bind passwords.
- Rotate service secrets via governed procedures and monitor Bind health.

## 16. Testing Wrong Passwords, Locked, and Expired Accounts

You cannot verify these states merely by mocking `LdapTemplate`. You need a test directory with matching password policies or an AD test domain. **Never use real production accounts** to test repeated wrong passwords, as you may lock out real users.

### 16.1. Test Account Suite

Provision isolated accounts:

```text
uid=normal-test       valid password, not expired, enabled
uid=bad-password-test known password in test fixture
uid=lock-test         used to test lockout threshold
uid=pwd-expired-test  password marked expired by policy
uid=must-change-test  password reset, requires change on next login
uid=account-exp-test  account expiry in the past
uid=disabled-test     account disabled
uid=service-reader    dedicated service Bind for Search
```

Accounts can be provisioned with server-appropriate admin/LDIF tools; not every state can be seeded by writing an attribute directly. For instance, AD lockout and OpenLDAP ppolicy often require triggering policy enforcement or supported administrative actions.

### 16.2. Test Matrix

| Test Case | Condition | Outcome to Verify |
| --- | --- | --- |
| T01 | Normal user Bind with valid password | Bind succeeds; app authentication accurate |
| T02 | Normal user Bind with wrong password | Authentication fails; no automatic retry |
| T03 | Non-existent username | No public difference leaked vs. credential failure per policy |
| T04 | Repeated wrong Binds below threshold | Counter/policy accurate; no premature lock |
| T05 | Exceeding lockout threshold | Account locks per policy; internal classification only when response confirms |
| T06 | Entering valid password while still locked | Still rejected by server; never reported definitively as "wrong password" |
| T07 | Lockout duration expires | Bind succeeds again if other conditions hold |
| T08 | Admin unlocks in test | Audit/admin role accurate; Bind restored per policy |
| T09 | Password expired | Password expiry distinguished from account expiry |
| T10 | Pre-expiry password warning | Bind/control warning read when supported by server |
| T11 | Password grace authentication | Grace count/conditions match policy; does not skip required change |
| T12 | Password reset requiring immediate change | Detects `changeAfterReset`/vendor state if available |
| T13 | Account expired by date | Password change does not reactivate account |
| T14 | Account disabled | Disabled distinguished from locked/expired |
| T15 | AD Bind error with subcode 52e | AD adapter classifies invalid credentials when data reliable |
| T16 | AD account locked, subcode 775 | Adapter marks locked only from verified diagnostic |
| T17 | AD password expired, subcode 532 | Distinguished from account expired |
| T18 | AD account expired, subcode 701 | Not conflated with password expiry |
| T19 | AD disabled, subcode 533 | Distinguished as disabled state |
| T20 | OpenLDAP ppolicy response control | Decodes warning/error matching OID and BER |
| T21 | OpenLDAP without ppolicy enabled | Does not assume response control exists |
| T22 | Service Bind wrong secret | Search/lookup reports dependency error; does not blame user passwords |
| T23 | Invalid TLS CA/hostname | TLS fails; never sends plaintext simple Bind |
| T24 | Directory unavailable/timeout | Dependency failure; never emits false invalid credentials |
| T25 | Diagnostics unexposed | Client receives generic message; internal logs redacted |
| T26 | Rate limit/credential stuffing | Properly throttled without uncontrolled mass lockouts |
| T27 | Stale cache/session after password change/disable | Sessions/tokens handled per TTL/revocation policy |
| T28 | Multiple DCs/replicas | Behavior verified under actual replication/topology |

### 16.3. Testing OpenLDAP ppolicy

In a test directory:

1. Enable the ppolicy overlay with a dedicated policy for the test OU/accounts.
2. Configure max failures, lockout duration, password age, and reset behavior.
3. Submit Binds with wrong passwords the designed number of times.
4. Inspect BindResponse/result code and response controls, if supported by the client.
5. Check lock state using an appropriate admin/test account.
6. Test the right password while still locked, after lockout expiry, and after unlock.
7. Test password expired/must change through a supported password-change flow.

Do not seed lock state by writing operational attributes directly if the goal is testing **the lockout mechanism**: doing so bypasses policy logic and fails to simulate a real sequence of failed Binds.

### 16.4. Testing Active Directory

In an AD test domain:

- Create dedicated accounts for each state.
- Use test domain/password policies to trigger lockout/expiry appropriately.
- Inspect Bind diagnostic subcodes using an LDAP client/provider able to observe the response.
- Cross-check state against AD attributes via an appropriately authorized admin read account.
- Test account expiry and password expiry independently.
- Test primary DC/replicas if the application connects to multiple endpoints.

Never alter password policies or lock accounts in production just to create test cases. Such actions can affect users across the organization.

### 16.5. Unit Testing Exception Mapping

You can unit test an adapter using normalized responses:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DirectoryFailureMapperTest {
    private final DirectoryFailureMapper mapper =
        new DirectoryFailureMapper();

    @Test
    void mapsVerifiedAdLockedSubcode() {
        assertEquals(
            DirectoryAuthenticationState.ACCOUNT_LOCKED,
            mapper.fromVerifiedAdDiagnostic("775")
        );
    }

    @Test
    void doesNotGuessFromGenericInvalidCredentials() {
        assertEquals(
            DirectoryAuthenticationState.INVALID_CREDENTIALS,
            mapper.fromLdapResultCode(49)
        );
    }

    @Test
    void unknownProviderDetailStaysUnknown() {
        assertEquals(
            DirectoryAuthenticationState.UNKNOWN_FAILURE,
            mapper.fromUnknownDiagnostic("authentication failed")
        );
    }
}
```

This is a **skeleton** for an application-defined mapper, not a built-in Spring LDAP class. `fromVerifiedAdDiagnostic` is called only after the adapter verifies the server is AD and extracts the subcode from a reliable response. Never pass raw exception messages into this method.

## 17. Error Handling in APIs and Support Workflows

A login flow may operate as follows:

```text
POST /login
    -> validate request
    -> rate limit
    -> resolve DN (if needed)
    -> user Bind over TLS
    -> internal classification if evidence exists
    -> success or generic authentication failure

If password change is required:
    -> transition to dedicated credential verification/change flow
    -> do not issue normal resource-access session until policy completes
```

### 17.1. Messages and Actions by State

| Verified Internal State | Public Message | Support Action |
| --- | --- | --- |
| Invalid credentials | "Unable to sign in with the provided credentials." | Bounded user retries or recovery flow |
| Account locked | Generic message | Direct to verified helpdesk or wait out policy |
| Password expired | Generic message or policy-compliant password-change flow without enabling enumeration | Change password over secure channel |
| Account expired | Generic message | Owner/IAM admin renews account |
| Disabled | Generic message | Admin verifies and re-enables when permitted |
| Directory unavailable | Authentication service temporarily unavailable notice | SRE/ops resolves dependency |
| TLS failure | Do not retry in plaintext | Certificate/truststore administration |

In an internal application where identity is already verified via another channel, support interfaces may display richer state details **after the requester is authenticated and authorized to view them**. Never expose those details on public login endpoints.

### 17.2. Never Grant Normal Access After Password Expiration

If the server permits grace authentication or reports `passwordExpired` while still granting a Bind session, the application must decide explicitly:

- Allow access **only to the password-change page**?
- Block all other data APIs?
- Restrict authorities on the created session?
- Require re-Bind after changing the password?
- Invalidate old tokens/sessions?

Never create a session with full `ROLE_USER` and merely show a "password expiring soon" banner when policy requires changing the password before accessing data.

## 18. Operational and Security Checklist

1. **Distinguish Bind types:** user Bind vs. service Bind; never confuse credentials of the two identities.
2. **Use verified TLS:** proper LDAPS/StartTLS, CA, and hostname; no plaintext fallback.
3. **Differentiate states:** invalid credentials, locked, password expired, account expired, disabled, and must-change.
4. **Understand result code 49:** it is insufficient by itself to conclude wrong password.
5. **Per-server adapters:** OpenLDAP ppolicy, AD diagnostic subcodes, and vendor-specific policies require separate mappings.
6. **Never parse messages arbitrarily:** extract codes/controls/diagnostics from reliable response sources, falling back to UNKNOWN.
7. **Prevent enumeration:** uniform public responses, access-controlled internal logs.
8. **No blind retries:** a single wrong Bind can increment counters and lock accounts.
9. **No automatic self-unlock:** unlocks/resets require governed admin workflows and auditing.
10. **Separate password change from account renewal:** password expired is not account expired.
11. **Never log secrets:** passwords, reset tokens, and raw Bind payloads must stay out of logs.
12. **Test per server:** use test domains/DITs, isolated policies, and dedicated accounts without touching production.
13. **Check replication/caches:** account state can differ across DCs/replicas or stale sessions.
14. **Monitor service Bind:** if many users fail together, check dependency secrets and TLS first.

## 19. Self-Check Questions

1. **Does LDAP result code 49 always mean wrong password?** No. It means `invalidCredentials` and can cover multiple authentication states.
2. **How does a locked account differ from a wrong password?** The account is in a locked state; even entering the right password can still be rejected until lockout expires or it is unlocked.
3. **Is password expired the same as account expired?** No. One is credential age; the other is account lifecycle.
4. **How does disabled differ from locked?** Disabled is usually set by an admin or lifecycle policy; locked usually comes from lockout thresholds or protective locks.
5. **What does OpenLDAP ppolicy use to expose extra status?** The overlay, policy attributes, and password-policy response control when configured/supported.
6. **What is the common OID of the OpenLDAP password-policy control?** `1.3.6.1.4.1.42.2.27.8.5.1`.
7. **Is AD data 775 a standard LDAP result code?** No. It is an AD-specific diagnostic subcode often accompanying a Bind failure.
8. **How do AD data 532 and 701 differ?** 532 typically indicates password expired; 701 indicates account expired.
9. **How do AD data 533 and 775 differ?** 533 typically indicates account disabled; 775 typically indicates account locked.
10. **Can every LDAP 49 be mapped to `LockedException`?** No. Reliable server-specific evidence is required.
11. **Why shouldn't you parse `exception.getMessage().contains("775")`?** Messages vary by provider/server and unrelated strings can contain that number.
12. **Does a successful service Bind prove the user's password is correct?** No. You must Bind with the user's credentials or use an approved IdP mechanism.
13. **Why shouldn't you repeatedly retry a wrong password?** It can increment failure counters and lock the account.
14. **Should a public login endpoint return "account is locked"?** No on public endpoints; uniform messages mitigate account enumeration.
15. **Is RFC 3062 Password Modify supported by every directory?** No. AD uses its own mechanism; verify server support and enforce TLS.
16. **Can you delete lockout operational attributes directly to unlock an account?** Not without an approved administrative process; use the server's supported unlock mechanism.
17. **Is a TLS handshake failure LDAP `invalidCredentials`?** No. No BindRequest/LDAP response may have even been processed yet.
18. **If only LDAP code 49 exists with no diagnostic/control, how should it be classified?** Keep a generic authentication failure or UNKNOWN per contract; never guess locked/expired.

**Remember:** Wrong passwords, **locked accounts**, **expired passwords**, **expired accounts**, and **disabled accounts** are distinct states. LDAP result code **49 invalidCredentials** is usually not enough to separate them; OpenLDAP ppolicy can provide dedicated response controls/attributes, while Active Directory has its own diagnostic subcodes and status attributes. With Spring Security LDAP, separate user Bind from service Bind, classify granularly only with trustworthy server data, keep public login responses uniform, avoid retries that trigger lockouts, and never downgrade TLS. Every unlock, reset, password change, or account renewal flow must follow directory policy and be tested in a matching test environment.

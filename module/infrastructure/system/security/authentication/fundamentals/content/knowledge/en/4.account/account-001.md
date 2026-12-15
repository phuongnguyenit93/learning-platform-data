# What Is an Account?

An **account** is a logical record that a system uses to **represent, manage, and maintain the state of a subject** over time. An account typically has a **stable internal identifier**, sign-in methods, profile attributes, operational status, and relationships used to determine access permissions. An account may belong to a user, an organization, or a service; it does not necessarily correspond to exactly one human being.

In an identity authentication system (*authentication*), an account is the **object linked to the authentication outcome**. A user proves control over a credential (password, passkey, MFA, certificate, or identity provider method); the server determines which account the credential belongs to; and it may then issue a session or token carrying the account context to process subsequent requests. **An account is not synonymous with a credential, a sign-in session, or access permissions.**

For example, Minh has an account on the StudyHub learning application. Minh signs in using a passkey on a phone or a password plus TOTP on a computer. The two sign-in methods are different, yet Minh's profile, courses, and permissions remain tied to the **same account ID**.

## 1. Where does an account fit in the authentication picture?

| Concept | Primary Role | Example in StudyHub |
| --- | --- | --- |
| **Subject** | The entity performing an action or referenced by the system. | Minh; an automated background job. |
| **Identity** | The set of attributes, identifiers, and relationships describing a subject in a context. | Display name, student ID, organization. |
| **Account** | A stably managed system object serving as an anchor for credentials and state. | Account with internal ID acc_7f32… |
| **Identifier** | A value used to reference, look up, or distinguish an account. | Account ID, username, email. |
| **Credential / authenticator** | Evidence or a mechanism proving control over an account. | Password verifier, passkey public key, security key. |
| **Authentication** | Verifying evidence to determine who the requesting subject is within the system. | Verifying a valid WebAuthn signature. |
| **Session / token** | Maintaining or carrying authenticated context across requests. | Random session cookie, API access token. |
| **Authorization** | Deciding which operations a subject is permitted to perform. | An instructor is allowed to edit lectures they own. |

These relationships are not strictly one-to-one: one person can have multiple accounts; one account can have multiple credentials; a credential can be replaced without changing the account; one account can have multiple concurrent sessions; an organization can have many member accounts.

### 1.1. An account is not an email or a password

An email is often used as a **username, contact channel, or recovery channel**, but it can change, lose control, or be reused. A password is a **credential** that can be changed, revoked, or leaked. Therefore, neither email nor password should serve as the core identifier key for long-lived data.

For example, Minh changes email from minh@old.example to minh@new.example. When gradebooks, courses, and payment history reference an **immutable account ID**, the data still belongs to the correct account after updating and verifying the new email.

### 1.2. An account does not prove real-world identity

Creating an account or verifying access to a mailbox **does not inherently prove a real name, age, or legal standing**. Systems that require real-world identity assurance, such as banks, can apply a separate **identity proofing** step. A learning application can accept accounts registered via email without assuming a verified email is proof of legal identity.

## 2. Relational model of an account

At a minimum, an account typically has an **internal ID, status, and timestamps**. Other data should be separated by responsibility so they can be changed and revoked independently.

~~~mermaid
erDiagram
    ACCOUNT ||--o{ CREDENTIAL : "has"
    ACCOUNT ||--o{ IDENTIFIER : "found by"
    ACCOUNT ||--o{ EXTERNAL_IDENTITY : "links"
    ACCOUNT ||--o{ SESSION : "has"
    ACCOUNT ||--o{ MEMBERSHIP : "joins"
    ORGANIZATION ||--o{ MEMBERSHIP : "includes"
    ACCOUNT {
      uuid account_id PK
      string status
      datetime created_at
      datetime updated_at
    }
    CREDENTIAL {
      uuid credential_id PK
      string kind
      datetime enrolled_at
      datetime revoked_at
    }
    IDENTIFIER {
      uuid identifier_id PK
      string kind
      boolean verified
    }
    EXTERNAL_IDENTITY {
      uuid link_id PK
      string issuer
      string subject
    }
    SESSION {
      uuid session_id PK
      datetime expires_at
      datetime revoked_at
    }
    MEMBERSHIP {
      uuid membership_id PK
      string role
    }
    ORGANIZATION {
      uuid organization_id PK
    }
~~~

This is an illustrative model; not every system is required to have all of these tables. Several points to note:

- **Account ID** is issued by the system, is stable, does not depend on email or display name, and is not a security secret.
- **Identifier** can be a username, email, or phone number. It requires normalization rules, uniqueness within the appropriate scope, and verification status.
- **Credential** is attached to an account through a secure enrollment workflow. Stored data depends on the type: password verifier, passkey public key and metadata, MFA information; do not store plaintext passwords or the user's passkey private key.
- **External identity** must store a trusted **issuer + subject** pair from the identity provider; an email returned by the IdP does not replace this pair.
- **Session** has its own lifecycle. Changing a credential, suspending an account, and revoking sessions are distinct operations, though policy may trigger one from another.
- **Membership / role** provides authorization context. An account may hold different roles across organizations or tenants.

### 2.1. Minimal data model example

The SQL snippet illustrates how to separate an account from email and credentials. This is **not yet a production schema** because it does not fully represent auditing, session policies, secret management, and business constraints.

~~~sql
CREATE TABLE accounts (
    account_id UUID PRIMARY KEY,
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('PENDING', 'ACTIVE', 'SUSPENDED', 'CLOSED')),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE account_emails (
    email_id UUID PRIMARY KEY,
    account_id UUID NOT NULL REFERENCES accounts(account_id),
    normalized_email VARCHAR(320) NOT NULL,
    verified_at TIMESTAMP WITH TIME ZONE,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE account_credentials (
    credential_id UUID PRIMARY KEY,
    account_id UUID NOT NULL REFERENCES accounts(account_id),
    credential_type VARCHAR(40) NOT NULL,
    -- Protected verification data; format depends on credential type.
    verifier_reference TEXT NOT NULL,
    enrolled_at TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at TIMESTAMP WITH TIME ZONE
);
~~~

Before applying this in practice, you must decide **whether email is globally unique or unique per tenant**, how unverified emails are handled, Unicode/case folding, email changes, and unique constraints/transactions to prevent two concurrent requests from claiming the same identifier. Do not strip dots or plus signs by default for all email addresses: those rules depend on the provider.

## 3. Common types of accounts

| Type | Purpose | Key Considerations |
| --- | --- | --- |
| **User account** | Associates activities and data with an end user. | May have multiple credentials, devices, and recovery methods. |
| **Guest / temporary account** | Allows using a subset of features before full registration. | Restrict permissions, data, and lifetime; enforce controls when converting to a full account. |
| **Service account / workload identity** | For processes, jobs, or APIs calling other services. | Use machine identity, short-lived credentials, or appropriate mTLS; do not reuse user passwords. |
| **Admin account** | For sensitive administrative operations. | Least privilege, re-authentication for critical actions, audit logging. |
| **Organization / tenant account** | Represents an organization or service plan scope in some products. | Distinguish from user accounts and individual member memberships. |

Terminology depends on the domain. In multi-tenant applications, **“account”** can sometimes mean an **organizational customer** or a **service subscription**. Clarify this before choosing data structures: an account used for signing in may differ from a billing entity or tenant.

## 4. Account lifecycle

An account does not merely have two states, “created” and “deleted”. You must define **who is permitted to transition states, what evidence is required, and how it affects credentials and sessions**.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Start registration
    PENDING --> ACTIVE: Complete activation requirements
    PENDING --> CLOSED: Canceled or expired
    ACTIVE --> SUSPENDED: Suspended by policy
    SUSPENDED --> ACTIVE: Valid review and restoration
    ACTIVE --> CLOSED: Valid account closure
    SUSPENDED --> CLOSED: Closed per procedure
    CLOSED --> [*]: Archive / delete data per policy
~~~

This state machine is an example. The assurance level required for activation may vary by product. **SUSPENDED is an administrative/business state of an account**; meanwhile, a temporary sign-in restriction after repeated failed attempts may be a separate time-bound policy that does not necessarily turn the account into SUSPENDED.

### 4.1. Registration and activation

1. Collect minimal information, validate input, and limit exposing whether an email already has an account if doing so creates risk.
2. Issue an **internal account ID** and set a status such as PENDING.
3. Verify the contact channel if required. Verification links or codes must be unpredictable, time-limited, attempt-limited, and single-use.
4. Enroll credentials securely: passwords stored with a dedicated KDF and salt, passkeys registered via WebAuthn, additional MFA according to policy.
5. Activate the account once requirements are met; only issue a fully authenticated session upon completing the corresponding flow.

Also control **registration abuse** such as bulk account creation, verification email spam, and identifier squatting. Rate limiting should consider multiple signals to both reduce abuse and avoid locking out legitimate users.

### 4.2. Everyday usage

During sign-in, the authentication service checks the credential and MFA conditions, then maps to an **account ID**. Each subsequent request must evaluate **account status**, session/token validity, and resource permissions according to policy. A successful authentication does not mean the account remains active forever or is allowed to do everything.

For example, when StudyHub receives a request to edit a lecture, the server must verify that the account is still active, the session is valid, the membership in the relevant organization holds, and the permission to edit **that specific lecture** exists. Checking only that a token has a valid signature is insufficient.

### 4.3. Changing credentials and sensitive attributes

Changing a password, adding a passkey, removing MFA, changing a recovery email, or linking a new IdP can all alter **who controls the account in the future**. These operations require recent re-authentication at an appropriate assurance level, permission checks, notifications over a trusted channel, and security event logging. For critical changes, decide whether to revoke or re-evaluate active sessions.

### 4.4. Suspension, restoration, and account closure

Suspension may be triggered by policy, account owner request, or signs of compromise. Determine whether issued sessions are invalidated immediately, how long self-verifying tokens remain valid, and which systems check account status. Restoring an account from SUSPENDED must follow an appropriate verification and approval workflow, not merely flipping a status flag.

Account closure requires policies covering data retention periods, ownership relationships, credential/session revocation, and applicable legal regulations. **Soft delete** can support recovery or preserve transaction evidence; that does not mean a closed account may still sign in or use old tokens.

## 5. How does an account participate in an authentication flow?

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Browser
    participant A as Authentication Service
    participant DB as Account / credential store
    participant API as StudyHub API

    U->>C: Choose to sign in
    C->>A: Send authentication request over HTTPS
    A->>DB: Look up credential, account, and status
    DB-->>A: Records for verification
    A->>A: Verify required credential / MFA
    A->>DB: Check account, record event
    A-->>C: Issue appropriate session or token
    C->>API: Send request with session / token
    API->>API: Verify session/token, status, and permissions
    API-->>C: Resource access result
~~~

This diagram simplifies protocol steps. With passkeys, the authenticator signs a challenge and the server verifies the signature; with OIDC, the user may be redirected to an external identity provider. The common principle is that **the system creates an account context only after thoroughly verifying evidence and associated constraints**.

### Example: One account, multiple sign-in methods

~~~text
Account: acc_7f32...
Status: ACTIVE
Email: minh@study.example (verified)
Credential A: password verifier + TOTP
Credential B: passkey on Minh's device
External identity: (issuer=https://idp.school.example, sub=opaque-123)
Sessions: laptop browser; mobile app
Memberships: learner in organization X
~~~

Suppose Minh loses the phone. When revoking the passkey on that device, the **account ID and learning data remain unchanged**; a valid backup credential can still let Minh sign in if system policy permits. However, deleting a passkey or changing MFA must be a securely authenticated or recovered operation. If all methods are lost, the account needs an appropriate **recovery workflow** rather than bypassing authentication.

## 6. Accounts and external identity linking

Signing in via an SSO system raises the question: **which internal account corresponds to the externally authenticated identity?**

In OpenID Connect (OIDC), the application validates the ID token and flow context according to the protocol, including issuer, audience, signature, expiration, and nonce where applicable. The system then maps the trusted **issuer + sub pair** to an internal account. `sub` is meaningful only within the scope of its `issuer`; do not assume the same `sub` string across two issuers always refers to the same person.

| Scenario | Safe Handling |
| --- | --- |
| Issuer + subject pair already linked to account A | Sign in to A according to application policy. |
| No existing link | Apply the designed account creation or linking workflow. |
| Email claim matches email of account B | **Do not auto-link based solely on email.** Require proof of control over B and a secure linking flow. |
| User attaches an additional IdP | Require a session with sufficient assurance or re-authentication, check uniqueness, and record audit logs. |
| IdP is no longer trusted | Stop using the link per policy; handle existing sessions, account state, and fallback methods appropriately. |

**OAuth 2.0 differs from OIDC:** OAuth 2.0 focuses primarily on access delegation; merely seeing an access token is insufficient to conclude account identity. OIDC adds an authentication layer and identity interpretation from an OpenID Provider. Even with federated sign-in, **the application must still check resource access permissions in its own context**.

## 7. Trust boundaries and account risks

Account management crosses several boundaries: user ↔ browser, browser ↔ authentication service, service ↔ credential store, application ↔ IdP, and user ↔ support/recovery teams. These boundaries define where requests must be verified and changes controlled.

| Risk | Design Mistake | Defense Principle |
| --- | --- | --- |
| **Account enumeration** | API reveals which emails have accounts or exhibits noticeably different response times. | Context-appropriate messages, reduce leakage signals; rate limit requests. |
| **Account takeover** | Knowing only an email allows adding a credential or changing a phone number. | Re-authentication, CSRF protection, permission checks, sensitive change notifications. |
| **Credential stuffing** | No limits on trying leaked passwords and no anomaly monitoring. | Multi-signal rate limiting, abuse detection, risk-based MFA/passkey. |
| **Phishing / replay** | OTP or token not bound to transaction, or reusable challenges. | Phishing-resistant methods like WebAuthn, short-lived challenges, replay protection. |
| **Incorrect account linking** | Merging OIDC accounts by matching email or trusting unexpected IdPs. | Protocol validation, issuer + subject matching, authenticated linking procedure. |
| **Broken access control** | API trusts account ID, tenant ID, or role sent by the client. | Derive identity from verified session/token; enforce permissions server-side. |
| **Session hijacking** | Token/cookie exposed or remains valid after locking the account. | Protect cookies, prevent XSS/CSRF, timeouts, revocation, and status evaluation. |
| **Recovery bypass** | Forgot-password path is weaker than overall sign-in requirements. | Single-use recovery tokens, attempt limits, appropriate evidence. |
| **Cross-tenant leakage** | An account in organization X can view data in organization Y. | Check membership and resource on every access; do not rely solely on global roles. |

### 7.1. APIs must not trust a caller-supplied account ID

For example, an API receives `GET /accounts/{accountId}/profile`. If the server simply looks up data using `accountId` from the URL, an authenticated user could try other IDs and read the wrong profiles. The server must identify the **caller's actual account** from a valid session or token, then verify permissions for the requested `accountId`.

~~~text
request GET /accounts/acc_B/profile
  principal = verifySessionOrToken(request)
  require principal.authenticated
  require accountIsAllowed(principal.accountId)
  require canReadProfile(principal, targetAccountId="acc_B")
  return selectedProfileFields
~~~

This is pseudocode illustrating authorization, not a complete implementation. Rules such as “may only view own profile” or “instructors may view student profiles in their class” must be defined by business logic and enforced server-side.

## 8. Invariants to preserve when designing accounts

An **invariant** is a condition the system must guarantee even under concurrent requests, network failures, or retried operations.

1. **Account IDs are stable** and clients cannot modify an ID to claim another account's data.
2. **Identifiers or identity links map according to explicit rules.** Uniqueness must be enforced at the data layer where appropriate, not only checked before writing.
3. **Only properly authenticated and authorized workflows may add, remove, or replace credentials.**
4. **Revoked credentials cannot create new sessions.** Disabled accounts must have both sessions and issued tokens controlled according to policy.
5. **Account status, authentication, and authorization are three separate checks.** An ACTIVE account does not prove a request carries a valid credential; a valid session does not grant access to every resource.
6. **Account recovery must not become an easy backdoor for takeover** via email, support, or backup devices.
7. **Sensitive changes produce appropriate audit records** (requester, authentication method, timestamp, outcome) without logging raw passwords, MFA secrets, private keys, or tokens.

An important invariant is that **the system never silently causes a user to lose their last recovery method**. You may block removing the final credential or require a safe replacement flow; the choice depends on product policy.

## 9. Hands-on exercise: Designing accounts for StudyHub

**Hypothetical requirements:** StudyHub supports learners, instructors, administrators, and an automated report-generation worker. Learners can sign in with password + MFA or a passkey. Instructors can link a school IdP. Users may belong to multiple organizations with different roles.

### Step 1: Draw the model

Create a schema with Account, Identifier, Credential, ExternalIdentity, Session, Organization, and Membership. Define primary keys, foreign keys, and unique constraints. Explain why email does not replace account ID, and why role should be attached to membership when permissions differ per organization.

### Step 2: Describe three flows

- **Registration:** create a PENDING account, verify contact channel, enroll credential, activate.
- **Sign-in:** verify credential/MFA, check account status, issue a secure session, evaluate permissions when calling APIs.
- **Recovery:** verify alternative evidence, revoke/re-enroll credentials, review remaining sessions, and send security notifications.

For each flow, mark the **acting subject, decision-making component, trust boundaries, assets to protect**, and points susceptible to phishing, replay, or abuse.

### Step 3: Write acceptance criteria

| Test | Expected Outcome |
| --- | --- |
| Minh changes verified email | Account ID and learning history remain unchanged; new email requires verification per policy. |
| Minh adds a passkey from a stolen session without satisfying re-authentication | Server rejects the credential change. |
| Two concurrent requests attempt to link the same external identity | Result obeys unique constraint; two accounts are not silently merged. |
| ACTIVE account without a valid session accesses API | Server denies access. |
| Learner in organization A reads private resource of B | Server denies access based on permissions and tenant. |
| Revoked credential is used to sign in | No new session is issued. |
| Account is suspended while an old token has not expired | System enforces status/revocation check policy; document limitations if tokens are self-verifying. |
| Previously used recovery link is re-submitted | Link is no longer valid. |
| Worker with a valid identity calls user-administration API | Denied if lacking the corresponding permissions. |

### Step 4: Explain your design

Explain: (1) **What state does Account hold?** (2) **What does a Credential prove?** (3) **Who has permission to change credentials?** (4) **Why must a valid session still undergo authorization checks?** (5) **If an account is closed or an IdP ceases to be trusted, what happens to sessions and identity links?**

## 10. Key takeaways

**An account is a persistent system-managed object**, not a password or email used for signing in. Credentials are enrolled to prove control over an account; authentication verifies credentials; sessions/tokens carry the authenticated context; authorization decides which resources may be accessed. Secure design requires **stable IDs, accurate identity linking, clear lifecycles, controlled credential changes, session management, and reliable recovery paths**.

As you continue studying **passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery**, always ask: *which account does this credential prove control over, before which component, at what assurance level, and how does the system handle it if the credential is lost or compromised?*

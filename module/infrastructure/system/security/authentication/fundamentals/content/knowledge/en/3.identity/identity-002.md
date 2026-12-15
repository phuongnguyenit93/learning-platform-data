# Subject and principal

> **Chapter:** Identity  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** examines identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. To design secure authentication flows, we must first know **who the acting entity is (subject)** and **which identity the system trusts to represent that entity (principal)**.

## 1. Learning objectives

After this lesson, learners can:

1. Explain **subject** and **principal**, noting what they share, how they differ, and why the terms are sometimes used differently across technologies.
2. Distinguish between a human person, account, digital identity, credential, authenticator, principal, role, and permission.
3. Describe how authentication produces a **security context** containing a trusted principal, which is then used for authorization checks.
4. Understand the meaning of the **sub (subject)** claim in OpenID Connect (OIDC)/JWT, why it must be paired with **iss (issuer)**, and why email or display name must not be used as the default identity key.
5. Correctly identify the acting subject in multi-tenant systems, service accounts, account linking, and **on-behalf-of** operations.
6. Spot flaws such as trusting client-sent `userId`, confusing a service principal with an end user, conflating authentication with authorization, or erroneously merging two identities.

## 2. Subject and principal: two perspectives on identity

In a general security model:

- **Subject:** the entity that an action or an identity statement pertains to. A subject may be a **user**, **process**, **service**, **device**, or **application**. In access control, the subject is the party requesting an operation; in an identity statement, the subject is the party the statement describes.
- **Principal:** an identity representation that security components use to recognize a subject in a given context. A principal typically carries a stable identifier, identity source, entity type, and sometimes related authentication attributes. In many frameworks, the principal is the object placed into the security context after proving identity.

These are **conceptual conventions for reasoning**, not identical definitions across every API. Some systems use the two words almost synonymously; some use *subject* for an object holding multiple principals; some protocols use *subject identifier* as the claim carrying the identifier. Always read each term's meaning **within the exact context under consideration**.

### An intuitive example

An logs into a document management application using a passkey via an Identity Provider (IdP). In this scenario:

| Concept | Example | Key point to remember |
|---|---|---|
| **Person** | An, a human user of the system | One person may own multiple accounts/digital identities |
| **Business-level subject** | An as the person requesting to view a document | The entity performing the action in the scenario under review |
| **Identity at the IdP** | Pair `(issuer, subject identifier)` issued by the IdP | Each IdP has its own identifier namespace |
| **Principal at the application** | Verified record representing An's identity in the request | Created by security components from verified evidence |
| **Application account** | Account A-104, linked to the IdP identity | Entity managing profile, data, and relationships in the application |
| **Credential/authenticator** | Passkey on An's device | Used to prove control of the identity during authentication |
| **Role/permission** | `MEMBER`, `document:read` | Describes permissions, not the identity itself |
| **Resource** | Document DOC-12 in tenant T1 | Target object to which authorization decisions apply |

From the table above, we cannot conclude "An is logged in, therefore An can view all documents." Logging in tells the application **which principal is authenticated**; checking permissions also requires knowing who owns the document, which tenant it belongs to, and what policy allows.

## 3. Commonly confused terms

### 3.1. Identity is different from account

**Identity (digital identity)** is the set of identifiers and attributes used to recognize an entity within a specific trust domain. **Account** is a system-managed record, typically associated with account state, business data, relationships, and policies.

An account may be linked to multiple login methods (password, passkey, enterprise login), and one person may have multiple accounts across systems. The relationship among "one person," "one account," and "one IdP identity" **is not automatically one-to-one**.

For example, internal account A-104 can be linked via a secure workflow to two external identities:

~~~text
Application: account_id = A-104
   ├── issuer = https://login.company-a.example
   │   subject = 00u8d3...    (enterprise login)
   └── issuer = https://login.partner-b.example
       subject = a93f21...    (partner login)
~~~

This linking is valid only after the system verifies that the acting user actually controls **both identities being linked** according to policy. Do not auto-merge merely because two profiles share an email address.

### 3.2. Credentials and authenticators are not principals

- **Credential** is data/evidence used in authentication under a defined mechanism, such as a password, key/certificate, or WebAuthn credential.
- **Authenticator** is the means that produces authentication evidence or controls a credential: security key, authenticator app, device holding a passkey, etc.
- **Principal** is the identity representation after a request has been verified by a trusted component; a principal is **not a password**, OTP, or private key.

When a user changes a password, adds a passkey, or switches devices, the application identity can usually remain the same principal/account. Conversely, obtaining stolen credentials does not make an attacker the real-world account owner: the system may **mistake** the attacker for the victim's principal, which is an authentication failure.

### 3.3. Principal, role, and permission are not synonymous

Principal answers **"who?"**; role and permission help answer **"what can they do?"**:

~~~text
principal = (issuer="https://idp.example", subject="u-7d4")
role in tenant T1 = EDITOR
available permissions = document:read, document:update
object rule = only edit documents with edit permission in tenant T1
~~~

Do not put `"ADMIN"` or an email address in the slot for a principal's unique identifier. Roles can change, overlap across tenants, or be revoked. Authorization decisions must consider action, resource, and context alongside the authenticated identity.

## 4. One subject can have multiple principals — depending on the system

One person may use multiple identities:

- Corporate identity to access internal applications.
- Personal identity for shopping.
- Collaborator identity at another organization.

Those identities are **not automatically linked** merely because they belong to the same human. A process can also run under an OS account, use a workload identity to call a service, and carry info about the end user being served. Each identity belongs to a **trust domain** and serves a distinct purpose.

### Reading Java, OIDC, or Spring Security documentation

| Context | Terminology usage |
|---|---|
| **Access control models** | Subject is usually the entity making the request; policy evaluates subject, action, resource, and environment |
| **OIDC** | Claim **`sub`** is the subject identifier asserted by the issuer; the pair **`iss + sub`** identifies the subject in the appropriate namespace |
| **JWT** | Claim **`sub`** is just an identifier field depending on token context; the whole token must be verified and its intended purpose understood |
| **Java** — `java.security.Principal` | An interface representing an identity; `getName()` returns the principal's name |
| **JAAS** — `javax.security.auth.Subject` | `Subject` can aggregate **multiple Principals**, public credentials, and private credentials belonging to the same subject |
| **Spring Security** | `Authentication.getPrincipal()` provides the principal according to the active authentication mechanism, such as `UserDetails`, `Jwt`, an identifier name, or a custom object |

Therefore, do not rigidly interpret "subject is always a human and principal is always a username." Both can represent workloads or non-human identities. In JAAS, a subject is an object containing a set of principals; in OIDC, **subject** usually appears as the value of the `sub` claim.

## 5. From authentication evidence to a trusted principal

A principal should only be considered **trusted for the current request** after the system completes appropriate verification steps. Consider an application using OIDC:

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant IdP as Identity Provider
    participant App as Application / API
    participant Account as Identity link store
    participant Policy as Policy checker

    User->>Browser: Request login
    Browser->>IdP: Initiate login flow
    User->>IdP: Prove identity with authenticator
    IdP-->>Browser: Protocol login result
    Browser->>App: Complete flow or send access token
    App->>App: Verify protocol, token/session, and constraints
    App->>Account: Map trusted identity (iss, sub)
    Account-->>App: Corresponding application principal/account
    App->>Policy: Subject/principal + action + resource + context
    Policy-->>App: PERMIT or DENY
    App-->>Browser: Result per authorization decision
~~~

The diagram is a conceptual model; real OIDC flows also involve redirects, `state`, `nonce`, PKCE, and checks specific to client/flow type. Some applications authenticate on the server and create a session cookie; some APIs act as an OAuth resource server and validate access tokens. Both approaches build the security context differently, yet share the same rule: **never derive a trusted identity directly from arbitrary client-asserted data**.

### Key steps

1. **Collect evidence:** password, passkey, MFA, certificate, session, or token arriving from a designed flow.
2. **Validate authenticity and trust source:** verify credential/challenge, protocol, or token; for tokens, evaluate signature/allowed algorithms, issuer, audience, expiration, token type, and required constraints.
3. **Build the security context:** construct or retrieve the authenticated principal and trusted information for the request.
4. **Map to the application model:** look up the internal account or create one via a controlled flow; check lock state, organization membership, identity links, and relevant attributes.
5. **Check authorization:** evaluate the principal together with action, resource, tenant, and policy; successful authentication **does not imply** the operation is permitted.

A username, email, userId, role, or tenantId sent via body, query, self-crafted cookie, or unverified header is merely **input data**, not a trusted principal. If a proxy/gateway forwards identity headers, the backend should trust them only when network boundaries and inter-service authentication guarantee that the gateway created the headers and clients cannot inject or overwrite them.

## 6. Subject identifiers in OIDC, JWT, and multi-IdP systems

In OIDC, `sub` is the subject identifier provided by the issuer. It is typically designed to be stable within the issuer's scope and not reassigned to another subject per protocol rules. However, **the identifier namespace depends on the issuer**; two IdPs may issue the same `sub` value for two different people.

Example:

~~~json
{
  "iss": "https://login.company-a.example",
  "sub": "user-0182",
  "aud": "app-portal",
  "exp": 2000000000
}
~~~

If a token from `https://login.partner-b.example` also has `sub = "user-0182"`, the two subjects are not necessarily the same. Therefore, multi-IdP applications typically identify external identities using the composite key **(issuer, subject)** and map it to an internal `accountId`:

~~~text
external_identity_key = (verified_issuer, verified_subject)
internal_account_id   = lookup_link(external_identity_key)
~~~

Practical notes:

- **Reading `sub` from the payload does not prove the token is valid.** A JWT can be forged if its signature and token constraints are not verified. Do not trust `sub` simply because there are three dot-separated segments.
- **`iss`, `aud`, and token purpose matter.** An API must verify that an access token came from the right issuer, is intended for that API, has not expired, and satisfies other policies. An **OIDC ID token** conveys authentication information to the receiving client; do not use it in place of an access token to call APIs.
- **`sub` does not automatically represent a human.** In some types of access tokens, the subject may refer to an application/service account; understand how the issuer defines `sub` for that token type.
- **`sub` may be a pairwise identifier.** An IdP may issue different subjects per application group (sector) to limit cross-app tracking; do not assume one person always has the same `sub` across all applications.
- **Email is not a safe identifier for auto-merging accounts.** Emails can change, be recycled, be unverified, or collide across sources. `email_verified` clarifies an email attribute within the issuer's context, but does not prove two identities at two issuers belong to the same subject.
- **IdP identifier and internal `accountId` are two separate keys.** Design linking, unlinking, IdP changes, tenant transfers, and account recovery explicitly rather than assuming they are identical.

One way to store identity links:

| issuer | subject | account_id | verified_at |
|---|---|---|---|
| `https://login.company-a.example` | `user-0182` | `A-104` | Timestamp when link was verified |
| `https://login.partner-b.example` | `p-667` | `A-104` | Timestamp when link was verified |

In a real database, enforce a unique constraint on **(issuer, subject)** and build a workflow to manage link changes; this table only illustrates the data model.

## 7. Distinguishing subject, actor, and represented party

In distributed systems, the question "who is calling the API?" may involve **multiple identity layers**:

1. **End user:** An requests report generation in the web app.
2. **Client application:** The app's frontend or backend sends the request.
3. **Workload/service:** The reporting service calls the storage service using its own machine identity.
4. **Delegated subject:** A service executes a task *on behalf of* An within granted scopes.

| Scenario | Identities to distinguish | Risk if conflated |
|---|---|---|
| An calls API directly with a session | Principal representing An | Using wrong account principal, accessing data not belonging to An |
| Worker runs scheduled task without a direct user | Worker's service principal | Wrongly assigning user privileges or running tasks without dedicated rules |
| Reporting service calls document service on An's behalf | Service principal **and** An's delegation context, if protocol/policy requires | **Confused deputy**: broad-privilege service performs actions An is not permitted to take |
| Support staff granted access to assist a customer | Staff identity, affected customer, and support reason/session | Cannot trace who performed the action; granting access beyond support scope |
| Admin chooses "view as user" | Original actor is admin, target subject is impersonated user | Audit logs mistakenly record the user as the actual actor |

Do not replace the service's principal with a caller-supplied `X-User-Id` header and treat it as user authority. For inter-service delegation, the system needs a verified mechanism to propagate user identity, delegated scopes, and the executing service identity; whether to pass access tokens, use token exchange, or adopt another delegation pattern must match the architecture and trust boundaries.

**Audit logs should distinguish:** acting actor, affected subject/customer, service identity, action, resource, tenant, outcome, and correlation ID. Avoid logging passwords, private keys, access tokens, or session secrets.

## 8. Java and Spring Security example: using principal from security context

Suppose a document-reading API is protected by a **JWT access token** from a configured trusted IdP. The following Spring Security example illustrates retrieving the verified principal. `DocumentService`, `DocumentView`, and `ExternalIdentity` are illustrative application classes.

~~~java
// Illustrative configuration: application acts as an OAuth2 Resource Server.
// Must configure issuer, JWT decoder/verifier, and audience appropriate for the API.
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/documents/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}

record ExternalIdentity(String issuer, String subject) {}

@RestController
class DocumentController {
    private final DocumentService service;

    DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/api/documents/{id}")
    DocumentView read(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable UUID id) {
        // Spring Security has verified the token per Resource Server config.
        // Ensure config accepts the right issuer and audience intended for this API.
        ExternalIdentity identity = new ExternalIdentity(
            jwt.getIssuer().toString(),
            jwt.getSubject()
        );
        return service.readAs(identity, id);
    }
}
~~~

Key logic in the service layer (Java pseudocode):

~~~java
DocumentView readAs(ExternalIdentity identity, UUID documentId) {
    // 1. Look up the verified external identity.
    Account account = accounts.findByExternalIdentity(
        identity.issuer(), identity.subject()
    ).orElseThrow(AccessDeniedException::new);

    // 2. Locate resource only within the account's active tenant scope.
    Document document = documents.findById(documentId)
        .orElseThrow(ResourceNotFoundException::new);

    // 3. Decide permission for the specific action and object.
    if (!policy.canRead(account, document)) {
        throw new AccessDeniedException("Access denied");
    }
    return DocumentView.from(document);
}
~~~

The example omits full models, dependencies, and exceptions; the goal is to show responsibility boundaries. `Account` must have valid status and tenant membership; `policy.canRead` must evaluate both tenant and relationship to the document. For list queries, filter by permissions at the data layer to avoid leaking records. When hiding resource existence, policy may consistently return 404 instead of 403.

**Why doesn't this code accept `userId` from the URL or body?** Because the client has no authority to choose who it is; the backend extracts the identity from the verified security context. `jwt.getSubject()` is safe only within a properly configured verification pipeline. Decoding a payload manually via Base64 or `JWT.decode(...)` without verification leaves `sub` untrusted.

### Specific note on Java `Principal` and JAAS `Subject`

~~~java
// Java SE API: a Principal represents an identifier.
Principal principal = () -> "account:A-104";
String principalName = principal.getName();

// JAAS API: a Subject can hold multiple principals.
Subject subject = new Subject();
subject.getPrincipals().add(principal);
~~~

This snippet only illustrates how the types relate. **Constructing a `Principal` or `Subject` directly is not equivalent to successful authentication**; a manually instantiated Java object carries no verified evidence. Establishing a trusted security context must be handled by the appropriate authentication mechanism.

## 9. Subject and principal across the identity lifecycle

Both terms remain useful after login:

| Stage | Identity problem to solve |
|---|---|
| **Registration and provisioning** | Establish account/subject in the application; distinguish account creation from real-world human proofing |
| **Login via password, MFA, passkey, or certificate** | Prove control of the authenticator/credential bound to the expected identity; defend against phishing, guessing, and replay |
| **Issuing sessions/tokens** | Bind subsequent requests to the authenticated principal; check validity, bindings, and session/token limits |
| **Federated login / federation** | Map IdP-issued subject to internal account by policy, avoiding issuer and subject confusion |
| **Identity linking and unlinking** | Verify control before modifying the relationship between external identity and account; prevent account takeover |
| **Authorization / tenant switching** | Evaluate principal in the active tenant against current policy, object, and action |
| **Account recovery** | Re-verify identity control through a sufficiently trusted workflow; prevent wrongful recovery into someone else's account |
| **Revocation / account locking** | Define when issued security contexts, sessions, and tokens cease to be accepted |

For example, switching login methods from password to passkey **does not require changing `accountId`**. However, if account linking is flawed, an attacker could attach their own login method to a legitimate account and continue logging in even after the real user changes their password. Therefore, account linking and recovery mechanisms must verify the **acting subject** and enforce proper proof of control.

## 10. Common design mistakes

| Bad practice | Consequence | Proper design |
|---|---|---|
| Setting principal from client-sent `X-User-Id` or body `userId` | Identity spoofing, horizontal account access | Obtain principal from security context after authentication; validate client input against policy |
| Using email as unique key across all IdPs | Wrong account matching/merging, account takeover via recycled email | Use `(verified issuer, subject)` and a verified linking flow |
| Reading JWT `sub` without verifying the token | Trusting an arbitrary subject crafted by an attacker | Verify token signature, claims, and intended use against trusted config |
| Treating a service principal as proof of end-user consent | Service becomes a broad-privilege agent acting improperly for users | Separately manage service identity, user identity, and delegation |
| Treating `role = ADMIN` as an identity type | Role changes cause permission confusion and multi-tenant bugs | Separate subject identity from authorization attributes |
| Checking only `isAuthenticated()` and allowing edits on any resource | Broken Object Level Authorization / IDOR | Check authorization per action and target object |
| Using display name/email in audit logs | Hard to trace on name collisions, renames, or IdP changes | Log stable namespaced identifier, actor, resource, timestamp, and outcome |
| Trusting all identity headers from a reverse proxy | Header spoofing and privilege escalation | Explicitly define trusted proxies, strip/overwrite untrusted headers, and secure internal links |
| Caching roles/permissions for the entire session regardless of changes | Revoked users can still operate | Design permission refresh and appropriate revocation strategies |

Logging in with **MFA or phishing-resistant passkeys** increases confidence in the AuthN result, yet **does not eliminate AuthZ flaws or identity-linking bugs**. Likewise, a validly signed token can still be misused if audience, tenant, object-level permissions, or client-vs-end-user distinctions are ignored.

## 11. Test matrix: identity → principal → authorization

Suppose document D-1 belongs to account A-104 in tenant T1; document D-2 belongs to account B-205 in tenant T2. The goal is to verify both the resolved identity and access scope:

| Test case | Principal/evidence | Expected result |
|---|---|---|
| Valid login, access D-1 | Verified subject mapped to A-104, has read permission in T1 | Allow reading authorized fields |
| Same user changes URL to D-2 | Still A-104, has no permission in T2 | Deny; do not leak T2 data |
| Client sends `userId=B-205` to read D-2 | True principal remains A-104 | Do not switch identity based on self-asserted parameter |
| JWT has valid `sub` but wrong `iss` | No trusted identity from accepted issuer | Reject token or reject mapping per configuration |
| Signed JWT has `aud` meant for another API | Token is not intended for current API | Reject authentication |
| Two IdPs both issue `sub="42"` | Two distinct `(iss, sub)` keys | Do not auto-merge the two accounts |
| Worker has valid service token without An's delegation | Service identity, no authority to act for An | Deny operation requiring An's permissions |
| Employee removed from tenant T1 after login | Principal may still identify the employee | Updated tenant permissions take effect per revocation strategy |
| User recovers account | Recovery evidence meets/fails requirements | Re-bind authenticator only to the right account after verification |

When implementing automated tests, assert both **HTTP responses** and **actual side effects**: was the database modified, did an export contain another tenant's data, did audit logs record the true actor, and were tokens/credentials leaked?

## 12. Scenario exercise

A company runs a multi-tenant platform. An API receives:

~~~http
GET /api/tenants/T2/reports/R-50
Authorization: Bearer <An's-access-token>
X-User-Id: admin
~~~

The token is valid and authenticates An's principal; An is a member of tenant T1. Meanwhile, R-50 belongs to tenant T2. The backend currently uses `X-User-Id` as the actor for permission lookup and ignores the actual tenant information.

**Questions:**

1. Who is the real subject/actor of the request? Which principal must be used?
2. Why cannot `X-User-Id: admin` be used as authentication evidence?
3. Why is a valid access token not enough to return R-50?
4. What conditions must be checked before returning the report?

**Suggested answers:**

1. In the user context, the actor is An; the API must take the principal created by the authentication layer from the verified token. If an intermediate service is involved, distinguish the service actor from the represented user.
2. Client-controlled headers are untrusted input. An attacker can change them to any name; they must never alter the principal.
3. A valid token only establishes identity/authentication context and token scope. AuthZ must still evaluate An's permissions on tenant T2 and report R-50.
4. Verify token issuer/audience/expiration; map identity to the right account; verify membership in tenant T2; check `report:read` permission; check relationship to R-50; verify report status and other business conditions. Deny if any required condition fails.

## 13. Key takeaways

- **Subject** is the entity referenced or acting in a context; **principal** is the identity representation used by security components. Exact semantics depend on the model, protocol, and framework.
- **Principals are distinct from credentials and permissions.** Passwords, MFA, passkeys, and certificates establish authentication; roles and permissions govern allowed actions.
- **Do not assume human, account, external identity, and principal are identical.** One person can have multiple identities, one account can link multiple IdPs, and services have their own principals.
- **OIDC/JWT `sub` must be interpreted alongside issuer and token context.** Trust claims only after protocol/token verification; never use email to auto-merge identities.
- **All permission checks use a principal from a trusted source**, then apply policy for the specific action, object, and tenant. Client-asserted headers or IDs never create a trusted identity.
- **When intermediaries or delegation exist**, distinguish the executing actor from the represented party to prevent confused deputy flaws and preserve traceable audit logs.

Mastering subject and principal establishes sound trust boundaries across login, session management, token usage, identity linking, and account recovery—and prevents strong authentication mechanisms from being undermined by broken identity mapping or authorization.

# How User Federation Differs from Identity Brokering

An organization states that its users "live in Active Directory" and wants them to sign in to applications through Keycloak. That information alone is not enough to choose an architecture. Keycloak can connect directly to the directory over LDAP, or redirect users to an enterprise IdP that uses that same directory behind the scenes.

Both approaches allow users to use their existing identities, but they differ in where authentication occurs, the path credentials take, data update permissions, how MFA is applied, and operational dependencies.

Within the scope of Keycloak, **user federation** primarily connects the user model and authentication capabilities to an external user store; **identity brokering** establishes a trust relationship with an identity provider to receive authentication results over a protocol. This lesson focuses on distinguishing the two mechanisms for designing a centralized identity management platform, broadly applicable to applications using OIDC/SAML and directory systems.

## 1. Looking at the Actual Integration Interfaces

In the Keycloak Admin Console:

| Configuration Area | Connected Target | Examples |
|---|---|---|
| User Federation | External user store or user management provider | LDAP/Active Directory via a supported provider |
| Identity Providers | External provider of authentication results | OIDC IdP, SAML IdP, social login providers |
| Clients | Applications trusting Keycloak | OIDC learning portal, SAML internal portal |

The term "federation" in industry documentation can be used broadly to include relationships between IdPs. Therefore, when working with Keycloak, you need to state clearly whether you are using the User Federation feature or Identity Providers, and specify the protocol at each connection.

Do not classify solely by product brand. An enterprise identity infrastructure may provide LDAP, Kerberos, OIDC, or SAML through different components. It is the endpoints and integration contracts that Keycloak uses that determine how the system behaves.

## 2. User Federation: Keycloak Works with the User Store

A common example is Keycloak using the LDAP provider to search for users, read attributes, and verify passwords against the directory.

```mermaid
flowchart LR
    U[User] --> A[OIDC or SAML Application]
    A --> K[Keycloak]
    K -->|Lookup and authentication per configuration| L[LDAP / Active Directory]
    K --> D[(Keycloak Data and Sessions)]
```

For a typical LDAP password flow:

1. The application initiates login through Keycloak using the application's protocol.
2. The user enters credentials on Keycloak's login interface.
3. Keycloak looks up the user through the configured user model/provider.
4. The LDAP-related authentication step is executed with the LDAP server per configuration.
5. Keycloak performs any additional flow steps, creates an appropriate session, and issues the result to the application.

Notable point: the application still uses OIDC or SAML with Keycloak. User federation does not force business applications to verify LDAP passwords themselves.

Keycloak provides an LDAP/AD provider with import, edit, and synchronization modes described in [LDAP and Active Directory](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/user-federation/ldap.adoc).

### Where Do Credentials Travel?

In the password example above, Keycloak participates in receiving credentials to perform authentication through the provider. Therefore, Keycloak, the HTTPS transport to it, the secured LDAP connection, and the permissions of the directory bind account all fall within the scope that must be protected.

This describes the LDAP password flow, not a claim that every user federation approach requires users to enter a password at Keycloak. A design using Kerberos/SPNEGO or another provider mechanism has its own authentication path that must be evaluated according to the actual configuration.

### Importing Profiles Is Not Importing Passwords

When Import Users is enabled, LDAP user data can have a representation in the Keycloak database. You must not infer that LDAP passwords have been copied there for Keycloak to verify independently later.

You must distinguish between importing attributes and actively creating or changing a local credential in a mode that allows it. A new credential managed by Keycloak is a different architectural decision from copying original passwords from the directory.

## 3. Identity Brokering: Keycloak Receives Results from an External IdP

With brokering, the user is redirected to an external IdP. That IdP enforces its own authentication policy and then returns the result to Keycloak.

```mermaid
flowchart LR
    U[User via Browser] --> A[OIDC or SAML Application]
    A --> K[Keycloak Broker]
    K <-->|OIDC or SAML| I[Enterprise IdP]
    I --> L[Identity Store Behind IdP]
    K --> D[(Linked Users and Keycloak Sessions)]
```

Conceptual flow:

1. The application initiates login through Keycloak.
2. Keycloak selects or lets the user select an appropriate provider.
3. The browser navigates to the external IdP to authenticate.
4. Keycloak receives and validates the protocol response.
5. The external identity is recognized via an existing link, or goes through the first-login creation/linking policy.
6. Keycloak applies any additional steps and issues its own result to the application.

The broker mechanism is described in [Integrating identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker.adoc).

In a standard redirect flow, upstream credentials are provided at the external IdP. Keycloak trusts an authentication result that has been verified according to the protocol, rather than directly verifying that person's LDAP password.

The external IdP may use LDAP behind the scenes. That does not turn the OIDC/SAML connection between Keycloak and the IdP into an LDAP federation. The actual path is:

```text
Application → Keycloak → External IdP → IdP's directory
```

## 4. Comparison by Responsibility

| Criterion | User Federation with LDAP | Identity Brokering via OIDC/SAML |
|---|---|---|
| Direct integration point | LDAP user store | External IdP |
| What Keycloak needs from outside | User data and authentication/update capabilities supported by the provider | Authentication result, claims, or assertions per the trust relationship |
| Typical UI flow | User enters credentials at Keycloak | User is redirected to the external IdP |
| Who verifies the original password in the typical example? | LDAP verifies during orchestration by Keycloak | External IdP per its own policy |
| Keycloak's role toward applications | Issues tokens/assertions and manages its own sessions | Issues tokens/assertions and manages its own sessions |
| Data in Keycloak | Depends on Import Users, mappers, and storage mode | Has user representation/link per the broker model used |
| External attribute updates | Depends on Edit Mode, mappers, and LDAP permissions | Does not inherently have write-back capability to the IdP |
| External MFA | An LDAP connection alone does not carry an IdP's MFA result | Can carry authentication level signals if provided by protocol and configuration |
| External session requiring logout coordination | No additional IdP web session solely from using LDAP | May have an upstream IdP session |
| Dependency point for new authentication | LDAP and related authentication components | External IdP endpoints and policy |

This table uses typical cases for comparison. Features such as Kerberos, local credentials, custom providers, or session policies can alter part of the behavior, but do not erase the fundamental difference between communicating with a user store and communicating with an IdP.

## 5. Authoritative Data Sources and Storage Models

### 5.1. User Federation Can Have Local Data

If Import Users is enabled for LDAP, Keycloak can import users on demand or through a configured sync. Certain Keycloak-managed data needed to support features may require local storage.

If user import is disabled, the provider supplies data according to the supported model and carries limitations on storing attributes, metadata, or features. You should not disable import solely to keep the database "cleaner" without checking the system's requirements.

Importing users and caching are also different. An imported record is stored state per the model; a cache is an acceleration mechanism with an expiration or invalidation rules. Neither automatically turns an external authentication dependency into a safe offline mechanism.

### 5.2. Brokering Can Also Create Users in the Realm

Brokering does not mean Keycloak merely forwards tokens and forgets the user. The system needs an appropriate account and linking model to bind external identities to internal permissions, data, and sessions.

The First Broker Login Flow determines the path for creating a new account or handling an existing one when an external identity is not yet linked. The documentation warns that automatic merging based on data such as email can introduce risks in [First login flow](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc).

### 5.3. Separating Ownership per Field

Example data contract:

| Data | Possible Chosen Owner |
|---|---|
| Employee ID | HR system/enterprise directory |
| Corporate email | Controlled enterprise source |
| Community display name | User, if policy permits |
| Application admin role | Internal approval process |
| Partner membership status | Trusted partner source combined with internal policy |
| Additional authenticators at Keycloak | Keycloak and the organization's enrollment/recovery process |

Do not treat two sources as simultaneous absolute owners without conflict rules. An LDAP sync or broker login can overwrite edits made elsewhere.

## 6. Synchronization and Write Permissions Differ

### With LDAP Federation

Edit Mode affects how changes are handled. It can be understood at a directional level:

| Mode | Meaning to Verify |
|---|---|
| READ_ONLY | Does not allow Keycloak to update LDAP attributes/credentials managed under this mode |
| WRITABLE | Allows writing supported changes back to LDAP when mappers and directory permissions allow |
| UNSYNCED | Certain changes are kept in Keycloak and not automatically written back to LDAP; divergence must be managed |

Import Users, Edit Mode, and mappers must be reviewed together. Changing one option does not mean all existing mappers automatically reconfigure themselves for the new goal.

Write permission also depends on the bind account and LDAP rules. Selecting WRITABLE in the UI cannot bypass directory ACLs, password policies, or schema constraints.

### With Identity Brokering

Identity provider mappers use data from the external result to import or update data according to their sync mode. That does not by default create an administrative channel to write profiles back to the IdP.

Mappers that ingest data and protocol mappers that issue data to applications are two distinct layers. A claim imported onto a user is not guaranteed to automatically appear in every token for every client.

Refer to [Mapping claims and assertions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/mappers.adoc) to cross-check provider mapper mechanisms and sync modes.

### Do Not Confuse Update Time with Access Revocation Time

A scheduled sync has latency. A mapper that only updates on user login also has latency. Already-issued tokens also have their own lifecycle.

If an employee is removed from a group at 10:00, you must determine when Keycloak data changes, when new tokens reflect the new permissions, and how long old tokens continue to be accepted by APIs. The answer cannot simply be "federation is enabled."

## 7. SSO and MFA Are Not Automatically Equivalent

### Connecting a Directory Does Not Carry Over an IdP Web Session

LDAP federation enables Keycloak to authenticate users with enterprise credentials. After Keycloak authenticates them, applications can benefit from SSO via the Keycloak session.

However, LDAP alone is not equivalent to using a login session on another enterprise IdP. A user already signed in to an external IdP portal does not automatically make Keycloak aware of that session if Keycloak only has an LDAP connection.

A Kerberos/SPNEGO design may provide a different experience through its corresponding mechanism. That part must be explicitly stated in the architecture, rather than attributing everything to "using AD."

### LDAP Does Not Automatically Carry an IdP's MFA

If the enterprise IdP has an MFA policy, connecting Keycloak directly to LDAP does not automatically inherit that policy or MFA signal. Keycloak must have its own appropriate authentication flow or another supported integration mechanism.

If brokering through an IdP, you can leverage the authentication result the IdP provides, but you must still verify assurance level, tenant, method, and freshness per the contract. A provider name or a statically injected claim is insufficient as evidence.

### Additional Steps in Keycloak

Keycloak can require additional factors in its flow when credential storage capabilities and configuration support it. With brokering, the Post Login Flow is one place to evaluate for adding checks after the provider; with LDAP federation, checks reside in the appropriate Keycloak authentication flow.

Do not assume that configuring a factor in a realm automatically applies to every login path. You must test users without the factor enrolled, existing SSO sessions, and other providers.

## 8. Sessions, Logout, and User Lifecycle

### LDAP Federation

In a pure LDAP design, there is no extra upstream IdP web session created simply because Keycloak just authenticated against the directory. Logout typically focuses on applications and Keycloak, along with token lifecycles.

A user being locked or deleted in LDAP must be verified through the provider, cache, and imported-user handling policies. It does not automatically guarantee that every session or issued JWT at applications is immediately invalidated.

### Identity Brokering

Application sessions, Keycloak sessions, and upstream sessions can all exist. Logout requires coordinating the protocols supported by each party. Signing out of Keycloak while an upstream session remains active can cause the next login to complete very quickly.

Similarly, disabling a user upstream does not necessarily cause an existing Keycloak session to vanish automatically without a mechanism and policy connecting the two events. Acceptable revocation latency must be clearly defined.

### Common Questions on Offboarding and Loss of Access

Regardless of which mechanism is used, the design must answer:

- What event causes the user to lose access?
- Which source detects that event, and how is the evidence transmitted?
- How are user data, roles/groups, online sessions, and offline permissions handled?
- When do APIs learn of the change?
- Are any other login paths or credentials still active?

Identity connection features solve part of the data/authentication path. Lifecycle governance processes must address the entire access outcome.

## 9. Operational Dependencies and Outages

| Incident | LDAP Federation | Brokering via IdP |
|---|---|---|
| External source unreachable | Authentication/lookups requiring LDAP can fail | Logins requiring upstream can fail |
| Profile already exists in Keycloak | Does not prove passwords can be verified when LDAP is disconnected | Does not prove upstream authentication can be bypassed |
| Keycloak session still valid | May still be reused per policy | May still be reused without going upstream |
| Integration credential expired | Bind account or connection info needs fixing | Client secret/certificate or trust config needs fixing |
| Source structure changes | DN, filters, attributes, and mappers can be affected | Claims, issuer, subject, or metadata can be affected |
| System clock skew | Can affect TLS/Kerberos/MFA depending on components | Can cause tokens/assertions and sessions to be rejected |

Do not turn an external source outage into a self-login path using cached data without an explicit policy and design. A stored profile record is not evidence that the accessing user has authenticated.

### Scalability

LDAP federation requires evaluating searches, filters, user counts, caches, synchronization, and connection permissions. A large listing operation or bursty sync can place load on the directory.

Brokering requires evaluating redirect latency, token/userinfo endpoints, IdP rate limits, key management, and session handling capacity. It reduces Keycloak's need to access the directory directly, but does not eliminate dependency on external infrastructure.

In both models, multiple Keycloak nodes do not fix an LDAP source or IdP that is a single point of failure. You must examine the entire dependency chain and test real failures.

## 10. When to Choose Which Mechanism?

| Requirement | Direction to Evaluate First |
|---|---|
| Have an LDAP directory, want Keycloak to provide the UI and orchestrate authentication for apps | User federation with LDAP |
| Have an enterprise IdP already managing MFA, sessions, and organizational login | Brokering over a protocol supported by the IdP |
| Partner only provides OIDC/SAML, no directory access allowed | Identity brokering |
| Need to read/write directory attributes directly per granted permissions | LDAP federation with appropriate mappers/edit mode |
| Want social login | Identity Providers/brokering |
| Need users to continue authenticating on the partner's system | Brokering, if required contracts are satisfied |
| Need multiple user sources in one realm | Can be combined, but identity mapping and collision handling must be designed |

This is a starting point for evaluation, not a conclusion based on a single row of requirements. Network constraints, data, assurance levels, governance capabilities, and support responsibilities can all determine the final choice.

### Example A: Internal Directory Without a Suitable IdP

An enterprise has LDAP managing employees and wants applications to use OIDC uniformly via Keycloak. The team evaluates LDAP federation, least-privilege read access, secure connections, Import Users, mappers, and Keycloak MFA flows.

Each application does not need to access LDAP. Applications only trust Keycloak, while finding and authenticating users resides at the identity layer.

### Example B: Enterprise IdP Is Already Where Authentication Policy Is Enforced

An enterprise has an IdP supporting OIDC/SAML, MFA, and access policies that must stay centralized. The team evaluates brokering so Keycloak receives the IdP's results and then serves internal applications.

You must still verify transmitted data and authentication assurance levels, first login/account linking, internal authorization, logout, and revoked users. Choosing brokering does not complete these parts automatically.

### Example C: Employees and Partners Use Different Sources

A realm can have an LDAP source for one group and an external IdP for another. However, usernames, emails, tenants, and roles must have clear rules. Do not assume Keycloak will automatically merge every account with matching email across multiple sources correctly.

If the same person has both an LDAP account and a brokered identity, an evidence-based linking process and testing of the user model's capabilities are required. Do not use delete-and-recreate workarounds to avoid conflicts if applications tie business data to the old user.

## 11. User Identification and Migrating Between the Two Models

### Identifiers Must Be Scoped

A stable directory identifier, username, email, and OIDC subject have different properties. With OIDC, issuer and subject must be evaluated together; email does not carry equivalent guarantees of uniqueness and stability. Refer to [OpenID Connect Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0-errata2.html#ClaimStability).

Conceptual model example:

```text
LDAP source:
  directory: corporate-directory
  stable-directory-id: GUID-EXAMPLE-001

Brokered identity:
  provider-alias: corporate-oidc
  issuer: https://idp.example.org
  subject: EMP-EXAMPLE-001

Identity received by application:
  issuer: Keycloak realm trusted by the application
  subject: value Keycloak issues for the corresponding client context
```

Do not assume these three subject/ID values are equal by default. Also do not use a mutable email as the join key for business data without a handling policy.

### Migration Must Protect Account Continuity

If migrating from LDAP federation to brokering through an enterprise IdP, you must build a mapping table linking old source–external identity–Keycloak account. You must preserve permissions, application data, and audit history as required.

The test plan must include users with duplicate emails, changed usernames, missing attributes, disabled accounts, and multiple authentication methods. You must also define how the old path is disabled or retained; a remaining active old path can bypass the new policy.

Do not promise an architecture change with a guarantee that applications will definitely see no identity change. If users are recreated or issued subjects differ, applications may treat them as new users.

## 12. Common Misconceptions

| Misconception | Understanding to Use |
|---|---|
| Importing LDAP users imports LDAP passwords too | Profile import and credential verification are two separate parts |
| A broker simply forwards the raw upstream token | Keycloak validates the result and issues its own result to clients |
| Having AD means you must use LDAP | Examine which services/protocols the identity infrastructure actually provides |
| Having LDAP automatically gives SSO from all enterprise systems | SSO depends on sessions and the integrated authentication mechanisms |
| If the external IdP has MFA, going straight to LDAP gets that MFA too | An LDAP connection does not automatically carry an IdP's MFA policy or evidence |
| Two sources sharing an email means it is the same user | Identity policy and linking evidence are required |
| User data exists in Keycloak, so users can still log in if the external source disconnects | Stored profiles do not replace authentication evidence |
| Federation or brokering automatically solves immediate deprovisioning | Sync, sessions, tokens, and revocation handling must be designed |
| Multiple sources in one realm automatically create tenant isolation | Tenant authorization must be designed and enforced separately |

## 13. Design Check Exercise

An organization has an employee directory, an enterprise IdP using that directory, and a partner providing only SAML. The learning application needs to use OIDC with Keycloak.

Draw two options for employees: Keycloak connecting directly to LDAP and Keycloak brokering via the IdP. In each option, mark where users enter credentials, where MFA is enforced, the source of each attribute, the sessions created, and the handling path when an employee leaves.

Then add the partner's SAML IdP and answer:

1. Does the application need to know about LDAP or upstream SAML?
2. Which responsibilities do the enterprise IdP and the LDAP directory manage differently?
3. Which data is stored in Keycloak and which data is only received at authentication time?
4. If two sources return the same email, who is allowed to decide account linking?
5. When an external source goes down, which access paths remain permitted by policy?
6. After a user loses access at the source, how long do old tokens and sessions remain effective?

A clear design must demonstrate four elements: whether Keycloak is connecting to a user store or an IdP, which path authentication evidence takes, which source has authority over data and access rights, and how session/token lifecycles are managed. That is the basis for choosing user federation, identity brokering, or a controlled combination of both.
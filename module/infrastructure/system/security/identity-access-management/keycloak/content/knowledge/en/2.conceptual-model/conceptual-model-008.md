# Identity Provider vs. User Federation

In Keycloak, **Identity Providers** and **User Federation** solve two different integration patterns. An identity provider is configured so Keycloak accepts login results from an external identity provider. User federation connects Keycloak to a user store—commonly LDAP or Active Directory—to query and process identities through an appropriate provider.

The primary distinction is whether **Keycloak is trusting an authentication outcome via a login protocol, or accessing a user data source**. Both can cause external accounts to appear in Keycloak, so looking only at the Users list is not enough to identify the mechanism.

## 1. Clarifying the naming

"Identity provider" is a broad role in identity management. Keycloak itself can also act as an IdP for applications. In this article, when comparing against User Federation, "IdP" refers to an **external provider configured under Identity Providers**, while Keycloak acts as the **identity broker**.

User federation is the name of Keycloak's feature group for integrating user stores. It is not synonymous with every kind of identity linking in the broad sense. In particular, an object named "federated identity" in APIs or linking data may refer to a brokered IdP account rather than LDAP User Federation.

| Question | Identity provider via brokering | User federation with LDAP in the example |
|---|---|---|
| What does Keycloak integrate with? | A system providing login outcomes | A user directory/store |
| Typical channel | OIDC or SAML with external IdP | LDAP/LDAPS and related provider mechanisms |
| Where does the user log in? | Typically redirected to the external IdP | In standard password flows, entered at Keycloak and verified against LDAP |
| What does Keycloak trust? | Valid protocol responses from the configured IdP | Query/verification results from the configured user source |
| What must be managed? | Trust, callbacks, mappers, and account linking | Directory connectivity, record identifiers, mappers, and import/edit/sync modes |

The columns compare common cases. User federation can include mechanisms like Kerberos; do not infer that every federation method requires users to submit passwords into a Keycloak form.

## 2. Identity brokering: accepting authentication outcomes from another IdP

Suppose the training portal lets employees log in using the enterprise identity system. The application integrates only via OIDC with Keycloak. Keycloak maintains a separate OIDC or SAML relationship with the enterprise IdP.

```mermaid
sequenceDiagram
    actor U as Employee
    participant A as Training portal
    participant K as Keycloak
    participant I as Enterprise IdP
    U->>A: Access page requiring login
    A->>K: Start login
    K->>I: Redirect user to IdP
    I->>U: Perform authentication
    I-->>K: Protocol authentication result
    K->>K: Verify and process identity linking
    K-->>A: Complete application-side login
```

This diagram abstracts redirects and message exchanges to clarify responsibilities. In this redirect-based login, enterprise passwords are entered and verified at the enterprise IdP; Keycloak processes the protocol authentication result returned.

Keycloak must verify the trust relationship and corresponding messages, then handle the identity within its realm. How a user is created or linked on first login depends on the First Login Flow; how attributes are updated depends on mappers and sync mode. [Keycloak — Integrating identity providers](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker).

### There are two protocol relationships

```text
Application  <---- OIDC ---->  Keycloak  <---- OIDC or SAML ---->  External IdP
```

Keycloak provides login to the application while consuming login services from the external IdP. The application typically receives tokens issued by Keycloak for the application-facing relationship. Tokens or assertions from the external IdP do not automatically become tokens accepted by every internal API.

### Account linking is a security decision

Suppose user `an` already exists in Keycloak, and an IdP later returns the same email as that account. Matching email alone is not sufficient grounds to merge two identities without verification. If the external source allows self-asserted emails, uncontrolled automatic linking could transfer access to an existing account to someone else.

The design must define which IdP sources are trusted, which attributes are verified, and which steps prove control over the existing account. Linking-step behavior can change across versions, so verify against the actual deployed flow. [Keycloak Upgrading Guide — verifying accounts in First Login Flow](https://www.keycloak.org/docs/latest/upgrading/index.html).

## 3. User federation: using an external user store

Suppose an enterprise has an LDAP directory containing employee accounts and wants Keycloak to use that source to handle login. Keycloak configures an LDAP provider, specifying user search scopes, record identifiers, and attribute mappings.

In a typical LDAP password flow:

```mermaid
sequenceDiagram
    actor U as Employee
    participant A as Training portal
    participant K as Keycloak
    participant L as LDAP directory
    U->>A: Access page requiring login
    A->>K: Start login
    K->>U: Display authentication step
    U->>K: Provide login credentials
    K->>L: Query and verify per provider configuration
    L-->>K: Result from user store
    K->>K: Complete remaining authentication steps
    K-->>A: Complete application-side login
```

LDAP does not need to serve an OIDC/SAML browser page in this model. Connections run primarily from the Keycloak server to the directory. Keycloak still issues login results/tokens to clients according to the client protocol.

The LDAP provider supports mapping directory data into Keycloak's user model. Details such as where users are searched, which attribute acts as username, which stable identifier links records, and write permissions all affect behavior. [Keycloak — LDAP and Active Directory](https://www.keycloak.org/docs/latest/server_admin/#_ldap).

### Import Users is not copying passwords

When import is enabled, Keycloak can maintain local user records linked to the LDAP source and sync data according to configuration. This does not mean Keycloak copied LDAP passwords into its own database. In typical LDAP authentication, passwords are still verified against the directory.

Without importing users, storing extra local data and using certain features depend on the provider and mappings. Thus, choosing import is not merely a performance toggle; it affects the storage model and available capabilities.

### Edit mode and mappers determine update direction

| LDAP edit mode | Meaning to understand |
|---|---|
| `READ_ONLY` | Disallows updating mapped attributes and passwords through the management path described by this mode |
| `WRITABLE` | Allows writing supported changes back to LDAP when permissions and configuration allow |
| `UNSYNCED` | Some changes are kept in Keycloak local storage, which can cause data to diverge from LDAP |

Read the mode together with mapper configuration and the deployed version. In particular, do not claim every password change always flows back to LDAP in every mode; local overrides can change how an account authenticates. [Keycloak Server Administration — LDAP edit mode](https://www.keycloak.org/docs/26.8.0/server_admin/#_ldap).

## 4. Mappers on the two sides have different targets

The term "mapper" appears in multiple places and is easily confused:

| Mapper type | Conceptual source and target |
|---|---|
| LDAP mapper | Directory attributes/relationships → user model and corresponding relationships in Keycloak |
| Identity provider mapper | Information from external IdP → data or mappings inside the realm per configuration |
| Client protocol mapper | Effective data in Keycloak → claims/attributes in protocol outputs for the client |

For example, an LDAP group `TrainingAuthors` does not automatically become a `course-editor` role in an access token. You need configuration to represent/map the relationship appropriately, and tokens must be issued with the proper mappers and role scopes. Finally, the API must still enforce course-editing permissions.

Similarly, a `department` claim from an IdP does not prove it is a trustworthy governance attribute if the external source or user can change it arbitrarily. Identify the authoritative source and edit permissions before using such data for authorization.

## 5. Choosing a mechanism based on available integration points

### Scenario A: enterprise already has an IdP with its own login policy

Employees already use SSO and MFA at the enterprise IdP; the integration team is given OIDC/SAML metadata but has no direct directory access. Brokering is the appropriate mechanism for consuming authentication results from that system.

The next design questions are the assurance level of MFA results, account linking behavior, and synced attributes. The fact that an IdP "supports MFA" does not prove the current login satisfied the application's authentication requirements.

### Scenario B: LDAP exists, and Keycloak should orchestrate the login experience

Operations has directory access and wants accounts kept there, while Keycloak provides OIDC/SAML to applications. User federation is the mechanism to use the directory as a user source.

Determine query/write permissions, connection protection, import mode, and how data changes flow. The account used to connect to the directory should be granted only needed permissions rather than defaulting to full directory admin privileges.

### Scenario C: enterprise has both a directory and an IdP

Having LDAP does not compel choosing federation. Having an IdP also does not mean every account must be brokered. Choose the integration path based on the authoritative authentication source and the responsibilities you want to retain.

If both are deployed for the same user population, establish a clear identifier and linking strategy to avoid creating two accounts for one person or merging two people by mistake. Do not rely on display names or matching emails to resolve this automatically.

## 6. Account lifecycle and impact when external sources change

Successful login is only one point in the lifecycle. Systems must also handle users changing names, switching departments, leaving the company, or having accounts locked.

| Event | For brokering, determine | For LDAP federation, determine |
|---|---|---|
| Attribute changes | When do mappers update; are local edits preserved? | Are attributes read live or from local copy; when do syncs run? |
| Account locked at source | How are new logins and existing sessions affected? | How does the provider check lock state, and how does caching affect it? |
| External source outage | Which IdP login flows fail? | Which queries and checks require a reachable directory? |
| User leaves organization | Who revokes permissions and links in Keycloak/apps? | Who syncs status and cleans up related data? |

Seeing a user in Keycloak's database does not guarantee they can perform a new login when the external source stops responding. At the same time, an outage at the source does not mean all already-issued access tokens immediately become invalid at APIs. Separately inspect new logins, refreshes, SSO sessions, and existing tokens under the actual design.

Logout between Keycloak and an external IdP is also a protocol integration concern, not an automatic consequence of two linked accounts.

## 7. Identifying and troubleshooting the right mechanism

| Symptom | Area to investigate first |
|---|---|
| Clicking enterprise login fails upon return | IdP metadata, callback, trust, and First Login Flow |
| Keycloak cannot find employees in directory | LDAP connectivity, search scope, filters, and mappings |
| Imported user is visible, but password fails to authenticate | Credential source, provider, edit mode, and directory account state |
| Profile gets overwritten after every external login | IdP sync mode and mappers |
| Two accounts share the same email | Identifier strategy, user creation paths, and linking workflow |

A quick check when reading a design is to draw the connection arrows. If Keycloak redirects the user to an IdP and receives an OIDC/SAML response, that is brokering within the scope of this lesson. If Keycloak queries a user store via a federation provider, that is user federation. Only then determine which data stays local, which source verifies credentials, and who owns account lifecycle management.

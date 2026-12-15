# Realm and Identity Management Scope

A realm is one of the foundational design decisions in Keycloak. It defines the identity management scope to which users, clients, and multiple policies belong. If the realm boundary is chosen poorly, the system easily runs into duplicate accounts, confusing SSO behavior, or unmet administrative separation requirements.

To understand realms, start with the question: **which identities, applications, and policies should belong together in one management and trust domain?** One realm can serve multiple applications; one Keycloak cluster can serve multiple realms. These relationships should be explicitly designed rather than inferred from department names or the number of applications.

## 1. What does a realm manage?

Keycloak describes a realm as the scope that manages users, credentials, roles, and groups. Users belong to and log in to a realm; realms have independent identity scopes. See the concepts section in the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html#core-concepts-and-terms).

In practice, a realm also contains objects and configurations related to serving applications:

| Component | Role in the realm |
| --- | --- |
| Users | Identities that participate in login and use applications |
| Credentials or credential links | Evidence used during authentication according to the identity source |
| Clients | Registrations for applications or services that interact with the realm |
| Roles and groups | User organization and permission mappings |
| Client scopes and mappers | Configuration of information included in protocol outputs |
| Authentication flows and policies | Orchestration of how authentication occurs and related requirements |
| Identity providers/federation | Links to external authentication systems or user sources |
| Sessions, tokens, and keys | State and configuration for authentication and issuing protocol results |

Not every operational parameter belongs to a realm. The database, process resources, cluster infrastructure configuration, and many server settings have a broader deployment scope.

## 2. Distinguishing server, realm, and client

```mermaid
flowchart TB
    K[Keycloak Deployment]
    K --> R1[Realm workforce]
    K --> R2[Realm customers]
    R1 --> U1[Employee identities]
    R1 --> C1[HR portal client]
    R1 --> C2[Finance management client]
    R2 --> U2[Customer identities]
    R2 --> C3[Storefront client]
    R2 --> C4[Customer support client]
```

- **Keycloak deployment** is where the software and its infrastructure dependencies run.
- **Realm** defines an identity management and policy domain.
- **Client** defines an application or service that interacts with the realm through a configured protocol.

Because one realm can contain many clients, you do not need to create a new realm simply because you add another application. Conversely, multiple realms running in the same deployment can still share a database and server resources depending on the chosen architecture.

A client named `portal` in the `workforce` realm and a client with the same name in the `customers` realm are two independent registrations. When configuring integration, you must specify both the realm/issuer and the client; the client name alone is not enough.

## 3. Identity scope: the same email is not yet the same account

Suppose two realms both have a user with the address `lan@example.test`:

```text
Realm workforce:
    email = lan@example.test
    subject = user-a

Realm customers:
    email = lan@example.test
    subject = user-b
```

These are two identity records in two different scopes. They may correspond to the same real-world person, but an application must not automatically conclude that the two accounts share the same permissions or history based solely on email.

In an OIDC integration, an application should correlate identity using identifiers issued by a trusted issuer, typically represented by the `iss` and `sub` pair under the protocol contract. Email is for contact and user experience; it can change and has its own verification policy.

The "one user across multiple realms" problem requires an explicit identity design: the user logs in independently, shares an external IdP, or is linked through brokering mechanisms. These options do not turn every record across every realm into a single account.

## 4. A realm is part of the protocol trust boundary

An illustrative OIDC issuer looks like this:

```text
https://login.example.test/realms/workforce
```

A different realm has a different issuer:

```text
https://login.example.test/realms/customers
```

The actual URL also depends on the deployment's hostname and context path. Applications must fetch configuration from the trusted issuer and verify that responses match the expected issuer; do not accept an arbitrary realm simply because it runs on the same hostname.

For example, an HR API accepts only tokens issued by the `workforce` realm with an appropriate audience. A token from `customers` must be rejected even if its signature verifies against a key fetched from a system within the same organization.

```text
HR API access request
        │
        ├── Does the issuer match the realm trusted by the API?
        ├── Does the token have the expected audience and purpose?
        ├── Are the signature, lifetime, and related constraints valid?
        └── Does the subject have permission on the accessed resource?
```

Do not use identical role names across two realms as an excuse to skip these steps. A `reader` role only has meaning within the context where it is defined; matching names do not establish a trust relationship.

## 5. SSO and sessions within a realm scope

Two applications in the same realm can leverage the realm's SSO session when flows, policies, and configurations allow. The second application still has to execute its login protocol; Keycloak can reuse existing authentication state to reduce user interaction.

Separating into another realm means you should not assume direct SSO as within the same realm. If realm B links to realm A, or both share an external IdP, users may experience fewer credential prompts. In that case, the experience comes from the federation/linking relationship and their respective sessions, not from all realms automatically sharing the same session.

Each application also has its own local session. Therefore, even within a single realm, logout and lifetimes must be explicitly designed:

| Question | Why it must be answered |
| --- | --- |
| Does application logout invoke the logout mechanism at Keycloak? | Clearing only the local session may keep the SSO state alive |
| How are other clients notified? | Ending one session does not automatically remove every application session |
| How are issued tokens validated by APIs? | Locally verified JWTs may remain valid until expiration |
| Is an external IdP involved? | The session at the external IdP has its own lifecycle and logout rules |

## 6. Master realm and business realms

`master` is a special realm dedicated to administering the realm system. Administrators granted appropriate permissions in `master` can manage one or more other realms. Keycloak documentation recommends using `master` for creating and managing realms, while placing business identities and applications in separate realms. See [The master realm](https://www.keycloak.org/docs/latest/server_admin/index.html#the-master-realm).

Two kinds of permissions must be distinguished:

- **Keycloak administrative permissions**: creating clients, modifying flows, managing users, configuring keys, or operating on realms within the granted scope.
- **Business permissions**: reading invoices, approving orders, managing products inside applications.

An invoice approver does not need Keycloak administrative permissions. Conversely, an administrator can change configurations with major security impact even if they do not hold a business role inside a particular API call token.

A realm boundary is only meaningful when its administrative path is also controlled: administrator accounts, automation credentials, infrastructure access, and database access all belong to the trust model.

## 7. Logical separation does not mean complete infrastructure independence

You can use realms to separate identity configurations and many policies, but you must check at which layer isolation is required:

| Requirement | What does a separate realm provide? | Still needs additional design |
| --- | --- | --- |
| Separate users and clients | Creates a dedicated management space | Administrative permissions and linking flows |
| Different login policies | Allows realm-scoped configuration | Impact verification and change management process |
| Proving an API trusts only the right identity domain | Realm has a distinct issuer in OIDC | API must validate issuer and audience |
| Independent load capacity | Does not guarantee isolated resources | Capacity, load limits, or separate deployments |
| Independent upgrades | Realms on the same server usually share the software version | Separate deployment units when needed |
| Independent recovery | Must be evaluated against actual data and tooling | Tested backups, restores, and dependencies |
| Database or fault-domain isolation | Separate realms do not automatically create separate databases | Separate deployment and storage architecture |

A proxy misconfiguration or an unavailable database can affect multiple realms on the same deployment. Do not use the number of realms as the sole measure of isolation.

## 8. When to consider one realm, when to consider multiple realms?

Start from requirements and then evaluate trade-offs:

| Scenario | Direction to consider | What must be verified |
| --- | --- | --- |
| Multiple applications for the same employee population | One realm with multiple clients | Per-application permissions and SSO needs |
| Employees and customers with different policies/administration | May split into separate realms | Identity linking, support workflows, and operational cost |
| Multi-tenant SaaS | Evaluate realm-per-tenant or shared model | Isolation, administration, SSO, scale, and data permissions |
| Development and production environments | Need clear environment boundaries | Infrastructure, secrets, data, administration; is renaming a realm enough? |
| Requirements for version or fault-domain independence | Consider separate deployments | Operations, data, and independent recovery capability |

Creating multiple realms helps when separate policies or administrative boundaries are needed, while increasing the number of objects to automate: clients, mappers, flows, IdPs, roles, keys, and environment configurations. The design must account for bulk updates and configuration drift detection.

A shared realm can reduce duplication and simplify SSO, but it does not automatically provide tenant isolation in APIs. If a resource has `tenant_id`, the API still needs to verify that the caller is allowed to operate on that tenant. Groups or user attributes can support the model, but they do not replace data-level authorization enforcement.

## 9. Design scenario: employees and customers

A company has an employee portal, an accounting application, and a customer storefront.

### Initial step: define the scope

- The employee portal and accounting application share the same workforce population and need internal SSO.
- Customers self-register and have a different account recovery workflow.
- HR administrators do not need to manage customer accounts.

One design to evaluate is a `workforce` realm for the two internal applications and a `customers` realm for the storefront. This is a choice based on concrete requirements, not a rule that every company must have exactly two realms.

### Check the consequences

1. Which identity does an employee use when purchasing from the storefront? Do the two accounts need to be linked?
2. Which identifier besides email does the support system need to identify customers?
3. Which API trusts which issuer? Is any API used by both kinds of subjects?
4. Who manages each realm's configuration, and who has deployment-level access?
5. When the shared database suffers an outage, is the blast radius acceptable?
6. If realm boundaries change later, how will accounts and application data links be migrated?

These questions should be answered before onboarding large numbers of users. Switching an application to a different issuer changes the trust contract and can affect identity links in business data.

## 10. Minimal hands-on exercise to understand realm boundaries

Perform this in a lab environment using dummy data:

1. Create two distinctly named realms, such as `lab-staff` and `lab-customers`.
2. Create a dummy user in each realm; you can use the same email to observe that the accounts remain independent.
3. Register appropriate clients in each realm and record the expected issuer for each application.
4. Log in to the first realm's application; observe the login transaction of the application belonging to the second realm.
5. With a lab API that trusts only the first realm, test a token from the second realm and verify that it is rejected.
6. Verify whether identically named roles across the two realms are handled by the API strictly according to the trusted issuer.
7. Explicitly record the state of the application session, Keycloak session, and tokens upon logout.

Do not include real tokens in lab reports. You can record timestamps, issuers with sensitive environment details redacted, transaction IDs, and check results instead of raw credentials or tokens.

## 11. Signs of an unclear realm model

- Documentation lists only client names without specifying the realm/issuer.
- Applications treat email as a unique key to merge accounts from multiple issuers without a linking procedure.
- APIs accept any token from a hostname without validating the expected realm.
- Regular users are placed in `master` for convenience to share accounts with administrators.
- A separate realm is created for every client even when there is no corresponding isolation requirement.
- Groups are treated as sufficient proof of tenant data isolation.
- Multiple realms sharing a database are described as completely independent for incidents or recovery.

To document a realm in a design, record at minimum the user population, clients, issuer, key policies, identity sources, administrative principals, and infrastructure dependencies. Once this information is clear, choosing one or multiple realms becomes a decision that can be evaluated, tested, and operated.

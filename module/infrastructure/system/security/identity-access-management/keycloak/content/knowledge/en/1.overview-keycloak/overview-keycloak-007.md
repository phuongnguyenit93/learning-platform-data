# Administration, Account, Protocol, and Data Components

When looking at a Keycloak system, you need to distinguish where configuration is administered, where users manage their accounts, the endpoints applications integrate with, and the storage layer behind them. These components can belong to the same service while serving different principals and privilege levels.

The running example throughout this lesson is the `learning` realm, the `learning-portal` application, and the `course-api` API. Administrators configure login behavior; learners self-manage certain account details; applications use protocols to log in and call APIs. None of these components require applications to use a specific programming language or framework.

## 1. Overall Map

```mermaid
flowchart TB
    AD[Administrator] --> AC[Admin Console]
    AU[Authorized automation] --> AR[Admin REST API]
    U[User] --> UC[Account Console]
    B[Browser and application] --> P[OIDC or SAML endpoints]
    AC --> K[Keycloak service and realm config]
    AR --> K
    UC --> K
    P --> K
    K --> DB[Database]
    K <--> C[Cache layer and cluster state]
    K <--> EXT[External LDAP or IdP if integrated]
    OPS[Monitoring system] --> M[Health and metrics if enabled]
```

The diagram shows functional groups, not separate physical servers. In a real deployment, proxies, hostnames, internal networks, databases, and Keycloak nodes are arranged according to operational requirements.

| Component group | Typical principals | Goal |
|---|---|---|
| Administration | Administrators, automation tools | Manage realms, clients, users, and policies |
| Account | End users | Self-manage permitted profile details and login factors |
| Protocol | Clients, browsers, APIs | Exchange authentication requests, tokens, and federation messages |
| Data | Keycloak and integrated systems | Store configuration, identities, credentials, and required state |

## 2. Administration Group: Admin Console and Admin REST API

### Admin Console

The Admin Console is the UI for performing administrative tasks. A realm is a logical scope containing objects such as users, groups, roles, and clients. Administrators must pay attention to which realm is currently selected before reading or modifying configuration. A single deployment can serve multiple realms. [Keycloak Server Administration — Configuring realms](https://www.keycloak.org/docs/latest/server_admin/#_configuring-realms).

In the example, changing the redirect URI of `learning-portal` in the `learning` realm does not change the configuration of an identically named client in the `testing` realm. A client name only has meaning within its containing context.

Object groups to recognize when reading configuration:

| Object | Interpretation in the training platform |
|---|---|
| Realm | Configuration and identity space, e.g., `learning` |
| Client | Party integrating with Keycloak, e.g., learner portal or a service |
| User | User account or representation of a user from a linked source |
| Role | Role label used in the permission model |
| Group | User group for managing memberships and applicable mappings |
| Client scope and mapper | Configuration of scopes and how claims are placed into messages/tokens |
| Authentication flow | How authentication steps are organized |
| Identity provider/User federation | Configuration of relationships with external identity sources or user stores |

An application-level `instructor` role does not automatically become a Keycloak administrative permission. Conversely, granting user-administration privileges to a support staff member may allow them to affect identities even if they lack permission to edit courses. The two permission models must be defined according to each system's purpose.

### Admin REST API

The Admin REST API provides a programmatic administration interface. For example, an authorized workflow can create accounts, read client configuration, or manage groups. The API documentation specifies endpoints, methods, and data representations. [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

This is a privileged administrative API, not a shortcut for arbitrary calls from a user's browser. An access token intended for `course-api` is not implicitly permitted to call the Admin REST API.

A common administrative path example, relative to the system's appropriate base URL:

```text
/admin/realms/learning/users
```

There is no need to grant full realm-wide administrative rights to a tool performing a narrow task. Automation must have an identity and permissions scoped to its task, along with change auditing to identify who modified configuration.

## 3. Account Group: Account Console and Login Experience

The Account Console lets users manage their own accounts. Depending on configured policies and enabled features, users can update profiles, set up authentication factors, or manage identity links. [Keycloak Getting Started — Account Console](https://www.keycloak.org/getting-started/getting-started-docker).

Illustrative realm path:

```text
https://sso.example.com/realms/learning/account/
```

When learner An visits this page to add an authentication method, An is acting on An's own account. An does not gain permission to manage all learners simply by logging into the Account Console successfully.

Beyond the Account Console, users also encounter login pages and required steps, such as verifying email or updating mandatory fields if the realm requires them. This experience is orchestrated by Keycloak during authentication. It differs from the training application's business profile page, which may contain class schedules, certificates, and learning preferences.

| Need | Appropriate component in the example |
|---|---|
| Learner configures their own login methods | Account Console or integrated account flow |
| Support staff manages a learner's account | Administrative function with appropriate permissions |
| Learner views course progress | Training application |
| Administrator changes realm authentication policy | Admin Console or Admin REST API |

Separating screens by principal and privilege helps avoid building a single "profile" page that mixes in sensitive administrative functions without clear boundaries.

## 4. Protocol Group: How Do Applications Talk to Keycloak?

### OIDC and OAuth 2.0

With OIDC, a client can fetch realm discovery metadata, redirect users to the authorization endpoint, and exchange messages per the configured flow. The token endpoint serves token issuance for valid grants. The public key endpoint helps relying parties validate appropriate tokens. [Keycloak — OIDC layers](https://www.keycloak.org/securing-apps/oidc-layers).

Commonly seen paths:

```text
/realms/learning/.well-known/openid-configuration
/realms/learning/protocol/openid-connect/auth
/realms/learning/protocol/openid-connect/token
/realms/learning/protocol/openid-connect/certs
/realms/learning/protocol/openid-connect/userinfo
```

These paths are examples for identification. The base URL, relative path, and hostname exposure depend on deployment configuration. Clients should use discovery metadata and proper protocol libraries rather than assembling every URL by guesswork.

The **front channel** refers to exchanges passing through the browser, such as login redirects. The **back channel** refers to direct exchanges between components, such as a backend exchanging an authorization code for tokens. Distinguishing the two channels explains why a URL reachable in a browser does not guarantee the backend can reach the corresponding endpoint.

For example, a learner's browser can resolve `sso.example.com`, while the backend network cannot resolve that hostname. The login page can work while the code exchange step fails. This is a connectivity/configuration issue on that communication channel, not evidence that the user entered the wrong password.

### SAML

Clients using SAML exchange SAML messages and metadata per both parties' configuration. You must distinguish SAML assertions, OIDC ID tokens, and OAuth access tokens; they are not arbitrarily interchangeable formats.

One system may use OIDC for the learner portal and SAML for another enterprise application. This coexistence does not force both applications to use the same library suite. What they must share is sound trust configuration and proper understanding of their chosen protocol.

### Protocol Endpoints vs. Administrative Endpoints

The token endpoint issues tokens for valid protocol requests. The Admin REST API manages administrative resources. UserInfo returns user information within permitted protocol contexts. Do not use these endpoints interchangeably merely because they all return data over HTTP.

## 5. Data Group: What Is Stored, Where, and What Is the Source of Truth?

Keycloak stores realm/client configuration data, identity data, and states supporting login. Part of the information may come from an external store such as LDAP or a linked IdP. You must identify the source of truth for each data category before setting up synchronization workflows.

| Data type | Examples | Design question |
|---|---|---|
| Configuration | Clients, redirect URIs, flows, mappers | Who edits it and how are changes promoted across environments? |
| Identity | Users, profile attributes, IdP links | Does Keycloak or an external system own the authoritative value? |
| Credentials | Information required to verify login methods | Which component manages lifecycle, and who can access backups? |
| Sessions | User/client session state | What is the storage mechanism and lifetime in the deployed version? |
| Events | Logins, auth failures, recorded admin changes | Is collection enabled, where are they stored, and for how long? |
| Business data | Exam scores, learning progress, invoices | Why does this data belong in the application rather than the identity service? |

### Database and Cache Do Not Have the Same Role

The database holds Keycloak's durable data according to the deployed model and configuration. The cache layer reduces repeated lookups and supports multi-node operation. Keycloak provides dedicated guidance on distributed caches and session state; do not assume all sessions reside only in RAM or that any cache is the authoritative data source. [Keycloak — Configuring distributed caches](https://www.keycloak.org/server/caching).

If multiple nodes serve the same realm, seeing each node running is not enough to prove state and configuration are shared properly. Operations must also verify the database, clustering mechanism, caches, and associated connections for the chosen topology.

### Configuration Export Does Not Equal a Full Backup

Realm export is useful for certain configuration and data migration tasks, yet it has limits on consistency and which data is included. Current documentation notes that export omits certain state such as active sessions and some event data. Therefore, backup/restore must be designed for your required recovery scope rather than treating a JSON file as the entire system state. [Keycloak — Importing and exporting realms](https://www.keycloak.org/server/importExport).

In the training example, restoring Keycloak while forgetting the application database fails to recover learning progress. Conversely, restoring course data without identities or account links can prevent learners from accessing their profiles. Recovery plans must verify both sides and the links between them.

## 6. Management Interface for Operations

The name **management interface** is easily confused with the Admin Console. In Keycloak server configuration, the management interface serves operational endpoints such as health and metrics when enabled. It can run on a separate HTTP server/port from the main interface. It is not the Admin REST API for creating users or configuring clients. [Keycloak — Configuring the Management Interface](https://www.keycloak.org/server/management-interface).

Health checks answer certain questions about instance status; metrics provide operational telemetry. A passing probe does not replace end-to-end testing of a specific client's login flow. For example, Keycloak may be healthy while client `learning-portal` still has a misconfigured redirect URI.

## 7. Walking Through a Complete Request

An illustrative scenario connecting the component groups:

1. An administrator configures client `learning-portal` in the right realm using the administrative interface.
2. A learner opens the learner portal; the client initiates login via a protocol endpoint.
3. Keycloak uses configuration, identity data, and external sources if needed to process authentication.
4. The client completes the protocol and receives appropriate messages/tokens; the API validates the access token and permissions before returning courses.
5. The learner opens the Account Console to self-manage permitted login methods.
6. Monitoring observes health/metrics, while support correlates identity events and business events when investigating errors.

When surveying a deployment, clearly map out these four component groups, attaching their principals and data sources. This perspective helps pinpoint the exact place to change configuration, the right endpoint to integrate, and the right component to investigate when a feature stops working.
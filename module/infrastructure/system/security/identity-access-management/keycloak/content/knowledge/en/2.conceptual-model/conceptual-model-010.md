# Distinguishing Display Names from Technical Identifiers

An administrator sees the application "Cổng nhân viên" in the UI, while the OIDC configuration uses `employee-portal`, and the Admin REST API requires a different `id` value. All three refer to the same client, yet they cannot be used interchangeably at will.

This lesson distinguishes three layers: **human-facing labels**, **technical names in protocols or configurations**, and **object IDs in administrative systems**. Understanding which layer is being used prevents modifying the wrong object, losing account links, or causing outages during a rename.

## 1. Three identifier layers

| Layer | Purpose | Example for a client |
| --- | --- | --- |
| Display name | Helps users recognize the application | `Cổng nhân viên` |
| Technical name in integration contract | Used by applications in protocol communication | `clientId = employee-portal` |
| Administrative object ID | Precisely references a record in Admin APIs and internal relationships | `id = 7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad` |

Display names can be written in the user's language and updated for branding needs. Technical names typically go into application configuration, protocol messages, or URLs. Object IDs are typically used by software to reference specific records.

Do not conclude a field is "display only" simply because it is named `name`. For another object type, `name` may be the role name emitted in tokens. Always read the schema for the exact object type and the parameters of the exact endpoint.

## 2. Client: `name`, `clientId`, and `id`

An illustrative abbreviated representation:

```json
{
  "id": "7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad",
  "clientId": "employee-portal",
  "name": "Cổng nhân viên",
  "description": "Ứng dụng nhân sự nội bộ"
}
```

- `name` helps users and administrators recognize the client on UIs that display it.
- `clientId` identifies the client in the protocol contract, such as the `client_id` parameter of an OIDC request.
- `id` identifies the client object in the Admin REST API.

Protocol example:

```text
client_id=employee-portal
```

Administrative endpoint example:

```http
GET /admin/realms/workforce/clients/7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad
```

The Admin REST API clearly distinguishes `{client-uuid}` as the client's ID rather than `clientId`, while `{realm}` in these endpoints is the realm name. See [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

If you pass `employee-portal` where an object ID is expected, the request may fail to find the client. Do not "fix" it by creating another client with the same meaning before verifying which identifier type is expected.

## 3. Realm: name in URL vs. display name

A realm may have the technical name `workforce` while displaying "Đăng nhập công ty" to users. The technical name appears in paths such as:

```text
https://login.example.test/realms/workforce
https://login.example.test/realms/workforce/.well-known/openid-configuration
```

The display name serves a UI role; it does not replace `workforce` in those URLs.

An important detail to remember: many Admin API endpoints use the realm name in the path even though the realm representation also contains an `id` field. Do not apply a blanket rule that "every path parameter is a UUID."

Changing a realm's technical name can affect the issuer and integration URLs. Because the issuer is part of the OIDC trust contract, such a change must be treated as a planned integration migration. Changing a display label also warrants checking user experience, but its blast radius differs from changing a name in URLs.

## 4. Users: full name, username, email, ID, and subject

A user has multiple attributes that all appear to "identify" them:

| Attribute | What is it used for? | Limits to understand |
| --- | --- | --- |
| Full name | Display and communication with the user | May collide or change |
| Username | Login name per realm policy | Should not be treated as immutable across all processes |
| Email | Contact, login, or claims per configuration | Can change, be unverified, or collide across scopes |
| User `id` | Referencing the user object in administration | Scoped to the identity store and its lifecycle |
| OIDC `sub` | Subject issued by the issuer for the client per protocol | Must not be assumed equal to email or always equal to internal user ID |

For OIDC applications, the `iss` and `sub` pair forms the basis for linking accounts under the identity contract. OpenID Connect distinguishes public and pairwise subjects; a subject can be designed differently per client scope. See [Subject Identifier Types in OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes).

For example, two accounts both displaying "Nguyễn Văn An" do not mean the same identity. Matching emails across two different issuers are also insufficient grounds to merge accounts automatically.

If an employee changes their full name or email address, application order data should not transfer to a different person simply because the link key was built from a display label. Connecting identities across issuers, realms, or systems requires a verified linking procedure.

## 5. Roles and groups: readable names can still be technical contracts

### Role

A role can have an object ID and a name such as `approve-invoice`. The role name can appear in claims that an API uses for authorization decisions. Therefore, renaming a role can prevent the API from finding the expected permission even though users remain assigned to the same role record in Keycloak.

Changing a role description to make it clearer for administrators differs from changing the role name consumed by APIs. Before renaming, locate every consumer of that role: token mappers, policies, application code, integration docs, and provisioning tools.

In addition to the role name, preserve its scope:

```text
Realm role: employee
Client role in invoice-api: approve
Client role in inventory-api: approve
```

Two client roles both named `approve` are two distinct objects with two distinct meanings. A name alone is not enough to select a role in automated permission assignments.

### Group

A group has a name, an ID, and a position in the tree. A path like `/employees/finance` helps humans see hierarchical relationships, yet it can change if the group is renamed or moved.

If an application relies on group paths in claims for permission decisions, moving a branch changes the authorization contract. If automation uses group IDs, it still needs to check relationships and inherited permissions after changes; an ID does not replace understanding the object's contents.

## 6. Reference map when working with Keycloak

| Object | Commonly seen label/name | Technical identifier to verify |
| --- | --- | --- |
| Realm | Display name on login screen | Realm name in URL/issuer; ID per admin schema |
| Client | Application name | `clientId` for protocol; `id` for endpoints requiring client UUID |
| User | Full name, username, email | User ID in administration; issuer–subject in OIDC |
| Role | Role name and description | ID or name per endpoint, plus realm/client scope |
| Group | Name and path | Group ID in respective endpoints; path may be emitted by mappers |
| Identity provider | Provider label shown to users | Alias and technical references per configuration |

This table is a checklist of questions, not a rule replacing API documentation. One endpoint may accept a role name while another expects an ID. Before operating, verify the schema and read back the resolved object.

## 7. Resolve the right object before operating

Suppose automation receives this configuration:

```text
realmName = workforce
clientId  = employee-portal
```

An identifier-safe read procedure:

1. Verify the target environment and administrative hostname.
2. Use `realmName` according to the endpoint contract.
3. Look up the client by `clientId` inside the right realm.
4. Verify an exact match and confirm there is strictly one expected object.
5. Extract that object's `id` for endpoints requiring a client UUID.
6. Read the object back by ID and cross-check `clientId` and key properties.
7. Only then perform changes within the confirmed scope.

Illustrative read requests, excluding administrative authentication:

```http
GET /admin/realms/workforce/clients?clientId=employee-portal

GET /admin/realms/workforce/clients/7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad
```

Do not pick the first element from an ambiguous search result and modify it. Similar display names, pagination, or unexpected search filters can cause an operation to hit the wrong object.

## 8. Technical identifiers also have a lifecycle

### Changing a display label

Usually done for branding or presentation updates. Check the login screen, account console, or other places where it appears. Do not assume `clientId` must change just to make a user-facing label clearer.

### Changing a technical name

Can affect client configurations, role claims, URLs, or issuers. Inventory consumers and test login, refresh, logout, APIs, and administrative jobs.

### Deleting and recreating

A recreated object may carry the same name yet have a different ID. Old references or data links are not automatically repaired simply because the new label looks like the old one.

### Importing, migrating, or restoring

Whether IDs are preserved or regenerated depends on tooling, input data, and procedures. Do not assume every import preserves identifiers. Cross-check afterward, especially user IDs/subjects, client IDs, and roles/groups referenced by applications.

An identifier's stability must be evaluated within a specific scope: the same object, the same system, and which process. UUID does not mean "global, immutable, and automatically linked across all environments."

## 9. Example of application rebranding

The company rebrands "Cổng nhân viên" to "Không gian làm việc". The actual requirement is simply that users see the new label at login.

| Value | Before | Expected after |
| --- | --- | --- |
| Client display name | Cổng nhân viên | Không gian làm việc |
| `clientId` | `employee-portal` | Kept under the current integration contract |
| Object ID | `7c4e...07ad` | Remains the same object |
| Application callback | Registered address | Change only if the application actually changes URLs |

The ID in the table is shortened for readability; when calling APIs, use the full verified value.

If an implementation team simultaneously changes `clientId`, deletes the old client, and creates a new client just to change a label, the scope of work has expanded beyond a display update. Impact on secrets, application configs, permissions, mappers, and administrative links must be assessed as an actual migration.

## 10. Display names are not trustworthy data for granting permissions

A label may resemble a trusted internal application name, yet it proves no trust relationship. A client whose `name` is "Quản trị công ty" is not automatically granted administrative permissions; a user setting their full name to "Administrator" holds no special privileges.

Access decisions must rely on verified proof and authorization contracts:

```text
Do not use:
    displayName == "Quản trị viên"

Must verify per design:
    valid token from a trusted issuer
    matching audience
    properly scoped roles/permissions
    conditions on the target resource
```

An ID is neither a secret nor proof of ownership. Knowing someone else's user ID or group ID does not permit reading or modifying the object. Endpoints still require proper authentication and authorization.

## 11. Logging and documenting to avoid ambiguity

A useful event record should separate fields clearly:

```json
{
  "environment": "lab",
  "realmName": "workforce",
  "clientId": "employee-portal",
  "clientObjectId": "7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad",
  "clientDisplayName": "Cổng nhân viên",
  "action": "configuration-read"
}
```

Do not put all values into one generic `client` field. When an incident occurs, readers need to know whether a value is the protocol name or the object ID.

For users, logs must comply with data-protection requirements and policies: technical identifiers can still be personal data. Never log tokens, passwords, or secrets to add identification context. Use correlation IDs and the minimal attribute set suited to your observability system.

## 12. Hands-on exercise to check understanding

In a lab with dummy data:

1. Create a client with a recognizable `clientId` and a Vietnamese display name.
2. Read the representation to distinguish `id`, `clientId`, and `name`.
3. Change the display name and verify which `client_id` login still uses.
4. Perform two read requests: look up by `clientId`, then read back by client object ID.
5. Create two users with identical display names; demonstrate why accounts must not be linked by that name.
6. Change a dummy user's email and observe which identifier the application uses to link the account.
7. For roles/groups in the lab, show which names are emitted into tokens and the expected impact of renaming them.

Whenever reading a value such as "Cổng nhân viên", `employee-portal`, or a UUID string, always answer three questions: **what kind of identifier is this, in which scope is it valid, and which consumers depend on it**. Answering these three questions clearly keeps simple naming changes from turning into identity and access-control bugs.

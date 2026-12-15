# Mapper or Role Misconfiguration Causing Over-Privileged Access

A user is supposed to only view reports, yet their token carries permission to export all data. The cause may be a misassigned role, a composite containing an extra privileged role, a client receiving overly broad scope, or a mapper producing a claim that the application interprets as an administrative privilege. This is an authorization incident, even when login, token signatures, and MFA all work properly.

In the **Incident Response** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK` module, this lesson covers stopping continued issuance of wrong permissions, determining blast radius, and fixing the right configuration source. The content covers OIDC, SAML, service accounts, roles/groups, and federated identity sources, independent of application programming language or framework.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish roles stored in IAM data from roles/claims placed into tokens.
- Trace an excessive privilege back through mappers, client scopes, groups, and composites.
- Contain potentially affected users, clients, tenants, and tokens.
- Fix configuration and prevent automation from reintroducing the bug.
- Handle tokens or application sessions that received erroneous permissions before the change.
- Verify legitimate permissions continue working while excessive privileges are blocked.

Keycloak UI names and mechanisms reference 26.8.1 documentation. Always verify actual configuration because mappers, policies, and how applications parse claims may be customized.

## 2. Confirming the Incident with a Concrete Permission Contract

Do not start with the vague claim “the token has too many roles.” A token may contain many roles without all of them being usable at every API. Conversely, a single wrong claim can suffice for an application to allow a sensitive action.

Write down the expected versus observed permissions clearly:

```text
Realm: workforce
Token-receiving client: portal-web
API: reports-api
Test identity: linh
Approved permission: view reports of tenant A
Unintended discovered permission: export-all
Claim read by app: resource_access.reports-api.roles
Verified wrong behavior: regular user can export data outside allowed scope
```

This is a fictional example. During real investigations, run only minimal checks needed to confirm using controlled data/scope; do not bulk-export sensitive data just to prove an over-privileged path.

Separate three levels of conclusion:

| Evidence Level | What Is Known |
| --- | --- |
| Potentially dangerous config | A configuration path exists that could produce unintended privileges |
| Token/assertion carries wrong privilege | An output was received containing an inappropriate claim/attribute |
| Resource permitted unauthorized access | Evidence exists at the authorization enforcer or business logs |

A validly signed JWT only proves the contents came from a trusted signing source according to the verifier. It does not prove those permissions match approved business decisions.

## 3. Two Different Places That Can Hold Wrong Permissions

### 3.1. Identity Permissions in IAM Data

A user or service account can receive roles directly, via groups, or via composites. Changing a shared role can alter the effective permissions of many identities without any individual update action per user.

Example:

```mermaid
flowchart LR
    A[User linh] --> B[Group employees]
    B --> C[Composite employee]
    C --> D[reports-api / report-read]
    C --> E[reports-api / export-all added by mistake]
```

If you only search for `export-all` in roles assigned directly to `linh`, you may miss the grant source inside a composite. Keycloak composites have recursive inheritance; both groups and composites must be inspected when determining effective permissions. See [role mappings, groups, and composite roles](https://www.keycloak.org/docs/26.8.1/server_admin/#_roles).

### 3.2. Permissions Represented in Tokens or Assertions

Protocol mappers decide which data reaches consumers. A mapper can emit effective roles, rename/relocate roles, or inject a fixed claim. An application may treat that claim as a privilege even if no corresponding role is assigned in the user profile.

Clearly distinguish mapper types:

| Mapper Location/Type | What to Investigate |
| --- | --- |
| OIDC/SAML protocol mapper | What claim/attribute does it emit for the client and how does the recipient interpret it? |
| Identity broker mapper | Which data or roles are imported/updated from the IdP? |
| User source mapper such as LDAP | Does it map or assign broader roles/groups than expected? |

Two mappers both having “role” in their names do not necessarily behave the same. A Hardcoded Role protocol mapper can inject a role into the role data used to build tokens; an external-source role mapper can alter identity permissions via different storage/sync mechanisms.

Consequently, not every incident can be solved by removing a direct role mapping on a user. Nor can you assume merely deleting a mapper removes roles previously written into data by an external source.

## 4. Common Misconfiguration Patterns Causing Over-Privileged Access

| Misconfiguration Pattern | How Privileges Spread |
| --- | --- |
| Adding a privileged role to a common composite | Every identity inheriting the composite gains the new effective permission |
| Assigning roles to a parent or shared group | Multiple members or org branches are affected |
| Putting privileges into default roles/default groups | Accounts created or imported via that path receive wrong permissions |
| Enabling overly broad role scope for a client | Client tokens receive roles unnecessary for their tasks |
| Hardcoded Role in a shared client scope | Every client applying the mapper can issue tokens containing the fixed role |
| Renaming a regular role to a privileged role name/path | Applications read the output claim as a stronger privilege |
| Using user-editable attributes as a permission source | Users can alter inputs to influence authorization decisions |
| IdP/LDAP mapper or automation assigning wrong roles | Privileges may be re-injected on the next login/sync |
| API reading roles without distinguishing client/tenant | A role name valid in one scope gets used for another scope |

In standard role-emission setups, token roles result from identity permissions intersected with the client's role scope mappings, then formatted by mappers. However, do not use that intersection model to overlook mappers that inject hardcoded roles or rename roles. The behavior of Hardcoded Role and Role Name Mapper can be checked in the [official source for Hardcoded Role](https://raw.githubusercontent.com/keycloak/keycloak/26.8.1/services/src/main/java/org/keycloak/protocol/oidc/mappers/HardcodedRole.java) and [Role Name Mapper](https://raw.githubusercontent.com/keycloak/keycloak/26.8.1/services/src/main/java/org/keycloak/protocol/oidc/mappers/RoleNameMapper.java).

A correct audience is also insufficient to prevent excessive privileges within that same API. Conversely, adding an audience does not automatically grant business permissions; incidents must be assessed on both token recipients and the authorization conditions used by the API.

## 5. Stopping Continued Issuance of Wrong Permissions

When abuse or clear risk exists, choose measures sufficient to cut the wrong-permission path within the necessary scope:

1. Capture current configuration and representative output before changes, sufficient for investigation.
2. Block sensitive access paths at the API/gateway using system-supported mechanisms if immediate containment is needed.
3. Remove the configuration source causing wrong permissions, or temporarily prevent affected clients/flows from obtaining tokens when narrow fixes are not yet ready.
4. Pause or adjust automation capable of reapplying that configuration.
5. Record the change timestamp and verify a fresh token confirms the wrong privilege is no longer issued.

Do not delete a role globally merely to make it disappear from one token. That role may still be a legitimate privilege for another user group. When the fault is a composite edge or a mapper, fixing that specific edge or mapper typically preserves legitimate permissions outside incident scope.

If a shared client scope contains many legitimate mappers, unlinking the entire scope from all clients can cause extra disruption. Identify the faulty component and choose a change level sufficient for containment. When safe separation is not immediately possible, document the temporary measure's bounds and impact.

## 6. Preserving Evidence and Finding the Start Time

Collect relevant data:

- Realm, client ID/UUID, scope ID, mapper ID, and before/after configurations if available.
- Representative user/service account, group memberships, and composite paths involved.
- Discovery timestamp, configuration change times, and sample token issuance timestamps.
- Grants, requested scopes, audiences, and APIs/SPs that consumed that output.
- Admin identity or automation that performed the change and deployment source.
- Actual access results, including resources/tenants and allow decisions.

Admin events can help identify Console/Admin API operations if event recording was enabled and data is retained. The Include Representation option captures admin request payloads, so read permissions and sensitive data must be controlled. See [auditing admin events](https://www.keycloak.org/docs/26.8.1/server_admin/#_admin_events).

If events were not recorded before the incident, enabling logging now will not recreate lost history. Cross-check configuration history, pipelines, sync systems, and application logs. Having no per-user event also does not rule out permission changes made via a shared composite.

Retain necessary claim samples under appropriate protection rather than attaching live bearer tokens. Do not let data gathering delay necessary containment.

## 7. Tracing from Observed Privilege to Configuration Source

### 7.1. Start Where the Decision Is Made

Confirm what the API or SP is actually reading. Example:

```text
resource_access.reports-api.roles contains export-all
```

Or does the application actually read:

```text
permissions = ["admin"]
```

These two cases can require different investigation paths. If an API aggregates every role named `admin` from every client into app-wide admin privileges, fixing a mapper on only one client may not eliminate the application-side authorization flaw.

### 7.2. Identify Effective Mappers

On the token-receiving client, inspect:

- Mappers attached specifically to the client, presented in Console via dedicated scopes.
- Default client scopes linked to the client.
- Optional client scopes actually requested.
- Mappers and role scope mappings inside each applicable scope.
- Output type: access token, ID token, UserInfo, introspection, lightweight token, or SAML assertion per configuration.

If multiple mappers write to the same claim, verify actual output and execution order/behavior of your deployed version; do not guess that the last mapper visible in the UI necessarily wins.

Turning off `Include in token scope` can prevent a scope name from appearing in the `scope` string even while its mappers apply. Thus, reading only the token's scope string may miss claim sources. See [client scopes and protocol mappers](https://www.keycloak.org/docs/26.8.1/server_admin/#_client_scopes).

### 7.3. Trace Identity Permissions and Role Scopes

If the role comes from effective permissions, check all of:

1. Roles assigned directly to the user or service account.
2. Roles via groups and nested group relationships.
3. Composites together with all reachable child roles.
4. Default roles/groups and provisioning paths.
5. IdP/LDAP mappers or automation that could re-assign roles.
6. Role scope mappings of the client and client scopes.

Role scope mappings allow roles to be emitted in tokens; they do not by themselves assign that role to a user. Conversely, narrowing a client's token scope may block privileges from spreading through that client while leaving erroneous effective permissions intact and usable via another client.

`Full Scope Allowed` broadens the set of roles exportable for a client; it does not resolve the source of role assignment. The 26.8.1 documentation marks this option deprecated. When fixing application clients, aim for explicit role scopes matched to requirements, avoiding realm-wide changes that disrupt built-in admin clients.

## 8. Determining Blast Radius via Shared Relationships

Do not use just the first user who reported the bug as your impact list. Build a dependency path from the misconfigured object:

```mermaid
flowchart TD
    A[Modified mapper or role graph] --> B[Shared client scope or group/composite]
    B --> C[Applicable clients and identities]
    C --> D[Tokens/assertions issued in affected window]
    D --> E[APIs/SPs and potentially accessed resources]
```

| Fault Source | Set to Inventory |
| --- | --- |
| Single client's dedicated mapper | Grants/identities/outputs where that mapper applies |
| Mapper in a shared client scope | Every client with matching link and requests capable of applying the scope |
| Role inside a composite | Identities inheriting the composite directly, via groups, or via other composites |
| Group role/membership | Relevant members and group inheritance relationships |
| Default role | Accounts that already received it and accounts that may continue receiving it via provisioning |
| Broker/LDAP mapper | Identities imported or synced under that configuration |

During investigation, distinguish three sets:

- **Potentially affected:** satisfied configuration conditions during the relevant timeframe.
- **Received wrong output:** evidence exists of tokens/assertions or app sessions receiving erroneous privileges.
- **Exercised privilege:** evidence exists of API calls or business actions.

Without complete token issuance logs, the second set cannot be counted precisely. Without complete data-access logs, you cannot assert nobody exercised the privilege. Reports must separate proven facts from areas requiring further assessment.

With multiple tenants, inventory permissions against real resources. A shared role claim may have minor impact in an app that strictly checks tenants, yet be far more dangerous in an app inferring global authority from the same role name.

## 9. Inventorying Configuration with Admin Tools

The Admin Console helps inspect relationships and uses **Client scopes → Evaluate** to simulate tokens for a specific client/user/optional scopes. Compare simulations with real tokens obtained using the actual grant.

Some useful read endpoints when building a record:

```http
GET /admin/realms/{realm}/users/{user-id}/role-mappings
GET /admin/realms/{realm}/users/{user-id}/groups
GET /admin/realms/{realm}/clients/{client-uuid}/default-client-scopes
GET /admin/realms/{realm}/clients/{client-uuid}/optional-client-scopes
GET /admin/realms/{realm}/clients/{client-uuid}/protocol-mappers/models
GET /admin/realms/{realm}/client-scopes/{scope-id}/protocol-mappers/models
```

These paths are templates; use appropriate realms and internal IDs. Each endpoint's output does not independently represent full effective permissions: you must combine role mappings, groups, composites, and client scope. For paginated lists, read all pages before concluding scope.

Reference the [version's Admin REST API](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html) for schemas and endpoints inspecting groups/composites. Use only administrative permissions necessary for investigation; do not grant broad privileges to a suspected affected account for testing convenience.

## 10. Fixing the Configuration Source and Preventing Reappearance

### 10.1. Choose Narrow Changes That Fix the Right Source

| Root Cause | Remediation Direction |
| --- | --- |
| Unintended Hardcoded Role | Remove the faulty mapper or fixed role from the exact client/scope |
| Role Name Mapper renamed to privileged | Restore the accurate role name/placement contract |
| Composite contains wrong child role | Remove the exact edge between parent role and child role |
| Group assigned overly broad permissions | Fix role mapping or membership per business decision |
| Client role scope too broad | Allow only needed roles in that client's tokens |
| Self-editable attribute used for permissions | Change permission source and attribute write rights along trust boundaries |
| Broker/LDAP/automation re-assigning roles | Fix mapping/workflow at the source, then reconcile affected data |
| Application over-interprets claims | Fix app-side policy alongside the token contract |

Do not delete all roles from involved users and re-assign them from memory. You must know which privileges are legitimate to avoid turning an over-privilege incident into an outage or widespread loss of valid access.

### 10.2. Check Automation and Sync

A Console hotfix can be overwritten by pipelines, GitOps, or provisioning jobs. Check the authoritative configuration source, update the fix there, and observe at least one application cycle.

If the bug originated from an IdP claim converted to a role by a mapper, deleting the role on the user may only last until the next login. If permissions were previously imported and persisted, removing the mapper may not automatically delete existing grants. Both re-issuance settings and already-granted data must be checked.

### 10.3. Distinguish Business Authorization from Keycloak Administration

An `admin` claim in an application token does not automatically prove a user holds all Keycloak administrative privileges; realm administration has its own permission checks. Conversely, if the incident touches admin roles or admin policies, evaluate the control plane as a separate scope, including admin users/service accounts, clients, mappers, and changes that may have occurred.

Do not narrow the investigation to “just a display mapper bug” when an API or administrative action actually accepted that privilege.

## 11. Handling Tokens and Sessions That Already Received Wrong Privileges

After fixing configuration, new tokens may be clean while old tokens still carry `export-all`. Issued JWTs do not rewrite themselves. SAML SPs or applications may also maintain separate sessions with permissions captured at login time.

A containment plan must include:

- Blocking re-issuance of wrong privileges at relevant logins, refreshes, client credentials, or exchanges.
- Handling online and offline sessions/grants within determined scope.
- Applying revocation or access restriction mechanisms genuinely supported by the gateway/API.
- Ending or refreshing application/SP sessions per integration capability.
- Measuring when old tokens/sessions can no longer perform sensitive operations.

Logout in Keycloak does not prove all old access tokens are rejected by locally validating APIs. Documentation notes the limits of sign-out and revocation across integrations; see [session management](https://www.keycloak.org/docs/26.8.1/server_admin/#_user_session_management).

A mapper bug does not automatically mean the realm signing private key was exposed. Rotating signing keys merely to “wipe old permissions” can cause wide disruption and still requires handling recipient caches/trust. Choose measures based on how privileges are issued and consumed.

## 12. Response Case: Shared Client Scope Adds a Data-Export Role

Suppose shared scope `portal-common` is linked to `portal-web`, `support-portal`, and an automation client. A change adds Hardcoded Role `reports-api / export-all` to this scope. Appropriate role-emitting mappers are active, so regular users begin receiving tokens with export permissions.

Fictional payload before remediation:

```json
{
  "azp": "portal-web",
  "aud": ["reports-api"],
  "resource_access": {
    "reports-api": {
      "roles": ["report-read", "export-all"]
    }
  }
}
```

Inspecting the user profile shows `export-all` is not directly assigned. That does not refute the incident: the wrong role is being injected into the token-creation path via a mapper.

Response sequence:

1. Confirm one over-privileged case on test data and preserve necessary claim portions as evidence.
2. Restrict the data-export function at the enforcing side if immediate blocking is needed.
3. Identify the mapper ID and shared scope, and find all clients using that scope.
4. Remove the faulty mapper at the authoritative configuration source while preventing pipelines from reapplying the bad version.
5. Acquire new tokens using each relevant grant on affected clients; verify regular users no longer receive `export-all`.
6. Preserve `export-all` for the approved group using proper role assignments and scope mappings.
7. Handle old tokens/sessions, then re-test the export operation at the API.
8. Observe a deployment/sync cycle and out-of-tenant cases to confirm the bug does not return.

Removing direct roles on users misses the incident source. Unlinking all of `portal-common` can break many legitimate claims. Fixing only the mapper and minting new tokens still leaves old tokens sitting on clients unaddressed.

## 13. Verifying the Fix with Allow and Deny Cases

| Verification Case | Required Outcome |
| --- | --- |
| Regular user, new token | No unapproved privileged roles/claims remain |
| Legitimate privileged user, new token | Still performs authorized business operations |
| Regular user, old token | No longer bypasses containment on sensitive operations |
| Relevant service accounts | Receive only job-scoped permissions |
| Unrelated clients | Retain contract-compliant valid behavior |
| Unassigned optional scopes | Cannot act as a self-service privilege request path |
| Re-login or re-sync | Wrong permissions are not re-assigned |
| Other tenants | Cannot read/write out-of-scope resources |
| Old app/SAML SP sessions | Do not retain excessive privileges outside remediation decisions |
| Automation re-run | Does not recreate wrong mappers, composites, or mappings |

Evaluate helps narrow down bugs, yet does not replace minting real tokens and calling resources. Results must prove configuration, IAM output, and the final decision at the API/SP.

Do not conclude “no unauthorized access occurred” simply because new tokens are clean. Evaluating behavior during the impact window requires separate access logs, business events, and evidence-coverage assessment.

## 14. Incident Closure Criteria and Recurrence Prevention

Close containment only once the wrong issuance source is fixed, re-issuance paths are checked, and old tokens/sessions are handled per required risk level. The report should state:

```text
Fault source: mapper / scope / group / composite / sync source / app policy
Expanded privilege: role type, client, claim, and affected business function
Impact window and evidence of start time
Subjects potentially affected / received privilege / exercised privilege
Blocking measures, fix, and updated configuration sources
Results for new tokens, old tokens, and out-of-scope cases
Observation limits and remaining assessment work
```

Prevention should target exact root causes: reviewing changes to shared mappers and composites, limiting configuration admin rights, managing default roles explicitly, checking data sources used for privileges, and keeping negative test cases in deployment pipelines.

With shared client scopes, a small change can have a wide blast radius. Every change should specify who can receive the new claim, which clients apply it, and which APIs/SPs treat that claim as privileged. When privileges are clearly traced from source to enforcement, incident response can fix the exact fault while preserving legitimate system access.

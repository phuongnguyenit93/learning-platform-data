# Limiting Privileges When Calling the Admin REST API

## 1. Why Does a Service Account Need Its Own Permission Boundary?

A directory synchronization process only needs to look up users, yet if granted `realm-admin`, it could hold broad rights to alter authentication settings, clients, and identities. When the process's secret is exposed, the incident is no longer confined to directory data.

In Keycloak, **a service account is a client's identity when the client performs work on its own behalf**. Service accounts typically obtain access tokens via the `client_credentials` grant, then use the token to call the Admin REST API. These are the process's permissions, not the permissions of a person who just logged into an application.

The goal of this lesson is to design a machine account with sufficient permissions for its assigned task, prove out-of-scope operations are rejected, and preserve those boundaries in operations. The principles apply to any HTTP calling platform, independent of programming language or framework.

Running example: `directory-reader` reads user lists in the `training` realm. The job does not need to create accounts, edit profiles, reset passwords, manage clients, or modify the realm.

## 2. Distinguishing Layers of Control

A successful call must pass through multiple layers:

```mermaid
flowchart LR
    A[directory-reader process] --> B[Client authentication at token endpoint]
    B --> C[Service account access token]
    C --> D[training realm Admin REST API]
    D --> E[Permission check for operation and resource]
    E --> F[Permitted outcome]
```

| Layer | Question to Answer | Example |
| --- | --- | --- |
| Client authentication | Which process is requesting a token? | Client `directory-reader` proves identity via configured authentication mechanism |
| Granted permissions | Which roles does the service account have? | Administrative client roles belonging to `realm-management` |
| Effective permissions in token | Which roles actually enter the access token? | Result of role assignment, role scope mapping, and protocol mappers |
| Administrative check | Is the token allowed to perform this operation on this resource? | Permitted to read users, denied deleting users |
| Additional controls | What else do networks, gateways, or intermediaries restrict? | Only identified workloads may connect to admin endpoints |

**Successful client authentication does not mean permission to administer the realm.** Likewise, obtaining a token with HTTP `200` proves only that token issuance succeeded; it does not prove an Admin REST API call will be accepted.

An application role like `catalog-reader` also does not automatically become a Keycloak administrative permission. Distinguish business roles in applications from the permissions the Admin REST API actually checks.

## 3. Start from the Operation Contract, Not the Largest Role

Before configuring Keycloak, list concrete tasks. Avoid vague descriptions such as "IAM integration" or "user sync".

| Business Task | Expected Call | Allowed? |
| --- | --- | --- |
| Search user by exact username | `GET /admin/realms/training/users?username=alice&exact=true` | Yes |
| Read a single user's profile | `GET /admin/realms/training/users/{id}` | Yes |
| Paginate user list | `GET /admin/realms/training/users?first=0&max=50` | Yes, if required by contract |
| Create or edit users | `POST /users`, `PUT /users/{id}` under realm admin path | No |
| Reset credentials | `PUT /users/{id}/reset-password` | No |
| Delete users | `DELETE /users/{id}` | No |
| Assign roles or add to groups | Corresponding role mapping, group membership endpoints | No |
| Manage clients, identity providers, or realm | Corresponding resource management endpoints | No |

Abbreviated paths in the table are all under `/admin/realms/training`. `{id}` is the resource's internal ID, not necessarily the username.

The contract must also state **data scope**. "Read all users in the realm" differs from "read only users of tenant A". If only a subset may be read, realm-wide read access already exceeds needs even without write permissions.

Search parameters sent by the client do not establish a security boundary. If a token can read the whole realm, the process can omit `username=alice`, swap IDs, or paginate to fetch other data.

## 4. Choosing Appropriate Administrative Permissions

In the typical model, a service account in the target realm is assigned client roles from the built-in management client `realm-management` within that same realm. Config screen names may change across versions, so verify both the client holding the roles and the realm.

Common roles:

| Role | General Meaning | Caution Points |
| --- | --- | --- |
| `query-users` | Allows user query operations per admin permission model | Does not automatically equal full profile viewing or editing rights |
| `view-users` | Permission to view user information per built-in permission model | Can open very broad read access across the realm |
| `manage-users` | User management permission | Far broader than updating a single attribute |
| `query-clients`, `view-clients` | Query or view clients per admin permission model | Grant only if the job genuinely needs client data |
| `manage-clients` | Manage clients | Can affect redirect URIs, token settings, and credentials |
| `view-realm`, `manage-realm` | View or manage realm settings | Realm changes can impact all users |
| `impersonation` | Related to user impersonation capability | Separate capability, outside directory-reading needs |
| `realm-admin` | Very broad realm-administration composite role | Never use as default for integration processes |

This table guides orientation; it does not replace checking endpoint permissions on the deployed version. An operation may require query permission, view permission, and related resource checks. Fine-grained admin permissions can also alter how lists are filtered and individual resources accessed.

For the realm-wide directory reader example, `query-users` and `view-users` are **candidate permissions to verify**. After testing required calls, remove any unneeded role and re-test. Do not add `manage-users` just because an undiagnosed `403` error occurred.

### Direct Roles Do Not Reflect All Permissions

Permissions can come from direct roles, composite roles, groups, or related default settings. A benign-sounding role like `integration-reader` can still contain broad admin roles inside.

When auditing, expand the composite tree and check the service account's effective permissions. Looking solely at directly assigned roles can miss another permission-granting path.

Do not create a shared composite containing both read and write permissions and reuse it across integrations. Adding a child role to that composite in the future can silently escalate permissions for many service accounts.

## 5. Configuring a Dedicated Service Account

A setup procedure can be performed via the Admin Console or equivalent automation:

1. Select the target realm, e.g., `training`.
2. Create a dedicated client for the `directory-reader` workload and its environment.
3. Enable client authentication and service account capability. For background-only jobs, turn off interactive login flows or other unneeded grants.
4. Choose an organization-supported client authentication mechanism; protect secrets or keys using a secret management system.
5. In the service account's roles section, assign the smallest expected admin role set from `realm-management` in the `training` realm.
6. Check effective roles across composites, groups, role scope mappings, and client scopes attached to the client.
7. Request a new token and test both allowed and disallowed endpoints.

Separate clients by task and trust level. For example, a directory-reading client and a privilege-provisioning client should not share a secret merely because both belong to HR systems.

Also separate development, testing, and production environments. Identical Client IDs across two realms do not make two service accounts the same identity or give them the same permissions.

### Prefer the Target Realm for Realm-Bounded Jobs

An integration managing only `training` should use an identity and permissions confined to that realm when the deployment model allows. Do not pick an account in `master` or a multi-realm admin identity just for setup convenience.

Cross-realm administration has its own permission model. Do not assume assigning a similarly named role in an arbitrary realm grants permissions in the target realm. Always test paths naming the exact realm and verify the token's issuer.

## 6. Limiting Effective Roles in the Access Token

For service account tokens, check simultaneously:

- Roles actually granted to the service account, including inherited roles.
- Roles permitted via role scope mappings of the client and related client scopes.
- Whether protocol mappers put role info where the receiving service reads it.

When `Full Scope Allowed` is enabled, the role scope filter can be very broad. For tightly controlled clients, consider disabling this option and configuring explicit role scope mappings for required roles. Afterward, obtain a new token to re-verify.

Disabling `Full Scope Allowed` does not revoke assigned roles, nor does it automatically identify the minimum permission set. If a broad composite role remains allowed in scope, token permissions stay broad. Conversely, assigning the right roles without passing them through role scope mapping can cause API rejections.

An example decoded token payload might look like:

```json
{
  "iss": "https://sso.example.com/realms/training",
  "sub": "<service-account-user-id>",
  "azp": "directory-reader",
  "resource_access": {
    "realm-management": {
      "roles": ["query-users", "view-users"]
    }
  }
}
```

This is an illustrative excerpt; real tokens carry additional claims and can be affected by mappers. `sub` represents the service account identity; `azp` helps identify the authorized client in this token format.

Decoding a JWT is for inspection only—**it does not verify signatures or prove token validity**. Never upload production tokens to public decoder websites. When an intermediary service validates tokens itself, it must verify signature, issuer, expiration, and audience per its own contract.

Do not rely on hiding a claim or removing a mapper as the primary privilege control. Reduce permissions at the source, constrain scopes properly, and then verify how the Admin REST API handles the live token.

The `scope` string in an OAuth request is also not an arbitrary admin permission list. Sending `scope=manage-users` does not create a `manage-users` role; permissions must be configured and legitimately granted.

## 7. Calling the API Without Exposing Credentials

Protocol-level token request:

```http
POST /realms/training/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=directory-reader&client_secret=<client-secret>
```

The example above assumes the client uses an appropriate secret-based authentication method. If the deployment uses another method, such as key-based authentication, use the matching request. All calls must go over valid HTTPS.

In the shell example below, the secret is mounted by the secret management system into a file readable only by the workload. Never put real secrets into source code, deployment commands, or terminal history.

```bash
set +x

TOKEN_RESPONSE=$(curl --silent --show-error --fail \
  --request POST \
  'https://sso.example.com/realms/training/protocol/openid-connect/token' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'client_id=directory-reader' \
  --data-urlencode 'client_secret@/run/secrets/directory-reader-secret') || exit 1

ACCESS_TOKEN=$(printf '%s' "$TOKEN_RESPONSE" | jq -er '.access_token') || exit 1

printf 'Authorization: Bearer %s\n' "$ACCESS_TOKEN" |
  curl --silent --show-error --fail \
    --header @- \
    'https://sso.example.com/admin/realms/training/users?username=alice&exact=true&first=0&max=20'

unset ACCESS_TOKEN TOKEN_RESPONSE
```

The example uses `curl` with stdin header support and `jq`. The token is passed via stdin for the header to avoid placing the token value directly in the `curl` process argument list. Disable shell tracing before handling secrets or tokens; do not enable verbose HTTP output when it could record `Authorization` headers.

`unset` reduces how long variables remain in the shell, though it does not guarantee wiping secrets from all memory regions. Workloads need an appropriate runtime environment, secret read permissions, and logging hygiene. User search results can also contain personal data; do not dump full responses into shared logs.

Service accounts typically obtain new access tokens via `client_credentials` when needed. Do not design applications assuming a refresh token is always present. Use `expires_in` or token lifetimes to manage caching and avoid requesting tokens unnecessarily per call.

## 8. Proving Least Privilege with Negative Testing

Allowed test cases only prove the client can do its job. Forbidden test cases prove the permission boundary.

For the directory-reading profile, execute in a test realm with dedicated test resources:

| Test Case | Expected Result |
| --- | --- |
| Request token with valid credentials | Succeeds; token belongs to right client and realm |
| Search or read user per contract | Succeeds and returns only data within committed scope |
| Create, edit, or delete user | Rejected; no data modified |
| Reset password or manipulate credentials | Rejected; credentials unchanged |
| Assign role or add user to group | Rejected; permissions unchanged |
| List or manage out-of-contract clients | Rejected per policy |
| Edit realm or identity providers | Rejected |
| Use token against another realm | Rejected; no out-of-scope data returned |
| Call without token or with invalid token | Authentication rejected |

Never attempt to delete or reset the password of a real account just to test permissions. Prepare test data and verify before/after state, since a misconfiguration might let a supposedly forbidden operation succeed.

Common signals:

- `401`: inspect token, issuer, signature, lifetime, and how credentials were sent.
- `403`: typically authenticated identity lacking required permission.
- `404`: could indicate wrong ID, wrong realm, or resource-hiding behavior; do not assume permissions are designed properly from this alone.
- `200` with empty list: could mean no matching data or filtered results; add known test resources beforehand.

Do not rely solely on HTTP status codes. Inspect response payloads and resource state. For example, an API returning `200` while exposing users from another tenant is still an authorization failure.

After every change to roles, scopes, or mappers, fetch a new token and record the test timestamp. Tokens issued prior to changes may carry old claims; using a stale token makes results hard to explain.

## 9. When Built-In Roles Are Still Too Broad

The requirement "update only the phone number of users in the employee group" has three constraints: update operation, user subset, and attribute subset. A realm-wide user management role cannot natively express all three constraints on its own.

Keycloak offers fine-grained administrative permission mechanisms in applicable versions and configurations. However, supported resource types, permission types, policy evaluation, and applicability to service accounts depend on the version and the generation of fine-grained admin features in use.

When considering this mechanism, verify directly on the deployed version:

1. Are the target resource type and operation supported for restriction?
2. Does the policy recognize and apply properly to service account identities?
3. Does the list endpoint filter results properly, and does the by-ID endpoint block out-of-scope resources?
4. Do previously granted broad admin roles override or bypass the narrow policy in the current evaluation path?
5. Can specific editable fields be restricted, or only full-resource update operations?

Do not grant `realm-admin` expecting a narrow policy to strip away all those broad powers. Nor assume every endpoint shares the same level of fine-grained control.

If the platform cannot express the exact boundary required, place an intermediary management service in front of Keycloak. This service authenticates workloads, checks tenants, authorizes exact business operations, and controls which fields get updated. The Keycloak admin token stays inside the intermediary service and is never handed to callers.

That intermediary service becomes a privileged component: test its authorization, guard against ID tampering for cross-tenant access, validate inputs, and protect secrets. Checks must apply per resource and per operation, not solely by URL.

## 10. Indirect Permissions That Can Widen Impact

Privilege reviews must look beyond role names:

- **Permission to edit user credentials:** may allow taking over privileged accounts depending on active safeguards. Test operations targeting admin accounts specifically.
- **Permission to assign roles or edit groups:** can open escalation paths if targets receive privileged roles or memberships.
- **Permission to manage clients:** can affect login flows, secrets, mappers, and token contents.
- **Permission to manage identity providers or authentication config:** can alter how identities are trusted or how users prove identity.
- **Broad data read permissions:** even without modifying config, can leak directories and personal data.

Do not infer that "lacking `realm-admin`" means "unable to cause major administrative impact". Analyze every change the service account can actually perform, including indirect effects through accounts, groups, and other settings.

If designs require multiple sensitive tasks, split them into separate workloads and service accounts with independent lifecycles. For instance, a directory reader process does not need to hold credentials for a special privilege-granting process.

## 11. Tokens, Secrets, and Permission Revocation

Least privilege also depends on how long exposed credentials remain usable.

- Choose access token lifetimes suited to risk and system load; avoid extending them merely to cut token fetches.
- Protect secrets or keys in a secret vault, restrict which workloads can read them, and rotate under a verified process.
- Never include secrets, tokens, or sensitive content in logs, metrics, URLs, or error messages.
- Verify new tokens after rotation and test old credential rejection per desired policy.
- Use distinct identities so one integration can be halted without disrupting unrelated tasks.

Rotating a client secret aims to stop or limit token issuance using old credentials per actual configuration. **Do not assume rotating secrets, removing roles, or disabling a client immediately invalidates all issued access tokens everywhere.** Effectiveness depends on how endpoints validate tokens, applied revocation or not-before mechanisms, and token lifetimes.

In incident response plans, test both scenarios: requesting new tokens with old credentials and calling APIs with tokens issued before the change. Measure how long access remains open. If emergency blocking is needed, prepare appropriate controls at the network, gateway, or platform layer alongside handling the exposed identity.

Restricting admin paths on the network reduces attack surface but does not replace permission checks inside Keycloak. A workload that can reach the network endpoint must still be denied when attempting out-of-contract operations.

## 12. Monitoring and Reviewing Permissions in Operations

Each administrative service account should have the following documented:

| Information | Purpose |
| --- | --- |
| Owner and task | Establishes accountability and justifies granted permissions |
| Realm, client ID, environment | Precisely identifies the identity and scope |
| Required endpoints, resources, and data | Provides baseline to compare granted permissions against real needs |
| Direct roles, composites, and related scopes | Detects inherited privilege creep |
| Authentication method and secret management location | Supports rotation, revocation, and incident response |
| Last test date and Keycloak version | Contextualizes test results and schedules re-testing |

Monitor anomalies such as a read-only client starting to hit write endpoints, accessing other realms, spikes in downloaded records, or elevated permission errors.

Admin Events help track system-recorded admin operations, yet do not automatically cover every data read. Check actual event coverage and supplement with access logs or caller telemetry where needed. Never log full requests/responses without sensitive-data controls.

Re-review permissions when adding features, editing composite roles, modifying client scopes, changing fine-grained admin mechanisms, or upgrading Keycloak. A previously passing permission test suite must be re-run whenever these factors change.

## 13. Decision Checklist for the Directory Reader Example

A configuration is acceptable when backed by the following evidence:

1. `directory-reader` uses a dedicated service account identity in the `training` realm with managed client authentication.
2. Admin roles are minimized to real read needs; no `realm-admin`, `manage-users`, `manage-clients`, or out-of-contract privileged roles exist through any inheritance path.
3. Role scope mappings and fresh tokens reflect the exact intended role set.
4. Allowed read cases return expected data; write, permission-change, and out-of-scope calls are blocked.
5. Secrets and tokens are protected, assigned an owner, rotatable, and covered by verified revocation scenarios.
6. Permission changes and deployment upgrades trigger appropriate re-testing.

If real requirements allow reading only a subset of users, a realm-wide read configuration fails the criterion even if all write calls are denied. In that case, narrow the data boundary via appropriate authorization capabilities or a controlled business service layer.

Limiting privileges for the Admin REST API means matching a process's permissions to its exact task, resources, and required duration. Results must be proven by API behavior, not merely by reading a role list on a configuration screen.

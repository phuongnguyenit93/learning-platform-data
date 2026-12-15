# How Client Scopes and Role Scopes Affect Machine-to-Machine Tokens

A service account having the right role yet still missing permissions in its token is a common issue in machine-to-machine integrations. The reverse is also dangerous: a workload only needs to read data, yet its token carries more roles than intended because the issuance scope is too broad.

In Keycloak, you must distinguish service account roles, role scope mappings, client scopes, protocol mappers, and the OAuth `scope` string. These components work together to determine what an issued token contains. None of them replaces the API verifying the token and enforcing permissions.

This lesson focuses on the Client Credentials flow and applies to any application platform using Keycloak.

## 1. Five Concepts to Separate

| Concept | Question It Answers | Example |
|---|---|---|
| Roles assigned to service account | Which role permissions does the machine identity hold? | `billing-api:invoice-read` |
| Role scope mapping | Which roles are permitted in the client's token issuance scope? | Allow `invoice-read`, do not open all roles |
| Client scope | Which configuration bundle is applied to the client and token request? | A bundle of mappers and role scopes for billing integration |
| Protocol mapper | Which data is placed into which claim? | Emit role into `resource_access` or add audience |
| OAuth `scope` | Which scope does the caller request under the authorization server's contract? | `scope=billing-export` |

A Keycloak client scope can contain mappers and role scope mappings. It is not merely a string inserted into the `scope` claim.

Nor does a role named `invoice-read` automatically turn into an OAuth scope of the same name. If an API uses scopes to make authorization decisions, that meaning must be explicitly configured and agreed upon.

### 1.1. Why This Distinction Matters

Suppose the token endpoint successfully returns an access token, but the API reports `invoice-read` is missing. Possible causes include:

- The role has not been assigned to the service account.
- The role is excluded from the issuance scope.
- The client scope containing the needed configuration has not been applied.
- The role-emitting mapper does not apply to access tokens.
- The API reads a different claim than the one emitted.
- The token has the role, but its audience is inappropriate.

Adding a string to the `scope` parameter does not automatically fix all of the above causes.

## 2. Identity in the Client Credentials Flow

With Client Credentials, the caller authenticates its client with Keycloak. The token is issued for the associated service account identity, not using the roles of a user sitting in front of a browser.

```mermaid
flowchart LR
    C[Workload client] -->|Client authentication| K[Keycloak]
    S[Service account and granted roles] --> K
    P[Client scopes, role scopes, and mappers] --> K
    K --> T[Access token]
    T --> A[API verifies and enforces permissions]
```

Therefore, when checking roles, you must inspect the service account's role mappings. Assigning a role to an admin user with a similar name or to an operator's account does not grant permissions to the machine job.

The Client ID used to request tokens and the client representing the receiving API must also be distinguished. For example, `report-job` is the caller, while `billing-api` is the target resource.

## 3. Intersection of Granted Permissions and Issuance Scope

When Full Scope Allowed is disabled and standard role mapping is used, a conceptual model for effective roles is:

```text
R_identity = effective roles held by the service account

R_scope    = roles permitted by the client's role scope mapping
             and the client scopes actually applied

R_effective = R_identity ∩ R_scope
```

Composite roles must be evaluated according to the effective roles they encompass. Do not compare only the role names visible on a direct assignment screen.

Role scope is an issuance boundary, not an action that grants new roles to the service account. If the service account lacks `invoice-write`, adding that role to role scope does not create `invoice-write` permission for the machine identity.

### 3.1. Simple Example

Suppose:

```text
Service account has:
  billing-api:invoice-read
  billing-api:invoice-export

Role scope allows:
  billing-api:invoice-read
  billing-api:invoice-write
```

The intersection is:

```text
billing-api:invoice-read
```

`invoice-export` is restricted by the issuance scope. `invoice-write` is not granted to the identity, so it cannot appear via standard role scope.

After this step, mappers still determine how effective roles are represented inside the token. Having an effective role does not mean every token type automatically receives the same role claim.

### 3.2. Role Scope Mappings Are Additive

Applied role scopes generally add to the set of allowed roles, rather than each scope acting as an independent negation layer.

If the `invoice-export` role is already allowed directly on the client, omitting an optional client scope that also contains that role will not remove it. It still has an entry path into scope from the direct configuration.

Therefore, to know why a role appears, you must check all sources that allow it: the client, applied client scopes, and related composite roles.

## 4. Default and Optional Client Scopes

A client scope can be linked to a client as default or optional.

| Link Type | How It Is Applied | Consequence |
|---|---|---|
| Default | Included in the applied configuration per Keycloak's mechanism without the caller requesting that scope name each time | Cannot treat omitting the name from the request as disabling the default scope |
| Optional | Caller requests via the `scope` parameter, and the scope must be valid, linked, and meet application conditions | Not any arbitrary scope name can be self-requested |

Some client scopes have role scope mappings used to check whether the principal is eligible to use that scope. This condition must also be evaluated for the service account, rather than treating the optional scope list as always active for every identity.

### 4.1. Callers Cannot Invent Client Scopes

A request with:

```text
grant_type=client_credentials&scope=administration-all
```

does not create a new client scope or grant administrative permissions. The scope must be understood and permitted by the authorization server per configuration.

How errors are returned or invalid scopes reflected must be tested on the deployed version and configuration. The security criterion is that a string sent by the caller must never expand permissions beyond policy.

### 4.2. Optional Is Not a Secret Boundary

If an optional scope is assigned to a client and the service account is eligible to use it, a workload holding the client credentials can request it. Do not rely on the assumption that normal application code will refrain from sending sensitive scope names.

When evaluating the maximum privilege of a machine identity, examine all scopes it can request, not just the token the job happens to use at inspection time.

## 5. How Does Full Scope Allowed Affect This?

Full Scope Allowed changes how role scopes are bounded. When full role scope is allowed, tokens can include many roles the service account holds, depending on mappers and related settings, rather than only the narrowed subset shown in the intersection example.

This option does not assign roles the service account lacks. However, it can cause a role granted for another purpose to appear in the current token as well.

### 5.1. Example of Permissions Issued Broader Than Expected

A service account has:

```text
invoice-read
invoice-export
```

The administrator wants normal tokens to contain only `invoice-read`, with `invoice-export` appearing only when the corresponding optional scope is requested.

If Full Scope Allowed still permits all roles and the role-emitting mapper is active, `invoice-export` can appear without that optional scope acting as a gating boundary.

To achieve the intended narrowing model, simultaneously check:

- Full Scope Allowed.
- Direct role scope mappings on the client.
- Role scopes of default and optional scopes.
- Mappers emitting roles.
- Effective roles of the service account, including composite roles.

Do not inspect only an optional scope and conclude the role is gated behind requesting that scope.

## 6. Mappers Decide How Tokens Represent Data

After determining effective data and roles, protocol mappers decide which claims are issued.

Example:

```text
Effective role billing-api:invoice-read
  → Role mapper
  → resource_access.billing-api.roles contains invoice-read
```

If the mapper is not applied to access tokens, the role may not appear where the API expects it. If the mapper uses a different claim name, the API needs the matching contract.

In many configurations, role mappers are grouped inside a shared client scope. If that group is not applied, assigning roles or role scopes alone will not produce the desired claims.

### 6.1. Do Not Treat Role Scope as a Filter for Arbitrary Claims

The role intersection mechanism applies to standard role evaluation. A custom mapper, hardcoded mapper, or another attribute interpreted by the application as a permission can produce authorization data through a different path.

For example, if a mapper emits claim `can_approve=true` from an uncontrolled attribute, restricting role scope to `invoice-read` does not strip that claim.

When auditing least privilege, inspect all claims the API uses to grant access, not only default role arrays.

### 6.2. The `scope` Claim Is Not an Inventory of Executed Mappers

A client scope can have a setting controlling whether its name is included in the token's `scope` string. Thus:

```text
Not seeing the client scope name in the scope claim
  ≠ Certainty that the client scope was not applied
```

Conversely, seeing the scope name does not prove all expected roles or claims were issued. Inspect the actual token and each mapper's conditions.

## 7. Example of Narrowing Tokens to Fit Needs

Suppose `report-job` needs to read invoices regularly and occasionally export data. It must not write or delete invoices.

### 7.1. Service Account Permissions

```text
Caller client: report-job
Service account has:
  billing-api:invoice-read
  billing-api:invoice-export

Does not have:
  billing-api:invoice-write
  billing-api:invoice-delete
```

Disable Full Scope Allowed for this narrowing model. Do not add other direct role scopes that unintentionally reopen permissions.

### 7.2. Custom Client Scopes

| Illustrative Client Scope | Link | Role Scope Mapping | Additional Configuration |
|---|---|---|---|
| `m2m-base` | Default | Not used to open extra business roles | Role-emitting mapper per chosen model and `billing-api` audience |
| `billing-read` | Default | `billing-api:invoice-read` | Allow scope name in `scope` claim per configuration |
| `billing-export` | Optional | `billing-api:invoice-export` | Allow scope name in `scope` claim per configuration |
| `billing-write` | Optional, for negative testing illustration only | `billing-api:invoice-write` | Do not grant this role to the service account |

The names in the table are not mandatory built-in Keycloak scopes. This is an example configuration to be created and tested per version capabilities.

In production configuration, there is no need to link `billing-write` if the client has no such need. That row serves only to illustrate that a known scope does not manufacture a missing role.

### 7.3. Token When Not Requesting the Optional Scope

Abbreviated request body:

```text
grant_type=client_credentials
```

Client authentication is performed separately via the configured mechanism over HTTPS. Under the example contract, the expected claim set looks like:

```json
{
  "aud": "billing-api",
  "scope": "billing-read",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-read"]
    }
  }
}
```

This is extracted data for illustration; real tokens also require issuer, subject, expiration, signature, or an appropriate verification mechanism.

### 7.4. Token When Requesting Export Permission

Abbreviated request body:

```text
grant_type=client_credentials&scope=billing-export
```

Target claims:

```json
{
  "aud": "billing-api",
  "scope": "billing-read billing-export",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-read", "invoice-export"]
    }
  }
}
```

The ordering of roles or scope names should not be a business condition; handle them as sets of values per contract.

### 7.5. Requesting Write Data Scope

If the caller requests `billing-write`, that must not cause the `invoice-write` role to appear because the service account lacks that role. The scope may have no effect or the request may be handled according to the actual configuration's error policy; observe both the response and the token.

The core criterion is that the API must not accept write operations when permission evidence is insufficient. Do not check only whether the token endpoint returns an error.

## 8. Audience and Role Scope Are Related, Not Identical

Audience identifies the resource where the token is intended to be used. Role scope restricts which roles may be issued. A token with the right role but the wrong audience must still be rejected by the API.

Keycloak can add audience via an explicitly configured mapper or a role-based audience resolution mechanism, if the corresponding mapper is applied. Do not assume assigning any client role will always produce the desired audience automatically.

Example distinction:

```text
resource_access.billing-api.roles contains invoice-read
```

versus:

```text
aud contains billing-api
```

The API must verify both parts per contract when they are used. `azp` or the caller's client ID does not replace audience.

### 8.1. Narrowing Audience Also Matters

A token carrying multiple audiences can be accepted at more APIs than intended. If a job only calls `billing-api`, consider emitting only the needed audience and separating identities when call paths have different permission boundaries.

Adding an audience does not grant business roles, but it expands the set of resource servers that may consider themselves valid recipients. Therefore, audience mappers must also be reviewed alongside role mappers.

## 9. Composite Roles and Indirectly Derived Permissions

A service account may be assigned a composite role such as:

```text
report-operator
  ├─ billing-api:invoice-read
  └─ billing-api:invoice-export
```

A change in the composite can alter the effective role set without operators directly editing the service account.

Similarly, composites in role scopes can widen the permitted scope. When evaluating a token, expand both sides:

```text
Identity's effective roles
Effective roles allowed by scope
```

Do not use a broad administrative composite for a job just because it contains a needed role. A valid change for an admin group can unintentionally affect machine identities.

Shared composites and shared client scopes should have owners and an impact-assessment process before modification.

## 10. Shared Client Scopes Increase the Blast Radius of Changes

A client scope can be attached to multiple clients. Editing mappers, audiences, or role scopes in a shared configuration can alter tokens for many workloads simultaneously.

Example:

```text
m2m-common
  → report-job
  → inventory-sync
  → partner-export
```

If a sensitive attribute or an audience is added to `m2m-common`, all three clients may be affected depending on how the scope is applied.

A change workflow should answer:

1. Which clients link this scope?
2. Is the link default or optional?
3. Which service accounts are eligible to use it?
4. Which claims, roles, and audiences change?
5. Which APIs might receive or interpret the token differently?

Do not evaluate a change using only a token from the single client being worked on.

## 11. Diagnostic Workflow When a Token Is Missing a Role

Trace from permission source to enforcement point:

### Step 1: Verify the Correct Principal

Confirm the request actually uses `client_credentials` and the right workload's client authentication. Inspect subject, issuer, and associated client in the token using a safe tool.

Do not open a regular user's role mappings and mistake them for the service account's roles.

### Step 2: Check Effective Roles

Confirm the service account has the role directly or through a composite. Distinguish realm roles from client roles, and identify the client owning the role.

Two clients can both have a role named `read`; that is not a single realm-wide role.

### Step 3: Check Issuance Scope

Inspect Full Scope Allowed, direct role scopes, and the default or optional client scopes actually applied. Look for indirect scoping paths via composites as well.

### Step 4: Check Mappers

Is the role-emitting mapper included in the applied configuration set? Does it emit into access tokens? Do claim name and structure match the API contract?

If a scope has a role-based application condition, confirm the service account satisfies it.

### Step 5: Request a New Token

A signed token does not update itself after roles or mappers are edited. Use a newly issued token to verify the new configuration; do not just re-decode an old token.

### Step 6: Check at the API

If the token is already right yet still rejected, check audience, issuer, expiration, and how the API reads roles or scopes. Do not grant extra permissions to mask a claim-parsing bug.

## 12. Diagnostic Workflow When a Token Has Too Many Permissions

When an unintended role appears, check in order:

- Does the service account have that role directly or via any composite?
- Is Full Scope Allowed opening the entire scope?
- Does a direct role scope on the client allow that role?
- Which default scope opens that scope?
- Which optional scope was requested and took effect?
- Does a composite in the role scope contain that role?
- Which mapper is emitting a claim the API interprets as a permission?

Do not merely delete the role name from one scope if the role still has an allowed path from elsewhere. Inspect a new token after changes and re-run cases that must be denied.

For custom claims, inspect both the data source and attribute modification rights. Role scope does not guard an authorization claim produced via a path outside standard roles.

## 13. Required Test Matrix

| Case | What Needs to Be Proven |
|---|---|
| Not requesting optional scope | Has only permissions per default configuration and selected scope |
| Requesting granted optional scope | Receives the exact corresponding additional permissions or claims |
| Requesting unlinked scope | Does not open permissions beyond policy |
| Scope allows role but service account lacks role | Does not manufacture the missing role |
| Service account has role but role scope excludes it | Role is not emitted via the model's standard role mapper |
| Enabling Full Scope Allowed in test environment | Clear understanding of the additional permissions emitted |
| Removing role mapper from applied set | Clear understanding of how effective roles and actual claims differ |
| Scope name omitted from `scope` claim | Do not misdiagnose that the scope was not applied |
| Missing or wrong audience | API rejects the token |
| Changing composite or shared scope | Affected clients are evaluated |
| Old token after permission removal | Behavior matches defined token and revocation policy |
| Same role but different tenant | API still checks resource scope |

The final test must call the actual API endpoints, including forbidden operations. Looking at token XML or JSON alone does not prove the API enforces policy correctly.

## 14. Maximum Credential Privilege Must Be Evaluated Separately

A workload normally requesting only a read scope does not mean its credential has only read privileges. If the credential can request an export optional scope, anyone holding the credential can exploit that permission.

When a stronger boundary is needed between two operation types, consider separate clients and service accounts:

```text
report-reader
  → read-only

report-exporter
  → separately approved export permission
```

The decision to split should be based on owner, runtime environment, sensitivity, and operational workflow. Optional scopes are useful for producing narrowly scoped tokens on demand; they do not create a human approval step or a second secret.

Tokens must also be restricted by tenant or resource at the API when required. Role scopes operate primarily on roles and do not automatically filter rows in an application database.

## 15. Scope Changes and Permission Revocation

Editing role mappings, client scopes, or mappers primarily affects tokens issued under the new configuration. Already-issued access tokens do not have their claims rewritten.

If the API validates self-contained tokens locally and the token remains unexpired, old permissions may continue to be accepted under existing policy. Define appropriate token lifetimes and runtime revocation or permission checks for sensitive operations.

When a shared scope accidentally issues overly broad permissions, the remediation workflow should include:

1. Block the misconfigured permission issuance for new tokens.
2. Identify potentially affected clients and tokens.
3. Assess credentials, workloads, and the token usage window.
4. Apply measures to restrict old tokens per system capabilities.
5. Audit APIs and data that were accessed.

Do not assume removing an optional scope from a client immediately strips permissions from all existing tokens.

## 16. Practical Scenario

A job had a service account granted `invoice-read` and `invoice-export`. The integration team created an optional scope `billing-export`, thinking the default token would have only read permission. However, the API receiving the default token still saw both roles.

Investigation showed Full Scope Allowed was opening all roles and the role-emitting mapper remained active. The optional scope was not acting as an issuance boundary as the team expected.

They disabled Full Scope Allowed for this model, reviewed direct role scopes and default scopes, kept the read role in the default scope, and placed the export role in the optional scope. Next, they requested new tokens with and without `scope=billing-export`, verified the role set and audience, and test-called the read, export, and write APIs.

Write permission remained denied because the service account lacked the write role. The team also noted that the job's credential had the capability to request export permission; if they ever need to separate operators or execution environments, they will use a separate client rather than relying solely on optional scope names.

## 17. Completion Criteria

A clear machine-to-machine token design needs:

- A list of effective roles of the service account.
- The role scope set from the client, applied scopes, and related composites.
- An explicit decision on Full Scope Allowed.
- Separation of default scopes, optional scopes, and applied conditions.
- A mapper contract for roles, audience, and other authorization claims.
- Evidence that new tokens carry the exact permission set per scope request.
- API checks for issuer, audience, expiration, permissions, and resources.
- Assessment of maximum credential privilege and impact on shared clients.
- A policy for already-issued tokens when permissions change.

Client scopes and role scopes allow Keycloak to control how a machine identity's permissions are represented in tokens. When these layers are understood, designers can issue tokens sufficient for the job, diagnose missing permissions, and prevent unintended privilege expansion.

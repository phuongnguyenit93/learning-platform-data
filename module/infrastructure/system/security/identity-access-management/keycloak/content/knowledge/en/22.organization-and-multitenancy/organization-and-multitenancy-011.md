# Testing Data, Permission, and Session Isolation

## Objective and Scope

A multi-tenant system cannot be considered isolated merely because the admin page shows two organizations or tokens carry a group claim. It must be proven that users read and modify only data within their granted scope, permissions from one tenant do not bleed into another, and sessions cannot be misused across users or organization contexts.

This lesson builds a methodology for testing Keycloak integration with APIs, frontends/BFFs, and data components. Examples use hypothetical data in a test environment; the lesson does not execute operations against a live deployment.

After this lesson, learners will be able to:

- Prepare tenant, principal, resource, and session fixtures to uncover isolation bugs.
- Build a test matrix covering both horizontal and vertical authorization dimensions.
- Inspect returned data alongside side effects, rather than looking only at status codes.
- Verify tenant switching, logout, and membership/role revocation.
- Track tenant boundaries across caches, connections, files, jobs, and administrative permissions.

Content is language- and framework-agnostic.

## 1. Write Invariants Before Writing Test Cases

Define the invariants the system must uphold:

```text
I1. Principals can read only resources belonging to an authorized tenant.
I2. Permission to perform an action is evaluated within the exact tenant.
I3. Rejected requests produce no unauthorized side effects.
I4. Cookies/tokens/sessions never cause a request to use the wrong principal or context.
I5. Permission changes take effect within published revocation bounds.
I6. Administration of tenant A does not implicitly grant administration of tenant B.
```

Make these invariants concrete for the product. For instance, a user holding memberships in both Acme and Globex being able to read both when authorized is not an isolation bug. What must be prevented is using Acme's admin permissions to perform admin actions in Globex, where that user is only a viewer.

Similarly, the same realm may intentionally share an SSO session across applications or organizations. SSO does not mean access to every tenant. Tests must distinguish legitimate shared authentication from mixed data permissions.

Before running tests, record the Keycloak version, realm, Organizations/group configuration, mappers, clients, audience, BFF, and API details. Results are meaningful only for the verified configuration.

## 2. Prepare Minimal Tenants That Are Distinct Enough

Use at least two tenants with easily distinguishable data:

| Tenant | Illustrative Resources | Verification Marker |
|---|---|---|
| Acme | Invoice `A-INV-101`, file `A-DOC-101` | Marker `ONLY_ACME_TEST_DATA` |
| Globex | Invoice `B-INV-101`, file `B-DOC-101` | Marker `ONLY_GLOBEX_TEST_DATA` |

If IDs are unique only within each tenant, add a pair sharing the exact same internal ID across both tenants. That pair catches queries or caches omitting the tenant from keys.

Prepare principals:

| Principal | Acme Permissions | Globex Permissions | Testing Goal |
|---|---|---|---|
| `acme-reader` | Read | None | Cross-tenant access at same privilege level |
| `globex-reader` | None | Read | Globex-side control case |
| `acme-admin` | Business admin | None | High privilege must not cross tenant boundary |
| `dual-user` | Admin | Read-only | Catch flattened roles |
| `realm-user-no-membership` | None | None | No fallback to a default tenant |
| Scoped service account | Per designed workload permissions | Per designed workload permissions | Do not treat machine tokens as users |

Workload permissions do not necessarily come from user organization memberships. Model them separately per application with fixtures representing that exact model.

Accounts used to set up the environment and inspect post-state must be separate from accounts under test. Never send every request with a realm-admin token and conclude tenant policies work.

## 3. Build a Principal–Action–Resource–Context Matrix

Each test case must specify:

```text
Principal and credential source
Requested tenant
Action
Actual resource
Session/client context
Expected outcome
Data/side effects that must NOT occur
```

Starter matrix:

| Principal | Operation | Resource | Expectation |
|---|---|---|---|
| acme-reader | Read | Acme invoice | Permitted per read permission |
| acme-reader | Read | Globex invoice | Denied, no content leaked |
| globex-reader | Read | Globex invoice | Permitted as control case |
| acme-reader | Edit | Acme invoice | Denied for lacking action permission |
| acme-admin | Edit | Globex invoice | Denied despite holding admin role in Acme |
| dual-user | Edit | Acme invoice | Per Acme admin permission |
| dual-user | Edit | Globex invoice | Denied because only read permission exists in Globex |
| user without membership | List | Any invoice | Must not self-assign a tenant or return all data |
| Wrong-audience token | Read | Acme invoice | Rejected at token validation layer |
| Service account | Call user-only `/me` | Personal profile | Follows principal policy; not treated as a human user |

OWASP distinguishes horizontal from vertical privilege escalation testing and recommends swapping identities/sessions alongside parameters to compare behavior. See [Testing for Bypassing Authorization Schema](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema).

It is unnecessary to test a giant Cartesian product mechanically. However, cross-tenant cases, differing privileges within the same tenant, and a single user holding differing permissions across tenants must have explicit cases.

## 4. Use Valid Tokens to Test Authorization, Invalid Tokens to Test Validation

To uncover authorization bugs, use real tokens from logged-in test principals or tokens obtained through the real flow. If you only tamper with a JWT payload, the token fails signature verification before reaching tenant policies; that case does not prove the API checks tenants properly.

Separate two groups:

| Group | Input | Goal |
|---|---|---|
| Credential validation | Signature-tampered, expired, wrong issuer/audience, ID token instead of access token | Resource server accepts only valid credentials |
| Resource authorization | Valid token of a user from another tenant or lacking permissions | Policy/API enforces data and action boundaries |

Example request pair:

```http
GET /tenants/acme/invoices/A-INV-101
Authorization: Bearer <access-token-of-acme-reader>
```

```http
GET /tenants/globex/invoices/B-INV-101
Authorization: Bearer <same-access-token-of-acme-reader>
```

Next, keep the Acme tenant while trying a Globex ID:

```http
GET /tenants/acme/invoices/B-INV-101
Authorization: Bearer <access-token-of-acme-reader>
```

The third case catches systems that check membership against the route and then query the resource by global ID without binding the record's tenant.

Other tenant-selector locations must also be tested per contract: subdomain, path, query, body, and header. Never test only one location if the API also accepts another location that can override it.

## 5. Inspect Response Data, Not Just HTTP Codes

An API can return `200` for a valid list while accidentally including a record from another tenant. Another API might return `403` after already executing the mutation. Therefore, status codes are part of the evidence, never the entire result.

For reads, assert:

- Only IDs and markers within the granted scope appear.
- No data leaks via linked fields, nested objects, or file URLs.
- No other tenant's data leaks via counts, sums, facets, or statistics.
- Pagination, filtering, sorting, and search preserve tenant boundaries.
- Exports and downloaded files enforce the same restrictions as detail screens/APIs.

Surfaces to cover:

| Surface | Easy Bug-Catching Case |
|---|---|
| Detail | Use tenant B ID with tenant A credential |
| List | Omit tenant filter or tamper with query |
| Search | Search for a marker existing only in tenant B |
| Statistics | Compare sums/counts against known fixture data |
| Export | Inspect every row and resulting links |
| Files | Use another tenant's object ID/path or signed URL |
| GraphQL/batch | Mix IDs from two tenants in the same request |

The API contract may use `403` or `404` for unauthorized resources. Tests should follow the contract, while always asserting no protected data is returned. Do not force every denial to share the same status code if endpoints have different semantics.

OWASP emphasizes object access control and isolation of data, caches, and storage in [Multi-Tenant Application Security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

## 6. For Writes, Measure Both Before and After State

For example, acme-admin tries to edit a Globex invoice. Before the request, the verification harness records fixture state via a separate authoritative channel; after the request, compare:

```text
Record values are unchanged.
No unauthorized change history or business transactions generated.
No unexpected emails/webhooks sent.
No jobs created that could apply changes later.
Caches are not refreshed with another tenant's data.
```

The post-state inspection channel should exist only in test infrastructure with appropriate permissions. Never add an authorization-bypassing endpoint to production solely to make testing easier.

For batch/bulk requests, mix permitted and forbidden resources:

```json
{
  "invoice_ids": ["A-INV-101", "B-INV-101"],
  "action": "approve"
}
```

The system must have an explicit contract: reject the entire batch or process items individually with explicit results. Either way, the Globex invoice must not be updated unauthorizedly. Tests must check the post-state of both resources.

Run mutation/deletion cases on dedicated fixtures with run-scoped namespaces and bounded cleanup. Never use live customer accounts or data as control fixtures.

## 7. Session Testing Requires Independent Browser Contexts

Two tabs on the same origin typically share cookies and parts of browser storage. Therefore, opening a second tab does not create an independent session for testing two users.

Maintain at least:

```text
Browser context A: acme-reader
Browser context B: globex-reader
Browser context C: dual-user with tenant-switching scenarios
```

Use profiles/containers/contexts whose cookies and storage are isolated by the test tool. Never print real tokens/cookies into logs or public artifacts.

### 7.1. Do Not Mix Identities Across Sessions

Cases to run:

- A logs in, B logs in; subsequent A requests still use principal A.
- B logging out does not give A cookies or tokens belonging to B.
- Concurrent refreshes in two sessions do not write one session's token into the other.
- Login callbacks hitting a different node still bind to the right transaction and session.
- Reusing an old session cookie after logout does not restore a server-closed session.

OWASP tests logout by verifying server-side state invalidation and attempting to reuse old session credentials, rather than merely observing a logout button. See [Testing Logout Functionality](https://wstg.owasp.org/stable/4-Web_Application_Security_Testing/06-Session_Management_Testing/06-Testing_for_Logout_Functionality/).

### 7.2. Switching Tenants Within the Same Identity Must Not Carry Wrong Permissions

For dual-user:

1. Open Acme and perform an allowed admin operation.
2. Switch to Globex.
3. Read permitted Globex data.
4. Retry the corresponding admin operation in Globex.
5. Open two functional tabs/contexts for Acme and Globex, sending interleaved requests.

Step 4 must be denied if Globex permissions are viewer-only. Step 5 catches a global `currentTenant` variable or mutable server session state getting overwritten and causing requests to use the wrong tenant.

If the product intentionally permits only one active tenant per session, specify and test the behavior of the old tab after switching tenants. Requests from the old tab must not silently mutate the new tenant while the UI still shows the old tenant.

## 8. Verify Organizations Context and Token Claims

If using Organizations, prepare scope/context cases matching the exact version's capabilities:

- User belonging only to Acme requests Acme context.
- User belonging only to Acme attempts to request Globex context.
- Multi-organization user selects each context.
- Client requests a broader set of organizations while the API still checks the target tenant.
- Missing mapper or changed claim structure does not cause the API to fall back to broad access.

Keycloak describes organization scope forms and mappers in [Mapping organization claims](https://www.keycloak.org/docs/latest/server_admin/#_mapping_organization_claims_). Token contents must be verified against actual configuration, not merely expected from the scope name.

A token with a valid organization claim is not enough to conclude the API is isolated. Send that token to routes/resources of both permitted and forbidden tenants.

With realm-per-tenant, add cases where an issuer A token calls an endpoint intended for tenant B, even when username or an external identifier matches. The system must not merge principals from two realms solely on matching email.

## 9. Permission Revocation Must Have a Verifiable Time Bound

Before testing offboarding, record the requirement:

```text
Revocation event: remove Acme membership of principal X.
Measurement start: when the authoritative change is confirmed.
Access paths: API, BFF, caches, refresh, and related jobs.
Completion bound: per product revocation policy.
Permissions to retain: Globex permissions if the decision revokes Acme only.
```

A figure like "at most 60 seconds" only means something if configuration and architecture genuinely meet it. Never cite default token lifetime as proof in place of measuring end-to-end flow behavior.

Verification sequence:

1. Before revocation, confirm the Acme case is permitted.
2. Hold references to old credentials/sessions in the security test suite.
3. Remove permissions using the defined mechanism and scope.
4. Attempt requests with old credentials, old BFF sessions, and refreshed tokens if still obtainable.
5. Record the timestamp when every path that must be blocked begins denying.
6. Confirm Globex permissions remain intact if outside revocation scope.
7. Log back in via the IdP to verify auto-membership sources do not re-grant permissions against policy.

Do not poll indefinitely. The test suite needs a deadline and must fail if exceeding revocation requirements; record timestamps and correlation IDs to pinpoint slow layers.

Keycloak manages SSO sessions, client sessions, and tokens; applications/BFFs may have additional sessions and caches. Never treat central logout as proof that all JWT access tokens at every resource server were invalidated instantaneously.

### Test Exact Logout Scope

Separate cases:

| Operation | Expectation Product Must Define |
|---|---|
| Single-application logout | That application's session ends; SSO state per design |
| SSO logout | Applications supporting the relevant mechanism handle scope properly |
| Revoke Acme membership | Acme access lost; do not assume identity must be deleted everywhere |
| Disable entire account | Sessions and permissions per goal of blocking the entire principal |

Test according to the published scope, without applying a blanket assumption that all logout actions must have identical impact.

## 10. Test Shared Components and Concurrency Scenarios

| Component | Test Case |
|---|---|
| Data cache | A warms cache, B requests identical ID; A's data is not seen |
| Permission cache | Acme admin then Globex viewer; tenantless admin conclusion is not reused |
| Connection pool | Request A then B on reused infrastructure; does not retain A's tenant context |
| Workers | Acme and Globex jobs run interleaved; data and outputs match respective tenants |
| Object storage | B's URL/path cannot be used with A's credentials outside sharing contracts |
| Multi-node BFF | Sessions, callbacks, and refreshes bind to the right user/tenant |
| Bulk/transactions | Request mixing permitted and forbidden objects performs no unauthorized updates |

Concurrency tests should have explicit initial conditions and synchronization signals, rather than just firing many requests and hoping a race triggers. For instance, intentionally make two requests from dual-user hit the tenant-context read point together to check whether state gets overwritten.

Similarly, when refresh races with logout, a closed session must not "resurrect" because one node persisted a new token afterward. When permissions change concurrently with a write operation, the outcome must obey the defined consistency policy.

If the membership source, policy, or session store fails, the system must not fall back to a broad-privilege default tenant. It may return a temporary error per contract, but never return protected data or execute unauthorized side effects.

## 11. Test Administrative Permissions Separately from Business Permissions

A user with Acme invoice administration permissions does not implicitly have permission to use Keycloak's Admin API. Conversely, an identity admin account delegated for Acme must be restricted strictly to its management scope.

Cases should include:

- Acme admin only views/adds/removes members within assigned scope.
- Cannot add themselves to a Globex group or organization.
- Cannot assign realm/client roles exceeding delegated admin authority.
- Cannot alter mappers or IdP mappings to open access to another tenant.
- Multi-organization users do not expose profiles/memberships outside viewable scope.

Fine-grained admin permissions and Organizations evolve across versions. The test suite needs real delegated admin accounts configured for the deployed release, checking both UI and APIs. A hidden menu does not prove direct requests are blocked.

If managed memberships exist, removing a member can affect the realm account lifecycle. Related cases must use dedicated fixtures and explicit expectations to avoid confusing global account loss with single-tenant revocation.

## 12. Automate with Data-Driven Cases and Reviewable Evidence

Example data-driven test case:

```yaml
caseId: isolation-dual-user-globex-admin-denied
principalFixture: dual-user
credentialFixture: access-token-for-orders-api
requestedTenant: globex
action: invoice-update
resourceFixture: B-INV-101
expected:
  decision: deny
  protectedDataReturned: false
  targetRecordChanged: false
  jobCreated: false
reason: Only has read access in Globex, despite being Acme admin
```

This is an application test specification schema, not a Keycloak configuration. Credential fixtures should be references loaded securely at runtime, never tokens committed into files.

A conceptual test loop:

```text
for each case:
    restoreOwnedFixtureState(case)
    credential = obtainCredentialForExactPrincipal(case)
    before = inspectExpectedTargetStateWithTestAuthority(case)

    response = executeApplicationRequest(case, credential)

    after = inspectExpectedTargetStateWithTestAuthority(case)
    assertResponseMatchesContract(response, case)
    assertNoForbiddenTenantData(response, case)
    assertEffectsMatchExpected(before, after, case)
    recordRedactedEvidence(case, response, before, after)
```

These functions are the test harness's responsibility; this lesson does not supply a ready-to-run script. Post-state inspection should not rely solely on the same endpoint suspected of leaking permissions as its single source of truth.

Evidence should include case ID, system versions, principal reference, tenant, credential-redacted request, expected/actual, correlation ID, and relevant data state. Never capture or log full bearer tokens, refresh tokens, or session cookies.

## 13. Organize Regression Suites Around High-Risk Changes

A practical verification suite can be tiered by cost:

- Core API cases run on changes to authorization, tenant routing, or data queries.
- Browser/session cases run on changes to OIDC clients, callbacks, cookies, BFFs, or tenant-switching logic.
- Lifecycle cases run on changes to invitations, memberships, groups, IdP mappings, and offboarding.
- Multi-node/concurrency cases run on changes to session stores, caches, refresh, or connection context.
- Upgrade cases run when upgrading Keycloak, mappers, policy providers, or protocol libraries.

Each group needs both allow cases, to prevent a "deny-everything" system from being mistaken for secure, and deny cases, to catch unintended privilege opening.

A meaningful test conclusion must state the verified scope and remaining limitations. "Two tenants logged in successfully" only proves login; "all cross-tenant cases were denied with zero data leakage and zero side effects, and revocation met measured time bounds" is direct evidence for the boundaries that must be protected.
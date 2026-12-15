# Evaluating client scopes to inspect expected tokens

A token missing a role or carrying extra data can stem from multiple configuration layers: an unattached client scope, an unrequested optional scope, a mapper disabled for that token type, an overly broad role scope mapping, or missing source data. Reading each screen in isolation rarely reveals the combined outcome.

Keycloak's **Evaluate client scopes** feature lets you inspect effective configuration and expected token contents for a chosen client, scope set, and user. It is a valuable diagnostic tool before changing applications or rolling out configurations across many clients.

However, simulated output does not replace a real login, a real token request, and an API authorization decision. This lesson walks through using Evaluate to isolate root causes, building a verification matrix, and connecting simulated previews to real behavior.

## 1. What questions can Evaluate answer?

Depending on version and UI, the evaluation area can show:

- Effective protocol mappers after combining scopes.
- Effective role scope mappings.
- Expected access token contents.
- Expected ID token contents.
- Expected UserInfo contents.

Labels typically resemble Effective protocol mappers, Effective role scope mappings, Generated access token, Generated ID token, and Generated user info.

| Question | Value of Evaluate |
|---|---|
| Which mappers is the client using? | Reveals the combined result of client-specific config and applied scopes |
| Do optional scopes change the mapper set? | Compares the same client/user across different scope values |
| Which roles are allowed to participate in issuance? | Inspects effective role scope mappings |
| Which roles/claims might a user appear with? | Previews sample output generated from data and evaluation context |
| Is the claim in the access token or ID token? | Compares each supported output side by side |

The tool does not answer questions like "did the user complete MFA?", "did the app send valid PKCE?", or "does the API verify audience?" Those require live flows and separate tests.

## 2. The evaluation input model

An evaluation run is meaningful when at least the following are recorded:

```text
realm
client
selected user/subject if output requires one
requested scope value
configuration state under evaluation
output type being inspected
```

Results depend on multiple factors:

```mermaid
flowchart TD
    C[Client and dedicated config] --> E[Evaluate]
    D[Default client scopes] --> E
    O[Requested and eligible optional scopes] --> E
    U[User: roles, groups, attributes] --> E
    M[Protocol mappers and role scope mappings] --> E
    E --> P[Effective configuration]
    E --> T[Expected Token/UserInfo]
    T --> V[Cross-check with real flow and API]
```

Do not change multiple inputs at once while isolating a cause. Switching user, adding scopes, and editing mappers simultaneously obscures what drove the change.

### Same user, different clients can yield different results

Lan may hold many roles in the realm, yet the preview token for `finance-web` contains only the subset appropriate for that client. Another client with different scopes or mappers will yield a different result.

Do not use preview results from a "similar" client to conclude a failing client is configured properly.

## 3. Preparing an explainable scenario

Suppose realm `workforce` has:

```text
Login client:
  finance-web

Token-receiving API:
  billing-api

Roles of billing-api:
  invoice.read
  invoice.approve
  invoice.export
```

Expected scope configuration:

```text
Default client scope billing-read:
  permits invoice.read in role scope mapping

Optional client scope billing-review:
  permits invoice.approve in role scope mapping

Full Scope Allowed:
  disabled per explicit least-privilege design
```

Assume standard role mappers are configured properly, no mappers hardcode permissions, and Billing audience is configured under a separate contract.

Prepare test accounts:

| Account | Effective roles | Purpose |
|---|---|---|
| `viewer-a` | `invoice.read` | Reader without approval rights |
| `reviewer-a` | `invoice.read`, `invoice.approve` | Valid approver |
| `exporter-a` | `invoice.read`, `invoice.export` | Holds extra role that read scope should exclude |
| `unprivileged-a` | No Billing roles | Proves scopes do not grant missing roles |

In multi-tenant systems, add accounts with the same roles in another tenant. This separates role bugs from tenant-data bugs.

Account and scope names in this example are illustrative configurations, not objects created automatically by Keycloak.

## 4. Opening Evaluate and selecting the right context

Menu labels may vary by version. Navigation typically starts from the realm, selects the client, then opens Client scopes and the Evaluate tab.

### Step 1: Confirm realm and client

Note `workforce` and `finance-web` explicitly. Check the environment and browser hostname to avoid evaluating staging while debugging a production issue.

Identical Client IDs in two realms are not the same object. When using APIs, also distinguish Client ID from internal client ID.

### Step 2: Select a user when inspecting per-user outputs

Pick the right test account. Do not rely solely on display name if names collide; use stable identifiers when cross-checking.

Part of the effective-config view can be inspected by scope without carrying the same meaning as output computed for a user. Know whether you are viewing client-level effective settings or a specific subject's evaluated output.

### Step 3: Set the Scope parameter

Start with the minimal scope the application actually sends, for example:

```text
openid
```

Then re-evaluate the same user with:

```text
openid billing-review
```

Default client scopes are evaluated per configuration; optional scopes must be validly requested and satisfy applicability conditions. Do not type a role name like `invoice.approve` and assume it acts as a client scope.

### Step 4: Inspect each output type

Read effective mappers, role scope mappings, and sample tokens sequentially. Do not jump straight to the sample token and guess backward from one missing claim.

Hold inputs steady when switching between access token, ID token, and UserInfo so you compare the exact same scenario.

## 5. Reading Effective protocol mappers

The effective mappers list identifies configurations eligible to participate in issuance within the evaluation context.

For each relevant mapper, verify:

- Does it come from the dedicated scope/client config or a shared client scope?
- Is that client scope default or optional?
- Which source does the mapper pull from?
- Are claim name and path accurate?
- Are JSON type and multivalued settings right?
- Is it enabled for access token, ID token, UserInfo, or supported targets?
- Is another mapper writing to the same claim?

### If an expected mapper is absent

Check linking issues first:

```text
scope not attached to client?
attached as optional but request omitted it?
wrong scope name or protocol?
scope ineligible for subject/context?
inspecting the wrong client?
```

Do not immediately clone a copy of the mapper onto the client before understanding why the original mapper is inactive. Copies may fix the immediate symptom while creating conflicts or unintended data exposure later.

### Mapper presence does not guarantee claim data

The source attribute may be missing, or the mapper may emit only to another token type. A mapper relying on session notes or live login context may also lack that data in a static evaluation preview.

Separate clearly:

```text
mapper selected
    differs from
mapper has valid source data
    differs from
claim appears in the inspected output
```

## 6. Reading Effective role scope mappings

This view clarifies the role range the client is permitted to present per configuration. Do not confuse it with every role the user owns or every permission the API will grant.

Conceptual model with standard role mappers and bounded scope:

```text
U = effective roles of user
S = roles permitted within client scopes

candidate roles ≈ U ∩ S
```

Both sets can expand through composites. User roles can also arrive via groups and ancestors.

Labels such as "granted" in scope views must be read in the role-scope-mapping context. Do not infer that every role listed in the scope is assigned to all users.

### Examples

`reviewer-a` has read and approve, yet requests only the default flow. If S permits only read, the expected token does not carry approve.

`viewer-a` requests `billing-review` yet lacks approve. The scope does not grant the missing approve role.

`exporter-a` holds export, yet the evaluated scope excludes export. This account is valuable for proving scope narrowing actually works.

### Check Full Scope Allowed

If the expected token includes more roles than intended, inspect Full Scope Allowed. When enabled, adding a narrow role scope mapping may not create the restriction operators expect.

Also check default client scopes, composites, and hardcoded mappers. The intersection model does not cover every path by which an extension or hardcoded role mapper can write claims.

## 7. Reading the expected access token

For `reviewer-a` validly requesting the optional scope, the expected payload might resemble:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-reviewer-a",
  "azp": "finance-web",
  "aud": "billing-api",
  "scope": "openid billing-read billing-review",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read", "invoice.approve"]
    }
  },
  "platform": {
    "tenant_ids": ["tenant-a"]
  }
}
```

This is an illustrative payload omitting many standard claims. Scope strings, audiences, and tenant claims require matching configuration; merely naming a scope similarly will not produce this payload.

Read in order:

1. **Issuer:** right realm and environment?
2. **Subject:** right selected user?
3. **Client/context:** do `azp` and settings match the evaluated client?
4. **Audience:** does it match the intended API?
5. **Role namespace:** reading roles under the right `billing-api` client?
6. **Additional claims:** are name, type, multiplicity, and source right?
7. **Unnecessary data:** any out-of-contract roles, groups, or personal info?

Do not inspect only claims that must be present. Also verify forbidden claims/permissions are absent, such as `invoice.export` in a read-only flow.

### The scope claim is not full evidence

A client scope can be configured to exclude its name from the scope string while its mappers still run. Conversely, seeing a scope name does not prove the user holds corresponding roles.

Cross-check mappers, role scope mappings, and actual permission claims rather than reasoning from a single scope string.

## 8. Comparing ID token and UserInfo

If a claim appears in the ID token but not the access token, inspect the mapper's target flags before touching roles.

| Output | Verification question |
|---|---|
| Access token | Does the receiving API get the right audience and permission claims? |
| ID token | Does the client get login-result details it needs? |
| UserInfo | Which claims is the endpoint expected to return per scopes/mappers? |

Do not send an ID token instead of an access token to an API just because the ID token preview looks complete. Their purpose, audience, and verification rules differ.

An expected UserInfo preview also does not guarantee real UserInfo requests will succeed. Live flows still require a valid access token, proper endpoint invocation, and CORS handling for cross-origin browser calls.

If a deployment uses introspection or reduced-claim token variants, test with the corresponding tool/endpoint. Do not infer those outputs from a standard access token preview tab.

## 9. An evaluation matrix is worth more than one token snapshot

For the Billing scenario above:

| User | Requested scope | Expected Billing roles |
|---|---|---|
| `viewer-a` | `openid` | Read |
| `viewer-a` | `openid billing-review` | Does not gain approve |
| `reviewer-a` | `openid` | Read; no approve per example scope |
| `reviewer-a` | `openid billing-review` | Read and approve |
| `exporter-a` | `openid` | Read; no export |
| `unprivileged-a` | `openid billing-review` | Does not gain missing Billing roles |

Add dimensions when relevant:

- Users belonging to one or multiple groups.
- Directly assigned vs. inherited roles.
- Users belonging to multiple tenants.
- Empty, missing, or mistyped attributes.
- Composites containing permissions beyond what their names imply.
- Newly added scopes linked as default vs. optional.

Avoid meaningless permutations. Pick cases that distinguish one configuration hypothesis from another—especially paths that widen permissions unexpectedly.

## 10. Evaluating via Admin REST API

Some versions expose administrative resources to generate example access tokens in the form:

```http
GET /admin/realms/{realm}/clients/{client-internal-id}/evaluate-scopes/generate-example-access-token?userId={user-id}&scope=openid%20billing-review
Authorization: Bearer <admin-access-token>
```

Check the endpoint, parameters, and response format of your deployed version before automating. The path uses the internal client ID; user also requires the right identifier, not just display name.

This is an administrative evaluation operation, not an application token endpoint and not a way to obtain user permissions while bypassing login flows.

Automation tools should:

```text
identify exact realm and client
resolve test user
set scope per test case
fetch evaluation result
assert contract conditions
record masked results without sensitive data
```

Permissions to call evaluation APIs should also follow least privilege. Someone reading previews can inspect attributes of the chosen user; do not grant broad admin privileges just to pull sample payloads.

Never commit admin access tokens or real personal data into public snapshot repositories. Prefer synthetic test accounts and store only fields needed for evidence.

## 11. Comparing results semantically

Two payloads can differ in timestamps or session IDs yet satisfy the same contract. Conversely, they can share claim names while differing in data types and creating security bugs.

A comparison should check:

```text
required claims present
JSON types accurate
values or value sets within scope
roles under the right namespace
audience accurate
forbidden permissions/claims absent
```

For per-issuance fields such as `iat`, `exp`, `jti`, `sid`, or `nonce`, do not assert strict equality across two snapshots. This applies only to semantic snapshot comparison; real tokens must still undergo full expiration and protocol validation.

Role lists usually represent sets, so element ordering may not matter. Do not apply that rule to every array if an array's contract is ordered.

Example contract assertions in pseudocode:

```text
assert issuer matches environment
assert audience includes billing-api per contract
assert billing roles contain invoice.read
assert billing roles do not contain invoice.export
assert platform.tenant_ids is a list of strings
assert no tenant outside test set is granted
```

Do not coerce everything to strings for easier diffing. That hides bugs like booleans turning into strings or arrays turning into comma-separated strings.

## 12. What Evaluate does not fully simulate

### Login flows and MFA

Selecting a user in Evaluate does not prove the user can log in, passed MFA, cleared required actions, or satisfied authentication flow conditions.

A clean preview also does not prove code challenge, state, nonce, and callbacks are generated or validated properly in the real application.

### IdP context and live sessions

A mapper depending on linked IdP assertions, session notes, or runtime context may require an actual login before source data is populated.

Do not manually edit user attributes just to make the preview look right if the real source must come from an identity-brokering flow. Test the real data path.

### Consent

A preview is not proof that users saw and approved accurate consent text in the live flow. If the design requires consent, test that step independently.

### Service accounts and machine-to-machine flows

Previewing a regular user does not automatically represent client credentials. Service accounts have different roles and context; acquire tokens via the real machine-to-machine flow to verify.

### Client authentication and Client Policies

Token previews do not verify that the consumer's secret, private key, or certificate works. Policies enforced on protocol events also require live requests to prove enforcement.

### API authorization

Having the right roles in a payload does not prove the API reads the right claims, verifies audience, or filters tenants. That is a separate verification layer.

## 13. Connecting previews to real issued tokens

Once preview results look right:

1. Use the same realm, client, and user in the live flow.
2. Record the exact scopes the application actually sends, not just what you typed in Evaluate.
3. Complete authentication and protocol requirements.
4. Obtain a fresh token via the application's designed mechanism.
5. Compare contract claims against the preview.
6. Call the API for both allowed and expected-denied actions.

When adding an optional scope, do not test using a refresh of a prior grant and conclude the configuration failed. Grants tied to flows, sessions, and refresh requests follow their own rules; use an appropriate new authorization request to test newly added scope requests.

If preview and live token differ, inspect layer by layer:

```text
same client and issuer?
same requested scopes?
same user and role/attribute sources?
inspecting access token vs. ID token?
was the real token issued before the config change?
does a mapper depend on session or IdP context?
is a policy or extension running only in live flows?
```

In clustered setups, also consider config propagation timing, caches, and routing paths if outputs are inconsistent. Do not diagnose a sync failure from a single discrepancy without ruling out stale tokens or differing inputs.

## 14. Using Evaluate to review mapper/scope changes

Before modifying a shared scope, pick representative dependent clients and users. Save expected baselines, apply scoped edits, then re-evaluate with identical inputs.

Types of regressions to catch:

| Regression | Example |
|---|---|
| Missing required data | `tenant_ids` disappears from access token |
| Type change | List turns into string |
| Permission expansion | Export role appears unexpectedly |
| Data expansion | Entire organizational group tree emitted |
| Recipient expansion | Unintended audience added |
| Mapper collision | Claim overwritten by another source |

Do not test only the client requesting the change. A shared scope may be default on another app and optional on the app being edited.

Once deployed, continue verifying live flows and API behavior. A clean pre-deploy preview is part of the evidence, not certification of every control layer.

## 15. Symptom-based troubleshooting

| Symptom | First place to check |
|---|---|
| Mapper missing from effective list | Default/optional link, scope name, applicability conditions |
| Mapper present, claim absent | Data source, token type flags, runtime context |
| Claim in ID token but not access token | Mapper emission targets |
| Role in scope but not in token | User effective roles and role mapper |
| More roles than expected | Full Scope Allowed, default scopes, composites, hardcoded mappers |
| Scope name hidden yet mapper runs | Config controlling scope name inclusion in scope string |
| Preview works, live login fails | Flow, PKCE, callback, MFA, client authentication, policies |
| Live token valid, API rejects | Token verification, namespace, tenant, and business rules |
| API permits too much despite narrow preview | API logic, alternate token source, caches/out-of-contract permissions |

Changing one variable and re-evaluating identical inputs isolates root causes faster than enabling every scope or Full Scope Allowed. Broad settings may make tokens "have enough data" while masking underlying design flaws.

## 16. Completion evidence for an evaluation run

A concise report can record:

```text
realm and environment
evaluated client
test user and relevant permission sources
scope parameter values
configuration version/reference
expected claims and roles
prohibited claims and roles
preview result
live token and API results
remaining gaps if any
```

Storing full tokens or personal data in tickets is unnecessary. Record redacted outcomes and evidence references inside controlled systems.

Evaluate client scopes works best when used to test a specific hypothesis: which configs apply, which roles qualify, and which mappers emit data. Final conclusions must connect that expectation to real requests and how the API enforces permissions.
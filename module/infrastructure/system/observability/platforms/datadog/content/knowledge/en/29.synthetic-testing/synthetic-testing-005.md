# Managing variables, test accounts, and secrets

A Synthetic test suite using manually entered credentials across many places becomes hard to rotate and prone to failures that do not reflect application health. When multiple runs share tokens or test resources, they can also invalidate each other's sessions, read wrong data, or leave dirty state after failures.

This lesson belongs to the **Synthetic Testing** chapter and focuses on organizing variables, test identities, and secrets for Datadog Synthetic API, Multistep API, and Browser tests. The goal is to capture useful operational evidence, manage permissions and data lifecycles, and limit secrets appearing in configurations or results. Examples use fabricated names, accounts, endpoints, and values; this article does not read real secrets, create accounts, or alter external permissions or test configs.

## 1. Distinguish configuration, identity, and secrets

Not every variable is a secret, and not every secret has the same lifecycle. Start by classifying the data a test needs:

| Data group | Fabricated example | Characteristics to manage |
| --- | --- | --- |
| Target config | Base URL, API path, lab tenant | Must match environment and trusted origin |
| Identity | Test username, OAuth client ID | Shows who is calling; may be internal info |
| Long-lived credential | Password, client secret, private key | Needs dedicated usage permissions and rotation |
| Short-lived credential | Access token, session cookie, OTP | Has expiration and usage context |
| Runtime data | Resource ID, CSRF token, nonce | Must come from the exact run and step |
| Reference data | Synthetic SKU, expected state | Stable per test contract |

A resource ID may not be a credential yet still be sensitive if it identifies a real customer or object. Variable names and tags can also leak information, even when variable values are masked.

Datadog recommends dedicated accounts for Synthetic tests and supports storing secrets in global variables with obfuscation. See [Synthetic Monitoring Data Security](https://docs.datadoghq.com/data_security/synthetics/). Apply the same classification mindset to both inputs and data captured from responses.

## 2. Choose variable scope by usage need

Local variables serve a single test; global variables can be reused across test suites. Both offer value-obfuscation options as supported. See [Use Authentication in API and Multistep API Tests](https://docs.datadoghq.com/synthetics/guide/authentication-protocols/).

| Situation | Usually appropriate design | What to avoid |
| --- | --- | --- |
| Many tests share the lab base URL | Shared config with an owner | Changing URL causing whole suite to hit wrong env |
| One test has a dedicated fixture | Local variable | Making it global just because every field accepts variables |
| Many tests share an allowed client secret | Access-restricted global secret | Duplicating the value into each request |
| Token issued by auth step for one run | Chain extracted value | Sharing one mutable token across runs |
| ID just created in a test transaction | Output of create step | Using a leftover ID from a prior run |
| Label distinguishing execution attempts | Runtime value with clear lifecycle | Using same write data for every location |

Sharing configurations keeps changes consistent, but also widens the blast radius of a single edit. Variables serving only one test should not become a dependency for the entire team.

Do not declare two colliding sources with the same name and expect the runner to pick what the author intended. Name config inputs distinctly from runtime outputs, and verify values are used per contract without printing secrets out.

## 3. Look at the lifecycle rather than just storage

```mermaid
flowchart LR
    I[Provision test identity with owner] --> S[Store credential in approved place]
    S --> V[Reference via variable and proper permissions]
    V --> R[Execute test and capture runtime token or ID]
    R --> E[Evaluate results with sensitive data restricted]
    E --> O[Track expiration and changes]
    O --> C[Rotate or revoke]
    C --> S
```

This lifecycle spans multiple systems: the application grants permissions to the account; Datadog manages tests and variables; execution locations run requests; results provide investigation data. A control in Datadog does not automatically alter account permissions inside the application.

For instance, masking a password in the UI does not strip the account's permission to place orders. Deleting a variable does not necessarily revoke an active token on the backend. Pausing a test stops new runs per the applied state, but does not automatically delete business data it created.

Therefore, record separate owners for the account, secret, test, runtime data, and cleanup process. One team may hold multiple roles, but never leave them anonymous.

## 4. Name and describe variables so edits need no secret viewing

Example naming set for the catalog lab:

```text
LAB_CATALOG_BASE_URL
LAB_CATALOG_CLIENT_ID
LAB_CATALOG_CLIENT_SECRET
LAB_CATALOG_ACCESS_TOKEN
LAB_CATALOG_RUN_KEY
LAB_CATALOG_RESOURCE_ID
```

Uppercase names with underscores follow the global variable rules Datadog describes in [Synthetic Settings](https://docs.datadoghq.com/synthetics/platform/settings/). These are example conventions for this lesson, not variables Datadog creates automatically.

Descriptions should state purpose, owner, environment, referenced account, consuming test suite, and replacement procedure. Never put secret values, OTP seeds, tokenized URLs, or account recovery answers in descriptions.

A useful inventory entry can read:

```text
Variable name: LAB_CATALOG_CLIENT_SECRET
Purpose: Issue tokens for Synthetic API reading lab catalog
Owner: Catalog team
Credential reference: synthetic-catalog-lab / internal management version
Scope: lab env; confirmed auth endpoint and catalog API
Consumers: Permitted test list or test group
Rotation: Per organizational credential policy
Latest evidence: Verification run timestamp and applied version
```

"Credential reference" is metadata for locating the right management record, not part of the secret. On-call engineers should know whom to contact and what to verify without copying credentials into chat.

## 5. Lab example separating shared credentials from runtime tokens

Suppose the lab catalog API allows machine identity `synthetic-catalog-lab` to read a synthetic item. The test suite includes a chain that obtains a token and calls the read endpoint.

Data design:

- Base URL and client ID are lab configs, confirmed by an owner.
- Client secret is stored in a protected variable, used only at the trusted auth endpoint.
- Access token is extracted from the auth response for use within the current chain.
- Synthetic item ID or SKU is managed separately, containing no real customers.
- Run key links evidence across steps; its lifecycle is defined before combining with retries.

Do not use the same `LAB_CATALOG_ACCESS_TOKEN` variable as both a manually entered long-lived token and an extraction output. If auth fails while later steps still read an old token, the test can mask a failure in the authentication path.

If multiple tests need the same long-lived credential, consider a global variable within allowed scope. If a token is only needed for one chain, keep it scoped to that chain instead of creating a shared value that mutates constantly.

## 6. Intentionally create and reference global variables

In Synthetic Settings, a global variable has a name, description, and value or source per supported type. You can select **Hide and obfuscate variable value** to mask the value per feature behavior. When using it in a test, type `{{` and pick the appropriate variable. See [Global Variables](https://docs.datadoghq.com/synthetics/platform/settings/#global-variables).

Design workflow for a lab secret:

1. Identify which account owns the credential and which endpoints use it.
2. Choose a name containing no secret value, describing owner and consumers.
3. Enter the credential through an approved store and enable obfuscation before use.
4. Restrict access to the variable and edit permissions on related tests.
5. Reference it in the appropriate auth/header field instead of pasting values into every step.
6. Verify across a few lab runs, checking auth status and defined assertions.

This is a learner workflow guide, not changes already applied. In operations, coordinate with credential and account owners so an unauthorized value never enters live flows.

If multiple variables have similar names, verify environment and description before selecting. A well-formed string belonging to another tenant can cause confusing errors, or even call the right API under an unintended identity.

## 7. Local and extracted values also require protection

A variable existing inside a single test can still hold a secret. Access tokens, session cookies, or CSRF tokens extracted from responses must be classified by their effect and scope.

Datadog supports extracting earlier step responses into later steps in multistep tests; see [Multistep API Testing](https://docs.datadoghq.com/synthetics/multistep/). The API model includes a `secure` field to obfuscate extracted values; see [Create an API test](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/).

Logical mapping example, not a Datadog import payload:

```text
Source: Lab auth step JSON response
Parser: $.access_token
Output: LAB_CATALOG_ACCESS_TOKEN
Data level: Short-lived credential
Value masking: Enabled per supported config
Consumers: Steps calling catalog API in current chain
On extraction failure: Stop dependent steps, no fallback to old token
```

Extract only the needed field instead of the entire auth response. Assertions should verify the token has the required shape and authorized requests succeed, without comparing or printing the full credential value to prove extraction worked.

Runtime resource identifiers require the same scoping precision: this run's resource ID must never accidentally come from a longer-lived variable or an unfiltered shared list.

## 8. Inject variables into the right fields and destinations

The illustrative request below pulls a token from a variable and contains no real credentials:

```http
GET /synthetic/catalog/items/synthetic-item-001 HTTP/1.1
Authorization: Bearer {{ LAB_CATALOG_ACCESS_TOKEN }}
Accept: application/json
```

The full URL is built from the confirmed lab base URL. Client secrets belong only in the token issuance mechanism requiring them; access tokens are used at resource APIs per contract. Do not pass every available credential into every request to guess what turns a test green.

Check the format each field expects: a Bearer header expects the token, not the entire JSON response; a password field expects the secret value, not the literal variable name as text; URL/path/form/JSON each have distinct encoding rules.

Target URLs and redirects are also part of control. If a response returns a new path or host, verify trust boundaries before sending tokens to the next request. Do not send auth headers to an endpoint determined by untrusted data.

Secrets should not appear in query strings, test names, tags, step descriptions, or assertion messages. Fields meant for search and handover are not credential stores.

During investigation, use dummy credentials and lab endpoints to inspect variable rendering. Do not set up an external endpoint to capture real secrets just to check whether the runner substituted placeholders.

## 9. Three permission layers must be evaluated separately

| Layer | What it decides | Example question |
| --- | --- | --- |
| Permissions inside tested app | Which resources can the account read/write? | Can it only read the lab catalog? |
| Synthetic admin rights in Datadog | Who views/edits tests, variables, and results? | Who can change consumers of a global secret? |
| Execution environment rights | Where can workers/pipelines run and reach? | Does the runner have paths to auth/API? |

Credentials granting permissions to Datadog admin pipelines differ from application credentials a test uses to log in. Do not place platform admin credentials in a resource API's `Authorization` header unless that is the app's contract.

Similarly, credentials configuring a private location for workers are not test-account passwords. Keep storage locations, owners, and rotations for these credential groups separate in your inventory.

Variable obfuscation does not automatically restrict which endpoints a test editor can call. Anyone able to alter how a credential is used must fall within an approved trust scope; review URL, auth, and script edits per team process.

Do not grant application admin rights to a test just to bypass missing scopes. If a test account cannot perform the action being measured, determine the exact minimum permissions and lab data before adding privileges.

## 10. Test accounts must represent the right journey

Dedicated accounts make it easier to distinguish Synthetic traffic, handle lockouts/expirations, and revoke access without impacting personal accounts. Datadog also advises dedicated credentials and variables when browser tests require login; see [Monitor an Application That Requires Authentication](https://docs.datadoghq.com/synthetics/browser_tests/app-that-requires-login/).

Design the account around the goal:

```text
Illustrative account: synthetic-catalog-lab
Purpose: Read synthetic catalog data from lab
App permissions: Only required endpoints and fixtures
Owner: Catalog team
Data space: Lab namespace dedicated to Synthetic
Credentials: Provisioned, rotated, and revoked by owner
States to monitor: Expiration, lockout, permission changes, quotas
```

This is a fabricated design, not an existing account. Avoid employee accounts because departures, password changes, or authenticator swaps can break all tests on a lifecycle outside the service owner's control.

An account with broader privileges than target users can miss real authorization bugs. A machine token only protects a machine journey; do not use its results to conclude the login screen and all user permissions work.

Conversely, an under-privileged account fails accurately per policy while failing to answer the test's assigned question. Document permitted actions and expected statuses to distinguish test provisioning errors from application regressions.

## 11. Multiple locations must not contend over shared state

A shared account may face quotas, session limits, or logouts triggered by concurrent runs depending on the system. A shared fixture cart can be modified or cleared by a second location while the first is reading it.

Consider isolating along necessary boundaries:

- Credentials or accounts per environment and journey group.
- Fixtures per authorized test tenant/namespace.
- Dynamic resources per run key and in-run generated ID.
- Cleanup targeting the exact ID and ownership label of the attempt.

You do not necessarily need one account per test or per location; decide based on state, quotas, and the app's session model. Record the rationale so it can be adjusted as execution counts grow.

For write data, have a fallback sweep when tests are interrupted. Pausing a test alone does not delete leftover resources. Rotating a secret alone does not fix fixtures colliding across runs.

When testing collisions in the lab, use small run counts and synthetic data; compare resource IDs and run keys. Do not hammer a shared account with load to guess account-lockout thresholds.

## 12. MFA and passkeys are distinct authentication data types

A short-lived displayed OTP differs from the secret seed used to generate OTPs. Do not save a static OTP code and expect it to work on subsequent runs.

Datadog supports MFA variables for TOTP in browser tests; current docs specify the SHA-1 algorithm and matching secret/QR configuration. See [TOTP for MFA in Browser Tests](https://docs.datadoghq.com/synthetics/guide/browser-tests-totp/). Test account seeds and QR codes must be protected like long-lived credentials.

Passkeys are managed via Virtual Authenticator global variables within supported browser scopes; current docs specify Chrome and Edge. See [Use Passkeys in Browser Tests](https://docs.datadoghq.com/synthetics/guide/browser-tests-passkeys/).

These capabilities do not imply every SSO method, push MFA, or device policy is automatically simulated. Pick a test method approved by the identity owner with proper support.

Do not disable MFA on real user accounts for recording convenience. If the goal is solely machine-to-machine APIs, use an appropriate machine identity and note the scope limit; if the goal is MFA login, design a matching browser journey using a test account.

## 13. Results and artifacts are a separate data path

Obfuscation protects surfaces supported by the feature; do not treat it as a rule scrubbing all sensitive data in the application. Responses can contain PII, screens can show customer details, and assertions can dump entire objects into failure messages.

HTTP tests have a **Do not save response body** option, which docs note also affects JavaScript assertion error details. See [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/). Write strong assertions while avoiding storing full responses just to verify one required field.

Browser tests offer options to skip screenshots and to capture HTTP payloads. When capture is enabled, docs note only variables marked as secrets are redacted; other sensitive data may appear in results or HAR exports. See [Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

Disabling screenshots does not disable network payloads, URLs, assertion messages, or other captured data. Inspect each data source independently per test type and step capabilities.

Using synthetic data right inside the app reduces the burden of scrubbing results. If the lab needs a login screen, avoid accounts containing real people's inboxes, orders, or payment info.

When sharing failures, prefer permission-controlled result links and redacted fields. Do not assume HAR files or result screenshots can be posted to public channels merely because secret variables have obfuscation enabled.

## 14. Variable permissions and test permissions must align

Global variables have granular access control; docs distinguish Viewer and Editor roles, where Viewer is not merely permission to see the variable name. Restricting a variable also does not remove its name from tests already referencing it. See [Global Variable access control](https://docs.datadoghq.com/synthetics/platform/settings/#restrict-access).

Check permissions of the actual people or roles performing these tasks:

| Activity | Question to answer |
| --- | --- |
| Create/edit credential variable | Who can change values and metadata? |
| Reference variable in a test | Who can add it to a new consumer? |
| Edit request or script | Who can change the destination receiving the credential? |
| View results/artifacts | Who sees responses, screenshots, or HARs? |
| Trigger runs and adjust schedule | Who can increase how often the credential is used? |
| Administer app account | Who changes scopes, locks, or revokes credentials? |

These are permission-design questions, not an assertion that Datadog provides a bespoke custom role isolating every single row. Verify the real capabilities of RBAC and granular access control in use before promising a "use secret only, zero other permissions" model.

Obfuscation and access control solve two different problems. Do not grant broad permissions just because values appear masked; nor disable obfuscation just because few people view results.

Verify permissions using prepared lab accounts/roles, not by attempting to read a real secret from an unauthorized account. When permissions are insufficient, adjust through the owner and existing access-management processes.

## 15. Rotate credentials as a verifiable change

Rotation has two sides: the system issuing/validating the credential and the consumers using it. Updating only the variable in Datadog does not create a new credential in the app; changing only the password in the app breaks consumers still using the old value.

A designed workflow for the lab:

1. **Map dependencies.** Identify accounts, variables, tests, locations, and pipelines still using the current credential.
2. **Issue replacement.** The app owner creates a new credential with the same required scope. If dual credentials are supported, define the transition window explicitly.
3. **Update storage and consumers safely.** Maintain obfuscation and proper permissions, recording the management version rather than writing secrets into tickets.
4. **Verify with a new run.** Confirm auth and business assertions pass from critical locations/consumers, not merely that Save succeeded.
5. **Revoke the old version.** Execute in the authoritative system after transition criteria are met; check for missed consumers.
6. **Close the change.** Update inventory, verification timestamp, owner, and next rotation date per policy.

This is a recommended workflow, not a guarantee of atomic switching by Datadog. Workers, in-flight tests, already issued tokens, and propagation delays can create an overlap where two versions exist. Use runs started after the change and application evidence to confirm consumers switched to the new version.

If the system allows only one active password, owners must plan the update order and brief impact. Do not assume dual-secret overlap exists when the provider does not support it.

Revocation plans must not skip retiring the old credential just because tests turned green. Nor should you revert to an exposed credential to restore green status; pick an alternative permitted by the owner.

## 16. Short-lived tokens and test-derived variables require freshness tracking

Datadog allows creating global variables from test results; values update when the source test runs. See [Create From Test in Synthetic Settings](https://docs.datadoghq.com/synthetics/platform/settings/#global-variables).

If used for access tokens, every consumer depends on the source test's schedule, auth success, and update timing. This is an operational dependency, not merely a copy/paste shortcut.

You must specify:

- Which identity, audience, and scopes the token is issued for.
- Token lifetime and how long consumers may use it.
- What state consumers see when the source test fails or has not run, per verified behavior.
- When multiple locations/source tests update it, what keeps the token consistent with the needed session.
- How owners detect and handle stale or missing source data.

Do not assume a failed extraction always clears the old value or always keeps the old value; verify behavior in the lab and design consumers not to rely on unverified fallback tokens.

For chains needing a dedicated per-run token, fetching and using it within the same chain usually keeps relationships clearer. This still generates traffic to the auth server; balance quotas, schedules, and coverage needs.

For session-bound cookies or CSRF tokens, a new token does not automatically carry all related state. Mixing attempt A's token with attempt B's cookie can fail even when each value is individually valid in its own context.

## 17. Secret syncing and configuration as code

If the organization already uses a secret manager and sync workflows, clarify what the source of truth is, who can sync, and which version consumers use. Do not assume every secret manager is natively supported by Datadog Synthetic or shares one integration mechanism.

An organization-specific workflow may mint short-lived credentials or update variables via permitted APIs. It needs dedicated admin rights, error handling, version metadata, and verification capability, without printing secret-bearing payloads to pipeline logs.

Separate reviewable configuration—such as URLs, variable names, assertions, and schedules—from credential values where possible. In PRs, reviewers need to understand permissions and usage sites, not see real secrets.

If managing with Terraform, marking `sensitive` primarily hides display output and does not automatically remove values from state/plan. Ephemeral or write-only capabilities depend on Terraform and provider/resource support. See [HashiCorp's Manage Sensitive Data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Therefore, protect state, plans, CI artifacts, logs, and pipeline credentials alike. Do not treat a masked value in CLI output as proof no secrets exist in other artifacts.

This lesson does not supply sync scripts to run against real organizations. Before automating, owners must identify consumers, update permissions, and revocation steps for the exact assigned credential.

## 18. Diagnose errors without exposing values

| Symptom | Check first | Evidence needing no secrets |
| --- | --- | --- |
| Variable unselectable or reference unresolved | Name, scope, permissions, and config source | Variable name, type, env, runner error |
| Auth fails after rotation | Consumer still using old version or wrong auth method | Run timestamp, management version, app event |
| 401/403 in only one test group | Account, scope, audience, and endpoints of that group | Permission contract, redacted status and error code |
| Auth source test fails yet consumer stays green | Old/fallback token or consumer not measuring new auth | Dependencies and update timestamps per design |
| Account locked | Quotas, retries, location count, and app policy | Auth history and attempt counts per test account |
| Only private location fails | DNS, route, trust, worker/config rather than only secret | Location, worker version, and connection errors |
| Browser login fails while API passes | Two journeys use different auth mechanisms | First failing step and expected UI behavior |
| Resource does not belong to current run | Shared ID/fixture or wrong extraction | Run key and storable resource ID |

For auth errors, inspect the system's status and contract. Do not change expected status to accept 401, grant admin rights, or disable TLS validation just to clear a failure that needs understanding.

You can confirm which credential is used via auth outcomes, the test identity logged by the backend, version metadata, and a narrow action. There is no need to put passwords/tokens into assertions to match exact strings.

When reproducing formatting or interpolation bugs, substitute dummy values in an isolated lab test. If a dummy string with quotes or special characters breaks the request, fix serialization/escaping within supported config options; never log real secrets to hunt for the offending character.

## 19. When a secret is suspected of appearing in results

Distinguish a dummy placeholder, a variable name, and a live valid credential. If a real credential appears, follow organizational credential incident procedures with authorized owners; do not spread the value further while reporting.

Actions to coordinate include:

1. Scope the affected tests, variables, accounts, timeframe, and surfaces that may hold data.
2. Curb further sensitive result generation by updating or pausing relevant consumers per management rights.
3. Revoke/rotate the credential at the issuing authority and assess impact on consumers.
4. Handle access rights and stored/shared artifacts per product capabilities and data policy.
5. Fix the path leaking data into URLs, messages, responses, or captures before re-running.
6. Verify with lab data and record redacted evidence.

Removing a value from a current field does not prove it vanished from history, exports, CI artifacts, or notification systems. Check actual storage and sharing scope; never promise a config edit erases all old copies.

At the same time, a suspected secret exposure is no reason to blindly touch unrelated systems' secrets. Isolate the exact account and consumers for controlled remediation.

## 20. Track operations with metadata and relevant metrics

Inventory and operational signals should answer: which credentials expire soon, which tests depend on them, who owns them, where the latest rotation was verified, and which accounts are locked or hitting quotas.

Metadata example containing no credential values:

```text
Account reference: synthetic-catalog-lab
Owner: catalog
Managed credential version: catalog-lab-v2
Consumers: Lab catalog API test suite
Last validated run: Internal link per access permissions
Rotation state: Verified new consumer / transitioning / action needed
Expiry window: Per application credential schedule
```

Do not use part of a secret as a "memorable version." Avoid placing tokens, sensitive usernames, or per-run IDs in long-lived metric tags. Use stable dimensions such as env, service, test group, and auth type when needed for analysis.

A periodic login test can generate noticeable traffic when multiplied across locations, browsers, devices, and retries. Sharing a variable does not reduce auth calls; where tokens are acquired and run frequency determine request volume.

Track attempts, auth errors, and quotas alongside application state to separate test-design issues from issues impacting real users. Assign owners for fixtures and credentials rather than only monitor owners.

When retiring a test, verify it is no longer the variable update source for other consumers. Afterward, revoke unused accounts/credentials and sweep leftover test data per actual dependencies; never blindly delete a global variable serving multiple teams.

## 21. Lab practice using dummy values

This practice exercise is for learners to run in an authorized lab, not changes already made in this article. Never use personal or customer account credentials.

1. **Create a small catalog.** Pick a lab base URL, a synthetic fixture, and a simulated secret variable set to `NOT_A_REAL_SECRET`. Record owner, scope, and consumers.
2. **Separate local/global.** Put shared configs in the right scope and keep single-test data local. Do not create a global token mutating on every run if chains do not need to share it.
3. **Enable obfuscation as supported.** Reference the dummy variable in a prepared lab endpoint field to check formatting. Verify how display masking behaves without using real secrets.
4. **Verify extraction.** Have a lab endpoint return a dummy token and extract the exact field into a protected output. When the source lacks data, verify dependent steps do not fall back to stale values.
5. **Inspect result data.** Separately examine URLs, assertion messages, responses, screenshots, and payload captures applicable to the test type. Use dummy markers to spot surfaces that may store data; do not turn on captures on live real apps just to learn.
6. **Simulate rotation.** Switch between two dummy versions in the lab consumer, run a few executions, and record the run starting after the change. Identify where authoritative revocation would occur if this were a real credential.
7. **Check permissions with lab roles.** Verify variable, test, and result permissions per owner-prepared setups. Document what is permitted and denied rather than assuming role names.
8. **Tear down the test.** Pause unused consumers, remove dummy data, and update inventory. Do not delete shared variables without checking dependencies.

If practicing real login accounts in the lab, use dedicated accounts with synthetic fixtures and narrow pre-granted permissions. Only exercise TOTP/passkeys when the lab supports those methods and the identity owner prepared them; never enter personal QR codes or recovery codes.

Pass criteria include properly classifying data, choosing sensible variable scopes, verifying masked display across inspected surfaces, and accurately explaining rotation/revocation lifecycles. Clearly distinguish newly designed portions from actually executed portions.

## 22. Handover template for variables and test accounts

```text
Purpose:
  Service/env and protected journey:
  Test or consumer group:

Identity:
  Account reference and app owner:
  Permissions, tenant/namespace, and allowed synthetic data:
  Session limits, quotas, MFA, or auth method:

Variable:
  Name, type, local/global/extracted, and source:
  Data level, obfuscation, and access permissions:
  Allowed target origins/request fields:
  Runtime output, TTL, and behavior when source is missing:

Lifecycle:
  Source of truth and credential owner:
  Managed credential version, containing no secret value:
  Rotation, new-run evidence, and old-version revocation:
  Dependencies when pausing, editing, or retiring tests:

Result data:
  Responses, screenshots, payloads, and artifacts to restrict:
  Surfaces verified with dummy markers:
  Permissions to view, export, and share results:

Operations:
  Auth errors to track and investigation direction:
  Owner handling account lockouts, expirations, and leftover fixtures:
  Practiced parts and parts still needing verification:
```

Good variable and account management keeps tests faithful to the right identity, data, and observation goals across changes. Operators can fix dependencies or verify rotations using metadata and meaningful results while keeping credentials within defined usage boundaries. When expanding test suites, review account lifecycles, permissions, and result data alongside schedules and coverage.

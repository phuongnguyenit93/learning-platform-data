# Auditing Experimental, Preview, and Deprecated Features

## Objectives and Scope

A Keycloak system may run smoothly today while quietly depending on a preview feature, an older feature version, or a deprecated option. Risks often surface only during an upgrade: old names are no longer recognized, default behaviors shift, data lacks a clean migration path, or clients still call a disabled capability.

Auditing these states answers three questions: **what does the system currently rely on, what does the target release still guarantee, and how must we transition before upgrading?** The output must be an evidence-backed inventory of dependencies and actions, rather than a list of flags that merely looks tidy.

After this lesson, you will be able to:

- Distinguish feature maturity levels, deprecation status, and enabled/disabled state.
- Locate features enabled explicitly, enabled by default, or baked into build artifacts.
- Cross-reference status against exact source and target releases.
- Spot risks of unversioned feature names and enabling the entire `preview` group.
- Plan retaining, replacing, or removing a dependency with verification criteria.
- Assess impacts on authentication, authorization, sessions, multi-tenancy, and recovery.

This content belongs to the **Backup and Upgrades** chapter and applies to Keycloak as a centralized identity platform with realms, clients, users, roles, groups, OIDC/SAML, MFA, and federation. Examples address general identity management and operations, independent of application languages/frameworks.

## 1. Four Dimensions to Separate

### 1.1. One Label Does Not Describe the Entire Risk

When inventorying a capability, record separately:

| Dimension | Question | Example Answers |
|---|---|---|
| Maturity level | At what level is this capability described in the examined release? | Experimental, preview, supported |
| Lifecycle | Is this version/usage maintained or being phased out? | Maintained, deprecated, removed |
| Effective state | Does the server actually activate this capability? | Explicitly enabled, enabled by default, disabled |
| Actual usage | Who actually depends on it? | Tenant, client, flow, automation, or unused |

A supported feature may be disabled. A deprecated version may still be in active use. An enabled flag might currently have zero clients using it, yet still belongs to configuration needing evaluation.

Notably, "saw no traffic today" does not prove zero dependency: the feature might trigger only during account recovery, scheduled syncs, or failover scenarios.

### 1.2. Status Scope Must Also Be Clear

A label can apply to:

- An entire major capability.
- One version of a feature, while another version holds a different level.
- A specific API, option, deployment mode, or integration component.
- One particular usage pattern of a feature.

Thus, statements like "token exchange is supported" or "that authorization mechanism is deprecated" are insufficient without specifying exact names, versions, and scope. Do not merge similarly named components under a single compatibility assumption.

Also, do not assume every deprecation has a toggleable feature flag. A legacy config option, endpoint, or protocol mode may be announced in migration notes rather than the feature flag catalog.

## 2. Understanding Status Meanings

### 2.1. Experimental, Preview, and Supported

Upstream release policy describes experimental features as meant for evaluation and potentially incomplete; preview features are functionally complete yet not production-ready and carry no seamless upgrade guarantees; supported features carry compatibility/migration guarantees per project policy. See [Keycloak Releases: Feature Lifecycle](https://github.com/keycloak/keycloak/blob/main/RELEASES.md#feature-lifecycle).

For risk governance, ask the following questions:

| Status | What Must Be Clarified Before Depending on It |
|---|---|
| Experimental | Evaluation goal, test environment, disposable data, and how to conclude the trial |
| Preview | Published limitations, impact across releases, support terms, and data migration ability |
| Supported | Supported scope, deployment conditions, and changes across the upgrade span |

This is not a security quality score. A `supported` label does not prove an organization's configuration is secure; an `experimental` label does not inherently describe a specific vulnerability. Every case still requires evaluating trust boundaries, configuration, and appropriate tests.

Feature development docs note experimental features may change without compatibility commitments or migration support. That explains why experimental data should not silently become an essential production identity source. See [Developing Features for Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/features.md#experimental).

### 2.2. Preview Is Not a Guarantee of Stability in the Next Release

When a preview feature is used to trial business logic, teams must accept potential breaking changes and prepare a fallback. Never schedule production commitments solely on the assumption that "it will probably become supported next release."

Operational docs on [Enabling and disabling features](https://www.keycloak.org/server/features) note preview features are disabled by default and not recommended for production. If an organization uses a distribution with different policies, cross-check that exact product and release; an internal exception never alters vendor-published support status.

A trial can succeed functionally yet still be unqualified as a long-term dependency. You must know who handles remediation if the upgrade path does not preserve old data or behavior.

### 2.3. Deprecated Means Action Planning Is Required

Deprecated signals that a capability or usage is heading toward removal. Identify the replacement path and milestones published in release notes/migration guides.

Do not interpret `deprecated` as "already gone today." Yet do not interpret "still runs" as "safe to keep forever." If docs list no specific removal version, mark "removal milestone unverified," continue tracking, and set an internal target deadline.

This status normally creates engineering work: updating configs, upgrading clients, altering flows, migrating permissions, or rebuilding a component. Assign an owner and completion criteria.

### 2.4. Removed Is a Technical Blocker to Resolve

If the target removes something the system relies on, you cannot merely copy old configuration over and ignore warnings. You need a replacement path, dependency removal, or a revised upgrade plan.

Distinguish a renamed identifier from removed functionality. A new name does not automatically accept old values, data, or permissions identically.

## 3. Cross-Referencing Status by Release

### 3.1. Do Not Use a Static List for All Time

A feature can change status across releases. Feature names, default versions, and usage conditions can also shift. [Keycloak Release Notes](https://www.keycloak.org/docs/latest/release_notes/index.html) document changes such as promoted support levels or newly introduced versions.

When planning an upgrade from S to T, build a two-column status table. Also read changes across the S–T span so you do not miss renames, migrations, or removals in intermediate releases.

```text
Capability and technical name:
Feature version if applicable:
Source release S and status at S:
Target release T and status at T:
Default state on each side:
Supported enable/disable syntax on each side:
Related migration notes:
Doc source, doc version, and verification date:
```

### 3.2. Distinguish Release Docs from Development Docs

Pages under `latest` or the `main` branch can update later. Development guides explain lifecycle intent, whereas deployment decisions must rest on operational and migration docs for the exact release.

If wording on support levels differs across sources, never pick the most convenient phrasing to justify a plan. Check product scope, release, target audience, and applicable support channels. When unresolved, note the ambiguity and adopt the more conservative scope in operations until verified.

A screenshot of a feature table is insufficient if it no longer shows which release that table belonged to.

## 4. Inventorying from Effective Config to Actual Usage

### 4.1. Check Both Build and Deployment Sources

Features can be selected during an optimized build, via CLI flags, or via deployment-injected configs. Inspecting only an environment variable on a running pod can miss choices baked into the artifact.

Inventory the sources your organization actually uses:

- Build pipelines, Containerfiles, and build arguments.
- Code-managed server configuration.
- Environment variables and CLI args injected by deployment/entrypoints.
- Helm values, Operator resources, or equivalent deployment tooling.
- Per-environment, per-tenant, or incident-response overrides.
- Running artifacts and metadata tracing back to build config.

[Configuring Keycloak](https://www.keycloak.org/server/configuration) distinguishes build options from runtime configuration and defines precedence order. When an option appears in multiple places, determine its effective value; seeing a line in a file does not prove the server uses it.

In the inventory, record references to secrets where needed. Never dump all environment variables, tokens, or keys into a report just to locate feature flags.

### 4.2. Capture Defaults and Explicitly Disabled Items Too

Not declaring `features` does not mean the server has no active features. Obtain the release's default set and combine it with explicit enable/disable settings.

Disabled items are also worth recording: the organization may have intentionally reduced attack surface or avoided a behavior. Losing a disable flag during an upgrade can alter operational design unintentionally.

Example inventory:

| Capability | Config Source | Verified Effective State | Dependent Usage | Owner |
|---|---|---|---|---|
| F1 legacy version | Build revision B | Enabled | Client admin automation | IAM team |
| F2 preview | Deployment env var | Enabled in test env | Protocol trial project | Integration team |
| F3 default | Release docs and artifact | Active | Representative login flow | Platform team |
| F4 disabled | Deployment config | Inactive | No approved dependency | Security team |

F1–F4 are hypothetical symbols. Never treat this example table as a real feature catalog for any release.

### 4.3. From "Enabled" to "In Use"

Look for evidence in realm/client configs, authentication flows, permission policies, automation, integration docs, and permitted traffic/logs. Combine multiple sources since each has blind spots.

Also identify infrequent flows:

| Infrequent Flow | Why Easily Missed |
|---|---|
| MFA enrollment or recovery | Regular users already hold credentials |
| First broker login | Occurs only upon initial account linking |
| New client provisioning | Automation does not run continuously |
| Offline access | Usage cycle may exceed observation window |
| Delegated admin actions | Used only by specific tenants or admins |
| Failover and recovery | Stable environments rarely trigger it |

If a dependency's owner cannot be confirmed, mark it undetermined. Disabling it immediately "to see who complains" is not an acceptable discovery method for an identity platform.

## 5. Checking Feature Flags and Feature Versions

### 5.1. Verify Syntax Against the Exact Binary/Release

Feature docs describe selection via `--features`, `--features-disabled`, and—on supported releases—individual `--feature-<name>` options. Never place the same feature in both enable and disable lists. See [Enabling and disabling features](https://www.keycloak.org/server/features).

The patterns below illustrate syntax only; `<...>` placeholders must be replaced with real names/versions in your release:

```text
bin/kc.sh build --features="<feature>:<version>"
bin/kc.sh build --features-disabled="<feature>"
```

On Windows, use the corresponding script and shell quoting rules. Confirm option names in your release's help/docs before turning examples into deployment steps.

An unrecognized feature name is a signal to read release changes—not a reason to tweak the option name blindly until the process starts.

### 5.2. Unversioned Names May Resolve Differently After Upgrade

For multi-versioned features, a version-suffixed name requires that exact version in the runtime. An unversioned name may resolve to a different version per the release's precedence rules. See [Versioning](https://www.keycloak.org/server/features#_versioning).

Implications to check:

- The same config string can yield a different effective feature version when the binary changes.
- Pinning a version states intent clearly, yet cannot preserve a version that was removed.
- Keeping an old version pinned can prolong deprecated dependencies.
- Switching to a new version requires reviewing data, permissions, and integrations—not just editing a suffix.

No blanket rule like "always omit version to auto-upgrade" or "pin old versions forever" fits every case. Decide based on compatibility contracts and verified transition plans.

### 5.3. The `preview` Group Can Expand Scope

The `--features="preview"` option is documented as enabling all preview features. For an identity platform, you must know the exact set of capabilities that group pulls into the artifact on the release in question.

If you only need to evaluate one capability, enabling it specifically per docs keeps scope clearer. When upgrading releases, re-verify the effective set instead of assuming the unchanged string `preview` implies an unchanged feature set.

Never treat this group as a fixed, organization-owned list. If replacing the group with explicit selections, verify which features are truly needed and their interdependencies.

### 5.4. Build-Time Features Require Matching Artifacts

With optimized images, build options are persisted in the artifact; changing a runtime environment variable is not a general way to alter a built artifact. Config docs explain rebuilding when changing build options, and [Running Keycloak in a container](https://www.keycloak.org/server/containers) guides putting the build step into image creation.

A feature change plan must specify the new artifact, config revision, and how effective state is verified. Never build one image and supply conflicting runtime configs assuming different feature sets coexist inside that same artifact.

If a feature change affects whether old and new nodes can coexist, you must also verify the update strategy; never assume rolling updates work just because the server version stays unchanged.

## 6. Mapping Status Transitions

### 6.1. Look Beyond Just Three Keywords

Scenarios to evaluate include:

| Source to Target | Mandatory Questions |
|---|---|
| Experimental → experimental/preview | Did trial APIs, data, or configs change? |
| Preview → supported | Do names, versions, defaults, or data require conversion? |
| Old supported version → deprecated | What replacement exists and what still depends on the old version? |
| Deprecated → removed | Have all dependencies been dropped or migrated before target? |
| Old name → new name | Is this a rename, partial replacement, or different mechanism? |
| Disabled by default → enabled by default | Does the newly exposed surface fit deployment intent? |
| Configured enabled → configured disabled | How do existing clients/flows/data react? |

This is a question matrix, not an assertion that every transition happens or provides automated tooling.

### 6.2. Preview Becoming Supported Does Not Prove Old Data Migrated

Product maturity and migrating a specific deployment are two different tasks. The supported version may use a different name, representation, or version. Locate applicable guidance for existing data and configuration.

Clarify:

```text
Can existing data be read or is migration required?
Is migration automatic or are manual steps needed?
Can both modes coexist simultaneously?
Do permissions, trust relationships, and endpoints change?
Which clients must update before/after the server?
Will new data remain usable if rolling back?
```

Without confirmed migration guidance, never bridge two sides by assuming "same function probably means compatible."

### 6.3. Deprecated Requires a Deprecation Exit Plan

A concrete plan specifies:

1. Capability/version/usage to retire.
2. Owner of each dependent client, tenant, or flow.
3. Replacement mechanism and functional coverage.
4. Ordering across configuration, data, and application changes.
5. Positive tests, negative tests, and observability signals.
6. Exit criteria and review deadline.

When a new version arrives, never assume changing a flag name finishes the job. Especially for admin authorization, old and new permission models must be reconciled through concrete operations.

## 7. Disabling a Feature Does Not Wipe Data or Revoke All Access

### 7.1. Separate Server Config from Realm/Client State

A server feature provides capability at the deployment level. Realms/clients/flows may hold configurations using that capability. When disabled, stale references may require cleanup per guidance rather than vanishing cleanly.

Never assume turning off a flag will:

- Delete all legacy data or related configs.
- Migrate policies to the replacement mechanism.
- Remove granted roles/grants across external systems.
- Revoke tokens verified independently by APIs.
- Halt all tasks in external systems.

These outcomes must be evaluated and tested individually per actual mechanism.

### 7.2. Test Both Old and New Flows

Suppose you turn off a legacy token-issuance mechanism. Determine which endpoints/clients still call it, how long previously issued tokens remain accepted by consumers, whether refresh/offline grants are affected, and whether the new mechanism enforces equivalent or stricter permissions.

Another example: switching admin authorization mechanisms. Testing a successful realm read is not enough. Test creating/updating objects within permitted scope, rejecting operations outside scope, and checking behavior in another tenant.

If a permission test fails, granting global permissions to make the job pass hides migration mismatches. Explain which permissions are truly required before adjusting them.

### 7.3. Feature Status Does Not Replace Access Control

Enabling a capability does not mean every client should use it. Disabling a capability also does not replace authorization design across the rest of the system.

For each critical dependency, record who may call it, which conditions must hold, which resources/tenants are restricted, and evidence of invalid-access rejection. That ties lifecycle checks directly to real security behavior.

## 8. Verifying in a Suitable Environment

### 8.1. Prepare a Comparable Baseline

Before changing features, record effective state and test results at the source. Then deploy the exact target artifact/configuration in an isolated environment.

When using production data for rehearsal, protect credentials, personal data, and trust relationships. Restrict egress and flows that could send emails or write to live directories. A functional test can still trigger external side effects if only UI access is isolated.

Never make an untested feature change directly in production to see which tenant complains.

### 8.2. Verification Matrix by Impact Area

| Area | Tests Needed if Relevant |
|---|---|
| Login | Local login, broker login, first login, and custom flows |
| MFA | Enrollment, challenge, recovery, mandatory policy conditions |
| OIDC | Authorization, token/refresh, scopes, audience, claims, and logout |
| SAML | Login/logout, metadata, signatures/trust, and identity mapping |
| Authorization | Roles/groups, admin policies, forbidden ops, and tenant isolation |
| Provisioning | Create, update, and delete via required APIs/automation |
| Sessions | Pre/post sessions, refresh, offline access, and node failover |
| Operations | Startup, warnings, health, audit, and topology failover |
| Data | Pre-migration objects and post-migration created objects |
| Recovery | Behavior after restore with matching artifact/feature set |

You do not need to run every row for an unrelated feature. Justify selected scope from your dependency inventory, then execute all impacted cases.

### 8.3. Warnings Are Evidence Requiring Triage

Logs may reveal active preview usage, deprecated configs, or invalid names. However, no warnings does not prove zero dependency: warnings may emit only at build time, only on rare runtime paths, or outside current log collection.

When encountering a warning, log its source, release, component, action, and closure condition. Never filter out messages just to make dashboards look clean before understanding their meaning.

Never include access tokens, OTPs, client secrets, or keys in verification reports. Store references and redacted results suited to analysis needs.

## 9. Backup and Recovery When Changing Features

### 9.1. Keep Software, Configuration, and Data Compatible

The [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html) notes limitations reverting schemas post-upgrade and requires proper backup prep. This equally matters when new features create or alter data state.

The recovery set must define:

- Release and artifact with the built feature set.
- Effective configuration, providers/themes, and external dependencies.
- Pre-change data point and verified restore procedure.
- Keys/secrets/trust relationships needed or requiring reissuance.
- Data and security decisions occurring after the backup point.

Simply flipping a flag back is not a universal rollback for migrated data. Keeping only the old image is also insufficient if the database or external state changed.

### 9.2. Assess What Might Be Resurrected

Restoring an older point can revert revoked permissions, disabled accounts, or updated trust configs if captured in the restored dataset. Reconcile sensitive changes before reopening service.

If testing issued credentials or tokens externally, deleting the test environment does not revoke them at relying parties. Test teardown must account for lifetimes, revocation/rotation, and permissions across connected systems.

### 9.3. Feature Changes Can Impact Update Strategy

Cluster nodes require compatible configurations during rollout. Use release docs and compatibility tools to assess rolling vs. recreate when changing feature sets—never look only at server version numbers.

If mixed configs are unsupported, transition using a supported strategy. Never treat a production tenant as a canary by routing their requests to an incompatible node inside the same cluster.

## 10. Decisions for Each Dependency

### 10.1. Four Actionable Outcomes

| Decision | Conditions for a Valid Decision |
|---|---|
| Keep within accepted scope | Rationale, verification status, owner, and review date |
| Replace / change version | Transition path, artifacts, ordering, and tests |
| Remove | Proven zero remaining dependencies and leftover state cleaned |
| Pause related upgrade | Open mandatory blocker, assigned owner, and reopen criteria |

Not every deprecation is an equal-severity emergency. Prioritize by removal timeline, identity scope, migration path, exposure, and outage impact. Yet every retained item requires an owned decision.

### 10.2. Feature Record Template

This is a team management template, not a Keycloak configuration schema:

```yaml
capabilityId: example-auth-capability
identity:
  technicalName: "<exact-name>"
  featureVersion: "<version-or-not-applicable>"
source:
  keycloakRelease: "<source-release>"
  documentedStatus: "<verified-status>"
  effectiveStateEvidenceRef: "<artifact-and-config>"
target:
  keycloakRelease: "<target-release>"
  documentedStatus: "<target-status>"
  migrationNotesRef: "<relevant-doc-section>"
usage:
  dependentClientsRef: "<client-tenant-flow-inventory>"
  ownerRef: "<owner>"
decision:
  action: "<keep-replace-remove-or-pending>"
  replacementRef: "<replacement-mechanism-if-any>"
  deadlineOrReviewRef: "<milestone>"
validation:
  positiveAndNegativeTestsRef: "<verification-report>"
  recoveryEvidenceRef: "<recovery-plan-and-results>"
  unresolvedItemsRef: "<open-unknowns>"
```

Avoid writing "unused" simply because no requests turned up. Document the evidence surveyed and observation window so readers understand conclusion limits.

## 11. Pre-Upgrade Transition Example

An organization runs three realms for three tenants. The build pipeline enables the `preview` group from an earlier experiment. Tenant A uses a capability F for automation; Tenant B does not use F yet has a custom MFA flow; Tenant C has not been surveyed. The target release provides a new supported mechanism F while deprecating the old usage.

F is a hypothetical symbol. The scenario does not assume the new F can automatically read old F's data.

Handling procedure:

1. Identify source release/digest and feature set; list what `preview` enabled in that exact release.
2. Cross-reference the target's effective set rather than comparing config strings alone.
3. Inventory F usage across all three tenants, including provisioning and rare admin actions.
4. Locate migration guidance from old F to new F; identify data, permissions, and automation needing updates.
5. Build the target artifact with deliberate feature choices, retaining config revisions and recovery plans.
6. Rehearse existing data, create new objects, and test allowed/forbidden permissions per tenant.
7. Test Tenant B's MFA to catch indirect effects from other features changing in the build.
8. Close Tenant C's survey before declaring the whole system ready.
9. After transition, prove zero remaining dependence on old F and update inventories/runbooks.

A good result is not merely clearing deprecation warnings. It proves business functionality remains accurate, permissions stay properly scoped, and legacy settings are no longer a hidden crutch.

## 12. Applied Exercise

You receive an upgrade record stating:

- There is no `KC_FEATURES` on the pod, so no optional features are used.
- A former preview feature is now supported, so we just drop the old flag.
- A deprecated option still works, so it can be ignored across all upcoming upgrades.
- Turning off a feature already revoked all tokens and wiped trial data.
- Test builds use `preview`; production will use a different image yet keep the same verification results.
- One realm logged in fine, so all tenants are ready.

**Task:** Rewrite each conclusion into an evidence-based verification step.

**Analysis Guide:**

1. Inspect built artifacts, defaults, and all effective config sources—not just pod environment variables.
2. Check names/versions, migration notes, and data formats of both mechanisms; test both old and new clients.
3. Locate removal/replacement notices, assign an owner and remediation deadline; never invent unannounced timelines.
4. Assess leftover data, grants/tokens, relying parties, and external systems separately.
5. Test with the exact planned artifact/config or re-scope verification for differences.
6. Test different tenants/flows per inventory alongside negative access-denial cases.

A solid lifecycle audit links **release-published status**, **effective configuration**, **usage dependencies**, and **transition evidence**. When these four pieces are clear, experimental/preview features stay bounded within controlled trials, and deprecations become planned engineering work before blocking an essential upgrade.

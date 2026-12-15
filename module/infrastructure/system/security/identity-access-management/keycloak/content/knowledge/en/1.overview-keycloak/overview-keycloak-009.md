# Choosing a Version and Reading Supported Feature Status

## 1. Version Is Part of Security Configuration

Saying "the system uses Keycloak" is not enough to reproduce an environment or evaluate a feature. You must know the server version, the deployed build artifact, enabled features, and related integration components.

A tutorial may be accurate for the version at its publication time yet no longer match the current environment. Option names, default behaviors, admin UI layouts, and feature statuses can all change. The goal when choosing a version is to establish a platform that meets requirements, is verifiable, and has an update plan.

This lesson uses a documentation-reading process rather than declaring a permanent "best" version. Release information must be re-verified at the time of deployment decisions.

## 2. Distinguishing Types of Versions

| Type | What to record | Common misconception |
|---|---|---|
| Keycloak server version | Release version number and specific artifact | Every build within the same major line behaves identically |
| Feature version | Feature name and version if versioned | `v2` of a feature means Keycloak server version 2 |
| Application-side integration library | Version of OIDC/SAML library, adapter, or client | All libraries must carry the same version number as the server |
| Operator or deployment tool | Version and corresponding compatibility conditions | Swapping the server image completes upgrading the whole system |
| Extensions or themes | Build and verified target platform | A theme working on an old release is automatically compatible with a new one |

The [Keycloak Downloads page](https://www.keycloak.org/downloads) distinguishes the server from other components, some of which have independent release schedules. Therefore, check compatibility details for each component rather than matching version numbers by intuition.

For example, a deployment sheet might record:

```text
Server release: approved version
Server artifact: image identified by verified digest
Feature configuration: enable/disable list and feature versions if applicable
Client integration: library name, version, and consuming application
Extensions/themes: build verified against the target server
Database/platform: version and configuration within verified scope
```

This is a configuration management template; descriptive placeholders must be replaced with real values before deployment.

## 3. Reading the Right Documentation Sources

Official sources serve different purposes:

| Source | Used to answer |
|---|---|
| [Downloads](https://www.keycloak.org/downloads) | Which artifacts and download channels are currently published? |
| [Release Notes](https://www.keycloak.org/docs/latest/release_notes/index.html) | What capabilities did the release add or change? |
| [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html) | What changes and required steps exist when moving from the current base to the target? |
| [Enabling and disabling features](https://www.keycloak.org/server/features) | What is a feature's status, default state, and configuration syntax? |
| [Server guides](https://www.keycloak.org/guides) | Which configuration conditions does the deployment environment require? |

URLs containing `latest` can point to newer content once the project publishes the next release. When checking a specific environment, select the exact version in the documentation version selector if available and record which version you checked. Do not read current docs and assume every option in them exists on an older server.

A practical reading order is: confirm the running version, pick the target version, read release notes, and then read the upgrading guide for relevant changes between those two milestones. When encountering a new feature, continue checking that feature's own status and conditions.

An announcement introducing a feature is not proof that the feature is supported in every distribution or configuration.

## 4. Feature Statuses You Must Understand

According to [Keycloak's feature guide](https://www.keycloak.org/server/features), features can be supported, preview, and deprecated; version selection mechanisms also reference experimental. Interpreting these during planning:

| Label | How to read it |
|---|---|
| Supported | Categorized as supported by the project in the release under review; still verify conditions and limits |
| Preview | May change or be removed; not recommended for production |
| Experimental | Experimental capability; consult dedicated guidance and limits before depending on it |
| Deprecated | Scheduled for removal; requires a transition plan |
| Removed | No longer present in the target release per change notes |

**Support status differs from enabled/disabled state.** A supported feature may be disabled by default; being able to enable a feature does not make it supported. These are two separate attributes to record.

The word "supported" in community documentation also does not create a commercial support contract for an organization. If using a vendor-provided distribution or service, check that vendor's own support policy and scope.

### Example: Reading a Requirement

A product team wants to use capability X. Three hypothetical scenarios:

- X exists on the running server but is still preview: document the limits clearly before making it a dependency of a critical function.
- X is supported on the target server but disabled by default: configure enabling it and test actual behavior.
- X is deprecated on the current server and removed on the target server: the upgrade must include an alternative plan, not just swapping the image.

The symbol X in this example is an illustrative placeholder and does not assert the status of any real feature.

## 5. Feature Versions and Default Selection Behavior

Keycloak allows certain features to have versioned names. According to [the feature documentation](https://www.keycloak.org/server/features), specifying `feature:v1` requests that version while the runtime still provides it; using an unversioned name can lead to a different selection after upgrading the server.

Conceptual example:

```text
Unpinned name: example-feature
Pinned name:   example-feature:v1
```

`example-feature` is a placeholder, not a literal name to run. The two forms have different intents: one lets the runtime choose a version per its rules, while the other specifies the exact version desired.

Pinning a feature does not keep an old capability alive forever. If that version is removed in the target server, a migration must be performed. Consequently, upgrade records must compare feature names alongside their versions and statuses.

An actual syntax example published in the documentation is:

```bash
bin/kc.sh build --features="docker:v1"
```

On Windows distributions, use the corresponding `bin\kc.bat` program. Only apply this example when your chosen server has this feature and syntax; the goal here is understanding how versioned names are expressed. For pre-built images or optimized build pipelines, place feature options in the appropriate build phase per your deployed version's guide.

Do not take a feature list from an old blog post while ignoring changes in the target server. Configuration should also avoid enabling a batch of capabilities that serve no identified requirement.

## 6. Choosing a Version for a New System

### Step 1: Define Real Requirements

List protocols, user stores, identity providers, MFA, tenant models, and availability requirements. Each requirement should be concrete enough to write a test case.

For example, "support enterprise login" is too broad. A clearer requirement is: "partner users log in via an identified SAML identity provider, map to the right account, and never cross tenant boundaries."

### Step 2: Define the Deployable Scope

Distinguish official releases from nightlies, custom builds, or modified artifacts. The [Downloads page](https://www.keycloak.org/downloads) provides separate links for archived releases and nightlies; the two sources should not be treated as the same baseline for deployment management.

For production, organizations must choose artifacts with clear provenance and verification workflows. A higher version number does not automatically satisfy the system's integration conditions.

### Step 3: Cross-Check Mandatory Features

For each capability, record the verified target version, status, default enabled/disabled state, integration prerequisites, and fallback if unmet. If an essential requirement only exists in experimental form, that is an architectural decision to resolve before committing to timelines.

### Step 4: Inspect the Entire Component Set

The server is only one piece. Check protocol libraries, proxy configuration, database, deployment platform, themes, and extensions actually in use. Do not extrapolate a capability specific to one framework as a universal assumption for every application.

### Step 5: Verify and Record the Baseline

Run representative flows, store configuration, and identify artifacts. The baseline must enable someone else to reproduce the environment without guessing versions or feature states.

## 7. Choosing a Target Version for Upgrades

Unlike a new system, an existing system must preserve data and active integration contracts. The [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html) lists migration changes, breaking changes, deprecations, and removals across releases. Review changes spanning the entire upgrade range, not only the feature highlights of the final version.

A study workflow might include:

1. Record the source version, feature configuration, and current dependencies.
2. Read changes affecting the protocols, configurations, sessions, data, and UIs in use.
3. Prepare a test environment with suitably protected representative data.
4. Apply the upgrade per the guide and note data transformations.
5. Verify critical business and identity flows.
6. Rehearse recovery according to the designed plan.
7. Lock in the artifact, rollout schedule, and stop/go criteria.

Do not assume rollback means simply switching back to the old image. Keycloak's upgrading guide states that reverting database changes is unsupported; when returning to an older baseline is necessary, you must restore the installation and database from an appropriate backup. This directly affects deployment plan design. [Source: Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

Patch releases also warrant reading their notes. A small version number increment does not replace checking release notes and compatibility conditions.

## 8. Building a Capability Matrix to Avoid Guesswork

The table below is an analysis template; capability names A/B/C and values are hypothetical:

| Need | Source server | Target server | Changes to verify | Decision |
|---|---|---|---|---|
| Capability A | Preview, manually enabled | Supported, needs configuration | Default behavior and integration interface | Finalize only after flow tests |
| Capability B | Old feature version | Old version removed | Alternative approach and data migration | Complete transition before upgrading |
| Capability C | Not used | Available | Is it genuinely needed for requirements? | Keep out of scope if not yet needed |

Do not fill in "supported" simply because a feature name appears in the UI. Evidence should include version-matched documentation, actual configuration, and test results in the planned deployment environment.

A decision line could read:

```text
Need: application requires login via a partner identity provider
Target server: specific chosen version
Capability and status: per version-matched documentation
Configuration: actual options applied
Verification: new login, account linking, partner errors, logout
Result: met/unmet, remaining limitations, responsible owner
```

## 9. Common Mistakes

### Choosing Tags That Change Over Time

A tag like `latest` is not a fixed identifier for reproducing a deployment. For controlled workflows, record the exact version number and verified artifact identifier; if using an image digest, record the human-readable version alongside it.

### Mixing Documentation from Multiple Versions

When an option is unrecognized, check the runtime version and documentation source first. Continuing to add options copied from multiple tutorials can produce configuration with unclear behavior.

### Equating Feature Flags with User Permissions

Enabling a feature at the server level does not grant every client or user permission to use that capability. After enabling it, you must still configure realms, clients, policies, or administrative permissions appropriate to that feature.

### Equating "Deprecated" with "Already Broken"

A deprecated capability may still work in the current release while scheduled for removal. Manage a transition roadmap rather than either ignoring it completely or hastily deleting config without checking dependencies.

### Treating One Successful Login as Sufficient

Upgrades can alter logout behavior, token refresh, account linking, or authorization. Verification checklists must derive from the features the system actually uses.

## 10. Self-Check

- If the server and integration library have different version numbers, what proves they are compatible? Compatibility documentation and test results, not matching version strings.
- If feature X can be enabled but is marked preview, does its support status change? No; enabled state and support level are separate attributes.
- If configuration pins `example-feature:v1`, can a server upgrade skip reading migration notes? No; that feature version may still be removed.
- If data was migrated by a new server, can you always roll back using the old image? No; you need a recovery plan aligned with the upgrading guide.

An auditable version choice must clearly state the artifact, features, support status, integration conditions, and verified evidence for the exact system being deployed.
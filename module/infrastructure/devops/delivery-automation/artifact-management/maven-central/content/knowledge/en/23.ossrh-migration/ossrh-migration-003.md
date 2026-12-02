# Verifying Migrated Namespaces and Permissions in the Portal

## 1. Objective and Current Migration Status

When migrating from OSSRH (Nexus Repository Manager 2 Staging) to the Central Publisher Portal, two separate things must be verified:

1. **The namespace has appeared in the Central Publisher Portal:** the legacy `groupId` is still bound to the right account/organization.
2. **Publishers still have publish permissions:** the required publishers can still access that namespace in the Portal and use new credentials to release.

According to Sonatype's OSSRH Sunset announcement, OSSRH reached end-of-life and ceased operations on **June 30, 2025**; all OSSRH namespaces were migrated to the Central Publisher Portal. Publishers need to sign in using the **exact username/password account used with OSSRH**. If not all expected namespaces appear, Sonatype instructs contacting Central Support to ensure publish permissions are preserved.

This timeline is crucial when reading older documentation: an October 2024 announcement once stated that OSSRH namespaces might be visible in the Portal but not yet migrated unless requested by the publisher. That described the 2024 transition phase. After the 2025 OSSRH sunset milestone, use the current sunset guidance to verify status.

~~~mermaid
flowchart TD
    A["Account that published via OSSRH"] --> B["Sign in to Central Portal<br/>with legacy username/password"]
    B --> C["Check namespace list"]
    C --> D{"All expected namespaces present?"}
    D -->|No| E["Verify right account / identity"]
    E --> F["If still missing: Central Support"]
    D -->|Yes| G["Check publisher users"]
    G --> H["Check Organization membership"]
    H --> I["Check permissions on each namespace"]
    I --> J{"Right people, right namespace?"}
    J -->|No| K["Admin grants permission or Support resolves"]
    J -->|Yes| L["Generate Portal user token"]
    L --> M["Update CI credentials / endpoint"]
    M --> N["Perform release verification"]
~~~

In this lesson, the example namespace `com.acme.platform` and accounts are illustrative data. When executing, replace them with your project's actual `groupId`, username, and organization.

## 2. Distinguishing Namespace, Account, Permissions, and Token

These four concepts are related but not interchangeable:

| Component | Meaning | Evidence to Verify |
| --- | --- | --- |
| Namespace | The `groupId` scope a publisher is allowed to release, e.g. `com.acme.platform` | Namespace appears in the Portal and has Verified status |
| User account | A publisher's Portal login identity | Signed in with the right legacy OSSRH account or an account confirmed by Sonatype |
| Publisher permission | A user's permission for a specific namespace | Publisher list or Organization namespace permissions |
| Portal user token | Credential for build tools/CI to authenticate with the Portal | New token generated from Central Portal and stored in a secret store |

It is possible to sign in successfully yet lack permission for the namespace you need to release. Similarly, a valid user token does not automatically grant publish permissions for a `groupId`. The token only authenticates requests; namespace permission must still be assigned to that account.

A release is only ready when all three conditions hold: the right namespace, the user has permissions on the namespace, and the pipeline uses appropriate Portal credentials/endpoints.

## 3. Signing In with the Exact Legacy OSSRH Account

### 3.1. Using the Username/Password Registered with OSSRH

Open the [Central Publisher Portal](https://central.sonatype.com/) and sign in with the username/password account the project previously used on OSSRH.

During account migration, OSSRH only supported username/password accounts. Signing in with Google/GitHub Social Login or a new Portal account with the same email is not necessarily the same publisher identity. If multiple accounts share the same email, the Portal may display them grouped together, yet operations still apply to each individual account.

Do not create another new account just because a namespace has not appeared yet. First try the exact legacy username and sign-in method. If the organization changed email or username, verify which account was originally granted publish permissions.

### 3.2. Handling Multiple Identities

One person may have:
- A legacy OSSRH account using username/password.
- A new Central Portal account created with Google.
- A new Central Portal account created with GitHub.
- Multiple accounts with the same email but different authentication providers.

Cross-check the exact account identity in the Portal. Do not infer permissions from matching display emails. In Organization Management, the member list can show the authentication provider; if multiple accounts share an email, those accounts remain distinct identities.

### 3.3. Do Not Use Legacy OSSRH URLs to Check the Portal

Legacy addresses such as:

~~~text
https://oss.sonatype.org
https://s01.oss.sonatype.org
~~~

belong to the legacy OSSRH/Nexus 2 service. OSSRH has sunset; signing in to legacy URLs is no longer a way to check Portal permissions. Publishers must migrate their publishing process to the Central Publisher Portal.

## 4. Verifying Namespaces in the Central Publisher Portal

### 4.1. Opening the Namespace List

After signing in:

1. Open the [Central Publisher Portal](https://central.sonatype.com/).
2. Open the account menu in the top-right corner.
3. Select **View Namespaces**.
4. Compare the list against the namespaces your project used on OSSRH.
5. Check the namespace/`groupId` name and displayed status.

Example expected list:

| Namespace/groupId | Previously Published GAV | Expectation |
| --- | --- | --- |
| com.acme.platform | com.acme.platform:platform-core:4.2.0 | Present in Portal |
| com.acme.platform.tools | com.acme.platform.tools:build-helper:2.1.0 | Present if this namespace was granted |
| io.github.acme-team | io.github.acme-team:client:1.5.0 | Present if belonging to that account/organization |

A namespace is a high-level `groupId` prefix. Child groupIds can fall under the scope of a verified namespace; do not treat each `artifactId` as a separate namespace.

### 4.2. Cross-Checking with Release History

Create a comparison table from release records, old POMs, or CI logs:

| Legacy Data | Data to Confirm in Portal |
| --- | --- |
| OSSRH username | Portal username/account identity |
| OSSRH server (oss or s01) | Namespace displayed in Portal |
| GroupId/namespace | Current namespace and status |
| Legacy publisher list | Publisher users or Organization members |
| Published artifacts | GAV/PURL and publish history |
| Legacy repository URL/plugin | Portal publishing endpoint or OSSRH Staging API compatibility endpoint |

There is no need to republish old artifacts to verify a namespace. Cross-check GAV coordinates and the namespace list in the Portal before changing build pipelines.

### 4.3. If a Namespace Does Not Appear

Proceed in order:

1. Sign out and sign back in using the exact legacy OSSRH username/password.
2. Check whether you are using a different Google/GitHub account with the same email.
3. Cross-check the namespace against previously published GAVs and the legacy account.
4. Check whether another account on the team can see the namespace.
5. If the namespace is still missing, contact Central Support at central-support@sonatype.com and request verification/restoration of publisher access.

Sonatype retains OSSRH publish permission history to assist with verification and proper reassignment of permissions. Do not self-create a new namespace with the same purpose or request domain re-verification before support determines the status of the legacy namespace. An existing namespace cannot be registered to operate simultaneously between OSSRH and the Portal in a way that creates two independent owners.

## 5. Checking Publisher Users of a Namespace

### 5.1. Viewing the Authorized Users List

The namespaces page may provide a **View Users** action to view publisher users attached to a namespace. Use this list to cross-check:
- The person currently responsible for releases.
- The CI/release owner account.
- Project administrators.
- Accounts of members who left the team and no longer need permissions.

Sonatype's namespace documentation describes the publisher users list at the namespace level. In current Organization Management, the Portal also has Admin/Member roles and permissions granted per namespace. Therefore, check both the namespace publisher list and Organization membership when the organization uses Organization Management.

### 5.2. Comparing Permissions Against Current Personnel

Example control table:

| User identity | In publisher list? | In Organization? | Namespace permission needed? |
| --- | --- | --- | --- |
| release-owner | Yes | Admin | Yes |
| maintainer-a | Yes | Member | Yes |
| maintainer-b | Yes | Member | Yes |
| former-maintainer | Yes/unnecessary | No longer active | No |

This is an example. Do not grant permissions based on display names or similar emails; verify the account identity and authentication provider.

If a former publisher is no longer involved in releases, route that case through the access review process. Only an admin or Central Support can perform permission management actions appropriate to the current account model.

## 6. Checking Organization Membership and Per-Namespace Permissions

The Central Publisher Portal includes Organization Management so teams can collaborate on shared namespaces. This model has two member roles:

| Role | Capabilities |
| --- | --- |
| **Admin** | Manage members, invite/remove members, grant/revoke namespace permissions, manage namespaces, view audit logs, suspend/reinstate members |
| **Member** | Can publish to namespaces where permission has been granted; cannot manage members or view audit logs |

Admins automatically have permissions on all namespaces belonging to the Organization; this permission cannot be revoked individually per namespace. Members can only publish to namespaces that an admin has granted.

### 6.1. Checking the Organization

1. In the Portal, open **Publish → Organizations**.
2. Select the Organization corresponding to the project/company.
3. Open the **Members** tab.
4. Check the **Active** list.
5. Cross-check name, email, authentication provider, and role.
6. Check the **Invites** tab if members are pending join.

If the Organizations tab is not visible or the Organization to manage does not appear, contact Central Support to request Organization Management permissions or check namespace/account mapping.

### 6.2. Checking Namespace Permissions

On the Organization details page:

1. Open the **Namespaces** tab.
2. Check namespace name, package count, member count, and last publish date.
3. Select **Edit Members** on the namespace to inspect.
4. Cross-check the list of people authorized to publish.
5. Confirm each Member who needs to release has been granted permission.

Admins can also open the **Members** tab, select a member's action menu, and choose **Edit Namespace Permissions** to grant or revoke permissions on one or more namespaces.

~~~mermaid
flowchart TD
    A["Publish → Organizations"] --> B["Select Organization"]
    B --> C["Members → Active"]
    C --> D["Check Admin / Member"]
    B --> E["Namespaces"]
    E --> F["Select namespace → Edit Members"]
    F --> G["Grant or revoke Member permission"]
    D --> H["Cross-check publisher roster"]
    G --> H
    H --> I["Save changes and check Audit Logs"]
~~~

### 6.3. Inviting New Publishers

Admins can invite someone into an Organization:

1. Open **Publish → Organizations**.
2. Select the Organization.
3. Open **Members → Invite Members**.
4. Enter the email of the person to invite.
5. Select **Invite Members**.
6. After they accept the invitation, grant namespace permissions if they are a Member.

Notes:
- The invite action does not send an automatic email notification per current documentation.
- Invitees see and accept invitations in their own Organizations tab.
- Pending invitations expire after 7 days; you must re-invite if expired.
- Joining an Organization does not automatically grant permissions on all namespaces for a Member. Admins need to grant appropriate namespace permissions.

### 6.4. Admin Probation and Governance Constraints

Newly appointed Admins have a 30-day probation period. During that time, the Admin cannot remove members, promote another Member to Admin, or suspend/reinstate members. However, they can still invite members, manage namespaces, grant namespace permissions, and view audit logs.

Other safeguards:
- Admins cannot remove, suspend, or modify permissions of another Admin.
- The last Admin cannot leave or be removed from the Organization.
- Some administrative actions require entering a reason of 5 to 500 characters.

If administrative permissions need to change but are restricted by safeguards/probation, follow the Organization Management guidelines or contact Central Support.

## 7. Distinguishing Legacy Publisher Permissions from Current Organization Roles

Historical OSSRH documentation often stated that a publisher had publisher permissions on a namespace. Current Organization Management adds Admin and Member roles and manages publish permissions at the namespace level.

Do not assume:
- Being in an Organization means a Member has permissions on every namespace.
- Having the Member role means having user management permissions.
- Having a user token means being granted publish permissions.
- An account with the same email as an OSSRH identity is definitely the same account.
- A namespace appearing in the list means all legacy members already have permissions.

To conclude that migration is complete, both the namespace and the list of authorized users must be verified. If Organization Management has not been enabled for the account, use the namespace-level publisher users list and ask Central Support for assistance with updates.

## 8. Generating a Portal User Token and Updating Credentials

### 8.1. OSSRH Tokens Cannot Substitute for Portal Tokens

OSSRH user tokens and Central Portal user tokens are two different credential types. When publishing through the Portal OSSRH Staging API compatibility service, using a legacy OSSRH token will receive an HTTP 401 response. A new Portal user token must be generated.

### 8.2. Generating a Portal User Token

1. Sign in to the Central Publisher Portal.
2. Open [User Tokens](https://central.sonatype.com/usertoken).
3. Select **Generate User Token**.
4. Enter a display name to identify its purpose, e.g. `ci-release-platform`.
5. Choose an expiration per organizational policy.
6. Save the displayed credentials immediately upon generation.

The Portal does not let you view the token again after closing the dialog. If the token is lost, generate a replacement token and update the secret store. Do not send tokens over email/chat, and do not commit them into `pom.xml`, `build.gradle`, or repositories.

### 8.3. Token and Namespace Permission Are Two Separate Layers

If a new token still cannot publish, do not just generate more tokens. Check:
- Whether the account that generated the token is the exact identity granted publisher access.
- Whether that account has permissions on the namespace in the Organization.
- Whether CI is retrieving the right secret and using the right Portal endpoint.
- Whether the token is still valid.

A new token from a user without namespace permissions still cannot publish that GAV.

### 8.4. Updating CI Secrets

Example Maven `settings.xml`:

~~~xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USERNAME}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

The variable names and server ID must match the project's Central Publishing Maven Plugin configuration. Token values need to be stored in GitHub Actions Secrets, GitLab CI variables, or the corresponding secret manager.

After replacing secrets:
- Delete or revoke old credentials if no longer in use.
- Do not print environment variables to logs.
- Check workflow access permissions for the secrets.
- Run a controlled test deployment after namespace/user access has been verified.

## 9. Updating Publishing Endpoints After OSSRH

After verifying namespaces and publisher permissions, update the publishing process. There are two main paths.

### 9.1. Migrating Directly to Central Publisher Portal

Sonatype supports:
- Central Publishing Maven Plugin.
- Uploading deployment bundles via the Portal UI.
- Direct Publisher API.
- Portal-compatible Gradle plugins.

This is the path that uses the Portal service directly. Follow the publishing documentation corresponding to the Maven/Gradle/API in use.

### 9.2. Using the Portal OSSRH Staging API Compatibility Service

If the current plugin still calls the Nexus Repository Manager 2 Staging API, the Portal provides a compatibility service to reduce changes during migration.

Legacy endpoints were typically:

~~~text
https://oss.sonatype.org
https://s01.oss.sonatype.org
~~~

New compatibility endpoint:

~~~text
https://ossrh-staging-api.central.sonatype.com
~~~

Example Maven-like API URL configuration for Gradle:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
~~~

The example above only illustrates the endpoint and where credentials are read from; how secrets are injected into Gradle must follow the project's CI secret store.

The compatibility service is only a partial re-implementation of some Nexus 2 Staging APIs. Sonatype has tested several plugins such as `gradle-nexus/publish-plugin`, `nexus-staging-maven-plugin`, Maven `maven-deploy`, and Gradle `maven-publish` under specific conditions. For Maven-like plugins such as Gradle `maven-publish`, an additional manual endpoint is required to transfer the staging repository to the Central Publisher Portal; merely uploading files with PUT is not enough for a deployment to appear in the Portal.

When uploading via the compatibility service:
- Use a Portal user token.
- Use the new compatibility endpoint.
- For Maven-like plugins, call the manual upload endpoint per Sonatype's instructions from the same IP that uploaded.
- If a build fails and the staging repository is in a bad state, handle the staging repository per documentation before continuing.
- Do not confuse the compatibility service's staging repository with a deployment in the Portal; dropping on one service does not automatically drop data on the other.

If a plugin is not listed as tested or exhibits incompatible behavior, consider migrating to the official Portal API/plugin and sending configuration/logs to Central Support.

## 10. Troubleshooting Mismatched Namespaces or Permissions

| Symptom | Possible Cause | Check / Resolution |
| --- | --- | --- |
| Can sign in but namespace does not appear | Signed into wrong identity, used social login instead of legacy OSSRH username/password account | Sign out, use exact legacy username/password; cross-check authentication provider |
| Namespace missing despite right account | Namespace not mapped to the right account or migration record needs assistance | Send Central Support the namespace, legacy username, OSSRH server, and published GAVs |
| Namespace appears but user cannot publish | User lacks permission on the specific namespace | Check publisher users or Organization → Namespaces → Edit Members |
| In Organization but cannot publish | Member has not been granted namespace permission | Admin grants permission for the required namespace |
| Organizations tab not visible | Organization Management not enabled for the account or lacks permission | Contact Central Support |
| Invite sent but user sees no email | Portal does not send automatic invite emails per current guidance | Invitee signs in to Portal and checks Organizations → Invites |
| Invite expired | Invitation was not accepted within 7 days | Admin sends a new invitation |
| Using OSSRH token returns HTTP 401 | Legacy token does not work with Portal compatibility service | Generate a Portal user token and update CI secrets |
| Valid Portal token yet upload rejected | User lacks namespace permission or GAV is outside the namespace | Check user permissions and POM `groupId` |
| Build still calls oss.sonatype.org/s01.oss.sonatype.org | Plugin/configuration still has legacy OSSRH endpoint | Update plugin, endpoint, and credentials |
| Uploaded via compatibility API but no deployment in Portal | Missing manual endpoint or wrong IP/request flow for Maven-like plugin | Follow the Ensuring Deployment Visibility section in the OSSRH Staging API docs |
| Cannot re-register legacy namespace | Namespace already exists/was migrated | Do not create a duplicate namespace; ask Central Support to verify |
| issues.sonatype.org cannot be opened | Legacy ticket system has been decommissioned | Email central-support@sonatype.com |

## 11. Process for Requesting Central Support to Restore Permissions

If a namespace or publisher access is not displayed properly after signing into the right account:

1. Confirm the legacy OSSRH username/password used.
2. Note the missing namespace/`groupId`.
3. Note the legacy OSSRH server (`oss.sonatype.org` or `s01.oss.sonatype.org`).
4. Note previously published GAVs that succeeded.
5. List usernames/accounts that need to keep or restore publish permissions.
6. Send the request to central-support@sonatype.com.
7. Wait for confirmation from Sonatype before creating new namespaces or making broad permission changes.

If requesting to add a new publisher for an existing namespace, the account sending the email must already be a registered publisher on that namespace; the username to be added must be registered on the Portal beforehand. If Organization Management is available and the sender is an Admin, members can be invited via the Portal following the process in section 6.

Support request template:

~~~text
Subject: OSSRH namespace / publisher access verification after Portal migration

Hello Central Support,

We are verifying our OSSRH-to-Central Publisher Portal migration.

Legacy OSSRH account username:
Portal account username:
Legacy OSSRH server:
Expected namespace/groupId:
Previously published GAV examples:
Portal namespace currently visible: Yes/No
Publisher account(s) missing:
Organization name (if visible):
Observed issue:
Relevant screenshots or non-secret error logs:

Please verify that the namespace and the required publisher permissions
are associated with the correct Central Portal account.

Thank you.
~~~

Do not send passwords, Portal tokens, OSSRH tokens, private keys, or passphrases in a support request.

## 12. Checklist for Verifying Namespace and Permission Migration

### Account identity

- [ ] Signed in to Portal with the exact username/password used on OSSRH.
- [ ] Verified no confusion with Google/GitHub accounts sharing the same email.
- [ ] Confirmed account identity with the release team.

### Namespace

- [ ] All expected namespaces/groupIds appear in the Portal.
- [ ] Namespace names match previously published GAVs.
- [ ] Namespace status allows publishing.
- [ ] No duplicate namespace created matching the legacy OSSRH namespace.
- [ ] If a namespace is missing, contacted Central Support to verify the migration record.

### Publisher permissions

- [ ] Publisher users list cross-checked against current roster.
- [ ] Correct Organization appears in the Portal.
- [ ] Admin/Member roles verified.
- [ ] Each Member needing to release is granted permission on the corresponding namespace.
- [ ] Invitations accepted and not expired.
- [ ] People who left the project no longer hold unnecessary permissions.
- [ ] Audit Logs checked if evidence of permission changes is needed.

### Credentials and publishing process

- [ ] New Portal user token generated.
- [ ] CI secrets updated and protected.
- [ ] Legacy OSSRH token no longer used for the Portal.
- [ ] Legacy OSSRH endpoints replaced with the appropriate Portal or compatibility endpoint.
- [ ] Plugin checked for compatibility and manual endpoint added if required.
- [ ] Controlled release verification performed.

## 13. Practical Exercises

1. List the namespaces and GAVs of a hypothetical project previously published via OSSRH. Cross-check them against the namespace list in Central Portal.
2. Sign in with a legacy OSSRH username/password account in an authorized environment. Record which namespaces appear and which account identity is in use.
3. Compare signing in with a legacy username/password account versus a social login account with the same email. Explain why the two identities can have different permissions.
4. Open the namespace publisher list and build a table of publisher users. Mark active users and users needing review.
5. In Organization Management, inspect Admin/Member roles and a Member's namespace permissions.
6. Invite a test member into an Organization, accept the invitation, and grant the required namespace permission. Note when the invitation expires if unaccepted.
7. Generate a Portal user token in a test account and update a sandbox pipeline secret. Do not put the token into source control.
8. Change a test plugin's endpoint from legacy OSSRH to the Portal OSSRH Staging API compatibility service. Identify the manual endpoint needed for a Maven-like plugin.
9. Simulate an HTTP 401 error caused by using a legacy OSSRH token. Write a runbook to replace it with a Portal token and re-verify.
10. Write a migration verification record covering namespace, account identity, publisher permissions, Portal token rotation, endpoint, and release smoke test.

## 14. Self-Assessment Questions

1. On what date did OSSRH cease operations and what is the current status of namespace migration?
2. Why must you sign in using the exact username/password used on OSSRH?
3. Is a namespace appearing in the Portal sufficient to conclude that all legacy publishers already have permissions?
4. How does a namespace differ from a user account and a Portal user token?
5. How do you check the publisher users of a namespace?
6. In what permissions do an Organization Admin and a Member differ?
7. Why does a Member in an Organization still need to be granted permissions per namespace?
8. After how long does an Organization invitation expire and where does the invitee accept it?
9. Why cannot a Portal user token substitute for granting namespace permissions?
10. Why can a legacy OSSRH token cause HTTP 401 when using the Portal OSSRH Staging API?
11. What is the Portal OSSRH Staging API and how does it differ from the Portal Publisher API?
12. Why may Gradle `maven-publish` need a manual endpoint for a deployment to appear in the Portal?
13. When a namespace is missing after migration, why should you contact Central Support instead of creating a duplicate namespace?
14. What information should be prepared before asking Sonatype to restore publisher access?
15. What evidence is sufficient for a team to confirm that the namespace, permissions, and publishing credentials are ready?

## References

- Sonatype — [OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/): OSSRH shutdown date, all namespaces migrated, and how to sign in with legacy accounts.
- Sonatype — [OSSRH Namespaces Are Now Visible in the Central Publisher Portal](https://central.sonatype.org/news/20241007_ossrh_accounts_visible_in_portal/): historical context on namespace visibility and the 2024 migration phase.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): namespace list, verification, and publisher users.
- Sonatype — [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): Admin/Member roles, invitations, namespace permissions, and audit logs.
- Sonatype — [Register to Publish Via the Central Portal](https://central.sonatype.org/register/central-portal/): Portal accounts and publishing requirements.
- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): generating user tokens and managing tokens.
- Sonatype — [Publish OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): compatibility service, Portal token, new endpoint, and manual endpoints.
- Sonatype — [What Happened to issues.sonatype.org?](https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/): Central Support, process for adding publishers, and replacement of the legacy ticket system.

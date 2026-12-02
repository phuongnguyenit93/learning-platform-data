# Checking Verification Status and Permissions Before Submitting Artifacts

A Maven Central release may have complete JARs, POMs, signatures, and checksums yet still fail to submit if the account lacks permission to publish under the corresponding namespace. Conversely, an account able to sign in to the Central Portal is not necessarily permitted to release every `groupId` of the organization. Before running `mvn deploy`, uploading a bundle, or calling the Publisher API, confirm **the right account, a Verified namespace, the actor's publish permissions, and CI credentials**.

This lesson belongs to the **Accounts and Namespaces** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL` module. The content focuses on the current Central Publisher Portal, the workflow for proving namespace ownership, member management, and checking permissions before submitting artifacts. Portal UI documentation may change; when practicing, cross-check the official guides linked at the end of the lesson.

## 1. Distinguish account, organization, namespace, and GAV

Four related concepts represent four distinct layers:

| Concept | Role | Example |
| --- | --- | --- |
| **Central Portal account** | Login user identity, created via email/password or a supported login provider. | A team member's GitHub or Google account. |
| **Organization** | Represents a company, project team, or community managing members and one or more namespaces. | `acme-platform`. |
| **Namespace** | Top-level verified identifier scope used to govern publish permissions on Maven Central. | `com.acme`. |
| **GAV** | Coordinates of a specific component: groupId, artifactId, version. | `com.acme:retry-client:1.6.0`. |

In Maven, a namespace usually corresponds to a prefix of `groupId`. If an organization controls domain `acme.com` and verifies namespace `com.acme`, the team can use groupIds starting with that prefix, such as:

```text
com.acme
com.acme.platform
com.acme.platform.testing
```

`artifactId` and `version` further identify the library and release underneath the namespace. Verifying a namespace does not verify individual artifacts or versions; it confirms the scope the publisher is authorized to use.

**Do not confuse a namespace with a Java package.** GroupId typically follows reverse domain naming to express ownership; Java packages inside the JAR may have a different structure. A groupId can contain hyphens if the underlying domain contains hyphens, and source code packages are not required to match it.

A namespace provides a signal about project origin and helps Central govern publish permissions. It does not replace GPG signatures or artifact integrity checks.

## 2. Choose the right namespace before registering

Before creating a namespace, determine who is the legitimate holder of the domain or code hosting account that will be used to prove ownership.

### DNS domain-based namespace

For domain `example.com`, the namespace typically uses the reversed form:

```text
Domain:     example.com
Namespace:  com.example
GroupId:    com.example.library
```

If the domain is `sub.example.com`, the namespace can begin with `com.example` under the reverse-domain rules guided by the Portal. When verifying `com.example`, the system checks the TXT record at **example.com**; do not arbitrarily place the record at `com.example.com` or another subdomain.

Align on the namespace with the domain administrator and release team before registering. A namespace is a long-term governance scope for multiple artifacts; picking a prefix not controlled by the team can cause disputes or block the publishing workflow.

### Source code hosting service-based namespace

Central Portal supports personal namespaces based on certain hosting services. Examples by username:

| Service | Illustrative personal namespace |
| --- | --- |
| GitHub | `io.github.myusername` |
| GitLab | `io.gitlab.myusername` |
| Gitee | `io.gitee.myusername` |
| Bitbucket | `io.bitbucket.myusername` |

These are personal namespace forms. Do not assume you can use `io.github.<organization>` via the same automatic mechanism as a personal username. For organizations or other namespaces, follow the verification workflow displayed by the Portal.

If registering on the Central Portal with GitHub, the system may automatically grant namespace `io.github.<github-username>` and corresponding publish permissions. This mechanism is based on the GitHub username of the login account; GitHub organization namespaces are not automatically granted that way.

## 3. Create an account and confirm the right login identity

Central Portal supports signing in with providers such as Google/GitHub or with a dedicated username/password account. When creating an account, verify:

1. The user is signing in to the exact account responsible for publishing.
2. The authentication method (Google, GitHub, or dedicated account) matches the account invited into the organization.
3. Email and display identity match what the organization administrator intends to authorize.
4. The account can access the corresponding Namespaces and Organization pages.

One person may have multiple Portal accounts, including accounts using the same email yet signing in via different providers. When checking member permissions, look at both the authentication provider and account identity; sharing an email does not automatically prove two accounts are the same.

If using GitHub to obtain personal namespace `io.github.<username>`, sign in with the exact GitHub account having that username. Creating an extra account via email/password or another GitHub account may not carry previously granted namespaces/permissions.

## 4. Register and verify a namespace with DNS TXT

For domain-based namespaces, the common workflow is as follows:

1. Sign in at the [Central Publisher Portal](https://central.sonatype.com/).
2. Open the account menu in the top-right corner and go to **View Namespaces**.
3. Select **Add Namespace**, enter the reverse-domain namespace, and submit the request.
4. The new namespace usually appears in **Unverified** status.
5. Open the request and copy the **Verification Key** issued by the Portal.
6. Create a DNS `TXT` record on the exact domain represented by the namespace; the TXT value is the Verification Key.
7. Verify the record is returned with the right value by public DNS.
8. Only after the DNS record is present, return to the Portal and click **Verify Namespace/Confirm** to submit the verification request.
9. Refresh the namespaces page and wait for the status to become **Verified**.

Illustrative example for namespace `com.example`:

```text
Namespace:       com.example
Domain to prove: example.com
Record type:     TXT
Record name:     @ (or root name per DNS provider)
Record value:    <Verification Key issued by Portal>
```

Record name `@` is only a common representation for the root domain; each DNS provider's UI may require leaving it blank or entering another value. Follow your domain provider's instructions and ensure the record sits in the right zone.

You can use DNS tools to check before clicking Verify:

```bash
dig TXT example.com
```

On Windows PowerShell:

```powershell
Resolve-DnsName -Name example.com -Type TXT
```

Replace `example.com` with the actual domain matching the namespace. Compare the returned value character-for-character with the Verification Key in the Portal. If multiple TXT records exist, confirm the record containing the key persists and is not confused with SPF/DKIM values or another TXT record.

**Do not click Verify before adding the TXT record.** If the domain is queried before the record exists, an NXDOMAIN response may be cached; this slows subsequent verification attempts even after the record is added later.

For namespace `com.example`, the system checks TXT at `example.com`, not `com.example.com` or `maven-central.example.com`. Wrong domain is a common cause of verification failure.

## 5. Verify a namespace via code hosting

If using a personal namespace tied to GitLab, Gitee, or a Portal-supported hosting service, the verification workflow requires proving control over the hosting account:

1. Add the namespace matching your username on the service.
2. Submit the request so the Portal generates a Verification Key.
3. Copy the exact key from the namespace request.
4. Create a **public, temporary** repository under the matching hosting account, with the repository name equal to the Verification Key requested by the Portal.
5. Leave the repository public while the system verifies.
6. Monitor the namespace status in the Portal.
7. After the namespace is verified, the temporary repository can be deleted if no longer needed.

Example verification repository path layout:

```text
gitlab.com/myusername/<Verification Key>
gitee.com/myusername/<Verification Key>
```

`<Verification Key>` here is the actual value issued by the Portal, not a literal string to copy verbatim. Do not use a private repository, another account's repository, or an old key from a previous request.

For GitHub, if registering on the Portal with GitHub, namespace `io.github.<github-username>` may be granted automatically. If the automatic namespace does not appear, check the signed-in GitHub account and Portal instructions; do not invent an organizational namespace assuming personal workflows apply to organizations.

## 6. Understand verification statuses and know when artifacts can be submitted

Namespace status reflects ownership proof progress:

| Status | Meaning | Next action |
| --- | --- | --- |
| **Unverified** | Namespace request created yet not verified. | Check Verification Key and complete DNS TXT or public repository. |
| **Verification Pending** | Verification request confirmed; Portal is checking evidence. | Monitor the namespaces page and View History. |
| **Verified** | Namespace ownership verified. | Proceed to verify account publisher permissions and prepare upload. |

Only the **Verified** status allows proceeding to the publishing workflow under that namespace. However, Verified status only confirms the namespace; it does not prove every account in the company has publish permissions.

If the right DNS TXT record was added yet status does not change after a few minutes, refresh the page and inspect View History to see verification errors. Portal documentation states DNS verification usually completes within a few minutes; if it lasts several hours or returns errors, gather the domain, key, status screenshots, and DNS query outputs to contact Central Support.

The namespace request menu may provide actions such as viewing the Verification Key, canceling verification, viewing history, or removing the namespace request. Use View History to investigate before creating duplicate requests.

## 7. Organization and member permissions

An Organization represents a company, project team, or community owning one or more namespaces. When creating a new namespace, the Portal may automatically link the namespace to an existing organization of the same name; if none exists, the system may create a new organization and make the creator administrator.

Organizations help manage two permission layers:

- **Organization-level permissions:** Admin or Member role, deciding who manages members, namespaces, and audit logs.
- **Namespace-level permissions:** deciding which members can publish to specific namespaces.

| Organization role | Primary capabilities |
| --- | --- |
| **Admin** | Manage members, invitations, namespaces, grant/revoke namespace permissions, and view audit logs. Admins automatically have permissions on every namespace in the organization. |
| **Member** | Can publish to granted namespaces; does not manage members or view audit logs. |

A Member in an organization does not automatically have permission to publish to all namespaces. An Admin must grant appropriate namespace permissions. Conversely, permission to publish to one namespace does not mean permission to administer the entire organization.

Newly appointed Admins may undergo a 30-day probation period. During this time, the Admin can still invite members, manage namespaces, and grant permissions, yet is restricted from certain actions such as removing members, promoting Members to Admin, or suspending/reinstating. Administrative actions are recorded in the audit log and may require a reason.

If you do not see the Organizations tab or the organization to manage, the account may not yet have Organization Management access. Per Portal guidance, contact Central Support to request appropriate permissions in that case.

## 8. Invite members and grant permissions to the right namespace

An Admin can invite a member to the organization and then grant publish permissions for the required namespaces.

Invitation workflow:

1. Open **Publish → Organizations**.
2. Select the organization to manage.
3. Go to the **Members** tab and select **Invite Members**.
4. Enter the invitee's account email; add a note if needed.
5. Send the invitation.
6. The invitee signs in to the Portal with the exact account and accepts the invitation in their Organizations tab.

Note: pending invitations do not necessarily send an automatic email notification. The invitee needs to check pending invitations in the Portal. Invitations may expire after **7 days** if unaccepted; the Admin must reinvite if expired.

After a member joins:

- In the **Namespaces** tab, the Admin selects a namespace and **Edit Members** to grant or revoke permissions for one or more people.
- In the **Members** tab, the Admin can open actions for a member, select **Edit Namespace Permissions**, and assign multiple namespaces to that person.
- Check the namespace's member list to confirm the person executing publish appears with the right permissions.

When someone has multiple accounts with the same email, confirm the authentication provider of the authorized account. Permission changes on one account do not automatically apply to another account merely because they share an email.

For legacy namespaces or legacy publisher accounts, the namespaces page may also show a publisher users list. If an account does not see the expected namespace, first verify you are using the exact Central Portal account, organization, and namespace; if still missing, contact Central Support rather than creating an alternative namespace that could cause conflicts.

## 9. Generate a user token for Maven and CI/CD

Once an account has publish permissions, machine/CI authentication uses a Central Portal **user token**. A user token differs from the account login password and must be managed as a secret.

Token generation workflow:

1. Sign in to the Central Portal.
2. Open the [User Tokens](https://central.sonatype.com/usertoken) page.
3. Select **Generate User Token**.
4. Set an identifying name and expiration aligned with team policy.
5. Save the token details immediately when displayed by the Portal.
6. Place the token into CI's secret store or Maven settings configuration on the release machine.

The Portal only displays newly generated credentials inside the token generation dialog; once closed, you cannot view the same value again. If misplaced, generate a replacement token via the Portal workflow.

A user token typically has username/password parts for the publishing client. With Maven, declare them in `settings.xml` under the server ID referenced by the publishing plugin:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

This is an illustrative example using environment variables. How environment variable interpolation works in Maven settings depends on Maven configuration and runtime environment; in CI, a settings file can be generated from the secret store before running the build. Never commit tokens to the repository, place tokens directly in the POM, print credentials to logs, or pass secrets as command-line arguments that could be recorded.

Example Maven plugin referencing the server ID:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
```

`publishingServerId` must match `<id>central</id>` in settings. If the two values do not match, Maven will not find the corresponding credentials. Plugin version and full configuration should follow the project's current Central Portal documentation.

**A valid token does not automatically grant namespace permissions.** A request can authenticate the account yet still be rejected if the account lacks publisher permission for the groupId in the bundle. Check both token and namespace permission when diagnosing authentication/authorization errors.

## 10. Permission preflight before submitting artifacts

Before running `mvn deploy`, calling the Publisher API, or uploading a bundle manually, publishers should complete the following checklist:

| Check | Required evidence | If not met |
| --- | --- | --- |
| Right Portal account | Account/profile and authentication provider match the authorized person. | Sign back in with the right provider/account or ask Admin to invite the right account. |
| Right organization | Organization appears under Publish → Organizations. | Verify invitation, account, and Organization Management permissions. |
| Right namespace | Namespace appears in account/organization. | Check owner, legacy account, or contact Central Support. |
| Namespace status | Namespace is in **Verified** status. | Complete TXT/repository proof and wait for verification. |
| GAV under namespace | `groupId` starts with a verified namespace. | Fix coordinates or register/verify a matching namespace. |
| Publisher permission | Member has permission on the exact namespace; Admin or Member per role. | Ask Admin to grant namespace permission, then recheck. |
| User token | Token is valid and stored in secret store. | Generate a new token, update secret, and revoke old token if exposed. |
| Maven server ID | ID in `publishingServerId` matches `settings.xml`. | Align the two IDs and inspect the settings file CI actually uses. |
| Release bundle | POM, JAR, sources/Javadoc, signatures, and checksums meet requirements. | Fix bundle before uploading. |
| Publish approval rights | Manual/automatic mode and responsible approver are defined. | Finalize approver and release policy before submitting. |

The checking order can be visualized as:

```mermaid
flowchart TD
    A[Choose GAV and publisher] --> B{Right Portal account?}
    B -- No --> C[Sign in to right account/provider]
    B -- Yes --> D{Namespace Verified?}
    D -- No --> E[Complete ownership proof]
    D -- Yes --> F{groupId under namespace?}
    F -- No --> G[Fix GAV or verify right namespace]
    F -- Yes --> H{Account has publisher permission?}
    H -- No --> I[Admin grants namespace permission]
    H -- Yes --> J{User token and settings valid?}
    J -- No --> K[Create/configure token in secret store]
    J -- Yes --> L[Inspect bundle and submit deployment]
```

Proceed to the upload step only when all required conditions pass. If someone only has permission to view organization details or audit logs without namespace permission, they should not be the account running release jobs.

## 11. Monitoring deployment after upload

An accepted upload does not mean artifacts have appeared publicly on Maven Central. Central Publisher Portal processes deployments through these statuses:

| Deployment status | Meaning |
| --- | --- |
| `PENDING` | Bundle has been uploaded and is waiting to be processed. |
| `VALIDATING` | System is checking the bundle. |
| `VALIDATED` | Bundle passed validation; if using user-managed mode, waits for manual publish by user. |
| `PUBLISHING` | Deployment has been published and is being distributed to Maven Central. |
| `PUBLISHED` | Deployment has been successfully released to Maven Central. |
| `FAILED` | An error occurred; inspect validation or deployment error details to fix. |

With `USER_MANAGED` mode, a user with appropriate permissions must trigger publish after the deployment is `VALIDATED`. With `AUTOMATIC`, the system proceeds automatically after validation succeeds. Choose the mode based on the team's approval policy; do not turn on auto-publish merely to skip an unassigned manual check.

When encountering `FAILED`, classify the error:

- **Namespace/authorization:** groupId does not belong to a verified namespace or account lacks publisher permission.
- **Authentication:** wrong or expired user token, or server ID mismatch.
- **Bundle validation:** missing POM metadata, signatures, checksums, or mandatory artifacts.
- **Deployment state:** bundle has not reached a publishable state or user has not confirmed manual publish.
- **Distribution:** moved to PUBLISHING yet has not reached PUBLISHED; keep monitoring rather than resubmitting a duplicate-version release.

Save the deployment ID, status, timestamp, logs, and validation errors in the release record. Once PUBLISHED, check POM/JAR URLs and test an independent consumer to confirm artifacts download.

## 12. Common scenarios and handling

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Namespace missing after signing in | Using another account/provider or namespace belongs to another account/organization. | Verify exact identity, namespace list, and organization; ask Admin or Central Support. |
| Namespace in Unverified status | Missing TXT/repository proof or verify request not submitted yet. | Check Verification Key and public evidence. |
| Namespace still Pending | DNS not propagated, wrong domain, or NXDOMAIN cached. | Run `dig TXT`/Resolve-DnsName on right domain, check View History, and wait for cache expiry if needed. |
| Namespace Verified yet upload rejected | Current account lacks publisher permission on namespace or GAV is outside namespace. | Check groupId prefix and namespace permissions in organization. |
| Signed in with same email yet missing permissions | Multiple accounts share an email across different providers. | Confirm the authentication provider of the authorized member. |
| Maven reports missing credentials | Server ID differs from `publishingServerId`, settings file not loaded, or wrong token. | Check settings path, ID, secret injection, and token status. |
| Token exposed in logs or repository | Secret committed/printed to output. | Revoke/replace token, update secret store, and audit history/logs. |
| Legacy OSSRH namespace missing in Portal | Signed in to wrong account or migration not reflected properly. | Check old OSSRH account; contact Central Support if namespace is missing. |
| Validation succeeded yet artifacts not downloadable | Deployment not yet PUBLISHED or distribution incomplete. | Monitor deployment state, recheck after PUBLISHED. |

## 13. Notes when migrating from OSSRH to Central Portal

OSSRH (Sonatype OSS Repository Hosting) reached end-of-life on **30-06-2025**. OSSRH namespaces were migrated to the Central Publisher Portal. Legacy users sign in to the Portal using the account they used with OSSRH; if the expected namespace is missing, verify the exact account first and then contact Central Support to restore permissions if needed.

The legacy publishing workflow may have used the Nexus Staging Plugin, staging repositories, and OSSRH credentials. The new Portal workflow uses Central Portal, user tokens, and corresponding publishing mechanisms. Teams need to update plugins/endpoints or use the OSSRH Staging API compatibility service if appropriate for a use case supported by Portal documentation.

Do not simultaneously register an active namespace on both the legacy OSSRH workflow and the new Portal. If namespace registration fails because the namespace is already tied to OSSRH, investigate migration status rather than arbitrarily changing groupId.

When migrating, follow this order:

1. Identify the legacy OSSRH account that owned the namespace.
2. Sign in to the Portal using that exact account.
3. Check the namespace under Central Portal Namespaces and OSSRH Namespaces.
4. If the namespace is missing, contact Central Support with account and namespace details; do not create an alternative namespace while ownership is unclear.
5. Create a new Portal user token and update CI secrets.
6. Update publishing plugins/endpoints per Portal documentation.
7. Run a verification deployment and monitor to the right status before changing production pipelines.

## 14. Practice exercise: checking permissions before the first release

A team `Acme` wants to publish library:

```text
groupId:    com.acme.platform
artifactId: retry-client
version:    1.6.0
```

The team controls domain `acme.com`. The publisher signs in to Central Portal with personal GitHub `alice-dev`. Organization `acme-platform` has namespace `com.acme` in Verified status. Alice has the Member role in the organization yet has not been granted permission for namespace `com.acme`. CI has an old user token generated from another account using the same email. The Maven plugin declares `publishingServerId=central-release`, while `settings.xml` has server ID `central`.

**Questions:**

1. Does the GAV fall under namespace `com.acme`?
2. Is a Verified namespace enough for Alice to publish?
3. Why might the current CI token fail to upload even though the email is identical?
4. What is mismatched in the Maven configuration?
5. Who needs to make which changes before submitting the deployment?

**Solution guide:**

1. Yes. `com.acme.platform` starts with namespace `com.acme`.
2. No. Alice is a Member yet has not been granted publish permission for that namespace. An Admin needs to open namespace permissions and grant access.
3. The token belongs to a different account; sharing an email does not prove the same Portal identity. CI must use a token from the exact account granted publisher permission.
4. `publishingServerId=central-release` does not match `<id>central</id>` in settings. The two IDs must align.
5. The Admin grants namespace permission to Alice or a dedicated release account; the CI owner creates a user token from the authorized account; the team updates the secret and server ID, then runs preflight on the bundle before uploading.

The exercise demonstrates that namespace ownership, member permissions, token identity, and Maven configuration are separate prerequisites. Only when they all align can the publishing client submit artifacts under the right namespace.

## 15. Pre-publish acceptance checklist

| Item | Status to confirm |
| --- | --- |
| Account | Right Central Portal identity and authentication provider. |
| Organization | Right organization, member is active. |
| Namespace | Verified, no pending verification requests remaining. |
| GroupId | Starts with an authorized namespace. |
| Namespace permission | Release account has publisher permission on the namespace. |
| User token | Portal token from right account, valid, stored securely. |
| Maven settings | Server ID matches publishing plugin; no credentials exposed. |
| Release bundle | GAV, POM, JAR, signatures, and checksums meet requirements. |
| Approval | Manual/automatic publishing chosen and responsibility assigned. |
| Deployment | Has deployment ID and someone monitoring status to PUBLISHED. |
| Consumer verification | Able to download and use artifacts from Maven Central after publish. |
| Audit evidence | Saved permission logs, deployment, version, checksums, and release timestamp. |

Checking account and namespace is the origin control step before releasing. A Verified namespace confirms the ownership scope; organization and namespace permissions determine who is allowed to publish; a user token authenticates the publishing client. When all three layers are verified independently and matched against the bundle's GAVs, the team can submit artifacts to the Central Portal with proper authorization and track accountability for every release.

## Official references to cross-check

- [Register a Namespace](https://central.sonatype.org/register/namespace/) — choosing namespaces, DNS/code hosting verification, statuses, and legacy namespaces.
- [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/) — Admin/Member roles, invitations, namespace permissions, and audit logs.
- [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/) — creating user tokens and storing credentials.
- [Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — authentication, upload, and deployment states.
- [Register to Publish Via the Central Portal](https://central.sonatype.org/register/central-portal/) — creating accounts and prerequisites to start publishing.
- [OSSRH Sunset](https://central.sonatype.org/publish/publish-maven/) — migration details from OSSRH workflow to Portal.

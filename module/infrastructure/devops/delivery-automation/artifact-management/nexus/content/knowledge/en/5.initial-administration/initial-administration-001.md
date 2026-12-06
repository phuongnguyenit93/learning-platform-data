# Initial Sign-In and Changing Default Administrative Information in Nexus Repository

## Lesson Objectives

Sonatype Nexus Repository is the central hub for managing and distributing artifacts across build, testing, and release pipelines. Once installation completes, administrators must confirm who controls the instance, change default credentials and profile information, and establish access boundaries before creating **hosted**, **proxy**, and **group** repositories, allowing Maven/npm downloads, or pushing Docker images from CI/CD.

In the **Initial Administration** chapter, this lesson focuses on **the first sign-in** and **handling the default administrative account** for **self-hosted Nexus Repository, 3.x line**. After completing it, you will be able to:

1. Identify the correct UI URL and the location of the initial password for the `admin` account.
2. Retrieve the initial password on a bare-metal/VM host, Docker, or Kubernetes without exposing secrets in logs or source code.
3. Complete the setup wizard, replace the random initial password with an organization-managed password, and update the administrative name and email.
4. Decide whether to allow **anonymous access** based on artifact confidentiality requirements.
5. Create and verify day-to-day administrative access, read-only accounts, and CI publish accounts while protecting the `admin` account as a recovery fallback.
6. Verify the configuration with real accounts and produce a handover record before production rollout.

> **Scope:** UI layouts and menu names vary between **Nexus One UI** and **Classic UI**, as well as across Nexus Repository releases. This guide targets the mechanisms documented by Sonatype for modern self-hosted deployments. Do not apply this procedure by default to **Nexus Repository Cloud** or other Sonatype products (such as Sonatype Lifecycle/IQ).

## 1. The Default Account and Risks on First Startup

Nexus Repository includes a local administrative account named **`admin`**, which holds full system administration privileges. On modern **fresh installations**, Nexus generates a **unique random password** during the first startup and temporarily stores it in:

```text
$data-dir/admin.password
```

Here `$data-dir` is the **active Nexus data directory**, which is not necessarily the same as the software installation directory. On native installations, the default path typically corresponds to `sonatype-work/nexus3`. In the official Docker image, the data directory is normally `/nexus-data`. On Kubernetes, the actual path depends on the image, volume, and deployment configuration.

| Component | Value / Meaning | What to Verify |
|---|---|---|
| Initial administrative account | `admin` | Correct Nexus instance and local security realm |
| First-time password | Random string in `admin.password` | Read only from the **correct data directory** after Nexus starts |
| Role | Full system administration privileges | Do not use this account as the default credential for pipelines |
| `anonymous` account | Identity used for unauthenticated requests; not an account with a password for interactive sign-in | Read/browse permissions depend on anonymous configuration and roles |
| Post-setup password | Set and securely managed by administrators | No longer relies on the password in the bootstrap file |

**Do not try the legacy default `admin/admin123`** on a fresh Nexus Repository 3 installation. That combination appears in older documentation or specific recovery scenarios, not as a safe or accurate login assumption for a new startup. Likewise, the password in `admin.password` is **only for bootstrapping the instance**, not an "always valid" password after it has been changed.

Consult Sonatype's [Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html) and [Users](https://help.sonatype.com/en/users.html) for the initial admin account mechanism.

### Why Must This Be Done Immediately?

Before setup is completed, anyone who can read the bootstrap file and reach the instance can attempt to sign in with `admin` privileges. In addition, Sonatype notes that **before anonymous access is configured**, the system may allow unauthenticated requests to **read repository contents**. Therefore:

- Expose the UI only over a controlled management network during bootstrap; use HTTPS when accessing over a network.
- Restrict OS and Kubernetes permissions on the `admin.password` file.
- Complete the password change and anonymous access decision **before adding internal artifacts or opening access to users/CI**.
- Do not treat a reachable UI as proof that security configuration is complete.

## 2. Confirm the UI Address and Target Instance

In a test installation, the Nexus UI is often accessed at `http://localhost:8081/`. In internal or production deployments, an organization may configure a hostname, HTTPS, ingress, and reverse proxy, for example:

```text
https://nexus.example.internal/
```

The path above is only an **example**, not a real address. Before signing in:

1. Verify the hostname, port, TLS certificate, and route provided by the operations team.
2. Verify that this is the intended environment (`staging`, `production`) and target Nexus version.
3. Ensure Nexus has finished starting up; a prematurely rendered UI or a reverse proxy returning `502/503` does not indicate the application is ready.
4. Check that the page or header shows **Sign in**; button placement varies by UI.
5. Do not enter the administrative password into an unencrypted HTTP UI over a network where traffic could be intercepted. Loopback connections are acceptable in an isolated lab environment; production should use valid HTTPS.

For identification, record the **URL, environment, version/build, and deployment type** in the handover log; never record the password.

## 3. Locate the Initial Password by Deployment Type

### 3.1. Native Linux Installation

Confirm the configured data directory; the default path **may** be:

```text
/opt/sonatype-work/nexus3/admin.password
```

The path above is illustrative; some installations place `sonatype-work/nexus3` alongside the extracted install directory, while other systems use a custom path. Read the file from a **trusted administrative terminal** using an authorized account:

```bash
# Replace the path with the system's actual $data-dir.
test -f /opt/sonatype-work/nexus3/admin.password &&
  cat /opt/sonatype-work/nexus3/admin.password
```

If the file is owned by the `nexus` service user, use appropriate granted privileges (for example, a controlled `sudo -u nexus` session); **do not run `chmod 777` or make the entire data directory public** just to read the file. The `cat` command prints the password to the screen; avoid screen recording, copying it into tickets, enabling session recording that captures secrets, or pasting it into chat.

Checking the file with `test -f` only confirms that the path exists. If the file is missing, verify the correct `$data-dir` and instance state before concluding there is an error.

### 3.2. Official Docker Image

With the `sonatype/nexus3` Docker image, the data directory is normally `/nexus-data`. While the container is running:

```bash
# "nexus" is an example container name; replace with the actual name.
docker exec nexus test -f /nexus-data/admin.password
docker exec -it nexus cat /nexus-data/admin.password
```

Prerequisites:

- The container has been running long enough for Nexus to generate the bootstrap password.
- The operator is authorized to access the Docker daemon/container.
- Data in `/nexus-data` is backed by a persistent volume so configuration, accounts, and artifacts survive restarts.

**Do not** treat recreating a container against existing data as a **fresh installation**: post-setup accounts and passwords remain in the existing data store. Deleting the volume to "get the default password back" can wipe out all repositories, metadata, and configuration.

### 3.3. Kubernetes

Identify the exact namespace, Pod, and mount path. If the Pod is running, you can run:

```bash
# Example: namespace repo-system, pod nexus-0; replace with actual values.
kubectl exec -n repo-system pod/nexus-0 -- \
  test -f /nexus-data/admin.password

kubectl exec -n repo-system -it pod/nexus-0 -- \
  cat /nexus-data/admin.password
```

For multi-container Pods, select the right container with `-c <container-name>`. In multi-node/HA deployments with shared data, follow that deployment's bootstrap configuration; do not assume every Pod generates its own password.

`kubectl exec` is a sensitive privilege. Grant it only to deployment owners, and avoid copying the password into a Kubernetes ConfigMap, `values.yaml` file, pipeline log, or plaintext secret in Git.

### 3.4. Windows

On Windows, verify the exact **data directory** from the service/installer configuration before running PowerShell:

```powershell
# Illustrative example: replace D:\nexus-data with the actual data directory.
$passwordFile = 'D:\nexus-data\admin.password'
Test-Path -LiteralPath $passwordFile -PathType Leaf
Get-Content -LiteralPath $passwordFile
```

Do not guess the data directory from the `nexus.exe` installation folder. The account running the Windows Service and the PowerShell logon account may have different permission scopes. Treat the password printed in the terminal as a secret.

### 3.5. Existing or Upgraded Installations

On an instance that has already completed onboarding, `admin.password` may **no longer exist**. That is not evidence that the application is broken or that Nexus generated a new password on its own. Once changed, the `admin` account must sign in with the managed password; if administrative access is genuinely lost, follow the Sonatype-supported recovery procedure for **the exact database type and version**.

**Never** delete the `db` or `blobs` directories, wipe the `/nexus-data` volume, or reinitialize a production instance just to obtain a bootstrap password. That data holds repositories, policies, and accounts.

## 4. First Sign-In and Completing the Setup Wizard

On a fresh self-hosted instance, the typical sequence is:

1. Open the verified Nexus URL in a trusted browser.
2. Select **Sign in** and enter username **`admin`**.
3. Enter the random password retrieved from `$data-dir/admin.password`.
4. After authentication, Nexus displays the **onboarding/setup wizard**. Follow the prompt to change the administrative password.
5. Create a new password that meets organizational policy, confirm it, and complete the password change step.
6. Decide on **Anonymous Access** according to access requirements. On systems storing internal artifacts, anonymous access is typically disabled or restricted to a very narrow role.
7. Finish the wizard; sign out and sign back in with the **new password** to verify.

Some versions/UIs allow changing the password via the administration API; for initial setup, using the UI lets the operator verify the anonymous configuration step as well. When automating via API, consult the **instance's own API Reference/Swagger** to verify the endpoint, required permissions, and version rather than hardcoding an old API path across releases.

### How Should You Choose the New Admin Password?

Use a **unique, long, random** password generated by your organization's password manager or secret management system; check the instance's password validator policy. Do not use project names, hostnames, birthdates, `admin123`, an LDAP password, or the same secret across staging and production.

Password lifecycle management:

| Stage | Handling | Evidence |
|---|---|---|
| Bootstrap | Retrieve password once from `admin.password`, restrict access | Operator and timestamp, **never record the value** |
| Password change | Use supported UI/API, create a new independent secret | Successful operation result |
| Storage | Store secret in an authorized vault/password manager | Record ID or owning group, **never screenshot the value** |
| Verification | Sign out and sign back in with the new password | Able to access permitted admin functions |
| Operations | Use `admin` only when needed; issue dedicated accounts/roles for daily work | List of authorized users/groups |
| Incident recovery | Follow official recovery procedures, back up before any data changes | Incident record and recovery outcome |

**Do not call APIs with passwords placed directly on the command line**, such as `curl -u admin:<password>` or request bodies containing passwords in shell history, as they can leak via terminal history, process listings, or pipeline logs.

## 5. Updating Default Administrative Profile Information

Changing the password is the most urgent step, but it does not finish updating default information. The `admin` account also has preconfigured first name, last name, and email fields. Sonatype recommends **replacing the default admin email** with an organization-managed address.

### Update Name and Email

After signing in:

1. Open the **Account / Profile** menu from the user icon in the upper-right area (exact placement depends on the UI).
2. Review **First Name**, **Last Name**, and **Email**.
3. Replace the default email with an operations group or on-call team address that receives notifications, for example `nexus-ops@example.internal` (**illustrative** address).
4. Update the display name if needed and save changes.
5. Reopen the profile to confirm the changes persisted.

This email should align with operational workflows and be monitored by someone who handles incidents. Entering a valid email **does not mean** Nexus can already send mail. If you want email notifications and email-based recovery flows, an administrator must also configure SMTP and send a test message per the documentation for the running version.

### Does "Replacing the Default Admin Account" Mean Renaming the Username?

**Distinguish three different actions:**

| Action | Meaning | How to Handle |
|---|---|---|
| Change `admin` password | Invalidates the bootstrap password | Mandatory immediately during bootstrap |
| Change `admin` name/email | Updates contact and profile identification | Edit in Account or Users UI |
| Use a different username for administrators | Avoids using `admin` for routine individual actions | Create dedicated users or integrate an IdP, assign appropriate roles, and test |

User ID is the login identifier; editing **First Name/Last Name** does not change the `admin` username. Do not assume you can rename the default ID directly by editing the database. If you want a different admin username, create a **new account** through supported functionality, assign roles according to responsibility, verify sign-in succeeds, and only then adjust how the `admin` account is used.

Sonatype recommends protecting the `admin` account as a **fallback/break-glass** account when external authentication systems (LDAP, SAML, OIDC, etc.) experience an outage. Disabling or deleting this account requires a tested recovery plan and should not be a default initial-setup step.

## 6. Deciding Anonymous Access During Onboarding

**Anonymous Access** determines whether unauthenticated users can view the UI, search, or download artifacts. In self-hosted Nexus Repository, the default `nx-anonymous` role can include **read** and **browse** permissions across many repositories. Therefore, if you plan to store internal Maven packages, private npm packages, or production Docker images, **do not leave public read enabled by default without analyzing requirements**.

| Usage Model | Recommended Decision | Implications to Handle |
|---|---|---|
| Internal artifacts / proprietary source | **Disable anonymous** instance-wide | Maven/npm/Docker clients need appropriate credentials or tokens |
| Some public packages, others private | Enable only if policy allows; **narrow the anonymous role** to approved repositories | Test access per repository; do not use broad `*` wildcard roles |
| CI/CD-only registry | Disable anonymous; create dedicated read/publish service accounts | Pipelines must have secrets and roles configured before rollout |
| Isolated learning/lab environment | May allow trial read when no internal data is stored | Do not copy this configuration as-is to production |

Configuration location per Sonatype documentation:

- **Nexus One UI:** `Settings → Security → Anonymous Access`.
- **Classic UI:** `Settings → Anonymous Access`.

There, uncheck **Allow anonymous users to access the server** to disable it, then save. If anonymous access is permitted, review the user/role and `nx-anonymous` permissions; for Docker anonymous pull, specific realm and repository settings are also required. Modifying anonymous settings requires appropriate permissions, such as `nx-settings` read/update.

See [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html), [Access Control](https://help.sonatype.com/en/access-control.html), and [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).

### Verify Anonymous Access with Real Results

Prepare the **URL of an existing test artifact** in a repository you intend to protect, for example:

```bash
NEXUS_ASSET_URL="https://nexus.example.internal/repository/maven-private/com/example/demo/1.0.0/demo-1.0.0.pom"

# Do not supply -u, cookies, or an Authorization header.
curl --fail-with-body --silent --show-error \
  --output /dev/null \
  --write-out "HTTP=%{http_code}\n" \
  "$NEXUS_ASSET_URL"
```

**Note:** the `--fail-with-body` flag requires a curl version that supports it; you can omit this flag when you want to see the exact HTTP code without treating `401/403` as a shell error. A `401` or `403` status generally indicates an unauthorized request; `200` on protected content is a sign to investigate anonymous permissions/caching/proxy settings. `404` does not prove permissions are right if the asset URL is wrong. For intentionally public resources, `200` may be the intended outcome.

Test from a **session with no login cookies**, unlike opening the link in a browser where you are signed in as `admin`. For Docker, test with `docker pull` from an unauthenticated client against the corresponding registry hostname; UI access succeeding or failing does not fully represent Docker Registry V2 behavior.

## 7. Separating Administrators, Artifact Readers, and CI/CD Accounts

Only after securing `admin` should you configure identities for daily operations. Nexus supports authorization via **roles** and **privileges**; downloading or uploading artifacts does not require full system administration rights.

Examples:

| Identity | Purpose | Target Permissions | Where Used |
|---|---|---|---|
| Default `admin` | Bootstrap, emergency recovery | Full administration, secret kept in vault | Special administrative sessions only |
| Operational admin user | Create repos, roles, needed settings | Organization-controlled admin role | DevOps team |
| `ci-dependency-read` | Download dependencies | `read`/`browse` on permitted Maven/npm groups | Maven/Gradle/npm CI |
| `ci-maven-publish` | Publish JAR/POM | `add` (and `edit` only if truly required) on target **Maven hosted** | Maven release jobs |
| `ci-npm-publish` | Publish private npm | Appropriate write privileges on **npm hosted** | npm release jobs |
| `ci-docker-push` | Push images | Privileges on Docker hosted repo, Docker auth with proper realm | Image build/push jobs |
| `artifact-auditor` | Inspect artifacts, policies, metadata | Approved read-only privileges | Audit/inspection |

This is a **reference matrix**—you must check the privileges of your exact format/version rather than treating sample role names as built-in system roles. Some ecosystems require extra metadata or related action privileges for clients to work. Still, never assign `nx-admin` to CI just to work around a `403` error.

In Nexus Repository, common actions include `browse`, `read`, `add`, `edit`, and `delete`. **Component read** permissions differ from **repository configuration administration** permissions. Scope permissions to the **exact repository**, such as `maven-public` for reads and `maven-releases` for writes; avoid system-wide wildcard privileges just for quick setup.

For Maven/npm/Docker:

- **Hosted** is typically the target where CI **publishes/pushes** internal artifacts.
- **Proxy** typically caches an upstream registry.
- **Group** typically provides a unified **read** endpoint for developers and CI.

Do not place the `admin` account in `settings.xml`, `.npmrc`, `docker login` commands, or pipeline environment variables. Prefer dedicated service accounts/tokens stored in CI secret stores, scoped to the minimum permissions required for the job.

### Configuring External Authentication Integration

If the organization uses LDAP/SSO/IdP and your version/edition supports it:

1. Create/verify roles in the IdP, group mappings, and repository permissions in Nexus.
2. Test signing in with at least one operator account.
3. Test the intended actions: reading an artifact, viewing permitted configuration.
4. Define who manages account lifecycle, offboarding revocation, and recovery during an IdP outage.
5. Keep `admin` access in a protected break-glass procedure.

For accounts using an **external realm**, password changes are usually performed in the IdP; the local password-change screen may be unavailable. According to [Working with Your User Profile](https://help.sonatype.com/en/working-with-your-user-profile.html), changing a password from the user profile applies to the **local realm** with the `nx-userschangepw` privilege.

## 8. Verifying Sign-In and Password Changes After Onboarding

After the wizard finishes, perform an independent verification pass:

| Check | Expected Result | What If It Fails? |
|---|---|---|
| Sign out, then sign in as `admin` with the **new** password | Succeeds | Verify instance, realm, user status, and stored secret |
| Sign in with the old bootstrap password | Rejected | If still accepted, check another wizard/instance or an incomplete password change |
| Open Account/Profile | New name and email are saved | Check update permissions, validation, or unsaved form |
| Access a private asset while unauthenticated | Rejected | Review anonymous settings and role privileges |
| Read-only user downloads an artifact via group | Succeeds | Review `read` privilege, group members, credentials, and URL |
| Read-only user attempts upload to hosted | Rejected | If upload succeeds, permissions are broader than designed |
| CI service account publishes to a test hosted repo | Succeeds | Check privileges, deployment policy, format, and client config |
| Operational admin user performs role-appropriate tasks | Succeeds with no out-of-scope access | Adjust role/privileges |
| Recover admin access via vault/on-call owner | Authorized person can access | Fix secret management process before production |

Do not store old or new passwords in the report to "prove" they were changed. Record only **timestamp, responsible person, verification method, and pass/fail result**.

### Example Authenticated Read Verification

With the created read account, use `curl` in interactive password-prompt mode:

```bash
# Depending on curl, --user "ci-dependency-read" prompts for the password in the terminal.
# Do not put passwords in commands, and do not run interactively in non-interactive CI.
curl --silent --show-error \
  --user "ci-dependency-read" \
  --output /dev/null \
  --write-out "HTTP=%{http_code}\n" \
  "https://nexus.example.internal/repository/maven-public/com/example/demo/1.0.0/demo-1.0.0.pom"
```

A `200` on an **existing** asset, paired with `401/403` on the uncredentialed test, is initial evidence that access boundaries are right. Also test with real clients (`mvn`, `npm`, `docker`) to verify token configuration, registry URLs, and permission scope before CI/CD rollout.

## 9. Common First-Sign-In Issues

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `admin.password` not found | Nexus has not finished starting, reading wrong `$data-dir`, already onboarded, or storage mount mismatch | Check service/logs, data directory, volumes, and setup state; do not delete data |
| Password from file cannot sign in | Wrong instance, file belongs to a different data directory, password already changed, extra whitespace pasted | Verify URL/node/mount; if already set up, use current managed password |
| Browser shows `502/503` | Reverse proxy, upstream, or service not ready | Check backend, readiness, DNS/port/TLS, and application logs |
| Sign-in succeeds but UI lacks Admin access | Different user/role, stale token/cookie, signed into wrong instance | Sign out completely; verify username, roles, realm source, and version |
| Wizard does not appear | Instance already configured, different UI, session/cookie, or startup error | Determine whether instance is truly fresh or restored; check profile password change |
| Changed password but subsequent sign-in fails | Password manager did not save, changes unsaved, different realm, or multiple instances | Verify against secure records before performing a reset procedure |
| Anonymous can still download private artifacts | `nx-anonymous` permissions too broad, config unsaved, cache/reverse proxy, or public URL | Check Settings/Anonymous, roles, and test from a truly unauthenticated session |
| Disabling anonymous causes `401` in Maven/npm/Docker CI | CI previously relied on unauthenticated downloads | Create read accounts/tokens, update client configuration, and retest |
| `docker login` returns an error | Docker Bearer Token Realm not enabled, wrong registry hostname/port, TLS/connector, or permissions | Use the proper Docker registry endpoint; verify realm, TLS, and privileges |
| Profile email updated but notifications do not arrive | SMTP not configured or invalid recipient address | Configure mail server, run a test email, and check logs |
| Operational admin account cannot see Security | Not granted appropriate administrative role/privileges | Check user source, role mapping, and appropriate `nx-*` privileges |

### Distinguishing Authentication Failure from Insufficient Permissions

- `401 Unauthorized` usually points to invalid credentials, expired credentials, or the realm not recognizing the user.
- `403 Forbidden` usually indicates the request was identified/authenticated but lacks authorization.
- `404 Not Found` can mean a wrong URL/resource, or a resource-hiding policy at some proxy layer; do not conclude permissions are right solely from `404`.

When diagnosing, record **timestamp, redacted URL, username/realm, HTTP status, correlation logs, and Nexus version**. Never send passwords, tokens, cookies, Authorization headers, or full `.npmrc`/`config.json` files to support teams.

## 10. Forgot the `admin` Password After Setup

After onboarding is finished, the password in `admin.password` is not a long-term recovery mechanism. Recommended resolution order:

1. Check the password manager/vault and official handover records.
2. If a second active administrative account exists, use the **UI/API-supported password change/reset mechanism** under that account's permissions.
3. Verify the cause: user typo, locked/disabled account, disconnected external realm, or genuinely lost local credentials.
4. If no admin access remains, read Sonatype's [Reset the Admin Password](https://help.sonatype.com/en/reset-the-admin-password.html) for **your exact database and version**; ensure you have backups and a maintenance plan.
5. After recovery, immediately set a strong password, review roles, rotate any potentially affected tokens/secrets, and verify the break-glass access path.

**Do not edit the database directly using an arbitrary SQL snippet found online**: schemas differ across H2, PostgreSQL, and older releases, and recovery procedures may require stopping the application or database. On production, unprepared edits can corrupt accounts, authorization, or data. In particular, instructions that reset to an easily guessed temporary password are only an **intermediate step** that must be changed immediately upon signing in.

## 11. Follow-Up Tasks After Securing `admin`

Initial sign-in is only the first operational step; it does not automatically configure repositories. Afterward:

| Item | What to Prepare | Why It Relates to Admin Accounts |
|---|---|---|
| SMTP and admin email | Mail server, recipients, test send | Failure alerts and account recovery |
| TLS/reverse proxy | Trusted certificates, dedicated hostnames for Docker | Protects credentials and registry endpoints |
| Maven/npm/Docker repos | Separation of hosted/proxy/group and permissions | Gives build teams proper read/write paths |
| CI/CD service accounts | Vault/tokens, repository-scoped `read`/`add` roles | Avoids putting admin passwords in automation |
| Backup/restore | Covers data, database, blob stores, and relevant configs | Ensures accounts and roles can also be restored after an incident |
| Cleanup/retention | Separate policies for releases, snapshots, caches, images | Prevents loss of critical artifacts from uncontrolled admin/cleanup rights |
| Audit/logging | Track sign-ins and admin changes as supported by the system | Investigates anomalous access and privilege changes |
| Nexus upgrades | Backups, release notes, compatibility, and smoke tests | Avoids losing operational access after version/realm changes |

Finish access and permission configuration before broadening developer adoption. Cleanup policies, backups, and Docker registry setup should be tested separately in staging, and all rely on the access boundaries you just established.

## 12. Scenario Lab: Handing Over a New Nexus Instance

**Context:** The DevOps team installed self-hosted Nexus Repository 3 in staging using the official Docker image. Three artifact types are planned: internal Maven dependencies/JARs, private npm packages, and application Docker images. Developers may download artifacts, CI may only publish to the project's hosted repos, and users outside the internal network must not see artifacts.

**Tasks:**

1. Record the UI address, version, deployment type, and actual `$data-dir` path.
2. Locate `admin.password` from the right container and perform the first sign-in. Record the successful action **without recording the password**.
3. Complete the wizard: change the admin password, disable anonymous access, and update First/Last Name and contact email.
4. Create a separate operational admin account and a set of technical accounts with least-privilege roles. Do not copy `nx-admin` to every CI job.
5. Create or use appropriate test Maven/npm/Docker repositories; configure one job or tool that only **reads** and one job that only **publishes** to the staging hosted repo.
6. From an unauthenticated client, try downloading an existing internal asset; it must be rejected. From an account granted read permissions, the same asset must download successfully.
7. Confirm `admin` remains accessible via the secret stored in the vault with a designated owner responsible for protecting it.
8. Write the handover record using the template in Section 13.

**Acceptance Criteria:** Evidence exists that (a) the bootstrap password can no longer sign in, (b) the admin account/email is updated, (c) anonymous users cannot read private artifacts, (d) CI uses least-privilege credentials, and (e) administrative access can be recovered if IdP/CI fails.

## 13. Initial Administration Configuration Record Template

| Field | Value to Record |
|---|---|
| Environment and URL | `staging` / `https://nexus.example.internal/` (**example**) |
| Nexus version/edition | Actual build number and edition |
| Deployment type | Native / Docker / Kubernetes; `$data-dir` location |
| Operator | Authorized account or group name |
| Bootstrap password replaced | **PASS/FAIL**, timestamp; **do not record password value** |
| Admin secret stored | Vault record ID / owning group; **do not record secret** |
| Admin email updated | Approved official contact address |
| Anonymous Access | Disabled or Enabled-with-restricted-role; with rationale |
| Anonymous test | Sample asset URL, HTTP status, test timestamp |
| Admin re-sign-in test | PASS/FAIL, verified against the right instance |
| CI/developer roles | Approved users/roles, repositories, and permission scope |
| Maven/npm/Docker tests | Client, endpoint, action, and result |
| Recovery plan | Break-glass vault, backup, and accountable owner |
| Reviewer / date | Change control information |

### Pre-Launch Checklist Before Opening to Users

- [ ] Accessed the right instance and retrieved the bootstrap password from the right data directory.
- [ ] Signed in as `admin` and completed the setup wizard.
- [ ] Set a strong, unique password; verified the old bootstrap password is rejected.
- [ ] Stored the new password securely; not exposed in terminal recordings, Git, logs, or records.
- [ ] Updated administrative name/email and confirmed the contact channel has recipients.
- [ ] Decided anonymous access; if enabled, restricted the role and tested real access.
- [ ] Created and tested a dedicated operational account, read-only account, and minimal CI publish account.
- [ ] Verified Maven/npm/Docker access paths under different authentication states.
- [ ] Protected the `admin` account as a recovery path, accompanied by a backup/restore plan.
- [ ] Completed the verification record, accountable owner, and handover timestamp.

## 14. Self-Check Questions

1. Why might a new Nexus instance reject `admin123`, and where should you look for the first-time password?
2. A Nexus container is recreated while preserving the `/nexus-data` volume. Should you expect a new admin password to be generated? Why or why not?
3. Why must you still verify anonymous access after changing the admin password?
4. Does changing `admin`'s First Name/Last Name change the login username? What should you do if you want to use a different admin username for daily operations?
5. Why should `admin` and its password never be placed in `settings.xml`, `.npmrc`, or Docker push jobs?
6. How do you distinguish an unauthenticated user from an authenticated user who lacks upload permission on a Maven hosted repository?
7. If the admin password is lost and no second admin exists, what should you do before applying database modification instructions?
8. How would you verify that an internal npm package cannot be downloaded anonymously while CI can read it using an issued token?

## 15. Official Version-Specific References

- [Install Self-Hosted Nexus Repository — Post Install Checklist](https://help.sonatype.com/en/install-nexus-repository.html): `admin` account, `admin.password`, password change, anonymous access, email, SMTP, and backups.
- [Users](https://help.sonatype.com/en/users.html): `admin`/`anonymous` accounts, user management, active/disabled states, and roles.
- [Working with Your User Profile](https://help.sonatype.com/en/working-with-your-user-profile.html): updating name, email, and password for local accounts.
- [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html): new/classic UI paths, configuration, and anonymous user permissions.
- [Access Control](https://help.sonatype.com/en/access-control.html) and [Privileges](https://help.sonatype.com/en/privileges.html): least-privilege principles, repository and UI roles/privileges.
- [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html): realms/tokens and Docker client authentication methods.
- [Authentication](https://help.sonatype.com/en/authentication.html) and [User Tokens](https://help.sonatype.com/en/user-tokens.html): realm/token types and client credential provisioning.
- [Reset the Admin Password](https://help.sonatype.com/en/reset-the-admin-password.html): recovery procedure by database type when admin access is lost.
- [Nexus Repository REST API Reference](https://help.sonatype.com/en/api-reference.html): users, password change, and anonymous APIs; verify endpoints via the instance's Swagger UI.

**Key Takeaway:** Right after installing Nexus Repository, retrieve the initial password from the **exact `$data-dir/admin.password`**, sign in as `admin`, **change the password**, **update the administrative email**, **decide and test anonymous access**, and then provision dedicated accounts/roles for daily administration and CI/CD. Completing and verifying these steps forms the foundation for protecting Maven, npm, and Docker artifacts across your build and release pipelines.

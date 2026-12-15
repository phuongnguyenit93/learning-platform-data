# Creating the Initial Admin Account and Protecting Credentials

A new Keycloak system needs an entry point so operators can enter the Admin Console, create realms, and set up long-term administrative access. This entry point carries very broad privileges, so the lab must also include revoking it once a protected permanent access method is in place.

This lesson belongs to the **Lab Environment** chapter and walks through the lifecycle from bootstrap to an individual administrative account with MFA. The principles apply to shared identity systems, regardless of the language or framework of integrated applications.

## 1. Expected lab outcomes

Upon completion, learners will be able to:

- Create a temporary admin account for a new Keycloak environment.
- Enter a password without writing the literal value into a command saved in shell history.
- Sign in to the right Admin Console and the right administrative realm.
- Create a permanent admin account, grant permissions intentionally, and configure MFA.
- Verify the new account in an independent browser session.
- Revoke the temporary account and remove bootstrap configuration that is no longer needed.
- Distinguish initial bootstrap, password changes, and recovery of lost administrative access.

The sample environment is a Keycloak container running locally, publishing its port only on loopback. This is a lab; production systems require HTTPS, controlled administrative access paths, a durable database, and corresponding secret management processes.

## 2. Understanding the bootstrap account properly

### 2.1. The temporary account is a bridge to permanent administration

Current Keycloak releases with the bootstrap mechanism support creating a **temporary admin account**. This account is used for as long as needed to set up long-term administrative permissions, after which the operator must delete it; it does not expire and disappear automatically by default.

Startup bootstrap is used for initial creation when the `master` realm does not yet exist. If you need to recover a system that already has realms and has lost administrative access, you must use the supported recovery procedure rather than editing bootstrap variables and restarting. [Bootstrap and admin recovery guide](https://www.keycloak.org/server/bootstrap-admin-recovery).

Do not turn the bootstrap account into a shared team account. Every administrator needs a traceable identity; automated tasks need a separate principal and credentials tailored to the task.

### 2.2. Two different meanings of "temporary"

| Concept | Meaning | How to handle |
|---|---|---|
| Temporary admin account | Account created for bootstrapping or recovery | Finish setup, then delete the temporary account |
| Password with Temporary flag | Credential that forces the user to change it on next sign-in | Choose according to the initial password handoff workflow |

Turning off the `Temporary` flag on a password does not mean you have converted a bootstrap account into a permanent admin account. Conversely, a permanent account can still be issued a temporary password during initial account provisioning.

### 2.3. Creating a user and granting permissions are two steps

A user may be able to sign in to a realm without having administrative privileges. Permissions must come from roles or configured authorization mechanisms, and are checked by the server when administrative functions are called.

For example, user `phuong.platform-admin` created in `master` is not automatically permitted to manage every realm. Do not treat "sign-in succeeded" as proof that permissions were granted correctly.

## 3. Lab preparation and information not to record in reports

Requirements:

- A running container runtime on the lab machine.
- A chosen and tested Keycloak version; replace placeholders in commands with an actual tag or digest.
- Port `8080` on loopback not used by another service.
- A password manager or equivalent mechanism to generate and store lab-specific credentials.
- An OTP authenticator app or MFA method compatible with the chosen policy.

Resource names used throughout:

```text
Container: keycloak-admin-lab
Lab data volume: keycloak-admin-lab-data
Bootstrap user: bootstrap-lab
Permanent admin user: phuong.platform-admin
Lab URL: http://localhost:8080
Administrative realm in this lesson: master
```

These names are examples only. If a container or volume with the same name already exists, verify whether it belongs to this lab before acting; do not delete old resources just to clear a naming collision.

You may record in reports: image version, URL, username, timestamps of granting/revoking permissions, and verification results. Never record passwords, OTP codes, MFA enrollment QR codes, OTP seeds, session cookies, or admin tokens.

## 4. Step 1 — Generate a dedicated bootstrap credential

Create a long, hard-to-guess, unique password for the lab and store it in a password manager. Do not reuse passwords from personal accounts, permanent admin accounts, or common sample strings.

Avoid writing the actual value directly in commands like this:

```text
--env KC_BOOTSTRAP_ADMIN_PASSWORD=<password-written-inline>
```

A literal value can appear in shell history, screenshots, documentation, or command runner logs. The goal of the next step is to avoid placing that value directly into the shell command line; this does not make environment variables an absolute secret vault.

Do not send passwords over chat to "confirm it was created correctly." Verify by signing in and testing permissions, not by exposing credentials.

## 5. Step 2 — Start a new Keycloak instance with bootstrap variables

Keycloak supports `KC_BOOTSTRAP_ADMIN_USERNAME` and `KC_BOOTSTRAP_ADMIN_PASSWORD` for supplying initial credentials. With containers, this avoids relying on the local admin creation UI that is only permitted under local server access conditions. [Initial admin configuration guide](https://www.keycloak.org/server/configuration), [containers guide](https://www.keycloak.org/server/containers).

### 5.1. PowerShell example

The snippet below assumes the two bootstrap environment variables are not already in use for another task in the current shell. Replace `<TESTED_VERSION>` with an actual version before running.

```powershell
$bootstrapSecure = Read-Host 'Enter lab bootstrap password' -AsSecureString

try {
    $env:KC_BOOTSTRAP_ADMIN_USERNAME = 'bootstrap-lab'
    $env:KC_BOOTSTRAP_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new(
        '', $bootstrapSecure
    ).Password

    docker run --detach --name keycloak-admin-lab `
        --publish 127.0.0.1:8080:8080 `
        --mount type=volume,source=keycloak-admin-lab-data,target=/opt/keycloak/data `
        --env KC_BOOTSTRAP_ADMIN_USERNAME `
        --env KC_BOOTSTRAP_ADMIN_PASSWORD `
        quay.io/keycloak/keycloak:<TESTED_VERSION> start-dev

    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to initialize lab Keycloak container'
    }
}
finally {
    Remove-Item Env:\KC_BOOTSTRAP_ADMIN_USERNAME -ErrorAction SilentlyContinue
    Remove-Item Env:\KC_BOOTSTRAP_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    Remove-Variable bootstrapSecure -ErrorAction SilentlyContinue
}
```

How to read the example:

- `Read-Host -AsSecureString` does not echo the typed content as plain text in the terminal.
- Docker reads the existing variables by name; the password is not written literally into shell arguments.
- To pass via environment variables, the value is still converted to a plaintext string in the process. This is not a guarantee that every copy is scrubbed from memory.
- `finally` removes the variables from the shell after the operation, even if an error occurs.
- `127.0.0.1:8080:8080` restricts the lab port to loopback on the container host.
- The named volume preserves lab data across container replacements; it does not turn the development DB into a production design.

### 5.2. Removing variables from the shell does not mean the secret is gone

Environment variables of the created container can still remain in configuration managed by the container runtime. Anyone with runtime administration privileges can read sensitive data via container inspection mechanisms or host access.

Therefore:

- Do not include raw `docker inspect` output in reports.
- Do not grant Docker or host admin privileges to people who do not need them.
- After bootstrapping, replace the container with a configuration that omits bootstrap credentials if the environment will continue to be used.
- Revoke the temporary account in Keycloak; deleting a variable does not automatically revoke an account already stored in the DB.

In production, use the deployment platform's secret injection mechanism and control read access accordingly. Never put secrets into images, repositories, or shared Compose files.

### 5.3. Confirm startup without leaking information

You can check the status and logs of the exact lab container:

```powershell
docker ps --filter name=keycloak-admin-lab
docker logs --tail 100 keycloak-admin-lab
```

There is no need to enable dumping the entire environment to see if the server is up. When reading logs, look for DB errors, data directory write permissions, or configuration issues; do not expect logs to print passwords for comparison.

If the volume already contains the `master` realm from a previous run, this is no longer a fresh bootstrap. Do not assume changing the two environment variables will change the existing admin's password.

## 6. Step 3 — Sign in to the right Admin Console

Open:

```text
http://localhost:8080/admin/
```

Sign in with the bootstrap user and the password you entered. Confirm:

1. The URL belongs to your lab on your machine.
2. The UI is in the `master` realm context as expected.
3. The signed-in user is the bootstrap account.
4. If the version displays a temporary-account banner/label, read its meaning properly and continue with the replacement plan.

`master` is a critical administrative realm in this model. Application realms should be created and managed in separate scopes; do not place all learners and learning apps inside `master` just for convenience. [Administration and master realm guide](https://www.keycloak.org/docs/latest/server_admin/).

Button names and locations in the console may vary by version. When the UI changes, focus on the resource being managed: which realm the user belongs to, which credential, and which role mapping; do not click blindly following an old screenshot while ignoring context.

## 7. Step 4 — Create a permanent administrator

The lab needs a permanent account with system-wide administrative privileges to replace bootstrap. This is the specific purpose of this account; it is not a rule to grant the same privilege level to every operator.

### 7.1. Create the user in the administrative realm

In the `master` realm:

1. Open the users list and create a new user.
2. Set a username reflecting an individual identity, such as `phuong.platform-admin`.
3. Fill in required fields according to lab policy.
4. Enable the account and save.
5. Verify the ID, username, and realm of the newly created user before granting permissions.

Do not use a shared account named `admin` for all team members. When everyone uses the same credential, auditing actions and revoking an individual's access become hard to do accurately.

### 7.2. Set up the initial credential

In the new user's credentials section, set a password using the supported workflow. There are two different scenarios:

- Creating an account for yourself in a lab: you can set the permanent password you generated and stored separately.
- Provisioning an account for someone else: apply an appropriate handoff and password-change requirement workflow; do not use a shared password for the whole team.

The permanent user's password must differ from the bootstrap password. If the account uses an IdP or a passwordless method under a different design, verify that login path and its corresponding recovery path; do not assume a local password is always required.

### 7.3. Assign permissions with the right scope

To create a system-wide administrator in the lab's `master` model, assign the `master` realm role `admin` to the chosen user. This role carries very broad privileges; Keycloak documentation describes a user with the `admin` role as a superuser permitted to manage all realms. [Master realm administrative permissions](https://www.keycloak.org/docs/26.4.7/server_admin/index.html).

When working with role mappings:

- Confirm you are editing the right user.
- Distinguish realm roles from client roles.
- Do not select a role with the same name belonging to another client just because search results look similar.
- Re-check the assigned role and understand its effective permission scope.

In real systems, someone who only manages users of one realm should receive permissions matching that role and scope. A system-wide privileged account should not be the default choice for routine support work.

## 8. Step 5 — Enroll and verify MFA

Even strong passwords can be exposed through phishing, compromised devices, or accidental sharing. Identity administration requires an additional authentication factor or strong method suited to the risk.

### 8.1. Prepare the policy before enrollment

Determine which methods the environment supports, such as OTP or WebAuthn. For OTP, the workflow typically involves requiring OTP configuration for the user and completing enrollment with an authenticator app.

You can use an appropriate required action, such as `Configure OTP`, to prompt the user to enroll. However, **having an MFA credential** and **the sign-in flow actually enforcing MFA** are two separate things that must be verified individually.

Another flow or broker path may behave differently. Do not simply see a QR code scanned successfully and conclude that all admin login paths are protected.

### 8.2. Enroll with the new account

Perform this in the permanent administrator's own sign-in session:

1. Go through the prompt to enroll the chosen method.
2. For OTP, add the account to the authenticator app and confirm with a valid code.
3. Name the device if the UI supports it for easier management later.
4. Complete enrollment and store recovery details according to policy.

The OTP QR code or seed allows generating future codes; they are long-term secrets. Never include QR screenshots in reports, ticketing systems, or shared study materials.

Currently displayed OTP codes must also never be sent to support staff. Successful verification must occur on the system's screen at the right URL, not by asking someone else to enter a code on your behalf.

### 8.3. Verify in an independent session

Keep the bootstrap session open until the new account has been verified. Then open a private window or another browser profile:

1. Navigate to the exact lab's Admin Console.
2. Sign in as `phuong.platform-admin`.
3. Confirm the flow prompts for the additional factor according to policy.
4. Confirm you can perform an appropriate administrative read operation.
5. Verify the user displayed in the session is the new account, not bootstrap silently signed back in via SSO.

Do not rely on a new tab in the same browser session as sole proof, because SSO cookies can be reused. Nor do you need to modify critical data to prove access; an appropriately scoped read operation is usually sufficient for initial verification.

## 9. Step 6 — Revoke the bootstrap account

Only perform this after the permanent account and MFA have been independently verified.

From the permanent administrator's session:

1. Locate the exact bootstrap user in `master`.
2. Cross-check username and account details to avoid deleting the wrong account.
3. Terminate the temporary account's sessions using the supported capability.
4. Delete the bootstrap account following the environment's procedure.
5. Check the user list again and attempt a fresh login as bootstrap in a separate session.

The expected outcome is that the temporary account can no longer create a new admin login session. Do not assume a revocation action will immediately invalidate every token already issued everywhere; session management and token lifetimes must still be understood according to policy.

### 9.1. Clean up the container configuration that holds bootstrap credentials

The lab example uses a separate volume so the container can be replaced while keeping data. After confirming the exact resource names and verifying the permanent account works, you can stop and remove **the specific lab container**, keeping the data volume intact:

```powershell
docker stop keycloak-admin-lab
docker rm keycloak-admin-lab
```

Then recreate the container with the same image and the same volume, without passing bootstrap variables:

```powershell
docker run --detach --name keycloak-admin-lab `
    --publish 127.0.0.1:8080:8080 `
    --mount type=volume,source=keycloak-admin-lab-data,target=/opt/keycloak/data `
    quay.io/keycloak/keycloak:<TESTED_VERSION> start-dev
```

This is a disruptive operation in a single-instance lab. Do not run that exact procedure in production; production requires a controlled workload and configuration rollout plan.

After recreating it, sign in with the permanent account and confirm the data is intact. If the account disappeared, check whether the right volume is mounted and the right DB is used; do not bulk-recreate accounts to mask a data issue.

Do not run commands that prune all containers or delete all volumes on the machine. The volume containing current lab data should be kept until you intentionally finish and no longer need the data.

### 9.2. Four distinct actions when finishing bootstrap

```mermaid
flowchart TD
    B[Bootstrap created initial access] --> P[Create permanent admin]
    P --> M[Enroll and verify MFA]
    M --> V[Test login in independent session]
    V --> A[Revoke bootstrap account and sessions]
    A --> C[Remove bootstrap secret from deployment config]
    C --> R[Record evidence without secrets]
```

Do not skip revoking the account just because you removed environment variables. Likewise, do not skip cleaning the configuration just because the user was deleted.

## 10. Protecting credentials after completing the lab

### 10.1. Separate principals by purpose

| Principal | Purpose | Principle |
|---|---|---|
| Temporary bootstrap | Initial setup | Revoke after completion |
| Individual administrator | One person's work | Separate identity, MFA, and appropriate permissions |
| Automation account | A specific administrative task | Dedicated credentials and permissions, with a clear lifecycle |
| Emergency recovery account | Recovery when normal paths fail | Access-controlled and tested according to procedure |

Do not let scripts use an individual administrator's password. Scripts should not depend on whether a person changes their password or MFA device.

### 10.2. Where to store and where secrets must not appear

Credentials must be kept in an appropriate secret or password manager, with restricted access and a rotation process if exposure is suspected.

Avoid common leak paths:

- Real values in `.env`, Compose files, or committed manifests.
- Passwords in script arguments logged by CI systems.
- Screenshots of credential tabs, OTP QR codes, or clipboards holding secrets.
- Unsanitized environment/container inspection outputs.
- Admin tool configuration files containing still-valid tokens.

Admin tokens and session cookies are also credentials. Do not merely redact passwords while leaving `Authorization` headers intact in shared logs.

### 10.3. Network access and HTTPS

The local lab uses HTTP on loopback to limit scope. When users or administrators access over a network, HTTPS and properly controlled administrative paths are required.

A dedicated administrative hostname is only one part of URL configuration. Network rules and reverse proxy rules must be checked for both the console and the Admin REST API. You must also ensure the server trusts proxy headers only from controlled paths, preventing clients from bypassing the proxy to send forged headers.

## 11. When passwords are forgotten or admin access is lost

### 11.1. When a valid administrator still exists

If an admin account with sufficient permissions still exists, use the permitted admin or credential-recovery workflow. Before resetting MFA for someone else, verify identity according to policy; do not treat a message claiming to be the account owner as sufficient.

Recovery may include resetting credentials or requiring re-enrollment of factors. Afterwards, review sessions and signs of anomalous usage if account compromise is suspected.

### 11.2. When no working administrative path remains

Keycloak provides a dedicated `bootstrap-admin` command to create a temporary recovery account. The procedure requires stopping all Keycloak nodes before running and using the configuration, especially the DB, corresponding to the system being recovered. [Official bootstrap and recovery procedure](https://www.keycloak.org/server/bootstrap-admin-recovery).

Interactive command form to identify the tool, not a direct copy-paste guide for every deployment:

```text
bin/kc.sh bootstrap-admin user
```

On Windows distributions, use the corresponding `.bat` script. For containers or Kubernetes, stopping instances and running the tool with the matching image/configuration must be included in the operational plan.

If the realm enforces an authentication mechanism that a user-type temporary account cannot satisfy, official documentation also describes a temporary service account option. Choose based on the actual state, and never disable MFA for the entire realm just to make a quick attempt.

After recovery, re-establish the permanent admin path, verify it, and delete the temporary principal. Never edit DB tables directly to manually create users or bypass credential checks when supported recovery mechanisms exist.

## 12. Common errors and how to isolate them

| Symptom | What to check |
|---|---|
| New bootstrap password cannot sign in | Does the DB/volume have old data and `master` already exists? |
| Still signs in as bootstrap when opening a new tab | SSO cookie is still used; try an independent browser profile |
| New user signs in but has no permissions | Is it the right realm and is the role mapping effective? |
| Scanned OTP but login does not ask for OTP | Does the admin flow require that factor and is an old session being reused? |
| OTP codes always rejected | Do the seed/account, device clock, and OTP policy match? |
| Recreating container lost the permanent user | Is the right volume or target DB attached? |
| Cleared shell variables but container inspect still shows bootstrap env | Variables were saved in container config at creation time |
| Deleted temporary account and nobody can administer anymore | The permission verification step for the permanent account was skipped |
| Account named `admin` cannot administer | Username does not grant permissions; check roles and scope |

Do not repeatedly guess passwords. Doing so can trigger brute-force protection policies and make it harder to distinguish credential errors from a locked/restricted account state.

When requesting support, provide the version, realm, sanitized URL, error type, and timestamp. Never send passwords, OTP codes, or tokens for support personnel to try on your behalf.

## 13. Completion criteria and evidence

The lab is considered complete when there is sufficient evidence containing no secrets:

| Criterion | Appropriate evidence |
|---|---|
| Correct environment and version | Image tag/digest and loopback URL |
| Bootstrap used for its intended purpose | Temporary account name, creation and revocation timestamps |
| Permanent admin works | Username and login result in a separate session |
| Permissions granted intentionally | Realm, assigned role, and expected scope |
| MFA actually used | Result of factor-prompt check, without seeds or codes |
| Bootstrap revoked | Temporary user no longer exists and cannot start a new sign-in |
| Config free of bootstrap credentials | Presence/absence check of variable names, without printing values |
| Data persists across container replacement | Permanent account still works with the same volume |

Simply creating an admin and stopping there only completes the doorway step. Protecting credentials requires verifying the long-term account, revoking the temporary bridge, and controlling copies of credentials in the deployment environment.

## 14. Self-check questions

1. Why is changing `KC_BOOTSTRAP_ADMIN_PASSWORD` not a way to reset passwords for all existing admins?
2. How does a temporary admin account differ from a password with the Temporary flag?
3. Why does deleting environment variables in the shell not remove secrets from an already created container?
4. Why must you test the permanent account in an independent browser session before revoking bootstrap?
5. After successfully enrolling OTP, what verification is still missing before concluding the admin flow enforces MFA?
6. Does a user who can sign in to `master` automatically have permission to manage every realm?
7. When admin access is lost, why must all nodes be stopped and the exact DB used before running the recovery tool?
8. What data besides passwords must be redacted when sharing logs or lab screenshots?
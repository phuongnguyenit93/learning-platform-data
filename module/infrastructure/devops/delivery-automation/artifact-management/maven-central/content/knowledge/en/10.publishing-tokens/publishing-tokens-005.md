# Storing Tokens in CI Secret Stores Instead of Source Code or POM

A JVM library release pipeline must authenticate with the service receiving the release. For Maven Central, publishers typically use a user token generated for the publishing account in the Central Portal. If a token is placed into the POM, build scripts, Git, or CI logs, anyone able to read those places can try to use the credential to act under the publisher's identity.

For example, a team puts the Central token directly into the POM so the release workflow runs on developer machines. The POM gets committed, cloned into forks, or packaged with sources. The token can leak even when the JAR does not contain source code. **Publishing credentials must be kept in the CI/CD secret store and granted only to trusted release jobs at the moment needed.**

This lesson belongs to the **Publishing Tokens** chapter, focusing on managing tokens for Maven Central publishing workflows: distinguishing tokens from other secrets, storing in a secret store, passing to Maven/Gradle without writing into source, restricting jobs permitted to use them, rotating/revoking, and handling credential exposure incidents.

## 1. What Is a Publishing Token and What Does It Protect?

A publishing token is a credential allowing a tool or pipeline to authenticate with the publishing service. In the Maven Central workflow, publishers can create a user token in the Central Portal and configure publishing tools to use the corresponding credentials per current guidelines.

A token must be treated like a password: anyone possessing the token and corresponding permissions can act on behalf of the publisher. Therefore, protecting a token means protecting **the right to publish artifacts**, not merely protecting a string of characters.

### 1.1. Distinguishing Credential Types

| Component | What Is It Used For? | Appropriate Storage Place |
|---|---|---|
| Central Portal user token | Authenticating the publisher when submitting/publishing bundles to Central | CI secret store or secret manager |
| Portal account password | Signing in to the user account | Password manager; never use instead of token in pipelines |
| GPG/PGP private key | Signing artifacts so consumers can verify signatures | Secret store or key management system |
| Signing key passphrase | Unlocking the private key during signing | Secret store, separated from the key file |
| Internal repository credentials | Uploading artifacts to Nexus/Artifactory or other repos | Separate secret store per environment/repository |
| Dependency read credentials | Accessing private repositories during build | Secret store or consumer environment configuration |

These credentials serve different purposes. A Central token does not replace a PGP signing key; a signing key does not grant upload rights; a Portal account password should not be placed in the POM for automated publisher use.

### 1.2. Secure Token Usage Flow

~~~mermaid
flowchart TD
    A["Admin creates token<br/>in Central Portal"] --> B["Store token in CI secret store"]
    B --> C["Release event from trusted tag/branch"]
    C --> D["CI provides token to publish job"]
    D --> E["Publisher authenticates and submits bundle"]
    E --> F["Monitor Central status"]
    F --> G["Verify release with clean consumer"]
    D --> H["End job and discard temporary environment"]
~~~

The token only needs to exist within the scope of the release process. Developers do not need to copy tokens into the source repository to run unit tests, and consumers do not need to know the publisher's token to download public artifacts.

## 2. Storing Tokens in CI/CD Secret Stores

Common CI/CD platforms provide secret stores at repository, project, organization, or environment levels. Examples include GitHub Actions Secrets, GitLab CI/CD Variables, Jenkins Credentials, and cloud platform secret managers.

Names differ, yet the goal is the same: **keep secret values out of source code and grant them only to authorized jobs**.

### 2.1. Creating Dedicated Secrets for Publishers

After generating a user token in the Central Portal per account workflow:

1. Copy token values into the CI/CD secret management UI.
2. Name variables clearly by purpose, for example CENTRAL_USERNAME and CENTRAL_PASSWORD if the tool expects a username/password pair.
3. Store at the narrowest scope needed by the release pipeline: a protected environment or repository.
4. Configure secret read permissions only for the appropriate publishing job.
5. Never paste tokens into issues, chat, wikis, tickets, or config files in the repository.

Variable names are examples; use the names and format required by your configured publishing plugin. If Central Portal or the publishing tool changes how credentials are supplied, follow current documentation and update mappings in the secret store.

### 2.2. Choosing Secret Scope

| Scope | When Appropriate? | Things to Note |
|---|---|---|
| Organization/group | Multiple authorized repositories publish together | Restrict access by repository/environment if the platform supports it |
| Repository/project | One specific project has a publish pipeline | Avoid granting access to workflows that do not need to publish |
| Protected environment | Only release jobs after protection/approval conditions | Can require reviewers or restrict branches/tags |
| Runner secret injection | Supply values at job runtime | Avoid writing to files or persistent logs |

Not every platform supports the same granularity of authorization. If the secret store only has a broad scope, add workflow conditions, protected branches/tags, environment approvals, and repository permissions to restrict which jobs can receive secrets.

### 2.3. Using Appropriate Automation Identities

If multiple people use personal accounts to publish, tracing who created or used a token becomes harder. When organizational processes allow, use a clearly governed publisher/automation identity with a designated owner and handover procedure.

Do not create many tokens arbitrarily without owners. Each token should have a purpose, usage location, owner, and review date. If the service does not support fine-grained per-action permissions, restrict where the token enters pipelines and who administers the publishing account.

## 3. Never Store Tokens in Source Code, POM, or Build Files

### 3.1. Bad Configuration: Writing Credentials Directly in the POM

~~~xml
<properties>
    <central.username>publisher-user</central.username>
    <central.password>actual-secret-value</central.password>
</properties>
~~~

The POM is normally committed, reviewed, preserved in Git history, downloaded, and may be packaged inside artifacts. A secret placed in a property is still an exposed secret; renaming the tag does not make it safer.

Also never put tokens into URLs:

~~~text
https://publisher-user:actual-secret-value@some-repository.example/upload
~~~

URLs can appear in logs, error messages, proxy settings, shell history, or diagnostic info.

### 3.2. Bad Configuration: Embedding Tokens in Scripts

Never hardcode credentials in publish.sh, build.gradle, committed gradle.properties, or PowerShell scripts. All such files can end up in Git, artifacts, caches, and logs.

Avoid the following practices:

- Typing tokens directly after password flags on the command line.
- Using echo or Write-Host to print tokens while debugging.
- Placing tokens in default variables of POM or Gradle.
- Writing tokens into a .env file and committing it.
- Creating a settings file containing tokens in the workspace and uploading that file as an artifact.
- Passing tokens as command-line arguments when the tool supports reading from environment/secret stores.

Command-line arguments can be recorded in process listings, shell history, CI logs, or diagnostic data. Prefer credential mechanisms supported by the tool and supplied via environment/secret manager.

### 3.3. Ignore Files Do Not Replace Secret Stores

Adding settings.xml, .env, or key files to .gitignore only prevents some accidental commits. It does not protect files from other users on the same machine, backups, logs, artifact uploads, malware, or shared runners.

Files containing secrets should exist only when truly needed, for a short time, and with appropriate read/write permissions. For pipelines, prefer direct secret injection from the CI/CD platform and ephemeral runner environments.

## 4. Supplying Tokens to Maven Without Writing Them into the POM

Maven typically reads repository credentials from settings.xml via a server with an id matching the publisher configuration. Environment variables supplied by CI can populate credentials.

Example snippet of a runner's settings.xml:

~~~xml
<settings>
    <servers>
        <server>
            <id>central-publishing</id>
            <username>${env.CENTRAL_USERNAME}</username>
            <password>${env.CENTRAL_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

The two placeholders in the example represent environment expressions Maven settings is configured to read:

- Username: `${env.CENTRAL_USERNAME}`
- Password: `${env.CENTRAL_PASSWORD}`

Real values come from the CI secret store, not the source repository. The ID central-publishing is only an example: it must match the server ID used by your publishing plugin/tool. Do not assume every Central plugin uses the same default ID.

### 4.1. Providing Environment Variables in a Release Job

An illustrative GitHub Actions style workflow:

~~~yaml
jobs:
  publish:
    if: startsWith(github.ref, 'refs/tags/')
    environment: maven-central-release
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4

      - name: Verify
        run: ./mvnw --batch-mode clean verify

      - name: Publish
        run: ./mvnw --batch-mode -Ppublish <publisher-goal>
        env:
          CENTRAL_USERNAME: ${{ secrets.CENTRAL_USERNAME }}
          CENTRAL_PASSWORD: ${{ secrets.CENTRAL_PASSWORD }}
~~~

The two placeholders in the env section represent platform secret-reference expressions, such as `${{ secrets.CENTRAL_USERNAME }}` and `${{ secrets.CENTRAL_PASSWORD }}` in GitHub Actions. Configure them only in the publishing job, not at workflow/global level if other jobs do not need them.

publisher-goal is a placeholder for the Central Publishing plugin/workflow goal your project uses. The Central Publishing Portal workflow may submit deployment bundles and track publishing in its own way; do not replace the placeholder with an arbitrary Maven Deploy Plugin command if that plugin is not configured to work with the Portal.

The example only illustrates how to pass secrets, not a complete workflow for every repository. Pin actions per your organization's supply-chain policy, protect release tags/branches, and configure environment approvals when needed.

### 4.2. Tokens Are Not Needed in Routine Jobs

The following jobs typically do not need a Central token:

- Compiling and unit testing on pull requests.
- Formatting, linting, and static analysis checks.
- Dependency tree inspection.
- Generating Javadoc or checking unpublished POMs.
- Consumer tests downloading an existing public release from Maven Central.

Only the job performing publish needs upload credentials. Splitting jobs reduces how often secrets are placed onto runners and limits the impact if a routine build step is compromised.

## 5. Supplying Credentials to Gradle When Publishing to a Maven-Compatible Repository

If a project uses Gradle to publish to a remote Maven repository supporting that protocol, credentials can be read from the environment:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "companyReleases"
            url = uri("https://artifacts.example.org/repository/releases/")
            credentials {
                username = System.getenv("REPO_USERNAME")
                password = System.getenv("REPO_PASSWORD")
            }
        }
    }
}
~~~

The URL and variable names in the example are illustrative only. The CI secret store supplies REPO_USERNAME/REPO_PASSWORD to the publish job; never place real values in build.gradle.kts.

With Maven Central, use a compatible Central Publishing plugin/workflow and configure the exact token type the plugin requires. **Do not assume Central Portal is a standard Maven repository upload merely because Gradle can declare a Maven repository.** Check current plugin documentation for credentials, endpoints, and bundle submission mechanisms.

If using Gradle properties, never commit files containing secrets. You can use project properties mapped from the environment or a secret provider; verify tasks/logs do not print values when configuration fails.

## 6. Protecting Jobs Permitted to Read Secrets

Storing tokens in a secret store only solves where they live. The pipeline must still restrict **when and which code runs in a job permitted to read tokens**.

### 6.1. Publish Only from Trusted Sources

Key principles:

- Publish only from protected release tags or branches.
- Review and merge source code before creating a release.
- Restrict permissions to create/modify release tags.
- Never grant Central secrets to jobs processing pull requests from forks or unreviewed code.
- Require protected environment approval before a job receives credentials if manual control is needed.
- Scope CI platform token and repository permissions to the minimum required.

A workflow may be triggered by pull request events from forks. Platforms typically restrict secrets in that context, yet do not rely on a blanket assumption: inspect triggers, permissions, checkouts, and environment policies of your platform.

Avoid configuring pull_request_target and checking out/running untrusted code with publishing secrets. That pattern can cause a privileged workflow to execute code controlled by outsiders.

### 6.2. Separating Build and Publish

~~~mermaid
flowchart TD
    A["Pull request / commit"] --> B["Build, test, audit POM"]
    B --> C["Verification results"]
    C --> D["Protected release tag"]
    D --> E["Protected publish job"]
    E --> F["Receive token from CI secret store"]
    F --> G["Publish and verify Central"]
~~~

The build/test job receives no token. The publish job runs only after the release is verified and has secret access. If passing artifacts from the build job to the publish job, ensure those artifacts are bound to the confirmed commit/tag and cannot be swapped by untrusted inputs.

### 6.3. Runner and Action Permissions

- Prefer ephemeral or isolated runners for publishing.
- Restrict runner filesystem, network, and token permissions as needed.
- Pin actions/plugins to reviewed versions; for external actions, consider pinning commit SHAs per organizational policy.
- Never run scripts downloaded from untrusted sources in jobs that received a Central token.
- Do not reuse a release runner whose workspace held credentials for unrelated jobs.
- Delete temporary files and terminate the runner after publishing.

## 7. Preventing Tokens from Appearing in Logs, Artifacts, and Caches

CI secret masking is an assistive layer, not a guarantee that every encoded/transformed form of a token is masked. If a token is concatenated, encoded, split, or appears in a stack trace in another format, masking may fail to recognize it.

### 7.1. Do Not Enable Overly Verbose Logging When Secrets Are Present

Avoid enabling shell tracing (set -x, PowerShell verbose command echo) or Maven debug (-X) in steps holding credentials unless strictly necessary. Some plugins may log requests/configurations; check plugin behavior beforehand and keep logging at the minimum needed.

Do not run:

~~~bash
echo "$CENTRAL_PASSWORD"
env
printenv
mvn -X deploy
~~~

These commands can expose the environment or diagnostic data. If investigating an authentication failure, log the server ID name, sanitized endpoint, HTTP status code, and task state; never print username/password or Authorization headers.

### 7.2. Be Careful with Temporary Config Files

If CI generates settings.xml from secrets:

- Create the file in the runner's temporary directory or a protected workspace.
- Set read permissions solely for the job account if supported by the OS.
- Never upload the settings file to artifacts, caches, or logs.
- Delete the file after publishing in a cleanup step that always runs when the job ends.
- Use ephemeral runners so files do not persist across jobs.
- Never include that file in a Docker build context or image layer.

If Maven supports reading credentials directly from the environment via settings interpolation, that avoids writing a file containing substituted secret values. Verify Maven/plugin compatibility in your actual environment.

### 7.3. Inspecting Logs and Output Artifacts

Before saving release logs or uploading build artifacts, verify:

- No tokens, passwords, or authorization headers.
- No rendered settings.xml containing credentials.
- No .env files, key files, or private key copies.
- No debug dumps containing sensitive configs.
- Published POM/JARs contain no credentials or URLs with credentials.

If logs must be retained for auditing, store them in a system with access control and proper retention. Release logs must still be handled as operational data that might contain sensitive details.

## 8. Separating Publishing Tokens from Artifact Signing Keys

Maven Central releases may require PGP/GPG signatures for published files per current procedures. Central tokens and signing keys serve different functions:

- Central token authenticates the publisher with the publishing service.
- Private key generates digital signatures for artifacts.
- Passphrase protects the private key when used.
- Public key is distributed so consumers or verification systems can verify signatures.

Do not store a private key in the repository merely because it is encrypted with a passphrase placed alongside it. If CI needs to sign, supply the private key and passphrase via a secret manager or organization-approved key management mechanism, granted only to the signing/publishing job.

When possible, use a dedicated key for release operations, managing its fingerprint, expiration/rotation policy, and revocation procedure. Do not share a single private key file across multiple teams without clear ownership and access control.

Protecting tokens does not replace protecting signing keys; compromising one does not automatically compromise the other, yet either can jeopardize the provenance and trustworthiness of releases.

## 9. Rotating and Revoking Tokens

Tokens can leak, owners can leave the organization, account permissions can change, or security policy can require periodic rotation. Establish a lifecycle management process instead of creating a token once and forgetting it.

### 9.1. Controlled Rotation Workflow

1. Identify pipelines, repositories, environments, and plugins using the old token.
2. Create a replacement token per Central Portal workflow and approved permissions.
3. Update the secret store with the new token.
4. Run an authentication/publish verification safely on an authorized release or a non-publishing check step.
5. Confirm jobs use the new token and no longer depend on the old token.
6. Revoke the old token in the Portal.
7. Record the timestamp, operator, and rotation results.

Do not revoke the old token before knowing the new token is updated everywhere needed if doing so would disrupt an approved release. Conversely, if the old token shows signs of exposure, prioritize immediate revocation and handle pipeline disruption afterward.

### 9.2. When Must You Revoke Immediately?

- Token appeared in a commit or pull request.
- Token was printed to public logs or widely downloadable artifacts.
- Someone no longer authorized to publish still possesses the token.
- Signs of anomalous publishing or unrecognized logins.
- A runner or machine permitted to read the token was compromised.
- Uncertain where the token resides or who can access it.

Deleting a token from a new commit does not revoke an exposed credential. If a token entered Git history, mirrors, forks, caches, or logs, assume others may have copied it.

## 10. Incident Handling When a Token Leaks

When a token is suspected of exposure, act in order:

1. **Revoke the token** in Central Portal or wherever the credential was issued.
2. **Create a new token** if the publisher still needs to release, updating the secret store within a controlled scope.
3. **Check release history** and account activity to detect unauthorized deployments.
4. **Audit leak locations**: Git history, pull requests, CI logs, artifacts, caches, temporary files, runners, and clones.
5. **Delete or restrict access** to logs/artifacts containing secrets per incident procedures, without treating deletion as a substitute for revocation.
6. **Inspect workflows** to determine why the secret was accessed/printed and add measures to prevent recurrence.
7. **Document the incident**: discovery time, scope, revoked token, affected releases, and remediation actions.

If an unfamiliar release is discovered, do not unilaterally delete or replace published artifacts without assessing impact. Record the GAV, Portal status, and related evidence; follow release/incident handling procedures aligned with Central and your organization.

### 10.1. If the Token Entered Git

- Revoke the token first.
- Create a new token and update the secret store.
- Audit commits, tags, forks, mirrors, and clones.
- Git history may be cleaned per organizational process, yet rewriting history cannot guarantee every copy has disappeared.
- Add secret scanning and review rules to prevent recurrence.

**Never consider a token safe merely because the repository was switched to private or the commit was deleted.**

## 11. Verifying Pipelines Without Exposing Tokens

Workflows can be verified across layers:

| Verification Layer | How to Do It | What Not to Do |
|---|---|---|
| POM/build | Run compile, tests, effective POM, and dependency audit | Grant Central token to pull requests |
| Secret mapping | Verify variable names and server ID match configuration | Print secret values to logs |
| Job permissions | Verify protected tags/environments, triggers, and runner permissions | Grant token at workflow level to every job |
| Authentication | Run tool-supported checks with new credentials | Use real tokens in echo commands or debug dumps |
| Publish | Submit bundle via configured publisher, monitor status | Assume mvn deploy always equals Central publish |
| Consumer verification | Use public GAV from a clean runner | Grant upload tokens to read-only consumers |
| Cleanup | Confirm temp files and runners terminate per policy | Save settings/private keys into caches or artifacts |

A release job should fail early if secrets are missing, server IDs are wrong, or execution is unauthorized. Error messages should point to the variable name/server ID or authentication step, never printing secret values.

### 11.1. Checklist for Pipeline Reviewers

- [ ] Token resides only in a protected secret store.
- [ ] Publish job runs only from trusted tags/branches.
- [ ] Secrets are not granted to pull requests from forks or workflows running unreviewed code.
- [ ] Routine build/test jobs do not receive tokens.
- [ ] Credentials are passed via publisher-supported mechanisms, never hardcoded in POM/scripts.
- [ ] Server ID in Maven settings matches plugin configuration.
- [ ] No commands print the environment, shell tracing, or sensitive debug logs.
- [ ] Temporary settings/key files are not uploaded into artifacts/caches.
- [ ] There is a person/team owning the token and a rotation/revocation process.
- [ ] Consumer verification does not use tokens with upload permissions.

## 12. Scenario Exercise

A team has a release workflow for the order-client library as follows:

- The POM contains property central.password.
- Developers commit the POM to Git for everyone to share.
- The workflow runs on every pull request and invokes the publisher plugin.
- Logs enable Maven -X for debugging.
- The PGP key and passphrase sit in the same workspace directory.
- The token has never been rotated since creation.

Identify the risks and propose fixes:

1. Which credential must be revoked immediately if the POM was pushed to remote?
2. Which credentials should the secret store hold and how should they be separated?
3. Which job needs the Central token? May pull requests from forks receive the token?
4. How must Maven settings.xml configuration change so no real values exist in source?
5. How should -X logs and key files in the workspace be handled?
6. What steps belong in the token rotation and post-fix release verification workflow?

**Hint:** Revoke the committed token first, create a new token, and update the secret store. Separate the Portal token, signing key, and passphrase. Only release jobs from trusted tags/branches receive credentials. Disable sensitive debug/echo, never upload settings/keys into artifacts/caches, use ephemeral runners, and verify the publisher through a safe workflow. After publishing, check Central status and download the GAV with a consumer lacking upload rights.

For public JVM libraries, publishing tokens are part of release access control. **Storing tokens in CI secret stores, granting them only to trusted release jobs, keeping them out of source code/POMs, and maintaining clear rotation/revocation procedures** helps teams reduce unauthorized release risk, protect artifact provenance, and sustain a secure Maven Central workflow.

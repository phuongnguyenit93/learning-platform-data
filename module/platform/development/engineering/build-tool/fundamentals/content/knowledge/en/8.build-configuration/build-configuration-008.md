# Separating Secrets from Configuration Stored in the Code Repository

A Java project requires many types of configuration to compile, test, package, and run: repository URLs, profile names, service ports, database names, API keys, passwords, and login credentials. Some values can be shared openly in the repository; others may only be used by a specific individual, environment, or deployment system.

If a password, token, or private key is committed to Git, that information can be copied to every machine that has cloned the repository, CI systems, backups, and commit history. Removing the value from a file in a later commit does not erase it from earlier history. Therefore, design configuration so that source code and shared config files hold only non-sensitive information, while secrets are supplied from a secure environment at build or runtime.

## 1. Distinguishing Regular Configuration from Secrets

Configuration describes how an application or build tool operates. Not every configuration value is a secret.

| Value Type | Examples | Usually Appropriate Management |
| --- | --- | --- |
| Shared, non-sensitive configuration | Profile names, default ports, relative paths, task names | Can be stored in the repository |
| Environment configuration | Service hosts, database names, API URLs | Can be stored as templates or supplied per environment |
| Authentication credentials | Passwords, API keys, access tokens, client secrets | Store in a secret manager or CI secret vault |
| Cryptographic keys | Private keys, signing keys, encryption keys | Store in a key management system or access-controlled secret vault |
| Identity credentials | Service accounts, login credentials | Store only where authorized and protected by appropriate policies |

An internal repository URL may be non-sensitive, whereas a token used to access that repository is sensitive. A database name can be shared in sample config, whereas the database password must never enter source code.

Classify values by the potential harm if exposed. A string not labeled `password` can still be a secret—for example, a connection string containing embedded credentials, a URL with a token in its query string, or a certificate file bundled with a private key.

## 2. Why Must Secrets Not Be Stored in the Repository?

Git is designed to preserve change history. Once a secret is committed, it can appear in:

- The current commit and historical commits.
- Other branches, tags, and pull requests.
- Clones on team members' machines.
- CI caches, logs, or backups.
- Forks or copies created by others.

Even a private repository has multiple copies and multiple people or services with access. Private visibility does not turn a repository into a safe password vault.

Example of what not to do:

    public class DatabaseConfig {
        private static final String USER = "app_user";
        private static final String PASSWORD = "real-password-here";
    }

Do not place secrets directly inside:

- Java code, properties files, or YAML files.
- `build.gradle`, `build.gradle.kts`, `pom.xml`.
- Build scripts, deploy scripts, or Dockerfiles.
- Committed test files.
- READMEs, command examples, or documentation guides.
- CI config files with hard-coded secret values.

Source code should read secrets from an externally supplied source. The repository only stores variable names, configuration structure, and setup instructions.

## 3. Using Secret-Free Template Configuration Files

A common pattern is committing a template file with the required property names and illustrative placeholder values. Each developer or environment creates an actual config file from that template.

For example, the repository might include:

    .env.example
    application.example.properties

Contents of `.env.example`:

    APP_ENV=development
    DB_HOST=localhost
    DB_PORT=5432
    DB_NAME=product_app
    DB_USER=replace-me
    DB_PASSWORD=
    SERVICE_API_KEY=

The template file states only variable names and non-sensitive values. Never copy a production password into an example, even after changing a few characters. Placeholder values should make it clear that users must supply their own credentials.

Local config files created from templates may be named `.env` or `application-local.properties`. If those files contain secrets, ignore them with Git:

    # Local secrets and environment overrides
    .env
    .env.*
    !.env.example
    application-local.properties

These rules allow tracking `.env.example` while ignoring real environment files matching the chosen patterns. Adjust patterns to fit your project layout; avoid overly broad rules that accidentally ignore shared config files.

### Setup Instructions

The README should instruct:

1. Copy the template file to the local filename the application reads.
2. Fill in values issued by an administrator or secret manager.
3. Never commit the local file after populating secrets.
4. Choose the right profile and config source for the active environment.
5. Revoke and reissue credentials if exposure is detected.

Template files show newcomers which values the application needs without sharing real values.

## 4. Reading Secrets from Environment Variables in Java

Environment variables are a common way to pass sensitive configuration into a process at runtime. Source code reads the variable name, while the value is supplied by the terminal, CI system, or deployment platform.

Example:

    public final class DatabaseConfig {
        private DatabaseConfig() {
        }

        public static String requiredEnv(String name) {
            String value = System.getenv(name);
            if (value == null || value.isBlank()) {
                throw new IllegalStateException(
                    "Required environment variable is missing: " + name
                );
            }
            return value;
        }
    }

Another class can retrieve the credentials:

    String dbUser = DatabaseConfig.requiredEnv("DB_USER");
    String dbPassword = DatabaseConfig.requiredEnv("DB_PASSWORD");

The variable names are stored in source code, while actual values never need to appear in the repository.

### Setting Environment Variables

In PowerShell, you can set variables in the current terminal session:

    $env:DB_USER = "app_user"
    $env:DB_PASSWORD = "value-provided-locally"
    ./gradlew run

In Bash-style shells:

    export DB_USER="app_user"
    export DB_PASSWORD="value-provided-locally"
    ./gradlew run

These examples merely illustrate how values are passed. Never use real passwords in committed scripts, publicly shared commands, or terminal screenshots. Environment variables are often inherited by child processes and can leak through diagnostic tools, environment dumps, or logs if an application prints its full environment. Therefore, provide only the variables needed by that specific process and never log them.

### Checking Configuration Without Printing Values

When diagnosing missing configuration, report only the variable name or present/missing status:

    if (System.getenv("SERVICE_API_KEY") == null) {
        System.err.println("SERVICE_API_KEY is not configured");
    }

Do not write:

    System.out.println(System.getenv("SERVICE_API_KEY"));

Printing values to logs can cause secrets to be persisted in CI, centralized logging, or error-tracking systems.

## 5. Separating Application Runtime Config from Build Config

An application needs credentials to connect to databases or external services. Build tools may also need credentials to download dependencies from private repositories or publish artifacts. These two purposes should be configured separately.

Examples:

- The application reads `DB_PASSWORD` at runtime.
- Gradle or Maven reads `REPOSITORY_TOKEN` when downloading or publishing artifacts.
- CI provides the corresponding variables only to the jobs that use them.

Do not grant an administrative token to the application, test tasks, and publish tasks alike when each component only needs narrower permissions. Separating credentials by purpose limits blast radius if a single process or log is compromised.

### Gradle: Retrieving Values from Providers

In `build.gradle.kts`, credentials can be read from environment variables:

    repositories {
        maven {
            url = uri("https://packages.example.invalid/maven")
            credentials {
                username = providers.environmentVariable("REPO_USER").orNull
                password = providers.environmentVariable("REPO_PASSWORD").orNull
            }
        }
    }

This is an example repository configuration; the URL uses an illustrative domain. Credentials are supplied outside the build script. Never write real usernames or passwords directly inside `build.gradle.kts`.

If the project uses a Gradle property, read it via a provider:

    val signingKey = providers.gradleProperty("signingKey")

Do not store secret values in `gradle.properties` at the repository root. You can supply Gradle properties from the `gradle.properties` file in the Gradle user home directory or from a CI-managed source. Files in the user home directory sit outside the repository, though filesystem permissions on the machine still need protection.

### Maven: Placing Credentials in `settings.xml`

Maven separates project configuration in `pom.xml` from personal or environment configuration in `settings.xml`. Server authentication credentials are typically placed in the `servers` section of `settings.xml` and linked to a repository by matching the `id` value.

Example local `settings.xml` file:

    <settings>
      <servers>
        <server>
          <id>internal-repository</id>
          <username>local-user-placeholder</username>
          <password>local-password-placeholder</password>
        </server>
      </servers>
    </settings>

Place the user file at the account's Maven settings location, usually `~/.m2/settings.xml`. Do not commit this file containing credentials. In `pom.xml`, the repository configuration references the matching `id` without containing any password.

Maven supports password encryption in `settings`. That mechanism helps avoid storing plaintext passwords in the settings file, but it should not be treated as a secret manager or absolute protection: anyone with sufficient access to the machine and related files may be able to decrypt it. For CI and shared environments, prefer fetching credentials from a controlled secret vault and generating temporary secure configuration when needed.

## 6. Storing Secrets in CI/CD Systems

CI/CD frequently requires credentials to fetch private dependencies, sign artifacts, push images, or deploy. Never place those values into workflow YAML or build scripts as hard-coded strings.

Typical workflow:

1. Create secrets in the CI system's secrets management store.
2. Restrict read permissions to the specific repository, environment, branch, or workflow that needs them.
3. Pass secrets only to the jobs and steps that require them.
4. Never print values or enable debug modes that could expose sensitive contents.
5. Revoke or rotate secrets on a schedule and whenever an incident occurs.

An example workflow can reference a secret configured in the CI system:

    steps:
      - name: Publish package
        env:
          REPO_USER: ${{ secrets.REPO_USER }}
          REPO_PASSWORD: ${{ secrets.REPO_PASSWORD }}
        run: ./gradlew publish

The snippet above uses GitHub Actions syntax for illustration. Secret names are references only; values must be created in the repository or environment secrets store. Never store real values in workflow files.

CI log masking is an extra safety layer, not a license to print secrets. Transformed, encoded, split, or concatenated values might evade log filters. Design scripts so they never emit secrets in the first place.

### Scope of Access Permissions

Not every job needs all secrets. Examples:

- Unit test jobs generally do not need production credentials.
- Jobs fetching private dependencies only need read permissions.
- Publish jobs need write permissions to the registry.
- Deploy jobs should only have permission to deploy to their designated environment.

Separate permissions by job, use short-lived tokens where supported by the platform, and avoid sharing a single token across many pipelines.

## 7. Avoid Passing Secrets via Command Line and Logs

A seemingly convenient approach is passing a password directly in an argument:

    ./gradlew publish -PrepoPassword=real-secret

Or:

    mvn deploy -DrepoPassword=real-secret

Do not do this. Command-line arguments can appear in shell history, process listings, CI logs, or diagnostic dumps. They can also end up saved in scripts or docs if someone copies the command verbatim.

Prefer environment variables supplied by CI or the OS, a secret manager, or a private config file with restricted permissions. Regardless of the source, avoid:

- Printing all environment variables.
- Enabling HTTP or debug logging that includes `Authorization` headers.
- Printing full connection strings.
- Including secrets in exception messages.
- Writing credentials into test reports.
- Storing secrets inside build caches or shared artifacts.

If you need to diagnose a request, log the sanitized endpoint, status code, and correlation ID rather than headers or tokens.

## 8. Using `.gitignore` Properly

A `.gitignore` file can prevent untracked local configuration files from being added to the repository.

Example:

    # Local environment files
    .env
    .env.*
    !.env.example

    # Local application configuration
    application-local.properties
    application-secret.yml

    # Local build credentials
    gradle.properties

The last rule is only appropriate if the project does not need to commit a shared `gradle.properties`. If the repository needs that file for non-sensitive settings, ignore a more specific local file or place secrets in the Gradle user home directory.

Some config files may hold both shared settings and secrets. In that case, split them into:

- A template or default config file that can be committed.
- A local file holding private values, which is ignored.
- Secrets supplied from CI or a secret manager when needed.

### Checking Whether a File Is Ignored

Verify that a rule matches:

    git check-ignore -v .env

Inspect status including ignored files:

    git status --short --ignored

Note that `.gitignore` does not stop tracking a file that has already been committed. If a file is already in the Git index, adding an ignore rule does not remove it from tracking history.

To stop tracking a file while keeping the local copy:

    git rm --cached application-local.properties

Then check `git status` and commit the change. The file is removed from subsequent repository versions, though it remains in older commit history. If the file contained a real secret, handle it as a secret exposure incident rather than relying solely on `.gitignore`.

## 9. If a Secret Has Already Been Committed or Pushed to Remote

Treat a committed secret as compromised, even if the repository is private or the commit only existed briefly.

Remediation steps should begin by invalidating the old value:

1. Revoke the token, change the password, or rotate the exposed key.
2. Issue new credentials with the minimum required permissions.
3. Update secret managers, CI, and runtime environments to use the new value.
4. Identify everywhere the secret appeared: commits, branches, tags, pull requests, logs, artifacts, caches, forks, and clones.
5. Remove the value from current files and add ignore rules or move to external configuration.
6. If policy requires, coordinate rewriting Git history to purge sensitive data, then notify anyone with clones to re-synchronize.
7. Run secret scanning and re-audit sources that might hold copies.

Removing a secret in a new commit does not remove it from older commits. Rewriting history can reduce exposure from the main repository, but it cannot delete independent clones already pulled by others. Therefore, revoking or rotating credentials is the top priority; cleaning history is a supplementary step.

Do not continue using the old token while waiting to clean history. If the secret had broad access, audit for unusual activity during the window in which it may have been exposed.

## 10. Does Encrypting Config Files Solve the Problem?

Encryption can be useful when storing or sharing certain sensitive configuration, but you must consider who holds the decryption key and where.

If the repository holds an encrypted file while the decryption key is committed to the same repository, anyone with repository access has both pieces and can decrypt it. In that case, encryption provides no meaningful security boundary.

A more sound design is:

- Store encrypted config files where sharing is permitted if needed.
- Keep the decryption key in an independent secret manager or key management system.
- Grant decryption permission only to people or jobs that truly need it.
- Document how to rotate keys and handle team member departures.

For many projects, committing encrypted secret files is unnecessary. Using the CI platform's or deployment environment's secret manager is simpler and easier to govern.

## 11. Rules for Protecting Secrets in Build and Runtime

### Never Let Secrets Appear in Build Outputs

Build tasks can create JARs, reports, manifests, metadata, or packaged config files. Verify that credentials are not copied into artifacts. Do not place passwords in default resources or build properties recorded in manifests.

If a task needs a secret to sign artifacts, use it only during the signing step and do not write the value into outputs. Check logs to ensure the signing command does not print keys or passwords.

### Do Not Use Production Secrets in Unit Tests

Unit tests should use mock data and test doubles. Integration tests may require real services in a test environment, but credentials should be provisioned specifically for that environment with restricted permissions and data. Never use production accounts merely to run tests.

### Keep Configuration Safe Per Environment

Local, CI, staging, and production normally have different hosts, databases, and credentials. Variable names can stay consistent while values are supplied by each environment.

Example:

    DB_HOST
    DB_NAME
    DB_USER
    DB_PASSWORD

The application reads the same set of variable names, while the deployment platform supplies the appropriate values for the running environment. This avoids editing source code just to move from local to staging or production.

### Limit Permissions and Lifetimes

Every secret should have:

- An owner or responsible team.
- A clear purpose.
- Least-privilege scope.
- An expiration or rotation schedule.
- A revocation procedure when exposed or no longer needed.

A package-read token should not have permission to delete repositories. Test credentials should not have permission to write production data. Limiting permissions reduces impact if a secret leaks.

## 12. Example of a Secure Repository Structure

A Java project can be organized as follows:

    product-app/
      .gitignore
      README.md
      pom.xml
      src/
        main/
          java/
          resources/
            application.properties
        test/
          java/
          resources/
      config/
        application.example.properties
      local/
        application-local.properties

In this example:

- `README.md` explains how to set up and run the application.
- `application.example.properties` contains property names and illustrative values, with no secrets.
- `application-local.properties` holds machine-specific values and is ignored by `.gitignore`.
- `application.properties` contains non-sensitive default config or references to environment variables.
- CI injects secrets into the exact steps that need them.

If a `local` directory inside the repository is unnecessary, users can create local files outside the source tree. What matters is that the application has clear rules for loading configuration and never accidentally packages local files into artifacts.

## 13. Checking for Secrets Before Committing

Before committing, review the actual diffs rather than relying solely on file name status:

    git status --short
    git diff --cached

Inspect staged files, especially:

- Properties, YAML, JSON, and XML files.
- Shell scripts, PowerShell scripts, and build scripts.
- CI workflows.
- IDE configuration files.
- Documentation and command examples.
- Certificates, keys, and deployment configs.

You can integrate secret scanning into pre-commit hooks, CI, or repository hosting platforms. Scanners help detect strings matching known token, private key, or credential patterns. They do not replace proper configuration design and do not guarantee catching every secret.

If a scanner flags a suspicious value, verify whether it is a real secret through a secure process. Never paste suspicious values into public issues or team chats to ask about them.

## 14. Onboarding Workflow for New Team Members

A new team member should be able to clone the repository and set up their environment without receiving a config file containing everyone's passwords from a teammate.

Recommended workflow:

1. Clone the repository and read `README`.
2. Identify the environment variables or configuration properties listed in template files.
3. Request access through the team's identity management process.
4. Create local configuration or log into the secret manager per instructions.
5. Supply values only to the process or environment that needs them.
6. Run the build and tests using least-privilege credentials.
7. Check `git status` to ensure local files and secrets are not staged.

Never send passwords via commits, group chats, or widely shared documents. Use your organization's approved provisioning and secret-sharing channels.

## 15. Common Mistakes

### Renaming a Secret to a Config Property While Still Committing the Value

Moving a password from Java code into `application.properties` does not solve the problem if the properties file is still committed with the real password. Separate the value from managed files.

### Removing a Secret Only from the Latest Version

A commit deleting a line does not erase older versions. Revoke the secret and address history, logs, artifacts, or copies according to incident response procedures.

### Thinking a Private Repository Is a Safe Place for Secrets

Private repositories are still accessed by many people, services, and clones. Use a dedicated secret management system.

### Printing Secrets to Verify Configuration

You do not need to print a password to confirm it was loaded. Log only present or missing status, and mask sensitive data in logs.

### Using One High-Privilege Token Across All Environments

A token shared across local, CI, and production widens the blast radius. Separate by environment and purpose, and limit permissions and lifetimes.

### Treating `.gitignore` as a Way to Delete Committed Data

`.gitignore` only ignores untracked files. Already-committed files remain in history until handled separately; exposed secrets must be revoked.

## 16. Principles for Secure Configuration Organization

Maintainable and secure configuration typically follows these principles:

- Commit configuration structure, variable names, non-sensitive defaults, and template files.
- Supply secrets from a secret manager, environment variables, or access-restricted local files.
- Separate build configuration from runtime configuration and separate credentials by purpose.
- Never put secrets in source code, build scripts, command-line arguments, logs, or artifacts.
- Limit permissions, scope, and lifetime of each credential.
- Use secret scanning and inspect diffs before committing.
- Rotate immediately upon signs of exposure; cleaning history is supplementary.

The goal is for the repository to hold enough information for anyone to understand and reproduce the build workflow, while only authorized people or processes can obtain secret values. When configuration is properly separated, the exact same source code can run in local, CI, staging, and production using distinct credentials without editing or recommitting code.

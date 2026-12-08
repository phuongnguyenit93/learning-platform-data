# Passing Credentials to Release Tasks via Environment

## Objective

A release workflow often needs to log into a server to upload artifacts, run remote deployment commands, or sign JARs with a keystore. Information such as usernames, passwords, tokens, private key paths, and passphrases is sensitive data. If written directly into build.xml or committed properties files, secrets can leak through Git history, CI logs, backups, or repository read permissions.

Apache Ant can read values from the process environment and pass them to task attributes. This lets the buildfile keep release configuration in source control while receiving credentials from the runtime environment.

The workflow should be organized as follows:

1. The CI system or operator supplies environment variables to the Ant process.
2. Ant loads environment variables into properties using the property task.
3. A target validates that required information has been provided.
4. Release tasks receive values through the appropriate username, password, keyfile, passphrase, storepass, or token attributes.
5. The build signs and transfers artifacts without printing secret values to logs.
6. The CI system revokes or expires credentials after the release job.

Remember that environment variables separate secrets from the buildfile, but environment variables themselves are not a secret vault. Combine them with your CI secret store, least-privilege permissions, and short lifetimes.

## 1. Distinguishing Release Configuration and Credentials

Not every value in a buildfile is a secret. Separate ordinary configuration from credentials.

| Data type | Example | Suitable place |
|---|---|---|
| Non-sensitive configuration | Environment name, release version, artifact name, target directory | build.xml or release.properties |
| Routing information | Hostname, SSH port, repository URL | build.xml or environment config |
| Account names | Upload username, signing alias | Environment variable or managed configuration |
| Passwords and tokens | SSH password, FTP password, API token | CI secret store, then injected into environment |
| Private keys | SSH private key, keystore | Secret file or secret manager, with restricted permissions |
| Passphrases | Password protecting private key or keystore | Secret store, injected when the job runs |

For example, release.properties can hold non-sensitive values:

~~~properties
release.name=sample-app
release.version=2.4.0
release.host=release.example.org
release.directory=/srv/releases/sample-app
~~~

Do not place RELEASE_PASSWORD, DEPLOY_TOKEN, SIGNING_STOREPASS, or private keys into this file if it lives in the repository. Sensitive values should be supplied separately by the CI environment or the system's secret management mechanism.

## 2. Loading Environment Variables Into Ant Properties

### 2.1. property environment Syntax

The property task has an environment attribute. Its value is the prefix Ant uses to name properties created from environment variables:

~~~xml
<property environment="env"/>
~~~

Once executed, Ant can reference the RELEASE_USER environment variable via the property:

~~~text
${env.RELEASE_USER}
~~~

Similarly:

| Environment variable | Ant property |
|---|---|
| RELEASE_USER | env.RELEASE_USER |
| RELEASE_PASSWORD | env.RELEASE_PASSWORD |
| DEPLOY_HOST | env.DEPLOY_HOST |
| DEPLOY_TOKEN | env.DEPLOY_TOKEN |
| SIGNING_STOREPASS | env.SIGNING_STOREPASS |
| SSH_KNOWN_HOSTS | env.SSH_KNOWN_HOSTS |

The prefix env is a convention chosen by the buildfile. Another name such as secrets or releaseEnv can be used, but pick one consistent name across the entire project.

### 2.2. Using Properties in Tasks

After loading the environment, values can be passed directly to task attributes:

~~~xml
<property environment="env"/>

<sshexec host="${env.DEPLOY_HOST}"
         username="${env.DEPLOY_USER}"
         password="${env.DEPLOY_PASSWORD}"
         command="mkdir -p /srv/releases"
         trust="false"
         knownhosts="${env.SSH_KNOWN_HOSTS}"/>
~~~

The buildfile contains no real password. When Ant runs, property expressions are substituted with values from the process environment.

Do not write echo tasks to print values of env.DEPLOY_PASSWORD or env.DEPLOY_TOKEN. If diagnostics are needed, print only present/missing status or the name of the missing variable.

### 2.3. Ant Loads All Environment Variables

The property task with environment="env" creates properties for every environment variable Ant can read, not just selected RELEASE_* variables. Therefore:

- Do not use echoproperties to print all properties in release jobs.
- Do not enable debug or verbose without understanding what data tasks may write to logs.
- Do not directly print properties prefixed with env.
- Reference only the exact variables needed in release targets.

If you only need to pass a single variable to an external program via the exec task, you can use a nested env element inside exec to pass that variable to the child process. This avoids creating global properties for all environment variables.

### 2.4. Case Sensitivity Between Environment Variables and Ant Properties

Ant property names are case-sensitive. On some operating systems, environment variable names are case-insensitive, yet Ant may still create properties using the exact casing returned by the system.

For example, on Windows, the system variable Path may appear as env.Path instead of env.PATH. For project-defined variables, use consistent uppercase names such as RELEASE_USER and reference env.RELEASE_USER consistently.

Environment variable reading behavior also depends on platform and Java/Ant versions. If builds must run on multiple operating systems, test environment handling on actual runners.

## 3. Supplying Environment Variables to the Ant Process

### 3.1. In CI

The best approach for pipelines is creating secrets in the CI system and mapping those secrets to environment variables only inside the release job.

Conceptual mapping example:

| CI secret | Environment variable passed to Ant |
|---|---|
| Secret holding deploy user | RELEASE_USER |
| Secret holding deploy password | RELEASE_PASSWORD |
| Secret holding repository token | REPOSITORY_TOKEN |
| Secret holding signing key passphrase | SIGNING_KEYPASS |
| Secret file holding SSH private key | DEPLOY_KEY_FILE |

Secret declaration names and syntax vary across CI platforms. Regardless of platform, ensure:

- Secrets are granted only to jobs or environments that need to release.
- Pull requests from untrusted branches never receive release secrets.
- Logs are configured to mask secret values, though do not rely solely on masking.
- The deploy account only has write permission to required directories or repositories.
- Tokens are short-lived and revocable.
- Release jobs are protected by appropriate branch conditions, approvals, or environment protection rules.

### 3.2. Running Ant From the Shell

If the environment already has RELEASE_USER and RELEASE_PASSWORD variables, Ant can read them directly:

~~~text
ant publish
~~~

Variables can be scoped to a single process in Unix-like shells:

~~~text
RELEASE_USER="$CI_RELEASE_USER" RELEASE_PASSWORD="$CI_RELEASE_PASSWORD" ant publish
~~~

The command pulls values from variables already supplied by the CI environment. Shell history contains only referenced variable names, not secret values, provided operators do not substitute literal strings.

In PowerShell, CI-injected variables can be mapped to variables used by Ant:

~~~powershell
$env:RELEASE_USER = $env:CI_RELEASE_USER
$env:RELEASE_PASSWORD = $env:CI_RELEASE_PASSWORD
ant publish
~~~

Do not type real passwords directly into commands saved in shell history or documentation. On personal workstations, use a secret manager or temporary OS variable injection rather than persisting secrets in shell profiles.

### 3.3. Is Passing via -D Suitable?

Ant supports passing properties via the -D flag:

~~~text
ant -Drelease.environment=staging publish
~~~

This works well for non-sensitive values like environment name, version, or build options. Do not pass passwords or tokens via arguments like:

~~~text
ant -Dpassword=secret-value publish
~~~

Command-line arguments can appear in process lists, runner logs, or diagnostic output. Ant's SSH task documentation also warns that passwords on the command line may be visible to other users on Unix systems via tools like ps.

Use -D for non-sensitive control values and environment variables supplied from a secret store for credentials.

## 4. Checking Required Variables Before Releasing

Do not let a release task start only to fail halfway due to a missing username, password, or token. Create a validation target beforehand.

### 4.1. Checking That Properties Exist and Are Non-Empty

Example validate target:

~~~xml
<project name="release-project" default="publish" basedir=".">
    <property environment="env"/>

    <condition property="release.credentials.ready">
        <and>
            <isset property="env.RELEASE_USER"/>
            <isset property="env.RELEASE_PASSWORD"/>
            <not>
                <equals arg1="${env.RELEASE_USER}" arg2=""/>
            </not>
            <not>
                <equals arg1="${env.RELEASE_PASSWORD}" arg2=""/>
            </not>
        </and>
    </condition>

    <target name="validate-release-env">
        <fail unless="release.credentials.ready"
              message="Missing RELEASE_USER or RELEASE_PASSWORD environment variables."/>
    </target>
</project>
~~~

The condition sets release.credentials.ready only when both values exist and are non-empty. The fail task checks for existence of the flag property without printing password contents.

If an environment variable is undefined, the corresponding property expression may remain unexpanded. The isset condition catches that case. The equals condition catches variables that exist with an empty value.

### 4.2. Checking Multiple Groups of Information

A job might require host, user, password, and destination directory:

~~~xml
<condition property="upload.settings.ready">
    <and>
        <isset property="env.RELEASE_HOST"/>
        <isset property="env.RELEASE_USER"/>
        <isset property="env.RELEASE_PASSWORD"/>
        <isset property="env.RELEASE_DIRECTORY"/>
        <not>
            <equals arg1="${env.RELEASE_HOST}" arg2=""/>
        </not>
        <not>
            <equals arg1="${env.RELEASE_USER}" arg2=""/>
        </not>
        <not>
            <equals arg1="${env.RELEASE_PASSWORD}" arg2=""/>
        </not>
        <not>
            <equals arg1="${env.RELEASE_DIRECTORY}" arg2=""/>
        </not>
    </and>
</condition>

<target name="validate-upload">
    <fail unless="upload.settings.ready"
          message="Release connection settings are incomplete."/>
</target>
~~~

Error messages should name the missing variable or configuration group, without concatenating actual values into the message.

### 4.3. Separating Validate From Publish

A release target should depend on the validation target:

~~~xml
<target name="publish" depends="validate-release-env">
    <!-- Signing and artifact upload tasks -->
</target>
~~~

If validation fails, Ant halts before executing release actions. Separate validation targets can be created for SSH, signing, or repositories to check only the needed group of parameters.

## 5. Passing Credentials for SSH and SCP

### 5.1. Using SSH Keys Instead of Passwords

For servers supporting SSH, key-based authentication is generally more convenient than account passwords. Ant provides the scp task to transfer files and sshexec to run commands on remote hosts.

Example required environment variables:

~~~text
DEPLOY_HOST
DEPLOY_USER
DEPLOY_KEY_FILE
DEPLOY_KEY_PASSPHRASE
SSH_KNOWN_HOSTS
~~~

DEPLOY_KEY_FILE is the path to the private key file generated or mounted into the runner by CI. DEPLOY_KEY_PASSPHRASE is the passphrase protecting the private key; if the key has no passphrase, an empty variable can be provided per job convention.

### 5.2. Uploading Artifacts With scp

~~~xml
<property environment="env"/>

<target name="upload" depends="validate-release">
    <scp localFile="dist/sample-app.zip"
         remoteTodir="${env.DEPLOY_USER}@${env.DEPLOY_HOST}:/srv/releases/sample-app"
         keyfile="${env.DEPLOY_KEY_FILE}"
         passphrase="${env.DEPLOY_KEY_PASSPHRASE}"
         knownhosts="${env.SSH_KNOWN_HOSTS}"
         trust="false"
         sftp="true"
         failonerror="true"/>
</target>
~~~

Meaning of the attributes:

- localFile specifies the local file to send.
- remoteTodir specifies the remote account, host, and target directory.
- keyfile points to the private key.
- passphrase provides the password protecting the key if present.
- knownhosts verifies the SSH server's identity.
- trust="false" requires the host to already exist in known_hosts.
- sftp="true" uses SFTP over SSH2 instead of SCP1.

The scp task requires additional SSH libraries per Ant documentation; these libraries are not fully bundled in standard Ant distributions. Install the proper dependencies and compatible versions.

Do not set trust="true" in release pipelines merely to bypass host key errors. Doing so accepts unverified servers and weakens detection of connecting to the wrong machine.

### 5.3. Running Remote Commands With sshexec

If deployment commands must run after upload:

~~~xml
<sshexec host="${env.DEPLOY_HOST}"
         username="${env.DEPLOY_USER}"
         keyfile="${env.DEPLOY_KEY_FILE}"
         passphrase="${env.DEPLOY_KEY_PASSPHRASE}"
         knownhosts="${env.SSH_KNOWN_HOSTS}"
         trust="false"
         command="sh /srv/releases/sample-app/deploy.sh"
         failonerror="true"
         timeout="120000"/>
~~~

The sshexec task runs commands on the SSH host. Timeout is measured in milliseconds. failonerror defaults to true, though stating it explicitly makes clear to readers that a failed deploy fails the build.

If the remote command accepts user- or environment-supplied parameters, handle quoting and validate inputs carefully. Do not concatenate untrusted strings directly into command as they could be interpreted as shell syntax.

### 5.4. When Password SSH Is Unavoidable

The scp and sshexec tasks have a password attribute. Its value can come from the environment:

~~~xml
<sshexec host="${env.DEPLOY_HOST}"
         username="${env.DEPLOY_USER}"
         password="${env.DEPLOY_PASSWORD}"
         knownhosts="${env.SSH_KNOWN_HOSTS}"
         trust="false"
         command="sh /srv/releases/deploy.sh"
         failonerror="true"/>
~~~

Do not embed passwords in remote URLs, fixed password attributes, or committed files. If the host supports key authentication, prefer keys with appropriate scopes and lifetimes.

SSH tasks depend on external libraries and host key configuration. Verify known_hosts beforehand; never disable host verification to push a pipeline past errors.

## 6. Passing Credentials to the signjar Task

### 6.1. Values Needed When Signing JARs

The signjar task invokes the jarsigner tool to sign JARs. Typically required details include:

- Path to the keystore.
- Alias of the certificate or signing key.
- storepass to open or verify integrity of the keystore.
- keypass if the private key has a different password from storepass.

Do not commit release keystores and their passwords to the repository. CI can mount the keystore as a secret file and supply passwords via environment variables.

### 6.2. Example Using Environment Properties

~~~xml
<property environment="env"/>

<target name="sign">
    <signjar jar="dist/sample-app.jar"
             signedjar="dist/signed/sample-app.jar"
             keystore="${env.SIGNING_KEYSTORE}"
             alias="${env.SIGNING_ALIAS}"
             storepass="${env.SIGNING_STOREPASS}"
             keypass="${env.SIGNING_KEYPASS}"
             sigalg="SHA256withRSA"
             digestalg="SHA-256"
             strict="true"/>
</target>
~~~

In this example:

- SIGNING_KEYSTORE is the path to the keystore supplied to the job.
- SIGNING_ALIAS identifies the key used for signing.
- SIGNING_STOREPASS and SIGNING_KEYPASS are CI-injected secrets.
- signedjar produces a separate signed copy, preserving the unsigned artifact for comparison or archival if needed.

If keypass is identical to storepass, the keypass attribute may be omitted depending on keystore requirements. When using the task with an HSM or special provider, configuration may require additional provider or authentication settings.

Ant documentation notes that signjar does not pass storepass via the -storepass command-line option; the task feeds the password to jarsigner when prompted. Even so, protect properties and logs since values can still leak through other diagnostics or build configurations.

### 6.3. Verifying the Signing Result

After signing, jarsigner can verify the signature:

~~~text
jarsigner -verify -verbose -certs dist/signed/sample-app.jar
~~~

Verification can be placed in an exec target or appropriate tool. Never print storepass/keypass in verification commands. For official releases, check certificates, trust chains, timestamps, and signature policies per distribution platform requirements.

## 7. Passing Credentials for FTP/FTPS

### 7.1. userid and password Attributes

Ant's ftp task accepts userid and password:

~~~xml
<property environment="env"/>

<ftp server="${env.RELEASE_FTP_HOST}"
     userid="${env.RELEASE_FTP_USER}"
     password="${env.RELEASE_FTP_PASSWORD}"
     remotedir="${env.RELEASE_FTP_DIRECTORY}"
     action="put"
     passive="true"
     binary="true"
     failonerror="true">
    <fileset dir="dist">
        <include name="sample-app.zip"/>
    </fileset>
</ftp>
~~~

This example shows passing login credentials from the environment into the task. The ftp task requires an additional library, typically Apache Commons Net, per Ant's dependency documentation.

### 7.2. Do Not Use Plain FTP for Sensitive Credentials

Plain FTP does not encrypt usernames, passwords, or transferred contents. Do not use plain FTP over untrusted networks to release sensitive artifacts.

If FTP must be used, consider FTPS when supported by your Ant version and server. Ant added useFtps in version 1.10.13 and useSecureDataChannel in 1.10.15:

~~~xml
<ftp server="${env.RELEASE_FTP_HOST}"
     userid="${env.RELEASE_FTP_USER}"
     password="${env.RELEASE_FTP_PASSWORD}"
     remotedir="${env.RELEASE_FTP_DIRECTORY}"
     action="put"
     useFtps="true"
     useSecureDataChannel="true"
     passive="true"
     binary="true"
     failonerror="true">
    <fileset dir="dist">
        <include name="sample-app.zip"/>
    </fileset>
</ftp>
~~~

Verify your Ant version and the server's TLS configuration. FTPS is FTP protected by TLS; it differs from SFTP, which runs over SSH. If the system offers SSH/SFTP, the scp task with sftp="true" is usually a clearer choice.

## 8. Passing Tokens to External Deployment Programs

Many teams release using a platform's or vendor's dedicated CLI. If the tool reads a token from an environment variable, the exec task supports nested env:

~~~xml
<property environment="env"/>

<target name="publish-cli">
    <exec executable="release-cli" failonerror="true">
        <arg value="publish"/>
        <arg value="dist/sample-app.zip"/>
        <env key="RELEASE_TOKEN" value="${env.RELEASE_TOKEN}"/>
    </exec>
</target>
~~~

Nested env sets the RELEASE_TOKEN variable for the child process. This is useful when the CLI requires an environment variable instead of a command-line argument.

If Ant does not need to read the token as a property itself, CI can inject the environment variable directly into the Ant process, which passes through to the CLI. Avoid options like --token actual-secret because command lines can be logged.

By default, exec inherits the Ant process's environment. Setting newenvironment="true" prevents the child process from receiving existing environment variables; in that case, all required variables such as PATH, JAVA_HOME, or other settings must be passed explicitly. Do not enable newenvironment merely to try hiding a secret variable.

Always set failonerror="true" or check return codes if CLI failures must fail the pipeline.

## 9. Organizing a Complete Release Target

A buildfile can separate validation, signing, and upload:

~~~xml
<project name="release-build" default="publish" basedir=".">
    <property environment="env"/>

    <property name="release.file" location="dist/sample-app.zip"/>
    <property name="release.remote.dir" value="/srv/releases/sample-app"/>

    <condition property="ssh.credentials.ready">
        <and>
            <isset property="env.DEPLOY_HOST"/>
            <isset property="env.DEPLOY_USER"/>
            <isset property="env.DEPLOY_KEY_FILE"/>
            <isset property="env.DEPLOY_KEY_PASSPHRASE"/>
            <isset property="env.SSH_KNOWN_HOSTS"/>
            <not>
                <equals arg1="${env.DEPLOY_HOST}" arg2=""/>
            </not>
            <not>
                <equals arg1="${env.DEPLOY_USER}" arg2=""/>
            </not>
            <not>
                <equals arg1="${env.DEPLOY_KEY_FILE}" arg2=""/>
            </not>
            <not>
                <equals arg1="${env.SSH_KNOWN_HOSTS}" arg2=""/>
            </not>
        </and>
    </condition>

    <target name="validate-release">
        <fail unless="ssh.credentials.ready"
              message="SSH release environment is incomplete."/>
        <available file="${release.file}" property="release.file.exists"/>
        <fail unless="release.file.exists"
              message="Release artifact does not exist."/>
    </target>

    <target name="upload" depends="validate-release">
        <scp localFile="${release.file}"
             remoteTodir="${env.DEPLOY_USER}@${env.DEPLOY_HOST}:${release.remote.dir}"
             keyfile="${env.DEPLOY_KEY_FILE}"
             passphrase="${env.DEPLOY_KEY_PASSPHRASE}"
             knownhosts="${env.SSH_KNOWN_HOSTS}"
             trust="false"
             sftp="true"
             failonerror="true"/>
    </target>

    <target name="publish" depends="upload">
        <echo message="Release upload completed."/>
    </target>
</project>
~~~

This example focuses on SSH key authentication. The job must supply these variables:

~~~text
DEPLOY_HOST
DEPLOY_USER
DEPLOY_KEY_FILE
DEPLOY_KEY_PASSPHRASE
SSH_KNOWN_HOSTS
~~~

DEPLOY_KEY_PASSPHRASE may be an empty string if the private key is not passphrase-protected; ensure the variable is still supplied if the buildfile references it.

The validate-release target checks credentials and artifact existence before upload. The publish target prints only a non-sensitive confirmation after upload succeeds.

In real projects, signing can be separated into its own target placed before upload. If a signature is mandatory, never allow the upload target to run when signing fails.

## 10. Managing Environment Variables and Ant Property Immutability

Ant properties are not variables that can be freely mutated. Once a property is set for the first time, that value persists for the remainder of the build.

This has several consequences:

- The property environment="env" task loads a snapshot of environment variables at the moment the task runs.
- If the env.RELEASE_USER property was already set beforehand, loading the environment later will not overwrite it.
- Loading two properties files with identical keys in one project does not create per-target value switching.
- You cannot change a property's value between two targets and expect a later task to receive the new value.

Load the environment early, before these properties are used. If each release environment needs a different credential set, run Ant as a separate process per environment or use separate build invocations. Do not try loading multiple credential sets with the same names sequentially within one project.

Properties passed via -D on the command line take precedence over properties declared in the buildfile or properties files. This is useful for ordinary configuration, not a reason to pass secrets via -D.

## 11. Protecting Secrets in Logs, Repositories, and Artifacts

### 11.1. Do Not Print Secret Values

Avoid commands such as:

~~~xml
<echo message="Password: ${env.RELEASE_PASSWORD}"/>
<echo message="Token: ${env.RELEASE_TOKEN}"/>
<echoproperties/>
~~~

Do not enable debug/verbose in release jobs without checking what data tasks might log. Some tasks or external tools may display commands, URLs, headers, or parameters when running verbosely.

Instead, print messages containing no values:

~~~xml
<echo message="Release credentials have been supplied."/>
~~~

If you need to check whether a variable was provided, use isset or condition and print only status.

### 11.2. Do Not Commit Secrets

Never place passwords, tokens, private keys, release keystores, or passphrases into:

- build.xml.
- Committed release.properties files.
- Manifests or JAR files.
- Shell/batch scripts stored in the repository.
- Report files, logs, or error messages.
- Remote URLs containing user:password.

If a secret is accidentally committed, removing the line from the file is insufficient because the secret may remain in Git history. Revoke or rotate the credential first, then handle repository history according to organizational policy.

### 11.3. Do Not Treat the Environment as a Vault

Environment variables separate secrets from source code, yet the Ant process and child processes can access the supplied environment. Users with sufficient privileges on the runner can also inspect or capture process data.

Therefore:

- Supply secrets only to release jobs that need them.
- Never run untrusted code in the same job that holds secrets.
- Use dedicated runners or isolated environments when necessary.
- Restrict read permissions on private key and keystore files.
- Delete temporary secret files after the job if runners are not ephemeral.
- Prefer short-lived, least-privilege, revocable tokens.
- Never allow secrets to enter CI artifacts or caches.

### 11.4. CI Masking Is Not the Only Layer of Defense

CI platforms often mask secrets in logs. However, masking may fail to recognize encoded, sliced, transformed, or concatenated values.

Never intentionally print a secret expecting CI to mask it. Design the buildfile so secret values are never written to output in the first place.

## 12. Choosing Authentication Mechanisms per Task

| Release task | How credentials are received | Recommendation |
|---|---|---|
| SCP/SFTP | keyfile, passphrase, or password | Prefer SSH keys; verify known_hosts |
| SSH command execution | username, keyfile/passphrase, or password | Keep trust=false and failonerror=true |
| JAR signing | keystore, alias, storepass, keypass | Keystore from secret file; passwords from secret env |
| FTP/FTPS | userid, password | Avoid plain FTP; use FTPS or SFTP |
| External CLI | Nested env or process environment | Pass tokens via env, not command arguments |
| Repository publish | Token/API credential per task or CLI | Use short-lived tokens and minimal publish permissions |

Tasks do not automatically turn every credential into a secret. Protecting the supply source, permission scope, logs, and output files remains part of the release process.

## 13. Common Mistakes

| Symptom | Cause | How to resolve |
|---|---|---|
| Property env.RELEASE_USER does not exist | Environment variable not supplied or misspelled | Check CI configuration and variable casing |
| Property has empty value | Secret configured but unassigned | Check secret mapping and non-empty validation |
| Task uses stale value | Property was set earlier and not overwritten | Load env early or run separate Ant invocation |
| Works on Windows but fails on Linux | Case mismatch or different env setup | Standardize variable names and reference exact property |
| SSH refuses connection | Wrong user/key/passphrase or untrusted host key | Verify credentials, known_hosts, and file permissions |
| SCP reports missing library | Ant optional SSH dependencies not installed | Install required libraries per Ant documentation |
| JAR signing reports keystore error | Wrong keystore path, alias, or password | Check secret file and alias; never print password |
| FTP logs in but upload fails | Directory permissions, passive mode, or TLS config | Check remote permissions and FTPS settings |
| CLI reports missing token | Token not passed to child process environment | Use nested env or inject directly from CI |
| Secret appears in logs | Property echo, debug/verbose, or child tool printing arguments | Remove sensitive output and rotate leaked secret |
| Test job also receives release secrets | Secret scoped too broadly at pipeline level | Inject secrets only in the release job/environment |
| Task ignores upload failure | Ignore configured or exit code unchecked | Set failonerror=true or check result property |

### 13.1. Diagnosing Without Exposing Values

You can check property status using condition:

~~~xml
<condition property="deploy.user.present">
    <isset property="env.DEPLOY_USER"/>
</condition>

<fail unless="deploy.user.present"
      message="DEPLOY_USER is not available in the Ant environment."/>
~~~

Do not use echo to print actual values. If you need to verify a variable is non-empty, use equals inside condition as in the validation example earlier.

### 13.2. Checking Secret File Permissions

If CI creates a private key or keystore as a file, verify:

- The path exists.
- The Ant process has read permission.
- Only the runner account or required group can access the file.
- The file is created inside a job temporary directory.
- The file is not uploaded to artifacts or caches.
- The file is deleted when the job finishes if the runner is reused.

On Unix-like systems, private keys typically require restricted read permissions, such as owner-read-only. On Windows, use ACLs to restrict accessible accounts.

## 14. Best Practices

- Keep non-sensitive configuration in build.xml or release.properties.
- Supply passwords, tokens, and passphrases from the CI secret store.
- Use property environment to read environment variables when Ant tasks need values directly.
- Use nested env inside exec when passing a variable strictly to a child process.
- Load the environment before release targets consume properties.
- Validate required variables exist and are non-empty before signing or uploading.
- Never pass passwords/tokens via -D flags or command lines.
- Never echo secrets, print all properties, or casually enable debug/verbose.
- Prefer SSH keys or short-lived tokens over long-lived passwords.
- Verify SSH host keys with known_hosts; never enable trust just to skip verification.
- Use FTPS or SFTP instead of plain FTP when transmitting credentials.
- Protect private keys and keystores with secret files, restricted read permissions, and short lifetimes.
- Supply credentials only to release jobs that need them.
- Never let credentials enter manifests, artifacts, reports, or caches.
- Use a deploy account with least privilege and restricted target directories.
- Rotate credentials immediately at any sign of exposure.
- Run separate Ant invocations if environments require different credential sets.

## 15. Self-Check Before Running the publish Target

Before releasing, answer:

1. From which secret store or controlled source are credentials supplied?
2. Are environment variables injected into the right job and scope?
3. Does the buildfile load the environment before using properties?
4. Are variable names and property casing consistent between Windows and Linux?
5. Are required values checked for existence and non-emptiness?
6. Is the task using a password, SSH key, keystore, or token?
7. If using SSH, does known_hosts verify the exact server?
8. If signing a JAR, do the keystore and alias match the release artifact?
9. If using FTP, are credentials protected by TLS?
10. Could any secret be printed to logs, passed on command lines, or written into artifacts?
11. Are secrets exposed to test jobs or untrusted pull requests?
12. Do credentials have least privilege, proper expiration, and revocability?
13. If a release task fails, does the build halt with an appropriate error code?
14. Are temporary private key/keystore files protected and cleaned up after the job?

Passing credentials through the environment keeps fixed passwords and tokens out of buildfiles. When combined with a CI secret store, early validation, SSH host verification, least privilege, and log controls, Ant release tasks can consume credentials in a manageable and lower-risk way.

## References

- [Apache Ant — Property Task](https://ant.apache.org/manual/Tasks/property.html)
- [Apache Ant — Running Ant and environment variables](https://ant.apache.org/manual/running.html)
- [Apache Ant — SCP Task](https://ant.apache.org/manual/Tasks/scp.html)
- [Apache Ant — SSHEXEC Task](https://ant.apache.org/manual/Tasks/sshexec.html)
- [Apache Ant — SignJar Task](https://ant.apache.org/manual/Tasks/signjar.html)
- [Apache Ant — FTP Task](https://ant.apache.org/manual/Tasks/ftp.html)
- [Apache Ant — Exec Task](https://ant.apache.org/manual/Tasks/exec.html)

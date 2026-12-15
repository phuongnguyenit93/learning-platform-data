# Configuring via Files, Arguments, or Environment Variables

## Objectives and Scope

Keycloak can accept configuration from files, command-line arguments, and environment variables. This flexibility benefits traditional servers, containers, and deployment pipelines, but also introduces subtle errors: a stale value in a higher-precedence source can override a freshly edited file, or a build option may be supplied erroneously at runtime.

This lesson belongs to the **Data and Configuration** chapter and helps you:

- Translate option names accurately across files, CLI, and environment variables.
- Determine which source wins when the same option appears in multiple places.
- Separate build configuration, runtime configuration, and realm resource configuration.
- Handle interpolation, quoting, and secrets without mutating or leaking values.
- Design reproducible, verifiable, and rollback-capable configuration sets.

Examples focus on operating Keycloak as a centralized identity platform for multiple applications. The content addresses general security without entering application frameworks. Domains, paths, and values in examples are illustrative; option selection must be verified against the deployed release.

## 1. First Identify Which Layer You Are Configuring

| Layer | Examples | Typical Management Location |
|---|---|---|
| Infrastructure/workload | CPU, memory, volumes, networking, secret access permissions | Deployment platform or service manager |
| Keycloak server | Database, hostname, listeners, proxy headers, logging | Server configuration file, CLI, environment variables, or supported sources |
| Realm and identity resources | Clients, users, roles, groups, flows, mappers, IdPs | Admin Console/API, realm data, and corresponding management processes |
| Applications using Keycloak | Trusted issuer, client ID, redirect URI, audience | The application's own configuration |

An arbitrarily named environment variable `KC_CLIENT_ID` does not automatically create a client inside a realm. Likewise, placing a realm field into `keycloak.conf` does not turn it into a server option.

A deployment system may use variables to render realm JSON or invoke the Admin API, but that is a separate processing step that must be managed and verified independently.

## 2. Three Ways to Express the Same Option

### 2.1. Standard Naming Rules

| Option | Configuration File | CLI | Environment Variable |
|---|---|---|---|
| Database host | `db-url-host=db.internal.example.org` | `--db-url-host=db.internal.example.org` | `KC_DB_URL_HOST=db.internal.example.org` |
| Public hostname | `hostname=https://sso.example.org` | `--hostname=https://sso.example.org` | `KC_HOSTNAME=https://sso.example.org` |
| Enable HTTP listener | `http-enabled=false` | `--http-enabled=false` | `KC_HTTP_ENABLED=false` |
| Database pool limit | `db-pool-max-size=25` | `--db-pool-max-size=25` | `KC_DB_POOL_MAX_SIZE=25` |

For standard options in the table, files use hyphenated names, CLI adds `--`, and environment variables use the `KC_` prefix, uppercase, and underscores. Options with special structure require checking documented mapping rules rather than assuming simple name-joining rules for every case.

Official syntax and option lists reside in [Configuring Keycloak](https://www.keycloak.org/server/configuration) and [All configuration](https://www.keycloak.org/server/all-config). When verifying against an actual artifact, inspect the help output of the exact installed version.

### 2.2. Do Not Mix Formats

Common error examples:

```text
In keycloak.conf:   KC_HTTP_ENABLED=false
In environment:     http-enabled=false
On CLI:             KC_HOSTNAME=https://sso.example.org
```

An environment variable name is not a file key name. Nor does mounting a file into a container automatically make it a configuration source just because its filename contains `config`.

Boolean, numeric, or list values must also follow the syntax of the outer source. Inside a YAML manifest, environment variables are typically represented as strings; that differs from Keycloak's `.conf` file. Separate the outer platform's syntax from the syntax the final process receives.

## 3. Configuration Files: Suited for Versioned Option Sets

### 3.1. Default File and Custom Files

Keycloak reads `conf/keycloak.conf` by default. Another file can be specified with the global `--config-file` option, for example in Bash:

```bash
bin/kc.sh --config-file=/etc/keycloak/keycloak-prod.conf start
```

Or on Windows, with distributions providing the corresponding script:

```powershell
.\bin\kc.bat --config-file='C:/Keycloak/conf/keycloak-prod.conf' start
```

The specified file replaces the default configuration file; it does not automatically create a multi-file merge chain as an operator might intend. If layering multiple files is desired, the organization's configuration-rendering step must perform and test that step explicitly. `--config-file` behavior is described in the [Keycloak configuration guide](https://www.keycloak.org/server/configuration).

Using absolute paths reduces dependence on the service or container working directory. Check read permissions and actual mounts; editing a file on the host does not prove the workload reads that exact file.

### 3.2. Example Password-Free File

```properties
# keycloak-prod.conf - illustrative configuration snippet.
hostname=https://sso.example.org
http-enabled=false
https-certificate-file=/run/keycloak-tls/server-fullchain.pem
https-certificate-key-file=/run/keycloak-tls/server-key.pem

db=postgres
db-url-host=db.internal.example.org
db-url-port=5432
db-url-database=keycloak
db-username=keycloak_app

db-pool-min-size=5
db-pool-max-size=25
log-level=INFO
```

This is only a partial configuration. Database TLS, secrets, proxy/network settings, and corresponding requirements must be added if the design requires them. The example's purpose is file structure, not a complete production configuration.

Files should contain versionable values and safe references. Real passwords, private keys, or tokens must be supplied via appropriate secret mechanisms. The file itself also requires integrity protection because modifying endpoints, proxies, or trust sources can impact security.

### 3.3. Benefits and Limitations

Files are easy to review, diff, revision-tag, and reproduce. However, too many copies or temporary files can introduce drift. Know which file is managed as source, which is rendered, and which the workload reads.

Do not place the same key multiple times inside a file and rely on guesses about read order. Eliminate duplicates during build/validation steps and keep one clear value per option in each source.

## 4. Command-Line Arguments: Explicit but High Precedence

### 4.1. Use for Intentional Operations

Example overriding a non-sensitive option during a controlled test run:

```bash
bin/kc.sh --config-file=/etc/keycloak/keycloak-test.conf start \
  --https-port=9443
```

This command does not persist the value back into the file. Subsequent runs using only the file may revert to another value. For service managers or containers, also inspect the arguments/command stored in the deployment definition.

CLI arguments are useful for operational tools, checks, and choices that should appear explicitly in the invocation. Yet they easily become forgotten overrides left behind after incident handling.

### 4.2. Never Put Real Secrets in Arguments

Command-line arguments can enter shell history, process listings, manifests, CI logs, or monitoring tools. Using a shell variable inside an argument does not guarantee secrecy: the shell may expand it into the real value before spawning the process.

Never pass production passwords directly in example operational commands saved in tickets or docs. Use supported secret sources and record only reference names/versions in deployment evidence.

### 4.3. Avoid Building Command Strings from Arbitrary Data

If a script concatenates a string and hands it back to a shell for execution, characters in data can alter command meaning. Prefer passing explicit argument arrays and shell-accurate quoting.

Do not use `eval` or a secondary shell as a general trick to make configuration variables "work." When a wrapper is necessary, also check signal propagation for shutdown and permissions on values it handles.

## 5. Environment Variables: Convenient for Deployments and Containers

### 5.1. Non-Sensitive Examples

Bash:

```bash
export KC_HOSTNAME='https://sso.staging.example.org'
export KC_DB_URL_HOST='db.staging.internal.example.org'
bin/kc.sh start
```

PowerShell:

```powershell
$env:KC_HOSTNAME = 'https://sso.staging.example.org'
$env:KC_DB_URL_HOST = 'db.staging.internal.example.org'
.\bin\kc.bat start
```

These commands set variables in the current shell session and child process environment per shell behavior; they do not persist configuration for a service running elsewhere.

In containers or orchestrators, environment variables are supplied in workload configuration. Editing a `.env` file in the working directory does not mean the Keycloak process reads that file automatically. An external tool must actually load and pass the variables.

### 5.2. Environment Variables Are Also Sensitive Data When Carrying Secrets

Environment variables are not an encryption mechanism. Anyone able to control the workload, inspect runtime metadata, or take dumps can read them. Restrict permissions for viewing configs, exec, debug, and logs.

Do not print the entire environment to diagnose issues. Do not place secrets in build variables where they leak into images or artifacts. Supply production values at deployment time via managed mechanisms in the proper environment namespace.

### 5.3. Updating Is Not Automatically a Hot Reload

Variables of an already-running process generally do not change simply because the deployment source was edited. Files or volumes may be updated by the platform, yet whether Keycloak re-reads those values depends on the option and supported mechanisms.

Most server configuration changes must be applied via an appropriate restart/rollout procedure; a few groups have dedicated reload mechanisms. Do not infer from certificate reloading that all database options, passwords, or hostnames reload the same way.

## 6. Precedence Order and Finding the Effective Value

### 6.1. Rule for the Same Option

Among the three sources in this lesson, the standard order is:

```text
CLI > environment variables > configuration file
```

Keycloak also supports product-specific sources for sensitive configurations; this lesson does not go deeply into that specific mechanism. When using additional sources, consult the full precedence order in the [configuration documentation](https://www.keycloak.org/server/configuration) rather than assuming a secret source always beats every other source.

### 6.2. Example with Three Values

Suppose the file contains:

```properties
db-url-host=db-from-file.internal.example.org
```

The environment has:

```text
KC_DB_URL_HOST=db-from-env.internal.example.org
```

The launch command has:

```bash
bin/kc.sh start --db-url-host=db-from-cli.internal.example.org
```

For the same `db-url-host` option, CLI wins. Removing the CLI argument lets environment beat the file. Removing both leaves the file, provided no other overriding source exists.

| Active Sources | Resulting Host in Example |
|---|---|
| File + environment + CLI | `db-from-cli.internal.example.org` |
| File + environment | `db-from-env.internal.example.org` |
| File | `db-from-file.internal.example.org` |

Editing the file without checking environment/arguments may change nothing. A deployment with the same image and same file still differs from another environment if environment variables or launch commands differ.

### 6.3. Precedence Does Not Explain Every Conflict

`db-url` and `db-url-host` are different options. A full URL may determine the destination in place of host/port components per option semantics; this is not simply a source comparison for the same key.

Similarly, a build value stored inside an optimized artifact cannot be changed arbitrarily via runtime CLI solely by relying on the precedence table above. Option lifecycles must also be considered.

Do not use empty values as a generic way to "clear an override." Empty, absent, and default values may be handled differently depending on option/source. When an override must be removed, remove it from the deployment source per procedure and re-verify.

## 7. Build-Time and Runtime Are Two Different Moments

### 7.1. Build Prepares the Artifact, Start Launches the Server

Some options determine how Keycloak is prepared. Other values such as endpoints/credentials are supplied at runtime. [All configuration](https://www.keycloak.org/server/all-config) marks build options; check the exact version because classifications can change.

Example build phase for an artifact using PostgreSQL and enabling health/metrics capabilities per supported release:

```bash
bin/kc.sh build --db=postgres --health-enabled=true --metrics-enabled=true
```

Running the prepared artifact:

```bash
bin/kc.sh --config-file=/etc/keycloak/keycloak-prod.conf start --optimized
```

This illustrates the two phases without covering all deployment conditions. If build options differ from the artifact, rebuild per procedure; do not treat `--optimized` as a command that automatically applies every build change.

### 7.2. Never Put Runtime Secrets into Build

Images may include engine selections and required components, but must not include production database passwords, environment private keys, or real IdP credentials.

One artifact can be promoted across staging and production when design permits, while endpoints and secrets are supplied separately per environment. If build options differ between the two, separate artifacts or intentional standardization are required.

[Running Keycloak in a container](https://www.keycloak.org/server/containers) describes building optimized images. In real deployments, pin managed versions/digests instead of leaving floating tags.

### 7.3. Never Alter Running Environments via Ad-Hoc Changes Inside Containers

Editing files inside a running container can be lost on recreation and affects only one node. Unplanned runtime rebuilds can prolong startup or cause artifacts to diverge across nodes.

Commit changes to managed sources, build the proper artifact/configuration, and roll out with verification. A successful manual edit in a shell is not proof the cluster holds consistent configuration.

## 8. Variable Interpolation and Value Preservation

### 8.1. Interpolation in Configuration Files

Example:

```properties
db-url-host=${APP_DB_HOST}
db-pool-max-size=${APP_DB_POOL_MAX:25}
```

The second expression shows an illustrative fallback. `APP_DB_HOST` is a variable supplied by the deployment process; it differs from the standard configuration variable name `KC_DB_URL_HOST` in that it is referenced inside the file.

Fallbacks are handy for safe defaults. Never use fallbacks containing weak passwords, dev endpoints, or disabled TLS in production when a required variable is missing. Deployment checks should fail explicitly if critical values are absent.

### 8.2. Multiple Layers Can Interpolate Concurrently

A `${...}` expression may be processed by Helm/template engines, shells, config-rendering tools, or Keycloak at different times. Identify which layer owns each expression.

```text
Source template
    -> render environment config
    -> pass via shell/orchestrator
    -> Keycloak reads source
    -> option resolved
```

If Keycloak needs to receive an expression literally, preceding layers must preserve it. If an external tool renders the value, prevent unprocessed expressions from leaking into unsupported fields.

### 8.3. Special Characters in Secrets

Passwords containing `$`, `${...}`, quotes, slashes, or newlines can be mangled if handled incorrectly. Current Keycloak docs describe the `KCRAW_` prefix to preserve `$` characters literally in environment variables, e.g., `KCRAW_DB_PASSWORD`; use only when the running release supports it. See [Configuring Keycloak](https://www.keycloak.org/server/configuration).

Keycloak's literal-preservation mechanism cannot repair a secret already altered earlier by a shell or template. Do not weaken password strength just to dodge quoting bugs; fix the delivery pipeline.

For secret files, standardize encoding, newline conventions, and atomic updates. Do not auto-trim whitespace on all secrets. Test with synthetic data containing representative characters without printing production secrets to compare character-by-character.

### 8.4. Paths and Lists

Use paths valid for the execution environment, not host paths inside containers unless mounted identically. On Windows, forward slashes can be used in supported sources to reduce escaping errors, though option rules must still be verified.

List options may use commas, spaces, or custom formats. Do not blindly dump a YAML list into a variable without knowing the exact string the process receives. Consult `Type or Values` and examples for the specific option.

## 9. Server Configuration Differs from Realm Data

### 9.1. Do Not Treat Environment Variables as the Sole Source of the Whole System

Clients, roles, flows, mappers, users, and many realm settings live in Keycloak data. Changing `keycloak.conf` does not erase administrative changes stored in the database.

If declarative realm management is needed, implement proper resource creation/updating, access control, state comparison, and drift handling. That is a separate management layer from server configuration sources.

### 9.2. Startup Import Is Not Continuous Synchronization

Keycloak supports importing realms at startup. Per current guidance, existing realms are skipped by the corresponding startup import mechanism. Do not treat editing JSON and restarting as a default method to update existing realms. See [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Standalone import/export commands have specific consistency requirements and side effects. Do not use them casually to overwrite a live realm just to sync a single field.

### 9.3. Distinguish Three Types of References

| Expression/Mechanism | Meaning to Confirm |
|---|---|
| `${ENV_VAR}` in server config | Environment variable reference per server config mechanism |
| `${vault.<key>}` in supported realm fields | Invokes Keycloak's Vault resolver to fetch secret |
| Deployment tool placeholder | Processed by that tool before Keycloak reads it |

Do not interchange the three mechanisms. A field without Vault support will not load a secret simply because a string looks like `${vault...}`. Nor does a realm JSON file become a server config file.

## 10. Choosing the Right Source in Practice

| Need | Commonly Suitable Structure | Control Points |
|---|---|---|
| Standard config needing review | Versioned file | Avoid real secrets and duplicate keys |
| Deployment-dependent values | Environment or separately rendered file | Correct namespace, revision, and mount path |
| Intentional temporary action | Secret-free CLI | Record overrides and remove once done |
| Runtime secrets | Platform/version-supported secret source | Read permissions, value preservation, and apply mechanism |
| Build choices | Artifact build pipeline | Pin versions and separate runtime secrets |
| Realm resources | Admin API/Console workflow or suitable declarative tool | Do not confuse with server parameters |

Files and environment variables can be combined, provided clear ownership rules exist per value type. If hostname is governed by a file, do not leave an old environment variable and an emergency argument co-owning it with no one knowing the authoritative source.

A configuration ownership table entry might record:

```text
Option: hostname
Authoritative source: reviewed environment config
Process delivery source: KC_HOSTNAME
CLI override: only during time-bound changes
Build or runtime: per release in use
Owner: identity platform team
Verification method: issuer metadata and protocol URLs
```

## 11. Verifying Effective Configuration

### 11.1. Pre-Start Checks

Help commands containing no secrets:

```bash
bin/kc.sh start --help
bin/kc.sh build --help
```

These confirm option names and scope for the artifact in use. Documentation from another release does not replace checking compatibility against the deployed artifact.

Configuration validation checks should detect:

- Options absent in the version or inapplicable in that phase.
- Duplicate sources and unintended overrides.
- Missing required variables or invalid empty values.
- Wrong-environment endpoints, disabled TLS, or missing trust material.
- Secrets inside artifacts, arguments, or stored logs.

Do not assume an unrecognized variable always causes startup to fail cleanly. Verify actual behavior of both the version and external tools.

### 11.2. Reading Values Safely and Testing Behavior

If using configuration display commands or diagnostic tools, check redaction capabilities first; never dump full output into public tickets. Record permitted non-sensitive values along with sources, artifact revisions, and secret version IDs.

After start/rollout, verify what was configured:

| Setting | Behavioral Evidence |
|---|---|
| Hostname | Published issuer/endpoints and redirects are correct |
| TLS listener | Certificate, hostname, protocol, and access paths are correct |
| Proxy headers | Scheme/IP/host from trusted sources; spoofed headers cannot bypass policy |
| Database | New connections hit right endpoint, TLS, and permissions |
| Pools/queues | Observe limits and behavior under controlled load |
| Logging | Appropriate log level, no leaked secrets |
| Secrets | New nodes/new connections use current version |

A running process does not prove an option took effect. Old pooled connections or an existing SSO session can mask misconfigured new settings.

### 11.3. Checking Multiple Nodes and Update Timing

Compare artifacts, file revisions, environments, and arguments across node groups. Rolling updates can temporarily create two configuration sets; know which changes allow that state and when transition ends.

If a restart is required, updating a file without rolling out must not be marked complete. If a separate reload exists, observe the new value/behavior using an appropriate connection or operation.

## 12. Rollback and Drift Control

A complete rollback may require:

```text
Compatible artifact
+ configuration file at right revision
+ right environment and arguments
+ still-valid secret version
+ compatible data/schema
```

Reverting an old file has no effect if CLI still overrides it. Reverting an old image may be unsafe if schema already upgraded. Reverting an old secret reference can break connections if the source already revoked that value.

Track temporary overrides, who set them, purpose, and removal deadline. After incidents, move valid changes into managed sources and purge temporary overrides. Never let a quick-fix command become undocumented production configuration.

Protect permissions to modify files, deployment arguments, and environments like security configuration permissions. Someone able to alter endpoints or trust sources can cause severe impact without ever reading a password directly.

## 13. Practical Exercise

A team has a configuration file containing `db-url-host=db-new.internal.example.org`. They mount the file into the container and restart one node, yet Keycloak still connects to the old database. The deployment also has:

- Environment `KC_DB_URL_HOST=db-old.internal.example.org`.
- A CLI argument `--db-url-host=db-emergency.internal.example.org` from an incident response.
- An optimized image built with a different engine than the team intends to use.
- A recently edited realm JSON file, though the realm already existed beforehand.

**Task:** Explain each layer causing confusion and propose a verifiable fix.

**Analysis approach:**

1. For the same `db-url-host`, the emergency CLI beats environment and file. Identify the authoritative source, remove expired overrides, and fix the managed deployment.
2. Once CLI is removed, the old environment still beats the file. Editing the file alone is insufficient; remove or update the environment per chosen rules.
3. Engine is a build-related choice of the artifact. Produce a properly configured image and check options per version, rather than just adding a runtime argument.
4. Mounts must point to the exact file the server reads; check custom `--config-file` and container-internal paths.
5. Startup import of an existing realm is not a continuous update mechanism. Use an appropriate resource management workflow rather than treating restart as an arbitrary sync command.
6. Verify across all nodes, new database connections, issuer/login flows, and revisions before closing the change.

A deployment record template may include:

```text
Keycloak version and artifact digest:
Build options list:
Configuration file and revision:
Allowlisted non-secret environment:
Non-secret CLI arguments:
Secret references/version IDs:
Authoritative sources and permitted overrides:
Changes requiring restart/reload:
Workflow managing realm resources:
Evidence of effective configuration across nodes:
Rollback plan and data dependencies:
```

Operable configuration is configuration where others can determine **where a value came from**, **when it applies**, **which nodes currently enforce it**, and **how to reproduce it**. Files, CLI arguments, and environment variables all serve well when ownership is clear, secrets are cleanly separated, and post-deployment behavior is verified.
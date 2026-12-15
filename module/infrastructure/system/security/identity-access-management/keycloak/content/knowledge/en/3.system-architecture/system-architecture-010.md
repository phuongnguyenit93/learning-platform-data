# Configuration Sources and Precedence to Inspect

A Keycloak server can start up successfully yet still connect to the wrong database, advertise the wrong login URL, or behave differently across nodes. When that happens, the question to answer is not just "where was the configuration placed," but "which value did the running process receive, from which source, and at which stage."

In a centralized identity management architecture, configuration directly shapes the trust boundary: where users are stored, the OIDC issuer address, proxy routing paths, identity provider connections, and per-realm policies. This lesson builds a system-level approach to tracing those decisions, applicable to applications using OIDC or SAML on any platform.

After this lesson, learners can distinguish server configuration from realm data, determine which source wins when the same option appears in multiple places, and assemble configuration verification evidence for a Keycloak cluster.

## 1. Identify the Configuration Layer Before Tracing Precedence

Not every setting visible in Keycloak participates in a single override chain.

| Layer to investigate | Examples | Where to inspect first |
|---|---|---|
| Server | Database connection, listeners, hostname, proxy, cache | Launch command, process environment, config files, and image |
| Realm and client | Authentication flow, MFA, session lifetimes, redirect URIs, mappers, roles, groups | Admin Console or Admin REST API of the exact realm |
| Identity federation | Identity provider config, user directory connections | Realm config, external systems, and connection results |
| Surrounding infrastructure | Ingress TLS, DNS, routes, firewalls, load balancing | Actual configuration and live state of the respective component |
| Deployment pipeline | Image, secret references, startup args, replica count | Rendered manifests, workloads, and live containers |

This table classifies layers for investigation. For example, `KC_HOSTNAME` is a server input; a client's redirect URI is administrative data. The two values do not "override each other" under an env-beats-file rule, even though a mismatch between them can break the exact same login attempt.

Realm import is an operation that loads data into the database. For startup imports, Keycloak skips realms that already exist; editing JSON and restarting does not implicitly update that realm. Therefore, inspect the live realm state rather than treating JSON as final proof. See the [official import/export guide](https://www.keycloak.org/server/importExport).

In multi-tenant systems, always note the realm and client names when gathering evidence. Checking a client in realm `tenant-a` proves nothing about a similarly named client in `tenant-b`.

## 2. Precedence Order of Server Configuration Sources

For the same server option, Keycloak documents precedence from highest to lowest:

| Priority | Source | Expressing the same `db-url-host` option |
|---:|---|---|
| 1 | Command-line arguments | `--db-url-host=db-cli.internal` |
| 2 | Environment variables | `KC_DB_URL_HOST=db-env.internal` |
| 3 | Selected configuration file | `db-url-host=db-file.internal` |
| 4 | KeyStore as sensitive config source | Keys formatted as `kc.<option-name>` |

The earlier source wins. If none of these sources provides a value, check the option's default value. Defaults may depend on run mode and active features. This rule applies to **the same key**, not to every relationship between distinct options. Refer to [Keycloak configuration sources](https://www.keycloak.org/server/configuration).

Investigation can be modeled as two consecutive questions:

```mermaid
flowchart TD
    A[Observed behavior] --> B{Right configuration layer identified?}
    B -->|Server| C[List all places declaring the same key]
    B -->|Realm or client| D[Inspect live state of exact realm and client]
    B -->|Proxy or infrastructure| E[Inspect state of external component]
    C --> F[Determine winning source]
    F --> G[Check build or runtime stage]
    G --> H[Check interactions with other options]
    D --> I[Cross-check with login behavior]
    E --> I
    H --> I
```

A common reasoning error is seeing the right value in Git and concluding the environment is right. Git reflects intent. The live process may receive extra arguments from pipelines, wrapper scripts, or an un-reverted emergency hotfix.

## 3. Which File Is Actually Read?

The default file is `conf/keycloak.conf`. The global flag `--config-file` selects a different file **instead of** the default file. Example:

```bash
bin/kc.sh --config-file=/etc/keycloak/production.conf start
```

On Windows, use `bin\kc.bat` correspondingly. Configuration files also support environment variable substitution, such as `db-url-host=${IAM_DB_HOST}` or a fallback `${IAM_DB_HOST:db-default.internal}`. File selection syntax and behavior are described in the [configuration guide](https://www.keycloak.org/server/configuration).

From this, distinguish two forms of dependency:

```properties
# Inside the selected config file
hostname=https://sso.example.com
db-url-host=${IAM_DB_HOST}
```

- `IAM_DB_HOST` supplies data to an expression inside the file; this variable name is chosen by the operations team.
- `KC_DB_URL_HOST` is Keycloak's direct configuration variable name. If present, it competes with the `db-url-host` key in the file according to precedence.

For example, a team sets `IAM_DB_HOST=db-new.internal` yet forgets to remove `KC_DB_URL_HOST=db-old.internal`. Checking only `IAM_DB_HOST` creates the false impression that the fix is live. Trace tables must list both referenced variables and direct Keycloak config variables to avoid missing this path.

Do not default to fallbacks for settings that could route the system to a different environment. If production database settings are missing, a clear startup error is usually far easier to catch than silently connecting to a valid test database.

With containers, verify paths **inside the container**. A file mounted at `/etc/keycloak/production.conf` does not become the default file merely because its name contains `keycloak`; the startup command must explicitly select that file or mount to the path actually read.

## 4. Precedence Does Not Replace Separating Build from Runtime

An optimized image has two moments to record: at build time and at start time. For example, `db` selects the database vendor, while connection host, account, and password are deployment-managed inputs. Official container workflows recommend building ahead of time and launching with `start --optimized` to avoid build work during startup. See [running Keycloak in a container](https://www.keycloak.org/server/containers).

The snippet below illustrates the two stages and is not a full production configuration:

```bash
# Stage to create an optimized distribution
bin/kc.sh build --db=postgres

# Run stage: file and environment provide deployment settings
bin/kc.sh --config-file=/etc/keycloak/production.conf start --optimized
```

In configuration records, never conflate "built with PostgreSQL" with "connecting to database X." An image can support the right database vendor yet connect to the wrong database due to runtime host settings.

If a build-time option changes, rebuild the image through the proper pipeline; pushing a new variable into the container does not prove the optimized distribution changed. Configuration documentation states that when running `--optimized`, a build value differing from the persisted build value causes an error, while matching values are ignored. Build values are stored in plain text, so never use them to store secrets. See [startup optimization](https://www.keycloak.org/server/configuration).

An evidence bundle should include:

| Evidence | Question answered |
|---|---|
| Keycloak version and image digest | Exactly which code and distribution is running? |
| Options used at build time | Which conditions was the image optimized for? |
| Config file with checksum or version ID | Which config revision did the node receive? |
| Final startup arguments | Are there any unintended overrides? |
| Referenced secret name and version | Did the node receive the planned secret rotation? |

Record only secret version IDs or safe identifiers; never put secret values into diagnostic records.

## 5. Two Types of Conflicts Requiring Different Handling

### 5.1. Same Key Appearing in Multiple Sources

Suppose a test environment has:

```properties
# /etc/keycloak/lab.conf
db-url-host=db-file.internal
```

```bash
export KC_DB_URL_HOST=db-env.internal
bin/kc.sh --config-file=/etc/keycloak/lab.conf start \
  --db-url-host=db-cli.internal
```

This is an intentional scenario to practice tracing. Assuming no full `db-url` is set and other settings are valid, expected exercise outcomes are:

| Condition | Host selected per source precedence |
|---|---|
| All three declared | `db-cli.internal` |
| Remove `--db-url-host` flag | `db-env.internal` |
| Remove both flag and environment variable | `db-file.internal` |

In operations, avoid intentionally maintaining three sources for the same key. Pick one primary managed source; if a short-term override is necessary, record an owner and removal condition. This keeps future deployments predictable.

### 5.2. Different Keys with Semantic Relationships

Suppose the file contains:

```properties
db-url=jdbc:postgresql://db-old.internal:5432/identity
```

While the environment has:

```bash
export KC_DB_URL_HOST=db-new.internal
```

Here there is no precedence contest between two sources of the same key: `db-url` and `db-url-host` are different keys. Per option documentation, when `db-url` is set, `db-url-host` is ignored. Thus the new host does not change the host already embedded in the full URL. Related URL component options must also be checked against each key's description in the [all-options reference](https://www.keycloak.org/server/all-config).

The clean fix is choosing one way to specify the connection address and removing the other per deployment design. After changing it, verify the actual connection target rather than only checking that a variable exists in the container.

## 6. Do Not Confuse Deployment Layers with Keycloak Configuration Sources

A pipeline, Docker Compose, Helm, or Kubernetes can process values before Keycloak ever sees them. These are two separate chains to investigate:

```text
Git / pipeline / templates / Secrets / ConfigMaps
                 ↓ render and deploy
container args + environment + mounted files
                 ↓ Keycloak reads and resolves
effective server configuration
```

For instance, a value in Helm values only takes effect if the template actually renders it into args, environment, or a read file. The "CLI beats env" rule cannot explain why a template dropped a value before the container was even created.

With the Keycloak Operator, prefer dedicated Custom Resource fields; `additionalOptions` handles options without dedicated fields. Operator documentation also warns against using `spec.env` for options that already have dedicated fields or can be set via `additionalOptions`, because Operator logic does not inspect `spec.env` for configuration. See [Operator advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

If the Operator manages the workload, edit the declarative source managed by the Operator. Patching its generated containers directly can be reverted on the next reconciliation. When tracing a value's origin, trace backward from the container to the workload, to the Custom Resource, and to the corresponding deployment manifests.

## 7. Reading Resolved Configuration Without Over-Concluding

The `show-config` command helps inspect configuration and value sources. This diagnostic helper is documented in the [Red Hat build of Keycloak configuration guidance](https://docs.redhat.com/en/documentation/red_hat_build_of_keycloak/26.2/pdf/migration_guide/Red_Hat_build_of_Keycloak-26.2-Migration_Guide-en-US.pdf).

```bash
bin/kc.sh --version
bin/kc.sh start --help
bin/kc.sh build --help
bin/kc.sh --config-file=/etc/keycloak/production.conf show-config
```

These commands are examples for inspecting the distribution; they do not prove the live production process started with identical inputs. `show-config` is a separate command invocation. When run in a new shell, it may lack the service's environment, lack the same mounted files, or miss arguments passed to the running process's `start` command.

Therefore, combine three forms of evidence:

1. **Actual inputs:** image, args, environment, and files visible to the exact container or service.
2. **Resolved output:** values and sources reported by the configuration tool in an equivalent inspection context.
3. **Actual behavior:** database connection, advertised URLs, and a representative login flow.

Scope output to the keys under investigation. Never dump the entire environment, command line, or config file into public tickets; those places can contain passwords and tokens. Do not rely blindly on a tool's password masking either, as custom variable names or sensitive values inside URLs may not be recognized.

## 8. Verifying Hostname and Proxy from External Output

Hostname defines the URLs Keycloak advertises, including discovery metadata and links sent to users. Setting a full URL fixes public scheme, host, and port. Hostname options do not configure proxy listeners or TLS by themselves. See [hostname configuration](https://www.keycloak.org/server/hostname).

Example desired model:

```text
Browser → https://sso.example.com → reverse proxy → internal Keycloak
```

A read-only check can query the selected realm's discovery endpoint:

```bash
curl --fail --silent --show-error \
  https://sso.example.com/realms/learning/.well-known/openid-configuration
```

Check `issuer`, `authorization_endpoint`, and `token_endpoint` against actual access design. If `issuer` is wrong, trace backward from advertised output to hostname, override sources, and proxy routing. If `issuer` is right yet the application's redirect URI is rejected, inspect the client in the exact realm rather than tweaking hostname settings by guesswork.

When using `proxy-headers`, the proxy must set or overwrite trusted headers accurately; never let clients supply arbitrary values passed intact to Keycloak. Network controls and proxy source restrictions must accompany the deployment model. See the [reverse proxy guide](https://www.keycloak.org/server/reverseproxy).

Checking discovery validates only part of the OIDC surface. It does not prove every MFA policy, mapper, role, or SAML setting is correct. Choose additional test flows matching the scope of change.

## 9. Multi-Node Clusters: Same Intent, Same Result

A configuration mistake may affect only a fraction of logins if nodes are inconsistent. In that case, checking one healthy Pod is insufficient to declare the whole cluster healthy.

Build a node-by-node comparison table:

| Attribute | Node A | Node B | What to confirm |
|---|---|---|---|
| Image digest | Observed value | Observed value | Same release or clear rollout reason |
| Config file | Version ID | Version ID | Same server design |
| Target database | Non-secret identifier | Non-secret identifier | No accidental split of identity data |
| Advertised hostname | Observed URL | Observed URL | Matches expected public URL |
| Referenced secret | Name/version | Name/version | Planned rotation picked up |
| Start timestamp | Timestamp | Timestamp | Spot which node has not been replaced yet |

Not every key must be identical: node names or bind addresses may differ by design. What must align are shared system decisions, while explicitly documenting permitted differences.

Updating secret data or files in the deployment source also does not prove every process is using the new values. Understand how each component picks up changes and verify after rollout. Never assume all server options support dynamic reload.

## 10. A Repeatable Investigation Workflow

When "a config change had no effect," proceed in this order:

1. **Describe the mismatch with evidence.** For example, issuer shows the old URL, database connection is denied, or only one node errors; avoid vague claims like "Keycloak ignored the config."
2. **Pinpoint the target.** Identify environment, version, image, node, realm, and client involved.
3. **Classify the configuration layer.** Separate server options, realm data, and external infrastructure.
4. **Gather input sources.** Check args first, then environment, selected file, and relevant secret sources; for optimized images, also record build details.
5. **Resolve same-key then cross-key interactions.** Apply precedence, then inspect relationships such as `db-url` versus `db-url-host`.
6. **Update the primary managed source.** Re-render and redeploy through normal pipelines, avoiding lingering opaque overrides.
7. **Verify across every affected node.** Pair config checks with representative behavior; record outcomes and rollback path.

A brief diagnostic log can follow this template:

```text
Symptom: advertised issuer shows old URL
Target: production / learning realm / node B
Expected: https://sso.example.com/realms/learning
Key under investigation: hostname
Winning source: startup args generated by deployment template
Edited but non-winning source: config file mounted into container
Change: updated template, removed stale override, redeployed
Verification: resolved sources and discovery match across all nodes
Secrets: no values included in report
```

The value of the log lies in linking symptom, root cause, and post-fix evidence. Writing only "restarted successfully" fails to explain why the next deployment will preserve expected behavior.

## 11. Self-Check Exercise

### Scenario

A cluster has two nodes. Operations wants to move the login URL to `https://login.example.com` and update the MFA policy for the `employees` realm.

- Both nodes mount a file containing `hostname=https://login.example.com`.
- Node A has no hostname CLI flag; node B still runs with `--hostname=https://old-login.example.com`.
- The realm JSON was edited to require MFA, yet the `employees` realm already existed before startup import was enabled.
- Inspecting files on both nodes shows the new contents.

Identify two reasons why inspecting the files alone is insufficient and state what evidence should be collected.

### Suggested Explanation

First, node B still carries a hostname CLI argument with higher precedence than the file. Record actual startup args per node and check advertised URLs through the designed access path. Hitting the load balancer once may not represent the entire cluster.

Second, a new JSON file does not prove an existing realm was updated. Read the live authentication flow and applied configuration of the `employees` realm, then run a login flow using an appropriate test account. Realm data changes should flow through controlled administrative tooling with verification and rollback plans.

These two bugs belong to two different layers. Removing the hostname override fixes the advertised URL; updating the realm fixes the MFA policy. Keeping causes separate prevents altering a valid config in one layer to mask a bug in another.

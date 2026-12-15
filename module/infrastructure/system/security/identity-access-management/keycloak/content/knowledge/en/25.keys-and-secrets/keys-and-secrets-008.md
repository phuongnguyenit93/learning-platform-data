# Supported Secret Configuration Sources and Vaults

Keycloak needs many secrets to operate: database connection passwords, LDAP bind credentials, SMTP passwords, or client secrets when connecting to external identity providers. Choosing where to store these values is only part of the job. Operators must also know which mechanism Keycloak uses to read them, when it reads them, and within what scope.

In the **Keys and Secrets** chapter, this article distinguishes server configuration sources from realm-level vault mechanisms, explains the options Keycloak provides, and shows how to connect them to infrastructure secret management systems. Content applies to centralized identity management platforms generally without diving into Java, Spring, or implementing an SPI in a specific language.

## 1. Learning Objectives

After this lesson, learners can:

- Choose a secret delivery mechanism based on the component actually consuming it.
- Distinguish `keycloak.conf`, environment variables, config keystore sources, and Vault SPI.
- Recognize built-in file vaults and keystore vaults, along with the limits of each mechanism.
- Map `${vault.key}` expressions to the right filename or alias per realm.
- Design secret authorization, distribution, rotation, and recovery across multiple instances.
- Verify an integration with an external secret store rather than inferring support from product names.

Support scope varies by Keycloak version and distribution. During deployment, verify documentation for the exact version, options listed by `build --help` and `start --help`, and which fields a component actually supports. Examples in this article are illustrative snippets, not complete production configurations.

## 2. Four Questions Before Choosing a Secret Source

For each secret, determine:

1. **Who uses it?** The Keycloak server at startup, a realm component, or an external client application?
2. **Which mechanism reads it?** A server config option, a Vault SPI reference, or another integration's logic?
3. **When is it read?** At process startup, when a component is created, when opening connections, or during a business operation?
4. **Who is authorized to change it?** Infrastructure admins, realm admins, target-service owners, or automated controllers?

For instance, the database password must be ready for the server to open connections. Meanwhile, an LDAP bind credential belongs to a user federation provider configuration in a realm. Both are password strings, yet they travel through two different resolution paths.

```text
Organization's secret management store
    ├─ server configuration delivery mechanism
    │      → environment variables / config file / config keystore
    │      → server options, e.g., db-password
    │
    └─ delivery mechanism for Vault SPI
           → file directory / vault keystore
           → referenced inside supported realm fields
```

Do not start with "put every secret into the vault" before identifying which branch can actually supply the value to the target component.

## 3. Server Configuration Sources and Precedence

Keycloak provides four server configuration sources. Precedence from highest to lowest is command-line parameters, environment variables, configuration file, and config keystore source. When an option appears in multiple sources, the higher-precedence source decides the value. Corresponding syntax can be shown in the table below. [Keycloak — Configuring sources](https://www.keycloak.org/server/configuration#_configuring_sources_for_keycloak).

| Source | Name of the same option | Operational characteristics |
|---|---|---|
| Command line | `--db-password` | Visible in launch commands and process management tools |
| Environment variable | `KC_DB_PASSWORD` | Convenient for runtime or orchestration platforms injecting values |
| Configuration file | `db-password` | Defaults typically to `conf/keycloak.conf` |
| Config keystore | `kc.db-password` | Sensitive values stored inside a configuration keystore |

### 3.1. Configuration Source Does Not Alone Determine Security

Environment variables are not automatically encrypted just because they stay out of Git. Anyone with appropriate access to processes, containers, or management tools can read them. A configuration file can be safer than a CLI command containing secrets if the file has narrow permissions and is excluded from images, logs, and uncontrolled backups.

Conversely, the word "keystore" does not eliminate the problem of distributing the keystore unlock password. Security depends on the entire lifecycle: value generation, distribution, reading, in-memory use, rotation, revocation, and copy cleanup.

### 3.2. Source Conflicts Are a Common Cause of Bugs

Suppose operations updates a password in the config keystore while an old `KC_DB_PASSWORD` variable still lingers in the Deployment. Keycloak continues taking the value from the higher-precedence environment variable. Having "updated the store" does not prove the process uses the new value.

For a given secret, establish one authoritative source and one documented delivery path. When switching sources, remove or disable the old source at the right time and inspect actual startup configuration without printing secrets.

Never leave fallback default passwords in production configuration so processes still start when secret delivery fails. That masks distribution outages and silently uses uncontrolled credentials.

## 4. Environment Variables and Configuration Files

Environment variables fit when the deployment platform injects secrets into the process environment. You can use option names directly such as `KC_DB_PASSWORD`, or have the config file reference an environment variable via supported syntax:

```properties
# Illustrative keycloak.conf snippet
db=postgres
db-url=jdbc:postgresql://database.internal:5432/keycloak
db-username=keycloak_service
db-password=${KEYCLOAK_DATABASE_PASSWORD}
```

In this example, the deployment system must supply `KEYCLOAK_DATABASE_PASSWORD` before Keycloak starts. The file holds only the reference name, while the actual value still resides in the environment and memory at runtime.

Distinguish two kinds of expressions:

| Expression | Context |
|---|---|
| `${KEYCLOAK_DATABASE_PASSWORD}` | Resolves a server config property from an environment variable |
| `${vault.ldapBind}` | Resolves a secret via Vault SPI in a supported realm field |

You cannot replace every server password with `${vault.anyName}` and assume Vault SPI handles it. Conversely, a realm configuration field does not automatically gain access to arbitrary server environment variables merely because the syntax uses `${...}`.

### Special Characters and Intact Content

A secret can contain `$`, slashes, quotes, or newlines. Value strings also pass through shells, YAML, config parsers, and connection libraries. Verify value preservation along the exact deployment path.

Never alter real passwords by stripping special characters merely to dodge config errors. Use quoting, escaping, or literal passing mechanisms documented for your version. Never enable shell tracing or dump full environments while troubleshooting.

Similarly, do not assume every `KC_...` variable supports a `_FILE` variant to read secrets from paths. Use file-reading variants or options only when Keycloak or your specific entrypoint explicitly documents that support.

## 5. Server Config Keystore Source

Config keystore provides sensitive server options. Keycloak provides `config-keystore`, `config-keystore-password`, and `config-keystore-type`; the documented default type is `PKCS12`. The entry for the database password uses name `kc.db-password` and must be created in the secret-entry format required by Keycloak. [Keycloak — Sensitive options using a KeyStore](https://www.keycloak.org/server/configuration#_setting_sensitive_options_using_a_java_keystore_file).

Example startup when the store file is prepared and the unlock password is provided by runtime config:

```bash
bin/kc.sh start --optimized \
  --config-keystore=/run/keycloak-config/config-secrets.p12 \
  --config-keystore-type=PKCS12
```

The unlock password can be supplied via `KC_CONFIG_KEYSTORE_PASSWORD`. The command above neither prints nor assigns that secret value. Other server options, TLS, and build settings must be prepared separately.

Checks to perform:

- Keystore file is mounted at the exact path on every instance.
- The Keycloak service account can read the file; unrelated accounts have no read permission.
- The unlock password is supplied via a governed path, separated appropriately from the keystore file.
- Aliases match server property names, such as `kc.db-password`, matching the target option.
- No overriding values remain from CLI, environment, or config files.

### Config Keystore Differs from Vault Keystore

Both mechanisms can use PKCS12 files, yet serve different purposes and namespaces:

| Property | Config keystore | Vault keystore |
|---|---|---|
| Consumer | Server configuration | Vault-integrated realm fields |
| Path option | `config-keystore` | `vault-file` |
| Password option | `config-keystore-password` | `vault-pass` |
| Alias example | `kc.db-password` | `learning_ldapBind` with default resolver |
| Reference syntax | By server property name | `${vault.ldapBind}` inside matching realm |

Do not place alias `kc.db-password` into a vault keystore and expect option `db-password` to read it. Nor should you pass a config keystore path to `vault-file` merely because both files share an extension.

## 6. What Does the Built-In Vault SPI Support?

Keycloak includes two built-in Vault SPI implementations: **file vault** and **keystore vault**. File vault reads secrets from files in a directory; keystore vault reads secrets from a password-protected store. Corresponding option values are `file` and `keystore`. [Keycloak — Using a vault](https://www.keycloak.org/server/vault).

That does not mean `--vault` accepts arbitrary product names of external secret managers. The word "vault" in Keycloak denotes the integration mechanism, not a built-in direct connection to HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, or Google Secret Manager.

### Supported Field Scope

Common fields with vault integration include:

- Realm SMTP password.
- LDAP user federation bind credential.
- OIDC identity provider client secret when Keycloak acts as a broker.

Current Server Administration documentation also lists client secrets for confidential OIDC clients. Verify this on your exact version, as scope in older releases and guide pages can vary. Seeing a box labeled "Client Secret" does not automatically mean every client authenticator or flow reads Vault SPI. [Keycloak Server Administration — Using a vault to obtain secrets](https://www.keycloak.org/docs/latest/server_admin/#_vault-administration).

Confusions to avoid:

| Item | Automatically moved to Vault SPI just by enabling vault? |
|---|---|
| Server database connection password | No; needs appropriate server config source |
| All user passwords in the realm | No; these are credential data with separate storage |
| All realm token signing private keys | No; realm key providers are a separate mechanism |
| Existing client secrets in the database | No automatic bulk migration just from enabling provider |
| Realm fields supporting vault references | Uses vault only when references are configured properly and resolved by provider |

Vault SPI lets you replace inline values at integration points with a reference. It is not a general encryption layer for all data inside Keycloak's database.

## 7. File Vault: Mapping Realms and Secret Names

To use file vault in an optimized build, enable the provider at build time:

```bash
bin/kc.sh build --vault=file
```

At runtime, configure the secret directory:

```bash
bin/kc.sh start --optimized --vault-dir=/run/keycloak-vault
```

These are command fragments; other build options and runtime settings must be supplied per environment. Never copy secrets into the image merely so the directory exists during build.

For realm `learning`, logical key `ldapBind`, and default resolver, an illustrative layout is:

```text
/run/keycloak-vault/
    learning_ldapBind
```

File `learning_ldapBind` holds the bind credential value. In the **Bind Credential** field of the LDAP provider in realm `learning`, enter:

```text
${vault.ldapBind}
```

The realm is injected into the entry name by the resolver. Inside the realm's field, do not repeat the realm as `${vault.learning_ldapBind}` if the goal is reading file `learning_ldapBind` with the default resolver. This is the distinction between the **logical name in the expression** and the **resolved physical name**.

### Underscores and Resolvers

The default `REALM_UNDERSCORE_KEY` resolver joins realm and key with a single `_`; existing `_` characters in either component are escaped by doubling. Example:

```text
realm:          customer_east
logical key:    ldap_bind
expression:     ${vault.ldap_bind}
physical entry: customer__east_ldap__bind
```

`KEY_ONLY` drops the realm prefix, reducing name separation. Adding it as a fallback resolver can cause multiple realms to read the same secret if realm-scoped lookup fails. Use intentionally only after assessing access boundaries. [Keycloak Server Administration — Key resolvers](https://www.keycloak.org/docs/latest/server_admin/#_vault-administration).

Naming conventions do not replace OS file permissions. If the same process can read all files in the directory, it can still access that data. When stronger tenant isolation is needed, evaluate process architecture, admin permissions, and mount scopes.

### Security Properties of File Vault

File vault does not automatically encrypt file contents. Even if files come from an encrypted secret manager, secrets appear readable at the point of consumption.

Protect:

- Directory and file permissions scoped to the Keycloak service account.
- Write permissions to prevent unauthorized credential or path modification.
- Read-only mounts for consuming containers when writing is unnecessary.
- Copies, volume snapshots, diagnostic collectors, and backups.
- Content integrity, especially accidental trailing newlines when generating files via shell commands.

Never inspect configuration by reading and printing secret files. Check existence, permissions, expected length, and live target connections without exposing values.

## 8. Keystore Vault: Adding a Store Unlock Password

Another option is building with:

```bash
bin/kc.sh build --vault=keystore
```

At runtime, provide store path and type:

```bash
bin/kc.sh start --optimized \
  --vault-file=/run/keycloak-vault/realm-secrets.p12 \
  --vault-type=PKCS12
```

The vault unlock password is supplied via `vault-pass`, such as via runtime variable `KC_VAULT_PASS`. Option names and environment variables are published in Keycloak's configuration reference. [Keycloak — Vault configuration options](https://www.keycloak.org/server/all-config#category-vault).

Aliases inside the store follow the resolver, e.g., `learning_ldapBind`; the realm LDAP field still uses `${vault.ldapBind}`. Entries must be created as secret entries compatible with the provider, not public-key-only certificate entries.

Keystore vault fits when secrets on disk require password protection, yet still requires answering:

1. Who holds the store unlock password and supplies it to Keycloak?
2. What can someone gaining both file and password do?
3. Who creates new stores and verifies no aliases are missing?
4. When replacing the store file, when do instances reload it?
5. How do you recover if the file or unlock password is lost?

Never store the unlock password right next to the file in an unprotected deployment bundle and call them two independent layers. Workload identity, secret delivery systems, or platform protections can supply the unlock password; document clearly who can access each piece.

File vault and keystore vault are distinct provider choices in this example. Do not assume running two consecutive builds creates a fallback chain between stores. If multiple sources or fallbacks are needed, a supported mechanism and explicit policy are required.

## 9. Kubernetes Secrets and External Secret Stores

Kubernetes Secrets can inject data as environment variables or mounted files. Base64 in `data` fields is encoding, not secret encryption. Govern RBAC, Pod creation rights, and cluster encryption at rest per infrastructure policy. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

### 9.1. Supplying Database Password via Environment Variable

This Pod specification snippet references an existing Secret:

```yaml
containers:
  - name: keycloak
    env:
      - name: KC_DB_PASSWORD
        valueFrom:
          secretKeyRef:
            name: keycloak-database-credentials
            key: password
```

The path here is Kubernetes Secret → environment variable → server configuration source. No Vault SPI reference appears in this example.

### 9.2. Supplying LDAP Bind Credential via File Vault

A file vault mount snippet may look like:

```yaml
containers:
  - name: keycloak
    env:
      - name: KC_VAULT_DIR
        value: /run/keycloak-vault
    volumeMounts:
      - name: realm-vault
        mountPath: /run/keycloak-vault
        readOnly: true
volumes:
  - name: realm-vault
    secret:
      secretName: keycloak-learning-vault
      items:
        - key: ldapBind
          path: learning_ldapBind
```

The container image must be built with file vault enabled; this YAML snippet does not enable the provider at build time. Also configure file permissions and reader user/group to match actual Pod security policy.

The Secret contains key `ldapBind`, while `items.path` maps it to filename `learning_ldapBind`. The realm field uses `${vault.ldapBind}`. These three names serve distinct roles and need not be identical.

### 9.3. External Stores Can Connect via a Delivery Layer

An external secret manager can supply data via an agent, sidecar, CSI driver, sync controller, or deployment pipeline. In this pattern, distinguish:

```text
External secret store
    → synchronization / delivery component
    → environment variable or file readable by Keycloak
    → native Keycloak mechanism
```

In this model, Keycloak does not necessarily call the external store's API. Store authentication, refresh, caching, and auditing may belong to the delivery component.

If using a custom provider calling an external store directly, that is a different integration: confirm provenance, version compatibility, support lifecycle, and error handling. Having a Vault SPI extension point in Keycloak does not prove every third-party provider is supported by the Keycloak project. [Keycloak Server Developer Guide — Vault SPI](https://www.keycloak.org/docs/latest/server_development/#_vault-spi).

This lesson does not require writing providers. When selecting solutions, prioritize evidence of the secret-read path and operational behavior rather than matching a product name containing "vault".

## 10. When Using Keycloak Operator

Keycloak Operator exposes Secret reference fields for several configurations, such as database passwords, TLS, and additional options. When an official Custom Resource field exists, use it so the Operator manages configuration completely.

Example Keycloak CR snippet:

```yaml
spec:
  db:
    vendor: postgres
    passwordSecret:
      name: keycloak-database-credentials
      key: password
```

`additionalOptions` can use Secret references for options lacking dedicated fields. Do not put every setting into `spec.env`: part of Operator logic does not inspect those values for decisions. The Operator also watches referenced Secrets and triggers rolling restarts when meaningful changes occur; verify behavior for your Operator version. [Keycloak Operator — Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

Never directly edit Operator-generated Deployments and treat edits as permanent configuration. Subsequent reconciles can overwrite state back to the CR. Likewise, changing a Secret outside reference paths known to the Operator is not guaranteed to trigger the same update behavior.

## 11. Changing a Secret Does Not Mean Immediate Reload

Secret rotation spans multiple stages:

```text
New value generated
    → target service accepts it
    → delivery system updates
    → file / environment / store on each instance changes
    → Keycloak reads the new value
    → new connections or operations use the new value
    → old value revoked
```

For secrets supplied as environment variables, a running process's environment does not change when the source object changes. Process recreation or an equivalent rollout mechanism is required.

Kubernetes updates Secret volumes with eventual consistency; `subPath` mounts receive no automatic updates. Even once files change on disk, verify whether the Keycloak component re-reads them or keeps old values/connections cached. [Kubernetes — Using Secrets as files](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

Therefore, never promise "zero-restart secret rotation" solely because a vault lives outside the database. Check each provider, version, and consumer. Unless documented reload behavior is guaranteed, plan restarts or component recreation in a verified manner.

### Open Connections Can Mask Problems

Database or LDAP connection pools can continue operating over previously authenticated connections. A passing check right after a password change does not prove the next new connection uses the new credential.

Verification plans must force a fresh connection or authentication in a test environment. Measure when all instances use the new version before revoking the old value, unless incident response demands immediate blocking.

## 12. Build Time, Runtime, and the Risk of Baking Secrets into Images

Selecting providers such as `vault=file` is a build-time decision in the optimized model. Mount paths and actual secrets belong to runtime. Separating these two stages lets the same image travel across environments without carrying environment-specific credentials.

A critical Keycloak rule is that build options are persisted in plaintext; never place sensitive data in build options, even when the input source is a keystore. Supply runtime credentials via appropriate configuration mechanisms. [Keycloak — Creating an optimized build](https://www.keycloak.org/server/configuration#_creating_an_optimized_keycloak_build).

Common paths creating unintended copies include:

- `COPY`ing a secret file in one container layer and deleting it in a later layer.
- Setting secrets in a Dockerfile or build arguments recorded in image metadata.
- Printing startup commands containing secret values in CI/CD logs.
- Dumping full environments or configs while debugging.
- Placing realm exports, backups, or diagnostic artifacts in broadly readable locations.

Storing vault references inside a realm can reduce inline secret placement in that field, yet does not make every export automatically safe. Exports may still hold other sensitive data or internal structural details. Protect artifacts according to the actual data inside them.

## 13. Permission Boundaries and Availability

### 13.1. Read Access and Modification Access Must Both Be Governed

Anyone able to read a secret can use the credential. Anyone able to write configuration can redirect where Keycloak connects or disrupt authentication. With passwords for overly privileged accounts, impact can exceed the intended feature.

Therefore:

- Grant service accounts least privilege on target databases, LDAP, or SMTP servers.
- Restrict which secrets each deployment can mount or fetch via API.
- Separate secret content management rights from secret read rights where platform allows.
- Audit accesses and modifications without logging secret values.
- Periodically audit unused secrets and stale access grants.

Per-realm references help organize names and curb mix-ups, yet do not protect against an infrastructure admin who holds full access to the process or filesystem.

### 13.2. External Stores Are Operational Dependencies

If Keycloak calls an external store on the request path, latency or outages can affect logins, email delivery, or LDAP lookups. If secrets are pre-synced to files, know whether stale files remain usable if the sync agent loses connectivity.

For every model, decide:

| Question | Required decision |
|---|---|
| Secret unavailable at startup | Block readiness or fail startup? |
| Secret missing or empty | Component fails explicitly or accidentally tries empty auth? |
| External store temporarily errors | Who governs timeout, retry, and backoff? |
| Local copy exists | How long may old values remain acceptable? |
| Service credential expires | Are advance alerts and renewal workflows in place? |
| Recovery after disaster | Can both secrets and store unlock info be recovered? |

Never handle lookup failures by falling back to a hardcoded password. If a feature needs a secret and has no valid value, that feature must fail observably. Simultaneously distinguish infrastructure dependency failures from users mistyping passwords.

## 14. Choosing Mechanisms by Need

| Need | Selection direction | Points to verify |
|---|---|---|
| Database password from runtime | Environment variable, protected config file, or config keystore | Precedence order; restarts; opening new connections |
| Pre-mounted LDAP/SMTP secrets | File vault on supported fields | Entry naming; file permissions; reload behavior |
| Realm secrets needing encrypted file store | Keystore vault | Entry type; aliases; unlock password |
| Deployments managed by Operator | Secret references in appropriate CR fields | Field scope; reconciliation; rolling restarts |
| Organization already runs central secret manager | Inject env/files via delivery component or vetted provider | Workload identity; versions; audit; failure modes |
| Requirement to move all secrets out of database | Inventory each data type and integration | No blanket conclusion merely from enabling Vault SPI |

You do not need the same mechanism for every secret type. A system may use Operator Secret references for the database and file vault for LDAP. What must stay consistent are authoritative sources, permission boundaries, and update workflows.

## 15. Integration Verification Practice

In a test realm and test environment, choose a specific feature secret, such as an LDAP bind credential. Use a narrowly scoped test account and safely changeable values.

1. Confirm the field supports vault on the running version.
2. Choose file or keystore provider, build with right flags, and deploy artifacts.
3. Create entries per realm and resolver, delivering secrets via governed deployment paths.
4. Configure logical references, e.g., `${vault.ldapBind}`.
5. Execute actual connection operations to confirm the secret is used.
6. Test wrong entry names or missing read permissions; confirm the feature does not silently use another value.
7. Rotate the secret at both target service and secret source in proper sequence.
8. Verify across all instances, including fresh connection creation and restarts.
9. Confirm logs, manifests, and artifacts contain no values outside permitted places.
10. Test recovering files/stores, unlock passwords, and reference configs in an isolated environment.

Record evidence via non-sensitive secret versions or identifiers, update timestamps, per-instance status, and connection outcomes. Never use printing secret values as evidence.

Upon completion, operations must be able to trace each secret's path from source to consumer, why the mechanism is supported, and how the system reacts when values are unreadable. That is what makes secret configuration governable, rotatable, and recoverable across a multi-realm, multi-instance Keycloak deployment.

# Combining Git with a Secret Store and Testing Authorization

In a Spring Cloud Config system, Git is well suited for managing operational properties that can be reviewed alongside source code, while Vault is well suited for storing passwords, API tokens, and credentials requiring access control. Config Server can combine both sources into a single Environment by application and profile. However, when the server holds permission to read many secrets, it also becomes a security boundary: every Config Client must be able to read only the configuration belonging to itself.

This lab builds a Config Server using Git for regular configuration and HashiCorp Vault KV v2 for secrets. The two clients are `orders-service` and `payment-service`. Learners will create the Git repository, start Vault, grant read policies to Config Server, configure precedence order, implement HTTP Basic authentication with per-application access control, and test both valid and cross-application access.

Expected outcomes:

- Config Server reads configuration from Git and secrets from Vault.
- Clients receive a merged Environment by application/profile.
- Secrets stay out of Git and clients do not need to hold a Vault token.
- `orders-service` can read `orders-service` configuration but is denied when requesting `payment-service`.
- `payment-service` can read only `payment-service` configuration.
- You can prove which source wins when both backends declare the same key.

## 1. Lab Architecture

The setup consists of a Git repository, a Vault server, a Config Server, and two Config Clients:

~~~mermaid
flowchart TD
    G[Git repository<br/>non-secret configuration] --> CS[Spring Cloud Config Server]
    V[Vault KV v2<br/>credentials and tokens] --> CS
    O[orders-service<br/>Basic identity: orders-service] -->|GET /orders-service/prod/main| CS
    P[payment-service<br/>Basic identity: payment-service] -->|GET /payment-service/prod/main| CS
    CS -->|Environment: Git + Vault| O
    CS -->|Environment: Git + Vault| P
    CS -->|Vault token / policy| V
    CS -->|Read-only deploy token| G
~~~

Config Server uses two backends:

- **Git** stores timeouts, feature flags, queue names, non-secret endpoints, and default settings.
- **Vault KV v2** stores database usernames/passwords, API tokens, and sensitive values.
- **Config Server** authenticates clients, checks the application path, reads both backends, and returns the merged Environment.
- **Config Client** only needs credentials to call Config Server. Clients do not need a Git token or Vault token in the server-side Vault authentication model.

Permission scope to remember: Config Server may be able to read many paths in Vault, but each client must only be allowed to request the application its identity represents. Without per-application authorization checks, an authenticated client could simply change the URL from `orders-service` to `payment-service` to retrieve another service's secrets.

## 2. Prepare Tools and Workspace Structure

Prerequisites:

- JDK and Maven compatible with your project's Spring Boot/Spring Cloud versions.
- Git CLI.
- Vault CLI and a Vault server for the lab environment.
- `curl`; `jq` is useful for checking JSON without printing secrets.
- An IDE to run Config Server and both clients.

Create the workspace:

~~~text
config-security-lab/
├── config-repo/
│   ├── application.yml
│   ├── orders-service-prod.yml
│   └── payment-service-prod.yml
├── config-server/
│   ├── pom.xml
│   └── src/main/
│       ├── java/com/example/configserver/
│       │   ├── ConfigServerApplication.java
│       │   └── ConfigServerSecurity.java
│       └── resources/application.yml
├── orders-service/
│   ├── pom.xml
│   └── src/main/resources/application.yml
└── payment-service/
    ├── pom.xml
    └── src/main/resources/application.yml
~~~

Separating the configuration repository from client source code lets you review and release configuration independently. In the lab, `config-repo` can be a local Git repository. In production, use a remote Git server with a read-only deploy token or project token.

Do not create files containing real passwords in the workspace or commit them to Git. Secrets in this lab are supplied directly to Vault via environment variables or a secret manager.

## 3. Create the Git Repository for Non-Secret Configuration

Create the shared `application.yml` file:

~~~yaml
platform:
  region: ap-southeast-1
  connect-timeout: 2s

config:
  release-id: lab-release-001
  precedence-probe: from-git

observability:
  metrics-enabled: true
~~~

This file holds shared properties and a precedence-testing key. The `precedence-probe` key will also be declared in Vault to demonstrate that the higher-priority backend wins on conflict.

Create `orders-service-prod.yml`:

~~~yaml
orders:
  feature:
    reservation-enabled: true
  http:
    read-timeout: 3s
  retry:
    max-attempts: 3

spring:
  datasource:
    hikari:
      maximum-pool-size: 12
~~~

Create `payment-service-prod.yml`:

~~~yaml
payment:
  feature:
    fraud-check-enabled: true
  http:
    read-timeout: 4s
  retry:
    max-attempts: 2
~~~

Initialize Git:

~~~bash
cd config-repo
git init
git add application.yml orders-service-prod.yml payment-service-prod.yml
git commit -m "Add non-secret application configuration"
git branch -M main
~~~

Config Server will use the `main` label for the Git backend. In production, release via immutable tags or commit SHAs for reproducibility and rollback. Git files must never contain passwords, tokens, private keys, or decrypted credentials.

If using a remote repository, Config Server can receive Git read credentials from a secret manager:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
          default-label: main
~~~

The Git token must have read-only access strictly to the required repository. Never embed tokens in the URI or Docker image.

## 4. Start Vault for the Lab Environment

You can use a Vault dev server on a local machine for practice. For example:

~~~bash
vault server -dev -dev-listen-address=127.0.0.1:8200
~~~

Open another terminal and set the address:

~~~bash
export VAULT_ADDR=http://127.0.0.1:8200
read -r -s -p "Vault dev root token: " VAULT_TOKEN
printf '\n'
export VAULT_TOKEN
~~~

The Vault dev server uses an administrative token for lab convenience and lacks production durability. Run it only on loopback or in an isolated local environment; never expose the dev server port on shared networks, never use a root token in production, and never reuse lab tokens in real systems.

Create a dedicated KV v2 mount:

~~~bash
vault secrets enable -path=config-kv kv-v2
vault secrets list
~~~

Verify that the `config-kv` mount is version 2. KV v2 tracks metadata/versions per secret. When using the Spring Cloud Config Vault backend, set `kv-version` to 2 so the server calls the internal API paths containing `data/`.

## 5. Create Secrets by Application and Profile

By default, Spring Cloud Config's Vault backend uses the secret backend name, default key `application`, and a comma as the profile separator. Because this lab uses the `config-kv` mount, paths are organized as follows:

| KV v2 Path | Scope |
| --- | --- |
| config-kv/application | Shared secrets for all applications |
| config-kv/application,prod | Shared secrets for all applications running with the `prod` profile |
| config-kv/orders-service | Default secrets for `orders-service` |
| config-kv/orders-service,prod | Secrets for `orders-service` under the `prod` profile |
| config-kv/payment-service | Default secrets for `payment-service` |
| config-kv/payment-service,prod | Secrets for `payment-service` under the `prod` profile |

The two contexts `application` and `application,prod` are shared contexts: the Vault backend can return them to any Config Client. Place here only secrets intentionally shared across all applications, such as an architecturally approved shared credential. Do not place `orders` or `payment` database passwords, API tokens, or private credentials into shared contexts; keep them in `orders-service[,prod]` or `payment-service[,prod]`.

In terms of retrieval scope, the `application` context is shared across all Config Clients; `application,prod` is shared across all Config Clients using the `prod` profile. Both contexts must hold only secrets deliberately shared across that entire scope. Service-specific credentials for `orders-service` and `payment-service` always belong in each application's dedicated path.

Create secrets for `orders-service`:

~~~bash
umask 077
chmod 600 /run/credentials/orders-service-prod.json
vault kv put -mount=config-kv orders-service,prod \
  @/run/credentials/orders-service-prod.json
~~~

Create secrets for `payment-service`:

~~~bash
chmod 600 /run/credentials/payment-service-prod.json
vault kv put -mount=config-kv payment-service,prod \
  @/run/credentials/payment-service-prod.json
~~~

Those two JSON files are generated outside Git by a secret provisioning pipeline, containing the keys matching the example (username, password, API token, and `config.precedence-probe`). The pipeline must write files with `0600` permissions, a `0700` parent directory, and delete temporary files after loading into Vault. `vault kv put @file` passes only the file path in `argv`; secret values never appear on the command line, in shell history, or in process listings. Never use `cat`, `type`, or `jq` to print the file contents.

The value `config.precedence-probe=from-vault` intentionally collides with the key in Git. Once Config Server's repository order is configured, clients will receive the value from the higher-precedence backend.

## 6. Create a Least-Privilege Read Policy for Config Server

Config Server needs to read the application paths and shared contexts. For KV v2, the policy must use API paths containing the `data/` segment. Example policy file:

~~~hcl
path "config-kv/data/application" {
  capabilities = ["read"]
}

path "config-kv/data/application,prod" {
  capabilities = ["read"]
}

path "config-kv/data/orders-service" {
  capabilities = ["read"]
}

path "config-kv/data/orders-service,prod" {
  capabilities = ["read"]
}

path "config-kv/data/payment-service" {
  capabilities = ["read"]
}

path "config-kv/data/payment-service,prod" {
  capabilities = ["read"]
}
~~~

Save the content above as `config-server-read.hcl` and load the policy:

~~~bash
vault policy write config-server-read config-server-read.hcl
VAULT_TOKEN_FILE="$HOME/.config/vault/config-server-token"
install -d -m 700 "$(dirname "$VAULT_TOKEN_FILE")"
umask 077
vault token create -policy=config-server-read -ttl=1h -renewable=true -format=json \
  | jq -er '.auth.client_token' > "$VAULT_TOKEN_FILE"
chmod 600 "$VAULT_TOKEN_FILE"

# Switch the CLI from the dev/root token to the scoped Config Server token.
unset VAULT_TOKEN
export VAULT_TOKEN="$(< "$VAULT_TOKEN_FILE")"
vault token lookup -format=json | jq -e '{
  hasConfigServerRead: (.data.policies | index("config-server-read") != null),
  hasRoot: (.data.policies | index("root") != null),
  renewable: .data.renewable,
  ttlSeconds: .data.ttl
}'
~~~

The token is written only to a file with `0600` permissions; the token creation output is filtered directly into the file without displaying on the terminal. After `unset` and reloading from file, subsequent Vault CLI commands use the scoped token in `VAULT_TOKEN`, no longer using the dev/root token. Config Server receives the same token via secret injection; do not give this token to `orders-service` or `payment-service`.

The policy here grants Config Server read access for both applications. Restricting each Config Client is enforced at Config Server via an authorization policy. This is a critical trust boundary: if Config Server is compromised or authorization is misconfigured, the server-side identity could read multiple secrets. In larger environments, split Config Servers by trust domain or use separate Vault identities/policies per application group.

Do not grant `list`, `write`, `delete`, or `sudo` if Config Server only needs to read secrets. If a backend version requires metadata permission for a specific operation, add it only after identifying the actual request and inspecting audit logs.

Verify capabilities using the scoped identity just loaded. Config Server's token serves both `orders` and `payment`, so it must be able to read both application paths; test an application outside the allowlist to prove read access is restricted:

~~~bash
# Allowed application path.
vault token capabilities -format=json config-kv/data/orders-service,prod \
  | jq -e 'index("read") != null'

# Config Server also needs this second served application path.
vault token capabilities -format=json config-kv/data/payment-service,prod \
  | jq -e 'index("read") != null'

# An application outside this Config Server allowlist must be denied.
vault token capabilities -format=json config-kv/data/payroll-service,prod \
  | jq -e 'index("deny") != null'

# The allowed data path must not grant write.
vault token capabilities -format=json config-kv/data/orders-service,prod \
  | jq -e 'index("read") != null and index("write") == null'

# KV v2 list is checked on the metadata path and must be denied.
vault token capabilities -format=json config-kv/metadata/orders-service,prod \
  | jq -e 'index("deny") != null and index("list") == null'
~~~

Do not pass a token as an argument to `vault token capabilities`; when the token argument is omitted, Vault CLI inspects the authenticated token in `VAULT_TOKEN` via the `capabilities-self` endpoint. Because Config Server must read both `orders` and `payment`, denying the `payment` path in Vault would prevent the payment client from fetching configuration. Preventing `orders-client` from reading `payment` is enforced at Config Server's HTTP layer in AUTH-03; the Vault policy here scopes the server identity to the declared application paths.

### Renewing and Reissuing One-Hour TTL Tokens

The lab token is created renewable with a one-hour TTL. While the token is still valid, renew the current token and output metadata only:

~~~bash
vault token renew -increment=1h -format=json \
  | jq -e '{renewable: .auth.renewable, ttlSeconds: .auth.lease_duration}'
~~~

If the token has expired or reached max TTL, use Vault Agent AppRole auto-auth configured by a platform admin with `token_policies=config-server-read`, `token_ttl=1h`, and a policy-defined max TTL. Role ID and Secret ID must be provisioned into files readable only by the service account with `0600` permissions; never print them or pass them in `argv`. Example Agent configuration:

If the AppRole auth method is not yet enabled, a platform admin enables it once. The admin then provisions the role in a separate administrative session (not using the scoped runtime token):

~~~bash
vault auth list -format=json | jq -e 'has("approle/")' >/dev/null \
  || vault auth enable approle
vault write auth/approle/role/config-server \
  token_policies=config-server-read token_ttl=1h token_max_ttl=4h \
  secret_id_ttl=24h secret_id_num_uses=1
~~~

Role ID and Secret ID are provisioned into protected files on the Config Server host. The commands below run under an approved admin identity/credential helper; the Secret ID is written only to a file, never echoed to the terminal:

~~~bash
ROLE_ID_FILE=/run/credentials/config-server-role-id
SECRET_ID_FILE=/run/credentials/config-server-secret-id
install -d -m 700 /run/credentials /run/secrets
umask 077
vault read -field=role_id auth/approle/role/config-server/role-id > "$ROLE_ID_FILE"
vault write -f -format=json auth/approle/role/config-server/secret-id \
  | jq -er '.data.secret_id' > "$SECRET_ID_FILE"
chmod 600 "$ROLE_ID_FILE" "$SECRET_ID_FILE"
~~~

~~~hcl
vault {
  address = "https://vault.example.internal"
  tls_skip_verify = false
}

auto_auth {
  method "approle" {
    mount_path = "auth/approle"
    config = {
      role_id_file_path = "/run/credentials/config-server-role-id"
      secret_id_file_path = "/run/credentials/config-server-secret-id"
      remove_secret_id_file_after_reading = false
    }
  }

  sink "file" {
    config = {
      path = "/run/secrets/config-server-vault-token"
      mode = "0600"
    }
  }
}
~~~

#### Rotating Single-Use SecretIDs

With `secret_id_num_uses=1`, each SecretID can be used for only one AppRole login. The SecretID file is kept so Vault Agent can re-read it, yet the value inside is consumed after a successful login; do not treat this file as a permanent credential. Vault Agent caches credentials it has read and picks up a new value if a fresh file is written to `secret_id_file_path` before the next authentication attempt.

A managed provisioning process must watch for successful AppRole logins via Vault audit logs or an equivalent operational signal. Immediately after confirming the current SecretID was used, the process generates a new SecretID and atomically replaces the file. At the same time, it monitors the age of the pending SecretID and reissues it before its 24-hour TTL expires. The Role ID can remain stable; the SecretID must be rotated after every use and prior to expiration.

The example commands below run under a provisioning identity authorized to create SecretIDs, not the scoped Config Server token. `SECRET_ID_FILE` is the path declared above:

~~~bash
SECRET_ID_NEXT_FILE="${SECRET_ID_FILE}.next"
umask 077
vault write -f -format=json auth/approle/role/config-server/secret-id \
  | jq -er '.data.secret_id' > "$SECRET_ID_NEXT_FILE"
chmod 600 "$SECRET_ID_NEXT_FILE"
mv -f "$SECRET_ID_NEXT_FILE" "$SECRET_ID_FILE"
~~~

The new file is atomically swapped on the same filesystem with `0600` permissions; the SecretID never appears in the terminal, `argv`, or logs. Vault Agent uses the new value on the next authentication. If provisioning cannot confirm the file replacement succeeded, it must alert and issue fresh credentials before the current token hits `token_max_ttl=4h`; do not wait until Config Server loses authentication. If a SecretID expires or is exposed, provisioning revokes it by accessor if available and issues a new SecretID over the same protected channel.

Run the Agent under a service manager with `0700` credentials/secrets directories and a `0600` token sink. The Agent automatically renews the token and re-authenticates via AppRole as needed. Config Server in this lab receives the token via an environment variable at startup; after the Agent issues a new token, reload it from the sink file and restart Config Server so the process uses the new token:

~~~bash
export VAULT_TOKEN="$(< /run/secrets/config-server-vault-token)"
chmod 600 /run/secrets/config-server-vault-token
# Restart config-server with the approved service supervisor.
~~~

Never reuse the dev/root token to renew or reissue runtime tokens. If AppRole credentials are revoked, stop and request a platform admin to re-provision via the secret delivery channel; never pass the Secret ID on the command line.

## 7. Configure Config Server to Use Git and Vault Simultaneously

Config Server requires these core dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
    </dependency>
</dependencies>
~~~

Use a Spring Cloud BOM compatible with your project's Spring Boot version and matching dependency management for Spring Vault. `spring-vault-core` lets Config Server use authentication methods supported by Spring Vault, such as AppRole or Kubernetes auth. This lab uses a server-side token to illustrate the basic flow; production should use workload identity instead of long-lived administrative tokens.

Application enabling Config Server:

~~~java
package com.example.configserver;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.config.server.EnableConfigServer;

@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
~~~

Configure `application.yml` for Config Server:

~~~yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  profiles:
    active: git,vault
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI:file:///opt/config-repo}
          default-label: main
          clone-on-start: true
          order: 2
        vault:
          host: ${VAULT_HOST:127.0.0.1}
          port: ${VAULT_PORT:8200}
          scheme: ${VAULT_SCHEME:http}
          backend: config-kv
          default-key: application
          profile-separator: ","
          kv-version: 2
          authentication: TOKEN
          token: ${VAULT_TOKEN}
          skip-ssl-validation: false
          order: 1

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

The two profiles `git` and `vault` activate two Environment Repository types. The `order` property controls precedence across repositories: smaller numbers have higher precedence. In this lab, Vault has `order: 1`, so it overrides Git (`order: 2`) when the same key appears in both sources.

Config Server uses a Vault token injected from the server environment. Therefore clients only send credentials to authenticate with Config Server; clients do not need to send `X-Config-Token` or hold a Vault token. With the default approach of forwarding a Vault token via `X-Config-Token`, every request to Config Server requires that token. Never use that header model for untrusted clients if the goal is to hide Vault credentials from clients.

For production, prefer Vault authentication tied to workload identity such as Kubernetes auth or properly managed AppRole. Use HTTPS to Vault, verify certificates, and keep `skip-ssl-validation=false`. Tokens should have TTLs, narrow policies, and renewal/rotation procedures; never use a root token.

## 8. Understand Precedence Between Git and Vault

With the `order` configuration above:

| Backend | Order | Role |
| --- | ---: | --- |
| Vault | 1 | Higher precedence, holds secrets and approved overrides |
| Git | 2 | Reviewed operational configuration with change history |

Git contains:

~~~yaml
config:
  precedence-probe: from-git
~~~

Vault contains:

~~~text
config.precedence-probe = from-vault
~~~

When querying Config Server for `orders-service/prod`, the expected effective value is `from-vault`. The Environment response preserves the backends' PropertySources; their order and source names verify which key wins.

By default, the Vault backend does not use labels when looking up secrets. Thus the `main` label in this lab's requests applies to Git, while Vault searches by application/profile. If secrets must be pinned by label, turn on `enable-label` and structure paths with all three segments `application`, `profile`, and `label` per the Vault backend documentation. Do not treat a Git commit SHA as a Vault KV version; record the Vault KV version separately in the release manifest.

Do not rely on precedence to hide an important setting in Vault without documentation. If the same key exists in both backends, document which backend owns the key and why it is overridden. Ideally, Git manages non-secret properties and Vault manages secrets; introduce overlapping keys only in labs or when an intentional override is required.

If using a `composite` profile with a list of repositories, list order determines precedence. If using separate backend profiles like `git,vault`, use the `order` property. Do not confuse property source ordering inside Config Server with the global precedence order of all sources in the client's Spring Environment.

## 9. Protect Config Server by Application Name

HTTP Basic only authenticates the caller. By default, an authenticated user can request configuration for any application if it knows the application name. When the Environment contains secrets, add authorization based on the application path.

For example, a client's username must match the application name it is permitted to read:

- `orders-service` may only `GET /orders-service/**`.
- `payment-service` may only `GET /payment-service/**`.
- An `orders-service` client calling `GET /payment-service/prod/main` must receive HTTP 403.

Add security code to Config Server:

~~~java
package com.example.configserver;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.authorization.AuthorizationDecision;

@Configuration
public class ConfigServerSecurity {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(
            Environment environment,
            PasswordEncoder passwordEncoder) {

        return new InMemoryUserDetailsManager(
                User.withUsername("orders-service")
                        .password(passwordEncoder.encode(
                                environment.getRequiredProperty(
                                        "ORDERS_CONFIG_PASSWORD")))
                        .roles("CONFIG_CLIENT")
                        .build(),
                User.withUsername("payment-service")
                        .password(passwordEncoder.encode(
                                environment.getRequiredProperty(
                                        "PAYMENT_CONFIG_PASSWORD")))
                        .roles("CONFIG_CLIENT")
                        .build()
        );
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/{application}/**")
                .access((authentication, context) -> {
                    String requestedApplication =
                            context.getVariables().get("application");
                    String principal =
                            authentication.get().getName();

                    boolean allowed = "GET".equals(
                            context.getRequest().getMethod())
                            && requestedApplication != null
                            && principal.equals(requestedApplication);

                    return new AuthorizationDecision(allowed);
                })
                .anyRequest().denyAll()
        );

        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This snippet uses `InMemoryUserDetailsManager` for ease of running the lab. Passwords come from environment variables and are encoded in memory by `PasswordEncoder`. Do not use an in-memory user store for multi-service production systems; replace it with an identity provider, LDAP, or OAuth2/JWT and map claims/service identities to application names.

Authorization here is based on the `application` path segment. If a client uses an application name different from its username, the request is denied. This is intentional: identity and application name must be explicitly bound. If a workload needs to read multiple applications, assign a dedicated role/policy with an allowlist rather than bypassing the check.

The `anyRequest().denyAll()` rule restricts the server to serving only the health endpoint and the checked Config API. If you add a `/monitor` webhook, encryption endpoint, or admin API, declare explicit rules for the corresponding operational identities.

## 10. Supply Credentials to Config Server

Before starting the server, supply the environment variables from a secret manager or the lab terminal:

~~~bash
export CONFIG_REPO_URI=file:///absolute/path/to/config-repo
export VAULT_HOST=127.0.0.1
export VAULT_PORT=8200
export VAULT_SCHEME=http
test -n "$VAULT_TOKEN" || { echo "Load the scoped Config Server token from the protected file created in section 6" >&2; exit 1; }
read -r -s -p "Orders Config Client password: " ORDERS_CONFIG_PASSWORD
printf '\n'
export ORDERS_CONFIG_PASSWORD
read -r -s -p "Payment Config Client password: " PAYMENT_CONFIG_PASSWORD
printf '\n'
export PAYMENT_CONFIG_PASSWORD
~~~

The Vault token belongs to Config Server's identity, not the clients'. The two HTTP Basic passwords are entered via hidden prompts in an interactive terminal and placed only into the client processes' environments; never type them directly into commands. The Git token, if using a remote repository, is also a separate read-only credential supplied via a credential helper or protected secret file.

Verify the variables exist without printing their values:

~~~bash
test -n "$VAULT_TOKEN" && echo "Vault token is configured"
test -n "$ORDERS_CONFIG_PASSWORD" && echo "Orders client credential is configured"
test -n "$PAYMENT_CONFIG_PASSWORD" && echo "Payment client credential is configured"
~~~

Never run `env`, `printenv`, or `echo` on secret variables in CI logs. Never pass secrets as command-line arguments if the platform provides secret files or workload identity.

Start Config Server:

~~~bash
cd config-server
mvn spring-boot:run
~~~

If the server fails to start, check in order: Git URI, repository read permissions, Vault address, token policy, and TLS. Never disable certificate verification to bypass TLS errors in production.

## 11. Verify the Merged Environment Before Running Clients

Query the endpoint for `orders-service`:

~~~bash
curl --fail --silent --show-error \
  --user orders-service \
  http://localhost:8888/orders-service/prod/main \
  | jq -e '{
      name,
      profiles,
      label,
      version,
      sourceCategories: [
        .propertySources[]? |
        ((.name // "" | ascii_downcase) as $source
          | if ($source | contains("vault")) then "vault"
            elif ($source | contains("git")) then "git"
            else "other"
            end)
      ],
      keyPresence: {
        datasourcePassword: any(.propertySources[]?;
          ((.source // {}) | has("spring.datasource.password"))),
        ordersReadTimeout: any(.propertySources[]?;
          ((.source // {}) | has("orders.http.read-timeout"))),
        precedenceProbe: any(.propertySources[]?;
          ((.source // {}) | has("config.precedence-probe")))
      },
      precedenceProbeSourceCategories: [
        .propertySources[]?
        | select((.source // {}) | has("config.precedence-probe"))
        | ((.name // "" | ascii_downcase) as $source
            | if ($source | contains("vault")) then "vault"
              elif ($source | contains("git")) then "git"
              else "other"
              end)
      ]
    }'
~~~

When run in an interactive terminal, `curl` with `--user orders-service` prompts for the password without putting it on the command line or in shell history. Enter the password from an approved credential store. In this model, no `X-Config-Token` header is sent. Config Server authenticates to Vault itself using the server-side token.

The JSON response should include application/profile/label metadata and multiple property sources. Exact property source names depend on the backend version. Verify:

- A Git source contains `platform.region` and `orders.http.read-timeout`.
- A Vault source contains `spring.datasource.username` and `spring.datasource.password`.
- The Git `version` reflects the commit read.
- `config.precedence-probe` has effective value `from-vault`.
- The response is returned for the requested application and profile.

The projection above outputs only application/profile/label/version, mapped source categories, and key-presence flags; it does not print property values or raw property source names. `precedenceProbeSourceCategories` must list `vault` before `git` according to the configured repository order. If the password key is missing or categories are wrong, stop testing and review policy, Vault path, profile, and repository order through an administrative channel; never print the raw Environment response.

## 12. Create Config Client `orders-service`

Add the Config Client dependency:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-config</artifactId>
</dependency>
~~~

Use a Spring Cloud BOM compatible with Config Server. Configure `application.yml`:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      username: orders-service
      password: ${ORDERS_CONFIG_PASSWORD}
      label: main
~~~

In production, use HTTPS instead of HTTP and inject the password via a secret manager. Never commit password values. Config Client does not need to declare Git URI, Git token, Vault address, or Vault token; all of those remain on the Config Server side.

A bean can bind both regular properties and secrets:

~~~java
@ConfigurationProperties(prefix = "spring.datasource")
public record OrdersDatabaseProperties(
        String username,
        String password) {
}
~~~

Do not expose this record via diagnostic endpoints or log the object. In real applications, Spring Boot's datasource auto-configuration binds `spring.datasource` properties directly; the example record merely illustrates that the secret has entered the client's Environment.

## 13. Create Config Client `payment-service`

Configure `payment-service/application.yml`:

~~~yaml
spring:
  application:
    name: payment-service
  profiles:
    active: prod
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      username: payment-service
      password: ${PAYMENT_CONFIG_PASSWORD}
      label: main
~~~

`payment-service` receives Git properties for `payment-service` and secrets from its corresponding Vault path. It does not need to know the Vault token or Git token.

If two clients share the same username/password, authorization by application name can no longer distinguish services. Every workload must have its own identity, credentials, and permission to read only its own application.

## 14. Test Authorization with `curl`

This is the most important part of the lab. Run both valid and cross-application access tests.

The commands below record only HTTP status via `--output /dev/null` and `--write-out`; they do not print the Environment response body. For requests with Basic auth, pass `--user` with only the username so `curl` prompts interactively for the password. Run in a real terminal, not in a non-interactive shell script/CI for this prompt.

| Test | Credential | Request | Expected Result |
| --- | --- | --- | --- |
| AUTH-01 | None | GET orders-service/prod/main | 401 Unauthorized |
| AUTH-02 | orders-service | GET orders-service/prod/main | 200 OK |
| AUTH-03 | orders-service | GET payment-service/prod/main | 403 Forbidden |
| AUTH-04 | payment-service | GET payment-service/prod/main | 200 OK |
| AUTH-05 | payment-service | GET orders-service/prod/main | 403 Forbidden |
| AUTH-06 | Wrong password | GET orders-service/prod/main | 401 Unauthorized |

Test unauthenticated access:

~~~bash
curl --silent --show-error --output /dev/null --write-out 'HTTP %{http_code}\n' \
  http://localhost:8888/orders-service/prod/main
~~~

Test `orders-service` reading its own configuration:

~~~bash
curl --silent --show-error --output /dev/null --write-out 'HTTP %{http_code}\n' \
  --user orders-service \
  http://localhost:8888/orders-service/prod/main
~~~

Test `orders-service` attempting to read `payment-service` secrets:

~~~bash
curl --silent --show-error --output /dev/null --write-out 'HTTP %{http_code}\n' \
  --user orders-service \
  http://localhost:8888/payment-service/prod/main
~~~

The result must be 403. The request authenticated successfully, but the application path does not match the principal.

Test `payment-service` reading its own configuration:

~~~bash
curl --silent --show-error --output /dev/null --write-out 'HTTP %{http_code}\n' \
  --user payment-service \
  http://localhost:8888/payment-service/prod/main
~~~

Test `payment-service` attempting to read `orders-service`:

~~~bash
curl --silent --show-error --output /dev/null --write-out 'HTTP %{http_code}\n' \
  --user payment-service \
  http://localhost:8888/orders-service/prod/main
~~~

The result must be 403. Do not check only the status code; record the test result, application path, and principal in the audit log without logging passwords or the `Authorization` header.

Test AUTH-06 with an invalid password:

~~~bash
curl --silent --show-error --output /dev/null --write-out 'HTTP %{http_code}\n' \
  --user orders-service \
  http://localhost:8888/orders-service/prod/main
~~~

When `curl` prompts for a password, enter an incorrect dummy password in the lab environment. The result must be HTTP 401. Never add a dummy password on the command line or in a script; the command outputs only the status and discards the response body.

## 15. Test Git and Vault Independently

When an Environment request fails, you need to know which backend caused the failure. You can temporarily run independent checks in the lab environment.

**Check Git**

~~~bash
git -C config-repo status --short
git -C config-repo log -1 --oneline
~~~

Confirm Config Server uses the expected repository and `main` label. For remote Git, test cloning/fetching with the read-only identity from the test environment without printing tokens.

**Check Vault**

Metadata commands require `read` permission on the metadata path; run this part using an approved `metadata-reader` operational identity. Config Server's token needs only `read` on the data path and is intentionally denied metadata/list permissions. Afterward, reload the scoped Config Server token from the protected file before running capability checks.

~~~bash
vault kv metadata get -format=json -mount=config-kv orders-service,prod \
  | jq -e '{
      currentVersion: .data.current_version,
      oldestVersion: .data.oldest_version,
      versions: ((.data.versions // {}) | with_entries(
        .value |= {created_time, deletion_time, destroyed}
      ))
    }'
export VAULT_TOKEN="$(< "$HOME/.config/vault/config-server-token")"
vault token capabilities -format=json config-kv/data/orders-service,prod \
  | jq -e 'index("read") != null and index("write") == null'
vault token capabilities -format=json config-kv/metadata/orders-service,prod \
  | jq -e 'index("deny") != null and index("list") == null'
~~~

The metadata command outputs only version/timestamp/deletion state without reading secret data. Capability checks inspect the current token in `VAULT_TOKEN`; before running, verify it is the scoped Config Server token from section 6, not the dev/root token. Never pass tokens in `argv`.

If Vault is readable directly yet Config Server does not return secrets, check the server-side token, mount path, `kv-version`, and profile separator. For KV v2, the CLI uses logical `mount/path`, whereas the internal API includes `data/`; setting `kv-version=2` lets the backend handle this difference.

## 16. Test Precedence Between Git and Vault

Git holds:

~~~yaml
config:
  precedence-probe: from-git
~~~

Vault holds:

~~~text
config.precedence-probe = from-vault
~~~

Because Vault has `order: 1` and Git has `order: 2`, the expected effective value is `from-vault`. Use the `jq` command from the earlier section to inspect the first occurrence in `propertySources`.

Try removing `precedence-probe` from Vault in the lab environment. Config Server must then return `from-git` from Git. This proves Git remains the fallback source for keys absent from Vault.

Do not use Vault as an ad-hoc place to override arbitrary properties. Define clear ownership:

- Git owns timeouts, feature flags, non-sensitive endpoints, retry policies, and release metadata.
- Vault owns passwords, tokens, private credentials, and per-service secrets.
- If the same key exists in both backends, document why and test precedence.

## 17. Test When One Backend Is Unavailable

By default, a composite Environment can fail entirely if one constituent repository cannot retrieve data. This is usually appropriate when configuration includes mandatory secrets: Config Server should not silently return an Environment missing a password and let a client boot in an undefined state.

Lab test scenarios:

| Scenario | Expected Result |
| --- | --- |
| Git repository unreachable | Config fetch fails or reports backend error |
| Vault token expired/revoked | Secret fetch fails; empty value is not treated as valid |
| Vault policy lacks read | Request fails and audit logs permission denied |
| Incorrect secret path | Environment lacks the secret; client startup/validation must fail per policy |
| Git has values while a required Vault key is missing | Client must not fall back to a dangerous default password |

Set `failOnCompositeError=false` only when you have explicitly defined which backends may be absent and the application has safe fallbacks. For mandatory credentials, failing closed is usually the safer choice.

You can add startup validation:

~~~java
@Component
public class RequiredConfigurationCheck implements ApplicationRunner {

    private final Environment environment;

    public RequiredConfigurationCheck(Environment environment) {
        this.environment = environment;
    }

    @Override
    public void run(ApplicationArguments args) {
        environment.getRequiredProperty("spring.datasource.username");
        environment.getRequiredProperty("spring.datasource.password");
    }
}
~~~

This check merely illustrates requiring mandatory keys. Never log values. In real applications, use Bean Validation with `@ConfigurationProperties` to validate configuration groups and return clear errors if secrets are missing.

## 18. Testing Authorization with JUnit

You can automate cross-access test cases with a Spring Boot integration test. Example using `TestRestTemplate` in Config Server's test context:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ConfigServerAuthorizationIT {

    @Autowired
    TestRestTemplate restTemplate;

    @Test
    void ordersClientCanReadOrdersConfiguration() {
        ResponseEntity<String> response = restTemplate
                .withBasicAuth("orders-service", "orders-test-password")
                .getForEntity("/orders-service/prod/main", String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
    }

    @Test
    void ordersClientCannotReadPaymentConfiguration() {
        ResponseEntity<String> response = restTemplate
                .withBasicAuth("orders-service", "orders-test-password")
                .getForEntity("/payment-service/prod/main", String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.FORBIDDEN);
    }

    @Test
    void paymentClientCannotReadOrdersConfiguration() {
        ResponseEntity<String> response = restTemplate
                .withBasicAuth("payment-service", "payment-test-password")
                .getForEntity("/orders-service/prod/main", String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.FORBIDDEN);
    }
}
~~~

Key imports include `SpringBootTest`, `Autowired`, `TestRestTemplate`, `ResponseEntity`, `HttpStatus`, JUnit `Test`, and AssertJ. Test passwords must be dummy values dedicated to testing; never use production secrets.

To test full Git/Vault integration, use an isolated test environment with a Git fixture and a Vault test server/Testcontainer. Tests must verify status codes, property sources, and precedence. Never let integration tests depend on production Vault or a shared Git repository.

## 19. Verify Clients Receive Secrets Without Printing Secrets

An end-to-end test must prove the client received the right secret without printing its value to the terminal.

Safer approaches:

- Verify the property key exists in the Environment without printing its value.
- Perform a test database connection using the supplied credentials.
- Call a test API requiring the token and record only the HTTP status.
- Use a metric or health contributor that reports only valid credential status.
- Compare Vault KV versions or release metadata instead of plaintext values.

Never broadly expose `/actuator/env` or `/actuator/configprops` in production just to inspect secrets. If enabled in a lab, enforce authentication, network restrictions, and sanitization; disable or narrow exposure once verification finishes.

## 20. Rotate Secrets and Refresh Clients

When a password or token changes in Vault, ensure Config Server reads the new version and clients reload their Environment. Git webhooks do not automatically announce Vault KV changes. There must be a separate refresh workflow for Vault sources, such as a controlled operational procedure or a platform-built version-checking/refresh mechanism.

Basic procedure:

1. Write a new version to Vault KV v2.
2. Confirm Config Server reads the new secret for the right application/profile.
3. Confirm Config Server does not cache or retain the old version under its current settings.
4. Trigger refresh on a canary client or redeploy the canary.
5. Verify beans/`DataSource`/clients use the new credential via a test connection.
6. Refresh or roll out the remaining instances.
7. Revoke the old credential only after all instances have transitioned and old connections have drained.

The `/actuator/refresh` endpoint refreshes a single client instance's Environment; Spring Cloud Bus can broadcast refreshes across multiple clients if Bus is configured. Never treat HTTP 200 as proof that the secret has taken effect. If beans or pools cache credentials at initialization, perform controlled resource replacement or a rolling restart.

## 21. Rollback and Versioning

Git and Vault maintain separate histories and versions:

| Source | How to Trace | How to Roll Back |
| --- | --- | --- |
| Git | Commit SHA, branch, immutable tag | Revert commit or select a previously released label |
| Vault KV v2 | Secret version and metadata | Check metadata; use provider-side automation to restore/reissue as a new version without printing payloads |
| Config Server | Application/profile/label and Git version | Verify Environment after backends have rolled back |
| Config Client | Release ID and runtime status | Refresh/restart per instance and verify behavior |

Vault KV v2 lets you inspect metadata of an older version without reading secret data. Run metadata queries using a `metadata-reader` identity granted metadata read permissions; do not broaden Config Server's runtime policy just to run operational queries:

~~~bash
vault kv metadata get -format=json -mount=config-kv orders-service,prod \
  | jq -e '{
      currentVersion: .data.current_version,
      versionOne: .data.versions["1"] |
        if . == null then "not-present"
        else {created_time, deletion_time, destroyed}
        end
    }'
~~~

Never use `vault kv get` in runbooks or evidence gathering because it displays secret values. To restore, use an approved secret provisioning pipeline or automation to copy/reissue provider-side and write a new version without passing payloads through a terminal. Never rewrite history or destroy old versions merely to make metadata look unchanged.

Git rollbacks and Vault rollbacks must be coordinated in the same release manifest. Rolling back to an older Git commit does not automatically restore an older Vault secret version.

## 22. Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Config Server fails to start | Invalid Git URI, Vault address, or token | Check sanitized backend logs and verify environment variables exist |
| Config Server returns Vault error | Wrong mount, `kv-version`, or policy | Check KV v2 mount, path, and token capabilities |
| Git config present but secrets missing | Vault backend inactive or wrong secret path | Test Vault path directly and check Config Server endpoint |
| Client receives 401 | Missing or invalid Basic credentials | Check client identity/password and server user store |
| Client receives 403 reading itself | Username does not match application path | Compare `spring.application.name` with principal |
| `orders` can read `payment` | Authorization matcher not applied or another filter chain matched first | Run cross-access tests and inspect `SecurityFilterChain` |
| Vault token appears on client | Using `X-Config-Token` header instead of server-side auth | Move Vault authentication to Config Server identity |
| Git value wins unexpectedly | Wrong `order` or active profiles | Check `order` and `propertySources` |
| Stale secret after refresh | Config Server has not seen new Vault version or bean holds old value | Check backend version, Environment, and bean lifecycle |
| Client still starts when one backend fails | Composite failure ignored or unsafe fallback | Check `failOnCompositeError` and validation |
| Secrets appear in logs | Printing Environment response or enabling HTTP debug logging | Purge sensitive logs, rotate secrets, and fix logging config |

## 23. Project Completion Checklist

- [ ] Git repository contains only non-secret configuration.
- [ ] Config Server reads Git using a read-only identity.
- [ ] Vault mount is verified as KV v2.
- [ ] Vault policy grants `read` only to required paths.
- [ ] Config Server uses a server-side Vault token/identity.
- [ ] Clients do not require a Git token or Vault token.
- [ ] Git and Vault have deliberate `order` settings.
- [ ] Precedence tested with overlapping keys.
- [ ] Orders client can read the `orders` Environment.
- [ ] Orders client receives 403 when requesting the `payment` Environment.
- [ ] Payment client can read the `payment` Environment.
- [ ] Payment client receives 403 when requesting the `orders` Environment.
- [ ] Unauthenticated requests receive 401.
- [ ] Secret keys are present without printing values to logs.
- [ ] Git revision and Vault KV version are recorded in release metadata.
- [ ] Refresh/rotation and rollback procedures exist for both backends.
- [ ] Config Server uses HTTPS in real deployment environments.
- [ ] Actuator and management endpoints are secured.

## 24. Post-Lesson Objectives

After completing this lab, learners should be able to:

- Explain why Git and Vault serve two distinct categories of configuration data.
- Configure Config Server to read Git and Vault KV v2 simultaneously.
- Organize secrets by application/profile.
- Create a read-only Vault policy for Config Server's identity.
- Explain why clients should not hold a Vault token when Config Server authenticates to Vault server-side.
- Configure precedence order between Git and Vault.
- Protect Config Server with authentication and per-application-path authorization.
- Write 401, 403, and 200 tests for client identities.
- Verify the merged Environment without printing plaintext secrets.
- Design coordinated refresh, rotation, and rollback across Git and Vault.

**Self-check:** `orders-service` still receives HTTP 403 when calling its own endpoint using the right credentials, while `payment-service` succeeds. Identify the steps to inspect: the Basic authentication username, application path, `SecurityFilterChain`, client name, and authorization logs. Then explain why you must not fix the error by granting every client permission to read all applications.

## References

- [Spring Cloud Config — Vault Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/vault-backend.html)
- [Spring Cloud Config — Composite Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/composite-repositories.html)
- [Spring Cloud Config — Security and Per-Application Access Control](https://docs.spring.io/spring-cloud-config/reference/server/security.html)
- [Spring Cloud Vault — Secret Backends](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
- [HashiCorp Vault — KV Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv)

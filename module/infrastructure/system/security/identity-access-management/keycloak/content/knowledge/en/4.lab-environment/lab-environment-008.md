# Distinguishing Development Mode from Production Configuration

Keycloak has a mode for starting quickly to learn and develop, but a successful login in that mode does not prove the system is ready for production traffic. A production environment requires stable published addresses, durable storage, connection protection, controlled administration, and resilience when components fail.

This lesson distinguishes running in development mode from a complete production configuration. Learners will see which components are simplified in a lab, why those choices should not remain when moving onto shared networks, and how to transition step by step toward a realistic verification environment.

## 1. Run mode and deployment environment are two concepts

**Run mode** is how Keycloak starts with a set of behaviors and configuration requirements. **Deployment environment** is the entire surrounding system: proxies, databases, secrets, networking, monitoring, and operational procedures.

Several important consequences follow:

- An environment named `production` can still be launched accidentally using `start-dev`.
- A staging environment can and should run close enough to production configuration to verify necessary properties.
- Running with `start` does not automatically create a standby database, backups, or correct client authorization.
- Adding HTTPS to a lab running in development mode does not automatically satisfy all production requirements.

```mermaid
flowchart LR
    Dev[Lab: prioritizes learning and quick iteration]
    Stage[Staging: production-like configuration]
    Prod[Production: committed service and operations]
    Dev -->|Stabilize addresses, storage, and config| Stage
    Stage -->|Verify load, failures, and recovery| Prod
```

The purpose of a lab is to observe a mechanism. The purpose of staging is to verify the deployment model. The purpose of production also includes sustaining service availability and controlling change over the long term.

## 2. Where is `start-dev` convenient?

Keycloak provides the `start-dev` command for development. This mode simplifies startup, typically with defaults suited to a single node, HTTP, and development storage depending on the version in use.

Example with an archive distribution on Windows:

```powershell
.\bin\kc.bat start-dev --http-host=127.0.0.1 --http-port=8080
```

On systems using a Unix-style shell:

```bash
./bin/kc.sh start-dev --http-host=127.0.0.1 --http-port=8080
```

These commands only illustrate running a lab process on loopback. Run them inside the prepared distribution directory and avoid overwriting an instance sharing the same resources.

Restricting to `127.0.0.1` prevents the lab service from unintentionally listening on every network interface of a personal machine. If access from another machine is needed, intentionally design the network scope and transport protection instead of exposing the port across the entire network.

### 2.1. Simplifications that must be recognized

Depending on the version, development mode may prioritize:

- Allowing HTTP for a quick start.
- More permissive hostname checking or resolution than production configurations.
- Using an embedded development database when no external database is configured.
- Using cache handling convenient for a single node.
- Optimizing UI editing or configuration experimentation rather than creating an immutable deployment.

Do not treat this lesson as a default guarantee table across all releases. When practicing, read the effective configuration and startup messages of the exact version chosen.

The development database also does not equate to "everything lives only in RAM." A file-based mode can persist data across restarts while the file exists, but that does not make it an appropriate production database design.

## 3. What does `start` mean?

The `start` command starts Keycloak in production mode. It must be combined with required deployment configurations: database, hostname, HTTPS or proxy TLS model, and other operational settings.

Example command form:

```text
kc start <configured and verified options>
```

This is a command-pattern description, not a copy-paste configuration to treat as complete.

In an environment lacking a hostname or appropriate HTTPS setup, the server may refuse to start or require additional configuration depending on the version. When that happens, read the exact cause and configure the missing component. Switching back to `start-dev` just to bypass validation does not satisfy real deployment requirements.

### 3.1. `start --optimized` is not a security tier

A deployment pipeline may pre-prepare a build or image with build-time options, then start with `start --optimized` as supported by the version.

Its primary purpose is using the pre-built artifact and avoiding repeating certain build steps at startup. This flag does not by itself:

- Encrypt connections.
- Restrict admin privileges.
- Create database replicas.
- Protect client secrets.
- Validate audience properly in APIs.

Security and operability come from the complete configuration, not from a startup flag name.

## 4. Component-by-component comparison

| Component | Development lab often simplifies | Production config must define |
| --- | --- | --- |
| Published address | Switching between localhost, IP, and hostname to test | Stable hostname and issuer consistent with clients and APIs |
| HTTPS | May use HTTP within an appropriate lab scope | Connections protected per topology and trust boundaries |
| Database | Development DB or easily recreated data | Supported database, capacity, and appropriate recovery |
| Cache and clustering | Single node, minimal coordination | Topology, node discovery, cluster communication, and node-loss behavior |
| Secrets | Temporary credentials for a personal machine | Secret store, access control, rotation, and auditability |
| Administration | May use the same lab address | Controlled administrative reachability |
| Accounts | Synthetic users, lab passwords | Identity lifecycle workflows, MFA, and recovery |
| Observability | Manual log inspection | Metrics, alerts, events, and investigation workflows |
| Deployment | Run directly or rebuild anytime | Pinned versions, repeatable config, change control |
| Recovery | Can recreate realm to study | Verified backups, restores, and recovery objectives |

These columns do not imply a lab must omit all protections. You can introduce individual production attributes into a lab to study a specific topic such as TLS or database failover.

## 5. Hostnames and issuers must move from ad-hoc to stable

In a lab, a learner might open Keycloak via `localhost`, an IP, or a `.test` name. However, OIDC clients and resource servers rely on the issuer as a trusted identifier.

For example:

```text
Lab:
https://id.auth-lab.test:8443/realms/learning-lab

Production:
https://identity.example.com/realms/workforce
```

The two issuers are distinct values. Promoting across environments requires updating the application's contract according to plan, not merely swapping a front-end proxy address.

Verify:

- Discovery metadata advertises the right issuer.
- Authorization and token endpoints use the right external addresses.
- Redirect URIs are registered accurately for each environment.
- APIs trust only expected issuers and their own exact audience.
- No container addresses or internal ports appear outside the design.

Do not change an API to accept any issuer sharing the same root domain just to avoid updating configuration. In multi-realm systems, every permitted issuer must represent an explicit trust decision.

## 6. HTTPS in production depends on topology

There are two common models:

### 6.1. Keycloak serves HTTPS directly

Keycloak uses a certificate and private key on its HTTPS listener. Deployment must manage secret delivery, certificate renewal, and private-key read permissions.

### 6.2. Reverse proxy terminates TLS

Clients connect over HTTPS to the reverse proxy. The proxy forwards requests to Keycloak over a network hop protected by design; that hop may re-encrypt with TLS or use another mechanism fitting the organization's trust boundaries.

If HTTP is permitted between the proxy and backend, it must be intentionally configured and restrict source connections. That differs completely from exposing HTTP Keycloak directly to the Internet.

Common requirements:

- Keycloak knows the exact public hostname and scheme.
- Only trust forwarded headers from authorized proxies.
- The proxy sanitizes headers supplied by external callers per security policy.
- No direct path reaches the backend bypassing edge controls.
- Certificates and target names are verified on hops using TLS.

A `start` command combined with misconfigured proxy settings can still produce wrong redirects, invalid cookies, or issuer errors. External behavior must be tested, not merely whether the process is running.

## 7. Durable data requires a dedicated design

A lab can accept recreating users and clients. Production usually cannot afford losing that data after container replacement or disk failure.

### 7.1. Choose a supported database

Use a database type and version supported by Keycloak for the chosen release. Factors to plan include:

- Read and write latency.
- Data volume and growth rate.
- Total connection pool size across all nodes.
- Failover capability and acceptable downtime.
- Schema upgrade compatibility.

Moving from a development database to an external database is a data-management task. Do not assume flipping a configuration variable automatically migrates all realms, users, and credentials properly.

### 7.2. Volumes do not replace backups

A persistent volume can help data survive process replacements, but it can still be corrupted, accidentally deleted, or encrypted by an incident. Backups must be independent of live running state and must be restore-tested.

Recovery planning must also account for:

- Deployment configuration.
- Connection secrets and system credentials.
- External key stores if used.
- Software version compatible with the data.
- Dependencies such as LDAP or external identity providers.

A realm export can serve a specific configuration purpose, but it is not by default a complete backup of the database and all recoverable state.

## 8. One running node does not prove a fault-tolerant cluster

In a single-node lab, state only needs handling within one process. With multiple nodes, shared database usage, member discovery, and cache/cluster communication must be designed.

Nodes must not use independent databases while expecting a load balancer to unify their identities. The cluster also needs spare capacity so remaining nodes can absorb traffic when one node fails.

Sticky sessions can reduce some cross-network state-access overhead, but do not replace preserving and accessing state properly across the topology.

Session survivability depends on session type and storage mode:

- Persisted sessions may support recovery as designed.
- In-memory-only state may be lost when no replica remains.
- In-progress authentication sessions and completed user sessions may behave differently.

Do not use a single lab restart to conclude all production sessions will always survive or always be cleared. Verify against the exact version and configuration being deployed.

## 9. Credentials and identities must be separated by environment

Do not carry lab values directly into production:

```text
Test admin passwords
Client secrets that appeared in examples or terminal history
Signing keys from an uncontrolled shared environment
Synthetic user accounts
Tokens or cookies saved for debugging
```

Bootstrap admin credentials only solve the start of operations. Thereafter, ownership, privileges, MFA, recovery capability, and access revocation must follow organizational procedures.

For automation, each tool should have an identity and permissions fitting its role. A service account that creates users does not by default need full platform-wide admin rights.

In configuration and pipelines:

- Retrieve secrets from an authorized mechanism.
- Restrict which humans and workloads can read them.
- Avoid writing secrets into logs, images, or source repositories.
- Maintain a way to rotate them without uncontrolled manual edits across every node.

## 10. Client and user permissions must also be verified

Production mode does not automatically fix a client with overly broad wildcard redirects or an API that skips audience validation.

Before deployment, review identity objects:

| Object | Verification question |
| --- | --- |
| Browser client | Does it use Authorization Code and appropriate PKCE? |
| Confidential client | Does the secret reside on a controlled backend? |
| Machine-to-machine client | Does it have an identity and permissions matching its function? |
| Redirect URI | Is it limited to addresses actually owned by the application? |
| Web Origins | Does it contain only necessary origins rather than widened to silence errors? |
| Users and groups | Who grants permissions, via what workflow, and how are they revoked? |
| API | Does it validate issuer, audience, expiration, and resource permissions? |
| Admin | Are network scope, roles, and authentication requirements appropriately restricted? |

These settings must be verified in every environment. A client used for a lab should not become the single client integrating every enterprise application simply because it succeeded once.

## 11. Build a valuable staging environment

Staging should mirror production on the attributes that need verification. It does not necessarily need the same user count or capacity, but must sufficiently represent key constraints.

A promotion plan from a lab can follow this order:

1. **Pin versions.** Select a specific tested Keycloak release and image, avoiding dependence on a mutable tag.
2. **Standardize configuration.** Separate environment-specific values from code and document secret provisioning.
3. **Establish the database.** Use the database type, connection setup, and schema workflow matching the deployment plan.
4. **Lock down public URLs.** Finalize hostname, HTTPS, proxy, and discovery metadata.
5. **Isolate administration.** Check every path into the Admin Console, Admin REST API, and backend.
6. **Set up clustering if needed.** Test topology and node loss under representative load.
7. **Add observability.** Have logs, metrics, and alerts that distinguish application errors, database errors, and external identity provider failures.
8. **Rehearse recovery.** Restore data into an appropriate environment and verify logins alongside dependencies.

Do not use unauthorized or unsanitized production data just to make staging "realistic." Synthetic data can still simulate many load patterns and business flows that need verification.

## 12. Exercise to observe the differences

Perform this on a dedicated lab environment that can be recreated and does not share a database with live services.

### Part A: Document the development lab

Start an instance with `start-dev` within the chosen connection scope. Record:

- Startup command and configuration.
- Listening address and port.
- Storage type in use.
- URLs returned in discovery.
- Startup warnings related to development usage.

Do not record passwords or tokens in the report.

### Part B: Build a production-mode configuration for the same sign-in goal

Stop the lab instance before changing run modes. Prepare a separate configuration for production mode using test-only data.

List what had to be added: database, hostname, TLS or proxy, secrets, health/readiness, and configuration storage. If the process refuses to start, use the error to identify missing requirements rather than gradually disabling checks.

### Part C: Observe from the client side

Once the new environment is up:

1. Call discovery using an HTTP client with certificate verification enabled.
2. Check the issuer and endpoints.
3. Sign in as a test user through a registered client.
4. Check redirects and the token response.
5. Verify the API rejects tokens with the wrong issuer or audience per contract.
6. Verify unauthorized network sources cannot reach administrative or backend endpoints.

The exercise does not end at "container is running." The result must be a verified flow from public addresses to properly configured identity processing.

## 13. Signs of a configuration not ready for production

Warning signs to address include:

- Deployment commands still use `start-dev`.
- Published addresses change depending on how the caller connects.
- The development database was kept merely because there wasn't time to design storage.
- Backends, metrics, or cluster communications are exposed more broadly than necessary.
- Default credentials or lab credentials are still in use.
- Total database connection counts when scaling replicas are unknown.
- Restoring from backup has never been tested.
- Behavior of active sessions and issued tokens during node loss or database failover is unknown.
- APIs accept tokens after merely decoding JSON without full verification.
- Certificate, issuer, or redirect checks were disabled to resolve integration errors.

Each sign points to a concrete gap that must be resolved. Adding CPU or renaming an environment to `prod` does not change those properties.

## 14. Criteria for recognizing the transition is on track

Learners should be able to explain:

- Why `start-dev` fits certain lab goals.
- Where the production-mode command receives its configuration.
- Which hostname, issuer, and TLS boundaries have been agreed upon.
- How data and secrets are stored, backed up, and recovered.
- How the cluster responds when a node is lost.
- Who holds administrative rights and who can reach administrative endpoints.
- What evidence confirms sign-in, token issuance, and API validation work properly.

The critical difference lies in replacing assumptions with verified configuration and operational evidence. A lab helps you understand the mechanics; a production configuration must keep those mechanics running reliably, recoverably, and under control in real-world conditions.
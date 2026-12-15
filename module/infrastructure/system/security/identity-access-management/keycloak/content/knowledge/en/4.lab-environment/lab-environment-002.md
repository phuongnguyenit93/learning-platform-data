# Initializing Keycloak in a Container for Learning

## 1. Goal of the lab environment

This environment helps learners start a local Keycloak instance themselves, sign in as an administrator, create a realm and a test account, verify OIDC endpoints, and then confirm that data persists after the container is recreated.

After this lesson, you should be able to distinguish:

- The Keycloak image contains the software; a container is one running instance of that software.
- The port published on the learning machine differs from the port inside the container.
- The bootstrap account serves initial admin setup, not as a user account for every realm.
- Removing a container and removing a data volume are two different operations.
- The `start-dev` mode is convenient for learning but does not represent a secure, highly available production deployment.

The lab uses Docker Compose, Keycloak running in development mode, and the file-based development database supported by the distribution. The service is published only on the loopback interface of the learning machine. No external database, reverse proxy, or application written in a specific language is needed yet.

## 2. Architecture and scope

```mermaid
flowchart LR
    B[Browser on learning machine] -->|HTTP localhost:8080| P[Port 8080 on loopback]
    P -->|Port mapping| K[Keycloak container:8080]
    K --> D[(Named volume /opt/keycloak/data)]
    C[Docker Compose] --> K
    E[Local .env file] -->|Startup configuration| C
```

The main entry point is:

```text
http://localhost:8080
```

In this model, `localhost` in the browser is the learner's machine. If another application runs inside a container, `localhost` inside that container refers to that container itself. These are two different network contexts; this lab does not rely on arbitrarily changing hostnames to solve cross-network integration.

Intentional scope constraints:

| Component | Lab choice | Rationale |
|---|---|---|
| Run mode | `start-dev` | Reduces initial configuration steps |
| HTTP access | Loopback only | Does not expose the lab directly to external networks |
| Database | File-based for development | Sufficient for a single test instance |
| Data | Named volume | Persists independently of the container lifecycle |
| Accounts | Synthetic accounts and data only | Avoids putting real information into the lab |
| Instance count | One | Do not share a file-based database volume across multiple nodes |

If Docker runs on a remote server, the loopback address publishes on that server, not on the learner's personal machine. In that case, a purpose-built access method such as a managed tunnel is needed; do not change `127.0.0.1` to all network interfaces just for a quick test.

## 3. Preparing tools and selecting a version

The learning machine needs:

1. A running Docker Engine; on a personal machine, Docker Desktop suitable for the OS can be used.
2. Docker Compose with the `docker compose` syntax.
3. A modern browser.
4. Network connectivity to pull images from the registry.
5. An available local port, defaulting to 8080 in this lesson.

Verify the tools:

```text
docker version
docker compose version
```

If the Docker CLI is present but reports it cannot connect to the daemon, start Docker first. Seeing both client and server information is a useful indicator to distinguish "command installed" from "container service running."

### Pin a version instead of using `latest`

The sample file below uses tag `26.0.8` as a fixed illustrative reference for the lab procedure. This is not a statement about the latest release or the version to use in production. When organizing a course, the maintainer should pin a version that has been evaluated, aligns with update policies, and adjust examples to that version's documentation.

Do not use the `latest` tag for documentation that needs reliable repeatability. If two learners pull at different times, they may receive software with different behavior or UI.

For stricter reproducibility requirements, you can also pin the image digest. Record the exact image used when reporting issues, rather than just saying "running Keycloak with Docker."

## 4. Create the lab directory structure

Create a dedicated directory on the learning machine, for example:

```text
keycloak-container-lab/
├── compose.yaml
├── .env
└── .gitignore
```

The files in this lab are files the learner creates for their own environment. There is no need to place them inside an application's source code or use a specific framework.

### 4.1. The `.env` file

Create the following content, then replace the placeholder password with a value unique to the lab:

```dotenv
KEYCLOAK_IMAGE=quay.io/keycloak/keycloak:26.0.8
KEYCLOAK_HTTP_PORT=8080
KC_BOOTSTRAP_ADMIN_USERNAME=lab-admin
KC_BOOTSTRAP_ADMIN_PASSWORD=CHANGE_ME_TO_A_UNIQUE_LAB_PASSWORD
```

The bootstrap variables in the example belong to the admin initialization mechanism of the chosen version line. For a different version, verify the variable names and bootstrap behavior of that exact release; do not mix old and new instructions in the same configuration.

`.env` is a plain text file, not an encrypted secret store. Use it to keep local lab information and do not put real passwords into source repositories, screenshots, or support messages.

If the password contains special characters interpreted by Compose, follow Compose `.env` syntax and validate the configuration. To reduce initial errors, you can use a long random lab password with easy-to-type characters, and never reuse a password from another account.

### 4.2. The `.gitignore` file

```gitignore
.env
```

This rule prevents adding a new `.env` file through routine Git operations. It does not remove secrets that were already committed and does not replace reviewing what gets shared. If you need to share a sample configuration, create a template without private secret values.

### 4.3. The `compose.yaml` file

```yaml
name: keycloak-container-lab

services:
  keycloak:
    image: ${KEYCLOAK_IMAGE:?Set KEYCLOAK_IMAGE in .env}
    command: ["start-dev"]
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: ${KC_BOOTSTRAP_ADMIN_USERNAME:?Set bootstrap username}
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KC_BOOTSTRAP_ADMIN_PASSWORD:?Set bootstrap password}
    ports:
      - "127.0.0.1:${KEYCLOAK_HTTP_PORT:-8080}:8080"
    volumes:
      - keycloak_lab_data:/opt/keycloak/data
    restart: "no"

volumes:
  keycloak_lab_data:
```

Explanation of decisions:

- `name` keeps the Compose project name stable for this lab, ensuring repeated `up` and `down` commands operate on the same group of resources.
- `image` reads the version from `.env`; the `:?` expression makes Compose fail with a clear error if a required value is missing.
- `command: ["start-dev"]` requests starting in development mode.
- `environment` passes bootstrap configuration into the container when creating the process.
- `127.0.0.1:8080:8080` publishes the port only on the host's loopback interface. The middle number is the host port, and the last number is the container port.
- A named volume mounted at `/opt/keycloak/data` retains development data across container recreations.
- `restart: "no"` lets learners see a stopped/failed state instead of having the container continuously restart.

Do not add `container_name` because Compose already manages container identifiers. The service name `keycloak` is enough to run the lab's operational commands.

Do not put passwords directly in `compose.yaml`. Separating them into `.env` helps avoid accidentally sharing the main configuration file containing passwords, though `.env` itself still needs protection.

## 5. Validate and start

Open a terminal in the directory containing `compose.yaml`.

### 5.1. Validate Compose

```text
docker compose config --quiet
```

This command validates and resolves the configuration without printing all substituted content. If it reports missing variables, check the `.env` filename, current working directory, and variable spelling.

Avoid pasting the full `docker compose config` output into support channels when it may contain sensitive environment values substituted into the configuration.

### 5.2. Pull the image and run in the background

```text
docker compose pull
docker compose up -d
```

`pull` downloads the selected image. `up -d` creates the necessary resources and runs the container in the background. A completed `up` command does not mean Keycloak is immediately ready to serve logins.

Check status and logs:

```text
docker compose ps
docker compose logs --tail 100 keycloak
```

You can follow logs continuously:

```text
docker compose logs -f keycloak
```

Press `Ctrl+C` to stop following logs. This action does not stop the container running in the background.

The first startup may take time to prepare and initialize data. Look for signs that the server has started listening; do not rely solely on the container having `running` status. If the container exits, read the underlying error instead of running `up` repeatedly.

### 5.3. Check the running version

```text
docker compose exec keycloak /opt/keycloak/bin/kc.sh --version
```

The output helps confirm what is inside the container. If you need to record the image ID/digest, use Docker's image management tools and keep that information alongside a sanitized lab configuration.

There is no need to install extra networking tools into the container just to test from outside. The server image may not include `curl`, `wget`, `ping`, or a shell with all familiar utilities.

## 6. First administrator sign-in

Open a browser on the same machine where the lab port is published:

```text
http://localhost:8080/admin/
```

If you changed `KEYCLOAK_HTTP_PORT`, use the corresponding port. Throughout the lab, keep using the same hostname style—for example, always use `localhost`—to avoid confusion between `localhost` and `127.0.0.1` origins and cookies.

Sign in with:

```text
Username: value of KC_BOOTSTRAP_ADMIN_USERNAME
Password: value of KC_BOOTSTRAP_ADMIN_PASSWORD
```

The bootstrap account is used to initialize administration in the appropriate administrative realm of the system. With the default lab configuration, that is `master`. Do not use `master` as an application realm for learners just because it is the realm that appears first.

After reaching the admin console, verify:

1. Exact local address and lab port.
2. Expected version/image.
3. Ability to switch realms and access realm creation with admin privileges.

Labels and positions of UI items may differ between releases. Follow functionality rather than expecting the UI to always place buttons in the exact same location.

### Bootstrap is not a password-reset mechanism on every startup

If data already contains an admin account, changing `KC_BOOTSTRAP_ADMIN_PASSWORD` in `.env` and recreating the container does not mean the existing account's password will change accordingly.

Bootstrap is for initialization, not a universal password-reset operation. After the first setup, manage accounts and passwords through appropriate administrative procedures. In a lab, you can wipe all data to start over, but only after understanding that doing so deletes realms, clients, and test users.

## 7. Create a dedicated realm for learning

In the Admin Console, create a new realm:

```text
Realm name: learning-lab
```

After creating it, switch to the `learning-lab` realm and check the currently selected realm name before every subsequent change.

A realm is an identity management scope with its own users, clients, roles, groups, and policies. Creating a dedicated realm for the lab helps:

- Separate learner accounts from the initial admin account in `master`.
- Experiment with policies without cluttering the administrative realm configuration.
- Establish a clear issuer for subsequent integration steps.

The local issuer of this realm typically has the form:

```text
http://localhost:8080/realms/learning-lab
```

The address above fits the lab model in use. It is not a standard hostname to carry unchanged into production or distribute to users on other machines.

## 8. Create a test user and verify sign-in

### 8.1. Create the account

In the `learning-lab` realm, create a user:

```text
Username: learner01
Enabled: on
Email: use a synthetic address or a test address under your control if needed
```

There is no need to enable email verification or require an email for this lesson because SMTP is not configured yet. If a policy requiring email is enabled by default, learners may be blocked on an action outside the lab's scope.

Set a test password for `learner01` under credentials management. To keep the first check simple, set a non-temporary password if the UI offers a Temporary option. If you choose a temporary password, the user may be prompted to change it on first sign-in; that is intentional behavior, not a container error.

Do not grant realm admin roles to `learner01`. This account is used to test sign-in for a regular user.

### 8.2. Open the Account Console

Use a private window or another browser profile to reduce confusion with the admin session. Open:

```text
http://localhost:8080/realms/learning-lab/account/
```

Sign in with the `learner01` account and the password you just set. The Account Console is built into the corresponding realm and lets you test a sign-in journey without building an application first.

Expected results:

- The login page belongs to the `learning-lab` realm.
- Sign-in succeeds using the test account.
- You can view the account area and then sign out.

This step proves that the core lab components can serve a sign-in flow. It does not yet prove that a custom application has properly configured its client, redirect URI, PKCE, or API authorization.

If a suitable user session already exists, a subsequent visit may not prompt for a password again. To test the credential entry flow from scratch, sign out or use a separate browser session.

## 9. Verify OIDC endpoints from the host machine

OIDC metadata describes the realm's issuer and protocol endpoints. This is a more meaningful check than merely seeing the home page load.

Discovery address:

```text
http://localhost:8080/realms/learning-lab/.well-known/openid-configuration
```

You can open it directly in a browser. On PowerShell, use:

```powershell
$keycloakLabBaseUrl = 'http://localhost:8080'
$metadata = Invoke-RestMethod -Uri "$keycloakLabBaseUrl/realms/learning-lab/.well-known/openid-configuration"
$metadata | Select-Object issuer, authorization_endpoint, token_endpoint, jwks_uri
```

If you changed the host port, update the value in `$keycloakLabBaseUrl` to match. Do not change the port inside the container in the Compose file just because the host needs a different port.

The expected output has a structure similar to:

```json
{
  "issuer": "http://localhost:8080/realms/learning-lab",
  "authorization_endpoint": "http://localhost:8080/realms/learning-lab/protocol/openid-connect/auth",
  "token_endpoint": "http://localhost:8080/realms/learning-lab/protocol/openid-connect/token",
  "jwks_uri": "http://localhost:8080/realms/learning-lab/protocol/openid-connect/certs"
}
```

The actual discovery payload contains more fields. The example keeps only the fields convenient for verifying published URLs.

Verify that:

- The realm exists and returns metadata instead of 404.
- `issuer` matches the realm and local address in use.
- Endpoints do not accidentally contain internal hostnames unreachable by the host browser.

Do not take successful discovery as a reason to skip validating issuer or signatures later when building an OIDC application. This lesson only verifies the foundational environment.

## 10. Confirm data persists across the container lifecycle

### 10.1. Stop and restart the same container

```text
docker compose stop keycloak
docker compose start keycloak
```

Wait for Keycloak to become ready, then check the `learning-lab` realm and `learner01` login again. Both must still exist.

### 10.2. Remove the container while keeping the volume

```text
docker compose down
docker compose up -d
```

`down` in the example does not include a flag to delete volumes. Compose removes the container and network belonging to the project as usual, while the lab's named volume is preserved.

After restarting:

1. Sign in as administrator with the password already stored in the data.
2. Confirm that the `learning-lab` realm still exists.
3. Verify that `learner01` can still sign in.

This step clearly demonstrates that data does not depend on the existence of a specific container.

### 10.3. Why does it sometimes look like data was lost?

Common possibilities:

- Running Compose under a different project name and getting a different volume.
- Editing the volume name or mount path.
- Running a command with an option that deletes volumes.
- Switching to another Docker context/daemon.
- Opening another Keycloak instance on a different port.
- No longer using the same storage type or configuration.

Do not immediately initialize a new system and conclude the old data is corrupted. Determine which container, project, and volume are actually in use.

A named volume does not replace backups. This lab only demonstrates persistence through routine container recreation; it does not test recovery from machine loss or storage corruption.

## 11. Change the port and recreate the runtime configuration

If port 8080 is already in use, edit `.env`:

```dotenv
KEYCLOAK_HTTP_PORT=18080
```

Apply the configuration:

```text
docker compose up -d
```

Then use:

```text
http://localhost:18080/admin/
http://localhost:18080/realms/learning-lab/account/
http://localhost:18080/realms/learning-lab/.well-known/openid-configuration
```

The container port remains 8080; the host port changes to 18080. There is no need to change Keycloak's listening port just to avoid a port conflict on the host.

Unlike changing a port, changing the Keycloak version on a volume that already contains data requires reviewing compatibility and upgrade documentation. Do not swap images to arbitrary versions and assume every case behaves like a simple restart.

Similarly, `docker compose restart` only restarts an existing container. When changing container-creation configuration in Compose or `.env`, `docker compose up -d` is usually needed so Compose recreates the container upon detecting differences. Do not treat a restart as proof that new environment variables were injected into the process.

## 12. Diagnosing common errors

| Symptom | Check first |
|---|---|
| `docker` not recognized | Docker CLI installation and active terminal |
| CLI cannot connect to daemon | Whether Docker Engine/Desktop is running and context is correct |
| Compose reports missing required variables | Whether `.env` has the right directory, variable names, and values |
| Image pull fails | Registry, selected tag, network, and access permissions |
| Port already in use error | Change host port in `.env`, check for old instances |
| Container exits immediately | Read `docker compose logs --tail 100 keycloak` |
| Browser cannot connect yet | Wait for readiness, verify host/port, confirm container is running |
| Changed bootstrap password but cannot sign in | Old account already exists in volume; bootstrap does not update existing passwords |
| New realm not visible | Verify correct instance and selected realm in Admin Console |
| User prompted to change password | Password marked Temporary or required action is active |
| User blocked at email verification | Check realm policy, required actions, and SMTP |
| Data write permission error | Permissions of mount/volume and how Docker manages storage |

### Distinguishing host errors from container errors

From the host browser, use `http://localhost:<host-port>`. Do not use the service name `keycloak` as a public hostname because that name mainly has meaning on the corresponding Compose network.

From another container on the same Compose network, the service name can be resolved, but the internal connection's port and hostname differ from the browser URL. When integrating OIDC in later lessons, design consistent hostnames/issuers for callers; do not just change the issuer to `http://keycloak:8080` in one place and disable checks elsewhere.

### Distinguishing slow startup from startup failure

`docker compose ps` shows container status; logs show what the process is doing; discovery or the admin page shows whether the service is handling concrete requests.

When following logs, seeing no new lines does not by itself prove the container is hung. Send a test request from the host and cross-check status. Conversely, a container still running while the server is not yet serving requests is not ready to proceed with realm creation steps.

### Sharing evidence with secrets removed

When asking for help, provide:

```text
Docker and Compose versions
Keycloak image/tag or digest
Commands run and the failing step
Host port used
A relevant log snippet verified to contain no secrets
Container status and whether the volume already contained data
```

Do not send the entire `.env`, passwords, cookies, tokens, or screenshots containing administrative credentials. There is no need to enable very verbose logging across the entire system before identifying the error category.

## 13. Clean up and start over

There are two different cleanup levels.

### Keep data to continue learning

```text
docker compose down
```

This is the right choice when ending a study session while keeping realms and users for next time. Run `docker compose up -d` in the same project to continue.

### Delete data and reinitialize from scratch

Only do this if you want to discard all lab state:

```text
docker compose down --volumes
```

This command deletes the named volume managed by Compose in the lab configuration. Realms, users, passwords, and changes stored in the volume will be lost. Afterwards, `docker compose up -d` creates fresh data and bootstrap variables participate in initialization again according to the version in use.

Confirm the terminal is in the exact lab directory/project before running this. Do not run a command that prunes all Docker resources on the machine just to reset one lab.

Removing the image is a separate operation. You can keep the downloaded image so subsequent startups are faster; there is no need to delete the image after every study session.

## 14. Why is this configuration strictly for learning?

`start-dev` prioritizes developer experience and minimal initial setup. Local HTTP, a single instance, file-based storage, and lab accounts are deliberate choices for learning concepts, not an identity platform design for serving real users.

A production environment requires dedicated decisions on:

- Evaluated releases and security updates.
- Hostnames, TLS, and reverse proxy.
- External database, backup, and recovery.
- Secret management and administrative accounts.
- Monitoring, logging, network restrictions, and access policies.
- Upgradability, high availability, and failure testing.

Do not turn a lab into a production environment simply by exposing the port to the Internet or renaming the realm. Infrastructure and security choices must be designed for real-world requirements.

## 15. Completion criteria

The lab is complete when the learner can demonstrate the following outcomes:

| Verification | Expected outcome |
|---|---|
| Docker Compose | Reads configuration and runs the `keycloak` service |
| Access address | Admin page opens over loopback on the chosen port |
| Administration | Signs in with the initialized account |
| Realm | Dedicated `learning-lab` realm exists |
| User | `learner01` can sign in to the Account Console |
| OIDC discovery | Returns metadata with an issuer matching the realm and lab address |
| Data | Realm and user remain after `down` then `up` without deleting volumes |
| Cleanup | Can explain the difference between stopping a container and deleting data |

The result of this lesson is a local Keycloak environment with a clear lifecycle: create, run, observe, verify, persist data, and reset when needed. This provides the foundation for continuing to study client configuration, redirects/callbacks, authorization, and authentication flows independently of any specific application language.
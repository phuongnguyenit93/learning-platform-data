# Keeping Lab Configuration Reproducible and Secret-Free

## 1. Reproducing an environment does not mean copying all data

A Keycloak lab environment may run fine on one person's machine yet be hard to reuse when the image version is unclear, settings were tweaked manually without notes, and passwords live inside shared files. When it comes time to reset the lab, learners cannot tell what must be preserved and what can be recreated.

A reproducible lab must describe:

- Software and version being run.
- Non-sensitive server configuration.
- Realm, client, role, and group structures used for learning.
- How secrets are supplied at the moment they are needed.
- Steps to initialize, verify, stop, and reset data.

Every run does not need to produce identical passwords, tokens, cookies, session IDs, or internal user identifiers. Those values can and should be generated freshly according to their lifecycle. What must repeat is the structure and behavior of the lab exercise.

This lesson organizes a template set for a local lab using Docker Compose and Keycloak. The files, commands, and JSON snippets are examples for learners to create in their own lab directory, independent of applications written in any specific language.

## 2. Separate inputs into four categories

| Category | Examples | Should it go into the shared template? |
|---|---|---|
| Artifacts and pinned choices | Image version/digest, run mode | Yes, explicitly pinned and version-controlled |
| Non-sensitive configuration | Lab realm name, local port, test redirect URI | Yes, when free of internal info needing protection |
| Secrets | Admin password, DB password, client secret, private keys | Never real values; only document injection source |
| State data | Real users, sessions, tokens, volume data | Do not treat as shareable configuration files |

A file named `config`, `.env`, or `realm-export.json` does not automatically belong to the safe group. Classify by actual contents.

Hashed credentials must also be treated as sensitive data. "No plaintext passwords" does not mean user credential records can be published.

```mermaid
flowchart LR
    R[Secret-free template repo] --> C[Lab environment config]
    S[Secrets supplied at runtime] --> B[Controlled initialization]
    C --> B
    B --> K[Keycloak]
    K --> V[(Volume and state data)]
    T[Reviewed realm template] --> K
    K --> Q[Behavior verification]
```

## 3. Pin artifacts so results can be compared

A lab kit must specify the exact image used. Avoid `latest` because that name can point to different contents depending on when it is pulled.

Common pinning levels:

| Reference style | Characteristics |
|---|---|
| Mutable tag like `latest` | Convenient, but hard to ensure two pulls yield the same software |
| Specific version tag | Easy to read and reference; still requires understanding registry tag policies |
| Digest | Identifies artifact contents more strictly |

Lab maintainers should select a Keycloak release aligned with update policies, verify options and UI for that release, and record the tag or digest in non-sensitive configuration. Pinning a version does not replace updating; when upgrades are needed, create a tested and clearly documented change.

Never invent a digest in documentation. Digests must come from actual artifacts. For multi-CPU-architecture labs, understand whether the reference pins a multi-platform manifest or a single-architecture image.

In the examples below, `<APPROVED_VERSION>` is a placeholder that must be replaced with the pinned version before running. It is a template marker, not a real tag.

## 4. Proposed file layout

```text
keycloak-repro-lab/
├── compose.yaml
├── compose.bootstrap.yaml
├── .env.example
├── .env
├── .gitignore
├── .dockerignore
├── realm-template/
│   └── learning-lab-realm.json
└── README.md
```

Responsibilities of each part:

- `compose.yaml`: describes routine operation, containing no bootstrap secrets.
- `compose.bootstrap.yaml`: an overlay used only when initializing administration, referencing secrets from the process environment.
- `.env.example`: non-sensitive variables and placeholders to fill in.
- `.env`: filled-in local configuration; does not need to contain passwords in this design.
- `realm-template`: reviewed declarative data containing no real credentials.
- `.gitignore`: reduces the risk of adding local files or exported data to Git.
- `.dockerignore`: reduces the risk of sending sensitive files into the build context when an image build step exists.
- `README.md`: instructions for the lab lifecycle and verification criteria.

Dumps, unreviewed exports, HAR files, sensitive screenshots, and backups do not belong in the default shared file set.

## 5. Routine runtime configuration

### 5.1. `.env.example` contains only non-secret data

```dotenv
KEYCLOAK_IMAGE=quay.io/keycloak/keycloak:<APPROVED_VERSION>
KEYCLOAK_HTTP_PORT=8080
LAB_ADMIN_USERNAME=lab-admin
```

After copying to `.env`, replace `<APPROVED_VERSION>` with the course's pinned tag or replace the entire image reference with a verified digest. Do not run with the placeholder text unchanged.

If a team chooses to keep a non-sensitive per-environment configuration profile in Git, it can do so under clear conventions. What must be preserved is keeping secret values out of that profile and avoiding reliance on a file that exists only on the author's machine without others knowing how to create it.

### 5.2. `compose.yaml`

```yaml
name: keycloak-repro-lab

services:
  keycloak:
    image: ${KEYCLOAK_IMAGE:?Set a pinned KEYCLOAK_IMAGE}
    command: ["start-dev", "--import-realm"]
    ports:
      - "127.0.0.1:${KEYCLOAK_HTTP_PORT:-8080}:8080"
    volumes:
      - keycloak_lab_data:/opt/keycloak/data
      - ./realm-template:/opt/keycloak/data/import:ro
    restart: "no"

volumes:
  keycloak_lab_data:
```

This design has specific intentions:

- Publishes HTTP only on the host's loopback interface for the local lab.
- Retains development data inside a named volume.
- Mounts the realm template read-only into the lab's import location.
- Excludes bootstrap admin details from routine runtime configuration.
- Keeps the project name stable so a different volume set is not accidentally created by renaming the parent folder.

`start-dev` and the development database serve a single learning instance. They do not replace production database, TLS, backup, and high-availability designs.

### 5.3. `compose.bootstrap.yaml`

```yaml
services:
  keycloak:
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: ${LAB_ADMIN_USERNAME:-lab-admin}
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KC_BOOTSTRAP_ADMIN_PASSWORD:?Provide bootstrap password for this invocation}
```

Bootstrap variables must match the pinned Keycloak release. Do not mix variable names and behaviors from guides belonging to different version lines.

This file contains no real passwords. It only requires a password to be supplied for the initialization command. When reading `compose.yaml` alone, routine operational commands do not need to resolve a bootstrap secret variable that has already been removed from the environment.

Separating the override also prevents a common operational snag: placing a required password expression inside the main file, and then after clearing the password variable being unable to run `logs`, `ps`, or `down` because Compose refuses to parse the configuration.

## 6. Receive passwords outside configuration files

There are several ways to supply secrets at runtime: interactive prompts, secret management tools, or deployment platform capabilities. For a local lab, interactive input avoids putting passwords into files and command history.

The PowerShell example below assumes a dedicated lab terminal is used and `KC_BOOTSTRAP_ADMIN_PASSWORD` is not already set for another purpose:

```powershell
$labBootstrapPassword = Read-Host 'Admin password for new lab' -AsSecureString

try {
    $env:KC_BOOTSTRAP_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new('', $labBootstrapPassword).Password

    docker compose -f compose.yaml -f compose.bootstrap.yaml config --quiet
    if ($LASTEXITCODE -ne 0) {
        throw 'Invalid Compose configuration'
    }

    docker compose -f compose.yaml -f compose.bootstrap.yaml up -d
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to initialize lab container'
    }
}
finally {
    Remove-Item Env:KC_BOOTSTRAP_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $labBootstrapPassword.Dispose()
}
```

The password never appears as a literal string in commands recorded in history. `finally` clears the environment variable from the PowerShell process afterwards, even if an error occurs.

However, this method still passes the secret as a container environment variable. Someone with Docker admin rights or container metadata read access may be able to inspect it. This is a pragmatic choice for a local lab, not a secure vault for every threat model.

Do not print environment variables, do not run full Compose config rendering and share the output, and do not interpret `SecureString` as proof the secret never existed in plaintext when passed to the application.

### After bootstrap succeeds

Use the main file to check status and logs:

```text
docker compose ps
docker compose logs --tail 100 keycloak
```

Wait for Keycloak to be ready, sign in as administrator, and confirm initial data is saved. Afterwards, you can recreate the service using the routine configuration:

```text
docker compose up -d
```

Compose applies the main file without the bootstrap environment from the override. With the same successfully initialized named volume, the admin account remains in the data; there is no need to keep the bootstrap password in the container configuration for daily runs.

This step does not automatically alter or revoke the created account's password. When existing passwords need management, use appropriate administrative workflows. Changing bootstrap variables is not a password-reset mechanism for a system that already has data.

## 7. Realm templates contain only approved structure

A realm template can describe the realm, public clients for the lab, roles, and groups without containing credentials.

Example `realm-template/learning-lab-realm.json`:

```json
{
  "realm": "learning-lab",
  "enabled": true,
  "registrationAllowed": false,
  "resetPasswordAllowed": false,
  "verifyEmail": false,
  "roles": {
    "realm": [
      {
        "name": "learner",
        "description": "Role used in lab exercises"
      }
    ]
  },
  "groups": [
    {
      "name": "learners",
      "realmRoles": ["learner"]
    }
  ],
  "clients": [
    {
      "clientId": "learning-web",
      "protocol": "openid-connect",
      "enabled": true,
      "publicClient": true,
      "standardFlowEnabled": true,
      "directAccessGrantsEnabled": false,
      "serviceAccountsEnabled": false,
      "redirectUris": [
        "http://localhost:3000/auth/callback"
      ],
      "webOrigins": [
        "http://localhost:3000"
      ]
    }
  ]
}
```

Schema and import behavior must be verified against the pinned release. This template only creates structure for subsequent lessons; it does not start an application on port 3000 and does not prove the application's redirect/callback works.

A public client has no client secret to package. Do not pick a public client merely to dodge secret management when the application architecture genuinely needs a confidential client. Client type must follow the application's ability to keep secrets and its protocol model.

The template contains no user accounts or hardcoded passwords. After initialization, learners can create `learner01` via the Admin Console and set a dedicated password for the lab run. The runbook must state that step clearly so the absence of users is not mistaken for an import error.

### Startup import is not a mechanism to sync every change

With a distribution's startup realm import mechanism, a realm that does not yet exist can be created from the template file. Once the realm already exists, do not assume editing the JSON and restarting will overwrite all old data.

Distinguish:

- **Clean initialization:** database has no realm yet; apply template to create initial structure.
- **Updating an existing system:** apply configuration changes via API/administration or a designed migration workflow.
- **Resetting the lab:** intentionally clear lab data and reinitialize from the template.

Do not expect "every startup syncs to the JSON" if the tool in use does not provide that behavior. Nor should import be used as a way to modify operational data without evaluating scope and overwrite behavior.

## 8. Do not treat exports as ready-made safe configuration files

An export can be very useful for inspecting current structure, yet may not be safe to place into a template repository.

Depending on export method and scope, the data may contain or reference:

- Users, emails, and identifying attributes.
- Credentials or hashed authentication data.
- Client secrets.
- SMTP or identity provider credentials.
- Federated component configurations containing sensitive values.
- Keys or material needing protection under the active mechanism.

Some export options may mask or omit certain fields. That does not guarantee all remaining fields are safe. Secret-masking placeholders can also make the file unusable for reproducing desired behavior as expected.

### Prefer building templates via an allowlist

A more controllable approach is starting with a small template containing only the fields needed for the lesson, then adding pieces intentionally. Do not take a large export from a real system and merely delete fields named `password`.

Field names are not a complete secret-detection tool. Secrets can live in `config`, `value`, a nested JSON string, or provider-specific structures. Base64 encoding also does not make data non-secret.

A process for turning an export into a template can include:

1. Store the raw export in a separate location with appropriate access controls.
2. Select only the configuration objects needed for the lesson.
3. Remove user data and authentication values.
4. Replace internal addresses with intentional lab values.
5. Inspect nested fields and provider configurations as well.
6. Import into a clean lab environment.
7. Verify the described behavior, not merely that the JSON is valid.

A realm export does not replace all backup types. It has its own scope, consistency model, and recovery capability. Do not take having a JSON file as proof you can fully restore Keycloak's database, sessions, and entire state.

## 9. Git and build context are two different leak paths

### 9.1. `.gitignore`

Example:

```gitignore
.env
.env.*
!.env.example
secrets/
exports/
backups/
*.har
*.key
*.p12
*.pfx
```

This list reduces the risk of adding common local files. Do not ignore all `*.json` files because the realm template JSON needs version control.

`.gitignore` does not protect files already tracked by Git. Nor does it stop someone from explicitly force-adding an ignored file. Once a secret has been committed, deleting the file in a new commit does not remove its contents from history.

Review changes before committing and use appropriate secret-scanning mechanisms. Scanners assist detection; they are not proof that every sensitive string has been removed.

### 9.2. `.dockerignore`

If the lab later includes a custom Dockerfile, the build context is a separate path to control:

```dockerignore
.git/
.env
.env.*
secrets/
exports/
backups/
*.har
*.key
*.p12
*.pfx
```

Files ignored by Git can still be sent into the build context if Docker is not configured to exclude them. An overly broad `COPY . ...` instruction can accidentally bundle unwanted data.

Never bake secrets into images via `ARG`, `ENV`, or files copied and deleted in a later step. Image layers, build caches, or logs may still retain the data. Nor should unreviewed realm exports be placed into images just to "carry configuration with the container."

## 10. Write a runbook sufficient for others to reproduce

A lab `README.md` should describe the full lifecycle rather than just giving a `docker compose up` command.

Minimum contents:

```text
1. Lab goal and limitations
2. Pinned Docker/Compose and Keycloak image versions
3. Required files and non-sensitive variables to populate
4. How secrets are supplied for bootstrap
5. Initialization commands and readiness indicators
6. Admin URL, realm, and learner accounts to create
7. Outcomes to verify
8. How to stop while keeping data
9. How to reset lab data
10. How to update versions and report issues with secrets redacted
```

Never write real passwords into the runbook. You may list non-sensitive lab usernames and instructions to obtain/set passwords via an appropriate mechanism.

If an action is performed through the UI, specify the exact object, field, and expected result. For example: "create user `learner01` in realm `learning-lab`, set a dedicated password, do not grant admin permissions." Avoid vague notes like "configure as before."

Documentation should indicate what has been verified on the course's version. When upgrading versions, re-evaluate imports, bootstrap options, and UI steps instead of just changing the tag on one line.

## 11. Verify reproducibility with a clean run

A long-lived environment can hide missing inputs. For example, a realm left in a volume makes learners think a new import file was applied; an old admin account makes bootstrap appear to work even when new variables are wrong.

Therefore, verifying reproducibility requires a clean, dedicated lab scope that does not touch data you need to keep. A workflow can be:

1. Check that template files contain no secrets and do not depend on paths existing only on the author's machine.
2. Pin the image and create a secret-free `.env` from the template.
3. Initialize using a new secret supplied at runtime.
4. Confirm Keycloak is ready and the template realm is present.
5. Create the test user per the runbook.
6. Verify sign-in and OIDC metadata.
7. Recreate the container while keeping the volume to check persistence.
8. If needed, reset lab data and repeat with a different secret.

Criteria should focus on behavior:

| Verification | Required outcome |
|---|---|
| Software | Exact pinned image/tag or digest |
| Structure | Expected realm, client, roles, and groups exist |
| URLs | Discovery returns an issuer matching the lab address |
| Authentication | Test user can sign in under the documented policy |
| Secrets | Shared files contain no credentials from the run |
| Restart | Data persists when recreating only the container |
| Reset | A fresh lab can be created with a new secret using the same runbook |

Do not require tokens or UUIDs generated across two clean runs to be identical. Those values are not structural reproducibility criteria for the lesson.

## 12. Stop, preserve data, and reset intentionally

Stop and remove containers while keeping the named volume:

```text
docker compose down
```

Next time, use the routine configuration to resume:

```text
docker compose up -d
```

To start over completely with the state of this exact lab:

```text
docker compose down --volumes
```

The command with `--volumes` deletes data in named volumes belonging to the lab configuration, including saved realms, users, and passwords. Only run it when inside the exact directory/project and that data is no longer needed. After resetting, re-run the bootstrap step and initialization workflow.

Do not run machine-wide Docker prune commands just to reset one lab exercise. Cleanup scope must match lab scope.

If a team wants to preserve data across multiple lessons, specify clearly whether to "continue on the existing volume" or "start from a clean state." Those two modes have different preconditions and import outcomes.

## 13. When a secret is found in shared files

A secret that has appeared in a source repository, image, log, or shared file must be handled according to its actual exposure scope. Renaming the file or adding `.gitignore` afterwards does not revoke the secret.

An appropriate response sequence typically includes:

- Revoke or rotate the exposed credential.
- Identify where copies were stored, including Git history, registries, artifacts, logs, and support systems.
- Remove or restrict access to copies per each store's procedures.
- Check accounts/services reusing the same credential.
- Fix the template kit so the mistake does not repeat on future initializations.

Even for short-lived tokens, "about to expire" should not be treated as sufficient if it already allowed access during the exposure window. For private keys or long-lived credentials, remediation scope may extend beyond a single file.

In labs, a key upfront choice is never reusing passwords or keys from real systems. That ensures learning and remediation exercises never spill over beyond the lab itself.

## 14. Pitfalls to avoid

| Pitfall | Accurate understanding |
|---|---|
| `.env` is always a secret file | Depends on contents; in this design `.env` holds only non-sensitive config |
| Once ignored, it cannot leak | Ignoring does not scrub history and does not apply to all sharing channels |
| Having a realm export reproduces everything | Exports have limits and may contain sensitive data or lack parts needed for recovery |
| Removing `password` from JSON makes it clean | Client secrets, credential hashes, provider configs, and nested fields may remain |
| Environment variables can never be read | Host/container admin privileges may allow inspecting them |
| Editing JSON and restarting always updates the realm | Initial import differs from migrating/syncing existing configuration |
| Same tag means every pull gives the exact same image | Understand tag mutability and use digests when stricter guarantees are required |
| Reproducibility requires the same password | The same structure can be reproduced with a new secret on every run |

A good lab kit lets others rebuild identical behavior from clear inputs while secret values are supplied separately and state data has a documented lifecycle. With Keycloak, this separation lets you study realms, clients, login, and session administration without turning exercise files into credential storage.
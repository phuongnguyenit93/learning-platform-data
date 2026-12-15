# Never Publish Realm Exports Containing Sensitive Data

A realm export is a snapshot of Keycloak configuration and can contain identity data, authentication credentials, or connection configs. A JSON file convenient for migrating environments can also become a secret leak vector if committed to a public repository, placed in broadly readable artifacts, or pasted into tutorials.

In the **Keys and Secrets** chapter, this article explains how to evaluate an export before sharing, distinguish export types, and build appropriate handling workflows. Scope covers the centralized Keycloak identity platform broadly—from clients, users, and realms to LDAP, SMTP, identity provider links, and signing keys—independent of Java or Spring.

## 1. Learning Objectives

After this lesson, learners can:

- Explain why exports must be classified and protected from the moment of creation.
- Distinguish CLI exports from partial exports via the Admin Console.
- Identify secrets, user credentials, personal data, and architectural details in JSON.
- Build shareable config templates using synthetic data and field allowlists.
- Organize controlled storage, inspection, and exchange of exports.
- Respond to export leak incidents according to the specific leaked data types.

The working rule is to treat raw exports as sensitive data until source, scope, and contents have been verified. A filename like `realm-export.json`, absence of a top-level `password` field, or a secret scanner finding zero hits is never enough to declare a file safe for publication.

## 2. What Can an Export Carry?

Depending on version, export method, user-export options, and configured providers, exported data varies. No short list of JSON paths applies safely to every realm.

| Data group | Examples to check | Impact if exposed |
|---|---|---|
| Client secrets | Client secrets of confidential clients, client auth configs | Can be used to authenticate clients or invoke flows authorized for the client |
| Connection credentials | SMTP passwords, LDAP bind credentials, identity provider secrets | Can compromise systems external to Keycloak |
| User credentials | Local credential data, password hashes, OTP secrets if exported | Enables offline attacks or exposes auth factors depending on credential type |
| Key material and provider configs | Directly configured private keys, unlock info, or provider parameters if exported | Can affect signing capability or key usage |
| Personal data | Usernames, emails, full names, phone numbers, custom attributes, federated links | Identifies users, reveals contacts, or leaks account relationships |
| Authorization relationships | Role mappings, groups, service accounts, authorization policies | Reveals privileged accounts and access-control structure |
| Internal architecture | LDAP/SMTP URLs, redirect URIs, internal domains, federated issuers | Aids system reconnaissance or leaks internal topology |
| Extension-added data | Custom configs and attributes whose names do not suggest secrets | Can slip past filters looking only for common field names |

Do not assume every export contains every item in the table. For instance, a provider using keys in an external system may export only reference config; externally held private keys do not automatically appear merely because the realm uses that provider. Conversely, a private key previously imported directly into configuration requires special inspection when component data is exported.

Having a public client with no client secret also does not make the entire realm public data. The realm can still contain other confidential clients, user accounts, and sensitive connections.

## 3. CLI Exports and Partial Exports Have Different Properties

Keycloak offers export paths serving different purposes. CLI exports support exporting realms and users using various strategies; `--users skip` omits only the user portion. Partial exports via the Admin Console omit users and mask sensitive values like passwords or client secrets with `*`. [Keycloak — Importing and exporting realms](https://www.keycloak.org/server/importExport).

| Method | Points to remember when assessing contents |
|---|---|
| CLI export with users | Must inspect both realm config and files containing users/credentials |
| CLI export with `--users skip` | Still contains realm, client, and provider configs needing assessment |
| Admin Console partial export | Applies standard secret masking; still review remaining data and configs |
| Custom scripts using Admin API | Depends on endpoints, account permissions, and tool assembly logic |
| Files processed by transform scripts | Depends on scope and correctness of transforms; inspect newly added data too |

### Skipping Users Does Not Remove All Secrets

A team needing only client configuration should choose not to export users. That is a useful input-reduction step, yet client secrets, identity provider configs, SMTP, or LDAP may still remain in realm configuration.

Similarly, exporting only one specific realm avoids accidentally exporting other realms, yet does not replace inspecting the chosen realm's contents.

### Asterisk Masking Is Not Recoverable Data

A value of `**********` in a partial export indicates the original value was masked, not encrypted data reversible into a secret. Do not import a masked file assuming every integration regains its original credentials.

Partial exports suit viewing or sharing partial config within functional scopes. They do not supply the same data as full exports. During recovery, know which secrets must be re-issued from authoritative sources.

### Exports Do Not Replace a Full Backup Plan

Realm exports have consistency and scope limits; for example, they omit persisted sessions and certain operational data groups. Keycloak documentation recommends stopping nodes before exporting to prevent concurrent edits from creating inconsistent data. Backup/restore plans must be designed specifically for the running architecture. [Keycloak — Import/export limitations](https://www.keycloak.org/server/importExport).

## 4. User Credentials Must Be Treated as Sensitive

In Keycloak's data representation, a user may carry a `credentials` list; credential representations include fields like `secretData` and `credentialData`. Semantics depend on credential type and cannot be assessed solely from a generic `value` field name. [Keycloak Admin REST API — CredentialRepresentation](https://www.keycloak.org/docs-api/latest/rest-api/index.html#CredentialRepresentation).

The schematic example below illustrates structure only and holds no real credentials:

```json
{
  "username": "synthetic-learner-01",
  "credentials": [
    {
      "type": "password",
      "secretData": "<credential-secret-data>",
      "credentialData": "<credential-type-parameters>"
    }
  ]
}
```

### Password Hashes Are Not Safe to Publish

Hashes are not plaintext passwords and normally cannot be submitted as passwords to log in. However, anyone holding hashes and associated parameters can run offline password guessing. Salting and high-cost algorithms reduce attack efficiency without turning hashes into non-sensitive data. [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

Login attempt limits inside Keycloak do not throttle someone who copied data to compute offline. Therefore, responses to exposed hashes must reflect data type, algorithm, cost factor, exposure time, and affected user scope.

### OTP and WebAuthn Do Not Share the Same Secret Type

For shared-secret OTP, leaking the seed can compromise code generation. For WebAuthn, authenticator private keys should not be assumed present in realm exports merely because WebAuthn credentials exist in the system. Analyze the exact exposed data type rather than applying one blanket conclusion to all credentials.

Beyond credentials, stripping names while leaving emails, federated IDs, or distinctive attribute sets intact can still identify individuals. Swapping a few fields for pseudonyms does not prove a dataset is anonymized enough for publication.

## 5. Why Find-and-Delete Scripts on a Few Fields Usually Fall Short

Simple scripts often delete only `users` and `clients[].secret`. That approach can miss:

- Secrets nested deep inside `config` of identity providers or components.
- Values embedded inside a JSON string nested within outer JSON.
- Old fields, new fields, or formats produced by other versions.
- Custom attributes using names that do not contain `secret` or `password`.
- Split user files and export files lingering in other directories.
- Personal data and architectural details not matching secret patterns.

Replacing every long string is also unreliable sanitization. Secrets can be short, while public keys, IDs, or non-secret config strings can be long. Worse, replacing the wrong fields can break the sample's ability to demonstrate the bug or behavior you meant to share.

What must be defined is **which data is permitted in the shared artifact**, followed by verifying the shared artifact strictly matches that scope.

## 6. Three Artifact Types Requiring Separate Handling

| Artifact | Purpose | Appropriate governance |
|---|---|---|
| Raw export | Controlled migration or recovery | Encrypted, access-restricted, explicit retention and audit |
| Reduced diagnostic bundle | Helps authorized staff analyze a specific issue | Keep only needed parts, inspect contents, share via protected channel |
| Public config sample | Tutorials, synthetic reproductions, repo examples | Purpose-built using field allowlists and synthetic data |

An internally shared copy is not automatically approved for public repositories. Nor should everyone with source-code read access automatically be allowed to download production exports.

Classification must attach to both the artifact and its storage location. Labeling a filename "confidential" while placing it in a public bucket still breaks real access boundaries.

## 7. Workflow for Controlled Exporting and Holding Raw Files

### 7.1. Minimize Data Before Exporting

Define the goal first: migrating users too, needing only one client's config, or illustrating an authentication flow? If an authorized admin tool can fetch just the needed single config, do not take a huge dump merely to extract a small piece.

With CLI exports, apply realm scoping and appropriate user strategies. Illustrative example in a managed environment:

```bash
# Target directory must be created and permissioned beforehand.
# Stop or coordinate nodes per a verified export plan.
umask 077
bin/kc.sh export \
  --realm learning \
  --dir /secure/keycloak-export/raw \
  --users skip
```

This command skips only users. Output must still be handled as sensitive data. Database connection settings for the export process must come from governed sources; never append real passwords to command lines or logs.

`umask` in the example is a Unix shell mechanism. On Windows, apply appropriate ACLs to the target directory and exporting account. Check permissions on pre-existing directories too; changing umask does not retroactively fix old permissions.

### 7.2. Write Files Directly in Protected Locations

Choose directories outside frequently committed workspaces, outside web roots, and outside auto-uploaded artifact zones. In containers, verify target volumes, read/write rights, and whether data persists after container exit.

Avoid writing raw files into public directories intending to move them later. Even brief temporary existence can let sync agents or artifact collectors duplicate them.

### 7.3. Protect Both Storage and Transit

When storing beyond immediate short-term processing, use encrypted storage and access controls. Separate export retrieval rights from decryption key management where required by org policy. In transit, use authenticated channels and limit recipients.

Zipping or renaming extensions does not inherently provide confidentiality. Weak archive passwords and sending passwords over the same channel as files must also be avoided.

### 7.4. Track Governance Metadata Without Copying Secrets into Metadata

Record artifact ID, source realm/environment at allowed detail level, Keycloak version, timestamp, creator, purpose, user scope, storage location, and retention deadline. Checksums can be recorded for integrity checks.

Checksums do not encrypt contents and never make an artifact safe to publish. Metadata must also exclude credentials, access-token URLs, or full config contents.

## 8. Creating Public Samples from Synthetic Data

For tutorials or public bug reports, the best control is building a minimal test realm reproducing the behavior using fake names and fresh credentials unrelated to production. Keep only fields required for others to understand or reproduce the issue.

Example sample config showing roles and a public client:

```json
{
  "realm": "learning-example",
  "enabled": true,
  "roles": {
    "realm": [
      { "name": "learner" },
      { "name": "instructor" }
    ]
  },
  "clients": [
    {
      "clientId": "learning-web-example",
      "protocol": "openid-connect",
      "enabled": true,
      "publicClient": true,
      "standardFlowEnabled": true,
      "directAccessGrantsEnabled": false,
      "redirectUris": [
        "https://app.example.invalid/callback"
      ],
      "webOrigins": [
        "https://app.example.invalid"
      ]
    }
  ]
}
```

The sample uses an example-reserved domain and holds no users, secrets, or key material. This illustrates **shareable data scope**; full integration requirements such as PKCE, scopes, mappers, or client policies should be configured for the specific scenario.

If a scenario needs a confidential client, generate a fresh test-only secret or inject secrets at deployment time. Never retain production secrets merely so sample files "work out of the box". For public guides, sample shared secrets must also never be reused in environments holding real data.

### Using Placeholders Intentionally

Placeholders can represent values injected at import time, yet you must understand how import resolves environment variables and where resolved values land. Keycloak documentation warns that referencing environment variables in realm imports must avoid exposing sensitive values into unintended locations. [Keycloak — Environment variables in realm configuration files](https://www.keycloak.org/server/importExport#_using_environment_variables_within_the_realm_configuration_files).

A file holding `${SOME_SECRET}` does not yet hold real values, yet rendering or importing steps can materialize real values inside downstream artifacts. Inspect the entire build and publication pipeline, not just the initial template file.

## 9. Inspecting Contents Without Printing Secrets to Logs

Inspection steps should run inside environments authorized to access raw files, limiting output strictly to JSON paths or error codes. Never run `cat`, dump full JSON, or use debug commands printing data in CI just to prove "it was checked".

The following example uses `jq` to list **paths with names suggesting sensitivity** without printing values:

```bash
jq -r '
  paths(scalars) as $p
  | select(
      ($p | map(tostring) | join("."))
      | test("password|secret|credential|private.?key|token"; "i")
    )
  | $p | map(tostring) | join(".")
' /secure/keycloak-export/raw/learning-realm.json
```

This is a review aid, not a safety certifier. Important limitations:

- Harmless field names can contain sensitive values.
- Nested JSON strings are not automatically parsed into subtrees.
- Custom configs and user attributes can fall outside name patterns.
- JSON paths themselves can contain sensitive names or IDs if used as keys.
- Empty output proves only that nothing matched this regex.

For public samples with fixed schemas, enforce key allowlists, data types, and item counts. Any unallowlisted field should fail validation for human review rather than passing publicly by default.

### Combining Multiple Check Layers

A workflow can combine:

1. Schema and allowed-field checks.
2. Scanning for known credential, private-key, and secret patterns.
3. Checking emails, hostnames, URLs, and IDs linked to real environments.
4. Reviewing free-form config blocks and extensions.
5. Verifying synthetic data still reproduces the sharing objective.
6. Approving the exact final artifact version being published.

Secret scanners can miss random client secrets or non-standard internal values. Never treat a "0 findings" result as certification that all contents are safe to publish.

## 10. Repositories, CI/CD, and Container Images

### Repositories

Ignore rules can help avoid accidentally committing directories holding raw exports:

```gitignore
# Example: local-only folder for raw export handling
private-keycloak-exports/
```

This rule neither blocks files already tracked by Git nor cleans commit history. Nor does it replace access controls or pre-push checks. Separate where version-controlled templates live from where operational exports reside.

Private repositories still have many users, integration tokens, runners, and clones. Source-code read access should not implicitly grant read access to production identity data.

### CI/CD

Often-overlooked copy sources include wildcard artifacts, workspace caches, error logs, temp files, test reports, job attachments, and debug dumps.

A sample-generation pipeline needs a clear path:

```text
Raw file in restricted zone
    → data-reduction step
    → scope and content checks
    → approved artifact
    → designated sharing destination
```

Each step must emit only the exact required artifact. Never upload an entire working directory that may still hold raw files or scratch data. Log masking also cannot guarantee hiding secrets once encoded, line-wrapped, or reformatted.

### Container Images

If a raw export is `COPY`'d into an image and deleted in a later layer, data can survive in the earlier layer. Images used to seed test environments can also spread via registries, build caches, and developer laptops.

Package only verified samples and synthetic data. Per-environment credentials are injected at runtime or controlled deployment steps, never inherited from a production realm export.

## 11. Test Copies Must Not Carry Production Access

Importing a production export into a test environment creates risk even if the file was never made public. SMTP, LDAP, identity provider, or external endpoint settings can still point to live systems.

Before enabling a test environment, confirm:

- User data and credentials have been sanitized for testing purposes.
- Client secrets and service accounts are dedicated to the test environment.
- SMTP sends no mail outside approved test scope.
- LDAP and identity providers make no unintended calls to real systems.
- Redirect URIs, web origins, and related endpoints belong to the test environment.
- Realm keys were not copied for unintended cross-environment sharing.

Network isolation or temporarily disabling integrations can be applied before starting the test environment. Changing Keycloak's own hostname does not rewrite every hostname, secret, and privilege stored inside realm configuration.

## 12. If a Realm Export Has Been Exposed

First, identify and restrict where access remains open, while assessing exposed data to revoke or rotate affected credentials. Merely deleting the latest file from a repository does not remove clones, commit history, or copies in other systems.

GitHub recommends addressing leaked secrets by revoking or rotating them first; rewriting history requires coordination due to impacts on commits and clones. History cleanup never revokes values someone already copied. [GitHub Docs — Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

### 12.1. Scope the Artifact and Exposure Window

Record file version, publication time, location, access rights, and observable downloads. Preserve evidence in restricted storage. Stop further circulation of the export while reporting the incident.

Inventory places that may retain copies: branches, tags, pull requests, forks, release attachments, CI artifacts, container registries, buckets, CDN caches, developer machines, and support systems that received the file.

### 12.2. Respond by Data Category

| Exposed data | Remediation direction to evaluate |
|---|---|
| Client secrets | Generate new values, redistribute to clients, revoke old values, audit enabled flows/permissions |
| SMTP/LDAP/IdP credentials | Coordinate with target services, rotate credentials, update all consumers, review access logs |
| Password hashes | Assess offline guessing feasibility and affected users; enforce password resets per incident response |
| OTP shared secrets | Assess credential revocation and require re-enrollment of affected factors |
| Token signing private keys | Execute emergency key rotation, update verifiers, and revoke trust in old keys |
| Personal data | Assess identifiability, affected individuals, and organizational notification procedures |
| Internal endpoints or policies | Assess exploitability combined with other permissions and data |

Rotating client secrets does not automatically invalidate already-issued access tokens. Likewise, removing public keys from sources does not guarantee applications immediately purge cached keys. Response must cover token lifecycles, sessions, and Keycloak-consuming systems.

### 12.3. Closing Access Does Not Close the Entire Incident

After restricting storage locations, monitor for old credential usage, confirm systems picked up new values, and verify no automated re-publication paths remain. For non-rotatable data such as personal information, remediation cannot rest solely on changing secrets.

History rewrites, cache purges, or artifact deletions must follow the storage system's controlled procedures. Never expect one delete command in one place to recall every copy across the network.

## 13. Acceptance Criteria Before Sharing

For a sample intended for public release, the team must be able to answer:

- Which environment produced the artifact and was real data needed at all?
- What specific purpose does each remaining data group serve in the example?
- Are any users, credentials, secrets, private keys, or unreviewed free-form fields present?
- Do URLs, emails, IDs, and org names use appropriate synthetic data?
- Could rendering or importing produce a downstream artifact containing real values?
- Which exact file is being uploaded, and are any raw files accompanying it?
- Do checks cover schema, nested strings, and active extensions?
- Does the recipient need this full artifact or only a smaller excerpt?

For internal recovery exports, criteria instead cover access controls, encryption, consistency, retention, recoverability, and integrity. A file unsuitable for sharing may still need to be retained intact for recovery; protect it with matching storage and operational controls.

## 14. Practice with Synthetic Data

Create a test realm with a public client, a confidential client using a test-only secret, and a few synthetic accounts. Do not connect production SMTP, LDAP, or identity providers.

Perform:

1. Export via CLI with users; observe data groups and generated files in a restricted zone.
2. Export the same realm with `--users skip`; compare remaining scope without putting secret values into reports.
3. Perform a partial export via Admin Console; inspect masking behavior and selected resources.
4. Build a minimal sample containing only needed shareable config with synthetic data.
5. Run schema validation and field-name inspection; add a mock custom field to observe limits of keyword scanning.
6. Verify the pipeline publishes only the final sample, never raw or temporary files.
7. Simulate exposing a test secret, then rotate it and confirm the old value stops working per the relevant mechanism.

Document data scope per export method, where raw files reside, the approved shareable sample, and verification evidence on the final artifact. Reports must use only field names or non-sensitive identifiers.

A sound workflow preserves both recoverability and data governance: operational exports are properly protected, while published content is built from minimal scope and verified synthetic data.

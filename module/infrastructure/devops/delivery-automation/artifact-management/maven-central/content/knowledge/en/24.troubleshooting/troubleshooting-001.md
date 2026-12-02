# Handling 401 or 403 Caused by Token, Permission, or Namespace Mismatch

When publishing a library to Maven Central, HTTP errors `401 Unauthorized` and `403 Forbidden` frequently appear during authentication or permission checks. However, these two codes do not have just a single cause. A request might use the wrong token type, send a malformed token, run under an account without namespace permissions, publish to a groupId outside the granted namespace, or attempt to overwrite an already published release. The same `403` code can also appear on artifact download endpoints due to anti-abuse policies, which is completely different from publishing permissions.

To resolve the issue quickly, you must first identify **which endpoint the request is calling, which service it targets, and what the response body says**. Do not repeatedly rotate tokens or grant broader permissions before identifying the error layer. This lesson guides you through diagnosing layer by layer from the HTTP request, Portal user token, Maven/Gradle configuration, and organization membership to namespace and artifact state.

This lesson belongs to the **Troubleshooting** chapter of the Maven Central artifact management module. The module covers the workflow for consuming and publishing JVM libraries, from GAV coordinates, namespace verification, preparing the POM, and signing artifacts to verifying releases and integrating Maven, Gradle, and CI/CD.

After this lesson, you will be able to:

- Distinguish `401` caused by authentication from `403` caused by permissions, policies, or artifact state.
- Verify the Central Portal user token and `Authorization: Bearer` header format.
- Fix credential configuration in Maven `settings.xml` and Gradle.
- Check organization role, namespace grants, and namespace status.
- Determine whether a groupId falls within a granted namespace.
- Distinguish Central Portal from legacy OSSRH services and Maven Central download endpoints.
- Collect evidence for a Central Support request without exposing credentials.

## 1. Reading Error Codes in the Right Context

You cannot conclude the root cause from the three HTTP digits alone. Record the host, path, HTTP method, and the response body with sensitive data redacted.

| Code | Common meaning | First thing to check |
|---|---|---|
`401 Unauthorized` | The server does not accept the credentials or the request did not send valid credentials | Token, header format, expired/revoked token, service type |
`403 Forbidden` | The request reached the service but was rejected by permissions or policy; sometimes the response also uses this code for other states | Namespace, organization role, immutable GAV, policy, and response body |
`404 Not Found` | Endpoint, deployment ID, or resource does not exist or is not exposed | URL, API path, ID, and target service |
`409 Conflict` | There is a state or resource conflict per the specific API | Deployment state, repeated operations, and current data |
`429 Too Many Requests` | The request is temporarily rate-limited | Request rate, backoff, and retry policy |
`5xx` | Service-side or gateway error | Correlation/request ID, service status, and controlled retry |

### Three Commonly Confused Targets

| Host/target | Purpose | How to interpret errors |
|---|---|---|
`central.sonatype.com/api/v1/publisher/...` | Central Publisher Portal API to upload, check status, publish, or drop deployments | Check Portal token, organization/namespace permissions, and deployment state |
`s01.oss.sonatype.org`, `oss.sonatype.org`, or legacy OSSRH endpoints | Legacy publishing/staging service or compatibility flow depending on configuration | Identify the namespace and token type required by that service |
`repo.maven.apache.org/maven2` or `repo1.maven.org/maven2` | Public artifact downloads for consumers | Do not assume it is a Portal token error; check repository policy, request volume, and egress IP |

A `401` on the Portal API and a `403` when a consumer downloads a file from Maven Central are two different situations. Do not modify publishing credentials to fix a download error if that endpoint does not use those credentials.

## 2. Quick Diagnostic Decision Tree

```text
Received HTTP 401 or 403
          |
          v
Record host + path + method + response body
          |
          v
Is this the Portal Publisher API?
      /                 \
    Yes                  No
    |                     |
    v                     v
401?                 OSSRH endpoint?
 |                    /       \
 v                  Yes        Repo download?
Check Portal         |             |
token/header         v             v
                     Check         Check 403
                     token type    policy/IP/volume,
                     and service   not Portal token

Portal API returns 403?
          |
          v
Check organization + namespace grant + groupId
          |
          v
Check if GAV already exists / release is immutable?
          |
          v
Compare response body and escalate if still unclear
```

Before changing configuration, save:

- Full URL with query parameters containing secrets or sensitive information removed.
- HTTP method, status code, and redacted response body.
- UTC timestamp, and request/correlation ID if present.
- Tool and version (Maven, Gradle, plugin, curl, CI runner).
- GAV and namespace being published.
- Target service: Central Portal, OSSRH, or download repository.

Never paste raw `Authorization` lines, tokens, passwords, or private keys into issues, chats, or support tickets.

## 3. Handling 401: Checking the Central Portal User Token

The Central Publisher Portal API requires a **user token** generated in Central Portal. This is not your Portal login password and not a token from another publishing service.

### Creating or Replacing a Token

1. Log in to the right account on Central Portal.
2. Open the User Tokens page: `https://central.sonatype.com/usertoken`.
3. Create a new token with a descriptive workload name and appropriate expiration.
4. Save the token username and token password immediately when the Portal displays them.
5. Update your secret store/CI or Maven/Gradle settings.
6. Revoke old tokens if a token is exposed, no longer needed, or unused.

The Portal only displays the credentials at creation time; if you close the dialog without saving them, you cannot view the old values again. Generate a replacement token according to your credential management policy.

### Common Token Errors

| Symptom | Cause | Fix |
|---|---|---|
`401` immediately on upload/status API | Using account password instead of user token | Generate a Central Portal user token |
`401` after migrating from OSSRH | Using an OSSRH token for the Central Publisher API | Generate a Portal token and replace credentials in the build |
`401` even with a newly created token | Copied wrong username/password or extra characters included | Re-copy both fields from the new token, check for whitespace/newlines |
`401` only appears on CI | Secret not injected into job, wrong environment, or secret scope | Check protected environment, variable names, and job permissions |
`401` after some time | Token expired, revoked, or account had a security change | Create a new token and update all places where it is used |
`401` on API while Maven plugin works | Manually constructed header has wrong format or token was double-encoded | Check how the Bearer header is constructed; plugins usually take raw username/password |

### Publisher API Authorization Format

For a Portal user token consisting of:

- `token_username`
- `token_password`

The API requires joining both values with `:` and then Base64-encoding the entire string. The header format is:

```text
Authorization: Bearer BASE64(token_username:token_password)
```

Do not Base64-encode each field separately. Do not use `Basic` instead of `Bearer`. Do not send raw token username/password in the header as plain text.

Bash example, using two environment variables supplied by a secret store:

```sh
AUTH_B64="$(printf '%s' "$CENTRAL_TOKEN_USERNAME:$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"

curl --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $AUTH_B64" \
  --write-out "\nHTTP %{http_code}\n" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$OWN_DEPLOYMENT_ID"

unset AUTH_B64
```

`OWN_DEPLOYMENT_ID` must be a deployment belonging to the account/organization being checked. The status endpoint lets you test credentials against an existing deployment without creating a test upload. Do not enable verbose/debug flags that might print authentication headers into logs.

PowerShell example:

```powershell
$pair = '{0}:{1}' -f $env:CENTRAL_TOKEN_USERNAME, $env:CENTRAL_TOKEN_PASSWORD
$authB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($pair))
curl.exe --silent --show-error --request POST --header "Authorization: Bearer $authB64" --write-out "HTTP %{http_code}" "https://central.sonatype.com/api/v1/publisher/status?id=$env:OWN_DEPLOYMENT_ID"
Remove-Variable pair, authB64
```

Only use securely supplied environment variables; do not replace them with literal token values in scripts. If the status endpoint returns `401`, check the token and header first. If authentication appears valid but the deployment is outside the account scope, check permissions and the response body instead of creating a new deployment to test.

## 4. Checking Maven Configuration

The Central Publishing Maven Plugin reads credentials from Maven `settings.xml`. The server ID must match `publishingServerId` in the plugin exactly.

Example in `pom.xml`:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
```

Example in `settings.xml`:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>TOKEN_USERNAME</username>
            <password>TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

`TOKEN_USERNAME` and `TOKEN_PASSWORD` are placeholders; replace them with the values obtained from the Central Portal token. The plugin accepts username/password separately and does not require the publisher to Base64-encode them into a single string in `settings.xml`.

Check step by step:

1. Is Maven reading the right `settings.xml` file? CI may use `-s /path/to/settings.xml`.
2. Is `publishingServerId` exactly equal to `<server><id>`?
3. Did the job pass the right token username/password into the generated settings file in the workspace?
4. Is the secret missing because the job ran from a fork, an unprotected branch, or an unauthorized environment?
5. Is another profile/settings overriding the server or mirror?
6. Is the POM calling the right plugin/endpoint for Central Portal instead of a legacy OSSRH configuration?

Do not run `mvn -X` on public CI without verifying that logs will not leak headers or credentials. If debugging is needed, use redacted logs and restrict access.

### Maven Returns 401 Even Though the Token Is Correct

Try running with an explicitly specified settings file:

```sh
mvn --settings ./ci/settings.xml --batch-mode help:effective-settings
```

Only run this in a log-protected environment and inspect output before saving/sharing; do not share the effective settings file if it contains credentials. You can inspect server IDs in the generated file without printing passwords.

## 5. Checking Gradle and CI/CD Configuration

With Gradle, property names depend on the publishing plugin in use. General principles:

- Username/password must come from a Portal user token.
- Properties must be referenced in the right publishing repository.
- Secrets must be available in the publish job but must not be printed to logs.
- The plugin/endpoint must be compatible with Central Portal or the compatibility service being used.

Example Maven repository with credentials from Gradle properties:

```kotlin
publishing {
    repositories {
        maven {
            name = "central"
            url = uri(providers.gradleProperty("centralPublishingUrl").get())
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
```

This is a credential skeleton for a plugin-supported Maven repository. `maven-publish` does not implement the entire Central Publisher API on its own. When publishing via Central Portal, use a Sonatype-supported Gradle plugin/compatibility flow and follow that tool's endpoint configuration; the `centralPublishingUrl` property only illustrates separating the URL out of the build script.

In `gradle.properties` or CI secret mapping, avoid committing credentials:

```properties
centralTokenUsername=TOKEN_USERNAME
centralTokenPassword=TOKEN_PASSWORD
```

These values are placeholders. In CI, you can map secrets into Gradle project properties via Gradle's environment mechanism; verify the exact property names your build script reads.

### Common CI Issues

| Situation | What to check |
|---|---|
Local publish succeeds, CI returns 401 | Secret scope, protected branch/tag, environment approval, variable names |
Only one job/module returns 401 | That job does not receive the secret or uses a different repository/server ID |
After rotating the token, CI still returns 401 | Some environments/runners still hold the old token; update all secret scopes and restart runners if needed |
Fork pull request has no token | Normal security behavior; do not expose secrets to untrusted code |
Token leaked in logs | Revoke the token in the Portal, do not merely delete logs or secret variables |

Do not add `echo $TOKEN`, `set`, `env`, `printenv`, or HTTP header debugging commands to the pipeline to verify credentials.

## 6. Handling 403: Checking Organization and Namespace Permissions

When the token is accepted but the account lacks permission to publish to the groupId, the Portal may reject the request. A namespace on Maven Central is a permission management boundary; it must be verified and the account must be granted appropriate permissions.

### Namespace Is a Prefix of groupId

Examples:

| Granted namespace | GroupId | Prefix publish permission |
|---|---|---|
`com.example` | `com.example` | Yes |
`com.example` | `com.example.tools` | Yes |
`com.example.tools` | `com.example.tools.client` | Yes |
`com.example.tools` | `com.example` | No |
`com.example.tools` | `com.example.platform` | No |
`com.example` | `org.example` | No |

The namespace `com.example.tools` does not allow publishing to the parent namespace `com.example` or sibling `com.example.platform`. Permission on a parent namespace can cover child namespaces following the prefix structure.

Check the groupId in the actual POM:

```xml
<groupId>com.example.tools</groupId>
<artifactId>date-utils</artifactId>
<version>1.2.0</version>
```

Compare the resolved `groupId` in the effective POM against the namespace displayed in the Portal. Do not check only the artifact name or repository name.

### Checking Whether the Namespace Is Verified

Before publishing:

1. Open Central Portal → Namespaces.
2. Find the namespace corresponding to the groupId prefix.
3. Confirm the namespace status is verified/claimed.
4. Confirm the namespace belongs to the right organization.
5. If the namespace is unverified, complete the DNS or source repository ownership verification process according to the namespace type.
6. If the namespace belongs to another account/organization or appears in OSSRH, verify the right publisher account and service; contact Central Support when needed.

A namespace is not an arbitrary string in the POM. It is a publishing permission boundary and proof of association between the publisher and a domain or source repository.

### Checking Organization Roles

Central Portal Organization Management has two main roles:

| Role | Publishing-related permissions |
|---|---|
Admin | Manages the organization, members, and namespaces; has access to the organization's namespaces |
Member | Can publish to namespaces to which an Admin has granted permission |

A Member who is in the organization but has not been granted a specific namespace still cannot publish to that namespace. An Admin needs to open Organization → Namespaces → Edit Members or Members → Edit Namespace Permissions to grant access.

Check further:

- Has the invitation been accepted? A pending invitation does not mean the user is an active member.
- Has the invitation expired? Portal invitations have an acceptance window; an Admin must resend if expired.
- Is the member suspended? A suspended member cannot access the organization or publish to namespaces.
- Is the logged-in user using the right identity provider/account? Two Google/GitHub accounts can use the same email yet still be two different identities.
- Is the namespace inside the organization that the token/account is accessing?

If a user cannot see the organization or the Organizations tab, the account may not yet have Organization Management access; contact Central Support instead of creating a duplicate organization.

## 7. Distinguishing Portal Tokens from OSSRH Tokens and Legacy Namespaces

Some projects published via OSSRH before migrating to Central Publisher Portal. Sharing the same login account does not mean tokens from the two services are interchangeable.

| Service | Required token |
|---|---|
Central Publisher Portal API | Central Portal user token |
Central Portal OSSRH Staging API compatibility service | Central Portal user token |
Unmigrated legacy OSSRH server | Credentials/tokens per legacy OSSRH service and corresponding namespace configuration |

For namespaces already migrated to the Portal, using an OSSRH token on the Portal API/compatibility service causes `401`. Generate a Portal user token and update your publishing plugin according to the new guide.

If the namespace still belongs to the OSSRH workflow:

1. Check whether the namespace appears under Central Portal Namespaces or OSSRH Namespaces.
2. Identify the URL that the plugin is calling.
3. Do not change endpoints or tokens independently before the namespace is migrated.
4. Consult the documentation for the exact service and contact Central Support if you want to switch workflows.

Sonatype does not allow the same namespace to operate simultaneously under both the Portal and legacy OSSRH flows. If registering a new namespace fails because the namespace is already managed in OSSRH, resolve migration/ownership instead of trying to create a duplicate namespace.

## 8. Cases Where 403 Is Not a Token Error

### Release GAV Already Exists

Maven Central does not allow modifying, deleting, or overwriting an already published component. If a pipeline tries to publish the same GAV/version with new content, the repository may return error 403 or a repository write policy/immutable component message.

Check:

- Does the GAV already exist on Central?
- Does the release tag point to an old version by mistake?
- Did the pipeline retry the same version after the first run already published?
- Do JAR/POM/sources/Javadoc share the same version and classifiers?

If the release is already public, create a new version according to your versioning policy. Do not try to rotate tokens or request higher permissions to overwrite it.

### 403 When Downloading Artifacts from Maven Central

If the error comes from `repo.maven.apache.org` or `repo1.maven.org`, this may be traffic blocking due to excessive/automated consumption, scraping, catalog enumeration, systematic mirroring, or behavior flagged as evading abuse detection.

Distinguish:

- `429 Too Many Requests`: temporary rate-limit signal; reduce request rate and use exponential backoff.
- `403 Forbidden`: may be an enforcement/policy block; do not continue aggressive retries or rotate IPs/proxies to evade the block.

If you encounter a download `403`, identify the egress IP/range seen by Maven Central (NAT gateway, corporate proxy, VPN, CI runner, or repository manager). When contacting Central Support, provide the IP/range, full response, endpoint, traffic type, repository manager, and recent infrastructure changes.

A download 403 is not resolved by creating a new Portal user token.

## 9. Case-by-Case Resolution Matrix

| Symptom | Primary cause | Resolution steps |
|---|---|---|
Publisher API returns 401 | Wrong/missing/expired/revoked Portal token | Generate new token, verify Bearer header and secret injection |
Portal API returns 401 after migration | Using OSSRH token | Replace with Central Portal user token |
Maven plugin returns 401 | Wrong server ID or token in settings | Match `publishingServerId` with `<server><id>` and check CI settings file |
Gradle returns 401 | Property not injected or credentials block reads wrong name | Check property mapping without printing secrets |
Portal API returns 403 | Account lacks namespace permission | Check organization membership, namespace grant, and member status |
GroupId does not match namespace | Publishing under wrong prefix or unverified namespace | Fix GAV to a valid namespace or complete namespace claim |
403 when republishing same version | GAV is already public; repository is immutable | Release a new version |
403 on Maven download host | Abuse/policy block or blocked egress IP | Collect egress IP, reduce requests, contact Support |
403 only in one organization | User not active, suspended, or wrong identity | Check Member status, invitation, and login account |

## 10. Checklist Before Opening a Support Ticket

Prepare sufficient data so Support can identify the error layer:

- [ ] Full host and API path.
- [ ] HTTP method and status code.
- [ ] Redacted response body.
- [ ] UTC timestamp and request/correlation ID.
- [ ] Full GAV (`groupId:artifactId:version`).
- [ ] Namespace and verified/claimed status.
- [ ] Organization and publisher role (Admin/Member).
- [ ] Service name in use: Portal, Portal compatibility API, or legacy OSSRH.
- [ ] Credential type in use: Portal user token or OSSRH credential (do not send values).
- [ ] Tool/plugin version and how settings/secrets are loaded.
- [ ] If download 403: egress IP/range and traffic type.
- [ ] If immutable release: existing deployment/GAV and prior publish logs.

Contact `central-support@sonatype.com` when namespace/organization ownership is unclear, permissions cannot be restored, or the response cannot be explained after checking. Central Support never asks for your username/password, publishing token, PGP private key, or secrets. Do not send them in tickets.

## 11. Self-Check Exercises

**Exercise 1.** The Portal Publisher API returns `401`, while the same account logs into the web UI normally. What should you check?

**Answer:** The API requires a Central Portal user token, not your login password. Check the token username/password, the `Bearer` header with Base64 of `username:password`, expiration/revocation, and secret injection.

**Exercise 2.** A Member belongs to an organization, yet publishing `com.acme.platform:lib:1.0.0` returns `403`. What might an Admin need to do?

**Answer:** Check whether the Member is active and has been granted permission to the `com.acme.platform` namespace. Organization membership does not automatically grant a Member access to all namespaces.

**Exercise 3.** An account is only granted the `com.acme.platform.tools` namespace, but the POM uses groupId `com.acme.platform`. Why is publishing rejected?

**Answer:** The granted namespace is a child namespace; it does not allow publishing upward to the parent namespace. You must use a groupId under the granted prefix or ask an Admin to grant the proper namespace.

**Exercise 4.** A project migrated to the Portal, but CI still uses an OSSRH token. What error code typically occurs?

**Answer:** The Portal compatibility API requires a Portal user token; using an OSSRH token results in `401`. Generate a Portal token and update the credentials in CI.

**Exercise 5.** Consumers downloading dependencies from `repo.maven.apache.org` receive `403`. Should you replace the Portal token?

**Answer:** No. This is a download endpoint. Check the response body, egress IP, request volume, and policy; `403` may be an abuse block rather than a publisher token error.

**Exercise 6.** Republishing the same GAV already on Central returns `403`. Should you request Admin permissions to overwrite it?

**Answer:** No. Public releases are immutable. Check the version and publish a new version; Admin permissions do not allow modifying an already published component.

## 12. Recommended Operational Workflow

1. **Identify the endpoint.** Distinguish Publisher API, OSSRH, and Maven download repositories.
2. **Capture the response.** Save status, body, method, timestamp, and request ID; redact credentials.
3. **If 401, verify the token.** Use the right Central Portal user token, verify Bearer/Base64 and expiration.
4. **Check build configuration.** Match Maven server ID or Gradle properties/secrets with the plugin.
5. **If 403, check permissions.** Confirm account, organization role, member status, and namespace grants.
6. **Verify groupId.** Ensure the GAV falls under a verified namespace and the right service.
7. **Check artifact state.** If the GAV is already public, publish a new version; do not overwrite.
8. **Classify download 403s.** Inspect egress IP and policy; do not rotate IPs or retry aggressively.
9. **Escalate with evidence.** Send redacted information to Central Support; never send credentials.
10. **Verify after fixing.** Use an existing deployment to test the API when appropriate; only publish a real release once token, permissions, and GAV are all confirmed.

## References

- [Sonatype — Publisher API: Authentication and Authorization](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Organization Management and Namespace Permissions](https://central.sonatype.org/publish/publish-portal-organizations/)
- [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/)
- [Sonatype — Namespace and GroupId Relationship](https://central.sonatype.org/faq/namespaces-vs-groupids/)
- [Sonatype — OSSRH Staging API Compatibility Service](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/)
- [Sonatype — 403 when Publishing an Artifact](https://central.sonatype.org/faq/403-error/)
- [Sonatype — 403 when Downloading from Central Repository](https://central.sonatype.org/faq/403-error-central/)
- [Sonatype — Support and Credential Security](https://central.sonatype.org/pages/support/)

Accurate diagnosis starts with the endpoint and response body. `401` usually calls for checking the Portal token/header; `403` requires checking namespace permissions, organization, GAV state, or repository policy. Fixing the right error layer avoids unnecessary credential rotation and prevents accidentally broadening publishing permissions.

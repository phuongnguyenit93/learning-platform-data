# Key leakage: preventing, detecting, and responding to exposed API keys

> **Chapter:** API key  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This lesson focuses on API key leakage as a credential incident: understanding who the key represents, detecting leak points, revoking and rotating safely, investigating unauthorized usage, and reducing recurrence.

## 1. Learning objectives

After this lesson, learners can:

1. Explain why an API key is a credential/bearer secret and how exposing it can let others exercise permissions attached to the key.
2. Recognize common leak surfaces: source code, Git history, frontend bundles, logs, CI/CD, artifacts, tickets, chats, container images, and configs.
3. Distinguish detecting a secret from confirming the key was exploited; assess blast radius by owner, scope, environment, and expiration.
4. Build workflows for containment, revocation, rotation, usage inspection, and service recovery.
5. Design secret scanning, centralized secret management, least privilege, network restrictions, and anomaly monitoring.
6. Handle keys in Java/Spring and CI/CD pipelines without writing secrets to repositories or logs.
7. Test leak detection and response workflows without distributing or using real credentials.

## 2. An API key is a credential, not a harmless config string

An **API key** is a value issued by a provider or system to identify a client, project, service, or workload when calling an API. Depending on design, a key can simultaneously carry access permissions, project identity, quotas, or a specific policy.

Many API keys act as **bearer secrets**: anyone holding a valid value can present it to be accepted by the system. Thus, when a key is leaked, the risk does not depend on whether the holder is the original owner; what matters is whether the key remains valid and what privileges are attached to it.

Some keys only identify a project or serve public data; others can read private data, create resources, send messages, incur costs, or administer systems. Never assume all API keys carry the same sensitivity.

| Attribute | Question to Answer |
|---|---|
| Owner | Which user, team, service account, project, or workload owns the key? |
| Environment | Development, staging, or production? |
| Scope/permission | Can the key read, write, delete, administer, or call which APIs? |
| Audience/service | Which APIs or resources is the key permitted to access? |
| Expiration | Is there an expiration date or rotation cycle? |
| Network restrictions | Are there IP limits, private networks, or mTLS? |
| Quota/billing | How much quota can the key consume or cost can it incur? |
| Revocation path | Who has authority to revoke and how long does revocation take to apply? |

**Key leakage** occurs when a credential crosses outside its intended control boundary: pushed to a public repository, sent mistakenly to unauthorized recipients, written to logs, packaged in a client app, stored in overly permissive artifacts, or stolen via a compromised system.

A leak does not guarantee unauthorized access has already occurred. However, unless you can prove the key stayed within controlled boundaries, treat it as a potentially compromised credential.

## 3. How does key leakage differ from other authentication incidents?

| Incident | Nature | Example |
|---|---|---|
| **Key leakage** | Credential value is disclosed or copied outside the trust boundary | API key appears in a public commit |
| Credential stuffing | Using credentials leaked from another service to attempt logins | Reused username/password pairs |
| Token theft | Stealing an active access token, refresh token, or session token | Token written into request logs |
| Key misuse | Key stays confidential but is used outside intended purpose/privileges | Service uses a production key for testing tasks |
| Key compromise | Unauthorized party gains control over the key or key-management environment | Secret manager or build machine is breached |
| Key expiration | Key expires under normal lifecycle rules | Old credential rejected |

Scenarios can overlap. A leaked API key can be used to mint other tokens, access data, or incur costs; investigations must examine both the original key and downstream credentials issued from it.

## 4. Where API keys commonly leak

### 4.1. Source code and Git

- Keys hardcoded in Java, JavaScript, YAML, JSON, shell scripts, or environment config files.
- Real configs accidentally committed, even in private repositories.
- Keys removed in a newer commit yet remaining in Git history, tags, forks, pull requests, or clones.
- Secrets appearing in test fixtures, sample configs, notebooks, or migration scripts.
- Keys pasted into issues, pull requests, code reviews, or documentation guides.

Deleting a line containing a key from the current file **does not revoke the credential** and does not remove copies in history, forks, caches, or others' clones. If a key may have been exposed, revoke/rotate first; cleaning Git history is supplementary hygiene.

### 4.2. Frontend and user-distributed applications

A secret placed inside a JavaScript bundle, source map, mobile binary, desktop package, or downloadable configuration file can be extracted by users. Minification, obfuscation, Base64, or variable renaming does not make a key secret.

If a service requires a secret key, call that service from a backend. For public API keys designed by the provider for browser use, configure origin/referrer restrictions, allowed APIs, quotas, and appropriate permissions; do not treat a public key as a server-side credential.

### 4.3. Logs, tracing, and telemetry

- `Authorization` headers or query strings containing keys recorded in access logs.
- Exceptions printing entire request/response objects or configurations.
- Distributed tracing, APM, crash reports, and analytics capturing headers.
- Debug logs or commands printing environment variables.
- Audit events saving raw payloads containing credentials.

Do not pass API keys in URL query parameters if the provider supports headers, because URLs easily appear in browser history, proxy logs, analytics, and referrers. Use headers specified by API docs and redact at every logging layer.

### 4.4. CI/CD, build artifacts, and containers

- Secrets passed on command lines and saved into process logs.
- Build scripts printing entire environments or enabling shell tracing.
- Artifacts, test reports, package caches, or Docker layers containing config files with keys.
- Pull requests from forks running workflows permitted to read production secrets.
- Unisolated shared runners leaving workspace data behind after jobs.

CI secrets must be scoped to least-privilege job/repository/environment levels; never allow untrusted pull requests to read production secrets. Prefer workload identity/OIDC federation so runners fetch short-lived credentials instead of static keys where supported.

### 4.5. Humans and support systems

Keys can be sent via email, chat, tickets, screenshots, pastebins, publicly shared docs, or tools unapproved for secrets. Provide clear guidance on sharing configuration via secret managers and how to report accidental disclosure.

## 5. Severity classification

Not every finding has the same impact. Assess at minimum:

| Criterion | Risk Is Higher When |
|---|---|
| Permission scope | Grants write/delete/admin access, reads sensitive data, or issues other credentials |
| Environment | Production or an environment containing real data |
| Accessibility | Public repository, publicly downloadable artifact, widely shared logs |
| Exposure duration | Unknown exposure time, long-lived, or no expiration |
| Usability | Key still active, no IP/scope restrictions, large quota |
| Exploitation signs | Strange requests, new source addresses, usage spikes, unusual resources/charges |
| Downstream reach | Key can mint tokens, create webhooks, accounts, or other keys |
| Revocability | Unclear owner or no rapid revocation workflow |

A key with read access only to public data still needs handling per provider policy, though its impact may be lower than a production admin key. Never rely on a variable name like `PUBLIC_API_KEY` to conclude safety; verify actual permissions and usage locations.

## 6. Detecting key leakage

Effective detection requires multiple layers:

1. **Secret scanning on commit:** scan new changes before merge.
2. **Repository history scanning:** scan commit history, tags, and branches; secrets may sit in old commits.
3. **Organization-wide scanning:** scan managed repositories, snippets, wikis, and code stores.
4. **CI/CD scanning:** inspect source, artifacts, images, and packaged configuration files.
5. **Runtime monitoring:** detect keys used from unusual IPs/ASNs, countries, times, or user agents.
6. **Provider alerts:** ingest alerts when keys appear in public sources or show anomalous usage if supported by the provider.
7. **Human reporting:** provide a reporting channel when someone accidentally pastes a key, without asking the reporter to resend the raw secret.

### How do secret scanners work?

Scanners can match on:

- Provider patterns/prefixes.
- String entropy or shape.
- Sensitive variable names like `API_KEY`, `TOKEN`, `SECRET`.
- Surrounding string context, file paths, and file types.
- Validity checks against providers in authorized environments, if safe and explicitly configured.

Scanners can produce false positives (sample strings, fake fixtures) and false negatives (transformed, encoded, split keys, or new formats). Thus, maintain a triage workflow and never treat a “clean scan” as proof that no keys leaked.

### Upon detection

- Do not copy the secret into tickets/chat to ask others to check.
- Record a safe fingerprint or identifier, provider, owner, repository/path, commit/URL, and detection timestamp.
- Display only a partially masked value, such as the minimal prefix/suffix needed to distinguish.
- Verify whether the key is still active via an authorized console/secret inventory; do not test calling APIs with a suspected leaked key from personal machines.
- Open an incident per internal process and notify the right owner/security team.

## 7. Responding to a leaked key

**Prioritize containment and revocation.** Removing a key from source does not invalidate the old key; do not wait for Git cleanup to finish before revoking.

~~~mermaid
flowchart TD
    A["Detect potentially leaked key"] --> B["Record location, owner, provider, and time"]
    B --> C["Assess scope, environment, and permissions"]
    C --> D["Containment: revoke/disable suspected key"]
    D --> E["Create new key safely if service must continue"]
    E --> F["Update secret manager and workloads"]
    F --> G["Verify operation, quotas, and errors"]
    G --> H["Investigate usage and downstream credentials"]
    H --> I["Clean source, history, logs, and artifacts"]
    I --> J["Increase monitoring, capture lessons, close incident"]
~~~

### Practical handling sequence

1. **Triage:** determine provider, key owner, scope, environment, detection date, exposure location, and public reach. If uncertain whether the key was used, treat it as potentially compromised.
2. **Contain:** revoke/disable the key at the provider or secret manager; if possible, narrow permissions/source access immediately while preparing revocation. For very high-privilege keys, prioritize emergency action per incident procedures.
3. **Rotate:** create a new credential through a trusted admin channel with least-privilege scope, expiration, and restrictions. Never create the new key in the same public file/commit.
4. **Migrate:** update the secret manager or workload identity; deploy in a way that avoids putting the new value into logs, artifacts, or command history.
5. **Verify:** confirm the application uses the new key, valid requests succeed, the old key is rejected, and no workloads still depend on the old key.
6. **Investigate:** review usage before/after exposure, IPs/ASNs, user agents, endpoints, quotas, created/modified/deleted resources, billing, and downstream tokens/credentials.
7. **Clean up:** remediate current source, Git history, artifacts, caches, logs, tickets, and copies per policy. Revocation remains the decisive security step.
8. **Monitor:** watch the new key and related accounts/projects for ongoing abuse or persistence.
9. **Learn:** find the root cause; update secret scanning, CI permissions, developer guidance, and rotation schedules.

Do not delete investigative logs before preserving evidence per policy. Do not share a suspected leaked key more broadly just to prove the incident.

## 8. Zero-downtime key rotation

If the system supports multiple concurrent keys, a transition workflow can be used:

1. Create a new key with equal or narrower scopes and restrictions.
2. Store the new key in the secret manager and grant workload access.
3. Deploy workloads reading the new key; verify health and real requests if possible.
4. Confirm all instances/jobs use the new key.
5. Revoke the old key and verify the provider rejects it.
6. Monitor authentication errors and anomalous usage after cutover.

During an active key-exploitation incident, do not extend the overlap window just for deployment convenience. Revoke the old key immediately per emergency level; if disruption must be reduced, temporarily tighten scopes/network rules or use pre-prepared failover mechanisms.

### Two active keys carry benefits and risks

- Can support zero-downtime rotation if overlap is short and monitored.
- Also expands the number of valid credentials; a leaked old key stays usable during overlap.
- Require explicit owner, expiration date, and status for each key.
- Never keep the new key as an indefinite duplicate of the old key; delete/revoke credentials that fulfilled their purpose.

## 9. Preventing keys from appearing in Git and code reviews

### Development rules

- Never hardcode real keys in source, tests, samples, READMEs, or scripts.
- Use unusable placeholders, such as `REPLACE_WITH_TEST_KEY`, in documentation.
- Add secret scanners to pre-commit or pre-receive hooks and CI; client-side hooks are only a convenience layer because they can be bypassed.
- Protect main branches and require scanners to pass before merge.
- Never commit secrets just to “test temporarily”; use a secret manager or a gitignored local secret file with proper permissions.
- If history is needed for auditing, do not rewrite old commits in ways that destroy incident evidence; handle per repository policy.

### Git history

Removing a key from a file in a new commit does not delete blobs containing the key in older commits. If removal from history is needed:

- Revoke the key first.
- Identify related repositories, branches, tags, forks, mirrors, clones, and caches.
- Coordinate with repository owners to rewrite history per policy, notify users to re-clone/rebase, and avoid re-merging old history.
- Clean up pull requests, artifacts, or mirrors under organizational control; for external copies, assess and contact maintainers per procedure.

History rewriting reduces further spread; **it does not replace revocation**.

## 10. Secrets in CI/CD, containers, and cloud workloads

### CI/CD

- Grant secrets at the environment/job level; never pass them to workflows from untrusted forks or branches.
- Disable shell tracing around commands handling secrets; never print environments or commands containing credentials.
- Use CI secret masking, but do not rely solely on masking: encoded/substring/transformed values may go unmasked.
- Clean secrets from artifacts, test reports, caches, and workspaces after jobs according to runner capabilities.
- Restrict runners, secret access permissions, credential lifetimes, and network egress.
- Prefer OIDC workload identity or federation to issue short-lived per-job tokens instead of long-lived keys when providers support it.

### Containers and cloud

- Never use `ENV` or `ARG` to bake secrets into images; layer history can retain values.
- Never copy real `.env` files into images or build contexts.
- Mount secrets at runtime from secret managers/volumes with minimal file permissions.
- Use workload identity/managed identity where possible so workloads obtain credentials via machine identity.
- Avoid storing secrets in Terraform state, plan output, cloud-init, startup logs, or public metadata; protect state as sensitive data.

## 11. Protecting logs, tracing, and error handling

API keys should not appear in URLs, logs, or exceptions. If a provider requires a specific transport method, apply corresponding redaction at proxies, applications, APM, and tracing.

| Location | Risk | Control |
|---|---|---|
| HTTP `Authorization` header | Access logs or debug middleware record headers | Redact sensitive headers at ingress and app layers |
| Query string | URLs appear in history, referrers, proxy logs | Use headers per provider documentation |
| Exceptions | Printing request configs or objects holding keys | Keep secrets out of exception messages; structured logging |
| APM/tracing | Span attributes capture headers/bodies | Mask fields, disable sensitive payload capture |
| Auditing | Storing raw credentials instead of metadata | Store key ID/fingerprint, owner, action, and outcome |
| Support tickets | Users paste real keys asking for help | Instruct masking keys and reporting via metadata |

Logs should record the **key identifier** or a non-authenticating fingerprint, owner, scope, source, timestamp, and outcome. Never log full secrets for troubleshooting; provider consoles and audit trails are the preferred sources.

## 12. Restricting permissions and reducing blast radius when leaked

No system can guarantee keys will never leak. Designs should assume credentials can be copied and limit damage:

- **Least privilege:** grant only needed endpoints/actions; separate read/write/admin.
- **Environment separation:** dev/staging keys cannot be used in production; never share one key across environments.
- **Per-service keys:** each workload has its own credential so one component can be revoked without affecting all others.
- **Short lifetimes:** prefer short-lived tokens or workload identities when supported; reduce the useful window of stolen credentials.
- **Scope/audience restriction:** restrict APIs, projects, tenants, and resources.
- **Network restrictions:** IP allowlists/private endpoints/mTLS when suitable; this is an added layer, not a substitute for authentication.
- **Quota and budget:** set usage limits, cost alerts, and resource-creation rate limits.
- **Rotation and inventory:** track owner, purpose, `createdAt`, `expiresAt`, `lastUsedAt`, and status.
- **Revocation drills:** rehearse revoking and rotating keys to know real response times.

If a key is used in a system lacking scope or expiration support, consider a backend proxy as a control layer, reduce upstream key privileges, and never issue keys directly to clients.

## 13. Java/Spring: reading secrets from a managed environment

Java applications should not contain API keys in source or committed configurations. The example below illustrates reading a key from runtime config supplied by a secret manager:

~~~java
@ConfigurationProperties(prefix = "vendor.api")
record VendorApiProperties(URI baseUri, String key) {}

@Configuration
class ExternalApiConfiguration {

    @Bean
    ExternalApiClient externalApiClient(VendorApiProperties properties) {
        String apiKey = properties.key();
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalStateException(
                "Vendor API credential is not configured"
            );
        }

        return ExternalApiClient.builder()
            .baseUri(properties.baseUri())
            .apiKey(apiKey)
            .build();
    }
}
~~~

This is a skeleton example; `ExternalApiClient` is defined by the application or SDK. Register configuration properties and supply values at runtime from a secret manager/secret volume or platform workload identity. Never log `apiKey`, and never place it in exceptions, actuator endpoints, debug representations, or metric labels. Secret read permissions must be minimal and paired with rotation mechanisms.

### Never put keys in the frontend

~~~javascript
// Insecure: the value will appear in the browser's bundle or runtime.
const apiKey = "REAL_SERVER_SIDE_API_KEY";
~~~

Browsers should call the application's own backend. The backend authenticates the user, checks authorization, and then calls external APIs using keys kept on the server. If a provider offers a public browser key, use only the designated public key type and configure origin/API/quota restrictions.

### Avoid logging requests containing secrets

~~~java
// Do not log Authorization headers or API keys.
log.info("Calling vendor API: endpoint={}, requestId={}",
    endpointPath, requestId);
~~~

Do not log full URLs if keys could reside in query strings; log normalized paths and request IDs.

## 14. Investigating signs of unauthorized key usage

After revocation or during containment, examine:

- When was the key last used, before and after detection?
- Are there unusual source IPs/ASNs, network regions, user agents, or timestamps?
- Which endpoints were called? Were there list, export, delete, or new resource-creation requests?
- Did usage/quota/billing spike suddenly?
- Were other credentials created, tokens issued, or webhooks modified?
- Were permissions, allowlists, project settings, or billing accounts changed?
- Was the key used across multiple services/hosts outside its inventory?
- Did the secret appear in multiple places, meaning multiple parties might have copied it?

Distinguish **authentication evidence** from **usage evidence**: logs showing successful requests prove the key was accepted, yet do not always reveal who the real actor is; IPs can be proxies/NAT and user agents can be spoofed. Correlate provider audits, application audits, cloud audits, billing, and the incident timeline.

If a key had permission to create new credentials, inspect downstream keys/tokens/service accounts. Revoking the root key does not necessarily revoke credentials created earlier.

## 15. Key leakage test matrix

| Test | Expected Result |
|---|---|
| Commit contains string matching simulated API key pattern | Secret scanner blocks or generates accurate finding |
| Secret deleted only in latest commit yet remains in Git history | History scan still detects it |
| Pull request from untrusted fork | Workflow cannot read production secrets |
| Frontend bundle contains simulated server-side key | CI/build scan detects; build blocked |
| Debug log receives request with `Authorization` header | Header redacted; logs contain no secret |
| Exception returned by SDK contains request config | Error handler does not print key |
| Docker image contains secret config file | Image scan/build policy detects |
| Artifact/test report contains env dump | Scan detects and artifact is blocked from publishing |
| Key marked compromised | Revoke/rotate workflow executes and is audited |
| New key deployed during rotation | Workload operates with new key, no secret in logs |
| Old key after revocation | Provider rejects old key |
| Unusual usage from new source | Alert routed to right owner/security triage |
| Read-only key leaked | Readable data scope determined and key still revoked per policy |
| Secret scanner has false positive | Justified triage/suppression mechanism exists without disabling scanner globally |
| Downstream keys created from root key | Incident review detects and evaluates revoking related credentials |

Use only simulated keys or sandbox environments to test scanners, revocation, and rotation. Never place real production credentials into test cases or test repositories.

## 16. Case analysis

### Case A: key appears in a public repository

A developer accidentally commits a production API key to a config file. An external scanner detects it within minutes; a new commit deletes the line containing the key.

**Analysis:** the key may still reside in Git history and have been copied. Immediately revoke/disable the key per procedure, create a new key with least-privilege scope, update the secret manager/workloads, and investigate provider usage and downstream credentials. Only then clean history, forks, artifacts, and caches within your control.

### Case B: key appears in CI logs

A job enables shell tracing and prints a command containing an API key environment variable. Logs are shared only within the development team, yet have long retention.

**Analysis:** treat logs as a place where the credential left its necessary boundary. Identify who can read logs, retention period, and exports/caches; revoke/rotate if unauthorized access is possible. Disable tracing around secrets, enable redaction, and move to workload identity if supported.

### Case C: key in a mobile app

A mobile app calls a server-side API directly using a key embedded in the binary. The key is extracted from the package and used from many devices.

**Analysis:** obfuscation does not protect secrets in clients. Revoke the key, route sensitive calls through a backend, authenticate users, and enforce permissions on the backend. If the API offers a mobile public key, use only that designated public key type and restrict APIs/quotas; never use it to guard privileged operations.

### Case D: key used after removal from source

The development team deletes the key from the repository, yet provider audits keep recording requests from unfamiliar IPs.

**Analysis:** removing from source does not revoke the key. Revoke the key at the provider, inspect tokens/credentials issued from it, verify legitimate workloads moved to a new key, and continue monitoring.

## 17. Design and operational checklist

Before issuing an API key, verify:

1. Which owner/service does the key belong to, in which environment is it used, and for what purpose?
2. Does the key have the smallest necessary scope, audience, quota, network restrictions, and expiration?
3. Can workload identity or short-lived tokens replace static keys?
4. Is the secret stored in an appropriate secret manager, runtime, or HSM?
5. Could the key appear in source, frontend, logs, traces, artifacts, or build contexts?
6. Does secret scanning run on commits, CI, repository history, and images/artifacts?
7. Who can read secrets, who can revoke, and are these permissions audited?
8. Can rotation execute without downtime or dangerously long overlaps?
9. Are alerts configured for usage, billing, IP/ASN, endpoints, and anomalous behavior?
10. When a key leaks, are the incident owner and revoke/rotate/downstream review procedures clear?
11. After an incident, are Git history, caches, artifacts, logs, and copies remediated?
12. Are revoke/rotation drills conducted periodically using simulated keys?

## 18. Key takeaways

- **An API key is a credential.** If a key can act as a bearer secret, anyone holding its value can exercise its bound permissions until the key is restricted or revoked.
- **Leaks can happen anywhere a secret travels:** Git, frontends, logs, CI/CD, containers, artifacts, tickets, and chats.
- **Deleting a key from source does not invalidate the old key.** Containment/revocation comes first; Git cleanup and artifact cleanup are follow-up steps.
- **Secret scanning needs multiple layers and triage.** Scanners have false positives/negatives; combine repository history scans, CI scans, and runtime/provider monitoring.
- **Rotation requires an owner, transition plan, and revocation verification.** Limit scope, environment, audience, lifetime, and quota to curb damage.
- **Never put server-side keys in browsers/mobile apps or logs.** Use backends, secret managers, and workload identities when appropriate.
- **Investigate downstream credentials too.** The root key may have minted tokens, webhooks, or other keys before revocation.
- **Rehearse incident response with simulated credentials.** Know clearly who revokes, updates workloads, tests the old key, and monitors usage before a real incident happens.

Secure API key management does not stop at placing a string in a secret manager. The entire credential lifecycle must be controlled: issuing minimal permissions, restricting usage locations, detecting boundary crossings, revoking fast, investigating impact, and preventing secrets from reappearing.

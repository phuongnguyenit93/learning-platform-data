# Managing Registry Authentication and Query Rate Limits

Argo CD Image Updater must read registries to find images matching update policies. When using private registries or managing many applications, two problems often appear together: credentials become invalid and query volume exceeds limits.

A sound configuration must answer four questions:

1. Which identity does the updater use to read each image repository?
2. Where do credentials come from, how long are they cached, and how are they renewed?
3. How many requests does each check cycle generate, and which other systems share that quota?
4. When an error occurs, how do you distinguish authentication, authorization, TLS, and throttling?

This lesson uses CRD and registry configurations checked against Argo CD Image Updater `v1.4.1`. For other versions, verify corresponding schemas, flags, and reload mechanisms before applying examples.

## 1. Distinguishing authentication paths

A GitOps system typically involves several independent credentials:

| Using component | Task | Typical credential |
|---|---|---|
| CI | Push new images | Token with publish rights per repository |
| Image Updater | Read tags, manifests, and required metadata | Appropriate registry reader or robot account |
| Argo CD repo-server | Read Git/Helm/OCI sources of Applications | Source credential |
| Image Updater during Git write-back | Write commits or open PRs | Git/SCM credential |
| Kubelet in target cluster | Pull images to run containers | Runtime registry credential or imagePullSecrets |
| Updater controller | Read CRs, Applications, and Secrets per RBAC | Kubernetes ServiceAccount |

Image Updater reading a registry does not prove Pods in the target cluster can pull the image. Argo CD reading Git also does not prove the updater can read registries or write to Git.

With multiple clusters, the updater typically runs in the control plane holding Applications, while workloads run in another cluster. Credentials for the updater must be present where the controller can read them; a Secret existing only in a workload namespace on a target cluster is not automatically copied back to the control plane.

[Kubernetes imagePullSecrets guide](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) covers Pod image pulling. That is a separate runtime path, even though the Docker config format can serve as an updater input when referenced properly.

## 2. Identifying the exact registry before granting credentials

A full image reference has the form:

~~~text
registry.example.com/team/catalog:1.4.1
~~~

In which:

~~~text
registry host: registry.example.com
repository: team/catalog
tag: 1.4.1
~~~

Registry configuration must map the image prefix to the right API endpoint. For example, Docker Hub uses image prefix `docker.io` while its API endpoint typically uses `https://registry-1.docker.io`.

Relevant fields:

| Field | Role |
|---|---|
| `name` | Descriptive name for the registry |
| `prefix` | Prefix used to match images to this configuration |
| `api_url` | Registry API endpoint |
| `credentials` | Default credential source for the registry |
| `credsexpire` | Duration credentials remain cached inside the updater |
| `limit` | Requests-per-second limit for this endpoint in the updater |
| `insecure` | Controls TLS verification |
| `ca_file` or `ca_data` | Custom CA when supported by the version |

For example, the following items must not be mixed up:

~~~text
registry.example.com
registry.example.com:5443
https://registry.example.com
registry.example.com/team/catalog
~~~

A host with a port can be a different endpoint. An image prefix and an API URL also do not share the same syntax. When credentials are valid yet connections fail, check the mapping before generating more tokens.

## 3. Choosing credential scope: per-registry or per-image

### 3.1. Registry-level credentials

Suitable when multiple images in the same registry share an identity permitted to read the required set of repositories.

Example `registries.conf` file:

~~~yaml
registries:
  - name: Team registry
    prefix: registry.example.com
    api_url: https://registry.example.com
    credentials: secret:argocd/registry-reader#credentials
    credsexpire: 30m
    limit: 3
    insecure: false
~~~

Values `3` requests/second and `30m` are illustrative settings for a lab. Choose yours based on actual quotas, load, and credential lifetimes rather than treating them as universal defaults.

The credential reference here is metadata, not the token value itself. Real tokens do not go into the ConfigMap.

### 3.2. Image-level credentials

Suitable when repositories within the same registry have different access rights or need separate renewal mechanisms.

CR fragment:

~~~yaml
spec:
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          commonUpdateSettings:
            updateStrategy: semver
            pullSecret: pullsecret:argocd/catalog-registry-reader
~~~

According to [Image Updater pull secrets documentation](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#specifying-pull-secrets), credentials configured on an image override the registry's default credentials for that image.

This creates an important consideration during token rotation: updating the registry-level Secret will not fix an image that still carries an override pointing to a different Secret.

Before rotating credentials, record the effective source:

~~~text
Application → image → per-image reference if present
                    → registry reference if no override
~~~

Do not just check one Secret named “registry-reader” and conclude every application already uses it.

## 4. Types of credential sources

### 4.1. Docker pull Secret

Reference format:

~~~text
pullsecret:argocd/catalog-registry-reader
~~~

The Secret must hold a valid Docker config, typically type `kubernetes.io/dockerconfigjson` with key `.dockerconfigjson`. The registry entry inside must match the endpoint the client needs to authenticate against.

Do not assume a Docker config containing only `credsStore` or `credHelpers` from a laptop will be resolved by the controller the same way as a local Docker CLI. Prepare authentication data in a format supported by your updater version.

### 4.2. Generic Secret

Reference format:

~~~text
secret:argocd/registry-reader#credentials
~~~

The `credentials` field holds data formatted as:

~~~text
username:password-or-token
~~~

Structural example for reading comprehension:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: registry-reader
  namespace: argocd
type: Opaque
stringData:
  credentials: "<registry-reader-username>:<registry-token>"
~~~

Strings in angle brackets must be replaced with real values through your organization's secret provisioning mechanism. Never commit real values into standard configuration repositories.

The [authentication documentation](https://argocd-image-updater.readthedocs.io/en/stable/basics/authentication/) describes credential formats and supported sources. A valid Git token does not automatically serve as a valid registry token, even when both services share a provider.

### 4.3. Environment variables

Reference format:

~~~text
env:REGISTRY_READER_CREDENTIALS
~~~

An environment variable inside the container holds the credential value in the format required by the updater. Its value can be populated from a Secret via the Pod spec.

However, editing a Secret does not automatically modify the environment of a running process. If the source is an environment variable injected at Pod startup, re-reading that variable name can still return the old value until a new Pod/process starts with the updated config.

Therefore, “reading credentials every cycle” does not mean every source type picks up new values in the same way.

### 4.4. Credential-issuing script

Reference format:

~~~text
ext:/app/auth/registry-token.sh
~~~

The script must exist in the container's filesystem and have execute permissions. The output contract is a single line `username:password` ending with a newline; diagnostic logs must never mix into stdout carrying credentials.

A script handling temporary tokens must:

- Exit with an error if it fails to obtain a token.
- Never return an empty string as a successful result.
- Never enable shell tracing that leaks sensitive data.
- Be mounted or packaged from a trusted source.
- Use a token-issuing identity with appropriate permissions and lifetimes.

The script should not contain a hardcoded long-lived password merely to disguise storage format. For cloud registries, use an appropriate identity mechanism to mint fresh tokens as needed.

## 5. Namespace and RBAC when reading Secrets

There are two layers of conditions:

1. The reference configuration is permitted by the updater.
2. The ServiceAccount has RBAC permission to read the corresponding Secret.

In the per-image model of v1.4.1, `secret:` and `pullsecret:` references must point to the ImageUpdater CR's own namespace. Cross-namespace references are rejected by tool validation itself, not just Kubernetes RBAC. See [image configuration at tag v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/images.md).

Example:

~~~text
ImageUpdater CR: team-a/catalog-updater
Per-image Secret: team-a/registry-reader     → same namespace

ImageUpdater CR: team-a/catalog-updater
Per-image Secret: team-b/registry-reader     → invalid in this model
~~~

Do not work around this by granting a ClusterRole to read all Secrets. Broader permissions do not turn a reference rejected by the updater's own guard into a valid design.

With global registry configs managed by a platform team, separately assess sharing that identity and its Secret source. Do not treat global default credentials as automatically providing per-team isolation.

### 5.1. Checking permissions without printing tokens

Example for environments permitting impersonation:

~~~bash
UPDATER_SA="argocd-image-updater-controller"

kubectl auth can-i get secret/registry-reader \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$UPDATER_SA"
~~~

Adjust names and namespaces to match your actual installation. Whoever runs the command also needs appropriate impersonation permissions.

To inspect the type without printing data:

~~~bash
kubectl -n argocd get secret registry-reader \
  -o jsonpath='{.type}{"\n"}'
~~~

Check key existence with status-only output:

~~~bash
kubectl -n argocd get secret registry-reader \
  -o go-template='{{if index .data "credentials"}}credentials key present{{else}}credentials key missing or empty{{end}}{{"\n"}}'
~~~

Never run commands that dump full Secrets into CI logs or paste base64 Secret contents for diagnostics. Base64 encoding does not make tokens safe public data.

## 6. Credential cache and token lifetime are two separate clocks

`credsexpire` is how long the updater keeps credentials before re-reading the source. It does not renew tokens at the registry and does not revoke old tokens.

~~~text
Credential source
  → updater reads/fetches token
  → caches credential inside updater
  → uses credential to access registry

Registry or identity provider
  → decides whether the token is still valid
~~~

The two clocks can drift out of sync. If a token expires after one hour while the updater caches that value for several hours, later check cycles can continue using an invalid token.

Per [registry documentation in the reference version](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/registries.md), registry-level credentials are cached; when expiry is unconfigured, values can be kept until process restart. Per-image credentials are read from their source across check cycles rather than sharing the endpoint's default cache mechanism.

### 6.1. Choosing credsexpire with safety margin

A design calculation:

~~~text
cache duration
  < actual remaining token lifetime
    - buffer for token issuance, queueing, and clock skew
~~~

For example, a token with a nominal 12-hour lifetime does not mean you should wait a full 12 hours before re-reading. The token may have been minted before the updater received it, or the Secret source may not yet have been refreshed by the issuer.

Amazon ECR is a concrete example: [AWS documentation](https://docs.aws.amazon.com/AmazonECR/latest/userguide/registry_auth.html) notes authorization tokens last 12 hours and their scope is tied to the IAM principal requesting them. Refresh design must account for IAM rights and re-issuance, not just setting a duration.

### 6.2. Re-reading a stale source does not create a new token

If the Secret still holds an expired token, `credsexpire: 5m` only makes the updater re-read that same stale token more often.

The source must be refreshed via a deterministic mechanism:

- The Secret is updated by a token-issuing system before expiry.
- A script calls the identity system to fetch a fresh token.
- A workload identity mechanism integrated per registry and version capabilities.

Dropping cache duration to a few seconds will not fix a broken token-issuance pipeline, yet it can add load to the Kubernetes API or identity provider.

### 6.3. Example helper for ECR

An illustrative helper, only for environments that already have AWS CLI and a properly authorized identity:

~~~sh
#!/bin/sh
set -eu

token="$(aws ecr get-login-password --region "$AWS_REGION")"

if [ -z "$token" ]; then
  echo "Registry token acquisition returned an empty value" >&2
  exit 1
fi

printf 'AWS:%s\n' "$token"
~~~

The script's stdout is secret material intended for the consumer; never run the script in a job that prints full stdout to logs.

In registry configuration, you can reference the helper:

~~~yaml
registries:
  - name: ECR lab
    prefix: 123456789012.dkr.ecr.ap-southeast-1.amazonaws.com
    api_url: https://123456789012.dkr.ecr.ap-southeast-1.amazonaws.com
    credentials: ext:/app/auth/registry-token.sh
    credsexpire: 10h
    limit: 3
    insecure: false
~~~

Account ID and region are illustrative values. `10h` is also an illustrative choice that must be verified against real token lifetimes and environment policy. The helper only solves credential issuance; it does not automatically grant read rights to every image repository.

### 6.4. Token-issuance load must also be counted

Placing a script at the per-image level can cause it to run many times across checked images. Placing it at the registry level with appropriate caching can reduce token-minting work, if a shared identity fits your design.

Do not trade away permission isolation across teams merely to cut identity provider calls. Pick the identity scope first, then optimize caching within that scope.

## 7. Configuring registries and confirming the process picked it up

In the reference installation, registry configuration typically lives in a ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-image-updater-config
  namespace: argocd
data:
  registries.conf: |
    registries:
      - name: Team registry
        prefix: registry.example.com
        api_url: https://registry.example.com
        credentials: secret:argocd/registry-reader#credentials
        credsexpire: 30m
        limit: 3
        insecure: false
~~~

Update the ConfigMap via your infrastructure management source. Do not apply a stripped-down manifest that wipes other keys managed by the chart or GitOps.

Verify:

- Has the container actually mounted the right ConfigMap/key?
- Do flags point to the right `registries.conf` path?
- Has the process reloaded or restarted as required by your release?
- Do logs confirm the configuration loaded properly?
- Does the image's registry prefix match this endpoint?

[Current registry documentation](https://argocd-image-updater.readthedocs.io/en/stable/configuration/registries/) notes that changing registry configuration requires a Pod restart to take effect under the described mechanism. Do not assume a changed ConfigMap file means every client is already using the new settings.

Differences among three types of changes:

| Change | What must be verified |
|---|---|
| Editing credential value in Secret | Cache mechanism and next value re-read |
| Editing registry configuration | Process configuration reload behavior |
| Editing Secret injected as env var | Whether a new Pod/process received the new environment |

## 8. TLS protects credentials in transit

If a registry uses an internal CA, configure proper trust instead of disabling certificate verification to bypass authentication errors.

Illustrative fragment for supporting versions:

~~~yaml
registries:
  - name: Private registry with internal CA
    prefix: registry.example.com
    api_url: https://registry.example.com
    credentials: secret:argocd/registry-reader#credentials
    ca_file: /app/certs/registry-ca.pem
    insecure: false
    credsexpire: 30m
    limit: 3
~~~

The CA file must actually be mounted into the container at that path. Also verify certificate hostnames and expiration dates.

Do not switch `insecure: true` to mask errors such as:

~~~text
certificate signed by unknown authority
certificate has expired
certificate is valid for a different hostname
~~~

They have distinct root causes. A valid token cannot fix a TLS error; a successful TLS handshake also does not prove the token has permission to read the repository.

If using a proxy or registry mirror, evaluate which endpoint actually receives credentials and which endpoint enforces quotas. Do not assume every proxy forwards credentials automatically or every mirror shares the same auth mechanism as the upstream registry.

## 9. Per-second request limit differs from provider quota

There are at least several distinct budget types:

| Type | Example meaning |
|---|---|
| Request rate | Maximum pace of requests per second or minute |
| Windowed pull quota | Specific operations counted against a time-window budget |
| Identity/IP/org limit | Multiple clients sharing a single quota |
| Identity provider limit | Number of token issuances or auth service calls |

A setting of:

~~~yaml
limit: 3
~~~

does NOT mean:

~~~text
only check three images per cycle
or
only pull three times per day
~~~

It throttles requests for that endpoint inside the updater. A single image or tag can trigger multiple requests: paginated tag listing, fetching manifests, reading metadata, and handling authentication.

Thus, lowering `limit` smooths out request bursts while keeping roughly the same total work over a longer interval. To reduce quota consumption, you usually must cut the number of checked images/tags, polling frequency, or strategy cost.

### 9.1. Declare an explicit positive limit

In examples, always set `limit` to a positive integer. Do not use `0` as a way to “stop calling the registry”.

In [v1.4.1 endpoint code](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/registry-scanner/pkg/registry/endpoints.go), a non-positive value in the endpoint constructor path is treated as unlimited under that mechanism. Default paths and explicit configs must be distinguished.

Therefore, when you need to pause checks on a set of images, use scope controls or controller controls supported by your version. Do not turn an intended limit of 0 into unthrottled traffic.

### 9.2. A single process's limit is not a distributed quota

The limiter is created per endpoint within the running client. Never assume two updater instances, two environments, or multiple independent tools share a distributed counter.

If three independent clients each set `limit: 3`, combined load can exceed three requests/second. Leader election or ownership sharding also affects how many instances actively run; measure actual traffic rather than simply multiplying Pod count by limit.

Include CI, runtime nodes, developers, and other bots if the registry/provider accounts quotas by shared account or egress IP.

## 10. Estimating load before shortening the interval

A simple model for one check cycle:

~~~text
Q ≈ paginated tag listing requests
   + candidate manifest/metadata requests
   + auth-related and auxiliary requests
   + retry-induced requests
~~~

Given a target cycle `T` seconds:

~~~text
expected average request rate ≈ Q / T
~~~

This is a design estimate. Caching, unique repository count, strategy, platforms, version, and registry responses can all shift actual figures.

### 10.1. Hypothetical budget example

Suppose lab measurements show about 600 requests per cycle and the team wants to check every 300 seconds.

~~~text
600 / 300 = 2 requests/second on average
~~~

If the endpoint has `limit: 3`, headroom is still needed for bursts, retries, and other clients. Dropping the limit to 1 means those 600 requests alone take roughly 600 seconds at that pace, before counting latency and other work.

This can increase detection latency. Do not conclude the updater “missed a version” merely because a cycle hasn't finished within your hoped-for interval.

### 10.2. Interval and concurrency are two different knobs

Check interval determines how often re-scanning is requested. Concurrency determines how many tasks can run simultaneously; the limiter throttles requests at the endpoint.

Adding workers does not increase provider quota. Shortening the interval does not make the registry respond faster. When a bottleneck is already saturated, either change can raise queuing, retries, or resource pressure.

The [run command reference](https://argocd-image-updater.readthedocs.io/en/stable/install/cmd/run/) describes `--interval` and related flags. Check precedence among CLI flags, environment variables, and release defaults to know the actual interval in use.

## 11. Strategy and tag policy affect request counts

A strategy selecting via semver has different metadata needs from one selecting by build time. With `newest-build`, the client may need to fetch metadata for many candidates to determine ordering.

The [update strategies documentation](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/) notes that reading manifests for build-based strategies can consume pull quota on providers like Docker Hub.

Measures to consider:

- Select only the Applications and images that genuinely need management.
- Use constraints or tag filters reflecting the permitted scope.
- Maintain a clean release convention for unambiguous selection.
- Evaluate actual tag counts and pagination depth.
- Pick strategies based on business need rather than unbounded “latest”.
- Avoid multiple independent updaters scanning and writing the same application set.
- Consider an organizationally operated registry mirror or caching layer when properly run.

Tag filters can reduce the number of candidates needing deep inspection, yet do not guarantee eliminating every tag-list call. Measure real requests to know the actual effect.

Do not declare tags returned by a registry to be chronologically sorted unless the registry guarantees that order. An optimization assuming wrong ordering can select the wrong image even while reducing request counts.

## 12. Docker Hub: distinguishing pull limits from abuse limits

Not all `429` errors on Docker Hub share the same cause.

[Docker Hub usage documentation](https://docs.docker.com/docker-hub/usage/) distinguishes abuse rate limits from pull rate limits. Abuse limits can relate to total requests per IP/subnet; pull limits follow separate accounting rules by access type and account tier.

This implies:

- Authentication can change how pull quotas are accounted per provider policy.
- Authentication does not automatically eliminate all abuse limits.
- Multiple systems sharing NAT egress can impact the same budget.
- The updater's request limit governs only part of total traffic.

Do not hardcode a static quota number copied from an old guide. When planning capacity, read current policies for your active plan and identity.

Per [Docker Hub troubleshooting guidance](https://docs.docker.com/docker-hub/troubleshoot/), inspect full error payloads to distinguish throttling types, fix pipelines generating repeated requests, and apply proper backoff.

The solution is reducing and coordinating load, using proper identities and budgets, or adjusting architecture. Spinning up a rapid retry loop will not restore an exhausted quota.

## 13. Handling 401, 403, and 429 by root cause

| Signal | What to inspect | What NOT to assume |
|---|---|---|
| DNS/timeout errors | Network, proxy, egress, endpoint | Invalid token |
| TLS errors | CA, hostname, cert expiration | Wrong registry permissions |
| Final 401 after auth flow | Credentials, expiry, challenge/token exchange | Every 401 is an incident |
| 403 | Scope, repository permissions, provider policy | Simply needs a retry |
| 404 | Repository/tag name and how provider represents access denial | Image definitely does not exist |
| 429 | Quota/rate limits and shared clients | Rotating password will fix it |
| 5xx | Registry, gateway, or upstream dependency | Application manifest is broken |

### 13.1. An initial 401 can be part of a normal handshake

The Docker Registry API can require clients to perform a challenge/token flow. A 401 response during the discovery step does not prove credentials are broken if the client subsequently completes authentication.

Observe the final outcome of the operation and the full request sequence. Conversely, a loop repeatedly ending in 401 or denied should not be masked with infinite retries.

### 13.2. Retries are bounded and version-dependent

In the [v1.4.1 registry client](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/registry-scanner/pkg/registry/client.go), one path retries certain GET/HEAD requests on 429 with bounded attempt counts and a cap on `Retry-After` wait duration.

That is not a promise that the tool will wait out multi-hour quotas or retry forever. Other releases may behave differently. When quotas cannot recover within a short cycle, reduce load or wait according to provider rules.

If you have external operational scripts or check jobs, never wrap them in unbounded retry loops. They can amplify traffic precisely when the registry is asking clients to back off.

### 13.3. Separating credential errors from “no candidates”

Failing to read a tag list differs from reading a valid tag list that has no matching version. Reports should clearly state:

~~~text
registry_access: FAIL
candidate_selection: NOT_COMPLETED
~~~

instead of:

~~~text
no new image
~~~

Without separating them, an expired token can be misread as the system already running the latest version.

## 14. Rotating credentials with proof the new value is in use

A verifiable procedure includes:

1. Identify all effective credential sources, including per-image overrides.
2. Create a new credential with required read permissions.
3. Test the new credential against a lab or authorized target repository.
4. Update the Secret or token-issuing source.
5. Perform reload, restart, or wait for cache refresh per the chosen mechanism.
6. Observe a fresh successful query using the new identity/credential.
7. Revoke the old credential once transition criteria are met.
8. Monitor for post-revocation errors and retain a rotation record.

Do not rely solely on the timestamp when the Secret changed to conclude the updater switched credentials. A process holding a cache or another override may still be using the old value.

Evidence can include registry-side audit logs, token-issuer logs, and a fresh query tied to the right credential source version. Never store real tokens in the record.

Example record:

~~~text
registry: registry.example.com
source: secret:argocd/registry-reader#credentials
change_id: registry-rotation-42
source_updated_at: <timestamp>
consumer_refresh_method: <cache refresh or rollout>
fresh_query_result: <success/failure>
old_credential_revoked_at: <timestamp if executed>
observed_errors_after_rotation: <outcome>
~~~

With providers using intermediate bearer tokens or revocation propagation delays, check provider mechanics when defining what “old credential invalidated” means. Do not conclude from one still-working stale connection that the Secret failed to update.

If rotation breaks, pinpoint the failing step: token issuance, Secret read, reload, network, or scope. Recover per a concrete plan; do not mint dozens of new tokens without knowing which source the consumer reads.

## 15. Practicing registry checks without writing application changes

Image Updater's `test` command tests registry access and image selection. Start with help output from the matching binary:

```bash
argocd-image-updater version
argocd-image-updater test --help
```

Example using the lab's registry configuration file:

```bash
argocd-image-updater test registry.example.com/team/catalog \
  --registries-conf-path ./registries.conf \
  --update-strategy semver \
  --semver-constraint '~1.4.0' \
  --platforms linux/amd64 \
  --rate-limit 3 \
  --loglevel info
```

Substitute real environment image and platform values. Intentionally specify `--rate-limit` in the test command: the [test command reference](https://argocd-image-updater.readthedocs.io/en/stable/install/cmd/test/) provides an option overriding the registry configuration limit. Never assume the test command always honors the file limit if CLI flags or defaults differ.

If the reference is a Kubernetes Secret, running on a workstation requires connectivity and permissions to that cluster. Success on a laptop using a private environment variable does not prove the controller Pod holds the same credential.

The test command needs neither commits nor workload syncs to check registry access. Still, it generates real traffic; run it only against appropriate repositories and frequencies.

### 15.1. Scenarios to test in the lab

| Scenario | Controlled change | Expected observation |
|---|---|---|
| Valid credential | Use valid reader | Reads repository and selects right candidate |
| Missing repository permission | Use lab reader lacking access to that repo | Reports access/scope error, not “no new version” |
| Wrong Secret reference | Point to nonexistent name/key in lab | Credential source error |
| Per-image override | Use a separate reference | Proves override is used |
| Renewed token | Update source per lab procedure | Fresh query uses new source after appropriate refresh |
| Low limit | Pick a lower positive limit | Check duration rises, requests throttled |
| Multiple clients | Observe two authorized clients | Total load is not mistaken for one shared limiter |
| Simulated provider throttling | Use team-controlled test registry/proxy | Classifies 429 and retries within bounds |

Never intentionally exhaust shared registry quotas just to demonstrate the lesson. Use existing logs, a test registry, or a managed simulation environment.

### 15.2. Recording real metrics

A useful table:

~~~text
image/repository:
strategy:
platforms:
credential source reference:
credential cache duration:
client rate limit:
observed requests per check:
check duration:
HTTP error counts:
candidate result:
shared clients/egress:
~~~

Do not fill in request counts assuming “one image equals one request”. Measure the same workload under both cold-cache and warm-cache conditions if you need to understand both states.

## 16. Operational observability and budget tuning

Useful signals can include:

- Most recent successful check per registry or application group.
- Credential read failures, token expiry, or repository permission errors.
- Rate and types of 429 responses.
- Actual requests by endpoint and identity when provided by the registry.
- Check cycle completion duration.
- Number of candidates/tags processed.
- Token-issuance frequency and identity provider errors.
- Limit/interval configuration changes in the same timeframe.

Exact metric names and labels must be verified against your deployment. Never put a guessed metric name on a dashboard and treat empty graphs as a healthy system.

An alert saying “no image updates” usually lacks context: the registry may genuinely have no new releases. An alert saying “no successful registry reads within the agreed window” points much closer to authentication or availability issues, provided that metric is measured accurately.

When hitting 429s, a sensible tuning sequence is:

~~~text
Identify which quota was hit
  → inventory shared clients
  → check retry loops on errors
  → cut unnecessary work
  → set appropriate limit/interval
  → re-measure check latency and error counts
~~~

Do not raise limits and workers merely because the updater scans slowly before knowing whether the registry is the bottleneck. Likewise, do not drop limits so low that image detection targets are silently missed.

## 17. Completion criteria

A configuration meets the lesson's goal when the team can prove:

1. Every image uses the right registry endpoint and effective credential source.
2. Credentials carry least-privilege permissions, sit in the right namespace scope, and are validly read by the controller.
3. Fresh tokens are picked up by the consumer via a verified cache/reload mechanism.
4. `credsexpire` fits the credential source lifetime with safety margin.
5. `limit` is explicitly set to a positive number and not mistaken for a daily or per-image quota.
6. Total load accounts for shared clients and shared identities/IPs.
7. Authentication, permission, TLS, and throttling errors are distinguished from having no candidates.
8. Registry checks are separated from write-back and runtime image pulls.
9. Real metrics exist to balance image detection latency against query budgets.

At that point, authentication and rate limiting become two operational areas you can measure and adjust with evidence. The updater reads the right source under the right identity, while query frequency stays within registry capacity and application delivery requirements.
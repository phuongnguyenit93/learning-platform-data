# Controlling Secrets in Rendered Manifests, Caches, and Diagnostic Output

A repository containing no plaintext credentials can still produce manifests containing real values during rendering. Afterward, that data can enter caches, temporary files, plugin errors, CI logs, or support bundles. Therefore, secret controls must cover the path after source is read, not stop at Git scanning.

In the **DEVOPS_ARGO_CD** module, Argo CD renders desired manifests, reconciles against the cluster, and executes syncs as configured. This lesson focuses on data boundaries at these steps: reducing secret values traversing rendering, understanding redaction scope, and producing diagnostic output containing only necessary details.

Examples use current Argo CD stable documentation together with a local lab using synthetic markers. Markers are not credentials with access privileges. Do not replace markers with real secrets to test filters, do not apply fixtures to a cluster, and do not access Redis directly just to search for secret contents. Commands are hands-on guides for a prepared lab environment.

## 1. Inventory data from source to diagnostic bundle

```mermaid
flowchart LR
    S[Git source, charts, and values] --> R[Helm, Kustomize, or CMP render]
    P[Provider or decryption key] --> R
    R --> M[Generated manifests]
    M --> C[Cache and internal exchange]
    M --> A[Apply to Kubernetes]
    R --> E[stderr, errors, and logs]
    C --> U[API, UI, and support tools]
    E --> L[Log collector and artifacts]
    U --> D[Shared diagnostic bundle]
    L --> D
```

For each block, determine: does it contain real values, who can access it, what copies/backups exist, and how long does it persist? A filter at the end of the pipeline does not erase data that already passed through earlier blocks.

| Data type | Examples | How to handle in diagnostics |
|---|---|---|
| Reference | Secret name, key name, provider path | Keep as needed; metadata still requires classification |
| Credential value | Token, password, private key | Do not include in routine logs/reports |
| Reversible encoding | Base64, URL containing user/password | Still treat as sensitive data |
| Ciphertext | Data encrypted with chosen mechanism | Protect per policy and key domain |
| Minimal technical data | Version, status, error type, object count | Prefer using this to answer diagnostic questions |
| Mixed dumps | Manifests, environment, Secret YAML, workspace archives | Control before saving or sharing |

"Raw" in this lesson means full data at a processing step; "diagnostic output" means data selected to answer a specific question. Naming a file `sanitized.yaml` or `support.zip` does not make it safe to share.

Base64 is a reversible representation, not security encryption. Values in `Secret.data` remain secret even though they do not look like the original password. Similarly, a truncated bearer token or a URL with credentials does not become public data just because it was reformatted.

## 2. Distinguish API redaction from internal rendered manifests

Argo CD has mechanisms to mask known sensitive data on API paths. Security documentation describes redaction for system credentials and Kubernetes Secret values. Do not infer that every secret string in any arbitrary field is recognized. See [Argo CD Security: Sensitive Information](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#sensitive-information).

Current server implementations have specific handling for `core/v1` `Secret` when returning manifests. This is handling on the read-return path after manifests were generated; it does not prove prior generated output carried no values. When exact behavior matters, check your installed release against [GetManifests implementation](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go); do not treat the `master` branch as the contract for older versions.

Separate three cases:

- `Secret.data`/`stringData` can be masked on read paths that recognize the `Secret` kind properly.
- The exact same value inside a `ConfigMap`, annotation, Helm parameter, command, or plugin error may fall outside that masking rule.
- Local client rendering, direct Kubernetes API access, and internal caches are different data paths from the masked UI/API.

Current `argocd app diff` docs state that Kubernetes Secrets are excluded from that diff. Do not use a diff showing no data as evidence that values were never stored. See [app diff command reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

`argocd app manifests` has git/live sources and local modes; inspect each path by version and permissions rather than assuming all share the same redaction contract. See [app manifests command reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

A screen showing asterisks can be a valid, useful feature, yet it is not verification that all caches, log collectors, and operator exports lack real data.

## 3. Reduce values traversing render before adding filters

If the target cluster has an operator/CSI or a separate Secret provisioning flow, Argo CD can render only references or data-fetch requests. There is no need to inject passwords into charts just so workloads learn a Secret/key name.

If a plugin fetches data from a vault or decrypts ciphertext during render, the `repo-server`/CMP environment and recipients of generated manifests become part of the trust boundary. Git may hold only placeholders/ciphertext while plaintext appears after plugin processing.

Argo CD recommends managing secrets at the destination cluster. Documentation also describes the risk of generated manifests containing values in Redis/cache and through `repo-server` when injecting during manifest generation. See [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

| Architectural question | Required evidence |
|---|---|
| Does the app need a rendered Secret? | Workload/operator/CSI delivery contract |
| Who is allowed to fetch/decrypt values? | Identity, provider policy, and key policy |
| Where does post-decryption output go? | Cache, API, temp files, logs, and apply |
| Can provider access be removed from render? | Target-side delivery design and migration plan |
| Where do old copies remain? | Inventoried retention/caches/backups/artifacts |

If currently operating an injection plugin, secure boundaries and outputs first, then plan a migration when appropriate. Do not delete a plugin or switch Secret delivery mid-incident without knowing how workloads will receive credentials.

Do not claim "there are no secrets in Argo CD" based solely on a reference manifest. The control plane can still hold its own administrative credentials or Kubernetes permissions to read runtime Secrets. You must examine effective permissions and data paths for every credential class.

## 4. Treat caches as privileged data

If generated output contains real values, the cache holding that output needs the same data classification. Compression, serialization, or base64 do not create confidentiality. TLS protects transit as configured; it does not erase data at either endpoint or in snapshots.

Coordinated controls needed:

- Allow only necessary components to access Redis/`repo-server`; restrict direct access from workloads or unrelated users.
- Inspect Services, administrative access paths, `port-forward`/`exec` rights, and actually enforced `NetworkPolicy` rules.
- Verify Redis/`repo-server` auth/TLS and client certificate verification appropriate to the installation.
- If persistence, snapshots, backups, or dumps exist, apply matching classification, permissions, and retention.
- Manage render identities/keys and repository write access as inputs capable of influencing generated data.

`NetworkPolicy` requires CNI support/enforcement; the existence of the resource alone does not prove traffic is blocked. Check pod labels, namespaces, and required connections for standalone/HA topologies. See [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Do not copy a deny policy lacking allow-lists and break internal connections Argo CD needs. Tabulate sources/destinations/ports from the actual installation and test both allowed and denied flows within your authorized change scope.

Kubernetes API encryption at rest does not automatically encrypt Redis or plugin files. Each storage layer needs its own configuration. Protecting Secrets in etcd does not replace controlling render caches and cache snapshots.

UI/Argo CD RBAC also does not replace Kubernetes RBAC or network isolation of internal services. A principal blocked from reading an app in the UI who can `exec` into the Pod/cache still has another access path to evaluate.

## 5. Hard refresh, restarts, and TTL are not credential revocation

Hard refresh is useful when you need fresh render/cache results. It does not guarantee secure erasure of old manifests or errors in log collectors, artifacts, backups, and downloaded clients.

CMP errors can be cached in Redis. Documentation notes that restarting `repo-server` does not automatically clear that error cache and that hard refresh is used when developing/debugging CMPs. See [Debugging a CMP](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#debugging-a-cmp).

| Action | Primary purpose | Does not guarantee |
|---|---|---|
| Refresh/hard refresh | Re-evaluate status or render | Exposed credential is invalidated |
| Restart a Pod | Restart process/runtime | Caches/logs/backups elsewhere disappeared |
| Lower TTL | Reduce holding time in that layer | All old copies are revoked immediately |
| Delete an artifact | Handle one specific copy | No downloaded copies or backups remain |
| Rotate/revoke credential | Replace/revoke value usability | Erasure of all historical leaked data |

Pick the action matching the problem being solved. Do not run Redis `FLUSHALL`, delete shared data, or mass-change TTLs to "clean secrets" without an explicit runbook, scope, and impact assessment.

Shortening retention and scoping access have value, yet the stronger guardrail is not generating values in rendered output when the architecture does not need them and not distributing raw copies to routine support channels.

When credential exposure is possible, cache expiration does not replace revoking the value at its issuing system. Copies outside the cache remain usable if that credential has not been replaced or revoked.

## 6. Design plugin logs and errors around the output contract

CMP `generate` must return valid Kubernetes YAML/JSON on stdout. Diagnostic logs must not be mixed into that stream. Moving logs to stderr separates the protocol, but stderr can still reach the UI/logs, so it is not a safe place to print credentials.

CMP docs note that error output is sent to the UI and sensitive data must be avoided. See [CMP configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

A pre-selected log schema can look like:

```json
{
  "event": "manifest_generation_failed",
  "stage": "provider_fetch",
  "errorCode": "ACCESS_DENIED",
  "application": "payments-dev",
  "sourceRevision": "<CONFIG_REVISION>",
  "correlationId": "render-request-0042",
  "durationMs": 250
}
```

This illustrative schema omits response bodies, auth headers, and manifests. App/revision metadata must also be classified per sharing boundary. The correlation ID links to access-restricted records during investigation, not a truncated token variant.

Shell `set -x`, `printenv`/`env`, verbose `curl`, `cat` on decrypted files, `tee` on manifests, logging full command arguments, or archiving workspaces on failure can all create unintended copies. CI masking does not automatically cover every base64 variant, URL encoding, multiline value, or tool-generated response.

Do not swallow errors to avoid printing data. Failed renders must exit nonzero; do not return an empty stream as success. When pruning is enabled, mishandling empty/partial output can cause impacts beyond data leaks. Keep exit codes accurate and errors minimal; raw data stays strictly inside its designed access domain.

Error text and status messages can also contain data returned by external systems. Do not publish a `message` field just because it sits in `status` rather than `Secret.data`. Prefer standardized error codes, stages, and timestamps.

## 7. Local lab with a synthetic marker in Helm output

This lab renders only on the client; it creates no Application and applies no Secret. It uses Bash, Helm, `jq`, and **Mike Farah's yq v4**, since other tools named `yq` have different syntax. Create a dedicated lab directory:

```text
render-boundary-lab/
└── chart/
    ├── Chart.yaml
    ├── values.yaml
    └── templates/
        ├── secret.yaml
        └── configmap.yaml
```

`chart/Chart.yaml`:

```yaml
apiVersion: v2
name: render-boundary-lab
version: 0.1.0
type: application
```

`chart/values.yaml`:

```yaml
syntheticLab: true
includeWrongField: true
labCanary: ARGO_RENDER_LAB_004_CANARY_NOT_A_CREDENTIAL
```

The marker is a public string with no system access privileges. Do not replace it with a real token and commit `values` to test scanners.

`chart/templates/secret.yaml`:

```yaml
{{- if not .Values.syntheticLab }}
{{- fail "syntheticLab must be true for this fixture" }}
{{- end }}
apiVersion: v1
kind: Secret
metadata:
  name: synthetic-render-secret
type: Opaque
data:
  token: {{ .Values.labCanary | b64enc | quote }}
```

`chart/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: synthetic-render-config
data:
  publicMode: render-test
  {{- if .Values.includeWrongField }}
  diagnosticToken: {{ .Values.labCanary | quote }}
  {{- end }}
```

The Secret simulates a value in the right kind of field that still appears in raw output. The ConfigMap intentionally places the same marker in the wrong field to prove a Secret-aware filter alone does not catch all sensitive data.

This fixture is not a template to deploy. Use it only on the lab client; do not point Argo CD at this path or upload the whole directory to a support system. Subsequent sections collect output in a dedicated temp directory and publish only the selected report.

## 8. Collect raw output privately, parse structurally, and emit only a minimal report

At the lab root directory, save the script below as `collect-lab.sh`. The script reads only the synthetic chart from section 7. It calls neither Argo CD, Kubernetes, nor any provider. Raw files and stderr live only in a restricted temp directory cleaned on normal exit via `trap`.

```bash
#!/usr/bin/env bash
set -euo pipefail
set +x
umask 077

for tool in helm yq jq grep base64 tr mktemp; do
  command -v "$tool" >/dev/null
done

variant=${INCLUDE_WRONG_FIELD:-true}
[[ "$variant" == true || "$variant" == false ]]
readonly marker=ARGO_RENDER_LAB_004_CANARY_NOT_A_CREDENTIAL
marker_b64=$(printf '%s' "$marker" | base64 | tr -d '\n')
lab_tmp=$(mktemp -d)
cleanup() {
  rm -rf -- "$lab_tmp"
}
trap cleanup EXIT

if ! helm template render-lab ./chart \
  --set "includeWrongField=$variant" \
  > "$lab_tmp/raw.yaml" 2> "$lab_tmp/render.stderr"; then
  printf '%s\n' 'stage=render result=failed raw_output=withheld' >&2
  exit 10
fi

# Mike Farah yq v4: convert each YAML document to JSON.
if ! yq eval -o=json -I=0 '.' "$lab_tmp/raw.yaml" \
  > "$lab_tmp/objects.json" 2> "$lab_tmp/parse.stderr"; then
  printf '%s\n' 'stage=parse result=failed raw_output=withheld' >&2
  exit 11
fi

# Restrict this exercise to exactly the two known fixture kinds.
if ! jq -s '
  map(select(. != null)) |
  if length != 2 then error("unexpected fixture count")
  elif any(.[]; .apiVersion != "v1") then error("unexpected apiVersion")
  elif ([.[].kind] | sort) != ["ConfigMap", "Secret"]
    then error("unexpected fixture kinds")
  else . end
' "$lab_tmp/objects.json" \
  > "$lab_tmp/normalized.json" 2> "$lab_tmp/validate.stderr"; then
  printf '%s\n' 'stage=validate result=failed raw_output=withheld' >&2
  exit 12
fi

# Demonstration only: this masks known Secret data, keeps ConfigMaps unchanged.
if ! jq '
  map(
    if .apiVersion == "v1" and .kind == "Secret" then
      {
        apiVersion: .apiVersion,
        kind: .kind,
        metadata: {name: .metadata.name},
        type: .type,
        data: ((.data // {}) | with_entries(.value = "<redacted>"))
      }
    else . end
  )
' "$lab_tmp/normalized.json" \
  > "$lab_tmp/secret-only-redacted.json" \
  2> "$lab_tmp/filter.stderr"; then
  printf '%s\n' 'stage=filter result=failed raw_output=withheld' >&2
  exit 13
fi

candidate_result=not_detected
if grep -Fq -- "$marker" "$lab_tmp/secret-only-redacted.json" ||
   grep -Fq -- "$marker_b64" "$lab_tmp/secret-only-redacted.json"; then
  candidate_result=blocked
fi
printf 'secret_only_candidate_canary=%s\n' "$candidate_result"

# Build a new report, rather than sharing the filtered object dump.
if ! jq '
  {
    reportSchema: 1,
    resourceCount: length,
    kinds: (map(.kind) | unique | sort),
    secretObjectCount:
      (map(select(.apiVersion == "v1" and .kind == "Secret")) | length)
  }
' "$lab_tmp/normalized.json" \
  > "$lab_tmp/report.json" 2> "$lab_tmp/report.stderr"; then
  printf '%s\n' 'stage=report result=failed raw_output=withheld' >&2
  exit 14
fi

if grep -Fq -- "$marker" "$lab_tmp/report.json" ||
   grep -Fq -- "$marker_b64" "$lab_tmp/report.json"; then
  printf '%s\n' 'stage=report result=blocked' >&2
  exit 15
fi

cat "$lab_tmp/report.json"
if [[ "$candidate_result" == blocked ]]; then
  exit 20
fi
```

In this script, the public marker variable may appear in `grep` arguments because it is not a credential. Do not copy that argument pattern for real tokens. The temp directory must not be placed inside CI artifact folders or cloud-synced directories.

`yq` reads multiple YAML documents into a JSON stream; `jq` slurps them into an array to validate and build the report. See [yq JSON conversion](https://mikefarah.gitbook.io/yq/usage/convert) and [jq manual](https://jqlang.org/manual/). The parser/validator also has its own stderr because parse errors can quote sensitive input snippets.

The Secret filter in the script is intentionally insufficient for publishing a general object dump. It serves as a test control: Secret data is replaced while ConfigMap stays untouched. Do not apply `secret-only-redacted.json` or use it as desired state; `<redacted>` is not a replacement value to send to a cluster.

The report is built from a new allow-listed set of fields: schema, object count, and object kinds. It contains no data, annotations, names, commands, error text, or specs. This report answers "what kinds/how many objects did render produce," not every question about application correctness.

The cleanup `trap` is local hygiene, not secure erase or proof against copies in swap, snapshots, or other filesystems. In the lab there is only a synthetic marker; with real data, the collection environment must be protected upfront per approved classification and retention.

## 9. Run pass/fail tests and interpret results

Run with the ConfigMap containing the marker. Exit code 20 is the expected result of blocking the candidate, not a render failure:

```bash
set +e
INCLUDE_WRONG_FIELD=true bash ./collect-lab.sh
lab_status=$?
set -e
test "$lab_status" -eq 20
```

Expect `secret_only_candidate_canary=blocked`, along with report `resourceCount=2` and `secretObjectCount=1`. Neither the marker nor its base64 appears in the emitted report. The filtered object dump is never printed, even though it still contains the marker in the ConfigMap.

Next, omit the intentionally wrong ConfigMap field while keeping the Secret containing the marker in raw output:

```bash
INCLUDE_WRONG_FIELD=false bash ./collect-lab.sh
```

Expect exit code 0 and `secret_only_candidate_canary=not_detected`. This result only says the known marker did not appear in the masked candidate; it does not prove raw output contains no values or that the filter catches all secrets. The raw Secret still contains base64 data before masking.

Key takeaways:

| Observation | Valid conclusion | Invalid conclusion |
|---|---|---|
| Marker in raw Secret | Rendering can create copies of values | Values exist only in the Kubernetes API |
| Secret masked yet ConfigMap keeps marker | Kind-based rules have narrow scope | All sensitive fields are masked automatically |
| Report has no marker | Selected fields did not carry the fixture marker | No other secret types exist anywhere in the pipeline |
| Parse/validate errors return nonzero | Pipeline blocks contract-violating reports | Error stderr can be published right away |
| Temp directory cleaned | Local copy per `trap` was handled | Other caches/snapshots/artifacts were also deleted |

You can test extra resource kinds outside the fixture or malformed YAML on a lab copy to verify the pipeline does not fall back to `cat` raw output. Keep only stage/result messages; do not change the script to "if parsing fails, upload the whole file to debug."

Marker tests are regression checks for a defined data path. If you need to check base64, URL encoding, JSON escaping, or multiline values on a real system, define corresponding synthetic fixtures. Do not claim a single `grep` is a general-purpose secret detector.

Also never use real credentials to prove log masking works. A failed masking test with real credentials is already an exposure incident; unprivileged fixtures let you learn and verify behavior without creating that incident.

## 10. Craft diagnostic output for a specific question

Before collecting data, define the question: did the app fail to resolve revision, fail to render, fail to sync, or is the Pod not Ready? Each question needs a different set of fields. Do not start by dumping all Applications/Secrets/Pods/environments.

| Question | Minimal output to consider | Data to add cautiously |
|---|---|---|
| Which revision is in use? | App name, sync revision/status, timestamp | Repo URL with credentials, Helm parameters |
| Which step failed during render? | Tool version, stage, error code, request ID | Full stderr, source files, provider responses |
| Did sync run? | Operation phase, timestamp, failing resource kind | Operation message, resource manifests |
| Is the workload ready? | Replica counts, Pod phase, readiness | Env/command, logs, and debug dumps |
| Was the Secret provisioned? | Resource existence, selective controller conditions | `data`/`stringData`, template output, provider payload |
| Cache error or source error? | Config revision, last refresh, render status | Redis dump or full generated manifests |

Example fetching only selected fields of a lab Application, with illustrative context/namespace/name:

```bash
kubectl --context management -n argocd get application payments-dev \
  -o jsonpath='{.metadata.name}{"\t"}{.status.sync.revision}{"\t"}{.status.sync.status}{"\t"}{.status.health.status}{"\t"}{.status.operationState.phase}{"\n"}'
```

The client still needs permission to read the Application and may receive the full object before formatting; JSONPath only restricts output, not client access rights. Enum status values are generally safer than free-form messages, though metadata still must stay within the permitted sharing scope.

Do not add `.spec.source.helm.values`, all parameters, `plugin.env`, or annotations to reports just because they live on an Application rather than a Secret. If a deployer ever placed credentials there, the output will carry that data.

For Secrets, a default `get` displays only summary info; switching to `-o yaml/json` or decoding changes the level of data retrieved completely. Likewise, `kubectl describe` is not a secret sanitizer for every resource: literal environments, commands, annotations, or events can contain sensitive data.

An allow-list is useful when every field has a reason to be kept and does not itself contain uncontrolled objects/strings. Shoving all of `status`/`message`/`spec` into a field called `diagnostics` and calling it an allow-list merely relocates raw data.

## 11. Collecting logs when detailed evidence must be retained

Sometimes a minimal report is insufficient for investigation. In that case, separate the access-restricted raw capture from the shared summary, documenting owner, allowed readers, storage location, and retention period. Collect only the needed time window and components.

A suitable sequence:

1. Record the failure timestamp, correlation ID, and relevant chart/config revision/version.
2. Use minimal status to pinpoint the suspected component/stage.
3. Collect needed logs into controlled storage, not CI stdout or tickets.
4. Inspect for sensitive data and build a summary from selected fields.
5. Verify recipient permissions and retention for both raw data and the report before release.
6. Remove temporary debug settings and handle copies as planned after investigation.

Limiting `--since` or `--tail` reduces volume; it does not sanitize sensitive data in the remaining lines. `--previous` can fetch prior container logs; those require the same control as current logs.

Do not assume `info` level contains no secrets. CMP stderr can be written even during successful generation; tools/providers can print raw responses before wrappers know an error occurred. Test success paths, auth failures, timeouts, and parse errors with fixtures.

If a plugin must keep a temporary debug directory, keep only minimal required data and avoid dumping environment variables and source/decrypted files by default. CMP documentation notes debug files can remain on volumes and must be cleaned afterward. Clearing a single request's working directory does not automatically cover custom debug folders.

Debug containers, `exec`, `port-forward`, and log read access are real data privileges. Anyone permitted to investigate `repo-server`/CMP may reach inputs or identities with decrypt rights; assign permissions by need rather than merely labeling a role "read-only support."

When escalating to support, reports should describe triggers, normalized errors, versions, blast radius, and selected evidence. Do not attach workspace archives, Redis snapshots, Secret exports, or credential-exposing screenshots in place of descriptions.

## 12. Design CI artifacts and support bundles around allow-lists

A render pipeline often creates more intermediate files than workflow authors realize: stdout/stderr, dependency caches, workspace snapshots, scanner reports, shell traces, and failure artifacts. Artifact policies must select specific files rather than uploading the whole working directory.

| Control point | Required design |
|---|---|
| Pre-render | Reduce unneeded permissions/values; use selected sources and tool versions |
| During render | Stdout is protocol; stderr/logs follow schema and accurate exit codes |
| Intermediate files | Local permissions, storage separate from public artifacts, retention |
| On error | No fallback to printing raw output or archiving entire workspaces |
| On upload | Select specific vetted report files for the right recipients |
| Post-investigation | Remove debug settings, handle artifacts/logs/snapshots per retention and evidence rules |

A scanner report can also contain source snippets or matched values. Check scanner format and config before posting reports into public tickets/PRs. Scanners should report locations/rules appropriately; do not turn a finding into a wider distribution of the credential.

Stripping `Secret.data`/`stringData` via regex alone is insufficient for multiline YAML, JSON, `List` objects, broken templates, or credentials in arbitrary fields. Structural parsers help handle data types, yet allow-lists remain necessary when arbitrary fields cannot all be classified.

If input format violates the contract, do not publish raw content to "help users read it themselves." Return normalized errors and keep detailed data inside the appropriate privilege domain. Do not treat preserving every output as a mandatory prerequisite for observability.

Encrypting artifacts at rest and setting short retention are additional layers. Anyone permitted to download/decrypt can still read contents; a broadly shared URL can expose data beyond original permissions even when files are encrypted at storage.

## 13. Responding to suspected secret leaks in output

When real values are discovered in out-of-scope manifests/logs/artifacts, do not paste them into a new channel to illustrate the issue. Record location, time, credential type, and exposure scope using only necessary metadata.

Actions to coordinate per runbook:

- Stop creating/distributing more copies: adjust render/debug/upload flows or access scope appropriately while preserving sufficient investigative evidence.
- Assess where the credential could be used; revoke/rotate at the issuing system in an order that keeps services running.
- Inventory copies: caches, log collectors, artifacts, tickets, backups, downloaded clients, and CI outputs.
- Handle access/retention and copies per internal authority/compliance rules without wiping shared data via a blanket cache purge.
- Fix the leak source, add regression fixtures, and re-verify both success and failure paths.

Deleting output does not invalidate the credential. Conversely, rotating a credential does not delete leaked content; both usage authorization and historical data handling require separate decisions.

If a render key/identity was exposed, evaluate the full secret store scope that identity can reach. Do not handle only the one Secret spotted in a ticket while overlooking broader source read rights.

Restoring observability post-incident does not mean turning full debug back on. Choose sufficient event/stage/errorCode, metrics, and correlation IDs; keep controlled detail-retrieval mechanisms for questions that genuinely need them.

## 14. Checks to maintain data boundaries

You do not need to dump caches continuously to check whether caches hold secrets. Verify render architecture, data flow config, and access controls using synthetic data; when investigating real data, use designed access-restricted procedures.

| Lab check | Expected result |
|---|---|
| Marker in `Secret.data` | Raw has base64 representation; Secret masking path handles properly scoped fields |
| Marker in synthetic ConfigMap/annotation | Do not rely solely on `Secret` kind; candidate must not be auto-published |
| Plugin error with synthetic marker in stderr | Inspect UI/log path, fix wrapper not to emit raw responses |
| Malformed YAML/JSON input | Parser exits nonzero, does not echo source into report |
| Resource kind outside fixture/policy | Blocked or handled per policy, does not pass silently |
| Disallowed network flow in lab | Connection denied at right layer; valid Argo CD flows still work |
| Hard refresh after a synthetic error | New result available for diagnosis; does not claim all old copies were revoked |
| Failure-path artifacts | Only selected report uploaded; raw/stderr not bundled by default |

Record test scope: component/CLI versions, render tools, API paths, policies, timestamps, and fixtures. After upgrades, plugin replacements, or CI/log tool changes, repeat relevant checks since data paths or redaction can change.

Marker tests do not replace repository permission reviews. Editors trusted by Argo CD to modify sources can affect rendered output or workloads; maintain reviews/checks, provider scopes, and isolation matching identities present in the render environment.

## 15. Completion criteria and operational evidence

The exercise is complete when learners can:

- Trace the data path from source/provider through render, cache, API, and diagnostic outputs, marking where real values can exist.
- Explain why UI/API Secret masking does not prove caches or arbitrary fields contain no secrets.
- Run the local fixture, observe the Secret filter leaving the ConfigMap marker untouched, and block publishing that candidate.
- Build a new report containing only selected fields rather than renaming an object dump as a safe report.
- Preserve accurate errors/exit codes without printing stderr/raw bodies on failure paths.
- Identify permissions, networking, retention, and runbooks needed for caches/logs/backups in a real installation.

A useful verification record logs PASS/FAIL per fixture, tool/component versions, tested data paths, report artifacts, and issue owners. Do not copy secrets or arbitrary base64/hashes of them into verification evidence.

For real systems, verify value-delivery sources, render identity scope, cache/TLS setup, diagnostic permissions, and artifact publishing destinations. Lab results must not be extrapolated into a claim that all applications or all Argo CD versions are secure.

Good control begins by reducing values entering render, protecting copies that must exist, and tailoring diagnostic output to the question. Redaction is a scoped layer; trustworthy observability requires preserving both the usefulness of evidence and data-access boundaries.
# Downloading Data with `get_url` or `uri` and Verifying Certificates or Checksums

In infrastructure configuration management with Ansible, many tasks need to pull data from external sources: installation packages, sample config files, CA certificate bundles, application releases, or JSON responses from an API. Downloading data is only the first step. Operators also need to answer: **did we connect to the right server, was the content altered, and is the downloaded file genuinely an approved release?**

Two commonly used modules are **`ansible.builtin.get_url`** to download files onto managed hosts and **`ansible.builtin.uri`** to exchange HTTP/HTTPS requests with web services, read content, or save responses to files. Checking **TLS certificates** and **checksums** addresses different risks; they should not be viewed as interchangeable alternatives.

This lesson belongs to the **Files and Templates** chapter, connecting inventory, playbooks, Jinja2 variables, Vault, and pre-run checks to build repeatable, reliable data-retrieval workflows across multiple machines.

## Learning Objectives

After this lesson, you will be able to:

- Choose between `get_url` and `uri` depending on whether the goal is artifact download or API interaction.
- Understand which host executes HTTP requests, where `dest` is stored, and how to use `delegate_to` when downloading on the controller.
- Configure `validate_certs: true`, handle certificates signed by an internal CA, and avoid disabling TLS verification.
- Use `checksum: "sha256:<digest>"` in `get_url` and recognize the limitation of fetching checksums from another URL.
- Verify hashes separately using `stat` and `assert` when downloading files via `uri`.
- Distinguish content integrity from release-source authenticity, while protecting tokens and HTTP headers.
- Practice both modules on localhost using a loopback-only HTTP server without needing external target hosts.

## 1. Choosing the Right Module for the Purpose

| Criterion | `ansible.builtin.get_url` | `ansible.builtin.uri` |
| --- | --- | --- |
| Primary goal | Ensure a file is downloaded from a URL to a destination path. | Send HTTP requests, inspect status, headers, JSON/body, or save body to a file. |
| Protocols | HTTP, HTTPS, and FTP. | HTTP and HTTPS. |
| Common operations | Downloading artifacts, release tarballs, binaries, config files. | Calling REST API GET/POST/PUT, reading manifests, probing endpoints, conditional body saves. |
| Core parameters | `url`, `dest`, `checksum`, `mode`. | `url`, `method`, `headers`, `status_code`, `return_content`, `dest`. |
| TLS verification | `validate_certs: true` (default). | `validate_certs: true` (default); supports `ca_path` for PEM CAs. |
| Download checksum comparison | **Yes**: `checksum` parameter. | **No equivalent `checksum` parameter**; use `stat`/`assert` or separate verification. |
| Idempotence | Optimized for file management; affected by `dest`, `checksum`, `force`. | Depends on method and endpoint; do not assume POST or `dest` saves are idempotent. |
| `--check` mode | **Partially** supported; may mispredict `changed`. | Not supported in check mode per module documentation. |

Selection examples:

- To place `agent-2.4.1.tar.gz` into `/opt/agent/` with an approved hash: use `get_url`.
- To call `GET /api/releases/2.4.1` and receive JSON describing version, URL, and metadata: use `uri`.
- To download binary content with `uri` because the API has special auth or response handling: you can use `dest`, **but verify the checksum separately** if integrity assurance is required.

## 2. Where Is Data Downloaded?

By default, both `get_url` and `uri` execute on the **hosts selected by the play** (managed nodes), not automatically on the Ansible control node.

```text
Control node (running ansible-playbook)
       |
       | SSH / Ansible connection
       v
Managed node: web01
       |
       | HTTP/HTTPS request originating from web01 itself
       v
Release server / API
       |
       | response or downloaded payload
       v
Managed node: /opt/agent/agent.tar.gz
```

Example:

```yaml
- name: Download artifact on web hosts
  hosts: web
  tasks:
    - name: Download release package
      ansible.builtin.get_url:
        url: "https://releases.example.org/agent/2.4.1/agent.tar.gz"
        dest: "/opt/agent/agent-2.4.1.tar.gz"
        mode: "0644"
        validate_certs: true
```

This illustrates a deployment scenario; the URL uses a documentation domain, not a real artifact. The `dest` path belongs to `web01` as selected by inventory, which needs write permissions and HTTPS reachability to the URL.

If requests must originate **from the controller**, for instance when an API allowlists only the runner's IP:

```yaml
- name: Check API status from controller
  ansible.builtin.uri:
    url: "https://api.example.org/health"
    method: GET
    status_code: 200
    validate_certs: true
  delegate_to: localhost
  run_once: true
```

`delegate_to: localhost` moves execution to the control machine; `run_once` avoids repeating the API call across multiple hosts where appropriate. **Note:** in a play with `serial`, `run_once` runs once per batch, not necessarily once for the entire playbook. To guarantee a single global request, design a separate `hosts: localhost` play.

When using `uri` with `dest` under `delegate_to: localhost`, the file is likewise saved on the controller. When using `get_url` with `hosts: web`, each web machine downloads directly, avoiding copying from the controller across hosts, though every target host needs access to the release source.

## 3. Verifying TLS Certificates: Authenticating the Server and Channel

HTTPS establishes a TLS connection between the requesting machine and the server. With `validate_certs: true`, the client verifies the server certificate against a trust chain and hostname, along with validity constraints such as expiration. **Installing the right trusted CA** is part of this.

| Mechanism | Question It Answers | What It Does Not Guarantee |
| --- | --- | --- |
| HTTPS + `validate_certs: true` | The client holds a TLS connection to a server presenting an accepted certificate for the requested hostname. | The artifact on the server was not altered by its owner or compromised release system. |
| `checksum: sha256:...` | Received bytes match the expected hash value. | That the expected hash came from an independent trusted source; publisher identity. |
| Digital signature of release | When verified against a trusted key: the artifact was signed by the key holder and unmodified since signing. | Safety of the software itself or version approval decisions. |

Separating these three layers prevents confusing **transport protection**, **integrity verification**, and **publisher authentication**.

### 3.1. Keeping `validate_certs: true`

For both modules, this is the default; declaring it explicitly documents policy in deployment playbooks:

```yaml
- name: Read HTTPS metadata
  ansible.builtin.uri:
    url: "https://api.example.org/releases/current"
    method: GET
    validate_certs: true
    status_code: 200
  register: release_info
```

**Never treat `validate_certs: false` as a fix for certificate errors.** Disabling certificate verification removes assurance that the client is communicating with the intended endpoint, opening the door to man-in-the-middle attacks or tampered content. This is especially dangerous when requests carry tokens or downloaded files will be executed.

### 3.2. Internal CA or Private Server Certificates

Inside an enterprise network, `artifacts.internal.example` may use a certificate signed by the organization's private CA. If the requesting host does not yet trust that CA, the module can fail TLS verification.

Remediation steps:

1. Check that the URL and hostname match the server certificate, and verify system clock accuracy.
2. Confirm the server's CA is an organization-approved CA rather than blindly trusting a certificate sent over an untrusted channel.
3. With `uri`, you can pass `ca_path` pointing to a PEM CA file on the **machine executing the module**:

```yaml
- name: Read internal API using trusted CA
  ansible.builtin.uri:
    url: "https://artifacts.internal.example/api/releases"
    method: GET
    validate_certs: true
    ca_path: "/etc/ssl/company-ca.pem"
    status_code: 200
```

`/etc/ssl/company-ca.pem` must exist and be securely managed on the host executing the task. This is a trusted CA certificate file, not a private key.

4. For `get_url`, module documentation does not provide a `ca_path` parameter like `uri`. The standard practice is **installing the trusted CA into the appropriate trust store on the execution host**, then continuing to use `validate_certs: true`. Trust-store procedures depend on the OS and Python/TLS stack and should be tested per organizational standards.
5. If an API requires **mTLS**, both modules support `client_cert` and `client_key` to present client certificates. This client authentication is separate from trusting the server certificate; private keys must be protected.

### 3.3. Redirects, Proxies, and Credentials

Requests may traverse proxies or HTTP redirects. By default, both modules honor proxy settings configured in the execution host's environment; `use_proxy: false` should only be used when network architecture and policy permit direct access.

When requests include an `Authorization` header, restrict forwarding of that header across redirects:

```yaml
- name: Call API securely with token
  ansible.builtin.uri:
    url: "https://api.example.org/v1/releases"
    method: GET
    headers:
      Authorization: "Bearer {{ api_token }}"
      Accept: "application/json"
    validate_certs: true
    unredirected_headers:
      - Authorization
    status_code: 200
  no_log: true
```

`unredirected_headers` prevents listed headers from being resent on redirect requests; check the API's auth flow if the server relies on redirects. When an API should not redirect, set `follow_redirects: none` (for `uri`). Store `api_token` in Ansible Vault or a secrets store; avoid embedding tokens in URLs and avoid printing responses containing secrets via `debug`. `no_log: true` helps reduce output leakage but does not replace secrets management.

## 4. Using `get_url` to Download Artifacts and Verify SHA-256

**`ansible.builtin.get_url` fits when the end goal is a file on the host.** The `checksum` parameter lets the module compare the downloaded content's hash against an expected hash.

### 4.1. Basic Pattern with a Fixed Checksum

```yaml
---
- name: Download approved artifact version
  hosts: web
  become: true
  vars:
    artifact_url: "https://releases.example.org/agent/2.4.1/agent.tar.gz"
    # Provide trusted_sha256 (64 hex chars) from a verified source.
  tasks:
    - name: Download artifact and verify SHA-256
      ansible.builtin.get_url:
        url: "{{ artifact_url }}"
        dest: "/opt/agent/agent-2.4.1.tar.gz"
        checksum: "sha256:{{ trusted_sha256 | mandatory }}"
        mode: "0644"
        validate_certs: true
        timeout: 30
```

To use this pattern, supply a real **`trusted_sha256`**, obtained from a trusted release source and independently verified before running. No fabricated hash is hardcoded in the example because the hash must match the real artifact.

`checksum` syntax:

```text
<algorithm>:<hex_value>

Structural example: sha256:<64 verified hex characters>
```

Per Ansible documentation, the module also accepts `<algorithm>:<checksum_file_URL>`, such as:

```yaml
checksum: "sha256:https://releases.example.org/agent/2.4.1/SHA256SUMS"
```

The checksum file from a URL must contain digests formatted as the module expects. When both the artifact and the checksum come from the same potentially compromised server, an attacker can alter **both**; the checksum still matches without proving the release is legitimate. For critical artifacts, prefer approved hashes **pinned in trusted configuration**, or verify digital signatures using trusted keys.

**Why SHA-256?** It is the standard choice for artifact integrity verification; avoid MD5/SHA-1 for new release verification due to collision security weaknesses. Available algorithms depend on `hashlib`/OpenSSL on the host running the module; FIPS-mode systems may disallow MD5.

### 4.2. `dest`, `force`, and Idempotence

| Scenario | Behavior to Understand |
| --- | --- |
| `dest` is a **file** path, not yet present | `get_url` downloads the new file. |
| `dest` is an existing file with matching `checksum` | May skip re-downloading when `force: false`. |
| File exists but checksum **does not match** | Module re-downloads and verifies against expected digest; digest mismatch fails the task. |
| No `checksum`, file exists, `force: false` (default) | Normally the module does not re-download merely because server content changed. |
| `force: true` | Requests download even if file exists; module replaces destination only if content differs. |
| `dest` is a **directory** | Filename comes from URL/server; module re-downloads on run regardless of `force`/`checksum`, replacing file only if content changed. |

For important releases, use **explicit versioned filenames** and approved checksums. That makes auditing easier and avoids silent replacement under an unversioned URL/filename. `mode: "0644"` states expected file permissions; for sensitive payloads, set tighter permissions and control owner/group.

### 4.3. Inspecting Task Results

```yaml
- name: Save download result
  ansible.builtin.get_url:
    url: "{{ artifact_url }}"
    dest: "/opt/agent/agent-2.4.1.tar.gz"
    checksum: "sha256:{{ trusted_sha256 | mandatory }}"
    mode: "0644"
    validate_certs: true
  register: download_result

- name: Report status without exposing secrets
  ansible.builtin.debug:
    msg:
      - "changed={{ download_result.changed }}"
      - "dest={{ download_result.dest }}"
```

Module output may contain `dest`, `elapsed`, `checksum_src`, `checksum_dest`, or other metadata. Never treat internal SHA-1 check fields named `checksum_src`/`checksum_dest` as a substitute for the SHA-256 verification requested via the `checksum` parameter.

To re-verify a hash at another time, use `ansible.builtin.stat` with `checksum_algorithm: sha256` and compare against the approved digest.

## 5. Using `uri` to Read HTTP APIs or Download Bodies

`ansible.builtin.uri` fits when working with the **HTTP protocol**, such as checking status codes, sending headers, parsing JSON, calling authenticated APIs, or using methods beyond GET.

### 5.1. Reading a JSON Manifest Over HTTPS

```yaml
- name: Read version info from release API
  ansible.builtin.uri:
    url: "https://api.example.org/v1/releases/2.4.1"
    method: GET
    headers:
      Accept: application/json
    validate_certs: true
    status_code: 200
    return_content: true
  register: release_response

- name: Verify response has expected structure
  ansible.builtin.assert:
    that:
      - release_response.status == 200
      - release_response.json is mapping
      - release_response.json.sha256 is defined
      - release_response.json.sha256 is match('^[0-9a-fA-F]{64}$')
    fail_msg: "Release API did not return valid SHA-256 metadata"
```

This is a **hypothetical** API example returning JSON with a `sha256` key and appropriate Content-Type header. `uri` populates `release_response.json` when the response is JSON with `application/json` Content-Type; `return_content: true` captures the body in `content` for inspection when needed. Real data depends on the API, so check the schema and handle missing fields.

**Security warning:** validating 64-hex-character syntax **does not prove** the hash is trustworthy. If the API itself is compromised, the hash value could be altered. Enforce hash pinning, release signatures, or independent data source controls when artifact authenticity is required.

### 5.2. Saving an HTTP Response to a File with `uri`

```yaml
- name: Save artifact via GET endpoint
  ansible.builtin.uri:
    url: "https://downloads.example.org/releases/2.4.1/agent.tar.gz"
    method: GET
    dest: "/var/tmp/agent-2.4.1.tar.gz.part"
    status_code: 200
    validate_certs: true
  register: uri_download
```

When you only need to download an artifact, `get_url` is usually more natural because `checksum` is built in. If using `uri` with `dest`, separate **saving bytes** from **verifying bytes**. `uri` has no native checksum parameter equivalent to `get_url`.

Post-download verification pattern:

```yaml
- name: Compute SHA-256 of staging file
  ansible.builtin.stat:
    path: "/var/tmp/agent-2.4.1.tar.gz.part"
    get_checksum: true
    checksum_algorithm: sha256
  register: staged_artifact

- name: Stop if file is invalid
  ansible.builtin.assert:
    that:
      - staged_artifact.stat.exists
      - staged_artifact.stat.isreg
      - staged_artifact.stat.checksum == (trusted_sha256 | mandatory)
    fail_msg: "SHA-256 mismatch: artifact must not be promoted"
```

After verification passes, deployment can move the staging file to the official path and set appropriate permissions, e.g., via a `copy` task with `remote_src: true`. If verification fails, **never use the staging file**. For sensitive artifacts, restrict staging directory read permissions and clean up hash-mismatched files securely.

`uri` also accepts a list of valid `status_code` values, such as `[200, 202]`, when an API contract specifies them. Never treat `status: 200` alone as content verification. For `POST` or `PUT`, remember those calls **can alter server state**, even when the playbook changes no files on the host.

## 6. `checksum` and Digital Signatures Are Not the Same Thing

Suppose an artifact is downloaded over HTTPS:

```text
Trusted TLS connection
       |
       v
Receive artifact bytes
       |
       v
Compute actual SHA-256 --- compare ---> Expected SHA-256 from approved source
       |                                  |
       +------ MATCH ---------------------+
                  |
                  v
          Safe to proceed processing
```

Checksums detect incomplete downloads, transmission errors, or deviations from a pinned digest. Yet if the expected hash is fetched insecurely alongside the artifact, an adversary who compromises the source can alter both the file and the hash.

For critical software supply chains, consider:

1. Pinning versions and SHA-256 hashes in configuration repositories via review, or pulling from independently authenticated manifests.
2. When publishers provide digital signatures, verifying signatures against public keys distributed over a trusted channel before installing artifacts.
3. Executing or extracting artifacts **only after** checks succeed, and blocking unverified files from entering production runtime paths.
4. Securing both artifact repositories and CI/CD systems; checksums do not replace release-source governance.

No `checksum` parameter in `get_url` proves an artifact carries a valid signature. Digital signatures must be verified separately using an appropriate mechanism.

## 7. Check Mode Limitations and Real-Run Verification

The `ansible-playbook --check` flag is useful for many state-management modules, yet has important limitations for downloads:

| Module | Check Mode Behavior to Note |
| --- | --- |
| `get_url` | Only **partially** supported: may issue HTTP HEAD to check URL, **does not download full content to compare hashes**, and `changed` predictions can be wrong. |
| `uri` | Module documentation states **check mode is not supported**, so tasks may be skipped in check mode. |

Therefore:

- `--check` **does not confirm** a release will pass SHA-256 verification on a real download.
- A URL can respond differently to HEAD versus GET; a passing check mode run does not prove the body is available or intact.
- For testing, use a lab/staging environment permitted to perform real downloads against a hash-pinned release.
- Combine inventory checks (`--list-hosts`), destination write permissions, TLS path, hash, and return codes; never look only at `changed`.

For `uri`, do not arbitrarily add `check_mode: false` to force POST/PUT calls when the operator expects a dry run. If a task is intentionally allowed in check mode, assess the real-world side effects of the request.

## 8. Hands-On Exercise: Downloading the Same Payload with Both Modules and Checking SHA-256

This lab runs on **Linux localhost** with Ansible and Python 3 installed. It uses HTTP **strictly on loopback `127.0.0.1`** to focus on observing download behavior and checksums—**never use plain HTTP for production artifacts**. TLS/CA verification was covered in Section 3 and should only be tested against authorized HTTPS servers.

### Step 1 — Create a Small Artifact and Expected Hash

In terminal A:

```bash
mkdir -p ~/ansible-url-lab/served ~/ansible-url-lab/downloads
cd ~/ansible-url-lab

printf 'ansible-demo-artifact-v1\n' > served/payload.txt
sha256sum served/payload.txt | awk '{print $1}' > trusted.sha256

# Print digest for observation (not a secret).
cat trusted.sha256
```

`trusted.sha256` in this lab is a hash computed from the test file. In production, **hashes must be verified from a trusted source before acceptance**; never compute the hash of an artifact you just downloaded and treat it as the "expected hash", as that detects no source tampering.

### Step 2 — Start a Loopback-Only HTTP Server

Still in terminal A:

```bash
cd ~/ansible-url-lab/served
python3 -m http.server 8765 --bind 127.0.0.1
```

Keep this terminal open during the lab. The server binds strictly to `127.0.0.1:8765` and requires no credentials. Do not place sensitive files inside `served`.

### Step 3 — Create a Playbook Using Both `get_url` and `uri`

Open terminal B:

```bash
cd ~/ansible-url-lab
cat > download-lab.yml <<'EOF'
---
- name: Test data download and checksum on localhost
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    endpoint: "http://127.0.0.1:8765/payload.txt"
    trusted_digest: "{{ lookup('ansible.builtin.file', 'trusted.sha256') | trim }}"
  tasks:
    - name: Download with get_url and verify SHA-256
      ansible.builtin.get_url:
        url: "{{ endpoint }}"
        dest: "{{ playbook_dir }}/downloads/payload-get.txt"
        checksum: "sha256:{{ trusted_digest }}"
        mode: "0644"
      register: get_result

    - name: Download same file with uri GET
      ansible.builtin.uri:
        url: "{{ endpoint }}"
        method: GET
        dest: "{{ playbook_dir }}/downloads/payload-uri.txt"
        status_code: 200
        mode: "0644"
      register: uri_result

    - name: Compute SHA-256 for file downloaded by uri
      ansible.builtin.stat:
        path: "{{ playbook_dir }}/downloads/payload-uri.txt"
        get_checksum: true
        checksum_algorithm: sha256
      register: uri_file

    - name: Confirm uri body has matching checksum
      ansible.builtin.assert:
        that:
          - uri_file.stat.exists
          - uri_file.stat.isreg
          - uri_file.stat.checksum == trusted_digest
        fail_msg: "Body downloaded by uri does not match SHA-256"

    - name: Print lab summary
      ansible.builtin.debug:
        msg:
          - "get_url changed={{ get_result.changed }}"
          - "uri HTTP status={{ uri_result.status }}"
          - "uri sha256={{ uri_file.stat.checksum }}"
EOF
```

Note: the example intentionally uses `http://127.0.0.1`, so TLS certificates are not checked; for real HTTPS URLs, keep `validate_certs: true`. Both download tasks run on localhost due to `hosts: localhost` and `connection: local`. `trusted.sha256` is read from the controller via the `ansible.builtin.file` lookup, while HTTP content comes from the server running in terminal A.

### Step 4 — Check Syntax and Run for Real

```bash
ansible-playbook -i 'localhost,' download-lab.yml --syntax-check
ansible-playbook -i 'localhost,' download-lab.yml
```

Expected results: `get_url` downloads a file matching the digest; `uri` returns HTTP status `200` and writes the response to the other file; `stat` computes SHA-256; `assert` passes if both files contain the expected content.

Run the playbook a second time to compare states. With `get_url`, once the destination file and checksum match, the module can skip re-downloading. Do not assume `uri` must report `changed=false` identically: it targets HTTP interactions and has its own file-handling rules.

### Step 5 — Intentionally Trigger a Checksum Mismatch

In terminal B, modify the **lab source file** and rerun:

```bash
printf 'ansible-demo-artifact-TAMPERED\n' > served/payload.txt
ansible-playbook -i 'localhost,' download-lab.yml
```

`trusted.sha256` still holds the old digest, so `get_url` detects the mismatch and the task is expected to fail. This is an intentional failure to observe the mechanism **rejecting an artifact with a wrong checksum**. Never treat the new file as valid simply because the server still returned HTTP `200`.

Restore the source and rerun:

```bash
printf 'ansible-demo-artifact-v1\n' > served/payload.txt
ansible-playbook -i 'localhost,' download-lab.yml
```

When finished, stop the HTTP server in terminal A with `Ctrl+C`. This lab needs no SSH setup, requires no `root`, and writes only under `~/ansible-url-lab`.

## 9. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| `CERTIFICATE_VERIFY_FAILED` or TLS verification error | Untrusted CA, hostname mismatch, expired certificate, or incomplete chain. | Check URL, system clock, CA/chain, trust store on requesting host; for `uri`, check `ca_path`. |
| Works with `validate_certs: false` yet fails with `true` | Missing trusted CA in environment or misconfigured TLS endpoint. | Fix certificate/trust store; never use `false` as a production solution. |
| `checksum mismatch` in `get_url` | File differs from approved version, wrong version hash, or mistyped digest. | Check URL version, independent source hash, downloaded file; never update hash just to "pass". |
| `get_url` does not re-download when URL content changes | `dest` file exists, `force: false`, no new checksum. | Use versioned artifacts and pinned checksums; review `force` behavior as needed. |
| File re-downloads every run despite no changes | `dest` specified as a directory instead of a specific file path. | Set `dest` to a file path for explicit name and checksum management. |
| `uri` returns 200 yet hash is wrong | API served different content than expected; HTTP 200 does not prove bytes match. | Use `stat` with SHA-256 and `assert`; do not promote mismatched files. |
| `uri` lacks `checksum` | Module focuses on HTTP request/response. | Use `get_url` for artifact downloads; or stage via `uri` and verify separately. |
| `401` / `403` | Missing token, wrong credentials, or insufficient permissions. | Check permissions and API auth flow; use Vault, `no_log`; keep tokens out of URLs/logs. |
| `404` or unexpected redirect | Wrong release URL, moved resource, or endpoint requires redirects. | Check URL, `status_code`, `follow_redirects`; protect `Authorization` via `unredirected_headers`. |
| `get_url` times out on target host though controller can reach it | Request runs from managed node with different routing, DNS, or proxy. | Inspect network and proxy on execution host; consider `delegate_to: localhost` if architecturally appropriate. |
| `--check` reports changed even when up to date | `get_url` supports check mode only partially. | Verify in staging with a real download and checksum check; do not conclude from check mode. |
| Permission denied writing `dest` | Connection account lacks directory write permission. | Use an authorized path, `become` where permitted; set proper owner/mode. |
| Artifact downloads cleanly yet remains untrusted | Hash came from same compromised source; signature or publisher unverified. | Use independently approved hashes, digital signatures, trusted keys, and approval workflows. |
| Lab example returns connection refused | Terminal HTTP server not running, wrong port, or wrong IP. | Confirm server listens on `127.0.0.1:8765`, and check URLs in playbook and terminal A. |

## 10. Operational Checklist Before Promoting Artifacts to Production

1. **Scope:** verify inventory, `hosts:`, `--limit`; run `--list-hosts` before targeting many hosts.
2. **Data source:** pin versions, URLs, or API contracts; assess ownership and trustworthiness of the release source.
3. **TLS verification:** use HTTPS, keep `validate_certs: true`; install internal CAs where requests actually run if needed.
4. **Integrity:** require an independently verified expected SHA-256; when saving files with `uri`, add `stat`/`assert`.
5. **Release provenance:** for critical software, verify digital signatures when available and manage trusted public keys.
6. **Credentials:** scope token permissions, store secrets in Vault/secrets manager, block `Authorization` header leaks across redirects and logs.
7. **Destination paths:** use explicit filenames, clear ownership/modes, and staging paths if needed; never install artifacts prior to verification.
8. **Testing:** understand `--check` limits; validate via real runs in test environments—never use production to test bad hashes.
9. **Observability:** check status codes, `changed`, checksum/TLS errors, and log appropriately without printing secrets or sensitive responses.
10. **Recovery:** maintain a rollback plan to a known-good version, keep provenance records of approved artifacts, and halt immediately on source or hash mismatch.

## 11. Self-Check Questions

1. When downloading a binary and verifying SHA-256 directly in the task, should you prefer `get_url` or `uri`? Why?
2. When sending a GET request, parsing JSON, and checking status codes, which module fits better?
3. What does `validate_certs: true` verify, and why is it insufficient on its own to trust a release?
4. What is the difference between `checksum: "sha256:..."` and `validate_certs: true`?
5. Why does a checksum file downloaded from the same compromised server fail to guarantee authenticity?
6. In a `hosts: web` play, does `get_url` write `dest` on the controller or on each web machine? What happens with `delegate_to: localhost`?
7. Does `uri` natively verify SHA-256 checksums with a `checksum` parameter? If not, which modules do you combine?
8. Why shouldn't `validate_certs: false` be used to work around internal CA errors?
9. Why doesn't a `--check` result from `get_url` guarantee the real file will pass hash verification?
10. If `get_url` does not re-download an existing destination file even though the server changed content, which options would you inspect?

**Hints:** (1) `get_url`, native `checksum` support; (2) `uri`; (3) TLS server identity/channel, does not guarantee artifact validity; (4) content integrity vs. connection authentication; (5) both artifact and hash can be altered together; (6) on each web host, or on the controller when delegated; (7) no, use `stat` with `checksum_algorithm: sha256` then `assert`; (8) disables server authentication—install the CA properly instead; (9) check mode uses HEAD and does not inspect all bytes; (10) whether `dest` is a file/directory, `force`, and expected checksum.

## References

- [Ansible — `ansible.builtin.get_url` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html)
- [Ansible — `ansible.builtin.uri` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html)
- [Ansible — `ansible.builtin.stat` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — `ansible.builtin.assert` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Delegating tasks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)

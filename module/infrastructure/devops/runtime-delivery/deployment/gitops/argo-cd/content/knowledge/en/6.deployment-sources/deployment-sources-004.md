# Setting Up SSH Known Hosts and Trusted CAs for Git

Argo CD needs to verify the right Git server before using that source to generate application manifests. With SSH, the known hosts list holds trusted public host keys. With HTTPS, verification relies on the server certificate and trusted CA chain. These two mechanisms answer the question “are we connecting to the right server?”; a token or SSH private key answers a different question: “is the client permitted to read the repository?”.

This lesson walks through identifying trust data, verifying fingerprints/certificates, configuring them on the Argo CD side, and re-verifying the Git connection. You will also practice managing updates without wiping out entries for other repositories.

## 1. Identify the Right Connection Hop to Fix

A delivery flow has multiple independent TLS/SSH hops:

| Hop | Related trust data |
| --- | --- |
| Your CLI/browser to the Argo CD API | Argo CD server certificate and client trust |
| Argo CD to Git over HTTPS | Git server CA/certificate used by Argo CD for verification |
| Argo CD to Git over SSH | SSH public host key in Argo CD's known hosts |
| Argo CD to target Kubernetes API | Registered cluster's CA and connection config |

Installing a CA on your laptop does not automatically install it in Argo CD. Adding a Git CA does not change the Argo CD UI certificate. Running `argocd ... --insecure` on the CLI is also not how Git trust is configured on the repo-server side.

Read the URL and error message first. `x509: certificate signed by unknown authority` on the Git HTTPS hop requires investigating Git server trust; `Host key verification failed` on the SSH hop requires investigating known hosts. A timeout or DNS error usually requires handling networking first, and is not yet proof of a missing CA/key.

Public repositories also require server verification. “No Git login needed” does not mean “no server identity verification needed”.

## 2. Distinguish Trust from Credentials

| Data | Can it be public? | Role |
| --- | --- | --- |
| SSH public host key | Is a public key; must ensure accuracy | Verifies the Git SSH server's identity |
| Deploy key's SSH public key | Is a public key | Registered at the provider to identify the client |
| Deploy key's SSH private key | Must be kept secret | Client proves identity to read Git |
| CA certificate or self-signed server certificate | Public certificate; requires a trusted source | Verifies the Git HTTPS server's certificate |
| CA private key or server private key | Must be kept secret; not needed for this trust | Used to sign/prove identity on the key owner's side |
| Access token | Must be kept secret | Repository authentication/read permission |

Do not put a server/CA private key into a trust ConfigMap. Do not add a deploy key's public key into known hosts and expect it to verify the server. If trust is already right yet you still see `Permission denied (publickey)` or HTTP 401/403, move on to checking credentials and Git permissions.

The steps below assume you have permission to manage certificates/known hosts on the lab Argo CD instance and know what manages those ConfigMaps. If they are managed by Git or Helm, update them at the declarative source so changes are not overwritten.

## 3. Preparing and Verifying an SSH Host Key

### 3.1. Obtain Data from a Trustworthy Source

For public Git providers, check the host keys/fingerprints published by the provider via a trusted channel. For internal Git, get the fingerprint/key from the admin team via a verified channel. Do not use output obtained from the very connection under suspicion as your sole confirmation source.

If you need to collect keys for comparison, you can use OpenSSH. For example, Git SSH on port `22`:

```bash
ssh-keyscan -T 5 -t ed25519 git.example.com > git-hostkeys.candidate
```

Or on port `2222`:

```bash
ssh-keyscan -T 5 -p 2222 -t ed25519 git.example.com > git-hostkeys.candidate
```

`git.example.com` is an illustrative host to replace. Choose a key type supported by the server and environment policy; for example, `ed25519` does not mean every Git server offers that type. Run only the appropriate variant and verify the file contains the expected data.

`ssh-keyscan` collects public keys returned by the host; **it does not automatically verify they are genuine**. That is why the file is named `candidate` and is not yet imported directly into Argo CD. OpenSSH explicitly states the output must be verified through another channel when the network path cannot be fully trusted. [ssh-keyscan manual](https://man.openbsd.org/ssh-keyscan)

### 3.2. Compute Fingerprint and Cross-Check

```bash
ssh-keygen -lf git-hostkeys.candidate -E sha256
```

Compare the SHA256 fingerprint, key type, and host against the source you received. If there are multiple lines, verify each key you plan to trust. Reading a fingerprint only confirms you are looking at a specific key; comparing it against the authoritative source is what justifies accepting it. [ssh-keygen manual](https://man.openbsd.org/ssh-keygen)

After verification, save the accepted entries into `git-known-hosts.verified`. Do not leave unverified collected keys mixed into the file used for import.

### 3.3. Check Hostname and Port in known_hosts

The basic format of an entry is:

```text
hostname key-type base64-public-host-key
```

With a non-default port, the host part typically looks like:

```text
[hostname]:2222 key-type base64-public-host-key
```

The two lines above only explain the structure, not key data to import. The host must match the host/port in the real SSH URL. An entry for `git.example.com` on the default port should not be taken as proof that `[git.example.com]:2222` also has a matching key.

When importing via Argo CD CLI/UI, use entries with unhashed hostnames per the supported mechanism. Personal `known_hosts` files with hashed entries should not be copied verbatim into Argo CD's certificate management tool. [Unknown SSH Hosts](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#unknown-ssh-hosts)

## 4. Importing and Checking SSH Known Hosts in Argo CD

### 4.1. View Existing Data First

```bash
argocd cert list --cert-type ssh
```

Record the host, key type, and relevant fingerprint. Your CLI account must be pointing at the right Argo CD instance. If the entry is already right and the connection still fails, do not add another key just to test.

You can filter by hostname pattern and view data in a format suitable for your CLI version. The certificate list inspects managed configuration; it does not substitute for an actual repository access check. [argocd cert list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_list/)

### 4.2. Import the Verified File

```bash
argocd cert add-ssh --batch --from ./git-known-hosts.verified
argocd cert list --cert-type ssh
```

`--batch` is a flag of the import command; `--from` reads the known_hosts file. If there is a conflict with an existing key, stop adding and verify the reason for the change instead of enabling overwrite right away. `--upsert` allows replacing existing data when it differs from the input; understand the exact entry being replaced before using it. [argocd cert add-ssh](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_add-ssh/)

If using the UI, go to Settings → Certificates, choose to add SSH known hosts, and paste the **verified known_hosts data**. Keep each key properly formatted on its own line. Do not paste a `SHA256:...` fingerprint in place of the full public key, and do not paste a private key.

### 4.3. Use an SSH URL Matching the Trust Configuration

Two URL forms as examples:

```text
git@git.example.com:platform/gitops-demo.git
ssh://git@git.example.com:2222/platform/gitops-demo.git
```

Use `ssh://` to specify a custom port explicitly. Registering the repository with the right URL and an authorized client private key is a separate step; the imported known hosts only solve server verification.

If you add trust for host A while the repository actually points to host B, a successful import will not help connect to B. Check clone URL, aliases, port, and endpoints behind proxies/load balancers when investigating.

## 5. Preparing a Trusted CA for HTTPS Git

### 5.1. Determine Whether Adding a CA Is Actually Needed

HTTPS Git using a certificate from a system-trusted public CA usually needs no separate configuration. For an internal CA or self-signed certificate, Argo CD needs the corresponding trust data. Additional trust is configured per Git server hostname and can serve multiple repositories on the same host.

Obtain the CA/self-signed certificate from a verified source. Adding a CA will not fix a hostname mismatch, an expired certificate, or a misconfigured server certificate chain. Those cases require investigating and fixing the certificate or endpoint configuration. [Self-signed and Untrusted TLS Certificates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#self-signed-untrusted-tls-certificates)

### 5.2. Inspect the Received PEM Certificate

For a CA certificate in a file:

```bash
openssl x509 -in git-ca.pem -noout -subject -issuer -dates -fingerprint -sha256
```

Inspect the subject, issuer, validity period, and SHA256 fingerprint; compare against information provided by the admin team. If the file is a multi-certificate bundle, verify each needed certificate using the appropriate tool/procedure rather than reading only the first certificate and treating the whole bundle as verified. [openssl x509](https://docs.openssl.org/3.6/man1/openssl-x509/)

The file must contain complete PEM certificate blocks with headers/footers and untruncated content. Do not use PKCS#12/PFX directly for a PEM field, do not rename extensions to fake format conversion, and do not include a private key in a trust bundle.

### 5.3. Check the Endpoint with SNI and Hostname If Needed

In an environment with OpenSSL, one helpful diagnostic check is:

```bash
openssl s_client -connect git.example.com:443 -servername git.example.com -CAfile git-ca-bundle.pem -verify_hostname git.example.com -verify_return_error
```

`-servername` sends SNI; `-verify_hostname` checks the hostname; `-verify_return_error` tells it to treat verification failures as errors instead of continuing just for diagnostics. Check the verification result and close the session once you have the needed information. [openssl s_client](https://docs.openssl.org/3.6/man1/openssl-s_client/)

This check runs where you execute the command. Success on a laptop does not prove the repo-server receives the same certificate or has loaded the bundle; proxy, DNS, and network path may differ. Final verification must go through Argo CD.

## 6. Installing a CA for a Git Hostname in Argo CD

View existing certificates:

```bash
argocd cert list --cert-type https
```

For a lab hostname with no existing configuration and a verified bundle:

```bash
argocd cert add-tls git.example.com --from ./git-ca-bundle.pem
argocd cert list --cert-type https
```

The argument is `git.example.com`, not `https://git.example.com/platform/gitops-demo.git`. The file can contain the PEM certificates needed for accepted trust. When an entry exists, do not use `--upsert` before preparing the exact bundle you want to keep; that flag replaces existing data. [argocd cert add-tls](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_add-tls/)

If using the UI, go to Certificates, select TLS certificates for repository servers, enter the hostname and appropriate PEM data. Recheck the host and content after saving.

Distinguish from mTLS/client certificates: the CA here helps Argo CD verify the **server**. If the Git server requires a client certificate, configuring the client certificate/private key in repository credentials is a separate task. Do not substitute a client private key for a CA file to solve an authentication error.

## 7. Declarative Management Using Two Trust ConfigMaps

### 7.1. Right Resource Names and Data Structures

Argo CD uses two dedicated ConfigMaps in the installation namespace:

| ConfigMap | Content |
| --- | --- |
| `argocd-ssh-known-hosts-cm` | `data.ssh_known_hosts` contains public host key entries |
| `argocd-tls-certs-cm` | Each key in `data` is an HTTPS Git hostname; value is the PEM certificate/bundle |

The namespace is usually `argocd`, but you must use the real namespace. The following structural examples use placeholders and **are not valid trust data ready to apply**. Replace them with verified data and merge any entries currently in use.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-ssh-known-hosts-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  ssh_known_hosts: |
    REPLACE_WITH_VERIFIED_KNOWN_HOSTS_LINES
```

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-tls-certs-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  git.example.com: |
    REPLACE_WITH_VERIFIED_PEM_CERTIFICATES
```

The HTTPS value contains full PEM certificates; the hostname key excludes scheme/path. Known hosts contains properly formatted public key lines, not PEM blocks. Include Argo CD's identifying labels and preserve metadata/conventions managed by your installation. [Declarative Setup — repository trust](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#repositories-using-self-signed-tls-certificates-or-are-signed-by-custom-ca)

### 7.2. Merge; Do Not Blindly Overwrite Shared Configuration

An instance may read multiple Git hosts. Replacing a ConfigMap with a file containing only a lab entry can drop trust for other sources. With SSH, multiple entries share one `ssh_known_hosts` string; with HTTPS, multiple hostnames can live in the same map.

Before editing, read the existing configuration within your authorized scope, identify what manages it, and review the diff. If Helm/Git creates the ConfigMaps, edit the values or manifests at that source. Avoid direct CLI/UI changes that the next reconciliation will revert.

Public data does not need secrecy like a private key, but trust integrity is critical: whoever can edit it can influence which servers are accepted as sources. Apply review and write permissions appropriate to operational controls.

### 7.3. Wait for Configuration to Propagate to Consuming Components

ConfigMaps are distributed/mounted into Argo CD components per the installation; updates may take time to appear where consumed. For HTTPS, the docs describe the `/app/config/tls` trust directory; SSH has its own known_hosts data. That the API reports a successful ConfigMap update does not prove all Pods have consumed the new data yet.

Re-read the configuration, wait an appropriate propagation interval, and retry the Git check. Do not assume restarting every component is mandatory for every trust change. If updates do not reach the consuming component, inspect volumes/mounts, permissions, and the authoritative source per your actual installation.

## 8. Verifying with an Actual Repository Connection

### 8.1. Lab Conditions

Prepare a lab Git server and an authorized readable repository, valid client credentials if the source is private, and network routing from Argo CD to the server. Choose HTTPS or SSH as your practice flow; do not switch a production Application's protocol to test.

The URLs below are examples to replace with your registered URL:

```bash
argocd repo get https://git.example.com/platform/gitops-demo.git --refresh hard
```

Or:

```bash
argocd repo get ssh://git@git.example.com:2222/platform/gitops-demo.git --refresh hard
```

Run the matching variant. `--refresh hard` requests refreshing the connection check status instead of relying solely on cached results. If the repository is project-scoped, pass the appropriate project details/scope when querying. [argocd repo get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_get/)

If the repository has not been registered yet, configure it with the provisioned method/credentials before running `repo get`; importing trust does not automatically add the repository.

### 8.2. Interpreting Results After Fixing Trust

| Result | Interpretation |
| --- | --- |
| No more host key/x509 error, connection passes | Trust and needed Git access passed at check time |
| Trust error gone, but 401/publickey appears | Check credentials and Git permissions next |
| Still reports a different host/port | Check clone URL and the exact entry needed |
| Still fails trust after update | Check data, overwriting source, propagation time, and where you are checking |
| Connection passes but render fails | Shift to revision/path/manifest generator/dependencies |

With a lab Application already using the source, refresh and read manifests to confirm the actual path in use:

```bash
argocd app get trust-lab --app-namespace argocd --refresh
argocd app manifests trust-lab --app-namespace argocd
```

`trust-lab` is your lab Application, not a built-in default name. Use it only once you have created an Application with the right revision/path. You do not need to sync workloads to verify Git trust; successful rendering also does not prove Pods will run or reach Healthy.

Record evidence including the credential-free URL, host/port, certificate/key type, verified fingerprint, verification source, update timestamp, and Argo CD access result. Do not record private keys or tokens in reports.

## 9. Controlled Rotation of CAs and SSH Host Keys

### 9.1. HTTPS CA/Certificates

For an announced CA rotation:

1. Obtain and verify the new CA, and identify affected hostnames/repositories.
2. Prepare a bundle containing both old certificates still needed and new accepted ones for the transition period.
3. Update the hostname with the full bundle via the current authoritative source; if using the CLI, use `--upsert` only after reviewing the replacement content.
4. Wait for propagation and verify access before and after the endpoint switches certificates.
5. Once you confirm no valid endpoints still require the old CA, remove the old part per procedure and re-verify.

Example update command, given a properly prepared file:

```bash
argocd cert add-tls git.example.com --from ./git-ca-transition-bundle.pem --upsert
```

Do not treat `--upsert` as an operation that automatically appends a CA to an existing bundle. If the input contains only the new CA, understand what data is being replaced and which connections still need the old trust.

### 9.2. SSH Host Keys

If the Git host rotates its SSH key, verify the new key via a trusted channel first. Check the right hostname/port and key type, decide whether multiple keys need to be accepted concurrently during transition, and prepare the entry set per server administration plans.

Do not delete all known hosts as a first troubleshooting step. Update flags and merging must fit the existing key types/entries; in particular, never assume overwriting an entry automatically keeps all old keys still needed.

Argo CD has `cert rm` to remove data by host, certificate type, and for SSH optionally by subtype. Remove only once you know clearly the entry is no longer needed and have checked the impact on repositories sharing the host. With an HTTPS bundle retaining multiple certificates, updating the bundle appropriately may be cleaner than removing the entire hostname. [argocd cert rm](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cert_rm/)

## 10. Diagnosing by Symptom

| Symptom | Direction to check |
| --- | --- |
| Unknown SSH host key | Is there an entry for the right host/port and key type? |
| Host key differs from old data | Is there a valid server change, wrong DNS/proxy, or abnormal network path? |
| SSH import fails | Valid known_hosts, not using fingerprint/private key/hashed entry via CLI/UI |
| SSH publickey rejected | Client credentials and Git permissions, not just known hosts |
| HTTPS unknown authority | Right CA, complete bundle, and configured under the right hostname |
| HTTPS hostname mismatch | URL host, SNI, certificate SAN, and real endpoint/proxy |
| Certificate expired/not yet valid | Certificate validity window and related system clocks |
| HTTPS authentication required | Username/token/client certificate per provider mechanism |
| Laptop works but Argo CD fails | Network, DNS, proxy, trust store, and loaded data on Argo CD side |
| Edited then reverted to old data | Which Git/Helm/controller manages the ConfigMap? |
| Repo passes but Application fails | Project, revision/path, render, and secondary sources |

When a Git server has multiple backends behind a load balancer, intermittent failures may relate to inconsistent certificates/keys or different access paths. Inspect the observed data per occurrence and coordinate with the admin team instead of arbitrarily accepting any new key.

After this lesson, you should be able to explain which trust applies to SSH, which applies to HTTPS, how the data was verified, and how Argo CD actually used it successfully. A proper configuration includes valid data, the right host/port, the right authoritative management location, and an actual access check.

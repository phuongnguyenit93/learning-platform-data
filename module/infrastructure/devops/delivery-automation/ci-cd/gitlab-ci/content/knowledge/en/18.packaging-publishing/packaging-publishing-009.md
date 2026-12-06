# Remotely Verifying That Published Artifacts Are Downloadable and Verified

When a pipeline reports a publish job as successful, it only proves that the upload command completed according to the tool's response. That alone is not enough to conclude users or deployment systems can download the artifact from the published address. The URL could be wrong, read permissions could be missing, the package registry might not yet expose the new version, the file could be corrupted in transit, or the downloaded content might not match the freshly built artifact.

Remote verification is the step of using an independent environment to access the exact published address, download the artifact over the protocol consumers will use, and verify the received contents. In GitLab CI/CD, this step typically runs after packaging and publishing, on a Runner with network connectivity and access permissions matching the product's users or consuming systems.

In the hands-on GitLab CI/CD pipeline module, remote verification closes the delivery loop: build produces the artifact, publish pushes it to the registry/release endpoint, and verify confirms the published release is actually downloadable and passes integrity or signature checks.

## 1. Distinguishing Publish Success from Remote Downloadability

These stages validate different conditions:

| Step | What Is Confirmed | Examples |
| --- | --- | --- |
| Build/package | Artifact is created in the expected format | JAR, ZIP, TAR.GZ, or container image |
| Publish/upload | Runner sends artifact to endpoint and receives success response | Uploading a package to GitLab Generic Package Registry |
| Remote download | A separate environment reaches the exact URL and downloads content | Verifier Runner downloads package over HTTPS |
| Integrity verification | Downloaded content matches the digest generated from the original artifact | Comparing SHA-256 checksums |
| Authenticity verification | Artifact is signed by a trusted release identity/key | Verifying a GPG or Sigstore signature |
| Format/smoke verification | Downloaded file is readable and has the expected structure | Checking JAR/ZIP structure or running a smoke test |

HTTP status `200 OK` only confirms the server returned a successful response. It does not prove the body is the right package, right version, or unaltered. Even an HTML login page can return `200` if a URL redirects to a login form; therefore, verify checksums, signatures, and file formats after downloading.

Likewise, checking a file in pipeline artifacts only proves internal artifacts passed between jobs. It does not prove the published package is accessible from the registry or public URL.

## 2. Selecting the Right Remote Verification Point

The Runner performing verification should represent where the product will be consumed. If the product is downloaded over the Internet, use a Runner with outbound Internet access and DNS/TLS similar to end users. If the package is strictly for internal networks, use a Runner inside the permitted network zone, separated from the publishing Runner host.

Common patterns:

- **Different Runner host:** confirms the artifact is downloadable over the network from an independent host.
- **Runner in another network zone:** validates DNS, firewalls, proxies, routing, and TLS from the deployment environment's perspective.
- **Runner without publish credentials:** granted read-only package access to simulate a consumer.
- **Consumer smoke test:** downloads the artifact and installs, extracts, or executes a minimal verification command.

A tag like **remote-verifier** in `.gitlab-ci.yml` is a routing convention targeting a Runner group dedicated to remote checks. A tag by itself does not guarantee the Runner sits outside the publishing network; administrators must verify the Runner's network placement, executor, and permissions.

~~~mermaid
flowchart LR
    A[Build and package] --> B[Publish package]
    B --> C[(Package Registry)]
    C --> D[Remote verifier Runner]
    D --> E[Download via HTTPS]
    E --> F[Check HTTP status and size]
    F --> G[Compare SHA-256]
    G --> H[Verify signature/format]
    H --> I[Remote verification PASS]
~~~

## 3. Identifying the Download URL and Identity

Before creating the verify job, confirm precisely:

1. Which registry received the published package or image?
2. What is the consumer download URL?
3. Is the version identified by tag, package version, or digest?
4. Can users download anonymously, or are credentials required?
5. Are the credentials read-only with appropriate expiration/rotation?
6. Does the URL redirect to a CDN or object storage, and is TLS fully verified?

For GitLab Generic Package Registry, the URL format is:

~~~text
https://gitlab.example.com/api/v4/projects/<project-id>/packages/generic/<package-name>/<package-version>/<file-name>
~~~

Within a pipeline, you can construct the URL using predefined variables:

~~~bash
PACKAGE_URL="$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-service/$CI_COMMIT_TAG/app.jar"
~~~

This example uses release tag `v1.4.0` as the package version. Choose a stable versioning convention such as semantic versioning, and avoid tags containing `/` unless dedicated URL encoding is handled.

### Package Download Permissions

If the package registry allows public access, the verify job can download without a token. For private packages, use a read-only package registry credential, such as a GitLab Deploy Token with scope `read_package_registry`.

Store the token in a CI/CD variable like `PACKAGE_READ_TOKEN`, marked masked and protected appropriately for release pipelines. With a Deploy Token, GitLab accepts the token via the `DEPLOY-TOKEN` header. Never use a write-capable or admin token solely to test downloads.

Example download command:

~~~bash
curl --fail --show-error --location \
  --header "DEPLOY-TOKEN: $PACKAGE_READ_TOKEN" \
  --output downloaded-app.jar \
  "$PACKAGE_URL"
~~~

If the package is public, omit the auth header. Never log tokens, authorization headers, or URLs containing credentials. Never pass `curl -k`/`--insecure` to skip TLS verification; install the proper CA certificate on the Runner if an internal CA is used.

## 4. Validating the HTTP Response and Downloaded Content

The download command should:

- Fail on HTTP 4xx/5xx responses with `--fail`.
- Surface technical errors with `--show-error`.
- Follow legitimate redirects with `--location`.
- Write the response body to a separate file with `--output`.
- Bound retries and timeouts for transient network errors.

Example:

~~~bash
curl --fail --show-error --location \
  --connect-timeout 10 \
  --max-time 120 \
  --retry 4 \
  --retry-delay 2 \
  --retry-connrefused \
  --output downloaded-app.jar \
  "$PACKAGE_URL"
~~~

`--retry` handles transient connection errors and responses such as HTTP 408, 429, or 5xx. Never retry indefinitely. HTTP 401/403 usually indicates authentication/authorization failures; HTTP 404 may indicate a wrong URL or a package not yet visible. Retry 404 only if the registry has documented eventual-consistency behavior, and always enforce max retry counts and timeouts.

You can record the status code and file size without printing content:

~~~bash
HTTP_CODE="$(curl --silent --show-error --location \
  --output downloaded-app.jar \
  --write-out '%{http_code}' \
  "$PACKAGE_URL")"

test "$HTTP_CODE" = "200"
test -s downloaded-app.jar
wc -c downloaded-app.jar
~~~

In an actual pipeline, add any required authentication header to the same `curl` command. `test -s` verifies the file is non-empty; `wc -c` logs the byte size to cross-check against release metadata or expected bounds.

Do not rely solely on `Content-Type`: many registries return `application/octet-stream` for all packages. Verify the contents according to the product's actual format.

## 5. Verifying SHA-256 Checksums

Checksums detect content altered or corrupted during upload/download. The expected digest should be generated from the original file during build/packaging and passed to the verify job via an internal pipeline artifact.

Generate checksum:

~~~bash
sha256sum app.jar > app.jar.sha256
~~~

After downloading from the registry, recompute the checksum and compare:

~~~bash
EXPECTED_SHA="$(cut -d ' ' -f 1 app.jar.sha256)"
ACTUAL_SHA="$(sha256sum downloaded-app.jar | cut -d ' ' -f 1)"
test "$EXPECTED_SHA" = "$ACTUAL_SHA"
~~~

Or if the checksum file sits beside the downloaded file in the same directory:

~~~bash
sha256sum --check app.jar.sha256
~~~

Important distinctions:

- If both the package and checksum file are fetched from the same endpoint, the checksum primarily detects accidental transit or storage corruption. If the endpoint is compromised and both files are swapped, an attacker can replace the checksum as well.
- When obtaining the expected digest from a trusted build job/artifact or an independent release system, the comparison verifies that the package registry serves the exact bytes that were built.
- When needing to prove release provenance against an adversary, verify a signature using an independently trusted public key or identity.

SHA-256 does not encrypt content and does not itself prove who created the file. It is a hash function for integrity checking; authenticity requires signatures or a trusted channel for distributing digests.

## 6. Verifying Digital Signatures

For critical packages, the release workflow may produce digital signatures for the file or checksum. The verify job downloads both the artifact and signature, then verifies them using an independently managed public key or trust identity.

Example with GPG:

~~~bash
gpg --batch --verify app.jar.asc downloaded-app.jar
~~~

Example with Sigstore Cosign:

~~~bash
cosign verify-blob \
  --key cosign.pub \
  --signature app.jar.sig \
  downloaded-app.jar
~~~

These commands assume signatures were created during the release process and the public key/certificate policy is trusted in the verify environment. Never download the public key from the same package endpoint and blindly trust it; if the endpoint is compromised, the key and signature could be replaced alongside the file. Store public keys in a controlled trust store, or verify identity/issuer per your organization's Sigstore policy.

When using KMS or HSM, private keys should reside inside the managed signing service; the pipeline only requests signing under an authorized identity. Never store private signing keys in repositories, artifacts, or long-lived environment variables.

## 7. Checking Product Structure and Usability

After downloading and verifying the digest, confirm the file has the expected format and is usable by consumers:

| Product | Basic Check |
| --- | --- |
| JAR | `unzip -t app.jar` or run an appropriate smoke command |
| ZIP | `unzip -t app.zip` |
| TAR.GZ | `tar -tzf app.tar.gz` |
| Debian package | `dpkg-deb --info app.deb` and inspect metadata |
| RPM package | `rpm -qpi app.rpm` |
| Container image | Pull image by digest and inspect manifest/config |
| Helm chart | `helm pull` and `helm lint`/inspect package |

Structural checks confirm only that the file can be read at the format level. A JAR can be a valid ZIP while the application still lacks configuration or fails to start. For critical releases, add a smoke test in an environment close to deployment—such as starting the application with test config and querying its health endpoint.

## 8. Verifying Container Images by Digest

Container images are commonly tagged like `v1.4.0`, yet tags can be updated to point to a different image. The digest is the content identifier of the manifest and is better suited for verifying the exact released image.

The workflow should:

1. Build and push the image.
2. Record the digest from the build/push output or registry metadata.
3. Pull the image from the registry on an independent Runner by digest.
4. Compare the retrieved digest against the digest saved during publishing.
5. Run a smoke test on the digest-pulled image.

Example consumer commands:

~~~bash
docker pull registry.example.com/team/my-service@sha256:<expected-digest>
docker image inspect registry.example.com/team/my-service@sha256:<expected-digest>
~~~

Do not rely solely on mutable tags as proof. Record the release tag so users can easily find it, but deployment and verification should reference the verified digest.

## 9. Example GitLab Pipeline: Publish and Re-Download a Generic Package

The example below builds a JAR, generates a SHA-256 checksum, uploads to the GitLab Generic Package Registry, and re-downloads the package from a Runner tagged `remote-verifier`. The verify job receives the expected checksum from the packaging job's artifact, while downloading the JAR itself from the registry URL.

~~~yaml
stages:
  - build
  - package
  - publish
  - verify

build-app:
  stage: build
  image: eclipse-temurin:17-jdk
  script:
    - ./gradlew --no-daemon clean build
  artifacts:
    paths:
      - build/libs/my-service.jar
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG'

package-release:
  stage: package
  image: alpine:3.20
  needs:
    - job: build-app
      artifacts: true
  before_script:
    - apk add --no-cache coreutils
  script:
    - mkdir -p out
    - cp build/libs/my-service.jar out/app.jar
    - sha256sum out/app.jar > out/app.jar.sha256
  artifacts:
    paths:
      - out/app.jar
      - out/app.jar.sha256
    expire_in: 1 week
  rules:
    - if: '$CI_COMMIT_TAG'

publish-package:
  stage: publish
  image: alpine:3.20
  needs:
    - job: package-release
      artifacts: true
  before_script:
    - apk add --no-cache curl
  script:
    - PACKAGE_URL="$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-service/$CI_COMMIT_TAG/app.jar"
    - curl --fail --show-error --location --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file out/app.jar "$PACKAGE_URL"
  rules:
    - if: '$CI_COMMIT_TAG'

verify-published-package:
  stage: verify
  image: alpine:3.20
  tags:
    - remote-verifier
  needs:
    - job: package-release
      artifacts: true
    - job: publish-package
      artifacts: false
  before_script:
    - apk add --no-cache curl coreutils unzip
  script:
    - mkdir -p downloaded
    - PACKAGE_URL="$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-service/$CI_COMMIT_TAG/app.jar"
    - |
      if [ -n "$PACKAGE_READ_TOKEN" ]; then
        curl --fail --show-error --location --connect-timeout 10 --max-time 120 --retry 4 --retry-delay 2 --retry-connrefused --header "DEPLOY-TOKEN: $PACKAGE_READ_TOKEN" --output downloaded/app.jar "$PACKAGE_URL"
      else
        curl --fail --show-error --location --connect-timeout 10 --max-time 120 --retry 4 --retry-delay 2 --retry-connrefused --output downloaded/app.jar "$PACKAGE_URL"
      fi
    - EXPECTED_SHA="$(cut -d ' ' -f 1 out/app.jar.sha256)"
    - ACTUAL_SHA="$(sha256sum downloaded/app.jar | cut -d ' ' -f 1)"
    - test "$EXPECTED_SHA" = "$ACTUAL_SHA"
    - unzip -t downloaded/app.jar
    - echo "Remote package download, checksum and archive checks passed."
  rules:
    - if: '$CI_COMMIT_TAG'
~~~

Items to adapt before using:

- `build/libs/my-service.jar` must match the actual filename generated by Gradle.
- `my-service` is an illustrative package name; `CI_COMMIT_TAG` is the package version.
- The `remote-verifier` tag must target a Runner on a separate host or network zone reflecting the consumer perspective.
- If the package is private, create `PACKAGE_READ_TOKEN` as a Deploy Token scoped strictly to `read_package_registry`, enable masked/protected, and restrict it to release pipelines.
- If the package is public and the registry allows anonymous downloads, the token can be omitted.
- If signature verification is required, add steps to download the signature and verify it with an independently managed public key/trust policy.

The verify job draws from two sources: the expected checksum passed from `package-release` via GitLab artifacts, and the JAR file freshly downloaded from the Generic Package Registry. This confirms the registry serves the exact bytes that were packaged. If the verify job merely checked `out/app.jar`, it would not be performing remote verification.

## 10. Retries, Consistency, and Multi-Point Checks

Some publishing systems need a brief interval before a package becomes visible on read endpoints or CDNs. Where eventual consistency is a known system characteristic, retry with finite attempt counts and timeouts.

Do not handle all errors the same way:

| Error | Handling |
| --- | --- |
| DNS/network timeout or connection refused | Retry with limits, then report an infrastructure failure |
| HTTP 429 or 5xx | Retry honoring `Retry-After` if present, or with bounded backoff |
| HTTP 401 | Check credentials, token expiry, or headers |
| HTTP 403 | Check read permissions, visibility, and policies |
| HTTP 404 | Verify URL/version; retry only if the registry has known package propagation latency |
| HTTP 200 but wrong checksum | Fail immediately, preserve evidence, and investigate content/registry |
| Invalid signature | Fail immediately; never bypass or retry hoping it passes |

For releases, a single successful download may not represent every distribution region. When high availability is required, test from multiple Runners or network zones. Record the endpoint, response latency, status code, file size, digest, and verification region to aid investigations.

## 11. Protecting Credentials and Verification Evidence

- Use a dedicated read-only token with minimal scopes and an appropriate expiry.
- Do not grant publish tokens to verify jobs that only need to download.
- Never print tokens, HTTP authorization headers, or secret contents to logs.
- Never disable TLS certificate verification.
- Retain only necessary logs, checksums, signature statuses, and metadata; never store credentials.
- Do not save downloaded packages or sensitive data as artifacts unless there is a clear requirement.
- Restrict access to job logs and artifacts according to release policies.
- Store the digest and verification outcome in release metadata or audit records.

If checksums mismatch or signatures fail, halt the release and preserve essential metadata. Never overwrite the expected checksum with a checksum downloaded from the suspect endpoint.

## 12. Troubleshooting Remote Verification

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Upload succeeds but download returns 404 | Wrong package name/version/file path or package not yet visible | Compare upload/download URLs and package metadata in the registry |
| HTTP 401 | Missing token or wrong/expired token | Check token type and supported header |
| HTTP 403 | Token lacks `read_package_registry` or package access is restricted | Check Deploy Token scopes and project access permissions |
| HTTP 200 but abnormally small file | Response body may be an HTML page or error payload | Inspect file size, checksum, and archive format |
| Checksum mismatch | Uploaded file differs from built file, registry serves wrong content, or expected artifact is wrong | Compare digests at package, upload, and download stages |
| TLS certificate error | Runner lacks CA certificate or TLS proxy is misconfigured | Install the proper CA and inspect certificate chain; never use `--insecure` |
| Only internal Runner can download | Firewall, DNS, proxy, or visibility differences | Test from the consumer network zone and verify routing |
| Container tag points to a different digest | Mutable tag was updated or pushed by mistake | Pull and deploy by digest; compare against the release digest |
| Signature invalid | Wrong public key, mismatched signature file, or tampered artifact | Check trust store, key ID, signature, and artifact digest |

When investigating, record status codes, credential-scrubbed URLs, response times, file sizes, and digests. Never log headers containing tokens or sensitive package contents.

## 13. Practice Exercise

Create a test release with a JAR or ZIP package. In the package job, generate a SHA-256 checksum file and save both the package and checksum as artifacts. In the publish job, upload the package to the Generic Package Registry using `CI_JOB_TOKEN`.

Create a `verify-published-package` job routed to a Runner on a different host. Have this job read the expected checksum from the internal artifact, but download the package from the registry URL using a dedicated read-only credential or anonymous access if applicable. Verify the HTTP response, non-empty file, SHA-256 hash, and archive structure.

Next, test failure scenarios on a lab branch: specify a wrong package version to trigger 404, omit the token to test 401/403, download the wrong file to trigger a checksum mismatch, and supply an incorrect public key to fail signature verification. Confirm each fault fails the verify job with a clear message.

Finally, run verification from a Runner in a different network zone from the publisher. Record the endpoint, Runner/tag, status code, size, digest, download duration, and format/signature results. Mark the release ready only when remote verification meets all defined criteria.

## References

- [GitLab Docs: Generic packages](https://docs.gitlab.com/user/packages/generic_packages/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: Deploy tokens](https://docs.gitlab.com/user/project/deploy_tokens/)
- [curl: Retry behavior](https://curl.se/docs/manpage.html#--retry)
- [Cosign: Verify a blob](https://docs.sigstore.dev/cosign/verifying/verify/)

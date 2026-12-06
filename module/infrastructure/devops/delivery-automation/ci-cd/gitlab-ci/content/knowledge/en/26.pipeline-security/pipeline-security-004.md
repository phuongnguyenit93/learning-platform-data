# Risks from Unpinned Includes, Downloaded Scripts, and Images

A GitLab CI/CD pipeline is executable code that can access the repository, CI/CD variables, package registries, cloud accounts, and deployment environments depending on configuration. Therefore, changes in `.gitlab-ci.yml`, included configuration files, scripts downloaded from the Internet, or container images can alter the behavior of the entire pipeline. If a dependency source is replaced without the team noticing, the pipeline can execute malicious code with the Runner's permissions.

Pipeline supply chain risks commonly appear in three places: configurations included from external sources, scripts downloaded during job execution, and images referenced by mutable tags. This lesson helps identify trust boundaries, pin dependency sources, verify integrity, and restrict execution permissions so unexpected changes cannot easily steal secrets or impact release environments.

## 1. Why Are Includes, Scripts, and Images Trust Boundaries?

A pipeline can depend on many components outside the repository:

- YAML files included from another project, external URL, or CI/CD component.
- Shell scripts, binaries, or tools downloaded from URLs in `script`/`before_script`.
- Container images and service images pulled from registries.
- Templates, actions, or packages published by other teams.
- Runner images, helper images, and tools installed dynamically during job execution.

Each component can execute commands or modify the job environment. An included YAML file can add jobs, alter `workflow`, declare variables, replace `default:image`, add `before_script`, or trigger other pipelines. A downloaded script can read environment variables and send credentials externally. An untrusted image can execute an entrypoint before `script` commands and access any data the job is allowed to read.

Therefore, the security question is not just "Is the URL reachable?" but also:

1. Who controls the content at that source?
2. Which version is being used?
3. Can the content change without modifying the current repository?
4. How do you verify that the received content matches what was reviewed?
5. With what permissions does that code run, and what secrets can it read?
6. If the source is compromised, what is the maximum blast radius?

## 2. Understanding Include Types in GitLab CI/CD

GitLab supports several ways to compose pipeline configurations:

| Include type | Configuration source | Risk to control |
| --- | --- | --- |
| `include:local` | File in the same repository and commit | Changes to the file in a branch/MR can alter pipeline behavior |
| `include:project` | File from another GitLab repository | Referenced branches or tags can move; project access permissions affect retrieval |
| `include:remote` | External HTTP(S) URL | Content at the URL can be modified, redirected, or compromised |
| `include:template` | Template provided by GitLab | Requires understanding the template and the behavior of your GitLab version |
| `include:component` | Published CI/CD component | Component version and release process must be trustworthy |

Include is not a sandbox. GitLab merges included configurations into the overall pipeline configuration. An included configuration can add jobs and global settings; local configuration can also override some values on key collisions. Thus, an untrusted include can modify other jobs or behaviors in the pipeline.

An include can itself include further files. When reviewing, inspect the entire nested dependency chain, not just the first `include` line in `.gitlab-ci.yml`.

## 3. Risks of Including from Mutable Branches or Tags

Example:

~~~yaml
include:
  - project: platform/ci-templates
    ref: main
    file: /templates/java-build.yml
~~~

If `main` changes, the next pipeline can receive different contents even without a new commit in the application repository. Tags can also be deleted and recreated if repository policy does not protect tags. This creates a dependency that can change over time.

For shared configurations from other projects, prefer immutable references using a full commit SHA:

~~~yaml
include:
  - project: platform/ci-templates
    ref: 8f3c2a1b4d5e6f708192a3b4c5d6e7f8091a2b3c
    file: /templates/java-build.yml
~~~

A full SHA ensures the pipeline always fetches the exact same revision of the included file. It does not prove that revision is safe; the team still needs to review source code, maintainer permissions on the template project, and the release process.

If you must use a version tag, protect release tags via creation/deletion permissions, review processes, and policies forbidding overwriting published versions. For critical templates, record the corresponding commit SHA in documentation or release metadata for traceability.

## 4. Risks from `include:remote`

`include:remote` fetches YAML over a URL. If the URL points to a default branch, an unversioned filename, or a replaceable endpoint, the pipeline can receive new configuration without any change in the application repository.

Risky example:

~~~yaml
include:
  - remote: https://example.com/ci/shared-pipeline.yml
~~~

An HTTPS URL protects the connection to a server authenticated by TLS; it does not guarantee the content at that URL is the reviewed version. The server owner, storage account, DNS, CDN, or content deployment process could be compromised.

Controls:

- Prefer `include:project` with a pinned commit SHA when the source can be stored in GitLab.
- If using an external URL, use an immutable versioned URL and manage write permissions on the hosting server.
- On GitLab versions supporting `include:remote:integrity`, declare the SHA-256 of the remote content in Subresource Integrity format.
- Review the downloaded YAML content and any nested includes.
- Use CI Lint or the merged configuration view to inspect the final configuration.
- Monitor upstream changes and update dependencies through an intentional review process.

Example integrity syntax:

~~~yaml
include:
  - remote: https://example.com/ci/releases/pipeline-v3.yml
    integrity: 'sha256-<base64-encoded-sha256>'
~~~

The `integrity` value is the Base64-encoded SHA-256 of the remote content prefixed with `sha256-`. It must be generated from the exact bytes of the included file. If the content changes, the hash no longer matches and GitLab rejects the include. This feature depends on the GitLab version; verify that your self-managed version supports the `integrity` field.

Integrity detects when content differs from the pinned digest, but it does not assess whether the content is safe. If a reviewer approves a malicious file and pins its hash, the check still passes.

## 5. Risks When Includes Can Alter Job Behavior

An included file can add or modify:

- `workflow:rules`, causing pipelines to be created under different conditions.
- `default:image`, `before_script`, or `after_script` applied across many jobs.
- Jobs with access to protected variables or deployment environments.
- `rules`, `needs`, `trigger`, or `environment` of existing jobs.
- Cache/artifact paths, runner tags, or executed shell commands.

When two configurations declare the same job key, GitLab merges them according to CI/CD merge rules. Do not assume an included file is merely a library adding independent jobs. Check the merged YAML to see what commands each final job executes, what image it uses, and which variables it receives.

For example, a shared template might add `before_script`:

~~~yaml
default:
  before_script:
    - ./ci/prepare-environment.sh
~~~

If this script is modified in the template project, every project including the updated revision can run the new commands. For templates with access to secrets, even a small change in `before_script` can impact many projects.

Treat changes to `.gitlab-ci.yml`, `.gitlab/ci/` directories, pipeline-invoked scripts, and template projects as security-sensitive code changes. Use CODEOWNERS, protected branches, and required approvals to mandate review by responsible owners for these paths.

## 6. Risks from Scripts Downloaded During Job Execution

A dangerous pattern is downloading a script and executing it directly:

~~~bash
curl -fsSL https://example.com/install.sh | bash
~~~

This pattern combines download and execution in one command. Reviewers cannot easily inspect the exact bytes that will run; the URL may return different content between runs; redirect errors or a compromised source can inject unwanted code into the job. The script runs with the permissions of the user executing the Runner and can read environment variables supplied to the job.

Similar risky patterns include:

- `wget -qO- URL | sh`
- Downloading binaries from URLs without versions or checksums.
- Downloading and executing scripts from a `main`/`master` branch.
- Installing unpinned packages during builds.
- Running installers from an unverified registry or package repository.

Do not execute downloaded code before knowing its contents and origin. If you must use a script outside the repository, download it to a file, verify its source and digest/signature, and only then execute the verified file.

## 7. A Safer Script Download Pattern

A basic workflow:

1. Choose a version-specific URL using HTTPS.
2. Download the file to a temporary path; do not pipe directly to a shell.
3. Use an expected checksum obtained from a trusted release channel.
4. Compare the checksum before running.
5. Execute the exact verified file.
6. Restrict user permissions and secrets present in the job.

Example:

~~~bash
set -eu

SCRIPT_URL="https://downloads.example.com/tools/release-2.4.1/deploy.sh"
EXPECTED_SHA256="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

curl --fail --show-error --location \
  --proto '=https' --tlsv1.2 \
  --connect-timeout 10 --max-time 60 \
  --output deploy.sh \
  "$SCRIPT_URL"

printf '%s  %s\n' "$EXPECTED_SHA256" deploy.sh | sha256sum --check -
chmod 500 deploy.sh
./deploy.sh
~~~

`EXPECTED_SHA256` in the example is an illustrative string; replace it with the actual digest obtained from release metadata or an independently verified distribution channel. Do not download both the script and the checksum from the same untrusted endpoint and treat that as origin verification, because an attacker can replace both.

A checksum confirms the content matches an expected digest. If you need to prove who published the file, verify a digital signature using an independently trusted public key or identity. Keep and execute the exact verified file; do not re-download the URL a second time after verification because the bytes could change.

## 8. How Checksum Verification and Signatures Differ

| Mechanism | Confirms | Does not confirm on its own |
| --- | --- | --- |
| HTTPS/TLS | Connection to a server with a valid certificate per trust store | That the file was published by the expected owner or is non-malicious |
| SHA-256 checksum | File has the same content as the expected digest | Who created the digest or who published the file |
| Digital signature | Content was signed by a private key/identity matching trust policy | That content has no bugs or dangerous behavior |
| Pin commit SHA | Include fetches the exact revision from the repository | That the revision was reviewed or is safe |
| Pin image digest | Registry returns the exact referenced image manifest/content | That the image contains no vulnerabilities or malware |

Expected digests and public keys must come from a channel with appropriate trust. If compromising a single account or endpoint allows replacing both the file and the verification material, verification is no longer independent.

## 9. Risks from Unpinned Container Images

A declaration like:

~~~yaml
image: node:latest
~~~

does not freeze the image over time. The `latest` tag can point to a different image when the publisher updates it. Version tags such as `node:22` can also be updated for patches or build changes. Consequently, two pipelines running the same commit at different times can receive different bytes.

An image can contain:

- An entrypoint or shell script that runs before `script` commands.
- Vulnerable binaries, package managers, and libraries.
- Tampered tools or embedded malware.
- A high-privilege default user.
- CA certificates, SSH clients, or tools capable of reading data inside the job.

Pin images by digest to freeze their contents:

~~~yaml
build:
  image: node:22.12.0-alpine3.20@sha256:<image-manifest-digest>
  script:
    - npm ci
    - npm test
~~~

Replace `<image-manifest-digest>` with the actual digest retrieved from the registry and verified according to your release process. For multi-platform images, a digest can reference a manifest list/index; verify the Runner architecture and actual platform image to avoid unexpected differences.

Apply the same principle to:

- `default:image`.
- Per-job `image`.
- `services` such as PostgreSQL, Redis, or Docker-in-Docker.
- Images used in scan, deploy, or release jobs.
- Images for jobs in child/downstream pipelines.

## 10. Digest Pinning Does Not Replace Patch Management

Pinning digests ensures reproducibility and prevents tags from silently changing content, yet it also preserves known vulnerabilities if the team fails to update. You need a process to track new images, evaluate CVEs, bump digests, run tests, and release reviewed changes.

An image management lifecycle should include:

1. Selecting trusted registries and publishers.
2. Retrieving digests from official manifests or synchronized internal registries.
3. Verifying provenance/signatures if provided by the publisher.
4. Scanning images according to organizational policy.
5. Pinning digests in pipeline configuration.
6. Periodically creating tested and reviewed updates to bump digests.
7. Recording image digests in build/release metadata.

Do not automatically swap production digests solely because a new tag exists. Nor should you keep old digests indefinitely; maintain an update schedule and prioritize critical vulnerabilities.

## 11. Risks from Images and Runners Combined with Secrets

Images and scripts running in a job can read environment variables provided by GitLab to the job. If a job receives deploy tokens, cloud credentials, or signing keys, any code executing inside the job can potentially access those values depending on how credentials are provided.

Mitigations:

- Never supply production secrets to jobs running untrusted source code or includes.
- Use protected variables only on protected refs and control pipeline execution permissions.
- Retrieve secrets only in jobs that genuinely need them; do not place secrets in global variables.
- Use external secrets/OIDC or short-lived credentials instead of long-lived access keys.
- Scope tokens tightly, e.g., read-only for one package or deploy-only to one environment.
- Do not pass secrets to child/multi-project pipelines without explicit requirements and controls.
- Do not enable debug tracing in jobs with secrets without evaluating variable exposure risks.
- Do not print the entire environment, command headers, or credential file contents to logs.

Masked variables help redact certain values in logs, but do not stop malicious code from reading and sending those values over the network. Masking is an accidental-leak reduction measure, not a sandbox.

## 12. Protecting Runners from Untrusted Pipeline Code

Runners are where job code actually executes. If multiple projects or pipelines of differing trust levels share a Runner, a job may attempt to access files, processes, the Docker socket, or leftover credentials on the host depending on executor and configuration.

Operational principles:

- Use dedicated Runners for sensitive workloads or projects with different trust levels.
- Prefer ephemeral/isolated Runners for jobs running code from merge requests or forks.
- Avoid shared Shell executors for untrusted code because jobs can run directly on the host.
- Do not mount the Docker socket or enable privileged mode unless a job genuinely requires it.
- If Docker-in-Docker is needed, restrict Runners and usage permissions; pin service images and review privileged configuration.
- Restrict network egress so jobs can access only required registries, package hosts, and APIs.
- Clean workspaces and temporary credentials after jobs; do not reuse sensitive data across jobs in different trust boundaries.
- Use runner tags for routing, but do not treat tags as an independent authorization mechanism.

With the Kubernetes executor, control service accounts, namespaces, RBAC, network policies, pod security contexts, and mount permissions. A job pod can provide better isolation than a shared host, yet overly permissive settings can still allow a job to access the cluster.

## 13. Protecting Pipeline Files and Review Processes

Pipeline files are executable code. The following paths should be placed under security review scope:

- `.gitlab-ci.yml` and locally included YAML files.
- `.gitlab/ci/` or directories holding scripts invoked by jobs.
- Install, deploy, release, and cleanup scripts.
- Files managing image digests, dependency versions, and checksums.
- Projects storing CI templates or CI/CD components used across many projects.

Configure CODEOWNERS for these paths and require approval from maintainers knowledgeable in pipelines/security. Protect release branches and template tags; restrict direct pushes; enable reviews for changes to includes, runner tags, protected environments, and secrets.

When reviewing a merge request, do not read only the `.gitlab-ci.yml` diff. Open the merged configuration to inspect the complete configuration after includes, look for nested includes, and verify whether final jobs change `image`, `script`, `before_script`, `rules`, `trigger`, `environment`, or runner tags.

## 14. Example Pipeline Configuration with Pinned Dependencies

The following example illustrates including from an internal project by commit SHA, pinning an image by digest, and verifying a downloaded script's checksum before execution:

~~~yaml
include:
  - project: platform/ci-templates
    ref: 8f3c2a1b4d5e6f708192a3b4c5d6e7f8091a2b3c
    file: /templates/base-java.yml

stages:
  - verify

verify-release-tool:
  stage: verify
  image: eclipse-temurin:17-jdk@sha256:<verified-image-digest>
  variables:
    GIT_STRATEGY: fetch
  script:
    - |
      set -eu
      TOOL_URL="https://downloads.example.com/release-tool/2.4.1/release-tool.sh"
      TOOL_SHA256="<verified-sha256>"
      curl --fail --show-error --location \
        --proto '=https' --tlsv1.2 \
        --output release-tool.sh "$TOOL_URL"
      printf '%s  %s\n' "$TOOL_SHA256" release-tool.sh | sha256sum --check -
      chmod 500 release-tool.sh
      ./release-tool.sh --version
    - ./gradlew --no-daemon test
  rules:
    - if: '$CI_COMMIT_BRANCH'
~~~

`<verified-image-digest>` and `<verified-sha256>` are placeholders and must be replaced with actual verified digests before use. The internal template also needs review, and the commit SHA must belong to an approved revision. This job only demonstrates tool verification; do not grant production credentials to a job meant only for verifying dependencies.

If your GitLab instance supports `include:remote:integrity`, you can use a remote URL with an integrity pin instead of a project include. In that case, compute the exact byte hash and review the remote content before committing.

## 15. Inspecting Merged Configurations and Dependency Sources

Before merging pipeline changes:

1. Run CI Lint to catch syntax and configuration errors.
2. Inspect the merged YAML/configuration to see the result after includes are combined.
3. List all direct and nested includes; identify owners, refs, and mutability.
4. Inspect downloaded script URLs, versions, checksums/signatures, and redirects.
5. Check whether images and service images are pinned by digest.
6. Verify Runners/executors, privileged mode, Docker socket, and network egress.
7. Verify which jobs receive secrets and why those jobs are trusted.
8. Run a test pipeline with low privileges before granting release permissions.

CI Lint confirms the configuration is valid according to the parser and GitLab rules; it does not prove included content, scripts, or images are safe. Security reviews must still check sources, permissions, and executed content.

## 16. Responding When an Include, Script, or Image Source Is Compromised

If a pipeline dependency shows signs of having been tampered with:

1. Halt affected pipelines/releases and prevent new pipelines from continuing to use the affected source.
2. Pin includes back to a verified revision or remove the dependency from configuration.
3. Replace downloaded scripts with verified versions; do not re-run the suspicious URL.
4. Replace image digests with verified images from trusted sources.
5. Identify pipelines, jobs, projects, and environments that used the dependency during the affected window.
6. Inspect job logs, network egress, artifacts, release metadata, and audit events to determine behavior.
7. Revoke/rotate tokens, deploy credentials, cloud keys, or signing credentials that the jobs could have read.
8. Rebuild and re-release from clean sources; preserve evidence and document the incident.

Do not merely change the tag or URL and treat the incident as closed. If malicious code ran in a job with secrets, treat those credentials as compromised and rotate them per organizational procedure.

## 17. Quick Checklist

| Item | Verification question |
| --- | --- |
| Project includes | Are full commit SHAs pinned and source projects reviewed? |
| Remote includes | Does the URL use an immutable version and SHA-256 integrity if supported? |
| Component includes | Are component versions protected and release processes reviewed? |
| Nested includes | Have all nested includes been inspected? |
| Merged configuration | Have the final configuration and merged/overridden jobs been inspected? |
| Downloaded scripts | Are scripts downloaded to files and verified by digest/signature before execution? |
| Container images | Are `image` and `services` pinned by digest? |
| Runner | Do jobs run on Runners in the right trust boundary without excess permissions? |
| Secrets | Do only trusted jobs receive necessary credentials? |
| Review | Do pipeline/template changes have appropriate CODEOWNERS and approvals? |
| Recovery | Can affected pipelines be identified and credentials rotated? |

## 18. Practice

Create a lab project containing `.gitlab-ci.yml` and a separate project containing a CI template. First, include the template via branch `main`, run the pipeline twice after modifying the template, and observe that configuration can change even though the application project did not change. Next, pin the include by full commit SHA, edit the template branch, and confirm the pipeline still uses the pinned revision.

Create a lab script file on a test download server. Download the file with `curl`, compute SHA-256, and record the expected digest from an independent channel. Intentionally alter the script contents while keeping the expected digest; verify `sha256sum --check` fails and the script is not executed. Do not use a script with access to real credentials in this exercise.

Next, use a lab image with a mutable tag and observe the image digest across two pulls. Pin the image by digest and verify the exact same content is used. Repeat with a service image to check `services` as well.

Finally, open the merged configuration, list nested includes, inspect Runner tags, and verify test jobs do not receive protected variables or deploy permissions. Document sources, refs/digests, integrity check results, Runner permissions, and changes requiring approval before introducing the configuration into a release pipeline.

## References

- [GitLab Docs: CI/CD YAML syntax — include](https://docs.gitlab.com/ci/yaml/#include)
- [GitLab Docs: CI/CD components](https://docs.gitlab.com/ci/components/)
- [GitLab Docs: CI/CD configuration and merged YAML](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab Docs: Secure your CI/CD](https://docs.gitlab.com/ci/pipeline_security/)
- [GitLab Docs: Docker image configuration](https://docs.gitlab.com/ci/docker/using_docker_images/)
- [GitLab Docs: Runner security](https://docs.gitlab.com/runner/security/)
- [Docker Docs: Image digests](https://docs.docker.com/dhi/core-concepts/digests/)

# Tracing artifact provenance by commit, pipeline, and job

A build file named merely `application.tar.gz` is not enough to answer critical questions during inspection or release: which commit produced the file, which pipeline ran, which job created it, and whether the file's contents changed after the build. GitLab stores job artifact metadata and provides CI/CD variables to link outputs to a specific project, commit, pipeline, and execution. We can embed a provenance manifest alongside a checksum inside the artifact so this information travels with the file when downloaded or moved to other environments.

This lesson belongs to the **Artifacts and Reports** chapter of module **Practical GitLab CI/CD Pipeline Design with .gitlab-ci.yml**. Learners will build an end-to-end traceability chain from source code to artifacts, use GitLab predefined variables, generate a manifest and SHA-256 checksum, pass artifacts between jobs, look up artifacts by job ID, and choose appropriate retention durations.

## 1. What information belongs in artifact provenance?

Provenance describes where an artifact originated and which processing steps it went through. In a GitLab pipeline, the basic traceability chain can be represented as follows:

```mermaid
flowchart LR
    A[Project] --> B[Commit SHA]
    B --> C[Pipeline ID]
    C --> D[Build job ID]
    D --> E[Artifact archive]
    E --> F[Checksum and provenance manifest]
    E --> G[Test job]
    G --> H[Deploy job]
```

Each link answers a question:

- **Project:** which repository does the artifact belong to?
- **Commit:** which exact source code was built?
- **Pipeline:** which CI/CD run produced the output?
- **Job:** which job performed the build and uploaded the artifact?
- **Artifact:** which files were stored, what is their size, and what is their retention period?
- **Checksum:** do the file contents match the recorded build?
- **Subsequent jobs:** which exact build job's artifact did the test and deploy jobs use?

A single commit can be built multiple times. For instance, the same commit `a1b2c3...` might run a pipeline on push, be re-run manually, or run on a schedule. Therefore, recording only the commit SHA is not enough to identify a specific artifact. Pipeline ID and job ID are also needed.

## 2. GitLab variables used for traceability

GitLab provides predefined variables so jobs can record execution details. The variables below are useful for a provenance manifest:

| Variable | Meaning | Role in traceability |
|---|---|---|
| `CI_PROJECT_ID` | Unique project ID on the GitLab instance | Identifies project |
| `CI_PROJECT_PATH` | Namespace/project path | Human-readable repository identifier |
| `CI_PROJECT_URL` | Project URL | Link back to source code location |
| `CI_COMMIT_SHA` | Full SHA of the built commit | Exact source revision identifier |
| `CI_COMMIT_SHORT_SHA` | Shortened prefix of commit SHA | Convenient filename or display label |
| `CI_COMMIT_REF_NAME` | Branch or tag name of the pipeline | Ref context at runtime |
| `CI_COMMIT_TAG` | Tag name if pipeline was created from a tag | Identifies tag-based releases |
| `CI_PIPELINE_SOURCE` | Pipeline trigger source, e.g., push, schedule, web, or merge request | Explains why the pipeline was created |
| `CI_PIPELINE_ID` | Unique pipeline ID on the GitLab instance | Identifies a single run |
| `CI_PIPELINE_IID` | Sequential pipeline number within the project | Human-readable project-scoped number |
| `CI_PIPELINE_URL` | Pipeline details page URL | Opens the entire execution flow |
| `CI_JOB_ID` | Unique job ID | Identifies the execution that created the artifact |
| `CI_JOB_NAME` | Job name | Identifies the task that built the artifact |
| `CI_JOB_URL` | Job details page URL | Opens producer logs and metadata |
| `CI_JOB_STARTED_AT` | Timestamp when the job started | Records creation time |
| `CI_JOB_IMAGE` | Image running the job, if a Docker image is declared | Records build environment |
| `CI_RUNNER_ID` | ID of the runner executing the job | Records builder |
| `CI_RUNNER_VERSION` | GitLab Runner version | Helps investigate environment differences |

Three identifiers must not be confused:

- `CI_COMMIT_SHA` identifies the **source revision**.
- `CI_PIPELINE_ID` identifies the **pipeline run**.
- `CI_JOB_ID` identifies the **specific job execution**.

`CI_PIPELINE_IID` is unique only within a single project, whereas `CI_PIPELINE_ID` is unique across the GitLab instance. When keeping records or integrating multiple projects, record both `CI_PROJECT_ID` and `CI_PIPELINE_ID`.

Branch or tag names can change over time; commit SHA is a more stable identifier for source code contents. Use the full SHA in manifests. Short SHAs should only be used for archive naming or convenient display.

## 3. What metadata does GitLab already store for job artifacts?

When a job declares `artifacts:paths`, GitLab stores the artifact archive linked to the job that uploaded it. The job details page displays status, logs, pipeline details, and download access for the artifact. From the pipeline list or project Artifacts page, authorized users can trace back to the job that produced an archive.

Minimal example:

```yaml
build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 14 days
```

`artifacts:name` sets the downloaded archive name. It supports CI/CD variables, so pipeline ID and job ID can be added to distinguish builds of the same commit:

```yaml
artifacts:
  name: "app-$CI_COMMIT_SHORT_SHA-pipeline-$CI_PIPELINE_ID-job-$CI_JOB_ID"
  paths:
    - dist/
  expire_in: 30 days
```

Archive names help operators recognize files quickly, but the name itself is not proof of provenance. A manifest inside the artifact together with GitLab's job metadata establishes a clear link between the file and its execution.

A job can create multiple artifact types, such as binaries in `artifacts:paths` and JUnit reports in `artifacts:reports`. Reports can be displayed or aggregated by GitLab by report type. If you need to check the provenance of individual files, explicitly record the report-producing job and corresponding pipeline; do not assume all reports are packaged like regular archives.

## 4. Generating a provenance manifest inside the artifact

A manifest is a metadata file accompanying the build product, such as `provenance.json`. It stores project, commit, pipeline, job, builder identifiers, and checksums. When the artifact is downloaded or moved to another environment, the manifest tells recipients which run produced the file.

Example structure:

```json
{
  "schema_version": 1,
  "project": {
    "id": "42",
    "path": "platform/payment-service",
    "url": "https://gitlab.example.com/platform/payment-service"
  },
  "source": {
    "commit_sha": "a1b2c3d4...",
    "ref_name": "main",
    "tag": null,
    "pipeline_source": "push"
  },
  "pipeline": {
    "id": "7812",
    "iid": "154",
    "url": "https://gitlab.example.com/platform/payment-service/-/pipelines/7812"
  },
  "producer": {
    "job_id": "9921",
    "job_name": "build_app",
    "job_url": "https://gitlab.example.com/platform/payment-service/-/jobs/9921",
    "image": "node:22-alpine",
    "runner_id": "7"
  },
  "artifact": {
    "file": "application.tar.gz",
    "sha256": "..."
  }
}
```

The values in the example only illustrate the structure. In real builds, the job must read them from the predefined variables of that run. Never hardcode a commit SHA or pipeline ID into a manifest file, because static values become outdated immediately on subsequent pipeline runs.

### Generating the manifest with Node.js

If the job already uses Node.js to build the application, you can use built-in `node:fs` and `node:crypto` modules to create JSON and compute SHA-256 without installing extra libraries:

```javascript
const fs = require('node:fs');
const crypto = require('node:crypto');

const artifactFile = 'application.tar.gz';
const sha256 = crypto
  .createHash('sha256')
  .update(fs.readFileSync(artifactFile))
  .digest('hex');

const env = (name) => process.env[name] || null;

const manifest = {
  schema_version: 1,
  project: {
    id: env('CI_PROJECT_ID'),
    path: env('CI_PROJECT_PATH'),
    url: env('CI_PROJECT_URL')
  },
  source: {
    commit_sha: env('CI_COMMIT_SHA'),
    short_sha: env('CI_COMMIT_SHORT_SHA'),
    ref_name: env('CI_COMMIT_REF_NAME'),
    tag: env('CI_COMMIT_TAG'),
    pipeline_source: env('CI_PIPELINE_SOURCE')
  },
  pipeline: {
    id: env('CI_PIPELINE_ID'),
    iid: env('CI_PIPELINE_IID'),
    url: env('CI_PIPELINE_URL')
  },
  producer: {
    job_id: env('CI_JOB_ID'),
    job_name: env('CI_JOB_NAME'),
    job_url: env('CI_JOB_URL'),
    started_at: env('CI_JOB_STARTED_AT'),
    image: env('CI_JOB_IMAGE'),
    runner_id: env('CI_RUNNER_ID'),
    runner_version: env('CI_RUNNER_VERSION')
  },
  artifact: {
    file: artifactFile,
    sha256
  }
};

fs.writeFileSync(
  'provenance.json',
  JSON.stringify(manifest, null, 2) + '\n'
);
```

In the manifest, the `tag` field may be `null` when the pipeline was not triggered from a tag. Similarly, some builder fields may be unavailable across all executors. Keeping unavailable fields as `null` keeps the JSON structure consistent and avoids guessing values.

The checksum is computed over `application.tar.gz` itself after packaging. If the file changes by even one byte, the recomputed SHA-256 will differ. The manifest must be generated after the artifact file is finalized so the checksum reflects the exact contents being uploaded.

## 5. Sample pipeline: build once, test and deploy the same artifact

The example below creates an archive from `dist/`, generates a manifest and checksum in the build job. The test and deploy jobs download artifacts from the exact `build_app` job via `needs:artifacts`.

```yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  image: node:22-alpine
  script:
    - npm ci
    - npm run build
    - tar -czf application.tar.gz dist/
    - node ci/write-provenance.js
    - sha256sum application.tar.gz > application.tar.gz.sha256
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA-pipeline-$CI_PIPELINE_ID-job-$CI_JOB_ID"
    paths:
      - application.tar.gz
      - application.tar.gz.sha256
      - provenance.json
    expire_in: 30 days

test_artifact:
  stage: test
  image: node:22-alpine
  needs:
    - job: build_app
      artifacts: true
  script:
    - node ci/verify-provenance.js
    - npm ci
    - npm test

deploy_staging:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: build_app
      artifacts: true
    - job: test_artifact
      artifacts: false
  environment:
    name: staging
  script:
    - sha256sum -c application.tar.gz.sha256
    - ./ci/deploy.sh application.tar.gz provenance.json
```

The example requires `ci/write-provenance.js` from the previous section and `ci/verify-provenance.js` from the next section. In the build job, the Node.js script computes the archive's SHA-256 and writes it into the manifest; the subsequent `sha256sum` command creates an additional standalone checksum file for convenient external verification. Both values must be computed on the exact same archive after packaging.

In this flow:

1. `build_app` builds the product and records commit, pipeline, job, and checksum.
2. GitLab uploads the archive and manifest as `build_app` artifacts.
3. `test_artifact` declares `needs` on that exact build job and downloads its artifacts.
4. `deploy_staging` downloads the same artifacts from `build_app`, while waiting for `test_artifact` to succeed.
5. The deploy job uses the built files; it does not rebuild from source.

When a job declares `needs`, specify the source job and `artifacts: true` if outputs are needed. A job with `needs` does not automatically download all artifacts from all earlier stages. With `artifacts: false`, the job acts as an execution dependency without downloading its artifacts.

This preserves consistency between what was tested and what is deployed. If the deploy job re-ran `npm run build`, the output could differ due to changed dependencies, environment variables, or images. When you need to release the exact tested build, promote the same artifact across environments.

## 6. Verifying the manifest and checksum in subsequent jobs

Downstream jobs should verify that the artifact genuinely comes from the commit and pipeline being processed. A Node.js script can verify this:

```javascript
const fs = require('node:fs');
const crypto = require('node:crypto');

const manifest = JSON.parse(
  fs.readFileSync('provenance.json', 'utf8')
);

const fail = (message) => {
  console.error(message);
  process.exit(1);
};

if (manifest.source.commit_sha !== process.env.CI_COMMIT_SHA) {
  fail('Artifact was created from a different commit than the current pipeline');
}

if (manifest.pipeline.id !== process.env.CI_PIPELINE_ID) {
  fail('Artifact belongs to a different pipeline');
}

const actualSha256 = crypto
  .createHash('sha256')
  .update(fs.readFileSync(manifest.artifact.file))
  .digest('hex');

if (actualSha256 !== manifest.artifact.sha256) {
  fail('Artifact checksum does not match provenance manifest');
}

console.log('Artifact commit, pipeline, and checksum verified');
```

Place this code in `ci/verify-provenance.js` and invoke it from the test or deploy job. If a project intentionally tests an artifact produced by a different upstream pipeline, do not compare mechanically against the downstream `CI_PIPELINE_ID`. Instead, compare against the upstream pipeline/job ID passed via metadata or trigger variables under an explicit contract.

A checksum confirms that file contents match the value in the manifest. It does not by itself prove the manifest is trustworthy: if someone could modify both the file and the manifest, they could recompute a matching checksum. For software supply chain security guarantees, add signatures or provenance attestations created and verified by a trusted identity. An unsigned manifest is useful traceability data, not tamper-proof evidence.

## 7. Looking up the artifact of the exact run

GitLab supports downloading artifacts via the UI and the Job Artifacts API. Distinguish between two query styles:

- **By job ID:** download artifacts from a specific execution.
- **By branch/tag and job name:** download artifacts from the latest successful pipeline matching that ref.

When investigating or reproducing a specific release, prefer the job ID recorded in the manifest. The API to download an archive by job ID has the form:

```text
GET /projects/:id/jobs/:job_id/artifacts
```

You can download a single file inside the archive using the endpoint:

```text
GET /projects/:id/jobs/:job_id/artifacts/*artifact_path
```

Conversely, the ref-based endpoint:

```text
GET /projects/:id/jobs/artifacts/:ref_name/download?job=build_app
```

returns the job's artifact from the latest successful pipeline on that branch or tag. Once the branch gets a newer successful pipeline, the same URL may return a different artifact. Therefore, ref-based URLs are convenient for fetching "the latest build," but are not stable identifiers for a historical build.

When recording release records, store at least project ID, pipeline ID, job ID, commit SHA, and checksum. These values let you locate the exact producer job and re-verify artifact contents even after the branch has advanced by many commits.

## 8. Distinguishing artifacts, cache, and package registries

Do not use cache to store release products. Each mechanism serves a distinct purpose:

| Mechanism | Purpose | Traceability |
|---|---|---|
| Job artifacts | Save job outputs, pass between jobs, and retain for a configured duration | Tied to a specific project, pipeline, and job |
| Cache | Reuse dependencies or intermediate data to speed up jobs | Can be replaced or refreshed; not a reliable provenance record |
| Package Registry | Store versioned packages for sharing or releasing across multiple pipelines | Supports immutable versions and release lifecycle management |
| Container Registry | Store container images for deployment | Uses tags for lookup; digests to uniquely identify image contents |

Examples:

- `node_modules/` or npm cache belongs in `cache`.
- `application.tar.gz` of a specific pipeline belongs in job artifacts.
- Version `2.4.1` of a package downloaded by multiple projects belongs in Package Registry.
- Container images deployed by digest are suited for identifying exact image contents.

Job artifacts can expire per `expire_in`. If products must be retained long-term, shared with other projects, or promoted across release channels, publish versioned packages or images to an appropriate registry and store the manifest/checksum alongside release metadata.

## 9. Retention duration, download permissions, and data protection

`artifacts:expire_in` specifies how long GitLab keeps artifacts before expiration and cleanup deletion. If omitted, GitLab uses the instance default expiration configuration. Some projects also enable keeping artifacts from the latest pipeline on each ref; therefore, do not assume every artifact is deleted at the exact same time solely based on `expire_in`.

Choose retention durations by purpose:

- Intermediate test artifacts can have short retention.
- Artifacts needed by downstream jobs must remain available long enough for those jobs to download them.
- Artifacts serving as release evidence should be retained per organizational retention and auditing policies.
- Long-term release packages should be stored in a registry with explicit versions.

Artifacts can contain source maps, configuration files, logs, binaries, or other data. Include in `artifacts:paths` only files that must be shared or saved. Do not include `.env`, private keys, tokens, password-bearing config files, or working directories containing secrets in archives.

If you need to limit who can download artifacts via UI or API, review `artifacts:access` and project member permissions. Restricting artifact downloads must be designed alongside access to job logs, pipelines, and registries; do not treat obscure archive names or hard-to-guess URLs as security controls.

## 10. Common mistakes when tracing artifact provenance

- **Recording only the branch name.** A branch can point to a different commit after the next push; record the full commit SHA.
- **Recording only the commit SHA.** A single commit can be built multiple times; pipeline ID and job ID are also needed.
- **Using short SHA as a unique identifier.** Short SHA is convenient for display, but manifests should store the full SHA.
- **Using branch-based URLs to re-download historical artifacts.** Ref-based endpoints return artifacts from the latest successful pipeline; use job ID to download the exact run.
- **Rebuilding inside the deploy job.** The deployed artifact may differ from the tested artifact; download and promote the exact file from the build job.
- **Omitting the manifest from the archive.** Once downloaded outside GitLab, recipients lose the link back to the producer.
- **Computing checksums before packaging.** Checksums must be generated after the final file is complete.
- **Letting artifacts expire before downstream jobs download them.** Set `expire_in` long enough for pipeline runtime and review workflows.
- **Confusing checksums with signatures.** Hashes detect changes against a recorded value, but do not authenticate who created the manifest.
- **Storing secrets in artifacts.** Artifacts can be downloaded by authorized users; save only necessary outputs and control access.

When asked "where did this artifact come from?", trace the manifest to the project, commit, pipeline, and job; then verify the checksum. If any identifier is missing, inspect job metadata in GitLab to supplement it and improve the manifest in future builds.

## 11. Hands-on exercise: tracing an artifact from build to deploy

Practice in a test project or dedicated branch. Use artifacts that contain no sensitive data.

**Step 1 — Create the artifact.**

Create a build job producing `application.tar.gz` from application outputs. Save the archive in `artifacts:paths` and name it with the short commit SHA, pipeline ID, and job ID.

**Step 2 — Generate the provenance manifest.**

Use Node.js or a language available in the image to write project ID/path, full commit SHA, ref, pipeline source, pipeline ID/IID/URL, job ID/name/URL, builder image, and runner ID into `provenance.json`.

**Step 3 — Compute the checksum.**

Compute the SHA-256 of the archive after packaging and write it into the manifest. Optionally create an extra `.sha256` file for convenient external verification.

**Step 4 — Upload the artifact.**

Declare the archive, manifest, and checksum in `artifacts:paths`. Set `expire_in` suitable for testing and review duration.

**Step 5 — Download the artifact in the test job.**

Use `needs` with `artifacts: true` to download the exact artifact from the build job. Verify commit SHA, pipeline ID, and checksum before running tests.

**Step 6 — Use the same artifact in deploy.**

Create a deploy job waiting for build and test. Download artifacts only from the build job, verify the manifest, and deploy that archive. Do not rebuild from source in the deploy job.

**Step 7 — Look up in GitLab.**

Open the pipeline page, build job, and artifacts section. Cross-check job ID, pipeline ID, commit SHA, archive name, and checksum in the manifest. Try downloading the archive by job ID; compare with the branch/tag endpoint and observe the difference when a newer successful pipeline runs.

Upon completion, learners should be able to explain:

1. Why commit SHA alone is insufficient to distinguish two artifacts built from the same commit?
2. How `CI_PIPELINE_ID` and `CI_PIPELINE_IID` differ in uniqueness scope?
3. Why `CI_JOB_ID` of the artifact-producing job must be saved?
4. What two kinds of information do the manifest and checksum provide?
5. When should artifacts be downloaded by job ID instead of by branch/tag?
6. Why should deploy use the exact artifact that passed tests?
7. When should you move from job artifacts to Package Registry or Container Registry?

## 12. Provenance design principles

A useful provenance record should be generated automatically where the product is built. Record the full commit SHA, project ID, pipeline ID, job ID, ref, pipeline source, builder image, and links to the job/pipeline. Attach a checksum of the final file so recipients can verify integrity.

Pass artifacts via `needs:artifacts` so test and deploy use the exact producer output. For historical retrieval, use job ID instead of branch "latest" URLs. Set retention according to testing and release lifecycles; place long-lived products in versioned registries.

If tamper-evident provenance proof is needed, add signatures or attestations verified by a trusted identity. A self-generated JSON file and checksum improve traceability, but do not replace signing and verification in supply chain security workflows.

## 13. Conclusion

Tracing artifact provenance requires linking products to the project, commit, pipeline, and job that created them. GitLab provides predefined variables and job metadata to establish this link; `artifacts:name` makes archives easy to identify, while a provenance manifest and SHA-256 ensure provenance info stays with the file when downloaded.

Build once, record the manifest and checksum after the product is finalized, pass artifacts accurately to test and deploy jobs, and look up history by job ID. When artifacts must persist long-term or be shared as releases, store them in an appropriate registry and keep provenance metadata with that version.

## References

- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Job Artifacts API](https://docs.gitlab.com/api/job_artifacts/)

# Granting Write Permissions to CI and Read Permissions to TechDocs Backend

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** TechDocs Operations  
> **Objective:** Set up storage access permissions for TechDocs following the principle of least privilege. CI/CD is granted permissions to publish built documentation; TechDocs backend only reads static files to serve the Backstage UI. This lesson illustrates with AWS S3, Google Cloud Storage, and Azure Blob Storage, and covers workload identity, permission testing, and troubleshooting 403 errors.

## 1. Why Separate Write and Read Permissions?

In the recommended TechDocs model, documentation is built in the CI/CD of the repository containing Markdown. CI produces a static website and publishes it to object storage. TechDocs backend reads the generated website from storage and delivers content to the Backstage frontend.

The two components have distinct responsibilities:

- **CI publisher:** writes built HTML, CSS, JavaScript, images, and metadata files; may need to delete old objects when publishing a new version.
- **TechDocs backend:** lists and reads objects to serve documentation pages; with `builder: external`, the backend neither builds nor publishes documentation.

If both share a single credential with read, write, and delete permissions, a misconfiguration or compromise in the backend could modify or delete documentation content. Separating identities limits blast radius and clarifies which component is allowed to mutate data.

~~~mermaid
flowchart LR
  Repo["Repository<br/>docs + mkdocs.yml"]
  CI["CI runner<br/>generate + publish"]
  Storage[("Private object storage")]
  Backend["TechDocs backend<br/>read only"]
  Frontend["Backstage frontend"]

  Repo --> CI
  CI -->|"List + Put + Delete<br/>entity prefix"| Storage
  Storage -->|"List + Get"| Backend
  Backend --> Frontend
~~~

This model aligns with `techdocs.builder` set to `external` and a cloud publisher. Backstage describes this as the Recommended setup: CI builds the documentation, storage holds static files, and the backend fetches them to serve. See [TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/) and [CI/CD setup](https://backstage.io/docs/features/techdocs/configuring-ci-cd/).

## 2. Selecting the Right TechDocs Builder and Publisher

The two builder configurations behave differently:

| Configuration | Where documentation is built | TechDocs backend permissions |
| --- | --- | --- |
| `builder: local` | TechDocs backend builds documentation on demand | Needs read and write storage permissions |
| `builder: external` | CI/CD or an external build process | Needs only read storage permissions to serve documentation |

For the requirement where CI writes and the backend reads, `builder` must be `external`. If left as `local`, the backend will try to write build results to storage, and a read-only policy will cause that process to fail.

The publisher specifies where built files are stored:

- `awsS3`: Amazon S3.
- `googleGcs`: Google Cloud Storage.
- `azureBlobStorage`: Azure Blob Storage.
- `local`: TechDocs backend filesystem, suitable for experimentation or a simple single-instance deployment.

Cloud storage is the right choice when CI and Backstage backend run in different environments or need to share documentation across multiple replicas. Backstage supports S3, GCS, and Azure Blob Storage. See [Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/).

## 3. Identity and Permission Matrix

Create two distinct identities with names clearly reflecting their responsibilities:

| Identity | Component using it | Minimum functional permissions |
| --- | --- | --- |
| `techdocs-ci-publisher` | CI runner | List bucket/container, write objects, and delete old objects on republish |
| `backstage-techdocs-reader` | TechDocs backend | List bucket/container and read objects |
| `storage-admin` | Storage operations team | Manage buckets, policies, lifecycle, and storage configuration |

Do not attach bucket administration roles to CI or TechDocs backend. Creating buckets, changing bucket policies, enabling public access, and configuring versioning or retention belong to infrastructure administration workflows.

For an entity like Payments API, CI can be scoped to that entity's prefix. The backend typically needs to read many entities, so it is granted read access across the portal's documentation area. For multi-tenant or multi-portal deployments, buckets or prefixes can be separated by administrative boundary.

## 4. Understanding TechDocs Object Paths Before Writing IAM Policies

TechDocs CLI stores sites using the entity triplet:

~~~text
<namespace>/<kind>/<name>/
~~~

Examples:

~~~text
default/Component/payments-api/index.html
default/Component/payments-api/assets/...
default/Component/payments-api/search/search_index.json
default/Component/inventory-api/index.html
platform/Component/internal-gateway/index.html
~~~

The entity triplet passed to the CLI follows the order `namespace/kind/name`. Use exact values from `catalog-info.yaml` and follow the case rules of the deployed TechDocs version. The CLI reference documentation notes that entity values are case-sensitive. See [TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/).

When scoping write permissions for Payments API's CI, the policy should apply only to the prefix:

~~~text
default/Component/payments-api/*
~~~

Do not grant write permissions to the entire bucket if the pipeline only publishes a single component. When multiple repositories share one CI role, consider per-entity roles or scoping by the corresponding prefix.

## 5. Granting AWS S3 Permissions to the CI Publisher

Backstage specifies the minimum S3 permissions to write TechDocs:

- `s3:ListBucket`: read bucket object listings/metadata.
- `s3:PutObject`: upload files.
- `s3:DeleteObject` and `s3:DeleteObjectVersion`: delete old content when republishing.

If the pipeline needs to check existing objects or use `--skip-if-unchanged`, `s3:GetObject` may also be required for reading metadata/objects depending on how the CLI and AWS SDK are implemented. Do not grant this permission to the backend solely because CI needs it. See [Backstage cloud storage permissions](https://backstage.io/docs/features/techdocs/using-cloud-storage/).

Example policy for CI publishing only Payments API:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListPaymentsDocsPrefix",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::company-techdocs",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "default/Component/payments-api",
            "default/Component/payments-api/*"
          ]
        }
      }
    },
    {
      "Sid": "PublishPaymentsDocs",
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:DeleteObject",
        "s3:DeleteObjectVersion"
      ],
      "Resource": "arn:aws:s3:::company-techdocs/default/Component/payments-api/*"
    }
  ]
}
~~~

If using `--skip-if-unchanged` or reading objects for comparison, add `s3:GetObject` to the CI's object statement after confirming the requirement in the pinned CLI version.

### 5.1. Distinguishing Bucket ARN and Object ARN

S3 requires resource ARNs matching the operation type:

| Action | Resource |
| --- | --- |
| `s3:ListBucket` | `arn:aws:s3:::company-techdocs` |
| `s3:GetObject` | `arn:aws:s3:::company-techdocs/*` |
| `s3:PutObject` | `arn:aws:s3:::company-techdocs/*` |
| `s3:DeleteObject` | `arn:aws:s3:::company-techdocs/*` |
| `s3:DeleteObjectVersion` | `arn:aws:s3:::company-techdocs/*` |

Do not attach a wildcard object ARN to `s3:ListBucket`. If the policy uses `s3:prefix`, ensure the prefix matches the object paths actually published by TechDocs CLI.

### 5.2. Granting Read-Only Permissions to TechDocs Backend

The external backend only needs list and get:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListTechDocsBucket",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::company-techdocs"
    },
    {
      "Sid": "ReadTechDocsObjects",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::company-techdocs/*"
    }
  ]
}
~~~

This role lacks `PutObject`, `DeleteObject`, `DeleteObjectVersion`, `PutBucketPolicy`, or `DeleteBucket`. If the backend only serves a subset of entities, `GetObject` can be restricted to those prefixes. If it serves the entire Catalog, it must be allowed to read the entire corresponding TechDocs prefix.

AWS IAM separates `ListBucket` on the bucket ARN from object operations on object ARNs. Check the S3 permissions guide in the TechDocs documentation to verify bucket and object permissions.

## 6. Granting Google Cloud Storage Permissions

With GCS, roles can be separated at the object level:

| Principal | Suggested role | Function |
| --- | --- | --- |
| TechDocs external backend | `roles/storage.objectViewer` | Read and list objects |
| CI publisher | `roles/storage.objectAdmin` | List, create, view, and delete objects |
| Storage infrastructure admin | Appropriate bucket administration role | Manage bucket and IAM |

Backstage instructs using Storage Object Admin for service accounts needing to write TechDocs. Google Cloud defines Storage Object Viewer to read and list objects, and Storage Object Admin for object management permissions. See [Backstage cloud storage](https://backstage.io/docs/features/techdocs/using-cloud-storage/) and [Google Cloud Storage IAM roles](https://cloud.google.com/storage/docs/access-control/iam-roles).

Assign roles at the TechDocs bucket scope rather than the entire project unless needed. If narrower permissions than `roles/storage.objectAdmin` are required, create a custom role containing the exact object permissions the publisher needs, testing list, get, create, and delete operations during republishing.

Backend configuration example:

~~~yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
    googleGcs:
      bucketName: company-techdocs
      projectId: platform-docs
~~~

The backend uses Workload Identity or the runtime's Application Default Credentials to obtain the read-only identity. CI uses a different identity bound to `roles/storage.objectAdmin` on the bucket.

Avoid placing JSON service-account keys in repositories. For CI running outside Google Cloud, prefer Workload Identity Federation to exchange CI identities for short-lived credentials; for backends running on GKE, bind the Kubernetes service account to a Google service account via Workload Identity.

## 7. Granting Azure Blob Storage Permissions

Azure provides data-plane roles assignable at the storage account or container level:

| Principal | Suggested role | Function |
| --- | --- | --- |
| TechDocs external backend | `Storage Blob Data Reader` | Read and list containers/blobs |
| CI publisher | `Storage Blob Data Contributor` | Read, write, and delete containers/blobs |
| Storage infrastructure admin | Appropriate storage administration role | Manage account and RBAC |

Microsoft defines `Storage Blob Data Reader` with read/list permissions and `Storage Blob Data Contributor` with read, write, and delete blob permissions. The Backstage cloud-storage guide also notes that `Storage Blob Data Reader` is sufficient for the external publisher; when the backend performs both reads and writes, the documentation specifies `Storage Blob Data Owner`. Verify the exact operations required by your publisher version before choosing a role. See [Azure built-in storage roles](https://learn.microsoft.com/azure/role-based-access-control/built-in-roles/storage) and [Backstage cloud storage](https://backstage.io/docs/features/techdocs/using-cloud-storage/).

Backend configuration example:

~~~yaml
techdocs:
  builder: external
  publisher:
    type: azureBlobStorage
    azureBlobStorage:
      accountName: platformdocs
      containerName: techdocs
~~~

When running on Azure, prefer Managed Identity or Workload Identity Federation with `DefaultAzureCredential`. The backend uses the reader identity; CI uses a contributor identity scoped to the TechDocs container.

Do not share a Storage Account access key between CI and the backend when Entra ID/RBAC can be used. Access keys have broad scope and make separating read/write permissions by principal difficult.

## 8. Using Workload Identity Instead of Long-Lived Access Keys

The goal is for each runtime to receive credentials based on its own identity:

- **AWS:** IAM roles for EKS/EC2/ECS; CI can use GitHub Actions OIDC to assume the publish role.
- **GCP:** Workload Identity for workloads on GKE; Workload Identity Federation for CI outside Google Cloud.
- **Azure:** Managed Identity for Azure workloads; Workload Identity Federation for CI supporting Entra ID.

Benefits:

- No need to store long-lived access keys in source repositories.
- Credentials are issued for the duration of the session.
- Trust policies can be restricted by repository, branch, or environment.
- Role assignments can be revoked without rotating secrets across multiple repositories.
- Audit logs record which principal performed storage operations.

If static keys are unavoidable, store them in a secret manager or CI secret store, restrict read access, schedule rotation, and avoid printing environment variables to logs.

## 9. Configuring TechDocs Backend with External Builder

AWS S3 example:

~~~yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: company-techdocs
      region: ap-southeast-1
~~~

Do not declare static access keys in `app-config.yaml` when the runtime already has an appropriate IAM role attached. The AWS SDK can obtain credentials from the Backstage runtime environment's role. Backstage supports IAM roles for EC2, ECS, and EKS; GCS/Azure provide corresponding identity mechanisms. See [Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/).

Verify the following points:

- `builder` is `external`.
- `publisher.type` matches the storage type CI publishes to.
- Bucket/container name and region/project are accurate.
- The backend process receives the reader role.
- The backend does not receive CI writer credentials.
- The bucket does not enable public read just for the frontend to view documentation.

The frontend calls the TechDocs backend to fetch content; there is no need to issue storage credentials to browsers. Keep buckets/containers private and let the backend perform storage access.

## 10. Configuring CI Publish with GitHub Actions and AWS OIDC

Illustrative workflow example:

~~~yaml
name: Publish TechDocs

on:
  push:
    branches:
      - main
    paths:
      - docs/**
      - mkdocs.yml
      - catalog-info.yaml

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    env:
      TECHDOCS_S3_BUCKET_NAME: company-techdocs
      AWS_REGION: ap-southeast-1
      ENTITY_NAMESPACE: default
      ENTITY_KIND: Component
      ENTITY_NAME: payments-api

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Configure AWS credentials using OIDC
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/techdocs-ci-payments-api
          aws-region: ap-southeast-1

      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: 22

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install TechDocs tools
        run: |
          npm install --global @techdocs/cli
          python -m pip install 'mkdocs-techdocs-core==1.*'

      - name: Generate documentation
        run: npx @techdocs/cli generate --no-docker --verbose

      - name: Publish documentation
        run: |
          npx @techdocs/cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
            --entity "$ENTITY_NAMESPACE/$ENTITY_KIND/$ENTITY_NAME" \
            --directory ./site \
            --skip-if-unchanged
~~~

This example uses OIDC so CI receives a temporary role without declaring long-lived `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` in the repository. In production, pin versions or commit SHAs of GitHub Actions and pin CLI/build dependency versions for reproducible builds.

The entity name passed to `--entity` must match `metadata.namespace`, `kind`, and `metadata.name` in `catalog-info.yaml`. When namespace is omitted, use `default`. `techdocs-cli generate` builds the site; `techdocs-cli publish` uploads content to the bucket/container. See [CI/CD configuration](https://backstage.io/docs/features/techdocs/configuring-ci-cd/) and [TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/).

## 11. Restricting CI Trust and Protecting Publish Branches

Storage write permissions grant the ability to alter documentation viewed by all developers. Restrict which workflows can assume the writer role:

- Publish only from protected branches, such as `main`.
- Require pull request reviews before merging docs changes.
- Do not grant OIDC writer roles to workflows triggered from fork pull requests.
- Restrict trust policies by repository, branch, or GitHub environment.
- Use approvals/environment protection if production docs publishing requires sign-off.
- Trigger publishes only when documentation files, `mkdocs.yml`, or related descriptors change.
- Pin actions and dependencies; review MkDocs plugins and repository scripts before executing them.

A pull request can modify workflow files. Never let an unreviewed workflow obtain production roles solely because a job sets `id-token: write`. Cloud-side trust policies must restrict matching subjects/claims; declaring permissions in YAML alone is insufficient.

## 12. Separating Permissions by Entity and Environment

If multiple components share a bucket, writer permissions can be granted per prefix:

~~~text
default/Component/payments-api/*
default/Component/inventory-api/*
platform/Component/internal-gateway/*
~~~

A CI role for Payments API can only publish to the Payments API prefix. Inventory API's CI uses a different role. The backend reader can read the prefixes the portal needs to serve.

Storage can also be separated by environment:

| Storage | Purpose | Writer |
| --- | --- | --- |
| `techdocs-dev` | Preview or experimentation | Development CI |
| `techdocs-staging` | Pre-production verification | Staging CI |
| `techdocs-prod` | Official documentation | Production CI after merge/approval |

This prevents experimental workflows from overwriting official documentation. Do not allow development buckets to hold credentials or policies capable of reaching back into production.

When using S3 prefix conditions, check both `s3:ListBucket` and object resource ARNs. For GCS, consider managed folders or appropriate IAM Conditions; for Azure, assign roles at container scope where infrastructure allows.

## 13. Testing Actual Permissions and Auditing

After assigning roles, test from each principal's actual runtime:

| Test | CI publisher | TechDocs backend |
| --- | --- | --- |
| List target bucket/prefix | Allowed | Allowed |
| Read TechDocs objects | Only if pipeline requires it | Allowed |
| Put object into entity prefix | Allowed | Denied |
| Delete object within entity prefix | Allowed when republish requires it | Denied |
| Write to another entity's prefix | Denied if scoped | Denied |
| Modify bucket/container policy | Denied | Denied |
| Delete bucket/container | Denied | Denied |
| Make object public or change ACL | Denied | Denied |

Inspect cloud provider logs to verify which principal was actually used. Do not rely solely on `techdocs-cli publish` succeeding: attempt a write operation from the backend and confirm it is denied.

Enable audit logs for object write/delete operations, policy changes, and IAM changes. Record repository, branch, entity triplet, workflow run ID, principal, and publish timestamp. Never log credentials or access tokens.

## 14. Troubleshooting 401/403 and Publisher Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| CI reports `AccessDenied` on `ListBucket` | Missing list permission or wrong prefix condition | Check bucket ARN and `s3:prefix` |
| CI reports `AccessDenied` on `PutObject` | Role lacks object write permission or wrong object ARN | Check `s3:PutObject` and entity prefix |
| Publish fails cleaning up old files | Missing `s3:DeleteObject`/`s3:DeleteObjectVersion` | Add required delete permissions for CI |
| `--skip-if-unchanged` fails reading metadata | CI lacks object/metadata read permissions needed for check | Inspect SDK logs and add `s3:GetObject` if required |
| Backend returns 403 viewing TechDocs | Backend missing `GetObject` or `ListBucket` | Check backend runtime reader role |
| Backend reads only one entity | IAM prefix or bucket root path scoped too narrowly | Check entity path and publisher config |
| CI publishes to wrong location | `--entity` has wrong `namespace/kind/name` | Cross-check with `catalog-info.yaml` |
| GCS returns 403 | Service account or Workload Identity lacks bucket role | Check principal, bucket scope, and object permissions |
| Azure returns `AuthorizationPermissionMismatch` | Identity lacks data-plane role or assignment has not propagated | Check `Storage Blob Data Reader/Contributor` and container scope |
| CI uses wrong credential | Static key or environment variable overrides intended role | Inspect credential chain and remove shared keys |
| Backend unexpectedly needs write access | `techdocs.builder` is still `local` | Switch to `external` if CI is the builder |
| Publish succeeds but Backstage has not updated | Cache or mismatched entity/storage path | Check backend logs, entity triplet, and refresh/cache |

Distinguish authentication errors from authorization errors: 401 typically indicates missing or invalid credentials; 403 typically indicates the principal was recognized but lacks permission or was denied by policy. Cloud SDKs may map error codes differently, so inspect the original response and audit logs.

## 15. Lab Exercise: Separating CI Writer and Backstage Reader Roles on S3

### Objective

Set up the `company-techdocs` bucket for Payments API with two independent roles:

- `techdocs-ci-payments-api`: publishes sites to Payments API's prefix.
- `backstage-techdocs-reader`: reads sites to serve the portal.

### Step 1 — Create a Private Bucket

- Create a dedicated bucket for TechDocs.
- Enable Block Public Access.
- Enable versioning if the organization requires object recovery capability.
- Select a region suitable for both backend and CI.
- Do not grant public read or object ACLs.

### Step 2 — Create the CI Role

- Configure OIDC trust only for the protected repository and branch.
- Attach a `ListBucket` policy restricted to the Payments API prefix.
- Attach `PutObject`/`DeleteObject`/`DeleteObjectVersion` policies for the corresponding object prefix.
- Add `GetObject` only if the pipeline needs to read metadata or use `skip-if-unchanged` as required by the publisher.
- Do not grant `PutBucketPolicy`, `DeleteBucket`, or IAM administration permissions.

### Step 3 — Create the Backend Role

- Attach the role to the service account/workload running Backstage.
- Allow `ListBucket` and `GetObject` on the documentation prefix to be served.
- Do not grant object write/delete permissions.
- Do not share the CI role.

### Step 4 — Configure Backstage

~~~yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: company-techdocs
      region: ap-southeast-1
~~~

Ensure the backend runtime receives the reader role through the platform's IAM role mechanism.

### Step 5 — Run CI Publish

- Merge a docs change into the protected branch.
- CI assumes the role via OIDC.
- Generate the site.
- Publish using the exact entity triplet.
- Verify objects appear in the Payments API prefix.

### Step 6 — Verify Permissions

1. Open TechDocs from the Payments API entity in Backstage.
2. Confirm the backend reads `index.html` and assets.
3. Attempt to upload an object using the backend identity; the operation must be denied.
4. Attempt to delete an object using the backend identity; the operation must be denied.
5. Attempt CI write to the Inventory API prefix; the operation must be denied.
6. Attempt CI republish for Payments API; the operation must succeed.

### Completion Criteria

- CI and backend use two separate identities.
- CI writes/deletes only within its assigned prefix.
- Backend only lists/gets documentation.
- Bucket is not public.
- Production workflows obtain roles only from trusted branches/environments.
- Backstage views documentation after publishing.
- Audit logs show the expected principals and operations.

## 16. Mistakes to Avoid

- **Using one access key for both CI and backend:** credentials are shared and cannot be scoped by responsibility.
- **Giving the backend writer permissions with external builder:** unnecessarily expands privileges.
- **Forgetting delete permissions for republishes:** stale objects may remain or the publisher fails cleaning up content.
- **Granting Object Creator on GCS without checking overwrite/delete:** this role does not allow viewing, deleting, or overwriting objects.
- **Granting project/account-wide permissions:** broader than the required bucket/container.
- **Making the bucket public for frontend access:** bypasses the control boundary at TechDocs backend.
- **Letting fork pull requests assume the OIDC writer role:** untrusted code could publish content to production storage.
- **Confusing entity name with repository URL:** `--entity` must be `namespace/kind/name`.
- **Failing to check prefix casing:** policies may fail to match object paths.
- **Using the CI role for bucket administration tasks:** separate infrastructure operations from content publishing permissions.

## 17. Pre-Production Checklist for TechDocs Storage

- [ ] `builder: external` selected when CI handles generate/publish.
- [ ] Private object storage used with matching publisher across CI/backend.
- [ ] Separate identities created for CI publisher and TechDocs backend.
- [ ] CI has list, put, and delete permissions scoped to its publish target.
- [ ] Backend has read-only list/get permissions under external builder.
- [ ] Object permissions scoped by bucket/container and entity prefix where possible.
- [ ] Neither CI nor backend has bucket administration permissions.
- [ ] OIDC, workload identity, or managed identity preferred.
- [ ] No access keys stored in Git or logs.
- [ ] CI trust policy accepts only protected repositories/branches/environments.
- [ ] Fork pull requests cannot obtain writer credentials.
- [ ] `--entity` matches the Catalog entity's `namespace/kind/name`.
- [ ] Delete permissions verified during republish alongside versioning/retention behavior.
- [ ] Tested that backend can read but cannot write/delete.
- [ ] Tested that CI cannot write to another entity's prefix.
- [ ] Audit logging enabled for object writes/deletes and IAM changes.
- [ ] Procedures exist for credential rotation/revocation and publish incident response.
- [ ] TechDocs backend and cloud provider logs inspected after deployment.

## References

- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/): workflow checkout, generate, and publish from CI.
- [Backstage — Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/): GCS, S3, Azure configuration and storage permissions.
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/): local/external builders and publishers.
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/): generate/publish commands and entity triplets.
- [Backstage — Threat Model](https://backstage.io/docs/next/overview/threat-model/): operator responsibilities regarding external storage access.
- [Google Cloud — Cloud Storage IAM Roles](https://cloud.google.com/storage/docs/access-control/iam-roles): Storage Object Viewer and Storage Object Admin.
- [Microsoft — Azure Built-in Storage Roles](https://learn.microsoft.com/azure/role-based-access-control/built-in-roles/storage): Storage Blob Data Reader and Storage Blob Data Contributor.

> **Version note:** Required permissions may vary depending on the TechDocs publisher, CLI, and cloud SDK versions. This lesson uses the minimum permissions published in Backstage documentation for S3 and corresponding data-plane roles for GCS/Azure. Before production, test publish/republish on a staging bucket, verify audit logs, and narrow policies to the exact prefixes/entities of your portal.

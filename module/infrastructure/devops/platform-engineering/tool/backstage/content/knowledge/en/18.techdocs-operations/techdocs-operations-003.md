# Cấp quyền ghi cho CI và quyền đọc cho TechDocs backend

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Vận hành TechDocs  
> **Mục tiêu:** Thiết lập quyền truy cập storage cho TechDocs theo nguyên tắc đặc quyền tối thiểu. CI/CD được cấp quyền publish tài liệu đã build; TechDocs backend chỉ đọc các file tĩnh để phục vụ giao diện Backstage. Bài học minh họa với AWS S3, Google Cloud Storage và Azure Blob Storage, đồng thời hướng dẫn workload identity, kiểm thử quyền và xử lý lỗi 403.

## 1. Vì sao cần tách quyền ghi và quyền đọc?

Trong mô hình TechDocs khuyến nghị, tài liệu được build ở CI/CD của repository chứa Markdown. CI tạo website tĩnh rồi publish lên object storage. TechDocs backend đọc website đã tạo từ storage và cung cấp nội dung cho frontend Backstage.

Hai thành phần có trách nhiệm khác nhau:

- **CI publisher:** ghi các file HTML, CSS, JavaScript, hình ảnh và metadata đã build; có thể cần xóa object cũ khi publish phiên bản mới.
- **TechDocs backend:** liệt kê và đọc các object để phục vụ trang tài liệu; với builder external, backend không build và không publish tài liệu.

Nếu dùng chung một credential có quyền đọc, ghi và xóa cho cả hai, một lỗi cấu hình hoặc sự cố ở backend có thể làm thay đổi hoặc xóa nội dung tài liệu. Tách identity giúp giới hạn tác động và làm rõ thành phần nào được phép thay đổi dữ liệu.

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

Mô hình này phù hợp với cấu hình techdocs.builder là external và cloud publisher. Backstage mô tả đây là Recommended setup: CI tạo tài liệu, storage giữ file tĩnh và backend fetch để phục vụ. Xem [TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/) và [CI/CD setup](https://backstage.io/docs/features/techdocs/configuring-ci-cd/).

## 2. Chọn đúng TechDocs builder và publisher

Hai cấu hình builder có hành vi khác nhau:

| Cấu hình | Nơi tạo tài liệu | Quyền của TechDocs backend |
| --- | --- | --- |
| builder: local | TechDocs backend tạo tài liệu khi được yêu cầu | Cần quyền đọc và ghi storage |
| builder: external | CI/CD hoặc quy trình build bên ngoài | Chỉ cần quyền đọc storage để phục vụ tài liệu |

Với yêu cầu CI ghi và backend đọc, cấu hình builder phải là external. Nếu vẫn để local, backend sẽ cần ghi kết quả build vào storage và policy read-only sẽ làm quá trình đó thất bại.

Publisher xác định vị trí lưu file đã build:

- awsS3: Amazon S3.
- googleGcs: Google Cloud Storage.
- azureBlobStorage: Azure Blob Storage.
- local: filesystem của TechDocs backend, phù hợp thử nghiệm hoặc một triển khai đơn giản.

Cloud storage là lựa chọn phù hợp khi CI và Backstage backend chạy ở các môi trường khác nhau hoặc cần chia sẻ tài liệu giữa nhiều replica. Backstage hỗ trợ S3, GCS và Azure Blob Storage. Xem [Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/).

## 3. Ma trận identity và quyền cần cấp

Tạo hai identity riêng, có tên thể hiện rõ trách nhiệm:

| Identity | Thành phần sử dụng | Quyền tối thiểu theo chức năng |
| --- | --- | --- |
| techdocs-ci-publisher | CI runner | List bucket/container, ghi object và xóa object cũ khi publish lại |
| backstage-techdocs-reader | TechDocs backend | List bucket/container và đọc object |
| storage-admin | Nhóm vận hành storage | Quản lý bucket, policy, lifecycle và cấu hình storage |

Không gắn role quản trị bucket cho CI hoặc TechDocs backend. Các thao tác tạo bucket, thay bucket policy, bật public access, cấu hình versioning và retention thuộc quy trình quản trị hạ tầng.

Với một entity Payments API, có thể giới hạn CI vào prefix của entity đó. Backend thường cần đọc nhiều entity nên được cấp quyền đọc trên toàn bộ vùng tài liệu của portal. Nếu triển khai tách nhiều tenant hoặc portal, có thể tách bucket hoặc prefix theo ranh giới quản trị.

## 4. Hiểu đường dẫn object TechDocs trước khi tạo IAM policy

TechDocs CLI lưu site theo entity triplet:

~~~text
<namespace>/<kind>/<name>/
~~~

Ví dụ:

~~~text
default/Component/payments-api/index.html
default/Component/payments-api/assets/...
default/Component/payments-api/search/search_index.json
default/Component/inventory-api/index.html
platform/Component/internal-gateway/index.html
~~~

Entity triplet truyền cho CLI có thứ tự namespace/kind/name. Phải dùng đúng giá trị từ catalog-info.yaml và đúng quy tắc chữ hoa/thường của phiên bản TechDocs đang triển khai. CLI ghi nhận các giá trị entity có phân biệt chữ hoa/thường trong tài liệu tham chiếu. Xem [TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/).

Khi giới hạn quyền ghi cho CI của Payments API, policy chỉ nên áp dụng vào prefix:

~~~text
default/Component/payments-api/*
~~~

Không cấp quyền ghi vào toàn bucket nếu pipeline chỉ publish một component. Khi nhiều repository cùng dùng một role CI, hãy cân nhắc role riêng theo entity hoặc giới hạn bằng prefix tương ứng.

## 5. Cấp quyền AWS S3 cho CI publisher

Backstage nêu các quyền S3 tối thiểu để ghi TechDocs:

- s3:ListBucket: đọc metadata/list object của bucket.
- s3:PutObject: upload file.
- s3:DeleteObject và s3:DeleteObjectVersion: xóa nội dung cũ khi publish lại.

Nếu pipeline cần kiểm tra object hiện có hoặc dùng tùy chọn --skip-if-unchanged, có thể cần thêm s3:GetObject cho bước đọc metadata/object theo cách CLI và AWS SDK đang triển khai. Không cấp quyền này cho backend chỉ vì CI cần nó. Xem [Backstage cloud storage permissions](https://backstage.io/docs/features/techdocs/using-cloud-storage/).

Ví dụ policy cho CI chỉ publish Payments API:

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

Nếu dùng --skip-if-unchanged hoặc có bước đọc object để so sánh, bổ sung s3:GetObject vào statement object của CI sau khi xác nhận nhu cầu trong phiên bản CLI đang pin.

### 5.1. Phân biệt bucket ARN và object ARN

S3 yêu cầu resource ARN phù hợp với loại thao tác:

| Action | Resource |
| --- | --- |
| s3:ListBucket | arn:aws:s3:::company-techdocs |
| s3:GetObject | arn:aws:s3:::company-techdocs/* |
| s3:PutObject | arn:aws:s3:::company-techdocs/* |
| s3:DeleteObject | arn:aws:s3:::company-techdocs/* |
| s3:DeleteObjectVersion | arn:aws:s3:::company-techdocs/* |

Không gắn wildcard object ARN cho s3:ListBucket. Nếu policy dùng s3:prefix, hãy bảo đảm prefix trùng với đường dẫn object mà TechDocs CLI thực sự publish.

### 5.2. Cấp quyền đọc riêng cho TechDocs backend

Backend external chỉ cần list và get:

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

Role này không có PutObject, DeleteObject, DeleteObjectVersion, PutBucketPolicy hoặc DeleteBucket. Nếu backend chỉ phục vụ một tập entity, có thể giới hạn GetObject vào prefix của tập đó. Nếu backend phục vụ toàn bộ Catalog, cần cho phép đọc toàn bộ prefix TechDocs tương ứng.

AWS IAM tách ListBucket ở bucket ARN và thao tác object ở object ARN. Xem hướng dẫn S3 permission trong tài liệu TechDocs để kiểm tra quyền theo bucket và object.

## 6. Cấp quyền Google Cloud Storage

Với GCS, có thể tách role theo object:

| Principal | Role gợi ý | Chức năng |
| --- | --- | --- |
| TechDocs backend external | roles/storage.objectViewer | Đọc và list object |
| CI publisher | roles/storage.objectAdmin | List, tạo, xem và xóa object |
| Hạ tầng storage admin | Role quản trị bucket phù hợp | Quản lý bucket và IAM |

Backstage hướng dẫn dùng Storage Object Admin cho service account cần ghi TechDocs. Google Cloud định nghĩa Storage Object Viewer để đọc và list object; Storage Object Admin cho quyền quản lý object. Xem [Backstage cloud storage](https://backstage.io/docs/features/techdocs/using-cloud-storage/) và [Google Cloud Storage IAM roles](https://cloud.google.com/storage/docs/access-control/iam-roles).

Gán role ở phạm vi bucket TechDocs, không gán ở toàn project nếu không cần. Nếu cần quyền hẹp hơn roles/storage.objectAdmin, tạo custom role gồm đúng các quyền object mà publisher cần, kiểm tra cả thao tác list, get, create và delete trong lần publish lại.

Ví dụ cấu hình backend:

~~~yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
    googleGcs:
      bucketName: company-techdocs
      projectId: platform-docs
~~~

Backend dùng Workload Identity hoặc Application Default Credentials của runtime để lấy identity read-only. CI sử dụng identity khác được liên kết với roles/storage.objectAdmin trên bucket.

Tránh đưa JSON service-account key vào repository. Với CI chạy ngoài Google Cloud, ưu tiên Workload Identity Federation để đổi identity của CI lấy credential ngắn hạn; với backend chạy trên GKE, gắn Kubernetes service account với Google service account theo cơ chế Workload Identity.

## 7. Cấp quyền Azure Blob Storage

Azure cung cấp role data-plane có thể gán tại storage account hoặc container:

| Principal | Role gợi ý | Chức năng |
| --- | --- | --- |
| TechDocs backend external | Storage Blob Data Reader | Đọc và list container/blob |
| CI publisher | Storage Blob Data Contributor | Đọc, ghi và xóa container/blob |
| Hạ tầng storage admin | Role quản trị storage phù hợp | Quản lý account và RBAC |

Microsoft mô tả Storage Blob Data Reader có quyền đọc/list và Storage Blob Data Contributor có quyền đọc, ghi, xóa blob. Backstage cloud-storage guide cũng ghi nhận Storage Blob Data Reader là đủ cho external publisher; với cấu hình đọc/ghi do backend thực hiện, tài liệu nêu Storage Blob Data Owner. Hãy kiểm tra các thao tác thực tế của phiên bản publisher đang dùng trước khi chọn role. Xem [Azure built-in storage roles](https://learn.microsoft.com/azure/role-based-access-control/built-in-roles/storage) và [Backstage cloud storage](https://backstage.io/docs/features/techdocs/using-cloud-storage/).

Ví dụ cấu hình backend:

~~~yaml
techdocs:
  builder: external
  publisher:
    type: azureBlobStorage
    azureBlobStorage:
      accountName: platformdocs
      containerName: techdocs
~~~

Khi chạy trên Azure, ưu tiên Managed Identity hoặc Workload Identity Federation với DefaultAzureCredential. Backend dùng identity reader; CI dùng identity contributor được giới hạn ở container TechDocs.

Không dùng Storage Account access key chung cho CI và backend nếu có thể dùng Entra ID/RBAC. Access key có phạm vi rộng và khó tách quyền đọc/ghi theo principal.

## 8. Dùng workload identity thay cho access key dài hạn

Mục tiêu là để từng runtime nhận credential theo danh tính của chính nó:

- **AWS:** IAM role cho EKS/EC2/ECS; CI có thể dùng GitHub Actions OIDC để assume role publish.
- **GCP:** Workload Identity cho workload trên GKE; Workload Identity Federation cho CI ngoài Google Cloud.
- **Azure:** Managed Identity cho workload Azure; Workload Identity Federation cho CI hỗ trợ Entra ID.

Lợi ích:

- Không cần lưu access key dài hạn trong source repository.
- Credential được cấp theo thời hạn của session.
- Có thể giới hạn trust policy theo repository, branch hoặc environment.
- Có thể thu hồi role assignment mà không cần thay secret trong nhiều repository.
- Audit log thể hiện principal đã thực hiện thao tác storage.

Nếu bắt buộc dùng key, lưu trong secret manager hoặc CI secret store, giới hạn người có thể đọc, đặt lịch rotation và không in biến môi trường ra log.

## 9. Cấu hình TechDocs backend với builder external

Ví dụ AWS S3:

~~~yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: company-techdocs
      region: ap-southeast-1
~~~

Không khai báo access key tĩnh trong app-config.yaml nếu runtime đã được gắn IAM role phù hợp. AWS SDK có thể lấy credential từ role của môi trường chạy Backstage. Backstage hỗ trợ IAM role cho EC2, ECS và EKS; GCS/Azure cũng có cơ chế identity tương ứng. Xem [Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/).

Kiểm tra các điểm sau:

- builder là external.
- publisher.type trùng với loại storage mà CI publish.
- Bucket/container name và region/project đúng.
- Backend process nhận được role reader.
- Backend không nhận credential CI writer.
- Bucket không bật public read chỉ để frontend xem được tài liệu.

Frontend gọi TechDocs backend để lấy nội dung; không cần phát credential storage cho trình duyệt. Giữ bucket/container private và để backend thực hiện truy cập storage.

## 10. Cấu hình CI publish bằng GitHub Actions và AWS OIDC

Ví dụ workflow minh họa:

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

Ví dụ sử dụng OIDC để CI nhận role tạm thời, không khai báo AWS_ACCESS_KEY_ID hoặc AWS_SECRET_ACCESS_KEY dài hạn trong repository. Trong production, pin version hoặc commit SHA của GitHub Actions và pin version CLI/build dependencies để các lần build có thể tái lập.

Tên entity truyền cho --entity phải khớp metadata.namespace, kind và metadata.name trong catalog-info.yaml. Khi namespace không khai báo, dùng default. techdocs-cli generate tạo site; techdocs-cli publish upload nội dung tới bucket/container. Xem [CI/CD configuration](https://backstage.io/docs/features/techdocs/configuring-ci-cd/) và [TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/).

## 11. Giới hạn trust của CI và bảo vệ nhánh publish

Quyền ghi storage là quyền thay đổi tài liệu mà toàn bộ developer có thể xem. Hãy giới hạn workflow có thể nhận role writer:

- Chỉ publish từ branch được bảo vệ, ví dụ main.
- Yêu cầu pull request review trước khi merge nội dung docs.
- Không cấp OIDC writer role cho workflow chạy từ fork pull request.
- Giới hạn trust policy theo repository, branch hoặc GitHub environment.
- Dùng approval/environment protection nếu publish tài liệu production cần phê duyệt.
- Chỉ trigger publish khi file tài liệu, mkdocs.yml hoặc descriptor liên quan thay đổi.
- Pin action và dependency, kiểm tra plugin MkDocs và script trong repository trước khi chạy.

Một pull request có thể thay workflow file. Không để workflow chưa được review tự cấp role production chỉ vì job có id-token: write. Trust policy phía cloud phải giới hạn subject/claims tương ứng; chỉ khai báo permission trong YAML là chưa đủ.

## 12. Tách quyền theo entity và theo môi trường

Nếu nhiều component dùng chung bucket, có thể cấp quyền writer theo prefix:

~~~text
default/Component/payments-api/*
default/Component/inventory-api/*
platform/Component/internal-gateway/*
~~~

Một CI role cho Payments API chỉ có thể publish vào prefix Payments API. CI của Inventory API có role khác. Backend reader có thể đọc các prefix mà portal cần phục vụ.

Có thể tách storage theo môi trường:

| Storage | Mục đích | Writer |
| --- | --- | --- |
| techdocs-dev | Preview hoặc thử nghiệm | CI development |
| techdocs-staging | Kiểm tra trước production | CI staging |
| techdocs-prod | Tài liệu chính thức | CI production sau khi merge/approval |

Cách này giúp tránh workflow thử nghiệm ghi đè tài liệu chính thức. Không để bucket development chứa credential hoặc policy có thể truy cập ngược sang production.

Khi dùng S3 prefix condition, kiểm tra cả s3:ListBucket và resource ARN object. Với GCS, xem xét managed folder hoặc IAM Conditions phù hợp; với Azure, gán role ở container scope nếu hạ tầng cho phép.

## 13. Kiểm tra quyền thực tế và audit

Sau khi gán role, kiểm thử từ chính runtime của từng principal:

| Kiểm thử | CI publisher | TechDocs backend |
| --- | --- | --- |
| List đúng bucket/prefix | Cho phép | Cho phép |
| Đọc object TechDocs | Chỉ khi pipeline cần | Cho phép |
| Put object vào prefix entity | Cho phép | Bị từ chối |
| Delete object trong prefix entity | Cho phép khi republish cần | Bị từ chối |
| Ghi vào prefix entity khác | Bị từ chối nếu đã scope | Bị từ chối |
| Thay bucket/container policy | Bị từ chối | Bị từ chối |
| Xóa bucket/container | Bị từ chối | Bị từ chối |
| Public object hoặc thay ACL | Bị từ chối | Bị từ chối |

Kiểm tra log của cloud provider để xác nhận principal thực sự được sử dụng. Không chỉ dựa vào việc techdocs-cli publish thành công: hãy thử một thao tác ghi từ backend và xác nhận bị từ chối.

Nên bật audit log cho thao tác ghi/xóa object, thay policy và thay đổi IAM. Ghi nhận repository, branch, entity triplet, workflow run ID, principal và thời điểm publish. Không ghi credential hoặc access token.

## 14. Xử lý lỗi 401/403 và lỗi publisher

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| CI báo AccessDenied khi ListBucket | Thiếu quyền list hoặc prefix condition sai | Kiểm tra bucket ARN và s3:prefix |
| CI báo AccessDenied khi PutObject | Role không có quyền ghi object hoặc object ARN sai | Kiểm tra s3:PutObject và entity prefix |
| Publish thất bại khi dọn file cũ | Thiếu s3:DeleteObject/s3:DeleteObjectVersion | Bổ sung quyền xóa cần thiết cho CI |
| --skip-if-unchanged lỗi khi đọc metadata | CI thiếu quyền đọc object/metadata cần cho kiểm tra | Xem log SDK và bổ sung s3:GetObject nếu cần |
| Backend trả 403 khi xem TechDocs | Backend thiếu GetObject hoặc ListBucket | Kiểm tra role reader của runtime backend |
| Backend chỉ đọc được một entity | IAM prefix hoặc bucket root path giới hạn quá hẹp | Kiểm tra entity path và publisher config |
| CI publish sai vị trí | --entity sai namespace/kind/name | So khớp với catalog-info.yaml |
| GCS trả 403 | Service account hoặc Workload Identity thiếu role ở bucket | Kiểm tra principal, bucket scope và object permissions |
| Azure trả AuthorizationPermissionMismatch | Identity thiếu data-plane role hoặc role assignment chưa lan truyền | Kiểm tra Storage Blob Data Reader/Contributor và container scope |
| CI dùng nhầm credential | Static key hoặc environment variable ghi đè role mong muốn | Kiểm tra credential chain và bỏ key dùng chung |
| Backend vô tình cần quyền ghi | techdocs.builder vẫn là local | Chuyển sang external nếu CI là builder |
| Publish thành công nhưng Backstage chưa cập nhật | Cache hoặc đường dẫn entity/storage không khớp | Kiểm tra backend log, entity triplet và refresh/cache |

Phân biệt lỗi xác thực với lỗi phân quyền: 401 thường chỉ ra credential thiếu hoặc không hợp lệ; 403 thường cho thấy principal đã được nhận diện nhưng không có quyền hoặc bị policy từ chối. Cloud SDK có thể ánh xạ mã lỗi khác nhau, vì vậy hãy kiểm tra response và audit log gốc.

## 15. Bài thực hành: tách role CI writer và Backstage reader trên S3

### Mục tiêu

Thiết lập bucket company-techdocs cho Payments API với hai role độc lập:

- techdocs-ci-payments-api: publish site vào prefix của Payments API.
- backstage-techdocs-reader: đọc các site để phục vụ portal.

### Bước 1 — Tạo bucket private

- Tạo bucket dedicated cho TechDocs.
- Bật Block Public Access.
- Bật versioning nếu tổ chức cần khả năng khôi phục object.
- Chọn region phù hợp với backend và CI.
- Không cấp public read hoặc ACL cho object.

### Bước 2 — Tạo CI role

- Thiết lập trust OIDC chỉ cho repository và branch được bảo vệ.
- Gắn policy ListBucket giới hạn prefix Payments API.
- Gắn policy PutObject/DeleteObject/DeleteObjectVersion cho object prefix tương ứng.
- Bổ sung GetObject chỉ khi pipeline cần đọc metadata hoặc dùng tính năng skip-if-unchanged theo yêu cầu của publisher.
- Không cấp PutBucketPolicy, DeleteBucket hoặc quyền IAM administration.

### Bước 3 — Tạo backend role

- Gắn role vào service account/workload chạy Backstage.
- Cho phép ListBucket và GetObject trên prefix tài liệu cần phục vụ.
- Không cấp quyền ghi/xóa object.
- Không dùng chung role CI.

### Bước 4 — Cấu hình Backstage

~~~yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: company-techdocs
      region: ap-southeast-1
~~~

Đảm bảo runtime backend nhận role reader thông qua cơ chế IAM role của nền tảng.

### Bước 5 — Chạy CI publish

- Merge thay đổi docs vào branch được bảo vệ.
- CI assume role qua OIDC.
- Generate site.
- Publish đúng entity triplet.
- Xác minh object xuất hiện trong prefix Payments API.

### Bước 6 — Kiểm tra quyền

1. Mở TechDocs từ entity Payments API trong Backstage.
2. Xác nhận backend đọc được index.html và asset.
3. Thử upload object bằng identity backend; thao tác phải bị từ chối.
4. Thử xóa object bằng identity backend; thao tác phải bị từ chối.
5. Thử CI ghi vào prefix Inventory API; thao tác phải bị từ chối.
6. Thử CI publish lại Payments API; thao tác phải thành công.

### Tiêu chí hoàn thành

- CI và backend dùng hai identity khác nhau.
- CI chỉ ghi/xóa trong prefix được giao.
- Backend chỉ list/get tài liệu.
- Bucket không public.
- Workflow production chỉ nhận role từ branch/environment được tin cậy.
- Backstage xem được tài liệu sau publish.
- Audit log thể hiện đúng principal và thao tác.

## 16. Những sai lầm cần tránh

- **Dùng một access key cho cả CI và backend:** credential bị chia sẻ và không thể giới hạn theo trách nhiệm.
- **Cho backend quyền writer khi dùng external builder:** mở rộng quyền không cần thiết.
- **Quên quyền delete khi republish:** object cũ có thể còn lại hoặc publisher thất bại khi dọn nội dung.
- **Cấp Object Creator cho GCS mà không kiểm tra overwrite/delete:** role này không cho phép xem, xóa hoặc ghi đè object.
- **Cấp quyền ở toàn project/account:** phạm vi rộng hơn bucket/container cần thiết.
- **Để bucket public để frontend truy cập:** làm mất ranh giới kiểm soát ở TechDocs backend.
- **Cho fork pull request dùng OIDC writer role:** code không tin cậy có thể publish nội dung vào storage production.
- **Nhầm entity name với URL repository:** --entity phải là namespace/kind/name.
- **Không kiểm tra prefix chữ hoa/thường:** policy có thể không khớp object path.
- **Dùng role CI để xử lý thao tác quản trị bucket:** tách quyền vận hành hạ tầng khỏi quyền publish nội dung.

## 17. Checklist trước khi đưa TechDocs storage vào production

- [ ] Chọn builder external khi CI là thành phần generate/publish.
- [ ] Dùng object storage private và publisher thống nhất giữa CI/backend.
- [ ] Tạo identity riêng cho CI publisher và TechDocs backend.
- [ ] CI có quyền list, put và delete đúng phạm vi publish.
- [ ] Backend chỉ có quyền list/get trong external builder.
- [ ] Giới hạn object permission theo bucket/container và entity prefix khi có thể.
- [ ] Không cấp quyền quản trị bucket cho CI hoặc backend.
- [ ] Ưu tiên OIDC, workload identity hoặc managed identity.
- [ ] Không lưu access key trong Git hoặc log.
- [ ] Trust policy của CI chỉ chấp nhận repository/branch/environment được bảo vệ.
- [ ] Không cấp writer credential cho fork pull request.
- [ ] --entity khớp namespace/kind/name của Catalog entity.
- [ ] Kiểm tra quyền delete khi publish lại và hành vi versioning/retention.
- [ ] Kiểm thử backend đọc được nhưng không ghi/xóa được.
- [ ] Kiểm thử CI không thể ghi vào entity prefix khác.
- [ ] Bật audit log cho object write/delete và thay đổi IAM.
- [ ] Có quy trình rotation/thu hồi credential và xử lý sự cố publish.
- [ ] Kiểm tra log TechDocs backend và cloud provider sau triển khai.

## Tài liệu tham khảo

- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/): workflow checkout, generate và publish từ CI.
- [Backstage — Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/): cấu hình GCS, S3, Azure và quyền storage.
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/): builder local/external và publisher.
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/): lệnh generate/publish và entity triplet.
- [Backstage — Threat Model](https://backstage.io/docs/next/overview/threat-model/): trách nhiệm operator với quyền truy cập external storage.
- [Google Cloud — Cloud Storage IAM Roles](https://cloud.google.com/storage/docs/access-control/iam-roles): Storage Object Viewer và Storage Object Admin.
- [Microsoft — Azure Built-in Storage Roles](https://learn.microsoft.com/azure/role-based-access-control/built-in-roles/storage): Storage Blob Data Reader và Storage Blob Data Contributor.

> **Lưu ý phiên bản:** Quyền cần thiết có thể thay đổi theo phiên bản TechDocs publisher, CLI và cloud SDK. Bài dùng quyền tối thiểu được tài liệu Backstage công bố cho S3 và các role data-plane tương ứng của GCS/Azure. Trước production, chạy thử publish/re-publish trên bucket thử nghiệm, xác minh audit log và thu hẹp policy theo đúng prefix/entity của portal.

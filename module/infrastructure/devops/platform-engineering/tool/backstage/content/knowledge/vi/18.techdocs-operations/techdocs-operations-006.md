# Kiểm soát quyền truy cập tài liệu ở backend và hệ thống lưu trữ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt authentication với authorization khi người dùng đọc TechDocs.
- Giải thích vì sao TechDocs mặc định hiển thị tài liệu cho người dùng Backstage đã đăng nhập.
- Dùng Catalog entity read permission để giới hạn quyền xem tài liệu theo owner hoặc nhóm.
- Phân biệt quyền đọc source repository, quyền đọc site đã generate và quyền publish site.
- Thiết kế TechDocs backend làm lớp trung gian duy nhất truy cập storage.
- Cấp quyền tối thiểu cho CI publisher và TechDocs backend trên S3 hoặc object storage tương đương.
- Bảo vệ local filesystem, SCM credential, cache và search index.
- Kiểm thử quyền truy cập bằng nhiều danh tính và kiểm tra đường truy cập trực tiếp.

## 1. Vì sao TechDocs cần chính sách truy cập riêng?

TechDocs lưu tài liệu kỹ thuật dưới dạng Markdown trong repository, sau đó tạo website tĩnh để hiển thị trong Backstage. Nhiều tài liệu có thể chứa thông tin chỉ dành cho một nhóm: sơ đồ mạng nội bộ, quy trình xử lý sự cố, hướng dẫn khôi phục dữ liệu, cấu hình tích hợp hoặc chi tiết về môi trường production.

Khi một Component được đăng ký trong Software Catalog, TechDocs Reader có thể tìm và hiển thị site của Component đó. Trong cấu hình mặc định, tài liệu TechDocs được hiển thị cho tất cả người dùng Backstage. Việc người dùng đã đăng nhập không có nghĩa họ đương nhiên được phép đọc mọi loại tài liệu theo chính sách bảo mật của tổ chức.

Backstage cho phép giới hạn quyền xem TechDocs bằng cách cấu hình view permission cho Catalog. Đồng thời, operator phải bảo vệ nơi lưu các file đã generate để người dùng không thể bỏ qua Backstage và truy cập trực tiếp vào object storage. Đây là hai lớp kiểm soát có nhiệm vụ khác nhau. [Backstage Threat Model](https://backstage.io/docs/next/overview/threat-model/)

Với module **DEVOPS_BACKSTAGE**, cần xem quyền truy cập tài liệu là một phần của quản trị ownership và developer portal. Mục tiêu là để đúng người đọc được tài liệu cần thiết, trong khi CI/CD và backend chỉ có credential đủ cho nhiệm vụ của chúng.

## 2. Phân biệt authentication và authorization

Hai khái niệm này thường bị gộp thành một:

| Khái niệm | Câu hỏi | Ví dụ trong TechDocs |
| --- | --- | --- |
| **Authentication** | Người gửi request là ai? | Người dùng đăng nhập qua OIDC và được ánh xạ thành user:default/alice |
| **Authorization** | Danh tính đó được phép làm gì? | Alice chỉ được đọc tài liệu của Component do nhóm mình sở hữu |

Authentication được thực hiện bởi Auth plugin hoặc một authenticating proxy được cấu hình phù hợp. Khi đăng nhập, Backstage cần ánh xạ danh tính bên ngoài thành entity User trong Catalog. Thông tin membership của Group được dùng để xác định ownership.

Authorization được thực hiện bằng Permission Framework. Permission policy nhận danh tính và permission cần kiểm tra, sau đó quyết định cho phép, từ chối hoặc trả về điều kiện cần thỏa mãn. Plugin backend có trách nhiệm thực thi quyết định đó. [Authentication](https://backstage.io/docs/auth/) · [Permissions Overview](https://backstage.io/docs/permissions/overview/)

### 2.1. Luồng kiểm tra quyền khi đọc TechDocs

~~~mermaid
flowchart TD
    U[Developer] --> AUTH[Backstage sign-in]
    AUTH --> ID[User identity + group claims]
    ID --> READER[TechDocs Reader]
    READER --> CAT[Catalog entity lookup]
    CAT --> POLICY[Permission Policy]
    POLICY -->|Allowed| TD[techdocs-backend]
    POLICY -->|Denied| DENY[Access denied / entity unavailable]
    TD --> STORE[(Private TechDocs storage)]
    STORE --> TD
    TD --> READER
    READER --> U
~~~

Luồng này thể hiện hai quyết định:

1. Backstage xác định danh tính và kiểm tra người dùng có được xem Catalog entity hay không.
2. TechDocs backend lấy các file site từ storage bằng credential của backend.

Storage credential của backend không phải danh tính người dùng. Backend là service account có quyền đọc file; Permission Framework quyết định người dùng nào được xem entity và tài liệu tương ứng trong portal.

## 3. Mô hình mặc định và giới hạn cần hiểu rõ

TechDocs có hai kiểu build phổ biến:

- **Basic/local builder:** TechDocs backend tạo tài liệu khi cần, lưu site trên filesystem hoặc publisher được cấu hình.
- **Recommended/external builder:** CI/CD tạo site và publish lên object storage; TechDocs backend chỉ đọc site để phục vụ Reader.

Dù dùng kiểu nào, mặc định mọi người dùng Backstage đều có thể xem tài liệu TechDocs. Threat Model của Backstage nêu rõ có thể giới hạn quyền xem TechDocs site bằng cách cấu hình view permission cho Catalog.

Điều này có một hệ quả quan trọng: quyền đọc Catalog entity là lớp kiểm soát được tài liệu TechDocs sử dụng. Nếu một tổ chức muốn mọi người nhìn thấy metadata Component nhưng chỉ một số nhóm được đọc nội dung TechDocs, cần đánh giá mức độ hạt của chính sách. Chỉ giới hạn catalog.entity.read có thể làm entity không còn xuất hiện trong Catalog đối với người không có quyền, chứ không chỉ ẩn riêng tab TechDocs.

Khi yêu cầu bảo mật cần tách quyền xem metadata và quyền xem tài liệu, hãy thiết kế thêm authorization ở backend TechDocs hoặc một lớp dịch vụ riêng có kiểm tra quyền theo entity. Không nên giả định việc ẩn tab bằng frontend đã bảo vệ API.

## 4. Dùng Catalog entity read permission để giới hạn tài liệu

Catalog cung cấp resource permission catalog.entity.read, được export dưới tên catalogEntityReadPermission từ alpha entry point của package Catalog common. Permission này kiểm soát các thao tác đọc một hoặc nhiều entity. Khi request không được authorize, entity có thể xuất hiện như không tồn tại trong frontend và API response.

Có thể bắt đầu bằng quy tắc đơn giản: người dùng chỉ đọc được entity nếu họ là owner hoặc là thành viên của Group owner. Ví dụ, Component orders-api có:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

User thuộc Group payments-platform có thể được cấp quyền đọc entity theo ownership rule. User không thuộc nhóm này sẽ không được xem entity theo chính sách đó.

### 4.1. Ví dụ permission policy theo owner

Đoạn code sau minh họa phần xử lý catalog.entity.read trong Permission Policy. Các API Catalog permission/rule đang ở alpha, vì vậy cần đối chiếu phiên bản package của Backstage đang cài.

~~~ts
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  catalogEntityReadPermission,
} from '@backstage/plugin-catalog-common/alpha';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import { UserInfoService } from '@backstage/backend-plugin-api';

export class CatalogReadPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ) {
    if (isPermission(request.permission, catalogEntityReadPermission)) {
      const ownershipEntityRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipEntityRefs,
        }),
      );
    }

    // Kết hợp các quy tắc permission còn lại của tổ chức tại đây.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

ownershipEntityRefs có thể chứa User và Group references mà Backstage dùng để xác định quyền sở hữu. Rule isEntityOwner so khớp các reference này với trường spec.owner của entity.

Đây là ví dụ minh họa cho nhánh Catalog read, không phải một policy hoàn chỉnh để copy vào production. Một policy thực tế cần định nghĩa rõ quyền đọc các resource khác như search, TechDocs actions và các plugin liên quan. Tránh một nhánh mặc định ALLOW rộng nếu mục tiêu là deny-by-default.

### 4.2. Phân quyền theo nhóm tài liệu

Nếu tài liệu được chia theo nhiều nhóm, có thể dùng ownership hoặc custom permission rule để biểu diễn điều kiện:

| Loại tài liệu | Điều kiện gợi ý |
| --- | --- |
| Tài liệu dùng chung | Cho phép toàn bộ nhóm nhân viên nội bộ |
| Tài liệu của một service | Cho phép owner Group và nhóm vận hành liên quan |
| Tài liệu production nhạy cảm | Chỉ cho phép nhóm SRE/Platform được chỉ định |
| Tài liệu chỉ dành cho security | Chỉ cho phép Security Group |

Nếu owner nghiệp vụ của Component không trùng với nhóm được đọc tài liệu, không nên thay đổi spec.owner chỉ để dùng nó như một ACL. Hãy tạo custom permission rule hoặc backend authorization chuyên biệt để so khớp nhóm được phép với danh tính người dùng.

### 4.3. Đồng bộ User và Group

Chính sách theo owner chỉ chính xác khi dữ liệu identity chính xác. Hãy kiểm tra:

- Sign-in resolver ánh xạ đúng người dùng thành User entity.
- Group membership được ingest từ nguồn tổ chức đáng tin cậy.
- User token và UserInfoService trả về ownership references mong đợi.
- User bị xóa khỏi Group sẽ mất quyền sau khi dữ liệu identity được cập nhật.
- Không cho người dùng tùy ý đăng ký User/Group entity giả nếu Catalog đang được dùng làm nguồn dữ liệu tổ chức.

Nếu Group membership không được đồng bộ, một user hợp lệ có thể bị từ chối hoặc một user đã rời nhóm vẫn giữ quyền ngoài dự kiến.

## 5. TechDocs backend là lớp trung gian truy cập storage

TechDocs Reader gửi request tới techdocs-backend với entity reference và đường dẫn trang. Backend lấy HTML, CSS, hình ảnh và metadata từ publisher/storage rồi trả nội dung cho Reader.

Kiến trúc khuyến nghị:

~~~mermaid
flowchart LR
    CI[CI/CD publisher] -->|Write credential| S[(Private object storage)]
    Reader[TechDocs Reader] -->|Backstage identity| API[techdocs-backend]
    API -->|Read credential| S
    API --> Reader
    Catalog[Catalog + Permission Policy] --> Reader
    Catalog --> API
~~~

Nên giữ bucket/container riêng tư và chỉ cho TechDocs backend đọc file khi phục vụ Reader. Không cấp credential storage cho trình duyệt và không bật public-read cho bucket chỉ để TechDocs hiển thị được.

Nếu Reader truy cập trực tiếp URL object storage công khai, người dùng có thể bỏ qua Permission Framework của Backstage bằng cách gọi URL đó. Khi đó chính sách Catalog không còn bảo vệ được nội dung.

### 5.1. Phân biệt quyền của các thành phần

| Thành phần | Quyền cần có trong mô hình external builder |
| --- | --- |
| Developer dùng Reader | Gọi Backstage API theo identity đã xác thực |
| Catalog/Permission backend | Đọc entity và đánh giá policy |
| TechDocs backend | Đọc object và metadata từ storage |
| CI/CD publisher | Ghi site mới và dọn object cũ khi publish lại |
| Storage administrator | Quản trị bucket, policy, lifecycle và audit |

Với external builder, TechDocs backend không cần quyền publish. CI/CD không cần quyền đọc tất cả tài liệu nếu pipeline chỉ publish site của entity mà nó sở hữu.

Với local builder, TechDocs backend vừa tạo site vừa publish nên credential của nó cần thêm quyền ghi vào publisher. Đây là khác biệt cần tính đến khi chuyển từ Basic sang Recommended deployment.

## 6. Cấu hình storage riêng tư và quyền tối thiểu

### 6.1. AWS S3

Tạo bucket riêng cho TechDocs, bật Block Public Access và cấu hình bucket policy chỉ cho phép các IAM role cần thiết. Ví dụ cấu hình Backstage:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
~~~

Không ghi access key hoặc secret key trực tiếp vào Git. Ưu tiên IAM role/workload identity trên môi trường triển khai như EKS, ECS hoặc EC2. [Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/)

### 6.2. Tách IAM policy đọc và ghi

Theo hướng dẫn S3 của TechDocs, quyền tối thiểu để đọc site gồm:

- s3:ListBucket trên bucket.
- s3:GetObject trên object trong bucket.

Quyền tối thiểu để publish site gồm:

- s3:ListBucket trên bucket.
- s3:PutObject trên object.
- s3:DeleteObject và s3:DeleteObjectVersion để xóa nội dung cũ khi publish lại.

Policy đọc dành cho TechDocs backend:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::techdocs-private"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::techdocs-private/*"
    }
  ]
}
~~~

Policy ghi dành cho CI publisher:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::techdocs-private"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:DeleteObject",
        "s3:DeleteObjectVersion"
      ],
      "Resource": "arn:aws:s3:::techdocs-private/*"
    }
  ]
}
~~~

Đây là mẫu policy để hiểu phạm vi hành động. Khi triển khai thật, hãy thay tên bucket, bổ sung điều kiện theo môi trường/tổ chức và kiểm tra các yêu cầu của publisher/version đang dùng. s3:PutObjectAcl chỉ cần cho một số quy trình migration object cũ, không nên thêm mặc định nếu pipeline không thực hiện migration.

### 6.3. Google Cloud Storage và Azure Blob Storage

Nguyên tắc tương tự áp dụng cho GCS và Azure:

- Dùng bucket/container riêng tư.
- Dùng service account hoặc workload identity cho TechDocs backend.
- Dùng identity riêng cho CI publisher.
- Backend external builder chỉ cần quyền đọc object và metadata cần thiết.
- CI cần quyền tạo object và cập nhật/xóa object theo quy trình publish.

Tài liệu cấu hình GCS của TechDocs mô tả service account và custom role; tài liệu Azure mô tả vai trò Storage Blob Data Reader cho external publisher/backend chỉ đọc và vai trò có quyền ghi khi cần publish. Hãy chọn role hẹp nhất tương ứng với provider và quy trình thực tế.

### 6.4. Local filesystem publisher

Nếu dùng publisher.type: local, site được lưu trên filesystem của TechDocs backend. Operator phải:

- Giới hạn quyền đọc/ghi thư mục publish cho OS user chạy Backstage.
- Không phục vụ trực tiếp thư mục publish như một static web root công khai.
- Dùng persistent volume phù hợp nếu backend chạy container hoặc nhiều replica.
- Bảo vệ backup và snapshot chứa site đã generate.
- Kiểm tra quyền file sau khi deploy hoặc restore.

Threat Model của Backstage nhấn mạnh operator chịu trách nhiệm bảo vệ file permissions tại nơi lưu asset khi dùng local builder. [Backstage Threat Model](https://backstage.io/docs/next/overview/threat-model/)

## 7. Bảo vệ nguồn tài liệu trong SCM

TechDocs source có thể nằm trong repository riêng tư. Khi backend cần chuẩn bị source để build, nó sử dụng SCM integration hoặc UrlReaderService theo cấu hình của Backstage.

Điều này tạo ra một ranh giới cần hiểu rõ:

- SCM credential cho phép backend đọc source repository.
- Catalog permission quyết định người dùng nào được xem entity/TechDocs trong Backstage.
- Storage credential cho phép backend đọc site đã generate.

Credential của backend thường là service credential. Nó không tự động phản ánh quyền Git của người dùng đang mở Reader. Vì vậy, không nên cho rằng repository private trên GitHub/GitLab đã tự động làm cho TechDocs Reader chỉ hiển thị với những người có quyền SCM.

### 7.1. Giới hạn UrlReaderService

Backstage Threat Model lưu ý UrlReaderService hoạt động trong service context, không tích hợp trực tiếp với permission của người dùng. Cấu hình backend.reading.allow xác định các host mà backend được phép đọc. Hãy giới hạn danh sách này ở những host thực sự cần thiết.

Không cho phép backend đọc tùy ý mọi URL. Các endpoint metadata của cloud provider hoặc dịch vụ nội bộ nhạy cảm không nên nằm trong allowlist. Nếu dùng placeholder resolver của Catalog hoặc plugin khác để đọc nội dung bên ngoài, hãy đánh giá liệu thao tác đọc đó có vượt qua quyền truy cập SCM của người dùng hay không.

### 7.2. Quản lý credential

- Dùng GitHub App, GitLab bot hoặc service account chuyên dụng với quyền đọc repository cần thiết.
- Lưu credential trong secret manager hoặc cơ chế secret của môi trường triển khai.
- Không commit token vào app-config.yaml, Docker image hoặc repository tài liệu.
- Xoay vòng credential theo chính sách tổ chức.
- Audit các repository mà service identity có thể đọc.
- Tách identity của CI publisher với identity đọc source nếu quy trình yêu cầu.

## 8. Search, cache và các đường truy cập phụ

Chỉ bảo vệ tab TechDocs là chưa đủ nếu nội dung còn xuất hiện qua một đường truy cập khác.

### 8.1. Search index

TechDocs có thể được đưa vào Backstage Search thông qua TechDocs collator. Nếu tài liệu có phân loại hạn chế, hãy xác minh:

- Entity bị hạn chế có bị loại khỏi kết quả tìm kiếm của người không có quyền hay không.
- Title, snippet và metadata có làm lộ thông tin nhạy cảm hay không.
- Search API có áp dụng cùng quy tắc visibility với Catalog entity read permission hay không.
- Người dùng không có quyền có thể truy cập document URL hoặc API result trực tiếp hay không.

Không giả định rằng ẩn trang Reader tự động xóa các bản ghi đã được index trong Search. Hãy kiểm thử theo phiên bản plugin và cấu hình search đang triển khai.

### 8.2. Cache

TechDocs backend có thể cache response để giảm độ trễ khi storage nằm xa backend. Cache là cơ chế hiệu năng, không phải cơ chế authorization.

Khi bật cache:

- Bảo đảm request vẫn đi qua kiểm tra quyền trước khi trả nội dung.
- Không chia sẻ response đã được authorize cho một user sang một user khác nếu policy có phạm vi theo user.
- Kiểm tra invalidation khi entity bị xóa, tài liệu được thay thế hoặc quyền bị thu hồi.
- Xác minh hành vi sau khi permission policy thay đổi.

### 8.3. Truy cập trực tiếp và frontend

Các URL storage, route TechDocs backend và endpoint search cần được kiểm tra độc lập. Việc ẩn nút hoặc tab trong frontend chỉ cải thiện trải nghiệm; nó không bảo vệ API nếu backend không thực thi authorization.

TechDocs frontend có bước sanitize HTML và loại bỏ JavaScript từ site được generate trước khi render. Đây là biện pháp giảm rủi ro nội dung chủ động/XSS, không phải cơ chế phân quyền đọc tài liệu.

## 9. Phân biệt quyền techdocs.actions.read với quyền đọc tài liệu

Trong Backstage v1.56, TechDocs backend đăng ký action get-techdocs-metadata với Actions Registry và bổ sung permission techdocs.actions.read để kiểm soát việc liệt kê/gọi các TechDocs actions đã đăng ký.

Permission này dành cho Actions Registry. Nó không phải là một permission tổng quát thay thế Catalog entity read permission để kiểm soát ai được mở TechDocs Reader. Khi thiết kế policy, hãy phân biệt:

| Permission | Phạm vi |
| --- | --- |
| catalog.entity.read | Đọc Catalog entity; đây là cơ chế được Threat Model chỉ ra để giới hạn quyền xem TechDocs site |
| techdocs.actions.read | Đọc/thực thi các TechDocs actions được đăng ký trong Actions Registry |
| IAM s3:GetObject hoặc quyền tương đương | TechDocs backend đọc object storage |
| IAM s3:PutObject hoặc quyền tương đương | CI publisher ghi site vào storage |

techdocs.actions.read được export từ alpha entry point trong phiên bản tương ứng; hãy kiểm tra release notes và API của Backstage đang cài trước khi sử dụng. [Backstage v1.56.0](https://backstage.io/docs/next/releases/v1.56.0/)

## 10. Kiểm thử chính sách truy cập

Hãy kiểm thử quyền theo danh tính và đường truy cập, không chỉ kiểm tra một lần mở trang bằng tài khoản admin.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Người chưa đăng nhập | Không đọc được Backstage API bảo vệ |
| Nhân viên không thuộc owner Group | Không xem được entity/TechDocs bị giới hạn |
| Thành viên owner Group | Xem được entity và TechDocs theo policy |
| Thành viên vừa bị xóa khỏi Group | Mất quyền sau khi identity/group membership được đồng bộ |
| Request trực tiếp tới S3/GCS URL | Bị từ chối nếu không có IAM credential hợp lệ |
| TechDocs backend dùng read-only role | Đọc được object, không thể publish hoặc xóa |
| CI dùng publisher role | Publish được site nhưng không có quyền quản trị bucket |
| Người dùng không có quyền gọi Search API | Không nhận được title/snippet của tài liệu bị hạn chế |
| User truy cập route backend trực tiếp | Backend vẫn thực thi authentication/authorization như yêu cầu |

### 10.1. Kiểm tra đường truy cập trực tiếp

Sau khi cấu hình policy:

1. Đăng nhập bằng một user thuộc owner Group.
2. Mở TechDocs của Component được bảo vệ.
3. Đăng nhập bằng user không thuộc Group đó.
4. Thử mở cùng entity URL trong Reader.
5. Gọi API Catalog entity bằng token của user không có quyền.
6. Thử gọi TechDocs backend route bằng token đó.
7. Thử truy cập object URL từ trình duyệt không có cloud credential.
8. Kiểm tra kết quả Search bằng cả hai user.
9. Gỡ user khỏi Group, đồng bộ identity rồi lặp lại các bước kiểm tra.

Không dùng tài khoản admin để xác nhận policy đã hoạt động. Admin thường có quyền rộng và có thể che giấu lỗi cấu hình.

### 10.2. Kiểm tra sau khi thu hồi quyền

Khi user bị loại khỏi một Group hoặc một Component đổi owner:

- Kiểm tra token/ownership claims đã phản ánh membership mới.
- Kiểm tra Catalog API từ chối entity read.
- Kiểm tra Reader không tiếp tục hiển thị nội dung do state cũ.
- Kiểm tra cache và Search không còn trả nội dung ngoài quyền.
- Kiểm tra URL object storage không thể truy cập trực tiếp.

Thu hồi quyền cần được kiểm tra end-to-end, vì dữ liệu identity, cache và search index có thể có chu kỳ cập nhật khác nhau.

## 11. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Tất cả nhân viên đều xem được TechDocs | Chưa cấu hình Catalog view permission hoặc policy đang allow rộng | Kiểm tra permission backend và policy cho catalog.entity.read |
| Owner không xem được tài liệu | Sign-in resolver hoặc Group membership không đúng | Kiểm tra User entity, ownership refs và dữ liệu Group |
| Entity biến mất khỏi Catalog | Read permission bị từ chối | Kiểm tra policy; Catalog có thể biểu diễn entity bị cấm như không tồn tại |
| Reader báo lỗi storage | Backend thiếu GetObject/ListBucket hoặc cấu hình bucket sai | Kiểm tra IAM role và publisher config |
| CI publish thất bại | Thiếu PutObject, ListBucket hoặc quyền xóa object cũ | Kiểm tra writer role theo đúng thao tác publisher cần |
| Backend có thể ghi/xóa bucket dù dùng external builder | Backend được cấp quyền rộng hơn nhu cầu | Tách role reader và writer |
| Người dùng mở được URL S3 trực tiếp | Bucket/object đang public hoặc URL được phát hành không có kiểm soát | Tắt public access và chỉ cho backend truy cập |
| User không có SCM access vẫn đọc TechDocs | Backend dùng service credential để đọc repository | Dùng Catalog permission/backend authorization để kiểm soát Reader |
| User bị gỡ khỏi Group nhưng vẫn xem được | Identity claims, cache hoặc search index chưa cập nhật | Kiểm tra chu kỳ đồng bộ và invalidation |
| Tab bị ẩn nhưng API vẫn trả nội dung | Chỉ kiểm soát frontend | Bảo vệ route backend và kiểm thử request trực tiếp |
| techdocs.actions.read không chặn Reader | Dùng permission dành cho Actions Registry để kỳ vọng bảo vệ site | Dùng Catalog entity read policy hoặc backend authorization riêng |

## 12. Quy trình triển khai quyền truy cập cho TechDocs

Một quy trình triển khai có thể thực hiện theo thứ tự:

1. **Phân loại tài liệu:** xác định site nào dùng chung nội bộ, site nào chỉ dành cho owner hoặc nhóm đặc quyền.
2. **Chuẩn hóa ownership:** bảo đảm mỗi Component có owner Group chính xác trong Catalog.
3. **Xác thực identity:** cấu hình sign-in resolver và đồng bộ User/Group từ nguồn đáng tin cậy.
4. **Bật Permission Framework:** cài permission backend và triển khai policy có quy tắc Catalog entity read.
5. **Bảo vệ source:** giới hạn SCM integration và backend.reading.allow ở các host cần thiết.
6. **Chọn publisher:** ưu tiên external builder với object storage riêng tư cho production.
7. **Tách credential:** CI có quyền publish; TechDocs backend có quyền đọc.
8. **Bảo vệ network/storage:** không public bucket, không expose credential cho browser và giới hạn đường truy cập.
9. **Kiểm tra Search/cache:** bảo đảm kết quả phụ tuân theo cùng chính sách visibility.
10. **Kiểm thử và audit:** chạy access matrix bằng user thật, kiểm tra direct API và ghi nhận các lần truy cập bị từ chối.

## 13. Bài tập thực hành

### Bài tập A — Phân quyền theo owner

Component orders-api có owner là group:default/payments-platform. Một nhân viên thuộc Group này và một nhân viên thuộc Group marketing.

Yêu cầu:

1. Mô tả cách Backstage xác định ownership references của mỗi user.
2. Viết nhánh policy cho catalog.entity.read dùng isEntityOwner.
3. Dự đoán kết quả khi hai user mở TechDocs.
4. Giải thích tác động khi Group membership thay đổi.

### Bài tập B — Tách quyền CI và backend

Tổ chức dùng S3 làm TechDocs publisher với external builder.

Yêu cầu:

1. Viết policy reader gồm ListBucket và GetObject.
2. Viết policy writer gồm ListBucket, PutObject, DeleteObject và DeleteObjectVersion.
3. Giải thích vì sao backend không cần quyền ghi trong mô hình external.
4. Nêu cách sử dụng IAM role thay cho access key tĩnh.

### Bài tập C — Bảo vệ tài liệu của repository riêng tư

Backend dùng GitHub App để đọc repository private. Một user không có quyền GitHub vẫn mở được Component trong Backstage.

Yêu cầu:

1. Giải thích vì sao SCM credential của backend không tự động trở thành ACL theo user.
2. Xác định vai trò của Catalog permission.
3. Đề xuất cách giới hạn backend.reading.allow.
4. Thiết kế test để chứng minh user ngoài owner Group không đọc được tài liệu.

### Bài tập D — Tìm đường truy cập bỏ qua Reader

Bucket TechDocs đang bật public-read để người dùng tải ảnh và HTML nhanh hơn.

Yêu cầu:

1. Phân tích cách user có thể bỏ qua Backstage Permission Framework.
2. Đề xuất cấu hình private bucket và backend-only access.
3. Nêu các quyền IAM cần có cho CI và backend.
4. Kiểm tra cache, Search và API route để tránh lộ nội dung.

### Bài tập E — Thiết kế access matrix

Một portal có tài liệu dùng chung, tài liệu của từng service, tài liệu production và tài liệu Security.

Yêu cầu:

1. Xây dựng ma trận user/group/permission cho từng loại tài liệu.
2. Xác định phần nào có thể dùng spec.owner và phần nào cần custom rule.
3. Phân biệt quyền xem entity với quyền xem nội dung tài liệu.
4. Đề xuất quy trình audit và thu hồi quyền.

## 14. Ghi nhớ

Authentication xác định người dùng; Permission Framework quyết định người dùng được đọc entity nào; TechDocs backend lấy site bằng service credential; object storage chỉ nên cho phép các identity cần thiết truy cập. Trong mô hình external builder, CI publisher cần quyền ghi còn TechDocs backend cần quyền đọc.

Hãy bảo vệ cả đường đọc trong Backstage lẫn đường truy cập trực tiếp tới storage. Dùng Catalog view permission hoặc backend authorization theo entity, đồng bộ User/Group chính xác, giữ bucket riêng tư, tách IAM role reader/writer và kiểm thử Search, cache cùng API route. Khi các lớp này được cấu hình nhất quán, TechDocs có thể phục vụ tài liệu theo đúng phạm vi trách nhiệm của từng nhóm.

## Tài liệu chính thức để đối chiếu

- [Backstage Threat Model — TechDocs](https://backstage.io/docs/next/overview/threat-model/)
- [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Using Cloud Storage for TechDocs generated files](https://backstage.io/docs/features/techdocs/using-cloud-storage/)
- [Backstage Permissions Overview](https://backstage.io/docs/permissions/overview/)
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Authentication in Backstage](https://backstage.io/docs/auth/)
- [catalogEntityReadPermission API](https://backstage.io/api/stable/variables/_backstage_plugin-catalog-common.plugins_catalog-common_src_alpha.catalogEntityReadPermission.html)
- [techdocsActionsReadPermission API](https://backstage.io/api/next/variables/_backstage_plugin-techdocs-common.plugins_techdocs-common_src_alpha.techdocsActionsReadPermission.html)
- [Backstage v1.56.0 Release Notes](https://backstage.io/docs/next/releases/v1.56.0/)

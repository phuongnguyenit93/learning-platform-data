# Quyền IAM, service account và giới hạn truy cập dữ liệu

Kết nối cloud với Datadog là cấp cho một identity khả năng đọc những nguồn dữ liệu đã chọn, rồi đưa dữ liệu đó vào một tổ chức quan sát. Một cấu hình đúng cần trả lời được ai được xác thực, được làm gì, trên tài nguyên nào và ai sẽ xem dữ liệu sau khi nó được thu.

Bài này giải thích các lớp quyền trong AWS, Google Cloud, Azure và workloads Kubernetes/serverless. Các ví dụ là mô hình để đọc và thiết kế quyền; không có một policy chung dùng nguyên vẹn cho mọi tài khoản hoặc mọi tính năng Datadog. Danh sách quyền thực tế phải được đối chiếu với integration, site, partition và các tính năng đang bật.

## 1. Bốn câu hỏi khác nhau về truy cập

| Câu hỏi | Lớp cấu hình | Ví dụ |
| --- | --- | --- |
| Ai có thể cấu hình kết nối? | Quyền của người hoặc pipeline thiết lập | Tạo role, sửa trust, cấp binding, cấu hình integration |
| Ai được xác thực để thu? | Identity và trust/authentication | Datadog assume role hoặc impersonate service account |
| Identity đó được đọc gì? | Authorization và resource scope | Metrics, metadata, events/logs tại account/project/subscription cụ thể |
| Ai được xem/sửa dữ liệu trong Datadog? | Datadog access controls | Role của người dùng, quyền theo sản phẩm/resource |

Một người có quyền cài integration không có nghĩa runtime collector cần giữ cùng quyền quản trị đó. Một collector đọc được cloud metrics cũng không có nghĩa mọi người trong Datadog nên được xem mọi dữ liệu đã thu.

Mô hình:

```mermaid
flowchart LR
    U[Người hoặc pipeline thiết lập] --> C[Cấu hình trust và quyền]
    C --> I[Identity thu thập]
    I --> R[Cloud resources trong scope]
    R --> D[Datadog organization]
    D --> V[Người dùng và automation có quyền phù hợp]
```

Khi chẩn đoán, xác định lỗi nằm ở cạnh nào của sơ đồ. Sửa role cloud không giải quyết một user thiếu quyền cấu hình integration trong Datadog; cấp Datadog Admin không làm một API cloud đang bị deny trở thành allowed.

## 2. Authentication khác authorization

Authentication xác định caller là ai hoặc caller có thể dùng identity nào. Authorization xác định identity đó được thực hiện hành động gì trên tài nguyên.

| Tình huống | Hướng suy luận |
| --- | --- |
| Không assume/impersonate được identity | Kiểm tra trust, principal, token/credential, tenant/partition |
| Assume/impersonate được nhưng một API báo denied | Kiểm tra role permissions, resource scope, conditions và policy khác |
| API thành công nhưng không thấy dữ liệu mới | Kiểm tra collection settings, source có dữ liệu, độ trễ và query |
| Dữ liệu tới nhầm nơi | Kiểm tra organization/site, identity mapping và integration entry |

Ví dụ AWS: trust policy của role có thể cho phép Datadog assume role, nhưng permission policy không cho đọc một dịch vụ cần theo dõi. Hai phần đó phải được kiểm tra riêng.

Ví dụ Google Cloud: principal có thể được phép impersonate một service account, nhưng service account không có quyền đọc metrics trong project đích. Thêm lại token không giải quyết scope IAM còn thiếu.

Một lỗi denied của đúng API là bằng chứng cụ thể. Không thay nó bằng suy đoán “key hỏng” rồi tạo credentials mới liên tục.

## 3. Thiết kế hợp đồng dữ liệu trước khi cấp quyền

Một hợp đồng thu thập nhỏ có thể là:

```text
Mục tiêu: CPU và trạng thái VM của môi trường lab
Nguồn: cloud metrics và resource metadata
Scope: một account/project/subscription hoặc nhóm tài nguyên đã chọn
Identity: role/service account/service principal riêng
Không nằm trong mục tiêu: nội dung database, secret payload, logs ứng dụng
Datadog đích: organization và site xác định
Owner: nhóm vận hành và người quản lý IAM
Bằng chứng: một metric mới, metadata đúng, nguồn ngoài scope không bị thu theo thiết kế
```

Câu “read-only monitoring” chưa đủ vì dữ liệu đọc có thể rất khác nhau:

| Loại dữ liệu đọc | Mức thông tin có thể lộ ra |
| --- | --- |
| Metrics | Tải, capacity, usage và hoạt động hệ thống |
| Resource metadata/tags | Tên dịch vụ, topology, ownership, môi trường |
| Logs | Payload, lỗi, identifiers hoặc nội dung ứng dụng |
| Configuration/IAM metadata | Quan hệ quyền, endpoint và cấu hình kiến trúc |
| Secret payload/data plane | Credentials hoặc dữ liệu nghiệp vụ trực tiếp |

Không dùng một role có tên chứa chữ Viewer/Reader làm bằng chứng rằng nó chỉ đọc đúng những gì nhóm đã thống nhất. Đọc actions/permissions, scope và khả năng kế thừa thực tế.

Mỗi tính năng mới như resource inventory, cloud security, log archive hoặc cost collection có thể thêm yêu cầu quyền. Đánh giá theo mục tiêu mới thay vì âm thầm mở rộng role ban đầu.

## 4. AWS: role delegation có hai phần chính

Với luồng role delegation được integration hỗ trợ, bạn tạo IAM role trong AWS account của mình. Datadog được tin cậy để assume role đó và dùng quyền đã cấp để đọc nguồn AWS.

AWS phân biệt thông tin principal/external ID trong trust relationship với actions/resources trong permission policy. Role delegation tránh chia sẻ long-term credentials của một IAM user cho bên thứ ba. [Tài liệu AWS về third-party role access](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_common-scenarios_third-party.html).

Mô hình trust policy minh họa cho AWS commercial partition:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::<DATADOG_PRINCIPAL_ACCOUNT_ID>:root"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "sts:ExternalId": "<EXTERNAL_ID_FROM_DATADOG_SETUP>"
        }
      }
    }
  ]
}
```

Đây không phải policy hoàn chỉnh để deploy. Lấy principal, external ID, role/access type và partition từ hướng dẫn thiết lập của đúng Datadog organization/site. Không đoán account ID hoặc tái sử dụng principal của một partition khác.

External ID cần khớp giữa trust policy và cấu hình Datadog. Nó giúp ràng buộc ngữ cảnh third-party access, không tự cấp quyền đọc CloudWatch hay mọi AWS service. AWS không xem external ID là secret giống access key/password. [Giải thích external ID của AWS](https://docs.aws.amazon.com/en_en/IAM/latest/UserGuide/id_roles_common-scenarios_third-party.html).

## 5. AWS permission policy phải khớp tính năng thu

Permission policy quyết định role sau khi được assume có thể gọi API nào. Datadog có policy/hướng dẫn hiện hành cho integration, gồm permissions theo dữ liệu cần thu và các tính năng bổ sung. [Tài liệu AWS Manual Setup của Datadog](https://docs.datadoghq.com/integrations/guide/aws-manual-setup/).

Khi đọc policy, kiểm tra:

```text
Actions nào phục vụ metrics?
Actions nào phục vụ discovery/tags/resource metadata?
Feature nào cần policy bổ sung?
Resource scope nào có thể thu hẹp theo API hỗ trợ?
Conditions nào có hiệu lực với action đó?
Role có attached/inline policies khác không?
Ai được sửa role và trust policy?
```

Không cắt mọi `Resource: "*"` bằng cách thay thành một ARN đoán được. Một số list/describe/monitoring APIs không hỗ trợ resource-level scope theo cùng cách; thu hẹp sai có thể làm mất dữ liệu. Ngược lại, không lấy việc một API cần wildcard làm lý do gán quyền quản trị mọi dịch vụ.

Đọc permission list theo nhóm tính năng cần dùng. Nếu dùng custom policy thu hẹp, lưu lý do và một bộ bằng chứng coverage để phát hiện thiếu quyền khi integration đổi.

Quyền hiệu lực còn chịu policies/conditions ở các lớp khác, chẳng hạn organization controls hoặc permissions boundaries. Một Allow trên role không tự vượt qua explicit deny áp dụng cho request.

Trong Datadog, lỗi authentication và lỗi quyền API có thể được báo riêng trên integration. Đối chiếu Issues và policy thực tế; đừng thêm AdministratorAccess chỉ để làm mọi warning biến mất.

## 6. Google Cloud: service account và quyền impersonation

Service account là identity cho workload/dịch vụ. Trong luồng Google Cloud integration hiện hành, Datadog có thể dùng service account impersonation: principal của Datadog được phép lấy credentials ngắn hạn cho service account, rồi gọi API với quyền của account đó. [Tài liệu Datadog Google Cloud integration](https://docs.datadoghq.com/integrations/google_cloud_platform/).

Tách hai quan hệ:

```text
Datadog principal
  → có quyền impersonate service account cụ thể

Service account đó
  → có các roles cần thiết trên project/folder/org được theo dõi
```

Google phân biệt role cho phép tạo short-lived credentials, như Service Account Token Creator, với role chỉ cho attach service account vào tài nguyên. Không thay chúng cho nhau vì cùng có chữ service account. [Tài liệu service account authentication roles](https://docs.cloud.google.com/iam/docs/service-account-permissions).

Nguyên tắc scope:

| Binding | Phạm vi cần xem |
| --- | --- |
| Ai có thể impersonate account? | Chính service account mục tiêu, không mọi account nếu không cần |
| Account được đọc metrics ở đâu? | Project/folder/org được ủy quyền |
| Account được discovery tài nguyên nào? | Scope metadata phù hợp cấu hình collection |
| Ai có thể sửa policy hoặc tạo key? | Quyền quản trị account và khả năng gián tiếp sử dụng nó |

Một service account nằm trong project A vẫn có thể được cấp quyền ở project B. Vị trí tạo account không tự là giới hạn dữ liệu nó được đọc. Cần kiểm tra mọi role bindings liên quan, kể cả kế thừa.

## 7. Google Cloud project discovery có thể mở rộng theo hierarchy

Datadog có các roles phục vụ monitoring/compute/assets và discovery theo cấu hình. Cấp ở project riêng khác với cấp ở folder hoặc organization: scope kế thừa có thể bao gồm các project được thêm trong tương lai.

Ví dụ do nhóm tự thiết kế:

| Thiết kế | Tác động cần hiểu |
| --- | --- |
| Service account chỉ có quyền ở project lab | Phạm vi cố định và dễ đối chiếu hơn |
| Roles ở folder chứa nhiều projects | Có thể tự mở rộng cùng thay đổi hierarchy |
| Roles ở organization | Phạm vi lớn, cần ownership và quy trình review tương ứng |
| Bật resource collection cấp org/folder | Có thể cần quyền và dữ liệu khác project metrics |

Không coi project list đang hiển thị hôm nay là bằng chứng scope IAM không thể tăng. Một folder được cấp role có thể nhận project mới mà không cần tạo lại service account.

Các APIs cần dùng cũng phải được bật theo thiết kế. Thiếu Monitoring/Resource Manager/Asset APIs hoặc quota attribution có thể giống lỗi permission ở một số giai đoạn; đọc lỗi cụ thể trước khi tăng role.

Một kiểm tra tốt ghi cả scope IAM và scope collection trong Datadog. Hai tập đó có thể khác nhau nhưng cần khác nhau có chủ đích, không phải do người cấu hình nhầm.

## 8. Azure: identity, role assignment và scope

Trong Azure, app registration/service principal xác định identity của ứng dụng, còn role assignment gắn principal với role tại một scope. Tenant ID, application/client ID và principal object ID có vai trò khác nhau; không thay lẫn chỉ vì đều là UUID.

Azure RBAC biểu diễn ai được làm gì và trong phạm vi nào, với scope như management group, subscription, resource group hoặc resource theo hỗ trợ. [Tài liệu Azure RBAC](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview).

Luồng Datadog Azure hiện có nhiều cách thiết lập, gồm app registration với secretless authentication được hỗ trợ hoặc client secret. Hướng dẫn hiện hành mô tả Monitoring Reader cho scope cần monitor; permissions của người làm setup khác runtime principal. [Tài liệu Getting Started with Azure của Datadog](https://docs.datadoghq.com/getting_started/integrations/azure/).

Khi dùng một app registration hiện hữu, kiểm tra:

```text
Đúng tenant và client identity
Principal object nào nhận role assignment
Subscription/management group hoặc scope được theo dõi
Roles và inheritance thực tế
Authentication method đang được Datadog dùng
Secret/certificate/federated config nếu áp dụng
Các tính năng cần thêm quyền riêng
```

Không dùng Owner hoặc Contributor cho runtime collector chỉ vì người chạy quickstart cần quyền tạo resource/assign roles. Cũng không suy role đọc metadata tự cho quyền đọc mọi data plane, logs hoặc nội dung storage.

Với Azure Native integration và app-registration integration, đọc hướng dẫn tính năng đang dùng trước khi thêm kết nối thứ hai. Hai đường có thể có mục tiêu khác nhưng cũng có thể tạo scope/trùng collection khó hiểu nếu cấu hình ngoài ý định.

## 9. Service account không chỉ có một nghĩa

Trong một kiến trúc observability, thuật ngữ này có thể chỉ nhiều identities:

| Identity | Nơi kiểm soát quyền |
| --- | --- |
| Google Cloud service account | Google Cloud IAM |
| Kubernetes ServiceAccount | Kubernetes API authentication/RBAC |
| Workload cloud identity được gắn với pod | Mapping/federation cùng cloud IAM |
| Datadog service account | Datadog permissions và credentials của automation |
| Azure service principal/managed identity | Microsoft Entra identity và Azure RBAC |

Một Kubernetes ServiceAccount đọc được pod metadata không tự có quyền CloudWatch, Google Cloud Monitoring hoặc Azure Resource Manager. Ngược lại, một cloud role đọc metrics không tự cho phép đọc Kubernetes Secrets.

Tên “workload identity federation” cũng xuất hiện trong nhiều sản phẩm. Luồng cloud identity dùng để workload gọi cloud API khác với Datadog intake authentication hoặc luồng Datadog gọi cloud. Kiểm tra caller, token issuer, audience, mapping và destination của đúng cơ chế.

Khi vẽ kiến trúc, đặt tên identity đầy đủ cùng phía nó xác thực. Một ô chỉ ghi “SA” dễ che mất việc hai hệ thống đang dùng hai account hoàn toàn khác nhau.

## 10. API key Datadog không thay IAM cloud

Một luồng Agent thường dùng Datadog API key để gửi telemetry vào organization, trong khi application/collector có thể cần identity khác để đọc nguồn. Các application keys phục vụ Datadog API có scopes và quyền liên quan; không dùng chúng như cloud credentials. [Tài liệu Datadog API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Ví dụ:

```text
Cloud integration pull:
Datadog identity/trust → cloud APIs → Datadog data

Agent push:
Agent đọc local/source theo quyền của nó → Datadog intake

Automation quản lý monitor:
Datadog API credentials + permissions → monitor resources
```

Một Agent API key đúng không sửa lỗi `AccessDenied` của cloud API. Đổi IAM role không sửa Agent gửi nhầm Datadog site. Đặt app key vào mọi ứng dụng cũng không làm tracing tự hoạt động.

Giữ credential theo mục đích và phạm vi. Một automation chỉ quản lý monitor không cần tái sử dụng secret của log forwarder; một cloud metrics integration không cần role deploy ứng dụng.

Nếu dùng cơ chế keyless/federated intake được Datadog hỗ trợ, vẫn xác định mapping và permissions riêng. Không mặc định mọi loại Agent, provider và đường ingest đều có cùng hỗ trợ.

## 11. Collection filters khác giới hạn authorization

Có ba lớp dễ bị nhầm:

| Lớp | Ví dụ | Tác dụng |
| --- | --- | --- |
| IAM/RBAC scope | Role chỉ có quyền trên project/subscription được chọn | Giới hạn quyền cloud theo model provider |
| Collection configuration | Chọn region, service namespace, tag hoặc resource filter | Quyết định integration sẽ cố thu gì theo cấu hình |
| Query/dashboard filter | Người xem lọc `env:prod` | Chỉ thay kết quả nhìn ở truy vấn đó |

Nếu role có quyền trên cả account nhưng Datadog chỉ thu resource tag `env:lab`, filter là chính sách collection. Nó không tự thu hồi quyền role đối với resource khác.

Một dashboard lọc environment cũng không phải ranh giới phân quyền giữa các team. Người có quyền query rộng hơn có thể tạo truy vấn khác tùy access controls của sản phẩm.

Nếu yêu cầu là không cho identity truy cập một tập tài nguyên, thiết kế authorization ở provider theo khả năng thật. Nếu yêu cầu là không đưa một loại dữ liệu vào Datadog, còn cần collection/log routing/processing phù hợp. Nếu yêu cầu là giới hạn người xem, dùng access controls của Datadog theo loại dữ liệu.

Đừng thay một lớp bằng một lớp khác rồi tuyên bố phạm vi đã bị giới hạn. Ghi rõ giới hạn nào được thực thi ở đâu và cách kiểm chứng nó.

## 12. Metrics, metadata, logs và secret payload là những phạm vi khác

Một tính năng chỉ cần metric values có thể vẫn cần list/describe để discovery và gắn tags. Nhưng từ đó không suy rằng nó cần nội dung object, database record hoặc secret value.

Ví dụ phân biệt actions theo ý nghĩa:

```text
Liệt kê secret metadata khác đọc secret payload
Đọc resource tags khác đọc file/object contents
Xem tên log group khác đọc log records
Đọc metric metadata khác truy vấn mọi log workspace
```

Tên action phải được kiểm tra trong tài liệu provider; tiền tố `Get`, `List` hoặc chữ Reader không phải một phân loại dữ liệu đủ chính xác.

Log collection cần thiết kế thêm destination, subscription/sink, forwarder identity và read/write quyền của từng đoạn. Một integration metrics xanh không chứng minh đường logs đã có đủ quyền hoặc đang giới hạn đúng nguồn.

Cost/security/resource inventory cũng có thể cần permissions và dữ liệu khác baseline metrics. Trước khi bật, ghi loại dữ liệu mới, source scope, identity và Datadog access policy tương ứng.

## 13. Credentials dài hạn và lifecycle của identity

Ưu tiên cơ chế role/impersonation/secretless được integration và môi trường hỗ trợ. Nó giảm nhu cầu phân phối long-term keys, nhưng không loại bỏ việc kiểm soát trust và quyền identity.

Với service account keys, Google khuyến nghị hạn chế tạo/sử dụng keys khi có lựa chọn phù hợp khác và quản lý lifecycle chặt nếu phải dùng. Người giữ key có thể sử dụng quyền của account trong phạm vi cho phép. [Tài liệu quản lý service account keys](https://docs.cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys).

Nếu dùng credential có hạn:

| Mốc | Điều cần quản lý |
| --- | --- |
| Tạo | Owner, mục đích, scope và nơi lưu |
| Phân phối | Chỉ đúng thành phần cần sử dụng |
| Hoạt động | Hết hạn, lỗi auth, tín hiệu ingest mới |
| Rotation | Cập nhật consumer và chứng minh dùng được credential mới |
| Thu hồi | Xác định tác động, ngừng dùng và dọn mapping/bindings liên quan |

Không chứng minh rotation thành công chỉ bằng việc secret store có version mới. Cần dữ liệu mới qua đúng consumer, theo cơ chế reload/restart/refresh mà thành phần đó hỗ trợ.

Đổi trust relationship hoặc external ID cũng có thể làm gián đoạn collection. Lưu phương án khôi phục cấu hình và timeline; không regenerate liên tục khi đang chờ propagation/crawl mới.

## 14. Quyền người thiết lập khác quyền runtime

Một quickstart có thể tạo role, app registration, Secret, log subscription hoặc resources hỗ trợ. Người/pipeline chạy nó cần quyền cho các hành động thiết lập đó; collector không nhất thiết cần giữ chúng.

Bảng tách trách nhiệm:

| Vai trò công việc | Quyền cần đánh giá |
| --- | --- |
| IAM/platform admin | Tạo/sửa trust, assign roles và policy |
| Integration operator | Cấu hình connection, filters và xem trạng thái |
| Runtime collector | Đọc nguồn hoặc gửi dữ liệu theo hợp đồng |
| Data viewer | Xem dữ liệu observability trong scope cho phép |
| Automation quản lý | Actions cụ thể như cập nhật monitor, không mọi cấu hình |

Một người có thể đảm nhiệm nhiều vai trò trong lab, nhưng cấu hình identities vẫn nên phản ánh trách nhiệm. Không để automation dài hạn chạy bằng identity cá nhân của người tạo ban đầu nếu tổ chức có cơ chế dịch vụ phù hợp.

Với script/template thiết lập, đọc resources, policies và feature toggles sẽ tạo trước khi chạy. Trong quá trình học, hãy xem output plan/render hoặc template cụ thể; đừng coi một nút “fix permissions” là thao tác chỉ đổi trạng thái UI.

## 15. Chẩn đoán thiếu dữ liệu theo từng lớp

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| AWS `AssumeRole` thất bại | Role ARN/name, trust principal, external ID, partition và policies áp dụng |
| AWS authenticate được nhưng API denied | Action/resource/conditions, boundaries hoặc organization deny |
| GCP impersonation lỗi | Principal và quyền trên service account, API/token flow |
| GCP chỉ thiếu một project | Scope bindings/inheritance, project discovery, APIs và filters |
| Azure authentication lỗi | Tenant/client identity và auth method/credential |
| Azure thiếu một subscription | Role assignment tại scope, inherited quyền và collection selection |
| Chỉ logs thiếu | Log route, destination/forwarder permissions và source selection |
| Agent gửi không được | Datadog site/intake credential/network, không chỉ cloud IAM |
| Dashboard trống nhưng integration có data | Query tags, timeframe, metric source và access controls |
| Một user thấy nhưng user khác không thấy | Datadog permissions và product-specific controls |

Datadog có hướng dẫn AWS troubleshooting phân biệt authentication, missing permissions và tác động policy khác. IAM changes còn cần thời gian propagation và integration chạy lại crawl; UI có thể chưa phản ánh ngay. [Tài liệu AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/).

Ghi error code, action, resource, caller identity và thời điểm sau khi loại secret. Chỉ cấp quyền bổ sung khi đã gắn nó với feature cần thu và scope được cho phép.

Một lần test bằng tài khoản admin của bạn không chứng minh identity Datadog có quyền tương đương. Nếu dùng CLI để kiểm tra, phải xác định principal hiệu lực của lệnh đó.

## 16. Xác minh theo dữ liệu cần có và phạm vi không được mở rộng

Một bài lab có thể chỉ dùng một provider và một scope thử, không cần nối cả ba cloud.

Các bước:

1. Viết hợp đồng metrics/metadata cần thu và scope lab.
2. Xác định identity/trust/auth method đúng integration hiện hành.
3. Lập bảng roles/actions theo feature, tách setup với runtime.
4. Kiểm tra cấu hình dự định bằng công cụ/plan phù hợp trước khi áp dụng.
5. Kết nối scope đã cho phép và quan sát trạng thái integration.
6. Chứng minh có metric mới và metadata đúng từ resource lab.
7. Đối chiếu source ngoài scope bằng policy/configuration, hoặc bài kiểm tra có ủy quyền phù hợp.
8. Lưu giới hạn và cách thu hồi/rotation.

Không tự thử đọc payload ngoài phạm vi được cho phép để “chứng minh deny”. Policy analysis/simulation và resource thử do nhóm kiểm soát có thể giúp đánh giá giới hạn mà không thu dữ liệu thật ngoài mục tiêu.

Bằng chứng thành công gồm cả dữ liệu mới và giải thích quyền. “Integration connected” chỉ chứng minh một phần kết nối; có thể vẫn thiếu một service, region hoặc loại dữ liệu.

## 17. Kiểm tra thay đổi quyền bằng ví dụ cụ thể

Giả sử một team chỉ cần metrics VM của project lab A, sau đó muốn thêm project B.

Bản thay đổi dễ review:

```text
Trước: service account đọc project A
Sau: thêm quyền cần thiết trên project B
Lý do: mở rộng giám sát nhóm VM lab mới
Không đổi: chủ sở hữu identity và mục tiêu dữ liệu
Collection: chọn thêm B trong phạm vi đã thống nhất
Xác minh: metric mới từ A và B, đúng project tags
Thu hồi: bỏ binding ở B và điều chỉnh collection nếu kết thúc lab
```

Tránh giải quyết bằng cách cấp role ở organization nếu mục tiêu chỉ là một project khác. Nếu chọn cấp folder để tự mở rộng về sau, ghi rõ đó là quyết định scope và đánh giá các project con hiện tại/tương lai.

Ví dụ AWS tương tự là thêm quyền/API cho một feature rõ thay vì thay role monitoring bằng AdministratorAccess. Ví dụ Azure là role assignment đúng scope thay vì cấp Owner toàn subscription để sửa một API denied.

Một bản review quyền tốt mô tả thay đổi dữ liệu có thể đọc được, không chỉ liệt kê tên role.

## 18. Quyền đọc trong Datadog là lớp cuối cần thiết kế

Sau khi dữ liệu rời cloud source và được lưu trong Datadog, việc thu hồi cloud role không tự xóa lịch sử đã ingest hoặc thay mọi quyền người dùng trong Datadog.

Datadog có RBAC/custom roles và các cơ chế access control theo sản phẩm/resources. Phải đối chiếu khả năng của loại dữ liệu đang dùng; không mặc định một role chung có thể biểu diễn mọi hàng rào theo account/tenant/tag. [Tài liệu Datadog Access Control](https://docs.datadoghq.com/account_management/rbac/).

Các câu hỏi:

```text
Ai được sửa cloud integration và collection scope?
Ai được xem metrics, resource metadata hoặc logs đã thu?
Ai được thay processing/indexing/retention theo sản phẩm?
Automation nào được query hoặc tạo monitor từ dữ liệu?
Có cần tách organization hoặc cấu hình granular access cụ thể?
```

Một dashboard chia sẻ hẹp không thay toàn bộ data access policy. Một tag `team:payments` cũng không tự tạo isolation cho dữ liệu của team đó.

Nếu có yêu cầu không đưa dữ liệu nhạy cảm ra khỏi source, giải quyết trước hoặc trong đường thu được cho phép. Không trông chờ quyền UI sau ingest để đảo ngược việc dữ liệu đã được gửi.

## 19. Audit, thu hồi và quản lý drift

Quyền có thể thay đổi sau lần setup: policy provider được cập nhật, scope hierarchy có project/subscription mới, credentials hết hạn hoặc một feature mới yêu cầu quyền khác.

Bản ghi nên chứa:

| Trường | Mục đích |
| --- | --- |
| Identity/role/principal IDs | Xác định đúng đối tượng, không ghi secret |
| Trust/auth method | Hiểu ai dùng được identity và bằng cơ chế nào |
| Policies/bindings cùng scope | Review quyền thực tế và inheritance |
| Feature/data contract | Nối quyền với mục tiêu thu |
| Owner/revision | Biết ai quản lý và thay đổi từ đâu |
| Last verification | Dữ liệu/bằng chứng mới nhất đã kiểm tra |
| Rotation/revocation procedure | Kết thúc hoặc khôi phục kết nối có kiểm soát |

Dùng audit records của provider để đối chiếu caller/actions khi cần, theo logging được cấu hình. Không mặc định mọi read API đều được ghi ở cùng loại audit log hoặc luôn có sẵn toàn bộ lịch sử.

Khi decommission, xử lý connection, trust/bindings, secrets và nguồn thu phụ theo dependency thực tế. Không xóa một service account dùng chung trước khi biết các consumer khác.

Sau thu hồi, xác nhận collection dừng theo kỳ vọng và phân biệt historical data với dữ liệu mới. Một graph còn điểm cũ không chứng minh identity vẫn đang truy cập được cloud.

## 20. Những sai lầm cần tránh và bài thực hành

| Sai lầm | Cách hiểu đúng |
| --- | --- |
| API key Datadog cấp quyền đọc cloud | Cloud identity và intake credential là hai lớp |
| Role trust đúng nghĩa mọi API đều được phép | Kiểm tra permission policy và scope |
| External ID là mật khẩu của role | Nó là điều kiện trust, không phải secret/password |
| Token Creator đồng nghĩa Monitoring Viewer | Quyền impersonation khác quyền dữ liệu |
| Service account ở project A chỉ đọc được A | Kiểm tra bindings ở mọi scope liên quan |
| KSA có quyền cloud chỉ vì cùng tên account | Cần identity mapping/federation và IAM phù hợp |
| Runtime collector cần quyền của người cài | Tách setup privileges với collection privileges |
| Tag filter là IAM boundary | Phân biệt authorization, collection và query |
| Reader/Viewer nghĩa không có dữ liệu nhạy cảm | Đọc permissions và loại dữ liệu thật |
| Admin CLI test thành công nghĩa integration được phép | Xác minh principal của phép thử |
| Rotation xong khi secret store có version mới | Kiểm tra consumer và dữ liệu mới |
| Thu hồi cloud role tự xóa dữ liệu Datadog | Lịch sử và access controls có lifecycle riêng |
| Cấp quyền rộng làm mọi warning hết là hoàn thành | Giải quyết action/feature/scope cụ thể |
| Keyless nghĩa không cần review trust | Trust/mapping vẫn quyết định quyền identity |

Bài thực hành: chọn một integration lab, vẽ caller → identity → role/binding → resource scope → Datadog organization. Lập bảng dữ liệu cần thu, permissions tương ứng và nguồn quyền kế thừa. Xác minh một metric mới, giải thích một giới hạn truy cập được thực thi ở provider và một giới hạn được thực thi trong Datadog. Kết quả cần cho thấy bạn hiểu phạm vi quyền, không chỉ tạo được một kết nối màu xanh.
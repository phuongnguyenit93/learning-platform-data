# Cung cấp khả năng yêu cầu compute, mạng và lưu trữ theo hợp đồng nền tảng

> **Chương:** Cấp phát hạ tầng  
> **Phạm vi:** Internal Developer Platform (IDP) — thiết kế khả năng tự phục vụ tài nguyên hạ tầng bằng các hợp đồng có phiên bản, được kiểm soát và có thể vận hành.

## 1. Vấn đề cần giải quyết

Một nhóm phát triển muốn đưa dịch vụ **invoice-api** vào môi trường thử nghiệm. Dịch vụ cần hai bản sao chạy liên tục, chỉ nhận yêu cầu từ một dịch vụ nội bộ, gọi được một API khác và lưu hóa đơn vào kho đối tượng riêng tư. Nếu lập trình viên phải mở nhiều ticket, hỏi tên subnet, tự chọn loại máy, cấu hình IAM và chờ người vận hành tạo bucket, quá trình cung cấp dịch vụ sẽ phụ thuộc vào kiến thức hạ tầng và lịch làm việc của nhiều nhóm.

Internal Developer Platform giải quyết bằng cách biến nhu cầu của nhóm phát triển thành một **yêu cầu có cấu trúc**. Người dùng khai báo *điều mình cần*, nền tảng xác thực yêu cầu, áp dụng chính sách, cấp phát tài nguyên, trả về trạng thái và đầu ra cần thiết để triển khai ứng dụng.

Một yêu cầu hạ tầng tốt trả lời được ba câu hỏi:

1. **Được yêu cầu gì?** Các cấu hình compute, mạng, lưu trữ nào được nền tảng hỗ trợ?
2. **Nền tảng cam kết gì?** Những giới hạn, quyền truy cập, cách bảo vệ dữ liệu, thời gian xử lý và trách nhiệm vận hành nào đi kèm?
3. **Làm sao biết đã sẵn sàng?** Người dùng xem được tiến trình, lý do thất bại, kết quả cấp phát và cách thay đổi hoặc thu hồi tài nguyên ra sao?

Đó là ý nghĩa của **hợp đồng nền tảng** (*platform contract*): giao diện ổn định giữa nhóm xây ứng dụng và nhóm vận hành IDP. Đây là hợp đồng kỹ thuật và vận hành, không nhất thiết là một hợp đồng pháp lý.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt yêu cầu tài nguyên theo năng lực ứng dụng với tham số phụ thuộc nhà cung cấp hạ tầng.
- Thiết kế một hợp đồng tự phục vụ cho compute, kết nối mạng và lưu trữ.
- Mô tả luồng từ yêu cầu qua kiểm tra chính sách, cấp phát bất đồng bộ đến công bố trạng thái.
- Đặt các cơ chế giới hạn, quyền truy cập, kiểm toán, vòng đời và xử lý lỗi vào đúng chỗ.
- Xây tiêu chí nghiệm thu và chỉ số trải nghiệm nhà phát triển cho tính năng cấp phát hạ tầng.

## 2. Hợp đồng nền tảng là gì?

Hợp đồng nền tảng là một giao diện khai báo, thường biểu diễn bằng biểu mẫu, API hoặc tệp YAML/JSON, diễn tả các **khả năng có sẵn trong service catalog**. Hợp đồng che bớt các quyết định hạ tầng lặp lại như subnet, tên tài nguyên cloud, Terraform module hay chi tiết cấu hình Kubernetes; đồng thời phải làm rõ những khác biệt quan trọng đối với ứng dụng.

Ví dụ, người dùng chọn hồ sơ compute **small**; nền tảng định nghĩa hồ sơ đó cung cấp một mức CPU/bộ nhớ, giới hạn autoscaling và mức hỗ trợ phù hợp. Người dùng chọn **internal** cho truy cập mạng; nền tảng cung cấp DNS nội bộ, định tuyến và chính sách truy cập theo danh tính dịch vụ. Người dùng chọn lớp lưu trữ **standard-private**; nền tảng tạo kho đối tượng không công khai, mã hóa và gắn quyền cho workload identity của dịch vụ.

Một hợp đồng đầy đủ gồm nhiều mặt:

| Thành phần hợp đồng | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| **Đầu vào** | Người dùng chọn và khai báo được những gì? | Hồ sơ compute, số bản sao, nơi được phép kết nối, lớp lưu trữ |
| **Điều kiện và giới hạn** | Cấu hình nào hợp lệ trong môi trường cụ thể? | Production cần tối thiểu hai bản sao, hạn mức tài nguyên theo nhóm |
| **Mặc định an toàn** | Điều gì xảy ra khi người dùng không chỉ rõ? | Mạng riêng, từ chối egress chưa khai báo, lưu trữ mã hóa |
| **Đầu ra** | Tài nguyên đã cấp phát được tham chiếu thế nào? | Service endpoint, tên tham chiếu bucket, danh tính workload |
| **Vòng đời** | Tạo, thay đổi, nâng cấp, xóa có nghĩa gì? | Thay đổi dung lượng theo chính sách; xóa dữ liệu cần chính sách riêng |
| **Chất lượng dịch vụ** | Người dùng được kỳ vọng điều gì? | Mục tiêu thời gian cấp phát, phạm vi hỗ trợ, cơ chế khôi phục |
| **Trạng thái và lỗi** | Làm sao theo dõi và tự xử lý thất bại? | Ready, Rejected, Failed; mã lỗi và cách khắc phục |
| **Quyền sở hữu và chi phí** | Ai chịu trách nhiệm và tài nguyên được tính cho ai? | Owner, team, môi trường, nhãn tính phí |

**Ranh giới trách nhiệm** cần rõ ràng: nền tảng chịu trách nhiệm về cơ chế cấp phát, chính sách chung, khả năng quan sát của quy trình và các cam kết đã công bố; nhóm ứng dụng chịu trách nhiệm chọn nhu cầu phù hợp, triển khai mã, kiểm thử và quản lý dữ liệu theo quy định. Nếu nền tảng chỉ cấp bucket mà không quản lý sao lưu hay khôi phục, hợp đồng phải nói rõ điều đó.

### Thiết kế theo khả năng, không theo bảng điều khiển cloud

Nhu cầu nên được mô hình hóa dưới dạng sản phẩm nội bộ:

- **Compute profile:** small, medium, compute-optimized, memory-optimized; có giới hạn rõ về CPU, bộ nhớ và khả năng scale.
- **Network exposure:** internal, public qua gateway được quản lý; kèm quyền ingress/egress theo dịch vụ, cổng hoặc đích được phép.
- **Storage class:** ephemeral, block-persistent, object-private, database-managed; mỗi lớp có đặc tính riêng về độ bền, truy cập và khôi phục.

Không nên bắt người dùng phổ thông tự cung cấp subnet ID, security group ID hoặc IAM policy tùy ý cho một luồng chuẩn. Các tùy chọn nâng cao có thể tồn tại dưới dạng **đường ngoại lệ được kiểm soát**, với trách nhiệm phê duyệt và hỗ trợ được công bố.

## 3. Mô hình hóa compute, mạng và lưu trữ

Ba nhóm năng lực có tác động qua lại. Chỉ cung cấp biểu mẫu tạo tài nguyên mà không xác định tính tương thích giữa chúng sẽ tạo ra những cấu hình khó chạy hoặc khó bảo vệ.

### 3.1. Compute: nơi workload thực thi

Đối với một dịch vụ API chạy container, một yêu cầu compute thường cần:

- **Profile:** mức CPU/bộ nhớ và giới hạn tài nguyên; định nghĩa profile phải có phiên bản hoặc tài liệu công bố rõ.
- **Replicas và autoscaling:** số bản sao tối thiểu/tối đa, điều kiện scale và giới hạn theo quota.
- **Runtime:** container, job, worker hoặc nền tảng chạy tương ứng; không giả định mọi workload đều là web service.
- **Môi trường và vị trí:** dev, staging, prod; vùng triển khai hoặc yêu cầu cư trú dữ liệu nếu có.
- **Khả năng sẵn sàng:** số vùng lỗi, chính sách đặt pod, cách cập nhật và mục tiêu khôi phục khi thích hợp.

Ví dụ, **small = 1 vCPU và 2 GiB RAM cho mỗi bản sao** chỉ là một định nghĩa minh họa. Giá trị thực phải được chuẩn hóa trong catalog, tính cả overhead của runtime và giới hạn cụm. Hai bản sao giúp tăng khả năng sẵn sàng, nhưng không tự bảo đảm chịu lỗi vùng hoặc dữ liệu nhất quán.

Phân biệt **request** (tài nguyên dự kiến được đặt chỗ), **limit** (giới hạn tiêu thụ), **quota** (hạn mức của nhóm/môi trường) và **capacity** (khả năng đáp ứng hiện tại). Yêu cầu đúng cú pháp vẫn có thể thất bại nếu cụm không còn đủ capacity.

### 3.2. Mạng: ai được truy cập ai?

Một hợp đồng mạng cần biểu diễn được **mục đích kết nối** thay vì chỉ mở cổng tùy ý:

| Khả năng | Trường hợp sử dụng | Điều cần ràng buộc |
|---|---|---|
| Truy cập nội bộ | Dịch vụ trong cùng hệ thống gọi nhau | Danh tính nguồn, tên dịch vụ đích, cổng được phép |
| Ingress công khai | API cần phục vụ Internet | Gateway/WAF, TLS, tên miền, xác thực và phê duyệt nếu cần |
| Egress có kiểm soát | Gọi API đối tác hoặc dịch vụ phụ thuộc | Đích, giao thức, DNS, chính sách kiểm soát truy cập |
| Khám phá dịch vụ | Dịch vụ tìm endpoint hiện tại | DNS/service discovery, health checks, quy tắc phân giải |
| Kết nối liên vùng/môi trường | Dịch vụ cần truy cập hệ thống khác | Ranh giới tin cậy, quyền theo môi trường, quy trình ngoại lệ |

Mặc định thông thường cho luồng chuẩn là **private ingress và deny-by-default đối với kết nối chưa được khai báo**. Có thể thực thi bằng network policy, firewall, service mesh hoặc cloud networking tùy kiến trúc; kết quả bảo vệ mới là điều phải thể hiện trong hợp đồng.

Cần kiểm tra cả quyền mạng và quyền ứng dụng. Một network policy cho phép kết nối không đồng nghĩa người gọi đã được xác thực hoặc có quyền đọc dữ liệu. TLS, workload identity và authorization có thể cần là các lớp bổ sung.

### 3.3. Lưu trữ: dữ liệu sống ở đâu và mất đi khi nào?

Không phải loại lưu trữ nào cũng dùng được cho cùng một nhu cầu:

| Loại | Phù hợp với | Hợp đồng phải nêu |
|---|---|---|
| Ephemeral | Cache, tệp tạm có thể tái tạo | Không cam kết giữ dữ liệu khi workload bị thay thế |
| Block persistent | Dữ liệu gắn với tiến trình có trạng thái | Dung lượng, chế độ gắn volume, khả năng mở rộng, snapshot |
| Object storage | Ảnh, tài liệu, artifact, hóa đơn | Bucket riêng tư, chính sách truy cập, versioning, lifecycle |
| Database được quản lý | Dữ liệu giao dịch cần truy vấn và khôi phục | Engine/phiên bản, HA, backup, bảo trì, connection reference |

Đối với **volume ReadWriteOnce**, không được mặc định rằng nhiều bản sao ở các node khác nhau có thể ghi đồng thời vào cùng một volume. Hợp đồng phải giới hạn số người gắn, cung cấp volume riêng cho từng replica, hoặc định hướng người dùng sang loại lưu trữ phù hợp. Tương tự, mở rộng dung lượng volume có thể được hỗ trợ nhưng thu nhỏ chưa chắc khả thi.

Các thông số cần công bố gồm mã hóa, thời gian lưu giữ, backup, snapshot, mục tiêu khôi phục (RPO/RTO nếu có cam kết), hành vi khi xóa môi trường và quyền truy cập. **TTL của môi trường không đồng nghĩa với quyền xóa dữ liệu quan trọng**: cần chính sách dữ liệu tách biệt, đặc biệt ở production.

## 4. Ví dụ hợp đồng khai báo từ góc nhìn developer

Giả sử catalog có template **web-api**, profile compute **small** và lớp object storage **standard-private**. Nhóm billing cần môi trường dev cho **invoice-api**. Manifest sau mô tả một *hợp đồng mẫu để học thiết kế*; cú pháp và tên trường không phải chuẩn có sẵn của một IDP cụ thể.

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: invoice-api-dev
spec:
  ownerTeam: billing
  environment: dev
  template:
    name: web-api
    version: "2.1"
  compute:
    profile: small
    replicas:
      min: 2
      max: 4
  network:
    exposure: internal
    ingress:
      - fromService: checkout-api
        port: 8080
    egress:
      - toService: pricing-api
        port: 443
  storage:
    objects:
      - name: invoices
        class: standard-private
        versioning: true
        retentionDays: 30
  observability:
    profile: standard
  lifecycle:
    ttlDays: 30
~~~

Đọc manifest theo ngôn ngữ sản phẩm:

- **ownerTeam, environment:** xác định quyền, quota, chi phí, yêu cầu bảo vệ và vòng đời.
- **template:** chọn lộ trình chuẩn đã được IDP kiểm thử, có thể bao gồm repository template, pipeline, runtime và giám sát.
- **compute:** yêu cầu mức tài nguyên và biên autoscaling theo profile; nền tảng kiểm tra quota, chỗ trống và quy tắc cho môi trường.
- **network:** chỉ cho phép checkout-api gọi cổng 8080, invoice-api gọi pricing-api qua cổng 443; quyền thực tế còn phải ràng buộc danh tính.
- **storage:** tạo nơi lưu tài liệu nội bộ với versioning và quy tắc giữ dữ liệu 30 ngày; chính sách này chưa đồng nghĩa với backup đầy đủ.
- **observability:** chuẩn hóa logs, metrics, traces và thông tin liên hệ hỗ trợ.
- **lifecycle:** đề nghị tự thu hồi môi trường dev sau 30 ngày theo chính sách; nếu dữ liệu cần giữ lâu hơn, nền tảng phải có quy trình gia hạn/chuyển giao.

Điểm quan trọng: **developer không khai báo access key, mật khẩu hoặc tên tài nguyên cloud do hệ thống tạo ra**. Nền tảng có thể trả về một **reference** đến bucket và cấp quyền cho workload identity; ứng dụng dùng cơ chế lấy credential ngắn hạn hoặc secret manager được phê duyệt. Các kết quả nhạy cảm không xuất hiện ở logs hoặc trạng thái công khai.

Hợp đồng trên cũng **không mô tả image đang triển khai**. Phiên bản phần mềm có thể được quản lý bởi luồng CD riêng. Khi IDP gộp cấp hạ tầng và triển khai, cần quy định rõ lĩnh vực nào thuộc hợp đồng môi trường, lĩnh vực nào thuộc hợp đồng phát hành để tránh hai bộ điều khiển cùng tranh chấp trạng thái.

### 4.1. Phản hồi sau cấp phát

Nền tảng nên bổ sung phần **trạng thái do hệ thống quản lý**, độc lập với phần **spec do người dùng khai báo**:

~~~yaml
status:
  phase: Ready
  observedGeneration: 3
  conditions:
    - type: PolicyAccepted
      status: "True"
    - type: ResourcesReady
      status: "True"
  outputs:
    internalEndpoint: invoice-api-dev.svc.internal.example
    objectStoreRef: objectstore://billing/invoice-api-dev/invoices
  lastReconciledAt: "2026-12-01T08:00:00Z"
~~~

Tên endpoint và reference ở đây hoàn toàn là ví dụ. **Ready** phải có định nghĩa kiểm chứng được, chẳng hạn hạ tầng đã tạo, quyền cần thiết đã gắn, DNS phân giải được và health check nền tảng đạt. Ready không tự động có nghĩa logic nghiệp vụ của ứng dụng đã hoạt động đúng.

**observedGeneration** giúp người dùng phân biệt trạng thái phản ánh phiên bản yêu cầu nào. Khi spec đổi nhưng hệ thống còn đang xử lý phiên bản cũ, giao diện cần thể hiện rõ trạng thái đang tiến hành, tránh báo sẵn sàng sai.

### 4.2. Cùng một hợp đồng, nhiều giao diện

Có thể cung cấp ba kênh song song:

- **Developer portal:** form có giải thích, giá trị mặc định, ước lượng chi phí và liên kết đến tài liệu.
- **Self-service API/CLI:** cùng schema và cùng kiểm tra hợp lệ; cho phép tự động hóa và tái sử dụng.
- **GitOps:** lưu khai báo trong repository, review thay đổi và đồng bộ desired state qua controller.

Ba kênh phải gọi chung **cơ chế xác thực, phân quyền, chính sách và reconciler**. Nếu giao diện portal chặn public bucket nhưng API lại cho phép, nền tảng có lỗ hổng chính sách.

## 5. Luồng xử lý yêu cầu end-to-end

~~~mermaid
flowchart TD
    A["Developer: portal / CLI / Git"] --> B["Platform API: xác thực và phân quyền"]
    B --> C["Kiểm tra schema, catalog, quota và policy"]
    C -->|Không hợp lệ| X["Rejected: mã lỗi và hướng khắc phục"]
    C -->|Hợp lệ| D["Ghi desired state và operation ID"]
    D --> E["Reconciler / workflow engine"]
    E --> F["Compute provider"]
    E --> G["Network provider"]
    E --> H["Storage provider"]
    F --> I["Quan sát trạng thái thực tế"]
    G --> I
    H --> I
    I -->|Chưa đạt| E
    I -->|Đạt điều kiện Ready| J["Công bố outputs, status và sự kiện"]
    J --> K["Service catalog / portal / API / cảnh báo"]
~~~

Một luồng triển khai điển hình gồm:

1. **Discover:** developer tìm khả năng trong catalog, biết mô tả profile, giới hạn, giá ước tính, môi trường cho phép và chủ sở hữu dịch vụ nền tảng.
2. **Request:** gửi manifest qua portal, API hoặc Git; hệ thống nhận diện người gửi, ownerTeam và environment.
3. **Validate:** kiểm tra schema/phiên bản, quyền truy cập, template, quota, chính sách network/storage và tương thích giữa các lựa chọn. Lỗi có thể sửa phải được phản hồi sớm.
4. **Authorize:** áp dụng quy tắc tự động. Yêu cầu trong chính sách đi thẳng đến cấp phát; trường hợp ngoại lệ có thể cần phê duyệt với lý do và thời hạn.
5. **Provision:** workflow hoặc controller áp dụng IaC/module của nền tảng; tạo resource theo thứ tự phụ thuộc, thiết lập định danh và quyền, đăng ký DNS/service catalog.
6. **Verify:** kiểm tra những điều kiện cần: compute sẵn sàng, endpoint có thể truy cập từ nguồn được phép, kết nối ngoài quy tắc bị chặn, storage đã cấu hình đúng quyền.
7. **Publish:** trả trạng thái, outputs, chi phí ước tính, hướng dẫn triển khai và liên kết logs/sự kiện cho yêu cầu.
8. **Operate:** duy trì đối soát desired/actual state, xử lý drift, scale, sửa đổi, thu hồi, lỗi cấp phát và hỗ trợ.

### Trạng thái và API bất đồng bộ

Cấp phát tài nguyên có thể kéo dài nhiều bước. API không nên giữ kết nối HTTP chờ đến khi mọi resource hoàn thành. Một mô hình minh họa:

~~~http
POST /v1/environments
Idempotency-Key: request-invoice-dev-001
Content-Type: application/json

{ "name": "invoice-api-dev", "specRef": "git://platform-configs/billing/invoice-api-dev" }

HTTP/1.1 202 Accepted
Location: /v1/operations/op-381
Content-Type: application/json

{ "operationId": "op-381", "phase": "Validating" }
~~~

~~~http
GET /v1/operations/op-381

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-381",
  "phase": "Ready",
  "resourceRef": "environments/invoice-api-dev"
}
~~~

Đường dẫn, header và mã định danh trong ví dụ chỉ mang tính minh họa. API cần công bố hợp đồng rõ: **khi nào trả 201 hay 202**, thời hạn lưu operation, cách kiểm tra kết quả, trường lỗi có thể xử lý và khả năng thử lại.

Một vòng đời dễ hiểu có thể là:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Vi phạm hợp đồng
    Validating --> Provisioning: Đạt policy
    Provisioning --> Ready: Điều kiện sẵn sàng đạt
    Provisioning --> Failed: Lỗi không tự phục hồi
    Provisioning --> Provisioning: Retry / reconcile
    Ready --> Updating: Thay đổi spec
    Updating --> Ready: Cập nhật xong
    Updating --> Failed: Cập nhật lỗi
    Ready --> Deleting: Yêu cầu thu hồi
    Failed --> Deleting: Thu hồi
    Deleting --> Deleted: Đã xử lý dữ liệu và tài nguyên
    Rejected --> [*]
    Deleted --> [*]
~~~

Các trạng thái không nhất thiết áp dụng nguyên xi cho mọi controller. Điều quan trọng là **ngữ nghĩa**, điều kiện chuyển trạng thái và khả năng quan sát phải nhất quán. Ví dụ, “Failed” phải nêu được tài nguyên nào còn sót, có tự thử lại được không, và người dùng phải làm gì.

### Không tạo tài nguyên trùng khi yêu cầu lặp

API và reconciler cần **idempotent**. Nếu client gửi lại yêu cầu do mất kết nối, cùng một khóa idempotency hoặc cùng một desired state không được âm thầm tạo thêm môi trường/bucket thứ hai. Controller nên so sánh spec được yêu cầu với trạng thái hiện tại, chỉ thực hiện các thay đổi cần thiết và xử lý trường hợp resource đã tồn tại.

Không thể giả định thao tác đa tài nguyên là một giao dịch nguyên tử. Nếu đã tạo compute nhưng tạo storage thất bại, workflow phải có chính sách **retry, rollback/compensation hoặc giữ trạng thái một phần có thể sửa được**. Không xóa dữ liệu người dùng chỉ để đạt một rollback “sạch” nếu hợp đồng chưa cho phép.

## 6. Guardrails: tự phục vụ trong giới hạn an toàn

Guardrails là phần của hợp đồng có thể kiểm thử, không phải ghi chú để người dùng tự nhớ. Một số lớp bảo vệ cốt lõi:

| Nhóm | Quy tắc thường gặp | Thời điểm thực thi |
|---|---|---|
| Quyền | Chỉ thành viên/automation được ủy quyền mới tạo hoặc sửa môi trường của team | Khi nhận request và mỗi lần thay đổi |
| Compute | Giới hạn profile, replicas, CPU/memory, vùng triển khai, quota | Trước cấp phát và trong quá trình scale |
| Mạng | Private-by-default; mở public ingress cần profile phù hợp; deny egress không khai báo | Validate và policy tại runtime |
| Lưu trữ | Mã hóa, không public, quyền tối thiểu, retention và hành vi xóa dữ liệu | Khi tạo, thay đổi và kiểm tra định kỳ |
| Bảo mật danh tính | Workload identity, credential ngắn hạn, secrets qua kho chuyên dụng | Provision và runtime |
| Chi phí | Owner/cost center, ngân sách, cảnh báo vượt ngưỡng, TTL cho tài nguyên thử nghiệm | Trước tạo và liên tục theo dõi |
| Kiểm toán | Ghi ai yêu cầu gì, phiên bản hợp đồng, kết quả policy, thay đổi và phê duyệt | Xuyên suốt vòng đời |

Tránh hai cực đoan: mọi yêu cầu đều cần ticket phê duyệt hoặc mọi thao tác đều được quyền chỉnh raw cloud config. **Golden path** nên xử lý phần lớn yêu cầu chuẩn tự động; ngoại lệ được xử lý bằng một đường riêng có owner, lý do, hạn dùng và cách theo dõi.

### Phân biệt lỗi có thể sửa và lỗi hệ thống

Thông báo lỗi tốt giúp developer tự xử lý ngay:

| Mã lỗi minh họa | Nguyên nhân | Phản hồi hữu ích |
|---|---|---|
| PROFILE_NOT_ALLOWED | Profile không được dùng ở dev | Liệt kê profile thay thế được phép |
| QUOTA_EXCEEDED | Số CPU/bộ nhớ vượt hạn mức team | Cho thấy quota, mức đã dùng và yêu cầu điều chỉnh |
| EGRESS_DESTINATION_DENIED | Đích ra ngoài chưa được phê duyệt | Chỉ rõ trường vi phạm và kênh xin ngoại lệ |
| STORAGE_POLICY_CONFLICT | Yêu cầu lưu trữ xung đột retention | Nêu mức giữ dữ liệu tối thiểu được áp dụng |
| CAPACITY_UNAVAILABLE | Backend chưa có đủ capacity | Ghi trạng thái retry hoặc hướng thay vùng/profile |
| PROVIDER_TIMEOUT | Nhà cung cấp phản hồi quá hạn | Operation ID, retry policy và liên kết sự kiện hỗ trợ |

Một mã lỗi là **hợp đồng API**, cần tài liệu hóa và tránh thay đổi tùy tiện. Không tiết lộ thông tin nhạy cảm như quyền nội bộ, token, mật khẩu hay cấu trúc mạng không được phép biết trong chi tiết lỗi.

## 7. Vận hành sau khi tạo: thay đổi, drift và thu hồi

Cấp phát thành công là đầu vòng đời, không phải điểm kết thúc. Những hoạt động sau phải được định nghĩa cùng hợp đồng:

**Thay đổi cấu hình.** Tăng replicas có thể được áp dụng trực tiếp; thay profile có thể cần rolling update; thay loại storage hay chuyển vùng có thể yêu cầu migration. Hợp đồng nên phân loại thay đổi nào trực tuyến, thay đổi nào gây gián đoạn, thay đổi nào cần xác nhận từ owner.

**Quản lý phiên bản.** Có thể nâng schema từ v1 sang v2, thay đổi định nghĩa profile hoặc nâng phiên bản template. Nền tảng cần nguyên tắc tương thích ngược, cảnh báo trước khi loại bỏ field, kế hoạch migration và khả năng tra cứu tài nguyên đang dùng phiên bản cũ. Không âm thầm thay CPU/memory của profile đã dùng trong production nếu thay đổi ảnh hưởng hành vi hoặc chi phí.

**Phát hiện drift.** Một quản trị viên sửa network rule trực tiếp trên cloud khiến trạng thái thực khác bản khai báo. Controller cần phát hiện và có chính sách sửa lại, cảnh báo hoặc đưa trường hợp vào review. Cần phân biệt drift tự ý với thay đổi khẩn cấp được phê duyệt để tránh vòng lặp “sửa lại” phá hỏng xử lý sự cố.

**Tài nguyên mồ côi.** Nếu ứng dụng bị xóa trong catalog nhưng bucket vẫn còn, công cụ cần phát hiện và xác minh quyền sở hữu, retention, backup và pháp lý trước khi dọn dẹp.

**Xóa và thu hồi.** Tạo một môi trường dev có TTL không tự động có nghĩa mọi dữ liệu sẽ bị xóa sau TTL. Có thể tách:
- Compute và routing: thu hồi theo vòng đời môi trường.
- Object storage chứa dữ liệu: áp dụng retention và quy tắc xóa/giữ độc lập.
- Backup/snapshot: giữ theo chính sách và thời gian có hiệu lực.
- Danh tính và quyền: thu hồi ngay khi tài nguyên không còn phục vụ ứng dụng.

Đối với production, xóa thường cần xác minh quyền, đánh giá phụ thuộc và bảo vệ chống xóa nhầm. Trạng thái **Deleted** chỉ được xác nhận khi các hành động đã cam kết hoàn tất hoặc các phần dữ liệu còn lưu giữ được thông báo rõ.

## 8. Kiến trúc triển khai và ranh giới trách nhiệm

Một IDP có thể dùng portal và service catalog làm **mặt sản phẩm**, một API/workflow làm **mặt điều khiển**, và Kubernetes/cloud/IaC làm **mặt thực thi**. Phân chia này giúp thay đổi backend mà vẫn giữ được giao diện developer ở mức hợp lý.

~~~mermaid
flowchart LR
    subgraph DX["Trải nghiệm nhà phát triển"]
        Portal["Developer Portal"]
        CLI["CLI / GitOps"]
        Catalog["Service Catalog"]
    end
    subgraph CP["Platform Control Plane"]
        API["Platform API + AuthN/AuthZ"]
        Policy["Schema + Policy + Quota"]
        Workflow["Workflow / Reconciler"]
        State["Desired & Observed State"]
    end
    subgraph DP["Execution / Data Plane"]
        Compute["Compute: cluster / jobs"]
        Network["Network: gateway / policy / DNS"]
        Storage["Storage: volume / object / DB"]
        Telemetry["Telemetry / audit"]
    end
    Portal --> API
    CLI --> API
    Catalog --> Portal
    API --> Policy --> Workflow
    Workflow <--> State
    Workflow --> Compute
    Workflow --> Network
    Workflow --> Storage
    Compute --> Telemetry
    Network --> Telemetry
    Storage --> Telemetry
    Telemetry --> State
    State --> API
~~~

**Service catalog** cần nêu rõ mỗi tài nguyên thuộc service/team nào, môi trường, loại, owner, link dashboard/runbook và trạng thái. Template là điểm bắt đầu để ứng dụng dùng đường chuẩn; API hợp đồng cho phép chỉnh trong các giới hạn; guardrails đảm bảo những đường đi này nhất quán.

Một số quyết định kiến trúc cần chốt trước khi triển khai:

1. **Nguồn sự thật:** Git hay database giữ desired state? Nếu cả hai cùng tồn tại, cơ chế nào ngăn xung đột?
2. **Nhận diện tài nguyên:** một ID ổn định xuyên portal/API/IaC, cùng owner và nhãn truy vết.
3. **Chống thao tác trùng:** operation ID, idempotency key, hàng đợi, khóa reconcile và thứ tự phụ thuộc.
4. **Giới hạn backend:** cấu hình nào nền tảng đảm bảo ngang nhau giữa các cluster/cloud, cấu hình nào phải là capability có điều kiện?
5. **Quyền sở hữu vận hành:** đội nền tảng xử lý cấp phát và sự cố control plane; đội ứng dụng xử lý hành vi ứng dụng và dữ liệu theo phân công.
6. **Quan sát và hỗ trợ:** logs của operation, sự kiện thay đổi, độ trễ từng bước, lỗi theo backend, runbook và tuyến escalation.

Một công cụ IaC tự nó chưa thành IDP. IDP bổ sung **sản phẩm có hợp đồng sử dụng**, quy trình tự phục vụ, catalog, tiêu chuẩn an toàn, quản trị vòng đời, hỗ trợ và đo chất lượng trải nghiệm.

## 9. Tình huống minh họa: mở rộng invoice-api

Giả sử invoice-api-dev hiện chạy hai replica profile small, có quyền đọc dữ liệu từ pricing-api và ghi vào object storage riêng tư. Nhóm billing chạy thử tải và muốn tăng tối đa lên sáu replica.

**Yêu cầu mới:** đổi compute.replicas.max từ 4 thành 6, giữ network và storage như cũ.

**Nền tảng kiểm tra:** schema chấp nhận giá trị 6; quyền sửa thuộc billing; tổng tài nguyên dự kiến có vượt quota của team hay không; autoscaler và cụm có hỗ trợ không. Nếu quota chỉ cho tối đa bốn replica, API trả **QUOTA_EXCEEDED** với tài nguyên được phép và cách đề nghị tăng quota.

**Khi yêu cầu hợp lệ:** reconciler cập nhật autoscaling, trả Updating trong khi áp dụng, rồi xác nhận Ready khi điều kiện đã đáp ứng. Catalog ghi nhận bản spec mới, owner vẫn là billing và lịch sử sự kiện cho biết ai thực hiện thay đổi.

**Điều không thay đổi:** không tạo lại bucket, không mở rộng quyền egress, không tạo service mới. Những resource không liên quan được giữ nguyên nhờ đối soát theo desired state.

**Khi gặp lỗi:** nếu cụm thiếu capacity, kết quả có thể là Updating kèm condition Degraded hoặc Failed tùy quy ước của nền tảng; developer thấy trạng thái đang chạy thực tế (ví dụ vẫn có hai replica) và có thể quyết định giảm profile hoặc yêu cầu hỗ trợ. Trạng thái của *request* và trạng thái phục vụ của *workload* phải được biểu diễn riêng khi cần.

Qua tình huống này, có thể thấy tự phục vụ không đồng nghĩa thao tác cấp phát lúc nào cũng thành công; điều cốt yếu là **hợp đồng có thể dự đoán và quan sát được**.

## 10. Đo trải nghiệm developer và chất lượng nền tảng

Một IDP được vận hành như sản phẩm nội bộ cần đo cả **kết quả cho người dùng** và **độ tin cậy của quy trình**. Nên phân tách theo môi trường, loại request và profile để tránh số liệu tổng che mất những luồng có vấn đề.

| Chỉ số | Cách hiểu/đo | Giá trị đối với quyết định |
|---|---|---|
| **Time to ready (p50/p95)** | Từ khi request hợp lệ được nhận đến khi đạt Ready | Tìm tắc nghẽn cấp phát |
| **Success rate** | Tỷ lệ operation hợp lệ hoàn thành đúng hợp đồng | Theo dõi độ tin cậy của control plane |
| **Self-service completion rate** | Tỷ lệ yêu cầu chuẩn hoàn thành không cần ticket thủ công | Kiểm tra mức giảm phụ thuộc vào đội vận hành |
| **Time to first successful deployment** | Từ bắt đầu tạo dịch vụ đến khi bản triển khai đầu chạy thành công | Đánh giá trọn vẹn golden path, không chỉ tạo hạ tầng |
| **Policy rejection rate** | Tỷ lệ request bị từ chối theo từng mã lỗi | Cải thiện form, tài liệu và default |
| **Unowned/expired resources** | Tài nguyên thiếu owner hoặc quá hạn theo chính sách | Cải thiện vòng đời và chi phí |
| **Developer satisfaction** | Khảo sát về dễ tìm, dễ hiểu, tự khắc phục lỗi và độ tin cậy | Bổ sung góc nhìn định tính |

Cần phân biệt **Rejected** do yêu cầu sai chính sách với **Failed** do nền tảng hoặc backend hỏng. Nếu gộp chúng thành một tỷ lệ thất bại, chỉ số không chỉ ra được nên cải thiện UX của biểu mẫu hay năng lực kỹ thuật của control plane.

Ví dụ, nhóm nền tảng có thể đặt **mục tiêu nội bộ minh họa** cho request dev chuẩn: 95% operation hợp lệ đạt Ready trong 15 phút. Đây chỉ là ví dụ về cách xác định SLO; giá trị thật cần dựa trên quan sát thực tế, cấu hình backend, loại dịch vụ và nhu cầu doanh nghiệp. Công bố rõ ngoại lệ như thiếu capacity, yêu cầu có phê duyệt hay tạo database dung lượng lớn.

Định kỳ xem lại nơi người dùng bỏ dở form, mã lỗi thường gặp, thời gian chờ phê duyệt, số ticket “xin mở cổng/xin bucket” và phản hồi của các nhóm ứng dụng. Đó là dữ liệu để điều chỉnh profile, template, tài liệu và guardrails.

## 11. Những sai lầm thiết kế thường gặp

- **Đưa quá nhiều tham số cloud vào form:** mỗi developer phải thành chuyên gia hạ tầng. Giải pháp là phân nhóm thành capability/profile có mô tả, giữ cơ chế ngoại lệ có kiểm soát.
- **Chỉ có nút Create:** không thấy status, lý do lỗi hay cách xóa. Thiết kế operation, điều kiện Ready, outputs và lifecycle như thành phần bắt buộc.
- **Policy chỉ tồn tại ở giao diện:** người dùng API/Git có thể vượt quy tắc. Áp dụng validation và authorization ở control plane, đối soát cả ở runtime.
- **Cùng một field nhưng môi trường hiểu khác nhau:** “medium” ở dev và prod mang tài nguyên hoặc mức bảo vệ tùy hứng. Công bố định nghĩa theo phiên bản hoặc capability theo môi trường.
- **Dùng compute profile để suy ra mức độ an toàn dữ liệu:** profile lớn không có nghĩa backup, HA và khôi phục tốt hơn. Công bố những đặc tính này độc lập.
- **Cho xóa mọi thứ khi TTL hết:** có thể mất dữ liệu cần giữ. Tách vòng đời hạ tầng, dữ liệu và backup.
- **Báo Ready ngay khi API cloud trả thành công:** quyền, DNS, policy hoặc workload chưa dùng được. Kiểm tra điều kiện đầu ra mà người dùng thực sự cần.
- **Không theo dõi chi phí và owner:** tài nguyên mồ côi tăng theo thời gian. Bắt buộc nhãn owner và đưa hết hạn/chi phí vào vòng đời.

## 12. Tiêu chí nghiệm thu cho một năng lực infrastructure provisioning

Có thể dùng checklist sau để review thiết kế trước khi mở rộng cho nhiều team:

- [ ] Catalog mô tả từng capability/profile, trường hợp sử dụng, giới hạn và người chịu trách nhiệm hỗ trợ.
- [ ] Schema hợp đồng có phiên bản, ví dụ hợp lệ, mặc định, validation và quy tắc tương thích ngược.
- [ ] Một yêu cầu hợp lệ có thể thực hiện từ portal, API hoặc Git bằng cùng bộ guardrails.
- [ ] Quyền theo team/môi trường được kiểm tra ở mọi thao tác tạo, sửa, đọc và xóa.
- [ ] Compute có profile, replicas, giới hạn quota/capacity và điều kiện sẵn sàng.
- [ ] Network định nghĩa exposure và quyền ingress/egress bằng chính sách kiểm thử được.
- [ ] Storage định nghĩa độ bền, chế độ truy cập, mã hóa, retention, backup và hành vi khi xóa.
- [ ] Operation là bất đồng bộ, có idempotency, retry/compensation, trạng thái và mã lỗi hữu ích.
- [ ] Outputs được trả dưới dạng reference an toàn; thông tin xác thực không lộ qua response hoặc log.
- [ ] Thay đổi, rollback, drift, hết hạn và thu hồi có quy tắc cùng người chịu trách nhiệm.
- [ ] Sự kiện, audit, chi phí, telemetry, runbook và tuyến hỗ trợ có thể truy cập từ catalog.
- [ ] Các chỉ số self-service và thời gian đến Ready/triển khai đầu tiên được đo theo luồng người dùng.

### Bài tập thực hành

Một nhóm cần môi trường **staging** cho ứng dụng xử lý tệp: chạy một worker có thể tăng từ một đến ba replica, đọc từ hàng đợi nội bộ, lưu tệp kết quả trong 90 ngày, không nhận traffic từ Internet.

Hãy thiết kế một manifest hợp đồng gồm compute, network, storage, owner và lifecycle; sau đó giải thích:

1. Capability nào trong catalog đáp ứng đúng nhu cầu, capability nào còn thiếu?
2. Tại sao object storage phù hợp hơn một volume dùng chung giữa nhiều worker trong tình huống này?
3. Policy nào phải chặn yêu cầu mở public ingress hoặc bucket công khai?
4. Condition nào phải đạt trước khi trả Ready, và các lỗi quota/capacity nên được báo thế nào?
5. Khi staging bị xóa, tệp kết quả 90 ngày và quyền truy cập của worker được xử lý theo quy tắc nào?

Một câu trả lời tốt mô tả rõ *đầu vào người dùng được phép chọn*, *cam kết của nền tảng*, *giới hạn và bảo vệ*, cùng *bằng chứng trạng thái Ready*. Người đọc có thể áp dụng tư duy này cho Kubernetes, cloud VM, serverless hoặc môi trường hỗn hợp mà vẫn giữ giao diện tự phục vụ nhất quán.

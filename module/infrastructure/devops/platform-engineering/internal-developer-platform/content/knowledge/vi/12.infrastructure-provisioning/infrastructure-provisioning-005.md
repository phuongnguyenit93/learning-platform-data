# Liên kết kết quả cấp phát với danh tính dịch vụ và catalog

> **Chương:** Cấp phát hạ tầng  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Thiết kế Internal Developer Platform (IDP) như một sản phẩm nội bộ: developer tạo dịch vụ, yêu cầu tài nguyên và triển khai qua service catalog, template, self-service API và các lộ trình chuẩn, trong khi platform team duy trì chính sách bảo vệ, khả năng vận hành và trải nghiệm phát triển.

## 1. Vấn đề: cấp phát thành công rồi tài nguyên thuộc về ai?

Một developer dùng template **web-api** để tạo **invoice-api**, sau đó yêu cầu một kho đối tượng và cơ sở dữ liệu cho môi trường staging. Workflow cấp phát tạo thành công các tài nguyên ở cloud. Phía nhà cung cấp có thể trả về:

- Tên bucket vật lý: `obj-stg-42b72`.
- Định danh database instance: `db-stg-4e70`.
- Endpoint nội bộ: `invoice-api.staging.example.internal`.
- Một danh tính workload được cấp quyền truy cập các tài nguyên đó.

Nếu IDP chỉ trả về các chuỗi này trong log job, ba câu hỏi quan trọng vẫn chưa được trả lời: **dịch vụ nào sở hữu tài nguyên, workload nào được phép sử dụng và người phát triển có thể tìm lại kết quả ở đâu?**

Vài tháng sau, bộ phận vận hành nhận thấy bucket vẫn tồn tại nhưng repository đã đổi tên. Không có liên kết đáng tin cậy từ bucket tới dịch vụ hoặc owner, họ không thể biết đó là tài nguyên cần giữ hay tài nguyên mồ côi. Một cuộc điều tra bảo mật cũng khó xác định danh tính runtime nào đang có quyền đọc dữ liệu. Người mới tham gia nhóm lại phải dò log Terraform để tìm endpoint.

**Liên kết kết quả cấp phát** là bước chuyển các resource được tạo ở backend thành những đối tượng **có danh tính, quan hệ sở hữu, quyền truy cập, trạng thái và khả năng khám phá** trong sản phẩm IDP. Thay vì chỉ tạo bucket hoặc database, nền tảng còn phải biết:

1. **Tài nguyên thuộc service nào?** Dùng định danh service ổn định, không chỉ tên hiển thị hoặc đường dẫn repository.
2. **Dùng ở môi trường nào?** Phân biệt dev, staging, production và các vùng/tenant phù hợp.
3. **Ai chịu trách nhiệm?** Owner/team được xác thực, kênh hỗ trợ, chi phí và lịch sử thay đổi.
4. **Workload nào được phép dùng?** Phân quyền thông qua runtime identity và chính sách.
5. **Developer tìm và sử dụng kết quả thế nào?** Catalog, API, output reference, hướng dẫn kết nối và các conditions Ready.
6. **Khi có thay đổi hoặc thu hồi thì sao?** Liên kết được cập nhật, quyền được điều chỉnh và tài nguyên còn sót được phát hiện.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **service ID**, **workload identity**, **owner identity**, **resource ID** và **operation ID**.
- Thiết kế hợp đồng kết quả cấp phát dưới dạng **typed resource references**, conditions và binding records.
- Mô hình hóa đồ thị quan hệ giữa service, environment, workload, tài nguyên và catalog.
- Gắn quyền truy cập vào đúng runtime identity mà không phát tán credentials lâu dài.
- Đồng bộ trạng thái từ provisioner tới catalog một cách idempotent, chịu được lỗi và eventual consistency.
- Thiết kế vòng đời rename, transfer ownership, update, delete, retention và dọn tài nguyên mồ côi.
- Xây tiêu chí kiểm thử, audit và chỉ số trải nghiệm developer cho bước đăng ký tài nguyên.

## 2. Phân biệt năm loại danh tính thường bị nhầm

Từ “danh tính dịch vụ” có thể chỉ nhiều khái niệm. Trong IDP, cần gọi tên chính xác từng loại để tránh suy diễn sai khi cấp quyền hoặc truy vết.

| Khái niệm | Đại diện cho | Ví dụ minh họa | Vai trò |
|---|---|---|---|
| **Service identity trong catalog** | Thực thể sản phẩm/phần mềm, ổn định qua các bản triển khai | `service://billing/invoice-api` | Neo các quan hệ sở hữu, tài liệu, môi trường và resource |
| **Environment identity** | Một thể hiện của service trong môi trường cụ thể | `environment://billing/invoice-api/staging` | Phân biệt tài nguyên và chính sách dev/staging/prod |
| **Workload/runtime identity** | Principal mà tiến trình đang chạy dùng để xác thực | `workload://billing/invoice-api/staging` | Cấp quyền truy cập tài nguyên theo nguyên tắc tối thiểu |
| **Resource identity** | Định danh tài nguyên hạ tầng do platform/provider cấp | `storage://billing/invoice-api/staging/invoices` | Tham chiếu endpoint, trạng thái, cấu hình và vòng đời |
| **Owner/principal identity** | Người, nhóm hoặc automation chịu trách nhiệm/yêu cầu | `team://billing`, `user://dev-42` | Authorization, accountability, cost allocation, support |

Một **operation ID** như `op-2981` lại là định danh của một lần xử lý yêu cầu. Nó quan trọng để audit và retry nhưng **không nên được dùng làm định danh bền vững của tài nguyên**: nhiều operation có thể cùng tạo, cập nhật hoặc xóa một resource.

Tên, địa chỉ hoặc ARN/ID của nhà cung cấp cũng có thể khác **logical resource ID** trong IDP. Nếu backend tạo lại bucket hoặc chuyển provider, logical ID có thể vẫn giữ nguyên khi hợp đồng cho phép, còn physical ID sẽ thay đổi có kiểm soát.

### Catalog identity không phải thông tin xác thực runtime

Một entry catalog có tên `invoice-api` chứng tỏ IDP đã đăng ký một thực thể; nó **không tự động chứng minh** một process đang chạy thật sự là invoice-api. Để xác thực workload, cần bằng chứng do cơ chế danh tính đáng tin cậy phát hành, ví dụ service-account token được ràng buộc với workload, workload identity federation hoặc chứng chỉ có chuỗi tin cậy phù hợp.

Tương tự, một người sửa trường `owner: billing` trong file catalog không tự trở thành thành viên team billing. **Catalog mô tả quan hệ; hệ thống identity/authorization xác minh quyền.**

### Hai loại quan hệ quan trọng

- **Quan hệ quản lý:** team billing **owns** invoice-api; invoice-api **runs-in** staging; environment **has-resource** invoices-storage.
- **Quan hệ truy cập:** workload identity của invoice-api/staging **may-read/write** invoices-storage theo policy; một workload khác không tự có quyền chỉ vì cùng team.

Một resource có thể được **sở hữu bởi service A** nhưng **được service B tiêu thụ**. Ví dụ, cơ sở dữ liệu dùng chung do team data-platform quản lý có thể cho billing-api truy cập một schema đã ủy quyền. Phải mô tả **owner**, **consumer** và **access grants** riêng để tránh suy ra quyền từ quan hệ sở hữu.

## 3. Kết quả cấp phát là sản phẩm có hợp đồng

Một output dạng `bucket_name = "obj-stg-42b72"` có thể hữu ích cho script nhưng chưa đủ là hợp đồng cho developer. Kết quả cấp phát nên cung cấp các **khả năng sử dụng được** kèm metadata cần thiết để tra cứu và vận hành.

| Nhóm kết quả | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Resource reference | Tài nguyên đã cấp phát được gọi nhất quán thế nào? | `storage://billing/invoice-api/staging/invoices` |
| Resource type/capability | Đây là loại tài nguyên gì và hỗ trợ hành vi nào? | `object-storage/standard-private` |
| Relationship | Thuộc service/environment nào, ai sở hữu, ai sử dụng? | Service: invoice-api; owner: billing |
| Access binding | Workload nào được phép gọi và có quyền gì? | `workload://billing/invoice-api/staging`: read/write |
| Connection reference | Application lấy thông tin kết nối ở đâu? | `connection://billing/invoice-api/staging/invoices` |
| Conditions | Tài nguyên và chính sách đã thực sự sẵn sàng chưa? | `Provisioned=True`, `AccessBound=True` |
| Provenance | Đã tạo bằng công cụ và phiên bản nào? | Provisioner `object-store@v3`, operation `op-2981` |
| Governance | Có retention, region, owner, cost tag, TTL nào? | Retention 90 ngày, region-a, team billing |
| Support links | Ai giải quyết sự cố và dashboard ở đâu? | Runbook, metrics, audit trail, platform owner |

Đây là **output contract**. Client có thể tiêu thụ qua portal, API hoặc GitOps; cần ổn định về ngữ nghĩa dù tên resource vật lý thay đổi. IDP có thể cung cấp thêm physical locator cho công cụ được ủy quyền, nhưng không nên buộc ứng dụng phụ thuộc vào định danh provider nếu hợp đồng chỉ hứa một reference cấp nền tảng.

### Tách yêu cầu, kết quả và trạng thái quan sát

Nên có ba miền dữ liệu rõ ràng:

1. **Desired state:** developer yêu cầu storage profile nào, binding nào, môi trường nào.
2. **Resolved/provisioned state:** platform đã chọn implementation, tạo resource và sinh những reference nào.
3. **Observed state:** backend xác nhận resource tồn tại, cấu hình chính sách hiệu lực và liên kết sử dụng được.

Một workflow có thể đã tạo bucket nhưng vẫn đang chờ cấp quyền workload. Khi đó **ResourceProvisioned=True** nhưng **AccessBound=False**; không được báo **Ready** cho toàn bộ capability nếu hợp đồng yêu cầu truy cập hoạt động mới xem là sẵn sàng.

## 4. Định danh bền vững: quyết định trước khi tạo resource

Định danh ổn định là điều kiện tiên quyết để liên kết tài nguyên và catalog không bị đứt sau rename, chuyển team hoặc migration.

### Bốn nguyên tắc

**Thứ nhất, tạo ID từ hệ thống đáng tin cậy.** Có thể dùng UUID/ULID hoặc một resource key bất biến do platform phát hành. Tên service thân thiện vẫn có thể thay đổi, nhưng ID chính nên giữ qua rename. Trong những ví dụ dưới đây, URI dạng `service://...` được dùng cho dễ đọc; một hệ thống thực có thể ánh xạ URI đó tới opaque internal ID bất biến.

**Thứ hai, định nghĩa phạm vi duy nhất.** `invoice-api` có thể tồn tại ở nhiều team hoặc tenant. Service ID cần định danh rõ namespace/tenant, còn environment ID phân biệt staging và production.

**Thứ ba, tách logical ID khỏi provider ID.** `storage://billing/invoice-api/staging/invoices` là reference ở cấp platform; `obj-stg-42b72` là physical resource do provider cấp. Nếu có migration, liên kết `logicalRef -> physicalLocator` phải có lịch sử và điều kiện chuyển trạng thái.

**Thứ tư, không tái sử dụng ID sai ngữ nghĩa.** Nếu một service bị xóa hoàn toàn, tạo service mới trùng tên không nên tự động được kế thừa quyền truy cập dữ liệu và resource cũ. Cần có lifecycle, retention, trạng thái tombstone và chính sách chuyển giao rõ ràng.

### Mô hình quan hệ tối thiểu

~~~mermaid
flowchart TB
    TEAM["Team: billing"] -->|owns| SERVICE["Service: invoice-api"]
    SERVICE -->|has-environment| STAGING["Environment: staging"]
    SERVICE -->|has-environment| PROD["Environment: production"]
    STAGING -->|runs-as| IDENTITY["Workload identity: invoice-api/staging"]
    STAGING -->|has-resource| STORAGE["Object storage: invoices"]
    STAGING -->|has-resource| DATABASE["Managed database: invoice-db"]
    IDENTITY -->|allowed-to-use| STORAGE
    IDENTITY -->|allowed-to-use| DATABASE
    STORAGE -->|provisioned-by| OP["Operation: op-2981"]
    DATABASE -->|provisioned-by| OP
~~~

Trong hệ thống thật, các cạnh trên thường mang metadata: source, version, timestamp, permission scope, approval và trạng thái xác minh. **Không nên lưu mọi quan hệ dưới dạng một trường chuỗi khó truy vấn** nếu cần phát hiện dependency, audit và tài nguyên mồ côi.

## 5. Ví dụ hợp đồng tự phục vụ liên quan đến service identity

Giả sử nhóm billing sử dụng template **web-api** để tạo môi trường staging cho invoice-api, cần object storage và kết nối cơ sở dữ liệu. Manifest sau **hoàn toàn là schema minh họa**, không phải định dạng chuẩn của Kubernetes, Backstage hay công cụ cloud cụ thể.

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: invoice-api-staging
spec:
  serviceRef: service://billing/invoice-api
  environment: staging
  template:
    name: web-api
    version: "2.0"
  compute:
    profile: small
    replicas: 2
  storage:
    objects:
      - logicalName: invoices
        profile: standard-private
        retentionDays: 90
  connectivity:
    requests:
      - targetRef: service://data-platform/shared-orders-db
        capability: database-access
        permissionProfile: read-only
~~~

Điểm quan trọng:

- **serviceRef** phải tồn tại hoặc được tạo theo một quy trình đăng ký có quyền kiểm soát. Backend không tin bất kỳ chuỗi serviceRef nào người dùng tự nhập.
- **environment** xác định chính sách và runtime identity phù hợp; cùng một service ở staging và prod nên có danh tính/phạm vi truy cập khác nhau.
- **logicalName: invoices** là tên ổn định trong phạm vi environment, không phải quyền đặt tên bucket cloud tùy ý.
- **connectivity.requests** chỉ thể hiện *ý định xin quyền* đối với resource dùng chung; owner của resource đích có thể cần đồng ý theo policy.
- **permissionProfile: read-only** là khả năng được catalog công bố; nó phải được ánh xạ thành quyền cụ thể trên backend chứ không được hiểu là “quyền đọc mọi database”.

### Service catalog cần ghi nhận những gì?

Đối với một entry service, nên có tối thiểu:

| Thuộc tính | Mục đích |
|---|---|
| Stable service ID | Neo các quan hệ qua rename và migration |
| Display name/description | Giúp developer khám phá và nhận diện |
| Owner team được xác thực | Tuyến hỗ trợ, trách nhiệm và cost allocation |
| Repository/template/deployment links | Gắn đường chuẩn từ mã tới môi trường |
| Environment references | Truy tìm dev, staging, prod và trạng thái từng môi trường |
| Runtime identity references | Biết principal nào đại diện workload trong môi trường |
| Resources và consumers | Biết tài nguyên thuộc sở hữu và tài nguyên đang sử dụng |
| Runbooks, dashboards, SLO | Hỗ trợ vận hành và xử lý sự cố |
| Lifecycle status | Active, deprecated, archived hoặc deleted theo hợp đồng |
| Last reconciled/version | Biết thông tin có được cập nhật gần đây không |

Tùy thiết kế, catalog có thể chứa metadata hiển thị, còn một **resource inventory** chuyên trách lưu trạng thái hạ tầng chi tiết. Đối với ứng dụng, cả hai nên liên kết qua stable IDs và API rõ ràng; không bắt portal đọc trực tiếp Terraform state hoặc gọi cloud admin API chỉ để tạo trang thông tin.

## 6. Kết quả từ provisioner cần được chuẩn hóa thành typed references

Mỗi backend trả kết quả khác nhau. Terraform có outputs; Kubernetes trả đối tượng với metadata/status; cloud API trả resource ID và operation status; dịch vụ quản lý có thể trả URL hoặc connection profile. Platform cần một **bước chuẩn hóa kết quả**.

Ví dụ, adapter Terraform lưu trữ có thể trả một payload nội bộ:

~~~json
{
  "backend": "terraform",
  "resourceAddress": "module.invoices.object_store",
  "providerResourceId": "obj-stg-42b72",
  "outputs": {
    "bucketRef": "provider://object/obj-stg-42b72",
    "region": "region-a"
  },
  "observed": {
    "exists": true,
    "privateAccess": true,
    "encrypted": true
  }
}
~~~

Platform không nên trả toàn bộ raw output này cho mọi developer. Một **normalizer** gắn kết quả với request và service identity được chứng thực, dịch trạng thái backend sang contract công khai, kiểm tra policy và tạo reference bền vững:

~~~yaml
apiVersion: platform.example.org/v1
kind: ProvisionedResource
metadata:
  resourceRef: storage://billing/invoice-api/staging/invoices
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/staging
spec:
  capability: object-storage
  profile: standard-private
  ownerTeamRef: team://billing
  lifecyclePolicy: staging-data-retention-90d
status:
  phase: Ready
  provisionedBy:
    operationRef: operation://op-2981
    implementationRef: implementation://object-store/v3
  outputs:
    storageRef: storage://billing/invoice-api/staging/invoices
    connectionRef: connection://billing/invoice-api/staging/invoices
  conditions:
    - type: ResourceProvisioned
      status: "True"
    - type: PolicyVerified
      status: "True"
    - type: AccessBound
      status: "True"
  lastObservedAt: "2026-12-01T08:15:00Z"
~~~

Cả hai đoạn là **ví dụ mô hình**; đường dẫn, version và trường trạng thái cần được đặc tả riêng cho một IDP thực tế.

### Những thông tin không nên đưa ra catalog

- Access key, database password, token, private key hoặc raw secret.
- Nội dung Terraform state/saved plan có thể chứa thông tin nhạy cảm.
- Quy tắc IAM đầy đủ của provider, trừ trường hợp người xem có quyền và nhu cầu hợp lệ.
- Internal account identifiers hoặc topology không cần thiết cho việc sử dụng capability.
- Output chưa được kiểm chứng nhưng gắn nhãn Ready.

Một **reference** không phải credential. Có thể xem `connectionRef` như chỉ dẫn để runtime hoặc người dùng có quyền truy vấn thông tin kết nối thông qua API/secret manager phù hợp. Chính reference vẫn phải được phân quyền khi dereference; việc biết chuỗi URI không tự mang lại quyền.

## 7. Từ service ID đến workload identity an toàn

Để ứng dụng sử dụng storage/database, nền tảng phải **ràng buộc đúng runtime identity với resource**.

Quy trình nên bắt đầu từ danh tính người yêu cầu, không bắt đầu từ một chuỗi `ownerTeam` không được kiểm chứng.

1. Người dùng hoặc automation gửi request kèm danh tính đã xác thực.
2. Platform API kiểm tra principal này có quyền hành động cho service và environment hay không.
3. IDP tra stable service ID, namespace/tenant và owner từ nguồn dữ liệu đáng tin cậy.
4. Workload identity controller tạo hoặc tra runtime identity tương ứng môi trường, chỉ dưới phạm vi được phép.
5. Provisioner tạo resource và bảo đảm resource được gắn metadata owner/ref.
6. Access controller áp dụng binding từ workload identity đã xác minh tới resource được cấp phép.
7. Hệ thống kiểm tra chính sách truy cập thực tế rồi công bố `AccessBound=True`.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant API as Platform API
    participant ID as Identity Authority
    participant Prov as Resource Provisioner
    participant Bind as Access Controller
    participant Cat as Service Catalog
    Dev->>API: Tạo environment, serviceRef
    API->>ID: Xác thực quyền trên service/environment
    ID-->>API: Principal và phạm vi đã xác nhận
    API->>Prov: Cấp phát resource với stable resourceRef
    Prov-->>API: Resource locator, provisioning status
    API->>Bind: Ràng buộc workload principal -> resource
    Bind->>ID: Xác minh workload identity được tin cậy
    ID-->>Bind: Workload principal hợp lệ
    Bind-->>API: Binding áp dụng và kiểm chứng
    API->>Cat: Upsert resource + quan hệ + trạng thái
    Cat-->>Dev: Service page, resourceRef, connectionRef
~~~

### Các cơ chế runtime identity phổ biến

- **Kubernetes workload identity:** gắn pod với service account trong namespace thuộc quyền kiểm soát; một cơ chế federation hoặc token validation xác thực workload khi truy cập API/secret service.
- **Cloud workload identity federation:** trao đổi token ngắn hạn từ issuer đáng tin cậy thành quyền truy cập đã giới hạn vào cloud resource, thay vì cất access key tĩnh trong repository.
- **Workload identity theo chuẩn SPIFFE:** có thể dùng danh tính dạng SPIFFE ID và chứng chỉ/tokens do hạ tầng tin cậy cấp để xác thực workload giữa các dịch vụ.
- **Managed runtime identity:** serverless/managed compute có thể cung cấp service principal hoặc role cho từng workload, với chính sách truy cập giới hạn.

Tên cơ chế không bảo đảm an toàn nếu mapping sai. Cần kiểm tra **issuer, audience, subject, namespace, service account, tenant, environment và thời hạn token** theo thiết kế thực tế. Không cấp quyền cloud chỉ bằng cách tin một trường `serviceName` trong header HTTP do client tự gửi.

### Không dùng danh tính dài hạn chung cho mọi môi trường

Giả sử staging và production dùng chung một IAM principal có quyền ghi production bucket. Khi một workload staging bị xâm nhập, quyền truy cập có thể vượt sang dữ liệu production. Golden path nên dùng **identity và policy theo environment**, kèm phạm vi tài nguyên tối thiểu.

Một service có thể có nhiều workload: API, worker, job migration. Không phải tất cả đều cần cùng quyền. Có thể tạo các **workload principal riêng theo thành phần** và chỉ định rõ các access bindings tương ứng.

## 8. Thiết kế access binding như đối tượng vòng đời độc lập

Đừng gộp quyền truy cập thành một đoạn IAM policy sinh ra rồi bị lãng quên. Một binding cần tồn tại như **một quan hệ có định danh và trạng thái**, để có thể đổi, kiểm toán và thu hồi.

Ví dụ contract nội bộ giả định:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceAccessBinding
metadata:
  bindingRef: binding://billing/invoice-api/staging/invoices-rw
spec:
  subjectRef: workload://billing/invoice-api/staging
  resourceRef: storage://billing/invoice-api/staging/invoices
  permissionProfile: object-read-write
  sourceServiceRef: service://billing/invoice-api
  scope: staging
status:
  phase: Active
  observedAt: "2026-12-01T08:16:00Z"
  conditions:
    - type: PolicyApplied
      status: "True"
    - type: AccessVerified
      status: "True"
~~~

**permissionProfile** là tên năng lực có ngữ nghĩa được platform công bố: ví dụ đọc object, ghi object hoặc chỉ đọc; nó không nên cho phép developer truyền một IAM policy tùy ý.

Phải xác định rõ:

- **Ai yêu cầu binding?** Có quyền trên source service/environment không?
- **Ai sở hữu resource đích?** Khi dùng tài nguyên shared, có cần quyền của owner đích không?
- **Scope quyền là gì?** Bucket/prefix cụ thể, database/schema cụ thể, topic cụ thể hay toàn account?
- **Binding còn hiệu lực bao lâu?** Theo vòng đời workload/environment, hoặc có TTL riêng.
- **Khi nào thu hồi?** Xóa environment, đổi owner, bỏ dependency, hết hạn ngoại lệ hoặc phát hiện sai lệch.
- **Làm sao kiểm tra?** Xác minh policy hiệu lực hoặc thực hiện kiểm thử truy cập được kiểm soát; không chỉ tin API trả thành công.

### Quyền truy cập có thể có nhiều lớp

Một network policy cho phép workload A kết nối B chưa chứng minh workload A có quyền truy cập dữ liệu của B. Tương tự, được gắn IAM role không đồng nghĩa endpoint database chấp nhận kết nối nếu chưa có chứng thực/authorization phù hợp.

Vì vậy, một binding có thể phụ thuộc đồng thời vào:

1. Workload identity hợp lệ.
2. Network path được phép.
3. Resource-level permission đã áp dụng.
4. Cơ chế xác thực/ủy quyền của ứng dụng hoặc dịch vụ dữ liệu.
5. Secret/connection reference hoặc token exchange phù hợp.

Contract nên công bố **kết quả cuối cùng** được cam kết và những bước nào thuộc trách nhiệm ứng dụng. Ví dụ IDP có thể đảm bảo tạo identity và object-store policy, còn quyền thao tác object theo business rule do ứng dụng kiểm soát.

## 9. Liên kết dữ liệu vào catalog: entity và relationship graph

Một service catalog chỉ chứa tên và URL repository chưa đủ để trở thành **cửa vào khám phá tài nguyên** của Internal Developer Platform.

### Mô hình entity gợi ý

| Entity | Khóa ổn định | Quan hệ cần thể hiện |
|---|---|---|
| Team | `teamRef` | `owns` service, environment hoặc resource |
| Service | `serviceRef` | `owned-by`, `has-environment`, `depends-on` |
| Environment | `environmentRef` | `instance-of`, `runs-as`, `has-resource` |
| Workload identity | `workloadRef` | `runs-for`, `has-access-to` |
| Resource | `resourceRef` | `owned-by`, `provisioned-for`, `consumed-by` |
| Access binding | `bindingRef` | `subject`, `resource`, `permissionProfile` |
| Operation | `operationRef` | `changed`, `requested-by`, `resulted-in` |

Một organization có thể dùng một sản phẩm catalog hiện có hoặc xây service catalog nội bộ. Cách lưu trữ entity khác nhau, nhưng **ngữ nghĩa quan hệ** cần nhất quán và truy vết được.

### Một trang service hữu ích sẽ hiển thị gì?

Ví dụ trang **invoice-api** có thể gồm:

**Thông tin chính:** mô tả, owner team, nguồn mã, template, runbook, dashboard, SLO và liên hệ hỗ trợ.

**Môi trường:** staging/production, phiên bản triển khai, trạng thái Ready/Degraded, runtime identity reference và link deployment.

**Tài nguyên sở hữu:** object storage invoices, private database, queue, domain; loại capability, region, resource status, retention và cost center.

**Tài nguyên đang tiêu thụ:** database dùng chung do team khác quản lý, API nội bộ, topic; ai phê duyệt và permission profile đang có.

**Vận hành:** operation gần đây, lỗi provisioning, drift, policy violations, trạng thái backup và link audit theo quyền thích hợp.

Không nên hiển thị nút “Xóa tài nguyên” chỉ dựa vào việc entity xuất hiện trên trang service. Mọi thay đổi phải đi qua **authorization, preview và lifecycle policy** tương ứng.

### Catalog thường không phải nguồn sự thật duy nhất

Có ít nhất ba lớp sự thật khác nhau:

- **Control plane inventory:** nguồn quản lý desired state, owner, resource identity và quan hệ được IDP tạo.
- **Provider/backend:** nguồn quan sát resource thực tồn tại, trạng thái quyền và cấu hình.
- **Catalog projection:** góc nhìn giúp developer khám phá và điều hướng.

Một catalog có thể tạm **chưa cập nhật** trong khi provisioning đã hoàn thành. Cần có `lastObservedAt`, `lastSyncedAt` và trạng thái đồng bộ để phân biệt lỗi tài nguyên với độ trễ trình bày. Không dùng catalog projection có độ trễ làm cơ sở duy nhất cho quyết định cấp quyền.

## 10. Luồng end-to-end từ cấp phát tới catalog

Giả sử yêu cầu cấp object storage có các bước logic sau:

~~~mermaid
flowchart TD
    A["Request ServiceEnvironment"] --> B["Validate + xác nhận service/owner"]
    B --> C["Reserve stable logical resourceRef"]
    C --> D["Resolve mapping + policy + quota"]
    D --> E["Provision actual cloud resource"]
    E --> F["Normalize outputs và verify config"]
    F --> G["Create/update workload access binding"]
    G --> H["Verify identity + access + conditions"]
    H --> I["Commit resource inventory + binding relationships"]
    I --> J["Publish event / upsert catalog projection"]
    J --> K["Show outputs, links và trạng thái trong portal/API"]
    K --> L["Continuous reconciliation + lifecycle"]
~~~

**Reserve logical ID** trước hoặc trong provisioning giúp retry tìm lại đúng resource. Cần đảm bảo việc reserve có cơ chế chống trùng; không nên mỗi retry tự sinh resourceRef mới.

**Normalize outputs** không được tạo `Ready` chỉ vì IaC apply kết thúc; policy và access binding phải được quan sát theo tiêu chí của capability.

**Upsert catalog** nên idempotent: cùng một resourceRef và generation không tạo hai entity hoặc hai cạnh trùng khi event được gửi nhiều lần.

### Bản ghi inventory ví dụ

~~~json
{
  "resourceRef": "storage://billing/invoice-api/staging/invoices",
  "serviceRef": "service://billing/invoice-api",
  "environmentRef": "environment://billing/invoice-api/staging",
  "ownerTeamRef": "team://billing",
  "capability": "object-storage",
  "physicalLocators": [
    {
      "provider": "provider-a",
      "region": "region-a",
      "locatorRef": "provider://object/obj-stg-42b72"
    }
  ],
  "provisioning": {
    "operationId": "op-2981",
    "desiredGeneration": 4,
    "observedGeneration": 4
  },
  "status": "Ready",
  "accessBindingRefs": [
    "binding://billing/invoice-api/staging/invoices-rw"
  ]
}
~~~

Đây là một JSON ví dụ; khi sử dụng thực cần schema, kiểu dữ liệu, RBAC và validation. **physicalLocators** là thông tin có thể nhạy cảm tùy hệ thống: catalog cho developer có thể chỉ hiển thị resourceRef, còn backend vận hành giữ locator chi tiết trong inventory có kiểm soát.

### Cách bảo đảm sự kiện không thất lạc

Nếu workflow ghi trạng thái `Ready` vào database rồi gặp lỗi trước khi phát sự kiện cập nhật catalog, resource sẽ tồn tại nhưng không xuất hiện ở catalog. Một cách giải quyết là dùng **transactional outbox** nếu inventory và outbox nằm cùng cơ sở dữ liệu hỗ trợ giao dịch: ghi thay đổi inventory và thông điệp dự kiến phát trong cùng giao dịch, sau đó worker gửi event bất đồng bộ. Consumer cần xử lý trùng thông qua resourceRef và version.

Đây là một cơ chế triển khai có thể dùng, không phải bắt buộc mọi IDP. Phương án khác là **reconciliation định kỳ** từ inventory tới catalog, hoặc kết hợp event-driven với resync. Dù chọn cách nào, hệ thống phải có đường **tự phục hồi khi sự kiện bị mất hoặc catalog tạm thời không khả dụng**.

## 11. Event, version và tính nhất quán cuối cùng

Cấp phát hạ tầng và cập nhật catalog không dễ thực hiện như một giao dịch nguyên tử duy nhất vì đi qua nhiều hệ thống. Cần thiết kế theo **eventual consistency** với trạng thái trung gian rõ ràng.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> ResourceCreated
    ResourceCreated --> BindingAccess
    BindingAccess --> Verifying
    Verifying --> Ready: Resource và access đạt contract
    Verifying --> Degraded: Thiếu điều kiện có thể khắc phục
    Ready --> Updating: Request đổi
    Updating --> Ready: Đồng bộ xong
    Ready --> Deleting: Thu hồi
    Degraded --> Deleting: Thu hồi có kiểm soát
    Deleting --> Retained: Tài nguyên dữ liệu còn retention
    Deleting --> Deleted: Hoàn tất xóa
    Retained --> Deleted: Đủ điều kiện xóa
    Deleted --> [*]
~~~

**Publication status** là một chiều trạng thái khác. Có thể resource **Ready** nhưng `catalogSync=Pending`; portal nên thông báo và liên kết trực tiếp tới operation/inventory đáng tin cậy nếu có quyền, không tạo resource mới vì entry catalog chưa xuất hiện.

### Ngăn event cũ ghi đè trạng thái mới

Ví dụ, event ở generation 4 có trạng thái Ready đến sau event generation 5 đang Updating. Catalog không nên chấp nhận event cũ khiến trạng thái quay lại Ready.

Một projector có thể áp dụng quy tắc:

~~~text
onResourceEvent(event):
    validateSourceAndSignature(event)
    record = catalog.findByStableResourceRef(event.resourceRef)

    if event.generation < record.lastAppliedGeneration:
        acknowledgeAndIgnore(event)

    if event.generation == record.lastAppliedGeneration:
        applyIdempotentlyIfEventVersionNewer(event)
    else:
        upsertResourceAndRelationships(event)

    record.lastAppliedGeneration = max(
        record.lastAppliedGeneration, event.generation
    )
~~~

Pseudocode đơn giản hóa điều kiện sắp xếp; thực tế có thể cần **resourceVersion/sequence number cho từng stream, monotonic version và quy tắc xử lý event thiếu**. Đừng giả định timestamp máy của các hệ thống luôn đồng bộ đủ để quyết định thứ tự chính xác.

### Tránh tạo catalog entry mồ côi

Một event `ResourceCreated` có thể đến trước event `ServiceRegistered`. Hệ thống nên có trạng thái chờ resolution hoặc retry có giới hạn, thay vì tạo entity service mới từ một chuỗi không được xác minh.

Khi nhập dữ liệu từ cloud scanner, metadata tag chưa đủ chứng minh quyền sở hữu. Resource có tag `owner=billing` nên được đưa vào quy trình **candidate matching + verification**, không tự động gán quyền xóa hoặc truy cập cho team billing.

## 12. Service ownership, bảo mật và ranh giới tin cậy

Liên kết resource với service có tác động đến **quyền và trách nhiệm**, vì vậy phải chống việc gắn sai chủ sở hữu, giả mạo service ID và lạm dụng quyền backend.

### Những kiểm tra không được bỏ qua

| Bước | Kiểm tra | Nguy cơ nếu bỏ qua |
|---|---|---|
| Nhận request | Principal có quyền trên service và environment | Người dùng tạo resource dưới team khác |
| Tạo logical reference | ID không trùng và thuộc namespace được ủy quyền | Ghi đè/cướp resource của service khác |
| Provisioning | Runner bị giới hạn account/region/scope | Service tự nhận quyền ở môi trường khác |
| Tạo binding | Runtime principal tồn tại và được chứng thực | Gắn quyền cho principal giả |
| Gắn resource đích | ResourceRef và owner đã được kiểm chứng | Kết nối đến tài nguyên ngoài phạm vi |
| Xuất catalog | Projector chỉ nhận event đáng tin cậy | Metadata giả tạo được hiển thị thành sự thật |
| Truy vấn catalog/API | RBAC trên dữ liệu và output references | Lộ topology hoặc thông tin của team khác |
| Xóa/chuyển owner | Approval, retention, revocation và audit | Mất dữ liệu hoặc giữ quyền cũ sau chuyển giao |

**Không dùng tên service như bí mật.** Tên `invoice-api` thường có thể đoán được. Authorization phải dựa trên danh tính đã xác thực, quan hệ ownership từ nguồn đáng tin và chính sách của resource đích.

**Không cho phép client tự chọn principal có quyền cao.** Có thể developer yêu cầu một capability như `object-read-write`; backend sinh binding phù hợp. API không nên nhận tùy ý `iamRoleArn`, `serviceAccountToken`, `cloudAdminIdentity` từ request phổ thông.

**Tách read scope và management scope.** Có quyền xem service catalog không đồng nghĩa có quyền sửa resource, lấy secret, duyệt delete hay cấp permission. Portal cần thể hiện quyền phù hợp từng hành động.

### Hạn chế confused deputy

**Confused deputy** có thể xảy ra khi platform controller có quyền cloud rộng hơn user và bị lừa thực hiện thao tác thay họ. Ví dụ, developer A yêu cầu `resourceRef` của team B rồi controller dùng quyền admin để cấp policy đọc bucket B cho workload A.

Cơ chế phòng ngừa phải kiểm tra **quyền của requester trên source**, **quyền cấp phép của resource owner đích**, **đúng namespace/tenant** và **permission profile hợp lệ** trước khi dùng đặc quyền của controller. Không đủ nếu controller chỉ xác minh request hợp lệ về YAML.

### Không tự động suy quyền từ việc cùng team

Hai service cùng owner team có thể không được phép đọc dữ liệu của nhau. Quan hệ `ownedBy` nhằm trách nhiệm; access binding cần phê duyệt hoặc policy riêng. Điều này đặc biệt quan trọng khi một team có nhiều môi trường, dữ liệu nhạy cảm hoặc workload bên thứ ba.

## 13. Biến kết quả cấp phát thành kết nối dễ sử dụng

Developer không muốn truy vấn mười màn hình để tìm URL, secret hoặc cách dùng bucket. Một golden path có thể trả về **connection profile** và tích hợp chúng với template runtime.

Ví dụ, sau khi cấp phát object storage, portal có thể hiển thị:

> **Storage “invoices” — Ready**  
> Được dùng bởi: invoice-api/staging  
> Quyền: workload invoice-api/staging có thể đọc và ghi object trong phạm vi đã cấp  
> **Tham chiếu kết nối:** `connection://billing/invoice-api/staging/invoices`  
> **Trạng thái:** ResourceProvisioned=True; AccessBound=True; PolicyVerified=True  
> **Tài liệu:** Cách cấu hình SDK bằng workload identity

### Không nhúng credential dài hạn vào template

Một ứng dụng mẫu có thể lấy thông tin kết nối ở runtime qua SDK hoặc config service, dùng workload identity để xác thực. Mã minh họa:

~~~text
serviceIdentity = RuntimeIdentity.current()

connection = PlatformConnections.resolve(
    ref = "connection://billing/invoice-api/staging/invoices",
    identity = serviceIdentity
)

storageClient = ObjectStorageClient(
    endpoint = connection.endpoint,
    credentials = serviceIdentity.shortLivedCredentialsFor(connection)
)

storageClient.putObject("2026/12/invoice-001.pdf", content)
~~~

Đây là **pseudocode khái niệm**, không phải SDK có thật. Trong hệ thống thực, có thể client nhận endpoint qua environment config và cloud SDK tự lấy credential qua workload identity. Điểm cốt lõi là **không chép access key vào YAML, image, Git repository, log hay catalog**.

Khi application được triển khai nhiều replica, các replica có thể dùng cùng một runtime principal theo policy hoặc mỗi thành phần có principal riêng. Phạm vi truy cập phải được xác định bằng workload/tenant/environment, không bằng vị trí node hay địa chỉ IP tạm.

### Trường hợp quyền vẫn chưa hoàn tất

Nếu bucket đã được cấp nhưng access policy chưa lan truyền đến mọi backend, status nên thể hiện **BindingAccess** hoặc `AccessBound=False`, với retry policy và operation link. Không trả credential “tạm” quyền quá rộng để ứng dụng hoạt động bằng mọi giá.

Sẵn sàng ở đây có thể nghĩa: resource tồn tại, policy đã áp dụng và truy cập đã kiểm chứng trong phạm vi được phép. Nó **không tự động bảo đảm** logic nghiệp vụ như xử lý hóa đơn hay transaction của ứng dụng đã đúng.

## 14. Tích hợp vào service template và triển khai chuẩn

Trong IDP, liên kết resource thường bắt đầu từ **service template** lúc tạo repository và kéo dài tới deployment.

Một golden path có thể thực hiện:

1. **Register service:** tạo stable service ID, owner được xác thực, catalog entry và các liên kết tới repository/template.
2. **Create environment:** gắn environment ID với service ID và chọn deployment profile.
3. **Provision runtime identity:** tạo runtime principal của workload trong phạm vi môi trường.
4. **Request resources:** manifest khai báo capability và logical resource names.
5. **Bind access:** quyền được định nghĩa như quan hệ rõ ràng giữa principal và resource.
6. **Publish connection references:** service template/Helm chart/manifest deployment nhận những reference an toàn.
7. **Deploy:** pipeline sử dụng danh tính automation có quyền triển khai, không đồng nhất với quyền runtime của ứng dụng.
8. **Verify và catalog update:** resource, access, deployment đều có trạng thái và link điều tra.

**Danh tính pipeline khác danh tính workload.** Pipeline có thể cần quyền cập nhật Deployment nhưng không cần quyền đọc toàn bộ hóa đơn; ứng dụng cần quyền đọc/ghi bucket nhưng không nhất thiết có quyền thay network policy. Nhập hai principal làm một tạo phạm vi quyền quá rộng.

### Version hóa template không phá vỡ identity

Nâng template từ `web-api@v2` lên `web-api@v3` không có nghĩa phải tạo service ID mới. Nếu chỉ thay deployment manifest hoặc CI pipeline, các resource references và access bindings có thể tiếp tục tồn tại. Nếu v3 đổi cấu trúc workload identity, cần migration/rotation có kiểm soát để tránh mất quyền hoặc tồn tại hai principal cùng quyền quá lâu.

## 15. Thay đổi vòng đời: rename, move, replace và delete

Liên kết đúng ở lúc tạo chưa đủ. Một IDP phải duy trì quan hệ trong suốt vòng đời của service và resource.

### 15.1. Rename service hoặc repository

Tên hiển thị có thể đổi từ **invoice-api** sang **billing-docs-api**. IDP nên giữ stable internal ID, cập nhật alias và URL catalog, và chỉ thay các reference bên ngoài khi cần. Nếu public logical URI chứa tên cũ, phải có cơ chế alias/redirect hoặc migration versioned rõ ràng.

Không tự tạo một service mới rồi xóa service cũ chỉ vì đổi tên repository; cách đó dễ làm mất lịch sử owner, tài nguyên và quyền.

### 15.2. Chuyển quyền sở hữu

Khi chuyển service từ team billing sang team finance, cần:

- Xác nhận quyền chuyển giao và sự chấp thuận của owner đích.
- Đổi metadata catalog, hỗ trợ vận hành và cost center.
- Kiểm tra quyền của người dùng, pipeline và workload trong cả hai team.
- Không tự động chuyển dữ liệu hoặc quyền IAM nếu điều đó vi phạm chính sách.
- Thu hồi quyền quản trị cũ khi không còn cần thiết.
- Lưu audit về ai chuyển, vì sao và khi nào.

**Chuyển owner không mặc nhiên là chuyển region, account hay physical resource.** Các thay đổi này có thể đòi migration với kế hoạch riêng.

### 15.3. Replace tài nguyên

Nếu storage được thay bằng một backend khác, logical reference có thể được giữ để ứng dụng không phụ thuộc vào physical name; nhưng **khả năng di chuyển dữ liệu và thay đổi endpoint** phải tuân theo hợp đồng. Cần theo dõi `old physical locator`, `new locator`, trạng thái đồng bộ, cutover và giai đoạn giữ tài nguyên cũ.

Nếu thay resource không thể giữ nguyên ngữ nghĩa (ví dụ không đáp ứng retention hay latency), không được tự tuyên bố hai backend tương thích chỉ vì chúng cùng là object storage.

### 15.4. Xóa môi trường

Thu hồi phải xử lý theo thứ tự phụ thuộc. Một quy trình có thể:

1. Chặn yêu cầu mới hoặc đánh dấu environment đang Deleting.
2. Đánh giá impact, quyền sở hữu, retention, backup và consumer.
3. Dừng workload/ingress theo policy.
4. Thu hồi runtime access bindings và secrets/credential leases liên quan.
5. Thu hồi compute, route và những resource được phép xóa.
6. Giữ lại resource dữ liệu theo retention nếu còn nghĩa vụ.
7. Đánh dấu resource là Retained/Deleting/Deleted trong inventory và catalog.
8. Chỉ công bố Deleted khi điều kiện vòng đời đã được thỏa mãn; giữ audit/tombstone theo chính sách.

Nếu bucket phải giữ thêm 90 ngày, có thể xóa môi trường compute nhưng giữ một **data resource record** với owner và lịch xóa. Không để catalog hiển thị bucket như đã xóa khi nó vẫn tồn tại, cũng không để quyền workload cũ tồn tại trong suốt thời gian retention nếu không có lý do hợp lệ.

### 15.5. Tài nguyên mồ côi

Một resource bị coi là **nghi mồ côi** khi không tìm được owner/service hợp lệ trong inventory, hoặc quan hệ chưa được đối soát. Không được xóa ngay chỉ vì một tag mất hoặc entry catalog tạm thời không xuất hiện.

Quy trình dọn dẹp an toàn: phân loại resource, kiểm tra provider inventory, thử khôi phục quan hệ từ operation/audit, xác định policy dữ liệu, liên hệ owner phù hợp và chỉ thu hồi theo quy trình có phê duyệt nếu cần.

## 16. Trường hợp nhiều môi trường, nhiều cluster và tài nguyên dùng chung

### Một service, nhiều environment

Cùng `serviceRef` có thể có ba environment. Nên có các `environmentRef` khác nhau và runtime identities độc lập, ví dụ:

~~~text
service://billing/invoice-api
  environment://billing/invoice-api/dev
    workload://billing/invoice-api/dev
    storage://billing/invoice-api/dev/invoices

  environment://billing/invoice-api/staging
    workload://billing/invoice-api/staging
    storage://billing/invoice-api/staging/invoices

  environment://billing/invoice-api/prod
    workload://billing/invoice-api/prod
    storage://billing/invoice-api/prod/invoices
~~~

Danh sách trên là **mô hình định danh minh họa**. Không nên cho production đọc/ghi dữ liệu staging hoặc ngược lại chỉ vì có cùng serviceRef cha.

### Một service, nhiều cluster/region

Một production service có thể chạy ở nhiều cluster hoặc region. Khi đó `environmentRef` có thể ánh xạ tới nhiều `deploymentRef` hoặc `workloadInstanceRef` với runtime principals tương ứng. IDP phải định nghĩa danh tính ở cấp service chung hay cấp workload instance và quyền nào được phép chia sẻ giữa các instance.

Ví dụ, một workload ở region-a có thể cần object storage riêng region-a; việc cấp quyền đọc vào bucket region-b có thể bị hạn chế vì data residency. Catalog relation nên thể hiện region và scope để developer không hiểu sai phạm vi sử dụng.

### Tài nguyên dùng chung

Một database managed service có thể được đội nền tảng sở hữu và phục vụ nhiều consumer. Mô hình phù hợp:

- **Owner:** platform-data hoặc team quản lý database.
- **Resource:** stable database resourceRef.
- **Consumers:** danh sách service/environment đã được chấp thuận.
- **Bindings:** từng consumer principal và permission profile.
- **Deletion protection:** không xóa resource khi còn binding/consumer nếu policy không cho phép.

Nếu một consumer tự xóa environment, IDP chỉ thu hồi **binding của consumer đó**. Không được tự động xóa database dùng chung vì một service ngừng sử dụng.

## 17. Quan sát và xử lý lỗi liên kết

Một workflow có thể thành công ở bước IaC nhưng thất bại ở bước identity binding hoặc catalog publish. Cần có lỗi dễ hiểu và trạng thái độc lập.

| Tình huống | Trạng thái nên thể hiện | Hành động của platform |
|---|---|---|
| ServiceRef không tồn tại | `SERVICE_NOT_FOUND` | Gợi ý đăng ký service hoặc sửa reference |
| User không có quyền trên service | `SERVICE_SCOPE_FORBIDDEN` | Dừng trước cấp phát, hướng đến owner hợp lệ |
| Resource tạo xong nhưng binding lỗi | `ACCESS_BINDING_FAILED` | Giữ resourceRef/operation, retry an toàn, chưa Ready |
| Workload principal chưa sẵn sàng | `WORKLOAD_IDENTITY_PENDING` | Chờ/tạo identity đúng scope, kiểm tra issuer |
| Catalog tạm ngừng hoạt động | `CATALOG_SYNC_PENDING` | Giữ inventory, phát lại event/resync |
| Event cũ đến trễ | `STALE_EVENT_IGNORED` | Không ghi đè generation mới |
| Có hai resource cùng logical ID | `RESOURCE_ID_CONFLICT` | Chặn update, điều tra ownership và idempotency |
| Quyền vẫn tồn tại sau thu hồi | `ACCESS_REVOCATION_FAILED` | Cảnh báo mức phù hợp, retry và escalation |
| Provider có resource không có owner xác thực | `RESOURCE_OWNERSHIP_UNRESOLVED` | Quarantine hoặc inventory candidate, review thủ công |
| Storage còn retention sau xóa environment | `RESOURCE_RETAINED` | Giữ record, owner, retention deadline, bảo vệ quyền |

### Phân biệt ba trạng thái cần quan sát

- **Provisioning state:** resource vật lý đã tạo/cập nhật thành công chưa?
- **Access state:** principal có quyền chính xác và truy cập thực sự hoạt động chưa?
- **Catalog synchronization state:** relation và metadata có được publish mới nhất không?

Không gộp ba kết quả này vào một boolean `success`. Một resource có thể usable dù catalog projection chậm, hoặc catalog đã hiển thị entry khi access chưa sẵn sàng. UI phải diễn đạt đúng để người dùng biết nên retry, xem runbook hay chờ đồng bộ.

### Phép đo và logging

Mỗi operation nên mang **correlation ID** xuyên API, provisioner, identity controller, access controller và catalog projector. Có thể lưu:

- Stable service/environment/resource/binding references.
- Requester đã xác thực, owner team và lý do phê duyệt.
- Operation ID, desired generation và observed generation.
- Backend implementation version, output normalization version.
- Policy decision, runtime principal đã liên kết và access verification outcome.
- Event ID, projector version, thời điểm đồng bộ và retry count.

Cần giới hạn quyền đọc audit. Không log token, private key, secret hoặc full IAM credentials để tăng khả năng debug.

## 18. Kiểm thử hợp đồng liên kết và các bất biến

Để bảo đảm catalog phản ánh đúng hạ tầng, cần kiểm thử cả **định danh**, **phân quyền**, **trạng thái thực** và **độ bền khi gặp lỗi**.

### Ma trận kiểm thử

| Kịch bản | Kết quả kỳ vọng |
|---|---|
| Tạo service/environment hợp lệ | Stable references được tạo và hiển thị trong catalog |
| Retry provisioning cùng request | Không tạo trùng resource hoặc cạnh quan hệ |
| Đổi display name/repository | Stable service ID và liên kết vẫn còn |
| Requester dùng serviceRef của team khác | Bị từ chối trước khi provision |
| Client tự khai `approvedBy` hoặc runtime principal | Không được coi là nguồn thẩm quyền |
| Bucket đã tạo nhưng access binding chưa áp dụng | Chưa báo capability Ready |
| Binding trỏ sai environment | Bị từ chối; không cấp quyền cross-environment |
| Workload identity hợp lệ nhưng xin quyền quá rộng | Policy chỉ cho permission profile được phép |
| Event catalog đến trùng hoặc sai thứ tự | Projector idempotent, version mới không bị ghi đè |
| Catalog downtime sau provisioning | Inventory vẫn đúng, resync phục hồi catalog |
| Resource bị sửa ngoài luồng | Drift được phát hiện, cập nhật compliance/conditions |
| Chuyển owner team | Quyền quản trị, cost allocation và audit cập nhật có kiểm soát |
| Xóa một consumer của shared resource | Chỉ thu hồi binding của consumer, không xóa resource chung |
| Environment bị xóa nhưng storage còn retention | Storage được đánh dấu Retained và vẫn có owner |
| Xóa resource hoàn tất | Catalog/inventory và runtime policy phản ánh đã thu hồi |
| Physical resource được migrate | Logical reference và history xử lý đúng hợp đồng |

### Các bất biến kiến trúc nên giữ

1. **Mỗi resource quản lý bởi IDP có stable resourceRef và owner xác thực.**
2. **Một resourceRef không được ánh xạ đồng thời đến hai resource vật lý không phù hợp**, trừ khi hợp đồng nêu rõ cơ chế multi-target/migration.
3. **Không cấp quyền chỉ dựa trên chuỗi tên service hoặc metadata catalog do client sửa.**
4. **Một binding phải có source principal, target resource, permission profile và scope kiểm chứng được.**
5. **Xóa environment phải kích hoạt đánh giá/revocation các binding liên quan**, kể cả khi dữ liệu được giữ theo retention.
6. **Catalog không được ghi đè thế hệ trạng thái mới bằng sự kiện cũ.**
7. **Không công bố Ready nếu điều kiện tài nguyên và quyền bắt buộc chưa đạt.**
8. **Mọi output nhạy cảm được xử lý theo quyền, không phát tán qua catalog.**

Nên triển khai **unit tests** cho schema/ref/graph và policy; **contract tests** cho provisioner + normalizer + identity adapter; **integration tests** để kiểm tra quyền thực tế; **failure-injection tests** cho event loss, duplicate, stale generation, provider timeout và partial failure.

Một test đáng giá là dùng workload staging thực để thử truy cập storage production và xác minh **bị từ chối**, đồng thời workload staging có quyền đúng trên storage staging. Chỉ nhìn thấy IAM policy đã được tạo chưa đủ để chứng minh chính sách có hiệu lực như dự kiến.

## 19. Đo trải nghiệm developer và chất lượng vận hành

Tính năng liên kết tài nguyên không nên chỉ đo số entity được ghi vào catalog. Nên đo liệu developer có thể **tìm, hiểu và sử dụng tài nguyên** sau khi yêu cầu cấp phát hay không.

| Chỉ số | Cách diễn giải | Tác dụng |
|---|---|---|
| **Time to usable resource (p50/p95)** | Từ request hợp lệ đến khi resource và access binding đạt Ready | Đánh giá thời gian người dùng thực sự có thể sử dụng |
| **Catalog publication latency** | Từ khi inventory cập nhật đến khi relation hiển thị trong catalog | Phát hiện chậm đồng bộ/projector |
| **Resource-to-service linkage coverage** | Tỷ lệ resource IDP quản lý có service/environment/owner hợp lệ | Phát hiện tài nguyên thiếu quan hệ |
| **Access binding success rate** | Tỷ lệ binding hợp lệ được áp dụng và kiểm chứng thành công | Đánh giá chất lượng identity integration |
| **Orphan resource count/age** | Tài nguyên không xác định owner hoặc quan hệ sau thời gian định nghĩa | Cải thiện cleanup và audit |
| **Revocation latency** | Từ khi quyền cần thu hồi đến khi backend xác nhận thu hồi | Giảm rủi ro quyền tồn lưu |
| **Developer discovery success** | Người dùng tìm được resource, owner, runbook và connectionRef mà không cần ticket | Đo chất lượng catalog |
| **Manual support rate** | Tỷ lệ yêu cầu cần platform engineer cung cấp endpoint/quyền thủ công | Theo dõi giá trị self-service |
| **Catalog accuracy** | Mức khớp giữa inventory, backend và projection qua đối soát mẫu | Phát hiện dữ liệu hiển thị sai |
| **Developer satisfaction** | Phản hồi về dễ tìm resource, hiểu quyền, khắc phục lỗi | Cải tiến trải nghiệm sản phẩm |

Nên phân biệt **resource provisioning failure**, **access binding failure** và **catalog projection delay**. Nếu tất cả cùng bị ghi thành “provisioning failed”, số liệu sẽ che mất nguyên nhân thực.

Một mục tiêu nội bộ minh họa có thể là: với capability chuẩn trong dev, **95% resource đủ điều kiện được hiển thị trong catalog trong vòng hai phút sau khi hoàn tất đăng ký inventory**. Giá trị thật phải dựa trên SLA, kiến trúc event, nhu cầu người dùng và phép đo thực tế; không coi mục tiêu này là một quy chuẩn ngành.

## 20. Tình huống thực hành: ai được dùng database dùng chung?

Trong IDP giả định có các entity sau:

- **team://data-platform** sở hữu `resourceRef: database://shared/customer-profile`.
- **service://commerce/checkout-api** chạy ở `environment://commerce/checkout-api/staging`.
- **service://commerce/order-worker** chạy ở `environment://commerce/order-worker/prod`.
- Dữ liệu customer-profile thuộc nhóm được kiểm soát; service chủ sở hữu cho phép các consumer đủ điều kiện xin quyền **read-only**.
- Một engineer thuộc commerce gửi yêu cầu cho cả hai service cùng quyền đọc database.

### Nhiệm vụ

Hãy thiết kế luồng từ request tới catalog và xác định:

1. Những danh tính nào cần phân biệt: requester, service, environment, runtime principal, resource owner và provider resource?
2. Khi requester có quyền cập nhật checkout-api nhưng không có quyền trên order-worker/prod, yêu cầu nào được xử lý?
3. Có thể tự động cấp quyền read-only cho checkout-api/staging chỉ vì cùng organization không?
4. Resource owner cho phép read-only; vì sao binding vẫn cần kiểm tra scope database/schema, identity và đường mạng?
5. Sau khi xóa checkout-api/staging, những quan hệ và quyền nào cần thu hồi? Database dùng chung có nên bị xóa không?
6. Nếu Terraform tạo database đã thành công nhưng projector catalog mất kết nối, người dùng và nền tảng nên quan sát trạng thái nào?
7. Khi database migrate sang provider khác nhưng vẫn đáp ứng contract, stable resourceRef và physicalLocator cần được quản lý ra sao?

### Gợi ý cách giải

**Về quyền yêu cầu:** platform API phải kiểm tra danh tính engineer trên từng source service/environment. Yêu cầu trên order-worker/prod bị từ chối nếu thiếu quyền; không thực thi chỉ vì cùng team commerce hoặc vì trường request trông hợp lệ.

**Về quyền consumer:** resource owner/policy của data-platform phải cho phép checkout-api/staging nhận permission profile read-only. Access binding nên chỉ rõ **workload principal đã xác thực**, target database/schema và thời hạn/scope quyền. Một policy mạng có thể cho phép kết nối nhưng chưa đủ cho database authorization.

**Về catalog:** ghi nhận database do data-platform sở hữu, checkout-api/staging là consumer khi binding Active, liên kết tới runbook và owner đúng. Khi checkout-api/staging bị xóa, thu hồi binding của consumer và cập nhật graph; **không xóa database dùng chung** vì nó vẫn thuộc resource owner và có thể có consumer khác.

**Về eventual consistency:** nếu inventory có resource Ready và binding đã kiểm chứng nhưng catalog chưa sync, hiển thị trạng thái catalog Pending/Degraded tùy hợp đồng, giữ operation ID và thực hiện replay/resync. Không tạo resource thứ hai để “sửa” việc thiếu entity catalog.

**Về migration:** giữ logical resourceRef khi khả năng sản phẩm được duy trì theo hợp đồng, ghi lại phiên bản mapping và lịch sử physical locator, kiểm tra dữ liệu/permissions/endpoint và chỉ cutover khi điều kiện tương thích đã đạt.

## 21. Checklist nghiệm thu cho liên kết provisioning, identity và catalog

- [ ] Service và environment có stable IDs; display name/repository có thể đổi mà không mất quan hệ.
- [ ] API kiểm tra quyền requester trên service/environment trước khi cấp phát tài nguyên.
- [ ] Mỗi resource cấp bởi IDP có resourceRef duy nhất và owner/team được xác thực.
- [ ] Logical resourceRef được tách khỏi physical provider ID và có khả năng truy vết.
- [ ] Provisioner outputs được chuẩn hóa theo output contract có phiên bản.
- [ ] Access binding dùng runtime principal đã kiểm chứng, target resource và permission profile tối thiểu.
- [ ] Không suy quyền từ tên service, tag owner hoặc bản ghi catalog không đáng tin cậy.
- [ ] Staging và production có scope identity/quyền phù hợp để ngăn truy cập chéo trái chính sách.
- [ ] Resource dùng chung phân biệt owner, consumer và từng binding độc lập.
- [ ] Resource provisioning, access binding và catalog synchronization có trạng thái/conditions riêng.
- [ ] Không trả Ready trước khi các điều kiện bắt buộc về tài nguyên và quyền đạt được.
- [ ] Catalog có graph service, environment, resource, identity, binding và operation đủ để khám phá và truy vết.
- [ ] Inventory/catalog sync idempotent, có version, xử lý event trùng/trễ và resync sau lỗi.
- [ ] Connection references có kiểm soát quyền; catalog không chứa secrets hoặc raw state.
- [ ] Rename, transfer ownership, migration, deletion và retention có quy trình cập nhật quan hệ rõ ràng.
- [ ] Khi xóa environment, access bindings được đánh giá/thu hồi kể cả nếu tài nguyên dữ liệu còn giữ.
- [ ] Resource mồ côi được đối soát và review trước khi thu hồi; không xóa theo một tag đơn lẻ.
- [ ] Có contract, integration, security, failure-injection tests và bài kiểm tra quyền thực tế.
- [ ] Có telemetry, audit, runbook, ownership và metrics về usability, catalog accuracy và revocation.
- [ ] Các kết quả thể hiện nhất quán qua portal, self-service API, CLI và GitOps.

### Kết luận

**Liên kết kết quả cấp phát với danh tính dịch vụ và catalog** là bước biến hạ tầng đã tạo thành một năng lực có thể sử dụng, khám phá và vận hành trong Internal Developer Platform. Một resource không hoàn toàn “sẵn sàng cho developer” nếu chưa rõ nó thuộc service nào, workload nào được phép truy cập, kết quả nằm ở đâu và ai chịu trách nhiệm suốt vòng đời.

Một IDP được thiết kế như sản phẩm cần **định danh bền vững, output references có hợp đồng, access bindings dựa trên danh tính runtime đáng tin cậy, catalog relations được đồng bộ và trạng thái có thể kiểm chứng**. Khi các cơ chế đó hoạt động cùng nhau, service catalog, template và self-service API trở thành một lộ trình xuyên suốt: từ ý định của developer tới tài nguyên được quản trị an toàn, có thể truy vết, sửa đổi và thu hồi.

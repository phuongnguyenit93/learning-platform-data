# Quản lý phiên bản và thời hạn hỗ trợ của từng golden path

## Mục tiêu bài học

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chúng ta thiết kế **Internal Developer Platform (IDP)** như một **sản phẩm nội bộ**: lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai và vận hành thông qua những **lộ trình chuẩn (golden paths)**. Một lộ trình không kết thúc khi template tạo repository thành công. Nó còn có các hợp đồng về service catalog, self-service API, provisioning, chính sách bảo vệ, CI/CD, runtime, quan sát và hỗ trợ nhà phát triển.

Mỗi thành phần này thay đổi theo thời gian. Phiên bản runtime cũ ngừng được bảo trì; chính sách bảo mật cần cập nhật; API thêm tính năng; template sửa cấu trúc dự án; đội nền tảng thay cơ chế triển khai. Nếu không quản lý phiên bản và thời hạn hỗ trợ, các dịch vụ đã tạo có thể mắc kẹt trên cấu hình cũ, còn đội nền tảng phải duy trì vô hạn những tổ hợp không kiểm thử nổi.

Sau bài học, bạn có thể:

1. Phân biệt phiên bản **golden path**, **template**, **platform API**, **capability**, **runtime**, **extension contract** và **dịch vụ đã sinh ra**.
2. Thiết kế chính sách vòng đời gồm **preview, supported, deprecated, end of support, retired** với thời hạn và cam kết rõ ràng.
3. Xây ma trận hỗ trợ và tương thích theo từng golden path, môi trường, runtime và loại thay đổi.
4. Công bố thay đổi, cảnh báo và tiến trình deprecation để các đội dịch vụ có đủ thời gian chuẩn bị.
5. Thiết kế migration từ phiên bản cũ sang phiên bản được hỗ trợ, gồm kiểm chứng, rollback và xử lý dịch vụ đặc thù.
6. Duy trì service inventory và đo mức sử dụng phiên bản, nợ nâng cấp, rủi ro bảo mật và trải nghiệm developer.
7. Viết support contract cùng kế hoạch phát hành có thể kiểm chứng cho một golden path cụ thể.

**Tình huống xuyên suốt:** IDP có golden path **Java HTTP API**. Phiên bản đầu sử dụng một runtime Java đã cũ và cấu hình CI/CD đời trước. Đội nền tảng muốn đưa ra phiên bản mới với runtime được hỗ trợ, chính sách artifact cải tiến và dashboard thống nhất. Trong khi đó, nhiều dịch vụ như **orders-api**, **inventory-api** và **billing-api** vẫn đang vận hành từ các template trước đây. Bài học dùng các tên và mốc thời gian giả định để minh họa quy trình quản trị.

## 1. Vì sao golden path cần vòng đời sản phẩm riêng?

Golden path là **con đường mặc định được khuyến nghị** cho một nhu cầu lặp lại: ví dụ tạo HTTP API, worker xử lý queue hay batch job. Nó gồm cả một hành trình, không chỉ một bộ file sinh mã.

### 1.1. Ba sự thật cần phân biệt

**Thứ nhất, template mới không tự động cập nhật các dịch vụ đã sinh.** Một repository tạo ở template phiên bản 1.2 vẫn giữ code và cấu hình thời điểm được tạo, trừ khi có cơ chế migration hoặc pull request nâng cấp sau này.

**Thứ hai, thành phần vận hành có vòng đời riêng.** API có thể thay đổi độc lập với template; cluster, runtime image, IaC module, database version, pipeline runner hay telemetry collector có lịch bảo trì khác nhau. Golden path phải quản lý **tổ hợp tương thích** giữa chúng.

**Thứ ba, “đang chạy” khác “đang được hỗ trợ”.** Một dịch vụ dùng cấu hình cũ có thể vẫn phục vụ bình thường dù đã hết thời hạn hỗ trợ. Việc này tạo rủi ro cho sửa lỗi, bảo mật, recovery và khả năng thay đổi về sau. Ngược lại, **deprecated** thường chưa có nghĩa lập tức ngừng hoạt động.

Do vậy, đội nền tảng cần cam kết với developer không chỉ “có template để tạo dự án” mà còn “version nào được dùng, được hỗ trợ tới đâu, phải nâng khi nào và làm thế nào để nâng an toàn”.

### 1.2. Các hậu quả khi thiếu chính sách version

| Vấn đề | Biểu hiện | Tác động |
|---|---|---|
| Drift giữa các dịch vụ | Dự án cũ dùng pipeline, quyền và manifest khác dự án mới | Khó vận hành, khó đảm bảo chính sách |
| Không biết phạm vi hỗ trợ | Developer không biết version nào còn được sửa lỗi | Tốn ticket và tranh cãi trách nhiệm |
| Nâng cấp không có lộ trình | Nhiều repo chỉnh tay, thiếu test và rollback | Tăng lỗi triển khai, khó ước lượng công việc |
| Tổ hợp không kiểm soát | Nhiều runtime, framework, profile, plugin không có compatibility matrix | Chi phí kiểm thử và support tăng |
| Chính sách bị chậm triển khai | Lỗi bảo mật đã có bản sửa nhưng workload cũ không được cập nhật | Tồn tại rủi ro có thể tránh |
| Thông báo muộn | Team nhận tin EOL khi sản phẩm mới chuẩn bị release | Bị động, có thể gián đoạn nghiệp vụ |
| Phụ thuộc vào một cá nhân | Không có inventory và owner nâng cấp | Dịch vụ không ai nhận trách nhiệm |

Giải pháp cần có **một nguồn sự thật về vòng đời golden path** và **sổ theo dõi phiên bản từng dịch vụ**, không chỉ một bảng chú thích nằm rải rác trong wiki.

## 2. Phiên bản của golden path không đồng nhất với phiên bản của template

Một golden path thường là tập hợp nhiều sản phẩm và hợp đồng. Khi công bố version, phải giải thích **version đó định danh điều gì**.

### 2.1. Các lớp cần theo dõi

| Lớp | Đối tượng được version | Ví dụ | Ai chịu trách nhiệm chính |
|---|---|---|---|
| **Golden path release** | Hợp đồng hành trình và bộ capability được hỗ trợ | java-http-api path 2.0 | Product owner / platform team |
| **Scaffolding template** | Mã mẫu, cấu trúc repo, pipeline, manifest khởi tạo | java-http-api-template 3.4 | Template maintainer |
| **Platform API** | Schema request/response, lỗi, auth và hành vi | services API v2 | Platform API team |
| **IaC/capability** | Module cấp tài nguyên, database/queue profile | managed-db contract v3 | Capability owner |
| **Runtime/base image** | Version language, container image, cluster/controller | Java LTS A; runtime profile 5 | Runtime/platform team |
| **CI/CD contract** | Interface pipeline, gates, artifact metadata | delivery contract v2 | Delivery platform team |
| **Extension contract** | Hook/plugin API, schema, timeout và quyền | test-hook contract v1 | Extension owner |
| **Policy baseline** | Quy tắc bảo mật, quota, network, identity | security baseline 2027.1 | Policy owner |
| **Application release** | Phiên bản mã nghiệp vụ của một dịch vụ | inventory-api 1.8.2 | Service owner |

Ví dụ: **java-http-api golden path 2.0** có thể khuyến nghị template 3.4, API v2, CI contract v2, profile runtime 5, policy baseline 2027.1. Không nhất thiết mọi thành phần dùng cùng số 2.0.

**Golden path version** định nghĩa **tổ hợp được kiểm thử và cam kết**. **Application version** định danh phần mềm nghiệp vụ độc lập. Đừng đồng nhất hai khái niệm khi báo lỗi hoặc yêu cầu nâng cấp.

### 2.2. “Được tạo từ template” và “đang tuân thủ phiên bản” khác nhau

Một repo sinh từ template 2.0 có thể đã nâng pipeline, thay image và áp policy mới; khi đó provenance gốc là template 2.0, nhưng khả năng tuân thủ hợp đồng hiện tại cần được đánh giá theo **effective configuration** và trạng thái thực tế.

Ngược lại, repo được sinh hôm nay từ template mới vẫn có thể bị thay đổi thủ công làm lệch chuẩn. Vì vậy service inventory nên ghi **cả nguồn gốc lẫn bằng chứng conformance**.

Những trường hữu ích:

- **createdFromTemplateId / createdFromTemplateVersion**: nguồn bootstrap ban đầu.
- **declaredPathId / declaredPathVersion**: lộ trình và phiên bản hợp đồng mà dịch vụ đang chọn.
- **runtimeProfile / runtimeVersion**: môi trường thực thi có hiệu lực.
- **deliveryContractVersion**: cách build, publish và deploy artifact.
- **policyEvaluationVersion / lastEvaluatedAt**: bản policy và lần đánh giá gần nhất.
- **migrationState**: chưa lên kế hoạch, đang nâng, bị chặn, hoàn tất hoặc có ngoại lệ.
- **owner / environment / criticality**: người chịu trách nhiệm và tác động rủi ro.

Không suy ra tất cả các trường chỉ từ một file package manifest. Hệ thống cần đối chiếu catalog descriptor, pipeline, registry, deployment và policy results.

### 2.3. Version của golden path nên phản ánh thay đổi hợp đồng

Đội nền tảng có thể chọn **Semantic Versioning** hoặc quy ước release khác. Semantic Versioning thường dùng các thành phần **MAJOR.MINOR.PATCH**, nhưng chỉ hữu ích khi xác định rõ đâu là **public contract** và thế nào là tương thích.

Một quy ước gợi ý:

| Loại | Khi nào sử dụng | Ví dụ minh họa |
|---|---|---|
| **PATCH** | Sửa lỗi tương thích, không đổi hành vi người dùng cần dựa vào | 2.1.0 → 2.1.1 sửa lỗi scaffold |
| **MINOR** | Thêm optional capability/profile có default giữ hành vi cũ | 2.1 → 2.2 thêm profile high-memory |
| **MAJOR** | Thay đổi phá vỡ hợp đồng hoặc yêu cầu migration rõ | 2.x → 3.0 đổi schema hook và runtime contract |

Quy ước này là **chính sách thiết kế**, không phải bảo đảm rằng mọi thay đổi bảo mật là patch hoặc mọi upgrade runtime đều major. Ví dụ thay đổi mặc định network exposure có thể tác động lớn dù không đổi API schema. Cần xét **hành vi thực tế và compatibility**, không chỉ số lượng file thay đổi.

Nếu path dùng **release train theo ngày** thay cho SemVer (ví dụ 2027.03), phải công bố thêm nhãn compatibility và mức độ thay đổi. Version number không thay thế changelog và migration guide.

## 3. Xác định support contract trước khi hứa thời hạn

**Support contract** là lời cam kết công khai và kiểm chứng được: phiên bản nào được cung cấp, hỗ trợ bao lâu, điều kiện nào áp dụng, lỗi loại nào được xử lý và cách thoát khỏi phiên bản cũ.

### 3.1. Nội dung tối thiểu

Một support contract cho từng golden path nên nêu:

1. **Phạm vi:** tên path, version, loại workload, environment, runtime, extension và capability đi kèm.
2. **Điều kiện:** cấu hình nào được hỗ trợ đầy đủ; đâu là preview, off-ramp, ngoại lệ hoặc ngoài phạm vi.
3. **Mốc vòng đời:** ngày công bố, ngày bắt đầu hỗ trợ, thời điểm deprecated, ngày kết thúc hỗ trợ, thời gian rút bỏ nếu có.
4. **Loại hỗ trợ:** xử lý bug, hỗ trợ bảo mật, tài liệu, migration, platform incident và giới hạn chi tiết.
5. **Trách nhiệm:** đội nền tảng vs đội phát triển; kênh tiếp nhận và escalation.
6. **Tương thích:** bản API/template/runtime/CI/policy nào đã được kiểm thử, có yêu cầu nâng cấp phụ thuộc không.
7. **Thay đổi:** quy trình thông báo, policy exception, xử lý sự cố cấp bách.
8. **Bằng chứng:** trang inventory, tài liệu, changelog, test report và hỗ trợ người dùng.

Không tự hứa **SLA phản hồi trong 30 phút** hoặc **99,99% uptime** nếu chưa có năng lực đo và trách nhiệm đáp ứng. Với cam kết thời gian cụ thể, cần nêu rõ đối tượng đo, khung giờ hỗ trợ, điều kiện loại trừ và kênh báo sự cố.

### 3.2. Hỗ trợ có nhiều hình thức

| Loại | Đội nền tảng làm gì | Giới hạn |
|---|---|---|
| **Feature development** | Thêm chức năng và profile vào các version đang phát triển | Version cũ có thể chỉ nhận sửa lỗi |
| **Bug fix** | Sửa lỗi template, API, provisioning, CI/CD, runtime adapter thuộc phạm vi | Không sửa logic nghiệp vụ của service |
| **Security maintenance** | Cập nhật policy, image và thành phần platform do mình quản lý; cung cấp hướng nâng | Không thể đảm bảo mọi repo cũ tự áp bản vá |
| **Compatibility support** | Test và công bố tổ hợp được hỗ trợ | Tổ hợp ngoài matrix cần review/ngoại lệ |
| **Migration assistance** | Viết guide, validator, PR tự động, hỗ trợ lỗi nâng cấp | Chủ sở hữu app chịu kiểm thử chức năng và phát hành |
| **Incident support** | Xử lý sự cố API/runtime/telemetry theo support boundary | Không mặc định nhận on-call nghiệp vụ của ứng dụng |

Một tổ chức có thể tuyên bố bản **N** nhận tính năng mới, bản **N-1** chỉ sửa lỗi quan trọng trong một khoảng thời gian. Nhưng chính sách này phải gắn **mốc ngày rõ ràng**; chỉ nói “hỗ trợ hai phiên bản mới nhất” có thể gây bất ngờ nếu các phiên bản ra quá nhanh.

### 3.3. Cửa sổ hỗ trợ (support window)

**Support window** là khoảng thời gian mà một version được cam kết hỗ trợ theo mức đã công bố.

Ví dụ **giả định** cho golden path Java API 2.x:

- **Ngày general availability:** 2027-01-15.
- **Supported, có bảo trì và hỗ trợ theo contract:** đến 2027-10-15.
- **Deprecated/transition period:** bắt đầu 2027-10-15 khi 3.x trở thành lựa chọn khuyến nghị.
- **End of support (EOS):** 2028-01-15.
- **Retirement của điểm khởi tạo version cũ:** không sớm hơn EOS, sau khi công bố và kiểm tra phụ thuộc.

Mốc trên **không phải chính sách thực của tổ chức**. Một tổ chức có thể chọn thời gian khác theo mức nghiêm trọng, chu kỳ runtime và năng lực migration. Khi công bố, hãy dùng **ngày ISO cụ thể với múi giờ nếu việc cắt quyền/cắt API diễn ra theo giờ**, tránh thông báo “tháng tới”.

## 4. Trạng thái vòng đời và ý nghĩa cụ thể

Để không nhầm “deprecated” với “đã ngừng chạy”, cần định nghĩa trạng thái cho từng version.

| Trạng thái | Có tạo mới được không? | Cam kết hỗ trợ | Hành động chính |
|---|---|---|---|
| **Experimental / Preview** | Theo quyền và phạm vi thử nghiệm | Chỉ theo thỏa thuận thử nghiệm; API có thể đổi | Thu phản hồi, kiểm thử, công bố giới hạn |
| **Supported / GA** | Có, trong phạm vi công bố | Theo support contract | Vận hành, bảo trì, đo chất lượng |
| **Maintenance / Limited support** | Có thể hạn chế tạo mới | Chủ yếu sửa lỗi/bảo mật được xác định | Chuẩn bị migration, giảm thay đổi mới |
| **Deprecated** | Thường không khuyến nghị tạo mới; có thể chặn tạo mới tùy policy | Vẫn hỗ trợ tới ngày EOS theo mức đã công bố | Thông báo deadline và hướng nâng |
| **End of support (EOS)** | Không nên tạo mới | Không còn cam kết bảo trì thường lệ; có thể có hỗ trợ ngoại lệ có thời hạn | Migration hoặc chấp nhận rủi ro có quản lý |
| **Retired / Removed** | Không | Capability/version đã ngừng cung cấp theo kế hoạch | Xác minh không còn phụ thuộc chưa xử lý |

**Deprecated không tự động đồng nghĩa EOS. EOS không tự động có nghĩa workload đang chạy sẽ bị tắt.** Đối với version của template, retirement có thể chỉ dừng tính năng tạo repo mới; đối với một API endpoint cũ, retirement có thể làm client cũ không gọi được. Vì vậy phải công bố **đối tượng nào thay đổi** và **tác động tới workload đang tồn tại**.

### 4.1. Một state machine vòng đời minh họa

~~~mermaid
stateDiagram-v2
    [*] --> PREVIEW
    PREVIEW --> SUPPORTED: Có DoD, test, owner và docs
    PREVIEW --> CANCELLED: Không đáp ứng điều kiện
    SUPPORTED --> MAINTENANCE: Dừng phát triển tính năng mới
    MAINTENANCE --> DEPRECATED: Có bản thay và kế hoạch nâng
    SUPPORTED --> DEPRECATED: Có thông báo hợp lệ
    DEPRECATED --> END_OF_SUPPORT: Đến ngày EOS
    END_OF_SUPPORT --> RETIRED: Đã xác minh điều kiện rút bỏ
    END_OF_SUPPORT --> LIMITED_EXTENSION: Ngoại lệ được phê duyệt có thời hạn
    LIMITED_EXTENSION --> END_OF_SUPPORT: Hết thời hạn
    CANCELLED --> [*]
    RETIRED --> [*]
~~~

Sơ đồ là **mẫu quản trị**, không có nghĩa mọi phiên bản bắt buộc đi qua mọi trạng thái. Nếu có lỗ hổng nghiêm trọng không thể khắc phục trên runtime cũ, tổ chức có thể cần quy trình khẩn cấp theo chính sách, nhưng vẫn phải đánh giá tác động, truyền đạt và cung cấp đường xử lý phù hợp.

### 4.2. Trạng thái của golden path và trạng thái của dịch vụ khác nhau

Golden path 2.x có thể **DEPRECATED** trong khi inventory-api được tạo từ 2.x vẫn **đang phục vụ production**. Catalog nên lưu ít nhất:

- **Path lifecycle:** version của lộ trình còn hỗ trợ hay đã tới EOS.
- **Application lifecycle:** service đang phát triển, production, tạm ngừng hay decommissioned.
- **Conformance status:** service hiện tại đáp ứng policy/contract nào.
- **Migration status:** app đã lên kế hoạch, đang nâng, đã đạt hay có blocker.

Không đánh dấu một dịch vụ production thành “retired” chỉ vì template gốc đã EOS; đó là hai vòng đời khác nhau, với phương án xử lý riêng.

## 5. Công bố ma trận hỗ trợ theo từng golden path

Một đội nền tảng có thể hỗ trợ nhiều lộ trình: Java HTTP API, Node.js HTTP API, queue worker, batch job. **Mỗi path có rủi ro, runtime và tốc độ phát hành khác nhau**, nên cần ma trận riêng, có thể dùng cùng định dạng.

### 5.1. Ma trận gợi ý

| Golden path | Path version | Runtime/profile | CI/CD contract | Trạng thái | Ngày EOS (ví dụ) | Mốc nâng |
|---|---|---|---|---|---|---|
| Java HTTP API | 3.0 | Runtime profile J-3 | Delivery v3 | Supported | Chưa công bố | Path khuyến nghị |
| Java HTTP API | 2.4 | Runtime profile J-2 | Delivery v2 | Deprecated | 2028-01-15 | Nâng 3.x |
| Node HTTP API | 2.1 | Runtime profile N-2 | Delivery v2 | Supported | 2028-06-30 | Theo changelog |
| Queue worker | 1.8 | Worker profile W-1 | Delivery v2 | Maintenance | 2028-03-31 | Đánh giá 2.x |
| Batch job | 1.2 | Batch profile B-1 | Delivery v1 | Supported | Chưa công bố | Theo roadmap |

Các tên runtime và ngày trên đều **giả định minh họa**, không phải các version phần mềm bên ngoài. Trong thực tế, nên ghi chính xác runtime version, image digest hoặc tập version được hỗ trợ và công bố nguồn dữ liệu chuẩn.

### 5.2. Compatibility matrix chi tiết

Một path version cần gắn với danh sách năng lực hoạt động được:

~~~yaml
# Ví dụ hợp đồng version do IDP định nghĩa, không phải schema chuẩn của công cụ nào.
path:
  id: java-http-api
  version: "3.0.0"
  lifecycle: SUPPORTED
  releasedOn: "2027-10-15"
  support:
    owner: platform-developer-experience
    policyRef: golden-path-support-policy-v2
    endOfSupport: null
  compatibility:
    platformApi: "v3"
    template: "java-api-template-4.0"
    deliveryContract: "v3"
    runtimeProfiles: ["J-3-small", "J-3-medium"]
    deploymentStrategies: ["rolling", "canary"]
    capabilities:
      - managed-database-v3
      - managed-queue-v2
    extensionContracts:
      integrationTests: "v2"
      telemetry: "v2"
  guardrails:
    mandatoryPolicyBaseline: "2027.4"
  docs:
    quickstart: "/golden-paths/java-http-api/3.0/quickstart"
    migration: "/golden-paths/java-http-api/migrate-2-to-3"
~~~

Những thông tin hỗ trợ cần được trả về qua portal/API để các công cụ và người dùng truy vấn **cùng một nguồn sự thật**. Với trường EOS chưa xác định, nên ghi **chưa công bố** hoặc null cùng chính sách sẽ thông báo trước bao lâu; không tự điền một ngày giả.

### 5.3. Kiểm tra tổ hợp thay vì chỉ từng thành phần

Ví dụ template 4.0 chạy được với runtime J-3 và CI contract v3, nhưng **không chắc** chạy được với CI v2 và plugin v1. Ma trận nên phân biệt:

- **Supported:** tổ hợp có hợp đồng, có test và có owner hỗ trợ.
- **Allowed with conditions:** có điều kiện, kiểm tra hoặc giới hạn phạm vi.
- **Preview:** đang thử nghiệm, chưa có cam kết GA.
- **Unsupported:** chưa có cam kết, cần migration/ngoại lệ nếu thực sự phải dùng.
- **Prohibited:** vi phạm policy bắt buộc, không thể sử dụng chỉ bằng cách chấp nhận rủi ro cá nhân.

Cùng một version có thể được hỗ trợ trên **dev** nhưng chưa có trên **production**. Không để portal hiển thị “supported” chung chung mà thiếu scope môi trường.

## 6. Cách phát hành một phiên bản golden path mới

Version của path phải được phát hành có kiểm chứng như một sản phẩm. Cấu hình mới cần vượt **release readiness** trước khi trở thành mặc định cho developer.

### 6.1. Quy trình phát hành đề xuất

~~~mermaid
flowchart TD
    Need["Đề xuất thay đổi/path release"] --> Design["Phân tích compatibility và chính sách"]
    Design --> Implement["Cập nhật template, API, capability, docs"]
    Implement --> Tests["Contract + policy + integration tests"]
    Tests --> E2E["Scaffold dịch vụ mẫu, build, deploy, observe"]
    E2E --> Gate{"DoD + support readiness đạt?"}
    Gate -- "Không" --> Fix["Sửa lỗi và thử lại"]
    Fix --> Tests
    Gate -- "Có" --> Pilot["Preview / pilot có phạm vi"]
    Pilot --> Feedback["Đánh giá telemetry, lỗi, DX, support"]
    Feedback --> Release["Công bố GA + version + changelog"]
    Release --> Adopt["Mở lựa chọn trong catalog/portal/API"]
    Adopt --> Monitor["Theo dõi adoption và lỗi"]
~~~

Các điểm kiểm chứng cần có:

- Bootstrap ra repo có owner, service catalog và docs đúng phiên bản.
- Test/lint/scan/policy gates hoạt động; artifact có provenance/digest.
- Provisioning có operation ID, idempotency và xử lý lỗi rõ.
- Lần triển khai đầu đạt health/smoke test; khả năng quan sát có service/env/version.
- Tính năng được công bố có test cả đường thành công lẫn các lỗi cần chặn.
- Support matrix, support window, runbook và kênh hỗ trợ đã sẵn sàng.
- Nếu thay contract cũ: có migration guide, cách phát hiện dịch vụ chịu tác động và fallback.

**“Template build được” chưa đủ để công bố một path mới là GA.** Phải kiểm thử hành trình đầy đủ mà người dùng được hứa, kể cả khả năng vận hành và quyền.

### 6.2. Release note đủ để hành động

Một changelog tốt phải nêu:

| Mục | Nội dung cần có |
|---|---|
| Phiên bản mới | Path ID và version, ngày GA, môi trường áp dụng |
| Thay đổi nổi bật | Tính năng thêm, mặc định thay, lỗi được sửa |
| Breaking changes | Contract/API/schema/runtime/hook thay đổi gì |
| Tác động tới dịch vụ đã tạo | Tự động hay phải migration, có tác động runtime không |
| Chính sách hỗ trợ | Version nào thành deprecated, ngày EOS cụ thể |
| Yêu cầu hành động | Ai nâng, trước ngày nào, theo hướng dẫn nào |
| Bằng chứng và hỗ trợ | Link migration tool, validator, FAQ, support channel |
| Khôi phục | Có thể rollback thế nào và giới hạn về dữ liệu/state |

Một changelog chỉ viết “nâng Java và cải thiện security” chưa đủ: developer cần biết **version nào của app chịu ảnh hưởng**, **khi nào phải đổi** và **làm thế nào xác nhận đã lên bản hỗ trợ**.

### 6.3. Không bắt mọi đội nâng ngay khi có minor release

Thay đổi bổ sung tương thích có thể cho phép đội đang chạy tiếp tục dùng hợp đồng cũ trong support window. Nên phân loại rõ:

1. **New service default:** phiên bản mặc định cho dịch vụ tạo mới.
2. **Existing service recommendation:** phiên bản được khuyến nghị để nâng.
3. **Mandatory migration:** thay đổi cần thiết để còn nhận hỗ trợ hoặc tuân thủ policy.
4. **Security urgent action:** vá, cấu hình giảm thiểu hoặc migration theo quy trình phản ứng cấp bách.

Cần tránh thay version mặc định một cách âm thầm khi dịch vụ cần khả năng tái lập. Một yêu cầu tạo service nên cho xem **resolved path/template/runtime version** và phiên bản được ghi trong record.

## 7. Service inventory: biết chính xác ai đang dùng phiên bản nào

Không thể thực hiện deprecation an toàn nếu đội nền tảng chỉ biết có bao nhiêu repo được scaffold mà không biết **dịch vụ nào đang triển khai, đang ở môi trường nào, còn dùng contract nào và ai chịu trách nhiệm**.

### 7.1. Nguồn dữ liệu và cách đồng bộ

Một inventory hữu ích kết hợp:

| Nguồn | Dữ liệu | Lưu ý |
|---|---|---|
| **Service catalog** | Service ID, owner, contact, criticality, repository, lifecycle | Nguồn đầu mối ownership, cần kiểm tra độ mới |
| **Template/scaffolder metadata** | Template ID/version khi repo được tạo | Chỉ phản ánh provenance ban đầu |
| **Repository/CI** | Pipeline contract, build tool, runtime dependency và lệnh test | Có thể bị tùy chỉnh, cần đọc trạng thái có hiệu lực |
| **Artifact registry** | Digest, build ID, source commit, provenance | Nối bản đang chạy với nguồn build |
| **Deployment system** | Service/environment, digest, runtime/controller, release record | Phản ánh bản đang chạy, quan trọng cho production |
| **Policy engine** | Baseline version, kết quả kiểm tra, exception ID | Cho biết mức tuân thủ hiện tại |
| **Platform API/capabilities** | Version của resource contract và tài nguyên được cấp | Có thể cần xác minh drift |
| **Telemetry** | Service/env/version, uptime và hiệu quả triển khai | Dữ liệu quan sát, không dùng thay source-of-truth về owner |

Inventory cần có **lastSeen/lastVerified**: thiếu dữ liệu là **unknown**, không tự coi là compliant. Nếu trường templateVersion trống vì repo cũ không được sinh qua IDP, cần ghi trạng thái **not managed/unknown** và xử lý theo quy trình chấp nhận hoặc migration.

### 7.2. Bản ghi mẫu cho một dịch vụ

~~~yaml
# Ví dụ inventory nội bộ, không phải schema chuẩn của Backstage/Kubernetes.
service:
  id: inventory-api
  owner: team-inventory
  lifecycle: production
  criticality: medium
  goldenPath:
    id: java-http-api
    createdFromTemplateVersion: "2.8"
    declaredPathVersion: "2.4"
    supportStatus: DEPRECATED
  effectiveContracts:
    platformApi: "v2"
    delivery: "v2"
    runtimeProfile: "J-2-medium"
    policyBaseline: "2027.4"
  deployment:
    environment: production
    artifactDigest: "sha256:EXAMPLE_DIGEST"
    lastVerifiedAt: "2027-11-01T09:00:00Z"
  migration:
    targetPathVersion: "3.0"
    status: PLANNED
    dueDate: "2028-01-15"
    blocker: null
  support:
    contact: "team-inventory"
    documentationRef: "/golden-paths/java-http-api/migrate-2-to-3"
~~~

Mọi giá trị là giả định. Trong sản phẩm thực, **supportStatus nên được tính từ policy lifecycle của path version** và điều kiện scope, thay vì nhập thủ công tại từng service. Trạng thái migration và owner có thể được cập nhật thông qua workflow có phân quyền.

### 7.3. Các truy vấn mà inventory phải trả lời được

- Những dịch vụ production nào sử dụng **java-http-api 2.x** sắp EOS?
- Những đội nào không có **owner hợp lệ** hoặc liên kết repo còn hoạt động?
- Dịch vụ nào đã nâng **template** nhưng vẫn dùng **runtime/pipeline cũ**?
- Có dịch vụ nào bị chặn migration vì policy, quota, dependency hoặc thiếu test không?
- Dịch vụ nào có **ngoại lệ** còn hiệu lực, ngày hết hạn và người phê duyệt?
- Bao nhiêu dịch vụ có artifact đang chạy nhưng không có provenance hoặc deployment history?
- Ai cần được thông báo về một CVE trên base image hay runtime?

Nếu inventory không thể trả lời những câu hỏi này, một thông báo deprecation toàn công ty sẽ khó chuyển thành hành động đúng người, đúng hệ thống.

## 8. Thiết kế chương trình deprecation có thể thực hiện

**Deprecation** là quá trình quản lý để người dùng rời khỏi phiên bản cũ trước ngày kết thúc hỗ trợ, không phải chỉ gắn huy hiệu “deprecated” trên portal.

### 8.1. Xác định nguyên nhân và phạm vi

Lý do deprecate có thể là:

- Runtime hoặc thư viện gốc đã hoặc sẽ hết vòng đời bảo trì.
- API/extension contract cũ không còn tương thích với nền tảng mới.
- Chính sách bảo mật mới không thể đáp ứng an toàn với kiến trúc cũ.
- Nhiều phiên bản làm tăng chi phí hỗ trợ và giảm chất lượng.
- Capability thay thế đã kiểm thử và giải quyết các nhu cầu của phiên bản cũ.

Cần phân biệt **path version ngừng hỗ trợ**, **template ngừng nhận dự án mới**, **API endpoint bị loại bỏ**, **runtime sẽ bị nâng bắt buộc** và **hạ tầng sẽ ngừng hoạt động**. Chúng có hệ quả khác nhau. Không gộp mọi tác động thành “phiên bản cũ không được dùng nữa”.

### 8.2. Lộ trình truyền thông theo mốc

Giả sử golden path **Java HTTP API 2.4** sẽ EOS vào **2028-01-15**. Lịch sau hoàn toàn **minh họa**:

| Thời điểm | Tín hiệu và hoạt động | Đầu ra mong đợi |
|---|---|---|
| 2027-09-01 | Cảnh báo trước kế hoạch: version sắp deprecated, có bản 3.0 thử nghiệm | Các team xác nhận owner/khả năng nâng |
| 2027-10-15 | Path 3.0 GA; 2.4 deprecated và không còn mặc định tạo mới | Trang version, migration guide, support matrix có ngày EOS |
| 2027-11-15 | Kiểm tra tiến độ; mở đợt hỗ trợ cho team bị chặn | Inventory có trạng thái từng dịch vụ |
| 2027-12-01 | Nhắc owner của workload production chưa nâng và người phụ trách rủi ro | Có lịch migration hoặc exception request |
| 2028-01-08 | Nhắc giai đoạn cuối; kiểm tra đường rollback và những blocker còn mở | Không có dịch vụ quan trọng bị quên |
| 2028-01-15 | EOS theo chính sách; xử lý phần tồn theo ngoại lệ/risks được phê duyệt | Báo cáo minh bạch về phạm vi còn unsupported |

Thời gian thực tế phải phù hợp **mức phức tạp của migration và các ràng buộc nghiệp vụ**, không lấy lịch mẫu làm chuẩn bắt buộc. Nếu ngày deprecation chỉ cách EOS vài ngày trong khi migration đòi sửa code, cần đánh giá lại support window hoặc cung cấp phương án chuyển đổi khác.

### 8.3. Thông báo đúng người, đúng hành động

Thông điệp cần được hiển thị tại:

- **Portal:** banner trên trang golden path và cảnh báo tại service catalog entry chịu ảnh hưởng.
- **CLI/API:** trường trạng thái vòng đời, ngày EOS và link migration, khi người dùng truy vấn hoặc tạo yêu cầu.
- **Repository/CI:** thông báo được gắn vào build hoặc PR nâng cấp khi có tích hợp.
- **Kênh làm việc nội bộ:** gửi tới team owner và kênh hỗ trợ đúng đối tượng theo quy định.
- **Báo cáo cho người quản lý rủi ro:** nhóm dịch vụ quan trọng chưa có kế hoạch trước deadline.

Mỗi thông báo cần trả lời:

1. Dịch vụ nào chịu ảnh hưởng và đang dùng thành phần nào?
2. Tại sao cần nâng và mức độ cấp thiết?
3. Hạn chót chính xác là ngày/giờ nào, sau đó thay đổi điều gì?
4. Phiên bản mục tiêu và hướng dẫn nâng ở đâu?
5. Ai là owner thực hiện và ai có thể hỗ trợ?
6. Nếu không kịp, cách báo blocker hoặc yêu cầu ngoại lệ là gì?

Tránh gửi cảnh báo lặp lại mỗi ngày cho toàn bộ người dùng bất kể họ có bị ảnh hưởng hay không. Thông báo nên dựa trên inventory, có phân nhóm độ quan trọng và theo trạng thái thực tế.

### 8.4. Hành vi portal/API sau deprecation

Khi một version deprecated, portal có thể:

- Không chọn version đó làm mặc định.
- Cho xem thông báo và vẫn cho chọn trong phạm vi được phép, nếu cần tương thích tạm thời.
- Yêu cầu lý do hoặc xác nhận khi tạo repo mới với version gần EOS.
- Sau một mốc đã công bố, chặn **tạo mới từ version cũ** dù workload hiện có vẫn chạy.
- Đặt nút/đường dẫn mở hướng dẫn nâng và trình kiểm tra tương thích.

Các hạn chế ở API phải tương thích với policy công bố. Không chỉ ẩn lựa chọn trên UI nhưng để CLI cũ gọi thành công một version đã bị cấm tạo mới.

## 9. Migration: từ repo cũ tới dịch vụ đang chạy trên phiên bản được hỗ trợ

**Migration hoàn chỉnh** không có nghĩa chỉ đổi một biến version. Mục tiêu là dịch vụ đang chạy có **contract, runtime và policy phù hợp**, test đạt, có traceability và chủ sở hữu chấp nhận kết quả.

### 9.1. Xác định phạm vi thay đổi

Trước khi nâng, tạo bảng đối chiếu:

| Hạng mục | Version hiện tại | Version mục tiêu | Rủi ro |
|---|---|---|---|
| Template structure | 2.x | 3.x | Các file user đã tùy chỉnh |
| Java/toolchain | Profile J-2 | Profile J-3 | Tương thích thư viện và bytecode |
| Pipeline | Delivery contract v2 | v3 | Quyền, cache, artifact metadata, test stages |
| Deployment | Manifest/helm profile cũ | Runtime profile mới | Health, resource, rollout, network |
| Platform API | v2 | v3 | Request/response, error model, authentication |
| Observability | Labels/SDK cũ | Contract telemetry v2 | Dashboard, alert và trace correlation |
| Security policy | Baseline trước | Baseline bắt buộc hiện tại | Secret, IAM, image policy |
| Application business | inventory-api 1.8 | Version do team quyết định | Regression và data migration |

Không phải mọi dòng đều cần đổi. Bảng dùng để xác định **delta thật**, tránh sửa cả repo chỉ vì số major của golden path thay đổi.

### 9.2. Hai kỹ thuật migration thường dùng

**Cập nhật tại chỗ (in-place):** áp thay đổi vào repo và môi trường hiện tại thông qua PR/automation. Phù hợp với thay đổi có thể review từng phần, có test và kế hoạch rollback.

**Tạo đường song song (parallel migration):** bootstrap dịch vụ hoặc môi trường đích theo contract mới rồi chuyển workload/traffic khi sẵn sàng. Hữu ích khi thay runtime/controller đáng kể, nhưng cần xử lý identity, dữ liệu, dependency, URL, tracing và chi phí chạy song song.

Có thể kết hợp cả hai: nâng CI và runtime profile tại chỗ; tạo môi trường staging mới để kiểm thử trước khi promote production.

### 9.3. Kế hoạch nâng theo từng giai đoạn

~~~mermaid
flowchart TD
    Start["Inventory xác định version sắp EOS"] --> Analyze["Kiểm tra compatibility, dependencies, blockers"]
    Analyze --> Prepare["Tạo PR/migration plan, bản sao lưu cần thiết"]
    Prepare --> Validate["Build, unit/contract/integration/policy tests"]
    Validate --> Stage["Deploy staging, smoke và regression"]
    Stage --> Decision{"Đạt DoD và có rollback plan?"}
    Decision -- "Không" --> Repair["Sửa lỗi / chia migration nhỏ hơn"]
    Repair --> Validate
    Decision -- "Có" --> Prod["Rollout production có kiểm soát"]
    Prod --> Observe["Theo dõi health, SLI và telemetry"]
    Observe --> Verify{"Đạt tiêu chí?"}
    Verify -- "Không" --> Recover["Dừng, rollback hoặc recovery theo kế hoạch"]
    Verify -- "Có" --> Update["Cập nhật inventory + conformance record"]
    Update --> Close["Hoàn tất và đóng migration"]
~~~

Trong mọi phương án, cần xác định:

- **Version mục tiêu và thay đổi bắt buộc.**
- **Test:** build, unit, contract, integration, policy, smoke và kiểm chứng nghiệp vụ.
- **Dữ liệu:** schema/format/semantic của queue, database, job state có thay đổi không?
- **Rollout:** môi trường thử, production, thời điểm, mức tác động chấp nhận được.
- **Rollback/recovery:** bản nào có thể quay về, điểm không thể đảo ngược.
- **Bằng chứng:** test report, artifact digest, deployment ID, SLI và kết quả kiểm tra.
- **Owner:** ai viết PR, ai review, ai vận hành sau migration.

### 9.4. Automation hỗ trợ nâng cấp

IDP có thể giảm công việc lặp lại bằng:

1. **Migration analyzer:** so sánh declared/effective contracts và báo các điểm không tương thích.
2. **Pull request tự động:** cập nhật pipeline, Dockerfile, manifest hoặc dependency khi có thể giữ an toàn.
3. **Compatibility validator:** kiểm tra schema, runtime version, extension, policy và điều kiện build.
4. **Preview effective configuration:** cho xem thay đổi về resource, network, identity, cost khi có dữ liệu.
5. **Test harness:** scaffold dịch vụ tham chiếu, build, deploy, smoke và telemetry check.
6. **Progress dashboard:** theo dõi tiến độ, blocker và ngày EOS theo owner.
7. **Readiness gate:** không đánh dấu migration hoàn tất nếu deployment vẫn dùng contract không phù hợp.

Công cụ hỗ trợ không tự thay thế review nghiệp vụ. Một PR nâng cấp có thể hợp lệ cú pháp nhưng thay hành vi library, serialization hoặc business workflow; đội ứng dụng phải xác minh.

### 9.5. Rollback và giới hạn của nó

Rollback image/pipeline thường dễ hơn rollback dữ liệu. Nếu migration thay schema database, message format, idempotency semantics hoặc state, cần chiến lược tương thích như **expand → migrate → contract**, version giao thức và kiểm tra dual-read/dual-write nếu phù hợp.

Không được hứa “rollback một nút là an toàn” nếu bản cũ không đọc được dữ liệu mới. Kế hoạch phải nêu rõ **điểm không thể quay lại tự động**, điều kiện dừng rollout và người quyết định recovery.

## 10. Chính sách bảo mật, ngoại lệ và những trường hợp cấp bách

Support window là cam kết dự kiến, nhưng sự cố an ninh và rủi ro hệ thống có thể yêu cầu hành động nhanh hơn lịch release thường kỳ. Cần chuẩn bị quy tắc từ đầu.

### 10.1. Sửa lỗi bảo mật khi nhiều path version cùng tồn tại

Có thể có ba lựa chọn tùy tính chất lỗ hổng:

- **Backport** bản sửa vào version cũ còn trong support window.
- **Mitigation** qua policy, cấu hình, network/permissions nếu được đánh giá đủ giảm rủi ro.
- **Mandatory upgrade** tới version mới nếu bản cũ không thể sửa an toàn.

Quyết định phụ thuộc phạm vi ảnh hưởng, khả năng khai thác, điều kiện chạy thật, mức quan trọng của dịch vụ và năng lực triển khai bản sửa. Không thể mặc định mọi CVE đều yêu cầu nâng major ngay, cũng không thể bỏ qua mọi CVE chỉ vì patch version đã gần EOS.

**Bằng chứng:** image/dependency inventory, SBOM/provenance khi phù hợp, phiên bản bị ảnh hưởng, kết quả scan/policy, danh sách service owner, mitigation và thời điểm xác minh.

### 10.2. Ngoại lệ hỗ trợ sau EOS

Một số ứng dụng chưa thể nâng đúng hạn do phụ thuộc vendor, dữ liệu hoặc thời điểm thay đổi quan trọng. Khi policy tổ chức cho phép, có thể cấp **extended/limited support exception**.

Hồ sơ phải ghi:

| Trường | Ý nghĩa |
|---|---|
| Service/environment | Phạm vi áp dụng, không dùng chung cho cả team vô thời hạn |
| Current path/contracts | Phiên bản và thành phần rủi ro |
| Business reason | Vì sao không nâng đúng hạn |
| Risk and compensating controls | Mức rủi ro và biện pháp giảm thiểu |
| Support limitation | Đội nền tảng còn giúp gì, không bảo đảm gì |
| Owner/approver | Người chịu trách nhiệm và người phê duyệt |
| Expiry/review | Ngày hết hạn và ngày đánh giá lại |
| Migration plan | Công việc, mốc hoàn tất, blocker và người thực hiện |
| Evidence | Audit, policy result, monitor và tình trạng khắc phục |

**Ngoại lệ không tự động gia hạn và không được dùng để vượt chính sách bắt buộc.** Đối với tình huống không được phép vận hành, cần đề xuất chuyển hệ thống, cách giảm ảnh hưởng hoặc ngừng tính năng bị ảnh hưởng theo quy trình quản trị rủi ro.

### 10.3. Khi nào có thể phải thay đổi lịch EOS?

Một thay đổi ngày EOS có thể cần nếu:

- Bản mục tiêu chưa đáp ứng contract đã hứa hoặc migration tool có lỗi nghiêm trọng.
- Nhiều workload production quan trọng gặp blocker chưa có phương án hợp lý.
- Đội nền tảng thay đổi timeline nâng runtime bên dưới.
- Rủi ro an ninh mới khiến giữ version cũ không còn chấp nhận được.

Mọi quyết định đổi lịch cần có **owner, phê duyệt, đánh giá rủi ro và thông báo rõ ràng**. Lùi deadline không có nghĩa mọi phiên bản được tiếp tục bảo trì ở cùng mức; có thể chuyển sang limited support và áp compensating controls.

## 11. Ví dụ xuyên suốt: nâng Java HTTP API 2.x lên 3.0

### 11.1. Bối cảnh minh họa

Giả định đội nền tảng có ba ứng dụng:

| Dịch vụ | Owner | Nền tảng hiện tại | Môi trường | Tình trạng |
|---|---|---|---|---|
| **orders-api** | team-orders | java-http-api 2.4, delivery v2 | dev/staging/production | Có test tự động đầy đủ |
| **inventory-api** | team-inventory | java-http-api 2.4, delivery v2 | dev/staging/production | Đang dùng custom integration hook v1 |
| **billing-api** | team-billing | java-http-api 2.1, runtime profile đời cũ | production | Có thay đổi database chờ phối hợp |

Path **3.0** được công bố GA ngày **2027-10-15** (giả định) với runtime/profile và delivery contract mới. 2.x bị deprecated và EOS ngày **2028-01-15**.

### 11.2. Giai đoạn 1 — Phân tích tác động

Đội nền tảng dùng inventory để tìm ba dịch vụ, xác định nhóm sở hữu và điểm khác biệt:

- **orders-api:** đa số cấu hình đúng chuẩn, có thể nâng bằng PR.
- **inventory-api:** custom test hook cần đổi từ extension contract v1 lên v2.
- **billing-api:** runtime và migration dữ liệu có rủi ro; cần kế hoạch riêng với nhóm dữ liệu và lịch release.

Không gửi cùng một hướng dẫn “đổi version trong YAML” cho cả ba dịch vụ. Mỗi dịch vụ nhận **migration report** tương ứng.

### 11.3. Giai đoạn 2 — Mở PR và xác minh

Giả định tool tạo PR:

~~~text
Migration proposal: java-http-api 2.x -> 3.0
Service: inventory-api
Source contract: path 2.4 / template 2.8 / delivery v2
Target contract: path 3.0 / template 4.0 / delivery v3

Changed files:
  - .ci/pipeline.yml
  - Dockerfile
  - deploy/base/deployment.yaml
  - catalog-info.yaml

Blocking findings:
  - custom integrationTests hook v1 must use contract v2
  - staging smoke test not yet run

Non-blocking findings:
  - dashboard annotation format will change
  - runtime CPU profile needs re-baseline after rollout

Suggested verification:
  build -> contract test -> security policy -> staging deployment
  -> workload health -> telemetry check -> production rollout

Rollback:
  Keep last verified artifact and compatible deployment config.
  Validate database and event format compatibility separately.
~~~

Đây là **mẫu báo cáo**, không phải output thực của công cụ. PR phải có reviewer phù hợp, liên kết tới tài liệu migration và giải thích hành vi thay đổi. Nếu code ứng dụng cần sửa, bot nên báo blocker thay vì tự sửa logic.

### 11.4. Giai đoạn 3 — Promote có kiểm soát

Team inventory cập nhật hook v2, chạy test và deploy staging. Sau khi smoke, contract/integration, policy và observability đạt, team triển khai production theo chiến lược và quyền đã công bố. Tại lúc kiểm chứng xong, platform ghi:

~~~json
{
  "serviceId": "inventory-api",
  "environment": "production",
  "declaredPathVersion": "3.0",
  "effectiveDeliveryContract": "v3",
  "runtimeProfile": "J-3-medium",
  "deploymentId": "dep-3201",
  "artifactDigest": "sha256:EXAMPLE_DIGEST",
  "conformanceStatus": "PASS",
  "migrationState": "COMPLETED",
  "verifiedAt": "2027-12-08T12:00:00Z"
}
~~~

Phần JSON này minh họa **bằng chứng cần có**. Chỉ đổi declaredPathVersion thành 3.0 mà chưa kiểm tra runtime/pipeline/health **không đủ** để đánh dấu COMPLETED.

### 11.5. Giai đoạn 4 — Xử lý những ứng dụng chưa kịp nâng

Giả sử billing-api vẫn bị chặn vì migration dữ liệu. Trước EOS, team-billing cần:

1. Báo blocker với bằng chứng và kế hoạch thay đổi từng bước.
2. Có đánh giá rủi ro, biện pháp giảm thiểu và owner.
3. Nếu chính sách cho phép, xin limited support exception có expiry.
4. Theo dõi trạng thái trong catalog và chương trình nâng cấp.
5. Hoàn tất migration hoặc giải thể ngoại lệ vào thời điểm được duyệt.

Không nên đánh dấu billing-api **đã nâng** chỉ để bảng thống kê về 0 dịch vụ quá hạn. Dữ liệu inventory phải phản ánh thực tế phục vụ quản trị rủi ro.

## 12. Version discovery và API trải nghiệm dành cho developer

Người dùng không cần biết từng trường hệ thống nội bộ mới có thể nhận được một thông báo dễ hiểu. Một portal tốt cho phép tra cứu:

- **Tôi đang dùng version nào?** Golden path, runtime, delivery và policy thực tế.
- **Version đó còn được hỗ trợ đến khi nào?**
- **Có phiên bản khuyến nghị nào thay thế?**
- **Điều gì thay đổi và tại sao?**
- **Tôi có thể nâng thế nào, bằng công cụ/tài liệu nào?**
- **Dịch vụ của tôi có blocker hoặc ngoại lệ gì không?**
- **Đội nào hỗ trợ tôi khi gặp lỗi?**

### 12.1. Một response API tham khảo

~~~json
{
  "pathId": "java-http-api",
  "versions": [
    {
      "version": "3.0",
      "state": "SUPPORTED",
      "releasedOn": "2027-10-15",
      "endOfSupport": null,
      "recommendedForNewServices": true,
      "supportContract": "/golden-paths/java-http-api/3.0/support"
    },
    {
      "version": "2.4",
      "state": "DEPRECATED",
      "releasedOn": "2027-01-15",
      "deprecatedOn": "2027-10-15",
      "endOfSupport": "2028-01-15",
      "recommendedForNewServices": false,
      "replacementVersion": "3.0",
      "migrationGuide": "/golden-paths/java-http-api/migrate-2-to-3"
    }
  ]
}
~~~

Đây là **API minh họa**, không phải schema có sẵn. Phản hồi cần phân quyền nếu chứa thông tin service nội bộ nhạy cảm. API phải giữ tương thích hoặc công bố thay đổi version của chính API, tránh để CLI cũ ngừng hoạt động khi đang cần hỗ trợ nâng golden path.

### 12.2. Cách thông báo status trên catalog

Một entry dịch vụ có thể hiển thị:

~~~text
Service: inventory-api
Owner: team-inventory
Golden path: java-http-api 2.4
Lifecycle: DEPRECATED
EOS: 2028-01-15
Recommended: java-http-api 3.0
Migration: IN_PROGRESS
Last conformance check: PASS on old baseline
Action: Review migration PR and complete staging verification
Support: team-platform, migration guide
~~~

Dòng “PASS on old baseline” cần được **diễn giải đúng**: nó chứng minh dịch vụ đạt tiêu chí của baseline cũ tại thời điểm kiểm tra, không có nghĩa đã đạt baseline của 3.0. Nếu trường hợp chưa thể xác minh, hiển thị **UNKNOWN** với lý do, không gán trạng thái xanh giả.

## 13. Chỉ số vận hành chương trình version và support window

Đội nền tảng cần đo cả mức an toàn của fleet và trải nghiệm nâng cấp, không chỉ số bản release.

| Chỉ số | Định nghĩa gợi ý | Cách dùng |
|---|---|---|
| **Supported coverage** | Tỷ lệ dịch vụ thuộc phạm vi hỗ trợ đang dùng hợp đồng và trạng thái phù hợp | Đo sức khỏe của hệ sinh thái |
| **Version distribution** | Số dịch vụ theo golden path ID/version/environment | Thấy phân mảnh và nguy cơ sắp EOS |
| **EOS exposure** | Số service production còn trên version EOS/near EOS, theo mức quan trọng | Ưu tiên khắc phục rủi ro |
| **Migration lead time** | Từ lúc PR/kế hoạch sẵn sàng đến khi deployment mục tiêu được xác minh | Cải thiện công cụ nâng |
| **Migration success rate** | Số migration đạt conformance và health / tổng migration hợp lệ đã chạy | Đánh giá chất lượng đường nâng |
| **Rollback / incident rate** | Tỷ lệ migration gây lỗi hoặc phải rollback | Phát hiện tương thích yếu |
| **Blocker aging** | Thời gian blocker còn mở, theo nguyên nhân | Ưu tiên sửa tool/docs/contract |
| **Exception aging** | Ngoại lệ quá hạn review hoặc còn hoạt động lâu | Giảm nợ hỗ trợ không kiểm soát |
| **Time to notify affected owners** | Thời gian từ quyết định/vấn đề tới lúc owner nhận thông báo đúng | Kiểm tra năng lực inventory và truyền thông |
| **Template/docs test freshness** | Tỷ lệ version hỗ trợ còn pass test scaffold-to-deploy | Phát hiện cam kết bị trôi |
| **Developer effort/satisfaction** | Thời gian thao tác, ticket và phản hồi về migration | Đo tác động như một sản phẩm nội bộ |

### 13.1. Chọn mẫu số đúng

Nếu đo supported coverage, phải nói rõ **phạm vi được hỗ trợ** và các dịch vụ đang hoạt động. Không tính dịch vụ đã decommission vào mẫu số như thể còn phải nâng, nhưng cũng không loại bỏ những service khó để KPI đẹp hơn. Tách môi trường, độ quan trọng và từng path để tránh so sánh các workload không tương đồng.

### 13.2. Dùng tín hiệu để cải tiến sản phẩm

- Nhiều migration fail ở cùng một hook → bổ sung adapter/guide/test hỗ trợ hook.
- Phần lớn đội chờ reviewer dù PR đã pass → cải thiện workflow và quyền tự phục vụ.
- Nhiều dịch vụ đã đổi template nhưng runtime vẫn cũ → inventory cần kiểm tra effective configuration, công cụ nâng chưa toàn diện.
- Các đội gặp khó xác nhận trạng thái nâng → cải thiện trang catalog và readiness report.
- Mức sử dụng version preview tăng nhanh nhưng support tickets nhiều → chậm GA, tăng test hoặc thu hẹp phạm vi công bố.

**Mục tiêu không phải thay version càng nhiều càng tốt.** Mục tiêu là các dịch vụ có thể cập nhật an toàn và duy trì trong phạm vi hỗ trợ với ít công việc thủ công nhất có thể.

## 14. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Hướng xử lý |
|---|---|---|
| Dùng một version number cho mọi thành phần | Không biết template/API/runtime nào gây lỗi | Theo dõi phiên bản từng hợp đồng và path release mapping |
| Coi template mới là đã nâng toàn fleet | Dịch vụ cũ giữ pipeline/image/policy chưa sửa | Inventory và migration conformance thực tế |
| Gắn nhãn deprecated nhưng không ghi ngày EOS | Developer không lập được kế hoạch | Công bố timeline, loại hỗ trợ và hậu quả rõ |
| Coi EOS đồng nghĩa tự xóa workload | Có nguy cơ gián đoạn không được chuẩn bị | Tách support lifecycle khỏi resource lifecycle |
| Chỉ gửi email cho toàn công ty | Owner bị ảnh hưởng có thể không thấy | Nhắm theo catalog và hiển thị trong portal/CI |
| Đổi default âm thầm | Tạo dịch vụ mới không tái lập được | Pin/resolved version, release note và kiểm tra |
| Buộc major upgrade trong mọi trường hợp | Chi phí và rủi ro tăng không cần thiết | Phân loại patch/minor/major theo contract thật |
| Không kiểm thử upgrade path từ bản cũ | Migration fail dù bản mới scaffold tốt | Test đường nâng và rollback |
| Hứa rollback mọi thay đổi dữ liệu | Recovery không thực hiện được | Kế hoạch tương thích dữ liệu và điểm không thể đảo |
| Không có owner của dịch vụ cũ | Không ai nhận thông báo nâng | Catalog ownership và escalation |
| Ngoại lệ EOS không có expiry | Phiên bản hết hỗ trợ tồn tại lâu dài | Review date, risk owner, plan và audit |
| Chỉ đánh dấu “pass” theo manifest mong muốn | Không thấy runtime/pipeline thực tế khác | Đo declared và effective contract |
| Không xét thời gian vòng đời runtime bên ngoài | Support window của path dài hơn thành phần phụ thuộc | Điều phối lịch phụ thuộc và đường thay thế |
| Đếm số PR migration thay vì deploy healthy | Tưởng nâng xong khi production chưa đổi | DoD dựa trên deployment, health, conformance |

## 15. Checklist khi phát hành và kết thúc hỗ trợ golden path

### Khi tạo hoặc nâng một path version

- [ ] Có path ID, version và owner chịu trách nhiệm.
- [ ] Công bố rõ public contract và quy tắc đánh dấu thay đổi tương thích/phá vỡ.
- [ ] Ghi mapping template, API, runtime, delivery, capability và policy baseline.
- [ ] Ma trận supported/preview/conditional được kiểm thử theo môi trường.
- [ ] Template scaffold được repo chạy được, có owner, CI, deploy, telemetry và docs.
- [ ] Test đường thành công, policy âm tính, hành vi lỗi và rollback quan trọng.
- [ ] Có changelog, support contract, kênh hỗ trợ và tài liệu phiên bản.
- [ ] Có cách truy vấn resolved version từ portal/API và ghi vào inventory.
- [ ] Có kế hoạch nâng và đánh giá tác động nếu thay đổi breaking.
- [ ] Release gate xác nhận readiness trước khi đặt version làm mặc định.

### Trước deprecation và EOS

- [ ] Có lý do, phạm vi tác động, trạng thái hỗ trợ và mốc thời gian cụ thể.
- [ ] Có phiên bản/thay thế được hỗ trợ hoặc phương án xử lý rủi ro được chấp thuận.
- [ ] Inventory xác định các service và owner đang dùng phiên bản cũ.
- [ ] Có migration guide, test/validator/PR hỗ trợ nâng và phương án khôi phục.
- [ ] Có thông báo đúng owner, định kỳ theo mức rủi ro và tiến độ.
- [ ] Portal, CLI, API và catalog hiển thị lifecycle/EOS/replacement nhất quán.
- [ ] Ngoại lệ có owner, điều kiện, expiry và khả năng theo dõi.
- [ ] Có review đối với ứng dụng production, dữ liệu và dependencies rủi ro cao.
- [ ] Test migration từ version cũ đại diện đến mục tiêu được chạy và có báo cáo.
- [ ] Có tiêu chí để ngừng tạo mới hoặc retire contract mà không gây bất ngờ.

### Xác nhận một ứng dụng đã nâng thành công

- [ ] Dịch vụ khai báo đúng path version mục tiêu và owner hợp lệ.
- [ ] Pipeline/runtime/policy được kiểm tra theo **effective configuration**.
- [ ] Artifact được build và deploy có provenance/digest/commit đầy đủ.
- [ ] Unit/contract/integration/policy/smoke test phù hợp đều đạt.
- [ ] Deployment production được kiểm tra health và telemetry, nếu có production.
- [ ] Đã đánh giá tương thích dữ liệu và rollback/recovery.
- [ ] Catalog/inventory ghi lại migration state và thời điểm xác minh.
- [ ] Những quyền/resource/CI hook cũ không còn cần đã được dọn có kiểm soát.
- [ ] Runbook và tài liệu team phản ánh runtime, công cụ và link hiện tại.

## 16. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — Xây chính sách vòng đời

IDP giả định có ba golden path:

- **Java HTTP API:** nhiều dịch vụ production, runtime có chu kỳ nâng tương đối dài.
- **Queue worker:** ít dịch vụ hơn nhưng phụ thuộc queue adapter và message format.
- **Experimental AI inference:** workload thử nghiệm, API và runtime thay đổi nhanh.

Hãy lập **support policy riêng** cho từng path: vòng đời preview/GA/deprecation/EOS, mức hỗ trợ theo trạng thái, cách phát hiện owner chịu ảnh hưởng, yêu cầu migration, số phiên bản đồng thời cần bảo trì và cách xử lý bảo mật. Giải thích tại sao không áp một support window duy nhất cho mọi path.

### Bài tập B — Migration có rủi ro dữ liệu

Một golden path **queue-worker 1.x** sẽ EOS sau vài tháng. Version 2.x thay đổi cách ghi checkpoint và định dạng sự kiện. Một dịch vụ xử lý thanh toán đang dùng 1.x có các yêu cầu tránh xử lý trùng.

Hãy trình bày:

1. Cần kiểm tra compatibility contract nào giữa 1.x và 2.x?
2. Bộ test nào xác minh message ordering, retry, idempotency và checkpoint?
3. Cách triển khai song song hoặc chuyển consumer có thể giảm rủi ro ra sao?
4. Điểm nào khiến rollback code không đủ để khôi phục dữ liệu?
5. Thông báo owner và báo cáo bằng chứng migration nên có những trường gì?
6. Nếu không kịp EOS, hồ sơ ngoại lệ cần chứa điều gì và ai phải chấp thuận?

### Bài tập C — Thiết kế inventory và API

Viết một bản ghi giả cho dịch vụ **notification-api** được scaffold từ template 1.3, đang dùng path 2.2, runtime profile hiện tại, pipeline v2, có một ngoại lệ được cấp thời hạn. Sau đó đề xuất:

- Truy vấn tìm các dịch vụ có EOS trong 90 ngày tiếp theo.
- Phương án xác minh **current path version** từ deployment/pipeline thay vì chỉ tin vào catalog.
- Response API đưa version, state, EOS, replacement và migration guide.
- Điều kiện đánh dấu migration COMPLETED.
- Dashboard hiển thị blocker và người sở hữu.

### Câu hỏi tự kiểm tra

1. Vì sao version của golden path và version của template cần được quản lý riêng?
2. Sự khác biệt giữa createdFromTemplateVersion và effectiveRuntimeVersion là gì?
3. Tại sao “deprecated” không tự động đồng nghĩa “hết hỗ trợ” hoặc “tắt workload”?
4. Những điều khoản nào thuộc support contract của một path version?
5. Khi một thành phần dependency ngừng hỗ trợ trước path, đội nền tảng nên đánh giá gì?
6. Vì sao migration chỉ đổi declaredPathVersion là chưa đạt DoD?
7. Khi nào có thể backport bản sửa bảo mật thay vì buộc tất cả nâng major?
8. Cần những metadata nào để tìm các dịch vụ production sắp EOS?
9. Ngoại lệ sau EOS phải có điều kiện gì để tránh biến thành hỗ trợ vô thời hạn?
10. Chỉ số nào giúp nhận biết migration tool hữu ích nhưng vẫn gây lỗi ở runtime?

**Tiêu chí hoàn thành bài tập:** chính sách và bản thiết kế phải chỉ ra **version và trạng thái**, **ai bị ảnh hưởng**, **ngày hỗ trợ kết thúc**, **đường nâng có bằng chứng**, **cam kết xử lý lỗi**, và **cách kiểm soát rủi ro nếu không kịp nâng**.

## Kết luận

Quản lý phiên bản của từng golden path là quản lý **lời hứa dài hạn của Internal Developer Platform như một sản phẩm nội bộ**. Không chỉ version template, đội nền tảng phải công bố tổ hợp API, runtime, capability, CI/CD, guardrails và observability được hỗ trợ, kèm trạng thái vòng đời và support window cụ thể.

Nhờ service catalog và inventory có dữ liệu thực, chính sách deprecation có thông báo đúng người, migration có kiểm chứng và ngoại lệ có thời hạn, các đội sản phẩm có thể tiếp tục tự phục vụ mà không bị mắc kẹt ở nền tảng cũ. Vòng đời tốt giúp đội nền tảng cải tiến thường xuyên, đồng thời giữ cho những dịch vụ đã tạo ra có **đường nâng an toàn, trách nhiệm rõ và khả năng vận hành lâu dài**.



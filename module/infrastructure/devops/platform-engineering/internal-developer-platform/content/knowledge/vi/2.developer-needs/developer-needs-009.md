# Đặt tiêu chí thành công cho từng hành trình tự phục vụ

## 1. Vì sao mỗi hành trình self-service cần một định nghĩa thành công riêng?

**Internal Developer Platform (IDP)** trong phạm vi **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** là một **sản phẩm nội bộ**: giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai bằng các lộ trình chuẩn (*golden paths*), đồng thời cung cấp service catalog, software template, self-service API, chính sách bảo vệ và cách quan sát chất lượng trải nghiệm nhà phát triển.

Một lỗi rất dễ mắc khi xây IDP là đánh đồng **tính năng đã chạy** với **công việc của người dùng đã hoàn tất**. Chẳng hạn:

- Portal hiển thị “Success” khi repository mới được tạo, nhưng service chưa deploy được.
- API trả HTTP **202 Accepted** cho yêu cầu database, nhưng chưa cấp phát xong hoặc ứng dụng không kết nối được.
- Pipeline kết thúc ở trạng thái xanh, nhưng phiên bản mới chưa vượt kiểm tra sức khỏe sau triển khai.
- Catalog tìm thấy một service, nhưng owner đã chuyển đội hoặc runbook không còn phù hợp.
- Workflow “onboard” một ứng dụng đang chạy đã import metadata, nhưng báo cáo lại hiểu nhầm là dịch vụ đã migration hoàn toàn.

Các tín hiệu trên hữu ích để đo **một bước** nhưng chưa đủ để kết luận người dùng được phục vụ tốt. Một hành trình tự phục vụ phải có **đích đến có thể kiểm chứng**, điều kiện an toàn và ranh giới xử lý khi lỗi.

> **Tiêu chí thành công của self-service** là tập điều kiện quan sát được, được những bên có trách nhiệm thống nhất, cho biết một nhóm người dùng đã **hoàn thành công việc cần làm** với mức tự chủ, chất lượng và rủi ro chấp nhận được.

Không có một tiêu chí “thành công” chung áp cho mọi hành trình. **Tạo service**, **cấp database**, **triển khai**, **tìm owner**, **điều tra lỗi** và **tiếp nhận ứng dụng hiện hữu** khác nhau về kết quả, điều kiện đầu vào, rủi ro và người xác minh.

Sau bài này, người học có thể:

1. Xác định ranh giới và đích đến của một hành trình từ góc nhìn Jobs-to-be-Done.
2. Phân biệt **technical success**, **task success**, **self-service success** và **outcome sản phẩm**.
3. Viết acceptance criteria kiểm thử được cho từng hành trình và các trạng thái bất thường.
4. Chọn chỉ số lead time, completion, nỗ lực, độ tin cậy và guardrail có định nghĩa đo chính xác.
5. Thiết kế event telemetry nối các bước xuyên portal, CLI, API, CI/CD và nền tảng hạ tầng.
6. Đặt mục tiêu thực tế từ baseline, pilot và mức rủi ro thay vì dùng con số tùy tiện.
7. Dùng kết quả để quyết định mở rộng, sửa hoặc dừng một golden path.

## 2. Bốn cấp độ “thành công” cần tách biệt

### 2.1. Thành công của thao tác kỹ thuật

Một hệ thống trả kết quả đúng hợp đồng kỹ thuật của **bước nó sở hữu**: tạo repo, nhận yêu cầu, chạy job, tạo tài nguyên hoặc trả dữ liệu catalog. Cần đo vì đây là cơ sở chẩn đoán, nhưng không tự chứng minh toàn bộ công việc đã xong.

Ví dụ **repository_created** chỉ có nghĩa repository đã tồn tại. Nó không nói ứng dụng có chạy, có được cấp quyền deploy và có đạt chuẩn vận hành hay không.

### 2.2. Thành công của công việc đầu cuối

Người dùng đạt **kết quả mà họ bắt đầu hành trình để có**, đã được xác minh bằng điều kiện rõ ràng. Ví dụ: HTTP API được triển khai trên staging, endpoint hoạt động, các kiểm tra cần thiết đạt và service có owner/telemetry. Đây thường là **primary outcome** của một hành trình.

### 2.3. Thành công về tính tự phục vụ

Người dùng hoàn tất công việc **không cần sự can thiệp thủ công bên ngoài quy trình self-service đã công bố**. Cần định nghĩa sự khác biệt giữa:

- Người dùng tự đọc hướng dẫn và sửa lỗi có thể xử lý: vẫn có thể coi là self-service.
- Hệ thống tự kiểm tra quota và policy, thực hiện phê duyệt tự động đã định nghĩa: vẫn có thể là self-service.
- Người dùng phải nhắn riêng cho một platform engineer để sửa backend: **không** phải hoàn tất độc lập.
- Yêu cầu thuộc ngoại lệ phải qua phê duyệt có chủ đích: có thể là **thành công của hành trình ngoại lệ**, nhưng không tính chung vào mẫu số hành trình tự phục vụ tiêu chuẩn nếu ngay từ đầu đã không đủ điều kiện.
- Một tác vụ thông thường phải nhờ người duyệt chỉ vì workflow chưa tự động hóa: phản ánh giới hạn self-service, không nên che bằng nhãn “approved”.

**Self-service không có nghĩa không bao giờ có con người.** Nó nghĩa là người đủ điều kiện biết cách hoàn thành các bước đã được sản phẩm hứa hỗ trợ mà không cần phụ thuộc vào thao tác thủ công không được dự báo.

### 2.4. Thành công ở cấp sản phẩm nền tảng

Một golden path có thể phục vụ tốt những người dùng thử đầu tiên nhưng không đem lại giá trị đáng kể khi mở rộng nếu:

- Chỉ một nhóm nhỏ có thể tiếp cận được.
- Chi phí hỗ trợ/on-call của platform tăng nhanh.
- Khả năng duy trì template, version và API không có owner.
- Policy bị bỏ qua để đổi lấy tốc độ.
- Người dùng quay về script riêng vì workflow thiếu các nhánh hợp lệ.

Ở cấp sản phẩm, cần kết hợp **giá trị đầu cuối, độ phủ nhóm đủ điều kiện, chi phí vòng đời, độ tin cậy và tính an toàn**. Không chỉ báo “đã phát hành 10 template” hoặc “portal có 1.000 lượt mở”.

### 2.5. Minh họa bốn cấp độ

| Công việc | Technical success | Task success | Self-service success | Product success |
| --- | --- | --- | --- | --- |
| Tạo HTTP API | Repository và pipeline được tạo | Service deploy, endpoint được xác minh, có owner/telemetry | Developer hoàn tất không phải nhờ xử lý thủ công ngoài luồng | Nhiều đội đủ điều kiện đạt kết quả ổn định, giảm hỗ trợ, guardrail đạt |
| Cấp PostgreSQL staging | Request được nhận, tài nguyên provisioned | Workload kết nối thành công bằng quyền hợp lệ | Developer không phải chờ cấp phát thủ công không cần thiết | Giảm lead time/ticket mà không tăng sai quyền hoặc tài nguyên mồ côi |
| Deploy ứng dụng | Job thực thi thành công | Phiên bản mục tiêu phục vụ theo health/rollout checks | Chủ dịch vụ tự triển khai trong quyền và policy | Deploy tin cậy hơn, ít rework, không chuyển gánh nặng sang SRE |
| Tìm owner | Truy vấn catalog có kết quả | Tìm được owner đúng và đường liên lạc/runbook phù hợp | Tìm độc lập, không cần hỏi chat nhiều nhóm | Metadata đáng tin, phát hiện nhanh và có quy trình cập nhật |

## 3. Mẫu xác định một hành trình có thể đo được

Trước khi viết mục tiêu KPI, xác định **hành trình**, tức một công việc trong bối cảnh đủ cụ thể.

### 3.1. Bảy thành phần cần mô tả

1. **Người dùng và hoàn cảnh (cohort):** developer mới hay quen, role, loại workload, staging/production, quyền và mức rủi ro.
2. **Kích hoạt/JTBD:** lúc nào nhu cầu phát sinh và người dùng đang cố đạt tiến bộ gì.
3. **Điểm bắt đầu:** sự kiện nào đánh dấu người dùng thực sự bắt đầu một công việc hợp lệ.
4. **Điều kiện đủ (eligibility):** loại service, profile, quota, permission và policy nào nằm trong cam kết self-service.
5. **Điểm kết thúc:** kết quả sử dụng được phải được xác minh bằng tín hiệu nào, bởi hệ thống hoặc người có thẩm quyền nào.
6. **Nhánh lỗi và ngoại lệ:** khi bị từ chối, chờ, retry, hủy hoặc không đủ điều kiện thì trạng thái cuối được xử lý thế nào.
7. **Guardrail và trách nhiệm:** điều kiện bảo mật, audit, độ tin cậy, hỗ trợ và vận hành phải duy trì.

Viết tốt các thành phần này giúp tránh trường hợp **UI đẹp nhưng không tạo kết quả**, hoặc **metric tăng chỉ vì đổi cách phát event**.

### 3.2. Mẫu bản mô tả hành trình

~~~yaml
journey_id: create-http-api-staging
user_segment: "Developer của đội có quyền tạo HTTP API"
trigger: "Bắt đầu một service mới chưa có production consumer"
desired_job: >
  Có một HTTP API triển khai được trên staging,
  đạt chuẩn test, policy và khả năng quan sát.
eligible_scope:
  workload_types: ["http-api"]
  environments: ["staging"]
  template_profiles: ["http-api-standard"]
start_condition: "Developer khởi động job tạo service hợp lệ"
completion_conditions:
  - "Repository và pipeline gắn với service ID, owner đúng"
  - "Các kiểm tra build, test và policy đạt"
  - "Phiên bản mục tiêu deploy staging và qua xác minh endpoint"
  - "Có liên kết log, metrics và đường hỗ trợ"
self_service_rule: >
  Không cần một người khác thao tác thủ công ngoài quy trình
  đã công bố cho nhóm đủ điều kiện.
failure_and_exit:
  - "Lỗi trả reason_code và hướng sửa"
  - "Case bị hủy hoặc chuyển ngoại lệ được ghi riêng"
guardrails:
  - "Không cấp quyền ngoài policy"
  - "Không để service thiếu owner hoặc dấu vết triển khai"
measurement_window: "Định nghĩa riêng trước pilot"
~~~

Đây là **mẫu phân tích học thuật**, không phải schema YAML chính thức của IDP. Khi đưa vào hệ thống thật, phải thống nhất kiểu dữ liệu, version, danh tính owner và định nghĩa từng event.

### 3.3. Phân biệt trường hợp đủ điều kiện và ngoại lệ

Ví dụ một API staging có thể đủ điều kiện golden path nếu runtime được hỗ trợ, nhu cầu tài nguyên nằm trong quota và nhóm có quyền. Một hệ thống production phải phục hồi dữ liệu nhiều vùng với điều kiện đặc thù **không tự động thuộc cùng hành trình**.

Không nên:

- Xem ngoại lệ chưa được hỗ trợ là “thất bại” của đường chuẩn nếu nó không thuộc scope được cam kết.
- Loại bỏ lỗi của những case **đã đủ điều kiện** rồi mới phát hiện workflow thiếu khả năng thực hiện.
- Thay đổi định nghĩa eligibility sau khi nhìn kết quả để làm tỷ lệ thành công đẹp hơn.
- Gộp tất cả các kênh portal, CLI, API vào một mẫu số khi chưa đảm bảo chúng đo cùng một job.

Nên công bố rõ **mẫu số, lý do loại trừ và tỷ lệ trường hợp ngoài phạm vi**; nhu cầu nằm ngoài scope là đầu vào quan trọng cho roadmap.

## 4. Biến tiêu chí thành công thành điều kiện nghiệm thu kiểm thử được

Một tiêu chí như “tạo service nhanh, đơn giản, an toàn” là định hướng tốt nhưng chưa thể nghiệm thu. Cần chuyển thành những điều **có thể quan sát hoặc kiểm tra** khi thực hiện hành trình.

### 4.1. Dùng Given–When–Then cho điều kiện chức năng

Ví dụ yêu cầu tạo HTTP API trên staging:

~~~gherkin
Feature: Create supported HTTP API on staging

Scenario: Eligible developer creates a usable service
  Given a developer is authorized for the target team
    And the requested workload and profile are supported
    And the team's quota permits the request
  When the developer submits a valid service creation request
  Then the platform records a unique job and service identity
    And the repository and pipeline are linked to the verified owner
    And required build, test, and policy checks pass
    And the target version is deployed and endpoint verification passes
    And the resulting service has usable logs and metrics links
    And the user can find the completed outcome and support guidance

Scenario: A request violates the policy
  Given the requested configuration is not permitted
  When the developer submits the request
  Then the platform must not provision the forbidden resource
    And the response identifies an authorized remediation path
    And the decision is auditable without exposing secrets
~~~

Đây là **kịch bản minh họa**, không phải test đã chạy. Trong triển khai thật cần thay các phát biểu bằng assertion cụ thể đối với API, CI/CD, service catalog, IAM và observability.

### 4.2. Kết hợp bốn nhóm tiêu chí

| Nhóm tiêu chí | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Kết quả chức năng** | Đầu ra có dùng được không? | Database kết nối thành công bằng workload identity hợp lệ |
| **Trải nghiệm và mức tự chủ** | Người dùng có thể tự đạt kết quả và hiểu trạng thái? | Không cần nhắn riêng cho platform; lỗi có hướng khắc phục |
| **Hiệu năng và độ tin cậy** | Công việc mất bao lâu, thường lỗi ở đâu? | Đo P50/P90 lead time, completion, retry trên cohort được xác định |
| **Guardrail** | Có giữ ràng buộc bắt buộc? | Không vượt quota, không cấp quyền quá mức, owner và audit đầy đủ |

Đừng dùng chỉ một chỉ số tốc độ để nghiệm thu. Một API cấp database nhanh nhưng sai quyền, không có backup hoặc tạo tài nguyên mồ côi **không đạt mục tiêu** của nền tảng.

### 4.3. Tiêu chí hoàn tất khác với tiêu chí chẩn đoán

Trong một workflow, có thể cần nhiều mốc:

~~~mermaid
flowchart TD
    A[Job bắt đầu hợp lệ] --> B[Input và quyền được kiểm tra]
    B --> C[Request được nhận / queue]
    C --> D[Thực thi bước kỹ thuật]
    D --> E[Đầu ra kỹ thuật đã tồn tại]
    E --> F[Xác minh tính dùng được và guardrail]
    F --> G[Job hoàn tất theo JTBD]
    B --> X[Không đủ điều kiện / bị từ chối có lý do]
    C --> Y[Chờ có owner và trạng thái]
    D --> Z[Lỗi có hướng sửa / retry / rollback]
    Z --> D
    F --> Z
~~~

Mốc B–E là **sự kiện chẩn đoán**. Mốc G mới là **task completion**. Các nhánh X/Y/Z là trạng thái cần giữ để biết cơ hội cải tiến, không được lặng lẽ bỏ khỏi số liệu.

## 5. Đặt thành công riêng cho hành trình tạo dịch vụ mới

### 5.1. Phạm vi

**Người dùng:** developer được quyền tạo một loại service trong tập workload được hỗ trợ. **Kích hoạt:** đội cần service mới. **Đầu ra:** service đã deploy và dùng được trong môi trường mục tiêu, không chỉ sinh mã nguồn.

### 5.2. Ma trận tiêu chí

| Thành phần | Điều kiện nghiệm thu | Ai/hệ thống có thể xác minh |
| --- | --- | --- |
| Đúng lộ trình | Người dùng biết template phù hợp với workload, version còn hỗ trợ | Người dùng qua usability test, template metadata |
| Identity và ownership | Service ID không trùng; owner được xác minh và gắn vào catalog | Catalog/identity service |
| Repository | Repo được tạo với code và cấu hình của template được bảo trì | SCM và workflow status |
| CI | Build/test/quality checks theo chuẩn được thực thi | CI/CD run với correlation ID |
| Policy | Các cấu hình/quyền/quota hợp lệ, không bypass kiểm tra | Policy engine và audit |
| Triển khai | Phiên bản mục tiêu deploy vào môi trường yêu cầu, health checks đạt | Deployment control plane và runtime |
| Khả năng quan sát | Có log, metrics, tracing hoặc liên kết đủ yêu cầu của workload | Telemetry và service catalog |
| Hướng vận hành | Có owner, runbook/đường hỗ trợ, hướng xử lý lỗi thường gặp | Owner và service catalog |
| Hoàn tất | Người dùng xác nhận biết endpoint và trạng thái sử dụng được; điều kiện hệ thống đạt | Verification event và kiểm tra tác vụ |

### 5.3. Không đánh đồng tạo repo với hoàn tất

Ví dụ 50 case bắt đầu, 48 tạo được repository, 43 chạy CI thành công, 40 deploy staging và 38 đủ owner/telemetry theo tiêu chí hoàn tất. Đây là **số liệu giả định**:

- Repository creation rate = **48/50 = 96%**.
- End-to-end verified completion = **38/50 = 76%**, nếu cả 50 case đều hợp lệ và đã đến hạn đánh giá.

Chỉ báo 96% sẽ che phần ma sát sau khi tạo repo. Đồng thời, cần phân loại 12 case chưa hoàn tất thành **lỗi, hủy/bỏ dở, chuyển ngoại lệ hoặc đang mở**, chứ không tự coi tất cả là lỗi pipeline.

### 5.4. Những trường hợp phải có tiêu chí riêng

- **Chọn template sai:** đường sửa, không tạo resource trùng hoặc không có owner.
- **Không đủ quyền:** từ chối có giải thích, cách xin quyền hợp lệ, không lộ thông tin nhạy cảm.
- **Pipeline thất bại:** lỗi có ngữ cảnh và khả năng thử lại; không tự cấp thêm quyền để “cho xanh”.
- **Tạo một phần rồi lỗi:** inventory/cleanup hoặc reconciliation để không bỏ lại resource mồ côi.
- **Workload ngoài chuẩn:** chuyển đường ngoại lệ minh bạch, không ghi sai là thành công của golden path.
- **Người dùng cần CLI/API:** cùng chính sách và định nghĩa completion với portal, không tính riêng chỉ vì khác giao diện.

**Chỉ số chính:** time to first verified deploy, task completion, self-service completion. **Chỉ số phụ:** first-pass success, retry, handoff, ticket trên mỗi case. **Guardrail:** owner, policy, quota, vulnerability checks và tài nguyên tạo dở.

## 6. Đặt thành công cho hành trình cấp tài nguyên tự phục vụ

### 6.1. Từ “đã cấp phát” đến “ứng dụng sử dụng được”

Ví dụ một developer muốn PostgreSQL cho HTTP API staging. Công việc thực sự không kết thúc khi database service báo **provisioned**, mà khi **workload có quyền và kết nối được**, tài nguyên đúng profile/owner, có chính sách an toàn và đường hỗ trợ vận hành.

Các bước thường gồm:

1. Chọn service đã có identity, môi trường và profile đủ điều kiện.
2. Kiểm tra quota, dữ liệu, quyền tạo và giới hạn policy.
3. Nhận mã yêu cầu cùng trạng thái theo dõi.
4. Provision và cấu hình kết nối/secret reference qua cơ chế đã được phê duyệt.
5. Xác minh khả năng dùng được từ môi trường thích hợp.
6. Liên kết tài nguyên với owner và service trong catalog/inventory.
7. Trả kết quả rõ ràng, hướng dẫn vận hành và thu hồi khi không dùng nữa.

### 6.2. Tiêu chí nghiệm thu theo từng nhánh

| Loại kết quả | Tiêu chí chính xác | Cách quan sát |
| --- | --- | --- |
| **Thành công** | Database tồn tại đúng profile; workload đủ quyền thực hiện kết nối thử; catalog ghi owner, environment, lifecycle | Provisioning state + kiểm thử kết nối không lộ secret |
| **Chờ có lý do** | Người dùng thấy trạng thái, owner, nguyên nhân và bước tiếp theo | Workflow event/ticket có timestamp |
| **Từ chối hợp lệ** | Yêu cầu ngoài quota/policy không được cấp; nhận giải thích và đường sửa/ngoại lệ | Policy decision + audit |
| **Lỗi có thể thử lại** | Biết mã lỗi, request vẫn tra được, retry không tạo trùng tài nguyên | Correlation ID, idempotency key, inventory |
| **Lỗi một phần** | Hệ thống có reconciliation/cleanup; không để lại quyền/tài nguyên mồ côi ngoài kiểm soát | Resource inventory, cleanup state |
| **Thu hồi** | Tài nguyên bị ngừng an toàn sau kiểm tra điều kiện lưu giữ/quyền và owner | Lifecycle/audit record |

Một yêu cầu bị từ chối **đúng policy** là **thành công của bộ kiểm soát**, nhưng **không** phải task completion theo mục tiêu “có database dùng được”. Cần báo riêng policy outcome với task outcome; tránh nâng tỷ lệ hoàn tất bằng cách tính mọi từ chối là “xử lý thành công”.

### 6.3. Vì sao trạng thái HTTP không phải tiêu chí hoàn tất?

Ví dụ API bất đồng bộ:

~~~http
POST /platform/v1/resources/databases
Content-Type: application/json
Idempotency-Key: db-orders-staging-001

{
  "service_id": "orders-api",
  "environment": "staging",
  "profile": "small-standard"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-9812",
  "state": "accepted",
  "status_url": "/platform/v1/requests/req-9812"
}
~~~

Ví dụ này chỉ minh họa hợp đồng, **không phải API hiện hữu**. HTTP 202 có nghĩa yêu cầu được chấp nhận xử lý; không bảo đảm tài nguyên đã sẵn sàng. Worker provisioning có thể mất thời gian, phải chờ capacity, gặp lỗi, hoặc tạo xong nhưng chưa cấu hình quyền.

Nên phân biệt **accepted → validating → provisioning → verifying → usable**, cùng các nhánh **blocked, denied, failed, cancelled và cleaning_up**. Sự kiện **usable** chỉ được phát sau kiểm thử đầu cuối phù hợp, chứ không do người dùng bấm Refresh.

### 6.4. Metric cần quan sát

- **Request-to-usable lead time:** từ yêu cầu hợp lệ bắt đầu tới kiểm chứng ứng dụng dùng được; báo P50/P90 và số case đang mở.
- **Eligible self-service completion:** tỷ lệ yêu cầu trong scope tự hoàn tất không cần người thực thi thủ công.
- **First-pass connection success:** phần công việc kết nối được mà không cần sửa lại yêu cầu/quyền ngoài bước bình thường.
- **Handoff/wait time:** thời gian chờ quyết định, capacity hoặc thông tin; tách theo lý do.
- **Retry/reconcile/cleanup rate:** phát hiện tài nguyên tạo trùng hoặc lỗi giữa chừng.
- **Guardrail:** cấp sai quyền, vượt quota, secret exposure, thiếu owner, missing backup policy và orphan resources.

Nếu chỉ đo thời gian provision backend mà bỏ thời gian người dùng xin quyền và cấu hình kết nối, có thể **tối ưu nhầm một đoạn**, trong khi trải nghiệm đầu cuối không khá hơn.

## 7. Đặt thành công cho hành trình triển khai phiên bản mới

### 7.1. Định nghĩa “đã deploy”

Developer muốn **một phiên bản mục tiêu chạy đúng trong môi trường chỉ định**. Khi pipeline chạy xanh, service vẫn có thể chưa nhận traffic, chưa qua readiness check hoặc đang trong quá trình canary. Do đó cần tách:

- **Build success:** artifact hợp lệ.
- **Deployment operation success:** hệ thống orchestrator chấp nhận/apply thay đổi.
- **Rollout verification success:** phiên bản mục tiêu có mặt, health/readiness và tín hiệu theo dõi đáp ứng ngưỡng được định nghĩa.
- **Task success:** thay đổi được triển khai và xác minh theo tiêu chí ứng dụng, người dùng biết trạng thái/đường hỗ trợ.
- **Release outcome:** nếu xét sản phẩm sau triển khai, cần theo dõi regression và tác động người dùng trong cửa sổ thích hợp.

Không phải mọi deploy đều có thể xác minh đầy đủ correctness nghiệp vụ bằng một health endpoint. Cần **tập kiểm tra phù hợp với workload** như smoke/contract tests, metric vận hành, version marker và quy trình hậu kiểm. Tránh coi một health check HTTP 200 là chứng nhận không thể có lỗi.

### 7.2. Acceptance criteria cho đường deploy

| Thành phần | Điều kiện có thể kiểm tra |
| --- | --- |
| Danh tính và quyền | Người dùng/workload đủ quyền; kiểm soát phù hợp môi trường |
| Artifact | Version, digest và thông tin nguồn có thể truy vết |
| Policy và kiểm tra | Checks bắt buộc được thực thi; ngoại lệ hợp lệ có dấu vết |
| Triển khai | Target environment, version và trạng thái rollout được ghi rõ |
| Xác minh | Smoke/readiness/metrics phù hợp đi qua quy trình |
| Quan sát | Có link tới log, metrics, trace, deployment history và owner |
| Thất bại | Có lý do, dừng/rollback hoặc đường khôi phục thích hợp |
| Hoàn tất | Developer biết phiên bản nào đang chạy và bằng chứng nào xác nhận |

### 7.3. Các nhóm công việc không nên gộp

- **Staging deployment** có thể dùng automation toàn phần trong profile tiêu chuẩn.
- **Production deployment** có thể có change controls, rollout và người xác nhận theo yêu cầu hệ thống.
- **Rollback** là một công việc riêng, với tiêu chí phiên bản/hành vi được phục hồi.
- **Database schema migration** có thể không rollback bằng cách deploy lại code; cần tiêu chí dữ liệu và phục hồi riêng.

Không nên tính một production release chưa đủ điều kiện vào mẫu số self-service staging chỉ vì đều dùng CI/CD. Tương tự, một rollback không thành công không thể được đánh giá đơn thuần bằng màu xanh của job khôi phục.

### 7.4. Metric và điều kiện bảo vệ

**Primary:** tỷ lệ triển khai đủ điều kiện đạt verification, end-to-end lead time từ lúc bắt đầu release đến phiên bản hoạt động theo tiêu chí. **Secondary:** retry, lỗi pipeline, trợ giúp thủ công, thời gian chờ phê duyệt có chủ đích, rollback rate và khả năng tìm lý do lỗi.

**Guardrail:** policy không bị bỏ qua, secret không bị lộ, thay đổi có audit, không tăng lỗi dịch vụ ngoài ngưỡng chấp nhận, rollback/recovery hoạt động như đã cam kết. Không áp một ngưỡng sự cố giống nhau cho mọi ứng dụng có độ quan trọng khác nhau.

## 8. Đặt thành công cho hành trình khám phá và tìm thông tin

Không phải mọi self-service đều tạo hoặc thay đổi hạ tầng. **Tìm đúng dịch vụ và người chịu trách nhiệm** cũng là một công việc tự phục vụ có giá trị.

### 8.1. JTBD

> Khi nhận cảnh báo cho một dịch vụ chưa quen, người trực muốn xác định owner hiện tại, dashboard và runbook phù hợp để bắt đầu xử lý sự cố mà không phải hỏi nhiều đội.

**Điểm bắt đầu:** người dùng bắt đầu tìm một service hoặc trách nhiệm vận hành. **Điểm kết thúc:** tìm ra thông tin **đúng, có quyền xem và có thể hành động**, không chỉ là một kết quả tìm kiếm.

### 8.2. Tiêu chí thành công

| Mức | Ví dụ |
| --- | --- |
| Technical | Search trả về catalog entries |
| Task | Người dùng chọn đúng service, xác minh owner và liên kết runbook/dashboard hữu ích |
| Self-service | Không cần hỏi kênh chat để biết owner hiện tại |
| Guardrail | Kết quả tôn trọng quyền truy cập, không lộ metadata nhạy cảm; nguồn owner có trách nhiệm cập nhật |

Một catalog có **100% service được đăng ký** nhưng owner sai trên 20% bản ghi vẫn không giải quyết được JTBD cần thông tin đáng tin. Vì vậy ngoài tỷ lệ phủ metadata cần đo **độ chính xác và tính cập nhật của các trường quan trọng**.

### 8.3. Cách kiểm chứng

- Quan sát người dùng thực hiện nhiệm vụ cụ thể: “tìm owner và runbook của service phát cảnh báo này”.
- Xác minh kết quả với một nguồn ownership có trách nhiệm; không dùng cùng bản ghi catalog để vừa đưa ra đáp án vừa tự chấm đúng.
- Đo thời gian đến **đúng kết quả** và tỷ lệ phải hỏi thêm.
- Theo dõi tìm kiếm không có kết quả, truy cập bản ghi không chính xác và feedback của người dùng.
- Tách nhóm có quyền hợp lệ nhưng không tìm thấy thông tin với nhóm **không có quyền truy cập**; hai trường hợp cần cách xử lý khác nhau.

**Primary:** verified task success và thời gian tìm đúng thông tin. **Guardrail:** quyền truy cập, chủ sở hữu dữ liệu, độ chính xác và quy trình cập nhật khi service đổi đội.

## 9. Đặt thành công cho hành trình tự chẩn đoán và phục hồi lỗi

Một IDP chỉ dễ dùng khi mọi thứ thành công không phải self-service đáng tin. Developer cần biết **lỗi gì đã xảy ra, tự sửa được đến đâu và khi nào phải chuyển cho đúng owner**.

### 9.1. Định nghĩa công việc phục hồi

> Khi pipeline hoặc provisioning thất bại, developer muốn tìm đúng nguyên nhân và hành động phù hợp để làm tiếp công việc hoặc chuyển đến người chịu trách nhiệm mà không phải thử mò nhiều lần.

Trong phạm vi này có hai kết quả hợp lệ:

1. **Self-recovery:** người dùng áp dụng hướng dẫn trong quyền của mình và hoàn tất lại công việc.
2. **Safe escalation:** lỗi nằm ngoài quyền/khả năng của người dùng; hệ thống phân loại đúng, giữ trạng thái và chuyển người có trách nhiệm cùng đầy đủ ngữ cảnh.

Không nên coi safe escalation là **self-service hoàn tất độc lập**, nhưng nó có thể là **thành công của cơ chế hỗ trợ lỗi**. Báo tách hai tỷ lệ để tránh biến việc chuyển ticket thành “tự động hóa thành công”.

### 9.2. Acceptance criteria

- Mỗi lỗi phổ biến có **reason code**, giai đoạn và yêu cầu bị ảnh hưởng.
- Thông báo chỉ ra việc người dùng có thể làm tiếp, trong phạm vi quyền được phép.
- Có correlation ID, link log/trạng thái và owner khi cần hỗ trợ.
- Retry an toàn, không tự tạo trùng resource hoặc bỏ qua policy.
- Nếu phải rollback/cleanup, có trạng thái và dấu vết kết quả.
- Case được nối lại với job ban đầu để biết **cuối cùng có đạt kết quả hay không**.
- Không yêu cầu người dùng đưa token, secret hoặc dữ liệu nhạy cảm vào ticket.

### 9.3. Các metric phù hợp

| Outcome | Chỉ số |
| --- | --- |
| Tự chẩn đoán | Tỷ lệ người dùng xác định đúng bước/lý do lỗi trong kiểm thử tác vụ |
| Tự phục hồi | Tỷ lệ case lỗi đủ điều kiện được khắc phục độc lập |
| Chuyển đúng người | Tỷ lệ escalation có owner phù hợp và đầy đủ correlation ID |
| Thời gian | Thời gian từ gặp lỗi đến hành động sửa hoặc safe escalation |
| Công sức | Retry không cần thiết, số lần bị chuyển nhóm và ticket mở lại |
| An toàn | Tỷ lệ retry gây trùng tài nguyên, bypass policy hoặc mất dấu audit |

**Không đặt mục tiêu “0 lỗi hiển thị” bằng cách che lỗi.** Mục tiêu là giảm lỗi có thể tránh, xử lý lỗi đúng cách và giúp người dùng tiến tới kết quả an toàn.

## 10. Đặt thành công cho hành trình tiếp nhận ứng dụng đang vận hành

Ứng dụng brownfield thường có dữ liệu, consumer, SLO, pipeline và quyền đã tồn tại. **Adopt existing** không nên bị đánh đồng với **create new** hoặc **migration toàn bộ**.

### 10.1. Tách phạm vi tiếp nhận thành các công việc riêng

| Hành trình brownfield | Điểm kết thúc được xác minh | Điều không được suy ra |
| --- | --- | --- |
| Đăng ký vào catalog | Service đúng ID, owner và liên kết repository/runbook đã được xác nhận | Không nghĩa là đã chuyển runtime |
| Gắn observability | Metrics/logs/alerts được truy cập và kiểm tra có ý nghĩa | Không chứng minh mọi SLO được cải thiện |
| Đánh giá policy drift | Có báo cáo gaps, mức rủi ro và owner xử lý | Không có nghĩa đã remediation hoàn toàn |
| Chuyển một pipeline | Workflow mới deploy phiên bản mục tiêu và qua kiểm tra tương thích | Không nghĩa là các workflow khác đã được đổi |
| Nâng runtime | Version mới chạy đúng, smoke/contract tests đạt, rollback/restore có phương án | Không bảo đảm không còn rủi ro |
| Di chuyển hạ tầng hoặc dữ liệu | Cutover đạt tiêu chí xác minh và vận hành, consumer/data consistency được kiểm tra | Job migration xanh chưa đủ |

### 10.2. Ví dụ scope catalog-only

**Người dùng:** service owner có trách nhiệm với một API production đang chạy. **Kích hoạt:** muốn service được tìm và hỗ trợ tốt hơn. **Phạm vi:** nhập metadata vào catalog, **không thay runtime/network/database**.

**Tiêu chí thành công:**

1. Service ID không trùng; nguồn repository và deployment liên kết đúng.
2. Owner/on-call đã được người có thẩm quyền xác minh, không chỉ sao chép từ README cũ.
3. Runbook, log/metrics và đường hỗ trợ dẫn đúng hệ thống đang chạy.
4. Người dùng thử nhiệm vụ tìm service từ catalog và đạt kết quả.
5. Không thay cấu hình production ngoài scope; có audit cho thao tác metadata.
6. Trạng thái adoption nêu rõ **catalog-only**, không ghi “fully migrated”.

**Metric chính:** tỷ lệ service đủ điều kiện có ownership được xác minh, thời gian tìm đúng owner/runbook, completion của adoption theo scope. **Guardrail:** không ghi đè metadata đúng bằng dữ liệu sai; không thay tài nguyên ngoài scope.

### 10.3. Ví dụ scope đổi pipeline

Với ứng dụng đã phục vụ traffic, tiêu chí còn cần:

- Danh sách artifact, secrets, quyền deploy và điều kiện CI hiện có đã được đối chiếu.
- Đã kiểm tra hợp đồng client/consumer, môi trường và rủi ro thay đổi.
- Kế hoạch rollout/rollback hoặc phương án khôi phục khả thi được owner chấp nhận.
- Pipeline mới triển khai một phiên bản thử với kiểm tra phù hợp.
- Service tiếp tục đáp ứng tín hiệu vận hành/SLO được dùng làm guardrail.
- Có cách dừng hoặc quay lại đường cũ khi phát hiện regression.

**Không hứa rollback một database migration luôn dễ như deploy lại code.** Dữ liệu mới được ghi, schema không tương thích và consumer đồng thời có thể khiến rollback thực tế không khả thi; tiêu chí phải theo thiết kế migration/restore riêng.

### 10.4. Không so trực tiếp thời gian của hai công việc không tương đương

Time to first deploy của một HTTP API staging có thể tính bằng phút; thay đổi CI/CD của một API production với nhiều consumer có thể kéo dài nhiều ngày theo quy trình đúng. Điều đó **không chứng minh brownfield kém hiệu quả**. Phải so sánh với baseline **trong cùng loại công việc, scope, môi trường và mức rủi ro**.

## 11. Đặt thành công cho vòng đời sau khi tạo hoặc tiếp nhận

Self-service không kết thúc ở “create” hoặc “adopt”. Developer còn cần **thay đổi quota, cập nhật runtime, xoay secret, tìm sự cố và ngừng sử dụng tài nguyên**.

### 11.1. Thay đổi tài nguyên trong giới hạn

Ví dụ developer muốn tăng quota database staging theo profile được phép.

**Hoàn tất:** quota/profile thực tế được cập nhật, ứng dụng vẫn có kết nối, thay đổi được audit, owner và trạng thái hiển thị đúng. Nếu quota không cho phép, workflow trả kết quả rõ và đường ngoại lệ thay vì tạo một resource thứ hai.

**Chỉ số:** thời gian đến thay đổi được xác minh, tỷ lệ hoàn tất độc lập, số lần resize thất bại và phục hồi. **Guardrail:** không vượt capacity/policy, không phá khả năng phục hồi dữ liệu.

### 11.2. Quản lý phiên bản template và runtime

**Hoàn tất:** service được nâng lên version hỗ trợ mà vẫn chạy, test và kiểm tra tương thích đạt; owner biết điều gì đổi và cách hỗ trợ. Chỉ tăng version trong manifest chưa đủ.

Không giả định update template gốc sẽ tự cập nhật repository đã được tạo trước đây. Nếu có tool hỗ trợ upgrade/diff, phải đo tỷ lệ nâng cấp thành công, rework, lỗi regression và khả năng rollback.

### 11.3. Ngừng sử dụng service hoặc tài nguyên

**Hành trình:** service owner muốn ngừng một service không còn consumer hợp lệ.

**Thành công:** consumer và điều kiện lưu giữ được xác nhận; traffic/job được dừng an toàn; tài nguyên và quyền được thu hồi; dữ liệu được lưu/hủy theo chính sách; catalog/inventory được cập nhật; audit và khả năng kiểm tra kết quả có đủ.

Đừng dùng “resource deleted” làm toàn bộ tiêu chí: deletion có thể thành công nhưng để lại secrets, DNS, quyền, lịch job hoặc dữ liệu ngoài chính sách. Nếu phải giữ dữ liệu, thành công có thể là **retired with retained data under policy**, không phải xóa tất cả.

### 11.4. Một bản đồ hành trình theo vòng đời

| Giai đoạn | Công việc người dùng | Kết quả đã xác minh |
| --- | --- | --- |
| Khám phá | Tìm đúng owner/template/runbook | Thông tin đúng, có thể hành động |
| Khởi tạo | Tạo service mới | Service deploy và quan sát được |
| Cấp tài nguyên | Có database/queue/cache | Workload sử dụng được và đúng policy |
| Triển khai | Đưa version mới vào môi trường | Phiên bản mục tiêu phục vụ đúng điều kiện |
| Điều tra/khôi phục | Hiểu lỗi và tiếp tục làm việc | Tự phục hồi hoặc chuyển đúng owner an toàn |
| Thay đổi/nâng cấp | Cập nhật profile/runtime | Hệ thống chạy đúng sau thay đổi, có kiểm chứng |
| Tiếp nhận ứng dụng cũ | Áp dụng capability IDP theo scope | Owner/contract/compatibility được xác minh |
| Ngừng sử dụng | Loại bỏ sự phụ thuộc và tài nguyên | Không còn sử dụng trái ý định, data/retention đúng policy |

## 12. Chọn chỉ số có định nghĩa đo chính xác

Tiêu chí nghiệm thu là điều kiện **một case** phải đạt. Metric cho biết **nhóm case** đạt đến mức nào theo thời gian. Metric tốt phải gắn với outcome, không chỉ thống kê sự kiện UI hoặc request.

### 12.1. Những chỉ số chủ chốt

| Metric | Định nghĩa sử dụng | Điều cần ghi rõ |
| --- | --- | --- |
| **Task completion rate** | Tỷ lệ case bắt đầu hợp lệ và đạt điều kiện hoàn tất | Cohort, cửa sổ quan sát, case đang mở/hủy |
| **Self-service completion rate** | Tỷ lệ case đủ điều kiện hoàn tất độc lập theo hợp đồng | “Hỗ trợ thủ công ngoài quy trình” nghĩa là gì |
| **First-pass success** | Tỷ lệ case đạt kết quả mà không có lần làm lại thuộc định nghĩa | Retry tự động, validation và lỗi cấu hình được phân loại |
| **End-to-end lead time** | Thời gian trôi từ mốc bắt đầu tới khi kết quả đã xác minh | Mốc start/end; loại case; P50/P90 và chưa hoàn tất |
| **Handoff count/latency** | Số lần và thời gian chuyển giữa owner/đội | Có tính các phê duyệt hợp lệ hay không |
| **Retry/rework rate** | Tỷ lệ case cần lặp lại hoặc sửa bước trước | Dedupe request theo case và attempt |
| **Abandonment/cancellation** | Người dùng dừng hoặc hủy trước khi hoàn tất | Hủy chủ động khác suy luận từ timeout |
| **Time to recovery** | Thời gian từ lỗi đến khắc phục hoặc trạng thái an toàn | Tách lỗi người dùng tự sửa và lỗi hạ tầng |
| **Support load** | Ticket, phút hỗ trợ hoặc case phải chuyển thủ công | Chia trên số công việc đủ điều kiện, không chỉ số ticket thô |
| **Guardrail compliance** | Tỷ lệ case/tài nguyên đáp ứng các điều kiện bắt buộc | Kiểm tra thực và nhánh không đủ dữ liệu |

### 12.2. Công thức cơ bản

Với một cohort đã xác định và chính sách xử lý case đang mở rõ ràng:

\[
\text{Task completion rate} =
\frac{\text{số case hoàn tất theo tiêu chí JTBD}}
{\text{số case bắt đầu hợp lệ trong mẫu số}}
\]

\[
\text{Self-service completion rate} =
\frac{\text{số case đủ điều kiện hoàn tất không cần can thiệp thủ công ngoài quy trình}}
{\text{số case đủ điều kiện self-service}}
\]

\[
\text{Support incidence per 100 cases} =
100 \cdot
\frac{\text{số case cần hỗ trợ thủ công ngoài quy trình}}
{\text{số case hợp lệ trong cohort}}
\]

**Không áp dụng công thức thiếu mẫu số.** Ví dụ một dashboard chỉ biết 300 case thành công nhưng không thu các case lỗi/bỏ dở thì không thể suy ra completion rate.

### 12.3. P50/P90 và phân phối thời gian

Đối với các công việc hoàn tất, có thể báo:

- **P50:** mức thời gian mà khoảng một nửa case hoàn tất trong khoảng đó hoặc ngắn hơn.
- **P90:** mức thời gian mà khoảng 90% case hoàn tất trong khoảng đó hoặc ngắn hơn.
- **Tỷ lệ hoàn tất trước một mốc thời gian:** chỉ dùng khi đã thống nhất mục tiêu theo cohort.

Nhưng percentile trên **chỉ các case thành công** dễ tạo ảo tưởng cải thiện: nếu nhiều người dùng bỏ dở, chỉ còn nhóm dễ thành công được tính. Do đó báo cùng **số lượng case bắt đầu, completed, failed, abandoned, in-progress** và chú ý **right censoring** đối với những case chưa đủ thời gian quan sát.

Không cộng các giá trị **P90 của từng bước** rồi gọi đó là P90 end-to-end: những giá trị percentile ở các phân phối không cộng tuyến tính theo cách đó. Nếu các bước chạy song song, thời gian trôi toàn job cũng không phải tổng mọi duration.

### 12.4. Đo active, waiting và rework

Ví dụ một job cấp database diễn ra:

| Khoảng | Trạng thái | Thời gian minh họa |
| --- | --- | ---: |
| Chuẩn bị thông tin | Developer hoạt động | 10 phút |
| Chờ xét quyền | Chờ quyết định | 120 phút |
| Provisioning | Hệ thống thực thi | 15 phút |
| Sửa cấu hình kết nối | Developer làm lại | 20 phút |
| Kiểm thử kết nối | Developer và hệ thống | 5 phút |

Nếu các bước **diễn ra tuần tự và không có khoảng trống khác**, lead time là **170 phút**. Khoảng chờ 120 phút chiếm khoảng **70,6%** lead time. Đây là **ví dụ dựng số**, không phản ánh quy trình tổ chức.

Một giải pháp làm provision từ 15 xuống 10 phút chỉ giảm 5 phút; nếu điểm chờ lớn nhất là quyền, tác động đầu cuối có thể rất nhỏ. Ngược lại, loại bỏ một phê duyệt cần thiết mà không có policy guardrail có thể gây rủi ro; mục tiêu là **tự động kiểm tra được điều kiện chuẩn**, không tùy tiện bỏ bảo vệ.

### 12.5. Phân biệt mức dùng và mức thành công

Các số liệu như số template được mở, request/giây, lượt bấm Deploy hoặc số service trong catalog là **usage/output metrics**. Chúng vẫn cần cho capacity và khám phá adoption, nhưng phải được đọc cùng **task success**.

**Golden-path adoption** chỉ có ý nghĩa khi mẫu số là **các job đủ điều kiện**:

\[
\text{Eligible adoption rate} =
\frac{\text{số job đủ điều kiện chọn golden path}}
{\text{tổng số job thuộc phạm vi hỗ trợ}}
\]

Đừng ép workload đặc thù vào mẫu số rồi đánh giá adoption thấp; cũng đừng tăng adoption bằng cưỡng chế một luồng thiếu khả năng. Khi người dùng bỏ golden path, hãy điều tra liệu vấn đề là khó tìm, thiếu quyền, thiếu chức năng, trạng thái không rõ hay một ngoại lệ hợp lệ.

## 13. Thiết kế event telemetry để đo đúng một công việc

Hành trình IDP có thể đi qua portal, CLI, API, SCM, CI/CD, policy engine, provisioning, runtime và catalog. Nếu mỗi công cụ đo một phần và không có định danh chung, rất khó biết **một developer đã hoàn tất job hay chưa**.

### 13.1. Đơn vị là case/job, không phải số API request

Một case có thể:

- Tạo nhiều request do browser retry.
- Chạy nhiều attempt sau lỗi pipeline.
- Bắt đầu bằng portal rồi tiếp tục bằng CLI.
- Chờ phê duyệt trong một workflow bất đồng bộ.
- Sinh nhiều resource và cleanup một số resource khi lỗi.
- Được người dùng hủy rồi yêu cầu mới được tạo sau đó.

Cần định nghĩa:

| Định danh | Ý nghĩa |
| --- | --- |
| **case_id / job_id** | Một lần thực hiện công việc mà người dùng muốn hoàn tất |
| **request_id** | Một yêu cầu tới API/workflow có thể thuộc một case |
| **attempt_id** | Một lần thực thi hoặc thử lại một bước |
| **service_id/resource_id** | Đối tượng được tạo, dùng hoặc thay đổi |
| **correlation_id/trace_id** | Liên kết dấu vết xuyên các hệ thống |
| **event_id** | Nhận diện một sự kiện để dedupe |

Không nên dùng user ID làm case ID: một người có thể thực hiện nhiều công việc, và một case có thể có nhiều người tham gia khi cần hỗ trợ hợp lệ.

### 13.2. Một event minh họa

~~~json
{
  "event_id": "evt-31502",
  "event_type": "resource_verified_usable",
  "occurred_at": "2026-11-17T09:20:00Z",
  "case_id": "db-job-214",
  "request_id": "req-751",
  "attempt_id": "attempt-2",
  "service_id": "orders-api",
  "resource_type": "postgresql",
  "environment": "staging",
  "journey_id": "provision-staging-database",
  "entry_channel": "cli",
  "eligibility": "standard",
  "result": "success",
  "reason_code": null,
  "correlation_id": "trace-224d",
  "schema_version": 1
}
~~~

Đây là **mẫu telemetry học thuật**, không phải cấu trúc event được xác nhận ở một tổ chức cụ thể.

### 13.3. Bộ event tối thiểu cho một hành trình

| Event khái niệm | Chức năng |
| --- | --- |
| **journey_started** | Một công việc mới bắt đầu theo định nghĩa |
| **eligibility_evaluated** | Đã đánh giá scope, quyền/quota và profile |
| **step_started / step_completed** | Mốc của từng bước có ý nghĩa để chẩn đoán |
| **step_blocked / step_failed** | Phát hiện trạng thái chờ/lỗi kèm reason_code |
| **manual_intervention_requested** | Có can thiệp con người ngoài/hay trong hợp đồng; cần nhãn rõ |
| **step_retried / reconciliation_started** | Không tính attempt mới thành case mới |
| **outcome_verified** | Kết quả đã đạt các điều kiện xác minh theo scope |
| **journey_completed** | Task completion, chỉ phát sau verification hợp lệ |
| **journey_denied / cancelled / abandoned** | Trạng thái cuối có phân loại, không gộp thành completed |
| **cleanup_completed / rollback_verified** | Trạng thái an toàn sau lỗi hoặc hủy |

Việc thiết kế event phải tính đến nhánh có ý nghĩa như **exemption approved**, **awaiting owner**, **blocked capacity**, không chỉ happy path. Một trường hợp được từ chối đúng policy nên hiển thị như **policy enforced**, nhưng không được phát task-completed nếu người dùng chưa có đầu ra mong muốn.

### 13.4. Chất lượng event và an toàn thông tin

- **Versioning:** thay định nghĩa event hoặc mốc hoàn tất phải tạo phiên bản/có chú thích, không âm thầm thay đồ thị.
- **Idempotency/deduplication:** sự kiện trùng và request retry không tạo tăng số case giả.
- **Ordering và late arrivals:** event có thể đến muộn/không đúng thứ tự; kết luận cần dựa thời điểm xảy ra và quy tắc trạng thái.
- **Nguồn xác thực:** một event khai báo “verified” phải liên kết kiểm tra thật; không chấp nhận chỉ dựa trên UI tự báo thành công.
- **Coverage:** portal, CLI, API và CI/CD phải có cách nối chung cho những job cùng nghĩa.
- **Giảm dữ liệu nhạy cảm:** không lưu token, secret, key, mã nguồn, payload khách hàng hoặc dữ liệu cá nhân không cần thiết.
- **Quyền truy cập:** phân quyền bản ghi thô, ưu tiên cohort/tổng hợp, retention và audit theo chính sách nội bộ.
- **Mục đích sử dụng:** đo trải nghiệm của **quy trình và sản phẩm**, không biến lỗi thao tác thành hệ thống chấm điểm nhân viên.

### 13.5. Trạng thái của case phải là mô hình có ý nghĩa

~~~mermaid
stateDiagram-v2
    [*] --> started
    started --> validating
    validating --> in_progress: đủ điều kiện
    validating --> denied: policy hoặc scope từ chối
    in_progress --> blocked: thiếu quyền / capacity / phụ thuộc
    blocked --> in_progress: đủ điều kiện tiếp tục
    in_progress --> verifying
    verifying --> completed: outcome đạt
    verifying --> recovering: outcome chưa đạt
    in_progress --> recovering: lỗi kỹ thuật
    recovering --> in_progress: retry an toàn
    recovering --> failed: không thể phục hồi trong scope
    started --> cancelled: người dùng hủy
    in_progress --> cancelled: người dùng hủy
    completed --> [*]
    failed --> [*]
    denied --> [*]
    cancelled --> [*]
~~~

Sơ đồ chỉ là mô hình khái niệm: một workflow có thể có trạng thái bổ sung như **partial_success**, **awaiting_approval** và **cleanup_in_progress**. Quan trọng là **terminal state** và **outcome được xác minh** không bị đánh đồng với trạng thái nhận request.

## 14. Đọc số liệu đúng: mẫu số, thời gian quan sát và trường hợp chưa kết thúc

### 14.1. Ví dụ cohort

Giả sử tổ chức theo dõi **100 case cấp database staging hợp lệ** trong một cửa sổ đủ dài:

| Trạng thái tại thời điểm đánh giá | Số case | Ý nghĩa |
| --- | ---: | --- |
| Kết nối được xác minh, không cần hỗ trợ ngoài quy trình | 68 | Completed + self-service |
| Kết nối được xác minh, có hỗ trợ thủ công ngoài quy trình | 12 | Completed, nhưng không self-service độc lập |
| Thất bại kỹ thuật cuối cùng | 8 | Failed |
| Người dùng chủ động hủy/bỏ dở | 7 | Cancelled/abandoned |
| Vẫn đang mở, chưa đủ điều kiện phân loại cuối | 5 | In progress hoặc right-censored |
| **Tổng** | **100** | Cohort giả định |

Với mẫu số **100 case bắt đầu**, tới thời điểm đánh giá có:

- **Observed completion:** (68 + 12)/100 = **80%**.
- **Observed self-service completion:** 68/100 = **68%** nếu cả 100 case thực sự đủ điều kiện self-service.
- **Technical failure:** 8/100 = **8%**.
- **Cancelled/abandoned:** 7/100 = **7%**.
- **Đang mở:** 5/100 = **5%**.

Đây là **con số ví dụ minh họa**, không phải chỉ số thực tế. Có 5 case chưa kết thúc nên không nên gọi 20% còn lại là “thất bại”; nếu muốn đo xác suất hoàn tất trong vòng X ngày phải dùng cohort đã đủ cửa sổ theo dõi hoặc phương pháp có xử lý dữ liệu bị kiểm duyệt thời gian (*censoring*).

### 14.2. Quy tắc về dữ liệu chưa hoàn tất

Trước khi báo một tỷ lệ, phải chỉ rõ:

1. Thời điểm kết thúc cửa sổ theo dõi.
2. Công việc có deadline/timeout sản phẩm hay không.
3. Hủy chủ động có được phát event hay chỉ suy ra do không thấy hoạt động.
4. Những case đang chờ lâu có bị loại khỏi sample không.
5. Các case được chuyển sang đường ngoại lệ có tính vào tỷ lệ của đường chuẩn hay không, theo eligibility đã định nghĩa lúc bắt đầu.
6. Sự kiện đến muộn có thể làm thay đổi trạng thái đã báo ra sao.

Nếu một dashboard chỉ lấy case completed rồi tính median time, chỉ số đó có **survivorship bias**. Kết quả cần đi kèm tỷ lệ completion và backlog/age của case chưa hoàn tất.

### 14.3. Phân nhóm theo điều kiện tương đồng

Nên tách:

- Developer mới và developer đã quen IDP.
- Workload được hỗ trợ và workload ngoại lệ.
- Staging, sandbox và production có policy khác.
- Template và phiên bản golden path.
- Portal, CLI, API — khi cùng một công việc có thể đi qua nhiều kênh.
- Service mới và ứng dụng đang chạy với scope adoption khác nhau.
- Nhóm cần approval có chủ đích và nhóm hoàn toàn đủ điều kiện tự động.

Không nên xếp hạng cá nhân/đội dựa trên một metric chưa kiểm soát mức rủi ro hay loại workload. Tập trung tìm **điều kiện sản phẩm khiến hành trình khó hoặc dễ**, không đánh giá hiệu suất cá nhân.

### 14.4. Một truy vấn PostgreSQL minh họa

Giả sử bảng event có các cột **case_id, event_type, occurred_at**; mỗi job có định danh ổn định; event đã dedupe và các bước chuẩn được kiểm soát. Truy vấn dưới đây tính tỷ lệ **đã có completion event trong 14 ngày sau start** cho cohort bắt đầu trong tháng 11/2026:

~~~sql
WITH starts AS (
  SELECT case_id, MIN(occurred_at) AS started_at
  FROM idp_journey_events
  WHERE event_type = 'journey_started'
  GROUP BY case_id
),
cohort AS (
  SELECT case_id, started_at
  FROM starts
  WHERE started_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
    AND started_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
),
completions AS (
  SELECT DISTINCT e.case_id
  FROM idp_journey_events e
  JOIN cohort c ON c.case_id = e.case_id
  WHERE e.event_type = 'journey_completed'
    AND e.occurred_at >= c.started_at
    AND e.occurred_at < c.started_at + INTERVAL '14 days'
)
SELECT
  COUNT(*) AS started_cases,
  COUNT(done.case_id) AS completed_within_window,
  ROUND(
    100.0 * COUNT(done.case_id) / NULLIF(COUNT(*), 0),
    1
  ) AS completion_percent
FROM cohort c
LEFT JOIN completions done ON done.case_id = c.case_id;
~~~

**Giới hạn quan trọng:** truy vấn chỉ là ví dụ dạy cách nối start/completion, **chưa lọc journey_id, eligibility, scope, result verification, manual assistance, cancellation, duplicate case hoặc event sai contract**. Đồng thời, tháng 11 kết thúc ngày 1/12; nếu chạy đúng ngày 1/12 thì chưa có đủ 14 ngày để quan sát những case cuối tháng. Muốn báo “tỷ lệ hoàn tất trong 14 ngày” chuẩn, phải chỉ lấy case đã đủ 14 ngày tại mốc báo cáo hoặc dùng phương pháp thống kê phù hợp. Không chạy nguyên mẫu này trên dữ liệu tổ chức và kết luận khi chưa xác nhận schema cùng chính sách lọc.

## 15. Chuyển từ chỉ số đo sang mục tiêu có thể ra quyết định

**Metric** cho biết trạng thái đo được. **Target** nói mức cải thiện mong muốn. **Acceptance criterion** xác định một case tính là đạt. **Guardrail** giới hạn cách được phép đạt target. Không thể thay thế các khái niệm này cho nhau.

### 15.1. Đặt baseline trước khi đặt ngưỡng

Quy trình đề xuất:

1. **Chốt JTBD và eligibility:** loại công việc, nhóm người dùng, môi trường, mức rủi ro và điều kiện hoàn tất.
2. **Chạy kiểm tra chất lượng dữ liệu:** event có nối xuyên hệ thống không, failed/abandoned có được ghi không, tỷ lệ missing bao nhiêu?
3. **Đo hiện trạng:** completion, time to usable result, cần hỗ trợ, lỗi và guardrail theo cohort.
4. **Khảo sát nguyên nhân:** quan sát hành trình và phỏng vấn người thành công, thất bại, bỏ dở; xác định yếu tố đang giới hạn kết quả.
5. **Ước lượng khả năng cải thiện:** sửa tài liệu, quyền, capacity, workflow, template hoặc API nào sẽ loại bỏ nút thắt?
6. **Đặt target cùng người chịu trách nhiệm:** mục tiêu đủ tham vọng nhưng có cơ sở, với điều kiện bảo vệ không được vi phạm.
7. **Định nghĩa nhịp đánh giá và hành động:** giữ/mở rộng, điều tra, rollback thay đổi hoặc điều chỉnh scope.

Không dùng các ngưỡng như “95% self-service” hoặc “mọi database dưới 5 phút” chỉ vì nghe hấp dẫn. Một mục tiêu phù hợp staging có thể không đúng production; một job chạy hàng giờ do bản chất nghiệp vụ không thể đặt cùng thời gian với tra cứu catalog.

### 15.2. Ví dụ bảng mục tiêu có điều kiện

Giả sử pilot cho **HTTP API staging chuẩn** có baseline minh họa như sau:

| Metric | Baseline giả định | Target thử nghiệm minh họa | Điều kiện |
| --- | --- | --- | --- |
| Verified completion rate | 70% | Ít nhất 85% | Cùng cohort đủ điều kiện, đã đủ cửa sổ theo dõi |
| Self-service completion rate | 55% | Ít nhất 75% | Can thiệp ngoài quy trình được ghi trung thực |
| P90 time to first verified deploy | 4 giờ | Không quá 2 giờ | Báo cùng tỷ lệ hoàn tất và case đang mở |
| Ticket hỗ trợ/100 case | 35 | Không quá 20 | Không giảm bằng cách đóng ticket chưa giải quyết |
| Service thiếu owner | 4% | 0 trên case hoàn tất | Owner được xác minh từ nguồn có trách nhiệm |
| Policy violation nghiêm trọng | 0 | 0 | Điều kiện bắt buộc, không dùng để đánh đổi tốc độ |

**Tất cả số trong bảng đều giả định nhằm minh họa thiết kế thử nghiệm.** Trong dự án thực, đội platform phải thống nhất từ baseline, độ biến thiên, mức ưu tiên, rủi ro và khả năng xử lý. Nên định nghĩa rõ nguồn sự kiện, cửa sổ đo, ai phê duyệt mục tiêu, và khi nào dừng pilot.

### 15.3. Mục tiêu SMART nhưng không đánh đổi điều kiện bắt buộc

Một cách viết có thể kiểm chứng:

> Trong pilot cho các yêu cầu PostgreSQL staging thuộc profile chuẩn, cải thiện tỷ lệ job hoàn tất tự phục vụ đã xác minh so với baseline trong cửa sổ theo dõi được thống nhất, đồng thời không tăng cấp quyền sai, không vượt quota, không bỏ thiếu owner và không tăng tài nguyên mồ côi.

Khi đã có baseline và thỏa thuận, thêm **con số và ngày đánh giá cụ thể**. Một mục tiêu chỉ ghi “làm đơn giản hơn” không đo được; một mục tiêu chỉ ghi “giảm P90 30%” nhưng quên completion có thể thúc đẩy loại các case khó khỏi mẫu.

### 15.4. Phân biệt SLI, SLO, SLA và tiêu chí sản phẩm

Trong platform engineering, các thuật ngữ cần được dùng đúng:

| Thuật ngữ | Ý nghĩa | Ví dụ phù hợp |
| --- | --- | --- |
| **SLI (Service Level Indicator)** | Đại lượng đo chất lượng của một dịch vụ/hành trình | Tỷ lệ provision workflow hoàn tất đúng và có thể dùng |
| **SLO (Service Level Objective)** | Mục tiêu nội bộ cho SLI trong cửa sổ được xác định | Tỷ lệ các yêu cầu chuẩn đáp ứng mức lead time được thống nhất |
| **SLA (Service Level Agreement)** | Cam kết dịch vụ giữa các bên, có hệ quả/thỏa thuận cụ thể | Cam kết hỗ trợ hay tính sẵn sàng đã ký kết nếu tổ chức có |
| **Product outcome** | Giá trị công việc người dùng đạt được | Developer tự tạo service để làm việc mà không nhờ xử lý thủ công |
| **Acceptance criterion** | Điều kiện để một case được công nhận đã hoàn tất | Service có endpoint verified và owner/telemetry hợp lệ |

Một SLO backend provisioning có thể đạt trong khi trải nghiệm chưa tốt nếu người dùng phải chờ hai ngày xin quyền trước khi API được gọi. Do đó đội platform có thể theo dõi **SLO vận hành hệ thống** và **outcome toàn hành trình** song song. Không gọi mọi KPI là “SLA”; một mục tiêu nội bộ chưa chắc là cam kết giữa các bên.

### 15.5. Dùng guardrail như điều kiện chặn hoặc yêu cầu điều tra

Một thay đổi được đánh giá thành công khi **outcome cải thiện** và **không vi phạm điều kiện bảo vệ**. Có thể phân:

- **Hard guardrail:** không cấp quyền trái policy, không lộ secret, không xóa dữ liệu trái yêu cầu retention, audit bắt buộc không bị thiếu. Vi phạm cần xử lý theo quy trình an toàn, không “bù” bằng điểm tốc độ.
- **Operational guardrail:** không làm tăng không kiểm soát incident, on-call, tài nguyên mồ côi, chi phí hoặc backlog đang chờ. Ngưỡng và hành động cần thống nhất trước thử nghiệm.
- **Experience guardrail:** người dùng vẫn tìm được hướng trợ giúp, không bị ép qua quy trình đặc thù không phù hợp hoặc thiếu giải thích.

Một số guardrail có mức dung sai khác nhau tùy độ nghiêm trọng; cần dùng chính sách cụ thể của tổ chức. Không nên tự chế một “ngưỡng lỗi an toàn” khi có yêu cầu không được phép vi phạm.

## 16. Gắn tiêu chí với nghiên cứu người dùng và kiểm thử hành trình

Số liệu API cho biết **điều hệ thống ghi nhận**, nhưng không luôn cho biết người dùng có hiểu kết quả, biết dùng đầu ra và đủ tự tin để tiếp tục. Vì vậy, tiêu chí thành công cần được kiểm tra bằng **quan sát tác vụ và phản hồi có cấu trúc**.

### 16.1. Thiết kế usability test theo JTBD

Với bài toán “tạo một API có database staging”:

1. Mời developer thuộc nhóm mục tiêu, gồm người mới và người đã quen nền tảng.
2. Giao **mục tiêu**, không chỉ từng nút: “Hãy tạo HTTP API có thể kết nối tới database staging chuẩn và tìm nơi xem lỗi triển khai.”
3. Không cấp quyền mạnh hơn người dùng thực chỉ để demo trơn tru.
4. Ghi nơi họ tìm template, quyết định chưa rõ, lần rời portal, lỗi và cần trợ giúp.
5. Đánh dấu mọi lần điều phối viên hướng dẫn; không tính là completion độc lập.
6. Xác minh endpoint/database và owner/telemetry theo điều kiện đã thống nhất.
7. Hỏi sau tác vụ: điều gì khó nhất, còn thiếu thông tin nào, lần sau họ có thể tự làm không?

Không suy rộng tỷ lệ thành công thống kê toàn tổ chức từ vài phiên quan sát. Quan sát cho **bằng chứng về cơ chế ma sát**; telemetry và sampling phù hợp giúp ước lượng quy mô.

### 16.2. Tiêu chí hành vi và cảm nhận nên đi cùng nhau

| Hành vi có thể kiểm chứng | Phản hồi cần hỏi |
| --- | --- |
| Tự tìm đúng template | “Vì sao bạn chọn template này, có lựa chọn nào không rõ?” |
| Nhập thông tin và validation đạt | “Trường nào yêu cầu kiến thức platform ngoài nghiệp vụ?” |
| Biết request đang chờ ai/lý do gì | “Bạn có biết phải làm gì tiếp không?” |
| Tìm đúng log khi CI lỗi | “Thông báo đã đủ để tự sửa, hay bạn phải đoán?” |
| Xác minh endpoint sau deploy | “Bạn dựa vào tín hiệu nào để tin service đã sẵn sàng?” |
| Dừng một case không được phép | “Bạn có hiểu lý do từ chối và đường hợp lệ khác?” |

Nếu telemetry báo completion nhưng người dùng nói họ không biết endpoint nào là kết quả, có thể **định nghĩa completion thiếu yếu tố khả dụng**. Nếu người dùng nói “rất dễ” nhưng log cho thấy họ luôn phải nhờ chuyên gia, cần kiểm tra **nhóm người tham gia và điều kiện hỗ trợ**.

### 16.3. Một scorecard nghiên cứu ngắn

~~~yaml
research_case: usability-create-http-api-staging
user_segment: first_time_developer
job: "Có HTTP API chạy được, có owner và telemetry"
task_status: completed_with_assistance
technical_checks:
  repository_exists: true
  deployment_verified: true
  owner_verified: true
  telemetry_accessible: true
assistance:
  needed: true
  stage: "deploy_permission"
  reason: "Phải nhờ người khác sửa quyền ngoài workflow"
participant_feedback:
  understood_next_step: false
  hardest_step: "Xác định ai cấp quyền"
interpretation: >
  Technical và task success có, nhưng chưa đạt
  self-service completion độc lập.
next_validation: "Đo lỗi quyền theo cohort và thử kiểm tra quyền sớm"
~~~

Đây là **ví dụ giả định về việc tách các cấp thành công**, không phải thông tin của một người dùng thật.

## 17. Sử dụng tiêu chí thành công để quyết định sản phẩm

Không nên chỉ thu thập metric rồi đưa lên dashboard. Mỗi chỉ số phải giúp một quyết định: **tiếp tục, cải tiến, mở rộng, thu hẹp hoặc dừng** một hành trình.

### 17.1. Từ vấn đề quan sát đến giả thuyết cải tiến

Tình huống minh họa: telemetry cho thấy nhiều case tạo service bị chặn tại kiểm tra quyền; quan sát cho thấy developer chỉ biết mình thiếu quyền sau khi repository đã tạo.

**Giả thuyết vấn đề:** kiểm tra quyền quá muộn gây rework và làm người dùng bỏ dở.

**Giả thuyết giải pháp:** đưa quyền/eligibility check lên trước khi tạo repo và hiển thị đường khắc phục có thể làm tăng first-pass success.

**Phép thử:** triển khai validation sớm cho một cohort đủ điều kiện, giữ đường hiện tại cho nhóm đối chứng nếu phù hợp; so sánh tỷ lệ hoàn tất đầu cuối, rework, support và guardrail.

**Không đủ:** chỉ giảm số lần lỗi validation tại bước sau bằng cách không ghi event nữa. Phải đo **tổng số case đạt kết quả** và trải nghiệm của người dùng ở bước mới.

### 17.2. Bảng quyết định gắn với dữ liệu

| Tín hiệu | Cách hiểu ban đầu | Hành động cần kiểm tra |
| --- | --- | --- |
| Repository creation tăng, verified deploy không tăng | Tối ưu một bước, chưa giải quyết job | Xem pipeline, quyền, endpoint/telemetry, hỗ trợ |
| P90 của completed giảm, abandonment tăng | Có thể chỉ giữ lại case dễ | Xem tất cả case bắt đầu và backlog |
| Self-service completion tăng, manual work của platform cũng tăng | Có thể can thiệp chưa được ghi hoặc tải chuyển nơi | Audit workflow và support time |
| Catalog coverage cao, tìm owner đúng thấp | Metadata không đáng tin | Quy trình xác minh và cập nhật owner |
| API provisioning nhanh, request-to-usable không cải thiện | Nút thắt ở trước/sau provisioning | Phân tích wait, IAM, secret, connectivity |
| Brownfield adoption cao, rollback/regression tăng | Áp chuẩn quá nhanh/đánh giá sai scope | Thu hẹp thay đổi, test compatibility và recovery |
| Golden path ít người chọn dù đủ điều kiện | Khó khám phá hoặc không phù hợp | Phỏng vấn non-user, xem tính năng và quyền |

Một dashboard có giá trị khi mỗi tín hiệu gắn với **owner theo dõi, ngưỡng cần điều tra và khả năng xem case cụ thể an toàn**.

### 17.3. Kiểm chứng nguyên nhân thay vì chỉ đo trước/sau

Nếu sau thay đổi portal, lead time giảm, có thể cùng lúc tổ chức mở rộng runner hoặc giảm quota review. Cần ghi các thay đổi đồng thời và so sánh cohort tương đương. Nếu làm được, dùng rollout theo giai đoạn hoặc nhóm so sánh có điều kiện; nếu không, báo **liên hệ quan sát**, không khẳng định nguyên nhân đã chứng minh.

Nên kết hợp:

- Dữ liệu event và ticket theo case.
- Quan sát ít nhất một số hành trình thành công và thất bại.
- Phỏng vấn nhóm dùng và không dùng.
- Kiểm tra policy/chi phí/capacity ở hệ thống phía sau.
- Đánh giá độ tin cậy của phép đo và những điều chưa biết.

### 17.4. Khép vòng phản hồi với developer

Một thông báo ngắn có thể nêu:

> Chúng tôi thấy phần lớn trở ngại tạo HTTP API nằm tại bước cấp quyền deploy. Chúng tôi sẽ thử kiểm tra quyền trước khi tạo repository và hiển thị đường sửa có owner. Kết quả được đánh giá bằng verified completion, thời gian tới deploy, yêu cầu hỗ trợ và policy guardrail; chúng tôi sẽ cập nhật sau đợt thí điểm.

Đó là minh họa về cách thông báo **điều được biết, điều sẽ thử và tiêu chí đánh giá**, không hứa công cụ mới trước khi có bằng chứng.

## 18. Bảng tiêu chí tổng hợp để thiết kế danh mục hành trình IDP

Bảng dưới là **khung tham khảo** cho workshop giữa developer, platform, SRE, security và product owner. Mỗi hàng cần bổ sung phạm vi đủ điều kiện và tiêu chí xác minh thật trước khi dùng.

| Hành trình | Task completion khi nào? | Self-service khi nào? | Primary metric | Guardrail thiết yếu |
| --- | --- | --- | --- | --- |
| **Tạo service mới** | Deploy được, có owner, policy checks và log/metrics | Người dùng tự tạo, không phải nhờ thao tác ngoài luồng | Time to first verified deploy, completion | Quyền, owner, CI/policy, tài nguyên dở |
| **Cấp tài nguyên** | Workload dùng được resource đúng profile | Quy trình chuẩn tự chạy trong quota được phép | Request-to-usable, self-service rate | Quota, data policy, IAM, audit, orphan resources |
| **Triển khai phiên bản** | Version mục tiêu đã rollout và xác minh | Chủ service tự phát hành theo quyền và guardrail | Verified deployment success, lead time | Regression, quyền, audit, rollback |
| **Tìm owner/runbook** | Tìm đúng người và liên kết có thể sử dụng | Không cần hỏi nhiều nhóm | Verified find success, time to answer | Metadata accuracy, quyền xem |
| **Tự chẩn đoán lỗi** | Tự phục hồi hoặc chuyển đến đúng owner an toàn | Tự phục hồi trong phạm vi quyền | Self-recovery, time to action | Không bypass policy, retry an toàn |
| **Onboard brownfield** | Capability trong scope được xác minh, service tiếp tục ổn định | Owner tự hoàn tất phần không cần change approval đặc biệt | Scope adoption success, support effort | Compatibility, không đổi ngoài scope |
| **Nâng cấp runtime** | Version mới chạy đúng, phục hồi có phương án | Những bước đủ điều kiện tự động và có trạng thái | Successful upgrades, regression, time to verify | Data integrity, recovery, SLO |
| **Thu hồi tài nguyên** | Tài nguyên/quyền được thu hồi an toàn theo retention | Owner tự yêu cầu và xác minh qua workflow chuẩn | Verified retirement, orphan resource rate | Không xóa dữ liệu sai, audit, consumer dependencies |

### 18.1. Không phải metric nào cũng là mục tiêu tăng tối đa

Nhiều lượt deploy hoặc nhiều service được tạo không tự động là tốt: có thể phản ánh rework hoặc kiến trúc phân mảnh. Tương tự, **số lần rollback bằng 0** không chắc tốt nếu hệ thống không có khả năng rollback hoặc không đo được lỗi. Cần ưu tiên **khả năng hoàn tất có chất lượng và phục hồi an toàn**.

### 18.2. Khi nào cần tách hai hành trình?

Nếu **điều kiện hoàn tất, rủi ro, quyền hoặc người chịu trách nhiệm** khác đáng kể, nên tách. Ví dụ:

- Staging deployment không yêu cầu cùng approval với production.
- Database staging profile nhỏ khác production có dữ liệu nhạy cảm.
- Catalog-only adoption khác migration runtime.
- Rollback phiên bản code khác restore dữ liệu.
- Tạo service mới khác thay đổi hệ thống có consumer đang hoạt động.

Hai hành trình có thể dùng chung API, policy engine, template và telemetry, nhưng **không cần dùng một target giống hệt nhau**.

### 18.3. Khi nào cần xem cả chuỗi hành trình?

Một developer có thể tạo service, xin database rồi deploy. Đội platform có thể đo từng hành trình để chẩn đoán, nhưng người dùng chỉ có kết quả khi **tất cả phần thiết yếu nối với nhau**.

Vì thế ngoài metric riêng, có thể đo **composite journey** như “tạo HTTP API có database staging dùng được”. Khi báo cáo composite, nêu đầy đủ tiêu chí và không cộng tỷ lệ hoàn tất của các bước như thể độc lập; phải đếm **các case đầu cuối thực sự đạt mọi điều kiện**.

## 19. Tình huống thực hành: bộ scorecard cho một IDP đang được thí điểm

### 19.1. Bối cảnh giả định

Một tổ chức cung cấp ba luồng tự phục vụ:

1. Khởi tạo HTTP API staging từ template.
2. Cấp database PostgreSQL staging profile chuẩn.
3. Đăng ký service production hiện có vào catalog, chỉ trong phạm vi metadata.

Đội platform đang báo cáo số “request thành công” trên dashboard, nhưng nhiều developer vẫn gửi ticket vì không thấy endpoint, chưa kết nối được database hoặc không tin dữ liệu owner.

### 19.2. Bước một: viết kết quả người dùng

| Luồng | Người dùng muốn có | Kết quả không được dùng thay thế |
| --- | --- | --- |
| HTTP API | Service chạy staging, có owner và observability | Repository được tạo |
| Database | Workload kết nối được tài nguyên đúng quyền/quota | Provisioner báo “done” |
| Catalog adoption | Tìm đúng owner/runbook của service đang chạy, không thay runtime | Một entry đã được import |

### 19.3. Bước hai: chọn bằng chứng xác minh

- **HTTP API:** service catalog entry đúng owner, CI/test/policy run, deployment state, kiểm tra endpoint và link telemetry.
- **Database:** request/attempt ID, policy decision, provisioning state, kiểm thử kết nối qua identity phù hợp và inventory.
- **Catalog:** metadata reconciliation, xác nhận từ owner có trách nhiệm, usability test tìm đúng service/runbook, log không thay deployment ngoài scope.

### 19.4. Bước ba: đặt metric và guardrail

| Hành trình | Primary metric | Secondary | Guardrail |
| --- | --- | --- | --- |
| HTTP API | Completion đã xác minh; P90 time to first deploy | Retry, support/case, first-pass success | Owner/policy/telemetry đầy đủ |
| Database | Request-to-usable; self-service completion | Thời gian chờ, blocked reasons, cleanup | Quyền/quota, audit, orphan resource |
| Catalog | Verified owner find success; adoption completion by scope | Metadata conflicts, thời gian tìm | Không thay runtime, không lộ thông tin ngoài quyền |

Nếu số liệu đầu vào yếu, bước đầu tiên có thể là **sửa contract và instrument event**, chưa đặt target số học. Một mục tiêu mà không xác định được người dùng có hoàn tất hay không sẽ khuyến khích đo phần dễ thay vì phần quan trọng.

### 19.5. Bước bốn: quyết định sau một pilot

Những quan sát giả định:

- HTTP API có tỷ lệ repository created cao nhưng verified deploy thấp do quyền staging.
- Database provisioned nhanh nhưng connection verification thường lỗi do cấu hình secret.
- Catalog bao phủ nhiều service nhưng người trực vẫn phải nhắn chat vì metadata owner chưa có quy trình cập nhật.

Ba hành trình cần **ba cải tiến khác nhau**:

1. Kiểm tra quyền sớm, hiển thị hướng sửa và kiểm tra end-to-end cho golden path tạo service.
2. Cung cấp secret reference/cấu hình kết nối an toàn theo profile và kiểm thử dùng được.
3. Xác lập nguồn ownership có trách nhiệm, đối soát catalog và đo tác vụ tìm đúng owner.

Không có bằng chứng rằng chỉ cài thêm một portal mới sẽ giải quyết cả ba. Giá trị là tạo ra những outcome có thể đo theo công việc thật.

## 20. Bài tập workshop: thiết kế hợp đồng thành công cho từng hành trình

**Vai trò tham gia:** một số developer trực tiếp sử dụng, đại diện platform engineering, service owner, SRE và security theo rủi ro của tác vụ.

### 20.1. Phần A — Mô tả hành trình

Chọn **hai công việc** có bối cảnh khác nhau, ví dụ tạo API staging và tiếp nhận service production vào catalog.

1. Viết câu JTBD, người dùng mục tiêu và trigger.
2. Nêu **eligibility**: workload, quyền, quota, môi trường, dữ liệu và điều kiện hỗ trợ.
3. Ghi **mốc bắt đầu** có thể phát event.
4. Vẽ các bước và nhánh chờ/lỗi/retry.
5. Nêu **mốc hoàn tất đã xác minh**; phân biệt technical success với task success.
6. Xác định một người/hệ thống có thẩm quyền chứng minh từng tiêu chí.
7. Ghi đường ngoại lệ và các trạng thái không thể hoàn tất trong scope.

### 20.2. Phần B — Viết tiêu chí kiểm thử

Với mỗi hành trình, soạn ít nhất:

- Hai điều kiện chức năng khi thành công.
- Một trường hợp quyền/quota/policy không cho phép.
- Một trường hợp bất đồng bộ chờ hoặc lỗi giữa chừng.
- Một tiêu chí về hỗ trợ tự phục hồi hoặc safe escalation.
- Một điều kiện bảo vệ không được đánh đổi.
- Một tiêu chí đảm bảo người dùng biết **đầu ra đang ở đâu và phải làm gì tiếp**.

Ví dụ cho catalog-only adoption:

> Khi owner được xác minh và yêu cầu đăng ký hợp lệ, service xuất hiện đúng ID với liên kết runbook đang dùng. Việc đăng ký không được thay đổi deployment hiện tại. Nếu có xung đột owner, workflow dừng và yêu cầu xác minh thay vì ghi đè tự động.

### 20.3. Phần C — Thiết kế đo lường

Điền mẫu:

| Mục | Hành trình 1 | Hành trình 2 |
| --- | --- | --- |
| Cohort đủ điều kiện | ... | ... |
| Start event | ... | ... |
| Completion event sau verification | ... | ... |
| Cách nối case qua nhiều hệ thống | ... | ... |
| Dấu hiệu cần hỗ trợ thủ công | ... | ... |
| Trạng thái blocked/failed/cancelled | ... | ... |
| Primary metric | ... | ... |
| Secondary metric | ... | ... |
| Guardrail không được vi phạm | ... | ... |
| Baseline và nguồn dữ liệu | ... | ... |
| Target/điều kiện quyết định pilot | ... | ... |
| Owner đo lường và kiểm tra định kỳ | ... | ... |

Các dấu ba chấm là **chỗ cần thu thập và định nghĩa**, không phải số liệu đã có.

### 20.4. Phần D — Phân tích một báo cáo dễ gây hiểu sai

Giả sử dashboard ghi:

| Metric kỹ thuật | Giá trị giả định |
| --- | ---: |
| Tạo repository thành công | 98% |
| Provisioner job thành công | 96% |
| Pipeline xanh | 94% |

Hỏi:

1. Ba tỷ lệ có cùng cohort, thời gian và loại job không?
2. Người dùng có deploy được service, kết nối database và biết owner không?
3. Những case thất bại/đang mở và retry đã được xử lý thế nào?
4. Có thể **nhân ba tỷ lệ** để ra completion đầu cuối không? **Không**, trừ khi có mô hình xác suất và điều kiện rất cụ thể; cách đúng là nối các case và kiểm tra kết quả thật.
5. Những chỉ số guardrail nào có thể đang bị che?
6. Cần thêm event nào trước khi công bố thành công của self-service?

Mục tiêu là không bị đánh lừa bởi **các chỉ số thành công từng bước** khi chính công việc người dùng vẫn chưa hoàn tất.

### 20.5. Câu hỏi tự kiểm tra

1. Khác biệt giữa technical success, task success và self-service completion là gì?
2. Vì sao API trả 202 Accepted không thể phát ngay journey_completed?
3. Với yêu cầu database bị từ chối đúng policy, đâu là kết quả của policy engine và đâu là kết quả của JTBD?
4. Vì sao một job phải có case ID riêng, khác request ID và attempt ID?
5. Nếu P90 của completed cases giảm nhưng abandonment tăng, nên làm gì trước khi tuyên bố cải thiện?
6. Vì sao số lượt tìm kiếm catalog không thay thế tỷ lệ tìm **đúng owner**?
7. Khi nào cần tách staging và production thành hai hành trình có target riêng?
8. Tại sao rollback một thay đổi dữ liệu có thể cần acceptance criteria khác rollback code?
9. Làm sao bảo đảm tiêu chí hoàn tất brownfield phản ánh **scope adoption** thay vì một nhãn migrated mơ hồ?
10. Nếu portal completion tăng nhưng platform on-call tăng số giờ hỗ trợ, nên đánh giá thành công tổng thể ra sao?
11. Metric nào giúp biết một golden path được dùng nhiều vì **phù hợp** chứ không chỉ vì bị ép?
12. Tại sao guardrail bắt buộc không nên được bù trừ bằng điểm tốc độ?

## 21. Checklist trước khi công bố một hành trình “tự phục vụ thành công”

- [ ] Có **JTBD, đối tượng, trigger và kết quả cuối** rõ ràng.
- [ ] Định nghĩa rõ **điều kiện đủ**, loại workload/môi trường/quyền và các trường hợp ngoại lệ.
- [ ] Có **start event và verification event** theo cùng case ID.
- [ ] Technical success được tách khỏi **task completion và self-service completion**.
- [ ] Kết quả hoàn tất được kiểm tra bằng **điều kiện dùng được**, không chỉ trạng thái UI/API.
- [ ] Người dùng biết **trạng thái, đầu ra, bước tiếp theo và đường hỗ trợ**.
- [ ] Các nhánh **failed, blocked, denied, retry, cancelled, abandoned, in-progress** được phân loại.
- [ ] Có contract idempotency/retry, cleanup hoặc rollback khi công việc tạo tài nguyên/thay đổi hệ thống.
- [ ] Các mốc và chỉ số có **nguồn dữ liệu, version và owner duy trì**.
- [ ] Event có thể nối qua portal, CLI, API, CI/CD, catalog và provisioning khi hành trình đi qua chúng.
- [ ] Không đếm request/attempt thành job mới; có quy tắc xử lý event trùng và đến muộn.
- [ ] Có **mẫu số, cửa sổ theo dõi, cách xử lý case đang mở và độ tin cậy dữ liệu** được công bố.
- [ ] Metric chính đo **outcome đầu cuối**; metric phụ hỗ trợ chẩn đoán.
- [ ] Mỗi mục tiêu số học có **baseline và giả thuyết cải tiến**, không đặt số tùy tiện.
- [ ] Có **guardrail** về quyền, quota, dữ liệu, audit, owner, reliability và vận hành phù hợp.
- [ ] Đã xem **tải hỗ trợ chuyển sang platform/SRE/security** và chi phí vòng đời, không chỉ thao tác developer.
- [ ] Đã kiểm tra bằng **quan sát tác vụ và phản hồi người dùng**, gồm cả non-user và case thất bại.
- [ ] Chỉ số theo cohort không đánh đồng service mới với brownfield hoặc staging với production.
- [ ] Với brownfield, tiêu chí nêu **scope adoption/migration và compatibility**, không yêu cầu chuyển đổi toàn bộ khi không cần.
- [ ] Có **quyết định sau pilot**: giữ, sửa, mở rộng, thu hẹp hoặc dừng, kèm lý do.
- [ ] Kết quả được chia sẻ lại với người dùng, không dùng telemetry làm thước đo xếp hạng nhân viên.

## 22. Kết luận ứng dụng

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, tiêu chí thành công cho self-service phải bắt đầu từ **công việc người dùng muốn hoàn thành**. Golden path tạo service chỉ thành công khi service thực sự deploy và được quan sát; API cấp tài nguyên chỉ thành công ở cấp job khi workload sử dụng được tài nguyên đúng policy; pipeline chỉ hoàn tất khi phiên bản mục tiêu đã được xác minh; catalog chỉ hữu ích khi thông tin owner/runbook đúng và có thể hành động; brownfield adoption chỉ thành công theo **scope** đã thỏa thuận mà không làm gián đoạn những ràng buộc cần bảo toàn.

Các tiêu chí phải ghép **kết quả chức năng, mức tự chủ, thời gian, khả năng phục hồi và chính sách bảo vệ**. Dữ liệu sự kiện cần nối cùng một công việc từ bắt đầu đến xác minh cuối, đồng thời giữ những case lỗi, chờ, bỏ dở và ngoại lệ trong bức tranh đo lường. Sau cùng, IDP được đánh giá như **một sản phẩm nội bộ** bằng sự cải thiện thực tế của developer cùng độ tin cậy và chi phí vận hành của tổ chức, không phải bằng số tính năng đã phát hành hoặc số thao tác trả về “Success”.

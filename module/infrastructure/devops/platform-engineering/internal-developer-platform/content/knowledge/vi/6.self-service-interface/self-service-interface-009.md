# Giữ giao diện dễ truy cập và dùng được cho nhiều nhóm kỹ năng

## 1. Vì sao giao diện IDP phải phục vụ nhiều cách làm việc?

Một **Internal Developer Platform (IDP)** được xây dựng để giảm công sức tạo dịch vụ, cấp tài nguyên và triển khai ứng dụng. Tuy nhiên, nếu chỉ những kỹ sư quen Kubernetes, Terraform hay cloud console mới có thể dùng thành thạo, nền tảng chưa thực sự đạt mục tiêu **tự phục vụ**.

Hãy xét cùng một nhiệm vụ: "Cấp một database cho dịch vụ `orders-api` ở staging".

- **Developer mới vào tổ chức** biết database dùng để làm gì nhưng chưa biết kiến trúc cloud nội bộ, tên cluster hay quota.
- **Developer giàu kinh nghiệm** muốn hoàn thành bằng vài lệnh CLI hoặc một manifest lưu trong repository, không muốn đi qua nhiều màn hình giải thích.
- **Người chủ yếu làm ứng dụng** hiểu dữ liệu và kết nối nhưng không muốn quyết định IAM, subnet hay backup controller.
- **SRE/platform engineer** cần xem plan, trạng thái, diagnostic và ảnh hưởng để điều tra hoặc review.
- **Người dùng bàn phím, screen reader, phóng to màn hình hoặc có hạn chế vận động/thị giác** cần mọi chức năng quan trọng có thể nhận biết và thao tác, không phụ thuộc vào chuột, màu sắc hay hiệu ứng.
- **Người sử dụng CLI trong CI hoặc đường truyền chậm** cần phản hồi bền vững, thao tác có thể tiếp tục và output máy đọc được.

Tất cả đều có một nhu cầu nghiệp vụ tương tự, nhưng **bối cảnh, trình độ chuyên môn, công cụ quen thuộc và điều kiện tiếp cận khác nhau**. Một IDP tốt không bắt họ học mọi chi tiết triển khai trước khi hoàn thành tác vụ, cũng không giới hạn người thành thạo vào một wizard quá chậm.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là **sản phẩm nội bộ** hỗ trợ lập trình viên tự tạo service, cấp tài nguyên và triển khai qua các *golden paths*, kết hợp service catalog, template, self-service API, policy, vận hành và đo trải nghiệm developer. Vì thế, **tính dễ truy cập (accessibility)** và **khả năng sử dụng (usability)** phải là thuộc tính thiết kế của toàn hành trình, không phải vài tinh chỉnh giao diện ở cuối dự án.

**Nguyên tắc:** giữ **cùng khả năng, cùng quy tắc và cùng sự thật vận hành**, nhưng cho phép nhiều cách tiếp cận phù hợp trình độ và nhu cầu của người dùng.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt accessibility, usability, learnability và hiệu quả thao tác trong IDP.
2. Thiết kế portal đơn giản cho tác vụ phổ biến nhưng không cản trở người dùng thành thạo.
3. Áp dụng các nguyên tắc trợ năng vào form, catalog, workflow, plan và trang trạng thái.
4. Thiết kế trải nghiệm nhất quán giữa portal, CLI, API và Git mà không ép tất cả kênh giống nhau.
5. Thiết lập kiểm thử, tiêu chí chấp nhận và phép đo DX cho những nhóm người dùng khác nhau.
6. Nhận diện anti-pattern: giao diện chỉ dùng chuột, lỗi chỉ báo bằng màu, tài liệu quá kỹ thuật, lựa chọn nâng cao không kiểm soát và trạng thái không thể tìm lại.

## 2. "Dễ truy cập" và "dễ dùng" không đồng nghĩa

Các khái niệm có liên hệ nhưng giải quyết những rào cản khác nhau.

| Thuộc tính | Câu hỏi đánh giá | Ví dụ trong IDP |
| --- | --- | --- |
| **Accessibility** | Người dùng với năng lực, thiết bị hoặc công nghệ hỗ trợ khác nhau có tiếp cận chức năng được không? | Dùng bàn phím để chọn service, screen reader biết lỗi field |
| **Usability** | Người dùng có hoàn thành tác vụ đúng, dễ và ít sai không? | Tạo DB đúng profile, hiểu tác động, không phải nhờ platform |
| **Learnability** | Người mới có hiểu cách làm sau một lượng hướng dẫn hợp lý không? | Form hỏi nhu cầu thay vì tham số cloud |
| **Efficiency** | Người thành thạo có thao tác nhanh, ít lặp lại không? | CLI/manifest và khả năng tái sử dụng cấu hình |
| **Discoverability** | Người dùng có tìm được chức năng, trạng thái và trợ giúp không? | Service catalog có nút "Thêm database", links vận hành |
| **Consistency** | Cùng hành động có ý nghĩa và guardrail giống nhau không? | Profile và quyền nhất quán qua portal/API/CLI |
| **Recoverability** | Khi lỗi hoặc gián đoạn, người dùng có tự sửa/tiếp tục không? | Giữ input, operation ID và hướng phục hồi |

Một trang dùng bàn phím hoàn hảo vẫn có thể **khó dùng** nếu form bắt developer nhập tên subnet. Ngược lại, form ngắn với nhãn rõ vẫn **không accessible** nếu nút Submit chỉ kích hoạt bằng chuột hoặc thông báo lỗi không tới screen reader.

### Không đánh đồng nhóm kỹ năng với năng lực cá nhân

Một người có kinh nghiệm backend có thể mới hoàn toàn với nền tảng của tổ chức. Một SRE có thể chỉ lần đầu dùng một capability dữ liệu. Một developer dùng screen reader vẫn có thể là chuyên gia CLI. Vì vậy:

- Không dựa vào chức danh để mặc định ẩn quyền truy cập chức năng.
- Không xem người mới cần wizard là "ít giỏi".
- Không tự động hiện quá nhiều lựa chọn nâng cao chỉ vì user có role admin.
- Không cho rằng có kinh nghiệm đồng nghĩa không cần mô tả rủi ro và thông báo trạng thái.
- Không suy đoán nhu cầu trợ năng từ danh tính hoặc hồ sơ người dùng.

**Thiết kế theo nhiệm vụ, mức độ quen thuộc với capability và điều kiện sử dụng**, không theo nhãn cố định gắn cho con người.

## 3. Xác định các nhóm hành trình cần hỗ trợ

Trước khi vẽ form, nhóm platform cần hiểu **ai đang hoàn thành việc gì** và bước nào gây khó.

| Hành trình | Nhu cầu chính | Hỗ trợ cần thiết |
| --- | --- | --- |
| Developer lần đầu tạo service | Tìm template phù hợp, hiểu output và chuẩn tổ chức | Guided flow, ví dụ, thuật ngữ gần công việc |
| Developer thường xuyên cấp môi trường thử | Hoàn thành nhanh, tái dùng cấu hình | Defaults, clone request, CLI, TTL rõ |
| Developer triển khai production | Hiểu quyền, policy, blast radius, review | Preview, checklist tác động, PR và approvals |
| Developer điều tra lỗi | Tìm operation, đúng log/trace, runbook và hỗ trợ | Deep links, mã lỗi, trạng thái bền vững |
| Platform operator | Chẩn đoán và phục hồi qua nhiều resource | Chi tiết kỹ thuật có phân quyền, audit |
| CI automation | Gửi yêu cầu và chờ kết quả có thể kiểm tra | Schema/API/CLI ổn định, exit codes, idempotency |
| Người dùng công nghệ hỗ trợ | Truy cập đầy đủ mọi bước và trạng thái | Semantic labels, keyboard, focus, live announcements |
| Người dùng đường truyền chậm hoặc màn hình nhỏ | Không mất công việc, nội dung gọn và phản hồi rõ | Tải theo nhu cầu, resume, responsive/reflow |

Đây là những **bối cảnh sử dụng**, có thể chồng lấp. Một người có thể sử dụng portal hướng dẫn cho capability mới và CLI cho capability quen thuộc.

### Nghiên cứu bằng tác vụ thật

Thay vì chỉ hỏi "UI có dễ dùng không?", quan sát cách người dùng thực hiện một công việc cụ thể:

1. Tìm nơi yêu cầu database cho một service.
2. Chọn owner, môi trường, phân loại dữ liệu và profile phù hợp.
3. Hiểu yêu cầu nào có thể tự áp dụng, yêu cầu nào cần review.
4. Kiểm tra tác động/chi phí trước khi xác nhận.
5. Tìm lại operation khi đã đóng tab.
6. Xử lý lỗi quota hoặc điều kiện policy.
7. Chuyển từ portal sang CLI hoặc Git mà không mất ngữ cảnh.

Đo kết quả, các điểm phải tra cứu, số lỗi và mức hiểu rủi ro. Với thử nghiệm trợ năng, cần người sử dụng thực tế công nghệ hỗ trợ phù hợp; chạy công cụ quét tự động **không thay thế trải nghiệm người dùng**.

## 4. Nguyên tắc kiến trúc: một capability contract, nhiều cách tương tác

Muốn hỗ trợ cả người mới và người thành thạo, hãy tách **mô hình miền** khỏi **cách trình bày**.

~~~mermaid
flowchart TD
    Intent["Developer intent"] --> Contract["Capability request contract"]
    Portal["Portal guided UI"] --> Contract
    CLI["CLI / scripts"] --> Contract
    Git["Git manifest / PR"] --> Contract
    APIClient["API clients"] --> Contract
    Contract --> Schema["Schema & normalization"]
    Schema --> Policy["Identity, policy, quota, approval"]
    Policy --> Plan["Plan / preview"]
    Plan --> Workflow["Provisioning / deploy"]
    Workflow --> State["Operation + resource status"]
    State --> Portal
    State --> CLI
    State --> Git
    State --> APIClient
~~~

Cùng một capability "managed relational database" có thể được yêu cầu bằng form, CLI hay Git. Nền tảng phải giữ thống nhất:

- **Tên capability và ngữ nghĩa input**: `size: standard` không đổi nghĩa theo kênh.
- **Giá trị mặc định**: backend quyết định hoặc công bố rõ; UI không tự tạo default khác.
- **Validation và policy**: backend kiểm tra quyền/quota/guardrail cho mọi kênh.
- **Operation state**: request accepted khác resource READY.
- **Error codes và next actions**: có thể hiện khác hình thức nhưng cùng nguyên nhân.
- **Lifecycle**: chỉnh sửa, thu hồi, backup, TTL và ownership.
- **Audit**: actor, request, review và kết quả bất kể kênh.

**Accessibility không có nghĩa mọi thứ phải làm trong portal**; nhưng cũng **không được yêu cầu dùng CLI** để hoàn thành một bước thiết yếu mà portal quảng bá là hỗ trợ end-to-end, nếu đối tượng của portal cần khả năng đó.

## 5. Bắt đầu từ ngôn ngữ công việc, không phải danh sách thông số hạ tầng

Người lần đầu dùng IDP không nên phải biết `subnet ID`, `Terraform workspace`, `security group ID`, `chart values` để nói "Tôi cần database cho ứng dụng".

### So sánh hai biểu mẫu

| Form nặng chi tiết triển khai | Form theo capability |
| --- | --- |
| Chọn cloud project và VPC ID | Chọn service sở hữu tài nguyên |
| Nhập instance family và storage class | Chọn quy mô theo mô tả workload |
| Chọn network policy IDs | Chọn những service được phép kết nối |
| Chọn backup schedule expression | Chọn mức giữ sao lưu/mục tiêu phục hồi đã hỗ trợ |
| Chọn Helm/Terraform module version | Chọn capability/template version được hỗ trợ |
| Tự mở dashboard để biết kết quả | Nhận operation ID và trạng thái READY theo hợp đồng |

Form theo capability vẫn cho xem **những gì sẽ tạo, quyền, chi phí và rủi ro** ở bước preview. Giảm kiến thức cần nhập không được đánh đổi bằng việc che giấu tác động.

### Cách đặt nhãn có ích

**Kém:** "StorageClass", "IRSA Role ARN", "Node Selector".

**Tốt hơn ở guided flow:** "Dung lượng lưu trữ dự kiến", "Dịch vụ được phép truy cập", "Yêu cầu về tính sẵn sàng".

Khi cần chuyên môn, hiển thị tên kỹ thuật trong phần chi tiết hoặc tài liệu tham chiếu. Mục đích là **giảm gánh nặng dịch thuật trong đầu người dùng**, không xóa thông tin chuyên môn có giá trị.

## 6. Progressive disclosure: đơn giản mặc định, sâu khi cần

*Progressive disclosure* là cung cấp trước các lựa chọn cần thiết và mở thêm chi tiết khi nhiệm vụ đòi hỏi, không phải giấu chức năng khỏi một nhóm người dùng.

Một mô hình ba lớp:

1. **Guided path:** các trường cần cho use case phổ biến, giá trị mặc định an toàn, trợ giúp tại chỗ.
2. **Advanced options:** những lựa chọn hợp lệ tác động đến hiệu năng, vận hành hoặc tương thích, có giải thích hệ quả.
3. **Exception path:** nhu cầu vượt golden path, có quy trình thẩm định/approval thay vì một checkbox tùy ý.

Ví dụ cùng một tác vụ tạo database:

| Trình độ quen thuộc với capability | Lựa chọn được thấy | Cơ chế hỗ trợ |
| --- | --- | --- |
| Lần đầu | Service, environment, data class, size profile, backup tier | Nhãn dễ hiểu, ví dụ, preview |
| Thường dùng | Tất cả phần trên cùng khả năng tái sử dụng cấu hình | Recent values, CLI/export manifest |
| Cần tối ưu sâu | Version được hỗ trợ, recovery target, thông số workload nâng cao | Mở Advanced, giới hạn và policy rõ |
| Ngoài profile | Gửi yêu cầu workload đặc biệt | Review kèm dữ liệu đo và business need |

**Không nên** có một form hoàn toàn khác với chính sách bảo mật khác nhau cho novice và expert. Chính sách là trách nhiệm của backend, không phụ thuộc việc user có bấm "Advanced" hay không.

### Bẫy thiết kế

- Ẩn **chi phí production, backup, khả năng mất dữ liệu hoặc cấp quyền** dưới Advanced.
- Dùng quá nhiều wizard step khiến chuyên gia phải click liên tục cho tác vụ lặp.
- Để giá trị từ trường nâng cao đã bị ẩn vẫn được gửi lên backend gây hiệu ứng bất ngờ.
- Cho phép expert bypass quota/policy chỉ vì chọn "expert mode".
- Lưu chế độ hiển thị thành **quyền** hoặc assumption về năng lực người dùng.

Chế độ chỉ ảnh hưởng **cách trình bày**, không phải những gì người dùng được phép yêu cầu.

## 7. Tạo đường tắt mà không tạo hai hệ thống khác nhau

Hiệu quả cho người thành thạo quan trọng không kém khả năng học của người mới. Một IDP có thể cung cấp:

- **Quick actions** từ service catalog: "Deploy staging", "Tạo preview", "Thêm database".
- **Recent requests / clone request** sau khi kiểm tra lại quyền, policy và tham chiếu.
- **Saved templates** hoặc cấu hình có version, không chứa secret.
- **CLI** với input file có thể review và đưa vào CI.
- **API** để automation và hệ thống nội bộ tích hợp.
- **GitOps PR** cho thay đổi khai báo cần code review và lịch sử rõ.
- **Keyboard shortcuts** có hỗ trợ khám phá và không xung đột với công nghệ hỗ trợ.
- **Copy equivalent command/manifest** từ form để tái sử dụng cùng intent.

Với các thao tác có tác động lớn, quick action vẫn phải có preview/approval tương ứng. "Ít click" không được đồng nghĩa "bỏ qua kiểm tra rủi ro".

### Ví dụ manifest chung

~~~yaml
# Minh họa capability contract, không phải schema của sản phẩm cụ thể
apiVersion: idp.example.internal/v1
kind: CapabilityRequest
metadata:
  name: orders-db
spec:
  capability: managed-relational-database
  capabilityVersion: v1
  serviceRef: team-commerce/orders-api
  environment: staging
  intent:
    workload: transactional
    dataClass: internal
    size: standard
  lifecycle:
    purpose: persistent
~~~

Portal có thể tạo payload tương đương, CLI nhận file này, Git lưu manifest được review. Những giá trị như `standard` hoặc `internal` cần có định nghĩa ổn định trong catalog; không được diễn giải khác nhau theo kênh.

## 8. Khung trợ năng: thiết kế ngay từ đầu, không chỉ quét sau khi xong

Với giao diện web, **WCAG** là khung tham chiếu quan trọng để đánh giá khả năng nhận biết, vận hành, hiểu và tương thích với công nghệ hỗ trợ. Đội IDP nên chọn mục tiêu kiểm thử rõ ràng, chẳng hạn **WCAG 2.2 mức AA** khi phù hợp yêu cầu tổ chức, và xác định cách nghiệm thu từng hành trình thay vì chỉ tuyên bố "đạt chuẩn" sau một lần chạy scanner.

Bốn nhóm nguyên tắc thường được tóm tắt là:

| Nguyên tắc | Câu hỏi trong IDP | Ví dụ |
| --- | --- | --- |
| **Perceivable — Nhận biết được** | Thông tin về trạng thái, lỗi, quyền và chi phí có truyền qua nhiều cách không? | Không chỉ dùng màu xanh/đỏ, có nhãn văn bản |
| **Operable — Thao tác được** | Người dùng có làm mọi bước bằng bàn phím/công cụ hỗ trợ không? | Chọn template, mở modal, submit, xem timeline |
| **Understandable — Hiểu được** | Cấu trúc, nhãn, hướng dẫn và lỗi có rõ ràng, dự đoán được không? | "Chờ phê duyệt" khác "Thất bại" |
| **Robust — Tương thích** | Thành phần có semantic chuẩn, hoạt động với assistive tech và trình duyệt? | Button thật, label gắn input, trạng thái ARIA phù hợp |

Các nguyên tắc này quan trọng ở cả **trang khám phá catalog, form, plan, approval, operation status, dashboard và hỗ trợ**. Nếu form accessible nhưng modal xác nhận hoặc trang lỗi không dùng được, hành trình vẫn bị chặn.

### Đặt mục tiêu kiểm thử theo chức năng, không chỉ theo màn hình

Với hành trình tạo database, cần chắc rằng user có thể:
- Chọn service và environment không dùng chuột.
- Nghe/đọc nhãn và mô tả quota, profile, dữ liệu.
- Nhận thông báo khi field không hợp lệ và biết nơi sửa.
- Hiểu preview quyền, chi phí và rủi ro.
- Xác nhận yêu cầu và nhận operation ID.
- Theo dõi trạng thái bất đồng bộ được cập nhật.
- Mở tài liệu/log/hỗ trợ theo ngữ cảnh khi cần.

Chỉ đạt điểm số accessibility tốt ở trang chủ portal chưa chứng minh các hành trình trên dùng được.

## 9. Semantic HTML và nhãn nhập liệu là nền tảng

Trình duyệt và screen reader hiểu **vai trò và quan hệ** của thành phần từ semantic HTML. Nên ưu tiên button, input, select, label, table và heading chuẩn trước khi tự tạo bằng nhiều `div` có JavaScript xử lý click.

Ví dụ một trường số có nhãn, mô tả và lỗi:

~~~html
<div class="field">
  <label for="storage-size">Dung lượng dự kiến (GiB)</label>
  <p id="storage-hint">
    Chọn từ 1 đến 100 GiB theo giới hạn profile staging.
  </p>

  <input
    id="storage-size"
    name="storageGiB"
    type="number"
    min="1"
    max="100"
    step="1"
    required
    aria-describedby="storage-hint storage-error"
    aria-invalid="true"
    value="-5"
  />

  <p id="storage-error">
    Dung lượng phải nằm trong khoảng 1–100 GiB.
  </p>
</div>
~~~

Đây là HTML **minh họa cho trạng thái có lỗi**. Khi field hợp lệ, giao diện phải cập nhật `aria-invalid` và nội dung/quan hệ lỗi tương ứng, không giữ trạng thái sai. Giá trị hiển thị, quy tắc và hint phải lấy từ capability schema hoặc backend contract.

### Những điểm cần tránh

- Placeholder thay cho label: placeholder biến mất khi gõ và có thể khó đọc.
- Input chỉ có biểu tượng không có tên có thể truy cập.
- Tự tạo nút bằng `<div onclick>` mà không có semantics/keyboard behavior.
- Dùng mọi thành phần `role="alert"` gây screen reader đọc liên tục từng phím gõ.
- Thay đổi vị trí/trường quá nhanh mà không thông báo các field phụ thuộc.
- Để lỗi chỉ trong tooltip xuất hiện khi hover chuột.

Với custom combobox/service picker, cần triển khai đúng **keyboard interaction, focus, label, expanded state và option semantics**; một native select khi đủ tính năng thường ít rủi ro hơn widget tự chế.

## 10. Điều hướng bằng bàn phím và quản lý focus

Một hành trình phải có thể hoàn thành mà không dùng chuột. Bài kiểm thử cơ bản: **rút chuột và thao tác chỉ bằng Tab, Shift+Tab, Enter, Space, phím mũi tên khi thích hợp và Escape với thành phần hỗ trợ**.

### Tình huống cần thử

| Thành phần | Hành vi kỳ vọng |
| --- | --- |
| Service catalog cards | Có link hoặc button thật, focus nhìn thấy |
| Search/filter | Focus và kết quả cập nhật có thể nhận biết |
| Chọn template/profile | Có thể chọn bằng keyboard theo loại control |
| Guided wizard | "Tiếp theo", "Quay lại", lỗi và progress dễ tìm |
| Modal xem preview | Focus đi vào vùng phù hợp, không chạy ra nền khi modal đang mở; đóng trả focus hợp lý |
| Form có lỗi | Summary dẫn tới field, focus không bị mất |
| Tab/accordion | Keyboard behavior theo pattern phù hợp, thông báo trạng thái mở/đóng |
| Timeline | Truy cập mọi mốc quan trọng, không yêu cầu hover |
| Tài liệu/log/support links | Link có nhãn và điều hướng được |
| Notification sau submit | Thông báo trạng thái, có đường tới operation ID |

**Focus visible** đặc biệt quan trọng khi giao diện có nhiều menu, drawer, tooltip và card. Tránh CSS vô hiệu hóa outline mà không có chỉ báo thay thế rõ ràng.

### Focus sau thao tác bất đồng bộ

Khi user bấm Submit:

- Không tự chuyển focus vào spinner mỗi lần cập nhật.
- Sau khi response thành công, dẫn focus hợp lý tới tiêu đề khu vực xác nhận hoặc trạng thái, thông báo operation ID.
- Nếu validation lỗi, đưa focus tới summary hoặc field đầu tiên theo quy ước.
- Nếu mở dialog yêu cầu xác nhận rủi ro, quản lý focus khi mở/đóng.
- Khi operation chuyển `RUNNING` → `VERIFYING`, thông báo không làm user mất vị trí đang đọc.
- Khi trạng thái lỗi cần hành động, đảm bảo thông điệp và link phục hồi có thể tìm được.

Mỗi control nên có mục tiêu và behavior nhất quán qua các lần sử dụng.

## 11. Thông báo lỗi và trạng thái mà công nghệ hỗ trợ nhận được

IDP chứa nhiều thông báo động: đang kiểm tra quota, chờ approval, provisioning, rollout, timeout, success và failure. Người dùng screen reader cần được biết những thay đổi quan trọng **mà không bị tấn công bằng chuỗi thông báo liên tục**.

### Trạng thái nào nên được phát thông báo?

| Sự kiện | Cách thông báo gợi ý |
| --- | --- |
| Bấm submit, đang gửi | Trạng thái "Đang gửi yêu cầu" gần nút hoặc vùng status |
| Validation field lỗi sau submit | Error summary rõ và field errors có quan hệ nhãn |
| Plan đã được tính | Trạng thái hoàn thành preview; focus/điều hướng phù hợp |
| Yêu cầu được nhận | "Đã tiếp nhận, operation ID...", không nói resource đã READY |
| Bước provisioning thông thường đổi | Có thể cập nhật vùng status một cách tiết chế |
| Operation bị chặn/lỗi | Thông báo nổi bật, tồn tại bền vững, link xử lý |
| Resource đạt READY | Thông báo dùng được, resource link/hướng dẫn |
| Kết nối cập nhật trạng thái bị đứt | "Chưa xác minh được trạng thái mới nhất", giữ timestamp |

`aria-live="polite"` có thể dùng cho thông báo tiến trình ít khẩn cấp; `role="alert"` thích hợp hơn cho các lỗi cần chú ý ngay nhưng không nên lạm dụng. Cách dùng cụ thể cần kiểm thử với screen reader và trình duyệt mục tiêu.

### Ví dụ vùng trạng thái

~~~html
<section aria-labelledby="operation-title">
  <h2 id="operation-title">Cấp database cho orders-api</h2>
  <p>Mã thao tác: <code>op-2042</code></p>

  <div role="status" aria-live="polite">
    Đang cấu hình quyền kết nối. Tài nguyên chưa sẵn sàng.
  </div>

  <a href="/operations/op-2042">Xem tiến trình đầy đủ</a>
</section>
~~~

Đoạn mã là **ví dụ tĩnh**; ứng dụng thực cần cập nhật DOM theo state và tránh để `role="status"` đọc lại toàn bộ timeline mỗi lần event tới. Khi event đến dồn dập, có thể thông báo các mốc chính hoặc nhóm cập nhật.

## 12. Tránh mã hóa trạng thái chỉ bằng màu, hình dạng hoặc hiệu ứng

Trong portal, màu thường dùng cho success/warning/error. Nhưng chỉ có chấm xanh/đỏ hoặc biểu đồ không nhãn sẽ gây khó cho nhiều người, đặc biệt khi độ tương phản thấp hoặc sử dụng màn hình đơn sắc.

**Luôn kết hợp nhiều tín hiệu:**

- Văn bản: `READY`, `WAITING_APPROVAL`, `FAILED`; giải thích ngắn.
- Icon có ý nghĩa khi hữu ích, nhưng có nhãn hỗ trợ.
- Màu nhất quán với mức nghiêm trọng, không làm tín hiệu duy nhất.
- Timestamp, nguồn và hướng hành động.
- Với biểu đồ metrics, có bảng hoặc mô tả số liệu cần thiết khi phù hợp.

Ví dụ tốt:

> **Chờ phê duyệt production.** Yêu cầu đã được ghi nhận nhưng chưa có thay đổi triển khai. Mở PR #42 để xem reviewer.

Ví dụ kém:

> 🔴

### Tương phản, kích thước và reflow

- Chọn mức tương phản đủ cho chữ và thành phần tương tác theo chuẩn đội đã cam kết.
- Đảm bảo focus indicator rõ khi dùng keyboard.
- Khi zoom hoặc tăng cỡ chữ, nội dung có thể reflow mà không che mất thao tác thiết yếu.
- Các nút quan trọng cần vùng bấm phù hợp, không đặt quá sát nhau.
- Tránh hình thức layout làm bảng plan bắt buộc cuộn ngang cả trang; khi dữ liệu lớn, có bảng cuộn cục bộ với tiêu đề ngữ cảnh và phương án đọc.
- Kiểm tra dark/light themes nếu IDP hỗ trợ; không giả định một theme tự động đáp ứng tương phản.

**Trợ năng không nên được kiểm tra bằng cảm giác chủ quan về màu đẹp**; cần so với mục tiêu rõ ràng và thử cả trạng thái focus, hover, disabled, error và selected.

## 13. Responsive và điều kiện sử dụng không lý tưởng

Developer có thể mở portal trên laptop màn hình nhỏ, trình duyệt chia đôi với IDE, kết nối chậm qua VPN hoặc thiết bị có phóng to lớn. "Responsive" không chỉ là mobile layout.

### Những tính năng cần giữ khi không gian hẹp

- Tên service, environment và action rõ ràng.
- Field labels và trợ giúp không bị cắt cụt mất nghĩa.
- Nút Submit/Back và trạng thái lỗi truy cập được.
- Preview quyền, chi phí và tác động không bị ẩn.
- Operation ID, status và deep link không mất.
- Bảng tài nguyên/diff có cơ chế xem chi tiết dùng được, không bắt cuộn hai chiều khó kiểm soát.

### Khi mạng chậm hoặc gián đoạn

- Thông báo đang tải/đang gửi rõ ràng, không để nút trông như bị hỏng.
- Không biến network timeout thành khẳng định request chưa được nhận.
- Có idempotency key cho thao tác tạo để tránh cấp trùng.
- Giữ form values khi validation/submit lỗi và có cách tìm operation từ backend.
- Cho xem timestamp lần cập nhật cuối nếu status API không truy cập được.
- Có đường quay lại đúng service/operation khi đăng nhập lại hoặc refresh.

Accessibility và resilience gặp nhau ở điểm này: **mất ngữ cảnh hoặc phản hồi mơ hồ là rào cản cho tất cả người dùng**, dù trình độ kỹ thuật đến đâu.

## 14. Dùng ngôn ngữ rõ, dự đoán được và không tạo rào cản thuật ngữ

Giao diện phục vụ nhiều nhóm chuyên môn không nhất thiết loại bỏ thuật ngữ kỹ thuật, mà phải **đặt thuật ngữ vào đúng mức cần thiết**.

### Quy tắc viết nội dung

1. Bắt đầu bằng hành động/kết quả người dùng muốn.
2. Nêu đối tượng và môi trường, tránh từ "nó", "cái này" mơ hồ.
3. Khi dùng thuật ngữ mới, có giải thích ngắn hoặc link tài liệu.
4. Dùng một thuật ngữ nhất quán cho cùng khái niệm qua các trang.
5. Dùng **error code ổn định** để kỹ sư tra cứu, nhưng lời nhắn dành cho người dùng phải dễ hiểu.
6. Phân biệt "Đã nhận", "Đang xử lý", "Chờ phê duyệt" và "Sẵn sàng".
7. Tài liệu hóa các chữ viết tắt quan trọng như RBAC, TTL, SLO, RPO, RTO.
8. Không viết "Bạn cấu hình sai" nếu lỗi do platform hoặc policy thay đổi.
9. Nêu **đường sửa** khi cảnh báo vấn đề: thay size, mở policy, retry, xin quyền.
10. Giữ nhãn CTA tương ứng với hậu quả sau click: "Tạo PR" khác "Áp dụng production".

### Ví dụ

**Không nên:** "Invalid TTL for ephemeral workload class."

**Nên:** "Môi trường preview dùng profile này chỉ được tồn tại tối đa 24 giờ. Hãy chọn thời hạn ngắn hơn hoặc đổi sang profile phù hợp. Mã lỗi: `TTL_POLICY_LIMIT`."

**Không nên:** "Provision succeeded."

**Nên:** "Đã tiếp nhận yêu cầu cấp database. Đang tạo tài nguyên; ứng dụng chưa thể kết nối. Mã thao tác: `op-2042`."

Có thể hiển thị chi tiết kỹ thuật trong phần mở rộng khi cần nhưng không bắt mọi developer đọc stack trace mới biết bước tiếp theo.

## 15. Trợ giúp theo ngữ cảnh thay vì bắt người dùng học trước toàn bộ nền tảng

Một người mới thường mắc kẹt không phải vì không có tài liệu, mà vì không biết **tài liệu nào dành cho quyết định hiện tại**.

| Điểm chạm | Trợ giúp phù hợp |
| --- | --- |
| Chọn capability | Khi nào nên dùng database, cache, queue, object storage |
| Chọn template | Mục đích, output, ví dụ service thực, hạn chế |
| Chọn profile | Dải nhu cầu tham khảo, chi phí dự kiến, khả năng tăng |
| Phân loại dữ liệu | Ví dụ nội bộ và liên kết chính sách xử lý dữ liệu |
| Chọn environment | Quyền, quota, approval, khác biệt dev/production |
| Lỗi validation | Lý do, field, giá trị hợp lệ, cách sửa |
| Chờ approval | Ai/nhóm nào cần duyệt, link PR |
| Provisioning FAILED | Failed step, runbook/log đúng ngữ cảnh |
| READY | Quickstart kết nối, dashboard, secret reference |
| Decommission | Backup/retention, phạm vi tác động và cleanup status |

Không nên hiển thị một nút "Docs" chung chung dẫn tới trang chủ trong mọi tình huống. Link nên có nhãn như **"Cách kết nối PostgreSQL từ service"**, **"Giới hạn quota staging"** hoặc **"Khắc phục lỗi binding"**.

### Tài liệu phục vụ nhiều mức độ

- **Quickstart:** một tác vụ phổ biến từ đầu đến kết quả.
- **How-to:** quy trình cụ thể như tăng quota, deploy canary, sửa binding.
- **Concept:** giải thích capability/profile/guardrail.
- **Reference:** schema, CLI/API, enums, error codes.
- **Runbook:** điều tra/khôi phục theo trạng thái và quyền.
- **Design rationale:** lý do nền tảng chọn một giới hạn hoặc golden path.

Tài liệu có owner, version và đường dẫn bền vững. Trợ giúp phải tương thích template/policy đang dùng, không mặc định trỏ sang tài liệu phiên bản khác.

## 16. Khi nào dùng wizard, khi nào dùng một trang, khi nào dùng CLI?

Không có một cấu trúc tối ưu cho mọi nhiệm vụ. Quyết định dựa trên **độ phức tạp và tần suất sử dụng**.

| Nhu cầu | Mẫu phù hợp | Điều cần lưu ý |
| --- | --- | --- |
| Tạo service lần đầu, nhiều khái niệm mới | Guided wizard theo kết quả | Cho phép Back, giữ input, nhãn bước, không che rủi ro |
| Đổi kích cỡ tài nguyên trong profile đã biết | Form ngắn + preview | Không bắt đi qua nhiều bước hướng dẫn |
| Cấp nhiều môi trường tương tự | Template/reusable configuration | Kiểm tra lại môi trường, quyền và quota |
| Automation trong CI | API/CLI/manifest | Output máy đọc được, idempotency, async status |
| Production rollout có rủi ro | PR/plan/review rõ ràng | Không rút ngắn bước kiểm tra vì user thành thạo |
| Điều tra lỗi | Timeline + contextual logs/runbook | Có deep link, quyền và correlation ID |

### Định nghĩa "ngắn" theo số quyết định cần thiết

Một wizard năm bước chỉ đáng giá khi người dùng hiểu rõ vì sao từng bước tồn tại. Nếu nhiều bước chỉ có một nút Next hoặc lặp lại nội dung không thay đổi, giao diện đang làm tăng thời gian mà không thêm sự an toàn.

Ngược lại, gom 40 trường kỹ thuật lên một trang không đồng nghĩa thân thiện với chuyên gia: họ vẫn phải tìm giá trị và chịu rủi ro nhập sai. Có thể cung cấp **profile** hoặc manifest với validation tốt hơn.

## 17. Cách trình bày lựa chọn có ảnh hưởng lớn

Một người thành thạo vẫn cần hiểu rủi ro. Những quyết định như **mở public endpoint**, **xóa database**, **cấp quyền IAM**, **thay đổi network** hoặc **tăng chi phí production** phải được mô tả trước khi xác nhận.

### Preview nên hiển thị

- **Actor/quyền hiệu lực:** ai đang yêu cầu, target nào, có cần approval?
- **Kết quả dự kiến:** tạo/sửa/xóa gì, trước và sau ra sao?
- **Chi phí:** baseline, delta, thời gian tính, giả định và khoản chưa tính.
- **Phạm vi tác động:** production, downstream services, data và khả năng downtime.
- **Policy:** pass/warn/block/requires-review rõ ràng.
- **Điều chưa chắc chắn:** capacity, pricing biến động, dependency chưa biết.
- **Hành động tiếp theo:** Apply, tạo PR, xin quyền hay chỉnh yêu cầu.

Những thông tin này phải **accessible**: có nhãn văn bản, thứ tự đọc hợp lý, bảng/cấu trúc hiểu được và không chỉ dựa vào biểu tượng warning.

### Xác nhận tương xứng rủi ro

Tạo preview env có TTL có thể xác nhận trực tiếp sau preview. Xóa database production có thể cần review và xác nhận ID cụ thể. Nhưng **checkbox "Tôi hiểu"** không thay thế guardrail, backup/retention hoặc authorization.

## 18. Lỗi, validation và phục hồi phải dùng được cho tất cả nhóm kỹ năng

Trải nghiệm không tốt khi lỗi chỉ hiện cuối trang, biến mất sau vài giây hoặc trả exception kỹ thuật không có hướng sửa.

### Bản đồ lỗi theo thời điểm

| Thời điểm | Loại kiểm tra/lỗi | Phản hồi nên có |
| --- | --- | --- |
| Đang nhập | Format, kiểu dữ liệu, giới hạn tĩnh | Gợi ý và lỗi cạnh field khi thích hợp |
| Rời field | Tên trùng, tham chiếu service, giá trị đã hoàn tất | Thông báo rõ và không làm mất focus |
| Bấm Next/Preview | Cross-field, policy, quota | Error summary, link field và cách sửa |
| Submit | Revalidation, quyền, plan cũ, idempotency | Giữ dữ liệu, nói request đã được nhận chưa |
| Approval | Review đang chờ/từ chối | Trạng thái, reviewer và đường bổ sung |
| Provision | Provider/dependency lỗi, partial failure | Operation ID, failed step, retry/cleanup |
| Runtime | Resource DEGRADED/UNAVAILABLE | Health, logs, runbook và support |

### Ví dụ thông báo lỗi có cấu trúc

~~~json
{
  "code": "QUOTA_EXCEEDED",
  "message": "Dung lượng yêu cầu vượt quota hiện còn của team.",
  "target": {
    "step": "capacity",
    "field": "spec.intent.storageGiB"
  },
  "context": {
    "requestedGiB": 20,
    "availableGiB": 10,
    "environment": "staging"
  },
  "severity": "error",
  "blocking": true,
  "nextActions": [
    {"id": "reduce-size", "label": "Giảm dung lượng"},
    {"id": "request-quota", "label": "Yêu cầu tăng quota"}
  ],
  "requestId": "req-2042"
}
~~~

Ví dụ này là **schema minh họa**. Portal có thể hiện lỗi cạnh field và đưa focus vào vùng phù hợp; CLI in code/path và kết thúc theo exit code; API trả JSON; Git đặt annotation ở field manifest. **Ngữ nghĩa lỗi phải giống nhau**, không phải mọi kênh trình bày y hệt.

### Không báo lỗi khi người dùng chưa có cơ hội hoàn tất nhập liệu

Ví dụ tên service cần từ 3 ký tự, nhưng user vừa gõ `o`. Không nhất thiết hiển thị "Tên quá ngắn" ngay tức thì bằng một alert liên tục. Có thể hiển thị quy tắc, rồi báo lỗi sau blur hoặc khi bấm Next. Với async validation (tên trùng), cần chống response cũ ghi đè trạng thái của giá trị mới.

## 19. Portal là một cách tương tác, không phải đặc quyền của người dùng mới

Một số tổ chức vô tình coi portal là "bản dễ", còn CLI/Git là "bản thật". Cách nhìn này tạo hai rủi ro:

- Quyền, defaults và guardrails chỉ được triển khai đầy đủ ở một kênh.
- Người dùng cần portal vì khả năng tiếp cận bị hạn chế so với CLI, rồi không làm được thao tác phức tạp theo nhu cầu thực.

Một mô hình tốt:

- Portal biểu diễn **intent** và kết quả, có preview/policy đầy đủ.
- CLI và API nhận **cùng capability request contract**.
- Git giữ desired state có review theo những lộ trình phù hợp.
- Các trường hợp nâng cao hợp lệ có thể thực hiện từ portal hoặc kênh được công bố, có tài liệu rõ về giới hạn.
- Nếu một capability chỉ hỗ trợ Git, catalog cần nói sớm và cung cấp cách đi tới Git/PR thuận tiện.
- Người dùng có thể bắt đầu portal rồi sao chép manifest để đưa vào Git mà không đổi định nghĩa size, owner hoặc environment.

Tính nhất quán nằm ở **hợp đồng miền và vận hành** chứ không bắt CLI phải bắt chước wizard hoặc portal phải in nguyên JSON.

## 20. CLI cũng cần accessibility và khả năng học

CLI thường được xem là môi trường mặc định cho expert, nhưng vẫn cần thiết kế tốt và không nên giả định một kiểu terminal hay khả năng nhìn màu.

### Nguyên tắc CLI

1. Lệnh và cờ có tên dễ hiểu, `--help` có ví dụ.
2. Output chính có cấu trúc gọn, thông báo lỗi có `code`, nguyên nhân, đường sửa.
3. Không phụ thuộc màu ANSI để phân biệt thành công/thất bại; có text và exit code.
4. Có chế độ `--output json` ổn định cho automation.
5. Không yêu cầu prompt tương tác khi chạy CI; có non-interactive mode.
6. Không trộn log diagnostic và JSON kết quả vào cùng luồng output khó parse.
7. Có lệnh tra operation ID, lịch sử và trạng thái khi submit là bất đồng bộ.
8. Không dùng progress spinner vô hạn trong log CI; có trạng thái và timeout rõ.
9. Với output dài, hỗ trợ filter/verbosity, không lộ secret.
10. Command tương đương từ portal phải dùng lại cùng hợp đồng và policy.

~~~bash
# Cú pháp minh họa, không phải lệnh CLI đang tồn tại
idp capabilities list
idp capabilities describe managed-relational-database
idp resources plan --file db-request.yaml
idp resources request --file db-request.yaml --output json
idp operations get op-2042 --output json
idp operations wait op-2042 --until succeeded --timeout 15m
~~~

### Khi submit trả 202 Accepted

Lệnh `request` có thể trả exit code 0 nếu gửi request thành công, nhưng resource **chưa READY**. CLI phải nói:

~~~text
Request accepted.
Operation: op-2042
State: QUEUED
Resource ready: no

Check:
  idp operations get op-2042
~~~

Đừng để script hiểu exit code 0 của **lệnh gửi** là database đã sử dụng được. Lệnh `wait` và trạng thái hoàn thành phải có ngữ nghĩa được tài liệu hóa riêng.

## 21. Git/PR cần hiển thị lỗi và review cho cả người mới lẫn chuyên gia

GitOps đem lại audit và review tốt, nhưng nếu lỗi check chỉ là một dấu ❌ không có ngữ cảnh, người mới khó khắc phục. PR check nên cung cấp:

- File/field/line hoặc manifest path liên quan.
- Mã lỗi và lý do bằng ngôn ngữ công việc.
- Cách sửa và giới hạn policy.
- Plan: CREATE/UPDATE/REPLACE/DELETE, quota và chi phí khi có dữ liệu.
- Reviewer/approval khi cần.
- Sau merge, link tới reconcile/rollout/health theo revision.
- Hướng dẫn/runbook đúng template version.

Ví dụ:

~~~text
Policy check: BLOCKED
File: environments/production/database.yaml
Field: spec.backupRetentionDays
Code: BACKUP_RETENTION_REQUIRED

Production database phải có retention theo policy đang áp dụng.
Chọn profile sao lưu hợp lệ hoặc xem quy trình ngoại lệ.

Documentation: /docs/policies/database-backup
Change request: op-3401
~~~

Không biến người dùng lần đầu GitOps thành chuyên gia YAML chỉ để biết vì sao policy từ chối. Đối với automation, máy vẫn cần code và path ổn định.

## 22. Tính nhất quán của điều hướng, định danh và hành động

Một IDP thường liên kết service catalog, template gallery, cloud/resource registry, CI/CD, observability và docs. Người dùng không nên phải đoán mỗi nơi gọi tên cùng một thứ ra sao.

### Các quy ước nên thống nhất

| Thành phần | Cách làm tốt |
| --- | --- |
| Tên service | Canonical ID ổn định; display name thân thiện nhưng không thay ID |
| Môi trường | Dev/staging/production có ý nghĩa nhất quán trên mọi kênh |
| Operation state | `RECEIVED`, `RUNNING`, `WAITING_APPROVAL`, `READY` theo đúng loại đối tượng |
| Nút hành động | "Tạo PR" khác "Áp dụng"; "Hủy" khác "Hoàn nguyên" |
| Lỗi | Domain code ổn định và thông điệp sửa được |
| Deep link | Từ service tới operation/resource/PR/log và quay lại |
| Đơn vị | GiB/GB, thời gian TTL, tiền và kỳ tính rõ ràng |
| Hướng dẫn | Có version, owner và mapping theo capability |
| Auth | Danh tính hiệu lực và phạm vi quyền được kiểm tra backend |
| Trạng thái async | Timestamps, nguồn và khả năng refresh khi dữ liệu cũ |

Một **design system** cho IDP nên chứa cả **component accessibility** và **content conventions/domain vocabulary**, chứ không chỉ bảng màu và nút bấm.

## 23. Bộ thành phần UI nên được xây có thể tái sử dụng

Nhóm platform có thể dùng một bộ thành phần chung để giảm khác biệt và chi phí kiểm thử.

| Thành phần | Trách nhiệm | Điểm trợ năng cần kiểm tra |
| --- | --- | --- |
| Service picker | Tìm và chọn service được phép | Label, search, keyboard, trạng thái không có kết quả |
| Capability cards | Chọn nhiệm vụ và hiểu giới hạn | Heading/link semantics, focus, nhãn giá trị |
| Profile selector | Chọn tier theo nhu cầu | Nhãn, mô tả, selected state, so sánh |
| Field group | Nhập dữ liệu theo bước | Error summary, required fields, help text |
| Policy decision | Giải thích quyền/approval | Không chỉ dùng màu, link hành động |
| Cost/impact preview | Tác động dự kiến trước xác nhận | Bảng có header, đơn vị, chú thích dữ liệu chưa biết |
| Operation timeline | Theo dõi và khôi phục | Thứ tự đọc logic, status announcement, deep links |
| Contextual help | Hướng dẫn tại đúng bước | Link label rõ, tab/focus, quyền truy cập |
| Confirmation dialog | Xác nhận thay đổi có rủi ro | Focus management, hậu quả, nút đúng nghĩa |
| Notifications | Thông báo sự kiện mới | Live regions tiết chế, không chỉ toast biến mất |
| Log/trace links | Điều tra theo context | Link có nhãn, 403 fallback, không token trong URL |

Không vì có component library mà mặc định mọi phiên bản sử dụng đều accessible. Cần kiểm thử **cách composition**, đặc biệt khi drawer nằm trong modal, combobox trong wizard hoặc timeline cập nhật trong lúc screen reader đang đọc.

## 24. Thiết kế lựa chọn, default và quyền cho từng nhóm kỹ năng

Default an toàn giúp cả người mới lẫn người thành thạo, nhưng phải **có nguồn và được giải thích**.

| Quyết định | Mặc định minh họa | Cách hiển thị |
| --- | --- | --- |
| Database network | Private | Nêu chỉ service đã cấp quyền được kết nối |
| Encryption | Theo guardrail bắt buộc | Không đưa checkbox tắt nếu policy cấm |
| Environment | Từ service context | Cho sửa trong phạm vi quyền |
| Size profile | Standard hoặc tier khuyến nghị | Có mô tả tải, giá, quota và cách nâng cấp |
| Backup retention | Theo data class/environment | Xem trong preview, chọn trong giới hạn được phép |
| Preview TTL | 24 giờ theo policy ví dụ | Nêu thời điểm hết hạn và cơ chế cleanup |
| Logging/metrics | Bật theo chuẩn vận hành | Có dashboard/log links sau khi sẵn sàng |

Các giá trị chỉ minh họa; IDP thật phải dùng service/catalog/policy hiện hành. **Không tự suy đoán phân loại dữ liệu nhạy cảm**; nếu câu trả lời ảnh hưởng bảo mật hoặc luật áp dụng, cần user xác nhận.

### Advanced không được trở thành "lối tắt vượt rào"

Các tùy chọn tăng resource, truy cập mạng hoặc tắt guardrail không thể xuất hiện chỉ vì người dùng có kinh nghiệm. Policy phải quyết định có được phép thay đổi hay không và khi nào cần approval, bất kể control được đặt dưới tab nào.

## 25. Trạng thái tiến độ và lịch sử phải dễ nhận biết và quay lại

Người dùng mới thường hiểu sai "Submit success" là "tài nguyên đã sẵn sàng". Người thành thạo cũng có thể viết script sai khi HTTP `202` được diễn giải quá mức.

### Ba mốc nên luôn phân biệt

1. **Đã tiếp nhận:** request có ID và trạng thái; chưa chắc tạo tài nguyên.
2. **Đang xử lý:** validation, approval, queue, provisioning, verify.
3. **Đã sẵn sàng:** capability đạt tiêu chí sử dụng được.

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> WAITING_APPROVAL: review required
    VALIDATING --> QUEUED: accepted
    WAITING_APPROVAL --> QUEUED: approved
    WAITING_APPROVAL --> REJECTED: denied
    QUEUED --> RUNNING
    RUNNING --> VERIFYING
    VERIFYING --> SUCCEEDED: completion contract passed
    RUNNING --> FAILED: unrecoverable failure
    VERIFYING --> FAILED: readiness failure
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
~~~

Từ `SUCCEEDED` trên operation chỉ có nghĩa đạt **completion contract của operation type**. Nếu operation chỉ có nhiệm vụ tạo PR, `SUCCEEDED` không có nghĩa application đã deploy. Resource readiness và deployment health có thể là những trạng thái riêng.

### Các nguyên tắc tiếp cận timeline

- Có tiêu đề và các mốc có nhãn văn bản, thứ tự đọc hợp lý.
- Nêu mốc hiện tại, phần đã hoàn tất và điều đang chờ.
- Thông báo trạng thái quan trọng với assistive tech, không đọc lại 50 event.
- Có timestamp và mức độ mới của trạng thái.
- Có operation ID, liên kết quay lại từ service catalog/My Requests.
- Khi rời tab/đổi thiết bị, lịch sử không mất.
- Nếu lỗi một phần, nêu tài nguyên đã tạo và đường retry/cleanup.
- Nếu mất kết nối, báo "chưa xác minh được trạng thái", không đoán success/failure.

## 26. Thiết kế cho những tình huống sai và hồi phục

Một nền tảng dễ dùng không chỉ có đường thành công đẹp. User cần tự xử lý được những lỗi thường gặp.

### Ví dụ tình huống: quota thay đổi sau khi xem preview

Developer xem plan cho 20 GiB storage; lúc submit quota còn 10 GiB. Cách làm tốt:

1. Backend từ chối/đòi replan theo policy; không âm thầm giảm profile.
2. Portal giữ dữ liệu và giải thích quota mới.
3. Lỗi xuất hiện cạnh trường dung lượng hoặc nhóm Capacity.
4. Có cách giảm dung lượng hoặc yêu cầu tăng quota.
5. Lỗi có mã ổn định cho CLI/API/PR check.
6. Focus/summary giúp người dùng bàn phím tìm đúng nơi sửa.
7. Trạng thái trước đó không bị trộn với operation đã nhận nếu submit chưa thành công.

### Ví dụ tình huống: mất mạng sau khi bấm Create

Nếu response mất nhưng backend đã nhận, hãy dùng `Idempotency-Key` hoặc submission ID để tra lại. **Không** hiện "Yêu cầu chưa gửi" nếu chưa xác minh được. Nút Retry phải có cùng ý định và cơ chế chống tạo trùng.

### Ví dụ tình huống: resource đã tạo nhưng binding lỗi

Mô tả "Database đã được tạo, nhưng ứng dụng chưa được cấp quyền kết nối" và cho xem failed step, runbook, support hoặc retry step có kiểm soát. **Không** khuyến khích người dùng tạo database mới ngay.

Các lựa chọn phục hồi cần phân quyền backend: xem lỗi, retry step, cancel hoặc rollback không phải cùng một quyền.

## 27. Bản địa hóa, thuật ngữ và khả năng tiếp cận quốc tế

Đội developer có thể sử dụng nhiều ngôn ngữ trong cùng công ty. Giao diện cần phân biệt **ngôn ngữ hiển thị** với **định danh máy đọc được**.

- Labels, help text và error messages có thể dịch.
- `errorCode`, capability ID, schema path và operation state giữ ổn định.
- Không thiết kế nút/ô quá hẹp khiến bản dịch dài bị cắt.
- Đơn vị, tiền, dấu phân cách và ngày giờ cần có cách hiển thị rõ, nhất quán.
- Khi cần thời điểm chính xác, có ISO timestamp ở dữ liệu và múi giờ địa phương ở UI.
- Với tên service/commit/resource, không tự ý dịch canonical IDs.
- Các thuật ngữ quan trọng có glossary và mô tả nhất quán.
- Các thông báo lỗi không nên dùng thành ngữ gây hiểu nhầm hoặc trộn ngôn ngữ tùy tiện.

Trợ năng và nội địa hóa có giao điểm: label dài, zoom và screen reader cần UI linh hoạt. Một bản dịch tốt vẫn có thể không dùng được nếu layout cố định khiến toàn bộ CTA bị cắt khi phóng to.

## 28. Tổ chức nghiên cứu và kiểm thử với các nhóm người dùng khác nhau

Một checklist kỹ thuật là cần thiết nhưng chưa đủ. Hãy đánh giá **hành trình thật** với người dùng có mức độ quen thuộc và điều kiện sử dụng khác nhau.

### Bộ tác vụ thử nghiệm gợi ý

| Tác vụ | Người dùng mới cần làm được | Người thành thạo cần làm nhanh | Yêu cầu trợ năng |
| --- | --- | --- | --- |
| Tạo service từ template | Hiểu output, chọn đúng template | Tái dùng cấu hình hoặc lệnh | Catalog và form dùng keyboard/screen reader |
| Thêm database staging | Chọn profile có giải thích | Gửi qua API/CLI/manifest | Nhãn, lỗi và preview đọc được |
| Xử lý quota | Hiểu giới hạn và đề nghị tăng | Xem error code và command | Error summary/focus rõ |
| Gửi change production | Hiểu policy, impact, approval | PR/plan giàu dữ liệu | Preview và confirm không phụ thuộc màu |
| Theo dõi provisioning | Biết "đã nhận" khác READY | Tự động hóa wait/status | Timeline có semantics và thông báo tiết chế |
| Điều tra deployment lỗi | Mở đúng log/runbook | Correlation ID và trace link | Links có nhãn, không yêu cầu hover |
| Tiếp tục sau gián đoạn | Tìm My Requests | Tra operation ID từ CLI | Không mất trạng thái do refresh |

Khi kiểm thử, không chỉ ghi "hoàn thành/không"; ghi **điểm vấp, câu hỏi chưa được trả lời, hành động nhầm, tác động ngoài mong muốn và cách người dùng tìm hỗ trợ**.

### Kiểm thử tự động và thủ công

**Tự động** có thể phát hiện nhiều lỗi HTML semantics, thiếu label, tương phản, một số quy tắc ARIA hoặc hồi quy giao diện. **Thủ công** cần kiểm tra keyboard order, focus management, screen reader announcement, zoom/reflow, thao tác với dialog/combobox, trạng thái async và nội dung thông báo.

Không lấy kết quả **"0 lỗi từ scanner"** làm chứng nhận mọi hành trình accessible. Đồng thời, thử nghiệm người dùng không thay thế kiểm tra policy/authorization của backend.

## 29. Ma trận nghiệm thu kỹ thuật

| Trường hợp | Kỳ vọng |
| --- | --- |
| Dùng keyboard từ catalog tới submit | Có thể chọn mọi mục, xem preview và hoàn thành không cần chuột |
| Service picker là custom combobox | Label, danh sách, focus, phím điều hướng và option semantics hợp lệ |
| Form có nhiều lỗi | Summary dẫn tới các field, không xóa input khác |
| Nhập tên chưa hoàn tất | Không liên tục cảnh báo lỗi gây nhiễu |
| Validation từ backend trả lỗi | User thấy field/code và cách sửa; screen reader nhận thông tin cần thiết |
| Modal xác nhận production | Focus được quản lý, cảnh báo đọc được, thoát/quay lại hợp lý |
| Zoom/tăng font | Không mất thông tin quota/cost/impact hoặc nút xác nhận |
| Màu không phân biệt được | Mọi trạng thái có nhãn văn bản và hành động |
| Resource request accepted | UI nói đã nhận và cung cấp operation ID, không nói READY |
| Operation chuyển trạng thái | Thông báo quan trọng không cướp focus |
| API status tạm lỗi | Hiển thị dữ liệu cuối với timestamp và thông báo chưa xác minh được |
| Người dùng đóng tab và quay lại | Tìm đúng operation từ service hoặc My Requests |
| Portal và CLI cùng intent | Policy/default/validation/capability semantics giống nhau |
| CLI không có terminal màu | Error code, status và hướng xử lý vẫn rõ |
| CLI chạy CI | Không yêu cầu prompt, output JSON parse được |
| PR policy check lỗi | Có file/field/code và link khắc phục |
| Quyền bị thu hồi | Backend chặn action mọi kênh dù UI cũ còn nút |
| Lỗi một phần khi provisioning | Có bước lỗi, resource tồn tại và đường phục hồi an toàn |
| Hỗ trợ theo ngữ cảnh | Service, environment, error, operation ID, không copy secret |
| Link log không có quyền | Có thông báo và fallback, không lộ thông tin |
| Template version thay đổi | Docs/help/manifest mapping còn đúng hoặc cảnh báo |
| Người mới hoàn thành use case | Không buộc học chi tiết provider không cần thiết |
| Người thành thạo lặp lại use case | Có đường nhanh nhưng không bỏ qua guardrail |

### Các tiêu chí Given–When–Then

**Given** developer chỉ sử dụng bàn phím, **when** mở catalog và tạo một database staging, **then** mọi bước chọn, nhập, xem preview và gửi yêu cầu đều thao tác được, focus rõ và trạng thái có nhãn.

**Given** user chọn `production` khi không có quyền, **when** chuyển tới preview, **then** UI giải thích điều kiện và hướng xin quyền; **when** gửi cùng request qua API, **then** backend vẫn chặn theo policy.

**Given** form lỗi ở hai field, **when** user bấm Next, **then** có error summary và liên kết về đúng hai field; dữ liệu đúng đã nhập không bị mất.

**Given** operation đã được nhận nhưng đang provisioning, **when** user mở trang trạng thái, **then** giao diện và CLI đều nói tài nguyên chưa READY, không dựa vào mã HTTP `202` để kết luận thành công.

**Given** người dùng screen reader đang đọc lịch sử, **when** operation có event mới, **then** cập nhật quan trọng được thông báo không cướp focus hoặc đọc lại toàn bộ trang.

**Given** user sao chép manifest từ portal sang Git, **when** CI kiểm tra cùng input, **then** validation, policy và defaults có cùng ý nghĩa, không xuất hiện "lối tắt" vượt guardrail.

**Given** resource đã tạo nhưng workflow bị lỗi một phần, **when** user bấm vào hướng khắc phục, **then** hệ thống không tạo resource trùng và chỉ cung cấp hành động phù hợp quyền.

## 30. Đo trải nghiệm cho nhiều mức kỹ năng mà không tạo metric gây hiểu nhầm

Không chỉ đo "số lần click" hoặc "người dùng đã mở help bao nhiêu lần". Một developer mới đọc trợ giúp trước khi tạo đúng resource **có thể là kết quả tốt**; một chuyên gia hoàn thành nhanh nhưng vô tình vượt rủi ro **không phải kết quả tốt**.

| Chỉ số | Cách đo gợi ý | Điều có thể học |
| --- | --- | --- |
| **Task completion rate** | Tỷ lệ hoàn thành từng tác vụ theo capability | User có đạt kết quả thật không? |
| **Time to first successful use** | Từ khi bắt đầu tới lúc capability READY | Golden path có học/dùng được? |
| **Time to repeat task** | Thời gian của lần sử dụng đã quen | Expert flow có ma sát thừa không? |
| **Validation retry rate** | Số lỗi phải sửa theo field/step | Form/schema/default có rõ? |
| **Support-needed rate** | Tỷ lệ phải nhờ người khác, phân theo loại lỗi | Thiếu hướng dẫn hay quyền? |
| **Self-recovery rate** | Tỷ lệ tự giải quyết lỗi có thể sửa | Feedback có hành động được? |
| **Accessibility blockers** | Số lỗi chặn keyboard/assistive tech theo hành trình | Chức năng nào chưa tiếp cận được? |
| **Help discoverability** | Người dùng có tìm được đúng hướng dẫn lúc cần? | Contextual links có hiệu quả? |
| **Cross-channel continuation** | Tỷ lệ chuyển portal/CLI/Git và vẫn hoàn thành | Hợp đồng có nhất quán? |
| **Unexpected high-risk actions** | Thao tác tác động ngoài mong muốn được phát hiện | Preview có đủ rõ? |
| **Developer satisfaction** | Khảo sát kết hợp phỏng vấn sau nhiệm vụ | User có hiểu, tin và dùng được? |

### Đo nhưng không gán nhãn cá nhân

- Phân tích theo **capability, hành trình, experience với capability, kênh và loại lỗi**, không dùng điểm "kỹ năng cá nhân" để đánh giá nhân viên.
- Đo **thời gian tới READY**, không chỉ tới Submit.
- Không coi người xem tài liệu lâu là người dùng kém; có thể họ đang đánh giá rủi ro nghiêm túc.
- Không ép người dùng công khai tình trạng khuyết tật; có thể tuyển nhóm thử nghiệm tự nguyện và dùng dữ liệu tổng hợp.
- Không ghi token, secret, payload cá nhân nhạy cảm trong analytics.
- Các bài test accessibility cần đánh giá qualitative, không chỉ đếm sự kiện.
- Khi so sánh novice/expert, dùng nhiệm vụ/độ quen thuộc tương ứng, tránh kết luận từ mẫu không cân bằng.

### Event gợi ý (minh họa)

~~~json
{
  "event": "idp.capability.task.completed",
  "capability": "managed-relational-database",
  "environment": "staging",
  "channel": "portal",
  "taskOutcome": "READY",
  "operationId": "op-2042",
  "usedGuidedFlow": true,
  "validationRetries": 1,
  "usedContextualHelp": true,
  "elapsedSeconds": 480
}
~~~

Event này là **mô hình minh họa**. Không nên dùng một event để kết luận nguyên nhân; kết hợp funnel, lỗi, phỏng vấn và dữ liệu vận hành. Trạng thái `READY` phải lấy từ completion contract, không suy từ việc user bấm Submit.

## 31. Tình huống thực hành: thiết kế lại màn hình tạo preview environment

**Bối cảnh:** một IDP có form tạo preview environment từ pull request. Form hiện tại yêu cầu:

~~~text
Kubernetes cluster:
Namespace:
Node selector:
Helm release name:
Ingress controller:
Service account name:
Registry secret:
CPU request:
Memory limit:
Cron cleanup expression:
~~~

Developer chỉ muốn **môi trường chạy PR #184 của `orders-api` trong 24 giờ**, chia sẻ được cho reviewer và tự thu hồi khi hết hạn.

### 31.1. Thiết kế form theo kết quả

| Trường hiển thị | Giá trị minh họa | Lý do hỏi |
| --- | --- | --- |
| Service | `team-commerce/orders-api` | Xác định owner, quyền và template |
| Nguồn triển khai | PR #184 hoặc commit | Xác định image/revision |
| Mục đích | Review UI / thử tích hợp | Chọn profile/dependency hợp lý |
| Quy mô | Small / Standard | Dự toán tài nguyên và quota |
| Thời hạn | 4 / 24 / 72 giờ theo policy | Vòng đời và chi phí |
| Quyền truy cập | Team / người được mời | Bảo vệ endpoint |
| Dữ liệu thử nghiệm | Synthetic hoặc đã xử lý phù hợp policy | Tránh sao chép dữ liệu production tùy tiện |

Backend chọn namespace, service account, network, cleanup mechanism và GitOps templates theo profile/policy. Preview cho thấy tài nguyên, quyền, chi phí TTL ước tính và những giới hạn quan trọng.

### 31.2. Trải nghiệm cho nhiều nhóm người dùng

**Người mới:** guided form có giải thích "Preview là môi trường tạm, tự xóa theo TTL", ví dụ quy mô và kết quả sẽ nhận.

**Người quen:** chọn recent service/PR, dùng default 24 giờ, bấm preview và submit nhanh.

**Người thành thạo:** dùng manifest/CLI tạo cùng request, theo dõi `operationId` và automation chờ READY.

**Người dùng bàn phím/screen reader:** mọi lựa chọn có nhãn và trạng thái; preview/approval và timeline có semantics; không cần drag-drop hoặc hover để hoàn thành.

**Người đang dùng VPN chậm:** request có idempotency; nếu response mất, có thể tìm operation từ Service Activity mà không tạo môi trường thứ hai.

### 31.3. Phản hồi khi gặp lỗi

Ví dụ `IMAGE_PULL_FAILED` tại rollout:

> Môi trường preview chưa sẵn sàng vì không tải được image cho revision đã chọn. Namespace đã được tạo và đang chờ xử lý. Xem failed step, hướng dẫn registry access hoặc yêu cầu hỗ trợ với mã operation.

Đường khắc phục phải bám vào kết quả đã tạo, không khuyên gửi lại toàn bộ form khi chưa đối soát tài nguyên cũ.

### 31.4. Bàn giao khi READY

Trang kết quả nên có URL preview, commit/PR, health, thời điểm TTL hết hạn, owner, logs/dashboard và cách thu hồi trước thời hạn. Không hiển thị URL như thể đã dùng được chỉ vì ingress object tồn tại.

## 32. Những anti-pattern thường gặp và cách thay thế

| Anti-pattern | Vì sao có hại | Cách thay thế |
| --- | --- | --- |
| **"Easy mode" có quyền khác "Expert mode"** | Tạo chính sách không nhất quán | Cùng backend contract/policy; khác cách hiển thị |
| **Form sao chép nguyên Terraform variables** | Ép developer hiểu implementation | Hỏi intent và constraints; profile resolver |
| **Dồn mọi lựa chọn vào wizard dài** | Tăng click cho tác vụ lặp | Short path, defaults, saved request, CLI |
| **Ẩn thông tin chi phí/impact dưới Advanced** | User quyết định thiếu thông tin | Preview tác động quan trọng hiển thị rõ |
| **Chỉ báo lỗi bằng màu** | Không accessible và khó hiểu | Văn bản, biểu tượng có nhãn, field targets |
| **Input không có label** | Screen reader khó nhận biết | Semantic labels và descriptions |
| **Custom dropdown không dùng keyboard** | Chặn một nhóm user | Native controls hoặc ARIA pattern đầy đủ |
| **Toast "Success" khi API trả 202** | Nhầm received với ready | Operation ID, timeline và readiness |
| **Refresh làm mất tiến độ** | Bắt user gửi lại, tăng trùng | Persistent operation status + deep link |
| **CLI chỉ có output văn bản màu** | Automation và assistive tools khó dùng | Exit codes, no-color, JSON output |
| **PR check đỏ không có chi tiết** | User phải tìm log bằng tay | File/field/error code/remediation |
| **Docs chỉ trỏ trang chủ** | Bắt user tự tìm lại ngữ cảnh | Contextual runbook/link theo error/step |
| **Scanner không báo lỗi nên kết luận accessible** | Bỏ sót focus, workflow và assistive tech | Test manual và người dùng thực |
| **Test chỉ với engineer phát triển platform** | Không đại diện trải nghiệm người dùng | Thử với nhiều mức quen thuộc/công cụ |

Một cải tiến nhỏ nhưng có giá trị lớn là sửa **từ ngữ và hành động đúng ở điểm nghẽn**: không phải luôn cần thêm một trang màn hình.

## 33. Lộ trình triển khai theo mức trưởng thành

### Giai đoạn 1 — Một capability đầu cuối, tiếp cận được

Chọn một golden path thường gặp: tạo service REST hoặc database staging. Xây schema và default rõ, form dùng keyboard, lỗi cạnh field, preview, API status, operation ID và hỗ trợ phù hợp. Kiểm thử người mới và người dùng keyboard/screen reader.

### Giai đoạn 2 — Nhiều hành trình và kênh

Tách domain contract khỏi UI schema; mở CLI/API/Git theo nhu cầu, chung policy. Thêm Service Activity, deep links, contextual docs và mẫu error. Đo tỷ lệ hoàn thành và thời gian tới READY.

### Giai đoạn 3 — Design system và kiểm soát hồi quy

Chuẩn hóa component library, pattern focus/live updates, style/semantics, error codes và link resolver. Chạy automated checks trong CI, nghiệm thu thủ công các flow quan trọng, theo dõi lỗi accessibility ở môi trường thực.

### Giai đoạn 4 — Cá nhân hóa nhẹ nhưng không phân biệt đối xử

Cho user chọn **mức hiển thị** hoặc lưu sở thích như xem chi tiết kỹ thuật, ngôn ngữ giao diện, CLI equivalent; không tự suy đoán năng lực hoặc tình trạng sức khỏe. Mọi chế độ vẫn giữ guardrails, quyền, thông tin rủi ro và cách quay lại.

### Giai đoạn 5 — Cải tiến dựa trên hành trình và lỗi thật

Phân tích nguyên nhân bỏ dở, duplicate requests, lỗi không khôi phục, các bước dùng chuột bắt buộc, help links không hữu ích. Ưu tiên những vấn đề làm nhiều developer không đạt kết quả hơn những điểm trang trí.

## 34. Checklist thiết kế và nghiệm thu

- [ ] Định nghĩa tác vụ cần hoàn thành, không thiết kế từ danh sách biến hạ tầng trước.
- [ ] Khảo sát người dùng với mức quen thuộc/công cụ và điều kiện sử dụng khác nhau.
- [ ] Accessibility và usability được đánh giá riêng nhưng chung một hành trình.
- [ ] Portal, CLI, API và Git dùng chung capability contract, defaults, policy và error semantics.
- [ ] Guided flow dùng từ gần công việc; thuật ngữ kỹ thuật có giải thích/chi tiết mở rộng.
- [ ] Có progressive disclosure cho tùy chọn nâng cao mà không giấu rủi ro quan trọng.
- [ ] Có đường nhanh cho công việc lặp nhưng không bypass guardrail/approval.
- [ ] Form dùng semantic controls, labels, help text và field-level errors đúng cách.
- [ ] Có thể hoàn thành hành trình bằng keyboard; focus visible và modal/focus quản lý đúng.
- [ ] Screen reader tiếp cận được validation, preview, operation state và next actions.
- [ ] Không dùng màu hoặc hiệu ứng làm tín hiệu duy nhất cho lỗi/trạng thái/quyền.
- [ ] Reflow/zoom không làm mất field, bảng tác động, nút hoặc cảnh báo.
- [ ] Ngôn ngữ và nhãn nút mô tả đúng kết quả sau khi thao tác.
- [ ] Error summary chỉ đúng nơi sửa, giữ dữ liệu đã nhập khi thất bại.
- [ ] Tài liệu/runbook và log links theo capability, version, step, environment và quyền.
- [ ] Preview hiển thị quyền, chi phí ước tính và phạm vi tác động trước thay đổi lớn.
- [ ] "Đã tiếp nhận", "Đang xử lý", "Chờ phê duyệt" và "READY" có định nghĩa riêng.
- [ ] Operation status bền vững và có thể tìm lại sau refresh, mất mạng, đổi kênh.
- [ ] CLI có no-color/machine-readable output, non-interactive mode và exit code rõ.
- [ ] PR checks có file/field/error/remediation và link tới rollout status.
- [ ] Mọi kênh kiểm tra phân quyền tại backend, không chỉ bằng disabled UI.
- [ ] Không có secret/token hoặc dữ liệu nhạy cảm trong help, URL, logs, analytics.
- [ ] Có kiểm thử tự động và thủ công với keyboard, screen reader, zoom, trạng thái async.
- [ ] Có các ca retry/idempotency, timeout, partial failure, policy change và stale state.
- [ ] Có owner cho nội dung, component, capability và trải nghiệm đầu cuối.
- [ ] Đo task completion, time to usable capability, self-recovery và accessibility blockers.
- [ ] Không dùng số liệu trải nghiệm để gán nhãn năng lực cá nhân hoặc suy đoán khuyết tật.

## 35. Kết luận

Một **Internal Developer Platform** dùng được cho nhiều nhóm kỹ năng không phải là nền tảng có một "chế độ đơn giản" và một "chế độ chuyên gia" tách rời. Đó là nền tảng có **mô hình năng lực, quyền, trạng thái và guardrail thống nhất**, trong khi người dùng có thể chọn cách tương tác phù hợp với công việc và điều kiện của mình.

Portal dễ hiểu, thao tác được bằng bàn phím và công nghệ hỗ trợ; CLI/API/Git hiệu quả cho automation; preview rõ chi phí/tác động; lỗi có đường phục hồi; trạng thái bền vững và tài liệu theo ngữ cảnh đều góp phần giảm gánh nặng cho developer. Khi thiết kế, kiểm thử và cải tiến trên **những hành trình thực tới kết quả sử dụng được**, IDP mới thực sự vận hành như **một sản phẩm nội bộ phục vụ đội phát triển**, không chỉ là lớp giao diện đặt lên hạ tầng.

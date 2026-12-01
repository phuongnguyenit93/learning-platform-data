# Quản lý trạng thái công cụ IaC, khóa thao tác và quyền truy cập

Internal Developer Platform (IDP) thường dùng Infrastructure as Code (IaC) để tạo và quản lý network, database, cluster, namespace, storage, identity và các tài nguyên phục vụ dịch vụ. Khi một lập trình viên gửi yêu cầu self-service, nền tảng có thể gọi Terraform, OpenTofu hoặc một công cụ IaC khác để so sánh cấu hình mong muốn với hạ tầng hiện tại rồi thực hiện thay đổi. Để quy trình này đáng tin cậy, IDP cần quản lý ba năng lực liên quan: lưu trữ trạng thái IaC, khóa thao tác đồng thời và kiểm soát quyền truy cập.

State giúp công cụ IaC liên hệ các resource trong cấu hình với những đối tượng thực tế ở provider. Locking ngăn nhiều tiến trình cùng sửa một state tại một thời điểm. Access control quyết định ai hoặc workload nào được đọc state, lập kế hoạch, áp dụng thay đổi hay quản trị backend. Ba năng lực này bổ sung cho nhau nhưng không thay thế nhau: khóa không xác thực người dùng; quyền truy cập không ngăn hai lần apply chạy cùng lúc; và state không phải là bản sao lưu đầy đủ của hạ tầng.

Một IDP có thể phục vụ hàng trăm nhóm và hàng nghìn tài nguyên. Nếu state nằm trên máy cá nhân, mỗi người có một góc nhìn khác nhau và khó phối hợp. Nếu mọi nhóm cùng dùng một state lớn, một thay đổi nhỏ có thể ảnh hưởng phạm vi rộng. Nếu quyền backend quá mở, state có thể làm lộ dữ liệu nhạy cảm hoặc cho phép sửa đổi mapping giữa cấu hình và tài nguyên thực tế. Thiết kế phù hợp cần xác định ranh giới state, nơi lưu trữ, cơ chế lock, danh tính workload, quyền theo vai trò và quy trình phục hồi.

## 1. Phân biệt cấu hình IaC, state và hạ tầng thực tế

Ba khái niệm này thường bị nhầm lẫn:

- **IaC configuration:** mô tả trạng thái mong muốn, chẳng hạn một database có engine, kích thước, network và backup policy cụ thể.
- **State:** ghi nhận ánh xạ giữa địa chỉ resource trong cấu hình và định danh đối tượng do provider quản lý, cùng metadata và thuộc tính mà công cụ cần để lập kế hoạch thay đổi.
- **Real infrastructure:** những đối tượng thực tế đang tồn tại ở cloud provider, Kubernetes hoặc hệ thống bên ngoài.

Configuration diễn tả điều tổ chức muốn có. Provider phản ánh điều đang tồn tại. State giúp công cụ IaC hiểu hai phía liên hệ với nhau như thế nào và cần thay đổi gì. State không phải nguồn duy nhất mô tả hạ tầng, cũng không nên được sửa thủ công để làm cho kết quả plan trông đúng.

Ví dụ, cấu hình khai báo một database có địa chỉ logic là database.order. State ánh xạ địa chỉ đó tới instance ID do cloud provider cấp. Nếu người vận hành xóa database trực tiếp ở cloud, cấu hình và state có thể vẫn cho rằng đối tượng tồn tại. Lần refresh hoặc plan tiếp theo sẽ phát hiện drift và đề xuất hành động phù hợp.

### 1.1. State thường chứa những gì?

Tùy công cụ và provider, state có thể chứa:

- Địa chỉ resource và module trong cấu hình.
- Provider và phiên bản schema liên quan.
- ID của tài nguyên thực tế ở hệ thống đích.
- Thuộc tính được đọc từ provider và giá trị cần cho lần cập nhật tiếp theo.
- Quan hệ phụ thuộc và metadata của resource.
- Thông tin về phiên bản state, lineage hoặc serial.
- Output và dữ liệu có thể bao gồm secret hoặc thông tin nhạy cảm.

Không nên giả định state chỉ chứa tên và ID. Một số provider trả về password, connection string, certificate, endpoint nội bộ hoặc giá trị cấu hình nhạy cảm. Ngay cả khi trường được đánh dấu sensitive trong cấu hình, giá trị vẫn có thể được lưu trong state. Vì vậy, state phải được bảo vệ như dữ liệu có độ nhạy cao.

### 1.2. State không thay thế backup

State lưu mapping và metadata mà công cụ cần để quản lý resource. Nó không chứa đầy đủ dữ liệu ứng dụng trong database, object storage hay filesystem. Sao lưu state không đồng nghĩa sao lưu database; sao lưu database cũng không khôi phục được mapping IaC nếu state bị mất.

Kế hoạch bảo vệ cần có cả hai lớp: backup/versioning cho state và backup riêng cho dữ liệu của workload theo yêu cầu của dịch vụ.

## 2. Vì sao cần remote state?

Local state phù hợp cho thử nghiệm cá nhân hoặc môi trường học tập. Khi nhiều người và pipeline cùng quản lý hạ tầng, state nên được lưu ở backend dùng chung có kiểm soát.

Remote backend mang lại:

- Một bản state có thẩm quyền cho mỗi phạm vi quản lý.
- Khả năng phối hợp giữa laptop, CI runner và worker của IDP.
- Locking tập trung nếu backend hỗ trợ.
- Quyền đọc/ghi được quản lý qua IAM hoặc cơ chế xác thực tương ứng.
- Mã hóa, versioning, audit và backup ở tầng lưu trữ.
- Khả năng khôi phục khi máy chạy IaC bị mất hoặc tiến trình dừng đột ngột.

Remote state không tự động an toàn. Bucket hoặc database backend vẫn cần phân quyền, mã hóa, retention, logging và bảo vệ khỏi xóa nhầm. Nếu mọi developer đều có quyền đọc và ghi mọi state, chuyển từ local sang remote chỉ làm tập trung rủi ro.

### 2.1. Ví dụ backend từ xa

Ví dụ dưới đây minh họa backend S3 của Terraform. Các tùy chọn cụ thể phụ thuộc phiên bản công cụ và backend được tổ chức hỗ trợ; cần kiểm tra tài liệu tương ứng trước khi áp dụng:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-idp-iac-state"
    key          = "platform/staging/order-service/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

Backend key xác định state của một phạm vi cụ thể. Tổ chức nên đặt tên có cấu trúc theo tenant, môi trường, domain hoặc service để dễ cấp quyền và điều tra. Không nên đặt mọi state vào cùng một key hoặc dùng một key động khó kiểm soát.

Một backend khác có thể dùng database, dịch vụ quản lý state chuyên dụng hoặc object storage của nền tảng. Những yêu cầu cốt lõi vẫn giống nhau: lưu bền vững, có cơ chế concurrency, có quyền riêng biệt, có mã hóa và có thể khôi phục.

### 2.2. Tách state theo ranh giới quản lý

State quá lớn làm tăng blast radius và khiến các lần plan/apply chạm tới nhiều tài nguyên không liên quan. State quá nhỏ lại tạo nhiều phụ thuộc giữa các state và làm orchestration phức tạp.

Có thể cân nhắc tách theo:

- Môi trường: development, staging, production.
- Ranh giới trách nhiệm: network platform, database platform, application service.
- Tenant hoặc đơn vị quản lý.
- Vòng đời: tài nguyên dùng chung lâu dài và tài nguyên tạm thời.
- Mức độ nhạy cảm hoặc yêu cầu phân quyền khác nhau.

Mỗi state nên có một nhóm owner rõ ràng và một quy trình apply xác định. Một đối tượng vật lý không nên đồng thời được quản lý như resource có thẩm quyền trong hai state độc lập. Hai state cùng ghi một tài nguyên có thể tạo ra drift và thay đổi ghi đè lẫn nhau.

## 3. Chọn ranh giới state cho IDP

Ranh giới state quyết định ai có thể thay đổi tài nguyên nào, lock có phạm vi ra sao và sự cố ở một workflow ảnh hưởng tới bao nhiêu dịch vụ.

| Cách phân chia | Điểm mạnh | Rủi ro hoặc chi phí |
|---|---|---|
| Một state cho toàn bộ nền tảng | Dễ nhìn tổng thể và ít backend key | Lock contention, blast radius lớn, quyền khó chia nhỏ |
| Một state cho mỗi môi trường | Phân biệt production với non-production | Một môi trường vẫn có thể chứa quá nhiều owner và tài nguyên |
| Một state cho mỗi service | Owner và vòng đời rõ hơn | Nhiều state, cần quản lý dependency và output giữa service |
| Một state cho mỗi capability nền tảng | Phù hợp đội sở hữu network, database hoặc cluster | Consumer cần contract để yêu cầu thay đổi capability |
| State theo tenant và service | Cách ly tốt trong IDP đa tenant | Cần chuẩn hóa naming, lifecycle và quota backend |

Không có một cách chia duy nhất phù hợp mọi module. Hãy bắt đầu từ ranh giới quyền sở hữu và blast radius, sau đó đánh giá dependency. Ví dụ, network shared của một region có thể thuộc state của đội platform network; database riêng của order-service có thể thuộc state của service đó. Service sử dụng network qua output hoặc API contract, không tự quản lý lại cùng resource network.

### 3.1. Môi trường và workspace

Một số công cụ IaC hỗ trợ workspace hoặc không gian làm việc để nhiều state dùng chung một cấu hình. Workspace có thể hữu ích khi các môi trường có cùng cấu trúc và cùng nhóm quản lý.

Workspace không mặc nhiên là ranh giới bảo mật. Nếu mọi workspace dùng chung backend credentials và quyền, người có thể chọn workspace khác có thể truy cập state của môi trường khác. Với production hoặc tenant cần cách ly mạnh, nên cân nhắc backend key, account, project hoặc role riêng.

Quy tắc thực tế:

- Dùng workspace cho biến thể cùng một cấu hình khi owner và policy tương đồng.
- Dùng state/backend tách biệt khi quyền, vòng đời, blast radius hoặc yêu cầu phê duyệt khác nhau.
- Không coi tên workspace là cơ chế authorization.
- Hiển thị rõ workspace và backend target trước khi plan hoặc apply.

## 4. State locking là gì?

State locking là cơ chế tạm giữ quyền thao tác trên một state để ngăn các tiến trình IaC ghi đè hoặc làm hỏng dữ liệu khi chạy đồng thời.

Giả sử hai pipeline cùng đọc state serial 12. Pipeline A tạo database và ghi state serial 13. Trong khi đó, pipeline B vẫn dùng snapshot cũ và chuẩn bị ghi thay đổi khác. Nếu cả hai cùng ghi mà không có coordination, một cập nhật có thể ghi đè mapping của cập nhật kia. Kết quả có thể là state không còn phản ánh đúng hạ tầng.

Locking giúp một tiến trình giành quyền thao tác trước. Tiến trình khác phải chờ, retry theo chính sách hoặc kết thúc với thông báo state đang được sử dụng.

### 4.1. Lock thường bảo vệ điều gì?

Tùy công cụ và backend, lock có thể được sử dụng cho các thao tác cần đọc/ghi state nhất quán, đặc biệt là thay đổi state trong apply, import hoặc thao tác quản trị. Phạm vi và thời điểm lấy lock do công cụ và backend quy định.

Một lock record có thể chứa:

- Lock ID.
- Định danh state hoặc backend key.
- Người dùng hoặc workload đã lấy lock.
- Host hoặc runner.
- Operation type.
- Thời điểm tạo.
- Thông tin version hoặc metadata chẩn đoán.

Không nên phụ thuộc vào một định dạng lock record cụ thể nếu backend quản lý nó. Điều quan trọng là người vận hành có đủ thông tin để xác định tiến trình nào đang giữ lock và state nào bị khóa.

### 4.2. Lock không phải access control

Lock chỉ điều phối các client tuân thủ cùng cơ chế khóa. Nó không ngăn một người có quyền backend sửa hoặc xóa object state trực tiếp. Nó cũng không ngăn một công cụ khác bỏ qua lock và thay đổi tài nguyên ở provider.

Do đó, cần đồng thời:

- Authorization để xác định ai được đọc hoặc ghi state.
- Locking để tuần tự hóa thao tác trên cùng state.
- Provider IAM để giới hạn hành động trên hạ tầng thực tế.
- Audit để truy vết ai đã thực hiện thay đổi.

## 5. Xử lý thao tác đồng thời

Trong IDP, thao tác IaC có thể được khởi chạy từ portal, CLI, scheduled drift detection và pipeline. Nếu tất cả đều có thể apply cùng một state, cần có một chính sách điều phối rõ.

### 5.1. Backend lock là lớp bảo vệ chính

Khi backend hỗ trợ lock, mọi client được phép thay đổi state phải dùng cùng backend và cùng cơ chế lock. Không được tạo một bản local state khác rồi apply lên cùng tài nguyên trong khi remote state đang được sử dụng.

Nếu backend không hỗ trợ locking, đội nền tảng cần một cơ chế coordination ở lớp orchestration như concurrency group, lease hoặc hàng đợi tuần tự theo state key. Cơ chế này phải bao phủ tất cả writer hợp lệ; chỉ khóa trong một portal không đủ nếu developer vẫn có thể chạy CLI trực tiếp.

### 5.2. Điều phối ở tầng IDP

IDP có thể duy trì một operation queue theo state key:

1. Request được chuẩn hóa thành operation.
2. Scheduler xác định state key và nhóm tài nguyên bị ảnh hưởng.
3. Operation được đưa vào hàng đợi tương ứng.
4. Worker claim operation và lấy lock backend.
5. Worker chạy plan/apply, lưu kết quả và nhả lock.
6. Operation tiếp theo mới được phép bắt đầu.

~~~mermaid
flowchart TD
    A["Portal, CLI hoặc CI gửi yêu cầu"] --> B["IDP xác thực và xác định state key"]
    B --> C["Tạo operation"]
    C --> D["Queue theo state key"]
    D --> E["Worker claim operation"]
    E --> F["Lấy backend state lock"]
    F --> G{"Lock lấy được?"}
    G -- "Chưa" --> H["Chờ hoặc retry có giới hạn"]
    H --> D
    G -- "Rồi" --> I["Plan và kiểm tra policy"]
    I --> J["Apply nếu được phép"]
    J --> K["Lưu state và kết quả operation"]
    K --> L["Nhả lock"]
    L --> M["Thông báo trạng thái"]
~~~

Hàng đợi của IDP giúp giảm tranh chấp và cải thiện trải nghiệm, nhưng backend lock vẫn cần thiết để bảo vệ state trước các client khác. Queue và lock là hai lớp bổ sung.

### 5.3. Lock timeout và retry

Nếu state đang bị khóa, client nên:

- Hiển thị state key và thông tin operation đang giữ lock nếu có thể.
- Chờ theo khoảng thời gian có giới hạn.
- Dùng backoff và jitter để tránh nhiều client retry cùng lúc.
- Cho phép người dùng truy vấn operation hiện tại.
- Kết thúc rõ ràng nếu vượt quá timeout thay vì giữ runner vô thời hạn.

Không nên tự động bỏ qua lock chỉ vì phải chờ lâu. Lock có thể đang bảo vệ một apply quan trọng.

## 6. Lock bị treo và quy trình force unlock

Một lock có thể còn tồn tại sau khi runner bị crash, máy bị tắt hoặc kết nối backend bị gián đoạn. Đây là stale lock nếu tiến trình sở hữu lock đã dừng và không còn thao tác nào đang chạy.

Tuy nhiên, lock tồn tại lâu không tự chứng minh nó đã stale. Một apply lớn có thể chạy lâu; worker có thể bị mất heartbeat nhưng vẫn đang thực hiện lệnh ở provider.

### 6.1. Dấu hiệu cần điều tra

- Operation giữ lock vượt quá thời lượng dự kiến.
- Runner hoặc process owner không còn tồn tại.
- Không có heartbeat hoặc log tiến triển trong khoảng thời gian đã quy định.
- CI job đã kết thúc nhưng lock vẫn còn.
- Operation history không có trạng thái terminal.
- Backend lock metadata chỉ tới một host hoặc run ID không còn hoạt động.

Những tín hiệu này cần được kết hợp. Trước khi giải phóng lock, phải xác minh không có tiến trình khác vẫn đang thay đổi state hoặc hạ tầng.

### 6.2. Runbook xử lý stale lock

1. Xác định chính xác backend, state key và lock ID.
2. Tra cứu operation ID, CI run, worker, host và người khởi chạy.
3. Kiểm tra process hoặc job sở hữu lock đã kết thúc thực sự.
4. Kiểm tra provider có còn operation cấp phát hoặc cập nhật đang chạy không.
5. Đối chiếu state version và inventory để hiểu trạng thái thực tế.
6. Thông báo cho owner hoặc người đang điều phối operation nếu cần.
7. Chỉ dùng lệnh force-unlock của công cụ với đúng lock ID sau khi đã xác nhận lock bị bỏ lại.
8. Chạy refresh/plan để kiểm tra drift trước khi apply tiếp.
9. Ghi audit về lý do, người thực hiện và bằng chứng xác minh.

Với Terraform, lệnh quản trị thường dùng là:

~~~bash
terraform force-unlock LOCK_ID
~~~

Đây là thao tác có rủi ro. Chỉ chạy khi chắc chắn tiến trình giữ lock đã dừng và không còn side effect đang chạy. Không xóa lock object hoặc lock row trực tiếp trong backend như một cách xử lý mặc định. Không dùng force-unlock để vượt qua một tiến trình đang hoạt động hoặc để giải quyết việc nhiều người cùng muốn apply.

### 6.3. Sau khi giải phóng lock

Force unlock chỉ giải phóng cơ chế khóa; nó không sửa state và không hoàn tác những thay đổi đã xảy ra ở provider. Sau khi giải phóng:

- Kiểm tra operation trước đó đã dừng ở bước nào.
- Đối chiếu resource thực tế với state.
- Chạy refresh hoặc plan để phát hiện drift.
- Kiểm tra resource mồ côi hoặc thao tác chưa hoàn tất.
- Chỉ tiếp tục apply sau khi owner hiểu rõ thay đổi dự kiến.

Nếu kết quả provider chưa rõ, chuyển operation sang trạng thái cần đối soát thay vì khởi chạy một lệnh tạo mới.

## 7. Quyền truy cập state và backend

State thường nhạy cảm hơn file cấu hình IaC. Người có quyền đọc state có thể thấy giá trị provider trả về mà không xuất hiện trong code review. Người có quyền ghi state có thể thay đổi mapping resource, gây ra việc công cụ bỏ quản lý hoặc tác động nhầm tài nguyên.

Vì vậy, quyền truy cập cần được chia theo vai trò và phạm vi:

| Vai trò | Quyền backend gợi ý | Trách nhiệm |
|---|---|---|
| Developer | Đọc plan hoặc kết quả đã lọc; không mặc định đọc raw state production | Gửi yêu cầu và xem trạng thái |
| Plan runner | Đọc state và ghi lock metadata theo backend | Tạo plan, không apply nếu policy tách quyền |
| Apply runner | Đọc/ghi state và lock trong đúng phạm vi | Thực hiện apply được phê duyệt |
| State administrator | Quản trị backend, backup và migration | Xử lý sự cố đặc quyền |
| Auditor | Đọc audit log và metadata cần thiết | Kiểm tra lịch sử, không sửa state |
| Break-glass operator | Quyền tạm thời có phê duyệt | Phục hồi khẩn cấp có kiểm soát |

Quyền thực tế phụ thuộc backend. Một số backend cần quyền ghi object state, tạo/xóa lock object và đọc metadata. Không nên cấp quyền rộng trên toàn bucket nếu runner chỉ quản lý một state key.

### 7.1. Tách quyền backend và quyền provider

Có hai mặt phẳng quyền:

- **Backend permissions:** cho phép đọc, ghi, khóa, mở khóa và quản trị state.
- **Provider permissions:** cho phép tạo, sửa, xóa hoặc đọc tài nguyên thực tế.

Một runner có quyền đọc state chưa chắc cần quyền xóa resource. Một developer có thể được phép tạo plan nhưng không được apply vào production. Hãy cấp từng nhóm quyền theo đúng hành động cần thiết.

Tách riêng role theo môi trường và state key giúp giới hạn blast radius. Runner staging không nên có credentials để thay đổi production chỉ vì nó dùng chung một pipeline.

## 8. Danh tính workload và xác thực

CI runner hoặc worker của IDP nên dùng danh tính workload riêng thay vì chia sẻ access key tĩnh của một người dùng. Nếu nền tảng hỗ trợ, dùng OIDC hoặc cơ chế federation để đổi token ngắn hạn lấy credentials có scope giới hạn.

Một mô hình tham khảo:

1. Pipeline chạy trong repository hoặc project đã được xác thực.
2. Identity provider phát token có issuer, subject và audience phù hợp.
3. Cloud IAM kiểm tra claims và ánh xạ tới role cụ thể.
4. Runner nhận credentials ngắn hạn cho backend và provider.
5. Role chỉ cho phép thao tác trên state key và tài nguyên thuộc môi trường được giao.
6. Audit log ghi lại principal, run ID, operation ID và phạm vi thay đổi.

Không nên cấp một role quản trị chung cho mọi runner. Có thể tách plan role, apply role và state-admin role. Production apply có thể yêu cầu approval trước khi pipeline nhận credentials có quyền ghi provider.

### 8.1. Không dùng danh tính con người cho automation

Credentials của một nhân viên có thể bị thu hồi khi người đó nghỉ việc hoặc đổi vai trò. Nếu pipeline dùng chung credentials cá nhân, hoạt động tự động sẽ bị gián đoạn và audit khó phân biệt người với workload.

Mỗi automation nên có service identity hoặc workload identity riêng. Chủ sở hữu của identity cần được ghi nhận, quyền cần được rà soát định kỳ và credential phải có thời hạn hoặc cơ chế rotation.

## 9. Bảo vệ state chứa secret

State có thể chứa secret ngay cả khi output được đánh dấu sensitive. Đánh dấu sensitive thường kiểm soát cách hiển thị trong CLI hoặc giao diện; nó không bảo đảm giá trị bị loại khỏi state.

Các biện pháp cần áp dụng:

- Mã hóa khi truyền và khi lưu.
- Dùng KMS hoặc key management phù hợp với backend.
- Giới hạn quyền đọc raw state.
- Không tải state về máy developer nếu không cần.
- Không đính kèm state hoặc plan artifact vào ticket/chat công khai.
- Hạn chế log payload và output có thể chứa secret.
- Áp dụng retention cho state versions và backup.
- Kiểm tra quyền đối với bản sao, cache và artifact CI.
- Xoay secret nếu phát hiện state hoặc artifact bị lộ.

### 9.1. Remote state output cũng cần bảo vệ

Một module có thể chia sẻ output qua remote state để module khác sử dụng. Nhưng quyền đọc remote state có thể rộng hơn các output mà consumer thực sự cần, tùy backend và cách triển khai.

Nếu consumer chỉ cần endpoint hoặc resource ID, cân nhắc cung cấp contract qua API, catalog hoặc parameter store có phân quyền riêng thay vì cấp quyền đọc toàn bộ state. Chỉ chia sẻ những output cần thiết và không xuất secret nếu không có nhu cầu rõ ràng.

### 9.2. Plan artifact cũng có thể nhạy cảm

Saved plan có thể chứa giá trị và metadata từ state, kể cả dữ liệu nhạy cảm. Cần bảo vệ plan artifact bằng quyền truy cập, encryption và thời hạn lưu giữ tương tự state. Không lưu plan trong nơi mà mọi người có thể tải xuống.

## 10. Drift detection và đồng bộ state

Drift là sự khác biệt giữa cấu hình mong muốn, state mà công cụ đang lưu và hạ tầng thực tế. Drift có thể phát sinh khi:

- Người vận hành sửa resource trực tiếp trên console.
- Một automation khác thay đổi tài nguyên.
- Provider cập nhật thuộc tính mặc định.
- Resource bị xóa ngoài IaC.
- Một thao tác apply chỉ hoàn tất một phần.
- State được khôi phục từ bản backup cũ.

Drift detection giúp phát hiện chênh lệch, nhưng không phải mọi drift đều nên tự động sửa. Một thay đổi thủ công có thể là hotfix production đang được điều tra. Nếu IDP tự động apply ngay, nó có thể ghi đè hotfix và làm sự cố nghiêm trọng hơn.

### 10.1. Phân loại drift

| Loại drift | Ví dụ | Hành động phù hợp |
|---|---|---|
| Expected provider normalization | Provider chuẩn hóa tag hoặc giá trị mặc định | Xác minh và cập nhật mapping nếu cần |
| Approved manual change | Hotfix đã được phê duyệt | Ghi nhận, cập nhật IaC hoặc revert theo kế hoạch |
| Unauthorized change | Mở firewall rule ngoài quy trình | Cảnh báo, đánh giá rủi ro và khôi phục theo policy |
| Missing resource | Resource bị xóa ngoài IaC | Xác định có cần recreate hoặc retire |
| Partial apply | Một số resource tạo xong, bước sau thất bại | Reconcile từng resource trước khi retry |

### 10.2. Refresh và plan

Quy trình drift detection nên đọc trạng thái provider, so sánh với state và cấu hình, sau đó tạo báo cáo hoặc plan để owner xem xét. Với Terraform, có thể dùng refresh-only plan để đánh giá thay đổi quan sát được trước khi cập nhật state. Không nên áp dụng refresh hoặc apply tự động cho mọi môi trường nếu chưa có policy rõ.

Một workflow an toàn:

1. Chạy refresh/plan với quyền đọc cần thiết.
2. Phân loại thay đổi và mức độ ảnh hưởng.
3. Đối chiếu change request, incident hoặc maintenance window.
4. Yêu cầu approval nếu thay đổi tác động production hoặc security boundary.
5. Cập nhật cấu hình hoặc state theo đúng nguyên nhân.
6. Chạy plan mới và lưu kết quả.

## 11. Thay đổi cấu trúc state và quyền sở hữu resource

Trong vòng đời IDP, resource có thể đổi tên trong cấu hình, chuyển module, được import từ hệ thống hiện hữu hoặc chuyển sang state khác. Những thao tác này cần bảo toàn mapping giữa địa chỉ IaC và tài nguyên vật lý.

### 11.1. Đổi địa chỉ resource

Nếu chỉ đổi tên resource trong cấu hình nhưng không thông báo cho state, công cụ có thể hiểu đó là xóa resource cũ và tạo resource mới. Với tài nguyên có dữ liệu, điều này có thể gây gián đoạn hoặc mất dữ liệu.

Dùng cơ chế move hoặc state migration phù hợp với công cụ để thể hiện rằng cùng một resource logic đã chuyển địa chỉ. Với Terraform, lệnh state mv hoặc moved block có thể được dùng theo tình huống và phiên bản.

~~~hcl
moved {
  from = aws_db_instance.order
  to   = module.database.aws_db_instance.this
}
~~~

Ví dụ này minh họa một resource được chuyển từ địa chỉ cũ sang địa chỉ trong module. Cần xác minh plan cho thấy thao tác move trong state, không phải destroy/create ngoài ý muốn.

### 11.2. Import tài nguyên hiện hữu

Khi IDP tiếp nhận một tài nguyên đã tồn tại, import liên kết đối tượng thực tế với địa chỉ resource trong state. Import không tự bảo đảm cấu hình đã đúng. Sau import, cần viết cấu hình khớp với thuộc tính thực tế và xem plan để tránh một lần apply thay đổi ngoài ý muốn.

Một resource không nên được import vào hai state có thẩm quyền khác nhau. Trước khi import, cần kiểm tra inventory và state hiện tại để tránh quản lý trùng.

### 11.3. State rm không phải destroy

Thao tác loại bỏ một resource khỏi state chỉ bỏ mapping quản lý trong IaC. Nó không nhất thiết xóa đối tượng thực tế ở provider. Nếu sau đó một state khác không tiếp nhận resource, đối tượng có thể trở thành tài nguyên không còn được quản lý.

Ngược lại, destroy có thể xóa tài nguyên thật. Người vận hành cần phân biệt rõ hành động thay đổi mapping với hành động thu hồi tài nguyên và kiểm tra plan trước khi thực hiện.

## 12. Di chuyển backend hoặc state

Di chuyển state sang backend mới, tách state hoặc hợp nhất state là thao tác quản trị có rủi ro. Cần có kế hoạch chuyển đổi và cửa sổ ngừng ghi để tránh hai backend cùng được sử dụng.

Quy trình di chuyển backend có thể gồm:

1. Xác định state key, owner, writer và các pipeline đang sử dụng.
2. Thông báo cửa sổ thay đổi và tạm dừng apply.
3. Tạo backup mã hóa của state hiện tại.
4. Cấu hình backend đích, quyền truy cập, mã hóa, versioning và lock.
5. Dùng cơ chế migrate state được công cụ hỗ trợ.
6. Xác minh state đích có cùng resource mapping và metadata cần thiết.
7. Chạy plan chỉ đọc hoặc kiểm tra không tạo thay đổi ngoài ý muốn.
8. Cập nhật CI, portal và developer tooling sang backend mới.
9. Chỉ mở lại writer khi xác nhận lock và quyền hoạt động.
10. Giữ backend cũ ở chế độ read-only trong thời gian rollback đã định, sau đó lưu trữ hoặc xóa theo policy.

Với Terraform, quá trình khởi tạo lại backend có thể hỗ trợ migrate state bằng tùy chọn tương ứng của lệnh init. Cần dùng đúng hướng dẫn cho backend và phiên bản đang chạy; không tự sao chép object state trong lúc có writer hoạt động.

### 12.1. Tách hoặc chuyển resource giữa hai state

Khi chuyển resource từ state A sang state B:

- Xác định owner mới và xác nhận cả hai state.
- Dừng writer ở cả hai phạm vi.
- Backup cả hai state.
- Dùng quy trình move/import được hỗ trợ để chuyển mapping.
- Xác minh state B quản lý đúng external ID.
- Chỉ bỏ mapping ở state A sau khi state B đã tiếp nhận thành công.
- Chạy plan ở cả hai phía để bảo đảm không còn đề xuất destroy/create ngoài ý muốn.
- Mở lại pipeline và cập nhật dependency contract.

Không để cả hai state cùng quản lý một đối tượng vật lý trong giai đoạn dài hạn. Nếu cần chuyển giao tạm thời, phải có một workflow có coordination và mốc hoàn tất cụ thể.

## 13. Backup và phục hồi state

State cần được bảo vệ khỏi xóa nhầm, hỏng dữ liệu, lỗi migration và thay đổi ngoài ý muốn. Các cơ chế có thể gồm:

- Versioning ở object storage hoặc snapshot ở backend.
- Backup định kỳ và trước thao tác state administration.
- Mã hóa backup và giới hạn quyền khôi phục.
- Retention phù hợp với criticality và chính sách dữ liệu.
- Kiểm tra tính toàn vẹn và khả năng đọc của backup.
- Thử nghiệm restore trong môi trường kiểm soát.
- Audit người tạo, tải xuống và phục hồi state.

### 13.1. Quy trình phục hồi

Nếu state bị mất hoặc hỏng:

1. Dừng các pipeline và runner có thể ghi state.
2. Xác định state key và thời điểm cuối cùng được xác nhận hợp lệ.
3. Kiểm tra version history, backup và audit log.
4. Chọn bản phục hồi phù hợp, cân nhắc những apply đã xảy ra sau thời điểm backup.
5. Khôi phục vào backend hoặc key tạm thời để kiểm tra trước.
6. Đối chiếu mapping với inventory của provider.
7. Xử lý resource được tạo sau backup bằng import hoặc reconciliation.
8. Chỉ chuyển bản phục hồi thành state chính thức khi owner xác nhận.
9. Chạy plan để phát hiện drift và xem xét từng đề xuất.
10. Mở lại writer sau khi có bằng chứng state và hạ tầng đã nhất quán.

Khôi phục state cũ có thể làm mất mapping của resource mới được tạo sau thời điểm backup. Không được ngay lập tức apply một plan lớn sau restore vì công cụ có thể đề xuất tạo lại hoặc xóa nhầm tài nguyên.

### 13.2. State recovery không phải rollback hạ tầng

Khôi phục state chỉ khôi phục dữ liệu quản lý. Nó không tự hoàn tác thay đổi đã xảy ra ở cloud. Nếu một database bị xóa, restore state cũ không làm database xuất hiện lại. Nếu một resource mới được tạo sau backup, state cũ có thể không biết nó tồn tại.

Cần phân biệt:

- Restore state: phục hồi mapping và metadata IaC.
- Resource recovery: khôi phục hoặc tái tạo tài nguyên thực tế.
- Data recovery: phục hồi dữ liệu ứng dụng từ backup chuyên biệt.

Ba quy trình có thể liên quan nhưng cần owner, thời hạn và kiểm tra riêng.

## 14. Audit và quan sát hoạt động state

Một IDP nên ghi nhận ai đã truy cập state, ai lấy lock, ai chạy plan/apply, ai force-unlock và ai thực hiện migration hoặc restore.

Audit event nên có:

- Actor identity và workload identity.
- State key, backend và môi trường.
- Operation ID, CI run ID và correlation ID.
- Hành động: read, lock, unlock, plan, apply, import, move, migrate hoặc restore.
- Thời điểm bắt đầu/kết thúc và kết quả.
- Approval hoặc change request liên quan.
- Lock ID khi thao tác quản trị lock.
- Mã lỗi hoặc lý do thất bại.

Không nên ghi raw state hoặc secret vào audit log. Log chỉ cần đủ thông tin để truy vết thao tác, còn nội dung state phải ở kho bảo vệ riêng.

### 14.1. Metrics cần theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| State backend availability | Đo khả năng truy cập backend |
| Lock acquisition latency | Đo thời gian chờ lấy lock |
| Lock contention rate | Phát hiện nhiều operation tranh chấp cùng state |
| Stale lock count/age | Phát hiện lock tồn tại bất thường |
| Force-unlock count | Theo dõi thao tác can thiệp thủ công |
| State size and version growth | Phát hiện state phình to hoặc lưu quá nhiều version |
| Apply failure rate | Đo độ ổn định của provisioning |
| Drift detection findings | Theo dõi chênh lệch giữa config, state và provider |
| State restore test success | Đo khả năng phục hồi thực tế |
| Unauthorized access attempts | Phát hiện truy cập backend không hợp lệ |

Metrics nên phân tách theo state key, môi trường, owner và runner type. Lock contention cao có thể cho thấy state đang quá rộng hoặc workflow chưa được điều phối theo state key.

## 15. Ví dụ end-to-end: cấp phát database cho một service

Giả sử team Commerce yêu cầu một database PostgreSQL cho order-service ở staging.

**Bước 1: Tiếp nhận yêu cầu.** Portal xác thực người dùng, kiểm tra owner, quota, policy và xác định state key thuộc service order ở staging.

**Bước 2: Tạo operation.** IDP lưu operation và đưa vào queue theo state key. Các yêu cầu khác tác động cùng state được xếp hàng hoặc chờ theo chính sách.

**Bước 3: Lấy danh tính workload.** Worker nhận credentials ngắn hạn thông qua workload identity. Role chỉ cho phép truy cập backend state của order-service staging và tạo các loại resource được phê duyệt.

**Bước 4: Lấy lock.** Worker dùng backend lock để bảo đảm không có runner khác cùng sửa state. Nếu lock đang được giữ, operation chờ và hiển thị thông tin trạng thái.

**Bước 5: Plan.** Công cụ đọc state, refresh dữ liệu provider và tạo plan. Policy engine kiểm tra network, encryption, backup, tagging và quota. Plan artifact được lưu ở nơi có quyền truy cập giới hạn.

**Bước 6: Approval và apply.** Với staging, policy có thể cho phép tự động apply. Với production, workflow có thể yêu cầu approval. Worker apply trong cùng state lock.

**Bước 7: Lưu kết quả.** Backend ghi state mới, worker lưu operation result, resource ID và audit event. Lock được nhả sau khi thao tác kết thúc.

**Bước 8: Cập nhật catalog.** IDP liên kết database với service, environment, owner, dashboard và backup policy. Portal hiển thị resource đã sẵn sàng.

**Bước 9: Drift detection.** Một lịch kiểm tra định kỳ phát hiện nếu database bị thay đổi ngoài IaC. IDP tạo finding để owner đánh giá, không tự động ghi đè mọi thay đổi.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP
    participant Worker as IaC Worker
    participant Backend as State Backend
    participant Cloud as Cloud Provider
    Dev->>IDP: Yêu cầu database staging
    IDP->>IDP: Kiểm tra identity, quota và policy
    IDP->>Worker: Tạo operation theo state key
    Worker->>Backend: Lấy state lock
    Backend-->>Worker: Lock granted
    Worker->>Backend: Đọc state
    Worker->>Cloud: Refresh và tạo plan
    Cloud-->>Worker: Trạng thái tài nguyên
    Worker->>IDP: Gửi plan để policy/approval
    IDP-->>Worker: Cho phép apply
    Worker->>Cloud: Tạo database
    Cloud-->>Worker: Resource ID
    Worker->>Backend: Ghi state mới
    Worker->>Backend: Nhả lock
    Worker->>IDP: Operation succeeded
    IDP->>Dev: Hiển thị database và trạng thái
~~~

Sơ đồ mô tả một luồng tham khảo. Trong triển khai thực tế, backend có thể tự xử lý lock, provider có thể có bước bất đồng bộ và operation có thể cần reconciliation nếu worker mất kết nối sau khi provider đã tạo resource.

## 16. Quy trình xử lý sự cố state và lock

Khi một operation bị treo hoặc state backend không truy cập được, cần phân loại nguyên nhân trước khi can thiệp:

| Triệu chứng | Khả năng nguyên nhân | Hành động đầu tiên |
|---|---|---|
| Không lấy được lock | Một apply khác đang chạy hoặc stale lock | Tìm operation owner và xác minh trạng thái |
| Backend access denied | Workload identity hoặc IAM policy sai | Kiểm tra principal, scope và role |
| State version conflict | Writer khác cập nhật state hoặc plan đã cũ | Đọc lại state và tạo plan mới |
| Resource tồn tại nhưng state không có | Import thiếu hoặc state phục hồi cũ | Reconcile và xác định owner |
| State có resource nhưng provider không tìm thấy | Resource bị xóa ngoài IaC hoặc mapping lỗi | Kiểm tra inventory và plan trước khi recreate |
| Backend unavailable | Sự cố storage, network hoặc KMS | Dừng writer và khôi phục dịch vụ backend |
| Apply thất bại giữa chừng | Provider error hoặc một bước workflow lỗi | Đọc state, kiểm tra resource thực tế và tiếp tục từ trạng thái đã xác minh |

Một runbook tốt không bắt đầu bằng force-unlock hoặc xóa state. Nó bắt đầu bằng việc xác định operation, state key, owner, lock holder và trạng thái thực tế ở provider.

### 16.1. Điều kiện mở lại apply

Chỉ mở lại apply khi:

- Không còn writer cũ hoạt động.
- State backend có thể đọc/ghi và lock hoạt động.
- Operation trước đã được xác định là hoàn tất, thất bại hoặc cần reconciliation.
- Resource thực tế đã được đối chiếu với state.
- Owner hiểu các thay đổi mà plan tiếp theo đề xuất.
- Quyền runner và approval phù hợp với môi trường.

Nếu chưa xác định được kết quả của side effect, giữ operation ở trạng thái cần xử lý và không tạo operation mới có thể gây trùng.

## 17. Những lỗi thiết kế thường gặp

- **Dùng local state cho nhiều người:** các bản state phân nhánh và không có coordination chung.
- **Dùng một state khổng lồ:** lock contention, plan lâu và blast radius lớn.
- **Một resource có nhiều state owner:** các lần apply ghi đè và tạo drift.
- **Coi lock là authorization:** người có quyền backend vẫn có thể sửa state trực tiếp.
- **Coi workspace là ranh giới bảo mật:** quyền backend dùng chung có thể cho phép truy cập state khác.
- **Cấp quyền đọc raw state cho mọi developer:** dễ làm lộ secret và thông tin nội bộ.
- **Dùng credentials cá nhân cho runner:** khó audit, rotation và duy trì khi nhân sự thay đổi.
- **Không mã hóa backup hoặc plan artifact:** bản sao state vẫn có thể bị lộ.
- **Force-unlock khi chưa xác minh:** hai tiến trình có thể cùng thay đổi một state.
- **Xóa lock record thủ công:** bỏ qua quy trình và metadata của công cụ.
- **Khôi phục state cũ rồi apply ngay:** có thể tạo lại hoặc xóa nhầm tài nguyên.
- **Dùng state rm như một cách destroy:** resource vật lý vẫn tồn tại nhưng mất mapping quản lý.
- **Tự động sửa mọi drift:** có thể ghi đè hotfix hoặc thay đổi đã được phê duyệt.
- **Không kiểm tra khả năng restore:** backup tồn tại nhưng không chắc có thể phục hồi đúng.

## 18. Checklist thiết kế cho IDP

Trước khi đưa một state vào vận hành, đội nền tảng nên xác nhận:

- [ ] State có backend từ xa phù hợp và một owner rõ ràng.
- [ ] State key thể hiện đúng tenant, môi trường và ranh giới quản lý.
- [ ] Mỗi tài nguyên vật lý chỉ có một state owner có thẩm quyền.
- [ ] Backend có locking hoặc orchestration bảo vệ concurrency.
- [ ] CI, portal và CLI đều tuân thủ cùng cơ chế lock.
- [ ] Quyền đọc, ghi, lock, admin và audit được tách biệt.
- [ ] Runner dùng workload identity và credentials ngắn hạn.
- [ ] Backend permissions và provider permissions được giới hạn riêng.
- [ ] State, backup và plan artifact được mã hóa và kiểm soát truy cập.
- [ ] Có chính sách retention và versioning.
- [ ] Có runbook stale lock, force-unlock và state recovery.
- [ ] Có quy trình migration backend và chuyển resource giữa state.
- [ ] Có drift detection và quy tắc phê duyệt thay đổi.
- [ ] Có audit event và metrics cho lock, apply, restore và truy cập.
- [ ] Đã thử nghiệm phục hồi state và đối soát với provider.

## 19. Lộ trình triển khai năng lực state management

IDP có thể triển khai theo các giai đoạn:

1. **Chuẩn hóa state boundary:** xác định owner, tenant, môi trường và resource thuộc từng state.
2. **Chuyển sang remote backend:** cấu hình mã hóa, versioning, backup và naming convention.
3. **Bật locking:** xác nhận backend hỗ trợ lock và tất cả writer dùng cùng cơ chế.
4. **Thiết kế IAM:** tách plan, apply, state admin, auditor và break-glass role.
5. **Chuẩn hóa workload identity:** dùng token ngắn hạn, ràng buộc repository/project và môi trường.
6. **Tích hợp operation queue:** tuần tự hóa workflow theo state key và hiển thị trạng thái cho developer.
7. **Bảo vệ dữ liệu nhạy cảm:** hạn chế state download, remote state output và plan artifact.
8. **Thiết lập drift/recovery:** có lịch đối soát, backup test và runbook xử lý sự cố.
9. **Đo lường:** theo dõi lock contention, backend availability, stale lock, restore và unauthorized access.
10. **Mở rộng có kiểm soát:** áp dụng cho các capability và service tiếp theo sau khi thử nghiệm thành công.

Nên bắt đầu với một state không quá quan trọng ở môi trường staging để kiểm tra backend, lock và IAM. Sau đó thử nghiệm một workflow production có approval, backup và recovery đã được xác minh trước khi mở rộng.

## 20. Kết luận

Quản lý state, locking và access control là nền tảng để IDP vận hành IaC an toàn trong môi trường nhiều người và nhiều workflow. Configuration mô tả trạng thái mong muốn; provider giữ tài nguyên thực tế; state liên kết địa chỉ resource với đối tượng thực tế và metadata cần cho quá trình lập kế hoạch. Remote backend giúp nhiều runner dùng chung một nguồn state, còn locking bảo vệ state khỏi các lần ghi đồng thời.

Quyền truy cập cần được chia theo state key, môi trường và vai trò; workload nên dùng danh tính riêng cùng credentials ngắn hạn; state, backup và plan artifact phải được bảo vệ như dữ liệu nhạy cảm. Khi có quy trình xử lý stale lock, drift, migration và recovery, IDP có thể cấp phát hạ tầng có kiểm soát, giới hạn blast radius và duy trì khả năng truy vết khi có sự cố.

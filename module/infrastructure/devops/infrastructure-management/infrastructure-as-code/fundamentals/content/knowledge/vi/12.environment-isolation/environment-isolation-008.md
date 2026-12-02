# Môi trường tạm thời: đặt hạn dùng, theo dõi và thu hồi

Trong quá trình phát triển và kiểm thử, nhóm thường cần tạo một môi trường riêng để thử thay đổi mà không ảnh hưởng đến staging hoặc production. Môi trường này có thể phục vụ một pull request, một nhánh tính năng, một buổi trình diễn, một bài kiểm thử tích hợp hoặc một thử nghiệm ngắn hạn. Khi công việc kết thúc, môi trường không còn cần thiết nhưng tài nguyên vẫn có thể tiếp tục chạy, lưu trữ dữ liệu và phát sinh chi phí nếu không được thu hồi.

**Môi trường tạm thời (temporary environment)** là môi trường được tạo cho một mục đích và khoảng thời gian xác định, có chủ sở hữu, dấu vết quản lý và quy trình kết thúc rõ ràng. Đặt hạn dùng (time to live - TTL) giúp xác định thời điểm môi trường hết hạn. Theo dõi giúp biết môi trường nào đang hoạt động, ai chịu trách nhiệm và trạng thái thu hồi ra sao. Thu hồi có kiểm soát giúp giải phóng tài nguyên, quyền truy cập và dữ liệu theo chính sách.

Trong module DEVOPS_IAC_FUNDAMENTALS, IaC giúp tạo và quản lý các môi trường này theo cách nhất quán. Tuy nhiên, việc tạo được môi trường bằng mã chưa đủ: vòng đời cần bao gồm cấp phát, gia hạn, hết hạn, dọn dẹp, xác minh và xử lý lỗi.

## 1. Vì sao cần môi trường tạm thời?

Môi trường tạm thời cho phép kiểm tra một thay đổi trong điều kiện gần với môi trường thật mà không phải duy trì một môi trường cố định cho mọi nhánh hoặc mọi người dùng.

Một số trường hợp thường gặp:

- **Preview environment cho pull request:** mỗi pull request có một phiên bản ứng dụng và hạ tầng riêng để người review kiểm tra.
- **Môi trường kiểm thử tích hợp:** tạo các dịch vụ phụ thuộc, mạng và dữ liệu kiểm thử để chạy một bộ test.
- **Sandbox cho nhà phát triển:** cung cấp không gian thử nghiệm riêng trong một khoảng thời gian giới hạn.
- **Môi trường demo:** dựng hệ thống phục vụ buổi trình diễn hoặc workshop, sau đó tự động thu hồi.
- **Thử nghiệm hiệu năng hoặc khả năng phục hồi:** tạo tài nguyên theo kịch bản, thu thập kết quả rồi xóa khi kết thúc.

Môi trường tạm thời giúp giảm thời gian chờ cấp phát, hạn chế xung đột giữa các nhóm và làm cho kiểm thử có thể lặp lại. Chúng cũng giúp nhóm trả chi phí theo thời gian sử dụng thay vì duy trì mọi môi trường liên tục.

Tuy nhiên, mỗi môi trường mới tạo thêm tài nguyên, danh tính, quyền truy cập, điểm kết nối và dữ liệu. Nếu không có ranh giới và quy trình thu hồi, số lượng môi trường có thể tăng không kiểm soát, gây lãng phí và mở rộng bề mặt tấn công.

## 2. Xác định vòng đời trước khi tạo môi trường

Một môi trường tạm thời cần có trạng thái vòng đời được xác định rõ. Có thể sử dụng các trạng thái sau:

| Trạng thái | Ý nghĩa | Hành động chính |
| --- | --- | --- |
| Requested | Có yêu cầu tạo môi trường | Kiểm tra người yêu cầu, mục đích, thời hạn và quota |
| Provisioning | Đang tạo tài nguyên | Chạy IaC, ghi nhận ID và kết quả cấp phát |
| Ready | Đã sẵn sàng sử dụng | Chạy smoke test và công bố endpoint cho đúng đối tượng |
| Active | Đang được sử dụng | Theo dõi TTL, owner, hoạt động và chi phí |
| Expiring | Sắp hết hạn | Thông báo owner, cho phép gia hạn theo chính sách |
| Cleanup pending | Đã hết hạn hoặc được yêu cầu kết thúc | Kiểm tra điều kiện an toàn và lập kế hoạch thu hồi |
| Cleaning | Đang thu hồi | Xóa tài nguyên theo thứ tự, thu hồi quyền và ghi log |
| Deleted | Đã thu hồi và xác minh | Lưu bằng chứng, cập nhật inventory |
| Failed / Quarantined | Tạo hoặc thu hồi gặp lỗi, cần xử lý | Giữ thông tin chẩn đoán, retry có giới hạn hoặc chuyển người vận hành |

Trạng thái Ready hoặc Active không nên chỉ dựa vào việc máy ảo đang chạy. Môi trường chỉ nên được coi là sẵn sàng khi tài nguyên cần thiết đã được tạo, cấu hình đã áp dụng và kiểm tra sức khỏe đạt yêu cầu.

Tương tự, trạng thái Deleted cần được xác nhận bằng việc kiểm tra tài nguyên thuộc phạm vi quản lý đã được thu hồi hoặc chuyển sang chính sách lưu giữ đã định nghĩa. Một job kết thúc với mã thoát thành công không phải lúc nào cũng đủ để chứng minh không còn tài nguyên mồ côi.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> Ready
    Provisioning --> Failed
    Ready --> Active
    Active --> Expiring
    Expiring --> Active: Gia hạn được duyệt
    Expiring --> CleanupPending: Hết hạn
    Active --> CleanupPending: Đóng yêu cầu
    CleanupPending --> Cleaning
    Cleaning --> Deleted
    Cleaning --> Failed
    Failed --> Provisioning: Khởi tạo lại có kiểm soát
    Failed --> Cleaning: Phục hồi và thu hồi
    Deleted --> [*]
~~~

## 3. Đặt TTL và thời điểm hết hạn

TTL xác định khoảng thời gian môi trường được phép tồn tại. Nhóm có thể định nghĩa TTL theo loại môi trường, mục đích hoặc mức độ rủi ro.

Ví dụ về chính sách minh họa:

| Loại môi trường | TTL mặc định | Gia hạn |
| --- | --- | --- |
| Preview theo pull request | 3 ngày sau lần cập nhật cuối hoặc khi pull request đóng | Tự gia hạn khi có hoạt động hợp lệ; có giới hạn tối đa |
| Môi trường kiểm thử tích hợp | 24 giờ | Gia hạn bởi pipeline kiểm thử hoặc owner |
| Sandbox cá nhân | 7 ngày | Owner yêu cầu gia hạn, tối đa theo chính sách |
| Demo hoặc workshop | Đến thời điểm kết thúc đã khai báo | Cần người chịu trách nhiệm xác nhận |
| Thử nghiệm hiệu năng | Theo cửa sổ thử nghiệm được phê duyệt | Không tự gia hạn nếu có chi phí hoặc tải cao |

Các thời lượng trên chỉ là ví dụ. Tổ chức cần chọn TTL dựa trên thời gian công việc, chi phí, loại dữ liệu và mức độ nhạy cảm của môi trường.

### 3.1. Dùng thời điểm hết hạn cụ thể

Một cách dễ quản lý là ghi thời điểm hết hạn theo chuẩn thời gian có múi giờ, chẳng hạn RFC 3339/ISO 8601. Ví dụ: 2026-12-05T09:00:00Z. Bộ phận quản lý vòng đời có thể so sánh thời điểm hiện tại với giá trị này để tìm môi trường cần cảnh báo hoặc thu hồi.

Nên lưu cả thời điểm tạo và thời điểm hết hạn. TTL chỉ là khoảng thời gian; expires_at là mốc cụ thể giúp các hệ thống khác nhau diễn giải nhất quán.

### 3.2. Không tự làm mới TTL ở mọi lần apply

Thời điểm hết hạn cần ổn định trong một vòng đời. Nếu cấu hình tính expires_at bằng thời gian hiện tại mỗi lần Terraform chạy, mỗi lần plan/apply có thể lại đẩy hạn dùng về phía trước. Khi đó, môi trường có thể không bao giờ hết hạn vì chính pipeline triển khai đã liên tục gia hạn nó.

Thay vào đó, pipeline tạo môi trường nên tính expires_at một lần và truyền giá trị cố định vào IaC. Giá trị chỉ thay đổi khi có yêu cầu gia hạn được ghi nhận. Có thể lưu thời điểm tạo và hạn dùng trong inventory hoặc metadata của môi trường để bộ phận dọn dẹp đọc được mà không cần suy luận từ lịch sử job.

### 3.3. Gia hạn phải có điều kiện

Không nên gia hạn vô thời hạn chỉ vì môi trường còn tồn tại hoặc một job bất kỳ vừa chạy. Chính sách gia hạn nên xác định:

- Ai được quyền yêu cầu gia hạn?
- Môi trường có đang được sử dụng hoặc có công việc còn mở không?
- TTL tối đa và số lần gia hạn là bao nhiêu?
- Có cần người chịu trách nhiệm phê duyệt không?
- Mọi lần gia hạn được ghi nhận ở đâu?

Với preview environment, hoạt động mới trên pull request có thể gia hạn trong giới hạn. Với sandbox có dữ liệu nhạy cảm hoặc môi trường thử nghiệm tốn kém, có thể yêu cầu phê duyệt rõ ràng.

## 4. Gắn metadata để nhận diện và theo dõi

TTL chỉ có tác dụng khi hệ thống biết tài nguyên nào thuộc môi trường nào và ai chịu trách nhiệm. Vì vậy, tài nguyên nên được gắn nhãn hoặc tag thống nhất.

Một bộ metadata tham khảo:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| environment_id | pr-482-api | Định danh duy nhất của môi trường |
| environment_type | preview | Phân loại môi trường |
| owner | team-platform hoặc user ID nội bộ | Xác định người/nhóm chịu trách nhiệm |
| created_at | 2026-12-02T09:00:00Z | Thời điểm tạo |
| expires_at | 2026-12-05T09:00:00Z | Thời điểm hết hạn |
| source_ref | pull/482 | Liên kết với pull request, nhánh hoặc yêu cầu |
| managed_by | DEVOPS_IAC_FUNDAMENTALS | Nhận diện hệ thống quản lý |
| cost_center | engineering | Phân bổ chi phí |
| lifecycle_state | active | Theo dõi trạng thái vòng đời |

Tên tag cụ thể phụ thuộc quy ước của nền tảng. Cần dùng một bộ khóa nhất quán, tránh nhiều tên khác nhau cho cùng một ý nghĩa. Không đưa secret, token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm vào tag vì metadata thường được hiển thị rộng và có thể xuất hiện trong báo cáo chi phí.

Ví dụ cấu hình tag trong Terraform:

~~~hcl
variable "environment_id" {
  type = string
}

variable "owner" {
  type = string
}

variable "created_at" {
  type = string
}

variable "expires_at" {
  type = string
}

locals {
  common_tags = {
    EnvironmentId = var.environment_id
    Environment   = "temporary"
    Owner         = var.owner
    CreatedAt     = var.created_at
    ExpiresAt     = var.expires_at
    ManagedBy     = "iac"
  }
}
~~~

Giá trị created_at và expires_at nên được cung cấp ổn định từ pipeline hoặc nguồn quản lý vòng đời. Module không nên tự thay đổi các mốc này trong mỗi lần chạy.

Không phải tài nguyên nào cũng hỗ trợ tag. Với tài nguyên không hỗ trợ metadata, cần duy trì ánh xạ trong inventory trung tâm hoặc đặt chúng trong một phạm vi riêng có thể xác định bằng quan hệ sở hữu.

## 5. Cô lập môi trường tạm thời

Môi trường tạm thời vẫn cần ranh giới bảo mật và vận hành rõ ràng. Mục tiêu là giới hạn ảnh hưởng nếu mã kiểm thử sai, credential bị lộ hoặc môi trường bị xóa nhầm.

### 5.1. Cô lập tài nguyên và phạm vi quản lý

Có thể tạo môi trường trong resource group, project, account, subscription, namespace hoặc workspace riêng tùy nền tảng. Ranh giới riêng giúp:

- Theo dõi chi phí theo môi trường.
- Áp dụng quota và policy phù hợp.
- Giới hạn quyền xóa trong phạm vi môi trường.
- Dễ xác định tài nguyên liên quan khi thu hồi.
- Tránh một lần destroy ảnh hưởng đến tài nguyên dùng chung.

Nếu dùng chung mạng, registry, cluster hoặc dịch vụ nền, cần phân định rõ phần nào thuộc môi trường tạm thời và phần nào là tài nguyên dùng chung. Chỉ tài nguyên được xác định thuộc môi trường mới nằm trong phạm vi thu hồi tự động.

### 5.2. Cô lập state và quyền truy cập

Mỗi môi trường tạm thời cần state riêng hoặc một cơ chế quản lý state có ranh giới tương đương. State phải được khóa khi có thao tác ghi để tránh hai pipeline đồng thời apply hoặc destroy cùng môi trường.

Terraform workspace có thể giúp tách state theo workspace, nhưng workspace không tự tạo ranh giới bảo mật mạnh. Các workspace vẫn có thể dùng chung backend, credential và quyền truy cập. Nếu cần cô lập mạnh giữa nhóm hoặc môi trường, nên dùng backend, account/project hoặc danh tính riêng theo chính sách nền tảng.

Quyền của pipeline tạo môi trường nên giới hạn vào phạm vi tài nguyên cần thiết. Quyền thu hồi cũng nên được giới hạn theo environment_id hoặc resource group tương ứng, tránh dùng một credential rộng có thể xóa cả tài nguyên production.

### 5.3. Không dùng dữ liệu production tùy tiện

Môi trường tạm thời thường được tạo từ pull request hoặc mã do nhiều người đóng góp. Không nên tự động sao chép dữ liệu production hoặc cấp secret production cho môi trường này.

Ưu tiên dữ liệu tổng hợp, dữ liệu giả lập hoặc dữ liệu đã ẩn danh. Nếu cần dữ liệu gần thực tế, phải có quy trình phê duyệt, giới hạn truy cập, thời gian lưu giữ và cách xóa. Secret của môi trường tạm thời nên riêng biệt, ngắn hạn và có thể thu hồi khi môi trường kết thúc.

Đặc biệt, pipeline chạy mã từ pull request bên ngoài cần được cô lập khỏi credential có quyền truy cập production. Mã kiểm thử có thể thực thi script tùy ý; vì vậy, không cấp quyền rộng chỉ để việc tạo preview environment thuận tiện hơn.

## 6. Theo dõi inventory và trạng thái môi trường

Tag trên từng tài nguyên là nguồn dữ liệu hữu ích nhưng không phải lúc nào cũng đủ. Một inventory trung tâm giúp tổng hợp toàn bộ môi trường và trạng thái vòng đời.

Một bản ghi inventory có thể gồm:

- environment_id và loại môi trường.
- owner, nhóm và liên kết tới yêu cầu nguồn.
- created_at, expires_at và lần gia hạn gần nhất.
- account/project/resource group hoặc namespace chứa môi trường.
- backend/state key hoặc định danh workspace.
- trạng thái provisioning, active, cleanup hoặc failed.
- kết quả kiểm tra sức khỏe và lần quan sát cuối.
- chi phí ước tính hoặc thông tin phân bổ chi phí.

Inventory có thể được lưu trong cơ sở dữ liệu, dịch vụ quản lý môi trường hoặc hệ thống metadata nội bộ. Điều quan trọng là xác định nguồn nào có thẩm quyền khi tag và inventory không khớp.

### 6.1. Các tín hiệu cần theo dõi

Nhóm vận hành nên theo dõi:

- Số môi trường đang hoạt động và số môi trường sắp hết hạn.
- Môi trường đã quá hạn nhưng vẫn còn tài nguyên.
- Môi trường tạo thất bại hoặc chưa hoàn tất bootstrap.
- Môi trường có owner không hợp lệ hoặc thiếu metadata.
- Tài nguyên không có environment_id hoặc không ánh xạ được vào inventory.
- Chi phí theo owner, nhóm, loại môi trường và tuổi đời.
- Tỷ lệ cleanup thành công, số lần retry và thời gian thu hồi trung bình.

Các cảnh báo này giúp phát hiện cả tài nguyên mồ côi lẫn lỗi trong chính quy trình tự động hóa.

### 6.2. Báo trước khi hết hạn

Thông báo trước thời điểm hết hạn giúp owner có cơ hội hoàn tất công việc hoặc yêu cầu gia hạn. Có thể gửi cảnh báo theo các mốc, ví dụ trước 24 giờ và trước 1 giờ. Thông báo nên chứa environment_id, owner, expires_at, liên kết nguồn và cách yêu cầu gia hạn.

Nếu owner không phản hồi, hệ thống tiếp tục theo chính sách đã công bố. Không nên để một thông báo không được đọc làm môi trường tồn tại vô thời hạn.

## 7. Tự động thu hồi theo lịch

Một bộ phận dọn dẹp (cleanup controller hoặc janitor) có thể chạy định kỳ để tìm môi trường hết hạn. Quy trình nên tách bước tìm kiếm, kiểm tra điều kiện, lập kế hoạch và thực hiện thu hồi.

~~~mermaid
flowchart TD
    A["Lịch chạy cleanup"] --> B["Đọc inventory và metadata"]
    B --> C["Tìm môi trường hết hạn"]
    C --> D["Kiểm tra owner, trạng thái và policy"]
    D --> E{"Đủ điều kiện thu hồi?"}
    E -->|Không| F["Đánh dấu cần xử lý và thông báo"]
    E -->|Có| G["Lập kế hoạch destroy"]
    G --> H["Rà soát phạm vi và dependency"]
    H --> I["Thu hồi tài nguyên"]
    I --> J["Xác minh và cập nhật inventory"]
    J --> K["Ghi log và báo cáo"]
~~~

Một quy trình cleanup an toàn có thể gồm:

1. Tìm các môi trường có expires_at nhỏ hơn thời điểm hiện tại và không có trạng thái gia hạn hợp lệ.
2. Kiểm tra environment_id, owner, loại môi trường, account/project và nguồn yêu cầu.
3. Loại trừ môi trường được bảo vệ, đang có thao tác triển khai hoặc có yêu cầu giữ lại hợp lệ.
4. Kiểm tra resource scope để chắc chắn kế hoạch chỉ tác động tới tài nguyên của môi trường đó.
5. Tạo plan thu hồi và lưu kết quả để kiểm tra.
6. Thực hiện destroy hoặc gọi quy trình cleanup tương ứng.
7. Thu hồi credential, token, endpoint công khai và quyền truy cập riêng của môi trường.
8. Xác minh tài nguyên đã được xóa hoặc chuyển sang chính sách lưu giữ được phê duyệt.
9. Cập nhật inventory, ghi nhận kết quả và thông báo cho owner.

Với số lượng môi trường lớn, cleanup có thể chạy theo batch và giới hạn số môi trường xử lý đồng thời. Điều này giảm tải API, tránh vượt quota và giúp dừng quy trình khi phát hiện lỗi bất thường.

## 8. Thu hồi an toàn bằng IaC

IaC cung cấp cách thu hồi có thể truy vết, nhưng lệnh destroy vẫn có thể xóa dữ liệu hoặc tài nguyên quan trọng nếu phạm vi quản lý không chính xác.

Trước khi thực hiện, cần xác minh:

- State thuộc đúng environment_id và backend key.
- Không có pipeline khác đang apply hoặc destroy cùng state.
- Các tài nguyên được quản lý trong state thuộc phạm vi môi trường tạm thời.
- Tài nguyên dùng chung hoặc tài nguyên được chia sẻ không nằm trong kế hoạch xóa.
- Có chính sách rõ cho volume, snapshot, database, object storage và dữ liệu kiểm thử.
- Môi trường không đang được giữ lại hợp lệ hoặc có công việc chưa hoàn tất.

Với Terraform, có thể dùng plan destroy để xem trước các thao tác xóa. Cần kiểm tra kế hoạch và phạm vi trước khi apply. Không nên dùng một lệnh xóa hàng loạt dựa duy nhất vào tag nếu tag có thể thiếu, sai hoặc bị sửa.

### 8.1. Thu hồi theo thứ tự dependency

Một môi trường có thể gồm ứng dụng, load balancer, máy ảo, database, network và secret. Việc thu hồi cần tính đến quan hệ phụ thuộc:

- Ngừng nhận lưu lượng mới hoặc gỡ endpoint công khai.
- Dừng workload và các tiến trình ghi dữ liệu.
- Thu hồi credential, token và quyền truy cập riêng.
- Xóa các tài nguyên ứng dụng và compute.
- Xử lý database, volume, snapshot và object storage theo chính sách dữ liệu.
- Xóa các tài nguyên mạng riêng nếu chúng chỉ phục vụ môi trường đó.
- Cập nhật hoặc xóa state theo quy trình của công cụ và giữ lại bằng chứng cần thiết.

Thứ tự cụ thể phụ thuộc kiến trúc. Ví dụ, snapshot có thể cần được giữ lại trước khi xóa volume; database có thể cần export dữ liệu kiểm thử trước khi thu hồi nếu mục đích kiểm thử yêu cầu lưu kết quả.

### 8.2. Chính sách lưu giữ dữ liệu

Không phải mọi dữ liệu đều nên bị xóa ngay khi môi trường hết hạn. Nhóm cần phân biệt:

- Dữ liệu tạm có thể xóa ngay.
- Kết quả kiểm thử cần lưu trong một khoảng thời gian.
- Artifact hoặc log cần giữ để phục vụ truy vết.
- Snapshot hoặc bản sao lưu cần giữ theo chính sách.
- Dữ liệu nhạy cảm phải được xóa hoặc thu hồi theo yêu cầu bảo mật.

Nếu cần lưu một phần dữ liệu, nên tách nó khỏi vòng đời tài nguyên chạy. Ví dụ, xuất báo cáo kiểm thử vào kho artifact có thời hạn lưu riêng, rồi thu hồi compute và mạng. Không giữ cả môi trường chỉ vì muốn lưu một tệp kết quả.

## 9. Xử lý môi trường tạo dở dang và cleanup thất bại

Không phải mọi lần tạo môi trường đều hoàn tất. Một pipeline có thể tạo mạng và máy chủ rồi thất bại trước khi ghi nhận trạng thái Ready. Nếu chỉ tìm môi trường Active để thu hồi, những tài nguyên tạo dở dang có thể bị bỏ quên.

Vì vậy, mọi yêu cầu tạo môi trường nên được ghi vào inventory ngay từ trạng thái Requested. Nếu provisioning thất bại, hệ thống vẫn biết environment_id, phạm vi tài nguyên và owner để chạy quy trình phục hồi hoặc cleanup.

Cleanup cũng có thể thất bại giữa chừng do API lỗi, quyền bị thu hồi, tài nguyên đang bận hoặc dependency không thể xóa. Khi đó:

1. Giữ trạng thái Cleanup pending hoặc Failed, không đánh dấu Deleted.
2. Ghi nhận tài nguyên đã xóa và tài nguyên còn tồn tại.
3. Phân loại lỗi tạm thời và lỗi cần can thiệp.
4. Retry có giới hạn với backoff đối với lỗi tạm thời.
5. Đọc lại state và trạng thái nền tảng trước khi chạy tiếp.
6. Chuyển sang Quarantined nếu không thể xác định phạm vi hoặc nguy cơ ảnh hưởng tài nguyên dùng chung.
7. Thông báo owner và nhóm vận hành với thông tin đủ để xử lý.

Không nên xóa state chỉ để dọn thông báo lỗi. State có thể là bằng chứng duy nhất giúp xác định tài nguyên nào đã được tạo. Nếu tài nguyên đã bị xóa thủ công, cần xác minh trạng thái thực tế và xử lý state theo quy trình phục hồi phù hợp.

## 10. Kiểm soát chi phí và ngăn môi trường tồn tại quá lâu

TTL là một lớp kiểm soát chi phí, nhưng cần thêm giới hạn và báo cáo:

- Đặt TTL mặc định và TTL tối đa theo loại môi trường.
- Giới hạn số môi trường mỗi owner hoặc pull request.
- Áp dụng quota cho compute, storage, địa chỉ IP và dịch vụ tính phí.
- Theo dõi chi phí theo tag và environment_id.
- Cảnh báo môi trường gần hết hạn và môi trường vượt ngân sách.
- Thu hồi tài nguyên có chi phí nền như volume, IP, load balancer và database nếu không còn cần.
- Báo cáo môi trường quá hạn hoặc không có owner.

Một môi trường có thể không còn compute nhưng vẫn phát sinh chi phí do volume, snapshot, IP, log hoặc dịch vụ quản lý. Vì vậy, cleanup phải rà soát toàn bộ tài nguyên liên quan, không chỉ máy chủ.

## 11. Ví dụ: preview environment cho pull request

Giả sử mỗi pull request của một dịch vụ web cần một môi trường preview. Pipeline có thể sử dụng mã pull request làm một phần của environment_id, ví dụ pr-482-web. Khi pull request được mở hoặc cập nhật, pipeline tạo môi trường riêng; khi pull request đóng hoặc hết TTL, môi trường được thu hồi.

Một luồng triển khai:

1. Sự kiện pull request kích hoạt pipeline.
2. Pipeline xác thực nguồn yêu cầu, tạo environment_id và thời điểm expires_at.
3. IaC tạo resource group hoặc project riêng, mạng, compute và endpoint theo module đã chuẩn hóa.
4. Pipeline triển khai artifact ứng dụng theo commit của pull request.
5. Kiểm thử sức khỏe và chức năng cơ bản trước khi công bố URL preview.
6. Inventory ghi owner, pull request, commit, created_at, expires_at và trạng thái Active.
7. Khi pull request đóng, pipeline đánh dấu Cleanup pending và khởi chạy quy trình thu hồi.
8. Bộ phận cleanup xác minh phạm vi, thu hồi tài nguyên, credential và endpoint, rồi đánh dấu Deleted.
9. Một job định kỳ tìm các môi trường hết hạn còn sót lại để xử lý nếu sự kiện đóng pull request không được gửi hoặc pipeline bị gián đoạn.

Ví dụ metadata có thể được đưa vào IaC:

~~~hcl
module "preview_environment" {
  source = "../../modules/preview-environment"

  environment_id = var.environment_id
  owner          = var.owner
  created_at     = var.created_at
  expires_at     = var.expires_at
  source_ref     = var.pull_request_ref
}
~~~

Khi pull request được cập nhật, pipeline có thể triển khai phiên bản ứng dụng mới trong cùng môi trường. TTL chỉ được gia hạn theo chính sách và được ghi nhận trong inventory. Khi pull request đóng, quy trình cleanup được kích hoạt ngay thay vì đợi đến kỳ TTL tiếp theo.

Môi trường preview không nên dùng secret production hoặc quyền truy cập rộng. Nếu pull request đến từ fork hoặc nguồn không đáng tin cậy, pipeline phải chạy với credential hạn chế và tài nguyên được cô lập.

## 12. Checklist thiết kế vòng đời môi trường tạm thời

- Mỗi môi trường có environment_id duy nhất và owner rõ ràng chưa?
- Mục đích, loại môi trường, created_at và expires_at có được ghi nhận không?
- TTL mặc định, TTL tối đa và điều kiện gia hạn đã được xác định chưa?
- Thời điểm hết hạn có ổn định qua các lần apply không?
- Mọi tài nguyên có thể được ánh xạ về môi trường hoặc inventory không?
- State và credential có được cô lập theo phạm vi cần thiết không?
- Môi trường có dùng dữ liệu tổng hợp hoặc dữ liệu đã được phê duyệt không?
- Pipeline có quyền tối thiểu và không truy cập production ngoài yêu cầu không?
- Cleanup có kiểm tra owner, state, dependency và phạm vi trước khi destroy không?
- Dữ liệu, snapshot, log và artifact có chính sách lưu giữ riêng không?
- Có xử lý môi trường tạo dở dang, cleanup thất bại và tài nguyên mồ côi không?
- Có báo cáo chi phí, cảnh báo hết hạn và kiểm tra định kỳ không?

## Kết luận

Môi trường tạm thời cần được quản lý như một tài nguyên có vòng đời đầy đủ. TTL xác định thời điểm hết hạn; metadata và inventory cho biết môi trường thuộc về ai, phục vụ mục đích gì và đang ở trạng thái nào; cleanup tự động giải phóng hạ tầng, quyền truy cập và dữ liệu theo chính sách.

IaC giúp tạo và thu hồi môi trường nhất quán, nhưng quy trình cần bảo vệ state, kiểm tra dependency, giới hạn quyền và xác minh phạm vi trước khi xóa. Khi có TTL ổn định, owner rõ ràng, theo dõi tập trung và cơ chế phục hồi khi cleanup lỗi, nhóm có thể dùng môi trường tạm thời linh hoạt mà vẫn kiểm soát được chi phí, bảo mật và tài nguyên còn sót.

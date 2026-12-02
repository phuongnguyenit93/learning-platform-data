# Nhận diện dấu hiệu sai thiết kế: sửa tay kéo dài, trạng thái dùng chung quá lớn và script khó chạy lại

Infrastructure as Code (IaC) giúp mô tả hạ tầng bằng mã, review thay đổi và tái tạo môi trường theo quy trình có thể kiểm soát. Tuy nhiên, một repository có nhiều file Terraform hoặc một pipeline chạy thành công chưa chứng minh thiết kế IaC tốt. Khi hệ thống phát triển, các dấu hiệu như sửa tay kéo dài, một state dùng chung cho quá nhiều thành phần và script triển khai khó chạy lại thường cho thấy ranh giới ownership, quy trình thay đổi hoặc cách tự động hóa đang có vấn đề.

Những dấu hiệu này thường xuất hiện cùng nhau. Một nhóm sửa trực tiếp trên cloud để xử lý sự cố; thay đổi thủ công không được đưa lại vào mã; plan tiếp theo phát hiện drift và có thể ghi đè sửa chữa. Để tránh xung đột, nhóm tạo thêm script chạy riêng hoặc thêm nhiều resource vào một state lớn. Dần dần, chỉ một vài người hiểu thứ tự chạy, các nhóm phải chờ nhau và việc triển khai trở nên khó dự đoán.

Bài viết này giúp nhận diện ba nhóm dấu hiệu, hiểu rủi ro phía sau và chọn cách cải thiện phù hợp. Mục tiêu là đưa thay đổi trở lại một quy trình có chủ sở hữu, có thể review, chạy lặp lại và phục hồi khi thất bại.

## Ba dấu hiệu cảnh báo cần quan sát

| Dấu hiệu | Biểu hiện thường gặp | Vấn đề thiết kế có thể nằm phía sau |
| --- | --- | --- |
| Sửa tay kéo dài | Console change trở thành cách vận hành thường xuyên; mã IaC không phản ánh trạng thái thật | Không có quy trình đưa thay đổi về mã, thiếu quyền sở hữu rõ ràng, drift không được xử lý |
| State dùng chung quá lớn | Một state chứa nhiều ứng dụng, môi trường hoặc nhóm tài nguyên ít liên quan | Blast radius lớn, quyền truy cập khó tách, lock gây chờ, thay đổi khó review |
| Script khó chạy lại | Script chỉ chạy được một lần, phụ thuộc trạng thái máy hoặc thứ tự thủ công | Không có idempotency, input không rõ, thiếu kiểm tra trước/sau, xử lý lỗi và retry không an toàn |

Không phải mọi thao tác thủ công, state lớn hay script imperative đều sai trong mọi trường hợp. Một emergency change có thể cần thực hiện trực tiếp; một state tập trung có thể phù hợp với một stack nhỏ; script có thể là công cụ đúng cho tác vụ mà provider chưa hỗ trợ. Điều cần đánh giá là tần suất, phạm vi ảnh hưởng, khả năng truy vết, tính lặp lại và chi phí phối hợp.

## Dấu hiệu 1: sửa tay kéo dài và drift trở thành bình thường

### Biểu hiện trong vận hành

Một số dấu hiệu dễ nhận biết:

- Kỹ sư thường xuyên sửa security group, IAM policy, DNS, database parameter hoặc instance size trực tiếp trên cloud console.
- Thay đổi thủ công được ghi trong chat hoặc ticket nhưng không có commit cập nhật IaC.
- Terraform plan liên tục đề xuất hoàn nguyên các chỉnh sửa trước đó.
- Nhóm dùng `ignore_changes` ngày càng nhiều để plan không hiển thị drift.
- Chỉ người thực hiện thao tác ban đầu biết vì sao một thuộc tính có giá trị khác cấu hình.
- Dev, staging và production khác nhau do từng môi trường đã được sửa riêng.
- Khi dựng lại môi trường, kết quả không giống production vì nhiều điều chỉnh chỉ tồn tại ngoài repository.

Một lần sửa tay khẩn cấp không tự động là lỗi thiết kế. Rủi ro xuất hiện khi không có bước ghi nhận, review và đưa thay đổi trở lại nguồn cấu hình có thẩm quyền. Khi đó, cloud trở thành nơi lưu trạng thái thật còn Git chỉ mô tả một trạng thái cũ.

### Drift là gì?

Drift là khác biệt giữa cấu hình mong muốn được mô tả trong IaC và trạng thái thực tế của tài nguyên. Drift có thể xuất hiện do:

- Người vận hành sửa trực tiếp trên console hoặc CLI.
- Một script hoặc pipeline khác thay đổi cùng tài nguyên.
- Autoscaler hoặc controller cập nhật thuộc tính động.
- Dịch vụ cloud tự điều chỉnh giá trị mặc định hoặc metadata.
- Một lần apply thất bại sau khi một phần thay đổi đã hoàn tất.
- Provider hoặc API trả về dữ liệu khác với cấu hình được khai báo.

Không phải mọi khác biệt đều cần bị xóa bỏ. Cần phân biệt drift ngoài ý muốn với thuộc tính được một controller khác quản lý hợp lệ. Ví dụ, IaC có thể quản lý cấu hình autoscaling, còn autoscaler điều chỉnh số instance trong giới hạn. Thiết kế tốt phải chỉ rõ hệ thống nào sở hữu từng thuộc tính.

### Rủi ro khi sửa tay trở thành quy trình chính

**Mất khả năng tái tạo:** cấu hình trong Git không còn đủ để dựng lại môi trường. Một môi trường mới có thể thiếu các rule hoặc tham số đã sửa thủ công.

**Khó review và audit:** thay đổi không có pull request, commit hoặc plan gắn với người phê duyệt. Khi có sự cố, nhóm không biết thay đổi bắt đầu từ đâu.

**Bị ghi đè ngoài ý muốn:** lần `terraform apply` tiếp theo có thể đưa thuộc tính về giá trị trong mã hoặc thay thế tài nguyên. Người vận hành tưởng đang triển khai một thay đổi nhỏ nhưng thực tế có thể hoàn nguyên một sửa chữa quan trọng.

**Sai khác giữa môi trường:** mỗi môi trường tích lũy một lịch sử sửa tay riêng, khiến kiểm thử staging không phản ánh production.

**Rủi ro bảo mật:** quyền console rộng và thao tác không review có thể mở public access, cấp IAM quá rộng hoặc tắt logging mà không có kiểm soát.

### Cách xử lý sửa tay có kiểm soát

Khi cần emergency change, hãy ghi nhận ngay tài nguyên, thuộc tính, giá trị trước/sau, lý do, người thực hiện và thời điểm. Sau khi ổn định:

1. Đọc lại cấu hình thực tế từ API hoặc công cụ inventory.
2. So sánh với HCL và state để xác định chính xác drift.
3. Xác định thay đổi là trạng thái mong muốn lâu dài hay chỉ là biện pháp tạm thời.
4. Nếu thay đổi được giữ lại, cập nhật mã IaC qua pull request và review.
5. Nếu thay đổi chỉ tạm thời, ghi thời hạn, owner và kế hoạch hoàn nguyên.
6. Chạy plan để xác nhận mã, state và tài nguyên thực tế đã được đồng bộ.
7. Lưu bằng chứng và cập nhật runbook để lần sau không phải sửa ngoài quy trình.

Không chạy `apply` ngay sau khi phát hiện drift mà chưa xem plan. Plan có thể chứa nhiều hành động hơn thay đổi vừa thực hiện, đặc biệt nếu mã đã cũ hoặc state có khác biệt khác.

### Sử dụng `ignore_changes` đúng phạm vi

Terraform lifecycle meta-argument `ignore_changes` có thể hữu ích khi một thuộc tính được một hệ thống khác quản lý có chủ đích. Ví dụ, một autoscaler cập nhật số lượng instance sau khi Terraform tạo cấu hình ban đầu.

```hcl
resource "aws_autoscaling_group" "application" {
  name                = "catalog-api"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Ví dụ chỉ phù hợp nếu autoscaling controller thực sự là owner của `desired_capacity` sau khi resource được tạo. Nó không nên được dùng để che mọi drift hoặc tránh xử lý plan khó hiểu. Mỗi thuộc tính bị ignore cần có owner, lý do, cơ chế kiểm soát thay thế và cách phát hiện khi controller không còn hoạt động.

## Dấu hiệu 2: state dùng chung quá lớn

### State lớn không chỉ là vấn đề dung lượng

Terraform state lưu mapping giữa địa chỉ resource và đối tượng thực tế, cùng dữ liệu cần để Terraform quản lý chúng. Một state có thể chứa nhiều resource mà không có vấn đề nếu chúng thuộc cùng một đơn vị quản lý và có vòng đời gắn chặt. Vấn đề thường xuất hiện khi một state gom các thành phần độc lập chỉ vì chúng dùng chung repository hoặc được tạo cùng thời điểm.

Ví dụ một state duy nhất chứa:

- Network dùng chung của nhiều sản phẩm.
- Database production và staging.
- Hạ tầng của nhiều nhóm ứng dụng.
- IAM role của nhiều đơn vị.
- Monitoring, DNS và workload có lịch triển khai khác nhau.

Khi đó, thay đổi nhỏ trong một thành phần có thể cần quyền đọc/ghi toàn bộ state, bị khóa bởi một pipeline khác hoặc tạo plan quá dài để review. Một lỗi trong root module cũng có thể ảnh hưởng tới nhiều thành phần không liên quan.

### Dấu hiệu state đã vượt ranh giới hợp lý

- Các nhóm phải chờ nhau vì state lock dù thay đổi ở resource khác nhau.
- Pipeline của một ứng dụng có quyền ghi state chứa tài nguyên của ứng dụng khác.
- Một plan tạo ra quá nhiều thay đổi không liên quan tới ticket đang xử lý.
- Thời gian plan/apply tăng dần theo số resource.
- Việc thay đổi một module buộc phải chạy apply cho nhiều môi trường hoặc dịch vụ.
- Khó xác định nhóm nào sở hữu một resource hoặc ai có quyền phê duyệt thay đổi.
- State backup và restore trở nên khó vì một state chứa nhiều đơn vị nghiệp vụ.
- Một lỗi backend, state corruption hoặc thao tác sai có thể ảnh hưởng phạm vi lớn.

State lock có tác dụng ngăn nhiều thao tác ghi đồng thời vào cùng state. Nếu nhiều nhóm thường xuyên chờ lock, đó có thể là tín hiệu state đang gom các đơn vị thay đổi độc lập. Tuy nhiên, lock contention cũng có thể do pipeline chạy trùng hoặc thời gian apply dài; cần đo trước khi tách state.

### Blast radius và ranh giới ownership

Blast radius là phạm vi hệ thống có thể bị ảnh hưởng khi một thay đổi hoặc sự cố xảy ra. State lớn thường làm blast radius tăng vì nhiều resource cùng nằm trong một đơn vị state và cùng chịu quyền truy cập, khóa và quy trình triển khai.

Ranh giới state nên dựa trên:

- Vòng đời tài nguyên: thường được tạo, thay đổi và hủy cùng nhau hay không?
- Chủ sở hữu: cùng nhóm chịu trách nhiệm vận hành và phê duyệt không?
- Mức độ nhạy cảm: có cần tách quyền production, dữ liệu hoặc security boundary không?
- Tần suất thay đổi: các thành phần có lịch release độc lập không?
- Phụ thuộc: có cần apply theo thứ tự chặt chẽ không?
- Khả năng phục hồi: có thể backup/restore và điều tra độc lập không?
- Lock contention: có thường xuyên chặn các thay đổi không liên quan không?

Không tách state chỉ theo số lượng resource hoặc kích thước file. Hai resource có thể cần cùng state nếu chúng có vòng đời và ownership chặt chẽ; ngược lại, một state nhỏ vẫn nên tách nếu chứa tài nguyên thuộc hai miền quyền khác nhau.

### Rủi ro khi state quá lớn

**Quyền truy cập rộng:** một pipeline cần thay đổi ứng dụng có thể phải có quyền ghi state chứa network hoặc database quan trọng.

**Khóa và chờ:** các thay đổi độc lập bị tuần tự hóa do cùng dùng một state lock.

**Plan khó đọc:** người review phải lọc nhiều resource không liên quan để xác định tác động thực.

**Phục hồi phức tạp:** khôi phục state ảnh hưởng nhiều nhóm và có thể đưa binding của các thành phần khác về trạng thái cũ.

**Phụ thuộc ẩn:** module đọc output từ cùng state hoặc tham chiếu resource qua địa chỉ nội bộ khiến việc tách khó hơn dự kiến.

**Tăng blast radius:** một thao tác sai ở root module hoặc một plan không được review kỹ có thể tác động nhiều dịch vụ.

## Chọn ranh giới state và module phù hợp

### Phân biệt module với state

Module là cách tổ chức và tái sử dụng cấu hình. State là nơi lưu mapping và trạng thái quản lý của một lần triển khai. Một repository có thể có nhiều root module và nhiều state; một module có thể được gọi từ nhiều root module.

Tách mã thành module không tự động tách state. Ngược lại, một root module có thể dùng nhiều module con nhưng vẫn có một state. Khi cần giảm quyền, lock contention hoặc blast radius, phải xem xét ranh giới state và backend, không chỉ chia file HCL.

### Mô hình phân chia thường gặp

Một cấu trúc có thể chia theo môi trường và đơn vị sở hữu:

```text
infrastructure/
  foundation/
    network/       -> state riêng
    identity/      -> state riêng
  platform/
    observability/ -> state riêng
    shared-data/   -> state riêng
  applications/
    catalog/       -> state riêng theo môi trường
    billing/       -> state riêng theo môi trường
```

Đây chỉ là ví dụ. Không nhất thiết phải tạo state riêng cho từng thư mục. Chọn ranh giới sao cho các thành phần có thể thay đổi, phê duyệt và phục hồi độc lập, trong khi các dependency được truyền qua giao diện rõ ràng.

### Giữ giao diện giữa các state nhỏ và ổn định

Khi tách state, các thành phần cần chia sẻ thông tin như VPC ID, subnet ID, DNS zone ID hoặc endpoint. Nên công bố những output cần thiết, có định dạng ổn định và kiểm soát quyền đọc.

Không nên để một module đọc toàn bộ remote state khác chỉ để lấy vài giá trị. Remote state data source có thể làm lộ nhiều output hơn mức consumer cần, tùy cách backend và quyền truy cập được cấu hình. Có thể dùng một registry/config store hoặc cơ chế publish output hẹp hơn khi phù hợp.

Một giao diện output nên trả lời đúng nhu cầu tiêu thụ, ví dụ `private_subnet_ids` hoặc `database_endpoint`, thay vì công bố cả state. Không đưa secret value vào output dùng chung; công bố secret ARN hoặc tên định danh và để workload lấy giá trị bằng quyền riêng.

### Tránh tạo dependency vòng

Nếu state A cần output từ B và state B lại cần output từ A, quy trình triển khai dễ bị khóa theo vòng. Hãy xác định một nền tảng chung hoặc một nguồn dữ liệu có thẩm quyền để phá vòng phụ thuộc. Có thể tách một phần resource thành state nền tảng rồi để các state ứng dụng chỉ tiêu thụ output một chiều.

### Khi nào nên giữ một state?

Giữ chung có thể hợp lý khi:

- Các resource có vòng đời gắn chặt và thường được thay đổi cùng nhau.
- Cùng nhóm sở hữu, cùng mức nhạy cảm và cùng quy trình phê duyệt.
- Dependency cần được tính trong một plan để đánh giá tác động đầy đủ.
- State và thời gian triển khai vẫn nằm trong giới hạn vận hành.
- Lock contention thấp và quyền truy cập có thể kiểm soát.

Một state lớn không tự động là anti-pattern. Dấu hiệu quan trọng là mức độ liên kết giữa các resource và chi phí phối hợp mà state tạo ra.

## Tách state an toàn

Tách state đang quản lý tài nguyên thật là một thay đổi có rủi ro. Cần có backup, freeze và mapping rõ ràng.

### Chuẩn bị

1. Liệt kê resource address và remote ID hiện có.
2. Xác định nhóm resource thuộc state mới và dependency giữa chúng.
3. Chọn backend, key, workspace, quyền và lock cho từng state mới.
4. Xác nhận module/configuration mới có cùng provider và phiên bản cần thiết.
5. Backup state cũ và kiểm tra có thể đọc/khôi phục bản backup.
6. Dừng các pipeline có thể apply vào state trong thời gian chuyển.

### Chuyển binding

Có nhiều cách chuyển resource giữa state, tùy phiên bản Terraform và cách tổ chức. Với các state cùng dùng Terraform, có thể sử dụng `terraform state mv` với source và destination state phù hợp, hoặc quy trình pull/push state được kiểm soát. Cần đọc hướng dẫn phiên bản Terraform đang dùng và thực hiện trong cửa sổ freeze.

Ví dụ khái niệm khi chuyển một resource address trong cùng state:

```bash
terraform state mv \
  'aws_s3_bucket.logs' \
  'module.logging.aws_s3_bucket.logs'
```

Lệnh trên đổi địa chỉ trong state hiện tại; nó không tự di chuyển resource sang backend khác. Khi tách sang backend/state khác, cần quy trình chuyển binding giữa hai state, xác minh cả nguồn và đích, và bảo đảm không có hai state cùng quản lý một remote object. Không sao chép state file bằng thao tác file thông thường khi backend có lock/versioning riêng.

### Xác minh sau khi tách

Với từng state mới:

- Xác nhận backend, key, workspace và lock.
- Kiểm tra resource address ánh xạ đúng remote ID.
- Chạy plan và điều tra mọi hành động update, replace hoặc destroy.
- Kiểm tra output và dependency của consumer.
- Xác nhận state cũ không còn binding mà nó không sở hữu.
- Chỉ mở quyền apply khi xác nhận một writer có thẩm quyền cho mỗi resource.

Không xóa backup state cũ ngay sau khi chuyển. Giữ theo retention đã phê duyệt để hỗ trợ điều tra và phục hồi.

## Dấu hiệu 3: script khó chạy lại

### Biểu hiện trong thực tế

- Script chạy thành công một lần nhưng lần thứ hai báo lỗi vì resource đã tồn tại.
- Muốn chạy lại phải xóa file, reset database hoặc xóa resource bằng tay.
- Kỹ sư phải nhớ chạy script A trước script B rồi mới chạy script C.
- Kết quả phụ thuộc thư mục hiện tại, biến môi trường hoặc file trên máy người viết.
- Script không kiểm tra account, region, project hoặc môi trường trước khi thay đổi.
- Một lệnh thất bại giữa chừng nhưng không biết phần nào đã hoàn tất.
- Retry có thể tạo bản ghi, user, key hoặc resource trùng lặp.
- Không có log cấu trúc, exit code rõ ràng hoặc chế độ dry-run.
- Script dùng credential cá nhân hoặc quyền rộng được lưu trên máy.

Một script khó chạy lại thường thiếu idempotency, input contract và cơ chế theo dõi trạng thái thực thi.

### Idempotency là gì?

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng đầu vào mà trạng thái cuối cùng không tiếp tục thay đổi sau khi đã đạt trạng thái mong muốn. Ví dụ, “đảm bảo bucket có versioning bật” có thể chạy nhiều lần; lần sau nếu versioning đã bật thì không tạo thêm resource hoặc thay đổi không cần thiết.

Ngược lại, lệnh “tạo thêm một bucket mới” hoặc “cộng thêm một user” mỗi lần chạy có thể tạo kết quả khác nhau. Đó là thao tác không idempotent nếu không có kiểm tra hoặc khóa chống trùng.

IaC khai báo thường hướng tới trạng thái mong muốn và có khả năng lập kế hoạch thay đổi. Script imperative cần tự triển khai các bước kiểm tra trạng thái, điều kiện, retry và xử lý lỗi để có hành vi tương đương.

### Nguyên nhân script không thể chạy lại an toàn

**Không kiểm tra trạng thái hiện tại:** script giả định resource chưa tồn tại hoặc luôn ở trạng thái ban đầu.

**Không có input contract:** giá trị lấy ngầm từ máy cá nhân, file local hoặc biến shell chưa được tài liệu hóa.

**Không xử lý chạy đồng thời:** hai job cùng tạo một resource hoặc cập nhật một file/state.

**Không có transaction hoặc checkpoint:** lỗi giữa chừng để lại trạng thái một phần nhưng lần chạy lại không biết tiếp tục từ đâu.

**Không phân biệt lỗi tạm thời và lỗi vĩnh viễn:** retry một lỗi permission hoặc cấu hình sai không giúp ích; retry một request đã thành công nhưng response bị mất có thể tạo trùng.

**Phụ thuộc thời gian hoặc môi trường:** script dùng `latest`, tải binary không ghim version hoặc dựa vào thứ tự liệt kê resource không ổn định.

**Thiếu kiểm tra sau thực thi:** script trả exit code 0 nhưng không xác nhận trạng thái mong muốn thực sự tồn tại.

## Cải thiện script để chạy lại an toàn

### Xác định đầu vào rõ ràng

Mỗi script nên có input contract:

- Môi trường, account/project và region.
- Resource hoặc đối tượng cần quản lý.
- Phiên bản công cụ và dependency.
- Danh tính thực thi và quyền tối thiểu.
- Timeout, retry policy và giới hạn thao tác.
- Đường dẫn file cấu hình và quy tắc secret.
- Hành vi khi đối tượng đã tồn tại hoặc một bước đã hoàn tất.

Kiểm tra input trước khi thực hiện thay đổi. Nếu environment không hợp lệ hoặc account không đúng, dừng với thông báo rõ ràng thay vì tiếp tục theo mặc định.

### Kiểm tra trạng thái trước khi hành động

Thay vì gọi API tạo resource ngay, script cần truy vấn trạng thái hiện tại và quyết định:

```text
Đọc input và xác minh target
          |
          v
Đọc trạng thái resource
          |
          +-- Đã đúng trạng thái mong muốn --> Kết thúc thành công
          |
          +-- Chưa tồn tại -----------------> Tạo resource
          |
          +-- Đã tồn tại nhưng khác --------> Cập nhật có kiểm soát
          |
          +-- Trạng thái không rõ ----------> Dừng để điều tra
```

Không nên coi mọi lỗi “not found” là dấu hiệu có thể tạo mới; lỗi có thể do sai account, region hoặc thiếu quyền. Cần phân biệt lỗi truy vấn với trạng thái resource thực sự không tồn tại.

### Dùng điều kiện và khóa chống chạy đồng thời

Nếu API hỗ trợ idempotency token hoặc conditional request, hãy dùng để tránh thao tác trùng. Với tài nguyên dùng chung, cần lock hoặc cơ chế concurrency control phù hợp. Một file lock cục bộ không bảo vệ được nhiều runner trên các máy khác nhau.

### Xử lý retry có chủ đích

- Retry lỗi mạng tạm thời, throttling hoặc lỗi dịch vụ có thể phục hồi.
- Dùng exponential backoff và jitter.
- Đặt số lần retry và timeout tối đa.
- Không retry vô hạn lỗi authentication, authorization hoặc input invalid.
- Với request có thể đã thành công nhưng response bị mất, kiểm tra trạng thái trước khi gửi lại.
- Ghi request ID và operation ID để điều tra.

### Dùng checkpoint cho quy trình nhiều bước

Nếu script thực hiện nhiều bước phụ thuộc, ghi nhận bước đã hoàn tất và trạng thái đầu ra. Checkpoint cần được lưu ở nơi có kiểm soát và có thể khôi phục, không dựa vào biến shell chỉ tồn tại trong một phiên terminal.

Khi chạy lại, script kiểm tra checkpoint cùng trạng thái thực tế trước khi bỏ qua bước. Không tin checkpoint một cách mù quáng vì thao tác có thể đã bị thay đổi thủ công sau khi checkpoint được ghi.

### Ví dụ Bash có kiểm tra trạng thái

Đoạn ví dụ sau minh họa cách tránh tạo bucket nếu bucket đã tồn tại trong đúng account mà caller có quyền kiểm tra. Cần điều chỉnh theo ownership và API của môi trường thật:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${BUCKET_NAME:?BUCKET_NAME is required}"
: "${AWS_REGION:?AWS_REGION is required}"

EXPECTED_ACCOUNT="333333333333"
ACTUAL_ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"

if [[ "$ACTUAL_ACCOUNT" != "$EXPECTED_ACCOUNT" ]]; then
  echo "Refusing to continue: unexpected AWS account" >&2
  exit 1
fi

if aws s3api head-bucket --bucket "$BUCKET_NAME" 2>/dev/null; then
  echo "Bucket already exists; verify ownership and configuration before continuing."
else
  aws s3api create-bucket \
    --bucket "$BUCKET_NAME" \
    --region "$AWS_REGION"
fi
```

Ví dụ này mới kiểm tra sự tồn tại và account gọi lệnh; nó chưa chứng minh bucket thuộc đúng tổ chức hoặc có cấu hình mong muốn. `head-bucket` có thể trả lỗi do thiếu quyền hoặc bucket thuộc account khác. Trong thực tế cần xác minh owner, region, encryption, public access, versioning và policy trước khi quyết định bỏ qua hay cập nhật. Tạo bucket cũng có khác biệt theo region và API; cần dùng cú pháp phù hợp với region đích.

Script an toàn không chỉ là script có `set -e`. Cần thiết kế rõ trạng thái, điều kiện, quyền, retry, concurrency và bước xác minh sau khi chạy.

## Chọn giữa IaC khai báo và script imperative

Không phải tác vụ nào cũng cần được viết thành resource block Terraform. Có thể dùng script cho bootstrap, migration dữ liệu, tác vụ một lần hoặc API chưa được provider hỗ trợ. Tuy nhiên, script cần có vòng đời và kiểm soát như một phần của hệ thống.

| Nhu cầu | Công cụ thường phù hợp | Lưu ý |
| --- | --- | --- |
| Khai báo cloud resource và desired state | Terraform hoặc công cụ IaC tương đương | Dùng plan, state, provider và review |
| Cấu hình hệ điều hành theo trạng thái mong muốn | Ansible/Puppet/Chef hoặc image build | Xác định ownership với IaC cloud |
| Bootstrap một lần | Script có input rõ và checkpoint | Chạy qua pipeline, lưu log và kiểm tra hậu điều kiện |
| Migration dữ liệu | Migration tool hoặc job chuyên biệt | Có backup, checkpoint, retry và kiểm tra tính toàn vẹn |
| Tác vụ API định kỳ | Job/service có idempotency | Có lock, audit, timeout và giám sát |
| Điều phối nhiều hệ thống | Pipeline/workflow engine | Khai báo dependency, retry và trạng thái từng bước |

Script không nên âm thầm thay thế Terraform để quản lý cùng một resource. Nếu một script cần sửa thuộc tính của resource do Terraform quản lý, cần xác định đó là thay đổi tạm thời, thuộc tính do controller khác sở hữu hay một thiết kế ownership cần sửa.

## Dấu hiệu ba vấn đề đang khuếch đại lẫn nhau

Một chuỗi vấn đề thường diễn ra như sau:

```text
Sửa tay trên cloud để xử lý nhanh
              |
              v
Mã IaC không được cập nhật
              |
              v
Terraform plan phát hiện drift
              |
              v
Thêm ignore_changes hoặc script vá riêng
              |
              v
State và script tích lũy logic khó hiểu
              |
              v
Nhiều nhóm cùng sửa một state lớn
              |
              v
Lock contention, apply khó phối hợp
              |
              v
Nhóm tiếp tục sửa tay để tránh chờ đợi
```

Để phá vòng lặp, không chỉ cần viết lại script hoặc chia state. Cần xác định nguồn cấu hình có thẩm quyền, phân quyền một writer cho từng phạm vi, đưa emergency change về mã và giảm dependency giữa các nhóm.

## Khung đánh giá mức độ trưởng thành

Có thể đánh giá mỗi dấu hiệu theo bốn mức để chọn ưu tiên cải thiện:

| Mức | Sửa tay và drift | State và ownership | Script và automation |
| --- | --- | --- | --- |
| 1 — Thủ công | Sửa console thường xuyên, không ghi nhận đầy đủ | State dùng chung, owner không rõ | Script chạy theo trí nhớ, không có retry an toàn |
| 2 — Có ghi nhận | Có ticket nhưng cập nhật IaC không nhất quán | Có backend/lock nhưng ranh giới chưa rõ | Có tham số nhưng còn phụ thuộc máy cá nhân |
| 3 — Có kiểm soát | Emergency change có quy trình đồng bộ lại mã | State tách theo ownership và dependency | Script có input, idempotency, log và kiểm tra sau chạy |
| 4 — Có thể kiểm chứng | Drift được phát hiện và xử lý theo SLA | Quyền, lock, backup và giao diện state được kiểm soát | Pipeline có test, retry có giới hạn, checkpoint và audit |

Đây là khung tự đánh giá tham khảo, không phải chứng nhận tuân thủ. Một nhóm có thể trưởng thành ở state management nhưng còn yếu ở drift hoặc script; cần đánh giá từng chiều riêng.

## Lộ trình cải thiện theo mức ưu tiên

### Giai đoạn 1: ngăn rủi ro đang diễn ra

- Xác định các tài nguyên production thường xuyên bị sửa tay.
- Ghi nhận và review các thay đổi thủ công đang tồn tại.
- Dừng pipeline/script trùng quyền ghi vào cùng tài nguyên.
- Backup state trước khi chỉnh sửa hoặc tách state.
- Thêm cảnh báo cho plan có destroy/replace ngoài dự kiến.
- Kiểm tra script có thể tạo trùng resource khi retry.

### Giai đoạn 2: làm rõ ownership

- Chỉ định owner cho mỗi state, module và nhóm resource.
- Xác định controller nào sở hữu từng thuộc tính động.
- Chuẩn hóa cách truyền output giữa các state.
- Giới hạn quyền đọc/ghi theo nhóm và môi trường.
- Đưa emergency change về pull request sau khi hệ thống ổn định.

### Giai đoạn 3: tái cấu trúc

- Tách state theo vòng đời, blast radius và quyền sở hữu.
- Giảm output và remote state dependency không cần thiết.
- Chuyển script một lần thành workflow có input, checkpoint và idempotency.
- Ghim phiên bản công cụ và dependency.
- Tạo test cho policy, script và module dùng chung.

### Giai đoạn 4: đo lường và cải tiến liên tục

- Theo dõi tỷ lệ drift và thời gian xử lý drift.
- Đo thời gian chờ state lock và thời gian plan/apply.
- Theo dõi số lần script retry, thất bại một phần và chạy lại thành công.
- Audit quyền apply và các thao tác ngoài pipeline.
- Rà soát ngoại lệ, `ignore_changes` và tài nguyên chưa có owner.
- Diễn tập phục hồi state và xử lý một lần triển khai thất bại.

## Chỉ số giúp nhận diện vấn đề sớm

| Chỉ số | Dấu hiệu cần chú ý | Cách diễn giải |
| --- | --- | --- |
| Drift finding theo thời gian | Tăng liên tục hoặc lặp lại ở cùng resource | Có thể có sửa tay hoặc nhiều controller cùng quản lý |
| Thời gian từ emergency change tới commit | Kéo dài | Thay đổi thực tế và mã nguồn không được đồng bộ kịp |
| Tỷ lệ plan có hành động ngoài ticket | Cao | State/root module quá rộng hoặc thay đổi không được cô lập |
| State lock wait time | Tăng và ảnh hưởng nhiều nhóm | Có thể cần tách state hoặc điều phối pipeline |
| Plan/apply duration | Tăng theo thời gian | State lớn, dependency nặng hoặc provider call chậm |
| Số resource mỗi state | Tăng nhanh | Chỉ là tín hiệu; cần xem ownership và vòng đời |
| Script rerun success rate | Thấp | Script không idempotent hoặc thiếu checkpoint |
| Manual intervention rate | Cao | Tự động hóa thiếu chức năng hoặc quy trình khó dùng |
| Số `ignore_changes` và exception | Tăng không có review | Drift có thể đang bị che thay vì giải quyết |
| Số writer cho một resource | Lớn hơn một | Nguy cơ xung đột và thay đổi qua lại |

Không nên tối ưu một chỉ số riêng lẻ. Giảm số state có thể giảm chi phí vận hành nhưng tăng blast radius; tách state quá nhiều có thể tạo dependency và pipeline phức tạp. Dùng nhiều chỉ số cùng bằng chứng vận hành để quyết định.

## Checklist review thiết kế IaC

### Sửa tay và drift

- Có thay đổi production nào thường xuyên được thực hiện ngoài IaC không?
- Emergency change có ticket, owner, timestamp và bước đưa lại vào mã không?
- Plan định kỳ có phát hiện drift và có người xử lý không?
- `ignore_changes` có lý do, owner và cách kiểm tra controller thay thế không?
- Có nhiều pipeline hoặc người dùng cùng ghi một resource không?
- Các môi trường có được tạo từ cùng nguồn mã và input được quản lý không?

### State và ownership

- Mỗi state có owner, backend, key và workspace rõ ràng không?
- Resource trong một state có vòng đời và quy trình phê duyệt tương thích không?
- Có lock contention hoặc plan chứa nhiều thay đổi không liên quan không?
- Quyền đọc/ghi state có giới hạn theo nhóm và môi trường không?
- Output giữa state có nhỏ, ổn định và không chứa secret không?
- Có backup state, retention và quy trình phục hồi đã kiểm chứng không?
- Có resource nào bị quản lý bởi nhiều state hoặc nhiều công cụ không?

### Script và automation

- Input, dependency, version và target có được khai báo rõ không?
- Script có thể chạy lại mà không tạo duplicate hoặc gây tác động lặp không?
- Có phân biệt lỗi tạm thời, lỗi quyền và lỗi cấu hình không?
- Retry có backoff, giới hạn và kiểm tra trạng thái trước khi gửi lại không?
- Có lock hoặc idempotency key khi nhiều job có thể chạy đồng thời không?
- Có checkpoint và cách tiếp tục sau lỗi giữa chừng không?
- Có xác minh kết quả sau khi chạy và log đủ để điều tra không?
- Credential có được cấp qua secret manager/workload identity và giới hạn quyền không?

## Checklist sau khi cải thiện

- Thay đổi thường xuyên đã được đưa về pull request và nguồn cấu hình có thẩm quyền chưa?
- Mỗi resource có một writer được xác định chưa?
- State mới có ranh giới ownership, quyền và dependency rõ ràng chưa?
- Plan sau tái cấu trúc có không còn thay đổi ngoài dự kiến không?
- Script có thể chạy lần đầu, lần thứ hai và sau lỗi giữa chừng một cách an toàn không?
- Có kiểm thử cho trường hợp resource đã tồn tại, thiếu quyền và API timeout không?
- Có theo dõi drift, lock wait, rerun và manual intervention không?
- Runbook và người chịu trách nhiệm đã được cập nhật chưa?

Sửa tay kéo dài, state dùng chung quá lớn và script khó chạy lại là những tín hiệu cho thấy quy trình IaC đang thiếu ranh giới và khả năng kiểm chứng. Khi đưa thay đổi thủ công về mã, phân chia state theo ownership và blast radius, đồng thời thiết kế script có input rõ, idempotency và xử lý lỗi, nhóm có thể giảm xung đột, triển khai dễ dự đoán và phục hồi tốt hơn khi có sự cố.

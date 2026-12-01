# Quản lý cấu hình hạ tầng bằng mã và lưu lịch sử thay đổi

Một dịch vụ có thể chạy ổn định hôm nay nhưng trở nên khó vận hành sau một thay đổi nhỏ ở mạng, quyền truy cập, giới hạn tài nguyên hoặc cấu hình cân bằng tải. Nếu cấu hình chỉ tồn tại trong giao diện quản trị cloud hoặc được thay đổi thủ công qua nhiều tài khoản, đội vận hành khó trả lời ai đã thay đổi, thay đổi vì lý do gì, môi trường nào bị ảnh hưởng và làm sao tái tạo trạng thái trước đó.

Quản lý cấu hình hạ tầng bằng mã (Infrastructure as Code – IaC) đưa các định nghĩa hạ tầng và cấu hình có thể quản lý vào tệp mã nguồn, lưu trong hệ thống kiểm soát phiên bản và áp dụng qua một quy trình có thể xem xét, kiểm tra và kiểm toán. Lịch sử thay đổi giúp nhóm truy vết quyết định, liên kết thay đổi với bản phát hành và điều tra nguyên nhân khi production có vấn đề.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, IaC hỗ trợ đánh giá mức sẵn sàng vận hành bằng cách làm rõ hạ tầng nào được tạo ra, cấu hình nào đang có hiệu lực, ai sở hữu thay đổi và bằng chứng nào chứng minh môi trường đã được chuẩn bị đúng. Đây là một phần của quản lý thay đổi xuyên suốt vòng đời dịch vụ, cùng với quyền sở hữu, SLI/SLO, năng lực, cảnh báo, runbook và ứng phó sự cố.

## 1. IaC giải quyết vấn đề gì?

Hạ tầng truyền thống thường được tạo và chỉnh sửa bằng các thao tác trực tiếp: tạo máy ảo trong console, sửa security group, tăng dung lượng ổ đĩa hoặc thay biến môi trường bằng tay. Các thao tác này có thể cần thiết trong tình huống khẩn cấp, nhưng nếu không được ghi nhận và đưa trở lại quy trình quản lý, trạng thái thực tế sẽ khác với tài liệu và cấu hình mà nhóm nghĩ rằng mình đang vận hành.

IaC mô tả hạ tầng dưới dạng mã hoặc cấu hình khai báo. Công cụ IaC đọc mô tả đó, so sánh với trạng thái hiện tại và tạo hoặc cập nhật tài nguyên để đạt trạng thái mong muốn. Tùy công cụ, định nghĩa có thể là Terraform, Pulumi, CloudFormation, Bicep, Ansible hoặc các cấu hình triển khai và nền tảng khác.

IaC mang lại một số lợi ích vận hành:

- **Tái tạo được:** có thể tạo môi trường mới theo cùng một định nghĩa đã được kiểm soát.
- **Có thể xem xét trước:** thay đổi được đọc và thảo luận trong pull request trước khi áp dụng.
- **Có lịch sử:** biết ai đề xuất, ai duyệt, nội dung thay đổi và thời điểm áp dụng.
- **Giảm sai khác giữa môi trường:** cùng một module hoặc mẫu cấu hình có thể được dùng cho development, staging và production với tham số riêng.
- **Dễ kiểm tra:** có thể chạy validation, lint, policy check, security scan và plan trước khi thay đổi thật.
- **Hỗ trợ phục hồi:** có thể xác định cấu hình trước đó và tạo một thay đổi khắc phục có kiểm soát.
- **Làm rõ quyền sở hữu:** mỗi phần hạ tầng có repository, module, owner và quy trình phê duyệt xác định.

IaC không tự động làm hạ tầng an toàn hoặc chính xác. Một cấu hình sai được tự động triển khai trên nhiều môi trường có thể nhân rộng sự cố nhanh hơn thao tác thủ công. Chất lượng IaC phụ thuộc vào thiết kế module, kiểm tra, quyền truy cập, quản lý state, quy trình review và cách xử lý sai lệch giữa mã với môi trường thực tế.

## 2. Nguyên tắc thiết kế cấu hình hạ tầng bằng mã

### 2.1. Xác định trạng thái mong muốn

Trong mô hình khai báo (declarative), nhóm mô tả kết quả mong muốn, chẳng hạn một mạng có các subnet, route, policy và giới hạn cụ thể. Công cụ xác định các thao tác cần thực hiện để đưa hạ tầng hiện tại về gần trạng thái đó.

Trong mô hình mệnh lệnh (imperative), nhóm mô tả từng bước phải thực hiện, ví dụ tạo subnet, gắn route rồi cập nhật policy. Cả hai cách đều có chỗ sử dụng. Cấu hình khai báo thường thuận tiện khi cần so sánh trạng thái mong muốn với trạng thái thực tế; script mệnh lệnh có thể phù hợp với tác vụ một lần hoặc quy trình bổ trợ. Dù dùng cách nào, tác động phải có thể kiểm tra và lịch sử phải được lưu lại.

Một định nghĩa hạ tầng nên nêu rõ:

- Tài nguyên hoặc dịch vụ nào được quản lý.
- Thuộc tính nào là bắt buộc, thuộc tính nào được phép thay đổi theo môi trường.
- Quan hệ phụ thuộc và thứ tự cần thiết giữa các tài nguyên.
- Giới hạn tài nguyên, quota, vùng triển khai và các ràng buộc mạng.
- Danh tính và quyền mà tài nguyên hoặc workload cần sử dụng.
- Điều kiện thay đổi, thay thế hoặc xóa tài nguyên.
- Cách quan sát, backup, khôi phục và xử lý khi thao tác thất bại.

Tránh để giá trị quan trọng chỉ tồn tại dưới dạng mặc định ngầm trong công cụ hoặc trong trí nhớ của người vận hành. Nếu một giới hạn ảnh hưởng đến năng lực hoặc bảo mật, hãy khai báo rõ và ghi lý do.

### 2.2. Tổ chức mã theo module và trách nhiệm

Module IaC đóng gói một phần hạ tầng có ranh giới rõ, ví dụ mạng, cụm container, cơ sở dữ liệu, lưu trữ hoặc danh tính workload. Module có thể được tái sử dụng, nhưng cần giới hạn số lượng tham số để tránh trở thành một lớp trừu tượng khó hiểu.

Một cấu trúc repository tham khảo:

```text
infrastructure/
  modules/
    network/
    application-runtime/
    database/
    observability/
  environments/
    development/
      main.tf
      variables.tf
      outputs.tf
    staging/
      main.tf
      variables.tf
      outputs.tf
    production/
      main.tf
      variables.tf
      outputs.tf
  policies/
  tests/
  README.md
```

Đây là một cách bố trí minh họa. Có thể dùng repository riêng cho từng môi trường hoặc nhóm tài nguyên nếu ranh giới quyền truy cập và vòng đời yêu cầu điều đó. Dù cấu trúc nào, cần tránh sao chép toàn bộ cấu hình giữa các môi trường rồi chỉnh tay từng bản vì các bản sao dễ lệch nhau.

Ví dụ root module có thể gọi module dùng chung với các giá trị riêng cho môi trường:

```hcl
module "application_network" {
  source = "../../modules/network"

  environment       = "production"
  address_range     = var.production_address_range
  private_subnet_count = 3
  enable_flow_logs  = true
  owner             = "checkout-platform"
}
```

Giá trị như CIDR, số subnet hoặc nhãn owner phải được xác định theo kiến trúc thật. Không sao chép địa chỉ mạng minh họa vào môi trường đang hoạt động nếu chưa kiểm tra xung đột và quy hoạch IP.

Module cần có hợp đồng sử dụng rõ ràng: input, output, phiên bản, quyền cần thiết, tài nguyên được tạo, giới hạn và cách nâng cấp. Khi module được dùng ở nhiều nơi, thay đổi giao diện hoặc hành vi có thể ảnh hưởng đồng loạt; vì vậy cần versioning và quy trình nâng cấp có kiểm soát.

### 2.3. Tách mã nguồn, tham số và bí mật

Mã IaC mô tả cấu trúc và cấu hình. Tham số môi trường cung cấp giá trị khác nhau giữa development, staging và production. Bí mật như password, token, private key và credential phải được quản lý qua secret manager hoặc cơ chế an toàn tương đương.

Không ghi secret trực tiếp vào:

- Tệp `.tf`, YAML, JSON hoặc file cấu hình được commit.
- Biến mặc định hoặc ví dụ trong tài liệu công khai.
- Pull request, commit message, output của pipeline hoặc log plan.
- File state không được bảo vệ.

Tham chiếu đến secret có thể được khai báo trong mã, nhưng giá trị bí mật phải được lấy qua cơ chế xác thực phù hợp khi chạy pipeline hoặc workload. Cần đánh giá cả log và output vì một số công cụ có thể hiển thị giá trị nhạy cảm nếu cấu hình che giấu không đúng.

## 3. Lưu lịch sử thay đổi bằng hệ thống kiểm soát phiên bản

Git hoặc một hệ thống quản lý phiên bản tương đương là nơi lưu lịch sử định nghĩa hạ tầng. Mỗi thay đổi nên có ngữ cảnh đủ để người khác hiểu lý do và tác động, không chỉ có một commit khó diễn giải.

### 3.1. Một thay đổi nên có dấu vết gì?

Một thay đổi hạ tầng có thể được liên kết với:

- Issue, yêu cầu thay đổi hoặc ticket mô tả nhu cầu.
- Pull request chứa diff, giải thích lý do, phạm vi và rủi ro.
- Người đề xuất, người review và người phê duyệt.
- Kết quả validation, test, policy check, security scan và plan.
- Artifact plan hoặc bản tóm tắt tác động được lưu theo chính sách của tổ chức.
- Run hoặc deployment ID, môi trường đích và thời điểm apply.
- Kết quả sau áp dụng, kiểm tra sức khỏe và liên kết dashboard.
- Hướng khắc phục hoặc rollback nếu thay đổi gây tác động không mong muốn.

Commit message và pull request nên mô tả ý nghĩa vận hành. Ví dụ, “giới hạn kết nối database cho checkout để giữ headroom khi tải đỉnh” hữu ích hơn “update database”. Nếu thay đổi được thực hiện khẩn cấp trực tiếp trên production, cần tạo hồ sơ ghi nhận sau đó và đưa cấu hình về trạng thái được quản lý bằng mã.

### 3.2. Ví dụ lịch sử Git

```text
commit 8c31a2f
Author: platform-team
Date:   2026-12-01

    Add production network flow logs

    - Enable flow log collection for production subnets
    - Route logs to the approved observability account
    - Add retention and access policy references
    - Link change request CHG-1842
```

Lịch sử này giúp người điều tra biết thay đổi nào đã được đưa vào repository và liên kết tới yêu cầu tương ứng. Nó chưa chứng minh thay đổi đã được áp dụng thành công hoặc production đang chạy đúng cấu hình. Cần thêm bằng chứng từ pipeline và kiểm tra sau triển khai.

### 3.3. Quy tắc review và bảo vệ nhánh

Một quy trình review nên quy định:

- Ai được đề xuất thay đổi và ai có quyền merge.
- Những thư mục hoặc module nào yêu cầu reviewer chuyên trách.
- Khi nào cần phê duyệt từ đội nền tảng, vận hành, bảo mật hoặc owner dịch vụ.
- Kiểm tra tự động nào phải đạt trước khi merge.
- Cách xử lý thay đổi khẩn cấp và yêu cầu review bổ sung sau đó.
- Cách bảo vệ nhánh chính, tag phát hành và artifact đã được duyệt.

Với thay đổi có ảnh hưởng lớn như route mạng, quyền IAM, public exposure, database deletion, encryption hoặc thay đổi vùng triển khai, nên yêu cầu reviewer có chuyên môn và người sở hữu tài nguyên xác nhận tác động. Một người tạo và tự duyệt thay đổi quan trọng có thể làm mất hiệu quả của kiểm soát phân tách nhiệm vụ.

Review cần xem diff và tác động, không chỉ xem pipeline có màu xanh. Câu hỏi hữu ích gồm: tài nguyên nào được tạo, thay thế hoặc xóa? Có downtime không? Có mở rộng quyền không? Có làm tăng chi phí hoặc vượt quota không? Có ảnh hưởng backup, log, cảnh báo hoặc phương án khôi phục không? Có thể áp dụng từng phần hay phải thay đổi đồng thời nhiều phụ thuộc?

## 4. Quy trình áp dụng thay đổi có kiểm soát

Một quy trình IaC điển hình gồm đề xuất, kiểm tra, lập kế hoạch, phê duyệt, áp dụng và xác minh. Từng tổ chức có thể tự động hóa ở mức khác nhau, nhưng các điểm kiểm soát và dấu vết quyết định cần được giữ.

```mermaid
flowchart TD
    A[Yêu cầu thay đổi hoặc issue] --> B[Chỉnh sửa IaC trong nhánh]
    B --> C[Format, validate và kiểm tra tĩnh]
    C --> D[Test module, policy và security scan]
    D --> E[Tạo plan và xem tác động]
    E --> F[Review bởi owner và các đội liên quan]
    F --> G{Được phê duyệt?}
    G -->|Không| B
    G -->|Có| H[Merge và áp dụng qua pipeline]
    H --> I[Kiểm tra trạng thái thực tế và telemetry]
    I --> J{Đạt tiêu chí?}
    J -->|Có| K[Lưu bằng chứng và đóng thay đổi]
    J -->|Không| L[Giảm thiểu, khắc phục hoặc khôi phục]
    L --> M[Ghi nhận kết quả và cập nhật mã]
    M --> K
```

### Bước 1: Tạo thay đổi có phạm vi rõ

Yêu cầu thay đổi cần nêu lý do, môi trường, tài nguyên liên quan, tác động dự kiến và tiêu chí thành công. Ví dụ, tăng dung lượng database cần đi kèm dự báo tải, headroom mong muốn, giới hạn chi phí và điều kiện xác minh sau khi thay đổi.

Nếu thay đổi phát sinh từ sự cố, liên kết nó với incident record hoặc hành động khắc phục. Nếu thay đổi phục vụ yêu cầu bảo mật, ghi rõ kiểm soát cần đạt và bằng chứng xác nhận.

### Bước 2: Kiểm tra cú pháp và tính hợp lệ

Chạy formatter, validator và các kiểm tra tĩnh phù hợp với công cụ. Với Terraform, các lệnh thường gặp gồm:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

Đây là ví dụ cho một dự án Terraform; tham số và quy trình khởi tạo cần theo phiên bản, provider và cấu trúc repository thực tế. Các kiểm tra này không thay thế việc đánh giá quyền, bảo mật, tác động tài nguyên hoặc plan trong môi trường đích.

### Bước 3: Tạo plan và đọc tác động

Plan cho biết công cụ dự định tạo, cập nhật, thay thế hoặc xóa tài nguyên. Reviewer cần xem các thay đổi có phá hủy hoặc thay thế tài nguyên, thay đổi quyền truy cập, public exposure, route, quota, encryption, backup hoặc retention hay không.

Không nên phê duyệt chỉ vì plan không báo lỗi. Một plan hợp lệ về cú pháp vẫn có thể mở database ra Internet, xóa volume, hạ mức mã hóa hoặc thay đổi route gây mất kết nối. Các thay đổi nhạy cảm cần được so sánh với tiêu chí thiết kế và yêu cầu vận hành.

### Bước 4: Phê duyệt và áp dụng đúng artifact

Sau khi plan được review, pipeline nên áp dụng đúng commit và plan đã được phê duyệt theo cơ chế của công cụ. Nếu mã nguồn thay đổi sau khi tạo plan, cần tạo plan mới và review lại. Tránh để một người chỉnh sửa trực tiếp ở bước apply mà không có diff và dấu vết.

Quyền apply production nên được giới hạn cho pipeline hoặc danh tính được ủy quyền, có audit log và thời hạn phù hợp. Người phê duyệt cần biết môi trường đích và phạm vi tài nguyên bị ảnh hưởng.

### Bước 5: Xác minh sau áp dụng

Kiểm tra trạng thái tài nguyên, kết nối, quyền, telemetry, cảnh báo và các luồng dịch vụ liên quan. Với thay đổi có ảnh hưởng đến tải hoặc độ sẵn sàng, theo dõi SLI/SLO và các chỉ số tài nguyên trong khoảng thời gian phù hợp. Nếu thay đổi mạng hoặc quyền truy cập, xác minh cả đường đi hợp lệ lẫn đường đi cần bị chặn.

Đóng thay đổi khi có bằng chứng rằng trạng thái mong muốn đã được áp dụng và dịch vụ vẫn đáp ứng tiêu chí. Lưu pipeline run, artifact plan, commit SHA, môi trường, kết quả kiểm tra và các ngoại lệ còn mở.

## 5. Quản lý state và trạng thái thực tế

Nhiều công cụ IaC lưu state để liên kết định nghĩa trong mã với tài nguyên thực tế. State có thể chứa ID tài nguyên, thuộc tính cấu hình và đôi khi cả dữ liệu nhạy cảm. Vì vậy, state là dữ liệu quan trọng cần được bảo vệ và quản lý có chủ đích.

### 5.1. Yêu cầu với state backend

Với môi trường dùng chung hoặc production, thường cần backend từ xa có:

- Quyền truy cập giới hạn theo môi trường và vai trò.
- Mã hóa khi truyền và khi lưu trữ.
- Versioning hoặc cơ chế khôi phục state theo chính sách.
- Locking hoặc cơ chế tương đương để tránh nhiều tiến trình ghi state đồng thời.
- Audit log cho thao tác đọc, ghi và thay đổi quyền.
- Backup và quy trình khôi phục đã được kiểm tra.
- Chính sách retention và xóa phù hợp với yêu cầu dữ liệu.

File state cục bộ không nên được commit vào Git. Nếu state bị lộ, bị ghi đè hoặc không đồng bộ, công cụ có thể mất khả năng xác định quan hệ giữa mã và tài nguyên. Không tự sửa state bằng tay khi chưa hiểu ảnh hưởng và chưa có bản sao an toàn.

### 5.2. Locking và thao tác đồng thời

Locking ngăn nhiều tiến trình cùng thay đổi một state trong lúc apply. Nếu pipeline bị gián đoạn và lock còn tồn tại, cần xác minh tiến trình cũ đã dừng và state không còn đang được ghi trước khi giải phóng lock. Không xóa lock chỉ để làm pipeline chạy tiếp; thao tác cưỡng bức có thể dẫn đến state không nhất quán hoặc thay đổi chồng lấn.

Tổ chức cần chỉ rõ ai được xử lý lock bị kẹt, quy trình xác minh và cách ghi lại sự kiện. Pipeline nên có cơ chế timeout và báo lỗi rõ để người trực biết cần chuyển cấp.

### 5.3. Drift: mã và hạ tầng thực tế không còn khớp

Configuration drift xảy ra khi trạng thái thực tế khác với định nghĩa được quản lý. Nguyên nhân có thể là thao tác thủ công, một thay đổi ngoài pipeline, cơ chế tự động của nền tảng, thay đổi mặc định của provider hoặc tài nguyên được quản lý bởi hệ thống khác.

Ví dụ, mã quy định database chỉ nhận kết nối từ application subnet, nhưng một thao tác khẩn cấp đã thêm rule cho phép một dải IP rộng hơn. Nếu drift không được phát hiện, nhóm có thể đánh giá sai bề mặt tấn công và khả năng sẵn sàng.

Quy trình xử lý drift nên gồm:

1. Phát hiện bằng plan refresh, drift detection hoặc kiểm tra cấu hình định kỳ.
2. Xác định thay đổi là hợp lệ, khẩn cấp, ngoài ý muốn hay do hệ thống tự quản lý.
3. Đánh giá tác động đến bảo mật, năng lực, chi phí, SLI/SLO và khả năng phục hồi.
4. Chọn hướng xử lý: cập nhật mã để phản ánh thay đổi đã được phê duyệt, hoặc khôi phục hạ tầng về trạng thái mong muốn.
5. Review và áp dụng thay đổi bằng quy trình chuẩn; tránh sửa mã hoặc hạ tầng trực tiếp không có dấu vết.
6. Ghi nguyên nhân, người chịu trách nhiệm, thời điểm và bằng chứng xác nhận drift đã được xử lý.

Không phải mọi khác biệt đều cần tự động ghi đè. Một số thuộc tính do dịch vụ khác hoặc nền tảng quản lý; cần phân định quyền sở hữu trước khi chạy lệnh có thể thay đổi tài nguyên. Chế độ tự động sửa drift chỉ nên áp dụng cho phạm vi đã được hiểu rõ, có kiểm thử và có khả năng khôi phục.

## 6. Quản lý môi trường và thúc đẩy thay đổi an toàn

Development, staging và production có mục đích khác nhau nhưng nên chia sẻ cùng mẫu cấu hình và quy tắc triển khai. Mục tiêu là kiểm tra được thay đổi ở môi trường có rủi ro thấp trước khi áp dụng vào production, đồng thời vẫn giữ khác biệt cần thiết về quy mô, dữ liệu, quyền và khả năng sẵn sàng.

### 6.1. Giữ cấu hình nhất quán có chủ đích

Nên dùng module chung và tham số riêng cho từng môi trường. Những khác biệt như kích thước máy, số replica, retention hoặc vùng triển khai cần được khai báo rõ, có lý do và được review. Tránh để production có một bộ cấu hình bí mật chỉ tồn tại trong console.

Staging không cần giống production về mọi mặt, nhưng phải đủ tương đồng để kiểm tra các giả định quan trọng. Nếu production dùng nhiều vùng còn staging chỉ có một vùng, kết quả kiểm thử failover ở staging không chứng minh khả năng phục hồi đa vùng của production.

### 6.2. Promotion theo cùng một phiên bản

Thay đổi nên được kiểm tra và promote theo commit hoặc version đã xác định. Tránh sao chép thủ công tệp từ staging sang production rồi chỉnh trực tiếp. Khi production cần tham số khác, dùng biến môi trường hoặc cấu hình được quản lý riêng nhưng vẫn nằm trong quy trình review.

Với thay đổi có rủi ro cao, có thể áp dụng theo từng vùng, nhóm tài nguyên hoặc đợt rollout. Sau mỗi đợt, kiểm tra sức khỏe và tiêu chí dừng trước khi tiếp tục. Phương pháp này giảm phạm vi ảnh hưởng khi phát hiện vấn đề, nhưng cần xác định rõ trạng thái trung gian và cách hoàn tất hoặc dừng rollout.

### 6.3. Phân tách quyền giữa môi trường

Credential và quyền của development không nên có khả năng sửa production nếu không cần thiết. Pipeline production nên dùng danh tính riêng, quyền tối thiểu và cơ chế phê duyệt phù hợp. Người review mã không nhất thiết phải có quyền truy cập secret hoặc state của production.

Nên kiểm tra:

- Ai có quyền đọc và ghi state của từng môi trường.
- Ai được phép tạo plan, approve và apply production.
- Pipeline có dùng danh tính workload ngắn hạn hoặc cơ chế xác thực an toàn không.
- Có audit log cho thao tác nhạy cảm và có thể liên kết với commit/change record không.
- Có quy trình thu hồi quyền khi người hoặc đội thay đổi vai trò không.

## 7. Kiểm thử và policy cho IaC

Kiểm thử IaC cần nhiều lớp vì lỗi có thể nằm ở cú pháp, logic module, tương thích provider, chính sách bảo mật hoặc tương tác với tài nguyên hiện có.

### 7.1. Các lớp kiểm tra

| Lớp kiểm tra | Mục tiêu | Ví dụ |
|---|---|---|
| Format và syntax | Mã nhất quán, có thể phân tích | Formatter, parser, validator |
| Module/unit test | Kiểm tra input, output và logic tạo cấu hình | Kiểm tra giá trị mặc định, biến bắt buộc và naming |
| Plan review | Xem tài nguyên sẽ thay đổi | Phát hiện destroy/replace, thay đổi route hoặc quyền |
| Policy as Code | Áp dụng guardrail tổ chức | Chặn public storage, quyền quá rộng hoặc thiếu encryption |
| Security scan | Tìm cấu hình nguy hiểm và lỗi phổ biến | Kiểm tra IAM, network exposure, secret và image policy |
| Integration test | Kiểm tra tương tác giữa module và dịch vụ | Tạo môi trường tạm, kiểm tra kết nối và quyền |
| Post-apply validation | Xác nhận kết quả thực tế | Kiểm tra endpoint, route, log, metric và trạng thái tài nguyên |

Không phải mọi thay đổi đều cần toàn bộ các lớp kiểm thử giống nhau. Mức kiểm tra phải tương xứng với phạm vi và rủi ro. Thay đổi một nhãn có thể chỉ cần validation và review; thay đổi network, IAM, database hoặc vùng production cần kiểm tra sâu hơn.

### 7.2. Guardrail có thể thực thi

Policy as Code giúp chuyển yêu cầu tổ chức thành kiểm tra tự động. Ví dụ, pipeline có thể chặn:

- Storage chứa dữ liệu nhạy cảm nhưng không bật encryption.
- Security group mở cổng quản trị ra toàn Internet.
- Workload có quyền quản trị toàn tài khoản khi chỉ cần quyền đọc một tài nguyên.
- Database production không có backup hoặc retention theo yêu cầu.
- Tài nguyên production thiếu owner, environment hoặc cost-center tag bắt buộc.
- Tài nguyên vượt quota hoặc cấu hình không đáp ứng vùng được phê duyệt.

Policy cần có owner, phạm vi, cách xử lý ngoại lệ và thông điệp lỗi hữu ích. Nếu policy quá rộng hoặc sai, đội có thể tìm cách bỏ qua thay vì sửa đúng vấn đề. Ngoại lệ cần có người phê duyệt, lý do, thời hạn và biện pháp giảm thiểu.

### 7.3. Pipeline minh họa

```yaml
name: infrastructure-change
on:
  pull_request:
    paths:
      - "infrastructure/**"

jobs:
  validate:
    steps:
      - checkout: source
      - run: terraform fmt -check -recursive
      - run: terraform init -backend=false
      - run: terraform validate
      - run: run-iac-policy-checks
      - run: run-iac-security-scan

  plan:
    needs: validate
    steps:
      - checkout: reviewed-commit
      - run: terraform init
      - run: terraform plan -out=approved-change.plan
      - publish: approved-change.plan

  apply-production:
    needs: plan
    environment: production-approval
    steps:
      - checkout: same-reviewed-commit
      - download: approved-change.plan
      - run: terraform apply approved-change.plan
      - run: verify-infrastructure-and-service-health
```

Đây là pseudo workflow để thể hiện các cổng kiểm soát, không phải cấu hình chạy trực tiếp trên một nền tảng CI/CD cụ thể. Cú pháp thực tế, quản lý artifact, phê duyệt môi trường, quyền truy cập và cách truyền state cần theo công cụ đang sử dụng. Artifact plan có thể chứa thông tin nhạy cảm nên phải được bảo vệ, giới hạn người tải và đặt thời hạn lưu phù hợp.

## 8. Rollback, phục hồi và thay đổi không thể đảo ngược

Lưu lịch sử mã giúp biết trạng thái trước đó, nhưng không phải mọi thay đổi hạ tầng đều có thể rollback bằng cách revert commit. Một số thao tác có tác động không thể đảo ngược đơn giản:

- Xóa database, volume hoặc object chứa dữ liệu.
- Thay đổi schema hoặc định dạng dữ liệu.
- Thu hồi key, thay certificate hoặc xoay secret khiến workload cũ không còn xác thực được.
- Thay đổi CIDR, route hoặc DNS có thể làm mất kết nối đến tài nguyên đang chạy.
- Hạ cấp phiên bản dịch vụ có thể không tương thích với state hoặc dữ liệu mới.

Vì vậy, kế hoạch thay đổi cần phân biệt:

- **Revert mã:** đưa định nghĩa trong repository về commit trước. Thao tác này chỉ thay đổi nguồn mô tả; cần plan và review lại trước khi apply.
- **Khôi phục cấu hình:** áp dụng một định nghĩa đã biết để đưa tài nguyên về trạng thái trước, nếu hành động đó an toàn và tương thích.
- **Restore dữ liệu:** phục hồi từ backup hoặc snapshot theo RPO/RTO đã thống nhất.
- **Roll-forward:** tạo thay đổi mới để sửa trạng thái khi quay lại phiên bản cũ không an toàn hoặc không khả thi.

Trước thay đổi có rủi ro cao, cần biết tài nguyên nào có thể bị thay thế hoặc xóa, backup có tồn tại và đã kiểm tra không, ai có quyền dừng thao tác, cách xác minh phục hồi và tác động đến các dịch vụ phụ thuộc. Nếu không có phương án phục hồi phù hợp, thay đổi có thể cần được chia nhỏ hoặc hoãn cho đến khi có kiểm soát.

## 9. Lưu bằng chứng và liên kết lịch sử thay đổi với readiness

Trong Operational Readiness Review, nhóm cần chứng minh cấu hình production có thể được hiểu, tái tạo và kiểm soát. Một gói bằng chứng IaC có thể gồm:

| Bằng chứng | Nội dung cần xác nhận | Owner thường phù hợp |
|---|---|---|
| Repository và module map | Nơi lưu mã, phạm vi tài nguyên và module được sử dụng | Platform hoặc Infrastructure Owner |
| Commit và pull request | Lý do, diff, người review, phê duyệt và ticket liên quan | Người đề xuất và reviewer |
| Pipeline run | Commit được áp dụng, môi trường, kết quả validation/plan/apply | CI/CD hoặc Platform Owner |
| Plan và artifact | Tài nguyên tạo/sửa/xóa, tác động và phiên bản plan | Infrastructure Owner |
| State backend | Quyền truy cập, mã hóa, locking, versioning và backup | Platform Owner |
| Drift report | Sai khác được phát hiện, phân loại và xử lý | Owner của tài nguyên |
| Policy và security checks | Kết quả guardrail, ngoại lệ và thời hạn | Security và Platform |
| Post-apply verification | Trạng thái tài nguyên, kết nối, telemetry và SLI/SLO | Operations cùng owner dịch vụ |
| Runbook và recovery plan | Cách xử lý lỗi apply, drift, mất state hoặc thay đổi gây gián đoạn | Operations, Platform và Development |

Mỗi bằng chứng nên ghi thời điểm, phiên bản, môi trường, người sở hữu và liên kết đến nguồn gốc. Ảnh chụp màn hình hoặc bản sao log không thay thế được nguồn dữ liệu gốc nếu người đánh giá cần kiểm tra lại. Artifact chứa state hoặc plan nhạy cảm phải có kiểm soát truy cập và retention phù hợp.

### Tiêu chí sẵn sàng vận hành cho IaC

Trước khi tiếp nhận một dịch vụ, có thể dùng các câu hỏi sau trong ORR:

- [ ] Các tài nguyên production thuộc phạm vi dịch vụ được quản lý trong repository hoặc có hồ sơ ngoại lệ rõ ràng.
- [ ] Có owner cho repository, module, state backend và từng nhóm tài nguyên quan trọng.
- [ ] Thay đổi được review và có dấu vết phê duyệt trước khi apply production, trừ quy trình khẩn cấp được quy định riêng.
- [ ] Pipeline kiểm tra cú pháp, policy, bảo mật và plan theo mức rủi ro.
- [ ] Quyền apply production được giới hạn, audit được và dùng danh tính phù hợp.
- [ ] State được mã hóa, kiểm soát truy cập, có locking và khả năng phục hồi đã kiểm tra.
- [ ] Drift được phát hiện, phân loại và có quy trình xử lý.
- [ ] Secret không nằm trong repository, log hoặc artifact không được bảo vệ.
- [ ] Môi trường được cấu hình bằng module và tham số có kiểm soát; khác biệt quan trọng được ghi lại.
- [ ] Có kế hoạch phục hồi cho thay đổi có thể phá hủy hoặc không thể đảo ngược.
- [ ] Kết quả apply được xác minh bằng telemetry và kiểm tra sức khỏe dịch vụ.
- [ ] Runbook nêu cách xử lý pipeline thất bại, state lock, drift và thay đổi production ngoài kế hoạch.

Nếu một tiêu chí chưa đạt, cần ghi mức độ ảnh hưởng, owner, hành động giảm thiểu và hạn hoàn thành. Không nên đánh dấu sẵn sàng chỉ vì mã IaC đã được commit; phải xác nhận pipeline, quyền, state và trạng thái thực tế đều nằm trong phạm vi kiểm soát.

## 10. Ví dụ: thay đổi quy tắc mạng cho dịch vụ checkout

Giả sử dịch vụ checkout cần cho phép một worker mới kết nối đến database production. Đội phát triển đề xuất thay đổi, nhưng quyền mạng và database do đội nền tảng quản lý.

**Đề xuất:** ticket mô tả worker, port, nguồn kết nối, lý do nghiệp vụ, thời hạn cần thiết và cách xác minh. Đội phát triển cung cấp bằng chứng về luồng ứng dụng và địa chỉ nguồn dự kiến. Đội nền tảng xác định nơi cấu hình rule và giới hạn mạng. Security xem xét quyền truy cập, phạm vi nguồn và nguyên tắc least privilege. Operations đánh giá ảnh hưởng đến kết nối production, dashboard và runbook.

**Review:** pull request chỉ thêm rule cho dải nguồn đã được xác định, gắn ticket và owner. Pipeline chạy format, validate, policy check và plan. Reviewer kiểm tra plan không mở thêm cổng hoặc xóa rule hiện có. Thay đổi được phê duyệt theo quy trình dành cho production.

**Apply:** pipeline áp dụng đúng commit đã review. Kết quả run được lưu cùng plan, commit SHA và change ID. Đội nền tảng kiểm tra rule thực tế; đội phát triển kiểm tra worker kết nối và xử lý lỗi đúng; Operations theo dõi connection metrics, lỗi database và SLI của checkout.

**Nếu có vấn đề:** nếu kết nối bất thường làm tăng số connection hoặc ảnh hưởng latency, incident commander điều phối các đội. Nhóm có thể giới hạn worker, tắt tính năng hoặc thay đổi rule theo một pull request khẩn cấp đã được review phù hợp. Sau khi ổn định, mọi thay đổi trực tiếp phải được đối chiếu với IaC, đưa trở lại repository và kiểm tra drift.

**Bằng chứng đóng thay đổi:** lưu ticket, pull request, phê duyệt, plan, pipeline run, xác minh sau apply và cập nhật runbook nếu cần. Nhờ đó, khi có sự cố sau này, người vận hành có thể truy ngược thay đổi mạng liên quan thay vì dựa vào trí nhớ của người đã thao tác.

## 11. Những sai lầm thường gặp

- **Chỉ lưu mã mà không quản lý cách apply:** repository có thể đúng nhưng production được thay đổi thủ công. Cần liên kết commit, plan, apply và kiểm tra sau triển khai.
- **Cho phép thay đổi trực tiếp không ghi nhận:** drift tích lũy làm mã không còn phản ánh hạ tầng. Thao tác khẩn cấp cần được ghi lại và đồng bộ về IaC sau đó.
- **Dùng chung state hoặc credential quá rộng:** sự cố ở một môi trường có thể ảnh hưởng môi trường khác. Phân tách quyền và phạm vi state theo ranh giới quản lý.
- **Commit state hoặc secret vào Git:** có thể làm lộ thông tin và tạo bản sao tồn tại lâu dài. Dùng backend và secret manager phù hợp.
- **Áp dụng plan cũ sau khi mã đã đổi:** artifact không còn đại diện cho diff đã review. Tạo plan mới khi commit hoặc điều kiện đầu vào thay đổi.
- **Tin rằng revert commit luôn khôi phục được hạ tầng:** xóa dữ liệu, migration và thay đổi phụ thuộc có thể không đảo ngược. Cần kế hoạch phục hồi theo từng loại tài nguyên.
- **Không kiểm tra tác động phá hủy:** plan có thể hợp lệ nhưng vẫn xóa tài nguyên quan trọng. Reviewer phải đọc kỹ các thao tác replace/destroy.
- **Tự động sửa mọi drift:** có thể ghi đè thay đổi hợp lệ hoặc can thiệp tài nguyên do hệ thống khác quản lý. Phân loại và xác định owner trước khi sửa.
- **Coi staging giống production tuyệt đối:** môi trường thử nghiệm có thể thiếu vùng, quota, dữ liệu hoặc quyền thực tế. Ghi rõ giới hạn của bằng chứng kiểm thử.
- **Không theo dõi chất lượng pipeline IaC:** pipeline lỗi, state backend không sẵn sàng hoặc artifact hết hạn có thể ngăn việc khôi phục và thay đổi khẩn cấp.

Quản lý hạ tầng bằng mã có giá trị khi định nghĩa, lịch sử, quyền thực thi và trạng thái production được liên kết với nhau. Mỗi thay đổi cần có lý do, người sở hữu, review, plan, phê duyệt, kết quả apply và xác minh sau triển khai. Khi các dấu vết đó được duy trì, đội vận hành có thể hiểu hạ tầng đang ở trạng thái nào, đánh giá tác động của thay đổi và đưa ra quyết định readiness dựa trên bằng chứng có thể kiểm tra.

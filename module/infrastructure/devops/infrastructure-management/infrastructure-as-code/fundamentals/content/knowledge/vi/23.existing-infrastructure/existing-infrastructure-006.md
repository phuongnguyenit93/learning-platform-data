# Chia nhỏ phạm vi tiếp nhận theo rủi ro và phụ thuộc

Khi một tổ chức bắt đầu quản lý hạ tầng đã tồn tại bằng Infrastructure as Code (IaC), việc đưa toàn bộ tài nguyên vào một lần thường tạo ra rủi ro lớn. Hệ thống có thể gồm mạng dùng chung, database production, máy chủ ứng dụng, DNS, IAM, storage và nhiều dịch vụ do các nhóm khác nhau vận hành. Một thay đổi nhỏ ở thành phần nền có thể ảnh hưởng đến nhiều consumer; một sai lệch chưa được hiểu rõ có thể khiến plan đề xuất thay thế hoặc xóa tài nguyên đang phục vụ người dùng.

Vì vậy, tiếp nhận hạ tầng hiện có nên được chia thành các phạm vi nhỏ có ranh giới rõ, được sắp xếp theo mức độ rủi ro và quan hệ phụ thuộc. Mỗi phạm vi cần có owner, mục tiêu, tập tài nguyên, state, điều kiện kiểm tra và tiêu chí hoàn tất riêng. Cách làm này giúp nhóm học được hành vi thực tế của hệ thống, kiểm soát tác động và mở rộng dần phạm vi quản lý.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, tiếp nhận brownfield infrastructure cần giữ nguyên tài nguyên đang hoạt động trong khi xây dựng mã mô tả trạng thái mong muốn. Bài viết tập trung vào cách phân rã phạm vi, đánh giá rủi ro/phụ thuộc, chọn thứ tự tiếp nhận, import tài nguyên và kiểm soát mỗi giai đoạn.

## 1. Vì sao không nên tiếp nhận toàn bộ cùng lúc?

Hạ tầng hiện có thường được tạo qua nhiều thời kỳ và công cụ khác nhau. Một số tài nguyên được tạo thủ công, một số do script hoặc pipeline cũ quản lý, một số đã được IaC quản lý nhưng nằm ở repository/state khác. Cấu hình thực tế có thể khác tài liệu hoặc thiết kế ban đầu.

Nếu import hoặc refactor tất cả trong một đợt, nhóm có thể gặp:

- không xác định được chính xác owner và consumer của từng tài nguyên;
- bỏ sót phụ thuộc giữa account, network, DNS, IAM và ứng dụng;
- plan lớn, khó review và khó nhận ra thay đổi nguy hiểm;
- state chứa nhiều tài nguyên có vòng đời và mức rủi ro khác nhau;
- một lỗi cấu hình ảnh hưởng đồng thời nhiều dịch vụ;
- khó khoanh vùng nguyên nhân khi import, refresh hoặc apply thất bại;
- thời gian freeze thay đổi kéo dài và khó phối hợp với các nhóm vận hành.

Chia nhỏ phạm vi giúp giảm số lượng biến động trong mỗi lần tiếp nhận. Nhóm có thể bắt đầu từ một tập tài nguyên ít rủi ro, xác minh quy trình import và review plan, sau đó mở rộng khi đã có bằng chứng rằng cách làm an toàn.

## 2. Xác định phạm vi tiếp nhận

Phạm vi tiếp nhận (adoption scope) là nhóm tài nguyên được đưa vào quản lý IaC trong một giai đoạn. Ranh giới cần đủ nhỏ để kiểm tra được nhưng cũng phải bao gồm các thành phần cần thiết để mô tả một đơn vị hạ tầng có ý nghĩa.

Có thể chia theo:

- **Dịch vụ hoặc miền nghiệp vụ:** ví dụ payments, reporting, identity hoặc observability.
- **Môi trường:** development, test, staging và production.
- **Lớp kiến trúc:** network foundation, shared services, compute, database hoặc application edge.
- **Vòng đời:** tài nguyên tạm thời, tài nguyên dài hạn, tài nguyên có dữ liệu cần lưu giữ.
- **Quyền sở hữu:** một nhóm vận hành hoặc một đơn vị chịu trách nhiệm rõ ràng.
- **State boundary:** nhóm tài nguyên có thể được quản lý và thay đổi trong cùng một state mà không tạo coupling quá lớn.

Không nên chia chỉ theo số lượng resource hoặc theo folder hiện có. Hai tài nguyên ít dòng cấu hình vẫn có thể có ảnh hưởng lớn nếu chúng là DNS zone hoặc IAM role dùng chung. Ngược lại, một nhóm nhiều máy chủ giống nhau trong một môi trường thử nghiệm có thể có rủi ro thấp nếu chúng có vòng đời độc lập.

### Tiêu chí của một phạm vi tốt

Một phạm vi tiếp nhận nên có:

1. Owner có thể xác nhận mục đích và tác động.
2. Danh sách tài nguyên và định danh đủ chính xác.
3. Phụ thuộc đầu vào/đầu ra đã được nhận diện.
4. Cách cô lập state và quyền truy cập rõ ràng.
5. Plan có thể review mà không cần hiểu toàn bộ hệ thống.
6. Điều kiện rollback hoặc phục hồi khả thi.
7. Tiêu chí hoàn tất có thể xác minh.

Nếu không xác định được owner hoặc các phụ thuộc quan trọng, cần thu hẹp phạm vi hoặc hoàn tất discovery trước khi import.

## 3. Đánh giá rủi ro trước khi chọn thứ tự

Không phải mọi tài nguyên đều có mức độ rủi ro như nhau. Trước khi tiếp nhận, hãy đánh giá khả năng xảy ra sự cố và mức độ tác động nếu có sai sót.

### Các yếu tố rủi ro

| Yếu tố | Câu hỏi đánh giá | Dấu hiệu rủi ro cao |
|---|---|---|
| Mức độ quan trọng | Tài nguyên ảnh hưởng dịch vụ nào? | Production critical, ảnh hưởng nhiều dịch vụ |
| Dữ liệu | Có dữ liệu quan trọng hoặc nhạy cảm không? | Database, object storage, encryption key |
| Khả năng thay thế | Có thể tạo lại mà không mất trạng thái không? | ID khó giữ, dữ liệu không thể tái tạo |
| Phạm vi truy cập | Ai có thể thay đổi hoặc truy cập? | IAM, network boundary, public endpoint |
| Phụ thuộc | Bao nhiêu consumer đang dùng? | Shared network, DNS, identity, routing |
| Khả năng quan sát | Có inventory, log và monitoring đầy đủ không? | Không rõ owner hoặc không có audit trail |
| Khả năng phục hồi | Có backup và quy trình restore đã thử chưa? | Backup chưa kiểm chứng, RTO/RPO nghiêm ngặt |
| Độ phức tạp | Provider/API và cấu hình có đặc thù không? | Nhiều provider, nhiều state, phụ thuộc ngoài hệ thống |

Có thể dùng thang điểm thấp/trung bình/cao để phân loại. Nếu tổ chức dùng điểm số, cần định nghĩa tiêu chí và ngưỡng rõ; không nên tạo một điểm tổng duy nhất khiến yếu tố dữ liệu hoặc bảo mật bị che khuất bởi các yếu tố ít quan trọng hơn.

### Rủi ro tiếp nhận khác rủi ro vận hành

Một tài nguyên production có thể đang hoạt động ổn định nhưng việc đưa nó vào state lần đầu vẫn có rủi ro cao. Import sai ID hoặc viết cấu hình không khớp có thể khiến plan tiếp theo đề xuất thay đổi. Do đó, cần đánh giá riêng:

- rủi ro của chính tài nguyên khi vận hành;
- rủi ro của thao tác discovery/import;
- rủi ro của việc thay đổi cấu hình sau khi đã import;
- rủi ro khi chuyển ownership giữa công cụ hoặc nhóm.

Tiếp nhận thành công không đòi hỏi phải thay đổi tài nguyên ngay. Một giai đoạn đầu có thể chỉ import và chứng minh plan không có thay đổi ngoài dự kiến.

## 4. Lập bản đồ phụ thuộc trước khi chia phạm vi

Phụ thuộc quyết định thứ tự tiếp nhận. Nếu một ứng dụng phụ thuộc vào subnet, DNS, IAM role và database, cần hiểu các quan hệ này trước khi quyết định đưa từng phần vào state nào.

### Nguồn thông tin về phụ thuộc

- Mã IaC hiện có và các state đang được sử dụng.
- Cloud resource graph, API và inventory.
- VPC/VNet, subnet, route table, firewall và security group.
- DNS record, load balancer, certificate và endpoint.
- IAM role, policy, trust relationship và service identity.
- Monitoring, backup, scheduler và automation.
- Application configuration, connection string và deployment manifest.
- Trao đổi xác nhận với owner của dịch vụ và nhóm vận hành.

Không một nguồn nào chắc chắn chứa đầy đủ quan hệ. Ví dụ, Terraform graph chỉ hiển thị những phụ thuộc trong cấu hình hiện tại; nó không biết mọi ứng dụng ngoài repository đang dùng một IP hoặc DNS name.

### Phân loại quan hệ

| Loại quan hệ | Ví dụ | Ảnh hưởng đến kế hoạch tiếp nhận |
|---|---|---|
| Phụ thuộc nền tảng | VM cần subnet và route | Nên hiểu hoặc tiếp nhận network foundation trước |
| Phụ thuộc dịch vụ | API cần database endpoint | Phải xác nhận consumer và lịch thay đổi |
| Phụ thuộc danh tính | Workload cần IAM role | Kiểm soát quyền và trust policy riêng |
| Phụ thuộc dữ liệu | Backup cần encryption key | Không tách key khỏi vòng đời dữ liệu |
| Phụ thuộc vận hành | Alert và scheduler tham chiếu resource ID | Cập nhật cùng lúc hoặc xác định giao diện ổn định |
| Phụ thuộc ngoài IaC | Hệ thống khác dùng DNS/IP | Cần xác nhận bằng inventory, log và owner |

### Xác định thứ tự theo dependency graph

Thông thường, các lớp nền tảng như account, network, identity và shared services có nhiều consumer. Chúng có thể được discovery và quản lý trước, nhưng do phạm vi ảnh hưởng lớn nên thay đổi thực tế cần kiểm soát chặt. Các workload độc lập có thể được tiếp nhận sau theo từng dịch vụ.

Không nên hiểu “tiếp nhận trước” là “thay đổi trước”. Có thể import và xác minh một thành phần nền mà chưa apply bất kỳ thay đổi cấu hình nào. Thứ tự triển khai cần được xác định riêng theo phụ thuộc và rủi ro.

## 5. Xây dựng ma trận ưu tiên

Ma trận ưu tiên giúp nhóm quyết định phạm vi nào có thể tiếp nhận sớm, phạm vi nào cần discovery hoặc approval bổ sung.

| Nhóm phạm vi | Rủi ro điển hình | Phụ thuộc | Hướng tiếp cận |
|---|---|---|---|
| Tài nguyên dev có thể tái tạo | Thấp | Ít | Pilot để thử quy trình discovery/import |
| Workload test độc lập | Thấp đến trung bình | Vừa | Tiếp nhận theo dịch vụ và xác minh plan |
| Shared monitoring/logging | Trung bình | Nhiều consumer | Lập inventory và xác nhận owner/retention trước |
| Network foundation | Cao | Rất nhiều consumer | Discovery sâu, chia subnet/routing/security scope, hạn chế thay đổi |
| IAM và trust policy | Cao | Nhiều workload | Tách theo role/domain, review quyền và đường assume role |
| Database production | Rất cao | Ứng dụng, backup, key, monitoring | Import không thay đổi trước; xác minh backup/restore và owner |
| DNS hoặc shared edge | Cao | Nhiều dịch vụ bên ngoài | Chia zone/record theo owner, kiểm soát TTL và cutover |

Ma trận là điểm khởi đầu, không phải thứ tự cố định cho mọi hệ thống. Ví dụ network foundation có thể cần discovery trước database vì database phụ thuộc mạng; nhưng thao tác import database có thể ít thay đổi hơn và được thực hiện trước trong một state riêng nếu owner và dependency đã rõ. Hãy dùng dependency để xác định thứ tự kỹ thuật và risk để xác định mức kiểm soát.

## 6. Chia phạm vi theo giai đoạn

Một lộ trình tiếp nhận thường gồm nhiều giai đoạn có tiêu chí đầu ra riêng.

### Giai đoạn 1: Discovery và inventory

Mục tiêu là biết những gì đang tồn tại và ai chịu trách nhiệm.

- Thu thập ID, loại resource, account, region, tag và owner.
- Xác định tài nguyên nào đã được IaC quản lý ở state khác.
- Lập bản đồ phụ thuộc và consumer.
- Ghi nhận cấu hình thực tế, dữ liệu và yêu cầu retention.
- Phân loại rủi ro, khả năng tái tạo và mức độ quan sát.

Ở giai đoạn này, chưa cần import hoặc apply. Kết quả là danh sách tài nguyên có nguồn gốc và phạm vi rõ.

### Giai đoạn 2: Pilot ít rủi ro

Chọn một nhóm nhỏ có owner rõ, ít phụ thuộc và có thể khôi phục. Ví dụ, tài nguyên development hoặc một nhóm monitoring độc lập.

- Viết cấu hình mô tả đúng tài nguyên hiện tại.
- Chuẩn bị backend/state riêng.
- Import resource vào đúng địa chỉ.
- Chạy plan và kiểm tra không có thay đổi ngoài dự kiến.
- Thử quy trình review, backup và xử lý sai lệch.

Pilot giúp kiểm tra cách nhóm tổ chức mã và thao tác import trước khi áp dụng cho tài nguyên quan trọng.

### Giai đoạn 3: Shared foundation

Tiếp nhận các thành phần dùng chung như network, DNS, IAM hoặc logging theo từng miền có owner. Vì các thành phần này có nhiều consumer, cần tách nhỏ theo ranh giới quản lý và xác nhận phụ thuộc ngoài IaC.

Ưu tiên import và quản lý trạng thái trước. Mọi thay đổi cấu hình cần plan riêng, review kỹ và có lịch triển khai được các consumer chấp thuận.

### Giai đoạn 4: Workload và data services

Tiếp nhận từng ứng dụng hoặc dịch vụ dữ liệu. Xác định rõ database, storage, compute, secret và identity thuộc owner nào. Với database production, cần kiểm tra backup, restore, retention và cách provider xử lý thuộc tính có thể gây replacement.

### Giai đoạn 5: Mở rộng và chuẩn hóa

Sau khi các phạm vi đầu tiên ổn định, có thể mở rộng sang môi trường khác, chuẩn hóa module và policy, loại bỏ cấu hình trùng lặp và thiết lập drift detection. Không gom tất cả state vào một state duy nhất chỉ để giảm số lượng file.

## 7. Xác định ranh giới state và ownership

Chia phạm vi tiếp nhận cần gắn với ranh giới state và owner. Một state nên quản lý tập tài nguyên có quan hệ vòng đời và quyền thay đổi phù hợp.

Các nguyên tắc:

- Một tài nguyên vật lý chỉ nên có một state/owner IaC chịu trách nhiệm quản lý chính.
- Không import một resource đã được state khác quản lý nếu chưa có quy trình chuyển ownership.
- Tách state khi nhóm tài nguyên có owner, quyền, lịch thay đổi hoặc mức độ rủi ro khác nhau rõ rệt.
- Giữ các tài nguyên phụ thuộc gần nhau khi chúng thường cần thay đổi cùng nhau và có cùng owner.
- Dùng output hoặc giao diện cấu hình ổn định để truyền thông tin giữa các state.
- Không chia state quá nhỏ đến mức tạo hàng loạt phụ thuộc và orchestration khó vận hành.

Ví dụ cấu trúc tham khảo:

```text
infrastructure/
  foundation/
    network/
    identity/
    dns/
  services/
    payments/
    reporting/
  data/
    payments-database/
    reporting-storage/
```

Đây là cách tổ chức logic; backend key và state boundary cần được xác định theo ownership và vòng đời thực tế. Cùng một folder không nhất thiết phải là cùng một state, và một state cũng không nên được nhiều team cùng thay đổi mà không có quy trình điều phối.

## 8. Import theo phạm vi nhỏ

Sau khi chọn một phạm vi, cần ánh xạ tài nguyên thật vào địa chỉ resource trong cấu hình. Terraform hỗ trợ `import` block (Terraform 1.5 trở lên) và lệnh `terraform import`.

Ví dụ import một security group đã tồn tại:

```hcl
import {
  to = aws_security_group.application
  id = "sg-0123456789abcdef0"
}
```

Resource block tương ứng phải được khai báo với cấu hình phù hợp. Sau đó chạy plan để xem Terraform nhận diện tài nguyên và đề xuất thay đổi nào.

```shell
terraform plan
```

Mục tiêu của lần plan đầu sau import là hiểu sai lệch giữa cấu hình và thực tế. Nếu plan đề xuất thay đổi, cần phân loại:

- cấu hình HCL chưa phản ánh thuộc tính thực tế;
- thuộc tính do provider tự sinh hoặc không thể quản lý;
- drift do thay đổi ngoài IaC;
- giá trị mặc định hoặc schema provider khác với giả định;
- thay đổi thực sự được yêu cầu và đã được phê duyệt.

Không apply chỉ để làm plan hết diff. Cần cập nhật mã để phản ánh trạng thái mong muốn đã được xác nhận hoặc lập kế hoạch thay đổi riêng.

### Import không tự viết cấu hình hoàn chỉnh

Import tạo liên kết trong state. Nó không tự thiết kế module, không xác nhận owner và không quyết định giá trị mong muốn cho mọi thuộc tính. Cấu hình resource vẫn cần được viết, review và so sánh với hạ tầng thật.

## 9. Quản lý drift trong giai đoạn tiếp nhận

Drift là khác biệt giữa cấu hình mong muốn, state và tài nguyên thực tế. Khi tiếp nhận hạ tầng đã có, drift thường xuất hiện do thay đổi thủ công, automation khác hoặc tài liệu cũ.

Không phải mọi khác biệt đều là lỗi. Một số thuộc tính do provider quản lý hoặc được dịch vụ tự điều chỉnh; một số thay đổi là ngoại lệ có chủ đích. Cần phân loại trước khi quyết định sửa.

### Phân loại drift

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Drift ngoài ý muốn | Firewall được mở thủ công | Xác định tác động, khôi phục qua IaC sau review |
| Khác biệt hợp lệ | Thuộc tính do cloud tự sinh | Dùng computed/optional attribute đúng schema, không ép giá trị |
| Thay đổi được phê duyệt | Scale tạm thời do incident | Cập nhật mã hoặc ghi nhận thời hạn ngoại lệ |
| Sai khác do provider | Default hoặc schema thay đổi sau nâng phiên bản | Xác minh provider version và nâng cấp riêng |
| Tài nguyên đã thay đổi owner | Được chuyển sang team/công cụ khác | Chuyển ownership và state theo quy trình |

Refresh-only plan có thể giúp xem những thay đổi provider đọc được từ hạ tầng. Tuy nhiên, refresh-only apply cập nhật state để phản ánh thực tế; nó không tự đưa hạ tầng về cấu hình mong muốn. Chỉ dùng sau khi đã phân loại drift và quyết định trạng thái nào cần được ghi nhận.

## 10. Bảo vệ tài nguyên có rủi ro cao trong quá trình tiếp nhận

Một số resource cần guardrail đặc biệt vì import hoặc thay đổi nhầm có thể gây mất dữ liệu hoặc gián đoạn lớn.

### Database và storage

- Xác nhận owner dữ liệu, retention và yêu cầu pháp lý.
- Kiểm tra snapshot, backup và thử restore.
- Đọc kỹ thuộc tính có thể gây replacement hoặc xóa dữ liệu.
- Bật deletion protection hoặc lifecycle guardrail phù hợp.
- Không thay đổi encryption key, retention hoặc replication trong cùng đợt import nếu chưa đánh giá riêng.

### Network và DNS

- Xác định consumer, route, peering, firewall và endpoint ngoài IaC.
- Kiểm tra ảnh hưởng đến nhiều dịch vụ và vùng.
- Xem xét TTL, propagation và thời điểm cutover.
- Không đổi CIDR, IP hoặc DNS target chỉ để làm cấu hình trông nhất quán.

### IAM và secrets

- Xác định principal và workload đang dùng role/policy.
- Không xoay hoặc thay secret trong cùng thay đổi tiếp nhận nếu không có kế hoạch riêng.
- Kiểm tra trust policy và quyền rộng trước khi import.
- Giữ secret trong secret manager; tránh ghi giá trị bí mật vào HCL, state artifact hoặc log không bảo vệ.

### `prevent_destroy` và deletion protection

`prevent_destroy` có thể chặn plan hủy khi lifecycle rule còn trong cấu hình. Tuy nhiên, nếu resource block bị xóa khỏi mã, rule đó cũng không còn tác dụng. Cần kết hợp với deletion protection ở nền tảng, IAM, policy và approval. Đối với tài nguyên quan trọng, không dựa vào một guardrail duy nhất.

## 11. Quy trình kiểm soát mỗi phạm vi tiếp nhận

Mỗi phạm vi nên đi qua cùng một quy trình có thể lặp lại:

1. **Scope:** xác định danh sách resource, owner, môi trường và state đích.
2. **Discover:** thu thập ID, thuộc tính thực tế, consumer và phụ thuộc.
3. **Risk review:** đánh giá dữ liệu, criticality, quyền, khả năng thay thế và phục hồi.
4. **Prepare:** viết cấu hình, backend/state và import mapping; khóa dependency cần thiết.
5. **Import:** liên kết tài nguyên hiện có vào đúng địa chỉ state.
6. **Plan:** chạy plan không apply; rà soát create/update/replace/destroy và drift.
7. **Reconcile:** điều chỉnh mã hoặc import mapping để phản ánh trạng thái mong muốn đã được owner xác nhận.
8. **Approve:** yêu cầu owner và người có thẩm quyền chấp thuận thay đổi cần thiết.
9. **Apply:** chỉ thực hiện thay đổi đã duyệt; nếu mục tiêu chỉ là tiếp nhận, plan nên không còn thao tác ngoài dự kiến.
10. **Verify:** xác minh state, resource ID, consumer, monitoring và backup.
11. **Handover:** cập nhật inventory, ownership, runbook và quy trình vận hành.

Mỗi phạm vi cần có tiêu chí dừng. Nếu phát hiện resource không rõ owner, dependency chưa xác minh hoặc plan chứa thao tác phá hủy ngoài dự kiến, tạm dừng phạm vi đó và xử lý trước khi mở rộng.

## 12. Đo lường tiến độ và mức độ sẵn sàng

Không nên đo tiến độ chỉ bằng số lượng resource đã import. Một phạm vi chỉ được xem là tiếp nhận tốt khi owner, state, cấu hình và quy trình vận hành đều rõ.

Các chỉ số có thể theo dõi:

- tỷ lệ tài nguyên trong phạm vi đã có owner và ID xác minh;
- tỷ lệ phụ thuộc quan trọng đã được lập bản đồ;
- tỷ lệ resource import thành công mà không phát sinh thay đổi ngoài dự kiến;
- số lượng plan có destroy/replace cần điều tra;
- số drift chưa có owner hoặc quyết định xử lý;
- tỷ lệ backup đã được kiểm tra restore;
- số state có quyền truy cập và locking phù hợp;
- số workflow triển khai đã áp dụng review, approval và concurrency control;
- số ngoại lệ bảo mật còn hiệu lực và thời điểm hết hạn.

Một phạm vi có nhiều tài nguyên nhưng chưa rõ owner hoặc phụ thuộc chưa nên được xem là hoàn tất. Chất lượng ownership và khả năng vận hành quan trọng hơn số lượng import.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Import toàn bộ hạ tầng trong một đợt | Plan lớn, khó review và khoanh vùng lỗi | Chia theo owner, dependency và mức rủi ro |
| Chia theo folder hiện có mà không hiểu ownership | Một state có thể chứa tài nguyên nhiều vòng đời | Xác định owner và state boundary trước |
| Chọn tài nguyên ít dòng cấu hình làm pilot dù phụ thuộc lớn | Pilot có thể tác động rộng | Chọn phạm vi ít phụ thuộc và có thể khôi phục |
| Import mà không kiểm tra resource ID | Có thể liên kết nhầm tài nguyên cùng tên | Xác minh ID, account, region và owner |
| Apply ngay sau import | Có thể replace hoặc thay đổi tài nguyên đang chạy | Review plan và reconcile cấu hình trước |
| Chỉ xem dependency trong một root module | Bỏ sót consumer ngoài repository/state | Kết hợp inventory, cloud graph và xác nhận owner |
| Nhiều state cùng quản lý một resource | State và pipeline có thể xung đột | Một owner/state quản lý chính, các bên khác dùng output |
| Coi mọi drift là lỗi cần ghi đè | Có thể phá thay đổi hợp lệ hoặc gây outage | Phân loại drift và review trước khi sửa |
| Không có backup/restore test | Không biết có thể phục hồi sau sai sót hay không | Kiểm tra restore trước khi tiếp nhận phạm vi quan trọng |
| Đo tiến độ bằng số resource import | Che giấu rủi ro ownership và vận hành | Đo theo tiêu chí hoàn tất của từng phạm vi |

## 14. Quy trình thực hành đề xuất

Khi tiếp nhận một hệ thống cloud đã hoạt động, có thể thực hiện:

1. Lập inventory và xác minh owner của từng resource.
2. Thu thập dependency graph trong và ngoài IaC.
3. Phân loại rủi ro theo dữ liệu, criticality, khả năng thay thế, quyền và phục hồi.
4. Chia thành phạm vi có state boundary và ownership rõ.
5. Chọn pilot nhỏ, ít phụ thuộc để thử import và quy trình review.
6. Tiếp nhận từng lớp nền tảng và workload theo thứ tự dependency đã xác minh.
7. Với mỗi phạm vi, import rồi chạy plan để nhận diện drift; không apply khi chưa hiểu diff.
8. Bảo vệ database, network, IAM và storage bằng approval, backup và guardrail phù hợp.
9. Xác minh state, resource, consumer và vận hành trước khi chuyển sang phạm vi kế tiếp.
10. Chuẩn hóa module, policy, monitoring và runbook sau khi các phạm vi ổn định.

## 15. Tự kiểm tra

Một hệ thống hiện có gồm VPC dùng chung, database production, ba ứng dụng và một nhóm máy chủ development. Hãy trả lời:

- Nên bắt đầu discovery từ những thành phần nào và vì sao?
- Nhóm máy chủ development có đủ điều kiện làm pilot không? Cần xác minh điều gì?
- VPC có những consumer nào ngoài ba ứng dụng đã biết?
- Database production cần owner, backup, retention và guardrail nào trước khi import?
- Những resource nào nên nằm trong state riêng và ai là owner?
- Nếu plan sau import đề xuất thay thế database, nhóm cần làm gì trước khi apply?
- Làm sao xử lý drift do một nhóm khác đã thay đổi security group?
- Tiêu chí nào chứng minh một phạm vi đã được tiếp nhận và có thể chuyển sang giai đoạn kế tiếp?

Tiếp nhận hạ tầng hiện có là quá trình xây dựng quyền quản lý từng bước. Khi chia phạm vi theo owner, rủi ro và phụ thuộc, nhóm có thể import tài nguyên mà không làm xáo trộn dịch vụ, hiểu rõ drift và mở rộng IaC theo một lộ trình có thể kiểm chứng.

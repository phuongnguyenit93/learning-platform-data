# Ghi nhận thay đổi cấu hình và khả năng quay lại phiên bản trước

Cấu hình quyết định cách một dịch vụ hoạt động trong từng môi trường: endpoint, giới hạn tài nguyên, timeout, feature flag, kết nối phụ thuộc, chính sách retry và nhiều tham số khác. Một thay đổi nhỏ như tăng timeout, đổi địa chỉ database hoặc bật một tính năng có thể làm thay đổi hành vi của toàn bộ hệ thống. Vì vậy, trước khi đưa dịch vụ vào production, nhóm cần chứng minh rằng thay đổi cấu hình có thể truy vết, được kiểm tra, được phê duyệt đúng mức và có phương án phục hồi khi kết quả không như dự kiến.

Khả năng quay lại phiên bản trước (rollback) cần được thiết kế cùng với cách quản lý cấu hình. Nhóm phải biết phiên bản nào đang chạy, cấu hình nào đi cùng phiên bản đó, thay đổi nào đã được áp dụng, ai thực hiện và cách khôi phục trạng thái an toàn. Với secret, việc quay lại còn cần xét vòng đời thông tin xác thực, thời hạn hiệu lực và nguy cơ khôi phục một credential đã bị thu hồi.

## 1. Phân biệt cấu hình và secret

**Cấu hình (configuration)** là các tham số điều khiển hành vi hoặc cách kết nối của dịch vụ. Ví dụ: hostname, port, timeout, retry count, feature flag, log level, pool size, giới hạn request, tên queue và mức tài nguyên.

**Secret** là thông tin nhạy cảm dùng để xác thực, cấp quyền hoặc bảo vệ dữ liệu. Ví dụ: mật khẩu, API token, private key, certificate private key, signing key, database credential và encryption key. Secret có thể được tham chiếu trong cấu hình, nhưng giá trị của nó cần được quản lý bằng cơ chế bảo vệ riêng.

| Khía cạnh | Cấu hình thông thường | Secret |
|---|---|---|
| Ví dụ | Timeout, endpoint, feature flag, pool size | Password, token, private key, credential |
| Lưu trữ | Repository được kiểm soát, configuration store hoặc hệ thống khai báo hạ tầng | Secret manager hoặc vault được kiểm soát truy cập |
| Review thay đổi | Có thể xem diff giá trị nếu không chứa dữ liệu nhạy cảm | Review tham chiếu, quyền và metadata; không đưa giá trị bí mật vào diff hoặc log |
| Versioning | Có thể lưu phiên bản cấu hình và lịch sử thay đổi | Quản lý version/rotation trong secret manager, có audit và chính sách truy cập |
| Rollback | Khôi phục bản cấu hình trước nếu còn tương thích | Chỉ khôi phục secret version nếu credential vẫn hợp lệ và chưa bị thu hồi |

Không được xem mọi giá trị trong file cấu hình là an toàn để commit. Endpoint nội bộ, tên tenant, thông tin định danh và một số tham số có thể tiết lộ kiến trúc hoặc dữ liệu vận hành. Nhóm cần phân loại dữ liệu trước khi chọn nơi lưu trữ và quyền truy cập.

### Tham chiếu secret từ cấu hình

File cấu hình nên chứa tên hoặc định danh tham chiếu đến secret, không chứa giá trị bí mật. Ví dụ minh họa:

```yaml
payment:
  endpoint: https://payments.internal.example
  connect-timeout: 2s
  credential:
    secretRef:
      store: production-vault
      key: services/order-api/payment-token
      version: current
```

Đây là cấu trúc giả định để minh họa. Tên trường và cách tham chiếu phụ thuộc nền tảng. Cần bảo đảm runtime hoặc workload identity chỉ có quyền đọc đúng secret cần thiết, ở đúng môi trường. Không ghi token, password hoặc private key vào file cấu hình, biến môi trường được dump, command line, log, ticket hay bản chụp màn hình.

## 2. Nguyên tắc quản lý cấu hình có thể truy vết

Một quy trình đáng tin cậy cần bảo đảm các nguyên tắc sau:

- **Có nguồn chuẩn (source of truth):** mỗi cấu hình có nơi quản lý chính thức và owner rõ ràng; tránh nhiều bản sao được chỉnh sửa độc lập.
- **Có version:** thay đổi được lưu thành commit, release hoặc version có định danh ổn định để so sánh và khôi phục.
- **Có lịch sử và audit:** biết ai đề xuất, ai review, ai phê duyệt, ai áp dụng, khi nào và ở môi trường nào.
- **Có phân tách môi trường:** development, test, staging và production có cấu hình phù hợp; không dùng chung credential hoặc mặc định môi trường thử nghiệm cho production.
- **Có kiểm tra trước khi áp dụng:** schema, kiểu dữ liệu, miền giá trị, tham chiếu, policy và tương thích được xác minh.
- **Có rollout kiểm soát:** thay đổi được áp dụng theo phạm vi phù hợp, có quan sát và điều kiện dừng.
- **Có phương án phục hồi:** xác định bản cấu hình trước, thứ tự rollback, điều kiện khôi phục và cách xác minh sau rollback.
- **Có quản lý secret riêng:** giá trị nhạy cảm được lưu, truy cập, xoay vòng và thu hồi qua hệ thống được kiểm soát.

Versioning chỉ có ích nếu phiên bản đó có thể tái tạo. Nếu một file được lưu trong Git nhưng giá trị thực tế bị ghi đè thủ công trên production, repository không còn phản ánh trạng thái đang chạy. Cần có cơ chế phát hiện và xử lý config drift.

## 3. Chọn nguồn chuẩn và mô hình quản lý

Tổ chức có thể quản lý cấu hình theo nhiều mô hình:

- **Configuration as code:** cấu hình được mô tả bằng file có version, review và pipeline kiểm tra.
- **GitOps:** repository khai báo trạng thái mong muốn; controller đối chiếu trạng thái thực tế và đồng bộ theo policy.
- **Configuration management system:** một hệ thống chuyên dụng lưu giá trị, phân phối theo môi trường và hỗ trợ audit.
- **Secret manager:** lưu secret, quản lý version, policy truy cập, rotation và audit riêng.

Một hệ thống có thể kết hợp các mô hình. Ví dụ, Git lưu cấu hình không nhạy cảm và định danh secret; secret manager lưu giá trị credential; pipeline triển khai tham chiếu đúng version hoặc alias theo quy định.

### Xác định owner và quyền thay đổi

Với mỗi nhóm cấu hình, cần chỉ rõ:

- Owner nghiệp vụ hoặc kỹ thuật chịu trách nhiệm về ý nghĩa và giá trị.
- Nhóm có quyền đề xuất và review thay đổi.
- Người hoặc cơ chế có quyền phê duyệt production.
- Thành phần có quyền áp dụng cấu hình vào runtime.
- Nhóm vận hành có quyền đọc, kiểm tra và khôi phục khi sự cố.

Không nên để mọi kỹ sư có quyền chỉnh trực tiếp production nếu không có kiểm soát phù hợp. Quyền truy cập cần theo nguyên tắc least privilege, được cấp theo vai trò và có audit. Truy cập khẩn cấp cần có lý do, thời hạn, ghi nhận và review sau khi sử dụng.

## 4. Phân tách cấu hình theo môi trường

Mỗi môi trường có mục đích, dữ liệu và ranh giới truy cập khác nhau. Nhóm nên xác định rõ:

- **Development:** hỗ trợ phát triển nhanh; có thể dùng mock hoặc dịch vụ thử nghiệm.
- **Test/QA:** phục vụ kiểm thử chức năng, tích hợp và hồi quy với dữ liệu được kiểm soát.
- **Staging/pre-production:** mô phỏng production đủ gần để kiểm tra cấu hình, tải, kết nối và quy trình triển khai.
- **Production:** phục vụ người dùng thật, dùng endpoint, quota, quyền, secret và chính sách bảo vệ đã được phê duyệt.

Các tham số có thể khác nhau theo môi trường, nhưng cấu trúc và quy tắc validation nên nhất quán. Ví dụ, production có thể dùng pool lớn hơn staging, nhưng phải nằm trong capacity đã kiểm chứng. Endpoint staging không được tự động trở thành giá trị mặc định khi thiếu biến cấu hình production.

### Tránh cấu hình mặc định nguy hiểm

Các giá trị mặc định như `debug=true`, log level quá chi tiết, TLS verification bị tắt, retry không giới hạn, quyền admin hoặc endpoint sandbox có thể gây rủi ro khi vô tình được dùng ở production. Với tham số quan trọng, nên yêu cầu giá trị tường minh hoặc dùng default an toàn.

Pipeline cần xác minh môi trường đích, namespace/account, region, service identity và secret reference trước khi áp dụng. Một deployment thành công về kỹ thuật nhưng trỏ nhầm database hoặc vault của môi trường khác vẫn là lỗi nghiêm trọng.

## 5. Ghi nhận một thay đổi cấu hình

Mỗi thay đổi cần một bản ghi đủ để người khác hiểu mục đích, phạm vi, rủi ro, cách triển khai và cách phục hồi. Có thể dùng change request, pull request, deployment record hoặc hệ thống quản lý thay đổi của tổ chức, miễn là thông tin được liên kết và truy vết được.

### Trường thông tin nên có

| Trường | Nội dung |
|---|---|
| Change ID | Mã định danh duy nhất của thay đổi |
| Dịch vụ và môi trường | Service, namespace/account, region và môi trường đích |
| Phiên bản | Commit, release, config bundle hoặc version hiện tại và version dự kiến |
| Mục đích | Vấn đề cần giải quyết hoặc kết quả mong muốn |
| Phạm vi | Tham số, thành phần, tenant hoặc nhóm người dùng bị ảnh hưởng |
| Diff | Giá trị trước/sau của cấu hình không nhạy cảm; secret chỉ thể hiện reference hoặc metadata an toàn |
| Rủi ro và phụ thuộc | Tác động đến SLI/SLO, năng lực, bảo mật, database, network hoặc dịch vụ khác |
| Kiểm tra | Schema validation, test, staging result, policy check và người xác nhận |
| Rollout | Thời điểm, thứ tự, phạm vi, canary/percentage và người thực hiện |
| Rollback | Version trước, điều kiện kích hoạt, bước thực hiện, thời gian dự kiến và giới hạn |
| Phê duyệt | Reviewer, approver, ngoại lệ và người chấp nhận rủi ro nếu có |
| Kết quả | Thời điểm áp dụng, trạng thái, quan sát sau triển khai và liên kết bằng chứng |

Không phải mọi thay đổi đều cần cùng mức phê duyệt. Thay đổi ít rủi ro, dễ đảo ngược có thể theo luồng gọn; thay đổi ảnh hưởng xác thực, dữ liệu, routing, quota hoặc chức năng trọng yếu cần review sâu hơn. Tiêu chí và cấp phê duyệt phải theo chính sách của tổ chức.

### Diff cần dễ hiểu và có ngữ cảnh

Một diff chỉ cho biết giá trị thay đổi. Người review còn cần hiểu vì sao thay đổi, tác động ở tải bình thường và khi lỗi, có phụ thuộc nào cần thay đổi đồng bộ và cách xác minh. Với thay đổi lớn, nên tách thành các bước nhỏ để dễ review và dễ xác định nguyên nhân khi xảy ra lỗi.

Ví dụ, thay `connectTimeout` từ 1 giây lên 3 giây có thể giảm lỗi giả khi phụ thuộc chậm, nhưng cũng giữ connection và request lâu hơn. Change record cần nêu dữ liệu latency hỗ trợ quyết định, tổng deadline, giới hạn connection pool và alert sẽ theo dõi sau khi áp dụng.

## 6. Validation trước khi áp dụng

Validation nên diễn ra ở nhiều lớp, từ cú pháp đến hành vi thực tế:

1. **Syntax/schema:** file parse được, đúng schema và đúng kiểu dữ liệu.
2. **Required fields:** tham số bắt buộc có mặt; không có giá trị rỗng hoặc placeholder trong production.
3. **Range/constraint:** timeout, pool size, replica count, quota và giới hạn nằm trong miền cho phép.
4. **Cross-field validation:** các giá trị liên quan tương thích, ví dụ min pool không lớn hơn max pool; retry budget không vượt deadline.
5. **Reference validation:** endpoint, secret reference, certificate, namespace và resource tồn tại đúng môi trường.
6. **Policy/security:** không có secret hard-code, quyền quá rộng, TLS verification bị tắt hoặc cấu hình vi phạm policy.
7. **Compatibility:** phiên bản ứng dụng, schema dữ liệu, API và dependency hiểu được cấu hình mới.
8. **Runtime verification:** khởi động thử, health check, smoke test và kiểm tra SLI ở staging hoặc canary.

Pipeline nên dừng khi validation phát hiện lỗi nghiêm trọng. Không nên âm thầm thay giá trị sai bằng default hoặc bỏ qua cảnh báo không rõ mức độ. Nếu một kiểm tra được miễn, change record cần ghi lý do và người có thẩm quyền chấp nhận.

## 7. Phát hiện và xử lý configuration drift

**Configuration drift** là sự khác biệt giữa trạng thái cấu hình mong muốn trong source of truth và trạng thái thực tế đang chạy. Drift có thể xuất hiện do chỉnh tay trên production, pipeline cũ, controller không đồng bộ, thay đổi từ nhà cung cấp hoặc một quy trình khẩn cấp không được cập nhật trở lại repository.

Drift gây khó khăn khi điều tra và rollback: nhóm có thể nghĩ đang chạy version A trong khi một phần instance đã nhận giá trị B. Nó cũng có thể tạo khác biệt giữa các replica, khiến lỗi chỉ xuất hiện ở một nhóm request.

### Phát hiện drift

- So sánh desired state với live state theo chu kỳ hoặc sau mỗi deployment.
- Gắn version/config hash vào metadata, metric hoặc log khởi động để biết instance đang dùng cấu hình nào.
- Theo dõi thay đổi ngoài pipeline qua audit log của cloud, cluster và configuration store.
- Cảnh báo khi replica cùng một rollout chạy các version cấu hình không mong đợi.
- Đối chiếu định kỳ endpoint, quota, IAM policy, network policy và feature flag quan trọng.

### Xử lý drift

Khi phát hiện khác biệt, trước tiên xác định nguồn thay đổi và tác động. Không tự động ghi đè nếu chưa hiểu vì sao live state khác desired state, đặc biệt khi thay đổi khẩn cấp đang bảo vệ dịch vụ. Sau khi xác minh, nhóm có thể đưa thay đổi hợp lệ vào source of truth, hoặc khôi phục trạng thái mong muốn qua quy trình có kiểm soát. Ghi lại quyết định và bằng chứng để tránh drift lặp lại.

## 8. Quản lý secret, rotation và thu hồi

Secret có vòng đời riêng. Nó có thể được tạo, phân phối, sử dụng, xoay vòng, thu hồi và hết hạn. Việc thay đổi tham chiếu secret hoặc version cần được quản lý cùng cấu hình ứng dụng.

### Nguyên tắc bảo vệ

- Lưu secret trong secret manager/vault; không commit giá trị vào Git, image, manifest hoặc tài liệu.
- Cấp quyền theo workload identity và least privilege; tránh credential dùng chung giữa nhiều dịch vụ.
- Hạn chế quyền đọc và quyền quản trị secret; bật audit cho thao tác xem, tạo, đổi và xóa.
- Mã hóa khi lưu và truyền; bảo vệ key quản lý và quy trình break-glass.
- Không đưa secret vào log, trace, exception, telemetry label, shell history hoặc output pipeline.
- Dùng secret ngắn hạn hoặc credential tự động cấp phát khi nền tảng hỗ trợ.
- Có quy trình phát hiện lộ lọt, thu hồi và thay thế ngay khi cần.

### Rotation không đồng nghĩa với rollback

Khi xoay vòng credential, secret version cũ có thể bị thu hồi hoặc không còn hợp lệ. Nếu ứng dụng gặp lỗi sau rotation, việc trỏ về version cũ có thể không hoạt động hoặc làm mở lại credential đã bị lộ. Phương án an toàn thường là:

1. Tạo credential mới với quyền phù hợp.
2. Cập nhật secret manager và xác minh workload có thể đọc version mới.
3. Triển khai cấu hình tham chiếu credential mới theo cách có kiểm soát.
4. Xác minh kết nối và theo dõi lỗi xác thực.
5. Thu hồi credential cũ sau khi các consumer đã chuyển đổi và thời gian chuyển tiếp kết thúc.
6. Nếu lỗi, cấp một credential thay thế mới hoặc thực hiện quy trình khôi phục được phê duyệt; không mặc định bật lại credential đã thu hồi.

Với hệ thống hỗ trợ hai credential đồng thời, có thể dùng giai đoạn overlap để giảm gián đoạn. Cần ghi rõ thời gian overlap, consumer đã chuyển đổi và thời điểm thu hồi. Với certificate, cần kiểm tra chain, SAN, expiry, trust store và khả năng reload trước khi thu hồi certificate cũ.

## 9. Thiết kế rollback cho cấu hình

Rollback là đưa dịch vụ về một trạng thái đã biết là an toàn sau khi thay đổi gây tác động không mong muốn. Với cấu hình, trạng thái đó thường là version trước của config bundle hoặc tham số. Nhưng không phải mọi thay đổi đều có thể đảo ngược chỉ bằng cách checkout commit cũ.

### Điều kiện để rollback khả thi

- Biết chính xác version cấu hình trước và version đang chạy.
- Có artifact hoặc snapshot cấu hình bất biến để khôi phục.
- Ứng dụng đang chạy có thể hiểu cấu hình cũ.
- Cấu hình cũ vẫn tương thích với API, schema, database và dependency hiện tại.
- Secret reference cũ còn hợp lệ, hoặc có quy trình cấp credential thay thế.
- Có quyền và công cụ để áp dụng rollback khi pipeline chính hoặc control plane gặp lỗi.
- Có người chịu trách nhiệm, điều kiện kích hoạt và cách xác minh sau khôi phục.

### Rollback cấu hình và rollback ứng dụng

Ứng dụng và cấu hình cần được quản lý theo cặp tương thích. Nếu triển khai ứng dụng mới nhưng giữ cấu hình cũ, hoặc rollback ứng dụng nhưng cấu hình đã đổi schema, dịch vụ có thể không khởi động. Mỗi release nên ghi rõ phiên bản ứng dụng chấp nhận được và phiên bản cấu hình tương ứng.

Với cấu hình động được nạp không cần restart, cần biết thời điểm từng instance nhận version mới và cách đưa tất cả về cùng version. Với cấu hình chỉ đọc lúc khởi động, rollback có thể cần restart hoặc rollout lại instance. Cần thử cả hai trường hợp.

### Khi roll-forward phù hợp hơn rollback

Nếu thay đổi đã tạo ra trạng thái không thể đảo ngược, hoặc version cũ không còn tương thích, sửa lỗi bằng một thay đổi mới (roll-forward) có thể an toàn hơn. Ví dụ, credential cũ đã bị thu hồi, schema đã được mở rộng và có dữ liệu mới, hoặc một policy bảo mật cần được giữ lại. Quyết định roll-forward cần có bản ghi, phê duyệt theo mức rủi ro và phương án phục hồi dữ liệu nếu cần.

## 10. Những thay đổi cần chú ý đặc biệt

### Thay đổi endpoint hoặc DNS

Đổi hostname, IP, port, certificate hoặc routing có thể ảnh hưởng cache DNS, connection pool, firewall, service discovery và client. Rollback file cấu hình không đảm bảo DNS cache hoặc kết nối cũ biến mất ngay. Cần có thời gian chuyển tiếp, kiểm tra cả hai endpoint nếu phù hợp và xác nhận certificate.

### Thay đổi timeout, retry và pool

Tăng timeout có thể làm request chờ lâu và giữ connection; tăng retry có thể tạo tải khuếch đại; tăng pool có thể vượt giới hạn database hoặc NAT. Change record cần nêu tác động đến deadline, concurrency, downstream capacity và các metric theo dõi.

### Thay đổi feature flag

Feature flag có thể bật/tắt chức năng nhanh, nhưng vẫn cần owner, scope, expiry và audit. Flag không còn dùng cần được dọn để tránh nhánh logic lỗi thời. Với flag ảnh hưởng dữ liệu hoặc giao dịch, tắt flag có thể không hoàn tác những thay đổi đã xảy ra.

### Thay đổi schema và migration

Rollback cấu hình không tự hoàn tác migration database. Dùng chiến lược expand-and-contract khi cần tương thích nhiều phiên bản:

1. Mở rộng schema theo cách phiên bản cũ và mới đều hiểu được.
2. Triển khai ứng dụng đọc/ghi tương thích với cả cấu trúc cũ và mới.
3. Chuyển traffic và xác minh dữ liệu.
4. Chỉ loại bỏ trường hoặc cấu trúc cũ sau khi mọi consumer đã chuyển đổi và có kế hoạch khôi phục phù hợp.

Migration phá hủy dữ liệu cần backup, kiểm thử restore và kế hoạch riêng. Không coi việc chạy lại migration ngược là rollback mặc định.

## 11. Quy trình thay đổi và rollback

Quy trình tham khảo:

```mermaid
flowchart TD
    A[Đề xuất thay đổi cấu hình] --> B[Tạo change record và version]
    B --> C[Review diff, rủi ro và secret reference]
    C --> D[Validate schema, policy và compatibility]
    D --> E{Kiểm tra đạt?}
    E -->|Không| F[Sửa thay đổi hoặc từ chối]
    F --> B
    E -->|Có| G[Phê duyệt theo mức rủi ro]
    G --> H[Áp dụng staging/canary]
    H --> I[Quan sát SLI, log và alert]
    I --> J{Kết quả trong ngưỡng?}
    J -->|Có| K[Mở rộng rollout và ghi nhận version]
    J -->|Không| L[Dừng rollout và đánh giá]
    L --> M{Rollback an toàn?}
    M -->|Có| N[Khôi phục version đã biết]
    M -->|Không| O[Roll-forward hoặc quy trình phục hồi riêng]
    N --> P[Xác minh và ghi audit]
    O --> P
    K --> Q[Đóng change record]
    P --> Q
```

Các bước có thể được tự động hóa trong pipeline, GitOps controller hoặc configuration management system. Tuy nhiên, điều kiện dừng, quyền phê duyệt và cách xử lý rủi ro phải được định nghĩa trước.

### Điều kiện kích hoạt rollback

Đừng đợi đến khi toàn dịch vụ ngừng hoạt động. Có thể kích hoạt dừng rollout hoặc rollback khi:

- Error rate, latency hoặc availability vượt ngưỡng đã định trong cửa sổ quan sát.
- SLI/SLO hoặc error budget bị ảnh hưởng nhanh hơn mức chấp nhận.
- Số lỗi xác thực, timeout, connection reset hoặc queue lag tăng bất thường.
- Health check, smoke test hoặc kiểm tra nghiệp vụ không đạt.
- Một nhóm instance nhận cấu hình không đồng nhất hoặc config drift vượt ngưỡng.
- Có dấu hiệu lộ secret, quyền quá rộng hoặc vi phạm policy bảo mật.
- Dữ liệu, giao dịch hoặc hành vi nghiệp vụ không còn đúng.

Ngưỡng cần gắn với baseline và mức độ quan trọng của dịch vụ. Một cảnh báo đơn lẻ có thể yêu cầu tạm dừng rollout và điều tra; một vi phạm nghiêm trọng có thể yêu cầu rollback ngay theo runbook.

## 12. Thực hiện và xác minh rollback

Một rollback tốt có các bước rõ ràng:

1. **Dừng mở rộng:** tạm dừng rollout hoặc khóa thay đổi tiếp theo để giới hạn blast radius.
2. **Xác định trạng thái:** ghi lại version ứng dụng, config, secret reference, môi trường và instance đã nhận thay đổi.
3. **Đánh giá tương thích:** xác nhận version trước vẫn tương thích với schema, dependency và trạng thái dữ liệu hiện tại.
4. **Khôi phục:** áp dụng artifact/version đã biết, hoặc thực hiện roll-forward nếu rollback không an toàn.
5. **Đồng bộ instance:** bảo đảm các replica cùng nhận trạng thái mong muốn; restart/reload theo yêu cầu.
6. **Kiểm tra chức năng:** smoke test và giao dịch đại diện; xác minh kết nối phụ thuộc và quyền truy cập.
7. **Theo dõi:** so sánh error rate, latency, availability, queue lag, authentication failures và SLI liên quan với baseline.
8. **Ghi nhận:** lưu thời điểm, người thực hiện, version trước/sau, kết quả và mọi thao tác thủ công.
9. **Theo dõi sau sự cố:** tạo action item, cập nhật runbook và xác định điều kiện cho phép thử lại.

Rollback chỉ được coi là thành công khi dịch vụ đã trở về trạng thái hoạt động được và dữ liệu vẫn đúng. Việc pipeline báo “deploy previous version succeeded” mới chứng minh thao tác triển khai hoàn tất, chưa chứng minh nghiệp vụ đã phục hồi.

## 13. Ví dụ change record

Giả sử nhóm cần điều chỉnh timeout khi gọi Inventory Service từ 800 ms lên 1.200 ms để phù hợp với phân bố latency đã đo. Bản ghi minh họa:

| Trường | Giá trị minh họa |
|---|---|
| Change ID | CFG-2026-041 |
| Dịch vụ | Order API |
| Môi trường | Production, canary 10% traffic |
| Version trước | config bundle `order-api-prod-42` |
| Version mới | config bundle `order-api-prod-43` |
| Thay đổi | `inventory.readTimeout`: 800 ms → 1.200 ms |
| Mục đích | Giảm timeout giả với request inventory có tail latency cao |
| Rủi ro | Request giữ connection lâu hơn; tăng số request đang chờ khi downstream chậm |
| Kiểm tra | Schema validation, load test, kiểm tra deadline tổng thể và connection pool |
| Theo dõi | p95/p99, timeout rate, active connections, retry rate và Inventory SLI |
| Rollback | Khôi phục bundle `order-api-prod-42` nếu error rate hoặc saturation vượt ngưỡng đã định |
| Owner | Service owner và người trực được chỉ định trong hệ thống thay đổi |

Nếu canary cho thấy p99 tăng, active connection tiến gần giới hạn và error rate vượt ngưỡng, nhóm dừng rollout. Trước khi rollback, họ xác nhận config bundle cũ vẫn tương thích với version ứng dụng và endpoint hiện tại. Sau khi khôi phục, nhóm chạy smoke test, theo dõi SLI và ghi kết quả vào change record.

Các mã và giá trị trong ví dụ là giả định, không phải cấu hình production thực tế.

## 14. Sử dụng trong Operational Readiness Review

Trong ORR, nhóm cần chứng minh rằng cấu hình production có thể truy vết và thay đổi có kiểm soát. Những câu hỏi cần trả lời:

- Nguồn chuẩn của từng nhóm cấu hình là gì? Ai sở hữu và ai có quyền thay đổi?
- Cấu hình đang chạy có thể liên kết với commit, release hoặc config version nào không?
- Có phát hiện được thay đổi ngoài pipeline và config drift không?
- Các môi trường có được tách biệt; endpoint, account, namespace và secret reference có đúng đích không?
- Validation có kiểm tra schema, miền giá trị, policy, tương thích và required field không?
- Secret có được lưu trong secret manager, có least privilege, audit, rotation và thu hồi không?
- Change record có mục đích, phạm vi, diff, rủi ro, kiểm tra, approver và kết quả không?
- Rollback có thể thực hiện khi control plane hoặc pipeline chính gặp sự cố không?
- Cấu hình cũ có tương thích với version ứng dụng, schema và trạng thái dữ liệu hiện tại không?
- Ngưỡng dừng, điều kiện rollback, runbook và người có quyền quyết định đã rõ chưa?
- Kết quả rollback đã được thử và có bằng chứng về phục hồi SLI/luồng nghiệp vụ chưa?

Bằng chứng có thể gồm repository và commit, config version/hash, pull request, change record, audit log, pipeline validation, policy report, secret manager metadata, rotation record, drift report, rollout log, rollback drill và dashboard sau phục hồi. Không đưa giá trị secret vào bộ hồ sơ ORR; chỉ cung cấp định danh, version metadata và bằng chứng quyền truy cập phù hợp.

Nếu chưa từng thử rollback, không có version trước có thể tái tạo hoặc credential cũ đã bị thu hồi mà chưa có quy trình thay thế, nhóm cần ghi rõ khoảng trống. Đây có thể là blocker tùy mức độ quan trọng và tác động của thay đổi.

## 15. Những sai lầm thường gặp

- **Có file cấu hình trong Git nghĩa là production được kiểm soát:** live state có thể đã bị chỉnh tay và lệch khỏi repository.
- **Đưa secret vào cùng file để tiện versioning:** giá trị bí mật có thể lộ qua Git history, log, artifact hoặc quyền đọc repository.
- **Chỉ lưu giá trị mới mà không lưu version trước:** nhóm không biết trạng thái nào cần khôi phục.
- **Rollback chỉ là checkout commit cũ:** schema, dữ liệu, secret, feature flag hoặc dependency có thể đã thay đổi.
- **Khôi phục secret cũ luôn an toàn:** credential có thể hết hạn, bị thu hồi hoặc đã bị lộ.
- **Pipeline xanh nghĩa là thay đổi an toàn:** validation kỹ thuật không thay thế quan sát hành vi sau rollout.
- **Có feature flag nghĩa là có rollback đầy đủ:** tắt flag không đảo ngược dữ liệu hoặc giao dịch đã phát sinh.
- **Mọi thay đổi đều cần quy trình giống nhau:** mức kiểm soát nên dựa trên rủi ro và chính sách.
- **Sửa trực tiếp production không cần ghi nhận nếu là khẩn cấp:** thay đổi khẩn cấp vẫn cần audit và được đưa trở lại source of truth sau đó.
- **Rollback thành công khi deployment command trả về thành công:** cần kiểm tra chức năng, SLI, dữ liệu và các phụ thuộc.

## 16. Checklist cấu hình và rollback trước go-live

1. Mỗi cấu hình có source of truth, owner và version rõ ràng chưa?
2. Cấu hình production có tách biệt với staging/test và dùng default an toàn không?
3. Secret chỉ được tham chiếu từ secret manager; quyền đọc và audit đã được kiểm tra chưa?
4. Change record có mục đích, phạm vi, diff, rủi ro, validation, rollout và approver chưa?
5. Pipeline có kiểm tra schema, range, cross-field, environment, reference và policy không?
6. Có phát hiện config drift và thay đổi ngoài pipeline không?
7. Version trước có thể tái tạo và tương thích với ứng dụng, schema, dependency hiện tại không?
8. Rotation và thu hồi secret có quy trình overlap, xác minh và xử lý khi lỗi không?
9. Rollback/roll-forward có điều kiện kích hoạt, owner, quyền và runbook rõ ràng không?
10. Đã thử khôi phục cấu hình trong môi trường phù hợp và xác minh SLI/nghiệp vụ chưa?
11. Thay đổi khẩn cấp có audit và được đồng bộ lại source of truth không?
12. Bằng chứng có thể truy vết mà không tiết lộ secret không?

Ghi nhận thay đổi cấu hình và thiết kế rollback từ đầu giúp nhóm biết chính xác dịch vụ đang chạy trạng thái nào, ai chịu trách nhiệm và phải làm gì khi thay đổi gây tác động ngoài dự kiến. Khi version, audit, secret lifecycle, validation và phục hồi được kiểm chứng, ORR có cơ sở để đánh giá việc triển khai và bàn giao production an toàn.

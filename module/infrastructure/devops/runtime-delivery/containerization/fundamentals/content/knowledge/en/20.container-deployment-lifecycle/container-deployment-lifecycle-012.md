# Rollback image, cấu hình và giới hạn rollback khi dữ liệu đã thay đổi

Trong chương **Vòng đời triển khai và cập nhật ứng dụng an toàn**, rollback là cách đưa một workload về phiên bản đã biết là ổn định khi bản triển khai mới gây lỗi. Với ứng dụng container, thao tác này thường bao gồm khôi phục image, cấu hình và đôi khi cả trạng thái dữ liệu. Ba phần này có vòng đời và mức độ đảo ngược khác nhau. Đổi image về bản cũ có thể thực hiện nhanh, nhưng dữ liệu đã được phiên bản mới ghi vào database, volume, message queue hoặc hệ thống bên ngoài có thể khiến ứng dụng cũ không còn tương thích.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, image đóng gói runtime và artifact; cấu hình quyết định hành vi khi chạy; volume và các dịch vụ stateful giữ dữ liệu qua vòng đời container. Vì vậy, một kế hoạch rollback cần biết chính xác image digest, config revision, migration đã chạy, định dạng dữ liệu đã ghi và các side effect đã phát sinh. Khi dữ liệu đã thay đổi theo cách phiên bản cũ không đọc được, khôi phục image đơn thuần có thể làm hệ thống lỗi nặng hơn hoặc gây mất dữ liệu. Người vận hành phải chọn giữa rollback ứng dụng, roll-forward bằng bản sửa tương thích, hoặc phục hồi dữ liệu theo một kế hoạch riêng.

## 1. Rollback là gì và khôi phục những thành phần nào?

Rollback là quy trình đưa hệ thống về một trạng thái triển khai trước đó đã được xác định, thường nhằm phục hồi dịch vụ sau khi release mới gây ra lỗi. Với container, trạng thái triển khai không chỉ là image tag.

Một release thường bao gồm:

- Image artifact và digest.
- Cấu hình runtime, biến môi trường và config file.
- Secret reference hoặc secret version.
- Schema database và migration đã áp dụng.
- Dữ liệu trong volume hoặc object storage.
- Message đang chờ trong queue và định dạng event.
- Feature flag và trạng thái bật/tắt chức năng.
- Network, port, mount, resource limit và security option.
- Deployment manifest, Compose file hoặc cấu hình orchestrator.

Rollback có thể áp dụng cho từng phần hoặc toàn bộ release. Không nên mặc định tất cả thành phần đều có thể khôi phục cùng lúc bằng một lệnh.

### 1.1. Phân biệt rollback image, cấu hình và dữ liệu

| Phạm vi | Nội dung được khôi phục | Rủi ro chính |
|---|---|---|
| Image rollback | Binary, runtime và dependency trong image | Image cũ có thể không tương thích với schema hoặc dữ liệu mới |
| Config rollback | Biến môi trường, config file, feature flag, resource setting | Giá trị cũ có thể không phù hợp với image hoặc trạng thái hiện tại |
| Data rollback | Database, volume, object hoặc event state | Có thể mất các giao dịch đã ghi sau điểm backup/snapshot |
| Infrastructure rollback | Network, mount, resource limit, policy | Có thể ảnh hưởng workload khác hoặc làm lộ lại cấu hình yếu |
| Release rollback | Tổ hợp image, config và deployment manifest | Không tự động đảo ngược side effect ngoài phạm vi release |

Ví dụ, API version 2.0 thêm cột mới vào database và bắt đầu ghi dữ liệu vào cột đó. Sau đó phát hiện lỗi xử lý request và muốn quay lại API 1.9. Nếu API 1.9 chỉ đọc cột cũ và schema vẫn giữ cột cũ, rollback ứng dụng có thể an toàn. Nếu migration đã xóa hoặc đổi tên cột mà API 1.9 cần, image cũ sẽ không khởi động hoặc không xử lý được dữ liệu.

### 1.2. Rollback ứng dụng không đồng nghĩa rollback dữ liệu

Image và cấu hình thường được quản lý như artifact có phiên bản, nên có thể triển khai lại bản cũ. Dữ liệu là trạng thái tích lũy do người dùng và hệ thống tạo ra; việc quay dữ liệu về quá khứ có thể xóa giao dịch hợp lệ.

Một nguyên tắc quan trọng là tách hai quyết định:

1. Có thể chạy lại image/config cũ với schema và dữ liệu hiện tại hay không?
2. Có cần phục hồi dữ liệu về thời điểm trước sự cố hay không?

Nhiều sự cố chỉ cần rollback image hoặc cấu hình. Phục hồi database chỉ nên được xem xét khi dữ liệu đã bị hỏng, mất hoặc không thể sửa theo cách tiến về phía trước. Restore database về snapshot cũ có thể loại bỏ các giao dịch hợp lệ phát sinh sau snapshot.

## 2. Điều kiện cần trước khi rollback

Rollback chỉ an toàn khi biết trạng thái hiện tại và trạng thái mục tiêu. Trước khi thực hiện, cần xác nhận:

- Phiên bản đang chạy và phiên bản muốn quay lại.
- Image digest cũ còn tồn tại trong registry hoặc cache đáng tin cậy.
- Config revision cũ còn lưu và có thể truy xuất.
- Secret version cũ còn hợp lệ, chưa bị thu hồi hoặc hết hạn.
- Schema hiện tại có tương thích với binary cũ không.
- Dữ liệu mới đã được ghi theo định dạng nào.
- Có migration phá hủy dữ liệu hay không.
- Queue, event, cache và hệ thống bên ngoài đã nhận dữ liệu mới chưa.
- Có backup/snapshot và đã kiểm tra khả năng restore chưa.
- Có đủ dung lượng, thời gian và quyền để thực hiện phương án dự phòng.
- Có tiêu chí thành công, tiêu chí dừng và phương án rollback lần hai.

### 2.1. Xác định release mục tiêu

Không nên chỉ nói “quay về bản trước”. Ghi rõ:

~~~text
Release hiện tại:
- Application: catalog-api 2.8.1
- Image digest: sha256:<digest-current>
- Config revision: catalog-config-v42
- Database migration: 2026_12_add_display_name

Release mục tiêu:
- Application: catalog-api 2.7.4
- Image digest: sha256:<digest-previous>
- Config revision: catalog-config-v39
- Schema compatibility: đã xác minh với migration hiện tại
~~~

Các giá trị digest và revision trong ví dụ là placeholder. Trong sự cố thật, lấy từ registry, deployment record và hệ thống quản lý cấu hình; không tự tạo giá trị thay thế.

### 2.2. Xác định phạm vi ảnh hưởng

Một lỗi có thể chỉ nằm ở một endpoint, một replica, một region hoặc toàn bộ service. Trước khi rollback, xác định:

- Có thể dừng rollout và giữ các replica cũ đang khỏe không?
- Phiên bản mới đã nhận traffic bao nhiêu phần trăm?
- Có request hoặc job đang xử lý dở không?
- Có consumer đang đọc message theo schema mới không?
- Có batch job đã cập nhật dữ liệu hàng loạt không?
- Có client bên ngoài đã bắt đầu gửi payload mới không?

Nếu chỉ một phần nhỏ của workload bị ảnh hưởng, có thể ưu tiên dừng rollout hoặc chuyển traffic về replica cũ tương thích. Nhưng phải kiểm tra replica cũ có đọc được dữ liệu đã được phiên bản mới ghi hay không.

### 2.3. Bảo toàn bằng chứng và trạng thái hiện tại

Trước khi thay đổi:

- Ghi image digest, config revision và deployment timestamp.
- Lưu container ID, trạng thái, restart count, exit code và logs.
- Ghi migration history và trạng thái schema.
- Lưu metrics, event và error rate.
- Ghi nhận queue offset hoặc watermark nếu liên quan.
- Lưu snapshot/backup metadata và thời điểm tạo.
- Xác định các thay đổi đang chạy dở.

Không xóa container, volume hoặc image cũ trước khi thu thập bằng chứng cần thiết. Việc recreate container có thể làm mất một phần trạng thái runtime và bộ đếm theo instance.

## 3. Phân biệt rollback và roll-forward

Rollback đưa một hoặc nhiều thành phần về phiên bản trước. Roll-forward sửa lỗi bằng một phiên bản mới hơn, thường giữ nguyên dữ liệu đã phát sinh.

| Phương án | Khi phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Rollback image | Binary mới có lỗi và binary cũ tương thích với schema/dữ liệu hiện tại | Kiểm tra image digest và schema compatibility |
| Rollback config | Lỗi do giá trị cấu hình hoặc feature flag mới | Kiểm tra config cũ vẫn phù hợp với image hiện tại |
| Roll-forward | Schema/dữ liệu đã tiến tới trạng thái mà binary cũ không hỗ trợ | Cần bản sửa nhanh, tương thích với dữ liệu hiện tại |
| Data restore | Dữ liệu bị hỏng hoặc cần khôi phục về mốc trước đó | Có thể mất giao dịch sau mốc restore |
| Traffic switch | Bản cũ vẫn chạy và tương thích, cần phục hồi traffic nhanh | Phải giữ dữ liệu và side effect nhất quán giữa các pool |

### 3.1. Khi nào nên rollback image?

Rollback image phù hợp khi:

- Lỗi nằm trong binary hoặc dependency của release mới.
- Image trước đã được xác minh ổn định.
- Schema vẫn giữ các cột, index và contract mà binary cũ cần.
- Dữ liệu mới vẫn đọc được bởi phiên bản cũ.
- Event hoặc message mới vẫn tương thích với consumer cũ.
- Config mục tiêu có thể chạy cùng image cũ.

Nếu bất kỳ điều kiện tương thích nào chưa rõ, cần kiểm tra trong staging hoặc bản sao dữ liệu trước khi đưa image cũ trở lại production.

### 3.2. Khi nào nên roll-forward?

Roll-forward thường phù hợp hơn khi:

- Migration đã xóa hoặc đổi tên trường mà binary cũ cần.
- Dữ liệu mới chỉ được lưu theo định dạng mới.
- Message mới đã được publish và consumer cũ không đọc được.
- Có side effect không thể đảo ngược ở hệ thống bên ngoài.
- Bản mới đã ghi dữ liệu hợp lệ và việc restore sẽ làm mất giao dịch.
- Một bản sửa nhỏ có thể khắc phục lỗi mà không cần đảo trạng thái dữ liệu.

Roll-forward không có nghĩa phải tiếp tục dùng bản release lỗi. Có thể phát hành hotfix từ nhánh tương thích, khôi phục chức năng lỗi và giữ nguyên schema/dữ liệu hiện tại.

### 3.3. Khi nào cần restore dữ liệu?

Data restore chỉ nên dùng khi có lý do rõ ràng, ví dụ:

- Dữ liệu bị ghi sai hàng loạt.
- Migration làm mất hoặc biến đổi dữ liệu ngoài dự kiến.
- Có thao tác xóa không thể khôi phục bằng logic ứng dụng.
- Cần phục hồi tới thời điểm nhất quán trước khi corruption xảy ra.

Trước khi restore, xác định RPO (mức mất dữ liệu có thể chấp nhận) và RTO (thời gian phục hồi mục tiêu), thời điểm dữ liệu bắt đầu sai, nguồn backup, khả năng replay log và cách xử lý giao dịch phát sinh sau mốc phục hồi.

## 4. Khả năng tương thích giữa image cũ và dữ liệu mới

Khả năng rollback phụ thuộc vào hợp đồng dữ liệu giữa ứng dụng và các hệ thống stateful. Cần xem xét không chỉ schema database mà cả format file, event, cache và dữ liệu được chia sẻ qua volume.

### 4.1. Tương thích ngược và tương thích xuôi

- **Backward compatibility:** phiên bản mới có thể đọc dữ liệu hoặc schema do phiên bản cũ tạo ra.
- **Forward compatibility:** phiên bản cũ có thể tiếp tục đọc hoặc bỏ qua dữ liệu được tạo theo quy ước của phiên bản mới.
- **Schema compatibility:** cấu trúc và constraint dữ liệu cho phép các phiên bản ứng dụng cùng hoạt động trong phạm vi dự kiến.
- **Protocol compatibility:** hai phía giao tiếp hiểu được format request/response hoặc message của nhau.

Trong triển khai rolling, phiên bản cũ và mới có thể cùng tồn tại trong một khoảng thời gian. Vì vậy, thay đổi dữ liệu cần được thiết kế để hai phiên bản không phá vỡ nhau trong giai đoạn chuyển tiếp.

### 4.2. Thay đổi additive thường dễ rollback hơn

Các thay đổi mang tính bổ sung thường có khả năng tương thích tốt hơn:

- Thêm cột nullable.
- Thêm bảng mới chưa bắt buộc mọi phiên bản sử dụng.
- Thêm field optional vào API hoặc event.
- Thêm index không đổi semantics của truy vấn.
- Thêm config key có default an toàn.

Tuy nhiên, additive không tự động an toàn. Thêm cột NOT NULL không có default có thể làm insert của binary cũ thất bại. Thêm field mới vào event có thể khiến consumer cũ lỗi nếu parser không bỏ qua field chưa biết.

### 4.3. Thay đổi phá hủy cần hoãn

Các thao tác có thể phá vỡ tương thích:

- Drop column hoặc table.
- Rename column mà không giữ alias hoặc view tương thích.
- Đổi kiểu dữ liệu không thể chuyển đổi ngược.
- Siết constraint khiến dữ liệu cũ không còn hợp lệ.
- Thay đổi ý nghĩa đơn vị hoặc encoding.
- Xóa giá trị enum mà binary cũ vẫn sử dụng.
- Thay đổi format file trên volume.
- Thay đổi message schema mà consumer cũ không hiểu.

Nên hoãn các thao tác này tới khi rollback window đã đóng và không còn phiên bản cũ cần đọc dữ liệu cũ.

## 5. Mô hình expand-contract cho migration an toàn

Expand-contract là cách chia migration phá vỡ tương thích thành các bước nhỏ, để phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.

Ví dụ database có cột full_name. Phiên bản mới muốn dùng display_name.

### 5.1. Giai đoạn Expand

Thêm trường mới nhưng giữ trường cũ:

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

Ở giai đoạn này:

- Cột cũ vẫn tồn tại.
- Cột mới được thêm theo cách không làm insert cũ thất bại.
- Ứng dụng cũ tiếp tục đọc/ghi full_name.
- Ứng dụng mới có thể bắt đầu đọc fallback từ full_name.

Cần kiểm tra DDL có khóa bảng hoặc ảnh hưởng hiệu năng hay không theo database engine và kích thước bảng. Một câu lệnh additive vẫn có thể gây lock hoặc tăng tải.

### 5.2. Giai đoạn Dual-write hoặc đồng bộ dữ liệu

Ứng dụng mới có thể ghi cả hai cột trong một khoảng chuyển tiếp:

~~~sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS NULL;
~~~

Sau đó, ứng dụng ghi đồng bộ full_name và display_name trong cùng transaction nếu semantics cho phép. Cần xác định nguồn dữ liệu chuẩn, xử lý conflict và cách retry để tránh hai cột lệch nhau.

Dual-write có rủi ro nếu một thao tác thành công ở một nơi nhưng thất bại ở nơi khác, hoặc nếu có nhiều writer. Nếu database cho phép, dùng transaction; nếu đồng bộ qua event hoặc job, cần idempotency và theo dõi backlog.

### 5.3. Giai đoạn Switch reads

Khi dữ liệu đã được backfill và kiểm chứng, phiên bản mới chuyển sang đọc display_name. Vẫn giữ full_name để binary cũ có thể rollback trong thời gian cho phép.

Trong giai đoạn này, kiểm tra:

- Số hàng còn display_name NULL.
- Số bản ghi có giá trị hai cột khác nhau.
- Writer nào còn cập nhật full_name.
- Consumer/report nào vẫn đọc cột cũ.
- Query performance và index cần thiết.

### 5.4. Giai đoạn Contract

Chỉ sau khi mọi phiên bản cũ đã được loại bỏ, rollback window đã đóng và không còn consumer phụ thuộc, mới xem xét ngừng ghi rồi drop full_name.

~~~sql
ALTER TABLE customers
DROP COLUMN full_name;
~~~

Đây là bước phá hủy khả năng tương thích với binary cũ. Sau khi thực hiện, rollback về image cũ có thể không còn an toàn.

### 5.5. Sơ đồ chuyển đổi

~~~mermaid
flowchart TD
    A["Schema cũ: full_name"] --> B["Expand: thêm display_name"]
    B --> C["Backfill và dual-write"]
    C --> D["Switch reads sang display_name"]
    D --> E["Theo dõi, đóng rollback window"]
    E --> F["Contract: ngừng dùng và drop full_name"]
    D --> G["Có thể rollback app nếu vẫn giữ full_name"]
    F --> H["Rollback về binary cũ có thể không còn khả thi"]
~~~

Điểm quyết định không nằm ở việc release mới đã chạy bao lâu mà ở việc dữ liệu và schema đã vượt qua ranh giới tương thích hay chưa.

## 6. Phân loại migration theo khả năng đảo ngược

Không phải mọi migration đều có cùng mức rủi ro.

| Loại thay đổi | Ví dụ | Khả năng rollback |
|---|---|---|
| Additive, không bắt buộc | Thêm nullable column | Thường có thể rollback app mà giữ schema |
| Additive, có default/constraint | Thêm cột NOT NULL hoặc constraint mới | Cần kiểm tra insert/read của phiên bản cũ |
| Backfill | Sao chép dữ liệu sang cột mới | Có thể khó đảo nếu giá trị cũ đã bị ghi đè |
| Dual-write | Ghi hai representation | Cần xác định source of truth và xử lý sai lệch |
| Rename | Đổi tên cột hoặc file | Không an toàn nếu không duy trì alias/compatibility |
| Drop | Xóa cột, bảng hoặc field | Thường không thể rollback app nếu binary cũ cần dữ liệu đó |
| Transform | Đổi đơn vị, encoding hoặc semantics | Có thể mất thông tin khi chuyển ngược |
| External side effect | Gửi payment, email, webhook | Không thể “undo” chỉ bằng restore database |

Trước migration, ghi rõ loại thay đổi, dữ liệu bị ảnh hưởng, cách kiểm chứng và khả năng phục hồi. Migration có thể chạy thành công nhưng vẫn làm mất khả năng chạy phiên bản cũ.

## 7. Dữ liệu trên volume và định dạng file

Container thường ghi dữ liệu ra named volume hoặc bind mount. Image rollback không tự khôi phục nội dung volume.

Ví dụ:

~~~text
Image 2.0:
- đọc file index format v2
- ghi checkpoint format v2

Volume:
- /var/lib/app/index.db
- /var/lib/app/checkpoints/
~~~

Sau khi ứng dụng 2.0 nâng cấp file index lên format v2, ứng dụng 1.9 có thể chỉ hiểu format v1. Đổi image về 1.9 nhưng giữ volume hiện tại có thể khiến ứng dụng lỗi khi mở dữ liệu.

### 7.1. Ghi nhận data format version

Ứng dụng stateful nên có cách nhận diện phiên bản định dạng dữ liệu:

- Schema version trong database.
- Metadata version trong file.
- Manifest hoặc marker trong volume.
- Version của index, checkpoint hoặc WAL.
- Version của event schema trong message.
- Version của object metadata.

Khi startup, ứng dụng có thể kiểm tra version và từ chối chạy với thông báo rõ nếu dữ liệu không tương thích. Điều này tốt hơn việc âm thầm ghi đè hoặc làm hỏng file.

### 7.2. Không mount volume mới vào dữ liệu cũ mà chưa kiểm tra

Tạo volume mới không tự động làm dữ liệu cũ biến mất; nhưng chuyển ứng dụng sang volume mới có thể khiến nó khởi động với dữ liệu rỗng hoặc thiếu. Ngược lại, gắn volume đã được phiên bản mới nâng cấp vào image cũ có thể gây lỗi format.

Trước khi thay mount:

- Xác định volume source và destination.
- Ghi nhận filesystem và ownership.
- Xác định data format version.
- Kiểm tra ứng dụng cũ có đọc được dữ liệu không.
- Xác minh backup hoặc snapshot.
- Thử trên bản sao volume nếu cần.

### 7.3. Không sửa file dữ liệu trực tiếp để ép rollback

Không dùng hex editor, xóa marker hoặc đổi metadata version chỉ để khiến binary cũ khởi động. Nếu format đã thay đổi, cần migration ngược có hiểu biết về semantics, công cụ chính thức của ứng dụng hoặc phục hồi từ backup.

Một thay đổi version marker không biến dữ liệu format mới thành dữ liệu format cũ.

## 8. Message queue, event và dữ liệu bên ngoài

Database không phải nơi duy nhất giữ trạng thái. Ứng dụng có thể publish message, gửi webhook, ghi object storage, cập nhật search index hoặc gọi dịch vụ thanh toán.

### 8.1. Event schema đã được publish

Nếu phiên bản mới publish event có field hoặc semantics mới, consumer cũ có thể không xử lý được. Trước khi rollback producer hoặc consumer, xác định:

- Message mới đã nằm trong queue bao lâu?
- Consumer cũ có bỏ qua field chưa biết không?
- Có versioning hoặc schema registry không?
- Có thể chạy consumer tương thích cả hai schema không?
- Có cần route message mới sang consumer mới không?

Không xóa queue để làm sạch lỗi trừ khi có kế hoạch xử lý message và dữ liệu tương ứng.

### 8.2. Side effect không thể đảo ngược

Một giao dịch thanh toán, email đã gửi hoặc webhook đã nhận ở hệ thống ngoài không thể được thu hồi bằng cách restore database. Nếu rollback dữ liệu nội bộ mà không xử lý side effect, trạng thái giữa các hệ thống có thể lệch nhau.

Dùng idempotency key, transactional outbox, reconciliation và compensating action theo thiết kế nghiệp vụ. Compensating action là một thao tác nghiệp vụ mới để bù lại hành động trước, không phải xóa dấu vết lịch sử.

### 8.3. Cache và search index

Cache có thể chứa representation mới. Search index có thể đã được reindex theo schema mới. Trước rollback, xác định có thể xóa và rebuild cache/index từ nguồn chuẩn hay không.

Không xóa cache trong mọi tình huống. Cache invalidation có thể làm tăng tải lớn hoặc gây stampede. Lập kế hoạch warm-up và giới hạn tải sau khi khôi phục.

## 9. Backup, snapshot và point-in-time recovery

Backup là bản sao dữ liệu được lưu để phục hồi khi dữ liệu hiện tại bị mất hoặc hỏng. Snapshot là ảnh chụp trạng thái tại một thời điểm theo cơ chế của storage/database. Point-in-time recovery (PITR) dùng backup kết hợp log giao dịch hoặc log thay đổi để phục hồi tới một thời điểm xác định nếu nền tảng hỗ trợ.

### 9.1. Snapshot không luôn nhất quán ở cấp ứng dụng

Snapshot của block volume có thể chỉ bảo đảm trạng thái crash-consistent tùy hệ thống. Database đang ghi có thể cần WAL, transaction log hoặc quy trình quiesce để khôi phục nhất quán.

Cần phân biệt:

- **Crash-consistent:** tương tự trạng thái sau một lần mất điện; ứng dụng/database có thể phải recovery.
- **Application-consistent:** dữ liệu được chụp trong trạng thái ứng dụng phối hợp và nhất quán theo cơ chế được hỗ trợ.
- **Database-native backup:** backup theo cơ chế database, có metadata và quy trình restore riêng.

Không giả định snapshot volume tự động thay thế backup database.

### 9.2. Kiểm tra backup trước khi cần dùng

Một backup chỉ có giá trị vận hành khi có thể restore. Kiểm tra định kỳ:

- Backup hoàn tất và có checksum/metadata.
- Backup nằm ngoài failure domain phù hợp.
- Có retention và quyền truy cập được kiểm soát.
- Có key mã hóa cần thiết.
- Có tài liệu restore và phiên bản công cụ.
- Restore test trên môi trường riêng thành công.
- Thời gian restore phù hợp RTO.
- Dữ liệu phục hồi đáp ứng RPO.

Không coi thông báo “backup succeeded” là bằng chứng duy nhất rằng dữ liệu có thể phục hồi.

### 9.3. Chọn mốc PITR

Nếu corruption bắt đầu lúc 14:32, có thể cần phục hồi tới thời điểm ngay trước đó. Nhưng giao dịch hợp lệ sau mốc này sẽ không có trong database phục hồi.

Ghi:

- Thời điểm corruption bắt đầu.
- Thời điểm phát hiện.
- Thời điểm cuối cùng được xác nhận dữ liệu sạch.
- PITR target.
- Giao dịch sẽ mất.
- Cách replay hoặc đối soát giao dịch hợp lệ sau target.
- Quyết định nghiệp vụ về dữ liệu bị ảnh hưởng.

PITR không phải thao tác “quay image về bản cũ”; nó thay đổi trạng thái dữ liệu và có thể cần cutover database hoặc endpoint kết nối.

## 10. RPO, RTO và cửa sổ rollback

Hai chỉ số giúp đánh giá khả năng phục hồi:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường thể hiện bằng khoảng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ.

Ví dụ:

~~~text
RPO mục tiêu: 5 phút
RTO mục tiêu: 30 phút
Backup: full hàng ngày, transaction log mỗi phút
Restore test gần nhất: 22 phút
~~~

Các giá trị chỉ minh họa. RPO/RTO phải được xác định theo yêu cầu nghiệp vụ và năng lực thực tế của hệ thống.

### 10.1. Rollback window

Rollback window là khoảng thời gian mà release cũ vẫn có thể được khôi phục an toàn. Nó phụ thuộc:

- Thời điểm migration phá vỡ tương thích được thực hiện.
- Thời gian dual-write hoặc dual-read.
- Thời gian queue còn chứa event schema cũ/mới.
- Thời gian client cũ còn gửi payload cũ.
- Retention của backup và snapshot.
- Khả năng phục hồi image/config/secret cũ.
- Thời gian cần để xác nhận release mới ổn định.

Khi đã thực hiện contract migration, xóa trường cũ hoặc thay đổi format dữ liệu không thể đảo, rollback window có thể đóng dù release mới chỉ chạy trong thời gian ngắn.

### 10.2. Ghi rõ điều kiện đóng rollback window

Ví dụ:

- Tất cả replica cũ đã được loại bỏ.
- Không còn consumer hoặc client phụ thuộc schema cũ.
- Dữ liệu mới đã được backfill và xác minh.
- Release mới đã qua thời gian theo dõi.
- Backup trước contract migration đã được kiểm tra restore.
- Người chịu trách nhiệm xác nhận không còn nhu cầu rollback binary cũ.

Không đóng rollback window chỉ dựa trên việc deployment chuyển sang trạng thái healthy.

## 11. Quy trình rollback image và cấu hình

Khi schema/dữ liệu vẫn tương thích với phiên bản cũ, có thể rollback ứng dụng và cấu hình theo trình tự kiểm soát.

### 11.1. Dừng rollout

- Ngừng phát hành thêm replica của release mới.
- Giữ lại logs, events, metrics và deployment metadata.
- Xác định traffic đang đi tới phiên bản nào.
- Kiểm tra job hoặc migration có đang chạy không.
- Tránh để hai phiên bản ghi dữ liệu theo semantics không tương thích.

Nếu có canary hoặc blue-green, có thể chuyển traffic về pool cũ trước khi thay image trên toàn bộ workload, miễn là pool cũ đọc được trạng thái dữ liệu hiện tại.

### 11.2. Xác minh artifact cũ

Dùng image digest đã lưu:

~~~text
registry.example.com/catalog/api@sha256:<previous-digest>
~~~

Digest giúp chọn đúng nội dung image đã phát hành. Nếu chỉ dùng tag như previous hoặc stable, phải xác minh tag vẫn trỏ tới artifact mong muốn.

Không rebuild source cũ rồi gọi đó là cùng image cũ nếu mục tiêu là tái lập artifact đã phát hành. Rebuild có thể tạo image khác do base image, dependency hoặc build environment đã thay đổi.

### 11.3. Khôi phục config revision tương thích

Khôi phục config file, environment reference và feature flag tương ứng với image mục tiêu. Kiểm tra:

- Config key có còn được image cũ hỗ trợ?
- Giá trị cũ có trỏ tới endpoint hoặc secret đã thay đổi không?
- Secret version cũ còn hợp lệ?
- Config mount path và quyền file có đúng không?
- Resource limit có phù hợp với phiên bản cũ?
- Feature flag có tạo side effect dữ liệu mới không?

Không tự động khôi phục toàn bộ secret cũ nếu secret đã bị rotate vì lý do bảo mật. Trong trường hợp đó, cần bảo đảm image cũ có thể dùng secret version hiện tại hoặc phát hành bản tương thích.

### 11.4. Triển khai và xác minh

Sau khi triển khai image/config cũ:

- Xác nhận đúng digest và config revision.
- Kiểm tra trạng thái container.
- Kiểm tra health và readiness.
- Chạy smoke test.
- Kiểm tra log startup và error rate.
- Theo dõi latency, throughput và resource metrics.
- Xác nhận database read/write vẫn tương thích.
- Kiểm tra queue consumer/producer.
- Xác nhận không có restart loop hoặc data corruption mới.

Rollback chưa hoàn tất chỉ vì container ở trạng thái Running. Cần xác nhận chức năng nghiệp vụ và dữ liệu.

## 12. Ví dụ rollback với Docker Compose

Có thể tách file Compose nền và file override theo release để giữ cấu hình cũ có thể truy xuất.

File compose.yml:

~~~yaml
services:
  api:
    restart: unless-stopped
    ports:
      - "8080:8080"
    volumes:
      - app-data:/var/lib/app

volumes:
  app-data:
~~~

File compose.release-42.yml:

~~~yaml
services:
  api:
    image: registry.example.com/catalog/api@sha256:<digest-release-42>
    environment:
      APP_CONFIG_REVISION: "catalog-config-v42"
    volumes:
      - ./config/release-42.yml:/etc/catalog/config.yml:ro
~~~

File compose.release-41.yml:

~~~yaml
services:
  api:
    image: registry.example.com/catalog/api@sha256:<digest-release-41>
    environment:
      APP_CONFIG_REVISION: "catalog-config-v41"
    volumes:
      - ./config/release-41.yml:/etc/catalog/config.yml:ro
~~~

Triển khai release 42:

~~~bash
docker compose -f compose.yml -f compose.release-42.yml up -d api
~~~

Nếu xác minh rằng schema và dữ liệu vẫn tương thích với release 41, rollback:

~~~bash
docker compose -f compose.yml -f compose.release-41.yml up -d api
~~~

Kiểm tra:

~~~bash
docker compose ps
docker compose logs --tail 200 api
docker inspect --format 'Image={{.Image}} Status={{.State.Status}} Exit={{.State.ExitCode}}' <container-id>
~~~

Trong triển khai thực tế, file release cần được quản lý trong version control hoặc artifact store có kiểm soát. Không chỉnh sửa file release cũ tại chỗ rồi mất khả năng truy xuất nội dung trước đó.

Ví dụ trên chỉ rollback service API. Nó không khôi phục database volume và không tự đảo migration. Trước khi chạy phải xác minh schema hiện tại tương thích với release 41.

## 13. Ví dụ rollback trong Kubernetes

Với Kubernetes Deployment, có thể xem rollout history:

~~~bash
kubectl rollout history deployment/catalog-api
~~~

Rollback về revision trước:

~~~bash
kubectl rollout undo deployment/catalog-api
~~~

Hoặc chọn revision cụ thể:

~~~bash
kubectl rollout undo deployment/catalog-api --to-revision=12
~~~

Theo dõi:

~~~bash
kubectl rollout status deployment/catalog-api
kubectl get pods -l app=catalog-api
kubectl describe deployment catalog-api
~~~

Cần lưu ý:

- Rollout undo khôi phục Pod template của Deployment theo revision được chọn.
- Nó không tự khôi phục database schema hoặc volume data.
- ConfigMap/Secret được tham chiếu có thể đã thay đổi hoặc bị xóa.
- Image tag mutable có thể trỏ tới nội dung khác; dùng digest giúp xác định artifact.
- PVC và dữ liệu stateful có vòng đời riêng.
- Job migration có thể đã hoàn tất và không tự chạy ngược khi Deployment rollback.

Với StatefulSet, database hoặc workload có persistent storage, cần quy trình riêng để bảo vệ dữ liệu và thứ tự khởi động. Không dùng rollout undo như một cơ chế restore dữ liệu.

## 14. Rollback khi dữ liệu đã thay đổi

Đây là tình huống cần đánh giá cẩn thận nhất. Giả sử release mới đã ghi dữ liệu theo schema mới hoặc thực hiện side effect bên ngoài. Chọn sai phương án có thể khiến hệ thống mất giao dịch hoặc tạo trạng thái không nhất quán.

### 14.1. Phân loại mức độ thay đổi dữ liệu

| Tình trạng dữ liệu | Hướng xử lý có thể cân nhắc |
|---|---|
| Chỉ thêm cột nullable, chưa ghi dữ liệu mới | Có thể rollback image nếu schema cũ vẫn hoạt động |
| Đã dual-write hai cột và dữ liệu nhất quán | Có thể rollback app nếu binary cũ đọc cột cũ |
| Đã backfill nhưng vẫn giữ cột cũ | Thường có thể rollback app sau khi kiểm chứng |
| Đã ngừng ghi cột cũ nhưng chưa drop | Cần đồng bộ ngược hoặc bật lại dual-write trước rollback |
| Đã drop cột cũ | Binary cũ có thể không chạy; ưu tiên roll-forward hoặc phục hồi schema/data có kế hoạch |
| Đã đổi format file volume | Chỉ rollback nếu ứng dụng cũ hỗ trợ format mới hoặc có converter ngược |
| Đã publish event schema mới | Kiểm tra consumer cũ, replay và compatibility |
| Đã thực hiện side effect ngoài hệ thống | Dùng reconciliation/compensating action; image rollback không đảo side effect |

### 14.2. Không tự động restore database cùng lúc rollback image

Nếu API release mới có bug nhưng database vẫn nhất quán, restore database về snapshot cũ có thể gây mất dữ liệu hợp lệ. Ưu tiên giữ database và khôi phục ứng dụng tương thích nếu có thể.

Chỉ restore khi đã xác định dữ liệu hiện tại bị hỏng hoặc cần quay về một mốc nhất quán. Khi đó, phải lập kế hoạch xử lý giao dịch sau mốc restore.

### 14.3. Roll-forward khi schema đã contract

Nếu schema đã drop cột cũ, một bản hotfix mới tương thích với schema hiện tại thường an toàn hơn cố chạy binary cũ.

Ví dụ:

- Giữ schema mới.
- Phát hành image 2.0.1 sửa lỗi startup.
- Duy trì config revision tương thích.
- Kiểm tra migration không chạy lại ngoài ý muốn.
- Xác minh dữ liệu và side effect.

Không chạy migration ngược chỉ để khớp với image cũ nếu chưa biết migration có mất dữ liệu hay không.

## 15. Restore dữ liệu: quy trình và giới hạn

Nếu quyết định phục hồi dữ liệu, cần quy trình riêng và người chịu trách nhiệm về dữ liệu.

### 15.1. Xác định nguồn phục hồi

Có thể là:

- Database-native backup.
- Snapshot volume.
- Snapshot storage.
- PITR từ transaction log.
- Bản sao dữ liệu đã replicate.
- Backup object storage.
- Event log hoặc message log có thể replay.

Mỗi nguồn có consistency, retention và thời gian restore khác nhau. Xác định đúng nguồn phù hợp với loại dữ liệu và mốc cần khôi phục.

### 15.2. Restore vào môi trường riêng trước

Khi có thể:

1. Tạo database hoặc volume phục hồi riêng.
2. Restore bản backup/snapshot vào đó.
3. Chạy recovery theo hướng dẫn của database.
4. Kiểm tra schema và integrity.
5. So sánh số bản ghi, checksum hoặc invariant nghiệp vụ.
6. Chạy smoke test với image/config mục tiêu.
7. Xác định giao dịch nào bị thiếu sau mốc restore.
8. Lập kế hoạch replay/đối soát.
9. Chỉ cutover sau khi có quyết định và tiêu chí rõ.

Không restore đè lên dữ liệu production khi chưa xác minh nguồn backup và phạm vi mất dữ liệu.

### 15.3. Snapshot có thể không nhất quán giữa nhiều volume

Một ứng dụng có thể lưu database data và transaction log trên các volume khác nhau. Snapshot từng volume ở thời điểm khác nhau có thể tạo ra tập dữ liệu không đồng nhất.

Dùng cơ chế snapshot group nhất quán hoặc backup native của ứng dụng/database. Nếu phải snapshot nhiều volume, phối hợp quiesce/freeze theo công cụ được hỗ trợ và ghi rõ giới hạn.

### 15.4. Tính toán dữ liệu phát sinh sau mốc phục hồi

Ví dụ snapshot được tạo lúc 14:00, corruption xảy ra lúc 14:30, phát hiện lúc 15:00. Restore về 14:00 có thể mất mọi giao dịch hợp lệ từ 14:00 tới 15:00.

Cần xác định:

- Giao dịch nào có thể replay từ event log hoặc nguồn khác?
- Giao dịch nào cần đối soát với hệ thống thanh toán?
- Có duplicate nếu replay không idempotent không?
- Người dùng cần được thông báo hoặc hỗ trợ ra sao?
- Ai phê duyệt chấp nhận phần dữ liệu không thể phục hồi?

Không hứa “không mất dữ liệu” nếu chưa có bằng chứng về backup, log và khả năng replay.

## 16. Secret và cấu hình có thể không rollback cùng image

Cấu hình và secret thường có vòng đời độc lập với image.

Ví dụ image cũ vẫn cần biến DB_HOST, nhưng config mới đổi endpoint, credential hoặc certificate. Rollback image mà giữ config mới có thể làm kết nối thất bại. Khôi phục config cũ có thể nguy hiểm nếu credential đã bị rotate hoặc thu hồi.

Trước rollback, xác định:

- Config revision mà image cũ từng chạy ổn định.
- Secret reference/version.
- Secret còn hiệu lực hay đã revoke.
- Certificate và trust chain.
- Endpoint, DNS name và network alias.
- Feature flag và default value.
- Config format và parser compatibility.

### 16.1. Secret rotation

Nếu secret bị rotate vì nghi ngờ lộ lọt, không khôi phục secret cũ chỉ để rollback thuận tiện. Hãy bảo đảm image cũ tương thích với secret mới hoặc phát hành bản sửa tương thích.

Ghi version/reference, không ghi secret value vào ticket hoặc log.

### 16.2. Config schema

Một config revision mới có thể thêm key, đổi tên hoặc đổi semantics. Image cũ có thể từ chối key không biết hoặc đọc sai đơn vị.

Giữ config version hóa, kiểm thử với từng image mục tiêu và tránh thay đổi semantics của key hiện có trong cùng release nếu còn cần rollback.

### 16.3. Feature flag

Feature flag có thể tắt một chức năng mới mà không đổi image. Đây có thể là biện pháp giảm thiểu nhanh nếu code vẫn tương thích với dữ liệu hiện tại.

Tuy nhiên, tắt flag không tự đảo dữ liệu đã ghi, message đã publish hoặc side effect đã thực hiện. Cần xác định flag chỉ điều khiển hành vi mới hay có tác động tới migration và format dữ liệu.

## 17. Chiến lược deployment giúp rollback dễ hơn

Rollback an toàn được chuẩn bị từ trước release. Một số chiến lược giúp giữ phiên bản cũ hoạt động trong thời gian xác minh.

### 17.1. Rolling update

Rolling update thay thế instance theo từng đợt. Cần bảo đảm phiên bản cũ và mới có thể cùng đọc/ghi dữ liệu trong thời gian chuyển tiếp.

Nếu phiên bản mới ghi schema không tương thích ngay khi instance đầu tiên chạy, các replica cũ còn lại có thể lỗi. Do đó, migration expand thường được thực hiện trước khi rollout binary phụ thuộc vào schema mới.

### 17.2. Blue-green deployment

Blue-green duy trì hai môi trường/pool:

- Blue: phiên bản đang phục vụ.
- Green: phiên bản mới được chuẩn bị và kiểm thử.
- Traffic được chuyển sang green khi đạt tiêu chí.
- Có thể chuyển traffic về blue nếu blue vẫn tương thích với dữ liệu và side effect hiện tại.

Blue-green giảm thời gian chuyển traffic nhưng không tự giải quyết database compatibility. Hai pool thường dùng chung database, nên schema migration vẫn phải tương thích.

### 17.3. Canary deployment

Canary chỉ chuyển một phần traffic sang phiên bản mới. Theo dõi error rate, latency, resource usage và business metric trước khi tăng tỷ lệ.

Nếu canary lỗi, dừng rollout và chuyển traffic về phiên bản cũ. Nhưng nếu canary đã ghi dữ liệu mới, phải kiểm tra dữ liệu đó có ảnh hưởng đến phiên bản cũ hay không.

### 17.4. Giữ artifact và manifest cũ

Mỗi release nên lưu:

- Image digest.
- Compose/Kubernetes manifest đã render.
- Config revision.
- Secret reference/version.
- Migration identifier và kết quả.
- SBOM/provenance nếu quy trình yêu cầu.
- Smoke test và release metadata.

Không xóa image cũ ngay sau deploy. Giữ retention đủ để đáp ứng rollback window, security policy và dung lượng registry.

## 18. Quy trình ra quyết định rollback

Có thể dùng cây quyết định sau:

~~~mermaid
flowchart TD
    A["Release mới gây sự cố"] --> B["Dừng rollout và lưu bằng chứng"]
    B --> C["Image/config cũ còn xác định được?"]
    C -->|Không| X["Khôi phục artifact/config từ nguồn lưu trữ"]
    C -->|Có| D["Schema và dữ liệu hiện tại tương thích với bản cũ?"]
    D -->|Có| E["Rollback image/config có kiểm soát"]
    D -->|Không| F["Có thể giữ schema và sửa bằng roll-forward?"]
    F -->|Có| G["Phát hành hotfix tương thích dữ liệu hiện tại"]
    F -->|Không| H["Đánh giá restore/PITR và mất dữ liệu"]
    H --> I["Restore test, replay và phê duyệt cutover"]
    E --> J["Smoke test, metrics và xác minh nghiệp vụ"]
    G --> J
    I --> J
    J --> K["Ghi kết quả và đóng/mở lại rollback window"]
~~~

Cây quyết định là hướng dẫn điều tra. Quyết định restore dữ liệu hoặc cutover cần dựa trên đặc tính database, yêu cầu nghiệp vụ và quy trình phê duyệt của tổ chức.

### 18.1. Dừng rollout trước

Khi phát hiện lỗi, ưu tiên ngăn lỗi lan rộng:

- Pause rollout hoặc ngừng deploy tiếp.
- Hạn chế traffic tới phiên bản lỗi nếu có thể.
- Giữ các instance khỏe.
- Không chạy migration tiếp theo.
- Lưu logs, metrics, image/config identity và timeline.

### 18.2. Kiểm tra tương thích dữ liệu

Đặt câu hỏi cụ thể:

- Image cũ có đọc được schema hiện tại không?
- Có cột hoặc index cũ đã bị drop không?
- Data format trên volume có được nâng cấp không?
- Event mới có nằm trong queue không?
- Side effect đã được thực hiện ở hệ thống ngoài chưa?
- Config và secret hiện tại có tương thích không?

Nếu chưa trả lời được, không thực hiện rollback mù quáng. Tạo bản sao hoặc môi trường thử nghiệm để kiểm tra.

### 18.3. Chọn phương án và đặt tiêu chí dừng

Ghi phương án được chọn, người chịu trách nhiệm, điều kiện dừng và cách phục hồi nếu phương án thất bại. Ví dụ, nếu image cũ bắt đầu lỗi khi đọc schema mới, dừng rollout rollback và chuyển sang hotfix tương thích thay vì tiếp tục mở rộng sự cố.

## 19. Kế hoạch rollback phải có trước release

Một release an toàn cần ghi rõ rollback plan trước khi triển khai.

Mẫu ngắn:

~~~text
Release:
- Service:
- Image digest:
- Config revision:
- Migration ID:
- Deployment strategy:

Rollback target:
- Previous image digest:
- Previous config revision:
- Compatible schema/data range:
- Secret reference/version:
- Required runtime settings:

Data assessment:
- Migration additive or destructive:
- Data format changed:
- New records written:
- Queue/event schema changed:
- External side effects:
- Backup/snapshot reference:
- Restore test result:

Rollback procedure:
1. Pause rollout.
2. Preserve evidence.
3. Verify schema/data compatibility.
4. Restore image/config or choose roll-forward.
5. Validate health and business operations.
6. Monitor and record outcome.

Stop conditions:
- Old binary cannot read current schema.
- Restore source is not verified.
- Data loss exceeds accepted RPO.
- Required secret/config is unavailable.

Owners:
- Application:
- Database:
- Platform:
- Incident/change approver:
~~~

### 19.1. Diễn tập rollback

Đừng đợi production có sự cố mới kiểm tra rollback. Diễn tập trong staging:

- Deploy release N.
- Chạy migration theo kế hoạch.
- Tạo dữ liệu đại diện.
- Thực hiện rollback image/config.
- Xác minh dữ liệu còn nguyên và ứng dụng cũ hoạt động.
- Thử tình huống migration contract để xác nhận rollback bị chặn đúng cách.
- Đo thời gian thao tác và kiểm tra RTO.
- Ghi các bước thiếu, quyền thiếu và dependency bị bỏ sót.

Diễn tập cần dùng dữ liệu giả lập hoặc bản sao đã khử định danh. Không thực hiện migration phá hủy trên production chỉ để kiểm tra khả năng rollback.

## 20. Những sai lầm thường gặp

**Chỉ đổi image tag về bản cũ.** Image cũ có thể không tương thích với schema, event hoặc file format mới. Kiểm tra dữ liệu trước khi chạy.

**Dùng latest làm rollback target.** Tag có thể đã được cập nhật. Ghi và dùng digest của artifact cụ thể.

**Rollback image nhưng giữ config mới mà không kiểm tra.** Config key, secret, endpoint hoặc semantics có thể không tương thích. Khôi phục config revision phù hợp và xác minh secret còn hợp lệ.

**Restore database để sửa mọi lỗi release.** Có thể làm mất giao dịch hợp lệ. Chỉ restore khi dữ liệu cần phục hồi và đã tính RPO/PITR.

**Chạy migration down một cách tự động.** Migration ngược có thể không đảo được dữ liệu hoặc có thể xóa dữ liệu mới. Phân tích tác động và thử trên bản sao.

**Drop cột ngay sau khi deploy.** Điều này đóng rollback window và có thể làm binary cũ không chạy được. Hoãn contract tới khi không còn consumer cũ.

**Cho rằng snapshot volume luôn nhất quán.** Database có thể cần backup native, WAL hoặc quiesce. Thử restore và kiểm tra integrity.

**Bỏ qua queue và side effect bên ngoài.** Message đã publish hoặc payment đã thực hiện không biến mất khi database được restore. Cần reconciliation hoặc compensating action.

**Không kiểm tra dữ liệu sau rollback.** Container Running không chứng minh dữ liệu đúng. Kiểm tra invariant và luồng nghiệp vụ.

**Không lưu image/config revision trước deploy.** Không biết chính xác trạng thái cần khôi phục. Lưu manifest và metadata bất biến.

**Không diễn tập rollback.** Quy trình có thể thiếu quyền, artifact hoặc thời gian. Kiểm thử trong staging và cập nhật runbook.

## 21. Bài thực hành: rollback image trong khi giữ nguyên dữ liệu

Bài lab mô phỏng hai phiên bản API tương thích với cùng schema để minh họa rollback image mà không restore database. Có thể dùng một service thử nghiệm đơn giản và một volume riêng.

### 21.1. Chuẩn bị hai image version

Giả sử có hai image:

~~~text
registry.example.com/lab/catalog-api:1.0
registry.example.com/lab/catalog-api:1.1
~~~

Trong môi trường thật, lấy digest của từng image và ghi lại. Không dùng tag thay đổi để làm bằng chứng về artifact.

### 21.2. Chuẩn bị dữ liệu bền vững

Tạo volume lab:

~~~bash
docker volume create catalog-lab-data
~~~

Khởi chạy service với volume:

~~~bash
docker run -d \
  --name catalog-lab \
  -v catalog-lab-data:/var/lib/catalog \
  registry.example.com/lab/catalog-api:1.0
~~~

Ghi một bản ghi kiểm thử theo API hoặc công cụ của ứng dụng. Xác nhận dữ liệu nằm trong volume và còn sau khi container bị recreate.

### 21.3. Triển khai image mới

Sau khi kiểm tra release 1.1 tương thích schema và data format, recreate container bằng image 1.1 nhưng giữ volume.

~~~bash
docker rm -f catalog-lab

docker run -d \
  --name catalog-lab \
  -v catalog-lab-data:/var/lib/catalog \
  registry.example.com/lab/catalog-api:1.1
~~~

Trong production, dùng deployment manifest có version control thay vì chạy thủ công. Lệnh trên chỉ minh họa việc thay image trong lab.

### 21.4. Kiểm tra và rollback image

Nếu release 1.1 có lỗi nhưng chưa thay đổi format dữ liệu, quay lại 1.0 và giữ volume:

~~~bash
docker rm -f catalog-lab

docker run -d \
  --name catalog-lab \
  -v catalog-lab-data:/var/lib/catalog \
  registry.example.com/lab/catalog-api:1.0
~~~

Xác minh bản ghi kiểm thử vẫn đọc được và ứng dụng cũ hoạt động. Nếu image 1.1 đã nâng cấp data format, không thực hiện bước này cho đến khi kiểm tra tương thích hoặc có kế hoạch chuyển đổi ngược.

### 21.5. Dọn lab

~~~bash
docker rm -f catalog-lab
docker volume rm catalog-lab-data
~~~

Chỉ xóa volume lab sau khi xác nhận không còn dữ liệu cần giữ. Không dùng tên volume production trong bài thực hành.

## 22. Checklist rollback image, cấu hình và dữ liệu

- [ ] Đã xác định release hiện tại và release mục tiêu.
- [ ] Đã ghi image digest, platform và source revision.
- [ ] Đã lưu config revision và secret reference/version.
- [ ] Đã dừng rollout và lưu logs, events, metrics.
- [ ] Đã xác định migration đã chạy và trạng thái schema.
- [ ] Đã kiểm tra image cũ có đọc được schema hiện tại.
- [ ] Đã kiểm tra volume data format và metadata version.
- [ ] Đã kiểm tra message queue, event schema và consumer compatibility.
- [ ] Đã xác định side effect ở hệ thống bên ngoài.
- [ ] Đã phân biệt rollback app/config với data restore.
- [ ] Đã xác định RPO, RTO và rollback window.
- [ ] Backup/snapshot có nguồn, thời điểm và kết quả restore test.
- [ ] Đã tính dữ liệu hợp lệ có thể mất nếu PITR/restore.
- [ ] Đã chọn rollback hay roll-forward với lý do có bằng chứng.
- [ ] Đã có tiêu chí thành công, điều kiện dừng và rollback lần hai.
- [ ] Đã xác minh health, logs, metrics và chức năng nghiệp vụ sau thao tác.
- [ ] Đã kiểm tra dữ liệu và invariant sau phục hồi.
- [ ] Đã ghi kết quả, người chịu trách nhiệm và thời điểm đóng rollback window.

## 23. Kết luận

Rollback image và cấu hình thường có thể thực hiện bằng cách triển khai lại artifact và revision đã lưu, nhưng dữ liệu có vòng đời riêng. Khi release mới đã thay đổi schema, format file, event hoặc trạng thái hệ thống ngoài, binary cũ có thể không còn tương thích. Vì vậy, cần xác định image digest, config revision, migration history và dữ liệu đã được ghi trước khi quyết định rollback.

Thiết kế migration theo expand-contract, duy trì tương thích trong rollback window, giữ artifact bất biến và diễn tập quy trình trong staging giúp giảm rủi ro. Nếu dữ liệu đã vượt qua ranh giới tương thích, roll-forward bằng bản sửa phù hợp thường an toàn hơn việc ép chạy binary cũ. Chỉ restore dữ liệu khi có nhu cầu rõ ràng, đã xác minh backup và đã tính RPO, RTO cùng các giao dịch có thể mất. Một rollback hoàn tất khi cả ứng dụng, cấu hình và dữ liệu đều được xác minh ở trạng thái nhất quán, không chỉ khi container khởi động thành công.

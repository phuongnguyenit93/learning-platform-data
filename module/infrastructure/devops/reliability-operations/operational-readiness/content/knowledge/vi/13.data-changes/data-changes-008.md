# Phân biệt quay lui ứng dụng với đảo ngược thay đổi dữ liệu

Khi một bản phát hành gây lỗi, nhóm vận hành thường muốn quay lại phiên bản ứng dụng trước đó. Thao tác này có thể khôi phục code và cấu hình chạy, nhưng không tự đưa dữ liệu đã thay đổi trở về trạng thái cũ. Một phiên bản mới có thể đã ghi thêm cột, đổi định dạng, chuyển trạng thái nghiệp vụ, phát sự kiện, gửi thanh toán hoặc xóa dữ liệu. Nếu chỉ rollback ứng dụng, phiên bản cũ có thể không đọc được dữ liệu mới hoặc tiếp tục tạo ra sai lệch.

Vì vậy, kế hoạch phát hành phải phân biệt rõ **application rollback** và **data rollback/data compensation**. Quay lui ứng dụng thay đổi phiên bản phần mềm đang chạy. Đảo ngược thay đổi dữ liệu cố gắng khôi phục hoặc bù trừ trạng thái dữ liệu đã bị tác động. Hai việc có thể cần phối hợp nhưng có điều kiện, rủi ro và cách kiểm chứng khác nhau.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh rằng mỗi thay đổi có phương án xử lý khi phát hiện lỗi: có thể rollback code mà vẫn tương thích dữ liệu hay không; dữ liệu nào đã được ghi hoặc biến đổi; thao tác nào có thể đảo ngược; thao tác nào cần forward fix, compensation hoặc restore; và ai có quyền quyết định. Bản kế hoạch cần bảo vệ tính toàn vẹn nghiệp vụ, tránh ghi kép, mất giao dịch hoặc tạo tác động bên ngoài không thể thu hồi.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, bài học này kết nối quản lý thay đổi dữ liệu với triển khai, phục hồi, quyền sở hữu, runbook và quyết định readiness. Mục tiêu là để nhóm không nhầm việc đưa ứng dụng về phiên bản cũ với việc đưa dữ liệu về trạng thái cũ.

## 1. Hai loại rollback giải quyết hai vấn đề khác nhau

### Quay lui ứng dụng (application rollback)

Application rollback là chuyển dịch vụ từ phiên bản ứng dụng hiện tại về một phiên bản đã chạy trước đó. Thao tác có thể bao gồm:

- Triển khai lại image hoặc package đã biết là tốt.
- Chuyển traffic từ phiên bản mới về phiên bản cũ.
- Khôi phục cấu hình runtime hoặc feature flag.
- Hủy một phần rollout canary hoặc blue/green.
- Khởi động lại workload bằng artifact cũ.

Rollback ứng dụng thường nhằm phục hồi hành vi phần mềm khi code, dependency hoặc cấu hình mới gây lỗi. Nó không tự động hoàn tác database migration, dữ liệu đã ghi, message đã phát, email đã gửi, giao dịch thanh toán hoặc thao tác với hệ thống bên ngoài.

### Đảo ngược thay đổi dữ liệu (data rollback)

Data rollback là đưa dữ liệu bị thay đổi về trạng thái trước đó hoặc một trạng thái đã xác định. Cách thực hiện phụ thuộc loại thay đổi:

- Hủy một transaction chưa commit.
- Chạy migration down nếu thao tác thực sự đảo ngược được và không làm mất dữ liệu phát sinh sau đó.
- Khôi phục một tập dữ liệu từ snapshot hoặc point-in-time recovery.
- Áp dụng phép biến đổi ngược có kiểm soát nếu còn old value hoặc mapping đáng tin cậy.
- Tạo compensating transaction để bù trừ một nghiệp vụ đã hoàn tất.
- Đánh dấu hoặc vô hiệu hóa dữ liệu sai theo quy tắc nghiệp vụ.

Data rollback có thể tác động đến dữ liệu mới được tạo sau thay đổi, dữ liệu do người dùng cập nhật và các hệ thống đã nhận sự kiện. Không phải mọi thay đổi đều có thể đảo ngược một cách an toàn.

### So sánh trực tiếp

| Khía cạnh | Application rollback | Data rollback / compensation |
|---|---|---|
| Đối tượng thay đổi | Code, image, package, cấu hình hoặc traffic | Bản ghi, schema, event, trạng thái nghiệp vụ hoặc dữ liệu dẫn xuất |
| Mục tiêu | Khôi phục hành vi phiên bản trước | Khôi phục hoặc bù trừ trạng thái dữ liệu |
| Thời gian | Thường nhanh nếu artifact cũ còn sẵn | Có thể kéo dài do cần phân tích, đối soát và kiểm tra |
| Tác động phụ | Có thể tạo tương thích ngược với dữ liệu mới | Có thể ảnh hưởng giao dịch hợp lệ phát sinh sau thay đổi |
| Khả năng đảo ngược | Thường có thể triển khai lại artifact cũ | Phụ thuộc loại dữ liệu và dấu vết còn giữ |
| Bằng chứng | Version, image digest, deployment record, health và SLI | Backup point, transaction log, data diff, audit và đối soát |
| Rủi ro chính | Code cũ không tương thích schema hoặc format mới | Mất dữ liệu hợp lệ, trùng tác động, phá vỡ lịch sử nghiệp vụ |
| Người quyết định | Service owner/release owner theo quy trình | Data owner và business owner, phối hợp incident commander |

## 2. Vì sao rollback code không tự đảo ngược dữ liệu?

Ứng dụng và dữ liệu có vòng đời khác nhau. Code có thể được thay bằng một artifact trước đó, trong khi dữ liệu đã được nhiều người dùng và hệ thống khác cập nhật.

Ví dụ:

- Phiên bản mới thêm cột **delivery_status** và bắt đầu ghi giá trị mới. Phiên bản cũ không biết cột này nhưng có thể vẫn chạy nếu schema giữ tương thích.
- Migration đổi **amount** từ số nguyên sang decimal. Code cũ giả định kiểu số nguyên có thể đọc sai hoặc lỗi.
- Một job đã chuyển 50.000 đơn hàng sang trạng thái mới. Rollback worker không tự chuyển các đơn đó về trạng thái cũ.
- Một payment event đã được gửi đến nhà cung cấp. Deploy lại phiên bản trước không hoàn lại khoản tiền đã thu.
- Một consumer đã cập nhật search index hoặc cache. Rollback API không tự khôi phục các bản sao này.
- Người dùng đã tạo và chỉnh sửa dữ liệu trong thời gian phiên bản mới hoạt động. Restore toàn bộ database về trước deploy có thể xóa các thay đổi hợp lệ đó.

Vì vậy, trước khi rollback, cần xác định phiên bản cũ có thể đọc dữ liệu hiện tại hay không và dữ liệu nào cần được xử lý riêng.

## 3. Phân loại thay đổi trước khi lập kế hoạch rollback

Không phải thay đổi nào cũng có cùng khả năng đảo ngược. Hãy phân loại cả thay đổi schema và thay đổi nội dung dữ liệu.

| Loại thay đổi | Ví dụ | Khả năng xử lý khi phát hiện lỗi |
|---|---|---|
| Thay đổi code không ghi dữ liệu | Thay đổi giao diện hoặc thuật toán tính toán thuần | Thường rollback artifact được |
| Thêm schema tương thích | Thêm nullable column hoặc bảng mới chưa bắt buộc | Có thể rollback code, giữ schema tạm thời |
| Thay đổi schema phá vỡ tương thích | Xóa/đổi tên cột, đổi kiểu không tương thích | Cần migration ngược đã chứng minh hoặc forward fix |
| Backfill dữ liệu | Điền giá trị cho bản ghi cũ | Có thể giữ lại nếu hợp lệ; muốn đảo phải biết giá trị trước đó |
| Chuyển đổi dữ liệu | Chuẩn hóa, đổi đơn vị, mã hóa lại, hợp nhất bản ghi | Cần lưu mapping/old value hoặc có phép biến đổi ngược |
| Thay đổi trạng thái nghiệp vụ | Hủy đơn, đóng tài khoản, ghi nhận thanh toán | Thường cần quy trình nghiệp vụ hoặc compensation |
| Xóa dữ liệu | Xóa bản ghi, file hoặc partition | Cần backup, tombstone, audit hoặc nguồn tái tạo |
| Side effect bên ngoài | Gửi email, gọi payment API, phát sự kiện | Không thể hoàn tác bằng rollback code; cần bù trừ hoặc thông báo |
| Dữ liệu dẫn xuất | Cache, search index, materialized view | Thường có thể rebuild nếu nguồn chuẩn còn nguyên |

Phân loại theo hậu quả thực tế, không chỉ theo câu lệnh SQL. Một lệnh UPDATE có thể là thay đổi nhỏ nếu sửa một nhãn hiển thị, nhưng có thể là thao tác tài chính nghiêm trọng nếu thay đổi số dư.

## 4. Tương thích giữa phiên bản ứng dụng và schema dữ liệu

Một chiến lược phát hành an toàn cần xem xét đồng thời các phiên bản ứng dụng và schema có thể cùng tồn tại trong giai đoạn rollout hoặc rollback.

### Ma trận tương thích

| Ứng dụng | Schema cũ | Schema mở rộng tương thích | Schema đã thu hẹp/phá vỡ |
|---|---|---|---|
| Phiên bản cũ | Thường tương thích | Chỉ tương thích nếu thay đổi mới không bắt buộc | Có thể lỗi do thiếu cột/kiểu/constraint cũ |
| Phiên bản mới | Chỉ tương thích nếu code hỗ trợ schema cũ | Thường là mục tiêu của giai đoạn chuyển tiếp | Có thể tương thích nếu đã triển khai đầy đủ |

Không được giả định rằng code mới và code cũ có thể dùng chung schema chỉ vì deployment rollback thành công. Hãy kiểm tra migration đã chạy đến đâu, dữ liệu mới có được ghi theo format mới không và phiên bản cũ có thể đọc/ghi an toàn không.

### Expand-and-contract

Chiến lược expand-and-contract giúp thay đổi schema mà vẫn cho phép các phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.

1. **Expand:** thêm cột/bảng/index mới theo cách tương thích, thường chưa xóa cấu trúc cũ.
2. **Deploy code tương thích:** ứng dụng mới có thể đọc/ghi theo cách hỗ trợ cả cấu trúc cũ và mới.
3. **Migrate/backfill:** chuyển dữ liệu từng phần, có kiểm tra tiến độ và khả năng tiếp tục.
4. **Switch:** chuyển đọc hoặc ghi chính sang cấu trúc mới sau khi dữ liệu đủ điều kiện.
5. **Observe:** xác minh không còn consumer cũ hoặc truy cập vào cấu trúc cũ.
6. **Contract:** chỉ xóa cột/bảng cũ trong một thay đổi riêng sau thời gian xác nhận.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Schema cũ"] --> B["Expand: thêm cấu trúc mới"]
    B --> C["Deploy code tương thích cũ và mới"]
    C --> D["Backfill và xác minh dữ liệu"]
    D --> E["Chuyển đọc/ghi sang cấu trúc mới"]
    E --> F["Theo dõi consumer cũ và rollback window"]
    F --> G["Contract: xóa cấu trúc cũ sau phê duyệt"]
~~~

Nếu lỗi xảy ra trước bước contract, thường có thể rollback code về phiên bản cũ trong khi giữ schema mở rộng. Nếu đã xóa cấu trúc cũ, rollback code cũ có thể không còn an toàn.

### Ví dụ đổi tên cột

Thay vì đổi tên **customer_name** thành **display_name** ngay lập tức:

- Thêm **display_name**.
- Phiên bản ứng dụng mới đọc giá trị mới nếu có, fallback sang cột cũ.
- Trong giai đoạn chuyển tiếp, ghi đồng bộ cả hai cột hoặc dùng cơ chế đồng bộ có kiểm soát.
- Backfill **display_name** từ **customer_name**.
- Xác minh mọi bản ghi và consumer.
- Chuyển toàn bộ code sang cột mới.
- Sau khi hết rollback window và xác nhận không còn consumer cũ, mới xóa **customer_name**.

Nếu ứng dụng mới chỉ ghi cột mới trong khi phiên bản cũ vẫn đọc cột cũ, rollback code có thể hiển thị dữ liệu trống. Cần kiểm tra cả đường ghi và đường đọc trong thời gian chuyển đổi.

## 5. Migration up/down và giới hạn của migration ngược

Migration up thay đổi schema hoặc dữ liệu theo hướng tiến. Migration down cố gắng đưa hệ thống về cấu trúc hoặc trạng thái trước đó. Sự tồn tại của file down không chứng minh thay đổi có thể đảo ngược an toàn.

### Migration thường có thể đảo ngược

- Thêm một index có thể xóa lại nếu không có phụ thuộc khác.
- Thêm một bảng mới chưa có dữ liệu cần giữ có thể drop trong một số trường hợp.
- Thêm một nullable column có thể bỏ nếu chưa có consumer hoặc dữ liệu quan trọng.
- Thêm một feature flag có thể tắt mà không cần sửa dữ liệu.

Ngay cả các trường hợp này cũng cần kiểm tra lock, thời gian chạy, dependency và dữ liệu phát sinh.

### Migration khó hoặc không thể đảo ngược

- Drop column hoặc table có dữ liệu.
- Gộp nhiều bản ghi thành một mà không lưu mapping.
- Chuẩn hóa dữ liệu làm mất giá trị gốc.
- Hash hoặc mã hóa dữ liệu bằng key không còn khả dụng.
- Giảm độ chính xác khi đổi kiểu số hoặc làm tròn.
- Chuyển đổi đơn vị hoặc tiền tệ không lưu tỷ giá và quy tắc ban đầu.
- Ghi side effect đến hệ thống ngoài.
- Thay đổi trạng thái nghiệp vụ đã được bên ngoài xác nhận.

### Quy tắc cho migration

- Đọc kỹ migration trước khi triển khai, bao gồm cả tác động lên dữ liệu hiện có.
- Ước lượng thời gian, lock, dung lượng tạm và ảnh hưởng đến request.
- Xác định migration có thể chạy lại không và cách phát hiện đã chạy một phần.
- Lưu old value hoặc mapping nếu cần phục hồi chính xác.
- Không coi down là rollback mặc định nếu nó drop dữ liệu mới.
- Với thay đổi phá vỡ tương thích, tách thành release riêng và có thời gian quan sát.
- Kiểm tra migration trên bản sao dữ liệu có kích thước gần production.
- Ghi rõ điều kiện dừng và cách xử lý nếu migration thất bại giữa chừng.

## 6. Phân biệt data rollback, forward fix và compensating transaction

Ba chiến lược này thường bị gọi chung là undo, nhưng có ý nghĩa khác nhau.

### Data rollback

Đưa dữ liệu về một mốc trước đó hoặc đảo ngược một phép biến đổi. Phù hợp khi:

- Phạm vi thay đổi xác định được.
- Có giá trị trước đó hoặc log đủ để tái dựng.
- Không ghi đè lên thay đổi hợp lệ phát sinh sau đó.
- Có thể chứng minh tính toàn vẹn sau khi đảo ngược.

### Forward fix

Tạo một thay đổi mới để sửa trạng thái hiện tại, giữ lại lịch sử cần thiết. Đây thường là lựa chọn an toàn hơn khi dữ liệu mới đã được sử dụng hoặc migration không thể đảo ngược.

Ví dụ, nếu một job gán sai **region_code** cho một nhóm khách hàng, thay vì restore toàn bộ database, nhóm có thể chạy một migration mới để sửa đúng các bản ghi thuộc tập đã xác định.

### Compensating transaction

Compensating transaction tạo một giao dịch nghiệp vụ mới để bù trừ giao dịch trước đó. Nó không xóa lịch sử cũ và không nhất thiết khôi phục byte-for-byte trạng thái ban đầu.

Ví dụ:

- Hoàn tiền cho một khoản đã thu thay vì xóa bản ghi thanh toán.
- Tạo bút toán điều chỉnh thay vì sửa trực tiếp sổ cái.
- Phát sự kiện hủy đơn thay vì xóa event tạo đơn đã được consumer nhận.
- Gửi thông báo đính chính thay vì giả vờ email trước đó chưa từng gửi.

Compensation phải được thiết kế theo quy tắc nghiệp vụ, có liên kết với giao dịch gốc, idempotency và audit. Không phải mọi side effect đều có compensation khả thi.

### Cách lựa chọn

| Tình huống | Chiến lược thường phù hợp | Lý do |
|---|---|---|
| Code lỗi, dữ liệu chưa bị thay đổi | Application rollback | Khôi phục hành vi bằng artifact cũ |
| Schema được expand và vẫn tương thích | Application rollback, giữ schema | Không cần đảo schema ngay |
| Backfill sai, còn old value và chưa có thay đổi mới | Data correction/rollback có kiểm soát | Có thể khôi phục đúng phạm vi |
| Dữ liệu đã được sử dụng bởi nghiệp vụ khác | Forward fix hoặc compensation | Tránh ghi đè thay đổi hợp lệ |
| Giao dịch thanh toán đã hoàn tất | Compensating transaction/đối soát | Giữ lịch sử và xử lý qua provider |
| Dữ liệu bị xóa hoặc hỏng diện rộng | PITR/restore vào môi trường riêng rồi reconcile | Cần phục hồi từ nguồn tin cậy |
| Search index hoặc cache sai | Rebuild từ nguồn chuẩn | Dữ liệu dẫn xuất có thể tạo lại |

## 7. Xác định nguồn dữ liệu chuẩn trước khi sửa hoặc phục hồi

Trước khi thực hiện data rollback, cần biết đâu là nguồn có thẩm quyền cho từng loại dữ liệu. Một hệ thống có thể có database chính, read replica, event log, cache, search index và bản xuất. Các bản sao không nhất thiết có cùng trạng thái hoặc cùng mức độ tin cậy.

Ghi rõ:

- Entity hoặc data set bị ảnh hưởng.
- Source of truth và owner dữ liệu.
- Bản sao dẫn xuất và cách đồng bộ.
- Các writer/consumer có thể thay đổi dữ liệu trong thời gian xử lý.
- Timestamp, sequence hoặc watermark để xác định phạm vi.
- Quy tắc xử lý dữ liệu phát sinh sau mốc cần khôi phục.
- Nguồn audit hoặc log có thể chứng minh giá trị trước đó.

Không restore một bản cache hoặc search index như thể đó là nguồn dữ liệu nghiệp vụ. Nếu dữ liệu dẫn xuất sai, ưu tiên rebuild từ source of truth sau khi nguồn đã được xác minh.

## 8. Phân tích phạm vi và blast radius của thay đổi dữ liệu

Trước khi đảo ngược hoặc sửa dữ liệu, xác định chính xác:

- Có bao nhiêu bản ghi, tenant, khách hàng hoặc giao dịch bị tác động?
- Thời điểm bắt đầu và kết thúc của thay đổi sai?
- Thay đổi được thực hiện bởi phiên bản, job, migration hoặc operator nào?
- Có dữ liệu mới hợp lệ được ghi sau thay đổi không?
- Những hệ thống nào đã nhận event hoặc bản sao?
- Có thao tác bên ngoài nào đã hoàn tất?
- Có yêu cầu pháp lý, kiểm toán hoặc retention cần giữ lịch sử không?

### Tạo tập dữ liệu mục tiêu

Tránh dùng điều kiện quá rộng như một UPDATE trên mọi đơn đã thanh toán nếu không chứng minh được mọi đơn đó đều bị tác động bởi thay đổi lỗi.

Nên xác định tập mục tiêu bằng tiêu chí có thể kiểm tra, ví dụ:

- **migration_run_id** hoặc **batch_id**.
- **updated_at** trong cửa sổ thời gian xác định.
- Version marker hoặc source system.
- Danh sách ID được lưu trong audit record.
- Checksum hoặc snapshot so sánh.
- Trạng thái nghiệp vụ trước và sau thay đổi.

Trước khi chạy write operation, tạo báo cáo dry-run với số lượng và mẫu bản ghi. Người có trách nhiệm dữ liệu cần xác nhận tập mục tiêu.

## 9. Lưu dấu vết trước khi thực hiện thay đổi

Một thao tác chỉ có thể đảo ngược chính xác nếu còn đủ thông tin về trạng thái trước đó hoặc có nguồn phục hồi đáng tin cậy.

Tùy loại thay đổi, cần lưu:

- Primary key của bản ghi bị tác động.
- Giá trị trước và sau cho các field liên quan.
- Version/ETag hoặc row version.
- Thời điểm và actor thực hiện.
- Change request, migration ID hoặc batch ID.
- Lý do thay đổi và điều kiện áp dụng.
- Các event hoặc side effect đã phát.
- Checksum, record count hoặc snapshot metadata.

Không lưu dữ liệu nhạy cảm vào log không được bảo vệ. Audit record phải có quyền truy cập và retention phù hợp. Với dữ liệu lớn, có thể lưu delta hoặc change log thay vì sao chép toàn bộ bảng.

### Ví dụ lưu old value

~~~sql
CREATE TABLE data_change_audit (
    change_id       VARCHAR(80) NOT NULL,
    entity_id       BIGINT NOT NULL,
    field_name      VARCHAR(80) NOT NULL,
    old_value       TEXT,
    new_value       TEXT,
    changed_at      TIMESTAMP NOT NULL,
    changed_by      VARCHAR(120) NOT NULL,
    PRIMARY KEY (change_id, entity_id, field_name)
);
~~~

Đây là ví dụ khái niệm. Cấu trúc thực tế phải xét kiểu dữ liệu, mã hóa, quyền đọc, retention và dung lượng. Không phải field nào cũng nên lưu plaintext vào audit table.

## 10. Transaction, tính nguyên tử và thay đổi một phần

Nếu thay đổi dữ liệu nằm trong một transaction database, rollback transaction trước commit có thể hủy toàn bộ thay đổi trong transaction. Sau commit, ROLLBACK của transaction đó không còn khả dụng; cần một thao tác mới để sửa hoặc bù trừ.

Với thay đổi lớn chạy theo batch:

- Một số batch có thể đã commit trong khi batch khác chưa chạy.
- Job có thể chết giữa chừng.
- Retry có thể xử lý lại batch đã hoàn tất.
- Trigger hoặc event có thể đã phát cho một phần dữ liệu.
- Người dùng có thể cập nhật bản ghi trong lúc migration tiếp tục.

Hãy thiết kế checkpoint và trạng thái tiến độ:

~~~text
Batch 1: committed, verified
Batch 2: committed, verification pending
Batch 3: started, outcome unknown
Batch 4: not started
~~~

Trước khi retry hoặc đảo ngược, phải xác định trạng thái của batch có kết quả chưa rõ. Nếu không, thao tác lặp có thể gây ghi kép hoặc sửa nhầm dữ liệu.

### Idempotency

Một thao tác idempotent có thể được thực hiện lặp lại mà không làm thay đổi kết quả ngoài ý muốn sau lần đầu. Với migration và compensation, dùng change ID, idempotency key, unique constraint hoặc bảng trạng thái để nhận biết công việc đã xử lý.

Idempotency không có nghĩa mọi SQL UPDATE đều an toàn khi chạy lại. Một câu lệnh tăng số dư thêm 100 mỗi lần chạy không idempotent. Một câu lệnh đặt trạng thái về một giá trị cố định có thể idempotent ở cấp field nhưng vẫn có thể ghi đè thay đổi hợp lệ.

## 11. Side effect và dữ liệu nằm ngoài transaction

Một transaction database không thể tự rollback side effect đã xảy ra ở hệ thống khác.

Ví dụ:

- Payment provider đã thu tiền.
- Email hoặc SMS đã gửi.
- Message đã được broker giao cho consumer.
- Search index đã cập nhật.
- File đã upload lên object storage.
- Webhook đã gửi đến đối tác.
- Một thiết bị hoặc hệ thống vật lý đã thực hiện lệnh.

Với các side effect này, cần thiết kế:

- Outbox/inbox pattern để đồng bộ transaction và event.
- Idempotency key để tránh thực hiện trùng.
- Correlation ID và event ID để truy vết.
- Trạng thái xử lý rõ: pending, sent, acknowledged, failed, compensated.
- Compensation hoặc reconciliation khi cần.
- Dead-letter và quy trình replay có giới hạn.

Không xóa event gốc khỏi lịch sử chỉ để tạo cảm giác như chưa từng xảy ra. Event hủy, hoàn tiền hoặc điều chỉnh thường cần được ghi thành sự kiện mới để bảo toàn audit trail.

## 12. Vì sao restore toàn bộ database có thể nguy hiểm?

Point-in-time recovery (PITR) thường tạo lại database tại một thời điểm trước đó. Đây là công cụ quan trọng khi dữ liệu bị xóa hoặc hỏng diện rộng, nhưng restore toàn bộ database có thể loại bỏ mọi ghi nhận hợp lệ sau thời điểm đó.

Ví dụ:

1. Lúc 10:00 một migration ghi sai trạng thái của 5.000 đơn.
2. Từ 10:00 đến 10:30, khách hàng tiếp tục tạo đơn và thanh toán.
3. Nhóm restore toàn bộ database về 09:59.
4. Các đơn và thanh toán hợp lệ sau 09:59 biến mất khỏi database được phục hồi, trong khi payment provider vẫn giữ giao dịch.

Kết quả là hệ thống có thể mất đơn hàng nhưng tiền vẫn đã được thu. Do đó, PITR nên được thực hiện vào một instance hoặc môi trường riêng, sau đó xác định và reconcile dữ liệu cần phục hồi.

### Quy trình restore và reconcile

1. Chọn thời điểm khôi phục trước khi dữ liệu bị hỏng.
2. Restore vào môi trường cô lập, không thay thế production ngay.
3. So sánh dữ liệu trước/sau và xác định tập bản ghi cần khôi phục.
4. Xác định các giao dịch hợp lệ phát sinh sau mốc restore.
5. Merge hoặc replay có kiểm soát các thay đổi hợp lệ.
6. Đối soát với event log, payment provider và hệ thống liên quan.
7. Xác minh constraint, uniqueness, balance và trạng thái nghiệp vụ.
8. Chỉ chuyển production sang dữ liệu đã xác minh sau khi owner phê duyệt.

Không dùng backup cũ để ghi đè toàn bộ production chỉ vì thao tác đó nhanh hơn.

## 13. Thiết kế kế hoạch rollback cho từng kiểu thay đổi

### Thay đổi code không thay đổi schema

Kế hoạch có thể tập trung vào artifact, traffic và cấu hình:

- Lưu image digest/package version đã biết là tốt.
- Xác định trigger rollback theo error rate, latency hoặc hành trình.
- Giữ cấu hình tương thích với phiên bản cũ.
- Xác minh dữ liệu không bị thay đổi theo format mới.
- Chạy smoke/synthetic test sau khi quay lui.

### Thay đổi schema tương thích

- Giữ schema mở rộng trong thời gian rollback window.
- Xác nhận code cũ vẫn đọc và ghi được.
- Không chạy contract migration trong cùng release.
- Nếu rollback code, giữ cấu trúc mới và theo dõi consumer.
- Xóa cấu trúc cũ ở release riêng sau khi hết phụ thuộc.

### Backfill hoặc data transformation

- Lưu mapping hoặc old value cần thiết.
- Chia batch, có checkpoint và dry-run.
- Xác định bản ghi được người dùng cập nhật sau backfill.
- Nếu đảo ngược, chỉ tác động bản ghi vẫn giữ version dự kiến.
- Nếu có thay đổi mới, dùng forward fix hoặc xử lý theo quy tắc nghiệp vụ.

### Thay đổi nghiệp vụ hoặc side effect

- Không giả định có thể xóa lịch sử.
- Xác định compensation tương ứng và điều kiện áp dụng.
- Gắn compensation với transaction/event gốc.
- Có idempotency và kiểm tra trạng thái trước khi thực hiện.
- Đối soát với đối tác hoặc hệ thống ngoài.

### Xóa dữ liệu hoặc thay đổi phá hủy

- Kiểm tra retention, backup, PITR và key availability.
- Thử restore trên bản sao.
- Xác định dữ liệu mới phát sinh sau backup.
- Có kế hoạch merge/reconcile.
- Cần phê duyệt riêng cho thao tác có thể mất dữ liệu.

## 14. Quyết định rollback hay roll-forward

Khi phát hiện lỗi, đừng tự động rollback mọi thứ. Hãy đánh giá trạng thái code, schema, dữ liệu và side effect.

| Câu hỏi | Nếu câu trả lời là Có | Hướng xem xét |
|---|---|---|
| Phiên bản cũ có tương thích schema và dữ liệu hiện tại không? | Có | Application rollback có thể an toàn |
| Phiên bản mới đã ghi dữ liệu theo format mới chưa? | Có | Cần kiểm tra đọc/ghi của phiên bản cũ |
| Thay đổi schema đã phá vỡ tương thích chưa? | Có | Forward fix hoặc migration ngược đã thử nghiệm |
| Dữ liệu đã được consumer hoặc người dùng sử dụng chưa? | Có | Tránh restore ghi đè; xem xét compensation |
| Có old value/audit log và tập mục tiêu chính xác không? | Có | Có thể data correction/rollback có kiểm soát |
| Side effect bên ngoài đã hoàn tất chưa? | Có | Cần đối soát hoặc compensating transaction |
| Lỗi có thể sửa bằng forward patch nhỏ hơn không? | Có | Roll-forward có thể giảm rủi ro dữ liệu |
| Có corruption diện rộng và nguồn khôi phục đáng tin cậy không? | Có | Xem xét PITR/restore và reconcile |
| Có trạng thái xử lý một phần chưa xác định không? | Có | Dừng thao tác lặp, xác định outcome trước |

### Khi nên rollback ứng dụng

- Lỗi chủ yếu nằm ở code hoặc cấu hình.
- Artifact cũ đã được kiểm chứng.
- Schema và dữ liệu hiện tại vẫn tương thích với code cũ.
- Không có side effect cần đảo ngược hoặc đã có kế hoạch xử lý riêng.
- Rollback không làm mất các ghi nhận hợp lệ phát sinh trong thời gian phiên bản mới hoạt động.

### Khi nên roll-forward

- Schema mới đã được sử dụng và code cũ không tương thích.
- Dữ liệu đã biến đổi theo cách không thể đảo ngược an toàn.
- Một bản sửa nhỏ có thể khôi phục hành vi mà không phải đụng đến dữ liệu.
- Rollback sẽ gây mất dữ liệu mới hoặc làm phát sinh side effect lặp.
- Cần giữ lịch sử nghiệp vụ và dùng transaction điều chỉnh.

### Khi cần data restore hoặc compensation

- Dữ liệu đã bị xóa, ghi đè hoặc corruption diện rộng.
- Có nguồn khôi phục và điểm phục hồi phù hợp.
- Có thể xác định dữ liệu hợp lệ phát sinh sau mốc phục hồi.
- Owner dữ liệu và nghiệp vụ chấp nhận quy trình đối soát.
- Compensation đã được định nghĩa và có thể chạy an toàn.

## 15. Quy trình ra quyết định khi phát hành gặp lỗi

Một quy trình phản ứng có thể gồm:

1. **Tạm kiểm soát thay đổi:** dừng rollout, pause migration hoặc ngừng job đang gây tác động.
2. **Xác định phạm vi:** phiên bản, schema, bảng, tenant, batch, event và thời gian bị ảnh hưởng.
3. **Bảo toàn bằng chứng:** log, audit, transaction ID, old value, backup point và deployment record.
4. **Đánh giá tính tương thích:** code cũ có đọc/ghi dữ liệu hiện tại an toàn không?
5. **Phân loại tác động:** chỉ code, schema, data mutation hay side effect bên ngoài?
6. **Chọn chiến lược:** application rollback, forward fix, data correction, compensation hoặc restore/reconcile.
7. **Lập kế hoạch thực thi:** phạm vi, thứ tự, người phê duyệt, dry-run, điều kiện dừng và phương án tiếp theo.
8. **Thực hiện có kiểm soát:** giới hạn batch, transaction, rate và quyền.
9. **Xác minh:** kiểm tra dữ liệu, SLI, hành trình nghiệp vụ và hệ thống phụ thuộc.
10. **Mở lại lưu lượng:** theo từng bước, theo dõi lỗi và backlog.
11. **Đối soát và đóng sự cố:** xác nhận side effect, cập nhật risk register và post-incident review.

Không bắt đầu data rollback khi chưa biết thao tác gốc đã chạy đến đâu. Nếu job còn chạy, phải dừng hoặc fence writer trước để tránh dữ liệu tiếp tục thay đổi trong lúc sửa.

## 16. Ví dụ: rollback Order API sau migration đổi trạng thái đơn

Giả sử phiên bản mới của Order API bổ sung trạng thái **READY_FOR_PICKUP** và migration backfill một số đơn đang giao thành trạng thái này. Sau rollout, một lỗi mapping khiến một nhóm đơn chưa đủ điều kiện cũng bị chuyển sang trạng thái mới. Nhóm muốn quay lại phiên bản Order API trước đó.

Trước khi quyết định, cần xác định:

- Phiên bản cũ có nhận diện **READY_FOR_PICKUP** không?
- Phiên bản mới có ghi trạng thái đó cho các đơn hợp lệ không?
- Đơn nào bị thay đổi bởi migration và đơn nào được cập nhật bởi người dùng/worker sau đó?
- Thông báo hoặc sự kiện nào đã được gửi đến kho vận?
- Có thể phân biệt bản ghi bị lỗi qua migration ID, audit hoặc timestamp không?

### Phương án không an toàn

Chạy câu lệnh chuyển mọi đơn **READY_FOR_PICKUP** về **IN_TRANSIT** rồi rollback API. Cách này có thể làm sai cả các đơn đã thực sự sẵn sàng nhận hàng và các đơn được cập nhật hợp lệ sau migration.

### Phương án có kiểm soát

1. Pause rollout và dừng job backfill nếu còn chạy.
2. Giữ schema mở rộng để phiên bản cũ có thể hoạt động.
3. Tạo báo cáo dry-run theo migration ID và trạng thái trước/sau.
4. Đối chiếu từng đơn với lịch sử kho vận và event đã phát.
5. Chỉ sửa các đơn được chứng minh là bị migration lỗi tác động và chưa có tiến trình nghiệp vụ mới.
6. Với event đã gửi đến hệ thống kho, phát event điều chỉnh hoặc gọi quy trình nghiệp vụ tương ứng; không xóa event cũ.
7. Rollback Order API về artifact trước đó sau khi xác nhận tương thích schema.
8. Chạy kiểm tra đơn hàng, trạng thái kho, thông báo và dashboard.
9. Theo dõi các đơn ở trạng thái mới còn lại và lập kế hoạch forward fix.

Nếu phiên bản cũ không hiểu trạng thái mới, có thể cần một hotfix tương thích hoặc giữ phiên bản mới ở chế độ chỉ xử lý các trạng thái cũ trong khi sửa dữ liệu. Quyết định phải dựa trên hành vi thực tế và rủi ro nghiệp vụ.

## 17. Ví dụ: rollback ứng dụng sau khi đã thu tiền

Một phiên bản Payment API bị lỗi khi ghi nhận phản hồi từ payment provider. Provider đã thu tiền nhưng API timeout trước khi cập nhật database. Nhóm rollback Payment API về phiên bản trước.

Rollback code không hoàn tiền và không xác định được giao dịch nào đã thu. Nếu phiên bản cũ tự retry, khách hàng có thể bị thu tiền lần thứ hai.

Quy trình an toàn:

- Dừng retry tự động cho các transaction có trạng thái không xác định.
- Lưu transaction ID, idempotency key, provider reference và thời điểm.
- Truy vấn hoặc đối soát trạng thái với provider.
- Phân loại giao dịch đã thu, chưa thu, bị từ chối hoặc chưa xác định.
- Với giao dịch đã thu nhưng thiếu ghi nhận, cập nhật trạng thái nội bộ bằng forward correction có audit.
- Với giao dịch cần hoàn tiền, tạo compensating transaction theo quy trình provider.
- Đảm bảo retry sau phục hồi dùng cùng idempotency key hoặc cơ chế chống thu trùng.
- Chỉ mở lại luồng thanh toán khi đã xác minh trạng thái và khả năng đối soát.

Không xóa transaction record để làm sạch dữ liệu. Lịch sử giao dịch là bằng chứng quan trọng cho kiểm toán và giải quyết tranh chấp.

## 18. Thực hiện data correction an toàn

Khi cần sửa dữ liệu, dùng quy trình có thể kiểm tra trước và sau:

### A. Xác định mục tiêu

- Data owner xác nhận quy tắc nghiệp vụ đúng.
- Chọn tập ID và điều kiện lọc cụ thể.
- Ghi nhận số lượng dự kiến và mẫu dữ liệu.
- Xác định bản ghi đã thay đổi sau thao tác gốc.

### B. Dry-run

- Chạy truy vấn chỉ đọc để tính số lượng.
- Xuất danh sách ID hoặc checksum vào vị trí được bảo vệ.
- So sánh giá trị hiện tại với giá trị dự kiến.
- Xác nhận không tác động bản ghi ngoài phạm vi.

### C. Chuẩn bị thực thi

- Chọn batch size và thời gian chạy.
- Xác định transaction boundary, lock và timeout.
- Có backup/snapshot hoặc audit log phù hợp.
- Đảm bảo job có thể resume và idempotent.
- Xác định điều kiện dừng nếu số lượng thực tế khác dự kiến.

### D. Thực thi và xác minh

- Ghi change ID, actor, thời điểm và kết quả từng batch.
- Kiểm tra affected row count.
- Đọc lại dữ liệu và kiểm tra invariant.
- Đối soát với hệ thống liên quan.
- Theo dõi latency, lock, replication lag và error rate.

### E. Đóng thay đổi

- Ghi kết quả và sai lệch.
- Lưu bằng chứng và owner phê duyệt.
- Cập nhật runbook hoặc migration.
- Gỡ quyền tạm thời.
- Theo dõi sau thay đổi trong khoảng thời gian phù hợp.

## 19. Kiểm soát đồng thời và tránh ghi đè thay đổi hợp lệ

Trong thời gian điều tra, người dùng và worker có thể tiếp tục cập nhật dữ liệu. Một thao tác đảo ngược dựa trên snapshot cũ có thể ghi đè thay đổi mới.

Biện pháp:

- Tạm dừng writer hoặc giới hạn chức năng bị ảnh hưởng nếu cần.
- Dùng optimistic concurrency với row version/ETag.
- Chỉ sửa khi giá trị hiện tại vẫn khớp với điều kiện mong đợi.
- Dùng transaction hoặc lock trong phạm vi nhỏ.
- Chia batch và checkpoint.
- Tách tenant hoặc partition nếu có thể.
- Lưu danh sách ID đã xử lý để tránh chạy trùng.

Ví dụ, khi hoàn nguyên **status**, chỉ cập nhật nếu giá trị hiện tại vẫn là giá trị được migration lỗi ghi và **row_version** chưa thay đổi kể từ lần kiểm tra. Nếu bản ghi đã được người dùng hoặc worker cập nhật, chuyển sang hàng đợi xử lý thủ công thay vì ghi đè.

## 20. Cấu hình feature flag và rollout để giảm nhu cầu rollback dữ liệu

Feature flag có thể giúp tắt một hành vi mới mà không phải triển khai lại code. Tuy nhiên, tắt flag không đảo ngược dữ liệu đã được ghi.

Thiết kế tốt cần:

- Tách khả năng bật code path khỏi khả năng chạy migration.
- Flag có owner, trạng thái mặc định và ngày hết hạn.
- Có thể tắt feature mà không làm ứng dụng lỗi khi dữ liệu mới đã tồn tại.
- Giữ tương thích đọc/ghi trong rollback window.
- Canary theo tỷ lệ và theo tenant để giới hạn blast radius.
- Đo metric riêng cho feature mới.
- Có kế hoạch xử lý dữ liệu do feature tạo ra.

Không dùng feature flag để che giấu migration phá vỡ tương thích. Nếu schema đã bị xóa hoặc dữ liệu đã biến đổi, tắt flag có thể không đủ để phiên bản cũ chạy an toàn.

## 21. Quản lý message, event và consumer khi rollback

Một bản phát hành có thể thay đổi event schema hoặc logic consumer. Rollback producer mà không xử lý message đã phát có thể khiến consumer cũ không đọc được; rollback consumer có thể xử lý lại message theo cách khác.

Kiểm tra:

- Event schema có backward/forward compatibility không?
- Message nào đã được publish theo schema mới?
- Consumer group đã commit offset đến đâu?
- Có message đang in-flight hoặc retry không?
- Event có thể replay không và thao tác có idempotent không?
- Có DLQ và cách xử lý message không tương thích không?
- Event đã kích hoạt side effect bên ngoài chưa?

Với event schema, ưu tiên thêm field tùy chọn và giữ consumer tương thích trong thời gian chuyển đổi. Không xóa hoặc đổi ý nghĩa field ngay khi còn consumer cũ.

Nếu cần replay, dùng event ID/idempotency key và giới hạn tốc độ. Replay không phải là undo; nó là thực hiện lại một tác động và có thể gây trùng nếu consumer không an toàn.

## 22. Backup, PITR và bằng chứng phục hồi dữ liệu

Data rollback cần nguồn phục hồi phù hợp:

- Snapshot trước thay đổi.
- Point-in-time recovery log.
- Transaction log hoặc CDC.
- Audit/change history.
- Event log có thể tái dựng trạng thái.
- Old value hoặc mapping lưu trong migration.

Với mỗi nguồn, xác minh:

- Có bao phủ đúng dữ liệu và thời điểm không?
- Có thể truy cập và giải mã không?
- Có giữ đủ key version và quyền restore không?
- Thời gian phục hồi có phù hợp RTO không?
- Có dữ liệu hợp lệ phát sinh sau mốc khôi phục không?
- Cách merge/reconcile có được thử nghiệm không?

Backup chỉ là một phần của kế hoạch. Nếu không thể đối soát thay đổi sau backup, restore có thể gây mất dữ liệu hợp lệ.

## 23. Phân quyền và phê duyệt cho thay đổi dữ liệu

Thay đổi dữ liệu production có thể gây tác động rộng và khó đảo ngược. Cần phân tách vai trò:

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Nêu lý do, phạm vi và kết quả mong muốn |
| Data owner | Xác nhận quy tắc nghiệp vụ và tập dữ liệu |
| Application/service owner | Đánh giá tương thích code/schema và hành trình |
| DBA/data platform | Rà soát truy vấn, transaction, lock, backup và hiệu năng |
| Approver | Phê duyệt theo mức rủi ro và chính sách |
| Operator | Thực hiện theo runbook, ghi lại kết quả |
| Reviewer | Kiểm tra kết quả, audit và đối soát |
| Incident commander | Điều phối khi thay đổi là một phần của xử lý sự cố |

Người yêu cầu không nên tự phê duyệt và thực hiện thay đổi rủi ro cao nếu chính sách yêu cầu separation of duties. Quyền production cần giới hạn theo thời gian và phạm vi; mọi quyền tạm thời phải được thu hồi sau khi hoàn tất.

## 24. Runbook cho application rollback và data recovery

Runbook nên tách các bước để người trực không nhầm hai loại thao tác.

### A. Ứng dụng

- Xác định artifact/version đã biết là tốt.
- Xác nhận schema và dữ liệu hiện tại tương thích.
- Dừng rollout và chuyển traffic về phiên bản cũ.
- Khôi phục cấu hình/feature flag nếu cần.
- Chạy smoke test và synthetic journey.
- Theo dõi SLI/SLO, log và lỗi theo phiên bản.

### B. Dữ liệu

- Xác định change ID, migration ID, batch và data owner.
- Dừng writer/job gây lỗi và bảo toàn trạng thái.
- Xác định source of truth, tập bản ghi và old value.
- Chọn data correction, compensation hoặc restore/reconcile.
- Chạy dry-run, xin phê duyệt và xác nhận số lượng.
- Thực thi có giới hạn, idempotency và checkpoint.
- Xác minh invariant, audit, event và side effect.

### C. Kết thúc

- Đảm bảo ứng dụng và dữ liệu tương thích với nhau.
- Đối soát hệ thống bên ngoài.
- Gỡ quyền tạm thời và dừng cơ chế tạm.
- Lưu quyết định, bằng chứng và kết quả.
- Cập nhật incident record và follow-up.

Runbook cần có điều kiện dừng. Nếu số bản ghi ảnh hưởng vượt ngưỡng, dữ liệu hiện tại không khớp dry-run, transaction outcome chưa rõ hoặc source of truth không truy cập được, operator phải dừng và escalation thay vì tự mở rộng phạm vi.

## 25. Quan sát sau rollback hoặc data correction

Sau khi quay lui code hoặc sửa dữ liệu, kiểm tra cả hệ thống và kết quả nghiệp vụ:

| Lớp | Tín hiệu | Điều cần xác nhận |
|---|---|---|
| Deployment | Version, image digest, rollout status | Đúng artifact và đúng số replica |
| Application | Error rate, latency, crash/restart | Code cũ hoặc bản sửa hoạt động ổn định |
| Database | Query error, lock, replication lag, row count | Schema và dữ liệu nhất quán |
| Data quality | Invariant, duplicate, missing record, invalid state | Không còn sai lệch thuộc phạm vi |
| Event/queue | Consumer lag, DLQ, duplicate event, retry | Message được xử lý đúng và không phát tác động trùng |
| External systems | Payment/provider reference, webhook status | Side effect đã được đối soát |
| Business journey | Tạo đơn, thanh toán, giao hàng hoặc hành trình liên quan | Người dùng có thể hoàn tất nghiệp vụ |
| Audit | Change ID, actor, before/after, approval | Có thể truy vết mọi thao tác |

Không kết luận thành công chỉ vì health endpoint xanh hoặc deployment hoàn tất. Cần kiểm tra kết quả nghiệp vụ và các hệ thống đã nhận dữ liệu.

## 26. Bằng chứng cần có trong ORR

Hồ sơ thay đổi và phục hồi nên có:

| Hồ sơ | Nội dung cần chứng minh |
|---|---|
| Release/rollback plan | Artifact, version, trigger, owner, rollback window và kiểm thử |
| Schema compatibility matrix | Phiên bản code với schema cũ/mới và giai đoạn expand-contract |
| Migration plan | Up/down, lock, thời gian, batch, checkpoint và khả năng chạy lại |
| Data change inventory | Bảng/field/entity, số bản ghi, owner và source of truth |
| Before/after evidence | Old value, new value, audit, snapshot hoặc mapping |
| Side-effect inventory | Event, payment, notification, webhook và consumer liên quan |
| Compensation plan | Điều kiện, idempotency, liên kết giao dịch gốc và đối soát |
| Restore/reconcile plan | Backup point, PITR, key, phạm vi merge và xử lý dữ liệu mới |
| Access/approval record | Requester, data owner, approver, operator và quyền tạm thời |
| Dry-run evidence | Số lượng, mẫu bản ghi, phạm vi và xác nhận trước write |
| Validation evidence | Invariant, checksum, row count, SLI và business journey |
| Runbook | Dừng job, rollback code, data correction, compensation và escalation |
| Risk register | Thao tác không thể đảo ngược, tác động, owner và chấp nhận rủi ro |

Mỗi bằng chứng cần ghi môi trường, thời điểm, phiên bản, người thực hiện và nguồn dữ liệu. Không lưu dữ liệu nhạy cảm hoặc secret trong tài liệu; chỉ dùng ID/reference đã được bảo vệ.

## 27. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Đã tách rollback ứng dụng khỏi data rollback chưa? | Có kế hoạch và trigger riêng cho từng loại |
| Phiên bản cũ có tương thích dữ liệu hiện tại không? | Có matrix code/schema và kiểm tra đọc/ghi |
| Migration có phá vỡ tương thích không? | Có expand-contract hoặc kế hoạch chuyển đổi riêng |
| Có biết dữ liệu nào đã bị thay đổi không? | Có change ID, batch, phạm vi và owner |
| Có lưu old value hoặc nguồn phục hồi không? | Có audit, backup, log hoặc mapping phù hợp |
| Có dữ liệu hợp lệ phát sinh sau thay đổi không? | Có cách nhận diện và bảo toàn khi sửa/restore |
| Side effect đã được liệt kê chưa? | Có event, payment, notification và consumer inventory |
| Compensation có an toàn khi chạy lại không? | Có idempotency, liên kết giao dịch gốc và audit |
| Restore có làm mất dữ liệu sau backup không? | Có kế hoạch PITR riêng và reconcile |
| Data correction có dry-run và phê duyệt không? | Có số lượng, mẫu, data owner và điều kiện dừng |
| Quyền production có được kiểm soát không? | Least privilege, separation of duties và expiry |
| Có kiểm chứng sau thay đổi không? | Có invariant, business journey, SLI và đối soát |
| Runbook có chỉ rõ khi nào dừng không? | Có escalation và điều kiện không tiếp tục tự động |

## 28. Những sai lầm thường gặp

**Cho rằng rollback image sẽ hoàn tác database.** Image chỉ thay code đang chạy. Migration và dữ liệu đã commit cần kế hoạch riêng.

**Chạy migration down mà không kiểm tra dữ liệu mới.** Migration ngược có thể drop hoặc ghi đè dữ liệu phát sinh sau migration up.

**Restore toàn bộ database về trước deploy.** Cách này có thể xóa giao dịch hợp lệ phát sinh sau thời điểm restore. Hãy restore riêng và reconcile.

**Chuyển mọi bản ghi về trạng thái trước đó.** Một số bản ghi đã có thay đổi nghiệp vụ hợp lệ. Chỉ sửa tập dữ liệu được xác định bằng bằng chứng.

**Xóa event hoặc transaction để che lỗi.** Lịch sử cần được bảo toàn. Dùng event điều chỉnh hoặc compensating transaction.

**Retry compensation mà không có idempotency.** Có thể hoàn tiền, gửi thông báo hoặc tạo bút toán nhiều lần. Dùng khóa chống trùng và trạng thái xử lý.

**Rollback code cũ sau khi schema đã contract.** Code cũ có thể không còn chạy được. Giữ rollback window và tách contract thành thay đổi riêng.

**Chỉ kiểm tra deployment health.** Dịch vụ có thể xanh nhưng dữ liệu, payment hoặc trạng thái đơn vẫn sai. Kiểm tra hành trình và đối soát.

**Không lưu old value hoặc mapping.** Khi cần sửa, nhóm không biết trạng thái trước đó. Lưu dấu vết phù hợp trước khi biến đổi.

**Cho operator tự quyết định mở rộng phạm vi sửa dữ liệu.** Thay đổi ngoài dry-run có thể làm tăng blast radius. Dừng và xin xác nhận lại.

## 29. Tiêu chí hoàn tất phân biệt rollback ứng dụng và đảo ngược dữ liệu

Bước đánh giá có thể được xem là hoàn tất khi:

- Kế hoạch phát hành định nghĩa riêng application rollback, data rollback, forward fix, compensation và restore.
- Phiên bản ứng dụng cũ/mới và schema tương ứng có ma trận tương thích.
- Migration có phân loại khả năng đảo ngược, tác động, thời gian và điều kiện dừng.
- Thay đổi dữ liệu có owner, source of truth, phạm vi, change ID và bằng chứng trước/sau.
- Dữ liệu mới hợp lệ phát sinh sau thay đổi được nhận diện và bảo toàn.
- Side effect bên ngoài có idempotency, reconciliation hoặc compensating transaction phù hợp.
- PITR/restore có kế hoạch merge và đối soát thay vì ghi đè mù quáng.
- Data correction có dry-run, giới hạn batch, transaction/concurrency control và phê duyệt.
- Runbook chỉ rõ trigger, thứ tự, quyền, điều kiện dừng, escalation và cách xác minh.
- Sau rollback hoặc correction, nhóm kiểm tra cả dữ liệu, event, dependency, SLI và hành trình nghiệp vụ.
- Rủi ro không thể đảo ngược có biện pháp giảm thiểu và người có thẩm quyền chấp nhận.

Khi nhóm có thể chứng minh phiên bản ứng dụng nào đang chạy, dữ liệu đã thay đổi ra sao, điều gì có thể đảo ngược, điều gì cần bù trừ hoặc phục hồi và cách bảo toàn các giao dịch hợp lệ, kế hoạch rollback mới đủ tin cậy để hỗ trợ quyết định production trong ORR.

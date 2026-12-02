# Mô phỏng hai phiên bản sử dụng chung dữ liệu trong giai đoạn chuyển tiếp

Trong một lần phát hành kiểu rolling hoặc canary, phiên bản cũ và phiên bản mới thường cùng hoạt động trong một khoảng thời gian. Chúng có thể cùng nhận request, đọc và ghi vào một database, phát message vào cùng broker hoặc dùng chung cache. Nếu hai phiên bản hiểu dữ liệu khác nhau, quá trình chuyển tiếp có thể làm mất dữ liệu, ghi đè giá trị, tạo bản ghi trùng hoặc khiến rollback không còn an toàn.

Bài thực hành tổng hợp này mô phỏng một dịch vụ đặt hàng có hai phiên bản cùng sử dụng database trong giai đoạn chuyển tiếp. Người học thiết kế thay đổi schema theo hướng tương thích ngược và xuôi, triển khai phiên bản mới theo từng bước, quan sát hành vi khi hai phiên bản cùng chạy, thử lỗi có kiểm soát và quyết định rollback hay roll-forward dựa trên bằng chứng.

Mục tiêu không chỉ là đưa phiên bản mới lên môi trường. Người học cần chứng minh rằng dữ liệu vẫn nhất quán khi cả hai phiên bản cùng hoạt động, traffic có thể chuyển đổi an toàn, và hệ thống có phương án phục hồi khi một giai đoạn thất bại.

## 1. Mục tiêu thực hành

Sau bài thực hành, người học có thể:

- Mô tả rủi ro khi hai phiên bản ứng dụng cùng đọc và ghi một nguồn dữ liệu.
- Thiết kế schema change theo mô hình expand–migrate–contract.
- Giữ tương thích giữa phiên bản cũ và mới trong thời gian rollout.
- Phân biệt deploy code, bật tính năng và chuyển traffic.
- Dùng migration version, checkpoint và idempotency để kiểm soát tác động lặp.
- Triển khai rolling hoặc canary rollout với health gate.
- Theo dõi dữ liệu, error rate, latency và hành vi nghiệp vụ theo release.
- Diễn tập rollback khi schema vẫn tương thích với phiên bản cũ.
- Nhận diện thời điểm rollback không còn an toàn và cần roll-forward hoặc phục hồi dữ liệu.
- Lập bằng chứng và timeline cho quyết định phát hành.

## 2. Bối cảnh mô phỏng

Một dịch vụ có tên order-api đang chạy phiên bản 1.4.0. Dịch vụ lưu đơn hàng trong database PostgreSQL và phát sự kiện OrderCreated cho worker xử lý hóa đơn. Nhóm muốn phát hành phiên bản 1.5.0, bổ sung khả năng lưu trạng thái xác nhận thanh toán và chuẩn hóa cách lưu địa chỉ giao hàng.

Phiên bản 1.4.0 đang sử dụng các trường:

~~~text
orders
  id
  customer_id
  address_text
  total_amount
  status
  created_at
~~~

Phiên bản 1.5.0 muốn dùng cấu trúc địa chỉ tách trường và một trạng thái thanh toán riêng:

~~~text
orders
  id
  customer_id
  address_text
  address_line
  city
  postal_code
  total_amount
  status
  payment_status
  created_at
~~~

Trong thời gian chuyển tiếp, phiên bản 1.4.0 và 1.5.0 cùng truy cập một database. Phiên bản cũ chỉ biết address_text; phiên bản mới cần đọc các cột địa chỉ mới nhưng vẫn phải phục vụ request trong lúc dữ liệu cũ chưa được backfill hoàn tất.

## 3. Kiến trúc và phạm vi mô phỏng

Môi trường thực hành gồm:

- **Gateway/load balancer:** định tuyến request đến các instance của order-api.
- **order-api v1.4.0:** phiên bản ổn định hiện tại.
- **order-api v1.5.0:** phiên bản mới có thay đổi cách đọc/ghi dữ liệu.
- **PostgreSQL:** database dùng chung cho cả hai phiên bản.
- **Message broker:** nhận sự kiện OrderCreated.
- **billing-worker:** tiêu thụ sự kiện và tạo bản ghi hóa đơn.
- **Metrics/logging:** ghi release ID, version, request ID và kết quả nghiệp vụ.

Luồng chính:

~~~text
                   +------------------+
Client ----------> | Gateway / Router |
                   +---------+--------+
                             |
                    traffic split
                       /         \
                      v           v
             +-------------+ +-------------+
             | order-api   | | order-api   |
             | v1.4.0      | | v1.5.0      |
             +------+------+ +------+------+
                    \               /
                     \             /
                      v           v
                    +---------------+
                    | Shared DB     |
                    | PostgreSQL    |
                    +-------+-------+
                            |
                     OrderCreated
                            |
                            v
                    +---------------+
                    | Billing worker|
                    +---------------+
~~~

Đây là sơ đồ logic. Người học có thể dùng container, Kubernetes hoặc môi trường mô phỏng tương đương. Không yêu cầu một nhà cung cấp cloud cụ thể.

## 4. Các giả định và giới hạn an toàn

Để tập trung vào khả năng tương thích dữ liệu, bài thực hành dùng các giả định:

- Cả hai phiên bản đều dùng cùng database và cùng bảng orders.
- Không xóa hoặc đổi tên cột cũ trong giai đoạn rollout.
- address_text tiếp tục được giữ để phiên bản 1.4.0 hoạt động.
- Phiên bản 1.5.0 có thể đọc dữ liệu cũ và dữ liệu mới.
- Migration được quản lý bằng version và chỉ có một migration runner hoạt động tại một thời điểm.
- Worker có thể nhận message nhiều lần nên phải xử lý idempotent.
- Mọi thao tác tạo đơn thử nghiệm dùng một test run ID hoặc idempotency key ổn định.
- Dữ liệu dùng trong lab là dữ liệu giả lập, không phải dữ liệu khách hàng thật.

Không chạy migration phá hủy, xóa dữ liệu hoặc thử nghiệm fault injection trên production. Mọi bước có thể làm thay đổi dữ liệu phải được thực hiện trong môi trường lab có thể khôi phục.

## 5. Hợp đồng dữ liệu giữa hai phiên bản

Trước khi viết migration, lập bảng tương thích:

| Thành phần | v1.4.0 | v1.5.0 trong giai đoạn chuyển tiếp |
|---|---|---|
| Đọc địa chỉ | Đọc address_text | Đọc cột mới nếu đủ dữ liệu, nếu không fallback sang address_text |
| Ghi địa chỉ | Ghi address_text | Ghi cột mới và duy trì address_text |
| Đọc payment status | Không dùng | Đọc payment_status, xử lý giá trị mặc định cho dữ liệu cũ |
| Ghi payment status | Không ghi | Ghi trạng thái theo quy tắc nghiệp vụ |
| Event OrderCreated | Payload cũ | Duy trì field cũ hoặc phát payload tương thích |

Hợp đồng này giúp phiên bản cũ không bị lỗi khi phiên bản mới thêm dữ liệu. Nó cũng giúp phiên bản mới xử lý các bản ghi chưa được backfill.

Một nguyên tắc quan trọng: trong giai đoạn cả hai phiên bản cùng chạy, mọi thay đổi schema và payload phải tương thích với consumer còn hoạt động. Nếu v1.5.0 ghi dữ liệu mà v1.4.0 không thể đọc, rollback về v1.4.0 có thể thất bại dù image cũ vẫn triển khai thành công.

## 6. Thiết kế migration theo expand–migrate–contract

Chia thay đổi thành ba pha:

**Expand:** thêm cột mới có thể tồn tại song song với cột cũ. Không xóa hoặc đổi tên address_text. Cột mới nên cho phép NULL trong giai đoạn đầu hoặc có default tương thích với dữ liệu cũ.

**Migrate:** backfill dữ liệu cũ sang cột mới theo batch, sau đó triển khai mã mới có khả năng đọc cả hai định dạng và ghi theo quy tắc tương thích. Theo dõi số bản ghi chưa backfill và lỗi dữ liệu.

**Contract:** chỉ sau khi không còn instance cũ, mọi consumer đã chuyển sang hợp đồng mới, dữ liệu được xác minh đầy đủ và cửa sổ rollback đã đóng, nhóm mới xem xét bỏ cột cũ trong một release riêng.

Không gộp cả ba pha vào một migration duy nhất. Nếu thêm cột, chuyển dữ liệu và xóa cột cũ trong cùng thời điểm, phiên bản cũ đang chạy có thể lập tức mất khả năng đọc/ghi.

## 7. Pha Expand: thêm cấu trúc mới mà không phá phiên bản cũ

Migration expand có thể thêm các cột:

~~~sql
ALTER TABLE orders
  ADD COLUMN address_line text,
  ADD COLUMN city text,
  ADD COLUMN postal_code text,
  ADD COLUMN payment_status text;
~~~

Đây là ví dụ SQL minh họa. Cần xác minh hành vi DDL, lock và thời gian thực thi trên đúng phiên bản PostgreSQL, kích thước bảng và môi trường lab. Không thêm constraint nặng hoặc default có thể gây rewrite bảng mà không đánh giá tác động.

Sau khi expand:

- v1.4.0 vẫn đọc/ghi address_text.
- v1.5.0 chưa được giả định rằng các cột mới đã có dữ liệu.
- Không bật logic chỉ đọc cột mới trước khi backfill và fallback được kiểm thử.
- Migration version được ghi nhận sau khi xác minh hậu điều kiện.

Kiểm tra schema bằng catalog hoặc migration tool, không chỉ dựa vào exit code của lệnh migration.

## 8. Pha Migrate: backfill dữ liệu theo batch

Backfill chuyển dữ liệu từ address_text sang các cột mới. Trong thực tế, việc phân tích chuỗi địa chỉ có thể không hoàn hảo; bài lab có thể dùng dữ liệu có định dạng rõ để tập trung vào quy trình.

Một batch cần:

- Chọn tập bản ghi có định danh ổn định.
- Chỉ cập nhật bản ghi chưa được backfill hoặc có version chưa xử lý.
- Ghi checkpoint sau khi batch commit.
- Có thể chạy lại mà không tạo dữ liệu trùng.
- Theo dõi số bản ghi thành công, thất bại và còn lại.
- Tránh giữ transaction quá lâu.

Ví dụ minh họa cho dữ liệu đã chuẩn hóa trước:

~~~sql
UPDATE orders
SET address_line = parsed_address_line,
    city = parsed_city,
    postal_code = parsed_postal_code
WHERE address_line IS NULL;
~~~

Các cột parsed_address_line, parsed_city và parsed_postal_code ở đây đại diện cho giá trị đã được phân tích bởi bước chuẩn bị dữ liệu; chúng không phải cột mặc định của bảng. Cần xác định cách xử lý địa chỉ không thể phân tích và không được tự điền giá trị sai chỉ để đạt số lượng backfill bằng 100%.

Backfill có thể chạy đồng thời với request mới. Vì vậy, cần xác định ai sở hữu các field mới, cách tránh ghi đè cập nhật mới hơn và cách xử lý bản ghi được tạo trong lúc backfill đang chạy.

## 9. Quy tắc dual-write trong giai đoạn tương thích

Nếu v1.5.0 ghi cả cột mới và cột cũ, cần xác định thứ tự và tính nguyên tử. Khi cả hai dạng địa chỉ đại diện cùng một giá trị, việc cập nhật chúng nên nằm trong cùng transaction để không tạo trạng thái lệch.

Một quy tắc ghi có thể là:

1. Nhận địa chỉ chuẩn hóa từ request.
2. Ghi address_line, city, postal_code.
3. Tạo chuỗi tương thích và ghi address_text.
4. Commit trong cùng transaction.

Nếu ghi cột mới thành công nhưng ghi cột cũ thất bại, transaction cần rollback cả hai. Nếu hai thao tác nằm ở hai hệ thống khác nhau, cần workflow hoặc outbox phù hợp.

Dual-write có thể làm tăng độ phức tạp và tạo hai nguồn dữ liệu. Cần xác định nguồn nào là chuẩn trong từng pha và thời điểm ngừng ghi dạng cũ. Không duy trì dual-write vô thời hạn.

## 10. Quy tắc đọc tương thích giữa v1.4.0 và v1.5.0

Trong giai đoạn chuyển tiếp, v1.5.0 nên có logic đọc fallback:

~~~text
if address_line, city and postal_code are complete:
    use normalized address fields
else:
    parse or use address_text fallback
~~~

Nếu phiên bản mới đọc cột mới mà dữ liệu chưa backfill, người dùng có thể nhận địa chỉ rỗng. Nếu v1.4.0 tiếp tục đọc cột cũ, v1.5.0 phải duy trì cột đó cho đến khi v1.4.0 không còn hoạt động và cửa sổ rollback đã đóng.

Đối với payment_status, các bản ghi cũ cần có cách diễn giải rõ ràng. Có thể dùng giá trị mặc định mang nghĩa unknown hoặc suy ra từ trạng thái giao dịch hiện có nếu có bằng chứng. Không được tự giả định tất cả đơn cũ đều đã thanh toán.

## 11. Triển khai v1.5.0 theo canary hoặc rolling

Sau khi expand schema và xác minh backfill đạt điều kiện tối thiểu, triển khai v1.5.0 theo từng bước:

1. Xác minh artifact digest, config và migration version.
2. Deploy v1.5.0 với một replica hoặc tỷ lệ traffic nhỏ.
3. Chờ startup và readiness.
4. Chạy smoke test đọc/ghi đơn hàng bằng dữ liệu giả.
5. So sánh error rate, latency, database errors và tỷ lệ địa chỉ fallback.
6. Tăng traffic theo các bước đã định nếu guardrail đạt.
7. Theo dõi cả v1.4.0 và v1.5.0 trong thời gian cùng chạy.
8. Chỉ hoàn tất rollout khi toàn bộ instance mới đạt health và nghiệp vụ.

Trong rolling update, hai phiên bản có thể cùng nhận request dù traffic không được chia tỷ lệ rõ ràng. Trong canary, routing có thể giới hạn phần request đến phiên bản mới. Dù dùng chiến lược nào, cả hai phiên bản đều phải tương thích với schema chung trong cửa sổ chuyển tiếp.

## 12. Dữ liệu ghi đồng thời và xử lý xung đột

Khi hai phiên bản cùng ghi một đơn hàng, cần xem xét:

- v1.4.0 cập nhật address_text sau khi v1.5.0 đã chuẩn hóa địa chỉ.
- v1.5.0 cập nhật payment_status trong khi v1.4.0 thay đổi status.
- Backfill đọc giá trị cũ rồi ghi đè thay đổi vừa đến từ request mới.
- Hai request đồng thời cập nhật cùng bản ghi.

Có thể dùng transaction, optimistic locking với version column, điều kiện cập nhật theo updated_at hoặc khóa theo nghiệp vụ phù hợp. Không nên dùng last-write-wins một cách vô điều kiện nếu hai cập nhật có ý nghĩa khác nhau.

Ví dụ, backfill chỉ nên cập nhật các bản ghi còn ở trạng thái chưa xử lý và không ghi đè một giá trị đã được v1.5.0 cập nhật sau đó. Mỗi quy tắc cần được kiểm thử với hai thao tác xen kẽ, không chỉ với một request tuần tự.

## 13. Message và consumer tương thích giữa hai phiên bản

Order API phát OrderCreated cho billing-worker. Nếu v1.5.0 đổi tên field hoặc thay kiểu dữ liệu trong event, worker cũ có thể lỗi dù database vẫn đúng.

Trong giai đoạn chuyển tiếp:

- Giữ field cũ hoặc phát payload tương thích.
- Thêm field mới theo cách consumer cũ có thể bỏ qua.
- Version hóa event khi thay đổi hợp đồng lớn.
- Consumer kiểm tra field bắt buộc và xử lý giá trị chưa biết có chủ đích.
- Dùng message ID hoặc operation ID để deduplicate.
- Chỉ ack sau khi tác động nghiệp vụ đã commit.

Nếu có nhiều consumer, cần biết phiên bản nào đang chạy trước khi loại bỏ field cũ. Việc đổi API database không thể được xem tách rời khỏi message schema và các hệ thống downstream.

## 14. Feature flag tách deploy khỏi activation

Phiên bản 1.5.0 có thể được deploy nhưng chưa bật logic địa chỉ mới cho toàn bộ người dùng. Feature flag giúp tách việc đưa code lên môi trường khỏi thời điểm kích hoạt hành vi.

Một chiến lược:

1. Deploy v1.5.0 với feature flag tắt.
2. Xác minh process, probe và dependency.
3. Bật cho internal cohort hoặc test tenant.
4. Quan sát dữ liệu và metrics theo cohort.
5. Mở rộng dần nếu không có regression.
6. Tắt flag nếu logic mới gây lỗi nhưng giữ code để điều tra.
7. Sau khi ổn định, loại bỏ flag và code tương thích cũ theo một thay đổi riêng.

Feature flag không thay thế schema compatibility. Nếu code mới ghi dữ liệu mà code cũ không hiểu, tắt flag sau đó không xóa các dữ liệu đã ghi. Cần thiết kế hợp đồng dữ liệu trước khi cho phép ghi theo định dạng mới.

## 15. Quan sát chuyển tiếp bằng metric theo version

Không chỉ xem metric tổng của service. Cần phân biệt hành vi của từng phiên bản:

- Request count theo version và cohort.
- Error rate và latency p50/p95/p99 theo version.
- Tỷ lệ request fallback đọc address_text.
- Số bản ghi còn thiếu field mới.
- Số lỗi dual-write hoặc transaction rollback.
- Số message bị retry hoặc đưa vào dead-letter.
- Queue lag và thời gian xử lý billing.
- Database lock wait, query latency và connection usage.
- Số replica Ready và restart theo version.

Log nên mang release ID, version, request ID và order ID dạng không nhạy cảm. Tránh đưa dữ liệu cá nhân hoặc địa chỉ đầy đủ vào metric label vì cardinality và quyền riêng tư.

Dashboard cần cho biết v1.4.0 còn nhận traffic hay không, v1.5.0 đang xử lý bao nhiêu request, và các field mới đã được backfill đến mức nào. Đây là bằng chứng để quyết định có thể loại bỏ phiên bản cũ hay chưa.

## 16. Guardrail và điều kiện dừng rollout

Trước khi bắt đầu, định nghĩa guardrail cụ thể. Ví dụ trong lab:

| Tín hiệu | Điều kiện tiếp tục | Điều kiện dừng |
|---|---|---|
| Readiness v1.5.0 | Replica mới Ready trong deadline | Pod liên tục không Ready |
| Error rate | Không tăng đáng kể so với baseline | Vượt ngưỡng đã đặt trong cửa sổ quan sát |
| Đọc địa chỉ | Không có bản ghi trả địa chỉ rỗng | Tỷ lệ lỗi đọc vượt ngưỡng |
| Dual-write | Không có sai khác sau kiểm tra | Có bản ghi cũ/mới không nhất quán |
| Billing event | Consumer xử lý ổn định | Duplicate hoặc message loss |
| Database | Lock wait và latency trong ngưỡng | Query/lock gây suy giảm dịch vụ |

Ngưỡng trong lab phải được lựa chọn theo dữ liệu thử và không được xem là tiêu chuẩn chung cho mọi production. Dừng rollout có thể có nghĩa là giữ traffic ở mức hiện tại, tắt feature flag hoặc chuyển traffic về phiên bản ổn định.

## 17. Diễn tập rollback khi hai phiên bản cùng dùng database

Giả lập v1.5.0 có lỗi: một tỷ lệ request tạo đơn ghi địa chỉ chuẩn hóa không đầy đủ. Nhóm cần:

1. Dừng tăng traffic vào v1.5.0.
2. Tắt feature flag nếu lỗi thuộc logic được điều khiển bởi flag.
3. Kiểm tra v1.4.0 có thể đọc các bản ghi đã được v1.5.0 tạo hoặc cập nhật không.
4. Xác minh address_text vẫn được duy trì và payment status không làm thay đổi ý nghĩa của status.
5. Chọn rollback bằng thay artifact hoặc chuyển traffic về nhóm v1.4.0.
6. Theo dõi error rate, latency, số đơn tạo thành công và billing queue.
7. Đối soát các đơn có địa chỉ không đầy đủ.
8. Ghi lại release ID, dữ liệu bị ảnh hưởng và quyết định phục hồi.

Nếu v1.5.0 đã ghi dữ liệu mà v1.4.0 không thể đọc, không được tự động chuyển toàn bộ traffic về v1.4.0. Cần giữ hệ thống ở trạng thái kiểm soát, sửa dữ liệu hoặc triển khai forward fix có khả năng đọc cả hai định dạng.

## 18. Khi rollback không còn an toàn: chọn roll-forward

Rollback ứng dụng chỉ phù hợp khi phiên bản cũ tương thích với trạng thái dữ liệu hiện tại. Nếu schema đã bị contract, dữ liệu đã chuyển sang định dạng mới không thể đọc ngược hoặc event mới đã được consumer xử lý theo hợp đồng không tương thích, rollback có thể gây lỗi thứ cấp.

Trong trường hợp đó:

- Dừng mở rộng thay đổi và giới hạn traffic vào logic lỗi.
- Giữ dữ liệu gốc và bằng chứng để đối soát.
- Triển khai bản sửa có khả năng đọc cả định dạng cũ và mới.
- Sửa hoặc backfill các bản ghi sai theo batch có checkpoint.
- Chạy kiểm tra tính nhất quán trước khi mở rộng traffic.
- Chỉ contract schema sau khi không còn consumer cũ và cửa sổ rollback đã đóng.

Roll-forward không có nghĩa tiếp tục phát hành bất chấp rủi ro. Nó là một thay đổi phục hồi có kiểm soát khi trạng thái hiện tại không thể quay lại an toàn bằng artifact cũ.

## 19. Pha Contract: chỉ loại bỏ cấu trúc cũ khi đủ điều kiện

Không thực hiện contract ngay sau khi v1.5.0 đạt 100% traffic. Trước khi xóa address_text, cần xác minh:

- Không còn instance v1.4.0.
- Không còn worker hoặc job cũ đọc field cũ.
- Không còn consumer event phụ thuộc payload cũ.
- Backfill đã hoàn tất và dữ liệu đã qua kiểm tra.
- Không có request hoặc tác vụ đang chạy cần field cũ.
- Cửa sổ rollback về v1.4.0 đã đóng theo quyết định có phê duyệt.
- Backup và phương án phục hồi dữ liệu đã được xác minh.
- Dashboard không còn ghi nhận fallback hoặc truy cập field cũ.

Contract nên là một release riêng. Điều này giữ cho cửa sổ phục hồi của release trước không bị đóng quá sớm.

## 20. Kịch bản thực hành theo từng chặng

Người học thực hiện bài lab theo thứ tự:

**Chặng A – Baseline**

1. Deploy v1.4.0.
2. Tạo dữ liệu đơn hàng giả lập có địa chỉ theo định dạng cũ.
3. Ghi baseline request rate, error rate, latency và database state.
4. Xác minh billing-worker nhận và xử lý event.

**Chặng B – Expand**

5. Chạy migration thêm cột mới.
6. Kiểm tra schema và migration history.
7. Xác minh v1.4.0 vẫn tạo, đọc và cập nhật đơn bình thường.

**Chặng C – Migrate**

8. Chạy backfill theo batch.
9. Ghi checkpoint và đếm bản ghi còn thiếu.
10. Tạo thêm đơn trong khi backfill chạy để kiểm tra race condition.
11. Xác minh không có cập nhật mới bị ghi đè.

**Chặng D – Deploy và coexist**

12. Deploy v1.5.0 với feature flag tắt.
13. Kiểm tra readiness và smoke test.
14. Chuyển một phần traffic đến v1.5.0.
15. Bật feature cho cohort thử nghiệm.
16. Tạo và đọc đơn từ cả hai phiên bản.
17. Kiểm tra database, message và metrics theo version.

**Chặng E – Fault injection và rollback**

18. Mô phỏng lỗi đọc/ghi địa chỉ ở v1.5.0.
19. Dừng rollout và tắt feature flag.
20. Xác minh v1.4.0 đọc được toàn bộ dữ liệu hiện tại.
21. Chuyển traffic về v1.4.0 hoặc triển khai lại artifact cũ.
22. Kiểm tra đơn hàng, payment state, billing event và queue backlog.

**Chặng F – Hoàn tất**

23. Sửa lỗi và triển khai lại v1.5.0.
24. Xác minh không còn instance cũ.
25. Chờ hết cửa sổ rollback và kiểm tra mọi consumer.
26. Lập kế hoạch contract riêng, không xóa cột cũ trong cùng lần rollout.

## 21. Bộ dữ liệu và ca kiểm thử bắt buộc

Chuẩn bị các nhóm dữ liệu:

- Đơn hàng cũ có đủ địa chỉ trong address_text.
- Đơn hàng có địa chỉ không theo định dạng chuẩn.
- Đơn hàng mới được tạo bởi v1.4.0 trong lúc backfill.
- Đơn hàng mới được tạo bởi v1.5.0.
- Đơn có payment state chưa xác định.
- Đơn được cập nhật đồng thời từ hai request.
- Message OrderCreated được giao lại nhiều lần.

Các ca kiểm thử cần có:

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| v1.4.0 đọc bản ghi trước migration | Đọc đúng địa chỉ cũ |
| v1.4.0 ghi trong lúc backfill | Không mất cập nhật mới |
| v1.5.0 đọc bản ghi chưa backfill | Dùng fallback có kiểm soát |
| v1.5.0 ghi dual-write | Cột cũ và mới nhất quán trong transaction |
| Hai phiên bản cùng hoạt động | Không tạo lỗi do schema thiếu |
| Worker nhận message trùng | Chỉ tạo một tác động nghiệp vụ |
| Rollback về v1.4.0 | Đọc được dữ liệu đã ghi trong giai đoạn mới |
| Backfill chạy lại | Không nhân đôi hoặc ghi đè dữ liệu mới |
| Contract trước điều kiện | Gate từ chối vì còn consumer cũ |

Mỗi ca cần ghi input, thao tác, kết quả mong đợi, kết quả thực tế và bằng chứng như query, log hoặc metric.

## 22. Tiêu chí hoàn thành capstone

Bài thực hành được xem là hoàn thành khi người học chứng minh được:

- v1.4.0 hoạt động trước thay đổi.
- Migration expand không làm phiên bản cũ lỗi.
- Backfill có checkpoint, có thể chạy lại và không ghi đè cập nhật mới.
- v1.5.0 đọc được cả dữ liệu cũ và mới.
- Hai phiên bản cùng chạy và cùng ghi dữ liệu mà không vi phạm hợp đồng.
- Message và worker xử lý được redelivery mà không tạo side effect trùng.
- Traffic được tăng theo giai đoạn với guardrail có thể đo.
- Khi lỗi xảy ra, nhóm dừng rollout và phục hồi bằng phương án phù hợp.
- Sau rollback, dữ liệu được phiên bản ổn định đọc đúng và nghiệp vụ hoạt động.
- Contract chỉ được đề xuất sau khi mọi consumer cũ đã được loại bỏ và cửa sổ rollback đóng.

Không đạt tiêu chí dữ liệu nhất quán thì không được đánh dấu release thành công, dù Pod mới đều Ready.

## 23. Sản phẩm bàn giao của người học

Nộp một bộ bằng chứng gồm:

1. Sơ đồ kiến trúc và luồng request/message.
2. Bảng tương thích giữa v1.4.0 và v1.5.0.
3. Migration expand và kế hoạch backfill.
4. Quy tắc dual-write và read fallback.
5. Kế hoạch rollout, traffic gate và ngưỡng dừng.
6. Dashboard hoặc bảng metric theo version.
7. Kết quả các ca kiểm thử đồng thời và message redelivery.
8. Timeline diễn tập rollback hoặc roll-forward.
9. Bằng chứng xác minh dữ liệu trước và sau phục hồi.
10. Kế hoạch contract và điều kiện đóng cửa sổ rollback.

Mỗi bằng chứng cần ghi release ID, timestamp, môi trường và người thực hiện. Không đưa secret hoặc dữ liệu cá nhân vào tài liệu bàn giao.

## 24. Thang đánh giá

| Tiêu chí | Trọng số | Bằng chứng |
|---|---:|---|
| Phân tích hợp đồng dữ liệu | 20% | Ma trận tương thích, read/write rules |
| Migration và backfill | 20% | Expand, checkpoint, xử lý race và kiểm tra dữ liệu |
| Rollout và traffic control | 15% | Kế hoạch canary/rolling và guardrail |
| Kiểm thử hai phiên bản đồng thời | 15% | Kết quả ca kiểm thử đọc/ghi và message |
| Rollback/roll-forward | 20% | Quyết định có căn cứ và xác minh sau phục hồi |
| Observability và báo cáo | 10% | Dashboard, timeline và release metadata |

Điểm cao đòi hỏi người học giải thích được vì sao lựa chọn phục hồi an toàn trong trạng thái dữ liệu cụ thể. Chỉ trình bày lệnh deploy hoặc rollback mà không chứng minh tương thích dữ liệu chưa đáp ứng yêu cầu capstone.

## 25. Câu hỏi tự đánh giá

1. Vì sao v1.4.0 và v1.5.0 cần cùng hiểu schema trong thời gian rollout?
2. Điều gì xảy ra nếu xóa address_text ngay sau khi v1.5.0 được deploy?
3. Làm thế nào để backfill không ghi đè địa chỉ vừa được cập nhật bởi request mới?
4. Vì sao dual-write nên được thực hiện trong cùng transaction khi các field nằm trong cùng database?
5. Nếu runner timeout sau khi migration commit, cần kiểm tra bằng chứng nào trước khi retry?
6. Khi nào rollback về v1.4.0 không còn an toàn?
7. Vì sao message consumer cần idempotency dù broker có acknowledgement?
8. Những metric nào phải phân tách theo version để đánh giá canary?
9. Điều kiện nào cho phép bắt đầu contract schema?
10. Nếu phiên bản cũ không đọc được dữ liệu mới, nhóm cần cân nhắc roll-forward như thế nào?

## 26. Checklist vận hành capstone

Trước khi kết thúc bài thực hành, nhóm có thể rà soát:

- [ ] Đã ghi baseline và định danh release của phiên bản cũ.
- [ ] Đã lập ma trận tương thích schema, API và event giữa hai phiên bản.
- [ ] Pha expand giữ lại field cũ và không phá mã đang chạy.
- [ ] Backfill có batch, checkpoint, điều kiện cập nhật và xử lý bản ghi lỗi.
- [ ] Dual-write có quy tắc nguồn chuẩn và tính nguyên tử.
- [ ] Read fallback của phiên bản mới được kiểm thử.
- [ ] Migration được serialize và trạng thái được xác minh trước retry.
- [ ] Traffic rollout có canary/rolling gate và ngưỡng dừng.
- [ ] Metrics, logs và traces phân biệt được version và release.
- [ ] Worker xử lý redelivery và side effect theo cách idempotent.
- [ ] Đã diễn tập lỗi trong khi hai phiên bản cùng hoạt động.
- [ ] Đã chứng minh phiên bản cũ đọc được dữ liệu sau giai đoạn chuyển tiếp trước khi rollback.
- [ ] Nếu rollback không an toàn, có phương án roll-forward hoặc phục hồi dữ liệu.
- [ ] Đã đối soát đơn hàng, payment state và message.
- [ ] Contract được tách thành release riêng sau khi mọi consumer cũ đã biến mất.
- [ ] Bộ bằng chứng có release ID, timestamp, kết quả và owner.

Bài capstone mô phỏng một điều kiện thường gặp trong triển khai thực tế: hai phiên bản cùng tồn tại và cùng sử dụng dữ liệu trong một cửa sổ chuyển tiếp. Thiết kế expand–migrate–contract, hợp đồng đọc/ghi tương thích, backfill có thể chạy lại, rollout theo guardrail và kiểm thử rollback giúp nhóm thay đổi ứng dụng mà không buộc dữ liệu phải chuyển đổi tức thời. Chỉ khi cả ứng dụng, database, message consumer và traffic đều được xác minh, release mới có thể được xem là hoàn tất.

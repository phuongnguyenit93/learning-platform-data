# Kiểm tra khả năng tương thích dữ liệu trước khi chạy phiên bản cũ

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, rollback ứng dụng thường được hiểu là đưa workload từ phiên bản mới về artifact đã chạy trước đó. Nhưng việc chạy lại binary cũ chỉ an toàn khi dữ liệu hiện tại vẫn nằm trong phạm vi mà phiên bản cũ có thể đọc, ghi và diễn giải đúng. Một deployment có thể rollback thành công ở cấp Kubernetes nhưng ứng dụng cũ vẫn lỗi vì schema đã thay đổi, dữ liệu mới có giá trị mà code cũ không hiểu hoặc một migration đã thay đổi ý nghĩa nghiệp vụ.

Kiểm tra khả năng tương thích dữ liệu trước rollback là quá trình xác minh rằng phiên bản đích có thể hoạt động với trạng thái dữ liệu hiện tại và các thay đổi đã xảy ra trong thời gian phiên bản mới phục vụ traffic. Việc này bao gồm schema, giá trị dữ liệu, constraint, định dạng message, cache, session, event và các side effect đã phát sinh ở hệ thống bên ngoài.

Bài học này trình bày cách xác định hợp đồng dữ liệu giữa các phiên bản, kiểm tra dữ liệu được ghi bởi phiên bản mới, thử chạy artifact cũ trên snapshot gần production, đánh giá khả năng đảo ngược migration và quyết định khi nào rollback code an toàn hoặc cần roll-forward. Trọng tâm là kiểm tra trước khi chuyển traffic, không dựa vào giả định rằng image cũ luôn tương thích với database hiện tại.

Sau bài học này, người học có thể:

- Giải thích vì sao rollback code không đồng nghĩa với rollback schema hoặc dữ liệu.
- Phân biệt backward compatibility, forward compatibility và semantic compatibility.
- Lập ma trận tương thích giữa phiên bản ứng dụng, schema và dữ liệu đã ghi.
- Xác định các thay đổi có thể làm phiên bản cũ không đọc hoặc ghi được.
- Kiểm thử artifact cũ trên snapshot phản ánh schema và dữ liệu production hiện tại.
- Đánh giá migration, event, queue, cache và side effect trước khi rollback.
- Chọn rollback, roll-forward, compatibility fix hoặc phục hồi dữ liệu theo bằng chứng.

## 1. Vì sao phải kiểm tra dữ liệu trước khi rollback?

Một phiên bản ứng dụng mới có thể thay đổi database theo nhiều cách. Nó có thể thêm cột, ghi giá trị trạng thái mới, thay đổi đơn vị lưu trữ, mã hóa dữ liệu theo key mới, phát message theo schema mới hoặc tạo side effect ở hệ thống thanh toán. Khi phiên bản cũ được khởi chạy lại, nó có thể không hiểu các thay đổi đó.

Ví dụ, phiên bản V1 chỉ biết trạng thái đơn hàng PENDING, PAID và CANCELLED. V2 bổ sung REFUND_PENDING và REFUNDED. Sau khi V2 đã ghi các trạng thái mới, V1 có thể gặp lỗi khi deserialize, trả kết quả sai hoặc thực hiện một nhánh mặc định không an toàn. Việc đổi image về V1 không làm các record mới tự biến mất.

Các dạng thất bại thường gặp:

- Code cũ truy vấn một cột đã bị đổi tên hoặc xóa.
- Insert từ code cũ thiếu cột mới đã được đặt NOT NULL.
- ORM hoặc enum parser không nhận diện giá trị mới.
- Code cũ hiểu sai đơn vị hoặc ý nghĩa của dữ liệu.
- Worker cũ đọc message có schema mới và không deserialize được.
- Cache hoặc session chứa cấu trúc mà phiên bản cũ không hiểu.
- Migration đã xóa hoặc biến đổi dữ liệu khiến không thể tái tạo trạng thái trước.
- Hệ thống ngoài đã nhận lệnh hoặc event từ phiên bản mới; rollback ứng dụng không hoàn tác side effect đó.

Rollback chỉ an toàn khi phiên bản đích có thể hoạt động đúng với trạng thái hiện tại, hoặc khi có một bước chuyển đổi dữ liệu được kiểm chứng để đưa dữ liệu về dạng tương thích.

## 2. Phân biệt rollback ứng dụng, schema và dữ liệu

Cần tách các lớp rollback vì chúng có khả năng đảo ngược và rủi ro khác nhau.

| Lớp | Điều được đưa về | Câu hỏi phải trả lời |
|---|---|---|
| Application rollback | Binary/image hoặc package cũ | Phiên bản cũ có đọc và ghi được dữ liệu hiện tại không? |
| Configuration rollback | Config revision hoặc feature flag trước | Giá trị cũ có tương thích với code và dữ liệu hiện tại không? |
| Schema rollback | Cấu trúc database trước | Có thể đảo DDL mà không mất dữ liệu hoặc khóa hệ thống không? |
| Data rollback | Giá trị record hoặc dataset trước | Có thể khôi phục đúng dữ liệu mà không làm mất giao dịch mới không? |
| Infrastructure rollback | Hạ tầng hoặc routing trước | Resource cũ còn tồn tại và tương thích với workload không? |

Một lần rollback image thường chỉ thay đổi application layer. Nếu database đã chạy migration, schema vẫn ở trạng thái mới trừ khi có thao tác riêng. Nếu V2 đã ghi dữ liệu mới, đổi image không thể tự phục hồi dữ liệu cũ.

Cũng cần phân biệt rollback với restore. Restore backup hoặc point-in-time recovery có thể đưa database về thời điểm trước nhưng thường làm mất các ghi nhận sau thời điểm đó. Nó có thể tạo chênh lệch với queue, payment provider, email, object storage và hệ thống khác đã nhận side effect.

## 3. Backward, forward và semantic compatibility

Ba khái niệm này giúp mô tả các chiều tương thích:

- **Backward compatibility:** phiên bản mới có thể đọc hoặc xử lý dữ liệu được tạo bởi phiên bản cũ.
- **Forward compatibility:** phiên bản cũ có thể bỏ qua hoặc xử lý an toàn dữ liệu do phiên bản mới tạo ra.
- **Semantic compatibility:** các phiên bản hiểu cùng một giá trị theo cùng ý nghĩa nghiệp vụ, ngay cả khi schema và kiểu dữ liệu vẫn hợp lệ.

Ví dụ, thêm một cột nullable thường có thể backward-compatible với code mới và không ảnh hưởng code cũ, nhưng điều này phụ thuộc cách truy vấn và ORM. Ngược lại, thêm enum value mới có thể phá forward compatibility nếu code cũ dùng exhaustive switch hoặc parser từ chối giá trị lạ.

Semantic compatibility đặc biệt quan trọng. Một trường amount vẫn có kiểu decimal ở cả hai phiên bản nhưng V2 đổi cách hiểu từ USD sang đơn vị tiền tệ nhỏ nhất. Code cũ có thể parse thành công nhưng hiển thị số tiền sai gấp 100 lần.

Không thể kết luận tương thích chỉ từ việc migration thành công hoặc query không lỗi. Cần kiểm tra cách ứng dụng đọc, ghi và diễn giải dữ liệu.

## 4. Lập ma trận tương thích phiên bản và trạng thái dữ liệu

Trước khi phát hành, nên ghi rõ phiên bản ứng dụng nào tương thích với từng trạng thái schema và dữ liệu. Khi rollback, dùng ma trận này để xác định phiên bản cũ còn là lựa chọn hợp lệ hay không.

| Thành phần | Trạng thái trước release | Trạng thái hiện tại sau V2 | Yêu cầu với V1 nếu rollback |
|---|---|---|---|
| Schema | Schema S1 | Schema S2 sau migration | V1 phải truy cập được S2 hoặc cần compatibility migration |
| Cột mới | Chưa có | Có cột mới | V1 không được insert/update bị constraint mới chặn |
| Enum/status | Tập giá trị cũ | Có thêm giá trị mới | V1 phải hiểu hoặc không gặp các giá trị mới |
| Dữ liệu hiện có | Định dạng D1 | Một phần hoặc toàn bộ thành D2 | V1 phải đọc được D2 hoặc có chuyển đổi ngược an toàn |
| Event/message | Schema E1 | Producer phát E2 | Consumer V1 phải xử lý E2 hoặc queue cần adapter |
| Cache/session | Cấu trúc C1 | Có thể chứa C2 | V1 phải đọc được hoặc cache cần invalidate an toàn |
| External side effect | Chưa phát sinh | Payment, notification hoặc workflow mới | Không được giả định rollback code hoàn tác side effect |

Ma trận phải bao gồm mọi thành phần còn chạy trong môi trường: API, worker, scheduled job, consumer, report, ETL, admin tool và service tích hợp. Một phiên bản web cũ có thể tương thích với database nhưng một background worker cũ lại không tương thích với message mới.

## 5. Thu thập bằng chứng về những gì phiên bản mới đã thay đổi

Trước khi đánh giá rollback, xác định chính xác release hiện tại đã làm gì. Không chỉ đọc changelog; cần xem migration, code path đã bật, log thực thi và dữ liệu thực tế.

Thu thập tối thiểu:

1. Artifact digest và version đang chạy ở từng workload.
2. Artifact đích dự kiến rollback, gồm digest và config tương ứng.
3. Migration ID, schema version và thứ tự migration đã áp dụng.
4. Feature flag hoặc release config đã bật trong khoảng thời gian đó.
5. Các field, enum, constraint và bảng mà phiên bản mới đã ghi.
6. Các message/event mới đã publish và consumer nào đã nhận.
7. Cache, session và object storage format đã thay đổi.
8. Side effect ở payment, email, webhook hoặc hệ thống bên ngoài.
9. Thời điểm và số lượng record được tạo hoặc chuyển đổi.
10. Các thao tác thủ công hoặc hotfix đã làm thay đổi dữ liệu.

Cần phân biệt khả năng code mới có thể ghi một loại dữ liệu với việc dữ liệu đó thực sự đã xuất hiện. Nếu code path chưa từng được bật và không có record mới, rủi ro có thể thấp hơn; nhưng phải chứng minh bằng log, query và telemetry thay vì giả định.

## 6. Kiểm tra schema compatibility

Schema compatibility xác minh phiên bản cũ có thể thực hiện các truy vấn và thao tác ghi trên cấu trúc database hiện tại hay không.

Các thay đổi cần chú ý:

| Thay đổi schema | Rủi ro với code cũ | Cách kiểm tra |
|---|---|---|
| Thêm cột nullable | Thường thấp, nhưng ORM/query strict có thể bị ảnh hưởng | Chạy query và insert của V1 trên schema mới |
| Thêm cột NOT NULL không có default tương thích | Insert cũ có thể thất bại | Thử insert theo đúng statement V1 |
| Đổi tên hoặc xóa cột | Query cũ có thể lỗi ngay | Kiểm tra read/write set của V1 |
| Đổi kiểu dữ liệu | Parse, cast hoặc comparison có thể sai | Test dữ liệu biên và query plan |
| Thêm constraint | Ghi từ V1 có thể bị từ chối | Chạy lại các write scenario của V1 |
| Thêm index | Thường ít ảnh hưởng logic nhưng có thể tác động lock/performance | Kiểm tra query và thời gian DDL |
| Thay đổi partition hoặc key | Có thể ảnh hưởng query và routing | Kiểm tra truy vấn, transaction và partition key |

Nên lấy migration history và schema thực tế từ database đích. Không chỉ dựa vào file migration trong repository vì có thể một môi trường đã nhận hotfix hoặc migration thủ công.

Các phép thử cần mô phỏng đúng SQL hoặc ORM behavior của phiên bản cũ. Đặc biệt, kiểm tra insert/update vì nhiều lỗi chỉ xuất hiện khi code cũ ghi record mới sau khi rollback.

## 7. Kiểm tra dữ liệu mới và semantic compatibility

Ngay cả khi schema vẫn tương thích, dữ liệu mới có thể nằm ngoài giả định của code cũ.

Các trường hợp thường gặp:

- Enum hoặc status mới.
- Null thay cho empty string hoặc ngược lại.
- Giá trị số đổi đơn vị, độ chính xác hoặc quy tắc làm tròn.
- Timestamp đổi timezone hoặc precision.
- Mã định danh đổi format hoặc collation.
- Dữ liệu đã normalize, tokenize hoặc mã hóa theo key mới.
- Record được chia thành nhiều bảng hoặc gộp từ nhiều nguồn.
- Giá trị mới làm thay đổi thứ tự chuyển trạng thái nghiệp vụ.

Cần kiểm tra cả miền giá trị và ý nghĩa của dữ liệu. Ví dụ, code cũ có thể parse REFUNDED thành string nhưng chỉ hiểu PAID và CANCELLED. Nó có thể coi trạng thái không biết là PENDING, dẫn đến hiển thị sai hoặc cho phép thao tác không hợp lệ.

Không nên ánh xạ giá trị mới về giá trị cũ chỉ để parser không lỗi nếu hai trạng thái có ý nghĩa khác nhau. Một phép chuyển đổi dữ liệu phải bảo toàn invariant nghiệp vụ và không được che mất thông tin cần thiết.

## 8. Kiểm tra producer, consumer, event và queue

Dữ liệu không chỉ nằm trong database. Ứng dụng có thể gửi event, ghi message, lưu object hoặc phát webhook mà các thành phần khác xử lý sau đó.

Cần kiểm tra:

- Producer V2 đã phát schema hoặc field mới nào.
- Consumer V1 có bỏ qua field không biết hay từ chối payload.
- Enum mới có được consumer cũ hiểu không.
- Message đang nằm trong queue có thể được xử lý sau rollback không.
- Event replay có thể tạo side effect lặp không.
- Schema registry có compatibility policy phù hợp không.
- Dead-letter queue có message mới cần adapter không.
- Mobile app hoặc external client có thể gửi payload mới đến backend cũ không.

Ví dụ, V2 publish event OrderRefunded. Consumer V1 chỉ biết OrderPaid và OrderCancelled. Sau khi rollback consumer về V1, message OrderRefunded vẫn còn trong queue. Consumer có thể fail liên tục hoặc đưa message vào dead-letter queue. Việc rollback producer không xóa các event đã publish.

Có thể dùng versioned event schema, tolerant reader, adapter hoặc tạm dừng consumer cho đến khi có phiên bản tương thích. Không được xóa queue hoặc bỏ message để làm rollout xanh nếu chưa đánh giá tác động nghiệp vụ.

## 9. Kiểm tra cache, session và dữ liệu ngoài database

Một phiên bản mới có thể thay đổi cấu trúc cache key, serialized object, session cookie hoặc file object storage. Các dữ liệu này có thể tồn tại lâu hơn deployment.

Cần xác định:

- Cache key có version prefix hay không.
- Value có định dạng mà V1 có thể deserialize không.
- Session cookie có được ký bằng key hoặc format mới không.
- Shared cache có được dùng đồng thời bởi V1 và V2 không.
- Object storage chứa manifest hoặc metadata schema mới không.
- Search index hoặc analytics table có thay đổi mapping không.
- File được tạo bởi V2 có thể được tool cũ đọc không.

Xóa cache đôi khi là phương án phục hồi hợp lệ, nhưng có thể gây cache stampede hoặc tăng tải database. Invalidate session có thể buộc người dùng đăng nhập lại. Xóa object hoặc index có thể làm mất dữ liệu. Mỗi hành động cần có phạm vi và tác động được đánh giá trước.

## 10. Kiểm thử artifact cũ trên snapshot hiện tại

Bằng chứng mạnh nhất là chạy đúng artifact cũ với schema và dữ liệu đại diện cho trạng thái hiện tại, trong môi trường cô lập.

Một quy trình kiểm thử:

1. Chọn snapshot hoặc clone database sau khi V2 đã ghi dữ liệu.
2. Giữ nguyên schema version và migration history như production.
3. Lấy artifact digest chính xác của V1.
4. Dùng config tương thích với V1 nhưng không tự động bật lại flag cũ chưa được kiểm tra.
5. Chạy startup, health check và truy vấn đọc chính.
6. Chạy write scenario an toàn trên bản clone.
7. Kiểm thử worker, queue consumer và event replay nếu có.
8. Kiểm tra business invariant và dữ liệu tạo ra.
9. So sánh kết quả với expected behavior.
10. Lưu log, test result và snapshot reference gắn với rollback plan.

Snapshot phải phản ánh các giá trị mới và trạng thái chuyển tiếp thực tế. Một database seed chỉ chứa dữ liệu cũ sẽ không phát hiện lỗi tương thích với record V2 đã ghi.

Không chạy thử write scenario trên production nếu test có thể tạo giao dịch, phát event hoặc side effect thật. Dùng clone, sandbox hoặc transaction test có cơ chế rollback đã xác minh.

## 11. Kiểm tra các luồng đọc và ghi của phiên bản cũ

Kiểm thử cần bao phủ cả read path và write path. Một ứng dụng có thể khởi động và đọc dashboard thành công nhưng lỗi khi tạo record mới vì schema đã thêm constraint.

Ma trận kiểm thử gợi ý:

| Nhóm | Scenario | Tiêu chí |
|---|---|---|
| Startup | Khởi động V1 với schema hiện tại | Không lỗi config, migration check hoặc deserialization |
| Read | Đọc record cũ và record được V2 tạo | Đọc đúng và giữ nguyên ý nghĩa |
| Write | Tạo record mới bằng V1 | Insert/update thành công với constraint hiện tại |
| Update | Cập nhật record đã được V2 chuyển đổi | Không ghi đè hoặc làm mất field mới |
| State transition | Chuyển trạng thái nghiệp vụ | Không tạo transition sai hoặc bỏ qua trạng thái |
| Background job | Chạy worker V1 | Xử lý được dữ liệu và message hiện tại |
| Retry | Retry sau timeout hoặc redelivery | Không tạo side effect trùng |
| Reporting | Chạy truy vấn báo cáo cũ | Số liệu và aggregate còn chính xác |

Nên kiểm thử theo luồng nghiệp vụ quan trọng, không chỉ theo endpoint. Với hệ thống thanh toán, cần xác minh idempotency, trạng thái giao dịch, callback và đối soát. Với hệ thống đơn hàng, cần xác minh tồn kho, fulfillment và trạng thái hoàn tiền.

## 12. Đánh giá migration có thể đảo ngược hay không

Migration có thể chia thành ba nhóm:

- **Reversible:** có phép chuyển đổi ngược bảo toàn dữ liệu trong điều kiện đã xác định.
- **Conditionally reversible:** chỉ đảo ngược được nếu chưa có loại dữ liệu hoặc side effect nhất định.
- **Irreversible:** thông tin cũ đã bị xóa hoặc biến đổi không thể tái tạo đầy đủ.

Ví dụ:

| Migration | Khả năng đảo ngược | Điều kiện/rủi ro |
|---|---|---|
| Thêm cột nullable | Thường dễ | V1 phải bỏ qua cột mới; không xóa dữ liệu cần giữ |
| Thêm index | Thường dễ | DDL drop index có thể cần lock hoặc thời gian |
| Thêm enum value | Có điều kiện | Không thể drop value nếu record đang dùng nó |
| Rename column | Có điều kiện | Cần giữ alias hoặc copy dữ liệu trong giai đoạn chuyển tiếp |
| Drop column | Thường không thể đảo trực tiếp | Cần backup hoặc dữ liệu nguồn khác |
| Chuyển đơn vị/rounding | Có thể mất thông tin | Không đảo chính xác nếu đã làm tròn |
| Mã hóa bằng key mới | Có điều kiện | Cần giữ key cũ hoặc có quy trình re-encrypt |
| Gộp nhiều record | Có thể mất quan hệ | Cần mapping đầy đủ để tách lại |

Migration script có down migration không chứng minh dữ liệu có thể đảo ngược. Một lệnh ADD COLUMN có thể có down migration DROP COLUMN, nhưng nếu V2 đã ghi dữ liệu có giá trị trong cột mới thì chạy down sẽ xóa dữ liệu đó.

Trước rollback, cần kiểm tra down migration có thực sự bảo toàn dữ liệu hay chỉ đưa schema về hình dạng cũ.

## 13. Kiểm tra feature flag và config rollback

Feature flag có thể tắt code path mới, nhưng không tự chuyển dữ liệu đã được ghi về dạng cũ. Cần phân biệt flag điều khiển hành vi với migration đã thay đổi trạng thái lưu trữ.

Kiểm tra:

- Flag mới đã bật cho cohort nào và trong bao lâu.
- Code path mới đã ghi loại dữ liệu nào.
- Tắt flag có ngăn các write mới hay chỉ ẩn giao diện.
- Config cũ có chứa endpoint, enum hoặc format mà V1 không hiểu không.
- Flag service có cache nên một số instance còn dùng trạng thái mới không.
- Có thể tắt writer mới trước khi rollback app không.
- Có thể giữ reader tương thích trong khi writer chuyển về chế độ cũ không.

Nếu flag điều khiển dual-write, cần xác định thứ tự tắt. Tắt dual-write quá sớm có thể khiến dữ liệu cũ không còn được cập nhật trong khi V1 vẫn cần đọc. Nếu flag điều khiển trạng thái thanh toán, việc tắt không được làm mất khả năng đối soát các giao dịch đã bắt đầu.

Config rollback cũng cần được thử cùng artifact cũ. Một config revision cũ có thể trỏ đến secret đã thu hồi hoặc endpoint đã bị xóa.

## 14. Quy trình preflight trước khi quyết định rollback

Một preflight có cấu trúc giúp tránh rollback theo cảm tính.

1. **Xác định target:** ghi rõ artifact digest, version, config revision và workload sẽ quay về.
2. **Xác định trạng thái hiện tại:** schema version, migration đã chạy, dữ liệu mới và feature flag.
3. **Inventory consumer:** API, worker, scheduler, queue consumer, report và client ngoài.
4. **Lập read/write map:** field, bảng, enum, event và object format mà V1 sử dụng.
5. **Kiểm tra schema:** query và write của V1 có chạy trên schema hiện tại không.
6. **Kiểm tra data domain:** có giá trị mới hoặc semantic change mà V1 không hiểu không.
7. **Kiểm tra side effect:** payment, webhook, notification, event và tác vụ nền đã phát sinh.
8. **Chạy compatibility test:** dùng artifact V1 trên snapshot dữ liệu hiện tại.
9. **Đánh giá phục hồi:** xác định cần compatibility adapter, data transform, restore hay roll-forward.
10. **Đặt gate:** chỉ rollback khi tất cả điều kiện bắt buộc đạt và owner dữ liệu xác nhận.

Nếu thiếu bằng chứng về một thành phần quan trọng, đánh dấu kết quả là chưa xác định. Không coi việc thiếu log hoặc không tìm thấy record là bằng chứng chắc chắn rằng dữ liệu mới chưa được ghi.

## 15. Quyết định rollback, compatibility fix hay roll-forward

Không phải mọi lỗi đều nên xử lý bằng cách chạy lại phiên bản cũ. Quyết định cần cân nhắc mức độ sự cố, trạng thái dữ liệu và khả năng tương thích.

| Tình huống | Hành động thường phù hợp | Điều kiện |
|---|---|---|
| V2 lỗi nhưng chưa ghi dữ liệu mới và schema vẫn tương thích | Rollback V1 | Compatibility test đạt |
| V2 đã ghi dữ liệu mới nhưng V1 hiểu được | Rollback có kiểm soát | Read/write và business tests đạt |
| V1 không hiểu enum hoặc format mới | Roll-forward hoặc adapter | Không thể chuyển traffic an toàn sang V1 |
| Schema bị drop/rename khiến V1 query lỗi | Roll-forward hoặc compatibility migration | Khôi phục cấu trúc an toàn trước khi chạy V1 |
| Dữ liệu bị biến đổi mất thông tin | Restore/PITR hoặc business repair có kiểm soát | Đánh giá mất ghi nhận và side effect |
| Lỗi chỉ nằm trong một feature path | Disable flag hoặc compatibility fix | Các luồng còn lại hoạt động ổn định |
| Artifact mới lỗi nhưng schema expand tương thích | Rollback code, giữ schema mới | V1 đã được thử trên schema hiện tại |

**Roll-forward** thường là lựa chọn tốt hơn khi dữ liệu mới không thể chuyển ngược một cách bảo toàn ý nghĩa. Có thể phát hành một phiên bản sửa lỗi tương thích với schema hiện tại thay vì ép database quay lại trạng thái cũ.

## 16. Ví dụ: rollback Orders API sau khi thêm trạng thái hoàn tiền

Giả sử V1 của Orders API chỉ hỗ trợ các trạng thái PENDING, PAID và CANCELLED. V2 bổ sung REFUND_PENDING và REFUNDED. V2 đã được triển khai và một số giao dịch thực tế đã đi qua luồng hoàn tiền.

**Bước 1 — Xác định target:** artifact V1 có digest đã lưu trong release record. Nhóm xác định V1 dùng enum cố định và có nhánh xử lý mặc định cho trạng thái không nhận diện.

**Bước 2 — Kiểm tra dữ liệu:** truy vấn database để đếm các record có trạng thái mới:

~~~sql
SELECT status, COUNT(*)
FROM orders
GROUP BY status
ORDER BY status;
~~~

Kết quả cho thấy có order đang ở REFUND_PENDING và REFUNDED. Điều này chứng minh V2 đã ghi dữ liệu mà V1 chưa biết.

**Bước 3 — Kiểm tra ngữ nghĩa:** không thể ánh xạ REFUNDED thành CANCELLED vì hai trạng thái khác nhau về tiền đã hoàn và lịch sử giao dịch. Ánh xạ sai có thể làm báo cáo và xử lý hỗ trợ khách hàng không chính xác.

**Bước 4 — Kiểm thử V1:** chạy V1 trên snapshot hiện tại. Test cho thấy API đọc order có trạng thái mới trả lỗi và worker V1 không xử lý được event OrderRefunded.

**Bước 5 — Quyết định:** rollback trực tiếp về V1 không đạt compatibility gate. Nhóm giữ traffic ở phiên bản có khả năng xử lý trạng thái hoàn tiền hoặc triển khai một compatibility release đã được kiểm thử. Nếu lỗi nằm trong một phần chức năng, có thể tắt feature path mới sau khi bảo đảm các giao dịch đang dở vẫn được đối soát.

**Bước 6 — Xác minh:** kiểm tra API, worker, queue lag, payment reconciliation và các business invariant. Ghi quyết định không rollback V1 cùng bằng chứng về dữ liệu mới.

Ví dụ này cho thấy số lượng record dùng trạng thái mới là bằng chứng quan trọng. Chỉ cần một record có ý nghĩa nghiệp vụ mà V1 không hiểu cũng có thể khiến rollback không an toàn.

## 17. Phục hồi dữ liệu, backup và point-in-time recovery

Nếu dữ liệu hiện tại không tương thích và không có chuyển đổi ngược an toàn, có thể cân nhắc restore hoặc point-in-time recovery (PITR). Đây là thao tác có tác động lớn vì database có thể quay về thời điểm trước khi một số giao dịch hợp lệ được ghi.

Trước khi restore, cần trả lời:

- Thời điểm phục hồi nào được chọn và vì sao?
- Những giao dịch nào sẽ mất nếu quay về thời điểm đó?
- Event, queue và external system đã xử lý sau thời điểm đó ra sao?
- Có thể replay event an toàn để tái tạo trạng thái không?
- Có cần đối soát payment, email, webhook hoặc inventory không?
- Có thể restore vào môi trường mới để xác minh trước khi cutover không?
- Có kế hoạch chuyển traffic, giữ bản database hiện tại và quay lại nếu restore thất bại không?

Backup chỉ có giá trị khi đã kiểm tra khả năng restore. PITR không phải phép undo chính xác cho một migration nếu dữ liệu ngoài database đã thay đổi. Cần có kế hoạch reconcile giữa database và các hệ thống phụ thuộc.

Không restore production chỉ để làm cho schema giống phiên bản cũ khi chưa đánh giá mất dữ liệu và side effect. Với nhiều hệ thống, roll-forward hoặc compatibility release có thể giữ được nhiều giao dịch hợp lệ hơn.

## 18. Quan sát và bằng chứng compatibility

Compatibility gate cần dựa trên bằng chứng có thể kiểm tra lại. Một report trước rollback nên lưu:

- Artifact digest và version đích.
- Schema version và migration ID hiện tại.
- Danh sách thay đổi schema/data của release mới.
- Số lượng record chứa giá trị mới hoặc chưa chuyển đổi.
- Kết quả kiểm tra query/read/write của phiên bản cũ.
- Kết quả test worker, event consumer, queue và cache.
- Business invariant và reconciliation result.
- Kết quả thử nghiệm trên snapshot.
- Side effect đã phát sinh và trạng thái xử lý.
- Quyết định rollback/roll-forward, approver và lý do.

Các tín hiệu vận hành hữu ích:

| Tín hiệu | Ý nghĩa |
|---|---|
| Schema version | Database hiện đang ở migration level nào |
| Unsupported value count | Có record chứa enum/format phiên bản cũ không hiểu |
| Legacy read/write test | Phiên bản cũ có thể đọc và ghi không |
| Backfill/reconciliation status | Dữ liệu chuyển đổi đã đầy đủ chưa |
| Queue schema/consumer errors | Consumer cũ có xử lý được message hiện tại không |
| Cache/session decode errors | Dữ liệu ngoài DB có tương thích không |
| Business invariant failures | Rollback có làm sai trạng thái nghiệp vụ không |
| External side-effect reconciliation | Hệ thống ngoài có đồng bộ với trạng thái dữ liệu không |

Một dashboard chỉ báo deployment cũ đã Ready là chưa đủ. Cần theo dõi lỗi đọc/ghi, lỗi deserialize, queue lag, business transaction và dữ liệu được tạo sau rollback.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng rollback image sẽ rollback database | Code cũ chạy trên schema/data mới và lỗi | Kiểm tra compatibility trước khi chuyển traffic |
| Chỉ kiểm tra schema, bỏ qua giá trị dữ liệu | Enum hoặc semantic change làm code cũ xử lý sai | Kiểm tra data domain và business invariant |
| Chỉ test startup và health endpoint | Lỗi chỉ xuất hiện khi read/write record mới | Chạy luồng nghiệp vụ và write scenario trên snapshot |
| Dùng down migration mà không xem dữ liệu | Có thể xóa dữ liệu V2 đã ghi | Đánh giá điều kiện đảo ngược và backup |
| Ánh xạ trạng thái mới về trạng thái cũ tùy tiện | Mất ý nghĩa nghiệp vụ hoặc làm sai báo cáo | Dùng mapping được data owner phê duyệt |
| Bỏ qua worker và queue consumer | Message mới bị kẹt hoặc xử lý sai | Inventory toàn bộ producer/consumer |
| Xóa queue để tránh lỗi deserialize | Mất event và công việc hợp lệ | Adapter, replay hoặc xử lý tương thích |
| Restore backup mà không tính side effect | Database lệch với payment, email hoặc hệ thống ngoài | Reconciliation và replay có kiểm soát |
| Cho rằng tắt feature flag đảo dữ liệu | Record và side effect đã ghi vẫn tồn tại | Kiểm tra trạng thái dữ liệu riêng |
| Không thử artifact cũ trên snapshot mới | Không phát hiện incompatibility trước production | Tạo rollback compatibility test |
| Chỉ dựa vào số lượng record bằng 0 ở một query | Có thể bỏ sót partition, queue hoặc data store khác | Dùng inventory và query theo phạm vi đầy đủ |
| Không ghi lại lý do không rollback | Nhóm sau có thể thử lại lựa chọn không an toàn | Lưu compatibility evidence và decision record |

## 20. Checklist trước khi chạy phiên bản cũ

### Artifact và trạng thái hiện tại

- [ ] Artifact đích có digest bất biến và release record rõ ràng.
- [ ] Config revision và feature flag của phiên bản đích đã được xác định.
- [ ] Schema version và toàn bộ migration đã áp dụng được ghi nhận.
- [ ] Đã inventory API, worker, scheduler, consumer và external integration.

### Schema và dữ liệu

- [ ] Query và write của phiên bản cũ tương thích với schema hiện tại.
- [ ] Không còn cột, constraint hoặc kiểu dữ liệu mà phiên bản cũ không hỗ trợ.
- [ ] Enum, status và format mới đã được kiểm tra theo data domain.
- [ ] Semantic compatibility và business invariant được xác minh.
- [ ] Dữ liệu được V2 ghi đã được kiểm tra trên toàn bộ phạm vi liên quan.
- [ ] Cache, session, object và search index đã được đánh giá.

### Event và side effect

- [ ] Consumer cũ xử lý được message hiện tại hoặc có adapter.
- [ ] Queue, dead-letter queue và event replay có kế hoạch.
- [ ] Payment, webhook, notification và side effect đã được đối soát.
- [ ] Retry và idempotency không tạo tác động lặp.

### Kiểm thử và quyết định

- [ ] Artifact cũ đã chạy trên snapshot schema/data hiện tại.
- [ ] Có read, write, update, worker và business-flow tests.
- [ ] Migration rollback được phân loại reversible/conditional/irreversible.
- [ ] Restore/PITR đã được cân nhắc về mất dữ liệu và external state.
- [ ] Compatibility gate đạt và có bằng chứng lưu lại.
- [ ] Nếu không tương thích, có phương án roll-forward hoặc compatibility release.
- [ ] Data owner và release owner đã xác nhận quyết định theo policy.

## 21. Kết luận

Chạy lại phiên bản cũ chỉ an toàn khi dữ liệu hiện tại vẫn tương thích với cách phiên bản đó đọc, ghi và diễn giải dữ liệu. Việc kiểm tra phải bao gồm schema, miền giá trị, ý nghĩa nghiệp vụ, event, queue, cache, session và side effect ở hệ thống ngoài. Migration có down script không đồng nghĩa dữ liệu có thể đảo ngược; health check của workload cũng không chứng minh các luồng nghiệp vụ cũ hoạt động đúng.

Một rollback plan đáng tin cậy xác định artifact đích, thu thập migration và dữ liệu đã phát sinh, thử phiên bản cũ trên snapshot hiện tại, xác minh read/write cùng business invariant và chỉ chuyển traffic khi compatibility gate đạt. Nếu dữ liệu mới không thể chuyển ngược an toàn, roll-forward hoặc compatibility release thường phù hợp hơn. Khi quyết định dựa trên bằng chứng dữ liệu thay vì chỉ trạng thái deployment, đội ngũ giảm nguy cơ mất giao dịch, sai trạng thái nghiệp vụ và tạo thêm sự cố trong lúc phục hồi.

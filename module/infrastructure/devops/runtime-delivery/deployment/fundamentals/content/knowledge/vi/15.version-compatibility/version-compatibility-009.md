# Loại bỏ hợp đồng cũ sau khi xác nhận không còn bên phụ thuộc

Khi một API, schema database hoặc định dạng message được nâng cấp, hợp đồng cũ thường vẫn phải tồn tại trong một khoảng thời gian để các consumer có thể chuyển đổi. Việc xóa hợp đồng cũ quá sớm có thể làm hỏng ứng dụng chưa được nâng cấp, job chạy định kỳ, tích hợp của đối tác hoặc một phiên bản client vẫn còn được sử dụng. Ngược lại, giữ nhiều hợp đồng cũ vô thời hạn làm tăng chi phí vận hành, kiểm thử, bảo mật và phát triển.

Vì vậy, loại bỏ hợp đồng cũ cần dựa trên bằng chứng rằng không còn bên phụ thuộc hợp lệ, đồng thời bảo đảm các đường khôi phục cũng không còn cần hợp đồng đó. Không thể kết luận chỉ từ việc không thấy request trong vài giờ hoặc đã triển khai phiên bản mới lên production. Cần kiểm kê consumer, quan sát trong một khoảng thời gian phù hợp, xác minh các tác vụ ít xảy ra, kiểm thử tương thích và thực hiện quá trình ngừng hỗ trợ theo từng bước.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đây là một phần của quản lý tương thích phiên bản và vòng đời phát hành. Mục tiêu là loại bỏ phần cũ có kiểm soát, giữ cho các consumer đã chuyển đổi hoạt động ổn định và có bằng chứng để giải thích vì sao hợp đồng có thể được gỡ bỏ.

## 1. Hợp đồng cũ và bên phụ thuộc là gì?

**Hợp đồng (contract)** là thỏa thuận về giao diện, cấu trúc dữ liệu hoặc hành vi giữa một thành phần cung cấp và những thành phần sử dụng nó. Hợp đồng có thể gồm:

- API endpoint, method, request/response schema và mã lỗi.
- Tên trường, kiểu dữ liệu, ý nghĩa và quy tắc validation.
- Database table, column, view, stored procedure hoặc kiểu dữ liệu.
- Event/message name, schema, partition key và semantics của event.
- File format, object schema hoặc giao thức tích hợp.
- Cấu hình hoặc biến môi trường mà một thành phần khác đọc.

**Consumer** là bất kỳ thành phần nào dựa vào hợp đồng đó. Consumer không chỉ là service gọi API trực tiếp. Nó có thể là:

- Ứng dụng nội bộ, mobile app hoặc frontend.
- Service của nhóm khác hoặc hệ thống đối tác.
- Batch job, cron job, worker, script vận hành hoặc data pipeline.
- Consumer message queue hoặc event stream.
- Báo cáo, dashboard, ETL và tác vụ phân tích.
- Phiên bản ứng dụng cũ còn được giữ để rollback.

Một hợp đồng có thể được nhiều consumer sử dụng theo các lịch trình khác nhau. Ví dụ, API cũ chỉ được gọi vào cuối tháng bởi job đối soát; nếu chỉ quan sát traffic trong một tuần, hệ thống có thể kết luận nhầm rằng API không còn người dùng.

## 2. Vì sao cần loại bỏ hợp đồng cũ?

Giữ hợp đồng cũ có thể cần thiết trong giai đoạn chuyển đổi, nhưng việc duy trì lâu dài tạo ra nhiều chi phí:

- **Độ phức tạp:** provider phải duy trì nhiều nhánh xử lý và nhiều phiên bản schema.
- **Rủi ro bảo mật:** endpoint, quyền hoặc thư viện cũ có thể không còn được cập nhật đầy đủ.
- **Chi phí vận hành:** tăng số lượng test, dashboard, cảnh báo, tài liệu và runbook.
- **Rủi ro dữ liệu:** hai định dạng cùng tồn tại có thể gây sai lệch khi đọc, ghi hoặc đồng bộ.
- **Tốc độ phát triển:** thay đổi mới phải tiếp tục tương thích với hành vi cũ.
- **Khó quan sát:** nhiều phiên bản hoạt động song song làm việc điều tra và hỗ trợ phức tạp hơn.

Mục tiêu của deprecation và removal là giảm dần phạm vi hỗ trợ một cách có dự báo. Deprecation thông báo hợp đồng sắp ngừng được hỗ trợ; removal là hành động thực sự xóa hoặc vô hiệu hóa hợp đồng cũ. Hai bước này cần được tách biệt.

## 3. Không đồng nhất “không thấy traffic” với “không còn consumer”

Không có request trong dashboard chưa đủ để chứng minh không còn phụ thuộc. Có nhiều lý do khiến consumer không xuất hiện trong số liệu:

- Job chỉ chạy theo tháng, quý hoặc khi có sự kiện đặc biệt.
- Traffic bị sampling, log bị thiếu hoặc metric không gắn consumer identity.
- Request đi qua cache, proxy hoặc batch trung gian nên không hiện ở nơi đang quan sát.
- Consumer dùng credential chung khiến không thể phân biệt nguồn gọi.
- Consumer ở region, mạng riêng hoặc cluster khác chưa được đưa vào dashboard.
- Mobile app hoặc thiết bị khách hàng có vòng đời cập nhật dài.
- Message đã được ghi vào queue trước đó nhưng được xử lý muộn.
- Một luồng dự phòng hoặc quy trình khôi phục chỉ được kích hoạt khi có sự cố.
- Một nhóm consumer có thể gọi hợp đồng trực tiếp qua đường không được quản lý.

Do đó, cần kết hợp nhiều nguồn bằng chứng: inventory, owner xác nhận, API gateway/access log, distributed trace, identity, query/audit database, broker metrics, lịch chạy job, release record và contract test.

## 4. Kiểm kê toàn bộ consumer trước khi thay đổi

Trước khi thông báo ngừng hỗ trợ, lập danh sách consumer đã biết và người chịu trách nhiệm. Với mỗi consumer, cần ghi:

| Trường | Nội dung cần ghi |
| --- | --- |
| Consumer ID | Tên service, ứng dụng, job hoặc đối tác |
| Owner | Nhóm hoặc người chịu trách nhiệm |
| Hợp đồng đang dùng | API version, schema version, table/column hoặc event type |
| Môi trường | Production, staging, region hoặc tenant |
| Tần suất | Liên tục, hàng ngày, hàng tuần, hàng tháng hoặc theo sự kiện |
| Nguồn xác minh | Log, trace, lịch job, broker, database audit hoặc xác nhận owner |
| Trạng thái chuyển đổi | Chưa bắt đầu, đang chuyển, đã chuyển, không còn sử dụng |
| Bằng chứng | Release ID, version, test result hoặc xác nhận có thời điểm |
| Kế hoạch | Ngày hoàn tất, người xử lý và phương án nếu thất bại |

Inventory nên có cả consumer nội bộ lẫn bên ngoài. Nếu không xác định được owner, cần tìm qua danh tính gọi, tài khoản service, repository, lịch job hoặc hợp đồng tích hợp trước khi coi consumer đó đã biến mất.

### Tìm consumer qua nhiều lớp

- **API:** gateway log, access log, trace, client ID, OAuth client, API key reference và user agent.
- **Database:** query audit, connection identity, view dependency, stored procedure reference và schema usage.
- **Message/event:** consumer group, subscription, lag, offset, schema registry và thời gian message còn trong retention.
- **Batch:** scheduler, workflow engine, cron, data pipeline và script vận hành.
- **Ứng dụng:** dependency manifest, source search, contract test và release inventory.
- **Tổ chức:** owner của tích hợp, đối tác, nhóm hỗ trợ khách hàng và tài liệu kiến trúc.

Không chỉ dựa vào tìm kiếm mã nguồn. Một consumer bên ngoài hoặc script được lưu trong hệ thống vận hành có thể không xuất hiện trong repository của provider.

## 5. Xác định cửa sổ quan sát đủ dài

Thời gian quan sát phải dài hơn chu kỳ sử dụng hiếm nhất mà tổ chức cần hỗ trợ. Nếu một job chạy hàng tuần, quan sát vài ngày không đủ. Nếu consumer chỉ chạy vào cuối tháng, cần bao phủ ít nhất một chu kỳ cuối tháng và có thể cần thêm chu kỳ để loại trừ sai lệch lịch.

Khi xác định cửa sổ, xem xét:

- Chu kỳ batch và lịch đối soát.
- Thời gian lưu cache, retry và message retention.
- Lịch phát hành của mobile app, desktop client và đối tác.
- Các đợt cao điểm, mùa vụ hoặc quy trình cuối kỳ.
- Tần suất khôi phục, disaster recovery và kiểm thử dự phòng.
- Thời gian consumer có thể offline trước khi đồng bộ trở lại.

Nên xác định trước cửa sổ quan sát trong kế hoạch deprecation, cùng nguồn telemetry và tiêu chí đủ bằng chứng. Không chọn thời gian ngắn chỉ vì dashboard hiện tại đang không có traffic.

## 6. Đo mức sử dụng và nhận diện consumer

Telemetry cần cho biết hợp đồng nào được gọi, bởi ai, ở môi trường nào và với phiên bản nào. Ví dụ, API gateway có thể ghi:

~~~text
timestamp=2026-12-02T09:15:00Z
route=/v1/orders
client_id=warehouse-sync
environment=production
status=200
release_id=warehouse-sync-4.8.2
~~~

Đối với dữ liệu nhạy cảm, chỉ ghi định danh đã được kiểm soát và metadata cần thiết. Không ghi token, password, payload cá nhân hoặc nội dung bí mật để nhận diện consumer.

### Chọn metric phù hợp

- Số request theo route/API version/client ID.
- Số consumer group đang đọc event type cũ.
- Số query hoặc truy cập vào column/table cũ theo database identity.
- Lần chạy thành công gần nhất của batch/job phụ thuộc.
- Số message cũ còn trong queue, retry topic hoặc dead-letter queue.
- Tỷ lệ lỗi sau khi consumer chuyển sang hợp đồng mới.
- Số consumer chưa xác định được owner hoặc chưa có xác nhận.

Metric cần giữ độ chi tiết đủ để nhận diện consumer nhưng không làm tăng cardinality quá mức. Có thể dùng log hoặc trace cho định danh chi tiết, còn metric tổng hợp theo API version, client group hoặc environment.

### Bằng chứng zero usage

Một tuyên bố “không còn sử dụng” nên có:

1. Danh sách consumer đã kiểm kê và owner của từng consumer.
2. Thời gian quan sát bao phủ các chu kỳ sử dụng liên quan.
3. Telemetry không ghi nhận truy cập hợp lệ đến hợp đồng cũ trong cửa sổ đó.
4. Job, subscription và consumer group đã được kiểm tra riêng.
5. Owner xác nhận đã chuyển đổi hoặc ngừng consumer.
6. Không có kế hoạch rollback hoặc quy trình khôi phục nào còn yêu cầu hợp đồng cũ.

Nếu một trong các nguồn quan sát không đầy đủ, ghi rõ giới hạn và bổ sung xác minh trước khi xóa.

## 7. Deprecation: thông báo trước khi loại bỏ

Deprecation là giai đoạn công bố rằng hợp đồng cũ sẽ ngừng được hỗ trợ vào một mốc xác định. Mục đích là cho consumer thời gian chuyển đổi và cho provider thu thập bằng chứng.

Thông báo deprecation nên nêu:

- Hợp đồng bị ảnh hưởng và phạm vi môi trường.
- Lý do thay đổi.
- Phiên bản hoặc hợp đồng thay thế.
- Khác biệt về schema, hành vi, lỗi và semantics.
- Hướng dẫn migration và ví dụ.
- Ngày bắt đầu deprecation và ngày dự kiến removal.
- Owner liên hệ và kênh hỗ trợ.
- Cách kiểm tra consumer đã chuyển đổi.
- Hành vi dự kiến sau thời điểm removal.

Với API HTTP, có thể sử dụng tài liệu API, portal dành cho developer và các header deprecation/sunset nếu nền tảng hỗ trợ. Header chỉ là tín hiệu bổ sung; không thay thế thông báo trực tiếp đến owner hoặc đối tác có hợp đồng tích hợp.

### Giai đoạn deprecation

Trong thời gian này, provider vẫn phục vụ hợp đồng cũ nhưng có thể:

- Gắn cảnh báo vào tài liệu và response metadata.
- Thông báo cho consumer khi họ gọi endpoint cũ.
- Ghi nhận client ID và tần suất sử dụng.
- Cung cấp migration guide và contract test cho phiên bản mới.
- Hỗ trợ consumer chuyển đổi và xác nhận kết quả.
- Theo dõi consumer mới có tiếp tục tích hợp vào hợp đồng sắp bỏ hay không.

Không nên âm thầm thay đổi semantics trong thời gian deprecation. Hợp đồng cũ cần giữ hành vi đã công bố cho đến khi được removal theo kế hoạch, trừ khi có sự cố bảo mật hoặc rủi ro nghiêm trọng cần hành động khẩn cấp.

## 8. Chuyển đổi consumer theo từng bước

Provider và consumer cần phối hợp để chuyển đổi có thể kiểm soát:

1. Consumer đọc migration guide và xác định các điểm phụ thuộc.
2. Consumer cập nhật code, schema mapping hoặc subscription.
3. Consumer chạy contract test với provider hoặc môi trường tương thích.
4. Consumer triển khai phiên bản mới vào môi trường thử nghiệm.
5. Consumer xác minh dữ liệu, lỗi, latency và hành vi nghiệp vụ.
6. Consumer triển khai production theo kế hoạch riêng.
7. Provider quan sát telemetry để xác nhận consumer đã ngừng dùng hợp đồng cũ.
8. Owner consumer xác nhận hoàn tất và cập nhật inventory.

Với consumer có thể chạy nhiều phiên bản song song, nên ưu tiên cách chuyển đổi tương thích ngược. Provider có thể hỗ trợ cả cũ và mới trong giai đoạn ngắn, nhưng cần có mốc rõ ràng để kết thúc hỗ trợ cũ.

### Không ép tất cả consumer chuyển đổi cùng lúc

Các consumer có lịch phát hành và mức độ rủi ro khác nhau. Mobile app có thể cần thời gian dài hơn service nội bộ. Đối tác có thể cần lịch kiểm thử và phê duyệt riêng. Chia nhóm consumer theo mức độ ảnh hưởng và khả năng chuyển đổi giúp kế hoạch thực tế hơn.

Nếu có consumer không thể chuyển đổi đúng hạn, cần quyết định rõ: gia hạn có điều kiện, cung cấp adapter, chuyển tiếp qua gateway, hoặc ngừng tích hợp theo quy trình nghiệp vụ. Không nên âm thầm giữ hợp đồng cũ mãi mà không có owner và thời hạn.

## 9. Kiểm tra theo loại hợp đồng

### API cũ

Trước khi xóa endpoint hoặc API version:

- Xác định mọi client ID và route đang gọi.
- Kiểm tra request thực tế và các method/path ít dùng.
- Xác minh client đã chuyển sang endpoint mới.
- Kiểm thử authentication, authorization, error mapping và pagination ở API mới.
- Kiểm tra gateway, SDK, documentation và external integration.
- Đảm bảo API cũ không còn nằm trong cấu hình fallback hoặc retry.

Có thể triển khai API mới song song, chuyển consumer từng nhóm, sau đó chặn request đến API cũ trong một môi trường thử nghiệm trước khi removal production.

### Database schema hoặc column

Việc xóa column cũ thường cần quy trình expand–migrate–contract:

1. **Expand:** thêm column hoặc cấu trúc mới mà code cũ vẫn hoạt động.
2. **Migrate:** chuyển consumer và dữ liệu sang cấu trúc mới; nếu dual-write, phải xác minh hai bản ghi nhất quán.
3. **Verify:** xác nhận không còn read/write vào column cũ, kể cả query từ job và báo cáo.
4. **Contract:** ngừng ghi cũ, rồi mới xóa column hoặc constraint cũ theo kế hoạch.

Trước khi xóa, kiểm tra view, trigger, stored procedure, index, foreign key, report, CDC connector, ETL và tác vụ quản trị. Không chỉ tìm trong code ứng dụng.

### Event hoặc message schema

Với event-driven system, cần kiểm tra:

- Producer đã ngừng phát event schema cũ chưa?
- Consumer group nào còn đọc event cũ?
- Queue, topic, retry topic và dead-letter queue còn message cũ không?
- Message đã được lưu trong retention hoặc archive có thể được replay không?
- Consumer có thể xử lý cả schema cũ và mới trong giai đoạn chuyển tiếp không?
- Replay/backfill hoặc disaster recovery có cần schema cũ không?

Không xóa schema registry entry hoặc ngừng parser cũ khi còn message có thể được replay bằng schema đó. Có thể giữ schema để đọc dữ liệu lịch sử dù không còn cho phép producer mới ghi theo schema cũ.

## 10. Kiểm thử trước khi removal

Trước khi xóa hợp đồng, cần kiểm tra cả hành vi mong muốn lẫn khả năng phát hiện consumer còn sót.

### Contract test

Contract test xác nhận consumer và provider hiểu cùng một giao diện. Có thể dùng consumer-driven contract hoặc schema compatibility test để kiểm tra:

- Request/response field và kiểu dữ liệu.
- Field bắt buộc, nullable và default.
- Error code và semantics.
- Event schema và compatibility mode.
- Hành vi pagination, ordering, idempotency và retry.

Test phải chạy với phiên bản consumer thực tế được triển khai hoặc phiên bản đại diện đã được owner xác nhận.

### Negative test cho hợp đồng cũ

Trong môi trường thử nghiệm, có thể:

- Chặn route cũ để xác nhận không còn consumer hợp lệ bị ảnh hưởng.
- Thu hồi quyền đọc column cũ trong môi trường test để phát hiện query còn phụ thuộc.
- Ngừng subscription cũ sau khi xác nhận không còn message cần xử lý.
- Tắt adapter cũ trong staging và chạy regression test.

Negative test production cần được thực hiện theo kế hoạch và có kiểm soát. Không tự ý chặn endpoint hoặc thu hồi quyền production chỉ để xem có consumer nào kêu lỗi.

### Regression và business test

Sau khi chuyển consumer, kiểm thử luồng nghiệp vụ đầu cuối, không chỉ kiểm tra schema. Ví dụ, nếu thay API tạo đơn hàng, cần xác minh đơn hàng được tạo đúng, event được phát, downstream consumer xử lý và dữ liệu đối soát khớp.

## 11. Quyết định removal dựa trên bằng chứng

Trước khi phê duyệt removal, nhóm chịu trách nhiệm cần đánh giá:

| Điều kiện | Bằng chứng cần có |
| --- | --- |
| Consumer đã biết đều được xử lý | Inventory có owner và trạng thái cuối |
| Không còn truy cập hợp lệ | Log/trace/query/broker evidence trong cửa sổ đủ dài |
| Job hiếm đã được bao phủ | Lịch job, lần chạy gần nhất và xác nhận owner |
| Consumer bên ngoài đã chuyển đổi | Xác nhận đối tác hoặc dữ liệu client ID |
| Message cũ đã được xử lý | Queue lag, retention, retry và DLQ được kiểm tra |
| Rollback không cần hợp đồng cũ | Release/rollback plan đã cập nhật và kiểm thử |
| Contract test đạt | Kết quả test của provider và consumer |
| Kế hoạch khôi phục rõ ràng | Backup, snapshot, adapter hoặc phương án roll-forward phù hợp |
| Người chịu trách nhiệm phê duyệt | Owner, reviewer và change/approval ID |

Nếu không thể thu thập bằng chứng đủ mạnh, quyết định an toàn là tiếp tục deprecation hoặc giữ adapter có thời hạn, đồng thời đóng các khoảng trống quan sát. Không nên đánh đồng “không biết có consumer” với “không có consumer”.

## 12. Thực hiện removal theo từng bước

Khi đã đủ bằng chứng và phê duyệt:

1. Chốt danh sách consumer đã chuyển đổi và mốc removal.
2. Kiểm tra lại release record, config, route và rollback plan.
3. Ngừng cho consumer mới tích hợp vào hợp đồng cũ.
4. Tắt hoặc gỡ route/adapter cũ trong phạm vi đã phê duyệt.
5. Theo dõi lỗi, traffic, job và queue trong cửa sổ hậu kiểm.
6. Xóa code/schema cũ khi các điều kiện phụ thuộc đã được xác minh.
7. Cập nhật tài liệu, contract inventory, dashboard và runbook.
8. Lưu audit record về người phê duyệt, thời điểm và bằng chứng removal.

Với thay đổi database có tính phá hủy, cần kiểm tra backup/restore và tác động đến dữ liệu trước khi contract. Với API, có thể giữ một thời gian route trả thông báo ngừng hỗ trợ có kiểm soát thay vì xóa ngay DNS hoặc gateway rule. Cách thực hiện phụ thuộc hợp đồng và yêu cầu bảo toàn dữ liệu.

## 13. Rollback và giới hạn của việc khôi phục

Rollback ứng dụng về phiên bản cũ có thể tái kích hoạt phụ thuộc vào hợp đồng cũ. Trước removal, cần kiểm tra:

- Phiên bản ứng dụng nào còn được phép rollback?
- Release cũ có cần API, column hoặc schema cũ không?
- Có thể khôi phục dữ liệu sau khi đã migrate hoặc xóa cấu trúc không?
- Consumer nào cần hỗ trợ đọc dữ liệu được ghi bởi phiên bản mới?
- Có adapter hoặc compatibility layer để hỗ trợ tạm thời không?

Không phải mọi removal đều có thể rollback đơn giản. Xóa column hoặc schema có thể làm mất dữ liệu; thu hồi credential hoặc xóa event parser có thể khiến message lịch sử không đọc được. Với thay đổi không thể đảo ngược, cần backup, migration hai chiều nếu khả thi, hoặc kế hoạch roll-forward được kiểm thử.

Một phương án an toàn là giữ compatibility layer trong một khoảng thời gian đã định, sau đó xóa khi cửa sổ rollback kết thúc và không còn consumer nào cần nó. Compatibility layer cũng phải có owner và ngày hết hạn để không trở thành nợ kỹ thuật mới.

## 14. Ví dụ: loại bỏ API /v1/orders

Một hệ thống orders đã phát hành /v2/orders và muốn ngừng /v1/orders. Inventory ban đầu cho thấy ba consumer nội bộ và một đối tác đang dùng v1.

Nhóm thực hiện:

1. Ghi nhận owner, client ID và tần suất của cả bốn consumer.
2. Thông báo deprecation, cung cấp mapping field và migration guide.
3. Cập nhật các service nội bộ, chạy contract test với v2 và triển khai production.
4. Hỗ trợ đối tác chuyển đổi, yêu cầu xác nhận release và theo dõi client ID.
5. Quan sát gateway log trong cửa sổ bao phủ batch đối soát cuối tháng.
6. Phát hiện một script vận hành vẫn gọi v1; cập nhật script và chạy thử.
7. Xác nhận không còn request v1, job định kỳ đã hoàn tất bằng v2 và không còn rollback target cần v1.
8. Phê duyệt removal, gỡ route v1 và theo dõi 4xx/5xx, ticket hỗ trợ cùng các luồng nghiệp vụ.
9. Sau cửa sổ hậu kiểm, xóa handler v1 và cập nhật tài liệu API.

Nếu chỉ nhìn traffic trong tuần đầu, nhóm có thể bỏ sót script cuối tháng. Việc kết hợp inventory, owner confirmation và cửa sổ quan sát theo lịch nghiệp vụ giúp tránh ngừng hỗ trợ quá sớm.

## 15. Những sai lầm thường gặp

**Xóa hợp đồng ngay khi code mới đã deploy:** deployment không chứng minh mọi consumer đã chuyển đổi. Cần theo dõi release và sử dụng thực tế.

**Dựa vào một dashboard traffic:** sampling, cache, job hiếm hoặc consumer bên ngoài có thể không xuất hiện. Kết hợp nhiều nguồn và owner confirmation.

**Quan sát trong thời gian quá ngắn:** không bao phủ batch, mùa vụ, replay hoặc quy trình cuối kỳ. Chọn cửa sổ theo chu kỳ dài nhất có liên quan.

**Chỉ kiểm tra repository của provider:** consumer có thể nằm ở script, đối tác, data pipeline hoặc hệ thống không thuộc repository đó. Dùng inventory và identity để tìm.

**Xóa schema cũ trước khi ngừng read/write:** ứng dụng hoặc job còn query column sẽ lỗi ngay. Dùng expand–migrate–verify–contract.

**Xóa schema event khi message cũ còn trong queue:** consumer replay có thể không giải mã được message. Kiểm tra retention, retry, DLQ và archive.

**Quên đường rollback:** phiên bản cũ có thể vẫn cần hợp đồng vừa bị xóa. Cập nhật và kiểm thử rollback plan trước removal.

**Không thông báo đối tác:** tích hợp bên ngoài có lịch phát hành riêng và có thể không biết thay đổi. Gửi thông báo trực tiếp, mốc thời gian và hướng dẫn.

**Không ghi lại quyết định removal:** sau này khó biết ai đã phê duyệt, dựa trên bằng chứng nào và phạm vi nào đã được gỡ bỏ. Lưu audit và release record.

## 16. Checklist loại bỏ hợp đồng cũ

- [ ] Hợp đồng cũ, phạm vi và owner đã được xác định.
- [ ] Inventory bao gồm service, client, job, script, partner và data pipeline.
- [ ] Consumer identity được quan sát qua log, trace, gateway, database hoặc broker.
- [ ] Cửa sổ quan sát bao phủ lịch chạy hiếm và chu kỳ nghiệp vụ liên quan.
- [ ] Owner của từng consumer xác nhận đã chuyển đổi hoặc ngừng sử dụng.
- [ ] Consumer mới đã được ngăn tích hợp vào hợp đồng sắp bỏ.
- [ ] Migration guide và contract test cho hợp đồng thay thế đã sẵn sàng.
- [ ] API, database, event và batch dependency đã được kiểm tra theo đúng loại.
- [ ] Message cũ, retry, DLQ, archive và replay đã được xử lý.
- [ ] Rollback plan không còn phụ thuộc hợp đồng cũ hoặc có compatibility layer được phê duyệt.
- [ ] Removal được review và phê duyệt theo mức độ rủi ro.
- [ ] Có hậu kiểm sau khi tắt route hoặc xóa cấu trúc.
- [ ] Audit, inventory, tài liệu và runbook được cập nhật.

## Kết luận

Loại bỏ hợp đồng cũ cần dựa trên bằng chứng rằng mọi consumer hợp lệ đã chuyển đổi hoặc ngừng sử dụng, chứ không chỉ dựa vào việc không thấy traffic trong một khoảng thời gian ngắn. Kiểm kê consumer, nhận diện owner, quan sát đủ chu kỳ, kiểm thử hợp đồng thay thế và xác minh đường rollback giúp giảm nguy cơ phá vỡ tích hợp ẩn. Khi deprecation, removal và hậu kiểm được ghi nhận rõ ràng, hệ thống có thể giảm nợ tương thích mà vẫn bảo vệ tính liên tục của dịch vụ.

# Bảo vệ dữ liệu thật khi tái hiện lỗi và đo tải

Một bản sao database thật có thể giúp tái hiện lỗi nhanh, nhưng cũng đưa tên, email, giao dịch, token hoặc nội dung người dùng sang môi trường có cách truy cập và lưu giữ khác. Log SQL, heap dump, trace và báo cáo tải còn có thể tạo thêm nhiều bản sao mà nhóm phát triển không nhận ra.

Bài học thuộc chương **Vận hành** của module **MYBATIS**. Mục tiêu là giữ đủ đặc tính để tái hiện lỗi binding, SQL động, `resultMap`, TypeHandler, giao dịch và hiệu năng, đồng thời giảm dữ liệu thật được đưa vào phép thử. Một phép thử tốt cần đúng kỹ thuật và có vòng đời dữ liệu rõ ràng.

## 1. Bắt đầu từ điều cần tái hiện, không từ bản sao toàn bộ

Trước khi lấy dữ liệu, mô tả giả thuyết:

| Vấn đề | Đặc tính thường cần giữ | Thường không cần |
| --- | --- | --- |
| Sai tên tham số/property | Chữ ký mapper, cấu trúc object, nhánh SQL | Danh tính thật của người dùng |
| TypeHandler lỗi với một giá trị | Kiểu, định dạng và đặc tính gây lỗi | Toàn bộ hồ sơ chứa giá trị đó |
| Vi phạm unique/khóa ngoại | Quan hệ và constraint liên quan | Toàn bộ bảng nghiệp vụ |
| N+1 | Số đối tượng và cardinality quan hệ | Nội dung cá nhân thật |
| Kế hoạch thực thi xấu | Quy mô, phân bố, độ chọn lọc, kiểu bind | Danh tính gốc nếu có thể thay đúng đặc tính |
| Lỗi batch/giao dịch | Thứ tự thao tác, ranh giới flush/commit, điều kiện cạnh tranh | Payload ngoài phần tham gia lỗi |

Nếu lỗi `#{userName}` trong khi Java chỉ có `name`, dữ liệu giả thường đã đủ. Nếu lỗi phụ thuộc một chuỗi Unicode hoặc JSON đặc biệt, có thể dựng một giá trị tương đương tối thiểu thay vì sao chép toàn bộ bản ghi.

Chỉ tăng độ giống dữ liệu khi phép thử tối thiểu chưa tái hiện được hiện tượng và có bằng chứng đặc tính nào còn thiếu.

## 2. Thứ tự lựa chọn dữ liệu

Một thứ tự thực hành hợp lý:

1. Fixture tổng hợp nhỏ cho tính đúng.
2. Dữ liệu tổng hợp theo phân bố cho hiệu năng.
3. Mẫu đã được biến đổi/giảm thiểu từ dữ liệu thật khi đặc tính khó mô phỏng.
4. Dữ liệu thật trong môi trường được thiết kế phù hợp khi vẫn có nhu cầu cụ thể chưa giải quyết được.

Không phải mọi phép ẩn danh đều loại bỏ khả năng nhận diện. Thay tên nhưng giữ ngày sinh, vị trí, nội dung tự do và lịch sử giao dịch có thể vẫn làm một người dễ nhận ra.

Cũng không coi read replica là môi trường test chỉ vì nó không phải primary. Nó vẫn có thể chứa toàn bộ dữ liệu thật, chịu tải nghiệp vụ và cung cấp truy cập nhạy cảm.

## 3. Phân loại dữ liệu và nơi nó có thể xuất hiện

Dữ liệu cần xem xét không chỉ nằm ở các cột có tên rõ như `password` hoặc `email`.

| Nơi | Ví dụ cần kiểm tra |
| --- | --- |
| Bảng và cột có cấu trúc | Thông tin cá nhân, tài khoản, dữ liệu tài chính |
| JSON/văn bản tự do | Token, địa chỉ, nội dung trao đổi, dữ liệu nhúng |
| URL/header | Credential, session id, query parameter |
| SQL log/exception | Giá trị bind, chi tiết hàng vi phạm constraint |
| Trace/metric label | Id người dùng, SQL literal, payload |
| Dump/snapshot | Heap, core dump, bản sao ổ đĩa, backup |
| Artifact kiểm thử | Tệp CSV, ảnh chụp, báo cáo, kết quả xuất |
| Cache/hàng đợi | Đối tượng đã serialize, message hoặc key có dữ liệu |

Một lỗi JDBC có thể đưa giá trị dữ liệu vào thông báo dù SQL đang dùng placeholder. Vì vậy, tắt log tham số chưa chắc đã xử lý mọi đường phát tán.

Cần lập danh mục các đầu ra của phép thử, không chỉ nơi nạp dữ liệu đầu vào.

## 4. Biến đổi dữ liệu phải giữ hợp đồng kỹ thuật cần kiểm tra

Nếu thay mọi email bằng cùng một chuỗi, unique constraint có thể lỗi hàng loạt. Nếu đặt mọi tenant cùng số bản ghi, bài thử có thể mất dữ liệu lệch vốn gây kế hoạch xấu. Nếu xóa hết quan hệ con, bài thử N+1 sẽ không còn đại diện.

Các đặc tính cần quyết định giữ hoặc thay:

- Kiểu cột, giới hạn độ dài và miền giá trị.
- Tính duy nhất và quan hệ khóa ngoại.
- Tenant và ranh giới quyền truy cập.
- Tỷ lệ null, chuỗi rỗng và giá trị biên.
- Cardinality quan hệ và độ lệch dữ liệu.
- Thứ tự, khoảng thời gian và tương quan giữa cột.
- Độ rộng hàng, payload lớn và phân bố kích thước.
- Unicode, collation và quy tắc so sánh liên quan lỗi.

Biến đổi có chủ đích nghĩa là ghi rõ đặc tính nào được bảo toàn. Không gọi một bộ dữ liệu “giống production” chỉ vì có cùng số hàng.

## 5. Giữ liên kết nhưng không dùng lại danh tính gốc

Khi thay id, cùng một thực thể được tham chiếu ở nhiều bảng cần được ánh xạ nhất quán.

```text
customer.id gốc
  -> customer.id thay thế
  -> purchase_order.customer_id thay thế tương ứng
```

Nếu id chỉ duy nhất trong tenant, khóa của phép ánh xạ phải xét tenant cùng id. Không trộn hai khách hàng khác tenant vì cùng số id.

Các cách có thể dùng gồm tạo id tổng hợp và bảng ánh xạ được quản lý, tokenization hoặc hàm có khóa phù hợp nhu cầu. Việc chọn cách nào phụ thuộc có cần đảo ngược, cần liên kết qua tập dữ liệu nào và ai được quyền giữ bí mật/ánh xạ.

Không mặc định hash không khóa của email hoặc số điện thoại là ẩn danh an toàn. Miền giá trị có thể đoán được, và các giá trị phổ biến có thể bị dò. Một cơ chế có khóa vẫn cần quản lý khóa, phạm vi sử dụng và rủi ro liên kết; nó không tự biến mọi thuộc tính còn lại thành không nhạy cảm.

Nếu dùng ánh xạ ổn định cho test, giới hạn phạm vi ổn định theo mục đích. Giữ cùng token trên quá nhiều bộ dữ liệu có thể làm tăng khả năng liên kết thông tin ngoài nhu cầu kiểm thử.

## 6. Dữ liệu tổng hợp cần mô tả workload

Một cấu hình fixture minh họa:

```yaml
datasetId: order-search-synthetic-v1
seed: 20261128
tenantCount: 20
orderCount: 200000
shape:
  tenantDistribution: skewed
  statusDistribution: mixed
  lineCountPerOrder: varied
  nullableNoteRate: controlled
  largePayloadCases: included
```

Đây là mô tả cho công cụ tạo dữ liệu của ứng dụng, không phải cấu hình có sẵn của MyBatis. Cần định nghĩa cụ thể các giá trị như `skewed`, `varied` hoặc tỷ lệ theo bài thử; các từ này không tự tạo phân bố.

Seed và phiên bản generator giúp tái tạo bộ dữ liệu. Manifest nên ghi thêm schema/migration, số hàng thực tế, các bất biến và phạm vi phép thử mà bộ dữ liệu hỗ trợ.

Ví dụ danh tính giả có thể dùng email ở tên miền dành cho ví dụ như `user-000001@example.invalid`. Không sinh địa chỉ email hoặc số điện thoại ngẫu nhiên rồi giả định chúng không thuộc người thật. Với tích hợp gửi tin/thanh toán, dùng giá trị và cơ chế sandbox mà hệ thống đó hỗ trợ.

Thông tin cần thể hiện lỗi có thể được tổng hợp mà vẫn đủ phức tạp: tên Unicode, chuỗi dài, ký tự escape, JSON lồng nhau hoặc giá trị số sát giới hạn. Không cần gắn chúng với một hồ sơ thật.

## 7. Trích mẫu từ dữ liệu thật khi có nhu cầu cụ thể

Nếu cần một mẫu có nguồn thật, hãy xác định trước:

- Những bảng/cột và khoảng thời gian thực sự cần.
- Quan hệ nào phải giữ để mẫu hợp lệ.
- Dữ liệu nào phải biến đổi hoặc loại bỏ.
- Môi trường đích, người có quyền và thời gian giữ.
- Manifest và cách xác nhận phép biến đổi đã hoàn tất.

Không lấy toàn bộ rồi dự định “sẽ che sau” nếu dữ liệu thô đã đi qua máy cá nhân, thư mục chia sẻ hoặc log không được quản lý.

Mẫu cần bao phủ dữ liệu gây lỗi nhưng không làm rộng phạm vi tùy tiện. Với lỗi JOIN, lấy các thực thể và quan hệ liên quan có thể đủ; với vấn đề thống kê/kế hoạch, mẫu nhỏ có thể không giữ tính đại diện, khi đó nên cân nhắc tổng hợp thêm khối lượng và phân bố.

Sau biến đổi, kiểm tra constraint, quan hệ và số lượng. Đồng thời kiểm tra các cột tự do, JSON và dữ liệu nhúng; không chỉ xác nhận các cột có tên dễ nhận diện đã đổi.

## 8. Tách môi trường và chặn tác dụng phụ thật

Một database test có dữ liệu đã biến đổi vẫn có thể kích hoạt hệ thống thật nếu cấu hình tích hợp bị giữ nguyên.

Cần xác minh các đường:

```text
ứng dụng test
  -> datasource test
  -> email/SMS sandbox hoặc sink
  -> thanh toán sandbox
  -> storage/queue test
  -> webhook và tác vụ nền test
```

Các biện pháp phù hợp có thể gồm credential riêng, phân quyền tối thiểu, giới hạn mạng, endpoint giả và vô hiệu hóa scheduler ngoài phạm vi thử.

Không chỉ nhìn tên profile `test`. Kiểm tra datasource/factory thực tế của MyBatis, đích connection và cấu hình routing. Với nhiều datasource, một mapper phụ có thể vẫn trỏ về đích khác.

Dữ liệu thật được thay tên không làm cho credential thật trở thành credential thử. Token, cookie, khóa API và secret phải được xử lý riêng; thông thường chúng không cần xuất hiện trong fixture.

## 9. Kiểm tra trước khi chạy một phép tải

Một manifest an toàn và có thể tái hiện nên nêu:

| Nội dung | Ví dụ thông tin cần có |
| --- | --- |
| Mục tiêu | Endpoint/statement và giả thuyết cần kiểm tra |
| Đích | Nhãn database/datasource và môi trường đã xác minh |
| Dữ liệu | Dataset id, generator/version, số hàng và đặc tính |
| Workload | Tỷ lệ đọc/ghi, mức đồng thời, tốc độ và thời lượng |
| Giới hạn | Ngân sách tài nguyên, số tác vụ và điều kiện dừng |
| Đầu ra | Metric, trace/log được thu, nơi lưu và thời hạn |
| Dọn dẹp | Dữ liệu/tác vụ nào cần thu hồi sau thử |

Cấu hình đích cần được kiểm chứng bằng đường chạy thật. Một tên biến môi trường đúng nhưng không được bind vào datasource tự tạo không bảo đảm ứng dụng đi đúng nơi.

Đối với phép thử ghi, xác định tính nguyên tử và dữ liệu tạo mới/cập nhật. Với batch, tách rõ flush và commit; không dựa vào việc ứng dụng báo lỗi để kết luận không có thay đổi.

## 10. Read-only và rollback không loại bỏ mọi rủi ro

Một phép đọc vẫn có thể:

- Tạo tải CPU/I/O hoặc giữ connection lâu.
- Chờ/ảnh hưởng tài nguyên chia sẻ theo cơ chế database.
- Đọc và xuất dữ liệu nhạy cảm sang log/báo cáo.
- Gọi biểu thức/hàm có hành vi cần xem xét.

`EXPLAIN ANALYZE` thực sự chạy câu lệnh theo semantics của database. Không dùng nó như một chế độ chỉ xem trước cho mọi SQL. Với DML, còn có tác dụng ghi.

Rollback giao dịch không đồng nghĩa mọi hiệu ứng đều được đảo lại. Sequence, trigger hoặc tác dụng phụ ngoài database có thể có đặc tính khác. `@Transactional(readOnly = true)` cũng không phải một cơ chế ẩn danh hay một sandbox mạng.

Do đó, bảo vệ môi trường dựa trên nhiều lớp: dữ liệu tối thiểu, đích đúng, quyền phù hợp, workload có giới hạn và tác dụng phụ được kiểm soát.

## 11. Thu log và trace đủ dùng cho MyBatis

Để tái hiện lỗi SQL động, thường cần:

```text
statementId
SQL shape với placeholder
nhánh có/không
kích thước collection
Java/JDBC type liên quan
SQLState/vendor code nếu có
trace id và giai đoạn thất bại
```

Không phải lúc nào cũng cần toàn bộ giá trị bind. Ví dụ “ids có 0 phần tử” đủ giúp giải thích `IN` thiếu danh sách; danh tính của các id không đóng góp gì cho lỗi đó.

MyBatis DEBUG có thể ghi tham số, TRACE có thể ghi từng hàng. Vì vậy, giới hạn namespace/statement và dùng dữ liệu kiểm thử phù hợp trước khi bật chi tiết.

Lỗi mapping có thể cần một giá trị đặc biệt. Ưu tiên dựng giá trị tối thiểu tương đương hoặc thu một trường đã được xử lý theo nhu cầu; tránh in cả object chứa nhiều dữ liệu khác.

Với metric, không dùng dữ liệu người dùng hoặc SQL có literal làm label. Nó vừa có thể lộ thông tin vừa tạo cardinality rất lớn.

## 12. Dump và profiler cũng chứa dữ liệu

Heap dump có thể chứa object tham số, kết quả truy vấn, token và cache. Một file chẩn đoán hiệu năng không tự là dữ liệu vô hại.

Khi cần thu:

- Chọn loại bằng chứng ít dữ liệu hơn nếu vẫn trả lời được câu hỏi.
- Giới hạn thời điểm và phạm vi.
- Lưu ở nơi có quyền truy cập phù hợp.
- Ghi nhận ai/cơ chế nào được phép sử dụng.
- Kiểm tra trước khi chia sẻ ra ngoài môi trường dự kiến.
- Có thời hạn và bước xóa/thu hồi theo quy trình.

Báo cáo đã tổng hợp cần được kiểm tra riêng. Ảnh chụp dashboard, đoạn stack trace và ví dụ “hàng lỗi” có thể mang giá trị thật dù tệp dump gốc không được gửi đi.

Không đưa dump hoặc bản xuất dữ liệu vào repository chỉ để tiện tái hiện. Fixture đã tối thiểu hóa và manifest thường phù hợp hơn cho việc chia sẻ lâu dài trong nhóm.

## 13. Giữ tính đại diện khi đo hiệu năng

Bảo vệ dữ liệu và độ chính xác của phép đo cần được thiết kế cùng nhau.

Các lỗi biến đổi thường gặp:

| Biến đổi | Có thể làm phép đo lệch thế nào? |
| --- | --- |
| Mọi chuỗi đều rất ngắn | Giảm băng thông, bộ nhớ và chi phí chuyển đổi |
| Mọi tenant có cùng lượng dữ liệu | Mất độ lệch gây kế hoạch/latency khác nhau |
| Mọi trạng thái có tỷ lệ bằng nhau | Thay đổi độ chọn lọc của predicate |
| Xóa phần lớn collection | Che N+1 hoặc JOIN nhân hàng |
| Dồn thời gian về một mốc | Thay đổi phân trang, index range và thống kê |
| Dùng cùng một giá trị thay thế | Gây duplicate hoặc tạo phân bố không giống |

Không nhất thiết giữ giá trị gốc để giữ các đặc tính này. Có thể tạo dữ liệu giả theo phân bố và tương quan đã được tổng hợp ở mức phù hợp.

Sau khi tạo dữ liệu, kiểm tra số hàng, phân bố, quan hệ, độ rộng và kế hoạch truy vấn. Chỉ khi các yếu tố cần thiết tương đương mới dùng kết quả để suy ra hành vi của workload thật trong giới hạn đã nêu.

## 14. Nếu cần đo trên hệ thống đang phục vụ

Một số vấn đề chỉ xuất hiện với tải và hạ tầng thật. Khi đo trong môi trường đang phục vụ, phải có phạm vi và giới hạn theo quy trình vận hành của hệ thống.

Các điểm cần xác định gồm:

- Dữ liệu và tài khoản canary được thiết kế riêng.
- Workload đọc/ghi cụ thể và tác dụng có thể xảy ra.
- Ngân sách concurrency, connection, CPU/I/O và thời gian.
- Điều kiện dừng theo độ trễ, lỗi hoặc ảnh hưởng người dùng.
- Cách phân biệt traffic thử với traffic thật.
- Cơ chế theo dõi và dọn dẹp/đối soát kết quả.

Không giả định một tác vụ “chỉ vài query” là nhẹ nếu nó quét bảng lớn hoặc phát sinh N+1. Không để retry tự động của công cụ tải làm vượt mức traffic đã định khi server chậm.

Thử trên replica hoặc tài khoản read-only vẫn cần ngân sách vì cùng có thể ảnh hưởng tài nguyên và chứa dữ liệu thật.

## 15. Kết thúc phép thử cũng là một bước kỹ thuật

Sau khi có kết quả:

1. Dừng traffic, worker và scheduler thử.
2. Khôi phục mức logging/tracing tạm thời.
3. Thu hồi credential/quyền hoặc tài nguyên tạm theo phạm vi đã cấp.
4. Xác nhận dữ liệu canary/ghi thử được dọn hoặc đối soát đúng.
5. Xử lý bản xuất, dump, cache, log và báo cáo theo thời hạn đã định.
6. Lưu fixture tổng hợp, manifest và kết luận có thể chia sẻ.
7. Xác nhận không còn tiến trình tiếp tục đọc/ghi sau khi phép thử kết thúc.

Xóa một tệp CSV không chứng minh mọi bản sao đã biến mất. Cần xét nơi lưu tạm, artifact CI, backup, hệ thu thập log và các vị trí mà quy trình thực sự đã tạo dữ liệu.

Không ghi “đã ẩn danh hoàn toàn” hoặc “đã xóa hết” nếu bằng chứng chỉ bao phủ một phần. Báo đúng phạm vi đã kiểm chứng và phần còn phụ thuộc chính sách lưu giữ.

## 16. Checklist thực hành

- Giả thuyết tái hiện rõ và dữ liệu tối thiểu đã được thử trước.
- Fixture giữ đúng kiểu, constraint, quan hệ và phân bố cần thiết.
- Danh tính, credential và nội dung nhạy cảm được xử lý theo mục đích.
- Datasource/factory và các tích hợp thực tế trỏ đúng môi trường.
- Log/trace/dump/báo cáo nằm trong phạm vi dữ liệu được phép.
- Phép tải có ngân sách, điều kiện dừng và số đo đáng tin cậy.
- Dữ liệu ghi và kết quả giao dịch có cách kiểm tra/đối soát.
- Kết thúc phép thử gồm cả dọn tài nguyên và xử lý các bản sao dữ liệu.

Tái hiện tốt là giữ đúng đặc tính gây lỗi hoặc gây tải, không nhất thiết giữ danh tính và nội dung gốc. Với MyBatis, một bộ dữ liệu được thiết kế cùng SQL, mapping và ranh giới giao dịch sẽ cho phép điều tra có cơ sở mà giảm nhu cầu sao chép dữ liệu thật.
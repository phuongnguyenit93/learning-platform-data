# Theo dõi truy vấn chậm, lỗi và thời gian chờ

Một cảnh báo “database chậm” chưa cho biết tác vụ đang chờ connection, chờ lock, chờ dữ liệu qua mạng hay đang tốn thời gian ánh xạ trong Java. Nếu chỉ ghi SQL ở DEBUG, nhóm vận hành thường có nhiều dòng log nhưng thiếu một bức tranh đủ rõ để quyết định bước xử lý tiếp theo.

Bài học thuộc chương **Vận hành** của module **MYBATIS**. Mục tiêu là xây dựng bộ quan sát cho truy vấn chậm, lỗi truy cập dữ liệu và các thời gian chờ, nối chúng với toàn bộ yêu cầu Java/Spring Boot. Các điểm cần chú ý bao gồm Mapper, `SqlSession`, SQL động, TypeHandler, giao dịch, cursor và batch vì chúng làm thay đổi thời điểm công việc thực sự diễn ra.

## 1. Theo dõi ba nhóm tín hiệu cùng nhau

| Nhóm | Câu hỏi chính | Ví dụ tín hiệu |
| --- | --- | --- |
| Chậm | Tác vụ mất bao lâu và chậm ở đâu? | Phân phối độ trễ, trace, truy vấn vượt ngưỡng |
| Lỗi | Tác vụ thất bại vì lý do gì? | Tỷ lệ lỗi, SQLState, vendor code, giai đoạn thất bại |
| Chờ | Tài nguyên nào đang giữ tiến độ? | Pool pending, borrow wait, lock wait, I/O wait |

Ba nhóm có quan hệ nhưng không thay thế nhau. Một query chưa lỗi có thể đang chờ lock rất lâu. Một timeout lấy connection có thể không gửi SQL nào tới database. Một lỗi mapping có thể xảy ra sau khi database đã trả kết quả thành công.

Vận hành hiệu quả cần nhận diện tác động lên người dùng trước, sau đó thu hẹp tới cơ chế cụ thể.

## 2. Định nghĩa rõ “thời gian truy vấn”

Một đường thực thi đơn giản:

```text
Yêu cầu
  -> chờ connection
  -> tạo/chuẩn bị SQL và bind tham số
  -> execute qua JDBC
  -> fetch và ánh xạ kết quả
  -> tạo DTO/serialize
  -> hoàn tất phản hồi
```

Trong thực tế, tạo SQL có thể xảy ra trước bước lấy connection; fetch và xử lý server có thể xen kẽ; nested select có thể chạy ngay trong khi ánh xạ. Sơ đồ nhằm chỉ ra các điểm quan sát, không áp đặt thứ tự tuyệt đối cho mọi implementation.

Các khoảng cần đặt tên khác nhau:

- `request duration`: ranh giới toàn yêu cầu đã chọn.
- `mapper/executor duration`: lời gọi ở lớp MyBatis được chặn.
- `connection acquisition duration`: thời gian lấy connection.
- `JDBC execute duration`: khoảng gọi thực thi JDBC theo điểm đo.
- `result handling duration`: đọc và ánh xạ tập kết quả.
- `transaction duration`: phạm vi giao dịch theo framework.
- `commit/flush duration`: công việc ở giai đoạn tương ứng.

Không gọi một timer bao cả pool wait và mapping là “database server execution time”. Tên metric đúng giúp người đọc không suy luận quá mức từ một con số.

## 3. Hiểu các khoảng lồng nhau

Một trace minh họa có:

| Khoảng | Thời gian giả định |
| --- | ---: |
| Toàn yêu cầu | 460 ms |
| Span truy cập dữ liệu | 350 ms |
| Chờ connection bên trong span | 120 ms |
| Thực thi ban đầu | 70 ms |
| Fetch và ánh xạ sau đó | 145 ms |
| Công việc khác trong span | 15 ms |

Các đoạn con trong ví dụ được giả định tách rời để dễ giải thích. Chúng đã nằm trong 350 ms. Không cộng tiếp tất cả vào 460 ms.

Chênh lệch 110 ms ngoài span chưa tự động là serialize. Cần xem các span khác và khoảng chưa được đo.

Nếu timer MyBatis bao gồm result handling, hai timer này chồng lấn. Với tác vụ song song, tổng thời gian span còn có thể vượt thời gian yêu cầu. Phải đọc cây trace và đường thực thi quyết định hoàn tất, thay vì cộng mọi dòng thời gian.

Trong JVM, dùng đồng hồ đơn điệu như `System.nanoTime()` cho khoảng thời gian. Timestamp dùng để tìm kiếm theo thời điểm và tương quan; không lấy đồng hồ hai máy chưa được kiểm soát để đo một đoạn rất ngắn.

## 4. Metric tổng hợp cho xu hướng

Một bộ metric khởi điểm có thể gồm:

| Metric khái niệm | Cách phân nhóm hợp lý |
| --- | --- |
| Số thao tác truy cập dữ liệu | Loại thao tác, datasource, kết quả |
| Histogram thời gian thao tác | Statement id được kiểm soát, datasource, thành công/thất bại |
| Tỷ lệ lỗi | Nhóm lỗi, SQLState class nếu có |
| Thời gian lấy connection | Pool/datasource |
| Active, idle, pending connection | Pool/datasource |
| Timeout lấy connection | Pool/datasource |
| Thời gian giao dịch/commit/flush | Loại use case hoặc pool phù hợp |

Đây là tên khái niệm. Tên metric cụ thể phụ thuộc thư viện quan sát, pool và cấu hình project; cần kiểm tra metric thực tế được xuất thay vì giả định mọi hệ thống có cùng tên.

Dùng histogram/distribution phù hợp để xem p50, p95 hoặc p99. Chỉ theo dõi trung bình dễ bỏ sót một nhóm yêu cầu chậm. Cũng cần số lượng mẫu, throughput và tỷ lệ lỗi để hiểu ý nghĩa percentile.

### Kiểm soát cardinality

Statement id thường là tập tên ổn định từ mapper. Trace id, user id, đơn hàng id và SQL chứa literal có thể có vô số giá trị.

Không đặt các giá trị biến thiên lớn đó làm nhãn metric. Giữ chúng trong trace hoặc log có kiểm soát. Với SQL động, có thể dùng phân loại shape đã được thiết kế, nhưng không lấy toàn bộ chuỗi SQL tùy biến làm label.

Một metric ổn định hữu ích hơn một hệ thống metric bị tăng số chuỗi thời gian đến mức khó vận hành.

## 5. Trace để giải thích một lần chậm cụ thể

Trace cần nối được:

```text
HTTP/tác vụ
  -> service/use case
  -> mapper hoặc thao tác MyBatis
  -> lấy connection / JDBC khi có quan sát
  -> fetch, mapping hoặc công việc liên quan nếu đã đo
```

Các trường hữu ích:

- Mã tương quan/trace id.
- Statement id và loại SQL.
- Datasource hoặc vai trò database.
- Trạng thái thành công, lỗi hoặc timeout.
- Số hàng/số phần tử khi có số đo đáng tin cậy.
- Ngữ cảnh batch, cursor hoặc cache nếu cần diễn giải.

Không cần nhúng toàn bộ tham số vào span. Hình dạng đầu vào như “có bộ lọc trạng thái”, “số id trong collection” hoặc “kích thước trang” có thể đủ giải thích vì sao SQL đổi cấu trúc.

Nếu cơ chế trace không lấy mẫu mọi request, metric tổng hợp vẫn cần phản ánh workload tương ứng. Có thể giữ thêm trace lỗi hoặc chậm theo chính sách, nhưng phải hiểu việc lấy mẫu không làm bộ đếm trace trở thành tổng số yêu cầu.

Không thêm trace id tùy ý vào mọi chuỗi SQL như giải pháp mặc định. Việc thay đổi văn bản SQL có thể tác động statement reuse, dấu vân tay truy vấn và cách công cụ database gom thống kê. Ưu tiên cơ chế tương quan mà hệ thống/driver hỗ trợ phù hợp.

## 6. Ghi sự kiện chậm có cấu trúc

Một sự kiện minh họa:

```json
{
  "event": "database.operation.slow",
  "traceId": "trace-example",
  "statementId": "com.example.order.OrderMapper.findPage",
  "datasource": "primary",
  "operation": "SELECT",
  "measurement": "mapper-call",
  "durationMs": 350,
  "thresholdMs": 200,
  "success": true,
  "inputShape": {
    "pageSize": 50,
    "statusFilterPresent": true
  }
}
```

Các số chỉ minh họa, không phải ngưỡng khuyến nghị chung. Trường `measurement` giúp chỉ rõ 350 ms là khoảng nào.

Nếu các thời gian con chưa được đo, không điền số ước đoán vào các trường như `databaseTimeMs` hoặc `mappingTimeMs`. Một sự kiện trung thực về giới hạn phép đo tốt hơn một báo cáo có vẻ đầy đủ nhưng gán sai nguyên nhân.

Sự kiện chậm nên liên kết tới trace hoặc thông tin chẩn đoán, không nhất thiết chứa toàn bộ SQL và tham số. Chính sách ghi dữ liệu cần áp dụng cả với thông báo exception vì driver có thể đưa giá trị hoặc SQL vào đó.

Không log mỗi hàng kết quả để suy ra lượng dữ liệu. Cách này tạo overhead đáng kể và thường không cần thiết để phát hiện truy vấn chậm.

## 7. Chọn ngưỡng theo use case và ngân sách độ trễ

Một truy vấn 200 ms có thể quá chậm cho endpoint cần phản hồi rất nhanh, nhưng bình thường với một tác vụ báo cáo chạy nền. Cần phân loại workload thay vì đặt một ngưỡng cho mọi statement.

Cách xác định:

1. Bắt đầu từ mục tiêu độ trễ và tỷ lệ lỗi của use case.
2. Xác định phần ngân sách dành cho truy cập dữ liệu và các phụ thuộc khác.
3. Quan sát baseline và phân phối theo kích thước đầu vào.
4. Đặt ngưỡng phát hiện đủ sớm để còn hành động.
5. Điều chỉnh khi dữ liệu/workload thay đổi, không chỉ để làm biến mất cảnh báo.

Ví dụ, một API có ngân sách tổng 500 ms không thể dành 490 ms cho mỗi trong ba query đồng bộ rồi kỳ vọng luôn đạt mục tiêu. Tuy nhiên, không cộng p95 của từng query để suy ra p95 API: các percentile có thể đến từ các request khác nhau.

Cảnh báo nên gắn với tác động, thời gian kéo dài và lượng traffic đủ để đánh giá. Một mẫu chậm đơn lẻ có thể cần lưu trace; một xu hướng p95 tăng kèm pending/timeout mới là dấu hiệu vận hành khác.

Tránh cảnh báo cho từng slow log riêng lẻ gây dồn thông báo khi hệ thống đang quá tải. Có thể tổng hợp theo statement/use case và khoảng thời gian phù hợp.

## 8. Phân loại lỗi để thấy đúng vấn đề

Một lỗi có thể bị bọc qua MyBatis và Spring. Đọc cause, next exception của JDBC và thông tin batch khi liên quan.

| Nhóm lỗi | Dấu hiệu có thể gặp | Hướng điều tra |
| --- | --- | --- |
| Lấy kết nối | Timeout pool, lỗi tạo connection | Pending, active, mạng, xác thực, server |
| Binding/SQL động | Parameter/property không tồn tại, biểu thức lỗi | Chữ ký mapper, `@Param`, nhánh động |
| SQL/schema | Cú pháp, thiếu bảng/cột, quyền truy cập | SQL cuối, migration, role/schema |
| Ràng buộc dữ liệu | Vi phạm unique, khóa ngoại, NOT NULL | Mã lỗi và constraint cụ thể |
| Cạnh tranh giao dịch | Deadlock, rollback, lock wait | Giao dịch, thứ tự khóa, workload |
| Mapping/TypeHandler | Không chuyển được giá trị, lỗi setter/constructor | ResultMap, kiểu dữ liệu và giá trị |
| Commit/batch | Lỗi lúc flush/commit | Batch group, update counts, kết quả giao dịch |

Nếu có `SQLException`, lấy `SQLState`, mã lỗi nhà cung cấp và thông tin đã được xử lý phù hợp. SQLState có thể null hoặc không đủ chi tiết; không ép mọi lỗi vào một nhóm dựa trên tên wrapper ngoài cùng.

Theo dõi tỷ lệ lỗi theo nhóm giúp phân biệt sự cố hạ tầng với lỗi dữ liệu nghiệp vụ. Một vi phạm unique đã được ứng dụng xử lý theo hợp đồng có thể không cùng mức nghiêm trọng với mất kết nối hàng loạt, dù cả hai đều có ngoại lệ JDBC.

Không biến mọi lỗi ràng buộc thành cùng một thông báo “đã tồn tại”. Constraint cụ thể quyết định ý nghĩa thực tế.

## 9. Phân biệt các thời gian chờ

### 9.1. Chờ connection

Tác vụ chưa được cấp connection. Nếu timeout ở đây, SQL của thao tác đó có thể chưa hề tới database.

Đối chiếu pool active/pending, thời gian giữ connection và trạng thái server. Tăng pool chỉ phù hợp khi có bằng chứng database còn năng lực và tổng ngân sách kết nối cho phép.

### 9.2. Chờ lock

Tác vụ có connection nhưng bị một giao dịch khác chặn. CPU database có thể không cao trong khi độ trễ rất lớn.

Cần tìm tác vụ bị chặn, tác vụ giữ khóa, tuổi giao dịch và SQL liên quan. Chỉ xem mức sử dụng CPU sẽ bỏ sót loại sự cố này.

### 9.3. Chờ I/O hoặc mạng

Query có thể phải đọc nhiều dữ liệu hoặc chờ truyền kết quả. Đối chiếu kế hoạch, buffer/I/O, lượng kết quả và metric mạng/driver phù hợp.

Thời gian trong `executeQuery()` không phải lúc nào cũng bao toàn bộ fetch. Một driver trả kết quả ban đầu nhanh rồi đọc nhiều đợt có thể làm độ trễ nằm chủ yếu ở lúc duyệt ResultSet.

### 9.4. Chờ do ứng dụng giữ tài nguyên

Một giao dịch đã lấy connection rồi gọi dịch vụ ngoài, chờ khóa Java hoặc xử lý từng hàng chậm sẽ giữ connection mà không nhất thiết chạy SQL liên tục.

Đối chiếu trace toàn giao dịch với hoạt động database. Cần rút ngắn phạm vi giữ tài nguyên hoặc thay thiết kế theo nghiệp vụ, thay vì chỉ thay query timeout.

## 10. Đặt điểm quan sát đúng cho cursor, lazy loading và batch

### Cursor

Timer của method trả cursor thường không gồm toàn bộ thời gian đọc hàng. Theo dõi thêm thời gian đến hàng đầu, thời gian tiêu thụ, số hàng đã đọc và thời điểm đóng.

Nếu ứng dụng xử lý mỗi hàng bằng thao tác chậm bên ngoài database, thời gian vòng lặp không thể được gán toàn bộ cho mapping. Cần ranh giới quan sát rõ giữa lấy hàng và xử lý hàng.

### Lazy loading

Getter hoặc serializer có thể kích hoạt SQL sau khi service trả về. Trace yêu cầu cần đủ dài để thấy phần đó, và nên có cách nhận biết query lặp theo quan hệ.

Một truy vấn lazy thành công ngoài phạm vi ban đầu chưa chứng minh nó cùng giao dịch. Quan sát thời điểm tải còn hỗ trợ kiểm tra tính nhất quán dữ liệu, không chỉ hiệu năng.

### Batch

Các lời gọi `update` có thể chỉ đưa dữ liệu vào batch. Theo dõi flush và commit, số nhóm batch và lỗi xảy ra ở giai đoạn nào.

Không báo thành công toàn nghiệp vụ chỉ vì mọi mapper call trước flush đều trả về bình thường. Tương tự, một lỗi commit có thể để lại kết quả chưa xác định từ góc nhìn client trong một số sự cố kết nối; cần quy trình kiểm tra/idempotency phù hợp khi xử lý lại.

## 11. Timeout là tín hiệu cần giải thích

| Timeout | Điều nó thường giới hạn |
| --- | --- |
| Borrow/connection acquisition | Chờ lấy connection từ pool |
| Statement/query | Thực thi JDBC theo hỗ trợ driver |
| Transaction | Phạm vi giao dịch theo framework |
| Socket/network | Chờ I/O theo driver và cấu hình |
| Request deadline | Toàn yêu cầu ở tầng ứng dụng/hạ tầng |

Tên gọi tương tự không có nghĩa là cùng semantics. Driver và framework có thể khác về hủy truy vấn, rollback và thời điểm giải phóng tài nguyên.

Một request hết deadline không tự bảo đảm SQL server đã dừng. Cần kiểm tra cơ chế truyền cancellation, query đang chạy sau timeout và tình trạng connection được trả về pool.

Không retry mọi timeout tức thì. Nếu nguyên nhân là quá tải, retry có thể tăng hàng chờ; nếu thao tác ghi đã có tác dụng mà client chưa nhận kết quả, retry có thể lặp tác dụng phụ. Chính sách retry phải xét lỗi, giao dịch, idempotency và ngân sách thời gian còn lại.

## 12. Một bảng điều tra ban đầu

| Quan sát phối hợp | Bước tiếp theo |
| --- | --- |
| Request chậm, pool wait cao, server còn dư | Kiểm tra giới hạn pool và thời gian giữ, thử thay đổi có kiểm soát |
| Request chậm, pool pending cao, server bận | Tìm truy vấn/workload gây quá tải, giới hạn đồng thời |
| SQL ít CPU nhưng lock wait cao | Xác định blocker và giao dịch giữ lâu |
| Execute ngắn, result handling dài | Xem lượng hàng/cột, fetch, TypeHandler và CPU Java |
| Nhiều query cùng id tăng theo trang | Kiểm tra N+1 và truy vấn gom |
| Service nhanh, HTTP chậm, SQL xuất hiện lúc serialize | Kiểm tra lazy relation và DTO |
| Mapper ghi nhanh, flush/commit chậm | Kiểm tra batch, log giao dịch, lock và storage |
| Lỗi schema tăng ngay sau deploy | Đối chiếu migration, SQL và cấu hình môi trường |

Bảng dùng để đặt giả thuyết, không phải tự động chọn biện pháp. Mỗi kết luận cần bằng chứng từ cùng một giai đoạn sự cố.

## 13. Dashboard và cảnh báo nên phục vụ hành động

Một dashboard khởi điểm có thể đặt cùng màn hình:

- Traffic, độ trễ và tỷ lệ lỗi theo use case.
- Những statement có đóng góp lớn vào độ trễ hoặc số lần thực thi.
- Pool active/idle/pending, borrow wait và timeout.
- Giao dịch dài, commit/flush và query đang chờ ở server.
- Tình trạng CPU/I/O/lock của database.
- Mốc deploy, migration hoặc thay đổi cấu hình quan trọng.

“Statement có nhiều slow event” và “statement có tổng đóng góp thời gian lớn” là hai cách nhìn khác nhau. Một query rất chậm nhưng hiếm và một query hơi chậm nhưng chạy hàng triệu lần có ưu tiên khác nhau theo tác động.

Cảnh báo cần có chủ sở hữu, ngữ cảnh và hướng kiểm tra. Một thông báo chỉ ghi “DB > 200 ms” mà không có khoảng thời gian, datasource, ảnh hưởng hay liên kết dashboard sẽ khó xử lý.

Dùng cửa sổ quan sát đủ để phân biệt biến động ngắn và sự cố kéo dài; kết hợp tỷ lệ với lượng mẫu tối thiểu khi cần. Tránh điều chỉnh ngưỡng chỉ để ngừng cảnh báo mà chưa hiểu nguyên nhân.

## 14. Kiểm thử chính cơ chế quan sát

Bộ quan sát cần được kiểm tra trước khi phụ thuộc vào nó trong sự cố:

1. Cho một truy vấn đại diện chạy chậm có kiểm soát trong môi trường thử.
2. Xác nhận metric, trace và sự kiện chậm dùng cùng ranh giới đã mô tả.
3. Tạo lỗi binding, lỗi JDBC và timeout pool phù hợp để kiểm tra phân loại.
4. Kiểm tra trace id qua lời gọi đồng bộ và tác vụ bất đồng bộ.
5. Xác minh không ghi dữ liệu ngoài chính sách và không tạo nhãn metric vô hạn.
6. Đo overhead khi bật/tắt mức quan sát dự kiến.
7. Kiểm tra cursor/batch không bị báo thành công trước khi công việc cần thiết hoàn tất.

Trong mã đo, việc xuất metric/log không được che ngoại lệ gốc hoặc làm thay đổi giao dịch. Nếu collector gặp lỗi, hệ thống cần cách xử lý riêng phù hợp thay vì ném một lỗi quan sát thay cho lỗi database ban đầu.

## 15. Quy trình ứng phó ngắn

1. Xác nhận tác động: use case, traffic, độ trễ và tỷ lệ lỗi.
2. Xác định nơi chờ: pool, server, mạng/fetch hay ứng dụng.
3. Chọn trace và statement đại diện, đọc cause cùng mã JDBC nếu có.
4. Đối chiếu thay đổi gần thời điểm bắt đầu và workload thực tế.
5. Chọn biện pháp phù hợp bằng chứng: giảm tải, sửa SQL, rút ngắn giao dịch hoặc điều chỉnh tài nguyên trong ngân sách.
6. Theo dõi cả phục hồi lẫn tác dụng phụ, rồi xác nhận bằng cùng số đo ban đầu.
7. Lưu kết luận và bổ sung kiểm thử/quan sát cần thiết cho lần sau.

Theo dõi tốt không dừng ở việc phát hiện một query vượt ngưỡng. Nó cần giải thích công việc đang chờ ở đâu, thất bại theo cơ chế nào và ảnh hưởng gì tới yêu cầu. Với MyBatis, việc giữ rõ ranh giới mapper, JDBC, ánh xạ và giao dịch là nền tảng để các số đo dẫn tới hành động đúng.
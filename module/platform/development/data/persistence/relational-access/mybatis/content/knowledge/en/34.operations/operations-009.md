# Lập quy trình xử lý cache cũ, thiếu kết nối và timeout

Ba sự cố dễ bị nhầm với nhau trong ứng dụng MyBatis là trả dữ liệu cũ, không lấy được connection và truy vấn hết thời gian chờ. Chúng còn có thể nối tiếp thành một chuỗi: xóa cache diện rộng làm database nhận thêm tải, connection bị giữ lâu, rồi request bắt đầu timeout.

Một quy trình vận hành cần giúp người xử lý xác định đúng giai đoạn lỗi, thu đủ bằng chứng, chọn một biện pháp có phạm vi rõ và xác minh rằng cả dữ liệu lẫn tài nguyên đã phục hồi. “Restart xong hết lỗi” chưa giải thích nguyên nhân và chưa chứng minh vấn đề không tái xuất hiện.

Bài học thuộc chương **Vận hành** của **MYBATIS**, xây dựng một runbook cho ba nhánh sự cố, có xét vòng đời `SqlSession`, cache, transaction, pool, JDBC driver và tích hợp Spring Boot.

## 1. Chuẩn bị thông tin trước khi có sự cố

Runbook nên có các thông tin đã xác định sẵn:

| Thông tin | Nội dung cần ghi |
|---|---|
| Phạm vi ứng dụng | Service, môi trường, instance và release |
| Đường dữ liệu | Datasource, factory, database, schema, primary/replica nếu có |
| Ngưỡng vận hành | Latency mục tiêu, timeout, tải bình thường và ngân sách connection |
| Chính sách cache | L1/L2, provider, nguồn ghi, độ mới được chấp nhận |
| Đường chẩn đoán | Dashboard, trace, logger statement và thông tin phiên bản driver |
| Biện pháp có thể dùng | Giới hạn tải, bỏ qua cache có kiểm soát, cấu hình pool/timeout, xử lý query |
| Điều kiện kết thúc | Dữ liệu đúng, tài nguyên ổn định và tỷ lệ lỗi trở về mức chấp nhận |

Những thông tin này giúp tránh việc trong lúc sự cố mới phải đoán mapper đang dùng factory nào hoặc cache có chia sẻ giữa các instance không.

Một thay đổi vận hành cần ghi lại thời điểm, phạm vi, giá trị trước/sau và kết quả quan sát. Thay nhiều thông số cùng lúc làm mất khả năng biết yếu tố nào có tác dụng.

## 2. Phân loại theo giai đoạn, không chỉ theo chữ timeout

```mermaid
flowchart TD
    A[Phát hiện kết quả cũ hoặc lỗi request] --> B{Kết quả sai độ mới?}
    B -->|Có| C[So sánh phiên bản dữ liệu và đường đọc]
    B -->|Không| D{Đã lấy được connection?}
    D -->|Chưa| E[Điều tra pool, mở kết nối và datasource]
    D -->|Rồi| F{Đang chờ execute, khóa, mạng hay đọc kết quả?}
    F --> G[Điều tra timeout theo đúng giai đoạn]
    C --> H[Kiểm tra cache, transaction và replica]
    E --> I[Giảm áp lực và tìm nơi giữ connection]
    G --> J[Xác định câu lệnh và kết quả transaction]
```

Một exception ngoài cùng có thể bọc nhiều nguyên nhân. Đọc chuỗi cause, SQLState, mã lỗi driver và thông tin pool nếu có.

### Những phân biệt quan trọng

| Triệu chứng | Không được tự kết luận |
|---|---|
| Không lấy được connection trong thời gian cấu hình | Chưa đủ để nói driver hỏng hoặc cần tăng pool |
| Request timeout | Chưa biết SQL đã bị hủy hoặc transaction đã rollback |
| Database có giá trị mới nhưng API trả cũ | Chưa biết cache MyBatis là tầng gây ra; có thể là transaction, replica hoặc cache khác |
| Có log Parameters | Chưa chứng minh batch đã flush hoặc transaction đã commit |
| Không có log SQL mới | Có thể là cache hit, sai logger hoặc chưa tới JDBC |

## 3. Bộ bằng chứng tối thiểu cho mọi nhánh

Thu thập trong phạm vi cần thiết:

- Thời điểm bắt đầu và khoảng thời gian bị ảnh hưởng.
- Trace hoặc diagnostic ID, instance và release xử lý.
- Statement ID và datasource/factory thực tế.
- Loại thao tác: đọc, ghi, batch hay cursor.
- Exception gốc, SQLState và mã vendor khi có.
- Mức tải, tỷ lệ lỗi, latency và trạng thái pool cùng thời điểm.
- Những thay đổi gần nhất: release, migration, cache, driver, pool hoặc nguồn tải.

Với dữ liệu cũ, thêm version hoặc giá trị đối chiếu đủ để xác định độ mới. Với lỗi ghi, thêm khóa nghiệp vụ hoặc ID công việc dùng để kiểm tra trạng thái sau lỗi.

Không mặc định bật TRACE cho toàn bộ mapper. SQL log có thể chứa tham số và dữ liệu kết quả; nếu cần, bật đúng statement và khôi phục sau khi lấy đủ bằng chứng.

## 4. Runbook A: ứng dụng trả dữ liệu cũ

### A1. Xác minh có thật sự cùng một dữ liệu không

Đối chiếu ID, tenant, bộ lọc, nguồn dữ liệu và quyền đọc. Trước khi gọi là stale, cần loại trừ việc request đang đọc nhầm tenant, nhầm schema hoặc một bản ghi khác có mã hiển thị tương tự.

Nếu hệ thống có version của bản ghi, so sánh version đáng tin cậy thay vì chỉ nhìn timestamp giữa các máy. Đồng hồ và cách cập nhật thời gian có thể khác nhau.

Ví dụ câu đọc đối chiếu:

```sql
SELECT id, tenant_id, display_name, version
FROM customer
WHERE tenant_id = ?
  AND id = ?;
```

Đường đối chiếu phải đọc đúng nguồn có thẩm quyền theo kiến trúc. Đọc từ một replica khác không đủ để chứng minh primary và API đang mâu thuẫn.

### A2. Xác minh write đã hoàn tất ở phạm vi nào

Kiểm tra transaction đã commit bình thường chưa, hay mới flush, mới trả khỏi mapper hoặc sau đó bị rollback.

Nếu lỗi kết nối xuất hiện gần commit, không tự suy ra dữ liệu chắc chắn chưa được ghi. Đối chiếu trạng thái bằng khóa công việc hoặc khóa nghiệp vụ trước khi retry thao tác ghi.

### A3. Xác định tầng nào có thể trả giá trị cũ

| Tầng | Dấu hiệu và cách khoanh vùng |
|---|---|
| Local cache của `SqlSession` | Lặp lại trong cùng session/transaction không tạo JDBC query mới |
| Cache cấp hai MyBatis | Session mới vẫn dùng kết quả namespace đã cache |
| Cache ứng dụng hoặc HTTP | Mapper có thể không được gọi ở request đang xem |
| Database replica | SQL chạy thật nhưng nguồn đọc chưa thấy commit từ writer |
| Snapshot transaction | Cùng transaction có thể tiếp tục thấy phiên bản theo mức cô lập |
| Sai routing/key | Cùng truy vấn bề ngoài nhưng nguồn dữ liệu hoặc ngữ cảnh khác |

Không dùng việc tắt một cache làm bằng chứng rằng mọi tầng cache còn lại đã được bỏ qua.

### A4. Kiểm tra local cache và L2 đúng cách

Các điểm cần nhớ:

```text
SqlSession.clearCache(): xóa local cache của session đó.
useCache=false: điều khiển sử dụng cache cấp hai của statement.
localCacheScope=STATEMENT: giới hạn tái sử dụng local cache theo statement.
```

`useCache=false` không tự làm local cache mất hiệu lực. Một đường đọc cần đối chiếu độ mới nên được thiết kế với session và transaction phù hợp; không tự mở thêm session trong một transaction đang chạy rồi coi đó là cùng một ngữ cảnh đọc.

Với L2, kiểm tra:

- Writer và reader có dùng cùng phạm vi cache không?
- Một namespace khác có ghi vào bảng mà truy vấn đang đọc không?
- Có writer bằng JDBC trực tiếp, job hoặc ứng dụng khác không?
- Có nhiều instance dùng các cache bộ nhớ riêng không?
- Cache key có thể hiện tenant hoặc ngữ cảnh dữ liệu không?
- Một reader cũ có thể công bố lại dữ liệu cũ sau invalidation không?

MyBatis không tự xây dựng đồ thị phụ thuộc bảng xuyên mọi namespace và mọi ứng dụng.

### A5. Chọn biện pháp tạm thời có phạm vi rõ

Tùy cơ chế đã triển khai, có thể:

- Bỏ qua cache cho đường đọc cụ thể trong phạm vi cần đối chiếu.
- Làm hết hiệu lực entry nếu provider hỗ trợ thao tác đúng key.
- Làm hết hiệu lực cache namespace liên quan nếu đó là phạm vi thực tế có thể kiểm soát.
- Chuyển một đường đọc sang nguồn có thẩm quyền khi kiến trúc đã hỗ trợ và cho phép.
- Giảm hoặc tạm dừng nguồn cập nhật gây lệch trong lúc sửa cơ chế đồng bộ theo thiết kế.

Trước khi clear namespace hoặc nhiều instance, ước lượng tải cache miss sẽ dồn xuống database. Một lần clear diện rộng có thể làm phát sinh sự cố pool và timeout mới.

Clear cache chỉ là biện pháp xử lý trạng thái hiện tại. Nếu nguồn cập nhật ngoài phạm vi vẫn không phát invalidation, dữ liệu cũ sẽ tái xuất hiện.

### A6. Xác minh phục hồi

Dùng một thay đổi kiểm thử có kiểm soát hoặc một cập nhật thực tế đã biết trạng thái để kiểm tra:

1. Commit được xác nhận ở nguồn ghi.
2. Reader cần phục vụ nhận đúng version theo hợp đồng.
3. Các instance liên quan đều có hành vi phù hợp.
4. Ghi rồi rollback không công bố dữ liệu chưa commit.
5. Không có đợt tăng cache miss gây quá tải kéo dài.

Nếu dùng khoảng hết hạn, đo thời gian từ cập nhật đến khi nhìn thấy giá trị mới. Không coi `flushInterval` của MyBatis là một cam kết tự động về độ mới tối đa của toàn hệ thống.

## 5. Runbook B: thiếu connection hoặc chờ pool quá lâu

### B1. Phân biệt chờ pool với mở kết nối

Hai lỗi khác nhau:

```text
Không mượn được connection sẵn có trong thời gian chờ của pool.
```

và:

```text
Pool hoặc driver không mở được connection mới tới database.
```

Nhánh thứ hai có thể liên quan mạng, xác thực, TLS, server hoặc giới hạn connection. Nhánh thứ nhất có thể do mọi connection đang bị giữ lâu, tải tăng hoặc connection không được trả lại.

### B2. Quan sát các chỉ số cùng thời điểm

| Chỉ số | Cách diễn giải |
|---|---|
| Active/leased connection | Connection đang được mượn; không có nghĩa tất cả đều đang chạy SQL |
| Idle connection | Connection sẵn sàng cho mượn trong pool |
| Pending/waiting | Số luồng hoặc yêu cầu đang chờ mượn |
| Acquisition time | Thời gian chờ mượn connection |
| Usage/hold time | Thời gian một connection bị giữ trước khi trả |
| Connection creation failures | Khả năng mở thêm kết nối có vấn đề |
| Database session/lock state | Server đang bận SQL, chờ khóa hay idle trong transaction |

Mẫu `active` chạm trần, `idle=0`, `pending` tăng là dấu hiệu bão hòa, chưa đủ để xác định nguyên nhân gốc.

### B3. Tìm ai đang giữ connection

Liên hệ trace, thread và session database nếu hệ thống hỗ trợ. Các nguyên nhân thường cần kiểm tra:

- Query chậm hoặc bị chặn bởi lock.
- Transaction quá dài.
- Batch lớn hoặc commit chậm.
- Cursor/stream còn đang được tiêu thụ.
- Mã tự quản lý session hoặc resource không đóng đúng vòng đời.
- Sau khi đã lấy connection, service tiếp tục chờ một API ngoài trong transaction.

Leak detection nếu đã được cấu hình có thể chỉ ra một connection bị giữ lâu. Một cảnh báo như vậy không tự chứng minh có leak vĩnh viễn; transaction hợp lệ nhưng quá dài cũng có thể kích hoạt nó.

### B4. Ước lượng nhu cầu từ thời gian giữ connection

Một ước lượng trung bình theo quan hệ hàng đợi:

```text
Số connection đang bị giữ trung bình
≈ số lượt cần connection mỗi giây × thời gian giữ trung bình mỗi lượt
```

Ví dụ giả định:

```text
100 lượt/giây × 0,08 giây = khoảng 8 connection trung bình.
100 lượt/giây × 0,8 giây  = khoảng 80 connection trung bình.
```

Đây không phải công thức chọn pool size chỉ bằng trung bình; vẫn cần xét độ biến thiên, mức đồng thời và năng lực database. Nó cho thấy một transaction chậm hơn có thể làm pool cạn mà lưu lượng không tăng.

Dùng thời gian giữ connection cho phép tính này, không thay bằng toàn bộ request time nếu request có nhiều giai đoạn chưa sử dụng database.

### B5. Giảm áp lực trước khi tăng pool

Các biện pháp theo nguyên nhân có thể gồm:

- Giới hạn số công việc nền hoặc writer chạy đồng thời.
- Tạm giảm nguồn tải không cần thiết theo cơ chế vận hành có sẵn.
- Chia nhỏ phạm vi transaction hoặc batch khi đúng hợp đồng nghiệp vụ.
- Kết thúc query gây tắc theo cơ chế quản trị database và hiểu rõ transaction liên quan.
- Sửa việc giữ connection trong lúc chờ công việc ngoài database.
- Sửa vòng đời cursor, session hoặc resource bị giữ sai.

Không tự tăng pool trên mọi replica chỉ vì thấy pending. Ngân sách tổng phải xét toàn bộ instance, job và nhu cầu vận hành:

```text
Tổng giới hạn pool của các instance
+ connection của job và dịch vụ khác
+ phần dành cho vận hành
phải nằm trong ngân sách connection được database hỗ trợ cho workload.
```

Ngân sách đó còn chịu giới hạn CPU, I/O và khả năng phục vụ truy vấn, không chỉ con số connection tối đa mà server cho phép mở.

Autoscaling ứng dụng cũng làm tăng tổng connection tiềm năng nếu mỗi instance có pool riêng.

### B6. Xác minh phục hồi

Theo dõi trong một khoảng tải đại diện:

- Pending và acquisition latency trở về mức mục tiêu.
- Connection được trả lại sau transaction hoặc sau khi tiêu thụ cursor.
- Thời gian giữ connection không tiếp tục tăng.
- Database không bị đẩy vào quá tải nặng hơn.
- Tỷ lệ timeout giảm mà không chỉ do request bị loại ở tầng khác.

Nếu chỉ restart làm các connection biến mất nhưng mẫu giữ lâu vẫn còn, sự cố chưa được xử lý tận gốc.

## 6. Runbook C: timeout

### C1. Xác định loại timeout

| Loại timeout | Giai đoạn liên quan | Điều chưa được bảo đảm khi timeout xảy ra |
|---|---|---|
| Chờ connection từ pool | Mượn tài nguyên | Không nói được mọi thao tác trước đó trong request có bị hoàn tác không |
| Mở connection/login | Kết nối và xác thực | Chưa phải bằng chứng lỗi SQL mapper |
| Statement/query | Thực thi JDBC theo hỗ trợ của driver | Không tự chứng minh mọi công việc server đã dừng tức thời |
| Lock timeout | Chờ khóa ở database | Cần kiểm tra trạng thái transaction và thao tác khác trong transaction |
| Socket/read timeout | Giao tiếp hoặc đọc dữ liệu | Có thể chưa biết server đã thực hiện ghi đến đâu |
| Transaction timeout | Ngân sách transaction theo cơ chế tích hợp | Không phải lúc nào cũng là ngắt tức thời mọi mã Java |
| Deadline request/job | Toàn bộ thao tác ở tầng gọi | JDBC và transaction không tự bị hủy chỉ vì client đã bỏ chờ |

Đơn vị cấu hình cũng khác nhau giữa thành phần. Không so hai giá trị số khi chưa biết chúng là giây hay mili giây.

### C2. Lập timeline thay vì chỉ nhìn tổng thời gian

Một request có thể đi qua:

```text
Chờ xử lý -> chờ connection -> prepare/bind -> execute/chờ lock
-> đọc kết quả -> mapping -> công việc ngoài database -> trả response
```

Nếu phần lớn thời gian là chờ connection, tăng timeout statement không giải quyết được nút thắt đó. Nếu query thực thi nhanh nhưng đọc một result set lớn rất lâu, chỉ xem kế hoạch bắt đầu query có thể bỏ qua phần đọc và mapping.

Liên hệ các mốc theo cùng trace, instance và statement. Tránh ghép hai dòng log từ request khác nhau thành một timeline giả.

### C3. Kiểm tra timeout MyBatis ở đúng phạm vi

Ví dụ cấu hình Spring Boot:

```yaml
mybatis:
  configuration:
    default-statement-timeout: 5

spring:
  datasource:
    hikari:
      connection-timeout: 2000
```

Trong ví dụ:

- `default-statement-timeout` của MyBatis là số giây cho timeout statement theo cơ chế JDBC.
- `connection-timeout` của Hikari là thời gian chờ mượn connection, tính bằng mili giây.

Các giá trị chỉ minh họa sự khác nhau về phạm vi và đơn vị, không phải cấu hình đề xuất cho mọi ứng dụng.

Một statement có thể khai báo riêng:

```xml
<select id="findRecentOrders"
        resultType="example.api.OrderSummary"
        timeout="3">
    SELECT id, created_at, total_amount
    FROM sales_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
    ORDER BY created_at DESC, id DESC
    LIMIT #{pageSize,jdbcType=INTEGER}
</select>
```

SQL dùng `LIMIT` là ví dụ cho dialect hỗ trợ. `timeout="3"` là timeout statement tính bằng giây, không phải giới hạn ba giây cho toàn bộ endpoint.

Transaction có thể áp dụng thêm thời gian còn lại lên statement theo cơ chế tích hợp. Driver quyết định cách hỗ trợ `Statement.setQueryTimeout`; cần kiểm chứng hành vi hủy và đọc kết quả với driver đang chạy.

### C4. Phân biệt truy vấn chậm với truy vấn bị chặn

Kiểm tra:

- Query đang dùng CPU/I/O hay chờ lock?
- Có transaction khác giữ khóa lâu không?
- Execution plan có scan, sort hoặc join lớn không?
- Số hàng và cột tải có vượt nhu cầu không?
- Batch hoặc generated keys có làm một lần thực thi dài không?
- Có thay đổi dữ liệu, thống kê hoặc index gần thời điểm lỗi không?

Với lock wait, chỉ tối ưu câu select đang chờ có thể không xử lý được transaction đang giữ khóa. Cần xác định cả phía chặn và phía bị chặn.

### C5. Đặt ngân sách timeout theo đường gọi

Nếu endpoint có deadline ngắn, không hợp lý khi mỗi một trong nhiều truy vấn tuần tự đều được chờ gần bằng toàn bộ deadline đó.

Thiết kế ngân sách cần để lại thời gian cho:

- Chờ connection trong mức cho phép.
- Các statement thực tế cần chạy.
- Đọc và ánh xạ dữ liệu.
- Rollback, đóng resource và trả phản hồi.
- Các công việc ngoài database có liên quan.

Không tăng tất cả timeout để làm tỷ lệ lỗi trông thấp hơn. Request có thể giữ connection và khóa lâu hơn, làm các request khác chờ nhiều hơn.

### C6. Xác minh công việc đã dừng hoặc đã hoàn tất

Khi caller timeout, kiểm tra query còn chạy trên database không và transaction đã được hoàn tất thế nào. Cơ chế cancel phụ thuộc driver và hệ quản trị; đóng một kết nối hoặc kết thúc một session cũng có ảnh hưởng transaction cần hiểu rõ.

Đặc biệt với thao tác ghi, nếu không biết commit đã diễn ra hay chưa, đối chiếu trạng thái theo khóa nghiệp vụ hoặc ID công việc trước khi phát lại.

## 7. Quy tắc retry cho cả ba nhánh

| Tình huống | Cách suy nghĩ về retry |
|---|---|
| Cache trả dữ liệu cũ | Retry cùng đường cache có thể tiếp tục trả dữ liệu cũ; cần xử lý đường đọc hoặc invalidation |
| Pool đang cạn | Retry ngay làm hàng đợi tăng; cần giới hạn đồng thời và backoff có giới hạn nếu được thiết kế |
| Deadlock hoặc lỗi transaction đã bị rollback theo cơ chế database | Có thể thiết kế retry toàn đơn vị transaction khi mọi hiệu ứng liên quan phù hợp |
| Timeout hoặc mất kết nối gần một thao tác ghi | Kết quả có thể chưa xác định; cần đối chiếu trạng thái và tính idempotent |
| Lỗi SQL, mapping hoặc dữ liệu không hợp lệ | Retry không sửa được nguyên nhân |

Một chính sách retry cần có số lần tối đa, giới hạn tổng thời gian và cách giãn nhịp phù hợp. Không retry vô hạn trong khi caller đã hết deadline.

Với batch, update count hoặc một lỗi giữa nhóm không tự cho biết toàn bộ công việc bền vững ra sao. Phải xét transaction nào đã commit và checkpoint nào đã được ghi.

Nếu transaction có tác động ngoài database, không giả định chạy lại transaction sẽ không lặp tác động đó. Tính idempotent và cách phối hợp hiệu ứng là một phần của thiết kế retry, không phải một tùy chọn chỉ của MyBatis.

## 8. Tránh chuỗi xử lý làm sự cố lan rộng

Một chuỗi thường gặp:

```mermaid
flowchart LR
    A[Xóa cache diện rộng] --> B[Cache miss tăng mạnh]
    B --> C[Database nhận nhiều query hơn]
    C --> D[Connection giữ lâu và pool cạn]
    D --> E[Timeout tăng]
    E --> F[Retry đồng loạt]
    F --> C
```

Để ngắt chuỗi, có thể cần giảm nguồn tải hoặc giới hạn đồng thời trước khi thực hiện invalidation lớn. Nếu có cơ chế nạp cache trước, giới hạn tốc độ theo năng lực database thay vì tạo một đợt query đồng thời mới.

Tương tự, tăng pool trong khi database đã quá tải có thể đưa thêm nhiều query vào hệ đang chậm. Tăng timeout trong khi pool cạn có thể làm luồng chờ lâu hơn. Mỗi thay đổi phải gắn với nút thắt đã được quan sát.

## 9. Ghi nhận sự cố bằng một mẫu ngắn

Một mẫu có thể dùng trực tiếp trong hồ sơ vận hành:

```text
Phạm vi:
- Môi trường / instance / release:
- Datasource / factory / database:
- Statement hoặc nhóm thao tác:

Triệu chứng:
- Bắt đầu quan sát:
- Dữ liệu cũ, thiếu connection hay timeout ở giai đoạn nào:
- Tải và mức ảnh hưởng:

Bằng chứng:
- Trace hoặc diagnostic ID:
- Exception gốc / SQLState / mã vendor:
- Version dữ liệu đối chiếu, nếu có:
- Pool active / idle / pending / hold time:
- Trạng thái query, lock và transaction:

Biện pháp:
- Thời điểm và phạm vi:
- Giá trị hoặc trạng thái trước / sau:
- Kết quả quan sát:
- Cách khôi phục cấu hình tạm:

Xác minh:
- Dữ liệu và transaction:
- Tài nguyên, latency và tỷ lệ lỗi:
- Công việc ghi cần đối chiếu hoặc tiếp tục:
- Nguyên nhân cần sửa dài hạn:
```

Mẫu này giữ bằng chứng và hành động tách biệt. Một giả thuyết như “có thể leak” không nên được ghi như nguyên nhân đã xác nhận nếu mới chỉ thấy pool đầy.

## 10. Chuẩn bị phép diễn tập trước khi áp dụng lên lưu lượng thật

Trong môi trường kiểm thử phù hợp, có thể diễn tập:

### Cache cũ

Đọc để tạo cache, ghi qua đúng phạm vi, ghi qua một nguồn ngoài phạm vi, rồi kiểm tra reader theo hợp đồng. Xác nhận `clearCache`, bỏ qua L2 và kết thúc transaction có tác động khác nhau.

### Pool cạn

Giữ một số connection trong một tác vụ kiểm thử có kiểm soát, tạo yêu cầu chờ rồi xác nhận acquisition timeout và metric. Sau khi giải phóng, kiểm tra pool phục hồi và các resource được đóng đúng.

### Timeout

Tạo một truy vấn hoặc lock wait trong môi trường dành cho thử nghiệm, kiểm tra exception, cancellation và kết quả transaction. Với ghi, xác nhận cách đối chiếu trạng thái và retry không tạo dữ liệu trùng.

Không dùng thời gian ngủ rất ngắn làm bằng chứng duy nhất cho một lịch đồng thời. Dùng điểm đồng bộ hoặc cơ chế điều khiển test để biết connection, lock hoặc reader đang ở trạng thái nào.

Các phép thử với database và driver đích đặc biệt quan trọng cho cancellation, socket timeout, batch và generated keys. Mock mapper không kiểm tra được những hành vi đó.

## 11. Điều kiện đóng sự cố

Chỉ kết thúc khi đã có bằng chứng phù hợp với nhánh sự cố:

- Dữ liệu trả về đáp ứng hợp đồng độ mới và các thao tác ghi không còn trạng thái chưa xác định cần xử lý.
- Pool có thể cấp và thu hồi connection ổn định dưới tải đại diện.
- Timeout và latency trở về ngưỡng vận hành đã xác định.
- Không có query hoặc transaction bị bỏ quên đang giữ tài nguyên.
- Những mức log, feature flag hoặc cấu hình tạm được khôi phục hoặc chuyển thành thay đổi có chủ đích.
- Nguyên nhân đã được xác nhận hoặc phần còn chưa biết được ghi rõ cùng việc cần làm tiếp.

Một quy trình tốt không chọn sẵn “xóa cache”, “tăng pool” hay “tăng timeout” làm câu trả lời. Nó giúp xác định dữ liệu đang cũ ở tầng nào, connection bị giữ ở đâu và thời gian bị tiêu tốn trong giai đoạn nào, rồi chọn biện pháp đúng với bằng chứng đó.
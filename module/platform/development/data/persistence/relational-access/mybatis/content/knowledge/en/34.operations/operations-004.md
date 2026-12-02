# Quan sát connection pool, giao dịch dài và chờ khóa

Một lời gọi Mapper chậm có thể chưa tới database vì đang đợi connection. Nó cũng có thể đã gửi SQL nhưng đang chờ khóa của một giao dịch khác. Ngược lại, connection có thể bị giữ nhiều giây trong khi database gần như không chạy câu SQL nào, vì ứng dụng đang gọi dịch vụ ngoài bên trong giao dịch.

Vận hành MyBatis hiệu quả cần nhìn đồng thời ba vòng đời: mượn/trả connection, bắt đầu/kết thúc giao dịch và thực thi/chờ của từng SQL. Chỉ nhìn số connection active hoặc một dòng slow SQL thường không đủ để xác định nguyên nhân.

Bài này hướng dẫn kết hợp metrics pool, trace giao dịch và trạng thái database để phân biệt các tình huống đó, với ví dụ HikariCP, Spring và PostgreSQL.

## 1. Ba loại thời gian cần tách riêng

```text
Request bắt đầu
      |
      | chờ lấy connection
      v
Connection được mượn
      |
      | giữ connection: SQL + chờ khóa + xử lý ứng dụng
      v
Commit/rollback và trả connection
      |
      v
Request hoàn tất
```

Ranh giới giao dịch và thời điểm lấy connection không luôn trùng nhau. Một số cấu hình lấy connection khi bắt đầu giao dịch, một số dùng cơ chế lấy muộn. Phải quan sát cấu hình và timeline thực tế của ứng dụng.

| Thời gian | Ý nghĩa | Không nên nhầm với |
| --- | --- | --- |
| Acquisition/wait | Thời gian để mượn được connection | Thời gian database chạy SQL |
| Usage/hold | Khoảng thời gian connection nằm ở bên mượn | Tổng thời gian SQL thuần |
| Transaction duration | Từ khi giao dịch bắt đầu đến hoàn tất | Thời gian của statement chậm nhất |
| Statement duration | Phạm vi thực thi SQL theo điểm đo | Chỉ CPU database |
| Lock wait | Thời gian chờ một khóa/tài nguyên khóa | Chờ connection pool |

Statement duration có thể gồm thời gian chờ khóa. Connection usage có thể gồm cả thời gian không chạy SQL. Một request có nhiều transaction hoặc connection nên timeline có thể phức tạp hơn sơ đồ đơn giản trên.

## 2. Đọc metrics connection pool

Với HikariCP tích hợp Micrometer, có thể gặp các metric như `hikaricp.connections.active`, `idle`, `pending`, `max`, cùng timer/counter liên quan acquire, usage và timeout. Tên xuất ra backend và mức hỗ trợ phụ thuộc phiên bản/cấu hình; kiểm tra các metric thực sự có trong hệ thống.

| Nhóm số đo | Cần biết |
| --- | --- |
| Active/borrowed | Bao nhiêu connection đang được mượn khỏi pool |
| Idle | Bao nhiêu connection sẵn có trong pool |
| Total/max | Pool đang có bao nhiêu connection và giới hạn cho phép |
| Pending/waiting | Bao nhiêu thread đang đợi mượn connection |
| Acquisition latency | Thời gian mượn, đặc biệt các phân vị cao |
| Usage duration | Connection bị giữ bao lâu trước khi trả |
| Timeout/failure | Số lần không lấy được connection trong thời hạn hoặc tạo/kiểm tra thất bại |

`active` ở pool nghĩa là đang được mượn, không có nghĩa database đang dùng CPU để chạy SQL trên mọi connection đó.

Một pool có active gần max nhưng không có pending và vẫn đáp ứng độ trễ có thể đang hoạt động bình thường. Tín hiệu áp lực rõ hơn là pending tăng, acquisition latency tăng và lỗi timeout đi kèm.

### Quan sát theo từng pool và instance

Một ứng dụng có nhiều datasource cần phân biệt pool theo tên. Nếu gom tất cả instance thành một con số, một instance bị nghẽn hoặc một datasource báo cáo bị chậm có thể bị che bởi các instance khỏe.

Dashboard nên cho phép xem:

```text
Toàn dịch vụ
  -> instance
     -> pool/datasource
        -> acquisition, usage, active, pending, timeout
```

Dùng nhãn có số lượng giới hạn. Statement id hoặc nhóm nghiệp vụ có thể hữu ích ở hệ thống trace; raw SQL và giá trị tham số không nên trở thành metric label có cardinality không kiểm soát.

## 3. Kết hợp pool với trạng thái database

| Quan sát đồng thời | Giả thuyết ưu tiên |
| --- | --- |
| Active chạm max, pending tăng, nhiều SQL thực thi lâu | Database hoặc truy vấn đang giữ connection lâu |
| Active chạm max, database có nhiều session idle trong transaction | Ranh giới giao dịch quá dài hoặc ứng dụng chưa hoàn tất |
| Nhiều session chờ lock, một blocker sống lâu | Chuỗi khóa làm connection bị giữ và lan sang pool |
| Usage cao nhưng SQL ngắn, trace có lời gọi HTTP dài | Connection bị giữ khi ứng dụng chờ công việc khác |
| Total chưa lên tới max, không có idle, tạo connection lỗi/chậm | Vấn đề kết nối, giới hạn database hoặc kiểm tra connection |
| Pool timeout nhưng SQL log ít | Request có thể đang chờ trước khi có SQL; cần xem acquire và lifecycle |
| Borrowed connection không được trả sau khi công việc đã xong | Kiểm tra leak hoặc đường giải phóng tài nguyên |

Các quan sát này cần cùng cửa sổ thời gian. Metrics lấy mẫu cách nhau vài chục giây có thể bỏ lỡ một burst ngắn; trace và log sự kiện giúp bổ sung chi tiết.

## 4. Giao dịch dài có thể chứa rất ít SQL

Ví dụ một service:

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void confirmOrder(long orderId) {
    orderMapper.markProcessing(orderId);
    paymentClient.confirm(orderId);
    orderMapper.markConfirmed(orderId);
}
```

Giả sử timeline thực tế:

```text
0 ms       bắt đầu, lấy connection
0–10 ms    UPDATE, giữ khóa liên quan
10–2010 ms chờ paymentClient
2010–2020 ms UPDATE tiếp theo
2020 ms    commit và trả connection
```

SQL chỉ chiếm khoảng 20 ms nhưng connection và giao dịch có thể tồn tại hơn 2 giây. Trong lúc chờ dịch vụ ngoài, giao dịch còn có thể giữ khóa của câu cập nhật đầu tiên.

Cần đo transaction span hoặc connection usage, không chỉ slow SQL. Trạng thái database trong khoảng chờ có thể là `idle in transaction` chứ không phải một truy vấn đang chạy.

### Rút ngắn ranh giới theo đúng hợp đồng nghiệp vụ

Có thể chuẩn bị dữ liệu hoặc thực hiện công việc ngoài database trước một giao dịch ngắn nếu tính đúng cho phép. Với nghiệp vụ phối hợp nhiều hệ thống, có thể cần thiết kế như outbox hoặc quy trình điều phối có xử lý thất bại.

Việc chuyển một lời gọi ra ngoài transaction phải giữ được điều kiện cạnh tranh, idempotency và cách xử lý lỗi. Không chỉ di chuyển dòng code để làm duration thấp hơn rồi mặc định tính nguyên tử vẫn giữ nguyên.

Trong Spring, ranh giới mới phải thực sự được áp dụng qua bean/proxy hoặc cơ chế giao dịch của dự án. Tự gọi một method cùng đối tượng không tự tạo lần chặn giao dịch mới trong mô hình proxy thông thường.

## 5. Quan sát session và giao dịch bằng PostgreSQL

Các truy vấn dưới đây là ví dụ chỉ đọc cho PostgreSQL. Cần quyền quan sát tương ứng để thấy đầy đủ thông tin session khác; không suy diễn thiếu dữ liệu hiển thị thành không có hoạt động.

### 5.1. Xem trạng thái hiện tại

```sql
SELECT pid,
       application_name,
       usename,
       datname,
       state,
       clock_timestamp() - xact_start AS transaction_age,
       CASE
         WHEN state = 'active'
         THEN clock_timestamp() - query_start
       END AS active_query_age,
       clock_timestamp() - state_change AS state_age,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       LEFT(query, 500) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, query_start;
```

Cách đọc:

- `transaction_age` phản ánh tuổi giao dịch đang có khi `xact_start` tồn tại.
- `active_query_age` chỉ tính cho session đang ở trạng thái active.
- `state_age` cho biết session đã ở trạng thái hiện tại bao lâu.
- `wait_event_type='Lock'` là tín hiệu chờ khóa; các loại wait khác có ý nghĩa khác.
- `blocking_pids` chỉ ra các backend đang chặn backend đó theo cơ chế PostgreSQL.

Với session không active, `query_start` có thể là thời điểm câu lệnh gần nhất bắt đầu. Vì vậy không nên lấy thời gian từ `query_start` rồi gọi mọi giá trị lớn là “query đang chạy lâu”.

`state='active'` cũng không đồng nghĩa đang dùng CPU: session có thể đang thực thi nhưng phải chờ khóa hoặc I/O.

Query text có thể chứa dữ liệu nghiệp vụ hoặc literal. Giới hạn phạm vi truy cập và lưu trữ bản chẩn đoán phù hợp; không đưa nguyên toàn bộ nội dung ra dashboard công khai.

### 5.2. Liệt kê các cạnh trong chuỗi blocking

```sql
SELECT blocked.pid AS blocked_pid,
       blocker.pid AS blocker_pid,
       blocked.application_name AS blocked_application,
       blocker.application_name AS blocker_application,
       clock_timestamp() - blocked.xact_start
           AS blocked_transaction_age,
       clock_timestamp() - blocker.xact_start
           AS blocker_transaction_age,
       blocker.state AS blocker_state,
       LEFT(blocked.query, 250) AS blocked_query,
       LEFT(blocker.query, 250) AS blocker_last_query
FROM pg_stat_activity blocked
CROSS JOIN LATERAL
     unnest(pg_blocking_pids(blocked.pid)) AS blockers(pid)
JOIN pg_stat_activity blocker
  ON blocker.pid = blockers.pid
WHERE blocked.datname = current_database()
ORDER BY blocker.xact_start NULLS LAST, blocked.xact_start;
```

Truy vấn minh họa các backend sống đang chặn nhau. Một số tình huống đặc thù như prepared transaction cần dữ liệu chẩn đoán bổ sung, không nhất thiết hiện đầy đủ dưới dạng backend trong phép join này.

Đi theo chuỗi để tìm blocker gốc, thay vì chỉ nhìn query chờ lâu nhất. Blocker gốc có thể không chạy SQL ở thời điểm quan sát; câu lệnh gần nhất của nó đã lấy khóa và giao dịch chưa hoàn tất.

### 5.3. Đọc lock theo cơ chế database

`pg_locks` hữu ích khi cần phân tích loại khóa và tài nguyên liên quan. Tuy nhiên, chờ cập nhật một hàng không luôn hiện thành một mục dễ đọc chứa khóa chính nghiệp vụ; nó có thể thể hiện qua khóa transaction id.

Dùng quan hệ blocking và câu SQL để định hướng trước, sau đó đối chiếu loại lock, isolation và dữ liệu liên quan. Không dựa vào một dòng `pg_locks` đơn lẻ để suy ra toàn bộ luồng nghiệp vụ.

## 6. `idle in transaction` cần được giải thích bằng timeline

Trạng thái này nghĩa là connection đang có transaction nhưng hiện không thực thi một câu lệnh. Các nguyên nhân có thể gồm:

- Ứng dụng xử lý dữ liệu hoặc chờ mạng giữa hai câu SQL.
- Transaction bọc cả một đoạn nghiệp vụ quá rộng.
- Công việc đã lỗi nhưng chưa đi tới rollback/đóng đúng vòng đời.
- Mã thủ công giữ connection/session trong lúc chờ thao tác tiếp theo.

Giao dịch dài có thể giữ lock hoặc duy trì các trạng thái đọc ảnh hưởng việc dọn dẹp phiên bản dữ liệu, tùy isolation và hoạt động thực tế. Một câu SELECT thông thường không phải luôn giữ khóa chặn mọi UPDATE; phải xem loại khóa và cơ chế của hệ quản trị.

`idle in transaction (aborted)` cho thấy giao dịch đã gặp lỗi và chưa hoàn tất giao thức kết thúc phù hợp. Ứng dụng cần đi theo đường rollback/giải phóng đúng; không tiếp tục coi connection đó như một giao dịch thành công.

Một snapshot chụp đúng giữa hai statement hợp lệ cũng có thể thấy idle in transaction. Điều đáng điều tra là thời gian kéo dài, số lượng và tác động blocking/tài nguyên, không chỉ sự tồn tại của trạng thái đó.

## 7. Liên kết backend database với request Java

Để tìm chủ sở hữu một blocker, cần nối thông tin giữa các tầng:

```text
Trace/request id
   -> service transaction
      -> datasource/pool/instance
         -> connection/backend database
```

Các dữ liệu hữu ích:

- Instance và phiên bản ứng dụng.
- Pool name/datasource.
- Tên nghiệp vụ hoặc transaction span.
- Statement id MyBatis.
- Thời điểm acquire, SQL, commit/rollback và release.
- `application_name` hoặc thuộc tính nhận diện tương ứng ở database.

Với PostgreSQL, `pg_backend_pid()` cho biết backend của connection đang chạy câu lệnh đó. Nếu dùng để chẩn đoán, phải lấy trên chính connection liên quan. Một truy vấn chẩn đoán lấy connection khác từ pool không cho biết PID của request đang bị chặn.

Không cần chạy một truy vấn lấy PID cho mọi statement nếu hệ thống quan sát đã có cách liên kết hiệu quả hơn. Chọn mức chi tiết đủ cho điều tra mà không tạo overhead không cần thiết.

Trên trace, chú ý các khoảng trống lớn giữa những SQL ngắn. Chúng có thể là remote call, chờ hàng đợi, retry hoặc xử lý CPU trong khi connection vẫn bị giữ.

## 8. Phát hiện connection bị giữ lâu bằng HikariCP

Leak detection của HikariCP có thể ghi cảnh báo và vị trí mượn khi connection bị giữ quá ngưỡng. Ví dụ cấu hình chẩn đoán:

```yaml
spring:
  datasource:
    hikari:
      pool-name: orders-pool
      leak-detection-threshold: 15000
```

`15000` là 15 giây và chỉ là giá trị minh họa. Chọn ngưỡng dựa trên thời gian mượn hợp lệ của workload và các giới hạn cấu hình của phiên bản đang dùng.

Cảnh báo vượt ngưỡng không tự chứng minh connection bị thất lạc vĩnh viễn. Một transaction/report hợp lệ nhưng quá dài cũng có thể vượt ngưỡng. Cơ chế này giúp tìm stack mượn; nó không tự commit, rollback hay thu hồi an toàn một connection đang được ứng dụng sử dụng.

Đối chiếu sau cảnh báo:

1. Connection có được trả lại không?
2. Request/giao dịch còn hoạt động hay đã hoàn tất?
3. Có exception hoặc nhánh return làm bỏ qua việc đóng tài nguyên không?
4. Vòng đời dùng `SqlSessionTemplate` hay session/connection thủ công?
5. Đang có remote call hoặc chờ lock trong khoảng giữ đó không?

Với MyBatis thuần, dùng vòng đời đóng session rõ ràng, thường qua try-with-resources. Với MyBatis Spring, sử dụng Mapper/template theo mô hình quản lý của Spring và tránh tự tạo thêm session không có chủ sở hữu rõ ràng.

## 9. Timeout nào bảo vệ đoạn thời gian nào?

| Cơ chế | Phạm vi chính | Điều không thể suy ra |
| --- | --- | --- |
| Pool connection timeout | Giới hạn chờ mượn connection | Không giới hạn mọi câu SQL sau khi mượn |
| JDBC/MyBatis statement timeout | Giới hạn thực thi statement theo hỗ trợ driver | Không tự giới hạn mọi công việc Java hoặc remote call |
| Spring transaction timeout | Deadline giao dịch theo manager và tích hợp tài nguyên | Không phải một bộ ngắt thread tổng quát cho mọi thao tác |
| PostgreSQL `lock_timeout` | Chờ lấy lock theo cấu hình | Không phải giới hạn tổng thời gian request |
| PostgreSQL `statement_timeout` | Thời gian statement theo cơ chế server | Không tính thời gian đợi pool trước khi SQL tới server |
| Idle-in-transaction timeout | Session ở trạng thái idle trong transaction quá lâu | Không thay việc sửa ranh giới hoặc xử lý lỗi ứng dụng |
| Connection max lifetime/idle policy | Vòng đời connection trong pool | Không phải timeout của một SQL đang chạy |

Ví dụ thuộc tính `timeout` của statement MyBatis được thể hiện theo giây và đi qua cơ chế JDBC tương ứng. Khả năng hủy và hành vi lỗi cần được kiểm thử với driver/database thực tế.

Với HikariCP, connection đang được mượn không đơn giản bị đóng ngay khi chạm max lifetime; việc thay connection tuân theo vòng đời pool. Vì vậy giảm max lifetime không phải cách xử lý một transaction đang giữ lock lâu.

Chọn ngân sách thời gian nhất quán với yêu cầu request và xử lý lỗi. Nếu timeout ở một tầng dẫn tới retry ngay lập tức ở nhiều tầng, tải có thể tăng đúng lúc hệ thống đang nghẽn.

## 10. Pool lớn hơn chưa chắc làm hệ thống nhanh hơn

Có thể ước lượng số connection đang dùng trung bình bằng tư duy hàng đợi trong trạng thái ổn định:

```text
Connection đang dùng trung bình
    ≈ số lần sử dụng connection mỗi giây
      × thời gian giữ connection trung bình theo giây
```

Ví dụ giả định workload mượn một connection mỗi giao dịch:

```text
100 giao dịch/giây × 0,04 giây = khoảng 4 connection
100 giao dịch/giây × 0,40 giây = khoảng 40 connection
```

Đây là ước lượng trung bình, chưa tính burst và đuôi phân bố. Nó cho thấy rút ngắn thời gian giữ có thể quan trọng hơn tăng giới hạn pool.

Tăng pool có thể giúp nếu hệ thống đang thiếu khả năng phục vụ connection trong khi database còn dư năng lực. Nhưng nếu database đã nghẽn CPU, I/O hoặc lock, thêm connection có thể tăng cạnh tranh và kéo dài usage hơn nữa.

Tính tổng ngân sách connection của mọi instance, job, công cụ vận hành và dịch vụ khác. Autoscaling ứng dụng có thể làm tổng số connection tối đa tăng ngay cả khi mỗi instance giữ nguyên cấu hình pool.

Chọn kích thước bằng thử tải và năng lực database. Không lấy số thread HTTP hoặc một công thức cố định làm lý do duy nhất để tăng maximum pool size.

## 11. Chờ khóa và deadlock cần hướng xử lý khác nhau

Một transaction chờ lock có thể tự tiếp tục sau khi blocker commit/rollback. Deadlock là một chu trình chờ mà database phải xử lý theo cơ chế phát hiện/timeout, thường làm một transaction thất bại.

Các hướng cần đánh giá theo bằng chứng:

- Giữ transaction ngắn, nhất là sau khi đã cập nhật dữ liệu.
- Truy cập các tài nguyên theo thứ tự nhất quán khi nghiệp vụ cho phép.
- Kiểm tra index và phạm vi dữ liệu mà UPDATE/DELETE phải tìm hoặc khóa.
- Chọn isolation và cơ chế khóa phù hợp với yêu cầu cạnh tranh.
- Xử lý các lỗi transient được xác định rõ bằng retry có giới hạn ở ranh giới giao dịch.

Retry cần tính idempotency, số lần thử, backoff và tải đồng thời. Lặp lại riêng statement cuối trong một transaction đã thất bại có thể không đúng giao thức của database hoặc không giữ tính nguyên tử.

Một số cơ chế như bỏ qua hàng đang khóa chỉ phù hợp workload có ngữ nghĩa chấp nhận điều đó, chẳng hạn một thiết kế hàng đợi cụ thể. Dùng chúng để làm biểu đồ lock wait thấp hơn có thể đổi tập dữ liệu xử lý.

Việc can thiệp một blocker đang sống cần theo runbook và chủ sở hữu nghiệp vụ vì hủy query hoặc kết thúc session có hệ quả giao dịch. Dashboard quan sát nên cung cấp đủ bằng chứng để quyết định, thay vì chỉ đánh dấu PID lâu nhất là thủ phạm.

## 12. Quy trình điều tra một đợt pool timeout

### Bước 1: Chốt cửa sổ thời gian và phạm vi

Xác định instance, pool, tải request, lỗi và thay đổi triển khai liên quan. Đồng bộ mốc thời gian giữa metrics, trace và database để các quan sát thực sự mô tả cùng sự kiện.

### Bước 2: Xem acquire và usage cùng active/pending

Nếu acquire tăng, xác định connection đang bị giữ lâu hay pool không tạo được connection. Nếu usage tăng trước pending, điều tra nguyên nhân kéo dài thời gian giữ.

### Bước 3: Chụp trạng thái database

Phân loại session active, chờ lock, idle trong transaction và idle thông thường. Lấy chuỗi blocking khi có. Một mẫu duy nhất có thể bỏ lỡ blocker ngắn; dùng các quan sát phù hợp trong cửa sổ điều tra.

### Bước 4: Tìm giao dịch hoặc request sở hữu

Liên kết pool/instance, application name, backend và trace. Tìm khoảng thời gian giữ connection không được giải thích bởi SQL.

### Bước 5: Sửa nguyên nhân cụ thể

Có thể là truy vấn chưa tối ưu, transaction chứa remote call, resource không được đóng, retry khuếch đại, sai transaction manager hoặc giới hạn kết nối database. Chọn thay đổi khớp bằng chứng.

### Bước 6: Kiểm chứng cả chức năng và vận hành

Chạy lại tải đại diện, gồm tình huống lỗi. Xác nhận pending/acquisition giảm, transaction kết thúc đúng, lock wait phù hợp và throughput/độ trễ đáp ứng yêu cầu.

Pending giảm do request bị từ chối hoặc timeout sớm không tự chứng minh hệ thống phục hồi tốt. Cần xem cả tỷ lệ thành công và lượng công việc hoàn tất.

## 13. Một dashboard tối thiểu có ích

| Hàng quan sát | Nội dung |
| --- | --- |
| Lưu lượng và kết quả | Request rate, success/error/timeout, p95/p99 |
| Pool theo instance | Active, idle, total/max, pending, acquire/usage |
| Giao dịch | Duration, rollback, các giao dịch kéo dài và chủ sở hữu |
| SQL | Query count, thời gian, hàng kết quả, statement id |
| Database | Session state, wait event, blocking chain và tài nguyên chính |
| Thay đổi | Phiên bản triển khai và sự kiện cấu hình liên quan |

Ngưỡng cảnh báo nên dựa trên tác động và hành vi workload. Pending tồn tại kéo dài kèm acquire/error tăng hữu ích hơn một cảnh báo chỉ nói active vượt một tỷ lệ bất kỳ.

Quan sát tốt cho biết connection đang chờ ở đâu, bị ai giữ và giao dịch nào quyết định thời điểm giải phóng. Khi ba câu hỏi đó có bằng chứng, việc chỉnh pool, rút ngắn transaction hay tối ưu SQL mới có mục tiêu và có thể kiểm chứng.
# Đo chi phí truy vấn và ánh xạ trong toàn bộ yêu cầu

Một câu SQL chạy nhanh trên công cụ quản trị chưa bảo đảm API dùng MyBatis trả lời nhanh. Yêu cầu còn chờ kết nối, tạo SQL động, bind tham số, truyền dữ liệu qua mạng, đọc `ResultSet`, chuyển kiểu, tạo đối tượng, tải quan hệ và serialize phản hồi. Nếu chỉ đo một đoạn SQL, ứng dụng có thể tối ưu sai phần đang chiếm thời gian.

Trong chương **Hiệu năng** của module **MYBATIS**, bài học này xây dựng cách đo từ ranh giới yêu cầu đến chi tiết truy cập dữ liệu. Mục tiêu là tách được số lần truy vấn, lượng dữ liệu và chi phí ánh xạ, đồng thời hiểu các khoảng đo nào lồng nhau để không cộng trùng.

## 1. Bắt đầu từ câu hỏi mà phép đo phải trả lời

Ví dụ: “API danh sách đơn hàng có p95 cao; phần chậm nằm ở database, chờ connection pool hay tạo đồ thị đối tượng?”

Câu hỏi này khác với “method mapper mất bao nhiêu mili giây?”. Một timer mapper có ích nhưng không đủ xác định nguyên nhân.

Một bộ đo ban đầu nên trả lời:

- Mỗi yêu cầu thực hiện bao nhiêu truy vấn và thao tác ghi?
- Tổng thời gian chờ dữ liệu trên đường thực thi quan trọng là bao nhiêu?
- Có chờ lấy kết nối trước khi SQL được chạy không?
- Database xử lý hoặc trả dữ liệu chậm, hay ứng dụng tiêu tốn thời gian đọc và ánh xạ?
- Bao nhiêu hàng, cột và đối tượng được tạo để trả về bao nhiêu dữ liệu hữu ích?
- Có truy vấn phát sinh muộn do lazy loading hoặc serializer không?

Đơn vị điều tra nên là một use case cụ thể, với kích thước trang, điều kiện lọc và tải đồng thời xác định. “MyBatis chậm” chưa phải một giả thuyết có thể kiểm chứng.

## 2. Mô hình chi phí trong một yêu cầu

Với luồng thực thi đồng bộ, có thể hình dung:

```text
Nhận yêu cầu
  -> xác thực và xử lý nghiệp vụ
  -> lấy connection
  -> tạo SQL và bind tham số
  -> thực thi / nhận kết quả ban đầu
  -> fetch hàng, chuyển kiểu và ánh xạ
  -> truy vấn bổ sung nếu có
  -> tạo DTO, serialize và gửi phản hồi
```

Các phần này không phải lúc nào cũng tách rời hoàn toàn:

- Driver có thể buffer nhiều hoặc ít dữ liệu ngay trong `executeQuery()`.
- Fetch dữ liệu và ánh xạ từng hàng thường xen kẽ.
- Server database có thể còn làm việc khi ứng dụng tiếp tục nhận hàng.
- Nested select có thể chạy trong quá trình ánh xạ đối tượng gốc.
- Lazy load có thể xảy ra trong service hoặc khi serializer đọc getter.

Vì vậy, mô hình là bản đồ đặt phép đo, không phải công thức cộng mọi timer thành tổng thời gian.

### Wall time và CPU time khác nhau

Wall time đo thời gian trôi qua mà người gọi phải chờ. CPU time đo thời gian CPU thực sự thực hiện công việc của một luồng hoặc tác vụ.

Một khoảng ánh xạ có wall time cao có thể gồm chờ fetch qua mạng, chờ lịch chạy hoặc tác động của GC; chưa thể kết luận toàn bộ là CPU do reflection. Muốn kết luận chi phí CPU/allocations, cần profiler hoặc phương pháp đo phù hợp.

### Yêu cầu có song song phải xét đường quan trọng

Hai truy vấn chạy đồng thời, mỗi truy vấn 100 ms, không nhất thiết làm yêu cầu chờ 200 ms. Tổng thời gian các span có thể lớn hơn thời gian yêu cầu. Với tracing, hãy xem đường thực thi quyết định thời điểm phản hồi hoàn tất, cùng mức chồng lấn và thời gian chờ giữa các bước.

## 3. Các lớp quan sát và ý nghĩa của từng timer

| Điểm đo | Thường bao gồm | Không nên suy ra trực tiếp |
| --- | --- | --- |
| HTTP hoặc tác vụ ngoài cùng | Toàn bộ xử lý trong ranh giới đã chọn | Mọi thời gian đều là database |
| Service/use case | Điều phối, truy cập dữ liệu, tạo DTO trong method | Bao gồm cả serialize nếu serialize diễn ra sau method |
| Method mapper | Proxy và phần truy cập MyBatis của lời gọi | Database chỉ xử lý đúng từng ấy thời gian |
| `Executor.query` | Nhiều công việc MyBatis, có thể gồm cache, connection, SQL và ánh xạ | Luôn có một round trip JDBC |
| `Statement.execute...` | Thực thi driver và nhận kết quả theo hành vi driver | Toàn bộ dữ liệu đã được đọc hết |
| `ResultSetHandler.handleResultSets` | Đọc ResultSet, chuyển kiểu, ánh xạ và có thể nested select | Toàn bộ là CPU ánh xạ thuần |
| Connection pool | Chờ connection, số connection active/idle/pending | SQL cụ thể là nguyên nhân duy nhất |
| Database | Kế hoạch, thời gian server, lock/wait, lượng hàng | Bao gồm mọi chi phí của Java và mạng |

Tên timer phải mô tả ranh giới thực tế. Nếu đo `handleResultSets`, đặt tên như `resultset.handle.duration` sẽ chính xác hơn gọi ngay là `pure.mapping.cpu`.

## 4. Không cộng trùng các khoảng đo lồng nhau

Giả sử một trace của một lời gọi đồng bộ có các khoảng minh họa:

| Khoảng | Thời gian giả định |
| --- | ---: |
| Toàn yêu cầu | 210 ms |
| Mapper call | 175 ms |
| Chờ connection trong mapper | 48 ms |
| Thực thi statement ban đầu | 72 ms |
| Đọc và ánh xạ kết quả sau đó | 51 ms |
| Công việc còn lại trong mapper | 4 ms |

175 ms đã chứa 48 + 72 + 51 + 4 ms trong ví dụ này. Không cộng tiếp chúng vào 210 ms.

Chênh lệch 35 ms giữa yêu cầu và mapper là thời gian ngoài khoảng mapper trong trường hợp đồng bộ đơn giản đó, không tự động là serialize. Cần timer của các đoạn liên quan để gán đúng trách nhiệm.

Trong thực tế, nếu một timer `StatementHandler.query` đã bao gồm xử lý `ResultSet`, thì timer đó chồng lấn với `ResultSetHandler.handleResultSets`. Không lấy hai giá trị rồi coi chúng là hai phần rời nhau.

Khi tính thời gian độc quyền của một span, phải trừ hợp các khoảng con phù hợp, không đơn giản trừ tổng nếu các khoảng con có thể chồng lấn. Tracing hoặc profiler hỗ trợ việc này tốt hơn phép trừ thủ công từ log rời rạc.

## 5. Đếm truy vấn trước khi tối ưu từng truy vấn

Một API có thể chậm vì 51 truy vấn nhỏ thay vì một truy vấn lớn.

Ví dụ minh họa:

```text
1 truy vấn lấy 50 đơn hàng
50 truy vấn lấy thông tin khách hàng theo từng đơn
```

Nếu chỉ nhìn truy vấn đầu, có thể thấy nó rất nhanh. Nhưng thời gian toàn yêu cầu chịu thêm nhiều round trip và ánh xạ lặp.

Cần ghi nhận cho mỗi yêu cầu:

- Số lời gọi mapper/statement theo loại thao tác.
- Số lần thực thi JDBC thực tế khi có cơ chế quan sát phù hợp.
- Số lần cùng một statement lặp lại.
- Truy vấn nào phát sinh từ nested select hoặc lazy loading.

Số lời gọi `Executor.query` không nhất thiết bằng số lần chạy SQL ở database, vì cache có thể phục vụ kết quả. Ngược lại, đo chỉ một dạng lời gọi mapper có thể bỏ sót truy vấn do cơ chế khác hoặc tác vụ nền. Hãy đặt tên bộ đếm theo đúng sự kiện đang đếm.

Với N+1, phương án sửa có thể là truy vấn gom theo tập id, JOIN hoặc projection khác. Cần đo lại số hàng và chi phí ánh xạ: JOIN có thể giảm round trip nhưng làm số hàng lặp và băng thông tăng mạnh nếu kết hợp nhiều collection.

## 6. Đo lượng dữ liệu và công việc ánh xạ

Thời gian truy vấn chịu ảnh hưởng của cả số hàng lẫn độ rộng hàng. Một truy vấn trả 100 hàng với cột văn bản lớn khác nhiều so với 100 hàng chỉ có id và trạng thái.

Các đại lượng hữu ích:

| Đại lượng | Giúp phát hiện |
| --- | --- |
| Số hàng JDBC đọc | Phép JOIN phình dữ liệu hoặc phân trang chưa hiệu quả |
| Số đối tượng gốc trả về | Hình dạng dữ liệu nghiệp vụ |
| Số đối tượng con tạo ra | Chi phí đồ thị đối tượng |
| Số cột và kiểu dữ liệu lớn | Truyền dữ liệu thừa, chuyển đổi tốn kém |
| Kích thước phản hồi | Tỷ lệ dữ liệu đọc so với dữ liệu dùng |
| Allocation rate và GC | Áp lực bộ nhớ của quá trình materialize |
| CPU profile của TypeHandler/mapper | Chuyển kiểu, parse hoặc logic tùy chỉnh tốn CPU |

Một `List.size()` chỉ cho biết số phần tử ở danh sách đó. Nó không đếm số hàng JDBC đã đọc khi `resultMap` gom nhiều hàng JOIN thành một đối tượng gốc, và không đếm toàn bộ đối tượng con.

Nếu muốn đếm hàng, cần chọn điểm quan sát phù hợp, chẳng hạn cơ chế bọc JDBC hoặc công cụ profiling được kiểm soát. Không thêm một lượt duyệt `ResultSet` để đếm rồi mong MyBatis vẫn đọc nguyên vẹn như trước.

### Những nguồn chi phí ánh xạ thường cần kiểm chứng

- `resultMap` có nhiều association/collection lồng nhau.
- JOIN tạo lượng hàng trung gian lớn.
- TypeHandler parse JSON, ngày giờ hoặc định dạng tùy chỉnh cho mỗi hàng.
- Constructor/setter thực hiện thêm logic đáng kể.
- DTO chứa cột không cần cho use case.
- Tạo nhiều đối tượng tạm khi chuyển sang DTO phản hồi.

Không kết luận reflection là nút thắt chỉ từ việc ứng dụng dùng MyBatis. Kết luận cần dựa vào profile và dữ liệu có hình dạng thực tế.

## 7. Một interceptor tối thiểu để đo ranh giới Executor

Ví dụ sau đo các lời gọi `Executor.query` dạng bốn tham số và `Executor.update`. Nó phù hợp làm một lớp quan sát cơ bản cho truy vấn materialize thông thường; không thay thế trace JDBC hoặc profiler ánh xạ.

```java
import java.util.Properties;
import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;
import org.apache.ibatis.session.RowBounds;

@Intercepts({
    @Signature(
        type = Executor.class,
        method = "query",
        args = {
            MappedStatement.class, Object.class,
            RowBounds.class, ResultHandler.class
        }
    ),
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    )
})
public final class ExecutorTimingInterceptor implements Interceptor {
    public interface TimingSink {
        // Implementation cần nhẹ, an toàn đồng thời và không ném lỗi.
        void record(String statementId, long elapsedNanos, boolean success);
    }

    private final TimingSink sink;

    public ExecutorTimingInterceptor(TimingSink sink) {
        this.sink = sink;
    }

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement statement =
            (MappedStatement) invocation.getArgs()[0];
        long started = System.nanoTime();
        boolean success = false;
        try {
            Object result = invocation.proceed();
            success = true;
            return result;
        } finally {
            sink.record(
                statement.getId(),
                System.nanoTime() - started,
                success
            );
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // Không cần thuộc tính trong ví dụ này.
    }
}
```

Đăng ký một instance theo cơ chế cấu hình của ứng dụng, chẳng hạn thêm interceptor vào `Configuration` khi tự tạo factory hoặc dùng cơ chế đăng ký plugin của cấu hình Spring Boot tương ứng. Vì ví dụ có constructor nhận `TimingSink`, không giả định có thể khai báo tên class trong XML và MyBatis sẽ tự tạo dependency đó.

Các giới hạn phải được ghi rõ khi dùng số đo:

- Khoảng đo có thể bao gồm kết quả từ cache, không chỉ SQL chạy ở database.
- Mẫu không chặn riêng overload `query` sáu tham số, `queryCursor` hay flush batch.
- Lời gọi nội bộ trên cùng đối tượng không nhất thiết đi qua plugin proxy; không coi đây là bộ đếm hoàn chỉnh của mọi nested query.
- Thứ tự plugin và các plugin khác có thể thay đổi phần công việc được bao trong khoảng đo.
- `success` chỉ nghĩa là lời gọi được đo trả về bình thường, không chứng minh giao dịch đã commit.

Nếu mở rộng để chặn nhiều overload hoặc nhiều tầng, cần cơ chế tương quan và tránh đếm trùng. Đặc biệt với batch, thời gian gọi `update` có thể chủ yếu là đưa công việc vào batch, trong khi thực thi thật xảy ra lúc flush hoặc commit.

`System.nanoTime()` phù hợp để đo khoảng thời gian trong JVM. Không dùng giá trị tuyệt đối của nó để đối chiếu đồng hồ giữa hai máy.

## 8. Cursor phải đo cả quá trình tiêu thụ

Method trả `Cursor` thường hoàn tất trước khi mọi hàng được đọc. Timer quanh lời gọi mapper có thể rất nhỏ dù việc duyệt kéo dài nhiều giây.

Cần đo riêng:

```text
Mở truy vấn/cursor
  -> thời gian đến hàng đầu
  -> toàn bộ quá trình duyệt
  -> đóng cursor
```

Trong khoảng duyệt, phân biệt công việc xử lý mỗi hàng của ứng dụng với việc MyBatis/driver cung cấp hàng nếu cần điều tra sâu hơn. Không đo vòng lặp có gửi mạng hoặc ghi tệp rồi gán toàn bộ thời gian đó cho ánh xạ.

Cũng cần ghi số hàng đã xử lý và trường hợp kết thúc sớm. Một cursor chỉ đọc 10 hàng rồi dừng không thể so trực tiếp với một list đọc 100.000 hàng để kết luận chiến lược nào nhanh hơn.

Phạm vi session/giao dịch phải bao trùm việc duyệt. Một thử nghiệm làm cursor đóng sớm là lỗi vòng đời, chưa phải số đo hiệu năng hợp lệ.

## 9. Lazy loading và serialize có thể tạo chi phí ngoài service

Ví dụ service trả danh sách có quan hệ lazy. Service timer kết thúc sau 30 ms, nhưng serializer gọi getter và phát sinh thêm 20 truy vấn, làm HTTP mất 300 ms.

Nếu chỉ đo service, phần chậm biến mất khỏi báo cáo truy cập dữ liệu. Cần liên kết các truy vấn với cùng trace và giữ span yêu cầu đến ranh giới phản hồi phù hợp.

Một số framework phân biệt thời gian đến khi response bắt đầu được gửi, đến khi controller trả về và đến khi gửi xong body. Chọn định nghĩa rõ và dùng cùng định nghĩa khi so sánh.

Để xác định tác động của lazy loading:

1. Quan sát thời điểm SQL phát sinh so với mốc service trả về.
2. Đếm statement lặp trong cùng yêu cầu.
3. Kiểm tra getter hoặc serializer nào kích hoạt tải.
4. Thử mapper trả DTO chỉ có dữ liệu cần thiết, rồi đo lại cùng workload.

Thành công về mặt exception không chứng minh lazy load vẫn cùng giao dịch ban đầu. Cần kiểm tra cả tính nhất quán dữ liệu khi thay đổi chiến lược tải để tối ưu.

## 10. Quan sát connection pool và database cùng lúc

Một yêu cầu có thể dành 80 ms chờ connection và chỉ 5 ms chạy SQL. Tối ưu câu SQL thêm 1 ms không giải quyết được phần chờ chính.

Theo dõi đồng thời:

- Thời gian lấy connection.
- Số connection đang sử dụng, còn rỗi và số tác vụ đang chờ.
- Thời gian giữ connection của giao dịch.
- Timeout và lỗi lấy connection.
- CPU, I/O, lock/wait và truy vấn đang chạy ở database.

Không tăng kích thước pool ngay khi thấy pending cao. Pool lớn hơn có thể làm database quá tải và tăng thời gian mọi truy vấn. Cần kiểm tra giao dịch giữ kết nối quá lâu, tác vụ chậm bên ngoài database trong giao dịch và giới hạn xử lý của server.

Với SQL chậm, dùng kế hoạch thực thi và quan sát server trên tham số đại diện. Thời gian trong công cụ quản trị có thể khác ứng dụng vì dữ liệu cache, kế hoạch, fetch, mạng, session settings hoặc lượng kết quả được công cụ thực sự đọc.

## 11. Thiết kế phép so sánh trước và sau

Một phép so sánh có ích phải giữ các điều kiện quan trọng tương đương:

| Yếu tố | Cần kiểm soát |
| --- | --- |
| Dữ liệu | Quy mô, phân bố, độ chọn lọc và quan hệ |
| Đầu vào | Trang nhỏ/lớn, bộ lọc phổ biến và trường hợp nặng |
| Tải | Số yêu cầu đồng thời và tốc độ đưa yêu cầu vào |
| Môi trường | JVM, driver, database, cấu hình pool và tài nguyên máy |
| Trạng thái cache | Ghi rõ lạnh/ấm ở các lớp đang xét |
| Phép đo | Cùng ranh giới timer và cùng cách tính percentile |
| Tính đúng | Kết quả, thứ tự, phân trang và giao dịch vẫn đúng |

Warm-up JVM và trạng thái cache có thể thay đổi đáng kể số đo đầu. Không lấy một lần chạy sau khi restart so với một lần đã chạy nhiều lần rồi quy kết toàn bộ khác biệt cho thay đổi mapper.

Đo nhiều lần và báo phân phối như p50, p95/p99 cùng throughput, tỷ lệ lỗi và kích thước mẫu. Trung bình thấp có thể che một nhóm yêu cầu rất chậm; percentile từ quá ít mẫu cũng không đáng tin.

Không cộng p95 của từng statement để suy ra p95 yêu cầu. Các percentile có thể đến từ những yêu cầu khác nhau. Muốn giải thích một yêu cầu chậm, xem trace cụ thể; muốn mô tả phân phối, tính trên đúng tập mẫu tương ứng.

Nếu tối ưu làm hệ thống xử lý được nhiều yêu cầu hơn, cần kiểm tra cả độ trễ ở cùng tải và khả năng chịu tải mới. So sánh hai lần chạy có tải khác nhau mà không nêu rõ sẽ dễ gây hiểu sai.

## 12. Ví dụ kết luận dựa trên bằng chứng

Giả sử một báo cáo minh họa cho API danh sách có các quan sát:

```text
- p95 yêu cầu cao khi kích thước trang tăng.
- Số statement không tăng theo số phần tử.
- Chờ connection thấp trong tải đang kiểm tra.
- Số hàng JOIN tăng nhanh theo số quan hệ con.
- ResultSet handling và allocation tăng tương ứng.
```

Giả thuyết hợp lý là lượng dữ liệu trung gian và việc tạo đồ thị đối tượng đang đóng góp đáng kể. Chưa đủ căn cứ nói cần tăng pool hoặc bật cache.

Thử nghiệm có thể là tách truy vấn gốc đã phân trang và truy vấn gom quan hệ con theo id, hoặc trả DTO gọn hơn. Sau thay đổi, đo lại:

- Số round trip có tăng trong mức chấp nhận được không?
- Tổng số hàng và dữ liệu truyền có giảm không?
- CPU/allocations và thời gian xử lý ResultSet có giảm không?
- p95 toàn yêu cầu có cải thiện ở cùng tải không?
- Kết quả và tính nhất quán có giữ đúng hợp đồng không?

Đây là một vòng giả thuyết và kiểm chứng. Không có một chiến lược JOIN, nested select, cache hay cursor tối ưu cho mọi hình dạng dữ liệu.

## 13. Giữ chi phí quan sát ở mức hợp lý

Không bật log SQL và toàn bộ tham số cho mọi yêu cầu production chỉ để có nhiều thông tin. Logging đồng bộ, định dạng chuỗi lớn và xuất dữ liệu có thể tự làm thay đổi kết quả đo.

Dùng metric tổng hợp cho xu hướng, trace lấy mẫu cho đường thực thi và profiler trong điều kiện kiểm soát cho CPU/allocations. Khi cần log chi tiết, giới hạn phạm vi và thời gian, đồng thời áp dụng chính sách dữ liệu của hệ thống.

Tag nên có số lượng giá trị được kiểm soát, như statement id, loại thao tác và kết quả thành công/thất bại. Không dùng user id, SQL đã thay literal hoặc mọi tập tham số làm tag metric vì cardinality có thể tăng rất lớn.

Cơ chế đo không được che ngoại lệ gốc, thay đổi giao dịch hoặc giữ tham chiếu đến cả tập kết quả lâu hơn cần thiết. Với interceptor, sink phải nhẹ, an toàn đồng thời và có cách xử lý lỗi quan sát riêng để không làm hỏng đường nghiệp vụ.

## 14. Checklist thực hành

1. Chọn một use case và định nghĩa rõ thời gian yêu cầu cần đo.
2. Gắn mã tương quan cho service, mapper, JDBC và hoạt động liên quan.
3. Đo số statement, thời gian chờ connection và khoảng truy cập dữ liệu trước.
4. Quan sát lượng hàng/cột, truy vấn lặp và lazy load ngoài dự kiến.
5. Nếu cần, đo ResultSet handling và profile CPU/allocations để tách giả thuyết ánh xạ.
6. Kiểm tra timer lồng nhau, cursor, batch và cache trước khi diễn giải số liệu.
7. Đưa ra một thay đổi có mục tiêu rồi so sánh ở cùng điều kiện.
8. Xác nhận cả độ trễ toàn yêu cầu, throughput, lỗi và tính đúng của dữ liệu.

Đo hiệu năng MyBatis có ích khi nối được SQL với toàn bộ yêu cầu. Thời gian database, dữ liệu truyền và công việc ánh xạ cần được quan sát cùng nhau; chỉ khi đó mới biết nên sửa truy vấn, giảm dữ liệu, đổi mapping hay điều chỉnh cách sử dụng tài nguyên.
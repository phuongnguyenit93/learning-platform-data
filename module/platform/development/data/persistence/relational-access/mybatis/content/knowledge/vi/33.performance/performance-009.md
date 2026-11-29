# Theo dõi bộ nhớ khi dựng đồ thị đối tượng lớn

Một truy vấn MyBatis trả về 1.000 đối tượng cha có thể tạo thêm hàng chục nghìn đối tượng con, collection, chuỗi, khóa ánh xạ và vùng đệm JDBC. Nếu dữ liệu được serialize thành JSON hoặc giữ trong cache, bộ nhớ còn tiếp tục bị giữ sau khi câu SQL đã chạy xong.

Vì vậy, nhìn vào số phần tử của `List<OrderView>` chưa đủ để đánh giá bộ nhớ. Cần quan sát cả số hàng JDBC, hình dạng đồ thị Java, tốc độ cấp phát và chuỗi tham chiếu đang giữ các đối tượng sống.

Bài này hướng dẫn đo bộ nhớ khi MyBatis dựng đồ thị lớn, tìm tầng đang giữ dữ liệu và chọn cách giới hạn bộ nhớ bằng projection, phân trang, tải theo lô hoặc xử lý tuần tự.

## 1. Những vùng nhớ có thể tồn tại cùng lúc

Một luồng đọc dữ liệu thường đi qua:

```text
Database
   |
   v
Driver JDBC và bộ đệm kết quả
   |
   v
ResultSet + chuyển đổi TypeHandler
   |
   v
Trạng thái ánh xạ của MyBatis
   |
   v
Đồ thị DTO/domain objects và collections
   |
   +--> local cache hoặc cache khác nếu có
   |
   v
Serializer / bộ đệm response / hàng đợi xử lý
```

Các tầng có thể cùng tồn tại trong một khoảng thời gian. Giảm bộ nhớ ở một tầng không bảo đảm tổng đỉnh bộ nhớ giảm nếu tầng khác vẫn giữ toàn bộ dữ liệu.

| Tầng | Những đối tượng có thể gặp | Câu hỏi cần trả lời |
| --- | --- | --- |
| JDBC | Bộ đệm driver, byte/char arrays, đối tượng giá trị | Driver tải hết hay lấy theo đợt? |
| Mapping | Khóa nhận diện hàng, map tạm, wrapper, proxy | Có cần giữ trạng thái cho toàn bộ kết quả không? |
| Đồ thị kết quả | DTO, `ArrayList`, chuỗi, kiểu domain | Có bao nhiêu cha/con và cột nào thực sự cần? |
| Session/cache | Cache entry, danh sách kết quả, lazy loader | Session sống bao lâu, ai giữ kết quả? |
| Sau truy vấn | JSON, byte buffer, task queue | Dữ liệu có bị sao chép hoặc xếp hàng không giới hạn? |

Nếu ứng dụng hết bộ nhớ sau khi Mapper đã trả về, nguyên nhân vẫn có thể là đồ thị do Mapper tạo nhưng đang được tầng khác giữ lại.

## 2. Đếm đúng hàng và đối tượng

Giả sử một trang có:

```text
1.000 orders
mỗi order có 20 items
mỗi order có 5 payments
```

Nếu JOIN hai collection độc lập, database có thể trả:

```text
1.000 × 20 × 5 = 100.000 hàng JOIN
```

Đồ thị logic mong muốn chỉ gồm khoảng:

```text
1.000 order objects
20.000 item objects
5.000 payment objects
```

Con số 26.000 chưa gồm collection, chuỗi, trường thời gian, wrapper, map và các đối tượng tạm trong quá trình xử lý 100.000 hàng.

MyBatis có thể ghép các hàng lặp thành đối tượng đúng khi định danh và resultMap đúng. Điều đó không làm biến mất số hàng driver phải đọc và chi phí tạo dữ liệu tạm trong quá trình ghép.

### Tại sao số hàng không đủ để dự báo byte?

Một item chỉ có id và quantity khác một item chứa mô tả dài, JSON hoặc binary. Kích thước còn phụ thuộc JVM, biểu diễn chuỗi, sharing, collection capacity và dữ liệu thực tế.

Không dùng một hằng số byte cho mọi DTO. Đo với dữ liệu đại diện, gồm cả trường hợp có chuỗi dài và số con lệch mạnh so với trung bình.

## 3. Phân biệt cấp phát nhiều và giữ sống nhiều

Hai vấn đề này có triệu chứng và hướng sửa khác nhau:

| Khái niệm | Ý nghĩa | Dấu hiệu thường gặp |
| --- | --- | --- |
| Allocation rate | Số byte/đối tượng được tạo trong một khoảng thời gian | GC chạy thường xuyên dù live set cuối cùng không lớn |
| Retained/live memory | Đối tượng còn được giữ bởi các đường tham chiếu sống | Heap sau các chu kỳ GC vẫn cao hoặc tăng theo công việc đã hoàn tất |
| Peak memory | Bộ nhớ lớn nhất trong lúc nhiều tầng cùng hoạt động | OOM ở thời điểm serialize hoặc xử lý đồng thời |
| Committed heap | Bộ nhớ JVM đã dành cho heap | Không đồng nghĩa toàn bộ vùng đó đang chứa đối tượng sống |
| Process RSS | Bộ nhớ cư trú của cả process | Có cả thành phần ngoài Java heap |

Một JOIN lớn có thể tạo nhiều đối tượng tạm rồi được thu hồi, gây áp lực GC. Một cache giữ danh sách kết quả lớn có thể có allocation không quá cao nhưng live set lớn kéo dài.

Heap tăng trong lúc truy vấn rồi giảm sau khi công việc kết thúc chưa tự chứng minh có memory leak. Ngược lại, nhìn heap hiện tại thấp cũng không loại trừ một đỉnh bộ nhớ quá lớn khi nhiều request chạy cùng lúc.

RSS cao hơn heap có thể liên quan direct/native buffer, thread stack, metaspace hoặc các thành phần JVM khác. Nếu heap không giải thích được bộ nhớ process, cần mở rộng phép đo thay vì tiếp tục chỉnh resultMap theo phỏng đoán.

## 4. Thiết kế một phép đo có thể so sánh

Chọn một luồng cụ thể, chẳng hạn tải trang order rồi serialize response. Giữ cố định:

- Dữ liệu đầu vào và tenant.
- Số cha, phân bố số con và kích thước cột.
- JVM, giới hạn heap và cấu hình GC.
- Driver, database và cách fetch.
- Cache hit/miss và vòng đời session.
- Số request đồng thời.
- Phạm vi đo, gồm hoặc không gồm serialize.

Đánh dấu ít nhất các giai đoạn:

```text
A: trước truy vấn
B: đang đọc/ánh xạ kết quả
C: Mapper trả về
D: serialize hoặc xử lý kết quả xong
E: công việc và session đã kết thúc, quan sát qua các chu kỳ GC
```

Đo ở một điểm C duy nhất dễ bỏ lỡ đỉnh tại D khi đồ thị kết quả và bộ đệm JSON cùng tồn tại. Đo duy nhất sau GC cũng không thấy được allocation rate trong giai đoạn B.

Không gọi `System.gc()` lặp lại trong luồng nghiệp vụ để tạo số đo đẹp hơn. Nếu dùng một quy trình đo có GC cưỡng bức trong môi trường thử nghiệm, ghi rõ điều kiện đó và không xem nó là hành vi production thông thường.

## 5. Dùng công cụ JVM theo từng câu hỏi

### 5.1. Metrics và GC log cho biết xu hướng

Theo dõi heap used, old generation nếu collector có khái niệm tương ứng, allocation/GC rate, pause, request latency và lượng công việc đang chạy. Ghép các số đo này với statement id hoặc trace của luồng đang phân tích.

Một biểu đồ heap dạng răng cưa không tự là lỗi. Điều đáng xem là đáy sau GC có tăng qua các lần công việc đã hoàn tất hay không, đỉnh có sát giới hạn hay không và pause có ảnh hưởng độ trễ không.

Nếu dùng GC log, lựa chọn cú pháp và mức log theo JDK/collector của dự án. Không thay collector cùng lúc với thay cách mapping rồi kết luận phần cải thiện thuộc về một thay đổi cụ thể.

### 5.2. JFR giúp tìm vị trí cấp phát

Với JDK có Java Flight Recorder, có thể ghi một cửa sổ đại diện. Ví dụ PowerShell, thay process id bằng JVM cần theo dõi:

```powershell
$javaProcessId = 12345
jcmd $javaProcessId GC.heap_info
jcmd $javaProcessId JFR.start name=mybatis-memory settings=profile duration=60s filename=mybatis-memory.jfr
```

Xem allocation samples/call stacks và GC events trong công cụ phân tích phù hợp. JFR giúp tìm nơi tạo nhiều DTO, chuỗi, array hoặc map; dữ liệu lấy mẫu không đồng nghĩa một phép đếm chính xác mọi byte đã cấp phát.

Call stack liên quan TypeHandler có thể chỉ ra parse JSON hoặc chuyển kiểu đang tạo nhiều đối tượng. Call stack liên quan serializer có thể chứng minh phần đỉnh xảy ra sau giai đoạn truy vấn.

### 5.3. Class histogram cho biết lớp nào chiếm nhiều

Ví dụ:

```powershell
jcmd $javaProcessId GC.class_histogram
```

Các lệnh chẩn đoán heap có thể gây safepoint, GC hoặc chi phí đáng kể tùy lệnh và JVM. Thực hiện trong cửa sổ chẩn đoán phù hợp; đừng chạy lặp tần suất cao như một metrics endpoint nhẹ.

Histogram cho biết số instance và dung lượng nông theo lớp. Nó không cho biết ai giữ một instance cụ thể hoặc retained size của toàn bộ đồ thị phía sau nó.

Những lớp đáng chú ý có thể gồm DTO, `String`, mảng byte/char, `ArrayList`, map node, `CacheKey` và các lớp driver. Nhiều `HashMap` không tự chứng minh cache MyBatis bị lỗi; cần đường tham chiếu để biết map thuộc tầng nào.

### 5.4. Heap dump để tìm đường giữ đối tượng

Khi cần điều tra retention, lấy heap dump ở thời điểm đại diện. Ví dụ với một thư mục chẩn đoán đã chuẩn bị và đủ dung lượng:

```powershell
jcmd $javaProcessId GC.heap_dump 'C:\diagnostics\mybatis-memory.hprof'
```

Heap dump có thể lớn, gây dừng hoặc GC và chứa dữ liệu nhạy cảm từ bộ nhớ ứng dụng. Quản lý file theo phạm vi truy cập và quy tắc lưu của dự án.

Trong công cụ phân tích, ưu tiên:

1. Dominator tree để tìm đối tượng giữ phần lớn bộ nhớ.
2. Retained size thay vì chỉ shallow size.
3. Paths to GC roots để biết vòng đời nào đang giữ đồ thị.
4. So sánh các mẫu sau khi công việc tương đương đã kết thúc.

## 6. Đọc đường tham chiếu để tìm đúng chủ sở hữu

Các đường giữ dữ liệu thường có dạng sau; tên lớp nội bộ cụ thể có thể thay đổi theo phiên bản:

```text
Request/service variable
  -> List<OrderView>
     -> OrderView
        -> List<OrderItemView>
```

```text
SqlSession / Executor
  -> local cache
     -> kết quả truy vấn
        -> đồ thị đối tượng
```

```text
Namespace cache hoặc application cache
  -> cache entry
     -> danh sách kết quả lớn
```

```text
Executor queue
  -> task/lambda
     -> page hoặc result list chưa xử lý
```

```text
Response buffering
  -> byte arrays/JSON representation
```

Một `ArrayList` có shallow size nhỏ vẫn có thể giữ một object array lớn và toàn bộ đối tượng phần tử. Retained size giúp nhìn thấy tác động của việc giải phóng tham chiếu đó.

Nếu root là biến request còn hoạt động, có thể đây là working set cần thiết nhưng quá lớn. Nếu root là cache hoặc hàng đợi dài hạn, cần kiểm tra chính sách giới hạn và vòng đời. Nếu root là thread-local hoặc session không kết thúc, điều tra việc giải phóng tài nguyên.

Không kết luận “MyBatis leak” chỉ vì class MyBatis xuất hiện trên đường tham chiếu. Cần xác định vì sao chủ sở hữu đó còn sống lâu hơn dự kiến.

## 7. Những đặc điểm MyBatis ảnh hưởng bộ nhớ

### 7.1. `selectList` dựng một danh sách đầy đủ

Với method Mapper trả về `List<T>`, kết quả thường được tích lũy thành danh sách trước khi trả về. Giảm `fetchSize` không biến danh sách đó thành kết quả chỉ giữ một phần nhỏ trong heap.

Ngay cả khi driver lấy dữ liệu theo đợt, đồ thị Java trong danh sách vẫn tăng cho đến khi xử lý xong toàn bộ tập kết quả.

### 7.2. Local cache giữ tham chiếu trong phạm vi session

Local cache mặc định theo session có thể giữ kết quả để tái sử dụng. Một session sống lâu và chạy nhiều truy vấn lớn có thể giữ nhiều đồ thị hơn dự kiến.

Các thao tác cập nhật, hoàn tất giao dịch, xóa cache hoặc đóng session có tác động đến vòng đời local cache theo cơ chế MyBatis. Cần quan sát đường thực tế của ứng dụng thay vì giả định một session sẽ tự hết ngay sau mỗi Mapper call trong mọi môi trường.

`localCacheScope=STATEMENT` có thể giảm việc giữ kết quả giữa các statement, nhưng không giải phóng danh sách vẫn được ứng dụng tham chiếu và không loại bỏ mọi trạng thái cần thiết khi đang ánh xạ một truy vấn.

`SqlSession.clearCache()` chỉ xử lý phần tham chiếu trong local cache. Nó không xóa dữ liệu khỏi một biến Java, response hoặc application cache đang giữ cùng kết quả.

### 7.3. `useCache=false` không tắt mọi cache

Trên select, `useCache=false` liên quan việc dùng cache cấp hai của statement theo cơ chế MyBatis. Không xem nó là công tắc xóa local cache, bộ đệm JDBC hoặc danh sách kết quả của ứng dụng.

Một namespace cache có giới hạn số entry vẫn có thể giữ entry rất lớn. Thuộc tính kích thước cache thường không phải một giới hạn tổng byte của toàn bộ đồ thị kết quả.

Nếu cache lưu các response lớn ít tái sử dụng, đo hit rate, retained size và chi phí sao chép/serialize liên quan trước khi quyết định cấu hình.

### 7.4. Lazy loading không đồng nghĩa bộ nhớ nhỏ

Lazy loading có thể tránh tạo collection chưa dùng, nhưng proxy/loader cũng có trạng thái riêng. Khi serializer hoặc mã nghiệp vụ truy cập toàn bộ collection, cuối cùng đồ thị vẫn có thể được dựng đầy đủ và kèm nhiều truy vấn bổ sung.

Theo dõi cả số truy vấn và thời điểm collection được tải. Không đo memory ngay trước khi getter kích hoạt lazy loading rồi coi đó là peak của toàn bộ request.

### 7.5. Kiểu giá trị và TypeHandler có thể làm tăng allocation

Handler parse JSON thành một cây đối tượng lớn, tạo bản sao byte array hoặc chuyển đổi chuỗi nhiều lần có thể chiếm phần đáng kể allocation. Chỉ tối ưu sau khi call stack/số đo cho thấy đây là điểm nóng.

Không thay mọi domain type bằng `String` chỉ để giảm số object mà chưa cân nhắc hợp đồng ứng dụng. Có thể giảm cột/projection hoặc tránh parse dữ liệu chưa dùng trước khi thay thiết kế kiểu.

## 8. `resultOrdered` giúp được gì với nested result map?

Khi một JOIN tạo nhiều hàng cho mỗi cha, MyBatis cần trạng thái nhận diện để ghép các hàng vào cùng đối tượng. Nếu kết quả được nhóm đúng theo cha, MyBatis có thể bỏ bớt trạng thái của nhóm đã hoàn tất.

```xml
<select id="scanOrdersWithItems"
        resultMap="orderWithItemsMap"
        resultOrdered="true">
  SELECT ...
  FROM orders o
  LEFT JOIN order_item i ON i.order_id = o.id AND i.tenant_id = o.tenant_id
  WHERE o.tenant_id = #{tenantId}
  ORDER BY o.id, i.id
</select>
```

`resultOrdered="true"` là lời cam kết rằng khi chuyển sang một cha mới, các hàng của cha cũ không xuất hiện lại ở phía sau. Nó không tự thêm `ORDER BY` vào SQL.

Nếu thứ tự trả về xen kẽ cha A, B rồi lại A, khai báo này có thể làm việc ghép kết quả sai. Với khóa ghép hoặc nhiều cấp, cần bảo đảm thứ tự nhóm phù hợp với định danh và mapping thực tế.

Quan trọng: `resultOrdered` có thể giảm trạng thái giữ cho nested mapping, nhưng nếu đầu ra vẫn là một `List` chứa mọi cha thì danh sách đó vẫn giữ toàn bộ đồ thị đã hoàn thành.

Với Cursor hoặc custom `ResultHandler` dùng nested collection, kết quả phải được nhóm và cấu hình theo yêu cầu của MyBatis để trả về cha đã hoàn chỉnh. Không tắt cơ chế kiểm tra an toàn chỉ để vượt qua lỗi mà chưa chứng minh nhóm hàng đúng.

## 9. Cursor cho xử lý tuần tự: cần giữ cả vòng đời và giới hạn dữ liệu

### 9.1. Mapper trả về Cursor

Với export không cần dựng collection lồng, ưu tiên projection phẳng:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface OrderExportMapper {
    Cursor<OrderExportRow> scanRows(
        @Param("tenantId") long tenantId
    );
}
```

```xml
<select id="scanRows"
        resultType="com.example.order.OrderExportRow"
        fetchSize="500"
        resultSetType="FORWARD_ONLY">
  SELECT id, code, created_at
  FROM orders
  WHERE tenant_id = #{tenantId}
  ORDER BY id
</select>
```

Ví dụ giả định `OrderExportRow` có thuộc tính phù hợp và dự án đã cấu hình ánh xạ `created_at` sang `createdAt`, hoặc thay bằng resultMap/alias tường minh.

`fetchSize=500` là giá trị minh họa. Nó là chỉ dẫn tới JDBC và có điều kiện hỗ trợ riêng theo driver, không phải một cam kết giới hạn heap ở 500 đối tượng.

Với PostgreSQL JDBC, cách lấy kết quả theo cursor thường cần fetch size dương và connection không ở chế độ auto-commit, cùng các điều kiện truy vấn/driver phù hợp. Các driver khác có cơ chế và tùy chọn khác; phải kiểm chứng bằng memory và hành vi thực tế.

### 9.2. Tiêu thụ Cursor bên trong giao dịch còn hiệu lực

```java
@FunctionalInterface
public interface RowSink<T> {
    void write(T row) throws java.io.IOException;
}
```

```java
@Transactional(
    transactionManager = "ordersTransactionManager",
    readOnly = true
)
public long export(long tenantId, RowSink<OrderExportRow> sink)
        throws java.io.IOException {
    long count = 0;
    try (Cursor<OrderExportRow> cursor = mapper.scanRows(tenantId)) {
        for (OrderExportRow row : cursor) {
            sink.write(row);
            count++;
        }
    }
    return count;
}
```

Method thuộc service do Spring quản lý và được gọi qua ranh giới giao dịch hợp lệ. `mapper` là Mapper gắn với datasource của manager tương ứng.

Trong MyBatis Spring, trả Cursor ra ngoài rồi mới lặp sau khi session/giao dịch đã kết thúc có thể gặp cursor đã đóng. Cần đặt việc lặp trong vòng đời tài nguyên thực sự còn hiệu lực. Tạo một callback hoặc response streaming cũng chưa đủ nếu callback chỉ chạy sau khi method mở giao dịch đã trả về.

Sink phải ghi và giải phóng từng phần phù hợp. Nếu `sink.write` chỉ thêm vào một danh sách khác, bạn đã chuyển nơi giữ toàn bộ kết quả chứ chưa giới hạn bộ nhớ.

Không chia sẻ cùng Cursor hoặc SqlSession cho nhiều thread. Nếu đẩy dữ liệu sang hàng đợi xử lý, hàng đợi phải có giới hạn và cơ chế điều tiết; producer nhanh hơn consumer có thể làm heap tăng dù phía đọc dùng Cursor.

### 9.3. Cursor không làm một đối tượng gốc khổng lồ trở nên nhỏ

Một root với hàng trăm nghìn child vẫn cần rất nhiều bộ nhớ nếu phải trả về như một đồ thị hoàn chỉnh. Cursor ở cấp root chỉ giúp giải phóng giữa các root; nó không tự chia nhỏ collection bên trong một root.

Với export, thường nên dùng từng dòng phẳng. Với API, cân nhắc phân trang collection hoặc endpoint riêng thay vì luôn materialize toàn bộ đồ thị.

## 10. Phân lô bằng keyset để kiểm soát working set

Khi không muốn giữ connection/cursor lâu, có thể lấy từng lô root bằng SQL có giới hạn:

```xml
<select id="findNextPage" resultType="com.example.order.OrderRow">
  SELECT id, code, created_at
  FROM orders
  WHERE tenant_id = #{tenantId}
    AND id &gt; #{lastId}
    AND id &lt;= #{upperId}
  ORDER BY id
  LIMIT #{pageSize}
</select>
```

Sau mỗi lô:

1. Lấy child cần thiết theo tập khóa có giới hạn.
2. Xử lý hoặc ghi kết quả của lô.
3. Cập nhật `lastId` từ id cuối đã xử lý.
4. Không giữ các page đã xong trong collection hoặc task đang chờ.
5. Kết thúc vòng đời session/giao dịch theo thiết kế của từng lô.

`upperId` có thể được chốt khi bắt đầu để không chạy đuổi theo các bản ghi mới có id lớn hơn. Nó không tạo một snapshot nhất quán cho mọi cập nhật/xóa xảy ra trong lúc xử lý; yêu cầu nhất quán phải được thiết kế riêng.

Giới hạn SQL ở database rõ ràng hơn việc giả định `RowBounds` luôn biến thành phân trang vật lý. Hành vi SQL cuối cùng còn phụ thuộc plugin và cấu hình.

Số root trong lô cũng không giới hạn chính xác số child hoặc số byte. Với dữ liệu lệch, cần đo lô lớn nhất, giới hạn collection theo nghiệp vụ hoặc chuyển sang projection phẳng.

## 11. Ước lượng ảnh hưởng của concurrency

Giả sử đo được working set đồ thị trung bình khoảng 32 KiB cho mỗi root trong một tình huống đại diện. Một lần tải 1.000 root cần xấp xỉ:

```text
1.000 × 32 KiB = 31,25 MiB
```

Tám request đồng thời có thể cần khoảng 250 MiB chỉ cho các đồ thị đó, chưa gồm JDBC, dữ liệu tạm, JSON, cache và phần còn lại của ứng dụng. Các con số chỉ minh họa phép nhân từ số đo giả định, không phải kích thước mặc định của MyBatis.

Ước lượng peak nên tính theo:

```text
Số công việc đồng thời
× working set đỉnh của mỗi công việc
+ dữ liệu chia sẻ/cache
+ phần nền của ứng dụng/JVM
```

Một tối ưu giảm latency nhưng làm nhiều request lớn chạy đồng thời hơn cũng có thể đổi peak memory. Đo throughput, concurrency và bộ nhớ cùng nhau thay vì chỉ nhìn thời gian một request đơn lẻ.

Tăng `-Xmx` có thể tạo thêm khoảng trống cho working set hợp lệ, nhưng không thay cho việc giới hạn kết quả hoặc sửa retention không có điểm kết thúc. Trong container còn phải chừa phần ngoài heap và giới hạn process thực tế.

## 12. Một quy trình chẩn đoán mẫu

**Hiện tượng:** export 200.000 order làm heap tăng mạnh, GC dày và đôi khi OOM lúc tạo file.

**Kiểm tra đầu tiên:** Mapper trả về `List<OrderGraph>`, mỗi graph có items và một số cột JSON; service sau đó tạo thêm một danh sách chuỗi để ghi file.

**Bằng chứng cần lấy:**

- Số hàng JDBC và số đối tượng cha/con.
- Allocation trong mapping, parse JSON và tạo chuỗi export.
- Retained path từ danh sách kết quả và danh sách chuỗi.
- Đỉnh trước và sau khi bắt đầu ghi file.

**Thay đổi có thể đánh giá:**

- Chỉ SELECT cột thực sự dùng cho export.
- Dùng projection phẳng thay vì dựng graph không cần thiết.
- Tiêu thụ bằng Cursor hoặc các lô keyset có giới hạn.
- Ghi từng phần, không tích lũy thêm danh sách chuỗi.
- Giữ số công việc export đồng thời trong khả năng bộ nhớ và pool.

**Xác minh:** kết quả file không mất hoặc lặp hàng, peak heap giảm, live set sau công việc trở về mức ổn định và tổng thời gian/connection usage vẫn đáp ứng yêu cầu.

Không cần áp dụng mọi thay đổi cùng lúc. Chọn thay đổi dựa trên tầng đang chiếm bộ nhớ, rồi đo lại cùng bộ dữ liệu để biết tác động thực tế.

## 13. Tiêu chí hoàn tất việc tối ưu bộ nhớ

Một thay đổi chỉ được coi là thành công khi giữ đúng dữ liệu và có bằng chứng bộ nhớ phù hợp:

- Đã đo toàn bộ vòng đời sử dụng, gồm lazy load và serialize nếu có.
- Không mất root hoặc child khi thay cách đọc/phân trang.
- Null, thứ tự và định danh trong resultMap vẫn đúng.
- Driver thực sự có hành vi fetch mong đợi.
- Session, cursor, statement và hàng đợi có vòng đời rõ ràng.
- Cache không giữ ngoài chủ đích các đồ thị lớn đã xử lý.
- Peak và live set được kiểm tra dưới concurrency đại diện.
- Độ trễ, throughput và thời gian giữ connection không xấu đi ngoài mức chấp nhận.

Điểm quan trọng nhất là tìm được ai đang giữ dữ liệu và dữ liệu đó còn cần thiết đến thời điểm nào. Khi vòng đời và working set đã rõ, projection, giới hạn lô, Cursor hay điều chỉnh cache mới trở thành những thay đổi có thể kiểm chứng.
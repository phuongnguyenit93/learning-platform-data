# Giữ kết nối và giao dịch trong lúc đọc dữ liệu theo luồng

Đọc dữ liệu theo luồng chỉ hoạt động khi những tài nguyên phục vụ việc đọc còn sống: `ResultSet`, statement, `SqlSession` và connection. Nếu dùng cursor JDBC theo transaction, giao dịch cũng phải tồn tại trong suốt khoảng thời gian driver cần tiếp tục fetch dữ liệu.

Với MyBatis-Spring, một lỗi điển hình là trả `Cursor` ra khỏi phương thức `@Transactional`, rồi bắt đầu duyệt ở bên gọi. Transaction và session có thể đã được hoàn tất trước khi dòng đầu tiên được đọc. Cách thiết kế phù hợp là tiêu thụ cursor bên trong ranh giới sở hữu session/giao dịch, hoặc bắt đầu ranh giới đó ngay trong tác vụ thực sự ghi output.

## 1. Chuỗi tài nguyên của một luồng đọc

```mermaid
flowchart TD
    A[Tác vụ đọc/xuất dữ liệu] --> B[Transaction Spring nếu cần]
    B --> C[SqlSession do MyBatis-Spring quản lý]
    C --> D[Connection JDBC]
    D --> E[Statement]
    E --> F[ResultSet]
    F --> G[Cursor hoặc callback ResultHandler]
    G --> H[Nơi tiêu thụ dữ liệu]
```

Một cursor không chứa sẵn toàn bộ danh sách để có thể sử dụng độc lập sau khi hạ tầng JDBC đã đóng. Nó là một cách tiêu thụ kết quả gắn với tài nguyên đang mở.

Thời gian xử lý mỗi dòng cũng thuộc thời gian sử dụng tài nguyên đó. Nếu nơi tiêu thụ dừng lâu giữa các dòng, connection có thể vẫn được giữ trong lúc chờ.

## 2. Phân biệt trả List và trả Cursor

| Kiểu trả về | Thời điểm có dữ liệu cần thiết | Quan hệ với session sau khi phương thức trả về |
|---|---|---|
| `List<T>` | MyBatis đã tạo danh sách kết quả trước khi trả | Dữ liệu phẳng đã được vật chất hóa có thể dùng sau đó; vẫn cần xét lazy loading nếu có |
| `Cursor<T>` | Có thể còn nhiều dòng chưa đọc/ánh xạ | Phải giữ tài nguyên phục vụ lần đọc tiếp theo |
| Phương thức dùng `ResultHandler` | Callback được gọi trong khi mapper đang xử lý | Việc tiêu thụ đồng bộ diễn ra trước khi mapper kết thúc |

`Cursor` giúp tránh giữ một list lớn, nhưng chuyển trách nhiệm quản lý thời gian tiêu thụ sang bên sử dụng. Giữ một đối tượng cursor trong biến không làm connection tự có vòng đời dài hơn.

## 3. Mapper cursor cho một kết quả phẳng

Mapper:

```java
package com.example.export.persistence;

import com.example.export.model.ExportRow;
import org.apache.ibatis.cursor.Cursor;

public interface ProductExportMapper {
    Cursor<ExportRow> scanActive();
}
```

DTO:

```java
package com.example.export.model;

public class ExportRow {
    private Long id;
    private String name;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

XML minh họa cho schema có cột boolean:

```xml
<mapper namespace="com.example.export.persistence.ProductExportMapper">
    <resultMap id="exportRowMap"
               type="com.example.export.model.ExportRow">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
    </resultMap>

    <select id="scanActive"
            resultMap="exportRowMap"
            resultSetType="FORWARD_ONLY"
            fetchSize="500"
            useCache="false">
        SELECT id, name
        FROM product
        WHERE active = TRUE
        ORDER BY id ASC
    </select>
</mapper>
```

Các lựa chọn `FORWARD_ONLY` và fetch size là một phần cấu hình đọc; chúng chưa bảo đảm mọi driver đều fetch theo luồng. Cần kiểm tra chế độ cursor, auto-commit và tham số driver cụ thể của dự án.

## 4. Mẫu sai: transaction kết thúc trước khi cursor được tiêu thụ

```java
@org.springframework.stereotype.Service
public class IncorrectExportService {
    private final ProductExportMapper mapper;

    public IncorrectExportService(ProductExportMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(readOnly = true)
    public org.apache.ibatis.cursor.Cursor<ExportRow> openRows() {
        return mapper.scanActive();
    }
}
```

Bên gọi:

```java
try (org.apache.ibatis.cursor.Cursor<ExportRow> rows = service.openRows()) {
    for (ExportRow row : rows) {
        process(row);
    }
}
```

Khi `openRows()` được gọi qua proxy và nó sở hữu transaction ngoài cùng, transaction/session được hoàn tất trước khi proxy trả cursor cho bên gọi. Lúc bắt đầu vòng lặp, cursor có thể đã đóng hoặc không còn connection hợp lệ.

Nếu phương thức tình cờ tham gia một transaction ngoài còn sống, đoạn mã có thể chạy được trong một đường gọi. Nhưng API vẫn che giấu yêu cầu về phạm vi tài nguyên, khiến nó hỏng khi được dùng từ một đường gọi khác.

Ngoài transaction Spring, gọi mapper cursor qua `SqlSessionTemplate` cũng không tự giữ session cho bên gọi sau khi mapper trả về. Template thường giải phóng session ngắn của lời gọi, kéo theo cursor được session quản lý. Vì vậy, bỏ annotation không phải cách sửa.

## 5. Mẫu phù hợp: tiêu thụ bên trong service giao dịch

```java
@org.springframework.stereotype.Service
public class ProductExportService {
    private final ProductExportMapper mapper;

    public ProductExportService(ProductExportMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(readOnly = true)
    public long consume(java.util.function.Consumer<ExportRow> sink)
            throws java.io.IOException {
        long count = 0;

        try (org.apache.ibatis.cursor.Cursor<ExportRow> rows =
                 mapper.scanActive()) {
            for (ExportRow row : rows) {
                sink.accept(row);
                count++;
            }
        }

        return count;
    }
}
```

Trong ví dụ, toàn bộ vòng lặp nằm trong thân phương thức giao dịch. `try-with-resources` đóng cursor cả khi duyệt xong, dừng do exception hoặc xảy ra lỗi khác.

`Cursor.close()` có hợp đồng liên quan `IOException`, nên ví dụ khai báo lỗi đó. Nếu ứng dụng chuyển đổi lỗi sang exception khác, cần giữ nguyên nguyên nhân và chính sách transaction phù hợp.

Annotation giao dịch phải có hiệu lực thật: service là bean Spring và lời gọi đi qua proxy. Self-invocation kiểu `this.consume(...)` trong mô hình proxy thông thường không tự tạo transaction mới.

Không gọi `commit()`, `rollback()` hoặc `close()` trên `SqlSessionTemplate` để hỗ trợ cursor. Vòng đời session do MyBatis-Spring quản lý, còn application code đóng cursor mà nó đang tiêu thụ.

## 6. Đóng cursor không nhất thiết trả connection ngay

Khi đóng cursor, tài nguyên đọc kết quả được giải phóng theo cơ chế của cursor/executor. Việc đóng statement còn phụ thuộc đường quản lý statement và session.

Nếu transaction Spring vẫn còn sống, connection gắn với transaction thường vẫn được giữ đến khi transaction hoàn tất. Vì vậy:

```text
Đóng cursor
    không đồng nghĩa
Commit/rollback transaction và trả connection ngay lập tức
```

Không nên để một service giao dịch đọc cursor xong rồi tiếp tục thực hiện công việc dài không cần database. Nếu có thể, đặt phần không cần transaction ra ngoài ranh giới đó, sau khi dữ liệu cần thiết đã được xử lý theo hợp đồng.

Tương tự, không trả connection về pool bằng `connection.close()` trong lúc transaction manager còn sở hữu nó.

## 7. Transaction và cấu hình driver phải phù hợp với nhau

Một số driver chỉ sử dụng cursor/fetch theo đợt trong những điều kiện nhất định, chẳng hạn auto-commit bị tắt hoặc có tham số kết nối chuyên biệt. Driver khác có thể buffer toàn bộ mặc dù API Java trả cursor.

Những điều cần xác minh trên hệ thống mục tiêu:

| Cấu hình | Câu hỏi kiểm tra |
|---|---|
| Fetch size | Driver có tôn trọng giá trị, và tôn trọng theo cách nào? |
| ResultSet type | Có phù hợp với duyệt một chiều không? |
| Auto-commit | Có cho phép kiểu cursor mong muốn không? |
| Transaction | Có giữ tài nguyên qua các lần fetch không? |
| Driver options | Có chế độ cursor/server-side fetch riêng cần cấu hình không? |
| Kết quả có LOB | Dữ liệu lớn có vòng đời đọc riêng không? |

`@Transactional(readOnly=true)` biểu đạt một thuộc tính transaction, không phải công tắc streaming JDBC. Cũng không đặt `autoCommit=false` ở mọi nơi mà bỏ qua việc ai sẽ hoàn tất transaction.

Hãy kiểm thử cả bộ nhớ lẫn cách fetch trên dữ liệu đủ lớn. Chỉ nhìn kiểu trả về `Cursor` chưa chứng minh được mức sử dụng bộ nhớ.

## 8. Trả dữ liệu web theo luồng: mở transaction trong callback thực thi

Một controller có thể trả về callback streaming để framework web chạy sau đó. Nếu controller mở transaction rồi trả callback, transaction của controller không tự kéo dài đến lúc callback chạy, nhất là khi callback chạy trên luồng khác.

Với Spring MVC, có thể tổ chức theo hướng:

```java
@org.springframework.web.bind.annotation.RestController
public class ProductExportController {
    private final ProductTextExportService exportService;

    public ProductExportController(ProductTextExportService exportService) {
        this.exportService = exportService;
    }

    @org.springframework.web.bind.annotation.GetMapping(
        value = "/products/ids",
        produces = "text/plain"
    )
    public org.springframework.web.servlet.mvc.method.annotation
            .StreamingResponseBody exportIds() {
        return output -> exportService.writeIds(output);
    }
}
```

Service được gọi qua proxy **bên trong callback**:

```java
@org.springframework.stereotype.Service
public class ProductTextExportService {
    private final ProductExportMapper mapper;

    public ProductTextExportService(ProductExportMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(
        readOnly = true,
        rollbackFor = java.io.IOException.class
    )
    public void writeIds(java.io.OutputStream output)
            throws java.io.IOException {
        var writer = new java.io.BufferedWriter(
            new java.io.OutputStreamWriter(
                output, java.nio.charset.StandardCharsets.UTF_8
            )
        );

        try (org.apache.ibatis.cursor.Cursor<ExportRow> rows =
                 mapper.scanActive()) {
            for (ExportRow row : rows) {
                writer.write(Long.toString(row.getId()));
                writer.newLine();
            }
            writer.flush();
        }
    }
}
```

Ví dụ xuất một ID mỗi dòng, không phải bộ ghi CSV tổng quát. Writer không đóng stream do tầng web cung cấp; quyền sở hữu output cần tuân theo hợp đồng của tầng web. Cursor được đóng trong service.

Transaction được tạo trên luồng đang thực sự gọi `writeIds`, thay vì kỳ vọng transaction từ controller tự truyền sang. Nếu ứng dụng có nhiều transaction manager, cần chỉ rõ manager phù hợp cho service.

## 9. Nơi tiêu thụ chậm làm transaction dài

Khi mỗi dòng được ghi ra một client chậm, dòng chảy có thể là:

```text
Đọc một phần dữ liệu
    -> chờ ghi output
    -> đọc tiếp
    -> chờ output tiếp
```

Trong lúc đó, connection và transaction có thể vẫn đang được giữ. Tác vụ xuất 10 giây khi chạy nội bộ có thể thành nhiều phút khi client đọc chậm hoặc mạng bị nghẽn.

Các hệ quả cần xem xét:

- Connection pool bị chiếm lâu.
- Transaction hoặc snapshot đọc tồn tại lâu.
- Cơ sở dữ liệu có thể phải giữ phiên bản dữ liệu hoặc tài nguyên khác theo cơ chế isolation của nó.
- Timeout nhàn rỗi hoặc timeout mạng có thể đóng tài nguyên trước khi tác vụ hoàn tất.

Không phải mọi giao dịch chỉ đọc đều khóa chặn writer như nhau; hành vi phụ thuộc cơ sở dữ liệu và isolation. Nhưng read-only không đồng nghĩa với không tiêu thụ tài nguyên.

Một hàng đợi không giới hạn giữa DB và client chỉ chuyển vấn đề sang bộ nhớ. Muốn tách tốc độ hai bên, cần buffer có giới hạn hoặc quy trình tạo artifact xuất độc lập với kết nối HTTP.

## 10. Đừng chờ điều phối khi đã giữ connection nếu có thể tránh

Nếu hệ thống cần giới hạn số tác vụ export chạy đồng thời, nên thực hiện kiểm soát nhận việc trước khi mở transaction đọc.

Ví dụ cấu trúc:

```text
Coordinator không có transaction
  -> kiểm tra/nhận suất chạy export
  -> gọi service transaction đọc và tiêu thụ cursor
  -> giải phóng suất chạy
```

Nếu semaphore hoặc hàng đợi chờ được đặt bên trong phương thức đã bắt đầu transaction, tác vụ có thể chiếm tài nguyên giao dịch chỉ để chờ quyền xử lý. Với một số cấu hình lấy connection lười, thời điểm cấp connection có thể khác, nhưng thiết kế ranh giới rõ ràng vẫn dễ kiểm soát hơn.

Không tăng pool vô hạn để bù cho các luồng đọc chậm. Cần đánh giá đồng thời giới hạn connection của cơ sở dữ liệu, số tác vụ đang chạy và thời gian giữ connection của mỗi tác vụ.

## 11. Phân biệt các loại timeout

| Loại timeout | Chủ yếu giới hạn điều gì? |
|---|---|
| Chờ lấy connection từ pool | Thời gian đợi một connection sẵn sàng |
| Statement/query timeout | Thời gian thực thi SQL theo hỗ trợ JDBC/driver |
| Transaction timeout | Hạn mức của transaction theo manager và cách tài nguyên áp dụng |
| Socket/read timeout của driver | Chờ giao tiếp mạng với cơ sở dữ liệu |
| Timeout web/output | Thời gian xử lý hoặc ghi trả cho client theo hạ tầng web |
| Idle transaction timeout ở DB | Khoảng nhàn rỗi trong transaction theo chính sách DB |

Một timeout không thay thế tất cả các timeout còn lại. Ví dụ, timeout chờ connection không giới hạn một cursor đã có connection và đang đọc suốt nhiều phút.

Cũng không mặc định transaction timeout tạo một bộ đếm nền có thể ngắt mọi đoạn code đang chờ sink. Việc áp dụng timeout và hủy statement còn phụ thuộc transaction manager, driver và thời điểm thực thi/fetch.

Khi cấu hình, xác định rõ tác vụ cần dừng ở lớp nào và kiểm thử đường cleanup sau khi timeout xảy ra.

## 12. Client hủy hoặc sink lỗi: đóng tài nguyên và ghi nhận trạng thái dở dang

Nếu client ngắt kết nối, lần ghi output có thể ném `IOException`. Exception phải được truyền theo hợp đồng để tác vụ ngừng đọc và khối `try-with-resources` đóng cursor.

Không bắt lỗi output rồi tiếp tục quét toàn bộ database dù không còn người nhận. Điều đó tiêu thụ connection và CPU mà không tạo kết quả hữu ích.

Rollback JDBC không thu hồi các byte đã gửi qua HTTP hoặc file đã ghi. Một tác vụ stream có thể đã tạo output một phần trước khi thất bại. Hệ thống cần có trạng thái thành công/thất bại rõ ràng, và nếu hỗ trợ chạy lại thì phải xác định cách tránh trùng hoặc xử lý output dở dang.

Đối với tác vụ cần kết quả hoàn chỉnh có thể tải lại, một quy trình tạo file tạm rồi chỉ công bố sau khi hoàn tất có thể phù hợp hơn kết nối trực tiếp DB → HTTP. Đây là lựa chọn về kiến trúc xuất dữ liệu, không phải thuộc tính riêng của Cursor.

## 13. Tránh truy vấn phụ trên connection đang stream nếu chưa kiểm chứng

Trong vòng lặp:

```java
for (ExportRow row : rows) {
    Detail detail = detailMapper.findByProductId(row.getId());
    process(row, detail);
}
```

mapper phụ có thể sử dụng cùng session/connection đang giữ result set. Một số chế độ streaming không cho chạy statement khác khi kết quả trước chưa tiêu thụ hết; cấu hình khác có thể buffer thêm hoặc thay đổi cách xử lý.

Ngoài ra, mẫu này có thể tạo N+1 và kéo dài transaction rất nhiều.

Cân nhắc projection có đủ dữ liệu, truy vấn theo lô hoặc một quy trình đọc theo khóa. Không mở raw session giữa vòng lặp chỉ để né giới hạn driver mà chưa thiết kế transaction và cache: raw session có thể vẫn dùng chung connection Spring hoặc tạo một transaction độc lập ngoài ý muốn.

## 14. Chia lô để giảm thời gian giữ transaction

Nếu không thể chấp nhận một transaction dài, có thể đọc theo keyset:

```text
Transaction 1: lấy tối đa 500 dòng sau khóa K0, xử lý, kết thúc
Transaction 2: lấy tối đa 500 dòng sau khóa K1, xử lý, kết thúc
...
```

Mỗi lần lấy có thể trả một `List` nhỏ và giải phóng connection trước phần xử lý tiếp theo, tùy thiết kế. Đổi lại, các lô không tự cùng một snapshot.

Cần xác định:

- Khóa/thứ tự ổn định để tiếp tục.
- Dữ liệu mới phát sinh trong khi export có được đưa vào không?
- Các cập nhật hoặc xóa giữa lô được xử lý thế nào?
- Checkpoint nào được lưu sau khi sink xác nhận?
- Có thể phát lại lô mà không tạo output trùng không?

Một mốc ID lớn nhất tại thời điểm bắt đầu có thể giúp giới hạn các dòng mới theo một số mô hình, nhưng không tự đóng băng mọi cập nhật/xóa của các dòng cũ. Nếu cần snapshot nhất quán, phải chọn cơ chế đáp ứng yêu cầu đó thay vì chỉ chia lô.

## 15. ResultHandler có khác gì về vòng đời?

Với `ResultHandler`, callback đồng bộ chạy trong lời gọi mapper nên session phục vụ lời gọi vẫn còn trong lúc callback xử lý. Đây là khác biệt với việc trả cursor rồi tiêu thụ sau khi mapper đã trả về.

Tuy vậy, handler vẫn cần driver/cấu hình phù hợp để không buffer toàn bộ. Nếu callback chậm, connection cũng bị giữ lâu. Nếu callback chạy bất đồng bộ bằng cách đẩy context sang luồng khác, nó không còn có cùng hợp đồng tiêu thụ đồng bộ và transaction cũng không tự truyền theo.

Vì vậy, cả hai API cần cùng một câu hỏi: ai sở hữu tài nguyên, ai tiêu thụ dữ liệu và thời điểm nào toàn bộ công việc đọc đã kết thúc?

## 16. Kiểm thử vòng đời, không chỉ kiểm tra dữ liệu trả về

Các kịch bản nên kiểm chứng:

| Ca kiểm tra | Điều cần quan sát |
|---|---|
| Duyệt hết cursor trong service | Đủ dữ liệu và tài nguyên được trả sau khi hoàn tất |
| Dừng sớm hoặc ném lỗi trong vòng lặp | Cursor được đóng, không giữ connection ngoài dự kiến |
| Trả cursor ra ngoài transaction | Tái hiện được giới hạn vòng đời thay vì dựa vào đường gọi tình cờ |
| Sink cố ý chậm | Thời gian giữ connection, pool và timeout có đúng kỳ vọng? |
| Client hủy output | Tác vụ dừng đọc và cleanup kịp thời |
| Driver ở cấu hình mục tiêu | Bộ nhớ/fetch phù hợp với mục tiêu streaming |
| Nhiều export đồng thời | Giới hạn nhận việc và tài nguyên đáp ứng thiết kế |

Nên theo dõi active connection, thời gian transaction và dấu vết đóng tài nguyên trong kiểm thử tích hợp. Một mock mapper trả cursor giả không chứng minh driver giữ/giải phóng tài nguyên đúng.

Đọc theo luồng giảm nhu cầu giữ toàn bộ dữ liệu trong bộ nhớ bằng cách kéo dài một chuỗi tài nguyên sống trong thời gian tiêu thụ. Thiết kế tốt giữ chuỗi đó trong một phạm vi rõ ràng, có đường kết thúc cho thành công, hủy và lỗi, đồng thời giới hạn ảnh hưởng của nơi tiêu thụ chậm đến connection và transaction.
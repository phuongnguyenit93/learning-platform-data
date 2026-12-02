# Quản lý tài nguyên khi xử lý kết quả bằng Cursor

`Cursor<T>` của MyBatis cho phép duyệt kết quả theo quá trình lấy dữ liệu, thay vì yêu cầu một `List<T>` đã được vật chất hóa hoàn toàn trước khi trả về. Đổi lại, cursor có thể còn phụ thuộc vào `ResultSet`, statement, connection và `SqlSession` đang mở trong suốt thời gian duyệt.

Quy tắc quan trọng là giữ session sống trong toàn bộ phạm vi xử lý cursor, rồi đóng cursor và session khi hoàn tất, dừng sớm hoặc gặp lỗi. Cursor không phải một collection tách rời khỏi cơ sở dữ liệu.

## 1. Cursor giữ liên hệ với tài nguyên nào?

```text
Đơn vị xử lý
    -> SqlSession
        -> JDBC Connection / giao dịch
            -> Statement
                -> ResultSet
                    -> Cursor<T> được duyệt dần
```

Sơ đồ thể hiện quan hệ vòng đời, không phải thứ tự kế thừa lớp. Khi session đóng, tài nguyên cần để tiếp tục lấy dòng có thể đã được giải phóng. Trả cursor ra ngoài rồi mới đóng session không tạo được một tập dữ liệu độc lập.

| Đối tượng | Trách nhiệm của mã ứng dụng |
| --- | --- |
| Cursor | Duyệt trong phạm vi hợp lệ và đóng khi không cần tiếp |
| Session thủ công | Giữ mở trong lúc duyệt, đóng sau đơn vị công việc |
| Giao dịch | Xác định thời gian đọc nhất quán và commit/rollback nếu có ghi |
| Connection pool | Cấp/trả kết nối theo vòng đời sử dụng; không tự biết khi nào nghiệp vụ đã xử lý xong dữ liệu |

Đóng cursor không đồng nghĩa mọi trách nhiệm của session và giao dịch đã kết thúc. Ngược lại, đóng session sẽ làm cursor không còn được coi là hợp lệ để tiếp tục đọc.

## 2. Một mapper trả Cursor

Ví dụ dùng Java 17 với một record phẳng:

```java
package example.model;

import java.math.BigDecimal;

public record ProductRow(Long id, String displayName, BigDecimal unitPrice) {
}
```

Mapper:

```java
package example.persistence;

import example.model.ProductRow;
import java.math.BigDecimal;
import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.cursor.Cursor;
import org.apache.ibatis.mapping.ResultSetType;

public interface ProductCursorMapper {

    @Select("""
        SELECT id, display_name, unit_price
        FROM product
        ORDER BY id
        """)
    @ConstructorArgs({
        @Arg(id = true, column = "id", javaType = Long.class),
        @Arg(column = "display_name", javaType = String.class),
        @Arg(column = "unit_price", javaType = BigDecimal.class)
    })
    @Options(fetchSize = 500, resultSetType = ResultSetType.FORWARD_ONLY)
    Cursor<ProductRow> scanProducts();
}
```

`Cursor` ở đây là `org.apache.ibatis.cursor.Cursor`, không phải `java.sql.ResultSet` và cũng không phải `java.util.stream.Stream`.

Constructor mapping làm rõ cách tạo `ProductRow`. `ORDER BY id` xác định thứ tự xử lý. `fetchSize = 500` là gợi ý tới driver, không phải cam kết cứ đúng 500 đối tượng mới nằm trong bộ nhớ.

## 3. Mẫu quản lý tài nguyên bằng try-with-resources

```java
package example.service;

import example.model.ProductRow;
import example.persistence.ProductCursorMapper;
import java.io.IOException;
import java.util.Objects;
import java.util.function.Consumer;
import org.apache.ibatis.cursor.Cursor;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductScanner {
    private final SqlSessionFactory factory;

    public ProductScanner(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public long processAll(Consumer<ProductRow> sink) throws IOException {
        Objects.requireNonNull(sink, "sink is required");

        try (SqlSession session = factory.openSession();
             Cursor<ProductRow> cursor = session
                     .getMapper(ProductCursorMapper.class)
                     .scanProducts()) {
            long processed = 0;
            for (ProductRow row : cursor) {
                sink.accept(row);
                processed++;
            }
            return processed;
        }
    }
}
```

Session và cursor đều được khai báo là tài nguyên. Java đóng theo thứ tự ngược: cursor trước, session sau. Nếu việc tạo cursor thất bại sau khi session đã mở, session vẫn được đóng khi thoát khối.

`Cursor` có hợp đồng `Closeable`, nên thao tác đóng có thể liên quan tới `IOException`; method ví dụ khai báo ngoại lệ này. Mã gọi cần xử lý hoặc truyền tiếp theo hợp đồng của ứng dụng.

`sink` không nên giữ mọi `ProductRow` vào một danh sách lớn nếu mục tiêu là giới hạn bộ nhớ. Cursor giảm nhu cầu vật chất hóa danh sách ở bước đọc; nó không ngăn consumer tự tích lũy toàn bộ dữ liệu.

Biến `processed` tăng sau khi consumer hoàn tất một phần tử. Nó là số phần tử ứng dụng đã xử lý thành công tại điểm đó, không phải tổng số dòng chắc chắn có trong truy vấn.

## 4. Mẫu sai: trả cursor sau khi session đã đóng

```java
public Cursor<ProductRow> openProducts() {
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(ProductCursorMapper.class).scanProducts();
    }
}
```

Khi method trả về, khối `try` đã đóng session. Người gọi nhận một cursor nhưng không còn phạm vi tài nguyên cần thiết để lấy dữ liệu tiếp.

Không chữa bằng cách bỏ `try` rồi không đóng session. Điều đó chỉ đổi lỗi dùng tài nguyên đã đóng thành nguy cơ giữ tài nguyên không được quản lý.

Cách dễ kiểm soát là đưa toàn bộ vòng lặp vào method sở hữu session, như mẫu `processAll`. Nếu API bắt buộc chuyển quyền sở hữu ra ngoài, cần một abstraction mang rõ cả tài nguyên và trách nhiệm đóng; chỉ trả một cursor mà không nói ai giữ session là chưa đủ.

## 5. Dừng sớm vẫn phải đóng

Không cần duyệt hết cursor mới được đóng. Có thể xử lý một số dòng rồi dừng trong cùng phạm vi tài nguyên:

```java
try (SqlSession session = factory.openSession();
     Cursor<ProductRow> cursor = session
             .getMapper(ProductCursorMapper.class)
             .scanProducts()) {
    int processed = 0;
    for (ProductRow row : cursor) {
        sink.accept(row);
        processed++;
        if (processed == 100) {
            break;
        }
    }
}
```

Câu `break` chỉ dừng vòng lặp, không phải một lệnh đóng cursor. Cursor được đóng nhờ `try-with-resources` sau đó.

Tương tự, `return` sớm hoặc một ngoại lệ trong consumer cũng đi qua bước đóng tài nguyên. Không dựa vào garbage collector để quyết định lúc trả connection về pool.

Nếu chỉ cần 100 dòng về mặt nghiệp vụ, nên cân nhắc giới hạn ngay trong SQL phù hợp với hệ quản trị thay vì mở truy vấn toàn bộ rồi dừng sau 100 phần tử. Dừng sớm ở ứng dụng và giới hạn truy vấn không nhất thiết có cùng chi phí thực thi.

## 6. Ngoại lệ giữa vòng lặp và xử lý một phần

Có thể xảy ra lỗi khi:

- Driver lấy thêm dữ liệu.
- MyBatis chuyển kiểu hoặc tạo đối tượng.
- Consumer ghi file, biến đổi dữ liệu hoặc gọi thành phần khác.
- Tài nguyên được đóng sau khi xử lý.

Giữ phạm vi tài nguyên bảo đảm giải phóng được thực hiện, nhưng không tự làm lại các dòng đã xử lý. Nếu consumer đã ghi 50.000 dòng ra một đích khác rồi lỗi, rollback giao dịch đọc không tự xóa các tác động bên ngoài đó.

Với tác vụ cần chạy lại hoặc tiếp tục, nên thiết kế tính idempotent, trạng thái xử lý và vị trí tiếp tục theo khóa nghiệp vụ ổn định. Chỉ số hiện tại của cursor không phải một checkpoint bền vững có thể áp dụng cho truy vấn chạy lại sau khi dữ liệu thay đổi.

Nếu cùng đơn vị công việc có ghi dữ liệu, cần quản lý rollback/commit rõ ràng. Không chỉ đóng cursor rồi coi giao dịch ghi đã được xử lý xong.

## 7. Cursor là một lượt duyệt

API có các thông tin trạng thái như:

| Method | Ý nghĩa quan sát |
| --- | --- |
| `isOpen()` | Cursor đang ở trạng thái mở để lấy dữ liệu |
| `isConsumed()` | Kết quả đã được tiêu thụ hết theo vòng đời cursor |
| `getCurrentIndex()` | Chỉ số phần tử mà cursor theo dõi |

Một cursor vừa được tạo có thể chưa ở trạng thái `isOpen() == true` trước lần lấy dữ liệu đầu tiên. Vì vậy, không viết điều kiện `if (cursor.isOpen())` như một cách quyết định có được bắt đầu vòng lặp hay không.

Cursor thông thường chỉ cung cấp một iterator cho một lượt duyệt. Không dùng hai vòng `for-each` độc lập trên cùng cursor với kỳ vọng có thể đọc lại từ đầu, và không cố mở nhiều iterator để chia nhau xử lý.

Đóng sớm không có nghĩa đã xử lý toàn bộ kết quả. Nếu nghiệp vụ cần phân biệt hoàn tất với hủy giữa chừng, hãy ghi nhận trạng thái ứng dụng rõ ràng thay vì chỉ kiểm tra rằng cursor đã đóng.

## 8. fetchSize không phải phân trang hoặc giới hạn bộ nhớ tuyệt đối

`fetchSize` là gợi ý mức lấy dữ liệu cho JDBC. Hành vi thật phụ thuộc driver, cấu hình kết nối và cơ sở dữ liệu.

Một số driver cần thêm điều kiện để dùng cơ chế lấy dữ liệu dần, chẳng hạn một thiết lập kết nối hoặc trạng thái giao dịch phù hợp. Một cấu hình hiệu quả với driver này không nên được sao chép nguyên cho mọi hệ quản trị.

| Khái niệm | Điều nó điều khiển |
| --- | --- |
| `fetchSize` | Gợi ý cách driver lấy các đợt dữ liệu |
| Giới hạn/phân trang trong SQL | Phạm vi kết quả mà truy vấn yêu cầu |
| Cursor | Cách ứng dụng duyệt kết quả theo vòng đời tài nguyên |
| Commit theo lô | Ranh giới giao dịch ghi, không tự xuất hiện từ fetch size |

Dùng `Cursor` không bảo đảm driver không buffer nhiều dữ liệu. Cũng không bảo đảm toàn bộ pipeline có bộ nhớ hằng số nếu result mapping hoặc consumer tích lũy đối tượng.

Cần quan sát bộ nhớ và hành vi driver trên khối lượng dữ liệu đại diện, cùng cấu hình triển khai thật. Chỉ kiểm tra một bảng vài dòng không chứng minh streaming hiệu quả ở quy mô lớn.

## 9. Giữ session và transaction trong suốt thời gian đọc

Một cursor chạy lâu thường giữ connection trong khoảng thời gian đó. Nếu consumer xử lý chậm hoặc chờ mạng, connection có thể bị giữ ngay cả lúc cơ sở dữ liệu không bận gửi thêm dòng.

Không đóng session, commit hoặc đổi trạng thái kết nối giữa vòng lặp với giả định cursor sẽ tiếp tục hoạt động như cũ. Việc một commit có đóng result set hay không còn phụ thuộc holdability và driver; không nên xây luồng portable dựa trên giả định đó.

Với đọc nhất quán, một transaction dài còn có thể giữ snapshot hoặc tài nguyên cơ sở dữ liệu theo cơ chế của hệ quản trị. Isolation và thời gian giao dịch cần phù hợp với yêu cầu báo cáo/xuất dữ liệu.

Nếu tải xuất dữ liệu có thể rất lâu, một chiến lược đọc theo các trang có khóa tiếp tục có thể cho phép đóng session giữa các trang. Đổi lại, nó không mặc nhiên giữ cùng snapshot dữ liệu qua mọi trang. Cần chọn theo yêu cầu nhất quán, không xem cursor và phân trang là hai cách hoán đổi hoàn toàn.

## 10. Cẩn thận với SQL phát sinh trong lúc streaming

Trong một số driver hoặc chế độ streaming, chạy một query khác trên cùng connection khi result set đang mở có thể bị hạn chế. Một mapper call trong consumer hoặc một quan hệ lazy loading có thể vô tình phát sinh SQL bổ sung.

Ngoài giới hạn tài nguyên, nested select còn có thể tạo N+1. Một vòng lặp nhìn đơn giản có thể thực hiện một truy vấn chính và hàng loạt truy vấn quan hệ.

Với tác vụ xuất dữ liệu, một projection phẳng lấy đúng các cột cần thiết thường dễ đánh giá hơn. Nếu result map có collection lồng nhau, cần kiểm tra cách sắp xếp theo khóa gốc và cấu hình `resultOrdered` phù hợp với cơ chế cursor/result mapping của MyBatis.

Không coi mỗi lần iterator trả một phần tử là bằng chứng chỉ có đúng một dòng SQL vật lý hoặc không có truy vấn phụ. Hình dạng đối tượng và cách fetch cần được kiểm chứng cùng nhau.

## 11. Sử dụng với MyBatis–Spring

Trong luồng mapper do MyBatis–Spring quản lý, gọi một method trả cursor mà không có phạm vi giao dịch/session bao quanh có thể khiến session kết thúc trước lúc người gọi duyệt kết quả.

Một cách tổ chức là xử lý toàn bộ cursor bên trong một service method có transaction hiệu lực:

```java
@org.springframework.transaction.annotation.Transactional(readOnly = true)
public long processProducts(java.util.function.Consumer<ProductRow> sink)
        throws java.io.IOException {
    try (Cursor<ProductRow> cursor = productCursorMapper.scanProducts()) {
        long processed = 0;
        for (ProductRow row : cursor) {
            sink.accept(row);
            processed++;
        }
        return processed;
    }
}
```

Đoạn method giả định `productCursorMapper` đã được inject và lời gọi thực sự đi qua proxy transaction của Spring theo cấu hình ứng dụng. Một lời gọi nội bộ không đi qua proxy có thể không tạo transaction như mong đợi.

`readOnly = true` thể hiện ý định đọc và có thể ảnh hưởng tối ưu/cấu hình theo transaction manager. Nó không thay nghĩa vụ đóng cursor.

Không trả cursor ra khỏi method transaction rồi mới duyệt ở caller: khi method kết thúc, transaction/session liên quan có thể đã kết thúc. Đặt annotation lên method “mở cursor” là chưa đủ nếu vòng lặp thực sự nằm ngoài phạm vi đó.

Với session do Spring quản lý, không tự gọi `close()` hoặc commit/rollback thủ công trên session. Cursor do method sử dụng vẫn nên có phạm vi đóng rõ như ví dụ.

## 12. Cursor và xử lý bất đồng bộ

Không mở cursor tại luồng request rồi chuyển nó cùng raw session cho một worker để xử lý sau. Cursor, iterator và raw session không phải những tài nguyên dùng chung an toàn giữa các luồng độc lập.

Nếu cần worker, worker nên tự mở session/cursor và xử lý trong phạm vi của nó; hoặc đi vào một service transaction phù hợp ngay trong worker. Transaction của luồng request không tự đi theo khi submit công việc bất đồng bộ.

Nếu muốn tách phần đọc và phần xử lý, có thể dùng một thiết kế hàng đợi/lô có giới hạn rõ, nhưng vẫn phải xác định ai sở hữu cursor, cách đóng khi consumer lỗi và mức backpressure. Đẩy mọi dòng vào một hàng đợi không giới hạn chỉ chuyển vấn đề bộ nhớ sang một cấu trúc khác.

## 13. Cursor hay selectList?

| Nhu cầu | Hướng lựa chọn |
| --- | --- |
| Tập dữ liệu nhỏ, cần duyệt nhiều lần | `selectList` thường dễ quản lý |
| Tập lớn, xử lý một lượt, có thể giữ phạm vi đọc | Cursor có thể phù hợp |
| Cần trả dữ liệu ra ngoài sau khi session đóng | Một kết quả đã vật chất hóa hoặc mô hình phân trang rõ ràng |
| Muốn các đoạn công việc ngắn, có checkpoint | Cân nhắc đọc theo lô/trang bằng khóa ổn định |
| Cần xử lý song song | Thiết kế chia công việc và quyền sở hữu session riêng, không chia cùng cursor |

Cursor có thể giảm chi phí giữ list, nhưng tăng yêu cầu về vòng đời tài nguyên. Chọn nó vì hình dạng công việc và dữ liệu, không chỉ vì muốn thay một kiểu trả về Java.

## 14. Kiểm thử vòng đời tài nguyên

Một kiểm thử tích hợp nên bao phủ:

1. Duyệt hết kết quả và xác nhận số dòng, thứ tự, giá trị mapping.
2. Kết quả rỗng vẫn kết thúc và đóng tài nguyên đúng.
3. Dừng sau một số dòng, xác nhận connection được trả khi phạm vi kết thúc.
4. Consumer ném lỗi giữa vòng lặp, session/cursor vẫn được đóng.
5. Lỗi truy vấn hoặc mapping không làm rò connection.
6. Với Spring, vòng lặp chạy trong transaction/session thực sự có hiệu lực.
7. Với dữ liệu đủ lớn, kiểm tra bộ nhớ và cách driver lấy dữ liệu.

Có thể quan sát chỉ số connection pool trước và sau các lần chạy hoặc dùng công cụ đo phù hợp. Không chỉ kiểm tra `isConsumed()`: một cursor dừng sớm có thể đã được đóng đúng nhưng chưa được tiêu thụ hết, còn việc tiêu thụ xong không thay thế trách nhiệm kết thúc phạm vi session.

## 15. Những lỗi thường gặp

| Biểu hiện | Điểm cần kiểm tra |
| --- | --- |
| Cursor đã đóng khi caller bắt đầu duyệt | Session/transaction đã kết thúc ở method trả cursor |
| Connection pool cạn sau nhiều lần dừng sớm | Cursor hoặc session không được đóng trên đường `break`/lỗi |
| Bộ nhớ vẫn tăng cao | Driver buffer, result mapping tích lũy hoặc consumer giữ dữ liệu |
| Không thể mở iterator lần nữa | Cursor là một lượt duyệt, không phải list |
| Lỗi khi truy vấn phụ trong vòng lặp | Driver hạn chế result set mở trên cùng connection hoặc nested query chưa phù hợp |
| Worker đọc lỗi sau khi request kết thúc | Tài nguyên được mở ở luồng/phạm vi khác rồi bị đóng |
| Đã đặt transaction nhưng vẫn lỗi vòng đời | Vòng lặp nằm ngoài transaction hoặc annotation chưa có hiệu lực qua proxy |

Giữ method xử lý như một phạm vi sở hữu tài nguyên: mở session, mở cursor, duyệt và xử lý, đóng cursor, rồi kết thúc session/giao dịch. Với vòng đời đó, cursor trở thành công cụ đọc một lượt có thể kiểm soát thay vì một tham chiếu phụ thuộc tài nguyên được truyền ra ngoài mà không có người chịu trách nhiệm đóng.
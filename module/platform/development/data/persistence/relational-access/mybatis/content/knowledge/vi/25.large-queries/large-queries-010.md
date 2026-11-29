# Đọc theo lô để giới hạn bộ nhớ và thời gian giữ tài nguyên

Đọc theo lô chia một tập dữ liệu lớn thành nhiều truy vấn có kích thước được kiểm soát. Mỗi truy vấn lấy một nhóm hàng, ứng dụng xử lý nhóm đó rồi tiếp tục từ một mốc đã biết.

Trong MyBatis, cách này có thể giới hạn số đối tượng được giữ cùng lúc và tránh duy trì một `ResultSet`, kết nối hoặc giao dịch đọc suốt thời gian chạy tác vụ. Muốn đạt được lợi ích đó, cần thiết kế cả SQL, vòng đời `SqlSession`, bước xử lý kết quả và cách tiếp tục khi có lỗi.

## 1. “Đọc theo lô” khác những cơ chế nào?

| Cơ chế | Điều được chia nhỏ | Đặc điểm |
|---|---|---|
| Đọc theo lô bằng nhiều truy vấn | Tập dữ liệu nghiệp vụ | Mỗi truy vấn trả một phần; có thể đóng tài nguyên giữa các phần |
| JDBC `fetchSize` | Cách driver lấy thêm hàng của một ResultSet | Vẫn có thể là một truy vấn và một kết nối được giữ lâu |
| MyBatis `Cursor` | Cách ứng dụng duyệt một kết quả | Có thể giảm tích lũy List nhưng cần giữ tài nguyên khi duyệt |
| `ExecutorType.BATCH` | Cách gom thao tác ghi | Không phải chế độ tự chia một truy vấn đọc lớn thành nhiều lô |

Ví dụ một triệu hàng được chia thành các lô 500 hàng. Ứng dụng không cần nhận một `List` gồm một triệu đối tượng, và có thể kết thúc giao dịch đọc sau mỗi lô thay vì sau khi xử lý toàn bộ một triệu hàng.

Không chỉ thêm một vòng `for` trên một danh sách đã tải đầy đủ rồi gọi đó là đọc theo lô. Lúc đó, chi phí đọc và giữ toàn bộ dữ liệu đã xảy ra trước vòng lặp.

## 2. Thiết kế vòng đời một lô

Một luồng phù hợp với nhiều tác vụ xuất hoặc xử lý nền:

```text
Xác định phạm vi công việc
    |
    +-- mở giao dịch/phiên đọc ngắn
    +-- đọc tối đa N hàng sau mốc hiện tại
    +-- hoàn tất và giải phóng tài nguyên đọc
    |
    +-- xử lý lô đã đọc
    +-- ghi nhận mốc hoàn tất nếu cần
    |
    +-- bỏ các tham chiếu không còn dùng
    +-- đọc lô tiếp theo
```

Nếu bước xử lý là gọi dịch vụ khác hoặc ghi ra một nơi nhận chậm, việc tách nó khỏi giao dịch đọc giúp không giữ kết nối đọc trong toàn bộ thời gian chờ nơi nhận.

Đổi lại, các lô không còn tự chia sẻ một snapshot giao dịch duy nhất. Cần xem yêu cầu nhất quán của tác vụ trước khi chọn ranh giới này.

## 3. Chọn mốc tiến lên bằng khóa ổn định

Với quét dữ liệu lớn, phân trang theo khóa thường phù hợp hơn tăng `OFFSET` liên tục. Ví dụ dùng ID duy nhất, không thay đổi và tăng theo thứ tự quét:

```sql
SELECT id, order_code, total_amount
FROM purchase_order
WHERE id > :afterId
ORDER BY id ASC
LIMIT :batchSize;
```

Sau khi xử lý lô, lấy ID lớn nhất đã đọc làm mốc tiếp theo. Không cộng `batchSize` vào ID vì dãy ID có thể có khoảng trống.

```text
Lô 1:  id > 0       --> nhận 4, 8, 15       --> mốc mới 15
Lô 2:  id > 15      --> nhận 20, 21, 30      --> mốc mới 30
Lô 3:  id > 30      --> tiếp tục...
```

Ví dụ giả định ID dương. Nếu khóa có thể âm, là chuỗi hoặc gồm nhiều cột, cần chọn mốc bắt đầu và điều kiện so sánh tương ứng, không dùng số 0 như một mặc định chung.

Nếu sắp theo thời gian có giá trị trùng, cursor phải gồm cả thời gian và khóa phân xử. Một mốc chỉ có timestamp có thể bỏ sót các hàng còn lại trong cùng nhóm thời gian.

## 4. Cố định một cận trên để tác vụ có điểm kết thúc

Nếu bảng liên tục có hàng mới, vòng đọc chỉ dùng `id > afterId` có thể tiếp tục đuổi theo dữ liệu mới. Có thể ghi nhận một cận trên khi tác vụ bắt đầu:

```sql
SELECT COALESCE(MAX(id), 0)
FROM purchase_order;
```

Sau đó mỗi lô dùng:

```sql
WHERE id > :afterId
  AND id <= :upperBound
ORDER BY id ASC
LIMIT :batchSize;
```

Với khóa được cấp tăng theo mô hình phù hợp, những ID mới lớn hơn cận trên không đi vào lần chạy hiện tại. Tác vụ có một phạm vi hữu hạn rõ ràng hơn.

Tuy nhiên, cận trên không phải snapshot đầy đủ. Một giao dịch khác có thể đã được cấp một ID nhỏ hơn cận trên nhưng chỉ commit sau khi tác vụ đi qua vùng đó. Các hàng hiện có cũng có thể bị sửa hoặc xóa giữa các lô.

Nếu cần cố định chính xác tập bản ghi hoặc nội dung tại một thời điểm, có thể cần snapshot của cơ sở dữ liệu, một bảng công việc lưu tập khóa hoặc một cơ chế tạo ảnh chụp phù hợp. `MAX(id)` chỉ giải quyết một phần yêu cầu về phạm vi.

## 5. Mapper đọc từng lô

Ví dụ dùng dialect hỗ trợ `LIMIT`:

```java
package example.export;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderExportMapper {
    long currentUpperBound();

    List<OrderExportRow> findBatch(@Param("afterId") long afterId,
                                   @Param("upperBound") long upperBound,
                                   @Param("limit") int limit);
}
```

`OrderExportRow` là model phẳng chứa `id`, `orderCode` và `totalAmount`, có accessor tương ứng. Nó không chứa thuộc tính lazy cần tiếp tục truy cập cơ sở dữ liệu sau khi phiên đọc đã đóng.

```xml
<mapper namespace="example.export.OrderExportMapper">

    <resultMap id="exportRowMap" type="example.export.OrderExportRow">
        <id property="id" column="id"/>
        <result property="orderCode" column="order_code"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <select id="currentUpperBound" resultType="long" useCache="false">
        SELECT COALESCE(MAX(id), 0)
        FROM purchase_order
    </select>

    <select id="findBatch" resultMap="exportRowMap" useCache="false">
        SELECT id, order_code, total_amount
        FROM purchase_order
        WHERE id &gt; #{afterId}
          AND id &lt;= #{upperBound}
        ORDER BY id ASC
        LIMIT #{limit}
    </select>

</mapper>
```

XML thực tế cần khai báo đầy đủ theo định dạng MyBatis của dự án. Với SQL Server hoặc Oracle, thay mệnh đề giới hạn hàng bằng cú pháp phù hợp mà vẫn giữ điều kiện khóa và thứ tự.

`useCache="false"` tránh dùng cache cấp hai cho những kết quả theo mốc thường chỉ được xử lý một lần. Nó không tự tắt local cache, nhưng mỗi phiên đọc ngắn ở thiết kế dưới đây giúp tránh giữ hàng loạt entry cấp một xuyên suốt tác vụ.

## 6. Service đọc một lô trong một giao dịch ngắn

```java
@Service
public class OrderBatchReader {
    private final OrderExportMapper mapper;

    public OrderBatchReader(OrderExportMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public long readUpperBound() {
        return mapper.currentUpperBound();
    }

    @Transactional(readOnly = true)
    public List<OrderExportRow> readBatch(long afterId,
                                         long upperBound,
                                         int limit) {
        if (limit < 1 || limit > 2000) {
            throw new IllegalArgumentException("Kích thước lô không hợp lệ");
        }
        return mapper.findBatch(afterId, upperBound, limit);
    }
}
```

Ví dụ giả định service được Spring quản lý, lời gọi đi qua proxy, không có giao dịch bao ngoài khiến mọi lô nhập vào cùng một giao dịch kéo dài và manager dùng cùng nguồn dữ liệu với Mapper.

Sau khi `readBatch` trả về theo ranh giới này, danh sách đã được ánh xạ đầy đủ và giao dịch đọc có thể hoàn tất. Mã xử lý sau đó sử dụng các giá trị trong model phẳng, không cần giữ cursor mở.

Giới hạn 2.000 là chính sách minh họa. Cần chọn kích thước thực tế theo kích thước hàng, độ phức tạp ánh xạ, thời gian truy vấn và bộ nhớ sẵn có.

## 7. Bộ điều phối không giữ danh sách của mọi lô

```java
@Service
public class OrderExportJob {
    private final OrderBatchReader reader;

    public OrderExportJob(OrderBatchReader reader) {
        this.reader = reader;
    }

    public void run(Consumer<List<OrderExportRow>> sink) {
        int batchSize = 500;
        long upperBound = reader.readUpperBound();
        long afterId = 0L;

        while (afterId < upperBound) {
            List<OrderExportRow> batch =
                    reader.readBatch(afterId, upperBound, batchSize);

            if (batch.isEmpty()) {
                break;
            }

            sink.accept(batch);

            long nextAfterId = batch.get(batch.size() - 1).getId();
            if (nextAfterId <= afterId) {
                throw new IllegalStateException("Mốc đọc không tiến lên");
            }
            afterId = nextAfterId;
        }
    }
}
```

`Consumer` thuộc `java.util.function`. Đoạn mã minh họa vòng đọc và xử lý tuần tự; chưa cài đặt checkpoint bền vững hay cơ chế chạy lại sau khi tiến trình dừng.

Điểm quan trọng là không có `allRows.addAll(batch)`. Khi ứng dụng không còn giữ tham chiếu tới lô cũ, các đối tượng đó có thể được thu hồi theo cơ chế GC. Không cần và không nên gọi `System.gc()` sau từng lô để mô phỏng việc giải phóng bộ nhớ.

`sink` phải có hợp đồng rõ: xử lý xong trước khi trả về, hoặc chỉ chuyển dữ liệu sang một hàng đợi có giới hạn và cơ chế điều tiết phù hợp. Nếu nó lưu mọi lô vào một collection toàn cục hoặc tạo vô hạn tác vụ bất đồng bộ, bộ nhớ vẫn có thể tăng theo toàn bộ dữ liệu.

## 8. Đừng vô tình giữ một giao dịch bao ngoài

Nếu đặt `@Transactional` ở toàn bộ `OrderExportJob.run`, các lời gọi reader dùng propagation `REQUIRED` mặc định có thể cùng tham gia giao dịch đó. Khi ấy, việc tách thành nhiều phương thức không tự giải phóng tài nguyên sau mỗi lô theo mục tiêu ban đầu.

```text
Một giao dịch bao cả job
    --> đọc lô 1
    --> xử lý lô 1
    --> đọc lô 2
    --> xử lý lô 2
    --> ...
    --> cuối job mới hoàn tất
```

Hãy xác định giao dịch ở nơi gọi thật, không chỉ trên lớp reader. Nếu cần bảo vệ bộ điều phối khỏi việc bị gọi trong giao dịch bao ngoài, có thể dùng một chính sách propagation phù hợp như `NEVER` theo thiết kế của ứng dụng.

`REQUIRES_NEW` ở reader có thể tạo giao dịch đọc mới, nhưng nếu giao dịch ngoài vẫn tồn tại thì tài nguyên của giao dịch ngoài có thể bị giữ khi nó bị tạm ngưng. Đó không phải cách tự động làm biến mất chi phí của một giao dịch job kéo dài.

Self-invocation cũng cần chú ý: gọi trực tiếp một phương thức `@Transactional` từ cùng đối tượng trong cơ chế proxy thông thường không tạo ra cùng ranh giới như gọi qua bean proxy riêng.

## 9. Bộ nhớ được giới hạn bởi toàn bộ pipeline

Một ước lượng thực hành:

```text
bộ nhớ đang dùng cho luồng đọc
    ≈ dữ liệu lô hiện tại
    + bộ đệm driver/MyBatis
    + dữ liệu bước xử lý đang giữ
    + hàng đợi hoặc các lô xử lý đồng thời
```

Batch size bằng 500 không bảo đảm chỉ có 500 đối tượng. Một hàng có collection lớn, payload nhị phân hoặc nhiều chuỗi có thể tạo một đồ thị đối tượng đáng kể.

Các cách giữ giới hạn rõ ràng gồm chọn đúng cột cần thiết, dùng model phẳng cho tác vụ xuất, không tạo thêm truy vấn cho từng hàng nếu có thể tránh và giới hạn số lô chờ xử lý.

Nếu chạy song song 8 lô, bộ nhớ cần tính cho những lô đang được đọc, đang xử lý và đang nằm trong hàng đợi, thay vì chỉ lấy kích thước một lô làm mốc.

## 10. Checkpoint phải đại diện cho công việc đã hoàn tất

Với tác vụ dài, nên ghi nhận trạng thái có thể tiếp tục sau khi tiến trình dừng. Một checkpoint có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| Job ID | Phân biệt lần chạy và hợp đồng đầu vào |
| Cận trên | Giữ cùng phạm vi khi tiếp tục job |
| Mốc cuối hoàn tất | Khóa cuối của phần đã được xử lý theo hợp đồng |
| Bộ lọc/phiên bản tác vụ | Tránh tiếp tục bằng một tập điều kiện khác |
| Trạng thái và thời điểm cập nhật | Phục vụ điều phối, quan sát và xử lý lỗi |

Không tính lại cận trên tùy tiện khi chạy lại nếu mục tiêu là tiếp tục đúng phạm vi cũ. Nếu bộ lọc thay đổi, một checkpoint khóa cũ có thể không còn mô tả đúng phần công việc đã làm.

Thường chỉ nâng checkpoint sau khi bước xử lý lô thành công. Nếu lưu mốc ngay sau khi đọc nhưng trước khi xử lý, tiến trình dừng có thể khiến lần chạy sau bỏ qua dữ liệu chưa được thực hiện.

### 10.1. Khoảng lỗi giữa xử lý và lưu mốc

Xét trình tự:

```text
Đọc lô --> ghi kết quả ra nơi nhận --> tiến trình dừng --> chưa lưu checkpoint
```

Khi chạy lại, lô có thể được đọc và xử lý lần nữa. Vì vậy, đọc theo lô cộng checkpoint không tự tạo ra bảo đảm xử lý đúng một lần.

Cần thiết kế nơi nhận có khả năng lặp an toàn, chẳng hạn nhận diện bằng khóa job cùng khóa bản ghi, hoặc phối hợp kết quả và checkpoint trong một cơ chế giao dịch đáp ứng yêu cầu. Nếu nơi nhận là hệ thống ngoài, không mặc định giao dịch đọc MyBatis có thể bao trùm tác động đó.

Nếu lỗi xảy ra giữa lô sau khi vài hàng đã được xử lý, không nâng mốc qua phần chưa hoàn tất chỉ để tránh đọc lại. Quy tắc chạy lại phải xử lý được cả phần đã thành công trước lỗi.

## 11. Tính nhất quán khi mỗi lô dùng giao dịch riêng

Mỗi lô có thể nhìn một trạng thái cơ sở dữ liệu khác nhau. Các hiện tượng cần đánh giá gồm:

- Hàng bị xóa trước khi đến lượt đọc.
- Một thuộc tính thay đổi sau khi lô trước đã đọc.
- Hàng chuyển vào hoặc ra khỏi điều kiện lọc.
- Giao dịch khác commit muộn một hàng có khóa nằm trước mốc đã đi qua.

Với tác vụ thống kê gần thời gian thực, một mức thay đổi có thể được chấp nhận. Với xuất dữ liệu cần phản ánh chính xác một thời điểm, mô hình nhiều giao dịch ngắn cần thêm một cách cố định dữ liệu hoặc tập khóa phù hợp.

Giữ một giao dịch dài có thể cung cấp đặc tính snapshot theo cơ sở dữ liệu và mức cô lập, nhưng lại giữ tài nguyên lâu hơn. Đây là đánh đổi phải được chọn có chủ đích; không có batch size nào tự giải quyết cả hai yêu cầu.

Nếu dùng một bảng công việc lưu tập ID, còn phải xác định có cần đóng băng cả nội dung hay chỉ đóng băng danh sách bản ghi. Đọc lại nội dung sau đó vẫn có thể thấy dữ liệu đã thay đổi.

## 12. Chọn kích thước lô bằng phép đo

Lô quá nhỏ tạo nhiều truy vấn và nhiều lần bắt đầu/kết thúc giao dịch. Lô quá lớn tăng heap và thời gian hoàn tất một lần xử lý, làm lượng công việc phải đọc lại sau lỗi lớn hơn.

Nên đo đồng thời:

- Thời gian truy vấn của mỗi lô.
- Thời gian xử lý của nơi nhận.
- Bộ nhớ đỉnh và thời gian GC.
- Thời gian dùng kết nối cùng mức chờ pool.
- Số lô hoàn tất và tốc độ tiến lên của checkpoint.
- Khối lượng phải chạy lại khi một lô thất bại.

Khi nơi nhận chậm, tăng batch size không nhất thiết tăng thông lượng. Có thể chỉ làm giữ nhiều dữ liệu chờ hơn. Nếu truy vấn ngày càng chậm theo mốc, kiểm tra execution plan, điều kiện lọc và index thay vì chỉ điều chỉnh kích thước lô.

## 13. Kiểm chứng các ranh giới và tình huống lỗi

| Tình huống | Điều cần xác nhận |
|---|---|
| Không có dữ liệu | Job kết thúc bình thường, không lặp vô hạn |
| Dữ liệu ít hơn một lô | Mọi hàng được xử lý và mốc tiến đúng |
| Số hàng là bội số kích thước lô | Truy vấn kết thúc không gây lặp lại lô cuối |
| ID có khoảng trống | Không bỏ dữ liệu do cộng số học vào ID |
| Lỗi ở bước xử lý | Checkpoint không đi qua phần chưa hoàn tất |
| Dừng sau khi nơi nhận đã ghi nhưng trước checkpoint | Chạy lại không tạo tác động sai do lặp |
| Thêm dữ liệu trong lúc chạy | Cận trên và chính sách nhất quán được tuân thủ |
| Gọi job từ một giao dịch bao ngoài | Phát hiện khác biệt vòng đời tài nguyên so với thiết kế |
| Nơi nhận chậm | Bộ nhớ và hàng đợi vẫn được giới hạn |

Kiểm tra trên dữ liệu đủ lớn để quan sát thời gian giữ kết nối và mức dùng heap. Một test chỉ có vài hàng có thể xác nhận logic mốc nhưng không chứng minh tài nguyên được giới hạn ở quy mô tác vụ thật.

## 14. Nguyên tắc triển khai

Chọn khóa tiến lên ổn định, giới hạn mỗi truy vấn ở mức SQL và giữ giao dịch đọc theo đúng phạm vi mong muốn. Xử lý lô mà không tích lũy toàn bộ kết quả, đồng thời kiểm soát các hàng đợi và bước bất đồng bộ phía sau.

Với tác vụ cần chạy lại, thiết kế checkpoint và tính lặp an toàn cùng lúc. Đọc theo lô chỉ đạt mục tiêu khi SQL, phiên MyBatis, giao dịch, bộ nhớ và hợp đồng hoàn tất công việc đều có ranh giới rõ ràng.

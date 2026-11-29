# Bảo vệ bất biến trải trên nhiều bản ghi hoặc nhiều bảng

Một bất biến dữ liệu là điều kiện phải luôn đúng sau các giao dịch hợp lệ. Khi điều kiện chỉ nằm trên một hàng, có thể dùng cập nhật có điều kiện, version hoặc constraint của hàng đó. Khi điều kiện phụ thuộc tổng hợp nhiều hàng hay nhiều bảng, việc từng hàng được cập nhật đúng chưa đủ để bảo vệ toàn bộ quy tắc.

Ví dụ “tổng số chỗ đã đặt không vượt sức chứa” không thể được bảo vệ chỉ bằng version của từng phiếu đặt. Hai giao dịch có thể chèn hai phiếu khác nhau, không xung đột trực tiếp trên cùng hàng, nhưng tổng cuối cùng vẫn vượt giới hạn. Cần tạo một cơ chế điều phối chung cho những giao dịch ảnh hưởng cùng bất biến.

## 1. Nhận diện phạm vi bất biến

| Bất biến | Phạm vi |
|---|---|
| Tồn kho của một hàng không âm | Một hàng |
| Mỗi tenant có một SKU duy nhất | Nhiều hàng, có thể biểu đạt bằng unique constraint |
| Phiếu đặt phải tham chiếu sự kiện tồn tại | Quan hệ giữa bảng, có thể biểu đạt bằng foreign key |
| Tổng chỗ đặt đang hoạt động không vượt sức chứa | Nhiều hàng chi tiết và một cấu hình sức chứa |
| Số quota đã dùng bằng tổng các khoản cấp phát | Nhiều hàng/bảng phải được cập nhật nhất quán |
| Chuyển một khoản giữa hai tài khoản không làm thay đổi tổng | Nhiều hàng và có thể thêm bảng ghi nhận nghiệp vụ |

Đầu tiên hãy tìm constraint DB có thể biểu đạt trực tiếp quy tắc: `NOT NULL`, `CHECK`, `UNIQUE`, foreign key hoặc cơ chế chuyên biệt mà DB hỗ trợ.

Nhưng một `CHECK` thông thường trên một hàng không phải công cụ tổng quát để kiểm tra `SUM` của mọi hàng khác. Không viết một phép tổng hợp đa bảng vào constraint theo giả định mọi DB đều hỗ trợ và điều phối đồng thời như mong muốn.

## 2. Transaction nguyên tử chưa đủ ngăn write skew

Giả sử sự kiện chỉ còn một chỗ và chưa có phiếu đặt:

```text
A: đọc tổng đã đặt = 0
B: đọc tổng đã đặt = 0
A: thấy 0 < 1, chèn phiếu đặt R1
B: thấy 0 < 1, chèn phiếu đặt R2
A: commit
B: commit
```

Mỗi transaction đều có thể nguyên tử: không có phiếu nào được ghi dở dang. Nhưng trạng thái cuối có hai chỗ đặt cho sức chứa một.

```mermaid
flowchart TD
    A[Transaction A đọc cùng điều kiện] --> A1[Ghi hàng R1]
    B[Transaction B đọc cùng điều kiện] --> B1[Ghi hàng R2]
    A1 --> C[Không nhất thiết xung đột trên cùng hàng]
    B1 --> C
    C --> D[Bất biến tổng hợp có thể bị vi phạm]
```

Đây là lý do chỉ thêm `@Transactional` hoặc version vào từng phiếu mới không đủ. Cần phối hợp các giao dịch trên một tài nguyên chung, hoặc dùng cơ chế isolation/constraint có khả năng bảo vệ quy tắc đó.

## 3. Tạo một hàng điều phối cho mỗi phạm vi bất biến

Một thiết kế thường dùng là duy trì số lượng đã cấp phát ngay trên hàng sức chứa. Mọi thao tác tạo/hủy phải thay đổi hàng này cùng bảng phiếu trong một transaction.

Ví dụ PostgreSQL:

```sql
CREATE TABLE event_capacity (
    event_id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL,
    allocated INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT ck_capacity_non_negative CHECK (capacity >= 0),
    CONSTRAINT ck_allocated_range
        CHECK (allocated >= 0 AND allocated <= capacity)
);

CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    event_id BIGINT NOT NULL REFERENCES event_capacity(event_id),
    quantity INTEGER NOT NULL,
    state VARCHAR(20) NOT NULL,
    CONSTRAINT ck_reservation_quantity CHECK (quantity > 0),
    CONSTRAINT ck_reservation_state CHECK (state IN ('ACTIVE', 'CANCELLED'))
);
```

Có hai điều kiện cần bảo vệ:

```text
0 <= event_capacity.allocated <= event_capacity.capacity

event_capacity.allocated
  = SUM(quantity của reservation ACTIVE thuộc sự kiện)
```

CHECK trên bảng sức chứa bảo vệ điều kiện đầu. Điều kiện thứ hai cần giao thức cập nhật nhất quán giữa hai bảng; nó không được tạo ra tự động chỉ vì schema có foreign key.

## 4. Cập nhật có điều kiện để giành quota nguyên tử

Mapper sức chứa:

```java
public interface EventCapacityMapper {
    int tryAllocate(
        @org.apache.ibatis.annotations.Param("eventId") long eventId,
        @org.apache.ibatis.annotations.Param("quantity") int quantity
    );
}
```

XML:

```xml
<mapper namespace="com.example.booking.EventCapacityMapper">
    <update id="tryAllocate">
        UPDATE event_capacity
        SET allocated = allocated + #{quantity}
        WHERE event_id = #{eventId}
          AND #{quantity} &gt; 0
          AND allocated &lt;= capacity - #{quantity}
    </update>
</mapper>
```

Thay vì đọc SUM rồi quyết định trong Java, phép kiểm tra khả năng cấp phát nằm trong chính UPDATE của hàng chung. Các giao dịch cạnh tranh cùng sự kiện phải tương tác với cùng hàng theo cơ chế DB; nếu xung đột làm transaction bị hủy theo isolation, ứng dụng phải xử lý lỗi đó phù hợp.

Số dòng ảnh hưởng theo executor thực thi thông thường:

- `1`: đã giành được quota trong transaction hiện tại.
- `0`: điều kiện không được đáp ứng hoặc không có hàng sự kiện.

Đây chưa phải “đã commit thành công”. Việc ghi phiếu và hoàn tất transaction vẫn còn phía sau.

Không áp dụng logic số dòng này nguyên trạng với BATCH executor, nơi mapper có thể trả giá trị đánh dấu trước khi JDBC thực thi.

## 5. Ghi phiếu trong cùng transaction

Mapper phiếu:

```java
public interface ReservationMapper {
    int insert(
        @org.apache.ibatis.annotations.Param("id") long id,
        @org.apache.ibatis.annotations.Param("eventId") long eventId,
        @org.apache.ibatis.annotations.Param("quantity") int quantity
    );
}
```

```xml
<mapper namespace="com.example.booking.ReservationMapper">
    <insert id="insert">
        INSERT INTO reservation (id, event_id, quantity, state)
        VALUES (#{id}, #{eventId}, #{quantity}, 'ACTIVE')
    </insert>
</mapper>
```

Service:

```java
@org.springframework.stereotype.Service
public class BookingService {
    private final EventCapacityMapper capacities;
    private final ReservationMapper reservations;

    public BookingService(EventCapacityMapper capacities,
                          ReservationMapper reservations) {
        this.capacities = capacities;
        this.reservations = reservations;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "bookingTransactionManager"
    )
    public void book(long reservationId, long eventId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity phải lớn hơn 0");
        }

        int allocated = capacities.tryAllocate(eventId, quantity);
        if (allocated != 1) {
            throw new IllegalStateException(
                "Không thể cấp đủ chỗ cho yêu cầu"
            );
        }

        int inserted = reservations.insert(reservationId, eventId, quantity);
        if (inserted != 1) {
            throw new IllegalStateException("Không ghi được phiếu đặt");
        }
    }
}
```

Các mapper phải gắn với factory/template dùng đúng datasource của transaction manager. Mã phiếu trong ví dụ do bên gọi cung cấp; dự án có thể chọn cơ chế định danh phù hợp.

Nếu insert phiếu thất bại, exception runtime truyền ra làm Spring rollback cả lần tăng `allocated` theo quy tắc mặc định. Nhờ đó, không có quota bị giữ mà không có phiếu tương ứng.

Không bắt duplicate của phiếu rồi trả về bình thường trong khi vẫn để transaction commit phần tăng `allocated`. Nếu muốn idempotency, cần thiết kế cách nhận diện yêu cầu và phạm vi rollback/đọc lại rõ ràng.

## 6. Vì sao bộ đếm chung khác SUM trước khi INSERT?

Với SUM trước insert, hai giao dịch có thể đọc cùng kết quả rồi chèn hai hàng khác nhau. Không có hàng chung buộc quyết định của chúng tương tác.

Với hàng `event_capacity`, cả hai phải cập nhật cùng `allocated` theo điều kiện. Ví dụ sức chứa một:

```text
A: tryAllocate(1) -> thành công trong transaction A
B: tryAllocate(1) -> cạnh tranh cùng hàng
A: insert phiếu và commit
B: không được tăng allocated vượt capacity
```

Cách DB chờ hoặc báo conflict tùy isolation và hệ quản trị, nhưng constraint và điều kiện cập nhật không cho phép `allocated` vượt sức chứa.

Tuy nhiên, tổng phiếu chỉ khớp allocated nếu mọi đường thay đổi phiếu tuân thủ giao thức. Một script chèn thẳng phiếu mà không tăng bộ đếm vẫn có thể phá điều kiện thứ hai.

Hàng điều phối là một điểm bảo vệ chung, không phải một phép tự đồng bộ mọi bảng.

## 7. Hủy phiếu phải cập nhật cả hai phía đúng một lần

Nếu hủy một phiếu ACTIVE, cần đổi trạng thái và trả lại đúng số quota đã giữ. Không lấy số lượng hoàn trả từ request nếu dữ liệu đã lưu mới là nguồn quyết định.

Một trình tự nhất quán có thể là:

```text
Bắt đầu transaction
  1. Khóa hàng event_capacity của eventId
  2. Đọc/khóa phiếu thuộc chính eventId
  3. Nếu đã CANCELLED: không trả quota thêm lần nữa
  4. Nếu ACTIVE: đổi trạng thái thành CANCELLED
  5. Giảm allocated theo quantity đã lưu
Commit
```

Mọi đường tạo/hủy nên tuân thủ thứ tự tài nguyên nhất quán, ví dụ hàng sự kiện trước rồi phiếu. Nếu hủy khóa phiếu trước còn tạo giữ khóa sự kiện rồi chờ phiếu, hệ thống có thể tạo một chu trình chờ.

Câu giảm cần có điều kiện bảo vệ và kiểm tra số dòng ảnh hưởng:

```sql
UPDATE event_capacity
SET allocated = allocated - #{storedQuantity}
WHERE event_id = #{eventId}
  AND allocated >= #{storedQuantity};
```

Nếu cập nhật không được đúng như mong muốn, rollback và chẩn đoán sự không nhất quán. Không tự ép `allocated` về 0 để che lỗi, vì điều đó có thể làm mất dấu vết quota của các phiếu còn hoạt động.

## 8. Thay đổi sức chứa và số lượng cũng phải cùng giao thức

Giảm sức chứa phải kiểm tra không xuống dưới số đã cấp phát:

```sql
UPDATE event_capacity
SET capacity = #{newCapacity}
WHERE event_id = #{eventId}
  AND #{newCapacity} >= allocated;
```

CHECK trong schema vẫn bảo vệ trường hợp cập nhật sai.

Thay đổi số lượng của một phiếu cần tính chênh lệch từ dữ liệu hiện tại và cập nhật cả phiếu lẫn quota trong cùng transaction. Nếu tăng thêm ba chỗ, phải giành được ba quota bổ sung; nếu giảm, trả lại đúng phần chênh lệch.

Chuyển phiếu từ sự kiện A sang B còn ảnh hưởng hai hàng sức chứa. Cần khóa/cập nhật theo một thứ tự toàn cục nhất quán, chẳng hạn theo event ID, rồi bảo đảm thất bại ở B rollback cả phần thay đổi ở A.

Không chỉ tối ưu đường tạo mới mà bỏ quên hủy, sửa, chuyển, import hoặc tác vụ quản trị. Bất biến chỉ mạnh bằng đường ghi ít được kiểm soát nhất.

## 9. Dùng khóa hàng điều phối thay cho bộ đếm khi nào?

Một chiến lược khác là khóa một hàng cha luôn tồn tại, sau đó đọc dữ liệu chi tiết và kiểm tra tổng. Nó có thể phù hợp khi quyết định phức tạp, khó biểu đạt bằng một phép cập nhật bộ đếm.

Ví dụ ý tưởng:

```text
Khóa hàng sự kiện
    -> đọc các phiếu cần tính
    -> kiểm tra bất biến
    -> ghi các thay đổi
    -> commit
```

Nhưng có các điều kiện quan trọng:

- Mọi transaction ảnh hưởng bất biến phải lấy cùng khóa theo giao thức.
- Hàng điều phối phải tồn tại; khóa một hàng chưa có không có semantics chung cho mọi DB.
- Truy vấn tổng sau khi lấy khóa phải quan sát dữ liệu phù hợp với giao thức.
- Local cache và cache cấp hai không được thay thế một locking read cần đến DB.

Đặc biệt, lấy khóa không tự làm mới mọi snapshot đã tồn tại trong transaction. Một truy vấn SUM thông thường có thể nhìn dữ liệu theo isolation của transaction. Cần chọn cách đọc/isolation đúng, không giả định chờ được khóa là mọi SELECT sau đó luôn thấy commit mới nhất.

Duy trì một counter cập nhật nguyên tử có thể giảm nhu cầu tính lại tổng trong đường ghi, nhưng đổi lại phải bảo đảm counter được cập nhật đúng ở mọi nghiệp vụ.

## 10. Version phải đặt ở tài nguyên chung nếu dùng optimistic locking

Version riêng trên từng phiếu không phát hiện hai transaction tạo hai phiếu khác nhau. Nếu muốn điều phối optimistic, có thể dùng version của hàng quota chung:

```sql
UPDATE event_capacity
SET allocated = allocated + #{quantity},
    version = version + 1
WHERE event_id = #{eventId}
  AND version = #{expectedVersion}
  AND allocated <= capacity - #{quantity};
```

Version là cơ chế phát hiện một quyết định được tính từ trạng thái cũ của cùng tài nguyên. Nếu cập nhật thất bại do conflict có thể phục hồi, cần kết thúc transaction rồi đọc lại và đánh giá toàn bộ đơn vị công việc trong attempt mới.

Không chỉ thay version đầu vào rồi lặp câu UPDATE mà giữ nguyên những quyết định phụ thuộc dữ liệu cũ.

Trong ví dụ counter đơn giản, điều kiện quota ngay trên UPDATE có thể đã đáp ứng mục tiêu mà không cần đọc version trước. Chọn version khi nó bảo vệ một phần quyết định thực sự cần đến, không thêm chỉ để có một trường concurrency.

## 11. SERIALIZABLE là một lựa chọn có điều kiện

Một mức isolation có tính tuần tự phù hợp có thể bảo vệ các lịch thực thi mà isolation yếu hơn cho phép, kể cả những xung đột không chỉ là hai UPDATE cùng hàng. Nhưng ứng dụng phải sẵn sàng nhận serialization failure và retry toàn transaction.

Cần kiểm tra:

- DB cung cấp semantics gì cho mức isolation đó?
- Những statement nào tham gia transaction?
- Có đường ghi nào chạy ngoài transaction hoặc trên tài nguyên khác không?
- Tỷ lệ conflict và chi phí retry có chấp nhận được không?
- Tác dụng phụ ngoài JDBC có thể phát lại an toàn không?

Không coi việc đổi một enum isolation là thay thế cho việc mô tả bất biến và kiểm thử cạnh tranh. Nó cũng không biến một transaction cục bộ thành transaction bao trùm nhiều database độc lập.

## 12. Cache không phải nơi phân xử quota

Một cache tổng số đặt chỗ có thể hữu ích cho màn hình, nhưng không nên là nguồn quyết định cuối cùng cho một giới hạn nghiêm ngặt nếu nó có thể trễ.

Đường ghi cần dựa vào cơ chế điều phối của nguồn dữ liệu có quyền quyết định, chẳng hạn UPDATE có điều kiện trên hàng quota. Các truy vấn khóa phải thực sự xuống DB; với MyBatis, cần kiểm soát local cache và cache cấp hai phù hợp.

Hai tiến trình có cache cấp hai mặc định riêng không tự đồng bộ được quota chỉ vì cùng mapper XML. Một khóa Java trong một JVM cũng không bảo vệ các instance khác.

Nếu cache biểu diễn quota đã dùng, cần chính sách invalidation/độ trễ cho phần hiển thị. Không lấy việc màn hình hiển thị số còn lại làm bằng chứng rằng một giao dịch mới chắc chắn sẽ được cấp quota.

## 13. Bất biến trải qua nhiều database

Một transaction manager JDBC cục bộ không tự bảo đảm commit/rollback nguyên tử trên hai datasource độc lập. Nếu quota ở database A còn phiếu ở database B, ví dụ transaction cùng datasource ở trên không áp dụng nguyên trạng.

Các lựa chọn kiến trúc có thể gồm:

- Đưa quyết định bất biến và dữ liệu tối thiểu cần thiết về một nguồn có quyền quyết định chung.
- Phân bổ quota thành các phần ngân sách được kiểm soát cho từng phạm vi.
- Sử dụng cơ chế giao dịch phân tán phù hợp nếu hệ thống hỗ trợ và yêu cầu.
- Chọn quy trình eventual consistency với bù trừ nếu nghiệp vụ chấp nhận trạng thái trung gian.

Bù trừ sau đó không đồng nghĩa bất biến nghiêm ngặt luôn đúng tại mọi thời điểm. Phải nêu rõ điều kiện nào được phép tạm thời và điều kiện nào không được phép vi phạm.

## 14. Kiểm thử cạnh tranh theo bất biến cuối cùng

Một test tốt không chỉ kiểm tra từng mapper trả đúng số dòng. Nó phải chạy các giao dịch độc lập cạnh tranh và kiểm tra trạng thái cuối.

Ví dụ:

```text
Sức chứa = 1, allocated = 0
Hai giao dịch cùng yêu cầu 1 chỗ
Đợi cả hai kết thúc
Kiểm tra:
  allocated nằm trong [0, capacity]
  tổng quantity ACTIVE bằng allocated
  không có phiếu mồ côi hoặc cập nhật dở dang
```

Các ca cần kiểm tra:

| Kịch bản | Bất biến cần xác minh |
|---|---|
| Hai lần đặt cạnh tranh | Không vượt sức chứa |
| Lỗi sau tăng quota, trước insert | Counter được rollback cùng transaction |
| Insert bị duplicate | Không làm rò quota nếu transaction thất bại |
| Hai lần hủy cùng phiếu | Không trả quota hai lần |
| Hủy và đặt đồng thời | Counter và tổng phiếu vẫn khớp |
| Giảm capacity khi có phiếu | Không giảm xuống dưới allocated |
| Chuyển giữa hai sự kiện | Không rò quota ở một phía khi phía kia lỗi |
| Retry sau conflict | Không tạo phiếu hoặc side effect trùng ngoài hợp đồng |

Dùng latch/barrier để điều phối test, có timeout hữu hạn và mỗi luồng có transaction/session riêng. Chạy trên DB mục tiêu để kiểm tra đúng isolation, constraint và lock semantics.

## 15. Đối soát giúp phát hiện drift, không thay thế bảo vệ đường ghi

Có thể có một tác vụ đối soát:

```sql
SELECT event_id, SUM(quantity) AS actual_allocated
FROM reservation
WHERE state = 'ACTIVE'
GROUP BY event_id;
```

Kết quả được so sánh với `event_capacity.allocated` theo một thời điểm/transaction phù hợp. Nó giúp phát hiện lỗi từ đường ghi cũ, script hoặc sự cố triển khai.

Nhưng chạy đối soát mỗi đêm không đáp ứng một bất biến nghiêm ngặt trong ngày. Cơ chế này bổ sung quan sát và phục hồi, không thay thế giao thức cập nhật nguyên tử.

Khi đưa counter vào một hệ thống đã có dữ liệu, cần kiểm tra dữ liệu hiện tại, khởi tạo giá trị đúng và kiểm soát thời điểm chuyển các đường ghi sang giao thức mới. Một counter khởi tạo sai sẽ làm quyết định sau đó sai ngay cả khi từng UPDATE mới đều đúng.

Bảo vệ bất biến nhiều hàng/bảng cần một điểm điều phối rõ ràng và một giao thức mà mọi đường ghi tuân thủ. Constraint bảo vệ những phần DB biểu đạt được, transaction gắn các thay đổi thành một đơn vị, còn khóa hoặc cập nhật có điều kiện điều phối những quyết định cạnh tranh trên cùng bất biến.
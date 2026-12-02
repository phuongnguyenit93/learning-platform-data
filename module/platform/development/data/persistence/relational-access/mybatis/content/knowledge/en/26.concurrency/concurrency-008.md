# Cập nhật tăng giảm nguyên tử thay vì đọc rồi ghi lại

Với bộ đếm, tồn kho hoặc hạn mức còn lại, cách đọc một giá trị về Java, cộng/trừ rồi ghi số mới lên có thể làm mất cập nhật khi nhiều giao dịch chạy cùng lúc. Một cách thường phù hợp hơn là để cơ sở dữ liệu thực hiện phép toán trực tiếp trong statement: `SET value = value + delta` hoặc `SET value = value - quantity`.

Nếu phép toán có điều kiện nghiệp vụ như không được âm hoặc không vượt sức chứa, hãy đưa điều kiện đó vào cùng câu `UPDATE`. Trong MyBatis, SQL và số hàng bị tác động là hai phần của hợp đồng: code không được bỏ qua kết quả 0 hàng rồi tiếp tục báo thành công.

## 1. Race của cách đọc rồi ghi lại

Giả sử bộ đếm đang là 100. Hai giao dịch cùng tăng một:

```java
long current = mapper.findCount(id);
long next = current + 1;
mapper.setCount(id, next);
```

Dòng thời gian:

| Bước | Giao dịch A | Giao dịch B |
|---|---|---|
| 1 | Đọc 100 | |
| 2 | | Đọc 100 |
| 3 | Tính 101 | Tính 101 |
| 4 | Ghi 101, commit | |
| 5 | | Ghi 101, commit |

Kết quả là 101, trong khi hai lần tăng thành công đáng lẽ phải tạo 102.

Hai giao dịch có session riêng vẫn có thể gặp lỗi này. `@Transactional` giữ nhóm thao tác của từng giao dịch, nhưng không mặc định chạy lại phép cộng trong Java khi một giao dịch khác đã thay đổi dữ liệu.

Khóa ghi có thể làm B chờ A, nhưng B vẫn đang chuẩn bị ghi số 101 đã tính từ trước.

## 2. Đưa phép toán vào UPDATE

Thay vì truyền giá trị mới, truyền lượng thay đổi:

```sql
UPDATE article_counter
SET view_count = view_count + #{delta}
WHERE article_id = #{articleId};
```

Với cơ sở dữ liệu có cơ chế cập nhật giao dịch phù hợp, hai statement tăng một trên cùng hàng được điều phối ở tầng cơ sở dữ liệu. Statement sau áp dụng phép cộng vào trạng thái hàng mà cơ chế ghi cho phép, thay vì ghi đè một số cũ đã được tính ở ứng dụng.

```text
Giá trị ban đầu: 100
A áp dụng +1:    101
B áp dụng +1:    102
```

Đây là cập nhật nguyên tử ở phạm vi statement/hàng dữ liệu liên quan. Nó không tự tạo tính nguyên tử cho mọi thao tác khác nằm trước hoặc sau statement đó.

## 3. Nguyên tử và điều kiện nghiệp vụ phải cùng được thiết kế

Phép trừ trực tiếp:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE sku_id = #{skuId};
```

có thể tránh ghi đè số cũ, nhưng vẫn làm tồn âm nếu nhiều yêu cầu lấy quá tổng khả dụng.

Cần thêm điều kiện vào cùng statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE sku_id = #{skuId}
  AND available_quantity >= #{quantity};
```

Hai phần có vai trò khác nhau:

- Biểu thức ở `SET` dùng trạng thái hàng để thực hiện phép trừ.
- Điều kiện ở `WHERE` chỉ cho phép phép trừ khi đủ lượng.

Nếu lượng ban đầu là 10 và hai giao dịch cùng lấy 6, một kết quả mong muốn là một lần thành công, lần còn lại không thỏa điều kiện; lượng cuối là 4. Tùy hệ quản trị và mức cô lập, cạnh tranh còn có thể được biểu đạt bằng lỗi giao dịch cần xử lý, không chỉ 0 hàng.

## 4. Schema với miền dữ liệu rõ ràng

Ví dụ tồn kho có sức chứa:

```sql
CREATE TABLE inventory (
    sku_id BIGINT PRIMARY KEY,
    capacity BIGINT NOT NULL,
    available_quantity BIGINT NOT NULL,
    CHECK (capacity >= 0),
    CHECK (available_quantity >= 0),
    CHECK (available_quantity <= capacity)
);
```

Các cột không null giúp phép toán không bất ngờ trả null. Các ràng buộc bảo vệ miền dữ liệu trước nhiều nguồn ghi.

Tuy nhiên, ràng buộc không thay thế toàn bộ thuật toán. Nếu dùng cách đọc 10 rồi cả hai ghi lại 4, số 4 vẫn nằm trong miền hợp lệ, trong khi các bản ghi giữ hàng có thể đã phản ánh tổng lượng sai.

Cần đồng thời bảo vệ phép thay đổi và mối quan hệ nghiệp vụ giữa những dữ liệu liên quan.

## 5. Mapper MyBatis cho giữ và trả hàng

Interface:

```java
package example.inventory;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int reserve(@Param("skuId") long skuId,
                @Param("quantity") long quantity);

    int release(@Param("skuId") long skuId,
                @Param("quantity") long quantity);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.inventory.InventoryMapper">
    <update id="reserve">
        UPDATE inventory
        SET available_quantity = available_quantity - #{quantity}
        WHERE sku_id = #{skuId}
          AND available_quantity &gt;= #{quantity}
    </update>

    <update id="release">
        UPDATE inventory
        SET available_quantity = available_quantity + #{quantity}
        WHERE sku_id = #{skuId}
          AND available_quantity &lt;= capacity - #{quantity}
    </update>
</mapper>
```

Điều kiện `available_quantity <= capacity - quantity` giữ kết quả tăng không vượt capacity trong miền dữ liệu không âm của ví dụ. Nó cũng tránh kiểm tra bằng một phép cộng có thể vượt miền trước khi điều kiện được xét.

Giá trị `quantity` phải dương trước khi tới mapper. Nếu cho phép số âm, một statement “giữ hàng” có thể trở thành tăng tồn, còn ý nghĩa điều kiện cũng bị thay đổi.

`#{...}` tạo tham số JDBC. Không ghép lượng thay đổi vào SQL bằng `${...}`.

### 5.1. Tách tăng và giảm giúp ý định rõ

Có thể xây một statement nhận `delta` dương/âm, nhưng phải kiểm tra đầy đủ cả cận dưới, cận trên và trường hợp biên số học. Hai phương thức `reserve` và `release` thường làm validation và quyền thao tác dễ hiểu hơn.

Không để một endpoint tùy ý nhận `delta` rồi coi mọi thay đổi số học là một nghiệp vụ hợp lệ. Ai được giữ/trả hàng, trả cho yêu cầu nào và được thực hiện mấy lần vẫn cần được thiết kế.

## 6. Kiểm tra số hàng trong service

```java
package example.inventory;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final InventoryMapper inventoryMapper;

    public InventoryService(InventoryMapper inventoryMapper) {
        this.inventoryMapper = inventoryMapper;
    }

    @Transactional
    public void reserve(long skuId, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }

        int affectedRows = inventoryMapper.reserve(skuId, quantity);
        if (affectedRows == 0) {
            throw new IllegalStateException("SKU không tồn tại hoặc không đủ hàng");
        }
        if (affectedRows != 1) {
            throw new IllegalStateException("Không cập nhật đúng một SKU");
        }
    }
}
```

Ví dụ dùng executor thông thường như `SIMPLE` để số hàng được kiểm tra ngay. Nó minh họa thao tác một hàng, chưa phải toàn bộ quy trình giữ hàng có mã yêu cầu và lịch sử.

Kết quả 1 nghĩa là statement đã áp dụng trong giao dịch hiện hành, chưa có nghĩa mọi giao dịch bên ngoài đã commit. Kết quả 0 có thể do không tìm thấy SKU hoặc không đủ lượng; không được coi là một lần giữ hàng thành công.

Validation lượng dương cũng tránh thao tác delta bằng 0, vốn dễ làm ý nghĩa số hàng “khớp” và số hàng “thực sự thay đổi” phụ thuộc driver/hệ quản trị trong những truy vấn khác.

## 7. Không dùng phép chặn về 0 để che thiếu hàng

Ví dụ dễ gây sai:

```sql
UPDATE inventory
SET available_quantity = GREATEST(0, available_quantity - #{quantity})
WHERE sku_id = #{skuId};
```

Nếu chỉ còn 4 mà yêu cầu lấy 6, statement vẫn có thể tác động một hàng và đặt tồn về 0. Nếu ứng dụng diễn giải số hàng 1 là “đã giữ đủ 6”, nghiệp vụ đã cấp vượt lượng thực sự trừ.

Nếu nghiệp vụ cho phép cấp một phần, phải trả rõ lượng thực cấp và phối hợp các bản ghi tương ứng. Nếu yêu cầu là cấp đủ hoặc thất bại, dùng điều kiện đủ lượng trong `WHERE` thay vì tự làm mất thông tin bằng cách ép cận.

## 8. Khi cần ghi thêm bản ghi nghiệp vụ

Giữ hàng thường cần cả:

1. Trừ lượng khả dụng.
2. Chèn một bản ghi giữ hàng có mã yêu cầu duy nhất.

Hai bước nên cùng một giao dịch nếu chúng phải cùng thành công:

```text
UPDATE có điều kiện thành công
        |
        v
INSERT bản ghi giữ hàng
        |
        +-- Thành công -> commit cả hai
        |
        +-- Thất bại  -> rollback phép trừ
```

Một statement trừ nguyên tử không tự bảo vệ sự tồn tại của bản ghi giữ hàng ở bảng khác. `@Transactional` hoặc quản lý giao dịch tương ứng vẫn cần để ghép đơn vị công việc.

Khi trả hàng, chỉ giới hạn `available <= capacity` vẫn chưa chứng minh một yêu cầu cụ thể chưa bị trả hai lần. Nếu các yêu cầu khác đang giữ hàng, một lần trả lặp có thể vẫn chưa vượt capacity nhưng trạng thái đã sai.

Cần kiểm tra/chuyển trạng thái bản ghi giữ hàng theo cơ chế có điều kiện và lấy lượng từ dữ liệu được quản lý, rồi cập nhật tồn trong cùng giao dịch. Không chỉ tin lượng và mã yêu cầu do caller gửi lên.

## 9. Lấy giá trị mới sau phép tăng/giảm

Nếu chỉ cần biết thao tác có thành công, số hàng thường đủ. Nếu cần trả chính giá trị mới của lần cập nhật, phải chọn cách lấy phù hợp.

### 9.1. UPDATE rồi SELECT trong cùng giao dịch

Có thể cập nhật rồi đọc lại theo cùng hàng trong một giao dịch đúng phạm vi. Tuy nhiên, nếu để hai thao tác ở hai giao dịch khác nhau, một giao dịch khác có thể cập nhật xen giữa và giá trị SELECT không còn là giá trị ngay sau chính phép thay đổi của request.

Không suy ra `newValue = oldValue + delta` từ một bản đọc cũ ở Java rồi dùng nó như kết quả của cập nhật đồng thời. Statement có thể đã cộng vào một giá trị mới hơn bản đọc đó.

### 9.2. DML trả dữ liệu trong PostgreSQL

PostgreSQL hỗ trợ `RETURNING`. Với phiên bản MyBatis có hỗ trợ thuộc tính `affectData`, có thể ánh xạ statement thay đổi dữ liệu nhưng trả kết quả bằng dạng phù hợp:

```xml
<select id="incrementAndGet"
        resultType="java.lang.Long"
        affectData="true"
        flushCache="true"
        useCache="false">
    UPDATE article_counter
    SET view_count = view_count + #{delta}
    WHERE article_id = #{articleId}
    RETURNING view_count
</select>
```

Interface nên cho phép kết quả không có hàng nếu hợp đồng truy vấn có tình huống đó:

```java
Long incrementAndGet(@Param("articleId") long articleId,
                     @Param("delta") long delta);
```

Đây là DML có trả dữ liệu, không phải một truy vấn chỉ đọc. `affectData` giúp mô tả đúng tác động dữ liệu cho hạ tầng hỗ trợ; `flushCache` và `useCache` cũng cần phù hợp. Không đặt thao tác này trong giao dịch read-only rồi mặc định mọi cơ sở dữ liệu sẽ cho chạy.

Cú pháp và mapping này cần được kiểm thử với PostgreSQL/MyBatis đang dùng. Không sao chép `RETURNING` sang hệ quản trị khác nếu cú pháp hoặc cách trả kết quả của nó khác.

## 10. Tạo nếu chưa có và tăng nếu đã có

Một bộ đếm có thể chưa tồn tại. Cách kiểm tra tồn tại rồi chèn/tăng cũng có race nếu hai giao dịch cùng thấy chưa có hàng.

Trong PostgreSQL, có thể dùng upsert với khóa duy nhất:

```sql
CREATE TABLE daily_counter (
    counter_key VARCHAR(100) PRIMARY KEY,
    counter_value BIGINT NOT NULL
);
```

```sql
INSERT INTO daily_counter(counter_key, counter_value)
VALUES (#{counterKey}, #{delta})
ON CONFLICT (counter_key)
DO UPDATE
SET counter_value = daily_counter.counter_value + EXCLUDED.counter_value;
```

Khóa duy nhất làm cơ sở để xử lý cạnh tranh lúc tạo hàng. Phép cộng ở nhánh update vẫn nằm trong SQL.

Đây là cú pháp PostgreSQL và chưa có mọi điều kiện cận của một bộ đếm nghiệp vụ cụ thể. Validation delta, giới hạn số và cách xử lý lỗi vẫn cần được bổ sung theo yêu cầu.

Một upsert nguyên tử cũng không làm yêu cầu lặp trở thành idempotent: gửi cùng delta hai lần vẫn có thể cộng hai lần.

## 11. Phép cộng nguyên tử không tự chống xử lý lặp

Giả sử request tăng 5 đã commit, nhưng response bị mất. Client retry cùng request. Nếu server chỉ thực hiện:

```sql
SET counter_value = counter_value + 5
```

lần thứ hai sẽ tăng thêm 5. Không có lost update, nhưng vẫn sai nếu nghiệp vụ muốn mỗi yêu cầu chỉ tác động một lần.

Để chống lặp cần một hợp đồng riêng, chẳng hạn mã thao tác duy nhất và dữ liệu nhận diện kết quả. Việc ghi mã thao tác và cập nhật số lượng phải được phối hợp trong cùng ranh giới phù hợp.

Không chỉ kiểm tra “mã chưa tồn tại” ở Java rồi thực hiện, vì hai request cùng mã có thể vượt qua kiểm tra trước. Cần ràng buộc duy nhất/cơ chế ghi có điều kiện và xử lý cạnh tranh đúng.

Nếu dùng lỗi unique để nhận diện trùng, chú ý trạng thái giao dịch của hệ quản trị sau lỗi. Bắt lỗi rồi tiếp tục mọi SQL trong một giao dịch đã bị hủy không phải cách xử lý chung đáng tin cậy.

## 12. Chọn kiểu số và xử lý biên

Với số đếm chính xác, chọn kiểu nguyên hoặc kiểu số chính xác phù hợp miền nghiệp vụ. Không dùng số dấu phẩy động nếu yêu cầu cộng/trừ chính xác từng đơn vị.

Những điểm cần xác định:

- Giá trị đầu vào có được âm, bằng 0 hoặc vượt giới hạn không?
- Cột có null không và null có ý nghĩa gì?
- Kết quả có thể tràn kiểu không?
- Có cận trên nghiệp vụ ngoài cận kỹ thuật của kiểu số không?
- Mọi đường ghi có giữ các cận đó không?

Trong ví dụ sức chứa, capacity và quantity không âm/dương theo hợp đồng, còn điều kiện ghi bảo vệ cận kết quả. Với một biểu thức khác, không tự giả định phép kiểm tra `value + delta <= max` không thể tràn trong lúc tính điều kiện.

Nếu cơ sở dữ liệu báo tràn số hoặc vi phạm constraint, xử lý như một thao tác thất bại cần rollback phù hợp, không thay bằng một số đã bị cắt/cast mà không có quy tắc nghiệp vụ.

## 13. Phạm vi nguyên tử không vượt ra mọi hàng và mọi hệ thống

Hai statement tăng/giảm trên hai hàng không tự thành một phép chuyển nguyên tử nếu không có giao dịch chung. Nếu thao tác nhiều SKU, cần ranh giới commit/rollback và thứ tự khóa phù hợp.

Một điều kiện đủ hàng ở từng SKU cũng không tự bảo vệ một giới hạn tổng trên nhiều hàng, chẳng hạn tổng tài nguyên được cấp cho cả nhóm không được vượt một mức. Bất biến nhiều hàng cần cơ chế tương ứng như một hàng điều phối, khóa hoặc thiết kế kiểm tra khác.

Tương tự, một cập nhật database không tự rollback một API bên ngoài đã được gọi. Cần phối hợp quy trình nghiệp vụ và tác động ngoài cơ sở dữ liệu riêng.

## 14. Hiệu năng và hàng nóng

Phép cập nhật nguyên tử thường giảm một lượt SELECT và tránh việc truyền giá trị trung gian về Java. Tuy nhiên, mọi giao dịch cùng cập nhật một hàng vẫn cạnh tranh trên hàng đó.

Một bộ đếm cực nóng có thể bị giới hạn bởi:

- Thời gian giữ khóa.
- Số giao dịch đồng thời chờ cùng hàng.
- Ghi log giao dịch và tốc độ commit.
- Các thao tác bổ sung trong cùng transaction.

Giữ giao dịch ngắn, cập nhật theo khóa có chỉ mục và tránh chờ hệ thống ngoài trong khi đang giữ khóa. Nếu cần gom nhiều delta hoặc chia nhỏ bộ đếm, phải đánh giá lại yêu cầu độ mới, tổng hợp và idempotency.

Không chia tồn kho thành các bộ đếm độc lập chỉ để tăng thông lượng nếu điều đó làm mất giới hạn tổng mà nghiệp vụ cần bảo vệ.

## 15. Cache, version và batch

### 15.1. Cache không thay điều kiện trong UPDATE

Một lần đọc tồn từ cache có thể hữu ích để hiển thị, nhưng quyết định cấp lượng vẫn cần dựa trên statement có điều kiện. Giá trị hiển thị cũ có thể khiến request bị từ chối; nó không được dùng để bỏ qua điều kiện bảo vệ.

Các mapper/instance khác vẫn cần chiến lược vô hiệu hóa nếu chúng cache kết quả liên quan. Cập nhật đúng không có nghĩa mọi màn hình lập tức đọc được số mới.

### 15.2. Khi nào thêm version?

Phép cộng/trừ trực tiếp phù hợp khi ý định là áp một delta vào giá trị hiện hành. Khóa lạc quan theo version phù hợp khi thao tác phải được từ chối nếu bất kỳ thay đổi liên quan nào đã xảy ra từ một bản đọc trước.

Có thể kết hợp khi nghiệp vụ cần cả hai điều kiện, nhưng không tự thêm version làm yêu cầu bắt buộc cho mọi bộ đếm. Trước hết xác định ý nghĩa command.

### 15.3. BATCH thay đổi cách kiểm tra kết quả

Với executor `BATCH`, lời gọi update có thể chỉ thêm vào batch. Số trả về ngay không phải số hàng cuối cùng như ở executor thông thường.

Nếu điều kiện nghiệp vụ cần biết từng lần giảm có thành công không, phải xử lý kết quả flush theo khả năng driver hoặc chọn cách thực thi cho phép kiểm tra đáng tin cậy. Một phần tử batch không ném lỗi không mặc định chứng minh nó tác động đúng một hàng.

## 16. Kiểm thử bằng nhiều giao dịch

Với bộ đếm:

1. Chuẩn bị giá trị ban đầu 0.
2. Chạy nhiều task, mỗi task tăng một lượng đã biết trong giao dịch riêng.
3. Đợi các task và commit/rollback kết thúc.
4. Đọc lại bằng ngữ cảnh độc lập.
5. So sánh giá trị cuối với tổng delta của các thao tác thực sự commit.

Với tồn kho ban đầu 20 và nhiều yêu cầu lấy 3, kiểm tra:

- Không có lượng âm.
- Số lần thành công và lượng cuối khớp nhau.
- Tổng lượng giữ được ghi nhận không vượt khả dụng.
- Yêu cầu thất bại không để lại bản ghi giữ hàng hoặc thay đổi tồn nửa chừng.

Dùng cơ chế phối hợp trong test để các task cùng có cơ hội cạnh tranh; không chỉ dựa vào chạy tuần tự hoặc một `sleep` ngẫu nhiên. Mỗi task dùng session/giao dịch riêng, không chia sẻ session thuần để tạo một lỗi hạ tầng khác.

Nếu dùng Spring Test, fixture ở giao dịch luồng chính có thể chưa được worker nhìn thấy. Chuẩn bị/commit dữ liệu thử và gọi service qua proxy phù hợp trong từng worker.

## 17. Các trường hợp biên cần xác nhận

| Tình huống | Kỳ vọng |
|---|---|
| Hai giao dịch cùng tăng | Không mất delta của thao tác đã commit |
| Hai giao dịch cùng lấy quá tổng khả dụng | Không cấp vượt lượng theo hợp đồng |
| quantity bằng 0 hoặc âm | Bị từ chối ở tầng đầu vào phù hợp |
| SKU không tồn tại | Không báo cập nhật thành công |
| Trả hàng vượt capacity | Điều kiện không cho áp dụng toàn bộ phép tăng |
| Bước SQL sau cập nhật lỗi | Phép tăng/giảm được rollback trong cùng nghiệp vụ |
| Request lặp | Kết quả theo chính sách idempotency, không mặc định từ atomic update |
| Cận kiểu số | Không tràn hoặc cắt dữ liệu ngoài quy tắc |
| Upsert cạnh tranh | Một hàng khóa duy nhất và tổng delta đúng |
| Batch | Số hàng từng thao tác được xác minh đúng thời điểm |
| Giá trị trả sau update | Phản ánh hợp đồng lấy kết quả, không tính từ snapshot cũ |

Khi gặp lỗi đồng thời như deadlock hoặc serialization, retry cần có giới hạn và ngữ cảnh giao dịch mới hợp lệ. Không retry một phép tăng không idempotent sau kết quả commit chưa rõ mà không có cách nhận diện thao tác cũ.

## 18. Nguyên tắc áp dụng

Truyền ý định tăng/giảm vào SQL thay vì một giá trị mới được tính từ bản đọc có thể đã cũ. Đặt giới hạn nghiệp vụ trong cùng statement, kiểm tra số hàng và dùng giao dịch cho những bản ghi cần cùng thành công.

Sau đó xử lý riêng idempotency, kết quả trả về, kiểu số và tải cạnh tranh. Khi các phần này rõ ràng, MyBatis có thể thực hiện các thay đổi số lượng bằng SQL ngắn gọn nhưng vẫn giữ được ý nghĩa nghiệp vụ dưới nhiều giao dịch đồng thời.
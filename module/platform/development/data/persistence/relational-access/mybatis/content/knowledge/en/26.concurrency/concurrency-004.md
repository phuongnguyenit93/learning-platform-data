# Dùng ràng buộc duy nhất để bảo vệ dữ liệu

Ràng buộc `UNIQUE` giúp cơ sở dữ liệu bảo vệ một quy tắc như “mỗi tenant chỉ có một sản phẩm với cùng mã”. Quy tắc được kiểm tra khi ghi dữ liệu, nên vẫn có hiệu lực khi nhiều request, nhiều phiên MyBatis hoặc nhiều tiến trình cùng thao tác.

Trong ứng dụng dùng MyBatis, truy vấn kiểm tra trước khi insert có thể giúp đưa ra phản hồi sớm, nhưng không thay thế ràng buộc duy nhất. SQL và schema phải cùng thể hiện bất biến dữ liệu; mã Java tiếp nhận kết quả cạnh tranh và chuyển thành hành vi nghiệp vụ phù hợp.

## 1. Race của luồng kiểm tra rồi ghi

Một triển khai thường gặp:

```java
if (productMapper.countByCode(tenantId, code) == 0) {
    productMapper.insert(tenantId, code, name);
}
```

Hai giao dịch có thể xen kẽ như sau:

```text
A: kiểm tra mã P-100 --> chưa có
B: kiểm tra mã P-100 --> chưa có
A: insert mã P-100
B: insert mã P-100
```

Nếu schema không có ràng buộc phù hợp, cả hai lần ghi có thể tạo dữ liệu trùng. Việc phương thức có `@Transactional` không tự biến hai câu lệnh “đọc rồi ghi” thành một thao tác kiểm tra duy nhất trên toàn hệ thống.

Khóa `synchronized` ở một đối tượng Java cũng không bảo vệ trước một tiến trình ứng dụng khác hoặc một công cụ SQL ghi trực tiếp. Cơ sở dữ liệu là nơi các đường ghi cùng gặp nhau và có thể áp dụng ràng buộc một cách nhất quán.

## 2. Chọn đúng khóa duy nhất theo nghiệp vụ

Trước khi thêm constraint, cần xác định chính xác “trùng” nghĩa là gì:

| Yêu cầu | Khóa duy nhất có thể phù hợp |
|---|---|
| Mã sản phẩm duy nhất toàn hệ thống | `code` |
| Mã sản phẩm duy nhất trong mỗi tenant | `(tenant_id, code)` |
| Một người dùng chỉ có một lần tham gia sự kiện | `(event_id, user_id)` |
| Một nguồn chỉ được nhập một bản ghi ngoài với cùng ID | `(source_system, external_id)` |
| Một request key chỉ dùng một lần trong phạm vi khách hàng | `(client_id, request_key)` |

Thêm sai phạm vi có thể chặn dữ liệu hợp lệ hoặc vẫn cho phép trùng theo cách nghiệp vụ không chấp nhận. Ví dụ `UNIQUE(code)` quá chặt nếu hai tenant được phép dùng cùng mã.

Một khóa chính kỹ thuật tự tăng không thay thế khóa nghiệp vụ. Hai hàng có ID 101 và 102 vẫn có thể cùng mang mã sản phẩm `P-100` nếu chỉ có constraint trên ID.

## 3. Ví dụ schema có UNIQUE tổng hợp

Ví dụ theo cú pháp PostgreSQL:

```sql
CREATE TABLE product (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    code VARCHAR(64) NOT NULL,
    name VARCHAR(255) NOT NULL,
    CONSTRAINT uq_product_tenant_code UNIQUE (tenant_id, code)
);
```

Ràng buộc cho phép:

```text
tenant 10, code P-100 --> một hàng
tenant 20, code P-100 --> một hàng khác, vẫn hợp lệ
```

Nhưng không cho phép hai hàng cùng `(tenant_id=10, code='P-100')`.

Đặt tên constraint rõ ràng giúp đọc schema, migration và chẩn đoán lỗi. Tuy nhiên, thông tin constraint được driver truyền ra có thể khác nhau; không rải việc phân tích chuỗi thông báo lỗi vào mọi service.

Ví dụ dùng `NOT NULL` để làm rõ khóa nghiệp vụ bắt buộc. Cách `UNIQUE` xử lý null khác nhau giữa các hệ quản trị và cấu hình; không dựa vào giả định chung rằng mọi cột nullable đều được bảo vệ theo cùng một cách.

## 4. Cơ sở dữ liệu phân xử các lần ghi cạnh tranh

Khi có constraint, hai giao dịch cùng cố tạo một khóa nghiệp vụ không thể cùng commit hai hàng vi phạm quy tắc đó.

```text
A và B cùng muốn tạo (tenant 10, P-100)
    |
    +-- cơ sở dữ liệu kiểm tra khóa duy nhất
    |
    +-- một kết quả ghi được chấp nhận theo diễn biến giao dịch
    |
    +-- lần ghi xung đột được xử lý bằng lỗi hoặc cơ chế conflict đã chọn
```

Giao dịch đến sau có thể phải chờ giao dịch đang giữ khóa hoặc trạng thái liên quan. Nếu giao dịch trước rollback, kết quả cạnh tranh có thể khác trường hợp nó commit. Không nên thiết kế kiểm thử dựa trên giả định lỗi luôn xuất hiện tức thì ở đúng một mili giây cụ thể.

Điểm bảo đảm cần quan tâm là trạng thái dữ liệu đã được chấp nhận không vi phạm constraint, chứ không phải request nào luôn thắng.

## 5. Mapper insert và lỗi trùng khóa

```java
package example.catalog.mapper;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    int insert(@Param("tenantId") long tenantId,
               @Param("code") String code,
               @Param("name") String name);

    long countByCode(@Param("tenantId") long tenantId,
                      @Param("code") String code);
}
```

```xml
<mapper namespace="example.catalog.mapper.ProductMapper">

    <insert id="insert">
        INSERT INTO product (tenant_id, code, name)
        VALUES (#{tenantId}, #{code}, #{name})
    </insert>

    <select id="countByCode" resultType="long">
        SELECT COUNT(*)
        FROM product
        WHERE tenant_id = #{tenantId}
          AND code = #{code}
    </select>

</mapper>
```

Các tham số được bind bằng `#{...}`. Với Executor thông thường, insert thành công trả số hàng tác động; khi constraint bị vi phạm, cơ sở dữ liệu báo lỗi thay vì MyBatis tự trả về 0 như một kết quả kiểm tra trùng.

Trong MyBatis-Spring, lỗi JDBC đi qua cơ chế dịch exception và có thể được phân loại thành `DuplicateKeyException` hoặc nhóm `DataIntegrityViolationException` rộng hơn tùy driver và chiến lược dịch.

## 6. Chuyển xung đột thành lỗi nghiệp vụ

Giả sử statement insert của ví dụ chỉ có xung đột mã sản phẩm theo phạm vi nghiệp vụ cần phân loại:

```java
public class ProductCodeAlreadyExistsException extends RuntimeException {
    public ProductCodeAlreadyExistsException(long tenantId,
                                              String code,
                                              Throwable cause) {
        super("Mã sản phẩm đã tồn tại trong tenant " + tenantId + ": " + code,
                cause);
    }
}
```

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional
    public void create(long tenantId, String code, String name) {
        try {
            productMapper.insert(tenantId, code, name);
        } catch (DuplicateKeyException ex) {
            throw new ProductCodeAlreadyExistsException(tenantId, code, ex);
        }
    }
}
```

`DuplicateKeyException` thuộc `org.springframework.dao`. Service giả định Mapper và transaction manager dùng đúng nguồn dữ liệu, phương thức được gọi qua proxy giao dịch và dùng cơ chế thực thi ghi thông thường.

Nếu bảng có nhiều constraint duy nhất khác nhau, không tự quy mọi lỗi trùng khóa thành lỗi trùng `code`. Cần xác định ràng buộc thực sự liên quan ở một lớp xử lý persistence có hợp đồng rõ ràng.

Giữ nguyên nhân gốc để chẩn đoán. Lỗi nghiệp vụ là runtime exception trong ví dụ, nên khi truyền ra ranh giới giao dịch nó vẫn phù hợp với quy tắc rollback mặc định của Spring.

### 6.1. Kiểm tra trước vẫn có thể dùng, nhưng chỉ là hỗ trợ

Có thể kiểm tra mã đã tồn tại để đưa thông báo sớm hoặc phục vụ giao diện. Tuy nhiên, sau kiểm tra vẫn phải thực hiện insert dưới sự bảo vệ của `UNIQUE` và xử lý cạnh tranh còn lại.

Không viết logic “đã kiểm tra rồi nên lỗi duplicate không thể xảy ra”. Khoảng thời gian giữa SELECT và INSERT luôn cần được xem xét khi có nhiều giao dịch.

## 7. Khi muốn xung đột trở thành một nhánh kết quả

Một số nghiệp vụ không coi “đã có khóa” là lỗi của thao tác. PostgreSQL có thể dùng `ON CONFLICT` với quy tắc rõ ràng:

```xml
<insert id="insertIfAbsent">
    INSERT INTO product (tenant_id, code, name)
    VALUES (#{tenantId}, #{code}, #{name})
    ON CONFLICT (tenant_id, code) DO NOTHING
</insert>
```

Với đường thực thi thông thường, số hàng tác động có thể cho biết một hàng đã được thêm hay thao tác bị bỏ qua do xung đột:

```java
int affected = productMapper.insertIfAbsent(tenantId, code, name);
if (affected == 0) {
    // Khóa đã tồn tại theo cơ chế conflict của statement này.
}
```

Mapper cần khai báo thêm phương thức với tham số tương ứng. Cú pháp và quy ước số hàng tác động của những hệ quản trị khác phải được kiểm chứng riêng.

`DO NOTHING` không có nghĩa dữ liệu đang tồn tại giống dữ liệu mới. Nếu tên hoặc thuộc tính khác nhau, nghiệp vụ phải quyết định đó là một lần lặp hợp lệ hay một xung đột cần báo.

Tương tự, upsert với `DO UPDATE` là quyết định sửa hàng cũ, không chỉ là cách bỏ lỗi. Cập nhật vô điều kiện có thể ghi đè dữ liệu của request thắng trước đó.

## 8. Lưu ý về giao dịch sau lỗi ràng buộc

Sau khi một statement vi phạm constraint, khả năng tiếp tục giao dịch phụ thuộc hệ quản trị và cách giao dịch được điều phối. Một số môi trường khiến giao dịch không còn tiếp tục bình thường cho đến khi rollback.

Không bắt lỗi duplicate rồi tùy tiện chạy nhiều statement tiếp theo trong cùng giao dịch với giả định mọi trạng thái đều còn hợp lệ.

Nếu muốn nhánh “đã có” là luồng bình thường, một statement conflict được thiết kế đúng có thể dễ điều phối hơn việc ném lỗi rồi cố tiếp tục trên giao dịch vừa thất bại. Nếu cần đọc lại sau lỗi, hãy xác định ranh giới rollback và giao dịch đọc phù hợp.

### 8.1. Batch và constraint trì hoãn làm đổi thời điểm báo lỗi

Với `ExecutorType.BATCH`, lỗi có thể xuất hiện khi flush hoặc commit thay vì ngay tại từng lời gọi Mapper. Không dùng giá trị trả về tức thời như số hàng thực sự của một insert đã được cơ sở dữ liệu xác nhận.

Nếu schema cho phép trì hoãn kiểm tra một constraint, lỗi cũng có thể đến ở thời điểm hoàn tất giao dịch. Một khối `try/catch` chỉ bao câu gọi Mapper bên trong service chưa chắc bao được lỗi xảy ra khi proxy Spring commit sau lúc phương thức trả về.

Ví dụ xử lý lỗi ở phần trước phù hợp với đường insert và constraint kiểm tra thông thường đã nêu. Khi đổi Executor hoặc đặc tính constraint, cần kiểm chứng lại vị trí tiếp nhận lỗi.

## 9. Chuẩn hóa, collation và ý nghĩa của “bằng nhau”

Constraint so sánh theo quy tắc của kiểu dữ liệu, collation và biểu thức được cơ sở dữ liệu áp dụng. Nghiệp vụ cần xác định các trường hợp như:

- `P-100` và `p-100` có được xem là một mã không?
- Khoảng trắng đầu/cuối có ý nghĩa không?
- Một trường hợp ký tự Unicode khác biểu diễn có được coi là tương đương không?

Nếu mã Java chuẩn hóa một cách nhưng cơ sở dữ liệu cho phép những đường ghi khác không tuân theo, constraint trên cột gốc có thể không bảo vệ đúng khái niệm duy nhất của nghiệp vụ.

Có thể cần lưu giá trị chuẩn, dùng collation phù hợp hoặc dùng index/biểu thức theo khả năng của hệ quản trị. Quy tắc phải nhất quán giữa mọi nơi ghi và cơ chế so sánh của constraint.

Không chỉ đổi mọi chuỗi thành chữ thường ở service rồi coi đó là giải pháp chung cho tất cả dữ liệu. Việc chuẩn hóa cần dựa trên hợp đồng cụ thể của mã, ngôn ngữ và miền nghiệp vụ.

## 10. Soft delete cần một thiết kế riêng

Nếu chỉ yêu cầu mã duy nhất trong các bản ghi chưa xóa mềm, `UNIQUE(tenant_id, code)` trên toàn bộ bảng có thể quá chặt vì hàng đã xóa vẫn giữ khóa.

Với PostgreSQL, một thiết kế thay thế có thể dùng unique index có điều kiện:

```sql
CREATE UNIQUE INDEX uq_active_product_tenant_code
ON product (tenant_id, code)
WHERE deleted_at IS NULL;
```

Ví dụ giả định bảng có cột `deleted_at` và đây là phương án thay thế cho chính sách unique toàn bộ hàng, không phải yêu cầu thêm vào mà vẫn giữ nguyên một constraint chặt hơn trái mục tiêu.

Không tùy tiện dùng `UNIQUE(tenant_id, code, deleted_at)` rồi khẳng định đã giới hạn được một hàng đang hoạt động với `deleted_at=NULL`. Quy tắc null của unique và khả năng index có điều kiện phụ thuộc hệ quản trị.

Cũng cần định nghĩa hành vi khôi phục hàng đã xóa: nếu một hàng mới đã dùng lại mã, việc khôi phục có thể gặp xung đột và cần chính sách nghiệp vụ rõ ràng.

## 11. UNIQUE hỗ trợ idempotency nhưng chưa đủ toàn bộ hợp đồng

Một khóa duy nhất trên `(client_id, request_key)` có thể ngăn hai request đồng thời tạo hai bản ghi cho cùng một khóa lặp.

Nhưng ứng dụng còn cần biết:

- Cùng request key có cùng nội dung đầu vào không?
- Request trước đang xử lý, đã thành công hay đã thất bại?
- Kết quả nào được trả lại cho lần gọi lặp?
- Các tác động bên ngoài có được thực hiện lặp an toàn không?

Nếu cùng key nhưng nội dung khác, việc âm thầm trả thành công có thể che một lỗi sử dụng API. Nếu gửi sự kiện trước khi insert được commit, constraint trên bảng không tự hoàn tác sự kiện đã gửi.

Hãy xem unique key là một công cụ bảo vệ danh tính của thao tác, rồi thiết kế trạng thái hoàn tất và tác động liên quan theo yêu cầu. Nó không tự tạo ra bảo đảm xử lý đúng một lần trên nhiều hệ thống.

## 12. Thêm constraint vào bảng đã có dữ liệu

Trước migration, có thể tìm nhóm trùng:

```sql
SELECT tenant_id, code, COUNT(*) AS duplicate_count
FROM product
GROUP BY tenant_id, code
HAVING COUNT(*) > 1;
```

Nếu nghiệp vụ dùng quy tắc chuẩn hóa khác, phép kiểm tra cần dùng đúng quy tắc đó. Kiểm tra thêm dữ liệu null hoặc không hợp lệ trước khi áp dụng yêu cầu `NOT NULL`.

Không tự xóa ngẫu nhiên các hàng trùng chỉ để DDL chạy được. Cần quyết định hợp nhất, lưu lịch sử hoặc xử lý quan hệ tham chiếu theo nghiệp vụ.

Trong lúc tạo ràng buộc trên bảng đang có ghi, cần một kế hoạch migration phù hợp với khả năng của cơ sở dữ liệu. Kiểm tra dữ liệu ở thời điểm trước không bảo đảm không có hàng trùng mới xuất hiện trước lúc constraint có hiệu lực.

## 13. Kiểm chứng bằng hai giao dịch thật

Một phép thử đồng thời có ý nghĩa cần hai phiên hoặc giao dịch độc lập cùng cố ghi một khóa nghiệp vụ:

1. Chuẩn bị tenant và đảm bảo khóa thử chưa tồn tại.
2. Đưa hai tác vụ tới một điểm bắt đầu gần nhau trước khi insert.
3. Mỗi tác vụ gọi đường service/Mapper thật và hoàn tất giao dịch riêng.
4. Thu thập kết quả thành công, xung đột và các lỗi khác.
5. Đọc lại sau khi cả hai giao dịch kết thúc và xác nhận chỉ có một hàng hợp lệ cho khóa đó.

Không đặt điểm chờ bắt buộc cả hai phải vượt qua insert rồi mới cho commit: một insert có thể đang chờ giao dịch còn lại, khiến phép thử tự tạo tình huống kẹt không phản ánh mục tiêu.

Các trường hợp cần kiểm tra thêm:

| Trường hợp | Kết quả theo hợp đồng ví dụ |
|---|---|
| Cùng tenant, cùng code | Không có hai hàng vi phạm unique sau hoàn tất |
| Khác tenant, cùng code | Được phép theo unique tổng hợp |
| Một giao dịch rollback | Kết quả cạnh tranh phù hợp với trạng thái cuối, không giả định luôn lỗi ngay |
| Khác cách viết hoa/thường hoặc khoảng trắng | Đúng với quy tắc so sánh đã thiết kế |
| Handler lỗi duplicate | Giữ nguyên nhân và chuyển đúng loại lỗi nghiệp vụ |

Mock Mapper ném sẵn `DuplicateKeyException` chỉ kiểm tra logic xử lý lỗi ở Java. Nó không chứng minh schema thật có constraint hoặc cơ sở dữ liệu thực sự phân xử đúng hai lần ghi cạnh tranh.

## 14. Phạm vi bảo vệ của ràng buộc

`UNIQUE` bảo vệ sự duy nhất theo khóa và quy tắc so sánh đã khai báo. Nó không tự ngăn số dư âm, lost update, thứ tự trạng thái sai hoặc mọi xung đột giữa nhiều bảng.

Nếu dữ liệu bị chia qua nhiều cơ sở dữ liệu độc lập, một constraint cục bộ không tự bảo đảm duy nhất trên toàn bộ các nguồn. Cần thiết kế phạm vi định danh và cơ chế phối hợp tương ứng.

Trong phạm vi một cơ sở dữ liệu, đặt bất biến duy nhất vào schema, bind SQL rõ ràng và xử lý xung đột ở đúng ranh giới giao dịch. Cách kết hợp đó giúp MyBatis chủ động thực thi SQL mà vẫn có một điểm bảo vệ dữ liệu chung cho các đường ghi đồng thời.

# Những trường hợp phù hợp và giới hạn cần cân nhắc

## 1. Mục tiêu của bài học

Trong chương **Định hướng** của module **MYBATIS**, câu hỏi cần trả lời không chỉ là “MyBatis làm được gì?”, mà còn là “Khi nào quyền chủ động viết SQL mang lại lợi ích đủ lớn để bù cho công sức quản lý SQL?”.

MyBatis hỗ trợ ánh xạ tham số Java vào câu SQL và ánh xạ kết quả truy vấn trở lại đối tượng. Lập trình viên chủ động thiết kế câu lệnh, còn MyBatis cung cấp các cơ chế như Mapper, SqlSession, resultMap, SQL động và TypeHandler để tổ chức việc truy cập dữ liệu. Khi đi vào vận hành, nhóm phát triển vẫn cần quyết định ranh giới giao dịch, cách dùng cache, chế độ batch, cách tích hợp Spring Boot, kiểm thử và tối ưu truy vấn.

Sau bài này, bạn có thể:

- Nhận diện loại bài toán mà MyBatis phát huy lợi thế.
- Phân biệt quyền kiểm soát SQL với khả năng tự động hóa quản lý đối tượng.
- Ước lượng chi phí bảo trì, kiểm thử và vận hành trước khi lựa chọn.
- Giải thích vì sao một dự án có thể phù hợp với MyBatis ở một số phần nhưng cần cách tiếp cận khác ở những phần còn lại.

## 2. Bản chất của lựa chọn: lấy SQL làm trung tâm

Giả sử ứng dụng cần một danh sách đơn hàng gồm mã đơn, tên khách hàng, tổng tiền và trạng thái gần nhất. Dữ liệu nằm ở nhiều bảng, nhưng màn hình chỉ cần một mô hình kết quả phẳng.

Với MyBatis, bạn có thể viết SQL cho đúng nhu cầu đó, chọn đúng các cột và ánh xạ trực tiếp vào DTO. Bạn không bắt buộc dựng toàn bộ đồ thị đối tượng tương ứng với các bảng để lấy dữ liệu cho màn hình.

Luồng tư duy thường là:

```text
Nhu cầu dữ liệu của nghiệp vụ
    -> Thiết kế SQL và tham số
    -> Xác định cấu trúc kết quả
    -> Ánh xạ sang đối tượng Java
    -> Kiểm thử tính đúng và hiệu năng
```

Lựa chọn này hợp lý khi SQL là thành phần quan trọng cần được đọc, rà soát và tối ưu trực tiếp. Nó đi kèm một cam kết: nhóm phải sở hữu và bảo trì SQL như mã nguồn sản phẩm.

MyBatis thường được gọi là SQL mapper. Nó không cung cấp cơ chế theo dõi mọi thay đổi trên đối tượng rồi tự động chuyển các thay đổi đó thành lệnh cập nhật như mô hình persistence context và dirty checking thường gặp khi làm việc với JPA. Sau khi sửa một thuộc tính của đối tượng Java đã đọc ra, bạn vẫn phải gọi câu lệnh cập nhật phù hợp nếu muốn thay đổi dữ liệu trong cơ sở dữ liệu.

## 3. Những trường hợp MyBatis thường phù hợp

### 3.1. Hệ thống có truy vấn đọc phức tạp

Các màn hình tra cứu, bảng điều khiển nội bộ, báo cáo vận hành hoặc chức năng đối soát thường cần:

- JOIN nhiều bảng với điều kiện cụ thể.
- Tổng hợp, phân nhóm và tính toán trên tập dữ liệu.
- CTE hoặc hàm cửa sổ khi hệ quản trị hỗ trợ.
- Chỉ lấy một tập con cột thay vì toàn bộ bản ghi.
- Thay đổi hình dạng kết quả theo nhu cầu sử dụng.

Ở đây, việc nhìn thấy toàn bộ câu SQL giúp lập trình viên và người phụ trách cơ sở dữ liệu cùng thảo luận trên một biểu diễn thống nhất. DTO có thể được thiết kế theo kết quả truy vấn, thay vì bị buộc theo cấu trúc từng bảng.

Tuy nhiên, MyBatis không biến một báo cáo quét hàng trăm triệu dòng thành một truy vấn rẻ. Có thể bạn vẫn cần tiền tổng hợp, phân vùng, kho dữ liệu hoặc xử lý bất đồng bộ. Quyền viết SQL giúp triển khai phương án tối ưu; nó không thay thế thiết kế dữ liệu.

### 3.2. Cơ sở dữ liệu có sẵn và khó thay đổi

Một hệ thống cũ có thể có tên cột không nhất quán, khóa ghép, nhiều mã trạng thái, view hoặc thủ tục lưu trữ. Thiết kế bảng có thể phản ánh lịch sử tích hợp hơn là mô hình đối tượng lý tưởng.

MyBatis phù hợp khi nhóm muốn mô hình Java dễ hiểu nhưng vẫn cần làm việc với cấu trúc dữ liệu đó:

- `resultMap` mô tả ánh xạ tường minh giữa cột và thuộc tính.
- SQL có thể đặt bí danh cột để làm rõ ý nghĩa kết quả.
- `TypeHandler` có thể chuyển đổi một số kiểu hoặc quy ước dữ liệu đặc thù.
- Việc gọi thủ tục lưu trữ có thể được cấu hình khi cần, với hành vi còn phụ thuộc cơ sở dữ liệu và JDBC driver.

Đây là khả năng thích nghi, không phải khả năng tự sửa một thiết kế dữ liệu bất hợp lý. Nếu quan hệ giữa các bảng thiếu ràng buộc hoặc dữ liệu đầu vào không nhất quán, ứng dụng vẫn phải xử lý các vấn đề đó.

### 3.3. Cần kiểm soát chính xác câu lệnh và số lần truy cập

Một API có thể yêu cầu chỉ một câu SELECT trả về vài cột, hoặc một lệnh UPDATE phải có điều kiện phiên bản để tránh ghi đè thay đổi của người khác.

Với MyBatis, câu SQL nằm trong phạm vi quản lý trực tiếp của nhóm. Điều đó thuận lợi khi cần rà soát:

- Những cột nào được đọc và cập nhật.
- Điều kiện lọc có đủ để giới hạn dữ liệu hay không.
- Có cần khóa bản ghi hoặc kiểm tra phiên bản không.
- Một luồng nghiệp vụ thực hiện bao nhiêu câu lệnh.
- Truy vấn có tận dụng được chỉ mục phù hợp không.

Dù vậy, ánh xạ dùng truy vấn lồng hoặc gọi Mapper trong vòng lặp vẫn có thể gây N+1. “Tự viết SQL” chỉ làm hành vi dễ quan sát hơn khi tổ chức tốt; nó không tự ngăn số lượng truy vấn tăng quá mức.

### 3.4. Đội ngũ có năng lực SQL và quy trình review tương ứng

MyBatis thường phát huy tốt khi nhóm có thể đọc execution plan, hiểu chỉ mục, biết phân biệt thao tác trên từng dòng với thao tác theo tập và kiểm thử trên hệ quản trị mục tiêu.

Nếu nhóm đã có SQL quan trọng được tối ưu, MyBatis có thể giúp đưa các câu lệnh đó vào ứng dụng Java với ánh xạ và ranh giới truy cập dữ liệu rõ ràng.

Ngược lại, nếu mọi câu SQL đều phải chờ một người duy nhất xử lý, việc chọn MyBatis có thể làm nút thắt đó lớn hơn. Năng lực vận hành và phân phối kiến thức trong nhóm là một phần của quyết định kỹ thuật.

### 3.5. Ứng dụng có nhiều điều kiện tìm kiếm tùy chọn

Màn hình tìm kiếm có thể lọc theo trạng thái, khoảng thời gian, người phụ trách hoặc danh sách đơn vị. SQL động của MyBatis giúp thêm bớt các phần câu lệnh có điều kiện.

Lợi ích xuất hiện khi các điều kiện được tổ chức rõ ràng và dùng tham số đúng cách. Nếu một Mapper chứa quá nhiều nhánh nghiệp vụ không liên quan, câu lệnh vẫn khó kiểm thử và khó tối ưu. SQL động cần có giới hạn về độ phức tạp, giống mọi loại mã có nhiều nhánh.

### 3.6. Cần xử lý ghi theo lô có kiểm soát

Nhập dữ liệu hoặc cập nhật nhiều bản ghi có thể hưởng lợi từ chế độ batch và từ SQL được thiết kế theo tập. MyBatis cho phép triển khai các cách đó, nhưng ứng dụng phải quản lý kích thước lô, thời điểm flush và giao dịch.

Cần phân biệt ba việc:

- Gọi nhiều câu lệnh rồi gom xử lý bằng JDBC batch.
- Viết một câu SQL thao tác trên nhiều dòng.
- Chia công việc thành nhiều giao dịch nhỏ.

Ba cách có ảnh hưởng khác nhau đến bộ nhớ, thời gian giữ khóa, khả năng phục hồi và tính nguyên tử. Chọn MyBatis không quyết định thay những yếu tố này.

## 4. Ví dụ: API thống kê đơn hàng

Giả sử một dịch vụ cần thống kê doanh thu theo khách hàng trong một khoảng thời gian. Kết quả gồm mã khách hàng, số đơn và tổng tiền. Đây là trường hợp tự nhiên để viết SQL tổng hợp rồi ánh xạ sang DTO.

Đối tượng kết quả Java:

```java
package example.orders;

import java.math.BigDecimal;

public class CustomerRevenue {
    private Long customerId;
    private Long orderCount;
    private BigDecimal revenue;

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public Long getOrderCount() {
        return orderCount;
    }

    public void setOrderCount(Long orderCount) {
        this.orderCount = orderCount;
    }

    public BigDecimal getRevenue() {
        return revenue;
    }

    public void setRevenue(BigDecimal revenue) {
        this.revenue = revenue;
    }
}
```

Mapper interface:

```java
package example.orders;

import java.time.LocalDateTime;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderReportMapper {
    List<CustomerRevenue> findRevenue(
        @Param("from") LocalDateTime from,
        @Param("to") LocalDateTime to,
        @Param("status") String status
    );
}
```

Mapper XML tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.OrderReportMapper">
    <resultMap id="customerRevenueMap"
               type="example.orders.CustomerRevenue">
        <id property="customerId" column="customer_id" />
        <result property="orderCount" column="order_count" />
        <result property="revenue" column="revenue" />
    </resultMap>

    <select id="findRevenue" resultMap="customerRevenueMap">
        SELECT customer_id,
               COUNT(*) AS order_count,
               SUM(total_amount) AS revenue
        FROM purchase_order
        WHERE created_at &gt;= #{from}
          AND created_at &lt; #{to}
        <if test="status != null and status != ''">
          AND status = #{status}
        </if>
        GROUP BY customer_id
        ORDER BY customer_id
    </select>
</mapper>
```

Ví dụ minh họa cấu trúc ánh xạ, chưa phải một ứng dụng chạy độc lập. Để thực thi, cần có bảng `purchase_order`, cấu hình nguồn dữ liệu, đăng ký Mapper và các phụ thuộc MyBatis/JDBC tương thích. Cách ánh xạ thời gian phải phù hợp với kiểu cột và quy ước múi giờ của ứng dụng.

Một số giả định cần làm rõ trước khi dùng trong sản phẩm:

- `from` và `to` bắt buộc có giá trị, đồng thời `from` phải nhỏ hơn `to`.
- Khoảng thời gian dùng biên đầu bao gồm và biên cuối loại trừ để thuận tiện khi ghép các khoảng liên tiếp.
- `total_amount` không rỗng và các giá trị được cộng có cùng đơn vị tiền tệ; nếu có nhiều loại tiền phải lọc hoặc nhóm thêm theo tiền tệ.
- Khoảng thời gian và số khách hàng phải được giới hạn phù hợp; trả về `List` có thể tốn nhiều bộ nhớ nếu kết quả rất lớn.

Điểm phù hợp với MyBatis là câu SQL diễn đạt trực tiếp nhu cầu đọc. Nhóm nhìn rõ phép tổng hợp và có thể đo execution plan trên dữ liệu thực tế.

Điểm phải tự chịu trách nhiệm là tính đúng của khoảng thời gian, quy tắc tính doanh thu, chỉ mục, giới hạn kết quả và các nhánh điều kiện. MyBatis không biết một đơn bị hủy có được tính vào doanh thu hay không.

## 5. Những giới hạn cần cân nhắc

### 5.1. Khối lượng SQL và ánh xạ có thể tăng nhanh

Với nhiều bảng và chức năng CRUD đơn giản, nhóm có thể phải lặp lại các lệnh INSERT, SELECT, UPDATE và DELETE khá giống nhau. Khi thêm hoặc đổi một cột, cần kiểm tra các câu SQL và ánh xạ liên quan.

Công cụ sinh mã hoặc thư viện bổ trợ có thể giảm công việc này, nhưng đó là quyết định bổ sung. Không nên mặc định MyBatis lõi tự cung cấp toàn bộ chức năng của các công cụ mở rộng.

Chi phí bảo trì còn bao gồm quy ước đặt tên, tổ chức Mapper, kiểm soát SQL trùng lặp và rà soát tương thích khi thay đổi schema.

### 5.2. Quản lý quan hệ đối tượng không tự động hoàn toàn

MyBatis hỗ trợ ánh xạ quan hệ qua `association`, `collection`, kết quả JOIN hoặc các truy vấn lồng. Tuy nhiên, nhóm phải chọn chiến lược tải dữ liệu và viết SQL phù hợp.

Ví dụ, trả về danh sách khách hàng rồi truy vấn đơn hàng cho từng khách có thể tạo một câu truy vấn ban đầu cộng thêm một câu cho mỗi khách. Dùng JOIN có thể giảm số lần truy cập nhưng lại làm số dòng trả về tăng do lặp dữ liệu phía cha.

Nếu nghiệp vụ thường xuyên thao tác trên đồ thị đối tượng lớn, kỳ vọng tự động theo dõi thay đổi, cascade và đồng bộ nhiều quan hệ, nên đánh giá một giải pháp ORM phù hợp. ORM cũng cần kiểm soát truy vấn và chiến lược tải dữ liệu; đây là sự khác nhau về mô hình làm việc, không phải bảo đảm rằng một công cụ luôn đơn giản hơn.

### 5.3. Tính di động giữa các cơ sở dữ liệu phụ thuộc SQL

Các câu SQL cơ bản có thể tương đối dễ chuyển. Những phần như phân trang, upsert, sinh khóa, kiểu JSON, khóa dòng và hàm xử lý thời gian có thể khác nhau giữa các hệ quản trị.

MyBatis có cơ chế hỗ trợ lựa chọn câu lệnh theo cơ sở dữ liệu, nhưng việc đó không tự chuyển đổi mọi cú pháp hoặc ngữ nghĩa. Nhóm vẫn cần duy trì và kiểm thử các biến thể SQL.

Nếu yêu cầu sản phẩm là hỗ trợ đồng thời nhiều hệ quản trị, hãy đưa chi phí này vào ước lượng ngay từ đầu. Việc có thể viết SQL riêng cho từng hệ là khả năng hỗ trợ, không phải tính di động miễn phí.

### 5.4. SQL có lỗi thường chỉ lộ rõ khi đường thực thi được chạy

Java có thể biên dịch thành công trong khi tên cột trong SQL bị sai. Một nhánh SQL động chỉ xuất hiện khi có đủ điều kiện đầu vào có thể chưa từng được chạy trong kiểm thử đơn giản.

Do đó, kiểm thử chỉ mock Mapper không đủ để chứng minh SQL đúng. Cần có kiểm thử tích hợp chạy các truy vấn quan trọng trên hệ quản trị mục tiêu, với schema và dữ liệu đại diện.

Cơ sở dữ liệu giả lập hoặc chạy trong bộ nhớ có thể hữu ích cho một số mục đích, nhưng không bảo đảm tái hiện đầy đủ cú pháp, kiểu dữ liệu, khóa và execution plan của môi trường triển khai.

### 5.5. An toàn tham số cần được bảo vệ bằng thiết kế

Trong MyBatis, `#{value}` được dùng để liên kết giá trị tham số qua cơ chế prepared statement. `${value}` thay nội dung trực tiếp vào câu SQL và không nên nhận dữ liệu tùy ý từ người dùng.

Ví dụ, tên cột sắp xếp là một phần cấu trúc SQL, không phải giá trị có thể bind theo cách thông thường. Hãy ánh xạ lựa chọn của người dùng sang một tập tên cột cho phép, hoặc dùng các nhánh SQL chứa sẵn tên cột cố định.

Tương tự, dùng tham số không tự giải quyết yêu cầu phân quyền dữ liệu. Nếu mỗi truy vấn phải giới hạn theo `tenant_id`, điều kiện đó cần xuất hiện trong thiết kế và được kiểm thử. Một SQL hợp lệ vẫn có thể trả về dữ liệu mà người gọi không được phép xem.

### 5.6. Giao dịch và cạnh tranh cập nhật vẫn là trách nhiệm của ứng dụng

MyBatis có thể tham gia quản lý giao dịch qua SqlSession hoặc qua tích hợp với Spring. Ranh giới giao dịch vẫn phải được đặt theo nghiệp vụ.

Trong ứng dụng Spring Boot dùng MyBatis-Spring, các Mapper cần tham gia cùng nguồn dữ liệu và cơ chế giao dịch đã cấu hình. Không nên tự mở thêm một SqlSession độc lập giữa luồng nghiệp vụ rồi giả định mọi thao tác đều thuộc cùng giao dịch.

Các yêu cầu như cập nhật nguyên tử, kiểm tra phiên bản, xử lý deadlock hoặc thử lại có điều kiện đều cần thiết kế riêng. Ví dụ, nếu dùng optimistic locking bằng cột `version`, nhóm cần đưa điều kiện phiên bản vào UPDATE và kiểm tra số dòng bị ảnh hưởng. MyBatis lõi không tự suy ra quy tắc đó từ một thuộc tính Java tên là `version`.

### 5.7. Cache không thay thế chiến lược nhất quán dữ liệu

MyBatis có local cache gắn với SqlSession và có thể cấu hình cache cấp hai. Những cơ chế này có phạm vi, điều kiện sử dụng và quy tắc làm mới riêng.

Không nên mặc định cache tự biết mọi thay đổi từ dịch vụ khác, job bên ngoài hoặc câu SQL chạy qua con đường khác. Đặc biệt, nhiều Mapper cùng đọc hoặc ghi một bảng có thể cần xem xét kỹ phạm vi cache và cơ chế vô hiệu hóa.

Trước khi bật cache, hãy xác định dữ liệu được phép cũ trong bao lâu, ai có thể cập nhật nó và cách quan sát vấn đề nhất quán. Ở phần định hướng, nguyên tắc quan trọng là chọn cache theo yêu cầu nghiệp vụ, không theo cảm giác rằng có cache thì mọi truy vấn sẽ tốt hơn.

### 5.8. Quyền kiểm soát SQL không bảo đảm hiệu năng

Một truy vấn thiếu chỉ mục, JOIN sai điều kiện, trả về quá nhiều cột hoặc phân trang sâu vẫn có thể chậm khi viết bằng MyBatis.

Tương tự, batch không tự bảo đảm rằng mọi lỗi xuất hiện ngay ở lần gọi Mapper gây ra lỗi; lỗi có thể xuất hiện khi flush hoặc commit. Cách lấy số dòng ảnh hưởng và xử lý khóa sinh tự động cũng cần được kiểm tra theo JDBC driver và cấu hình thực tế.

Hiệu năng phải được đánh giá bằng dữ liệu: số câu SQL, lượng dữ liệu đọc, độ trễ, thời gian giữ kết nối, execution plan và hành vi khi có nhiều yêu cầu đồng thời.

## 6. So sánh theo tiêu chí lựa chọn

| Tiêu chí | MyBatis | JPA với một ORM như Hibernate | JDBC trực tiếp hoặc JdbcTemplate |
| --- | --- | --- | --- |
| Điểm khởi đầu thường gặp | SQL và cấu trúc kết quả | Mô hình thực thể và vòng đời đối tượng | SQL và thao tác JDBC |
| Chủ động SQL | Trực tiếp trong Mapper | Có thể dùng truy vấn và native SQL; nhiều câu lệnh do ORM tạo | Trực tiếp |
| Ánh xạ kết quả | Có cơ chế resultMap và TypeHandler | Ánh xạ thực thể; có các cách truy vấn DTO | Tự xử lý hoặc dùng RowMapper/cơ chế bổ trợ |
| Theo dõi thay đổi đối tượng | Không có dirty checking theo mô hình persistence context | Có trong các điều kiện vòng đời và giao dịch tương ứng | Không có |
| Công việc CRUD đơn giản | Thường cần viết hoặc sinh câu lệnh | Có nhiều khả năng tự động hóa theo thực thể | Thường cần viết câu lệnh và mã xử lý liên quan |
| SQL đặc thù hệ quản trị | Dễ thể hiện trực tiếp; nhóm bảo trì khác biệt | Có thể dùng tính năng riêng hoặc native SQL | Dễ thể hiện trực tiếp; nhóm bảo trì khác biệt |
| Trọng tâm kiểm thử | SQL, mapping, nhánh động, giao dịch | Mapping thực thể, truy vấn sinh ra, tải quan hệ, giao dịch | SQL, mapping thủ công, xử lý JDBC, giao dịch |

Bảng thể hiện khuynh hướng sử dụng, không phải ranh giới tuyệt đối. Ví dụ, JPA vẫn có thể phục vụ truy vấn báo cáo bằng native SQL; JdbcTemplate vẫn có thể được tổ chức thành một tầng truy cập dữ liệu rõ ràng. Lựa chọn nên xuất phát từ phần công việc chiếm nhiều thời gian và rủi ro nhất của ứng dụng.

## 7. Khi nào nên cân nhắc phương án khác?

### 7.1. CRUD chiếm ưu thế và mô hình thực thể tương đối ổn định

Nếu phần lớn chức năng chỉ lưu, tìm và cập nhật thực thể với quan hệ quen thuộc, mức tự động hóa của một ORM có thể giảm đáng kể lượng SQL và ánh xạ cần duy trì.

Hãy đánh giá dựa trên số lượng thao tác thực tế. Một vài báo cáo phức tạp chưa nhất thiết khiến toàn bộ hệ thống phải chuyển sang MyBatis.

### 7.2. Lớp truy cập dữ liệu rất nhỏ

Một công cụ nội bộ chỉ có vài câu SQL đơn giản có thể được phục vụ tốt bằng JDBC hoặc JdbcTemplate. Thêm MyBatis có thể chưa tạo đủ lợi ích để bù cho cấu hình và các quy ước mới.

Ngược lại, khi số lượng ánh xạ và câu lệnh tăng, lợi ích tổ chức bằng Mapper có thể trở nên rõ ràng. Quy mô mã cần bảo trì quan trọng hơn số lượng người dùng của công cụ.

### 7.3. Cần luồng xử lý reactive xuyên suốt

MyBatis thông thường làm việc trên JDBC, vốn có mô hình I/O blocking. Đưa lời gọi Mapper vào một pipeline reactive không tự biến truy cập cơ sở dữ liệu thành non-blocking.

Nếu non-blocking là yêu cầu kiến trúc bắt buộc, hãy đánh giá giải pháp truy cập dữ liệu phù hợp với yêu cầu đó. Nếu chấp nhận JDBC blocking, cần thiết kế tài nguyên thực thi và giới hạn đồng thời tương ứng.

### 7.4. Chưa có khả năng kiểm thử SQL trên môi trường phù hợp

Nếu nhóm không có dữ liệu đại diện, không quan sát được câu SQL và không kiểm thử được các nhánh động, việc chọn một công cụ lấy SQL làm trung tâm sẽ đi kèm rủi ro khó kiểm soát.

Đây có thể là lý do để đầu tư quy trình trước, thu hẹp phạm vi áp dụng hoặc chọn công cụ khác phù hợp hơn với năng lực hiện tại. Không có thư viện nào thay thế hoàn toàn việc kiểm thử truy cập dữ liệu.

## 8. Ba tình huống ra quyết định

### Tình huống A: Cổng tra cứu giao dịch trên cơ sở dữ liệu có sẵn

Đặc điểm: nhiều bộ lọc, bảng do nhiều hệ thống cùng sử dụng, kết quả trả về DTO và yêu cầu tối ưu truy vấn cụ thể.

**Đánh giá:** MyBatis là ứng viên phù hợp. Nhóm cần chuẩn hóa tham số, giới hạn khoảng tra cứu, kiểm soát phân quyền dữ liệu và kiểm thử execution plan với dữ liệu đủ lớn. Nếu hệ thống khác cập nhật cùng bảng, cần đặc biệt thận trọng khi thiết kế cache.

### Tình huống B: Ứng dụng quản lý danh mục mới, nhiều thao tác CRUD giống nhau

Đặc điểm: mô hình dữ liệu đơn giản, ít truy vấn đặc thù và thời gian phát triển ban đầu là yếu tố quan trọng.

**Đánh giá:** Cần so sánh chi phí viết Mapper với mức tự động hóa của ORM hoặc giải pháp truy cập dữ liệu khác. MyBatis vẫn dùng được, nhưng quyền kiểm soát SQL có thể chưa phải lợi ích quyết định.

### Tình huống C: Nhập nhiều bản ghi và cập nhật trạng thái liên quan

Đặc điểm: khối lượng ghi lớn, có ràng buộc dữ liệu và yêu cầu phục hồi khi lỗi giữa chừng.

**Đánh giá:** MyBatis hỗ trợ triển khai SQL và batch, nhưng quyết định chính nằm ở đơn vị giao dịch, tính idempotent, kích thước lô và chiến lược xử lý lỗi. Nếu chia lô đồng nghĩa chia giao dịch, cần chấp nhận rõ khả năng một phần công việc đã commit trước khi phần sau thất bại.

## 9. Kết hợp nhiều cách truy cập dữ liệu

Một ứng dụng có thể dùng ORM cho phần quản lý thực thể và MyBatis cho một số truy vấn đọc đặc thù. Cách kết hợp này có thể hữu ích khi ranh giới trách nhiệm rõ ràng.

Trước khi áp dụng, cần trả lời:

1. Hai cơ chế có tham gia đúng cùng giao dịch khi nghiệp vụ yêu cầu không?
2. Nếu ORM đang giữ thay đổi chưa flush, truy vấn MyBatis có nhìn thấy dữ liệu đúng thời điểm không?
3. Nếu MyBatis cập nhật dữ liệu, các đối tượng hoặc cache do ORM quản lý có bị cũ không?
4. Nhóm có thể theo dõi tổng số câu SQL và truy nguyên đường ghi dữ liệu không?

Dùng hai công cụ làm tăng số trạng thái cần hiểu. Chỉ nên kết hợp khi lợi ích từ từng phần đủ rõ và nhóm có kiểm thử cho các điểm giao nhau, đặc biệt khi cả hai cùng ghi một bảng.

## 10. Cách đánh giá trước khi chốt công nghệ

Thay vì chỉ làm thử một câu SELECT đơn giản, hãy chọn một lát cắt đại diện cho hệ thống:

1. **Một truy vấn đọc khó:** có JOIN, bộ lọc và phân trang hoặc tổng hợp thực tế.
2. **Một luồng ghi có giao dịch:** gồm ít nhất các thao tác cần thành công hoặc thất bại cùng nhau.
3. **Một thay đổi schema:** thêm hoặc đổi một cột để quan sát số vị trí phải cập nhật.
4. **Một tình huống lỗi:** dữ liệu vi phạm ràng buộc, cập nhật cạnh tranh hoặc lô ghi bị lỗi.

Đánh giá các kết quả sau:

| Câu hỏi | Bằng chứng nên thu thập |
| --- | --- |
| Có dễ hiểu và review không? | SQL, Mapper và mô hình kết quả có thể được người khác giải thích đúng |
| Có đáp ứng hiệu năng không? | Số câu SQL, độ trễ và execution plan trên tập dữ liệu đại diện |
| Thay đổi có tốn kém không? | Số ánh xạ, truy vấn và kiểm thử phải cập nhật khi schema đổi |
| Giao dịch có đúng không? | Kiểm thử rollback và hành vi cập nhật cạnh tranh |
| Có vận hành được không? | Khả năng quan sát lỗi SQL, thời gian truy vấn và tài nguyên kết nối |
| Nhóm có làm chủ được không? | Nhiều thành viên có thể sửa và kiểm thử cùng một loại Mapper |

Không cần một thang điểm chung cho mọi dự án. Hãy xác định tiêu chí bắt buộc trước, rồi so sánh công cụ theo tiêu chí đó. Một giải pháp nhanh hơn một ít nhưng không đáp ứng yêu cầu giao dịch hoặc quá khó bảo trì có thể không phải lựa chọn phù hợp.

## 11. Những ngộ nhận nên tránh

**“MyBatis luôn nhanh hơn ORM.”** Hiệu năng phụ thuộc SQL thực thi, số lần truy cập, dữ liệu và cấu hình. Công cụ chỉ ảnh hưởng đến cách tạo và tổ chức những thao tác đó.

**“Dùng MyBatis thì không cần hiểu JDBC.”** Kết nối, prepared statement, transaction, batch và driver vẫn ảnh hưởng trực tiếp đến hành vi ứng dụng.

**“Tự viết SQL thì không gặp N+1.”** Truy vấn lồng, tải quan hệ và vòng lặp gọi Mapper vẫn có thể tạo nhiều lần truy cập không cần thiết.

**“Spring Boot xử lý tự động mọi vấn đề giao dịch.”** Tích hợp giúp cấu hình và phối hợp tài nguyên, còn ranh giới nghiệp vụ, cấu hình nguồn dữ liệu và điều kiện rollback vẫn cần được thiết kế đúng.

**“Bật cache là bước tối ưu mặc định.”** Cache chỉ phù hợp khi phạm vi và yêu cầu nhất quán dữ liệu đã được hiểu rõ.

**“SQL động giải quyết mọi biến thể truy vấn.”** Nhiều nhánh có thể làm câu lệnh khó đọc, khó kiểm thử và có execution plan khác nhau. Đôi khi tách thành một số truy vấn có mục đích rõ ràng sẽ dễ bảo trì hơn.

## 12. Tự kiểm tra khả năng lựa chọn

1. Một API chỉ cần năm cột từ sáu bảng, trong khi mô hình thực thể có rất nhiều quan hệ. Vì sao MyBatis có thể phù hợp?
2. Nếu nhóm muốn sửa đối tượng Java rồi hệ thống tự phát hiện các thuộc tính thay đổi để ghi xuống cơ sở dữ liệu, cần cân nhắc điều gì trước khi chọn MyBatis?
3. Vì sao một câu SQL chạy đúng trên cơ sở dữ liệu kiểm thử trong bộ nhớ chưa đủ để bảo đảm chạy đúng trên môi trường triển khai?
4. Khi một job bên ngoài cập nhật bảng được Mapper đọc, câu hỏi nào cần đặt ra trước khi bật cache cấp hai?
5. Tại sao xử lý batch cần được đánh giá cùng kích thước giao dịch và cách phục hồi khi lỗi?

**Gợi ý trả lời:**

1. Có thể thiết kế SQL đúng nhu cầu và ánh xạ trực tiếp sang DTO, đồng thời kiểm soát tập cột và số lần truy cập. Vẫn phải kiểm tra số dòng và execution plan.
2. MyBatis không có dirty checking theo mô hình persistence context; ứng dụng cần gọi lệnh ghi tường minh hoặc chọn giải pháp quản lý vòng đời đối tượng phù hợp.
3. Cú pháp, kiểu dữ liệu, cách khóa và bộ tối ưu có thể khác. Cần kiểm thử tích hợp với hệ quản trị mục tiêu cho các hành vi quan trọng.
4. Ai vô hiệu hóa dữ liệu cũ, mức độ cũ nào được chấp nhận và các đường cập nhật có nằm trong phạm vi quản lý của cache không?
5. Batch ảnh hưởng cách gửi và thực thi câu lệnh; giao dịch quyết định tính nguyên tử. Nếu flush hoặc commit thất bại, cần biết dữ liệu nào đã được chấp nhận và cách chạy lại an toàn.

Quyết định chọn MyBatis có cơ sở khi nhóm cần chủ động SQL, có khả năng kiểm thử và tối ưu truy vấn, đồng thời chấp nhận quản lý tường minh các câu lệnh và ánh xạ. Bước tiếp theo là học các cơ chế Mapper, SqlSession và resultMap trong mối liên hệ với những trách nhiệm đó.
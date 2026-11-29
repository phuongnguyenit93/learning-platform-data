# Chính sách loại bỏ, thời hạn và giới hạn dung lượng

Cache cấp hai của MyBatis có thể giảm số lượt truy vấn cơ sở dữ liệu, nhưng cũng giữ dữ liệu trong bộ nhớ và có thể trả kết quả không còn mới. Ba câu hỏi cần được giải quyết riêng là: mục nào bị loại bỏ khi cache đầy, khi nào dữ liệu bị xóa theo thời gian và cache được phép giữ bao nhiêu mục.

Trong MyBatis, ba nhóm cấu hình thường dùng là `eviction`, `flushInterval` và `size` trên phần tử `<cache>`. Hiểu đúng ý nghĩa của chúng giúp chọn cấu hình phù hợp với truy vấn Java thực tế, thay vì xem cache như một vùng bộ nhớ tự tối ưu và tự bảo đảm dữ liệu luôn mới.

## 1. Phân biệt ba cơ chế

| Cơ chế | Câu hỏi chính | Ví dụ |
|---|---|---|
| Loại bỏ theo chính sách | Khi cần nhường chỗ, bỏ mục nào? | LRU bỏ mục ít được dùng gần đây nhất |
| Xóa theo thời gian | Đã đến khoảng thời gian cần làm mới vùng cache chưa? | `flushInterval="60000"` |
| Giới hạn dung lượng theo mục | Cache giữ tối đa bao nhiêu mục theo triển khai đang dùng? | LRU với `size="512"` |

Ngoài ba cơ chế này, mapper còn có thể yêu cầu vô hiệu hóa cache khi thực hiện statement, thường là `insert`, `update` hoặc `delete` có `flushCache=true`.

Một mục có thể biến mất trước khi đến khoảng xóa theo thời gian vì bị loại bỏ do giới hạn số lượng hoặc vì một lệnh ghi đã làm sạch vùng cache. Ngược lại, nếu không có cấu hình thời gian và không có sự kiện vô hiệu hóa, một mục vẫn có thể tồn tại lâu khi chưa bị chính sách loại bỏ tác động.

## 2. Mặc định của cache XML

Khai báo đơn giản:

```xml
<mapper namespace="example.catalog.ProductMapper">
    <cache/>

    <!-- resultMap và statement -->
</mapper>
```

Với triển khai cache mặc định của MyBatis, các điểm quan trọng gồm:

| Thuộc tính | Giá trị hoặc hành vi mặc định |
|---|---|
| `eviction` | `LRU` |
| `size` | 1.024 mục trong cấu hình LRU mặc định |
| `flushInterval` | Không thiết lập chu kỳ xóa theo thời gian |
| `readOnly` | `false`, cơ chế đọc/ghi mặc định dùng tuần tự hóa để tạo bản sao |

`<cache/>` phải được khai báo cho namespace muốn dùng cache cấp hai, hoặc namespace đó tham chiếu một cache bằng `<cache-ref>`. `cacheEnabled=true` ở mức cấu hình cho phép hạ tầng cấp hai hoạt động nhưng không tự tạo cache cho mọi mapper.

Các thuộc tính này không cấu hình cache cục bộ của `SqlSession`. Cache cục bộ có phạm vi và vòng đời khác; đặc biệt, `size` của `<cache>` không đặt giới hạn số kết quả được giữ trong mọi session đang mở.

## 3. Chính sách LRU

LRU là viết tắt của Least Recently Used. Khi cần loại bỏ mục do vượt giới hạn, chính sách ưu tiên bỏ mục ít được truy cập gần đây nhất.

Ví dụ cache giữ tối đa ba mục, thứ tự ghi từ trái sang phải là từ ít dùng gần đây tới mới dùng:

```text
Nạp A, B, C:       [A, B, C]
Đọc lại A:         [B, C, A]
Nạp D:            [C, A, D]  -> B bị loại
```

LRU phù hợp khi tập dữ liệu được quan tâm thường có tính cục bộ: một số sản phẩm, cấu hình hoặc danh mục được đọc lặp lại nhiều hơn các mục khác.

```xml
<cache eviction="LRU"
       size="512"
       readOnly="false"/>
```

LRU không tự hiểu “quan trọng về nghiệp vụ”. Một báo cáo rất lớn nhưng được đọc thường xuyên có thể chiếm nhiều bộ nhớ, trong khi chỉ được tính là một mục như một truy vấn lấy một hàng. LRU cũng không đảm bảo hiệu quả khi chương trình liên tục quét một tập khóa lớn hơn nhiều so với giới hạn cache.

Ví dụ, nếu mỗi lượt tác vụ đọc lần lượt 20.000 sản phẩm khác nhau trong khi vùng chỉ giữ 512 mục, lần quét tiếp theo có thể lại loại bỏ các mục trước khi chúng được dùng lại. Khi đó ứng dụng trả chi phí lưu và loại cache mà nhận được ít cache hit.

## 4. Chính sách FIFO

FIFO là First In First Out. Việc loại bỏ dựa vào thứ tự thêm vào cache; đọc lại một mục không làm nó trở thành mục mới nhất theo cách LRU cập nhật mức độ sử dụng.

Với cùng chuỗi thao tác:

```text
Nạp A, B, C:       [A, B, C]
Đọc lại A:         [A, B, C]
Nạp D:            [B, C, D]  -> A bị loại
```

Cấu hình:

```xml
<cache eviction="FIFO"
       size="512"
       readOnly="false"/>
```

FIFO dễ suy luận khi dữ liệu được truy cập tương đối tuần tự hoặc thời điểm thêm có ý nghĩa đối với cách dùng. Tuy nhiên, một mục được đọc thường xuyên vẫn có thể bị loại chỉ vì nó được thêm từ lâu.

Không nên chọn FIFO chỉ vì tên gọi đơn giản hơn. Hãy so sánh tỷ lệ cache hit và chi phí thực tế dưới chuỗi truy vấn đại diện cho ứng dụng.

## 5. SOFT và WEAK: sự tồn tại phụ thuộc bộ thu gom rác

MyBatis cũng hỗ trợ các chính sách dùng tham chiếu mềm hoặc tham chiếu yếu:

```xml
<cache eviction="SOFT"/>
```

```xml
<cache eviction="WEAK"/>
```

### 5.1. SOFT

Tham chiếu mềm cho phép JVM thu hồi đối tượng theo chính sách bộ nhớ và bộ thu gom rác. Một mục cache có thể biến mất khi hệ thống chịu áp lực bộ nhớ, dù ứng dụng chưa thực hiện lệnh xóa vì nghiệp vụ.

Đặc điểm cần cân nhắc:

- Thời điểm mất mục không dễ dự đoán chỉ từ số lượt gọi mapper.
- Khi áp lực bộ nhớ tăng, cache có thể mất nhiều kết quả và phát sinh thêm truy vấn.
- Không thể coi tham chiếu mềm là một giới hạn heap theo số byte đã được kiểm soát chặt chẽ.

### 5.2. WEAK

Tham chiếu yếu cho phép đối tượng được thu gom khi không còn tham chiếu mạnh phù hợp giữ nó sống. Vì vậy, dữ liệu có thể bị loại tích cực hơn và tỷ lệ hit có thể khó ổn định hơn dưới các chu kỳ GC.

Đây không phải cơ chế “giữ dữ liệu cho đến khi hệ thống gần hết bộ nhớ”. Không nên dùng nó như một TTL hoặc như cam kết về thời gian lưu.

### 5.3. Ý nghĩa của `size` cần xét theo triển khai

Với LRU và FIFO tích hợp, `size` được dùng để điều khiển số mục theo chính sách tương ứng. Với các cache dùng tham chiếu mềm/yếu, thuộc tính kích thước trong triển khai còn liên quan tới số tham chiếu mạnh được giữ để hạn chế việc thu gom quá sớm; không nên suy ra một giới hạn cứng số khóa hoặc số byte chỉ từ cùng tên thuộc tính.

Nếu chọn SOFT, WEAK hoặc một lớp eviction tùy chỉnh, hãy kiểm tra hợp đồng cấu hình của triển khai đang dùng và đo hành vi trong môi trường thực tế. Không dùng một công thức sizing dành cho LRU rồi mặc định nó giữ nguyên ý nghĩa ở mọi loại cache.

| Chính sách | Cơ sở loại bỏ | Điều cần chú ý |
|---|---|---|
| LRU | Mức độ sử dụng gần đây | Hợp lý khi có tập khóa được đọc lặp lại |
| FIFO | Thứ tự thêm | Mục được đọc nhiều vẫn có thể bị loại vì thêm sớm |
| SOFT | Tham chiếu mềm và chính sách JVM | Không dự đoán được thời gian sống chỉ từ cấu hình cache |
| WEAK | Tham chiếu yếu và khả năng GC | Có thể mất mục sớm; không thay TTL |

## 6. `flushInterval`: xóa theo khoảng thời gian

Ví dụ:

```xml
<cache eviction="LRU"
       size="512"
       flushInterval="60000"
       readOnly="false"/>
```

`flushInterval` có đơn vị mili giây. Trong ví dụ, khoảng cấu hình là 60.000 ms, tương đương 60 giây.

Với cơ chế cache theo lịch mặc định của MyBatis, việc kiểm tra khoảng thời gian gắn với thao tác truy cập cache. Không có nghĩa MyBatis tạo một tác vụ nền chạy chính xác vào từng giây để chủ động xóa vùng dù không có ai dùng.

### 6.1. Không phải TTL riêng cho từng mục

Hãy xét một vùng cache với khoảng 60 giây. Nếu mốc kiểm tra hiện hành bắt đầu gần thời điểm `t=0`:

```text
 t=0s        t=50s      t=61s
  |            |          |
  Nạp A        Nạp B      Truy cập cache, phát hiện khoảng đã quá
                          -> vùng cache bị xóa theo cơ chế định kỳ
```

B có thể bị xóa dù mới được thêm khoảng 11 giây. Đây là làm sạch vùng theo khoảng, không phải mỗi mục đều được bảo đảm sống đủ 60 giây kể từ lúc ghi.

Chi tiết mốc thời gian còn phụ thuộc lúc vùng cache được tạo và các lần xóa xảy ra trước đó. Mục tiêu của sơ đồ là phân biệt hai mô hình, không phải dự đoán chính xác từng mili giây của mọi lần chạy.

### 6.2. Không phải vô hiệu hóa ngay khi dữ liệu thay đổi

Nếu một công cụ quản trị cập nhật bảng sau khi kết quả đã được cache, MyBatis không tự biết việc đó chỉ nhờ có `flushInterval`. Trước lần làm sạch tiếp theo, ứng dụng vẫn có thể nhận dữ liệu cũ.

Nếu nghiệp vụ yêu cầu đọc giá, số dư hoặc trạng thái mới ngay sau một thay đổi cụ thể, cần thiết kế đường vô hiệu hóa và giao dịch phù hợp. Việc đặt khoảng nhỏ hơn có thể giảm một phần thời gian giữ dữ liệu cũ trong trường hợp thông thường nhưng không tự tạo tính nhất quán mạnh.

### 6.3. Không có truy cập không có nghĩa dữ liệu đã bị xóa vật lý

Khi không có thao tác cache trong thời gian dài, đối tượng có thể vẫn được giữ cho đến khi cơ chế kiểm tra được kích hoạt ở thao tác tiếp theo. Do đó, không coi `flushInterval` là một cam kết thu hồi bộ nhớ chủ động theo đồng hồ.

Cũng cần phân biệt dữ liệu còn nằm trong bộ nhớ với dữ liệu có được phục vụ ở lần đọc tiếp theo hay không. Việc phát hiện đã quá khoảng có thể khiến lần đọc đó bỏ mục cũ và truy vấn lại.

## 7. `size` là số mục, không phải số hàng hoặc số byte

Đây là nhầm lẫn phổ biến khi giới hạn bộ nhớ cache.

```xml
<cache eviction="LRU" size="1000"/>
```

Với LRU mặc định, cấu hình này giới hạn theo số mục cache. Một mục được xác định bởi một khóa truy vấn, không phải bởi một hàng cơ sở dữ liệu.

Ví dụ:

| Truy vấn | Kết quả | Số mục cache có thể tạo cho một khóa |
|---|---|---|
| `findById(10)` | Một sản phẩm | Một mục |
| `findAll()` | 20.000 sản phẩm | Một mục |
| `findPage(0, 50)` | 50 sản phẩm | Một mục |
| `findPage(50, 50)` | 50 sản phẩm khác | Một mục khác |
| `findByCategory(5)` | Nhiều sản phẩm | Một mục |

Hai truy vấn có thể chứa nhiều hàng trùng nhau nhưng vẫn giữ hai kết quả riêng. MyBatis không tự biến vùng cache thành một kho duy nhất cho mỗi thực thể theo khóa chính để loại bỏ mọi phần dữ liệu trùng lặp.

Khi SQL động tạo ra nhiều điều kiện hoặc tham số có độ phân biệt cao, số khóa cũng tăng. Ví dụ tìm kiếm theo từ khóa tự do hoặc khoảng thời gian tùy ý có thể tạo nhiều mục hiếm khi được đọc lại.

## 8. Ước lượng bộ nhớ thực tế

Một công thức khởi đầu cho vùng LRU là:

```text
Bộ nhớ vùng cache
  ≈ số mục đang giữ × kích thước trung bình của một mục
    + khóa truy vấn
    + cấu trúc quản lý và các lớp bao cache
```

Ví dụ, 400 mục với payload trung bình 20 KiB đã tương đương khoảng 7,8 MiB payload. Đây chưa bao gồm khóa, các đối tượng quản lý, chênh lệch kích thước thực tế và bộ nhớ của những kết quả lớn bất thường.

Nếu một mục `findAll()` chứa vài chục nghìn bean, nó có thể lớn hơn rất nhiều mục `findById`. Vì vậy cần nhìn cả phân bố kích thước, không chỉ lấy trung bình của một mẫu nhỏ.

### 8.1. Chi phí của chế độ đọc/ghi

Với `readOnly=false` mặc định, cache dùng cơ chế tuần tự hóa để tạo bản sao. Bộ nhớ và thời gian xử lý còn chịu ảnh hưởng của:

- Dữ liệu được tuần tự hóa giữ trong cache.
- Các đối tượng được khôi phục để trả cho bên gọi.
- Bean hoặc danh sách còn được giữ trong cache cục bộ của session.
- Các tham chiếu khác ở service, response, tác vụ nền hoặc hàng đợi.

Đối tượng trả về và đồ thị được tuần tự hóa phải đáp ứng yêu cầu `Serializable` của cơ chế mặc định. Không chỉ kiểm tra bean gốc nếu bên trong nó còn các kiểu tự định nghĩa khác.

### 8.2. Nhiều namespace và nhiều session

Giả sử có 30 namespace, mỗi namespace có `<cache size="1000"/>`. Đây có thể là 30 vùng với giới hạn riêng, không phải một giới hạn tổng cộng 1.000 mục cho ứng dụng.

Ngược lại, các namespace dùng `<cache-ref>` tới cùng cache chia sẻ giới hạn của vùng đó. Không nhân `size` thêm một lần cho mỗi namespace tham chiếu.

Ngoài cấp hai, hàng chục giao dịch đang mở vẫn có thể giữ các kết quả lớn trong cache cục bộ. Giảm `size` của cấp hai không giải phóng những đối tượng vẫn còn được các session hoặc code ứng dụng tham chiếu.

### 8.3. Cách giảm chi phí trước khi tăng heap

- Chỉ lấy các cột cần dùng, tránh tải trường văn bản hoặc nhị phân lớn vào mọi truy vấn.
- Giới hạn số hàng và phân trang khi phù hợp với nghiệp vụ.
- Không cache đại trà các truy vấn tìm kiếm có rất ít khả năng dùng lại cùng khóa.
- Tách nhóm truy vấn trả kết quả rất lớn để có thể quyết định chính sách riêng.
- Giữ session và giao dịch có vòng đời hợp lý.
- Đo kích thước dữ liệu và phân bố truy cập trước khi tăng số mục.

Không bật `readOnly=true` chỉ để tránh chi phí tuần tự hóa nếu bên gọi vẫn sửa bean kết quả. Chế độ đó có thể chia sẻ trực tiếp đối tượng và đòi hỏi cách sử dụng bất biến phù hợp.

## 9. Kết hợp với vô hiệu hóa do lệnh ghi

Ví dụ namespace đọc/ghi chung:

```xml
<mapper namespace="example.catalog.ProductMapper">
    <cache eviction="LRU"
           size="512"
           flushInterval="60000"
           readOnly="false"/>

    <select id="findNameById"
            resultType="java.lang.String"
            useCache="true">
        SELECT name
        FROM product
        WHERE id = #{id}
    </select>

    <update id="rename" flushCache="true">
        UPDATE product
        SET name = #{name}
        WHERE id = #{id}
    </update>
</mapper>
```

Sau một lệnh ghi được xử lý và commit đúng, cơ chế vô hiệu hóa có thể làm sạch vùng trước khi đến khoảng 60 giây. `flushInterval` không trì hoãn yêu cầu xóa từ lệnh ghi cho đến hết khoảng cấu hình.

Tương tự, LRU có thể loại một mục do đầy dù mục đó mới được nạp vài giây. Các cơ chế cùng tác động lên vùng; chúng không thay thế nhau.

Nếu mapper khác thay đổi cùng bảng nhưng không dùng chung cache, khoảng thời gian không sửa được thiếu sót về phạm vi vô hiệu hóa. Cần kiểm tra namespace, `cache-ref` nếu dùng, `flushCache` và các đường ghi ngoài MyBatis.

## 10. Thời hạn cache không tạo bảo đảm giao dịch

Cache cấp hai gắn với cơ chế cache giao dịch của MyBatis. Kết quả đọc có thể chờ đến khi được công bố theo vòng đời giao dịch/session; yêu cầu xóa vùng cũng cần được xem trong quan hệ với commit và rollback.

Trong môi trường đồng thời, thời điểm câu SQL chạy, thời điểm giao dịch ghi commit và thời điểm mục cache được công bố có thể khác nhau. Một kết quả được đọc từ trước không tự trở thành dữ liệu mới chỉ vì nó được đưa vào cache sau đó.

Vì vậy, không suy ra rằng `flushInterval=60000` bảo đảm mọi kết quả trên mọi session luôn mới hơn 60 giây. Còn phải xét:

- Thời gian và mức cô lập của giao dịch cơ sở dữ liệu.
- Cache cục bộ của session đang hoạt động.
- Những giao dịch đọc/ghi chồng lấn.
- Các nguồn ghi không được cơ chế cache nhận biết.
- Việc triển khai một hay nhiều instance ứng dụng.

Với cache mặc định trong bộ nhớ, hai JVM không tự đồng bộ chỉ vì chúng có cùng XML. Cấu hình thời hạn giống nhau cũng không làm hai vùng cache có cùng nội dung ở mọi thời điểm.

## 11. Chọn cấu hình theo kiểu tải

Các giá trị dưới đây minh họa cách suy nghĩ, không phải thông số tối ưu dùng chung cho mọi dự án.

### 11.1. Danh mục nhỏ, đọc nhiều, ghi ít

```xml
<cache eviction="LRU"
       size="256"
       flushInterval="300000"
       readOnly="false"/>
```

Có thể bắt đầu với số mục vừa phải, theo dõi tỷ lệ hit, kích thước kết quả và đường vô hiệu hóa khi cập nhật danh mục. Khoảng thời gian dài chỉ hợp lý nếu nghiệp vụ chấp nhận mức độ cũ tương ứng và các đường ghi đã được kiểm soát.

### 11.2. Nhiều truy vấn có khóa ngẫu nhiên

Nếu mỗi người dùng gửi một bộ lọc gần như duy nhất, tăng `size` không chắc tăng lợi ích đáng kể. Có thể bỏ cache cấp hai cho truy vấn đó:

```xml
<select id="searchProducts"
        resultType="example.catalog.ProductSummary"
        useCache="false">
    SELECT id, name
    FROM product
    WHERE name LIKE #{keyword}
</select>
```

`useCache=false` không tắt cache cục bộ. Đây là quyết định riêng cho cấp hai; các khía cạnh ánh xạ và giới hạn số kết quả vẫn cần được cấu hình đầy đủ trong ứng dụng.

### 11.3. Một namespace có cả kết quả nhỏ và kết quả rất lớn

Chỉ giảm `size` có thể chưa đủ vì một mục lớn vẫn chiếm nhiều bộ nhớ. Nên xem lại phạm vi truy vấn, khả năng phân trang, cột cần lấy và việc bật cache theo từng statement.

Nếu tách namespace để có vùng riêng, cần thiết kế lại vô hiệu hóa giữa các mapper. Việc tổ chức bộ nhớ không được làm mất quan hệ nhất quán của dữ liệu.

### 11.4. Dữ liệu ghi liên tục

Khi mỗi lệnh ghi lại làm sạch vùng, các mục có thể chưa được dùng lại đã bị xóa. Trước khi tăng `size` hoặc đổi LRU sang FIFO, hãy xác định cache cấp hai có phù hợp với dữ liệu đó không. Một truy vấn được tối ưu tốt và không dùng cấp hai có thể đơn giản hơn trong trường hợp này.

## 12. Đo lường và kiểm thử

Nên đo ít nhất các nhóm chỉ số sau:

| Nhóm | Điều cần quan sát |
|---|---|
| Hiệu quả | Số truy vấn JDBC, cache hit/miss, thời gian đáp ứng |
| Bộ nhớ | Heap, kích thước kết quả, mức tăng sau khi nạp nhiều khóa |
| GC | Tần suất, thời gian dừng, thay đổi hành vi khi áp lực bộ nhớ tăng |
| Vô hiệu hóa | Tần suất ghi và số lần vùng phải làm sạch |
| Tính đúng | Dữ liệu đọc sau commit, rollback và cập nhật từ nguồn ngoài |

### 12.1. Kiểm tra giới hạn LRU/FIFO

Có thể dùng vùng cache nhỏ với `size="2"` trong kiểm thử riêng:

1. Session A đọc khóa A rồi commit.
2. Session B đọc khóa B rồi commit.
3. Một session mới đọc A để tạo thao tác truy cập lại.
4. Một session khác đọc C rồi commit.
5. Dùng session mới đọc các khóa để xác định mục nào đã bị loại.

Với LRU, truy cập lại A ảnh hưởng lựa chọn loại bỏ; với FIFO, việc đọc lại không có ý nghĩa làm mới thứ tự thêm. Nên đếm SQL thực sự để xác định miss, đồng thời giữ mỗi bước không bị cache cục bộ che khuất.

### 12.2. Kiểm tra khoảng thời gian

Chuẩn bị một factory riêng, một mapper thử nghiệm và một khoảng thời gian đủ để quan sát:

1. Nạp dữ liệu và hoàn tất bước công bố vào cấp hai.
2. Đọc lại trước khi khoảng hết để kiểm tra hit trong điều kiện kiểm soát.
3. Sau khi khoảng đã qua với biên thời gian hợp lý, truy cập lại bằng session mới.
4. Xác minh cache không tiếp tục phục vụ mục cũ và có lượt truy vấn nạp lại khi phù hợp.

Tránh kiểm thử phụ thuộc một mốc `sleep` quá sát vì lịch chạy CI và thời điểm tạo cache có thể làm kết quả chập chờn. Nếu tự xây triển khai cache có đồng hồ thay thế được, có thể kiểm thử thời gian bằng nguồn thời gian điều khiển được; đó là đặc tính cần thiết kế riêng, không phải giả định cache mặc định đã có sẵn API đó.

### 12.3. Kiểm tra bộ nhớ

Tạo tập dữ liệu và chuỗi truy cập đại diện, bao gồm các kết quả lớn. Quan sát heap sau nhiều vòng nạp và loại bỏ, đồng thời xét các tham chiếu còn sống trong session và ứng dụng.

Không chỉ chạy với vài hàng rồi suy ra cấu hình an toàn cho truy vấn hàng chục nghìn hàng. Đối với SOFT/WEAK, không viết kiểm thử khẳng định một lời gọi `System.gc()` chắc chắn loại bỏ đúng một mục vào đúng thời điểm; API này không tạo cam kết như vậy.

## 13. Khi dùng cache tùy chỉnh

`<cache>` có thể chỉ định triển khai cache riêng. Khi đó, các thuộc tính, lớp bao và cơ chế loại bỏ có thể khác cache mặc định; cần đọc hợp đồng của triển khai thay vì mặc định mọi thuộc tính được áp dụng giống nhau.

Đặc biệt, hãy xác nhận:

- Giới hạn tính theo số mục, trọng số hay số byte ước lượng.
- Thời hạn là từ lúc ghi, từ lần truy cập gần nhất hay xóa toàn vùng.
- Hết hạn được xử lý khi truy cập hay bởi tác vụ nền.
- Có đồng bộ giữa nhiều instance và xử lý vô hiệu hóa thế nào.
- Yêu cầu tuần tự hóa, an toàn luồng và hành vi khi cache gặp lỗi.

Nếu nhu cầu là TTL theo từng mục, giới hạn theo trọng số và số liệu quan sát chi tiết, cần chọn hoặc xây cơ chế đáp ứng rõ các yêu cầu đó. Không đổi tên một thuộc tính thành “TTL” rồi cho rằng `flushInterval` mặc định có cùng ngữ nghĩa.

## 14. Những nhầm lẫn cần tránh

| Nhận định | Cách hiểu chính xác |
|---|---|
| `size=1000` nghĩa là giữ tối đa 1.000 hàng | Với LRU mặc định, đó là 1.000 mục truy vấn; mỗi mục có thể chứa nhiều hàng |
| `size` đặt trần heap theo byte | Không có bảo đảm đó trong cấu hình mặc định |
| `flushInterval` là TTL riêng cho từng mục | Cơ chế mặc định làm sạch vùng theo khoảng khi được kiểm tra |
| Hết khoảng thì luôn có luồng nền xóa ngay | Cơ chế mặc định gắn với thao tác truy cập cache |
| TTL đủ nhỏ thì dữ liệu luôn đúng ngay sau ghi | Phải xem cả giao dịch, vô hiệu hóa, session và nguồn ghi khác |
| SOFT/WEAK tự giải quyết mọi áp lực bộ nhớ | Việc thu gom phụ thuộc JVM và có thể làm tăng cache miss, tải cơ sở dữ liệu |
| Tăng `size` luôn tăng hiệu năng | Có thể tăng heap và GC trong khi tỷ lệ dùng lại vẫn thấp |
| Chính sách cấp hai cũng giới hạn cache cục bộ | Hai cơ chế có phạm vi và vòng đời khác nhau |

Một cấu hình hữu ích cần được chọn từ chuỗi truy vấn, kích thước kết quả và yêu cầu độ mới thực tế. Hãy kiểm soát dữ liệu đưa vào cache trước, sau đó chọn chính sách loại bỏ, khoảng làm sạch và số mục; cuối cùng dùng số liệu và kiểm thử giao dịch để xác nhận cấu hình đáp ứng đúng mục tiêu.
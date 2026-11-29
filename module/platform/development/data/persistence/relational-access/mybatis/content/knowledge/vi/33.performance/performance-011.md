# Chọn cache theo yêu cầu độ mới và cách dữ liệu bị cập nhật

Một truy vấn đọc chậm chưa đủ để kết luận rằng nên bật cache. Cache chỉ phù hợp khi ứng dụng có thể trả lời hai câu hỏi: **kết quả được phép cũ đến mức nào** và **những thao tác nào có thể làm kết quả đó thay đổi**.

Trong MyBatis, local cache của session và cache cấp hai theo namespace có phạm vi, vòng đời và cách vô hiệu hóa khác nhau. Một cấu hình tăng hit ratio nhưng trả dữ liệu quá cũ vẫn là một cấu hình không đáp ứng yêu cầu.

Bài học thuộc chương **Hiệu năng** của **MYBATIS**, hướng dẫn chọn cache theo hợp đồng độ mới, nguồn cập nhật và phạm vi triển khai. Các ví dụ liên hệ mapper, `SqlSession`, transaction và Spring Boot để tránh nhầm việc “đã cập nhật database” với việc “mọi nơi đọc đã thấy dữ liệu mới”.

## 1. Định nghĩa độ mới trước khi chọn cơ chế

Các yêu cầu thường gặp:

| Yêu cầu | Câu hỏi cần làm rõ |
|---|---|
| Sau khi ghi thành công phải đọc thấy giá trị vừa ghi | Cùng request, cùng người dùng hay mọi người đọc? |
| Được phép cũ trong một khoảng thời gian | Khoảng thời gian tính từ lúc cập nhật hay từ lúc cache được tạo? |
| Dữ liệu tham khảo ít thay đổi | Ai cập nhật và làm thế nào để biết có thay đổi? |
| Kết quả phải nhất quán trong một thao tác | Phạm vi là một statement, một transaction hay một công việc dài? |
| Có thể hiển thị dữ liệu cũ nhưng hành động phải kiểm tra lại | Nơi nào thực hiện kiểm tra quyết định cuối cùng? |

“Dữ liệu ít thay đổi” không đồng nghĩa “dữ liệu cũ không gây vấn đề”. Một cấu hình quyền truy cập có thể ít được cập nhật nhưng yêu cầu thu hồi hiệu lực nhanh. Ngược lại, một thống kê hiển thị có thể thay đổi liên tục nhưng được phép trễ theo một khoảng xác định.

Cần ghi rõ hợp đồng, chẳng hạn:

```text
Danh sách nhãn hiển thị: chấp nhận chậm cập nhật theo chính sách của sản phẩm.
Đọc chi tiết ngay sau sửa: người thực hiện phải thấy thay đổi vừa lưu.
Kiểm tra điều kiện ghi: quyết định dựa trên dữ liệu có thẩm quyền tại database.
```

Đây là ví dụ cách mô tả yêu cầu, không phải quy định chung cho mọi hệ thống.

## 2. Hai tầng cache của MyBatis

```mermaid
flowchart LR
    A[Lời gọi mapper] --> B[Cache cấp hai nếu statement và namespace cho phép]
    B --> C[Executor và local cache của session]
    C --> D[JDBC và database]
```

Sơ đồ đơn giản hóa đường đọc để thể hiện hai phạm vi cache. Đường đi cụ thể còn phụ thuộc cấu hình, loại statement, transaction và plugin.

| Thuộc tính | Local cache, cấp một | Cache cấp hai |
|---|---|---|
| Phạm vi thông thường | Một `SqlSession` | Namespace cache trong một `Configuration` |
| Trạng thái mặc định | Có, với scope `SESSION` | Cần cache được cấu hình cho namespace và statement cho phép sử dụng |
| Chia sẻ giữa session | Không | Có thể có |
| Chia sẻ giữa các JVM mặc định | Không | Cache trong bộ nhớ mặc định cũng không tự chia sẻ |
| Điều khiển thường gặp | `localCacheScope`, vòng đời session, `clearCache()` | `<cache>`, `<cache-ref>`, `useCache`, `flushCache` |
| Nhận biết cập nhật ngoài MyBatis | Không tự nhận biết | Không tự nhận biết |

`cacheEnabled` là setting liên quan cache cấp hai; tắt setting này không có nghĩa local cache của session cũng biến mất.

## 3. Local cache và độ mới trong một session

Với `localCacheScope=SESSION`, các truy vấn tương ứng trong cùng session có thể sử dụng lại kết quả đã đọc. Điều này tiết kiệm công việc khi một thao tác cần cùng dữ liệu nhiều lần, nhưng session dài cũng kéo dài phạm vi tái sử dụng.

Ví dụ:

```text
Session A đọc user 42: tên cũ.
Session B cập nhật user 42 và commit.
Session A đọc lại cùng truy vấn trong local cache: có thể vẫn nhận tên cũ.
```

Không nên kết luận driver không đọc được dữ liệu mới trước khi xác nhận lần đọc sau có thực sự xuống database không.

### 3.1 Các thao tác ảnh hưởng local cache

Những thao tác như update qua executor, commit, rollback, đóng session hoặc gọi `clearCache()` ảnh hưởng vòng đời local cache theo cơ chế MyBatis. Với một yêu cầu cần giảm tái sử dụng giữa các statement, có thể cấu hình:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

`STATEMENT` giới hạn vòng đời sử dụng local cache ở phạm vi statement. Nó không phải cam kết rằng toàn bộ MyBatis không dùng cấu trúc cache nội bộ nào trong lúc xử lý một statement hoặc nested mapping.

Cũng cần lưu ý:

```java
sqlSession.clearCache();
```

xóa local cache của session đó, không phải một API xóa toàn bộ cache cấp hai của mọi namespace hoặc mọi instance ứng dụng.

### 3.2 Đối tượng lấy từ local cache có thể được tái sử dụng

Trong phạm vi session, các lần đọc có thể trả lại cùng những đối tượng đã được cache. Nếu mã gọi sửa trực tiếp đối tượng đó, lần đọc tiếp có thể quan sát trạng thái Java đã bị sửa, dù database chưa có thay đổi tương ứng.

Không dùng một đối tượng đọc được như nơi lưu dữ liệu tạm của request rồi kỳ vọng local cache luôn cung cấp một bản sao độc lập. DTO có hợp đồng rõ ràng hoặc cách quản lý thay đổi đối tượng nhất quán giúp tránh hiểu nhầm này.

### 3.3 Trong Spring Boot

`SqlSessionTemplate` tham gia cơ chế session và transaction do Spring quản lý. Trong một transaction, các lời gọi mapper có thể dùng session gắn với transaction đó; ngoài transaction, vòng đời sử dụng session có thể ngắn hơn theo từng thao tác.

Vì vậy, cùng một mapper có thể thể hiện mức tái sử dụng local cache khác nhau giữa một service transactional và nhiều lời gọi độc lập.

Không giữ một `SqlSession` thông thường trong singleton hoặc chia sẻ nó giữa các luồng để cố tăng hit ratio. Session đó không phải một cache ứng dụng dùng chung an toàn; `SqlSessionTemplate` và raw `SqlSession` có hợp đồng vòng đời khác nhau.

## 4. Cache cấp hai: phạm vi là namespace, không phải bảng

Một namespace có thể cấu hình cache:

```xml
<mapper namespace="example.persistence.CatalogMapper">
    <cache eviction="LRU"
           flushInterval="30000"
           size="256"
           readOnly="false"/>

    <!-- Các statement của namespace. -->
</mapper>
```

Trong ví dụ:

- `LRU` là chính sách loại bỏ theo mức sử dụng gần đây.
- `size` giới hạn số entry, không phải số dòng SQL hay số byte.
- `flushInterval` cấu hình khoảng thời gian dọn cache của cơ chế tương ứng.
- `readOnly="false"` dùng cơ chế sao chép qua serialization của cache mặc định được trang trí theo cấu hình này.

Một entry có thể chứa cả danh sách rất lớn. `size="256"` không có nghĩa bộ nhớ chỉ tương đương 256 thực thể.

### 4.1 Result phải phù hợp cơ chế sao chép

Với cache mặc định ở chế độ đọc ghi `readOnly=false`, các đối tượng kết quả cần phù hợp với Java serialization, bao gồm các đối tượng nằm trong graph được cache.

Nếu đặt `readOnly=true`, các bên đọc có thể dùng chung tham chiếu đối tượng từ cache. Chế độ đó chỉ phù hợp khi ứng dụng thực sự coi kết quả là bất biến và không sửa chúng.

Đổi sang `readOnly=true` chỉ để tránh lỗi serialization mà vẫn cho mã gọi sửa đối tượng có thể làm các request ảnh hưởng lẫn nhau.

Nếu dùng cache provider tùy chỉnh, kiểm tra cơ chế sao chép, lưu trữ và vòng đời của provider đó; không mặc định mọi provider có hành vi giống cache bộ nhớ mặc định.

### 4.2 MyBatis không theo dõi phụ thuộc bảng tự động

Giả sử:

```text
CatalogReadMapper.findProductSummary
    đọc product và category.

CategoryWriteMapper.renameCategory
    cập nhật category.
```

Hai namespace khác nhau không tự được liên kết chỉ vì SQL dùng chung bảng `category`. Cache của truy vấn đọc có thể không bị vô hiệu hóa khi statement ở namespace ghi chạy.

Đây là một nguyên nhân phổ biến khiến dữ liệu database đã đúng nhưng một truy vấn vẫn trả tên danh mục cũ.

## 5. Invalidation qua write cần đúng phạm vi

Theo mặc định thông thường, statement insert, update và delete yêu cầu flush cache; select không yêu cầu flush và có thể sử dụng cache cấp hai khi namespace đã cấu hình cache.

Có thể khai báo tường minh:

```xml
<select id="findSummary"
        resultType="example.api.ProductSnapshot"
        useCache="true"
        flushCache="false">
    SELECT id, display_name, category_id
    FROM product
    WHERE id = #{productId,jdbcType=BIGINT}
</select>

<update id="rename" flushCache="true">
    UPDATE product
    SET display_name = #{displayName,jdbcType=VARCHAR}
    WHERE id = #{productId,jdbcType=BIGINT}
</update>
```

Nếu hai statement cùng sử dụng cache của namespace phù hợp, write sẽ yêu cầu vô hiệu hóa cache theo cơ chế transaction của MyBatis. Việc đó không dựa trên phân tích “dòng nào trong bảng nào đã đổi”; thường phạm vi là cache liên quan namespace.

Không đặt `flushCache=false` cho write chỉ để tăng hit ratio nếu không có một thiết kế invalidation thay thế đã được chứng minh.

### 5.1 Chia sẻ một cache bằng cache-ref

Nếu các namespace liên quan cần cùng phạm vi vô hiệu hóa, có thể dùng:

```xml
<mapper namespace="example.persistence.CategoryWriteMapper">
    <cache-ref namespace="example.persistence.CatalogReadMapper"/>

    <!-- Các statement ghi có flushCache phù hợp. -->
</mapper>
```

Ví dụ giả định `CatalogReadMapper` đã định nghĩa cache đích và cấu hình đã nạp đầy đủ các mapper.

`cache-ref` giúp các namespace dùng cùng cache trong cấu hình tương ứng. Nó không tự phát hiện mọi bảng phụ thuộc, không tự truyền sự kiện sang JVM khác và không làm các writer bên ngoài MyBatis trở nên được theo dõi.

Gộp phạm vi cache cũng có chi phí: một cập nhật nhỏ có thể làm mất nhiều kết quả đọc không trực tiếp liên quan. Với dữ liệu thay đổi thường xuyên, invalidation rộng có thể khiến lợi ích cache rất thấp.

## 6. Transaction quyết định khi nào cache được công bố hoặc xóa

Cache cấp hai của MyBatis có cơ chế phối hợp với vòng đời transaction/session. Kết quả đọc mới và yêu cầu clear được xử lý qua transactional cache thay vì đơn giản ghi/xóa toàn bộ ngay tại mỗi dòng mã gọi mapper.

Thông thường cần xét những thời điểm như commit hoặc kết thúc session theo đường không rollback. Một session chỉ đọc khi đóng cũng có thể công bố dữ liệu cache theo cơ chế quản lý của MyBatis; không nên coi chỉ một lệnh SQL `COMMIT` vật lý mới có thể ảnh hưởng cache.

Những hệ quả quan trọng:

- Một writer chưa commit không nên được hiểu là đã công bố dữ liệu mới cho người đọc khác.
- Rollback phải được xem xét khi kiểm tra các entry hoặc yêu cầu clear còn chờ.
- Đọc ngay trong session khác không nhất thiết có cùng trạng thái cache với session vừa ghi.
- Ranh giới session và transaction của framework tích hợp là một phần của hành vi cache thực tế.

### 6.1 Invalidation tại commit chưa bảo đảm độ mới tuyệt đối

Một tình huống đồng thời cần kiểm tra:

```text
Reader R đọc dữ liệu cũ và chưa hoàn tất vòng đời cache của mình.
Writer W cập nhật dữ liệu, commit và làm cache liên quan bị clear.
Reader R hoàn tất sau đó và có thể công bố kết quả đã đọc trước đó.
```

Đường đua này cho thấy chỉ có “write sẽ clear cache” chưa đủ để cam kết rằng không bao giờ có kết quả cũ được đưa lại vào cache. Cần xét lịch thực thi, snapshot dữ liệu và cơ chế chống ghi lại dữ liệu cũ nếu hợp đồng đòi hỏi mức nhất quán mạnh.

Cache cấp hai mặc định không nên được coi là một hệ thống tự cung cấp bảo đảm đọc mới nhất cho mọi lịch thực thi đồng thời.

## 7. flushInterval không phải một lời hứa độ mới tuyệt đối

Trong ví dụ `flushInterval="30000"`, 30.000 ms là cấu hình khoảng dọn cache của cơ chế MyBatis tương ứng. Nó không có nghĩa:

- Mỗi entry có một TTL riêng đúng 30 giây kể từ lần cập nhật database.
- Có một worker nền tự đọc lại database sau mỗi 30 giây.
- Mọi local cache trong mọi session cũng bị xóa cùng lúc.
- Dữ liệu đọc từ một snapshot cũ không thể được đưa lại vào cache.

Cơ chế dọn theo khoảng thời gian được kiểm tra khi cache được tương tác; nó không phải một dịch vụ đồng bộ dữ liệu nền.

Nếu sản phẩm yêu cầu “không được trả giá trị cũ hơn một giới hạn xác định”, phải thiết kế và kiểm chứng chính sách độ mới đầy đủ, gồm nguồn cập nhật, thời điểm tạo dữ liệu, đồng thời và các tầng cache. Chỉ đặt một con số tương tự vào `flushInterval` chưa chứng minh đạt yêu cầu đó.

## 8. Writer nằm ở đâu quyết định khả năng dùng cache

Lập danh sách tất cả nguồn cập nhật của dữ liệu truy vấn:

| Nguồn cập nhật | Cache cấp hai MyBatis mặc định tự biết không? |
|---|---|
| Mapper write dùng cùng cache và flush đúng | Có cơ chế invalidation tương ứng trong vòng đời quản lý |
| Mapper khác namespace không chia sẻ cache | Không tự suy ra phụ thuộc |
| JDBC trực tiếp hoặc một ORM khác | Không tự nhận biết |
| Job ETL hoặc ứng dụng khác | Không tự nhận biết |
| Script vận hành chạy trên database | Không tự nhận biết |
| Trigger cập nhật thêm dữ liệu mà cache khác phụ thuộc | Không tự xây dựng đồ thị phụ thuộc để clear cache đó |
| Instance ứng dụng khác với cache bộ nhớ riêng | Không tự nhận sự kiện chỉ vì cùng dùng MyBatis |

Nếu writer không nằm trong phạm vi invalidation, các hướng lựa chọn có thể là:

- Không dùng cache cấp hai cho truy vấn đó.
- Dùng cơ chế hết hạn phù hợp với yêu cầu độ mới có thể chấp nhận.
- Thiết kế cache ứng dụng hoặc provider có invalidation liên instance.
- Dùng version hoặc một cơ chế xác thực độ mới phù hợp khi đọc.

Đây là các chiến lược khác nhau; cần chọn theo hợp đồng, không áp dụng tất cả theo mặc định.

### 8.1 Nếu dùng sự kiện để invalidation

Sự kiện cần phản ánh một cập nhật đã commit. Phát clear trước khi transaction hoàn tất có thể cho phép reader tải lại giá trị cũ, rồi writer mới commit mà không còn một invalidation tương ứng.

Một thiết kế dựa trên sự kiện còn phải xử lý độ trễ, retry, sự kiện trùng và mất sự kiện. Transactional outbox có thể hỗ trợ phối hợp việc ghi dữ liệu với việc phát sự kiện theo thiết kế, nhưng vẫn cần cơ chế xử lý và đo độ trễ đầu cuối.

Trong khoảng từ commit đến lúc invalidation được áp dụng, dữ liệu cũ vẫn có thể được đọc. Vì vậy invalidation bất đồng bộ thường phải được mô tả bằng một hợp đồng độ mới phù hợp, không tự động là “đọc mới ngay lập tức”.

## 9. Cache key phải phản ánh dữ liệu mà truy vấn phụ thuộc

Cache key của MyBatis dựa trên những yếu tố như statement ID, SQL, phân trang và các giá trị tham số dùng cho câu lệnh, cùng ngữ cảnh cấu hình liên quan. Nó không tự bao gồm mọi thông tin tùy ý trong ứng dụng.

Cần đặc biệt kiểm tra:

- Tenant có được thể hiện trong SQL và tham số không?
- Kết quả có phụ thuộc role hoặc ngữ cảnh được giữ trong `ThreadLocal` không?
- Một routing datasource có làm cùng SQL và cùng tham số đọc các nguồn dữ liệu khác nhau không?
- Plugin có thay đổi SQL hoặc kết quả theo ngữ cảnh mà cache key chưa phản ánh không?

Ví dụ hai tenant cùng gọi `findByCode("A01")` nhưng tenant chỉ được chọn ẩn qua ngữ cảnh routing. Nếu cùng phạm vi cache và key không phân biệt được tenant, một cache hit có thể không tương ứng nguồn dữ liệu cần đọc.

Không mặc định rằng cache key tự hiểu mọi ngữ cảnh phân quyền hoặc định tuyến. Phải giữ phạm vi cache và các yếu tố tạo key nhất quán với hợp đồng dữ liệu.

## 10. Một số chính sách phù hợp với các kiểu dữ liệu

| Kiểu workload | Hướng cân nhắc | Điều kiện cần kiểm tra |
|---|---|---|
| Dữ liệu tham khảo đọc nhiều, ít cập nhật, một nguồn ghi rõ | Cache cấp hai có thể phù hợp | Invalidation bao phủ nguồn ghi, kết quả nhỏ và có hợp đồng bất biến/copy rõ |
| Dữ liệu có nhiều writer ngoài MyBatis | Tránh L2 mặc định hoặc thiết kế invalidation khác | Độ mới cho phép, lan truyền cập nhật và lỗi sự kiện |
| Chi tiết cần đọc lại ngay sau sửa | Đường đọc có thẩm quyền và kiểm soát cache | L1, L2, transaction, replica và phạm vi “đọc thấy ghi” |
| Kết quả tìm kiếm biến thiên lớn, ít lặp lại | Có thể không đáng cache | Hit ratio, dung lượng entry và chi phí miss |
| Thống kê chấp nhận trễ theo hợp đồng | Cache hoặc dữ liệu tổng hợp theo chính sách riêng | Độ trễ thực tế từ cập nhật đến hiển thị |
| Điều kiện quyết định ghi như số lượng còn lại | Quyết định tại database với cơ chế đồng thời phù hợp | Không dựa duy nhất vào một giá trị cache có thể cũ |

Ví dụ với tồn kho, một giao diện có thể hiển thị số lượng tham khảo theo chính sách, nhưng thao tác giữ hàng cần kiểm tra điều kiện bằng dữ liệu có thẩm quyền. Một câu update có điều kiện là một cách thể hiện quy tắc ở database:

```sql
UPDATE stock
SET available = available - ?
WHERE sku = ?
  AND available >= ?;
```

Mã gọi phải kiểm tra số dòng tác động và xử lý transaction theo thiết kế. Việc trước đó đọc một số lượng từ cache không thay thế điều kiện ghi này.

## 11. Khi cần bỏ qua cache cho một đường đọc

Khai báo:

```xml
<select id="findForDecision"
        resultType="example.api.StockSnapshot"
        useCache="false">
    SELECT sku, available
    FROM stock
    WHERE sku = #{sku,jdbcType=VARCHAR}
</select>
```

`useCache=false` điều khiển việc sử dụng cache cấp hai của statement. Nó không tự vô hiệu local cache của session.

Nếu yêu cầu là không dùng lại kết quả giữa các statement trong cùng session, cần xem xét `localCacheScope=STATEMENT` hoặc một cách quản lý session/local cache có chủ đích. Không thay đổi toàn factory mà không đánh giá các mapper khác chịu ảnh hưởng.

`flushCache=true` trên select là một công cụ khác: nó có thể làm clear cache liên quan khi thực thi theo cơ chế MyBatis. Dùng nó cho mọi select để “luôn mới” có thể tạo invalidation rộng và làm cache mất ý nghĩa, trong khi vẫn chưa giải quyết độ mới của replica hoặc snapshot transaction.

Ngay cả khi bỏ qua cache MyBatis, độ mới còn phụ thuộc database đang đọc, mức cô lập và transaction. “Đã xuống database” không luôn có nghĩa “thấy mọi commit mới nhất ở mọi nguồn dữ liệu”.

## 12. Kiểm thử cache theo lịch đọc và cập nhật

Một kiểm thử chỉ gọi cùng mapper hai lần và thấy câu thứ hai nhanh hơn chưa xác nhận chính sách cache.

### 12.1 Phân biệt local cache và cache cấp hai

Để kiểm tra local cache, dùng cùng session và quan sát việc tái sử dụng.

Để kiểm tra cache cấp hai, dùng các session khác nhau, với vòng đời commit/close phù hợp. Nếu dùng cùng session, local cache có thể che mất việc L2 có được sử dụng hay không.

Nên quan sát số lần SQL thật được thực thi cùng với kết quả nhận được; thời gian chạy riêng lẻ dễ bị nhiễu bởi cache database và tải máy.

### 12.2 Những kịch bản cần có

| Kịch bản | Điều cần xác nhận |
|---|---|
| Đọc, đóng session đọc, rồi đọc ở session mới | L2 có hoạt động đúng cấu hình không? |
| Ghi và commit qua cùng phạm vi cache | Reader mới có nhận giá trị theo chính sách không? |
| Ghi rồi rollback | Không công bố dữ liệu chưa commit hoặc làm sai hợp đồng cache |
| Ghi từ namespace liên quan | Invalidation có bao phủ dependency không? |
| Ghi trực tiếp ngoài MyBatis | Hệ thống có chấp nhận độ cũ hoặc có cơ chế xử lý không? |
| Hai instance ứng dụng | Invalidation có đi qua ranh giới process không? |
| Reader cũ hoàn tất sau writer | Có khả năng ghi lại kết quả cũ vào cache không? |
| Sửa đối tượng đã đọc | Có ảnh hưởng tới lần đọc khác ngoài ý định không? |
| Cùng tham số ở hai tenant/ngữ cảnh | Cache key có phân biệt đúng dữ liệu không? |
| Qua khoảng dọn cache | Hành vi thực tế có khớp cách sản phẩm mô tả độ mới không? |

Với bài kiểm tra độ mới, dùng dữ liệu có version hoặc giá trị thay đổi rõ ràng để xác định reader thấy phiên bản nào. Một assertion “không null” không phát hiện việc kết quả đã cũ.

Khi kiểm thử đồng thời, dùng cơ chế đồng bộ hóa của test để tạo lịch đọc/ghi cần kiểm tra, thay vì chỉ thêm thời gian ngủ rồi hy vọng các luồng chạy đúng thứ tự.

## 13. Đo lợi ích và đo cả dữ liệu cũ

Các chỉ số nên theo dõi:

- Hit/miss theo namespace hoặc nhóm truy vấn phù hợp.
- Chi phí truy vấn khi cache miss và độ lớn mỗi entry.
- Tần suất invalidation và tốc độ nạp lại sau clear.
- Bộ nhớ hoặc dung lượng lưu trữ, serialization và allocation.
- Latency từ cập nhật đã commit đến khi reader thấy version mới.
- Tỷ lệ vi phạm hợp đồng độ mới trong các phép đo có kiểm soát.

Hit ratio cao không đủ để đánh giá hiệu quả. Cache một truy vấn rất rẻ có thể tiết kiệm ít hơn chi phí sao chép và giữ dữ liệu. Một cache bị clear liên tục sau write có thể tạo nhiều miss và các đợt truy vấn đồng thời khi cần nạp lại.

Ngược lại, một hit ratio đẹp có thể đến từ việc giữ dữ liệu cũ lâu hơn yêu cầu. Cần đánh giá hiệu năng cùng tính đúng đắn, không dùng một chỉ số thay cho cả hai.

## 14. Quy trình chọn cache cho một truy vấn

### Bước 1: Ghi hợp đồng độ mới

Xác định ai cần đọc thấy cập nhật, vào thời điểm nào và có thể chấp nhận trễ đến đâu.

### Bước 2: Liệt kê dependency và writer

Ghi các bảng hoặc nguồn dữ liệu mà kết quả phụ thuộc, các namespace ghi, ứng dụng khác, job và thao tác vận hành có thể cập nhật chúng.

### Bước 3: Xác định phạm vi triển khai

Một hay nhiều instance, một hay nhiều factory, datasource và tenant. Kiểm tra cache key có phản ánh phạm vi dữ liệu không.

### Bước 4: Chọn cơ chế nhỏ nhất đáp ứng yêu cầu

Có thể chỉ cần local cache ngắn theo transaction, L2 của một nhóm mapper có dependency rõ, một cache ứng dụng với invalidation riêng hoặc không cache truy vấn đó.

### Bước 5: Kiểm thử lịch đọc/ghi và đo

Xác nhận commit, rollback, writer ngoài phạm vi, đồng thời và hành vi nhiều instance. Sau đó đo throughput, latency, dung lượng và độ mới.

### Bước 6: Kiểm tra lại khi cách ghi thay đổi

Thêm job import, thêm service ghi hoặc tách một mapper sang namespace khác có thể làm chính sách cache cũ không còn đúng. Dependency cập nhật là một phần của thiết kế cache, không phải thông tin phụ.

## 15. Các nhầm lẫn cần tránh

| Nhầm lẫn | Điều cần nhớ |
|---|---|
| `useCache=false` tắt mọi cache | Nó không tự tắt local cache của session |
| `clearCache()` xóa cache mọi nơi | Nó chỉ tác động local cache của session tương ứng |
| Write một bảng sẽ clear mọi truy vấn đọc bảng đó | MyBatis không tự theo dõi dependency bảng xuyên namespace |
| cache-ref là cache phân tán | Nó chia sẻ cache trong phạm vi cấu hình liên quan, không tự đồng bộ JVM |
| flushInterval là TTL chính xác từ lúc database đổi | Nó là cơ chế dọn theo khoảng, không phải cam kết độ mới đầu cuối |
| Dữ liệu ít đổi thì stale không quan trọng | Yêu cầu nghiệp vụ mới quyết định mức độ mới cần có |
| readOnly=true chỉ là cách tránh serialization | Nó còn có hợp đồng chia sẻ tham chiếu và bất biến |
| Cache được clear khi commit thì không thể stale | Reader đồng thời và writer ngoài phạm vi vẫn cần được xét |

Chọn cache bắt đầu từ luồng cập nhật và yêu cầu độ mới. Khi biết ai có thể làm dữ liệu thay đổi, khi nào thay đổi được công bố và người đọc nào phải thấy nó, mới có thể xác định local cache, cache namespace hoặc một cơ chế khác có phù hợp hay không.
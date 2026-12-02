# Tránh dùng plugin hoặc cache để che truy vấn chưa được đo đạc

Cache có thể làm một lần đọc nhanh hơn, còn plugin có thể tự động thêm phân trang, điều kiện hoặc cơ chế quan sát. Tuy nhiên, nếu chưa biết truy vấn chậm ở đâu, các cơ chế đó dễ làm triệu chứng ít xuất hiện hơn mà chi phí gốc vẫn còn nguyên mỗi khi cache miss hoặc tải tăng.

Trong MyBatis, một lần gọi Mapper có thể gồm chờ connection, xử lý SQL động, chạy JDBC, đọc nhiều hàng, dựng đồ thị đối tượng và phát sinh nested select. Chỉ nhìn thời gian trung bình sau khi bật cache không cho biết phần nào đã được cải thiện và phần nào đang được bỏ qua nhờ cache hit.

Bài này trình bày cách tạo bằng chứng trước khi thêm lớp tối ưu, đánh giá đúng vai trò của plugin/cache và giữ cho hệ thống vẫn hoạt động trong điều kiện cache miss.

## 1. Xác định một mục tiêu hiệu năng có thể kiểm chứng

Nhận xét “Mapper này chậm” chưa đủ để chọn giải pháp. Cần làm rõ:

```text
Luồng nghiệp vụ nào?
Statement nào?
Đầu vào và dữ liệu nào?
Chậm ở database, mạng, mapping hay chờ tài nguyên?
Yêu cầu độ trễ và tải là bao nhiêu?
Điều kiện dữ liệu nào phải luôn đúng?
```

Ví dụ mục tiêu:

> API danh sách order cần trả một trang có tối đa 50 order, giữ đúng tenant và thứ tự, với độ trễ theo phân vị đáp ứng yêu cầu ở tải đại diện. Kết quả gồm số item và tổng tiền, không cần toàn bộ item.

Mục tiêu này giúp phát hiện một nguyên nhân có thể sửa ngay: truy vấn đang tải cả đồ thị item dù response chỉ dùng tổng hợp. Thêm cache cho đồ thị đó có thể giảm số lần tải lại, nhưng vẫn giữ chi phí dựng và lưu một cấu trúc không cần thiết.

Các plugin phục vụ đúng ngữ nghĩa, chẳng hạn điều kiện tenant hoặc phân quyền, phải nằm trong truy vấn được đo. Một baseline bỏ mất điều kiện nghiệp vụ không còn là phương án tương đương để so sánh.

## 2. Những gì cache có thể che đi

### 2.1. Chi phí cache miss vẫn là chi phí thật

Giả sử các số sau chỉ là ví dụ minh họa:

```text
Một lần truy vấn và mapping khi cache miss: 800 ms
Một lần cache hit:                           5 ms
Tỷ lệ hit:                                 90%
```

Thời gian trung bình ước tính:

```text
0,9 × 5 + 0,1 × 800 = 84,5 ms
```

Trung bình giảm mạnh, nhưng 10% request vẫn đi qua đường 800 ms. Phân vị như p95 vẫn có thể gần thời gian miss. Người dùng gặp các đầu vào ít lặp hoặc cache vừa hết hạn vẫn chịu phần chậm đó.

Vì vậy cần theo dõi riêng:

- Độ trễ cache hit.
- Độ trễ cache miss.
- Tỷ lệ hit theo nhóm truy vấn có ý nghĩa.
- Tải database khi nhiều miss xảy ra cùng lúc.
- Độ trễ của toàn bộ request, không chỉ thao tác lấy từ cache.

### 2.2. N+1 có thể tạm biến mất trong môi trường ít dữ liệu

Nested select có thể truy vấn một lần cho mỗi đối tượng cha. Nếu môi trường phát triển dùng lặp vài khóa, cache giúp một số truy vấn con không xuống database.

Khi production có nhiều khóa khác nhau hoặc session có vòng đời khác, hiệu ứng đó giảm và N+1 xuất hiện đầy đủ. Cần đếm statement thực thi trên cả trang dữ liệu, gồm các truy vấn do lazy loading và serialize kích hoạt.

### 2.3. Cache hit không làm mọi chi phí còn lại bằng không

Kết quả từ cache vẫn có thể cần:

```text
Tra cứu và truyền dữ liệu cache
+ deserialize hoặc sao chép
+ cấp phát đồ thị Java
+ xử lý nghiệp vụ
+ serialize response
```

Một kết quả lớn có thể tốn bộ nhớ và CPU ngay cả khi không có SQL mới. Chuyển đồ thị lớn từ database sang một cache từ xa chưa chắc giảm toàn bộ chi phí của API.

### 2.4. Hết hạn đồng thời tạo tải đột biến

Nếu nhiều request cùng miss một khóa, chúng có thể cùng chạy lại truy vấn đắt tiền. Đây là hiệu ứng stampede: tỷ lệ hit trung bình cao nhưng database bị dồn tải trong một khoảng ngắn.

Các cơ chế như gộp tải cho cùng khóa, làm lệch thời điểm hết hạn hoặc refresh có kiểm soát có thể hữu ích. Chúng bổ sung khả năng vận hành cache; truy vấn nền vẫn cần được đo và có chi phí phù hợp.

## 3. Phân biệt các lớp cache trong ứng dụng MyBatis

| Lớp | Phạm vi thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| Local cache MyBatis | Trong vòng đời session theo cấu hình | Session sống bao lâu, truy vấn có cùng khóa hay không |
| Cache cấp hai MyBatis | Namespace/cache được cấu hình | Key, invalidation, commit và kích thước entry |
| Cache ứng dụng | Method hoặc dữ liệu nghiệp vụ | Tenant, quyền, tham số, TTL và dữ liệu cần làm mới |
| Cache phía database/driver | Plan hoặc dữ liệu/buffer liên quan | Trạng thái khi đo, khác biệt giữa các lần chạy |

Một câu “đã tắt cache” cần chỉ rõ lớp nào. `useCache=false` trên select không tắt local cache, cache ứng dụng hoặc cache của database. `cacheEnabled=false` trong cấu hình MyBatis cũng không xóa mọi cơ chế giữ dữ liệu trong toàn hệ thống.

Local cache theo session có thể làm cùng một truy vấn được tái sử dụng trong một session dài. Với MyBatis Spring, vòng đời session phụ thuộc ranh giới giao dịch và cách gọi Mapper; phép đo phải dùng vòng đời giống ứng dụng.

Không kéo dài session hoặc giao dịch chỉ để tăng local cache hit mà chưa đánh giá retention bộ nhớ, snapshot và thời gian giữ connection.

## 4. Cache đúng phải đúng cả key và invalidation

### 4.1. Key cần biểu diễn mọi yếu tố làm đổi kết quả

Những yếu tố có thể liên quan:

```text
Statement và SQL thực tế
Tham số lọc
Phân trang và thứ tự
Tenant
Quyền hoặc phạm vi dữ liệu
Ngôn ngữ/múi giờ nếu ảnh hưởng kết quả
Phiên bản biểu diễn dữ liệu nếu cần
```

Cache key tích hợp của MyBatis có cơ chế riêng dựa trên thông tin truy vấn như statement, SQL và tham số. Không suy ra rằng mọi dữ liệu ẩn trong thread-local hoặc một plugin tùy chỉnh đều đã tự được biểu diễn đúng trong key.

Đặc biệt, plugin thêm điều kiện tenant hoặc thay SQL sau thời điểm tạo cache key phải được thiết kế để key vẫn phân biệt các kết quả tương ứng. SQL gửi database đúng không tự chứng minh cache key đúng.

Một cache hit trả dữ liệu của tenant khác là lỗi tính đúng và phạm vi dữ liệu, dù độ trễ rất thấp. Kiểm thử phân tách tenant/quyền phải đi cùng kiểm thử cache.

### 4.2. Invalidation cần theo quan hệ dữ liệu

Cache cấp hai MyBatis thường được quản lý theo namespace/cache được liên kết. Một câu cập nhật ở namespace này không tự suy ra mọi truy vấn ở namespace khác cũng phụ thuộc bảng vừa thay đổi.

Các nguồn cập nhật ngoài đường ghi của ứng dụng cũng cần được tính đến: tác vụ nền, công cụ quản trị, một dịch vụ khác hoặc import dữ liệu. Nếu chúng không tham gia cơ chế invalidation, kết quả cache có thể cũ đến khi hết hạn hoặc bị loại.

Hãy viết rõ hợp đồng:

| Câu hỏi | Ví dụ câu trả lời cần xác định |
| --- | --- |
| Dữ liệu cũ tối đa bao lâu được chấp nhận? | Theo yêu cầu của loại màn hình/nghiệp vụ |
| Ghi thành công làm cache nào mất hiệu lực? | Các truy vấn phụ thuộc dữ liệu vừa đổi |
| Rollback có làm lộ dữ liệu chưa commit không? | Kết quả chỉ được công bố theo ranh giới giao dịch đúng |
| Nhiều instance cùng chạy xử lý thế nào? | Phạm vi cache và cơ chế phối hợp đã chọn |
| Kích thước cache được giới hạn theo gì? | Entry, byte hoặc cơ chế dung lượng thực sự |

Không coi số entry nhỏ là bảo đảm bộ nhớ nhỏ: một entry có thể chứa toàn bộ đồ thị kết quả lớn.

### 4.3. Dữ liệu nào là ứng viên phù hợp?

Dữ liệu đọc nhiều, có đầu vào lặp, thay đổi có quy luật và cho phép một chính sách làm mới rõ ràng thường là ứng viên tốt. Ngược lại, truy vấn có rất nhiều tổ hợp bộ lọc ít lặp có thể tạo hit rate thấp và chiếm dung lượng cao.

Với trạng thái nghiệp vụ cần phản ánh ngay, tính đúng khi cập nhật quan trọng hơn việc tăng hit rate. Thiết kế cache theo hợp đồng của dữ liệu, không dùng một TTL chung cho mọi Mapper.

## 5. Plugin có thể thay đổi cả chi phí lẫn ngữ nghĩa

MyBatis cho phép plugin can thiệp vào các thành phần như `Executor`, `StatementHandler`, `ParameterHandler` và `ResultSetHandler` qua những method được hỗ trợ. Điều đó hữu ích cho quan sát hoặc hành vi dùng chung, nhưng điểm can thiệp quyết định phần nào được nhìn thấy và phần nào bị thay đổi.

### 5.1. Plugin phân trang không tự làm một truy vấn bất kỳ trở nên rẻ

Một plugin có thể thêm phân trang vật lý hoặc tạo câu count. Tuy nhiên:

- Câu dữ liệu vẫn có thể scan hoặc sort lượng lớn trước khi trả ít hàng.
- Câu count có thể đắt hơn câu lấy trang.
- JOIN collection có thể cần phân trang cha trước khi mở rộng các hàng con.
- Các trang sâu dùng offset lớn có thể có chi phí khác trang đầu.

Kiểm tra cả SQL dữ liệu và SQL count cuối cùng. Một plugin hoạt động đúng cú pháp chưa chứng minh số cha, thứ tự và collection trong response vẫn đúng.

### 5.2. SQL rewrite cần được đo sau khi rewrite

Một plugin tenant hoặc lọc logic có thể thêm điều kiện làm thay đổi selectivity và kế hoạch. SQL trong Mapper XML không còn đủ để giải thích truy vấn chạy thật.

Thu thập SQL cuối cùng và tham số bind theo vị trí, gồm giá trị plugin bổ sung. Kiểm tra lại parameter mapping, alias, schema và cache key theo thiết kế của plugin.

Khi nhiều plugin cùng tham gia, thứ tự thực thi có thể ảnh hưởng kết quả. Chẳng hạn, rewrite trước hay sau khi tạo câu count hoặc cache key không phải một chi tiết có thể bỏ qua.

### 5.3. Plugin quan sát cũng có chi phí

Ghép SQL literal, serialize toàn bộ parameter object, chụp stack trace hoặc ghi log đồng bộ ở mỗi query có thể làm phép đo chậm thêm. Đối tượng tham số hoặc kết quả lớn còn có thể tạo nhiều allocation.

Ưu tiên metrics có phạm vi và nhãn giới hạn; lấy mẫu hoặc bật chi tiết theo statement/thời gian khi cần. Ghi nguyên tham số vào metric label tạo cardinality rất lớn và có thể đưa dữ liệu nhạy cảm vào hệ thống quan sát.

## 6. Biết chính xác đồng hồ đang đo gì

Một số điểm quan sát có phạm vi khác nhau:

| Điểm đo | Phạm vi thường quan sát | Giới hạn cần nhớ |
| --- | --- | --- |
| Quanh service/API | Luồng nghiệp vụ, nhiều Mapper, xử lý khác | Không tách riêng database nếu chưa có số đo bổ sung |
| Quanh `Executor.query` | Có thể gồm cache, thực thi và mapping | Phụ thuộc điểm chặn, overload và chuỗi plugin |
| `StatementHandler.prepare` | Chuẩn bị statement | Chưa đo toàn bộ thực thi và đọc kết quả |
| `ParameterHandler.setParameters` | Đặt tham số | Không phải thời gian chạy SQL |
| `ResultSetHandler` | Xử lý kết quả, có thể gồm fetch và nested query | Không thuần là chi phí tạo DTO |
| Instrumentation JDBC | Thực thi JDBC ở mức được đo | Có thể chưa gồm việc đọc hết ResultSet và mapping |
| Kế hoạch/số đo database | Công việc ở server | Không gồm toàn bộ chi phí ứng dụng và mạng |

Nếu nested query được đo riêng đồng thời nằm trong thời gian truy vấn cha, cộng tất cả duration có thể đếm trùng. Cần hiểu quan hệ thời gian bao hàm khi tổng hợp theo request.

Tên metric nên phản ánh đúng phạm vi. Một số đo quanh Mapper không nên được gọi là thời gian database thuần nếu nó còn gồm mapping hoặc cache lookup.

## 7. Tạo baseline trước khi thêm lớp tối ưu

Baseline cần phản ánh đầy đủ ngữ nghĩa nhưng cho thấy chi phí đường truy vấn thực tế.

### 7.1. Thu thập SQL và bộ tham số đại diện

Với mỗi statement quan trọng, giữ:

```text
Statement id
SQL sau dynamic SQL và rewrite
Tham số theo vị trí, kiểu Java/JDBC và TypeHandler liên quan
Số hàng trả về và dữ liệu cần thiết cho response
Database/schema/profile đang chạy
```

Đầu vào đại diện cần có bộ lọc chọn lọc cao, bộ lọc phổ biến, danh sách khóa lớn và tenant có nhiều dữ liệu. Không chỉ chọn một id không tồn tại khiến mọi phương án đều trông nhanh.

### 7.2. Đo đường miss trong môi trường kiểm soát

Tạo tình huống không có kết quả cache liên quan hoặc dùng một cấu hình kiểm thử kiểm soát lớp cache đang đánh giá. Ghi rõ lớp nào được dùng và trạng thái dữ liệu/buffer database để lần so sánh sau có ý nghĩa.

Giữ các plugin bắt buộc về nghiệp vụ và phân quyền. Mục tiêu là thấy chi phí truy vấn hợp lệ của hệ thống.

### 7.3. Tách những số đo chính

| Số đo | Câu hỏi được giải đáp |
| --- | --- |
| Query count trong toàn luồng | Có N+1 hoặc câu count/nested query bị bỏ sót không? |
| Pool wait và connection usage | Chậm do thiếu connection hay do thực thi? |
| Thời gian database và plan | Scan/join/sort/lock nào chiếm chi phí? |
| Hàng, cột và byte dữ liệu | Có lấy thừa hoặc nhân hàng không? |
| Mapping/allocation | Dựng đồ thị hay parse dữ liệu có đắt không? |
| End-to-end p50/p95/p99 | Người dùng và đuôi độ trễ thực tế ra sao? |
| Lỗi/timeout dưới concurrency | Hệ thống có ổn khi tải tăng không? |

Dùng số hàng thực tế và ước lượng trong kế hoạch để phát hiện lệch cardinality khi database cung cấp thông tin đó. Khi dùng công cụ phân tích có thực thi câu lệnh, chọn dữ liệu và môi trường phù hợp với loại câu lệnh đang đo.

## 8. Sửa phần chi phí đã được chứng minh

Sau baseline, chọn thay đổi theo bằng chứng:

| Bằng chứng | Thay đổi đáng đánh giá |
| --- | --- |
| Nhiều truy vấn nhỏ theo từng cha | JOIN hoặc tải con theo tập khóa có giới hạn |
| JOIN nhiều collection làm số hàng tăng mạnh | Tách tải collection hoặc giảm đồ thị kết quả |
| Chỉ dùng ít cột nhưng SELECT toàn bộ | Projection rõ ràng, tránh parse dữ liệu không dùng |
| Database scan/sort lớn với bộ lọc phổ biến | Kiểm tra index, điều kiện lọc và cách phân trang |
| Câu count chiếm phần lớn thời gian | Xác định nhu cầu count, tách hoặc thay hợp đồng phù hợp |
| SQL nhanh nhưng Mapper chậm | Fetch, TypeHandler, resultMap, nested query hoặc allocation |
| Chờ connection cao | Thời gian giữ connection, transaction dài, concurrency và pool |
| Nhiều đầu vào lặp và dữ liệu cho phép làm mới | Cache có hợp đồng key/invalidation rõ ràng |

Index cần được lựa chọn bằng kế hoạch, workload và chi phí ghi; không phải mọi cột xuất hiện trong `WHERE` đều nên có một index riêng.

Một cache có thể là một phần của giải pháp ngay cả khi truy vấn đã được tối ưu. Điểm khác biệt là khi đó bạn biết nó giảm tải nào và hệ thống còn chịu được điều kiện miss nào.

## 9. Kiểm chứng cache trong cả điều kiện thuận lợi và bất lợi

Bộ kiểm tra nên gồm:

1. **Cache miss:** độ trễ và tải database vẫn trong giới hạn đã thiết kế.
2. **Cache hit:** kết quả đúng, chi phí tra cứu/deserialize/bộ nhớ phù hợp.
3. **Hết hạn:** nhiều request cùng đến không gây tải vượt khả năng dự kiến.
4. **Ghi và rollback:** invalidation/công bố kết quả theo đúng ranh giới giao dịch.
5. **Tenant và quyền khác nhau:** các kết quả cần tách biệt không dùng chung sai key.
6. **Nhiều tổ hợp tham số:** dung lượng và hit rate không bị đánh giá từ vài khóa nóng.
7. **Cache chậm hoặc không khả dụng:** đường xử lý được thiết kế, lỗi không tạo vòng khuếch đại tải.

Nếu fallback của cache là truy vấn trực tiếp database, cần biết database có chịu được lưu lượng đó không. Retry thiếu giới hạn có thể làm tải tăng đúng lúc database đã chậm.

Giới hạn concurrency hoặc gộp tải cho cùng khóa là biện pháp vận hành cần cân nhắc theo hệ thống; chúng không thay thế việc giảm chi phí mỗi lần miss.

## 10. Kiểm chứng plugin bằng cả SQL và dữ liệu trả về

Một plugin được thêm hoặc thay cấu hình cần có bằng chứng:

| Kiểm tra | Mục tiêu |
| --- | --- |
| SQL trước/sau ở một số trường hợp đại diện | Biết chính xác rewrite nào xảy ra |
| Tham số theo vị trí sau rewrite | Phát hiện bind thiếu, lệch hoặc sai kiểu |
| Phân trang và thứ tự | Không mất/lặp cha hoặc cắt collection |
| SQL count | Đúng đại lượng nghiệp vụ đang đếm |
| Cache hit/miss với plugin | Key vẫn phân biệt kết quả đúng |
| Chuỗi nhiều plugin | Hành vi ổn với thứ tự đang cấu hình |
| Độ trễ/allocation của plugin | Quan sát không trở thành phần chi phí chính |
| Các datasource/dialect được hỗ trợ | Không suy ra đúng ở môi trường khác chỉ từ một bài test |

Với plugin quan sát, xác minh đồng hồ đo đúng phạm vi và không vô tình kích hoạt lazy load bằng cách gọi `toString()` hoặc serialize object. Công cụ quan sát làm phát sinh truy vấn mới có thể khiến phép đo sai ngay từ đầu.

## 11. Tình huống thực tế: trang order nhanh khi ấm, chậm khi mới triển khai

**Hiện trạng:** trang đầu thường nhanh sau vài lần gọi. Sau triển khai hoặc khi đổi bộ lọc, API chậm và database có nhiều truy vấn nhỏ.

**Đo trước:**

- Có một truy vấn lấy 50 order.
- Serializer truy cập collection lazy của cả 50 order.
- Mỗi collection phát sinh một nested select khi chưa có cache.
- Response chỉ cần số item và tổng quantity.

**Nguyên nhân được chứng minh:** luồng đang lấy và dựng dữ liệu chi tiết không cần thiết, kèm nhiều round trip. Cache làm một số lần gọi lặp bớt truy vấn nhưng không xử lý cấu trúc đó.

**Thay đổi có thể đánh giá:** tạo projection tổng hợp đúng nhu cầu hoặc lấy các giá trị tổng hợp theo tập order id có giới hạn. Giữ phân trang order và điều kiện tenant chính xác.

**Đo lại:** so query count, đường miss, dữ liệu trả về, số hàng/byte và toàn bộ thời gian serialize. Khi đường truy vấn đã có chi phí phù hợp, đánh giá thêm cache nếu mức lặp của dữ liệu và yêu cầu làm mới cho phép.

Ví dụ này không có nghĩa mọi nested select đều phải bỏ. Nó cho thấy lựa chọn cần dựa trên việc response thực sự sử dụng dữ liệu nào và chi phí đã được quan sát.

## 12. Hồ sơ quyết định trước khi chấp nhận thay đổi

Một ghi nhận ngắn nhưng đủ review có thể gồm:

```text
Vấn đề:
  Luồng và điều kiện nào không đạt mục tiêu?

Bằng chứng:
  SQL/params đại diện, query count, plan và phạm vi thời gian.

Thay đổi:
  Sửa truy vấn, mapping, plugin hoặc cache nào?

Tính đúng:
  Phân trang, tenant/quyền, null, thứ tự và giao dịch.

Kết quả:
  Trước/sau ở hit, miss và concurrency đại diện.

Giới hạn:
  Dữ liệu, tải hoặc trường hợp chưa được phép đo bao phủ.
```

Không cần tạo tài liệu dài cho một sửa đổi nhỏ. Điều cần có là reviewer biết truy vấn nào đã được đo, thay đổi cải thiện phần chi phí nào và hệ thống xử lý ra sao khi cache không giúp được.

Cache và plugin phát huy giá trị khi phục vụ một mục tiêu đã xác định và có phép đo đi kèm. Đường truy vấn hợp lệ vẫn phải được hiểu, có giới hạn tài nguyên phù hợp và giữ đúng kết quả trong những điều kiện thực tế mà hệ thống sẽ gặp.
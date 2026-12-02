# Kiểm chứng tính tương thích và chi phí của thành phần mở rộng

Một thành phần mở rộng MyBatis có thể chạy đúng với một mapper đơn giản nhưng lỗi khi gặp SQL động, cache, batch, nhiều plugin hoặc một phiên bản JDBC driver khác. Nó cũng có thể giữ đúng kết quả nhưng làm tăng đáng kể độ trễ, cấp phát bộ nhớ hoặc số truy vấn xuống database.

Vì vậy, quyết định đưa extension vào ứng dụng cần hai nhóm bằng chứng: **hành vi còn đúng trong phạm vi hỗ trợ** và **chi phí nằm trong ngân sách chấp nhận được**. Việc ứng dụng khởi động thành công hay một truy vấn thử nghiệm trả đúng chưa đủ để kết luận cả hai.

Bài này xây dựng cách kiểm chứng cho plugin `Interceptor`, `TypeHandler`, `ObjectFactory` và những điểm mở rộng liên quan trong ứng dụng dùng MyBatis để viết SQL, ánh xạ kết quả và quản lý các luồng truy cập dữ liệu Java.

## 1. Xác định thành phần đang mở rộng điều gì

Trước khi viết kiểm thử hoặc benchmark, ghi rõ hợp đồng của extension:

| Thành phần | Hợp đồng cần giữ hoặc thay đổi có chủ đích |
|---|---|
| `Interceptor` quan sát | Kết quả, ngoại lệ, số lần thực thi và giao dịch giữ nguyên; bổ sung log/metric |
| `Interceptor` biến đổi SQL | SQL và tham số thay đổi theo chính sách; cache, phân trang và mapping vẫn nhất quán |
| `TypeHandler` | Chuyển đổi giá trị Java/JDBC đúng với null, miền giá trị và phương ngữ hỗ trợ |
| `ObjectFactory` | Tạo đúng kiểu, constructor và collection; không chia sẻ nhầm đối tượng mutable |
| `ObjectWrapperFactory` | Truy cập thuộc tính, collection và kiểu dữ liệu đặc biệt đúng theo hợp đồng |
| `LanguageDriver` | Tạo SQL và binding đúng cho các hình thức khai báo được hỗ trợ |
| Cache tùy biến | Lưu, lấy và invalidation đúng phạm vi; không rò dữ liệu giữa những ngữ cảnh cần tách |

Không dùng cùng một tiêu chí “kết quả phải y hệt khi tắt extension” cho mọi loại. Một plugin tenant được thiết kế để thu hẹp dữ liệu, còn một plugin đo thời gian được thiết kế để giữ nguyên dữ liệu.

Điểm so sánh phải diễn đạt được bằng hành vi cụ thể. Ví dụ:

```text
Plugin quan sát:
  Cùng tham số -> cùng kết quả và cùng tác động ghi.

Plugin tenant:
  Trả đúng các hàng của tenant hiện tại;
  tenant khác không xuất hiện, kể cả khi cache được tái sử dụng.

TypeHandler tiền tệ:
  Ghi rồi đọc giữ đúng đơn vị, độ chính xác và quy tắc null đã quy định.
```

## 2. Tính tương thích có nhiều lớp

### 2.1. Tương thích API và khởi tạo

Extension có biên dịch và được nạp đúng không? Những phương thức mà nó dùng còn tồn tại với chữ ký phù hợp không? Các class và cấu hình cần thiết có mặt trong runtime không?

Ví dụ, plugin khai báo sai kiểu tham số trong `@Signature` có thể lỗi khi tạo proxy. Extension dùng một trường nội bộ qua reflection có thể gặp lỗi khi cấu trúc lớp hoặc quyền truy cập thay đổi.

### 2.2. Tương thích hành vi

Biên dịch thành công không chứng minh ánh xạ, transaction và cache giữ đúng nghĩa. Một thay đổi nhỏ trong thời điểm tạo `BoundSql` hoặc đường gọi nội bộ có thể làm plugin chạy thiếu, chạy lặp hoặc thấy dữ liệu ở giai đoạn khác.

### 2.3. Tương thích giữa các thành phần

Extension còn phối hợp với plugin khác, mapper đã có, logging, datasource, transaction manager và thư viện tích hợp. Hai extension chạy riêng đúng có thể sai khi dùng chung vì thứ tự hoặc giả định về dữ liệu trung gian.

### 2.4. Tương thích vận hành

Một extension còn cần hoạt động ổn định dưới tải, khi có lỗi, khi connection pool gần đầy và khi ứng dụng chạy lâu. Không rò `ThreadLocal`, giữ connection hoặc tích lũy bộ nhớ không giới hạn là những phần của hợp đồng vận hành.

## 3. Lập ma trận hỗ trợ trước khi kiểm chứng

Ghi rõ các trục mà ứng dụng thật sự sử dụng:

| Trục | Những giá trị cần cân nhắc |
|---|---|
| Java | Phiên bản chạy, quy tắc module/reflection và cơ chế proxy liên quan |
| MyBatis | Phiên bản đang chạy và phiên bản dự kiến nâng cấp |
| Integration | MyBatis-Spring, Spring Boot và cách tạo `SqlSessionFactory` |
| JDBC driver | Driver và phiên bản được triển khai |
| Database | Vendor, phiên bản và các tính năng SQL thực sự dùng |
| Executor | `SIMPLE`, `REUSE`, `BATCH` nếu ứng dụng sử dụng |
| Dạng truy vấn | SQL tĩnh, SQL động, mapper XML, annotation hoặc language driver tùy biến |
| Dạng kết quả | Scalar, DTO, constructor mapping, nested mapping, cursor |
| Cache | Không cache theo đường thử nghiệm, local cache, cache cấp namespace nếu có |
| Chuỗi extension | Từng extension riêng và các tổ hợp thực tế |
| Cấu trúc ứng dụng | Một hay nhiều datasource/factory, có quản lý giao dịch Spring hay không |

Không nhất thiết chạy tích Descartes của mọi giá trị. Chọn các tổ hợp triển khai thật và những tổ hợp có rủi ro tương tác cao.

Ví dụ, nếu plugin thay SQL phân trang và ứng dụng dùng hai vendor, hãy chạy trên cả hai vendor với SQL động và cache mà ứng dụng hỗ trợ. Một database giả lập chỉ đủ cho những kiểm tra không phụ thuộc cú pháp hoặc hành vi riêng của vendor; nó không chứng minh phân trang đúng trên database đích.

Kết luận phải gắn với phạm vi đã kiểm chứng, chẳng hạn “đã kiểm chứng với hai cấu hình triển khai A và B”, thay vì “tương thích mọi MyBatis và mọi database”.

## 4. Tạo đường chuẩn có thể so sánh

Đường chuẩn là cấu hình không có extension, hoặc một cách triển khai trực tiếp có hành vi tương đương và đã được xác định là đúng.

Với plugin quan sát, có thể chạy cùng mapper khi tắt và bật plugin. Với plugin biến đổi SQL, mapper không có điều kiện tenant không phải đường chuẩn đúng về nghiệp vụ. Có thể dùng một mapper tham chiếu viết tường minh điều kiện tenant để đối chiếu.

Chuẩn bị dữ liệu đủ phân biệt lỗi:

- Có hàng khớp và không khớp điều kiện.
- Có `null`, chuỗi rỗng nếu database phân biệt, Unicode và giá trị biên.
- Có nhiều tenant hoặc nhóm quyền nếu extension xử lý phạm vi dữ liệu.
- Có quan hệ một-nhiều với parent lặp qua nhiều hàng join.
- Có đủ dữ liệu để kiểm tra nhiều trang và trường hợp trang rỗng.

Nếu so sánh danh sách theo vị trí, SQL cần có `ORDER BY` phù hợp. Nếu thứ tự không thuộc hợp đồng, đối chiếu theo khóa và nội dung thay vì coi thứ tự trả tự nhiên là ổn định.

Dữ liệu thử nghiệm quá đồng nhất có thể che lỗi. Hai tenant đều có cùng tên đơn hàng sẽ khó giúp phát hiện rò cache hơn hai tenant có nội dung khác nhau và khóa nghiệp vụ được thiết kế để kiểm tra tình huống dễ nhầm.

## 5. Kiểm thử contract ở mức đơn vị

Mức này kiểm tra phần logic có thể tách riêng mà không cần database:

| Extension | Những kiểm tra có giá trị |
|---|---|
| Interceptor quan sát | `proceed` đúng một lần, trả nguyên kết quả, không nuốt ngoại lệ |
| Bộ lọc statement | Khớp đúng namespace/ID, không khớp nhầm prefix gần giống |
| TypeHandler | Quy tắc chuyển đổi, miền giá trị, xử lý null và dữ liệu không hợp lệ |
| ObjectFactory | Constructor rỗng/có tham số, đúng kiểu, instance độc lập, giữ collection mặc định |
| Bộ biến đổi SQL | Những cấu trúc SQL được hỗ trợ và những trường hợp bị từ chối rõ ràng |
| Cấu hình extension | Giá trị hợp lệ, giá trị thiếu, giá trị vượt miền và thông báo lỗi |

Đối với `ObjectFactory`, đừng chỉ kiểm tra `create(type)` rồi bỏ qua overload có `constructorArgTypes` và `constructorArgs`. Một factory mất constructor arguments có thể chỉ hỏng khi mapper chuyển sang DTO bất biến.

Đối với `TypeHandler` dùng các phương thức JDBC trả kiểu nguyên thủy, kiểm tra cách nhận biết SQL `NULL` theo contract JDBC. Giá trị `0` không tự phân biệt được với `NULL` sau một lần đọc kiểu số nếu không có logic phù hợp.

Mock hữu ích để xác nhận tương tác, nhưng một mock `PreparedStatement` dễ chấp nhận những hành vi mà driver thật xử lý khác. Kiểm thử đơn vị không thay thế kiểm thử với database.

## 6. Kiểm thử tích hợp phải dùng luồng MyBatis thật

Tạo `SqlSessionFactory`, mapper và schema kiểm thử theo cấu hình gần với triển khai thật. Kiểm tra kết quả cuối và tác động lên database.

Một danh sách kiểm chứng cơ bản gồm:

1. Truy vấn một hàng, nhiều hàng và không có hàng.
2. Insert/update/delete cùng số hàng tác động theo contract ứng dụng.
3. SQL động với nhiều nhánh điều kiện, `foreach`, `bind` và giá trị null.
4. Ánh xạ TypeHandler và constructor cùng những DTO thực tế.
5. Lỗi SQL hoặc lỗi chuyển đổi dữ liệu truyền đúng ra ngoài.
6. Commit và rollback giữ đúng trạng thái dữ liệu.
7. Extension chỉ được đăng ký trong đúng factory và phạm vi statement.

Nếu extension được bật bằng Spring Boot, cần có ít nhất một đường kiểm tra dùng chính cách đăng ký đó. Việc thêm extension thủ công vào `Configuration` trong test không chứng minh bean hoặc cấu hình XML của ứng dụng đã được nạp đúng.

Cũng cần kiểm tra số instance và danh sách interceptor thực tế. Đăng ký cùng plugin qua cả bean và XML có thể làm xử lý chạy hai lần dù từng cơ chế riêng đều hợp lệ.

## 7. Kiểm chứng tính nhất quán của SQL, tham số và cache

Một plugin biến đổi SQL cần giữ các thành phần liên quan cùng nghĩa:

```text
SQL cuối
  + thứ tự placeholder
  + ParameterMapping
  + giá trị tham số
  + additional parameters
  + RowBounds/phân trang
  + khóa cache liên quan
  -> cùng biểu diễn một truy vấn nghiệp vụ
```

Các kiểm tra cụ thể:

| Tình huống | Lỗi muốn phát hiện |
|---|---|
| `foreach` tạo nhiều tham số | Bỏ mất additional parameters khi tạo `BoundSql` mới |
| Nhánh điều kiện thay đổi số placeholder | Mapping tham số lệch vị trí |
| Cùng query nhưng tenant khác | Cache key không phân biệt đúng phạm vi dữ liệu |
| Cùng query nhưng trang khác | Kết quả cache hoặc phân trang không nhất quán |
| Query đếm đi kèm phân trang | Tổng số hàng không dùng cùng điều kiện với query dữ liệu |
| SQL có subquery, CTE hoặc UNION nếu hỗ trợ | Biến đổi dựa vào thay chuỗi sai cấu trúc |

Một chuỗi kiểm thử tenant có thể có ý nghĩa như sau:

```text
Session phù hợp với kịch bản:
  Đọc đơn hàng của tenant A.
  Kết thúc session/giao dịch theo cơ chế cache đang kiểm tra.
  Đọc cùng khóa truy vấn nghiệp vụ của tenant B.
  Đối chiếu dữ liệu với mapper tham chiếu có điều kiện tenant tường minh.
  Đọc lại tenant A để kiểm tra kết quả vẫn đúng.
```

Cần chủ động tạo điều kiện cho loại cache đang thử được sử dụng. Kiểm tra local cache thường cần những lời gọi trong phạm vi session phù hợp; kiểm tra cache cấp namespace cần các điều kiện đăng ký, commit và phạm vi sử dụng đúng với cơ chế đó.

Nhìn log thấy SQL đã có điều kiện tenant chưa chứng minh cache đúng. Một cache hit có thể trả kết quả mà không đi xuống JDBC.

## 8. Cache, batch, reuse và cursor cần kịch bản riêng

### 8.1. Cache

Plugin tại `Executor.query` có thể chạy khi kết quả đến từ cache. Plugin tại `StatementHandler.prepare` có thể không chạy trong cùng lần gọi đó.

Do đó, xác nhận plugin có chạy và xác nhận database có nhận SQL là hai phép quan sát khác nhau. Metric phải dùng tên phản ánh đúng tầng được đo.

### 8.2. Batch

Một lời gọi mapper ghi với executor batch có thể mới xếp thao tác vào batch. Lỗi database và số hàng tác động thực tế có thể chỉ được biết khi flush.

Kiểm thử cần có bước flush và ranh giới giao dịch thích hợp, không dừng ở việc mapper trả bình thường. Cũng cần kiểm tra batch nhiều statement, dữ liệu gây lỗi ở giữa và hành vi rollback theo cấu hình thực tế.

### 8.3. Statement reuse

Với statement tái sử dụng, số lần prepare không bằng số lần execute. Extension gắn trạng thái ở bước prepare phải chứng minh trạng thái đó không bị dùng sai cho các lần bind hoặc thực thi sau.

### 8.4. Cursor và dữ liệu lớn

Thời gian tạo cursor không bao gồm toàn bộ thời gian đọc hết dữ liệu. Kiểm tra cả việc tiêu thụ, đóng cursor và xử lý lỗi trong quá trình duyệt.

Một extension chuyển toàn bộ kết quả thành list để ghi log có thể làm mất lợi ích streaming và làm tăng mạnh bộ nhớ. Kiểm thử với lượng dữ liệu đủ lớn để phát hiện thay đổi này.

## 9. Kiểm chứng giao dịch bằng trạng thái đã hoàn tất

Một test được bọc trong giao dịch tự rollback tiện cho cô lập dữ liệu, nhưng không luôn kiểm tra được hành vi commit thật.

Các trường hợp cần phân biệt:

| Điểm quan sát | Chứng minh được điều gì? |
|---|---|
| Mapper trả bình thường | Đường lời gọi đó chưa ném lỗi tại thời điểm trả |
| Batch flush thành công | Các thao tác được flush đã qua bước đó thành công |
| Commit thành công | Giao dịch đã vượt qua bước commit theo môi trường chạy |
| Đọc lại bằng phạm vi phù hợp sau commit | Dữ liệu bền vững đúng như kỳ vọng |
| Rollback rồi đọc lại | Các thay đổi không được giữ ngoài ý định |

Một plugin audit không được tự commit connection chỉ vì đã ghi log thành công. Một TypeHandler cũng không nên mở giao dịch phụ để bổ sung giá trị.

Nếu extension gọi mapper khác trong quá trình xử lý, kiểm tra thêm đệ quy, giao dịch lồng, khóa và lỗi phát sinh từ đường phụ. Những tác động đó thuộc hợp đồng của extension, không phải chi tiết có thể bỏ qua vì chúng được gọi là “audit”.

## 10. Kiểm chứng chuỗi nhiều plugin

MyBatis bọc các plugin theo danh sách đăng ký. Khi các plugin dùng cơ chế bọc chuẩn và cùng chặn một phương thức, plugin đăng ký sau đứng ngoài cùng và chạy phần trước đầu tiên.

Ví dụ:

```text
Đăng ký: A, B

B.before
  A.before
    target
  A.after
B.after
```

Nhưng quy tắc này không đủ để suy thứ tự toàn bộ luồng khi A chặn `Executor.query`, còn B chặn `StatementHandler.prepare`. Đó là hai đối tượng và hai giai đoạn khác nhau.

Khi kiểm tra tổ hợp, ghi sự kiện có statement ID và correlation ID, rồi đối chiếu:

- Plugin nào thấy SQL trước và sau biến đổi?
- Plugin đo thời gian bao phần xử lý nào?
- Nếu một plugin từ chối lời gọi, các plugin bên trong có bị bỏ qua đúng không?
- Nếu một plugin ném lỗi, `finally` và ngữ cảnh của các lớp ngoài được xử lý ra sao?
- Query phụ do extension tạo có đi lại qua chuỗi và gây lặp không?

Đừng chỉ thử mọi hoán vị rồi chọn tổ hợp “không lỗi”. Thứ tự cần xuất phát từ quan hệ dữ liệu và hợp đồng đã xác định, sau đó được kiểm chứng bằng kết quả cuối.

## 11. Kiểm tra đồng thời và vòng đời tài nguyên

Extension thường là đối tượng dùng chung trong cấu hình. Những field như `currentStatement`, `currentTenant`, `startTime` hoặc `currentConnection` dễ tạo dữ liệu lẫn giữa các thread.

Kịch bản đồng thời có giá trị cần dùng các đầu vào đủ khác nhau:

```text
Thread 1: tenant A, statement X, kết quả A-X
Thread 2: tenant B, statement X, kết quả B-X
Thread 3: tenant A, statement Y, kết quả A-Y
```

Đối chiếu kết quả, ngữ cảnh log và các tài nguyên sau khi hoàn tất. Nếu dùng `ThreadLocal`, kiểm tra cả lời gọi lồng và việc thread được tái sử dụng sau một lời gọi lỗi.

Các dấu hiệu cần theo dõi trong chạy kéo dài:

- Connection không được trả về pool.
- Cursor hoặc statement còn mở ngoài vòng đời dự kiến.
- Map/cache nội bộ tăng không giới hạn theo statement hay tham số.
- Hàng đợi log/metric tăng nhanh hơn khả năng tiêu thụ.
- Thread chờ một khóa chung trong extension.
- Đối tượng request bị giữ lại qua field, callback hoặc thread-local.

Tăng heap hoặc pool chỉ có thể che triệu chứng trong một thời gian. Cần xác định thành phần nào giữ tài nguyên và hợp đồng đóng/xóa của nó.

## 12. Xác định “chi phí” cần đo

Chi phí extension có thể xuất hiện ở nhiều nơi:

| Nhóm chỉ số | Ví dụ |
|---|---|
| Độ trễ | Thời gian mapper/service, p50, p95, p99 |
| Năng lực xử lý | Số thao tác hoàn tất mỗi giây ở tải xác định |
| CPU | Parse SQL, reflection, chuyển đổi dữ liệu, tạo log |
| Bộ nhớ | Cấp phát mỗi thao tác, heap giữ lại, áp lực GC |
| Database | Số query, số hàng đọc, query plan, thời gian server |
| Pool/kết nối | Thời gian đợi connection, số kết nối bận |
| I/O phụ | Dung lượng log, network cho metric hoặc audit |
| Độ phức tạp vận hành | Khả năng chẩn đoán, cấu hình và xử lý lỗi |

Không chỉ đo thời gian trong `intercept`. Một plugin có thể giảm thời gian tự xử lý nhưng tạo thêm query đếm hoặc audit ở nơi khác. Tổng chi phí phải bao gồm tác động đó.

Tương tự, một TypeHandler nhanh với một giá trị nhỏ có thể cấp phát nhiều khi đọc hàng triệu giá trị JSON. Phải đo ở kích thước và số lượng phù hợp tải thực tế.

## 13. Tách phép đo nhỏ và phép đo toàn luồng

### 13.1. Phép đo nhỏ

Dùng phép đo tập trung để trả lời một câu hỏi hẹp, như:

- Chuyển đổi một giá trị mất bao nhiêu CPU và cấp phát?
- Parse SQL ở những kích thước hỗ trợ có chi phí ra sao?
- Tạo DTO bằng factory tùy biến khác factory mặc định thế nào?

Một công cụ benchmark phù hợp cho JVM giúp kiểm soát warmup, nhiều lượt đo và những tối ưu như loại bỏ công việc không được sử dụng. Không đo bằng một vòng lặp ngắn duy nhất rồi chia thời gian.

Kết quả phải được tiêu thụ để tránh công việc bị tối ưu bỏ. Đồng thời, tránh đưa việc chuẩn bị dữ liệu lớn, in console hoặc khởi tạo ứng dụng vào đoạn đo nếu câu hỏi chỉ liên quan đến một phép chuyển đổi.

### 13.2. Phép đo toàn luồng

Dùng database và integration thật để đo mapper hoặc service trong các kịch bản đọc/ghi, cache, giao dịch và đồng thời phù hợp.

Phép đo này cho biết tác động cuối cùng, nhưng khó tách nguyên nhân hơn. Kết hợp nó với profile và phép đo nhỏ khi cần giải thích tại sao chi phí tăng.

Kết quả phép đo nhỏ không thay thế phép đo toàn luồng. Ngược lại, một query chậm do database có thể che chi phí extension, khiến phép đo toàn luồng không đủ nhạy để phát hiện vấn đề CPU hoặc cấp phát.

## 14. Thiết kế so sánh bật/tắt có kiểm soát

Một quy trình thực hành:

1. Cố định phiên bản ứng dụng, schema, dữ liệu, database, driver và cấu hình pool.
2. Chuẩn bị đường chuẩn và đường bật extension có cùng hành vi nghiệp vụ.
3. Warmup để JVM, pool và những cache liên quan đạt trạng thái theo kịch bản đo.
4. Đo nhiều lượt, giữ cùng mức tải và cùng cách tiêu thụ kết quả.
5. Đổi thứ tự chạy hoặc xen kẽ các lượt để giảm ảnh hưởng của trôi trạng thái môi trường.
6. Ghi cả độ trễ, throughput, lỗi và chỉ số tài nguyên liên quan.
7. Xem phân bố giữa các lượt, không chỉ một giá trị trung bình.

Phải nói rõ đo cache nóng hay lạnh, dữ liệu đã nằm trong cache database hay chưa và chi phí khởi động có nằm trong phép đo không.

Với thao tác ghi, khôi phục dữ liệu hoặc dùng tập dữ liệu tương đương giữa các lượt. Nếu lượt sau ghi vào một bảng lớn hơn đáng kể hoặc gặp khóa khác, chênh lệch không chỉ do extension.

Không bật log debug ở đường baseline rồi tắt ở đường extension hoặc ngược lại, trừ khi đó chính là biến đang muốn đo. Đích ghi log và mức backpressure cũng ảnh hưởng kết quả.

Nếu chạy hai phương án đồng thời trên cùng database hoặc cùng tài nguyên giới hạn, chúng có thể gây nhiễu cho nhau. Khi chọn thiết kế đó, cần hiểu và ghi rõ ảnh hưởng chia sẻ tài nguyên.

## 15. Đọc số đo bằng cả chênh lệch tuyệt đối và tương đối

Với một chỉ số độ trễ được tính theo cùng cách:

```text
Chênh lệch tuyệt đối = giá trị khi bật - giá trị đường chuẩn

Chênh lệch tương đối (%)
  = chênh lệch tuyệt đối / giá trị đường chuẩn × 100
```

Ví dụ minh họa, không phải số đo của MyBatis:

| Kịch bản | Đường chuẩn | Bật extension | Chênh lệch |
|---|---:|---:|---:|
| Query ngắn, p50 | 2,0 ms | 2,3 ms | +0,3 ms; +15% |
| Query dài, p50 | 200,0 ms | 200,3 ms | +0,3 ms; +0,15% |
| Query ngắn, p95 | 5,0 ms | 6,0 ms | +1,0 ms; +20% |

Chỉ nhìn phần trăm có thể làm chi phí nhỏ trông quá lớn hoặc khiến chi phí cộng dồn bị xem nhẹ. Chỉ nhìn trung bình lại có thể bỏ qua suy giảm ở đuôi phân bố.

Chênh lệch giữa hai p95 là chênh lệch giữa hai phân bố đã đo, không tự chứng minh “mỗi request chịu thêm đúng 1 ms”. Cần nhiều lượt và thông tin biến thiên để đánh giá chênh lệch có ổn định hay chỉ nằm trong nhiễu môi trường.

Cũng cần đọc throughput và mức tải. Một phương án có độ trễ ổn định vì đang xử lý ít yêu cầu thành công hơn không phải là bằng chứng hiệu năng tương đương.

## 16. Những nguồn chi phí thường bị bỏ sót

### 16.1. Chuẩn bị log dù log không được ghi

Nối chuỗi SQL và serialize toàn bộ tham số có thể đã tốn chi phí trước khi thư viện logging quyết định bỏ thông điệp. Kiểm tra cơ chế lazy logging hoặc điều kiện mức log phù hợp.

Dữ liệu lớn và thông tin nhạy cảm cũng làm log trở thành vấn đề về I/O và kiểm soát dữ liệu. Chỉ ghi những trường cần cho mục tiêu quan sát.

### 16.2. Parse SQL lặp lại

Parse cùng cấu trúc SQL ở mọi invocation có thể làm tăng CPU. Nếu cache kết quả parse, cần thiết kế khóa đúng và giới hạn kích thước; một cache không giới hạn theo SQL động có thể đổi chi phí CPU thành rò bộ nhớ.

### 16.3. Khóa chung và metric có độ phân biệt quá cao

Một khóa đồng bộ toàn cục trong plugin có thể hạn chế đồng thời. Metric gắn nhãn theo từng giá trị tham số hoặc ID người dùng có thể tạo quá nhiều chuỗi thời gian.

Đo dưới tải đồng thời mới giúp thấy những vấn đề này; benchmark một thread dễ bỏ qua.

### 16.4. Materialize kết quả và query phụ

Đọc hết cursor để log, sao chép toàn bộ list hoặc truy vấn bổ sung cho mỗi hàng đều có thể đắt hơn chính lời gọi hook.

Đếm số query, số hàng và lượng cấp phát để phân biệt chi phí xử lý extension với chi phí do extension thay đổi kế hoạch truy cập dữ liệu.

## 17. Tiêu chí chấp nhận phải được đặt trước

Tách tiêu chí đúng/sai và ngân sách chi phí:

```text
Hành vi bắt buộc:
- Không rò dữ liệu giữa tenant.
- Không làm thay đổi rollback ngoài thiết kế.
- Không làm mất constructor arguments hoặc tham số SQL động.
- Không phát sinh thực thi ghi lặp ngoài chủ ý.

Ngân sách hiệu năng:
- Có giới hạn độ trễ và throughput theo tải mục tiêu.
- Có giới hạn cấp phát, heap giữ lại và số query phụ nếu liên quan.
- Có điều kiện rõ khi đích ghi log/metric chậm hoặc lỗi.
```

Các con số cụ thể phải lấy từ yêu cầu ứng dụng và đường chuẩn, không sao chép một ngưỡng phần trăm chung cho mọi hệ thống.

Lỗi đúng đắn nghiêm trọng như sai tenant hoặc sai giao dịch không được chấp nhận chỉ vì hiệu năng tốt. Ngược lại, một extension đúng chức năng vẫn cần được tối ưu hoặc thu hẹp phạm vi nếu vượt ngân sách tài nguyên.

Với một plugin quan sát, có thể cân nhắc sampling hoặc giảm dữ liệu ghi nhận nếu vẫn đáp ứng mục tiêu quan sát. Với một chính sách bắt buộc như tenant, không bỏ qua ngẫu nhiên xử lý để đạt benchmark.

## 18. Nâng cấp phiên bản bằng một tập hồi quy có chủ đích

Khi nâng MyBatis, driver, Java hoặc integration, chạy lại những đường có quan hệ với extension:

1. Nạp cấu hình và xác nhận extension được đăng ký đúng.
2. Chạy kiểm thử contract và mapper trọng yếu.
3. Chạy các tình huống SQL động, cache, batch, constructor hoặc cursor mà extension chạm tới.
4. Kiểm tra tổ hợp plugin và thứ tự thực tế.
5. Chạy lại những phép đo đại diện bằng cùng phương pháp.

Ưu tiên kiểm tra những thành phần dựa vào reflection trên cấu trúc nội bộ hoặc giả định về đường gọi giữa các overload. Những phụ thuộc đó có thể ít được bảo vệ hơn API công khai mà ứng dụng dùng trực tiếp.

Một lỗi không xuất hiện ở startup có thể chỉ phát sinh khi nhánh SQL động hiếm gặp được chọn. Vì vậy, test smoke cần đi kèm những kịch bản rủi ro đã được nhận diện.

Nếu extension dùng thư viện bên ngoài, lưu cả phiên bản extension và các phụ thuộc liên quan trong bằng chứng kiểm chứng. Kết luận của một tổ hợp phiên bản không tự chuyển sang tổ hợp mới.

## 19. Ghi kết quả để người khác có thể đánh giá

Một báo cáo gọn nhưng đủ dùng có thể theo cấu trúc:

| Mục | Nội dung cần có |
|---|---|
| Phạm vi | Extension làm gì, statement/kiểu dữ liệu/factory nào được áp dụng |
| Môi trường | Java, MyBatis, integration, driver, database và cấu hình quan trọng |
| Hành vi | Những contract đã kiểm tra, kết quả và giới hạn chưa bao phủ |
| Dữ liệu/tải | Kích thước dữ liệu, phân bố tham số, đồng thời, cache nóng/lạnh |
| Phương pháp đo | Warmup, số lượt, thời lượng, cách thu thập và tiêu thụ kết quả |
| Số đo | Phân bố độ trễ, throughput, lỗi, CPU/bộ nhớ/query count phù hợp |
| So sánh | Chênh lệch với đường chuẩn và biến thiên giữa các lượt |
| Quyết định | Đạt hay chưa đạt tiêu chí nào; rủi ro hoặc giới hạn còn lại |

Không ghi “không có overhead” chỉ vì một phép đo không phát hiện được chênh lệch. Cách diễn đạt chính xác hơn là chênh lệch chưa vượt mức biến thiên quan sát được trong kịch bản đo đã mô tả.

Cũng không coi một lần benchmark trên laptop là cam kết cho môi trường triển khai. Nó có thể giúp phát hiện hồi quy rõ, còn quyết định tải thực tế cần bằng chứng phù hợp với môi trường và mục tiêu vận hành.

## 20. Chẩn đoán theo triệu chứng

| Triệu chứng | Hướng kiểm tra trước |
|---|---|
| Khởi động được nhưng một mapper lỗi | Signature, overload, constructor hoặc nhánh SQL động chưa được thử |
| Chỉ sai khi cache bật | Thời điểm biến đổi, khóa cache và phạm vi dữ liệu |
| Chỉ sai khi dùng batch | Flush/commit, giá trị trả về sớm và trạng thái qua nhiều thao tác |
| Chỉ sai khi nhiều plugin | Thứ tự, query phụ, mutation dữ liệu trung gian và đệ quy |
| Latency tăng nhưng CPU thấp | Đợi connection, I/O log, query phụ hoặc khóa database |
| CPU và cấp phát tăng | Parse SQL, serialize tham số, reflection hoặc sao chép kết quả |
| p99 xấu khi tăng đồng thời | Khóa chung, hàng đợi, pool và GC |
| Heap tăng theo thời gian | Cache nội bộ không giới hạn, ThreadLocal hoặc giữ kết quả/request |
| Benchmark dao động lớn | Warmup, trạng thái cache, dữ liệu thay đổi hoặc tài nguyên chia sẻ |

Bắt đầu từ một kịch bản tái hiện được, kiểm tra dữ liệu đúng trước rồi mới tối ưu. Tối ưu một extension đang sai contract có thể làm lỗi khó quan sát hơn mà không giải quyết được nguyên nhân.

## 21. Nguyên tắc áp dụng

Một extension đáng dùng cần có phạm vi hỗ trợ rõ, contract kiểm chứng được và chi phí được đo bằng phương pháp phù hợp. Bắt đầu với đường chuẩn đáng tin cậy, kiểm thử các tương tác thực tế của MyBatis và dùng số đo để giải thích tác động cuối cùng.

Giữ bằng chứng cùng phiên bản và cấu hình đã kiểm chứng. Khi extension hoặc nền tảng thay đổi, chạy lại những đường có rủi ro tương ứng thay vì suy từ kết quả cũ. Cách làm này giúp mở rộng MyBatis mà vẫn giữ được khả năng giải thích SQL, kết quả Java và hành vi giao dịch của ứng dụng.
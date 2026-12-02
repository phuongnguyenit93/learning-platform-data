# Lựa chọn logging framework và mức log theo môi trường

Logging của MyBatis giúp quan sát SQL được chuẩn bị, tham số được gán và kết quả được đọc. Nhưng bật log chi tiết cho mọi truy vấn có thể tạo lượng dữ liệu lớn, tăng độ trễ và đưa thông tin nhạy cảm vào hệ thống log. Một cấu hình vận hành tốt cần chọn rõ đường đi của log, phạm vi logger và mức chi tiết cho từng môi trường.

Bài học thuộc chương **Vận hành** của module **MYBATIS**. Mục tiêu là tích hợp logging với ứng dụng Java/Spring Boot một cách nhất quán, bật đúng logger khi chẩn đoán Mapper và `SqlSession`, đồng thời giữ log hữu ích cho SQL động, ánh xạ và giao dịch mà không dựa vào việc in mọi dữ liệu.

## 1. Phân biệt API log, adapter và backend

Một đường đi phổ biến:

```text
MyBatis
  -> adapter logging của MyBatis
  -> SLF4J
  -> backend như Logback hoặc Log4j2
  -> console/tệp/hệ thống thu thập log
```

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
| --- | --- |
| MyBatis logging adapter | Chuyển sự kiện MyBatis sang API logging đã chọn |
| SLF4J | API trung gian mà code có thể gọi |
| Logback/Log4j2 hoặc backend tương ứng | Quyết định level, định dạng, appender và xử lý sự kiện |
| Hệ thống thu thập | Tập trung, tìm kiếm, lưu giữ và phân quyền log |

Chọn `SLF4J` làm adapter không có nghĩa là MyBatis tự cấu hình backend, rotation hoặc nơi lưu log. Cũng không cần đưa nhiều backend vào classpath để có “dự phòng”; phải có cấu hình provider/binding nhất quán với phiên bản thư viện của ứng dụng.

Nếu ứng dụng đã dùng một hệ logging chuẩn, ưu tiên cho MyBatis đi qua cùng đường đó để quản lý level, mã tương quan và lưu giữ thống nhất.

## 2. Các lựa chọn logImpl thường gặp

MyBatis có cơ chế tự phát hiện logging khi không cấu hình rõ. Kết quả phụ thuộc thư viện có mặt trên classpath, nên việc đổi dependency hoặc môi trường container có thể làm đường đi thực tế khác với dự kiến.

Các lựa chọn thường dùng gồm:

| Lựa chọn | Khi có ích | Điều cần biết |
| --- | --- | --- |
| `SLF4J` | Ứng dụng dùng hệ logging qua SLF4J | Cần backend/provider phù hợp |
| `LOG4J2` | Dự án chủ động dùng adapter Log4j2 | Cần dependency và cấu hình tương ứng |
| `JDK_LOGGING` | Hệ thống dùng Java Util Logging | Level và handler thuộc cơ chế JUL |
| `COMMONS_LOGGING` | Môi trường đã chuẩn hóa theo cơ chế này | Kiểm tra cách bridge và phát hiện thực tế |
| `STDOUT_LOGGING` | Thử nghiệm cục bộ rất ngắn | In trực tiếp, không được quản lý như logger ứng dụng thông thường |
| `NO_LOGGING` | Chủ đích tắt sự kiện qua adapter này | Không tắt log của ứng dụng, driver hoặc công cụ bọc JDBC khác |

Không chọn adapter chỉ vì một ví dụ trên mạng đang dùng nó. Cần dựa vào hệ logging của project và cách artifact được triển khai.

### Tránh nhầm STDOUT_LOGGING với SLF4J gửi ra console

Logback gửi sự kiện ra console vẫn có thể áp dụng level, format và filter của backend. `STDOUT_LOGGING` là adapter in trực tiếp của MyBatis; đổi `logging.level...` của Spring không có cùng tác dụng điều khiển như khi dùng logger qua SLF4J.

Nếu muốn quản lý log theo môi trường, nên dùng adapter gắn với framework logging của ứng dụng. `STDOUT_LOGGING` phù hợp hơn cho minh họa hoặc thử ngắn trên dữ liệu đã kiểm soát.

## 3. Cấu hình MyBatis thuần

Trong file cấu hình MyBatis XML:

```xml
<configuration>
  <settings>
    <setting name="logImpl" value="SLF4J"/>
  </settings>
</configuration>
```

Đoạn này chọn adapter. Mức log và appender vẫn được đặt trong backend tương ứng.

Nếu cấu hình bằng Java, cần chọn adapter trước thời điểm các thành phần liên quan được khởi tạo và sử dụng. Không đổi adapter muộn rồi giả định mọi logger đã tạo trước đó sẽ tự thay thế theo cùng cách.

Không cần vừa cấu hình XML, vừa gọi API chọn implementation ở nhiều nơi nếu không có lý do cụ thể. Một nguồn cấu hình rõ giúp dễ kiểm tra môi trường thật đang dùng gì.

## 4. Cấu hình Spring Boot qua SLF4J

Ví dụ ứng dụng dùng starter MyBatis và hệ logging của Spring Boot:

```yaml
mybatis:
  configuration:
    log-impl: org.apache.ibatis.logging.slf4j.Slf4jImpl

logging:
  level:
    root: INFO
    com.example.user.UserMapper: DEBUG
```

Đường dẫn cấu hình trên giả định project dùng cơ chế binding cấu hình tương ứng của MyBatis Spring Boot starter. Với factory/datasource tự tạo hoặc nhiều factory, cần kiểm tra cấu hình đã được áp vào đúng `Configuration` mà mapper sử dụng.

Đây là cách cấu hình qua properties; nếu project quản lý MyBatis bằng một file cấu hình XML riêng, phải theo cơ chế cấu hình của project thay vì khai báo trùng ở hai nguồn có thể xung đột.

Trong cấu hình minh họa:

- MyBatis phát sự kiện qua SLF4J.
- Logger `UserMapper` được cho phép mức DEBUG.
- Các logger khác vẫn theo mức được cấu hình hoặc kế thừa.

Nếu backend có filter/appender threshold khác, một sự kiện được logger cho phép vẫn có thể không xuất hiện ở nơi bạn đang xem. Cần kiểm tra cả đường đi tới appender.

## 5. Logger của SQL gắn với namespace và statement

Với XML:

```xml
<mapper namespace="com.example.user.UserMapper">
  <select id="findById" resultType="com.example.user.User">
    SELECT id, name FROM app_user WHERE id = #{id}
  </select>
</mapper>
```

Logger statement thường gắn với định danh như:

```text
com.example.user.UserMapper.findById
```

Trong hệ logger có phân cấp theo dấu chấm, đặt level ở namespace có thể bao phủ các statement bên dưới:

```yaml
logging:
  level:
    com.example.user.UserMapper: DEBUG
```

Muốn khoanh vùng hẹp hơn:

```yaml
logging:
  level:
    com.example.user.UserMapper.findById: DEBUG
```

Đừng chỉ bật `org.apache.ibatis` rồi mặc định mọi SQL của mapper ứng dụng đều xuất hiện. Logger nội bộ của thư viện và logger statement có thể nằm ở các tên khác nhau.

Nếu project dùng `logPrefix`, tên logger statement có thêm tiền tố đã cấu hình. Khi không thấy log, đối chiếu tên logger thực tế trước khi mở DEBUG toàn bộ ứng dụng.

Mapper annotation cũng tạo mapped statement có namespace gắn với mapper tương ứng. Nguyên tắc khoanh vùng theo mapper/statement vẫn hữu ích, dù SQL không nằm trong XML.

## 6. DEBUG và TRACE có thể chứa những gì?

Trong logging JDBC tiêu chuẩn mà MyBatis cung cấp, thường thấy các dòng dạng:

```text
Preparing: SELECT id, name FROM app_user WHERE id = ?
Parameters: 42(Long)
Total: 1
```

Ở mức chi tiết hơn có thể có tên cột và từng hàng kết quả. Cấu trúc, prefix và nội dung cụ thể còn phụ thuộc adapter, backend và đường thực thi.

Các điểm cần nhớ:

- DEBUG thường đã có thể chứa giá trị tham số.
- TRACE có thể làm lộ dữ liệu từng hàng và tăng lượng log rất mạnh.
- Placeholder `?` trong dòng SQL không làm các dòng tham số bên cạnh trở nên vô hại.
- Tắt TRACE chưa có nghĩa là không có dữ liệu nhạy cảm trong DEBUG.
- Lỗi được ghi ở WARN/ERROR vẫn có thể chứa SQL hoặc thông báo database có giá trị dữ liệu.

Vì vậy, lựa chọn level và bảo vệ dữ liệu phải được thiết kế cùng nhau. Không có một level nào tự bảo đảm mọi thông báo đều đã được che dữ liệu.

## 7. Mức log theo môi trường

Một chính sách khởi điểm có thể là:

| Môi trường | Mức mặc định | Chi tiết SQL khi cần |
| --- | --- | --- |
| Local với dữ liệu giả | INFO cho ứng dụng | DEBUG một mapper; TRACE ngắn khi kiểm tra ánh xạ |
| Test tự động | INFO/WARN theo nhu cầu bộ test | Bật riêng test/mapper đang điều tra |
| Staging | Gần production để phản ánh chi phí thật | DEBUG có phạm vi và thời gian rõ |
| Production | INFO cho sự kiện vận hành cần thiết | Khoanh một statement/nhóm tác vụ theo quy trình chẩn đoán |

Đây là chính sách tham khảo; dữ liệu và nhu cầu của hệ thống quyết định cấu hình cuối.

### Local

Bật DEBUG một mapper giúp kiểm tra SQL động và parameter binding. TRACE có ích khi cần xem cột/giá trị đã được ánh xạ, nhưng nên dùng dữ liệu giả và tập kết quả nhỏ.

Không bật TRACE toàn bộ project chỉ để xác nhận một dấu phẩy trong SQL. `BoundSql` hoặc một test có đầu vào cụ thể đôi khi cho bằng chứng rõ hơn với ít nhiễu hơn.

### Test tự động

Log cần hỗ trợ khi test thất bại mà không làm mỗi lần CI xuất hàng triệu dòng. Có thể giữ cấu hình mặc định gọn và chạy lại test được chọn với mức chi tiết cao hơn.

Đừng để một test thành công chỉ vì kiểm tra “có dòng Preparing”. Cần kiểm tra dữ liệu và hành vi giao dịch; log là bằng chứng hỗ trợ chẩn đoán.

### Production

Không dùng log mọi SQL làm hệ thống đo hiệu năng duy nhất. Dùng metric cho xu hướng, trace cho đường thực thi và log có cấu trúc cho sự kiện quan trọng/lỗi. Khi cần SQL chi tiết, giới hạn mapper, thời gian, tập yêu cầu và dữ liệu được phép ghi.

Một cấu hình gọn minh họa:

```yaml
logging:
  level:
    root: INFO
    com.example: INFO
    com.example.user.UserMapper: WARN
```

Mức WARN ở mapper chặn phần lớn SQL DEBUG/TRACE của mapper đó. Nó không tắt log lỗi mà service, Spring, driver hoặc công cụ quan sát khác ghi lại.

## 8. Đừng ghi dữ liệu nhạy cảm rồi hy vọng filter sẽ hiểu mọi trường hợp

Log tham số tích hợp thường không mang đủ ngữ nghĩa để biết giá trị nào là mật khẩu, token, email hay nội dung tự do của người dùng. Một regex tổng quát trên chuỗi SQL cũng khó che đúng mọi dạng dữ liệu mà không làm mất thông tin cần thiết.

Các lựa chọn cần cân nhắc:

- Không bật log tham số cho luồng chứa dữ liệu không được phép ghi.
- Ghi tên/kiểu tham số, trạng thái null và kích thước collection thay cho giá trị.
- Dùng sự kiện ứng dụng được thiết kế sẵn với trường đã được xử lý.
- Áp dụng cơ chế redaction có ngữ cảnh nếu cần chi tiết hơn.
- Phân quyền và thời gian lưu phù hợp với loại dữ liệu trong log.

Ví dụ sự kiện chẩn đoán có cấu trúc:

```json
{
  "event": "database.operation.failed",
  "traceId": "trace-example",
  "statementId": "com.example.user.UserMapper.search",
  "operation": "SELECT",
  "sqlState": "example-state",
  "parameterShape": {
    "statusPresent": true,
    "idCount": 20
  }
}
```

Các giá trị trên minh họa cấu trúc, không phải kết quả thực tế của một driver. Event không cần chứa toàn bộ danh sách id để cho biết nhánh IN đang có 20 phần tử.

Không ghi connection URL chứa credential, token xác thực hoặc toàn bộ đối tượng request chỉ để nối một lỗi MyBatis với người dùng. Mã tương quan thường là cách phù hợp hơn.

## 9. Mã tương quan giúp nối log SQL với một yêu cầu

Khi nhiều request chạy song song, log SQL không có trace id có thể xen kẽ và gây hiểu nhầm về thứ tự.

Có thể dùng MDC của hệ logging để đưa mã tương quan vào format. Ví dụ scope xử lý đồng bộ:

```java
MDC.put("traceId", traceId);
try {
    orderService.handle(command);
} finally {
    MDC.remove("traceId");
}
```

`MDC` ở đây là API SLF4J. Nếu luồng có thể đã có giá trị `traceId` trước đó, cần lưu và khôi phục giá trị cũ hoặc dùng cơ chế scope phù hợp của hạ tầng, thay vì luôn xóa vô điều kiện.

Cấu hình backend phải đưa trường MDC vào output thì nó mới hiển thị. Chỉ gọi `MDC.put` không tự đổi format log.

Với executor, callback hoặc tác vụ bất đồng bộ, MDC không tự được bảo đảm truyền và dọn theo đúng yêu cầu trên mọi framework. Sử dụng cơ chế truyền context của hệ thống và kiểm tra không để thông tin request này dính sang request khác.

MDC giúp liên kết sự kiện; không biến log của một statement thành bằng chứng rằng mọi truy vấn lazy vẫn cùng giao dịch. Khi điều tra, cần quan sát cả mốc begin/end và luồng thực tế.

## 10. Chi phí của log cần được đo

Bật chi tiết SQL có thể tạo chi phí ở nhiều nơi:

- Định dạng SQL và tham số thành chuỗi.
- Duyệt collection hoặc gọi `toString()` trên đối tượng.
- Đồng bộ hoặc chờ appender.
- Ghi console/tệp và gửi sang hệ thống thu thập.
- Lưu trữ, index và tìm kiếm lượng log lớn.

Appender bất đồng bộ không làm chi phí biến mất. Khi queue đầy, hành vi có thể là chặn, bỏ sự kiện hoặc cơ chế khác theo cấu hình backend. Cần chọn rõ theo loại log và mục tiêu vận hành.

Không coi log DEBUG của MyBatis là bộ đếm chính xác thời gian database. Dòng “Preparing” và “Total” phản ánh các mốc logging, không tự tách chờ pool, execute, fetch và ánh xạ. Muốn đo hiệu năng, dùng timer/trace có ranh giới đã xác định.

Khi benchmark mapper hoặc executor, giữ cấu hình log tương đương giữa các phương án. Một phương án in từng hàng còn phương án kia không in sẽ làm phép so sánh lệch.

## 11. Bật log chi tiết để điều tra một sự cố

Một quy trình có thể lặp lại:

1. Xác định câu hỏi: SQL động sai, tham số sai, N+1 hay lỗi ánh xạ?
2. Chọn một namespace hoặc statement liên quan.
3. Xác định dữ liệu nào được phép ghi và phạm vi request cần quan sát.
4. Chọn DEBUG trước; chỉ dùng TRACE khi thật sự cần dữ liệu kết quả và được phép.
5. Đặt thời hạn hoặc điều kiện kết thúc rõ ràng cho cấu hình chi tiết.
6. Thu log cùng trace id, cause JDBC và ngữ cảnh giao dịch cần thiết.
7. Khôi phục mức log ban đầu và xác nhận đã ngừng phát chi tiết.

Khả năng đổi level động phụ thuộc backend và cơ chế vận hành mà ứng dụng cung cấp. Không giả định mọi project đều có endpoint quản trị hoặc endpoint đó được phép mở công khai.

Nếu bật mức log qua cấu hình triển khai, phải hiểu phạm vi: một instance hay toàn bộ replica, có cần restart không và cấu hình có tồn tại sau lần deploy kế tiếp không.

Không dùng broad DEBUG làm trạng thái lâu dài chỉ vì nó giúp thấy lỗi trong một lần điều tra. Kết quả cần được chuyển thành bản sửa hoặc quan sát có mục tiêu.

## 12. Khi không thấy SQL hoặc thấy log trùng

| Hiện tượng | Kiểm tra |
| --- | --- |
| Không có SQL dù đã bật DEBUG | Adapter thực tế, logger statement, prefix, backend filter và config của đúng factory |
| Chỉ có log nội bộ MyBatis | Có thể chưa bật namespace mapper ứng dụng |
| Log xuất hiện dù logger mapper đã giảm level | `STDOUT_LOGGING`, công cụ JDBC khác hoặc logger khác đang phát |
| Một SQL hiện hai lần | MyBatis và JDBC proxy cùng ghi, appender/additivity hoặc bridge chồng lấn |
| Có Preparing nhưng không có toàn bộ kết quả | Level TRACE, cursor chưa tiêu thụ hết hoặc lỗi xảy ra giữa chừng |
| Có ít SQL hơn số lời gọi mapper | Cache hoặc đường thực thi chưa đi tới JDBC |
| Khác nhau giữa local và server | Classpath, provider, file cấu hình và cấu hình môi trường |

Khi xử lý dependency logging, tránh tạo vòng bridge giữa hai hệ thống. Kiểm tra cây dependency và hướng chuyển tiếp đã được project chọn thay vì bổ sung nhiều bridge cho đến khi thấy log.

Log trùng không chỉ gây phiền; nó còn làm sai bộ đếm truy vấn dựa trên log. Trước khi kết luận có N+1, xác nhận mỗi dòng thực sự đại diện một lần thực thi khác nhau.

## 13. Ghi lỗi mà giữ được chuỗi nguyên nhân

Một lỗi MyBatis có thể được bọc qua Spring và service. Chỉ ghi `getMessage()` có thể mất stack trace và cause JDBC:

```java
// Thiếu thông tin để lần theo nguyên nhân.
log.error(failure.getMessage());
```

Khi chính sách log cho phép nội dung ngoại lệ và dữ liệu đã được xử lý phù hợp, logger có thể nhận trực tiếp Throwable để giữ chuỗi nguyên nhân. Nếu thông báo có dữ liệu cần che, cần cơ chế tạo bản ghi chẩn đoán phù hợp thay vì in nguyên trạng.

Các trường thường hữu ích cho lỗi truy cập dữ liệu gồm:

- Trace id và thao tác nghiệp vụ.
- Statement id đã xác định đáng tin cậy.
- Loại ngoại lệ, `SQLState` và mã lỗi nhà cung cấp nếu có.
- Giai đoạn: bind, execute, map result, flush batch hoặc commit.

Không ghi cùng stack trace ở mọi tầng rồi tiếp tục ném lên mà không thêm thông tin. Chọn ranh giới chịu trách nhiệm ghi lỗi, còn khi cần bọc ngoại lệ thì giữ `cause` để không đứt chuỗi.

## 14. Checklist cấu hình vận hành

1. Chọn một đường logging nhất quán với hệ thống Java hiện có.
2. Xác nhận adapter và backend/provider thực tế trong artifact chạy.
3. Đặt mức mặc định theo môi trường và khoanh SQL theo namespace/statement.
4. Nhớ rằng DEBUG đã có thể chứa tham số và TRACE có thể chứa từng hàng.
5. Thiết kế trace id/context cùng format output và tác vụ bất đồng bộ.
6. Dùng metric/trace cho số đo, log có cấu trúc cho sự kiện và lỗi.
7. Khi bật chi tiết, có phạm vi, thời hạn và bước khôi phục rõ.
8. Kiểm tra dữ liệu, chi phí log, retention và đường phát trùng.

Lựa chọn logging framework chỉ là điểm đầu. Hiệu quả vận hành đến từ việc MyBatis phát đúng sự kiện vào hệ thống log chung, đúng mức chi tiết và đúng phạm vi, để một lỗi SQL hay ánh xạ có thể được điều tra mà không biến mọi truy vấn thành một luồng dữ liệu khó kiểm soát.
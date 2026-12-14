# Kiểm chứng ngoại lệ dự kiến và nội dung lỗi cần quan sát

**Chương:** Assertion và quan sát  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ngoại lệ nghiệp vụ được dự kiến với lỗi kỹ thuật bất ngờ và hiểu vì sao một phản hồi từ chối hợp lệ vẫn có thể là kết quả kiểm thử PASS.
2. Xác định assertion cần thiết cho mã lỗi, loại ngoại lệ, trạng thái nghiệp vụ, dữ liệu, tác dụng phụ và thông báo hiển thị.
3. Viết kiểm tra ngoại lệ cho cả hàm đồng bộ, bất đồng bộ và API.
4. Đánh giá nội dung lỗi theo tính chính xác, dễ hiểu, khả năng hành động, tính nhất quán và ngôn ngữ.
5. Quan sát bằng chứng ở nhiều lớp: giao diện, API, trạng thái lưu trữ, event, log, metric và trace.
6. Tránh assertion quá rộng, quá mong manh hoặc chỉ kiểm tra rằng “có lỗi xảy ra”.
7. Xác minh thông tin lỗi không làm lộ bí mật, dữ liệu cá nhân hoặc chi tiết nội bộ không được phép.
8. Ghi nhận kết quả và giới hạn quan sát để người khác có thể tái hiện, chẩn đoán và đánh giá rủi ro.

## 1. Một lỗi được hiển thị không nhất thiết là một test thất bại

Hãy xem chức năng đăng nhập. Người dùng nhập mật khẩu sai. Hệ thống trả thông báo “Thông tin đăng nhập không hợp lệ” và không tạo session. Nếu mục tiêu của test là xác minh cách xử lý mật khẩu sai, đây chính là kết quả mong đợi. Test phải PASS.

Ngược lại, nếu người dùng nhập đúng mật khẩu nhưng hệ thống lại trả cùng thông báo từ chối, test phải FAIL. Cùng một mã HTTP hoặc cùng một màn hình lỗi có thể là kết quả đúng trong tình huống này và là defect trong tình huống khác.

Vì vậy, không đánh giá test chỉ dựa trên việc response có chữ “error”, status code có nằm trong nhóm 4xx/5xx hoặc ứng dụng có ném exception. Hãy so sánh hành vi thực tế với expected của tình huống đang kiểm tra.

**Ngoại lệ dự kiến (expected exception)** là một kết quả từ chối hoặc gián đoạn đã được đặc tả cho một điều kiện cụ thể. Ví dụ: dữ liệu không hợp lệ, người dùng không có quyền, tài nguyên đã hết, mã khuyến mãi hết hạn hoặc giao dịch bị nhà cung cấp từ chối.

**Ngoại lệ bất ngờ (unexpected exception)** là tình huống không nằm trong hành vi đã dự kiến hoặc cho thấy lỗi xử lý, chẳng hạn NullReference, lỗi kết nối không được xử lý, lỗi chuyển đổi dữ liệu hoặc exception bị rò rỉ ra giao diện.

Một bài kiểm thử tốt xác minh cả hai mặt:

- Khi điều kiện không hợp lệ, hệ thống từ chối đúng cách và giữ trạng thái an toàn.
- Khi điều kiện hợp lệ, hệ thống không từ chối nhầm hoặc che giấu lỗi thực.

## 2. Phân biệt các loại kết quả và lỗi

Không phải mọi tình huống không thành công đều có cùng ý nghĩa.

| Loại | Ý nghĩa | Ví dụ | Kết quả test có thể là |
|---|---|---|---|
| Từ chối nghiệp vụ dự kiến | Quy tắc nghiệp vụ không cho phép hành động | Không đủ số dư, đơn đã giao không thể hủy | PASS nếu từ chối đúng |
| Validation error | Đầu vào thiếu hoặc sai quy tắc | Email sai định dạng, số lượng bằng 0 | PASS nếu thông báo và trạng thái đúng |
| Authorization error | Người dùng không có quyền | Người mua xem đơn của tài khoản khác | PASS nếu bị từ chối và không lộ dữ liệu |
| Conflict | Hành động xung đột với trạng thái hiện tại | Cập nhật phiên bản cũ, idempotency key xung đột | PASS nếu xử lý theo contract |
| Dependency error | Dịch vụ ngoài từ chối hoặc không sẵn sàng | Gateway 429 hoặc timeout | PASS nếu ứng dụng xử lý đúng chính sách |
| Unexpected technical exception | Lỗi kỹ thuật ngoài dự kiến | Null reference, lỗi mapping | Thường FAIL và cần điều tra |
| Test infrastructure error | Môi trường kiểm thử không đáp ứng | Database test không khởi động | BLOCKED hoặc INCONCLUSIVE |

### 2.1. Phân biệt lỗi nghiệp vụ và lỗi hệ thống

Một yêu cầu rút tiền bị từ chối vì số dư không đủ có thể là kết quả nghiệp vụ đúng. Một yêu cầu rút tiền hợp lệ bị lỗi do database không kết nối được là lỗi kỹ thuật. Cả hai đều có thể khiến thao tác không hoàn tất, nhưng cách báo cáo, ưu tiên và xử lý khác nhau.

### 2.2. Mã HTTP không thay thế expected

Một số mã HTTP thường gặp:

| Status | Ý nghĩa phổ biến | Cần xác minh |
|---|---|---|
| 400 | Request không hợp lệ | Trường nào sai, cấu trúc lỗi có ổn định không |
| 401 | Chưa xác thực hoặc thông tin xác thực không hợp lệ | Không có session/token hợp lệ sau request |
| 403 | Đã xác thực nhưng không có quyền | Không rò rỉ tài nguyên bị cấm |
| 404 | Không tìm thấy tài nguyên hoặc route | Không tiết lộ sự tồn tại nếu chính sách yêu cầu che giấu |
| 409 | Xung đột trạng thái hoặc dữ liệu | Mã lỗi và cách tiếp tục |
| 422 | Nội dung hợp lệ về cú pháp nhưng không thỏa quy tắc | Lỗi validation theo trường hoặc quy tắc |
| 429 | Vượt giới hạn tốc độ | Retry-After, quota và hành vi retry |
| 500 | Lỗi nội bộ | Không lộ stack trace hoặc chi tiết nhạy cảm |
| 502/503/504 | Gateway hoặc dịch vụ phụ thuộc gặp vấn đề | Timeout, fallback và khả năng phục hồi |

Ý nghĩa cụ thể phải theo API contract của hệ thống. Không nên áp một quy tắc chung cho mọi endpoint chỉ dựa vào số status.

## 3. Bắt đầu từ điều kiện và expected

Trước khi viết assertion, hãy xác định điều gì làm ngoại lệ xảy ra và hệ thống phải giữ những điều gì sau đó.

### 3.1. Xác định điều kiện kích hoạt

Ví dụ với thao tác hủy đơn:

- Người yêu cầu có phải chủ đơn không?
- Đơn đang ở trạng thái nào?
- Đơn đã giao hay chưa?
- Đã vượt thời hạn hủy không?
- Có giao dịch hoàn tiền đang xử lý không?

Mỗi điều kiện có thể dẫn tới một kết quả khác nhau. Không nên dùng cùng một test case để kiểm tra tất cả nếu expected hoặc trạng thái cần quan sát khác nhau.

### 3.2. Xác định các lớp expected

Một ngoại lệ có thể có nhiều expected đồng thời:

1. **Kết quả trực tiếp:** API trả status và error code phù hợp.
2. **Thông báo:** người dùng hiểu điều gì xảy ra và có thể làm gì tiếp.
3. **Trạng thái nghiệp vụ:** đối tượng không chuyển sang trạng thái thành công sai.
4. **Dữ liệu:** không có bản ghi hoặc cập nhật trái quy tắc.
5. **Tác dụng phụ:** không charge, gửi email, phát event hoặc giải phóng tài nguyên sai.
6. **Quan sát vận hành:** log/trace đủ để điều tra, không chứa bí mật.

Ví dụ, khi thanh toán bị từ chối, expected có thể là:

- API trả mã lỗi PAYMENT_DECLINED theo contract.
- Đơn không chuyển PAID.
- Không tạo giao dịch capture thành công.
- Người dùng được hướng dẫn chọn phương thức khác.
- Một audit event phù hợp được ghi nếu chính sách yêu cầu.
- Log có correlation ID và provider error category đã được chuẩn hóa.

### 3.3. Viết expected có thể kiểm chứng

Tránh câu chung chung như “hiển thị lỗi phù hợp”. Hãy nêu:

- Mã lỗi hoặc loại lỗi mong đợi.
- Trường hoặc điều kiện gây lỗi.
- Trạng thái và dữ liệu phải giữ nguyên.
- Tác động nào không được xảy ra.
- Thông điệp hoặc khóa bản dịch cần hiển thị.
- Bằng chứng nào xác nhận lỗi đã được ghi nhận đúng.

## 4. Assertion cho exception trong code

Với kiểm thử ở cấp unit hoặc component, framework thường cung cấp assertion để xác minh một hành động ném exception.

### 4.1. Kiểm tra loại exception

Ví dụ TypeScript/Jest:

~~~typescript
it("từ chối số lượng bằng không", () => {
  expect(() => validateQuantity(0))
    .toThrow(InvalidQuantityError);
});
~~~

Assertion này kiểm tra loại exception. Nếu chỉ kiểm tra rằng “có bất kỳ exception nào”, một lỗi không liên quan như TypeError cũng có thể làm test PASS và che giấu defect.

### 4.2. Kiểm tra mã lỗi hoặc thuộc tính ổn định

~~~typescript
it("trả mã lỗi khi số lượng không hợp lệ", () => {
  try {
    validateQuantity(0);
    throw new Error("Expected validation error was not thrown");
  } catch (error) {
    expect(error).toBeInstanceOf(InvalidQuantityError);
    expect(error.code).toBe("INVALID_QUANTITY");
    expect(error.field).toBe("quantity");
  }
});
~~~

Trong thực tế, nên dùng matcher chuyên biệt của framework nếu có để tránh nhầm exception do chính assertion ném ra với exception của hành động đang kiểm tra. Ví dụ trên minh họa các thuộc tính cần xác minh; cách viết cụ thể phụ thuộc framework.

### 4.3. Không bắt nhầm exception từ phần chuẩn bị

Đặt đúng phạm vi hành động trong assertion. Nếu toàn bộ setup, gọi hàm và kiểm tra đều nằm trong một khối catch rộng, test có thể bắt nhầm lỗi từ fixture hoặc assertion.

Nên chuẩn bị dữ liệu trước, sau đó chỉ bao quanh lời gọi cần kiểm tra. Điều này giúp biết exception phát sinh từ hành động mục tiêu.

### 4.4. Kiểm tra exception bất đồng bộ

Với Promise, cần chờ rejection:

~~~typescript
await expect(createOrder(invalidInput))
  .rejects
  .toMatchObject({
    code: "INVALID_ORDER_INPUT"
  });
~~~

Nếu quên await hoặc return Promise trong test, runner có thể kết thúc test trước khi rejection xảy ra. Test có thể PASS giả hoặc tạo unhandled rejection ở bước sau.

### 4.5. Xác minh không có exception khi đầu vào hợp lệ

Test ngoại lệ cần có đối chứng cho trường hợp hợp lệ. Nếu validator luôn ném exception, test chỉ kiểm tra dữ liệu sai có thể vẫn PASS.

~~~typescript
it("chấp nhận số lượng hợp lệ", () => {
  expect(() => validateQuantity(2)).not.toThrow();
});
~~~

Đối chứng này giúp phát hiện false positive do logic từ chối quá rộng.

## 5. Assertion cho API và hợp đồng lỗi

API cần trả lỗi có cấu trúc ổn định để client xử lý. Người kiểm thử nên kiểm tra cả giao thức và nội dung response.

### 5.1. Ví dụ response lỗi có cấu trúc

~~~json
{
  "code": "INVALID_QUANTITY",
  "message": "Số lượng phải lớn hơn 0.",
  "fieldErrors": [
    {
      "field": "quantity",
      "code": "MIN_VALUE",
      "message": "Giá trị tối thiểu là 1."
    }
  ],
  "correlationId": "test-run-001"
}
~~~

Đây là cấu trúc minh họa. API thực tế phải tuân theo schema đã được công bố.

### 5.2. Những thuộc tính cần kiểm tra

- HTTP status đúng theo contract.
- Error code ổn định và đúng nguyên nhân.
- Cấu trúc JSON hoặc response schema hợp lệ.
- Field error chỉ ra trường liên quan nếu API hỗ trợ.
- Message không chứa stack trace, SQL, secret hoặc dữ liệu cá nhân.
- Correlation/request ID có định dạng và khả năng truy vết phù hợp.
- Response không chứa dữ liệu nghiệp vụ bị cấm.
- Không có success payload mâu thuẫn với trạng thái lỗi.

### 5.3. Kiểm tra nội dung thay vì chỉ status

Nếu test chỉ xác minh status 400, hệ thống có thể trả nhầm INVALID_ADDRESS thay vì INVALID_QUANTITY mà test vẫn PASS. Khi mã lỗi là một phần của hợp đồng, hãy assertion mã lỗi và trường liên quan.

Ngược lại, nếu chỉ so sánh toàn bộ response JSON với một chuỗi cố định, thay đổi thứ tự thuộc tính hoặc thêm trường không ảnh hưởng có thể làm test thất bại không cần thiết. Hãy xác minh các trường có ý nghĩa theo contract và quy tắc tương thích.

### 5.4. Kiểm tra lỗi theo từng endpoint

Không mặc định mọi API dùng cùng một status cho cùng một tình huống. Ví dụ, API có thể trả 404 khi tài nguyên không tồn tại hoặc khi người dùng không được phép biết tài nguyên tồn tại. Điều này phụ thuộc chính sách bảo mật và hợp đồng. Test cần căn cứ vào thiết kế đã duyệt.

## 6. Kiểm chứng thông báo lỗi dành cho người dùng

Thông báo lỗi là một phần của hành vi sản phẩm. Một thông báo đúng cần giúp người dùng hiểu tình trạng và biết bước tiếp theo, đồng thời không tiết lộ chi tiết nội bộ.

### 6.1. Tiêu chí của thông báo tốt

- **Chính xác:** mô tả đúng điều kiện xảy ra.
- **Dễ hiểu:** dùng từ ngữ phù hợp với người dùng mục tiêu.
- **Có thể hành động:** hướng dẫn cách sửa hoặc bước tiếp theo khi có thể.
- **Không đổ lỗi:** tránh ngôn ngữ phán xét người dùng.
- **Nhất quán:** cùng một lỗi có cách diễn đạt và mã nội bộ thống nhất.
- **Có thể tiếp cận:** được trình đọc màn hình và công nghệ hỗ trợ nhận biết.
- **Đúng ngôn ngữ:** hiển thị theo locale và lựa chọn ngôn ngữ của người dùng.
- **An toàn:** không tiết lộ thông tin tài khoản, token, stack trace hoặc dữ liệu của người khác.

### 6.2. Ví dụ thông báo chưa tốt và tốt hơn

| Chưa tốt | Vấn đề | Cách diễn đạt tốt hơn |
|---|---|---|
| Error 500 | Không cho biết người dùng nên làm gì | Không thể hoàn tất yêu cầu lúc này. Vui lòng thử lại sau. |
| Invalid input | Quá chung chung | Số lượng phải lớn hơn 0. |
| User does not exist | Có thể tiết lộ sự tồn tại của tài khoản | Nếu chính sách yêu cầu, dùng thông báo chung không xác nhận tài khoản có tồn tại |
| Payment failed | Không phân biệt từ chối với trạng thái chưa rõ | Thanh toán chưa được xác nhận. Hãy kiểm tra trạng thái trước khi thử lại. |
| NullReferenceException | Tiết lộ chi tiết kỹ thuật | Không thể xử lý yêu cầu lúc này. Mã tham chiếu: ... |

Thông điệp cuối cùng phải dựa trên quyết định sản phẩm, bảo mật và nội dung đã được duyệt. Ví dụ trên chỉ minh họa cách suy nghĩ.

### 6.3. Tránh kiểm tra câu chữ quá mong manh

Nội dung hiển thị có thể được biên tập, bản địa hóa hoặc thay đổi dấu câu. Nếu mục tiêu là xác minh loại lỗi, hãy kiểm tra error code hoặc localization key ổn định, sau đó kiểm tra nội dung theo tiêu chí phù hợp.

Ví dụ:

- Assertion nghiệp vụ: code INVALID_QUANTITY.
- Assertion giao diện: khóa thông báo quantity.minValue được render.
- Assertion nội dung: câu hiển thị chứa hướng dẫn giá trị tối thiểu theo locale đang dùng.

Không nên chỉ so sánh cả đoạn văn chính xác từng ký tự nếu nội dung có thể thay đổi mà không ảnh hưởng hành vi. Tuy nhiên, nếu câu chữ là yêu cầu pháp lý hoặc hợp đồng, so sánh chính xác có thể là tiêu chí bắt buộc.

### 6.4. Bản địa hóa và định dạng

Kiểm tra:

- Ngôn ngữ theo locale hiện tại.
- Dấu, ký tự Unicode và cách xuống dòng.
- Định dạng số, ngày, tiền tệ và múi giờ.
- Placeholder được thay bằng giá trị phù hợp.
- Không hiển thị khóa dịch thô như error.payment.declined.
- Không trộn nhiều ngôn ngữ ngoài thiết kế.

### 6.5. Khả năng tiếp cận

Một thông báo lỗi có thể nhìn thấy nhưng không được công nghệ hỗ trợ nhận biết. Kiểm tra:

- Trường lỗi có liên kết với input tương ứng.
- Trình đọc màn hình được thông báo khi lỗi xuất hiện.
- Lỗi không chỉ được biểu đạt bằng màu sắc.
- Focus chuyển tới vị trí phù hợp khi cần.
- Nội dung có thể đọc và không bị cắt trên màn hình hỗ trợ.

## 7. Kiểm tra trạng thái và tác dụng phụ sau ngoại lệ

Một thông báo lỗi đúng không chứng minh dữ liệu đã an toàn. Sau khi ngoại lệ xảy ra, cần kiểm tra những điều phải giữ nguyên và những tác động không được phép.

### 7.1. Kiểm tra trạng thái trước và sau

Ví dụ, người dùng hủy đơn đã giao và hệ thống từ chối:

- Trạng thái đơn vẫn SHIPPED.
- Không tạo refund request.
- Không giải phóng reservation đã chuyển sang quy trình giao hàng.
- Không phát event OrderCancelled.
- Audit ghi nhận yêu cầu bị từ chối nếu chính sách yêu cầu.

### 7.2. Negative assertion

Negative assertion xác minh tác động không được xảy ra:

- Không tạo session sau đăng nhập sai.
- Không ghi đơn khi validation thất bại.
- Không charge khi tài khoản không đủ quyền.
- Không gửi email thành công khi địa chỉ không hợp lệ.
- Không thay đổi dữ liệu của tenant khác.
- Không ghi log chứa mật khẩu hoặc access token.

Với tác vụ bất đồng bộ, phải xác định cửa sổ quan sát. Không thấy event ngay lập tức chưa chứng minh event sẽ không được phát sau đó.

### 7.3. Kiểm tra tính nguyên tử và trạng thái một phần

Nếu một thao tác có nhiều bước, ngoại lệ có thể xuất hiện sau khi một số bước đã hoàn tất. Test cần kiểm tra rollback hoặc compensation theo thiết kế:

- Dữ liệu có được hoàn tác không?
- Có bản ghi mồ côi không?
- Tác vụ nền có tiếp tục sai không?
- Có trạng thái PENDING hoặc RECONCILING hợp lệ không?
- Retry có thể tiếp tục an toàn không?

Không giả định mọi exception đều phải rollback toàn bộ. Expected phải căn cứ vào transaction boundary và quy tắc nghiệp vụ.

## 8. Quan sát lỗi ở nhiều lớp

Một tình huống lỗi thường tạo ra bằng chứng ở nhiều nơi. Mỗi điểm quan sát trả lời một câu hỏi khác nhau.

| Lớp quan sát | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| UI | Người dùng nhìn thấy và hiểu gì? | Thông báo, trạng thái trường, hướng dẫn |
| API | Client nhận hợp đồng lỗi nào? | HTTP status, error code, body |
| Domain state | Đối tượng đang ở trạng thái nào? | Order status, account status |
| Database | Dữ liệu nào đã thay đổi? | Bản ghi, transaction, constraint |
| Event/message | Hệ thống đã phát hoặc nhận gì? | Event ID, type, payload, delivery |
| Log | Ứng dụng ghi nhận lỗi ra sao? | Error category, stack đã kiểm soát, correlation ID |
| Metric | Vấn đề có xảy ra theo xu hướng không? | Error rate, timeout count, latency |
| Trace | Lỗi xuất hiện ở bước nào? | Span, dependency call, thời gian và kết quả |

### 8.1. UI không thay thế API assertion

Một giao diện có thể hiển thị thông báo chung dù API trả sai error code. Nếu client cần phân biệt lỗi để hướng dẫn người dùng, cần kiểm tra hợp đồng API riêng.

### 8.2. API không thay thế kiểm tra trạng thái

Response 403 đúng chưa chứng minh dữ liệu không bị thay đổi trước khi từ chối. Với hành động nhạy cảm, hãy xác minh trạng thái và tác dụng phụ.

### 8.3. Log không thay thế expected nghiệp vụ

Log có dòng ERROR không chứng minh hệ thống đã xử lý đúng. Ngược lại, một validation error được dự kiến có thể được ghi ở mức INFO hoặc WARN thay vì ERROR. Test cần xác minh nội dung và mức log theo chính sách quan sát, không mặc định mọi ngoại lệ phải là log ERROR.

## 9. Kiểm tra log, metric và trace

### 9.1. Log có cấu trúc

Một log hữu ích thường chứa:

- Timestamp.
- Severity phù hợp.
- Service/component.
- Error code hoặc category.
- Correlation ID/trace ID.
- Request hoặc entity reference đã được kiểm soát.
- Thông tin dependency và attempt nếu có.
- Context đủ để điều tra nhưng không chứa dữ liệu nhạy cảm.

Ví dụ log minh họa:

~~~json
{
  "level": "WARN",
  "service": "checkout-api",
  "event": "payment_declined",
  "errorCode": "PAYMENT_DECLINED",
  "correlationId": "test-run-001",
  "orderRef": "order-test-001",
  "providerCategory": "CARD_DECLINED"
}
~~~

Không ghi số thẻ đầy đủ, CVV, mật khẩu, token, secret hoặc nội dung cá nhân không cần thiết. Dùng ID thử hoặc giá trị đã mask theo chính sách.

### 9.2. Severity và loại lỗi

Mức log nên phản ánh mức độ và cách xử lý:

- DEBUG: chi tiết phục vụ phát triển, thường không bật rộng ở production.
- INFO: sự kiện bình thường hoặc trạng thái nghiệp vụ đáng theo dõi.
- WARN: điều kiện bất thường nhưng được xử lý hoặc có thể phục hồi.
- ERROR: thao tác thất bại cần điều tra hoặc can thiệp.
- FATAL/CRITICAL: hệ thống hoặc thành phần không thể tiếp tục theo ngưỡng vận hành.

Quy ước thực tế tùy nền tảng. Một lần người dùng nhập sai mật khẩu không nhất thiết là ERROR; nhưng một lỗi nội bộ khiến mọi đăng nhập thất bại có thể cần cảnh báo mức cao.

### 9.3. Metric

Metric giúp phát hiện xu hướng:

- Tỷ lệ validation error theo endpoint.
- Số lần authorization denied.
- Tỷ lệ dependency timeout.
- Số exception theo loại.
- Error rate theo phiên bản.
- Tỷ lệ request bị retry hoặc circuit breaker mở.

Không gắn nhãn metric bằng giá trị có độ phân biệt quá cao như email hoặc user ID cá nhân. Dùng dimension có kiểm soát để tránh cardinality lớn và rò rỉ dữ liệu.

### 9.4. Trace

Trace giúp nối request qua nhiều service. Khi một exception xảy ra, cần xác định span nào thất bại, dependency nào được gọi, latency bao lâu và request có tiếp tục qua bước khác không.

Trong test tích hợp, có thể tìm trace bằng correlation ID. Với unit test, không cần dựng toàn bộ hệ thống tracing nếu mục tiêu chỉ là kiểm tra exception của hàm.

## 10. Bảo mật trong thông báo và bằng chứng lỗi

Thông tin lỗi có thể trở thành kênh rò rỉ dữ liệu nếu không được kiểm soát.

### 10.1. Những thông tin không nên lộ cho người dùng

- Stack trace hoặc đường dẫn file nội bộ.
- Tên bảng, câu SQL hoặc cấu trúc database.
- Secret, API key, access token, refresh token.
- Mật khẩu hoặc thông tin xác thực.
- Địa chỉ mạng nội bộ và cấu hình hạ tầng nhạy cảm.
- Dữ liệu cá nhân của người khác.
- Chi tiết giúp kẻ tấn công dò tài khoản hoặc quyền nếu chính sách yêu cầu thông báo chung.

### 10.2. Kiểm tra rò rỉ thông tin

Với các nhánh lỗi, tìm các chuỗi hoặc pattern nhạy cảm trong:

- Response body.
- UI notification.
- URL và query string.
- Log và trace.
- Screenshot, test report và CI artifact.

Không nên đưa secret thật vào test để xác minh nó không bị lộ. Dùng marker giả có thể nhận diện trong môi trường kiểm thử và kiểm tra marker đó không xuất hiện ở nơi không được phép.

### 10.3. Không che giấu lỗi tới mức mất khả năng điều tra

Thông báo người dùng có thể ngắn và an toàn, nhưng hệ thống vẫn cần lưu bằng chứng vận hành phù hợp. Có thể hiển thị “Không thể hoàn tất yêu cầu. Mã tham chiếu: ABC123” và dùng correlation ID để nhóm vận hành tra cứu chi tiết đã được kiểm soát.

## 11. Assertion có ý nghĩa và tránh false positive

### 11.1. Assertion quá rộng

Ví dụ:

~~~typescript
expect(() => submitPayment(input)).toThrow();
~~~

Test sẽ PASS với bất kỳ exception nào, kể cả TypeError do code bị lỗi. Hãy kiểm tra loại exception hoặc error code đã dự kiến.

### 11.2. Assertion quá hẹp

Nếu so sánh toàn bộ stack trace, timestamp hoặc câu thông báo có thể thay đổi theo môi trường, test dễ thất bại dù hành vi không đổi. Chọn thuộc tính ổn định theo mục tiêu.

### 11.3. Assertion không kiểm tra hậu điều kiện

Kiểm tra API trả 422 nhưng không kiểm tra database có thể bỏ sót việc bản ghi đã được tạo trước khi validation thất bại. Thêm assertion cho trạng thái và side effect quan trọng.

### 11.4. Assertion bỏ qua trường hợp thành công

Một validator luôn từ chối mọi đầu vào có thể vượt qua test chỉ kiểm tra đầu vào sai. Cần có test dương xác minh dữ liệu hợp lệ vẫn được chấp nhận.

### 11.5. Test bị bắt exception nhưng vẫn PASS

Nếu test catch mọi lỗi rồi không assertion, runner có thể xem test là thành công. Hãy để exception không mong muốn làm test thất bại hoặc kiểm tra rõ loại, code và trạng thái.

## 12. Mẫu test case kiểm chứng ngoại lệ

### 12.1. Mẫu chung

| Trường | Nội dung |
|---|---|
| ID/tên | Mã và điều kiện gây ngoại lệ |
| Mục tiêu | Quy tắc cần xác minh |
| Căn cứ | Requirement, policy hoặc API contract |
| Tiền điều kiện | Trạng thái, quyền, dữ liệu và dependency |
| Hành động | Request hoặc thao tác kích hoạt |
| Expected trực tiếp | Status, exception type hoặc error code |
| Expected thông báo | Nội dung/translation key theo locale |
| Hậu điều kiện | Trạng thái và dữ liệu phải giữ nguyên hoặc chuyển đổi |
| Negative assertion | Tác động không được xảy ra |
| Observability | Log, metric, trace hoặc audit cần có |
| Bằng chứng | Response, screenshot đã che dữ liệu, ID và trace |

### 12.2. Ví dụ: người dùng không có quyền hủy đơn

| Thuộc tính | Nội dung |
|---|---|
| ID | ORD-CANCEL-AUTH-04 |
| Tiền điều kiện | Đơn thuộc user A, user B đã đăng nhập nhưng không có quyền |
| Hành động | User B gửi yêu cầu hủy đơn |
| Expected API | Response theo contract, ví dụ 403 hoặc 404 |
| Expected UI | Thông báo không thể thực hiện thao tác |
| Hậu điều kiện | Đơn vẫn giữ trạng thái ban đầu |
| Negative assertion | Không tạo cancellation record, refund hoặc event OrderCancelled |
| Security assertion | Không tiết lộ dữ liệu chi tiết của đơn |
| Observability | Log authorization denial có correlation ID, không chứa token |

### 12.3. Ví dụ: số lượng không hợp lệ

| Thuộc tính | Nội dung |
|---|---|
| ID | CART-QTY-VAL-02 |
| Tiền điều kiện | Người dùng có giỏ hàng hợp lệ |
| Hành động | Gửi số lượng bằng 0 |
| Expected API | Validation response và code INVALID_QUANTITY |
| Expected UI | Trường số lượng hiển thị lỗi dễ hiểu |
| Hậu điều kiện | Số lượng lưu không đổi |
| Negative assertion | Không tạo đơn, không giữ tồn kho, không gọi payment |
| Observability | Error category và correlation ID nếu được yêu cầu |

## 13. Ví dụ thực hành: kiểm tra đăng nhập sai

### 13.1. Mục tiêu

Xác minh đăng nhập với mật khẩu sai được từ chối an toàn, người dùng nhận thông báo phù hợp và hệ thống không tạo session.

### 13.2. Dữ liệu

- Tài khoản thử đang hoạt động.
- Mật khẩu đúng được quản lý trong fixture an toàn.
- Mật khẩu sai tổng hợp.
- Locale đã xác định.
- Rate limit và chính sách khóa tài khoản được cấu hình cho test.

### 13.3. Bước thực hiện

1. Ghi nhận trạng thái session ban đầu.
2. Gửi thông tin đăng nhập với mật khẩu sai.
3. Quan sát response API.
4. Quan sát thông báo UI.
5. Kiểm tra session/token và trạng thái tài khoản.
6. Kiểm tra audit/log theo chính sách.

### 13.4. Expected

- API trả kết quả từ chối theo contract.
- Error code thuộc nhóm thông tin đăng nhập không hợp lệ.
- Thông báo không tiết lộ mật khẩu hoặc thông tin nhạy cảm.
- Không có session hoặc access token mới.
- Không thay đổi quyền tài khoản.
- Nếu chính sách có rate limit, bộ đếm được cập nhật đúng.
- Log không ghi mật khẩu hoặc token.
- Correlation ID giúp tìm được sự kiện liên quan.

### 13.5. Phân biệt PASS và FAIL

- PASS: từ chối đúng, không tạo session, không rò rỉ dữ liệu và ghi nhận theo chính sách.
- FAIL: đăng nhập thành công, tạo session, tiết lộ tài khoản không được phép hoặc không áp dụng giới hạn đã yêu cầu.
- BLOCKED: identity provider hoặc môi trường test không sẵn sàng.
- INCONCLUSIVE: response có nhưng không thể xác minh trạng thái session hoặc bằng chứng cần thiết.

## 14. Kiểm thử thông báo lỗi theo nhiều ngôn ngữ và thiết bị

Thông báo có thể khác theo locale, kích thước màn hình và công nghệ hỗ trợ. Không nên chỉ kiểm tra trên một trình duyệt hoặc một ngôn ngữ nếu sản phẩm hỗ trợ nhiều cấu hình.

### 14.1. Ma trận kiểm tra

| Chiều | Ví dụ biến thể | Điều cần xác minh |
|---|---|---|
| Locale | vi-VN, en-US | Đúng ngôn ngữ và thông điệp |
| Định dạng | Dấu phẩy/chấm, ngày/tháng | Giá trị và hướng dẫn không gây hiểu nhầm |
| Viewport | Mobile, tablet, desktop | Thông báo không bị cắt hoặc che |
| Accessibility | Keyboard, screen reader | Lỗi được nhận biết và liên kết đúng |
| Trạng thái UI | Inline, toast, modal | Nội dung và hành động tiếp theo nhất quán |
| Mạng chậm | Response trễ | Không hiển thị lỗi cũ sau khi đã thành công |

### 14.2. Tránh thông báo lỗi lỗi thời

Ví dụ người dùng gửi form, nhận validation error, sửa dữ liệu và gửi lại thành công. Thông báo lỗi cũ cần được xóa hoặc cập nhật đúng. Test nên kiểm tra trạng thái UI sau lần submit tiếp theo, không chỉ lần đầu.

### 14.3. Không làm mất dữ liệu người dùng khi có lỗi

Nếu server từ chối một trường, các trường hợp lệ khác có nên được giữ lại không? Điều này cần được xác định trong UX và requirement. Test nên xác minh dữ liệu đã nhập không bị xóa ngoài ý muốn, đặc biệt với biểu mẫu dài.

## 15. Phân loại và báo cáo kết quả kiểm thử

Một báo cáo lỗi cần tách điều kiện kích hoạt, expected, actual và bằng chứng.

### 15.1. Nội dung báo cáo

- Test ID và phiên bản build.
- Môi trường, locale và cấu hình.
- Tiền điều kiện và dữ liệu đã dùng.
- Hành động tái hiện.
- Expected result.
- Actual result.
- Error code/status và thông báo.
- Trạng thái dữ liệu trước/sau.
- Correlation ID/trace ID.
- Screenshot hoặc log đã loại bỏ thông tin nhạy cảm.
- Tần suất tái hiện và giới hạn quan sát.

### 15.2. Không đánh đồng trạng thái test và mức độ nghiêm trọng

Test PASS/FAIL nói về việc tiêu chí có đạt không. Severity nói về tác động của defect. Một test có thể FAIL vì lỗi hiển thị nhỏ hoặc vì lỗi thanh toán nghiêm trọng. Một test có thể PASS khi hệ thống từ chối giao dịch không đủ điều kiện.

### 15.3. Khi nào cần báo INCONCLUSIVE?

Ví dụ:

- API trả lỗi nhưng môi trường không cho phép kiểm tra trạng thái lưu.
- Log không truy cập được và không có bằng chứng thay thế.
- Provider timeout nên không xác định được giao dịch đã xử lý hay chưa.
- UI không hiển thị do test runner mất kết nối.

Không ép kết quả thành PASS hoặc FAIL nếu bằng chứng chưa đủ. Ghi rõ điều gì còn chưa biết và bước cần thiết để kết luận.

## 16. Anti-patterns khi kiểm chứng ngoại lệ

| Anti-pattern | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra có exception | Bắt nhầm lỗi kỹ thuật không liên quan | Kiểm tra loại và code dự kiến |
| Chỉ kiểm tra HTTP 4xx | Không biết lỗi cụ thể hoặc trạng thái dữ liệu | Assertion status, code, body và hậu điều kiện |
| So sánh toàn bộ thông báo từng ký tự | Test mong manh khi biên tập/bản địa hóa | Kiểm tra code/key và tiêu chí nội dung |
| Catch mọi exception rồi bỏ qua | Test PASS giả | Chỉ bắt loại dự kiến và assertion rõ |
| Không kiểm tra trường hợp hợp lệ | Logic luôn từ chối vẫn có thể PASS | Bổ sung positive test |
| Chỉ nhìn UI | Bỏ sót API hoặc trạng thái dữ liệu sai | Quan sát nhiều lớp theo rủi ro |
| Log mọi lỗi ở ERROR | Nhiễu cảnh báo, khó phát hiện sự cố thật | Severity theo loại và chính sách |
| Log toàn bộ request/response | Rò rỉ PII, token hoặc bí mật | Mask và chỉ ghi trường cần thiết |
| Không kiểm tra side effect | Lỗi vẫn có thể tạo giao dịch hoặc bản ghi | Negative assertion và state check |
| Không xét async | Bỏ sót event hoặc trạng thái đến trễ | Chờ theo điều kiện và deadline |
| Dùng thông báo chung cho mọi lỗi | Người dùng không biết cách xử lý | Mã lỗi ổn định, hướng dẫn phù hợp |
| Báo lỗi mà không có correlation ID | Khó điều tra qua nhiều service | Liên kết request, log và trace |

## 17. Checklist thiết kế assertion và quan sát

### Trước khi viết test

- [ ] Đã xác định ngoại lệ dự kiến và điều kiện kích hoạt.
- [ ] Expected có căn cứ từ requirement, policy hoặc contract.
- [ ] Đã phân biệt business rejection với technical exception.
- [ ] Đã xác định status, error code và loại exception cần kiểm tra.
- [ ] Đã xác định trạng thái và tác dụng phụ phải giữ nguyên.
- [ ] Đã xác định thông báo và locale cần quan sát.

### Khi thực thi

- [ ] Assertion chỉ bao quanh hành động mục tiêu.
- [ ] Async exception được await/return đúng cách.
- [ ] Kiểm tra loại/code cụ thể, tránh catch quá rộng.
- [ ] Kiểm tra cả trường hợp đầu vào hợp lệ.
- [ ] Kiểm tra response và hậu điều kiện quan trọng.
- [ ] Kiểm tra thông báo có thể hiểu và không lộ thông tin.
- [ ] Log/trace có correlation ID và không chứa bí mật.
- [ ] Negative assertion có cửa sổ quan sát phù hợp.

### Khi báo cáo

- [ ] Phân loại PASS/FAIL/BLOCKED/INCONCLUSIVE đúng bằng chứng.
- [ ] Ghi expected và actual rõ ràng.
- [ ] Lưu response, trạng thái và artifact đã mask.
- [ ] Không ghi dữ liệu nhạy cảm vào báo cáo.
- [ ] Nêu giới hạn nếu chưa quan sát được một lớp.

## 18. Bài tập vận dụng

### Bài tập 1 — Đăng nhập sai nhưng test có PASS không?

**Tình huống:** API trả 401 khi mật khẩu sai. Giao diện hiển thị thông báo chung. Không có session mới.

Hãy nêu các assertion cần có để kết luận test đăng nhập sai PASS.

**Gợi ý đáp án:**

- Status và error code đúng contract.
- Thông báo đúng locale, không tiết lộ tài khoản hoặc dữ liệu nhạy cảm.
- Không có session/access token mới.
- Trạng thái tài khoản đúng theo chính sách.
- Log/audit có correlation ID nhưng không ghi mật khẩu.
- Không có tác dụng phụ đăng nhập thành công.

### Bài tập 2 — Assertion exception quá rộng

**Tình huống:** Test dùng assertion “hàm phải ném bất kỳ exception nào” khi số lượng bằng 0. Sau khi sửa code, hàm ném TypeError do truy cập thuộc tính undefined và test vẫn PASS.

Hãy giải thích vấn đề và đề xuất assertion tốt hơn.

**Gợi ý đáp án:**

Assertion quá rộng không phân biệt validation error dự kiến với defect kỹ thuật. Kiểm tra InvalidQuantityError hoặc error code INVALID_QUANTITY, field quantity và thêm test số lượng hợp lệ không ném exception.

### Bài tập 3 — Kiểm tra thông báo và bảo mật

**Tình huống:** Khi reset mật khẩu, hệ thống trả “Email không tồn tại” cho địa chỉ chưa đăng ký.

Những rủi ro nào cần xem xét? Có thể kiểm tra thế nào?

**Gợi ý đáp án:**

Thông báo có thể cho phép dò tài khoản. Cần xác nhận chính sách bảo mật về thông báo chung, kiểm tra nội dung response không phân biệt tài khoản tồn tại/không tồn tại nếu chính sách yêu cầu, đồng thời xác minh không gửi token hoặc email trái phép và log không chứa dữ liệu nhạy cảm.

### Bài tập 4 — Lỗi API nhưng dữ liệu đã thay đổi

**Tình huống:** API cập nhật hồ sơ trả 422 vì trường phone không hợp lệ, nhưng trường address đã được lưu.

Hãy xác định câu hỏi cần làm rõ và assertion.

**Gợi ý đáp án:**

Cần biết API có yêu cầu cập nhật nguyên tử hay cho phép cập nhật từng phần. Nếu contract yêu cầu atomic, expected là không trường nào thay đổi. Test cần so sánh snapshot trước/sau, status, error code, field error và audit. Nếu partial update được cho phép, cần xác minh chính xác trường nào được cập nhật và response mô tả kết quả đó.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Một API trả 400 có luôn làm test FAIL không?  
**Đáp án:** Không. Nếu test đang xác minh từ chối một request không hợp lệ và mọi expected đều đạt, test có thể PASS.

**Câu 2.** Vì sao cần kiểm tra loại exception hoặc error code?  
**Đáp án:** Để phân biệt ngoại lệ dự kiến với lỗi kỹ thuật không liên quan và tránh false positive.

**Câu 3.** Khi nào nên kiểm tra toàn bộ nội dung thông báo chính xác?  
**Đáp án:** Khi câu chữ là yêu cầu đã được duyệt, chẳng hạn nội dung pháp lý hoặc hợp đồng; nếu không, ưu tiên code/key và tiêu chí ngữ nghĩa ổn định.

**Câu 4.** Log ERROR có chứng minh hệ thống xử lý lỗi đúng không?  
**Đáp án:** Không. Cần kiểm tra expected nghiệp vụ, trạng thái và bằng chứng; severity chỉ phản ánh quy ước ghi nhận.

**Câu 5.** Vì sao cần negative assertion sau ngoại lệ?  
**Đáp án:** Để chứng minh không có side effect sai như tạo đơn, charge, session hoặc thay đổi dữ liệu trái phép.

**Câu 6.** Thông báo lỗi có thể lộ thông tin gì?  
**Đáp án:** Stack trace, SQL, secret, token, dữ liệu cá nhân hoặc sự tồn tại của tài khoản/tài nguyên nếu chính sách yêu cầu che giấu.

**Câu 7.** Khi không quan sát được trạng thái lưu sau lỗi, nên kết luận thế nào?  
**Đáp án:** INCONCLUSIVE hoặc BLOCKED tùy nguyên nhân; ghi rõ lớp bằng chứng còn thiếu thay vì tự kết luận PASS.

## Ghi nhớ

Ngoại lệ dự kiến là một phần của hành vi cần kiểm thử. Khi người dùng nhập sai, thiếu quyền, gặp xung đột hoặc dependency từ chối, test có thể PASS nếu hệ thống trả đúng loại lỗi, thông báo phù hợp, giữ trạng thái an toàn và không tạo side effect trái quy tắc.

Hãy assertion có mục tiêu: loại exception, error code, status, cấu trúc response, nội dung theo locale, hậu điều kiện và negative assertion. Quan sát UI, API, dữ liệu, event, log, metric và trace theo rủi ro. Không bắt mọi exception, không chỉ kiểm tra status, không để thông báo hoặc log làm lộ bí mật. Nếu bằng chứng chưa đủ, báo INCONCLUSIVE hoặc BLOCKED và ghi rõ giới hạn. Một kết quả kiểm thử đáng tin cậy giải thích được **lỗi nào đã được dự kiến, hệ thống đã phản ứng ra sao và bằng chứng nào xác nhận điều đó**.

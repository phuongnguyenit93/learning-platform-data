# Giá trị lỗi, mã trạng thái và ngoại lệ khi mô hình có hỗ trợ

## 1. Vì sao runtime cần nhiều cách biểu diễn lỗi?

Một thao tác của chương trình có thể thành công, thất bại hoặc chỉ hoàn tất một phần. Đọc file có thể gặp quyền truy cập bị từ chối; gửi request có thể hết thời gian chờ; một task có thể bị hủy; dữ liệu đầu vào có thể không hợp lệ; một dịch vụ phụ thuộc có thể tạm thời không hoạt động. Runtime và ứng dụng cần biểu diễn kết quả để caller biết điều gì đã xảy ra và quyết định bước tiếp theo.

Có nhiều cách biểu diễn:

- **Giá trị lỗi (error value/result):** lỗi là một phần của giá trị trả về, được caller kiểm tra tường minh.
- **Mã lỗi hoặc mã trạng thái (error/status code):** một giá trị có quy ước cho biết kết quả thuộc loại nào; có thể đi kèm dữ liệu chi tiết.
- **Ngoại lệ (exception):** nếu mô hình thực thi hỗ trợ, lỗi có thể được phát ra khỏi thao tác và truyền ngược qua call stack tới handler phù hợp.

Các cách này không loại trừ nhau. Một API có thể trả result object chứa status code; một exception có thể mang error code; một ranh giới giao thức có thể chuyển exception nội bộ thành status response. Điều quan trọng là xác định **ai chịu trách nhiệm kiểm tra lỗi, lỗi được truyền qua ranh giới nào và khi nào chương trình có thể phục hồi an toàn**.

Bài học thuộc chương **Lỗi và phục hồi** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Ngoại lệ chỉ là một mô hình được một số ngôn ngữ/runtime hỗ trợ; nhiều hệ thống dùng error value, status code hoặc callback completion mà không có exception.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Error value** | Giá trị biểu diễn lỗi được trả về hoặc lưu trong kết quả |
| **Result** | Kết quả có thể biểu diễn nhánh thành công hoặc thất bại |
| **Error code** | Mã ổn định dùng để nhận diện loại lỗi |
| **Status code** | Mã trạng thái mô tả kết quả của thao tác, request hoặc giao thức |
| **Exception** | Cơ chế truyền lỗi theo luồng điều khiển không cục bộ khi runtime hỗ trợ |
| **Error propagation** | Quá trình truyền lỗi qua các lớp/hàm/thành phần |
| **Error boundary** | Ranh giới chịu trách nhiệm chuyển lỗi sang dạng phù hợp hoặc quyết định xử lý |
| **Recovery** | Hành động đưa chương trình/hệ thống về trạng thái có thể tiếp tục |
| **Root cause** | Nguyên nhân gốc dẫn tới lỗi quan sát được |
| **Error context** | Thông tin giúp xác định thao tác, tài nguyên và hoàn cảnh gây lỗi |

**Lỗi không chỉ là một chuỗi thông báo.** Chương trình cần thông tin máy có thể xử lý ổn định, còn con người cần ngữ cảnh đủ rõ để chẩn đoán.

## 2. Phân biệt failure, error, fault và exception

Các thuật ngữ này đôi khi được dùng thay thế trong hội thoại, nhưng có thể phân biệt để lập luận rõ hơn:

- **Fault:** khiếm khuyết hoặc điều kiện sai trong phần mềm/hệ thống, ví dụ sai giả định, hỏng thiết bị hoặc cấu hình lỗi.
- **Error:** trạng thái hoặc kết quả sai xuất hiện do fault hoặc điều kiện bất lợi.
- **Failure:** dịch vụ không đáp ứng yêu cầu đã cam kết, ví dụ request thất bại hoặc kết quả sai được trả ra ngoài.
- **Exception:** một cơ chế biểu diễn/truyền lỗi trong một số mô hình runtime.

Ví dụ, một file bị xóa ngoài dự kiến là điều kiện gây lỗi; thao tác đọc trả `NOT_FOUND` là error result; nếu dịch vụ không thể hoàn thành request thì đó là failure ở góc nhìn caller. Runtime có exception hay không chỉ quyết định một cách truyền lỗi, không thay đổi bản chất của failure.

Không phải mọi lỗi đều do bug. Lỗi có thể đến từ input không hợp lệ, mạng gián đoạn, hết dung lượng, quyền truy cập, giới hạn quota hoặc hành động hủy hợp lệ của người dùng.

## 3. Giá trị lỗi và Result: lỗi là một nhánh của kết quả

### 3.1. Mô hình kết quả tường minh

Một thao tác có thể trả một trong hai nhánh:

~~~text
Result:
    Success(value)
    Failure(error)

read_configuration(path):
    if file_not_found:
        return Failure(NOT_FOUND)
    if permission_denied:
        return Failure(PERMISSION_DENIED)
    return Success(configuration)
~~~

Caller phải kiểm tra nhánh trước khi dùng giá trị:

~~~text
result = read_configuration(path)

if result is Success:
    use(result.value)
else:
    handle(result.error)
~~~

Đây là giả mã khái niệm. Một số API biểu diễn bằng cặp `(value, error)`, một số dùng tagged union, discriminated result, error object hoặc status + output parameter.

### 3.2. Ưu điểm

- Luồng lỗi hiện rõ tại điểm gọi.
- Caller nhìn thấy các trường hợp thất bại trong kiểu dữ liệu/API.
- Không cần cơ chế exception của ngôn ngữ.
- Có thể buộc caller xử lý hoặc chuyển tiếp kết quả theo convention của API.
- Phù hợp với thao tác thường xuyên có lỗi dự kiến như parse, lookup, I/O và validation.

### 3.3. Hạn chế

- Caller có thể quên kiểm tra kết quả.
- Nhiều tầng phải chuyển tiếp error value có thể làm code dài.
- Nếu chỉ trả một mã chung, thông tin nguyên nhân có thể bị mất.
- Lỗi không được xử lý có thể bị bỏ qua nếu API không có cơ chế bắt buộc.

Result không tự bảo đảm chương trình phục hồi đúng. Nó chỉ làm nhánh thất bại trở thành một phần tường minh của giao diện.

## 4. Mã lỗi và mã trạng thái

### 4.1. Error code

Error code nhận diện một loại lỗi theo quy ước ổn định. Ví dụ:

| Mã minh họa | Ý nghĩa |
|---|---|
| `NOT_FOUND` | Không tìm thấy tài nguyên |
| `PERMISSION_DENIED` | Không đủ quyền |
| `INVALID_INPUT` | Dữ liệu đầu vào không hợp lệ |
| `RESOURCE_EXHAUSTED` | Hết hoặc vượt giới hạn tài nguyên |
| `TIMEOUT` | Không hoàn tất trong thời hạn |
| `CANCELLED` | Thao tác bị yêu cầu dừng |
| `UNAVAILABLE` | Thành phần phụ thuộc hiện không sẵn sàng |
| `INTERNAL` | Lỗi nội bộ không được phân loại cụ thể hơn ở ranh giới này |

Các tên trên chỉ là ví dụ. Hệ thống nên định nghĩa namespace, phạm vi và tính ổn định của mã.

### 4.2. Status code

Status code có thể mô tả trạng thái của:

- Một lần gọi hàm hoặc system call.
- Một thao tác I/O.
- Một process khi kết thúc.
- Một request/response HTTP hoặc RPC.
- Một transaction hoặc job.
- Một message trong broker.

Status code không phải lúc nào cũng chỉ biểu diễn lỗi. Nó có thể biểu thị thành công, đang xử lý, cần retry, kết quả rỗng hoặc trạng thái trung gian.

### 4.3. Error code khác status code ở mục đích

Error code thường trả lời “lỗi thuộc loại nào?”. Status code thường trả lời “thao tác/request đang ở trạng thái nào?”. Một API có thể có status `FAILED` và error code `PERMISSION_DENIED`; status cho biết kết quả thất bại, error code cho biết lý do.

### 4.4. Mã số và mã ký hiệu

Mã có thể là số nguyên, enum, chuỗi ký hiệu hoặc định danh có namespace. Mã số gọn và dễ truyền trong protocol; mã ký hiệu dễ đọc và dễ debug. Dù chọn dạng nào, không nên để ý nghĩa thay đổi tùy theo phiên bản mà không có versioning hoặc compatibility policy.

## 5. Error object: mã lỗi cần đi cùng ngữ cảnh

Một lỗi hữu ích thường cần nhiều hơn một code:

~~~text
Error:
    code: PERMISSION_DENIED
    message: "Cannot read configuration"
    operation: "open"
    resource: "/etc/service/config"
    cause: OS_PERMISSION_ERROR
    retryable: false
    correlation_id: "..."
~~~

Các trường có thể gồm:

| Trường | Mục đích |
|---|---|
| **code** | Phân loại máy có thể xử lý |
| **message** | Mô tả ngắn cho người vận hành/developer |
| **operation** | Thao tác thất bại |
| **resource** | Tài nguyên liên quan, nếu an toàn để ghi |
| **cause** | Lỗi cấp thấp hơn hoặc nguyên nhân trước đó |
| **retryable** | Gợi ý lỗi có thể thử lại theo policy hay không |
| **correlation/trace ID** | Liên kết log, trace và request |
| **details** | Thông tin bổ sung có cấu trúc |

Không phải mọi lỗi đều cần mọi trường. Cần tránh đưa password, token, secret, dữ liệu cá nhân hoặc payload nhạy cảm vào message/log. Error object nên giữ đủ context để chẩn đoán nhưng không làm lộ thông tin không cần thiết.

## 6. Ngoại lệ (exception): truyền lỗi qua call stack

### 6.1. Exception là gì?

Trong ngôn ngữ/runtime có hỗ trợ exception, một thao tác có thể phát sinh exception thay vì trả về error value bình thường. Luồng điều khiển rời khỏi vị trí hiện tại và tìm handler phù hợp theo quy tắc của runtime.

~~~text
caller():
    try:
        load_configuration()
        start_service()
    catch ConfigurationError:
        use_fallback_configuration()
    catch Error:
        report_failure()
~~~

Đây là giả mã. Cú pháp, loại exception và quy tắc tìm handler khác nhau giữa các ngôn ngữ.

### 6.2. Stack unwinding

Trong nhiều runtime có exception, khi exception truyền ngược qua call stack, runtime thực hiện **stack unwinding**: rời các frame và chạy cleanup handler/destructor/finally/defer theo quy tắc của môi trường. Quá trình này có thể giải phóng lock, file handle hoặc tài nguyên đã đăng ký cleanup.

Không nên giả định mọi runtime đều có stack unwinding hoặc cleanup tự động. Với mô hình không có exception, cleanup thường được viết tường minh trên mọi nhánh lỗi hoặc gom vào một cơ chế `defer`/scope guard/finally tương ứng nếu môi trường hỗ trợ.

### 6.3. Ưu điểm

- Không phải truyền error value qua mọi tầng trung gian nếu tầng đó không thể xử lý.
- Có thể gom xử lý tại error boundary.
- Hữu ích cho lỗi bất thường hoặc lỗi không thể xử lý cục bộ.
- Có thể giữ cause chain và stack trace theo khả năng runtime.

### 6.4. Hạn chế

- Luồng lỗi có thể khó nhìn thấy tại điểm gọi.
- Exception không được bắt đúng có thể làm task/process kết thúc.
- Unwinding và cleanup có chi phí, đặc biệt khi exception được dùng cho luồng điều khiển bình thường.
- Exception có thể đi qua nhiều tầng không liên quan và bị bắt quá rộng.
- Không phải mọi ngôn ngữ/runtime đều hỗ trợ exception.

Exception là một cơ chế truyền lỗi, không phải chính sách phục hồi. Catch một exception chỉ xử lý được lỗi nếu caller biết trạng thái nào đã thay đổi và có thể tiếp tục an toàn.

## 7. Khi nào dùng error value, status code hoặc exception?

| Tình huống | Cách biểu diễn thường phù hợp | Lý do |
|---|---|---|
| Parse input có thể không hợp lệ | Result/error value | Thất bại là kết quả dự kiến cần caller xử lý |
| Tra cứu có thể không tìm thấy | Result hoặc status + value | Không tìm thấy có thể là nhánh nghiệp vụ bình thường |
| System/API call cấp thấp | Error code/status code | Phù hợp contract của OS/API |
| Gọi hàm trong runtime có exception | Exception cho lỗi cần truyền lên boundary | Tránh lặp chuyển tiếp lỗi qua tầng không xử lý |
| Giao tiếp qua network | Protocol status + structured error payload | Phải truyền được qua process/máy khác |
| Process kết thúc | Exit status/code | Báo kết quả cho shell, supervisor hoặc caller |
| Hủy task hoặc timeout | Cancellation/timeout result hoặc exception chuyên biệt | Đây là trạng thái điều khiển cần phân biệt với lỗi nội bộ |
| Lỗi bất biến nội bộ bị phá vỡ | Fatal error/panic/exception tùy runtime | Tiếp tục có thể tạo dữ liệu sai hoặc nguy hiểm |

Không có quy tắc bắt buộc rằng một dự án chỉ được chọn một cách. Có thể dùng error value ở tầng thấp, exception trong tầng ứng dụng và status code ở ranh giới RPC. Điều cần có là mapping rõ ràng giữa các tầng.

## 8. Phân loại lỗi trước khi quyết định phục hồi

Không nên xử lý mọi lỗi bằng cùng một hành động. Một taxonomy thực dụng:

| Nhóm | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| **Validation/input** | Thiếu field, định dạng sai | Trả lỗi cho caller; không retry nguyên trạng |
| **Not found** | File hoặc record không tồn tại | Xử lý theo nghiệp vụ; có thể là kết quả bình thường |
| **Permission/security** | Không đủ quyền, xác thực thất bại | Từ chối; không retry mù |
| **Transient** | Network reset, service tạm unavailable | Có thể retry có giới hạn nếu thao tác an toàn |
| **Resource exhaustion** | Hết memory, connection, quota | Giảm tải, backpressure hoặc từ chối |
| **Timeout** | Quá deadline | Hủy/đánh dấu kết quả không còn cần; xác minh trạng thái nếu side effect có thể đã xảy ra |
| **Cancellation** | Caller hoặc supervisor yêu cầu dừng | Dừng hợp tác và cleanup; thường không báo như lỗi hệ thống |
| **Conflict/concurrency** | Version mismatch, optimistic lock conflict | Đọc lại state và thử lại theo quy tắc nghiệp vụ |
| **Permanent dependency error** | Schema mismatch, endpoint không tồn tại | Sửa cấu hình/code; không retry liên tục |
| **Invariant/programming fault** | Null state ngoài dự kiến, corruption | Dừng phạm vi bị ảnh hưởng, ghi nhận và điều tra |

### 8.1. Expected error và unexpected failure

Lỗi dự kiến là một nhánh đã được API tính tới: invalid input, not found, duplicate key hoặc conflict. Unexpected failure là tình trạng mà code không kỳ vọng, có thể do bug, corruption hoặc dependency hỏng bất thường.

Không nên dùng exception hoặc log mức nghiêm trọng cho mọi kết quả nghiệp vụ bình thường. Ngược lại, không nên biến lỗi invariant nghiêm trọng thành một status chung rồi tiếp tục chạy như không có gì xảy ra.

### 8.2. Transient và permanent

Transient error có thể tự hết sau một khoảng thời gian, như network timeout do sự cố ngắn. Permanent error không tự hết khi retry cùng input, như invalid schema hoặc permission bị từ chối. Phân loại sai làm retry gây tải thừa hoặc bỏ cuộc quá sớm.

### 8.3. Cancellation không nhất thiết là failure

Người dùng đóng màn hình hoặc supervisor dừng task có thể là luồng điều khiển bình thường. Nên biểu diễn cancellation riêng để không ghi nhận nó như lỗi hệ thống, không kích hoạt retry và không làm tăng error rate sai lệch.

## 9. Error propagation: lỗi đi qua những tầng nào?

Một request có thể đi qua nhiều lớp:

~~~mermaid
flowchart TD
    A["API / caller"] --> B["Application service"]
    B --> C["Domain operation"]
    C --> D["Storage / network adapter"]
    D --> E["OS / runtime"]
    E --> F["Failure occurs"]
    F --> D
    D --> C
    C --> B
    B --> A
~~~

Mỗi tầng cần quyết định:

1. Lỗi có thể xử lý tại đây không?
2. Nếu không, có thể truyền nguyên trạng lên không?
3. Có cần thêm context của thao tác hiện tại không?
4. Có cần chuyển sang error type/status của tầng này không?
5. Có tài nguyên hoặc trạng thái nào phải cleanup/rollback không?

### 9.1. Giữ nguyên cause

Khi chuyển lỗi cấp thấp thành lỗi cấp cao, nên giữ cause chain:

~~~text
ServiceUnavailable
    caused_by: DatabaseConnectionFailed
        caused_by: SocketTimeout
~~~

Caller nghiệp vụ có thể chỉ cần biết `SERVICE_UNAVAILABLE`; operator vẫn cần nguyên nhân sâu hơn để chẩn đoán. Nếu thay thế lỗi mà bỏ cause, thông tin điều tra có thể mất.

### 9.2. Thêm context nhưng không làm sai nguyên nhân

Một lớp có thể bổ sung operation, resource hoặc request ID:

~~~text
Error:
    code: CONFIGURATION_LOAD_FAILED
    operation: "load service configuration"
    cause: PERMISSION_DENIED
~~~

Không nên đổi mọi lỗi thành `INTERNAL` quá sớm hoặc tạo message mới mà bỏ mã/cause gốc. Hãy giữ lỗi gốc bên trong và ánh xạ mã công khai ở boundary khi cần.

### 9.3. Không nuốt lỗi

Mẫu nguy hiểm:

~~~text
try_operation()
catch any_error:
    continue_as_if_successful()
~~~

Nếu lỗi làm state chưa được cập nhật, tiếp tục như thành công có thể tạo dữ liệu sai. Nếu một lỗi được bỏ qua có chủ đích, code cần giải thích vì sao trạng thái vẫn hợp lệ và nên ghi nhận ở mức quan sát phù hợp.

## 10. Error boundary: nơi chuyển lỗi sang hợp đồng bên ngoài

Error boundary là điểm mà lỗi nội bộ được chuyển thành dạng phù hợp với caller hoặc môi trường:

- API boundary chuyển lỗi domain thành response/status code.
- Process boundary chuyển kết quả cuối thành exit code.
- Worker boundary ghi nhận job failure và quyết định retry/dead-letter.
- Plugin/module boundary chuyển exception nội bộ thành error object ổn định.
- UI boundary hiển thị thông báo có thể hiểu được và giữ chi tiết kỹ thuật trong log.

### 10.1. Không để lỗi nội bộ rò rỉ tùy tiện

Không nên gửi stack trace, đường dẫn nội bộ, câu truy vấn, token hoặc chi tiết cấu hình nhạy cảm tới người dùng cuối. Boundary nên trả mã ổn định và thông điệp an toàn, còn log nội bộ giữ cause và correlation ID theo chính sách bảo mật.

### 10.2. Mapping cần ổn định

Nếu một lỗi nội bộ được ánh xạ sang status công khai, mapping nên nhất quán giữa các phiên bản. Caller thường viết logic dựa trên error code, không nên phải parse chuỗi message để quyết định retry hoặc hiển thị.

### 10.3. Boundary cuối cùng phải có fallback

Nếu không có handler phù hợp, runtime hoặc process có thể kết thúc. Ở các hệ thống cần độ tin cậy, nên có handler cấp cao nhất để ghi nhận lỗi chưa xử lý, dọn tài nguyên có thể dọn an toàn và kết thúc phạm vi bị lỗi theo chính sách. Không nên bắt mọi lỗi rồi tiếp tục nếu state đã không còn đáng tin cậy.

## 11. Retry: chỉ thử lại khi có cơ sở

### 11.1. Retry phù hợp với lỗi nào?

Retry thường phù hợp với lỗi transient và thao tác có thể thực hiện lại an toàn. Ví dụ, đọc dữ liệu idempotent có thể retry khi kết nối bị reset. Nhưng gửi một lệnh thanh toán hoặc tạo tài nguyên có side effect cần cơ chế idempotency trước khi retry.

### 11.2. Exponential backoff và jitter

Một policy phổ biến tăng thời gian chờ theo số lần retry:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
delay = random_between(0, delay)   // jitter
~~~

Jitter giảm khả năng nhiều client retry cùng lúc. Cần có maximum attempts, overall deadline và retry budget; không retry vô hạn.

### 11.3. Idempotency

Một thao tác idempotent có thể được thực hiện lại mà kết quả hiệu ứng cuối vẫn tương đương một lần thực hiện. Với thao tác không idempotent, có thể dùng request ID/idempotency key để server nhận biết retry của cùng yêu cầu và trả lại kết quả trước đó.

### 11.4. Timeout không chứng minh thao tác thất bại

Caller có thể timeout sau khi server đã commit nhưng trước khi response về. Nếu retry mù, side effect có thể xảy ra hai lần. Cần truy vấn trạng thái, idempotency key hoặc transaction protocol để giải quyết kết quả không chắc chắn.

## 12. Cleanup, rollback và tính nhất quán sau lỗi

Khi thao tác thất bại, chương trình phải xác định tài nguyên và trạng thái nào đã thay đổi:

- File handle, socket, lock hoặc connection.
- Memory buffer, temporary object và task.
- Transaction hoặc partial update.
- Reservation/permit trong semaphore.
- Entry đã ghi vào queue hoặc message broker.
- Side effect đã gửi tới hệ thống ngoài.

### 12.1. Cleanup tài nguyên

Nếu runtime hỗ trợ scope cleanup như destructor, `finally`, `defer` hoặc context guard, hãy dùng theo semantics của môi trường để giải phóng tài nguyên khi success hoặc error. Nếu không, phải viết đường cleanup tường minh cho mọi nhánh.

### 12.2. Rollback không phải lúc nào cũng có

Database transaction có thể rollback các thay đổi chưa commit. Nhưng gửi email, gọi API bên ngoài hoặc ghi message tới hệ thống khác có thể không đảo ngược được. Không nên giả định một thao tác nhiều bước có thể rollback toàn bộ như transaction cục bộ.

### 12.3. Compensating action

Trong workflow nhiều hệ thống, nếu một bước sau thất bại, có thể cần hành động bù (compensation), ví dụ hủy reservation đã tạo hoặc phát lệnh hoàn tiền. Compensation không xóa lịch sử sự kiện đã xảy ra; nó tạo một hành động mới đưa nghiệp vụ về trạng thái chấp nhận được.

### 12.4. Cleanup có thể thất bại

Nếu lỗi chính xảy ra rồi cleanup cũng thất bại, cần giữ cả hai thông tin. Thông thường lỗi chính là nguyên nhân khiến thao tác thất bại; cleanup failure nên được đính kèm/log riêng để không che mất lỗi ban đầu.

## 13. Lỗi trong thao tác bất đồng bộ

Với task/future/promise hoặc callback, lỗi có thể xuất hiện sau khi hàm khởi tạo đã trả về:

~~~text
task = start_async_operation()

// Một thời gian sau:
task completes with Success(value)
// hoặc
task completes with Failure(error)
~~~

Caller phải quan sát completion result hoặc đăng ký error handler. Nếu bỏ qua future/task, lỗi có thể trở thành unobserved failure, chỉ được runtime ghi log hoặc thậm chí bị mất tùy nền tảng.

### 13.1. Error propagation qua await/continuation

Một async operation có thể truyền lỗi qua task result. Khi caller await, lỗi có thể được trả thành error value hoặc được ném lại dưới dạng exception tùy mô hình runtime. Cần hiểu API cụ thể.

### 13.2. Lỗi trong callback

Nếu callback được gọi từ event loop, exception không nhất thiết quay lại caller ban đầu vì caller đã kết thúc. Runtime cần error boundary cho event loop hoặc callback phải tự gửi lỗi vào error channel.

### 13.3. Cancellation và timeout

Task bị cancel không nhất thiết là lỗi kỹ thuật. Timeout là việc không đạt deadline; operation underlying có thể vẫn đang chạy. Cần truyền cancellation tới tầng dưới khi có thể và bảo đảm cleanup/permit release đúng một lần.

## 14. Process exit code và kết quả của chương trình

Khi process kết thúc, nó có thể trả **exit status/code** cho shell, parent process, service manager hoặc job scheduler:

- Mã 0 thường được quy ước là thành công.
- Mã khác 0 thường biểu thị một dạng thất bại hoặc kết quả đặc biệt.
- Ý nghĩa chi tiết của các mã do chương trình và môi trường quy định.

Không nên dùng một mã duy nhất cho mọi lỗi nếu caller cần phân biệt cách xử lý. Nhưng cũng không nên tạo hàng trăm mã khó quản lý. Có thể định nghĩa nhóm mã ổn định, tài liệu hóa và giữ message/log chi tiết ở kênh riêng.

Exit code là kết quả ở process boundary; nó không thay thế error handling bên trong process. Một process có thể xử lý nhiều request, ghi log từng request lỗi nhưng vẫn kết thúc với exit code 0 nếu nhiệm vụ tổng thể hoàn tất theo policy.

## 15. Status code ở ranh giới API và giao thức

API hoặc protocol thường dùng status để truyền kết quả qua process/network boundary. Ví dụ:

- Request hợp lệ và xử lý thành công.
- Caller gửi dữ liệu sai.
- Caller không có quyền.
- Resource không tồn tại.
- Server đang quá tải hoặc tạm unavailable.
- Request cần xác thực.
- Kết quả đang được xử lý bất đồng bộ.

### 15.1. Status và error payload

Một response có thể gồm:

~~~text
Response:
    status: FAILED
    error:
        code: RESOURCE_EXHAUSTED
        message: "Service is temporarily busy"
        retry_after: 2
        correlation_id: "..."
~~~

Status cho biết kết quả tổng quát; error payload cung cấp mã và chi tiết. Caller nên dựa vào code/metadata ổn định thay vì parse message.

### 15.2. Phân biệt lỗi caller và lỗi server

Input sai hoặc thiếu quyền thường cần caller sửa request/quyền. Server unavailable hoặc resource exhausted có thể tạm thời. Mapping status sai có thể khiến client retry lỗi vĩnh viễn hoặc không retry lỗi transient.

### 15.3. Không làm lộ chi tiết nội bộ

Response công khai nên cung cấp thông tin đủ để caller hành động nhưng không để lộ stack trace, path nội bộ, secret hoặc cấu trúc hạ tầng. Dùng correlation ID để operator tra cứu log an toàn.

## 16. Error handling ở nhiều mức: local, request và process

Có thể tổ chức xử lý theo ba phạm vi:

| Phạm vi | Ví dụ | Trách nhiệm |
|---|---|---|
| **Local operation** | Parse field, đọc file, gọi dependency | Kiểm tra kết quả, cleanup và xử lý lỗi dự kiến |
| **Request/job boundary** | Một request hoặc background job thất bại | Chuyển lỗi sang status, quyết định retry/dead-letter hoặc báo caller |
| **Process/service boundary** | Lỗi không xử lý được, invariant bị phá vỡ | Ghi nhận, dừng an toàn hoặc restart theo supervisor policy |

Không nên để mọi lỗi nhỏ làm process chết nếu có thể xử lý cục bộ an toàn. Ngược lại, không nên giữ process tiếp tục chạy khi state toàn cục đã bị corruption hoặc invariant nền tảng bị phá vỡ.

## 17. Logging, diagnostics và error context

Một lỗi có ích cho chẩn đoán cần được liên kết với request, operation và cause:

~~~text
timestamp
severity
error_code
operation
resource_id
request_id / correlation_id
cause
retry_attempt
component
~~~

### 17.1. Phân biệt log message và error code

Message dành cho người đọc có thể thay đổi cách diễn đạt, dịch ngôn ngữ hoặc bổ sung context. Error code nên ổn định để dashboard, alert và caller logic không bị phụ thuộc vào câu chữ.

### 17.2. Severity

Có thể dùng các mức như debug, info, warning, error và critical/fatal. Severity nói về mức độ cần chú ý, không thay thế loại lỗi. Một `NOT_FOUND` có thể là info trong thao tác lookup tùy chọn, nhưng là error nếu tài nguyên bắt buộc phải tồn tại.

### 17.3. Tránh log trùng ở mọi tầng

Nếu mỗi tầng vừa log vừa ném lại cùng một lỗi, một failure có thể tạo hàng chục bản log giống nhau. Nên xác định tầng nào chịu trách nhiệm log cuối cùng; các tầng khác bổ sung context hoặc truyền lỗi lên.

### 17.4. Bảo vệ dữ liệu nhạy cảm

Không ghi password, access token, session secret, dữ liệu cá nhân hoặc toàn bộ payload nhạy cảm vào error message. Mask/redact trường cần thiết và giới hạn quyền truy cập log.

## 18. Những anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| **Catch-all rồi bỏ qua** | Lỗi bị che, state có thể không hợp lệ | Chỉ bắt lỗi có thể xử lý; nếu không, truyền tiếp |
| **Trả một mã lỗi chung** | Caller không biết nên sửa input, retry hay dừng | Dùng code ổn định theo nhóm lỗi |
| **Parse message để quyết định** | Message có thể đổi hoặc dịch | Dùng error code và structured fields |
| **Retry mọi lỗi** | Retry lỗi permanent và khuếch đại tải | Phân loại transient/permanent, giới hạn retry |
| **Retry không idempotency** | Side effect có thể lặp | Dùng idempotency key/deduplication |
| **Bắt exception quá rộng** | Có thể che bug hoặc lỗi invariant | Bắt tại boundary phù hợp và giữ cause |
| **Ném exception cho nhánh bình thường** | Làm luồng điều khiển khó đọc, có overhead | Dùng result/status cho expected outcome nếu phù hợp |
| **Nuốt cancellation** | Task tiếp tục giữ tài nguyên sau khi caller dừng chờ | Propagate cancellation và cleanup |
| **Log stack trace cho người dùng** | Lộ thông tin nội bộ | Trả thông báo an toàn và correlation ID |
| **Đổi lỗi cấp thấp nhưng bỏ cause** | Mất root cause | Giữ cause chain và thêm context |
| **Tiếp tục sau invariant failure** | Có thể làm hỏng dữ liệu thêm | Dừng phạm vi bị ảnh hưởng theo policy |
| **Log cùng lỗi ở mọi tầng** | Tạo nhiễu và tăng chi phí | Chọn một error boundary chịu trách nhiệm log |

## 19. Ví dụ: một API dùng result nội bộ, exception tùy runtime và status bên ngoài

Giả sử service tải cấu hình rồi khởi tạo một thành phần:

~~~text
load_configuration(path) -> Result<Config, Error>

start_component(config):
    may return Result or raise ComponentStartError

handle_request(request):
    result = load_configuration(config_path)
    if result is Failure:
        return map_error_to_response(result.error)

    try:
        start_component(result.value)
    catch ComponentStartError as error:
        return map_error_to_response(error)

    return SuccessResponse
~~~

Đây là giả mã kết hợp nhiều kiểu biểu diễn. Nếu runtime không hỗ trợ exception, `start_component` cũng có thể trả `Result`. Điều quan trọng là boundary `handle_request` chuyển lỗi nội bộ thành response có status và error code ổn định.

Mapping minh họa:

| Lỗi nội bộ | Kết quả API minh họa | Hành động caller |
|---|---|---|
| `INVALID_CONFIGURATION` | Client/input error | Sửa cấu hình/request |
| `PERMISSION_DENIED` | Authorization error | Kiểm tra quyền |
| `DEPENDENCY_UNAVAILABLE` | Temporary unavailable | Retry có backoff nếu an toàn |
| `RESOURCE_EXHAUSTED` | Overloaded | Giảm tốc hoặc thử lại sau |
| `INVARIANT_VIOLATION` | Internal failure | Báo vận hành; không retry mù |

## 20. Quy trình thiết kế và xử lý lỗi

Khi xây API hoặc một luồng công việc, có thể đi theo các bước:

1. Liệt kê các điều kiện thất bại có thể xảy ra.
2. Phân loại expected, transient, permanent, cancellation và fatal.
3. Chọn cách biểu diễn phù hợp: Result, error code/status hoặc exception nếu có hỗ trợ.
4. Định nghĩa mã ổn định và cấu trúc error context.
5. Xác định tầng nào có đủ thông tin để phục hồi.
6. Truyền lỗi qua boundary mà vẫn giữ cause và context.
7. Cleanup/rollback hoặc compensation cho trạng thái đã thay đổi.
8. Chỉ retry khi có deadline, budget và idempotency phù hợp.
9. Ghi log/trace ở nơi có trách nhiệm, tránh lộ dữ liệu nhạy cảm.
10. Kiểm thử cả lỗi chính, lỗi cleanup và lỗi xảy ra quanh timeout/cancellation.

### 20.1. Kiểm thử đường lỗi

Không chỉ test nhánh thành công. Nên kiểm tra:

- Input sai hoặc thiếu.
- Permission denied và resource not found.
- Timeout trước và sau khi side effect có thể đã xảy ra.
- Partial I/O hoặc dependency reset.
- Retry bị hết budget.
- Cancellation khi đang giữ resource.
- Cleanup failure.
- Exception không được xử lý ở tầng dự kiến.
- Error mapping ở API/process boundary.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mọi runtime đều có exception.” | Nhiều môi trường chỉ dùng error value, status code hoặc callback result. |
| “Error code và status code là một.” | Error code phân loại nguyên nhân; status code mô tả kết quả/trạng thái theo contract. |
| “Có exception là không cần error value.” | Expected failure vẫn có thể được biểu diễn tường minh bằng Result. |
| “Bắt exception nghĩa là đã phục hồi.” | Chỉ phục hồi khi trạng thái và tài nguyên đã được đưa về mức hợp lệ. |
| “Mọi lỗi đều nên retry.” | Permanent error, invalid input và side effect không idempotent không thể retry mù. |
| “Timeout nghĩa thao tác chắc chắn chưa xảy ra.” | Operation có thể đã hoàn tất ở server nhưng response bị trễ/mất. |
| “Cancellation là lỗi hệ thống.” | Thường là yêu cầu điều khiển bình thường, cần xử lý riêng. |
| “Message lỗi có thể dùng làm API contract.” | Message dành cho người đọc; caller nên dựa vào code/field ổn định. |
| “Đổi exception thành INTERNAL là đủ.” | Cần giữ cause, context và mapping phù hợp cho caller. |
| “Cleanup luôn thành công.” | Cleanup cũng có thể lỗi; cần giữ cả lỗi chính và lỗi cleanup. |
| “Rollback đảo ngược mọi side effect.” | Tác động ở hệ thống ngoài có thể cần compensation hoặc idempotency. |
| “Log stack trace ở mọi nơi giúp debug tốt hơn.” | Log trùng gây nhiễu và có thể lộ thông tin nhạy cảm. |

## 22. Cách tư duy về giá trị lỗi, mã trạng thái và ngoại lệ

~~~text
             OPERATION
                 |
           SUCCESS / FAILURE
                 |
       CHOOSE REPRESENTATION
        /         |          \
     RESULT    STATUS CODE   EXCEPTION*
        \         |          /
          ERROR PROPAGATION
                 |
          ERROR BOUNDARY
                 |
       CLASSIFY / MAP / LOG
                 |
       CLEANUP / RETRY / RECOVER
                 |
       RETURN RESULT OR FAIL SCOPE
~~~

`*` Exception chỉ áp dụng khi mô hình ngôn ngữ/runtime có hỗ trợ.

Error value làm thất bại trở thành một nhánh kết quả tường minh; error/status code cung cấp định danh ổn định cho caller và protocol; exception truyền lỗi qua call stack trong runtime có hỗ trợ. Các cách này có thể phối hợp ở nhiều tầng, miễn là hợp đồng rõ ràng và không làm mất nguyên nhân.

Khi thiết kế xử lý lỗi, hãy xác định **lỗi thuộc loại nào, caller cần biết điều gì, tầng nào có thể phục hồi, mã nào ổn định, cause/context được giữ ra sao, tài nguyên nào phải cleanup và retry có an toàn không**. Phân biệt lỗi dự kiến với failure bất thường, timeout với cancellation, và xử lý nội bộ với status công khai giúp runtime phần mềm tiếp tục hoạt động có kiểm soát mà không phụ thuộc vào một ngôn ngữ lập trình cụ thể.

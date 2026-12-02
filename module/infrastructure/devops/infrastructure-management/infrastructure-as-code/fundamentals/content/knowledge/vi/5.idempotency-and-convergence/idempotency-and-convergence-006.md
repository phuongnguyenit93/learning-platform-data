# Chạy lại sau lỗi và giới hạn của việc tự động thử lại

Một lần triển khai Infrastructure as Code (IaC) có thể thất bại vì mạng chập chờn, API tạm thời không phản hồi, giới hạn tốc độ, xung đột state hoặc một tài nguyên không đáp ứng yêu cầu. Khi đó, nhóm thường muốn chạy lại để hoàn tất trạng thái mong muốn. Việc chạy lại có thể an toàn nếu thao tác có tính lặp an toàn và công cụ hiểu đúng trạng thái hiện tại. Nhưng nếu lần chạy trước đã tạo ra một phần tài nguyên, thực hiện một tác động phụ hoặc hoàn tất ở phía dịch vụ nhưng phản hồi bị mất, lần chạy tiếp theo có thể tạo trùng, ghi đè hoặc gây gián đoạn.

Để xử lý đúng, cần phân biệt **retry** (thử lại một thao tác hoặc yêu cầu), **rerun** (chạy lại một bước hay toàn bộ quy trình) và **reconciliation** (đối chiếu rồi đưa trạng thái thực tế về trạng thái mong muốn). Các khái niệm này liên quan nhưng không thay thế cho nhau.

Trong module DEVOPS_IAC_FUNDAMENTALS, idempotency và convergence là nền tảng để tái tạo hạ tầng nhất quán. Chúng giúp thiết kế module, provider, quy trình CI/CD và quản lý state sao cho có thể phục hồi sau lỗi mà vẫn kiểm soát được tác động.

## 1. Retry, rerun và reconciliation khác nhau như thế nào?

**Retry** là gửi lại một yêu cầu hoặc thực hiện lại một thao tác đã thất bại. Ví dụ, client gọi API tạo tài nguyên nhưng nhận lỗi tạm thời, sau đó chờ một khoảng thời gian rồi gửi lại yêu cầu.

**Rerun** là chạy lại một bước lớn hơn, chẳng hạn chạy lại job CI hoặc lệnh apply sau khi một bước triển khai bị gián đoạn. Một lần rerun có thể gọi lại nhiều thao tác đã thành công ở lần trước, tùy cách công cụ và pipeline lưu tiến độ.

**Reconciliation** là quá trình đọc trạng thái thực tế, so sánh với trạng thái mong muốn và xác định thay đổi cần thiết để hai trạng thái hội tụ. Công cụ IaC khai báo thường thực hiện một dạng đối chiếu như vậy khi lập kế hoạch và áp dụng thay đổi.

Một retry có thể diễn ra bên trong provider mà người vận hành không nhìn thấy. Một rerun có thể gọi lại nhiều API. Reconciliation có thể kết luận không cần thay đổi gì, hoặc phát hiện rằng một tài nguyên đã được tạo dù lần chạy trước báo lỗi.

| Hoạt động | Phạm vi | Câu hỏi chính |
| --- | --- | --- |
| Retry | Một yêu cầu hoặc thao tác | Có nên gửi lại thao tác này sau khi chờ không? |
| Rerun | Một job, bước triển khai hoặc toàn bộ apply | Chạy lại quy trình có lặp hoặc đảo ngược tác động đã xảy ra không? |
| Reconciliation | Trạng thái thực tế so với trạng thái mong muốn | Cần làm gì để hệ thống trở về trạng thái được khai báo? |

Không nên mặc định rằng retry thành công đồng nghĩa toàn bộ triển khai đã hoàn tất. Cũng không nên mặc định rằng rerun sẽ tự sửa được mọi trạng thái dở dang. Trước khi chạy lại, cần biết thao tác nào đã xảy ra và công cụ có thể quan sát được điều đó hay không.

## 2. Idempotency: lặp lại thao tác mà không nhân thêm tác động

Một thao tác có tính **idempotent** nếu thực hiện một lần hay nhiều lần với cùng đầu vào đều dẫn đến cùng kết quả quan sát được. Có thể biểu diễn:

\[
f(f(x)) = f(x)
\]

Ví dụ, thao tác đặt kích thước máy chủ thành medium có thể được lặp lại nhiều lần. Sau lần đầu, máy đã ở kích thước medium; lần tiếp theo không cần thay đổi thêm.

Ngược lại, thao tác tăng số lượng máy thêm một đơn vị mỗi lần gọi không có tính idempotent. Nếu gửi yêu cầu hai lần, hệ thống có thể tăng từ hai máy lên bốn máy thay vì giữ ở ba máy.

### 2.1. Khai báo trạng thái mong muốn thay vì mô tả hành động tăng dần

Trong IaC khai báo, nhóm mô tả kết quả mong muốn, chẳng hạn:

~~~hcl
resource "example_service" "api" {
  name     = "api"
  replicas = 3
}
~~~

Ý nghĩa của cấu hình là dịch vụ cần có ba replica. Khi công cụ đọc được trạng thái thực tế là ba replica, một lần apply tiếp theo thường không cần thay đổi thuộc tính này. Nếu trạng thái thực tế chỉ còn hai replica và provider có thể quan sát thuộc tính đó, công cụ có thể đề xuất đưa số lượng về ba.

So sánh với một thao tác mang tính mệnh lệnh:

~~~text
increase_replica_count_by_one()
~~~

Nếu thao tác này được gọi lại sau khi phản hồi bị mất, hệ thống có thể tăng thêm một replica lần nữa. Cùng một ý định vận hành nhưng cách biểu diễn khác nhau dẫn tới mức an toàn khi chạy lại khác nhau.

### 2.2. Idempotency phụ thuộc vào toàn bộ đường đi

Một cấu hình trông có vẻ idempotent ở cấp IaC vẫn có thể kích hoạt tác động không idempotent ở một lớp bên dưới. Ví dụ:

- Resource được khai báo theo trạng thái mong muốn nhưng provisioner lại chạy lệnh thêm một dòng vào tệp mỗi lần apply.
- Một script bootstrap tạo người dùng mới với tên ngẫu nhiên mỗi lần chạy.
- Một API tạo tài nguyên mới mỗi lần nhận yêu cầu, thay vì cập nhật tài nguyên có định danh ổn định.
- Một bước triển khai gửi email, phát thông báo hoặc kích hoạt thanh toán mỗi lần job được chạy lại.
- Một migration dữ liệu thực hiện thao tác cộng dồn mà không ghi nhận migration đã hoàn tất.

Do đó, cần xem xét tính lặp an toàn của cả module, provider, API, script bootstrap và bước triển khai ứng dụng. Idempotency không chỉ là thuộc tính của một dòng cấu hình.

## 3. Convergence: đưa trạng thái thực tế về trạng thái mong muốn

Convergence (hội tụ) mô tả khả năng hệ thống tiến dần về trạng thái mong muốn qua một hoặc nhiều vòng đối chiếu và điều chỉnh. Một vòng reconciliation thường gồm:

1. Đọc trạng thái thực tế từ nền tảng hoặc nguồn trạng thái có thẩm quyền.
2. So sánh trạng thái đó với cấu hình mong muốn.
3. Xác định sai lệch và các thay đổi cần thiết.
4. Áp dụng thay đổi theo quan hệ phụ thuộc.
5. Đọc lại trạng thái để xác minh kết quả.

~~~mermaid
flowchart TD
    A["Trạng thái mong muốn"] --> C["Đối chiếu"]
    B["Trạng thái thực tế"] --> C
    C --> D{"Đã hội tụ?"}
    D -->|Có| E["Xác minh và kết thúc"]
    D -->|Chưa| F["Tạo kế hoạch điều chỉnh"]
    F --> G["Áp dụng thay đổi"]
    G --> H["Đọc lại trạng thái"]
    H --> C
~~~

Ví dụ, mã IaC yêu cầu một nhóm bảo mật chỉ cho phép kết nối từ mạng ứng dụng. Một người vận hành sửa thủ công quy tắc để mở thêm nguồn truy cập. Ở lần đối chiếu sau, công cụ có thể phát hiện sai lệch và đề xuất đưa quy tắc về cấu hình đã khai báo.

Hội tụ chỉ đạt được khi công cụ có thể đọc và quản lý thuộc tính liên quan, quyền truy cập cho phép thực hiện thay đổi, các dependency đã sẵn sàng và không có tác nhân khác liên tục ghi đè trạng thái. Nếu một hệ thống bên ngoài cứ sửa lại cùng thuộc tính, hai bên có thể tạo ra vòng lặp thay đổi thay vì hội tụ.

### 3.1. Idempotency và convergence bổ trợ nhau

Idempotency nói về kết quả khi lặp lại một thao tác với cùng đầu vào. Convergence nói về tiến trình đưa hệ thống từ trạng thái hiện tại tới trạng thái mong muốn. Một thao tác idempotent giúp mỗi vòng reconciliation an toàn hơn, nhưng tự nó không bảo đảm hội tụ: thao tác có thể thất bại mãi mãi, thiếu quyền hoặc không thể xử lý dependency.

Ngược lại, một quy trình có thể hội tụ dù từng thao tác không idempotent nếu nó có cơ chế theo dõi tiến độ và ngăn tác động lặp. Tuy nhiên, cách này phức tạp hơn và cần thiết kế cẩn thận.

## 4. Phân loại lỗi trước khi quyết định thử lại

Không phải lỗi nào cũng nên retry. Trước tiên cần xác định lỗi thuộc nhóm nào và liệu thao tác trước đó có thể đã hoàn tất hay chưa.

| Loại lỗi | Ví dụ | Cách xử lý thường phù hợp |
| --- | --- | --- |
| Tạm thời (transient) | Timeout mạng, kết nối bị reset, dịch vụ trả lỗi 5xx tạm thời | Có thể retry có giới hạn sau khi chờ |
| Giới hạn tốc độ | HTTP 429, API throttling | Tôn trọng Retry-After nếu có, giảm tốc độ và retry có giới hạn |
| Xung đột hoặc đang bận | State lock đang được tiến trình khác giữ, tài nguyên đang cập nhật | Chờ hoặc xử lý xung đột sau khi xác định chủ sở hữu |
| Đầu vào không hợp lệ | Sai kiểu dữ liệu, tên tài nguyên không hợp lệ, cấu hình thiếu | Sửa cấu hình; retry nguyên trạng thường không có ích |
| Không đủ quyền hoặc bị từ chối | 401, 403, policy chặn thao tác | Sửa danh tính hoặc quyền theo quy trình; không lặp vô hạn |
| Tài nguyên hoặc dependency không tồn tại | Tham chiếu sai ID, dịch vụ phụ thuộc chưa được tạo | Kiểm tra thứ tự, đầu vào và dependency |
| Hết quota hoặc giới hạn cứng | Tài khoản hết quota máy ảo hoặc vượt giới hạn vùng | Giảm nhu cầu, xin tăng quota hoặc chọn phương án khác |
| Kết quả không xác định | Client timeout nhưng API có thể đã tạo tài nguyên | Tra cứu trạng thái trước khi gửi lại thao tác tạo |
| Lỗi từng phần | Một số tài nguyên đã cập nhật, tài nguyên khác thất bại | Đối chiếu state và hạ tầng rồi lập kế hoạch phục hồi |

Một mã lỗi không phải lúc nào cũng đủ để quyết định. Ví dụ, lỗi 409 có thể biểu thị xung đột tạm thời hoặc xung đột logic cần can thiệp. Lỗi 404 có thể là tài nguyên chưa tồn tại, nhưng cũng có thể do sai vùng hoặc sai tài khoản. Cần xem nội dung phản hồi, loại thao tác, trạng thái tài nguyên và tài liệu API.

## 5. Vì sao retry có thể gây hại?

### 5.1. Yêu cầu đầu tiên có thể đã thành công

Một tình huống phổ biến là API đã hoàn tất thao tác nhưng phản hồi không đến được client:

1. Pipeline gửi yêu cầu tạo tài nguyên.
2. Dịch vụ đích tạo tài nguyên thành công.
3. Kết nối bị ngắt trước khi client nhận phản hồi.
4. Client chỉ thấy timeout và cho rằng thao tác thất bại.
5. Client gửi lại yêu cầu tạo tài nguyên.

Nếu API tạo một tài nguyên mới cho mỗi yêu cầu, lần retry có thể tạo thêm một tài nguyên trùng. Đây là **kết quả không xác định**: client không biết chắc thao tác đầu đã hoàn tất hay chưa.

Với trường hợp này, cách xử lý tốt là tra cứu theo định danh ổn định, tên duy nhất, operation ID hoặc idempotency key nếu API hỗ trợ. Khi đã xác nhận tài nguyên tồn tại, cần đọc trạng thái và quyết định tiếp tục cập nhật, import vào state hoặc xử lý theo cơ chế của công cụ.

### 5.2. Lặp lại tác động phụ

Một script có thể cài gói theo trạng thái mong muốn, nhưng cũng có thể gửi thông báo, tạo tài khoản bên ngoài, ghi dữ liệu hoặc kích hoạt một quy trình khác. Nếu bước này chạy lại, tác động phụ có thể bị nhân đôi.

Ví dụ, lệnh thêm một người dùng vào hệ thống bên ngoài có thể tạo một tài khoản mới mỗi lần chạy nếu không kiểm tra định danh trước. Một bước migration cộng thêm số dư hoặc phát hành một giao dịch có thể gây sai dữ liệu khi lặp.

Để xử lý, hãy dùng thao tác upsert hoặc đặt trạng thái theo định danh ổn định nếu API hỗ trợ; lưu mã giao dịch hoặc migration đã hoàn tất; và tách những tác động không thể lặp khỏi bước reconciliation thường xuyên.

### 5.3. Retry làm tăng tải và kéo dài sự cố

Nếu nhiều pipeline cùng retry liên tục khi một API đang quá tải, lượng yêu cầu tăng lên có thể khiến dịch vụ phục hồi chậm hơn. Các client đồng bộ retry cùng thời điểm cũng có thể tạo ra đợt tải tăng đột ngột.

Retry không giới hạn còn khiến job chiếm worker, giữ lock lâu, tiêu tốn quota hoặc làm chậm các công việc khác. Vì vậy, mọi chính sách retry cần có số lần thử tối đa, giới hạn tổng thời gian, khoảng chờ và khả năng dừng.

### 5.4. Retry có thể che giấu lỗi thiết kế

Nếu một bước triển khai thường xuyên thất bại vì thiếu dependency, quyền chưa sẵn sàng hoặc cấu hình sai, tăng số lần retry chỉ làm lỗi xuất hiện muộn hơn. Retry chỉ phù hợp khi có lý do hợp lý để tin rằng điều kiện sẽ tự phục hồi trong thời gian ngắn.

Lỗi lặp lại cần được phân tích nguyên nhân gốc: sai thứ tự phụ thuộc, health check thiếu, timeout quá ngắn, quota không đủ, provider có lỗi hoặc thiết kế thao tác không an toàn khi lặp.

## 6. Thiết kế retry có giới hạn

Một chính sách retry nên trả lời bốn câu hỏi: lỗi nào được thử lại, thử tối đa bao nhiêu lần, chờ bao lâu giữa các lần và khi nào phải dừng để con người xem xét.

### 6.1. Exponential backoff và jitter

Exponential backoff tăng khoảng chờ sau mỗi lần thất bại. Một công thức cơ bản:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Trong đó:

- \(d_0\) là khoảng chờ ban đầu.
- \(n\) là số lần retry đã thực hiện, bắt đầu từ 0.
- \(d_{\max}\) là khoảng chờ tối đa.

Jitter thêm độ ngẫu nhiên vào khoảng chờ để nhiều client không retry cùng lúc. Một cách thường dùng là chọn ngẫu nhiên thời gian chờ trong khoảng từ 0 đến giá trị backoff đã tính. Nếu API trả Retry-After, client nên tôn trọng hướng dẫn đó theo chính sách của hệ thống.

Ví dụ minh họa với khoảng chờ ban đầu một giây và giới hạn tám giây:

| Lần retry | Backoff tối đa trước jitter |
| --- | ---: |
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 trở đi | 8 giây |

Các con số chỉ để minh họa. Giá trị thực tế cần dựa trên thời gian phản hồi của dịch vụ, timeout, SLA và giới hạn của pipeline.

### 6.2. Giới hạn số lần và tổng thời gian

Một job không nên retry mãi. Có thể giới hạn số lần thử, thời gian tổng cộng hoặc cả hai. Khi hết ngân sách retry (retry budget), job cần dừng với thông tin lỗi đủ rõ để người vận hành quyết định bước tiếp theo.

Timeout của một yêu cầu và deadline của toàn bộ quy trình cũng cần được phân biệt. Một API có thể có timeout ngắn, nhưng toàn bộ bước chờ dịch vụ sẵn sàng có thể cần thời gian dài hơn. Nếu mỗi lần retry lại đặt timeout mới mà không có deadline tổng, pipeline có thể chạy lâu hơn dự kiến.

### 6.3. Chỉ retry thao tác có thể lặp an toàn

Trước khi bật retry tự động, cần xác định:

- API có bảo đảm idempotency cho thao tác này không?
- Có thể tra cứu kết quả bằng operation ID hoặc định danh tài nguyên không?
- Nếu phản hồi bị mất sau khi thao tác hoàn tất, lần gọi lại có tạo thêm tác động không?
- Provider có xử lý mã lỗi và trạng thái không xác định đúng cách không?
- Có cần khóa hoặc giới hạn số tiến trình cùng thực hiện thao tác không?

Nếu không thể xác định thao tác đã hoàn tất hay chưa và API không hỗ trợ idempotency key, retry tự động có thể không an toàn. Khi đó nên dừng, kiểm tra trạng thái qua API hoặc bảng điều khiển, rồi mới quyết định tiếp tục.

### 6.4. Circuit breaker và giới hạn đồng thời

Với dịch vụ phụ thuộc đang lỗi kéo dài, circuit breaker có thể tạm ngừng gửi yêu cầu sau một ngưỡng lỗi. Sau thời gian chờ, hệ thống thử lại một số yêu cầu giới hạn để xác định dịch vụ đã phục hồi chưa.

Giới hạn số thao tác đồng thời và hàng đợi có thể ngăn nhiều pipeline cùng tạo tải lớn lên API. Những cơ chế này bổ sung cho backoff; chúng không thay thế việc phân loại lỗi và giới hạn retry.

## 7. Idempotency key và định danh thao tác

Một số API hỗ trợ idempotency key: client gửi một khóa duy nhất đại diện cho một thao tác logic. Nếu client gửi lại cùng yêu cầu với cùng khóa trong khoảng thời gian API hỗ trợ, dịch vụ có thể trả lại kết quả trước đó thay vì thực hiện thao tác tạo mới.

Ví dụ khái quát:

~~~http
POST /resources
Idempotency-Key: deploy-2026-12-02-service-a-001
Content-Type: application/json

{
  "name": "service-a",
  "size": "medium"
}
~~~

Khóa cần được giữ nguyên qua các lần retry của cùng một thao tác logic. Một thao tác mới phải dùng khóa mới. Nếu tạo khóa ngẫu nhiên mới ở mỗi lần retry, dịch vụ có thể xem mỗi yêu cầu là một thao tác khác nhau và tạo tài nguyên trùng.

Idempotency key có giới hạn riêng:

- API phải hỗ trợ và tài liệu hóa cách xử lý khóa.
- Khóa có thể chỉ có hiệu lực trong một khoảng thời gian nhất định.
- Dịch vụ có thể kiểm tra nội dung yêu cầu; dùng lại khóa với payload khác có thể bị từ chối.
- Khóa phải được lưu và truyền nhất quán qua retry, kể cả khi job CI khởi động lại.
- Khóa không thay thế việc xác minh trạng thái tài nguyên và quản lý state.

Nếu API không hỗ trợ idempotency key, có thể dùng định danh tài nguyên ổn định hoặc thao tác create-or-update nếu API cung cấp. Tuy nhiên, cần kiểm tra khả năng xung đột tên, quyền sở hữu và trường hợp tài nguyên cùng tên nhưng được tạo bởi một hệ thống khác.

## 8. Chạy lại IaC sau khi apply thất bại

Một lần apply có thể tạo hoặc cập nhật một số tài nguyên rồi thất bại ở bước tiếp theo. State và hạ tầng thực tế có thể không ở cùng trạng thái như trước lần chạy. Cách phục hồi cần dựa trên bằng chứng.

### 8.1. Quy trình phục hồi có kiểm soát

1. **Dừng các lần chạy cạnh tranh.** Đảm bảo không có pipeline khác đang apply cùng state hoặc cùng phạm vi tài nguyên.
2. **Đọc log và xác định điểm lỗi.** Ghi lại tài nguyên cuối cùng được xử lý, loại lỗi, mã phản hồi và liệu kết quả của yêu cầu có xác định không.
3. **Kiểm tra khóa và backend state.** Xác định state có đang bị khóa bởi tiến trình còn hoạt động không. Không xóa lock chỉ vì job hiển thị thất bại; cần xác minh tiến trình sở hữu lock đã kết thúc.
4. **Đối chiếu state với nền tảng.** Đọc trạng thái tài nguyên qua provider hoặc API. Xác định tài nguyên nào đã tạo, cập nhật, xóa hoặc còn ở trạng thái đang xử lý.
5. **Phân loại từng thay đổi.** Tách lỗi tạm thời có thể retry, lỗi cấu hình cần sửa, lỗi quyền cần xử lý và thao tác có kết quả không xác định.
6. **Lập kế hoạch lại.** Dùng cơ chế refresh và plan của công cụ để xem những thay đổi còn cần thiết. Kiểm tra kỹ các thao tác create, replace và destroy.
7. **Xử lý tài nguyên chưa được quản lý.** Nếu tài nguyên đã tồn tại nhưng chưa có trong state, dùng quy trình import hoặc cơ chế khôi phục được công cụ hỗ trợ sau khi xác minh quyền sở hữu và cấu hình tương ứng.
8. **Chạy lại có kiểm soát.** Chỉ retry thao tác được xác định là an toàn; áp dụng kế hoạch mới sau khi đã rà soát.
9. **Xác minh hội tụ.** Đọc lại trạng thái, kiểm tra policy và chạy smoke test hoặc integration test.

### 8.2. Ví dụ với Terraform

Với Terraform, có thể dùng plan có refresh để xem provider đọc lại trạng thái thực tế như thế nào. Trong một số tình huống, lệnh terraform plan -refresh-only giúp xem các khác biệt mà provider phát hiện và cách cập nhật state. Đây là công cụ chẩn đoán và lập kế hoạch; cần đọc kỹ kết quả trước khi áp dụng.

Sau khi đối chiếu, chạy terraform plan để xem các thao tác Terraform dự kiến thực hiện. Nếu tài nguyên đã được tạo bên ngoài state, cần xác minh đúng tài nguyên rồi mới cân nhắc terraform import hoặc cơ chế import block phù hợp. Không chỉnh sửa state thủ công hoặc xóa tài nguyên chỉ để làm cho plan trông sạch hơn.

Ví dụ, API tạo máy ảo đã hoàn tất nhưng client timeout trước khi provider ghi nhận kết quả. Nếu state chưa có máy ảo, plan tiếp theo có thể đề xuất tạo mới. Trước khi apply, nhóm cần truy vấn nền tảng bằng tên, ID hoặc operation ID để tìm máy đã tạo. Nếu đúng là tài nguyên thuộc cấu hình này, cần đưa nó vào state theo quy trình phù hợp rồi lập kế hoạch lại.

Lệnh terraform apply chạy lại không tự bảo đảm rằng mọi thao tác trước đó sẽ được nhận diện. Mức an toàn phụ thuộc vào provider, cách API xử lý yêu cầu, trạng thái đã được ghi vào state và các tác động phụ ngoài mô hình tài nguyên.

### 8.3. Bảo vệ state khi phục hồi

State là một phần quan trọng của quá trình reconciliation. Khi nhiều pipeline cùng ghi state, một lần chạy có thể làm mất hoặc ghi đè thông tin mà lần chạy khác vừa cập nhật. Nên dùng backend hỗ trợ locking, phân quyền đọc/ghi và cơ chế sao lưu phù hợp.

Nếu state bị mất hoặc hỏng, cần khôi phục từ bản sao lưu có kiểm tra hoặc dùng quy trình import để tái lập ánh xạ tài nguyên. Tránh tự tạo một state mới rồi apply vào hạ tầng đang tồn tại mà không có kế hoạch đối chiếu, vì công cụ có thể hiểu nhầm tài nguyên hiện có là tài nguyên cần tạo mới.

## 9. Thiết kế script và provisioner có thể chạy lại

Script bootstrap hoặc provisioner thường là nơi dễ phát sinh tác động không idempotent. Một số nguyên tắc giúp giảm rủi ro:

- Ưu tiên lệnh đặt trạng thái cuối cùng, chẳng hạn bảo đảm gói ở đúng phiên bản, thay vì lệnh luôn cài thêm hoặc luôn tạo mới.
- Kiểm tra trạng thái trước khi tạo tài nguyên phụ hoặc ghi dữ liệu.
- Dùng tên và định danh ổn định cho người dùng, tệp, tài nguyên và job.
- Ghi nhận bước đã hoàn tất bằng trạng thái có thể kiểm tra; không dựa duy nhất vào một biến trong bộ nhớ của job.
- Tách thao tác có tác động phụ như gửi thông báo, phát hành giao dịch hoặc migration khỏi bước có thể được gọi thường xuyên.
- Nếu thao tác không thể lặp an toàn, thiết kế bước xác minh trước khi chạy lại và quy trình xử lý thủ công khi kết quả không xác định.

Ví dụ, một script tạo thư mục có thể kiểm tra thư mục đã tồn tại và bảo đảm quyền sở hữu đúng. Một script chỉ nối thêm cấu hình vào cuối tệp mỗi lần chạy sẽ tạo nội dung lặp. Có thể thay bằng việc quản lý toàn bộ tệp từ một template hoặc cập nhật một khối cấu hình có định danh.

## 10. Khi nào phải dừng retry và cần người vận hành?

Tự động thử lại nên dừng khi:

- Hết số lần thử hoặc vượt deadline tổng.
- Lỗi thuộc loại không thể khắc phục bằng chờ, như cấu hình sai hoặc thiếu quyền.
- Kết quả của thao tác tạo hoặc xóa không xác định và không có cách tra cứu an toàn.
- Phát hiện tài nguyên trùng, xung đột state hoặc nhiều tiến trình cùng quản lý một tài nguyên.
- Một thay đổi có thể gây mất dữ liệu, thay thế tài nguyên quan trọng hoặc gián đoạn dịch vụ.
- Retry làm tăng tải, tiêu tốn quota hoặc kéo dài sự cố của dịch vụ phụ thuộc.

Khi dừng, thông báo lỗi nên nêu rõ bước thất bại, tài nguyên liên quan, số lần retry, thời gian đã chờ, mã phản hồi, trạng thái có thể xác minh và hành động tiếp theo được đề xuất. Log không được chứa secret hoặc dữ liệu nhạy cảm.

## 11. Checklist trước khi cho phép retry tự động

- Thao tác có idempotent hoặc API có hỗ trợ idempotency key không?
- Nếu client mất phản hồi, có thể tra cứu kết quả của thao tác đầu tiên không?
- Lỗi nào được xem là transient và lỗi nào phải dừng ngay?
- Số lần retry, backoff, jitter và deadline tổng đã được giới hạn chưa?
- Có tôn trọng Retry-After hoặc giới hạn tốc độ của dịch vụ không?
- Có giới hạn đồng thời và khóa state khi nhiều pipeline hoạt động không?
- Script, provisioner và bước triển khai có tác động phụ nào không?
- Sau lỗi từng phần, quy trình có đối chiếu state với hạ tầng thực tế không?
- Có người chịu trách nhiệm xử lý khi kết quả không xác định hoặc có nguy cơ mất dữ liệu không?
- Sau khi chạy lại, pipeline có xác minh hội tụ và sức khỏe dịch vụ không?

## Kết luận

Retry giúp xử lý lỗi tạm thời; rerun giúp khởi động lại một bước hoặc quy trình; reconciliation đối chiếu và đưa trạng thái thực tế về trạng thái mong muốn. Idempotency làm cho việc lặp thao tác an toàn hơn, còn convergence cần thêm khả năng đọc trạng thái, xử lý dependency, quyền phù hợp và kiểm soát các tác nhân thay đổi bên ngoài.

Tự động thử lại có giới hạn. Timeout không chứng minh thao tác chưa xảy ra; apply có thể đã hoàn thành một phần; API có thể tạo tài nguyên dù phản hồi bị mất; và script có thể lặp tác động phụ. Vì vậy, quy trình phục hồi cần phân loại lỗi, dùng backoff và retry budget, kiểm tra state cùng hạ tầng thực tế, rồi lập kế hoạch mới trước khi tiếp tục. Chỉ khi trạng thái sau triển khai được xác minh và các kiểm thử cần thiết đạt, nhóm mới có cơ sở kết luận hệ thống đã hội tụ.

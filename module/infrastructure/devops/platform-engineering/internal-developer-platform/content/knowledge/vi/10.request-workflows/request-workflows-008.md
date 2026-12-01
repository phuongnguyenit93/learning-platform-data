# Xác định khi nào có thể hủy và khi nào cần thao tác bù

Trong Internal Developer Platform (IDP), một yêu cầu tự phục vụ thường kích hoạt workflow gồm nhiều bước: xác thực quyền, kiểm tra chính sách, tạo repository, cấp tài nguyên, thiết lập secret, cập nhật service catalog và khởi chạy pipeline. Người dùng có thể đổi ý, nhập sai thông tin hoặc phát hiện yêu cầu không còn cần thiết trong khi workflow đang chạy. Hệ thống cần cung cấp cách dừng công việc an toàn và xử lý những thay đổi đã xảy ra.

Không phải workflow nào cũng có thể dừng bằng cách kết thúc tiến trình. Một số bước chưa tạo ra tác động bên ngoài nên có thể hủy trực tiếp. Một số bước đã tạo tài nguyên, gửi thông báo, cấp quyền hoặc thay đổi cấu hình ở hệ thống khác. Khi đó, dừng các bước tiếp theo không làm những tác động trước đó biến mất. Nền tảng cần thực hiện thao tác bù để đưa hệ thống về trạng thái chấp nhận được.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, thiết kế đúng ranh giới giữa hủy và bù giúp tránh tài nguyên mồ côi, quyền truy cập tồn tại ngoài dự kiến, catalog sai trạng thái và chi phí tiếp tục phát sinh. Bài học này giải thích cách quyết định, mô hình hóa workflow và vận hành quá trình khôi phục.

## 1. Hủy và thao tác bù là hai hành động khác nhau

**Hủy (cancellation)** là yêu cầu dừng một công việc đang chờ hoặc đang thực hiện, để workflow không tiếp tục các bước chưa chạy. Nếu workflow chưa tạo ra side effect, việc hủy có thể kết thúc công việc mà không cần thay đổi tài nguyên bên ngoài.

**Thao tác bù (compensation)** là hành động nghiệp vụ hoặc kỹ thuật được thực hiện sau khi một bước đã tạo side effect, nhằm giảm hoặc đảo ngược tác động đó. Ví dụ, nếu workflow đã tạo database nhưng thất bại trước khi hoàn tất đăng ký dịch vụ, thao tác bù có thể xóa database vừa tạo, thu hồi secret và cập nhật trạng thái yêu cầu.

Hai hành động có thể xuất hiện trong cùng một yêu cầu. Người dùng gửi yêu cầu hủy khi workflow đang chạy; hệ thống ngừng những bước chưa bắt đầu, kiểm tra các bước đã hoàn thành và thực hiện bù cho những side effect cần được thu hồi.

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Hủy | Ngăn workflow tiếp tục thực hiện công việc | Dừng một yêu cầu tạo môi trường đang ở hàng đợi |
| Rollback giao dịch | Hủy thay đổi chưa commit trong một giao dịch có cơ chế rollback | Database transaction rollback trước khi commit |
| Thao tác bù | Tạo hành động mới để xử lý side effect đã commit ở một hoặc nhiều hệ thống | Xóa database đã tạo, thu hồi credential đã cấp |
| Khôi phục thủ công | Con người xử lý khi không thể bù tự động hoặc cần quyết định nghiệp vụ | Owner xác minh dữ liệu rồi phục hồi từ backup |

Không nên dùng từ “rollback” cho mọi trường hợp. Một giao dịch database có thể rollback trước commit, nhưng một workflow phân tán đã gọi API tạo tài nguyên ở nhiều hệ thống thường không có một giao dịch nguyên tử bao trùm tất cả. Thao tác bù là một thay đổi mới; nó không xóa lịch sử việc thay đổi trước đó đã xảy ra.

## 2. Câu hỏi đầu tiên: side effect đã xảy ra chưa?

Để quyết định hủy hay bù, workflow cần biết từng bước đã đạt tới đâu và tác động nào đã được tạo ra. Trạng thái “đang chạy” chung chung không đủ để đưa ra quyết định an toàn.

Với mỗi bước, hãy xác định:

- Bước mới được lên lịch, đang chạy hay đã hoàn thành?
- Bước có thay đổi hệ thống bên ngoài hay chỉ tính toán dữ liệu?
- Thay đổi có được commit hoặc hệ thống đích xác nhận chưa?
- Có thể kiểm tra trạng thái thực tế nếu kết quả gọi API không rõ không?
- Có thao tác bù đã được định nghĩa và kiểm thử không?
- Thao tác bù có thể gây mất dữ liệu hoặc ảnh hưởng consumer khác không?

Một bước có thể trả về timeout dù hệ thống đích đã thực hiện thành công. Vì vậy, “không nhận được response” không đồng nghĩa với “không có side effect”. Trước khi thử lại, hủy hoặc bù, workflow phải truy vấn trạng thái thực tế bằng request ID, resource ID hoặc idempotency key nếu API đích hỗ trợ.

### 2.1. Bước chưa bắt đầu

Nếu bước chưa chạy, workflow thường có thể bỏ qua nó và đánh dấu là cancelled hoặc skipped. Không cần thao tác bù cho một tác động chưa xảy ra.

### 2.2. Bước đang chạy

Khả năng hủy phụ thuộc vào công cụ và thao tác. Một tác vụ xử lý nội bộ có thể nhận cancellation signal và dừng ở điểm an toàn. Một lệnh đang tạo cloud resource có thể không dừng ngay được hoặc hệ thống đích vẫn tiếp tục xử lý sau khi client ngắt kết nối.

Trong trường hợp này, workflow cần chờ kết quả hoặc kiểm tra trạng thái của hệ thống đích. Nếu tài nguyên được tạo sau khi người dùng gửi yêu cầu hủy, workflow phải ghi nhận side effect đó và quyết định có cần bù hay không.

### 2.3. Bước đã hoàn thành

Nếu bước đã tạo side effect, hủy các bước tiếp theo không đủ để đưa hệ thống về trạng thái trước đó. Cần xác định tác động nào phải được giữ lại, tác động nào có thể bù và tác động nào cần xử lý thủ công.

Ví dụ, một workflow đã tạo repository và đăng ký catalog. Nếu người dùng hủy trước bước cấp database, có thể giữ repository theo chính sách hoặc xóa nó nếu chưa có nội dung và chưa được sử dụng. Quyết định này cần dựa trên hợp đồng của workflow và trạng thái thực tế, không thể mặc định rằng mọi thứ đã tạo đều phải xóa.

## 3. Phân loại side effect theo khả năng đảo ngược

Không phải side effect nào cũng có một hành động ngược chính xác. Trước khi tự động hóa một bước, đội nền tảng nên phân loại tác động và xác định cách xử lý khi workflow bị hủy hoặc thất bại.

| Loại tác động | Đặc điểm | Cách xử lý có thể phù hợp |
|---|---|---|
| Không có side effect | Chỉ xác thực hoặc tính toán | Dừng bước và kết thúc yêu cầu |
| Có thể xóa an toàn | Tài nguyên mới, chưa có consumer hoặc dữ liệu cần giữ | Xóa hoặc thu hồi theo ID đã ghi nhận |
| Có thể khôi phục trạng thái | Cấu hình cũ được lưu và có API cập nhật lại | Áp dụng cấu hình trước đó, sau đó xác minh |
| Cần hành động bù nghiệp vụ | Tác động đã được công bố hoặc hệ thống khác đã phản ứng | Tạo sự kiện/hành động bù, thông báo bên liên quan |
| Không thể đảo ngược hoàn toàn | Email đã gửi, dữ liệu đã được đọc hoặc thông tin đã được công bố | Giảm tác động tiếp theo, ghi nhận sự kiện và thực hiện xử lý nghiệp vụ |
| Cần người quyết định | Xóa dữ liệu, chuyển quyền sở hữu hoặc thay đổi có rủi ro cao | Chuyển sang hàng đợi xử lý thủ công có kiểm soát |

Một thao tác bù không nhất thiết khôi phục trạng thái giống hệt ban đầu. Ví dụ, thu hồi quyền đã cấp có thể ngăn truy cập tiếp theo nhưng không thể làm cho một dữ liệu đã bị đọc trở thành chưa từng bị đọc. Hệ thống cần ghi nhận giới hạn này và áp dụng biện pháp giảm thiểu phù hợp.

## 4. Các yếu tố quyết định hủy hay bù

### 4.1. Điểm commit và ranh giới giao dịch

Trong một giao dịch ACID, thay đổi chưa commit có thể được rollback theo cơ chế của database. Sau khi commit, thay đổi đã trở thành dữ liệu được xác nhận. Nếu workflow gọi nhiều dịch vụ độc lập, mỗi dịch vụ thường có ranh giới commit riêng.

Ví dụ, tạo database qua cloud API có thể hoàn tất và commit trước khi catalog cập nhật. Không có một lệnh rollback chung để xóa cả database và catalog. Workflow cần một thao tác bù riêng cho từng side effect.

### 4.2. Khả năng đảo ngược và dữ liệu phát sinh

Xóa một namespace mới tạo có thể đơn giản nếu chưa chứa workload. Xóa database sau khi ứng dụng đã ghi dữ liệu có thể làm mất thông tin cần giữ. Thay đổi cấu hình mạng có thể được hoàn tác bằng cách áp dụng cấu hình cũ, nhưng kết nối đã được thiết lập trong thời gian đó vẫn có thể đã truyền dữ liệu.

Hãy xác định liệu có thể khôi phục trạng thái, dữ liệu và quan hệ phụ thuộc hay chỉ có thể ngăn tác động tiếp tục.

### 4.3. Tài nguyên có consumer hay chưa

Một tài nguyên vừa được tạo có thể đã được workflow khác hoặc người dùng bắt đầu sử dụng. Trước khi xóa, cần kiểm tra owner, consumer, dữ liệu, dependency và trạng thái thực tế. Không được xóa tài nguyên dùng chung chỉ vì workflow ban đầu yêu cầu tạo nó đã bị hủy.

### 4.4. Phạm vi ảnh hưởng

Nếu side effect chỉ ảnh hưởng tới tài nguyên riêng của yêu cầu, thao tác bù tự động có thể phù hợp. Nếu thay đổi ảnh hưởng tới nhiều dịch vụ, môi trường production hoặc hệ thống dùng chung, cần đánh giá thêm và có thể chuyển sang quy trình phê duyệt hoặc xử lý thủ công.

### 4.5. Nghĩa vụ lưu giữ và kiểm toán

Một yêu cầu bị hủy vẫn có thể cần giữ audit record, lịch sử phê duyệt, log và thông tin về side effect. Không xóa bằng chứng chỉ để làm cho trạng thái giao diện giống như yêu cầu chưa từng xảy ra. Dữ liệu nghiệp vụ có yêu cầu retention phải được xử lý theo chính sách tương ứng.

### 4.6. Chi phí và thời gian

Tài nguyên tiếp tục tồn tại có thể phát sinh chi phí. Tuy nhiên, xóa ngay có thể làm mất dữ liệu hoặc gây gián đoạn. Workflow cần cân bằng chi phí với khả năng khôi phục, chính sách retention và thời hạn xử lý thủ công.

## 5. Mô hình trạng thái của yêu cầu

Trạng thái yêu cầu nên phân biệt việc người dùng đã gửi yêu cầu hủy, hệ thống đã dừng các bước mới và quá trình bù đã hoàn tất hay chưa.

```mermaid
flowchart TD
    A[Nhận yêu cầu hủy] --> B[Ngăn bước mới và dừng tại điểm an toàn]
    B --> C{Đã có side effect?}
    C -->|Chưa| D[Đánh dấu cancelled]
    C -->|Có| E[Kiểm kê tác động đã xảy ra]
    E --> F{Có thể bù an toàn?}
    F -->|Có| G[Thực hiện compensation]
    G --> H{Đã xác minh hết tác động?}
    H -->|Có| I[Đánh dấu compensated]
    H -->|Chưa| J[Chuyển xử lý thủ công]
    F -->|Không| J
    J --> K[Đánh dấu partially compensated hoặc compensation failed]
```

| Trạng thái | Ý nghĩa |
|---|---|
| `submitted` | Yêu cầu đã được tiếp nhận |
| `validating` | Đang kiểm tra dữ liệu, quyền và chính sách |
| `queued` | Đang chờ thực thi |
| `running` | Workflow đang thực hiện các bước |
| `cancel_requested` | Đã nhận yêu cầu hủy, đang xác định điểm dừng an toàn |
| `cancelling` | Đang dừng bước đang chạy và ngăn các bước tiếp theo |
| `compensation_pending` | Còn side effect cần xử lý bù |
| `compensating` | Các thao tác bù đang được thực hiện |
| `cancelled` | Đã dừng và không còn tác động cần bù theo chính sách |
| `compensated` | Các thao tác bù cần thiết đã hoàn tất và được xác minh |
| `partially_compensated` | Một số tác động đã được xử lý, một số còn tồn tại hoặc cần quyết định |
| `compensation_failed` | Thao tác bù thất bại và cần retry hoặc xử lý thủ công |
| `completed` | Workflow hoàn tất theo mục tiêu ban đầu |
| `failed` | Workflow thất bại; có thể còn tác động cần xử lý |

Tên trạng thái có thể khác giữa các workflow engine. Điều quan trọng là không gộp `cancelled`, `compensated` và `failed` thành một trạng thái chung. Người dùng cần biết yêu cầu đã dừng hay chưa, tài nguyên nào còn tồn tại và liệu có hành động tiếp theo cần thực hiện.

### 5.1. Yêu cầu hủy không đồng nghĩa đã hủy xong

API có thể trả về `202 Accepted` khi đã nhận yêu cầu hủy nhưng workflow còn phải dừng một bước đang chạy hoặc kiểm tra side effect. Giao diện nên hiển thị “Đang xử lý yêu cầu hủy” thay vì khẳng định “Đã hủy”. Chỉ chuyển sang trạng thái cuối khi hệ thống xác nhận điều kiện tương ứng.

### 5.2. Hoàn tất workflow và yêu cầu hủy đến đồng thời

Có thể xảy ra race condition: người dùng gửi yêu cầu hủy đúng lúc bước cuối vừa hoàn tất. Workflow cần một quy tắc phân xử dựa trên trạng thái được lưu có tính nhất quán, version hoặc compare-and-swap. Nếu workflow đã hoàn thành trước khi yêu cầu hủy được chấp nhận, hệ thống nên trả trạng thái hoàn tất và hướng dẫn quy trình xóa hoặc decommission nếu người dùng muốn thu hồi kết quả.

## 6. Điểm hủy an toàn (cancellation point)

Workflow nên xác định những điểm mà việc dừng không để lại trạng thái nửa vời. Một điểm hủy an toàn thường nằm giữa hai bước có side effect hoặc sau khi bước hiện tại đã lưu kết quả rõ ràng.

Ví dụ, workflow cấp database có thể có các bước:

1. Xác thực yêu cầu và quyền.
2. Kiểm tra quota và policy.
3. Tạo database.
4. Chờ database sẵn sàng.
5. Tạo secret hoặc credential.
6. Ghi quan hệ vào service catalog.
7. Trả thông tin sử dụng cho người dùng.

Điểm hủy an toàn có thể được kiểm tra sau mỗi bước. Nếu yêu cầu hủy đến khi đang tạo database, workflow không nên giả định API đã dừng chỉ vì client đã ngắt kết nối. Nó cần kiểm tra trạng thái tài nguyên. Nếu database được tạo, ghi lại ID rồi thực hiện chính sách bù tương ứng.

Một số tác vụ không thể bị ngắt giữa chừng. Ví dụ, thao tác thay đổi schema hoặc chuyển dữ liệu có thể cần hoàn tất một đơn vị công việc nhỏ rồi mới dừng. Khi đó, cancellation signal nên được kiểm tra tại checkpoint, không phải bằng cách kết thúc tiến trình đột ngột.

## 7. Thao tác bù và mô hình Saga

Trong workflow phân tán, một quy trình dài thường gồm nhiều giao dịch cục bộ tại các hệ thống khác nhau. Mỗi giao dịch có thể commit độc lập. Saga là một mẫu thiết kế điều phối chuỗi giao dịch đó, đồng thời định nghĩa hành động bù cho các bước cần xử lý khi quy trình không thể tiếp tục.

Ví dụ, một luồng tạo dịch vụ có thể gồm:

| Bước | Side effect | Hành động bù có thể có |
|---|---|---|
| Tạo repository | Repository mới xuất hiện | Archive hoặc xóa repository nếu chưa được sử dụng và policy cho phép |
| Đăng ký catalog | Bản ghi service được tạo | Đánh dấu registration cancelled hoặc xóa bản ghi tạm theo chính sách |
| Cấp database | Database được tạo và có thể phát sinh chi phí | Xóa database nếu chưa có dữ liệu cần giữ; nếu đã dùng, chuyển sang review |
| Tạo secret | Credential được cấp | Thu hồi hoặc rotate credential |
| Tạo network rule | Luồng truy cập được mở | Gỡ rule nếu không còn consumer hợp lệ |
| Khởi tạo pipeline | Pipeline hoặc webhook được kích hoạt | Disable hoặc xóa cấu hình được tạo bởi yêu cầu |

Một chuỗi bù thường chạy theo thứ tự ngược với các bước đã hoàn tất, vì bước sau có thể phụ thuộc bước trước. Tuy nhiên, thứ tự ngược chỉ là điểm khởi đầu. Quan hệ phụ thuộc thực tế và yêu cầu an toàn có thể buộc workflow thu hồi quyền trước, dừng consumer trước hoặc giữ lại tài nguyên để bảo toàn dữ liệu.

### 7.1. Saga orchestration

Trong orchestration, một workflow coordinator theo dõi các bước, trạng thái và hành động bù. Coordinator quyết định bước tiếp theo, phát tín hiệu hủy và gọi compensation khi cần.

Ưu điểm là luồng điều khiển và trạng thái tập trung, dễ xem tiến độ và điều tra. Đổi lại, coordinator cần được vận hành tin cậy, lưu trạng thái bền vững và xử lý lỗi khi chính nó bị gián đoạn.

### 7.2. Saga choreography

Trong choreography, các dịch vụ phát và phản ứng với sự kiện mà không có một coordinator điều khiển mọi bước. Khi một dịch vụ phát sự kiện thất bại, dịch vụ khác có thể thực hiện hành động bù theo quy tắc.

Cách này giảm phụ thuộc vào một coordinator trung tâm nhưng làm luồng tổng thể khó quan sát hơn. Cần correlation ID, event schema, quy tắc idempotency, timeout và cơ chế theo dõi trạng thái xuyên dịch vụ.

### 7.3. Compensation không phải phép đảo ngược toán học

Hành động bù thường không thể khôi phục hoàn toàn thế giới trước đó. Ví dụ, gửi email xác nhận không thể bị “thu hồi” khỏi hộp thư người nhận. Hệ thống có thể gửi email đính chính. Cấp credential rồi thu hồi có thể ngăn sử dụng tiếp nhưng không thể chứng minh credential chưa từng bị lộ. Công bố một endpoint rồi đóng lại không xóa được những lần truy cập đã xảy ra.

Vì vậy, compensation cần được mô tả theo kết quả nghiệp vụ mong muốn: ngăn tác động tiếp tục, khôi phục cấu hình, hoàn tiền, thu hồi quyền, đánh dấu bản ghi hoặc thông báo bên liên quan. Không nên hứa rằng mọi yêu cầu đều có thể “quay về trạng thái ban đầu”.

## 8. Idempotency, retry và kiểm tra trạng thái thực tế

Hủy và bù thường diễn ra khi có timeout, lỗi mạng hoặc hệ thống đích phản hồi không rõ ràng. Nếu thao tác được thử lại nhiều lần, workflow có thể xóa nhầm tài nguyên hoặc thực hiện compensation trùng.

### 8.1. Idempotency cho thao tác gốc

Mỗi yêu cầu nên có `request_id` hoặc idempotency key. Khi gọi API tạo tài nguyên, dùng cùng khóa cho những lần thử lại của cùng một thao tác. Hệ thống đích có thể trả lại kết quả đã tạo thay vì tạo tài nguyên thứ hai.

### 8.2. Idempotency cho compensation

Hành động bù cũng cần idempotent. Nếu thu hồi secret đã bị thu hồi, thao tác nên trả kết quả xác nhận trạng thái thay vì gây lỗi không thể xử lý. Nếu xóa database đã không còn tồn tại, workflow cần xác minh rằng tài nguyên thực sự đã được thu hồi và không bị thay thế bởi tài nguyên khác có cùng tên.

### 8.3. Dùng định danh tài nguyên, không chỉ tên

Compensation nên nhắm tới `resource_id` hoặc ID được hệ thống đích trả về. Không nên xóa theo tên chung như `invoice-db` nếu tên có thể được tái sử dụng hoặc tài nguyên đã được chuyển owner. Ghi lại liên kết giữa request ID, bước workflow và resource ID ngay khi có kết quả.

### 8.4. Retry có giới hạn và backoff

Lỗi tạm thời có thể được thử lại với số lần giới hạn và backoff. Lỗi policy, thiếu quyền hoặc tài nguyên đã được consumer khác sử dụng thường không được giải quyết bằng retry liên tục. Workflow cần phân loại lỗi để quyết định retry, dừng, bù hoặc chuyển người xử lý.

### 8.5. Đối soát trước khi hành động

Nếu không biết bước gốc đã thành công hay chưa, hãy truy vấn hệ thống có thẩm quyền trước khi tạo hoặc xóa. Tránh hành động dựa trên trạng thái cache cũ hoặc suy đoán từ việc không nhận được response.

## 9. Thiết kế hợp đồng hủy cho API và giao diện

Người dùng cần biết một yêu cầu có thể hủy đến giai đoạn nào, việc hủy có thể tạo tác động gì và tài nguyên nào có thể còn lại. Hợp đồng API nên làm rõ những điều này.

Một API minh họa:

```http
POST /requests/req-123/cancel
Idempotency-Key: cancel-req-123
```

Phản hồi có thể cho biết yêu cầu hủy đã được nhận:

```json
{
  "request_id": "req-123",
  "status": "cancel_requested",
  "message": "Yeu cau huy da duoc tiep nhan",
  "status_url": "/requests/req-123"
}
```

Đây là ví dụ minh họa. API thực tế cần xác thực người gửi có quyền hủy yêu cầu, kiểm tra trạng thái hiện tại và xử lý yêu cầu lặp an toàn.

Giao diện nên:

- Hiển thị thao tác hủy khi yêu cầu còn trong giai đoạn có thể yêu cầu dừng.
- Nêu rõ việc hủy có thể kích hoạt thu hồi tài nguyên hoặc cần xử lý thủ công.
- Phân biệt “đã nhận yêu cầu hủy” với “đã hủy xong”.
- Hiển thị các side effect đã xảy ra và tài nguyên còn tồn tại nếu người dùng có quyền xem.
- Cung cấp trạng thái và thời gian dự kiến nếu compensation đang chạy.
- Cho biết khi nào cần người dùng hoặc owner thực hiện bước tiếp theo.

Không nên hứa “hủy tức thì” nếu workflow có các bước không thể ngắt hoặc cần compensation. Một nút hủy có thể gửi yêu cầu ngay lập tức nhưng kết quả cuối cần thời gian để xác minh.

## 10. Hủy và bù theo từng giai đoạn

| Giai đoạn | Có thể hủy trực tiếp? | Có thể cần bù? | Cách xử lý gợi ý |
|---|---|---|---|
| Chưa gửi hoặc đang soạn | Có | Không | Xóa bản nháp hoặc bỏ qua |
| Đã gửi, đang validate | Thường có | Không nếu chưa có side effect | Dừng kiểm tra và ghi nhận cancelled |
| Đang chờ phê duyệt | Thường có | Không nếu chưa tạo tài nguyên | Hủy approval request và thông báo người duyệt |
| Đang chờ trong queue | Có nếu worker chưa nhận | Không | Thu hồi job hoặc đánh dấu cancelled trước khi claim |
| Đang tạo tài nguyên | Tùy API đích | Có thể | Kiểm tra trạng thái tài nguyên, dừng bước tiếp theo và bù nếu đã tạo |
| Đã cấp quyền hoặc secret | Không thể chỉ dừng | Có | Thu hồi quyền hoặc rotate/revoke credential |
| Đã triển khai workload | Có thể dừng các bước tiếp theo | Có thể cần | Rollback deployment hoặc decommission theo policy |
| Đã gửi thông báo hoặc công bố endpoint | Không thể thu hồi hoàn toàn | Có thể cần hành động giảm thiểu | Gửi thông báo đính chính, đóng endpoint hoặc thu hồi quyền |
| Workflow đã hoàn tất | Không còn là hủy workflow | Có thể cần quy trình xóa/decommission riêng | Tạo yêu cầu mới để thu hồi kết quả |

Khả năng hủy thực tế phụ thuộc vào workflow engine và API của từng hệ thống đích. Bảng này là hướng dẫn thiết kế, không phải cam kết rằng mọi hệ thống đều hỗ trợ dừng tức thì.

## 11. Ví dụ: hủy yêu cầu tạo dịch vụ `invoice-api`

Giả sử `team-finance` gửi yêu cầu tạo dịch vụ mới. Workflow đã thực hiện một số bước:

1. Tạo repository `invoice-api` thành công.
2. Đăng ký service ID trong catalog thành công.
3. Tạo database staging thành công.
4. Đang tạo secret để ứng dụng kết nối database.
5. Chưa tạo pipeline và chưa triển khai workload.

Người dùng phát hiện đã chọn nhầm nhóm sở hữu và gửi yêu cầu hủy.

Workflow không nên chỉ dừng tiến trình và đánh dấu `cancelled`, vì repository, catalog entry và database đã tồn tại. Nó cần:

1. Ghi nhận yêu cầu hủy và ngăn các bước pipeline/deployment chưa bắt đầu.
2. Chờ bước tạo secret hoàn tất hoặc xác minh trạng thái tại hệ thống secret manager.
3. Xác định repository đã có commit hoặc consumer chưa; nếu chưa được sử dụng và policy cho phép, archive hoặc xóa theo chính sách. Nếu đã có nội dung, giữ lại và chuyển owner hoặc review.
4. Thu hồi secret nếu đã tạo.
5. Kiểm tra database có dữ liệu hoặc kết nối nào chưa. Nếu chưa có consumer và được phép, xóa database; nếu có dữ liệu cần giữ, chuyển sang xử lý owner thay vì xóa tự động.
6. Cập nhật catalog thành trạng thái cancelled/retired hoặc trạng thái chờ xử lý phù hợp, giữ audit và liên kết tới yêu cầu gốc.
7. Xác minh từng side effect đã được xử lý và cập nhật trạng thái cuối.

Nếu database đã có dữ liệu thử nghiệm mà nhóm muốn giữ, compensation có thể chỉ thu hồi secret và quyền truy cập, còn database được chuyển owner hoặc giữ trong thời hạn có kiểm soát. Kết quả có thể là `partially_compensated` thay vì giả vờ toàn bộ hệ thống đã quay về trạng thái ban đầu.

## 12. Khi nào cần xử lý thủ công?

Không nên tự động bù khi hệ thống không thể xác định chắc chắn tác động hoặc hành động bù có nguy cơ làm mất dữ liệu, ảnh hưởng consumer khác hay vi phạm chính sách.

Các trường hợp nên chuyển sang review:

- Không xác định được API đích đã tạo tài nguyên hay chưa.
- Tài nguyên đã có consumer hoặc chứa dữ liệu cần giữ.
- Tài nguyên dùng chung có nhiều owner hoặc nhiều dịch vụ phụ thuộc.
- Compensation có thể làm gián đoạn production.
- Hành động bù cần quyết định về retention, chi phí hoặc trách nhiệm dữ liệu.
- Nguồn có thẩm quyền không khả dụng và trạng thái thực tế chưa thể xác minh.
- Thao tác bù đã thất bại sau số lần retry cho phép.
- Không có compensation an toàn được định nghĩa cho side effect.

Yêu cầu xử lý thủ công cần có owner, mức ưu tiên, thông tin bước đã hoàn tất, resource ID, hành động đã thử, lỗi, rủi ro và lựa chọn được đề xuất. Người xử lý cần có quyền phù hợp và mọi quyết định phải được ghi audit.

## 13. Bảo vệ dữ liệu và tài nguyên trong quá trình bù

Compensation có thể nguy hiểm hơn thao tác ban đầu nếu nó xóa nhầm hoặc thu hồi sai tài nguyên. Cần thiết kế các guardrail:

- Chỉ bù những side effect do đúng request hoặc workflow tạo ra; dùng resource ID và correlation ID.
- Kiểm tra owner, consumer và dependency trước khi xóa hoặc thu hồi.
- Không xóa dữ liệu chỉ vì yêu cầu gốc bị hủy; tuân theo retention và backup policy.
- Thu hồi quyền hoặc credential theo đúng phạm vi đã cấp, tránh ảnh hưởng credential dùng chung.
- Dùng quyền tối thiểu cho compensation worker.
- Yêu cầu phê duyệt hoặc xác nhận bổ sung cho hành động bù có rủi ro cao.
- Giữ audit record và lịch sử trạng thái; không xóa bằng chứng của workflow.
- Đặt timeout, retry limit và dead-letter hoặc hàng đợi xử lý thủ công.
- Theo dõi chi phí của tài nguyên còn tồn tại trong lúc chờ xử lý.

Một thao tác bù cần được xem là hành động có rủi ro riêng. Việc người dùng đã yêu cầu hủy không tự động cấp quyền cho workflow xóa mọi tài nguyên liên quan.

## 14. Kiểm thử và quan sát quy trình hủy/bù

Workflow chỉ đáng tin cậy nếu các đường hủy và bù được kiểm thử giống như luồng thành công. Các tình huống cần thử gồm:

1. Hủy trước khi worker bắt đầu.
2. Hủy trong lúc một API đích đang xử lý.
3. API đích đã thành công nhưng response bị timeout.
4. Hủy sau khi một hoặc nhiều side effect đã hoàn tất.
5. Hai yêu cầu hủy được gửi gần như đồng thời.
6. Workflow hoàn tất đúng lúc yêu cầu hủy đến.
7. Compensation được gửi lặp do retry.
8. Compensation thất bại vì hệ thống đích tạm thời không khả dụng.
9. Tài nguyên đã có consumer trước khi compensation chạy.
10. Workflow engine khởi động lại trong khi đang bù.

Các chỉ số vận hành nên gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| Cancellation request rate | Tần suất người dùng yêu cầu hủy theo loại workflow |
| Cancellation completion time | Thời gian từ khi nhận yêu cầu hủy đến khi đạt trạng thái cuối |
| Compensation rate | Tỷ lệ workflow cần thực hiện bù sau khi có side effect |
| Compensation success rate | Tỷ lệ thao tác bù hoàn tất và được xác minh |
| Partial compensation count | Số workflow còn tác động cần xử lý tiếp |
| Compensation retry count | Số lần thử lại và loại lỗi gây retry |
| Manual recovery backlog | Số yêu cầu chờ người xử lý và tuổi của chúng |
| Orphaned resource count | Tài nguyên còn tồn tại nhưng không có quan hệ owner/request hợp lệ |
| Residual cost | Chi phí tiếp tục phát sinh từ tài nguyên chưa thu hồi |

Log và trace cần liên kết request ID, workflow ID, step ID, resource ID và compensation ID. Không đưa secret hoặc dữ liệu nhạy cảm vào log. Khi một yêu cầu kết thúc ở `partially_compensated`, dashboard vận hành phải giúp đội phụ trách tìm được side effect còn lại và người chịu trách nhiệm xử lý.

## 15. Những sai lầm thường gặp

**Đánh dấu cancelled ngay khi nhận yêu cầu.** Workflow có thể còn bước đang chạy hoặc tài nguyên đã tạo. Hãy dùng trạng thái `cancel_requested` và chỉ kết thúc khi đã xác minh kết quả.

**Cho rằng ngắt kết nối sẽ dừng hệ thống đích.** Client timeout không đảm bảo API đích đã hủy công việc. Hãy kiểm tra trạng thái bằng request ID hoặc resource ID.

**Xóa tất cả tài nguyên đã tạo.** Tài nguyên có thể đã có dữ liệu hoặc consumer. Hãy kiểm tra ownership, dependency và retention trước khi bù.

**Không ghi lại side effect từng bước.** Khi workflow restart, hệ thống không biết cần bù những gì. Hãy lưu trạng thái bền vững sau mỗi bước có tác động.

**Compensation không idempotent.** Retry có thể xóa nhầm hoặc gây lỗi lặp. Hãy thiết kế hành động bù an toàn khi chạy nhiều lần.

**Coi compensation là rollback hoàn hảo.** Một số tác động đã được bên ngoài quan sát hoặc không thể thu hồi. Hãy định nghĩa kết quả bù thực tế và ghi nhận giới hạn.

**Chạy bù theo thứ tự tùy ý.** Bù một tài nguyên trước khi dừng consumer có thể làm phát sinh lỗi hoặc mất dữ liệu. Hãy xác định dependency và thứ tự xử lý phù hợp.

**Không có đường xử lý thủ công.** Khi bù thất bại, yêu cầu bị treo hoặc tài nguyên mồ côi. Hãy có hàng đợi, owner, SLA và hướng dẫn xử lý.

**Dùng hủy workflow thay cho decommission.** Nếu workflow đã hoàn tất, cần một yêu cầu mới để ngừng dịch vụ và thu hồi tài nguyên theo vòng đời, không giả lập hủy một công việc đã xong.

## 16. Danh sách kiểm tra thiết kế

- [ ] Mỗi bước được phân loại theo side effect và khả năng hủy.
- [ ] Workflow lưu trạng thái bền vững của từng bước và resource ID.
- [ ] Có cancellation point và quy tắc xử lý bước đang chạy.
- [ ] Timeout được phân biệt với thất bại chắc chắn của hệ thống đích.
- [ ] Có compensation được định nghĩa cho từng side effect cần xử lý.
- [ ] Hành động bù có idempotency, retry limit và xác minh kết quả.
- [ ] Thứ tự bù xét tới dependency và consumer.
- [ ] Xóa hoặc thu hồi kiểm tra owner, dữ liệu, retention và phạm vi ảnh hưởng.
- [ ] Trạng thái cancelled, compensated, partially compensated và failed được phân biệt.
- [ ] Race condition giữa hoàn tất và yêu cầu hủy được xử lý nhất quán.
- [ ] Có quy trình chuyển xử lý thủ công khi không thể bù an toàn.
- [ ] Audit và telemetry liên kết được request, step, resource và compensation.
- [ ] Giao diện nói rõ yêu cầu hủy đã nhận hay đã hoàn tất.
- [ ] Có kiểm thử lỗi, retry, restart và compensation thất bại.

## 17. Bài tập áp dụng

Chọn một workflow tạo dịch vụ gồm các bước: tạo repository, đăng ký catalog, cấp database, tạo secret, cấu hình mạng và triển khai staging. Với mỗi bước, ghi side effect, điểm commit, resource ID, khả năng hủy, hành động bù và điều kiện phải chuyển sang xử lý thủ công.

Sau đó mô phỏng ba tình huống: người dùng hủy trước khi cấp database; người dùng hủy sau khi database và secret đã tạo; người dùng hủy đúng lúc bước triển khai hoàn tất. Xác định trạng thái workflow, các bước cần dừng, compensation cần chạy và thông tin giao diện phải hiển thị. Bài tập hoàn thành khi bạn giải thích được vì sao một trường hợp kết thúc ở `cancelled`, trường hợp khác ở `compensated` hoặc `partially_compensated`.

## Kết luận

Hủy phù hợp khi workflow còn có thể dừng mà không để lại side effect cần xử lý. Khi một hoặc nhiều bước đã thay đổi hệ thống bên ngoài, nền tảng phải xác định tác động còn tồn tại và thực hiện thao tác bù an toàn hoặc chuyển sang xử lý thủ công. Việc lưu trạng thái từng bước, dùng định danh ổn định, thiết kế compensation idempotent, kiểm tra consumer và phân biệt trạng thái cuối giúp IDP xử lý yêu cầu hủy một cách có thể dự đoán, đồng thời hạn chế tài nguyên mồ côi, mất dữ liệu và chi phí ngoài dự kiến.

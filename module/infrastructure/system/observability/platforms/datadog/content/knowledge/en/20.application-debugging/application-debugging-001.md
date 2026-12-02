# Error Tracking và cách nhóm lỗi theo dấu vết

## 1. Mục tiêu học tập

Một đợt sự cố có thể tạo ra hàng nghìn bản ghi lỗi, nhưng đội vận hành thường cần xử lý một số ít vấn đề có ý nghĩa. Error Tracking giúp tổ chức những lần xuất hiện lỗi thành các nhóm để theo dõi, ưu tiên và điều tra. Chất lượng nhóm phụ thuộc dữ liệu lỗi và cách nhận diện các lần xuất hiện có liên quan.

Trong bài này, “dấu vết” chủ yếu là stack trace và thông tin lỗi dùng để nhận diện. Nó khác distributed trace mô tả hành trình của một lần xử lý. Hai loại dấu vết bổ sung cho nhau: stack giúp hiểu code path của lỗi, còn trace giúp hiểu bối cảnh và tác động của lần xử lý đó.

Sau bài này, bạn có thể:

- Phân biệt error event, issue, stack trace, distributed trace và fingerprint.
- Giải thích lợi ích cùng giới hạn của việc nhóm lỗi tự động.
- Chuẩn bị dữ liệu lỗi có loại exception, thông báo và stack đủ hữu ích.
- Nhận ra hiện tượng tách một vấn đề thành quá nhiều nhóm hoặc gộp các vấn đề khác nhau.
- Dùng service, env, version, logs và APM để kiểm tra nhóm lỗi.
- Ưu tiên xử lý theo tác động, xác minh sau sửa và kiểm soát dữ liệu nhạy cảm.

Các nguồn dữ liệu đủ điều kiện, trường được hỗ trợ, khả năng chỉnh nhóm và cách thể hiện trạng thái phụ thuộc sản phẩm, runtime cùng cấu hình Datadog đang dùng. Cần xác nhận trên môi trường thực tế, không giả định mọi bản ghi có mức error đều tự trở thành issue.

## 2. Từ nhiều lần lỗi tới một vấn đề cần xử lý

Giả sử một lỗi timeout khi xác nhận đơn hàng xuất hiện 3.000 lần. Mỗi lần có order ID, thời gian và request khác nhau, nhưng đều đi qua cùng đường gọi tới inventory.

Nếu xử lý từng dòng log, bạn sẽ mất thời gian lặp lại. Nếu gom tất cả exception timeout của mọi dịch vụ thành một vấn đề, bạn lại có thể trộn lỗi inventory với lỗi payment hoặc xác thực.

Error Tracking nằm giữa hai cực đó: tập hợp các lần xuất hiện theo dấu hiệu đủ giống để điều tra và theo dõi. Mục tiêu là một nhóm có ngữ nghĩa vận hành hữu ích, chứ không chỉ giảm số dòng hiển thị.

```mermaid
flowchart LR
    A[Lỗi trong ứng dụng] --> B[Telemetry có dữ liệu lỗi]
    B --> C[Thu thập và chuẩn hóa]
    C --> D[Nhận diện và nhóm]
    D --> E[Issue để điều tra]
    E --> F[Logs traces và tác động]
    F --> G[Sửa và xác minh]
```

Sơ đồ mô tả các bước khái niệm. Việc lỗi được thu thập từ APM, logs hoặc một nguồn khác, cùng điều kiện đủ để tạo issue, cần theo cấu hình được hỗ trợ. Không nên coi đây là một đường xử lý duy nhất cho mọi loại ứng dụng.

## 3. Năm khái niệm phải tách rõ

| Khái niệm | Ý nghĩa | Không nên đồng nhất với |
|---|---|---|
| Error event hoặc occurrence | Một lần dữ liệu lỗi được ghi nhận theo nguồn thu thập | Một người dùng hoặc một request duy nhất |
| Issue | Nhóm lỗi được hệ thống tổ chức để theo dõi và điều tra | Một nguyên nhân gốc đã được chứng minh |
| Stack trace | Chuỗi frame và thông tin exception theo runtime | Distributed trace của request |
| Distributed trace | Các span liên quan trong một lần xử lý phân tán | Fingerprint dùng cho mọi lần lỗi giống nhau |
| Fingerprint/signature | Dấu hiệu hoặc khóa dùng để nhận diện nhóm theo cơ chế áp dụng | Trace ID, user ID hoặc order ID |

Một request có thể tạo nhiều error events: một dependency lỗi, retry nhiều lần, một span lỗi và một log ở lớp xử lý. Một lỗi trong job nền cũng có thể không gắn với request HTTP nào.

Một issue có nhiều occurrence không chứng minh mỗi occurrence có cùng nguyên nhân cuối cùng. Nó là tập dữ liệu được nhóm theo quy tắc. Bạn vẫn cần kiểm tra các mẫu đại diện, bối cảnh và đường lỗi.

## 4. Stack trace cho biết điều gì?

Một exception trong Java có thể mang:

- Loại exception.
- Thông báo mô tả lỗi.
- Các frame ở thời điểm stack được ghi nhận.
- Chuỗi nguyên nhân `Caused by`.
- Các thông tin bổ sung như suppressed exceptions tùy trường hợp.

Ví dụ rút gọn:

```text
InventoryUnavailableException: Không thể đọc tồn kho
    at CheckoutService.confirm(...)
    at CheckoutController.confirm(...)
Caused by: SocketTimeoutException: Read timed out
    at InventoryClient.fetch(...)
    at InventoryGateway.read(...)
```

Ví dụ chỉ minh họa thông tin cần giữ, không đại diện stack thật của một thư viện cụ thể. Wrapper ở lớp nghiệp vụ và nguyên nhân phía dưới đều có thể hữu ích. Nếu chỉ lưu chuỗi “Không thể đọc tồn kho”, bạn đã bỏ mất loại nguyên nhân cùng đường gọi.

Stack trace thường cho thấy nơi exception được tạo hoặc ghi lại theo hành vi runtime. Nó không tự kể toàn bộ lịch sử hoạt động trước lỗi, toàn bộ biến cục bộ hay trạng thái downstream. Distributed trace, logs và metrics giúp bổ sung những phần đó.

Đừng mặc định frame đầu tiên luôn là vị trí cần sửa. Nó có thể là thư viện, wrapper hoặc điểm phát hiện triệu chứng. Cần đọc chuỗi nguyên nhân và các frame ứng dụng có ý nghĩa.

## 5. Nhóm tự động là một mô hình nhận diện

Hệ thống nhóm lỗi có thể dựa vào loại lỗi, thông báo, stack, code location và các thông tin khác theo nguồn cùng thuật toán đang áp dụng. Không nên tự coi một công thức đơn giản là mô tả chính xác thuật toán nội bộ của Datadog.

Một mô hình hữu ích để suy nghĩ là:

```text
Dữ liệu lỗi có cấu trúc
    → nhận diện các phần ổn định
    → phân biệt với phần biến thiên theo lần chạy
    → tạo hoặc tìm nhóm phù hợp
```

Các phần ổn định có thể là loại exception, đường gọi ứng dụng và thao tác đang thất bại. Phần biến thiên có thể gồm request ID, timestamp, mã đơn hàng hoặc giá trị đầu vào.

Nếu phần biến thiên chi phối nhận diện, một vấn đề có thể bị tách thành quá nhiều issue. Nếu bỏ quá nhiều thông tin phân biệt, các lỗi khác nhau có thể bị gộp. Không có nghĩa mọi giá trị biến thiên đều phải bị xóa khỏi toàn bộ telemetry; cần giữ bối cảnh phù hợp ở trường riêng và kiểm soát dữ liệu.

## 6. Hai lỗi nhóm thường gặp

### Tách quá nhiều nhóm

Ví dụ cùng một lỗi có thông báo:

```text
Cannot confirm order 10001 at 10:01:02
Cannot confirm order 10002 at 10:01:03
Cannot confirm order 10003 at 10:01:04
```

Nếu hệ thống không nhận diện được phần ổn định, các giá trị thay đổi có thể tạo nhiều nhóm. Một nguyên nhân khác là stack bị cắt hoặc mỗi bản ghi chỉ còn một dòng khác nhau.

Dấu hiệu vận hành là nhiều issue nhỏ có cùng đường gọi và cùng cách khắc phục. Người trực phải lặp lại triage, trong khi tổng ảnh hưởng bị chia nhỏ.

### Gộp quá rộng

Ví dụ mọi lỗi dùng cùng thông báo:

```text
Something went wrong
```

Nếu thiếu loại lỗi và stack, lỗi timeout inventory, lỗi dữ liệu payment và lỗi xác thực có thể khó phân biệt. Một fingerprint tùy chỉnh quá rộng cũng có thể tạo vấn đề tương tự.

Dấu hiệu là một issue chứa nhiều exception, endpoint hoặc cách xử lý không tương đồng. Sửa một phần nhưng issue vẫn có lỗi từ đường khác, khiến kết quả theo dõi trở nên khó hiểu.

## 7. Chuẩn bị dữ liệu lỗi có cấu trúc

Một bản ghi lỗi hữu ích nên có ít nhất thông tin định danh workload, thời gian, loại lỗi, thông báo và stack khi có. Với nguồn log sử dụng schema phù hợp, cấu trúc có thể được biểu diễn như sau:

```json
{
  "service": "checkout-api",
  "env": "staging",
  "version": "checkout-42",
  "status": "error",
  "message": "Inventory read failed during order confirmation",
  "error": {
    "kind": "java.net.SocketTimeoutException",
    "message": "Read timed out",
    "stack": "java.net.SocketTimeoutException: Read timed out\n    at InventoryClient.fetch(...)\n    at CheckoutService.confirm(...)"
  }
}
```

Stack trong ví dụ được rút gọn. Khi triển khai, xác nhận parser, trường chuẩn hóa và điều kiện Error Tracking của đúng nguồn dữ liệu; chỉ có JSON giống ví dụ chưa chứng minh issue sẽ tự xuất hiện.

Không giả định schema log và schema span có cùng tên thuộc tính hoặc cách ánh xạ. Tracer, logger và pipeline có thể dùng cơ chế khác nhau. Kiểm tra dữ liệu nhận thực tế ở nguồn trước khi điều tra cách nhóm.

Các trường bối cảnh như thao tác, route chuẩn hóa hoặc dependency có thể giúp triage, nhưng không thay thế stack. Tránh đưa secret, body hoặc dữ liệu cá nhân vào message để “đủ chi tiết”.

## 8. Giữ nguyên exception thay vì chỉ ghi message

Trong Java, ghi mỗi `exception.getMessage()` thường làm mất loại exception, stack và chuỗi nguyên nhân. Nếu logger được cấu hình đúng, truyền đối tượng exception ở vị trí phù hợp giúp lưu thông tin đầy đủ hơn.

Ví dụ minh họa với logger có overload nhận Throwable:

```java
logger.error("Inventory read failed during order confirmation", exception);
```

Cần xác nhận logging framework, formatter và collector thật sự giữ exception thành dữ liệu mong muốn. Một formatter chỉ in message vẫn có thể làm mất thông tin dù code đã truyền Throwable.

Khi chuyển exception qua lớp nghiệp vụ, giữ nguyên nhân nếu ngữ nghĩa cho phép:

```java
throw new InventoryUnavailableException(
    "Cannot read inventory during confirmation", cause);
```

`InventoryUnavailableException` là kiểu nghiệp vụ do ứng dụng định nghĩa và cần có constructor nhận nguyên nhân. Ví dụ này không yêu cầu vừa log vừa rethrow ở mọi tầng.

Nếu mỗi lớp đều log cùng exception rồi ném tiếp, một lần lỗi có thể tạo nhiều bản ghi gần giống. Xác định lớp chịu trách nhiệm ghi sự kiện cuối và giữ bối cảnh ở các lớp cần thiết, tránh nhân số occurrence mà không có thêm giá trị.

## 9. Stack nhiều dòng phải còn là một sự kiện

Một stack trace có nhiều dòng. Nếu collector tách mỗi dòng thành một log độc lập, dòng chứa exception và các frame có thể không còn cùng sự kiện để phân tích.

Dữ liệu có cấu trúc với một trường stack thường giúp giữ ranh giới rõ hơn. Nếu ứng dụng xuất văn bản nhiều dòng, cần cấu hình thu thập phù hợp với định dạng và kiểm chứng kết quả nhận được.

Các lỗi pipeline cần kiểm tra:

- Stack bị cắt do giới hạn kích thước.
- Frame ứng dụng bị loại trong bước xử lý.
- Trường lỗi vẫn nằm trong một chuỗi JSON chưa được parse.
- Chuỗi nguyên nhân bị mất sau khi remap.
- Status hoặc nguồn bị gán sai.
- Quy tắc che dữ liệu vô tình xóa toàn bộ thông tin nhận diện.

Đọc một mẫu dữ liệu đã xử lý trước khi sửa fingerprint. Nếu đầu vào đã thiếu stack, thay quy tắc nhóm có thể chỉ che triệu chứng và làm các issue mới kém chính xác hơn.

## 10. Fingerprint tùy chỉnh cần có mục tiêu rõ

Một số nguồn và cấu hình có thể hỗ trợ cung cấp fingerprint hoặc cơ chế chỉnh nhóm. Chỉ dùng theo khả năng được hỗ trợ và xác nhận đúng tên trường, phạm vi cùng cách áp dụng của môi trường thực tế.

Trước khi tùy chỉnh, trả lời:

```text
Nhóm tự động đang sai ở đâu?
Những lỗi nào thực sự nên cùng một nhóm?
Những lỗi nào bắt buộc phải tách?
Ai sở hữu cách khắc phục của nhóm?
Quy tắc có ổn định qua deploy không?
Dữ liệu nào vẫn giữ để điều tra từng occurrence?
```

Một khóa chính sách minh họa có thể là:

```text
checkout.confirm.inventory.read-timeout
```

Đây là ví dụ về ý nghĩa của một khóa ổn định, không phải tên thuộc tính cấu hình Datadog. Nó chỉ hợp lý nếu các occurrence được gom thực sự có cùng phạm vi điều tra. Không gom mọi timeout toàn hệ thống vào khóa này.

Không dùng trace ID, order ID, user ID, timestamp hoặc toàn bộ message chứa biến làm fingerprint. Những giá trị đó thay đổi theo occurrence, trái với mục tiêu nhận diện vấn đề lặp lại.

## 11. Đánh giá quy tắc nhóm bằng hai phía

Một quy tắc tốt cần tránh cả tách nhầm lẫn gộp nhầm. Chuẩn bị tập mẫu nhỏ có chủ đích:

| Mẫu | Đặc điểm | Kỳ vọng cần xem xét |
|---|---|---|
| A1 và A2 | Cùng timeout inventory, khác order ID | Có thể nên cùng nhóm |
| A3 | Cùng lỗi, khác timestamp | Không nên chỉ vì timestamp mà tách |
| B1 | Timeout payment ở đường gọi khác | Có thể cần tách A |
| C1 | Lỗi validation hợp lệ của đầu vào | Không mặc định cùng lỗi hạ tầng |
| D1 | Wrapper nghiệp vụ cùng loại nhưng nguyên nhân khác | Cần kiểm tra chuỗi nguyên nhân |
| A4 | Cùng lỗi sau deploy, line number thay đổi | Kiểm tra ý nghĩa giữ nhóm qua version |

Kỳ vọng phải theo mục tiêu xử lý, không chỉ theo việc tên exception giống nhau. Hai timeout có thể do cùng dependency gặp sự cố, nhưng cũng có thể cần ownership hoặc cách khắc phục khác.

Không khẳng định nhóm tự động luôn tách hoặc luôn giữ nhóm khi số dòng code thay đổi. Thuật toán và nguồn dữ liệu có thể chuẩn hóa khác nhau. Kiểm chứng với dữ liệu thật của mình.

Nếu thay quy tắc, ghi thời điểm và lý do. Số issue trước/sau thay đổi có thể không còn so sánh trực tiếp; ít issue hơn không tự nghĩa lỗi đã giảm.

## 12. Service, env và version giúp hiểu nhóm

Nhóm lỗi chỉ hữu ích khi biết workload nào bị ảnh hưởng. `service` chỉ ứng dụng logic, `env` phân biệt môi trường, còn `version` giúp đối chiếu với bản triển khai.

Ví dụ một issue có occurrence ở cả hai version:

```text
checkout-41: đã xuất hiện từ trước
checkout-42: tiếp tục xuất hiện sau deploy
```

Điều đó khác với một lỗi chỉ bắt đầu được ghi nhận ở checkout-42. Tuy nhiên, “first seen” trong dữ liệu quan sát không nhất thiết là lần đầu tuyệt đối trong lịch sử hệ thống. Thu thập mới được bật, retention, backfill hoặc thay đổi quy tắc nhóm có thể ảnh hưởng cách diễn giải.

Không thêm version vào fingerprint theo thói quen nếu mục tiêu là theo dõi cùng vấn đề xuyên các lần phát hành. Làm vậy có thể tạo issue mới cho mỗi release dù lỗi chưa được sửa. Ngược lại, thay đổi hành vi thực sự khác nhau cần được xem xét để tránh gộp thiếu ý nghĩa.

Phạm vi nhóm giữa các service, env hoặc nguồn tùy cơ chế sản phẩm. Đừng suy ra cùng chuỗi fingerprint chắc chắn có cùng phạm vi toàn tổ chức; hãy kiểm tra cách hệ thống thực tế áp dụng.

## 13. Stack trace và distributed trace bổ sung cho nhau

Stack trace giúp tìm code path của lỗi. Distributed trace giúp xem lỗi xảy ra trong hoạt động nào, gọi dependency nào, có retry không và kết quả của toàn bộ request là gì.

Một trình tự điều tra:

1. Mở issue và xem một số occurrence đại diện.
2. Xác nhận loại lỗi, stack, service, env, version và thời gian.
3. Nếu có liên kết trace được hỗ trợ, đi tới span hoặc trace tương ứng.
4. Đọc dependency, timeout, retry và các nhánh xử lý quanh lỗi.
5. Đối chiếu logs cùng metrics trong khoảng liên quan.
6. Kiểm tra kết quả nghiệp vụ cuối thay vì chỉ trạng thái một span.

Một exception được bắt rồi trả fallback có thể làm dependency span lỗi nhưng request cuối vẫn trả thành công theo chính sách ứng dụng. Cần biết fallback có đáp ứng nghiệp vụ không, không chỉ thấy mã HTTP 200.

Ngược lại, một response lỗi không phải lúc nào cũng có exception stack hữu ích. Lỗi có thể được tạo bằng kiểm tra điều kiện và trả status. Cách instrument cùng dữ liệu ứng dụng quyết định bằng chứng có sẵn.

## 14. Một request có thể tạo nhiều lỗi quan sát được

Giả sử 10.000 request có 50 request gặp một dependency lỗi. Mỗi request đó thử ba lần và mỗi lần đều ghi một error event:

```text
Request bị ảnh hưởng: 50
Error events từ các lần thử: 150
Tỷ lệ request bị ảnh hưởng: 50 / 10.000 = 0,5%
Tỷ lệ event/request: 150 / 10.000 = 1,5%
```

Hai tỷ lệ có mẫu số và ý nghĩa khác nhau. Chưa kể một lần thử có thể tạo cả span lỗi và log lỗi tùy cách thu thập. Không mặc định các nguồn tự khử trùng mọi sự kiện của cùng request.

Vì vậy, số occurrence giúp hiểu tần suất dữ liệu lỗi, nhưng không tự bằng số user, request hoặc giao dịch thất bại. Muốn đo tác động cần phép đếm ở đơn vị phù hợp.

Một lỗi nền có thể ảnh hưởng nhiều request mà không tạo một occurrence cho mỗi người dùng. Ngược lại, một người dùng có thể tạo nhiều request và nhiều retry. Giữ rõ đơn vị khi báo cáo tác động.

## 15. Ưu tiên issue theo tác động

Không nên chỉ sắp xếp theo số occurrence. Một lỗi xuất hiện ít nhưng làm thanh toán thất bại có thể quan trọng hơn một lỗi lặp nhiều ở một tác vụ phụ được phục hồi an toàn.

| Góc nhìn | Câu hỏi |
|---|---|
| Nghiệp vụ | Người dùng không thực hiện được việc gì? |
| Phạm vi | Service, endpoint, region, version hoặc nhóm workload nào bị ảnh hưởng? |
| Tần suất | Lỗi đang tăng, giảm hay chỉ có một đợt? |
| Kết quả cuối | Có fallback, retry thành công hay thất bại hoàn toàn? |
| Độ mới | Lỗi mới được quan sát sau thay đổi nào? |
| Tài nguyên | Lỗi có làm cạn pool, backlog hoặc tăng tải do retry không? |
| Độ tin cậy dữ liệu | Nhóm có đồng nhất và dữ liệu có bị thiếu không? |

Dùng metrics tỷ lệ lỗi và latency để đặt occurrence vào bối cảnh traffic. Một issue tăng gấp đôi khi traffic tăng gấp mười khác với issue tăng gấp đôi khi traffic giảm.

Gắn ownership theo service hoặc đường nghiệp vụ thực tế. Một stack ở thư viện dùng chung không tự nghĩa đội thư viện là bên cần xử lý sự cố; lỗi có thể do cấu hình hoặc cách dùng ở ứng dụng.

## 16. Quy trình triage một issue

Có thể dùng một vòng điều tra ngắn:

```mermaid
flowchart TD
    A[Issue cần xem] --> B[Kiểm tra một số occurrence]
    B --> C{Nhóm có đồng nhất?}
    C -->|Chưa| D[Kiểm tra schema stack và quy tắc nhóm]
    C -->|Có| E[Xác định service env version và tác động]
    D --> E
    E --> F[Liên kết logs traces metrics]
    F --> G[Giả thuyết nguyên nhân]
    G --> H[Thay đổi hoặc giảm tác động]
    H --> I[Xác minh dưới traffic phù hợp]
```

Một occurrence đầu tiên giúp bắt đầu, nhưng không luôn đại diện cả nhóm. Chọn thêm mẫu từ thời điểm khác, version khác và đường gọi khác nếu issue có nhiều biến thể.

Ghi riêng điều đã biết và điều đang giả định. Ví dụ “SocketTimeoutException ở InventoryClient” là bằng chứng stack. “Inventory server quá tải” mới là giả thuyết cần metrics hoặc dữ liệu downstream xác nhận; network, pool hoặc deadline cũng có thể liên quan.

Việc đóng, giải quyết hoặc đánh dấu trạng thái trong công cụ là thao tác quản lý. Nó không tự xác nhận code đã được sửa trên mọi instance đang phục vụ traffic.

## 17. Tình huống: issue timeout có hai nguyên nhân

Một issue có nhiều timeout ở cùng client đọc inventory. Ban đầu đội vận hành cho rằng tất cả do inventory server chậm.

Các occurrence được chia theo version và thời gian cho thấy:

- Version cũ có một số timeout trùng với đợt downstream latency tăng.
- Version mới có nhiều timeout ngay cả khi downstream ổn định.
- Traces ở version mới có thời gian chờ pool dài trước khi gửi yêu cầu.
- Stack wrapper giống nhau nên dữ liệu đã được nhóm gần nhau.

Nhóm lỗi hữu ích vì cùng đường nghiệp vụ bị ảnh hưởng, nhưng chưa đủ chứng minh một nguyên nhân. Cần tách các giả thuyết: downstream chậm ở một thời điểm và cấu hình/tài nguyên client ở một version.

Quyết định giữ hay tách issue phụ thuộc khả năng của công cụ cùng mục tiêu theo dõi. Dù chọn cách nào, phần ghi nhận cần phân biệt hai điều kiện và hai phép xác minh. Không dùng cùng cách khắc phục cho mọi occurrence chỉ vì chúng đang ở một nhóm.

## 18. Tình huống: nhiều issue sau khi đổi cách ghi log

Sau một bản triển khai, số issue tăng đột biến nhưng tỷ lệ request thất bại không đổi. Message mới chứa mã đơn hàng và timestamp, còn formatter không giữ exception thành trường stack như trước.

Hướng kiểm tra là so một mẫu log trước và sau:

1. Loại lỗi và stack có còn được parse đúng không?
2. Message có đưa thêm phần biến thiên không?
3. Một stack có bị tách thành nhiều log không?
4. Cùng exception có bị log lại ở nhiều lớp không?
5. Pipeline có thay đổi mapping hoặc redaction không?

Nếu nguyên nhân là dữ liệu nhóm bị thay đổi, sửa schema và xác minh dữ liệu mới trước khi kết luận ứng dụng có thêm nhiều bug. Ghi thời điểm đổi cách ghi log vì số issue ở hai giai đoạn có thể không cùng định nghĩa.

Không giải quyết bằng cách đặt một fingerprint chung cho mọi lỗi. Cách đó có thể làm số nhóm giảm nhưng che các vấn đề thật khác nhau.

## 19. Xác minh sau khi sửa

Một sửa lỗi cần được xác nhận ở đúng version, môi trường và traffic. Không thấy occurrence mới trong một khoảng vắng request chưa đủ bằng chứng.

Các bước nên có:

- Xác nhận artifact và version đã tới các instance cần thiết.
- Kiểm tra còn version cũ phục vụ request không.
- Tạo hoặc quan sát đường xử lý từng gây lỗi với dữ liệu phù hợp.
- Đối chiếu occurrence theo thời gian cùng kết quả request và nghiệp vụ.
- Kiểm tra retry, fallback, latency và tài nguyên để phát hiện lỗi bị che hoặc chuyển dạng.
- Giữ thời gian quan sát đủ cho điều kiện kích hoạt, nhất là lỗi theo lịch hoặc tải cao.

Nếu stack hoặc message thay đổi sau sửa, lỗi có thể xuất hiện dưới issue khác. Giảm occurrence ở nhóm cũ chưa chắc nghĩa nguyên nhân biến mất. Xem cả tỷ lệ lỗi tổng, các nhóm mới và kết quả nghiệp vụ.

Ngược lại, occurrence từ version cũ còn chạy hoặc dữ liệu đến trễ không tự chứng minh sửa lỗi ở version mới thất bại. Cần đọc version và timestamp của sự kiện thay vì chỉ thời điểm nó xuất hiện trên giao diện.

## 20. Bài thực hành nhóm lỗi có kiểm soát

Dùng ứng dụng lab và dữ liệu giả. Chuẩn bị các trường hợp có kết quả biết trước, không cần tạo tải lớn:

| Trường hợp | Thay đổi có chủ đích | Điều kiểm chứng |
|---|---|---|
| Cùng lỗi lặp | Giữ code path, đổi mã dữ liệu giả | Nhóm có bị tách vì giá trị biến thiên không |
| Khác nguyên nhân | Cùng wrapper, cause khác | Có giữ đủ chuỗi nguyên nhân để phân biệt không |
| Khác đường gọi | Cùng loại exception, thao tác khác | Nhóm có phù hợp mục tiêu điều tra không |
| Qua version | Thay version, giữ lỗi logic | Theo dõi được lỗi còn tồn tại sau deploy không |
| Retry | Một request có nhiều lần thử | Phân biệt occurrence với request bị ảnh hưởng |
| Fallback | Dependency lỗi, kết quả cuối được phục hồi | Hiểu lỗi kỹ thuật và kết quả nghiệp vụ |
| Thiếu stack | Bản ghi chỉ có message | Nhận ra giới hạn dữ liệu trước khi chỉnh nhóm |

Với mỗi trường hợp, ghi dữ liệu đầu vào, nguồn thu thập, nhóm nhận được và kỳ vọng. Nếu sản phẩm hoặc cấu hình không nhận một loại dữ liệu, ghi rõ điều kiện còn thiếu thay vì suy ra thuật toán nhóm sai.

Chỉ thử fingerprint tùy chỉnh sau khi hiểu nhóm tự động và xác nhận nguồn hỗ trợ. Kiểm tra lại cả trường hợp cần gộp lẫn trường hợp cần tách.

## 21. Dữ liệu nhạy cảm, cardinality và chi phí

Thông báo exception có thể chứa URL, query, dữ liệu người dùng hoặc thông tin kết nối. Stack cũng có thể để lộ cấu trúc code và thư viện. Chọn dữ liệu cần thiết, che phần nhạy cảm theo chính sách và kiểm tra kết quả sau xử lý.

Tránh hai cực: đưa toàn bộ payload vào error message, hoặc xóa sạch loại lỗi cùng stack khiến nhóm không còn hữu ích. Thường nên giữ thông tin kỹ thuật ổn định và đưa bối cảnh được phép vào trường riêng.

Các định danh biến thiên như request ID có thể hữu ích cho tìm một lần xử lý, nhưng không nên được dùng làm fingerprint hay tag cho mọi metric. `service`, `env`, `version`, route chuẩn hóa và loại thao tác ổn định thường dễ tổng hợp hơn.

Giảm số issue bằng cách gộp rộng không có nghĩa lượng dữ liệu thu thập hoặc chi phí đã giảm. Chi phí phụ thuộc nguồn và cách tính của sản phẩm đang áp dụng. Theo dõi lượng logs/traces, mức lặp do retry và giá trị của dữ liệu, đồng thời giữ bằng chứng cần cho điều tra.

Error Tracking tổ chức dữ liệu lỗi; nó không thay thế hoàn toàn alerting, SLO, logs, APM hay kiểm thử. Một nhóm lỗi đã được theo dõi vẫn cần cơ chế phát hiện tác động và quy trình xử lý phù hợp.

## 22. Mẫu ghi nhận issue

```text
Mô tả vấn đề và tác động:
Service / env / version:
Nguồn dữ liệu lỗi:
Thời gian được quan sát:

Dấu hiệu nhận diện:
Loại exception:
Message ổn định:
Call path và cause quan trọng:
Fingerprint tùy chỉnh có dùng không:

Kiểm tra nhóm:
Các occurrence đại diện:
Dấu hiệu tách quá nhiều hoặc gộp quá rộng:
Khác biệt theo version / endpoint / thời gian:

Tác động:
Occurrences và đơn vị đếm:
Request/giao dịch/người dùng bị ảnh hưởng:
Retry / fallback / kết quả cuối:
Trace, logs và metrics hỗ trợ:

Giả thuyết nguyên nhân:
Thay đổi khắc phục:
Version đã triển khai:
Cách xác minh và thời gian quan sát:
Giới hạn dữ liệu còn lại:
```

Mẫu giúp chuyển từ “có nhiều lỗi” sang một vấn đề có phạm vi, ownership và tiêu chí xác nhận rõ ràng.

## 23. Câu hỏi tự kiểm tra

1. Vì sao một issue chưa phải bằng chứng mọi occurrence có cùng nguyên nhân gốc?
2. Stack trace và distributed trace trả lời hai câu hỏi khác nhau nào?
3. Những thông tin nào mất đi khi chỉ ghi `exception.getMessage()`?
4. Vì sao order ID hoặc trace ID không phù hợp làm fingerprint cho lỗi lặp lại?
5. Làm sao nhận ra một issue đang gộp quá rộng?
6. Nếu số issue tăng mà tỷ lệ request lỗi không đổi, bạn sẽ kiểm tra dữ liệu ở đâu trước?
7. Một request retry ba lần ảnh hưởng cách đọc occurrence count thế nào?
8. Vì sao dependency span lỗi có thể đi cùng response thành công?
9. Khi một lỗi tồn tại qua nhiều version, thêm version vào fingerprint có thể gây hệ quả gì?
10. Không có occurrence mới trong một giờ có đủ xác nhận sửa lỗi không?
11. Vì sao message hoặc stack đổi sau deploy có thể làm việc xác minh khó hơn?
12. Bạn sẽ ưu tiên một lỗi ít occurrence nhưng chặn thanh toán so với một lỗi được fallback an toàn như thế nào?

Hãy dùng nhóm lỗi như điểm bắt đầu của điều tra: kiểm tra dữ liệu và tính đồng nhất của nhóm, nối về logs cùng APM, đo tác động ở đúng đơn vị và xác minh kết quả sau thay đổi. Một nhóm hữu ích giúp giảm công việc lặp mà vẫn giữ được khác biệt cần thiết để tìm nguyên nhân.

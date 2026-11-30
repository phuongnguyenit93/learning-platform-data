# Kiểm soát biến cục bộ, dữ liệu nhạy cảm và quyền gỡ lỗi

Khi điều tra một lỗi khó tái hiện, biết giá trị biến tại thời điểm chạy có thể giúp xác định điều kiện gây lỗi. Nhưng biến cục bộ và tham số hàm cũng có thể chứa thông tin mà ứng dụng chưa từng chủ ý đưa vào logs: credentials, hồ sơ khách hàng, request body hoặc các đối tượng lớn.

Bài học thuộc chương **Gỡ lỗi ứng dụng** của module Datadog. Mục tiêu là thu đủ dữ liệu để trả lời câu hỏi điều tra, kiểm soát dữ liệu trước khi gửi, giới hạn quyền thao tác và xác nhận phiên gỡ lỗi đã kết thúc đúng.

Các ví dụ dùng dữ liệu lab tổng hợp. Những phương án phân vai và ngân sách trong bài là mẫu thiết kế vận hành; quyền và hành vi sản phẩm cần được đối chiếu với phiên bản SDK, Datadog site và cấu hình thực tế.

## 1. Phân biệt ba khả năng liên quan tới trạng thái ứng dụng

Tài liệu Datadog hiện phân biệt:

| Khả năng | Dữ liệu/mục đích | Vòng đời cần chú ý |
| --- | --- | --- |
| Live Debugger | Logpoints, logs và variable snapshots để điều tra | Debug Session/logpoints có cơ chế hết hạn |
| Dynamic Instrumentation | Bổ sung spans, span tags và metrics | Instrumentation tiếp tục tới khi được tắt |
| Exception Replay | Context và local variables khi có exception APM phù hợp | Enablement và snapshots theo cơ chế riêng |

Live Debugger và Dynamic Instrumentation dùng công nghệ instrumentation chung nhưng có mục đích và vòng đời khác nhau. [Nguồn: Live Debugger vs. Dynamic Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/#live-debugger-vs-dynamic-instrumentation).

Exception Replay chỉ áp dụng với APM-based exceptions trong phạm vi hỗ trợ; không phải cơ chế tự động lấy local variables từ mọi log lỗi hoặc RUM error. [Nguồn: Exception Replay](https://docs.datadoghq.com/error_tracking/backend/exception_replay/).

Khi kiểm kê khả năng thu trạng thái, kiểm tra cả những tính năng đã được bật sẵn theo phiên bản/cấu hình. Không suy rằng chưa tạo logpoint thủ công thì ứng dụng chắc chắn chưa có đường thu variable snapshots.

## 2. Bắt đầu từ câu hỏi, không bắt đầu bằng capture toàn bộ

Một câu hỏi điều tra cụ thể:

> Vì sao kiểm tra tồn kho trả kết quả không đủ dù số lượng hiển thị có vẻ còn?

Dữ liệu có thể cần:

| Giá trị | Có giúp trả lời trực tiếp không? |
| --- | --- |
| requestedCount | Có |
| inventoryCount | Có |
| allowed/reservationResult | Có |
| Feature flag liên quan | Có, nếu kiểm tra nhánh code |
| Toàn bộ CustomerProfile | Thường chưa cần |
| Access token của request | Không phục vụ câu hỏi này |
| Toàn bộ request body | Chưa có lý do thu toàn bộ |

Live Debugger cho phép thu log message, toàn execution context hoặc các variables cụ thể, cùng điều kiện capture. Chọn dữ liệu cụ thể giúp thiết kế phép điều tra rõ hơn. [Nguồn: Live Debugger logpoints](https://docs.datadoghq.com/tracing/live_debugger/#creating-logpoints).

Một thiết kế tốt có thể chỉ cần hai số đếm và một boolean. Không cần bắt đầu bằng mọi tham số hàm rồi chờ hệ thống che phần nhạy cảm.

Nếu bằng chứng đầu tiên chưa đủ, bổ sung từng trường có lý do. Mỗi lần mở rộng capture cần cập nhật câu hỏi mà trường mới giúp trả lời.

## 3. Xác định ranh giới dữ liệu nhạy cảm

“Dữ liệu nhạy cảm” không chỉ là password.

| Nhóm | Ví dụ cần đánh giá |
| --- | --- |
| Secrets | Access token, API key, cookie phiên, private key |
| Dữ liệu cá nhân | Email, số điện thoại, địa chỉ, định danh khách hàng |
| Dữ liệu nghiệp vụ | Giá riêng, hạn mức, điều kiện hợp đồng |
| Dữ liệu giao dịch | Nội dung đơn hàng, thông tin thanh toán |
| Nội dung tự do | Request body, message, tài liệu hoặc nội dung người dùng |
| Context có khả năng liên kết | Mã người dùng hoặc tham chiếu có thể nối về một người |

Một số nguyên tắc:

- Dữ liệu dạng số vẫn có thể nhạy cảm.
- Hash hoặc mã thay thế chưa tự làm dữ liệu trở thành vô danh.
- Đối tượng ít fields vẫn có thể chứa secret.
- Chuỗi ngắn hoặc bị cắt bớt vẫn có thể lộ phần thông tin quan trọng.
- Một sample duy nhất vẫn cần được kiểm soát.

Vì vậy, giới hạn depth/size, rate limit và redaction giải quyết những vấn đề khác nhau. Không dùng việc snapshot nhỏ làm bằng chứng rằng dữ liệu trong đó phù hợp để thu.

## 4. Vẽ đường đi và đặt kiểm soát đúng vị trí

```text
Biến/argument trong process ứng dụng
       |
       v
Chọn điểm capture + trường + điều kiện
       |
       v
Redaction theo identifier/type trong hạ tầng
       |
       v
Gửi qua đường collection
       |
       v
Xử lý bổ sung trong Datadog, nếu cấu hình
       |
       v
Snapshot/log, index và các giao diện đọc
       |
       v
Export / chia sẻ / tích hợp tiếp theo
```

Datadog phân biệt identifier/type redaction trước upload với Sensitive Data Scanner xử lý sau khi dữ liệu tới Datadog. Scanner phía dịch vụ không thay thế yêu cầu ngăn một giá trị rời hạ tầng từ đầu. [Nguồn: Live Debugger Sensitive Data Scrubbing](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/).

Một policy như “không gửi credentials khỏi process/hạ tầng” cần kiểm soát ở phần capture và trước upload. Chỉ che ở giao diện hoặc scanner sau upload không chứng minh yêu cầu đó đã đạt.

Ngược lại, kiểm soát trước upload cũng không thay thế quyền đọc, retention và việc quản lý các bản export của dữ liệu còn lại.

## 5. Hiểu Strict Mode và Targeted Mode

Tài liệu Live Debugger hiện có hai redaction modes:

| Mode | Hành vi được mô tả |
| --- | --- |
| Strict Mode | Che các giá trị ngoài numbers và booleans |
| Targeted Mode | Che các mẫu nhạy cảm đã biết và có high-entropy secrets scanning |

Các modes không thể tắt hoàn toàn; có thể chuyển giữa chúng với quyền phù hợp. Trạng thái theo service/environment cần được đọc từ cấu hình thực tế. [Nguồn: Mode-based redaction](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/#mode-based-redaction).

Không coi Strict Mode là bằng chứng mọi dữ liệu còn lại đều phù hợp: một định danh cá nhân hoặc giá trị kinh doanh có thể là number.

Cũng không coi Targeted Mode là bộ nhận diện hoàn hảo cho mọi schema riêng của ứng dụng. Một mã nội bộ hoặc nội dung tự do có thể không giống các mẫu đã biết.

Trước khi chọn mode cho một phép điều tra, ghi:

```text
Service / environment:
Mode hiện tại:
Câu hỏi cần trả lời:
Các giá trị thực sự cần nhìn:
Các nhóm dữ liệu phải bị che:
Bằng chứng kiểm thử trên schema ứng dụng:
```

Không giảm mức redaction chỉ để “xem đầy đủ hơn” khi hai số đếm đã đủ giải thích lỗi.

## 6. Redaction theo identifier và type

Datadog có redaction mặc định cho những identifiers nhạy cảm và cho phép bổ sung identifiers/types của ứng dụng. Các cấu hình này được đặt trong môi trường **ứng dụng**, không phải chỉ đặt trên datadog-agent. [Nguồn: custom redaction configuration](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/#custom-identifier-redaction).

Ví dụ cấu hình dự kiến cho một service lab:

```yaml
DD_DYNAMIC_INSTRUMENTATION_REDACTED_IDENTIFIERS: "customerEmail,merchantReference,labSensitiveNote"
DD_DYNAMIC_INSTRUMENTATION_REDACTED_TYPES: "com.example.auth.Credentials,com.example.customer.CustomerProfile"
```

Đây là ví dụ các giá trị cấu hình, không phải manifest triển khai hoàn chỉnh. Ghép với những custom rules đã có thay vì ghi đè làm mất chính sách của tổ chức.

Identifier rules cần được thử ở các vị trí ứng dụng thực sự dùng: method arguments, local variables, fields và map/dictionary keys. Type rules phù hợp khi một lớp đại diện cho một nhóm thông tin cần bảo vệ.

Không đổi tên một trường để né rule có sẵn. Nếu dữ liệu bị che làm việc điều tra khó hơn, trước hết chọn thông tin dẫn xuất ít nhạy cảm hoặc thiết kế một phép thử bằng dữ liệu tổng hợp.

Các tùy chọn loại trừ identifier khỏi redaction mặc định là một thay đổi làm mở rộng dữ liệu có thể thu. Không cần dùng chúng trong bài lab này.

## 7. Chọn biến tại đúng điểm thực thi

Xét đoạn logic minh họa, với Credentials và CustomerProfile là types của ứng dụng:

```java
boolean canReserve(
        int requestedCount,
        int inventoryCount,
        Credentials credentials,
        CustomerProfile customerProfile) {

    boolean allowed =
            requestedCount > 0
            && requestedCount <= inventoryCount;

    if (!allowed) {
        throw new IllegalStateException("Insufficient inventory");
    }

    return allowed;
}
```

Đề xuất thu:

```text
requestedCount
inventoryCount
allowed
```

Không cần capture `credentials` hoặc `customerProfile` để kiểm tra phép so sánh tồn kho.

Vị trí capture phải phù hợp: `allowed` chưa có giá trị trước câu lệnh khai báo. Nếu variable không xuất hiện, phân biệt chưa ở scope, không được compiler/runtime giữ, bị redacted, bị giới hạn capture hoặc không có sample.

Những trạng thái này không đồng nghĩa:

| Trạng thái | Ý nghĩa cần kiểm tra |
| --- | --- |
| null | Giá trị thực sự được quan sát là null |
| redacted | Giá trị bị cơ chế bảo vệ che |
| not captured/unavailable | Không có dữ liệu cho variable ở sample đó |
| truncated | Chỉ có một phần theo giới hạn thu/hiển thị |

Không điền giá trị đoán vào khoảng trống và dùng nó để kết luận nguyên nhân.

## 8. Giới hạn scope, volume và vòng đời của capture

Một bản thiết kế phiên lab có thể viết:

```yaml
purpose: "Kiểm tra điều kiện tồn kho trong dữ liệu lab"
target:
  service: orders-api
  env: lab
  version: lab-debug-007
location: "sau khi tính allowed trong canReserve"
capture:
  variables:
    - requestedCount
    - inventoryCount
    - allowed
condition: "chỉ trường hợp lab đã định trước"
owner: "người phụ trách phép thử"
end_condition: "đã có bằng chứng hoặc phiên kết thúc"
```

Đây là mẫu mô tả quyết định, không phải schema API của Datadog.

Điều kiện capture nên dựa vào dữ liệu phù hợp cho phép thử. Không đưa token hoặc toàn bộ dữ liệu người dùng vào message template để làm bộ lọc.

Live Debugger có Debug Sessions/logpoints tự hết hạn; Dynamic Instrumentation dùng cho spans/tags/metrics có vòng đời khác. [Nguồn: Debug Session lifecycle](https://docs.datadoghq.com/tracing/live_debugger/#creating-and-using-a-debug-session).

Bên cạnh cơ chế sản phẩm, đội cần biết ai sở hữu phiên, điều tra gì và khi nào dừng. Tên “temporary-debug” không tự tạo thời hạn hoặc dừng capture.

Giới hạn tần suất giảm volume và overhead nhưng không làm một trường nhạy cảm trở nên phù hợp để thu. Tương tự, non-breaking logpoint không đồng nghĩa không tốn CPU hoặc bộ nhớ; đo tác động khi chọn điểm chạy rất thường xuyên.

## 9. Phân quyền theo hành động thực sự

Các quyền Live Debugger hiện được tài liệu mô tả:

| Quyền | Vai trò |
| --- | --- |
| `live_debugger_read` | Xem logpoints, sessions và cấu hình |
| `live_debugger_write` | Tạo/chỉnh Debug Sessions và logpoints |
| `live_debugger_redaction_write` | Thay đổi redaction settings/mode |

Dynamic Instrumentation còn có nhóm quyền riêng như đọc/ghi cấu hình và quyền capture variables trong danh mục RBAC. Không suy quyền của một sản phẩm tự bao phủ toàn bộ hành động ở sản phẩm khác. [Nguồn: Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/), [Live Debugger permissions](https://docs.datadoghq.com/tracing/live_debugger/#permissions).

Một mô hình phân vai do đội tự thiết kế có thể là:

| Vai trò nghiệp vụ | Khả năng cần | Khả năng không mặc định giao kèm |
| --- | --- | --- |
| Người xem kết quả | Đọc dữ liệu trong phạm vi được phép | Tạo phiên hoặc đổi redaction |
| Người điều tra | Tạo phiên theo phạm vi công việc | Quản trị mọi dữ liệu/log indexes |
| Người quản lý policy | Đổi redaction và quản lý quyền | Không cần xem mọi dữ liệu ngoài nhiệm vụ |
| Người quản lý log data | Index/retention/access theo trách nhiệm | Không tự cần quyền tạo mọi logpoint |

Đây là mô hình tổ chức, không phải tên các role có sẵn bắt buộc trong Datadog.

Không cấp toàn bộ Admin chỉ để giải quyết một nút bị vô hiệu trong UI. Xác định hành động cần làm và quyền tương ứng, rồi kiểm tra bằng tài khoản đúng vai trò.

## 10. Quyền cấu hình khác quyền đọc dữ liệu đã thu

Variable snapshots có thể xuất hiện trong Debug Session và dưới dạng logs được index. Exception Replay snapshots cũng được gửi như logs có liên kết về APM span, với source `dd_debugger`. [Nguồn: Exception Replay snapshot logs](https://docs.datadoghq.com/error_tracking/backend/exception_replay/#create-a-logs-index-for-exception-replay-snapshots).

Vì thế, cần xét ít nhất hai phạm vi:

1. Ai có thể quyết định thu thêm dữ liệu từ ứng dụng?
2. Ai có thể đọc, truy vấn hoặc xuất dữ liệu đã thu?

Log RBAC có thể dùng Restriction Queries để giới hạn dữ liệu đọc theo các điều kiện phù hợp. Các roles và quyền log assets được quản lý riêng. [Nguồn: How to Set Up RBAC for Logs](https://docs.datadoghq.com/logs/guide/logs-rbac/).

Một bộ lọc đang chọn `service:orders-api env:lab` trong giao diện là cách tìm dữ liệu, không tự là ranh giới cấp quyền. Người dùng có thể đổi query nếu quyền của họ cho phép đọc rộng hơn.

Cần kiểm tra cả những bề mặt dữ liệu thực sự sử dụng: Debug Session, Logs Explorer, issue details, API, IDE integration hoặc export. Không tự giả định một giới hạn Logs đã được áp nguyên vẹn cho mọi sản phẩm khác.

Khi một người thuộc nhiều roles, đánh giá quyền hiệu lực của tài khoản đó. Thử nghiệm bằng tài khoản Admin không chứng minh tài khoản điều tra thông thường đã bị giới hạn đúng.

## 11. Sensitive Data Scanner là lớp bổ sung

Sensitive Data Scanner hỗ trợ phát hiện, phân loại và các hành động xử lý dữ liệu nhạy cảm theo nguồn được hỗ trợ. [Nguồn: Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

Với debugger logs, cấu hình cần khớp đúng nguồn dữ liệu. Nhưng điểm đặt xử lý vẫn quan trọng: scanner phía Datadog chạy sau upload, nên không dùng nó thay kiểm soát trước egress khi policy yêu cầu.

Một cách đánh giá:

| Yêu cầu | Lớp cần xác nhận |
| --- | --- |
| Không capture object chứa credentials | Thiết kế capture và type rules |
| Không upload giá trị của một identifier nhạy cảm | SDK-side identifier/type redaction |
| Phát hiện mẫu giá trị ngoài schema đã biết | Redaction modes/scanner theo khả năng hỗ trợ |
| Người không có nhiệm vụ không đọc snapshot | RBAC và data access |
| Không giữ dữ liệu quá thời gian cần | Retention và quản lý bản sao |
| Biết ai thay policy | Audit và change evidence |

Không coi “trên UI thấy redacted” là bằng chứng duy nhất rằng giá trị gốc chưa rời hạ tầng. Hãy đối chiếu cơ chế áp dụng và kiểm thử bằng dữ liệu lab.

## 12. Kiểm thử redaction bằng dữ liệu tổng hợp

Chuẩn bị các giá trị giả dễ nhận diện:

| Trường lab | Giá trị minh họa | Mục tiêu kiểm tra |
| --- | --- | --- |
| requestedCount | 4 | Giá trị cần cho điều tra |
| inventoryCount | 3 | Giá trị cần cho điều tra |
| allowed | false | Kết quả cần biết |
| labSensitiveNote | LAB_MARKER_007_NOT_FOR_UPLOAD | Custom identifier rule |
| customerEmail | LAB_EMAIL_MARKER_007 | Schema riêng phải bị che |
| Credentials object | Dữ liệu giả trong type lab | Type-based redaction |

Các marker là chuỗi tổng hợp, không phải credentials hoặc dữ liệu khách hàng thật.

Kiểm tra theo nhiều đường chứa dữ liệu có trong ứng dụng:

- Argument trực tiếp.
- Local variable ở đúng scope.
- Field của object.
- Map/dictionary key nếu ứng dụng dùng dạng đó.
- Exception context hoặc một logpoint khác thuộc phép thử.

Phần cần giữ phải còn đọc được để giải thích `4 > 3`. Phần cần che phải không xuất hiện dưới dạng giá trị gốc trong dữ liệu quan sát được.

Tuy nhiên, việc không tìm thấy marker trong một event chưa đủ chứng minh redaction pass nếu event không được capture. Luôn có positive control: cùng phép thử phải thu được các số đếm/boolean dự kiến và định danh run phù hợp.

Không thử bằng cách đưa secret thật vào một request để xem hệ thống có che hay không.

## 13. Retention, kết thúc phiên và các bản sao

Debug Session hết hạn dừng hoạt động thu theo vòng đời phiên; dữ liệu đã capture vẫn chịu thời hạn lưu của logs index. Đây là hai vòng đời riêng. [Nguồn: Live Debugger sessions và logs retention](https://docs.datadoghq.com/tracing/live_debugger/#creating-and-using-a-debug-session).

Khi kết thúc điều tra, xác nhận:

- Phiên/logpoints cần dừng đã inactive.
- Không có instrumentation dài hạn ngoài mục tiêu.
- Exception Replay enablement vẫn đúng chính sách đã chọn.
- Dữ liệu đã thu nằm trong index/retention dự kiến.
- Các bản export, ảnh chụp hoặc ticket chứa dữ liệu được quản lý theo phạm vi phù hợp.

Tắt capture không xóa dữ liệu cũ. Thu hồi quyền tạo logpoint cũng không tự xóa dữ liệu mà người đó đã xuất trước đó.

Nếu có event tới muộn, đối chiếu thời điểm capture với thời điểm ingest trước khi kết luận phiên vẫn đang thu mới. Cần phân biệt buffer/độ trễ với cấu hình chưa dừng hiệu lực.

Đối với bằng chứng điều tra, ưu tiên ghi những thông tin cần tái hiện quyết định và IDs phù hợp. Không sao chép toàn bộ snapshot vào nhiều nơi chỉ để chứng minh đã xem.

## 14. Audit thay đổi và xử lý dữ liệu ngoài dự kiến

Datadog Audit Trail có sự kiện cho thay đổi Live Debugger redaction settings. Ví dụ query theo tài liệu:

```text
@evt.name:"Live Debugger" @action:(created OR modified OR deleted) @asset.type:redaction_settings
```

Dùng query cùng time range và các dữ liệu audit phù hợp để xác minh ai thay đổi gì; độ phủ phụ thuộc Audit Trail và các sự kiện được hỗ trợ. [Nguồn: Audit Trail Events](https://docs.datadoghq.com/account_management/audit_trail/events/#live-debugger).

Một bản ghi vận hành hữu ích gồm actor, service/env, session hoặc instrumentation ID, mục đích, thời gian bắt đầu/kết thúc, rule đã thay và kết quả thử.

Nếu phát hiện marker hoặc dữ liệu ngoài dự kiến bị capture:

1. Dừng đường thu liên quan trong phạm vi chịu trách nhiệm.
2. Xác định source, index, time range và đường chia sẻ đã có.
3. Hạn chế tiếp tục xuất hoặc sao chép dữ liệu đó.
4. Phối hợp người quản lý dữ liệu/quyền để xử lý phần đã lưu theo quy trình tổ chức.
5. Sửa lựa chọn biến/rule rồi kiểm thử lại bằng dữ liệu tổng hợp.

Không chỉ thêm một rule mới rồi coi dữ liệu cũ đã được xử lý. Kiểm soát tương lai và xử lý dữ liệu đã thu là hai công việc khác nhau.

## 15. Bài thực hành: quyền và dữ liệu phải cùng được kiểm chứng

Thực hiện trên service lab thuộc quyền thay đổi, với dữ liệu tổng hợp như mục 12.

### Bước 1 — Ghi hiện trạng

Lưu SDK/Agent version, tính năng đang bật, redaction mode, custom rules và đường dữ liệu. Ghi các role dùng để thử: người xem, người tạo phiên và người quản lý redaction.

Không dùng dữ liệu thật để bù cho việc chưa chuẩn bị môi trường thử.

### Bước 2 — Thiết kế capture tối thiểu

Đặt câu hỏi tồn kho, chọn điểm sau khi tính `allowed` và chỉ thu ba biến cần thiết. Ghi điều kiện, owner và thời điểm kết thúc.

Nếu cần kiểm thử type/identifier rules, dùng một lần thử có dữ liệu lab đã biết và positive control rõ ràng.

### Bước 3 — Xác nhận các giá trị cần và không cần

Kiểm tra sample mới có đúng hai số đếm và boolean. Với những marker phải bị che, ghi kết quả và cơ chế kỳ vọng.

Phân biệt “không được thu”, “bị che” và “không có sample”; không đánh dấu tất cả là redaction pass.

### Bước 4 — Kiểm tra bằng từng vai trò

| Hành động | Người xem | Người tạo phiên | Người quản lý redaction |
| --- | --- | --- | --- |
| Đọc kết quả lab thuộc phạm vi | Theo quyền đã thiết kế | Theo quyền đã thiết kế | Theo quyền đã thiết kế |
| Tạo/chỉnh logpoint | Không mặc định | Theo nhiệm vụ | Không tự suy |
| Đổi redaction mode | Không mặc định | Không mặc định | Theo nhiệm vụ |
| Đọc dữ liệu ngoài phạm vi | Không | Không | Không tự có vì quản lý policy |

Đây là kỳ vọng của mô hình lab. Kiểm tra hành vi thực tế và quyền hiệu lực, không chỉ tên role.

Nếu tổ chức cần các tổ hợp khác, cập nhật bảng kỳ vọng trước khi kết luận pass/fail.

### Bước 5 — Xác nhận kết thúc

Dừng session, phát thêm một trường hợp lab sau khi cấu hình đã có hiệu lực và kiểm tra không còn capture mới ngoài dự kiến. Đọc lại dữ liệu cũ để xác nhận hiểu đúng retention, không đòi dữ liệu tự biến mất vì session tắt.

### Bước 6 — Lưu kết quả ngắn gọn

```text
Mục đích:
Service/env/version:
Session hoặc instrumentation:
Biến được chọn:
Dữ liệu phải bị che:
Redaction mode và rules:
Roles đã thử:
Bằng chứng positive control:
Kết quả từng kiểm soát:
Thời điểm dừng:
Retention/bản sao đã xác định:
Điểm còn chưa xác minh:
```

## 16. Các lỗi thường gặp và tự đánh giá

| Sai lầm | Điều cần sửa |
| --- | --- |
| Capture toàn object để khỏi thiếu dữ liệu | Bắt đầu từ câu hỏi và tập biến nhỏ |
| Strict Mode nghĩa là mọi giá trị còn lại đều an toàn | Đánh giá cả số, boolean và metadata theo ngữ cảnh |
| Có scanner phía dịch vụ nên không cần redaction trước upload | Phân biệt điểm xử lý trong đường dữ liệu |
| Dùng UI filter làm phạm vi quyền | Kiểm tra RBAC/data access thực tế |
| Một tài khoản Admin xem đúng là đã kiểm thử quyền | Thử tài khoản theo vai trò mục tiêu |
| Session hết hạn nghĩa là dữ liệu đã xóa | Kiểm tra retention và các bản sao |
| Không có marker nghĩa là rule pass | Xác nhận event được capture bằng positive control |
| Variable thiếu nghĩa là null | Kiểm tra scope, capture limits và redaction |
| Tắt Live Debugger là tắt mọi snapshot | Kiểm kê Exception Replay và các cơ chế khác |
| Đổi rule mới xử lý được dữ liệu cũ | Tách sửa tương lai với xử lý dữ liệu đã thu |

Hãy tự trả lời: với một lỗi cụ thể, bạn cần giá trị nào, tại code location nào, dữ liệu nào phải không được gửi, ai được phép thu/xem và bằng chứng nào xác nhận đã dừng?

Bạn đã đạt mục tiêu khi thiết kế được một phiên gỡ lỗi đủ dữ liệu để kết luận, đồng thời kiểm chứng được redaction, quyền truy cập và vòng đời dữ liệu. Những kiểm soát này giúp dùng trạng thái thực thi để điều tra mà không biến việc gỡ lỗi thành một đường thu dữ liệu rộng ngoài mục đích.
# Tìm kiếm văn bản, thuộc tính, tags và cú pháp boolean

Khi điều tra sự cố, một truy vấn rộng giúp tìm manh mối, còn một truy vấn có thuộc tính và tag rõ ràng giúp kiểm chứng giả thuyết. Tìm chữ “timeout” trong message khác với tìm mã lỗi chính xác trong error.code; lọc env:prod khác với tìm chữ prod xuất hiện đâu đó trong nội dung.

Bài này hướng dẫn chọn phạm vi tìm văn bản, truy vấn thuộc tính và tags, kết hợp AND/OR/loại trừ, rồi kiểm tra kết quả bằng một tập log nhỏ. Các tên và dữ liệu là ví dụ lab, không phải metric hay log có sẵn trong mọi tài khoản.

## 1. Một lần tìm kiếm gồm cả thời gian và biểu thức

Kết quả Log Explorer phụ thuộc nhiều yếu tố:

```text
Organization và quyền truy cập
  + tập log/index đang xem
  + khoảng thời gian
  + biểu thức tìm kiếm
  = phạm vi kết quả
```

Một biểu thức đúng vẫn có thể trả về rỗng nếu timestamp chính thức nằm ngoài khoảng xem hoặc log không có trong tập dữ liệu đang được truy vấn.

Trước khi viết một bộ lọc dài:

1. Chọn đúng organization và nguồn dữ liệu.
2. Chọn khoảng thời gian bao phủ sự cố.
3. Bắt đầu bằng service hoặc một ID đã biết.
4. Mở một log mẫu để xem field và tag thực tế.
5. Thêm điều kiện từng bước.

Log Explorer kết hợp time range với search query; thời gian được chọn ở giao diện không tự nằm trong mọi đoạn query bạn sao chép. [Search Logs](https://docs.datadoghq.com/logs/explorer/search/).

Khi chia sẻ kết quả điều tra, giữ cả biểu thức và khoảng thời gian tuyệt đối kèm múi giờ.

## 2. Bốn cách tìm thường dùng

| Cách tìm | Ví dụ | Phạm vi |
|---|---|---|
| Free text | `timeout` | Các trường văn bản mặc định như message |
| Full-text | `*:timeout` | Tìm trong các thuộc tính log, gồm message |
| Attribute search | `@error.code:PAYMENT_TIMEOUT` | Một thuộc tính cụ thể |
| Tags hoặc reserved attributes | `env:prod service:checkout-api status:error` | Ngữ cảnh đã được gán tương ứng |

Free text không phải quét mọi thuộc tính. Tài liệu Datadog nêu nó tìm trong message và một số trường văn bản như title, error.message, error.stack; full-text dùng tiền tố `*:` để mở phạm vi qua các thuộc tính. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Một số điểm cần nhớ:

- Có chữ ERROR trong message chưa chắc official status là error.
- Có chuỗi prod trong message chưa chắc log có tag env:prod.
- Có một JSON key tùy chỉnh tên service_name chưa chắc official service đã được remap.
- Full-text giúp khám phá field chưa biết; attribute search giúp chọn đúng ý nghĩa sau khi biết schema.

## 3. Tập log mẫu để tự kiểm tra

Giả sử sáu log sau đều nằm trong time range đang chọn. Env là tag, service/status là các trường chính thức, error.code và http.status_code là thuộc tính đã parse.

| ID | env | service | status | message | error.code | http.status_code |
|---|---|---|---|---|---|---:|
| L1 | prod | checkout-api | error | Payment timeout | PAYMENT_TIMEOUT | 504 |
| L2 | prod | checkout-api | warning | Retry scheduled | UPSTREAM_RETRY | 503 |
| L3 | prod | payment-api | error | Provider timeout | PROVIDER_TIMEOUT | 504 |
| L4 | staging | checkout-api | error | Payment timeout | PAYMENT_TIMEOUT | 504 |
| L5 | prod | checkout-api | info | Checkout accepted | không có | 202 |
| L6 | prod | checkout-api | error | Provider rejected | PAYMENT_DECLINED | không có |

Không có field văn bản bổ sung chứa các mã lỗi trong mô hình này. Nhờ vậy, có thể phân biệt rõ tìm message với tìm error.code.

Các ID L1–L6 chỉ để giải thích kết quả, không phải một cú pháp đặc biệt của Datadog. Khi làm lab, dùng record_id hoặc một thuộc tính tương ứng để đối chiếu.

## 4. Free text để tìm manh mối trong nội dung

Truy vấn:

```text
timeout
```

Với bảng mẫu, kết quả là L1, L3 và L4.

Thêm ngữ cảnh:

```text
service:checkout-api env:prod timeout
```

Kết quả còn L1. Service chọn ứng dụng, env chọn môi trường và timeout chọn nội dung.

Hai từ đặt cạnh nhau mặc định kết hợp theo AND:

```text
Payment timeout
```

Ý định là chọn log chứa cả các từ đó trong phạm vi tìm văn bản, không phải một phép OR.

Free text hoạt động theo token và quy tắc tách từ; nó không phải tìm chuỗi byte bất kỳ trong toàn payload. Dấu câu và cách chia từ có thể ảnh hưởng kết quả. Nếu cần xác định chính xác một mã có dấu phân cách hoặc một ID, parse nó thành thuộc tính rồi tìm theo thuộc tính thường rõ ràng hơn.

Đừng kết luận một lỗi không tồn tại chỉ vì từ khóa bạn đoán không có. Message có thể dùng “deadline exceeded” thay cho “timeout”, hoặc lỗi nằm trong error.code chứ không có cùng chữ trong message.

## 5. Full-text khi chưa biết dữ liệu nằm ở field nào

Ví dụ:

```text
*:PAYMENT_TIMEOUT
```

Trong tập mẫu, full-text tìm được L1 và L4 vì mã nằm ở error.code. Free text PAYMENT_TIMEOUT không nhất thiết tìm được hai log này khi mã chỉ có ở thuộc tính đó.

Thu hẹp:

```text
env:prod service:checkout-api *:PAYMENT_TIMEOUT
```

Kết quả là L1.

Full-text hữu ích khi bắt đầu từ một mã hoặc đoạn nội dung nhưng chưa biết schema. Sau khi mở log và xác định error.code, chuyển sang:

```text
env:prod service:checkout-api @error.code:PAYMENT_TIMEOUT
```

Biểu thức này thể hiện rõ mã lỗi phải nằm ở field error.code, không chỉ xuất hiện trong một thuộc tính không liên quan.

Một full-text sequence có thể viết với dấu ngoặc kép thẳng, ví dụ:

```text
*:"Payment timeout"
```

Quy tắc tìm văn bản vẫn liên quan tokenization. Không xem dấu ngoặc kép là bằng chứng đang so sánh raw bytes bao gồm mọi dấu câu.

Full-text `*:` không được hỗ trợ ở mọi nơi dùng filter log. Tài liệu hiện hành giới hạn nó trong các ngữ cảnh Log Management phù hợp và không cho dùng nguyên cú pháp đó ở một số filter cấu hình hoặc Live Tail. Khi chuyển query sang pipeline/index, kiểm tra lại khả năng hỗ trợ thay vì dán nguyên.

## 6. Attribute search: chọn field cụ thể

Thuộc tính tùy chỉnh dùng tiền tố @:

```text
@error.code:PAYMENT_TIMEOUT
```

Field lồng nhau dùng đường dẫn:

```text
@http.status_code:504
```

Ví dụ log JSON:

```json
{
  "message": "Payment timeout",
  "error": {
    "code": "PAYMENT_TIMEOUT"
  },
  "http": {
    "status_code": 504
  },
  "request_id": "req-001",
  "operation": "submit"
}
```

Những field này cần được parse trước khi trở thành thuộc tính có thể tìm theo schema. Một message chứa nguyên chuỗi giống JSON nhưng chưa được parse không tương đương với việc đã có @error.code.

Attribute searches có phân biệt chữ hoa/chữ thường theo tài liệu. Nếu nguồn có cả PAYMENT_TIMEOUT và payment_timeout, kiểm tra giá trị thực tế hoặc chuẩn hóa tại pipeline; không giả định hai giá trị tự giống nhau.

Tên field cũng cần chính xác. `@error.code`, `@error_code` và `@exception.code` là các đường dẫn khác nhau, trừ khi đã có cơ chế chuẩn hóa/alias phù hợp.

## 7. Reserved attributes và tags không cần @ theo cùng cách

Các trường reserved thường gặp:

```text
service:checkout-api
source:checkout
status:error
host:worker-01
trace_id:<ID_thực_tế>
```

Tags dạng key:value cũng dùng trực tiếp:

```text
env:prod
team:commerce
region:ap-southeast-1
version:1.4.0
```

Không thêm @ vào mọi khóa theo thói quen. `env:prod` là bộ lọc tag env; `@deployment_env:prod` là thuộc tính tùy chỉnh deployment_env. Cần nhìn cấu trúc event để biết thông tin đang ở dạng nào.

Nếu một nhãn không theo dạng key:value, có cú pháp tìm tag tương ứng như `tags:<giá_trị_tag>`. Tuy nhiên, khi thiết kế mới, dùng quy ước tag có khóa và giá trị giúp bộ lọc dễ hiểu hơn. [Using Tags](https://docs.datadoghq.com/getting_started/tagging/using_tags/).

Một log có thể nhận tag từ workload, Agent, host hoặc integration. Việc tìm đúng một tag không chứng minh mọi log của service đều có tag đó. Khi kết quả thiếu, đối chiếu vài event cụ thể.

## 8. AND: điều kiện phải cùng đúng trên một event

Hai biểu thức sau có cùng ý định:

```text
env:prod service:checkout-api status:error
```

```text
env:prod AND service:checkout-api AND status:error
```

Theo bảng mẫu, kết quả là L1 và L6.

Điều kiện được áp dụng trên từng log. Việc có một log của checkout ở prod và một log khác ở staging không làm một event thỏa cả hai môi trường.

Ví dụ:

```text
env:prod AND env:staging
```

không diễn đạt “prod hoặc staging”. Với các event chỉ có một env như bộ mẫu, truy vấn không có kết quả.

Nếu một event thật có hai env do tag xung đột, nó có thể gây kết quả bất ngờ. Điều đó không làm AND biến thành OR; cần sửa hoặc hiểu tập tag của event.

## 9. OR và dấu ngoặc để giữ đúng phạm vi

Chọn lỗi ở một trong hai service:

```text
env:prod AND (service:checkout-api OR service:payment-api) AND status:error
```

Kết quả theo bảng là L1, L3 và L6.

Chọn hai môi trường cho cùng checkout:

```text
service:checkout-api AND env:(prod OR staging)
```

Kết quả gồm L1, L2, L4, L5 và L6.

Có thể viết tường minh:

```text
service:checkout-api AND (env:prod OR env:staging)
```

Khi OR nằm trong một điều kiện dài, dùng dấu ngoặc để phạm vi rõ ràng. So sánh hai ý định:

```text
env:prod AND (service:checkout-api OR service:payment-api)
```

```text
(env:prod AND service:checkout-api) OR (env:staging AND service:payment-api)
```

Truy vấn đầu lấy cả hai service trong production. Truy vấn sau chọn hai tổ hợp service/môi trường khác nhau.

Dùng toán tử viết hoa như AND và OR. Chữ thường xuất hiện trong ô tìm có thể bị diễn giải như từ khóa nội dung thay vì toán tử theo ngữ pháp đang dùng.

## 10. Loại trừ bằng dấu trừ

Ví dụ giữ checkout production nhưng loại info:

```text
service:checkout-api env:prod -status:info
```

Kết quả là L1, L2 và L6.

Chọn lỗi nhưng bỏ một mã đã biết:

```text
service:checkout-api env:prod status:error -@error.code:PAYMENT_DECLINED
```

Kết quả còn L1.

Loại trừ không thay thế điều kiện dương để xác định phạm vi. Một truy vấn chỉ có:

```text
-status:info
```

có thể chọn rất nhiều loại log không liên quan tới sự cố. Bắt đầu bằng service/env hoặc nguồn có ý nghĩa rồi thêm loại trừ.

Cũng cần phân biệt “không có giá trị này” với “có field và mang giá trị khác”. Khi câu hỏi cần field tồn tại, hãy thêm điều kiện tồn tại một cách rõ ràng.

## 11. Tìm field tồn tại hoặc bị thiếu

Có thuộc tính error.code:

```text
@error.code:*
```

Không có thuộc tính error.code:

```text
-@error.code:*
```

Theo bộ mẫu, truy vấn thứ hai chọn L5.

Có HTTP code và không phải 504:

```text
@http.status_code:* -@http.status_code:504
```

Kết quả là L2 và L5.

Nếu chỉ loại 504 mà không yêu cầu field tồn tại, L6 có thể thuộc phần dữ liệu không mang giá trị bị loại. Việc thêm điều kiện tồn tại làm ý định rõ hơn và tránh coi log không có HTTP ngữ cảnh là một HTTP request thành công.

Field không tồn tại, field bị parse lỗi và field không áp dụng cho loại event đó là ba tình huống khác nhau. Mở log mẫu để phân biệt trước khi tạo monitor về chất lượng dữ liệu.

## 12. Giá trị có dấu cách hoặc ký tự đặc biệt

Với một thuộc tính có giá trị checkout:submit:

```text
@operation_key:"checkout:submit"
```

Hoặc escape dấu hai chấm:

```text
@operation_key:checkout\:submit
```

Với request ID có dấu phân cách, dùng ngoặc kép cho rõ:

```text
@request_id:"req-001"
```

Với route template:

```text
@http.route:"/orders/{id}"
```

Dùng dấu ngoặc kép thẳng `"`, không dùng dấu ngoặc kép kiểu trình soạn thảo văn bản. Dấu hai chấm phân cách key/value của query khác dấu hai chấm nằm trong chính giá trị.

Một số ký tự có ý nghĩa điều khiển cú pháp, chẳng hạn ngoặc, dấu so sánh hoặc ký tự wildcard. Escape chúng khi cần tìm giá trị thuộc tính có ký tự đó.

Đối với raw message, nhiều dấu câu đóng vai trò tách token và không được tìm như raw punctuation. Nếu một chuỗi ký hiệu quan trọng cho điều tra, trích nó thành field rồi tìm theo field thay vì thử nhiều biến thể escape không có cơ sở.

## 13. Wildcard dùng có phạm vi

Ví dụ chọn các service cùng họ:

```text
service:checkout*
```

Ví dụ mã lỗi theo tiền tố:

```text
env:prod service:checkout-api @error.code:PAYMENT_*
```

Theo bảng mẫu, truy vấn sau chọn L1 và L6.

Wildcard có thể mở rộng phạm vi khi xuất hiện service hoặc mã lỗi mới. Nếu muốn đúng hai giá trị xác định, dùng OR tường minh sẽ dễ kiểm soát hơn.

Ngoặc kép và wildcard có ý nghĩa khác nhau; đừng bọc một biểu thức wildcard bằng ngoặc kép rồi mặc định pattern vẫn hoạt động như trước. Khi cần kết hợp wildcard với ký tự đặc biệt, kiểm tra cách escape trên giá trị thật.

Free-text wildcard cũng tuân theo quy tắc tokenization, không phải regex trên toàn dòng. Chọn bộ lọc service/env trước khi tìm wildcard rộng giúp kết quả vừa dễ giải thích vừa giảm phạm vi khảo sát.

## 14. So sánh số và khoảng giá trị

Với http.status_code đã có kiểu số và cấu hình facet số phù hợp, có thể tìm nhóm 5xx:

```text
service:checkout-api env:prod @http.status_code:[500 TO 599]
```

Kết quả theo bộ mẫu là L1 và L2. L6 không có HTTP code nên không thuộc tập này dù status chính thức là error.

Với duration_ms có kiểu số và khả năng range filtering phù hợp:

```text
service:checkout-api env:prod @duration_ms:>100
```

Ngưỡng 100 ở đây dùng đơn vị của field theo hợp đồng, ví dụ mili giây. Không suy ra 100 là giây chỉ từ cách widget trình bày.

Tìm theo giá trị thuộc tính cơ bản không yêu cầu tạo facet cho mọi field. Tuy nhiên, range filtering và phân tích định lượng cần kiểm tra kiểu facet/measure phù hợp; một field chuỗi chứa “100” chưa tương đương field số. [Log Facets](https://docs.datadoghq.com/logs/explorer/facets/).

Không dùng `status:[500 TO 599]` để tìm HTTP 5xx: status là severity chính thức, còn HTTP code ở field nghiệp vụ tương ứng.

## 15. Boolean lọc từng event, không ghép nhiều event thành một

Giả sử request req-001 có hai log:

```text
Log A: operation=submit, result=failed
Log B: operation=retry, result=success
```

Một query yêu cầu cùng lúc result:failed và result:success trên từng event không có nghĩa “request từng thất bại rồi thành công”. Boolean search thông thường đang chọn log, không tự join chuỗi sự kiện theo request_id.

Bước đầu là tìm request_id:

```text
@request_id:"req-001"
```

Sau đó đọc thứ tự, timestamp và các field kết quả. Nếu cần tìm những request có hoặc không có một loại event khác, cần phương pháp phân tích/correlation riêng thay vì chỉ AND hai giá trị trên cùng một log.

Đây là ranh giới quan trọng khi chuyển từ tìm kiếm cơ bản sang điều tra luồng nghiệp vụ. Một truy vấn ra 0 event không chứng minh chưa từng có request thỏa một điều kiện ở nhiều bước khác nhau.

## 16. Quy trình điều tra từ rộng tới hẹp

Ví dụ đang điều tra timeout checkout trong production:

```text
service:checkout-api env:prod
```

Tìm manh mối nội dung:

```text
service:checkout-api env:prod timeout
```

Sau khi nhận ra schema, chuyển sang mã cụ thể:

```text
service:checkout-api env:prod @error.code:PAYMENT_TIMEOUT
```

Mở một event để lấy request ID, trace ID hoặc thuộc tính liên quan, rồi khảo sát ngữ cảnh:

```text
env:prod @request_id:"req-001"
```

Ở bước này, có thể cố ý bỏ filter status:error để thấy cả các log trước/sau lỗi. Nếu giữ bộ lọc lỗi quá lâu, bạn có thể bỏ qua log retry hoặc phục hồi cần thiết.

Với mỗi điều kiện mới, ghi ngắn nó đang chọn gì. Khi query bất ngờ rỗng, bỏ từng điều kiện vừa thêm để tìm chỗ phạm vi thay đổi, thay vì viết lại toàn bộ biểu thức.

## 17. Khi không tìm thấy log

| Triệu chứng | Kiểm tra |
|---|---|
| Tìm ID ở free text không ra | ID có thể chỉ nằm trong thuộc tính; thử đúng field hoặc full-text phù hợp |
| @field không có kết quả | Field có được parse, đúng đường dẫn và đúng case không |
| service đúng nhưng env làm mất hết | Tag env có tồn tại trên cùng event không |
| OR lấy quá nhiều log | Dấu ngoặc có áp dụng scope cho cả hai nhánh không |
| Loại trừ vẫn có log không liên quan | Thiếu điều kiện dương hoặc field không tồn tại |
| Wildcard trong ngoặc kép không như mong đợi | Pattern bị diễn giải khác, kiểm tra escape |
| Có log trong Live Tail nhưng lịch sử không thấy | Indexing, exclusion, retention, timestamp và tập index |
| Query dùng ở Log Explorer nhưng pipeline không nhận | Cú pháp có thể không được hỗ trợ trong ngữ cảnh cấu hình |
| Có error status nhưng không có mã HTTP | Event không phải HTTP hoặc parser thiếu field |
| Kết quả khác giữa hai người | Organization, quyền, time range, index và query hiệu lực |

Live Tail hiển thị log đang chảy qua, gồm cả indexed và non-indexed; ở lưu lượng lớn, giao diện có thể sample để dễ đọc. Không đếm các dòng Live Tail đang thấy như tổng chính xác của mọi log đã vào. [Live Tail](https://docs.datadoghq.com/logs/live_tail/).

Cú pháp metrics và logs cũng không thay thế nhau. Một biểu thức metric có `avg:...{...}` không phải query Log Explorer. [Getting Started with Search](https://docs.datadoghq.com/getting_started/search/).

## 18. Bài thực hành

Dùng sáu log mẫu hoặc tạo lô lab có record_id riêng và schema tương tự.

| Yêu cầu | Query gợi ý | Kết quả theo bảng |
|---|---|---|
| Lỗi checkout production | `env:prod service:checkout-api status:error` | L1, L6 |
| Checkout production không phải info | `env:prod service:checkout-api -status:info` | L1, L2, L6 |
| Timeout theo text trong production | `env:prod timeout` | L1, L3 |
| Mã lỗi payment theo tiền tố trong checkout prod | `env:prod service:checkout-api @error.code:PAYMENT_*` | L1, L6 |
| Log không có error.code | `-@error.code:*` | L5 |
| Có HTTP code nhưng không phải 504 | `@http.status_code:* -@http.status_code:504` | L2, L5 |
| Checkout ở prod hoặc staging | `service:checkout-api env:(prod OR staging)` | L1, L2, L4, L5, L6 |

Sau mỗi query, diễn giải thành một câu và mở các log kết quả để xác nhận. Thử một query sai ý định như env:prod env:staging rồi giải thích vì sao nó khác OR.

Câu hỏi tự kiểm tra:

- Free text và full-text khác nhau về phạm vi nào?
- Vì sao một mã có trong error.code chưa chắc tìm được bằng free text?
- Field nào dùng @, field reserved nào không cần?
- Dấu cách giữa các điều kiện mặc định mang nghĩa gì?
- Vì sao dấu ngoặc quan trọng khi kết hợp AND và OR?
- Loại một giá trị có đồng nghĩa yêu cầu field đó tồn tại không?
- Khi nào dùng ngoặc kép, khi nào cần wildcard?
- Range theo mã HTTP cần xem loại dữ liệu và cấu hình nào?
- Vì sao AND hai loại kết quả không tự tìm request đã trải qua hai event?
- Ngoài query, cần giữ thông tin nào để người khác tái hiện kết quả?

Một truy vấn đáng tin chọn đúng tập event và thể hiện rõ ý nghĩa từng điều kiện. Dùng text để tìm manh mối, dùng field/tag để kiểm chứng và luôn giữ thời gian cùng phạm vi dữ liệu trong kết luận.
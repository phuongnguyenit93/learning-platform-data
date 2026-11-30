# Liên kết Synthetic test với APM trace

Một Synthetic test báo API chậm giúp phát hiện hợp đồng không đạt, nhưng chưa giải thích backend đã tiêu thời gian ở đâu. APM trace của đúng request giúp đi tiếp: endpoint nào nhận yêu cầu, các dịch vụ nào tham gia, thao tác nào lỗi hoặc kéo dài và cần đối chiếu log, metrics nào.

Bài học thuộc chương **Kiểm thử tổng hợp**, hướng dẫn nối một kết quả Datadog Synthetic với trace xử lý tương ứng, rồi sử dụng liên kết đó để điều tra. Nội dung phân biệt HTTP API test, Multistep API test và Browser test, đặc biệt cách chọn đúng run, attempt, step và request. Các domain, dịch vụ, số liệu, cấu hình và tình huống trong bài là ví dụ tự dựng. Không có test thật, cấu hình tích hợp hoặc thay đổi APM bên ngoài nào được thực hiện ở đây.

## 1. Liên kết để trả lời câu hỏi của một lần gọi cụ thể

Giả sử test đọc danh mục có assertion response time dưới 800 ms, nhưng một run mất 1.600 ms. Mục tiêu điều tra đầu tiên là tìm trace của request trong run đó, từ đúng location và attempt, rồi đọc phần xử lý backend tương ứng.

Một trace của cùng endpoint ở thời điểm gần đó chỉ là ứng viên. Nếu có retry, polling hoặc nhiều location chạy cùng lúc, nó có thể thuộc request khác với lần fail đang xem.

Liên kết có ích khi giữ được chuỗi bằng chứng:

```text
Test định nghĩa hợp đồng
  -> run và attempt cụ thể
  -> step hoặc HTTP request cụ thể
  -> trace backend tương ứng
  -> span, log và tài nguyên cần kiểm tra
```

Một nút mở APM là điểm bắt đầu điều tra. Tiếp tục xác nhận service, endpoint, thời gian và kết quả trong trace, thay vì coi việc mở được một flame graph là đã xác định nguyên nhân.

## 2. Phạm vi hỗ trợ cần xác định trước

Tài liệu [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/) liệt kê HTTP API tests, Multistep API tests và Browser tests. Endpoint cần được instrument ở APM, dùng HTTP server và thư viện hỗ trợ distributed tracing.

| Loại phép đo | Cách đọc phạm vi của bài |
| --- | --- |
| HTTP API test tới backend đã instrument | Tìm trace của request HTTP trong kết quả run |
| Multistep có các bước HTTP | Tìm theo đúng bước và lần thực thi request |
| Browser test | Chọn step/resource; cấu hình URL nhận APM headers trong Synthetic Settings |
| DNS, TCP hoặc SSL test độc lập | Không mặc định có trace của một request ứng dụng |
| gRPC hoặc cơ chế khác ngoài phạm vi tích hợp đã xác nhận | Kiểm tra hỗ trợ thực của SDK/pipeline; không suy rộng tự động |

Một phép DNS fail trước khi có HTTP request không tạo ra lần xử lý ở resource API để mở trace. Một TCP test kết nối được cũng chưa chứng minh backend đã chạy endpoint nghiệp vụ.

Với backend dùng pipeline hoặc instrumentation khác, đối chiếu hỗ trợ của tổ hợp hiện có. Việc trace xuất hiện trong Datadog và việc sản phẩm tạo được liên kết Synthetic là hai điều cần xác minh riêng.

## 3. Phân biệt test ID, run, step và trace ID

| Khái niệm | Ý nghĩa khi điều tra | Nhầm lẫn cần tránh |
| --- | --- | --- |
| Test | Cấu hình phép đo và assertions | Coi một test là một lần xử lý duy nhất |
| Run/result | Một lượt thực thi theo lịch, chạy tay hoặc CI | Trộn kết quả ở nhiều thời điểm |
| Attempt/retry | Lần thử cụ thể của phép đo | Mở trace của retry đạt để giải thích attempt fail |
| Step | Một bước trong chuỗi hoặc hành động browser | Coi mọi step luôn chỉ phát một request |
| Request/resource | Lần gọi HTTP cụ thể | Đồng nhất mọi lần gọi cùng URL |
| Trace ID | Nhận diện trace phân tán | Dùng test ID làm trace ID |
| Span ID/parent relationship | Quan hệ các thao tác bên trong trace | Yêu cầu mọi span ID phải giống nhau |

Test ID và run ID hỗ trợ bối cảnh Synthetic; chúng không thay thế trace context truyền theo request. Một multistep test có thể có nhiều request riêng, và một Browser step có thể kích hoạt nhiều request song song.

Giữ ID kỹ thuật dưới dạng chuỗi khi đối chiếu. Không tự cắt hoặc chuyển ID dài qua kiểu số để làm chúng có vẻ giống nhau. Nếu đang xem hai định dạng hiển thị khác nhau, dùng liên kết và công cụ hỗ trợ đối chiếu thay vì đổi giá trị bằng tay.

## 4. Hai đường dữ liệu cùng tạo bằng chứng

```mermaid
flowchart LR
    T[Worker thực thi Synthetic] -->|Kết quả assertions và timing| SR[Kết quả Synthetic]
    T -->|HTTP có trace context tích hợp| G[Gateway hoặc edge]
    G --> A[catalog-api được instrument]
    A --> B[inventory-api được instrument]
    A -->|Spans| AP[Thu nhận APM]
    B -->|Spans| AP
    SR --> C[Liên kết test result với trace]
    AP --> C
```

Worker gửi kết quả phép đo, còn instrumentation backend gửi spans theo pipeline của dịch vụ. Request nghiệp vụ thành công không tự chứng minh cả hai đường thu nhận telemetry đều hoạt động.

Trace context giúp nối hai bên. Nếu edge bỏ context, tracer không đọc được định dạng đến hoặc spans không được gửi, một phần bằng chứng có thể thiếu dù test vẫn ghi được status và timing.

Ngược lại, backend có thể gửi trace cho nhiều request khác trong khi chính test fail ở DNS hoặc bị chặn trước server. Hãy bám vào request cụ thể thay vì dùng sự tồn tại chung của service trong APM làm bằng chứng liên kết.

## 5. Chuẩn bị một đường gọi lab để kiểm chứng

Lập bản đồ trước khi thay cấu hình:

```text
Test minh họa: lab-catalog-read
Loại: HTTP API test
Method/path: GET /v1/catalog/items/synthetic-item-001
Đích lab: API catalog do nhóm quản lý
Location: Có quyền và đường mạng tới đích
Backend: edge -> catalog-api -> inventory-api
Dữ liệu: Một mặt hàng giả ổn định
Assertions: Status và nội dung đúng; thời gian theo ngân sách lab
Owner: Nhóm test, nhóm catalog và nhóm edge
```

Endpoint ở APM cần có bằng chứng hoạt động từ một request lab đã biết, với instrumentation và đường gửi span đúng. Kiểm tra thư viện/phiên bản hiện có theo danh sách hỗ trợ, không chỉ cài Agent rồi giả định mọi framework đã tạo server span.

Xác nhận đúng Datadog site, tổ chức, môi trường dữ liệu và quyền xem Synthetic cùng APM. Nếu hai luồng đang được xem ở phạm vi dữ liệu khác nhau, đổi bộ lọc tại một màn hình không tự đưa trace về đúng nơi.

Tag như `env`, `service` và `version` giúp lọc, hiểu deploy và ownership. Không đổi mọi service thành một tên hoặc đồng nhất phiên bản test với phiên bản backend để tạo liên kết; quan hệ của từng request vẫn cần context và dữ liệu phù hợp.

## 6. HTTP API test: để tích hợp quản lý context

Với endpoint HTTP đã đáp ứng điều kiện tracing, Datadog mô tả liên kết trace tương ứng với test result qua tích hợp Synthetic–APM. Xem [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/).

Thiết kế kiểm chứng nhỏ: chọn một GET đọc dữ liệu giả, chạy từ một location, có status/body assertion rõ và ghi thời điểm run. Tránh bắt đầu bằng một chuỗi ghi phức tạp có nhiều retry, vì sẽ khó phân biệt lỗi liên kết với tác dụng của dữ liệu thử.

Không tự đặt một trace ID cố định trong custom header của mọi lần chạy. Không copy header từ một run cũ vào test. Cơ chế tích hợp phải tạo context phù hợp với request, còn backend tiếp nhận context theo instrumentation đang dùng.

Nếu test yêu cầu auth, dùng credential lab đúng contract qua variable được bảo vệ. Trace context không thay cho auth, và credential ứng dụng không được đưa vào trường tracing để làm request có vẻ đã liên kết.

Thử nghiệm ban đầu nên có ít request và được owner lab đồng ý. Bài viết chỉ hướng dẫn cách thiết kế và quan sát; không có request hoặc test được tạo thật từ các ví dụ này.

## 7. Browser test: chọn URL nhận APM headers trong Synthetic Settings

Browser tests cần khai báo đích được thêm APM integration headers tại **Synthetic Settings → Integration Settings → APM integration for browser tests**. Xem [Synthetic Integration Settings](https://docs.datadoghq.com/synthetics/platform/settings/#apm-integration-for-browser-tests).

Ví dụ pattern cho một API lab, cần thay bằng đích thật đã được phép:

```text
https://api.example.test/v1/catalog/*
```

Pattern dùng host cụ thể và giới hạn path. Các trường hợp minh họa cho phạm vi mong muốn:

| URL | Phạm vi mong muốn |
| --- | --- |
| `https://api.example.test/v1/catalog/items/one` | Nằm trong đường dẫn catalog được chọn |
| `https://api.example.test/v1/billing/items/one` | Ngoài đường dẫn catalog |
| `https://cdn.example.test/v1/catalog/image.png` | Host khác |
| `https://third-party.example/collect` | Bên thứ ba |

Tài liệu tích hợp có quy tắc wildcard theo domain/path; kiểm tra matching thật trước khi áp dụng rộng. Không dùng mọi domain chỉ vì một resource chưa có trace. Cấu hình chung cũng cần được xem xét ảnh hưởng tới các browser tests liên quan.

Cấu hình này là của Synthetic. Nếu ứng dụng đồng thời dùng Browser RUM, `allowedTracingUrls` trong RUM là một đường cấu hình khác; chỉnh nó không thay thế bước chọn đích của Synthetic browser integration.

Sau khi cập nhật cấu hình trong lab, dùng run mới để kiểm chứng. Không yêu cầu một kết quả lịch sử tự xuất hiện context mà request khi đó chưa mang theo.

## 8. Nhận diện tracing headers mà không tự dựng định danh

Tài liệu tích hợp mô tả các header Datadog và W3C dùng để truyền context. Các origin Synthetic API và Browser được phân biệt trong tích hợp; xem [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/).

| Nhóm thông tin | Ví dụ tên header | Mục đích quan sát |
| --- | --- | --- |
| Định danh trace | `x-datadog-trace-id` hoặc trace ID trong `traceparent` | Nhận diện lần xử lý phân tán |
| Quan hệ cha | `x-datadog-parent-id` hoặc parent trong `traceparent` | Nối thao tác kế tiếp vào context |
| Nguồn Synthetic | `x-datadog-origin` | Phân biệt nguồn tích hợp khi được truyền và tiếp nhận |
| Quyết định lấy mẫu | `x-datadog-sampling-priority` hoặc flags tương ứng | Tham gia quyết định thu nhận trace |

Đừng yêu cầu mọi request luôn có nguyên bộ header trong bảng: định dạng, SDK và đường đi cần được kiểm tra theo cấu hình hỗ trợ thực tế. Không sửa các giá trị bằng tay để chúng giống một ảnh chụp trong tài liệu.

Trace context là metadata quan sát, không phải thông tin xác thực. Origin Synthetic hoặc Trace ID không cho caller quyền gọi API, không thay thế xác thực ứng dụng và không phải bằng chứng một request đáng tin chỉ dựa vào header.

Khi cần kiểm tra context, chỉ xem các trường liên quan bằng công cụ được phép trong lab. Không lưu toàn bộ request headers chứa authorization hoặc cookie vào log dùng chung để tiện đối chiếu.

## 9. Backend phải tiếp nhận và truyền context qua từng hop

Instrumentation cần extract context đến trước khi tạo server span, giữ context trong quá trình xử lý và inject context cho lời gọi downstream phù hợp. Datadog mô tả chiều extract/inject và các cách xử lý context trong [Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/?tab=java).

Một đường kiểm tra tự dựng:

```text
Synthetic request
  -> edge nhận context
  -> catalog-api tiếp nối context và tạo server span
  -> HTTP client trong catalog-api truyền context
  -> inventory-api tiếp nối và gửi span
```

Nếu edge không được instrument nhưng forward header phù hợp, backend vẫn có thể đọc context được gửi đến. Nếu edge có tracing, nó có thể tạo span và truyền context mới của hop đó. Parent ID thay đổi theo quan hệ hợp lý không đồng nghĩa mất trace.

Nếu catalog-api có server span nối đúng nhưng inventory-api tách thành trace khác, kiểm tra HTTP client, async context và extractor ở hop backend. Mở rộng URL allowlist của browser không sửa được đoạn context đã mất sau server entry.

Một số hệ thống có chủ đích restart hoặc bỏ context tại ranh giới tin cậy. Kiểm tra policy và khả năng liên kết được hỗ trợ trước khi đổi. Không bỏ một chính sách bảo vệ chỉ để hình trace liền hơn.

Khi nhiều định dạng context cùng tồn tại, đối chiếu extractor và thứ tự xử lý theo SDK. Không thêm tất cả định dạng rồi coi mọi trace trùng hoặc tách là hành vi ngẫu nhiên.

## 10. Đi từ API test result tới đúng trace

Bắt đầu ở test details, chọn run/result đang cần điều tra với đúng thời gian và location. Ghi attempt hoặc retry nếu có. Với multistep, mở đúng step HTTP trước khi xem trace.

Tài liệu API tests hướng dẫn xem kết quả thất bại, assertions, response và phần Traces khi tích hợp APM có dữ liệu. Xem [Getting Started with API Tests](https://docs.datadoghq.com/getting_started/synthetics/api_test/).

Một trình tự đọc:

1. Đọc assertion hoặc loại lỗi đầu tiên khiến run không đạt.
2. Xác định method, URL/endpoint, status và thời lượng request.
3. Mở trace liên quan trong kết quả nếu có; chọn đúng request khi danh sách có nhiều mục.
4. Đối chiếu service, resource/endpoint, thời gian và trạng thái ở server span.
5. Lưu liên kết test result và trace để người khác kiểm tra cùng bằng chứng.

Không mở trace của một run đạt gần đó rồi gán vào run fail. Không lọc một cửa sổ quá hẹp hoặc sai timezone rồi kết luận backend chưa hề thu nhận request.

Nếu trace mở được nhưng endpoint khác, kiểm tra redirect, step đã chọn và attempt. Auth endpoint và resource API có thể xuất hiện gần nhau trong cùng hành trình nhưng giải thích hai lần xử lý khác nhau.

## 11. Browser step có thể liên quan nhiều trace

Browser test results có Resources và Traces theo step. Một step có thể gọi nhiều URL và tạo nhiều trace tùy cấu hình đích. Xem [Browser Testing Results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/#backend-traces).

Ví dụ, bước “mở trang danh mục” gọi:

```text
GET /catalog                    -> HTML từ web service
GET /v1/catalog/items            -> API danh mục
GET /v1/profile                  -> API hồ sơ thử
GET /assets/catalog.js          -> static resource
```

Bước browser fail vì không thấy tên mặt hàng chưa chỉ ra request nào gây lỗi. Đọc errors, resources và assertion liên quan trước, rồi chọn trace của request có quan hệ với dữ liệu cần hiển thị.

Nếu API hồ sơ chậm nhưng trang chỉ chờ dữ liệu danh mục, cần kiểm tra quan hệ trên đường thực thi frontend trước khi quy hồ sơ là nguyên nhân. Nếu catalog trả đúng nhưng JavaScript render lỗi, backend trace có thể tốt trong khi browser step vẫn fail đúng mục tiêu.

Tại phần Traces, xác nhận endpoint và service cho từng trace. Không chọn trace dài nhất trong danh sách chỉ vì nó trông nổi bật; chọn theo phụ thuộc của hành động và triệu chứng.

Không cần thu toàn bộ payload nhạy cảm để xác nhận một trace thuộc resource. Dùng method, đích, thời gian, liên kết tích hợp và các trường nhận diện đã được phép lưu trước.

## 12. Multistep giữ quan hệ nghiệp vụ, không ép một Trace ID

Giả sử chuỗi lab có ba request:

```text
Bước 1: POST /oauth/token
Bước 2: POST /synthetic/drafts
Bước 3: GET /synthetic/drafts/<ID vừa tạo>
```

Mỗi request có thể tạo một trace backend riêng. Quan hệ cả chuỗi được hiểu qua test run, step và dữ liệu truyền giữa bước; không có yêu cầu tất cả dùng cùng một Trace ID.

Nếu bước 3 fail assertion dữ liệu, mở trace của bước 3 trước để xem API đã xử lý lần đọc như thế nào. Khi nghi dữ liệu chưa được ghi đúng, đối chiếu thêm bước 2 và ID/run key tương ứng.

Không copy context của bước 1 vào custom headers mọi bước để biến chuỗi thành một trace nhân tạo. Cách đó có thể làm sai quan hệ và khiến nhiều request có vẻ thuộc cùng một lần xử lý mà không phản ánh hành vi thực.

Với chuỗi có ghi, retry test có thể tạo thêm dữ liệu. Trước khi chạy lại để lấy trace, kiểm tra tính lặp an toàn, cleanup và namespace thử. Một lỗi liên kết không tự cấp lý do gửi lại giao dịch thực.

## 13. Test fail không luôn có một server span lỗi

| Tình huống | Điều có thể xảy ra ở APM |
| --- | --- |
| DNS/TCP/TLS thất bại trước resource API | Chưa có server request tương ứng để tạo span ứng dụng |
| HTTP 200 nhưng JSON sai assertion | Backend xử lý được HTTP nhưng contract test không đạt |
| Browser không tìm thấy element | API có thể đúng; cần xem frontend hoặc fixture |
| Downstream lỗi nhưng backend fallback thành công | Có span lỗi nhưng người dùng/test có thể vẫn đạt |
| Request browser timeout nhưng server tiếp tục xử lý | Có thể có trace xử lý dù caller đã ngừng chờ |
| Test dùng credential sai | Lỗi có thể nằm ở auth/policy thay vì logic endpoint |

Đọc trạng thái theo lớp: phép đo Synthetic, response request, xử lý backend và kết quả hành động. Không coi mọi test đỏ là server exception, cũng không coi mọi trace không có error là test viết sai.

Ví dụ, API trả `available: false` cho fixture mà contract yêu cầu true. Trace có thể cho thấy một đường xử lý nhanh, hợp lệ về kỹ thuật. Tiếp tục kiểm tra dữ liệu, phiên bản logic và kỳ vọng fixture; không tìm mãi exception không tồn tại.

Ở chiều ngược lại, span gọi cache có lỗi nhưng API fallback sang database và trả kết quả đúng. Điều cần hỏi là fallback có làm độ trễ hoặc chất lượng vượt contract không, thay vì tự nâng mọi span error thành sự cố toàn hành trình.

## 14. So timing theo đúng ranh giới đo

HTTP Synthetic có các timing như DNS, TCP, TLS, first byte, download và redirect khi áp dụng; chúng mô tả góc nhìn client của test. Xem [API Test Timings](https://docs.datadoghq.com/synthetics/guide/api_test_timing_variations/).

Server span thường chỉ bao trùm một phần đường đi đó. Nếu Synthetic response time là 1.600 ms còn server span 1.000 ms, không tự gán 600 ms còn lại thành “độ trễ mạng”. Các ranh giới, hop trung gian, redirect hoặc phần chưa instrument cần được đối chiếu thêm.

Browser step duration còn có ý nghĩa riêng liên quan hành động và điều kiện hoàn tất của step; không đồng nhất nó với thời gian một HTTP request hoặc một span. Xem [How Step Duration is Determined](https://docs.datadoghq.com/synthetics/guide/step-duration/).

Ba câu hỏi tách biệt:

- Worker chờ request hoặc hành động hoàn tất trong bao lâu?
- Server đã dành thời gian cho thao tác nào trong request được nối?
- Sau response, frontend còn cần làm gì để assertion hoặc trạng thái UI đạt?

Trong trace, không cộng mọi span cha/con hoặc các nhánh chạy song song. Dùng thứ tự, độ bao trùm và đường quyết định thời gian hoàn thành để lập giả thuyết.

Nếu có một khoảng trống, ghi nó là phần chưa giải thích. Chọn phép đo tiếp theo để phân biệt proxy, mạng, hàng đợi hoặc instrumentation thiếu, thay vì biến phép trừ hai con số tổng thành nguyên nhân đã xác nhận.

## 15. Tình huống: API trả 500 và trace có downstream lỗi

Giả sử một run HTTP lab kiểm tra catalog nhận 500. Test yêu cầu status 200 nên fail. Trace của đúng request cho thấy catalog-api gọi inventory-api, lời gọi inventory lỗi rồi catalog trả 500 theo nhánh xử lý hiện tại.

Chuỗi bằng chứng nên được ghi:

```text
Run/attempt và location đã chọn
  -> GET endpoint catalog, status 500
  -> server span catalog-api trong trace tương ứng
  -> span gọi inventory-api không đạt
  -> log/error và thời gian liên quan nếu đã cấu hình thu nhận
```

Dùng Trace View để xem spans, service/resource, trạng thái và timeline; các cách hiển thị gồm flame graph và waterfall được mô tả trong [Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Chưa dừng ở kết luận “inventory hỏng”. Cần kiểm tra vì sao lời gọi không đạt: endpoint sai, credential giữa dịch vụ, timeout, dữ liệu hay lỗi nội bộ. Một server 500 ở catalog là triệu chứng cuối, còn downstream error giúp khoanh đường điều tra.

Nếu có log được liên kết theo trace context, mở đúng log của request. Nếu log chưa có thông tin correlation, đối chiếu theo các trường được phép và thời gian, đồng thời ghi giới hạn. Không bịa sự tồn tại của log chỉ vì APM có span.

Đối chiếu metrics inventory và hạ tầng trong cùng khoảng thời gian để kiểm tra giả thuyết, chẳng hạn cạn pool hoặc tài nguyên. CPU cao cùng thời điểm chưa đủ chứng minh nó gây ra lỗi của request này.

## 16. Tình huống: backend nhanh nhưng Browser step vẫn chậm

Timeline tự dựng của một lượt mở catalog:

```text
0 ms       Worker bắt đầu hành động mở catalog
100 ms     Request catalog được phát
500 ms     Request catalog hoàn tất
2.400 ms   Step đạt điều kiện hoàn tất đang đo
```

Trace của request catalog cho server span khoảng 220 ms. Bằng chứng này cho thấy phần xử lý server của request được nối khá nhỏ so với cả step, nhưng chưa giải thích toàn bộ thời gian còn lại.

Kiểm tra tiếp resources khác, JavaScript errors, tải tài nguyên, các request đang chờ và assertion/điều kiện UI liên quan. Có thể một request khác là phụ thuộc quyết định, hoặc xử lý/render frontend sau dữ liệu mới là phần đáng chú ý.

Không sửa API chỉ vì nó là trace duy nhất đang mở. Cũng không lập tức quy cho mạng bằng cách lấy step duration trừ server duration. Những khoảng đo này không có cùng ranh giới.

Một thử nghiệm có ý nghĩa là thay một yếu tố trong lab, giữ dữ liệu, browser/device, location và cấu hình test tương đương rồi đo lại. Nếu tối ưu API 100 ms nhưng step vẫn hơn hai giây, tiếp tục kiểm tra giả thuyết frontend hoặc dependency còn lại.

Khi dùng kết quả để quyết định cải tiến, xem thêm nhiều lượt trong cohort liên quan. Một trace giải thích một lần xử lý, không tự đại diện phân phối độ trễ của mọi người dùng.

## 17. Liên kết, ingestion và sampling là các điều kiện riêng

Trace context tới server chưa chứng minh span đã được ingest. SDK/Agent/pipeline phải gửi được dữ liệu, và các quyết định sampling/giới hạn thu nhận có thể ảnh hưởng dữ liệu quan sát. Xem [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/).

Datadog mô tả nguồn thu nhận Synthetic với các ingestion reason riêng như `synthetics` và `synthetics-browser`. Kiểm tra nguồn thực trên usage/pipeline phù hợp khi cần phân biệt với lưu lượng người dùng.

Khi thiếu trace, tách các câu hỏi:

1. Request có context đúng từ cơ chế tích hợp không?
2. Server tracer có nhận và tiếp nối context không?
3. Spans có rời SDK/Agent qua đường thu nhận đúng không?
4. Pipeline có giữ được dữ liệu cần quan sát không?
5. Phạm vi tìm kiếm, thời gian và quyền xem có đúng không?

Đừng tăng sampling toàn bộ dịch vụ lên mức cao chỉ vì một test chưa thấy trace. Nếu context bị edge bỏ hoặc endpoint chưa instrument, tăng lưu lượng thu nhận không tạo ra quan hệ còn thiếu.

Ở chiều ngược lại, chỉ nhìn sampling mặc định của traffic thông thường cũng chưa mô tả chính xác xử lý request Synthetic. Đối chiếu cơ chế tích hợp, SDK và ingestion reason thực tế thay vì suy ra từ một con số của nguồn khác.

## 18. Retention quyết định khả năng điều tra lại

Tài liệu tích hợp mô tả việc giữ trace Synthetic 15 ngày qua **Synthetics Default retention filter**. Xem [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/). Đối chiếu filter, pipeline và thời hạn thực đang áp dụng ở tài khoản trước khi hứa mọi run luôn mở được trace lịch sử.

Retention filter áp dụng lên spans đã ingest và có cấu hình trong tài khoản; xem [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/). Filter không phục hồi request chưa tạo span hoặc dữ liệu chưa từng được gửi.

Các trường hợp cần giữ riêng:

| Trạng thái quan sát | Hướng xác minh |
| --- | --- |
| Không có dấu hiệu liên kết ngay sau run mới | Kiểm tra hỗ trợ, context và thu nhận |
| Đã từng mở được nhưng về sau không tìm thấy | Kiểm tra retention, filter và cửa sổ thời gian |
| Người A mở được, người B không mở được | Kiểm tra quyền và phạm vi dữ liệu, không kết luận mất trace |
| Test result còn nhưng trace không còn khả dụng | Hai luồng dữ liệu có thể có vòng đời lưu trữ khác |

Bàn giao link tới result và trace cùng thời điểm, service/version và nhận định đã kiểm tra. Một link trống ở tương lai không làm những dữ kiện đã ghi được trở thành kết luận chắc chắn về lỗi propagation lúc chạy.

Nếu hành trình cần lưu bằng chứng lâu hoặc thường được điều tra muộn, owner cần xác định chính sách phù hợp với ngân sách. Thay retention là thay đổi quản lý dữ liệu, không phải bước sửa tự động cho mọi trường hợp thiếu trace.

## 19. Chẩn đoán liên kết theo nơi đầu tiên mất bằng chứng

| Triệu chứng | Kiểm tra gần nhất | Điều không nên làm vội |
| --- | --- | --- |
| Loại test không có HTTP request được hỗ trợ | Phạm vi tích hợp và giao thức thực | Đòi server span cho DNS test |
| Browser resource chưa có liên kết | URL integration settings, request thực và cấu hình run | Thay RUM config rồi cho rằng Synthetic đã được sửa |
| Request phát nhưng không có context phù hợp | Cơ chế tích hợp, custom headers và đích được chọn | Dùng trace ID cố định để nối tay |
| Edge nhận context, backend không nhận | Forwarding, tracing của proxy và ranh giới tin cậy | Tăng sampling trước khi xác định hop mất |
| Server nhận context nhưng trace tách | Extractor, định dạng và policy tiếp nối | Buộc tất cả span IDs giống nhau |
| Downstream tách khỏi server trace | Client instrumentation và async context | Chỉ sửa browser allowlist |
| Spans không tới Datadog | SDK/Agent/pipeline và phạm vi gửi | Chỉ mở rộng time window rồi bỏ qua thu nhận |
| Trace có nhưng không tìm trong run | Result/attempt/request, quyền và thời gian | Chọn trace gần nhất theo cảm tính |
| Trace đúng và nhanh, test vẫn fail | Assertions, fixture, frontend hoặc request khác | Coi mọi failure là lỗi backend được trace |

Trước khi điều chỉnh, ghi một giả thuyết và bằng chứng sẽ xác nhận hoặc bác bỏ nó. Sau thay đổi ở lab, dùng run mới, giữ cùng cohort và kiểm tra lại đúng request.

Đối với Browser test, lỗi ở đường browser như request bị chặn cần đọc từ kết quả browser thực. Một HTTP client ngoài browser gửi thành công chưa chứng minh cơ chế browser đã hoạt động như kỳ vọng.

Đối với private location, vị trí chạy và đường gửi telemetry cũng là yếu tố. Khi cùng test chỉ mất bằng chứng ở một location, so worker, mạng và cấu hình liên quan thay vì đổi toàn bộ application tracing cùng lúc.

## 20. Kiểm soát dữ liệu và chi phí của liên kết

Nhiều location, nhiều browser/device, nhiều request trong một step và retries đều có thể tăng số lần backend xử lý cùng số spans thu nhận. Một browser run không tương đương một trace hay một span.

Đối chiếu usage theo service/env và ingestion reason. Datadog cung cấp metrics như `datadog.estimated_usage.apm.ingested_bytes` và `datadog.estimated_usage.apm.indexed_spans`; xem [APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/). Tần suất test và chính sách giữ dữ liệu cần có owner, mục đích và phạm vi rõ.

Không dự toán chỉ từ số test hoặc chỉ từ sampling của user traffic. Kiểm tra request thực, fan-out downstream và cơ chế Synthetic của pipeline khi tăng độ phủ. Bài này không đưa giá hoặc công thức hóa đơn cho tài khoản cụ thể.

Để liên kết không cần đưa business secret vào span tags. Giữ URL, auth variable, body capture và log trong phạm vi dữ liệu đã được phép. Khi cần xem header context, không đồng thời xuất authorization/cookie không liên quan.

Ưu tiên dữ liệu giả và request đọc cho lab. Link nội bộ tới result/trace thường hữu ích hơn một HAR hoặc ảnh đầy đủ mang dữ liệu nhạy cảm; người nhận vẫn cần quyền phù hợp để đánh giá bằng chứng.

## 21. Thực hành lab từ result tới trace

Các bước sau để học viên tự thực hiện trong môi trường được quyền dùng. Chúng chưa được chạy trong bài viết. Cần backend đã có APM, endpoint lab, location tiếp cận được và quyền xem hai sản phẩm.

1. **Chọn một request dễ nhận diện.** Dùng GET đọc fixture giả, một location và ít lần chạy. Ghi service, env, version và đường edge/backend.
2. **Xác nhận backend tracing.** Kiểm tra instrumentation cùng đường gửi spans của endpoint bằng bằng chứng lab đã biết. Không mặc định service hiện tên trong APM là đủ cho mọi endpoint.
3. **Cấu hình theo loại test.** HTTP API test dùng tích hợp được hỗ trợ; Browser test cần URL APM integration trong Synthetic Settings. Giữ phạm vi host/path nhỏ và đúng quyền quản lý cấu hình.
4. **Tạo run mới có kiểm soát.** Ghi run, attempt, location, step/request và expected assertion. Không tạo lưu lượng lên đích mẫu trong bài.
5. **Mở trace tương ứng.** Đối chiếu service/resource, thời điểm, trạng thái và downstream. Quay lại result để chắc đang giải thích đúng request.
6. **So ranh giới thời gian.** Đọc waterfall/timing của Synthetic cùng server spans. Ghi phần đã giải thích và phần còn cần quan sát.
7. **Tạo tình huống không đạt trong bản lab tách biệt.** Có thể đổi expected assertion để thấy test fail dù backend vẫn xử lý bình thường. Nếu mô phỏng độ trễ/lỗi backend, chỉ dùng cơ chế đã chuẩn bị của lab.
8. **Kết thúc phép thử.** Thu hồi cấu hình/lịch thử không giữ lại theo thỏa thuận, giữ bằng chứng đã giảm dữ liệu nhạy cảm và ghi owner cho thay đổi cần tiếp tục.

Nếu thử multistep, chọn trace riêng của từng HTTP step thay vì buộc chúng cùng ID. Nếu thử Browser, ghi ít nhất hai resources của một step và giải thích vì sao chọn một request để điều tra.

Tiêu chí đạt là chứng minh được chuỗi result → request → trace, phân biệt việc chưa có trace với request chưa tới server, và nêu giới hạn của kết luận. Không ghi “đã kiểm chứng end-to-end” chỉ từ một nút Traces xuất hiện.

## 22. Mẫu bàn giao điều tra Synthetic–APM

```text
Bối cảnh:
  Test, loại test và version cấu hình:
  Run/result, attempt/retry và cửa sổ thời gian:
  Location, browser/device nếu liên quan:
  Step và request/resource được chọn:

Hợp đồng và triệu chứng:
  Expected assertion và actual result:
  Method, endpoint và status đã giảm dữ liệu nhạy cảm:
  Timing Synthetic và phạm vi đo:

Liên kết:
  Instrumentation backend và URL integration nếu cần:
  Đường edge/proxy và context đã kiểm tra:
  Trace link/ID, service/resource, env và version backend:
  Server/downstream spans cùng trạng thái:

Phân tích:
  Điều trace đã giải thích:
  Ranh giới hoặc phần chưa được instrument:
  Logs/metrics liên quan và mức chắc chắn:
  Sampling/retention/quyền hoặc giới hạn quan sát:

Hành động:
  Giả thuyết, owner và thay đổi đề xuất:
  Cách kiểm chứng bằng run mới:
  Dữ liệu, usage và điều kiện thu hồi cấu hình thử:
```

Giữ danh tính của lần gọi xuyên suốt quá trình điều tra: chọn đúng kết quả Synthetic, đúng request rồi mới đọc trace của nó. Khi cấu hình context, thu nhận và lưu trữ được hiểu rõ, liên kết này giúp nối hợp đồng bên ngoài với xử lý backend cụ thể. Kết hợp thêm frontend, logs và hạ tầng để chọn thay đổi có bằng chứng và đo lại trong cùng phạm vi.

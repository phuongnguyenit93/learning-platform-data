# Liên kết profile với service, version và trace

## 1. Mục tiêu học tập

Một profile có thể chỉ ra đoạn code tiêu thụ nhiều CPU, nhưng để dùng phát hiện đó trong vận hành, bạn cần biết nó thuộc dịch vụ nào, phiên bản nào và hoạt động nào đang được điều tra. Nếu gán nhầm phiên bản hoặc toàn bộ profile của process cho một request, bạn có thể sửa đúng một hotspot nhưng sai nguyên nhân sự cố.

Liên kết profiles với APM trong Datadog bắt đầu từ định danh nhất quán, sau đó là phạm vi thời gian và khả năng tích hợp của runtime. Mục tiêu không chỉ là mở được hai màn hình cạnh nhau; bạn cần biết mỗi mối liên hệ chứng minh được điều gì.

Sau bài này, bạn có thể:

- Thiết kế `service`, `env`, `version` để đối chiếu profiles với traces và metrics.
- Phân biệt đối chiếu theo metadata với liên kết dựa trên context của trace/span.
- Chọn đúng span và đúng version trong một distributed trace có nhiều dịch vụ.
- Giải thích vì sao có profile nhưng không có trace tương ứng, hoặc có trace nhưng thiếu dữ liệu profiling.
- Điều tra metadata sai, thiếu version, cửa sổ thời gian lệch và dữ liệu chưa đủ để quy thuộc.
- Đánh giá một thay đổi bằng profile của đúng bản triển khai, cùng workload và kết quả vận hành.

Khả năng liên kết trực tiếp và mức chi tiết phụ thuộc ngôn ngữ, runtime, phiên bản tracer/profiler và cấu hình đang dùng. Bài này không giả định mọi ứng dụng có một cơ chế liên kết giống nhau.

## 2. Ba mức liên hệ cần phân biệt

Có thể xem việc liên kết theo ba mức bằng chứng:

| Mức | Dữ liệu chung | Điều có thể nói | Điều chưa thể nói |
|---|---|---|---|
| Cùng phạm vi logic | Service, env, version, thời gian | Profile và trace thuộc nhóm workload cần điều tra | Mọi CPU trong profile thuộc request đó |
| Cùng phạm vi thực thi | Thêm process, instance hoặc metadata phù hợp nếu có | Đã thu hẹp đến tiến trình hoặc tài nguyên liên quan | Tất cả công việc trong process cùng thuộc một trace |
| Liên kết được integration hỗ trợ | Context hoặc association theo khả năng runtime | Có dữ liệu profiling gắn với hoạt động theo cơ chế cụ thể | Đã ghi đầy đủ mọi stack của mọi lần thực thi |

Cùng tag và cùng thời gian là bằng chứng hữu ích để tìm khu vực cần xem. Nó không tự tạo ra quan hệ nhân quả cho từng mẫu CPU. Một process có thể đồng thời xử lý nhiều request, consumer, scheduler và công việc nền.

Ngược lại, có liên kết trực tiếp từ APM không làm mất các giới hạn sampling. Hãy hiểu association đang áp dụng cho dữ liệu nào, cửa sổ nào và đơn vị nào trước khi diễn giải.

## 3. Định danh ổn định giúp các tín hiệu gặp nhau

Ba chiều quan trọng thường được dùng để đối chiếu telemetry là:

- `service`: ứng dụng hoặc dịch vụ logic đang được quan sát.
- `env`: môi trường vận hành, chẳng hạn môi trường thử nghiệm hoặc production.
- `version`: phiên bản phần mềm đang chạy trong phạm vi được định danh.

Ví dụ một instance có cấu hình dự kiến:

```text
service = checkout-api
env     = staging
version = checkout-2026.11.29.1
```

Các giá trị phải phản ánh cùng workload trong profiles, spans và metrics liên quan. Không chỉ nhìn một dashboard có tên “checkout” rồi giả định tất cả dữ liệu phía sau đã có định danh giống nhau.

| Thành phần | Giá trị dự kiến trong ví dụ |
|---|---|
| Span của ứng dụng checkout | Service checkout-api, env staging, version checkout-2026.11.29.1 |
| Profile của process checkout | Cùng service, env và version cho process đó |
| Metrics dùng để đối chiếu | Có cách chọn đúng workload và môi trường tương ứng |
| Thông tin deploy | Artifact thực sự khớp version đã khai báo |

Đây là hợp đồng định danh để kiểm chứng, không phải cam kết mọi nguồn dữ liệu tự thừa kế tag như nhau. Cần xác nhận dữ liệu thực tế đã gửi về.

## 4. Service là tên logic, không phải tên instance

Nếu mỗi pod hoặc mỗi lần restart tạo một `service` mới, bạn sẽ khó xem xu hướng và đối chiếu profile của cùng ứng dụng. Tên instance, hostname, pod hoặc container thuộc lớp định danh tài nguyên riêng.

Ví dụ nên phân biệt:

```text
Service logic: checkout-api
Instance: một pod hoặc process cụ thể
Version: checkout-2026.11.29.1
```

Nhiều instance của cùng service và version có thể được tổng hợp để hiểu workload. Khi một instance bất thường, bạn thu hẹp bằng metadata tài nguyên phù hợp thay vì đổi service name.

Một process cũng có thể tạo spans cho nhiều loại dependency hoặc có cấu hình đổi tên service ở một số integration. Không nên mặc định mọi tên service xuất hiện trong distributed trace đều có một process profiler độc lập cùng tên.

Ví dụ JDBC span biểu diễn lời gọi tới database không có nghĩa database server được profiling bằng profiler của JVM ứng dụng. Profile JVM có thể cho thấy phần code client và xử lý trong JVM; để hiểu tài nguyên database server cần dữ liệu phù hợp từ phía database.

## 5. Env ngăn việc đối chiếu nhầm môi trường

Cùng service name có thể tồn tại ở development, staging và production. Nếu thiếu hoặc dùng `env` không nhất quán, một profile từ load test có thể bị đưa vào phép phân tích sự cố production.

Một lỗi thường gặp là ứng dụng khai báo `env=prod`, còn một nguồn dữ liệu khác dùng `env=production`. Hai giá trị có thể cùng ý định nhưng vẫn là hai giá trị khác nhau khi lọc. Hãy chọn quy ước và kiểm tra cấu hình thực tế.

Khi điều tra, ghi rõ:

```text
Service đang xem:
Env đang xem:
Khoảng thời gian:
Nguồn nào xác nhận đây là đúng môi trường?
```

Không sửa metadata cũ bằng suy đoán chỉ để phép lọc trả về dữ liệu. Nếu dữ liệu đã gửi sai định danh, cần ghi nhận giới hạn của phân tích lịch sử và sửa nguồn cấu hình cho các lần chạy tiếp theo.

## 6. Version cần khớp artifact đang chạy

`version` có ích nhất khi nó chỉ rõ một bản phần mềm có thể đối chiếu với artifact và thay đổi code. Có thể dùng số release hoặc một định danh build bất biến theo quy ước của tổ chức.

Các cách đặt dễ gây nhầm:

- Dùng `latest` cho nhiều artifact khác nhau.
- Dùng cùng version cho hai bản build có code khác nhau.
- Lấy thời điểm request làm version.
- Đưa pod ID hoặc user ID vào version.
- Deploy artifact mới nhưng giữ biến cấu hình version cũ.

Nếu profile ghi version mới nhưng process vẫn chạy artifact cũ, mọi kết luận về regression có thể sai từ đầu. Xác nhận từ pipeline triển khai và thông tin runtime được phép quan sát, không chỉ từ giá trị muốn có trong file cấu hình.

Version không nhất thiết mô tả toàn bộ điều kiện thực thi. Hai instance cùng artifact vẫn có thể khác feature flag, cấu hình, quota hoặc traffic. Khi các yếu tố đó ảnh hưởng hành vi, cần ghi nhận thêm để giải thích phép so sánh.

## 7. Một nguồn cấu hình nhất quán

Với những triển khai dùng biến môi trường tương ứng, ba giá trị thường được biểu diễn như sau:

```text
DD_SERVICE=checkout-api
DD_ENV=staging
DD_VERSION=checkout-2026.11.29.1
```

Đoạn này minh họa định danh, không phải một hướng dẫn bật profiler hoàn chỉnh. Việc profiling được bật, runtime có tương thích và dữ liệu có gửi thành công hay không là các điều kiện cần kiểm tra riêng.

Nguồn cấu hình có thể là deployment manifest, tham số runtime, công cụ triển khai hoặc cơ chế tích hợp khác. Nếu có nhiều nguồn cùng đặt giá trị, cần biết thứ tự ưu tiên của đúng tracer/profiler đang dùng. Đừng giả định một biến môi trường luôn thắng mọi cấu hình khác.

Một quy trình triển khai tốt là lấy service, env và version từ nguồn đã thống nhất rồi đưa tới các thành phần cần thiết. Sau khi process khởi động, kiểm chứng bằng một số trường cấu hình được phép và dữ liệu nhận thực tế.

Không dump toàn bộ environment ra logs để kiểm tra ba tag. Environment có thể chứa API key, token hoặc mật khẩu. Chỉ đọc và ghi nhận các trường định danh cần thiết, theo cách vận hành cho phép.

## 8. Metadata của profile và spans có thể đến từ đường khác nhau

Một hệ thống có thể đồng thời có:

```mermaid
flowchart LR
    D[Thông tin deploy] --> R[Cấu hình runtime]
    R --> T[Tracer tạo spans]
    R --> P[Profiler tạo profiles]
    T --> A[APM]
    P --> F[Phân tích profile]
    A -. đối chiếu hoặc association được hỗ trợ .-> F
```

Sơ đồ mô tả nguồn định danh và đường dữ liệu ở mức khái niệm, không mô tả một phép join nội bộ của Datadog.

Một Agent nhìn thấy host tag không chứng minh profile process đã nhận đúng application version. Tương tự, span có version đúng không tự chứng minh cấu hình profiler và quá trình gửi profiles đã hoạt động.

Cần kiểm tra độc lập:

1. Runtime thực sự chạy artifact nào?
2. Span của ứng dụng có định danh nào?
3. Profile nhận được có định danh nào?
4. Những tag tài nguyên nào giúp thu hẹp cùng instance hoặc process nếu cần?
5. Khả năng liên kết trực tiếp có được hỗ trợ và bật đúng không?

Giữ các câu hỏi riêng giúp tránh sửa nhầm chỗ. Nếu span đúng mà profile thiếu version, không nên đổi toàn bộ service name để ép hai tập dữ liệu xuất hiện gần nhau.

## 9. Chọn span đúng trong distributed trace

Một distributed trace có thể đi qua nhiều dịch vụ, mỗi dịch vụ có version khác nhau:

```text
gateway       version gateway-12
    checkout  version checkout-42
        pricing   version pricing-18
        database client span
```

Nếu đang điều tra CPU của checkout, hãy chọn span hoặc phần xử lý của checkout và profile của process checkout. Version của gateway không phải version của mọi service trong trace.

Trong một đợt rollout, cùng service còn có thể có nhiều version hoạt động đồng thời. Một request mới có thể đi vào instance checkout-42, trong khi request khác đi vào checkout-41. Không gán toàn bộ trace có root ở version mới cho tất cả downstream version mới.

APM cho biết quan hệ gọi giữa các hoạt động; metadata của từng service hoặc span liên quan giúp chọn đúng bản triển khai. Profile cần được lọc theo workload thật sự đang muốn phân tích.

Nếu một span dependency có tên service do integration đặt, hãy hiểu nó biểu diễn client call hay một ứng dụng có process riêng. Việc nhìn thấy tên đó không tự có nghĩa bạn đã thu profiling phía server.

## 10. Quy trình đi từ trace đến profile

Một trình tự thực hành có thể là:

1. Chọn trace hoặc nhóm request có triệu chứng rõ: chậm, lỗi hoặc tốn tài nguyên.
2. Xác định span/service cần giải thích, thay vì mặc định chọn root span.
3. Ghi lại service, env, version và thời gian của hoạt động đó.
4. Nếu có association trực tiếp được hỗ trợ, dùng nó và đọc phạm vi dữ liệu được liên kết.
5. Nếu chưa có, tìm profile bằng metadata và cửa sổ thời gian phù hợp, ghi rõ đây là đối chiếu theo phạm vi.
6. Chọn loại profile đúng câu hỏi: CPU, allocation hoặc dữ liệu chờ phù hợp nếu có.
7. Kiểm tra process, thread hoặc các bộ lọc hiện tại có đúng workload không.
8. Đối chiếu metrics và logs trước khi kết luận nguyên nhân.

Không cần giữ nguyên một khoảng thời gian quá hẹp nếu profile được gom theo cửa sổ rộng hơn. Nhưng mở rộng cửa sổ cũng đưa thêm công việc vào phân tích, nên cần ghi rõ điều đó.

Nếu không có đủ mẫu để giải thích một request ngắn, có thể phân tích nhóm request tương tự của cùng endpoint/version. Khi làm vậy, kết luận là về nhóm workload, không phải chứng minh từng stack của đúng request ban đầu.

## 11. Quy trình đi từ profile đến APM

Đôi khi bạn phát hiện CPU tăng trước, rồi thấy một stack lớn trong profile. Hãy đi theo hướng ngược:

```text
Profile có hotspot
    → service/env/version nào?
    → process và thời gian nào?
    → công việc ứng dụng hay background?
    → endpoint hoặc hoạt động APM nào có thể liên quan?
    → latency, lỗi và throughput có thay đổi tương ứng không?
```

Một nhánh serialize rộng có thể do số request tăng, payload lớn hơn hoặc cùng dữ liệu bị xử lý lặp. Profile chỉ cho vị trí tài nguyên; APM cùng workload giúp phân biệt các giả thuyết.

Nếu stack thuộc scheduler hoặc consumer nền, không cần ép nó vào trace HTTP để tiếp tục điều tra. Công việc nền có thể cạnh tranh CPU với API dù không có quan hệ parent-child với request API.

Trong trường hợp đó, xem lịch chạy, throughput của job, CPU process và latency API cùng thời gian. Đây là tương tác tài nguyên giữa workload, khác với việc một request trực tiếp gọi một dependency chậm.

## 12. Một profile có thể chứa nhiều công việc

Một process trong khoảng thu thập có thể đồng thời thực hiện:

- Nhiều request của nhiều endpoint.
- Các callback bất đồng bộ.
- Consumer hoặc scheduler.
- Cache refresh và công việc quản trị.
- GC, runtime và thread thư viện.

Do đó, tổng CPU trong profile không tự thuộc một trace đang mở. Nếu cơ chế association cho phép lọc hoặc gắn trọng số với một hoạt động, cần hiểu nó bao gồm những mẫu nào và còn thiếu gì.

Đặc biệt với công việc bất đồng bộ, span có thể kết thúc trước khi công việc nền hoàn tất, hoặc context chưa được tiếp nối đúng qua ranh giới lập lịch. Phần CPU vẫn tồn tại ở process, nhưng liên kết với request có thể khác kỳ vọng.

Không sửa bằng cách chép trace ID vào mọi nhãn profile hoặc giữ một active span toàn cục. Liên kết context cần tuân theo cơ chế được hỗ trợ, đúng vòng đời và không rò giữa các request dùng lại worker.

## 13. Liên kết không đồng nghĩa ghi lại toàn bộ thực thi

Profiler có thể lấy mẫu hoặc dùng sự kiện runtime. Một request rất ngắn có thể không có mẫu CPU rõ trong khoảng bạn xem. Một request chờ I/O lâu cũng có thể tạo ít CPU dù span duration dài.

Vì vậy:

| Quan sát | Diễn giải thận trọng |
|---|---|
| Trace dài, ít mẫu CPU liên quan | Có thể phần lớn là chờ hoặc số mẫu chưa đủ |
| Profile có CPU nhưng trace không thấy | Có thể là workload khác, sampling/retention hoặc thiếu context |
| Link từ trace mở profile rộng hơn | Cần xem cửa sổ và phạm vi association |
| Stack xuất hiện trong profile cùng phút | Có tương quan thời gian, chưa tự quy cho request |
| Không thấy method sau khi lọc | Có thể do dữ liệu ít hoặc nằm ngoài phạm vi lọc |

Một flame graph tổng hợp thường không phải timeline. Vị trí bên trái không có nghĩa thực thi trước, và chiều rộng là trọng số của tài nguyên được chọn. Đừng dùng hình dạng đó để dựng lại thứ tự chính xác của từng hàm trong trace.

## 14. Sampling và retention là các cửa kiểm tra riêng

Traces và profiles có đường thu thập, chọn dữ liệu, gửi và lưu riêng theo sản phẩm cùng cấu hình. Không nên giả định thấy một loại dữ liệu là đủ bảo đảm loại còn lại tồn tại trong cùng khoảng lịch sử.

Một số câu hỏi cần tách:

```text
Ứng dụng có tạo hoạt động/span không?
Tracer có ghi và gửi dữ liệu liên quan không?
Trace có còn tìm được trong phạm vi truy vấn và lưu giữ không?
Profiler có đang hoạt động không?
Profile của thời gian đó đã gửi và còn truy cập được không?
Association có được runtime và cấu hình hỗ trợ không?
```

Một trace bị thiếu do chính sách thu thập hoặc lưu không có nghĩa ứng dụng không chạy. Một profile vẫn có dữ liệu cũng không chứng minh trace của từng request được lưu đầy đủ.

Nếu liên kết không có, hãy kiểm tra từng cửa bằng bằng chứng cấu hình và dữ liệu. Không tăng toàn bộ sampling hoặc thời gian lưu chỉ để che sự không nhất quán của metadata. Trước hết xác định lý do thật sự và phạm vi cần thay đổi.

## 15. Cửa sổ thời gian và độ trễ dữ liệu

Span có mốc bắt đầu/kết thúc, profile có cửa sổ thu thập hoặc tổng hợp, metrics có chu kỳ thu và độ phân giải. Các khoảng này có thể không trùng tuyệt đối.

Khi đối chiếu, xác nhận:

- Múi giờ và khoảng thời gian trên từng giao diện.
- Profile đã đến backend hay còn trong quá trình thu/gửi.
- Có restart hoặc khoảng thiếu dữ liệu không.
- Bộ lọc đang bao cả trước và sau deploy hay chỉ một phía.
- Request hoặc task có kéo dài qua nhiều cửa sổ không.

Ví dụ trace xuất hiện ngay sau request nhưng profile liên quan chưa hiển thị không đủ để kết luận profiling hỏng. Ngược lại, chờ rất lâu mà không có dữ liệu vẫn cần điều tra trạng thái thu thập và gửi, không chỉ mở rộng khoảng tìm kiếm mãi.

Khi dùng timestamps giữa nhiều host, cần hiểu độ đồng bộ thời gian và cách công cụ biểu diễn dữ liệu. Không ghép bằng cách so các giá trị đồng hồ đơn điệu cục bộ của hai process.

## 16. So sánh version trong đợt rollout

Trong rollout, version mới có thể nhận traffic khác version cũ. Canary đôi khi chỉ nhận một nhóm user, region hoặc endpoint. Một profile khác nhau chưa chắc là regression code.

Ví dụ:

| Yếu tố | Version cũ | Version mới |
|---|---|---|
| Traffic | Phần lớn request nhỏ | Nhóm canary có payload lớn |
| Cache | Đã warm | Mới khởi động |
| Tài nguyên | Quota cao hơn | Quota thấp hơn |
| Feature flag | Tắt tính năng mới | Bật tính năng mới |

Các khác biệt này có thể giải thích CPU và latency trước khi quy cho một method. Hãy chọn nhóm workload tương đương hoặc ghi rõ giới hạn.

Đối chiếu ít nhất:

1. Cùng service và env.
2. Version thật sự khớp artifact.
3. Cùng loại profile, đơn vị và bộ lọc.
4. Request mix, kích thước dữ liệu, concurrency và cache.
5. CPU hoặc tài nguyên trên đơn vị công việc, cùng latency, lỗi, throughput.

Nếu version mới có CPU tổng cao hơn nhưng throughput tăng nhiều hơn, hiệu quả trên đơn vị công việc có thể đã tốt hơn. Ngược lại, phần trăm hotspot giảm không bảo đảm chi phí tuyệt đối giảm khi tổng tài nguyên tăng.

## 17. Tình huống: gán nhầm hotspot cho bản mới

Một trace chậm đi qua gateway version 12, checkout version 42 và pricing version 18. Người điều tra chọn cửa sổ rộng, mở CPU profile của checkout nhưng không lọc version. Kết quả gồm cả checkout 41 và 42 trong đợt rollout.

Một nhánh parse quy tắc rất rộng được kết luận là lỗi của checkout 42. Tuy nhiên, kiểm tra lại cho thấy phần lớn trọng số ở checkout 41, nơi một job nền còn dùng đường xử lý cũ. Trace chậm của checkout 42 lại chủ yếu chờ pricing.

Sai sót gồm ba lớp:

- Profile chưa tách version.
- Profile process có công việc nền không thuộc trace.
- Trace đã cho thấy dependency chờ dài nhưng bị bỏ qua.

Quy trình sửa là chọn đúng span checkout, đọc thời gian của dependency, lọc profile theo đúng version và hiểu workload nền. Kết quả có thể là hai vấn đề riêng: CPU của job ở version cũ và latency pricing của request mới.

Không cần ép mọi tín hiệu vào một nguyên nhân duy nhất. Mục tiêu là mỗi kết luận có phạm vi và bằng chứng phù hợp.

## 18. Tình huống: profiles đúng service nhưng thiếu version

Đội vận hành thấy profiles dưới service checkout-api và env production, nhưng version trống hoặc không phân biệt được bản triển khai. APM spans lại có version rõ.

Hướng điều tra:

1. Xác nhận profiler và tracer đang dùng nguồn cấu hình nào.
2. Kiểm tra cấu hình runtime thực tế có khác với deployment mong muốn không.
3. Xem có wrapper, tham số hoặc nguồn ưu tiên khác ghi đè giá trị không.
4. Xác nhận profile đang xem thuộc process mới hay process cũ còn chạy.
5. Kiểm chứng phiên bản integration và cách metadata được hỗ trợ.

Sau khi sửa nguồn cấu hình, khởi động lại hoặc áp dụng theo cơ chế cần thiết của môi trường, rồi xác nhận dữ liệu mới. Đừng tự giả định dữ liệu lịch sử thiếu version đã thuộc toàn bộ bản mới.

Trong lúc chưa có version đáng tin cậy, vẫn có thể phân tích profile theo phạm vi hẹp hơn nếu metadata instance và thời gian đủ rõ. Nhưng cần ghi đây là phương pháp đối chiếu có giới hạn, không thay thế cho định danh đúng ở nguồn.

## 19. Bảng xử lý các trường hợp không liên kết được

| Hiện tượng | Kiểm tra đầu tiên | Điều cần tránh |
|---|---|---|
| Có trace, không có profile | Profiling được bật và gửi dữ liệu chưa; runtime có hỗ trợ không | Kết luận trace sampling là nguyên nhân duy nhất |
| Có profile, không tìm được trace | Thời gian, env, trace collection, retention và workload nền | Kết luận toàn bộ CPU là request bị mất trace |
| Service khác nhau | Nguồn cấu hình, service override, process hay dependency span | Đổi tên hàng loạt khi chưa hiểu nguồn |
| Env khác nhau | Quy ước giá trị và deployment thực tế | Gộp production với load test |
| Version khác nhau | Artifact, rollout, process cũ, cấu hình ưu tiên | Dùng version root span cho mọi downstream |
| Cùng tag nhưng link trực tiếp vắng | Khả năng integration, context, cấu hình và loại hoạt động | Gắn ID thủ công vào nhãn để ép liên kết |
| Chỉ một số trace có dữ liệu hữu ích | Sampling, thời gian CPU, cửa sổ và workload | Coi mỗi request phải có cùng số mẫu |
| Profile có nhánh không thấy trong trace | Background work, runtime, instrumentation và phạm vi | Tạo span cho mọi frame để làm hai hình giống nhau |
| Dữ liệu đến không cùng lúc | Chu kỳ thu/gửi, trạng thái vận chuyển và khoảng thời gian | Đổi tag ngay khi dữ liệu chưa đến |

Bảng giúp chọn câu hỏi tiếp theo, không phải danh sách nguyên nhân chắc chắn. Ghi lại bằng chứng trước và sau mỗi thay đổi để tránh nhiều sửa đổi cùng lúc làm mất khả năng xác định nguyên nhân.

## 20. Bài thực hành kiểm chứng định danh và liên kết

Dùng một service thử nghiệm với dữ liệu giả. Chọn hai version có hành vi khác nhau một cách nhỏ, kiểm soát được. Mỗi version phải có định danh artifact rõ và cùng quy ước service/env.

Thực hiện các bước:

1. Chạy version A, tạo một số request có đường xử lý biết trước.
2. Xác nhận span và profile nhận được cùng service/env/version dự kiến.
3. Ghi lại khoảng thời gian, loại profile và process đang xem.
4. Đi từ một trace tới profile theo association được hỗ trợ, hoặc đối chiếu metadata nếu chưa có.
5. Ghi rõ phạm vi liên kết và điều chưa thể quy thuộc cho request.
6. Chạy version B với workload tương đương và lặp lại.
7. Khi hai version cùng tồn tại, lọc riêng rồi kiểm tra tổng hợp có làm thay đổi kết luận không.
8. Tạo một công việc nền nhỏ để nhận ra profile process có thể chứa việc ngoài request.

Không cần tạo tải lớn để đạt mục tiêu. Mục tiêu là chứng minh định danh và ranh giới phân tích rõ ràng. Nếu không có kiểu association mong muốn trong runtime, ghi nhận giới hạn thay vì coi bài thực hành thất bại hoàn toàn.

Kết quả nên có bằng chứng nhận thực tế, không chỉ ảnh cấu hình mong muốn. Một trường version xuất hiện trong manifest chưa chứng minh profile đã mang version đó.

## 21. Quản lý tag, quyền truy cập và chi phí

Service cần ổn định theo ứng dụng; version thay đổi theo bản triển khai. Tránh biến chúng thành định danh theo từng request. Các chiều có quá nhiều giá trị không cần thiết làm khó tìm kiếm và có thể gây cardinality lớn ở các tín hiệu được tổng hợp.

Trace ID và span ID là định danh của hoạt động, khác với tag nhóm workload. Nếu hệ thống có cơ chế liên kết chính thức, dùng cơ chế đó thay vì tự thêm các ID vào mọi metric hoặc profile label.

Thông tin profile có thể chứa tên lớp, method, thư viện và metadata ứng dụng. Chọn quyền truy cập, phạm vi dữ liệu và thời gian lưu phù hợp. Không đưa secret, body, token hoặc dữ liệu cá nhân vào nhãn để tiện tìm kiếm.

Khi mở rộng profiling hoặc tăng thu thập traces để cải thiện điều tra, theo dõi cả overhead và lượng sử dụng sản phẩm. Không suy ra chi phí chỉ từ số liên kết hoặc số flame graph. Cần đối chiếu cấu hình thu thập, phạm vi workload và cách tính đang áp dụng cho tổ chức.

Mục tiêu là có đủ dữ liệu để trả lời câu hỏi vận hành với phạm vi rõ. Thu nhiều dữ liệu nhưng định danh sai thường khó sử dụng hơn một phạm vi nhỏ đã được kiểm chứng.

## 22. Mẫu ghi nhận một lần điều tra

```text
Triệu chứng và mục tiêu:
Service / env:
Version và artifact đã xác nhận:
Khoảng thời gian:

APM:
Trace hoặc nhóm request:
Span/service đang cần giải thích:
Version của span đó:
Latency/dependency quan trọng:

Profile:
Loại profile và đơn vị:
Service/env/version thực tế:
Process/instance hoặc bộ lọc bổ sung:
Cửa sổ profile:
Hotspot/call path:

Mức liên hệ:
Đối chiếu tag/thời gian hay association được hỗ trợ:
Phạm vi dữ liệu được quy thuộc:
Background work hoặc dữ liệu khác có thể lẫn:

Đối chiếu metrics/logs:
Sampling/retention hoặc khoảng thiếu dữ liệu:
Giả thuyết:
Phép kiểm chứng:
Kết quả và giới hạn:
```

Mẫu làm rõ “profile này liên quan đến trace này” theo nghĩa nào. Người khác có thể đánh giá bằng chứng mà không cần đoán bạn đã lọc những gì.

## 23. Câu hỏi tự kiểm tra

1. Cùng service/env/version và cùng phút có đủ quy toàn bộ profile cho một request không?
2. Vì sao service name không nên thay đổi theo pod hoặc mỗi lần restart?
3. Nếu spans có version đúng mà profiles thiếu version, cần kiểm tra những nguồn nào?
4. Trong trace qua ba service, version của root span có đại diện cho cả ba không?
5. Một database client span có bảo đảm profiler JVM đang đo tài nguyên database server không?
6. Một trace dài nhưng có ít mẫu CPU liên quan có thể được giải thích như thế nào?
7. Vì sao có profile không bảo đảm trace của mọi request còn được tìm thấy?
8. Khi đi từ profile đến APM, bạn sẽ nhận ra công việc nền bằng cách nào?
9. Cần giữ điều kiện gì khi so sánh hai version trong đợt canary?
10. Nếu profile mở từ trace có cửa sổ rộng hơn trace, kết luận nào cần thận trọng?
11. Vì sao không nên chép trace ID vào mọi metric tag để tự xây liên kết?
12. Bằng chứng nào xác nhận metadata đã tới dữ liệu thực tế, thay vì chỉ tồn tại trong cấu hình mong muốn?

Hãy bắt đầu mỗi lần điều tra bằng đúng service, env, version và thời gian, rồi xác định mức liên hệ giữa profile với hoạt động APM. Liên kết có giá trị khi bạn biết phần dữ liệu nào hỗ trợ giả thuyết, phần nào thuộc workload khác và phép kiểm chứng nào có thể xác nhận kết luận.

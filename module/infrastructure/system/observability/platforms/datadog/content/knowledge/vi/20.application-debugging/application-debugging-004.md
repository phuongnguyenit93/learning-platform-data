# Dynamic Instrumentation và điều kiện bật tính năng

## 1. Mục tiêu học tập

Có những lỗi chỉ xuất hiện trong một nhánh ít gặp, với một tổ hợp trạng thái mà logs hiện tại chưa ghi lại. Thêm log vào code rồi build và deploy có thể mất thời gian. Dynamic Instrumentation giúp đặt điểm quan sát vào ứng dụng đang chạy, theo khả năng của runtime và công cụ, để bổ sung dữ liệu phục vụ một câu hỏi điều tra cụ thể.

Điều kiện quan trọng là ứng dụng đã có các thành phần và cấu hình cần thiết. Một biến bật tính năng chưa chứng minh probe đã hoạt động; một probe được tạo trong giao diện cũng chưa chứng minh code đã đi qua vị trí đó hoặc dữ liệu đã tới nơi xem.

Sau bài này, bạn có thể:

- Giải thích Dynamic Instrumentation bổ sung gì cho logs, APM và profiling.
- Phân biệt bật capability, nhận cấu hình, cài probe, kích hoạt probe và nhận dữ liệu.
- Kiểm tra điều kiện runtime, tracer, Remote Configuration, định danh và đường truyền.
- Chọn vị trí, điều kiện và phạm vi capture phù hợp với giả thuyết điều tra.
- Quản lý dữ liệu được thu cùng overhead và vòng đời của probe.
- Nhận ra các nguyên nhân probe không có dữ liệu mà không thay đổi cấu hình một cách mù quáng.

Khả năng của Dynamic Instrumentation thay đổi theo ngôn ngữ, runtime, phiên bản tracer/Agent và loại probe. Cần đối chiếu yêu cầu tương thích cùng quyền sử dụng của môi trường thực tế; không dùng một số phiên bản tối thiểu cố định cho mọi trường hợp.

## 2. Dynamic Instrumentation giải quyết câu hỏi nào?

Giả sử một API đôi khi trả fallback dù dependency không có lỗi rõ trong trace. Bạn muốn biết ở một phương thức cụ thể:

```text
Nhánh xử lý nào đã được chọn?
Số lần thử hiện tại là bao nhiêu?
Ngân sách thời gian còn lại có giá trị nào?
Exception hoặc trạng thái tại điểm quan sát là gì?
```

Một điểm quan sát động có thể bổ sung dữ liệu tại vị trí cần xem, với loại thu thập được runtime hỗ trợ. Tùy khả năng sản phẩm, probe có thể phục vụ ghi thông tin, đo hoặc bổ sung quan sát khác. Không mặc định mọi kiểu probe có cùng dữ liệu và vòng đời.

Điểm khác biệt với sửa code là bạn có thể điều chỉnh quan sát trên tiến trình đã chuẩn bị sẵn, không cần phát hành lại ứng dụng chỉ để thêm điểm đó. Nhưng việc cài hoặc nâng tracer, bật cấu hình khởi động và đáp ứng điều kiện ban đầu vẫn có thể cần restart hoặc deploy.

Dynamic Instrumentation không phải cơ chế tùy ý thay đổi logic nghiệp vụ. Nó cũng không nên được hiểu là debugger truyền thống dừng toàn bộ ứng dụng ở breakpoint. Tuy không chủ đích dừng luồng xử lý để người dùng thao tác từng bước, việc quan sát vẫn có chi phí và giới hạn.

## 3. Đặt Dynamic Instrumentation cạnh các tín hiệu khác

| Công cụ hoặc tín hiệu | Câu hỏi chính | Khi nào cần thêm điểm quan sát động? |
|---|---|---|
| Metrics | Tải, lỗi, latency và tài nguyên thay đổi thế nào? | Khi cần hiểu trạng thái code phía sau một thay đổi |
| APM traces | Luồng xử lý và dependency nào liên quan? | Khi một span còn thiếu bối cảnh của một nhánh cụ thể |
| Logs có sẵn | Ứng dụng đã ghi sự kiện gì? | Khi thông tin cần thiết chưa được ghi tại đúng điểm |
| Continuous Profiler | Stack nào gắn với tài nguyên theo loại profile? | Khi cần giá trị hoặc trạng thái cụ thể mà profile không đo |
| Dynamic Instrumentation | Điều gì được quan sát tại điểm code đã chọn? | Khi có giả thuyết rõ và có thể thu dữ liệu phạm vi hẹp |

Không dùng probe để thay thế mọi logs lâu dài. Nếu một thông tin cần cho vận hành thường xuyên, có thể cần đưa nó vào instrumentation hoặc code chính thức sau khi hiểu vấn đề.

Cũng không đặt probe khắp nơi để tìm nguyên nhân một cách ngẫu nhiên. Dùng metrics và traces để thu hẹp service, version, thời điểm và công đoạn trước.

## 4. Các lớp điều kiện cần kiểm tra

Có thể chia điều kiện bật và sử dụng thành bốn lớp:

1. **Tổ chức và quyền:** tính năng khả dụng, người dùng có quyền phù hợp, phạm vi dữ liệu được quản lý.
2. **Nền tảng thu thập:** tracer/Agent, đường mạng, cấu hình từ xa và gửi dữ liệu đáp ứng yêu cầu.
3. **Tiến trình ứng dụng:** runtime tương thích, thành phần cần thiết được nạp, cấu hình bật có hiệu lực và metadata đúng.
4. **Probe cùng workload:** mục tiêu tồn tại trong artifact, probe được cài, code đi qua và điều kiện capture được đáp ứng.

Một lớp đúng không tự làm các lớp còn lại đúng. Ví dụ APM hoạt động chứng minh một phần đường telemetry, nhưng chưa đủ bảo đảm Remote Configuration hoặc Dynamic Instrumentation của process đó đã sẵn sàng.

Trước khi sửa, xác định mình đang kiểm tra lớp nào. Điều này giúp tránh đổi version hoặc metadata khi nguyên nhân thật là code chưa chạy tới vị trí probe.

## 5. Điều kiện runtime và tracer

Ghi lại tối thiểu:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Ngôn ngữ và runtime | Có được hỗ trợ cho tính năng và loại probe cần dùng không? |
| Phiên bản runtime | Có nằm trong phạm vi tương thích của triển khai không? |
| Tracer hoặc thư viện liên quan | Phiên bản nào thực sự được nạp vào process? |
| Cách khởi động | Thành phần instrumentation được nạp đúng lúc và đúng process chưa? |
| Agent hoặc đường kết nối | Có đáp ứng yêu cầu của cấu hình đang sử dụng không? |
| Framework và đóng gói | Có ảnh hưởng tới việc tìm class, method hoặc source location không? |
| Artifact | Có đúng code/version mà bạn đang nhìn không? |

Với Java, cần quan tâm JVM đang chạy artifact nào và Java tracer được nạp thực tế ra sao. Có file tracer trong container không chứng minh JVM đã dùng file đó. Một lệnh khởi động hoặc script wrapper khác có thể làm cấu hình mong muốn không tới process.

Không mặc định một integration tracing hỗ trợ framework đồng nghĩa mọi vị trí trong framework đều có thể đặt mọi loại probe. Class loading, runtime-generated code, tối ưu hóa hoặc giới hạn của loại probe có thể làm mục tiêu không phù hợp.

Khi có nhiều process trong một workload, xác nhận đúng process phục vụ request cần điều tra. Một sidecar hoặc process quản trị hoạt động bình thường không chứng minh process ứng dụng đã có capability.

## 6. Remote Configuration là đường điều khiển

Dynamic Instrumentation cần một cơ chế chuyển cấu hình điểm quan sát tới ứng dụng đang chạy theo thiết kế triển khai. Với cấu hình sử dụng Remote Configuration, phải kiểm tra toàn bộ đường nhận và áp dụng cấu hình, không chỉ đường gửi APM spans.

```mermaid
flowchart LR
    U[Người vận hành tạo cấu hình probe] --> C[Hệ thống cấu hình]
    C --> R[Đường Remote Configuration được hỗ trợ]
    R --> A[Thành phần instrumentation trong ứng dụng]
    A --> P[Probe được áp dụng tại mục tiêu]
    P --> T[Dữ liệu quan sát]
    T --> V[Nơi xem và điều tra]
```

Sơ đồ ở mức khái niệm; Agent, endpoint và đường vận chuyển cụ thể phụ thuộc môi trường. Không suy ra tất cả dữ liệu đều dùng cùng một endpoint hoặc một cơ chế gửi giống spans.

Các câu hỏi thực tế gồm:

- Cấu hình từ xa có được bật ở những thành phần cần thiết không?
- Có đúng organization, site và môi trường không?
- Proxy, TLS, firewall và routing có cho phép các kết nối cần thiết không?
- Thành phần trung gian có đủ phiên bản và cấu hình không?
- Process có nhận và báo trạng thái áp dụng probe không?

Không đưa API key hoặc token vào logs để kiểm tra kết nối. Dùng trạng thái và thông tin chẩn đoán được phép, chỉ chia sẻ các trường cần cho vấn đề.

## 7. Đường dữ liệu quan sát là một điều kiện riêng

Nhận probe thành công chưa chứng minh dữ liệu capture đã tới backend. Sau khi code chạy, dữ liệu có thể còn qua buffer, giới hạn, bước xử lý hoặc đường vận chuyển riêng.

Vì vậy hãy tách:

```text
Đường điều khiển: cấu hình probe tới ứng dụng.
Đường dữ liệu: thông tin quan sát từ ứng dụng tới nơi truy vấn.
```

Nếu đường điều khiển hỏng, probe có thể không được áp dụng. Nếu đường dữ liệu hỏng, probe có thể đã hit nhưng bạn chưa nhìn thấy dữ liệu. Hai tình huống cần bằng chứng và hướng xử lý khác nhau.

Cũng cần kiểm tra độ trễ thu/gửi, khoảng thời gian tìm kiếm và quyền xem dữ liệu. Mở rộng time range có thể giúp tìm dữ liệu đến trễ, nhưng không nên dùng nó thay cho kiểm tra lỗi vận chuyển.

## 8. Định danh phải trỏ đúng workload

Dùng `service`, `env`, `version` nhất quán để chọn ứng dụng và đối chiếu với traces/logs. Ví dụ cấu hình định danh cho một triển khai Java hỗ trợ các biến tương ứng:

```text
DD_SERVICE=checkout-api
DD_ENV=staging
DD_VERSION=checkout-42
DD_DYNAMIC_INSTRUMENTATION_ENABLED=true
```

Đây là ví dụ một phần cấu hình, không phải lệnh bật hoàn chỉnh cho mọi môi trường. Cần xác nhận runtime/tracer hỗ trợ biến, thứ tự ưu tiên cấu hình và các điều kiện còn lại. Một số thay đổi cấu hình ban đầu có thể cần restart theo cách triển khai.

Không có API key trong ví dụ ứng dụng. Vị trí quản lý thông tin xác thực và cấu hình Agent phải theo kiến trúc đang dùng, không sao chép secret vào code hoặc thông điệp probe.

Trong rollout, cùng service có thể có nhiều version. Nếu vị trí code chỉ tồn tại ở checkout-42 nhưng probe nhắm cả checkout-41, trạng thái và dữ liệu giữa các instance có thể khác. Chọn phạm vi hẹp trước khi mở rộng.

Version phải khớp artifact thật. Một tag version mới trên process chạy code cũ có thể khiến bạn đặt probe theo source không tồn tại.

## 9. Quyền sử dụng và quyền xem dữ liệu

Tạo điểm quan sát và đọc dữ liệu mà điểm đó thu là hai năng lực có thể cần quản lý riêng. Người dùng cần quyền phù hợp với thao tác và phạm vi service mà họ phụ trách.

Các việc cần xác nhận trong tổ chức:

- Ai được tạo, sửa, bật và vô hiệu hóa probe?
- Ai được đọc dữ liệu quan sát?
- Môi trường hoặc service nào được phép sử dụng?
- Dữ liệu được lưu và truy cập theo chính sách nào?
- Có theo dõi thay đổi cấu hình và người chịu trách nhiệm không?

Tên role, permission và gói sản phẩm phải theo cấu hình Datadog đang áp dụng. Không nên dựa vào tên một role ở tổ chức khác để kết luận người dùng hiện tại có quyền.

Một probe có thể làm lộ trạng thái mà logs thông thường chưa ghi. Vì vậy, quyền xem log hiện tại không tự giải thích toàn bộ phạm vi dữ liệu mới sẽ được thu. Xác định dữ liệu cần thiết trước khi chọn capture rộng.

## 10. Source, symbol và vị trí code

Một probe theo method hoặc theo vị trí source cần ánh xạ được tới code thực sự chạy. Điều cần kiểm tra phụ thuộc runtime và loại probe:

```text
Tên class/module có đúng không?
Method có overload hoặc chữ ký cần phân biệt không?
Line number có thuộc đúng artifact/version không?
Class đã được load hoặc mục tiêu có sẵn theo cơ chế hỗ trợ chưa?
Thông tin debug/symbol cần thiết có được giữ không?
Code có được sinh, đổi tên, tối ưu hoặc đóng gói khác không?
```

Source trong nhánh hiện tại của repository có thể khác code production. Một số dòng ở version mới có thể không tồn tại ở version cũ. Dùng artifact và thông tin build để chọn đúng vị trí.

Có symbol hoặc line mapping không bảo đảm mọi biến cục bộ đều có thể đọc ở mọi điểm. Tối ưu hóa, phạm vi biến và giới hạn capture có thể ảnh hưởng dữ liệu sẵn có. Nếu thiếu một biến, đừng lập tức suy ra probe không chạy.

Nếu dùng probe theo method, kiểm tra method được gọi ở đường xử lý mong muốn. Một wrapper hoặc proxy có thể làm bạn nhìn nhầm lớp ngoài trong khi logic thật nằm ở chỗ khác.

## 11. Chọn probe từ một giả thuyết

Ví dụ câu hỏi tốt:

> Trong version checkout-42, nhánh fallback có được chọn vì ngân sách thời gian còn lại đã hết trước khi gọi inventory không?

Câu hỏi này gợi ý dữ liệu tối thiểu:

- Version và thao tác.
- Mã nhánh xử lý ổn định.
- Ngân sách thời gian hoặc trạng thái quyết định nếu biến đó sẵn có.
- Số lần thử nếu cần.

Không cần thu toàn bộ request body, đối tượng người dùng hoặc mọi field của đơn hàng để trả lời câu hỏi đó.

Một kế hoạch probe nên nêu:

```text
Vị trí:
Phạm vi service/env/version:
Điều kiện quan sát:
Dữ liệu cần thu:
Giới hạn tần suất hoặc lượng dữ liệu:
Thời gian dự kiến sử dụng:
Dấu hiệu đủ để trả lời câu hỏi:
Cách vô hiệu hóa và người chịu trách nhiệm:
```

Nếu chưa nêu được điều gì sẽ xác nhận hoặc bác bỏ giả thuyết, hãy tiếp tục thu hẹp bằng traces và metrics trước khi tạo probe.

## 12. Điều kiện, giới hạn thu và chi phí không phải một thứ

Một probe có thể có điều kiện chỉ thu khi trạng thái phù hợp và có giới hạn tần suất hoặc lượng dữ liệu theo khả năng sản phẩm. Cần hiểu các cơ chế này áp dụng ở bước nào.

Phân biệt:

- Code đi qua điểm probe bao nhiêu lần.
- Điều kiện được đánh giá bao nhiêu lần.
- Bao nhiêu lần được phép capture.
- Bao nhiêu bản ghi được xếp hàng và gửi.
- Bao nhiêu bản ghi cuối cùng truy vấn được.

Giới hạn số bản ghi không có nghĩa overhead bằng không ở những lần không ghi. Probe có thể vẫn phải kiểm tra điều kiện hoặc làm công việc khác trước khi quyết định bỏ capture, tùy implementation.

Đừng dùng một biểu thức phức tạp trên đường nóng chỉ vì kết quả chỉ ghi ít lần. Dùng ngôn ngữ biểu thức và thao tác được hỗ trợ, tránh giả định có thể gọi tùy ý mọi phương thức hoặc thực thi mã nghiệp vụ trong probe.

Nếu môi trường có TTL hoặc cơ chế tự hết hạn, xác nhận nó thực sự áp dụng cho loại probe đó. Không mặc định mọi probe sẽ tự biến mất sau một thời gian cố định.

## 13. Capture tối thiểu và giới hạn đối tượng

Dữ liệu tại runtime có thể rất lớn hoặc nhạy cảm. Một object graph có thể dẫn tới request, session, token, payload hoặc nhiều collection. Chọn giới hạn capture phù hợp với câu hỏi và khả năng công cụ.

Các chiều cần kiểm soát nếu được hỗ trợ:

| Chiều | Vì sao cần giới hạn |
|---|---|
| Độ sâu đối tượng | Tránh đi quá xa khỏi trạng thái cần điều tra |
| Số phần tử collection | Tránh thu toàn bộ danh sách lớn |
| Độ dài chuỗi | Giảm payload và rủi ro ghi dữ liệu không cần thiết |
| Trường/biến thu thập | Chỉ lấy giá trị cần trả lời giả thuyết |
| Tần suất | Tránh tạo lượng dữ liệu lớn trên đường nóng |
| Thời gian hoạt động | Giữ probe đúng vòng đời điều tra |

Tên và phạm vi các thiết lập cụ thể cần theo runtime. Không coi mọi giới hạn là luôn có sẵn hoặc là bảo đảm tuyệt đối rằng không dữ liệu nhạy cảm nào có thể đi ra.

Trước hết dùng dữ liệu giả trong staging để xem một bản ghi thực tế gồm những gì. Kiểm tra cả message, metadata, stack và object được thu, không chỉ các biến đã chọn trong giao diện.

## 14. Từ probe được tạo tới dữ liệu nhìn thấy

Một mô hình trạng thái hữu ích để chẩn đoán là:

```text
Đã khai báo
    → cấu hình hợp lệ
    → được phân phối
    → process nhận
    → mục tiêu được cài instrumentation
    → code đi qua
    → điều kiện và giới hạn cho phép capture
    → dữ liệu được gửi
    → dữ liệu hiển thị trong phạm vi truy vấn
```

Đây là mô hình tư duy, không phải danh sách nhãn trạng thái chính xác trên mọi giao diện Datadog.

Nếu probe đang chờ mục tiêu hoặc class được load theo cơ chế hỗ trợ, chưa chắc là lỗi vĩnh viễn. Nếu code không đi qua vị trí đó trong workload thử nghiệm, việc không có bản ghi có thể đúng.

Ngược lại, trạng thái “đã tạo” chỉ chứng minh cấu hình tồn tại ở phía điều khiển. Cần trạng thái process và dữ liệu thực tế để xác nhận điều tra đã có bằng chứng.

Không sửa nhiều lớp cùng lúc. Xác định bước cuối đã có bằng chứng rồi kiểm tra bước kế tiếp; cách này thường rõ hơn việc liên tục tắt/bật toàn bộ tính năng.

## 15. Liên kết với trace và bối cảnh bất đồng bộ

Dữ liệu quan sát động có thể được liên kết với APM hoặc logs theo khả năng runtime và cấu hình. Nếu điểm quan sát chạy khi context tracing phù hợp đang active, integration có thể cung cấp liên hệ hữu ích để đi tới lần xử lý liên quan.

Nhưng không nên giả định mọi capture đều có trace ID:

- Code có thể là công việc nền không có entry span.
- Context có thể chưa được tiếp nối qua Executor hoặc reactive boundary.
- Loại probe hoặc integration có thể không cung cấp liên kết như kỳ vọng.
- Trace có thể không còn tìm được theo chính sách thu thập hoặc lưu giữ.

Không có trace liên kết không tự chứng minh probe sai. Trước hết kiểm tra code path và trạng thái capture. Ngược lại, cùng service và cùng thời gian không đủ để gán một snapshot cho một request cụ thể.

Không gắn trace ID thủ công từ request trước vào biến toàn cục để “sửa” correlation. Context phải theo đúng lần thực thi và được cleanup khi worker tái sử dụng.

## 16. Đánh giá overhead theo workload

Ngay cả khi không deploy lại code, instrumentation vẫn tác động vào tiến trình. Mức ảnh hưởng phụ thuộc vị trí probe, tần suất hit, điều kiện, dữ liệu capture, serialization, buffering và môi trường.

Theo dõi trước và sau:

- Latency cùng tail latency của đường xử lý liên quan.
- Lỗi, timeout và kết quả nghiệp vụ.
- CPU, bộ nhớ, allocation và GC.
- Throughput cùng queue/pool nếu workload dùng chúng.
- Lượng dữ liệu quan sát, độ trễ gửi và các lỗi thu thập.

Dùng cùng nhóm workload để so sánh. CPU tăng đồng thời traffic tăng không đủ quy cho probe; nhưng cũng không nên bỏ qua dấu hiệu hồi quy chỉ vì công cụ được thiết kế để sử dụng trong vận hành.

Bắt đầu với một mục tiêu hẹp và lượng dữ liệu nhỏ. Nếu cần mở rộng, làm theo câu hỏi mới và đo tác động. Không dùng một tỷ lệ overhead được thấy ở ứng dụng khác làm bảo đảm cho ứng dụng hiện tại.

## 17. Vòng đời vô hiệu hóa và dọn probe

Một probe nên có người chịu trách nhiệm và điều kiện kết thúc. Sau khi trả lời câu hỏi, vô hiệu hóa hoặc xóa theo cơ chế được hỗ trợ và kiểm tra trạng thái áp dụng tới các process liên quan.

Phân biệt:

```text
Đã yêu cầu vô hiệu hóa.
Process đã nhận và áp dụng thay đổi.
Không còn capture mới theo điều kiện kiểm chứng.
Dữ liệu đã gửi trước đó vẫn theo chính sách lưu giữ.
```

Có thể có độ trễ truyền cấu hình hoặc dữ liệu đang nằm trong buffer. Vì vậy, một bản ghi xuất hiện sau thao tác tắt cần được đọc timestamp và nguồn, không lập tức kết luận probe vẫn đang thu tại thời điểm hiện tại.

Xóa probe không tự xóa toàn bộ dữ liệu đã được lưu. Quản lý dữ liệu lịch sử là việc riêng theo khả năng sản phẩm và chính sách tổ chức.

Nếu thông tin cần giữ lâu dài, chuyển phát hiện thành thay đổi code hoặc instrumentation chính thức có kiểm soát. Probe tạm thời không nên trở thành một dependency âm thầm của quy trình vận hành.

## 18. Bảng điều tra khi chưa có dữ liệu

| Hiện tượng | Lớp cần kiểm tra trước |
|---|---|
| Không thấy tính năng hoặc không tạo được probe | Khả dụng sản phẩm, quyền và phạm vi tổ chức |
| Có APM nhưng process không nhận probe | Capability của runtime/tracer, cấu hình từ xa và đường điều khiển |
| Probe nhắm sai ứng dụng | Service/env/version và process thật |
| Không tìm thấy class/method/line | Artifact, source mapping, tên mục tiêu và giới hạn runtime |
| Probe được cài nhưng không có capture | Workload có đi qua không, điều kiện và giới hạn thu |
| Có capture nhưng thiếu biến | Phạm vi biến, tối ưu hóa, symbol và cấu hình capture |
| Có dấu hiệu hit nhưng chưa thấy dữ liệu | Đường gửi, buffer, giới hạn, thời gian truy vấn và quyền xem |
| Chỉ một số instance hoạt động | Rollout, version tracer, cấu hình hoặc artifact không đồng nhất |
| Dữ liệu không nối trace | Context tại vị trí chạy và khả năng association |
| Latency hoặc GC tăng sau probe | Tần suất hit, biểu thức, lượng capture và tải thực tế |

Không dùng một trạng thái chung như “Agent healthy” để thay thế mọi kiểm tra. Agent khỏe là bằng chứng có ích nhưng không mô tả đầy đủ vị trí code, điều kiện capture hoặc quyền truy vấn của người dùng.

## 19. Tình huống: biến bật đúng nhưng probe chưa active

Một service Java ở staging có cấu hình bật Dynamic Instrumentation. APM spans vẫn gửi bình thường. Người vận hành tạo probe ở một method mới nhưng không nhận dữ liệu.

Kiểm tra có thứ tự cho thấy:

1. Metadata service/env đúng nhưng version trên một số instance vẫn là checkout-41.
2. Method chỉ tồn tại ở checkout-42.
3. Các request thử chủ yếu đi vào instance cũ.
4. Một instance mới có mục tiêu đúng nhưng chưa nhận được cấu hình từ xa do cấu hình kết nối khác.

Có hai điều kiện chưa đáp ứng: workload chưa tới code phù hợp và đường điều khiển chưa đồng nhất. Chỉ đổi biến bật tính năng thêm lần nữa không giải quyết được.

Sau khi chọn đúng version, xác nhận phân phối cấu hình và gửi request có kiểm soát tới đường xử lý, dữ liệu mới bắt đầu có ý nghĩa. Kết luận phải ghi rõ instance và phạm vi đã kiểm chứng, tránh suy ra toàn bộ fleet đều sẵn sàng từ một bản ghi.

## 20. Tình huống: probe có dữ liệu nhưng chưa trả lời câu hỏi

Một probe thu toàn bộ object ở đầu phương thức xác nhận đơn hàng. Dữ liệu rất lớn, khó đọc, nhưng vẫn không cho biết vì sao nhánh fallback được chọn vì quyết định xảy ra ở một đoạn sau.

Cách cải thiện:

- Chuyển điểm quan sát tới ranh giới quyết định phù hợp.
- Chỉ thu mã nhánh, số lần thử và trạng thái ngân sách thời gian nếu có sẵn.
- Giới hạn phạm vi version và điều kiện để tập trung trường hợp cần xem.
- Đối chiếu với trace của dependency cùng kết quả request.
- Kiểm tra overhead và dừng probe khi đã có đủ bằng chứng.

Thu nhiều dữ liệu hơn không tự làm chẩn đoán tốt hơn. Một capture nhỏ đúng vị trí thường dễ kiểm chứng hơn một object graph lớn thiếu quan hệ với giả thuyết.

## 21. Bài thực hành bật capability và kiểm chứng probe

Dùng môi trường lab, dữ liệu giả và một phương thức đơn giản đã biết đường gọi. Giữ giới hạn tải nhỏ để mục tiêu là kiểm tra cơ chế, không phải thử sức chịu tải.

Thực hiện:

1. Ghi runtime, tracer, Agent hoặc đường kết nối, artifact và metadata.
2. Xác nhận tính năng cùng loại probe được hỗ trợ trong tổ hợp đó.
3. Áp dụng cấu hình bật theo cơ chế triển khai và kiểm chứng ở process.
4. Xác nhận đường cấu hình từ xa cùng đường dữ liệu.
5. Tạo một probe hẹp tại method hoặc vị trí hợp lệ, chỉ thu giá trị giả cần thiết.
6. Gửi một số lần gọi bình thường và một trường hợp thỏa điều kiện capture.
7. Kiểm tra trạng thái áp dụng, bản ghi nhận được và các trường thực tế.
8. So sánh một số chỉ số ứng dụng trước/sau trong cùng workload nhỏ.
9. Vô hiệu hóa probe, xác nhận thay đổi tới process và không còn capture mới theo cách kiểm tra phù hợp.

Ghi riêng từng kết quả:

```text
Capability có hiệu lực:
Cấu hình probe được process nhận:
Mục tiêu được cài:
Code đã đi qua:
Điều kiện/giới hạn cho phép thu:
Dữ liệu tới nơi xem:
Dữ liệu đủ trả lời câu hỏi:
Probe đã được dọn:
```

Nếu dừng ở một bước, ghi bằng chứng và điều kiện còn thiếu. Không đánh dấu mọi bước thành công chỉ vì giao diện cho tạo probe.

## 22. Mẫu kế hoạch quan sát động

```text
Câu hỏi và giả thuyết:
Service / env / version:
Artifact và source tương ứng:
Runtime / tracer / Agent hoặc đường kết nối:
Khả năng tương thích đã xác nhận:

Điều kiện nền:
Capability có hiệu lực:
Remote Configuration hoạt động:
Đường dữ liệu hoạt động:
Quyền thao tác / quyền đọc:

Probe:
Loại và vị trí:
Phạm vi instance/version:
Điều kiện:
Giá trị cần thu:
Giới hạn và thời gian sử dụng:
Dữ liệu cần tránh:

Kiểm chứng:
Cách tạo workload:
Bằng chứng apply/hit/capture/delivery:
Metrics đánh giá overhead:
Association với traces/logs:

Kết thúc:
Kết luận đã có:
Điều chưa chứng minh:
Cách vô hiệu hóa:
Người chịu trách nhiệm:
Thay đổi code chính thức có cần không:
```

Mẫu này gắn từng probe với một mục đích và vòng đời. Nó cũng giúp người khác tiếp tục điều tra mà không cần đoán vì sao điểm quan sát đang tồn tại.

## 23. Câu hỏi tự kiểm tra

1. Vì sao bật một biến cấu hình chưa đủ chứng minh Dynamic Instrumentation đang hoạt động?
2. APM gửi spans thành công có chứng minh Remote Configuration hoạt động không?
3. Đường điều khiển và đường dữ liệu khác nhau thế nào?
4. Trước khi đặt probe theo line, bạn cần xác nhận source và artifact ra sao?
5. Vì sao thiếu một biến trong capture chưa đủ kết luận probe không được hit?
6. Giới hạn số bản ghi có làm overhead ở mọi lần đi qua probe bằng không không?
7. Bạn sẽ chọn dữ liệu gì để kiểm tra một nhánh fallback mà không thu toàn bộ request?
8. Trong rollout nhiều version, những điều kiện nào có thể làm các instance báo trạng thái khác nhau?
9. Không có trace liên kết có những cách giải thích nào ngoài việc probe sai?
10. Cần đo gì để đánh giá ảnh hưởng của probe lên ứng dụng?
11. Vô hiệu hóa probe có đồng nghĩa xóa dữ liệu đã thu không?
12. Khi nào nên chuyển một phát hiện từ probe tạm thời thành instrumentation chính thức?

Hãy xem việc bật Dynamic Instrumentation là một chuỗi điều kiện có thể kiểm chứng: runtime sẵn sàng, cấu hình tới đúng process, mục tiêu được áp dụng, code thật sự chạy và dữ liệu hữu ích được nhận. Một probe tốt trả lời một câu hỏi rõ, thu vừa đủ thông tin và kết thúc khi đã hoàn thành mục đích.

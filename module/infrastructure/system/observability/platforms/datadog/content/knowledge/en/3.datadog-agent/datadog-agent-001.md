# Kiến trúc core Agent, Trace Agent, Process Agent và system-probe

“Đã cài Datadog Agent” không đồng nghĩa mọi loại dữ liệu đã được thu thập. Một máy có metrics CPU nhưng chưa có traces; một dịch vụ đã có APM nhưng chưa có dữ liệu tiến trình chi tiết; một tính năng quan sát mức hệ điều hành có thể cần thành phần và quyền riêng.

Datadog Agent nên được hiểu như một bộ thành phần phối hợp. Trong bài này, chúng ta tập trung vào **core Agent**, **Trace Agent**, **Process Agent** và **system-probe**: mỗi thành phần nhận dữ liệu gì, xử lý ở đâu và cần kiểm tra chặng nào khi dữ liệu không xuất hiện.

Mục tiêu là xây dựng nền tảng cho việc kết nối metrics, logs và APM traces, điều tra lỗi hoặc độ trễ, quản lý tag và kiểm soát chi phí thu thập. Cách đóng gói, mặc định bật tắt và chi tiết triển khai có thể khác theo phiên bản, hệ điều hành và môi trường. Các sơ đồ trong bài biểu diễn trách nhiệm chính, không thay thế cấu hình của một phiên bản cụ thể.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả vai trò của bốn thành phần và phân biệt chúng với instrumentation trong ứng dụng.
- Vẽ đường đi cơ bản của metrics, logs, traces và dữ liệu tiến trình.
- Giải thích vai trò đặc biệt của system-probe và nhu cầu quyền của nó.
- Phân biệt lỗi thu thập cục bộ với lỗi chuyển tiếp tới Datadog.
- Chọn thành phần cần kiểm tra đầu tiên theo loại dữ liệu bị thiếu.
- Đánh giá tác động của việc bật thêm khả năng thu thập.

Bạn nên hiểu tiến trình, cổng mạng và container ở mức cơ bản. Bài học không yêu cầu cài Agent hoặc bật các tính năng cần quyền cao.

## 2. Nhìn Agent như một bộ thành phần

Một triển khai Datadog Agent có thể gồm nhiều tiến trình hoặc thành phần logic. Không phải thành phần nào cũng hoạt động trong mọi triển khai.

```mermaid
flowchart LR
    H[Hạ tầng và integration] --> C[Core Agent]
    L[Logs đã cấu hình thu thập] --> C
    M[Metrics từ ứng dụng qua đầu vào phù hợp] --> C
    A[Ứng dụng có instrumentation] --> T[Trace Agent]
    O[Thông tin tiến trình / container] --> P[Process Agent]
    K[Telemetry mức hệ điều hành] --> S[system-probe]
    S -->|Dữ liệu cục bộ cho tính năng hỗ trợ| P
    C --> D[Datadog site và organization đích]
    T --> D
    P --> D
```

Sơ đồ minh họa một mô hình thường gặp. Một số đường thu thập và thành phần tiêu thụ dữ liệu của system-probe phụ thuộc tính năng, nền tảng và phiên bản. Không nên đọc sơ đồ như danh sách mọi tiến trình hoặc mọi đường kết nối nội bộ.

Điểm quan trọng là **không giả định toàn bộ traces và dữ liệu tiến trình luôn đi qua pipeline metrics của core Agent**. Các thành phần có trách nhiệm xử lý và chuyển tiếp riêng. Một luồng hoạt động chưa chứng minh mọi luồng còn lại đều hoạt động.

### Bảng trách nhiệm

| Thành phần | Trách nhiệm chính trong phạm vi bài | Nguồn dữ liệu tiêu biểu | Khi nào cần kiểm tra? |
| --- | --- | --- | --- |
| Core Agent | Thu thập metrics hạ tầng và integration, nhận metrics qua đầu vào hỗ trợ, vận hành pipeline logs khi được cấu hình | Hệ điều hành, integration check, DogStatsD, nguồn logs | Thiếu host metrics, integration metrics hoặc logs |
| Trace Agent | Nhận và xử lý dữ liệu tracing từ nguồn phù hợp, chuyển tiếp theo cấu hình APM | Thư viện instrumentation hoặc nguồn tracing được hỗ trợ | Có request nhưng không thấy traces hoặc dữ liệu APM mong đợi |
| Process Agent | Thu thập thông tin tiến trình và dữ liệu liên quan theo tính năng được bật | Hệ điều hành, tiến trình, container và nguồn bổ sung | Thiếu thông tin tiến trình hoặc dữ liệu liên quan |
| system-probe | Thu thập telemetry mức hệ điều hành cho các tính năng được hỗ trợ | Cơ chế hệ điều hành, bao gồm eBPF trên các luồng Linux phù hợp | Tính năng phụ thuộc probe không có dữ liệu hoặc probe không khởi động được |

## 3. Core Agent: metrics, integration và pipeline thu thập nền tảng

Core Agent là thành phần trung tâm trong nhiều triển khai quan sát hạ tầng. Nó chạy các tác vụ thu thập, nhận dữ liệu từ một số đầu vào và tổ chức chuyển tiếp dữ liệu tới Datadog.

### Thu thập theo chu kỳ

Một integration check có thể đọc thông tin từ hệ điều hành, gọi một endpoint của dịch vụ hoặc truy vấn một nguồn được cấu hình. Kết quả thường là metrics và các thông tin liên quan theo integration.

```text
Lịch thu thập
→ thực thi check
→ đọc hoặc nhận dữ liệu
→ gắn ngữ cảnh phù hợp
→ xử lý / tổng hợp theo pipeline
→ chuyển tiếp tới Datadog
```

Mỗi chặng có thể lỗi riêng. Một Agent đang chạy không đảm bảo check đã kết nối được cơ sở dữ liệu. Check kết nối được cũng chưa chứng minh metrics đã được gửi thành công ra ngoài.

### Nhận metrics ứng dụng qua DogStatsD

DogStatsD là một đầu vào thường gặp để ứng dụng gửi metrics tới Agent. Ví dụ, ứng dụng có thể phát số lượng công việc hoàn tất hoặc thời gian một thao tác thông qua client tương thích.

Cổng UDP 8125 là một giá trị thường gặp trong cấu hình DogStatsD; đầu vào thực tế có thể được cấu hình khác hoặc dùng cơ chế được hỗ trợ khác. Không dùng số cổng minh họa làm bằng chứng rằng một triển khai cụ thể đang lắng nghe tại đó.

Ứng dụng gửi một gói dữ liệu chưa đảm bảo metric đã đi hết pipeline. Cần kiểm tra tên metric, định dạng, đường kết nối, tag và việc chuyển tiếp.

### Thu thập logs cần được cấu hình

Pipeline logs không có nghĩa Agent tự đọc mọi file log trên máy. Cần xác định nguồn, quyền đọc, cách nhận diện dữ liệu và các quy tắc xử lý tương ứng.

Một số ví dụ lỗi:

- Đường dẫn file không khớp file ứng dụng thực sự ghi.
- Tài khoản chạy Agent không có quyền đọc.
- Log container không được phát theo nguồn mà cơ chế thu thập đang theo dõi.
- Bộ lọc loại bỏ bản ghi cần điều tra.

Vì vậy, có CPU metrics không chứng minh logs đã được bật và cấu hình đúng.

## 4. Trace Agent: điểm nhận và xử lý dữ liệu tracing

Trace Agent phục vụ luồng APM tracing. Trong một mô hình phổ biến, thư viện instrumentation trong ứng dụng tạo spans, gom dữ liệu và gửi tới Trace Agent. Trace Agent xử lý dữ liệu theo cấu hình rồi chuyển tiếp tới Datadog.

```text
Request thực tế
→ instrumentation tạo spans
→ thư viện gửi dữ liệu
→ Trace Agent nhận và xử lý
→ endpoint Datadog
→ truy vấn trong phạm vi dữ liệu còn sẵn
```

### Trace Agent không thay thế instrumentation

Nếu ứng dụng chưa tạo spans cho một thao tác, Trace Agent không tự biết toàn bộ cấu trúc bên trong đoạn mã đó chỉ vì nó chạy cùng máy.

Một trace có thể gồm các thao tác tự động được thư viện hỗ trợ và các span được bổ sung thủ công. Mức độ chi tiết phụ thuộc instrumentation, việc truyền ngữ cảnh và các chính sách thu thập.

Một số khả năng quan sát tự động có mô hình riêng. Không suy ra rằng mọi tính năng như vậy cho dữ liệu tương đương một ứng dụng đã instrument đầy đủ.

### Đường kết nối từ ứng dụng tới Trace Agent

Cổng TCP 8126 là một giá trị thường gặp cho đầu vào tracing. Triển khai cũng có thể dùng Unix domain socket hoặc cấu hình khác được hỗ trợ.

Khi thiếu traces, kiểm tra:

- Ứng dụng có tạo và gửi dữ liệu tracing không?
- Địa chỉ Agent ứng dụng sử dụng có đúng không?
- Đầu vào tracing có được bật và có thể truy cập từ ứng dụng không?
- Có giới hạn mạng, socket hoặc quyền truy cập không?
- Trace Agent có gửi tiếp được tới Datadog không?
- Dữ liệu có bị ảnh hưởng bởi sampling hoặc điều kiện giữ lại không?

Không thử sửa lỗi bằng cách mở đầu vào tracing ra mọi mạng một cách tùy tiện. Chọn phạm vi lắng nghe và kết nối theo topology thực tế cùng yêu cầu bảo vệ môi trường.

### Nhận dữ liệu không đồng nghĩa nhìn thấy mọi request

Trace Agent có nhận payload không chứng minh mọi request sẽ có thể được tìm lại. Instrumentation, sampling, xử lý và thời gian lưu ảnh hưởng đến tập dữ liệu quan sát được.

Khi một trace không xuất hiện, cần phân biệt thiếu dữ liệu ở nguồn, lỗi đường gửi và giới hạn của dữ liệu được giữ. Không mặc định quy mọi trường hợp cho một lỗi mạng.

## 5. Process Agent: góc nhìn tiến trình và ngữ cảnh thực thi

Process Agent thu thập dữ liệu tiến trình và dữ liệu liên quan theo cấu hình cùng tính năng sử dụng. Góc nhìn này giúp trả lời các câu hỏi như tiến trình nào đang chạy, mức sử dụng tài nguyên của tiến trình ra sao hoặc dữ liệu tiến trình liên hệ với container nào.

Nó bổ sung cho góc nhìn dịch vụ. Một dịch vụ có thể gồm nhiều tiến trình và instance; một tiến trình có thể xử lý nhiều request đồng thời.

### Tiến trình khác request

```text
Tiến trình:
Một đơn vị thực thi có vòng đời và tài nguyên của nó.

Request:
Một lần xử lý công việc, có thể đi qua nhiều tiến trình và dịch vụ.
```

Do đó, dữ liệu tiến trình không tự mô tả đầy đủ đường đi của một request. Muốn hiểu thao tác nào trong request chậm, thường cần traces và dữ liệu ứng dụng phù hợp.

Ngược lại, một trace chậm không tự chỉ rõ tiến trình đang chịu áp lực tài nguyên gì. Dữ liệu tiến trình có thể bổ sung ngữ cảnh để kiểm tra giả thuyết.

### Dữ liệu có điều kiện thu thập riêng

Không phải chỉ cần Process Agent tồn tại là mọi khả năng quan sát tiến trình đã được bật. Cần xác định tính năng, cấu hình và quyền truy cập dữ liệu hệ điều hành tương ứng.

Khi triển khai trong container, khả năng nhìn thấy tiến trình có thể bị ảnh hưởng bởi namespace, thông tin host được cung cấp và cách đóng gói. Cần kiểm tra phạm vi nhìn thấy thay vì giả định một container có toàn bộ góc nhìn của host.

Thông tin tiến trình hoặc dòng lệnh cũng có thể chứa dữ liệu nhạy cảm nếu ứng dụng truyền secret qua tham số. Cần đánh giá dữ liệu phát ra, xử lý che thông tin theo khả năng hỗ trợ và giới hạn quyền xem phù hợp.

## 6. system-probe: telemetry mức hệ điều hành cho các tính năng hỗ trợ

system-probe là một thành phần thu thập ở mức hệ điều hành, phục vụ các tính năng cần dữ liệu sâu hơn so với những phép đo thông thường. Trên các luồng Linux phù hợp, nó có thể sử dụng eBPF để quan sát hoạt động theo khả năng của hệ điều hành và tính năng đang bật.

Không nên đồng nhất system-probe với toàn bộ Agent hoặc coi nó là yêu cầu cho mọi loại dữ liệu. Nhiều metrics hạ tầng, logs và traces có thể sử dụng các đường thu thập không phụ thuộc vào việc bật system-probe.

### Vì sao cần tách thành phần này?

Thu thập ở mức hệ điều hành có thể cần quyền hoặc khả năng truy cập khác với việc đọc một file log hay nhận payload tracing. Việc tách trách nhiệm giúp quản lý phần thu thập đặc thù và phần tiêu thụ dữ liệu liên quan.

Trong một số luồng quan sát mạng, dữ liệu system-probe thu được được cung cấp cục bộ cho thành phần sử dụng, chẳng hạn Process Agent theo mô hình của tính năng. Cách giao tiếp và thành phần tiêu thụ cụ thể phụ thuộc phiên bản và triển khai.

Không coi system-probe là một endpoint công khai để ứng dụng gửi mọi telemetry, cũng không mặc định nó trực tiếp gửi mọi dữ liệu của hệ thống lên Datadog.

### Điều kiện cần kiểm tra trước khi bật

- Hệ điều hành và phiên bản có được tính năng hỗ trợ không?
- Kernel hoặc cơ chế hệ điều hành có đáp ứng yêu cầu không?
- Môi trường container có cung cấp các tài nguyên và khả năng cần thiết không?
- Quyền được cấp đã đúng mức cần thiết cho tính năng chưa?
- Thành phần sử dụng dữ liệu probe có được bật và kết nối đúng không?

Không bật chế độ đặc quyền rộng chỉ vì probe chưa hoạt động. Cần xác định yêu cầu của đúng tính năng và nền tảng, sau đó cấp phạm vi cần thiết theo mô hình triển khai.

### Probe không tự giải thích nguyên nhân ứng dụng

Dữ liệu mức hệ điều hành có thể giúp thấy dấu hiệu kết nối, hoạt động hoặc giới hạn liên quan. Để biết vì sao một thao tác nghiệp vụ chậm, vẫn cần đối chiếu với dịch vụ, request, logs và thay đổi liên quan.

Một quan sát mức thấp là bằng chứng bổ sung. Nó không thay thế ngữ cảnh nghiệp vụ hoặc tự chứng minh quan hệ nhân quả.

## 7. Ba ranh giới kết nối cần phân biệt

### Ranh giới A: nguồn tới thành phần thu thập

Ví dụ: ứng dụng gửi tracing tới Trace Agent, integration check đọc dữ liệu cơ sở dữ liệu, pipeline logs đọc file.

Lỗi thường liên quan địa chỉ, quyền đọc, cấu hình nguồn, định dạng hoặc khả năng truy cập trong môi trường triển khai.

### Ranh giới B: giao tiếp cục bộ giữa các thành phần

Ví dụ: thành phần sử dụng cần đọc dữ liệu từ system-probe qua cơ chế cục bộ được hỗ trợ.

Lỗi có thể liên quan socket, quyền, trạng thái thành phần hoặc cấu hình không khớp. Khả năng gửi ra Internet không chứng minh giao tiếp cục bộ này đang hoạt động.

### Ranh giới C: thành phần chuyển tiếp tới Datadog

Lỗi có thể liên quan site, API key, DNS, proxy, TLS, firewall hoặc endpoint ghi đè. Mỗi pipeline cần được kiểm tra theo cấu hình có hiệu lực.

```text
Nguồn đã tạo dữ liệu?
        ↓
Thành phần thu thập đã nhận?
        ↓
Xử lý cục bộ thành công?
        ↓
Chuyển tiếp tới đúng site và organization?
        ↓
Có thể tìm dữ liệu với quyền, thời gian và bộ lọc đúng?
```

Đây là chuỗi kiểm tra. Không bỏ qua các bước ở giữa chỉ vì tiến trình Agent đang chạy.

## 8. Host, container và ý nghĩa của localhost

Trên một host thông thường, ứng dụng và Agent có thể giao tiếp qua loopback nếu được cấu hình phù hợp. Trong container, `localhost` trỏ tới network namespace mà tiến trình đang sử dụng.

Nếu ứng dụng và Agent ở hai container có network namespace khác nhau, `localhost` của ứng dụng không tự trỏ tới Agent. Nếu các container chia sẻ network namespace, như các container trong cùng một Kubernetes pod, cách hiểu có thể khác.

Cần xác định mô hình thực tế:

| Mô hình | Điều cần làm rõ |
| --- | --- |
| Ứng dụng và Agent trên cùng host | Địa chỉ lắng nghe, cổng hoặc socket, quyền truy cập |
| Ứng dụng và Agent ở các container khác nhau | Mạng dùng chung hay tách biệt, tên hoặc địa chỉ kết nối, cấu hình đầu vào |
| Agent triển khai theo node | Ứng dụng tìm đúng Agent bằng cơ chế nào? |
| Dùng Unix domain socket | Socket có được cung cấp tới đúng container và có quyền phù hợp không? |

Không giải quyết mọi lỗi container bằng cách đổi địa chỉ thành `0.0.0.0` hoặc công khai cổng. Địa chỉ lắng nghe, địa chỉ kết nối và chính sách mạng là các quyết định khác nhau.

## 9. Kiểm tra trạng thái theo thành phần

Một số lệnh phổ biến trên triển khai Linux có thể hỗ trợ xem trạng thái và cấu hình integration:

```bash
sudo datadog-agent status
sudo datadog-agent configcheck
```

Đây là ví dụ cho môi trường phù hợp, không phải lệnh cần chạy trong bài. Cách gọi lệnh, quyền cần thiết và nơi xem kết quả khác nhau theo hệ điều hành, container hoặc công cụ triển khai. Nội dung output cũng có thể thay đổi theo phiên bản.

Khi đọc kết quả, tập trung vào ý nghĩa thay vì tìm một dòng cố định:

| Thành phần | Cần xác nhận | Nếu chưa đạt, kiểm tra tiếp |
| --- | --- | --- |
| Core Agent | Check cần thiết chạy được và có dữ liệu, pipeline chuyển tiếp hoạt động | Nguồn, quyền, cấu hình integration và kết nối ra ngoài |
| Pipeline logs | Nguồn được nhận diện, đọc được và xử lý theo cấu hình | Đường dẫn, quyền, định dạng, bộ lọc và luồng gửi |
| Trace Agent | Được bật theo nhu cầu, nhận dữ liệu và chuyển tiếp | Instrumentation, địa chỉ Agent, đầu vào, sampling và đích gửi |
| Process Agent | Tính năng cần dùng được bật và có dữ liệu đúng phạm vi | Quyền hệ điều hành, namespace, cấu hình và đích gửi |
| system-probe | Tính năng hỗ trợ khởi tạo được và dữ liệu tới thành phần sử dụng | Nền tảng, quyền, tài nguyên cần thiết và giao tiếp cục bộ |

Kết quả trạng thái hoặc log chẩn đoán có thể chứa thông tin hạ tầng, tên dịch vụ và cấu hình nhạy cảm. Kiểm tra và che dữ liệu không cần thiết trước khi chia sẻ; không đưa API key vào báo cáo lỗi.

## 10. Tình huống: host metrics có, traces không có

Một dịch vụ `checkout-api` đã chạy cùng môi trường có Agent. CPU và bộ nhớ xuất hiện trong Datadog nhưng không tìm thấy traces.

Không nên kết luận “Agent hoàn toàn bình thường nên lỗi do Datadog”. Dữ liệu hiện có chỉ xác nhận một phần đường metrics.

Một trình tự kiểm tra hợp lý:

1. Xác nhận organization, site, môi trường, dịch vụ và khoảng thời gian đang tìm.
2. Xác nhận ứng dụng đã có instrumentation và có request thực sự đi qua thao tác cần đo.
3. Xác nhận ứng dụng gửi tới đúng địa chỉ hoặc socket tracing.
4. Kiểm tra Trace Agent được bật theo cấu hình và có nhận dữ liệu.
5. Kiểm tra xử lý, sampling và chuyển tiếp của luồng tracing.
6. Đối chiếu tag cùng các điều kiện dữ liệu có thể truy vấn.

Giả sử ứng dụng nằm trong container riêng và đang gửi tới `localhost` của chính nó, trong khi Trace Agent ở network namespace khác. Khi đó, thay API key hoặc bật system-probe không sửa được chặng ứng dụng tới Trace Agent.

Sau khi sửa kết nối phù hợp, cần xác nhận dữ liệu của đúng request hoặc thao tác mẫu xuất hiện. Không dừng ở việc một cổng đã mở.

## 11. Tình huống: cần dữ liệu mạng nhưng probe không hoạt động

Một tính năng quan sát mạng đã được lựa chọn cho môi trường có hỗ trợ. Tuy nhiên, thành phần thu thập mức hệ điều hành không khởi tạo được.

Cần kiểm tra tính năng yêu cầu gì ở nền tảng, quyền và tài nguyên của môi trường. Trong container, việc thiếu một tài nguyên được cung cấp từ host có thể khác với thiếu quyền hoặc kernel không phù hợp.

Không dùng dữ liệu CPU đang có làm bằng chứng system-probe hoạt động. Không dùng dữ liệu từ probe khác phiên bản hoặc host khác để xác nhận host đang lỗi.

Nếu probe đã hoạt động nhưng màn hình vẫn trống, tiếp tục kiểm tra thành phần sử dụng dữ liệu, đường chuyển tiếp, quyền sản phẩm và bộ lọc. Bật thành công một tiến trình chỉ là một bước trong toàn bộ đường dữ liệu.

## 12. Tài nguyên, hàng đợi và chi phí

Các thành phần Agent sử dụng CPU, bộ nhớ, I/O và mạng để thu thập và chuyển tiếp dữ liệu. Mức sử dụng phụ thuộc lưu lượng, số check, số nguồn logs, độ chi tiết tracing, số tiến trình và các tính năng được bật.

Không có một mức overhead cố định phù hợp cho mọi hệ thống. Cần đo trong điều kiện đại diện, theo dõi tài nguyên của Agent và đồng thời kiểm tra ứng dụng có bị ảnh hưởng không.

Khi mất kết nối ra ngoài, một số pipeline có cơ chế đệm, retry hoặc giới hạn riêng. Không coi Agent là kho lưu trữ lâu dài có thể giữ toàn bộ telemetry qua mọi sự cố. Khả năng giữ lại phụ thuộc pipeline, cấu hình và tài nguyên; dữ liệu có thể bị mất khi vượt giới hạn.

Bật thêm một thành phần không chỉ có nghĩa thêm một tiến trình. Nó có thể làm tăng dữ liệu gửi đi và chi phí sản phẩm liên quan. Trước khi bật, xác định câu hỏi vận hành cần trả lời, dữ liệu cần thiết và cách kiểm tra giá trị thu được.

Tag có cardinality cao, log quá nhiều hoặc tracing quá chi tiết có thể làm khối lượng tăng đáng kể. Chọn lọc dữ liệu cần đi cùng việc hiểu phần bằng chứng sẽ mất khi lọc hoặc sampling.

## 13. Bài tập: vẽ đường dữ liệu của một dịch vụ

Chọn một dịch vụ backend và điền mẫu:

```text
Dịch vụ và môi trường:
Mô hình chạy: host / container / mô hình khác

Metrics hạ tầng:
Nguồn → thành phần thu thập → đích gửi

Metrics ứng dụng nếu có:
Nguồn → đầu vào → thành phần xử lý → đích gửi

Logs:
Nguồn → quyền đọc / cơ chế nhận → pipeline → đích gửi

Traces:
Instrumentation → địa chỉ bộ thu nhận → Trace Agent hoặc luồng phù hợp → đích gửi

Dữ liệu tiến trình và probe nếu cần:
Tính năng → nguồn → điều kiện nền tảng / quyền → thành phần sử dụng

Site và organization:
Tag cần thống nhất:
Điểm cần kiểm tra khi dữ liệu mất:
```

Sau đó chọn một lỗi giả định: traces không tới bộ thu nhận, file log không đọc được hoặc probe không khởi tạo được. Nêu thành phần cần kiểm tra đầu tiên, bằng chứng muốn thấy và điều gì có thể bác bỏ giả thuyết của bạn.

Bài làm đạt yêu cầu khi phân biệt được nguồn tạo dữ liệu với thành phần chuyển tiếp, không coi `localhost` là đúng cho mọi container và không bật system-probe chỉ để sửa một lỗi tracing chưa được khoanh vùng.

## 14. Tự kiểm tra

1. Vì sao có metrics CPU chưa chứng minh pipeline logs và tracing hoạt động?
2. Core Agent và Trace Agent khác nhau ở dữ liệu đầu vào như thế nào?
3. Vì sao Trace Agent không thay thế instrumentation trong ứng dụng?
4. Góc nhìn tiến trình bổ sung gì cho góc nhìn request?
5. Khi nào cần kiểm tra system-probe và những điều kiện nền tảng nào cần làm rõ?
6. Ba ranh giới kết nối trong bài là gì?
7. `localhost` có ý nghĩa thế nào khi ứng dụng và Agent ở các container khác nhau?
8. Vì sao một tiến trình chạy thành công chưa đủ để xác nhận dữ liệu quan sát đã sẵn sàng?
9. Vì sao cần đo overhead và kiểm tra giới hạn đệm thay vì dựa vào một con số chung?

Khi trả lời, hãy mô tả từng chặng dữ liệu và bằng chứng tương ứng. Cách nhìn này giúp sửa đúng thành phần, hạn chế thay đổi không cần thiết và kiểm soát tác động của việc thu thập telemetry.

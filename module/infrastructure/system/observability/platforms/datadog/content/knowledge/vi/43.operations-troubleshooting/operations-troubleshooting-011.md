# Thu thập diagnostic và flare sau khi rà soát dữ liệu nhạy cảm

Một sự cố mất logs hoặc thiếu traces thường cần nhiều hơn ảnh chụp dashboard. Đội hỗ trợ cần biết Agent nào gửi dữ liệu, cấu hình nào có hiệu lực, lỗi xuất hiện lúc nào và thành phần nào thất bại. Diagnostic và flare giúp thu những bằng chứng đó, nhưng chúng cũng có thể chứa thông tin cấu hình, định danh hạ tầng hoặc nội dung logs cần được xem xét trước khi chia sẻ.

Quy trình tốt giữ được hai điều cùng lúc: **đủ bằng chứng để điều tra và có phạm vi dữ liệu rõ ràng**. Thu đúng Agent, đúng thành phần và đúng cửa sổ thời gian; rà soát trước khi gửi; sau đó bàn giao file đã được kiểm tra cùng mô tả sự cố có thể tái hiện.

Bài học hướng dẫn quy trình cho Datadog Agent, container và Kubernetes. Các lệnh là ví dụ để áp dụng theo phiên bản và môi trường của người học, không phải yêu cầu gửi dữ liệu thật ngay khi đọc. Tên service, đường dẫn làm việc và nội dung tình huống là giả định.

## 1. Diagnostic và flare trả lời những câu hỏi khác nhau

| Loại bằng chứng | Câu hỏi phù hợp | Giới hạn cần ghi |
| --- | --- | --- |
| Version và thông tin triển khai | Thành phần nào, phiên bản nào đang chạy? | Chưa chứng minh chức năng đang hoạt động |
| Agent status | Checks, nguồn dữ liệu và thành phần đang có trạng thái gì? | Là ảnh chụp tại thời điểm chạy |
| Diagnose | Những kiểm tra kết nối được công cụ thực hiện có kết quả gì? | Không tự chứng minh mọi đường ứng dụng đã hoạt động |
| Agent/check/tracer logs | Lỗi diễn ra theo chuỗi thời gian nào? | Phụ thuộc log level, rotation và cửa sổ còn giữ |
| Cấu hình đã nạp | Tham số có hiệu lực là gì? | Có thể chứa thông tin cần rà soát |
| Flare | Tập hợp thông tin chẩn đoán để trao đổi với Datadog Support | Vẫn cần xác nhận đúng nguồn, nội dung và phiên bản file gửi |

Tài liệu Datadog mô tả flare thu configuration và logs vào archive, có scrubbing cho một số dữ liệu như passwords, API keys và proxy credentials. Archive có thể được xem trước khi xác nhận upload. [Tài liệu Agent Flare](https://docs.datadoghq.com/agent/troubleshooting/send_a_flare/).

Scrubbing giúp giảm dữ liệu nhạy cảm, không thay cho việc người sở hữu hệ thống xem nội dung theo bối cảnh. Một hostname hoặc đường dẫn không phải mật khẩu nhưng vẫn có thể là thông tin nội bộ mà đội cần xử lý trước khi gửi.

### 1.1. Tách việc tạo dữ liệu khỏi việc chia sẻ

```mermaid
flowchart TD
    A[Xác định câu hỏi và phạm vi sự cố] --> B[Rà soát nguồn và kế hoạch thu]
    B --> C[Thu bằng chứng cơ bản]
    C --> D{Đã đủ giải thích chưa?}
    D -->|Chưa đủ| E[Thu thêm diagnostic hoặc debug có giới hạn]
    D -->|Đủ| F[Chuẩn bị kết quả cần chia sẻ]
    E --> F
    F --> G[Tạo archive và kiểm tra nội dung]
    G --> H{Còn thông tin cần xử lý?}
    H -->|Có| I[Tạo bản chia sẻ phù hợp và rà lại]
    I --> G
    H -->|Đã kiểm tra| J[Gửi đúng file qua kênh hỗ trợ được chọn]
    J --> K[Ghi nhận bàn giao và khôi phục debug settings]
```

Đây là quy trình làm việc được đề xuất trong bài, không phải một sơ đồ nội bộ của Datadog. Điểm quan trọng là lần kiểm tra cuối phải áp dụng cho đúng file được gửi, không chỉ cho file được tạo đầu tiên.

## 2. Viết câu hỏi hỗ trợ trước khi thu file

Một yêu cầu cụ thể:

> Từ 03:10 đến 03:25 UTC, Logs Agent trên node A báo retry tới intake. Metrics cùng node vẫn cập nhật. Cần xác định lỗi nằm ở đường gửi logs hay cấu hình proxy của thành phần này.

Thông tin đó giúp chọn diagnostic và Agent logs phù hợp. “Datadog lỗi, gửi mọi thứ” dễ tạo một gói lớn nhưng không có mốc để người nhận đối chiếu.

Mẫu phạm vi:

```text
Triệu chứng và tín hiệu bị ảnh hưởng:
Site / organization / môi trường:
Service, host hoặc pod/container đại diện:
Khoảng lỗi và timezone:
Thành phần cần điều tra:
Phiên bản và phương thức triển khai:
Lần cuối còn hoạt động:
Thay đổi gần mốc lỗi:
Giả thuyết cần xác minh:
Bằng chứng đã có và phần còn thiếu:
```

Không đưa API key hay credentials vào mẫu. Ghi nguồn cấp phát hoặc reference cần đối chiếu; người hỗ trợ thường không cần giá trị bí mật để hiểu cấu hình site, proxy hoặc check.

### 2.1. Chọn đúng nguồn trước khi tăng mức thu

| Sự cố | Nguồn nên bắt đầu |
| --- | --- |
| Agent không khởi động | Service manager/installation logs và cấu hình startup liên quan |
| Một check không chạy | Status của đúng Agent và check instance |
| Logs bị retry | Logs Agent và lỗi gửi trong cửa sổ sự cố |
| Traces thiếu từ một service | Tracer của service cùng Trace Agent đang nhận nó |
| Kubernetes state/events thiếu | Cluster Agent, Node Agent liên quan và phạm vi RBAC |
| Agent CPU cao | Trạng thái, logs và profiling theo câu hỏi đã khoanh vùng |

Không thu tất cả nodes chỉ vì một pod ứng dụng thiếu traces. Chọn một nguồn bị ảnh hưởng và một nguồn so sánh phù hợp khi cần. Nếu mở rộng phạm vi, ghi rõ giả thuyết mới khiến việc đó cần thiết.

### 2.2. Giữ lại bằng chứng trước restart

Restart có thể thay PID, counters, runtime state và vị trí trong chuỗi lỗi. Nếu điều kiện vận hành cho phép, lấy trạng thái và logs liên quan trước khi restart. Nếu đã restart để khôi phục dịch vụ, ghi chính xác mốc và điều đã thay đổi.

Một flare tạo sau khi lỗi hết có thể vẫn hữu ích nhưng chưa chắc chứa đủ trạng thái lúc lỗi. Gắn mỗi artifact với thời gian thu và trạng thái hệ thống lúc đó để tránh diễn giải nhầm.

## 3. Rà soát dữ liệu nguồn trước khi thu mở rộng

Trước debug, stream logs hoặc profile, xác định dữ liệu nào có thể đi vào artifact. Câu hỏi ở bước này là “sẽ thu từ đâu và có khả năng chứa gì?”, chưa phải chỉ tìm một chuỗi `password` trong file ZIP cuối cùng.

| Nhóm thông tin | Ví dụ cần xem xét | Cách giữ giá trị điều tra |
| --- | --- | --- |
| Bí mật xác thực | API/application keys, tokens, proxy user/password, private keys | Giữ tên trường và cấu trúc, loại giá trị thật |
| Dữ liệu người dùng | Email, định danh khách hàng, nội dung request hoặc URL query | Dùng mẫu giả hoặc thay thế nhất quán |
| Thông tin hạ tầng | Hostname, IP nội bộ, cluster/resource IDs, paths | Giữ quan hệ giữa các thành phần theo nhu cầu |
| Nội dung ứng dụng/database | SQL, payload, stack trace có dữ liệu động | Giữ loại lỗi, kiểu dữ liệu và format cần tái hiện |
| Manifests và môi trường | Annotations, env, commands, mounts | Chỉ giữ cấu hình liên quan đã kiểm tra |
| File nhị phân/profile/capture | Heap, CPU profile, packet capture hoặc dump bổ sung | Xác định rõ loại dữ liệu và người có thể xem xét |

Không mặc định tên file vô hại thì nội dung cũng vô hại. Một log cài đặt hoặc message lỗi có thể chứa URL với credential, và một ảnh màn hình có thể để lộ thông tin ngoài vùng cần điều tra.

Datadog có obfuscation cho một số keywords/patterns trong local Agent logs. [Tài liệu Agent Data Security](https://docs.datadoghq.com/data_security/agent/#agent-logs-obfuscation). Các dữ liệu đính kèm thủ công hoặc thông tin mang nghĩa riêng của tổ chức vẫn cần được rà theo ngữ cảnh.

### 3.1. Thiết kế thay thế nhất quán

Thay dữ liệu bằng nhãn có ý nghĩa, ví dụ `HOST_A`, `HOST_B`, `CUSTOMER_1`, `<REDACTED_API_KEY>`. Nếu cùng một host xuất hiện trong nhiều files, giữ cùng nhãn để người đọc nối được timeline.

Ví dụ giả:

```text
Trước xử lý:
proxy=https://demo-user:demo-password@proxy.internal.example:8443
service=checkout-api node=node-customer-demo-1
request_url=/pay?session=DEMO_SESSION_VALUE

Bản chia sẻ:
proxy=https://<PROXY_USER>:<REDACTED>@PROXY_A:8443
service=checkout-api node=NODE_A
request_url=/pay?session=<REDACTED_SESSION>
```

Các chuỗi trước xử lý ở đây đều là dữ liệu giả. Bản chia sẻ vẫn giữ scheme, port, loại query parameter và quan hệ service/node để phục vụ chẩn đoán.

Đừng thay toàn bộ mỗi dòng bằng một nhãn. Nếu mất hostname đích, lỗi HTTP, timestamp hoặc quan hệ giữa instance IDs, người nhận có thể không còn đủ thông tin để phân biệt giả thuyết.

### 3.2. Chọn nơi lưu và người xử lý

Dùng một thư mục làm việc có quyền truy cập phù hợp với quy trình của đội, tách khỏi thư mục tự đồng bộ công khai hoặc nơi nhiều người không liên quan có thể đọc. Ghi owner và thời gian cần giữ dữ liệu để xử lý hỗ trợ.

Bản gốc nội bộ, bản đã xử lý và file cuối gửi cần được phân biệt bằng tên/trạng thái rõ ràng. Nếu có bảng ánh xạ định danh giả, lưu riêng theo nhu cầu nội bộ; không gắn vào gói chia sẻ rồi làm mất mục đích che định danh.

## 4. Thu diagnostic cơ bản theo đúng nền tảng

### 4.1. Host Agent trên Linux và Windows

Bắt đầu từ các lệnh đọc version/status/help:

```shell
sudo datadog-agent version
sudo datadog-agent status
sudo datadog-agent diagnose --help
sudo datadog-agent flare --help
```

Trên Windows, ví dụ đường cài mặc định:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" version
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" diagnose --help
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" flare --help
```

`status`, `diagnose`, `configcheck` và `flare` có vai trò khác nhau; dùng help để xác nhận flags của phiên bản đã cài. [Tài liệu Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Chỉ chạy các nhóm lệnh phù hợp nền tảng. Lưu timestamp thực thi cùng kết quả. Với `diagnose`, đọc những kiểm tra nó thực hiện và chạy trong phạm vi được phép; đây có thể là các phép kiểm tra kết nối, không chỉ đọc một file tĩnh.

### 4.2. Cấu hình và checks cần được xem như dữ liệu có nội dung

`configcheck` cho biết configurations đã được nạp/resolved; không xuất toàn bộ ra ticket chỉ để chứng minh một check có tồn tại. Trích phần instance/source cần thiết và rà trước khi chia sẻ.

Nếu cần chạy thử một check, xác nhận tên check từ tài liệu integration. Datadog có hướng dẫn `datadog-agent check <CHECK_NAME>` với user phù hợp. [Tài liệu Troubleshoot an Agent Check](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/).

Một check có thể gọi endpoint hoặc thực hiện truy vấn vào hệ thống được giám sát. Chọn phép thử và số lần thực thi có chủ đích, không chạy lặp liên tục để tạo log.

### 4.3. Thu đúng Agent log files

Datadog công bố thư mục logs phổ biến là `/var/log/datadog/` trên Linux và `C:\ProgramData\Datadog\logs` trên Windows, với files theo thành phần như `agent.log`, `trace-agent.log`, `process-agent.log`. [Tài liệu Agent Log Files](https://docs.datadoghq.com/agent/configuration/agent-log-files/).

Chọn file theo triệu chứng và cửa sổ. Khi cần lỗi startup trên systemd, có thể đọc journal của service theo hướng dẫn troubleshooting. [Tài liệu Agent Check và Systemd](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/#systemd).

Ghi rõ log nào là Agent log và log nào là ứng dụng. Một flare của Agent không mặc định thay thế mọi raw application sample cần để điều tra parsing hoặc một request riêng.

## 5. Chỉ tăng mức thu khi đã có câu hỏi cần trả lời

Nếu status đã chỉ rõ sai site hoặc một endpoint không resolve được, trước hết ghi lại lỗi và xác minh cấu hình liên quan. Debug logs có ích khi bằng chứng hiện có chưa phân biệt được các nguyên nhân, chẳng hạn cần thấy chuỗi retry trước khi queue ngừng tiến triển.

Kế hoạch tăng mức thu nên có năm nội dung:

1. Thành phần và instance được chọn.
2. Giả thuyết hoặc sự kiện cần quan sát.
3. Mốc bắt đầu, mốc kết thúc và người theo dõi.
4. Dung lượng trống cùng tác động chấp nhận được.
5. Cách trả về cấu hình ban đầu.

Một cửa sổ vài phút trong môi trường kiểm thử có thể đủ cho lỗi tái hiện đều. Lỗi xuất hiện thưa cần kế hoạch khác; không kéo dài debug trên toàn fleet chỉ để chờ tình cờ thấy lại.

### 5.1. Phân biệt Agent debug và tracer debug

Datadog hướng dẫn bật `DEBUG` trong khoảng giới hạn rồi trả về `INFO`. Với Agent hỗ trợ runtime settings, có thể dùng `config set log_level`; một dedicated trace-agent container vẫn cần phương thức cấu hình riêng. [Tài liệu Debug Mode](https://docs.datadoghq.com/agent/troubleshooting/debug_mode/).

Ví dụ minh họa trên Linux có Agent hỗ trợ lệnh này, khi mức ban đầu là `INFO`:

```shell
sudo datadog-agent config set log_level debug
# Tái hiện một lần theo kế hoạch và ghi thời gian.
sudo datadog-agent config set log_level info
```

Đọc help và xác minh cơ chế áp dụng trước khi dùng. Nếu mức ban đầu khác `INFO`, trả về đúng mức đã ghi nhận. Nếu đã sửa file cấu hình hoặc cấu hình deployment, thay đổi runtime đơn lẻ chưa chứng minh lần restart sau sẽ dùng mức mong muốn.

Debug của thư viện tracing trong tiến trình ứng dụng là một nguồn khác. Nó cần hướng dẫn đúng ngôn ngữ, phiên bản và cách triển khai; tăng Agent log level không có nghĩa tracer đã ghi debug. [Tài liệu Tracer Debug Logs](https://docs.datadoghq.com/tracing/troubleshooting/tracer_debug_logs/).

Ví dụ, với triệu chứng tracer không gửi được tới Agent, hãy khoanh vùng một instance ứng dụng và receiver tương ứng. Ghi cả hai mốc thời gian, cách bật/tắt và nơi lưu output để người nhận có thể ghép sự kiện từ hai phía.

### 5.2. Profile và stream logs là dữ liệu bổ sung có mục đích

Một profile có thể giúp khi Agent CPU cao. Một đoạn stream logs có thể giúp khi cần thấy dữ liệu đầu vào trước xử lý. Cả hai làm thay đổi tập dữ liệu thu được, vì vậy kế hoạch rà soát phải tính tới chúng ngay từ đầu.

Không coi file profile như một log văn bản có thể đọc bằng editor rồi kết luận đã loại hết thông tin nhạy cảm. Nếu cần phân tích nhị phân hoặc hiểu cấu trúc profile, chọn người và công cụ phù hợp trước khi đưa nó ra ngoài phạm vi nội bộ.

Quyết định thu thêm nên được mô tả bằng câu cụ thể: “Cần quan sát CPU của process Agent trong khoảng tái hiện để phân biệt busy loop với tải check tăng”, thay cho “bật mọi tùy chọn để Support có đủ”.

### 5.3. Thu xong thì khôi phục ngay phần không còn cần

Kết thúc cửa sổ tái hiện, tắt debug/streaming bổ sung theo phương thức đã bật và xác nhận hệ thống trở lại trạng thái dự kiến. Không chờ ticket đóng mới trả log level về trước đó.

Nếu cần giữ debug thêm, ghi một mốc kết thúc mới và người chịu trách nhiệm. Mỗi lần kéo dài cũng cần xem lại dung lượng, rotation và tính hữu ích của dữ liệu mới.

## 6. Tạo flare bằng CLI và giữ bước rà soát trước upload

Flare là một gói chẩn đoán được tạo tại thời điểm cụ thể. Cần ghi rõ nó lấy từ instance nào, với flags nào, trong trạng thái nào. Có tên file ZIP chưa đủ để kết luận gói đã thu thành công mọi dữ liệu cần thiết.

### 6.1. Chạy tương tác, quan sát kết quả và chưa xác nhận gửi

Ví dụ cho Linux:

```shell
sudo datadog-agent flare <CASE_ID>
```

Ví dụ cho Windows với đường cài mặc định:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" flare <CASE_ID>
```

`<CASE_ID>` là chỗ giữ chỗ, phải thay bằng mã case thực tế nếu đã có; không chép nguyên dấu ngoặc vào shell. Chọn lệnh đúng nền tảng và đọc các prompt của phiên bản đang chạy. Datadog công bố các lệnh nền tảng và quy trình manual submission trong [tài liệu Agent Flare](https://docs.datadoghq.com/agent/troubleshooting/send_a_flare/).

Trong quy trình cần kiểm tra archive trước khi chia sẻ:

1. Chạy trong terminal tương tác và ghi mốc bắt đầu.
2. Đọc cảnh báo, lỗi thu thập và đường dẫn archive thực tế mà CLI trả về.
3. Tới câu hỏi xác nhận upload, chọn **không gửi**; không trả lời `y` trước khi rà soát.
4. Kiểm tra file còn tồn tại, đưa tới nơi rà soát theo quy trình của đội.
5. Chỉ bàn giao bản cuối đã được kiểm tra qua kênh hỗ trợ phù hợp.

Có thể xem câu hỏi upload là điểm dừng để kiểm tra, nhưng đừng để thao tác đó phụ thuộc vào trí nhớ của một người đang xử lý nhiều sự cố. Ghi rõ lựa chọn “chưa gửi” trong kế hoạch thu và thông báo cho người thao tác terminal.

### 6.2. Không hiểu nhầm `--local` thành chế độ không upload

Trong mã nguồn CLI hiện hành, `--local` ép cách tạo flare qua tiến trình CLI; `--send` tự xác nhận gửi. Nhánh upload vẫn có thể chạy sau khi tạo local. Khi từ chối prompt upload, CLI giữ đường dẫn archive để dùng tiếp. `--profile` và `--with-stream-logs` bổ sung các loại dữ liệu tương ứng. [Mã nguồn flare command của Datadog Agent](https://raw.githubusercontent.com/DataDog/datadog-agent/main/cmd/agent/subcommands/flare/command.go).

Vì thế, **không dùng `--local` như một cam kết dữ liệu sẽ không được gửi**. Cũng không thêm `--send` hoặc đưa tự động câu trả lời `y` vào pipeline khi quy trình yêu cầu rà soát trước upload.

Đây là cách đọc hành vi từ mã nguồn hiện hành; phiên bản đã cài có thể khác. Ghi version, kiểm tra `flare --help` và đối chiếu tài liệu tương ứng trước khi chọn flags. Nếu CLI thực tế không thể giữ được điểm dừng cần thiết, dừng quy trình chia sẻ và thống nhất phương thức thu thủ công với người hỗ trợ.

Một lệnh được gọi là “local” cũng không có nghĩa toàn bộ hoạt động của lệnh đều là xử lý offline. Phạm vi kết nối chẩn đoán và việc upload archive là hai điều cần xác định riêng.

### 6.3. Giữ nguyên quan hệ giữa lần tạo và lần kiểm tra

Giả sử đã rà `flare-A.zip`, sau đó chạy lại `agent flare` và đồng ý gửi. Lần chạy sau tạo dữ liệu mới; kết quả rà file A không áp dụng tự động cho file mới.

Sau khi từ chối upload để rà, dùng luồng gửi thủ công để đính kèm **đúng bản cuối đã kiểm tra**, theo hướng dẫn Support. Nếu cần tạo flare mới vì sự cố thay đổi, đặt nó thành một lần thu mới và rà lại.

Ghi nhật ký tối thiểu:

```text
Collection ID: COLLECT-20261130-01
Nguồn: NODE_A / Agent chính
Version và phương thức triển khai: đã ghi trong hồ sơ
Bắt đầu / kết thúc thu: kèm timezone
Lệnh và tùy chọn: không chứa credential
Kết quả thu: thành công / thiếu một phần, mô tả rõ
Đường dẫn nội bộ của archive gốc:
Archive cuối để chia sẻ:
Người rà soát và thời điểm:
Case nhận file:
```

Mẫu này là hồ sơ nội bộ được đề xuất. Không cần đưa đường dẫn máy cá nhân, thông tin không liên quan hoặc bảng ánh xạ nhạy cảm vào nội dung ticket.

### 6.4. Đọc lỗi thu thập trước khi gửi

Nếu CLI báo không lấy được một phần dữ liệu, ghi nguyên loại lỗi đã xử lý nhạy cảm và thành phần bị thiếu. Không mô tả flare là đầy đủ chỉ vì có ZIP và exit code cuối cùng không gây chú ý.

Một số trường hợp cần xử lý riêng:

| Kết quả | Việc cần xác minh |
| --- | --- |
| Không tạo được archive | Quyền, đường dẫn, dung lượng và lỗi CLI trước đó |
| Có archive nhưng thiếu logs quanh mốc lỗi | Chọn đúng thành phần, cửa sổ giữ logs và thời điểm rotation |
| Không lấy được dữ liệu từ process đang chạy | Ghi tình trạng process và giới hạn của gói hiện có |
| Tạo được file nhưng upload lỗi | Giữ file, lỗi gửi và phương thức bàn giao được Support xác nhận |
| File chuyển máy bị lỗi mở | Kiểm tra truyền file, dung lượng và checksum trước khi thu lại |

Không mở rộng ngay quyền filesystem hoặc quyền mạng trên cả hệ thống chỉ vì một bước thu lỗi. Cần xác định chính xác thao tác và tài nguyên bị từ chối, rồi chọn cách thu phù hợp.

## 7. Container, Kubernetes và thu từ xa cần chọn đúng đích

### 7.1. Ghi rõ namespace, pod và container

Một Agent pod có thể có nhiều containers. Lệnh chạy thành công trong container mặc định chưa chắc đã thu thành phần đang lỗi. Đối chiếu cấu trúc deployment hiện tại và chọn tên container rõ ràng.

Ví dụ cho container Agent chính:

```shell
kubectl exec -n <DD_NAMESPACE> -it <AGENT_POD> -c <AGENT_CONTAINER> -- agent flare <CASE_ID>
```

Ví dụ cho Cluster Agent:

```shell
kubectl exec -n <DD_NAMESPACE> -it <CLUSTER_AGENT_POD> -- datadog-cluster-agent flare <CASE_ID>
```

Các placeholder phải được thay bằng giá trị đã xác minh. Nếu Cluster Agent pod có nhiều containers, bổ sung lựa chọn container phù hợp. Chọn đúng Kubernetes context trước khi chạy, và vẫn giữ bước chưa xác nhận upload nếu cần rà soát.

Datadog có hướng dẫn riêng cho dedicated containers; ví dụ process/trace có thể dùng `--local`, còn system-probe được thu qua container logs thay cho flare. [Hướng dẫn flare cho dedicated containers và Cluster Agent](https://docs.datadoghq.com/agent/troubleshooting/send_a_flare/#dedicated-containers).

Đừng chạy cả hai ví dụ chỉ vì chúng nằm cạnh nhau. Lỗi Cluster Agent không được giải thích chỉ bằng flare Node Agent; lỗi một receiver trên node cũng không tự yêu cầu flare toàn cluster.

### 7.2. Sao chép đúng archive được CLI tạo

Sau khi chưa gửi và đã biết đường dẫn thực tế, có thể chuyển file về nơi rà soát. Ví dụ dưới đây minh họa cấu trúc lệnh, không khẳng định đường dẫn file nào tồn tại:

```shell
kubectl cp -n <DD_NAMESPACE> -c <AGENT_CONTAINER> <AGENT_POD>:/actual/path/flare.zip <LOCAL_ARCHIVE_PATH>
```

Dùng đường dẫn do lần chạy của bạn trả về, chọn lại đúng container nguồn và kiểm tra file đích mở được. Không lấy tên file từ một bài hướng dẫn cũ rồi giả định đó là archive vừa tạo.

Nếu không sao chép được, ghi lỗi công cụ/quyền và phối hợp cách lấy file được hỗ trợ. Chạy lặp flare để thử tên file khác có thể tạo thêm nhiều bản chưa được quản lý mà vẫn chưa giải quyết nguyên nhân truyền file.

### 7.3. Fleet Automation là một luồng gửi từ xa

Luồng remote flare phụ thuộc Fleet Automation và Remote Configuration; quyền `Agent Flare Collection` điều khiển thao tác thu flare từ xa. [Thiết lập Remote Configuration cho Agent](https://docs.datadoghq.com/agent/guide/setup_remote_config/), [quyền trong Fleet Automation](https://docs.datadoghq.com/agent/fleet_automation/access_control/).

Đừng coi việc thấy một host trong danh sách là bằng chứng mọi điều kiện remote collection đã sẵn sàng. Đối chiếu tính năng, site, phiên bản và quyền theo tài liệu của môi trường đang dùng.

Một hành động gửi từ xa không mặc định cung cấp cùng điểm dừng rà archive như quy trình CLI tương tác ở trên. Nếu đội cần xem từng file trước chia sẻ, chọn phương thức tạo và bàn giao thủ công có thể đáp ứng yêu cầu đó trước khi kích hoạt luồng gửi.

Với môi trường có hạn chế kênh hỗ trợ theo site, dùng hướng dẫn tương ứng của Datadog; không đổi site chỉ để làm cho nút gửi hoạt động. Người điều tra cần biết luồng nào đã dùng, ai thực hiện và dữ liệu đi tới case nào.

## 8. Rà soát archive theo hai vòng: cấu trúc và nội dung

Vòng thứ nhất xác minh gói có đúng nguồn và đủ dữ liệu phục vụ câu hỏi. Vòng thứ hai xem những dữ liệu đó có phù hợp để chia sẻ không. Nếu chỉ tìm secrets mà không kiểm tra nguồn, bạn có thể gửi một file rất sạch nhưng từ nhầm pod hoặc từ sau khi lỗi đã hết.

### 8.1. Kiểm tra cấu trúc trước khi đọc sâu

Làm việc trong thư mục nội bộ đã chọn, giữ bản gốc theo quy trình và tạo một bản làm việc để xem xét. Kiểm tra danh sách file, tên thành phần, cửa sổ logs, các cảnh báo collection và những file bổ sung thủ công.

Ví dụ trên Windows với file và thư mục giả định:

```powershell
Expand-Archive -LiteralPath 'C:\SupportReview\agent-flare.zip' -DestinationPath 'C:\SupportReview\inspect-01'
```

`Expand-Archive` hỗ trợ giải nén ZIP bằng `LiteralPath` và `DestinationPath`. Chọn thư mục đích riêng cho mỗi lần kiểm tra; ví dụ không dùng `-Force` để ghi đè một lần rà trước. [Tài liệu Microsoft Expand-Archive](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.archive/expand-archive).

Không chạy script hoặc binary trong archive để “xem thử”. Nội dung cấu hình và logs là dữ liệu cần đọc, không phải một tập lệnh cần thực thi. Nếu có file hỏng hoặc không mở được bằng công cụ phù hợp, ghi rõ giới hạn thay vì bỏ qua âm thầm.

Câu hỏi kiểm tra cấu trúc:

- Archive thuộc đúng Agent và đúng lần thu nào?
- Timestamp trong logs có bao phủ sự cố và có timezone rõ không?
- Thành phần cần điều tra có dữ liệu hay chỉ có file trống/lỗi collection?
- Có file nào do người thao tác thêm bên ngoài quy trình flare không?
- Có dữ liệu của nguồn khác nằm trong thư mục làm việc hoặc gói cuối không?

### 8.2. Tìm dấu hiệu nhạy cảm mà không in giá trị ra terminal chung

Công cụ tìm kiếm văn bản giúp khoanh vùng file cần xem, nhưng không thể tự quyết định mọi thông tin có được phép chia sẻ hay chưa. Mẫu tìm kiếm sau chỉ là bước hỗ trợ, dùng khi máy có `rg`:

```powershell
rg --files-with-matches --hidden '(?i)(api[_-]?key|password|token|authorization|client[_-]?secret|private[ _-]?key)' 'C:\SupportReview\inspect-01'
```

Lựa chọn này yêu cầu in tên các file khớp, giúp người rà mở chúng trong nơi làm việc phù hợp mà không chủ động in cả giá trị credential ra màn hình hoặc terminal history chia sẻ. Tên file cũng có thể mang thông tin nội bộ, nên output vẫn cần được quản lý.

Có kết quả khớp không chứng minh secret đã lộ: một file có thể chỉ chứa tên tham số và giá trị đã che. Không có kết quả cũng không chứng minh toàn bộ archive an toàn: dữ liệu có thể nằm trong field khác, binary, encoding khác hoặc file mà lệnh không đọc được.

Ngoài keywords, cần rà các đường dữ liệu theo bối cảnh:

| Vị trí | Điều cần xem |
| --- | --- |
| URL và headers | Credential, authorization, query parameters động |
| Log messages | Payload, email, mã khách hàng, lỗi có nội dung request |
| Environment/configuration | Giá trị secret được resolve, connection strings, paths |
| Metadata hạ tầng | Hostnames, IPs, account/project/cluster identifiers |
| File bổ sung | Ảnh, command output, application logs, captures |
| Profiles và dumps | Loại dữ liệu, công cụ đọc và người có khả năng kiểm tra |

Rà cả phần đã được công cụ scrubbing xử lý. Một trường được che đúng không chứng minh các biểu diễn khác của cùng dữ liệu cũng đã được nhận diện.

### 8.3. Giữ thông tin cần thiết khi tạo bản chia sẻ

Đánh dấu mỗi thay đổi có ảnh hưởng tới cách đọc bằng chứng. Ví dụ thay hostname giữ nhãn nhất quán; loại payload ghi rõ đã loại payload; rút ngắn log ghi cửa sổ và lý do. Người nhận cần biết đâu là lỗi thật, đâu là nội dung đã được người gửi chỉnh.

Ví dụ giả về một dòng lỗi:

```text
2026-11-30T03:14:27Z component=logs-agent host=NODE_A
endpoint=PROXY_A:8443 error="connect timeout" attempt=3
customer=<REDACTED_CUSTOMER> query=<REMOVED_QUERY_VALUES>
```

Dòng này vẫn giữ thời gian, thành phần, quan hệ host/đích và loại lỗi. Nếu mục tiêu là phân tích timeout, các phần đó quan trọng hơn định danh khách hàng thật.

Nếu câu hỏi liên quan DNS hoặc certificate hostname, thay toàn bộ đích bằng một nhãn có thể làm mất bằng chứng cần thiết. Nêu giới hạn và trao đổi trường tối thiểu cần giữ; không hứa đã giữ đủ mọi chi tiết chỉ vì dòng còn trông giống log.

Không sửa binary/profile bằng cách thay chuỗi ngẫu nhiên rồi nén lại. Nếu không có cách xử lý phù hợp, loại file đó khỏi bản chia sẻ và ghi phần bằng chứng còn thiếu, hoặc thống nhất cách chia sẻ được kiểm soát hơn với người có trách nhiệm.

### 8.4. Rà lại chính archive cuối

Sau khi chỉnh bản làm việc và đóng gói, mở lại archive cuối vào một thư mục kiểm tra riêng. Xác minh nội dung thực sự bên trong, không chỉ nhìn thư mục nguồn đã xử lý. Một file gốc bị thêm nhầm hoặc một bản cũ cùng tên có thể xuất hiện ở bước đóng gói.

Đừng đặt bản gốc bên trong thư mục sẽ được nén làm bản chia sẻ. Tách đường dẫn và tên file đủ rõ để thao tác đính kèm không dựa vào việc nhớ “bản mới nhất”.

Có thể ghi SHA-256 của file cuối:

```powershell
Get-FileHash -LiteralPath 'C:\SupportReview\flare-reviewed-01.zip' -Algorithm SHA256
```

Microsoft mô tả `Get-FileHash` tính hash từ nội dung file. Hash giúp đối chiếu file đã rà với file được sao chép hoặc bàn giao; nó không xác nhận nội dung đã được che dữ liệu đúng. [Tài liệu Microsoft Get-FileHash](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash).

Nếu file còn thay đổi sau khi ghi hash, cần rà phần thay đổi và ghi lại hash mới. Không dùng hash của bản gốc để mô tả bản đã xử lý; hai file có nội dung khác nhau phải được quản lý như hai artifact khác nhau.

## 9. Bàn giao để người nhận có thể điều tra ngay

Một gói đã rà cần đi cùng mô tả ngắn về sự cố, câu hỏi còn mở và giới hạn bằng chứng. Không để người nhận phải suy mục tiêu từ hàng nghìn dòng logs hoặc tự đoán timezone của ảnh chụp.

### 9.1. Mẫu nội dung case

```text
Triệu chứng:
Logs của service checkout-api trên NODE_A không xuất hiện trong cửa sổ đã ghi.
Metrics cùng node vẫn cập nhật.

Thời gian:
Khoảng lỗi: 2026-11-30 03:10–03:25 UTC.
Thu diagnostic/flare: 03:18–03:21 UTC, trong lúc lỗi còn tái hiện.

Nguồn và phiên bản:
Agent chính trên NODE_A; ghi version, nền tảng và cách triển khai.
Site và môi trường: ghi giá trị đã được xác nhận.

Thay đổi gần sự cố:
Có thay đổi proxy lúc 03:05 UTC; chưa kết luận đây là nguyên nhân.

Bằng chứng gửi:
Bản flare đã rà, status cần thiết và một log excerpt có timezone.
Host/proxy đã đổi thành nhãn nhất quán.
Không gửi payload ứng dụng và bảng ánh xạ nội bộ.

Điều đã kiểm tra:
Status ghi retry; lỗi timeout nằm trong cửa sổ sự cố.
Mô tả kết quả diagnostic thực tế, không suy từ triệu chứng.

Câu hỏi cần hỗ trợ:
Cần phân biệt cấu hình proxy với đường kết nối logs intake.

Giới hạn:
Không có diagnostic của các nodes khác.
Chưa có bằng chứng đủ để quy lỗi cho backend hoặc kết luận mất dữ liệu vĩnh viễn.
```

Đây là tình huống giả để minh họa cách bàn giao. Khi áp dụng, thay bằng kết quả quan sát thực tế; không giữ một câu “đã kiểm tra” chỉ vì nó có trong mẫu.

### 9.2. Gửi đúng nơi và ghi nhận kết quả

Đối chiếu case, organization/site, người nhận và phương thức đính kèm theo hướng dẫn Support đang dùng. Đường dẫn file hoặc tên một room hỗ trợ không tự chứng minh người nhận đúng hoặc có quyền xem nội dung.

Trước khi gửi, xác nhận file được chọn là bản đã rà cuối. Sau khi gửi, ghi thời gian, tên artifact và xác nhận nhận file. Chỉ có lệnh chạy xong hoặc tiến trình upload kết thúc chưa chứng minh người hỗ trợ đã có đủ dữ liệu để mở và điều tra.

Nếu upload thất bại, giữ archive và lỗi tương ứng. Khi chuyển sang kênh khác, dùng đúng bản đã kiểm tra; không lấy nhanh một file cùng tên trong thư mục tạm mà chưa đối chiếu.

### 9.3. Ghi kết luận theo mức bằng chứng

Một flare có timeout không tự chứng minh Datadog intake đang lỗi. Một diagnostic thành công sau khi restart cũng không phủ nhận lỗi xảy ra trước đó. Giữ riêng ba nội dung: điều đã quan sát, điều suy ra và điều còn cần xác minh.

Ví dụ:

| Loại phát biểu | Cách viết |
| --- | --- |
| Quan sát | Logs Agent ghi timeout tới đích đã chỉ định lúc 03:14 UTC |
| Giả thuyết | Thay đổi proxy trước đó có thể liên quan |
| Chưa biết | Chưa có phép thử phân biệt firewall, proxy và DNS ở thời điểm lỗi |
| Bước tiếp theo | Thu một phép thử phù hợp từ đúng nguồn khi lỗi tái hiện |

Cách ghi này giúp ticket tiếp tục được điều tra ngay cả khi người trực đã đổi ca.

## 10. Những tình huống thường làm giảm chất lượng bằng chứng

### 10.1. Debug đã bật nhưng logs cần thiết bị rotation

Đội bật debug rộng rồi chờ lâu mới thu file. Archive cuối có nhiều dòng mới nhưng mất đoạn lỗi ban đầu. Vấn đề là kế hoạch thời gian và dung lượng, không phải cứ tạo flare mới là khôi phục được dữ liệu cũ.

Đặt cửa sổ thu rõ, theo dõi log volume và chuyển bằng chứng cần thiết tới nơi giữ phù hợp trong lúc còn tồn tại. Ghi phần đã mất; không ghép một đoạn tái hiện khác rồi mô tả như lần lỗi đầu tiên.

### 10.2. Flare lấy nhầm thành phần trong pod

Ứng dụng thiếu traces nhưng flare chỉ có Agent chính, còn dedicated Trace Agent là container khác. Người nhận không thấy lỗi receiver và khó phân biệt tracer với Agent.

Đối chiếu đường gửi từ application instance tới receiver cụ thể, rồi thu đúng thành phần theo deployment. Chỉ mở rộng sang Node/Cluster Agent khác khi có câu hỏi về đường đó.

### 10.3. Rà kỹ archive nhưng đính kèm thêm raw log chưa kiểm tra

Flare đã được xử lý, nhưng người gửi đính kèm thêm một log ứng dụng để minh họa. Log này có request URL và customer identifier chưa được xem xét.

Đưa tất cả attachments vào cùng quy trình rà. Một gói đã kiểm tra không tạo ra đảm bảo cho file được thêm sau. Nếu bổ sung dữ liệu trong một trao đổi tiếp theo, xem đó là một lần bàn giao mới.

### 10.4. Che quá nhiều khiến không thể phân biệt hai giả thuyết

Cả proxy, hostname và certificate name đều bị thay thành cùng nhãn `REDACTED`. Support không còn biết hai dòng đang nói tới một hay nhiều đích.

Dùng nhãn có quan hệ nhất quán và giữ port, loại lỗi, timestamp theo mục tiêu điều tra. Nếu phải bỏ một trường quan trọng, ghi giới hạn để người nhận biết cần đặt câu hỏi nào tiếp theo.

### 10.5. Archive bị thay sau khi người khác đã phê duyệt nội bộ

Một người rà bản A, người khác thêm profile rồi dùng cùng tên file. Hồ sơ nói “đã rà” nhưng không còn chỉ tới cùng nội dung.

Tạo phiên bản artifact mới và rà phần mới cùng gói cuối. Dùng tên, mốc thời gian và hash để đối chiếu nội dung, không dùng việc file có cùng tên như bằng chứng đồng nhất.

## 11. Bài thực hành: thu đủ bằng chứng, giữ một ranh giới chia sẻ rõ ràng

Thực hành trong môi trường kiểm thử có Agent và dữ liệu giả. Nếu chưa có môi trường để chạy lệnh, có thể thực hành phần lập kế hoạch và rà một gói mẫu nội bộ đã chuẩn bị cho học tập; không dùng archive sản xuất để thay thế chỉ vì dễ lấy.

### 11.1. Đề bài

Service `checkout-demo` vẫn phục vụ, nhưng một nguồn logs trên `NODE_A` xuất hiện chậm sau thay đổi proxy. Metrics tiếp tục cập nhật. Bạn cần bàn giao bằng chứng cho một người hỗ trợ khác mà không đưa credentials, định danh người dùng hoặc payload thật vào bản chia sẻ.

Sản phẩm thực hành gồm một hồ sơ thu, một bản bằng chứng đã rà và nội dung case ngắn. Không cần upload ra ngoài để hoàn thành bài tập.

### 11.2. Thực hiện theo thứ tự

1. Viết triệu chứng, cửa sổ sự cố, timezone, nguồn và giả thuyết còn mở.
2. Ghi version, lấy status và xem help của diagnostic/flare trên Agent được chọn.
3. Lập danh sách dữ liệu có thể đi vào gói; chọn cách thay thế giữ được quan hệ giữa host và proxy.
4. Chỉ thu diagnostic hoặc debug bổ sung nếu status hiện có chưa trả lời câu hỏi.
5. Nếu bật debug, ghi mức ban đầu, cửa sổ thu và cách khôi phục; kết thúc thu thì khôi phục.
6. Tạo flare qua luồng có thể giữ điểm dừng trước upload; không dùng tự xác nhận gửi.
7. Rà cấu trúc, logs, cấu hình, metadata và mọi file bổ sung.
8. Tạo bản chia sẻ, mở lại archive cuối và đối chiếu các thay đổi.
9. Ghi hash nếu dùng để quản lý bàn giao; soạn case nêu rõ quan sát và giới hạn.
10. Kiểm tra lại trạng thái Agent và những thay đổi debug sau thực hành.

Không cần tạo lỗi trên toàn hệ thống để có một bài thực hành. Một phép thử có kiểm soát với dữ liệu giả và một instance đại diện đủ để học cách thu, rà và bàn giao.

### 11.3. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng người học cần trình bày |
| --- | --- |
| Đúng phạm vi | Chỉ rõ nguồn, thành phần, thời gian và mục tiêu điều tra |
| Đúng công cụ | Giải thích vì sao chọn status, diagnose, logs hoặc flare |
| Rà trước chia sẻ | Nêu loại dữ liệu đã xem và giới hạn của scrubbing/tìm kiếm |
| Giữ giá trị chẩn đoán | Còn timeline, loại lỗi và quan hệ nguồn/đích cần thiết |
| Đúng file cuối | Archive đã mở lại, tên/version và hash nếu có khớp hồ sơ |
| Khôi phục vận hành | Debug và cấu hình tạm đã trở về trạng thái dự kiến |
| Bàn giao rõ | Người nhận biết điều đã thấy, điều chưa biết và bước cần hỗ trợ |

Nếu chưa giải thích được `--local` khác quyết định upload ở đâu, hoặc chưa biết file nào thực sự đã được rà, tiếp tục phần lập quy trình trước khi thực hiện một lần gửi thật.

## 12. Kết thúc thu thập và quản lý dữ liệu còn lại

Sau bàn giao, xác nhận những thay đổi tạm không tiếp tục tạo dữ liệu ngoài kế hoạch. Kiểm tra log level, cấu hình tracer, các phiên stream/capture và những deployment settings đã thay đổi. Ghi kết quả vào hồ sơ sự cố để ca trực sau không phải đoán.

Quản lý bản gốc, bản làm việc, bản cuối và các bản sao theo quy định lưu giữ của đội. Xác định file nào còn cần cho case đang mở và file nào đã hết mục đích; không để thư mục tạm trở thành kho diagnostic không có owner. Việc dọn file phải theo phạm vi đã xác minh, tránh xóa bằng mẫu tên rộng khi có nhiều lần thu.

Nếu trong quá trình rà phát hiện credential thật đã đi tới nơi không phù hợp, dừng việc chia sẻ tiếp bản đó và báo người chịu trách nhiệm theo quy trình xử lý của tổ chức. Chỉ xóa một chuỗi trong lần gửi tiếp theo không làm thay đổi những bản đã được chia sẻ trước đó.

Một lần thu hoàn chỉnh giúp người nhận nối được câu hỏi với đúng bằng chứng và biết giới hạn của nó. Giá trị của flare nằm ở dữ liệu cần thiết, thời gian đúng, nguồn đúng và bản bàn giao đã được kiểm tra.
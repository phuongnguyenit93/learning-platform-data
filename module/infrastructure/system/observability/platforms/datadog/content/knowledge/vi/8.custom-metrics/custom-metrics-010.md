# Kiểm tra mất gói, queue đầy và chi phí do cardinality

Một ứng dụng báo đã gửi metrics nhưng biểu đồ có khoảng trống. Tăng kích thước queue giúp được một lúc rồi lỗi quay lại. Cùng thời điểm, số custom metrics tăng sau khi thêm request ID. Đây có thể là nhiều vấn đề liên quan, nhưng không nên gộp tất cả thành “Datadog mất gói”.

Đường custom metrics gồm nhiều chặng: mã phát dữ liệu, buffer client, socket, hệ điều hành, DogStatsD, tổng hợp và chuyển tiếp. Mỗi chặng có thể có giới hạn khác nhau. Cardinality cao còn làm tăng số ngữ cảnh phải xử lý và mức sử dụng dù số request nghiệp vụ không đổi.

Bài học hướng dẫn khoanh vùng theo bằng chứng, đối soát đúng đơn vị và chọn biện pháp khắc phục. Các con số về tốc độ, queue và series là mô hình minh họa, không phải giới hạn mặc định hoặc công thức hóa đơn của Datadog.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt mất ở client, mất trên đường UDP, lỗi parse và lỗi chuyển tiếp.
- Xác định queue nào đang đầy thay vì tăng mọi buffer.
- Đọc bộ đếm tích lũy theo khoảng thời gian và nhận diện reset.
- Đối chiếu số sự kiện, dòng metric, datagram và chuỗi dữ liệu đúng phạm vi.
- Giải thích vì sao cardinality có thể ảnh hưởng đồng thời CPU, bộ nhớ, queue và chi phí.
- Thực hiện một phép thử nhỏ có tập tag hữu hạn.
- Chọn hành động phù hợp với điểm nghẽn đã xác nhận.

Bạn nên hiểu UDP DogStatsD không cung cấp ACK cho mỗi metric và counter có thể được chuẩn hóa thành rate ở Datadog.

## 2. Vẽ toàn bộ đường dữ liệu trước khi đo

```mermaid
flowchart LR
    A[Sự kiện ứng dụng] --> B[Instrumentation tạo metric]
    B --> C[Buffer hoặc queue client]
    C --> D[Socket gửi]
    D --> E[UDP và queue nhận hệ điều hành]
    E --> F[DogStatsD nhận và parse]
    F --> G[Tổng hợp theo ngữ cảnh tag]
    G --> H[Queue và chuyển tiếp]
    H --> I[Datadog và truy vấn]
```

Không phải client hay phiên bản nào cũng có cùng số queue hoặc cùng tên bộ đếm. Sơ đồ là bản đồ trách nhiệm để xác định cần tìm bằng chứng ở đâu.

### Những điểm có thể làm dữ liệu không tới kết quả

| Chặng | Ví dụ cần kiểm tra |
| --- | --- |
| Instrumentation | Không đi qua nhánh phát metric, lỗi trước khi ghi nhận, sampling |
| Client | Queue đầy, giới hạn batch, chính sách drop hoặc lỗi tạo payload |
| Socket và mạng | Sai đích, UDP bị chặn, datagram quá lớn hoặc mất trên đường |
| Hệ điều hành nhận | Buffer nhận không theo kịp tốc độ đến |
| DogStatsD | Parse lỗi, giới hạn xử lý hoặc dữ liệu bị loại |
| Tổng hợp | Quá nhiều ngữ cảnh, áp lực tài nguyên hoặc cấu hình không đúng |
| Chuyển tiếp | Backlog, retry, xác thực, site hoặc kết nối ra ngoài |
| Truy vấn | Sai organization, thời gian, tag, đơn vị hoặc cách tổng hợp |

Một điểm trống trên biểu đồ không xác định được dòng nào trong bảng. Cần bằng chứng theo từng chặng.

## 3. “Đã gửi” có thể là những mốc khác nhau

Trong mã ứng dụng, một hàm gọi metrics có thể chỉ mới đưa bản ghi vào queue. Client có thể chưa gọi socket. Socket báo gửi được cũng chưa xác nhận Agent nhận.

Hãy dùng thuật ngữ rõ:

```text
Metric đã được tạo trong mã.
Metric đã được client chấp nhận.
Datagram đã được chuyển cho thao tác gửi cục bộ.
Agent đã nhận datagram.
Payload đã parse thành metric.
Dữ liệu đã được chuyển tiếp.
Metric đã xuất hiện trong phép truy vấn đúng phạm vi.
```

Không dùng một bộ đếm ở mốc đầu để khẳng định mọi mốc sau đều thành công.

### Không nhận ACK nên retry mù có thể gây trùng

Với UDP cơ bản, bên gửi thường không biết một datagram cụ thể đã tới hay chưa. Tự gửi lại chỉ vì chưa thấy biểu đồ có thể tạo trùng khi gói trước đã đến nhưng dữ liệu còn đang xử lý.

Counter bị gửi lặp có thể tăng số đếm theo pipeline. Nếu cần đảm bảo xử lý từng sự kiện với khử trùng, phải chọn cơ chế phù hợp với yêu cầu đó, không bổ sung retry mù vào telemetry UDP.

## 4. Đối soát đúng đơn vị

Các đại lượng sau không có cùng đơn vị:

| Đại lượng | Ví dụ |
| --- | --- |
| Sự kiện nghiệp vụ | 100 request hoàn tất |
| Lần gọi client | 100 lần increment hoặc ít hơn nếu đã batch số lượng |
| Dòng metric | Một datagram có thể có nhiều dòng |
| Datagram | Đơn vị gửi UDP |
| Ngữ cảnh tổng hợp | Tổ hợp tên metric và chiều liên quan |
| Metric đầu ra | Histogram có thể sinh nhiều kết quả |
| Giá trị truy vấn | Có thể là rate, count trong cửa sổ hoặc gauge |

Nếu 100 dòng được đóng thành 10 datagram, Agent nhận 9 datagram không có nghĩa chỉ mất một metric. Cần biết nội dung từng gói và việc parse.

Nếu mỗi gói thử có đúng 10 dòng counter increment 1, cùng tag, và giả định một gói mất còn mọi dòng khác hợp lệ, phần nhận được là 90 increment. Nhưng phép đếm gói trong môi trường có lưu lượng khác chưa tự chứng minh giả định đó.

Số gói nhận bằng số gói gửi cũng không chứng minh từng gói là duy nhất và không thiếu gói cụ thể. UDP có thể có đặc tính lặp hoặc thứ tự khác; phép đối soát tổng chỉ là một loại bằng chứng.

### Đừng so rate trực tiếp với số increment

Counter DogStatsD có thể được chuẩn hóa theo giây. Nếu gửi 10 increment trong một khoảng rồi thấy giá trị 1 request/giây, cần đọc cửa sổ và truy vấn trước khi kết luận mất 9 sự kiện.

Sử dụng cách biểu diễn count/rate phù hợp, giữ khoảng đủ bao phủ flush và chuyển tiếp, đồng thời kiểm tra sampling.

## 5. Xác định queue đang nói tới là queue nào

| Queue hoặc buffer | Chứa gì theo mô hình tương ứng? | Khi đầy có thể xảy ra gì? |
| --- | --- | --- |
| Client metrics | Bản ghi hoặc batch chờ gửi | Drop, chặn hoặc xử lý khác theo client |
| Socket / hệ điều hành | Datagram hoặc dữ liệu chờ nhận | Lỗi hoặc bỏ gói theo hệ điều hành |
| Agent xử lý đầu vào | Dữ liệu chờ parse hoặc xử lý | Tăng trễ hoặc drop theo giới hạn |
| Tổng hợp | Trạng thái các ngữ cảnh metric | Tăng bộ nhớ và thời gian xử lý |
| Forwarder | Payload chờ gửi tới đích | Retry, backlog, giới hạn lưu và có thể mất dữ liệu |

Kích thước một queue có thể được đo bằng bản ghi, byte, gói hoặc payload. Không chuyển trực tiếp một con số giữa các lớp mà không đọc đơn vị.

Tên tùy chọn và telemetry tùy client, Agent, hệ điều hành cùng phiên bản. Trước khi sửa, ghi rõ thành phần, giới hạn, chính sách khi đầy và bằng chứng hiện tại.

## 6. Mô hình queue giúp phân biệt burst và quá tải kéo dài

Ký hiệu:

```text
λ: tốc độ dữ liệu tới queue.
μ: tốc độ xử lý ra khỏi queue.
B: dung lượng queue.
Q0: lượng đã có khi bắt đầu quan sát.
```

Nếu `λ > μ` kéo dài, queue tăng theo chênh lệch trong mô hình đơn giản. Thời gian xấp xỉ tới khi đầy:

```text
(B - Q0) / (λ - μ)
```

Ví dụ một queue client được đo bằng bản ghi metric:

```text
Tới: 20.000 bản ghi/giây.
Xử lý: 18.000 bản ghi/giây.
Queue trống, dung lượng: 10.000 bản ghi.

Thời gian tới đầy ≈ 10.000 / 2.000 = 5 giây.
```

Tăng queue lên 20.000 chỉ kéo dài thời gian đệm trong cùng mô hình. Nó không giải quyết việc tốc độ xử lý thấp hơn tốc độ đến.

### Khi tăng buffer có thể giúp

Một burst ngắn vượt mức xử lý nhưng sau đó có thời gian xả hết có thể phù hợp với buffer lớn hơn trong ngân sách tài nguyên.

### Khi cần sửa năng lực hoặc dữ liệu

Nếu quá tải kéo dài, cần giảm công việc không cần thiết, tối ưu cardinality, điều chỉnh batching hoặc xử lý điểm nghẽn đã xác nhận. Tăng buffer liên tục có thể chỉ chuyển lỗi sang bộ nhớ hoặc làm dữ liệu trễ hơn.

Các công thức không phản ánh mọi chính sách drop, backpressure, độ biến thiên hoặc ưu tiên. Dùng chúng để đặt giả thuyết, rồi đo thực tế.

## 7. Thu thập bằng chứng ở client và hệ điều hành

### Client

Tùy thư viện, tìm telemetry về:

- Bản ghi được chấp nhận hoặc bị bỏ.
- Batch hoặc packet đã gửi.
- Queue đạt giới hạn.
- Lỗi socket và kích thước payload.
- Sampling và chính sách khi quá tải.

Không giả định mọi client phát cùng metric nội bộ hoặc bật telemetry mặc định. Kiểm tra khả năng của client đang dùng.

### Hệ điều hành

Có thể dùng công cụ thống kê UDP phù hợp nền tảng để tìm lỗi nhận, không có listener hoặc thiếu buffer. Ví dụ một số môi trường Linux có công cụ như `ss` hoặc `nstat`; Windows có thống kê UDP qua các công cụ hệ thống tương ứng.

Cần hiểu phạm vi số liệu. Một bộ đếm UDP toàn host có thể bao gồm ứng dụng khác, không riêng DogStatsD. Đối chiếu thời gian, socket và lưu lượng trước khi quy nguyên nhân.

Không dùng một kiểm tra TCP tới cùng số cổng làm bằng chứng đầu vào UDP hoạt động.

### Đọc bộ đếm theo khoảng

Bộ đếm drop hoặc error tích lũy còn lớn sau khi sự cố kết thúc. Cần xem nó có tiếp tục tăng trong cửa sổ điều tra không.

Nếu tiến trình hoặc host restart, bộ đếm có thể reset. Không diễn giải chênh lệch âm như số gói được “trả lại”; xử lý theo vòng đời bộ đếm.

## 8. Thu thập bằng chứng ở Agent

Trên triển khai phù hợp, trạng thái Agent là điểm bắt đầu:

```bash
sudo datadog-agent status
```

Trong container có thể gọi executable tương ứng qua công cụ triển khai. Chọn đúng Agent nhận dữ liệu từ nguồn đang điều tra.

Tìm các dấu hiệu có ý nghĩa:

- Nhận datagram hoặc metric.
- Parse lỗi hoặc payload không hợp lệ.
- Drop hay giới hạn có được báo cáo không.
- Áp lực CPU, bộ nhớ và số ngữ cảnh.
- Lỗi chuyển tiếp, retry hoặc dữ liệu đang chờ.

Không yêu cầu một tên trường cố định cho mọi phiên bản. Đọc ý nghĩa và phạm vi bộ đếm từ output cùng khả năng telemetry thực tế.

### Nhận gói khác parse thành công

Một payload sai type hoặc sai dấu phân cách có thể tới Agent nhưng không tạo metric như mong đợi. Đây là lỗi dữ liệu, không phải mất UDP trên mạng.

### Thu thập thành công khác gửi tới Datadog

Agent có thể nhận và tổng hợp bình thường nhưng không gửi được do DNS, proxy, TLS, API key hoặc site. Khi đó, tăng UDP receive buffer không sửa chặng chuyển tiếp.

Đệm và retry có giới hạn theo pipeline. Không coi Agent là kho có thể giữ mọi metric qua một sự cố kéo dài bất kỳ.

## 9. Cardinality làm tăng công việc theo một chiều khác

So sánh hai trường hợp cùng 10.000 increment trong một cửa sổ:

```text
A:
Cùng tên metric và cùng tập tag.

B:
Mỗi increment có một request_id riêng.
```

Ở A, nhiều sự kiện có thể được tổng hợp vào một ngữ cảnh trong mô hình đơn giản. Ở B, có thể có 10.000 ngữ cảnh khác nhau cho cùng metric.

Số packet chưa chắc tăng tương ứng nếu batching khác, nhưng bộ tổng hợp phải quản lý nhiều tổ hợp hơn. Payload cũng có thể dài hơn do tag ID.

Tác động có thể gồm:

- Tăng bộ nhớ trạng thái.
- Tăng CPU parse và tổng hợp.
- Tăng dữ liệu đầu ra hoặc công việc chuyển tiếp.
- Khó sử dụng truy vấn và monitor theo nhóm.
- Tăng mức sử dụng metrics theo mô hình sản phẩm.

Đây là lý do cardinality có thể vừa là vấn đề chi phí vừa góp phần vào áp lực queue. Tuy nhiên, không kết luận cardinality là nguyên nhân chỉ từ việc CPU tăng; cần đối chiếu thời điểm và nguồn tag.

## 10. Ước lượng số tổ hợp và chi phí đúng phạm vi

Giả sử một metric có 5 route, 3 lớp kết quả và 4 nguồn host trong cùng môi trường, dịch vụ. Nếu mọi kết hợp đều xuất hiện, có tối đa 60 tổ hợp theo các chiều đã nêu.

Nếu mỗi request bổ sung ID riêng, số tổ hợp thực tế phụ thuộc những request đã xảy ra. Không nhân 60 với tổng request nếu mỗi request chỉ thuộc một route, trạng thái và host cụ thể.

Cần đo:

```text
Tên metric và loại.
Các tag thực sự có.
Số tổ hợp trong khoảng sử dụng.
Nguồn nào phát tag động.
Metric dẫn xuất hoặc phân vị được tạo thêm.
```

Histogram có thể tạo nhiều metric tổng hợp. Distribution và các khả năng quản lý tag có mô hình riêng. Không xem số ngữ cảnh đơn giản là hóa đơn chính xác.

### Những cách không giải quyết tận gốc

- Bỏ group-by trên dashboard nhưng vẫn gửi ID.
- Hash request ID mà mỗi ID vẫn tạo giá trị riêng.
- Giới hạn top nhóm hiển thị.
- Tăng sample rate hoặc buffer mà không xem số chiều.

Nếu cần giảm chiều, sửa nguồn phát hoặc cấu hình xử lý có hiệu lực, rồi xác nhận bằng dữ liệu sử dụng thực tế. Các cấu hình cardinality cho metadata tự động không tự loại mọi tag ID do ứng dụng gửi tường minh.

## 11. Phép thử nhỏ để xác nhận đường counter

Giả định bạn có một Agent lab đã bật DogStatsD và biết chính xác host, port. Thay hai giá trị đầu theo môi trường đã được xác nhận; không dùng endpoint production chưa được giao.

```powershell
$dogstatsdHost = '127.0.0.1'
$dogstatsdPort = 18125
$line = 'lab.pipeline_probe:1|c|#env:lab,service:metric-probe,phase:baseline'
$bytes = [System.Text.Encoding]::UTF8.GetBytes($line)
$udpClient = [System.Net.Sockets.UdpClient]::new()

try {
    1..10 | ForEach-Object {
        [void]$udpClient.Send(
            $bytes,
            $bytes.Length,
            $dogstatsdHost,
            $dogstatsdPort
        )
    }
}
finally {
    $udpClient.Dispose()
}
```

Đây là mười thao tác gửi nhỏ, không phải stress test. Tag `phase` có tập giá trị hữu hạn; không tạo một ID mới cho từng payload.

Ghi thời gian, trạng thái Agent trước và sau, lỗi client nếu có và kết quả tại Datadog. Bộ đếm nhận toàn Agent có thể gồm lưu lượng nền, nên không mặc định chênh lệch bộ đếm bằng riêng phép thử.

Một hình dạng truy vấn count có thể dùng cho metric phù hợp:

```text
sum:lab.pipeline_probe{env:lab,service:metric-probe,phase:baseline}.as_count()
```

Chọn khoảng bao phủ đúng flush và chuyển tiếp. Nếu kết quả khác mười, kiểm tra kiểu, sampling, thời gian, tag, parse và pipeline trước khi gọi đó là mất gói.

Không tiếp tục tăng tốc độ thử chỉ vì chưa thấy dữ liệu. Xác định chặng cuối đã có bằng chứng trước.

## 12. Chọn hành động theo điểm nghẽn

| Bằng chứng | Hành động cần xem xét | Điều cần kiểm tra sau đó |
| --- | --- | --- |
| Client bỏ do queue đầy | Giảm công việc phát không cần thiết, batching hoặc giới hạn phù hợp theo client | Drop mới, tài nguyên và tác động lên ứng dụng |
| UDP receive buffer bị áp lực | Kiểm tra tốc độ tới, năng lực đọc và cấu hình buffer đúng lớp | Lỗi nhận, CPU và dữ liệu đầu cuối |
| Parser lỗi | Sửa payload, type, encoding hoặc batching | Payload parse được và metric đúng ngữ nghĩa |
| Context tăng do tag động | Loại chiều không cần thiết ở nguồn hoặc cơ chế được hỗ trợ | Số tổ hợp, truy vấn cần giữ và mức sử dụng |
| Forwarder lỗi mạng hoặc xác thực | Sửa chặng ra ngoài, site hoặc thông tin xác thực theo bằng chứng | Backlog, lỗi mới và dữ liệu mới |
| Quá tải kéo dài | Xác định giới hạn xử lý, tối ưu hoặc phân phối hợp lý | Có đạt tốc độ và freshness mục tiêu không? |

Tăng tài nguyên có thể hữu ích khi đã xác định đúng điểm nghẽn. Nếu vấn đề là một tag không giới hạn, chỉ tăng bộ nhớ có thể kéo dài thời gian trước khi gặp lại.

Chuyển sang cơ chế như Unix domain socket khi phù hợp có thể thay đổi đặc tính đường gửi. Nó không tự sửa mọi queue, payload sai hoặc cardinality; cần kiểm tra lại đường dữ liệu cùng giới hạn của cơ chế mới.

## 13. Theo dõi phục hồi và phần dữ liệu có thể đã mất

Sau sửa, xác nhận:

- Bộ đếm lỗi hoặc drop không tiếp tục tăng ngoài mức cần xem xét.
- Queue giảm theo điều kiện xử lý và không liên tục chạm giới hạn.
- Dữ liệu mới tới đúng nơi với freshness phù hợp.
- CPU, bộ nhớ và tải ứng dụng ổn định trong phạm vi đại diện.
- Tập tag và số tổ hợp đã đạt thiết kế.

Dữ liệu mới tốt không chứng minh mọi dữ liệu cũ đã được gửi bù. Datagram đã mất trước điểm nhận thường không thể tự được Agent khôi phục từ thông tin chưa từng nhận.

Backlog gửi lại thành công cũng chưa chứng minh những phần bị loại khi vượt giới hạn còn tồn tại. Ghi rõ khoảng có thể thiếu thay vì coi biểu đồ liên tục sau phục hồi là lịch sử hoàn chỉnh.

### Chi phí giảm chưa đủ chứng minh khỏe

Nếu pipeline đang drop nhiều, mức dữ liệu tới backend có thể thấp đi. Một con số sử dụng thấp không tự là kết quả tối ưu tốt.

Đánh giá chi phí cùng độ bao phủ, tính đúng và câu hỏi vận hành còn được đáp ứng.

## 14. Thiết kế giám sát chính pipeline metrics

Những tín hiệu cần xem xét tùy khả năng hỗ trợ:

- Lỗi hoặc drop mới theo cửa sổ.
- Queue, backlog và tuổi dữ liệu chờ.
- Tốc độ nhận, parse và chuyển tiếp.
- CPU, bộ nhớ của client hoặc Agent.
- Số ngữ cảnh và mức sử dụng theo metric hoặc nhóm sở hữu.
- Tín hiệu freshness hoặc phép thử nhỏ định kỳ nếu có nhu cầu vận hành rõ.

Ngưỡng cần dựa trên mức nền, tính chất nguồn và tác động. Không dùng một ngưỡng queue chung cho mọi đơn vị hoặc thành phần.

Nếu telemetry theo dõi pipeline đi qua chính pipeline đang lỗi, cần hiểu khả năng bị mất cùng lúc. Một góc kiểm tra độc lập có thể giúp phân biệt ứng dụng ngừng hoạt động với đường quan sát suy giảm.

## 15. Mẫu báo cáo điều tra

```text
Nguồn ứng dụng / client / phiên bản:
Agent và topology:
Organization / site:
Khoảng thời gian và múi giờ:

Đơn vị đối soát: sự kiện / dòng / datagram / context / giá trị query
Sampling và batching:
Tag cùng cardinality đã quan sát:

Client: accepted / drop / lỗi
Hệ điều hành: bằng chứng có phạm vi rõ
Agent: nhận / parse / ngữ cảnh / tài nguyên
Forwarder: lỗi / backlog / giới hạn
Datadog: tên metric, tag, kiểu và truy vấn

Chặng cuối đã xác nhận:
Giả thuyết được ủng hộ:
Hành động và kết quả:
Khoảng dữ liệu có thể thiếu:
Mức sử dụng trước và sau theo cùng phạm vi:
```

Không đưa API key, token hoặc toàn bộ cấu hình chứa secret vào báo cáo. Dùng tham chiếu và nội dung lỗi đã che thông tin nhạy cảm.

## 16. Bài tập thực hành tư duy

Một ứng dụng tăng từ 5.000 lên 20.000 bản ghi metric mỗi giây. Client xử lý khoảng 18.000 bản ghi mỗi giây trong điều kiện quan sát. Queue có dung lượng 10.000 bản ghi và ban đầu trống. Cùng lúc, mỗi request được thêm một tag ID riêng.

Hãy trả lời:

1. Theo mô hình đơn giản, queue đầy sau khoảng bao lâu?
2. Tăng gấp đôi queue có sửa được quá tải kéo dài không?
3. Cần bằng chứng gì để biết drop ở client, kernel hay Agent?
4. Vì sao request ID có thể tăng tài nguyên xử lý dù số packet không tăng tương ứng?
5. Những đơn vị nào không được so trực tiếp với nhau?
6. Làm sao giữ khả năng tìm request riêng mà bỏ ID khỏi metric tổng hợp?
7. Sau sửa, cần kiểm tra gì để xác nhận cả chất lượng dữ liệu và mức sử dụng?
8. Có thể kết luận dữ liệu đã mất sẽ tự được gửi bù không?

Bài làm đạt yêu cầu khi tách queue theo lớp, không dùng retry mù làm giải pháp và đánh giá cardinality bằng tổ hợp thực tế.

## 17. Tự kiểm tra

1. Vì sao một hàm metrics trả về thành công chưa chứng minh Agent nhận?
2. Mất UDP khác lỗi parse và forwarder backlog ra sao?
3. Vì sao số datagram, dòng metric và increment không thể luôn so một-một?
4. Bộ đếm lỗi tích lũy cần được đọc cùng thời gian và reset như thế nào?
5. Khi nào tăng buffer có ích và khi nào chỉ trì hoãn lỗi?
6. Cardinality có thể tác động pipeline ở những chặng nào?
7. Bỏ group-by hoặc hash ID có tự giảm số tổ hợp đã gửi không?
8. Bằng chứng nào xác nhận phục hồi, và điều gì vẫn có thể không khôi phục được?
9. Vì sao chi phí thấp hơn chưa đủ để chứng minh tối ưu thành công?

Hãy trả lời theo từng chặng và đơn vị đo. Cách kiểm tra này giúp cải thiện custom metrics bằng bằng chứng, giữ đường thu thập có thể vận hành và tránh đánh đổi độ bao phủ chỉ để làm biểu đồ hoặc mức sử dụng trông đẹp hơn.

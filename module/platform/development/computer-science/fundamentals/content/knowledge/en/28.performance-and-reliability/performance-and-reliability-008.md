# Quá tải, hàng đợi, giới hạn tài nguyên và từ chối công việc

Trong chương **Hiệu năng và tin cậy**, một bài toán quan trọng là: *hệ thống nên làm gì khi số công việc đến vượt quá năng lực xử lý?* Cố gắng nhận mọi yêu cầu có vẻ thân thiện, nhưng nếu tài nguyên hữu hạn, hàng đợi sẽ dài ra, thời gian chờ tăng, request hết hạn và các lần thử lại có thể tạo thêm tải. Cuối cùng, cả những yêu cầu vốn có thể phục vụ cũng thất bại.

Một hệ thống đáng tin cậy cần biết **khả năng phục vụ**, **lượng công việc đang chờ**, **giới hạn tài nguyên** và **thời điểm phải từ chối hoặc trì hoãn công việc mới**. Đây là nơi các khái niệm khoa học máy tính như thuật toán, cấu trúc dữ liệu hàng đợi, trạng thái, lập lịch, đồng thời, hệ điều hành, mạng và cơ sở dữ liệu gặp nhau trong vận hành thực tế.

## 1. Phân biệt tải, công suất và quá tải

**Tải (load)** mô tả lượng công việc mà hệ thống phải tiếp nhận và xử lý. Có thể đo bằng số yêu cầu mỗi giây, số sự kiện, byte dữ liệu, công việc tính toán hoặc số giao dịch. Cần mô tả *loại công việc* vì hai request có thể tiêu tốn tài nguyên rất khác nhau.

**Công suất phục vụ (capacity)** là lượng công việc hệ thống có thể hoàn thành trong một điều kiện tài nguyên và mục tiêu chất lượng nhất định. Công suất không chỉ do CPU quyết định: kết nối cơ sở dữ liệu, bộ nhớ, đĩa, mạng, khóa chia sẻ và dịch vụ bên ngoài đều có thể đặt giới hạn.

**Quá tải (overload)** xảy ra khi nhu cầu vượt khả năng phục vụ đủ lâu, hoặc khi một tài nguyên hữu hạn bị sử dụng đến mức hệ thống không còn đáp ứng mục tiêu về độ trễ, tỷ lệ lỗi hoặc tính đúng đắn.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Lưu lượng đến | Bao nhiêu công việc được gửi tới? | 120 request/giây |
| Thông lượng hoàn thành | Bao nhiêu công việc xử lý xong? | 100 request/giây |
| Hàng đợi | Bao nhiêu công việc chưa được phục vụ? | 200 request đang chờ |
| Độ trễ | Mỗi công việc mất bao lâu, gồm thời gian chờ? | p95 = 1,5 giây |
| Giới hạn tài nguyên | Thành phần nào không thể tăng vô hạn? | 8 worker, 20 kết nối DB |
| Từ chối nhận thêm | Khi nào hệ thống không nhận công việc mới? | Trả phản hồi quá tải sớm |
| Backpressure | Bên nhận báo cho bên gửi giảm tốc hoặc chờ thế nào? | Dừng lấy message cho tới khi còn chỗ |

Một hệ thống có thể “quá tải” ngay cả khi CPU chưa đầy: ví dụ mọi worker đều chờ cơ sở dữ liệu bị khóa, hoặc pool kết nối đã hết. Vì vậy không thể chỉ nhìn CPU để quyết định còn khả năng nhận thêm hay không.

### 1.1. Mô hình tối giản: tốc độ đến và tốc độ phục vụ

Ký hiệu:

- \(\lambda\): tốc độ công việc đến (đơn vị công việc/giây).
- \(\mu\): tốc độ phục vụ tối đa của một hệ thống hoặc một nhóm worker, trong điều kiện được giả định.
- \(Q(t)\): số công việc đang xếp hàng tại thời điểm \(t\).

Trong mô hình lý tưởng, nếu hàng đợi luôn có việc và không có từ chối, hủy, thay đổi công suất hoặc giới hạn hàng đợi thì khi \(\lambda > \mu\), backlog tăng gần đúng:

\[
\Delta Q \approx (\lambda - \mu)\Delta t
\]

Ví dụ, 120 request/giây đến và hệ thống phục vụ được 100 request/giây, backlog tăng xấp xỉ 20 request mỗi giây. Sau 10 giây, có khoảng 200 request chờ thêm, nếu ban đầu hàng đợi rỗng và các giả định trên giữ nguyên.

Đây là **mô hình giải thích**, không phải số đo bảo đảm cho mọi hệ thống. Trong thực tế, tốc độ đến biến động, một số request bị timeout hoặc bị loại, thời gian xử lý khác nhau, và công suất có thể giảm khi hệ thống tranh chấp tài nguyên.

Nếu \(\lambda < \mu\) về trung bình, hệ thống *có thể* hoạt động ổn định trong điều kiện thích hợp, nhưng một đợt tải đột biến vẫn tạo hàng đợi. Công suất trung bình còn dư cũng không bảo đảm không có request chậm, nhất là khi thời gian xử lý phân tán rộng.

### 1.2. Độ trễ chờ khác thời gian xử lý

Một request thường trải qua hai giai đoạn:

\[
T_{\text{response}} = T_{\text{wait}} + T_{\text{service}}
\]

- **Thời gian chờ**: nằm trong hàng đợi, đợi worker, đợi kết nối hay đợi khóa.
- **Thời gian phục vụ**: công việc thực sự được thực hiện ở thành phần đang xét.

Nếu một request cần 80 ms để xử lý nhưng phải đợi 2 giây mới tới lượt, tổng thời gian người dùng chờ vẫn khoảng 2,08 giây, chưa tính những bước mạng và ứng dụng ở ngoài phạm vi đo.

Trong kiến trúc nhiều tầng, mỗi tầng có thể có hàng đợi riêng: web server, pool worker, pool kết nối DB, hàng đợi broker hoặc phía dịch vụ bên ngoài. Việc tối ưu thuật toán CPU trong một tầng chỉ giải quyết được một phần nếu điểm nghẽn chính là chờ nơi khác.

## 2. Vì sao hàng đợi là tài nguyên hữu hạn?

Hàng đợi (queue) là cấu trúc dữ liệu quản lý công việc chưa được xử lý. Nó giúp hệ thống hấp thụ dao động tải ngắn và tách nhịp của bên gửi khỏi bên nhận. Nhưng **hàng đợi không tạo thêm công suất xử lý**.

```mermaid
flowchart LR
    A[Nguồn công việc] --> B{Chính sách nhận việc}
    B -- Nhận --> C[Hàng đợi có giới hạn]
    C --> D[Nhóm worker]
    D --> E[(Cơ sở dữ liệu / hệ thống ngoài)]
    B -- Quá tải --> F[Từ chối / yêu cầu gửi lại sau]
```

Khi backlog tăng, hệ thống phải trả giá bằng:

1. **Bộ nhớ hoặc không gian lưu trữ** để giữ payload, metadata và trạng thái công việc.
2. **Thời gian chờ**, có thể vượt thời hạn mà người dùng hoặc bên gọi cho phép.
3. **Công việc lỗi thời**, ví dụ báo giá đã hết hiệu lực hoặc người dùng đã hủy thao tác.
4. **Áp lực tài nguyên phụ**, như kết nối, bộ nhớ đệm, timer, file descriptor và bản ghi theo dõi.
5. **Khó phục hồi**, vì khi tải quay về bình thường hệ thống vẫn phải giải quyết backlog tích lũy.

Giả sử hàng đợi có tối đa 200 request và tốc độ xử lý là 100 request/giây khi bận liên tục. Một request ở cuối hàng đợi khoảng 200 công việc có thể phải đợi xấp xỉ 2 giây mới đến lượt, nếu thời gian phục vụ đủ đều và không có ưu tiên hay thay đổi công suất. Đó chỉ là thời gian **chờ xấp xỉ**, còn phải cộng thời gian xử lý của chính request và chi phí ở các tầng khác.

**Bài học:** một hàng đợi dài không có nghĩa hệ thống chịu tải tốt. Nếu SLA/SLO yêu cầu phản hồi trong 500 ms, hàng đợi cho phép chờ nhiều giây có thể đang tích lũy những request không còn cơ hội hoàn thành đúng hạn.

### 2.1. Hàng đợi không giới hạn và hàng đợi giới hạn

| Tiêu chí | Hàng đợi không giới hạn theo cấu hình | Hàng đợi giới hạn (bounded queue) |
| --- | --- | --- |
| Khi tốc độ đến cao hơn phục vụ | Backlog tăng cho tới khi vướng giới hạn thực | Chạm ngưỡng đã xác định |
| Bộ nhớ | Nguy cơ tăng bất thường, hết RAM | Có thể tính ngân sách tài nguyên |
| Độ trễ | Request có thể chờ rất lâu | Có thể chặn mức backlog, nhưng chưa tự đảm bảo deadline |
| Khi đầy | Có thể suy sụp do tài nguyên | Buộc áp dụng chờ, từ chối hoặc chính sách khác |
| Tính dự đoán | Khó hơn dưới quá tải | Rõ hơn nếu có chỉ số và chính sách chấp nhận |

Dù thư viện cho phép queue “không giới hạn”, phần cứng vẫn luôn hữu hạn. Bounded queue biến một giới hạn ngầm có thể gây sập hệ thống thành quyết định có thể theo dõi và kiểm thử.

### 2.2. Chính sách sắp hàng và đánh đổi

- **FIFO (First In, First Out):** công việc đến trước thường được xử lý trước; đơn giản và dễ giải thích nhưng công việc dài có thể khiến việc ngắn chờ.
- **Ưu tiên:** phục vụ công việc quan trọng sớm hơn; cần tránh để công việc ưu tiên thấp bị bỏ đói mãi.
- **Theo deadline:** ưu tiên công việc còn có ích theo thời hạn; không bảo đảm hoàn tất nếu công suất thiếu.
- **Theo nhóm/khách hàng:** đặt quota hoặc chia công suất để một nguồn gửi nhiều không chiếm toàn bộ hệ thống.
- **Thay thế/gộp công việc:** phù hợp một số loại công việc như cập nhật trạng thái mới nhất, nhưng không được làm mất sự kiện mà hợp đồng yêu cầu xử lý từng lần.

Chính sách phù hợp phụ thuộc đặc tính nghiệp vụ. Không thể tùy tiện bỏ đơn thanh toán đã cam kết chỉ vì một sự kiện giao diện mới hơn xuất hiện.

## 3. Một mô hình hàng đợi kinh điển: khi gần đầy tải, thời gian chờ tăng

Để trực giác hóa tác động của mức tải, xét mô hình **M/M/1**: yêu cầu đến theo quá trình Poisson, thời gian phục vụ phân bố mũ, một server, hàng đợi không giới hạn và hệ thống ổn định với \(\lambda < \mu\). Khi ấy, thời gian trung bình trong hệ thống (chờ cộng phục vụ) là:

\[
W = \frac{1}{\mu - \lambda}
\]

Giả sử server có tốc độ phục vụ trung bình \(\mu = 100\) yêu cầu/giây, tức thời gian phục vụ trung bình 10 ms:

| Tốc độ đến \(\lambda\) | Mức sử dụng \(\rho = \lambda/\mu\) | \(W\) trung bình theo M/M/1 |
| ---: | ---: | ---: |
| 50 request/s | 50% | 20 ms |
| 80 request/s | 80% | 50 ms |
| 90 request/s | 90% | 100 ms |
| 95 request/s | 95% | 200 ms |
| 99 request/s | 99% | 1.000 ms |

Ở 99% công suất theo mô hình này, thời gian trung bình có thể gấp 100 lần thời gian phục vụ 10 ms. Điều này không có nghĩa mọi hệ thống ở 99% CPU đều có độ trễ gấp 100: M/M/1 đặt ra những giả định đặc thù và coi tài nguyên mô hình là **một máy phục vụ**, không phải chỉ số CPU của cả cụm.

Điều quan trọng là hiểu **độ trễ tăng phi tuyến khi mức sử dụng tiến gần ngưỡng công suất**, đặc biệt khi tải dao động và công việc có thời gian phục vụ khác nhau. Bởi vậy, thiết kế thường dành dư địa công suất thay vì dựa vào trạng thái luôn hoạt động sát ngưỡng tuyệt đối.

### 3.1. Định luật Little và cách hiểu đúng backlog

Đối với một hệ thống ổn định, trong ranh giới đo được xác định nhất quán:

\[
L = \lambda_{\text{eff}} \times W
\]

- \(L\): số công việc trung bình trong hệ thống.
- \(\lambda_{\text{eff}}\): tốc độ công việc *thực sự đi qua và hoàn tất* ranh giới đó trong trạng thái ổn định.
- \(W\): thời gian trung bình một công việc nằm trong ranh giới đó.

Ví dụ, nếu hệ thống hoàn thành ổn định 80 request/s và mỗi request nằm trong phạm vi đo trung bình 0,25 giây, số request trung bình đang chờ hoặc được xử lý trong phạm vi đó là \(L = 80 \times 0,25 = 20\).

Với hệ thống đang quá tải và backlog tăng mãi, không thể tùy tiện áp dụng các số đo trung bình ngắn hạn như thể hệ thống ổn định. Cũng không nên lấy tốc độ **đề nghị gửi vào** làm \(\lambda_{\text{eff}}\) khi một phần request bị từ chối hoặc bị loại trước ranh giới đo.

## 4. Các giới hạn tài nguyên thường gây quá tải

Hệ thống thực tế có nhiều loại giới hạn, và nút thắt có thể chuyển chỗ sau khi tối ưu.

| Tài nguyên | Dấu hiệu chạm giới hạn | Rủi ro khi vẫn nhận thêm việc |
| --- | --- | --- |
| CPU | Thời gian chạy/đợi CPU tăng, độ trễ tính toán cao | Request chờ, timeout, scheduler quá bận |
| RAM | Bộ nhớ tăng, GC dày, swap hoặc OOM | Bị hệ điều hành dừng tiến trình, mất trạng thái trong RAM |
| Worker/thread | Các slot xử lý đều bận | Công việc chờ lâu, tăng context switch nếu tạo quá nhiều thread |
| Pool kết nối DB | Nhiều request chờ lấy kết nối | Timeout kết nối, tăng áp lực DB |
| Đĩa/IOPS | Độ trễ đọc ghi tăng, queue I/O dài | Ghi chậm, hệ thống lưu trữ mất đáp ứng |
| Mạng/băng thông | Retransmission, queue, saturation | Timeout, giảm throughput thực tế |
| Khóa/giao dịch | Lock wait tăng, deadlock hoặc tranh chấp | Độ trễ dây chuyền, transaction bị hủy |
| Dịch vụ ngoài | Giới hạn quota, trả 429/503, chậm | Retry khuếch đại tải ở tầng khác |
| File descriptor/socket | Hết handle hoặc kết nối | Không thể nhận kết nối mới, lỗi tài nguyên |

Chẳng hạn, tăng số worker từ 8 lên 64 có thể nâng công suất nếu CPU còn dư và các tác vụ chủ yếu chờ I/O độc lập. Nhưng nếu cơ sở dữ liệu chỉ hỗ trợ một số ít truy vấn đồng thời, thêm worker có thể biến thành 64 yêu cầu cùng tranh pool kết nối, làm p95 và p99 xấu đi.

### 4.1. Giới hạn đồng thời khác giới hạn tốc độ

**Giới hạn đồng thời (concurrency limit)** khống chế số công việc được xử lý hoặc giữ tài nguyên cùng lúc. Ví dụ chỉ cho phép tối đa 8 request vào phần thao tác DB tốn tài nguyên.

**Giới hạn tốc độ (rate limit)** khống chế lượng công việc được chấp nhận trong một đơn vị thời gian hoặc theo một chính sách tích lũy token. Ví dụ một người dùng được gửi trung bình 20 yêu cầu/giây và có một mức burst ngắn.

Hai cơ chế giải quyết vấn đề khác nhau:

- Nếu request thường kéo dài 5 giây, nhận 20 request/giây có thể dẫn tới khoảng 100 request đang thực hiện trong trạng thái ổn định, theo các giả định phù hợp. Rate limit đơn thuần chưa bảo vệ giới hạn đồng thời 8.
- Nếu xử lý một request chỉ mất vài mili giây, concurrency limit 8 có thể cho throughput cao; khi đó vẫn có thể cần rate limit để chống nguồn gửi bùng nổ hoặc thực thi quota.

**Hạn ngạch theo khách hàng (quota)** còn có thể giới hạn tổng lượng sử dụng trong ngày hoặc tháng. Nó phục vụ chính sách sử dụng và công bằng, khác với cơ chế bảo vệ tải tức thời.

## 5. Vì sao cố nhận mọi yêu cầu có thể làm hệ thống sụp đổ?

Một chuỗi quá tải thường diễn ra như sau:

```mermaid
flowchart TD
    A[Tải đến tăng / năng lực xử lý giảm] --> B[Hàng đợi hoặc số việc đồng thời tăng]
    B --> C[Thời gian chờ tăng]
    C --> D[Request timeout / client retry]
    D --> E[Số yêu cầu thực tế đổ vào tăng]
    E --> B
    B --> F[Tài nguyên cạn / tranh chấp tăng]
    F --> G[Throughput có ích giảm]
    G --> B
```

Đây là **vòng khuếch đại quá tải**:

1. Nhu cầu tăng làm backlog dài ra.
2. Thời gian chờ tăng khiến bên gửi hết hạn.
3. Bên gửi không biết công việc đã được xử lý hay chưa nên thử lại.
4. Retry tạo thêm request, tranh tài nguyên với request gốc.
5. Hệ thống xử lý ngày càng ít công việc có ích, dù tài nguyên bị sử dụng nhiều hơn.

Ví dụ, nếu một request đã hết hạn ở phía người dùng nhưng server vẫn tiếp tục làm truy vấn rất tốn chi phí, kết quả có thể không còn ai cần. Một request “đã rời khỏi màn hình” không nhất thiết tự động bị hủy trong mọi tầng.

Ngoài ra có thể xảy ra **cascading failure**: dịch vụ A đang chờ B, B chờ DB, hàng đợi DB tăng; A tăng số request đang mở, tiêu thụ kết nối và bộ nhớ; các API khác của A bị ảnh hưởng dù chúng không trực tiếp gây tải DB.

## 6. Ba quyết định quan trọng: xếp hàng, điều tiết hay từ chối

Không có chính sách duy nhất phù hợp mọi loại công việc. Cần xét thời hạn, tính khẩn cấp, khả năng thử lại và tính bền vững dữ liệu.

| Biện pháp | Ý tưởng | Dùng khi | Điều cần chú ý |
| --- | --- | --- | --- |
| **Bounded queue** | Chỉ giữ tối đa \(K\) việc chờ | Tải bùng lên ngắn, cần đệm | Queue vẫn có thể vượt deadline trước khi đầy |
| **Admission control** | Chỉ nhận việc khi đủ điều kiện tài nguyên | Cần bảo vệ công suất và SLO | Nên quyết định sớm trước khi tiêu tài nguyên đắt |
| **Load shedding** | Chủ động bỏ/từ chối phần tải ngoài công suất | Đang hoặc sắp quá tải | Ưu tiên công bằng và hợp đồng nghiệp vụ |
| **Rate limiting** | Hạn chế tần suất request từ nguồn cụ thể | Chống burst, đảm bảo quota | Không thay thế giới hạn đồng thời |
| **Backpressure** | Tín hiệu cho nguồn giảm tốc hoặc dừng đẩy | Pipeline streaming, hàng đợi, consumer | Phải truyền được tín hiệu ngược tới đúng nguồn |
| **Deadline/timeout** | Dừng công việc quá thời hạn hữu ích | Tương tác có giới hạn thời gian | Phải phối hợp với cancellation và idempotency |
| **Bulkhead** | Cô lập pool tài nguyên theo chức năng | Tránh một workload làm hỏng toàn bộ | Phân bổ quá cứng có thể lãng phí tài nguyên |
| **Circuit breaker** | Tạm ngừng gọi phụ thuộc đang thất bại | Phụ thuộc chậm, trả lỗi hàng loạt | Cần tiêu chí mở/đóng, tránh đóng băng vĩnh viễn |

Hãy phân biệt **từ chối ở cửa vào** với **thất bại sau khi đã hứa nhận việc**. Trả thông báo quá tải rõ ràng và sớm có thể bảo vệ dữ liệu cũng như khả năng phục vụ các request còn lại. Ngược lại, trả “đã nhận” rồi âm thầm đánh mất công việc là vi phạm nghiêm trọng với nhiều quy trình nghiệp vụ.

### 6.1. Admission control và load shedding

**Admission control** kiểm tra xem hệ thống có thể tiếp nhận một yêu cầu mới mà không phá mục tiêu tài nguyên hoặc chất lượng hay không. Ví dụ:

- Giới hạn tổng số request đang xử lý.
- Giới hạn số slot cho một chức năng có truy vấn DB nặng.
- Không chấp nhận yêu cầu có deadline đã hết.
- Giảm lượng việc được nhận khi p95, độ dài queue hoặc thời gian chờ vượt ngưỡng đã đặt.

**Load shedding** thường nói tới việc chủ động giảm khối lượng xử lý trong tình trạng quá tải, có thể bằng từ chối request mới, bỏ sự kiện có thể thay thế hoặc hạ mức chất lượng của chức năng ít quan trọng. Việc bỏ công việc **chỉ hợp lệ khi hợp đồng cho phép**.

Ví dụ hệ thống giám sát có thể lấy mẫu ít sự kiện telemetry hơn trong một khoảng quá tải, nếu quy định chất lượng dữ liệu cho phép. Nhưng hệ thống thanh toán không được lặng lẽ bỏ một giao dịch đã xác nhận.

### 6.2. Backpressure trong xử lý theo luồng

Hệ thống xử lý luồng thường có **producer** tạo dữ liệu và **consumer** xử lý dữ liệu. Khi consumer chậm, có vài cách:

1. Producer chờ hoặc giảm tốc tạo dữ liệu.
2. Consumer tạm ngừng lấy thêm message từ broker.
3. Hệ thống giới hạn lượng dữ liệu chưa được xác nhận.
4. Đẩy việc vào hàng đợi bền vững trong một ngân sách dung lượng có giới hạn.
5. Nếu hợp đồng cho phép, bỏ hoặc gộp cập nhật có thể thay thế.

Backpressure đúng nghĩa là tín hiệu áp lực được truyền ngược, để nguồn không tiếp tục tạo backlog vô hạn. Nếu producer không thể hoặc không chịu giảm tốc, cần cơ chế từ chối, lưu trữ trung gian có giới hạn hoặc chấp nhận mất dữ liệu theo chính sách đã định.

### 6.3. Token bucket và giới hạn burst

**Token bucket** là một cách rate limit: token được bổ sung với tốc độ xác định đến một sức chứa tối đa; mỗi request hợp lệ tiêu tốn token. Cơ chế cho phép các burst ngắn khi còn token, nhưng giữ tốc độ trung bình dài hạn quanh tốc độ bổ sung, nếu chính sách được thực thi đúng.

Ví dụ: bucket có sức chứa 20 token và bổ sung 10 token/giây. Khi bucket đầy, nguồn có thể gửi nhanh 20 yêu cầu; về dài hạn mức tiếp nhận có thể theo khoảng 10 yêu cầu/giây. Nếu request không có token, hệ thống có thể từ chối hoặc yêu cầu chờ tùy mục đích. Quy tắc áp dụng còn cần nêu token theo người dùng, khóa API, tổ chức, IP hay toàn dịch vụ.

Rate limit dựa trên một cửa sổ thời gian cố định có thể tạo burst ở ranh giới hai cửa sổ; token bucket, sliding window và leaky bucket có những đặc tính khác nhau. Hãy chọn theo điều cần bảo vệ, không chỉ theo tên thuật toán.

## 7. Ví dụ xuyên suốt: dịch vụ xử lý đơn hàng lúc cao điểm

Giả sử một dịch vụ nhận yêu cầu tính và lưu thông tin đơn hàng. Để học cách suy luận, ta **giả định**:

- Có 8 worker, mỗi worker xử lý trung bình một việc trong 80 ms và không có tranh chấp hay overhead đáng kể.
- Năng lực tối đa gần đúng theo mô hình: \(8 / 0,08 = 100\) công việc/giây.
- Trong giờ cao điểm, lưu lượng đến đều khoảng 120 công việc/giây.
- Hàng đợi chờ tối đa 200 việc; ban đầu rỗng, và worker luôn bận.
- Chưa có timeout, hủy, retry hoặc thay đổi công suất trong phần tính toán minh họa.

Vì tốc độ vào lớn hơn tốc độ xử lý 20 việc/giây, backlog có xu hướng tăng 20 mỗi giây và đạt giới hạn 200 sau khoảng **10 giây**. Khi hàng đợi đầy, hệ thống cần quyết định chờ phía gửi, từ chối hoặc dùng một cơ chế tiếp nhận khác.

Nếu đã có 200 việc chờ và công suất duy trì 100 việc/giây, riêng thời gian chờ của việc mới đứng sau toàn bộ backlog có thể gần **2 giây**, chưa tính thời gian phục vụ của nó. Nếu yêu cầu tương tác có deadline 500 ms, việc cho phép xếp cuối hàng đợi đó có thể là một quyết định không hữu ích.

| Thời điểm giả định | Backlog tăng từ đầu (chưa từ chối) | Ý nghĩa |
| --- | ---: | --- |
| 0 giây | 0 | Worker vừa bắt đầu chịu tải |
| 2 giây | ~40 | Đã có việc chờ |
| 5 giây | ~100 | Độ trễ chờ có nguy cơ tăng |
| 10 giây | ~200 | Chạm giới hạn hàng đợi |
| Sau 10 giây | Bị chặn ở 200 bởi chính sách | Phải xử lý phần tải dư |

Với hàng đợi đầy và tốc độ ổn định theo mô hình, khoảng 20 việc/giây đến vượt công suất cần **không được nhận vào cùng backlog**, hoặc nguồn phải giảm tốc. Trên thực tế, quyết định nên bắt đầu **trước khi** queue đến ngưỡng làm vi phạm deadline.

### 7.1. Phương án A: nhận tất cả và để backlog tăng

Nếu hàng đợi không giới hạn, ban đầu tỷ lệ lỗi do từ chối có thể thấp. Nhưng thời gian chờ tăng, bộ nhớ có thể cạn, request hết hạn và retry làm tổng tải lớn hơn. Hệ thống có nguy cơ suy giảm mạnh sau một khoảng thời gian.

### 7.2. Phương án B: giới hạn nhận việc để bảo vệ phần đang xử lý

Một cách là giữ tối đa số công việc đang chạy và một lượng nhỏ việc chờ phù hợp deadline. Khi quá tải, trả phản hồi có thể hiểu được cho bên gửi, kèm hướng xử lý lại nếu an toàn. Người gửi cần tuân thủ backoff, jitter và giới hạn số lần thử.

Điều này làm một số request bị từ chối **có kiểm soát**, nhưng có thể giảm timeout và giữ độ trễ ổn định hơn cho request đã được nhận.

### 7.3. Phương án C: chuyển sang tiếp nhận bất đồng bộ có cam kết

Nếu công việc không cần kết quả tức thì và hợp đồng cho phép, hệ thống có thể tiếp nhận đơn vào **hàng đợi bền vững** rồi xử lý sau. Ví dụ phản hồi xác nhận đã ghi nhận yêu cầu vào hàng đợi, sau đó khách hàng tra cứu trạng thái xử lý.

Điều kiện quan trọng:

- Chỉ xác nhận đã nhận bền vững **sau khi** lưu thành công vào kho/hàng đợi bền vững theo hợp đồng.
- Có định danh công việc và cơ chế xử lý request trùng để retry không tạo nhiều đơn.
- Định nghĩa thời gian xử lý tối đa, thứ tự, retry, dead-letter queue và xử lý lỗi lâu dài.
- Giới hạn dung lượng backlog và có quy tắc khi kho lưu trữ cũng đầy.
- Không đánh đồng phản hồi “đã xếp hàng” với “đơn đã xử lý thành công”.

Lưu công việc vào RAM rồi trả `202 Accepted` không tự bảo đảm công việc không mất khi tiến trình khởi động lại. Cần chọn cơ chế phù hợp với cam kết dữ liệu của sản phẩm.

## 8. Hai ví dụ mã: giới hạn đồng thời và hàng đợi có sức chứa

### 8.1. Giới hạn số công việc đang chạy

Ví dụ Python sau mô tả admission control bằng semaphore. Hàm `handle` chỉ cho phép tối đa 8 lần xử lý đồng thời trong **một tiến trình**; các lần gọi vượt ngưỡng trả trạng thái bận ngay.

```python
from threading import BoundedSemaphore

slots = BoundedSemaphore(value=8)

def process(payload: list[int]) -> int:
    # Công việc mô phỏng: tính tổng dữ liệu đã nhận.
    return sum(payload)

def handle(payload: list[int]) -> dict:
    accepted = slots.acquire(blocking=False)
    if not accepted:
        return {"status": "busy"}

    try:
        result = process(payload)
        return {"status": "ok", "result": result}
    finally:
        slots.release()
```

Điểm cần hiểu:

- `acquire(blocking=False)` từ chối ngay khi hết slot, thay vì xếp hàng vô hạn trong lớp xử lý này.
- `finally` giải phóng slot cả khi `process` ném ngoại lệ.
- Giới hạn 8 là **giới hạn đồng thời**, không bảo đảm throughput chính xác 100 request/giây.
- `BoundedSemaphore` ở đây chỉ bảo vệ **một tiến trình**. Nếu triển khai nhiều tiến trình hoặc máy, tổng số việc được nhận có thể lớn hơn 8; cần phối hợp giới hạn ở ranh giới phù hợp.
- Đoạn code chỉ minh họa nguyên tắc; một API thực cần kiểm tra đầu vào, thời hạn, metrics, chính sách lỗi và giới hạn đối với các phụ thuộc liên quan.

Đặc biệt với mã CPU-bound, Python không tự tạo song song CPU trên nhiều lõi chỉ vì dùng nhiều thread trong mọi runtime. Semaphore giới hạn số phần việc được nhận, còn cách thực thi song song phụ thuộc môi trường, GIL và kiến trúc worker.

### 8.2. Hàng đợi hữu hạn và từ chối khi đầy

Một ví dụ khác dùng `queue.Queue` để giữ tối đa 40 công việc đang **chờ** trong bộ nhớ:

```python
from queue import Queue, Full

pending = Queue(maxsize=40)

def try_enqueue(job: dict) -> bool:
    try:
        pending.put_nowait(job)
        return True
    except Full:
        return False

def worker_loop():
    while True:
        job = pending.get()
        try:
            process_job(job)   # Hàm nghiệp vụ do ứng dụng định nghĩa.
        finally:
            pending.task_done()
```

Đoạn này là **khung minh họa**: còn cần triển khai `process_job`, chạy số worker hữu hạn, xử lý ngoại lệ, dừng worker và đảm bảo dữ liệu. `Queue(maxsize=40)` giới hạn số việc nằm trong queue, **không tính** các việc worker đã lấy ra và đang thực thi.

Với một công việc quan trọng, in-memory queue không thay thế kho lưu trữ bền vững. Nếu nhận job rồi tiến trình dừng, dữ liệu trong RAM có thể mất. Nếu job lỗi trong `process_job`, việc gọi `task_done()` không có nghĩa nghiệp vụ đã hoàn thành; phải có chính sách retry, ghi trạng thái thất bại hoặc báo cáo lỗi riêng.

### 8.3. Nên phản hồi thế nào khi từ chối?

Khi thiết kế API HTTP, cần phân biệt nguyên nhân và hợp đồng:

- **`429 Too Many Requests`:** thường dành cho việc phía gửi vượt chính sách giới hạn tốc độ hoặc quota; có thể kèm `Retry-After` theo chính sách.
- **`503 Service Unavailable`:** thường dùng khi dịch vụ tạm không thể xử lý vì quá tải hoặc bảo trì; có thể kèm `Retry-After`.
- **`202 Accepted`:** biểu thị request đã được chấp nhận để xử lý nhưng chưa hoàn thành. Độ bền của việc tiếp nhận và cách tra cứu kết quả phải được quy định trong hợp đồng ứng dụng.

Không có mã trạng thái nào tự giải quyết việc gửi lại an toàn. Nếu request có tác dụng phụ như thanh toán hoặc tạo đơn, cần **idempotency key**, kiểm tra trạng thái hoặc cơ chế phát hiện trùng phù hợp. Cần tránh retry vô hạn và không đặt `Retry-After` thiếu cơ sở vì cả đám đông client có thể quay lại cùng lúc.

## 9. Deadline, hủy công việc và retry có kiểm soát

Một request có thể đã quá hạn **trước khi** tới lượt worker. Nếu vẫn tiếp tục xử lý, hệ thống tiêu tốn công suất vào kết quả không còn hữu ích và làm các request tiếp theo chờ lâu hơn.

Một chính sách có thể gồm:

1. **Ghi nhận deadline** của request tại ranh giới vào.
2. **Tính ngân sách thời gian còn lại** trước khi chờ hàng đợi hoặc gọi phụ thuộc.
3. **Không bắt đầu việc đã hết hạn**, nếu hợp đồng cho phép dừng.
4. **Truyền cancellation** tới những thao tác có thể hủy an toàn.
5. **Phân biệt hủy xử lý kỹ thuật với hủy nghiệp vụ**: một giao dịch đã commit không thể coi như chưa xảy ra chỉ vì client ngắt kết nối.

### 9.1. Timeout không đồng nghĩa thao tác thất bại về nghiệp vụ

Một client gửi lệnh tạo đơn, sau đó timeout. Có thể:

- Server chưa nhận request.
- Server nhận nhưng chưa xử lý.
- Server đã lưu đơn thành công, nhưng phản hồi bị mất trên mạng.

Nếu client gửi lại như yêu cầu mới mà không có định danh ổn định, có thể tạo đơn trùng. Vì vậy các thao tác không idempotent cần thiết kế cơ chế retry an toàn, ví dụ một khóa duy nhất gắn với ý định tạo đơn và lưu kết quả xử lý theo khóa đó.

### 9.2. Retry storm và exponential backoff

Retry liên tiếp ngay lập tức có thể nhân tải đúng lúc hệ thống yếu nhất. Một chính sách retry phù hợp thường:

- Chỉ retry lỗi có khả năng tạm thời và khi thao tác an toàn để thử lại.
- Sử dụng **exponential backoff** có giới hạn cùng **jitter** để phân tán thời điểm gửi.
- Đặt **ngân sách retry**: số lần và tổng thời gian tối đa.
- Tuân thủ `Retry-After` khi có và hợp đồng cho phép.
- Ngừng retry khi deadline hết hoặc hệ thống yêu cầu dừng.
- Theo dõi tổng số request thực tế, bao gồm retry, vì nó là tải thật phía server phải gánh.

Không nên đặt nhiều tầng tự retry mà không phối hợp. Nếu ba tầng mỗi tầng thử lại 3 lần, trong một kịch bản xấu có thể phát sinh nhiều lời gọi ở tầng cuối hơn đáng kể so với ý định ban đầu.

### 9.3. Circuit breaker và bulkhead

**Circuit breaker** quan sát lỗi/timeout ở phụ thuộc và có thể tạm ngăn lời gọi mới trong một khoảng thời gian. Sau đó, hệ thống thử một số lời gọi thăm dò để xác định có thể phục hồi hay chưa. Nó giảm việc chờ vô ích ở phụ thuộc bị lỗi nhưng cần điều chỉnh chính sách để tránh từ chối nhầm khi phụ thuộc đã khỏe.

**Bulkhead** cô lập tài nguyên giữa các nhóm công việc. Ví dụ dành pool riêng cho truy vấn báo cáo tốn tài nguyên và giao dịch thanh toán, để một luồng báo cáo bùng nổ không chiếm toàn bộ kết nối hoặc worker của thanh toán. Việc chia quá cứng cũng có thể giảm mức sử dụng tài nguyên khi một nhóm rảnh; cần đo và điều chỉnh.

## 10. Công bằng, ưu tiên và bảo vệ chức năng quan trọng

Khi phải từ chối một phần tải, hệ thống cần quyết định **ai được phục vụ** và **tại sao**. Chính sách công bằng tùy ứng dụng:

| Mục tiêu | Cách thường xét | Rủi ro phải quản lý |
| --- | --- | --- |
| Không để một khách hàng chiếm hết tài nguyên | Rate limit/quota theo tenant hoặc API key | Phân bổ không phù hợp mức sử dụng đã cam kết |
| Giữ chức năng thiết yếu hoạt động | Pool/priority riêng cho giao dịch trọng yếu | Việc ít ưu tiên chờ mãi |
| Bảo vệ độ trễ tương tác | Giới hạn queue và deadline ngắn | Từ chối nhiều khi tải burst |
| Xử lý batch nền hiệu quả | Chạy theo lô và giới hạn tốc độ | Batch tranh DB với request tương tác |
| Đảm bảo xử lý sự kiện quan trọng | Durable queue, idempotency, quan sát backlog | Chậm hoàn thành, rủi ro đầy lưu trữ |

Ví dụ ứng dụng ngân hàng có thể bảo vệ xác thực và truy vấn số dư trước một tác vụ xuất báo cáo hàng loạt. Nhưng chính sách ưu tiên phải có bằng chứng về nhu cầu và ràng buộc nghiệp vụ; không nên suy diễn rằng “việc từ khách hàng ít trả tiền có thể bỏ đi” nếu điều đó vi phạm hợp đồng.

Một câu hỏi quan trọng là **từ chối sớm hay đẩy việc vào hàng đợi?** Câu trả lời phụ thuộc việc bên gửi có thể retry, công việc có deadline bao lâu, có thể lưu bền vững không và mất công việc gây hậu quả gì.

## 11. Đo quá tải bằng các chỉ số đúng

Chỉ nhìn một metric “request/giây” dễ dẫn tới kết luận sai. Hãy quan sát **cả yêu cầu đến, yêu cầu được nhận, yêu cầu hoàn thành, hàng đợi và lỗi**.

| Nhóm số liệu | Chỉ số ví dụ | Cần trả lời |
| --- | --- | --- |
| Nhu cầu | Offered load, số yêu cầu từ client, retry | Thực tế bao nhiêu công việc đang được đẩy vào? |
| Tiếp nhận | Accepted/s, rejected/s, tỷ lệ 429/503 | Hệ thống đang nhận hay từ chối bao nhiêu? |
| Hoàn thành | Completed/s, failed/s | Bao nhiêu công việc có kết quả hữu ích? |
| Hàng đợi | Queue length, queue age, wait time | Bao nhiêu việc đang chờ, có vượt deadline không? |
| Độ trễ | p50, p95, p99, timeout | Nhóm request chậm đang chịu ảnh hưởng thế nào? |
| Tài nguyên | CPU, RAM, GC, thread/worker bận, DB pool wait | Nút thắt nằm ở đâu? |
| Phụ thuộc | DB lock wait, RPC errors, timeout, circuit breaker | Có quá tải lan truyền giữa dịch vụ? |
| Phục hồi | Backlog drain rate, thời gian hồi phục, tỷ lệ retry | Sau đợt tải, hệ thống mất bao lâu trở lại bình thường? |

**Queue length** không đủ nếu công việc có kích thước rất khác nhau. Hàng đợi 20 job mà mỗi job chạy 30 giây có thể nặng hơn 500 job nhỏ xử lý vài mili giây. Vì vậy, nên đo **tuổi công việc cũ nhất**, thời gian chờ thực tế, tổng lượng việc ước tính và độ lệch loại workload khi có thể.

### 11.1. Tính toán thông lượng thực sự có ích

Ví dụ một dịch vụ ghi nhận 150 request/s đầu vào, trong đó 30 request/s bị từ chối theo chính sách và 10 request/s hoàn thành với lỗi. Nếu 110 request/s còn lại hoàn thành thành công, **thông lượng thành công hữu ích** là 110 request/s theo định nghĩa đã chọn. Nếu có nhiều retry trùng ý định, số request thành công kỹ thuật vẫn có thể lớn hơn số giao dịch nghiệp vụ duy nhất.

Báo cáo chỉ “150 RPS” không cho biết hệ thống đã phục vụ được bao nhiêu công việc có ích. Đối với hệ thống có retry, nên thêm ID giao dịch hoặc ID ý định để phân biệt công việc mới với lần thử lại.

### 11.2. Khi dùng SLO để điều chỉnh admission

Giả sử nhóm đặt mục tiêu minh họa: với request tra cứu hợp lệ, p95 dưới 300 ms ở mức tải dự kiến và tỷ lệ phản hồi thành công đạt ngưỡng đã thống nhất. Nếu queue wait liên tục vượt 200 ms, việc tiếp tục nhận vào queue cho các request có ngân sách xử lý còn 100 ms sẽ khó giữ SLO.

Một bộ điều khiển admission có thể dựa vào queue wait, số worker bận và tín hiệu phụ thuộc để giảm số request được nhận. Tuy nhiên, thuật toán điều khiển phải tránh dao động: mở nhận quá nhiều ngay khi thấy cải thiện, rồi lại đóng khi backlog tăng. Dùng ngưỡng, cửa sổ quan sát và giới hạn tốc độ điều chỉnh là những lựa chọn cần thử nghiệm.

## 12. Kiểm thử quá tải và khả năng phục hồi

Kiểm thử chức năng ở tải nhỏ không đủ để phát hiện hành vi trong quá tải. Cần tạo workload có chủ đích và quan sát cả thời gian lẫn tính đúng đắn.

| Loại kiểm thử | Mục tiêu | Điều cần theo dõi |
| --- | --- | --- |
| **Load test** | Xác nhận hành vi tại lưu lượng dự kiến | p95/p99, throughput, tỷ lệ lỗi và tài nguyên |
| **Stress test** | Tăng tải vượt ngưỡng để xem giới hạn và chế độ suy giảm | Bắt đầu từ chối khi nào, có sập tiến trình không? |
| **Spike test** | Tăng/giảm tải đột ngột | Queue có tràn, hệ thống phục hồi ra sao? |
| **Soak test** | Duy trì tải lâu | Rò rỉ bộ nhớ, backlog tích lũy, suy giảm dần |
| **Failure injection** | Làm chậm hoặc mất một phụ thuộc | Timeout, circuit breaker, cách ly lỗi, retry |
| **Recovery test** | Giảm tải sau quá tải | Backlog được giải quyết, hệ thống trở lại trạng thái ổn định? |

### 12.1. Kịch bản thử nghiệm minh họa

Với dịch vụ có công suất khoảng 100 việc/giây ở mô hình trước, có thể xây dựng kế hoạch:

1. Chạy ổn định ở 50 việc/giây để đo baseline.
2. Tăng lên 80 rồi 95 việc/giây, quan sát queue wait và p95/p99.
3. Tạo burst 120 việc/giây trong một khoảng xác định.
4. Xác nhận giới hạn queue và admission hoạt động: số việc chờ không vượt cấu hình, từ chối có phản hồi rõ ràng, tài nguyên không cạn.
5. Giảm về 50 việc/giây, đo thời gian backlog được xử lý và độ trễ trở lại mức bình thường.
6. Kiểm tra số công việc đã nhận, đã hoàn thành, đang chờ, bị từ chối hoặc thất bại có đối chiếu được với nhau, tránh thất lạc dữ liệu.
7. Lặp lại với phụ thuộc DB chậm và client retry có giới hạn để kiểm tra nguy cơ khuếch đại tải.

Đây là **thiết kế kiểm thử**, chưa phải kết quả chạy thực tế. Mức tải cần chọn theo năng lực và giới hạn môi trường thử nghiệm; phải dùng dữ liệu an toàn và tránh vô tình tạo tải trên dịch vụ sản xuất.

### 12.2. Tiêu chí chấp nhận nên gồm cả từ chối đúng cách

Một hệ thống có thể được coi là xử lý quá tải tốt nếu:

- Hệ thống **từ chối sớm và rõ ràng** phần công việc vượt giới hạn thay vì âm thầm mất dữ liệu.
- Các công việc đã được cam kết nhận theo hợp đồng vẫn được xử lý hoặc có trạng thái lỗi/khôi phục minh bạch.
- Queue, RAM, kết nối và tài nguyên khác nằm trong ngân sách đã đặt.
- Dịch vụ quan trọng tiếp tục phục vụ trong khả năng, không bị tác vụ thứ yếu chiếm hết tài nguyên.
- Khi tải giảm, thời gian chờ và tỷ lệ lỗi phục hồi, không phải khởi động lại thủ công liên tục.
- Retry và cancellation không tạo giao dịch trùng hay tác dụng phụ khó kiểm soát.

**Không phải mục tiêu hợp lý nào cũng yêu cầu 0% request bị từ chối ở tải vô hạn.** Với công suất hữu hạn, cần quy định cách suy giảm được chấp nhận và thứ tự ưu tiên rõ ràng.

## 13. Các sai lầm phổ biến

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Mở queue vô hạn để “không mất request” | Backlog và bộ nhớ tăng tới giới hạn thật | Giới hạn dung lượng, định nghĩa tiếp nhận bền vững |
| Coi queue dài là dấu hiệu công suất cao | Trải nghiệm chậm và hết deadline | Đo tuổi việc, queue wait, throughput hoàn thành |
| Tăng worker khi DB đã quá tải | Tranh kết nối và lock nhiều hơn | Xác định nút thắt rồi giới hạn đồng thời theo phụ thuộc |
| Retry không giới hạn sau timeout | Retry storm, tải tăng dây chuyền | Backoff, jitter, ngân sách retry và idempotency |
| Chỉ xem CPU để kết luận hệ thống còn rảnh | Bỏ qua DB, I/O, network và lock | Metrics đa tầng và tracing |
| Trả thành công trước khi lưu công việc | Mất việc sau restart dù client được xác nhận | Rõ hợp đồng và ghi bền vững trước xác nhận |
| Dùng cùng một queue cho mọi loại việc | Việc nặng chặn việc quan trọng | Phân nhóm công việc, ưu tiên hoặc bulkhead |
| Chờ hết timeout ở mọi tầng | Tốn công suất cho request không còn hữu ích | Truyền deadline và cancellation phù hợp |
| Chỉ đo request đã thành công | Che khuất tải bị từ chối, timeout | Đo offered/accepted/completed/rejected riêng |
| Bỏ kiểm thử tính đúng khi tối ưu tải | Trùng đơn, mất sự kiện, dữ liệu không nhất quán | Kiểm thử idempotency, giao dịch, trạng thái cuối |

## 14. Bài tập thực hành

### Bài A — Tính backlog

Một dịch vụ xử lý tối đa 150 công việc/giây. Trong 12 giây, nguồn liên tục gửi 180 công việc/giây; không có từ chối hay hủy, ban đầu queue rỗng và công suất không đổi.

1. Backlog tăng bao nhiêu công việc mỗi giây?
2. Sau 12 giây, khoảng bao nhiêu công việc chờ?
3. Nếu sau đó nguồn giảm còn 100 công việc/giây, cần khoảng bao lâu để xử lý hết backlog theo mô hình đơn giản?
4. Những giả định nào có thể làm kết quả thực tế khác?

*Đáp án đối chiếu:* backlog tăng 30 việc/giây; sau 12 giây có khoảng 360 việc; khi nguồn về 100 việc/giây, công suất dư 50 việc/giây nên cần khoảng 7,2 giây để xử lý phần backlog, nếu hệ thống tiếp tục hoạt động đúng giả định và không có việc bị loại.

### Bài B — Chọn giới hạn queue

Một dịch vụ có công suất gần 100 request/giây, phần xử lý mỗi request mất khoảng 80 ms khi đã vào worker, và deadline từ lúc vào hệ thống là 500 ms.

1. Tại sao queue chờ 200 việc có nguy cơ không đáp ứng deadline?
2. Trong mô hình đơn giản, có thể dành tối đa bao nhiêu thời gian cho chờ sau khi trừ 80 ms xử lý?
3. Nêu lý do nên chọn giới hạn queue **thấp hơn** phép tính lý thuyết khi có p99, mạng và tranh chấp.
4. Viết một giả thuyết và cách đo để hiệu chỉnh ngưỡng admission.

*Gợi ý:* Ngân sách chờ lý thuyết còn khoảng 420 ms trước khi xét chi phí khác. Với tốc độ xử lý 100 việc/giây, queue chứa 200 việc có thể gây chờ xấp xỉ 2 giây; ngưỡng thực tế cần dựa trên độ biến động và đo đạc.

### Bài C — Rate limit hay concurrency limit?

Một API nhận không quá 20 request/giây nhưng mỗi request có thể giữ kết nối DB trong 5 giây. Hãy giải thích vì sao rate limit 20 request/giây chưa đủ bảo vệ pool 8 kết nối DB. Đề xuất cách bổ sung concurrency limit, timeout và hàng đợi nhỏ theo hợp đồng.

### Bài D — Phân biệt lỗi và từ chối đúng hợp đồng

Một endpoint trả `503` trong 2 giây cao điểm, sau đó tự phục hồi. Hãy xem xét: phản hồi đó có thể là một **cơ chế bảo vệ hợp lệ** hay là một **failure so với SLO**? Vì sao cần biết hợp đồng của API, tỷ lệ yêu cầu bị từ chối, phần việc đã cam kết và khả năng thử lại của client?

### Bài E — Xử lý công việc bền vững

Một API trả `202` sau khi thêm job vào hàng đợi chỉ nằm trong RAM. Ngay sau đó tiến trình bị khởi động lại và job biến mất. Hãy nêu vấn đề trong cam kết, cách sửa bằng hàng đợi/lưu trữ bền vững, trạng thái job và idempotency key. Mô tả kiểm thử restart để phát hiện lỗi.

### Bài F — Ngăn quá tải dây chuyền

Dịch vụ A gọi B, B gọi cơ sở dữ liệu. Bắt đầu từ lúc DB bị khóa, hãy dựng sơ đồ nhân quả khiến A hết worker. Đề xuất phối hợp timeout, giới hạn đồng thời, circuit breaker, backpressure và retry có jitter. Nêu metric để xác nhận giải pháp thực sự giảm thời gian chờ và tỷ lệ lỗi.

**Tiêu chí tự đánh giá:** Bạn có thể tính gần đúng backlog theo tốc độ vào–ra, phân biệt giới hạn tốc độ với giới hạn đồng thời, biết khi nào queue hữu ích hay gây hại và mô tả được cách từ chối yêu cầu mà không phá vỡ cam kết dữ liệu.

## 15. Checklist thiết kế bảo vệ quá tải

1. **Workload:** Đã biết tải thường, burst, loại tác vụ và nguồn phát sinh tải?
2. **Capacity:** Đã đo công suất theo SLO, không chỉ đếm CPU hay số worker?
3. **Tài nguyên:** Có giới hạn rõ cho thread, connection pool, RAM, queue, lưu trữ và request đồng thời?
4. **Deadline:** Có chính sách hủy hoặc không bắt đầu việc đã quá hạn khi hợp lệ?
5. **Admission:** Có tín hiệu rõ khi hết công suất và chính sách từ chối sớm?
6. **Backpressure:** Bên gửi có cách giảm tốc/đợi phù hợp nếu bên nhận chậm?
7. **Retry:** Retry an toàn, có giới hạn, backoff, jitter và nhận biết xử lý trùng?
8. **Tính bền vững:** Hệ thống chỉ xác nhận đã nhận bền vững khi thực sự bảo đảm được điều đó?
9. **Công bằng:** Công việc quan trọng và nhiều nguồn tải được bảo vệ theo hợp đồng?
10. **Đo đạc:** Có metrics cho offered, accepted, completed, rejected, queue age và tail latency?
11. **Kiểm thử:** Đã thử tải tăng, burst, phụ thuộc lỗi, phục hồi và dữ liệu không bị mất/trùng?
12. **Vận hành:** Có mục tiêu phục hồi và cơ chế giảm tải hoặc mở rộng khi gặp sự cố?

## 16. Ghi nhớ

**Quá tải** là vấn đề mất cân bằng giữa nhu cầu và khả năng phục vụ dưới những giới hạn tài nguyên cụ thể. **Hàng đợi** hấp thụ dao động ngắn nhưng không tạo thêm công suất; queue quá dài làm tăng độ trễ và có thể tích lũy công việc hết hạn. **Admission control, rate limiting, giới hạn đồng thời, backpressure và load shedding** giúp giữ hệ thống trong ngân sách tài nguyên và cho phép từ chối có kiểm soát.

Từ chối công việc đúng lúc là một phần của thiết kế độ tin cậy, miễn là phản hồi rõ ràng và không phá vỡ những gì hệ thống đã cam kết. Hãy đo tải đến, thông lượng hữu ích, độ trễ chờ, tuổi hàng đợi, tỷ lệ từ chối và trạng thái phụ thuộc; sau đó kiểm thử cả tình huống tăng tải lẫn phục hồi. Đó là cách kết nối cấu trúc dữ liệu, lập lịch và lý thuyết hàng đợi với hành vi của phần mềm trong hệ thống thực tế.

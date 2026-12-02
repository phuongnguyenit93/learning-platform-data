# Định luật Little và quan hệ giữa lưu lượng, thời gian lưu, số việc đang xử lý

Khi một dịch vụ nhận yêu cầu liên tục, ba câu hỏi thường xuất hiện cùng lúc: mỗi giây hệ thống xử lý được bao nhiêu yêu cầu, một yêu cầu mất bao lâu để hoàn tất và trung bình có bao nhiêu yêu cầu đang nằm trong hệ thống. **Định luật Little (Little's Law)** liên hệ trực tiếp ba đại lượng đó bằng một công thức đơn giản:

\[
L=\lambda W
\]

Trong đó \(L\) là số công việc trung bình đang ở trong hệ thống, \(\lambda\) là lưu lượng hoàn tất trung bình trên một đơn vị thời gian và \(W\) là thời gian trung bình một công việc lưu lại trong hệ thống. Công thức này giúp ước lượng mức độ đồng thời, suy luận hàng đợi và kiểm tra tính nhất quán của số liệu vận hành.

Bài này thuộc chương **Hiệu năng** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ xác định đúng ranh giới hệ thống, phân biệt arrival rate với throughput, tách thời gian chờ hàng đợi khỏi thời gian phục vụ, áp dụng định luật Little cho API và các hệ thống nhiều giai đoạn, rồi sử dụng quan hệ này khi đo tải và lập kế hoạch năng lực.

## 1. Ba đại lượng trong định luật Little

Định luật Little phát biểu rằng trong một hệ thống ổn định, số công việc trung bình bên trong hệ thống bằng tốc độ công việc đi qua hệ thống nhân với thời gian trung bình mỗi công việc ở lại.

\[
\boxed{L=\lambda W}
\]

Ba đại lượng:

- **\(L\) — số việc trung bình trong hệ thống (average number in system):** số yêu cầu, gói tin, khách hàng, tác vụ hoặc giao dịch đang ở bên trong ranh giới hệ thống tại một thời điểm, tính trung bình theo thời gian.
- **\(\lambda\) — throughput (lưu lượng hoàn tất):** số công việc hoàn tất và rời khỏi hệ thống trong một đơn vị thời gian ở trạng thái ổn định.
- **\(W\) — thời gian lưu trung bình (average time in system):** thời gian từ lúc một công việc đi vào ranh giới đến lúc nó rời khỏi ranh giới đó.

Đơn vị phải nhất quán. Nếu \(\lambda\) đo bằng yêu cầu/giây và \(W\) đo bằng giây/yêu cầu thì \(L\) có đơn vị yêu cầu:

\[
\frac{\text{request}}{\text{second}}
\times
\frac{\text{second}}{\text{request}}
=\text{request}.
\]

Trong thực tế, \(L\) thường được diễn giải là số yêu cầu trung bình đang chờ hoặc đang được xử lý; \(W\) là thời gian tổng từ khi vào tới khi ra, bao gồm cả chờ và phục vụ bên trong ranh giới đã chọn.

## 2. Ví dụ nhanh: API xử lý 120 yêu cầu mỗi giây

Giả sử một API hoàn tất trung bình 120 yêu cầu mỗi giây. Một yêu cầu mất trung bình 250 ms kể từ khi được nhận đến khi response hoàn tất. Đổi đơn vị:

\[
W=250\text{ ms}=0,25\text{ s}.
\]

Áp dụng định luật Little:

\[
L=120\frac{\text{request}}{\text{s}}\times0,25\text{ s}
=30\text{ request}.
\]

Như vậy, trung bình có khoảng 30 yêu cầu đang ở trong hệ thống tại một thời điểm. Con số 30 không có nghĩa hệ thống luôn có đúng 30 yêu cầu; tại từng thời điểm có thể là 12, 25, 40 hoặc một giá trị khác.

~~~mermaid
flowchart LR
    IN["120 request/s đi vào"] --> SYS["API system"]
    SYS --> OUT["120 response/s đi ra"]
    SYS --- AVG["W trung bình = 0,25 s"]
    AVG --- L["L trung bình = 30 request"]
~~~

Đây là cách dùng định luật Little để liên hệ thông lượng, độ trễ và mức độ đồng thời. Nếu số yêu cầu trung bình quan sát được chỉ là 5 trong khi throughput và thời gian lưu được đo như trên, cần kiểm tra lại ranh giới đo, đơn vị, cửa sổ thời gian hoặc tính nhất quán của dữ liệu.

## 3. Phải xác định ranh giới hệ thống trước khi tính

Định luật Little áp dụng cho một hệ thống được xác định rõ. Ranh giới có thể là:

- Một hàng đợi trước worker.
- Một dịch vụ API từ lúc nhận request đến khi trả response.
- Một cụm máy chủ bao gồm load balancer và các backend.
- Một bước trong pipeline xử lý dữ liệu.
- Một cơ sở dữ liệu từ lúc nhận truy vấn đến khi trả kết quả.

Thời gian \(W\) chỉ bao gồm thời gian bên trong ranh giới đó. Nếu hệ thống được chọn là API server, thời gian người dùng suy nghĩ trước khi gửi request không nằm trong \(W\). Nếu ranh giới bao gồm cả client, thời gian suy nghĩ có thể nằm trong đó.

~~~mermaid
flowchart LR
    CLIENT["Client"] --> LB["Load balancer"]
    subgraph BOUNDARY["Ranh giới dịch vụ API"]
        API["API handler"]
        QUEUE["Worker queue"]
        WORKER["Worker"]
        API --> QUEUE --> WORKER
    end
    LB --> API
    WORKER --> DB["Database"]
    WORKER --> RESP["Response"]
~~~

Sơ đồ chỉ ra rằng nếu ranh giới đo bắt đầu tại API handler và kết thúc ở response, ta phải quyết định có tính thời gian chờ database hay không. Nếu database nằm ngoài ranh giới, phần thời gian gọi database vẫn có thể là thời gian mà request lưu lại trong API nếu request chưa hoàn tất; ranh giới đo là phạm vi các yêu cầu được tính, không nhất thiết là phạm vi máy móc thuộc quyền sở hữu.

Một nguyên tắc quan trọng: \(L\), \(\lambda\) và \(W\) phải mô tả cùng một luồng công việc và cùng ranh giới. Không lấy throughput toàn cụm nhân với latency của một backend đơn lẻ rồi so với số request đang chờ ở một queue khác.

## 4. Arrival rate và throughput khác nhau thế nào?

**Arrival rate** (\(\lambda_{\text{in}}\)) là tốc độ công việc đi vào hệ thống. **Throughput** (\(X\) hoặc \(\lambda_{\text{out}}\)) là tốc độ công việc hoàn tất và đi ra khỏi hệ thống.

Trong một hệ thống ổn định lâu dài, không mất hoặc loại bỏ công việc, và backlog không tăng mãi, tốc độ đi vào trung bình phải cân bằng với tốc độ đi ra:

\[
\lambda_{\text{in}}\approx\lambda_{\text{out}}=\lambda.
\]

Khi đó có thể dùng throughput hoàn tất trong định luật Little.

Nếu arrival rate lớn hơn năng lực phục vụ trong thời gian dài, hàng đợi sẽ tăng. Khi đó:

- Công việc đi vào nhanh hơn công việc hoàn tất.
- Throughput có thể bị giới hạn bởi năng lực xử lý tối đa.
- Số việc đang nằm trong hệ thống tăng theo thời gian.
- Thời gian chờ và latency thường tăng.

~~~mermaid
flowchart TD
    ARR["Arrival rate"] --> CMP{"So với năng lực xử lý"}
    CMP -->|"Thấp hơn"| STABLE["Có thể đạt trạng thái ổn định"]
    CMP -->|"Vượt lâu dài"| BACKLOG["Backlog tăng"]
    STABLE --> OUT["Throughput cân bằng với arrivals"]
    BACKLOG --> WAIT["Queueing time và L tăng"]
    WAIT --> SAT["Hệ thống bão hòa / từ chối tải"]
~~~

Nếu hệ thống loại bỏ request, timeout hoặc từ chối yêu cầu, phải xác định rõ đang dùng arrival rate nào. Để tính thời gian lưu của các request đã được chấp nhận và hoàn tất, dùng throughput của đúng nhóm request đó. Không tính các request bị từ chối như thể chúng đã lưu lại trong hệ thống tới lúc hoàn tất.

## 5. Thời gian lưu gồm thời gian chờ và thời gian phục vụ

Trong một hệ thống có hàng đợi, một công việc có thể trải qua hai phần chính:

- **Queueing time (\(W_q\)):** thời gian chờ trước khi được phục vụ.
- **Service time (\(S\)):** thời gian tài nguyên thực hiện công việc.

Nếu mỗi công việc trải qua một hàng đợi và một lần phục vụ:

\[
W=W_q+S.
\]

Định luật Little có thể áp dụng cho toàn hệ thống:

\[
L=\lambda W
\]

hoặc chỉ cho hàng đợi:

\[
L_q=\lambda W_q.
\]

Số việc trung bình đang được phục vụ là:

\[
L_s=\lambda S.
\]

Trong mô hình một hàng đợi, ta có thể viết:

\[
L=L_q+L_s=\lambda W_q+\lambda S.
\]

~~~mermaid
flowchart LR
    ARR["Request đến"] --> Q["Queue<br/>Wq, Lq"]
    Q --> S["Service<br/>S, Ls"]
    S --> DONE["Hoàn tất"]
~~~

Ví dụ, nếu 100 request/s đi qua hệ thống, thời gian chờ trung bình là 150 ms và thời gian phục vụ trung bình là 100 ms:

\[
W=0,15+0,10=0,25\text{ s}.
\]

Số việc trung bình trong hàng đợi:

\[
L_q=100\times0,15=15.
\]

Số việc trung bình đang được phục vụ:

\[
L_s=100\times0,10=10.
\]

Tổng số việc trung bình trong hệ thống:

\[
L=15+10=25=100\times0,25.
\]

Định luật Little cho phép tách phần đang chờ và phần đang được phục vụ nếu ranh giới và số liệu của từng giai đoạn được xác định nhất quán.

## 6. Ví dụ tính toán đầy đủ

Một dịch vụ xử lý 240 giao dịch mỗi phút. Thời gian từ lúc giao dịch vào hàng đợi tới khi hoàn tất là 1,5 giây. Trong đó thời gian chờ trung bình là 0,5 giây.

**Bước 1 — Đổi arrival/throughput sang giây:**

\[
\lambda=240/60=4\text{ giao dịch/s}.
\]

**Bước 2 — Tính thời gian phục vụ:**

\[
S=W-W_q=1,5-0,5=1,0\text{ s}.
\]

**Bước 3 — Tính số giao dịch trung bình trong hệ thống:**

\[
L=\lambda W=4\times1,5=6.
\]

**Bước 4 — Tính số giao dịch trung bình đang chờ:**

\[
L_q=\lambda W_q=4\times0,5=2.
\]

**Bước 5 — Tính số giao dịch trung bình đang được phục vụ:**

\[
L_s=\lambda S=4\times1,0=4.
\]

Kiểm tra:

\[
L=L_q+L_s=2+4=6.
\]

Kết quả có nghĩa trung bình có 6 giao dịch trong hệ thống: khoảng 2 giao dịch chờ và 4 giao dịch đang được phục vụ. Đây là giá trị trung bình theo thời gian, không phải số lượng cố định tại mọi thời điểm.

## 7. Định luật Little không yêu cầu phân phối Poisson hay exponential

Một điểm quan trọng là định luật Little rất tổng quát. Nó không yêu cầu:

- Thời điểm request đến phải theo phân phối Poisson.
- Thời gian phục vụ phải theo phân phối exponential.
- Chỉ có một worker.
- Hệ thống phải có một hàng đợi duy nhất.
- Thứ tự phục vụ phải là FIFO.

Điều cần thiết là xác định đúng hệ thống và đo các đại lượng trung bình trong điều kiện ổn định phù hợp. Đây là khác biệt với một số mô hình hàng đợi cụ thể như M/M/1, vốn giả định phân phối arrival/service để suy ra các đại lượng chi tiết hơn.

Định luật Little là quan hệ cân bằng trung bình, không mô tả toàn bộ phân phối latency. Hai hệ thống có cùng \(\lambda\) và \(W\) có thể có p95/p99 rất khác nhau, mức dao động khác nhau và xác suất timeout khác nhau.

## 8. Quan hệ với concurrency và số worker

Trong dịch vụ xử lý request, \(L\) thường được dùng để ước lượng số request đang tồn tại đồng thời trong ranh giới dịch vụ. Nếu throughput là 500 request/s và thời gian lưu trung bình là 80 ms:

\[
L=500\times0,08=40\text{ request}.
\]

Hệ thống cần có khả năng quản lý trung bình khoảng 40 request đang hoạt động, nhưng không có nghĩa phải có đúng 40 worker thread. Một request có thể đang chờ I/O và không chiếm một worker CPU liên tục; một worker có thể xử lý nhiều request theo thời gian; event loop có thể quản lý nhiều socket với ít thread.

Nếu dịch vụ dùng pool gồm 16 worker đồng bộ và mỗi worker chỉ xử lý một request tại một thời điểm, số request đang được phục vụ đồng thời bởi pool có giới hạn gần 16. Các request còn lại có thể nằm trong queue hoặc bị từ chối. Nếu phép đo cho thấy \(L=40\), cần phân biệt số request đang phục vụ và số request đang chờ:

\[
L=L_q+L_s.
\]

Với pool 16 worker bận toàn thời gian, \(L_s\) không thể vượt 16 trong mô hình một request trên mỗi worker; phần còn lại có thể nằm trong hàng đợi. Nếu worker không bận liên tục hoặc xử lý nhiều tác vụ I/O bất đồng bộ, cách diễn giải phải theo mô hình thực thi thực tế.

## 9. Hàng đợi tăng khi hệ thống gần bão hòa

Khi arrival rate tiến gần năng lực phục vụ, một phần nhỏ biến động trong thời gian xử lý có thể làm hàng đợi tăng đáng kể. Thời gian lưu khi đó không chỉ phụ thuộc service time mà còn phụ thuộc queueing time.

Với một hệ thống đơn giản có một server và thời gian phục vụ trung bình \(S\), utilization được ước lượng:

\[
\rho=\lambda S.
\]

Trong mô hình một server, \(\rho\) là tỷ lệ thời gian server bận theo giả định phù hợp. Khi \(\rho\) tiến gần 1, hệ thống ít còn khoảng trống để hấp thụ burst hoặc biến động; queueing delay có thể tăng nhanh. Nếu \(\rho\) vượt 1 lâu dài, backlog không thể ổn định nếu không có giới hạn, loại bỏ hoặc mở rộng năng lực.

Với nhiều worker giống nhau, có thể ước lượng utilization trung bình trên mỗi worker bằng:

\[
\rho=\frac{\lambda S}{c}
\]

trong đó \(c\) là số worker phục vụ song song. Công thức này là ước lượng mức sử dụng nếu tải được phân phối phù hợp và mỗi worker xử lý một việc tại một thời điểm. Nó không thay thế mô hình hàng đợi chi tiết, và không phản ánh trực tiếp hiệu năng khi worker bị khóa, chia sẻ tài nguyên hoặc có nhiều giai đoạn.

~~~mermaid
flowchart LR
    LOAD["Tải đến tăng"] --> UTIL["Utilization tăng"]
    UTIL --> SLACK["Khoảng dự phòng giảm"]
    SLACK --> QUEUE["Queueing delay tăng nhanh"]
    QUEUE --> LAT["Latency và số việc trong hệ thống tăng"]
    LAT --> LIMIT["Timeout / reject / backpressure"]
~~~

Định luật Little giúp thấy rằng nếu throughput giữ nguyên mà \(W\) tăng, \(L\) cũng tăng. Số request tồn tại đồng thời tăng có thể làm tốn thêm bộ nhớ, socket, buffer và context; từ đó tạo vòng phản hồi khiến hệ thống càng khó phục hồi.

## 10. Quan hệ giữa latency, throughput và concurrency

Ba đại lượng thường được quan sát cùng nhau:

- **Latency:** thời gian một yêu cầu cần để hoàn tất.
- **Throughput:** số yêu cầu hoàn tất trong một đơn vị thời gian.
- **Concurrency:** số yêu cầu đang được xử lý hoặc tồn tại đồng thời.

Định luật Little liên hệ concurrency trung bình với throughput và latency trung bình:

\[
\text{Average concurrency}=\text{Throughput}\times\text{Average latency}.
\]

Ví dụ:

| Throughput | Latency trung bình | Số việc trung bình trong hệ thống |
|---:|---:|---:|
| 50 request/s | 100 ms | 5 |
| 100 request/s | 100 ms | 10 |
| 100 request/s | 300 ms | 30 |
| 200 request/s | 250 ms | 50 |
| 500 request/s | 80 ms | 40 |

Một dịch vụ có throughput tăng gấp đôi trong khi latency không đổi sẽ cần quản lý số việc trung bình gấp đôi. Nếu throughput không tăng nhưng latency tăng gấp ba, số việc trung bình trong hệ thống cũng tăng gấp ba.

Không nên dùng latency p95 hoặc p99 thay cho \(W\) trong công thức cơ bản. Định luật Little sử dụng thời gian lưu **trung bình**. Percentile vẫn rất quan trọng để đánh giá trải nghiệm và đuôi phân phối, nhưng cần phân tích riêng.

## 11. Áp dụng cho pipeline nhiều giai đoạn

Một request có thể đi qua nhiều giai đoạn: nhận request, chờ worker, truy vấn database, gọi dịch vụ bên ngoài, xử lý và gửi response. Có thể áp dụng định luật Little cho toàn pipeline hoặc từng giai đoạn nếu xác định được lưu lượng qua giai đoạn và thời gian lưu tương ứng.

Ví dụ:

~~~mermaid
flowchart LR
    IN["Ingress"] --> Q1["Queue API"]
    Q1 --> API["API workers"]
    API --> Q2["Queue database"]
    Q2 --> DB["Database"]
    DB --> RESP["Response"]
~~~

Giả sử 200 request/s đi qua mỗi giai đoạn trong trạng thái ổn định. Nếu thời gian trung bình ở API worker là 20 ms:

\[
L_{\text{API}}=200\times0,020=4.
\]

Nếu thời gian trung bình chờ và xử lý ở database là 50 ms:

\[
L_{\text{DB}}=200\times0,050=10.
\]

Tổng số việc trung bình ở hai giai đoạn là 14, chưa tính các hàng đợi hoặc phần khác nếu chúng chưa được đưa vào thời gian tương ứng. Nếu các giai đoạn được nối tiếp và mọi request đều đi qua cả hai, thời gian lưu tổng là tổng thời gian lưu trung bình ở từng giai đoạn:

\[
W_{\text{total}}=W_1+W_2+\cdots+W_n.
\]

Và:

\[
L_{\text{total}}=\lambda W_{\text{total}}
=\sum_{i=1}^{n}\lambda W_i
=\sum_{i=1}^{n}L_i.
\]

Nếu một request có thể bỏ qua giai đoạn, retry hoặc đi theo nhiều nhánh, phải tính đúng lưu lượng của từng nhánh. Không thể mặc định mọi giai đoạn đều có cùng \(\lambda\).

## 12. Hệ thống đóng và hệ thống mở

Một **hệ thống mở (open system)** nhận công việc từ nguồn bên ngoài với arrival rate có thể thay đổi độc lập với số công việc đang ở bên trong. Ví dụ API công khai nhận request từ người dùng hoặc thiết bị.

Một **hệ thống đóng (closed system)** có số tác nhân hữu hạn liên tục gửi công việc mới sau khi công việc trước hoàn tất. Ví dụ benchmark có 20 client ảo, mỗi client gửi request tiếp theo sau khi nhận response và chờ một khoảng think time.

Với closed workload, nếu có \(N\) người dùng ảo, response time trung bình là \(R\), think time trung bình là \(Z\), throughput là \(X\), quan hệ cân bằng ở cấp toàn chu kỳ là:

\[
N=X(R+Z).
\]

Nếu ranh giới chỉ là dịch vụ, số request trung bình bên trong dịch vụ là:

\[
L=X R.
\]

Số client trung bình đang ở giai đoạn think time là:

\[
L_{\text{think}}=X Z.
\]

Và \(N=L+L_{\text{think}}\) trong mô hình một request tại một thời điểm cho mỗi client, với các giai đoạn được xác định như trên.

Ví dụ có 20 client ảo, response time trung bình 0,2 giây và think time 0,8 giây:

\[
X=\frac{20}{0,2+0,8}=20\text{ request/s}.
\]

Số request trung bình trong dịch vụ:

\[
L=20\times0,2=4.
\]

Số client trung bình đang suy nghĩ:

\[
L_{\text{think}}=20\times0,8=16.
\]

Nếu benchmark chỉ đo closed workload, throughput không thể tăng tùy ý khi response time tăng: cùng số client sẽ tạo request mới chậm hơn. Đây là một khác biệt quan trọng khi thiết kế load test.

## 13. Sử dụng định luật Little để đọc kết quả load test

Trong một bài kiểm thử tải, cần thu thập tối thiểu:

- Số request được nhận hoặc đưa vào hàng đợi.
- Số request hoàn tất thành công.
- Số request lỗi, timeout hoặc bị từ chối.
- Throughput trong các khoảng thời gian.
- Latency trung bình và các percentile.
- Số request đang hoạt động và độ dài hàng đợi.

Sau khi xác định ranh giới, có thể kiểm tra chéo:

\[
L_{\text{ước lượng}}=\lambda_{\text{throughput}}\times W_{\text{mean}}.
\]

So sánh \(L_{\text{ước lượng}}\) với số request trung bình đang quan sát. Nếu hai giá trị khác nhau nhiều, kiểm tra:

1. Throughput có phải số request hoàn tất thuộc đúng ranh giới không?
2. Latency có bao gồm toàn bộ thời gian từ vào đến ra không?
3. Các metric có cùng cửa sổ thời gian không?
4. Có request bị drop hoặc timeout mà metric throughput không tính không?
5. Hệ thống có đang tăng backlog, khởi động, dừng hoặc thay đổi tải không?
6. Metric concurrency là giá trị trung bình hay ảnh chụp tại một thời điểm?

Ví dụ, throughput trung bình 1.000 request/s và mean latency 40 ms cho:

\[
L=1.000\times0,040=40\text{ request}.
\]

Nếu dashboard hiển thị 400 request đang hoạt động, có thể dashboard đang dùng peak instantaneous value, đo một ranh giới rộng hơn, hoặc hệ thống đang trong giai đoạn backlog tăng. Cần đối chiếu thời gian và định nghĩa metric trước khi xem đó là mâu thuẫn.

## 14. Định luật Little và capacity planning

Định luật Little giúp chuyển một mục tiêu latency/throughput thành ước lượng số công việc đồng thời cần quản lý. Ví dụ, dịch vụ đặt mục tiêu 800 request/s và mean response time 150 ms:

\[
L=800\times0,150=120\text{ request}.
\]

Hệ thống cần có khả năng giữ trung bình khoảng 120 request trong ranh giới dịch vụ. Điều này có thể ảnh hưởng tới:

- Bộ nhớ cho request context, buffer và response.
- Số socket và kết nối database.
- Kích thước hàng đợi.
- Số worker và cách xử lý I/O.
- Giới hạn concurrency ở dịch vụ phụ trợ.

Nhưng \(L=120\) không có nghĩa phải tạo 120 thread. Một server async có thể quản lý nhiều request đang chờ I/O bằng ít thread; một server dùng worker đồng bộ có thể cần nhiều worker hơn để phục vụ cùng số request, nhưng phải cân nhắc chi phí stack, context switch và giới hạn tài nguyên.

Khi đặt giới hạn concurrency, cần tính cả burst và percentile chứ không chỉ giá trị trung bình. Nếu giới hạn quá thấp, request bị queue hoặc reject; nếu quá cao, hệ thống có thể tích lũy quá nhiều công việc và làm tăng latency.

## 15. Định luật Little không nói điều gì?

Định luật Little là một quan hệ trung bình, không phải mô hình dự đoán toàn diện. Chỉ biết \(L=\lambda W\) không cho biết:

- Phân phối thời gian chờ hoặc xác suất một request vượt deadline.
- p95, p99 hoặc độ biến động latency.
- Hệ thống có một worker hay hàng trăm worker.
- Tỷ lệ CPU utilization hoặc memory utilization.
- Nguyên nhân queueing delay cao.
- Năng lực tối đa trước khi bão hòa.
- Số worker tối ưu.

Muốn suy ra các đại lượng đó, cần mô hình hàng đợi chi tiết, dữ liệu phân phối, phép đo và thông tin kiến trúc. Ví dụ, M/M/1 có các giả định về arrival và service process để tính thời gian chờ; không thể áp dụng kết quả M/M/1 chỉ vì biết ba đại lượng trong định luật Little.

Định luật Little cũng không yêu cầu hệ thống phải có một hàng đợi. Nó áp dụng cho hệ thống rộng hơn miễn các đại lượng được định nghĩa đúng và điều kiện trung bình ổn định phù hợp.

## 16. Các điều kiện và giới hạn khi áp dụng

Để sử dụng đúng, hãy lưu ý:

1. **Hệ thống có dòng công việc ổn định:** trong khoảng dài, số việc vào và ra cân bằng; backlog không tăng vô hạn.
2. **Dùng throughput đi qua ranh giới:** \(\lambda\) phải là tốc độ công việc thực sự rời hệ thống trong trạng thái ổn định, tương ứng với nhóm công việc đang đo.
3. **Dùng thời gian lưu trung bình:** \(W\) là trung bình từ lúc vào tới lúc ra, không phải percentile.
4. **Dùng số việc trung bình:** \(L\) là trung bình theo thời gian, không phải một ảnh chụp tại một thời điểm.
5. **Thống nhất ranh giới:** cùng loại công việc và cùng điểm vào/ra cho cả ba đại lượng.
6. **Thận trọng với hệ thống mất tải:** nếu request bị drop, reject hoặc timeout, xác định rõ có tính chúng vào hệ thống và thời gian lưu hay không.
7. **Thận trọng trong giai đoạn quá độ:** khi hệ thống mới khởi động, backlog đang tăng nhanh hoặc tải vừa thay đổi, số liệu ngắn hạn có thể chưa phản ánh trạng thái ổn định.

Định luật Little vẫn có thể được dùng để kiểm tra cân bằng trong dữ liệu thực nghiệm, nhưng một cửa sổ đo quá ngắn hoặc workload biến động mạnh có thể tạo sai lệch lớn giữa các ước lượng.

## 17. Quy trình áp dụng vào một dịch vụ thực tế

Khi phân tích một API hoặc pipeline, thực hiện theo trình tự:

1. **Vẽ ranh giới:** xác định điểm request được tính là vào và điểm được tính là ra.
2. **Định nghĩa công việc:** một request HTTP, một job queue, một giao dịch hay một message?
3. **Đo throughput:** dùng số công việc hoàn tất trong khoảng thời gian, loại trừ hoặc phân loại riêng lỗi và request bị từ chối.
4. **Đo mean time in system:** đo từ timestamp vào tới timestamp ra cho cùng loại công việc.
5. **Ước lượng \(L\):** nhân throughput với thời gian lưu trung bình sau khi đổi đơn vị.
6. **Đo concurrency thực tế:** lấy trung bình số việc đang tồn tại trong ranh giới, không dùng peak tức thời thay cho average.
7. **Tách queue và service:** đo \(W_q\), \(S\), \(L_q\) và \(L_s\) nếu cần xác định bottleneck.
8. **Kiểm tra trạng thái ổn định:** so sánh arrivals, completions, drops và độ dài backlog theo thời gian.
9. **Đề xuất thay đổi:** điều chỉnh worker, concurrency limit, queue limit hoặc năng lực phụ trợ dựa trên nguyên nhân đã đo.
10. **Đo lại:** dùng cùng workload và cửa sổ đo để xác nhận latency, throughput và số việc trung bình thay đổi như dự kiến.

## 18. Ví dụ bài toán tổng hợp

Một hệ thống xử lý message có số liệu trong một giai đoạn ổn định:

- 3.600 message hoàn tất trong 60 giây.
- Thời gian lưu trung bình từ lúc nhận tới lúc hoàn tất là 0,4 giây.
- Thời gian chờ queue trung bình là 0,15 giây.

**Câu hỏi 1: Throughput là bao nhiêu?**

\[
\lambda=\frac{3.600}{60}=60\text{ message/s}.
\]

**Câu hỏi 2: Số message trung bình trong hệ thống?**

\[
L=60\times0,4=24\text{ message}.
\]

**Câu hỏi 3: Số message trung bình trong queue?**

\[
L_q=60\times0,15=9\text{ message}.
\]

**Câu hỏi 4: Thời gian phục vụ trung bình?**

\[
S=0,4-0,15=0,25\text{ s}.
\]

**Câu hỏi 5: Số message trung bình đang được phục vụ?**

\[
L_s=60\times0,25=15\text{ message}.
\]

Kiểm tra:

\[
L=L_q+L_s=9+15=24.
\]

Nếu dashboard hiển thị trung bình 24 message trong pipeline nhưng queue depth trung bình chỉ 9, hai số liệu phù hợp: 15 message còn lại đang được worker xử lý.

## 19. Những nhầm lẫn thường gặp

1. **Cho rằng \(L\) là số worker:** \(L\) là số công việc trung bình trong ranh giới, gồm cả chờ và phục vụ.
2. **Dùng arrival rate khi hệ thống đang drop tải:** phải xác định nhóm công việc nào thực sự đi qua hệ thống và được tính trong \(W\).
3. **Dùng latency p95 thay cho mean latency:** định luật Little sử dụng thời gian lưu trung bình.
4. **Quên thời gian chờ:** \(W\) thường gồm cả queueing time và service time.
5. **Cho rằng số request luôn bằng \(\lambda W\) tại mọi thời điểm:** công thức liên hệ các giá trị trung bình, không phải ảnh chụp tức thời.
6. **Trộn metric ở các ranh giới khác nhau:** throughput toàn cụm không thể tùy tiện ghép với latency của một queue con.
7. **Cho rằng định luật Little chỉ đúng với Poisson:** định luật không yêu cầu arrival Poisson hoặc service exponential.
8. **Cho rằng biết \(L\), \(\lambda\), \(W\) là biết được p99:** công thức không mô tả phân phối latency.
9. **Cho rằng throughput tăng luôn làm latency giảm:** nếu hệ thống gần bão hòa, throughput có thể đứng lại trong khi queue và latency tăng.
10. **Cho rằng \(L\) chính là số thread cần tạo:** số việc đồng thời và số thread phụ thuộc mô hình I/O, worker và tài nguyên.

## 20. Ghi nhớ

Định luật Little liên hệ số công việc trung bình trong hệ thống, throughput và thời gian lưu trung bình:

\[
\boxed{L=\lambda W}
\]

Với hệ thống có hàng đợi, thời gian lưu gồm thời gian chờ và thời gian phục vụ; số việc trong hệ thống cũng gồm việc đang chờ và đang được phục vụ:

\[
W=W_q+S,\qquad L=L_q+L_s.
\]

Hãy xác định cùng một ranh giới, cùng loại công việc và cùng cửa sổ đo trước khi áp dụng công thức. Trong trạng thái ổn định, throughput hoàn tất cân bằng với tốc độ công việc đi vào được chấp nhận. Khi tải vượt năng lực, backlog và latency có thể tăng, làm số việc đồng thời tăng theo. **Định luật Little là công cụ kiểm tra và ước lượng mạnh cho hiệu năng, nhưng cần kết hợp số đo hàng đợi, service time, utilization và phân phối latency để tìm nguyên nhân và lập kế hoạch năng lực.**

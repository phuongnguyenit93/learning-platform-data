# Điều kiện dừng, số vòng lặp và tiêu chí hội tụ

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích cách một đồ thị dataflow dùng **feedback loop** để cập nhật trạng thái qua nhiều vòng lặp.
- Phân biệt điều kiện dừng theo số vòng cố định, điều kiện nghiệp vụ và tiêu chí hội tụ dựa trên sai số hoặc mức thay đổi.
- Chọn giữa absolute tolerance, relative tolerance, residual, objective improvement và điều kiện ổn định qua nhiều vòng.
- Thiết lập `maxIterations`, deadline, giới hạn tài nguyên và chính sách xử lý khi thuật toán chưa hội tụ.
- Phân biệt **convergence**, **termination**, **quiescence**, timeout và deadlock.
- Phân tích dao động, phân kỳ, giá trị không hữu hạn, dữ liệu trễ và trạng thái không nhất quán trong vòng lặp phân tán.
- Thiết kế cách phát tín hiệu dừng, drain công việc đang bay, checkpoint và hủy an toàn các nhánh feedback.
- Hiện thực một vòng lặp tìm điểm cố định bằng Java và kiểm tra kết quả theo tiêu chí hội tụ có giới hạn.

Trong **Dataflow Programming**, một đồ thị có thể chứa vòng phản hồi: kết quả của một lượt xử lý quay lại làm đầu vào cho lượt tiếp theo. Cấu trúc này xuất hiện trong thuật toán lặp, bộ điều khiển, xử lý tín hiệu, tối ưu hóa, mô hình học máy và các pipeline cập nhật trạng thái liên tục. Một vòng lặp chỉ có ý nghĩa vận hành khi hệ thống biết **khi nào cần chạy tiếp và khi nào phải dừng**.

Có bài toán cần chạy đúng `N` vòng, có bài toán chạy đến khi sai số đủ nhỏ, và có workflow dừng khi một trạng thái nghiệp vụ xuất hiện. Dù chọn cách nào, vẫn cần giới hạn trên để tránh vòng lặp vô hạn. Với pipeline phân tán, dừng tính toán còn đòi hỏi xác nhận rằng không còn task hoặc message thuộc vòng lặp cũ đang tiếp tục tạo ra kết quả.

## 1. Feedback loop và trạng thái qua các vòng

Một feedback loop nhận trạng thái hiện tại, tính trạng thái tiếp theo rồi đưa kết quả quay lại vòng xử lý:

```mermaid
flowchart LR
    INIT["Initial state x₀"] --> STEP["Transform / iteration step"]
    STEP --> NEXT["Next state xₙ₊₁"]
    NEXT --> CHECK{"Stop condition?"}
    CHECK -->|"Chưa"| STEP
    CHECK -->|"Rồi"| OUT["Final result"]
```

Gọi `x_n` là trạng thái sau vòng thứ `n`. Một phép lặp xác định có dạng:

\[
x_{n+1}=F(x_n)
\]

Trong đó `F` là phép biến đổi của một vòng. Với nhiều trạng thái hoặc nhiều actor, `x_n` có thể là vector, map theo key hoặc một tập token mang cùng `iterationId`.

Ví dụ, một pipeline tối ưu hóa có thể cập nhật tham số mô hình qua từng vòng. Một bộ điều khiển có thể so sánh giá trị đo với setpoint rồi tính lệnh điều khiển mới. Một thuật toán lan truyền nhãn có thể gửi trạng thái mới qua các cạnh của graph cho đến khi không còn nhãn thay đổi.

### 1.1. Một vòng lặp gồm những bước nào?

Một vòng lặp có kiểm soát thường thực hiện:

1. Đọc snapshot trạng thái đầu vòng `x_n`.
2. Tính các giá trị trung gian từ snapshot đó.
3. Ghép kết quả của các nhánh và tạo trạng thái ứng viên `x_{n+1}`.
4. Kiểm tra lỗi, giới hạn và điều kiện dừng.
5. Nếu tiếp tục, commit trạng thái mới và tăng iteration counter.
6. Nếu dừng, phát kết quả cuối cùng và ngăn vòng lặp tạo thêm lượt mới.

Điểm quan trọng là **thời điểm commit trạng thái**. Nếu một nhánh đọc `x_n` trong khi nhánh khác đã cập nhật một phần sang `x_{n+1}`, vòng lặp có thể dùng lẫn hai phiên bản. Cần quy định mỗi vòng đọc snapshot nào và khi nào trạng thái mới trở thành đầu vào của vòng sau.

### 1.2. Đồng bộ và bất đồng bộ trong feedback

Trong vòng lặp đồng bộ theo epoch, mọi task của vòng `n` hoàn tất trước khi trạng thái `x_{n+1}` được công bố. Cách này dễ xác định số vòng và so sánh trạng thái.

Trong vòng lặp bất đồng bộ, các actor có thể cập nhật state ngay khi nhận token. Một actor có thể đã xử lý vòng `n+1` trong khi actor khác vẫn đang xử lý vòng `n`. Cách này có thể tăng khả năng tiến triển nhưng làm tiêu chí hội tụ khó đánh giá hơn: snapshot quan sát được có thể chưa bao gồm mọi update đang bay.

## 2. Các kiểu điều kiện dừng

Không có một điều kiện dừng phù hợp cho mọi thuật toán. Trước khi chọn, cần xác định kết quả nào được xem là hoàn tất và hậu quả nếu dừng sớm hoặc chạy quá lâu.

| Kiểu dừng | Điều kiện | Ví dụ |
| --- | --- | --- |
| **Fixed iteration count** | Đã chạy đúng `N` vòng | Chạy 20 epoch huấn luyện |
| **Convergence-based** | Sai số hoặc mức thay đổi nhỏ hơn ngưỡng | Lặp đến khi residual dưới `ε` |
| **Business condition** | Trạng thái nghiệp vụ đã đạt | Đơn hàng chuyển sang `APPROVED` hoặc `REJECTED` |
| **No-progress** | Không có trạng thái/kết quả thay đổi trong một số vòng | Graph propagation không còn cập nhật nhãn |
| **Deadline/time budget** | Hết thời gian cho phép | Dừng tối ưu sau 2 giây |
| **Resource budget** | Hết số lần gọi, chi phí hoặc bộ nhớ cho phép | Tối đa 100 truy vấn ngoài |
| **External cancellation** | Người dùng hoặc supervisor yêu cầu dừng | Hủy workflow không còn cần thiết |
| **Source completion** | Nguồn hữu hạn đã kết thúc và dữ liệu còn lại đã được drain | Hoàn tất batch cuối |

### 2.1. Fixed iteration count

Với số vòng cố định:

\[
stop \iff n \geq N
\]

Ưu điểm là dễ dự đoán khối lượng xử lý và dễ kiểm thử. Nhược điểm là `N` vòng không bảo đảm thuật toán đã hội tụ. Nếu `N` quá nhỏ, kết quả có thể chưa đủ chính xác; nếu quá lớn, hệ thống tốn thời gian và tài nguyên cho những vòng không còn tạo thêm giá trị.

Fixed count phù hợp khi số vòng là một phần của thuật toán hoặc hợp đồng, ví dụ chạy đúng số epoch, số bước mô phỏng hoặc số lần cập nhật được quy định. Nếu chất lượng kết quả quan trọng, nên theo dõi thêm metric hội tụ ngay cả khi số vòng là cố định.

### 2.2. Convergence-based stopping

Với bài toán tìm điểm cố định, ta kỳ vọng:

\[
x_{n+1}\approx x_n
\]

Một tiêu chí đơn giản:

\[
\|x_{n+1}-x_n\| \leq \varepsilon
\]

Điều này chỉ cho biết hai trạng thái liên tiếp gần nhau theo norm đã chọn. Nó không tự chứng minh nghiệm đúng hoặc thuật toán hội tụ về nghiệm mong muốn. Cần xét tính chất của `F`, residual, objective và sai số thực tế.

### 2.3. Business condition

Một workflow có thể dừng khi đạt trạng thái nghiệp vụ, ví dụ:

```text
WHILE status == PENDING:
    evaluate payment
    if payment confirmed: status = SETTLED
    if payment rejected:  status = FAILED
```

Điều kiện dừng ở đây là trạng thái `SETTLED` hoặc `FAILED`, không phải “không còn token trong queue”. Nếu dịch vụ thanh toán chưa phản hồi, workflow vẫn đang pending. Cần deadline và chính sách retry/failure riêng.

### 2.4. No-progress stopping

Một vòng lặp có thể dừng khi không có thay đổi:

\[
\Delta_n = \#\{state\ entries\ changed\ in\ iteration\ n\}
\]

\[
stop \iff \Delta_n=0
\]

Ví dụ, thuật toán lan truyền nhãn đã đi qua toàn graph nhưng không có node nào đổi nhãn. Tuy nhiên, nếu còn message đang bay hoặc partition chưa hoàn tất, `Δ_n=0` tại một worker chưa đủ để kết luận toàn mạng không còn cập nhật.

## 3. Chọn tiêu chí hội tụ

Tiêu chí hội tụ phải phản ánh mục tiêu toán học hoặc nghiệp vụ của phép lặp. Chọn ngưỡng quá lỏng có thể dừng khi kết quả còn sai đáng kể; chọn ngưỡng quá chặt có thể làm thuật toán chạy lâu, bị giới hạn bởi sai số dấu phẩy động hoặc không bao giờ đạt ngưỡng.

### 3.1. Absolute tolerance

Sai khác tuyệt đối:

\[
\Delta_n=\|x_{n+1}-x_n\|
\]

Dừng khi:

\[
\Delta_n\leq\varepsilon_{abs}
\]

Absolute tolerance phù hợp khi độ lớn của đại lượng có ý nghĩa cố định. Ví dụ sai lệch nhiệt độ dưới `0,01 °C` hoặc sai số vị trí dưới `1 mm`.

### 3.2. Relative tolerance

Với dữ liệu có độ lớn thay đổi nhiều, sai số tuyệt đối có thể gây đánh giá không công bằng. Relative tolerance so sánh sai khác với độ lớn của trạng thái:

\[
\Delta_{rel}=\frac{\|x_{n+1}-x_n\|}{\max(\|x_{n+1}\|,s)}
\]

Trong đó `s` là scale floor dương để tránh chia cho 0 hoặc số quá nhỏ. Dừng khi:

\[
\Delta_{rel}\leq\varepsilon_{rel}
\]

### 3.3. Kết hợp absolute và relative tolerance

Một tiêu chí thường dùng là:

\[
\|x_{n+1}-x_n\|\leq
\varepsilon_{abs}+\varepsilon_{rel}\|x_{n+1}\|
\]

Absolute tolerance kiểm soát vùng gần 0; relative tolerance thích ứng với độ lớn của trạng thái. Với vector hoặc matrix, cần chọn norm phù hợp, chẳng hạn L1, L2 hoặc infinity norm.

### 3.4. Residual của bài toán

Trong nhiều bài toán, thay đổi giữa hai vòng nhỏ chưa chắc nghiệm đã đúng. Thay vào đó, đo **residual** thể hiện mức vi phạm phương trình hoặc điều kiện cần thỏa.

Ví dụ giải `Ax=b`, residual:

\[
r_n=Ax_n-b
\]

Có thể dừng khi:

\[
\|r_n\|\leq\varepsilon
\]

Với fixed-point iteration `x=F(x)`, residual có thể là:

\[
r_n=F(x_n)-x_n
\]

Residual gắn với điều kiện nghiệm của bài toán, nên thường có ý nghĩa hơn việc chỉ nhìn hai output liên tiếp. Nhưng vẫn phải chuẩn hóa theo scale và điều kiện của domain.

### 3.5. Objective improvement

Với tối ưu hóa, có thể theo dõi hàm mục tiêu `J(x_n)`. Một tiêu chí là mức cải thiện tương đối nhỏ:

\[
\frac{|J(x_{n+1})-J(x_n)|}{\max(|J(x_n)|,s)}
\leq\varepsilon_J
\]

Điều này hữu ích khi mục tiêu đã gần ổn định. Nhưng objective phẳng không nhất thiết đồng nghĩa tham số đã hội tụ hoặc nghiệm thỏa mọi ràng buộc; cần kết hợp gradient norm, feasibility residual hoặc điều kiện nghiệp vụ khác.

### 3.6. Ổn định qua nhiều vòng

Một lần sai khác nhỏ có thể chỉ là dao động ngẫu nhiên hoặc một bước tình cờ không thay đổi. Có thể yêu cầu tiêu chí đúng liên tiếp `K` vòng:

\[
stop \iff \Delta_n\leq\varepsilon
\quad\text{trong }K\text{ vòng liên tiếp}
\]

Điều này làm giảm khả năng dừng do một mẫu nhất thời. Đổi lại, hệ thống phải chạy thêm các vòng để xác nhận ổn định. `K` cần được chọn theo mức nhiễu và chi phí mỗi vòng.

## 4. Giới hạn trên và chính sách khi chưa hội tụ

Một vòng lặp dựa trên tolerance vẫn có thể không bao giờ đạt ngưỡng. Ví dụ hàm biến đổi dao động, phân kỳ, có noise hoặc tolerance nhỏ hơn độ chính xác số học có thể đạt. Do đó, **maxIterations là hàng rào an toàn**, kể cả khi điều kiện dừng chính là convergence.

Một điều kiện dừng thực tế có thể là:

\[
stop = converged \lor (n\geq N_{max}) \lor deadline \lor cancelled
\]

Kết quả cần phân biệt lý do dừng:

| Trạng thái kết thúc | Ý nghĩa | Hành động downstream |
| --- | --- | --- |
| `CONVERGED` | Đã thỏa tiêu chí hội tụ | Có thể công bố kết quả theo hợp đồng |
| `MAX_ITERATIONS` | Hết số vòng nhưng chưa hội tụ | Chấp nhận kết quả gần đúng, retry hoặc báo không đạt |
| `DEADLINE_EXCEEDED` | Hết ngân sách thời gian | Trả trạng thái timeout hoặc dùng kết quả tốt nhất đã lưu |
| `CANCELLED` | Có yêu cầu hủy | Ngừng phát vòng mới, cleanup tài nguyên |
| `DIVERGED` | Sai số/residual tăng vượt ngưỡng hoặc giá trị không hợp lệ | Dừng và báo lỗi thuật toán/dữ liệu |
| `FAILED` | Một bước xử lý gặp lỗi | Áp dụng retry/fallback/failure propagation |
| `BUSINESS_TERMINAL` | Đạt trạng thái nghiệp vụ cuối | Chuyển workflow sang bước tiếp theo |

Không nên trả một boolean `success` duy nhất nếu downstream cần phân biệt hội tụ với hết số vòng. `MAX_ITERATIONS` không đồng nghĩa `CONVERGED`.

### 4.1. Phát hiện phân kỳ và dao động

Các dấu hiệu cần theo dõi:

- Residual tăng liên tục qua nhiều vòng.
- Norm của trạng thái vượt giới hạn domain.
- Giá trị xuất hiện `NaN`, `+Infinity` hoặc `-Infinity`.
- Trạng thái lặp qua lại giữa hai hoặc nhiều giá trị (*oscillation*).
- Objective tăng/giảm trái với tính chất thuật toán được kỳ vọng.
- Không có tiến triển dù đã chạy nhiều vòng.

Một cách phát hiện đơn giản là lưu một cửa sổ `K` giá trị residual gần nhất và dừng nếu chúng tăng liên tục hoặc vượt ngưỡng an toàn. Với thuật toán có thể dao động hợp lệ, không được coi mọi lần tăng residual là phân kỳ; tiêu chí phải dựa trên tính chất thuật toán.

### 4.2. Damping và relaxation

Với một số phép lặp, có thể giảm dao động bằng relaxation:

\[
x_{n+1}=(1-\alpha)x_n+\alpha F(x_n)
\]

Trong đó `α` là hệ số relaxation. `α=1` là cập nhật đầy đủ; `0<α<1` giảm bước cập nhật. Chọn `α` có thể cải thiện ổn định trong một số bài toán nhưng không bảo đảm hội tụ cho mọi hàm `F`. Cần kiểm chứng theo domain và phân tích thuật toán.

## 5. Ước lượng số vòng lặp

Nếu chỉ chạy fixed count, số vòng thường đến từ yêu cầu thuật toán, kinh nghiệm hoặc benchmark. Nếu phép biến đổi có bảo đảm co (*contraction*) với hệ số `q`, `0<q<1`, có thể ước lượng số vòng để đạt sai số mục tiêu.

Với fixed-point iteration:

\[
\|F(x)-F(y)\|\leq q\|x-y\|
\]

Một cận sai số hậu nghiệm thường dùng là:

\[
\|x_n-x^*\|\leq
\frac{q}{1-q}\|x_n-x_{n-1}\|
\]

trong đó `x*` là điểm cố định. Khi có cận `q` hợp lệ, có thể dùng sai khác hai vòng để ước lượng sai số tới nghiệm. Nếu không có tính chất contraction hoặc giả định tương đương, không được coi công thức này là bảo đảm chung.

Từ cận tiên nghiệm:

\[
\|x_n-x^*\|\leq
\frac{q^n}{1-q}\|x_1-x_0\|
\]

có thể chọn `n` sao cho vế phải không vượt tolerance. Điều này giúp ước lượng ngân sách vòng lặp trước khi chạy.

### 5.1. Ví dụ ước lượng

Giả sử `q=0,5`, `||x_1-x_0||=1` và muốn cận sai số nhỏ hơn `0,001`:

\[
\frac{0.5^n}{1-0.5}\times1\leq0.001
\]

\[
0.5^n\leq0.0005
\]

Suy ra `n` cần ít nhất 11 vòng. Đây là ước lượng theo giả định contraction và cận đã nêu; thời gian thực thi thực tế còn phụ thuộc chi phí mỗi vòng và scheduler.

## 6. Dừng vòng lặp trong dataflow phân tán

Trong một process đơn, ta có thể kiểm tra counter và state ngay sau mỗi vòng. Trong graph phân tán, các actor chạy đồng thời, message có thể đang trên đường truyền và mỗi partition có thể nhìn thấy một snapshot khác nhau.

**Queue rỗng tại một worker không chứng minh toàn graph đã kết thúc.** Có thể vẫn còn message trên mạng, callback đang chạy, timer sẽ phát token hoặc actor khác sắp tạo thêm công việc.

### 6.1. Termination và quiescence

- **Quiescence cục bộ:** một actor hiện không có việc để chạy.
- **Global quiescence:** mọi actor không hoạt động và không còn message/công việc đang bay trong phạm vi được xét.
- **Termination:** workflow đã đạt điều kiện kết thúc theo hợp đồng; không còn nguồn nào được phép tạo thêm công việc thuộc workflow đó.
- **Convergence:** trạng thái đã đạt tiêu chí ổn định/sai số của thuật toán.

Các khái niệm này không đồng nghĩa. Một graph có thể quiescent tạm thời nhưng chưa terminated vì source vẫn có thể phát token. Một thuật toán có thể đã hội tụ nhưng vẫn cần drain kết quả cuối. Một workflow có thể terminated do deadline dù chưa hội tụ.

### 6.2. Điều kiện phát hiện kết thúc toàn cục

Một giao thức phát hiện kết thúc thường phải xét đồng thời:

1. Không actor nào đang thực thi hoặc giữ task chưa hoàn tất.
2. Không có token/message đang nằm trong channel, queue hoặc trên đường truyền.
3. Không có callback, timer, retry hoặc async request nào còn quyền tạo thêm token.
4. Nguồn đầu vào đã được đóng hoặc coordinator đã quyết định không nhận thêm dữ liệu cho epoch đó.
5. Các kết quả cần thiết đã được commit/checkpoint theo hợp đồng.

Các hệ thống phân tán có thể dùng coordinator, barrier, epoch marker, acknowledgement hoặc thuật toán termination detection phù hợp. Chỉ kiểm tra `queue.isEmpty()` ở một thời điểm là không đủ.

### 6.3. Barrier theo iteration/epoch

Một cách tổ chức dễ suy luận là gắn `iterationId` vào token. Các worker xử lý toàn bộ dữ liệu của epoch `n`, phát kết quả và báo hoàn tất. Coordinator đợi barrier của epoch rồi mới:

- Tổng hợp metric hội tụ.
- Quyết định tiếp tục epoch `n+1` hay dừng.
- Công bố snapshot state nhất quán.
- Phát tín hiệu đóng hoặc bắt đầu epoch mới.

```mermaid
flowchart TD
    START["Epoch n"] --> WORKERS["Workers xử lý partitions"]
    WORKERS --> DRAIN["Drain messages / await barrier"]
    DRAIN --> METRIC["Aggregate residual / delta"]
    METRIC --> CHECK{"Converged or limit reached?"}
    CHECK -->|"No"| NEXT["Commit state n+1"]
    NEXT --> START2["Epoch n+1"]
    START2 --> WORKERS
    CHECK -->|"Yes"| FINAL["Commit final state and stop"]
```

Barrier làm tăng latency mỗi vòng vì phải chờ partition chậm nhất, nhưng giúp tiêu chí hội tụ được tính trên một snapshot đầy đủ. Với thuật toán bất đồng bộ không có barrier, cần một tiêu chí snapshot/termination detection khác để không kết luận dựa trên dữ liệu chưa hoàn tất.

## 7. Feedback loop, token khởi tạo và điều kiện dừng

Một feedback channel thường cần token khởi tạo để actor đầu tiên có thể chạy. Token đó có thể là trạng thái ban đầu `x_0`. Mỗi vòng tạo `x_{n+1}` rồi đưa lại channel.

```mermaid
flowchart LR
    INIT["Initial state x₀"] --> ITER["Iteration actor"]
    ITER --> STATE["State xₙ₊₁"]
    STATE --> GUARD{"Continue?"}
    GUARD -->|"Yes"| FEEDBACK["Feedback channel"]
    FEEDBACK --> ITER
    GUARD -->|"No"| RESULT["Final output"]
```

Guard phải dựa trên state đã được commit và metric đã được tổng hợp cho đúng iteration. Nếu một nhánh vẫn có thể phát token cho epoch cũ sau khi guard đã quyết định dừng, token đó có thể vô tình kích hoạt vòng mới hoặc ghi đè kết quả cuối.

### 7.1. Dừng có kiểm soát

Khi điều kiện dừng đúng:

1. Ngừng phát task/token cho iteration tiếp theo.
2. Chờ hoặc hủy các task thuộc iteration hiện tại theo policy.
3. Drain những message đã được chấp nhận nếu cần bảo toàn kết quả.
4. Commit snapshot cuối cùng và trạng thái kết thúc.
5. Đóng feedback channel hoặc phát `Stop(epoch)` để các actor downstream giải phóng state.
6. Release buffer, lease, connection và các tài nguyên đang giữ.

Không nên chỉ ngắt một cạnh feedback rồi bỏ mặc các actor đang chờ. Chúng có thể giữ thread, buffer hoặc state join vô thời hạn.

### 7.2. Epoch fencing

Một token nên mang `runId` và `iterationId`. Khi đã dừng tại epoch `n`, runtime có thể từ chối token thuộc epoch cũ hoặc token tạo ra sau khi run đã đóng. Điều này đặc biệt quan trọng khi task bất đồng bộ hoàn tất muộn hoặc retry sau timeout.

Ví dụ:

```text
(run=R-9, iteration=12, state=...)
(run=R-9, iteration=13, state=...)
Stop(run=R-9, finalIteration=13)
```

Nếu callback cũ phát kết quả `(R-9, iteration=12)` sau khi đã commit iteration 13, coordinator có thể nhận diện đó là kết quả stale và không cho phép ghi đè state cuối.

## 8. Đồng bộ cập nhật và tiêu chí hội tụ

Trong graph nhiều actor, cách cập nhật state ảnh hưởng đến cách diễn giải convergence.

### 8.1. Jacobi-style update

Mọi actor đọc snapshot `x_n`, tính update riêng và cùng commit thành `x_{n+1}` sau barrier. Không actor nào nhìn thấy update mới của actor khác trong cùng vòng.

Ưu điểm:

- Dễ tạo snapshot nhất quán.
- Kết quả mỗi vòng ít phụ thuộc thứ tự chạy worker nếu phép tính thuần.
- Dễ tổng hợp residual hoặc delta sau barrier.

Đánh đổi là cần giữ snapshot và chờ barrier; dữ liệu có thể cần thêm một vòng mới mới lan truyền đến actor khác.

### 8.2. Gauss-Seidel-style hoặc asynchronous update

Actor có thể sử dụng giá trị mới nhất đã được cập nhật trước đó thay vì đợi tất cả actor hoàn tất một epoch. Cách này có thể hội tụ nhanh hơn trong một số bài toán, nhưng thứ tự cập nhật có thể ảnh hưởng quỹ đạo và kết quả trung gian.

Khi dùng asynchronous update, cần xác định:

- Giá trị nào được coi là mới nhất và version của nó.
- Update có thể bị áp dụng trùng hoặc đảo thứ tự không.
- Residual được tính từ snapshot nào.
- Có điều kiện fairness để mọi partition cuối cùng nhận update không.
- Khi nào có thể khẳng định không còn update đang bay.

Không thể lấy một delta nhỏ ở một partition làm bằng chứng toàn graph đã hội tụ.

### 8.3. Stable output trong nhiều vòng

Một hệ thống có thể yêu cầu output không thay đổi trong `K` epoch liên tiếp. Điều kiện này dễ áp dụng cho graph propagation hoặc trạng thái phân loại. Nhưng phải đợi toàn bộ output của mỗi epoch được xác nhận hoàn tất. Nếu chỉ một partition chưa cập nhật vì message chậm, output có thể tạm thời đứng yên rồi lại thay đổi sau đó.

## 9. Java 17: fixed-point iteration với tolerance và maxIterations

Ví dụ sau giải điểm cố định của:

\[
x=\cos(x)
\]

Ta lặp `x_{n+1}=cos(x_n)` cho đến khi sai khác liên tiếp đủ nhỏ hoặc đạt `maxIterations`. Hàm `cos` có điểm cố định trong miền được xét; ví dụ này minh họa điều kiện dừng, không phải một framework dataflow phân tán.

```java
public class FixedPointIterationDemo {
    enum StopReason {
        CONVERGED,
        MAX_ITERATIONS,
        NON_FINITE
    }

    record Result(
        double value,
        int iterations,
        double lastDelta,
        StopReason reason
    ) {}

    static Result solve(
        double initial,
        double absTolerance,
        double relTolerance,
        int maxIterations
    ) {
        if (!Double.isFinite(initial)
                || absTolerance < 0
                || relTolerance < 0
                || maxIterations <= 0) {
            throw new IllegalArgumentException("Invalid iteration settings");
        }

        double current = initial;
        double lastDelta = Double.POSITIVE_INFINITY;

        for (int iteration = 1; iteration <= maxIterations; iteration++) {
            double next = Math.cos(current);
            if (!Double.isFinite(next)) {
                return new Result(current, iteration, lastDelta,
                    StopReason.NON_FINITE);
            }

            lastDelta = Math.abs(next - current);
            double scale = Math.max(Math.abs(next), Math.abs(current));
            double tolerance = absTolerance + relTolerance * scale;

            if (lastDelta <= tolerance) {
                return new Result(next, iteration, lastDelta,
                    StopReason.CONVERGED);
            }

            current = next;
        }

        return new Result(current, maxIterations, lastDelta,
            StopReason.MAX_ITERATIONS);
    }

    public static void main(String[] args) {
        Result result = solve(1.0, 1e-10, 1e-10, 1_000);
        System.out.println(result);
    }
}
```

Chạy với JDK 17 trở lên:

```bash
javac FixedPointIterationDemo.java
java FixedPointIterationDemo
```

Kết quả hội tụ xấp xỉ:

```text
Result[value=0.739085133..., iterations=..., lastDelta=..., reason=CONVERGED]
```

Số vòng chính xác phụ thuộc tolerance và cách làm tròn dấu phẩy động. Chương trình phân biệt `CONVERGED` với `MAX_ITERATIONS`; nếu đạt giới hạn mà chưa hội tụ, caller có thể lưu kết quả gần nhất nhưng phải công bố đúng trạng thái.

### 9.1. Điều gì được kiểm tra trong ví dụ?

- `lastDelta` là sai khác giữa hai trạng thái liên tiếp.
- Ngưỡng kết hợp absolute và relative tolerance giúp xử lý cả vùng gần 0 lẫn giá trị lớn.
- `maxIterations` bảo đảm vòng lặp có giới hạn.
- `Double.isFinite` ngăn tiếp tục khi kết quả là `NaN` hoặc vô cực.
- `StopReason` cho biết lý do kết thúc để downstream không nhầm hết vòng với hội tụ.

**Giới hạn:** `lastDelta` nhỏ là tiêu chí dừng được chọn cho ví dụ, không phải bằng chứng phổ quát rằng mọi bài toán đã tìm được nghiệm đúng. Với bài toán thực tế, nên đo residual hoặc điều kiện tối ưu gắn với domain.

## 10. Java: vòng lặp bất đồng bộ có giới hạn

Với một bước xử lý bất đồng bộ, có thể xây dựng vòng lặp bằng `CompletableFuture`. Cần tránh tạo một chuỗi đệ quy đồng bộ không giới hạn; ví dụ sau dùng executor và một hàm điều phối để lên lịch lượt tiếp theo sau khi future hiện tại hoàn tất.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Function;

public class AsyncIterationDemo {
    record State(double value, int iteration) {}
    record Result(State state, boolean converged) {}

    static CompletableFuture<Result> iterate(
        State initial,
        int maxIterations,
        double tolerance,
        Executor executor,
        Function<Double, CompletableFuture<Double>> asyncStep
    ) {
        CompletableFuture<Result> result = new CompletableFuture<>();
        schedule(initial, maxIterations, tolerance, executor, asyncStep, result);
        return result;
    }

    private static void schedule(
        State state,
        int maxIterations,
        double tolerance,
        Executor executor,
        Function<Double, CompletableFuture<Double>> asyncStep,
        CompletableFuture<Result> result
    ) {
        if (state.iteration() >= maxIterations) {
            result.complete(new Result(state, false));
            return;
        }

        CompletableFuture<Double> step;
        try {
            step = asyncStep.apply(state.value());
        } catch (Throwable error) {
            result.completeExceptionally(error);
            return;
        }

        step.whenCompleteAsync((next, error) -> {
            if (error != null) {
                result.completeExceptionally(error);
                return;
            }
            if (next == null || !Double.isFinite(next)) {
                result.completeExceptionally(
                    new IllegalStateException("Invalid next state"));
                return;
            }

            State updated = new State(next, state.iteration() + 1);
            if (Math.abs(next - state.value()) <= tolerance) {
                result.complete(new Result(updated, true));
            } else {
                executor.execute(() -> schedule(
                    updated, maxIterations, tolerance,
                    executor, asyncStep, result));
            }
        }, executor);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Function<Double, CompletableFuture<Double>> step = value ->
                CompletableFuture.supplyAsync(() -> Math.cos(value), executor);

            Result result = iterate(
                new State(1.0, 0), 1_000, 1e-10, executor, step
            ).join();

            System.out.println(result);
        } finally {
            executor.shutdown();
        }
    }
}
```

Chạy:

```bash
javac AsyncIterationDemo.java
java AsyncIterationDemo
```

Ví dụ thể hiện một bước bất đồng bộ hoàn tất rồi mới quyết định có lên lịch bước tiếp theo hay không. `maxIterations` giới hạn số vòng và exception được truyền ra future kết quả.

**Giới hạn:** đây là một vòng lặp bất đồng bộ tuần tự theo từng iteration; nó chưa triển khai cancellation token, deadline, retry hoặc checkpoint. Trong hệ thống thực tế, cần truyền trạng thái hủy vào `asyncStep`, ngăn lên lịch vòng mới sau cancellation và xử lý task đã chạy nhưng hoàn tất muộn. Không nên gọi `join()` trên chính worker duy nhất mà callback cần dùng để hoàn tất.

## 11. Lỗi thường gặp khi thiết kế điều kiện dừng

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ dùng tolerance, không có max iteration | Vòng lặp có thể chạy vô hạn | Luôn đặt giới hạn vòng/deadline |
| Nhầm `MAX_ITERATIONS` với `CONVERGED` | Công bố kết quả chưa đạt như kết quả hội tụ | Trả stop reason tường minh |
| Chỉ đo delta giữa hai vòng | Hai trạng thái gần nhau nhưng residual vẫn lớn | Đo residual/constraint/objective phù hợp |
| Tolerance quá chặt | Chạy lâu hoặc không đạt do giới hạn số học | Chọn ngưỡng theo scale và precision |
| Dừng sau một vòng không thay đổi | Có thể chỉ do dữ liệu đến trễ hoặc partition chưa chạy | Chờ barrier/global quiescence hoặc đủ K vòng |
| Queue rỗng được coi là kết thúc | Message đang bay hoặc callback có thể phát thêm token | Dùng termination detection và close signal |
| Không gắn iteration ID | Kết quả cũ có thể ghi đè state mới | Dùng runId/epoch/version |
| Hủy vòng nhưng không cleanup | Rò rỉ permit, buffer, connection và task | Drain/cancel/release theo lifecycle |
| Không phát hiện NaN/Infinity | Tiêu chí so sánh có thể không hoạt động như mong đợi | Kiểm tra finite và domain bounds |
| Dùng asynchronous update nhưng đo như snapshot đồng bộ | Kết luận hội tụ quá sớm | Xác định snapshot, watermark hoặc giao thức hội tụ phân tán |

## 12. Quan sát và kiểm thử vòng lặp

Nên ghi nhận theo từng run và iteration:

| Metric | Ý nghĩa |
| --- | --- |
| `iteration_count` | Số vòng đã hoàn tất |
| `iteration_duration_seconds` | Thời gian mỗi vòng |
| `state_delta` | Mức thay đổi giữa hai snapshot |
| `residual_norm` | Mức vi phạm phương trình/điều kiện nghiệm |
| `objective_value` | Giá trị hàm mục tiêu nếu có |
| `convergence_streak` | Số vòng liên tiếp thỏa điều kiện ổn định |
| `in_flight_messages` | Số message thuộc vòng đang xử lý còn đang bay |
| `pending_actors` | Số actor chưa hoàn tất epoch |
| `stop_reason` | Lý do kết thúc: converged, max, deadline, cancel, error |
| `last_progress_timestamp` | Thời điểm cuối cùng state hoặc token có tiến triển |

Đây là tên metric gợi ý. `runId`, `iterationId` và key cụ thể nên nằm trong log/trace hoặc metadata có kiểm soát; không dùng ID duy nhất làm label metric có cardinality không giới hạn.

### 12.1. Các tình huống cần kiểm thử

1. **Hội tụ nhanh:** tiêu chí đạt trước `maxIterations`; stop reason phải là `CONVERGED`.
2. **Không hội tụ:** đạt `maxIterations` trước tolerance; kết quả phải báo `MAX_ITERATIONS`.
3. **Phân kỳ:** residual tăng hoặc state vượt domain; dừng theo policy an toàn.
4. **Dao động:** state lặp giữa hai giá trị; kiểm tra oscillation/no-progress detection.
5. **Giá trị không hữu hạn:** `NaN` hoặc infinity không được coi là delta nhỏ.
6. **Một partition chậm:** không kết luận hội tụ khi epoch chưa qua barrier.
7. **Message đến muộn:** token epoch cũ không được ghi đè state mới.
8. **Cancellation:** không lên lịch iteration mới và giải phóng tài nguyên đang giữ.
9. **Restart:** khôi phục iteration counter, snapshot và metric cần thiết từ checkpoint.
10. **Deadline:** dừng đúng ngân sách và công bố rõ kết quả tốt nhất đã lưu nếu có.

## 13. Quy trình thiết kế điều kiện dừng

1. **Xác định semantics:** vòng lặp cần tìm điểm cố định, tối ưu, lan truyền trạng thái hay chờ điều kiện nghiệp vụ?
2. **Định nghĩa state:** trường nào được cập nhật, version nào thuộc cùng iteration và snapshot được commit khi nào?
3. **Chọn tiêu chí chính:** fixed count, residual, delta, objective, business state hoặc no-progress.
4. **Chọn scale/tolerance:** absolute, relative, norm và số vòng ổn định liên tiếp.
5. **Đặt giới hạn an toàn:** max iteration, deadline, resource budget và cancellation.
6. **Định nghĩa kết quả chưa hội tụ:** trả best-so-far, retry, fallback hay báo lỗi?
7. **Thiết kế termination protocol:** đóng source, barrier/drain message, ngăn phát vòng mới và cleanup actor.
8. **Gắn epoch/version:** từ chối update stale sau khi commit trạng thái mới hoặc dừng run.
9. **Đo và kiểm thử:** delta, residual, queue/in-flight, iteration duration, stop reason và phục hồi sau restart.

## 14. Bài tập thực hành

### Bài 1: chọn điều kiện dừng

Chọn tiêu chí phù hợp và giải thích cho từng tình huống:

1. Một job huấn luyện phải chạy đúng 30 epoch theo cấu hình.
2. Một solver lặp đến khi residual dưới `1e-6`.
3. Một workflow thanh toán kết thúc khi trạng thái là `SETTLED` hoặc `FAILED`.
4. Một thuật toán lan truyền nhãn kết thúc khi không còn node thay đổi sau khi toàn graph hoàn tất một epoch.

### Bài 2: absolute và relative tolerance

Một phép lặp có hai trạng thái liên tiếp:

```text
x_n     = 1,000,000
x_(n+1) = 1,000,000.5
```

1. Delta tuyệt đối là bao nhiêu?
2. Relative delta xấp xỉ bao nhiêu?
3. Vì sao absolute tolerance `0,01` và relative tolerance `1e-6` có thể dẫn đến quyết định khác nhau?

### Bài 3: giới hạn vòng lặp

Một thuật toán dừng khi `delta <= 1e-5` hoặc `n >= 500`.

1. Nếu vòng 320 đạt delta `8e-6`, stop reason là gì?
2. Nếu đến vòng 500 delta vẫn là `2e-4`, stop reason là gì?
3. Vì sao không nên trả cả hai trường hợp dưới nhãn `success=true` mà không có trạng thái chi tiết?

### Bài 4: termination phân tán

Ba worker đều báo local queue rỗng. Coordinator định kết luận graph đã kết thúc.

1. Nêu ít nhất ba lý do kết luận đó có thể sai.
2. Cần kiểm tra thêm điều kiện nào để xác nhận global termination?
3. Barrier theo epoch giúp gì cho tiêu chí hội tụ?

### Bài 5: feedback và stale update

Run `R-5` đã commit iteration 12 và quyết định dừng. Một callback của iteration 11 hoàn tất muộn và gửi state update.

1. Vì sao update này phải được nhận diện là stale?
2. Cần metadata nào trên token?
3. Coordinator nên xử lý update đó ra sao?

### Bài 6: phân biệt hội tụ và dừng

Một pipeline đạt `maxIterations=100` nhưng residual vẫn lớn. Nó đã terminated chưa? Nó đã converged chưa? Nêu trạng thái kết thúc phù hợp và các lựa chọn downstream.

### Đáp án tham khảo

- **Bài 1:** (1) Fixed iteration count; (2) Residual-based convergence kèm max iteration; (3) Business terminal condition kèm deadline; (4) No-progress sau global barrier/termination check, không chỉ dựa trên một worker không có update.
- **Bài 2:** Delta tuyệt đối là `0,5`; relative delta xấp xỉ `0,5/1.000.000,5 ≈ 5×10^-7`. Absolute tolerance `0,01` không đạt vì `0,5 > 0,01`; relative tolerance `1e-6` đạt vì `5×10^-7 < 1e-6`. Cần chọn tiêu chí phù hợp scale của domain.
- **Bài 3:** Vòng 320 là `CONVERGED`; vòng 500 là `MAX_ITERATIONS`. Trường hợp thứ hai chưa thỏa tiêu chí chất lượng, nên downstream phải biết để quyết định chấp nhận best-so-far, retry hoặc báo không đạt.
- **Bài 4:** Có thể còn message trên network, callback đang chạy, timer/retry sắp phát token hoặc source vẫn mở. Cần xác nhận không actor active, không message/in-flight work, không producer nào còn phát, mọi partition/epoch đã đóng và kết quả đã được commit. Barrier giúp tính metric trên snapshot đầy đủ.
- **Bài 5:** Iteration 11 cũ hơn state đã commit ở iteration 12; nhận nó có thể ghi đè trạng thái cuối. Token cần `runId`, `iterationId` và version/key phù hợp. Coordinator từ chối hoặc đưa vào log chẩn đoán, không áp dụng vào state đã đóng.
- **Bài 6:** Workflow có thể đã terminated vì đạt giới hạn vòng, nhưng chưa converged. Stop reason là `MAX_ITERATIONS`; downstream có thể chấp nhận kết quả gần đúng theo policy, chạy lại với cấu hình khác hoặc báo lỗi chất lượng.

## Tổng kết

Một feedback loop cần điều kiện dừng rõ ràng để kiểm soát số vòng, chất lượng kết quả và tài nguyên. Fixed count phù hợp khi số vòng là yêu cầu; convergence criteria phù hợp khi có delta, residual hoặc objective phản ánh mục tiêu; business condition phù hợp với workflow trạng thái. Dù dùng cách nào, luôn cần max iteration, deadline và stop reason tường minh. Trong dataflow phân tán, **convergence không đồng nghĩa termination hay quiescence**: phải xét snapshot nhất quán, message đang bay, callback, source và feedback token trước khi đóng vòng. Gắn iteration ID, barrier/checkpoint, cancellation và cleanup đúng vòng đời giúp hệ thống dừng có kiểm soát mà không để update cũ làm sai trạng thái cuối.

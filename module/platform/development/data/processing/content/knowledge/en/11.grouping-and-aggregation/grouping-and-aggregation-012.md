# Tính phân vị hoặc thống kê xấp xỉ với sai số được công bố

> **Chương:** Nhóm và tổng hợp  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Tính phân vị theo nhóm/cửa sổ, lựa chọn giữa kết quả chính xác và xấp xỉ, xác định rõ loại sai số có thể bảo đảm, cùng điều kiện làm cho bảo đảm đó còn hiệu lực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **trung bình, trung vị (p50), p90, p95, p99** và giải thích vì sao phân vị phù hợp để quan sát phần đuôi của phân bố.
2. Nêu rõ **định nghĩa phân vị chính xác** đang dùng, đặc biệt sự khác nhau giữa **nearest-rank** và **nội suy tuyến tính**.
3. So sánh **sort chính xác**, **histogram có bucket cố định**, **quantile sketch** và **lấy mẫu** theo độ chính xác, bộ nhớ, khả năng hợp nhất và giới hạn sử dụng.
4. Phân biệt **sai số giá trị**, **sai số hạng (rank error)**, **sai số tương đối** và **mức tin cậy xác suất**; không đánh đồng các bảo đảm.
5. Viết chương trình **Java 17 với Collections và Stream API** tính p50/p95/p99 chính xác, đồng thời xấp xỉ bằng histogram và kiểm tra sai số đã công bố.
6. Thiết kế cách áp dụng cho **batch, streaming và xử lý phân tán**, có quy tắc dữ liệu đến muộn, window, trạng thái, backpressure, khôi phục và đối soát.

## 1. Khi nào cần phân vị thay vì chỉ tính trung bình?

Giả sử một dịch vụ xử lý đơn hàng có 20 lần gọi. Phần lớn yêu cầu hoàn thành rất nhanh, nhưng một số yêu cầu có thời gian chờ cao. Nếu chỉ báo **trung bình**, người vận hành khó nhận ra trải nghiệm của các yêu cầu chậm nhất.

Các chỉ số thường dùng:

| Chỉ số | Ý nghĩa | Khi hữu ích |
| --- | --- | --- |
| `count` | Số quan sát hợp lệ | Đánh giá độ lớn tập dữ liệu và tính đầy đủ |
| `sum` | Tổng giá trị | Cộng doanh thu, lưu lượng, thời gian xử lý tích lũy |
| `mean` | Trung bình cộng | Quan sát mức độ tổng thể; nhạy với ngoại lệ |
| `min`/`max` | Giá trị nhỏ nhất/lớn nhất | Phát hiện biên cực đoan và lỗi dữ liệu |
| `p50` | Mốc giữa của phân bố theo quy tắc phân vị đã chọn | Độ trễ điển hình |
| `p90`/`p95` | Mốc mà khoảng 90%/95% quan sát không vượt quá | Đánh giá phần đuôi |
| `p99` | Mốc mà khoảng 99% quan sát không vượt quá | Theo dõi yêu cầu rất chậm |
| `distinct count` | Số khóa khác nhau | Biết số người dùng/thiết bị/đơn hàng duy nhất |

**p95 không có nghĩa là mọi yêu cầu đều nhanh hơn p95.** Với định nghĩa nearest-rank, ít nhất 95% quan sát trong **tập đã đo** có giá trị không vượt mốc được chọn. Đối với tập nhỏ hoặc có nhiều giá trị trùng, tỷ lệ thực tế có thể lớn hơn 95%. p95 cũng không phải xác suất một yêu cầu trong tương lai chắc chắn hoàn thành dưới mốc đó.

Trong **DATA_PROCESSING**, tính phân vị là một công đoạn **gom nhóm và tổng hợp** sau các bước đọc, chuẩn hóa, kiểm tra hợp đồng, lọc nghiệp vụ và xử lý dữ liệu trùng. Nếu các bước trước sai, việc dùng thuật toán phân vị chính xác nhất cũng không cứu được ý nghĩa kết quả.

## 2. Phân vị “chính xác” cũng cần một định nghĩa rõ ràng

Có nhiều quy ước tính phân vị hợp lệ. Hai hệ thống có thể dùng cùng dữ liệu nhưng trả giá trị khác nhau nếu một bên dùng **nearest-rank**, bên kia dùng **nội suy tuyến tính**.

### 2.1. Nearest-rank trên tập hữu hạn

Cho \(n>0\) quan sát đã sắp xếp không giảm:

\[
x_{(1)} \le x_{(2)} \le \cdots \le x_{(n)}
\]

Với \(0<p\le 1\), phân vị theo **nearest-rank** là:

\[
Q_{\mathrm{NR}}(p)=x_{(\lceil pn\rceil)}
\]

Nếu cho phép \(p=0\), ta quy ước riêng \(Q_{\mathrm{NR}}(0)=x_{(1)}\). Khi \(p=1\), kết quả là phần tử lớn nhất.

Ví dụ 20 quan sát thời gian hoàn tất yêu cầu, đơn vị **mili giây (ms)**:

~~~text
45, 60, 70, 85, 95,
100, 110, 125, 140, 160,
175, 190, 210, 230, 260,
300, 350, 420, 650, 900
~~~

| Phân vị | Hạng \(\lceil pn\rceil\) | Quan sát ở hạng đó |
| --- | ---: | ---: |
| p50 | \(\lceil 0{,}5 \times 20\rceil=10\) | **160 ms** |
| p90 | \(\lceil 0{,}9 \times 20\rceil=18\) | **420 ms** |
| p95 | \(\lceil 0{,}95 \times 20\rceil=19\) | **650 ms** |
| p99 | \(\lceil 0{,}99 \times 20\rceil=20\) | **900 ms** |

Với 20 quan sát, p99 nearest-rank bằng giá trị **lớn nhất**, nên rất dễ thay đổi khi xuất hiện một yêu cầu cực chậm. Không nên suy từ p99 của 20 sự kiện rằng đã đo chính xác phần đuôi 1% của một tổng thể lớn.

### 2.2. Nội suy tuyến tính

Một quy ước phổ biến khác (thường gọi là phương pháp **linear interpolation**, tương ứng một cách định nghĩa phân vị mẫu) dùng vị trí **zero-based**:

\[
h=p(n-1),\qquad j=\lfloor h\rfloor,\qquad f=h-j
\]

\[
Q_{\mathrm{linear}}(p)=(1-f)x_{(j+1)}+
f x_{(\min(j+2,n))}
\]

Với cùng 20 số:

- **p50 nội suy:** vị trí 9,5 giữa phần tử thứ 10 là 160 và phần tử thứ 11 là 175, nên **167,5 ms**.
- **p90 nội suy:** vị trí 17,1 giữa 420 và 650, nên **443 ms**.
- **p95 nội suy:** vị trí 18,05 giữa 650 và 900, nên **662,5 ms**.

Các kết quả này **không sai** so với nearest-rank; chúng trả lời câu hỏi theo **quy ước khác**. Trước khi công bố một SLO p95/p99 hoặc so kết quả giữa Java, SQL và dashboard, cần ghi rõ **thuật toán, cách xử lý giá trị trùng, giá trị biên và dữ liệu rỗng**.

### 2.3. Không có phân vị từ một nhóm rỗng

Với `count = 0`, không có phần tử để trả về. Hợp đồng nên chọn:

- Không ghi bản ghi phân vị cho nhóm rỗng.
- Trả `null`/`Optional`/trạng thái `NO_DATA`.
- Kèm `count=0` và không hiển thị số 0 như một độ trễ có thật.

**Không tự coi p95 của nhóm không có dữ liệu là 0 ms.** Điều đó biến thiếu quan sát thành kết quả hiệu năng có vẻ rất tốt.

## 3. Từ từng bản ghi đến phân vị theo nhóm

Một báo cáo vận hành thường muốn phân vị theo `service`, `region`, `endpoint`, `status` hoặc `time window`.

~~~mermaid
flowchart LR
    A["Nguồn sự kiện"] --> B["Decode / normalize"]
    B --> C{"Hợp lệ và thuộc phạm vi?"}
    C -->|Không| X["Quarantine / out-of-scope"]
    C -->|Có| D["Dedup theo requestId"]
    D --> E["Group theo service + window"]
    E --> F["Exact sort hoặc sketch / histogram"]
    F --> G["p50/p95/p99 + count + error metadata"]
    G --> H["Sink / dashboard"]
~~~

Ví dụ một sự kiện độ trễ:

~~~text
requestId=R-118
service=CHECKOUT
latencyMs=650
eventTime=2026-11-01T10:04:35Z
receivedAt=2026-11-01T10:04:37Z
~~~

### 3.1. Hợp đồng dữ liệu cần nêu

| Vấn đề | Câu hỏi thiết kế |
| --- | --- |
| **Đơn vị đo** | Mili giây, micro giây hay nano giây? Có thể đổi đơn vị ở đâu? |
| **Tập quan sát** | Tính tất cả request, chỉ request thành công hay cả lỗi/timeouts? |
| **Khóa loại trùng** | Cùng `requestId` được gửi lại có tính thêm một lần không? |
| **Thời gian** | Group theo event time hay processing time? Kỳ nào? |
| **Nhóm** | Group theo endpoint, service, kênh hay status? |
| **Số mẫu tối thiểu** | Nhóm có 1–5 quan sát có được công bố p99 không? |
| **Giá trị bất thường** | `latencyMs < 0`, không hữu hạn, cực lớn hoặc thiếu trường xử lý ra sao? |
| **Công thức phân vị** | Nearest-rank, nội suy, hay cách khác? |
| **Độ chính xác** | Sai số hạng, sai số giá trị hay độ tin cậy nào? |

Trong môi trường thực, nên báo **`count` cùng mỗi phân vị**. So p99 từ nhóm có 20 quan sát với p99 của nhóm có 2.000.000 quan sát mà không xét số mẫu rất dễ dẫn tới kết luận sai.

### 3.2. Không lấy trung bình của các p95

Giả sử nhánh A có p95 = 100 ms và nhánh B có p95 = 900 ms. Không thể tính p95 toàn hệ thống bằng `(100+900)/2`, bởi:

- Hai nhánh có thể có **số quan sát khác nhau**.
- Phân vị không có tính cộng tuyến như `sum` và `count`.
- Hình dạng phân bố (đặc biệt phần đuôi) không được khôi phục từ một giá trị p95 đơn lẻ.

Muốn tính phân vị chung, phải **hợp nhất dữ liệu gốc hoặc trạng thái tổng hợp có thể merge đúng nghĩa**, ví dụ histogram cùng biên bucket hoặc sketch có phép merge được hỗ trợ. Với trung bình, gộp cặp `(sum,count)` rồi chia; với phân vị, gộp `p95_A` và `p95_B` bằng trung bình là **không đúng**.

## 4. Những lựa chọn tính phân vị

| Cách | Trạng thái/bộ nhớ | Độ chính xác | Khả năng hợp nhất | Phù hợp khi |
| --- | --- | --- | --- | --- |
| **Sort toàn bộ** | \(O(n)\) để giữ giá trị; sort thường \(O(n\log n)\) | Chính xác theo định nghĩa đã chọn | Ghép dữ liệu hoặc external merge | Batch nhỏ/vừa, báo cáo cần giá trị chính xác |
| **Selection cho một hạng** | Có thể làm việc trên tập hữu hạn, độ phức tạp tùy thuật toán | Chính xác theo định nghĩa hạng | Không có bản tóm tắt nhỏ để merge trực tiếp | Chỉ cần ít phân vị trong batch |
| **Histogram bucket cố định** | \(O(B)\) số đếm với \(B\) bucket | Có thể bảo đảm **khoảng giá trị** theo độ rộng bucket | Cộng số đếm từng bucket khi cùng cấu hình | Dữ liệu có miền/đơn vị đã biết |
| **GK summary** | Trạng thái gọn hơn tập nguồn, phụ thuộc \(\varepsilon\) và \(n\) | Có bảo đảm sai số **hạng** theo thuật toán | Phép merge cần thiết kế/implementation phù hợp | Streaming cần rank bound có cơ sở |
| **KLL sketch** | Trạng thái gọn, điều chỉnh theo cấu hình | Sai số **hạng theo xác suất** | Nhiều thư viện hỗ trợ merge với điều kiện tương thích | Streaming và phân tán quy mô lớn |
| **t-digest** | Trạng thái các centroid, phụ thuộc cấu hình | Thường cho độ chính xác tốt ở đuôi, nhưng bảo đảm phụ thuộc thư viện/thuật toán | Có hỗ trợ merge trong các implementation | p95/p99 với nhu cầu thực nghiệm hiệu năng |
| **DDSketch/log histogram** | Phụ thuộc miền và độ chính xác tương đối | Thiết kế cho sai số **giá trị tương đối**, theo cấu hình và miền hỗ trợ | Merge khi cùng mapping/config | Thước đo dương có nhiều bậc độ lớn |
| **Lấy mẫu dữ liệu** | \(O(k)\) khi giữ mẫu cỡ \(k\) | Có **sai số thống kê**, phụ thuộc cách lấy mẫu | Phải hợp nhất mẫu có phương pháp | Khảo sát/ước lượng khi không giữ toàn bộ |

Đây là **bảng định hướng**. Mức sai số, chi phí nhớ, đặc tính merge và bảo đảm chính thức của sketch phải được kiểm tra ở **phiên bản thư viện cụ thể**. Tên một thuật toán không tự xác nhận rằng mọi cách cài đặt đều có cùng sai số.

### 4.1. Vì sao không có một thuật toán luôn tốt nhất?

- Khi số bản ghi nhỏ và cần đúng tuyệt đối, sort có thể đơn giản, dễ giải thích và dễ kiểm chứng nhất.
- Khi dữ liệu có miền giá trị **được giới hạn đáng tin cậy** và chấp nhận sai số tuyệt đối, histogram có biên cố định cho phép công bố một **khoảng sai số rõ ràng**.
- Khi miền rất rộng, không biết trước hoặc cần rất nhiều nhóm/window, việc giữ histogram tuyến tính với miền có thể không phù hợp; cần bucket log hoặc quantile sketch.
- Khi người dùng quan tâm đến p99, một sketch có sai số hạng tốt chưa chắc có **sai số giá trị nhỏ** nếu phân bố có một bước nhảy lớn ở đuôi.
- Khi cần số lượng phần tử khác nhau, bài toán là **distinct count**, có thể dùng HyperLogLog hoặc cấu trúc khác; không nên gọi đó là phép tính phân vị.

## 5. Sai số phải được công bố theo **đúng đại lượng**

Câu “p95 chỉ sai 1%” **chưa đủ nghĩa**. Một phần trăm của cái gì?

### 5.1. Sai số thứ hạng (rank error)

Nếu yêu cầu p95, hạng lý tưởng nằm quanh \(0{,}95n\). Một sketch có thể cam kết (theo định nghĩa và điều kiện của thuật toán) rằng:

\[
\left|\operatorname{rank}(\widehat{Q}_{0.95})
       - \lceil 0{,}95n\rceil\right|
\le \varepsilon n
\]

Ví dụ \(n=100000\), \(\varepsilon=0{,}01\): dung sai hạng xấp xỉ **1.000 vị trí**. Kết quả có thể tương ứng một hạng quanh 94%–96%, tùy cách xác định rank và xử lý giá trị trùng.

**Điểm then chốt:** Sai số hạng 1% **không có nghĩa** p95 200 ms được bảo đảm chỉ lệch 2 ms. Nếu các hạng liền kề vùng đuôi nhảy từ 200 lên 2.000 ms, sai số hạng nhỏ vẫn có thể gây **sai số giá trị rất lớn**.

### 5.2. Sai số giá trị tuyệt đối

Với giá trị đích \(Q\) và ước lượng \(\widehat{Q}\):

\[
E_{\mathrm{abs}}=|\widehat{Q}-Q|
\]

Ví dụ phân vị chính xác nearest-rank 650 ms và ước lượng 649,5 ms thì sai số tuyệt đối **0,5 ms**.

Khi nghiệp vụ nói “p95 phải chính xác trong khoảng ±50 ms”, đây là **ràng buộc sai số giá trị**, không phải sai số hạng.

### 5.3. Sai số giá trị tương đối

Với \(Q\ne0\):

\[
E_{\mathrm{rel}}=\frac{|\widehat{Q}-Q|}{|Q|}
\]

Sai số tương đối chỉ có ý nghĩa nếu **miền giá trị và quy tắc xử lý số 0/âm** đã được định nghĩa. Với latency dương thay đổi từ micro giây tới hàng phút, bucket logarithmic hoặc DDSketch có thể phù hợp hơn bucket tuyến tính, nhưng phải kiểm tra chính xác **cấu hình và bảo đảm của implementation**.

### 5.4. Bảo đảm xác định hay xác suất?

| Dạng công bố | Ví dụ diễn đạt | Phải ghi thêm |
| --- | --- | --- |
| **Xác định theo bucket** | “Giá trị nearest-rank thật của dataset nằm trong bucket công bố” | Miền dữ liệu, biên bucket, cách trả estimate |
| **Hạng xác định** | “Sai số hạng không vượt \(\varepsilon n\)” | Thuật toán, giả định, định nghĩa rank và xử lý ties |
| **Hạng theo xác suất** | “Sai số hạng không vượt \(\varepsilon n\) với xác suất ít nhất \(1-\delta\)” | Mức tin cậy và cấu hình sketch |
| **Giá trị tương đối** | “Sai số giá trị tối đa \(\alpha\) trên miền hỗ trợ” | Miền dương, mapping, xử lý overflow/zero |
| **Sai số lấy mẫu** | “Khoảng tin cậy theo phương pháp lấy mẫu cụ thể” | Cách rút mẫu, giả định độc lập, độ lớn mẫu |

Không được chuyển “**rank error ±1%**” thành “**latency error ±1%**” trong tài liệu cho người sử dụng kết quả.

## 6. Histogram cố định: có thể công bố khoảng giá trị thật

Giả sử tất cả độ trễ hợp lệ là **số nguyên ms từ 0 đến 999**. Ta chia thành **10 bucket**, mỗi bucket rộng 100 ms:

~~~text
[0,99], [100,199], [200,299], ... , [900,999]
~~~

Mỗi lần nhận một số đo hợp lệ, chỉ tăng bộ đếm của bucket tương ứng. Để trả phân vị nearest-rank, tìm bucket đầu tiên có **tổng đếm tích lũy** đạt hạng \(\lceil pn\rceil\).

~~~mermaid
flowchart TD
    A["Latency nguyên trong [0,1000)"] --> B["Bucket = latency / 100"]
    B --> C["Tăng count của bucket"]
    C --> D["Tích lũy count theo bucket tăng dần"]
    D --> E["Tìm bucket chứa hạng ceil(p*n)"]
    E --> F["Trả interval + midpoint + count"]
~~~

### 6.1. Đếm bucket trên 20 quan sát

Với tập CHECKOUT ở phần 2:

| Bucket (ms) | Số quan sát | Tích lũy |
| --- | ---: | ---: |
| 0–99 | 5 | 5 |
| 100–199 | 7 | 12 |
| 200–299 | 3 | 15 |
| 300–399 | 2 | 17 |
| 400–499 | 1 | 18 |
| 500–599 | 0 | 18 |
| 600–699 | 1 | 19 |
| 700–799 | 0 | 19 |
| 800–899 | 0 | 19 |
| 900–999 | 1 | 20 |
| **Tổng** | **20** | **20** |

Kết quả:

| Phân vị | Hạng | Bucket chứa kết quả | Nearest-rank chính xác | Trung điểm bucket |
| --- | ---: | --- | ---: | ---: |
| p50 | 10 | [100,199] | 160 ms | 149,5 ms |
| p90 | 18 | [400,499] | 420 ms | 449,5 ms |
| p95 | 19 | [600,699] | 650 ms | 649,5 ms |
| p99 | 20 | [900,999] | 900 ms | 949,5 ms |

### 6.2. Chứng minh bảo đảm của histogram

Vì bucket có biên tăng dần và tất cả quan sát đều được đếm đúng một lần, phần tử ở hạng nearest-rank **chắc chắn nằm trong bucket tìm thấy**.

Với quan sát là **số nguyên**, bucket từ \(a\) tới \(a+99\) (bao gồm cả hai đầu) và ước lượng là trung điểm:

\[
\widehat{Q}=\frac{a+(a+99)}{2}=a+49{,}5
\]

Vì \(Q \in [a,a+99]\), nên:

\[
|\widehat{Q}-Q| \le 49{,}5\text{ ms}
\]

Đây là một **bảo đảm xác định về giá trị** cho **nearest-rank của chính dataset được đếm**, không cần giả định phân bố hay kích thước mẫu tối thiểu. Nó **không bảo đảm** phân vị thực của một quần thể nguồn chưa được quan sát, không bảo đảm phân vị nội suy tuyến tính đúng trong cùng bucket và không khắc phục dữ liệu bị thiếu, trùng hoặc sai đơn vị.

**Ranh giới quan trọng:** Nếu một quan sát âm hoặc \(\ge1000\) ms bị âm thầm ép vào bucket cuối, bảo đảm trên không còn đúng đối với dữ liệu gốc. Phải **từ chối/cách ly**, mở rộng miền và tăng version, hoặc quy định riêng bucket overflow (khi ấy không còn chặn sai số tuyệt đối nếu không biết cận trên).

### 6.3. Chi phí trạng thái và khả năng hợp nhất

Histogram 10 bucket giữ **10 bộ đếm**, không cần giữ tất cả 20 hoặc 20 triệu số đo:

- Chi phí cập nhật một quan sát: \(O(1)\) sau khi tính chỉ số bucket.
- Bộ nhớ bộ đếm: \(O(B)\), với \(B\) là số bucket; còn metadata, keys, window và backend chưa tính.
- Tìm một phân vị bằng quét đếm tích lũy: \(O(B)\).
- Hợp nhất hai histogram có **cùng biên bucket và hợp đồng**: cộng các bộ đếm tương ứng, \(O(B)\).

**Không thể merge hai histogram có biên khác nhau bằng cách cộng trực tiếp bucket số 0 của histogram này với bucket số 0 của histogram kia.** Nếu thay đổi độ rộng hoặc gốc bucket phải chuyển đổi có kiểm soát, tái tính từ dữ liệu gốc hoặc coi là phiên bản thống kê khác.

## 7. Java 17: phân vị chính xác và histogram có sai số được công bố

Ví dụ dùng hai nhóm dịch vụ:

- `CHECKOUT`: 20 quan sát ở phần 2.
- `SEARCH`: 5 quan sát: `20, 35, 40, 75, 100` ms.

Mã dùng **Collections** để sort, **Stream API** để grouping, và hai histogram đại diện hai partition để minh họa **merge đúng**. Một số kiểm tra cuối chương trình xác nhận rằng phân vị chính xác nearest-rank nằm trong interval xấp xỉ.

### 7.1. Chương trình hoàn chỉnh

Lưu mã thành **QuantileErrorDemo.java**, chạy với **Java 17 trở lên**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class QuantileErrorDemo {
    record Measurement(String service, long latencyMs) {}

    record BucketEstimate(
        long lowerInclusive,
        long upperInclusive,
        double midpointMs
    ) {}

    // p trong [0,1]; p=0 quy uoc tra phan tu nho nhat.
    // BigDecimal giup tranh loi lam tron cua p*n khi n rat lon.
    static long targetRank(long n, double p) {
        if (n <= 0) {
            throw new IllegalArgumentException("NO_DATA");
        }
        if (!Double.isFinite(p) || p < 0.0 || p > 1.0) {
            throw new IllegalArgumentException("INVALID_QUANTILE");
        }
        if (p == 0.0) return 1L;
        return BigDecimal.valueOf(p)
            .multiply(BigDecimal.valueOf(n))
            .setScale(0, RoundingMode.CEILING)
            .longValueExact();
    }

    // Phan vi chinh xac theo nearest-rank cua cung tap gia tri.
    static long exactNearestRank(List<Long> values, double p) {
        List<Long> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int index = Math.toIntExact(targetRank(sorted.size(), p) - 1);
        return sorted.get(index);
    }

    // Binh do duoc ho tro: so nguyen ms tu 0 den 999.
    static final class Histogram {
        static final long MIN = 0;
        static final long MAX_EXCLUSIVE = 1_000;
        static final long WIDTH = 100;
        private final long[] counts = new long[10];
        private long total;

        void add(long latencyMs) {
            if (latencyMs < MIN || latencyMs >= MAX_EXCLUSIVE) {
                throw new IllegalArgumentException(
                    "LATENCY_OUT_OF_SUPPORTED_RANGE");
            }
            int bucket = (int) ((latencyMs - MIN) / WIDTH);
            counts[bucket] = Math.addExact(counts[bucket], 1L);
            total = Math.addExact(total, 1L);
        }

        // Merge voi histogram cung version / cung bien bucket.
        void mergeFrom(Histogram other) {
            Objects.requireNonNull(other);
            if (other == this) {
                throw new IllegalArgumentException("SELF_MERGE");
            }
            for (int i = 0; i < counts.length; i++) {
                counts[i] = Math.addExact(counts[i], other.counts[i]);
            }
            total = Math.addExact(total, other.total);
        }

        long count() { return total; }

        BucketEstimate quantile(double p) {
            long rank = targetRank(total, p);
            long cumulative = 0L;
            for (int i = 0; i < counts.length; i++) {
                cumulative = Math.addExact(cumulative, counts[i]);
                if (cumulative >= rank) {
                    long low = MIN + i * WIDTH;
                    long high = low + WIDTH - 1L;
                    return new BucketEstimate(
                        low, high, (low + high) / 2.0
                    );
                }
            }
            throw new IllegalStateException("HISTOGRAM_INCONSISTENT");
        }
    }

    public static void main(String[] args) {
        List<Long> checkout = List.of(
            45L, 60L, 70L, 85L, 95L,
            100L, 110L, 125L, 140L, 160L,
            175L, 190L, 210L, 230L, 260L,
            300L, 350L, 420L, 650L, 900L
        );
        List<Long> search = List.of(
            20L, 35L, 40L, 75L, 100L
        );

        // Group theo service; stage kiem tra nguon va dedup da hoan tat.
        List<Measurement> input = Stream.concat(
            checkout.stream().map(v ->
                new Measurement("CHECKOUT", v)),
            search.stream().map(v ->
                new Measurement("SEARCH", v))
        ).toList();

        Map<String, List<Long>> byService = input.stream()
            .collect(Collectors.groupingBy(
                Measurement::service,
                TreeMap::new,
                Collectors.mapping(
                    Measurement::latencyMs,
                    Collectors.toList()
                )
            ));

        double[] quantiles = {0.50, 0.95, 0.99};

        for (var entry : byService.entrySet()) {
            String service = entry.getKey();
            List<Long> values = entry.getValue();

            // Mo phong 2 partition cung schema va bucket.
            Histogram partitionA = new Histogram();
            Histogram partitionB = new Histogram();
            for (int i = 0; i < values.size(); i++) {
                if (i % 2 == 0) partitionA.add(values.get(i));
                else partitionB.add(values.get(i));
            }
            partitionA.mergeFrom(partitionB);

            if (partitionA.count() != values.size()) {
                throw new IllegalStateException("COUNT_MISMATCH");
            }
            System.out.printf(
                Locale.ROOT, "%s count=%d%n",
                service, partitionA.count());

            for (double p : quantiles) {
                long exact = exactNearestRank(values, p);
                BucketEstimate estimate = partitionA.quantile(p);
                if (exact < estimate.lowerInclusive()
                    || exact > estimate.upperInclusive()
                    || Math.abs(estimate.midpointMs() - exact) > 49.5) {
                    throw new IllegalStateException("ERROR_BOUND_FAILED");
                }
                System.out.printf(Locale.ROOT,
                    "p%.0f exact=%dms bucket=[%d,%d]ms"
                    + " midpoint=%.1fms maxError=49.5ms%n",
                    p * 100.0,
                    exact,
                    estimate.lowerInclusive(),
                    estimate.upperInclusive(),
                    estimate.midpointMs());
            }
        }
    }
}
~~~

Chạy:

~~~bash
javac QuantileErrorDemo.java
java QuantileErrorDemo
~~~

Đầu ra kỳ vọng (theo định nghĩa nearest-rank, sắp nhóm theo tên):

~~~text
CHECKOUT count=20
p50 exact=160ms bucket=[100,199]ms midpoint=149.5ms maxError=49.5ms
p95 exact=650ms bucket=[600,699]ms midpoint=649.5ms maxError=49.5ms
p99 exact=900ms bucket=[900,999]ms midpoint=949.5ms maxError=49.5ms
SEARCH count=5
p50 exact=40ms bucket=[0,99]ms midpoint=49.5ms maxError=49.5ms
p95 exact=100ms bucket=[100,199]ms midpoint=149.5ms maxError=49.5ms
p99 exact=100ms bucket=[100,199]ms midpoint=149.5ms maxError=49.5ms
~~~

### 7.2. Đọc hiểu từng công đoạn

| Thành phần | Vai trò | Bảo đảm/phạm vi |
| --- | --- | --- |
| `targetRank` | Chuyển \(p\) thành hạng nearest-rank | Từ chối nhóm rỗng và \(p\) không hợp lệ |
| `exactNearestRank` | Sort để lấy phân vị chính xác | Theo quy ước nearest-rank của dataset đã nhận |
| `Histogram.add` | Kiểm tra miền và tăng bucket | Không âm thầm bỏ số ngoài [0,1000) |
| `Histogram.quantile` | Tìm bucket chứa hạng mục tiêu | Trả interval và trung điểm bucket |
| `mergeFrom` | Cộng hai bộ đếm bucket tương ứng | Đúng khi cùng schema/bucket và hai phần dữ liệu không trùng |
| `groupingBy` | Chia quan sát theo service | Mỗi service có histogram và count riêng |
| Kiểm tra `ERROR_BOUND_FAILED` | So kết quả exact với interval/bound | Minh họa kiểm chứng bảo đảm ±49,5 ms |

**Lưu ý:** `Math.addExact` phát hiện tràn số đếm; mã ví dụ không cố gắng tiếp tục với tổng bị sai. Trong production, cần cơ chế kiểm soát lỗi và công bố trạng thái thất bại thay vì xuất biểu đồ thiếu dữ liệu.

### 7.3. Điều gì ví dụ **không** bảo đảm?

- Không đo được độ chính xác của p95 đối với **mọi request thực của tương lai**: chỉ so trong tập đã nhận.
- Không bảo đảm p95 theo **linear interpolation** nằm trong một bucket; bằng chứng bucket áp dụng cho **nearest-rank**.
- Không thể suy “đúng ±49,5 ms” nếu nguồn có độ trễ âm, từ 1.000 ms trở lên hoặc dữ liệu bị đưa sai đơn vị.
- Không giải quyết lỗi duplicate, late event hoặc missing records: ví dụ giả định những việc đó đã có hợp đồng và công đoạn riêng.
- Không thể merge hai histogram khi một bên dùng bucket 100 ms, một bên bucket 50 ms mà không tái ánh xạ và đánh giá lại sai số.
- Không thay thế kiểm thử hiệu năng thực tế khi có hàng triệu nhóm, nhiều cửa sổ hoặc checkpoint lớn.

## 8. Lấy mẫu để ước lượng phân vị: cần công bố thêm tính bất định

Một lựa chọn khác là giữ **mẫu ngẫu nhiên** cỡ \(k\) từ tập lớn rồi tính phân vị của mẫu. Khi đó lỗi không chỉ phụ thuộc cách tính phân vị, mà còn phụ thuộc **mẫu có đại diện và được lấy đúng quy tắc hay không**.

### 8.1. Ví dụ về khoảng tin cậy theo sai số hạng

Với \(n\) quan sát **độc lập, cùng phân phối (i.i.d.)** được lấy từ một phân phối ổn định, bất đẳng thức **Dvoretzky–Kiefer–Wolfowitz (DKW)** cho hàm phân phối thực \(F\) và hàm phân phối kinh nghiệm \(F_n\):

\[
P\left(\sup_x |F_n(x)-F(x)| > \varepsilon\right)
\le 2e^{-2n\varepsilon^2}
\]

Với mức tin cậy ít nhất \(1-\alpha\), có thể chọn:

\[
\varepsilon=\sqrt{\frac{\ln(2/\alpha)}{2n}}
\]

Giả sử \(n=1000\), \(\alpha=0{,}05\):

\[
\varepsilon\approx
\sqrt{\frac{\ln 40}{2000}}\approx 0{,}043
\]

Điều đó cho một sai số **theo giá trị CDF/xác suất tích lũy** khoảng **4,3 điểm phần trăm** ở mức 95% tin cậy dưới các giả định đã nêu. Nó có thể được dùng để lập khoảng cho phân vị tổng thể theo **hạng/xác suất**, nhưng **không tự cho ra khoảng ±x mili giây** nếu không biết hình dạng phân phối.

**Không áp dụng công thức này một cách máy móc** cho log bị lấy theo thứ tự có hệ thống, dữ liệu phụ thuộc mạnh, mẫu ưu tiên request chậm, hoặc reservoir lấy mẫu không hoàn lại từ một quần thể hữu hạn mà không xét thiết kế lấy mẫu. Những trường hợp đó cần công cụ giới hạn sai số phù hợp với cơ chế rút mẫu và cấu trúc dữ liệu.

### 8.2. Sai lệch hệ thống không biến mất khi tăng số lượng mẫu

Ví dụ chỉ thu thập latency của request **thành công**, bỏ toàn bộ timeout. Khi đó p99 của “thành công” có thể rất thấp trong khi người dùng đang gặp nhiều yêu cầu thất bại. Tăng mẫu từ 1.000 lên 1.000.000 vẫn không sửa được **thiên lệch từ khung quan sát**.

Vì vậy cần phân biệt:

1. **Sai số xấp xỉ thuật toán** so với phân vị của tập đã nhận.
2. **Sai số lấy mẫu** khi chỉ quan sát một phần tập mục tiêu.
3. **Thiên lệch dữ liệu nguồn** do thiếu bản ghi, bỏ timeout, lỗi đồng hồ hoặc trùng.
4. **Thay đổi phân bố theo thời gian** khiến mẫu lịch sử không còn đại diện.

Một báo cáo trung thực nên nêu phần nào được giới hạn bằng toán học, phần nào chỉ được đánh giá bằng đo kiểm và phần nào còn là rủi ro.

## 9. Kiến trúc batch, streaming và xử lý phân tán

### 9.1. Batch: chính xác khi đủ tài nguyên

Với batch hữu hạn:

1. Xác định snapshot dữ liệu, schema, cửa sổ thời gian và tập quan sát.
2. Chuẩn hóa đơn vị, kiểm tra giá trị và dedup theo đúng khóa.
3. Group theo service/endpoint hoặc khóa nghiệp vụ.
4. Dùng sort/select nếu cần phân vị chính xác và dữ liệu cho phép.
5. Nếu thiếu RAM, cân nhắc **external sort**, histogram hoặc sketch có error contract phù hợp.
6. Công bố count, phương pháp và phiên bản, cùng lý do các bản ghi bị loại.

Ví dụ dữ liệu có 10 triệu quan sát cho mỗi nhóm, giữ mọi `long` cần ít nhất hàng chục MB dữ liệu thô **chưa kể** overhead của `List<Long>`, sort, metadata, group keys và JVM. Nếu có hàng nghìn nhóm, tổng trạng thái có thể vượt ngân sách bộ nhớ. Histogram cố định 10 bucket chỉ cần 10 bộ đếm mỗi nhóm, nhưng bị giới hạn miền và độ phân giải.

### 9.2. Streaming: window, watermark và trạng thái

Trong streaming, dữ liệu có thể đến liên tục nên không thể đợi “toàn bộ luồng đã kết thúc” để tính phân vị rồi công bố. Một thiết kế thường sử dụng:

~~~mermaid
flowchart LR
    A["Sự kiện độ trễ"] --> B["Validate + dedup"]
    B --> C["Gán event-time window"]
    C --> D["Group theo service + window"]
    D --> E["Cập nhật histogram / sketch state"]
    E --> F["Phát bản tạm / bản cuối theo watermark"]
    F --> G["Sink có windowId + version"]
    B -->|Sai hợp đồng| Q["Quarantine + count"]
~~~

Những câu hỏi phải trả lời:

| Vấn đề | Hợp đồng cần ghi |
| --- | --- |
| **Event time** | Lấy từ timestamp đáng tin nào? Múi giờ và độ lệch đồng hồ? |
| **Window** | Tumbling 5 phút, sliding 1 phút hay session? Biên `[start,end)`? |
| **Watermark** | Quy tắc ước tính mức hoàn tất event time; xử lý partition im lặng? |
| **Allowed lateness** | Sự kiện muộn được chấp nhận thêm bao lâu? |
| **Revision** | Cập nhật/upsert phân vị cũ hay chỉ công bố bản cuối? |
| **Dedup** | Nếu cùng request phát lại, có đếm hai lần vào histogram không? |
| **State retention** | Giữ sketch/histogram bao lâu, khi nào xóa? |
| **Backpressure** | Khi sink hoặc checkpoint chậm, nguồn/queue được điều tiết thế nào? |
| **Recovery** | State, offset, window và sink cùng khôi phục nhất quán ra sao? |

**Watermark không bảo đảm tuyệt đối mọi sự kiện cũ đã đến.** Một request xảy ra trong cửa sổ 10:00–10:05 nhưng đến lúc 10:08 vẫn thuộc cửa sổ đó nếu hợp đồng dùng event time; phải có chính sách cho kết quả đã công bố và trạng thái bị đóng.

### 9.3. Xử lý phân tán: hợp nhất trạng thái, không hợp nhất p95

Giả sử hai worker xử lý hai tập request **không chồng lấn** của cùng service/window:

~~~text
Worker A: histogram [count bucket0, bucket1, ..., bucket9]
Worker B: histogram [count bucket0, bucket1, ..., bucket9]
Fan-in:    histogram tổng = A.counts + B.counts
          p95 = truy vấn histogram tổng
~~~

Không thực hiện:

~~~text
p95_total = (p95_workerA + p95_workerB) / 2    // SAI
~~~

Để merge an toàn cần:

- Cùng **đơn vị, bucket boundaries, schema, rule version, window definition**.
- Trạng thái từng partition đại diện các quan sát **không bị đếm trùng**.
- Cộng các số đếm không overflow và không cộng lặp khi retry.
- Nếu sketch có khả năng merge, dùng **phép merge được thư viện định nghĩa**; không suy ra từ việc hai sketch cùng tên.
- Khi có worker chậm, quyết định có xuất **INCOMPLETE/PROVISIONAL** hay chờ hoàn tất.

### 9.4. Quan hệ với độ trễ, thông lượng và tài nguyên

| Phương án | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Sort chính xác | Kết quả kiểm chứng trực tiếp | RAM, I/O, thời gian sort và chi phí shuffle |
| Histogram | O(1) cập nhật, merge đơn giản | Giới hạn miền; bucket thô gây sai số giá trị |
| Sketch hạng | Bộ nhớ gọn, xử lý tập lớn | Cấu hình sai số, kiểm thử merge và recovery |
| Lấy mẫu | Giảm số quan sát cần lưu | Sai số thống kê, thiên lệch chọn mẫu |
| Bucket nhỏ hơn | Giảm khoảng sai số giá trị | Tăng số bucket và state theo số nhóm/window |
| Thêm partition | Tăng thông lượng khi nhóm phân bổ đều | Shuffle, checkpoint, state migration và fan-in |

Với các hệ thống cần **p95 sớm** và **p95 cuối chính xác hơn**, có thể công bố bản tạm từ histogram/sketch rồi tính lại từ dữ liệu gốc khi batch hoàn tất. Khi đó hai bản cần gắn **version và accuracy metadata** khác nhau, tránh dashboard âm thầm thay đổi định nghĩa thống kê.

## 10. Mẫu hợp đồng công bố phân vị xấp xỉ

Khi dùng một kết quả xấp xỉ để đưa ra quyết định vận hành, cần một hợp đồng có thể kiểm chứng:

| Trường | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| `metricName` | `checkout_latency_ms` | Đại lượng đo |
| `groupKey` | `service=CHECKOUT` | Phạm vi nhóm |
| `window` | `[10:00,10:05) UTC` | Khoảng thời gian sự kiện |
| `aggregationVersion` | `nearest-rank-hist-v1` | Quy ước phân vị và thuật toán |
| `inputCount` | `20` | Số quan sát đã đóng góp |
| `dedupKey` | `requestId` | Tránh tính request nhiều lần |
| `acceptedDomain` | Số nguyên `[0,1000)` ms | Miền dữ liệu cho bảo đảm |
| `bucketWidth` | `100 ms` | Độ phân giải |
| `quantile` | `0.95` | Phân vị mục tiêu |
| `approximation` | `649.5 ms` | Trung điểm bucket |
| `guaranteedInterval` | `[600,699] ms` | Khoảng chứa nearest-rank thật của tập đã đếm |
| `valueErrorBound` | `<= 49.5 ms` | Sai số tuyệt đối có thể bảo đảm |
| `confidence` | `deterministic-for-observed-data` | Không phải khoảng tin cậy lấy mẫu |
| `status` | `PROVISIONAL` hoặc `FINAL` | Trạng thái cửa sổ |
| `invalidCount` | Đếm riêng | Dữ liệu bị từ chối theo hợp đồng |
| `watermark` | Khi có streaming | Mức tiến độ event time |

Ví dụ một bản kết quả dùng để truyền tới downstream:

~~~json
{
  "metric": "checkout_latency_ms",
  "service": "CHECKOUT",
  "windowStart": "2026-11-01T10:00:00Z",
  "windowEndExclusive": "2026-11-01T10:05:00Z",
  "method": "nearest-rank-fixed-histogram-v1",
  "count": 20,
  "quantile": 0.95,
  "estimateMs": 649.5,
  "intervalMsInclusive": [600, 699],
  "absoluteErrorBoundMs": 49.5,
  "errorScope": "observed-valid-deduplicated-events",
  "windowStatus": "PROVISIONAL"
}
~~~

Đây là **định dạng minh họa**, không phải yêu cầu chuẩn của một framework. Nếu sự kiện đến muộn làm count thay đổi hoặc một partition chưa hoàn tất, phải gắn lại trạng thái/phiên bản và phát cập nhật có chủ đích.

### 10.1. Sai số xấp xỉ khác tiêu chuẩn SLO

Giả sử SLO của dịch vụ yêu cầu **p95 không vượt 700 ms**. Histogram trả interval **[600,699]** cho p95 nearest-rank của **dataset đã nhận**, nên với dữ liệu trong phạm vi cam kết, có thể kết luận p95 mẫu **dưới 700 ms**.

Nếu histogram trả interval **[650,749]**, **không thể kết luận chắc chắn** p95 mẫu đạt hay vi phạm ngưỡng 700 chỉ từ interval đó. Cần một bucket nhỏ hơn, truy vấn exact, hoặc báo trạng thái **UNCERTAIN**. Không nên dùng duy nhất trung điểm để quyết định một ngưỡng có ý nghĩa kiểm toán nếu khoảng sai số vượt qua ngưỡng.

Thêm nữa, đạt SLO trên **dataset đã nhận** không tự chứng minh đã bao phủ mọi request nếu có logging mất dữ liệu hoặc timeout bị loại.

## 11. Kiểm thử và đo lường

### 11.1. Các trường hợp nên kiểm thử

| Tình huống | Kết quả cần bảo đảm |
| --- | --- |
| Nhóm rỗng | `NO_DATA`, không tự gán p95 = 0 |
| Nhóm có một phần tử | Mọi nearest-rank p trong [0,1] đều là giá trị ấy |
| Tất cả số bằng nhau | Nearest-rank bằng số đó; bucket chứa số |
| Giá trị đúng biên 99 và 100 ms | Đi vào hai bucket khác nhau đúng quy tắc |
| Giá trị 0 ms | Thuộc bucket `[0,99]` |
| Giá trị 999 ms | Thuộc bucket `[900,999]` |
| Giá trị -1 hoặc 1000 ms | Báo `LATENCY_OUT_OF_SUPPORTED_RANGE` |
| p=0 hoặc p=1 | Min/max theo quy ước |
| p âm, p>1 hoặc NaN | Báo `INVALID_QUANTILE` |
| Histogram chia 2 partition và merge | Giống histogram build trực tiếp từ toàn tập |
| Partition có dữ liệu trùng | Dedup trước khi merge, không cộng hai lần |
| Hai histogram khác cấu hình | Không merge trực tiếp |
| Một request gửi lại | `count` không đổi sau dedup |
| Late event cùng window | Cập nhật count/version theo hợp đồng lateness |
| Sink timeout sau khi ghi | Retry idempotent, không nhân đôi count |
| Tổng số đếm vượt kiểu nguyên | Báo overflow, không tạo phân vị sai |
| Đổi bucket width | Mọi kết quả mang `aggregationVersion` mới |

### 11.2. Kiểm tra sai số bằng dữ liệu chuẩn

Với dataset nhỏ, có thể lưu cả kết quả sort chính xác để làm **oracle**:

1. Tính nearest-rank từ mảng đã sắp xếp.
2. Tính interval histogram trên đúng **cùng tập**.
3. Xác minh `lower <= exact <= upper`.
4. Xác minh `|midpoint - exact| <= 49.5 ms`.
5. Thử nhiều phân bố: đồng đều, lệch phải, hai đỉnh, nhiều số trùng và một giá trị cực đoan.

**Kiểm chứng một vài bộ dữ liệu không thay thế chứng minh toán học** của histogram, nhưng giúp phát hiện lỗi biên, lỗi bucket, lỗi merge hoặc sai quy tắc nearest-rank.

### 11.3. Chỉ số quan sát trong production

| Chỉ số | Vì sao cần |
| --- | --- |
| `metric_input_count`, `valid_count`, `invalid_count` | Đối soát lượng dữ liệu quan sát |
| `duplicate_count` | Ngăn request replay làm phân vị lệch |
| `per_group_sample_count` | Biết nhóm có đủ dữ liệu để giải thích p99 không |
| `quantile_algorithm_version`, `bucket_width` | Tránh so sánh hai kết quả khác phương pháp |
| `histogram_out_of_range_count` | Phát hiện vi phạm miền hỗ trợ |
| `sketch_size_bytes`, `state_size_bytes` | Theo dõi ngân sách nhớ |
| `window_pending`, `watermark_lag` | Nhận biết cửa sổ chưa hoàn tất |
| `merge_conflict_count`, `reconciliation_mismatch_count` | Phát hiện thiếu/trùng partition |
| `p95_processing_latency`, `backpressure_events` | Đánh giá chi phí thuật toán lên pipeline |
| `late_event_count`, `revision_count` | Hiểu vì sao phân vị đã công bố đổi |

## 12. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “p95 luôn có một định nghĩa duy nhất.” | Nearest-rank và nội suy tuyến tính có thể cho giá trị khác. |
| “p99 trên 20 request là ước lượng phần đuôi rất chính xác.” | Với nearest-rank, đó là max; độ ổn định thống kê thấp. |
| “Sai số rank 1% nghĩa là sai số thời gian 1%.” | Rank và giá trị là hai đại lượng khác nhau. |
| “Histogram có bucket 100 ms sẽ sai đúng 100 ms.” | Nếu dùng midpoint và miền nguyên, bound ở đây là **49,5 ms** đối với nearest-rank cùng dataset. |
| “Một số lớn hơn 999 có thể ép về 999 mà bound vẫn đúng.” | Clipping làm mất dữ liệu gốc và phá điều kiện bảo đảm. |
| “Lấy trung bình p95 của hai node ra p95 tổng.” | Phải merge dữ liệu hoặc trạng thái thống kê phù hợp. |
| “Sketch cùng tên là chắc chắn có cùng error guarantee.” | Cần phiên bản, cấu hình, thuật toán và tài liệu thư viện cụ thể. |
| “p95 sample nằm trong bucket nên p95 thực của mọi request cũng vậy.” | Bound histogram chỉ áp dụng cho dữ liệu đã đếm; sampling/missing events là vấn đề khác. |
| “Không có dữ liệu nghĩa là latency bằng 0.” | Nhóm rỗng phải có trạng thái `NO_DATA`. |
| “Watermark đảm bảo không còn late event.” | Là cơ chế tiến độ thời gian, không phải bằng chứng tuyệt đối. |
| “Java Stream API cung cấp streaming state và checkpoint.” | Stream API xử lý dữ liệu trong Java; quản lý nguồn vô hạn cần kiến trúc riêng. |
| “Giảm state luôn cải thiện cả độ trễ và độ chính xác.” | Thường có đánh đổi giữa bộ nhớ, chi phí merge, độ chính xác và tài nguyên. |

## 13. Tự kiểm tra

### Câu hỏi

1. Với 20 quan sát ở phần 2, p95 theo nearest-rank là bao nhiêu? p95 theo nội suy tuyến tính là bao nhiêu?
2. Với 5 quan sát đã sort `[20,35,40,75,100]`, p50 và p95 nearest-rank là gì?
3. Histogram có bucket nguyên `[200,299]` và trả midpoint. Sai số giá trị tuyệt đối tối đa với nearest-rank trong bucket này là bao nhiêu?
4. Một sketch công bố sai số hạng ±1% trên 100.000 quan sát. Điều đó có bảo đảm sai số thời gian ±1% không?
5. Hai worker tính p95 lần lượt 100 ms và 900 ms, có được lấy trung bình 500 ms làm p95 tổng không?
6. Nếu dữ liệu chứa latency 1.200 ms nhưng histogram chỉ hỗ trợ 0–999, nên làm gì? Vì sao không nên tự ép 1.200 thành 999?
7. Một histogram của 10:00–10:05 đã công bố, sau đó sự kiện với event time 10:04 đến lúc 10:08. Điều khoản nào quyết định việc cập nhật lại?
8. Vì sao có thể công bố sai số tuyệt đối xác định của histogram mà không cần giả định phân bố chuẩn?
9. Lấy mẫu 1.000 request i.i.d. từ nguồn ổn định, DKW ở mức 95% cho sai số CDF khoảng bao nhiêu? Có được dịch thẳng sang ±ms không?
10. Báo cáo p95 của request thành công rất thấp trong khi timeout nhiều. Sai số ở đây thuộc thuật toán phân vị, lấy mẫu hay phạm vi quan sát?
11. Tại sao hai histogram có bucket 100 ms và 50 ms không được cộng bộ đếm trực tiếp theo chỉ số?
12. Một hệ thống chỉ lưu p95 cục bộ của mỗi partition. Thông tin còn thiếu để tính chính xác p95 toàn hệ thống là gì?

### Gợi ý trả lời

1. **650 ms** theo nearest-rank (hạng 19), **662,5 ms** theo nội suy tuyến tính.
2. **p50 = 40 ms**, **p95 = 100 ms** theo nearest-rank.
3. **49,5 ms** với quan sát nguyên, vì trung điểm là 249,5 ms và giá trị thật nằm trong `[200,299]`.
4. **Không.** 1% hạng là khoảng 1.000 vị trí, không phải 1% của giá trị mili giây.
5. **Không.** Phải merge dữ liệu gốc hoặc histogram/sketch tương thích, rồi truy vấn p95 trên trạng thái gộp.
6. **Từ chối/cách ly hoặc mở rộng miền và version cấu hình**. Clipping phá ranh giới giá trị thật và bảo đảm sai số.
7. **Event time, watermark, allowed lateness, trạng thái window và chính sách upsert/revision/final**.
8. Vì bucket tìm được dựa trên **hạng đếm chính xác** của cùng dataset; hạng đó phải nằm trong biên bucket, không cần mô hình xác suất của phân bố.
9. Khoảng **0,043 (4,3 điểm phần trăm)** theo giá trị CDF dưới giả định đã nêu; **không** suy thẳng thành ±ms.
10. Chủ yếu là **thiên lệch/phạm vi quan sát**, không được thuật toán phân vị tự sửa.
11. Vì bucket cùng chỉ số không biểu diễn cùng khoảng giá trị. Cần cấu hình chung hoặc tái ánh xạ/tái tính có kiểm soát.
12. Cần **phân bố/quan sát hoặc trạng thái mergeable** (cùng định nghĩa và cấu hình) cùng count, phạm vi window, dedup và đủ dữ liệu theo hợp đồng.

## Ghi nhớ

- **Phân vị là thống kê theo thứ tự quan sát**, phải nói rõ định nghĩa nearest-rank hay nội suy, count và phạm vi.
- **Approximation có nhiều loại sai số:** hạng, giá trị tuyệt đối, giá trị tương đối, hoặc tin cậy xác suất. Không được đổi tên một loại thành loại khác.
- **Histogram bucket cố định** có thể cho **khoảng chứa giá trị phân vị nearest-rank thật của tập đã đếm**, và sai số giá trị tối đa tính từ độ rộng bucket khi các giả định đúng.
- **Sketch và lấy mẫu** phù hợp dữ liệu lớn nhưng phải có hợp đồng lỗi, cấu hình và kiểm chứng riêng; khả năng merge không mặc nhiên có ở mọi cách cài đặt.
- **Không tính phân vị tổng bằng cách lấy trung bình phân vị từng worker.** Hãy merge dữ liệu hoặc trạng thái thống kê đúng phép toán.
- Trong **batch, streaming và xử lý phân tán**, trạng thái, cửa sổ, watermark, backpressure, retry, checkpoint, dedup và khả năng đối soát quyết định liệu kết quả xấp xỉ có đáng tin cậy không.

Trong **DATA_PROCESSING**, chọn cách tính phân vị không chỉ là tối ưu CPU hoặc RAM cho bước **grouping/aggregation**. Bất kỳ kết quả nào dùng để đánh giá chất lượng xử lý cũng cần trả lời rõ: **“Đang đo dữ liệu nào?”, “Theo định nghĩa phân vị nào?”, “Sai số được bảo đảm trên đại lượng nào?” và “Điều kiện nào có thể làm bảo đảm ấy không còn đúng?”**.

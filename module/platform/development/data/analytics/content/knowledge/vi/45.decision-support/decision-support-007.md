# Giới thiệu tối ưu có ràng buộc cho phân bổ nguồn lực

Một nhóm vận hành có **40 giờ nhân sự** và **24 lượt kiểm định chất lượng** trong tuần. Nhóm cần chọn số gói công việc tiêu chuẩn và số gói ưu tiên để xử lý, nhưng hai loại gói tiêu hao **thời gian và kiểm định khác nhau**. Nếu chỉ chọn việc có lợi ích cao nhất mỗi gói, đội có thể hết lượt kiểm định khi vẫn còn giờ làm; nếu chỉ ưu tiên số lượng hoàn thành, đội có thể bỏ lỡ những yêu cầu quan trọng. Câu hỏi không đơn giản là “làm nhiều nhất”, mà là: **phân bổ nguồn lực hữu hạn thế nào để đạt mục tiêu đã xác định, vẫn tuân thủ năng lực, nhu cầu, chất lượng và cam kết tối thiểu?**

Trong chương **Hỗ trợ quyết định** thuộc module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành một **mô hình tối ưu có ràng buộc**. Công việc phù hợp phạm vi phân tích dữ liệu: làm rõ thước đo, kiểm tra dữ liệu, dùng Python hoặc R để mô hình hóa và giải bài toán, đánh giá độ nhạy/kịch bản, rồi đưa ra khuyến nghị có căn cứ. **Mô hình tối ưu không quyết định thay con người**: nó tìm phương án tốt nhất **trong các giả định và ràng buộc đã khai báo**; nếu quên năng lực kỹ năng, SLA hoặc quyền lợi nhóm khách hàng, đáp án toán học có thể không khả thi hay không công bằng.

Ví dụ xuyên suốt là một **tình huống giả định hoàn toàn** của dịch vụ S trong **tuần 21–27/12/2026**, tại một đơn vị vận hành. Có hai loại gói: `x` gói **tiêu chuẩn**, `y` gói **ưu tiên**; mỗi gói ứng với **10 yêu cầu dịch vụ đủ điều kiện**, nên cả hai biến đo bằng **gói**, không phải từng request. Lợi ích đóng góp ròng biến đổi ước lượng của một gói tiêu chuẩn là **0,4 triệu VND**, một gói ưu tiên **1,0 triệu VND**. Một gói tiêu chuẩn cần **2 giờ công xử lý và 1 lượt kiểm định**; một gói ưu tiên cần **4 giờ công và 3 lượt kiểm định**. Tổng năng lực **40 giờ và 24 lượt kiểm định**, nhu cầu tối đa **14 gói tiêu chuẩn, 7 gói ưu tiên**, cam kết tối thiểu **4 gói tiêu chuẩn, 2 gói ưu tiên**. Bài sẽ chứng minh phương án tối ưu khi cho phép chia nhỏ gói (LP) là **\(x=12,y=4\)**, giá trị **8,8 triệu VND**; vì đúng là các số nguyên nên cũng tối ưu cho trường hợp gói không chia được.

> **Điểm cốt lõi:** luôn tách **biến quyết định**, **hàm mục tiêu**, **ràng buộc**, **dữ liệu đầu vào**, **nghiệm khả thi** và **quy tắc triển khai**. Các con số về giá trị kinh tế trong bài chỉ phục vụ học thuật, **không phải doanh thu, chi phí hoặc công suất đã xác minh của doanh nghiệp thật**. Khi dùng mô hình thực tế, phải kiểm chứng từng hệ số, giới hạn và thời điểm dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tối ưu (optimization)** với dự báo, xếp hạng và mô phỏng.
2. Chuyển một câu hỏi phân bổ nguồn lực thành **quyết định, mục tiêu, điều kiện bắt buộc và giới hạn khả thi**.
3. Xác định đúng **grain/đơn vị** của gói, giờ công, lượt kiểm định và triệu VND.
4. Thiết lập mô hình **quy hoạch tuyến tính (LP)** từ bảng thông số nghiệp vụ.
5. Phân biệt **hàm mục tiêu** với **ràng buộc không được vi phạm**.
6. Kiểm tra nghiệm **khả thi**, slack, binding constraint và demand caps.
7. Giải bài toán hai biến bằng tính toán, hình học và Python/SciPy.
8. Chứng minh nghiệm tối ưu **\(x=12,y=4,Z=8,8\)** bằng một cận trên từ giá trị của nguồn lực.
9. Diễn giải **shadow price** ở mức cục bộ: **0,1 triệu/giờ** và **0,2 triệu/lượt kiểm định**.
10. Hiểu vì sao **shadow price không phải giá mua năng lực áp dụng vô hạn**.
11. Phân biệt LP liên tục với bài toán **nguyên (integer/MILP)** khi gói không chia được.
12. Đánh giá kịch bản thay đổi năng lực, gồm **40/24**, **41/24**, **40/25** và **41/25**.
13. Xử lý một yêu cầu công bằng mới **\(y\ge5\)** và nhận diện trường hợp **không có nghiệm khả thi**.
14. Phân biệt **tối ưu trên kỳ vọng** với phương án chống chịu trong các kịch bản demand/capacity.
15. Xem xét **SLA, năng lực kỹ năng, chất lượng, chi phí bổ sung, ưu tiên nhóm khách hàng** như ràng buộc thật.
16. Nhận diện rủi ro **dùng predicted demand như actual, double counting resource, đơn vị không nhất quán và leakage**.
17. Viết Python/SciPy để giải LP, kiểm tra constraint residual và đánh giá nghiệm nguyên.
18. Viết SQL tạo **bảng hệ số đầu vào và kiểm tra một phương án** theo đúng grain.
19. Thiết kế cách báo cáo **phương án, đánh đổi, độ nhạy, assumptions, owner và trigger thực thi**.
20. Phân tích 20 bài tập với đáp án tính toán và cảnh báo sai lầm ra quyết định.

## 2. Tối ưu có ràng buộc là gì?

**Tối ưu hóa** tìm một bộ quyết định \(z\) tốt nhất theo một **hàm mục tiêu** trong tập các quyết định **thỏa mọi điều kiện bắt buộc**. Dạng khái quát:

\[
\boxed{\max_{z\in\mathcal F} f(z)}
\]

với \(\mathcal F\) là **tập khả thi**, được xác định bởi năng lực, nhu cầu, ngân sách, chính sách và các điều kiện khác.

- **Dự báo** trả lời “có thể xảy ra bao nhiêu yêu cầu?”.
- **Mô phỏng** trả lời “nếu phân bổ như thế này thì chuyện gì xảy ra?”.
- **Tối ưu** trả lời “trong các phân bổ cho phép, nên chọn cái nào theo mục tiêu?”.
- **Đánh giá nhân quả** trả lời “thay đổi quyết định có gây ra kết quả đó không?” khi có thiết kế nhận dạng phù hợp.

Không dùng tối ưu để biến dữ liệu yếu thành bằng chứng chắc chắn. Nếu lợi ích mỗi gói chỉ là giả định, phương án tối ưu là **phương án tốt nhất dưới giả định**, không phải chứng minh chắc chắn làm tăng lợi nhuận thật.

## 3. Chuỗi công việc từ câu hỏi kinh doanh tới quyết định

~~~text
Câu hỏi: tuần này phân bổ gói xử lý thế nào?
                         │
                 Khóa metric, scope, as-of
                         │
             Forecast demand + capacity inputs
                         │
       Biến x,y ── Mục tiêu ── Ràng buộc
                         │
                Kiểm tra dữ liệu / tính khả thi
                         │
                 Giải LP hoặc MILP
                         │
        Slack / shadow prices / sensitivity
                         │
                Scenario + operational review
                         │
              Phê duyệt / thực thi / giám sát
                         │
                Actual outcome + học lại
~~~

Ở mỗi bước, lưu **phiên bản bài toán** (`decision_issue_id`) để đối chiếu phương án được chọn với điều kiện đã biết lúc quyết định. Không sửa forecast cũ bằng actual tuần sau rồi tuyên bố mô hình đã biết trước biến động.

## 4. Phân biệt bốn đối tượng trong mô hình

| Thành phần | Ký hiệu | Câu hỏi |
| --- | --- | --- |
| **Biến quyết định** | \(x,y\) | Có thể chủ động chọn bao nhiêu gói mỗi loại? |
| **Tham số đầu vào** | Giờ/gói, lượt kiểm định/gói, benefit/gói, demand cap | Hệ số nào được ước lượng hoặc xác nhận trước? |
| **Hàm mục tiêu** | \(Z=0{,}4x+1{,}0y\) | Định nghĩa “tốt nhất” trong đơn vị nào? |
| **Ràng buộc** | Ví dụ \(2x+4y\le40\) | Quyết định nào bị cấm vì vượt năng lực/cam kết? |

**Output** của solver là \(x^*,y^*,Z^*\) và trạng thái tối ưu/khả thi; **không** tự là quyết định đã thực thi. Người sở hữu còn phải xác nhận nhân lực, trình tự, kỹ năng, điều kiện tài chính, phê duyệt và khả năng thay đổi kế hoạch.

## 5. Câu hỏi kinh doanh và đơn vị đo phải khóa trước

**Câu hỏi mô hình hóa của fixture:**

> “Trong tuần **21–27/12/2026**, dịch vụ S nên phân bổ số **gói 10 yêu cầu tiêu chuẩn \(x\)** và **gói 10 yêu cầu ưu tiên \(y\)** như thế nào để tối đa hóa tổng **giá trị đóng góp biên ước lượng** trong khi không vượt **40 giờ công**, **24 lượt kiểm định**, không xử lý quá nhu cầu tối đa và vẫn giữ mức phục vụ tối thiểu?”

Đơn vị:

- \(x,y\): **gói**, số nguyên khi triển khai thật.
- \(10x,10y\): **yêu cầu**, nếu mọi yêu cầu trong gói cùng đủ điều kiện và hoàn thành.
- Giờ công: **giờ xử lý hiệu dụng**, không phải số người hay lịch trực đầy đủ.
- Kiểm định: **lượt**, giả định có thể gộp, không chuyển đổi tự động thành giờ.
- \(Z\): **triệu VND giá trị đóng góp ước lượng**, không phải gross revenue.

Vì chỉ có hai loại gói và mỗi gói tương đương 10 yêu cầu, **\(x=12\)** biểu thị **120 yêu cầu tiêu chuẩn**, còn **\(y=4\)** biểu thị **40 yêu cầu ưu tiên**. Không báo “12 khách” nếu đơn vị thật là gói.

## 6. Bảng dữ kiện nghiệp vụ

| Hệ số | Gói tiêu chuẩn \(x\) | Gói ưu tiên \(y\) | Tổng/giới hạn |
| --- | ---: | ---: | ---: |
| **Số yêu cầu/gói** | 10 | 10 | Theo nhu cầu |
| **Giá trị đóng góp** | 0,4 triệu VND/gói | 1,0 triệu VND/gói | Tối đa hóa |
| **Giờ xử lý** | 2 giờ/gói | 4 giờ/gói | **≤40 giờ** |
| **Lượt kiểm định** | 1 lượt/gói | 3 lượt/gói | **≤24 lượt** |
| **Nhu cầu tối đa** | **14 gói** | **7 gói** | Không vượt |
| **Cam kết tối thiểu** | **4 gói** | **2 gói** | Phải đáp ứng |

Giả định để có bài toán **tuyến tính**:

1. **Giá trị biên mỗi gói không đổi** trong phạm vi 4–14 và 2–7 gói.
2. Mỗi gói cùng loại dùng **hệ số nguồn lực cố định**; không có chi phí setup riêng.
3. Hai loại gói chia sẻ đúng hai resource pools, **không thay thế được** lượt kiểm định bằng giờ công.
4. Có đủ người đúng kỹ năng để chuyển nguồn lực vào các gói theo lịch; tổng công suất có thể dùng trong tuần.
5. **Không có phụ thuộc trước–sau** giữa các gói; không yêu cầu ca trực theo giờ/địa bàn.
6. Giá trị đóng góp sau **chi phí biến đổi nội bộ mỗi gói** nhưng **chưa tính chi phí mua thêm capacity**; tránh trừ hai lần khi so what-if.
7. Nhu cầu tối đa \(14,7\) là số gói **đủ điều kiện** đã được xác nhận/ước lượng ở snapshot, không tự là số yêu cầu chắc chắn xảy ra.

Với vận hành thật, các giả định này phải được kiểm tra và nêu rõ nơi mô hình chỉ là **xấp xỉ để hỗ trợ quyết định**.

## 7. Biến quyết định và miền giá trị

Đặt:

\[
x=\text{số gói tiêu chuẩn},\qquad
y=\text{số gói ưu tiên}.
\]

Hai cách mô hình:

- **LP relaxation:** \(x,y\in\mathbb R\). Dùng để hiểu hình học/cận trên, nhưng \(11{,}5\) gói có thể không triển khai được.
- **Integer LP (MILP khi có biến hỗn hợp):** \(x,y\in\mathbb Z\), bởi gói 10 yêu cầu là đơn vị nguyên.

Giới hạn của fixture:

\[
\boxed{4\le x\le14,\qquad 2\le y\le7}.
\]

Giới hạn dưới **không phải forecast**. Nó thể hiện cam kết dịch vụ/ưu tiên tối thiểu đã được chốt trong đề bài. Nếu chính sách muốn \(y\ge5\), đó là **một bài toán mới**, không chỉ đổi thứ tự công việc sau khi solver đã chạy.

## 8. Hàm mục tiêu: tối đa hóa giá trị đóng góp

Với đơn vị triệu VND:

\[
\boxed{\max Z=0{,}4x+1{,}0y}.
\]

Một gói ưu tiên tạo giá trị biên gấp **2,5 lần** gói tiêu chuẩn trong mô hình, nhưng cần **2 lần giờ công** và **3 lần lượt kiểm định**. Do đó không thể kết luận “luôn chọn hết gói ưu tiên” khi QC là resource khan hiếm.

**Định nghĩa mục tiêu quan trọng hơn dấu tối đa hóa.** Nếu tổ chức muốn tối thiểu hóa thời gian chờ hoặc chi phí, sẽ có mục tiêu khác. Nếu dùng doanh thu gộp thay cho contribution, một phương án bán nhiều nhưng đốt chi phí lớn có thể thắng sai.

## 9. Ràng buộc giờ công, kiểm định và nhu cầu

**Nguồn lực 1 — giờ công:**

\[
2x+4y\le40.
\]

**Nguồn lực 2 — lượt kiểm định:**

\[
x+3y\le24.
\]

**Nhu cầu/cam kết:**

\[
4\le x\le14,\qquad 2\le y\le7.
\]

Mô hình đầy đủ:

\[
\begin{aligned}
\max_{x,y}\quad & Z=0{,}4x+y\\
\text{s.t.}\quad
&2x+4y\le40 &&\text{(giờ)}\\
&x+3y\le24 &&\text{(kiểm định)}\\
&4\le x\le14 &&\text{(tiêu chuẩn)}\\
&2\le y\le7 &&\text{(ưu tiên)}.
\end{aligned}
\]

Nếu làm bài toán triển khai thật, bổ sung \(x,y\in\mathbb Z\). Mỗi bất đẳng thức phải đi kèm **đơn vị** và người xác nhận hệ số. Không cộng `2 giờ/gói` với `3 lượt/gói` vào cùng một hàng nguồn lực.

## 10. Kiểm tra tối thiểu có khả thi không?

Kiểm tra cam kết nhỏ nhất \(x=4,y=2\):

\[
H=2(4)+4(2)=\boxed{16\text{ giờ}}\le40,
\]

\[
Q=4+3(2)=\boxed{10\text{ lượt}}\le24.
\]

Nhu cầu tối đa \(14,7\) cũng không bị vượt. Vậy **ít nhất một nghiệm khả thi tồn tại**.

**Đây chỉ là kiểm tra feasibility**, chưa phải tối ưu. Không thể thấy còn 24 giờ dư rồi kết luận phải tăng \(y\), vì tăng \(y\) cũng dùng hết lượt kiểm định rất nhanh.

## 11. Ba phương án thử để thấy sự đánh đổi

| Phương án \(x,y\) | Giờ dùng | QC dùng | Giá trị \(Z\) (triệu VND) | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| **A: (14,2)** | \(28+8=\) **36** | \(14+6=\) **20** | **7,6** | Dư cả hai nguồn lực nhưng \(x\) đã tối đa. |
| **B: (14,3)** | \(28+12=\) **40** | \(14+9=\) **23** | **8,6** | Hết giờ, còn 1 lượt QC. |
| **C: (12,4)** | \(24+16=\) **40** | \(12+12=\) **24** | **8,8** | Dùng hết cả hai, giá trị cao hơn B. |

Phương án D \((10,5)\) dùng **40 giờ** và **25 lượt QC**, nên **không khả thi** trong base \(Q=24\), dù \(Z=0{,}4(10)+5=\boxed{9{,}0}\) triệu trông cao hơn. **Solver không được ưu tiên một phương án vi phạm giới hạn chỉ vì lợi ích tốt hơn**.

## 12. Nghiệm cơ sở: giao điểm của hai ràng buộc nguồn lực

Khi cả hai resource constraints cùng binding:

\[
\begin{cases}
2x+4y=40,\\
x+3y=24.
\end{cases}
\]

Chia phương trình đầu cho 2: \(x+2y=20\). Lấy phương trình kiểm định trừ đi:

\[
(x+3y)-(x+2y)=24-20
\Longrightarrow \boxed{y=4}.
\]

Thay lại:

\[
x=20-2(4)=\boxed{12}.
\]

Giá trị:

\[
\boxed{Z^*=0{,}4(12)+1{,}0(4)=8{,}8\text{ triệu VND}}.
\]

Kiểm tra điều kiện cầu: \(4\le12\le14\), \(2\le4\le7\), nên nghiệm này **khả thi**. Nhưng chỉ giải giao điểm **chưa tự là chứng minh tối ưu**; cần so các đỉnh khác hoặc đưa một cận trên hợp lệ.

## 13. Chứng minh tối ưu bằng cận trên nguồn lực

Chọn **giá trị quy đổi** cho một giờ xử lý là **0,1 triệu** và một lượt QC là **0,2 triệu**. Với mọi \(x,y\ge0\):

\[
\begin{aligned}
Z&=0{,}4x+1{,}0y\\
 &=0{,}1(2x+4y)+0{,}2(x+3y)\\
 &\le 0{,}1(40)+0{,}2(24)\\
 &=\boxed{8{,}8\text{ triệu VND}}.
\end{aligned}
\]

Vậy **mọi nghiệm khả thi có \(Z\le8,8\)**. Nghiệm \((12,4)\) đạt đúng **8,8**, nên **tối ưu toàn cục** cho LP. Vì \((12,4)\) cũng là hai số nguyên, nó đồng thời tối ưu cho bài toán nguyên trong fixture base.

Đây là ví dụ trực quan của **đối ngẫu (duality)** và *optimality certificate*: một **cận trên được xây từ các ràng buộc** cộng với một nghiệm đạt bằng cận trên đủ chứng minh kết quả, không cần thử mọi tổ hợp bằng tay.

## 14. Hình học miền khả thi: vì sao ràng buộc quan trọng?

Trong mặt phẳng \(x,y\), mỗi ràng buộc tạo một **nửa mặt phẳng**. Miền giao của chúng cùng bounds là một **đa giác lồi** (cho LP hai biến). Các đường đồng mức:

\[
0{,}4x+y=C
\]

dịch lên hướng tăng \(C\) đến khi chạm biên miền khả thi. Với LP tuyến tính có miền khả thi hữu hạn và không rỗng, có thể tìm một nghiệm tối ưu ở **đỉnh**; nếu một cạnh song song đường đồng mức, có thể có nhiều nghiệm tối ưu.

Ở fixture, giao điểm hai đường **giờ** và **QC** là \((12,4)\). Việc cả hai binding **không có nghĩa tối ưu “luôn dùng hết tất cả tài nguyên”**; có bài toán tốt nhất vẫn dư giờ vì không còn demand, đã đạt cap của tất cả loại việc hoặc hạn chế chất lượng chặn thêm.

## 15. Slack, binding constraint và resource utilization

**Slack** của một ràng buộc dạng \(a^\top z\le b\) là \(b-a^\top z\).

Tại nghiệm \((12,4)\):

| Ràng buộc | Giới hạn | Đã sử dụng | Slack | Trạng thái |
| --- | ---: | ---: | ---: | --- |
| **Giờ** | 40 | \(2(12)+4(4)=40\) | **0** | Binding |
| **QC** | 24 | \(12+3(4)=24\) | **0** | Binding |
| **Nhu cầu x tối đa** | 14 | 12 | **2 gói** | Không binding |
| **Nhu cầu y tối đa** | 7 | 4 | **3 gói** | Không binding |
| **Cam kết x tối thiểu** | 4 | 12 | **8 gói trên min** | Không binding |
| **Cam kết y tối thiểu** | 2 | 4 | **2 gói trên min** | Không binding |

Utilization hai resource là \(40/40=100\%\), \(24/24=100\%\) **trong mô hình tuần**. Điều này **không chứng minh SLA tốt hay workload phân bổ được từng ngày**: có thể W2 ngày đầu thiếu người trong khi cuối tuần thừa giờ. Cần thêm trục thời gian/skills nếu ra quyết định lập lịch.

## 16. Shadow price: giá trị cục bộ của một đơn vị nguồn lực

Trong bài, cặp hệ số ở chứng minh đối ngẫu là:

\[
\boxed{\lambda_H=0{,}1\text{ triệu VND/giờ}},\qquad
\boxed{\lambda_Q=0{,}2\text{ triệu VND/lượt}}.
\]

Diễn giải **tại nghiệm LP hiện tại và khi cơ sở tối ưu chưa đổi**:

- Tăng khả dụng **1 giờ hiệu dụng**, giữ các điều kiện còn lại, có thể tăng giá trị tối ưu **0,1 triệu VND**.
- Tăng **1 lượt QC**, giữ các điều kiện còn lại, có thể tăng giá trị tối ưu **0,2 triệu VND**.

**Đây là lợi ích biên lý thuyết**, không phải giá thị trường thuê giờ công hay lời hứa mua thêm bao nhiêu cũng sinh lợi. Khi một resource không còn binding hoặc demand cap bắt đầu binding, shadow price có thể về 0 hoặc đổi. Shadow prices trong mô hình **nguyên** cũng không diễn giải tuyến tính đơn vị nhỏ như LP liên tục.

## 17. Kiểm tra +1 giờ, giữ nguyên QC

Nếu tăng giờ từ **40 lên 41**, giữ QC **24** và bounds cũ, giao điểm mới:

\[
\begin{cases}
2x+4y=41,\\
x+3y=24
\end{cases}
\Longrightarrow
\boxed{x=13{,}5,\ y=3{,}5}.
\]

Giá trị:

\[
Z=0{,}4(13{,}5)+3{,}5
=\boxed{8{,}9\text{ triệu VND}},
\]

đúng **tăng 0,1 triệu** theo shadow price. Tuy nhiên nếu **gói không chia được**, đây chỉ là nghiệm LP relaxation: với **41 giờ và 24 QC**, nghiệm nguyên tốt nhất vẫn **\((12,4)\), 8,8 triệu** trong giới hạn fixture. **Thêm một giờ chưa chắc tạo được một gói nguyên bổ sung**.

## 18. Kiểm tra +1 lượt QC, giữ nguyên giờ

Tăng QC từ **24 lên 25**, giữ giờ **40**:

\[
\begin{cases}
2x+4y=40,\\
x+3y=25
\end{cases}
\Longrightarrow
\boxed{x=10,\ y=5}.
\]

Lúc này:

\[
Z=0{,}4(10)+5=\boxed{9{,}0\text{ triệu VND}}.
\]

Mức tăng **0,2 triệu** đúng với \(\lambda_Q\). Phương án \((10,5)\) **nguyên và khả thi**, dùng **40 giờ** và **25 QC**, nên đạt được ngay cả khi gói không được chia nhỏ.

**Lưu ý:** mua thêm một lượt QC có thể tốn tiền, phải so **0,2 triệu giá trị đóng góp biên** với **chi phí thật của lượt QC bổ sung** và điều kiện triển khai. Shadow price không tự là “lợi nhuận tăng 200.000 VND” nếu chi phí mua nguồn lực còn chưa tính.

## 19. Kiểm tra đồng thời +1 giờ và +1 lượt QC

Giả sử thay thành **41 giờ và 25 QC**:

\[
\begin{cases}
2x+4y=41,\\
x+3y=25
\end{cases}
\Longrightarrow \boxed{x=11{,}5,\ y=4{,}5}.
\]

LP relaxation cho:

\[
Z_{\mathrm{LP}}=0{,}4(11{,}5)+4{,}5
=\boxed{9{,}1\text{ triệu VND}}.
\]

Nếu gói phải nguyên, **không được làm tròn lên** \((12,5)\): phương án ấy tiêu **44 giờ** và **27 QC**, vượt cả hai giới hạn. Trên các nghiệm nguyên khả thi của tình huống này, phương án tốt nhất **\((10,5)\)** cho:

\[
\boxed{Z_{\mathrm{integer}}=9{,}0\text{ triệu VND}}.
\]

**Chênh LP–integer 0,1 triệu** là *integrality gap dạng tuyệt đối* ở ví dụ này; không phải một chi phí thực tế đã phát sinh. LP có thể cung cấp **cận trên**, còn solver nguyên đưa ra phương án triển khai được.

## 20. Vì sao không thể làm tròn lời giải LP tùy ý?

| Trường hợp | LP | Làm tròn ngây thơ | Kết luận |
| --- | --- | --- | --- |
| Base **40 giờ, 24 QC** | **(12,4)** | (12,4) | Đã nguyên và tối ưu. |
| +1 giờ **41/24** | **(13,5;3,5)** | (14,4) | **44 giờ**, quá 41; không khả thi. |
| +1 QC **40/25** | **(10,5)** | (10,5) | Nguyên và khả thi. |
| +1 cả hai **41/25** | **(11,5;4,5)** | (12,5) | **44 giờ và 27 QC**, vi phạm. |

Khi thực thi gói/tuyến/người/xe nguyên, dùng **integer programming**, **branch-and-bound/cut** hoặc một quy trình repair rồi **re-optimize và kiểm tra ràng buộc**. Trường hợp hai biến nhỏ này có thể liệt kê để học, nhưng không thể brute-force cả triệu biến.

## 21. Liệt kê nghiệm nguyên khi năng lực là 41/25

Với \(41\) giờ, \(25\) QC, \(4\le x\le14\), \(2\le y\le7\), cho từng \(y\) nguyên, chọn:

\[
x_{\max}(y)=\min\left(
14,\left\lfloor\frac{41-4y}{2}\right\rfloor,
25-3y
\right).
\]

Vì giá trị mỗi gói \(x\) dương, \(x_{\max}\) là tốt nhất khi cố định \(y\), **nếu \(x_{\max}\ge4\)**.

| \(y\) nguyên | \(x_{\max}\) khả thi | \(Z=0,4x+y\) (triệu VND) |
| --- | ---: | ---: |
| **2** | 14 | **7,6** |
| **3** | 14 | **8,6** |
| **4** | 12 | **8,8** |
| **5** | **10** | **9,0** |
| **6** | 7 | **8,8** |
| **7** | 4 | **8,6** |

Tốt nhất **\(x=10,y=5,Z=9,0\)**. Bảng này là **chứng cứ liệt kê đầy đủ các giá trị \(y=2,\ldots,7\)**; với từng \(y\) đã chọn \(x\) tối ưu và kiểm tra \(x\ge4\), nên kết luận bài toán nguyên không chỉ là một “phương án có vẻ tốt”.

## 22. Ràng buộc phục vụ tối thiểu và sự công bằng

Giả sử một thay đổi chính sách yêu cầu **ít nhất 5 gói ưu tiên** thay vì 2:

\[
\boxed{y\ge5}
\]

và **giữ nguyên** 40 giờ, 24 QC, \(x\ge4\) cùng giới hạn khác.

Để tối ưu với \(y=5\): ràng buộc QC cho \(x+15\le24\Rightarrow x\le9\), giờ cho \(2x+20\le40\Rightarrow x\le10\). Chọn \(x=9\):

\[
(x,y)=\boxed{(9,5)},\qquad
Z=0{,}4(9)+5=\boxed{8{,}6\text{ triệu VND}}.
\]

QC dùng **24/24**, giờ dùng **38/40**, còn **2 giờ dư**. So với base 8,8, chi phí cơ hội của policy trong mô hình là **0,2 triệu VND**. Đây là **đánh đổi định lượng**, không chứng minh chính sách phục vụ tối thiểu là “sai”: công bằng, SLA và mức độ khẩn cấp có thể quan trọng hơn vài đơn vị contribution ước lượng.

## 23. Khi nào bài toán không có nghiệm khả thi?

Nếu yêu cầu cùng lúc **\(y\ge7\)** và **\(x\ge4\)** trong khi QC tối đa **24**, số lượt tối thiểu phải là:

\[
Q_{\min}=4+3(7)=\boxed{25}>24.
\]

**Không có nghiệm khả thi**, dù người vận hành muốn đạt cả hai cam kết. Không được lặng lẽ hạ \(x\) xuống 3 hoặc dùng \(y=6\) rồi gắn nhãn “tối ưu có ràng buộc” — vì như vậy đã **thay đổi đề bài**.

Các cách báo cáo:

1. Xác định rõ **ràng buộc mâu thuẫn** và độ thiếu: cần ít nhất **1 lượt QC** bổ sung để chỉ đạt mức tối thiểu \((4,7)\), giả sử giờ vẫn đủ.
2. Đưa ra **options**: tăng QC, điều chỉnh lời hứa tối thiểu, chuyển backlog sang kỳ khác, thay định nghĩa gói có phê duyệt.
3. Phân biệt **hard constraints không được nới** với **soft constraints có thể phạt** trong objective.
4. Đo tác động/chi phí và xin **business owner** phê duyệt thay vì solver tự chọn ai bị bỏ phục vụ.

## 24. Hard constraints, soft constraints và penalty

**Hard constraint** là điều kiện không thể vi phạm: ví dụ không sử dụng vượt người có chứng chỉ, không vượt mức an toàn, không bỏ một SLA đã cam kết mà chưa có quy trình ngoại lệ.

**Soft constraint** cho phép vượt mức nếu chịu một penalty đã được duyệt. Ví dụ biến thiếu phục vụ \(s\ge0\):

\[
y+s\ge5.
\]

Nếu mục tiêu là giá trị đóng góp trừ penalty thiếu gói:

\[
\max\ Z=0{,}4x+y-\rho s.
\]

\(\rho\) có đơn vị **triệu VND/gói thiếu** và phải phản ánh chính sách/rủi ro, không được tùy tiện đặt sao cho lời giải đẹp. **Không** chuyển hard safety requirement thành một penalty nhỏ làm solver “mua quyền vi phạm”. Trong ví dụ chính, cam kết tối thiểu là **hard**, không sử dụng penalty để tính các số 8,8/8,6.

## 25. Nhiều mục tiêu: đóng góp, SLA, công bằng và ổn định

Doanh nghiệp thường muốn đồng thời:

- Tối đa hóa **giá trị đóng góp**.
- Giảm **thời gian chờ/SLA violation**.
- Bảo đảm **mức phục vụ tối thiểu cho mỗi nhóm**.
- Tránh **đổi lịch nhân sự liên tục** và chi phí chuyển đổi.
- Giữ **chất lượng/độ an toàn** và không tạo burnout.

Ba cách quản lý:

1. **Ưu tiên phân cấp (lexicographic):** giữ safety/SLA trước, sau đó tối đa hóa value trong các phương án vẫn đáp ứng safety.
2. **Mục tiêu + guardrails:** tối đa hóa value nhưng ràng buộc SLA, fairness, chi phí/giờ làm thêm.
3. **Tổng có trọng số:** \(\max\ \alpha Z-\beta\cdot\mathrm{DelayPenalty}\), với **đơn vị phải được chuẩn hóa và trọng số được phê duyệt**.

**Không** cộng trực tiếp “8,8 triệu VND + 92% SLA” thành một score nếu không có thang đo và ý nghĩa nghiệp vụ. Khi không thể chọn một phương án tốt nhất cho mọi mục tiêu, nên trình bày **Pareto trade-offs** và để người có trách nhiệm chọn.

## 26. Kịch bản nhu cầu và năng lực: tối ưu không xóa được bất định

Đầu vào trong tuần có thể thay đổi vì nhân viên nghỉ, hệ thống kiểm định gián đoạn hoặc nhóm ưu tiên phát sinh ít yêu cầu hơn dự báo. Một cách hỗ trợ quyết định là giải **cùng mô hình** trên nhiều tập giả định, giữ **biến, đơn vị và metric giá trị thống nhất**.

Trong bảng sau, **mỗi hàng là một trường hợp độc lập**, không cộng các mức thiếu hụt trừ khi hàng nói rõ “đồng thời”. Nghiệm tối ưu được kiểm tra trên **gói nguyên**.

| Kịch bản giả định | Giờ \(H\) | QC \(Q\) | Nhu cầu tối đa \(y\) | Phương án nguyên tốt nhất \((x,y)\) | \(Z\) (triệu VND) |
| --- | ---: | ---: | ---: | --- | ---: |
| **Base** | **40** | **24** | **7** | **(12,4)** | **8,8** |
| **QC thiếu 3 lượt** | **40** | **21** | **7** | **(12,3)** | **7,8** |
| **Nhân lực thiếu 4 giờ** | **36** | **24** | **7** | **(6,6)** | **8,4** |
| **Nhu cầu ưu tiên tối đa 3** | **40** | **24** | **3** | **(14,3)** | **8,6** |
| **Đồng thời cả ba rủi ro** | **36** | **21** | **3** | **(12,3)** | **7,8** |

Ví dụ QC thiếu 3 lượt, lựa chọn \((12,3)\) dùng **36 giờ**, **21 QC**, giá trị \(0{,}4(12)+3=\boxed{7{,}8}\). Không chỉ lấy giá trị base 8,8 trừ \(3\times\lambda_Q=0,6\) để dự báo kết quả, vì **shadow price chỉ có giá trị cục bộ** và nhóm giới hạn khác có thể trở nên binding.

Các con số trong bảng là **case study có giả định**, không phải forecast interval, xác suất hoặc capacity đã được kiểm chứng.

## 27. Một phương án chung phải chịu được mọi kịch bản?

Nếu tổ chức phải **khóa lịch trước khi biết** kịch bản nào xảy ra và không thể chỉnh trong tuần, có thể chọn một phương án **robust** khả thi với mọi trường hợp đã định:

\[
\begin{aligned}
&2x+4y\le\min(H_s)=36,\\
&x+3y\le\min(Q_s)=21,\\
&y\le\min(d^{\max}_{y,s})=3,\\
&4\le x\le14,\quad 2\le y.
\end{aligned}
\]

Trong fixture, nghiệm tốt nhất là:

\[
\boxed{(x,y)=(12,3),\qquad Z=7{,}8\text{ triệu VND}.}
\]

Phương án này dùng **36 giờ, 21 QC, 3 gói ưu tiên** và không vi phạm bất kỳ hàng scenario nào. Nhưng ở base, chọn robust \((12,3)\) sẽ thấp hơn optimum có thể điều chỉnh theo base \((12,4)\) **1,0 triệu VND**. Cái giá này phản ánh **tính thận trọng trước bất định trong mô hình**, không chứng minh về mặt tài chính rằng mua bảo hiểm là cần thiết.

| Kịch bản | Optimum nếu biết trước scenario | Robust \((12,3)\) khả thi? | Chênh tối ưu – robust |
| --- | ---: | --- | ---: |
| Base | 8,8 | Có, 7,8 | **1,0** |
| QC thiếu 3 | 7,8 | Có, 7,8 | **0** |
| Thiếu 4 giờ | 8,4 | Có, 7,8 | **0,6** |
| Nhu cầu ưu tiên cap 3 | 8,6 | Có, 7,8 | **0,8** |
| Đồng thời ba rủi ro | 7,8 | Có, 7,8 | **0** |

**Không dùng robust một cách máy móc**: nếu có thể chốt một phần kế hoạch trước và phân bổ lại sau khi nhân sự thực có mặt, bài toán **hai giai đoạn/recourse** thường hiệu quả hơn chọn một lịch cố định cho mọi tình huống. Robust quá bảo thủ khi tập rủi ro được đặt không thực tế; phải hỏi **mức rủi ro chấp nhận, thời điểm biết thông tin và chi phí thay đổi lịch**.

## 28. Robust, stochastic và chance constraint khác nhau

**Robust optimization** yêu cầu phương án đúng cho **mọi dữ kiện trong một tập bất định được chọn**. Tập quá rộng sẽ làm nghiệm rất bảo thủ hoặc vô nghiệm.

**Stochastic optimization** có thể tối đa hóa **giá trị kỳ vọng**:

\[
\max_x\ \sum_s p_s Z(x,s),
\quad \sum_s p_s=1,
\]

nhưng chỉ có ý nghĩa khi **phân phối/xác suất kịch bản được xác định có căn cứ**, và quy tắc recourse/triển khai được mô hình hóa chính xác. Không gán low/base/high các trọng số bất kỳ rồi gọi là expected profit đã calibration.

**Chance constraint** có thể yêu cầu:

\[
\Pr(\mathrm{resource\ use}\le\mathrm{capacity})\ge1-\alpha.
\]

Đây là bài toán có xác suất và cần **ước lượng phân phối phù hợp**, không đồng nghĩa lấy capacity “p90” bất kỳ. Với các điều kiện safety thực sự bắt buộc, xác suất vi phạm nhỏ nhưng dương **không tự được phép**; phải theo policy và pháp lý.

## 29. Nhiều kỳ và kỹ năng: tổng giờ tuần có thể đánh lừa

Ở thực tế, nên mở biến theo:

\[
x_{t,k},\quad y_{t,k}
\]

với \(t\) là ngày/ca và \(k\) là nhóm kỹ năng/địa bàn. Ràng buộc có thể gồm:

- Tổng giờ làm của đúng kỹ năng trên từng ca.
- QC reviewer có chứng chỉ và số lượt họ thực sự duyệt được mỗi ngày.
- Backlog đầu ca, incoming work, thời hạn SLA và capacity bị khóa.
- Nghỉ phép, làm thêm, hạn chế lao động, thời gian chuyển nhóm.
- Yêu cầu phải làm theo thứ tự, một gói chưa xong không được tính hoàn thành.
- Số ca tối thiểu và công bằng về giờ ngoài giờ.

Mô hình tổng tuần \((12,4)\) là **kế hoạch mức tổng**: \(y=4\) là **4 gói ×10 =40 yêu cầu ưu tiên**, còn \(x=12\) là **12 gói ×10 =120 yêu cầu tiêu chuẩn**. Không nhầm số yêu cầu với số gói. Phải chuyển các gói này thành lịch theo ca, kiểm tra availability và deadline trước khi giao công việc.

## 30. Input data contract, as-of và governance

Một bảng cung cấp tham số cho solver cần ít nhất:

| Field | Nội dung và kiểm soát |
| --- | --- |
| `decision_issue_id` | Khóa duy nhất của bản đề xuất được tính. |
| `planning_window_start/end` | Tuần/ngày dự kiến triển khai, timezone. |
| `data_as_of` | Chỉ dùng thông tin biết tại lúc lập kế hoạch. |
| `resource_pool_id`, `resource_unit` | `handling_hours`, `qa_checks`; không nhập nhằng đơn vị. |
| `capacity_value` | 40 giờ và 24 lượt QC ở base; nguồn được duyệt. |
| `work_type`, `package_size` | Standard/priority, 10 requests/gói. |
| `consumption_per_package` | 2/4 giờ, 1/3 QC; version của định mức. |
| `max_demand_packages` | 14/7; forecast hay confirmed? Đã loại trùng chưa? |
| `min_commitment_packages` | 4/2; ai phê duyệt, hard hay soft? |
| `value_million_per_package` | 0,4/1,0; đóng góp hay doanh thu, giá trị được xác minh đến đâu? |
| `coefficient_source`, `revision_id` | Nguồn, owner, điều kiện thay đổi, ngày hết hiệu lực. |
| `approval_status` | Proposed/approved/rejected, không dùng proposed như confirmed mà không ghi. |

Giữ **dự báo**, **kịch bản**, **quyết định** và **actual** thành các bảng riêng. `actual_hours` phát sinh sau tuần không thể làm feature có sẵn khi xuất `decision_issue` trước tuần đó. Khi đầu vào thay đổi, tạo **vintage mới**, không sửa mô hình đã phát hành để cho kết quả quá khứ có vẻ chính xác hơn.

## 31. SQL: cố định và kiểm tra phương án trước khi duyệt

Ví dụ PostgreSQL **tự chứa**, không cần truy cập bảng sản xuất. CTE `candidate_plans` mô tả một số phương án trong fixture base; query tính resource usage và đánh dấu khả thi:

~~~sql
-- Cac gia tri chi la du lieu gia dinh trong bai hoc.
WITH candidate_plans(plan_id, x, y) AS (
    VALUES
        ('A', 14::numeric, 2::numeric),
        ('B', 14::numeric, 3::numeric),
        ('C', 12::numeric, 4::numeric),
        ('D_invalid', 10::numeric, 5::numeric)
),
metrics AS (
    SELECT
        plan_id, x, y,
        2*x + 4*y AS hours_used,
        x + 3*y AS qa_used,
        0.4*x + 1.0*y AS value_million,
        CASE WHEN x BETWEEN 4 AND 14
               AND y BETWEEN 2 AND 7
               AND 2*x + 4*y <= 40
               AND x + 3*y <= 24
             THEN TRUE ELSE FALSE END AS feasible
    FROM candidate_plans
)
SELECT
    plan_id, x, y, hours_used, qa_used,
    value_million, feasible,
    40 - hours_used AS hours_slack,
    24 - qa_used AS qa_slack
FROM metrics
ORDER BY plan_id;
~~~

Kết quả kỳ vọng: A **36/20/Z7,6 hợp lệ**, B **40/23/Z8,6 hợp lệ**, C **40/24/Z8,8 hợp lệ**; D **40/25/Z9,0 không hợp lệ**. Đây là **kiểm tra nghiệm**, không chứng minh toàn bộ nghiệm tối ưu chỉ bằng bốn ứng viên; cần solver/cận trên ở mục 13.

### 31.1. QA các bảng hệ số thật trước khi JOIN

Trong production, không JOIN thẳng `weekly_demand`, `resource_capacity`, `work_type_coefficients` nếu mỗi bảng có nhiều hàng trên một key:

- Kiểm tra **một capacity value/`issue_id × resource_pool`**.
- Kiểm tra **một coefficient/`issue_id × work_type × resource_pool`** sau khi chọn bản version hiệu lực.
- Nếu `capacity` lưu theo ca, **tổng về đúng tuần và kỹ năng** trước.
- Không nhân capacity 40 giờ lên hai lần khi JOIN với 2 work types.
- Không dùng `SUM(max_demand)` trên các demand revisions; phải chọn **bản mới nhất đã được duyệt theo as-of**.
- Chuyển đơn vị phút→giờ hoặc đồng→triệu **một lần** và đối soát.

## 32. SQL: đối chiếu danh mục tài nguyên và bản snapshot

Giả sử một hệ thống có ba bảng đã được chuẩn hóa ở cùng `decision_issue_id`: `planning_capacity` (một hàng/resource), `planning_coefficients` (một hàng/work_type/resource) và `planning_work_types` (một hàng/work_type). Query minh họa **đối soát tập nguồn lực**, không tự giải LP:

~~~sql
-- PostgreSQL: audit input grain and units before solver import.
WITH params AS (
    SELECT 'issue_20261218_S'::text AS issue_id
),
capacity_checks AS (
    SELECT
        c.resource_pool_id,
        COUNT(*) AS rows_at_grain,
        MIN(c.resource_unit) AS unit_min,
        MAX(c.resource_unit) AS unit_max,
        MIN(c.capacity_value) AS min_capacity,
        MAX(c.capacity_value) AS max_capacity
    FROM planning_capacity c CROSS JOIN params p
    WHERE c.decision_issue_id = p.issue_id
    GROUP BY c.resource_pool_id
),
coefficient_checks AS (
    SELECT
        k.work_type, k.resource_pool_id,
        COUNT(*) AS rows_at_grain,
        MIN(k.resource_unit) AS unit_min,
        MAX(k.resource_unit) AS unit_max,
        MIN(k.consumption_per_package) AS coefficient
    FROM planning_coefficients k CROSS JOIN params p
    WHERE k.decision_issue_id = p.issue_id
    GROUP BY k.work_type, k.resource_pool_id
)
SELECT
    c.work_type, c.resource_pool_id,
    c.rows_at_grain AS coefficient_rows,
    p.rows_at_grain AS capacity_rows,
    c.unit_min AS consumption_unit,
    p.unit_min AS capacity_unit,
    c.coefficient,
    p.min_capacity
FROM coefficient_checks c
LEFT JOIN capacity_checks p
  ON p.resource_pool_id = c.resource_pool_id
ORDER BY c.work_type, c.resource_pool_id;
~~~

**Kiểm tra bằng chương trình/QA gate** sau query: cả `coefficient_rows` và `capacity_rows` phải bằng **1**, resource IDs không thiếu, `unit_min=unit_max` ở mỗi bảng, `consumption_unit=capacity_unit` (cùng chuẩn), coefficients/capacities không âm, đủ bốn kết hợp **2 loại gói ×2 resource pools**, nhu cầu min≤max. Query **không tự loại** duplicate; nếu gate không đạt, **dừng solver** và sửa source/version — không dùng `MIN` để âm thầm chọn một bản dữ liệu mâu thuẫn.

## 33. Python: khai báo bài toán theo đúng đơn vị

Các đoạn Python tiếp theo dùng **NumPy** và **SciPy** (`scipy.optimize.linprog`) cho LP. Có thể chạy theo thứ tự nếu thư viện đã cài, nhưng **chưa được thực thi trong bước biên soạn Knowledge**. Dùng thêm vòng lặp Python thuần để đối soát bài toán nguyên có đúng hai biến; không xem brute force là lời giải tổng quát cho MILP lớn.

~~~python
import numpy as np
from scipy.optimize import linprog

# x = standard bundles, y = priority bundles.
# Economic value: million VND per bundle.
value = np.array([0.4, 1.0], dtype=float)

# Rows: labor hours and QC checks; columns: x and y.
A_resource = np.array([
    [2.0, 4.0],   # hours per bundle
    [1.0, 3.0],   # QA checks per bundle
])
capacity_base = np.array([40.0, 24.0])
bounds_base = [(4.0, 14.0), (2.0, 7.0)]

assert value.shape == (2,)
assert A_resource.shape == (2, 2)
assert capacity_base.tolist() == [40.0, 24.0]
assert all(lo <= hi for lo, hi in bounds_base)

def objective_million(plan):
    return float(value @ np.asarray(plan, dtype=float))

def resource_used(plan):
    return A_resource @ np.asarray(plan, dtype=float)

def is_feasible(plan, capacity, bounds=bounds_base, tol=1e-8):
    z = np.asarray(plan, dtype=float)
    if z.shape != (2,) or not np.isfinite(z).all():
        return False
    if any(z[i] < lo - tol or z[i] > hi + tol
           for i, (lo, hi) in enumerate(bounds)):
        return False
    return bool(np.all(resource_used(z) <= capacity + tol))

assert is_feasible([4, 2], capacity_base)
assert is_feasible([12, 4], capacity_base)
assert not is_feasible([10, 5], capacity_base)
assert np.allclose(resource_used([12, 4]), [40.0, 24.0])
assert np.isclose(objective_million([12, 4]), 8.8)
~~~

Khi thay `bounds`, phải lưu phiên bản của cả **demand caps và min commitments**. Với mô hình lớn, nên đọc hệ số qua một **schema được kiểm định** từ planning snapshot thay vì hardcode; code này chỉ minh họa cách kiểm soát đơn vị.

## 34. Python: giải LP bằng SciPy và xác nhận status

`linprog` giải bài toán **minimize**, vì vậy tối đa hóa \(Z\) cần truyền **`c=-value`**:

~~~python
def solve_lp(capacity, bounds=bounds_base):
    result = linprog(
        c=-value,
        A_ub=A_resource,
        b_ub=np.asarray(capacity, dtype=float),
        bounds=bounds,
        method="highs",
    )
    if not result.success:
        raise RuntimeError(
            f"LP not solved: status={result.status}, "
            f"message={result.message}"
        )
    if not is_feasible(result.x, capacity, bounds):
        raise AssertionError("Returned LP solution is infeasible")
    return result

lp_base = solve_lp(capacity_base)
assert np.allclose(lp_base.x, [12, 4])
assert np.isclose(-lp_base.fun, 8.8)
assert np.allclose(resource_used(lp_base.x), [40, 24])
assert np.allclose(lp_base.slack, [0, 0], atol=1e-7)

# SciPy reports marginals of the MINIMIZATION value.
# Negate to interpret shadow prices of the MAX problem.
shadow_max = -np.asarray(lp_base.ineqlin.marginals)
assert np.allclose(shadow_max, [0.1, 0.2], atol=1e-7)
assert np.isclose(
    shadow_max @ capacity_base, objective_million(lp_base.x)
)
print("optimum x,y:", lp_base.x)
print("value, million VND:", -lp_base.fun)
print("shadow per hour/QA check:", shadow_max)
~~~

Nếu solver trả `infeasible`, **không** tiếp tục lấy `result.x` như nghiệm; kiểm tra input, nhu cầu tối thiểu và resource constraints. Nếu `unbounded`, xác nhận đã có giới hạn trên cần thiết. Kết quả số thực dùng **tolerance** cho việc kiểm tra constraints; `1e-8` là mức minh họa, thực tế chọn theo scale/solver và không để tolerance hợp thức hóa vi phạm SLA.

## 35. Python: kiểm tra gói nguyên bằng liệt kê

Với fixture hai biến có bounds nhỏ, liệt kê tất cả \(x,y\) nguyên đủ để chứng minh tối ưu và phục vụ regression tests:

~~~python
def solve_integer_small(capacity, min_y=2, max_y=7, min_x=4, max_x=14):
    candidates = []
    for x in range(min_x, max_x + 1):
        for y in range(min_y, max_y + 1):
            plan = np.array([x, y], dtype=int)
            # Use the same resource matrix; both domains integer.
            if np.all(resource_used(plan) <= capacity + 1e-8):
                candidates.append({
                    "x": x, "y": y,
                    "value_million": objective_million(plan),
                    "hours": float(resource_used(plan)[0]),
                    "qc": float(resource_used(plan)[1]),
                })
    if not candidates:
        return None
    # Deterministic tie-breaker: maximize value, then choose lower x,y.
    return max(candidates, key=lambda z: (
        z["value_million"], -z["x"], -z["y"]
    ))

integer_base = solve_integer_small(capacity_base)
assert integer_base is not None
assert (integer_base["x"], integer_base["y"]) == (12, 4)
assert np.isclose(integer_base["value_million"], 8.8)

integer_extra_hour = solve_integer_small(np.array([41.0, 24.0]))
assert (integer_extra_hour["x"], integer_extra_hour["y"]) == (12, 4)
assert np.isclose(integer_extra_hour["value_million"], 8.8)

integer_both = solve_integer_small(np.array([41.0, 25.0]))
assert (integer_both["x"], integer_both["y"]) == (10, 5)
assert np.isclose(integer_both["value_million"], 9.0)

lp_both = solve_lp(np.array([41.0, 25.0]))
assert np.allclose(lp_both.x, [11.5, 4.5])
assert np.isclose(-lp_both.fun, 9.1)
assert np.isclose(
    -lp_both.fun - integer_both["value_million"], 0.1
)
~~~

Trong một bài toán hàng nghìn công việc, không liệt kê mọi nghiệm; dùng **MILP solver** phù hợp, kiểm tra **mip gap, giới hạn thời gian, incumbent feasible, upper bound** và trạng thái solver. Một nghiệm “tốt nhất tìm thấy trong 30 giây” có thể chưa được chứng minh tối ưu toàn cục.

## 36. Python: kiểm tra +1 resource, thay chính sách và vô nghiệm

~~~python
lp_plus_hour = solve_lp(np.array([41.0, 24.0]))
lp_plus_qa = solve_lp(np.array([40.0, 25.0]))
assert np.allclose(lp_plus_hour.x, [13.5, 3.5])
assert np.isclose(-lp_plus_hour.fun, 8.9)
assert np.allclose(lp_plus_qa.x, [10.0, 5.0])
assert np.isclose(-lp_plus_qa.fun, 9.0)

fair_bounds = [(4.0, 14.0), (5.0, 7.0)]
lp_fair = solve_lp(capacity_base, bounds=fair_bounds)
assert np.allclose(lp_fair.x, [9.0, 5.0])
assert np.isclose(-lp_fair.fun, 8.6)
fair_integer = solve_integer_small(capacity_base, min_y=5)
assert (fair_integer["x"], fair_integer["y"]) == (9, 5)
assert np.allclose(resource_used([9, 5]), [38, 24])

# Infeasibility must be reported, not silently relaxed.
infeasible_bounds = [(4.0, 14.0), (7.0, 7.0)]
result_bad = linprog(
    c=-value, A_ub=A_resource, b_ub=capacity_base,
    bounds=infeasible_bounds, method="highs"
)
assert not result_bad.success
assert solve_integer_small(capacity_base, min_y=7) is None
~~~

Với `fair_bounds` phải gửi lên owner business: ràng buộc \(y\ge5\) là mục tiêu **công bằng/cam kết dịch vụ**, không phải điều chỉnh do solver muốn làm giảm objective. Với `infeasible_bounds`, trả **blocker và phương án sửa điều kiện**, không âm thầm tắt cam kết.

## 37. Python: rà soát các kịch bản và một kế hoạch robust

~~~python
scenarios = {
    "base": {"cap": [40, 24], "max_y": 7},
    "qc_shortage": {"cap": [40, 21], "max_y": 7},
    "labor_shortage": {"cap": [36, 24], "max_y": 7},
    "low_priority_demand": {"cap": [40, 24], "max_y": 3},
    "all_three": {"cap": [36, 21], "max_y": 3},
}
expected = {
    "base": (12, 4, 8.8),
    "qc_shortage": (12, 3, 7.8),
    "labor_shortage": (6, 6, 8.4),
    "low_priority_demand": (14, 3, 8.6),
    "all_three": (12, 3, 7.8),
}
robust_plan = np.array([12, 3], dtype=int)

for name, scenario in scenarios.items():
    cap = np.array(scenario["cap"], dtype=float)
    best = solve_integer_small(cap, max_y=scenario["max_y"])
    assert best is not None
    ex, ey, ev = expected[name]
    assert (best["x"], best["y"]) == (ex, ey)
    assert np.isclose(best["value_million"], ev)

    # A single plan is valid under every listed case.
    scenario_bounds = [(4.0, 14.0), (2.0, scenario["max_y"])]
    assert is_feasible(robust_plan, cap, scenario_bounds)

robust_result = solve_integer_small(
    np.array([36.0, 21.0]), max_y=3
)
assert (robust_result["x"], robust_result["y"]) == (12, 3)
assert np.isclose(robust_result["value_million"], 7.8)
assert np.isclose(
    integer_base["value_million"]
    - robust_result["value_million"], 1.0
)
~~~

Phương án robust \((12,3)\) là **một kế hoạch cố định** không thay đổi khi kịch bản được tiết lộ. Nếu hệ thống cho phép đổi nhân lực sau khi demand thực đến, cần **decision variables theo giai đoạn** và có thể ra kết quả khác. Không đánh đồng “robust đạt mọi điều kiện” với “có xác suất 100% vận hành đúng” — còn có sự kiện ngoài tập giả định.

## 38. Báo cáo vận hành: từ solver output tới quyết định

Một dashboard hoặc memo không nên chỉ có bảng “optimum 8,8”. Nên thể hiện:

| Thành phần | Ví dụ fixture | Câu hỏi cần được trả lời |
| --- | --- | --- |
| **Planning origin** | Giả định 18/12/2026 trước tuần 21–27/12 | Những thông tin nào biết trước khi duyệt? |
| **Đơn vị** | Gói 10 requests, giờ, QC checks, triệu VND | Có trộn đơn vị/đếm trùng không? |
| **Mục tiêu** | Contribution estimate \(0,4x+y\) | Đã tính chi phí và tác động nào? |
| **Resource constraints** | 40 giờ, 24 QC | Năng lực có được xác nhận? |
| **Demand & commitments** | 4–14 gói x, 2–7 gói y | Mức min/max là forecast hay ràng buộc cứng? |
| **Đề xuất base** | **x12, y4, Z8,8** | Có đáp ứng mọi constraint? |
| **Bottleneck** | Giờ và QC đều binding | Nếu muốn thêm output, thiếu nguồn lực nào? |
| **Value of capacity** | 0,1m/giờ, 0,2m/QC (LP local) | Giới hạn độ nhạy và chi phí thêm là gì? |
| **Kịch bản rủi ro** | Q21→(12,3), H36→(6,6) | Có contingency theo rủi ro? |
| **Policy override** | y≥5→(9,5), Z8,6 | Chi phí cơ hội có được business owner chấp nhận? |
| **Implementation gate** | Staff schedule, skills, SLA, QA, approvals | Có thể thực thi ở cấp ca/ngày? |
| **Replanning trigger** | Lệch demand, giờ, QC, backlog hoặc SLA | Khi nào phát bản kế hoạch mới? |

**Không** gắn nhãn “đã tối ưu lợi nhuận” nếu objective chưa tính các chi phí cố định, tác động khách hàng hoặc giá trị do xử lý sớm. Dùng cụm **“tối ưu theo mô hình và giả định đã khai báo”**.

### 38.1. Mẫu memo cho người phê duyệt

> “Theo dữ liệu giả định cho tuần **21–27/12/2026**, đơn vị S có **40 giờ xử lý** và **24 lượt kiểm định**, nhu cầu tối đa **14 gói tiêu chuẩn/7 gói ưu tiên** với mức phục vụ tối thiểu **4/2 gói**. Mô hình tuyến tính tối đa hóa giá trị đóng góp ước lượng \(0,4x+y\) (triệu VND) đề xuất **12 gói tiêu chuẩn và 4 gói ưu tiên**, giá trị **8,8 triệu**, sử dụng hết hai nguồn lực và đạt các cam kết. Trong LP, một giờ bổ sung có shadow value khoảng **0,1 triệu VND**, một lượt QC **0,2 triệu**, nhưng tác động chỉ cục bộ và khác nếu gói phải nguyên. Nếu QC giảm còn 21 lượt, phương án nguyên tốt nhất đổi thành **12/3**, giá trị **7,8 triệu**; nếu bắt buộc phục vụ tối thiểu 5 gói ưu tiên, cần chọn **9/5**, giá trị **8,6 triệu**. Đề nghị xác minh định mức, lợi ích kinh tế, kỹ năng/ca trực và guardrails SLA trước khi thực thi, cùng cơ chế lập kế hoạch lại khi capacity hoặc nhu cầu đổi; không coi các số giả định là doanh thu đã ghi nhận.”

## 39. Checklist QA và phê duyệt một mô hình tối ưu

| Mảng | PASS khi |
| --- | --- |
| **Business framing** | Có owner, KPI và mức độ ưu tiên rõ; metric objective được xác định. |
| **Decision grain** | Đúng đơn vị gói/yêu cầu, integer hay continuous được chỉ định. |
| **Source & as-of** | Demand, capacity, value và policy có nguồn/phiên bản biết trước origin. |
| **Unit check** | Giờ, QC, gói và triệu VND không bị trộn hoặc nhân đôi. |
| **Constraint QA** | Min≤max; resource coefficients không âm; đủ required pools/skills/periods. |
| **Feasibility** | Có nghiệm đáp ứng tất cả hard constraints, hoặc blocker nêu rõ. |
| **Objective validity** | Contribution/benefit đúng phạm vi, tránh double count và khoản chưa đo. |
| **Solver status** | Optimal/feasible/infeasible/time limit được phân biệt; có solver tolerance/mip gap. |
| **Numerical verification** | Tái tính objective và mọi constraint bằng dữ liệu gốc. |
| **Sensitivity** | Test đổi capacity, demand, coefficients, policy; shadow price chỉ local. |
| **Risk analysis** | Scenario rõ, không tự coi weights là xác suất đã hiệu chỉnh. |
| **Human & policy** | SLA, fairness, kỹ năng, an toàn và approval được review. |
| **Operationalization** | Chuyển bundle allocation thành lịch, có trigger và rollback/replan. |
| **Learning loop** | Lưu forecast vs actual, observed benefit, cost, violations và quyết định mới. |

## 40. Sai lầm thường gặp

1. **Gọi dự báo số lượng là tối ưu hóa**, dù chưa có biến quyết định.
2. **Không định nghĩa mục tiêu**, chỉ nói “phân bổ hợp lý”.
3. **Dùng doanh thu gộp thay contribution**, bỏ qua chi phí biến đổi.
4. **Dùng giờ công kế hoạch như giờ công khả dụng đã xác nhận**, quên nghỉ/skills.
5. **Cộng giờ và lượt QC vào một tổng** vì cả hai là “resource”.
6. **Nhầm 12 gói với 12 requests**, bỏ hệ số 10 requests/gói.
7. **Bỏ demand cap**, cho solver xử lý những gói chưa tồn tại.
8. **Bỏ cam kết phục vụ tối thiểu**, dẫn tới phân bổ bất công.
9. **Giữ phương án (10,5) ở base** dù nó dùng **25 QC >24**.
10. **Chỉ giải giao điểm mà không chứng minh optimality**, bỏ các đỉnh khác.
11. **Cho rằng optimum luôn dùng hết mọi resource**, trong khi demand/quality có thể chặn.
12. **Dùng shadow price như giá mua nguồn lực áp dụng vô hạn**.
13. **Tăng 1 giờ trong bài toán nguyên rồi hứa +0,1 triệu**, mặc dù gói không chia.
14. **Làm tròn (11,5;4,5) thành (12,5)**, vi phạm giờ và QC.
15. **Gọi LP objective 9,1 là mức có thể triển khai với gói nguyên**, bỏ MILP.
16. **Cho solver im lặng nới hard constraints khi vô nghiệm**, che xung đột business.
17. **Phạt nhẹ yêu cầu an toàn** rồi tối đa hóa giá trị, khiến solver cố ý vi phạm.
18. **Dùng một điểm forecast duy nhất**, không có capacity/demand scenario.
19. **Gọi robust kế hoạch an toàn tuyệt đối**, dù không bao phủ sự cố ngoài scenario set.
20. **Gán xác suất cho low/base/high tùy ý** rồi gọi expected ROI có căn cứ.
21. **Không xét thời điểm trong tuần**, tổng H/Q đủ nhưng ca cao điểm thiếu.
22. **Bỏ chi phí đổi lịch nhân sự, setup, travel và overtime**, làm objective sai.
23. **Dùng actual tuần tới trong feature origin hôm nay**, rò rỉ tương lai.
24. **JOIN capacity với từng work type rồi SUM**, nhân đôi nguồn lực.
25. **Không kiểm tra solver status và tolerance**, dùng nghiệm infeasible.
26. **Chỉ báo giá trị tối ưu mà không có owner/trigger/guardrails**, không triển khai được.
27. **Coi chênh 8,8–8,6 là tác động nhân quả của công bằng**, trong khi đây là tradeoff của mô hình.
28. **Không kiểm tra benefit thực nghiệm**, gán lợi ích dự đoán thành lợi nhuận đã ghi nhận.

## 41. Vòng lặp triển khai, kiểm chứng actual và học lại hệ số

Quy trình khuyến nghị để tránh “báo cáo tối ưu rồi để đó”:

1. **Trước kỳ:** xác nhận `decision_issue_id`, thời hạn ra quyết định, dữ liệu capacity/demand và coefficients có thể dùng **đúng as-of**, version của policy và owner.
2. **Chạy QA và solver:** xác nhận feasibility, objective, integer requirement, resource slack, demand/cam kết, kiểm tra số nguyên và tolerance.
3. **Soát thực thi:** nhân sự đúng kỹ năng, lịch QC, ngày cao điểm, safety/SLA, chi phí thêm và các công việc phụ thuộc.
4. **Phê duyệt:** ghi kế hoạch \((x,y)\), lý do chọn và alternatives đã loại; đánh dấu **approved** trước khi giao công việc.
5. **Theo dõi trong kỳ:** số gói được nhận/xử lý, giờ công đã dùng, lượt QC, chất lượng, backlog, SLA, chi phí thực tế và hiện tượng đổi nhu cầu.
6. **Replan nếu có trigger:** ví dụ QC hiệu dụng thấp hơn mức kế hoạch, demand priority vượt forecast hoặc nhân viên nghỉ làm xung đột cam kết. Replan từ **thời điểm mới** với resource **còn lại**; không xem gói đã hoàn thành là biến chưa quyết.
7. **Sau kỳ:** so **plan vs actual**, chênh demand/capacity, lợi ích đóng góp được xác minh, phân tích nguyên nhân sai số và sửa coefficients sau quy trình phê duyệt.
8. **Backtest trên các origin tiếp theo:** đo giá trị ra quyết định, tần suất vi phạm constraint, số lần cần override, độ trễ solver, chi phí đổi lịch và mức hài lòng của người thực thi.

### 41.1. Phân biệt ba giá trị trong báo cáo

| Đại lượng | Ý nghĩa | Không được gọi là |
| --- | --- | --- |
| **Predicted/assumed value \(Z\)** | \(0,4x+y\) dựa trên hệ số biết ở origin. | Lợi nhuận thực đã thu. |
| **Actual resource usage** | Giờ/QC thực nghiệm sau khi xử lý, theo log đã chốt. | Resource capacity biết trước forecast origin. |
| **Causal benefit of decision** | Chênh outcome do **đưa chính sách mới** vào áp dụng, so phản thực tế phù hợp. | Chênh dự báo giữa hai phương án mà không có kiểm định. |

Kết quả solver có thể cho **một cận trên giá trị theo mô hình**, nhưng **giá trị của việc dùng solver** chỉ được đo tốt khi so với một quy tắc phân bổ trước đó trong thiết kế đánh giá hợp lý. Nếu đơn vị không thực thi đúng kế hoạch do outage, cần báo **constraint violation và nguyên nhân**, không cố “sửa” input snapshot để solver luôn đúng.

## 42. Bài tập vận dụng

**Bài 1–18** dùng **cùng fixture giả định** cho dịch vụ S, tuần **21–27/12/2026**: \(x\) và \(y\) lần lượt là số gói **10 yêu cầu tiêu chuẩn/ưu tiên**, lợi ích đóng góp **0,4 và 1,0 triệu VND/gói**; 2/4 giờ mỗi gói, 1/3 lượt QC; capacity base **40 giờ và 24 QC**; hard bounds **\(4\le x\le14\), \(2\le y\le7\)**. Gói **nguyên** khi triển khai, LP liên tục dùng để tham chiếu/cận trên. **Bài 19–20** là kiểm soát dữ liệu và viết memo; không tự cộng số vào fixture. Khi đổi scenario phải ghi **nguồn lực hoặc điều kiện nào đổi**, không thay đổi ngầm các hệ số khác.

1. Phân biệt **forecast, simulation, constrained optimization** và **causal inference** qua câu hỏi phân bổ nguồn lực.
2. Nêu đơn vị của \(x,y,Z,H,Q\). Nếu \(x=12,y=4\), có bao nhiêu yêu cầu từng loại và tổng cộng?
3. Viết lại **hàm mục tiêu**, giải thích vì sao tối đa hóa \(x+y\) có thể khác tối đa hóa contribution.
4. Viết đủ **hai resource constraints, hai demand caps, hai min commitments** và miền nguyên.
5. Kiểm tra \((x,y)=(4,2)\) có khả thi không? Tính giờ, QC và giá trị.
6. Kiểm tra \((14,3)\): giờ, QC, giá trị, slack từng resource và tính khả thi.
7. Kiểm tra \((10,5)\) ở base: giờ, QC, giá trị; vì sao không được chọn dù objective cao?
8. Giải giao điểm **\(2x+4y=40\)** và **\(x+3y=24\)**, tính giá trị.
9. Dùng **0,1 triệu/giờ** và **0,2 triệu/QC** để chứng minh không nghiệm khả thi nào có \(Z>8,8\).
10. Tại \((12,4)\), tính slack hai nguồn lực và khoảng cách tới hai demand caps, hai min commitments.
11. Với **41 giờ, 24 QC**, nghiệm LP và giá trị là gì? Nghiệm nguyên tốt nhất có đổi không?
12. Với **40 giờ, 25 QC**, giải LP và kiểm tra có nguyên/khả thi; giá trị biên QC là bao nhiêu?
13. Với **41 giờ, 25 QC**, tính nghiệm LP và nghiệm nguyên tốt nhất; xác định absolute integrality gap. Vì sao \((12,5)\) sai?
14. Nếu giữ capacity base mà yêu cầu **\(y\ge5\)**, tính phương án tối ưu, giá trị và slack giờ/QC. Chênh so base là bao nhiêu?
15. Nếu yêu cầu **\(x\ge4,y\ge7\)** ở base, giải thích vô nghiệm và số QC tối thiểu cần bổ sung để chỉ đạt cam kết; giờ có đủ không?
16. Khi **giờ giảm còn 36** và QC vẫn 24, tìm phương án nguyên tối ưu, giá trị và kiểm tra consumption.
17. Khi **QC giảm còn 21** và giờ vẫn 40, tìm phương án nguyên tối ưu, giá trị và hai slacks.
18. Nếu phải chốt **một kế hoạch chung** trước khi biết scenario base, QC21, H36 và demand y-cap3, phương án robust nguyên nào đã được chứng minh phù hợp trong bài? Chênh objective so base optimum là bao nhiêu?
19. Một nguồn có **nhiều phiên bản capacity và coefficient**, cùng một gói có thể xuất hiện trong nhiều rows do JOIN. Thiết kế ít nhất **sáu QA checks** trước khi xuất ma trận solver.
20. Viết memo **5–7 câu** cho quản lý: mô tả bài toán/đơn vị, phương án \((x,y)\), value/constraints, bottleneck/shadow, một kịch bản rủi ro, điều kiện dữ liệu, cách phê duyệt và replan.

### Tự đối chiếu

1. **Forecast** ước lượng nhu cầu sẽ tới; **simulation** diễn tả kết quả nếu áp một plan; **optimization** tìm plan đạt mục tiêu tốt nhất **trong tập khả thi**; **causal inference** kiểm tra thay plan có gây thay đổi outcome hay không với thiết kế phù hợp. Chúng hỗ trợ nhau nhưng không thay thế nhau.
2. \(x,y\) là **gói**, mỗi gói 10 requests; \(Z\) là **triệu VND đóng góp ước lượng**; \(H\) là **giờ công**, \(Q\) là **lượt QC**. \(x=12\Rightarrow120\) yêu cầu tiêu chuẩn, \(y=4\Rightarrow40\) yêu cầu ưu tiên, tổng **160 yêu cầu** nếu gói đủ điều kiện/hoàn tất.
3. \(\boxed{\max Z=0{,}4x+y}\) triệu VND. Tối đa hóa \(x+y\) chỉ tối đa **số gói**, không phân biệt đóng góp; trong bài gói y có giá trị cao hơn nhưng tốn resource nhiều hơn.
4. \(\boxed{2x+4y\le40}\) giờ, \(\boxed{x+3y\le24}\) QC; \(\boxed{x\le14,y\le7}\) demand caps; \(\boxed{x\ge4,y\ge2}\) commitments, \(x,y\in\mathbb Z\) khi vận hành.
5. \((4,2)\) dùng \(2(4)+4(2)=\boxed{16}\) giờ và \(4+3(2)=\boxed{10}\) QC, đều không vượt giới hạn; \(Z=0{,}4(4)+2=\boxed{3{,}6}\) triệu. **Khả thi** nhưng chưa tối ưu.
6. \((14,3)\): giờ \(28+12=\boxed{40}\), QC \(14+9=\boxed{23}\), \(Z=5{,}6+3=\boxed{8{,}6}\) triệu. Slack giờ **0**, QC **1**. Khả thi, nhưng kém \((12,4)\).
7. \((10,5)\): giờ \(20+20=\boxed{40}\), QC \(10+15=\boxed{25}\), \(Z=4+5=\boxed{9{,}0}\) triệu. **Không khả thi** ở base vì QC vượt **1 lượt**.
8. Từ \(x+2y=20\), trừ \(x+3y=24\) được \(y=\boxed{4}\), \(x=\boxed{12}\); \(Z=0{,}4(12)+4=\boxed{8{,}8}\) triệu, thỏa bounds.
9. \(Z=0{,}1(2x+4y)+0{,}2(x+3y)\le0{,}1(40)+0{,}2(24)=\boxed{8{,}8}\). \((12,4)\) đạt cận trên nên tối ưu **LP** và, do nguyên, cũng tối ưu **integer**.
10. Giờ dùng **40/40**, QC **24/24**, slack hai nguồn **0/0**; \(x_{\max}-x=14-12=\boxed{2}\), \(y_{\max}-y=7-4=\boxed{3}\); vượt mức min của x **8**, y **2** gói.
11. H41/Q24: nghiệm LP \(\boxed{(13{,}5;\,3{,}5)}\), giá trị \(\boxed{8{,}9}\) triệu; tăng **0,1** cục bộ theo shadow. Nghiệm nguyên tốt nhất vẫn **\((12,4),8,8\)** vì chưa thể ghép gói nguyên để lấy thêm lợi ích.
12. H40/Q25: \(\boxed{(10,5)}\), dùng 40 giờ và 25 QC, hợp lệ và **nguyên**; \(Z=\boxed{9{,}0}\) triệu, tăng \(\boxed{0{,}2}\) so base. Shadow \(\lambda_Q=0{,}2\) triệu/lượt QC là **giá trị biên LP**, chưa trừ giá mua.
13. H41/Q25: LP \(\boxed{(11{,}5;\,4{,}5)}\), \(Z_{\mathrm{LP}}=\boxed{9{,}1}\). Integer optimum \(\boxed{(10,5)}\), \(Z_{\mathrm{int}}=\boxed{9{,}0}\). Gap tuyệt đối \(\boxed{0{,}1}\) triệu. Làm tròn \((12,5)\) dùng \(24+20=\boxed{44}\) giờ và \(12+15=\boxed{27}\) QC, vượt 41/25.
14. \(y\ge5\) ở base: \(\boxed{(9,5)}\) (QC \(9+15=24\), giờ \(18+20=38\)); \(Z=0{,}4(9)+5=\boxed{8{,}6}\), giờ slack **2**, QC slack **0**. So base 8,8 giảm **0,2 triệu** *trong mô hình*.
15. \(x\ge4,y\ge7\) yêu cầu tối thiểu \(Q=4+3(7)=\boxed{25}>24\) ⇒ vô nghiệm. Cần tối thiểu **1 QC** thêm để có phương án \((4,7)\), giờ \(2(4)+4(7)=\boxed{36}\le40\), nên giờ đủ ở mức cam kết này.
16. H36/Q24: \(\boxed{(6,6)}\), dùng \(2(6)+4(6)=\boxed{36}\) giờ, \(6+3(6)=\boxed{24}\) QC, \(Z=0{,}4(6)+6=\boxed{8{,}4}\) triệu. Bài toán nguyên có thể đối soát bằng liệt kê.
17. H40/Q21: \(\boxed{(12,3)}\), dùng \(24+12=\boxed{36}\) giờ, \(12+9=\boxed{21}\) QC, \(Z=0{,}4(12)+3=\boxed{7{,}8}\) triệu, slack giờ **4**, QC **0**.
18. Một phương án giữ được tất cả scenario là \(\boxed{(12,3)}\), dùng **36 giờ, 21 QC**, y=3 không vượt cap; giá trị \(\boxed{7{,}8}\) triệu. Base optimum **8,8**, chênh **1,0 triệu** của bài toán giả định. Không gọi robust đảm bảo an toàn trước mọi rủi ro ngoài tập scenarios.
19. Ví dụ QA: (a) giữ đúng **một bản `decision_issue_id`/as-of**, (b) `capacity` một dòng/issue×resource, (c) `coefficient` một dòng/issue×work_type×resource, (d) time/skill/resource grain thống nhất, (e) `min_demand≤max_demand`, (f) giờ/QC không âm và đúng đơn vị, (g) không nhân capacity khi JOIN 2 work types, (h) review nguồn estimated benefit và tránh double count, (i) demand không vượt eligibility, (j) constraints kiểm lại sau solver, (k) khóa snapshot/version, (l) không dùng actual tương lai.
20. Ví dụ: “Trong tuần giả định 21–27/12/2026, đơn vị S có **40 giờ xử lý** và **24 lượt QC** cho hai loại gói **10 yêu cầu tiêu chuẩn/ưu tiên**. Mô hình tối đa hóa giá trị đóng góp **0,4x+y triệu VND** với nhu cầu tối đa **14/7** và mức tối thiểu **4/2**, cho phương án tối ưu **12/4**, giá trị **8,8 triệu**. Nghiệm dùng hết cả hai nguồn lực, shadow prices LP cục bộ là **0,1 triệu/giờ** và **0,2 triệu/QC**, không phải giá mua nguồn lực vô hạn. Nếu QC giảm còn **21 lượt**, phương án nguyên tốt nhất là **12/3**, giá trị **7,8 triệu**; nếu cam kết tối thiểu ưu tiên tăng lên 5 thì phương án base phải đổi thành **9/5**, giá trị **8,6 triệu**. Các đóng góp và năng lực chỉ là giả định, cần kiểm tra forecast/as-of, kỹ năng/ca, SLA, chi phí và phê duyệt của vận hành trước khi thực thi. Đề nghị khóa decision issue, chuẩn bị phương án dự phòng, theo dõi actual và lập bản mới nếu giờ/QC hoặc nhu cầu thay đổi.”

## Ghi nhớ

**Tối ưu có ràng buộc giúp chuyển nguồn lực hữu hạn thành một phương án có thể kiểm chứng, không thay thế trách nhiệm phê duyệt.** Bắt đầu bằng **biến quyết định đúng đơn vị**, hàm mục tiêu có ý nghĩa kinh doanh, giới hạn resource/demand và cam kết tối thiểu rõ ràng; kiểm tra **feasibility trước khi tối ưu**. Với fixture, tối đa \(Z=0{,}4x+y\) triệu VND dưới **\(2x+4y\le40\)** giờ, **\(x+3y\le24\)** QC, **\(4\le x\le14\)** và **\(2\le y\le7\)** cho nghiệm tối ưu **\(x=12,y=4,Z=8,8\)**, hoàn thành tương ứng **120 yêu cầu tiêu chuẩn và 40 ưu tiên** nếu các gói đúng định nghĩa. Hai resource đều binding; shadow prices LP **0,1 triệu/giờ** và **0,2 triệu/QC** chỉ có ý nghĩa **cục bộ**, đặc biệt khi phân bổ gói **nguyên** cần giải đúng integer model thay vì làm tròn. Với **41 giờ/25 QC**, LP đạt **9,1** nhưng integer optimum chỉ **9,0**; yêu cầu phục vụ ưu tiên **\(y\ge5\)** trong base đổi nghiệm thành **(9,5),8,6**, còn yêu cầu **\(y\ge7,x\ge4\)** với 24 QC là **vô nghiệm**. Phân tích thêm **kịch bản, độ nhạy, rủi ro, thời gian/skills, chất lượng/SLA, chi phí thêm và khả năng điều chỉnh kế hoạch**, lưu **as-of, model/input versions, nghiệm và audit trail**. Cuối cùng, đo **giá trị thực thi và sai lệch actual** thay vì gọi mục tiêu dự báo là lợi nhuận hoặc tác động nhân quả đã được chứng minh.



# Mức song song khả dụng W/S

Một thuật toán có thể thực hiện rất nhiều phép toán nhưng vẫn không tận dụng được nhiều bộ xử lý nếu các phép toán phụ thuộc vào nhau theo một chuỗi dài. Ngược lại, một thuật toán có nhiều thao tác độc lập có thể phân phối công việc cho nhiều bộ xử lý và rút ngắn thời gian chạy. Để ước lượng mức song song mà cấu trúc thuật toán cho phép, ta dùng tỷ số giữa tổng công việc `W` và đường phụ thuộc dài nhất `S`:

\[
\boxed{\Pi=\frac{W}{S}}
\]

Đại lượng `Π` thường được gọi là *parallelism* hoặc *average parallelism* (mức song song trung bình). Nó cho biết DAG có bao nhiêu đơn vị công việc trung bình trên mỗi đơn vị thời gian của đường găng. Trong mô hình lý tưởng, `W/S` là giới hạn trên của speedup mà chính DAG đó có thể đạt được. Vì vậy, nếu máy có `P` bộ xử lý nhưng `W/S` nhỏ hơn `P`, phần phụ thuộc tuần tự sẽ khiến một số bộ xử lý không thể được sử dụng liên tục.

Tỷ số này là công cụ để trả lời ba câu hỏi: thuật toán có đủ song song cho `P` bộ xử lý hay không, khi nào thêm bộ xử lý không còn đem lại nhiều lợi ích, và cần giảm work hay span để cải thiện khả năng mở rộng. Tuy nhiên, `W/S` là đặc tính của đồ thị phụ thuộc trong một mô hình chi phí; nó không tự động dự báo chính xác hiệu năng trên phần cứng thật.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học kết nối cấu trúc thuật toán với thời gian, bộ nhớ, đồng bộ và hiệu năng trên nhiều bộ xử lý. Bài học này tập trung vào ý nghĩa của `W/S`, cách so sánh nó với số bộ xử lý `P`, mối liên hệ với speedup và efficiency, cùng các giới hạn do độ hạt tác vụ, mất cân bằng tải và chi phí hệ thống.

## 1. Nhắc lại work và span

Biểu diễn thuật toán bằng một DAG (đồ thị có hướng không chu trình): mỗi đỉnh là một thao tác hoặc tác vụ, còn cạnh `u → v` cho biết `v` chỉ có thể chạy sau khi `u` hoàn tất.

- **Work `W`:** tổng chi phí của tất cả thao tác trong DAG.
- **Span `S`:** tổng chi phí trên đường phụ thuộc dài nhất, còn gọi là đường găng (critical path).

Với chi phí thao tác đơn vị, `W` là số đỉnh của DAG. Với thao tác có trọng số khác nhau, `W` và `S` đều được tính theo tổng trọng số tương ứng.

Trên một bộ xử lý, nếu chạy cùng DAG tuần tự thì cần `T₁=W`. Với số bộ xử lý không giới hạn, các thao tác độc lập có thể chạy đồng thời, nhưng các thao tác trên đường găng vẫn phải chạy theo thứ tự; thời gian lý tưởng tối thiểu là `S`.

Vì một đường găng là một phần của toàn bộ công việc nên:

\[
W\geq S>0
\]

với DAG có ít nhất một thao tác. Do đó `Π=W/S≥1`.

## 2. Định nghĩa mức song song khả dụng

Mức song song khả dụng của DAG được định nghĩa:

\[
\boxed{\Pi=\frac{W}{S}}
\]

Ta có thể hiểu `Π` là lượng công việc trung bình có thể được thực hiện đồng thời trong suốt khoảng thời gian lý tưởng `S`, nếu có vô hạn bộ xử lý và không có overhead. Đây là mức song song trung bình, không phải số tác vụ sẵn sàng tại mọi thời điểm.

Ví dụ, một DAG có `W=1200` đơn vị công việc và `S=30` đơn vị span có:

\[
\Pi=\frac{1200}{30}=40
\]

Nó có mức song song trung bình là `40`. Điều này không có nghĩa luôn có đúng `40` tác vụ sẵn sàng ở mọi thời điểm; có thể có những giai đoạn với rất nhiều tác vụ độc lập và những giai đoạn chỉ còn một số ít tác vụ trên đường găng.

## 3. Vì sao W/S giới hạn speedup?

Gọi `T_P` là thời gian chạy trên `P` bộ xử lý đồng nhất. Có hai cận dưới cơ bản:

**Cận từ work:** `P` bộ xử lý trong thời gian `T_P` thực hiện tối đa `P·T_P` đơn vị công việc. Vì tổng công việc là `W`:

\[
T_P\geq\frac{W}{P}
\]

**Cận từ span:** các thao tác trên đường găng không thể chạy đồng thời với nhau, nên:

\[
T_P\geq S
\]

Kết hợp hai cận:

\[
\boxed{T_P\geq\max\left(\frac{W}{P},S\right)}
\]

Trong mô hình này, speedup so với việc chạy tuần tự cùng DAG là:

\[
Speedup(P)=\frac{T_1}{T_P}=\frac{W}{T_P}
\]

Từ cận work, `Speedup(P)≤P`. Từ cận span:

\[
Speedup(P)\leq\frac{W}{S}=\Pi
\]

Vậy:

\[
\boxed{Speedup(P)\leq\min(P,\Pi)}
\]

Đây là ý nghĩa quan trọng nhất của `W/S`: DAG không thể tạo speedup lớn hơn mức song song khả dụng, dù ta tăng số bộ xử lý lên bao nhiêu.

## 4. So sánh Π với số bộ xử lý P

Số bộ xử lý chỉ hữu ích khi DAG cung cấp đủ công việc độc lập. So sánh `Π` với `P` cho ta ba vùng hoạt động:

| Quan hệ | Cận chi phối | Ý nghĩa |
|---|---|---|
| `P≪Π` | `W/P` thường lớn hơn `S` | Còn nhiều song song; thêm bộ xử lý có thể giảm thời gian gần tỷ lệ thuận trong mô hình lý tưởng |
| `P≈Π` | `W/P` và `S` cùng cỡ | Đang tiến gần giới hạn do đường găng |
| `P≫Π` | `S` chi phối | Có nhiều bộ xử lý hơn mức DAG có thể khai thác; thêm bộ xử lý ít hoặc không cải thiện speedup |

Nếu `P` nhỏ hơn nhiều so với `Π`, lượng công việc trên mỗi bộ xử lý vẫn lớn và DAG có thể giữ các bộ xử lý bận trong phần lớn thời gian. Khi `P` vượt `Π`, span đặt ra giới hạn chính.

Đây là phân tích theo mô hình lý tưởng. Trong máy thật, điểm mà hiệu năng bắt đầu bão hòa có thể xuất hiện sớm hơn vì giới hạn bộ nhớ, giao tiếp hoặc overhead lập lịch.

## 5. Hiệu suất và mức song song dư

Hiệu suất sử dụng bộ xử lý (efficiency) là:

\[
E(P)=\frac{Speedup(P)}{P}
\]

Từ giới hạn speedup:

\[
E(P)\leq\min\left(1,\frac{\Pi}{P}\right)
\]

Nếu `Π<P`, hiệu suất không thể vượt `Π/P`. Chẳng hạn, một DAG có `Π=16` chạy trên `64` bộ xử lý có hiệu suất lý tưởng tối đa `16/64=25%`, ngay cả khi scheduler hoàn hảo.

Tỷ số:

\[
\sigma=\frac{\Pi}{P}
\]

thường được dùng để mô tả *parallel slackness* (mức song song dư). Nếu `σ` lớn hơn `1`, DAG có nhiều mức song song hơn số bộ xử lý; điều đó tạo dư địa để scheduler cân bằng tải khi các nhánh có độ dài khác nhau. Nếu `σ` nhỏ hơn `1`, ngay cả lịch chạy lý tưởng cũng không thể giữ tất cả bộ xử lý bận trong toàn bộ thời gian.

Không có một ngưỡng slackness duy nhất phù hợp cho mọi scheduler và phần cứng. Mức dư cần thiết còn phụ thuộc kích thước tác vụ, độ lệch thời gian giữa các nhánh, overhead lấy tác vụ và chi phí đồng bộ.

## 6. Cận lập lịch và hiệu suất có thể kỳ vọng

Trong mô hình work-span với thao tác đơn vị, một lịch greedy cấp cho mỗi bộ xử lý rảnh một thao tác đã sẵn sàng có cận thời gian dạng:

\[
T_P\leq\frac{W}{P}+S
\]

Kết hợp với hai cận dưới:

\[
\max\left(\frac{W}{P},S\right)
\leq T_P\leq\frac{W}{P}+S
\]

Vì tổng của hai số không vượt quá hai lần số lớn hơn, lịch greedy có thời gian cùng bậc với cận tối ưu trong mô hình lý tưởng.

Từ cận trên, speedup của lịch này thỏa:

\[
Speedup(P)=\frac{W}{T_P}
\geq\frac{W}{W/P+S}
 =\frac{P}{1+P/\Pi}
\]

Do đó efficiency có cận dưới:

\[
\boxed{E(P)\geq\frac{1}{1+P/\Pi}}
\]

Đây là bảo đảm trong mô hình scheduler greedy và chi phí lý tưởng đã nêu. Nếu muốn hiệu suất ít nhất `η` với `0<η<1`, điều kiện đủ theo cận này là:

\[
\Pi\geq\frac{\eta}{1-\eta}P
\]

Ví dụ, để cận lý thuyết bảo đảm efficiency ít nhất `50%`, cần `Π≥P`; để đạt ít nhất `90%`, cần `Π≥9P`. Trên hệ thống thực, các hằng số overhead có thể làm yêu cầu slackness cao hơn.

## 7. Ví dụ 1: chuỗi phụ thuộc tuần tự

Xét thuật toán thực hiện `n` thao tác, mỗi thao tác cần kết quả của thao tác ngay trước:

```text
op1 → op2 → op3 → ... → op(n)
```

Tổng công việc và span đều bằng `n`:

\[
W=n,\qquad S=n
\]

Vì vậy:

\[
\Pi=\frac{W}{S}=1
\]

Trên `P` bộ xử lý, cận speedup là:

\[
Speedup(P)\leq\min(P,1)=1
\]

Thuật toán không có cơ hội song song trong DAG này. Thêm bộ xử lý không giúp giảm thời gian, trừ khi ta tìm được cách thiết kế lại thuật toán để loại bỏ hoặc rút ngắn phụ thuộc.

## 8. Ví dụ 2: reduction tổng theo cây cân bằng

Cho `n` phần tử và cần tính tổng. Với cây reduction cân bằng, mỗi tầng cộng các cặp độc lập rồi chuyển kết quả sang tầng tiếp theo.

Tổng số phép cộng là `n-1`, nên:

\[
W=n-1=\Theta(n)
\]

Chiều cao cây là `ceil(log₂ n)`, do đó:

\[
S=\lceil\log_2 n\rceil=\Theta(\log n)
\]

Mức song song khả dụng:

\[
\Pi=\frac{n-1}{\lceil\log_2 n\rceil}
 =\Theta\left(\frac{n}{\log n}\right)
\]

Khi `n` tăng, parallelism tăng gần tuyến tính, chỉ mất hệ số `log n`. Vì vậy, reduction theo cây có thể khai thác nhiều bộ xử lý hơn phép cộng tuần tự, trong khi vẫn giữ work tuyến tính.

## 9. Ví dụ số: một triệu phần tử trên 64 bộ xử lý

Giả sử `n=2²⁰=1,048,576` và thực hiện reduction theo cây cân bằng. Khi đó:

\[
W=n-1=1,048,575,\qquad S=20
\]

Mức song song khả dụng xấp xỉ:

\[
\Pi=\frac{1,048,575}{20}\approx52,428.75
\]

Với `P=64`:

\[
\frac WP\approx16,384,\qquad S=20
\]

Work law chi phối. Cận dưới thời gian là khoảng `16,384` đơn vị; cận greedy `W/P+S` xấp xỉ `16,404`. Trong mô hình lý tưởng, lịch có thể đạt speedup gần `64` và efficiency gần `100%`.

Nếu tăng lên `P=65,536`, ta có:

\[
\frac WP\approx16<S=20
\]

Span bắt đầu chi phối. Speedup không thể vượt `Π≈52,429`; vì vậy, dù tăng số bộ xử lý từ 64 lên hàng chục nghìn, mức tăng tốc không thể tiếp tục tỷ lệ thuận với `P`.

Các số trên chỉ minh họa mô hình work-span. Reduction thực tế còn bị giới hạn bởi băng thông đọc mảng, độ trễ đồng bộ và cách chia vùng dữ liệu.

## 10. W/S là trung bình, không phải độ rộng cực đại của DAG

Một DAG có thể có nhiều tác vụ sẵn sàng ở một thời điểm rồi chỉ còn một chuỗi phụ thuộc dài ở giai đoạn sau. `Π=W/S` lấy tổng work chia cho span, nên phản ánh mức song song trung bình trong lịch lý tưởng dài `S`.

Nó khác với **width** của DAG, tức số đỉnh lớn nhất trong một tập các thao tác đôi một không phụ thuộc theo quan hệ thứ tự. Width đo mức đồng thời cực đại tại một lát cắt thích hợp; `W/S` đo mức đồng thời trung bình theo tổng công việc và đường găng.

Ví dụ, một thuật toán có giai đoạn đầu gồm rất nhiều thao tác độc lập, sau đó là một chuỗi kết hợp dài. Giai đoạn đầu có thể dùng nhiều bộ xử lý, nhưng giai đoạn cuối chỉ có ít thao tác sẵn sàng. Width lớn không bảo đảm tốc độ cao xuyên suốt, và `W/S` cũng không cho biết chính xác số bộ xử lý bận tại từng thời điểm.

Vì vậy, khi thiết kế scheduler hoặc phân hoạch dữ liệu, có thể cần xem thêm cấu trúc DAG, độ rộng theo từng giai đoạn và phân phối kích thước tác vụ.

## 11. Tăng W hay giảm S để cải thiện Π?

Vì `Π=W/S`, có hai cách làm tỷ số tăng:

1. Tăng work trong khi giữ span tương đối ổn định.
2. Giảm span trong khi giữ work tương đối ổn định.

Nhưng mục tiêu thiết kế không đơn giản là làm `Π` lớn bằng mọi giá. Tăng work bằng cách thực hiện phép tính dư thừa có thể làm thuật toán tổng thể chậm hơn, dù có thêm cơ hội song song.

Ví dụ, một thuật toán có:

\[
W_1=1000,\quad S_1=100
\quad\Longrightarrow\quad\Pi_1=10
\]

Một biến thể sao chép công việc để mở nhiều nhánh có:

\[
W_2=4000,\quad S_2=20
\quad\Longrightarrow\quad\Pi_2=200
\]

Biến thể thứ hai có mức song song khả dụng lớn hơn, nhưng tổng work tăng bốn lần. Trên ít bộ xử lý, phần công việc bổ sung có thể làm nó chậm hơn. Chỉ khi giảm span đủ nhiều và có đủ tài nguyên, mức song song bổ sung mới có thể đáng giá.

Một thiết kế tốt thường hướng tới **work-efficient parallelism**: giữ `W` cùng bậc với thuật toán tuần tự tốt nhất và giảm `S` để tăng `W/S`.

## 12. Độ hạt tác vụ và slackness trong triển khai

Một DAG lý thuyết có thể chứa hàng triệu thao tác độc lập. Nhưng nếu mỗi thao tác chỉ làm vài phép cộng, chi phí tạo task, đưa task vào hàng đợi và đồng bộ có thể lớn hơn chính công việc.

**Độ hạt (granularity)** mô tả kích thước công việc trong mỗi task:

- Task quá nhỏ: scheduler phải quản lý quá nhiều task; overhead tăng.
- Task quá lớn: số task ít, khó cân bằng tải; một số bộ xử lý có thể rảnh trong khi task dài vẫn chạy.
- Task vừa phải: đủ lớn để amortize overhead nhưng đủ nhiều để phân phối cho các bộ xử lý.

Parallel slackness giúp scheduler có nhiều task sẵn sàng hơn số bộ xử lý, từ đó có lựa chọn khi một task bị chậm hoặc nhánh khác kết thúc sớm. Tuy nhiên, tăng số task bằng cách chia quá nhỏ không miễn phí. Cần cân bằng giữa số task, kích thước task và overhead.

Trong một hệ thống thực tế, có thể gộp nhiều thao tác nhỏ thành một chunk. Khi đó số task giảm, work thuật toán gần như không đổi, nhưng DAG và chi phí lập lịch thực tế được cải thiện.

## 13. Khi W/S lớn nhưng speedup thực tế vẫn thấp

Mức song song khả dụng cao là điều kiện cần để khai thác nhiều bộ xử lý, nhưng chưa đủ để bảo đảm hiệu năng. Những nút thắt phổ biến:

- **Băng thông bộ nhớ:** nhiều lõi cùng đọc dữ liệu có thể bão hòa kênh nhớ.
- **Độ trễ truy cập:** tác vụ phụ thuộc vào dữ liệu ở cache miss hoặc bộ nhớ xa phải chờ.
- **Giao tiếp:** trao đổi dữ liệu giữa các lõi hoặc máy có thể chi phối thời gian.
- **Đồng bộ:** barrier, lock và atomic operation tạo điểm chờ chung.
- **False sharing:** các lõi cập nhật các biến khác nhau nhưng cùng cache line, gây invalidation.
- **Mất cân bằng tải:** task có kích thước không đồng đều làm một số lõi hết việc sớm.
- **Work inflation:** phiên bản song song thực hiện nhiều công việc hơn phiên bản tuần tự.
- **Giới hạn công suất và nhiệt:** tần số CPU có thể giảm khi nhiều lõi hoạt động đồng thời.

Trong mô hình mở rộng, các chi phí này có thể được thêm thành các đỉnh/trọng số hoặc mô hình giao tiếp riêng. Nếu bỏ qua chúng, `W/S` chỉ mô tả tiềm năng song song của thuật toán, không phải speedup thực đo.

## 14. Liên hệ với định luật Amdahl

Nếu một phần `s` của work phải thực hiện tuần tự trên một đường phụ thuộc, span có ít nhất `sW` đơn vị công việc. Khi đó:

\[
S\geq sW
\quad\Longrightarrow\quad
\Pi=\frac WS\leq\frac1s
\]

Giới hạn speedup theo span trở thành:

\[
Speedup(P)\leq\frac1s
\]

Đây là cách nhìn DAG của giới hạn Amdahl: phần tuần tự tạo ra một đường găng không thể rút ngắn bằng cách thêm bộ xử lý. Tuy nhiên, `S` có thể lớn hơn riêng phần tuần tự tường minh vì các phụ thuộc có thể trải dài qua nhiều giai đoạn và nhánh của thuật toán.

## 15. Quy trình ước lượng mức song song khả dụng

Khi phân tích một thuật toán, hãy làm theo các bước:

1. **Xây dựng DAG:** xác định thao tác và mọi phụ thuộc dữ liệu/điều khiển.
2. **Tính work `W`:** cộng chi phí tất cả thao tác, không bỏ các nhánh chạy đồng thời.
3. **Tính span `S`:** tìm đường phụ thuộc có tổng chi phí lớn nhất; tại nhánh song song, lấy nhánh dài nhất rồi cộng chi phí kết hợp.
4. **Tính `Π=W/S`:** ghi rõ đây là mức song song trung bình trong mô hình đã chọn.
5. **So sánh với `P`:** xem `P` nhỏ hơn, xấp xỉ hay lớn hơn `Π`.
6. **Ước lượng giới hạn speedup:** dùng `min(P,Π)` làm cận trên.
7. **Ước lượng thời gian lý tưởng:** dùng cận dưới `max(W/P,S)` và cận lịch phù hợp như `W/P+S` trong mô hình greedy.
8. **Kiểm tra work-efficiency:** so sánh work của phiên bản song song với thuật toán tuần tự tốt nhất.
9. **Kiểm tra granularity và slackness:** xác định có đủ task hữu ích để giữ bộ xử lý bận mà không tạo quá nhiều overhead hay không.
10. **Bổ sung chi phí hệ thống:** tính đồng bộ, giao tiếp, bộ nhớ và mất cân bằng tải trước khi dự báo hiệu năng thật.

Với hai nhánh độc lập `A` và `B`, sau đó là thao tác `C` phụ thuộc cả hai:

\[
W=W_A+W_B+W_C
\]

\[
S=\max(S_A,S_B)+S_C
\]

Từ đó tính `Π`. Nếu cộng `S_A+S_B` thay vì lấy max, ta đã giả định hai nhánh chạy tuần tự và đánh giá thấp mức song song của DAG.

## 16. Những lỗi thường gặp

- **Coi `W/S` là số bộ xử lý đang chạy:** đây là mức song song trung bình lý tưởng, không phải mức sử dụng tức thời.
- **Coi `W/S` là bảo đảm speedup đạt được:** nó là cận trên speedup; scheduler và overhead quyết định mức thực tế.
- **Bỏ qua span:** work lớn không có nghĩa có thể chia đều cho nhiều bộ xử lý.
- **Cộng span của các nhánh độc lập:** span lấy đường dài nhất, còn work cộng mọi nhánh.
- **Nghĩ rằng tăng `P` luôn tăng speedup tuyến tính:** khi `P` vượt `Π`, span giới hạn speedup.
- **Nhầm width với average parallelism:** width đo mức đồng thời cực đại; `W/S` đo trung bình theo work và span.
- **Tăng `Π` bằng cách làm thêm work mà không đánh giá chi phí:** parallelism cao hơn có thể đi kèm tổng công việc lớn hơn.
- **Bỏ qua độ hạt:** task quá nhỏ làm overhead scheduler chi phối.
- **Cho rằng slackness có một ngưỡng cố định cho mọi hệ thống:** nhu cầu task dư phụ thuộc scheduler, độ lệch task và phần cứng.
- **Bỏ qua băng thông, đồng bộ và giao tiếp:** DAG có thể song song tốt nhưng máy thật vẫn bão hòa sớm.
- **So sánh speedup với hai phiên bản có work khác nhau mà không nêu baseline:** cần nói rõ `T₁` là chạy tuần tự cùng DAG hay thuật toán tuần tự tốt nhất.

Mức song song khả dụng `Π=W/S` mô tả lượng công việc trung bình mà DAG có thể thực hiện đồng thời trong mô hình lý tưởng. Nó giới hạn speedup bởi `min(P,Π)` và giúp xác định vùng mà thêm bộ xử lý còn có ích. Để đạt hiệu suất cao, thuật toán cần đủ slackness so với `P`, task có độ hạt phù hợp và work gần với lời giải tuần tự tốt nhất. Khi triển khai, phải tính thêm chi phí bộ nhớ, đồng bộ, giao tiếp và cân bằng tải; nếu không, tỷ số `W/S` chỉ phản ánh tiềm năng lý thuyết chứ không phải hiệu năng thực tế.

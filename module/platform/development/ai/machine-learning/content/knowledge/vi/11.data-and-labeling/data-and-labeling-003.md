# Xác định nhãn theo đúng thời điểm thông tin có thể biết

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thời điểm dự đoán**, **thời điểm sự kiện xảy ra**, **thời điểm hệ thống biết sự kiện**, **khoảng thời gian quan sát nhãn** và **thời điểm nhãn đủ điều kiện sử dụng**.
2. Định nghĩa nhãn phân loại hoặc giá trị mục tiêu với **đối tượng, mốc thời gian, cửa sổ quan sát, tiêu chuẩn xảy ra sự kiện và ngoại lệ** rõ ràng.
3. Dựng đặc trưng theo nguyên tắc **as-of**: ở thời điểm dự đoán chỉ sử dụng thông tin thực sự có sẵn khi đó.
4. Tránh **rò rỉ dữ liệu từ tương lai (target/data leakage)**, gán nhãn sớm khi chưa đủ quan sát, nhầm dữ liệu thiếu với nhãn âm tính và bỏ qua dữ liệu đến muộn.
5. Xử lý các trạng thái **nhãn dương, nhãn âm, chưa đủ thời gian, không quan sát được, ngoài tập mục tiêu và bị kiểm duyệt (censored)**.
6. Thiết kế tập train/validation/test theo thời gian và kiểm tra chất lượng quy trình gán nhãn trước khi huấn luyện mô hình học máy.

Bài thuộc chương **Dữ liệu và gán nhãn** của module **AI_MACHINE_LEARNING**. Trong module này, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, rồi chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Nếu nhãn được định nghĩa sai mốc thời gian, toàn bộ quy trình phía sau có thể cho điểm số đẹp nhưng **không thể tái lập khi triển khai**.

## 1. Tại sao “đúng nhãn” còn phải “đúng thời điểm”?

Giả sử nền tảng học trực tuyến muốn dự đoán học viên nào **không có hoạt động học tập trong 7 ngày tiếp theo**, để đội hỗ trợ chủ động liên hệ.

Khi truy vấn dữ liệu lịch sử hôm nay, bảng dữ liệu có thể chứa mọi thứ đã xảy ra: điểm bài kiểm tra tuần sau, trạng thái khóa học cập nhật sau đó, số lần truy cập trong 7 ngày tương lai. Nếu đưa các trường này vào đặc trưng cho dự đoán ở tuần trước, mô hình sẽ được “nhìn trước đáp án”.

Ở chiều ngược lại, nếu gán nhãn cho một người ngay sau 2 ngày không truy cập rằng người đó sẽ **không học trong 7 ngày**, ta chưa có đủ thông tin. Ngày thứ ba họ có thể quay lại. Vì vậy có hai ranh giới khác nhau:

- **Ranh giới đặc trưng:** tại mốc \(t\), được phép biết những gì?
- **Ranh giới nhãn:** phải quan sát đến khi nào mới có thể kết luận biến cố mục tiêu thực sự đã xảy ra hoặc không xảy ra?

Một mẫu huấn luyện thường được biểu diễn:

\[
(\text{entity},t,X_t,y_{t,H}),
\]

trong đó:

- `entity` là đối tượng: học viên, đơn hàng, thiết bị hoặc phiếu hỗ trợ;
- \(t\) là thời điểm hệ thống cần đưa ra dự đoán;
- \(X_t\) là đặc trưng có thể biết tại \(t\);
- \(H\) là **horizon** — độ dài khoảng thời gian dự báo;
- \(y_{t,H}\) là kết quả tương lai, chỉ xác định sau khi đã quan sát được khoảng cần thiết.

**Nhãn được biết sau không phải lỗi.** Đây chính là bản chất học có giám sát đối với bài toán dự đoán tương lai. Lỗi xuất hiện khi thông tin chỉ biết sau \(t\) được sử dụng để tạo **đặc trưng tại \(t\)**, hoặc khi nhãn chưa đủ cơ sở vẫn bị ép thành 0/1.

## 2. Năm loại thời điểm cần phân biệt

Các hệ thống dữ liệu thực tế có thể lưu nhiều mốc thời gian cho cùng một bản ghi.

| Khái niệm | Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|---|
| **Prediction time / cutoff** | \(t\) | Lúc mô hình phải ra quyết định | 00:00 UTC ngày 03/11/2026 |
| **Event time** | \(e\) | Lúc hành vi thực sự xảy ra | Học viên mở bài lúc 23:00 ngày 09/11 |
| **Available/known time** | \(a\) | Lúc hệ thống dự đoán có thể **truy cập** và dùng bản ghi | Log về kho lúc 05:00 ngày 11/11 |
| **Outcome window** | \([t,t+H)\) | Khoảng sự kiện dùng để xác định nhãn | 7 ngày tính từ \(t\) |
| **Label-ready time** | \(r\) | Mốc sớm nhất đủ điều kiện khẳng định nhãn, sau cửa sổ và trễ dữ liệu | Có thể là ngày 12/11 nếu dữ liệu hoàn chỉnh |

Khi nguồn dữ liệu có nhiều tầng (ứng dụng → hàng đợi → kho dữ liệu → bảng đặc trưng), **`available_at` phải phản ánh lúc thông tin có thể dùng tại nơi dự đoán**, không chỉ lúc API nguồn hoặc máy chủ đầu tiên nhận sự kiện.

### 2.1. Event time khác processing/availability time

Một sự kiện có thể xảy ra trước thời điểm dự đoán nhưng được hệ thống ghi nhận **sau** thời điểm dự đoán:

~~~text
31/10 14:00 UTC          03/11 00:00 UTC        04/11 09:00 UTC
Sự kiện học diễn ra  ──→ Mốc dự đoán t      ──→ Log mới sẵn sàng
        e < t                                      a > t
~~~

Sự kiện này có `event_time < t` nhưng **không hợp lệ làm đặc trưng tại \(t\)** vì `available_at > t`. Một truy vấn nhìn lại lịch sử chỉ lọc theo `event_time` sẽ vô tình dùng cả dữ liệu đến muộn.

**Điều kiện tối thiểu cho đặc trưng từ một sự kiện:**

\[
\boxed{\text{event\_time}<t
\quad\land\quad
\text{available\_at}\le t.}
\]

Trong mô hình mà dự đoán được đưa ra **ngay tại thời khắc \(t\)**, sự kiện xảy ra đúng \(t\) thường chưa có để sử dụng; vì vậy ở ví dụ này quy ước ranh giới quá khứ là **`< t`**. Nếu sản phẩm dùng một quy ước khác như “sau khi xử lý toàn bộ dữ liệu của ngày \(t\)”, phải định nghĩa cutoff là cuối ngày ấy và áp dụng nhất quán.

### 2.2. Vì sao cần dùng mốc thời gian có múi giờ?

“Ngày 03/11” tại Việt Nam không đồng nghĩa với “ngày 03/11” UTC. Việc chuyển sai múi giờ có thể đưa một sự kiện từ ngày dự báo tương lai vào ngày quá khứ.

Quy ước của bài: mọi mốc minh họa dùng **UTC** và khoảng nửa mở \([t,t+H)\). Nếu giao diện nghiệp vụ hoạt động theo giờ Việt Nam, hãy chuyển thời điểm theo múi giờ `Asia/Ho_Chi_Minh` một cách tường minh trước khi xây cửa sổ ngày; lưu trữ dưới dạng timestamp có timezone để tránh so sánh sai.

## 3. Định nghĩa một nhãn hoàn chỉnh bằng hợp đồng dữ liệu

Ta dùng một bài toán cụ thể:

> Tại 00:00 UTC mỗi ngày \(t\), dự đoán với **học viên còn đăng ký khóa và chưa hoàn thành khóa theo thông tin có thể biết tại \(t\)**, liệu người đó có **không phát sinh hoạt động học tập có ý nghĩa** trong đúng **7 ngày tiếp theo** hay không.

Định nghĩa nhãn khi một người học đủ điều kiện và có thể quan sát đầy đủ:

\[
y_{u,t}=
\begin{cases}
1, & \text{không có hoạt động học tập hợp lệ trong }[t,t+7\text{ ngày}),\\
0, & \text{có ít nhất một hoạt động học tập hợp lệ trong khoảng đó}.
\end{cases}
\]

Mô hình phải trả dự đoán tại \(t\); **không** được chờ 7 ngày rồi mới dùng kết quả ấy làm đầu vào dự đoán.

### 3.1. Hợp đồng nhãn cần ghi rõ

| Thành phần | Quy định minh họa |
|---|---|
| Đơn vị quan sát (*grain*) | Một cặp `(student_id, prediction_time)` |
| Tập đủ điều kiện | Học viên đang đăng ký và **chưa hoàn thành** tại \(t\), theo thông tin sẵn có |
| Cutoff đặc trưng | Tất cả nguồn dùng làm đặc trưng phải sẵn có trước hoặc tại \(t\) |
| Horizon | \(H=7\) ngày, dùng \([t,t+H)\) |
| Sự kiện học có ý nghĩa | Ví dụ hoàn thành bài, nộp bài, hoặc xem nội dung có sự kiện học hợp lệ; loại truy cập do bot/tải trang kỹ thuật |
| Nhãn dương \(y=1\) | Không quan sát bất kỳ sự kiện học có ý nghĩa nào trong cửa sổ, **sau khi xác nhận dữ liệu đầy đủ** |
| Nhãn âm \(y=0\) | Có ít nhất một sự kiện học hợp lệ trong cửa sổ |
| Hoàn thành/rời khóa giữa chừng | Theo quy định minh họa: **censored**, không ép thành “bỏ học” |
| Thời điểm sẵn sàng nhãn | Kết thúc cửa sổ cộng thời gian đợi dữ liệu; chỉ dùng nếu nguồn dữ liệu được xác nhận đầy đủ |
| Đích sử dụng | Sàng lọc trường hợp cần xem xét hỗ trợ, không khẳng định “bỏ học vĩnh viễn” |

**“Hoạt động học tập có ý nghĩa” phải được định nghĩa trước khi xem kết quả.** Nếu đội sản phẩm thay đổi định nghĩa sau khi thấy chỉ số kém, toàn bộ bộ nhãn và phép so sánh cần được xây lại theo quy tắc mới.

### 3.2. Phân biệt không hoạt động, bỏ học và hủy đăng ký

Ba sự kiện sau có thể liên quan nhưng **không đồng nghĩa**:

- **Không hoạt động 7 ngày:** không thấy sự kiện học trong một cửa sổ xác định.
- **Bỏ học:** trạng thái nghiệp vụ thường cần một quy tắc riêng, có thể đòi hỏi 30 ngày không hoạt động hoặc xác nhận của người học.
- **Hủy đăng ký:** một sự kiện hành chính có timestamp riêng.

Nếu muốn dự đoán “bỏ học chính thức trong 30 ngày”, phải đổi **nhãn, tập đủ điều kiện, horizon và thời gian cần đợi**; không chỉ đổi tên cột từ `inactive_next_7d` thành `dropout`.

## 4. Ví dụ dòng thời gian với dữ liệu đến muộn

Ta chọn:

\[
\begin{aligned}
t &=\text{03/11/2026 00:00 UTC},\\
H &=7\ \text{ngày},\\
q &=t+H=\text{10/11/2026 00:00 UTC},\\
L &=48\ \text{giờ},\\
r &=q+L=\text{12/11/2026 00:00 UTC}.
\end{aligned}
\]

Kết quả được xác định từ các sự kiện trong **\([t,q)\)**; tức từ 00:00 ngày 03/11 đến **trước** 00:00 ngày 10/11. Một hoạt động xảy ra đúng `q` thuộc cửa sổ **sau**, không thuộc nhãn hiện tại.

### 4.1. Cùng một dữ liệu nhưng có ba thời điểm khác nhau

| Học viên | Sự kiện liên quan | Event time (UTC) | Available time (UTC) | Ý nghĩa |
|---|---|---|---|---|
| A | Hoàn thành một bài | 05/11 10:00 | 05/11 10:10 | Có hoạt động trong cửa sổ, nhãn 0 |
| B | Không thấy sự kiện học trong cửa sổ | — | — | Có thể là nhãn 1 **nếu log đầy đủ** |
| C | Mở một bài trước cutoff | 31/10 14:00 | 04/11 09:00 | **Không được** dùng làm đặc trưng tại 03/11 |
| C | Hoàn thành bài trong cửa sổ | 09/11 23:00 | 11/11 05:00 | Log đến muộn nhưng **trước** label-ready, nhãn 0 |
| D | Hoàn thành bài trong cửa sổ | 08/11 13:00 | 13/11 10:00 | Đến **sau** label-ready giả định; có nguy cơ gán nhãn sai |
| E | Khóa đã hoàn thành từ trước cutoff | 02/11 | 02/11 | Không nằm trong tập dự đoán |
| F | Hoàn thành khóa trong cửa sổ | 06/11 | 06/11 | Theo quy ước bài, mẫu bị **censored** |

Bảng trên là **dữ liệu học tập giả định**, không phản ánh người học hoặc sự kiện có thật.

Kết luận theo hợp đồng:

- **A:** \(y=0\), có hoạt động hợp lệ trong \([t,q)\).
- **B:** \(y=1\) **chỉ khi** hệ thống xác nhận mọi nguồn cần thiết đã cập nhật đủ và theo dõi không bị gián đoạn.
- **C:** \(y=0\); sự kiện trước cutoff nhưng **đến sau cutoff** không được thêm hồi tố vào đặc trưng tại \(t\).
- **D:** tại \(r\), không thể tin rằng “không thấy log nghĩa là không hoạt động” nếu nguồn chưa đầy đủ. Cần `UNKNOWN` hoặc chờ bổ sung; khi log ngày 13/11 xuất hiện, nhãn thực tế trong cửa sổ là 0.
- **E:** `INELIGIBLE`, vì đã hoàn thành khóa trước cutoff.
- **F:** `CENSORED` theo định nghĩa yêu cầu học viên có cơ hội hoạt động đủ 7 ngày; việc hoàn thành khóa giữa chừng là một **biến cố cạnh tranh** chứ không tự động là “bỏ học”.

### 4.2. Label-ready là điều kiện cần, chưa phải điều kiện đủ

Công thức đơn giản thường dùng:

\[
r=t+H+L.
\]

Nhưng \(L\) là **độ trễ dữ liệu được giả định/đảm bảo**, không phải phép màu khiến mọi bản ghi đều có mặt đúng hạn. Nếu nguồn ghi log có thể trễ hơn 48 giờ hoặc mất dữ liệu, đến \(r\) vẫn chưa thể chắc chắn nhãn dương.

Trong một hệ thống có watermark, mốc xác nhận độ đầy đủ cần đạt:

\[
\text{watermark của nguồn nhãn}\ \ge q,
\]

nghĩa là nguồn có đủ bằng chứng xử lý các sự kiện với event time trước \(q\), theo **cam kết và cơ chế kiểm tra của nguồn đó**. Một watermark chỉ ước lượng chứ không bảo đảm tuyệt đối cần được mô tả kèm rủi ro bản ghi cực muộn, quy tắc sửa nhãn và giám sát.

**Ghi nhớ:** có **bằng chứng đã hoạt động** thì thường đủ để gán nhãn không hoạt động \(y=0\) cho mẫu đang đủ điều kiện; nhưng để gán \(y=1\) từ việc **không thấy sự kiện**, cần bằng chứng mạnh hơn rằng nguồn dữ liệu đã đầy đủ.

## 5. Phân biệt đặc trưng “nhìn lại” và đặc trưng thực sự biết tại \(t\)

Trong hệ thống ngoại tuyến, ta dễ vô tình viết:

~~~sql
-- SAI cho dự đoán tại t nếu bảng đã được backfill sau t:
SELECT student_id, MAX(event_time) AS last_activity
FROM historical_events
WHERE event_time < :prediction_time
GROUP BY student_id;
~~~

Lỗi không nằm ở `MAX`, mà ở việc truy vấn nhìn toàn bộ lịch sử **đã được bổ sung về sau**, gồm sự kiện có `available_at > :prediction_time`.

Một mẫu truy vấn đúng **về nguyên tắc**:

~~~sql
-- MINH HỌA: cần thay bảng/cột theo schema thực tế.
SELECT
    student_id,
    MAX(event_time) AS last_visible_activity_time
FROM learning_events
WHERE event_time < :prediction_time
  AND available_at <= :prediction_time
  AND is_meaningful = TRUE
GROUP BY student_id;
~~~

Cần kiểm tra thêm các thông tin về nguồn và tính đầy đủ. Nếu bảng bị ghi đè mà **không lưu phiên bản hoặc lịch sử sẵn có**, lọc một cột `available_at` tự tạo về sau có thể **không tái dựng được** chính xác dữ liệu mà hệ thống từng thấy. Giải pháp là lưu nhật ký bất biến, bản snapshot, hoặc cơ chế truy vấn **point-in-time / time travel** được quản lý rõ.

### 5.1. Ba loại timestamp thường bị nhầm

| Cột | Định nghĩa | Có đủ để chống leakage không? |
|---|---|---|
| `event_time` | Thời điểm sự kiện diễn ra | **Không**, vì sự kiện có thể đến muộn |
| `ingested_at` | Thời điểm một tầng lưu trữ nhận sự kiện | **Chưa chắc**, vì dữ liệu còn qua ETL/phê duyệt trước khi dùng |
| `feature_available_at` | Thời điểm đặc trưng có thể được dùng tại hệ thống dự đoán | **Cần thiết** để bảo đảm phép dựng as-of; phải được ghi đáng tin |

**Ví dụ:** điểm thi chấm xong lúc 08:00, được import vào kho lúc 09:00, nhưng chỉ công bố cho hệ thống tư vấn lúc 16:00. Nếu dự đoán lúc 12:00, thời điểm có thể biết đối với hệ thống ấy là **16:00**, không phải 08:00 hay 09:00.

### 5.2. Dữ liệu từ nguồn có hiệu lực theo thời gian

Một hồ sơ đăng ký có thể có **hiệu lực nghiệp vụ** từ ngày 01/11 nhưng chỉ được **ghi nhận** vào ngày 05/11. Với dự đoán ngày 03/11, hệ thống không thể sử dụng hồ sơ được biết sau đó.

Đây là lý do nhiều nền tảng dữ liệu cần phân biệt:

- **Valid time:** khoảng thời gian sự thật nghiệp vụ có hiệu lực.
- **Transaction/knowledge time:** khi hệ thống biết và lưu sự thật ấy.

Để tái dựng chính xác một quyết định lịch sử, đôi khi cần truy vấn **bitemporal**: trạng thái có hiệu lực tại \(t\) **và** đã được biết tại \(t\).

## 6. Không ép mọi mẫu thành nhãn 0 hoặc 1

Để có dữ liệu huấn luyện đáng tin, cần phân biệt **nội dung nhãn** với **trạng thái gán nhãn**.

| Trạng thái | Khi nào dùng | Được đưa thẳng vào train nhị phân không? |
|---|---|---|
| `POSITIVE` / \(y=1\) | Hết horizon, không có sự kiện mục tiêu và dữ liệu xác nhận đầy đủ | Có, nếu phù hợp quần thể |
| `NEGATIVE` / \(y=0\) | Có sự kiện học hợp lệ trong cửa sổ, đủ tiêu chuẩn | Có, nếu phù hợp quần thể |
| `PENDING` | Chưa kết thúc cửa sổ hoặc chưa đến thời gian nhãn có thể dùng | **Không** |
| `UNKNOWN` | Dữ liệu thiếu, nguồn chưa đủ độ bao phủ, mâu thuẫn không giải quyết được | **Không** |
| `INELIGIBLE` | Đối tượng không thuộc tập cần dự đoán tại cutoff | **Không** |
| `CENSORED` | Không quan sát đủ thời gian vì kết thúc khóa, mất theo dõi hoặc biến cố cạnh tranh theo hợp đồng | **Không** theo nhãn nhị phân này; có thể dùng trong mô hình sống sót |

Một hồ sơ không có log do **lỗi hệ thống** không đồng nghĩa người học **không hoạt động**. Việc đưa các mẫu bị mất theo dõi vào lớp 1 sẽ làm sai nhãn và có thể tạo thiên lệch theo thiết bị, khu vực hoặc loại khóa học.

### 6.1. Quy tắc ưu tiên các tình huống

Để tránh kết quả mâu thuẫn:

1. Xác định tập đủ điều kiện tại \(t\) bằng **thông tin có sẵn tại \(t\)**.
2. Nếu không đủ điều kiện, đánh dấu `INELIGIBLE`.
3. Nếu cửa sổ chưa đủ thời gian, đánh dấu `PENDING`.
4. Kiểm tra biến cố cạnh tranh/censoring theo định nghĩa nhãn và tình trạng nguồn.
5. Nếu thông tin cần thiết không đáng tin hoặc chưa đủ, đánh dấu `UNKNOWN`.
6. Chỉ sau đó phân lớp 0 hoặc 1 theo sự kiện trong cửa sổ.

Quy tắc 4–6 có thể thay đổi theo **estimand** (đại lượng cần dự báo). Ví dụ, nếu mục tiêu thực sự là “có ít nhất một hoạt động trước khi hoàn thành khóa”, cách xử lý một người vừa hoạt động vừa hoàn thành khác với mục tiêu “duy trì hoạt động trọn 7 ngày”. Phải xác định chính xác **biến cố nào được ưu tiên** khi hai sự kiện cùng xảy ra.

### 6.2. Hậu quả của censoring

Nếu loại mọi học viên hoàn thành khóa giữa cửa sổ, tập train có thể thiên về những người tiếp tục đăng ký, làm thay đổi quần thể được học. Vì vậy ngoài chỉ số mô hình cần báo cáo:

- Tỷ lệ mẫu bị censored theo thời gian và nhóm người học.
- Nguyên nhân censoring: hoàn thành khóa, hết quyền truy cập, mất log.
- Liệu censoring có liên quan tới khả năng xảy ra biến cố mục tiêu hay không.

Với những bài toán phù hợp, có thể chuyển sang **survival/time-to-event analysis** hoặc mô hình có **competing risks** thay vì ép biến cố chưa quan sát đầy đủ thành nhãn nhị phân. Việc loại censored là quy tắc minh họa ở đây, không phải cách xử lý tối ưu cho mọi dự án.

## 7. Những kiểu rò rỉ dữ liệu liên quan đến nhãn

**Target leakage** là tình huống mô hình nhận thông tin mà tại thời điểm dự đoán thực tế nó chưa thể có, hoặc nhận một biến là hậu quả/đại diện trực tiếp của biến mục tiêu.

### 7.1. Rò rỉ từ sự kiện trong cửa sổ tương lai

Ví dụ dùng `visits_next_7_days` để dự đoán `inactive_next_7d`. Đây gần như chính là nhãn được viết lại. Mô hình có thể đạt chỉ số gần hoàn hảo nhưng không thể dùng lúc \(t\).

### 7.2. Rò rỉ do dữ liệu lịch sử đến muộn

Trường `last_seen_at` hiện nay có thể bao gồm bản ghi backfill; dù `last_seen_at < t`, hệ thống **không biết** giá trị này tại \(t\). Muốn chống lỗi phải kiểm tra thêm **thời điểm khả dụng**.

### 7.3. Rò rỉ từ trạng thái được cập nhật hậu nghiệm

Các cột như:

- `dropout_reason` do nhân viên điền sau khi gọi điện;
- `final_course_status` được xác nhận sau horizon;
- `number_of_support_calls_after_t`;
- `resolved_at` của phiếu hỗ trợ;
- nhãn tạo từ kết quả của chính mô hình hoặc chiến dịch can thiệp;

đều có nguy cơ mang thông tin tương lai. Cần phân tích cụ thể mốc được biết của từng cột, không chỉ nhìn tên.

### 7.4. Leakage do tiền xử lý hoặc tách tập

Ngay cả khi nhãn và đặc trưng đúng thời gian, còn có thể rò rỉ nếu:

- Tính trung bình, độ lệch chuẩn, từ vựng, phép điền thiếu bằng **toàn bộ train + validation + test**.
- Thực hiện lựa chọn đặc trưng, chọn ngưỡng hoặc chọn mô hình dựa trên **test**.
- Đưa bản sao gần giống hoặc các cửa sổ quan sát chồng lấn vào các tập theo cách giúp mô hình nhìn thấy tương lai của chính đối tượng.
- Tạo đặc trưng tổng hợp “tỷ lệ người học bỏ học theo khóa” bằng nhãn của các mẫu validation/test chưa được biết tại cutoff.

Đặc trưng tổng hợp theo nhãn (`target encoding`) chỉ an toàn khi được tính bằng dữ liệu **đã có nhãn và đã đủ điều kiện biết tại thời điểm sử dụng**. Với train thường cần chiến lược **out-of-fold hoặc theo thời gian** để không dùng nhãn của chính dòng cần mã hóa.

### 7.5. Leakage từ can thiệp sau dự đoán

Nếu đội hỗ trợ liên hệ những người mô hình dự báo có nguy cơ, hành vi 7 ngày sau có thể **thay đổi vì can thiệp**. Nhãn quan sát được sau can thiệp không còn giống kết quả sẽ xảy ra **nếu không can thiệp**.

Vì vậy cần phân biệt:

- **Dự báo hành vi dưới quy trình hiện tại:** outcome quan sát trong vận hành thực tế.
- **Dự báo rủi ro nếu không có can thiệp:** outcome phản thực tế, không thể suy ra đơn giản từ dữ liệu đã bị chính sách can thiệp chi phối.

Nếu mục tiêu ra quyết định là chọn ai **được lợi nhất từ việc hỗ trợ**, đó có thể là bài toán **uplift/causal inference**, khác với chỉ dự đoán xác suất không hoạt động.

## 8. Xây dữ liệu nhãn bằng một quy trình có kiểm chứng

Một pipeline gán nhãn đáng tin không chỉ là lệnh `CASE WHEN COUNT(*)=0 THEN 1 ELSE 0`.

~~~mermaid
flowchart TD
    A["Chọn học viên và cutoff t"] --> B["Kiểm tra đủ điều kiện tại t"]
    B --> C["Tạo đặc trưng as-of tại t"]
    B --> D["Đợi cửa sổ [t,t+H) kết thúc"]
    D --> E["Xác nhận nguồn dữ liệu và watermark"]
    E --> F{"Nhãn đã quan sát đầy đủ?"}
    F -- "Chưa" --> G["PENDING / UNKNOWN / CENSORED"]
    F -- "Có" --> H["Gán 0/1 theo chính sách nhãn"]
    C --> I["Ghép theo (student_id, t)"]
    H --> I
    I --> J["Chạy QA, lưu phiên bản và lineage"]
    J --> K["Dùng cho train/validation/test phù hợp"]
~~~

### 8.1. Một hợp đồng đầu ra nên có gì?

| Trường | Ý nghĩa |
|---|---|
| `student_id` | Khóa đối tượng, có quy định quản lý định danh |
| `prediction_time` | Mốc dự đoán chính xác có múi giờ |
| `horizon_end` | Kết thúc cửa sổ kết quả, không bao gồm điểm cuối |
| `feature_asof_time` | Mốc chốt các nguồn đặc trưng |
| `label_status` | POSITIVE, NEGATIVE, PENDING, UNKNOWN, INELIGIBLE, CENSORED |
| `label_value` | 1/0 **chỉ khi** trạng thái được xác nhận |
| `label_ready_at` | Mốc đánh giá đủ thời gian/độ trễ |
| `observability_watermark` | Bằng chứng dữ liệu nguồn đã đầy đủ tới mốc cần thiết |
| `label_definition_version` | Phiên bản định nghĩa và ngoại lệ |
| `source_snapshot_id` | Phiên bản dữ liệu hoặc mã lô để tái lập |
| `created_at` / `revised_at` | Thời điểm gán nhãn và khi có sửa đổi |

Không nhất thiết mọi hệ thống có các tên cột này, nhưng các **thông tin tương ứng** phải được truy vết để tái lập một tập nhãn lịch sử và giải thích khi vì sao nhãn thay đổi.

### 8.2. Một nhãn 0/1 tốt phải có nguồn giải thích

Với \(y=0\), nên lưu ít nhất một bằng chứng như `first_meaningful_activity_at` nằm trong cửa sổ. Với \(y=1\), nên lưu mã hoặc phiên bản **bằng chứng về độ đầy đủ log**. “Không thấy dữ liệu trong bảng” là một quan sát; “người học chắc chắn không hoạt động” là một kết luận mạnh hơn.

### 8.3. Chính sách sửa nhãn khi dữ liệu đến muộn

Khi bản ghi ngày 08/11 của học viên D chỉ xuất hiện ngày 13/11:

1. Xác định bản ghi có event time nằm trong cửa sổ của mẫu nào.
2. Nếu nhãn cũ là `UNKNOWN`, có thể chuyển sang \(y=0\) sau khi xác minh.
3. Nếu nhãn cũ đã là \(y=1\), ghi nhận đây là **sửa nhãn**, không âm thầm ghi đè mà mất lịch sử.
4. Đánh giá mức ảnh hưởng đến các tập train đã phát hành; lưu phiên bản mới và chạy lại các thước đo cần thiết.

Một nhãn đã công bố cho tập test bất biến cần được quản lý theo quy trình phiên bản/đính chính. Không được lén sửa test rồi tiếp tục báo hai kết quả trước–sau như thể dùng cùng một bộ dữ liệu.

## 9. Mã Python minh họa dựng đặc trưng as-of và nhãn

Đoạn mã chỉ sử dụng thư viện chuẩn Python và dữ liệu **giả định trong bài**. Nó thể hiện sự khác biệt giữa `event_at` và `available_at`, kiểm soát eligibility, censoring và trạng thái quan sát. Đây là mã học tập, không phải pipeline vận hành hoàn chỉnh.

### 9.1. Chuẩn bị timestamp và dữ kiện

~~~python
from datetime import datetime, timedelta, timezone


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


T = utc("2026-11-03T00:00:00Z")
HORIZON = timedelta(days=7)
MAX_LAG = timedelta(hours=48)
WINDOW_END = T + HORIZON
LABEL_READY_AT = WINDOW_END + MAX_LAG

# Chỉ dùng những sự kiện học được công nhận là "có ý nghĩa".
# event_at là thời điểm hành vi; available_at là lúc pipeline có thể dùng.
EVENTS = [
    ("A", utc("2026-11-01T08:00:00Z"), utc("2026-11-01T08:02:00Z")),
    ("A", utc("2026-11-05T10:00:00Z"), utc("2026-11-05T10:10:00Z")),
    ("B", utc("2026-10-30T08:00:00Z"), utc("2026-10-30T08:05:00Z")),
    ("C", utc("2026-10-28T08:00:00Z"), utc("2026-10-28T08:02:00Z")),
    # Sự kiện C diễn ra trước T nhưng không sẵn có tại T.
    ("C", utc("2026-10-31T14:00:00Z"), utc("2026-11-04T09:00:00Z")),
    ("C", utc("2026-11-09T23:00:00Z"), utc("2026-11-11T05:00:00Z")),
    ("D", utc("2026-10-29T08:00:00Z"), utc("2026-10-29T08:05:00Z")),
    # Sự kiện D thuộc horizon nhưng đến sau mốc label-ready dự kiến.
    ("D", utc("2026-11-08T13:00:00Z"), utc("2026-11-13T10:00:00Z")),
    ("F", utc("2026-10-31T08:00:00Z"), utc("2026-10-31T08:02:00Z")),
]

# (student_id, thời điểm hoàn thành khóa, thời điểm hệ thống biết)
COMPLETIONS = [
    ("E", utc("2026-11-02T14:00:00Z"), utc("2026-11-02T14:03:00Z")),
    ("F", utc("2026-11-06T16:00:00Z"), utc("2026-11-06T16:05:00Z")),
]

STUDENTS = ("A", "B", "C", "D", "E", "F")

# Kết quả QA độ bao phủ nguồn ở mốc LABEL_READY_AT.
# False của D minh họa nguồn chưa được xác nhận đầy đủ.
SOURCE_COMPLETE_AT_READY = {
    "A": True, "B": True, "C": True,
    "D": False, "E": True, "F": True,
}
~~~

### 9.2. Chỉ lấy đặc trưng có thể biết tại thời điểm dự đoán

~~~python
def last_activity_known_at(student, prediction_time):
    visible = [
        event_at
        for sid, event_at, available_at in EVENTS
        if sid == student
        and event_at < prediction_time
        and available_at <= prediction_time
    ]
    return max(visible, default=None)


def days_since_last_activity(student, prediction_time):
    last = last_activity_known_at(student, prediction_time)
    if last is None:
        return None  # Không đủ thông tin; không tự coi là 0 ngày.
    return (prediction_time - last).total_seconds() / 86400


assert last_activity_known_at("C", T) == utc("2026-10-28T08:00:00Z")
assert last_activity_known_at("A", T) == utc("2026-11-01T08:00:00Z")
print(round(days_since_last_activity("C", T), 2))  # 5.67 ngày
~~~

Mặc dù sự kiện học của C ngày 31/10 có thời điểm xảy ra trước \(T\), nó **không phải một đặc trưng hợp lệ** trong dự đoán tại \(T\), vì chỉ sẵn có từ 04/11. Nếu dùng lại dữ liệu lịch sử và không kiểm tra `available_at`, giá trị `days_since_last_activity` sẽ bị tính sai.

### 9.3. Gán nhãn sau khi cửa sổ đã đủ thời gian

~~~python
def completion_known_before(student, end_exclusive, asof):
    return any(
        sid == student
        and completed_at < end_exclusive
        and available_at <= asof
        for sid, completed_at, available_at in COMPLETIONS
    )


def label_at(student, prediction_time, asof, source_complete):
    """Trả (status, label_value); label_value chỉ là 0/1 khi rõ."""
    window_end = prediction_time + HORIZON
    ready_at = window_end + MAX_LAG

    # Tập đủ điều kiện được xác định bằng thông tin biết tại cutoff.
    if completion_known_before(student, prediction_time, prediction_time):
        return "INELIGIBLE", None

    if asof < ready_at:
        return "PENDING", None

    # Theo hợp đồng minh họa, hoàn thành khóa giữa horizon là censoring.
    if any(
        sid == student
        and prediction_time <= completed_at < window_end
        and available_at <= asof
        for sid, completed_at, available_at in COMPLETIONS
    ):
        return "CENSORED", None

    was_active = any(
        sid == student
        and prediction_time <= event_at < window_end
        and available_at <= asof
        for sid, event_at, available_at in EVENTS
    )
    if was_active:
        # Một sự kiện hợp lệ đã quan sát chứng minh y=0;
        # không cần suy từ việc vắng mặt của các sự kiện khác.
        return "NEGATIVE", 0
    if not source_complete:
        # Chưa thấy sự kiện không có nghĩa là chắc chắn không hoạt động.
        return "UNKNOWN", None
    return "POSITIVE", 1


expected = {
    "A": ("NEGATIVE", 0),
    "B": ("POSITIVE", 1),
    "C": ("NEGATIVE", 0),
    "D": ("UNKNOWN", None),
    "E": ("INELIGIBLE", None),
    "F": ("CENSORED", None),
}

for student in STUDENTS:
    result = label_at(
        student, T, LABEL_READY_AT, SOURCE_COMPLETE_AT_READY[student]
    )
    print(student, result)
    assert result == expected[student]

assert label_at("B", T, T, True) == ("PENDING", None)

# Khi nguồn của D đã được xác minh sau khi log đến:
late_revised = label_at(
    "D", T, utc("2026-11-14T00:00:00Z"), source_complete=True
)
assert late_revised == ("NEGATIVE", 0)
~~~

**Giới hạn của ví dụ:** mọi sự kiện trong `EVENTS` đã được xác định trước để người học nhìn được tình huống, nhưng các hàm **lọc theo thời điểm sẵn có** khi cần mô phỏng góc nhìn lịch sử. Trong sản phẩm thật, một nguồn lỗi có thể làm mất toàn bộ sự kiện mà không có cờ `SOURCE_COMPLETE_AT_READY` riêng theo học viên; cần hệ thống quan sát độ bao phủ thực tế của log, watermark và cảnh báo chất lượng nguồn.

### 9.4. Truy vấn SQL minh họa gán nhãn

Ý tưởng chung là tạo các cặp `(student_id, t)`, chỉ giữ mẫu đủ điều kiện, rồi xét hoạt động trong đúng cửa sổ:

~~~sql
-- PSEUDOSQL MINH HỌA; cú pháp interval tùy hệ quản trị dữ liệu.
SELECT
    s.student_id,
    s.prediction_time,
    CASE
      WHEN s.is_eligible_at_t = FALSE THEN NULL
      WHEN s.label_ready_at > :build_time THEN NULL
      WHEN s.is_censored = TRUE THEN NULL
      WHEN EXISTS (
        SELECT 1
        FROM learning_events e
        WHERE e.student_id = s.student_id
          AND e.is_meaningful = TRUE
          AND e.event_time >= s.prediction_time
          AND e.event_time < s.horizon_end
          AND e.available_at <= :build_time
      ) THEN 0
      WHEN s.source_complete = FALSE THEN NULL
      ELSE 1
    END AS inactive_next_7d
FROM prediction_snapshots s;
~~~

Kết quả `NULL` trong truy vấn chỉ là biểu diễn kỹ thuật; cần giữ thêm **`label_status` để biết lý do**: PENDING, UNKNOWN, INELIGIBLE hay CENSORED. Nếu dùng thẳng `COALESCE(label,0)`, ta sẽ biến mẫu thiếu nhãn thành âm tính và làm sai phân phối dữ liệu.

## 10. Chọn mẫu đủ nhãn và chia train/validation/test đúng thời gian

Với mỗi cặp `(entity,t)`, ta có:

\[
\text{label\_ready\_at}(t)=t+H+L,
\]

với giả định độ trễ \(L\) đáng tin và nguồn có bằng chứng đầy đủ. Ở **ngày xây tập huấn luyện \(T_{\text{build}}\)**, chỉ các mẫu thỏa:

\[
t+H+L\le T_{\text{build}}
\]

và đã kiểm tra độ đầy đủ nguồn mới đủ điều kiện để có nhãn cuối cùng. Những mẫu mới chốt ngày hôm qua không thể mặc nhiên có nhãn “không hoạt động trong 7 ngày tới”.

### 10.1. Chia theo thời gian mô phỏng triển khai

Một thiết kế hợp lý cho hệ thống dự đoán tương lai:

~~~text
Các cutoff t của train      Các cutoff t của validation      Các cutoff t của test
----------------------     ---------------------------      -------------------
quá khứ                    giai đoạn muộn hơn               giai đoạn mới nhất

Mọi mẫu train đã có đủ nhãn trước mốc huấn luyện thực tế.
Pipeline đặc trưng của mỗi mẫu chỉ thấy dữ liệu đến chính cutoff t.
Tập test được giữ lại để đánh giá cuối sau khi chốt mô hình.
~~~

Chú ý:

- Dùng **thời điểm dự đoán \(t\)** để sắp xếp các mẫu theo lịch sử.
- Dùng **thời điểm nhãn sẵn sàng \(r\)** để xác định một mẫu có được phép tham gia **huấn luyện tại thời điểm cụ thể** hay chưa.
- Nếu nhãn của những mẫu train chỉ hình thành **sau** mốc bắt đầu validation, huấn luyện như thể chúng đã biết từ trước sẽ tạo **rò rỉ dữ liệu huấn luyện theo thời gian**.
- Khi các cửa sổ nhãn ở ranh giới các tập có thể chồng nhau hoặc có cùng đối tượng, cần kiểm tra sự phụ thuộc; có thể dùng **purging/embargo** khi phù hợp cách mô phỏng giao dịch hoặc dự đoán theo thời gian.

Không có một khoảng **embargo 7 ngày** luôn đúng cho mọi bài toán. Khoảng này tùy cấu trúc cửa sổ nhãn, lịch cập nhật mô hình, độ trễ nguồn và cách tập huấn luyện/validation được sử dụng. Mục tiêu thực sự là loại mọi quan hệ khiến quá trình huấn luyện nhìn thấy thông tin chưa được biết tại thời điểm đánh giá.

### 10.2. Một đối tượng có nhiều snapshot

Học viên A có thể xuất hiện trong dữ liệu vào ngày 01/11, 02/11, 03/11. Đây không phải ba người khác nhau; các quan sát có thể chia sẻ đặc trưng và **cùng chứa các ngày kết quả tương lai**.

Hai câu hỏi đánh giá khác nhau:

- **Dự đoán các học viên đang tồn tại vào tuần tới:** tách theo thời gian thường phản ánh triển khai; nhưng cần đánh giá các bản ghi lặp và dữ liệu label-ready.
- **Dự đoán trên học viên hoàn toàn mới:** cần đánh giá thêm cách tách theo **student_id** để tránh cùng một người xuất hiện ở cả train và test.

Nếu mô hình dự đoán mỗi ngày nhưng chỉ liên hệ người học tối đa một lần/tuần, metric nên bám vào **đơn vị quyết định thực tế**, không chỉ xem mọi snapshot là những ví dụ độc lập.

### 10.3. Không tạo đặc trưng tổng hợp bằng tương lai

Ví dụ “tỷ lệ không hoạt động của khóa học trong tháng” chỉ là đặc trưng hợp lệ tại ngày \(t\) nếu được tính từ **những người đã có nhãn hoàn chỉnh và kết quả đã sẵn có trước \(t\)**. Tính tỷ lệ trên cả tháng sau khi tháng kết thúc rồi gắn lại cho các ngày đầu tháng là leakage.

## 11. Kiểm tra chất lượng nhãn và phân tích sai số

Không nên chỉ đo “bao nhiêu dòng có nhãn 0/1”. Cần đánh giá **độ đúng, độ bao phủ và tính ổn định theo thời gian**.

### 11.1. Kiểm thử bất biến của pipeline

Các thuộc tính nên được kiểm thử tự động:

1. **Một khóa duy nhất:** không có hai bản ghi mâu thuẫn cho cùng `(student_id,t,label_definition_version)` ở một phiên bản dữ liệu.
2. **Feature as-of:** mọi nguồn đặc trưng có `available_at <= t`, và thời điểm hiệu lực phù hợp định nghĩa.
3. **Nhãn đủ cửa sổ:** không có nhãn 1 trước khi cửa sổ kết thúc và nguồn được xác nhận đầy đủ.
4. **Nhãn 0 có bằng chứng:** có sự kiện hợp lệ `t <= event_time < t+H` với thời điểm dữ liệu biết được đáp ứng quy định.
5. **Nhãn 1 không có sự kiện:** sau khi dữ liệu đầy đủ, không có sự kiện mục tiêu trong cửa sổ.
6. **Trạng thái ngoại lệ:** censored/unknown/ineligible không bị đổi ngầm sang 0 hoặc 1.
7. **Ranh giới chính xác:** sự kiện đúng ở \(t\) được xử lý theo quy ước mở đầu; sự kiện đúng ở \(t+H\) không thuộc cửa sổ hiện tại.
8. **Truy vết sửa đổi:** mọi nhãn cập nhật do log muộn hoặc đổi định nghĩa được ghi phiên bản và lý do.

Ví dụ một kiểm tra trực tiếp từ mã ở mục 9:

~~~python
assert T < WINDOW_END < LABEL_READY_AT
assert label_at("A", T, LABEL_READY_AT, True) == ("NEGATIVE", 0)
assert label_at("B", T, LABEL_READY_AT, True) == ("POSITIVE", 1)
assert label_at("D", T, LABEL_READY_AT, False) == ("UNKNOWN", None)
assert label_at("F", T, LABEL_READY_AT, True) == ("CENSORED", None)
~~~

### 11.2. Những thước đo chất lượng nhãn

| Chỉ số | Câu hỏi |
|---|---|
| Tỷ lệ eligible | Có bao nhiêu đối tượng thuộc quần thể cần dự đoán? |
| Tỷ lệ PENDING | Bao nhiêu mẫu chưa đủ thời gian? |
| Tỷ lệ UNKNOWN | Nguồn dữ liệu có thiếu hoặc chưa đáng tin không? |
| Tỷ lệ CENSORED | Có nhiều đối tượng bị kết thúc theo dõi sớm không? |
| Tỷ lệ sửa nhãn do late-arrival | Log trễ ảnh hưởng độ tin cậy đến mức nào? |
| Base rate \(P(y=1)\) | Mức phổ biến của sự kiện mục tiêu trong tập đủ nhãn |
| Tỷ lệ bất đồng gán nhãn thủ công | Quy định gán nhãn có mơ hồ không? |
| Độ trễ trung vị, p95/p99 | \(L\) chọn có thực tế với nguồn không? |

Nếu 20% mẫu thuộc `UNKNOWN` nhưng phân bố chủ yếu ở một vùng mạng yếu, loại hết chúng có thể khiến tập train **không đại diện** cho quần thể dự đoán. Cần báo cáo tác động thiếu dữ liệu theo nhóm, không chỉ số liệu tổng.

### 11.3. Gán nhãn thủ công khi nguồn không có đáp án tuyệt đối

Đối với nhãn cần người đánh giá (ví dụ “nội dung phản hồi thể hiện ý định bỏ học”), ngoài thời điểm biết còn cần:

- Hướng dẫn gán nhãn với tiêu chí và ví dụ biên.
- Đảm bảo người gán nhãn không được nhìn những trường chứa **thông tin tương lai** nếu nhiệm vụ yêu cầu đánh giá theo thông tin tại \(t\).
- Ghi người gán, thời điểm, phiên bản hướng dẫn và mức độ chắc chắn.
- Gán chéo một phần dữ liệu, đo mức bất đồng (có thể dùng Cohen's kappa khi có hai người và nhãn danh mục phù hợp), giải quyết bất đồng bằng quy trình rõ.

Không nên “sửa nhãn cho khớp dự đoán mô hình” nếu không có bằng chứng độc lập; đó là một dạng **vòng lặp phản hồi** có thể khiến chất lượng ảo tăng.

## 12. Nhãn có giới hạn thời gian trong các dạng bài toán khác

Nguyên tắc “dùng đúng thông tin biết tại thời điểm dự đoán” không chỉ áp dụng cho phân loại hoạt động học.

### 12.1. Dự đoán giao hàng trễ

- **Cutoff:** lúc đơn vừa được xác nhận.
- **Đặc trưng:** khoảng cách, dịch vụ vận chuyển, tồn kho và các trạng thái đã biết tại cutoff.
- **Nhãn:** đơn giao trễ so với cam kết, chỉ xác định sau khi biết thời gian giao thực tế hoặc mốc kết thúc đánh giá.
- **Lỗi thường gặp:** đưa `actual_delivery_time` hoặc `final_delivery_status` vào đặc trưng tại lúc xác nhận đơn.

Nếu đơn vẫn đang trên đường tại ngày dựng tập nhãn, chưa thể mặc định “đúng hạn”; cần nhãn chưa hoàn tất hoặc một bài toán sống sót tùy định nghĩa.

### 12.2. Dự đoán sự cố thiết bị trong 24 giờ

- **Cutoff:** thời điểm đọc cảm biến.
- **Nhãn:** sự cố trong \([t,t+24h)\).
- **Rủi ro:** dữ liệu cảm biến được đồng bộ sau cutoff; nhãn sự cố có thể do kỹ thuật viên xác nhận trễ.
- **Censoring:** thiết bị ngừng hoạt động để bảo trì hoặc bị tháo khỏi hệ thống trước khi đủ 24 giờ.

Nếu các dự đoán lấy mỗi phút, những cửa sổ nhãn 24 giờ chồng lấn rất mạnh; cần đặc biệt kiểm tra cách chia tập và cách tính khoảng tin cậy của metric.

### 12.3. Dự báo doanh thu 30 ngày

- **Cutoff:** đầu kỳ dự báo.
- **Nhãn hồi quy:** tổng doanh thu phát sinh trong 30 ngày sau cutoff theo quy định ghi nhận cụ thể.
- **Độ trễ:** hoàn tiền, giao dịch chốt sổ, điều chỉnh kế toán có thể đến sau ngày thứ 30.
- **Lỗi thường gặp:** dùng số liệu doanh thu **đã điều chỉnh sau kỳ** làm đặc trưng quá khứ, hoặc thay đổi quy ước ghi nhận giữa train/test.

Không phải nhãn nào cũng là 0/1; nhưng **cửa sổ kết quả và thời điểm có thể biết** phải được định nghĩa tương tự.

### 12.4. Nhãn cho tìm kiếm và suy luận

Ở phần tìm kiếm, “đáp án” có thể là **chi phí đường đi tối ưu** hoặc “có tồn tại kế hoạch hợp lệ trong thời gian giới hạn hay không”. Cần phân biệt:

- **Không tìm thấy nghiệm trong 2 giây**: trạng thái thuật toán theo **ngân sách tính toán**.
- **Chứng minh bài toán vô nghiệm**: kết luận về không gian trạng thái.

Nếu dùng kết quả của solver có timeout để tạo nhãn huấn luyện một mô hình dự đoán “instance nào có nghiệm”, không được gán mọi trường hợp timeout thành `unsatisfiable`. Đây là ví dụ khác của việc **chưa biết không đồng nghĩa biết rằng không có**.

## 13. Đặc tả gán nhãn có phiên bản

Một hợp đồng dạng YAML **minh họa** có thể giúp toàn đội thống nhất:

~~~yaml
label_name: inactive_next_7d
definition_version: "1.0"
entity_key: student_id
prediction_time_zone: UTC
snapshot_frequency: daily
prediction_cutoff: "00:00:00"
eligible_at_prediction:
  - enrolled
  - not_completed_as_known_at_cutoff
feature_policy:
  event_time: strictly_before_prediction_time
  available_time: at_or_before_prediction_time
outcome:
  horizon_days: 7
  interval: "[t, t+7d)"
  meaningful_activity: approved_learning_event
  label_1: no_meaningful_activity_if_source_complete
  label_0: at_least_one_meaningful_activity
  completion_inside_window: censored
label_readiness:
  nominal_lag_hours: 48
  require_source_completeness_confirmation: true
  late_arrival_policy: versioned_correction
unknown_policy: exclude_from_binary_training_and_report
~~~

Đây chỉ là **mẫu tài liệu thiết kế**, không phải cấu hình có sẵn hoặc cú pháp bắt buộc của bất kỳ hệ thống nào. Giá trị `nominal_lag_hours: 48` phải được kiểm chứng qua dữ liệu vận hành thật; nếu SLA không đáng tin, cần dùng một điều kiện sẵn sàng nhãn mạnh hơn.

Khi thay đổi định nghĩa từ “ít nhất một sự kiện học” sang “ít nhất 15 phút học”, tăng horizon từ 7 lên 14 ngày, hoặc đổi chính sách về học viên hoàn thành khóa, hãy tạo **phiên bản nhãn mới**. Không ghép các phiên bản như thể chúng cùng một mục tiêu dự đoán.

## 14. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Tại sao sai | Cách xử lý |
|---|---|---|
| Chỉ lọc `event_time < t` | Log đến muộn có thể chưa tồn tại tại \(t\) | Kiểm tra cả thời điểm thông tin sẵn có |
| Coi mọi mẫu chưa thấy hoạt động là nhãn 1 | Có thể horizon chưa kết thúc hoặc nguồn không đầy đủ | Giữ PENDING/UNKNOWN đến khi đủ cơ sở |
| Coi mọi nhãn NULL là 0 | Trộn thiếu nhãn với kết quả âm tính | Lưu `label_status` và `label_value` riêng |
| Dùng ngày tải dữ liệu hiện tại làm cutoff quá khứ | Nhìn lại bằng thông tin tương lai | Chốt `prediction_time` độc lập với `build_time` |
| Dùng trạng thái khóa cập nhật sau cutoff làm đặc trưng | Trạng thái không tồn tại tại thời điểm dự đoán | Sử dụng lịch sử có hiệu lực **và** đã biết |
| Gán nhãn “bỏ học” từ 7 ngày không hoạt động | Thay đổi ý nghĩa mục tiêu | Đặt tên nhãn sát sự kiện quan sát được |
| Loại các trường hợp censored mà không báo cáo | Làm lệch quần thể train | Thống kê nguyên nhân và tỷ lệ censoring |
| Chỉ đợi đúng 48 giờ mà không kiểm tra watermark | Dữ liệu trễ ngoài SLA dẫn tới nhãn dương giả | Kiểm tra độ đầy đủ và chính sách sửa nhãn |
| Trộn ngẫu nhiên snapshot ngày liên tiếp | Dễ làm rò rỉ thông tin giữa các tập | Thiết kế split theo thời gian và kiểm tra chồng lấn |
| Fit preprocessing trên test hoặc validation | Sử dụng thống kê tương lai | Fit trên train, transform tập sau |
| Ghi đè nhãn đã phát hành không có phiên bản | Mất khả năng tái lập kết quả | Lưu lineage, audit và bản đính chính |
| Dùng kết quả sau can thiệp làm nhãn “nếu không can thiệp” | Nhầm outcome thực tế và outcome phản thực tế | Định nghĩa estimand và thiết kế đánh giá can thiệp |

## 15. Bài tập thực hành

### Bài tập 1 — Xác định mốc thời gian

Tại \(t=\) 03/11/2026 00:00 UTC, hệ thống dự đoán người học không hoạt động trong 7 ngày tiếp theo. Dữ liệu nguồn có độ trễ dự kiến tối đa 48 giờ và được xác nhận đầy đủ đúng hạn.

1. Xác định `horizon_end` và `label_ready_at`.
2. Một hoạt động diễn ra 09/11 lúc 23:00, log sẵn có 11/11 lúc 05:00: nó có làm nhãn bằng 0 không? Được dùng làm đặc trưng tại \(t\) không?
3. Một hoạt động diễn ra ngày 02/11 nhưng log chỉ sẵn có ngày 04/11: có thể dùng làm đặc trưng tại \(t\) không?
4. Một hoạt động diễn ra đúng 10/11 lúc 00:00: có thuộc cửa sổ nhãn không?

### Bài tập 2 — Phân loại trạng thái nhãn

Ở cùng mốc \(t\) và horizon:

- Học viên X có hoạt động ngày 05/11 được ghi nhận đầy đủ.
- Học viên Y không có hoạt động, nguồn được xác nhận đầy đủ và học viên vẫn trong quần thể quan sát trọn 7 ngày.
- Học viên Z không có hoạt động được ghi nhận, nhưng hệ thống mất log từ 06/11 đến 08/11.
- Học viên M đã hoàn thành khóa trước \(t\), thông tin này có sẵn tại \(t\).
- Học viên N hoàn thành khóa ngày 06/11; quy định nhãn coi đây là biến cố cạnh tranh/censored.
- Học viên P chỉ mới đến ngày 05/11, chưa đủ 7 ngày từ cutoff.

Gán một trong các trạng thái `POSITIVE`, `NEGATIVE`, `UNKNOWN`, `INELIGIBLE`, `CENSORED`, `PENDING` cho từng người. Chỉ ra trường hợp nào được đưa vào train phân loại nhị phân.

### Bài tập 3 — Phát hiện leakage trong truy vấn

Một truy vấn tính `last_activity_at_t` như sau:

~~~sql
SELECT student_id, MAX(event_time) AS last_activity_at_t
FROM events
WHERE event_time < :t
GROUP BY student_id;
~~~

1. Truy vấn này thiếu điều kiện gì?
2. Vì sao một cột `last_activity_at_t` có giá trị **trước \(t\)** vẫn có thể bị leakage?
3. Nếu nguồn dữ liệu không lưu `available_at` hoặc snapshot lịch sử, cần làm gì trước khi dùng dữ liệu cho đánh giá offline?

### Bài tập 4 — Tách dữ liệu theo thời gian

Bạn dự đoán sự kiện trong **14 ngày tới**, nguồn có độ trễ hợp lệ tối đa **3 ngày**. Hệ thống cần huấn luyện mô hình tại ngày 01/12 lúc 00:00 UTC.

1. Theo công thức \(t+H+L\le T_{\text{build}}\), cutoff \(t\) **muộn nhất** có thể lấy nhãn đã đủ thời gian là khi nào?
2. Có thể dùng nhãn của snapshot ngày 25/11 để huấn luyện 01/12 không? Vì sao?
3. Nêu hai rủi ro nếu chia ngẫu nhiên mọi snapshot hằng ngày của cùng một học viên vào train và test.
4. Có thể bỏ luôn điều kiện độ đầy đủ nguồn chỉ vì đã đợi \(H+L\) ngày không?

### Bài tập 5 — Thiết kế quy trình gán nhãn

Đội vận hành muốn dự đoán “phiếu hỗ trợ nào sẽ **không được giải quyết trong 48 giờ tới**”.

1. Định nghĩa đơn vị quan sát, cutoff, tập đủ điều kiện, horizon, nhãn 1/0.
2. Nêu hai đặc trưng hợp lệ tại cutoff và hai trường có nguy cơ leakage.
3. Xử lý như thế nào nếu phiếu bị xóa, chuyển hệ thống hoặc không còn theo dõi được trước khi đủ 48 giờ?
4. Đề xuất ít nhất năm phép kiểm thử dữ liệu nhãn và một baseline để so sánh mô hình ML.

## 16. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

- `horizon_end`: **10/11/2026 00:00 UTC**; `label_ready_at`: **12/11/2026 00:00 UTC** nếu nguồn đã xác nhận đầy đủ.
- Hoạt động 09/11 23:00 thuộc \([t,t+7d)\), có thể làm \(y=0\) khi đã biết nhãn; nhưng log chỉ đến ngày 11/11 nên **không** được dùng làm đặc trưng ngày 03/11.
- Hoạt động 02/11 đến kho ngày 04/11 **không** thể dùng tại cutoff dù event time ở quá khứ.
- Sự kiện đúng 10/11 00:00 **không** thuộc cửa sổ nửa mở \([t,t+7d)\).

### Đáp án Bài tập 2

- X: `NEGATIVE`, \(y=0\).
- Y: `POSITIVE`, \(y=1\) vì không hoạt động và dữ liệu đầy đủ.
- Z: `UNKNOWN`, vì không thể kết luận từ nguồn thiếu log.
- M: `INELIGIBLE`, đã hoàn thành trước cutoff.
- N: `CENSORED`, hoàn thành trong horizon theo chính sách bài.
- P: `PENDING`, chưa hết cửa sổ.

Chỉ **X và Y** đủ điều kiện đưa trực tiếp vào huấn luyện phân loại nhị phân theo nhãn đã định nghĩa.

### Đáp án Bài tập 3

Truy vấn thiếu lọc **`available_at <= :t`** hoặc cơ chế point-in-time tương đương. Một sự kiện xảy ra trước \(t\) nhưng được ghi nhận **sau \(t\)** không thể là đầu vào của hệ thống ở \(t\); việc truy vấn hôm nay khiến nó xuất hiện trong lịch sử cũ. Nếu không có lịch sử tính khả dụng, cần **khôi phục bằng snapshot/nhật ký phù hợp hoặc đánh giá mức độ không thể tái lập**; không nên khẳng định đánh giá offline đã loại leakage khi thiếu bằng chứng.

### Đáp án Bài tập 4

- Với \(H=14\) ngày và \(L=3\) ngày, cutoff muộn nhất theo thời gian là **14/11 00:00 UTC**, vì \(14/11+17\) ngày = \(01/12\). Còn phải xác nhận nguồn đã đầy đủ.
- Snapshot 25/11 **không thể có nhãn 14 ngày tới hoàn chỉnh** vào 01/12.
- Chia ngẫu nhiên có thể khiến cùng học viên xuất hiện ở cả hai tập, đồng thời những cửa sổ nhãn tương lai **chồng lấn**, gây phụ thuộc mạnh hoặc rò rỉ thông tin liên quan tới thời điểm đánh giá.
- **Không**. Đợi đủ số ngày không thay thế được kiểm tra watermark, chất lượng nguồn và cách xử lý bản ghi cực muộn.

### Đáp án Bài tập 5

- Một mẫu là `(ticket_id,t)` của phiếu còn mở tại \(t\). Horizon là \([t,t+48h)\). Nhãn 1 nếu **không có sự kiện giải quyết hợp lệ** trong cửa sổ đầy đủ; nhãn 0 nếu có giải quyết trong cửa sổ. Quy định trường hợp giải quyết **đúng tại \(t+48h\)** và thời gian chờ dữ liệu phải nhất quán với mục tiêu.
- Đặc trưng hợp lệ: thời gian phiếu đã mở tại \(t\), số lần phản hồi **đã có tại \(t\)**. Trường leakage: `final_resolved_at` và số tin nhắn **sau \(t\)**.
- Phiếu bị xóa/chuyển hệ thống phải được xử lý theo quy tắc mất theo dõi, chuyển trạng thái hoặc censored; nếu còn truy vết liên hệ qua hệ thống mới thì thiết kế lại nguồn nhãn, không tự gán là chưa giải quyết.
- Kiểm thử: đủ 48 giờ; log giải quyết có mốc thời gian hợp lệ; kiểm tra completeness; không có bản ghi trùng khóa; không dùng đặc trưng tương lai; xử lý censored/unknown; kiểm tra tỷ lệ sửa nhãn do sự kiện đến muộn. Baseline có thể là dự đoán theo **lớp đa số của train** hoặc luật nghiệp vụ dựa trên thời gian phiếu đã mở.

## 17. Checklist trước khi dùng nhãn để huấn luyện

1. **Một câu mô tả bài toán:** dự đoán **ai/cái gì, tại thời điểm nào, trong bao lâu**.
2. **Đối tượng hợp lệ:** có quy tắc xác định tập đủ điều kiện **theo dữ liệu đã biết tại cutoff**.
3. **Hai mốc thời gian:** event time và available time được phân biệt rõ cho mọi nguồn đặc trưng.
4. **Cửa sổ nhãn chính xác:** định nghĩa \([t,t+H)\), timezone, điểm đầu/cuối và sự kiện mục tiêu.
5. **Thời điểm nhãn đủ điều kiện:** đã hết horizon, đủ độ trễ và **xác nhận độ đầy đủ nguồn**.
6. **Không ép missing thành nhãn:** PENDING, UNKNOWN, INELIGIBLE và CENSORED được xử lý tường minh.
7. **Không dùng tương lai:** rà soát biến hậu nghiệm, trạng thái cuối cùng và phép biến đổi fit trên dữ liệu mới.
8. **Quản lý dữ liệu đến muộn:** có watermark, audit, phiên bản nhãn và chính sách sửa nhãn.
9. **Tập train/test phù hợp:** split phản ánh cách triển khai, kiểm tra cửa sổ chồng lấn và nhiều snapshot trên cùng đối tượng.
10. **Bằng chứng kiểm tra:** có test ranh giới, thống kê tỷ lệ nhãn, tỷ lệ unknown/censoring và các mẫu kiểm tra bằng tay.
11. **Lưu phiên bản:** định nghĩa nhãn, dữ liệu nguồn, thời điểm tạo và mọi lần sửa đổi có thể truy vết.
12. **Đánh giá sau triển khai:** theo dõi drift, latency của dữ liệu, các thay đổi trong quy trình can thiệp và chất lượng nhãn thực tế.

**Nhãn đúng không chỉ là giá trị 0 hay 1 đúng với lịch sử mà còn phải đúng với câu hỏi được đặt ra tại một thời điểm cụ thể.** Đặc trưng phải phản ánh điều hệ thống thực sự biết ở \(t\); nhãn cần đủ thời gian và bằng chứng để kết luận; các trường hợp không quan sát được phải được giữ riêng. Khi bảo vệ được cả ba ranh giới **thời điểm dự đoán – thời gian kết quả – thời điểm thông tin sẵn có**, việc huấn luyện, so sánh và đánh giá khả năng khái quát hóa của mô hình ML mới có cơ sở đáng tin cậy.

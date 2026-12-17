# Thiết kế đặc trưng dựa trên bối cảnh và thời điểm dự đoán

Một mô hình học máy chỉ có thể sử dụng thông tin mà hệ thống thực sự biết **tại thời điểm đưa ra dự đoán**. Khi dự báo học viên có nguy cơ ngừng học, ta có thể dùng số phiên đã diễn ra, số ngày từ lần hoạt động gần nhất, loại khóa học và lịch sử tương tác. Nhưng ta không thể dùng ngày học viên thực sự ngừng học, kết quả đánh giá cuối kỳ hoặc một bản ghi được hệ thống nhập sau thời điểm dự đoán, dù những thông tin ấy xuất hiện trong bảng dữ liệu lịch sử.

**Thiết kế đặc trưng (feature engineering)** là quá trình chuyển dữ liệu thô thành các biến đầu vào có ý nghĩa đối với bài toán dự đoán. Một đặc trưng tốt cần phản ánh đúng **bối cảnh**, **đối tượng**, **khoảng thời gian quan sát** và đặc biệt là **thời điểm thông tin trở nên sẵn có**. Nếu bỏ qua những yếu tố này, mô hình có thể đạt điểm rất cao trong thử nghiệm nhưng thất bại khi triển khai vì đã vô tình nhìn thấy tương lai.

Trong module **AI_MACHINE_LEARNING**, feature engineering nối bước chuẩn bị dữ liệu với huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào nguyên tắc **point-in-time correctness**: mỗi hàng dữ liệu mô tả một quyết định dự đoán tại một thời điểm xác định, và mọi đặc trưng phải được xây dựng từ thông tin mà hệ thống có thể biết ở thời điểm đó.

Sau bài học, bạn có thể:

- Xác định đơn vị dự đoán, đối tượng, thời điểm dự đoán và khoảng thời gian cần dự báo.
- Phân biệt `event_time`, `available_at`, thời điểm dự đoán và khoảng tạo nhãn.
- Thiết kế đặc trưng theo bối cảnh người dùng, nội dung, tương tác, thời gian và trạng thái.
- Xây dựng đặc trưng đếm, tần suất, độ gần, xu hướng, tỷ lệ và đặc trưng lịch.
- Phát hiện target leakage, temporal leakage, aggregation leakage và leakage do chia tập sai.
- Thực hiện phép nối dữ liệu lịch sử theo thời điểm, tạo snapshot point-in-time và kiểm thử tính đúng đắn.
- Đặt imputation, scaling, encoding và feature selection đúng trong pipeline huấn luyện.
- Đánh giá đặc trưng theo chất lượng dự đoán, độ ổn định, khả năng giải thích và chi phí vận hành.

## 1. Bắt đầu từ câu hỏi dự đoán

Không nên bắt đầu bằng câu hỏi “có thể tạo thêm cột nào?”. Trước tiên cần xác định **mô hình sẽ dự đoán điều gì, cho ai, vào lúc nào và trong khoảng thời gian nào**.

Xét bài toán giả định: tại cuối mỗi ngày, hệ thống muốn dự báo một học viên có **không phát sinh phiên học nào trong 7 ngày tiếp theo** hay không. Ta định nghĩa:

- **Đối tượng:** một học viên.
- **Đơn vị dự đoán (prediction unit):** một cặp học viên–thời điểm chốt.
- **Thời điểm dự đoán:** `t0`, cuối ngày theo múi giờ nghiệp vụ đã thống nhất.
- **Cửa sổ quan sát (observation window):** 28 ngày trước `t0`.
- **Cửa sổ nhãn (label window):** 7 ngày bắt đầu từ `t0`.
- **Nhãn:** `churn_7d = 1` nếu không có phiên học trong `[t0, t0 + 7 ngày)`; ngược lại bằng 0.

Dùng quy ước khoảng nửa mở `[a,b)`: lấy thời điểm từ `a` đến trước `b`. Quy ước này tránh việc một sự kiện ở đúng ranh giới bị tính vào cả hai cửa sổ.

\[
\begin{aligned}
W_{\mathrm{obs}}(t_0)&=[t_0-28\text{ ngày},t_0),\\
W_{\mathrm{label}}(t_0)&=[t_0,t_0+7\text{ ngày}).
\end{aligned}
\]

Đặc trưng có thể sử dụng lịch sử trong `W_obs`; nhãn được xác định từ `W_label`. **Không được lấy thông tin trong cửa sổ nhãn để tạo đặc trưng** cho chính dự đoán tại `t0`.

### 1.1. Xác định grain của bảng dự đoán

Một bảng snapshot có thể trông như sau:

| `student_id` | `prediction_time` | `churn_7d` |
| --- | --- | ---: |
| S01 | 2026-05-01 00:00 UTC | 0 |
| S02 | 2026-05-01 00:00 UTC | 1 |
| S01 | 2026-05-08 00:00 UTC | 1 |

Mỗi hàng là **một lần dự đoán**, không phải một học viên duy nhất. Vì S01 có nhiều snapshot, khi chia dữ liệu cần nghĩ đến tương quan giữa các hàng của cùng người học. Một học viên có thể xuất hiện ở train và test nếu mục tiêu là dự đoán tương lai cho người đã biết; nhưng nếu mục tiêu là khái quát sang học viên hoàn toàn mới, cần chia theo nhóm người học.

### 1.2. Chốt định nghĩa nhãn trước khi thiết kế đặc trưng

Một nhãn mơ hồ sẽ khiến feature engineering không có điểm tựa. Cần làm rõ:

- “Không hoạt động” là không có phiên học, không đăng nhập hay không có bất kỳ tương tác nào?
- Hoạt động nào được tính: phiên hoàn thành, phiên bắt đầu, hay cả lần mở ứng dụng?
- Người học mới đăng ký nhưng chưa đủ 7 ngày theo dõi có được đưa vào tập huấn luyện không?
- Nếu dữ liệu chưa cập nhật đủ 7 ngày sau `t0`, có thể kết luận nhãn chưa?
- Học viên tạm nghỉ có được xem là churn hay là một trạng thái khác?

Chỉ tạo nhãn cho snapshot có **đủ thời gian theo dõi** đến hết cửa sổ nhãn và có dữ liệu đã hoàn tất nạp. Nếu bản trích xuất kết thúc trước `t0 + 7 ngày`, snapshot đó bị kiểm duyệt phải (*right-censored*) đối với định nghĩa nhãn này; không gán nhãn 1 chỉ vì chưa thấy hoạt động.

## 2. Thời điểm của dữ liệu: event_time, available_at và prediction_time

Đây là phần quan trọng nhất khi thiết kế đặc trưng cho dữ liệu lịch sử.

| Thời điểm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `event_time` | Khi sự kiện thực tế xảy ra | Học viên học lúc 20:00 ngày 30/04 |
| `available_at` | Khi dữ liệu sự kiện thực sự có trong hệ thống dự đoán | Bản ghi đồng bộ vào kho dữ liệu lúc 02:00 ngày 02/05 |
| `prediction_time` | Khi mô hình phải tạo dự đoán | 00:00 ngày 01/05 |
| `label_window_end` | Thời điểm kết thúc giai đoạn dùng để xác định kết quả | 00:00 ngày 08/05 |

Một sự kiện có `event_time` trước `t0` **vẫn không được dùng** nếu `available_at` sau `t0`: khi dự đoán diễn ra, hệ thống chưa biết sự kiện đó. Chỉ lọc theo thời gian xảy ra là chưa đủ.

Ví dụ với `t0 = 2026-05-01 00:00 UTC`:

| Sự kiện | `event_time` | `available_at` | Có dùng làm feature tại `t0`? | Lý do |
| --- | --- | --- | --- | --- |
| E1 | 28/04 09:00 | 28/04 09:02 | Có | Xảy ra trong cửa sổ và đã sẵn có |
| E2 | 30/04 18:00 | 02/05 02:00 | Không | Sự kiện xảy ra trước `t0` nhưng dữ liệu đến muộn |
| E3 | 01/05 00:00 | 01/05 00:00 | Không | Nằm đúng biên phải, ngoài `[..., t0)` |
| E4 | 02/04 12:00 | 02/04 12:01 | Không | Nằm ngoài cửa sổ quan sát 28 ngày |

Quy tắc point-in-time cho một sự kiện `e` và snapshot `s`:

\[
\begin{aligned}
&t_e\in[t_0-28\text{ ngày},t_0),\\
&available\_at_e\le t_0,\\
&entity_e=entity_s.
\end{aligned}
\]

Trong hệ thống thật có thể cần thêm điều kiện về phiên bản bản ghi, trạng thái xóa/sửa, thời gian hiệu lực và nguồn dữ liệu. Nếu sự kiện được sửa sau này, phải biết tại `t0` hệ thống đã nhìn thấy **phiên bản nào**.

### 2.1. Hai loại thời gian không thể tùy tiện thay thế nhau

- `event_time` trả lời: **việc gì xảy ra khi nào?**
- `available_at` trả lời: **hệ thống biết điều đó từ khi nào?**

Một bản ghi được nhập muộn, đồng bộ offline hoặc chỉnh sửa hồi tố có thể có hai thời điểm khác nhau. Dùng bảng dữ liệu hiện tại mà không giữ lịch sử `available_at`/phiên bản có thể khiến việc tái tạo dự đoán quá khứ không còn chính xác.

Nếu nguồn chỉ có `event_time`, cần xác nhận rằng dữ liệu được ghi nhận gần như tức thời và không có cập nhật hồi tố đáng kể. Nếu không thể tái tạo thông tin thực sự có tại thời điểm dự đoán, phải nêu giới hạn này trong báo cáo và cân nhắc thu thập thêm metadata.

## 3. Thiết kế đặc trưng theo bối cảnh

Một đặc trưng có ý nghĩa khi gắn với **đối tượng và quyết định cụ thể**. Với bài toán học viên, có thể phân nhóm:

| Nhóm | Ví dụ | Câu hỏi mà đặc trưng giúp trả lời |
| --- | --- | --- |
| **Bối cảnh người học** | Thời gian từ ngày đăng ký, gói học, khu vực, ngôn ngữ | Người học thuộc nhóm nào? |
| **Bối cảnh nội dung** | Cấp độ khóa học, độ dài bài, chủ đề, độ khó | Người học đang học nội dung gì? |
| **Tương tác** | Số phiên, số bài đã xem, số lần gửi bài, số ngày hoạt động | Người học tương tác như thế nào? |
| **Thời gian** | Ngày trong tuần, giờ hoạt động, ngày từ lần cuối | Hoạt động diễn ra theo nhịp nào? |
| **Trạng thái quy trình** | Đang đăng ký, đang học, đã hoàn thành phần trước | Người học đang ở giai đoạn nào? |
| **Quan hệ/kết hợp** | Số phiên theo loại khóa học, hoạt động theo ngày trong tuần | Tương tác phụ thuộc bối cảnh ra sao? |

### 3.1. Đặc trưng cấp người học (entity context)

Ví dụ:

- Số ngày kể từ ngày đăng ký.
- Gói dịch vụ **đang có hiệu lực tại `t0`**.
- Ngôn ngữ ưu tiên đã ghi nhận trước `t0`.
- Số khóa học đang tham gia tại `t0`.
- Số ngày kể từ khi hoàn thành nội dung gần nhất.

Không nên dùng trạng thái cuối cùng của học viên được cập nhật sau `t0` để mô tả trạng thái lịch sử. Ví dụ một học viên được chuyển sang gói premium vào ngày 05/05; snapshot 01/05 phải dùng gói có hiệu lực ngày 01/05.

### 3.2. Đặc trưng cấp nội dung (item/context)

Nếu dự đoán kết quả cho một khóa học, các đặc trưng có thể gồm:

- Cấp độ hoặc chủ đề khóa học.
- Số bài học, thời lượng ước lượng.
- Loại hình nội dung (video, văn bản, bài tập).
- Yêu cầu kiến thức tiên quyết.
- Phiên bản khóa học tại thời điểm người học tham gia.

Đặc trưng mô tả nội dung phải dùng **phiên bản có hiệu lực ở thời điểm dự đoán**. Một khóa học có thể được sửa cấu trúc sau đó; không được gắn metadata phiên bản mới vào snapshot cũ nếu bản mới chưa tồn tại khi ấy.

### 3.3. Đặc trưng tương tác (interaction context)

Các sự kiện như xem bài, làm bài, đặt câu hỏi, nhận phản hồi hoặc hoàn thành phiên có thể được tổng hợp thành:

- Số lượt tương tác trong 7, 14 hoặc 28 ngày.
- Số ngày có hoạt động.
- Tỷ lệ bài đã xem trên bài được giao.
- Thời gian trung bình giữa hai phiên.
- Số lần quay lại một nội dung.
- Số ngày kể từ lần tương tác cuối.

Cần định nghĩa rõ **một tương tác** là gì. Một lần tải trang tự động, một lần xem video có chủ động và một bài nộp hoàn chỉnh không nên mặc định có trọng số như nhau.

### 3.4. Bối cảnh lịch và mùa vụ

Đặc trưng lịch có thể phản ánh nhịp hoạt động:

- Ngày trong tuần, cuối tuần.
- Giờ địa phương tại thời điểm snapshot.
- Tháng, học kỳ hoặc giai đoạn tuyển sinh.
- Ngày lễ hoặc kỳ nghỉ đã biết trước.
- Thời gian còn lại tới một deadline đã công bố.

Múi giờ cần nhất quán. Nếu người học ở nhiều khu vực, `20:00 UTC` không có cùng ngữ nghĩa với `20:00` giờ địa phương. Cần xác định dự đoán được tạo theo giờ máy chủ, giờ địa phương của người học hay một múi giờ nghiệp vụ thống nhất.

### 3.5. Đặc trưng trạng thái và điều kiện áp dụng

Một số đặc trưng chỉ có nghĩa khi điều kiện trước đó đúng. Ví dụ `days_since_last_submission` có thể không tồn tại với người học chưa từng được giao bài. Cần phân biệt:

- **0:** đã có dữ liệu và số lần xảy ra bằng 0.
- **Missing:** không quan sát được hoặc không có thông tin.
- **Not applicable:** khái niệm không áp dụng theo trạng thái nghiệp vụ.

Có thể biểu diễn trạng thái bằng một biến phân loại riêng, hoặc thêm missing indicator. Không nên tự đổi mọi trường hợp thành 0, vì mô hình sẽ không phân biệt được “không có hoạt động” với “không biết hoạt động”.

## 4. Đặc trưng theo cửa sổ thời gian

Với sự kiện tương tác, một cách thiết kế phổ biến là tổng hợp theo **cửa sổ trượt tính từ `t0`**.

### 4.1. Đếm sự kiện trong các cửa sổ

Ví dụ:

\[
sessions\_7d(t_0)
=\#\{e:t_e\in[t_0-7d,t_0)\}.
\]

\[
sessions\_28d(t_0)
=\#\{e:t_e\in[t_0-28d,t_0)\}.
\]

Hai đặc trưng có ý nghĩa khác nhau:

- `sessions_7d`: hoạt động gần đây.
- `sessions_28d`: mức hoạt động nền trong tháng gần nhất.

Có thể bổ sung `active_days_28d` là số ngày khác nhau có ít nhất một phiên, tránh việc nhiều sự kiện trong một ngày làm số lượt phiên tăng nhưng số ngày hoạt động không đổi.

### 4.2. Độ gần của sự kiện (recency)

\[
recency\_days(t_0)
=\frac{t_0-\max(t_e)}{1\text{ ngày}}.
\]

Nếu chưa từng có sự kiện, đặc trưng này không xác định; cần giữ missing và có thể thêm `has_prior_session = 0`. Nếu có sự kiện gần nhất, `has_prior_session = 1` và recency là số ngày từ sự kiện đó.

Recency thường giúp phân biệt hai người có cùng 10 phiên trong 28 ngày: một người vừa học hôm qua, người kia đã không học 3 tuần. Nhưng đặc trưng này phải được tính từ sự kiện **đã sẵn có** ở `t0`.

### 4.3. Tần suất và cường độ

Một số lựa chọn:

\[
activity\_rate\_28d=
\frac{sessions\_28d}{28},
\]

là số phiên trung bình mỗi ngày lịch. Nếu người học chỉ có thể hoạt động trong các ngày đã đăng ký, có thể cần mẫu số khác; hãy chọn mẫu số theo câu hỏi thực tế.

Một tỷ lệ so sánh gần đây với nền trước đó:

\[
activity\_ratio=
\frac{sessions\_7d+\alpha}
{sessions\_previous\_21d/3+\alpha},
\qquad \alpha>0.
\]

Ở đây `sessions_previous_21d` đếm trong `[t0-28d, t0-7d)`, còn `sessions_7d` đếm trong `[t0-7d, t0)`. Chia 3 để chuyển 21 ngày thành mức trung bình mỗi 7 ngày. Hệ số làm trơn `alpha` tránh chia cho 0, nhưng phải ghi rõ giá trị và kiểm tra độ nhạy.

Không nên tạo hàng loạt tỷ lệ có mẫu số gần 0 mà không có xử lý; giá trị có thể bùng nổ và khó giải thích. Có thể thêm cờ `has_previous_activity`, dùng clipping có căn cứ hoặc giữ missing khi tỷ lệ không có ý nghĩa.

### 4.4. Xu hướng gần đây

Có thể so sánh mức hoạt động tuần gần nhất với trung bình của ba tuần trước:

\[
activity\_trend=
sessions\_7d-\frac{sessions\_previous\_21d}{3}.
\]

- Giá trị dương: tuần gần nhất hoạt động nhiều hơn mức trung bình mỗi tuần trước đó.
- Giá trị âm: hoạt động giảm.
- Gần 0: mức hoạt động tương đối ổn định.

Đây chỉ là một phép đo xu hướng đơn giản. Nếu mùa vụ theo thứ trong tuần mạnh, nên so sánh các cửa sổ cùng cấu trúc ngày hoặc dùng đặc trưng lịch. Cũng cần tính trên các khoảng có độ dài tương đương và đủ quan sát.

### 4.5. Đặc trưng thống kê của sự kiện

Từ thời lượng phiên trong cửa sổ quan sát, có thể tính:

- Trung vị hoặc trung bình thời lượng.
- Phân vị 90% thời lượng.
- Độ lệch chuẩn hoặc độ phân tán.
- Tỷ lệ phiên hoàn thành.
- Số loại nội dung khác nhau.
- Khoảng cách trung bình/median giữa các phiên.

Các phép thống kê cần xử lý thiếu và giá trị không hợp lệ trước đó. Nếu thời lượng âm hoặc lớn bất thường do đồng hồ không đồng bộ, trung bình có thể sai mạnh. Trung vị và phân vị thường bền vững hơn một số trường hợp, nhưng vẫn cần kiểm tra dữ liệu nguồn.

## 5. Đặc trưng lịch và chu kỳ

Một số biến thời gian có tính chu kỳ. Ví dụ giờ 23:00 và 00:00 cách nhau một giờ, nhưng nếu đưa trực tiếp thành số 23 và 0 thì khoảng cách Euclid là 23.

Dùng biểu diễn sin/cos:

\[
hour_{\sin}=\sin\left(2\pi\frac{hour}{24}\right),
\qquad
hour_{\cos}=\cos\left(2\pi\frac{hour}{24}\right).
\]

Tương tự cho ngày trong tuần:

\[
dow_{\sin}=\sin\left(2\pi\frac{dow}{7}\right),
\qquad
dow_{\cos}=\cos\left(2\pi\frac{dow}{7}\right).
\]

Trong đó `dow` được mã hóa từ 0 đến 6 theo một quy ước cố định. Hai đặc trưng sin/cos giữ quan hệ vòng tròn giữa cuối và đầu chu kỳ.

```python
import numpy as np

# hour_local: giờ địa phương từ 0 đến 23
df["hour_sin"] = np.sin(2 * np.pi * df["hour_local"] / 24)
df["hour_cos"] = np.cos(2 * np.pi * df["hour_local"] / 24)

# day_of_week: 0=Monday, ..., 6=Sunday
df["dow_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7)
df["dow_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7)
```

Các đặc trưng này chỉ hữu ích nếu thời điểm tương ứng có sẵn tại lúc dự đoán và có quan hệ với mục tiêu. Nếu mọi snapshot đều tạo đúng 00:00 UTC, `hour_local` có thể thay đổi theo múi giờ hoặc luôn cố định; đừng thêm biến chỉ vì có thể tính được.

## 6. Đặc trưng kết hợp và đặc trưng theo nhóm

### 6.1. Kết hợp hai bối cảnh

Một đặc trưng có thể biểu diễn tương tác giữa người học và nội dung:

- Số phiên của người học trong khóa học hiện tại.
- Tỷ lệ hoàn thành theo loại nội dung.
- Số lần xem lại bài khó.
- Số ngày từ khi học viên bắt đầu khóa học đến `t0`.
- Tỷ lệ bài tập đã nộp trong số bài đã được giao đến `t0`.

Ví dụ `completion_ratio = completed_assignments / assigned_assignments` chỉ có ý nghĩa khi `assigned_assignments > 0`. Nếu chưa được giao bài, nên mã hóa trạng thái “chưa áp dụng” thay vì ép tỷ lệ bằng 0.

### 6.2. Chuẩn hóa theo mức độ tiếp xúc (exposure)

Số phiên tuyệt đối có thể thiên lệch nếu người học A đã tham gia 28 ngày còn người học B mới tham gia 3 ngày. Có thể bổ sung:

\[
sessions\_per\_eligible\_day
=\frac{sessions\_28d}{eligible\_days\_28d}.
\]

`eligible_days_28d` là số ngày người học thực sự đủ điều kiện tham gia, không nhất thiết bằng 28. Nếu không biết người học có được tiếp cận nội dung trong ngày nào, mẫu số 28 có thể tạo so sánh sai. Không chia cho số ngày đăng ký nếu trạng thái đăng ký không được tái tạo đúng tại `t0`.

### 6.3. Thống kê theo nhóm

Ví dụ tỷ lệ hoạt động trung bình theo khóa học hoặc nhóm gói có thể cung cấp bối cảnh. Nhưng phải chỉ sử dụng thông tin lịch sử đã sẵn có tại `t0`:

- Số người đăng ký khóa học tính đến `t0`.
- Tỷ lệ hoàn thành của nhóm dựa trên các nhãn đã trưởng thành trước `t0`.
- Trung bình hoạt động của nhóm trong cửa sổ quá khứ.
- Số lượng nội dung hiện hành đã phát hành trước `t0`.

**Không tính group mean trên toàn bộ dữ liệu rồi nối ngược vào từng snapshot** nếu group mean đó bao gồm dữ liệu tương lai hoặc nhãn tương lai. Với target encoding, phải tạo thống kê out-of-fold trong train và point-in-time khi cần dùng lịch sử theo thời gian. Các nhóm nhỏ cần smoothing hoặc fallback để tránh ước lượng quá nhiễu.

### 6.4. Tương tác giữa đặc trưng

Có thể tạo feature cross như:

- `plan × course_level`.
- `activity_rate × days_since_enrollment`.
- `content_type × active_days`.
- `difficulty × prior_completion_rate`.

Tuy nhiên, không phải mọi phép nhân hoặc kết hợp đều hữu ích. Với mô hình cây, một số tương tác được học trực tiếp; với mô hình tuyến tính, feature cross có thể bổ sung quan hệ phi tuyến hoặc điều kiện. Hãy tạo dựa trên giả thuyết có thể giải thích và kiểm chứng bằng validation.

## 7. Tạo snapshot point-in-time từ event log

Giả sử có hai bảng:

**`snapshots`** — một hàng cho mỗi lần dự đoán:

| `student_id` | `prediction_time` |
| --- | --- |
| S01 | 2026-05-01 00:00 UTC |
| S02 | 2026-05-01 00:00 UTC |

**`events`** — lịch sử sự kiện:

| `student_id` | `event_time` | `available_at` | `event_type` | `duration_min` |
| --- | --- | --- | --- | ---: |
| S01 | 2026-04-28 09:00 | 2026-04-28 09:02 | session | 35 |
| S01 | 2026-04-30 18:00 | 2026-05-02 02:00 | session | 20 |
| S01 | 2026-05-01 00:00 | 2026-05-01 00:00 | session | 50 |
| S01 | 2026-04-02 12:00 | 2026-04-02 12:01 | session | 40 |

Với snapshot S01 tại 01/05 00:00, chỉ sự kiện đầu tiên được đưa vào feature 28 ngày: hai sự kiện giữa và đúng thời điểm bị loại, sự kiện cuối nằm ngoài cửa sổ. Ví dụ này cho thấy vì sao phải xét **cả thời gian sự kiện và thời gian sẵn có**.

### 7.1. Tính đặc trưng cho một snapshot

Đoạn mã dưới đây minh họa cách tính cho một hàng. Trong ứng dụng lớn, nên thay vòng lọc từng hàng bằng phép join/aggregation tối ưu ở SQL, Spark hoặc feature store, nhưng phải giữ nguyên điều kiện thời gian.

```python
import pandas as pd

def features_for_snapshot(snapshot, events):
    t0 = pd.Timestamp(snapshot["prediction_time"])
    student_id = snapshot["student_id"]
    start_28d = t0 - pd.Timedelta(days=28)
    start_7d = t0 - pd.Timedelta(days=7)

    eligible = events.loc[
        (events["student_id"] == student_id)
        & (events["event_time"] >= start_28d)
        & (events["event_time"] < t0)
        & (events["available_at"] <= t0)
        & (events["event_type"] == "session")
    ].copy()

    recent_7d = eligible.loc[eligible["event_time"] >= start_7d]
    previous_21d = eligible.loc[eligible["event_time"] < start_7d]

    last_event = eligible["event_time"].max()
    if pd.isna(last_event):
        recency_days = float("nan")
        has_prior_session = 0
    else:
        recency_days = (t0 - last_event).total_seconds() / 86400
        has_prior_session = 1

    sessions_7d = len(recent_7d)
    sessions_previous_21d = len(previous_21d)
    sessions_28d = len(eligible)

    mean_previous_week = sessions_previous_21d / 3
    activity_ratio = (sessions_7d + 1) / (mean_previous_week + 1)
    activity_trend = sessions_7d - mean_previous_week

    return {
        "student_id": student_id,
        "prediction_time": t0,
        "sessions_7d": sessions_7d,
        "sessions_previous_21d": sessions_previous_21d,
        "sessions_28d": sessions_28d,
        "active_days_28d": eligible["event_time"].dt.floor("D").nunique(),
        "recency_days": recency_days,
        "has_prior_session": has_prior_session,
        "activity_ratio": activity_ratio,
        "activity_trend": activity_trend,
        "mean_duration_28d": eligible["duration_min"].mean(),
    }


# events["event_time"] và ["available_at"] cần là datetime có timezone
# thống nhất; không trộn UTC với timestamp naive.
feature_rows = [
    features_for_snapshot(snapshot, events)
    for snapshot in snapshots.to_dict("records")
]
features = pd.DataFrame(feature_rows)
```

Mã dùng `event_time` và `available_at` đã được chuẩn hóa về cùng múi giờ. Nếu `events` có nhiều loại sự kiện, chỉ chọn `session` theo định nghĩa đã chốt. `mean_duration_28d` có thể missing khi không có phiên hoặc tất cả thời lượng thiếu; không tự thay bằng 0 nếu hai trường hợp có ý nghĩa khác nhau.

### 7.2. Sinh nhãn trong một bước riêng

Nhãn dùng tương lai so với `t0`, nên phải tính **riêng với feature builder**:

```python
def churn_label_for_snapshot(snapshot, events):
    t0 = pd.Timestamp(snapshot["prediction_time"])
    end = t0 + pd.Timedelta(days=7)
    student_id = snapshot["student_id"]

    future_sessions = events.loc[
        (events["student_id"] == student_id)
        & (events["event_type"] == "session")
        & (events["event_time"] >= t0)
        & (events["event_time"] < end)
    ]

    # 1 = không có phiên trong 7 ngày tiếp theo.
    return int(future_sessions.empty)
```

Trong tập huấn luyện, chỉ dùng snapshot có **đầy đủ quan sát đến hết `end`** và dữ liệu sự kiện đã hoàn tất nạp theo quy trình. Khi dự đoán thật, nhãn tương lai chưa biết và tuyệt đối không tham gia tạo feature. Hai hàm tách biệt giúp tránh vô tình đưa `future_sessions` vào dữ liệu đầu vào.

### 7.3. Point-in-time join trong hệ thống dữ liệu

Có thể hình dung phép nối theo điều kiện:

```sql
SELECT
    s.student_id,
    s.prediction_time,
    e.event_type,
    e.event_time,
    e.available_at,
    e.duration_min
FROM snapshots AS s
LEFT JOIN events AS e
    ON e.student_id = s.student_id
   AND e.event_time >= s.prediction_time - INTERVAL '28' DAY
   AND e.event_time < s.prediction_time
   AND e.available_at <= s.prediction_time;
```

Cú pháp `INTERVAL` thay đổi theo hệ quản trị dữ liệu. Đoạn SQL chỉ minh họa logic **as-of join**; trong hệ thống thực tế còn cần chọn phiên bản record có hiệu lực, lọc sự kiện bị xóa/hủy và bảo đảm một sự kiện không bị nhân bản bởi join nhiều-nhiều.

## 8. Các dạng feature leakage thường gặp

**Leakage** xảy ra khi đặc trưng chứa thông tin mà mô hình không được phép biết tại thời điểm dự đoán, hoặc khi quy trình đánh giá làm thông tin từ validation/test ảnh hưởng việc học.

| Dạng leakage | Ví dụ | Cách phòng tránh |
| --- | --- | --- |
| **Target leakage trực tiếp** | Cột `churn_date` hoặc trạng thái cuối cùng được dùng để dự đoán churn trước đó | Loại thông tin hình thành sau kết quả hoặc gần như mã hóa nhãn |
| **Temporal leakage** | Đếm phiên bằng dữ liệu từ `[t0-28d, t0+7d)` thay vì trước `t0` | Dùng cửa sổ nửa mở kết thúc ở `t0` |
| **Availability leakage** | Sự kiện xảy ra trước `t0` nhưng được đồng bộ sau `t0` vẫn được dùng | Lọc `available_at <= t0` |
| **Aggregation leakage** | Tỷ lệ hoàn thành toàn khóa tính trên cả người học tương lai rồi nối cho snapshot cũ | Tính aggregate as-of theo thời gian và nhãn đã trưởng thành |
| **Preprocessing leakage** | Fit median, scaler, PCA hoặc chọn feature trên toàn bộ train+test | Fit trên train/fold train, transform phần còn lại |
| **Target-encoding leakage** | Mã hóa nhóm bằng trung bình nhãn chứa chính hàng đang mã hóa hoặc nhãn tương lai | OOF encoding, smoothing và point-in-time constraints |
| **Entity leakage** | Cùng người học xuất hiện ở cả train và test khi mục tiêu là người mới | Chia theo group nếu cần generalize sang entity chưa thấy |
| **Version leakage** | Dùng metadata khóa học đã sửa sau thời điểm snapshot | Lưu phiên bản và thời gian hiệu lực |

### 8.1. Leakage do cửa sổ thời gian sai

Nếu nhãn churn được xác định bằng hoạt động trong 7 ngày sau `t0`, một đặc trưng `sessions_7d` phải dùng **7 ngày trước `t0`**. Nếu code dùng `event_time <= t0 + 7 days`, đặc trưng sẽ chứa chính các sự kiện quyết định nhãn. Điểm số có thể rất cao nhưng không có ý nghĩa triển khai.

### 8.2. Leakage do aggregate trên toàn bộ dữ liệu

Ví dụ tạo `course_completion_rate` bằng cách lấy tổng số người hoàn thành chia tổng số người đăng ký trong toàn bộ năm. Snapshot từ tháng 2 đã nhận thông tin của tháng 9. Cách đúng là tính tỷ lệ dựa trên các cohort/kết quả đã biết tại thời điểm tương ứng, hoặc dùng một thống kê lịch sử có sẵn trước `t0`.

### 8.3. Leakage do target encoding

Giả sử mã khóa học được thay bằng tỷ lệ churn trung bình của khóa. Nếu tỷ lệ này tính cả nhãn của hàng hiện tại, mô hình có thể nhìn thấy một phần target của chính nó. Trong train, dùng **out-of-fold target encoding**: mỗi fold được mã hóa bằng thống kê từ các fold khác. Trong bài toán thời gian, còn cần bảo đảm các nhãn dùng để tính thống kê đã xảy ra và trưởng thành trước `t0`; OOF ngẫu nhiên đơn thuần chưa đủ.

### 8.4. Feature có tương quan cao với target chưa chắc là leakage

Một đặc trưng như số ngày từ lần hoạt động cuối có thể dự đoán churn tốt và vẫn hợp lệ nếu nó có sẵn tại `t0`. Ngược lại, cột `account_closed_at` có thể có tương quan rất mạnh nhưng chỉ được ghi sau khi churn xảy ra. Cần kiểm tra **nguồn gốc và thời điểm sẵn có**, không chỉ nhìn tương quan hoặc feature importance.

## 9. Chia train, validation và test đúng theo mục tiêu

Feature engineering và đánh giá phải dùng cùng một định nghĩa thời gian. Không thể xây dựng feature point-in-time rồi lại chia dữ liệu ngẫu nhiên làm các snapshot tương lai xuất hiện trong train và snapshot quá khứ xuất hiện trong test mà không cân nhắc mục tiêu triển khai.

### 9.1. Chia theo thời gian khi dự đoán tương lai

Ví dụ:

| Tập | Thời điểm snapshot | Mục đích |
| --- | --- | --- |
| Train | Tháng 1–3 | Học quan hệ từ quá khứ |
| Validation | Tháng 4 | Chọn đặc trưng, siêu tham số và ngưỡng |
| Test | Tháng 5 | Đánh giá cuối trên giai đoạn tương lai |

Các nhãn train/validation phải đủ thời gian trưởng thành. Nếu nhãn dùng 7 ngày tiếp theo, một snapshot ngày 31/03 chỉ có nhãn đầy đủ khi dữ liệu theo dõi ít nhất đến 07/04 (theo quy ước biên đã chọn). Khi tạo split, cần tính đến **label horizon và độ trễ nạp dữ liệu**, không chỉ ngày snapshot.

### 9.2. Chia theo nhóm khi mục tiêu là đối tượng mới

Nếu triển khai cho học viên chưa từng xuất hiện trong train, cần bảo đảm `student_id` không giao nhau giữa train và test. Dùng Group split phù hợp hơn random row split.

Nếu mục tiêu là dự đoán tương lai cho cả học viên cũ lẫn mới, có thể cần kiểm tra hai kịch bản riêng:

- **Known entities in future:** split theo thời gian, chấp nhận người học xuất hiện ở nhiều giai đoạn.
- **Unseen entities:** split theo người học, đánh giá trên nhóm chưa từng có trong train.
- **Future unseen entities:** kết hợp điều kiện thời gian và nhóm, phức tạp hơn nhưng sát một số tình huống triển khai.

Không có một chiến lược split tốt nhất cho mọi sản phẩm. Phải mô phỏng **đúng cách hệ thống sẽ nhận dữ liệu và tạo dự đoán**.

### 9.3. Rolling-origin validation

Khi dữ liệu dài theo thời gian, có thể đánh giá qua nhiều mốc:

- Train đến tháng 2, validate tháng 3.
- Train đến tháng 3, validate tháng 4.
- Train đến tháng 4, validate tháng 5.

Cách này giúp xem chất lượng có ổn định theo giai đoạn hay không. Cần đảm bảo các cửa sổ nhãn không chồng lấn sai quy định và không dùng nhãn chưa trưởng thành trong lần train tương ứng.

## 10. Biến đổi và lựa chọn đặc trưng trong pipeline

Sau khi tạo snapshot đúng thời điểm, cần xử lý missing, category, scale và các phép biến đổi. Mọi bước **học tham số từ dữ liệu** phải được fit trong train/fold train.

### 10.1. Imputation, scaling và encoding

Ví dụ với các cột số và phân loại:

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "sessions_7d",
    "sessions_28d",
    "active_days_28d",
    "recency_days",
    "activity_ratio",
    "activity_trend",
]
categorical_features = [
    "plan_at_prediction",
    "course_level_at_prediction",
]

numeric_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(
        strategy="median",
        add_indicator=True,
    )),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer(transformers=[
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

model = Pipeline(steps=[
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# X_train, y_train đã được tạo bằng snapshot point-in-time.
# X_valid/X_test chỉ được transform bằng tham số học từ train.
model.fit(X_train, y_train)
valid_probability = model.predict_proba(X_valid)[:, 1]
```

`Pipeline` bảo đảm imputer, scaler và encoder được fit khi gọi `model.fit` trên `X_train`; khi dự đoán, các bước đã fit chỉ transform dữ liệu mới. Với cross-validation, đưa toàn pipeline vào cross-validation để mỗi fold tự fit các bước trên fold train.

Nếu dùng feature engineering phụ thuộc lịch sử sự kiện, bước tạo snapshot cũng phải point-in-time. `Pipeline` scikit-learn không tự sửa một bảng feature đã bị rò rỉ từ trước.

### 10.2. Chọn đặc trưng bằng validation

Có thể đánh giá đặc trưng bằng:

- Hiệu năng baseline và hiệu năng khi thêm/bỏ nhóm feature.
- Permutation importance trên validation/test phù hợp.
- Hệ số mô hình tuyến tính sau khi xử lý scale/encoding.
- SHAP hoặc phương pháp giải thích khác nếu phù hợp.
- Độ ổn định của importance qua các fold và giai đoạn.
- Chi phí tạo feature, độ trễ và tỷ lệ thiếu khi chạy production.

Không chọn feature dựa trên điểm test lặp đi lặp lại. Test cuối cần giữ vai trò đánh giá độc lập; nếu dùng nó để chọn cột, chỉnh ngưỡng hoặc thay đổi pipeline, kết quả test không còn là ước lượng cuối độc lập.

### 10.3. Target encoding và thống kê nhóm

Target encoding có thể hữu ích cho biến phân loại nhiều giá trị, nhưng cần quy trình riêng:

1. Trong train, tạo encoding out-of-fold để mỗi hàng không dùng nhãn của chính nó.
2. Với dữ liệu thời gian, chỉ dùng nhãn đã quan sát và đủ trưởng thành trước thời điểm tương ứng.
3. Dùng smoothing để nhóm ít mẫu không tạo tỷ lệ cực đoan.
4. Fit mapping cuối trên toàn bộ train sau khi lựa chọn quy trình.
5. Áp dụng mapping đó cho validation/test; nhóm mới dùng fallback được xác định trước.

Không được dùng `target.mean()` trên toàn bộ tập, rồi thay cho mọi category trong cả train và test.

## 11. Đánh giá một đặc trưng có hữu ích không?

Một đặc trưng chỉ đáng giữ nếu có giá trị trong **bối cảnh triển khai**. Có thể đặt các câu hỏi:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Tính đúng thời điểm | Feature có sẵn tại `t0` không? |
| Chất lượng dữ liệu | Tỷ lệ thiếu, sai định dạng và độ trễ là bao nhiêu? |
| Giá trị dự đoán | Thêm feature có cải thiện validation ổn định không? |
| Độ bền | Quan hệ còn tồn tại qua các tháng, cohort và nhóm không? |
| Giải thích | Có thể giải thích công thức và ý nghĩa cho người dùng không? |
| Công bằng | Feature có làm sai lệch kết quả giữa nhóm người học không? |
| Chi phí | Có thể tính đúng hạn, đủ nhanh và ổn định khi vận hành không? |
| Quyền riêng tư | Có thật sự cần thu thập và lưu feature này không? |

### 11.1. Ablation study

Để đánh giá một nhóm đặc trưng, huấn luyện các mô hình cùng split và cùng quy trình:

- Baseline chỉ dùng thông tin hồ sơ có sẵn tại `t0`.
- Baseline + tương tác 7 ngày.
- Baseline + recency/frequency trong 28 ngày.
- Baseline + xu hướng và đặc trưng lịch.
- Mô hình đầy đủ với những nhóm đã xác nhận.

So sánh các metric phù hợp như ROC-AUC, PR-AUC, log loss, calibration, recall tại mức precision nghiệp vụ hoặc chi phí quyết định. Nếu churn hiếm, accuracy đơn thuần dễ gây hiểu nhầm. Chọn metric theo hành động mà dự đoán hỗ trợ.

Ablation chỉ có ý nghĩa khi các mô hình được đánh giá trên **cùng tập và cùng cách chia**. Chênh lệch nhỏ có thể do biến động lấy mẫu; cần xem nhiều fold/giai đoạn hoặc khoảng bất định, không chỉ một con số.

### 11.2. Phân tích sai số theo bối cảnh

Sau khi đánh giá, kiểm tra lỗi theo:

- Nhóm gói học hoặc loại khóa.
- Thời gian từ khi đăng ký.
- Người học mới và người học lâu năm.
- Mức độ hoạt động lịch sử.
- Nền tảng, thiết bị hoặc khu vực.
- Thời điểm trong năm.

Ví dụ mô hình có recall tốt chung nhưng bỏ sót nhiều học viên mới vì họ chưa có đủ 28 ngày lịch sử. Có thể cần feature `history_days_available`, nhóm “chưa đủ lịch sử” hoặc một baseline riêng cho cold-start. Không nên điền giả các phiên lịch sử chưa tồn tại.

## 12. Theo dõi đặc trưng khi triển khai

Một feature hợp lệ ở giai đoạn huấn luyện vẫn có thể lỗi khi hệ thống chạy thật.

Các chỉ số cần theo dõi:

- **Freshness:** feature được cập nhật lần cuối khi nào?
- **Availability:** tỷ lệ snapshot có đủ feature đúng hạn?
- **Missing rate:** tỷ lệ thiếu thay đổi thế nào theo nhóm và thời gian?
- **Distribution drift:** phân phối feature có thay đổi so với train?
- **Schema drift:** kiểu dữ liệu, đơn vị, category hoặc ý nghĩa trường có thay đổi?
- **Point-in-time violations:** có record `available_at > prediction_time` bị lọt vào feature không?
- **Latency/cost:** thời gian tính feature có đáp ứng SLA không?
- **Prediction/label drift:** chất lượng dự đoán thay đổi khi nhãn thật đã trưởng thành?

Nên lưu metadata cho mỗi feature:

| Trường metadata | Ví dụ |
| --- | --- |
| Tên | `sessions_7d` |
| Đối tượng | Học viên |
| Công thức | Đếm sự kiện `session` trong 7 ngày trước `t0` |
| Cửa sổ | `[t0 - 7d, t0)` |
| Bộ lọc | `available_at <= t0` |
| Nguồn | Event log phiên học |
| Đơn vị | Số phiên |
| Missing semantics | 0 nếu xác nhận không có phiên; missing nếu nguồn không sẵn sàng |
| Cập nhật | Mỗi lần tạo snapshot |
| Phiên bản | Phiên bản định nghĩa feature |

Đặc tả này giúp nhóm kỹ thuật, phân tích dữ liệu và vận hành hiểu cùng một nghĩa của feature. Khi thay công thức, cần version hóa và đánh giá lại mô hình vì ý nghĩa dữ liệu đầu vào có thể đã thay đổi.

## 13. Những lỗi thiết kế đặc trưng thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng sự kiện sau `t0` | Mô hình nhìn thấy tương lai | Giới hạn event time trước `t0` |
| Bỏ qua `available_at` | Dùng dữ liệu đến muộn chưa thể biết | Lọc `available_at <= t0` |
| Cửa sổ feature chồng cửa sổ label | Feature mã hóa trực tiếp kết quả | Dùng observation window và label window riêng |
| Tính aggregate trên toàn bộ dữ liệu | Lộ thông tin cohort tương lai | Point-in-time aggregation |
| Dùng trạng thái cuối cùng của entity | Snapshot lịch sử nhận metadata tương lai | Join theo thời điểm hiệu lực/version |
| Random split với snapshot lặp | Rò rỉ giữa các hàng cùng người | Chia theo thời gian/nhóm đúng mục tiêu |
| Dùng ID làm feature | Mô hình ghi nhớ cá thể | Chỉ dùng ID để join/group nếu không có lý do dự đoán hợp lệ |
| Tạo hàng trăm feature không có giả thuyết | Overfit, khó bảo trì | Thiết kế theo câu hỏi và ablation |
| Tỷ lệ có mẫu số 0 | Inf/NaN hoặc giá trị cực đoan | Quy định missing/zero và smoothing |
| Không theo dõi freshness | Feature stale nhưng mô hình vẫn dự đoán | Monitor cập nhật và SLA |
| Chọn feature bằng test | Test mất độc lập | Chọn bằng train/validation, test một lần cuối |

## 14. Bài tập thực hành

### Bài 1 — Xác định thông tin được phép dùng

Một snapshot của học viên có `prediction_time = 2026-05-01 00:00 UTC`, observation window 28 ngày.

| Sự kiện | `event_time` | `available_at` |
| --- | --- | --- |
| E1 | 2026-04-10 10:00 | 2026-04-10 10:01 |
| E2 | 2026-04-30 22:00 | 2026-05-02 01:00 |
| E3 | 2026-05-01 00:00 | 2026-05-01 00:00 |
| E4 | 2026-04-01 00:00 | 2026-04-01 00:01 |

**Yêu cầu:** Sự kiện nào được dùng để tạo feature tại snapshot này? Giải thích cả điều kiện event time và availability time.

### Bài 2 — Tính feature theo cửa sổ

Tại `t0`, học viên có:

- 4 phiên trong `[t0-7d, t0)`.
- 9 phiên trong `[t0-28d, t0-7d)`.
- Lần hoạt động cuối cách `t0` 2 ngày.
- 6 ngày có hoạt động trong toàn bộ 28 ngày.

**Yêu cầu:** Tính `sessions_28d`, trung bình số phiên mỗi 7 ngày trong 21 ngày trước, `activity_trend` và `activity_ratio` với `alpha=1`.

### Bài 3 — Nhận diện leakage

Một nhóm tạo `course_completion_rate` bằng số học viên hoàn thành khóa chia tổng số học viên đăng ký trong cả năm. Sau đó gắn feature này cho snapshot từ tháng 2.

**Yêu cầu:** Vì sao đây là leakage? Cần thay bằng thống kê nào để phản ánh thông tin đã biết tại snapshot?

### Bài 4 — Chọn chiến lược chia dữ liệu

Một mô hình có hai mục tiêu triển khai:

1. Dự báo churn tuần tới cho học viên hiện tại.
2. Dự báo churn cho học viên mới hoàn toàn chưa xuất hiện trong dữ liệu huấn luyện.

**Yêu cầu:** Nêu chiến lược chia train/test phù hợp cho từng mục tiêu. Nếu muốn đánh giá trên học viên mới trong tương lai, cần kết hợp những điều kiện nào?

### Bài 5 — Thiết kế đặc trưng có ngữ cảnh

Hệ thống muốn dự đoán học viên có nộp bài tập trong 3 ngày tiếp theo hay không. Hãy đề xuất ít nhất 5 feature và ghi cho mỗi feature: công thức, cửa sổ quan sát, thời điểm sẵn có và một nguy cơ leakage cần tránh.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** E1 được dùng: nằm trong `[t0-28d, t0)` và đã có trước `t0`. E2 không dùng vì `available_at` sau `t0`, dù sự kiện đã xảy ra trước đó. E3 không dùng vì nằm đúng biên phải `t0`. E4 không dùng vì nằm ngoài cửa sổ 28 ngày.

**Bài 2:**

- `sessions_28d = 4 + 9 = 13`.
- Trung bình mỗi 7 ngày trong 21 ngày trước là `9 / 3 = 3`.
- `activity_trend = 4 - 3 = 1`.
- `activity_ratio = (4 + 1) / (3 + 1) = 1,25`.
- `recency_days = 2`, `active_days_28d = 6`.

**Bài 3:** Tỷ lệ cả năm có thông tin từ tháng 3–12, chưa tồn tại ở snapshot tháng 2. Cần tính tỷ lệ dựa trên cohort/nhãn đã đủ thời gian theo dõi và đã được ghi nhận trước `t0`, hoặc dùng một thống kê lịch sử point-in-time với quy tắc smoothing. Nếu chưa có dữ liệu lịch sử trưởng thành, có thể dùng prior/baseline đã xác định hoặc để missing.

**Bài 4:** Với học viên hiện tại trong tương lai, dùng split theo thời gian để train ở quá khứ và test ở giai đoạn sau. Với học viên hoàn toàn mới, dùng split theo `student_id` để không giao nhau giữa train và test. Đánh giá học viên mới trong tương lai cần cả hai: test ở giai đoạn tương lai và entity không xuất hiện trong train; nhãn cũng phải đủ thời gian trưởng thành.

**Bài 5:** Ví dụ: số bài được giao trong 7 ngày trước `t0`; số bài đã nộp trước `t0`; số ngày từ lần nộp gần nhất; tỷ lệ nộp trong số bài có deadline trước `t0`; số phiên học liên quan đến nội dung bài; mức độ khó của bài theo phiên bản đã công bố trước `t0`. Mỗi feature phải chỉ dùng assignment, submission và metadata có `available_at <= t0`; không dùng trạng thái “đã nộp” được cập nhật sau `t0` hoặc kết quả của 3 ngày tương lai vốn dùng để tạo nhãn.

</details>

## 15. Bảng kiểm thiết kế đặc trưng trước khi huấn luyện

- [ ] Đã xác định đối tượng dự đoán, grain của một hàng và thời điểm `t0`.
- [ ] Đã định nghĩa nhãn và cửa sổ dự báo tách biệt với cửa sổ feature.
- [ ] Đã thống nhất múi giờ và quy tắc biên cửa sổ `[a,b)`.
- [ ] Đã phân biệt `event_time` với `available_at` và thời điểm hiệu lực của phiên bản dữ liệu.
- [ ] Mọi feature chỉ sử dụng thông tin có sẵn tại `t0`.
- [ ] Đặc trưng bối cảnh người học, nội dung, tương tác, lịch và trạng thái có ngữ nghĩa rõ.
- [ ] Feature đếm/tỷ lệ/recency/trend có cửa sổ, mẫu số và quy tắc missing cụ thể.
- [ ] Aggregate theo nhóm và target encoding không sử dụng nhãn tương lai hoặc nhãn của chính hàng đang mã hóa.
- [ ] Đã kiểm tra temporal, target, availability, aggregation và entity leakage.
- [ ] Chiến lược split phản ánh đúng mục tiêu: tương lai, entity mới hoặc cả hai.
- [ ] Imputer, scaler, encoder, feature selector và ngưỡng học từ dữ liệu chỉ fit trên train/fold train.
- [ ] Đã đánh giá ablation, độ ổn định qua thời gian/nhóm và sai số theo bối cảnh.
- [ ] Đã ghi metadata, nguồn, công thức, cửa sổ, đơn vị và phiên bản cho từng feature.
- [ ] Đã có giám sát freshness, missing rate, drift, latency và vi phạm point-in-time sau triển khai.

**Ghi nhớ:** Một feature tốt không chỉ là một cột có tương quan với nhãn. Nó phải mô tả đúng **bối cảnh của đối tượng**, được tính từ **thông tin thực sự sẵn có tại thời điểm dự đoán**, có công thức và cửa sổ rõ ràng, đồng thời được đánh giá trên cách chia dữ liệu mô phỏng đúng môi trường triển khai. Feature engineering đúng thời điểm giúp mô hình học từ quá khứ để dự đoán tương lai, thay vì vô tình đọc trước đáp án.


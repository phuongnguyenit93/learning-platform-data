# Đặc trưng hành vi theo phiên, tần suất và thời gian kể từ sự kiện

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **event, session, frequency, recency** và cách chuyển log sự kiện thành đặc trưng cho mô hình học máy.
2. Xác định đơn vị phân tích, khóa nhóm, mốc dự đoán và cửa sổ thời gian để tạo đặc trưng hành vi nhất quán.
3. Xây dựng đặc trưng theo phiên như số phiên, số sự kiện mỗi phiên, thời lượng quan sát, khoảng cách giữa phiên và mức độ đa dạng hoạt động.
4. Tính đặc trưng tần suất theo cửa sổ 1 ngày, 7 ngày, 30 ngày; đặc trưng recency như thời gian từ lần hoạt động gần nhất.
5. Phân biệt **số lượng tuyệt đối** với **tốc độ đã chuẩn hóa theo thời gian quan sát**, tránh nhầm người có lịch sử dài với người hoạt động thường xuyên.
6. Tạo đặc trưng chỉ từ sự kiện có sẵn tại thời điểm dự đoán, xử lý timestamp, trùng lặp, phiên bị ngắt và dữ liệu nhiều thiết bị mà không gây rò rỉ tương lai.
7. Đánh giá đặc trưng bằng baseline, kiểm tra chất lượng dữ liệu và phân tích lỗi theo nhóm/cohort.

Bài thuộc chương **Đặc trưng theo miền** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình cổ điển, log sự kiện là nguồn dữ liệu quan trọng. Tuy nhiên, mô hình thường không học trực tiếp từ hàng triệu dòng log rời rạc; ta cần tổng hợp chúng thành những đặc trưng có ý nghĩa tại **một mốc dự đoán cụ thể**.

## 1. Từ log sự kiện đến đặc trưng hành vi

Một nền tảng học tập có thể ghi nhận các sự kiện như:

| learner_id | course_id | event_time (UTC) | event_type | event_id |
|---|---|---|---|---|
| L01 | C10 | 2026-10-01 08:00 | login | E001 |
| L01 | C10 | 2026-10-01 08:05 | open_lesson | E002 |
| L01 | C10 | 2026-10-01 08:17 | submit_quiz | E003 |
| L01 | C10 | 2026-10-01 09:10 | open_lesson | E004 |
| L01 | C10 | 2026-10-03 20:00 | watch_video | E005 |

Mỗi dòng là một **event** (sự kiện) được hệ thống ghi nhận tại một thời điểm. Một sự kiện thường có:

- Định danh người dùng hoặc đối tượng phát sinh hành vi.
- Đối tượng/ngữ cảnh liên quan như khóa học, bài học, phiên làm việc hoặc thiết bị.
- Thời điểm xảy ra, kèm múi giờ hoặc quy ước UTC.
- Loại sự kiện và các thuộc tính bổ sung.
- ID sự kiện để kiểm tra trùng lặp và truy vết nguồn.

Từ chuỗi sự kiện, ta tạo các nhóm đặc trưng:

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| **Session** | Hành vi được gom thành những phiên nào? | Số phiên trong 7 ngày, số sự kiện/phiên |
| **Frequency** | Một hành vi xảy ra bao nhiêu lần trong khoảng thời gian? | Số lần mở bài trong 7 ngày |
| **Recency** | Lần gần nhất xảy ra cách hiện tại bao lâu? | Số giờ từ lần nộp bài gần nhất |
| **Intensity** | Mức hoạt động trong thời gian quan sát? | Số sự kiện/ngày có hoạt động |
| **Regularity** | Hành vi đều đặn hay dồn vào một thời điểm? | Khoảng cách trung vị giữa các phiên |
| **Diversity** | Người học có sử dụng nhiều loại hoạt động không? | Số loại event khác nhau trong 30 ngày |

Các nhóm này bổ sung cho nhau. Một người có 20 sự kiện trong một ngày rồi không quay lại có **frequency** cao ở cửa sổ một ngày nhưng **recency** tăng nhanh; một người có 20 sự kiện trải đều trong 10 ngày có thể có nhịp học ổn định hơn.

## 2. Xác định đơn vị phân tích và mốc dự đoán

Trước khi tính đặc trưng, phải xác định một dòng trong bảng feature đại diện cho điều gì:

- Một **người học** tại một thời điểm?
- Một cặp **người học–khóa học** tại một thời điểm?
- Một người học tại mỗi đầu tuần?
- Một phiên học hoặc một yêu cầu hỗ trợ?

Ví dụ trong bài, ta chọn đơn vị **(learner_id, course_id, prediction_time)**. Mỗi dòng đặc trưng mô tả hành vi của người học trong một khóa tại mốc \(t_0\).

Giả sử mục tiêu là dự báo nguy cơ người học **không có hoạt động học trong 14 ngày tiếp theo**:

\[
\text{Feature window}=[t_0-7\text{ ngày},t_0),
\qquad
\text{Label window}=[t_0,t_0+14\text{ ngày}].
\]

Đặc trưng chỉ được dùng sự kiện xảy ra **trước \(t_0\)**. Nhãn được xác định sau mốc \(t_0\). Việc chia cửa sổ như vậy giúp tách thông tin đầu vào khỏi kết quả tương lai.

~~~mermaid
flowchart LR
    A["t0 - 7 ngày"] --> B["Cửa sổ đặc trưng<br/>event, session, frequency, recency"]
    B --> C["t0<br/>Mốc dự đoán"]
    C --> D["Cửa sổ nhãn 14 ngày<br/>xác định có/không hoạt động"]
    D --> E["Nhãn dùng để huấn luyện/đánh giá"]
~~~

**Không được** tính \`last_event_time\`, số phiên hoặc thời lượng bằng cách nhìn toàn bộ log rồi mới cắt theo mốc dự đoán. Làm như vậy có thể đưa sự kiện trong tương lai vào đặc trưng, tạo **temporal leakage**.

### Chọn khóa nhóm để gom sự kiện

Session có thể được định nghĩa theo:

- Người học: mọi hoạt động của người đó được gom chung.
- Người học–khóa học: phiên riêng trong từng khóa.
- Người học–khóa học–thiết bị: tách phiên theo thiết bị.

Không có một khóa đúng cho mọi bài toán. Nếu người học chuyển từ điện thoại sang máy tính trong cùng một buổi, gom theo thiết bị có thể chia một trải nghiệm thành hai phiên. Ngược lại, nếu hai khóa có quy trình học độc lập, gom chỉ theo người học có thể trộn hoạt động của hai khóa. Hãy chọn khóa phù hợp với **đơn vị hành vi mà mô hình cần dự đoán**.

## 3. Session là gì và chia phiên như thế nào?

**Session (phiên hoạt động)** là một nhóm sự kiện được xem như một đợt tương tác liên tục theo quy tắc đã định. Một cách phổ biến là dùng **inactivity gap**:

> Nếu khoảng cách giữa hai sự kiện liên tiếp của cùng một khóa nhóm lớn hơn ngưỡng \(\Delta\), bắt đầu một session mới.

Ví dụ chọn \(\Delta=30\) phút:

| Thời điểm | Sự kiện | Khoảng cách so với sự kiện trước | Session |
|---|---|---:|---|
| 08:00 | login | — | S1 |
| 08:05 | open_lesson | 5 phút | S1 |
| 08:17 | submit_quiz | 12 phút | S1 |
| 09:10 | open_lesson | 53 phút | S2 |
| 09:22 | watch_video | 12 phút | S2 |
| 20:00 hôm sau | open_lesson | hơn 10 giờ | S3 |

Ngưỡng 30 phút chỉ là **giả định minh họa**, không phải quy tắc phổ quát. Một nền tảng có bài đọc dài, video chạy nền hoặc hoạt động ngoại tuyến có thể cần ngưỡng khác. Nên chọn ngưỡng dựa trên định nghĩa sản phẩm, kiểm tra log và phân tích độ nhạy.

### Công thức chia session

Với các sự kiện đã sắp xếp theo thời gian trong từng khóa nhóm \(g\), gọi \(t_i\) là timestamp của sự kiện thứ \(i\):

\[
\operatorname{gap}_i=t_i-t_{i-1}.
\]

Đặt:

\[
\operatorname{newSession}_i=
\begin{cases}
1,&i=1,\\
1,&\operatorname{gap}_i>\Delta,\\
0,&\text{còn lại}.
\end{cases}
\]

ID phiên có thể được tạo bằng tổng tích lũy:

\[
\operatorname{sessionId}_i
=\sum_{j\le i}\operatorname{newSession}_j.
\]

### Đặc trưng theo session

Với session \(s\):

- **Event count:** số sự kiện trong phiên.
- **Session span:** thời gian từ sự kiện đầu đến sự kiện cuối.
- **Active event types:** số loại sự kiện khác nhau.
- **Quiz attempts/session:** số lần thử bài trong phiên.
- **Inter-session gap:** thời gian từ phiên trước đến phiên hiện tại.
- **Completion ratio:** tỷ lệ hoạt động hoàn tất so với hoạt động bắt đầu, nếu định nghĩa event và quan hệ tương ứng rõ ràng.

**Session span không phải thời gian học tập thực.** Nếu phiên có hai sự kiện cách nhau 25 phút nhưng người học chỉ tương tác ở đầu và cuối, span là 25 phút trong khi thời gian tương tác có thể ngắn hơn. Chỉ gọi là “thời gian học” khi nguồn có phép đo đáng tin cậy về thời gian tương tác hoặc có quy tắc loại thời gian idle đã được xác minh.

## 4. Đặc trưng frequency: đếm hành vi trong cửa sổ

Frequency đo số lần một hành vi xảy ra trong một khoảng thời gian. Với loại sự kiện \(k\), người học \(u\), khóa \(c\), cửa sổ \(W\) kết thúc tại \(t_0\):

\[
\operatorname{freq}_{u,c,k}(W,t_0)
=\sum_i
\mathbf{1}[u_i=u,c_i=c,e_i=k,\ t_0-W\le t_i<t_0].
\]

Ví dụ:

- \`login_count_1d\`: số lần đăng nhập trong 1 ngày.
- \`lesson_open_count_7d\`: số lần mở bài trong 7 ngày.
- \`quiz_submit_count_30d\`: số lần nộp quiz trong 30 ngày.
- \`video_watch_count_7d\`: số sự kiện xem video trong 7 ngày.
- \`unique_lessons_30d\`: số bài học khác nhau đã mở trong 30 ngày.

### Count và rate không giống nhau

Số sự kiện tuyệt đối có thể tăng chỉ vì một người có **thời gian quan sát dài hơn**. Cần cân nhắc mẫu số:

\[
\operatorname{eventRate}
=\frac{\text{số sự kiện trong cửa sổ}}
{\text{số ngày quan sát hợp lệ}}.
\]

Ví dụ:

| Người học | Số lần mở bài trong 7 ngày | Ngày có log hợp lệ | Số lần/ngày có log |
|---|---:|---:|---:|
| A | 14 | 7 | 2,0 |
| B | 8 | 2 | 4,0 |

A có count cao hơn, nhưng B có rate cao hơn trong những ngày được quan sát. Tuy nhiên, **ngày có log** không nhất thiết bằng ngày có cơ hội học; mẫu số cần phản ánh đúng thời gian được theo dõi và mục tiêu nghiệp vụ.

### Frequency theo loại sự kiện và tỷ trọng

Ngoài count từng loại, có thể tạo:

\[
\operatorname{share}_{k}
=\frac{\operatorname{count}(k)}
{\sum_j\operatorname{count}(j)}
\]

Ví dụ tỷ trọng sự kiện nộp quiz trên tổng sự kiện học tập. Tỷ trọng giúp so cơ cấu hoạt động giữa người có quy mô sự kiện khác nhau, nhưng nếu tổng số sự kiện bằng 0 thì tỷ lệ không xác định; cần để missing hoặc quy ước riêng kèm cờ không có hoạt động, không chia cho 0.

## 5. Đặc trưng recency: thời gian kể từ sự kiện gần nhất

Recency đo một sự kiện đã xảy ra **cách mốc dự đoán bao lâu**:

\[
\boxed{\operatorname{recency}_k(t_0)
=t_0-\max\{t_i:e_i=k,\ t_i<t_0\}.}
\]

Ví dụ:

- \`hours_since_last_login\`: số giờ từ lần đăng nhập gần nhất.
- \`days_since_last_quiz\`: số ngày từ lần nộp quiz gần nhất.
- \`days_since_last_lesson\`: số ngày từ lần mở bài gần nhất.
- \`days_since_last_completion\`: số ngày từ lần hoàn thành nội dung gần nhất.

Nếu chưa từng có sự kiện loại \(k\), recency **không phải 0**. Có thể biểu diễn:

- \`has_ever_quiz = 0\`.
- \`days_since_last_quiz = NaN\` (hoặc giá trị sentinel đã định nghĩa rõ và được xử lý nhất quán).

Việc điền recency bằng một số rất lớn tùy tiện có thể khiến mô hình hiểu nhầm khoảng thời gian chưa từng xảy ra với khoảng thời gian rất dài kể từ sự kiện cuối. Một cờ \`has_event\` giúp phân biệt hai trường hợp.

### Recency và frequency bổ sung nhau

| Tình huống | Frequency 7 ngày | Recency | Cách diễn giải |
|---|---:|---:|---|
| Người A vừa học nhiều | 18 | 1 giờ | Hoạt động gần đây, tần suất cao |
| Người B từng học nhiều nhưng đã dừng | 2 | 6 ngày | Tần suất hiện tại thấp, sự kiện gần nhất đã lâu |
| Người C chưa từng làm quiz | 0 | Không xác định | Không có lịch sử sự kiện quiz |

Chỉ dùng count có thể không phân biệt A và B nếu cùng tổng sự kiện trong cửa sổ rộng; chỉ dùng recency lại bỏ qua tần suất trước đó. Kết hợp cả hai thường cung cấp bức tranh hành vi tốt hơn.

## 6. Đặc trưng regularity, intensity và thay đổi theo thời gian

Ngoài ba nhóm session/frequency/recency, có thể xây thêm các đặc trưng:

| Đặc trưng | Cách tính | Ý nghĩa |
|---|---|---|
| Active days | Số ngày khác nhau có sự kiện | Độ phủ hoạt động theo lịch |
| Sessions per active day | Số session / số ngày có hoạt động | Mức độ chia phiên trong ngày hoạt động |
| Median inter-session gap | Trung vị khoảng cách giữa các phiên | Nhịp quay lại |
| Mean/median session span | Trung bình/trung vị thời lượng span | Độ dài đợt tương tác quan sát |
| Event diversity | Số loại event khác nhau | Độ đa dạng hoạt động |
| Weekend share | Tỷ trọng hoạt động cuối tuần | Khác biệt lịch học |
| Night activity share | Tỷ trọng hoạt động trong khung giờ đêm | Thói quen thời gian, cần múi giờ đúng |
| Frequency trend | Count 7 ngày gần nhất so với 7 ngày trước đó | Xu hướng tăng/giảm gần đây |

Ví dụ xu hướng:

\[
\operatorname{activityTrend}
=\operatorname{count}_{7d\ recent}
-\operatorname{count}_{7d\ previous}.
\]

Hoặc tỷ lệ:

\[
\operatorname{activityRatio}
=\frac{\operatorname{count}_{7d\ recent}+\epsilon}
{\operatorname{count}_{7d\ previous}+\epsilon},
\]

với \(\epsilon>0\) nhỏ được định nghĩa rõ để tránh chia cho 0. Khi cả hai cửa sổ đều bằng 0, ratio có thể bằng 1 theo quy ước nhưng không nên diễn giải là hoạt động ổn định; cần thêm count hoặc cờ không hoạt động.

### Chú ý về thời gian trong ngày

Timestamp cần được chuẩn hóa về một chuẩn lưu trữ (thường UTC), nhưng đặc trưng như giờ học/ngày trong tuần phải dùng **múi giờ phù hợp với người học hoặc sản phẩm**. Một sự kiện lúc 17:00 UTC có thể là ban đêm tại nơi người học sinh sống. Cần xác định timezone có sẵn tại \(t_0\); không suy ra múi giờ từ thông tin tương lai.

## 7. Ví dụ tính tay từ log sự kiện

Giả sử cùng một người học L01 trong khóa C10, mốc dự đoán:

\[
t_0=\text{2026-10-04 00:00 UTC}
\]

Ngưỡng chia session \(\Delta=30\) phút, cửa sổ feature là 7 ngày trước \(t_0\). Log đã được kiểm tra không trùng event ID:

| Event | Thời điểm UTC | Loại |
|---|---|---|
| E1 | 2026-10-01 08:00 | login |
| E2 | 2026-10-01 08:05 | open_lesson |
| E3 | 2026-10-01 08:17 | submit_quiz |
| E4 | 2026-10-01 09:10 | open_lesson |
| E5 | 2026-10-01 09:22 | watch_video |
| E6 | 2026-10-03 20:00 | open_lesson |

Chia phiên:

- **S1:** E1, E2, E3 vì các khoảng cách là 5 và 12 phút.
- **S2:** E4, E5 vì E4 cách E3 53 phút, lớn hơn 30 phút; E5 cách E4 12 phút.
- **S3:** E6 vì cách E5 hơn một ngày.

Đặc trưng tại \(t_0\):

| Đặc trưng | Giá trị | Diễn giải |
|---|---:|---|
| \`event_count_7d\` | 6 | Sáu sự kiện trong cửa sổ |
| \`session_count_7d\` | 3 | Ba phiên |
| \`active_days_7d\` | 2 | Hoạt động trong ngày 1 và ngày 3 tháng 10 |
| \`avg_events_per_session_7d\` | 2 | Trung bình hai sự kiện mỗi phiên |
| \`median_session_span_min\` | 12 | Span của S1 là 17 phút, S2 là 12 phút, S3 là 0; median là 12 |
| \`hours_since_last_event\` | 4 | Từ 20:00 ngày 3 đến 00:00 ngày 4 |
| \`open_lesson_count_7d\` | 3 | E2, E4 và E6 |
| \`quiz_submit_count_7d\` | 1 | Một lần nộp quiz |
| \`event_types_7d\` | 4 | login, open_lesson, submit_quiz, watch_video |

**Kiểm tra lại count theo loại:** có 1 login, 3 open_lesson, 1 submit_quiz và 1 watch_video; tổng bằng 6. Đây là bước đối chiếu đơn giản nhưng giúp phát hiện lỗi cộng thiếu sự kiện.

## 8. Xây dựng bảng đặc trưng tại một mốc dự đoán

Một bảng feature thường có cấu trúc:

| learner_id | course_id | prediction_time | event_count_7d | session_count_7d | active_days_7d | hours_since_last_event | quiz_count_7d |
|---|---|---|---:|---:|---:|---:|---:|
| L01 | C10 | 2026-10-04 00:00Z | 6 | 3 | 2 | 4 | 1 |
| L02 | C10 | 2026-10-04 00:00Z | 0 | 0 | 0 | 120 | 0 |
| L03 | C11 | 2026-10-04 00:00Z | 4 | 2 | 3 | 8 | 2 |

L02 có thể có lịch sử hoạt động trước cửa sổ 7 ngày, nên \`hours_since_last_event=120\`; nếu chưa từng có sự kiện thì recency là missing và cần cờ riêng.

### Cách tạo snapshot

Với mỗi mốc \(t_0\):

1. Lấy các sự kiện có timestamp **nhỏ hơn \(t_0\)**.
2. Chuẩn hóa timestamp, xử lý ID trùng theo quy tắc nguồn.
3. Chia session trên lịch sử hợp lệ theo khóa nhóm.
4. Chọn các sự kiện thuộc cửa sổ feature, ví dụ \([t_0-7d,t_0)\).
5. Tổng hợp count, session, active days, recency, diversity.
6. Ghép thông tin tĩnh đã biết tại \(t_0\) như loại khóa, cohort hoặc ngày đăng ký.
7. Gắn nhãn từ cửa sổ tương lai sau \(t_0\) ở bảng riêng, rồi ghép bằng khóa và mốc dự đoán.

Không dùng \`inner join\` một cách vô thức nếu nó làm mất những người không có event trong cửa sổ. Nếu mục tiêu là dự báo cho **mọi người đăng ký**, cần giữ cả người không hoạt động và biểu diễn count bằng 0 cùng cờ lịch sử phù hợp.

## 9. Python: chia session và tổng hợp frequency/recency

Ví dụ sử dụng pandas. Giả định DataFrame \`events\` có các cột \`learner_id\`, \`course_id\`, \`event_id\`, \`event_time\`, \`event_type\`; timestamp có thể chuyển về UTC. Dữ liệu đã được giới hạn quyền truy cập và chỉ chứa những trường cần thiết.

~~~python
import numpy as np
import pandas as pd

GROUP_KEYS = ["learner_id", "course_id"]
SESSION_GAP = pd.Timedelta(minutes=30)  # tham số minh họa


def build_behavior_features(events: pd.DataFrame,
                             prediction_time: str) -> pd.DataFrame:
    t0 = pd.Timestamp(prediction_time)
    if t0.tzinfo is None:
        raise ValueError("prediction_time phải có timezone.")
    t0 = t0.tz_convert("UTC")

    data = events.copy()
    data["event_time"] = pd.to_datetime(
        data["event_time"], utc=True, errors="coerce"
    )
    required_columns = GROUP_KEYS + ["event_id", "event_time", "event_type"]
    if data[required_columns].isna().any().any():
        raise ValueError("Thiếu khóa nhóm, event_id, event_time hoặc event_type.")

    # ID trùng chỉ được loại nếu event_id thực sự là khóa duy nhất
    # và nguồn xác nhận các bản ghi trùng là cùng một sự kiện.
    data = data.sort_values(GROUP_KEYS + ["event_time", "event_id"])
    data = data.drop_duplicates("event_id", keep="first")

    # Chặn mọi sự kiện tại hoặc sau mốc dự đoán.
    history = data.loc[data["event_time"] < t0].copy()
    if history.empty:
        return pd.DataFrame(columns=GROUP_KEYS + [
            "last_event_time", "hours_since_last_event",
            "event_count_7d", "active_days_7d", "session_count_7d",
            "event_types_7d", "median_session_span_7d_min",
            "has_history", "prediction_time",
        ])

    # 1. Chia session trên lịch sử trước t0.
    previous_time = history.groupby(GROUP_KEYS)["event_time"].shift()
    gap = history["event_time"] - previous_time
    history["new_session"] = previous_time.isna() | gap.gt(SESSION_GAP)
    history["session_no"] = (
        history.groupby(GROUP_KEYS)["new_session"].cumsum()
    )

    # 2. Tạo khóa phiên và thống kê phiên.
    session_keys = GROUP_KEYS + ["session_no"]
    sessions = history.groupby(session_keys).agg(
        session_start=("event_time", "min"),
        session_end=("event_time", "max"),
        events_in_session=("event_id", "nunique"),
    ).reset_index()
    sessions["session_span_min"] = (
        sessions["session_end"] - sessions["session_start"]
    ).dt.total_seconds() / 60.0

    # 3. Chỉ giữ sự kiện trong cửa sổ 7 ngày để tính frequency.
    window_start = t0 - pd.Timedelta(days=7)
    recent = history.loc[history["event_time"] >= window_start].copy()

    if recent.empty:
        recent_features = pd.DataFrame(columns=GROUP_KEYS + [
            "event_count_7d", "active_days_7d", "session_count_7d",
            "event_types_7d", "median_session_span_7d_min",
        ])
    else:
        recent_features = recent.groupby(GROUP_KEYS).agg(
            event_count_7d=("event_id", "nunique"),
            active_days_7d=("event_time",
                            lambda s: s.dt.floor("D").nunique()),
            session_count_7d=("session_no", "nunique"),
            event_types_7d=("event_type", "nunique"),
        ).reset_index()

        # Frequency theo loại sự kiện.
        event_counts = (
            recent.pivot_table(
                index=GROUP_KEYS,
                columns="event_type",
                values="event_id",
                aggfunc="nunique",
                fill_value=0,
            )
            .add_prefix("count_7d_")
            .reset_index()
        )
        recent_features = recent_features.merge(
            event_counts, on=GROUP_KEYS, how="left"
        )

        # Session span trong cửa sổ: tính trên các event thuộc cửa sổ,
        # không dùng sự kiện sau t0.
        recent_session = recent.groupby(
            session_keys
        ).agg(
            span_in_window_min=("event_time",
                                lambda s: (
                                    s.max() - s.min()
                                ).total_seconds() / 60.0)
        ).reset_index()
        session_summary = recent_session.groupby(GROUP_KEYS).agg(
            median_session_span_7d_min=("span_in_window_min", "median")
        ).reset_index()
        recent_features = recent_features.merge(
            session_summary, on=GROUP_KEYS, how="left"
        )

    # 4. Recency tính từ toàn bộ lịch sử trước t0.
    last_event = history.groupby(GROUP_KEYS).agg(
        last_event_time=("event_time", "max")
    ).reset_index()
    last_event["hours_since_last_event"] = (
        t0 - last_event["last_event_time"]
    ).dt.total_seconds() / 3600.0

    # 5. Ghép kết quả. Không có event trong 7 ngày => count = 0.
    result = last_event.merge(
        recent_features, on=GROUP_KEYS, how="left"
    )
    count_columns = [
        c for c in result.columns
        if c.startswith("event_count_")
        or c.startswith("session_count_")
        or c.startswith("active_days_")
        or c.startswith("event_types_")
        or c.startswith("count_7d_")
    ]
    result[count_columns] = result[count_columns].fillna(0)

    result["has_history"] = 1
    result["prediction_time"] = t0
    return result


# Ví dụ:
# features = build_behavior_features(
#     events, "2026-10-04T00:00:00Z"
# )
# print(features.head())
~~~

### Những giả định trong mã

- Session được chia theo **người học–khóa học**, ngưỡng gap 30 phút.
- \`event_id\` là ID duy nhất toàn bảng. Nếu ID chỉ duy nhất trong từng nguồn hoặc từng thiết bị, phải dùng khóa ghép thích hợp; không xóa trùng chỉ vì timestamp giống nhau.
- Recency lấy sự kiện cuối **trước \(t_0\)**; frequency lấy sự kiện trong 7 ngày trước \(t_0\).
- Nếu không có sự kiện trong 7 ngày nhưng có lịch sử cũ, count bằng 0 và recency vẫn có giá trị.
- Nếu một người chưa từng có sự kiện, người đó không xuất hiện trong \`last_event\`; khi tạo bảng đối tượng mục tiêu, cần **left join từ danh sách learner–course đủ điều kiện** để giữ người không có lịch sử, đặt count 0, recency missing và \`has_history=0\`.
- \`session_span_in_window\` là span giữa event đầu/cuối trong cửa sổ, không phải thời gian tương tác thực.

Mã trên là ví dụ tạo feature cho **một mốc \(t_0\)**. Nếu có nhiều snapshot theo ngày/tuần, cần xây dựng quy trình tạo snapshot hiệu quả và kiểm tra riêng từng mốc, tránh tính lại bằng dữ liệu tương lai.

## 10. Chọn cửa sổ thời gian và chuẩn hóa tần suất

Các cửa sổ phổ biến:

| Cửa sổ | Có thể phản ánh | Hạn chế |
|---|---|---|
| 1 ngày | Hành vi rất gần, phản ứng tức thời | Nhiễu và số 0 nhiều |
| 7 ngày | Nhịp hoạt động theo tuần | Có thể nhạy với ngày nghỉ/lịch học |
| 30 ngày | Xu hướng rộng hơn | Làm mờ thay đổi gần đây |
| Từ khi đăng ký | Tổng lịch sử tích lũy | Phụ thuộc thời gian đã tham gia |

Có thể kết hợp nhiều cửa sổ:

- \`events_1d\`, \`events_7d\`, \`events_30d\`.
- \`sessions_7d\`, \`sessions_30d\`.
- \`days_since_last_event\`.
- \`events_7d / max(1, observed_days_7d)\`.

### Hiệu chỉnh theo thời gian tham gia

Người học đăng ký 90 ngày có cơ hội tạo nhiều sự kiện hơn người mới đăng ký 3 ngày. Count tích lũy từ khi đăng ký thường cần xem cùng:

- \`days_since_enrollment\`.
- \`observed_days\` trong cửa sổ.
- \`events_per_observed_day\`.
- \`sessions_per_active_day\`.

Không dùng \`days_since_enrollment\` thay cho số ngày thực sự có thể quan sát nếu hệ thống bị gián đoạn hoặc người học chưa có quyền truy cập. Mẫu số phải là **thời gian có cơ hội ghi nhận hợp lệ**, không phải một con số thuận tiện.

### So sánh các cửa sổ

Giả sử:

| Người học | Event 7 ngày gần nhất | Event 7 ngày trước đó |
|---|---:|---:|
| A | 2 | 10 |
| B | 8 | 7 |
| C | 0 | 0 |

Đặc trưng chênh lệch:

- A: \(2-10=-8\), hoạt động giảm mạnh.
- B: \(8-7=1\), tương đối ổn định/tăng nhẹ.
- C: \(0-0=0\), nhưng không có hoạt động ở cả hai cửa sổ; chênh lệch bằng 0 **không có nghĩa là nhịp học ổn định**.

Nên giữ cả count từng cửa sổ và cờ \`no_activity_both_windows\` hoặc đặc trưng recency để diễn giải đúng.

## 11. Timestamp, dữ liệu trùng và session bị cắt

### Múi giờ và thứ tự sự kiện

- Chuẩn hóa timestamp về UTC khi lưu/truyền.
- Xác định timezone nghiệp vụ khi tạo đặc trưng theo giờ địa phương.
- Xử lý timestamp không parse được như lỗi dữ liệu cần báo cáo, không âm thầm coi thành thời điểm hiện tại.
- Sắp xếp ổn định theo khóa nhóm, timestamp và tie-breaker có ý nghĩa như event ID.

Hai sự kiện có cùng timestamp không nhất thiết trùng; có thể do độ phân giải thời gian chỉ đến giây hoặc hai hệ thống ghi đồng thời. Chỉ deduplicate khi có định danh hoặc quy tắc nguồn đủ chắc chắn.

### Retry và event trùng

Một hành động gửi lên có thể được retry khi mạng chập chờn. Nếu backend ghi mỗi lần retry thành một event mới, frequency bị phóng đại. Cần:

- Dùng idempotency key/event ID từ nguồn nếu có.
- Xác định sự kiện nào là bản ghi retry, bản ghi nào là hành động thực.
- Lưu số bản ghi bị loại trùng và lý do.
- Không xóa hai hành động hợp lệ chỉ vì chúng có cùng nội dung và thời gian gần nhau.

### Session qua ranh giới cửa sổ

Một phiên bắt đầu trước \(t_0-7d\) và tiếp tục trong cửa sổ 7 ngày. Có hai cách định nghĩa:

1. Đếm phiên nếu có ít nhất một event trong cửa sổ; các thống kê trong cửa sổ chỉ dùng event nằm trong cửa sổ.
2. Chỉ đếm phiên có thời điểm bắt đầu nằm trong cửa sổ.

Hai cách cho kết quả khác nhau. Hãy chọn theo ý nghĩa sản phẩm và ghi vào feature specification. Với cách 1, một phiên có thể bắt đầu trước cửa sổ; không nên diễn giải nó như một phiên mới hoàn toàn trong tuần.

### Session chưa kết thúc

Ở thời điểm \(t_0\), phiên gần nhất có thể vẫn đang tiếp diễn. Không cần đợi biết sự kiện tương lai mới tạo feature; có thể dùng:

- Số sự kiện trong phiên đến \(t_0\).
- Span quan sát đến sự kiện cuối trước \(t_0\).
- Thời gian từ event cuối đến \(t_0\).

Không dùng **thời điểm kết thúc phiên trong tương lai** để tính đặc trưng tại \(t_0\). Nếu hệ thống cần session duration cuối cùng, chỉ có thể dùng cho phân tích sau phiên hoặc nhãn, không phải feature trước khi phiên kết thúc.

## 12. Kiểm soát leakage và chất lượng đặc trưng

### Những lỗi dễ gặp

| Lỗi | Ví dụ | Hậu quả |
|---|---|---|
| Nhìn tương lai | Dùng last_event_time từ toàn bộ lịch sử, gồm event sau \(t_0\) | Feature tiết lộ kết quả |
| Session chưa đóng | Dùng thời lượng phiên cuối cùng khi phiên còn tiếp diễn | Dùng thông tin tương lai |
| Cửa sổ nhãn chồng lấn | Tạo nhiều snapshot gần nhau và nhãn 14 ngày trùng phần lớn | Train/test có thể chia sẻ kết quả tương lai |
| Trùng người giữa split | Snapshot của cùng learner ở train và test | Metric quá lạc quan nếu mục tiêu là người học mới |
| Dữ liệu event đến trễ | Sự kiện xảy ra trước \(t_0\) nhưng được ingest sau \(t_0\) | Pipeline offline dùng thông tin không có ở online |
| Thay đổi định nghĩa session | Train dùng 30 phút, production dùng 60 phút | Feature skew |
| Thiếu cơ hội quan sát | Count thấp vì nguồn log mất kết nối | Mô hình nhầm lỗi ghi nhận với ít hoạt động |

### Event time và ingestion time

Mỗi sự kiện có thể có:

- **Event time:** thời điểm hành vi thực sự xảy ra.
- **Ingestion/processing time:** thời điểm hệ thống nhận hoặc xử lý bản ghi.

Khi dự đoán online tại \(t_0\), chỉ được dùng những sự kiện **đã thực sự sẵn có** vào thời điểm đó. Một event có event time trước \(t_0\) nhưng đến hệ thống sau \(t_0\) chưa chắc đã có thể dùng trong dự đoán lịch sử. Cần tái tạo điều kiện availability nếu đánh giá offline.

### Kiểm tra nhất quán train–serving

Đối với mỗi feature:

1. Ghi tên, định nghĩa, đơn vị, khóa nhóm, cửa sổ và quy tắc null.
2. Ghi ngưỡng session gap, timezone, cách deduplicate và cách xử lý event đến trễ.
3. Dùng cùng logic trong batch training và online inference.
4. So sánh giá trị feature trên một tập bản ghi kiểm thử chung giữa hai pipeline.
5. Theo dõi missing rate, min/max, phân phối và số feature được tính thất bại.

## 13. Chọn đặc trưng phù hợp với bài toán

Không phải mô hình nào cũng cần toàn bộ đặc trưng. Một số ví dụ:

| Mục tiêu | Đặc trưng có thể hữu ích | Cần thận trọng |
|---|---|---|
| Dự báo ngừng hoạt động | Recency, sessions 7d, active days, trend count | Phân biệt người mới và người không còn log |
| Dự báo hoàn thành khóa | Session regularity, số bài hoàn tất, quiz frequency | Chỉ dùng thông tin trước mốc dự báo |
| Gợi ý nội dung tiếp theo | Loại nội dung gần nhất, chuỗi event, recency theo chủ đề | Tránh dùng nội dung người học đã xem sau mốc |
| Phát hiện tài khoản tự động | Event rate, khoảng cách sự kiện, lặp hành động | Người dùng nhanh có thể hợp lệ; cần ngữ cảnh |
| Ước lượng mức tham gia | Active days, event diversity, session count | Log kỹ thuật không đồng nghĩa tham gia thực |

### Đặc trưng theo phiên không nhất thiết tốt hơn count đơn giản

Một mô hình baseline chỉ dùng:

- Số phiên 7 ngày.
- Số ngày có hoạt động 7 ngày.
- Số giờ từ lần hoạt động cuối.

có thể đã hoạt động tốt. Thêm hàng trăm feature theo loại event làm tăng chi phí, rủi ro overfit và khó giám sát. Nên bổ sung từng nhóm, đo cải thiện trên validation và xác nhận cuối trên test.

## 14. Đánh giá và chọn feature

### Baseline và ablation

Một thí nghiệm có thể so sánh:

| Cấu hình | Feature |
|---|---|
| Baseline | Đặc trưng hồ sơ tĩnh và loại khóa |
| + Frequency | Count 1d/7d/30d theo loại sự kiện |
| + Recency | Thời gian từ login, quiz, lesson gần nhất |
| + Session | Số phiên, event/session, session span |
| + Regularity | Khoảng cách giữa phiên, active days, trend |

Giữ nguyên cách chia dữ liệu, thuật toán, metric và ngân sách tuning khi so sánh. Nếu thêm feature làm metric tăng trên train nhưng giảm trên validation, có thể mô hình đang overfit hoặc feature chứa nhiễu.

### Kiểm tra chất lượng theo nhóm

Đánh giá riêng theo:

- Người học mới so với người đã học lâu.
- Khóa ngắn so với khóa dài.
- Desktop/mobile nếu khác cơ chế ghi nhận.
- Nhóm có lịch sử dày so với nhóm ít sự kiện.
- Cohort theo thời gian và nguồn đăng ký.

Nếu feature count hoạt động tốt với người có nhiều log nhưng kém với người ít log, cân nhắc cờ \`has_history\`, số ngày có thể quan sát, missingness và cách định nghĩa mục tiêu cho người mới.

### Không dùng feature importance như bằng chứng nhân quả

Nếu \`hours_since_last_event\` quan trọng với mô hình dự báo ngừng hoạt động, điều đó không chứng minh tăng số lần đăng nhập sẽ làm giảm nguy cơ. Feature importance phản ánh đóng góp dự báo trong mô hình và dữ liệu đang xét; muốn kết luận tác động cần thiết kế nghiên cứu nhân quả phù hợp.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Session là một lần đăng nhập.” | Một session thường là một nhóm sự kiện theo inactivity gap hoặc quy tắc miền; login có thể chỉ là một event. |
| “30 phút là ngưỡng session chuẩn cho mọi sản phẩm.” | Đây là tham số nghiệp vụ cần kiểm tra theo loại hành vi và cách ghi log. |
| “Session span bằng thời gian người học thực sự học.” | Span chỉ là thời gian giữa event đầu/cuối; có thể chứa thời gian idle. |
| “Count cao nghĩa là người học tích cực hơn.” | Cần xem thời gian quan sát, retry, log trùng, loại event và mẫu số. |
| “Recency chưa từng có event bằng 0.” | Không có lịch sử là trạng thái khác với vừa xảy ra event; dùng missing và cờ riêng. |
| “Chỉ cần tổng số event, không cần loại event.” | Cơ cấu hành vi khác nhau có thể mang ý nghĩa khác nhau; cân nhắc count theo loại và diversity. |
| “Chia session sau khi cắt cửa sổ luôn đúng.” | Có thể làm sai ranh giới phiên bắt đầu trước cửa sổ; phải định nghĩa cách xử lý session qua biên. |
| “Event time trước cutoff thì chắc chắn đã biết lúc cutoff.” | Event có thể đến hệ thống muộn; cần xét availability/ingestion time. |
| “Cứ drop duplicate timestamp là đúng.” | Hai hành động hợp lệ có thể xảy ra cùng thời điểm; dùng ID và quy tắc nguồn. |
| “Feature nhiều thì mô hình tốt hơn.” | Feature mới có thể nhiễu, tăng overfit, chi phí và khó vận hành; cần ablation. |
| “Count bằng 0 là không hoạt động.” | Có thể không có log, người chưa có quyền truy cập hoặc nguồn dữ liệu bị gián đoạn. |
| “Feature importance chứng minh hành vi gây ra kết quả.” | Nó chỉ phản ánh quan hệ dự báo, không tự chứng minh nhân quả. |

## 16. Bài tập tự kiểm tra

Hãy tự làm trước khi xem gợi ý.

### Bài 1 — Chia session

Với ngưỡng inactivity gap \(\Delta=30\) phút, một người học có các event cùng khóa học tại:

\[
08{:}00,\ 08{:}10,\ 08{:}45,\ 09{:}05,\ 10{:}00.
\]

1. Có bao nhiêu session?
2. Event nào bắt đầu session mới?
3. Nếu đổi ngưỡng thành 45 phút, kết quả thay đổi thế nào?

### Bài 2 — Frequency và rate

Trong 7 ngày:

- Người A có 21 event trong 7 ngày quan sát hợp lệ.
- Người B có 12 event trong 3 ngày quan sát hợp lệ.

Tính frequency count và rate theo ngày quan sát. Ai có count cao hơn? Ai có rate cao hơn? Vì sao không nên chỉ dùng count?

### Bài 3 — Recency

Mốc dự đoán là 2026-10-10 00:00 UTC. Lần nộp quiz gần nhất của A là 2026-10-08 12:00 UTC; B chưa từng nộp quiz. Tính recency của A theo giờ và nêu cách biểu diễn B.

### Bài 4 — Phát hiện leakage

Một nhóm tạo \`session_duration_7d\` bằng cách chia session trên toàn bộ log của người học, sau đó lấy các session có event trong 7 ngày trước \(t_0\). Một session bắt đầu trước \(t_0\) nhưng kết thúc sau \(t_0\). Có vấn đề gì? Hãy nêu cách tính an toàn.

### Bài 5 — Thiết kế feature

Bạn dự báo người học có hoàn thành khóa trong 30 ngày tiếp theo hay không. Hãy đề xuất:

1. Đơn vị phân tích và mốc dự đoán.
2. Ba feature frequency, hai feature recency, hai feature session.
3. Một cách chuẩn hóa theo cơ hội quan sát.
4. Một cách chia train/test và hai kiểm tra leakage.

### Gợi ý tự đối chiếu

1. Với 30 phút: 08:00 và 08:10 ở S1; 08:45 cách 08:10 là 35 phút nên mở S2; 09:05 ở S2; 10:00 cách 09:05 là 55 phút nên mở S3. Có **3 session**. Với 45 phút, 08:45 chỉ cách 08:10 đúng 35 phút nên vẫn S1; 09:05 cách 08:45 20 phút; 10:00 cách 09:05 55 phút nên mở S2. Có **2 session**. Quy tắc dùng \(gap>\Delta\), vì vậy gap đúng 45 phút không mở phiên mới nếu \(\Delta=45\).
2. A: count 21, rate \(21/7=3\) event/ngày. B: count 12, rate \(12/3=4\) event/ngày. A có count cao hơn, B có rate cao hơn. Count không xét khác biệt thời gian có cơ hội quan sát.
3. A: từ 12:00 ngày 8 đến 00:00 ngày 10 là **36 giờ**. B: chưa từng có quiz, biểu diễn \`has_ever_quiz=0\` và recency missing/sentinel đã định nghĩa; không gán 0 giờ.
4. Session duration đã dùng event kết thúc sau \(t_0\), nên có **look-ahead leakage**. Chỉ lấy lịch sử event sẵn có trước \(t_0\), chia session bằng dữ liệu đó và tính span quan sát đến event cuối trước mốc; không dùng end time tương lai.
5. Ví dụ đơn vị (learner, course, t0); frequency: login_7d, quiz_submit_7d, lesson_open_30d; recency: hours_since_last_login, days_since_last_quiz; session: session_count_7d, median_session_span_7d. Chuẩn hóa count theo số ngày có log hợp lệ hoặc số ngày được quan sát. Chia temporal theo cohort và/hoặc group theo learner; kiểm tra event sau \(t_0\), session chưa kết thúc và event đến muộn sau cutoff.

## 17. Checklist trước khi đưa đặc trưng hành vi vào mô hình

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Đơn vị phân tích | Một dòng là learner, learner-course hay snapshot nào? |
| Mốc dự đoán | \(t_0\) được xác định và áp dụng nhất quán chưa? |
| Event schema | ID, event type, event time, timezone và khóa nhóm có rõ không? |
| Sessionization | Ngưỡng gap, khóa session và cách xử lý session qua cửa sổ đã ghi chưa? |
| Frequency | Count theo loại event/cửa sổ có đúng và có kiểm tra duplicate không? |
| Recency | Chưa từng có event có được phân biệt với recency bằng 0 không? |
| Exposure | Count có được xem cùng số ngày quan sát/cơ hội hoạt động không? |
| Availability | Event có thực sự sẵn có tại thời điểm dự đoán hay đến muộn? |
| Leakage | Có sự kiện, session end hoặc nhãn tương lai lọt vào feature không? |
| Train–serving | Logic offline và online có cùng định nghĩa/phiên bản không? |
| Đánh giá | Có baseline, ablation và metric theo nhóm/cohort không? |
| Diễn giải | Feature có phản ánh hành vi thực hay chỉ phản ánh lỗi logging? |

**Ghi nhớ:** Đặc trưng **session** mô tả cách sự kiện kết thành đợt tương tác; **frequency** mô tả số lần hành vi xảy ra trong cửa sổ; **recency** mô tả khoảng thời gian từ lần gần nhất đến mốc dự đoán. Chúng chỉ có ý nghĩa khi đơn vị phân tích, timezone, cửa sổ, quy tắc chia phiên và cơ hội quan sát được định nghĩa rõ. Quan trọng nhất, mọi feature phải được tính từ thông tin thực sự có sẵn tại \(t_0\), được kiểm tra nhất quán giữa huấn luyện và phục vụ, rồi đánh giá trên dữ liệu phản ánh đúng tình huống triển khai.

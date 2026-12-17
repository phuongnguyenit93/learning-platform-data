# Xác định estimand hoặc đại lượng đích cần ước lượng

## Mục tiêu học tập

Trong chương **Kế hoạch phân tích** của module **DATA_ANALYTICS**, việc xác định *estimand* là bước nối câu hỏi kinh doanh với dữ liệu, phương pháp thống kê và quyết định. Sau bài này, người học có thể:

1. Giải thích **estimand** là gì và phân biệt nó với **chỉ số**, **estimator** (cách ước lượng) và **estimate** (kết quả ước lượng).
2. Đặc tả một đại lượng đích có đủ **quần thể, đơn vị quan sát, điều kiện so sánh/can thiệp, biến kết quả, thời điểm theo dõi, cách xử lý sự kiện phát sinh và thước đo tổng hợp**.
3. Chọn đại lượng phù hợp cho báo cáo mô tả, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hoặc dự báo.
4. Nhận ra khi thay đổi mẫu số, cửa sổ thời gian, đơn vị phân tích hay quy tắc tính kết quả thì **câu hỏi thực chất cũng thay đổi**.
5. Viết một bản đặc tả estimand có thể kiểm tra và bàn giao cho người dùng SQL, Python hoặc R.

## 1. Estimand trả lời chính xác câu hỏi nào?

**Estimand** là **đại lượng đích được định nghĩa rõ trong quần thể hoặc quá trình mà ta muốn biết**, trước khi chọn dữ liệu mẫu và công thức tính. Nó có thể là tỷ lệ, trung bình, chênh lệch giữa hai nhóm, mức tác động của một chính sách hoặc một đặc trưng của phân phối tương lai.

Ví dụ: câu hỏi “Giao diện đặt chỗ mới có tốt hơn giao diện cũ không?” còn quá mơ hồ. Ta cần làm rõ:

- “Tốt hơn” nghĩa là **tăng xác suất một người dùng hoàn tất ít nhất một đặt chỗ** hay tăng **giá trị giao dịch**?
- Tác động cần biết ở **mọi người đủ điều kiện được phân phiên bản**, hay chỉ những người thực sự nhìn thấy giao diện?
- Quan sát kết quả trong **7 ngày kể từ phân nhóm**, hay đến hết tháng?
- Nếu một người không mở ứng dụng, đổi thiết bị, không thấy giao diện mới hoặc bỏ dở quy trình thì có nằm trong mẫu số không?
- So sánh bằng **điểm phần trăm**, **phần trăm tăng tương đối**, chênh lệch trung bình hay một thước đo khác?

Chỉ sau khi trả lời những câu hỏi đó, nhóm phân tích mới biết phải viết SQL lấy bản ghi nào, dùng Python/R để ước lượng đại lượng gì và diễn giải kết quả theo hướng nào.

### Phân biệt các khái niệm dễ nhầm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Câu hỏi kinh doanh** | Quyết định cần hỗ trợ là gì? | Có nên triển khai giao diện mới? |
| **Metric/chỉ số** | Ta đo hiện tượng bằng gì? | Tỷ lệ người dùng hoàn tất đặt chỗ trong 7 ngày |
| **Estimand/đại lượng đích** | Chính xác đại lượng nào trong quần thể nào cần biết? | Chênh lệch **xác suất hoàn tất đặt chỗ trong 7 ngày** nếu toàn bộ người đủ điều kiện được phân B so với nếu được phân A |
| **Estimator/phương pháp ước lượng** | Từ dữ liệu quan sát, tính gần đúng đại lượng đích bằng cách nào? | Hiệu hai tỷ lệ chuyển đổi trong hai nhóm ngẫu nhiên |
| **Estimate/giá trị ước lượng** | Dữ liệu cụ thể cho kết quả bao nhiêu? | B cao hơn A **3 điểm phần trăm** trong mẫu minh họa |
| **Uncertainty/độ bất định** | Kết quả ước lượng chính xác đến mức nào? | Khoảng tin cậy, sai số chuẩn hoặc khoảng dự báo phù hợp |

**Đổi phương pháp ước lượng không nhất thiết đổi estimand.** Ví dụ cùng một chênh lệch tỷ lệ chuyển đổi có thể được ước lượng bằng hiệu hai tỷ lệ mẫu hoặc mô hình điều chỉnh biến nền. Ngược lại, **đổi mẫu số từ “mọi người được phân nhóm” sang “người thực sự xem giao diện” sẽ đổi estimand**, dù vẫn dùng công thức lấy chênh lệch hai tỷ lệ.

## 2. Bảy thành phần để viết estimand có thể thực thi

Không phải bài toán nào cũng cần một can thiệp. Với câu hỏi về **tác động nhân quả**, bản đặc tả nên tối thiểu làm rõ các thành phần sau; với bài toán mô tả hoặc dự báo, thay “can thiệp” bằng điều kiện hoặc bối cảnh cần ước lượng.

| Thành phần | Câu hỏi cần chốt | Sai lệch khi bỏ qua |
| --- | --- | --- |
| **1. Quần thể đích (population)** | Kết luận muốn áp dụng cho người dùng/đơn hàng/khu vực nào? Điều kiện đủ tiêu chuẩn tại thời điểm nào? | Lấy khách đã mua hàng để suy ra hiệu quả đối với mọi người truy cập |
| **2. Đơn vị phân tích (unit)** | Một người dùng, một phiên, một booking hay một cửa hàng? | Đếm nhiều phiên của cùng người như nhiều quan sát độc lập |
| **3. Điều kiện/can thiệp và đối chứng** | So sánh A với B là hai phiên bản, hai chính sách, hay hai nhóm chỉ khác đặc điểm? | Gọi một tương quan quan sát là “tác động của chính sách” |
| **4. Biến kết quả (outcome)** | Sự kiện hoặc đại lượng đo được là gì? Thành công, hủy, giá trị, số lần, thời gian chờ? | Mỗi nhóm hiểu “chuyển đổi” theo một định nghĩa |
| **5. Mốc thời gian và chân trời theo dõi** | Bắt đầu tính từ đâu, theo dõi trong bao lâu, dữ liệu phải chốt khi nào? | Nhóm A có 14 ngày để hoàn tất, nhóm B chỉ có 3 ngày |
| **6. Xử lý sự kiện sau phân nhóm và thiếu dữ liệu** | Không tiếp xúc, đổi phiên bản, hủy, bỏ theo dõi, mất sự kiện xử lý thế nào? | Loại người không tiếp xúc khỏi phân tích làm hỏng so sánh ngẫu nhiên |
| **7. Đại lượng tổng hợp (summary measure)** | Tỷ lệ, trung bình, trung vị, phân vị, **chênh lệch tuyệt đối**, **tỷ số** hay phần trăm thay đổi? | Báo cáo “tăng 3%” dù thực tế tăng 3 **điểm phần trăm** |

**Mẫu câu đặc tả:**

> Trong **[quần thể và đơn vị]**, tại **[thời điểm bắt đầu]**, muốn ước lượng **[đại lượng tổng hợp]** của **[biến kết quả trong cửa sổ thời gian]** khi **[điều kiện B]** so với **[điều kiện A]**, với **[quy tắc xử lý những trường hợp đặc biệt]**.

Thêm **mục đích quyết định**, **hướng tác động mong đợi** và **ngưỡng có ý nghĩa kinh doanh** vào kế hoạch, dù chúng không trực tiếp là thành phần của công thức estimand. Chẳng hạn, mức tăng dưới 0,5 điểm phần trăm có thể không bù được chi phí triển khai; mức ngưỡng phải do nghiệp vụ thống nhất trước khi xem kết quả.

## 3. Phân biệt ba loại câu hỏi trước khi viết công thức

### 3.1. Mô tả hiện trạng

Câu hỏi: **“Trong các booking được tạo tháng 10/2026 và đã có kết cục, tỷ lệ hủy là bao nhiêu?”**

Một đại lượng mô tả có thể là:

\[
\theta_{\mathrm{huy}} =
\frac{\text{số booking hủy trong quần thể đã quy định}}
{\text{số booking hoàn tất + số booking hủy trong cùng quần thể}}.
\]

Ở đây phải chốt **ngày chốt trạng thái** và quy tắc cho booking đang chờ kết cục. Nếu thay mẫu số bằng **tất cả booking được tạo**, ta đang hỏi một đại lượng khác. Nếu tuần gần nhất chưa đủ thời gian để hoàn tất/hủy, so sánh giữa các tuần còn có nguy cơ thiên lệch do thời gian theo dõi khác nhau.

Tỷ lệ mô tả nói “điều gì được ghi nhận”, **không tự chứng minh nguyên nhân của việc hủy**.

### 3.2. Ước lượng tác động nhân quả

Câu hỏi: **“Nếu cùng quần thể người dùng được dùng B thay vì A, xác suất chuyển đổi sẽ thay đổi bao nhiêu?”**

Trong ký hiệu kết quả tiềm năng, đặt:

- \(Y_i(B)\): kết quả chuyển đổi trong 7 ngày của người dùng \(i\) **nếu được phân vào B**.
- \(Y_i(A)\): kết quả chuyển đổi trong 7 ngày của cùng người đó **nếu được phân vào A**.
- Mỗi kết quả là 1 nếu có ít nhất một lần hoàn tất đặt chỗ đạt định nghĩa, ngược lại là 0.

**Tác động trung bình trong quần thể đích** có thể viết:

\[
\tau_{\mathrm{ITT}} = E[Y_i(B)-Y_i(A)\mid i\in\mathcal P].
\]

Trong đó \(\mathcal P\) là quần thể người dùng đủ điều kiện tại lúc phân nhóm, còn **ITT** (*intention to treat*) nhấn mạnh tác động của **việc được phân vào chính sách/phiên bản**, kể cả người dùng không thực sự nhìn thấy giao diện. Ta không thể quan sát đồng thời hai kết quả tiềm năng của cùng người. Một thử nghiệm phân nhóm ngẫu nhiên được thiết kế và ghi nhận tốt giúp ước lượng chênh lệch trung bình từ hai nhóm quan sát.

Đối với tỷ lệ nhị phân, \(\tau_{\mathrm{ITT}}\) được đo bằng **điểm phần trăm** nếu nhân với 100. Có thể định nghĩa estimand khác như tỷ số rủi ro \(E[Y(B)]/E[Y(A)]\), nhưng tỷ số có thể không xác định khi tỷ lệ đối chứng bằng 0. Cần chọn thước đo **trước** khi phân tích.

Trong dữ liệu không được phân nhóm ngẫu nhiên, hiệu giữa các nhóm quan sát thường là **mối liên hệ**, chưa phải tác động nhân quả. Muốn kết luận về nhân quả phải nêu và đánh giá các giả định nhận diện phù hợp, chẳng hạn các yếu tố gây nhiễu đã được kiểm soát đầy đủ, có tính chồng lấp giữa các nhóm và cách đo kết quả nhất quán.

### 3.3. Dự báo hoặc phân khúc

Câu hỏi: **“Với thông tin sẵn có đến hết tuần \(t\), nhu cầu đặt chỗ tuần \(t+1\) dự kiến là bao nhiêu?”**

Đại lượng dự báo có thể là:

\[
m_t = E[N_{t+1}\mid\mathcal H_t],
\]

với \(N_{t+1}\) là số booking tuần tới, \(\mathcal H_t\) là thông tin hợp lệ có thể biết **tại thời điểm dự báo**. Nếu mục tiêu là phục vụ kế hoạch nhân sự, có thể cần thêm **phân vị 90% của nhu cầu tương lai** hoặc khoảng dự báo, thay vì chỉ trung bình. Đó là **đại lượng dự báo**, không đồng nghĩa với tác động của một can thiệp.

Với phân khúc khách, cần xác định đại lượng muốn mô tả trong từng phân khúc: ví dụ số booking kỳ vọng trên mỗi khách trong 90 ngày tiếp theo. Nếu phân khúc được tạo từ chính dữ liệu tương lai, báo cáo sẽ bị rò rỉ thông tin; hãy chỉ dùng thông tin có trước thời điểm ra quyết định.

## 4. Tình huống xuyên suốt: đo tác động của giao diện đặt chỗ mới

**Bối cảnh giả lập:** Nền tảng cho thuê thử nghiệm một giao diện đặt chỗ mới (B) so với giao diện hiện tại (A). Giám đốc sản phẩm muốn biết có nên triển khai B cho toàn bộ người dùng đủ điều kiện hay không.

### 4.1. Khóa estimand trước khi xem kết quả

| Thuộc tính | Quyết định trong ví dụ |
| --- | --- |
| Quần thể đích | Người dùng đủ điều kiện tham gia thử nghiệm, được phân nhóm lần đầu trong thời gian tuyển chọn của thử nghiệm |
| Đơn vị | **Người dùng duy nhất** (`user_id`), không phải lần truy cập hay số booking |
| Điều kiện so sánh | **Phân vào B** (giao diện mới) so với **phân vào A** (giao diện hiện tại) |
| Điểm bắt đầu | `assigned_at`, thời điểm người dùng được phân ngẫu nhiên vào A hoặc B |
| Kết quả | `converted_7d = 1` nếu người dùng tạo **ít nhất một booking sau phân nhóm** và booking đó được hoàn tất trong **7 ngày kể từ phân nhóm**; nếu không, bằng 0 khi theo dõi đã đầy đủ |
| Theo dõi | Khoảng nửa mở `[assigned_at, assigned_at + 7 ngày)`; chỉ đưa vào phân tích người đã đủ 7 ngày theo dõi đến ngày chốt dữ liệu |
| Sự kiện sau phân nhóm | Giữ người dùng trong **nhóm được phân ban đầu** dù không mở ứng dụng, không thấy B, hoặc có thay đổi trải nghiệm sau đó; không tự loại họ ra khỏi mẫu |
| Thước đo chính | \(P(Y=1\mid\text{được phân B})-P(Y=1\mid\text{được phân A})\), báo cáo bằng **điểm phần trăm** |
| Chỉ số đi kèm | Tỷ lệ hủy, lỗi thanh toán, giá trị booking hoặc phản hồi người dùng để đánh giá rủi ro; mỗi chỉ số cần định nghĩa riêng |

**Estimand hoàn chỉnh bằng lời:** “Trong tất cả người dùng đủ điều kiện đã được phân ngẫu nhiên vào thử nghiệm và có cửa sổ quan sát 7 ngày hoàn chỉnh, ước lượng chênh lệch xác suất hoàn tất ít nhất một booking tạo sau phân nhóm trong vòng 7 ngày giữa chính sách phân vào giao diện mới B và phân vào giao diện hiện tại A, kể cả khi người được phân không tiếp xúc thực tế với phiên bản đó.”

Trong một thử nghiệm thực, **quần thể mục tiêu là những người đủ điều kiện theo quy tắc tuyển chọn đã chốt trước**; việc yêu cầu đủ 7 ngày theo dõi là cách trì hoãn chốt dữ liệu. Không được chỉ giữ người có tương tác trong 7 ngày: đó là chọn lọc theo hành vi sau phân nhóm. Nếu không theo dõi đầy đủ được người dùng vì mất dữ liệu, cần xử lý và báo cáo riêng, không mặc định mọi bản ghi thiếu đều là `converted_7d = 0`.

### 4.2. Một câu hỏi nghe giống nhau nhưng khác estimand

| Cách đặt câu hỏi | Estimand được hỏi | Điểm cần thận trọng |
| --- | --- | --- |
| “Hiệu quả khi **được phân** B so với A?” | ITT: tác động của chính sách phân nhóm | Hợp với quyết định triển khai rộng nếu tính tuân thủ/tiếp xúc thực tế là một phần của việc triển khai |
| “Hiệu quả ở những người **thực sự nhìn thấy** B?” | Một mục tiêu có điều kiện theo tiếp xúc sau phân nhóm; chưa phải cùng estimand ITT | Chỉ lọc các người đã xem có thể tạo sai lệch chọn mẫu, phá lợi thế của phân nhóm ngẫu nhiên |
| “Hiệu quả đối với **người dùng mới**?” | Tác động trung bình trong một quần thể con được chỉ định trước | Cần đủ mẫu và xem xét nhiều phép so sánh phân khúc |
| “B giúp **tăng tổng giá trị booking** bao nhiêu?” | Chênh lệch trung bình tổng giá trị trên mỗi người dùng trong 7 ngày | Khác hoàn toàn với tỷ lệ người có ít nhất một booking thành công |
| “Nếu **mọi người đều dùng B đầy đủ**, tác động sẽ là gì?” | Tác động trong một kịch bản tuân thủ hoàn toàn giả định | Khó nhận diện từ phép so sánh đơn giản; cần phương pháp và giả định bổ sung |

**Sai lầm phổ biến:** kết quả thử nghiệm được phân ngẫu nhiên rồi lọc bỏ người không xem màn hình mới vì “họ không sử dụng tính năng”. Việc xem màn hình phụ thuộc vào hoạt động của người dùng và có thể liên quan đến khả năng đặt chỗ. Hiệu hai tỷ lệ sau khi lọc không còn tự động ước lượng tác động do phân nhóm ngẫu nhiên.

### 4.3. Phân biệt sự kiện phát sinh với thiếu dữ liệu

Khi soạn estimand, hãy viết quy tắc trước cho những tình huống cụ thể:

- **Không mở ứng dụng sau phân nhóm:** vẫn có `converted_7d = 0` nếu hệ thống xác nhận được rằng không có sự kiện booking hoàn tất trong cửa sổ và dữ liệu ghi nhận đầy đủ.
- **Không thấy giao diện mới dù được phân B:** vẫn giữ B trong phân tích ITT; đồng thời theo dõi riêng tỷ lệ tiếp xúc để hiểu khả năng triển khai.
- **Đổi hoặc bị chuyển phiên bản:** giữ nhóm phân ban đầu theo quy tắc ITT; ghi nhận việc chuyển phiên bản như vấn đề thực thi thử nghiệm.
- **Booking hủy trước khi hoàn tất:** không được tính là chuyển đổi nếu định nghĩa chỉ đếm hoàn tất; hủy sau hoàn tất cần quy định thành chỉ số an toàn riêng hoặc định nghĩa lại outcome trước khi phân tích.
- **Không có log vì lỗi thu thập dữ liệu:** là **thiếu kết quả**, không thể tự suy ra bằng 0; cần kiểm tra log, mức độ thiếu theo nhóm và phân tích độ nhạy nếu cần.
- **Được phân quá gần ngày chốt:** chưa có đủ 7 ngày theo dõi; chờ đến ngày chốt phù hợp, thay vì chấm ngay là “chưa chuyển đổi”.

Quy tắc xử lý các tình huống này có thể dẫn đến các estimand khác nhau: theo **chính sách được phân**, theo **kịch bản giả định tuân thủ**, hoặc kết hợp kết quả và sự kiện phát sinh thành **biến kết quả tổng hợp**. Phải ghi rõ cách chọn vì chúng trả lời những câu hỏi khác nhau.

## 5. Từ estimand đến estimator: xây đúng bảng phân tích

Với định nghĩa ở trên, **mỗi người dùng phải xuất hiện đúng một dòng**, chứa nhóm phân ban đầu và `converted_7d`. Một bảng sự kiện có nhiều lần click hoặc nhiều booking trên mỗi người cần được gom về **cấp người dùng** trước khi tính tỷ lệ.

Ví dụ SQL dưới đây là **minh họa PostgreSQL**, dựa trên giả định:

- `experiment_assignments(experiment_id, user_id, variant, assigned_at)` chứa **một dòng phân nhóm gốc cho mỗi người dùng trong thử nghiệm** và chỉ gồm người đủ điều kiện.
- `bookings(user_id, booked_at, completed_at)` lưu thời điểm tạo và thời điểm hoàn tất booking; `completed_at` là sự kiện lịch sử ổn định, `NULL` nếu chưa hoàn tất.
- Các timestamp được chuẩn hóa về **cùng múi giờ**, có log đầy đủ đến `2026-11-01 00:00:00`. Cửa sổ tuyển chọn ví dụ bắt đầu `2026-10-01`; các ngày chỉ phục vụ minh họa, không phải dữ liệu thực tế.

```sql
WITH eligible_assignments AS (
    SELECT
        user_id,
        variant,
        assigned_at
    FROM experiment_assignments
    WHERE experiment_id = 'checkout_v2'
      AND variant IN ('A', 'B')
      AND assigned_at >= TIMESTAMP '2026-10-01 00:00:00'
      AND assigned_at <  TIMESTAMP '2026-11-01 00:00:00'
      -- Đủ 7 ngày theo dõi đến ngày chốt dữ liệu.
      AND assigned_at + INTERVAL '7 days'
          <= TIMESTAMP '2026-11-01 00:00:00'
), user_outcomes AS (
    SELECT
        a.user_id,
        a.variant,
        CASE WHEN EXISTS (
            SELECT 1
            FROM bookings b
            WHERE b.user_id = a.user_id
              AND b.booked_at >= a.assigned_at
              AND b.booked_at < a.assigned_at + INTERVAL '7 days'
              AND b.completed_at >= b.booked_at
              AND b.completed_at < a.assigned_at + INTERVAL '7 days'
        ) THEN 1 ELSE 0 END AS converted_7d
    FROM eligible_assignments a
)
SELECT
    variant,
    COUNT(*) AS assigned_users,
    SUM(converted_7d) AS converted_users,
    ROUND(AVG(converted_7d::numeric), 4) AS conversion_rate
FROM user_outcomes
GROUP BY variant
ORDER BY variant;
```

Điều kiện `EXISTS` đảm bảo mỗi người được đếm tối đa một lần dù hoàn tất nhiều booking. `AVG(converted_7d)` là trung bình của biến nhị phân, tức tỷ lệ chuyển đổi. Không chuyển câu truy vấn thành `INNER JOIN bookings` rồi đếm người vì sẽ **làm mất những người không đặt chỗ** và thay đổi mẫu số.

Lưu ý: câu truy vấn chỉ phản ánh estimand khi các giả định về **khóa phân nhóm duy nhất, tính đúng của log hoàn tất, dữ liệu đến đúng hạn, cùng cửa sổ thời gian và người dùng đủ điều kiện** thực sự được kiểm chứng. Dữ liệu có thể cập nhật muộn; việc “đã qua 7 ngày” không tự bảo đảm log đầy đủ. Nếu dữ liệu ghi nhiều lần phân nhóm, cần làm sạch hoặc xác định sự kiện phân nhóm gốc **theo quy tắc đã chốt**, không tùy ý chọn dòng thuận tiện.

### 5.1. Ước lượng từ dữ liệu giả lập

Giả sử bảng `user_outcomes` sau khi kiểm tra cho kết quả **giả lập**:

| Nhóm được phân | Người dùng | Người hoàn tất booking trong 7 ngày | Tỷ lệ |
| --- | ---: | ---: | ---: |
| A | 2.000 | 240 | 12% |
| B | 2.000 | 300 | 15% |

Hiệu hai tỷ lệ mẫu, một **estimator** đơn giản của \(\tau_{\mathrm{ITT}}\) trong thử nghiệm phân ngẫu nhiên hợp lệ, cho **estimate**:

\[
\hat\tau = \hat p_B - \hat p_A
= \frac{300}{2000}-\frac{240}{2000}
= 0{,}03 = \mathbf{+3\ \text{điểm phần trăm}}.
\]

Mức tăng tương đối là \((15\%-12\%)/12\%=25\%\). Câu “tăng 3%” sẽ **mơ hồ và dễ sai**: kết luận chính phải ghi **tăng 3 điểm phần trăm**, kèm mức tăng tương đối nếu người ra quyết định cần.

Có thể dùng Python để tính ước lượng và khoảng tin cậy Wald xấp xỉ trong trường hợp hai nhóm có kết quả nhị phân độc lập:

```python
from math import sqrt

n_a, converted_a = 2000, 240
n_b, converted_b = 2000, 300

p_a = converted_a / n_a
p_b = converted_b / n_b
effect = p_b - p_a

# Sai số chuẩn của chênh lệch hai tỷ lệ mẫu.
se = sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
ci_low = effect - 1.96 * se
ci_high = effect + 1.96 * se

print(f"Ước lượng: {effect * 100:.2f} điểm phần trăm")
print(f"Khoảng tin cậy 95% xấp xỉ: "
      f"[{ci_low * 100:.2f}; {ci_high * 100:.2f}] điểm phần trăm")
```

Đầu ra xấp xỉ **+3,00 điểm phần trăm**, khoảng tin cậy 95% **[+0,88; +5,12] điểm phần trăm**. Đây chỉ là ví dụ thống kê với số liệu giả lập. Công thức xấp xỉ trên không phù hợp cho mọi thiết kế: nếu phân nhóm theo cửa hàng, hộ gia đình, hoặc có người dùng liên quan nhau, cần tính độ bất định theo **đơn vị phân ngẫu nhiên/cụm**; với tỷ lệ rất nhỏ hoặc cỡ mẫu nhỏ, nên cân nhắc phương pháp khoảng tin cậy thích hợp hơn. Không dùng một khoảng tin cậy để che lấp lỗi dữ liệu hoặc sai định nghĩa estimand.

**R** có thể ước lượng cùng đại lượng mà không làm đổi mục tiêu:

```r
n_a <- 2000; converted_a <- 240
n_b <- 2000; converted_b <- 300

p_a <- converted_a / n_a
p_b <- converted_b / n_b
effect <- p_b - p_a
se <- sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
ci <- effect + c(-1, 1) * 1.96 * se

cat(sprintf("Ước lượng: %.2f điểm phần trăm\n", effect * 100))
cat(sprintf("Khoảng tin cậy 95%% xấp xỉ: [%.2f; %.2f] điểm phần trăm\n",
            ci[1] * 100, ci[2] * 100))
```

**Điểm mấu chốt:** SQL định hình đơn vị và biến kết quả; Python hoặc R giúp **ước lượng, kiểm định và đánh giá độ bất định**. Chọn công cụ khác không làm thay đổi quần thể, thời gian hay câu hỏi thống kê mà kế hoạch đã cam kết.

## 6. Từ estimand đến kế hoạch kiểm định, phân khúc và dự báo

Khi đã định nghĩa đại lượng đích, những lựa chọn còn lại phải phục vụ đại lượng đó:

| Công việc phân tích | Cần khóa trước khi triển khai | Đầu ra có thể ra quyết định |
| --- | --- | --- |
| **Khám phá dữ liệu** | Đơn vị, phạm vi thời gian, quy tắc thiếu/trùng và các biến quan tâm | Phân phối, ngoại lệ, nhóm đóng góp và những giả thuyết mới cần kiểm tra |
| **Kiểm định giả thuyết** | Quần thể, estimand, giả thuyết không, mức ý nghĩa, nhóm so sánh và kế hoạch xử lý kiểm định nhiều lần | Ước lượng hiệu ứng, khoảng tin cậy, kiểm định và giới hạn diễn giải |
| **A/B test** | Đơn vị phân nhóm, ITT hay mục tiêu khác, biến kết quả chính, cửa sổ, nhóm đối chứng, chỉ số an toàn | Tác động và độ bất định kèm tiêu chí quyết định triển khai |
| **Phân khúc** | Quy tắc chia nhóm dùng thông tin tại thời điểm nào, estimand mô tả của từng nhóm, kích cỡ tối thiểu | Đặc điểm nhóm, sự ổn định và hành động phù hợp với từng phân khúc |
| **Dự báo** | Đại lượng cần dự báo, chân trời dự báo, thông tin sẵn có tại thời điểm dự báo, thước đo sai số | Dự báo trung bình/phân vị/khoảng dự báo và mức sai số trên giai đoạn kiểm tra sau huấn luyện |

### Một số lựa chọn estimand quyết định trực tiếp cách phân tích

**Chênh lệch trung bình hay chênh lệch trung vị?** Giá trị booking thường lệch phải vì một số ít booking có giá trị lớn. Chênh lệch **trung bình** phản ánh tác động trên tổng giá trị quy về mỗi người; **trung vị** phản ánh điểm giữa của phân phối và không trả lời cùng câu hỏi. Không đổi sang trung vị chỉ vì kết quả trung bình ít đẹp.

**ATE hay hiệu quả trong phân khúc?** ATE là tác động trung bình trên quần thể mục tiêu; CATE là tác động trung bình có điều kiện theo một phân khúc như khu vực đã xác định trước. Tìm nhóm “hiệu quả nhất” sau khi thử hàng chục lát cắt có rủi ro chọn lọc phát hiện tình cờ. Hãy tách phân tích phân khúc khám phá khỏi kết luận được kiểm định xác nhận.

**Trên mọi người dùng hay chỉ người còn hoạt động?** Khi mục tiêu là đánh giá thay đổi chính sách giữ chân, việc chỉ tính người vẫn hoạt động tại ngày thứ 7 có thể loại chính những người đã rời đi. Quần thể và mẫu số phải định nghĩa theo câu hỏi tại **thời điểm ban đầu**, không để kết quả sau đó quyết định người nào được tính.

**Dự báo bao nhiêu tuần và lấy thông tin lúc nào?** Dự báo tuần tới và dự báo sáu tuần tới là hai đại lượng khác nhau. Không được sử dụng khuyến mãi hoặc trạng thái booking chỉ được biết sau ngày chốt dự báo để xây đầu vào đánh giá mô hình trên quá khứ.

## 7. Những kiểm tra quan trọng trước khi diễn giải như tác động

Định nghĩa tốt chưa tự bảo đảm ước lượng có ý nghĩa nhân quả. Với thử nghiệm và phân tích quan sát, cần đặt thêm các câu hỏi:

1. **Nhận diện:** Phân nhóm ngẫu nhiên có được giữ đúng không? Nếu quan sát không ngẫu nhiên, có biến gây nhiễu nào ảnh hưởng cả nhóm nhận can thiệp lẫn kết quả?
2. **Nhất quán của điều kiện:** “B” có thực sự là cùng một phiên bản/chính sách ở mọi người dùng, hay có nhiều cách triển khai khác nhau không?
3. **Can thiệp lẫn nhau:** Một người dùng thuộc B có làm thay đổi trải nghiệm/kết quả của người thuộc A không, chẳng hạn hai bên cùng tranh nguồn cung đặt chỗ hạn chế?
4. **Đầy đủ kết quả:** Mức thiếu log hoặc mất theo dõi có khác nhau giữa A và B? Có thể đánh giá độ nhạy khi giả định về dữ liệu thiếu thay đổi không?
5. **Đơn vị và độ bất định:** Có tính đúng theo người dùng đã phân nhóm không? Số người mỗi nhóm có đủ? Nếu phân nhóm theo cửa hàng/khu vực, có xử lý sự phụ thuộc trong cụm không?
6. **Thời điểm và so sánh nhiều lần:** Có dừng thử nghiệm sớm sau khi thấy kết quả đẹp, đổi biến kết quả chính giữa chừng hoặc chia rất nhiều phân khúc không?
7. **Khả năng áp dụng:** Quần thể thử nghiệm có khác quần thể dự kiến triển khai không? Lưu lượng khách, thiết bị, khu vực hay mùa vụ có thay đổi không?

Nếu không đáp ứng các điều kiện cần thiết, phải giảm phạm vi kết luận: từ **“B gây tăng tỷ lệ chuyển đổi ở quần thể mục tiêu”** thành **“nhóm B được quan sát có tỷ lệ cao hơn”** khi chỉ có thể xác nhận mối liên hệ.

## 8. Phiếu đặc tả estimand để bàn giao

Trước khi mở notebook hoặc thống nhất KPI trên dashboard, người phân tích có thể điền phiếu sau vào kế hoạch:

| Trường | Nội dung phải điền |
| --- | --- |
| Quyết định kinh doanh | Ai sẽ quyết định gì, vào thời điểm nào? |
| Câu hỏi chính | Muốn mô tả, dự báo hay ước lượng tác động nào? |
| Quần thể và điều kiện đủ tiêu chuẩn | Phạm vi người dùng/đơn hàng/khu vực và cách xác định từ trước |
| Đơn vị quan sát/phân nhóm | User, booking, phiên, cửa hàng; một đơn vị có được xuất hiện nhiều lần không? |
| Điều kiện B và điều kiện A | Phiên bản/chính sách/nhóm so sánh; nếu không có can thiệp, ghi rõ đây là mô tả hay dự báo |
| Biến kết quả | Định nghĩa nghiệp vụ, kiểu dữ liệu, nguồn, đơn vị đo |
| Thời gian | Mốc bắt đầu, chân trời theo dõi, múi giờ, ngày chốt, độ trễ dữ liệu |
| Sự kiện và thiếu dữ liệu | Quy tắc khi không tiếp xúc, đổi nhóm, hủy, thiếu log, chưa đủ theo dõi |
| Estimand bằng lời và công thức | Tỷ lệ/trung bình/chênh lệch/tỷ số/phân vị và tử số, mẫu số tương ứng |
| Estimator và giả định | SQL tạo bảng phân tích; Python/R tính ước lượng và độ bất định; giả định nhận diện, độc lập, dữ liệu đầy đủ |
| Rủi ro và kiểm tra chất lượng | Trùng khóa, lệch phân bổ, cập nhật muộn, sai số đo lường, nhóm quá ít mẫu |
| Ngưỡng ra quyết định | Mức tác động có ý nghĩa kinh doanh, rủi ro chấp nhận, chỉ số an toàn và người phê duyệt |

**Câu kiểm tra cuối:** “Nếu đưa bản đặc tả này cho hai người phân tích khác nhau, họ có lấy ra cùng quần thể, cùng đơn vị, cùng biến kết quả và cùng phép tổng hợp trước khi chọn phương pháp không?” Nếu chưa, cần làm rõ estimand thay vì vội chạy mô hình.

## 9. Luyện tập tự đối chiếu

### Bài 1 — Đổi mẫu số có còn cùng estimand không?

Một nhóm báo cáo “tỷ lệ hủy đặt chỗ tháng này”. Người A lấy **booking hủy / tất cả booking được tạo trong tháng**; người B lấy **booking hủy / (booking hủy + booking hoàn tất) trong số booking được tạo trong tháng**. Hãy xác định hai estimand có giống nhau không và nêu thêm thông tin cần quy định để so sánh giữa các tháng.

### Bài 2 — Chọn estimand cho thử nghiệm

Thử nghiệm giao diện B phân người dùng ngẫu nhiên nhưng chỉ 70% người được phân B thực sự mở trang cần thay đổi. Người phân tích đề xuất chỉ giữ những người thấy trang để so sánh. Nếu mục tiêu của giám đốc là biết **tác động của chính sách triển khai B cho toàn bộ người đủ điều kiện**, cần chọn estimand nào và vì sao?

### Bài 3 — Phân biệt hiệu ứng và ước lượng

Một thử nghiệm giả lập có 2.000 người thuộc A, 240 người hoàn tất booking; 2.000 người thuộc B, 300 người hoàn tất. Hãy tính tỷ lệ của mỗi nhóm, chênh lệch tuyệt đối và mức tăng tương đối. Giá trị tính từ mẫu là **estimand**, **estimator** hay **estimate**?

### Bài 4 — Đặc tả mục tiêu dự báo

Nhóm vận hành cần lên lịch nhân sự cho sáu tuần tới. Hãy viết một estimand hoặc đại lượng dự báo cụ thể, nêu rõ thời điểm chốt thông tin, khoảng thời gian cần dự báo và một thước đo phù hợp để kiểm chứng dự báo.

### Gợi ý tự đối chiếu

1. **Bài 1:** Hai đại lượng **khác nhau về mẫu số**; cần xác định ngày chốt trạng thái, cách xử lý booking đang chờ, thời gian đủ chín, trạng thái cập nhật muộn và múi giờ. Không gọi hai tỷ lệ bằng cùng một tên mà không mô tả công thức.
2. **Bài 2:** Chọn tác động của **phân vào B so với phân vào A trên toàn bộ người đủ điều kiện (ITT)**; giữ người chưa mở trang trong nhóm được phân. Lọc sau phân nhóm theo “đã xem trang” có thể tạo sai lệch chọn mẫu và trả lời một mục tiêu khác.
3. **Bài 3:** A = 12%, B = 15%, chênh lệch **+3 điểm phần trăm**, tăng tương đối **25%**. “Chênh lệch tỷ lệ chuyển đổi trong quần thể khi phân B thay A” là **estimand**; công thức hiệu hai tỷ lệ mẫu là **estimator**; giá trị **+3 điểm phần trăm** là **estimate**.
4. **Bài 4:** Một đáp án hợp lý là **số booking trung bình kỳ vọng ở từng tuần của sáu tuần sắp tới, điều kiện trên dữ liệu đã biết tại ngày lập lịch**; nếu quyết định nhân sự cần dự phòng đỉnh tải, bổ sung phân vị cao của nhu cầu. Kiểm tra bằng chia tập theo thời gian và đo MAE hoặc thước đo phù hợp trên các tuần nằm **sau** tập huấn luyện, so với dự báo cơ sở.

## Kết luận

Một kế hoạch phân tích tốt bắt đầu bằng việc **định nghĩa điều muốn biết**, sau đó mới quyết định **cách ước lượng**. Estimand đủ rõ giúp ngăn việc vô tình đổi mẫu số, đổi quần thể hoặc đổi thời gian khi chuyển giữa SQL, bảng tính, Python và R. Trong DATA_ANALYTICS, cách làm đó đặc biệt quan trọng khi khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo: chỉ khi đại lượng đích nhất quán, kiểm tra dữ liệu và phương pháp phù hợp, khuyến nghị kinh doanh mới có căn cứ.

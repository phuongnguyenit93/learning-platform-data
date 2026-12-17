# Xác định đơn vị dự đoán, thời điểm dự đoán và chân trời cần dự báo

## Vì sao phải chốt ba yếu tố này trước khi làm dữ liệu?

Trong một dự án **AI_MACHINE_LEARNING**, bài toán thực tế cần được chuyển thành một nhiệm vụ tìm kiếm, suy luận hoặc học máy có thể kiểm chứng. Trước khi chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, nhóm phát triển phải trả lời rõ:

1. **Dự đoán cho đơn vị nào?** Một khách hàng, một đơn hàng, một thiết bị, một lượt điều trị, hay một cặp *đối tượng – thời điểm*?
2. **Dự đoán vào lúc nào?** Tại thời điểm đó, hệ thống thực sự đã biết những thông tin gì?
3. **Dự báo đến khi nào?** Kết quả cần xảy ra trong khoảng bao lâu sau thời điểm dự đoán?

Ba quyết định này tạo thành “hợp đồng dữ liệu” giữa nghiệp vụ và mô hình. Nếu thiếu một trong ba, cùng câu nói “dự báo khách hàng quay lại” có thể biến thành nhiều bài toán khác nhau, có nhãn và độ khó khác nhau. Sai sót còn khiến mô hình nhìn thấy thông tin tương lai khi học (*data leakage*) hoặc bị đánh giá trên các mẫu chưa đủ thời gian để biết kết quả.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt đơn vị dự đoán với bản ghi nguồn và xác định khóa duy nhất cho mỗi mẫu.
- Chọn thời điểm dự đoán gắn với một quyết định nghiệp vụ, rồi xác định ranh giới thông tin được phép dùng.
- Định nghĩa chân trời dự báo, cửa sổ quan sát và quy tắc tạo nhãn có thể tái lập.
- Phát hiện rò rỉ thời gian, nhãn chưa hoàn tất và cách chia tập đánh giá không phù hợp.
- Viết một đặc tả bài toán đủ rõ để kỹ sư dữ liệu và người huấn luyện mô hình triển khai thống nhất.

## 1. Đơn vị dự đoán: một hàng dữ liệu đại diện cho điều gì?

**Đơn vị dự đoán** (*prediction unit*) là đối tượng hoặc sự kiện mà hệ thống phải đưa ra **một kết quả dự đoán**. Đối với hệ thống dự đoán lặp theo thời gian, một mẫu thường được định danh bởi cặp:

\[
\text{sample key} = (\text{entity ID},\; t_{\text{predict}})
\]

Trong đó `entity ID` nhận diện đối tượng nghiệp vụ và `t_predict` là mốc dự đoán của mẫu. Nếu mỗi khách hàng được chấm điểm vào thứ Hai hằng tuần, **khách hàng A ở tuần 1** và **khách hàng A ở tuần 2** là hai mẫu riêng, dù cùng `customer_id`.

| Tình huống | Đơn vị dự đoán thích hợp | Khóa mẫu gợi ý | Kết quả cần dự đoán |
|---|---|---|---|
| Tiếp thị: dự báo mua lại | Một khách hàng tại mỗi lần chạy chiến dịch | `(customer_id, prediction_at)` | Có đơn mua mới trong 14 ngày? |
| Bảo trì: cảnh báo hỏng máy | Một thiết bị tại mỗi giờ giám sát | `(machine_id, prediction_at)` | Có sự cố trong 24 giờ? |
| Tín dụng: dự báo chậm trả | Một khoản thanh toán ở ngày đến hạn | `(installment_id, due_at)` | Khoản này còn chưa trả sau 7 ngày? |
| Y tế: dự báo tái nhập viện | Một lượt xuất viện | `discharge_id` | Có tái nhập viện trong 30 ngày từ lúc xuất viện? |

**Không đồng nhất đơn vị dự đoán với đơn vị lưu trữ.** Một dòng giao dịch chỉ là một quan sát nguồn; một khách hàng có thể có hàng trăm dòng giao dịch nhưng chỉ có một dự đoán cho mỗi kỳ. Ngược lại, một khách hàng có thể phát sinh nhiều lượt điều trị, mỗi lượt là một dự đoán riêng. Nếu lấy mỗi giao dịch làm một mẫu cho nhãn “khách hàng có quay lại không”, khách hàng nhiều giao dịch sẽ bị nhân trọng số, đồng thời dễ trộn dữ liệu của nhiều mốc thời gian.

Trước khi tạo tập huấn luyện, cần chốt thêm:

- **Điều kiện đủ tư cách** (*eligibility*): mẫu nào thực sự được đưa ra quyết định? Ví dụ chỉ chấm điểm khách đã từng mua hàng và chưa bị khóa tài khoản, xét theo trạng thái biết được tại thời điểm dự đoán.
- **Tần suất lấy mẫu**: hằng giờ, hằng ngày, mỗi thứ Hai hay khi một sự kiện xảy ra. Tần suất lấy mẫu khác với chân trời dự báo: dự đoán mỗi tuần vẫn có thể dự báo 14 ngày tới.
- **Trường hợp lặp**: một thực thể xuất hiện ở nhiều mốc thời gian có hợp lệ không? Nếu có, khóa phải chứa cả thời điểm; các mẫu gần nhau có thể có cửa sổ nhãn chồng lấp.

## 2. Thời điểm dự đoán: mô hình biết được gì khi phải ra quyết định?

**Thời điểm dự đoán** (*prediction time*, hay *decision time*) là lúc kết quả của mô hình được sử dụng để hành động. Mốc này phải là một thời điểm thực tế, không phải một ngày tùy ý được chọn sau khi đã thấy kết quả.

Ví dụ: đội tiếp thị cần danh sách khách hàng lúc **08:00 thứ Hai** để gửi ưu đãi. Một mô hình chạy sau khi biết đơn hàng tối thứ Ba không thể giả định nó đang đưa ra quyết định vào sáng thứ Hai.

Cần phân biệt ba mốc thời gian thường gặp trong dữ liệu:

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| `event_time` | Sự kiện thực sự xảy ra | Đơn hàng được thanh toán lúc 07:58 |
| `available_at` / `recorded_at` | Hệ thống phục vụ mô hình có thể truy cập thông tin | Bản ghi đồng bộ xong lúc 08:05 |
| `prediction_at` | Mô hình cần xuất dự đoán | 08:00 |

Đơn hàng trên **đã xảy ra** trước 08:00 nhưng **chưa sẵn có** lúc 08:00, vì vậy không được đưa vào đặc trưng tại mốc đó. Một đặc trưng lịch sử chỉ hợp lệ khi dữ kiện thỏa cả điều kiện thời gian sự kiện và thời gian sẵn có:

\[
t_{\text{event}} < t_{\text{predict}}
\quad\text{và}\quad
t_{\text{available}} \le t_{\text{predict}}.
\]

Trong vận hành, đôi khi dữ liệu phải được chốt lúc **07:30** để kịp suy luận và gửi danh sách lúc 08:00. Khi đó dùng `feature_cutoff = 07:30` để xác định dữ liệu được phép dùng, dù `prediction_at = 08:00`. Cần ghi rõ cả hai mốc và thống nhất chúng khi tái tạo dữ liệu huấn luyện.

Một số dấu hiệu rò rỉ thời gian (*temporal leakage*) thường gặp:

- Dùng “tổng đơn của tháng” để dự đoán vào giữa tháng, trong khi tổng này chứa cả giao dịch cuối tháng.
- Dùng trạng thái hoàn tất xử lý khi dự đoán ngay lúc tiếp nhận yêu cầu.
- Dùng bảng hồ sơ hiện tại để xây dựng dữ liệu quá khứ dù các trường đã bị chỉnh sửa sau mốc dự đoán.
- Chọn khách hàng dựa trên trạng thái hiện tại rồi quay ngược gán vào những kỳ mà trạng thái đó chưa được biết.

**Nguyên tắc:** dựng dữ liệu theo ảnh chụp *as of* — hãy tự hỏi: “Nếu hệ thống thực sự chạy vào đúng thời điểm này, bảng và giá trị nào đã xuất hiện trước mặt nó?”

## 3. Chân trời dự báo và cửa sổ quan sát

**Chân trời dự báo** (*forecast horizon*) là khoảng thời gian sau mốc dự đoán mà kết quả được quan tâm. Nếu dự báo sự kiện trong `h` ngày, có thể quy ước nhãn:

\[
y_i =
\begin{cases}
1 & \text{nếu sự kiện mục tiêu xảy ra trong } (t_i,\,t_i+h],\\
0 & \text{nếu không xảy ra trong khoảng đó, với dữ liệu đã hoàn tất.}
\end{cases}
\]

Quy ước `(t_i, t_i+h]` nghĩa là **loại sự kiện đúng tại mốc dự đoán, tính sự kiện đúng ở cuối chân trời**. Nhóm có thể chọn quy ước biên khác, nhưng phải viết rõ và áp dụng thống nhất giữa SQL, Python, tập huấn luyện và đánh giá.

**Cửa sổ quan sát** (*lookback/observation window*) lại nằm **trước** thời điểm dự đoán, ví dụ 30 ngày gần nhất dùng để tính số lần mua, tổng tiền và số ngày từ lần mua gần nhất. Cửa sổ này không nhất thiết dài bằng chân trời dự báo.

```text
       Lịch sử được phép quan sát       Thời điểm        Khoảng cần dự báo
   <--------- 30 ngày --------->      dự đoán      <------ 14 ngày ------>
---|-------------------------------|--------|-----------------------------|----> thời gian
 t - 30 ngày                       t        |                         t + 14 ngày
              Đặc trưng X(t)       ^        |          Nhãn y(t)
                                   |        +-- sự kiện mục tiêu sau t
                               prediction_at
```

Khi chọn `h`, cần xuất phát từ **thời gian đủ để hành động**. Cảnh báo sự cố 10 phút trước khi hỏng có thể quá muộn nếu đội kỹ thuật cần 4 giờ để đến hiện trường. Dự báo 12 tháng có thể hữu ích để lập ngân sách nhưng không phù hợp để quyết định gửi khuyến mãi trong 2 tuần.

Chân trời dài thường làm thay đổi tỷ lệ nhãn dương, độ bất định, độ trễ nhận nhãn và cả ý nghĩa của đặc trưng. Hai mô hình “mua lại trong 7 ngày” và “mua lại trong 90 ngày” là **hai bài toán khác nhau**, không nên so sánh chất lượng chỉ bằng một con số độ chính xác mà bỏ qua định nghĩa nhãn và nhu cầu nghiệp vụ.

Không phải mọi kết quả đều là biến nhị phân. Có thể dự báo `số đơn trong 7 ngày`, `doanh thu 30 ngày`, `thời gian đến sự cố` hoặc `nhu cầu theo tuần`. Với dự báo số lượng, cần xác định khoảng cộng gộp; với dự báo thời gian đến sự kiện, cần xét cả các đối tượng chưa quan sát đủ thời gian theo dõi (*censoring*). Những bài toán này vẫn phải nêu rõ đơn vị, mốc dự đoán và phạm vi tương lai.

## 4. Ví dụ xuyên suốt: khách hàng có mua lại trong 14 ngày?

### 4.1. Từ yêu cầu nghiệp vụ thành đặc tả có thể lập trình

Giả sử một sàn thương mại điện tử muốn gửi ưu đãi **vào 08:00 mỗi thứ Hai** cho khách có khả năng mua lại. Ta chọn phiên bản bài toán sau:

| Thành phần | Định nghĩa |
|---|---|
| Câu hỏi | Khách hàng có phát sinh **ít nhất một đơn thanh toán mới** trong 14 ngày tiếp theo không? |
| Đơn vị và khóa mẫu | Một khách hàng tại một kỳ thứ Hai; khóa `(customer_id, prediction_at)` |
| Điều kiện đủ tư cách | Khách đã có ít nhất một đơn thanh toán được hệ thống biết **trước hoặc tại** `prediction_at`; chỉ chọn theo thông tin sẵn có tại mốc đó |
| Mốc dự đoán | 08:00 thứ Hai, múi giờ `Asia/Ho_Chi_Minh` |
| Đặc trưng | Thông tin lịch sử quan sát được tại mốc dự đoán, ví dụ số đơn và tổng chi tiêu trong 30 ngày trước mốc |
| Chân trời | 14 ngày sau thời điểm dự đoán |
| Nhãn | `1` nếu có đơn thanh toán tại thời điểm `paid_at` thỏa `t < paid_at <= t + 14 ngày`; nếu không thì `0` **sau khi nhãn đã đủ thời gian hoàn tất** |
| Độ trễ dữ liệu giả định | Bản ghi đơn thanh toán được đồng bộ đầy đủ trong tối đa 2 ngày |
| Mốc sẵn sàng chốt nhãn | Không sớm hơn `prediction_at + 14 ngày + 2 ngày` |
| Cách dùng dự đoán | Xếp hạng hoặc phân nhóm khách hàng để quyết định hoạt động tiếp thị; chọn ngưỡng theo chi phí và mục tiêu chiến dịch |

Đây là dự đoán **mua lại**; không nên tùy tiện gọi nhãn `0` là “khách hàng rời bỏ” (*churn*). Khách không mua trong 14 ngày chưa chắc đã chấm dứt sử dụng dịch vụ.

Với kỳ chấm điểm **thứ Hai, 04/05/2026, 08:00 (giờ Việt Nam)**:

- Cửa sổ lịch sử 30 ngày: từ **04/04/2026 08:00** đến **trước 04/05/2026 08:00**.
- Mốc dự đoán: **04/05/2026 08:00**.
- Cửa sổ nhãn: **sau 04/05/2026 08:00** đến **18/05/2026 08:00** (bao gồm mốc cuối).
- Với giả định đồng bộ tối đa 2 ngày, nhãn chỉ được chốt từ **20/05/2026 08:00** trở đi. Đây là giả định về dữ liệu ví dụ, không phải quy luật áp dụng cho mọi hệ thống.

### 4.2. Tạo một kỳ mẫu bằng Pandas

Đoạn code sau minh họa đủ bốn thao tác: xác định khách đủ điều kiện **tại mốc dự đoán**, lọc lịch sử khả dụng, tính đặc trưng từ quá khứ và gán nhãn từ tương lai khi đã đủ thời gian quan sát. Tất cả timestamp trong code dùng UTC để tránh nhập nhằng múi giờ; `2026-05-04 01:00 UTC` tương ứng 08:00 tại Việt Nam.

```python
import pandas as pd

# Đơn thanh toán; recorded_at là lúc hệ thống dữ liệu nhận được bản ghi.
orders = pd.DataFrame(
    [
        ("A", "2026-04-24T07:00:00Z", "2026-04-24T07:03:00Z", 100),
        ("A", "2026-05-08T08:00:00Z", "2026-05-08T08:02:00Z", 150),
        ("B", "2026-04-18T12:00:00Z", "2026-04-18T12:05:00Z", 200),
        ("C", "2026-04-28T03:00:00Z", "2026-04-28T03:02:00Z", 300),
        ("C", "2026-05-20T09:00:00Z", "2026-05-20T09:02:00Z", 400),
        # D có giao dịch trước t nhưng hệ thống chỉ nhận sau t.
        ("D", "2026-05-03T06:00:00Z", "2026-05-05T06:00:00Z", 500),
    ],
    columns=["customer_id", "paid_at", "recorded_at", "amount"],
)
for col in ["paid_at", "recorded_at"]:
    orders[col] = pd.to_datetime(orders[col], utc=True)

t = pd.Timestamp("2026-05-04T01:00:00Z")  # 08:00 VN, thứ Hai
lookback = pd.Timedelta(days=30)
horizon = pd.Timedelta(days=14)
ingestion_lag = pd.Timedelta(days=2)
label_ready_at = t + horizon + ingestion_lag
extract_at = pd.Timestamp("2026-05-21T01:00:00Z")

# Chỉ gán nhãn 0 khi đã qua cả chân trời và độ trễ dữ liệu.
assert extract_at >= label_ready_at

# Những đơn thực sự quan sát được khi cần dự đoán tại t.
known_history = orders.loc[
    (orders["paid_at"] < t) & (orders["recorded_at"] <= t)
]
eligible_ids = sorted(known_history["customer_id"].unique())

recent_history = known_history.loc[
    known_history["paid_at"] >= t - lookback
]
features = (
    recent_history.groupby("customer_id")
    .agg(orders_last_30d=("amount", "size"), spend_last_30d=("amount", "sum"))
    .reindex(eligible_ids, fill_value=0)
)

# Chỉ dùng tương lai để tính nhãn, tuyệt đối không dùng để tính features.
future_orders = orders.loc[
    (orders["paid_at"] > t)
    & (orders["paid_at"] <= t + horizon)
    & (orders["recorded_at"] <= label_ready_at)
]
labels = (
    future_orders.groupby("customer_id")
    .size()
    .reindex(eligible_ids, fill_value=0)
    .gt(0)
    .astype("int8")
)

samples = features.assign(
    prediction_at=t,
    label_horizon_days=14,
    repurchase_14d=labels,
)
print(samples)
```

Trong dữ liệu minh họa, `eligible_ids = ["A", "B", "C"]`: A có đơn thanh toán vào 08/05 nên nhãn `1`; B không có đơn mới trong khoảng nhãn nên `0`; C mua ngày 20/05, **ngoài** chân trời, nên `0`. D chưa có giao dịch nào *sẵn có tại t* nên không đủ điều kiện. Với tập dữ liệu thực tế, phải có quy trình kiểm tra độ đầy đủ của dữ liệu và lưu ảnh chụp lịch sử hoặc cột `available_at` đủ tin cậy; điều kiện `recorded_at` trong ví dụ không tự bảo đảm nguồn luôn đồng bộ trong hai ngày.

**Chú ý:** Cách lọc ở đây tạo mẫu cho **một mốc dự đoán**. Để xây dựng tập huấn luyện nhiều kỳ, cần lặp cùng một định nghĩa cho từng `prediction_at`, giữ mỗi khóa `(customer_id, prediction_at)` là duy nhất và chốt nhãn riêng theo thời điểm đủ trưởng thành của từng kỳ.

## 5. Nhãn chưa trưởng thành, kiểm duyệt và đánh giá theo thời gian

### 5.1. Khi nào được gán nhãn `0`?

Giả sử hôm nay mới là 10/05/2026. Với mẫu dự đoán ngày 04/05 có chân trời 14 ngày, hệ thống chưa thể biết liệu khách B có mua vào 16/05 hay không. Gán `0` vì “chưa thấy đơn nào” sẽ biến một nhãn **chưa biết** thành một nhãn âm giả.

Với nhãn xảy ra trong khoảng `(t, t+h]`, điều kiện tối thiểu khi xây dựng tập đã gán nhãn thường là:

\[
t_{\text{extract}} \ge t_{\text{predict}} + h + \Delta_{\text{ingestion}},
\]

trong đó `Δ_ingestion` là độ trễ cần thiết để kết quả được ghi nhận đáng tin cậy. Nếu độ trễ không có giới hạn hoặc hệ thống có bản ghi cập nhật muộn, cần quy tắc làm sạch và chốt nhãn riêng; một khoảng cộng thêm tùy ý không bảo đảm nhãn chính xác. Đối với đối tượng kết thúc quan sát sớm (rời tập theo dõi, mất dữ liệu…), phải nêu cách xử lý *right censoring* thay vì tự gán `0`.

### 5.2. Chia train/validation/test theo thời gian

Nếu dữ liệu có thứ tự thời gian, cách chia ngẫu nhiên các hàng thường cho đánh giá quá lạc quan: hai mẫu cùng khách hàng ở các tuần sát nhau có thể chia sang hai tập khác nhau, cửa sổ đặc trưng hoặc nhãn chồng lấp, và mô hình được kiểm tra trên bối cảnh tương lai mà quá trình huấn luyện đã gián tiếp biết tới.

Một quy trình đánh giá phù hợp với dự đoán theo lịch là:

1. Sắp xếp mẫu theo `prediction_at` và chia các **giai đoạn thời gian liên tiếp**, chẳng hạn các kỳ đầu cho train, các kỳ sau cho validation và những kỳ muộn nhất cho test.
2. Tại mốc giả lập huấn luyện, chỉ dùng những nhãn đã hoàn tất và những phiên bản đặc trưng thực sự khả dụng trước mốc đó. Không dùng nhãn của kỳ mà tương lai của nó vượt qua ngày huấn luyện giả lập.
3. Khi cửa sổ nhãn của các mẫu ở ranh giới hai tập chồng lấp, cân nhắc **loại/giãn các kỳ sát ranh giới** (*purging/embargo*) để tránh đánh giá bị ảnh hưởng bởi chung một kết quả tương lai.
4. Chỉ chọn đặc trưng, ngưỡng quyết định và siêu tham số bằng train/validation; dùng test cho lần đánh giá cuối. Báo cáo rõ chân trời, tỷ lệ nhãn dương và thời gian đánh giá.

Chia theo thời gian kiểm tra khả năng dự đoán ở **kỳ tương lai**. Nếu yêu cầu là dự đoán cho **khách hàng hoàn toàn mới**, cần thiết kế thêm phép đánh giá tách theo khách hàng hoặc theo nhóm tương ứng; đây là mục tiêu khái quát hóa khác.

### 5.3. Ba bài toán giống tên nhưng khác định nghĩa

| Phát biểu mơ hồ | Định nghĩa có thể triển khai | Khác biệt quan trọng |
|---|---|---|
| “Dự báo khách mua lại” | Mỗi khách lúc 08:00 thứ Hai, có mua trong 14 ngày? | Một khách có nhiều mẫu theo tuần |
| “Dự báo khách mua lại” | Mỗi khách ngay sau lần mua gần nhất, có mua thêm trong 90 ngày? | Mốc là một sự kiện, nhãn dài 90 ngày |
| “Dự báo doanh thu” | Mỗi cửa hàng lúc 00:00 ngày đầu tháng, tổng doanh thu tháng tiếp theo? | Đơn vị là cửa hàng–tháng; nhãn là số liên tục |

Không nên đưa các mẫu này vào chung một tập huấn luyện khi chưa chuẩn hóa định nghĩa. Sự khác nhau về đơn vị, mốc và chân trời làm thay đổi ý nghĩa của nhãn cũng như hành động dự kiến.

## 6. Quy trình viết đặc tả bài toán trước khi huấn luyện

Một bản đặc tả ngắn nên đủ để hai người độc lập xây dựng cùng tập mẫu. Có thể dùng khung sau:

```yaml
business_decision: "Gửi ưu đãi cho khách vào sáng thứ Hai"
prediction_unit: "Một khách hàng tại mỗi lần chạy hằng tuần"
sample_key: [customer_id, prediction_at]
eligibility: "Đã có ít nhất một đơn thanh toán sẵn có trước khi dự đoán"
prediction_schedule: "Thứ Hai 08:00, Asia/Ho_Chi_Minh"
feature_cutoff: "Không muộn hơn prediction_at"
observation_window: "30 ngày trước prediction_at, không tính mốc cuối"
target_event: "Có ít nhất một đơn thanh toán mới"
label_window: "(prediction_at, prediction_at + 14 ngày]"
label_type: "binary: 1 nếu có sự kiện, 0 nếu không có khi đã đủ thời gian"
data_maturity: "14 ngày chân trời + tối đa 2 ngày đồng bộ (giả định)"
validation: "Các kỳ tiếp theo theo thứ tự thời gian, kiểm soát nhãn chồng lấp"
```

Để tự kiểm tra đặc tả, hãy lần lượt hỏi:

1. **Ai/cái gì nhận một dự đoán?** Có thể ghi chính xác một khóa duy nhất cho mỗi mẫu không?
2. **Quyết định xảy ra lúc nào?** Nguồn dữ liệu có chứng minh được giá trị đã sẵn có trước mốc đó không?
3. **Điều kiện đưa mẫu vào tập** có dùng thông tin tương lai không?
4. **Nhãn được tính từ sự kiện nào, trong khoảng nào?** Các dấu bằng ở hai biên đã thống nhất chưa?
5. **Bao giờ nhãn kết thúc và ổn định?** Những kỳ mới nhất có cần để trạng thái “chưa biết” không?
6. **Khoảng dự báo có đủ thời gian để hành động?** Chọn `h` có được nghiệp vụ chấp nhận không?
7. **Cách đánh giá có giả lập sử dụng thực tế?** Đã ngăn dùng đặc trưng, nhãn hoặc quá trình chuẩn hóa được học từ tương lai chưa?

## 7. Tự luyện tập và đối chiếu

**Bài tập 1 — Xác định đơn vị.** Một công ty theo dõi 500 máy, mỗi máy gửi 1.000 dòng cảm biến/ngày. Mỗi 6 giờ, kỹ thuật viên muốn biết máy nào có khả năng hỏng trong 24 giờ tiếp theo. Đề xuất khóa mẫu, nhãn và cách dùng bản ghi cảm biến.

**Bài tập 2 — Phát hiện thông tin tương lai.** Mô hình dự đoán lúc 08:00 ngày 04/05/2026 liệu khách có mua trong 14 ngày. Tập đặc trưng chứa: (A) số đơn trong 30 ngày trước mốc; (B) tổng số đơn từ đầu tháng 05 đến hết tháng 05; (C) hồ sơ khách cập nhật lúc 09:00 cùng ngày; (D) tuổi tài khoản tính đến 08:00. Trường nào có thể dùng, với điều kiện gì?

**Bài tập 3 — Xác định độ trưởng thành.** Nhãn là sự cố trong 72 giờ, dữ liệu sự cố về hệ thống chậm tối đa 12 giờ. Tại thời điểm trích xuất 12:00 ngày 10/06, mẫu dự đoán lúc 06:00 ngày 08/06 đã đủ điều kiện gán nhãn `0` chưa?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Mỗi mẫu có khóa `(machine_id, prediction_at)` với `prediction_at` cách nhau 6 giờ. Nhãn `1` nếu có sự cố trong `(t, t + 24 giờ]`. Gộp hoặc trích đặc trưng từ các bản ghi cảm biến **đã sẵn có tại t**, chẳng hạn trung bình, độ lệch chuẩn, cực trị trong cửa sổ lịch sử; không coi mỗi dòng cảm biến là một mẫu chấm điểm.
2. (A) có thể dùng nếu mọi đơn đóng góp đã được ghi nhận tại 08:00; (D) có thể dùng nếu ngày mở tài khoản đã biết tại 08:00. (B) chứa dữ liệu sau thời điểm dự đoán; (C) mới xuất hiện lúc 09:00 nên không được dùng tại 08:00.
3. Chưa. Cần ít nhất `08/06 06:00 + 72 giờ + 12 giờ = 11/06 18:00`. Tại 10/06 12:00 vẫn có sự cố tương lai chưa xảy ra hoặc chưa đồng bộ, nên chưa thể gán `0`.

</details>

Trong quy trình học máy, việc xác định đúng **một mẫu là gì, mô hình ra quyết định lúc nào, và tương lai cần quan sát dài bao lâu** quyết định tính hợp lệ của dữ liệu, đặc trưng, nhãn và phép đo khả năng khái quát hóa. Hãy chốt ba yếu tố này thành đặc tả có thể kiểm tra trước khi lựa chọn thuật toán hoặc tối ưu chỉ số.

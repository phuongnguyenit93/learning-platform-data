# Chuyển yêu cầu nghiệp vụ thành mục tiêu dự đoán và đơn vị quan sát

Khi xây dựng một hệ thống học sâu, câu hỏi đầu tiên không phải là *nên dùng CNN, Transformer hay GNN*, mà là **cần dự đoán điều gì, cho đối tượng nào, tại thời điểm nào, để hỗ trợ quyết định gì?** Nếu câu hỏi này chưa rõ, pipeline có thể xử lý hàng triệu mẫu và mô hình vẫn đạt điểm kiểm thử cao nhưng không cải thiện hoạt động thực tế.

Bài học thuộc chương **Dữ liệu và pipeline** của module **AI_DEEP_LEARNING**. Phạm vi ứng dụng bao gồm thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Để các thí nghiệm ấy có ý nghĩa, trước hết cần chuyển yêu cầu nghiệp vụ thành **một hợp đồng dự đoán rõ ràng**: đối tượng, thời điểm, nhãn, đầu vào, hành động và tiêu chí đánh giá.

Sau bài này, người học có thể:

1. Phân biệt **KPI nghiệp vụ**, **quyết định cần hỗ trợ**, **đầu ra mô hình** và **loss huấn luyện**.
2. Xác định **đơn vị quan sát** (observation unit), độ hạt (grain) và khóa duy nhất cho mỗi ví dụ.
3. Xác định **thời điểm dự đoán**, cửa sổ đặc trưng, chân trời dự báo và thời điểm nhãn trưởng thành.
4. Phát hiện các dạng **rò rỉ dữ liệu** khi nối sự kiện, xây nhãn và chia tập.
5. Viết đặc tả đủ chính xác để kỹ sư dữ liệu xây pipeline và nhóm mô hình triển khai thí nghiệm.

## 1. Từ mong muốn kinh doanh đến một quyết định có thể hành động

Những yêu cầu như “giảm giao hàng trễ”, “giải quyết ticket nhanh hơn”, “phát hiện bất thường trong cuộc gọi” hay “cá nhân hóa nội dung” thường là **mục tiêu nghiệp vụ**, chưa phải bài toán dự đoán. Chúng thiếu câu trả lời về đối tượng ra quyết định, thời điểm hành động và kết quả cần dự đoán.

Hãy xem ví dụ đơn hàng:

| Cấp độ | Câu trả lời minh họa | Vai trò |
|---|---|---|
| **Kết quả nghiệp vụ** | Giảm tỷ lệ đơn không được giao trước hạn cam kết | Mục tiêu cuối |
| **Quyết định** | Đơn nào cần ưu tiên kiểm tra và điều phối thêm nguồn lực? | Hành động khả thi |
| **Thời điểm hành động** | Ngay sau khi đơn được chấp nhận và hạn giao đã được chốt | Lúc cần dự đoán |
| **Đầu ra dự đoán** | Xác suất đơn không được giao đúng hạn | Kết quả mô hình |
| **Mục tiêu học máy** | Học xác suất rủi ro từ dữ liệu có nhãn, ví dụ với binary cross-entropy | Tín hiệu tối ưu |

Giả sử đội điều phối chỉ có năng lực kiểm tra bổ sung **50 đơn/ngày**. Khi đó, xếp hạng những đơn có nguy cơ cao nhất rồi chọn **top 50** có thể phù hợp hơn một ngưỡng phân loại tạo ra hàng nghìn cảnh báo. Con số 50 chỉ là **giả định cho bài học**, không phải dữ liệu nghiệp vụ thực tế.

Một mô hình dự đoán tốt chưa chắc tạo ra giá trị: còn cần người dùng nhận kết quả đúng lúc, có khả năng can thiệp và có cách đo hiệu quả can thiệp.

~~~mermaid
flowchart LR
    A["Vấn đề kinh doanh"] --> B["Quyết định có thể thay đổi"]
    B --> C["Đối tượng và thời điểm"]
    C --> D["Đầu ra dự đoán"]
    D --> E["Nhãn và dữ liệu đầu vào"]
    E --> F["Huấn luyện và đánh giá"]
    F --> G["Hành động và đo kết quả"]
    G --> A
~~~

Trước khi viết mã, nên hỏi:

- Ai sử dụng kết quả và có thể làm điều gì dựa trên kết quả?
- Dự đoán phải có **trước thời điểm nào** để hành động còn kịp?
- Hệ thống sẽ dự đoán cho những đối tượng nào và với tần suất nào?
- Chi phí **bỏ sót** và **báo động nhầm** khác nhau ra sao?
- Chỉ số nghiệp vụ nào sẽ được đo để xác nhận dự án thực sự hữu ích?

## 2. Chọn đúng loại mục tiêu dự đoán

Một mong muốn kinh doanh có thể được mô hình hóa thành nhiều loại đầu ra. Loại mục tiêu phải khớp với **quyết định**, không đơn thuần với loại mạng nơ-ron đang có.

| Loại bài toán | Đầu ra | Ví dụ | Chỉ số tham khảo |
|---|---|---|---|
| **Phân loại nhị phân** | Xác suất hoặc nhãn có/không | Đơn có giao trễ không? | Precision, recall, PR-AUC, calibration |
| **Phân loại đa lớp** | Một trong nhiều lớp | Ticket thuộc nhóm thanh toán, giao hàng hay kỹ thuật? | Macro-F1, confusion matrix |
| **Phân loại đa nhãn** | Nhiều nhãn cùng lúc | Đoạn âm thanh có cả còi và tiếng động cơ? | Per-label precision/recall, macro-F1 |
| **Hồi quy** | Một giá trị liên tục | Số phút giao hàng dự kiến trễ | MAE, RMSE, sai số theo nhóm |
| **Dự báo** | Một hoặc nhiều giá trị tương lai | Lượng cuộc gọi của 24 giờ kế tiếp | MAE, RMSE, sai số theo chân trời |
| **Xếp hạng** | Thứ tự ưu tiên | 50 đơn cần can thiệp sớm | Precision@K, Recall@K, lợi ích hành động |
| **Phát hiện/định vị** | Đối tượng và vị trí | Vùng hỏng trên ảnh kiện hàng | mAP, IoU |
| **Dự đoán đồ thị** | Nhãn nút, nhãn cạnh hoặc liên kết | Máy có nguy cơ lỗi, cặp nút sẽ kết nối | Metric tương ứng với cấp dự đoán |

Đầu ra dự đoán không quyết định duy nhất kiến trúc. Một Transformer có thể dùng để phân loại văn bản, hồi quy hoặc dự báo; một mạng CNN có thể phân loại ảnh hoặc định vị lỗi. Kiến trúc phù hợp chỉ nên được chọn **sau khi** chốt dữ liệu có thể quan sát và mục tiêu cần học.

### KPI nghiệp vụ khác loss huấn luyện

Với bài toán giao trễ nhị phân, mô hình có thể tối ưu binary cross-entropy:

\[
\mathcal L=-\frac{1}{N}\sum_{i=1}^{N}
\left[y_i\log \hat p_i+(1-y_i)\log(1-\hat p_i)\right].
\]

Loss thấp cho thấy mô hình học tốt theo một tiêu chí thống kê, nhưng **không đồng nghĩa với giảm số đơn giao trễ**. Hệ thống còn cần lựa chọn đúng nhóm có thể can thiệp trong giới hạn 50 lượt/ngày. Do đó, nên tách:

1. **Chỉ số mô hình:** PR-AUC, Precision@50, Recall@50, độ hiệu chuẩn xác suất.
2. **Chỉ số vận hành:** số cảnh báo được xử lý đúng hạn, thời gian xử lý và chi phí.
3. **Chỉ số nghiệp vụ:** tỷ lệ giao đúng hạn, số ca giao trễ được ngăn ngừa, hiệu quả so với quy trình trước.

## 3. Đơn vị quan sát: một ví dụ đại diện cho điều gì?

**Đơn vị quan sát** là đối tượng cụ thể mà một dự đoán áp dụng cho nó. Với dữ liệu dạng bảng, đơn vị quan sát thường ứng với **một hàng đặc trưng**. Với dữ liệu ảnh, văn bản, âm thanh hay đồ thị, một ví dụ có thể chứa nhiều tensor hoặc cấu trúc phức tạp, nhưng vẫn phải biết rõ **ai/cái gì được chấm điểm, ở mốc nào**.

| Câu hỏi | Đơn vị quan sát | Khóa xác định ví dụ |
|---|---|---|
| Đơn hàng nào có nguy cơ giao trễ? | Một đơn hàng khi được chấp nhận | `order_id` |
| Mặt hàng nào có nguy cơ bị hỏng? | Một mặt hàng thuộc một đơn | `(order_id, item_id)` |
| Khách hàng nào có nguy cơ rời bỏ trong tháng tới? | Một khách hàng tại một ngày chấm điểm | `(customer_id, as_of_date)` |
| Máy nào có thể hỏng trong bảy ngày? | Một máy ở một mốc 06:00 | `(machine_id, snapshot_at)` |
| Khung hình nào có lỗi sản phẩm? | Một khung hình của camera | `(camera_id, frame_id)` |
| Đoạn âm thanh nào chứa tiếng bất thường? | Một cửa sổ thời gian của bản ghi | `(recording_id, start_ms, end_ms)` |
| Ticket mới nào phải chuyển cấp? | Một ticket khi được tạo | `ticket_id` |
| Liên kết nào sẽ xuất hiện trong mạng giao dịch? | Một cặp nút tại mốc chụp đồ thị | `(source_id, target_id, snapshot_at)` |

### Bản ghi nguồn chưa chắc là ví dụ huấn luyện

Một đơn hàng có nhiều mặt hàng và nhiều sự kiện quét mã; một cuộc gọi có nhiều đoạn âm thanh; một ticket có hàng chục tin nhắn. Các dòng nguồn là **thành phần và sự kiện**, chưa chắc là **đơn vị dự đoán**.

Nếu câu hỏi là “đơn hàng nào sẽ giao trễ?”, đơn vị quan sát phải là **đơn** ở thời điểm chấm điểm. Việc nhân nhãn của đơn cho mọi sự kiện quét mã rồi chia ngẫu nhiên theo dòng dễ khiến các dòng cùng đơn lọt vào cả train và test; mô hình có thể ghi nhớ dấu hiệu của đơn và tạo kết quả đánh giá lạc quan.

**Nguyên tắc chọn độ hạt:** đối tượng có nhãn, đối tượng bị tác động và đối tượng được đánh giá phải được xác định nhất quán. Nếu quyết định ở mức đơn nhưng dữ liệu nguồn ở mức mặt hàng, phải tổng hợp phù hợp; nếu quyết định ở mức mặt hàng, phải có nhãn đủ chi tiết cho từng mặt hàng.

### Một thực thể có thể tạo nhiều quan sát

Với giám sát máy móc mỗi sáng, khóa `(machine_id, snapshot_at)` khác khóa chỉ gồm `machine_id`. Các mốc liên tiếp có thể sử dụng **cửa sổ cảm biến chồng lấn** và **khoảng dự đoán sự cố chồng lấn**; các ví dụ do đó không hoàn toàn độc lập.

Nếu mục tiêu là dự đoán **tương lai cho những máy đã biết**, nên đánh giá theo thời gian. Nếu mục tiêu là áp dụng cho **máy chưa từng thấy**, cần đánh giá theo nhóm máy. Đơn vị quan sát cũng quyết định cách chia dữ liệu và ý nghĩa của chỉ số kiểm thử.

## 4. Định nghĩa thời điểm dự đoán, cửa sổ và độ trễ nhãn

Đối với bài toán có trục thời gian, cần đặc tả năm thành phần:

1. **\(t_0\) — Thời điểm dự đoán (prediction time):** mốc mô hình phải trả kết quả và người dùng còn có thể hành động.
2. **Cửa sổ đặc trưng (lookback window):** khoảng lịch sử được phép nhìn, chẳng hạn 24 giờ trước \(t_0\).
3. **Chân trời dự báo (prediction horizon):** khoảng tương lai mà nhãn nói đến, chẳng hạn 7 ngày sau \(t_0\).
4. **Quy tắc nhãn:** cách diễn giải một diễn biến tương lai thành \(y\).
5. **Thời điểm nhãn đủ chín (label maturity):** mốc đủ muộn để có thể tin tưởng kết quả đã được quan sát đầy đủ, kể cả dữ liệu đến trễ.

~~~text
  Dữ liệu lịch sử hợp lệ          Dự đoán / hành động        Xảy ra kết quả     Nhãn đủ chín
<------------------------------|---------------------->|------------------>|----------> thời gian
                               t0                    Hết chân trời    Đối soát hoàn tất
              X(t0)             y_hat(t0)                      y
~~~

Một sự kiện có thể có hai thời điểm:

- **`occurred_at`**: sự kiện xảy ra thật khi nào.
- **`available_at`**: khi nào pipeline hoặc hệ thống dự đoán có thể truy cập sự kiện đó.

Một sự kiện xảy ra trước \(t_0\) nhưng đến sau \(t_0\) **không phải đặc trưng hợp lệ tại thời điểm dự đoán**. Quy tắc an toàn để tái dựng dữ liệu lịch sử là:

\[
t_{\mathrm{occurred}}\leq t_0
\quad\text{và}\quad
t_{\mathrm{available}}\leq t_0.
\]

Đây là yêu cầu **point-in-time correctness**. Nó ngăn mô hình offline nhìn thấy thông tin mà hệ thống online chưa thể biết. Thông tin được xác nhận **sau \(t_0\)** có thể dùng để tạo **nhãn** cho việc huấn luyện sau này, nhưng không được nhập vào **đặc trưng của dự đoán tại \(t_0\)**.

Ví dụ, thời điểm giao thực tế có thể dùng xác định đơn giao trễ sau khi giao, nhưng không thể làm biến đầu vào của mô hình lúc vừa xác nhận đơn. Văn bản ghi chú của nhân viên sau khi xử lý ticket cũng không thể xuất hiện trong input của mô hình phân loại ticket ngay lúc tạo.

## 5. Ví dụ xuyên suốt: cảnh báo đơn hàng không giao đúng hạn

### 5.1. Viết yêu cầu thành hợp đồng dự đoán

**Yêu cầu nghiệp vụ giả định:** “Đội điều phối cần biết ngay sau khi nhận đơn những đơn nào có nguy cơ không được giao trước hạn cam kết, để ưu tiên kiểm tra 50 đơn mỗi ngày.”

Trong bài này, giả định **hạn giao `promised_at` đã được xác nhận và lưu tại thời điểm đơn được chấp nhận**. Nếu trong quy trình thực tế hạn giao chỉ được chốt sau khi chấp nhận đơn, phải đổi mốc dự đoán sang lúc đã biết hạn giao hoặc thay lại mục tiêu.

| Trường cần chốt | Đặc tả minh họa |
|---|---|
| **Quyết định** | Ưu tiên đơn cần can thiệp sớm |
| **Người dùng** | Đội điều phối |
| **Đơn vị quan sát** | Một đơn đã được chấp nhận |
| **Khóa** | `order_id` |
| **Thời điểm dự đoán** | `accepted_at`, khi hạn giao đã chốt |
| **Đầu ra** | \(P(y=1\mid X(t_0))\), rủi ro không giao đúng hạn |
| **Nhãn dương \(1\)** | Giao sau `promised_at`, hoặc chưa giao khi đủ thời gian đối soát |
| **Nhãn âm \(0\)** | Giao tại hoặc trước `promised_at` |
| **Đơn bị hủy** | Tạm tách thành nhóm riêng, không tự gán nhãn 0 |
| **Thời điểm nhãn đủ chín** | `promised_at + 7 ngày` trong giả định đối soát này |
| **Giới hạn hành động** | Tối đa 50 đơn/ngày |
| **Đánh giá dự đoán** | Precision@50, Recall@50, PR-AUC, calibration |
| **Đánh giá tác động** | Số đơn giao trễ ngăn ngừa được, chi phí can thiệp |

**Về đơn bị hủy:** việc loại khỏi nhãn nhị phân ở đây chỉ là **giả định didactic** để không nhập nhằng “giao trễ” với “hủy”. Nếu tình trạng hủy liên quan đến rủi ro giao trễ, loại chúng có thể tạo **selection bias**. Phải thống nhất chính sách hủy với nghiệp vụ, theo dõi tỷ lệ loại trừ và cân nhắc mục tiêu riêng khi cần.

### 5.2. Tạo nhãn từ lịch sử: bốn đơn minh họa

Dữ liệu dưới đây hoàn toàn **giả định**. Hệ thống chỉ coi nhãn đủ chín sau **7 ngày kể từ hạn giao**, để đối soát dữ liệu đến trễ:

| Đơn | `accepted_at` | `promised_at` | Kết quả về sau | Nhãn |
|---|---|---|---|---|
| DH-101 | 01/02/2026 09:00 | 03/02/2026 18:00 | Giao 03/02 lúc 14:00 | \(0\) |
| DH-102 | 01/02/2026 11:00 | 02/02/2026 18:00 | Giao 03/02 lúc 09:00 | \(1\) |
| DH-103 | 02/02/2026 08:00 | 04/02/2026 18:00 | Chưa giao đến 11/02 lúc 18:00 | \(1\) |
| DH-104 | 02/02/2026 10:00 | 04/02/2026 18:00 | Hủy 03/02 | Tách khỏi nhãn nhị phân |

Với DH-103, tại thời điểm **05/02/2026**, chưa đủ cơ sở gán nhãn theo quy tắc đối soát 7 ngày đã chọn. “Chưa quan sát đủ kết quả” không đồng nghĩa với nhãn \(0\).

Các nhãn \(1\) và \(0\) mô tả **kết quả sau khi nhận đơn**; mô hình chỉ được thấy **dữ liệu có sẵn tại `accepted_at`** khi đưa ra dự đoán.

### 5.3. Đặc trưng hợp lệ và đặc trưng rò rỉ

| Có thể dùng nếu đã sẵn có tại \(t_0\) | Không được dùng để dự đoán tại \(t_0\) |
|---|---|
| Khu vực gửi/nhận, loại dịch vụ, loại hàng được khai báo | `delivered_at` của chính đơn |
| Hạn cam kết đã chốt và thời gian từ nhận đơn đến hạn | Thời lượng giao thực tế của đơn |
| Tồn kho hoặc số đơn đang xử lý tại thời điểm nhận đơn | Số lần giao thất bại về sau |
| Thống kê trễ hạn từ các đơn cũ đã biết kết quả trước \(t_0\) | Tỷ lệ trễ theo vùng tính bằng cả đơn chưa kết thúc tại \(t_0\) |
| Dự báo thời tiết được công bố trước \(t_0\), nếu có | Thời tiết quan sát thực tế của những ngày sau \(t_0\) |

Trường có tên “thống kê lịch sử” vẫn có thể làm lộ tương lai nếu được tính bằng dữ liệu **của toàn bộ giai đoạn** thay vì tính lại tại mốc `accepted_at` của từng đơn.

### 5.4. Một hợp đồng dữ liệu có thể bàn giao

Đây là **mẫu minh họa để trao đổi**, không phải cấu hình có thể chạy trực tiếp:

~~~yaml
problem: late_delivery_risk
decision: prioritize_manual_review
observation_unit: accepted_order
observation_key: [order_id]
prediction_at: accepted_at
required_known_field: promised_at_as_of_accepted_at
output: probability_of_missing_committed_deadline
positive_label: delivered_late_or_unfulfilled_after_maturity
negative_label: delivered_on_or_before_deadline
excluded_policy: canceled_orders_review_separately
label_maturity: promised_at_plus_7_days
features: only_events_occurred_and_available_by_prediction_at
evaluation:
  split: chronological
  capacity: top_50_orders_per_day
  metrics: [precision_at_50, recall_at_50, pr_auc, calibration]
~~~

Cần xác nhận cách xử lý đơn hủy, dữ liệu chưa giao, thay đổi hạn giao, múi giờ, sự kiện đến trễ và trường hợp nhãn không rõ ràng. Mẫu không thay thế tài liệu nghiệp vụ đã được phê duyệt.

## 6. Từ sự kiện nguồn đến một hàng đặc trưng đúng thời điểm

Pipeline có thể nhận dữ liệu từ bảng đơn hàng, dòng mặt hàng, các sự kiện kho, vị trí tuyến giao, trạng thái đối soát và thống kê lịch sử. Nối tất cả chỉ bằng `order_id` sẽ tạo nhiều hàng cho một đơn và có thể kéo sự kiện tương lai vào đầu vào.

~~~mermaid
flowchart TD
    A["Đơn đã xác nhận: order_id, accepted_at, promised_at"] --> K["Chốt khóa và thời điểm dự đoán"]
    B["Sự kiện kho, tuyến, khu vực"] --> F["Lọc theo thời điểm xảy ra và sẵn có <= accepted_at"]
    K --> G["Một hàng đặc trưng X(t0) / order_id"]
    F --> G
    C["Kết quả giao sau t0"] --> Y["Gán nhãn khi đã đối soát đủ lâu"]
    G --> J["Tập ví dụ đã căn đúng thời gian"]
    Y --> J
    J --> S["Train / validation / test"]
~~~

Giả mã dưới đây minh họa cách dựng một quan sát. Các hàm và thuộc tính như `days`, `delivery_time_as_of`, `aggregate_as_of` là **khái niệm mô phỏng**, cần hiện thực theo dữ liệu thực:

~~~python
def make_observation(order, events, training_cutoff):
    t0 = order.accepted_at
    due = order.promised_at_as_known_at(t0)
    maturity = due + days(7)

    # Không dùng ví dụ có nhãn chưa đủ thời gian quan sát.
    if maturity > training_cutoff:
        return None
    if order.was_canceled_by(maturity):
        return None

    # Dùng sự kiện tương lai CHỈ để xây nhãn đã đối soát.
    delivered_at = order.delivery_time_as_of(maturity)
    y = int(delivered_at is None or delivered_at > due)

    # Dữ liệu đầu vào chỉ gồm những gì hệ thống đã biết tại t0.
    visible_events = [
        e for e in events
        if e.related_to(order)
        and e.occurred_at <= t0
        and e.available_at <= t0
    ]
    X = aggregate_as_of(visible_events, t0)
    X.update(order.fields_known_at(t0))

    return {"order_id": order.id, "as_of": t0, "X": X, "y": y}
~~~

Quy tắc này cần được bổ sung xử lý **timezone**, phiên bản lịch sử của hạn cam kết, bản ghi sửa/xóa, độ trễ đồng bộ và thời điểm có thể kiểm chứng nhãn. Không dùng trạng thái giao hàng chỉ được xác nhận **sau mốc `maturity`** để tự sửa nhãn tại mốc trước đó.

### Các bất biến để kiểm tra pipeline

1. Mỗi `order_id` có **không quá một hàng** trong bài toán “dự đoán lúc nhận đơn”.
2. Mỗi hàng có **một mốc dự đoán** và **một quy tắc gán nhãn** nhất quán.
3. Tất cả đặc trưng đều có thể tái tạo từ các bản ghi sẵn có **as-of \(t_0\)**.
4. Nhãn chỉ được đưa vào tập học khi đã đủ thời gian quan sát.
5. Số lượng mẫu bị loại vì hủy, thiếu dữ liệu hay chưa đủ nhãn được báo cáo rõ.

Nếu sản phẩm muốn **chấm lại cùng một đơn nhiều lần trong quá trình vận chuyển**, phải đổi khóa quan sát thành `(order_id, snapshot_at)` và định nghĩa lại thời điểm, cửa sổ, nhãn cũng như cách chia dữ liệu. Đây là **một bài toán với độ hạt khác**, không chỉ là thêm hàng vào bảng cũ.

## 7. Những bẫy thường gặp khi đặt mục tiêu dự đoán

### 7.1. Dự đoán một điều đã xảy ra

Nếu mô hình được gọi **sau khi đơn đã trễ**, tính đúng nhãn giao trễ có thể rất dễ nhưng không giúp cảnh báo sớm. Điểm kiểm thử cao không bù được việc dự đoán quá muộn để ra quyết định. Cần xác định \(t_0\) dựa trên **thời hạn hành động**, sau đó mới tìm dữ liệu có thể dùng tại mốc ấy.

### 7.2. Dùng nhãn thay thế không khớp mục tiêu

Đội vận hành muốn giảm số đơn giao trễ, nhưng một bộ dữ liệu có nhãn “đơn được điều phối viên đánh dấu rủi ro”. Nhãn này phản ánh **quyết định của người điều phối trong quá khứ**, có thể mang sai lệch từ chính quy trình cũ; nó không tương đương với kết quả “đơn giao trễ”. Có thể sử dụng nhãn thay thế nếu thực sự cần, nhưng phải giải thích giới hạn và đánh giá trên **mục tiêu nghiệp vụ thật**.

### 7.3. Gán nhãn âm khi chưa quan sát đủ tương lai

Dự đoán “máy có hỏng trong 7 ngày tới hay không” tại ngày 01/03, nhưng dữ liệu mới thu thập đến 03/03: chưa thấy lỗi **không có nghĩa** là máy sẽ không hỏng trong cả bảy ngày. Đây là vấn đề **nhãn chưa trưởng thành**. Nếu thiết bị ngừng được theo dõi trước khi chân trời kết thúc, còn có thể phát sinh **censoring**, cần một quy tắc xử lý riêng.

### 7.4. Nối dữ liệu khiến hàng bị nhân đôi

Một đơn có năm sự kiện vận chuyển. Nếu nối `orders` với `shipment_events` mà không chọn hoặc tổng hợp sự kiện, một đơn có thể tạo thành năm hàng; số lượng mẫu giả tạo tăng lên, các đơn có nhiều sự kiện được tính trọng số lớn hơn, và các sự kiện tương lai dễ bị đưa vào pipeline. Cần xác định **grain và cardinality kỳ vọng** trước mỗi phép join.

### 7.5. Chia ngẫu nhiên các hàng có liên hệ

Ảnh của cùng một sản phẩm, các đoạn của cùng cuộc gọi, cửa sổ liên tiếp của cùng cảm biến hoặc các giao dịch của cùng một khách hàng có thể rất giống nhau. Chia ngẫu nhiên theo hàng khiến mô hình gặp các phiên bản gần trùng của cùng đối tượng ở cả train và test.

Chọn cách chia theo **tình huống sẽ gặp khi triển khai**: dữ liệu tương lai trên thực thể đã biết, thực thể chưa từng gặp hoặc cả hai. Trong chuỗi thời gian, cần kiểm tra thêm cửa sổ chồng lấn và những sự kiện mục tiêu kéo dài qua ranh giới train/test.

### 7.6. Đặc trưng “lịch sử” nhưng được tính bằng tương lai

Ví dụ, trung bình tỷ lệ giao trễ của một khu vực được tính từ **toàn bộ tập dữ liệu**, rồi gán trở lại vào từng đơn. Đối với đơn ở đầu giai đoạn, phép tính này chứa cả kết quả xảy ra sau ngày dự đoán. Tên cột không phải bằng chứng rằng đặc trưng an toàn; chỉ có thể xác nhận bằng **dòng thời gian của dữ liệu và cách xây cột**.

### 7.7. Can thiệp lịch sử làm thay đổi nhãn quan sát

Nếu các đơn được nhân viên can thiệp kịp thời sẽ giao đúng hạn, dữ liệu lịch sử không còn phản ánh chỉ **rủi ro tự nhiên**. Một đơn có nguy cơ cao có thể nhận nhãn “không trễ” vì được cứu. Đây là vấn đề **phản hồi từ chính sách can thiệp**.

Do đó, Precision@K chỉ mô tả khả năng nhận diện kết quả quan sát dưới quy trình hiện có; nó **không tự đo tác dụng nhân quả** của việc can thiệp. Muốn kiểm tra số đơn trễ thực sự được ngăn ngừa, cần thiết kế đánh giá tác động phù hợp, ví dụ thử nghiệm có nhóm đối chứng khi khả thi và được thống nhất với vận hành.

### 7.8. Mỗi bộ phận định nghĩa nhãn khác nhau

Dashboard có thể xem “đã giao” là đã chuyển cho đơn vị vận chuyển, trong khi khách hàng xem “đã giao” là đã nhận hàng thành công. Cả hai đều là sự kiện có thật, nhưng **khác nhau về ý nghĩa nghiệp vụ**. Cần chốt **nguồn sự thật của nhãn**, quy tắc đối soát, chính sách cập nhật và người sở hữu định nghĩa.

## 8. Đơn vị quan sát với các kiểu dữ liệu học sâu

Các mô hình học sâu có thể nhận tensor nhiều chiều, chuỗi token, đồ thị hoặc nhiều nguồn tín hiệu; tuy vậy, **đơn vị quan sát vẫn phải khớp với quyết định**.

| Miền | Yêu cầu và lúc dự đoán | Đơn vị quan sát, nhãn | Rủi ro cần tránh |
|---|---|---|---|
| **Ảnh** | Phát hiện kiện hàng bị hỏng khi đi qua camera kiểm tra | Một lượt kiểm tra kiện hàng; nhãn do kiểm định sau đó | Nhiều ảnh của cùng kiện bị chia sang cả train/test |
| **Âm thanh** | Dự đoán cuộc gọi cần chuyển cấp từ 60 giây đầu | Một cuộc gọi đã kéo dài ít nhất 60 giây; nhãn chuyển cấp sau đó | Dùng phần âm thanh sau giây 60 làm đặc trưng |
| **Văn bản** | Phân loại ticket cần xử lý khẩn lúc được gửi | Một ticket tại lúc tạo; nhãn theo quy trình xác nhận | Dùng ghi chú nhân viên hoặc kết quả xử lý về sau |
| **Chuỗi thời gian** | Dự đoán máy có hỏng trong bảy ngày từ mốc 06:00 | Một máy tại một mốc 06:00; nhãn sự cố trong tương lai | Cửa sổ lặp, nhãn chồng lấn, tín hiệu đến trễ |
| **Đồ thị** | Dự đoán liên kết mới trong mạng giao dịch | Một cặp nút ở mốc chụp đồ thị; nhãn cạnh sẽ xuất hiện | Dùng cấu trúc đồ thị đã chứa các cạnh của tương lai |
| **Đa phương thức** | Đánh giá nội dung bài đăng khi vừa gửi | Một bài đăng, gồm ảnh và mô tả có sẵn lúc gửi | Dùng phiên bản nội dung được sửa sau đăng |

### Nhiều tensor vẫn có thể là một ví dụ

Một ticket có thể có văn bản, ảnh đính kèm và metadata; các encoder riêng tạo nhiều vector, sau đó được kết hợp để dự đoán **một mức ưu tiên cho ticket**. Tương tự, một mô hình đồ thị dùng thông tin nhiều nút lân cận nhưng nhãn có thể thuộc **một nút**, **một cạnh** hoặc **toàn đồ thị**, tùy câu hỏi. **Hình dạng đầu vào không tự quyết định độ hạt nhãn.**

### Những vấn đề khi nhãn do chuyên gia gán

Trong ảnh y khoa, âm thanh bất thường hoặc nội dung kiểm duyệt, nhãn có thể cần người đánh giá. Phải định nghĩa:

- Đối tượng nào được gán nhãn và nhãn ở cấp ảnh, vùng ảnh, đoạn âm thanh, bản ghi hay hồ sơ?
- Hướng dẫn gán nhãn và cách xử lý trường hợp bất đồng hoặc không chắc chắn.
- Các mẫu có chung người dùng, phiên thu thập, thiết bị hay đối tượng nguồn được giữ cùng nhóm khi đánh giá hay không?
- Người gán nhãn có thể sử dụng bằng chứng xuất hiện **sau thời điểm dự đoán** không? Nếu có, cần bảo đảm bằng chứng đó chỉ dùng để xây **nhãn**, không làm thành **input** cho mô hình tại \(t_0\).

Ví dụ, chuyên gia nghe toàn bộ cuộc gọi để gán “có chuyển cấp về sau” có thể hợp lệ. Sai sót xảy ra nếu mô hình được yêu cầu dự đoán từ 60 giây đầu nhưng pipeline lại đưa **toàn bộ cuộc gọi** vào encoder.

## 9. Thiết kế chia tập và đánh giá theo mục tiêu triển khai

Trước khi chọn tỷ lệ train/validation/test, hãy hoàn thành câu:

> Khi hệ thống được triển khai, nó cần dự đoán cho **[đối tượng]** tại **[mốc thời gian]**, chỉ biết **[những dữ liệu đã có]** và chưa biết **[kết quả tương lai]**.

Ví dụ:

> Hệ thống dự đoán cho từng đơn vừa chấp nhận, sau khi hạn giao được chốt, dựa trên dữ liệu đã có lúc xác nhận và chưa biết trạng thái giao thực tế.

Từ đó mới chọn chiến lược đánh giá:

1. **Train:** dùng các quan sát có mốc dự đoán trước, và chỉ dùng những nhãn đã trưởng thành tính tại mốc huấn luyện giả định.
2. **Validation:** trên giai đoạn sau train, để chọn đặc trưng, mô hình, siêu tham số và cách ra quyết định.
3. **Test:** trên giai đoạn sau validation, giữ độc lập để ước lượng hiệu quả sau cùng; không dùng test để liên tục điều chỉnh cấu hình.
4. **Tách nhóm khi cần:** nếu mục tiêu là áp dụng lên khách hàng, máy hoặc địa điểm chưa gặp, các thực thể thử nghiệm phải không xuất hiện trong train.
5. **Xử lý cửa sổ chồng lấn:** trong dự báo chuỗi thời gian, nếu nhãn hoặc thông tin giữa các quan sát trải qua ranh giới chia tập, cần cân nhắc khoảng trống thời gian (purge/embargo) hoặc mô phỏng huấn luyện theo từng mốc để tránh dùng thông tin chưa có.

Tiền xử lý cũng phải theo cùng quy tắc: các giá trị thống kê để chuẩn hóa, mô hình embedding được fine-tune, bộ từ vựng tự học, lựa chọn đặc trưng, PCA hoặc cách mã hóa nhãn phải được **fit từ dữ liệu được phép dùng** tại thời điểm tương ứng, không học từ test rồi công bố kết quả test như thể độc lập.

Nếu dùng dữ liệu đa phương thức, cần tách đúng **đối tượng nguồn**: chẳng hạn nhiều ảnh của một kiện hàng hoặc nhiều đoạn âm thanh của cùng cuộc gọi nên không bị phân tán bừa bãi giữa các tập.

## 10. Đo chất lượng phù hợp với năng lực hành động

Xét một ngày có **1.000 đơn** và **100 đơn giao trễ** theo kết quả lịch sử. Mô hình xếp hạng rủi ro; trong **50 đơn điểm cao nhất**, có **30 đơn giao trễ**. Tất cả con số ở đây là **giả định minh họa**:

\[
\operatorname{Precision@50}=\frac{30}{50}=60\%,
\qquad
\operatorname{Recall@50}=\frac{30}{100}=30\%.
\]

Precision@50 trả lời **“trong 50 trường hợp được chọn, bao nhiêu là dương tính?”**. Recall@50 trả lời **“trong toàn bộ trường hợp dương tính, 50 lượt xử lý tìm ra bao nhiêu?”**

Với tỷ lệ dương tính \(100/1000=10\%\), chọn ngẫu nhiên 50 đơn có **kỳ vọng** nhận khoảng \(50\times10\%=5\) đơn giao trễ. Đây là mức tham chiếu đơn giản, **chưa đo được tác động của can thiệp** và không thay thế phép đánh giá hiệu quả nghiệp vụ.

Nên kiểm tra thêm:

- **Calibration:** nhóm đơn có xác suất dự báo khoảng 70% có thực sự giao trễ gần 70% không?
- **Hiệu quả theo thời gian:** kết quả có giảm trong mùa cao điểm hoặc khi quy trình thay đổi không?
- **Phân khúc nghiệp vụ:** khu vực xa, các loại dịch vụ, khách hàng mới có bị bỏ sót nhiều không?
- **Tài nguyên vận hành:** mô hình có tạo đúng số lượt xử lý khả thi và kết quả có đủ sớm để can thiệp không?
- **Tác động sau triển khai:** so với chính sách cũ, số đơn giao đúng hạn tăng bao nhiêu khi có hành động dựa trên dự đoán?

**Accuracy** thường không đủ cho bài toán hiếm: nếu chỉ 1% đơn bị trễ, mô hình dự đoán tất cả là “không trễ” vẫn đạt 99% accuracy nhưng không phát hiện được đơn nào cần giúp. Chỉ số nên phản ánh **nhóm dương, giới hạn nguồn lực và chi phí quyết định**.

## 11. Bài tập ứng dụng

### Bài A — Ticket hỗ trợ khách hàng

Bộ phận chăm sóc khách hàng cần phát hiện **ticket mới** có nguy cơ **phải chuyển cho chuyên viên cấp cao trong 48 giờ tới**. Khi ticket được gửi, hệ thống có tiêu đề, mô tả, ngôn ngữ và loại tài khoản. Nội dung trao đổi với nhân viên và lý do chuyển cấp chỉ xuất hiện sau đó. Đội trực có thể kiểm tra thêm tối đa **20 ticket mỗi giờ**.

Hãy xác định: (1) đơn vị quan sát, (2) thời điểm dự đoán, (3) nhãn 1 và 0, (4) ba đầu vào hợp lệ, (5) hai đầu vào gây rò rỉ, (6) một chỉ số đánh giá phù hợp với năng lực 20 ticket/giờ.

### Bài B — Thiết bị và chuỗi thời gian

Một nhà máy chấm điểm **mỗi máy mỗi ngày lúc 06:00**. Mục tiêu là dự đoán **máy có hỏng trong bảy ngày tiếp theo** dựa trên 24 giờ dữ liệu cảm biến gần nhất. Kết quả xác nhận sự cố có thể đến trễ thêm **hai ngày**.

Hãy nêu: (1) khóa của đơn vị quan sát, (2) cửa sổ đặc trưng, (3) chân trời và thời điểm nhãn đủ chín, (4) nguy cơ khi chia ngẫu nhiên từng cửa sổ, (5) chiến lược chia tập nếu sẽ dự báo cho các máy hiện hữu trong tương lai.

### Bài C — Kiểm tra một kết quả “99% accuracy”

Nhóm phát triển nói mô hình dự đoán đơn giao trễ đạt **99% accuracy**. Họ lấy **mỗi lần quét mã vận đơn** làm một hàng, gán cho hàng đó nhãn giao trễ của đơn, dùng cả cột **thời gian giao hàng thực tế** và chia các hàng ngẫu nhiên vào train/test.

Hãy chỉ ra **ít nhất bốn vấn đề** cần giải quyết trước khi tin vào kết quả.

### Tự đối chiếu

**Bài A:** đơn vị là **một ticket khi được tạo**, khóa `ticket_id`, thời điểm dự đoán là lúc gửi. Nhãn 1 nếu chuyển cấp trong 48 giờ, nhãn 0 nếu không chuyển cấp và đủ thời gian quan sát; ticket bị hủy hoặc chưa quan sát đủ cần quy tắc riêng. Đặc trưng hợp lệ gồm tiêu đề, mô tả, ngôn ngữ và loại tài khoản đã có khi gửi. Nội dung trao đổi về sau và quyết định chuyển cấp là các trường rò rỉ nếu dùng làm input. Có thể đánh giá **Precision@20** theo giờ, kèm quy tắc cho giờ có ít hơn 20 ticket.

**Bài B:** khóa `(machine_id, snapshot_at)`. Cửa sổ đặc trưng là 24 giờ **trước 06:00**, với dữ liệu thực sự đã được ghi nhận/sẵn có. Chân trời là bảy ngày; nhãn trưởng thành tối thiểu sau bảy ngày cộng hai ngày xác nhận. Các cửa sổ của cùng máy có thể chồng lấn dữ liệu và nhãn; với mục tiêu dự báo trên máy hiện hữu trong tương lai, ưu tiên **chia theo thời gian**, đồng thời kiểm tra ranh giới các cửa sổ.

**Bài C:** có nhiều hàng cho cùng một đơn; các dòng cùng đơn có thể lọt vào cả train và test; thời gian giao thực tế là thông tin tương lai và gây rò rỉ; chưa định nghĩa mốc dự đoán và lúc dữ liệu sẵn có; chưa có quy tắc xử lý đơn chưa giao; accuracy có thể đánh lừa nếu tỷ lệ giao trễ thấp. Cần thiết kế lại hợp đồng dự đoán trước khi chọn kiến trúc mạng nơ-ron.

## 12. Checklist nghiệm thu đặc tả trước khi xây pipeline

| Hạng mục | Câu hỏi phải trả lời được |
|---|---|
| **Mục tiêu nghiệp vụ** | Chỉ số nào cần cải thiện và ai sở hữu? |
| **Quyết định** | Ai sử dụng dự đoán, làm gì, có giới hạn nguồn lực nào? |
| **Loại đầu ra** | Dự đoán xác suất, lớp, giá trị, vị trí hay thứ tự? |
| **Đơn vị quan sát** | Một ví dụ tương ứng với đối tượng nào và mốc nào? |
| **Khóa** | Có khóa duy nhất và quy tắc xử lý trùng/nhân bản không? |
| **Thời điểm dự đoán** | Khi nào mô hình phải trả kết quả để còn hành động được? |
| **Đặc trưng hợp lệ** | Mỗi trường đã xảy ra và thực sự có sẵn tại \(t_0\) chưa? |
| **Nhãn** | Định nghĩa lớp dương/âm, trường hợp mơ hồ, nguồn sự thật và người xác nhận? |
| **Nhãn trưởng thành** | Mốc nào mới đủ thời gian quan sát và đối soát? |
| **Quần thể mục tiêu** | Những đối tượng nào được chấm điểm, đối tượng nào bị loại và vì sao? |
| **Chia dữ liệu** | Có phản ánh trường hợp triển khai, thời gian và nhóm thực thể không? |
| **Chỉ số mô hình** | Đo được khả năng dự đoán đúng loại lỗi, đúng công suất hành động không? |
| **Chỉ số kinh doanh** | Có đo được lợi ích sau khi con người hoặc hệ thống can thiệp không? |
| **Vận hành** | Ai giám sát độ trễ, thay đổi dữ liệu, cập nhật nhãn và đánh giá định kỳ? |

## 13. Ghi nhớ

- **Yêu cầu nghiệp vụ** cần được chuyển thành **quyết định khả thi**, **đầu ra dự đoán** và **thước đo thành công**.
- **Đơn vị quan sát** trả lời câu hỏi “mô hình chấm điểm cho **ai/cái gì, tại thời điểm nào**?”; nó chi phối khóa dữ liệu, cách tạo nhãn và cách chia tập.
- **\(t_0\)** quyết định thông tin nào được phép dùng làm đặc trưng. Cần xem cả thời điểm sự kiện xảy ra và thời điểm dữ liệu thực sự sẵn có.
- **Nhãn có thể đến từ tương lai**, nhưng chỉ nên dùng để huấn luyện khi đủ thời gian quan sát; không đưa dữ liệu tương lai vào đầu vào dự đoán tại \(t_0\).
- **Đánh giá phải mô phỏng đúng tình huống triển khai**: thời gian, thực thể, giới hạn hành động và chi phí sai lầm.
- **Loss thấp hay accuracy cao không tự động chứng minh hiệu quả nghiệp vụ**; giá trị cần được xác nhận qua quyết định và kết quả thực tế.

Khi những điều này được thống nhất, nhóm mới có nền tảng đáng tin cậy để xây pipeline dữ liệu, chọn kiến trúc học sâu cho từng loại tín hiệu và so sánh các phương pháp học biểu diễn, tối ưu hóa qua thực nghiệm.

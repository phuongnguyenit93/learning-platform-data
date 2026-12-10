# Đo độ bao phủ theo thời gian, nguồn và nhóm đối tượng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **độ bao phủ sự kiện/bản ghi từ nguồn đến đích** với **độ đầy đủ giá trị trong các cột đã nhận**.
2. Xác định **tập dữ liệu kỳ vọng, khóa sự kiện, tử số, mẫu số, thời điểm quan sát** và điều kiện kết thúc kỳ trước khi tính tỷ lệ bao phủ.
3. Đo độ bao phủ theo **thời gian phát sinh**, **hệ thống nguồn** và **nhóm đối tượng**, bao gồm cả tổ hợp của các chiều này.
4. Phân biệt **đến đích tại cutoff**, **đến đúng hạn** và **sẵn sàng cho người dùng**; giải thích sự kiện đến muộn, phát lại và nạp bù làm thay đổi kết quả như thế nào.
5. Thực hiện đối soát với manifest bằng **PostgreSQL**, phân nhóm dữ liệu không làm mất bản ghi thiếu và xử lý khóa trùng.
6. Dùng **Java 17** để tổng hợp kết quả theo nguồn, nhóm và ngày; thiết lập kiểm soát, cảnh báo và quy trình điều tra thiếu dữ liệu.

## 1. Độ bao phủ là gì và vì sao phải đo?

Trong module **DATA_QUALITY**, chất lượng dữ liệu cần được đánh giá theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Riêng với chiều **đầy đủ (completeness)**, hai câu hỏi rất dễ bị nhầm lẫn:

- **Đầy đủ trường:** trong những hàng đang có, trường bắt buộc như `customer_id` có giá trị hay không?
- **Đầy đủ tập dữ liệu / độ bao phủ (coverage):** trong những đối tượng hay sự kiện **đáng lẽ phải có**, bao nhiêu đối tượng đã thực sự có ở tầng đích cần sử dụng?

Ví dụ hệ thống nguồn phát **10.000 sự kiện giao dịch phân biệt**, nhưng kho đích chỉ nhận **9.800 sự kiện**. Nếu tất cả 9.800 hàng nhận được đều có `customer_id`, ta có:

- Tỷ lệ đầy đủ `customer_id` **trong phần đã nhận**: **9.800/9.800 = 100%**.
- Tỷ lệ bao phủ sự kiện **nguồn–đích**: **9.800/10.000 = 98%**.

Con số 100% không phủ nhận 200 sự kiện đang thiếu. Ngược lại, có thể nhận đủ 10.000 sự kiện nhưng một số hàng vẫn thiếu các thuộc tính bắt buộc. Hai phép đo phải được báo cáo riêng.

**Độ bao phủ chỉ có ý nghĩa khi có tập kỳ vọng đáng tin.** Lấy số hàng ở đích làm cả tử và mẫu sẽ tạo ra tỷ lệ 100% giả; bản ghi không đi tới đích vốn không thể xuất hiện trong phép đếm của chính đích đó.

### 1.1. Các dạng bao phủ phổ biến

| Dạng | Đơn vị kỳ vọng | Minh họa | Điều cần xác minh |
|---|---|---|---|
| **Sự kiện nguồn–đích** | `event_id` của sự kiện nguồn | 990/1.000 sự kiện đã có tại raw zone | Manifest nguồn đầy đủ, khóa đúng, cutoff rõ |
| **Thực thể nghiệp vụ** | `customer_id`, `order_id` hay `payment_id` | 490/500 khách hàng thuộc tập phải đồng bộ | Danh sách thực thể đang có hiệu lực |
| **Báo cáo/partition** | Ngày, batch hoặc tập bản ghi đã chốt | 29/30 partition đã được xuất bản đủ | Lịch kỳ vọng và điều kiện chốt partition |
| **Thuộc tính** | Hàng thuộc diện bắt buộc có một trường | 970/1.000 đơn PAID có `paid_at` | Điều kiện áp dụng và thời hạn đồng bộ |
| **Nhóm đối tượng** | ID kỳ vọng của mỗi kênh, phân khúc, nguồn | 95% khách VIP từ nguồn POS đã tới đích | Nhóm lấy từ nguồn để cả ID thiếu vẫn có nhóm |

Trong bài này, phép đo chính là **bao phủ các ID sự kiện kỳ vọng từ nguồn đến đích**, sau đó phân rã theo thời gian, nguồn và nhóm đối tượng. Các dạng khác áp dụng nguyên tắc tương tự nhưng **khóa và tập kỳ vọng** có thể khác.

## 2. Hợp đồng đo lường: điều kiện để con số có thể kiểm toán

Đặt:

- \(E\): tập khóa sự kiện **kỳ vọng** từ nguồn có thẩm quyền trong phạm vi đang đo.
- \(R_t\): tập khóa sự kiện đã được tiếp nhận tại đích **không muộn hơn thời điểm quan sát \(t\)**.
- \(E_g\): tập con của \(E\) thuộc một nhóm \(g\).

Khi \(|E_g| > 0\):

\[
\operatorname{Coverage}(g,t)
= \frac{|E_g \cap R_t|}{|E_g|}\times100\%.
\]

Số sự kiện còn thiếu tại thời điểm \(t\):

\[
\operatorname{Missing}(g,t)
= |E_g| - |E_g \cap R_t|.
\]

Các tập trên chứa **khóa logic phân biệt**. Một sự kiện phát lại hai lần vẫn chỉ đóng góp một đơn vị vào tử số; số hàng dư do phát lại phải đo trong chiều **duy nhất**.

### 2.1. Những thông tin bắt buộc phải công bố

| Thuộc tính | Ví dụ cấu hình | Nếu thiếu sẽ dẫn đến |
|---|---|---|
| **Mục đích sử dụng** | Báo cáo đối soát thanh toán cuối ngày | Không biết độ bao phủ bao nhiêu là đủ |
| **Nguồn kỳ vọng** | Manifest sự kiện đã chốt của hệ thống thanh toán | Không thể phát hiện sự kiện chưa tới đích |
| **Grain và khóa** | Cặp `(source_system, event_id)` | Trùng ID giữa hai nguồn, đếm sai |
| **Tập đủ điều kiện** | Sự kiện ngày 09/12 theo event time, loại hủy theo hợp đồng đã duyệt | Mẫu số thay đổi tùy người đo |
| **Thời điểm quan sát** | `2026-12-10 02:00:00+07` | Kết quả các lần chạy khó đối chiếu |
| **Đích cần phục vụ** | Raw zone, bảng chuẩn hóa hay dashboard | Có ở raw chưa chắc đã tới báo cáo |
| **Trục thời gian** | Ngày nghiệp vụ `Asia/Ho_Chi_Minh` từ `event_at` | Sự kiện qua nửa đêm vào sai kỳ |
| **Phân nhóm** | `source_system`, `customer_segment` từ manifest | Sự kiện thiếu không có nhóm để thống kê |
| **Chính sách đến muộn** | Kỳ đang mở, cutoff tạm thời, chốt sau đối soát | Gọi sai “mất” cho dữ liệu chưa đến hạn |
| **Đơn vị và phiên bản metric** | `coverage_pct`, rule version 1 | Không giải thích được sự thay đổi số liệu |

Nếu manifest đang trong quá trình phát, phải phân biệt **kỳ chưa chốt / đang tạm tính** và **kỳ đã xác nhận toàn bộ danh sách kỳ vọng**. Trạng thái dữ liệu chưa đủ cơ sở không đồng nghĩa với đạt 100% hoặc thất bại vĩnh viễn.

### 2.2. Khóa ghép để không trộn lẫn các hệ thống

Không nên mặc định `event_id = '123'` là duy nhất trên tất cả nguồn. Hai nguồn `POS` và `WEB` có thể cùng phát ID `123` cho **hai sự kiện khác nhau**. Nếu nguồn quy định ID chỉ duy nhất trong mỗi ngày, khóa có thể cần cả `business_date`; nếu ID bất biến toàn vòng đời trong từng nguồn, `(source_system, event_id)` là đủ.

**Phải dùng đúng hợp đồng khóa của nguồn**, không thêm hoặc bỏ thành phần khóa chỉ để tăng chỉ số. Phần ví dụ bên dưới giả định `(source_system, event_id)` là khóa duy nhất ổn định của một sự kiện logic.

## 3. Đo theo thời gian: event time, cutoff và tiến độ kỳ

### 3.1. Ba câu hỏi khác nhau

Một sự kiện phát sinh lúc **23:58 ngày 09/12/2026**, đích nhận lúc **00:22 ngày 10/12/2026**, dashboard công bố lúc **00:28 ngày 10/12/2026**, tất cả theo giờ Việt Nam.

| Câu hỏi | Kết luận trong ví dụ |
|---|---|
| Sự kiện thuộc **ngày nghiệp vụ** nào? | **09/12**, nếu ngày xác định theo `event_at` |
| Sự kiện **đã tới đích lúc 00:15** chưa? | **Chưa**, vì `ingested_at` là 00:22 |
| Sự kiện **đã tới đích lúc 00:30** chưa? | **Đã**, nếu receipt tại đích là bằng chứng đáng tin |
| Có **đến trong 15 phút** kể từ event time không? | **Không**, vì độ trễ ingest = 24 phút |
| Có **sẵn sàng cho người dùng lúc 00:25** chưa? | **Chưa**, nếu `published_at` là 00:28 |

Do đó, cần phân biệt các metric:

- **Coverage tại cutoff:** ID kỳ vọng có xuất hiện tại một tầng xác định trước \(t\) không?
- **Timely delivery:** ID kỳ vọng có lần nhận đầu tiên **trong hạn SLA/SLO** không?
- **Publication coverage:** ID kỳ vọng đã thực sự có trong sản phẩm dữ liệu để người dùng truy cập trước \(t\) không?
- **Freshness:** dữ liệu công bố đã phản ánh tới mốc thời gian sự kiện/watermark nào?

Đo độ đầy đủ tại 00:30 có thể tốt hơn tại 00:15; điều đó **không xóa vi phạm kịp thời** đã xảy ra.

### 3.2. Cửa sổ thời gian và ranh giới

Nên phân nhóm theo khoảng nửa mở **[start, end)**, chẳng hạn:

- `[09:00,09:15)`: gồm sự kiện đúng 09:00, không gồm đúng 09:15.
- `[09:15,09:30)`: gồm sự kiện 09:15.

Với báo cáo “độ bao phủ theo giờ phát sinh”, dùng **event time** của nguồn làm căn cứ gán giờ. Nếu dùng `ingested_at` ở đích để phân nhóm, những sự kiện chưa tới sẽ không có giờ và không nằm trong mẫu số. Kết quả lúc đó là **lưu lượng nhận theo giờ**, không phải độ bao phủ của sự kiện phát sinh trong giờ.

Khi kỳ trải qua nửa đêm, cần chuẩn hóa **múi giờ và ngày nghiệp vụ**. PostgreSQL `timestamptz` là kiểu thời điểm tuyệt đối; hiển thị/ngày phụ thuộc session timezone. Nếu quy định ngày Việt Nam, có thể dùng `(event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date` hoặc trường `business_date` được nguồn xác lập và kiểm tra nhất quán.

### 3.3. Trạng thái OPEN, PROVISIONAL và FINAL

Mọi số liệu theo ngày/giờ cần biết khả năng còn bổ sung:

1. **OPEN:** nguồn vẫn phát sự kiện hoặc danh sách kỳ vọng chưa hoàn tất. Chỉ nên báo tiến độ và cảnh báo sơ bộ.
2. **PROVISIONAL:** nguồn đã cung cấp một danh sách kỳ vọng theo snapshot, nhưng cửa sổ chấp nhận đến muộn/đối soát chưa kết thúc. Công bố rõ `as_of`.
3. **FINAL:** manifest đã được xác minh, cutoff đóng kỳ đã qua, các kiểm tra bắt buộc đã chạy. Kết quả được lưu cùng snapshot và phiên bản quy tắc.
4. **CORRECTED:** có backfill hoặc chỉnh sửa sau final; tạo phiên bản kết quả mới và giữ lịch sử thay đổi.

**Watermark không phải bằng chứng độc lập rằng không còn sự kiện nào bị thiếu.** Watermark là tín hiệu tiến độ event time theo cơ chế của nguồn/framework; phải kết hợp với manifest, heartbeat hoặc số lượng kỳ vọng để kết luận độ đầy đủ.

### 3.4. Không có dữ liệu: 0% hay không có cơ sở?

Với một nhóm/giờ mà manifest đã **chốt và xác nhận không kỳ vọng sự kiện**, mẫu số bằng 0. Khi đó:

- `coverage_pct` nên là **NULL / NOT_APPLICABLE / NO_EXPECTED_DATA** tùy hợp đồng.
- Nếu lịch kinh doanh quy định **phải có ít nhất một sự kiện**, việc không có ID nguồn là **một kiểm soát heartbeat/volume khác**, không được báo “coverage 100%”.
- Nếu chưa biết nguồn có phát sự kiện không, trạng thái là **UNKNOWN / SOURCE_NOT_FINAL**.

Một ô thời gian trống trên biểu đồ không nên mặc định màu xanh hoặc màu đỏ khi chưa biết trạng thái nguồn.

## 4. Đo theo hệ thống nguồn: phát hiện sự cố bị trung bình tổng che khuất

Hãy chia tập kỳ vọng thành các nguồn: `POS`, `WEB`, `MOBILE`, `PARTNER`. Với mỗi nguồn \(s\):

\[
Coverage_s = \frac{\text{số ID kỳ vọng của nguồn s đã tới đích}}
{\text{số ID kỳ vọng của nguồn s}}.
\]

Giả sử ngày D:

| Nguồn | ID kỳ vọng | Đã nhận | Còn thiếu | Coverage |
|---|---:|---:|---:|---:|
| POS | 9.900 | 9.890 | 10 | **99,90%** |
| PARTNER | 100 | 80 | 20 | **80,00%** |
| **Toàn bộ** | **10.000** | **9.970** | **30** | **99,70%** |

Tổng thể đạt 99,7% nhưng nguồn PARTNER thiếu **20%**. Nếu PARTNER cung cấp giao dịch có giá trị lớn, tỷ lệ tổng cao có thể che giấu sự cố nghiêm trọng.

### 4.1. Trọng số theo thể tích và trung bình không trọng số

Tỷ lệ bao phủ toàn hệ thống theo sự kiện là:

\[
Coverage_{\text{all}} =
\frac{\sum_s \text{arrived}_s}{\sum_s \text{expected}_s}
= \sum_s \frac{N_s}{N}Coverage_s.
\]

Không lấy trung bình trực tiếp hai tỷ lệ 99,90% và 80,00% thành 89,95% rồi gọi đó là coverage toàn hệ thống. Giá trị đúng theo số sự kiện là **9.970/10.000 = 99,7%**.

Tuy nhiên, **89,95% là trung bình đều theo hai nguồn** nếu mục tiêu là coi hai nguồn có trọng lượng bằng nhau. Đó có thể là chỉ số bổ sung có chủ đích, nhưng phải đặt tên khác và công bố phương pháp. Báo cáo vận hành nên hiển thị cả **theo nguồn** lẫn **toàn cục theo thể tích**.

### 4.2. Nguồn thay đổi theo thời gian

Nếu hệ thống vừa thêm một nguồn mới, mẫu số hôm nay có thể gồm những nguồn khác hôm qua. Khi so sánh giữa các ngày:

- Ghi lại **nguồn đang được kỳ vọng hoạt động** cho từng kỳ.
- Phân biệt nguồn mới chưa tích hợp, nguồn tạm dừng hợp lệ và nguồn bị mất dữ liệu.
- Không loại nguồn lỗi khỏi mẫu số chỉ vì nguồn không gửi manifest; đây có thể là lỗi của **bản thân hệ thống đo lường**.
- Theo dõi **health/heartbeat nguồn** để biết cửa sổ 0 sự kiện là bình thường hay có sự cố.
- Kiểm tra phiên bản mapping và tên nguồn, tránh nguồn đổi tên gây chia tách giả.

Nếu không có manifest từ nguồn vì chính nguồn ngừng phát, coverage trên danh sách đã nhận không đủ để phát hiện lỗi đó. Cần **một danh sách nguồn kỳ vọng hoặc lịch hoạt động độc lập**.

## 5. Đo theo nhóm đối tượng: cohort, phân khúc và dữ liệu thiếu

Nhóm đối tượng có thể là:

- Khách hàng **VIP / STANDARD**.
- Đơn hàng **B2B / B2C**.
- Khu vực **Hà Nội / Đà Nẵng / TP.HCM**.
- Phương thức thanh toán hoặc mức giá trị giao dịch.
- Nhóm đang hoạt động, mới tạo hoặc có rủi ro cao.

Với nhóm \(c\):

\[
Coverage_c = \frac{\text{số ID kỳ vọng của nhóm c đã tới đích}}
{\text{số ID kỳ vọng của nhóm c}}.
\]

### 5.1. Phải gắn nhóm từ phía kỳ vọng

Giả sử một giao dịch chưa tới bảng đích. Nếu nhóm khách hàng chỉ được xác định từ cột `segment` của bảng đích, **không có hàng để phân nhóm giao dịch thiếu**. Cần gắn `customer_segment` từ:

1. Manifest nguồn có nhãn nhóm đáng tin; hoặc
2. Danh mục tham chiếu có thể khôi phục **trạng thái nhóm tại thời điểm sự kiện phát sinh**.

Nếu dùng phân khúc **hiện tại** cho dữ liệu lịch sử, khách hàng đổi từ STANDARD thành VIP có thể khiến tỷ lệ của các ngày cũ thay đổi dù pipeline không sửa. Đây là vấn đề **thời điểm hiệu lực (as-of join)**, không phải độ bao phủ tự thay đổi.

### 5.2. Nhóm UNKNOWN và các nhóm chồng nhau

Nếu manifest có `customer_segment IS NULL`, không được xóa các sự kiện này để làm đẹp chỉ số. Có thể đặt nhóm hiển thị là **UNCLASSIFIED**, đồng thời đo **đầy đủ thuộc tính phân khúc** như một quy tắc riêng.

Nếu một sự kiện có thể thuộc cả nhóm “Khách VIP” và “Giao dịch giá trị lớn”, đây là **các nhãn chồng nhau**. Tổng số kỳ vọng của từng nhãn sẽ lớn hơn tổng số sự kiện phân biệt; không cộng các nhóm chồng nhau để ra toàn cục. Muốn cộng được, dùng một chiều phân nhóm **loại trừ nhau và bao phủ toàn bộ**, hoặc tính toàn cục trực tiếp từ tập ID nguồn.

### 5.3. Trung bình có thể thay đổi chỉ vì cơ cấu nhóm

Giả sử hai ngày có chất lượng **tốt hơn trong từng nhóm**, nhưng cơ cấu giao dịch chuyển từ nhóm dễ xử lý sang nhóm khó:

| Kỳ | Nhóm A (đã nhận/kỳ vọng) | Nhóm B (đã nhận/kỳ vọng) | Coverage toàn kỳ |
|---|---|---|---:|
| Ngày 1 | 891/900 = 99% | 90/100 = 90% | **981/1.000 = 98,1%** |
| Ngày 2 | 100/100 = 100% | 837/900 = 93% | **937/1.000 = 93,7%** |

Mỗi nhóm đều cải thiện, nhưng tỷ lệ chung giảm vì nhóm B chiếm phần lớn ngày 2. Đây là một dạng **nghịch lý do thay đổi cơ cấu nhóm** (*Simpson's paradox*).

Vì vậy, dashboard cần hiển thị **tỷ lệ theo nhóm, số kỳ vọng mỗi nhóm và tỷ lệ toàn cục có trọng số**, đặc biệt khi phát sinh nhóm mới hoặc tỷ trọng giao dịch thay đổi mạnh.

## 6. Đo tại giao điểm thời gian × nguồn × nhóm đối tượng

Phân tích một chiều có thể không thấy lỗi nằm ở **một nguồn, một nhóm và một giờ cụ thể**. Ví dụ, nguồn WEB chỉ thất lạc giao dịch VIP trong giờ bảo trì ban đêm.

Cách phân tích:

1. Chọn **cùng phiên bản manifest, snapshot đích, cutoff và quy tắc khóa**.
2. Gán từng sự kiện kỳ vọng vào `business_date` hoặc cửa sổ event-time.
3. Gắn `source_system` và `customer_segment` từ phía nguồn.
4. Đối chiếu `event_id` với đích và gắn cờ **đã nhận / chưa nhận**.
5. Tổng hợp theo từng giao điểm; sau đó tính roll-up theo nguồn, nhóm và toàn cục.
6. Tính `received / expected` ở **mỗi cấp** từ số đếm, không lấy trung bình trực tiếp của phần trăm.

~~~mermaid
flowchart LR
    A["Manifest nguồn: ID + event time + nguồn + nhóm"] --> B["Khóa kỳ vọng phân biệt"]
    C["Receipt ở đích: ID + thời điểm nhận"] --> D["Khử trùng theo khóa / lấy thời điểm nhận đầu"]
    B --> E["LEFT JOIN theo khóa sự kiện"]
    D --> E
    E --> F["Gắn cờ nhận tại cutoff, đúng hạn, thiếu"]
    F --> G["Theo event-time window"]
    F --> H["Theo hệ thống nguồn"]
    F --> I["Theo nhóm đối tượng"]
    G --> J["Giao điểm thời gian × nguồn × nhóm"]
    H --> J
    I --> J
    J --> K["Dashboard + ngưỡng + danh sách ID lỗi"]
~~~

Mỗi ô giao điểm cần có tối thiểu **số kỳ vọng, số nhận, số chưa nhận, tỷ lệ bao phủ, số nhận đúng hạn, cutoff và trạng thái nguồn**. Nhóm ít quan sát nên hiển thị **số lượng tuyệt đối**, vì 1/2 = 50% không thể được giải thích cùng mức độ như 5.000/10.000 = 50% mà bỏ qua độ lớn và tác động.

## 7. Ví dụ tính tay

Giả sử manifest đã xác nhận đúng **10.000 ID sự kiện phân biệt** trong một ngày nghiệp vụ. Đích chỉ chứa những sự kiện có mặt trước cutoff. Phân nhóm từ nguồn:

| Nguồn | Nhóm | ID kỳ vọng | Đã nhận | Nhận trong 15 phút |
|---|---|---:|---:|---:|
| WEB | VIP | 500 | 495 | 480 |
| WEB | STANDARD | 4.500 | 4.455 | 4.400 |
| API | VIP | 1.000 | 990 | 970 |
| API | STANDARD | 4.000 | 3.900 | 3.820 |
| **Toàn bộ** | | **10.000** | **9.840** | **9.670** |

### 7.1. Theo toàn bộ

- **Coverage tại cutoff:** \(9.840/10.000 = \mathbf{98,4\%}\).
- **Sự kiện chưa nhận:** \(10.000 - 9.840 = \mathbf{160}\) ID.
- **Sự kiện đã nhận nhưng quá hạn 15 phút:** \(9.840 - 9.670 = \mathbf{170}\) ID.
- **Tỷ lệ đúng hạn trên ID kỳ vọng:** \(9.670/10.000 = \mathbf{96,7\%}\).

160 ID thiếu và 170 ID đến muộn đều **không đạt mục tiêu “đến trong 15 phút”** nếu tất cả ID nguồn đã quá hạn. Nhưng chúng là hai loại vấn đề khác nhau khi đo **coverage tại cutoff**.

### 7.2. Theo nguồn

| Nguồn | Kỳ vọng | Đã nhận | Coverage | Đúng hạn trên ID kỳ vọng |
|---|---:|---:|---:|---:|
| WEB | 5.000 | 4.950 | **99,0%** | 4.880/5.000 = **97,6%** |
| API | 5.000 | 4.890 | **97,8%** | 4.790/5.000 = **95,8%** |

API có độ bao phủ và độ kịp thời thấp hơn WEB; cần khoanh vùng theo nhóm và giờ để tìm đúng đoạn pipeline chịu ảnh hưởng.

### 7.3. Theo nhóm đối tượng

| Nhóm | Kỳ vọng | Đã nhận | Coverage |
|---|---:|---:|---:|
| VIP | 1.500 | 1.485 | **99,0%** |
| STANDARD | 8.500 | 8.355 | **98,29%** |

Từ ví dụ này, không thể kết luận lỗi chỉ do API hay chỉ do STANDARD. Cần xem **giao điểm** để xác định số lượng và tỷ lệ của từng nguồn × nhóm. Một giao điểm có coverage thấp có thể cần ưu tiên cao nếu là dữ liệu tài chính trọng yếu, dù số hàng ít.

### 7.4. Nếu sự kiện thiếu đến sau cutoff?

Giả sử cả 160 ID còn thiếu đều tới sau cutoff và **đều đã quá hạn 15 phút**:

- Coverage ở cutoff mới có thể tăng lên **100%**.
- Số sự kiện đúng hạn vẫn là **9.670**, nên SLI đúng hạn theo ID nguồn vẫn **96,7%**.
- Cần lưu **hai phiên bản số liệu theo thời điểm quan sát** và hành động đối soát cho giai đoạn thiếu trước đó.

Không dùng phiên bản kết quả mới để xóa lịch sử sự cố hoặc nói một SLA đã trượt nay thành đạt.

## 8. Thực hành PostgreSQL: đo coverage có mẫu số nguồn

Giả định PostgreSQL 14+ và hai bảng:

~~~text
source_event_manifest(
    source_system TEXT,
    event_id TEXT,
    event_at TIMESTAMPTZ,
    business_date DATE,
    customer_segment TEXT
)

pipeline_receipts(
    source_system TEXT,
    event_id TEXT,
    ingested_at TIMESTAMPTZ,
    published_at TIMESTAMPTZ
)
~~~

Hợp đồng của ví dụ:

- Manifest nguồn đã chốt cho ngày được đo, và **mỗi cặp `(source_system,event_id)` là duy nhất** trên toàn phạm vi theo dõi.
- `business_date` được xác định từ event time theo múi giờ **Asia/Ho_Chi_Minh**.
- `customer_segment` trên manifest là nhãn **ở thời điểm sự kiện**, có thể NULL và phải đo lỗi thiếu nhãn riêng.
- `pipeline_receipts` là dữ liệu append-only, mỗi lần nhận có hàng riêng; có thể có nhiều receipt cho cùng một khóa.
- Cutoff là **`2026-12-10 02:00:00+07`**; SLA ingest cho ví dụ là **15 phút** từ `event_at`. Toàn bộ sự kiện ngày 09/12 đã đủ tuổi để đánh giá tại cutoff.

### 8.1. Preflight: xác minh manifest và grain

Trước khi tính coverage, kiểm tra các khóa thiếu, ID trùng và cách gán ngày nghiệp vụ:

~~~sql
-- Các hàng nguồn không có khóa hoặc thời điểm sự kiện:
SELECT
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
           OR event_id IS NULL OR BTRIM(event_id) = ''
    ) AS missing_source_key,
    COUNT(*) FILTER (
        WHERE event_at IS NULL
    ) AS missing_event_time,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL
          AND business_date IS DISTINCT FROM
              (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
    ) AS incorrect_business_date
FROM source_event_manifest
WHERE business_date = DATE '2026-12-09';

-- Kiểm tra manifest có nhân đôi một sự kiện logic:
SELECT source_system, event_id, COUNT(*) AS copies
FROM source_event_manifest
WHERE business_date = DATE '2026-12-09'
  AND source_system IS NOT NULL
  AND event_id IS NOT NULL
GROUP BY source_system, event_id
HAVING COUNT(*) > 1;
~~~

Nếu phát hiện khóa nguồn thiếu/trùng, **không âm thầm dùng `DISTINCT` để làm mẫu số có vẻ hợp lệ**. Cần xác định tập kỳ vọng đúng, ghi sự cố về chất lượng **chính manifest**, rồi mới đưa ra kết luận chính thức. Phép kiểm tra ngày ở trên chỉ rà những hàng đã được gán `business_date = 09/12`; muốn phát hiện sự kiện đáng ra thuộc 09/12 nhưng bị gán sang ngày khác, phải kiểm tra trên **toàn bộ khoảng event time tương ứng** hoặc trên toàn manifest.

Các nhóm nguồn chưa gửi manifest hoàn toàn **không có hàng** trong truy vấn preflight này. Cần thêm registry/heartbeat của các nguồn kỳ vọng để kiểm tra **sự tồn tại của manifest theo nguồn/ngày**.

### 8.2. Đối soát từ nguồn sang đích theo đúng khóa và cutoff

~~~sql
WITH expected AS (
    SELECT
        source_system,
        event_id,
        event_at,
        business_date,
        COALESCE(customer_segment, 'UNCLASSIFIED')
            AS customer_segment
    FROM source_event_manifest
    WHERE business_date = DATE '2026-12-09'
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
      AND event_at IS NOT NULL
),
first_receipt AS (
    SELECT
        source_system,
        event_id,
        MIN(ingested_at) AS first_ingested_at,
        MIN(published_at) AS first_published_at,
        COUNT(*) AS raw_receipt_rows
    FROM pipeline_receipts
    WHERE ingested_at <= TIMESTAMPTZ '2026-12-10 02:00:00+07'
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
    GROUP BY source_system, event_id
),
evaluated AS (
    SELECT
        e.business_date,
        e.source_system,
        e.customer_segment,
        e.event_id,
        e.event_at,
        r.first_ingested_at,
        CASE WHEN r.first_published_at <=
                  TIMESTAMPTZ '2026-12-10 02:00:00+07'
             THEN r.first_published_at
        END AS first_published_at,
        COALESCE(r.raw_receipt_rows, 0) AS raw_receipt_rows,
        CASE
            WHEN r.first_ingested_at >= e.event_at
             AND r.first_ingested_at <=
                   e.event_at + INTERVAL '15 minutes'
            THEN TRUE ELSE FALSE
        END AS arrived_on_time
    FROM expected AS e
    LEFT JOIN first_receipt AS r
        ON r.source_system = e.source_system
       AND r.event_id = e.event_id
)
SELECT
    business_date,
    source_system,
    customer_segment,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NOT NULL
    ) AS received_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NULL
    ) AS missing_at_cutoff,
    COUNT(*) FILTER (
        WHERE first_published_at IS NOT NULL
    ) AS published_events,
    COUNT(*) FILTER (
        WHERE arrived_on_time
    ) AS timely_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE first_ingested_at IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE arrived_on_time
        ) / NULLIF(COUNT(*), 0), 2
    ) AS timely_pct_of_expected
FROM evaluated
GROUP BY business_date, source_system, customer_segment
ORDER BY business_date, source_system, customer_segment;
~~~

**Tại sao dùng `LEFT JOIN` từ nguồn?** Một ID chưa tới sẽ vẫn xuất hiện trong `expected`, với `first_ingested_at = NULL`, nên nằm trong mẫu số và được tính vào `missing_at_cutoff`. `INNER JOIN` sẽ xóa ID thiếu khỏi kết quả rồi làm tỷ lệ bao phủ tăng giả.

**Tại sao dùng `MIN(ingested_at)`?** Để xác định lần nhận đầu tiên, không cho phát lại làm một sự kiện thành nhiều ID đã nhận. `raw_receipt_rows` vẫn có thể dùng để theo dõi dấu hiệu trùng/replay. Nếu bản ghi phát lại có ID giống nhau nhưng nội dung khác nhau, cần đánh giá **nhất quán/chính xác** riêng; không được tự nhận bản ghi đến sớm là bản ghi đúng.

**Chú ý với `published_at`:** phép `MIN(published_at)` tính thời điểm công bố sớm nhất trong các receipt đã nạp trước cutoff. Nếu hệ thống lưu dấu công bố trong bảng riêng, hoặc cập nhật `published_at` trên một hàng đã ghi đè, phải dùng nguồn publication có lịch sử phù hợp. Trong hệ thống thật, cần đảm bảo `published_at >= ingested_at` với mỗi lần xử lý hoặc theo hợp đồng thời gian, và kiểm tra clock skew.

**Giới hạn:** truy vấn giả định manifest đã được xác minh, các khóa có mặt/đúng, và `ingested_at` đáng tin. Nếu không, cần báo trạng thái đo chưa hợp lệ. Một receipt của ID không có trong manifest cũng cần đối soát ngược thành nhóm **unexpected / unreferenced**, không được cộng vào tử số coverage.

### 8.3. Tổng hợp theo giờ event-time để nhận diện khoảng mất dữ liệu

Sử dụng lại các CTE `expected`, `first_receipt`, `evaluated` trong mục 8.2, thay phần `SELECT` cuối bằng:

~~~sql
SELECT
    date_bin(
        INTERVAL '1 hour',
        event_at,
        TIMESTAMPTZ '2000-01-01 00:00:00+00'
    ) AS event_hour_start,
    source_system,
    customer_segment,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NOT NULL
    ) AS received_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NULL
    ) AS missing_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE first_ingested_at IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct
FROM evaluated
GROUP BY event_hour_start, source_system, customer_segment
ORDER BY event_hour_start, source_system, customer_segment;
~~~

`date_bin` ở đây gán giờ theo **thời điểm sự kiện**; `event_hour_start` là `timestamptz`, nên khi hiển thị cần chuyển sang múi giờ mong muốn. Đối với cửa sổ 15 phút, đổi `INTERVAL '1 hour'` thành `INTERVAL '15 minutes'`.

Lưu ý các ô **không có ID kỳ vọng** sẽ không tự xuất hiện trong kết quả. Nếu giám sát muốn có mọi tổ hợp giờ × nguồn đang hoạt động × nhóm chuẩn, cần tạo một bảng **calendar × active source registry × cohort registry**, rồi `LEFT JOIN` số liệu. Khi mẫu số 0, giữ trạng thái `NO_EXPECTED_DATA` hoặc `UNKNOWN_SOURCE` theo hợp đồng, không tự cho tỷ lệ 100%.

### 8.4. Roll-up theo nguồn, nhóm và toàn bộ mà vẫn đúng trọng số

Sử dụng `evaluated` của mục 8.2:

~~~sql
SELECT
    CASE WHEN GROUPING(source_system) = 1
         THEN 'ALL_SOURCES'
         ELSE source_system
    END AS source_scope,
    CASE WHEN GROUPING(customer_segment) = 1
         THEN 'ALL_SEGMENTS'
         ELSE customer_segment
    END AS segment_scope,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NOT NULL
    ) AS received_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE first_ingested_at IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct
FROM evaluated
GROUP BY GROUPING SETS (
    (source_system, customer_segment),
    (source_system),
    (customer_segment),
    ()
)
ORDER BY source_scope, segment_scope;
~~~

Ở cấp tổng, SQL tính từ **số ID kỳ vọng và nhận được**, không tính trung bình của các tỷ lệ phân khúc. Cách này chỉ cộng gộp an toàn khi mỗi sự kiện có **đúng một source và một segment** theo grain đã thống nhất, kể cả nhóm `UNCLASSIFIED`.

### 8.5. Kiểm tra riêng độ đầy đủ thuộc tính trên dữ liệu đã nhận

Giả sử đích có bảng `payments_current(payment_id, customer_id, business_date)` với **một hàng hiện hành cho mỗi giao dịch**. Đây là phép đo **khác coverage nguồn–đích**:

~~~sql
SELECT
    business_date,
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
           OR BTRIM(customer_id) = ''
    ) AS missing_customer_id,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE customer_id IS NOT NULL
              AND BTRIM(customer_id) <> ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS customer_id_complete_pct
FROM payments_current
WHERE business_date = DATE '2026-12-09'
GROUP BY business_date;
~~~

Đừng gọi `customer_id_complete_pct` là tỷ lệ bao phủ từ nguồn. Nếu 200 giao dịch chưa tới `payments_current`, chúng **không nằm trong mẫu số** ở truy vấn này. Cần báo **cả hai metric** để người tiêu thụ hiểu việc thiếu bản ghi và thiếu giá trị.

## 9. Java 17: tổng hợp coverage theo ngày, nguồn và nhóm

Ví dụ dưới đây dùng các sự kiện đã có trong **manifest chốt** và lịch sử **receipt**. Thuật toán chọn lần ingest sớm nhất của mỗi khóa tại cutoff, sau đó nhóm theo ngày nghiệp vụ, nguồn và nhóm khách hàng. Nó là minh họa cho một cửa sổ dữ liệu có giới hạn; với dữ liệu rất lớn, nên thực hiện aggregation bằng SQL/streaming state có checkpoint.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class CompletenessCoverage {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");
    private static final Duration SLA = Duration.ofMinutes(15);

    record Key(String source, String eventId) {}

    record Expected(
            String source, String eventId,
            Instant eventAt, String segment
    ) {
        Expected {
            if (source == null || source.isBlank()
                    || eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing source key");
            }
            Objects.requireNonNull(eventAt, "eventAt");
        }

        Key key() {
            return new Key(source, eventId);
        }
    }

    record Receipt(String source, String eventId, Instant ingestedAt) {
        Key key() {
            return new Key(source, eventId);
        }
    }

    record Group(LocalDate day, String source, String segment) {}

    static final class Counts {
        long expected;
        long received;
        long onTime;

        String coveragePercent() {
            if (expected == 0L) return "NO_EXPECTED_DATA";
            return String.format(java.util.Locale.ROOT, "%.2f%%",
                    100.0 * received / expected);
        }
    }

    static Map<Group, Counts> measure(
            List<Expected> manifest,
            List<Receipt> receipts,
            Instant cutoff
    ) {
        Objects.requireNonNull(cutoff, "cutoff");

        // Validate manifest keys: do not inflate the denominator.
        Map<Key, Expected> expectedByKey = new HashMap<>();
        for (Expected event : manifest) {
            if (expectedByKey.putIfAbsent(event.key(), event) != null) {
                throw new IllegalArgumentException(
                        "Duplicate expected key: " + event.key());
            }
        }

        // Use the first receipt up to the same observation cutoff.
        Map<Key, Instant> firstArrival = new HashMap<>();
        for (Receipt receipt : receipts) {
            if (receipt.ingestedAt() == null
                    || receipt.ingestedAt().isAfter(cutoff)) {
                continue; // Track malformed receipts separately.
            }
            firstArrival.merge(
                    receipt.key(), receipt.ingestedAt(),
                    (a, b) -> a.isBefore(b) ? a : b
            );
        }

        Map<Group, Counts> totals = new HashMap<>();
        for (Expected event : expectedByKey.values()) {
            LocalDate day = LocalDate.ofInstant(
                    event.eventAt(), BUSINESS_ZONE);
            String segment = event.segment() == null
                    ? "UNCLASSIFIED" : event.segment();
            Group group = new Group(day, event.source(), segment);
            Counts count = totals.computeIfAbsent(
                    group, ignored -> new Counts());
            count.expected++;

            Instant arrival = firstArrival.get(event.key());
            if (arrival != null) {
                count.received++;
                Duration delay = Duration.between(
                        event.eventAt(), arrival);
                if (!delay.isNegative() && delay.compareTo(SLA) <= 0) {
                    count.onTime++;
                }
            }
        }
        return totals;
    }

    public static void main(String[] args) {
        Instant cutoff = Instant.parse("2026-12-09T19:00:00Z");
        List<Expected> manifest = List.of(
            new Expected("WEB", "E-1",
                    Instant.parse("2026-12-09T08:00:00Z"), "VIP"),
            new Expected("WEB", "E-2",
                    Instant.parse("2026-12-09T08:01:00Z"), "VIP"),
            new Expected("API", "E-1",
                    Instant.parse("2026-12-09T08:02:00Z"), "STANDARD")
        );
        List<Receipt> receipts = List.of(
            new Receipt("WEB", "E-1",
                    Instant.parse("2026-12-09T08:05:00Z")),
            new Receipt("WEB", "E-1",
                    Instant.parse("2026-12-09T08:06:00Z")),
            new Receipt("API", "E-1",
                    Instant.parse("2026-12-09T08:40:00Z"))
        );
        measure(manifest, receipts, cutoff).forEach(
            (group, count) -> System.out.printf(
                "%s | expected=%d | received=%d | onTime=%d | %s%n",
                group, count.expected, count.received,
                count.onTime, count.coveragePercent()));
    }
}
~~~

Giải thích kết quả:

- Nhóm **WEB/VIP** có hai ID kỳ vọng; `E-1` được nhận hai lần nhưng chỉ đếm **một**, `E-2` chưa đến → coverage **1/2 = 50%**, đúng hạn **1**.
- Nhóm **API/STANDARD** có `event_id` cũng là `E-1`, nhưng đó là khóa khác vì nguồn khác → coverage **1/1 = 100%**, đúng hạn **0** vì đến sau 38 phút.
- Nếu chỉ kiểm tra hàng đã có ở đích, chương trình sẽ bỏ qua `WEB/E-2` và báo cáo sai.
- Chương trình **không tự xác minh manifest đã chốt**, không phát hiện một nguồn hoàn toàn không tạo manifest và không xử lý hợp đồng hủy/bỏ qua một event ID; đó là trách nhiệm của tầng quản lý nguồn.

Khi triển khai thực tế, dùng số nguyên cho các bộ đếm, lưu snapshot/cutoff, khóa và phiên bản nguồn; kiểm tra overflow, trạng thái missing timestamp và tính sẵn sàng của manifest. Nếu các nguồn phát ID trùng hợp lệ, **không deduplicate chỉ theo `event_id`**.

## 10. Diễn giải các bất thường và tránh kết luận sai

| Hiện tượng | Có thể là gì? | Cần kiểm tra |
|---|---|---|
| Coverage giảm mạnh tại một giờ | Nguồn ngừng phát, ingest thất bại, batch chưa hoàn tất | Manifest, heartbeat, queue lag, watermark, cutoff |
| Một nguồn có coverage thấp, nguồn khác bình thường | Connector/mapping hoặc mạng của nguồn đó có sự cố | Số lượng kỳ vọng/nhận theo source, lỗi schema, log ingest |
| Nhóm VIP thấp nhưng toàn cục vẫn cao | Dữ liệu trọng yếu của nhóm nhỏ bị bỏ sót | Nguồn phân khúc, ID thiếu, giá trị rủi ro, ngưỡng theo nhóm |
| Coverage tăng sau backfill | Sự kiện trước đó thiếu nay đã có mặt | Thời điểm đến, lịch sử SLO, phiên bản đo trước/sau |
| Count ở đích tăng nhưng coverage không đổi | Replay hoặc tăng số hàng vật lý | `COUNT(DISTINCT key)`, uniqueness, idempotency |
| Nguồn không có ID kỳ vọng | Nguồn không phát hay manifest bị mất | Lịch phát dự kiến, registry, heartbeat độc lập |
| Tỷ lệ giữa hai ngày đổi dù nguồn không xấu đi | Cơ cấu nguồn/cohort thay đổi | Trọng số, kích thước mỗi nhóm, định nghĩa nhóm |
| Một phân khúc “biến mất” ở kết quả | Segment NULL hoặc nhãn thay đổi | Khóa mapping, group UNCLASSIFIED, as-of join |
| Coverage đạt 100% nhưng báo cáo vẫn sai | Dữ liệu có thể không hợp lệ, không chính xác, trùng hoặc trễ | Các chiều chất lượng khác, nguồn chuẩn, SLA |

### 10.1. Coverage không thay thế các chiều chất lượng khác

- **Validity:** ID đã đến nhưng `amount_vnd` âm trái quy tắc có thể phải cách ly.
- **Accuracy:** số tiền có định dạng hợp lệ nhưng khác sổ cái vẫn sai.
- **Consistency:** trạng thái thanh toán và thời điểm cập nhật có thể mâu thuẫn.
- **Uniqueness:** một ID đến hai lần chỉ nên đóng góp một vào coverage nhưng tạo lỗi/replay cần kiểm soát.
- **Timeliness:** ID có mặt cuối kỳ nhưng trễ hạn vẫn không đạt đúng hạn.
- **Completeness trường:** `customer_id` trong ID đã đến vẫn có thể NULL.

Khi cách ly bản ghi sai validity, phải nói rõ đích đang đo là **raw zone** hay **bảng sạch/phục vụ**. Một ID có thể đạt coverage ở raw nhưng **chưa được công bố**, tức coverage ở tầng phục vụ vẫn thiếu. Không đổi tầng đo theo ý muốn để làm đẹp chỉ số.

### 10.2. Không dùng tỷ lệ lỗi thấp để bỏ qua dữ liệu trọng yếu

Giả sử nguồn có 100.000 sự kiện và chỉ thiếu 5 sự kiện, coverage là 99,995%. Nếu 5 ID thuộc thanh toán giá trị lớn, tác động có thể cao hơn hàng nghìn sự kiện nội bộ. Ngoài tỷ lệ, cần nêu **ID thiếu, nhóm nguồn, mức rủi ro, giá trị có khả năng bị ảnh hưởng và thời gian tồn đọng**. Một giá trị giao dịch “có nguy cơ ảnh hưởng” **không tự động** là tổn thất đã xảy ra.

## 11. Đặt ngưỡng và giám sát theo các chiều phân nhóm

Một cấu hình giám sát có thể gồm:

| Phạm vi | Chỉ số/guardrail | Hành động minh họa |
|---|---|---|
| **Toàn pipeline** | Coverage ngày theo ID nguồn ≥ 99,9% tại cutoff đã thỏa thuận | Cảnh báo và đánh giá phạm vi khi không đạt |
| **Từng nguồn** | Không nguồn trọng yếu nào thấp hơn ngưỡng do owner phê duyệt | Điều tra connector và batch của nguồn |
| **Nhóm rủi ro cao** | Không công bố số quyết toán của nhóm có ID thiếu chưa đối soát | Giữ kết quả nhóm, đối soát trước công bố |
| **Cửa sổ 15 phút** | Theo dõi số ID quá hạn, độ trễ p95 và heartbeat | Phát hiện sớm điểm nghẽn, không chờ tới cuối ngày |
| **Tầng phục vụ** | Số ID đã published / số ID kỳ vọng | Kiểm tra trạng thái công bố và data contract |
| **Chất lượng manifest** | Nguồn/ngày kỳ vọng có manifest final, khóa hợp lệ | Nếu thiếu bằng chứng, công bố `UNKNOWN` thay vì PASS |

Đây là **ngưỡng minh họa**; mỗi tổ chức cần đặt SLO theo mục đích sử dụng, quy mô dữ liệu, đặc tính nguồn và chi phí sai. Coverage theo thời gian có thể được đo tại **nhiều cutoff** để theo dõi tiến độ, nhưng SLO phải chỉ rõ cutoff/điều kiện hoàn tất nào dùng để đánh giá chính thức.

### 11.1. Quy trình xử lý dữ liệu thiếu

1. **Xác nhận phép đo:** so khớp manifest đúng phiên bản, khóa, ngày nghiệp vụ, cutoff, nguồn và trạng thái final.
2. **Trích danh sách ID thiếu:** làm anti-join từ expected sang received; lưu ID, nguồn, nhóm, event time và tuổi của lỗi.
3. **Khoanh vùng:** nhóm theo giờ phát sinh, nguồn, cohort, batch/partition và điểm biến đổi đã đi qua.
4. **Điều tra nguyên nhân:** kiểm tra nguồn thực sự phát chưa, queue, dead-letter, schema rejection, lỗi mapping, partition bị bỏ và watermark.
5. **Xử lý có truy vết:** nạp bù idempotent, sửa mapping hoặc khôi phục batch; không tự tạo sự kiện giả để tăng coverage.
6. **Đo lại:** chạy cùng bộ quy tắc tại cutoff mới, ghi **correction version** và kiểm tra downstream, uniqueness, accuracy, timeliness.
7. **Đóng sự cố:** xác minh đối soát, đánh giá báo cáo/khách hàng đã chịu ảnh hưởng, lưu bằng chứng và cập nhật runbook.

**Chỉ đánh dấu sự cố đã sửa khi ID hoặc đối tượng cần có đã xuất hiện ở đúng tầng phục vụ và đã qua kiểm tra bắt buộc.** Một ID được nạp lại vào raw nhưng còn bị cách ly có thể chưa giải quyết xong nhu cầu của người dùng dữ liệu.

## 12. Bài tập thực hành

**Bối cảnh:** Nguồn đã chốt manifest với 10.000 ID sự kiện phân biệt cho ngày 09/12/2026. Đích có 9.840 ID đã nhận tại 02:00 ngày hôm sau và thêm 25 hàng replay, nên tổng hàng vật lý tại đích là **9.865**. Trong 9.840 ID đã nhận, 9.670 ID đến trong vòng 15 phút và còn 170 ID đến sau hạn. Các nhóm theo nguồn và đối tượng:

| Nguồn | Nhóm | ID kỳ vọng | Đã nhận | Đúng hạn |
|---|---|---:|---:|---:|
| WEB | VIP | 500 | 495 | 480 |
| WEB | STANDARD | 4.500 | 4.455 | 4.400 |
| API | VIP | 1.000 | 990 | 970 |
| API | STANDARD | 4.000 | 3.900 | 3.820 |

**Yêu cầu:**

1. Tính tỷ lệ coverage nguồn–đích tại cutoff. Vì sao không dùng 9.865 làm tử số?
2. Số ID còn thiếu là bao nhiêu? Tỷ lệ đúng hạn trong **toàn bộ ID nguồn đã đủ tuổi** là bao nhiêu?
3. Nhóm **API/STANDARD** có coverage bao nhiêu? So sánh với **WEB/VIP**.
4. Tính coverage theo nguồn WEB và API, rồi tính theo nhóm VIP và STANDARD.
5. Nếu 160 ID thiếu đến sau cutoff và đều quá SLA, coverage cuối cùng và tỷ lệ đúng hạn sẽ thay đổi thế nào?
6. Nếu chỉ có nhóm đối tượng trong bảng đích, có thể phân tích chính xác nhóm của 160 ID còn thiếu không?
7. Nếu **nguồn API không gửi manifest cho ngày mới**, báo cáo có thể kết luận API “100% coverage vì không có ID kỳ vọng” không?
8. Đề xuất một metric về **đầy đủ trường** và một metric về **độ chính xác** cần triển khai song song với coverage.

### Đáp án tham khảo

1. \(9.840/10.000 = \mathbf{98,4\%}\). Có **25 hàng replay** nên count thô 9.865 lớn hơn số ID logic; coverage chỉ đếm mỗi ID kỳ vọng một lần.
2. Thiếu \(10.000-9.840=\mathbf{160}\) ID. Đúng hạn \(9.670/10.000=\mathbf{96,7\%}\), theo giả định mọi ID đã qua hạn và đồng hồ đúng.
3. **API/STANDARD:** \(3.900/4.000=\mathbf{97,5\%}\). **WEB/VIP:** \(495/500=\mathbf{99\%}\).
4. **WEB:** \(4.950/5.000=\mathbf{99\%}\). **API:** \(4.890/5.000=\mathbf{97,8\%}\). **VIP:** \(1.485/1.500=\mathbf{99\%}\). **STANDARD:** \(8.355/8.500\approx\mathbf{98,29\%}\).
5. Coverage có thể lên **100%** khi tất cả đã đến; các ID đến muộn **không** khiến tỷ lệ đúng hạn 96,7% tăng.
6. **Không**, vì ID thiếu không có hàng đích để gắn nhóm. Cần nhãn từ manifest hoặc tham chiếu theo thời điểm phát sinh.
7. **Không**. Thiếu manifest của nguồn đang kỳ vọng hoạt động là vấn đề giám sát nguồn, cần trạng thái **UNKNOWN/SOURCE_NOT_FINAL** và heartbeat/registry; mẫu số 0 không đồng nghĩa đạt.
8. Ví dụ: **tỷ lệ `customer_id` có mặt trên các đơn thuộc phạm vi bắt buộc**, và **tỷ lệ số tiền khớp sổ cái đã xác minh theo `payment_id`**. Cả hai phải có mẫu số và nguồn đối chiếu riêng.

### Bài tập mở rộng

Một dashboard tính tỷ lệ toàn cục bằng trung bình cộng của 99% (WEB) và 97,8% (API), được 98,4%. Trong ví dụ này kết quả **vô tình bằng tỷ lệ đúng** vì hai nguồn có cùng mẫu số 5.000. Nếu WEB có 9.900 sự kiện và API có 100 sự kiện, trung bình cộng hai phần trăm sẽ không còn đại diện cho tỷ lệ theo sự kiện; cần dùng **tổng arrived / tổng expected**.

Hãy bổ sung cột `event_hour` từ manifest và tìm **ba giao điểm (giờ, nguồn, nhóm) có nhiều ID thiếu nhất**, sau đó đối chiếu log pipeline trước khi đề xuất backfill.

## 13. Checklist áp dụng vào hệ thống thật

- [ ] Tập kỳ vọng có nguồn có thẩm quyền, **khóa logic duy nhất**, trạng thái final/version và thời gian hiệu lực.
- [ ] Nêu rõ **tầng đích** đang đo: raw, transformed, mart hay sản phẩm công bố.
- [ ] Có định nghĩa **tử số, mẫu số, cutoff, timezone, grain và rule version**.
- [ ] Gắn thời gian theo **event time** nếu mục tiêu là bao phủ sự kiện phát sinh trong một khoảng.
- [ ] Dùng **LEFT JOIN từ tập kỳ vọng** và khử trùng receipt, không dùng count thô làm số ID.
- [ ] Phân nhóm nguồn/cohort từ **bằng chứng phía kỳ vọng**, không chỉ từ hàng đã nhận.
- [ ] Có chiến lược riêng cho **nguồn không có manifest**, nhóm UNCLASSIFIED và nhóm chồng nhau.
- [ ] Coverage toàn cục tính bằng **tổng tử số / tổng mẫu số**, không trung bình sai phần trăm.
- [ ] Phân biệt **coverage tại cutoff, tỷ lệ đúng hạn và published coverage**.
- [ ] Khi mẫu số 0/chưa chắc chắn, trả trạng thái **NO_EXPECTED_DATA/UNKNOWN**, không tự gán 100%.
- [ ] Có thể truy xuất **danh sách ID thiếu**, partition, nguồn, nhóm và thời điểm tồn đọng.
- [ ] Dữ liệu đến muộn/backfill tạo **kết quả có phiên bản**, không xóa lịch sử sự cố.
- [ ] Đối soát và kiểm soát đồng thời các chiều **hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
- [ ] SLO/guardrail theo nguồn và nhóm trọng yếu có owner và hành động rõ ràng.

## Ghi nhớ

- **Độ bao phủ** đo phần sự kiện hoặc đối tượng **kỳ vọng đã thực sự có ở đích**; nó không giống tỷ lệ trường không NULL trên phần đã nhận.
- **Mẫu số phải đến từ nguồn kỳ vọng đáng tin**, có grain, cutoff và quy tắc chốt kỳ rõ ràng; bản ghi vắng mặt không thể được phát hiện bằng cách chỉ truy vấn đích.
- Đo theo **thời gian, nguồn và nhóm đối tượng** giúp tìm các đoạn lỗi mà tỷ lệ toàn cục che khuất; mọi tổng hợp phải dựa trên **số lượng ID**, không trung bình tùy tiện các phần trăm.
- **Replay không làm tăng số ID bao phủ**; dữ liệu đến muộn có thể tăng coverage tại cutoff sau nhưng không sửa được một SLO kịp thời đã trượt.
- SQL/Java hỗ trợ đối soát và giám sát; để kết luận dữ liệu thực sự đáng tin cần thêm nguồn chuẩn, kiểm soát các chiều chất lượng khác, thông tin trách nhiệm và lịch sử sửa lỗi.

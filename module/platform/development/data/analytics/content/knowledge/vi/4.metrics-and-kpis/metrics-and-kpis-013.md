# Đối chiếu các nguồn để bảo đảm cùng một định nghĩa kinh doanh

> **Nguyên tắc:** Hai nguồn dữ liệu chỉ có thể đối chiếu có ý nghĩa khi chúng đang trả lời **cùng một câu hỏi kinh doanh**, trên **cùng đơn vị quan sát, đối tượng, điều kiện lọc và mốc thời gian**. Chênh lệch số liệu là tín hiệu cần điều tra; ép các nguồn ra cùng một con số bằng cách sửa truy vấn tùy tiện không phải là đối soát.

Trong chương **Chỉ số và KPI** của module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Muốn kết luận đáng tin, bước đầu tiên là bảo đảm mọi nhóm hiểu và tính **cùng một chỉ số**. Khi phòng sản phẩm báo “300 đặt chỗ”, phòng vận hành báo “285”, còn phòng tài chính báo “260”, không thể biết khác biệt nằm ở hoạt động kinh doanh hay cách ghi nhận nếu chưa thống nhất định nghĩa.

Sau bài này, bạn có thể phân biệt **lệch định nghĩa** và **lệch dữ liệu**, viết đặc tả một KPI dùng chung, xác định nguồn có thẩm quyền theo từng mục đích, đối soát từ tổng số xuống từng bản ghi, phân loại nguyên nhân chênh lệch, và lập quy trình kiểm tra tự động có thể giải thích cho người ra quyết định.

## 1. Vì sao cùng tên chỉ số lại cho ra các con số khác nhau?

Hãy xét tên báo cáo rất quen thuộc: **“Số đặt chỗ ngày hôm qua”**.

| Nhóm / nguồn | Có thể đang đếm điều gì? | Vì sao số khác? |
|---|---|---|
| Ứng dụng / sự kiện hành vi | Số lần phát sự kiện `booking_confirmed` trong ngày | Có thể gửi trùng khi retry, thiếu sự kiện khi thiết bị mất kết nối hoặc gửi lại sự kiện cũ. |
| Cơ sở dữ liệu giao dịch | Số bản ghi đặt chỗ hiện có trạng thái `CONFIRMED` | Bỏ các đơn đã hủy sau khi từng được xác nhận; phản ánh **trạng thái hiện tại** thay vì số lần xác nhận mới trong ngày. |
| Lịch sử trạng thái giao dịch | Số `booking_id` lần đầu chuyển sang `CONFIRMED` trong ngày | Đo **sự kiện kinh doanh phát sinh**, có thể giữ cả đơn bị hủy về sau. |
| Hệ thống tài chính | Số giao dịch đủ điều kiện ghi nhận doanh thu hoặc số khoản thanh toán đã đối soát | Thời điểm ghi nhận, hoàn tiền, phí và phương pháp kế toán có thể khác với thời điểm xác nhận đặt chỗ. |
| Dashboard tiếp thị | Số lượt chuyển đổi được gán cho chiến dịch hoặc phiên truy cập | Có thể dùng cửa sổ quy gán, đơn vị “người dùng/phiên” và quy tắc loại trừ khác nguồn giao dịch. |

Không nên mặc định chỉ một bảng dữ liệu đúng cho **mọi** mục đích. Nguồn lịch sử trạng thái có thể phù hợp để đếm đặt chỗ mới được xác nhận; sổ kế toán phù hợp để xác định doanh thu đã ghi nhận; bảng sự kiện phù hợp để phân tích hành trình người dùng. Mỗi metric cần xác định nguồn và quy tắc nghiệp vụ có thẩm quyền riêng.

### Hai loại vấn đề phải tách biệt

- **Lệch ngữ nghĩa (semantic mismatch):** Hai bên cùng gọi “đặt chỗ” nhưng một bên đếm đơn tạo mới, bên kia đếm đơn xác nhận; hoặc một bên đếm `booking_id`, bên kia đếm `user_id`. Đây là **hai metric khác nhau**. Cần thống nhất tên và định nghĩa, không cố chỉnh số.
- **Lệch dữ liệu (data discrepancy):** Hai bên đã dùng cùng định nghĩa nhưng một nguồn thiếu bản ghi, phát sự kiện trùng, tải chậm hoặc ghép khóa sai. Đây là vấn đề chất lượng, độ trễ hoặc triển khai phép tính.

Một chỉ số có thể **đúng ngữ nghĩa nhưng sai dữ liệu**, và ngược lại: hai con số bằng nhau tình cờ không chứng minh hai nguồn dùng cùng định nghĩa.

## 2. Chốt “hợp đồng chỉ số” trước khi đối chiếu

Mỗi KPI nên có một đặc tả đủ cụ thể để hai người viết độc lập cùng tạo ra kết quả tương đương. Ví dụ định nghĩa giả định:

**Tên:** `new_confirmed_bookings` — **số đặt chỗ được xác nhận lần đầu trong ngày**.

**Định nghĩa nghiệp vụ:** Đếm số `booking_id` hợp lệ và duy nhất có **lần đầu tiên** chuyển sang trạng thái `CONFIRMED` trong khoảng ngày địa phương, kể cả khi sau đó hủy. Loại đơn thử nghiệm và đơn gian lận nếu chính sách đo lường đã quy định; trạng thái hủy sau đó được theo dõi bằng metric khác.

| Thành phần cần khóa | Quy tắc minh họa |
|---|---|
| **Mục đích** | Theo dõi số đặt chỗ mới được xác nhận, dùng cho KPI sản phẩm/vận hành. |
| **Đơn vị / grain** | Một `booking_id`; mỗi đặt chỗ tối đa đóng góp một đơn vị vào ngày xác nhận đầu tiên. |
| **Điều kiện tính** | Có lần đầu chuyển sang `CONFIRMED`, không phải bản ghi ở trạng thái `PENDING`. |
| **Tử số / mẫu số** | Metric là **số lượng tuyệt đối** nên không có mẫu số; nếu báo tỷ lệ phải viết đặc tả riêng. |
| **Thời điểm nghiệp vụ** | `first_confirmed_at` lấy từ lịch sử giao dịch, không dùng `created_at` hoặc thời điểm ETL. |
| **Kỳ báo cáo** | Nửa mở `[00:00 ngày D, 00:00 ngày D+1)` tại `Asia/Ho_Chi_Minh`. |
| **Loại trừ** | Đơn thử nghiệm (`is_test = true`), các loại giao dịch không hợp lệ theo chính sách được phê duyệt. |
| **Xử lý hủy / hoàn tiền** | Không xóa đóng góp vào “xác nhận mới”; lập metric `cancelled_bookings`, `net_active_bookings` hoặc doanh thu riêng. |
| **Độ trễ và thời điểm chốt** | Đợi dữ liệu lịch sử trạng thái đồng bộ đầy đủ trước khi công bố; có quy tắc tính lại dữ liệu đến muộn. |
| **Nguồn có thẩm quyền** | Lịch sử trạng thái của hệ thống giao dịch, đã qua chuẩn hóa và kiểm tra. |
| **Khóa ghép** | `booking_id` ổn định; nếu các nguồn dùng ID khác, cần bảng ánh xạ có kiểm soát. |
| **Người sở hữu / phiên bản** | Owner nghiệp vụ phê duyệt định nghĩa, owner dữ liệu chịu trách nhiệm triển khai; ghi ngày hiệu lực và phiên bản. |

**Lưu ý:** “Mới được xác nhận trong ngày” và “đang còn hiệu lực cuối ngày” là hai chỉ số khác nhau. Đơn được xác nhận rồi hủy hôm sau vẫn được tính vào metric đầu tiên, nhưng có thể bị loại khỏi metric thứ hai.

### Sáu câu hỏi cần hỏi ở mọi nguồn

1. **Grain:** Mỗi dòng là sự kiện, đơn, dòng sản phẩm, thanh toán hay người dùng? Đếm hàng hay đếm distinct khóa?
2. **Mốc thời gian:** `event_time`, `created_at`, `confirmed_at`, `paid_at` hay `loaded_at`? Múi giờ nào? Khoảng thời gian có bao gồm điểm cuối không?
3. **Trạng thái:** Chỉ xét trạng thái hiện tại hay lịch sử chuyển trạng thái? Có trạng thái tạm, hoàn tác, hủy, hoàn tiền không?
4. **Phạm vi:** Có loại thử nghiệm, bot, gian lận, đơn nội bộ, thị trường hoặc sản phẩm cụ thể không?
5. **Quan hệ và khóa:** Một đặt chỗ có nhiều lần thanh toán, nhiều sự kiện hoặc nhiều dòng hóa đơn không? Khi join có bị nhân bản không?
6. **Độ trễ và phiên bản:** Sự kiện đến muộn, dữ liệu backfill, sửa lỗi lịch sử hay đổi định nghĩa có làm số cũ thay đổi không?

Nếu một câu chưa có câu trả lời, ghi rõ **chưa xác định** trong hợp đồng chỉ số; không tự điền mặc định và biến giả định thành quy tắc chính thức.

## 3. Phân biệt lớp nghiệp vụ và lớp kỹ thuật của dữ liệu

Một chỉ số thường đi qua các lớp sau:

```mermaid
flowchart TD
    A["Quy tắc nghiệp vụ: 'xác nhận lần đầu'"] --> B["Sự kiện thực tế trong hệ thống giao dịch"]
    B --> C["Nguồn dữ liệu: lịch sử trạng thái / event stream"]
    C --> D["Tích hợp: đồng bộ, mapping ID, xử lý đến muộn"]
    D --> E["Mô hình dữ liệu: 1 hàng / booking_id"]
    E --> F["Metric dùng chung: new_confirmed_bookings"]
    F --> G["Dashboard sản phẩm"]
    F --> H["Phân tích Python / R"]
    F --> I["Báo cáo vận hành"]
```

**Business event** là sự kiện thực tế, chẳng hạn một đơn chuyển sang trạng thái đã xác nhận. **Technical event** là một thông điệp ghi nhận sự kiện đó; thông điệp có thể gửi lại nhiều lần. Một bản ghi giao dịch được cập nhật sau khi hủy lại mô tả trạng thái hiện tại.

Tách các lớp này giúp truy ra vì sao hai báo cáo khác nhau:

- Nếu hai nhóm dùng **định nghĩa khác nhau**, sửa lớp metric và tài liệu đặc tả.
- Nếu event stream **thiếu hoặc nhân bản thông điệp**, sửa pipeline, xử lý idempotency, replay và các kiểm tra chất lượng.
- Nếu join bảng `bookings` với `payments` 1–n rồi dùng `COUNT(*)`, phép tính có thể phóng đại số đặt chỗ; cần tổng hợp trước hoặc đếm theo grain đúng.
- Nếu dashboard lọc theo `loaded_at` còn Python lọc theo `confirmed_at`, cả hai có thể chạy đúng mã nhưng trả lời hai câu hỏi thời gian khác nhau.

Đừng dùng việc “số đã bằng nhau” làm điều kiện duy nhất đóng sự cố. Cần chứng minh cả **định nghĩa**, **danh sách đối tượng được tính** và **quy tắc chốt số liệu** đã thống nhất.

## 4. Tình huống đối chiếu ba cách đếm “đặt chỗ xác nhận”

Tất cả dữ kiện dưới đây là **ví dụ giả định để học**, không phải dữ liệu doanh nghiệp thật.

Mục tiêu: đối chiếu số `new_confirmed_bookings` cho **ngày 09/12/2026** theo múi giờ `Asia/Ho_Chi_Minh`, sau khi hệ thống đã hoàn tất đồng bộ dữ liệu kỳ đó.

### Dữ liệu nghiệp vụ từ bảng lịch sử giao dịch đã chuẩn hóa

Bảng dưới là **một dòng cho mỗi `booking_id`**, với thời điểm **xác nhận lần đầu** xác định từ lịch sử chuyển trạng thái. Cột “hiện tại” là trạng thái tại thời điểm đọc dữ liệu sau ngày 10/12/2026.

| `booking_id` | Xác nhận lần đầu (+07:00) | Đơn thử nghiệm? | Trạng thái hiện tại | Sự kiện xác nhận ghi nhận trong ngày 09/12 |
|---|---|---|---|---:|
| B101 | 09/12 10:00 | Không | Đã hủy ngày 10/12 | 1 |
| B102 | 09/12 23:55 | Không | Đã xác nhận | 2 (gửi trùng) |
| B103 | 10/12 00:05 | Không | Đã xác nhận | 0 (phát sinh ngày sau) |
| B104 | Chưa từng xác nhận | Không | Chờ xác nhận | 0 |
| B105 | 09/12 12:00 | **Có** | Đã xác nhận | 1 |
| B106 | 09/12 18:30 | Không | Đã xác nhận | **0 (thiếu sự kiện)** |
| B107 | 08/12 20:00 | Không | Đã xác nhận | 1 (phát lại sự kiện cũ) |

### Kết quả theo từng cách tính

| Cách tính | Đối tượng được tính | Kết quả ngày 09/12 |
|---|---|---:|
| Đếm **dòng event thô** có `event_time` trong ngày | B101 (1), B102 (2), B105 (1), B107 (1) | **5** |
| Đếm **booking_id khác nhau** có event trong ngày | B101, B102, B105, B107 | **4** |
| Lọc event theo đúng định nghĩa nghiệp vụ: đơn thật, xác nhận **lần đầu** đúng ngày, đếm distinct | B101, B102 | **2** |
| Đếm từ lịch sử giao dịch chuẩn theo cùng định nghĩa | **B101, B102, B106** | **3** |
| Đếm bản ghi có **trạng thái hiện tại** là `CONFIRMED`, sau khi loại đơn thử nghiệm, nếu không lọc ngày | B102, B103, B106, B107 | **4** — chỉ số khác, không so trực tiếp |

Sai lệch **5 → 4** do một thông điệp bị gửi lặp; **4 → 2** do loại đơn thử nghiệm B105 và event phát lại của B107; **2 → 3** là khoảng trống thực sự: event stream bị thiếu B106.

Nếu mục tiêu là **xác nhận mới trong ngày 09/12**, số chuẩn theo nguồn lịch sử giao dịch là **3**. Event stream sau chuẩn hóa chỉ thấy **2/3**, thiếu **1** đặt chỗ tương đương **33,3%** số chuẩn trong mẫu nhỏ minh họa. Không nên “bù 1” bằng phép cộng cố định: phải tìm lỗi phát sự kiện hoặc đồng bộ khiến B106 vắng mặt.

B101 cho thấy vì sao dùng `status` hiện tại để đo “xác nhận lần đầu” sẽ làm sai lịch sử. B103 cho thấy ranh giới ngày; B105 cho thấy bộ lọc môi trường thử nghiệm; B107 cho thấy khác biệt giữa **thời điểm thông điệp phát lại** và **thời điểm giao dịch đầu tiên được xác nhận**.

### Cần đối chiếu số nào với sổ tài chính?

Không đối chiếu trực tiếp số **3 đặt chỗ xác nhận mới** với “3 khoản doanh thu ghi nhận” mà mong bằng nhau. Doanh thu có thể được ghi nhận khi cung cấp dịch vụ, thanh toán có thể chia nhiều đợt, đơn có thể hủy, hoàn tiền hoặc khấu trừ phí.

Muốn nối được hai hệ thống, cần một **bảng cầu giải thích biến động** theo `booking_id`, chẳng hạn:

```text
Đặt chỗ xác nhận trong kỳ
→ đặt chỗ hủy / điều chỉnh
→ đặt chỗ đủ điều kiện cung cấp dịch vụ
→ giao dịch thanh toán và hoàn tiền
→ khoản doanh thu được ghi nhận theo quy tắc tài chính
```

Mỗi mũi tên phải có định nghĩa thời gian và phép nối cụ thể. Chỉ số tổng có thể khác mà **không có lỗi** nếu nó đo một giai đoạn khác của vòng đời giao dịch.

## 5. Quy trình đối chiếu có thể lặp lại

### Bước 1 — Chọn một phiên bản định nghĩa có người phê duyệt

Lập hợp đồng chỉ số, ghi rõ owner nghiệp vụ, công thức, bộ lọc, thời gian hiệu lực và nguồn có thẩm quyền. Với định nghĩa đang dùng, **không** cho hai nhóm tùy ý chọn lại nguồn đến khi các con số bằng nhau.

### Bước 2 — Đóng băng phạm vi dữ liệu so sánh

Dùng cùng thị trường, kỳ báo cáo, timezone, phiên bản định nghĩa, thời điểm chốt và độ trễ dữ liệu cho phép. Nếu một bên cập nhật lúc 08:00 còn bên khác lúc 12:00, phải chờ dữ liệu cùng mức hoàn thiện hoặc chỉ rõ khác biệt do độ trễ. Không kết luận lỗi nghiệp vụ từ một ngày chưa được khóa dữ liệu.

### Bước 3 — Chuẩn hóa grain, khóa và các điều kiện

Chuyển cả hai nguồn về **một dòng trên một `booking_id`** cho metric đã chọn; gắn bảng ánh xạ ID nếu cần, loại đơn thử nghiệm theo cùng luật, xử lý event trùng, và tính `first_confirmed_at` theo lịch sử nghiệp vụ.

Nếu ghép bảng nguồn có quan hệ 1–n, hãy tổng hợp bảng con về đúng grain trước khi join hoặc kiểm tra số dòng và số distinct ID trước/sau join.

### Bước 4 — So sánh tổng thể, rồi đi xuống từng lát cắt

Bắt đầu bằng số lượng cuối kỳ, sau đó nhóm theo ngày, thành phố, kênh, sản phẩm, thiết bị hoặc trạng thái. Giữ nguyên **cùng mẫu số và bộ lọc**. Tìm “điểm bắt đầu lệch” theo ngày triển khai, phiên bản app hoặc nguồn phát sự kiện.

### Bước 5 — So tập khóa và phân loại sai lệch

Với `A` là tập khóa được tính từ nguồn chuẩn và `B` là tập khóa được tính từ nguồn khác:

- **`A ∩ B`:** cùng được hai nguồn tính.
- **`A − B`:** có ở nguồn chuẩn nhưng thiếu ở nguồn đối chiếu.
- **`B − A`:** nguồn đối chiếu tính thêm các đối tượng nguồn chuẩn không tính.

Đừng chỉ nhìn `|A| − |B|`: hai nguồn đều đếm 100 nhưng mỗi bên có 10 đối tượng khác nhau vẫn là lỗi đối soát nghiêm trọng.

Phân loại từng chênh lệch: khác thời điểm, khác định nghĩa, thiếu bản ghi, gửi trùng, lỗi mapping khóa, join nhân bản, chậm tải, lọc test/fraud hoặc sửa lịch sử. Ghi rõ **nguyên nhân đã xác nhận** và **nguyên nhân còn giả thuyết**.

### Bước 6 — Sửa tại lớp gây lỗi rồi kiểm tra hồi quy dữ liệu

Đối với B106, cần điều tra pipeline xuất event từ hệ thống giao dịch, retry, dead-letter queue, khóa sự kiện và lịch sử triển khai. Nếu có backfill, phải bảo toàn ID gốc và thời điểm nghiệp vụ, tránh tạo thêm lượt xác nhận giả.

Đối với xung đột định nghĩa, cần cập nhật hợp đồng chỉ số và tên metric, thảo luận việc tính lại các kỳ lịch sử, rồi thông báo thay đổi cho người dùng dashboard. Không sửa dữ liệu giao dịch chỉ để cân số báo cáo.

### Bước 7 — Phê duyệt kết quả và đưa vào giám sát

Báo cáo rõ phần đã giải thích, phần chưa giải thích, độ lớn ảnh hưởng, người xử lý và thời điểm dự kiến đánh giá lại. Đặt kiểm tra tự động ở các tầng dữ liệu liên quan; khi dùng số cho quyết định kinh doanh, cần biết số liệu **đủ điều kiện công bố** hay còn đang điều tra.

## 6. Minh họa đối chiếu bằng Python/pandas

Ví dụ sau dựng lại toàn bộ dữ kiện ở mục 4, có thể chạy độc lập khi đã cài `pandas`. Cột `first_confirmed_at` được giả định đã được xác định đúng từ lịch sử trạng thái, không lấy từ snapshot hiện tại.

```python
import pandas as pd

# Một dòng/booking; ngày giờ có múi giờ +07:00.
bookings = pd.DataFrame([
    ("B101", "2026-12-09T10:00:00+07:00", False),
    ("B102", "2026-12-09T23:55:00+07:00", False),
    ("B103", "2026-12-10T00:05:00+07:00", False),
    ("B104", None, False),
    ("B105", "2026-12-09T12:00:00+07:00", True),
    ("B106", "2026-12-09T18:30:00+07:00", False),
    ("B107", "2026-12-08T20:00:00+07:00", False),
], columns=["booking_id", "first_confirmed_at", "is_test"])

# B102 được phát lại cùng event_id; B107 là phát lại event cũ.
events = pd.DataFrame([
    ("E101", "B101", "2026-12-09T10:00:05+07:00"),
    ("E102", "B102", "2026-12-09T23:55:05+07:00"),
    ("E102", "B102", "2026-12-09T23:55:05+07:00"),
    ("E105", "B105", "2026-12-09T12:00:05+07:00"),
    ("E107", "B107", "2026-12-09T08:00:05+07:00"),
    ("E103", "B103", "2026-12-10T00:05:05+07:00"),
], columns=["event_id", "booking_id", "event_time"])

tz = "Asia/Ho_Chi_Minh"
day = pd.Timestamp("2026-12-09").date()

bookings["confirmed_date"] = (
    pd.to_datetime(bookings["first_confirmed_at"], utc=True)
      .dt.tz_convert(tz).dt.date
)
events["event_date"] = (
    pd.to_datetime(events["event_time"], utc=True)
      .dt.tz_convert(tz).dt.date
)

# Số chuẩn: xác nhận lần đầu đúng ngày, chỉ đơn không phải test.
canonical_ids = set(bookings.loc[
    bookings["confirmed_date"].eq(day) & bookings["is_test"].eq(False),
    "booking_id",
])

events_today = events.loc[events["event_date"].eq(day)].copy()
raw_events = len(events_today)
distinct_event_bookings = events_today["booking_id"].nunique()

# Dedupe theo event_id; đối chiếu với metadata nghiệp vụ từ nguồn chuẩn.
joined = events_today.drop_duplicates("event_id").merge(
    bookings[["booking_id", "confirmed_date", "is_test"]],
    on="booking_id",
    how="left",
    validate="many_to_one",
    indicator=True,
)

eligible = joined.loc[
    joined["_merge"].eq("both")
    & joined["is_test"].eq(False)
    & joined["confirmed_date"].eq(day)
]
event_ids = set(eligible["booking_id"])

missing_in_events = canonical_ids - event_ids
unexpected_in_events = event_ids - canonical_ids

print("Event thô trong ngày:", raw_events)             # 5
print("Booking khác nhau trong event:", distinct_event_bookings)  # 4
print("Event theo định nghĩa:", len(event_ids))         # 2
print("Nguồn chuẩn:", len(canonical_ids))                # 3
print("Thiếu trên event stream:", sorted(missing_in_events))  # ['B106']
print("Event tính thêm:", sorted(unexpected_in_events)) # []

assert raw_events == 5
assert canonical_ids == {"B101", "B102", "B106"}
assert event_ids == {"B101", "B102"}
assert missing_in_events == {"B106"}
```

**Ý nghĩa của ví dụ:** Python giúp tự động hóa việc đếm, chuẩn hóa timezone và tìm khóa lệch. Tuy nhiên, phần quyết định đúng/sai nằm ở **hợp đồng chỉ số, nguồn lịch sử đáng tin, xử lý trạng thái và tiêu chí loại trừ**, không nằm ở việc dùng pandas thay SQL hoặc R.

Trong dữ liệu lớn, nên làm phép đối chiếu tập khóa bằng SQL trên kho dữ liệu và dùng Python/R để khảo sát mẫu ngoại lệ, trực quan hóa xu hướng hoặc phân tích độ lệch theo phân khúc. Các phép xử lý phải có thể tái chạy trên cùng snapshot dữ liệu và phiên bản định nghĩa.

## 7. Quy tắc kiểm tra chất lượng có thể tự động hóa

Đừng chỉ tạo một kiểm tra “tổng hai bảng có bằng nhau không?”. Hãy kiểm tra các **bất biến** theo từng lớp:

| Lớp kiểm tra | Điều kiện ví dụ | Khi không đạt cần làm gì? |
|---|---|---|
| **Schema** | `booking_id`, `status`, `business_event_time` có đúng kiểu dữ liệu và quy tắc null? | Cách ly bản ghi sai, cảnh báo owner pipeline, kiểm tra thay đổi schema. |
| **Khóa** | Bảng metric một hàng/`booking_id`; không có khóa rỗng hoặc đếm lặp ngoài quy tắc | Điều tra nguồn bản sao, khóa không ổn định và join 1–n. |
| **Thời gian** | Thời điểm xác nhận đầu tiên hợp lệ; chuyển UTC sang cùng timezone; cohort chưa đủ thời gian không bị chốt | Sửa cửa sổ, đồng bộ timezone và chính sách late-arriving data. |
| **Ngữ nghĩa** | Không tính test, chỉ tính lần đầu xác nhận; hủy về sau không làm mất lượt xác nhận lịch sử | Kiểm tra mapping trạng thái và logic biến đổi. |
| **Độ phủ** | Tập khóa từ event stream đủ so với nguồn giao dịch sau khi chốt dữ liệu | Xuất danh sách khóa thiếu/thừa, tra pipeline và backfill có kiểm soát. |
| **Tính nhất quán** | Tổng theo thành phố cộng được về tổng toàn nền tảng **nếu mỗi booking thuộc đúng một thành phố theo quy tắc** | Kiểm tra gán nhóm, null, trùng và khóa thay đổi qua thời gian. |
| **Ổn định** | Xu hướng KPI không xuất hiện bước nhảy chưa giải thích ngay sau đổi phiên bản | Đối chiếu thay đổi định nghĩa, triển khai ứng dụng, nguồn và sự kiện. |

Ngưỡng cảnh báo cần dựa trên tính quan trọng của metric, độ trễ cho phép và rủi ro ra quyết định. Một sai khác 1% có thể chấp nhận được trên **dashboard gần thời gian thực chưa chốt dữ liệu**, nhưng không thể mặc định chấp nhận cho **báo cáo tài chính đã khóa kỳ**. Các kiểm tra như tính duy nhất của khóa có thể yêu cầu không sai lệch; các kiểm tra độ phủ giữa nguồn bất đồng bộ cần có **SLA và watermark** rõ ràng trước khi đánh giá.

### Phòng tránh “số đúng giả”

- Hai nguồn cùng có **100** đối tượng nhưng thiếu/thừa những ID khác nhau: kiểm tra tổng **PASS**, kiểm tra tập ID **FAIL**.
- Join với bảng thanh toán nhiều dòng làm một `booking_id` xuất hiện 3 lần: `COUNT(*)` tăng nhưng `COUNT(DISTINCT booking_id)` có thể vẫn đúng. Cần đảm bảo grain khi tính **cả tử số và mẫu số**.
- Một hệ thống cập nhật dữ liệu vào sáng hôm sau: số cuối ngày chưa chốt bị khác số lịch sử; ghi rõ trạng thái **preliminary/final** của báo cáo.
- Metric đổi định nghĩa từ “đặt chỗ được xác nhận” sang “đặt chỗ còn hiệu lực”: chuỗi lịch sử cũ và mới không so sánh trực tiếp nếu thiếu backfill hoặc chú thích version.

## 8. Ai quyết định một định nghĩa là “chính thức”?

Thống nhất bằng **quản trị metric**, không chỉ trao đổi trong tin nhắn. Một quy trình đơn giản:

| Vai trò | Trách nhiệm |
|---|---|
| **Owner nghiệp vụ** | Nêu mục tiêu, quyết định nào sử dụng metric, duyệt điều kiện tính/loại trừ và ngưỡng chấp nhận. |
| **Owner dữ liệu/analytics** | Viết hợp đồng metric, mapping nguồn, phép biến đổi, đối chiếu và giải thích sai lệch. |
| **Nhóm hệ thống nguồn** | Xác nhận ý nghĩa trạng thái, vòng đời giao dịch, thay đổi API/sự kiện và độ trễ phát dữ liệu. |
| **Người dùng chỉ số** | Kiểm tra số liệu có trả lời đúng câu hỏi cần ra quyết định; phản hồi các trường hợp biên. |

Nên lưu một **từ điển chỉ số** gồm tên chính thức, định nghĩa bằng lời, công thức, nguồn dữ liệu, bộ lọc, grain, thời gian, owner, version, lịch sử thay đổi và các dashboard đang phụ thuộc vào metric. Khi thay đổi định nghĩa, lập kế hoạch cập nhật truy vấn/đầu ra liên quan và giải thích khả năng so sánh các kỳ trước.

**Nguồn sự thật duy nhất (*single source of truth*)** là một **quy ước quản trị theo mục đích đo**, không nhất thiết là một cơ sở dữ liệu vật lý chứa tất cả sự thật. Với KPI “xác nhận lần đầu”, nguồn chuẩn có thể là trạng thái giao dịch; với doanh thu được ghi nhận, nguồn chuẩn có thể là sổ kế toán.

## 9. Mẫu biên bản đối soát để ra quyết định

```text
Tên chỉ số chính thức:
Câu hỏi kinh doanh mà chỉ số trả lời:
Owner nghiệp vụ / owner dữ liệu:
Phiên bản định nghĩa và ngày hiệu lực:

Đơn vị/grain:
Điều kiện được tính và loại trừ:
Thời điểm nghiệp vụ / timezone / kỳ báo cáo:
Cửa sổ theo dõi, thời điểm chốt, SLA dữ liệu:
Nguồn chuẩn:
Nguồn được đối chiếu:
Quy tắc mapping ID và xử lý dữ liệu trùng/đến muộn:

Số chuẩn / số đối chiếu / chênh lệch:
Số ID trùng khớp / thiếu / tính thêm:
Sai khác theo ngày, phân khúc, trạng thái:
Nguyên nhân đã xác nhận:
Giả thuyết còn cần kiểm tra:
Ảnh hưởng đến dashboard/KPI/quyết định kinh doanh:

Cách xử lý và người phụ trách:
Khi nào đối chiếu lại:
Trạng thái công bố: sơ bộ / đã chốt / tạm dừng:
Liên kết định nghĩa, truy vấn và phiên bản:
```

Ví dụ thông điệp ngắn gửi người ra quyết định từ tình huống mục 4:

> “Theo định nghĩa ‘đặt chỗ xác nhận lần đầu trong ngày 09/12/2026’, lịch sử giao dịch có **3 đơn hợp lệ**. Sự kiện hành vi sau khi loại trùng, loại đơn thử nghiệm và phát lại có **2 đơn**; thiếu **B106**. Chênh lệch này do dữ liệu event chưa đầy đủ, chưa có bằng chứng KPI giao dịch giảm. Báo cáo chính thức tạm dùng số từ lịch sử giao dịch; nhóm dữ liệu điều tra phát sự kiện và đối chiếu lại sau khi khắc phục.”

Cách diễn đạt đó chỉ ra **metric nào được dùng, vì sao, giới hạn hiện tại và hành động tiếp theo**; không quy kết thay đổi kinh doanh dựa trên sai lệch kỹ thuật.

## 10. Bài tập áp dụng

### Bài 1 — Hai metric cùng tên

Nhóm sản phẩm báo 1.000 “đặt chỗ” trong tháng, dựa trên lần đầu chuyển sang trạng thái xác nhận. Nhóm tài chính báo 850 giao dịch đã ghi nhận doanh thu. Bạn có thể kết luận hệ thống nào sai ngay không? Hãy nêu ba thông tin cần có trước khi đối chiếu.

### Bài 2 — Đếm sau phép join

Bảng `bookings` có 100 đơn được xác nhận, mỗi đơn một dòng. Bảng `payments` có 120 dòng thanh toán vì 20 đơn có hai dòng thanh toán. Phép `INNER JOIN` theo `booking_id` rồi `COUNT(*)` có thể cho kết quả bao nhiêu nếu cả 100 đơn đều có ít nhất một thanh toán? Khi nào nên dùng `COUNT(DISTINCT booking_id)` và còn phải kiểm tra điều gì?

### Bài 3 — Phân loại sai lệch

Một đơn được xác nhận lần đầu lúc **23:55 ngày 09/12/2026 ở Việt Nam**. Dashboard A nhóm theo ngày UTC, dashboard B nhóm theo ngày Việt Nam. Hệ thống có thể gán đơn đó vào cùng ngày hay khác ngày? Đây là lệch dữ liệu hay lệch định nghĩa thời gian?

### Bài 4 — Chọn phép kiểm tra

Hai bảng đều báo 200 khách chuyển đổi. Nhưng khi đối chiếu `user_id`, bảng A có 15 ID chỉ riêng A và bảng B cũng có 15 ID chỉ riêng B. Nhóm có thể coi hai nguồn đã khớp vì tổng bằng nhau không? Cần báo cáo chỉ số đối soát nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Chưa thể kết luận nguồn sai. Cần ít nhất: định nghĩa nghiệp vụ và thời điểm ghi nhận, đơn vị đếm, điều kiện hủy/hoàn tiền/loại trừ và độ trễ. Từ xác nhận đặt chỗ đến doanh thu có các trạng thái và quy tắc kế toán trung gian; cần bảng cầu thay vì buộc hai tổng bằng nhau.
- **Bài 2:** Nếu 80 đơn có một dòng thanh toán và 20 đơn có hai dòng, kết quả `COUNT(*)` sau join là **120**. `COUNT(DISTINCT booking_id)` là **100** trong điều kiện giả định mọi đơn đều có payment và không có bản ghi lạ. Phải còn kiểm tra phép `INNER JOIN` có làm mất đơn chưa thanh toán không, bộ lọc thời gian/trạng thái và tính duy nhất của `booking_id` trong bảng gốc.
- **Bài 3:** 23:55 tại Việt Nam tương ứng **16:55 UTC cùng ngày 09/12**, nên trong trường hợp cụ thể này cả hai cùng ngày. Tuy nhiên lúc **00:05 ngày 10/12 tại Việt Nam** là **17:05 UTC ngày 09/12**, hai dashboard sẽ gán **khác ngày**. Chênh lệch đến từ định nghĩa timezone/kỳ báo cáo nếu chưa thống nhất; cần chốt múi giờ trước khi so.
- **Bài 4:** **Không.** Số lượng bằng nhau che giấu 30 khóa nằm ngoài phần giao nhau (15 thiếu ở mỗi chiều). Báo `|A ∩ B|`, `|A − B|`, `|B − A|`, tỷ lệ khớp trên tập hợp nhất, mẫu ID ngoại lệ và nguyên nhân.

</details>

## Ghi nhớ

- Muốn hai nguồn đối chiếu được, trước hết phải cùng **câu hỏi kinh doanh, grain, bộ lọc, thời điểm, cohort, nguồn có thẩm quyền và phiên bản định nghĩa**.
- Phân biệt **lệch định nghĩa** với **lệch dữ liệu**; hai số bằng nhau chưa chắc đã cùng nghĩa.
- Đối soát **tổng số lẫn tập khóa**, kiểm tra nguyên nhân theo lát cắt và xử lý tận nguồn phát sinh sai lệch.
- Không ép chỉ số giao dịch, sự kiện và kế toán bằng nhau khi chúng đo các giai đoạn khác nhau.
- Chỉ sử dụng KPI để quyết định khi **nguồn, trạng thái chốt, độ tin cậy và giới hạn** của số liệu đã được trình bày rõ.


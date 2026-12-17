# Đối chiếu sự kiện mua hàng với đơn hợp lệ khi thay đổi phiên bản ứng dụng

## Mục tiêu học tập

Nhóm sản phẩm vừa triển khai phiên bản ứng dụng **2.0.0**, thay đổi luồng thanh toán và cách gửi sự kiện `purchase` lên hệ thống phân tích. Dashboard cho thấy số sự kiện mua hàng giảm mạnh, trong khi đội vận hành nói số **đơn thanh toán hợp lệ** vẫn ổn định. Nên tin số nào? Liệu phiên bản mới làm khách ít mua hơn, hay bộ đo lường đang bỏ sót sự kiện?

Không thể trả lời bằng cách so `COUNT(*)` của sự kiện `purchase` trước/sau cập nhật. Một đơn có thể gửi **nhiều event vì retry**; một event có thể xuất hiện **trước khi đơn bị hủy hoặc hoàn tiền**; và một đơn hợp lệ có thể **không có event client** khi người dùng đóng app hoặc mạng mất kết nối.

Bài học hướng dẫn quy trình **reconciliation**: đối chiếu log sự kiện sản phẩm với **nguồn đơn nghiệp vụ** bằng khóa, mốc thời gian, trạng thái và phiên bản đã được định nghĩa rõ.

Sau bài học, bạn có thể:

1. Phân biệt `purchase event`, `order`, `payment attempt`, `valid order` và **conversion theo đơn/người dùng**.
2. Viết **event tracking plan/data contract** gồm tên sự kiện, trigger, `event_id`, `order_id`, `user_id`, phiên bản, timestamp và quy tắc idempotency.
3. Thiết lập **đơn hợp lệ tại một snapshot** với trạng thái, hoàn/hủy và cửa sổ trưởng thành; không mặc định mọi `purchase` đều tương ứng đơn còn hợp lệ.
4. Tách **ba đơn vị đếm**: số dòng event vật lý, số `event_id` duy nhất, số `order_id` duy nhất; nhận diện việc join một-nhiều làm phồng số liệu.
5. Đối soát bằng `order_id` **và kiểm tra `user_id`**, phân loại **missing purchase event**, **orphan event**, **đơn hủy/hoàn**, **duplicate** và **version mismatch**.
6. Tính tỷ lệ bắt sự kiện (*capture/coverage*) theo **phiên bản tại thời điểm checkout**, với mẫu số là **đơn hợp lệ theo ledger**.
7. Tránh dùng **phiên bản hiện tại trong user profile** hay `app_version` từ event đến muộn để gán lại phiên bản của đơn.
8. Viết truy vấn **SQL**, mã **Python/pandas** và **R** để tái tạo kiểm tra, đưa ra gate **PASS/INVESTIGATE/BLOCK** và báo giới hạn suy luận.

Bài thuộc chương **Theo dõi sự kiện sản phẩm** của **DATA_ANALYTICS**. Dịch vụ này chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. **Tất cả dữ liệu, người dùng, đơn và sự kiện bên dưới đều hoàn toàn giả định để học tập**, không phải log thực của doanh nghiệp.

## 1. Cùng một giao dịch nhưng có nhiều cách đếm

### 1.1. Sự kiện `purchase` phản ánh điều gì?

Trong event tracking, `purchase` thường là một thông báo rằng **một bước mua/đặt thuê đã đi đến mốc được instrument**. Nó có thể được phát:

- Tại **client** sau khi người dùng thấy màn hình “Thanh toán thành công”.
- Tại **backend** sau khi cổng thanh toán xác nhận.
- Trong **payment webhook** khi nhận trạng thái mới.
- Trong **event streaming** sau khi order service ghi đơn.

Những mốc này **không đồng nghĩa**. Nếu event được phát từ client, người dùng có thể thanh toán thành công nhưng đóng app trước khi SDK gửi event. Ngược lại, client có thể hiển thị thành công tạm thời rồi backend chuyển đơn sang trạng thái hủy/hoàn.

Vì vậy, đừng mặc định:

\[
\#\text{purchase events}
=\#\text{đơn hàng hợp lệ}.
\]

Đó chỉ có thể là một **invariant** khi kiến trúc bảo đảm mỗi đơn hợp lệ phát **đúng một sự kiện sau khi trạng thái được chốt**, không trễ và không trùng, với cùng quy tắc thời gian. Trong phần lớn pipeline thực tế, cần kiểm tra những điều kiện đó thay vì giả định.

### 1.2. Phân biệt năm khái niệm

| Khái niệm | Grain/khóa điển hình | Ý nghĩa |
|---|---|---|
| **Event row vật lý** | Một dòng trong luồng/warehouse | Một lần hệ thống nhận dữ liệu, có thể là bản retry trùng. |
| **Logical event** | `event_id` | Một lần phát sự kiện theo contract; cần idempotency. |
| **Order** | `order_id` | Một thực thể giao dịch nghiệp vụ, có thể có nhiều event/payment attempts. |
| **Payment attempt** | `payment_attempt_id` | Một lần thử thanh toán; nhiều attempts có thể thuộc một order. |
| **Valid order as-of** | `order_id` + quy tắc trạng thái/snapshot | Đơn đáp ứng định nghĩa kết quả kinh doanh tại mốc báo cáo. |

Tỷ lệ chuyển đổi theo **người dùng** lại dùng mẫu số khác:

\[
\operatorname{UserCVR}
=\frac{\#\text{user có ≥1 valid order}}
{\#\text{user đủ điều kiện}}.
\]

Nếu một người có ba đơn hợp lệ thì:

- **Số đơn**: 3.
- **Số người mua**: 1.
- **Số purchase events**: có thể là 0, 2, 3, 4 hoặc nhiều hơn tùy tracking.

**Không thay `COUNT(DISTINCT user_id)` bằng `COUNT(DISTINCT order_id)` rồi giữ tên KPI “tỷ lệ người mua”.**

### 1.3. Event và trạng thái đơn thuộc hai tầng sự thật khác nhau

Một sự kiện có thể nói:

> “Ở 09:11, SDK đã phát `purchase` cho đơn O103.”

Ledger tại snapshot sau đó có thể nói:

> “Đơn O103 hiện là `CANCELLED`.”

Hai dữ kiện này **không nhất thiết mâu thuẫn**. Người dùng có thể thực sự thấy màn hình xác nhận rồi hủy đơn. Nếu event `purchase` được định nghĩa là **màn hình thành công đã hiển thị**, đó có thể là event hợp lệ. Nhưng nó **không đủ** để tính **đơn còn hợp lệ** ở snapshot.

**Câu hỏi tiên quyết:** `purchase` được định nghĩa là **ý định**, **xác nhận thanh toán tại thời điểm**, hay **đơn còn hợp lệ sau chính sách hoàn/hủy**? Data contract phải nói rõ mốc nghiệp vụ; không thay nghĩa của event tùy dashboard.

## 2. Thiết kế dữ liệu: nguồn, khóa và dòng thời gian

### 2.1. Ba nguồn cần đối chiếu

**Nguồn 1 — Order ledger (ưu tiên cho trạng thái đơn):**

- `order_id`: khóa đơn bất biến trong phạm vi tenant/market.
- `user_id`: định danh người tạo đơn ở thời điểm checkout.
- `order_created_at` / `paid_at` hoặc `checkout_confirmed_at`.
- `order_status` tại **snapshot** hoặc bảng lịch sử trạng thái để tái dựng as-of.
- `refund_at`, `cancelled_at`, số tiền/tiền tệ nếu KPI cần, và thông tin test/sandbox.
- `checkout_app_version` hoặc `client_build_at_checkout` được ghi **tại thời điểm server nhận checkout**, không lấy trạng thái “app mới nhất của user” sau này.

**Nguồn 2 — Product event log:**

- `event_id`: khóa idempotency của **logical event**.
- `event_name`: ví dụ `purchase`.
- `event_at`: thời gian event thực sự xảy ra theo contract.
- `ingested_at`: khi hệ thống nhận event.
- `order_id`, `user_id`, `event_app_version`, `sdk_version`, `platform`.
- `schema_version`, `producer`, `source`, có thể thêm `attempt_id` khi phù hợp.

**Nguồn 3 — Tracking deployment/version metadata:**

- App version/build, SDK version, server release, rollout cohort.
- Cấu hình kill switch, feature flag, event name mapping và schema migration.
- Các mốc phát hành theo platform/region và known incidents.

**Tham chiếu phiên bản:** Trong bài, “phiên bản của đơn” là `checkout_app_version` từ **order service** và “phiên bản khai báo trong event” là `event_app_version`. Hai trường này có thể khác; chúng **không được tráo đổi**.

### 2.2. Event tracking plan tối thiểu

| Thuộc tính | Quy ước minh họa của `purchase` |
|---|---|
| **event_name** | `purchase`; giữ ổn định hoặc quản lý migration. |
| **Trigger** | Client hiển thị xác nhận checkout; **không đồng nghĩa ledger valid as-of**. |
| **event_id** | UUID/idempotency ID cố định qua retry của **cùng logical event**. |
| **order_id** | Bắt buộc nếu đã có order; không lấy tên màn hình làm khóa giao dịch. |
| **user_id** | Định danh pseudonymous được nối nhất quán với order. |
| **event_at** | Thời điểm trigger; giữ timezone và chuẩn UTC. |
| **ingested_at** | Thời điểm nhận; dùng để đánh giá trễ và watermark. |
| **event_app_version** | Phiên bản ứng dụng **thực sự phát event**, không luôn là phiên bản của order. |
| **sdk_version** | Phiên bản thư viện tracking, giúp điều tra lỗi release. |
| **schema_version** | Phiên bản payload, cho phép migration có kiểm soát. |
| **delivery** | Ít nhất một lần (*at-least-once*) có thể trùng; consumer phải idempotent. |
| **Owner** | Kỹ thuật client + backend + analytics chịu trách nhiệm data contract. |

Với event **server-side finalized purchase**, trigger và ý nghĩa có thể khác hoàn toàn. Một hệ thống có thể giữ cả hai event **`checkout_success_screen`** và **`order_paid`** để tránh một tên `purchase` gánh hai ý nghĩa.

### 2.3. Luồng dữ liệu có thể thất lạc/nhân bản ở nhiều điểm

```mermaid
flowchart TD
    A["User checkout"] --> B["App v1.9.0 hoặc v2.0.0"]
    B --> C["Thanh toán / order service"]
    C --> D["Order ledger + trạng thái theo thời gian"]
    B --> E["Client purchase event"]
    E --> F["SDK queue / retry"]
    F --> G["Event ingestion"]
    G --> H["Dedup event_id"]
    H --> I["Order-level reconciliation"]
    D --> I
    I --> J["Valid-order capture theo checkout version"]
    I --> K["Mismatch/duplicate/orphan/late-event alerts"]
```

Ở **client → SDK queue → ingestion** có thể mất, trùng hoặc đến trễ. Ở **ledger → trạng thái snapshot** có thể có hoàn/hủy về sau. Nếu không bảo toàn **khóa và thời gian**, câu “tracking đúng” không kiểm chứng được.

### 2.4. Bốn mốc thời gian không được gộp

| Mốc | Ví dụ | Dùng để làm gì? |
|---|---|---|
| `checkout_at` | Đơn xác nhận ở 09:35 | Xác định cohort đơn và phiên bản tại checkout. |
| `event_at` | Client phát `purchase` ở 09:36 | Kiểm tra event có tương ứng phiên mua. |
| `ingested_at` | Server nhận event ở 09:50 | Đo pipeline latency/late arrivals. |
| `snapshot_at` | Khóa dữ liệu báo cáo vào 17/11 | Đánh giá đơn **còn hợp lệ** theo chính sách. |

**Một đơn ở ngày 10/11 có thể có event đến ngày 11/11.** Nếu cohort theo `event_ingested_at` thay cho `checkout_at`, sự kiện sẽ bị gán nhầm ngày, phiên bản, hoặc làm sai tỷ lệ bắt event.

## 3. Ca thực hành giả định: triển khai app 1.9.0 → 2.0.0

### 3.1. Chính sách và phạm vi

Giả sử có **12 đơn** ở một thị trường và một tenant trong ngày **10/11/2026 theo UTC**; tất cả được tạo giữa **09:00–09:55 UTC**. Đây là một lát cắt đã được chốt để học tập, **không phải tập user ngẫu nhiên hay A/B test**.

Quy tắc nghiệp vụ **cố ý đơn giản**:

- Đơn được tính **hợp lệ tại snapshot 17/11/2026 00:00 UTC** nếu trạng thái là **`PAID` hoặc `COMPLETED`**.
- Đơn có trạng thái **`CANCELLED` hoặc `REFUNDED`** không hợp lệ cho KPI **valid orders as-of snapshot**.
- Chỉ xét sản phẩm/đơn thuộc population này; không có test/sandbox, duplicate `order_id` hoặc sai `user_id` trong ledger toy.
- `checkout_app_version` do server ghi tại thời điểm checkout: **1.9.0** hoặc **2.0.0**.
- Các event `purchase` **nối được với đơn trong ledger** có `event_at` sau checkout khoảng 1–2 phút, trong cửa sổ nhận event quy định; với orphan O999 không thể xác nhận thời điểm checkout. Chưa xét event đến trễ sau ngày.
- **Ledger được giả định là source of truth** trong bài để kiểm tra reconciliation; hệ thống thật cũng phải xác minh ledger, không mặc định mọi bảng tên “orders” luôn chính xác.

Một đơn `PAID` **có thể được hoàn trong tương lai**. Ở đây “valid” là **valid tại snapshot** theo chính sách trên, không phải khẳng định vĩnh viễn không có refund.

### 3.2. Ledger: 12 đơn và trạng thái tại snapshot

| order_id | user_id | checkout UTC 10/11 | checkout_app_version | order_status as-of 17/11 | Valid? |
|---|---|---|---|---|---|
| O101 | U01 | 09:00 | **1.9.0** | PAID | **Có** |
| O102 | U02 | 09:05 | **1.9.0** | COMPLETED | **Có** |
| O103 | U03 | 09:10 | **1.9.0** | CANCELLED | Không |
| O104 | U04 | 09:15 | **1.9.0** | PAID | **Có** |
| O105 | U05 | 09:20 | **1.9.0** | REFUNDED | Không |
| O106 | U06 | 09:25 | **1.9.0** | COMPLETED | **Có** |
| O107 | U07 | 09:30 | **2.0.0** | PAID | **Có** |
| O108 | U08 | 09:35 | **2.0.0** | PAID | **Có** |
| O109 | U09 | 09:40 | **2.0.0** | COMPLETED | **Có** |
| O110 | U10 | 09:45 | **2.0.0** | CANCELLED | Không |
| O111 | U11 | 09:50 | **2.0.0** | PAID | **Có** |
| O112 | U12 | 09:55 | **2.0.0** | COMPLETED | **Có** |

Đối chiếu bằng tay:

\[
\begin{aligned}
N_{\mathrm{orders,all}}&=12,\\
N_{\mathrm{valid,1.9.0}}&=4
\quad (O101,O102,O104,O106),\\
N_{\mathrm{valid,2.0.0}}&=5
\quad (O107,O108,O109,O111,O112),\\
N_{\mathrm{valid,total}}&=\boxed{9}.
\end{aligned}
\]

Trong 12 đơn có **2 CANCELLED** (O103, O110), **1 REFUNDED** (O105), và **9 đơn hợp lệ** tại snapshot. Đừng tính `12` là số đơn hợp lệ chỉ vì tất cả đã có `order_id`.

### 3.3. Client telemetry: 15 dòng nhận được

Bảng dưới là **15 dòng vật lý** trong log `purchase`. `event_id` trùng **cố ý** mô phỏng retry cùng một logical event. Một đơn có thể có **hai `event_id` khác nhau** nếu màn hình thành công được instrument nhiều lần. Mọi `event_at` đều ở **10/11/2026 UTC**.

| Log row | event_id | order_id | user_id | event_app_version | event_at UTC | Chú thích |
|---:|---|---|---|---|---|---|
| 1 | EV01 | O101 | U01 | 1.9.0 | 09:01 | Khớp đơn hợp lệ |
| 2 | EV02 | O102 | U02 | 1.9.0 | 09:06 | Khớp đơn hợp lệ |
| 3 | **EV02** | O102 | U02 | 1.9.0 | 09:06 | **Retry trùng `event_id`** |
| 4 | EV03 | O103 | U03 | 1.9.0 | 09:11 | Đơn CANCELLED tại snapshot |
| 5 | EV04 | O104 | U04 | 1.9.0 | 09:16 | Khớp đơn hợp lệ |
| 6 | EV05 | O105 | U05 | 1.9.0 | 09:21 | Đơn REFUNDED tại snapshot |
| 7 | EV06 | O106 | U06 | 1.9.0 | 09:26 | Khớp đơn hợp lệ |
| 8 | EV07 | O107 | U07 | 2.0.0 | 09:31 | Khớp đơn hợp lệ |
| 9 | EV08 | O108 | U08 | 2.0.0 | 09:36 | Khớp đơn hợp lệ |
| 10 | **EV08** | O108 | U08 | 2.0.0 | 09:36 | **Retry trùng `event_id`** |
| 11 | EV09 | O110 | U10 | 2.0.0 | 09:46 | Đơn CANCELLED tại snapshot |
| 12 | EV10 | O111 | U11 | 2.0.0 | 09:51 | Khớp đơn hợp lệ |
| 13 | EV11 | **O999** | U13 | 2.0.0 | 09:53 | **Không có `order_id` trong ledger toy** |
| 14 | **EV12** | **O111** | U11 | 2.0.0 | 09:52 | Event ID khác nhưng **cùng order** |
| 15 | **EV13** | **O108** | U08 | **1.9.0** | 09:37 | **Version event khác checkout 2.0.0** |

Điểm đặc biệt:

- O109 và O112 là **đơn hợp lệ nhưng không xuất hiện trong event log**.
- O102 và O108 có **hai dòng lặp lại cùng `event_id`**.
- O111 có **hai logical events khác `event_id`** nhưng cùng đơn.
- O108 có event **EV08 (2.0.0)** và **EV13 (1.9.0)**; trong ledger, **checkout_app_version=2.0.0**.
- O103/O105/O110 có event mặc dù **không còn hợp lệ tại snapshot**.
- O999 chỉ có event, không có đơn tương ứng trong ledger **của population toy**.

**Không kết luận EV13 chắc chắn là lỗi SDK.** Nó có thể do thiết bị thứ hai còn phiên bản cũ, client queue được phát lại, metadata không nhất quán hoặc nhầm thời gian. Ta gắn **cờ điều tra version mismatch**, không tự sửa thành 2.0.0 hay 1.9.0.

## 4. Các con số kiểm tra bằng tay: đếm ở đúng grain

### 4.1. Từ dòng log đến logical event và đơn duy nhất

Bắt đầu từ **15 dòng vật lý**:

1. Có **2 bản retry trùng event_id**: log row 3 (EV02) và row 10 (EV08).
2. Sau khử lặp theo `event_id`, còn **13 logical events**.
3. Trong 13 logical events, có:
   - EV12 là event thứ hai của **O111** (cùng order).
   - EV13 là event thứ hai của **O108** (cùng order, khác phiên bản).
4. Sau gom về **`order_id` duy nhất trên toàn bộ telemetry**, còn **11 order IDs**:

\[
\{O101,O102,O103,O104,O105,O106,
O107,O108,O110,O111,O999\}.
\]

| Cách đếm | Kết quả | Có phải số đơn hợp lệ? |
|---|---:|---|
| `COUNT(*)` của raw `purchase` | **15** | **Không** — tính cả retry, nhiều event/đơn và đơn không hợp lệ. |
| `COUNT(DISTINCT event_id)` | **13** | **Không** — một đơn có thể có nhiều logical events. |
| `COUNT(DISTINCT order_id)` trên event | **11** | **Không** — có đơn bị hủy/hoàn và orphan O999. |
| `COUNT(DISTINCT order_id)` của ledger valid as-of | **9** | **Có**, theo định nghĩa ledger và snapshot toy. |
| `COUNT(DISTINCT valid order_id)` có ≥1 event khớp | **7** | **Có**, nhưng chỉ là **đơn hợp lệ được telemetry bắt lại**. |

**Tỷ lệ 15/9=166,7% không có nghĩa telemetry “bắt được 166,7% đơn hợp lệ”**. Tử số đếm *event rows* còn mẫu số đếm *valid orders*: khác đơn vị. Một số đơn thiếu event trong khi số dòng bị nhân bản, nên tổng số có thể đánh lừa theo nhiều hướng.

### 4.2. Đối chiếu event với ledger theo đơn và người

Quy tắc match đúng trong toy:

\[
\operatorname{matched}(o)
=\mathbf 1\{
\exists e:\,
e.order\_id=o.order\_id
\land e.user\_id=o.user\_id
\land e.event\_name=\texttt{purchase}
\},
\]

với event ở cửa sổ hợp lệ của order. **Đếm mỗi `order_id` tối đa một lần**, cho dù có nhiều `event_id`.

Đơn hợp lệ có event khớp:

\[
\{O101,O102,O104,O106,O107,O108,O111\},
\]

tổng **7 đơn**.

Đơn hợp lệ **thiếu event**:

\[
\boxed{\{O109,O112\}},
\]

**2 đơn**, đều thuộc `checkout_app_version=2.0.0`.

Các event liên kết được với ledger nhưng đơn không hợp lệ tại snapshot:

\[
\{O103\ (\text{CANCELLED}),
O105\ (\text{REFUNDED}),
O110\ (\text{CANCELLED})\}.
\]

Event mang `order_id=O999` **không có đơn** trong ledger toy: đó là **orphan candidate**. Ở thực tế phải kiểm tra tenant/source/ingestion delay trước khi coi là event sai.

### 4.3. Phân loại toàn bộ 11 order IDs của telemetry

| Nhóm order_id xuất hiện trong event | Số `order_id` unique | Danh sách |
|---|---:|---|
| **Khớp đơn hợp lệ** | **7** | O101, O102, O104, O106, O107, O108, O111 |
| **Có ledger nhưng không valid as-of** | **3** | O103, O105, O110 |
| **Không tìm thấy order ledger trong cohort toy** | **1** | O999 |
| **Tổng** | **11** | 7 + 3 + 1 |

**Không gọi `3` đơn hủy/hoàn là “ba event sai” nếu contract `purchase` là xác nhận tại thời điểm checkout.** Chúng **không dùng được cho KPI valid orders as-of**, nhưng sự kiện có thể là lịch sử hợp lệ.

### 4.4. Tỷ lệ bắt event trên đơn hợp lệ theo phiên bản checkout

Định nghĩa **valid-order event capture**:

\[
\operatorname{Capture}_{v}
=\frac{
\#\{\text{valid order thuộc checkout version }v
\text{ có ≥1 purchase event khớp}\}
}{
\#\{\text{valid order thuộc checkout version }v\}
}.
\]

Theo dữ liệu toy:

| Checkout version **từ ledger** | Valid orders | Có event khớp | Thiếu event | Capture |
|---|---:|---:|---:|---:|
| **1.9.0** | **4** | **4** | **0** | **100%** |
| **2.0.0** | **5** | **3** | **2** | **60%** |
| **Tổng** | **9** | **7** | **2** | **77,78%** |

\[
\operatorname{Capture}_{1.9.0}=\frac44=1,
\]

\[
\operatorname{Capture}_{2.0.0}=\frac35=0{,}60,
\]

\[
\operatorname{Capture}_{\mathrm{all}}=\frac79
\approx0{,}7778.
\]

Khoảng cách capture theo **2.0.0 − 1.9.0**:

\[
60\%-100\%=\boxed{\mathbf{-40\text{ điểm phần trăm}}}.
\]

**Đây là chỉ số chất lượng đo trong bộ 9 đơn hợp lệ, không phải conversion rate hay tác động của phiên bản mới.** Mẫu cực nhỏ, phiên bản không được phân ngẫu nhiên, các khung giờ khác nhau, nên không suy ra rằng bản 2.0.0 **gây ra** lỗi chỉ từ tỷ lệ 3/5.

### 4.5. Vì sao không nhóm theo `event_app_version`?

Trong event log, O108 có:

- Event EV08 với `event_app_version=2.0.0`.
- Event EV13 với `event_app_version=1.9.0`.
- Nhưng **checkout_app_version trong ledger = 2.0.0**.

Nếu đếm `COUNT(DISTINCT order_id)` theo **event_app_version** mà không ràng buộc phiên bản của đơn, **O108 sẽ xuất hiện ở cả hai nhóm**.

Trên event IDs của **đơn hợp lệ**:

- Event version 1.9.0 liên kết tới **5 đơn**: O101, O102, O104, O106, **O108**.
- Event version 2.0.0 liên kết tới **3 đơn**: O107, O108, O111.
- Tổng số order distinct khi cộng theo nhóm event version là **5+3=8**, nhưng hợp các `order_id` chỉ có **7** đơn.

Vì vậy, **không cộng số unique order trong từng event version rồi coi là total unique orders**, và **không dùng event version làm denominator** cho coverage của đơn khi đang kiểm tra chính event tracking đó.

### 4.6. Sai lệch phiên bản ≠ sai lệch trạng thái

**Version mismatch:** EV13 liên kết đúng O108/U08 nhưng `event_app_version=1.9.0` trong khi ledger ghi checkout 2.0.0. Đây là khác biệt metadata/attribution cần điều tra.

**Status mismatch:** EV03 liên kết đúng O103/U03, nhưng O103 là CANCELLED tại snapshot. Có thể là đơn phát event ở bước thanh toán rồi bị hủy. Vấn đề ở đây là **định nghĩa KPI**, không thể tự suy ra event không được phép phát.

**Missing capture:** O109 và O112 valid nhưng **không có event**. Khả năng bao gồm client SDK không gửi, queue lỗi, user rời app, event đổi tên/schema, ID join sai, event đến muộn hoặc dữ liệu ngoài phạm vi. **Đếm thiếu là sự kiện quan sát được; quy nguyên nhân phải có bằng chứng tiếp theo.**

## 5. Khi nâng cấp ứng dụng, phiên bản gắn vào đâu?

### 5.1. Ba khái niệm phiên bản khác nhau

Giả sử một người:

1. Checkout bằng app **1.9.0** lúc 09:00.
2. Nâng cấp app lên **2.0.0** lúc 10:00.
3. SDK gửi lại một event cũ từ queue vào 10:05.

Nếu dùng **phiên bản mới nhất của user tại 10:05**, đơn 09:00 sẽ bị gán nhầm cho 2.0.0.

Ta cần phân biệt:

| Trường | Định nghĩa | Dùng cho mục đích |
|---|---|---|
| `checkout_app_version` | Phiên bản tại request checkout được server ghi | Cohort **đơn hợp lệ theo phiên bản checkout**. |
| `event_app_version` | Phiên bản gắn với client **phát event** | QA instrumentation, old/new SDK, multi-device. |
| `current_user_app_version` | Phiên bản gần nhất biết ở profile | **Không dùng** để hồi tố đổi phiên bản của đơn lịch sử. |
| `sdk_version` | Phiên bản thư viện analytics | Khoanh vùng lỗi tracking theo SDK. |
| `schema_version` | Version cấu trúc payload | Xác định migration event properties và parser. |
| `release/feature_flag` | Mã rollout/backend configuration | Liên hệ lỗi với thay đổi sản phẩm hoặc thu thập. |

Đối với một câu hỏi khác, ví dụ “bao nhiêu user đang ở app 2.0.0?”, `current_user_app_version` có thể phù hợp, nhưng đó **không phải** đơn vị attribution của order tại checkout.

### 5.2. Trường hợp đa thiết bị và upgrade trong cùng giao dịch

Một user có thể:

- Bắt đầu mua trên điện thoại cũ, hoàn thành ở máy mới.
- Đăng nhập trên hai thiết bị đang chạy các bản app khác nhau.
- Thanh toán qua web trong khi app di động vẫn emit telemetry.
- Được phục vụ giao diện mới qua feature flag dù số phiên bản app giữ nguyên.
- Gửi event cũ sau khi đã nâng cấp app.

**Cần chọn “phiên bản tại bước nào”** trước khi nhóm số liệu. Nếu câu hỏi là **lỗi tracking của SDK phát event**, nhóm theo `event_app_version` và `sdk_version` hữu ích. Nếu câu hỏi là **tỷ lệ bắt sự kiện của các đơn sinh ra tại checkout**, nhóm theo `checkout_app_version` từ server làm mẫu số có thể ổn định hơn.

### 5.3. Schema migration không được làm đổi nghĩa chỉ số im lặng

Ví dụ:

- App 1.9.0 phát `purchase` với `order_id`.
- App 2.0.0 phát `checkout_completed` với `transaction_id`.
- Dashboard vẫn lọc `event_name='purchase'` và `order_id IS NOT NULL`.

Khi đó đơn của 2.0.0 có thể **bị bỏ sót toàn bộ** dù event mới được gửi thành công. Cần một **canonical event mapping** có phiên bản, ví dụ:

| App/schema | Event thô | Thuộc tính ID | Event/field chuẩn hóa |
|---|---|---|---|
| 1.9.0 / schema 1 | `purchase` | `order_id` | `purchase_confirmed` / `canonical_order_id` |
| 2.0.0 / schema 2 | `checkout_completed` | `transaction_id` | `purchase_confirmed` / `canonical_order_id` |

Đây là **ví dụ tình huống riêng**, không thêm sự kiện mới vào bảng toy 15 dòng (bảng toy vẫn dùng `purchase`). **Không remap mọi `checkout_started` thành `purchase`** chỉ để số lượng hai phiên bản khớp.

### 5.4. So version theo thời điểm không chứng minh nguyên nhân

Ngay cả khi capture app 2.0.0 thấp hơn:

- User tự cập nhật app khác user ở 1.9.0.
- Version 2.0.0 có thể tập trung ở một platform/khu vực/khung giờ.
- Rollout backend và SDK có thể diễn ra cùng lúc.
- Dữ liệu 2.0.0 có thể **chưa đủ thời gian ingest**, trong khi 1.9.0 đã trưởng thành.

Để kết luận **release gây lỗi tracking**, cần kết hợp log triển khai, cohort theo thời điểm, thiết bị/SDK, kiểm thử tái tạo bug, canary hoặc thiết kế thực nghiệm/phân tích nguyên nhân phù hợp.

**Bảng đối chiếu là công cụ chẩn đoán chất lượng sự kiện, không tự tạo bằng chứng nhân quả.**

## 6. Quy trình reconciliation theo từng lớp

### 6.1. Không bắt đầu từ KPI tổng, hãy bắt đầu từ khóa

Một kế hoạch đối chiếu có thể chia thành **sáu lớp kiểm tra**:

1. **Scope & time:** chọn cohort đơn bằng `order_at`, phiên bản tại checkout, tenant và snapshot trạng thái.
2. **Identity:** đảm bảo `order_id` duy nhất trong ledger và event chứa ID có thể nối; `user_id` đúng chủ thể.
3. **Transport:** kiểm tra số dòng nhận được, `event_id` trùng, event bị phát hai lần, schema không đọc được.
4. **Business validity:** gắn trạng thái đơn as-of; phân biệt valid orders với cancelled/refunded.
5. **Match/coverage:** mỗi valid order được gắn cờ có hay không ít nhất một `purchase` phù hợp.
6. **Breakdown/diagnosis:** chia theo phiên bản checkout, app/SDK event, platform, giờ, region, event latency và các release.

Trình tự này giúp tránh các kết luận sai như **“v2 giảm mua hàng”** trong khi v2 chỉ **giảm capture của client event**.

### 6.2. Quy tắc khóa và chống nhân bản

Giả sử ledger bảo đảm mỗi `order_id` xuất hiện một lần trong snapshot. Một đơn có thể có nhiều event:

```text
Order O108 (checkout version 2.0.0)
  ├── EV08, app_version=2.0.0
  ├── EV08, app_version=2.0.0   <- retry cùng event_id
  └── EV13, app_version=1.9.0   <- logical event khác

Nếu JOIN trực tiếp ledger vào cả 3 event rows:
  O108 xuất hiện 3 dòng trong kết quả JOIN.

Nếu dùng EXISTS(has_event):
  O108 chỉ được tính 1 valid order captured.
```

**Không dùng `COUNT(*)` sau `LEFT JOIN` để đếm orders** khi quan hệ với events là một-nhiều; phải kiểm soát grain. Với mục tiêu capture, cách vững chắc là:

- Xác thực ledger `order_id` duy nhất.
- Chuẩn hóa/dedup events theo `event_id`.
- Tạo cờ **`has_event`** tại **một dòng mỗi order** bằng `EXISTS` hoặc gom events trước khi nối.
- Đếm `SUM(has_event)` trên **valid orders**, không đếm event rows.

### 6.3. Vấn đề khóa trùng, thiếu hoặc sai chủ sở hữu

Không nên coi `order_id` đủ để xác nhận match khi hệ thống có **nhiều tenant**, migration giữa miền ID hoặc ID bị tái sử dụng. Có thể cần khóa tổng hợp:

\[
(\text{tenant\_id},\text{order\_id})
\]

và xác nhận:

\[
\text{event.user\_id}
=\text{ledger.user\_id}.
\]

Một event mang `order_id` đúng nhưng `user_id` khác có thể do:

- Anonymous → logged-in identity stitching.
- Đặt thuê hộ người khác theo quyền nghiệp vụ.
- Session/cookie bị thay đổi hoặc ID mapping sai.
- Lỗi producer làm leak order ID hoặc ghi sai user.

**Không tự gắn event cho order chỉ dựa vào order_id khi quy tắc identity chưa được xác định rõ.** Các trường hợp mismatch cần điều tra riêng; tuyệt đối không ghi PII nhạy cảm vào log học tập hay dashboard.

### 6.4. Hạn chế lệch thời gian khi ghép event với order

Một cửa sổ thực hành minh họa:

\[
event\_at\in[order\_at-5\text{ phút},
\ order\_at+24\text{ giờ}).
\]

Cửa sổ này chỉ để chặn **event không liên quan tới cùng lần checkout** trong ví dụ. Nếu event được định nghĩa là client success screen thì thường gần `order_at`; nếu là webhook hoàn tiền thì có thể cách nhau nhiều ngày.

**Không biến khoảng `[-5\text{ phút},+24\text{ giờ})` thành chuẩn cố định.** Cần chốt theo semantics, độ chính xác đồng hồ, hàng đợi offline, các retry hợp lệ và dữ liệu latency thực. Khoảng quá hẹp sẽ tạo **false missing**, khoảng quá rộng có thể gắn event cho giao dịch không phù hợp.

### 6.5. Chốt snapshot trước khi gọi đơn “hợp lệ”

Trong bài:

\[
snapshot\_at=\texttt{2026-11-17T00:00:00Z}.
\]

Với trạng thái as-of:

\[
valid(o)=\mathbf 1\{
status_o(snapshot)\in\{\texttt{PAID},\texttt{COMPLETED}\}
\}.
\]

Có thể có ba metric khác nhau, mỗi metric cần ghi rõ:

| Metric | Định nghĩa | Có bao gồm hoàn/hủy? |
|---|---|---|
| **Checkout success at time** | Đơn xác nhận thanh toán tại `t_0` | Có thể bao gồm đơn bị hoàn **sau đó**. |
| **Valid order as-of snapshot** | Đơn còn ở trạng thái hợp lệ tại snapshot | **Không**, theo policy toy. |
| **Net revenue after refunds** | Doanh thu đã điều chỉnh hủy/hoàn và tiền tệ | Phụ thuộc chính sách tài chính; không suy chỉ từ số đơn. |

Nếu tracking event `purchase` là checkout success nhưng KPI ledger là **valid order sau 7 ngày**, sự khác nhau về số lượng **có thể hợp pháp theo định nghĩa**. Cần tách thiếu event khỏi các tình huống **thay đổi trạng thái nghiệp vụ**.

### 6.6. Maturity và event ingestion delay

Một đơn được tạo sát thời điểm snapshot có thể chưa đủ thời gian:

- Event client có thể đang trong queue offline.
- Webhook/payment settlement có thể chưa đến.
- Refund window hoặc trạng thái hợp lệ có thể chưa chốt.

Với quy tắc đợi `W` giờ thu event và `D` ngày chốt trạng thái:

\[
matured_o
=\mathbf 1\{
snapshot\_at\ge
\max(order\_at+W,\,order\_at+D)
\}.
\]

Đây chỉ là công thức khái niệm khi policy yêu cầu cả hai cửa sổ đã kết thúc. Trong hệ thống thật, cần phân biệt **event watermark**, **settlement**, **refund deadline** và late backfill; mọi đơn bị thiếu event phải có **thời gian quan sát đủ** trước khi bị gắn là “miss”.

Trong toy, khoảng từ 10/11 đến snapshot 17/11 đủ cho cửa sổ nhận event 24 giờ đã đặt. Không giả định rằng **mọi quy trình hoàn tiền thực tế đều kết thúc trong đúng 7 ngày**.

## 7. Bảng trạng thái đối chiếu ở grain đơn

### 7.1. Mỗi đơn đúng một dòng

Tạo bảng audit theo `order_id` của ledger, **không theo event rows**:

| Order | Version tại checkout | Valid as-of? | Event khớp? | Kết luận audit |
|---|---|---|---|---|
| O101 | 1.9.0 | Có | Có | Valid + captured |
| O102 | 1.9.0 | Có | Có | Valid + captured; retry EV02 |
| O103 | 1.9.0 | Không | Có | CANCELLED as-of, event lịch sử |
| O104 | 1.9.0 | Có | Có | Valid + captured |
| O105 | 1.9.0 | Không | Có | REFUNDED as-of, event lịch sử |
| O106 | 1.9.0 | Có | Có | Valid + captured |
| O107 | 2.0.0 | Có | Có | Valid + captured |
| O108 | 2.0.0 | Có | Có | Captured, nhưng có event sai phiên bản/đa client |
| O109 | 2.0.0 | Có | **Không** | **Valid order missing purchase event** |
| O110 | 2.0.0 | Không | Có | CANCELLED as-of, event lịch sử |
| O111 | 2.0.0 | Có | Có | Captured, hai logical events |
| O112 | 2.0.0 | Có | **Không** | **Valid order missing purchase event** |

Riêng `O999` là **event order_id không có ledger** trong phạm vi toy, vì vậy **không xuất hiện** trong 12 dòng audit của ledger. Nó cần **bảng kiểm tra orphan** riêng, tránh tự thêm “đơn thứ 13” vào mẫu số valid orders.

### 7.2. Một ma trận nhóm giúp khoanh lỗi

| Phân loại theo order_id (ledger) | Có purchase event | Không có event | Tổng |
|---|---:|---:|---:|
| **Valid as-of** | **7** | **2** | **9** |
| **Không valid as-of** | **3** | **0** | **3** |
| **Tổng ledger** | **10** | **2** | **12** |

Ngoài ledger còn **1 orphan event order_id: O999**.

**Không gọi ma trận này confusion matrix chuẩn của mô hình dự báo** nếu các trạng thái và hành động “có event” không mang nghĩa dự báo valid-order. Nó chỉ là **bảng reconciliation** giữa hai nguồn dữ liệu ở hai mốc/ngữ nghĩa khác nhau.

### 7.3. Tỷ lệ chênh và cách báo đầy đủ

Một báo cáo chất lượng không chỉ ghi `7/9`:

- Tổng đơn ledger: **12**.
- Đơn hợp lệ as-of: **9**, trong đó **4 phiên bản 1.9.0**, **5 phiên bản 2.0.0**.
- Có event khớp trên valid orders: **7/9**, theo version **4/4** và **3/5**.
- Thiếu event trên valid orders: **O109, O112**, đều thuộc checkout 2.0.0.
- Event order IDs chỉ tương ứng đơn không valid: **3**.
- Orphan event order ID: **1 (O999)**.
- Retry raw duplicated event IDs: **2 dòng dư**.
- Nhiều logical event IDs trên cùng order: **O108, O111**.
- Event version mismatch với checkout version: **EV13 của O108**.

**Tất cả số này sử dụng những mẫu số khác nhau**; không cộng 2 dòng retry + 2 đơn missing + 3 non-valid + 1 orphan thành “8 lỗi” rồi coi là 8 đơn riêng biệt. Có hiện tượng **chồng lấn** ở cùng một `order_id`.

## 8. SQL PostgreSQL: đối chiếu mà không làm phồng đơn

Đây là **SQL minh họa theo PostgreSQL**, dùng tên bảng giả định:

- `order_ledger` có một dòng **snapshot 17/11/2026 00:00 UTC** cho mỗi đơn trong tenant và cohort; trường `order_status` đã được xác định as-of snapshot.
- `app_purchase_events` có raw `purchase` events với `event_id`, `event_at`, `ingested_at`, `order_id`, `user_id` và `event_app_version`.
- `:snapshot_at` hoặc các tên `:param` trong ví dụ là **tham số của công cụ chạy query**, không phải literal chuẩn của mọi SQL engine.

**Không lấy code mẫu chạy trực tiếp trên production nếu chưa kiểm tra schema, time zone, snapshot history, tenant và policy trạng thái.** Bài không thực thi SQL trên cơ sở dữ liệu nào.

### 8.1. Audit khóa ledger trước

```sql
-- Phải kiểm tra trong đúng tenant/cohort/snapshot.
SELECT
    order_id,
    COUNT(*) AS ledger_rows,
    COUNT(DISTINCT user_id) AS users_per_order
FROM order_ledger
WHERE tenant_id = :tenant_id
  AND snapshot_at = TIMESTAMPTZ '2026-11-17 00:00:00+00'
  AND order_at >= TIMESTAMPTZ '2026-11-10 00:00:00+00'
  AND order_at < TIMESTAMPTZ '2026-11-11 00:00:00+00'
GROUP BY order_id
HAVING COUNT(*) <> 1 OR COUNT(DISTINCT user_id) <> 1;
```

Nếu trả kết quả, **chưa có một dòng/order** như thiết kế. Nếu `user_id` null, `COUNT(DISTINCT user_id)=0` sẽ được gắn cờ. Không được tự chọn bản ghi đầu tiên rồi bỏ qua xung đột về trạng thái hoặc chủ đơn.

### 8.2. Kiểm tra event_id retry và payload conflict

```sql
SELECT
    event_id,
    COUNT(*) AS n_rows,
    COUNT(DISTINCT (
        order_id, user_id, event_name, event_app_version
    )) AS n_distinct_payload_keys
FROM app_purchase_events
WHERE tenant_id = :tenant_id
  AND event_name = 'purchase'
  AND event_at >= TIMESTAMPTZ '2026-11-10 00:00:00+00'
  AND event_at < TIMESTAMPTZ '2026-11-11 00:00:00+00'
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Trong toy, **EV02 và EV08** có mỗi ID hai dòng giống nhau → **2 dòng retry dư**. Nếu cùng một `event_id` có **payload khác nhau**, đó là **idempotency/key conflict**, cần điều tra chứ không nên lặng lẽ dùng `ROW_NUMBER()=1` làm mất dữ liệu xung đột.

### 8.3. Bảng một dòng trên đơn hợp lệ với `EXISTS`

```sql
WITH ledger_cohort AS (
    SELECT
        order_id,
        user_id,
        tenant_id,
        order_at,
        checkout_app_version,
        order_status
    FROM order_ledger
    WHERE tenant_id = :tenant_id
      AND snapshot_at =
          TIMESTAMPTZ '2026-11-17 00:00:00+00'
      AND order_at >=
          TIMESTAMPTZ '2026-11-10 00:00:00+00'
      AND order_at <
          TIMESTAMPTZ '2026-11-11 00:00:00+00'
),
event_ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, event_id
            ORDER BY ingested_at, event_at
        ) AS event_rank
    FROM app_purchase_events e
    WHERE e.tenant_id = :tenant_id
      AND e.event_name = 'purchase'
      -- Rộng hơn order cohort nếu event đến sát ngày sau.
      AND e.event_at >=
          TIMESTAMPTZ '2026-11-09 23:55:00+00'
      AND e.event_at <
          TIMESTAMPTZ '2026-11-12 00:00:00+00'
      AND e.ingested_at <=
          TIMESTAMPTZ '2026-11-17 00:00:00+00'
),
event_dedup AS (
    SELECT *
    FROM event_ranked
    WHERE event_rank = 1
),
valid_orders AS (
    SELECT *
    FROM ledger_cohort
    WHERE order_status IN ('PAID', 'COMPLETED')
),
valid_order_capture AS (
    SELECT
        v.order_id,
        v.checkout_app_version,
        EXISTS (
            SELECT 1
            FROM event_dedup e
            WHERE e.tenant_id = v.tenant_id
              AND e.order_id = v.order_id
              AND e.user_id = v.user_id
              AND e.event_at >=
                  v.order_at - INTERVAL '5 minutes'
              AND e.event_at <
                  v.order_at + INTERVAL '24 hours'
        ) AS has_purchase_event
    FROM valid_orders v
)
SELECT
    checkout_app_version,
    COUNT(*) AS valid_orders,
    COUNT(*) FILTER (
        WHERE has_purchase_event
    ) AS captured_valid_orders,
    COUNT(*) FILTER (
        WHERE NOT has_purchase_event
    ) AS missing_valid_order_events,
    AVG(has_purchase_event::int)::numeric(10,4)
        AS capture_rate
FROM valid_order_capture
GROUP BY checkout_app_version
ORDER BY checkout_app_version;
```

**Kết quả mong đợi chỉ khi nạp đúng bộ toy và data contract tương ứng:**

| checkout_app_version | valid_orders | captured_valid_orders | missing_valid_order_events | capture_rate |
|---|---:|---:|---:|---:|
| 1.9.0 | **4** | **4** | **0** | **1,0000** |
| 2.0.0 | **5** | **3** | **2** | **0,6000** |

Nhờ `EXISTS`, O108 dù có **3 raw rows liên quan** vẫn chỉ góp **1 đơn captured**. Truy vấn dùng **`checkout_app_version` trong ledger** để nhóm, nên EV13 không làm O108 nhảy sang 1.9.0.

**Giới hạn cần công bố:**

- `ROW_NUMBER()` ở đây chỉ thích hợp sau khi đã xác nhận duplicate `event_id` thực sự là retry trùng payload.
- Nếu `order_id`/`event_id` không duy nhất toàn tenant, phải thêm khóa namespace thích hợp.
- Ở hệ thống thật, event có thể đến **sau snapshot** hoặc ngoài cửa sổ; cần chính sách late arrivals và xử lý backfill.
- Nếu ledger có nhiều trạng thái theo thời gian, phải **tái dựng as-of** thay vì lấy một dòng hiện tại rồi giả định là lịch sử.
- Giai đoạn version rollout có thể nằm giữa ngày; so theo **cùng eligibility/giờ/platform** khi muốn đánh giá thay đổi chất lượng đo.

### 8.4. Danh sách valid orders thiếu event

Dùng đúng ba CTE `ledger_cohort`, `event_ranked`, `event_dedup` ở trên và thêm:

```sql
-- CTE ledger_cohort và event_dedup như mục 8.3.
SELECT
    l.order_id,
    l.user_id,
    l.checkout_app_version,
    l.order_status
FROM ledger_cohort l
WHERE l.order_status IN ('PAID', 'COMPLETED')
  AND NOT EXISTS (
      SELECT 1
      FROM event_dedup e
      WHERE e.tenant_id = l.tenant_id
        AND e.order_id = l.order_id
        AND e.user_id = l.user_id
        AND e.event_at >=
            l.order_at - INTERVAL '5 minutes'
        AND e.event_at <
            l.order_at + INTERVAL '24 hours'
  )
ORDER BY l.order_id;
```

**Kết quả toy:** `O109` và `O112`. Đây là danh sách để điều tra trên **những đơn được ledger xác nhận hợp lệ**, không phải danh sách “khách chưa mua”.

### 8.5. Kiểm tra orphan và version mismatch

Để xem sự kiện có order ID **không tìm thấy trong cohort ledger**:

```sql
-- Sử dụng ledger_cohort, event_dedup từ mục 8.3.
SELECT DISTINCT
    e.order_id
FROM event_dedup e
LEFT JOIN ledger_cohort l
  ON l.tenant_id = e.tenant_id
 AND l.order_id = e.order_id
WHERE l.order_id IS NULL
ORDER BY e.order_id;
```

**Kết quả toy:** `O999`. Tuy nhiên, **“không thấy trong cohort ngày này” không đủ để khẳng định order không tồn tại toàn hệ thống**. Cần thử đối soát ở đúng tenant/time window/snapshot/đơn ngoại lệ và xem event_at có đến muộn hay được phát cho đơn ngoài cohort không.

Để xem app version trên event khác checkout version:

```sql
-- Sử dụng ledger_cohort, event_dedup từ mục 8.3.
SELECT
    e.event_id,
    e.order_id,
    e.user_id,
    e.event_app_version,
    l.checkout_app_version
FROM event_dedup e
JOIN ledger_cohort l
  ON l.tenant_id = e.tenant_id
 AND l.order_id = e.order_id
 AND l.user_id = e.user_id
WHERE e.event_app_version
      IS DISTINCT FROM l.checkout_app_version
ORDER BY e.order_id, e.event_id;
```

**Kết quả toy:** `EV13, O108, U08, event 1.9.0, checkout 2.0.0`. Nếu các sự kiện có **multi-device** hợp pháp, mismatch có thể là expected behavior; data contract cần định nghĩa nào là **phát hiện bất thường** và nào là sự khác nhau về semantics.

### 8.6. Không dùng query orphan để kiểm tra sai user một cách âm thầm

Khi `order_id` tồn tại nhưng `user_id` không khớp:

- Query `LEFT JOIN` trên chỉ `order_id` sẽ không coi là orphan.
- Query `EXISTS` có cả `user_id` sẽ coi là **không match cho order**.

Đó là **hai tín hiệu khác nhau**. Nên có bảng audit:

```sql
-- CTE ledger_cohort và event_dedup như mục 8.3.
SELECT
    e.event_id,
    e.order_id,
    e.user_id AS event_user_id,
    l.user_id AS ledger_user_id
FROM event_dedup e
JOIN ledger_cohort l
  ON l.tenant_id = e.tenant_id
 AND l.order_id = e.order_id
WHERE e.user_id IS DISTINCT FROM l.user_id;
```

Trong toy, **không có user mismatch**. Nếu dữ liệu thật có, không nên sửa user ID trong log bằng phép join tùy ý; cần xét quy tắc đăng nhập/anonymous identity, cấp quyền và sự kiện đặt hộ.

## 9. Python/pandas: dựng đúng ledger và 15 dòng event

Các đoạn mã sau dùng **Python 3, pandas và numpy**. Chúng tự chứa, không cần đọc dữ liệu công ty, không gọi API và không giả định nguồn dữ liệu thật. Chạy các đoạn **theo thứ tự** để giữ biến đã được tạo.

### 9.1. Tạo ledger theo dữ liệu ở mục 3

```python
import numpy as np
import pandas as pd

snapshot_at = pd.Timestamp("2026-11-17T00:00:00Z")

orders = pd.DataFrame({
    "order_id": [f"O{i}" for i in range(101, 113)],
    "user_id": [f"U{i:02d}" for i in range(1, 13)],
    "checkout_app_version": (
        ["1.9.0"] * 6 + ["2.0.0"] * 6
    ),
    "order_status": [
        "PAID", "COMPLETED", "CANCELLED",
        "PAID", "REFUNDED", "COMPLETED",
        "PAID", "PAID", "COMPLETED",
        "CANCELLED", "PAID", "COMPLETED",
    ],
})

orders["checkout_at"] = pd.to_datetime(
    [
        f"2026-11-10T09:{5*i:02d}:00Z"
        for i in range(12)
    ],
    utc=True,
)

valid_states = {"PAID", "COMPLETED"}
orders["valid_asof"] = orders[
    "order_status"
].isin(valid_states)

assert len(orders) == 12
assert orders["order_id"].is_unique
assert orders["user_id"].is_unique
assert orders["checkout_at"].notna().all()
assert orders["checkout_at"].dt.tz is not None
assert set(orders["order_status"]) == {
    "PAID", "COMPLETED", "CANCELLED", "REFUNDED"
}
assert orders["valid_asof"].sum() == 9

valid_counts = (
    orders.loc[orders["valid_asof"]]
    .groupby("checkout_app_version").size()
)
assert valid_counts.to_dict() == {
    "1.9.0": 4,
    "2.0.0": 5,
}
print(orders)
```

**Không lấy `order_status` hiện tại để tái dựng một snapshot cũ trong dữ liệu thật**, trừ khi bạn có event-sourced history hoặc snapshot warehouse được lưu chính xác tại thời điểm đó. Trong toy, `order_status` đã được ấn định **as-of 17/11**.

### 9.2. Tạo 15 raw event rows (có retry và version mismatch)

```python
event_rows = [
    # event_id, order_id, user_id, app_version, event_clock
    ("EV01", "O101", "U01", "1.9.0", "09:01"),
    ("EV02", "O102", "U02", "1.9.0", "09:06"),
    ("EV02", "O102", "U02", "1.9.0", "09:06"),  # retry
    ("EV03", "O103", "U03", "1.9.0", "09:11"),
    ("EV04", "O104", "U04", "1.9.0", "09:16"),
    ("EV05", "O105", "U05", "1.9.0", "09:21"),
    ("EV06", "O106", "U06", "1.9.0", "09:26"),
    ("EV07", "O107", "U07", "2.0.0", "09:31"),
    ("EV08", "O108", "U08", "2.0.0", "09:36"),
    ("EV08", "O108", "U08", "2.0.0", "09:36"),  # retry
    ("EV09", "O110", "U10", "2.0.0", "09:46"),
    ("EV10", "O111", "U11", "2.0.0", "09:51"),
    ("EV11", "O999", "U13", "2.0.0", "09:53"),  # orphan
    ("EV12", "O111", "U11", "2.0.0", "09:52"),  # 2nd event/order
    ("EV13", "O108", "U08", "1.9.0", "09:37"),  # version mismatch
]

events = pd.DataFrame(
    event_rows,
    columns=[
        "event_id", "order_id", "user_id",
        "event_app_version", "event_clock",
    ],
)
events["event_name"] = "purchase"
events["event_at"] = pd.to_datetime(
    "2026-11-10T"
    + events["event_clock"]
    + ":00Z",
    utc=True,
)

# Giữ nguyên raw rows để báo retry.
assert len(events) == 15
assert events["event_id"].nunique() == 13
assert events["order_id"].nunique() == 11
assert events["event_name"].eq("purchase").all()
assert events["event_at"].notna().all()
assert events["event_app_version"].value_counts().to_dict() == {
    "1.9.0": 8,
    "2.0.0": 7,
}

print(events[[
    "event_id", "order_id", "user_id",
    "event_app_version", "event_at",
]])
```

**Phiên bản event trong code không được dùng để ghi đè `checkout_app_version`.** EV13 gắn cùng O108 nhưng báo 1.9.0 trong khi ledger của O108 ghi 2.0.0.

### 9.3. Xác minh retry payload trước khi dedup

```python
duplicated_ids = events.loc[
    events.duplicated("event_id", keep=False)
]

dup_counts = duplicated_ids[
    "event_id"
].value_counts().to_dict()

assert dup_counts == {"EV02": 2, "EV08": 2}
assert events.duplicated("event_id").sum() == 2

# Một event_id trùng phải có các khóa/metadata ổn định.
payload_cols = [
    "order_id", "user_id",
    "event_app_version", "event_name", "event_at",
]
payload_conflict = (
    duplicated_ids.groupby("event_id")[payload_cols]
    .nunique(dropna=False).gt(1).any(axis=1)
)
assert not payload_conflict.any()

# Chỉ thực hiện sau khi xác định payload trùng nhất quán.
events_dedup = events.drop_duplicates(
    subset=["event_id"], keep="first"
).copy()

assert len(events_dedup) == 13
assert events_dedup["event_id"].is_unique
assert events_dedup["order_id"].nunique() == 11

logical_events_by_order = (
    events_dedup.groupby("order_id")["event_id"]
    .nunique()
)
assert set(
    logical_events_by_order[
        logical_events_by_order > 1
    ].index
) == {"O108", "O111"}

print({
    "raw_event_rows": len(events),
    "duplicate_transport_rows": int(
        events.duplicated("event_id").sum()
    ),
    "logical_events": len(events_dedup),
    "unique_order_ids_in_events":
        events_dedup["order_id"].nunique(),
    "orders_with_multiple_logical_events":
        logical_events_by_order[
            logical_events_by_order > 1
        ].to_dict(),
})
```

**Hai phép khử trùng khác nhau:**

- `drop_duplicates("event_id")` loại **retry cùng logical event**.
- `drop_duplicates("order_id")` nếu dùng cho phép đếm đơn chỉ giữ **một order**, nhưng **sẽ xóa thông tin điều tra** về EV13 và EV12. Vì vậy, nên **lưu bảng event-level để audit** và tạo **bảng order-level riêng** để tính capture, không xóa mất bằng chứng ở nguồn.

### 9.4. Ghép theo order/user và ràng buộc thời gian

```python
# Match khóa order_id + user_id để kiểm tra identity.
joined_events = events_dedup.merge(
    orders[[
        "order_id", "user_id", "checkout_at",
        "checkout_app_version", "order_status",
        "valid_asof",
    ]],
    on=["order_id", "user_id"],
    how="left",
    validate="many_to_one",
    indicator=True,
)

# Trong toy, O999 không có trong ledger.
orphan_rows = joined_events.loc[
    joined_events["_merge"].eq("left_only")
]
assert set(orphan_rows["order_id"]) == {"O999"}
assert set(orphan_rows["event_id"]) == {"EV11"}

matched_event_rows = joined_events.loc[
    joined_events["_merge"].eq("both")
].copy()

event_lag_minutes = (
    matched_event_rows["event_at"]
    - matched_event_rows["checkout_at"]
).dt.total_seconds() / 60.0

within_window = event_lag_minutes.ge(-5) & (
    event_lag_minutes < 24*60
)
assert within_window.all()

accepted_keys = set(zip(
    matched_event_rows.loc[
        within_window, "order_id"
    ],
    matched_event_rows.loc[
        within_window, "user_id"
    ],
))

# Chỉ một cờ trên mỗi order, không nhân dòng khi có 2 events.
orders["has_purchase_event"] = [
    (order_id, user_id) in accepted_keys
    for order_id, user_id in zip(
        orders["order_id"], orders["user_id"]
    )
]

assert orders["has_purchase_event"].sum() == 10
assert set(
    orders.loc[
        ~orders["has_purchase_event"], "order_id"
    ]
) == {"O109", "O112"}

print(orders[[
    "order_id", "checkout_app_version",
    "order_status", "valid_asof", "has_purchase_event",
]])
```

Tổng **10/12 ledger orders** có event khớp, nhưng trong 10 đó có **3 đơn không hợp lệ tại snapshot**. **Mẫu số của valid-order capture phải là 9, không phải 12.**

### 9.5. Tính capture đúng theo phiên bản checkout

```python
valid_orders = orders.loc[
    orders["valid_asof"]
].copy()

capture = (
    valid_orders.groupby("checkout_app_version")
    .agg(
        valid_orders=("order_id", "count"),
        captured_valid_orders=("has_purchase_event", "sum"),
    )
    .sort_index()
)

capture["missing_valid_order_events"] = (
    capture["valid_orders"]
    - capture["captured_valid_orders"]
)
capture["capture_rate"] = (
    capture["captured_valid_orders"]
    / capture["valid_orders"]
)

assert capture.loc["1.9.0", "valid_orders"] == 4
assert capture.loc["1.9.0", "captured_valid_orders"] == 4
assert np.isclose(
    capture.loc["1.9.0", "capture_rate"], 1.0
)

assert capture.loc["2.0.0", "valid_orders"] == 5
assert capture.loc["2.0.0", "captured_valid_orders"] == 3
assert capture.loc["2.0.0", "missing_valid_order_events"] == 2
assert np.isclose(
    capture.loc["2.0.0", "capture_rate"], 0.60
)

assert valid_orders["has_purchase_event"].sum() == 7
assert np.isclose(
    valid_orders["has_purchase_event"].mean(), 7/9
)

missing_valid = valid_orders.loc[
    ~valid_orders["has_purchase_event"]
]
assert set(missing_valid["order_id"]) == {
    "O109", "O112"
}

print(capture)
print({
    "total_valid_orders": len(valid_orders),
    "total_captured_valid_orders": int(
        valid_orders["has_purchase_event"].sum()
    ),
    "overall_capture_rate":
        valid_orders["has_purchase_event"].mean(),
    "missing_valid_order_ids":
        missing_valid["order_id"].tolist(),
})
```

Đọc kết quả:

- **1.9.0: 4/4 = 100%**.
- **2.0.0: 3/5 = 60%**.
- **Tổng 7/9 ≈ 77,78%**.
- Chênh lệch **−40 điểm phần trăm** theo version.

**Đây là thống kê mô tả trên 9 đơn toy.** Không chạy một z-test về “tác động của phiên bản” rồi coi kết quả có ý nghĩa nhân quả: rollout không ngẫu nhiên và mẫu rất nhỏ.

### 9.6. Phân loại event theo trạng thái đơn

```python
# Chỉ tính mỗi order_id một lần trên danh sách event.
event_orders = (
    events_dedup[["order_id", "user_id"]]
    .drop_duplicates()
)

event_order_status = event_orders.merge(
    orders[[
        "order_id", "user_id",
        "order_status", "valid_asof"
    ]],
    on=["order_id", "user_id"],
    how="left",
    validate="one_to_one",
    indicator=True,
)

captured_valid_order_ids = set(
    event_order_status.loc[
        event_order_status["_merge"].eq("both")
        & event_order_status["valid_asof"].eq(True),
        "order_id",
    ]
)
invalid_asof_order_ids = set(
    event_order_status.loc[
        event_order_status["_merge"].eq("both")
        & event_order_status["valid_asof"].eq(False),
        "order_id",
    ]
)
orphan_order_ids = set(
    event_order_status.loc[
        event_order_status["_merge"].eq("left_only"),
        "order_id",
    ]
)

assert len(captured_valid_order_ids) == 7
assert invalid_asof_order_ids == {
    "O103", "O105", "O110"
}
assert orphan_order_ids == {"O999"}
assert (
    len(captured_valid_order_ids)
    + len(invalid_asof_order_ids)
    + len(orphan_order_ids)
) == 11

print({
    "captured_valid_orders":
        sorted(captured_valid_order_ids),
    "event_on_nonvalid_asof_orders":
        sorted(invalid_asof_order_ids),
    "orphan_event_orders":
        sorted(orphan_order_ids),
})
```

**Cần phân biệt về mặt ngữ nghĩa:** Có event cho O103/O105/O110 không có nghĩa tracking làm sai. Ta chỉ đang thấy **event purchase tại thời điểm phát** khác **trạng thái đơn về sau**. Báo cáo có thể cần hai KPI tách biệt: **checkout successes at event time** và **valid orders as-of**.

### 9.7. Phát hiện xung đột phiên bản

```python
version_mismatches = matched_event_rows.loc[
    matched_event_rows["event_app_version"]
    != matched_event_rows["checkout_app_version"],
    [
        "event_id", "order_id", "user_id",
        "event_app_version", "checkout_app_version",
    ],
]

assert len(version_mismatches) == 1
assert version_mismatches.iloc[0]["event_id"] == "EV13"
assert version_mismatches.iloc[0]["order_id"] == "O108"
assert (
    version_mismatches.iloc[0]["event_app_version"]
    == "1.9.0"
)
assert (
    version_mismatches.iloc[0]["checkout_app_version"]
    == "2.0.0"
)

# Nếu nhóm valid order IDs theo event_app_version sẽ đếm
# O108 ở cả 1.9.0 và 2.0.0.
matched_valid_event_rows = matched_event_rows.loc[
    matched_event_rows["valid_asof"].eq(True)
].copy()
by_event_version = (
    matched_valid_event_rows.groupby(
        "event_app_version"
    )["order_id"].nunique()
)

assert by_event_version.to_dict() == {
    "1.9.0": 5,
    "2.0.0": 3,
}
assert by_event_version.sum() == 8
assert (
    matched_valid_event_rows["order_id"].nunique()
    == 7
)

print(version_mismatches)
print("Distinct valid IDs by event version:", by_event_version)
```

**Sai lầm thường gặp:** Vì `5+3=8`, một dashboard có thể hiển thị **8 lượt mua “unique per version”**, nhưng hợp hai nhóm chỉ có **7 order IDs unique**. Gán một đơn cho hai event versions không phù hợp nếu báo **mỗi đơn đúng một checkout version**.

### 9.8. Một bảng QA tóm tắt có thể lập trình được

```python
qa = {
    "ledger_orders": int(len(orders)),
    "ledger_valid_orders": int(orders["valid_asof"].sum()),
    "raw_event_rows": int(len(events)),
    "unique_event_ids": int(events_dedup["event_id"].nunique()),
    "event_order_ids": int(events_dedup["order_id"].nunique()),
    "duplicate_transport_rows": int(
        events.duplicated("event_id").sum()
    ),
    "valid_orders_captured": int(
        valid_orders["has_purchase_event"].sum()
    ),
    "valid_orders_missing_event": int(len(missing_valid)),
    "nonvalid_order_ids_with_event":
        len(invalid_asof_order_ids),
    "orphan_event_order_ids": len(orphan_order_ids),
    "version_mismatch_logical_events":
        len(version_mismatches),
}

expected = {
    "ledger_orders": 12,
    "ledger_valid_orders": 9,
    "raw_event_rows": 15,
    "unique_event_ids": 13,
    "event_order_ids": 11,
    "duplicate_transport_rows": 2,
    "valid_orders_captured": 7,
    "valid_orders_missing_event": 2,
    "nonvalid_order_ids_with_event": 3,
    "orphan_event_order_ids": 1,
    "version_mismatch_logical_events": 1,
}
assert qa == expected
print(pd.Series(qa, name="value"))
```

**Đừng cộng số các loại cảnh báo thành số người/đơn “bị lỗi”** vì O108 vừa có retry vừa có mismatch, O111 có nhiều logical events và các metric có mẫu số khác nhau.

### 9.9. Đánh dấu cảnh báo đúng nghĩa

```python
critical_missing = (
    capture.loc["2.0.0", "missing_valid_order_events"] > 0
)
unexpected_dup_rows = (
    qa["duplicate_transport_rows"] > 0
)
version_conflict = (
    qa["version_mismatch_logical_events"] > 0
)

reasons = []
if critical_missing:
    reasons.append("VALID_ORDER_PURCHASE_EVENT_MISSING_V2")
if unexpected_dup_rows:
    reasons.append("TRANSPORT_RETRY_ROWS_PRESENT")
if version_conflict:
    reasons.append("EVENT_CHECKOUT_VERSION_MISMATCH")

# Đây là policy minh họa: nếu sản phẩm dựa vào purchase
# telemetry để ra quyết định thì thiếu coverage cần BLOCK.
status = "BLOCK_TELEMETRY_DEPENDENT_DECISIONS" if (
    critical_missing
) else "REVIEW"

assert status == "BLOCK_TELEMETRY_DEPENDENT_DECISIONS"
assert len(reasons) == 3
print({"status": status, "reasons": reasons})
```

**Đừng gọi `status='BLOCK'` là trạng thái hệ thống production đã được kiểm thử.** Đây chỉ là **quy tắc vận hành giả định**. Cần chốt ngưỡng, mức độ nghiêm trọng, owner và phạm vi KPI trước khi tự động chặn dashboard/experiment thực tế.

## 10. R base: cùng phép đối soát trên order grain

Các đoạn mã dùng **base R**, không cần gói ngoài. Chúng dựng lại chính 12 đơn và 15 event rows của bảng toy để kiểm tra chéo với Python.

### 10.1. Tạo ledger và event log

```r
orders <- data.frame(
  order_id = sprintf("O%d", 101:112),
  user_id = sprintf("U%02d", 1:12),
  checkout_app_version = c(
    rep("1.9.0", 6), rep("2.0.0", 6)
  ),
  order_status = c(
    "PAID", "COMPLETED", "CANCELLED",
    "PAID", "REFUNDED", "COMPLETED",
    "PAID", "PAID", "COMPLETED",
    "CANCELLED", "PAID", "COMPLETED"
  ),
  stringsAsFactors = FALSE
)

orders$checkout_at <- as.POSIXct(
  paste0(
    "2026-11-10 09:",
    sprintf("%02d", seq(0,55,by=5)), ":00"
  ),
  format="%Y-%m-%d %H:%M:%S",
  tz="UTC"
)
orders$valid_asof <- orders$order_status %in% c(
  "PAID", "COMPLETED"
)

event_rows <- data.frame(
  event_id = c(
    "EV01", "EV02", "EV02", "EV03", "EV04",
    "EV05", "EV06", "EV07", "EV08", "EV08",
    "EV09", "EV10", "EV11", "EV12", "EV13"
  ),
  order_id = c(
    "O101", "O102", "O102", "O103", "O104",
    "O105", "O106", "O107", "O108", "O108",
    "O110", "O111", "O999", "O111", "O108"
  ),
  user_id = c(
    "U01", "U02", "U02", "U03", "U04",
    "U05", "U06", "U07", "U08", "U08",
    "U10", "U11", "U13", "U11", "U08"
  ),
  event_app_version = c(
    rep("1.9.0",7),
    rep("2.0.0",7),
    "1.9.0"
  ),
  event_clock = c(
    "09:01","09:06","09:06","09:11","09:16",
    "09:21","09:26","09:31","09:36","09:36",
    "09:46","09:51","09:53","09:52","09:37"
  ),
  stringsAsFactors = FALSE
)
event_rows$event_name <- "purchase"
event_rows$event_at <- as.POSIXct(
  paste0("2026-11-10 ", event_rows$event_clock, ":00"),
  format="%Y-%m-%d %H:%M:%S",
  tz="UTC"
)

stopifnot(
  nrow(orders)==12L,
  !anyDuplicated(orders$order_id),
  sum(orders$valid_asof)==9L,
  nrow(event_rows)==15L,
  length(unique(event_rows$event_id))==13L,
  length(unique(event_rows$order_id))==11L
)

print(orders)
print(event_rows)
```

### 10.2. Dedupe event_id nhưng giữ nhiều event/order

```r
duplicate_raw_rows <- sum(
  duplicated(event_rows$event_id)
)
stopifnot(duplicate_raw_rows == 2L)

dup_ids <- unique(
  event_rows$event_id[
    duplicated(event_rows$event_id)
  ]
)
stopifnot(setequal(dup_ids,c("EV02","EV08")))

# Trong toy, EV02/EV08 bị lặp có cùng payload.
for (id in dup_ids) {
  rows <- event_rows[event_rows$event_id==id,]
  stopifnot(
    length(unique(rows$order_id))==1L,
    length(unique(rows$user_id))==1L,
    length(unique(rows$event_app_version))==1L,
    length(unique(rows$event_at))==1L
  )
}

events_dedup <- event_rows[
  !duplicated(event_rows$event_id), ,
  drop=FALSE
]
stopifnot(nrow(events_dedup)==13L)

logical_per_order <- table(events_dedup$order_id)
stopifnot(
  setequal(
    names(logical_per_order)[logical_per_order>1],
    c("O108","O111")
  )
)
```

**Đừng làm `unique(event_rows)` rồi nghĩ đã đạt một event/order**: `unique` toàn bộ dòng chỉ khử bản ghi giống hệt; hai logical events EV10/EV12 vẫn là hai dòng khác nhau của O111.

### 10.3. Ghép khóa, thời gian và tính capture

```r
# Merge để kiểm tra event thuộc đúng order_id+user_id.
joined <- merge(
  events_dedup,
  orders[,c(
    "order_id", "user_id", "checkout_at",
    "checkout_app_version", "order_status", "valid_asof"
  )],
  by=c("order_id","user_id"),
  all.x=FALSE,
  all.y=FALSE
)

# Một dòng valid event có thể xuất hiện nhiều lần vì order
# phát >1 logical event, nhưng order không bị nhân trong KPI.
lag_sec <- as.numeric(
  difftime(joined$event_at,joined$checkout_at,units="secs")
)
within_window <- lag_sec >= -5*60 & lag_sec < 24*3600
stopifnot(all(within_window))

matched_keys <- unique(
  paste(
    joined$order_id[within_window],
    joined$user_id[within_window],
    sep="|"
  )
)

ledger_keys <- paste(
  orders$order_id, orders$user_id, sep="|"
)
orders$has_purchase_event <- ledger_keys %in% matched_keys

stopifnot(
  sum(orders$has_purchase_event)==10L,
  setequal(
    orders$order_id[!orders$has_purchase_event],
    c("O109","O112")
  )
)

valid_orders <- orders[orders$valid_asof, ,drop=FALSE]
captured_n <- sum(valid_orders$has_purchase_event)

stopifnot(
  nrow(valid_orders)==9L,
  captured_n==7L,
  isTRUE(all.equal(mean(valid_orders$has_purchase_event),7/9))
)

capture <- aggregate(
  cbind(
    valid_orders=rep(1L,nrow(valid_orders)),
    captured=as.integer(valid_orders$has_purchase_event)
  ),
  by=list(
    checkout_version=valid_orders$checkout_app_version
  ),
  FUN=sum
)
capture$missing <- (
  capture$valid_orders - capture$captured
)
capture$capture_rate <- (
  capture$captured/capture$valid_orders
)

stopifnot(
  capture$valid_orders[capture$checkout_version=="1.9.0"]==4,
  capture$captured[capture$checkout_version=="1.9.0"]==4,
  capture$valid_orders[capture$checkout_version=="2.0.0"]==5,
  capture$captured[capture$checkout_version=="2.0.0"]==3
)

print(capture)
```

**Cùng cách tính với Python:** O109/O112 thiếu event; 1.9.0 bắt 4/4, 2.0.0 bắt 3/5. Nếu dùng `merge` rồi `nrow` trên matched events thay vì gom về order grain, có thể đếm O108/O111 nhiều lần.

### 10.4. Orphan, status không valid và version mismatch

```r
event_order_ids <- unique(events_dedup$order_id)
orphan_ids <- setdiff(event_order_ids, orders$order_id)
stopifnot(identical(orphan_ids,"O999"))

nonvalid_with_event <- orders$order_id[
  !orders$valid_asof & orders$has_purchase_event
]
stopifnot(setequal(
  nonvalid_with_event,
  c("O103","O105","O110")
))

version_mismatch <- joined[
  joined$event_app_version!=joined$checkout_app_version,
  c("event_id","order_id","user_id",
    "event_app_version","checkout_app_version"),
  drop=FALSE
]
stopifnot(
  nrow(version_mismatch)==1L,
  version_mismatch$event_id=="EV13",
  version_mismatch$order_id=="O108"
)

# Nếu đếm unique order theo event version:
matched_valid <- joined[joined$valid_asof, ,drop=FALSE]
ids_v1 <- unique(matched_valid$order_id[
  matched_valid$event_app_version=="1.9.0"
])
ids_v2 <- unique(matched_valid$order_id[
  matched_valid$event_app_version=="2.0.0"
])
stopifnot(
  length(ids_v1)==5L,
  length(ids_v2)==3L,
  length(unique(c(ids_v1,ids_v2)))==7L,
  "O108" %in% intersect(ids_v1,ids_v2)
)

print(list(
  orphan_ids=orphan_ids,
  nonvalid_with_event=nonvalid_with_event,
  version_mismatch=version_mismatch,
  valid_event_ids_v1=ids_v1,
  valid_event_ids_v2=ids_v2
))
```

**Giải thích số đếm:** `5` valid order IDs theo **event version** 1.9.0 và `3` theo event version 2.0.0 có chung O108; cộng thành 8 là **double count across version**. Để đo capture của đơn theo phiên bản tại checkout, dùng **`checkout_app_version` trong ledger**.

### 10.5. Kết luận từ Python và R phải giống nhau ở cấp đơn

| Chỉ số | Python | R | Dùng để |
|---|---:|---:|---|
| Ledger orders | 12 | 12 | Phạm vi giao dịch |
| Valid orders as-of | 9 | 9 | Mẫu số KPI đơn hợp lệ |
| Raw event rows | 15 | 15 | Theo dõi ingest |
| Unique `event_id` | 13 | 13 | Kiểm tra retry |
| Unique event `order_id` | 11 | 11 | So nguồn theo đơn |
| Captured valid orders | 7 | 7 | Chỉ số capture |
| Missing valid orders | 2 | 2 | Điều tra SDK/client |
| Nonvalid as-of có event | 3 | 3 | Đối chiếu semantics/state |
| Orphan event order IDs | 1 | 1 | Kiểm tra phạm vi/identity |
| Version mismatch logical events | 1 | 1 | Điều tra attribution/SDK |

Đó là **kết quả mong đợi nếu chạy đúng mã trên dữ liệu toy**, không phải tuyên bố rằng dữ liệu production đã qua QA.

## 11. Chẩn đoán suy giảm tracking khi thay đổi app version

### 11.1. Phát hiện “v2 capture thấp” chưa đủ kết luận bug release

Trong toy, capture v2 thấp hơn v1 tới **40 điểm phần trăm**, nhưng có những khả năng khác nhau:

- **Mất event thật:** SDK mới không gửi `purchase` trong một đường checkout.
- **Tên hoặc schema đổi:** event mới có tên khác, parser chỉ đọc event cũ.
- **Sai khóa:** event có `transaction_id` nhưng không có `order_id`, khiến join thất bại.
- **Sai attribution:** phiên bản lưu ở event khác với phiên bản checkout trên server.
- **Dữ liệu trễ:** v2 mới phát hành, queue/ingestion chưa trưởng thành.
- **Phân khúc khác:** user v2 thuộc platform/region/giờ tải khác với v1.
- **Thay đổi semantics:** v2 chỉ gửi purchase sau settlement, v1 gửi khi hiển thị success.
- **Lỗi ledger/snapshot:** trạng thái hoặc ID chưa được đồng bộ vào nguồn làm mẫu số.

Những khả năng này đòi hỏi **cách kiểm tra khác nhau**, không thể sửa bằng việc nhân tất cả `purchase` của v2 với `5/3` để “bù thiếu” rồi gọi là dữ liệu thật.

### 11.2. Kiểm tra theo luồng từ server tới SDK

Với mỗi valid order thiếu event:

1. Tìm log checkout server tại `order_at`, xác nhận `order_id` và `user_id`.
2. Xác định app build, platform, SDK version, feature flag và đường checkout.
3. Kiểm tra client có thực thi **trigger** theo event contract hay không.
4. Kiểm tra SDK queue/offline state và policy retry: event có được lưu/đẩy?
5. Kiểm tra điểm ingest: HTTP status, message broker, dead-letter queue, throttling, sampling.
6. Kiểm tra data transform: schema validation, `event_name` mapping, null `order_id`, parse/version.
7. Kiểm tra data warehouse: `event_at` vs `ingested_at`, partition key, lookback window, late backfill.
8. Xác nhận event tìm được có `order_id` và `user_id` đúng; đừng chữa missing bằng join mơ hồ.
9. Ghi bằng chứng **nguyên nhân gốc** và cách tái tạo/kiểm thử hồi quy.

Với toy, hãy bắt đầu từ **O109** và **O112**. Cả hai là đơn hợp lệ ở checkout v2 nhưng không có event trong phạm vi quan sát. Nếu cần quyết định ưu tiên điều tra, kiểm tra chúng theo **đường checkout/SDK, trạng thái kết nối và server confirmation** trước khi giả định bản 2.0.0 làm giảm mua hàng.

### 11.3. So sánh theo chiều nào?

Một bảng phân rã hữu ích trong dữ liệu thực:

| Chiều phân tích | Vì sao cần? | Bẫy |
|---|---|---|
| `checkout_app_version` | Xác định đơn phát sinh ở phiên bản checkout | Không lấy từ event bị thiếu. |
| `event_app_version` | Xem đường phát event / đa thiết bị | Không dùng trực tiếp làm mẫu số valid orders. |
| `sdk_version` | Khoanh thay đổi SDK | Có thể lệch với app version; cần mapping. |
| `platform` / OS | Lỗi chỉ trên Android/iOS | Không trộn dữ liệu nếu event contract khác nhau. |
| `server_release` | Lỗi xử lý/ingestion phía backend | Rollout server độc lập app release. |
| `schema_version` | Kiểm tra parser, rename properties | Null event key có thể làm mất toàn bộ cohort. |
| `checkout_hour` / `ingest_hour` | Phân biệt release-time và late arrivals | Đừng lấy thời điểm ingest làm thời điểm mua. |
| `region` / marketplace | Khác cấu hình/kênh thanh toán | Cỡ mẫu và phân phối user có thể khác. |
| `payment_method` | Lỗi ở một phương thức checkout | Quy định quyền truy cập/ẩn dữ liệu nhạy cảm. |
| `user_new_old` | Khác cơ chế identity/SDK | Cohort được xác định từ biến trước mua. |

**Nguyên tắc:** Tính **mẫu số valid orders** trên từng nhóm từ ledger trước, rồi đo tỷ lệ có event. **Đừng chỉ so số event v1 và v2** khi lưu lượng, trạng thái đơn và tỷ lệ nâng cấp khác nhau.

### 11.4. Phát hiện điểm gãy theo thời gian

Tạo chuỗi theo **checkout date/hour**:

\[
\operatorname{Capture}_{v,t}
=\frac{
\#\text{valid orders checkout ở }(v,t)\text{ có event}
}{
\#\text{valid orders checkout ở }(v,t)
}.
\]

Vẽ theo thời gian và đánh dấu:

- Mốc app rollout.
- Mốc phát hành SDK.
- Cấu hình tracking/schema migration.
- Incident ingest / backlog / backfill.

Nếu chỉ có một ngày trước và sau nhưng rất khác ngày trong tuần/khung giờ, cần điều tra **time effects**. Nếu có thay đổi đồng thời (SDK + backend + schema), đồ thị điểm gãy gợi ý vùng cần kiểm tra **chứ không chứng minh một nguyên nhân duy nhất**.

### 11.5. Một điều kiện “capture = 100%” chưa đủ đạt QA

Giả sử một pipeline ghi **mọi event đúng một lần** cho những đơn mà nó nhận được nhưng **bỏ hoàn toàn nhóm thanh toán web**. Trong nhóm app nó có thể đạt 100% capture, còn KPI toàn bộ doanh nghiệp sai.

Cần đồng thời xác minh:

- **Population**: tất cả luồng mua cần đo đã vào ledger/analytics scope chưa?
- **Ledger accuracy**: trạng thái, hủy/hoàn và test orders đã đúng chưa?
- **Matching coverage**: event có khóa đúng và đến đủ thời gian chưa?
- **Event quality**: duplicate/orphan/version mismatch, schema drift.
- **Metric definition**: order count, unique purchaser, gross/net amount và thời điểm.

## 12. Idempotency, retries, backfill và quản trị event

### 12.1. Exactly-once không nên chỉ là kỳ vọng trên client

Mạng có thể mất gói hoặc server nhận event nhưng client không nhận ACK. Để tránh mất event, SDK có thể **retry**. Hệ quả là nhiều dòng vật lý cho một logical event.

Một chính sách vững hơn:

1. Tạo `event_id` tại thời điểm **logical event** phát sinh.
2. **Giữ nguyên `event_id` qua retry**; không sinh ID mới mỗi lần gọi mạng.
3. Producer gửi cùng payload quan trọng cho cùng `event_id`.
4. Consumer idempotent, dedup theo **namespace + event_id**.
5. Cảnh báo khi **cùng event_id nhưng payload bất nhất**.
6. Sau dedup event ID, vẫn nhóm theo **order_id** nếu metric cần một đơn một lần.

Trong toy:

- EV02 và EV08 minh họa **delivery duplicate**.
- EV10/EV12 cho O111 minh họa **logical duplicate** ở cấp đơn.
- EV08/EV13 cho O108 minh họa **logical duplicate cộng xung đột attribution**.

**Dedupe event ID không giải quyết hoàn toàn duplicate orders**, và **dedupe order ID không giữ đủ thông tin để điều tra SDK**. Nên xây hai lớp dữ liệu.

### 12.2. Hai bảng nên tồn tại song song

**Bảng event audit (event grain):**

```text
tenant_id | event_id | order_id | user_id | event_at
event_app_version | sdk_version | schema_version
ingested_at | duplicate_flag | parse_status
```

**Bảng purchase reconciliation (order grain):**

```text
tenant_id | order_id | user_id | checkout_at
checkout_app_version | valid_asof | status_snapshot_at
has_purchase_event | first_matching_event_at
unique_matching_event_ids | event_version_mismatch
late_event_flag | unmatched_reason
```

Bảng đầu dùng **điều tra instrumentation**. Bảng sau dùng **tính coverage với mẫu số theo đơn**. Không thay một bảng bằng bảng kia chỉ vì SQL thứ hai dễ vẽ dashboard hơn.

### 12.3. Backfill làm thay đổi kết quả as-of như thế nào?

Giả sử tại snapshot ngày 11/11, O109 chưa có event. Đến 12/11, dữ liệu offline backfill xuất hiện:

- Nếu `event_at` thực sự thuộc ngày 10/11 và ID khớp, capture tính lại sau backfill có thể tăng.
- Nếu `ingested_at` là ngày 12/11, **không được âm thầm thay báo cáo as-of 11/11** mà không ghi snapshot version.
- Nếu event bị phát trễ do bug và có `event_at` mới ở 12/11, nó có thể nằm ngoài cửa sổ matching; cần điều tra semantics.

**Đây là kịch bản bổ sung độc lập**, không thêm event cho O109 vào bộ toy chính (trong toy, O109 vẫn thiếu event). Mục đích là minh họa tại sao phải lưu:

\[
(event\_at,\ ingested\_at,\ snapshot\_at).
\]

Không chọn kết quả sau backfill rồi nói đó là **số đã biết ở thời điểm quyết định ban đầu**.

### 12.4. Event schema migration và contract testing

Một release app cần thử các trường hợp:

| Test case | Điều kỳ vọng |
|---|---|
| Thành công một đơn, mở màn hình success một lần | Đúng event name/schema, có order/user ID. |
| Network retry | Cùng `event_id` qua retry, consumer không nhân logical event. |
| User đóng app ngay sau thanh toán | Valid order vẫn nằm trong ledger; có thể thiếu client event, phải có cách chẩn đoán. |
| Payment cancelled sau success | Event stage lịch sử rõ, đơn không counted valid as-of nếu policy loại. |
| Refund sau nhiều ngày | Status snapshot và net metric cập nhật theo policy, không viết lại sự kiện lịch sử tùy tiện. |
| Đổi từ app 1.9.0 sang 2.0.0 giữa các lần mua | Mỗi order được gán **checkout version tại order**, không dùng version hiện tại. |
| Hai thiết bị cùng user | Tránh gán cả hai app versions cho một order trong KPI theo checkout. |
| Client cũ gửi event trễ | Giữ `event_at`/`ingested_at`, nhận diện event-version khác checkout. |
| Event mất `order_id` | Schema contract fail, không tự đoán theo giờ/user. |
| Same `event_id`, different `order_id` | Idempotency conflict, phải cảnh báo. |
| Không có sự kiện nhưng ledger valid | Capture miss được ghi lại, điều tra SDK/trigger/backfill. |
| `order_id` từ tenant khác | Không cross-join nhầm tenant, kiểm tra quyền truy cập. |

**Contract testing nên kiểm tra cả cấu trúc và nghĩa nghiệp vụ.** Việc gửi payload hợp schema nhưng gắn `order_id` của payment attempt hoặc phát event trước server confirmation vẫn có thể làm KPI sai.

### 12.5. Khi thay đổi event name, cần canonical mapping có kiểm soát

Ví dụ mapping nên chứa:

- `source_event_name`, `canonical_event_name`.
- `app_version_range`, `schema_version`, `platform`.
- `source_order_key` → `canonical_order_id`.
- `semantic_stage`: button click, checkout success screen, payment confirmed hay valid-as-of.
- `effective_from`/`effective_to`.
- QA owner và kiểm thử hồi quy.

**Không nên gộp `purchase_clicked`, `checkout_confirmed`, `payment_captured` và `order_refunded` thành một sự kiện purchase duy nhất** chỉ vì tên nghe gần nhau. Chúng đại diện các giai đoạn khác nhau của funnel.

## 13. Định nghĩa KPI chuyển đổi, doanh thu và version attribution

### 13.1. Valid-order count không phải conversion rate

Trong toy, các user U01–U12 mỗi người chỉ có một order, nên **9 valid orders** trùng **9 unique purchasers hợp lệ**. Đây là tình cờ do cách dựng dữ liệu.

Với dữ liệu thật, một người có thể có nhiều đơn:

\[
\operatorname{ValidOrders}
=\#\{\text{valid }order\_id\},
\]

\[
\operatorname{UniquePurchasers}
=\#\{\text{user có ≥1 valid order}\}.
\]

Muốn tính **conversion rate** cần định nghĩa **denominator**:

\[
\operatorname{PurchaseCVR}
=\frac{\#\text{eligible users có ≥1 valid order}}
{\#\text{eligible users}},
\]

hoặc một tỷ lệ **session-based** nếu chính sách metric chọn phiên làm đơn vị.

**Không có dữ liệu eligible non-purchasers trong toy**, nên **không thể tính CVR theo tất cả người dùng** từ bảng 12 đơn và 15 event rows. Chỉ có thể tính **tỷ lệ bắt event trên valid orders**.

### 13.2. Theo app version: phiên bản nào thuộc denominator?

Với câu hỏi “tracking ở checkout v2 có đầy đủ không?”:

- Denominator: **valid orders có `checkout_app_version=2.0.0` trong ledger**.
- Numerator: số trong các orders ấy có event matching (regardless of event version nếu QA muốn đo **any purchase event**).
- Ngoài ra: tỷ lệ **matching event version giống checkout version**, giúp khoanh metadata issue.

Nếu muốn đo KPI “đơn sinh ra bởi **những người đang dùng v2**”, định nghĩa cohort khác, có thể yêu cầu app telemetry hiện tại. **Không tráo đổi các định nghĩa** mà không cập nhật tên metric và mẫu số.

### 13.3. Số tiền không thể được thay bằng count event

Nếu báo GMV/net revenue:

- Một đơn có thể gồm nhiều item/listing, phí, voucher, tax, currency.
- Một order có thể có nhiều payment attempts; refund một phần/toàn phần.
- Tổng `purchase_event.amount` có thể bị nhân bởi retry.
- Nhiều đơn không có event; tổng event amount có thể thiếu doanh thu.

Khi KPI là **doanh thu hợp lệ**, dùng ledger/payment settlement theo quy tắc tài chính và **`currency`** được chuẩn hóa; event purchase chỉ là **tín hiệu funnel** hoặc dữ liệu để audit. Bài toy không có amount và currency, **không thể tự tạo một con số GMV**.

### 13.4. Version comparison không phải randomized A/B test

App version 2.0.0 không đồng nghĩa nhóm treatment được phân ngẫu nhiên. Người cập nhật sớm có thể khác người còn ở 1.9.0 về:

- Thiết bị/OS và hỗ trợ phiên bản.
- Độ tích cực, khả năng mua, khu vực.
- Ngày trong tuần/giờ checkout.
- Phương thức thanh toán và trạng thái mạng.

Vì vậy:

> “Capture 2.0.0 là 60% trong toy” **không** có nghĩa “app mới làm xác suất mua thấp hơn 40 điểm phần trăm”.

Đó là khác biệt **chất lượng telemetry trên những đơn đã hợp lệ**. Để đánh giá thay đổi sản phẩm ảnh hưởng purchase rate, cần thiết kế randomization, staggered rollout/causal inference phù hợp và metric từ nguồn đáng tin.

## 14. Báo cáo kết quả theo gate: PASS, INVESTIGATE và BLOCK

### 14.1. Tách trạng thái dữ liệu và quyết định rollout

| Gate | Bằng chứng trong toy | Đánh giá |
|---|---|---|
| Ledger một dòng/order | 12 order IDs unique | **PASS trong dữ liệu toy** |
| Định nghĩa đơn hợp lệ as-of | 9 PAID/COMPLETED, 3 non-valid | **Đã định nghĩa**, cần xác minh ngoài toy |
| Raw event retries | EV02 và EV08 lặp ID | **INVESTIGATE** transport/idempotency |
| Nhiều logical events trên một order | O108 và O111 | **INVESTIGATE** trigger/double emit |
| Valid-order capture v1 | 4/4 = 100% | Không thấy thiếu event trong mẫu nhỏ |
| Valid-order capture v2 | 3/5 = 60%, thiếu O109/O112 | **FAIL theo kỳ vọng có event cho mỗi valid order** |
| Orphan event | O999 | **INVESTIGATE** scope, source, identity |
| Version consistency | EV13 khác checkout O108 | **INVESTIGATE** SDK/multi-device |
| Ledger vs app version causal effect | Version không random, n nhỏ | **KHÔNG KẾT LUẬN NHÂN QUẢ** |
| Có thể dùng client `purchase` để tính valid orders? | Đang thiếu/trùng và lẫn non-valid | **BLOCK cho KPI này** |
| Có thể dùng ledger valid orders theo snapshot? | Giả định ledger đúng trong toy | Có thể dùng **đúng scope**, vẫn cần audit ledger thật |

**Block ở đây là quyết định giả định đối với KPI/decision phụ thuộc vào client purchase event**, không mặc định phải đóng mọi chức năng thanh toán. Nếu server checkout và ledger vận hành bình thường, hướng xử lý có thể là **dùng metric server-side đáng tin** trong khi sửa instrumentation.

### 14.2. Mẫu báo cáo gửi nhóm sản phẩm

> “Trong **12 đơn giả định** thuộc ngày 10/11/2026, ledger có **9 đơn hợp lệ tại snapshot 17/11**: 4 từ app checkout 1.9.0 và 5 từ 2.0.0. Analytics nhận **15 dòng purchase**, nhưng chỉ có **13 event IDs** và **11 order IDs** khác nhau; retry, phát nhiều event cho một đơn, đơn hủy/hoàn và một orphan khiến số event không đại diện valid-order count. Sau khi ghép theo `order_id/user_id`, có **7/9 đơn hợp lệ** được telemetry bắt lại: **4/4 (100%) ở checkout 1.9.0** và **3/5 (60%) ở checkout 2.0.0**. O109/O112 là đơn hợp lệ chưa tìm thấy event; O108 có một event khai báo app version khác checkout. Chưa có cơ sở kết luận phiên bản mới làm giảm hành vi mua vì đây là đối chiếu tracking trên mẫu nhỏ, không phải thí nghiệm ngẫu nhiên. Đề nghị **tạm không dùng số raw purchase events làm KPI đơn hợp lệ**, kiểm tra SDK/schema/identity/late ingestion của 2.0.0 và dùng ledger đã đối soát làm nguồn cho báo cáo valid orders.”

Trong sản phẩm thật, cần bổ sung **tenant/market, snapshot/version của dataset, phương pháp valid-order, owner, trạng thái incident, impact đối với dashboard và thời điểm hoàn tất QA**, nhưng không đưa PII hay thông tin thanh toán nhạy cảm vào báo cáo rộng.

### 14.3. Một quy trình xử lý sự cố

```mermaid
flowchart TD
    A["Dashboard purchase lệch sau app release"] --> B["Khóa definition: order valid, cohort, snapshot"]
    B --> C["Ledger: valid orders theo checkout version"]
    C --> D["Event raw: event_id/order_id/user_id và timestamps"]
    D --> E["Audit retry, multi-event, orphan, version mismatch"]
    E --> F["Join 1 hàng/valid order để tính capture"]
    F --> G{"Capture đạt gate và identity đúng?"}
    G -->|Không| H["Trace SDK/trigger/schema/ingest, fix và backfill"]
    H --> I["Recompute cùng cohort + snapshot lineage"]
    I --> G
    G -->|Có| J["Metric QA approved, tiếp tục monitor"]
    H --> K["Tạm block quyết định dựa vào client purchase events"]
```

### 14.4. Cần đề xuất automation/monitoring nào cho thực tế?

Đối với hệ thống sản phẩm có release đều đặn, nên có **kiểm tra lặp lại tự động**:

- **Capture valid orders** trên các cohort đã trưởng thành theo `checkout_app_version` và `platform`.
- Tỷ lệ `event_id` trùng, tỷ lệ **>1 logical event/order**.
- Tỷ lệ event không ghép được ledger, sai `order_id/user_id`.
- Schema null/error và event name mapping theo app/SDK version.
- Phân phối `event_at→ingested_at` latency, watermark và số late arrivals.
- Số đơn bị rơi khỏi mẫu số vì snapshot chưa mature.
- Tần suất **version mismatch** giữa event với checkout.

Ngưỡng nên **được chọn theo baseline lịch sử, yêu cầu độ tin cậy và quy mô cohort**, thay vì áp chung một ngưỡng 95% cho mọi thị trường. Cần tránh báo động quá mức khi mỗi nhóm chỉ có vài đơn; có thể áp **minimum denominator**, khoảng tin cậy và quy tắc cảnh báo kéo dài theo nhiều cửa sổ.

**Monitoring không thay thế việc xác minh contract theo phiên bản trong lúc release.** Một lỗi mới phát sinh có thể được bắt sớm bằng integration test trước khi có đủ dữ liệu cho cảnh báo thống kê.

## 15. Sai lầm thường gặp và cách tránh

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| `COUNT(*)` purchase event = số đơn mua | Retry và nhiều event/đơn làm phồng | Phân biệt event rows, logical events và valid orders. |
| Dedupe `event_id` rồi coi mỗi order một lần | Một order có thể có nhiều event IDs | Giữ event audit, gom riêng về order grain cho KPI. |
| Dedupe `order_id` quá sớm | Che xung đột phiên bản và double emit | Giữ event-level diagnostic và derived order-level table. |
| Join ledger vào raw events rồi `COUNT(*)` | Một-nhiều nhân bản order | Dùng `EXISTS`/order-level flags, khóa duy nhất. |
| Chỉ join `user_id` theo thời gian gần nhau | Một user có thể có nhiều đơn | Dùng `order_id`, xác nhận `user_id` và namespace. |
| Không giới hạn tenant/region | Trùng khóa giữa miền dữ liệu | Khóa hợp thành và scope nhất quán. |
| Dùng phiên bản hiện tại của user | Nâng cấp sau checkout làm gán nhầm phiên bản đơn | Ghi version tại **checkout_at** từ server. |
| Dùng `event_app_version` để nhóm denominator valid orders | Event có thể thiếu hoặc báo version khác | Dùng **checkout_app_version ledger**. |
| Cộng distinct orders theo từng event version | Một order có thể xuất hiện ở hai versions | Dedupe tổng thể theo order; chọn attribution rule. |
| Có event trên đơn REFUNDED nên nói event “sai” | State as-of khác state tại thời điểm phát | Phân biệt event semantics và valid-order snapshot. |
| Đếm CANCELLED/REFUNDED như valid orders | Làm sai KPI kinh doanh | Chốt danh sách trạng thái và refund policy. |
| Gọi orphan là event giả mạo ngay | Đơn có thể ngoài cohort hoặc chưa ingest | Xác minh scope, ID, snapshot, lag và tenant. |
| Không phân biệt `event_at` và `ingested_at` | Event offline có thể bị gán sai ngày | Giữ cả hai mốc, watermark/backfill rõ ràng. |
| Coi event thiếu khi cửa sổ chưa trưởng thành | Tạo false missing ở phiên bản mới | Tính capture trên cohort mature, theo delay policy. |
| So số event v1/v2 không chia cho valid orders | Lưu lượng có thể khác | Dùng tỷ lệ capture có mẫu số ledger. |
| Đo v2 “kém chuyển đổi” từ capture thấp | Nhầm tracking quality với hành vi mua | Tách KPI valid order và QA instrumentation. |
| Thấy 2/5 missing rồi khẳng định release là nguyên nhân | Mẫu nhỏ, confounding theo thời gian/platform | Reproduce lỗi, phân rã SDK/OS/giờ và kiểm tra deployment. |
| Tự bù thiếu bằng cách nhân event count | Che sai nguồn và có thể sai theo nhóm | Sửa pipeline, backfill có lineage; không bịa raw events. |
| Cho `purchase_clicked` = `order_paid` | Trộn các giai đoạn funnel | Canonical mapping có nghĩa vụ nghiệp vụ rõ. |
| Same event ID nhưng payload khác vẫn dedupe im lặng | Che collision/identity bug | Gắn cờ idempotency conflict, điều tra producer. |
| Chỉ báo 77,78% capture, không liệt kê missing IDs | Khó truy nguyên lỗi | Cung cấp danh sách order hợp lệ missing và metadata hỗ trợ. |
| Dùng client events làm nguồn doanh thu | Trùng/thiếu và sai amount/refund | Ledger/settlement, currency, quy tắc net/gross. |
| Báo cả order IDs/user IDs nhạy cảm ra dashboard rộng | Rủi ro riêng tư/bảo mật | Pseudonymize, phân quyền, chỉ chia sẻ aggregate khi đủ. |
| Không lưu version của data contract | Không tái tạo được số cũ sau migration | Versioned schema/metric contracts, snapshot lineage. |

## 16. Bài tập tự luyện

**Bài 1–12** dùng đúng **12 orders và 15 event rows** ở mục 3. **Bài 13–16** là tình huống độc lập; không cộng dữ liệu của chúng vào toy. Các ví dụ thêm trong các mục về backfill/schema cũng **không thay đổi số liệu toy**.

### Bài 1 — Phân biệt ba cách đếm

Từ bảng event, tính `COUNT(*)` raw rows, `COUNT(DISTINCT event_id)` và `COUNT(DISTINCT order_id)`. Vì sao không con số nào tự là số **valid orders as-of**?

### Bài 2 — Đơn hợp lệ theo ledger

Hãy liệt kê đơn hợp lệ as-of snapshot, phân nhóm theo `checkout_app_version`. Có bao nhiêu đơn hợp lệ ở 1.9.0 và 2.0.0? Vì sao O103 và O105 không thuộc mẫu số valid orders?

### Bài 3 — Retry và logical duplicate

Tìm các `event_id` bị lặp trong raw rows. Sau khi dedup theo `event_id`, những `order_id` nào vẫn có **hơn một logical event**? Đó là những vấn đề khác nhau thế nào?

### Bài 4 — Tỷ lệ bắt event

Tính số valid orders có ít nhất một `purchase` khớp trong từng checkout version, tỷ lệ capture, tỷ lệ missing và chênh capture v2−v1 theo **điểm phần trăm**.

### Bài 5 — Đối chiếu đơn thiếu event

Liệt kê **hai đơn hợp lệ** không có event trong toy. Đề xuất ít nhất bốn vị trí trong pipeline cần kiểm tra để xác định nguyên nhân, mà **không được tự kết luận client 2.0.0 chắc chắn bị lỗi**.

### Bài 6 — Event trên đơn không hợp lệ

Có những event nào liên kết tới ledger orders đang ở trạng thái CANCELLED hoặc REFUNDED? Tại sao chúng **không được tính là valid orders as-of**, nhưng cũng **chưa chắc là lỗi tracking**?

### Bài 7 — Orphan event

Tìm event order ID không xuất hiện trong ledger toy. Có thể nói đó là đơn “không tồn tại trên toàn hệ thống” không? Cần kiểm tra thêm những gì?

### Bài 8 — Version mismatch và double count

O108 được ledger gán phiên bản nào, và event EV08/EV13 khai báo những phiên bản nào? Vì sao khi cộng `COUNT(DISTINCT order_id)` của valid events theo event version ta được **5+3=8**, trong khi tập order IDs unique chỉ có **7**?

### Bài 9 — JOIN một-nhiều

Nếu JOIN trực tiếp ledger valid orders vào **15 raw event rows** bằng `order_id` và đếm số dòng khớp, có bao nhiêu dòng raw event thuộc valid orders? Vì sao số này không phải `7` hoặc `9`? Hãy nêu cách truy vấn đúng để tính capture.

### Bài 10 — Phân biệt chỉ số

Một analyst nói “v2 có 60% conversion rate vì capture=3/5”. Hãy chỉ ra mẫu số của 3/5 là gì, và dữ liệu nào còn thiếu để tính **purchase CVR theo người dùng**.

### Bài 11 — Báo cáo incident

Viết đoạn 5–7 câu cho đội sản phẩm gồm: số ledger orders, số valid orders, số event rows, số duplicate, tỷ lệ capture theo checkout version, missing order IDs, các vấn đề version/orphan và bước điều tra. Không kết luận app mới làm giảm hành vi mua.

### Bài 12 — Cửa sổ thời gian và snapshot

Tại sao cần phân biệt `order_at`, `event_at`, `ingested_at` và `snapshot_at`? Nếu event đến muộn một ngày, điều gì có thể sai khi phân cohort theo thời điểm ingest?

### Bài 13 — Hai payment attempts (ví dụ độc lập)

Một đơn O200 có hai `payment_attempt_id`; attempt đầu thất bại, attempt sau thành công. Client phát hai sự kiện `payment_attempted` nhưng chỉ một `purchase` khi xác nhận cuối. Hãy viết số lượng mỗi loại và valid-order count. Vì sao không dùng số payment attempts làm số đơn?

### Bài 14 — Refund sau snapshot (ví dụ độc lập)

Đơn O300 ở trạng thái `PAID` khi chốt snapshot ngày 17/11, nhưng được hoàn tiền ngày 19/11. Với metric “valid orders as-of 17/11” và “valid orders as-of 20/11”, O300 có thể được tính ra sao? Phải báo gì để hai báo cáo không mâu thuẫn?

### Bài 15 — Thay đổi tên event (ví dụ độc lập)

App 1.9.0 gửi `purchase(order_id)`, app 2.0.0 gửi `checkout_completed(transaction_id)`. Dashboard chỉ lọc `purchase`. Vì sao số v2 có thể về 0 dù đơn thật vẫn được tạo? Viết ba mục phải kiểm tra trong canonical mapping.

### Bài 16 — Quy tắc alert và hành động (ví dụ độc lập)

Một dashboard giám sát 10.000 valid orders mature ở mỗi phiên bản: v1 capture 99,8%, v2 92,0%. Bạn có thể làm gì ngay để **bảo vệ quyết định kinh doanh** và cần điều tra bằng chứng nào trước khi khẳng định lỗi do app update? So sánh về độ tin cậy với toy 4/4 vs 3/5.

## 17. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự giải</summary>

**Bài 1.** Có **15 raw event rows**, **13 unique event_id** (EV02 và EV08 retry) và **11 unique order_id** trên telemetry. Không con số nào loại hết hủy/hoàn, orphan và thiếu event; số valid ledger as-of chỉ là **9**.

**Bài 2.** 1.9.0 valid: **O101, O102, O104, O106**, tổng **4**. 2.0.0 valid: **O107, O108, O109, O111, O112**, tổng **5**. Toàn bộ **9**. O103 là CANCELLED, O105 REFUNDED ở snapshot, nên không vào valid orders as-of (O110 cũng CANCELLED).

**Bài 3.** Retry raw: **EV02** và **EV08**, mỗi ID xuất hiện hai dòng. Sau dedup theo event_id còn nhiều logical events trên **O108 (EV08, EV13)** và **O111 (EV10, EV12)**. Retry cùng ID có thể do network delivery; nhiều event IDs/order có thể do trigger chạy lặp hoặc đa thiết bị.

**Bài 4.** 1.9.0: **4/4=100%**, missing **0/4=0%**. 2.0.0: **3/5=60%**, missing **2/5=40%**. Toàn bộ **7/9≈77,78%**. Chênh capture v2−v1 **−40 điểm phần trăm**. Đây là capture trên **đơn đã hợp lệ**, không là conversion.

**Bài 5.** Missing valid orders: **O109, O112**, đều checkout 2.0.0. Các nơi cần kiểm tra: client trigger, SDK queue/offline/retry, event ingestion, schema parser, `order_id` mapping, identity join, event_at/ingested_at và late arrivals. Không đủ dữ liệu để chỉ đích danh nguyên nhân.

**Bài 6.** Events: **EV03→O103 (CANCELLED)**, **EV05→O105 (REFUNDED)**, **EV09→O110 (CANCELLED)**. Theo policy snapshot, chúng không phải valid orders. Event có thể được gửi lúc checkout success và status thay đổi về sau; phải đọc contract để kết luận event có sai trigger hay không.

**Bài 7.** **EV11→O999/U13** không tìm thấy trong ledger toy. Có thể do order ngoài cohort, khác tenant, identity mapping sai, ingest trễ hoặc event giả/sai; cần đối soát phạm vi rộng và log nguồn trước khi tuyên bố order không tồn tại toàn hệ thống.

**Bài 8.** Ledger O108: **checkout_app_version=2.0.0**. EV08 báo **2.0.0**, EV13 báo **1.9.0**. Unique valid order IDs theo **event version**: 1.9.0 có **O101,O102,O104,O106,O108** (5), 2.0.0 có **O107,O108,O111** (3). O108 được đếm hai lần khi cộng từng nhóm, nên `5+3=8` nhưng tổng hợp unique chỉ **7**.

**Bài 9.** Có **11 raw event rows** thuộc **7 valid orders**: O101 (1), O102 (2), O104 (1), O106 (1), O107 (1), O108 (3), O111 (2). Tổng `1+2+1+1+1+3+2=11`. Không thể dùng `COUNT(*)` sau join. Cần tạo cờ `has_purchase_event` bằng `EXISTS` hoặc `COUNT(DISTINCT valid_order_id)` sau khi kiểm soát join/time/identity.

**Bài 10.** `3/5` là tỷ lệ **5 valid ledger orders thuộc checkout version 2.0.0 có 3 order IDs xuất hiện trong event**, không phải CVR. Muốn có user-level purchase CVR cần số **eligible users (bao gồm non-purchasers)** và số **unique users có ≥1 valid order** theo một cửa sổ/định nghĩa cố định.

**Bài 11.** Ví dụ: “Trong 12 đơn toy tại ngày 10/11, có 9 đơn hợp lệ ở snapshot 17/11. Product telemetry nhận 15 dòng purchase nhưng chỉ 13 event IDs và 11 order IDs khác nhau, gồm hai dòng retry trùng ID. Valid-order capture theo checkout version là 4/4 ở 1.9.0 và 3/5 ở 2.0.0; hai đơn O109/O112 chưa thấy event. O999 không tìm thấy trong ledger toy, còn EV13 của O108 ghi event version khác checkout. Những chênh lệch này cho thấy tracking/đối soát cần điều tra, không chứng minh bản 2.0.0 làm người dùng mua ít hơn. Cần tạm dùng ledger cho KPI đơn hợp lệ, kiểm tra trigger/SDK/schema/identity/late ingest và đối soát lại sau khắc phục.”

**Bài 12.** `order_at` chọn **cohort giao dịch**, `event_at` là thời điểm hành vi/tracking, `ingested_at` là lúc hệ thống nhận, `snapshot_at` là mốc xác định status valid. Nếu event đến ngày hôm sau mà nhóm theo ingest, đơn ngày trước có thể bị ghi sang ngày mới hoặc nhầm version; nếu không lưu snapshot, số quá khứ có thể thay đổi không giải thích được.

**Bài 13.** Có **2 payment_attempted events**, **1 purchase event** khi thành công cuối và **1 valid order** nếu đơn thanh toán thành công và hợp lệ. `payment_attempt_id` không phải `order_id`; số lần thử thanh toán không phải số giao dịch thành công.

**Bài 14.** Theo policy, O300 có thể **valid as-of 17/11** (`PAID`) nhưng **không valid as-of 20/11** (`REFUNDED`). Hai báo cáo không mâu thuẫn nếu ghi **snapshot, status policy, effective time**, và nói rõ đây là hai định nghĩa as-of khác nhau.

**Bài 15.** Dashboard chỉ lọc event cũ và `order_id` cũ, nên event mới không được đọc dù người dùng checkout thành công. Cần canonical mapping theo (i) **app/schema version và event name**, (ii) **`transaction_id`→canonical_order_id`**, (iii) **semantic stage/trigger**. Cũng cần kiểm tra source owner và khoảng hiệu lực mapping.

**Bài 16.** Với 10.000 valid orders/nhóm và định nghĩa capture hợp lệ, 92,0% so 99,8% là chênh lệch đáng chú ý về đo lường. Có thể **đóng băng quyết định kinh doanh phụ thuộc client purchase events**, ưu tiên ledger/settlement đã kiểm định, báo incident và điều tra SDK/OS/release, data contract, user identity, schema/ingest, maturity, platform và rollback/canary. Dù mẫu lớn hơn toy 4/4–3/5 và ước lượng ít dao động ngẫu nhiên hơn, vẫn **không tự chứng minh nguyên nhân là app update** nếu rollout/segmentation không được kiểm soát.

</details>

## Checklist trước khi tin dashboard sự kiện mua hàng

- [ ] Đã xác định câu hỏi: **event delivery**, **valid orders**, **unique purchasers**, **CVR** hay **doanh thu**.
- [ ] Có data contract rõ cho `purchase`: **trigger, semantic stage, producer, version, owner**.
- [ ] Có `event_id` để dedup retry, có `order_id` canonical để nối giao dịch, và `user_id` được xử lý đúng quyền riêng tư.
- [ ] Có namespace `tenant/market` và quy tắc ngăn join nhầm ID.
- [ ] Ledger bảo đảm **một `order_id`/snapshot**, hoặc có quy tắc dựng snapshot từ state history.
- [ ] Policy valid orders as-of rõ ràng: trạng thái, hủy/hoàn, test orders và cửa sổ.
- [ ] Cohort dựa vào **`order_at`**, với timezone/cửa sổ nhất quán.
- [ ] Event được lọc theo `event_at` phù hợp, và ghi rõ `ingested_at`, watermark, backfill.
- [ ] Những đơn chưa mature được báo riêng, không gắn false missing.
- [ ] Đã kiểm tra raw event rows, duplicate `event_id` và **payload conflict**.
- [ ] Đã kiểm tra nhiều logical events của cùng `order_id` và giữ audit trail.
- [ ] Khi tính capture, đã tạo **cờ một dòng/order**; không dùng `COUNT(*)` trên join một-nhiều.
- [ ] Đã đối soát event với **`order_id+user_id`** (và tenant nếu cần), không chỉ join mơ hồ theo thời gian.
- [ ] Báo **valid orders missing event** theo ID để điều tra và theo từng checkout version.
- [ ] Báo **event on non-valid as-of orders** nhưng không mặc định chúng là lỗi trigger.
- [ ] Báo **orphan events** và xác minh phạm vi trước khi kết luận đơn không tồn tại.
- [ ] Phân biệt **checkout_app_version**, **event_app_version**, **sdk_version** và **schema_version**.
- [ ] Không dùng **phiên bản hiện tại của user** để hồi tố attribution order.
- [ ] Khi event đổi tên/properties, có canonical mapping theo phiên bản và semantic stage.
- [ ] Không cộng `COUNT(DISTINCT order_id)` theo event version nếu một đơn có thể thuộc nhiều event versions.
- [ ] Báo cả **tử số/mẫu số** của capture và `n` trước khi so phiên bản.
- [ ] Không suy ra conversion rate hoặc tác động nhân quả từ **capture rate**.
- [ ] Các metric doanh thu dùng ledger/settlement đúng refund/currency, không raw purchase events.
- [ ] Có gate chất lượng dữ liệu, owner điều tra, release/SDK timeline, late-ingestion monitor và phương án rollback/backfill.
- [ ] Khi nguồn tracking chưa tin cậy, không dùng metric đó để đưa ra quyết định rollout thiếu căn cứ.

## Ghi nhớ

**Sự kiện `purchase` không đồng nghĩa một đơn hợp lệ, và phiên bản phát event không luôn là phiên bản tại checkout.** Trong bộ dữ liệu giả định, có **12 ledger orders** nhưng chỉ **9 đơn hợp lệ** tại snapshot. Client telemetry ghi **15 raw rows**, tương ứng **13 unique event IDs** và **11 unique order IDs**; trong đó có retry, nhiều logical events/đơn, các đơn hủy/hoàn và một orphan. Chỉ **7/9 valid orders** có event matching: **4/4 ở checkout app 1.9.0** và **3/5 ở checkout app 2.0.0**, còn O109/O112 thiếu event. O108 có event khai báo 1.9.0 dù checkout version trong ledger là 2.0.0; vì thế **phải nhóm capture theo phiên bản checkout từ ledger**, không cộng order distinct theo phiên bản event. Kết quả này là **chẩn đoán chất lượng đo lường**, không phải bằng chứng phiên bản mới gây giảm hành vi mua. Trong **DATA_ANALYTICS**, hãy khóa định nghĩa trạng thái as-of, cohort/time window, khóa định danh, event version và grain; dùng **SQL/Python/R** để đối soát order-level, kiểm tra nguyên nhân và chỉ ra **khuyến nghị dựa trên dữ liệu hợp lệ**.




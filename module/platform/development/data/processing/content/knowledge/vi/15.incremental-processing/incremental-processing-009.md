# Phối hợp xử lý trực tiếp với chạy bù mà không ghi đè sai

> **Xử lý tăng dần · DATA_PROCESSING** — Pipeline xử lý dữ liệu thường phải chạy **trực tiếp** (*live/incremental*) để nhận bản ghi mới, trong khi vẫn cần **chạy bù** (*backfill*) để lấp khoảng thời gian thiếu, sửa kết quả hoặc áp dụng thuật toán mới cho dữ liệu cũ. Nếu hai đường xử lý ghi cùng bảng, một bản ghi lịch sử đến sau có thể **ghi đè trạng thái mới hơn**, hoặc kết quả chạy bù có thể thay thế báo cáo đang phục vụ người dùng bằng phiên bản chưa đầy đủ. Bài học này hướng dẫn xác định thứ tự nghiệp vụ, áp dụng ghi có điều kiện, quản lý phiên bản công bố và đối soát để kết hợp live với backfill an toàn. Phạm vi đặt trong module **DATA_PROCESSING**: thiết kế pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections/Stream API, đồng thời hiểu yêu cầu batch, streaming, xử lý phân tán, state, cửa sổ thời gian, backpressure và lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **xử lý trực tiếp**, **chạy bù lịch sử**, **chạy lại sau lỗi (replay)**, **tái tính thuật toán (rebuild)** và **sửa dữ liệu hồi tố**.
2. Giải thích vì sao **thứ tự đến**, `processedAt`, offset hoặc thời điểm hoàn tất job không mặc nhiên thể hiện **phiên bản nghiệp vụ mới nhất**.
3. Thiết kế quy tắc cập nhật có điều kiện theo **khóa thực thể + phiên bản**, xử lý bản gửi lại, bản cũ, bản cùng version nhưng xung đột và sự kiện hủy.
4. Cập nhật kết quả tổng hợp bằng cách **thu hồi đóng góp cũ rồi áp dụng đóng góp mới**, kể cả khi bản ghi chuyển ngày, vùng hoặc trạng thái.
5. Phân biệt **thứ tự phiên bản từng thực thể** với **phiên bản lần chạy/kết quả công bố**; dùng staging và cutover để tránh ghi đè cả một phân vùng bằng dữ liệu chưa đủ.
6. Viết ví dụ Java 17 dùng `Map`, `record`, `BigDecimal`, `Instant` và Stream API để kiểm chứng dữ liệu live và backfill đến xen kẽ.
7. Đề xuất chiến lược checkpoint, idempotent sink, CDC offset, watermark, TTL, backpressure, transaction, canary và rollback cho batch, streaming hoặc hệ thống phân tán.

## 2. Vì sao cần chạy trực tiếp đồng thời với chạy bù?

Giả sử dashboard hiển thị doanh thu theo **ngày kinh doanh và khu vực**. Luồng live nhận cập nhật đơn hàng liên tục. Một tuần sau phát hiện hệ thống thiếu dữ liệu trong một khoảng thời gian vì lỗi đọc file; đội vận hành cho chạy backfill từ kho lịch sử.

Trong khi job backfill đọc lại đơn `O-101` ở phiên bản 1, luồng live đã xử lý phiên bản 2 của chính đơn đó:

| Thứ tự hệ thống nhìn thấy | Nguồn | orderId | orderVersion | Trạng thái | Doanh thu |
|---:|---|---|---:|---|---:|
| 1 | Live | O-101 | 2 | PAID | 120000 VND |
| 2 | Backfill | O-101 | 1 | PAID | 100000 VND |

Nếu dùng `last write wins` chỉ theo **thời điểm ghi đến database**, dòng backfill thứ hai có thể thay `120000` bằng `100000`, dù nó cũ hơn về nghiệp vụ. Dashboard bị lùi trạng thái.

Tình huống nguy hiểm hơn xảy ra khi backfill ghi lại một **bảng tổng hợp**:

- Live đã tính nhóm `2026-11-02 / Nam` là `130000`.
- Một job lịch sử hoàn tất sau đó nhưng chỉ bao phủ một phần đơn hàng và tạo `90000`.
- Job chạy bù dùng lệnh **ghi đè phân vùng** `2026-11-02 / Nam`.
- Dashboard chuyển về `90000` dù không có giao dịch hoàn tiền hay bản sửa thực tế nào.

**Vấn đề cốt lõi:** hai nguồn dữ liệu có thể cùng đúng trong **phạm vi riêng** nhưng một lần ghi sau **không nhất thiết mới hơn hoặc đầy đủ hơn** lần ghi trước.

### 2.1. Các kiểu “chạy lại” cần phân biệt

| Tình huống | Mục đích | Phạm vi nguồn | Rủi ro chính |
|---|---|---|---|
| **Live / incremental** | Áp dụng bản ghi mới và cập nhật | Dòng sự kiện mới | Trùng, đến sai thứ tự, mất offset, ghi một phần |
| **Backfill** | Bù dữ liệu của một khoảng/nhóm bị thiếu | Lịch sử theo phạm vi | Ghi đè mới bằng cũ; dữ liệu chạy bù không đủ |
| **Replay** | Đọc lại bản ghi sau lỗi/checkpoint | Các sự kiện có thể đã xử lý | Áp dụng một tác động lần thứ hai |
| **Rebuild / recompute** | Tính lại state hoặc báo cáo với thuật toán mới | Snapshot/event log đầy đủ trong phạm vi | Trộn kết quả thuộc hai phiên bản thuật toán |
| **Historical correction** | Sửa dữ liệu cũ bị sai | Bản hiệu chỉnh có version/changelog | Không biết cách rút đóng góp cũ |

Một job có thể đồng thời là backfill và rebuild, nhưng **giao thức ghi** vẫn phải xác định rõ: đang **bổ sung bản ghi hiện còn thiếu**, **cập nhật trạng thái của thực thể**, hay **thay thế trọn vẹn một kết quả đã công bố**?

## 3. Ba loại thứ tự không được đánh đồng

Để xử lý đúng cần tách ít nhất ba khái niệm.

### 3.1. Phiên bản nghiệp vụ của thực thể

Ví dụ `(sourceSystem, orderId, orderVersion)`. Nếu nguồn bảo đảm version **tăng đơn điệu theo cùng một đơn** và mỗi version là **ảnh chụp trạng thái đầy đủ**, có thể dùng version để chọn trạng thái hiện hành.

```text
O-101/v1: PAID 100000
O-101/v2: PAID 120000  ← trạng thái hiện hành
O-101/v3: CANCELLED     ← trạng thái mới hơn, rút đóng góp cũ
```

Điều kiện rất quan trọng: `orderVersion` phải được hệ thống nguồn **phát hành đáng tin cậy**. Không thể tự dùng timestamp nhận được hay thứ tự file để thay thế nếu không có hợp đồng tương đương.

### 3.2. Vị trí/tiến độ của nguồn

Ví dụ `(topic, partition, offset)`, CDC log sequence number, token đọc snapshot hoặc vị trí file. Nó mô tả **đã đọc tới đâu** và giúp khôi phục, nhưng không nhất thiết là **phiên bản mới nhất của thực thể** trên nhiều nguồn/partition.

Một bản ghi lịch sử có thể nằm ở một vị trí tải backfill mới hơn nhưng chứa trạng thái nghiệp vụ cũ. Ngược lại, cùng một sự kiện có thể được publish lại ở một offset khác.

### 3.3. Thế hệ chạy và phiên bản công bố

Ví dụ:

- `runId`: định danh một lần chạy backfill.
- `algorithmVersion`: quy tắc tính được sử dụng.
- `reportGeneration` hoặc `snapshotId`: phiên bản kết quả đang được xây dựng.
- `publishedGeneration`: phiên bản mà dashboard được phép đọc.

Một job backfill bắt đầu sau không mặc nhiên chứa dữ liệu mới hơn. Một `reportGeneration` cao hơn cũng không tự chứng minh **đúng hoặc đầy đủ** nếu chưa hoàn tất đối soát.

| Trường | Dùng để quyết định gì? | Không nên dùng để thay cho |
|---|---|---|
| `orderVersion` | Chọn trạng thái hiện hành của cùng đơn | Offset, runId của job |
| `eventId` | Chống xử lý lại cùng một sự kiện logic | Định danh trạng thái hiện hành của đơn |
| `sourcePosition` | Khôi phục từ điểm đọc, đánh dấu phạm vi snapshot | Phiên bản nghiệp vụ xuyên nhiều nguồn |
| `eventTime` | Chọn ngày/cửa sổ nghiệp vụ | Lựa chọn bản ghi thắng khi nguồn không cam kết thứ tự |
| `processedAt` | Theo dõi độ trễ, vận hành | Chọn trạng thái mới hơn |
| `reportGeneration` | Tách bản kết quả và điều phối công bố | Chứng minh phiên bản thực thể nào đúng |

## 4. Hai mô hình dữ liệu cần hai chiến lược khác nhau

### 4.1. State snapshot: mỗi bản là trạng thái đầy đủ

`OrderChanged(orderId, version, status, amount, customerId, occurredAt)` chứa đủ trạng thái của đơn tại version tương ứng.

Khi nhận version mới, hệ thống có thể **thay toàn bộ đóng góp của đơn cũ bằng đóng góp mới**. Với nguồn này, quy tắc giữ version cao nhất theo đơn có thể đúng nếu đáp ứng hợp đồng.

### 4.2. Event ledger: mỗi bản là một biến động

`PaymentCaptured` và `RefundIssued` thường là **hai giao dịch khác nhau**; bản hoàn tiền không nhất thiết “thay thế” bản thanh toán trước.

```text
PaymentCaptured(paymentId=P1, amount=120000)
RefundIssued(refundId=R1, paymentId=P1, amount=20000)
Net = 120000 - 20000 = 100000
```

Không được chọn “sự kiện mới nhất” rồi bỏ `PaymentCaptured`: như thế mất doanh thu gốc. Với event ledger, cần xử lý **mỗi sự kiện nghiệp vụ duy nhất** một lần và áp dụng bút toán bù/thu hồi tương ứng; khi cần trạng thái hiện hành, materialize từ toàn bộ chuỗi sự kiện theo quy tắc của domain.

Bài thực hành Java ở phần sau dùng **state snapshot của đơn hàng có version**. Chính sách đó **không áp dụng mặc định** cho ledger, CDC row-level có before/after không đầy đủ, hoặc nguồn không có version tăng đáng tin cậy.

## 5. Nguyên tắc cốt lõi: không ghi đè bằng thứ tự hoàn thành

### 5.1. Định nghĩa một trạng thái thắng tại cùng khóa

Với mỗi `orderId`:

- **Version mới hơn**: có thể thay trạng thái cũ, sau khi validate đầy đủ.
- **Version thấp hơn**: là bản cũ; không thay trạng thái hiện hành dù đến sau.
- **Cùng version, cùng payload nghiệp vụ**: bản gửi lặp; không tác động thêm.
- **Cùng version, payload khác nhau**: **xung đột**, phải cách ly/chặn công bố; không chọn bản đầu hoặc bản cuối một cách tùy tiện.
- **Cùng eventId, payload khác nhau**: xung đột định danh sự kiện, không được bỏ qua.
- **Bản hủy/tombstone version mới hơn**: phải thu hồi đóng góp cũ, không chỉ xóa record hiện hành rồi quên sửa báo cáo.

Có thể mô tả quy tắc cập nhật trạng thái:

\[
\operatorname{apply}(S_{\text{current}}, e)=
\begin{cases}
e,&\operatorname{version}(e)>\operatorname{version}(S_{\text{current}}),\\
S_{\text{current}},&\operatorname{version}(e)<\operatorname{version}(S_{\text{current}}),\\
S_{\text{current}},&\text{cùng version và nội dung tương đương},\\
\text{CONFLICT},&\text{cùng version và nội dung khác nhau}.
\end{cases}
\]

Đây là quy tắc dành cho **snapshot đầy đủ** với version tuyến tính theo từng thực thể, không phải công thức tổng quát cho mọi event stream.

### 5.2. Ghi có điều kiện ở sink, không chỉ kiểm tra trong RAM

Một worker live và một worker backfill có thể cùng đọc thấy version cũ rồi thực hiện ghi song song. Mệnh đề “nếu version lớn hơn thì ghi” phải được **thực thi nguyên tử tại nơi lưu bền vững** hoặc bởi một giao thức phối hợp tương đương.

Ví dụ minh họa với PostgreSQL:

```sql
INSERT INTO current_order AS cur (
    order_id, order_version, status, amount_vnd, customer_id
)
VALUES (
    :order_id, :order_version, :status, :amount_vnd, :customer_id
)
ON CONFLICT (order_id)
DO UPDATE SET
    order_version = EXCLUDED.order_version,
    status = EXCLUDED.status,
    amount_vnd = EXCLUDED.amount_vnd,
    customer_id = EXCLUDED.customer_id
WHERE cur.order_version < EXCLUDED.order_version
RETURNING order_id, order_version;
```

Lệnh này không cho một bản `v1` ghi đè bản `v2` đã lưu. Nhưng cần lưu ý:

1. **Trường hợp version bằng nhau nhưng payload khác** không được giải quyết bởi câu `WHERE`; cần kiểm tra fingerprint/nội dung và đưa vào luồng xung đột.
2. Giá trị trả về có thể cho biết có insert/update hay không; **không** được coi mọi bản không trả row đều là bản sao y hệt.
3. **Tổng hợp doanh thu cũng phải đồng bộ** với cập nhật `current_order`. Nếu cập nhật trạng thái thành công nhưng không trừ/cộng đóng góp cũ trong bảng tổng hợp, báo cáo vẫn sai.
4. Nếu cần ghi nhiều bảng hoặc phát sự kiện ra broker, phải dùng transaction, outbox, changelog hoặc cơ chế exactly-once trong **phạm vi thực tế được hỗ trợ**.
5. Version tăng chỉ có ích khi mọi writer đều tôn trọng cùng hợp đồng và khóa. Một câu `UPDATE` khác không có điều kiện vẫn có thể phá kết quả.

### 5.3. Khi không có business version đáng tin

Có thể dùng một **sequence/LSN được nguồn cam kết là thứ tự thay đổi của cùng thực thể**, hoặc một bản snapshot có vị trí CDC nhất quán. Nhưng không thể tự suy ra thứ tự nghiệp vụ chỉ từ `eventTime` hoặc `processedAt`:

- Một thiết bị có đồng hồ sai có thể phát eventTime lùi.
- Một tin nhắn bị retry có thể nhận processedAt mới.
- Một backfill file được tạo sau có thể chứa dữ liệu cũ hơn bản live.

Nếu không có bất kỳ trật tự nào đủ tin cậy, phải **phân vùng quyền ghi** theo giai đoạn/snapshot, giữ lịch sử để hòa giải hoặc yêu cầu nguồn bổ sung version; không hứa “tự động chọn đúng bản mới nhất” từ thông tin không có.

## 6. Tính tổng hợp tăng dần: thu hồi cái cũ, thêm cái mới

Trong bài toán báo cáo doanh thu `PAID` theo `(businessDay, region)`, mỗi đơn ở trạng thái hiện hành đóng góp:

```text
Contribution(order) =
  nếu status == PAID và join được region:
       (groupKey=(businessDay, region), count=1, revenue=amount)
  ngược lại:
       không có đóng góp vào báo cáo này
```

Khi một bản `orderVersion` mới được chấp nhận, không nên chỉ `SUM += amount mới`. Phải cập nhật **độ chênh**:

\[
\mathrm{AggregateNew}
=\mathrm{AggregateOld}
-\mathrm{Contribution(OldOrder)}
+\mathrm{Contribution(NewOrder)}.
\]

Ví dụ:

| Biến động hợp lệ | Giá trị cũ | Giá trị mới | Tác động chính xác |
|---|---:|---:|---|
| `O-101` từ v1 sang v2, cùng nhóm | 100000 | 120000 | **+20000**, không +120000 |
| `O-102` từ v1 sang v2, cùng nhóm | 80000 | 90000 | **+10000** |
| `O-103` `PAID` → `CANCELLED` | 50000 | Không còn tính | **−50000**, số đơn giảm 1 |
| Đơn đổi khu vực Bắc → Nam | 70000 ở Bắc | 70000 ở Nam | Bắc **−70000**, Nam **+70000** |
| Đơn đổi ngày do sửa `occurredAt` | 40000 ở ngày A | 40000 ở ngày B | Ngày A **−40000**, ngày B **+40000** |

Các chuyển động giữa nhóm phải cập nhật **cả khóa cũ và khóa mới**. Nếu chỉ ghi thêm vào nhóm mới mà không rút ở nhóm cũ, một đơn bị đếm **hai lần**.

### 6.1. Vì sao `MAX(version)` của nhóm báo cáo không đủ?

`MAX(orderVersion)` trên một nhóm `(day, region)` không thể quyết định toàn bộ kết quả vì **mỗi đơn có dãy version riêng**, và một phiên bản mới có thể chuyển sang nhóm khác. Phải xác định **trạng thái thắng ở mức thực thể** trước, sau đó chiếu đóng góp của các thực thể hiện hành vào nhóm.

### 6.2. Tính toán delta và việc ghi delta là hai chuyện

Hàm thuần túy tính `oldContribution → newContribution` dễ kiểm thử. Nhưng ghi delta vào bảng tổng hợp là **tác dụng phụ**:

- Ghi lại cùng `+20000` sau retry sẽ cộng hai lần nếu không có idempotency.
- Một transaction chỉ cập nhật thực thể nhưng không ghi delta làm số liệu lệch.
- Hai worker cùng cập nhật một `orderId` mà không khóa/điều kiện phiên bản có thể cùng rút một đóng góp cũ.
- Một update chuyển nhóm cần rút ở A và cộng ở B **trong cùng đơn vị commit hợp lệ**, hoặc công bố bản kết quả đã được đối soát từ staging.

Để đơn giản hóa vận hành, có thể tính lại báo cáo từ **bảng current-order chuẩn hóa** theo từng thế hệ snapshot, hoặc dùng **outbox/changelog** để cập nhật các materialized view một cách idempotent. Không có một chiến lược phù hợp mọi khối lượng dữ liệu.

## 7. Mô hình kiến trúc: live và backfill không cạnh tranh quyền công bố

```mermaid
flowchart TB
    L["Luồng live / CDC"] --> N["Validate + normalize<br/>business version + eventId"]
    B["Backfill snapshot / lịch sử"] --> N
    N --> D["Dedup + conflict check<br/>conditional current-state update"]
    D --> C[("Canonical current state<br/>key=orderId, value=version+payload")]
    C --> A["Tạo/điều chỉnh đóng góp<br/>count, revenue theo group"]
    A --> S[("Kết quả đang phục vụ<br/>active generation")]
    B --> X["Rebuild riêng trong staging<br/>snapshot + CDC catch-up"]
    X --> V["Kiểm tra đầy đủ + đối soát<br/>source position / contract version"]
    V --> P{"Được phép công bố?"}
    P -->|Có| G["Atomic switch<br/>published generation"]
    G --> S
    P -->|Không| Q["Giữ staging cách ly<br/>xử lý lỗi và retry"]
```

Sơ đồ mô tả **hai cách dùng backfill**:

- **Bù ở cấp thực thể:** cả live và backfill đi vào một bộ materialization có kiểm tra version và một điểm commit; phiên bản cũ không được thắng.
- **Rebuild báo cáo ở cấp snapshot/thế hệ:** backfill xây **một bộ kết quả riêng**, bắt kịp phần live mới hơn rồi **đổi con trỏ công bố** sau khi đối soát; không ghi đè tùy tiện từng phân vùng của báo cáo hiện hành.

Có thể dùng cả hai trong cùng hệ thống, nhưng phải tránh trộn các bản ghi đang phục vụ người dùng với **trạng thái staging chưa khép kín**.

## 8. Java 17: dữ liệu live và backfill đến xen kẽ

Ví dụ dưới đây cố tình trộn các bản ghi đến từ live và backfill để kiểm chứng rằng **thứ tự đến không làm bản cũ thắng bản mới**.

**Giả định của ví dụ:**

1. Một `Change` biểu thị **ảnh chụp trạng thái đầy đủ** của một đơn ở một `orderVersion`. Version tăng đáng tin cậy **trong từng `orderId`**.
2. `eventId` định danh bản thay đổi logic để xử lý replay; khác `eventId` nhưng cùng `(orderId,version)` và cùng payload nghiệp vụ được coi là bản gửi lặp theo phiên bản.
3. Một phiên bản `CANCELLED` mới **rút** đóng góp `PAID` cũ. Mô hình này không thay thế ledger thanh toán/hoàn tiền phức tạp.
4. `amountVnd` là VND nguyên dương; khu vực được join từ snapshot `customerId → region` một-một theo khách.
5. Ngày báo cáo lấy từ `Instant` bằng `ZoneId.of("Asia/Ho_Chi_Minh")`. Snapshot tham chiếu và quy tắc zone được giữ cố định trong demo.
6. Mọi thao tác ghi trong ví dụ là **trong bộ nhớ một JVM**, được bảo vệ bởi `synchronized`. Đây **không phải bảo đảm transaction bền vững** khi nhiều tiến trình live/backfill cùng ghi database.
7. Khi cùng version nhưng payload khác, chương trình **ném lỗi** để chặn lựa chọn tùy ý; môi trường thực tế nên cách ly cùng các payload xung đột và quy định trạng thái công bố.

### 8.1. Dữ liệu đầu vào và kết quả cần đạt

| Thứ tự nhận | Đường xử lý | eventId | orderId | version | status | amount | Kỳ vọng |
|---:|---|---|---|---:|---|---:|---|
| 1 | Live | E201 | O101 | 2 | PAID | 120000 | Chấp nhận v2 |
| 2 | Live | E202 | O102 | 1 | PAID | 80000 | Chấp nhận v1 |
| 3 | Live | E203 | O103 | 1 | PAID | 50000 | Chấp nhận v1 |
| 4 | Backfill | E101 | O101 | 1 | PAID | 100000 | **STALE**, không thay O101/v2 |
| 5 | Backfill | E202 | O102 | 1 | PAID | 80000 | **REPLAY** theo eventId |
| 6 | Backfill | E104 | O104 | 1 | PAID | 40000 | Chấp nhận đơn còn thiếu |
| 7 | Backfill | E103B | O103 | 1 | PAID | 50000 | **SAME_VERSION**, khác eventId nhưng cùng payload |
| 8 | Live | E204 | O102 | 2 | PAID | 90000 | Thay v1, điều chỉnh +10000 |
| 9 | Live | E205 | O103 | 2 | CANCELLED | 50000 | Rút 50000 khỏi báo cáo |
| 10 | Backfill muộn | E102 | O102 | 1 | PAID | 80000 | **STALE**, không thay O102/v2 |

Kỳ vọng trạng thái cuối:

- `O101/v2`: `PAID 120000`, Bắc, ngày 2026-11-01.
- `O102/v2`: `PAID 90000`, Nam, ngày 2026-11-02.
- `O103/v2`: `CANCELLED`, **không còn đóng góp**.
- `O104/v1`: `PAID 40000`, Nam, ngày 2026-11-02.

Tổng doanh thu hiện hành là **250000 VND** từ **3 đơn `PAID`**, chia hai nhóm.

### 8.2. Chương trình Java 17 hoàn chỉnh

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.*;
import java.util.stream.Collectors;

public class LiveBackfillDemo {
    enum Status { PAID, CANCELLED }
    enum Outcome { APPLIED, STALE, REPLAY, SAME_VERSION }

    record Change(
        String eventId,
        String orderId,
        long orderVersion,
        String customerId,
        Status status,
        BigDecimal amountVnd,
        Instant occurredAt
    ) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long paidOrders, BigDecimal revenue) {}

    static String normalizeId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_ID");
        }
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static Change row(String eventId, String orderId, long version,
                      String customerId, Status status, String vnd,
                      String occurredAt) {
        if (version < 1) {
            throw new IllegalArgumentException("INVALID_VERSION");
        }
        BigDecimal amount = new BigDecimal(vnd.strip())
            .setScale(0, RoundingMode.UNNECESSARY);
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        return new Change(
            normalizeId(eventId), normalizeId(orderId), version,
            normalizeId(customerId), Objects.requireNonNull(status),
            amount, Instant.parse(occurredAt));
    }

    // Hai eventId khác nhau vẫn có thể chứa cùng business version.
    static boolean sameBusiness(Change a, Change b) {
        return a.orderId().equals(b.orderId())
            && a.orderVersion() == b.orderVersion()
            && a.customerId().equals(b.customerId())
            && a.status() == b.status()
            && a.amountVnd().compareTo(b.amountVnd()) == 0
            && a.occurredAt().equals(b.occurredAt());
    }

    static GroupKey groupOf(
        Change order, Map<String, String> regionByCustomer,
        ZoneId zone
    ) {
        String region = regionByCustomer.get(order.customerId());
        if (region == null) {
            throw new IllegalArgumentException(
                "MISSING_REGION: " + order.customerId());
        }
        return new GroupKey(
            order.occurredAt().atZone(zone).toLocalDate(), region);
    }

    static void applyDelta(
        Map<GroupKey, Totals> groups,
        GroupKey key,
        long countDelta,
        BigDecimal revenueDelta
    ) {
        Totals old = groups.getOrDefault(
            key, new Totals(0L, BigDecimal.ZERO));
        long newCount = Math.addExact(old.paidOrders(), countDelta);
        BigDecimal newRevenue = old.revenue().add(revenueDelta);

        if (newCount < 0 || newRevenue.signum() < 0) {
            throw new IllegalStateException("NEGATIVE_AGGREGATE");
        }
        if (newCount == 0) {
            if (newRevenue.signum() != 0) {
                throw new IllegalStateException(
                    "INCONSISTENT_EMPTY_GROUP");
            }
            groups.remove(key);
        } else {
            groups.put(key, new Totals(newCount, newRevenue));
        }
    }

    static final class MaterializedState {
        private final Map<String, String> regions;
        private final ZoneId zone;
        private final Map<String, Change> seenByEvent = new HashMap<>();
        private final Map<String, Change> currentByOrder = new HashMap<>();
        private Map<GroupKey, Totals> aggregates = new HashMap<>();

        MaterializedState(Map<String, String> regions, ZoneId zone) {
            this.regions = Map.copyOf(regions);
            this.zone = Objects.requireNonNull(zone);
        }

        synchronized Outcome accept(Change next) {
            Objects.requireNonNull(next);

            // Cùng eventId phải cùng payload; khác là xung đột nguồn.
            Change seen = seenByEvent.get(next.eventId());
            if (seen != null) {
                if (!seen.equals(next)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID: " + next.eventId());
                }
                return Outcome.REPLAY;
            }

            Change old = currentByOrder.get(next.orderId());

            if (old != null && next.orderVersion()
                    < old.orderVersion()) {
                seenByEvent.put(next.eventId(), next);
                return Outcome.STALE;
            }

            if (old != null && next.orderVersion()
                    == old.orderVersion()) {
                if (!sameBusiness(old, next)) {
                    throw new IllegalStateException(
                        "CONFLICTING_BUSINESS_VERSION: "
                        + next.orderId() + "/" + next.orderVersion());
                }
                seenByEvent.put(next.eventId(), next);
                return Outcome.SAME_VERSION;
            }

            // Chuẩn bị bản cập nhật nhóm riêng trước khi commit
            // (synchronized chỉ bảo vệ ví dụ trong một JVM).
            Map<GroupKey, Totals> draft =
                new HashMap<>(aggregates);

            if (old != null && old.status() == Status.PAID) {
                applyDelta(draft, groupOf(old, regions, zone), -1L,
                    old.amountVnd().negate());
            }
            if (next.status() == Status.PAID) {
                applyDelta(draft, groupOf(next, regions, zone), 1L,
                    next.amountVnd());
            }

            currentByOrder.put(next.orderId(), next);
            aggregates = draft;
            seenByEvent.put(next.eventId(), next);
            return Outcome.APPLIED;
        }

        synchronized Map<GroupKey, Totals> snapshotTotals() {
            return Map.copyOf(aggregates);
        }

        synchronized List<Change> snapshotOrders() {
            return List.copyOf(currentByOrder.values());
        }

        synchronized int seenEventCount() {
            return seenByEvent.size();
        }
    }

    // Tính lại độc lập từ trạng thái hiện hành để đối soát delta.
    static Map<GroupKey, Totals> recompute(
        List<Change> current, Map<String, String> regions,
        ZoneId zone
    ) {
        return current.stream()
            .filter(c -> c.status() == Status.PAID)
            .collect(Collectors.toMap(
                c -> groupOf(c, regions, zone),
                c -> new Totals(1L, c.amountVnd()),
                (a, b) -> new Totals(
                    Math.addExact(a.paidOrders(), b.paidOrders()),
                    a.revenue().add(b.revenue()))
            ));
    }

    public static void main(String[] args) {
        Map<String, String> regions =
            Map.of("C01", "Bắc", "C02", "Nam");
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

        // Một chuỗi nhận xen kẽ LIVE / BACKFILL / LIVE / BACKFILL.
        List<Change> incoming = List.of(
            // Live: có thể đi trước dữ liệu lịch sử.
            row("E201", "O101", 2, "C01", Status.PAID,
                "120000", "2026-11-01T16:50:00Z"),
            row("E202", "O102", 1, "C02", Status.PAID,
                "80000", "2026-11-01T17:10:00Z"),
            row("E203", "O103", 1, "C01", Status.PAID,
                "50000", "2026-11-01T17:30:00Z"),

            // Backfill: hai bản lặp/cũ và một đơn còn thiếu.
            row("E101", "O101", 1, "C01", Status.PAID,
                "100000", "2026-11-01T16:50:00Z"),
            row("E202", "O102", 1, "C02", Status.PAID,
                "80000", "2026-11-01T17:10:00Z"),
            row("E104", "O104", 1, "C02", Status.PAID,
                "40000", "2026-11-01T18:00:00Z"),
            row("E103B", "O103", 1, "C01", Status.PAID,
                "50000", "2026-11-01T17:30:00Z"),

            // Live: cập nhật và hủy phải sửa đóng góp cũ.
            row("E204", "O102", 2, "C02", Status.PAID,
                "90000", "2026-11-01T17:10:00Z"),
            row("E205", "O103", 2, "C01", Status.CANCELLED,
                "50000", "2026-11-01T17:30:00Z"),

            // Backfill muộn: không được ghi đè O102/v2.
            row("E102", "O102", 1, "C02", Status.PAID,
                "80000", "2026-11-01T17:10:00Z")
        );

        MaterializedState state = new MaterializedState(regions, zone);
        EnumMap<Outcome, Long> counters =
            new EnumMap<>(Outcome.class);
        for (Outcome outcome : Outcome.values()) {
            counters.put(outcome, 0L);
        }

        for (Change change : incoming) {
            Outcome outcome = state.accept(change);
            counters.merge(outcome, 1L, Long::sum);
        }

        List<Change> current = state.snapshotOrders();
        Map<GroupKey, Totals> report = state.snapshotTotals();
        Map<GroupKey, Totals> rebuilt =
            recompute(current, regions, zone);

        if (!report.equals(rebuilt)) {
            throw new AssertionError(
                "Incremental totals differ from full recompute");
        }

        long paid = current.stream()
            .filter(c -> c.status() == Status.PAID).count();
        BigDecimal revenue = report.values().stream()
            .map(Totals::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "input=%d applied=%d stale=%d replay=%d sameVersion=%d%n",
            incoming.size(),
            counters.get(Outcome.APPLIED),
            counters.get(Outcome.STALE),
            counters.get(Outcome.REPLAY),
            counters.get(Outcome.SAME_VERSION));

        System.out.printf(
            "currentOrders=%d paid=%d cancelled=%d " +
            "seenEventIds=%d groups=%d revenue=%s%n",
            current.size(), paid, current.size() - paid,
            state.seenEventCount(), report.size(),
            revenue.toPlainString());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> entry) ->
                    entry.getKey().day())
                .thenComparing(entry -> entry.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | orders=%d | revenue=%s%n",
                entry.getKey().day(), entry.getKey().region(),
                entry.getValue().paidOrders(),
                entry.getValue().revenue().toPlainString()));

        System.out.println(
            "RECOMPUTE_EQUALS_INCREMENTAL="
            + report.equals(rebuilt));
    }
}
```

### 8.3. Kết quả dự kiến

```text
input=10 applied=6 stale=2 replay=1 sameVersion=1
currentOrders=4 paid=3 cancelled=1 seenEventIds=9 groups=2 revenue=250000
2026-11-01 | Bắc | orders=1 | revenue=120000
2026-11-02 | Nam | orders=2 | revenue=130000
RECOMPUTE_EQUALS_INCREMENTAL=true
```

### 8.4. Vì sao kết quả này đúng?

- `O101/v2` đã đến trước, nên `O101/v1` từ backfill bị nhận diện là **STALE**, không làm giảm `120000` xuống `100000`.
- `E202` đến lại với cùng payload: **REPLAY**; không cộng `80000` thêm lần nữa.
- `O104/v1` chưa có trong trạng thái hiện hành, nên bản lịch sử đúng là **một thiếu sót cần bù**; tổng tăng `40000`.
- `E103B` là eventId khác nhưng cùng phiên bản và nội dung của `O103/v1`: **SAME_VERSION**, không phải một đơn mới.
- `O102/v2` thay `O102/v1`: cộng **chênh lệch `10000`**, không cộng lại toàn bộ `90000`.
- `O103/v2` có `CANCELLED`: rút `50000` khỏi nhóm ngày 02/11, Bắc; nhóm này không còn đơn nào nên biến mất.
- Bản `O102/v1` đến rất muộn vẫn là **STALE**, dù `eventId` mới.
- Bốn đơn hiện hành gồm ba đơn đã thanh toán và một đơn đã hủy. Tổng doanh thu chỉ tính ba đơn `PAID`.

### 8.5. Đối soát phân loại đầu vào và kết quả

```text
input = applied + stale + replay + sameVersion
      = 6 + 2 + 1 + 1
      = 10

seenEventIds = input - replay
             = 10 - 1 = 9

currentOrders = 4
paidOrders = 3
cancelledOrders = 1

SUM(report.paidOrders) = 1 + 2 = 3
SUM(report.revenue) = 120000 + 130000 = 250000

Full recompute từ snapshot current-order
= incremental report sau mọi update
= 250000 VND
```

Đây là **đối soát logic trên dữ liệu mẫu**, không phải chứng minh rằng mọi transaction/sink ngoài JVM đều an toàn. Hàm `recompute` tính lại từ cùng bản đồ trạng thái hiện hành để kiểm tra phép cộng/trừ đóng góp; nếu **bản đồ trạng thái hiện hành đã sai từ nguồn**, hai kết quả vẫn có thể cùng sai. Muốn kiểm tra end-to-end cần đối chiếu với snapshot/changelog của nguồn và vị trí tiến độ đã chốt.

### 8.6. Những giới hạn phải nêu rõ trước khi đưa vào production

- `MaterializedState.accept` dùng `synchronized` và map bộ nhớ. Nó **không giải quyết giao dịch phân tán**, khởi động lại tiến trình, checkpoint, hoặc hai worker trên hai máy cùng ghi sink.
- Ví dụ chỉ lưu fingerprint theo **eventId đã nhìn thấy**, không lưu payload của **mọi phiên bản cũ** theo business key. Một bản cũ `v1` bị bỏ sau khi `v2` thắng có thể chưa được kiểm chứng xung đột giữa mọi payload cùng `v1`. Nếu nghiệp vụ yêu cầu kiểm toán đó, cần state/version-history hoặc luồng đối chiếu lịch sử riêng.
- Code giả định `Change` được tạo từ hàm `row` với ID, tiền và thời gian hợp lệ; khi nhận dữ liệu ngoài thực tế, phải chuẩn hóa và validate toàn bộ trước.
- Trường `regionByCustomer` là snapshot ổn định. Nếu vùng khách hàng thay đổi hồi tố, phải version hóa bảng tham chiếu và **tính lại đóng góp phụ thuộc join** bằng đúng phiên bản.
- Bản `CANCELLED` trong ví dụ dùng ảnh chụp trạng thái đầy đủ; refund theo ledger cần mô hình riêng. Đừng lấy demo làm bộ xử lý tài chính có đủ sổ cái.
- `seenByEvent` tăng theo số ID; trong streaming cần TTL và state backend với chính sách replay rõ. TTL quá ngắn có thể khiến bản lặp đến muộn được coi là mới.
- Trong hệ thống thật, cập nhật `currentByOrder`, bộ tổng, chỉ mục dedup và tiến độ nguồn phải được **commit/khôi phục nhất quán**. Một phép so sánh version ở lớp ứng dụng nhưng ghi không có CAS/transaction vẫn có race.
- Khi hai bản cùng version khác nội dung, demo dừng bằng exception; production cần lưu payload, reason code, nguồn, vị trí và quyết định có chặn công bố hay cách ly phạm vi bị ảnh hưởng.

## 9. Khi backfill thay cả bảng báo cáo: staging và cutover

Một backfill lớn có thể **tính lại toàn bộ phân vùng/ngày** thay vì cập nhật từng đơn. Lúc này chỉ bảo vệ `orderVersion` ở bảng thực thể là **chưa đủ**: một job báo cáo cũ vẫn có thể ghi đè `report_generation` đang phục vụ.

Đề xuất giao thức tổng quát:

```mermaid
flowchart LR
    H["Chốt snapshot nhất quán<br/>và CDC position H"] --> B["Backfill snapshot tới H<br/>vào staging generation G2"]
    B --> C["Replay/catch-up CDC sau H<br/>theo version/idempotency"]
    C --> V["Đối soát phạm vi + số liệu<br/>và chứng minh không có gap"]
    V --> G{"Cắt chuyển an toàn?"}
    G -->|Không| X["Giữ G1 đang phục vụ<br/>tiếp tục catch-up / sửa lỗi"]
    G -->|Có| P["Atomic pointer switch<br/>published G1 → G2"]
    P --> L["Chỉ writer được cấp quyền<br/>tiếp tục G2"]
```

### 9.1. Bước 1: chốt snapshot và mốc tiến độ

Một **mốc high-water mark** `H` nên được tạo từ cơ chế snapshot + CDC có tính nhất quán đã được nguồn hỗ trợ. Ý nghĩa: `snapshot(H)` chứa trạng thái nguồn tới mốc `H`, còn log thay đổi sau `H` có thể phát lại để bắt kịp.

Để đúng cần biết:

- `H` thuộc **nguồn nào, partition nào**, là scalar hay vector vị trí?
- Snapshot các bảng đơn và tham chiếu có **nhất quán về mặt giao dịch** hay không?
- Có thay đổi nào nằm giữa lúc bắt đầu snapshot và lúc chốt `H` mà không nằm trong cả snapshot lẫn CDC không?
- Log CDC sau `H` có được giữ đủ lâu trong suốt quá trình backfill không?

Không được tự chọn “thời điểm job bắt đầu” làm mốc rồi giả định đã có một snapshot nhất quán. Với nhiều partition, nhiều database hoặc không có CDC đáng tin, cần một giao thức khác như barrier có nguồn cấp quyền, snapshot isolation hay reconciliation.

### 9.2. Bước 2: xây dựng trong namespace riêng

V2/staging nên ghi vào:

```text
report_generation = G2
status = BUILDING
source_snapshot = H
algorithm_version = v2
scope = các ngày/khu vực cần tái tính
```

Dashboard vẫn đọc `G1` đang được công bố. **Không cho G2 overwrite từng dòng của G1** khi đang xử lý.

Backfill phải gắn dấu hiệu **phạm vi hoàn chỉnh**, ví dụ đầy đủ các partition, ngày, vùng và bảng tham chiếu theo hợp đồng. Một job báo cáo được sinh thành công nhưng thiếu 30% file vẫn là **BUILDING/FAILED**, không phải dữ liệu có thể thay thế.

### 9.3. Bước 3: bắt kịp phần live sau snapshot

Sau khi tính snapshot tới `H`, đọc các thay đổi từ `H` về sau và áp dụng vào G2 bằng cùng quy tắc dedup, version, update/retraction. Nếu một sự kiện vừa xuất hiện ở snapshot vừa xuất hiện trong phần CDC chồng lấn, khóa ổn định phải giúp **không cộng hai lần**.

Trong thời gian này, G1 vẫn có thể tiếp tục nhận live để giữ dashboard hoạt động. G2 phải **đuổi kịp một mốc xác định** mà hệ thống có thể chứng minh, hoặc dùng giao thức dual-write/barrier để không bỏ sót dữ liệu trong khoảng cutover.

### 9.4. Bước 4: đối soát và đổi thế hệ công bố nguyên tử

Chỉ đổi `publishedGeneration=G1` sang `G2` khi:

1. Phạm vi staging được đánh dấu đầy đủ.
2. Log nguồn tới mốc cutover đã được bắt kịp, không có khoảng trống.
3. Bản ghi sai/trùng/xung đột được xử lý theo chính sách.
4. Tổng đếm và tiền theo khóa đã đối soát hoặc có **giải thích được phê duyệt** vì thuật toán thay đổi.
5. Sink/reader hỗ trợ chuyển toàn bộ người đọc từ G1 sang G2 một cách nhất quán.

Một cách tổng quát là dùng **con trỏ thế hệ**:

```text
report_pointer:
  metric="daily_paid_revenue"
  publishedGeneration="G1"

candidate:
  generation="G2"
  state="READY"
  sourcePosition=H2
  contractVersion="revenue-v2"

Cutover:
  CAS(publishedGeneration == "G1", set to "G2")
```

Sau đó **reader chỉ đọc một generation**, không tự UNION các bản còn lẫn giữa G1 và G2. Việc thực hiện CAS, transaction và phân quyền writer phải dựa vào hệ lưu trữ thực tế; đoạn trên là **giao thức khái niệm**, không phải lệnh chạy được trên mọi database.

### 9.5. Chặn writer cũ sau cutover (*fencing*)

Một worker backfill hoặc live cũ có thể vẫn đang chạy sau khi `G2` đã công bố. Nếu nó còn quyền cập nhật cùng bảng/con trỏ, nó có thể gây **ghi đè ngược**.

Có thể dùng:

- **Fencing token / writer epoch** tăng đơn điệu: sink từ chối ghi của worker mang epoch đã hết hiệu lực.
- **Quyền ghi theo generation:** worker G1 chỉ được ghi G1, không thể ghi G2.
- **CAS với `expectedGeneration`**: thay con trỏ chỉ khi đang ở generation dự kiến.
- **Lease kết hợp kiểm tra token tại sink:** không chỉ kiểm tra lease trong bộ nhớ worker.

**Chỉ dừng worker cũ bằng tín hiệu** chưa đủ để chống một yêu cầu ghi đã gửi trước nhưng đến database muộn. Sink phải thực thi điều kiện.

## 10. Ví dụ timeline của lỗi ghi đè theo thế hệ

```text
T0: G1 (live) đang phục vụ doanh thu ngày 02/11 = 90000.
T1: Backfill B bắt đầu tính lại ngày 02/11 từ snapshot chưa có O104.
T2: Live nhận O104=40000; G1 tăng thành 130000.
T3: Backfill B hoàn tất kết quả 90000 và overwrite trực tiếp
    bảng báo cáo đang phục vụ.
    → SAI: dashboard quay về 90000.

Phương án an toàn:
T1: B chỉ ghi staging G2=90000.
T2: Live ghi G1=130000 và CDC ghi nhận O104.
T3: G2 replay/catch-up O104 → 130000.
T4: Đối soát G2 đầy đủ và tới cùng source position cần thiết.
T5: Chuyển publishedGeneration G1→G2 nguyên tử.
    → ĐÚNG: người dùng thấy 130000, không thấy trạng thái 90000 dở dang.
```

Nếu G2 đổi thuật toán tính thuế, giá trị kết quả có thể **khác 130000 một cách hợp lệ**. Khi đó không nên so đơn thuần `G1 == G2`; cần đối soát trên **định nghĩa chỉ số V2**, đầu vào và các thành phần giải thích chênh lệch.

## 11. Khi nào cần delta, khi nào cần rebuild?

| Nhu cầu | Cách phù hợp | Điều kiện |
|---|---|---|
| Bù thiếu vài đơn có business version | Conditional upsert theo đơn + update đóng góp | Có khóa/version, biết old/new contribution |
| Nhận lại thông điệp sau crash | Idempotent event processing | Có eventId/idempotency key và state/commit nhất quán |
| Sửa amount/status/region của đơn | Retract old + add new | Có trạng thái cũ hoặc ledger đủ để tính delta |
| Thêm nhóm báo cáo mới từ thuộc tính lịch sử | Rebuild từ raw/validated detail | Raw còn đủ trường, đúng version |
| Đổi cách chuẩn hóa khóa hoặc timezone | Thường rebuild hoặc migration có chứng minh | State cũ có đủ thông tin để tái nhóm hay không |
| Tính lại toàn bộ ngày sau lỗi pipeline | Staging generation + catch-up + cutover | Có snapshot/CDC và không có gap |
| Thay `SUM/COUNT` bằng median chính xác | Rebuild hoặc giữ cấu trúc state giàu hơn | Sum/count cũ không chứa phân phối |
| Chạy bù nhưng không có source order/version | Cách ly theo kỳ hoặc giải quyết nguồn | Không thể chọn bản thắng chỉ nhờ thời điểm đến |

Đặc biệt, **đổi thuật toán** là một trường hợp khác với **cùng thuật toán nhưng thiếu dữ liệu**. Việc so version từng đơn bảo vệ against stale record, nhưng không bảo đảm rằng hai dòng báo cáo có **cùng ý nghĩa kinh doanh**. Không nên gộp kết quả `algorithmVersion=v1` và `v2` trong cùng một nhóm nếu không có quy tắc chuyển đổi.

## 12. Streaming: event time, cửa sổ và bản ghi hồi tố

Trong streaming, xử lý trực tiếp có thể tạo state `(region, windowStart)`, còn backfill có thể mang các sự kiện thuộc **cửa sổ đã đóng**.

### 12.1. Xác định thời gian nào là thời gian nghiệp vụ

- **Event time (`occurredAt`):** khi giao dịch xảy ra, dùng để nhóm theo ngày/cửa sổ nếu báo cáo yêu cầu.
- **Ingestion time (`receivedAt`):** lúc hệ thống nhận thông điệp.
- **Processing time (`processedAt`):** lúc job đang xử lý; backfill cũ chạy hôm nay sẽ có processing time hôm nay.

Nếu backfill dùng `processedAt` để xác định ngày bán, các giao dịch của tuần trước có thể bị ghi thành doanh thu hôm nay. Vì vậy cần giữ **event time gốc** và quy tắc `ZoneId` khi tái xử lý.

### 12.2. Watermark không quyết định “phiên bản thắng”

**Watermark** giúp quản lý mức tiến triển ước tính của event time và thời điểm đóng/công bố cửa sổ. Nó **không** thay thế business version, eventId hoặc source sequence.

Một bản `O101/v1` đến sau watermark của cửa sổ không vì thế trở thành bản mới hơn `O101/v2`. Ngược lại, một **bản hiệu chỉnh v3** có event time rất cũ có thể vẫn là cập nhật nghiệp vụ mới nhất và cần chính sách báo cáo hồi tố.

Khi chạy bù sự kiện đã quá hạn của live engine:

- Có thể **tái tính phân vùng lịch sử bằng một generation mới**.
- Hoặc phát **correction/upsert/retraction** nếu state và sink hỗ trợ.
- Nếu đã xóa state sau TTL, không được giả định có thể trừ đóng góp cũ mà không có dữ liệu nguồn hoặc bảng chi tiết.
- Nếu chính sách không cho sửa kỳ đã chốt, phải ghi rõ **khóa kỳ kế toán và cơ chế điều chỉnh sau chốt**, thay vì lặng lẽ sửa báo cáo cũ.

### 12.3. State TTL, replay và hủy giao dịch

TTL của dedup state và state tổng hợp phải liên hệ với:

- Độ trễ tối đa của nguồn.
- Thời gian có thể chạy backfill/replay.
- Thời gian cho phép sửa các cửa sổ đã công bố.
- Khả năng đọc lại dữ liệu từ broker/file/object storage.
- Nghĩa vụ giữ chứng cứ và giới hạn lưu trữ.

Một `Set<eventId>` chỉ lưu 24 giờ sẽ không bảo đảm chống lặp một sự kiện được backfill sau 30 ngày. Có thể cần giữ **ràng buộc duy nhất bền vững ở sink**, bảng current-state theo version hoặc tái dựng theo generation.

## 13. Xử lý phân tán và đua ghi (*race condition*)

### 13.1. Cùng khóa phải có một quy tắc commit

Nếu live worker A và backfill worker B cùng sửa `O101`:

```text
A đọc state O101/v1
B đọc state O101/v1
A chuẩn bị cập nhật O101/v2
B chuẩn bị ghi O101/v1 từ backfill
```

Nếu cả hai ghi không điều kiện, B có thể thắng cuối cùng. Ngay cả khi A đã kiểm tra `v2>v1` trong RAM, B có thể cập nhật sau.

Giải pháp cần thực thi tại storage/processor có tính nhất quán:

- Partition/cấp quyền theo `orderId` và xử lý tuần tự ở một chủ sở hữu có checkpoint.
- Hoặc **CAS/conditional update/transaction** theo `orderVersion` tại sink.
- Hoặc dựng generation độc lập rồi công bố bằng barrier và fencing.
- Với các bảng tổng hợp, phải bảo đảm tính **atomicity của việc rút/ghi đóng góp** hoặc khả năng tái tính idempotent.

### 13.2. Fan-out, skew và backpressure

Một bản thay đổi có thể chuyển nhóm hoặc kích hoạt join nhiều nguồn. Backfill hàng triệu bản cùng lúc với live có thể làm:

- Hàng đợi tăng mạnh, consumer lag lớn và watermark tiến chậm.
- State store tăng kích thước, checkpoint lâu hoặc bị timeout.
- Một khóa nóng nhận quá nhiều cập nhật và gây contention.
- Sink quá tải bởi các lần `UPSERT`/delta.
- Cache tham chiếu bị làm mới không nhất quán giữa hai job.

Giới hạn **tốc độ backfill** theo khả năng phần còn lại của hệ thống; ưu tiên không làm nghẽn luồng live nếu SLA yêu cầu. Theo dõi queue lag, throughput, p95/p99 processing latency, checkpoint duration, state size, retry rate, sink conflicts và thời gian catch-up. **Không sửa event time thành processing time** chỉ để tránh sự kiện muộn hoặc giảm state.

### 13.3. Đừng dùng `parallelStream()` để thay hệ thống điều phối

`parallelStream()` trong Java chạy đa luồng **trong một JVM**. Nó không tự tạo ràng buộc version ở database, checkpoint bền vững, watermark hay điều phối tiến độ nguồn. Nếu dùng shared `HashMap` từ nhiều lambda, cần tránh race hoặc dùng collector phù hợp; chính sách nghiệp vụ về phiên bản và công bố vẫn phải được thiết kế riêng.

## 14. Xử lý lỗi: không để bản sai phá trạng thái hiện hành

Một pipeline đúng cần phân loại rõ:

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| **Invalid input** | Amount không phải số, thiếu orderId | Cách ly cùng lý do; không sửa state |
| **Replay cùng sự kiện** | Cùng eventId, cùng payload | Không áp dụng delta lần nữa |
| **Stale version** | O101/v1 đến sau O101/v2 | Ghi nhận stale; không làm giảm version hiện hành |
| **Same business version** | Khác eventId, cùng version và payload | Không cộng lại; lưu bằng chứng giao lại |
| **Conflict** | Cùng orderId/version nhưng tiền khác | Chặn hoặc cách ly; không chọn tùy tiện |
| **Missing reference** | Customer C99 không có vùng | Không gán bừa; chờ/báo unmatched theo hợp đồng |
| **I/O transient** | Timeout, mất kết nối sink | Retry có giới hạn, idempotency, backoff |
| **Partial commit** | Current order đã ghi nhưng aggregate chưa cập nhật | Transaction/outbox/reconcile/rebuild theo hợp đồng |
| **Incomplete backfill** | Thiếu partition, file hoặc CDC gap | Giữ staging, không publish |
| **Stale writer** | Job G1 còn ghi sau cutover G2 | Fencing token, quyền ghi và CAS thế hệ |

Không nên dùng một ngoại lệ chung `catch (Exception) { return false; }` khiến hệ thống không biết bản ghi bị loại vì lỗi dữ liệu hay lỗi hạ tầng. Điều này làm mất khả năng đối soát và có thể khiến backfill được đánh dấu “hoàn thành” dù thiếu nhiều phần tử.

## 15. Kiểm chứng sự nhất quán trước khi công bố

### 15.1. Đối soát trạng thái hiện hành với báo cáo

Các bất biến quan trọng:

\[
\mathrm{Aggregate}(g)
= \sum_{\substack{o \in \mathrm{CurrentOrders}\\
\mathrm{status}(o)=\mathrm{PAID},\;\mathrm{group}(o)=g}}
(\mathrm{count}=1,\mathrm{amount}(o)).
\]

Nói bằng lời: mỗi đơn **hiện hành** `PAID` có đúng **một đóng góp** vào đúng một nhóm, nếu hợp đồng join và group có tính duy nhất.

Trong ví dụ Java:

```text
10 lần nhận
= 6 bản được áp dụng
+ 2 bản stale
+ 1 bản replay
+ 1 bản trùng business version

4 đơn hiện hành
= 3 PAID + 1 CANCELLED

Báo cáo sau mọi sự kiện:
Bắc / 01-11 = 120000
Nam / 02-11 = 90000 + 40000 = 130000

Tổng = 250000
```

Nếu report có doanh thu `330000`, rất có thể `O102/v1` chưa được rút `80000` trước khi cộng `O102/v2`. Nếu là `300000`, có thể `O103/v2 CANCELLED` chưa rút `50000`. Những chênh lệch có dạng cụ thể rất hữu ích để khoanh vùng lỗi.

### 15.2. Bộ chỉ số vận hành

| Chỉ số | Ý nghĩa |
|---|---|
| `live_input_count`, `backfill_input_count` | Biết nguồn đóng góp từng tập |
| `applied_count`, `stale_count`, `replay_count`, `same_version_count` | Giải thích lý do bản ghi không đổi state |
| `conflict_count`, `invalid_count`, `unmatched_count` | Chất lượng dữ liệu và mức phải điều tra |
| `current_order_count`, `paid_order_count` | State hiện hành theo khóa nghiệp vụ |
| `aggregate_count`, `aggregate_amount` | Kiểm tra delta và kết quả group |
| `source_checkpoint/position` | Chứng minh tiến độ đọc, catch-up |
| `backfill_scope_complete`, `staging_ready` | Chứng minh generation đủ điều kiện công bố |
| `published_generation`, `writer_epoch` | Chặn worker cũ ghi đè |
| `watermark_lag`, `consumer_lag`, `state_size` | Theo dõi xử lý trễ và tài nguyên |
| `sink_write_conflict`, `retry_count`, `checkpoint_failure` | Nhận diện lỗi transaction/idempotency |

Cần theo dõi **theo từng group key** và theo nguồn/partition, không chỉ cộng số toàn cục; sai lệch giữa hai vùng có thể bù trừ nhau khiến tổng tiền đúng nhưng phân nhóm sai.

### 15.3. Các kiểm thử tối thiểu

1. **Backfill cũ đến sau live mới:** `O101/v2` phải thắng `O101/v1` bất kể thứ tự nhận.
2. **Bản gửi lại cùng eventId:** không tạo delta lần thứ hai.
3. **Cùng version nhưng payload khác:** phát hiện `CONFLICTING_BUSINESS_VERSION`, không im lặng chọn một bản.
4. **Cùng eventId nhưng payload khác:** phát hiện `CONFLICTING_EVENT_ID`.
5. **Một version mới sửa amount:** tổng chỉ đổi theo **số chênh lệch**.
6. **Một version mới đổi nhóm ngày/vùng:** nhóm cũ giảm, nhóm mới tăng, số đơn toàn cục giữ nguyên.
7. **Hủy đơn:** rút đóng góp cấp nhóm; nhóm trống được xử lý đúng.
8. **Một đơn chưa có trong live nhưng có trong backfill:** được bổ sung đúng một lần.
9. **Sự kiện muộn sau TTL:** hệ thống thực hiện chính sách đã công bố, không mặc nhiên chống trùng vĩnh viễn.
10. **Crash giữa cập nhật current và aggregate:** hệ thống có cơ chế transaction/replay hoặc đối soát để không lệch.
11. **Backfill snapshot thiếu partition:** G2 vẫn `BUILDING/FAILED`, không được công bố.
12. **G1 ghi muộn sau cutover:** sink từ chối bằng fencing/epoch.
13. **V1/V2 khác thuật toán:** chênh lệch được giải thích theo phiên bản chỉ số, không trộn hai kết quả.
14. **Replay sau restore:** kết quả cuối trùng với rebuild từ cùng nguồn/phiên bản, không tăng tiền do gửi lặp.

## 16. Các sai lầm thường gặp

- **“Ghi sau là mới hơn”**: sai khi backfill mang phiên bản cũ.
- **“Job backfill chạy sau nên kết quả đầy đủ hơn”**: nó có thể chỉ đọc một phần snapshot.
- **“Có `eventTime` là đủ chọn bản mới”**: event time không bảo đảm thứ tự sửa trạng thái nghiệp vụ.
- **“Có offset lớn hơn là orderVersion lớn hơn”**: offset là vị trí đọc, không mặc nhiên là version thực thể.
- **“Chỉ cần `DISTINCT`”**: không xử lý cập nhật, hủy hay phiên bản cùng ID xung đột.
- **“Ghi bản mới thì cứ cộng amount mới”**: chưa rút phần đóng góp cũ.
- **“Đổi vùng chỉ sửa trường customer”**: phải di chuyển đóng góp từ nhóm cũ sang nhóm mới.
- **“Có CAS ở bảng order là aggregate chắc chắn đúng”**: cần đồng bộ cả delta/report sink.
- **“Mọi sự kiện đều là snapshot đầy đủ”**: ledger/refund không thể chọn max version thay cho bút toán.
- **“Backfill overwrite phân vùng là an toàn”**: không đúng nếu phân vùng chưa đủ live catch-up và chưa được công bố có kiểm soát.
- **“Có checkpoint là không thể ghi hai lần”**: bảo đảm phụ thuộc sự phối hợp source, state và sink.
- **“Đổi reportGeneration tự động làm dữ liệu đúng”**: generation chỉ là ranh giới; vẫn cần đối soát.
- **“Dừng worker G1 là đủ”**: request ghi đã gửi từ G1 vẫn có thể đến muộn, cần fencing tại sink.
- **“Chỉ kiểm tra tổng toàn cục”**: có thể bỏ sót sai lệch ngày/vùng và các phiên bản.
- **“Chạy bù nhanh nhất có thể”**: có thể khiến live nghẽn và state/checkpoint quá tải.

## 17. Bài tập tự luyện

1. Live xử lý `O101/v5` trước, backfill gửi `O101/v4` sau. Nếu cả hai dùng `UPSERT` không điều kiện, kết quả nào có thể xuất hiện? Viết điều kiện ghi đúng.
2. Hai bản cùng `(orderId,version)` có amount lần lượt `100000` và `110000`. Vì sao không được chọn bản có `processedAt` mới hơn nếu nguồn không có quy tắc đó?
3. `O102` từ `PAID 80000` sang `PAID 90000`. Hãy tính delta chính xác và giải thích vì sao cộng cả `90000` lần nữa là sai.
4. `O103` chuyển `PAID` sang `CANCELLED` sau khi ngày báo cáo đã được chốt. Đề xuất hai chính sách: **sửa báo cáo cũ** hoặc **bút toán điều chỉnh kỳ mới**.
5. Một đơn đổi customerId dẫn đến đổi region. Viết công thức cập nhật hai nhóm theo `oldContribution` và `newContribution`.
6. Cùng `eventId` được publish ở hai offset khác nhau. Có thể dùng offset để dedup theo nghiệp vụ không? Vì sao?
7. Backfill xây snapshot tới `H` nhưng CDC chỉ đọc từ `H+10`. Mười vị trí bị thiếu gây hậu quả gì? Làm sao chứng minh không có gap?
8. Live đã ghi báo cáo `130000`, staging backfill chỉ có `90000`. Bạn sẽ kiểm tra những điều kiện nào trước khi đổi `publishedGeneration`?
9. Một worker G1 còn gửi lệnh ghi sau khi G2 đã được công bố. Thiết kế fencing token hoặc `expectedGeneration` tại sink.
10. Một state chỉ lưu `SUM/COUNT` mà thuật toán mới cần phân bổ theo `currency`. Có thể chia state cũ theo đồng tiền bằng cách đổi khóa không? Cần nguồn nào?
11. Đề xuất bộ chỉ số để phân biệt một dòng không được áp dụng vì `STALE`, `REPLAY`, `CONFLICT` hay `INVALID`.
12. Lập kiểm thử Java hoán đổi thứ tự các bản live/backfill nhưng giữ version đáng tin, rồi đối chiếu **trạng thái hiện hành và tổng theo nhóm**. Các trường hợp xung đột phải được xử lý riêng.
13. Một event thuộc ngày cũ đến muộn sau watermark và TTL của state tổng hợp. Bạn sẽ backfill qua generation mới, cập nhật trực tiếp hay từ chối kèm lý do? Nêu điều kiện.
14. Giải thích vì sao `RECOMPUTE_EQUALS_INCREMENTAL=true` trong demo là kiểm chứng hữu ích nhưng **chưa đủ** để chứng minh snapshot nguồn, CDC offset và sink đều đúng.

**Ghi nhớ:** Để phối hợp **xử lý trực tiếp và chạy bù** mà không ghi đè sai, hãy tách ba trục: **phiên bản nghiệp vụ của thực thể**, **tiến độ/offset của nguồn** và **thế hệ kết quả được công bố**. Với state snapshot, chỉ nhận phiên bản mới hơn theo một thứ tự đáng tin, phát hiện trùng và xung đột, rồi **rút đóng góp cũ trước khi áp dụng đóng góp mới**. Với backfill theo lô, xây dựng trong **staging**, bắt kịp phần live, đối soát và công bố bằng **cutover nguyên tử có fencing**. Trong `DATA_PROCESSING`, cách tổ chức này giúp pipeline Java Collections/Stream API, batch, streaming và phân tán giữ kết quả đúng qua retry, dữ liệu đến muộn, cửa sổ, state, backpressure và thay đổi thuật toán.

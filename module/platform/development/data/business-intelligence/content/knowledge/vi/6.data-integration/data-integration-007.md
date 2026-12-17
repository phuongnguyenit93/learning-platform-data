# Thiết kế nạp lại an toàn và tránh nhân đôi dữ liệu

Khi một báo cáo Business Intelligence (BI) cho thấy doanh thu tăng đột ngột sau khi chạy lại quy trình đồng bộ, nguyên nhân có thể không nằm ở hoạt động kinh doanh: một lô dữ liệu đã được **nạp hai lần**. Sự cố tương tự xảy ra khi mạng bị ngắt giữa chừng, lịch đồng bộ chạy trùng nhau, nguồn gửi lại sự kiện hoặc nhóm dữ liệu phải nạp bù lịch sử.

Trong chương **Tích hợp dữ liệu**, bài này hướng dẫn thiết kế quy trình nạp để **chạy lại an toàn**, **nhận diện bản ghi trùng**, **xử lý cập nhật đến muộn** và **phát hiện sai lệch trước khi công bố số liệu**. Những nguyên tắc này áp dụng cho kho dữ liệu và mô hình phục vụ Excel, Power BI, Tableau hoặc Looker; tên công cụ không tự bảo đảm số liệu không bị nhân đôi.

> **Mục tiêu thiết kế:** Với cùng đầu vào và cùng quy tắc nghiệp vụ, chạy một lô dữ liệu nhiều lần phải cho ra **cùng trạng thái dữ liệu đích** như chạy lô đó thành công một lần. Tính chất này gọi là **idempotency** (tính lặp lại không gây thêm tác dụng).

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt bản ghi bị gửi lặp, sự kiện cập nhật hợp lệ và bản ghi trùng do phép nối bảng.
2. Chọn khóa định danh đúng với **độ hạt** dữ liệu và xác định quy tắc giữ bản ghi khi có nhiều phiên bản.
3. Lựa chọn giữa **append-only**, **UPSERT/MERGE**, **thay thế toàn bộ snapshot** và **thay thế phân vùng** theo đặc tính nguồn.
4. Thiết kế quy trình staging → kiểm tra → nạp đích → ghi checkpoint để có thể chạy lại sau lỗi.
5. Đối soát số dòng, số thực thể, phiên bản và các KPI trước/sau khi nạp.

## 2. Tại sao một lô có thể đến nhiều lần?

Một hệ thống tích hợp thực tế có thể nhận lại dữ liệu vì nhiều lý do:

| Tình huống | Điều xảy ra | Nguy cơ đối với BI |
|---|---|---|
| Pipeline bị ngắt sau khi ghi dữ liệu nhưng trước khi xác nhận hoàn thành | Bộ lập lịch chạy lại lô đã ghi | **Append** lặp làm tăng số đơn và doanh thu. |
| Nguồn giao dữ liệu theo cơ chế *at-least-once* | Một sự kiện được phát lại, có thể khác thời điểm | Đếm cùng sự kiện nhiều lần. |
| Hai phiên chạy chồng lấn | Cùng tập dữ liệu được xử lý đồng thời | Nhân đôi dữ liệu, ghi đè phiên bản mới hoặc tranh chấp khóa. |
| Nạp bù lịch sử (*backfill*) | Một khoảng ngày cũ được đọc và nạp lại | Cộng thêm dữ liệu thay vì cập nhật kết quả cũ. |
| Hệ thống nguồn sửa đơn | Cùng mã đơn xuất hiện với số tiền/trạng thái mới | Nhầm cập nhật hợp lệ thành đơn hàng mới hoặc giữ dữ liệu cũ. |
| Join bảng đơn với dòng hàng | Một đơn ghép với nhiều dòng sản phẩm | Tăng số dòng trong kết quả và dễ đếm trùng đơn. |

**Dữ liệu đến lặp** là chuyện bình thường trong hệ thống phân tán. Điều quan trọng là quy trình đích biết một sự kiện đến lặp có cần **bỏ qua**, **cập nhật**, hay **ghi thêm như một sự kiện mới có ý nghĩa nghiệp vụ**.

### 2.1. Đừng nhầm ba dạng “trùng”

1. **Trùng sự kiện vận chuyển:** cùng một sự kiện giao nhận có cùng mã sự kiện được gửi hai lần. Thường chỉ xử lý một lần.
2. **Nhiều phiên bản của cùng thực thể:** đơn ORD-102 thay đổi từ phiên bản 1 sang phiên bản 2. Cả hai sự kiện đều có ý nghĩa; bảng trạng thái hiện tại chỉ giữ bản mới nhất hợp lệ, còn bảng lịch sử có thể giữ cả hai.
3. **Nhiều dòng hợp lệ ở độ hạt thấp hơn:** một đơn có ba dòng hàng. Không được xóa hai dòng sản phẩm vì cùng mã đơn; khóa của dòng hàng phải chi tiết hơn.

Quy tắc “**DISTINCT tất cả cột**” không giải quyết được ba trường hợp trên: hai sự kiện có thời gian tải khác nhau vẫn khác nhau, còn hai giao dịch thật tình cờ giống các giá trị có thể bị gộp nhầm.

## 3. Bắt đầu từ độ hạt, khóa và loại dữ liệu

**Độ hạt (grain)** mô tả một dòng trong bảng đại diện cho điều gì. Chọn khóa trước khi viết lệnh nạp.

| Dữ liệu | Độ hạt | Khóa chống trùng phù hợp | Quy tắc cần lưu ý |
|---|---|---|---|
| Trạng thái đơn hàng hiện tại | Một dòng/một đơn trong một hệ thống | `source_system + source_order_id` | Sự kiện phiên bản mới cập nhật cùng dòng. |
| Dòng sản phẩm trong đơn | Một dòng/một dòng hàng | `source_system + order_id + line_id` | Một đơn có nhiều dòng hàng hợp lệ. |
| Nhật ký sự kiện đơn | Một dòng/một sự kiện | `source_system + event_id` | Hai event khác nhau của cùng đơn có thể đều cần giữ. |
| Tồn kho tại thời điểm chụp | Một dòng/SKU/kho/thời điểm snapshot | `sku_id + warehouse_id + snapshot_at` (và hệ thống nguồn nếu cần) | Snapshot mới không phải bản trùng của snapshot cũ. |
| Tổng hợp doanh thu ngày/kênh | Một dòng/ngày/kênh | `business_date + channel_id` | Nạp lại cùng ngày/kênh phải thay thế hoặc cập nhật giá trị tổng. |

**Khóa nghiệp vụ (business key)** phải ổn định theo đời sống của thực thể. Nếu mã đơn chỉ duy nhất trong từng hệ thống, ghép thêm `source_system`. Nếu mã đơn có thể thay đổi, cần bản đồ định danh đã được quản trị thay vì tự dùng mã hiển thị làm khóa.

### 3.1. Khi nào cần mã sự kiện và số phiên bản?

Hai trường phục vụ hai câu hỏi khác nhau:

- **`event_id`:** “Đã xử lý đúng sự kiện này chưa?” Phù hợp để chống phát lại trong log sự kiện.
- **`source_version` hoặc vị trí CDC:** “Sự kiện nào mới hơn cho thực thể này?” Phù hợp để cập nhật bảng trạng thái hiện tại.

Nếu nguồn có **số phiên bản tăng đơn điệu trên từng đơn**, ví dụ phiên bản 1, 2, 3, có thể chỉ chấp nhận cập nhật khi phiên bản nhận được **lớn hơn** phiên bản đang có. Nếu không có số phiên bản đáng tin cậy, phải định nghĩa cơ chế thứ tự khác (CDC position, trình tự sự kiện có thẩm quyền, thời điểm cập nhật và quy tắc xử lý hòa). **Thời gian nạp vào kho** không chứng minh sự kiện đó mới hơn về nghiệp vụ.

Hai bản ghi có **cùng khóa và cùng phiên bản nhưng nội dung khác nhau** là một xung đột dữ liệu cần đánh dấu kiểm tra; không nên tùy tiện giữ bản đến cuối.

## 4. Chọn chiến lược nạp đúng với nguồn

| Chiến lược | Dữ liệu phù hợp | Làm thế nào để chạy lại an toàn? | Lưu ý |
|---|---|---|---|
| **Append-only có kiểm tra mã sự kiện** | Sự kiện bất biến, log giao dịch độc lập | Ràng buộc duy nhất trên mã sự kiện; ghi bổ sung sự kiện chưa có | Không dùng một mã đơn làm khóa nếu một đơn sinh nhiều sự kiện hợp lệ. |
| **UPSERT (insert/update)** | Bảng trạng thái hiện tại của đơn, khách, hợp đồng | Khóa duy nhất ở đích; chèn nếu chưa có, cập nhật khi phiên bản nguồn mới hơn | Cần quy tắc phiên bản và xử lý xóa. |
| **Thay thế snapshot đầy đủ** | Nguồn gửi toàn bộ tập tại một thời điểm | Kiểm tra snapshot rồi thay thế dữ liệu đích một cách nguyên tử | Cần chắc chắn snapshot thực sự đầy đủ. |
| **Thay thế phân vùng** | Bảng tổng hợp theo ngày/tháng | Tính lại phân vùng, kiểm tra rồi thay phân vùng/ghi đè theo khóa | Phải biết sự kiện đến trễ có thể làm thay đổi các ngày cũ. |
| **CDC (Change Data Capture)** | Nguồn phát luồng insert, update, delete | Áp thay đổi theo vị trí/thứ tự, chống phát lại và lưu checkpoint | Cần xử lý delete/tombstone, transaction boundary và khoảng trống luồng. |

### 4.1. Append-only không có nghĩa là cứ INSERT là đúng

Trong bảng **sự kiện bất biến**, có thể ghi một hàng cho mỗi sự kiện nghiệp vụ. Tuy vậy, phải kiểm tra mã sự kiện để không ghi cùng sự kiện lần hai. Nếu dùng bảng này tính doanh thu, cần xác định sự kiện nào là khoản tăng/giảm thực sự; một event “cập nhật trạng thái giao hàng” không nhất thiết tạo thêm doanh thu.

### 4.2. UPSERT phải gắn với điều kiện phiên bản

UPSERT bảo đảm cùng khóa không có hai dòng hiện tại, nhưng **chưa đủ** nếu một thông điệp cũ đến sau thông điệp mới. Quy tắc an toàn là:

> **Chỉ cập nhật trạng thái thực thể khi phiên bản sự kiện mới hơn trạng thái đã lưu.** Phát lại cùng phiên bản với cùng nội dung phải không gây thay đổi; cùng phiên bản với nội dung khác phải được phát hiện.

### 4.3. Thay thế snapshot và phân vùng

Nếu nguồn cung cấp snapshot tồn kho đầy đủ cuối ngày, có thể dựng snapshot mới trong staging, kiểm tra số kho, SKU, mốc chụp và độ bao phủ, rồi chuyển phiên bản được công bố sang snapshot đã đạt. Nếu chỉ nhận **một phần** snapshot do lỗi nguồn, không được suy luận các SKU vắng mặt là đã hết hàng hoặc bị xóa.

Với bảng tổng hợp doanh thu ngày, thay toàn bộ kết quả **cho đúng ngày/kênh** có thể đơn giản hơn cộng phần doanh thu mới vào tổng cũ. Phải có cơ chế chuyển đổi nguyên tử hoặc giao dịch để người đọc không nhìn thấy phân vùng bị xóa nhưng chưa nạp lại.

## 5. Ví dụ xuyên suốt: nạp bảng đơn hàng hiện tại

Giả sử bảng đích `fact_orders_current` có **một dòng trên một mã đơn thuộc một hệ thống nguồn**, lưu tiền hàng đã được quy đổi thống nhất sang VND. Đơn được phép cập nhật số tiền khi có điều chỉnh; mỗi đơn có `source_version` tăng dần.

### 5.1. Lô đầu tiên

| order_id | source_version | amount_vnd | Ý nghĩa |
|---|---:|---:|---|
| ORD-101 | 1 | 200.000 | Đơn mới |
| ORD-102 | 1 | 350.000 | Đơn mới |
| ORD-103 | 1 | 450.000 | Đơn mới |

Sau khi nạp lần đầu: **3 đơn, tổng số tiền = 1.000.000 VND**.

Giả sử pipeline hoàn tất ghi dữ liệu nhưng mất kết nối trước khi nhận được phản hồi thành công, nên bộ lập lịch **chạy lại chính lô này**. Nếu dùng INSERT mù, bảng có thể xuất hiện 6 dòng và tổng 2.000.000 VND. Với UPSERT có khóa duy nhất và kiểm tra phiên bản, kết quả vẫn là **3 đơn, 1.000.000 VND**.

### 5.2. Lô tiếp theo có cập nhật và dữ liệu phát lại

| order_id | source_version | amount_vnd | Quyết định |
|---|---:|---:|---|
| ORD-102 | 2 | 300.000 | **Cập nhật** đơn ORD-102. |
| ORD-104 | 1 | 150.000 | **Thêm** đơn mới. |
| ORD-103 | 1 | 450.000 | **Bỏ qua**, đã có cùng phiên bản/nội dung. |

Sau lô 2: **4 đơn**, tổng số tiền = `200.000 + 300.000 + 450.000 + 150.000 = 1.100.000 VND`.

Chạy lại toàn bộ lô 2 hoặc nhận thêm bản cũ `ORD-102, version 1, 350.000 VND` cũng phải giữ **4 đơn, 1.100.000 VND**.

Điều kiện quan trọng: **số tiền trong ví dụ là giá trị trạng thái hiện tại của đơn**, không phải nhật ký giao dịch tiền phát sinh. Với nhật ký khoản thu/hoàn tiền, phải thiết kế khóa theo **giao dịch tiền** và quy tắc tổng hợp riêng.

## 6. Kiến trúc nạp có thể chạy lại an toàn

Một luồng nạp có khả năng phục hồi thường gồm:

~~~mermaid
flowchart TD
    A[Nguồn giao dịch / CDC / tệp] --> B[Nhận và lưu lô nguồn]
    B --> C[Staging có batch_id và metadata]
    C --> D{Kiểm tra khóa, schema, phiên bản, chất lượng}
    D -- Không đạt --> E[Cách ly lỗi và cảnh báo]
    D -- Đạt --> F[Khử sự kiện gửi lặp, chọn phiên bản hợp lệ]
    F --> G[MERGE / UPSERT / thay snapshot nguyên tử]
    G --> H[Đối soát số lượng và kết quả]
    H -- Không đạt --> E
    H -- Đạt --> I[Commit dữ liệu và checkpoint]
    I --> J[Công bố dataset cho mô hình BI]
~~~

Hình trên biểu diễn **thứ tự logic**. Trong triển khai giao dịch, các bước ghi bảng đích, đối soát có thể thực hiện trước commit và cập nhật checkpoint phải nằm trong cùng giao dịch nếu cùng hệ quản trị hỗ trợ. Nếu các hệ thống khác nhau không có giao dịch chung, cần thiết kế checkpoint có thể phục hồi và phép ghi đích idempotent.

### Bước 1 – Nhận lô và giữ khả năng truy vết

Lưu tối thiểu **batch_id/run_id**, nguồn, khoảng thời gian hoặc offset đã đọc, số bản ghi, thời gian nhận, phiên bản schema và vị trí dữ liệu gốc. `run_id` mô tả **lần thực thi**, còn `batch_id` xác định **phạm vi dữ liệu logic**; chạy lại cùng batch có thể tạo run_id khác.

### Bước 2 – Đưa vào staging

Staging giúp kiểm tra dữ liệu trước khi cập nhật bảng dùng cho báo cáo. Giữ được khóa nguồn, version, thời gian sự kiện, thời gian trích xuất, dấu hiệu xóa, giá trị gốc và thông tin nguồn. Nếu tệp bị gửi lại, có thể phát hiện lặp bằng mã tệp/batch và khóa bản ghi nhưng vẫn phải bảo vệ bảng đích.

### Bước 3 – Kiểm tra và khử lặp theo quy tắc

Phân biệt **trùng sự kiện thực sự** với **cập nhật hợp lệ**:

- Trùng mã sự kiện cùng nội dung: giữ một, ghi nhận số lượng bị bỏ qua.
- Nhiều phiên bản của cùng mã đơn: chọn phiên bản mới nhất hợp lệ **đối với bảng hiện tại**; bảng lịch sử có thể giữ tất cả phiên bản.
- Cùng mã đơn/cùng version nhưng số tiền hoặc trạng thái khác nhau: báo xung đột; không tự chọn một dòng.
- Thiếu khóa/phiên bản, sai đơn vị tiền, giá trị không hợp lệ: đưa vào danh sách ngoại lệ và quyết định chặn/cách ly theo chính sách.

### Bước 4 – Ghi đích với ràng buộc chống trùng

Tạo **unique constraint/primary key** phù hợp. Dùng UPSERT có điều kiện phiên bản hoặc thay thế phân vùng nguyên tử theo loại dữ liệu; chống trùng tại staging một mình chưa đủ, vì hai phiên chạy song song vẫn có thể cùng ghi đích.

### Bước 5 – Đối soát và cập nhật checkpoint

So sánh đầu vào – đầu ra, kiểm tra unique key, số bản ghi thay đổi, tổng tiền và phiên bản. **Chỉ ghi nhận đã xử lý xong offset/watermark khi dữ liệu liên quan đã được ghi thành công**. Nếu cập nhật checkpoint trước, một lần lỗi có thể khiến các sự kiện chưa ghi vào đích bị bỏ qua ở lần chạy sau.

### Bước 6 – Công bố và giám sát

Cho dashboard đọc **phiên bản dữ liệu đã hoàn tất**. Lưu thời gian cập nhật mới nhất, độ trễ nguồn, số lượng ngoại lệ và trạng thái lần nạp; tránh để người dùng đọc dữ liệu nạp dở.

## 7. Ví dụ UPSERT an toàn bằng SQL

Ví dụ cú pháp dưới đây sử dụng **PostgreSQL**. Các cơ sở dữ liệu khác có cú pháp `MERGE`/UPSERT và khả năng giao dịch khác nhau, nhưng nguyên tắc nghiệp vụ không đổi.

Giả định:

- Bảng `fact_orders_current` có khóa chính `(source_system, order_id)`.
- Các cột gồm `amount_vnd NUMERIC`, `order_status` và `source_version BIGINT`.
- Bảng `stage_orders_batch` đã chứa dữ liệu của một lô **đã kiểm tra tính hợp lệ**, và đã chọn đúng **một dòng cho mỗi khóa** có phiên bản cao nhất của lô.
- Không có hai bản cùng khóa/cùng version nhưng nội dung mâu thuẫn; những trường hợp đó đã được **cách ly trước khi chạy SQL**.
- `source_version` tăng dần cho từng đơn và không bị hệ thống nguồn dùng lại cho các nội dung khác nhau.

~~~sql
BEGIN;

INSERT INTO fact_orders_current AS target (
    source_system,
    order_id,
    amount_vnd,
    order_status,
    source_version
)
SELECT
    source_system,
    order_id,
    amount_vnd,
    order_status,
    source_version
FROM stage_orders_batch
WHERE batch_id = :batch_id
ON CONFLICT (source_system, order_id)
DO UPDATE SET
    amount_vnd = EXCLUDED.amount_vnd,
    order_status = EXCLUDED.order_status,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > target.source_version;

-- Chỉ sau kiểm tra/đối soát đạt mới xác nhận vị trí nguồn
-- trong cùng giao dịch hoặc cơ chế checkpoint có thể phục hồi.

COMMIT;
~~~

**Cách hoạt động:**

1. Khóa chính bảo đảm cùng mã đơn trong cùng hệ thống chỉ có **một dòng hiện tại**.
2. Khóa mới được INSERT.
3. Khóa đã có chỉ được UPDATE nếu phiên bản nhận **lớn hơn** phiên bản tại đích.
4. Sự kiện cùng version phát lại hoặc sự kiện cũ hơn không thay đổi kết quả.
5. Nếu INSERT/UPDATE lỗi trong giao dịch và chưa COMMIT, có thể **ROLLBACK** rồi nạp lại lô sau khi xử lý lỗi.

**Giới hạn của ví dụ:** Đây là **lõi ghi dữ liệu**, chưa phải pipeline sản xuất hoàn chỉnh. Phần staging phải chặn phiên bản mâu thuẫn; hệ thống phải bảo đảm dữ liệu nguồn có version đáng tin; checkpoint, kiểm tra chất lượng và công bố bảng cần được triển khai cùng cơ chế giao dịch/phục hồi phù hợp. Nếu chọn cùng lúc nhiều hàng trùng khóa trong `INSERT ... ON CONFLICT DO UPDATE` của PostgreSQL, câu lệnh có thể báo lỗi; vì vậy bước **gom một dòng/khóa** trước UPSERT là bắt buộc.

### 7.1. Vì sao không dùng “DELETE toàn bảng rồi INSERT”?

Nếu xóa bảng đích rồi nạp lại trong các thao tác không nguyên tử, người đọc có thể thấy bảng rỗng hoặc chỉ có một phần dữ liệu; sự cố giữa chừng còn làm mất dữ liệu đang hoạt động. Nếu thật sự cần thay snapshot, phải **xây dựng và kiểm tra phiên bản mới trước**, rồi **chuyển phiên bản công bố một cách nguyên tử** hoặc dùng giao dịch có kiểm soát tùy khả năng hệ quản trị.

### 7.2. Tại sao cập nhật theo phiên bản cần kiểm tra dữ liệu hòa?

Nếu hai sự kiện cùng `source_system + order_id + source_version` nhưng một bản có số tiền 300.000 và bản kia 320.000, điều kiện `>` sẽ giữ bản nào được ghi trước. Đó là **kết quả phụ thuộc thứ tự chạy**, không phải định nghĩa idempotent đáng tin. Cần chặn xung đột bằng so sánh nội dung/checksum và yêu cầu nguồn phát hành version hoặc quyết định sửa lỗi rõ ràng.

## 8. Watermark, checkpoint và dữ liệu đến muộn

### 8.1. Watermark có vai trò gì?

**Watermark** là mốc giúp quyết định lần kế tiếp sẽ đọc từ đâu: thời điểm cập nhật nguồn, số thứ tự log/CDC hoặc offset theo phân vùng. **Checkpoint** là thông tin tiến độ đã được xác nhận xử lý thành công.

Một vòng lặp đơn giản:

~~~text
1. Đọc checkpoint đã commit.
2. Xác định phạm vi dữ liệu cần đọc từ nguồn.
3. Nạp vào staging và kiểm tra.
4. Ghi đích bằng phép nạp idempotent.
5. Đối soát và commit.
6. Chỉ sau đó xác nhận checkpoint tương ứng.
~~~

Nếu checkpoint nằm trong **cùng cơ sở dữ liệu đích**, có thể cập nhật nó trong cùng transaction với dữ liệu. Nếu checkpoint nằm ở hệ thống khác, cần bảo đảm phép phát lại vẫn cho kết quả như cũ; thứ tự **ghi đích thành công rồi mới xác nhận offset** là cơ sở khôi phục phổ biến.

**Không được nhảy qua khoảng offset chưa xử lý** khi một lô bị lỗi hoặc xử lý song song. Với nguồn chia nhiều phân vùng (như log streaming), checkpoint có thể phải quản lý riêng theo từng phân vùng; không giả định có một offset chung cho tất cả.

### 8.2. Phân biệt thời điểm sự kiện và thời điểm cập nhật

Một đơn có thể được tạo ngày 01/11 nhưng đến ngày 05/11 mới chuyển trạng thái hoàn tất. Nếu pipeline chỉ đọc **đơn có `created_at` lớn hơn thời điểm chạy trước**, nó sẽ bỏ lỡ cập nhật trạng thái ngày 05/11. Nên chọn mốc lấy thay đổi phản ánh cập nhật nguồn (như `updated_at` đáng tin, CDC offset hoặc version), không dùng bừa ngày tạo đơn.

Một cách xử lý nguồn chỉ có thời gian cập nhật là **đọc chồng lấn** khoảng trước checkpoint, ví dụ mỗi lần đọc lại 2 giờ gần nhất, rồi UPSERT chống trùng. Cách này giúp chịu lỗi trễ trong khoảng giả định nhưng **không bảo đảm** bắt được cập nhật trễ hơn 2 giờ hoặc bản ghi bị sửa mà `updated_at` không thay đổi. Với trường hợp đó cần CDC, đối soát định kỳ, backfill hoặc cách xác định thay đổi khác.

### 8.3. Sự kiện đến trễ có được cập nhật tháng cũ?

Cần xác định chính sách **restatement** (điều chỉnh lại số đã báo cáo). Ví dụ một đơn tháng 11 được xác nhận hoàn tiền tháng 12 có thể ảnh hưởng KPI tháng 11 hay tháng 12, tùy định nghĩa thời gian nghiệp vụ và quy tắc kế toán/quản trị. Quy trình tích hợp phải giữ được thay đổi đến muộn và đánh dấu **phân vùng/KPI cần tính lại**, không âm thầm chỉ làm mới ngày hiện tại.

### 8.4. Xóa dữ liệu và tombstone

Với đồng bộ bảng trạng thái hiện tại, xóa đơn ở hệ thống nguồn có thể được thể hiện bằng sự kiện **DELETE/tombstone**. UPSERT chỉ xử lý INSERT/UPDATE sẽ giữ một đơn đã bị xóa nếu không có bước xử lý riêng. Có thể lưu **`is_deleted`** hoặc xử lý xóa vật lý theo chính sách đã phê duyệt; sự kiện xóa cũng phải có thứ tự/phiên bản để tránh một cập nhật cũ hồi sinh bản ghi.

Ngược lại, khi nguồn gửi **snapshot một phần**, việc không thấy một mã đơn **không đủ** để suy ra đơn đã bị xóa. Chỉ thực hiện xóa đối tượng vắng mặt khi nguồn xác nhận snapshot đầy đủ và quy tắc so sánh tập đã được kiểm chứng.

## 9. Đồng thời, tính nguyên tử và khả năng khôi phục

### 9.1. Hai phiên chạy cùng một phạm vi

Cần tránh việc hai worker đồng thời cập nhật cùng tập dữ liệu mà không có điều phối. Có thể dùng:

- **Khóa/ràng buộc duy nhất ở bảng đích** để chặn hai dòng cùng thực thể.
- **Điều kiện phiên bản trong UPSERT** để bản cũ không đè bản mới.
- **Lock hoặc lease theo pipeline/phân vùng** khi thay snapshot/phân vùng, để không có hai lượt công bố cùng lúc.
- **Giao dịch và mức cô lập phù hợp** cho việc cập nhật dữ liệu và checkpoint.

Giải pháp cụ thể phụ thuộc vào DBMS và hạ tầng. Một unique key chỉ bảo vệ **trùng khóa**, không tự giải quyết xung đột cùng version, thứ tự áp dụng delete hay việc công bố snapshot chưa hoàn chỉnh.

### 9.2. Ba vị trí lỗi cần thử nghiệm

| Thời điểm xảy ra lỗi | Trạng thái mong đợi | Khi chạy lại |
|---|---|---|
| **Trước khi ghi đích** | Bảng đích không đổi, checkpoint chưa tiến | Đọc và xử lý lại lô. |
| **Đang ghi nhưng chưa commit** | Giao dịch rollback; không công bố dữ liệu nửa chừng | Chạy lại trọn lô. |
| **Đã commit đích nhưng chưa gửi xác nhận cho nguồn/bộ lập lịch** | Dữ liệu đích đã đúng, có thể bị gửi lại lô | UPSERT/khóa sự kiện làm lần chạy lại không đổi kết quả. |

Nếu dữ liệu đích và checkpoint được commit ở **hai hệ thống riêng biệt**, cần thiết kế sao cho việc nguồn phát lại không làm thay đổi trạng thái đã đúng. Đừng tuyên bố “exactly-once end-to-end” chỉ vì một công cụ có tùy chọn exactly-once; phải xét cả nguồn, biến đổi, sink, khóa và biên giao dịch.

### 9.3. Nạp bù lịch sử (backfill)

Backfill nên có **phạm vi cụ thể** (ngày, hệ thống, phân vùng), mã phiên chạy và kế hoạch đối soát. Nếu nguồn chứa nhiều bản cập nhật của cùng đơn, phải chọn phiên bản có thẩm quyền phù hợp với loại bảng đích. Đối với bảng tổng hợp, tính lại rồi thay đúng phân vùng sẽ dễ đối soát hơn cộng dồn lên tổng cũ. Nếu dữ liệu đã xuất bản có thay đổi đáng kể, ghi nhận phiên bản và lý do điều chỉnh.

## 10. Đối soát để biết dữ liệu thật sự không trùng

“Pipeline chạy thành công” chỉ nói rằng thao tác kỹ thuật hoàn tất. Để tin số liệu trên dashboard, cần kiểm tra:

| Nhóm kiểm tra | Chỉ số/điều kiện | Ví dụ cách diễn giải |
|---|---|---|
| **Dữ liệu đọc vào** | Số sự kiện nhận, số dòng trùng event, số bản bị loại | Lô chứa 120 sự kiện nhưng 5 bản phát lại giống hệt. |
| **Độ hạt bảng đích** | Số dòng so với số khóa nghiệp vụ phân biệt | Bảng một dòng/đơn phải không trùng `source_system + order_id`. |
| **Phiên bản** | Số bản cập nhật mới, bản cũ bị bỏ qua, xung đột cùng version | Cùng version khác nội dung phải xuất hiện trong báo cáo lỗi. |
| **Tính đầy đủ** | Số bản ghi/offset liên tục được xử lý, số lỗi/thiếu dữ liệu | Không tự tăng checkpoint qua khoảng chưa hoàn tất. |
| **Giá trị tiền và KPI** | Tổng doanh thu, số đơn, số đơn hoàn tất theo định nghĩa chung | Chạy lại cùng batch không đổi tổng và tập khóa. |
| **Tính kịp thời** | Độ trễ nguồn, lần nạp thành công cuối, tuổi dữ liệu | Dashboard cảnh báo khi dữ liệu không còn mới theo SLA. |
| **Khả năng truy vết** | Batch ID, run ID, mốc đầu/cuối, tổng hash/checksum phù hợp | Tìm được lô gây khác biệt khi số liệu thay đổi. |

Lưu ý: **Số dòng nguồn không nhất thiết bằng số dòng thêm vào đích**. Một lô có thể chứa bản cập nhật và sự kiện phát lại. Cần phân loại số **inserted**, **updated**, **ignored stale/duplicate**, **rejected**, **deleted** và xác minh tổng của các nhóm theo đúng cách pipeline đếm.

### 10.1. Truy vấn kiểm tra khóa trùng

Giả sử bảng đích có một dòng/một đơn:

~~~sql
SELECT
    source_system,
    order_id,
    COUNT(*) AS row_count
FROM fact_orders_current
GROUP BY source_system, order_id
HAVING COUNT(*) > 1;
~~~

Kết quả mong đợi là **không có dòng nào**. Với bảng sự kiện, thay khóa kiểm tra thành **event_id** theo phạm vi định danh thích hợp. Tuy nhiên truy vấn không bắt được lỗi **ghi đè nội dung sai phiên bản**, nên vẫn phải kiểm tra version và đối soát nghiệp vụ.

### 10.2. Bảo vệ KPI sau phép nối

Dù bảng đơn đã không trùng, một phép nối với nhiều dòng hàng có thể nhân số dòng. Ví dụ đơn ORD-101 có ba sản phẩm; sau join, ba dòng cùng ORD-101 xuất hiện là **hợp lệ ở mức dòng hàng**. Muốn đếm đơn phải dùng `COUNT(DISTINCT order_id)` ở tập phù hợp hoặc tổng hợp dòng hàng trước khi join; muốn tính doanh thu đơn, tránh SUM giá trị tiền đơn bị lặp ba lần.

## 11. Bài thực hành: kiểm chứng nạp lại một lô dữ liệu

Doanh nghiệp A quản lý bảng trạng thái đơn online với khóa **`(source_system, order_id)`**, `source_system = WEB` cho mọi bản ghi trong bài. Một đơn có một dòng hiện tại; số tiền **VND** là giá trị hiện tại của đơn. **Phiên bản lớn hơn luôn mới hơn**; cùng version và cùng dữ liệu là phát lại hợp lệ.

Bảng đích ban đầu rỗng. Lần nạp 1 gồm:

| order_id | source_version | amount_vnd |
|---|---:|---:|
| ORD-101 | 1 | 200.000 |
| ORD-102 | 1 | 350.000 |
| ORD-103 | 1 | 450.000 |

Lần nạp 2 gồm:

| order_id | source_version | amount_vnd |
|---|---:|---:|
| ORD-102 | 2 | 300.000 |
| ORD-104 | 1 | 150.000 |
| ORD-103 | 1 | 450.000 |
| ORD-104 | 1 | 150.000 |

Giả định một phiên chạy lỗi **sau khi commit lần nạp 2 nhưng trước khi báo hoàn tất**, nên hệ thống phát lại lần nạp 2 thêm một lần. Sau đó một sự kiện cũ `ORD-102, version 1, amount_vnd 350.000` đến muộn.

**Câu hỏi:**

1. Nếu dùng UPSERT có ràng buộc khóa, chọn một dòng cho mỗi khóa trong batch và chỉ chấp nhận **version lớn hơn**, bảng đích cuối cùng có bao nhiêu dòng? Tổng tiền là bao nhiêu?
2. Trong lô 2, có bao nhiêu **thực thể mới**, **thực thể cần cập nhật** và **bản ghi phát lại trùng hệt**? Phân biệt số dòng nguồn với số thao tác thực sự lên bảng đích.
3. Tại sao không thể chỉ dùng `order_id` để khử lặp nếu hệ thống POS cũng có một đơn mang mã ORD-101?
4. Nếu lô 2 có thêm một dòng `ORD-104, version 1, amount_vnd 170.000`, xử lý ra sao?
5. Khi nào được tăng checkpoint của lô 2? Điều gì có thể xảy ra nếu checkpoint được tăng trước khi ghi đích?

### Đáp án tự đối chiếu

Sau mọi lần nạp hợp lệ, kể cả phát lại và sự kiện cũ, bảng đích:

| order_id | source_version | amount_vnd |
|---|---:|---:|
| ORD-101 | 1 | 200.000 |
| ORD-102 | 2 | 300.000 |
| ORD-103 | 1 | 450.000 |
| ORD-104 | 1 | 150.000 |
| **Tổng** | — | **1.100.000 VND** |

1. **4 dòng**, **1.100.000 VND**. Phát lại lô 2 và nhận version 1 cũ của ORD-102 không thay đổi trạng thái đích.
2. Lô 2 có **4 dòng nhận được** nhưng chỉ **3 khóa phân biệt**; có **1 đơn mới** (ORD-104), **1 đơn cần cập nhật** (ORD-102), **1 bản ghi lặp nội bộ của ORD-104** và **1 bản đã có cùng version** (ORD-103). Sau khử lặp, thao tác thay đổi thực sự là **1 INSERT + 1 UPDATE**.
3. Khóa của bảng đích phải là **`source_system + order_id`** vì ORD-101 ở WEB và POS có thể là hai đơn hợp lệ khác nhau.
4. **Cùng khóa + cùng version nhưng hai số tiền khác nhau** là xung đột; cần cách ly để đối soát với nguồn, không chọn theo thứ tự dòng hoặc để lần chạy quyết định ngẫu nhiên.
5. Chỉ xác nhận checkpoint khi dữ liệu tương ứng đã được ghi và kiểm tra thành công; cập nhật trước có nguy cơ bỏ lỡ sự kiện khi lần ghi đích lỗi.

### Bài tập mở rộng

Giả sử nguồn gửi snapshot đầy đủ của **ngày 30/11** lần đầu gồm 100 đơn, sau đó một bản snapshot đã sửa gồm 102 đơn. Hãy đề xuất cách **thay thế nguyên tử** phân vùng ngày 30/11 sau khi kiểm tra số đơn và tổng tiền, đồng thời giữ lịch sử của lần công bố trước để đối soát. Giải thích vì sao **cộng thêm 102 đơn vào 100 đơn cũ** là sai, và vì sao không được xóa 100 đơn khi snapshot thứ hai chỉ là một **tệp tăng dần** chưa chắc đầy đủ.

## 12. Checklist thiết kế trước khi đưa pipeline vào sử dụng

- [ ] Xác định độ hạt và khóa chống trùng cho từng bảng nguồn, staging và đích.
- [ ] Phân biệt sự kiện trùng, bản cập nhật thực thể và dòng hàng hợp lệ.
- [ ] Có thứ tự cập nhật có thẩm quyền (version, CDC position hoặc quy tắc tương đương); xử lý xung đột cùng version.
- [ ] Chọn rõ append-only, UPSERT hay thay snapshot/phân vùng; quy định cách xử lý bản ghi xóa.
- [ ] Giữ batch/run ID và vị trí nguồn để truy vết, nạp lại và đối soát.
- [ ] Không công bố dữ liệu ghi dở; bảo đảm ghi nguyên tử hoặc quy trình chuyển phiên bản đích có thể phục hồi.
- [ ] Chỉ xác nhận checkpoint khi phạm vi dữ liệu tương ứng đã xử lý thành công; xử lý dữ liệu đến trễ và backfill.
- [ ] Chống ghi trùng khi lịch chạy chồng lấn bằng khóa, điều kiện phiên bản và điều phối phù hợp.
- [ ] Kiểm tra thực tế tình huống retry sau commit, lỗi trước commit, sự kiện cũ, cùng version khác nội dung và xóa nguồn.
- [ ] Giám sát tỷ lệ lỗi, độ trễ, dòng bị loại, số lượng khóa và tác động đến KPI; có đầu mối xử lý và quy tắc thông báo dashboard.

Một quy trình nạp lại an toàn giúp người làm BI tự tin chạy bù, phục hồi sự cố và làm mới dữ liệu mà **không âm thầm nhân đôi số đơn, doanh thu hay tồn kho**. Điểm quyết định nằm ở **định nghĩa đúng độ hạt, khóa, phiên bản, giao dịch và phép đối soát** — các yếu tố phải nhất quán từ hệ thống nguồn đến báo cáo cuối cùng.

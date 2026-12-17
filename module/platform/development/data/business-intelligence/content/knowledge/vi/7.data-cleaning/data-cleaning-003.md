# Phát hiện bản ghi trùng và lựa chọn quy tắc loại trùng

> **Chương:** Làm sạch dữ liệu  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, xây dựng mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo trong Excel, Power BI, Tableau hoặc Looker.

Một báo cáo có thể tính sai doanh thu, số đơn và tỷ lệ chuyển đổi vì **một giao dịch được nạp nhiều lần**. Nhưng hai dòng mang cùng mã đơn chưa chắc đều là bản ghi thừa: một dòng có thể là trạng thái ban đầu, dòng còn lại là bản cập nhật hợp lệ. **Làm sạch dữ liệu trùng không đồng nghĩa với xóa những dòng trông giống nhau.** Cần xác định bản ghi đại diện cho sự kiện hay thực thể nào, vì sao dữ liệu lặp, quy tắc chọn bản được giữ lại và cách chứng minh không làm mất dữ liệu đúng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **mức hạt dữ liệu (grain)** và khóa nhận dạng trước khi tìm bản ghi trùng.
2. Phân biệt bản sao kỹ thuật, bản ghi cùng thực thể nhưng khác phiên bản, giá trị giống nhau một cách hợp lệ và nghi vấn trùng gần đúng.
3. Phát hiện trùng bằng kiểm tra khóa, so sánh trường, hồ sơ dữ liệu và phép nối ở đúng cấp.
4. Lựa chọn giữa **loại bản sao**, **giữ phiên bản hiện hành**, **hợp nhất có quy tắc**, **giữ lịch sử** hoặc **chuyển trường hợp mơ hồ đi xác minh**.
5. Viết quy tắc có thể tái lập và kiểm tra trong SQL, Power Query, Excel và hệ thống BI.
6. Đánh giá tác động tới KPI và lưu dấu vết nguồn để việc loại trùng không che giấu sai sót.

## 2. Khi nào một dòng thực sự là bản ghi trùng?

Trước khi chạy `Remove Duplicates` hay `SELECT DISTINCT`, hãy viết thành một câu:

> **Mỗi dòng trong bảng đích biểu diễn [một sự kiện/một thực thể/một thực thể tại một thời điểm], được phân biệt bằng [khóa], và dùng cho [mục đích].**

Ví dụ:

| Bảng hoặc sản phẩm dữ liệu | Mức hạt cần có | Khóa có thể dùng | Vì sao hai dòng cùng mã không nhất thiết là trùng? |
|---|---|---|---|
| Dòng sản phẩm của đơn hàng | Một dòng / dòng hàng của một đơn | `order_id + order_line_id` trong phạm vi hệ thống nguồn | Một đơn có thể có nhiều sản phẩm |
| Lịch sử thay đổi trạng thái đơn | Một dòng / sự kiện cập nhật | `source_system + event_id` | Một đơn có thể lần lượt `PENDING`, `COMPLETED`, `CANCELLED` |
| Trạng thái đơn hiện hành | Một dòng / đơn trong hệ thống nguồn | `source_system + order_id` | Cần chọn phiên bản hiện hành từ các sự kiện hợp lệ |
| Tồn kho theo ngày | Một dòng / SKU, địa điểm, ngày chụp | `sku + location_id + snapshot_date` | Cùng SKU xuất hiện mỗi ngày là đúng |
| Bản ghi khách hàng | Một dòng / ID khách theo hệ thống | `source_system + customer_id` | Hai ID có thể cùng số điện thoại của gia đình, chưa đủ chứng minh là một người |

Nếu doanh nghiệp có nhiều công ty con hoặc miền dữ liệu, khóa còn cần `tenant_id`, pháp nhân hoặc namespace phù hợp. Mã `00125` phải được giữ như chuỗi nếu số 0 đầu là một phần của định danh; ép kiểu thành số `125` có thể gây gộp nhầm.

### 2.1. Các loại trùng thường gặp

| Loại tình huống | Dấu hiệu | Hướng xử lý ban đầu |
|---|---|---|
| **Bản sao kỹ thuật** | Cùng `source_system`, `event_id` và nội dung sự kiện, chỉ khác lần nạp | Giữ một bản cho mỗi sự kiện; lưu số lần nhận và chứng cứ |
| **Nhiều phiên bản hợp lệ** | Cùng `order_id` nhưng có sự kiện, trạng thái hoặc thời gian cập nhật khác nhau | Giữ lịch sử sự kiện; tạo bảng hiện hành bằng quy tắc chọn phiên bản |
| **Khóa sự kiện xung đột** | Cùng `event_id` nhưng trường nghiệp vụ khác nhau | Báo lỗi và xác minh nguồn; không chọn tùy tiện một dòng |
| **Bản ghi khác nhau nhưng có giá trị giống** | Hai đơn khác ID, cùng số tiền và thời điểm | Giữ cả hai khi khóa và bằng chứng cho thấy là giao dịch riêng |
| **Nghi vấn trùng logic** | Tên, số điện thoại, địa chỉ gần giống hoặc thay đổi cách viết | Tạo tập ứng viên, chấm mức tin cậy, xác minh trước khi hợp nhất |
| **Nhân bản do JOIN** | Bảng một dòng/đơn nối với bảng nhiều dòng/sản phẩm | Sửa quan hệ hoặc tổng hợp đúng mức hạt; không xóa dữ liệu nguồn hợp lệ |

**Trùng về kỹ thuật** là vấn đề giao nhận/lưu trữ. **Trùng về nghiệp vụ** là câu hỏi liệu nhiều bản ghi đại diện cho cùng một đối tượng hay không. Hai vấn đề cần quy tắc và bằng chứng khác nhau.

## 3. Tác hại của loại trùng sai đối với BI

Lỗi dễ nhận ra nhất là **đếm thừa**: một đơn 600.000 VND xuất hiện hai lần khiến tổng doanh thu tăng 600.000 VND. Nhưng còn những lỗi khó phát hiện hơn:

- **Xóa nhầm giao dịch hợp lệ:** hai khách mua sản phẩm 200.000 VND cùng phút bị gộp vì dùng `amount + timestamp` làm khóa.
- **Chọn sai trạng thái:** giữ bản nạp đầu tiên của đơn đang `PENDING`, bỏ bản `COMPLETED` đến sau; số đơn hoàn tất bị thiếu.
- **Che mất xung đột:** hai hệ thống gửi cùng mã đơn, số tiền khác nhau; lấy bản cuối theo thời điểm máy nhận khiến kết quả thay đổi ở mỗi lần chạy.
- **Mất lịch sử:** xóa tất cả trạng thái cũ trong bảng sự kiện khiến không thể kiểm tra một đơn đổi trạng thái khi nào.
- **Sai khi JOIN:** một đơn ghép với ba dòng sản phẩm thì `order_total` bị nhân ba, dù `COUNT(DISTINCT order_id)` vẫn đúng.
- **Sai KPI ở cấp tổng:** trùng người dùng hoặc phiên làm tăng mẫu số của tỷ lệ chuyển đổi, khiến tỷ lệ thấp giả tạo; gộp nhầm hai người khác nhau khiến số người dùng duy nhất thấp giả tạo.

Một quy tắc loại trùng tốt phải nêu rõ **đơn vị đếm của KPI**, không chỉ số dòng giảm sau khi làm sạch.

## 4. Quy trình phát hiện bản ghi trùng

### Bước 1 — Xác định dữ liệu đích và khóa ứng viên

Chọn một sản phẩm dữ liệu cụ thể, chẳng hạn `order_events` (mỗi dòng/sự kiện) hay `current_orders` (mỗi dòng/đơn). Kiểm tra hệ thống nguồn có bảo đảm `event_id` duy nhất không; khóa có rỗng, bị tái sử dụng hoặc trùng giữa các hệ thống không. Viết rõ khi nào sử dụng khóa ghép.

### Bước 2 — Kiểm tra tính đầy đủ và chuẩn hóa dữ liệu

Trước khi so sánh, kiểm tra `NULL`, chuỗi rỗng, ID thiếu, sai kiểu dữ liệu, khoảng trắng thừa, định dạng thời gian, múi giờ và đơn vị tiền. Chỉ chuẩn hóa khi nghiệp vụ công nhận hai biểu diễn là tương đương; **không xóa dấu, ký tự đặc biệt hoặc số 0 đầu của ID theo thói quen**.

Đối với dữ liệu khách hàng, có thể tạo cột so khớp riêng như số điện thoại được chuẩn hóa theo quy tắc quốc gia, tên đã tách khoảng trắng hoặc địa chỉ đã chuẩn hóa. Vẫn lưu **giá trị gốc** và lịch sử biến đổi để kiểm toán.

### Bước 3 — Thống kê trùng khóa trước khi sửa

Ví dụ SQL trên bảng ghi nhận sự kiện:

~~~sql
-- Khóa sự kiện bị nạp nhiều lần trong phạm vi hệ thống nguồn
SELECT
    source_system,
    source_event_id,
    COUNT(*) AS raw_rows
FROM staging_order_events
GROUP BY source_system, source_event_id
HAVING COUNT(*) > 1;
~~~

Để tìm các đơn có nhiều sự kiện:

~~~sql
SELECT
    source_system,
    order_id,
    COUNT(*) AS event_rows,
    COUNT(DISTINCT source_event_id) AS distinct_events
FROM staging_order_events
GROUP BY source_system, order_id
HAVING COUNT(DISTINCT source_event_id) > 1;
~~~

Kết quả truy vấn thứ hai là **danh sách cần xem phiên bản**, không phải danh sách dòng phải xóa. Một đơn có nhiều sự kiện là hoàn toàn bình thường trong bảng lịch sử.

### Bước 4 — So nội dung và nguồn gốc

Với mỗi khóa bị trùng, so trạng thái, số tiền, ngày hiệu lực, mã sự kiện, dấu vết cập nhật từ hệ thống nguồn và thời điểm nhận. Có thể tính một `payload_hash` từ các trường nghiệp vụ đã được chuẩn hóa; khi cùng `event_id` có nhiều giá trị `payload_hash` khác nhau, coi đó là **xung đột**. Hash hỗ trợ phát hiện khác biệt; không tự chứng minh hai giao dịch là một, và cần xác định rõ các trường đưa vào hash.

Phân biệt:

- `source_updated_at`: thời điểm dữ liệu có hiệu lực hoặc được cập nhật ở **nguồn**.
- `ingested_at`: thời điểm pipeline **nhận** bản ghi.
- `source_sequence` hoặc số phiên bản do nguồn cấp: thường giúp xác định thứ tự thay đổi nếu có cam kết về tính đơn điệu.

**Thời điểm nhận sau không đồng nghĩa với trạng thái mới hơn.** Một sự kiện cũ có thể đến muộn do mạng, retry hoặc backfill.

### Bước 5 — Phân loại và quyết định

Với từng nhóm khóa, gắn loại: bản sao giống nhau, cập nhật hợp lệ, xung đột, nghi vấn trùng gần đúng hoặc dữ liệu không đủ định danh. Có quy tắc riêng cho từng loại, nêu trường hợp nào được xử lý tự động và trường hợp nào phải **quarantine** (cách ly chờ xác minh).

### Bước 6 — Kiểm tra lại và lưu bằng chứng

So số dòng, số khóa riêng biệt, tổng KPI theo từng lát cắt, số bản ghi bị loại/cách ly, tỷ lệ lỗi, lịch sử nguồn và kết quả đối soát. Đảm bảo chạy lại quy trình với cùng snapshot cho kết quả như cũ.

## 5. Chọn quy tắc loại trùng theo câu hỏi nghiệp vụ

| Quy tắc | Dùng khi | Không nên dùng khi |
|---|---|---|
| **Giữ một lần nhận của cùng sự kiện** (*idempotent event dedup*) | Nguồn bảo đảm cùng `source_event_id` và cùng payload là một sự kiện gửi lại | Cùng `event_id` có nội dung khác nhau; chưa làm rõ nguồn |
| **Giữ bản hiện hành mới nhất theo thứ tự đáng tin** | Cần bảng một dòng/thực thể, có `source_sequence` hoặc mốc hiệu lực đủ để chọn duy nhất | Chỉ có `ingested_at`; hai bản cùng thứ tự/thời điểm mà nội dung khác |
| **Giữ bản đầu hợp lệ** | Dữ liệu là sự kiện tạo duy nhất, quy tắc nghiệp vụ không cho thay đổi | Thực thể có trạng thái cập nhật, hoàn tiền hay chỉnh sửa |
| **Hợp nhất các trường** (*survivorship*) | Hồ sơ khách hàng nhiều nguồn, đã định nghĩa nguồn ưu tiên theo từng trường và quy tắc thời gian | Tự lấy trường không rỗng ở bất kỳ bản nào, tạo hồ sơ chưa từng tồn tại |
| **Lưu lịch sử (SCD/event history)** | Cần giải thích trạng thái và thuộc tính tại các thời điểm khác nhau | Muốn đếm thực thể hiện hành trực tiếp từ toàn bộ lịch sử mà không lọc phiên bản |
| **So khớp gần đúng và xác minh** | ID thiếu, tên/địa chỉ có biến thể hoặc dữ liệu nhập tay | Dùng điểm tương đồng tự động xóa người/đơn không có bằng chứng |
| **Cách ly để xử lý xung đột** | Hai ứng viên cùng độ ưu tiên nhưng khác trạng thái/số tiền, thiếu thứ tự nguồn | Cần phát hành báo cáo chính thức khi xung đột quan trọng chưa được xử lý |

### 5.1. Thế nào là thứ tự chọn bản ghi đáng tin?

Tùy hệ thống, có thể thống nhất quy tắc ưu tiên như:

1. Chỉ xét bản ghi từ **nguồn có thẩm quyền**, hợp lệ theo schema và chính sách dữ liệu.
2. Nếu nguồn cung cấp `source_version`/`sequence` có đảm bảo thứ tự, chọn phiên bản cao nhất đã xác thực.
3. Nếu không có sequence, dùng `effective_at`/`source_updated_at` **chỉ khi nguồn cam kết ý nghĩa thời gian đó đủ để xác định bản mới hơn**.
4. Nếu vẫn có nhiều dòng ngang thứ tự nhưng nội dung khác, **chưa có người thắng**: cách ly và xin quy tắc bổ sung.
5. Chỉ sau khi các giá trị nghiệp vụ đã hòa hợp mới dùng khóa ổn định như `event_id` để chọn **một bản vật lý** trong các bản hoàn toàn tương đương.

Một phép sắp xếp `ORDER BY updated_at DESC, ingested_at DESC` có thể cho kết quả ổn định nhưng **chưa chứng minh kết quả đúng về nghiệp vụ**. Bản được nạp muộn nhất không nhất thiết là bản có hiệu lực mới nhất.

### 5.2. Khi cần hợp nhất khách hàng

Việc hai dòng có cùng số điện thoại chưa đủ để kết luận cùng khách hàng: người thân có thể dùng chung số, hoặc số cũ được cấp lại. Quy trình thường cần:

- Tạo **cặp ứng viên** bằng các trường có ích (ID định danh được phép sử dụng, email đã xác minh, điện thoại, địa chỉ, tên).
- Gán mức tin cậy và kiểm tra **false positive** (gộp nhầm hai người) / **false negative** (bỏ sót cùng người).
- Đặt ngưỡng tự động, ngưỡng cần kiểm tra thủ công và ngưỡng không gộp; các ngưỡng là quyết định nghiệp vụ, cần đo trên mẫu gán nhãn.
- Tạo **ID chuẩn/master ID** và bảng ánh xạ từ ID nguồn, vẫn giữ bản gốc và chứng cứ; xác định nguồn ưu tiên cho từng trường.
- Kiểm tra quyền truy cập và giới hạn sử dụng thông tin cá nhân, tránh phát tán dữ liệu khi đối sánh.

**Không ghi đè ID gốc bằng một ID suy đoán** mà không lưu bảng ánh xạ và khả năng đảo quyết định khi phát hiện gộp sai.

## 6. Ví dụ xuyên suốt: sự kiện đơn hàng đến trùng và cập nhật trạng thái

Đây là **dữ liệu giả lập độc lập** để minh họa quy tắc. Hệ thống nguồn là `ERP_A`, mỗi sự kiện có `source_event_id`, một đơn có thể phát sinh nhiều sự kiện. Tất cả số tiền là VND; `source_updated_at_utc` là thời gian cập nhật tại hệ thống nguồn (UTC). Giả sử nguồn cho phép phát hành trạng thái `CANCELLED` để đảo trạng thái đơn sau khi báo hoàn tất. Không suy diễn quy tắc này cho mọi ERP thực tế.

| raw_row_id | source_event_id | order_id | source_updated_at_utc | status | amount_vnd | Ghi chú |
|---|---|---|---|---|---:|---|
| R01 | EV-101-A | O-101 | 2026-11-01 02:00 | COMPLETED | 600.000 | Sự kiện nguồn |
| R02 | EV-101-A | O-101 | 2026-11-01 02:00 | COMPLETED | 600.000 | Cùng nội dung R01, được nạp lại |
| R03 | EV-102-A | O-102 | 2026-11-02 02:00 | PENDING | 400.000 | Trạng thái đầu |
| R04 | EV-102-B | O-102 | 2026-11-02 04:00 | COMPLETED | 400.000 | Cập nhật hợp lệ |
| R05 | EV-103-A | O-103 | 2026-11-03 02:00 | COMPLETED | 200.000 | Đơn riêng |
| R06 | EV-104-A | O-104 | 2026-11-03 02:00 | COMPLETED | 200.000 | Đơn riêng, trùng số tiền với R05 |
| R07 | EV-105-A | O-105 | 2026-11-04 03:00 | COMPLETED | 300.000 | Hai bản cùng thời gian, khác tiền |
| R08 | EV-105-B | O-105 | 2026-11-04 03:00 | COMPLETED | 350.000 | Chưa rõ bản nào có hiệu lực |
| R09 | EV-106-A | O-106 | 2026-11-05 01:00 | COMPLETED | 500.000 | Trạng thái cũ |
| R10 | EV-106-B | O-106 | 2026-11-05 03:00 | CANCELLED | 500.000 | Trạng thái mới hơn |

Trong bảng trên, R01 và R02 có cùng payload nghiệp vụ; thời gian nạp không thể hiện vì chỉ đóng vai trò chứng cứ về việc phát lại, không dùng để xếp thứ tự nghiệp vụ.

### 6.1. Phân loại và lựa chọn

| Nhóm | Phân tích | Quyết định |
|---|---|---|
| **O-101** | Hai dòng R01, R02 cùng `source_event_id` và payload | Giữ **một sự kiện** EV-101-A trong lớp sự kiện đã làm sạch, lưu nhận diện hai lần nạp |
| **O-102** | Hai `event_id` khác nhau, R04 có thời điểm nguồn sau R03 | Giữ **cả hai sự kiện lịch sử**; bảng đơn hiện hành chọn trạng thái `COMPLETED` từ R04 |
| **O-103, O-104** | Hai đơn khác ID, dù cùng tiền và thời điểm | Giữ cả hai |
| **O-105** | Hai sự kiện khác nhau có cùng thời điểm nguồn nhưng khác `amount_vnd` | **Cách ly xung đột**, yêu cầu sequence/chứng cứ từ nguồn; không tự chọn R08 chỉ vì số tiền cao hơn |
| **O-106** | R10 mới hơn R09 theo thời điểm nguồn được chấp thuận | Giữ lịch sử; bảng hiện hành là `CANCELLED`; không tính như đơn hoàn tất |

Sau khi loại **chỉ bản sao kỹ thuật**, có **9 sự kiện duy nhất** từ 10 dòng thô. Có **6 mã đơn**; ở lớp đơn hiện hành, 4 đơn hoàn tất không tranh chấp là O-101, O-102, O-103, O-104; O-106 ở trạng thái hủy; O-105 đang xung đột.

Tổng `amount_vnd` của **4 đơn hoàn tất không tranh chấp**:

\[
600.000+400.000+200.000+200.000=\boxed{1.400.000\ \text{VND}}
\]

**1.400.000 VND chỉ là số kiểm tra phần không tranh chấp, chưa phải tổng doanh thu chính thức của toàn bộ sáu đơn.** Vì còn O-105 chưa xác định được bản hiện hành, pipeline phải đánh dấu không đạt và tạm chặn báo cáo chính thức theo chính sách chất lượng của ví dụ.

Nếu sau điều tra, hệ thống có thẩm quyền xác nhận **EV-105-B trị giá 350.000 VND** là phiên bản hợp lệ, bảng hiện hành sẽ có **5 đơn COMPLETED, 1 đơn CANCELLED**; tổng của 5 đơn hoàn tất là:

\[
1.400.000+350.000=\boxed{1.750.000\ \text{VND}}
\]

Nếu chủ sở hữu xác nhận bản 300.000 VND mới đúng, kết quả tương ứng là **1.700.000 VND**. Không thể tự suy ra phương án nào được chọn từ tập dữ liệu mẫu.

### 6.2. Vì sao `DISTINCT order_id` không giải quyết bài toán?

- `COUNT(DISTINCT order_id)` trên dữ liệu thô trả về **6**, nhưng không cho biết có bao nhiêu đơn hiện hành `COMPLETED`.
- `SELECT DISTINCT *` có thể giữ cả R01 và R02 vì khác `raw_row_id` hoặc `ingested_at`.
- `SELECT DISTINCT order_id, amount_vnd` vẫn còn hai dòng O-105 vì số tiền khác nhau; không xác định được bản nào đúng.
- `GROUP BY order_id; MAX(amount_vnd)` tùy tiện chọn 350.000 cho O-105, đồng thời có thể sai hoàn toàn với điều chỉnh giảm tiền hoặc trạng thái hủy.

Phép **khử bản sao sự kiện** và phép **chọn phiên bản hiện hành của đơn** là hai bước riêng biệt.

## 7. Thiết kế pipeline có thể tái lập và truy vết

~~~text
Nguồn sự kiện ERP / API / CDC
             |
       RAW bất biến (lưu lần nhận)
             |
  Kiểm tra khóa + schema + payload
             |
       Phân loại trùng
       /        |         \
   Bản sao   Lịch sử    Xung đột
       |        |         |
  Khử delivery |      Quarantine + báo lỗi
       \        |         /
      Sự kiện hợp lệ đã chuẩn hóa
             |
    Quy tắc chọn phiên bản hiện hành
             |
     Đối soát KPI, kiểm tra chất lượng
             |
       Dataset được chứng nhận
             |
  Excel / Power BI / Tableau / Looker
~~~

**RAW bất biến:** lưu đầy đủ lần nhận để truy vết, kể cả bản trùng về giao nhận; giới hạn truy cập và lưu giữ theo chính sách. **Staging sạch:** chỉ một biểu diễn chuẩn cho mỗi sự kiện hợp lệ. **Bảng hiện hành:** chỉ một bản đã được quyết định cho mỗi đơn, có thông tin `winning_event_id` và thời điểm hiệu lực. **Lịch sử:** vẫn lưu các thay đổi trạng thái để kiểm toán. **Quarantine:** lưu khóa, hai ứng viên, loại xung đột, bằng chứng và người/nhóm xử lý.

### 7.1. Hồ sơ quy tắc loại trùng nên có

| Trường | Nội dung minh họa |
|---|---|
| Mã quy tắc | `DEDUP-ORDER-01`, phiên bản `v1` |
| Phạm vi | Dữ liệu đơn `ERP_A`, bảng sự kiện và bảng đơn hiện hành |
| Khóa sự kiện | `source_system + source_event_id` |
| Khóa đơn | `source_system + order_id` |
| Thứ tự phiên bản | `source_sequence` đã xác thực; nếu không có, dùng `source_updated_at_utc` khi được nguồn bảo đảm; đồng thứ tự nhưng khác payload thì cách ly |
| Điều kiện hợp lệ | Khóa không rỗng, kiểu tiền hợp lệ, trạng thái thuộc danh mục, thời gian đọc được và đúng phạm vi nguồn |
| Chính sách giữ/lọc | Giữ một bản giao nhận của sự kiện giống nhau; giữ đầy đủ lịch sử; chỉ chuyển bản hiện hành không tranh chấp sang báo cáo |
| Trường hợp ngoại lệ | Khóa thiếu, cùng event ID khác payload, hai ứng viên hiện hành đồng thời gian nhưng khác số tiền |
| Người duyệt | Chủ sở hữu dữ liệu đơn/KPI; đội dữ liệu triển khai |
| Dấu vết | `raw_row_id`, `event_id`, `snapshot_id`, `rule_version`, quyết định xử lý xung đột |

Quy tắc cần có **version**: thay đổi từ “theo `updated_at`” sang “theo `source_sequence`” có thể làm thay kết quả lịch sử và KPI, vì vậy phải thử tác động và phê duyệt trước khi phát hành.

## 8. SQL minh họa: tách bản sao sự kiện khỏi xung đột phiên bản

Giả sử `staging_order_events` chứa các cột: `raw_row_id`, `source_system`, `source_event_id`, `order_id`, `status`, `amount_vnd`, `source_updated_at_utc`, `ingested_at_utc` và `payload_hash`. Các khóa bắt buộc đã qua kiểm tra `NOT NULL` và thời gian cập nhật nguồn đã được xác minh là thước đo thứ tự hợp lệ khi **không có sequence**.

**Bước A — Chặn xung đột cùng mã sự kiện.** Hai lần giao nhận cùng `source_event_id` phải có cùng payload nghiệp vụ:

~~~sql
SELECT
    source_system,
    source_event_id,
    COUNT(*) AS delivery_count,
    COUNT(DISTINCT payload_hash) AS different_payloads
FROM staging_order_events
GROUP BY source_system, source_event_id
HAVING COUNT(DISTINCT payload_hash) > 1;
~~~

Nếu truy vấn có kết quả, **dừng bước công bố** và xử lý nguồn. Cần kiểm tra `payload_hash IS NULL` riêng trước đó vì `COUNT(DISTINCT ...)` bỏ qua `NULL`; cách tạo hash phải nhất quán, dựa trên trường nghiệp vụ cần kiểm tra, tránh đưa `ingested_at_utc` vào hash của sự kiện.

**Bước B — Giữ một sự kiện và phát hiện đồng thời gian ở bản hiện hành.** Ví dụ dạng SQL có hàm cửa sổ:

~~~sql
WITH numbered_deliveries AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, source_event_id
            ORDER BY ingested_at_utc ASC, raw_row_id ASC
        ) AS delivery_rank
    FROM staging_order_events e
),
unique_events AS (
    SELECT *
    FROM numbered_deliveries
    WHERE delivery_rank = 1
),
with_latest_time AS (
    SELECT
        u.*,
        MAX(source_updated_at_utc) OVER (
            PARTITION BY source_system, order_id
        ) AS latest_source_updated_at
    FROM unique_events u
),
latest_candidates AS (
    SELECT *
    FROM with_latest_time
    WHERE source_updated_at_utc = latest_source_updated_at
),
ambiguous_orders AS (
    SELECT source_system, order_id
    FROM latest_candidates
    GROUP BY source_system, order_id
    HAVING COUNT(*) > 1
)
SELECT
    c.source_system,
    c.order_id,
    c.source_event_id AS winning_event_id,
    c.source_updated_at_utc,
    c.status,
    c.amount_vnd
FROM latest_candidates c
WHERE NOT EXISTS (
    SELECT 1
    FROM ambiguous_orders a
    WHERE a.source_system = c.source_system
      AND a.order_id = c.order_id
);
~~~

**Điều kiện áp dụng:** Trước Bước B đã xử lý lỗi trùng khóa sự kiện nhưng khác payload, dữ liệu thiếu khóa và sai kiểu. `raw_row_id` phải có thứ tự ổn định để hai lần chạy chọn cùng một bản vật lý trong những lần giao nhận có nội dung **giống hệt**; việc chọn bản giao nhận không quyết định bản nghiệp vụ mới nhất. Với dữ liệu ví dụ, `ambiguous_orders` phải chứa **O-105**. Truy vấn cuối chỉ tạo **tập đơn hiện hành không tranh chấp**; công việc vận hành cần ghi các dòng bị loại vào bảng cách ly, báo lỗi và chặn chứng nhận nếu còn xung đột quan trọng.

Nếu dữ liệu có `source_sequence` đáng tin, hãy thiết kế việc xác định bản hiện hành theo **sequence** thay vì timestamp, rồi áp dụng kiểm tra trùng thứ tự tương tự. Mỗi công cụ quản trị SQL có thể khác nhau về kiểu thời gian, so sánh `NULL`, cú pháp và tối ưu; xác minh trước khi dùng trong sản xuất.

### 8.1. Kiểm tra tổng trước và sau khi loại trùng

Không nên chỉ đối chiếu `COUNT(*)`. Với bảng đơn hiện hành:

- Kiểm tra `COUNT(*) = COUNT(DISTINCT (source_system, order_id))` theo cách viết tương thích hệ quản trị SQL.
- Kiểm tra có bao nhiêu đơn bị **CANCELLED**, **COMPLETED**, thiếu trạng thái hoặc còn cách ly.
- Tính doanh thu từ **các đơn ở trạng thái và phạm vi được phép tính**; không cộng `amount_vnd` của mọi sự kiện lịch sử.
- Đối soát theo kỳ, cửa hàng, kênh, trạng thái và nguồn. Giữ chênh lệch có giải thích; không để tổng hợp che lỗi từng nhóm.
- Cần xác định riêng cách tính **doanh thu ghi nhận kế toán**, hoàn tiền muộn và hoàn tác đơn; số tiền ví dụ ở trên chỉ dùng để kiểm tra logic dedup.

## 9. Triển khai trong Excel, Power Query và các công cụ BI

### 9.1. Excel và Power Query

Trong Excel, **Remove Duplicates** xóa dòng theo tập cột chọn. Hãy dùng nó với **khóa đã kiểm tra** và **bản sao đã được lưu an toàn**, không dùng ngay trên tập dữ liệu gốc khi chưa rõ loại trùng.

Quy trình Power Query thường gồm:

1. Nạp bản nguồn có mã dòng, mã hệ thống, mã sự kiện, mã đơn và dấu thời gian; giữ lại cột truy vết.
2. Chuẩn hóa kiểu và định dạng; kiểm tra `NULL` hoặc khóa rỗng.
3. **Group By** khóa sự kiện để đếm lần nhận và kiểm tra các trường payload; đưa trường hợp khác payload vào tập lỗi.
4. Trong nhóm các lần nhận tương đương, chọn một bản có tiêu chí xác định và kiểm tra kết quả sau refresh; nếu cần thứ tự chặt chẽ, sử dụng ID/version ổn định từ nguồn.
5. Tạo nhóm theo khóa đơn, kiểm tra thứ tự cập nhật; xử lý nhóm có nhiều ứng viên mới nhất theo chính sách.
6. Chỉ nạp bảng hiện hành đạt chất lượng để làm PivotTable hoặc dashboard; lưu bảng lỗi và số liệu kiểm tra tách biệt.

**Cảnh giác thứ tự khi Remove Duplicates:** các bước sắp xếp và loại trùng có thể được đẩy về hệ thống nguồn (*query folding*). Không nên dựa vào giả định rằng “dòng trên cùng trong giao diện sẽ luôn được giữ” để giải quyết xung đột nghiệp vụ. Cần quy tắc ổn định dựa trên trường nguồn và kiểm tra sau khi tải lại.

### 9.2. Power BI, Tableau và Looker

| Công cụ | Cách tổ chức phù hợp | Sai lầm cần tránh |
|---|---|---|
| **Power BI** | Làm sạch trong Power Query hoặc warehouse trước khi tạo semantic model; chỉ đưa fact ở mức hạt đã chốt vào measure KPI | Dùng `DISTINCTCOUNT(order_id)` rồi cho rằng doanh thu bị nhân từ JOIN cũng được sửa |
| **Tableau** | Kết nối với dữ liệu đã chuẩn hóa/chứng nhận; kiểm tra mức hạt, quan hệ và các aggregation theo nhu cầu | Dùng biểu đồ chỉ hiển thị bản duy nhất mà không kiểm soát số dòng trong nguồn |
| **Looker** | Xây Explore/measure trên mô hình và quan hệ đáng tin; có kiểm tra uniqueness ở khóa dimension/fact | Dùng tùy chọn join/measure để che nguồn trùng thay vì giải quyết xung đột và lineage |
| **Excel** | Dùng Power Query, bảng đối soát và PivotTable trên dataset đã có quy tắc loại trùng | `Remove Duplicates` theo tên/số tiền khi chưa kiểm chứng khóa nghiệp vụ |

Một hệ thống BI có thể kết nối trực tiếp warehouse hoặc qua semantic model. Dù dùng công cụ nào, **quy tắc loại trùng nên được định nghĩa một lần tại tầng dữ liệu thích hợp**, có version và được nhiều báo cáo tái sử dụng. Các measure tính lại tỷ lệ hoặc tổng từ các fact đã đúng hạt.

## 10. Kiểm tra chất lượng và đo tác động

Nên đo ít nhất các chỉ số chất lượng dưới đây cho từng lô hoặc snapshot:

| Chỉ số | Cách xác định | Mục đích |
|---|---|---|
| **Số dòng thô** | `COUNT(*)` trước xử lý | Ghi nhận phạm vi đầu vào |
| **Số lần nhận trùng sự kiện** | Tổng lần nhận trừ số `source_system + source_event_id` hợp lệ duy nhất | Phát hiện retry hoặc lỗi nạp lặp |
| **Tỷ lệ trùng sự kiện** | Số lần nhận thừa / tổng lần nhận, khi mẫu số lớn hơn 0 | Theo dõi xu hướng chất lượng ingestion |
| **Số khóa thiếu/sai** | Số bản ghi không có khóa bắt buộc hoặc vi phạm schema | Phát hiện dữ liệu không đủ nhận diện |
| **Số thực thể có nhiều phiên bản** | Số `order_id` có hơn một sự kiện riêng | Quan sát hoạt động cập nhật; **không mặc định là lỗi** |
| **Số xung đột chưa xử lý** | Số khóa có ứng viên ngang ưu tiên nhưng khác payload, thiếu quy tắc chọn | Điều kiện chặn phát hành theo mức quan trọng |
| **Sai lệch KPI** | KPI sau xử lý so với nguồn chuẩn/đối soát độc lập trong cùng kỳ, phạm vi | Phát hiện xóa nhầm hoặc đếm thừa |
| **Tính lặp lại** | Cùng đầu vào, rule version và cutoff cho cùng đầu ra, cùng số liệu | Bảo đảm tái lập được |

Với bộ mẫu mục 6, kiểm tra đầu vào phải thấy:

- **10** dòng thô; **1** lần giao nhận thừa (R02); **9** sự kiện nguồn duy nhất.
- **6** đơn riêng biệt; **3** đơn có nhiều sự kiện riêng (O-102, O-105, O-106).
- **1** đơn có xung đột chưa xử lý là O-105.
- **4** đơn hiện hành hoàn tất không tranh chấp; **1** đơn hiện hành bị hủy; tổng tạm tính của 4 đơn hoàn tất là **1.400.000 VND**.
- Sau khi O-105 được xác nhận ở mức **350.000 VND**, **5** đơn hoàn tất và tổng **1.750.000 VND**; quyết định và chứng cứ phải được lưu.

Nếu một lần chạy khác tự chọn 300.000 VND và lần kế tiếp chọn 350.000 VND từ cùng input, quy tắc hiện hành **không xác định**, ngay cả khi số dòng đầu ra vẫn bằng nhau.

### 10.1. Bộ tiêu chí chấp nhận

| Mã | Điều kiện kiểm thử | Kết quả cần có |
|---|---|---|
| **AC-01** | Nạp 10 dòng mẫu, kiểm tra khóa sự kiện | Có **9** sự kiện duy nhất và đúng **1** bản sao giao nhận R02 |
| **AC-02** | Giữ lịch sử O-102 | Còn cả sự kiện PENDING và COMPLETED; bảng hiện hành là **COMPLETED, 400.000 VND** |
| **AC-03** | Kiểm tra O-103 và O-104 | Hai đơn được giữ riêng, dù cùng **200.000 VND** và cùng timestamp |
| **AC-04** | Xét O-105 trước khi có thông tin bổ sung | Có **1** xung đột; không tự chọn 300.000 hoặc 350.000 và không chứng nhận số liệu chính thức |
| **AC-05** | Xét O-106 theo thứ tự cập nhật nguồn đã chấp thuận | Bảng hiện hành là **CANCELLED**, không tính 500.000 VND vào tổng đơn hoàn tất |
| **AC-06** | Xác nhận có thẩm quyền rằng EV-105-B là phiên bản đúng | Bảng hiện hành có 5 đơn hoàn tất, doanh thu kiểm tra **1.750.000 VND**; lưu lý do xử lý |
| **AC-07** | Gửi hai payload khác nhau với cùng `source_event_id` | Báo xung đột và ngăn phát hành; không chọn theo thời gian nạp |
| **AC-08** | Chạy lại cùng snapshot và cùng phiên bản quy tắc | Danh sách thắng/thua, số cách ly và kết quả KPI **không đổi** |
| **AC-09** | Cho một đơn có hai dòng sản phẩm rồi nối với bảng đơn | Tổng số tiền đơn không bị nhân đôi; phép đối soát trước/sau JOIN đạt |
| **AC-10** | Thay đổi quyền để quản lý chỉ được xem một cửa hàng | Báo cáo tổng và xuất dữ liệu chỉ sử dụng các đơn trong phạm vi được phép; không lộ dữ liệu đã cách ly |

Mỗi AC cần lưu **bộ dữ liệu thử, phiên bản rule, snapshot, kết quả mong đợi, kết quả thực tế, PASS/FAIL/BLOCKED và bằng chứng**. Riêng kiểm tra xung đột, việc không phát hành số liệu sai là hành vi đúng; không nhất thiết phải tạo một dòng “thắng” cho mọi khóa.

## 11. Kiểm soát vận hành để lỗi trùng không quay lại

- **Nạp idempotent:** nếu API hoặc CDC gửi lại cùng `source_event_id` và payload, xử lý lại không làm tăng số sự kiện nghiệp vụ hoặc doanh thu.
- **Khóa và ràng buộc:** đặt uniqueness trên đúng hạt khi khả thi; kiểm tra null và bản ghi ngoài miền hợp lệ trước khi nhập vùng chuẩn.
- **Giám sát theo lô:** theo dõi tỷ lệ trùng, xung đột, độ trễ và số bản ghi bị cách ly; cảnh báo khi vượt ngưỡng được phê duyệt.
- **Không xóa dấu vết:** lưu raw, ID gốc, phiên bản rule, lý do loại/cách ly và liên kết từ bản hiện hành tới sự kiện thắng.
- **Kiểm soát thay đổi:** khi nguồn thêm trường hoặc đổi logic trạng thái, kiểm thử lại quy tắc và các KPI phụ thuộc.
- **Phân quyền:** bản ghi cách ly có thể chứa dữ liệu nhạy cảm; chỉ người được cấp quyền được xem và giải quyết.
- **Cơ chế sửa và chạy lại:** khi phát hiện gộp sai, có thể tái tạo tập chuẩn từ raw và áp lại quy tắc đã phê duyệt; không sửa thủ công KPI để bù lỗi.

**Lưu ý:** Sau khi sửa quy tắc, phải quyết định phạm vi backfill và ảnh hưởng tới báo cáo lịch sử. Số liệu đã công bố có thể cần phát hành phiên bản điều chỉnh có giải trình, thay vì âm thầm đổi con số cũ.

## 12. Bài tập vận dụng: chọn bản đúng cho hóa đơn

Một hệ thống thanh toán cung cấp **bộ dữ liệu độc lập** dưới đây. Mỗi dòng là một sự kiện; `event_id` là mã sự kiện do nguồn cấp, `updated_at` là thời gian hiệu lực UTC. Giả sử với cùng hóa đơn, thời điểm mới hơn quyết định phiên bản hiện hành nếu không có xung đột. Giá trị tiền là VND; chỉ hóa đơn hiện hành `PAID` được tính trong báo cáo thu tiền.

| raw_id | event_id | invoice_id | updated_at (UTC) | status | amount_vnd |
|---|---|---|---|---|---:|
| P01 | E-01-A | INV-01 | 2026-12-01 01:00 | OPEN | 100.000 |
| P02 | E-01-B | INV-01 | 2026-12-01 03:00 | PAID | 100.000 |
| P03 | E-02-A | INV-02 | 2026-12-01 04:00 | PAID | 150.000 |
| P04 | E-02-A | INV-02 | 2026-12-01 04:00 | PAID | 150.000 |
| P05 | E-03-A | INV-03 | 2026-12-01 05:00 | PAID | 200.000 |
| P06 | E-04-A | INV-04 | 2026-12-01 05:00 | PAID | 200.000 |
| P07 | E-05-A | INV-05 | 2026-12-01 06:00 | PAID | 100.000 |
| P08 | E-05-B | INV-05 | 2026-12-01 06:00 | PAID | 120.000 |

**Yêu cầu:**

1. Xác định số dòng thô, số sự kiện duy nhất và số hóa đơn riêng; chỉ rõ bản sao kỹ thuật.
2. Nêu vì sao INV-01 có hai sự kiện mà không nên xóa cả lịch sử; vì sao INV-03 và INV-04 không được gộp dù bằng tiền và thời điểm.
3. Xác định hóa đơn hiện hành có thể chốt ngay, hóa đơn phải cách ly và tổng thu tiền **không tranh chấp**.
4. Nếu chủ dữ liệu xác nhận E-05-B là bản hợp lệ, tính tổng thu tiền sau xác nhận.
5. Viết hai tiêu chí chấp nhận: một tiêu chí ngăn chọn bản mới nhất theo thời gian nạp tùy tiện và một tiêu chí kiểm tra tính lặp lại của pipeline.

### Gợi ý tự đối chiếu

- Có **8 dòng thô**, **7 sự kiện riêng** vì P04 là bản sao P03, và **5 hóa đơn**.
- INV-01 có OPEN rồi PAID hợp lệ; giữ lịch sử, bảng hiện hành dùng P02. INV-03 và INV-04 có ID hóa đơn khác nhau nên được giữ riêng.
- Chưa có chứng cứ chọn giữa P07 và P08 vì cùng thời điểm nguồn, khác tiền: cách ly **INV-05**. Bốn hóa đơn PAID không tranh chấp là INV-01, INV-02, INV-03, INV-04; tổng **100.000 + 150.000 + 200.000 + 200.000 = 650.000 VND**. Chưa công bố đây là tổng chính thức của toàn bộ năm hóa đơn.
- Nếu E-05-B được xác nhận, tổng là **650.000 + 120.000 = 770.000 VND**. Nếu E-05-A đúng thì tổng sẽ là **750.000 VND**.
- Tiêu chí chấp nhận phải yêu cầu **đúng bằng chứng nguồn**, chặn trường hợp đồng thời gian không thể quyết định, và bảo đảm cùng input + cùng rule version cho cùng output.

## 13. Checklist trước khi dùng dữ liệu đã loại trùng

- [ ] Đã mô tả rõ **mỗi dòng biểu diễn điều gì** ở bảng nguồn và bảng đích?
- [ ] Đã chọn khóa sự kiện, khóa thực thể, namespace và quy tắc xử lý `NULL`?
- [ ] Đã phân biệt bản giao nhận trùng với các phiên bản cập nhật hợp lệ?
- [ ] Đã kiểm tra những cặp giống số tiền/thời gian nhưng **khác mã hợp lệ**?
- [ ] Quy tắc giữ bản dựa trên thời điểm hoặc sequence **có thẩm quyền nguồn xác nhận**?
- [ ] Trường hợp cùng thứ tự nhưng khác payload có được cách ly và báo lỗi?
- [ ] Lịch sử thay đổi có được bảo toàn khi tạo bảng hiện hành?
- [ ] Có đối soát số dòng, khóa, trạng thái và KPI trước/sau xử lý?
- [ ] Có kiểm tra JOIN nhiều-nhiều, đếm distinct và quyền dữ liệu nhạy cảm?
- [ ] Cùng snapshot và rule version có cho ra kết quả như cũ khi chạy lại?
- [ ] Có thể truy vết từ bản được giữ tới dữ liệu gốc và người phê duyệt ngoại lệ?
- [ ] Đã nghiệm thu quy tắc và tác động tới báo cáo trước khi công bố?

**Nguyên tắc quan trọng nhất:** chỉ được loại một bản ghi khi có **căn cứ xác định nó là bản sao không cần thiết đối với mức hạt đang xây dựng**. Với phiên bản hợp lệ thì giữ lịch sử; với dữ liệu xung đột thì xác minh; với báo cáo BI thì kiểm tra lại **KPI và khả năng truy vết**, không chỉ kiểm tra bảng còn bao nhiêu dòng.

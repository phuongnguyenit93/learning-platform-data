# Xác định đối tượng, phạm vi, điều kiện lọc và trường hợp loại trừ

Trong **Business Intelligence (BI)**, một công thức tính đúng vẫn có thể tạo ra báo cáo sai nếu dữ liệu đầu vào gồm sai đối tượng hoặc bị lọc không nhất quán. Trước khi lập bảng tính, viết SQL, dựng mô hình dữ liệu hay thiết kế dashboard bằng Excel, Power BI, Tableau hoặc Looker, cần trả lời: **chỉ số này nói về ai/cái gì, trong phạm vi nào, lấy bản ghi nào và loại bản ghi nào vì lý do gì?** Đây là một phần bắt buộc của việc chuẩn hóa chỉ số để hỗ trợ quyết định kinh doanh.

Sau bài này, người học có thể:

- Xác định **đơn vị đo**, **đối tượng đủ điều kiện** và **mẫu số** của một chỉ số.
- Tách bạch phạm vi đo lường, bộ lọc khi phân tích và quy tắc loại trừ.
- Định nghĩa rõ thời gian, trạng thái nghiệp vụ, dữ liệu thiếu và các trường hợp biên.
- Chuyển định nghĩa sang SQL, bảng tính và dashboard; đối chiếu kết quả bằng các kiểm tra đơn giản.

## 1. Vì sao cùng một chỉ số có thể cho nhiều kết quả?

Giả sử bộ phận vận hành hỏi: **“Tỷ lệ giao hàng đúng hẹn của tháng 7 là bao nhiêu?”** Các cách hiểu sau tạo ra các con số khác nhau:

1. Đơn **được đặt** trong tháng 7, trong đó bao nhiêu đơn giao đúng hẹn?
2. Đơn **đến hạn giao** trong tháng 7, trong đó bao nhiêu đơn giao đúng hẹn?
3. Đơn **đã giao** trong tháng 7, trong đó bao nhiêu đơn giao đúng hẹn?
4. Chỉ xét đơn đã giao, rồi **loại các đơn quá hạn hoặc đã hủy** trước khi tính?

Những cách hiểu này khác nhau về tập đối tượng và mẫu số. Cách thứ tư còn có thể làm tỷ lệ tăng giả tạo vì loại chính các trường hợp vận hành kém. Việc chọn định nghĩa phải dựa trên **câu hỏi kinh doanh**, được người sở hữu chỉ số xác nhận và áp dụng giống nhau ở mọi nơi sử dụng.

### Bốn khái niệm phải phân biệt

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong chỉ số giao đúng hẹn |
|---|---|---|
| **Đối tượng (population)** | Ta đánh giá các thực thể nào? | Đơn hàng đã được xác nhận và có cam kết giao hàng. |
| **Phạm vi (scope)** | Thị trường, kênh, sản phẩm, thời kỳ, phiên bản dữ liệu nào? | Đơn thuộc thị trường Việt Nam, kênh web/app, đến hạn trong tháng 7/2026. |
| **Điều kiện lọc (filter)** | Bản ghi/nhóm nào được chọn cho phép tính hoặc lát cắt đang xem? | Chọn riêng kênh `app` trên dashboard; chỉ lấy ngày hứa giao trong kỳ. |
| **Trường hợp loại trừ (exclusion)** | Bản ghi nào không đủ tư cách tham gia KPI, vì sao? | Đơn thử nghiệm, đơn xác nhận gian lận hoặc đơn chưa từng được chốt. |

**Lưu ý:** Một tiêu chí có thể được triển khai bằng câu lệnh `WHERE` nhưng về mặt nghiệp vụ lại là **phạm vi** hoặc **loại trừ**. Không nên dùng từ “lọc” thay cho việc giải thích mục đích của tiêu chí.

## 2. Xác định đối tượng và cấp độ dữ liệu

### 2.1. Bắt đầu từ quyết định cần hỗ trợ

Viết câu hỏi kinh doanh thành một phát biểu kiểm tra được, chẳng hạn: “Trong các đơn hàng mà doanh nghiệp **đã cam kết giao** và có **ngày hứa giao thuộc tháng báo cáo**, tỷ lệ hoàn thành đúng hoặc trước ngày cam kết là bao nhiêu?”

Từ câu này, xác định:

- **Thực thể:** đơn hàng, không phải khách hàng, mặt hàng, lượt giao hay sự kiện trạng thái.
- **Đơn vị đếm:** một `order_id` hợp lệ được tính **một lần**.
- **Điều kiện đủ tư cách:** đã xác nhận đơn và phát sinh cam kết giao.
- **Kết quả cần đo:** giao thành công đúng hạn; đơn chưa giao hay giao trễ là kết quả không đạt.

Đây là quyết định về **grain** (cấp độ một dòng dữ liệu). Nếu bảng `order_items` có ba dòng cho một đơn hàng, `COUNT(*)` trên bảng đó sẽ đếm đơn ba lần. Tương tự, bảng lịch sử trạng thái có nhiều sự kiện cho một `order_id` phải được đưa về một bản ghi đại diện theo quy tắc rõ ràng trước khi tính.

| Câu hỏi | Grain phù hợp | Rủi ro thường gặp |
|---|---|---|
| Bao nhiêu đơn giao đúng hẹn? | 1 dòng/đơn hàng | Một đơn có nhiều sản phẩm bị đếm lặp. |
| Bao nhiêu khách mua lại? | 1 dòng/khách trong kỳ phân tích | Nhầm số đơn lặp với số khách lặp. |
| Tỷ lệ chuyển đổi truy cập → mua? | Phiên truy cập hoặc người dùng, tùy định nghĩa | Trộn số phiên ở mẫu số với số người ở tử số. |
| Doanh thu thuần? | Dòng giao dịch hoặc dòng đơn với quy tắc hoàn trả | Cộng cả giao dịch gốc và bản ghi nhân đôi. |

### 2.2. Xác định người/bản ghi đủ điều kiện trước khi đếm

Với tỷ lệ, cần phát biểu mẫu số trước tử số:

\[
\text{Tỷ lệ đạt} = \frac{\text{Số đối tượng đủ điều kiện và đạt}}{\text{Tổng số đối tượng đủ điều kiện}} \times 100\%
\]

Tử số phải là **tập con của mẫu số**, cùng grain, cùng phạm vi và cùng thời điểm chốt dữ liệu. Với chỉ số đếm hoặc tổng, vẫn cần xác định tập đối tượng đủ điều kiện trước khi `COUNT`/`SUM`.

## 3. Chốt phạm vi thời gian, không gian và trạng thái

Một bản mô tả chỉ ghi “tháng 7, thị trường Việt Nam” là chưa đủ. Cần chỉ ra:

| Chiều phạm vi | Quyết định cần chốt | Ví dụ |
|---|---|---|
| **Mốc thời gian nghiệp vụ** | Dùng ngày tạo, ngày thanh toán, ngày hứa giao hay ngày hoàn thành? | Phân nhóm đơn theo **ngày hứa giao**. |
| **Ranh giới kỳ** | Có tính ngày đầu/cuối? Dùng múi giờ nào? | Từ `2026-07-01` (bao gồm) đến `2026-08-01` (không bao gồm), theo `Asia/Ho_Chi_Minh`. |
| **Thời điểm chốt dữ liệu (as-of)** | Báo cáo dùng dữ liệu đã biết vào lúc nào? | 00:00 ngày 02/08/2026 giờ Việt Nam. |
| **Không gian, tổ chức** | Thị trường theo địa chỉ giao, pháp nhân bán hay vùng vận hành? | `market = 'VN'` ghi nhận khi xác nhận đơn. |
| **Kênh** | Kênh nào thuộc phạm vi? | `web`, `app`; không gồm `marketplace`. |
| **Trạng thái hợp lệ** | Trạng thái nào tạo ra cam kết hoặc hoàn thành? | Đã xác nhận đơn; giao thành công là có ngày giao thực tế. |

Đối với timestamp lưu bằng UTC, hãy chuyển về **múi giờ nghiệp vụ** rồi mới lấy ngày. Dùng khoảng thời gian **nửa mở** (`>=` đầu kỳ và `<` đầu kỳ sau) để không bỏ sót bản ghi có giờ/phút/giây. Nếu cam kết là “trước 18:00” thay vì “trong ngày”, phải so sánh timestamp chính xác; không thay bằng phép so ngày.

Các trường có thể thay đổi theo thời gian như kênh quy thuộc, vùng phụ trách, trạng thái khách hàng hay ngày hứa giao cũng cần quy tắc **lấy giá trị tại thời điểm nào**. Ví dụ này dùng ngày hứa giao đã cam kết **khi chốt đơn**, tránh việc sửa cam kết sau khi trễ hạn để làm tỷ lệ đẹp hơn.

## 4. Thiết kế quy tắc lọc và loại trừ có thể kiểm toán

Để tránh hai người lập báo cáo chọn dữ liệu khác nhau, mỗi điều kiện nên có **lý do kinh doanh, trường nguồn, thời điểm áp dụng và cách xử lý giá trị thiếu**.

| Nhóm quy tắc | Cách xử lý | Ví dụ và lý do |
|---|---|---|
| **Phạm vi cố định** | Giữ các bản ghi thuộc phạm vi KPI | `market = 'VN'`, `channel IN ('web','app')`. |
| **Điều kiện gia nhập mẫu số** | Chỉ nhận đối tượng phát sinh trách nhiệm cần đánh giá | `accepted_at IS NOT NULL` và có ngày hứa giao hợp lệ. |
| **Loại trừ nghiệp vụ** | Loại khỏi cả tử số lẫn mẫu số, ghi mã lý do | Đơn test hoặc gian lận đã xác nhận: không đại diện vận hành thông thường. |
| **Lát cắt phân tích** | Chia nhỏ mẫu số **sau khi** áp dụng định nghĩa chung | Người xem chọn kênh `app` để so sánh với `web`. |
| **Kết quả không đạt** | **Giữ trong mẫu số**, tử số bằng 0 | Đơn giao muộn, chưa giao, hoặc hủy sau khi đã xác nhận mà không thực hiện cam kết. |
| **Lỗi chất lượng dữ liệu** | Cách ly/đối soát theo chính sách, không tự suy diễn | Trùng `order_id`, ngày cam kết thiếu, cờ gian lận chưa xác định. |

Đặc biệt cần tách **“chưa có ngày giao vì thực sự chưa giao”** khỏi **“không có ngày giao do hệ thống chưa đồng bộ”**. Trường hợp đầu là kết quả chưa đạt tại thời điểm chốt; trường hợp sau là vấn đề chất lượng dữ liệu cần xử lý. Việc bỏ tất cả giá trị `NULL` khỏi mẫu số sẽ che khuất vấn đề cả về vận hành lẫn dữ liệu.

Nếu một đơn vi phạm nhiều tiêu chí, nên lưu **một lý do loại trừ chính theo thứ tự ưu tiên** để tổng số đối soát được, đồng thời có thể lưu nhiều cờ nguyên nhân phục vụ điều tra. Mọi thay đổi quy tắc phải có người phê duyệt và phiên bản định nghĩa.

## 5. Ví dụ xuyên suốt: tỷ lệ giao đúng hẹn tháng 7/2026

Giả định một doanh nghiệp bán lẻ muốn đánh giá khả năng thực hiện **cam kết giao hàng**, với đặc tả KPI như sau:

| Thuộc tính | Định nghĩa chính thức trong ví dụ |
|---|---|
| Tên chỉ số | `on_time_delivery_rate` — Tỷ lệ đơn giao đúng hẹn. |
| Grain | Một dòng trên mỗi `order_id` trong bảng `order_snapshot`; đơn có nhiều mặt hàng vẫn tính một lần. |
| Mẫu số | Đơn đã xác nhận, thuộc `VN`, đến từ `web`/`app`, ngày hứa giao trong tháng 7/2026; không phải đơn test/gian lận đã xác nhận. |
| Tử số | Các đơn thuộc mẫu số có `delivered_date_local` và ngày này **không sau** `promised_date_local`. |
| Cam kết | `promised_date_local` là ngày hứa giao được lưu khi chốt đơn; hoàn thành trong cùng ngày được coi là đúng hẹn. |
| Kỳ báo cáo | `[2026-07-01, 2026-08-01)` theo ngày hứa giao tại Việt Nam. |
| Ảnh chụp dữ liệu | Dữ liệu trạng thái đã biết tại `2026-08-02 00:00:00 +07:00`; báo cáo này được đóng băng theo phiên bản đó. |
| Loại trừ | Chưa chốt đơn, đơn test, gian lận đã xác nhận, đơn ngoài kênh/thị trường/kỳ. |
| **Không** loại trừ | Giao trễ, chưa giao hoặc đã hủy **sau khi chốt đơn**: các đơn này đã phát sinh cam kết. |
| Đơn vị hiển thị | Phần trăm, hai chữ số thập phân; nếu mẫu số bằng 0 thì trả `N/A`, không tự gán 0%. |

### 5.1. Bộ dữ liệu minh họa

Đây là **dữ liệu giả định** dùng để luyện tập, không phải số liệu của một doanh nghiệp thực tế. Tất cả ngày trong bảng đã quy đổi về ngày địa phương Việt Nam. `Đã chốt = Có` nghĩa là `accepted_at` khác `NULL`; `Test` và `Gian lận` là cờ Boolean đầy đủ (`Có`/`Không`). Mỗi mã đơn xuất hiện đúng một lần trong snapshot.

| Đơn | Ngày hứa giao | Ngày giao thực tế | Kênh | Thị trường | Đã chốt | Test | Gian lận | Ghi chú |
|---|---|---|---|---|---|---|---|---|
| B01 | 03/07 | 02/07 | web | VN | Có | Không | Không | Giao sớm. |
| B02 | 04/07 | 05/07 | app | VN | Có | Không | Không | Giao trễ. |
| B03 | 06/07 | — | web | VN | Có | Không | Không | Chưa giao tại thời điểm chốt dữ liệu. |
| B04 | 08/07 | 08/07 | app | VN | Có | Không | Không | Giao trong ngày hứa. |
| B05 | 09/07 | 09/07 | web | VN | Có | **Có** | Không | Đơn thử nghiệm. |
| B06 | 12/07 | 10/07 | web | **SG** | Có | Không | Không | Ngoài thị trường. |
| B07 | 13/07 | 12/07 | app | VN | Có | Không | Không | Giao sớm. |
| B08 | 16/07 | 15/07 | web | VN | Có | Không | **Có** | Gian lận đã xác nhận. |
| B09 | 17/07 | 16/07 | **marketplace** | VN | Có | Không | Không | Ngoài kênh. |
| B10 | 19/07 | — | app | VN | Có | Không | Không | Hủy sau khi xác nhận đơn. |
| B11 | **01/08** | 31/07 | web | VN | Có | Không | Không | Đến hạn ngoài tháng 7. |
| B12 | 21/07 | 20/07 | web | VN | Có | Không | Không | Giao sớm. |
| B13 | 24/07 | 25/07 | app | VN | Có | Không | Không | Giao trễ. |
| B14 | 26/07 | — | web | VN | **Không** | Không | Không | Bản nháp, chưa phát sinh cam kết. |

**Bước 1 — Chốt mẫu số.** Loại B05 (test), B06 (ngoài thị trường), B08 (gian lận), B09 (ngoài kênh), B11 (ngoài kỳ), B14 (chưa chốt). Tập đủ điều kiện còn **8 đơn**: B01, B02, B03, B04, B07, B10, B12, B13.

**Bước 2 — Tính tử số.** B01, B04, B07, B12 giao đúng/trước ngày cam kết, tổng **4 đơn**. B02 và B13 giao trễ; B03 chưa giao; B10 hủy sau khi chốt — cả bốn vẫn thuộc mẫu số nhưng không vào tử số.

**Bước 3 — Tính tỷ lệ.**

\[
\text{Tỷ lệ giao đúng hẹn} = \frac{4}{8} \times 100\% = 50{,}00\%
\]

Nếu sai lầm chỉ giữ các đơn **đã giao**, mẫu số còn 6, dẫn đến `4/6 = 66,67%`: báo cáo sẽ đánh giá quá cao mức độ thực hiện cam kết. Nếu dùng **ngày giao thực tế** để lọc tháng 7, B11 lại bị đưa vào kỳ dù ngày hứa giao nằm trong tháng 8.

### 5.2. Triển khai SQL có thể kiểm tra

Ví dụ dùng PostgreSQL và một bảng `order_snapshot` **đã chốt đúng phiên bản dữ liệu** nêu trên, có một dòng cho mỗi `order_id`. Các cột ngày địa phương là kiểu `DATE`, còn `is_test` và `fraud_confirmed` là Boolean đã được kiểm tra **không rỗng**. Quá trình xây dựng snapshot từ lịch sử sự kiện phải bảo đảm khóa duy nhất và quy tắc lấy trạng thái tại thời điểm chốt; truy vấn sau chỉ tính KPI trên snapshot đã chuẩn hóa.

```sql
WITH eligible_orders AS (
    SELECT
        order_id,
        channel,
        promised_date_local,
        delivered_date_local
    FROM order_snapshot
    WHERE accepted_at IS NOT NULL
      AND market = 'VN'
      AND channel IN ('web', 'app')
      AND is_test IS FALSE
      AND fraud_confirmed IS FALSE
      AND promised_date_local >= DATE '2026-07-01'
      AND promised_date_local <  DATE '2026-08-01'
)
SELECT
    COUNT(*) AS eligible_orders,
    COUNT(*) FILTER (
        WHERE delivered_date_local IS NOT NULL
          AND delivered_date_local <= promised_date_local
    ) AS on_time_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE delivered_date_local IS NOT NULL
              AND delivered_date_local <= promised_date_local
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS on_time_rate_pct
FROM eligible_orders;
```

Kết quả kỳ vọng: `eligible_orders = 8`, `on_time_orders = 4`, `on_time_rate_pct = 50.00`. Biểu thức `NULLIF(COUNT(*), 0)` tránh chia cho 0; khi không có đơn đủ điều kiện, tỷ lệ trả `NULL` và giao diện hiển thị `N/A`.

Để đối soát một lát cắt, thêm `channel` vào `SELECT` và `GROUP BY channel` trên cùng tập `eligible_orders`. Khi đó:

| Kênh | Đơn đủ điều kiện | Đơn đúng hẹn | Tỷ lệ |
|---|---:|---:|---:|
| web | 3 | 2 | 66,67% |
| app | 5 | 2 | 40,00% |
| **Tổng** | **8** | **4** | **50,00%** |

Tỷ lệ tổng phải tính từ **tổng tử số / tổng mẫu số**, không lấy trung bình cộng đơn giản của `66,67%` và `40,00%`, vì hai kênh có kích thước khác nhau.

### 5.3. Chuyển định nghĩa sang Excel và công cụ BI

Trong Excel, có thể lưu một dòng/đơn trong Table, dùng các cột nguồn `accepted_at`, `market`, `channel`, `is_test`, `fraud_confirmed`, `promised_date_local`, `delivered_date_local`. Với cột Boolean và ngày tháng đúng kiểu dữ liệu, tạo cờ đủ điều kiện:

```excel
=--AND(
  [@accepted_at]<>"",
  [@market]="VN",
  OR([@channel]="web",[@channel]="app"),
  [@is_test]=FALSE,
  [@fraud_confirmed]=FALSE,
  [@promised_date_local]>=DATE(2026,7,1),
  [@promised_date_local]<DATE(2026,8,1)
)
```

Tiếp theo tạo `on_time_flag`:

```excel
=--AND(
  [@eligible_flag]=1,
  ISNUMBER([@delivered_date_local]),
  [@delivered_date_local]<=[@promised_date_local]
)
```

Với Table tên `Orders`, dùng `=IFERROR(SUM(Orders[on_time_flag])/SUM(Orders[eligible_flag]),"N/A")` và định dạng phần trăm. `ISNUMBER` ngăn ô ngày giao để trống bị hiểu nhầm thành một ngày hợp lệ. Để phân tích nhiều tháng, thay ngày cố định bằng tham số kỳ và đảm bảo cờ được tính lại nhất quán.

Trong **Power BI**, nếu mô hình đã có hai cột số `eligible_flag`, `on_time_flag` được tạo theo cùng hợp đồng chỉ số, có thể viết các measure:

```dax
Eligible Orders = SUM('Orders'[eligible_flag])
On-Time Orders = SUM('Orders'[on_time_flag])
On-Time Rate = DIVIDE([On-Time Orders], [Eligible Orders])
```

Định dạng `On-Time Rate` dưới dạng phần trăm. Trong **Tableau** hoặc **Looker**, ý tưởng tương đương là tạo các trường điều kiện đủ tư cách và đúng hạn ở tầng dữ liệu/semantic model, sau đó dùng `SUM(on_time_flag) / NULLIF(SUM(eligible_flag), 0)` theo cú pháp công cụ. Trong mọi trường hợp, bộ lọc ngày của dashboard phải nối với **ngày hứa giao** theo đặc tả. Nếu cờ được tính sẵn cho **một tháng cụ thể**, không dùng cờ đó để tính cho các tháng khác; nên tham số hóa kỳ hoặc xây dựng measure dùng lịch và quan hệ thời gian đúng nghĩa.

## 6. Kiểm tra để số liệu dùng được trong quyết định

Khi định nghĩa và triển khai KPI, cần kiểm tra ít nhất các điểm sau:

1. **Đối soát phạm vi:** Tổng nguồn = đủ điều kiện + ngoài phạm vi + loại trừ + nhóm lỗi dữ liệu (mỗi đơn chỉ xuất hiện ở một nhóm tổng hợp chính). Với ví dụ: `14 = 8 + 6`; sáu đơn còn lại đều có lý do cụ thể.
2. **Khóa và grain:** `order_id` là duy nhất trong snapshot; không nhân bản khi nối với sản phẩm, thanh toán, vận đơn hoặc lịch sử trạng thái.
3. **Tử số nằm trong mẫu số:** Số đơn đúng hẹn không vượt số đơn đủ điều kiện; mọi đơn vào tử số đều thỏa điều kiện vào mẫu số.
4. **Kiểm thử biên:** Đơn giao đúng ngày hứa được tính đạt; đến hạn ngày 01/08 không thuộc tháng 7; đơn chưa giao sau ngày hứa không được lặng lẽ loại khỏi mẫu số.
5. **Giá trị thiếu:** `accepted_at` thiếu có thể mang nghĩa chưa chốt, nhưng ngày cam kết thiếu trên đơn đã chốt là lỗi dữ liệu; cờ `is_test`/`fraud_confirmed` bằng `NULL` phải được đưa vào luồng làm rõ, không tùy tiện coi là `FALSE`.
6. **Lát cắt và tổng:** Tổng đơn của các kênh không chồng lấn phải bằng tổng mẫu số; tính lại tỷ lệ từ tử số/mẫu số khi gộp nhóm. Cần quy định cách gán kênh cho đơn nếu lịch sử kênh thay đổi.
7. **Chốt kỳ và cập nhật:** Báo cáo có `as-of`, lịch làm mới, cách xử lý dữ liệu đến muộn và quy tắc điều chỉnh kỳ cũ. Cùng một phiên bản snapshot phải tái tạo được cùng kết quả.

Nếu số liệu loại trừ tăng mạnh theo ngày, cần hiển thị **số lượng và tỷ trọng bị loại theo lý do**. Một KPI nhìn có vẻ cải thiện có thể chỉ vì nhiều đơn chuyển sang nhóm bị loại. Những đơn lỗi dữ liệu cần có báo cáo chất lượng riêng, người chịu trách nhiệm xử lý và ngưỡng cảnh báo.

## 7. Mẫu đặc tả có thể tái sử dụng cho chỉ số khác

Trước khi tạo KPI mới, điền một **hợp đồng chỉ số (metric contract)** ngắn gọn:

| Trường | Nội dung bắt buộc |
|---|---|
| Câu hỏi và quyết định | Chỉ số giúp ai quyết định việc gì? |
| Tên/mã, chủ sở hữu, phiên bản | Tên duy nhất, người duyệt định nghĩa, ngày hiệu lực. |
| Đối tượng và grain | Thực thể được đếm/cộng; khóa chống đếm trùng. |
| Phạm vi | Thị trường, kênh, sản phẩm, mốc thời gian nghiệp vụ, múi giờ, kỳ. |
| Tập đủ điều kiện | Điều kiện để một dòng tham gia phép tính và mẫu số. |
| Tử số/mẫu số, đơn vị | Công thức rõ ràng và xử lý mẫu số bằng 0. |
| Loại trừ và ngoại lệ | Lý do, mức ưu tiên, cách xử lý hủy, hoàn trả, lỗi và `NULL`. |
| Nguồn và thời điểm chốt | Bảng/cột nguồn, quan hệ nối, quy tắc snapshot, lịch làm mới. |
| Lát cắt được phép | Nhóm theo kênh, vùng, sản phẩm... mà vẫn giữ cùng định nghĩa. |
| Kiểm thử chấp nhận | Bộ mẫu nhỏ có đáp án, đối soát tử số/mẫu số, giới hạn chất lượng. |

Ví dụ, với **doanh thu thuần**, đối tượng có thể là *dòng giao dịch đã hạch toán*, phạm vi là *ngày ghi nhận doanh thu*, loại trừ là *bản ghi test/nhân đôi*; còn **hoàn tiền hợp lệ** thường là khoản điều chỉnh âm cần đưa vào công thức, không tự động loại bỏ. Với **tỷ lệ chuyển đổi**, phải định nghĩa rõ mẫu số là *phiên truy cập hay người dùng* và loại bot/test mà không loại người thật chưa chuyển đổi. Nguyên tắc chung: **không dùng điều kiện lọc để che đi kết quả xấu nhưng vẫn hợp lệ của đối tượng được đánh giá**.

## 8. Tự luyện tập và tự đối chiếu

Sử dụng bảng 14 đơn ở mục 5, **giữ nguyên** phạm vi và thời điểm chốt dữ liệu:

1. Một quản lý chọn riêng kênh `app` trên dashboard. Mẫu số, tử số và tỷ lệ đúng hẹn là bao nhiêu?
2. Nếu nhóm phân tích bỏ B03 và B10 vì không có `delivered_date_local`, tỷ lệ toàn kỳ sẽ hiển thị bao nhiêu? Vì sao cách tính này sai với định nghĩa đã chốt?
3. Nếu phát hiện B12 có hai dòng do nối bảng sản phẩm, cần thay đổi tập đối tượng hay sửa phép nối/chuẩn hóa grain?
4. Nếu đội kinh doanh muốn chuyển mốc kỳ từ **ngày hứa giao** sang **ngày tạo đơn**, đó là thay đổi giao diện lọc hay thay đổi định nghĩa KPI?

**Tự đối chiếu:** (1) `app`: 5 đơn đủ điều kiện, 2 đơn đúng hẹn, **40,00%**. (2) Còn 6 đơn đã giao, 4 đúng hẹn, ra **66,67%**; sai vì bỏ các cam kết chưa hoàn thành khỏi mẫu số. (3) Phải sửa nối dữ liệu hoặc đảm bảo một dòng/`order_id`; không loại B12 hợp lệ. (4) Là **thay đổi định nghĩa cohort và mẫu số**, phải được xác nhận và ghi phiên bản trước khi so sánh qua các kỳ.

Một báo cáo có thể thay màu sắc, biểu đồ hoặc công cụ hiển thị, nhưng **đối tượng, phạm vi, điều kiện lọc và loại trừ** phải đi theo cùng một đặc tả. Chỉ khi đó số liệu giữa bảng tính, truy vấn và dashboard mới có ý nghĩa đối chiếu và hỗ trợ quyết định kinh doanh.

# Chọn bản ghi chuẩn theo nguồn tin cậy và độ mới của từng thuộc tính

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt quyết định **hồ sơ nào thuộc cùng một khách hàng** với quyết định **giá trị nào được chọn cho từng thuộc tính**.
- Xây dựng chính sách chọn giá trị dựa trên nguồn tin cậy, thời điểm thay đổi và điều kiện chất lượng.
- Tạo hồ sơ chuẩn có thể giải thích, truy ngược về bản ghi nguồn và tái tạo khi chính sách thay đổi.
- Kiểm tra việc chọn tên chuẩn trong tình huống tách các hồ sơ đã bị ghép nhầm.

Trong hệ thống Data Engineering, hồ sơ chuẩn thường nằm giữa tầng dữ liệu đã làm sạch và các bảng chiều, mart hoặc API phục vụ nghiệp vụ. Một quyết định chọn sai tên có thể sửa được bằng cách tính lại thuộc tính. Một quyết định chọn sai danh tính có thể làm doanh thu và lịch sử giao dịch của hai người bị cộng chung. Vì vậy, chọn “bản ghi tốt nhất” không nên là một câu lệnh lấy dòng mới nhất trên toàn bộ dữ liệu.

## 1. Hồ sơ chuẩn không nhất thiết là một dòng nguyên vẹn từ nguồn

**Hồ sơ chuẩn** (golden record) là biểu diễn được quản trị của một thực thể, chẳng hạn khách hàng, sản phẩm hoặc nhà cung cấp. Mỗi thuộc tính có thể đến từ một nguồn khác nhau.

Ví dụ, một tổ chức có thể quy định:

| Thuộc tính | Nguồn hoặc điều kiện ưu tiên | Cách xử lý độ mới |
|---|---|---|
| Tên hiển thị | CRM đã được nghiệp vụ xác nhận | Mới nhất trong cùng bậc tin cậy |
| Địa chỉ giao hàng | Địa chỉ người mua xác nhận cho mục đích giao hàng | So sánh thời điểm có hiệu lực của địa chỉ |
| Trạng thái nhận tin | Hệ thống ghi nhận sự đồng ý và rút lại đồng ý | Áp dụng quy tắc nghiệp vụ, không chỉ lấy dòng đến muộn nhất |
| Mã xác minh danh tính | Bằng chứng xác minh hợp lệ | Mâu thuẫn có thể yêu cầu dừng và xem lại liên kết thực thể |

Đây là ví dụ thiết kế chính sách, không phải thứ tự mặc định áp dụng cho mọi doanh nghiệp. CRM không tự động đáng tin nhất cho mọi trường. Một nguồn chỉ được ưu tiên trong phạm vi thuộc tính, mục đích và điều kiện chất lượng đã được phê duyệt.

Nếu lấy nguyên dòng có `updated_on` lớn nhất, ta có thể chọn đúng số điện thoại mới nhưng đồng thời ghi đè tên đã xác minh bằng tên viết tắt. Cách chọn **theo từng thuộc tính** thường được gọi là survivorship: quyết định giá trị nào được giữ trong hồ sơ chuẩn.

> Hồ sơ chuẩn là kết quả của chính sách có phiên bản, không phải tuyên bố rằng các giá trị bị bỏ qua là vô dụng hoặc chắc chắn sai.

## 2. Ba lớp quyết định phải tách riêng

### 2.1. Liên kết thực thể: bản ghi này thuộc về ai?

Lớp này tạo ánh xạ từ khóa nguồn sang mã thực thể:

```text
(source, local_id) → customer_id
```

Phải dùng cả `source` và `local_id`. Mã `A1` ở CRM và mã `A1` ở một hệ thống khác không mặc nhiên là cùng hồ sơ.

Quy tắc liên kết có thể sử dụng mã xác minh, bằng chứng đã được duyệt hoặc các tín hiệu khác theo chính sách. Việc nhiều người dùng chung một số liên lạc chỉ là tín hiệu, không đủ để kết luận họ là một người.

### 2.2. Chọn giá trị: thuộc tính nào được giữ?

Chỉ sau khi có nhóm hồ sơ của cùng một thực thể mới xếp hạng các ứng viên cho từng thuộc tính:

```text
customer_id + attribute_name + các giá trị ứng viên → giá trị chuẩn
```

Chọn tên từ một hồ sơ không đồng nghĩa toàn bộ các trường còn lại phải lấy từ hồ sơ đó.

### 2.3. Biến đổi dữ liệu tham chiếu: mã có ý nghĩa gì tại thời điểm nào?

Ánh xạ mã vùng, phân loại sản phẩm hoặc mã trạng thái là một lớp khác. Nó thường phụ thuộc ngày hiệu lực. Nguồn ưu tiên cho tên khách hàng không quyết định cách đổi mã vùng trên giao dịch.

Trong luồng xử lý theo lô hoặc thời gian thực, ba lớp có thể cùng được điều phối nhưng cần có bảng kết quả và kiểm thử riêng. Nếu ghép tất cả vào một phép `MAX(updated_on)`, hệ thống sẽ khó giải thích sai lệch xuất phát từ nhận diện khách hàng, chọn thuộc tính hay ánh xạ mã.

## 3. Thiết kế chính sách chọn giá trị

### 3.1. Lọc điều kiện hợp lệ trước khi xếp hạng

Một nguồn tin cậy cao vẫn có thể gửi giá trị không hợp lệ. Trước khi chọn, cần xác định:

- Giá trị có tồn tại và không chỉ chứa khoảng trắng không?
- Giá trị có thỏa quy tắc định dạng hoặc miền giá trị không?
- Bằng chứng xác minh còn có hiệu lực theo chính sách không?
- Bản ghi có bị thu hồi, xóa hoặc đặt vào diện tranh chấp không?
- Bản ghi có thuộc đúng thực thể và đúng mục đích sử dụng không?

Không nên tự động biến mọi chuỗi đặc biệt như `UNKNOWN` thành null nếu chưa có hợp đồng dữ liệu. Đó có thể là mã nghiệp vụ hợp lệ của một trường khác.

Chuẩn hóa để so sánh cũng khác với sửa giá trị hiển thị. Có thể cắt khoảng trắng dư hoặc chuẩn hóa Unicode để tìm ứng viên trùng nhau, nhưng vẫn giữ giá trị gốc phục vụ đối soát. Không tự ý bỏ dấu tiếng Việt khỏi tên chuẩn.

### 3.2. Thứ tự ưu tiên phải diễn đạt được bằng lời

Một chính sách dễ kiểm chứng cho tên hiển thị:

1. Chỉ xét hồ sơ đã liên kết với một khách hàng.
2. Loại tên rỗng.
3. Ưu tiên tên từ CRM hơn tên từ SHOP.
4. Nếu nhiều ứng viên cùng bậc tin cậy, lấy ứng viên có thời điểm cập nhật thuộc tính mới nhất.
5. Nếu vẫn hòa, dùng khóa nguồn ổn định để kết quả không đổi giữa các lần chạy.
6. Lưu nguồn thắng, các ứng viên cạnh tranh và lý do lựa chọn.

Theo chính sách này, tên SHOP mới hơn **không thắng** tên CRM chỉ vì mới hơn. Độ mới dùng để phân xử bên trong cùng bậc tin cậy.

Có thể biểu diễn khóa xếp hạng:

```text
(trust_rank tăng dần,
 attribute_updated_at giảm dần,
 source tăng dần,
 local_id tăng dần)
```

Trong đó, số `trust_rank` nhỏ hơn nghĩa là đáng tin hơn. Hai trường cuối chỉ bảo đảm kết quả có thứ tự ổn định; chúng không tạo thêm bằng chứng nghiệp vụ.

Nếu hai giá trị trái ngược cùng có bằng chứng mạnh, hệ thống có thể vẫn chọn một giá trị tạm theo quy tắc ổn định nhưng phải gắn cờ xung đột. Với thuộc tính nhạy cảm như mã xác minh, cách đúng có thể là chặn xuất bản và yêu cầu phân xử, thay vì lặng lẽ chọn một mã.

### 3.3. Không thay thế chính sách bằng một điểm số tùy ý

Một tổng điểm như “độ tin cậy cộng độ mới” có thể làm bản ghi mới nhưng kém tin cậy vượt qua bằng chứng đã xác minh. Nếu dùng điểm số, cần định nghĩa đơn vị, cách hiệu chỉnh và ngưỡng chấp nhận, đồng thời lưu nguyên nhân đóng góp vào điểm.

Khi yêu cầu nghiệp vụ là “ưu tiên CRM; chỉ xét độ mới khi cùng độ tin cậy”, thứ tự từ điển như trên rõ ràng hơn một công thức trọng số.

## 4. Độ mới phải đo đúng loại thời gian

Không phải mọi cột thời gian đều trả lời cùng một câu hỏi:

| Mốc thời gian | Ý nghĩa | Có nên dùng trực tiếp để chọn thuộc tính? |
|---|---|---|
| `attribute_updated_at` | Thuộc tính thay đổi tại nguồn | Phù hợp nếu nguồn cung cấp đáng tin |
| `record_updated_at` | Bất kỳ trường nào của hồ sơ thay đổi | Chỉ là đại diện khi chưa có thời gian cấp thuộc tính |
| `ingested_at` | Pipeline nhận bản ghi | Không chứng minh giá trị nghiệp vụ mới hơn |
| `valid_from`, `valid_to` | Khoảng thời gian giá trị có hiệu lực | Cần cho truy vấn tại một thời điểm nghiệp vụ |
| `resolved_at` | Hệ thống tạo quyết định chọn giá trị | Dùng kiểm toán, không dùng chứng minh giá trị nguồn mới |

Một bản ghi cũ đến muộn có `ingested_at` mới nhưng không nhất thiết nên ghi đè giá trị hiện hành. Tương tự, lần sửa địa chỉ hôm nay không chứng minh tên cũng được xác nhận lại hôm nay.

Trong bài thực hành này, dữ liệu chỉ có `updated_on` cấp hồ sơ. Ta dùng nó làm đại diện cho thời điểm cập nhật tên, với giả định được nêu rõ. Khi triển khai thật, cần bổ sung thời gian cấp thuộc tính hoặc lưu sự kiện thay đổi nếu nghiệp vụ đòi hỏi độ chính xác cao hơn.

Nếu dữ liệu có giờ, hãy thống nhất múi giờ và độ chính xác trước khi so sánh. Nếu chỉ có ngày, đừng tự bịa thứ tự trong ngày. Trường hợp hòa phải đi qua quy tắc phân xử ổn định hoặc hàng đợi kiểm tra.

## 5. Tình huống: chọn tên sau khi tách hồ sơ ghép nhầm

### 5.1. Dữ liệu và chính sách

Một lần nạp cũ đã ghép ba hồ sơ vào C1 vì cùng số liên lạc gia đình `P7`. Dữ liệu giả:

```csv
source,local_id,verified_id,contact,display_name,updated_on
CRM,A1,V1,P7,An,2026-01-03
SHOP,B8,V1,P7,An Nguyen,2026-01-10
CRM,A2,V2,P7,Binh,2026-01-04
SHOP,B9,,P7,Binh Tran,2026-01-11
```

Trạng thái trước sửa: `CRM/A1`, `SHOP/B8` và `CRM/A2` thuộc C1; `SHOP/B9` chưa được gán.

Các quyết định đã được chấp thuận cho bài này:

- Chỉ tự động ghép theo mã xác minh đã có.
- Giữ các hồ sơ mang V1 ở C1.
- Tách hồ sơ mang V2 sang C2.
- B9 chưa có mã xác minh nên tiếp tục chờ bằng chứng.
- Tên được ưu tiên từ CRM; nếu nhiều dòng cùng độ tin cậy thì lấy dòng mới nhất.

Không suy ra B9 thuộc C2 từ tên “Binh Tran”, cũng không suy ra tất cả thuộc C1 vì có cùng `P7`. Tên và số liên lạc không thay thế được bằng chứng mà tình huống cho phép.

### 5.2. Vì sao phải sửa nhóm thực thể trước?

Nếu xếp hạng tên ngay trong C1 cũ, hai tên từ CRM là An và Binh cùng bậc tin cậy. Lấy ngày mới nhất sẽ chọn Binh cho C1. Thuật toán vẫn làm đúng thứ tự xếp hạng nhưng trả sai ý nghĩa, vì C1 đang chứa hai người.

Điều cần sửa trước không phải thứ tự ưu tiên nguồn mà là nhóm ứng viên. Mã xác minh V1 và V2 khác nhau là căn cứ để tách theo quyết định của bài thực hành. Sau khi tách, C1 chỉ so sánh An với An Nguyen; C2 chỉ có Binh.

Đây là ranh giới quan trọng:

> Survivorship không chữa được một nhóm thực thể bị ghép sai.

### 5.3. Bài tập

Hãy tạo các đầu ra sau, trước khi xem phần tự đối chiếu:

1. Bảng ánh xạ trước và sau, khóa bằng `(source, local_id)`.
2. Bảng tên chuẩn cho từng khách hàng, gồm nguồn thắng, ngày của giá trị và lý do chọn.
3. Hàng chờ xác minh cho B9, nêu rõ bằng chứng còn thiếu.
4. Một kiểm thử chứng minh SHOP/B8 mới hơn nhưng không làm tên CRM/A1 bị thay thế.
5. Một kiểm thử hòa giả lập: khi hai tên cùng bậc tin cậy có ngày khác nhau, bản mới hơn thắng; nếu cùng ngày thì lần chạy lại vẫn chọn cùng một hồ sơ.
6. Chạy lại cùng ánh xạ và cùng chính sách. Kết quả vẫn chỉ có C1 và C2, không phát sinh khách hàng từ B9.

Không cần bổ sung hồ sơ hay giả định mới để giải bài. Các trường hợp hòa giả lập là kiểm thử thuật toán riêng, không thay đổi bốn dòng dữ liệu gốc.

## 6. Tự đối chiếu: ánh xạ và tên chuẩn

### 6.1. Ánh xạ trước và sau

| Khóa nguồn | Mã xác minh | Trước | Sau | Lý do |
|---|---|---|---|---|
| CRM/A1 | V1 | C1 | C1 | Giữ thực thể đã gắn với V1 |
| SHOP/B8 | V1 | C1 | C1 | Cùng mã xác minh V1 |
| CRM/A2 | V2 | C1 | C2 | Tách khỏi V1 vì mã xác minh khác |
| SHOP/B9 | Trống | Chưa gán | Chưa gán | Thiếu mã xác minh, P7 không đủ làm căn cứ |

### 6.2. Giá trị tên được chọn

| Khách hàng | Tên chuẩn | Hồ sơ thắng | Ngày cập nhật | Hồ sơ không được chọn | Giải thích |
|---|---|---|---|---|---|
| C1 | An | CRM/A1 | 2026-01-03 | SHOP/B8: An Nguyen, 2026-01-10 | CRM có ưu tiên cao hơn SHOP |
| C2 | Binh | CRM/A2 | 2026-01-04 | Không có ứng viên thứ hai đã gán | Tên CRM hợp lệ của C2 |

B9 không có dòng trong bảng tên chuẩn vì chưa có `customer_id`. Nó vẫn được lưu trong tầng nguồn và hàng chờ:

| Khóa nguồn | Trạng thái | Lý do | Điều kiện xem xét lại |
|---|---|---|---|
| SHOP/B9 | PENDING_VERIFICATION | Chưa có mã xác minh; chung liên lạc gia đình không đủ bằng chứng | Nhận mã xác minh hợp lệ hoặc bằng chứng được người có thẩm quyền duyệt |

“Không được chọn” khác với “bị xóa”. Tên An Nguyen vẫn là dữ liệu nguồn có giá trị cho kiểm toán và có thể được sử dụng trong một mục đích khác theo chính sách.

## 7. SQL minh họa: xếp hạng tên trong từng thực thể

Ví dụ sau dùng cú pháp PostgreSQL. Toàn bộ đầu vào nằm trong CTE, không ghi vào bảng thật. Ánh xạ thực thể là đầu vào đã được quyết định, không phải kết quả suy đoán từ tên.

```sql
WITH raw_profile (
    source, local_id, verified_id, contact, display_name, updated_on
) AS (
    VALUES
        ('CRM',  'A1', 'V1', 'P7', 'An',        DATE '2026-01-03'),
        ('SHOP', 'B8', 'V1', 'P7', 'An Nguyen', DATE '2026-01-10'),
        ('CRM',  'A2', 'V2', 'P7', 'Binh',      DATE '2026-01-04'),
        ('SHOP', 'B9', NULL, 'P7', 'Binh Tran', DATE '2026-01-11')
),
identity_link (source, local_id, customer_id, decision_id) AS (
    VALUES
        ('CRM',  'A1', 'C1', 'SPLIT-001'),
        ('SHOP', 'B8', 'C1', 'SPLIT-001'),
        ('CRM',  'A2', 'C2', 'SPLIT-001'),
        ('SHOP', 'B9', NULL, 'SPLIT-001')
),
name_policy (source, trust_rank) AS (
    VALUES ('CRM', 1), ('SHOP', 2)
),
eligible_name AS (
    SELECT
        m.customer_id,
        r.source,
        r.local_id,
        r.display_name AS raw_value,
        BTRIM(r.display_name) AS selected_value,
        r.updated_on AS value_updated_on,
        p.trust_rank,
        m.decision_id
    FROM raw_profile r
    JOIN identity_link m
      ON m.source = r.source AND m.local_id = r.local_id
    JOIN name_policy p
      ON p.source = r.source
    WHERE m.customer_id IS NOT NULL
      AND NULLIF(BTRIM(r.display_name), '') IS NOT NULL
),
ranked_name AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY
                trust_rank ASC,
                value_updated_on DESC NULLS LAST,
                source ASC,
                local_id ASC
        ) AS choice_rank
    FROM eligible_name
)
SELECT
    customer_id,
    selected_value AS display_name,
    source AS selected_source,
    local_id AS selected_local_id,
    value_updated_on,
    trust_rank,
    decision_id,
    'NAME-POLICY-1' AS policy_version
FROM ranked_name
WHERE choice_rank = 1
ORDER BY customer_id;
```

Kết quả mong đợi là hai dòng: C1/An/CRM/A1 và C2/Binh/CRM/A2.

Các điểm cần chú ý:

- `PARTITION BY customer_id` chỉ đúng sau khi ánh xạ thực thể đã được sửa.
- Ghép bằng cả nguồn và mã cục bộ để tránh va chạm mã.
- `name_policy` là chính sách riêng cho tên, không phải thứ tự ưu tiên chung của mọi thuộc tính.
- `NULLS LAST` thể hiện ngày không biết không được xem là mới hơn ngày đã biết.
- Thứ tự cuối dùng khóa nguồn duy nhất, ổn định. Trước đó phải kiểm tra không có hai dòng cùng `(source, local_id)` trong ảnh chụp đầu vào.
- Nguồn chưa có trong chính sách không được đưa vào ứng viên do phép `JOIN`. Trong pipeline thật phải đồng thời báo lỗi hoặc chuyển hàng chờ, tránh làm dữ liệu biến mất mà không ai biết.
- `BTRIM` chỉ xử lý khoảng trắng đầu cuối. Nó không tự xác minh tên hay giải quyết mâu thuẫn danh tính.

Không ghép các thuộc tính vào một chuỗi rồi lấy `MAX`. Cách đó không thể hiện chính sách và thường chọn theo thứ tự ký tự thay vì bằng chứng nghiệp vụ.

## 8. Lưu kết quả sao cho truy ngược được

Một bảng khách hàng phục vụ truy vấn có thể chỉ cần `customer_id` và `display_name`. Tuy nhiên, chỉ lưu hai cột này không đủ để giải thích quyết định.

Nên có một bảng bằng chứng hoặc lịch sử chọn thuộc tính với tối thiểu:

| Trường | Công dụng |
|---|---|
| `customer_id`, `attribute_name` | Xác định thuộc tính của thực thể nào |
| `selected_value` | Giá trị chuẩn được công bố |
| `selected_source`, `selected_local_id` | Trỏ về hồ sơ nguồn |
| `source_event_id` hoặc phiên bản ảnh chụp | Phân biệt các lần thay đổi của cùng hồ sơ |
| `value_updated_at` | Thời gian nguồn dùng để phân xử độ mới |
| `policy_version` | Phiên bản chính sách xếp hạng |
| `identity_decision_id` | Quyết định liên kết hoặc tách thực thể |
| `reason_code` | Lý do chọn, chẳng hạn TRUST_PRIORITY |
| `resolved_at`, `run_id` | Khi nào và lần chạy nào tạo kết quả |

Chỉ lưu `CRM/A1` là chưa đủ nếu dòng A1 có thể thay đổi ngày mai. Cần tham chiếu đến phiên bản nguồn, sự kiện CDC hoặc ảnh chụp bất biến để tái hiện giá trị tại thời điểm quyết định.

Lưu thêm tập ứng viên bị loại, cờ xung đột và lý do loại giúp phân biệt:

- Không đạt chất lượng.
- Thấp hơn về độ tin cậy.
- Cũ hơn trong cùng bậc tin cậy.
- Hòa và thua theo khóa ổn định.
- Chưa được liên kết với thực thể.

Không nhất thiết nhân bản dữ liệu nhạy cảm vào mọi bảng kiểm toán. Có thể lưu khóa tham chiếu, áp dụng quyền truy cập và chính sách lưu giữ phù hợp.

## 9. Tính lại bảng phụ thuộc mà không làm mất dấu thay đổi

Khi C1 được tách, thay đổi xảy ra ở cả ánh xạ danh tính và các sản phẩm dữ liệu dùng ánh xạ đó. Luồng phụ thuộc nên thể hiện rõ:

```text
Dữ liệu nguồn bất biến
  → ánh xạ nguồn sang khách hàng
  → ứng viên thuộc tính và tên chuẩn
  → bảng chiều khách hàng
  → đơn hàng đã gắn chủ sở hữu
  → tổng hợp doanh thu theo khách hàng
```

Thay đổi tên chuẩn đơn thuần không đồng nghĩa chủ sở hữu đơn hàng đổi. Ngược lại, chuyển CRM/A2 sang C2 làm các đơn tham chiếu CRM/A2 đổi chủ ngay cả khi không sửa bất kỳ dòng nguồn nào.

Để phát hiện tác động, giữ hai phiên bản ánh xạ và so sánh trên khóa nguồn. Ví dụ dưới đây giả định `orders` có `order_id`, `source`, `local_id`; mỗi bảng ánh xạ có tối đa một dòng cho mỗi khóa nguồn:

```sql
SELECT
    o.order_id,
    o.source,
    o.local_id,
    b.customer_id AS customer_before,
    a.customer_id AS customer_after
FROM orders o
LEFT JOIN identity_map_before b
  ON b.source = o.source AND b.local_id = o.local_id
LEFT JOIN identity_map_after a
  ON a.source = o.source AND a.local_id = o.local_id
WHERE b.customer_id IS DISTINCT FROM a.customer_id
ORDER BY o.order_id;
```

`IS DISTINCT FROM` so sánh an toàn khi có null. Nhờ đó, truy vấn cũng phát hiện trường hợp một đơn từ chưa gán thành đã gán hoặc ngược lại.

Trong tình huống đã cho, đơn O3 tham chiếu CRM/A2 là đơn đổi chủ từ C1 sang C2. O1 thuộc CRM/A1 có số tiền 80, O2 thuộc SHOP/B8 có 20, O3 có 50 và O4 thuộc SHOP/B9 có 10. Sau sửa, đối soát phải là C1 = 100, C2 = 50, chờ xác minh = 10; tổng vẫn 160 và bốn mã đơn vẫn duy nhất. B9 và đơn O4 không bị loại khỏi đối soát chỉ vì chưa có khách hàng chuẩn.

Nếu cùng đợt sửa còn tính lại vùng, đó là kiểm tra độc lập: mã nguồn N được ánh xạ sang R1 trước ngày 10/01/2026, sang R2 từ đầu ngày 10/01/2026, dùng ngày của đơn và vẫn giữ mã gốc N. O1 ngày 09/01 là phép thử phía trước biên, O2 ngày 10/01 là phép thử tại biên. Kết quả theo vùng là R1 = 80 và R2 = 80. Không dùng ngày cập nhật tên để đổi vùng giao dịch.

Với lakehouse hoặc kho dữ liệu, nên chuẩn bị phiên bản mới của các bảng liên quan, kiểm tra rồi công bố nhất quán. Tránh để mart dùng ánh xạ mới trong khi bảng chiều còn ở phiên bản cũ. Trong dbt hoặc công cụ điều phối, khai báo đúng quan hệ phụ thuộc; trong Spark, kiểm tra tính duy nhất của khóa trước các phép join để tránh nhân đôi số đơn.

## 10. Chạy lại an toàn và kiểm thử chính sách

### 10.1. Chạy lại không tạo thêm thực thể

Tính lặp lại an toàn không chỉ là có cùng tên ở đầu ra. Hệ thống phải giữ ổn định mã thực thể và quyết định tách:

- Quyết định `SPLIT-001` đã gắn V2 với C2 phải được tra lại, không tạo mã khách hàng mới mỗi lần chạy.
- Bảng liên kết hiện hành có khóa duy nhất `(source, local_id)`.
- Việc ghi lại tên chuẩn cập nhật hoặc thay thế đúng khóa `(customer_id, attribute_name)`.
- Lịch sử có thể ghi thêm một lần chạy, nhưng không tạo nhiều phiên bản nghiệp vụ giống nhau chỉ vì chạy lại cùng đầu vào.
- B9 vẫn chờ nếu không có bằng chứng mới; không biến một hàng chờ thành khách hàng để làm tổng số bản ghi “đẹp hơn”.

Nếu dùng bảng lịch sử, có thể so sánh giá trị, khóa nguồn thắng, phiên bản chính sách và quyết định danh tính trước khi mở phiên bản mới. Thời gian chạy kỹ thuật thay đổi không nhất thiết là thay đổi nghiệp vụ.

### 10.2. Bộ kiểm thử tối thiểu

| Kiểm thử | Kết quả cần có |
|---|---|
| Ưu tiên nguồn | CRM/A1 thắng SHOP/B8 dù ngày cũ hơn |
| Độ mới trong cùng bậc | Ứng viên mới hơn thắng khi độ tin cậy bằng nhau |
| Hòa hoàn toàn | Khóa ổn định chọn cùng kết quả qua các lần chạy |
| Tên rỗng | Không ghi đè tên hợp lệ bằng khoảng trắng |
| Hồ sơ chưa gán | B9 nằm trong hàng chờ, không thành ứng viên của C2 |
| Mâu thuẫn mã xác minh | Không che mâu thuẫn bằng cách chỉ chọn tên |
| Tính duy nhất | Một liên kết hiện hành cho mỗi khóa nguồn; một tên chuẩn cho mỗi khách hàng |
| Truy ngược | Mỗi giá trị chuẩn có nguồn thắng và phiên bản chính sách |
| Chạy lại | Vẫn C1/An và C2/Binh; không sinh C3 |
| Đối soát giao dịch | 100 + 50 + 10 = 160; không mất hoặc nhân đôi đơn |

Ngoài kiểm thử đơn vị, cần theo dõi tỷ lệ thiếu ứng viên hợp lệ, số xung đột, tỷ lệ thay đổi giá trị chuẩn và lượng hàng chờ. Một đợt tăng mạnh số tên bị đổi có thể do nguồn lỗi, chính sách mới hoặc sự cố phân nhóm thực thể. Đừng tự coi mọi thay đổi là dữ liệu đã được cải thiện.

## 11. Những lỗi thiết kế thường gặp

**Lấy dòng mới nhất trên toàn bộ nhóm.** Cách này vừa có thể chọn nguồn kém tin cậy, vừa thay nhiều thuộc tính không liên quan. Hãy chọn theo từng thuộc tính với chính sách rõ ràng.

**Dùng độ tin cậy để che việc ghép nhầm.** Chọn tên An không làm các giao dịch của Binh trong C1 trở nên đúng. Sửa liên kết trước, rồi tính lại giá trị chuẩn.

**Dùng thời gian nạp thay cho thời gian thay đổi.** Một lần nạp lại dữ liệu cũ có thể thắng dữ liệu hiện hành. Giữ riêng thời gian nghiệp vụ và thời gian pipeline.

**Đánh đồng null với yêu cầu xóa.** Thiếu tên trong một bản ghi từng phần không nhất thiết là lệnh xóa tên. Ngược lại, một sự kiện xóa rõ ràng không nên bị bỏ qua chỉ vì hệ thống luôn ưu tiên giá trị khác null. Cần chính sách riêng cho cập nhật từng phần, thu hồi và xóa.

**Không có quy tắc hòa.** Kết quả có thể đổi sau khi phân vùng Spark hoặc thứ tự đọc tệp thay đổi. Luôn kết thúc bằng khóa ổn định sau các tiêu chí nghiệp vụ.

**Chỉ lưu giá trị cuối.** Khi có khiếu nại, không thể biết vì sao chọn An hay đã dùng bản nào của CRM. Lưu nguồn, phiên bản dữ liệu và phiên bản chính sách cùng quyết định.

**Lặng lẽ dùng dự phòng khi nguồn chính lỗi.** Dự phòng có thể hợp lý, nhưng phải ghi rõ chất lượng suy giảm và điều kiện quay lại nguồn chính. Không đổi nghĩa của hồ sơ chuẩn mà không có dấu vết.

## 12. Ghi nhớ

Một hồ sơ chuẩn đáng tin cần trả lời được bốn câu hỏi: **đây là ai, giá trị nào được chọn, vì sao được chọn, và có thể tái tạo quyết định đó không**.

Trong bài này, mã xác minh quyết định nhóm thực thể; chính sách nguồn quyết định tên; độ mới chỉ phân xử trong cùng bậc tin cậy. Vì vậy C1 mang tên An, C2 mang tên Binh và B9 vẫn chờ xác minh. Giữ được những ranh giới đó giúp pipeline vừa đúng nghiệp vụ, vừa có thể kiểm toán và chạy lại an toàn.


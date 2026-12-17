# Quản lý trường tùy chọn, null và giá trị mặc định

Một trường không xuất hiện trong thông điệp có thể mang nghĩa “không thay đổi”. Một trường có giá trị null có thể mang nghĩa “xóa thông tin đã có” hoặc “chưa biết”. Số 0 có thể là một giá trị hợp lệ, còn chuỗi rỗng có thể là lỗi. Nếu pipeline đưa tất cả về cùng một giá trị mặc định, dữ liệu sẽ dễ đọc hơn về mặt kỹ thuật nhưng mất khả năng giải thích nghiệp vụ.

Quản lý trường tùy chọn cần tách ba câu hỏi: trường có hiện diện không, giá trị có đúng kiểu/quy tắc không và đầu ra phải phản ánh trạng thái đó thế nào. Cách xử lý ảnh hưởng đến chỉ tiêu SQL, cập nhật từng phần, schema evolution, dữ liệu huấn luyện và khả năng chạy lại của pipeline trong warehouse hoặc lakehouse.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt optional, nullable, missing, null, rỗng, không hợp lệ và giá trị mặc định.
- Thiết kế hợp đồng theo loại thông điệp, phiên bản schema và mục đích sử dụng.
- Nhận diện khi parser hoặc phép ép kiểu làm mất khác biệt giữa các trạng thái.
- Viết SQL xử lý logic ba giá trị và tổng hợp mà không biến dữ liệu chưa biết thành 0 ngầm.
- Áp dụng cập nhật từng phần có cờ hiện diện và thứ tự nguồn rõ ràng.
- Đo phần thiếu/lỗi/default, kiểm chứng qua dbt, Spark và quy trình DataOps.

## 2. Optional và nullable là hai thuộc tính khác nhau

### 2.1. Optional nói về việc trường có bắt buộc xuất hiện không

Trong một hợp đồng thông điệp, trường optional được phép vắng mặt trong những điều kiện đã xác định. Điều đó chưa quyết định cách diễn giải nếu trường có xuất hiện.

Ví dụ, thông điệp cập nhật hồ sơ có thể không gửi `region` khi khu vực không đổi. Một ảnh chụp toàn hồ sơ lại có thể yêu cầu luôn gửi trường này để người nhận biết trạng thái hiện tại.

Cùng một tên trường có thể có quy tắc hiện diện khác nhau giữa hai loại thông điệp. Không dùng một parser rồi mặc định mọi payload đều là ảnh chụp đầy đủ.

### 2.2. Nullable nói về giá trị được phép là null

Một trường có thể bắt buộc xuất hiện nhưng được phép có null để biểu diễn chưa biết. Ngược lại, nó có thể được phép vắng mặt, nhưng nếu xuất hiện thì phải có một chuỗi hợp lệ, không chấp nhận null.

| Hiện diện | Giá trị null | Ví dụ hợp đồng |
|---|---|---|
| Bắt buộc | Không được phép | payment_id của một thanh toán hợp lệ |
| Bắt buộc | Được phép có điều kiện | Một ảnh chụp luôn gửi ngày thanh toán, null khi đang chờ |
| Tùy chọn | Không được phép nếu có | Trường chỉ gửi khi thay đổi và phải có mã khu vực hợp lệ |
| Tùy chọn | Được phép có ý nghĩa riêng | Patch có thể bỏ trường để giữ nguyên, gửi null để xóa |

Không phải mọi định dạng/schema language có cùng cách biểu diễn bốn tổ hợp. Cần kiểm tra cơ chế reader/writer thực tế, không chỉ dùng từ optional trong tài liệu.

### 2.3. Bảng SQL có cột cố định nên cần giữ trạng thái khi cần

Khi dữ liệu được đưa vào một bảng phẳng, mọi dòng có cùng danh sách cột. Một ô SQL NULL tự nó không nói nguồn đã bỏ trường hay đã gửi JSON null.

Nếu sự khác nhau ảnh hưởng hành động hoặc chỉ tiêu, giữ metadata như:

```text
field_present
source_value_type
normalization_status
reason_code
value_origin hoặc default_rule_version khi có
```

Không cần một cột trạng thái cho mọi trường ở mọi bảng. Chọn theo ngữ nghĩa và khả năng điều tra cần thiết, nhưng đừng làm mất thông tin trước khi xác định nó không còn cần.

## 3. Các trạng thái thường bị gộp nhầm

| Trạng thái | Ví dụ | Điều cần quyết định |
|---|---|---|
| Trường vắng mặt | Không có `discount_vnd` trong object | Được phép không; giữ nguyên, áp default hay báo thiếu? |
| Null được gửi rõ | `"discount_vnd": null` | Chưa biết, không áp dụng, yêu cầu xóa hay không hợp lệ? |
| Chuỗi rỗng | `"region": ""` | Một giá trị có nghĩa, chưa nhập hay lỗi? |
| Chỉ có khoảng trắng | `"region": "   "` | Có được trim và sau trim có hợp lệ không? |
| Mảng rỗng | `"items": []` | Đã biết không có phần tử hay dữ liệu chưa đủ? |
| Mảng null | `"items": null` | Khác với rỗng theo hợp đồng ra sao? |
| Giá trị 0 | `"amount_vnd": 0` | Có hợp lệ không; không đồng nghĩa chưa biết |
| Boolean false | `"marketing_allowed": false` | Một quyết định rõ, không phải thiếu giá trị |
| Sai kiểu | `"amount_vnd": "bad"` | Cách ly/từ chối; không tự đổi thành 0 |
| Ngoài phạm vi | `"quantity": -3` | Đúng kiểu số vẫn có thể sai nghiệp vụ |
| Default | Hệ thống gán 0 cho trường vắng mặt theo quy tắc | Quy tắc nào, ở bước nào, có cần lưu nguồn gốc không? |

Cũng cần phân biệt không áp dụng, chưa biết, bị từ chối cung cấp và không có quyền xem nếu đầu ra thật sự cần những trạng thái đó. Chúng có thể cùng hiển thị dấu trống trên giao diện, nhưng không tự có cùng ý nghĩa dữ liệu.

Một giá trị đặc biệt như `-1`, `UNKNOWN` hoặc ngày `1900-01-01` không tự tốt hơn NULL. Nó có thể bị tính như giá trị thật, làm sai min/max, tuổi, trung bình hoặc quan hệ. Chỉ dùng khi có hợp đồng và cách loại/diễn giải phù hợp.

## 4. Viết hợp đồng trước khi chọn hàm xử lý

Với một trường quan trọng, nên ghi:

```text
Tên và ý nghĩa
Loại thông điệp: snapshot đầy đủ, sự kiện hay patch
Schema version và phạm vi nguồn
Điều kiện bắt buộc hiện diện
Kiểu và phạm vi nếu có giá trị
Null có được phép và mang nghĩa gì
Chuỗi/mảng rỗng có được phép không
Default áp khi nào, giá trị gì và vì sao
Thứ tự ưu tiên giữa giá trị nguồn và default
Phản ứng khi thiếu/sai kiểu/ngoài phạm vi
Trạng thái/provenance cần giữ
Ảnh hưởng lên chỉ tiêu, cập nhật và công bố
```

### 4.1. Ví dụ ba trường khác nhau

- `payment_id`: bắt buộc, string không rỗng, null/missing đều không hợp lệ; không tự sinh khóa khác để che nguồn thiếu nếu hợp đồng cần khóa nguồn.
- `paid_at`: bắt buộc trong ảnh chụp thanh toán; null được phép khi trạng thái PENDING, nhưng không được null khi SUCCEEDED.
- `region` trong patch hồ sơ: missing nghĩa giữ nguyên, null nghĩa xóa theo hợp đồng của ví dụ, chuỗi hợp lệ nghĩa thay giá trị.

Một quy tắc `COALESCE(value, default)` chung không thực hiện được cả ba hợp đồng này.

### 4.2. Default phải là một khẳng định có căn cứ

Gán 0 cho tiền giảm giá vắng mặt có nghĩa hệ thống khẳng định không có giảm giá theo quy tắc nguồn. Nó không chỉ là lựa chọn kỹ thuật để phép cộng dễ hơn.

Nếu nguồn không bảo đảm điều đó, 0 là dữ kiện bịa thêm. Cách đúng có thể là giữ unknown, chờ bổ sung hoặc công bố một phần có giới hạn rõ.

Default cho một trường mới khi đọc dữ liệu cũ cũng phải dựa vào ý nghĩa của phiên bản cũ. Nếu dữ liệu cũ không có thông tin về quyền đồng ý tiếp thị, không tự coi missing là true để tạo một giá trị không rỗng.

## 5. Parser và ép kiểu có thể làm mất trạng thái

### 5.1. JSON và cấu trúc có schema

JSON phân biệt trường vắng mặt với trường có null. Nhưng khi phân tích vào một schema có các cột nullable, một engine/parser có thể biểu diễn cả hai thành cùng SQL NULL hoặc giá trị thiếu của cấu trúc.

Nếu cần giữ khác biệt, kiểm tra hiện diện/kiểu trước khi hoặc trong khi chuẩn hóa, dùng cơ chế được parser hỗ trợ. Sau khi chỉ còn một cột NULL không có provenance, có thể không tái dựng được nguồn đã gửi gì.

JSON number 0 và JSON string `"0"` khác kiểu. Một phép lấy text có thể làm cả hai trông giống nhau, nên phải kiểm tra kiểu khi hợp đồng phân biệt.

### 5.2. CSV cần quy ước null riêng

Một ô rỗng có thể là chuỗi rỗng hoặc ký hiệu null theo cấu hình. Một cột bị thiếu ở cuối dòng có thể là lỗi cấu trúc hoặc trường được phép vắng theo dialect/hợp đồng.

Quote, escape, encoding, khoảng trắng và ký hiệu null cần được ghi rõ. Không dùng mặc định locale hoặc parser của máy này làm hợp đồng cho máy khác.

Khi một giá trị thật có thể bằng chữ `NULL`, cần cơ chế phân biệt nó với ký hiệu null của gói trao đổi.

### 5.3. Định dạng có schema vẫn cần kiểm chứng semantics

Avro có writer/reader schema và cơ chế default/phân giải cần được hiểu đúng. Default không tự có nghĩa writer được phép bỏ mọi trường khi mã hóa; quy tắc tùy kiểu schema và thao tác cần được kiểm chứng với thư viện dùng.

Parquet/ORC giữ schema và biểu diễn null theo định dạng, nhưng tập tệp có schema khác nhau vẫn cần quy tắc hợp nhất/đọc của engine. Một trường không tồn tại trong tệp cũ có thể được reader biểu diễn thành NULL; điều đó không tự chứng minh null là ý nghĩa nghiệp vụ đúng cho phiên bản cũ.

### 5.4. Chuyển kiểu an toàn không đồng nghĩa dữ liệu đúng

Một hàm có thể trả NULL khi cast thất bại thay vì làm tác vụ lỗi. Cần giữ cờ cast thất bại và đầu vào đủ để xử lý theo phạm vi được phép.

Không gộp:

```text
Nguồn gửi null hợp lệ
Nguồn không gửi trường
Nguồn gửi chữ không đọc được
Giá trị số bị tràn phạm vi
```

thành cùng một NULL rồi dùng `COALESCE(..., 0)` cho tất cả. Pipeline có thể báo thành công nhưng vừa tạo sai số.

## 6. SQL NULL và logic ba giá trị

### 6.1. So sánh với NULL dùng `IS NULL`

`value = NULL` không phải phép kiểm tra thiếu giá trị. Dùng `value IS NULL` hoặc `IS NOT NULL`.

Nhiều phép so sánh có toán hạng NULL cho kết quả UNKNOWN. `WHERE` chỉ giữ dòng có điều kiện TRUE, nên một số dòng có thể bị loại dù người viết chỉ nghĩ đến TRUE/FALSE.

```sql
SELECT payment_id
FROM payments
WHERE discount_vnd <> 0;
```

Truy vấn không trả các dòng discount NULL. Nó không có nghĩa “mọi dòng không được xác nhận là giảm giá bằng 0”. Câu hỏi nghiệp vụ cần khác thì điều kiện phải viết khác.

### 6.2. COUNT và SUM nhìn NULL khác nhau

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(discount_vnd) AS non_null_discount_count,
    SUM(discount_vnd) AS discount_sum_vnd
FROM payments;
```

`COUNT(*)` đếm dòng; `COUNT(discount_vnd)` đếm giá trị không NULL. `SUM` bỏ qua các giá trị NULL, nhưng tổng phần biết không tự là tổng đầy đủ của mọi dòng.

Trong SQL thông dụng, `SUM` trên tập không có giá trị không NULL có thể trả NULL, trong khi `COUNT` trả 0. Cần kiểm tra engine và diễn giải: không có dữ liệu khác với tổng đã xác nhận bằng 0.

`SUM(amount - discount)` có thể bỏ qua toàn bộ dòng khi phép trừ cho NULL. `SUM(amount) - SUM(discount)` cũng chưa chứng minh cùng phạm vi đầy đủ nếu hai cột có mức thiếu khác nhau. Phải kiểm tra điều kiện sử dụng từng dòng.

### 6.3. NOT IN và join có bẫy riêng

Một tập con của `NOT IN` chứa NULL có thể làm kết quả khác trực giác do UNKNOWN. Khi mục tiêu là kiểm tra không tồn tại một khóa phù hợp, `NOT EXISTS` thường giúp thể hiện quan hệ rõ hơn, nhưng vẫn cần chốt cách xử lý khóa NULL của cả hai phía.

Nối hai khóa đều NULL bằng phép so sánh null-safe không tự làm chúng trở thành cùng một thực thể. Nhiều dòng “chưa biết khách” có thể tạo nhiều-nhiều nếu bị coi như cùng khách.

`GROUP BY` cũng có thể gom các NULL thành một nhóm. Nhóm đó là dữ liệu thiếu theo hợp đồng, không phải một khách hoặc một khu vực thật.

### 6.4. Ràng buộc phải được viết theo nhu cầu

Nếu `discount_vnd` được yêu cầu có giá trị, một điều kiện kiểu `discount_vnd >= 0` chưa chắc ngăn NULL trong hệ thống có semantics CHECK chấp nhận UNKNOWN. Cần kiểm tra thực thi ràng buộc của engine và dùng NOT NULL hoặc điều kiện đầy đủ phù hợp.

Nhiều môi trường phân tích không cưỡng chế một số ràng buộc. Tài liệu khai báo không thay thế phép kiểm tra dữ liệu và điều kiện công bố.

## 7. Tình huống xuyên suốt: giảm giá thiếu, chưa biết và sai kiểu

Tất cả dữ kiện dưới đây là giả định học tập, tiền là **VND nguyên**. Mỗi tài liệu đại diện một payment đã đủ điều kiện xem xét; không có gửi lại, cập nhật hay hoàn trong bộ chuẩn.

### 7.1. Hợp đồng của nguồn schema version 1

- `payment_id` bắt buộc là string không rỗng và duy nhất.
- `gross_amount_vnd` bắt buộc là số nguyên không âm; 0 hợp lệ.
- `discount_vnd` được phép không xuất hiện: nguồn quy định khi không gửi trường thì giảm giá đúng bằng 0.
- Nếu gửi `discount_vnd: null`, nghĩa là khoản giảm giá đang chưa xác định, không phải 0.
- Nếu có giá trị, discount phải là số JSON nguyên từ 0 đến gross_amount.
- Chuỗi, mảng, object hoặc số ngoài phạm vi là lỗi.
- Chỉ tính net của payment có discount đã xác định hợp lệ hoặc được default theo quy tắc missing của nguồn.
- Nếu còn payment chưa xác định/lỗi, được công bố số đã tính được dưới nhãn một phần, nhưng không gọi tổng đó là tổng đầy đủ.

Default 0 ở đây có căn cứ trực tiếp từ hợp đồng nguồn. Không áp quy tắc này cho nguồn khác nếu chưa xác nhận.

### 7.2. Bộ dữ liệu

| Payment | Gross, VND | Trạng thái trường discount trong JSON |
|---|---:|---|
| P1 | 100000 | Không xuất hiện |
| P2 | 200000 | Number 20000 |
| P3 | 150000 | JSON null |
| P4 | 80000 | Number 0 |
| P5 | 50000 | String `bad` |
| P6 | 0 | Không xuất hiện |

Tổng gross là **580000**. Tổng này đủ trong bộ chuẩn, nhưng chưa có nghĩa net đầy đủ đã biết.

### 7.3. Kết quả chuẩn hóa

| Payment | Discount chuẩn hóa | Trạng thái | Net đủ điều kiện, VND |
|---|---:|---|---:|
| P1 | 0 | DEFAULTED_ABSENT | 100000 |
| P2 | 20000 | PRESENT_VALID | 180000 |
| P3 | NULL | UNKNOWN_EXPLICIT_NULL | NULL |
| P4 | 0 | PRESENT_VALID | 80000 |
| P5 | NULL | INVALID_TYPE | NULL |
| P6 | 0 | DEFAULTED_ABSENT | 0 |

Có bốn payment tính được net, một payment chưa biết và một payment sai kiểu. Net của phần tính được là **360000**; đó chưa phải tổng net đầy đủ của cả sáu payment.

Có hai default do missing, hai giá trị được gửi hợp lệ, một explicit null và một lỗi. Nếu chỉ nhìn cột discount chuẩn hóa, P1/P4 cùng 0 nhưng nguồn gốc khác; P3/P5 cùng NULL nhưng nguyên nhân khác.

### 7.4. Tác hại của COALESCE sau parser an toàn

Giả sử parser làm P3 và P5 đều thành NULL rồi pipeline dùng `COALESCE(discount_vnd, 0)` trên mọi dòng. Nó sẽ báo net tổng:

```text
580000 - 20000 = 560000 VND
```

Con số đó đã tự coi P3/P5 là không giảm giá, trái hợp đồng. Chênh 200000 so với phần net đã xác định là gross của hai payment chưa đủ điều kiện, không phải một “sai số chắc chắn” của tổng thật vì khoản giảm giá P3/P5 chưa được biết đúng.

Không dùng 560000 làm số chính thức chỉ vì phép SUM trả một số và không còn NULL.

## 8. SQL minh họa giữ trạng thái hiện diện và kiểu

Ví dụ sau dùng **PostgreSQL với JSONB**, không phải cú pháp chung cho mọi engine. `payment_documents` có `payload` là JSON object đã phân tích cú pháp, gross và payment_id đã được kiểm tra theo hợp đồng. Bộ dữ liệu ở phần trước được lưu vào những tài liệu này.

```sql
WITH extracted AS (
    SELECT
        payload ->> 'payment_id' AS payment_id,
        (payload ->> 'gross_amount_vnd')::numeric AS gross_amount_vnd,
        payload ? 'discount_vnd' AS discount_present,
        jsonb_typeof(payload -> 'discount_vnd') AS discount_json_type,
        CASE
            WHEN jsonb_typeof(payload -> 'discount_vnd') = 'number'
            THEN (payload ->> 'discount_vnd')::numeric
            ELSE NULL
        END AS discount_number
    FROM payment_documents
),
classified AS (
    SELECT
        *,
        CASE
            WHEN NOT discount_present THEN 'DEFAULTED_ABSENT'
            WHEN discount_json_type = 'null' THEN 'UNKNOWN_EXPLICIT_NULL'
            WHEN discount_json_type <> 'number' THEN 'INVALID_TYPE'
            WHEN discount_number <> TRUNC(discount_number)
              OR discount_number < 0
              OR discount_number > gross_amount_vnd
            THEN 'INVALID_VALUE'
            ELSE 'PRESENT_VALID'
        END AS discount_status
    FROM extracted
),
normalized AS (
    SELECT
        *,
        CASE
            WHEN discount_status = 'DEFAULTED_ABSENT' THEN 0
            WHEN discount_status = 'PRESENT_VALID' THEN discount_number
            ELSE NULL
        END AS normalized_discount_vnd
    FROM classified
)
SELECT
    payment_id,
    gross_amount_vnd,
    discount_present,
    discount_json_type,
    discount_status,
    normalized_discount_vnd,
    CASE
        WHEN discount_status IN ('DEFAULTED_ABSENT', 'PRESENT_VALID')
        THEN gross_amount_vnd - normalized_discount_vnd
        ELSE NULL
    END AS validated_net_amount_vnd
FROM normalized
ORDER BY payment_id;
```

Phép chuyển number sang numeric được đặt trong CASE và dựa trên JSONB number đã phân tích của PostgreSQL. Không sao chép cách này sang một parser/engine có phạm vi số hoặc semantics cast khác mà chưa kiểm chứng.

Truy vấn không tự kiểm tra toàn bộ tài liệu. Các tiền đề như root object, gross hợp lệ, khóa duy nhất và phiên bản schema phải được bảo vệ ở bước thích hợp. Trường chưa biết hoặc lỗi không được tự sửa chỉ vì ví dụ tập trung vào discount.

### 8.1. Tổng phần biết phải đi cùng độ bao phủ

Đầu ra tổng hợp nên có cả:

```text
Tổng số payment kỳ vọng: 6
Payment đủ điều kiện tính net: 4
Payment explicit null: 1
Payment lỗi: 1
Payment được default theo missing: 2
Net của phần đủ điều kiện: 360000 VND
Trạng thái: một phần, chưa có tổng net đầy đủ
```

Tỷ lệ payment tính được là `4 / 6`, khoảng 66,67%. Nó không chứng minh đã có 66,67% tổng net hoặc tổng tiền; payment có thể có giá trị rất khác nhau.

Nếu một payment bị bỏ trước bảng chuẩn hóa, mẫu số chỉ đếm đầu ra có thể che mất nó. Tập kỳ vọng cần căn cứ nguồn/manifest hoặc cơ chế đối soát phù hợp.

## 9. Cập nhật từng phần: missing không giống yêu cầu xóa

Tình huống sau độc lập với bộ payment. Hồ sơ C1 ban đầu:

```json
{
  "customer_id": "C1",
  "source_version": 1,
  "region": "SOUTH",
  "phone": "demo-phone",
  "marketing_allowed": true
}
```

Một patch version 2:

```json
{
  "customer_id": "C1",
  "source_version": 2,
  "phone": null,
  "marketing_allowed": false
}
```

Quy tắc của patch trong ví dụ:

- Trường vắng mặt giữ giá trị cũ.
- Null được gửi rõ yêu cầu xóa thuộc tính được phép xóa.
- Giá trị hợp lệ thay thế giá trị cũ.
- Patch được áp theo source_version đáng tin cậy.

Kết quả đúng:

```text
region = SOUTH
phone = NULL
marketing_allowed = false
source_version = 2
```

Đây là semantics do hợp đồng nguồn của ví dụ xác định, không phải quy tắc tự động của mọi JSON hay giao thức patch.

### 9.1. Vì sao COALESCE không thực hiện đúng patch?

`COALESCE(incoming.phone, existing.phone)` giữ điện thoại cũ khi incoming null, trái yêu cầu xóa. Ngược lại, ghi mọi incoming NULL xuống bảng sẽ xóa region dù nguồn không gửi trường region.

Cần cờ hiện diện và trạng thái, chẳng hạn mã giả:

```text
Nếu trường không xuất hiện: giữ nguyên
Nếu xuất hiện và giá trị hợp lệ/null được phép: áp giá trị đó
Nếu xuất hiện nhưng sai kiểu/không được phép: báo lỗi theo hợp đồng
```

Boolean false và số 0 phải được giữ như giá trị thật, không dùng kiểm tra truthiness của ngôn ngữ để coi chúng là missing.

### 9.2. Version và retry vẫn cần thiết

Một patch version 1 được nhận muộn không được ghi đè trạng thái version 2 nếu hợp đồng nguồn bảo đảm thứ tự đó. Cùng version khác nội dung là xung đột cần xử lý.

Chạy lại cùng patch không được tạo hiệu ứng ngoài ý muốn. Nếu patch có thao tác tăng một lượng hoặc thêm phần tử, áp lại không giống một phép gán giá trị. Cần danh tính thao tác và cơ chế lặp an toàn phù hợp.

### 9.3. Mảng cần semantics thay thế hay thao tác phần tử

`items: []` có thể nghĩa đặt danh sách thành rỗng trong một ảnh chụp đầy đủ. Một patch chỉ gửi một phần tử có thể nghĩa thêm/sửa phần tử, không phải thay cả danh sách.

Cần xác định khóa phần tử, cách xóa, thứ tự và gửi lại. Không tự suy từ hình dạng array rằng mọi message là toàn bộ danh sách hiện tại.

## 10. Default áp ở nguồn, lúc nạp, lúc đọc hay lúc hiển thị?

### 10.1. Mỗi nơi tạo một tác động khác

| Nơi áp | Ví dụ | Điều cần kiểm soát |
|---|---|---|
| Nguồn | Nguồn tự ghi status mặc định | Có đúng ý định nghiệp vụ, phân biệt nhập tay/default nếu cần |
| Khi nạp/chuẩn hóa | Missing discount của schema 1 thành 0 | Quy tắc theo nguồn/version, provenance và xử lý lại |
| Khi đọc/mô hình | Tính một giá trị thay thế trong view | Không che trạng thái nguồn, thống nhất giữa consumer |
| Hiển thị | UI hiện “Chưa xác định” thay ô trống | Không biến nhãn thành dữ kiện để tính toán |
| Huấn luyện/phục vụ mô hình | Điền thiếu theo quy tắc đặc trưng | Phiên bản, tính tương đương và thông tin đúng thời điểm |

Một nhãn hiển thị có thể khác giá trị lưu mà vẫn hợp lý, nhưng người đọc cần biết “Chưa xác định” là trạng thái, không phải một khu vực tên như vậy.

### 10.2. Default thay đổi theo thời gian có thể làm mất tính tái lập

Nếu một trường thiếu được gán thời điểm xử lý hiện tại mỗi lần chạy, retry/backfill có thể tạo giá trị khác. Điều đó có thể đúng cho `processed_at`, nhưng sai nếu cột được đặt tên `event_time`.

Giữ riêng thời điểm nghiệp vụ, thời điểm nguồn công bố, tiếp nhận và xử lý. Không dùng thời điểm hiện tại để giả rằng một sự kiện thiếu timestamp vừa mới xảy ra.

Khi cần default phụ thuộc cấu hình, lưu hoặc xác định được phiên bản quy tắc đã dùng. Thay giá trị default hôm nay không tự cho phép sửa mọi kết quả quá khứ mà không có quyết định về ý nghĩa.

### 10.3. Default không thay thế dữ liệu tham chiếu thiếu

Một mã khu vực lạ không tự được đổi về khu vực phổ biến nhất. Có thể cần trạng thái chờ tham chiếu hoặc special member được quản lý, cùng số lượng và số tiền ảnh hưởng.

Nếu dùng unknown member để giữ fact, khóa ngoại tồn tại không chứng minh phân loại đã hoàn tất. Khi tham chiếu đến, đường phân giải lại cần giữ danh tính và thời gian nghiệp vụ phù hợp.

## 11. Schema evolution: trường mới và consumer cũ

### 11.1. Thêm optional field vẫn có thể ảnh hưởng ý nghĩa

Một producer thêm trường `discount_vnd` vào schema mới. Consumer cũ có thể bỏ qua trường mà vẫn đọc được payload, nhưng nếu nó tính net từ gross mà không trừ discount, chỉ tiêu có thể sai.

Tương thích đọc/ghi phải được tách khỏi tương thích nghiệp vụ. Cần xét consumer nào sử dụng chỉ tiêu liên quan và kế hoạch nâng cấp theo phiên bản.

### 11.2. Thay nullable thành required cần dữ liệu quá khứ

Nếu muốn một trường luôn có giá trị, cần xử lý những bản ghi cũ đang NULL hoặc missing. Một default giả không tạo ra bằng chứng thật.

Có thể thu thập bổ sung, chỉ áp hợp đồng cho phạm vi/version mới hoặc giữ trạng thái quá khứ chưa biết. Quyết định phụ thuộc mục đích và bên sở hữu, không chỉ khả năng thêm NOT NULL.

### 11.3. Không kéo một quy tắc qua mọi phiên bản

Schema 1 có thể quy định bỏ discount nghĩa 0. Schema 2 có thể yêu cầu gửi trường và dùng missing là lỗi. Cần đọc schema version để áp đúng; không giữ `COALESCE(..., 0)` chung rồi bỏ qua sự thay đổi hợp đồng.

Khi replay dữ liệu cũ, dùng quy tắc được chọn có chủ đích: tái lập như từng xử lý hoặc tính lại theo một định nghĩa mới được xác nhận. Hai mục tiêu cần tên và bằng chứng khác nhau.

## 12. Dữ liệu học máy: điền thiếu phải được quản lý như một phép biến đổi

Một mô hình có thể dùng giá trị thay thế cho đặc trưng thiếu. Cần xác định lý do thiếu, nguồn, thời điểm và việc thiếu có mang tín hiệu riêng không. Một cờ missing có thể hữu ích, nhưng không tự phù hợp cho mọi mô hình.

Các yêu cầu kỹ thuật dữ liệu thường gồm:

- Quy tắc điền thiếu có phiên bản và được áp nhất quán giữa huấn luyện/phục vụ.
- Giá trị thống kê dùng để điền được học từ phạm vi huấn luyện phù hợp, tránh đưa thông tin tương lai hoặc tập đánh giá vào đầu vào huấn luyện.
- Không tự dùng 0 nếu 0 là một giá trị thật có ý nghĩa khác.
- Dữ liệu đến muộn và lỗi pipeline được phân biệt với đặc trưng thật sự không tồn tại.
- Có phép đo tỷ lệ thiếu/default theo nguồn, thời gian và nhóm cần quan sát.

Một đặc trưng đã có số thay thế không chứng minh nguồn dữ liệu ổn định. Nếu tỷ lệ thiếu tăng vì pipeline lỗi, điểm mô hình vẫn có thể được trả nhưng chất lượng cần được đánh giá theo điều kiện mới.

Bài này không quy định một phương pháp điền thiếu thống kê chung. Nhiệm vụ là giữ dữ kiện và hợp đồng đủ để nhóm mô hình lựa chọn, kiểm chứng và vận hành đúng mục đích.

## 13. Triển khai với Spark, dbt và DataOps

### 13.1. Spark: giữ cờ trước khi mất hiện diện

Khi phân tích JSON hoặc cấu trúc nguồn, xác minh parser giữ được khác biệt nào giữa missing, null và sai kiểu trong cấu hình đang dùng. Nếu cần cờ hiện diện, tạo nó từ nguồn đủ thông tin trước khi chỉ còn cột nullable đã định kiểu.

Schema inference và chế độ xử lý lỗi có thể làm các biến thể bị gộp. Kiểm tra thực tế trên fixture có false, 0, empty string, missing, explicit null, sai kiểu và số vượt phạm vi.

Không dùng các phép điền thiếu toàn DataFrame chỉ vì chúng làm hết NULL. Mỗi trường cần quy tắc có ngữ nghĩa; cùng một số 0 có thể đúng cho số lần đã biết không phát sinh nhưng sai cho giá trị chưa biết.

### 13.2. dbt: kiểm tra theo điều kiện nghiệp vụ

Trên engine được hỗ trợ, dbt có thể tổ chức mô hình chuẩn hóa và kiểm tra các điều kiện bắt buộc, trạng thái, quan hệ và đối soát.

Một kiểm tra NOT NULL trên `paid_at` của mọi thanh toán sẽ báo sai cho PENDING nếu null được phép. Kiểm tra nên gắn trạng thái và hợp đồng. Ngược lại, chỉ cho phép nullable trong schema không chứng minh NULL luôn hợp lệ.

Với incremental, một giá trị trước đó unknown có thể được bổ sung sau, hoặc schema/default thay đổi. Cần tập khóa bị ảnh hưởng và cách ghi theo phiên bản; không chỉ đọc những dòng mà cột đã không NULL.

### 13.3. Điều phối và công bố

Phân loại unknown/lỗi để biết có chặn đầu ra hay công bố tạm. Phần bị cách ly vẫn thuộc đối soát độ đầy đủ theo tập kỳ vọng.

Job thành công và tổng không NULL không tự chứng minh dữ liệu đủ điều kiện. Nếu còn payment unknown như P3, người dùng cần trạng thái và phạm vi đủ rõ để không sử dụng tổng phần biết như tổng cuối cùng.

### 13.4. DataOps và lineage của giá trị mặc định

Lưu schema version, parser options, code và quy tắc default. Khi tỷ lệ DEFAULTED_ABSENT tăng đột ngột, điều tra nguồn có thật sự thay đổi hoạt động hay đã ngừng gửi trường.

Lineage giúp lần từ một cột dẫn xuất về nguồn và quy tắc gán. Với giá trị quan trọng, có thể cần metadata nguồn gốc ở cấp dòng/trường hoặc cấp lần chạy phù hợp.

Không ghi payload chứa thông tin nhạy cảm vào log chung để giải thích một default. Giữ khóa được phép, mã lỗi và vị trí dữ liệu hạn chế theo chính sách.

## 14. Bộ kiểm tra và chỉ số vận hành

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Missing theo schema cho phép default | Đúng giá trị và nguồn gốc default |
| Explicit null hợp lệ | Giữ ý nghĩa unknown/xóa theo loại thông điệp |
| Trường bắt buộc bị missing/null | Phát hiện đúng, không tự tạo dữ kiện |
| Chuỗi rỗng/khoảng trắng | Quy tắc trim/validity được áp nhất quán |
| Number 0 và boolean false | Không bị coi như missing |
| Sai kiểu và vượt phạm vi | Giữ lỗi riêng, không biến thành default hợp lệ |
| Mảng rỗng/null/thiếu | Grain và số phần tử đúng hợp đồng |
| Patch thiếu trường | Không xóa giá trị cũ ngoài ý định |
| Patch null để xóa | Không bị COALESCE giữ giá trị cũ |
| Schema/default đổi | Consumer và replay dùng phiên bản có chủ đích |
| Retry/backfill | Không gán event_time giả hoặc làm default thay đổi ngoài hợp đồng |
| Nguồn thiếu hoàn toàn | Tập kỳ vọng phản ánh phần không đến, không chỉ đếm output |

Các chỉ số hữu ích gồm tỷ lệ hiện diện, explicit null, invalid type/value, defaulted và đủ điều kiện theo từng nguồn/schema/đầu ra. Chọn mẫu số rõ, phân biệt số dòng, số thực thể và giá trị tiền.

Dùng fixture nhỏ để kiểm chứng ngữ nghĩa, dữ liệu đại diện để theo dõi vận hành. Các ca lỗi là thử nghiệm riêng; không cộng chúng vào bộ chuẩn rồi tiếp tục so net phần biết 360000.

## 15. Bài tập tự kiểm tra

### Bài 1: Optional hay nullable?

Một patch cho phép bỏ region để giữ nguyên, gửi null để xóa, gửi string hợp lệ để thay. Một ảnh chụp thanh toán luôn phải có paid_at, nhưng PENDING được null.

Hãy mô tả tính hiện diện và nullability của hai trường theo từng thông điệp. Vì sao một cột nullable trong bảng đích chưa biểu đạt đủ semantics của patch?

### Bài 2: Tính đúng phần biết

Dùng sáu payment của bài. Có bao nhiêu default, giá trị gửi hợp lệ, explicit null và lỗi kiểu? Tổng gross, net phần đủ điều kiện và số payment tính được là bao nhiêu?

Có được gọi 360000 là net đầy đủ không? Vì sao tỷ lệ 4/6 không phải tỷ lệ phần tiền đã có?

### Bài 3: COALESCE che lỗi

Parser biến discount null và discount sai kiểu thành cùng SQL NULL. Pipeline dùng `COALESCE(discount, 0)` rồi cộng net.

Nó báo tổng bao nhiêu trong bộ bài? Những khẳng định nghiệp vụ nào vừa được thêm ngầm? Cần lưu trạng thái nào để sửa?

### Bài 4: Patch và false

C1 có region SOUTH, phone demo-phone, marketing_allowed true. Patch không gửi region, gửi phone null và marketing_allowed false.

Kết quả đúng là gì? Hai cách “COALESCE incoming với existing” và “ghi mọi incoming NULL” sai lần lượt ra sao?

### Bài 5: Ràng buộc và UNKNOWN

Một trường bắt buộc có giá trị không âm. Nhóm chỉ viết kiểm tra `value < 0` để tìm lỗi, không kiểm tra NULL.

Vì sao các dòng NULL có thể không bị truy vấn đó bắt? Cần bổ sung điều kiện nào và xác minh gì về cơ chế ràng buộc của engine?

### Bài 6: Default thời gian

Một bản ghi thiếu event_time được gán thời điểm hiện tại mỗi lần chạy. Khi backfill hôm sau, cùng khóa có event_time khác.

Cột nào đang bị trộn ý nghĩa? Khi nào thời điểm xử lý là dữ kiện hợp lệ và cần lưu riêng thế nào để không giả dữ liệu nghiệp vụ?

## 16. Gợi ý tự đối chiếu

**Bài 1:** region trong patch optional và null được phép với ý nghĩa xóa. paid_at trong ảnh chụp bắt buộc hiện diện nhưng nullable theo điều kiện trạng thái. Bảng chỉ có NULL không nói patch đã bỏ hay gửi null; cần giữ cờ hiện diện/trạng thái ở ranh giới áp dụng cập nhật.

**Bài 2:** Hai DEFAULTED_ABSENT, hai PRESENT_VALID, một UNKNOWN_EXPLICIT_NULL, một INVALID_TYPE. Gross 580000; bốn payment tính được net tổng 360000. Chưa có tổng net đầy đủ vì P3/P5 không đủ dữ kiện. Payment khác nhau có số tiền khác nhau, nên bao phủ số payment không đồng nghĩa bao phủ số tiền.

**Bài 3:** Nó báo 560000 sau khi trừ duy nhất 20000 đã biết. Đã tự coi explicit null và lỗi kiểu là không giảm giá, trái hợp đồng. Giữ presence, JSON type, parse/cast status, invalid reason và quy tắc default theo nguồn/version để phân loại lại; không chỉ sửa một tổng cuối.

**Bài 4:** region giữ SOUTH, phone thành NULL, marketing_allowed thành false. COALESCE sẽ giữ phone cũ khi cần xóa. Ghi NULL cho mọi trường không gửi sẽ xóa region sai. Kiểm tra truthiness cũng có thể làm mất false; cần phân biệt hiện diện và giá trị hợp lệ.

**Bài 5:** `NULL < 0` cho UNKNOWN trong logic SQL thông dụng, nên WHERE không trả dòng. Với điều kiện bắt buộc, thêm `value IS NULL OR value < 0`, cùng kiểm tra kiểu/phạm vi cần thiết. Xác minh NOT NULL/CHECK có được engine thực thi và semantics đối với UNKNOWN; khai báo metadata một mình chưa đủ nếu không cưỡng chế.

**Bài 6:** Đang dùng thời gian xử lý thay cho thời điểm nghiệp vụ. Có thể ghi processed_at/ingested_at riêng theo ý nghĩa thật, còn event_time thiếu giữ trạng thái/lỗi theo hợp đồng. Nếu một default thời gian là yêu cầu có căn cứ, cần quy tắc ổn định và provenance; không tạo một sự kiện giả vừa xảy ra mỗi lần retry.

## 17. Ghi nhớ

Trường tùy chọn nói về hiện diện; nullable nói về giá trị được phép. Missing, null, rỗng, 0, false và lỗi kiểu không tự tương đương. Default là một khẳng định dữ liệu theo hợp đồng, cần đúng phạm vi và nguồn gốc.

Giữ trạng thái trước khi parser làm mất thông tin, viết SQL theo logic ba giá trị và đo phần đủ điều kiện cùng phần chưa biết/lỗi. Quản lý quy tắc cập nhật, schema version, retry và công bố trong Spark, dbt, warehouse hoặc lakehouse cùng DataOps để dữ liệu thuận tiện mà vẫn giải thích được.
# Làm giàu dữ liệu bằng dimension và bảng tham chiếu

Một sự kiện nguồn thường chỉ chứa các mã như customer ID, product code hoặc trạng thái do ứng dụng phát ra. Người dùng phân tích lại cần phân khúc khách hàng, nhóm sản phẩm và trạng thái đã được chuẩn hóa. Làm giàu dữ liệu bổ sung những thuộc tính đó bằng cách kết hợp sự kiện với dimension và bảng tham chiếu.

Một phép join trả về dữ liệu chưa có nghĩa việc làm giàu đã đúng. Join có thể nhân bản fact, dùng phân khúc hiện tại cho một sự kiện quá khứ hoặc làm mất các bản ghi chưa có mã tham chiếu. Những lỗi này có thể đi qua pipeline mà không gây exception, nhưng làm chỉ số và báo cáo sai.

Bài học trình bày cách xác định grain, chọn thời gian tra cứu, xử lý trường hợp không có hoặc có nhiều kết quả và lưu lineage của dữ liệu được bổ sung. Các SQL và bảng là mô hình học tập, chưa được chạy trên một hệ quản trị cụ thể.

## 1. Dimension và bảng tham chiếu giải quyết gì?

### 1.1. Dimension mô tả thực thể để phân tích

Dimension có thể mô tả khách hàng, sản phẩm, cửa hàng hoặc một thực thể khác. Một hàng có thể chứa tên, phân loại, vùng, phân khúc và các thuộc tính phục vụ nhóm/lọc dữ liệu.

Dimension có lịch sử có thể chứa nhiều hàng cho cùng khóa nghiệp vụ, mỗi hàng đại diện cho một phiên bản có hiệu lực trong một khoảng. Khi đó, chỉ join theo customer ID sẽ không xác định đủ một hàng.

Surrogate key, ví dụ `customer_sk`, có thể nhận diện một hàng/phiên bản dimension. Nó khác khóa nghiệp vụ của khách hàng. Cần giữ hoặc tra được quan hệ giữa hai loại khóa, nhất là khi dựng lại dữ liệu hoặc chuyển môi trường.

### 1.2. Bảng tham chiếu chuẩn hóa một miền giá trị

Bảng tham chiếu thường ánh xạ các mã hoặc giá trị thuộc một miền, chẳng hạn mã trạng thái nguồn sang trạng thái chuẩn. Nó có thể nhỏ, nhưng vẫn cần khóa, chủ sở hữu và phiên bản.

Ví dụ:

```text
Trong miền trạng thái của nguồn checkout:
    paid    -> CAPTURED
    settled -> CAPTURED
```

Hai giá trị nguồn có thể hợp lệ cùng trỏ tới một giá trị chuẩn. Điều đó không có nghĩa một giá trị nguồn được phép có hai kết quả chuẩn cùng lúc mà không có điều kiện phân giải.

Không dùng cùng một bảng ánh xạ mã trần cho nhiều nguồn nếu cùng chuỗi có ý nghĩa khác nhau. Khóa tham chiếu có thể cần `(source_system, code_domain, source_code)` và thêm khoảng hiệu lực/phiên bản nếu định nghĩa thay đổi.

### 1.3. Làm giàu không tự sửa nội dung nguồn

Một ánh xạ có thể chuyển tên gọi theo hợp đồng, nhưng không nên che một giá trị không biết bằng một giá trị chuẩn thuận tiện. Mã chưa ánh xạ không tự có nghĩa “không có giao dịch” hoặc “đã hủy”.

Tương tự, thêm một phân khúc khách hàng không thay danh tính hoặc amount của sự kiện. Cần tách dữ kiện nguồn, thuộc tính được bổ sung và metadata chất lượng để biết trường nào do đâu tạo ra.

## 2. Chốt grain và mục đích trước khi join

Một hợp đồng làm giàu cần trả lời:

```text
Một hàng đầu vào là gì?
Một hàng đầu ra phải tiếp tục là gì?
Khóa tra cứu nằm trong namespace nào?
Cần thuộc tính có hiệu lực tại sự kiện hay phân loại hiện tại?
Mỗi bản ghi được phép khớp bao nhiêu hàng?
Nếu không khớp, giữ, chờ, cách ly hay loại theo chính sách nào?
Dùng snapshot/phiên bản tham chiếu nào để có thể tính lại?
```

### 2.1. Mặc định kiểm tra quan hệ nhiều–một

Nếu grain đầu vào là một sự kiện thanh toán và đầu ra vẫn là một sự kiện, mỗi join bổ sung thuộc tính thường cần tối đa một kết quả cho một fact tại mốc tra cứu.

Một khách hàng có thể có nhiều phiên bản trong dimension, nhưng một sự kiện tại một thời điểm phải khớp tối đa một phiên bản theo hợp đồng lịch sử. Nhiều phiên bản đúng trong toàn lịch sử không phải lý do cho phép nhân fact tại một thời điểm.

Nếu nghiệp vụ thật sự là nhiều–nhiều, chẳng hạn sản phẩm có nhiều nhãn, cần biểu diễn bridge hoặc bảng con và quy tắc tổng hợp/phân bổ rõ. Không join phẳng rồi cộng amount lặp cho mọi nhãn mà vẫn gọi đó là cùng một metric.

### 2.2. Grain của đầu ra không nên đổi ngầm

Các kiểm tra count, uniqueness của fact ID và tổng amount trước/sau giúp phát hiện thay đổi ngoài ý định. Chúng không thay kiểm tra nội dung thời gian nhưng là những hàng rào quan trọng.

Nếu một phép biến đổi chủ đích tách một fact thành nhiều hàng, cần một hợp đồng khác: khóa hàng con, mức phân bổ và số liệu không bị cộng thừa. Không tắt kiểm tra grain chỉ vì truy vấn hiện tại đang nhân hàng.

### 2.3. Chọn thuộc tính lịch sử hay hiện tại

Hai câu hỏi có thể đều hợp lệ:

- Khách hàng thuộc phân khúc nào khi sự kiện xảy ra?
- Các sự kiện quá khứ thuộc khách hàng đang ở phân khúc nào hiện nay?

Câu thứ nhất cần tra theo thời điểm hiệu lực. Câu thứ hai dùng một bản phân loại hiện tại có mốc chốt. Không dùng một bảng overwritten hiện tại để tuyên bố đã tạo phân loại lịch sử đúng.

Một pipeline có thể cung cấp cả hai thuộc tính, nhưng nên đặt tên và lineage khác nhau. Người dùng cần biết thay đổi dimension có làm phân loại lại các fact cũ hay không.

## 3. Bộ dữ liệu thực hành

Toàn bộ dữ liệu thuộc namespace nguồn `checkout`. Grain fact là một sự kiện logic có `event_id` duy nhất trong namespace đó. Không có bản giao lặp hoặc payload xung đột trong tập fact này.

Mọi thời gian dưới đây dùng UTC năm 2026. Event date là 00:00 UTC của ngày ghi trong bảng để đơn giản hóa phép so ranh giới. `amount` dùng cùng một đơn vị số tiền học tập, không chỉ định loại tiền.

### 3.1. Sáu fact nguồn

| Event | Event date | Observed date | Customer | Product | Raw status | Amount |
|---|---|---|---|---|---|---:|
| E01 | 2026-01-20 | 2026-02-08 | C1 | P1 | ` paid ` | 100 |
| E02 | 2026-02-05 | 2026-02-05 | C1 | P2 | `PAID` | 80 |
| E03 | 2026-02-10 | 2026-02-10 | C2 | P1 | `settled` | 120 |
| E04 | 2026-02-12 | 2026-02-12 | C3 | P2 | `paid` | 60 |
| E05 | 2026-02-15 | 2026-02-15 | C2 | P9 | `unknown` | 40 |
| E06 | 2026-02-01 | 2026-02-01 | C1 | P1 | `paid` | 50 |

E01 đến sau ngày chuyển phân khúc của C1 nhưng có event time thuộc giai đoạn trước đó. E06 nằm đúng ranh giới 2026-02-01, dùng để kiểm tra điều kiện biên.

Tổng amount của tập fact là `100 + 80 + 120 + 60 + 40 + 50 = 450`. Đây là tổng trường amount của đầu vào, chưa tự là doanh thu đã xác nhận, vì còn trạng thái nguồn chưa ánh xạ được.

### 3.2. Dimension khách hàng có hiệu lực

Dùng snapshot dimension khách hàng có định danh D9:

| Customer SK | Customer ID | Segment | Valid from UTC | Valid to UTC, loại trừ |
|---:|---|---|---|---|
| 101 | C1 | RETAIL | 2026-01-01 | 2026-02-01 |
| 102 | C1 | VIP | 2026-02-01 | Chưa có mốc kết thúc |
| 201 | C2 | SMB | 2026-01-01 | Chưa có mốc kết thúc |

Không có C3 trong D9. Các khoảng là nửa mở `[valid_from, valid_to)`; valid_to rỗng biểu thị chưa có điểm kết thúc trong snapshot, không phải bằng chứng tuyệt đối không thể có phiên bản sau.

Đây là dimension kiểu giữ phiên bản lịch sử theo hiệu lực. Các phiên bản cùng Customer ID không phải bản sao có thể xóa chỉ vì cùng khóa nghiệp vụ.

### 3.3. Dimension sản phẩm ở snapshot cố định

Dùng snapshot sản phẩm R7:

| Product code | Product name | Category |
|---|---|---|
| P1 | Product One | ELECTRONICS |
| P2 | Product Two | BOOKS |

Không có P9. Mỗi product code xuất hiện một lần trong R7. Snapshot này không có khoảng hiệu lực; category được hiểu là phân loại **theo R7**, không khẳng định là category tại ngày sự kiện.

Nếu cần phân loại sản phẩm theo lịch sử, phải có lịch sử hoặc dữ liệu nguồn tương ứng. Không tự suy khoảng thời gian cho R7 từ các event date của fact.

### 3.4. Bảng trạng thái tham chiếu có phiên bản

Dùng bộ ánh xạ S3, riêng cho miền trạng thái của checkout:

| Normalized source status | Canonical status |
|---|---|
| paid | CAPTURED |
| settled | CAPTURED |

Quy tắc miền này cho phép bỏ khoảng trắng hai đầu và đổi chữ ASCII hoa thành thường trước khi tra. Do đó ` paid ` và `PAID` trở thành `paid`.

`unknown` không được khai báo trong S3. Không tự đổi nó thành CAPTURED, REJECTED hoặc một quyết định nghiệp vụ khác. Cần giữ raw status và trạng thái chất lượng “chưa ánh xạ”.

### 3.5. Đề thực hành

Tạo đầu ra vẫn có đúng sáu fact, bổ sung segment/customer SK theo event time, category theo R7 và canonical status theo S3. Giữ fact không khớp cùng cờ chất lượng; không cho một fact được nhân thành nhiều hàng.

Trước khi xem đáp án, hãy xác định E01 và E06 khớp phiên bản C1 nào, fact nào thiếu từng loại thuộc tính, tổng amount có còn 450 không và bao nhiêu fact có đầy đủ ba nhóm thuộc tính.

Không cộng dữ liệu dimension vào tổng amount của fact. Dimension cung cấp thuộc tính, không phải các giao dịch bổ sung.

## 4. Kiểm tra tài nguyên tra cứu trước khi chạy enrichment

### 4.1. Kiểm tra key duy nhất ở snapshot sản phẩm và trạng thái

```sql
SELECT product_code, COUNT(*) AS row_count
FROM product_snapshot_r7
GROUP BY product_code
HAVING COUNT(*) > 1;
```

```sql
SELECT normalized_source_status, COUNT(*) AS row_count
FROM status_reference_s3
GROUP BY normalized_source_status
HAVING COUNT(*) > 1;
```

Với bộ dữ liệu, hai truy vấn cần không có hàng. Nếu key lặp cùng nội dung do các lần giao, có thể chuẩn hóa snapshot theo một hợp đồng xác định trước; nếu payload khác nhau, cần phân giải thay vì chọn một hàng ngẫu nhiên.

Các ví dụ chỉ có một nguồn và một miền mã. Khi nhiều nguồn/miền dùng chung bảng, thêm chúng vào khóa và điều kiện join; không bỏ namespace khỏi phép kiểm tra uniqueness.

### 4.2. Kiểm tra khoảng khách hàng không chồng lấn

Trong D9, C1 có hai khoảng tiếp giáp đúng ngày 02-01. Chúng không chồng lấn theo quy ước nửa mở.

Nếu hai khoảng cùng Customer ID cùng chứa một event time, đó là nhiều ứng viên cho cùng fact. Cần báo lỗi dimension hoặc áp quy tắc có thẩm quyền đã được định nghĩa, không chỉ thêm `DISTINCT` sau join.

Cũng cần kiểm tra `valid_from` hợp lệ, `valid_to > valid_from` khi có điểm kết thúc, và kiểu/timezone nhất quán. Một ngày kết thúc được hiểu là “bao gồm cả ngày” không thể dùng như timestamp loại trừ mà không có phép chuyển đổi rõ.

### 4.3. Giữ phiên bản/snapshot đủ để tái tạo

D9, R7 và S3 là định danh các bộ tra cứu của bài. Một lần chạy nên lưu chúng cùng phiên bản logic và mốc fact đầu vào.

Chỉ ghi thời điểm chạy mà không giữ bản tham chiếu hoặc cơ chế đọc lại có thể không đủ để tạo lại kết quả. Nếu R7 bị ghi đè, category của một lần replay sau có thể khác dù fact không đổi.
## 5. Join dimension theo đúng thời điểm hiệu lực

### 5.1. Điều kiện gồm cả khóa và khoảng thời gian

Với fact có event time `event_at`, điều kiện D9 là:

```sql
f.customer_id = c.customer_id
AND f.event_at >= c.valid_from
AND (c.valid_to IS NULL OR f.event_at < c.valid_to)
```

E01 xảy ra ngày 2026-01-20 nên khớp Customer SK 101, segment RETAIL, dù pipeline nhận nó ngày 2026-02-08 khi C1 đã là VIP. Dùng observed time thay event time sẽ trả lời một câu hỏi khác.

E06 xảy ra đúng 2026-02-01 nên không nằm trong khoảng RETAIL đã kết thúc loại trừ tại đó. Nó khớp Customer SK 102, segment VIP. Không dùng `BETWEEN` bao gồm cả hai đầu nếu hai khoảng tiếp giáp được thiết kế nửa mở.

### 5.2. Kiểm tra số ứng viên trên từng fact

Trước khi công bố đầu ra, kiểm tra một fact có nhiều hơn một customer version phù hợp không:

```sql
SELECT
    f.event_id,
    COUNT(c.customer_sk) AS matched_customer_versions
FROM facts_input f
LEFT JOIN customer_dim_d9 c
    ON f.customer_id = c.customer_id
   AND f.event_at >= c.valid_from
   AND (c.valid_to IS NULL OR f.event_at < c.valid_to)
GROUP BY f.event_id
HAVING COUNT(c.customer_sk) > 1;
```

Query giả định event ID đã duy nhất trong namespace fact và customer SK không null. Với dữ liệu chính, kết quả cần rỗng. Khóa namespace phải được thêm vào group/join nếu nhiều nguồn cùng được xử lý.

Dùng `COUNT(c.customer_sk)` thay vì `COUNT(*)` để đếm số hàng dimension thực sự khớp; một LEFT JOIN không khớp vẫn tạo một hàng đầu ra chứa các cột dimension null.

Query này chỉ kiểm tra customer join. Các join sau cũng cần kiểm tra cardinality theo grain của chúng; một bảng trạng thái có hai hàng cho cùng code vẫn có thể nhân kết quả dù customer join đã đúng.

### 5.3. Đặt điều kiện thời gian trong ON khi cần giữ fact thiếu

Một mẫu dễ làm mất bản ghi:

```sql
FROM facts_input f
LEFT JOIN customer_dim_d9 c
    ON f.customer_id = c.customer_id
WHERE f.event_at >= c.valid_from
```

Các cột customer của fact không khớp là null. Điều kiện WHERE trên dimension có thể loại fact đó, khiến phép LEFT JOIN hoạt động khác mục đích giữ đầu vào.

Khi cần giữ fact thiếu để theo dõi chất lượng, đặt toàn bộ điều kiện khớp vào ON, rồi đánh cờ dựa vào key dimension. Chỉ lọc sau đó nếu hợp đồng metric chủ đích yêu cầu và có thống kê phần bị loại.

### 5.4. Không dùng DISTINCT để chữa nhân hàng

Nếu một fact khớp hai customer version khác nhau, `DISTINCT` trên tất cả cột vẫn có thể giữ cả hai vì segment hoặc SK khác. Nếu chỉ distinct các cột fact, lỗi dimension bị che mà thuộc tính enrichment không còn được quyết định rõ.

`ROW_NUMBER()` cũng không tự giải quyết xung đột. Chọn version có ngày bắt đầu lớn nhất chỉ hợp lệ nếu đó là quy tắc có thẩm quyền của mô hình, không phải một mẹo để buộc số hàng giảm.

Với hợp đồng D9, nhiều hàng cùng chứa event time là lỗi cần chặn công bố phạm vi ảnh hưởng và phân giải dimension. Không tự loại ứng viên cho tới khi tổng amount quay về con số mong muốn.

## 6. SQL làm giàu giữ nguyên grain

Giả sử dữ liệu thời gian đã được nạp thành timestamp UTC đúng kiểu; khóa fact hợp lệ và duy nhất; các kiểm tra tài nguyên tra cứu ở trên đã đạt. SQL minh họa:

```sql
WITH normalized_facts AS (
    SELECT
        event_id,
        event_at,
        observed_at,
        customer_id,
        product_code,
        raw_status,
        LOWER(TRIM(raw_status)) AS status_lookup_key,
        amount
    FROM facts_input
)
SELECT
    f.event_id,
    f.event_at,
    f.observed_at,
    f.customer_id,
    f.product_code,
    f.raw_status,
    f.status_lookup_key,
    f.amount,
    c.customer_sk,
    c.segment,
    p.category AS category_at_r7,
    s.canonical_status,
    CASE
        WHEN c.customer_sk IS NULL THEN 'MISSING'
        ELSE 'MATCHED'
    END AS customer_lookup_status,
    CASE
        WHEN p.product_code IS NULL THEN 'MISSING'
        ELSE 'MATCHED'
    END AS product_lookup_status,
    CASE
        WHEN s.normalized_source_status IS NULL THEN 'MISSING'
        ELSE 'MATCHED'
    END AS status_lookup_status,
    'D9' AS customer_dimension_snapshot,
    'R7' AS product_dimension_snapshot,
    'S3' AS status_reference_version
FROM normalized_facts f
LEFT JOIN customer_dim_d9 c
    ON f.customer_id = c.customer_id
   AND f.event_at >= c.valid_from
   AND (c.valid_to IS NULL OR f.event_at < c.valid_to)
LEFT JOIN product_snapshot_r7 p
    ON f.product_code = p.product_code
LEFT JOIN status_reference_s3 s
    ON f.status_lookup_key = s.normalized_source_status;
```

LOWER/TRIM chỉ được dùng vì miền trạng thái của ví dụ đã cho phép. Không áp dụng cùng phép chuẩn hóa lên customer ID hoặc product code mà chưa xác nhận hợp đồng của chúng.

Các tên bảng được coi là nội dung đã chốt của D9/R7/S3. Ghi nhãn snapshot trong output không tự cố định một bảng có thể bị thay ngầm; môi trường thật cần snapshot vật lý, version đọc hoặc cơ chế truy vết tương ứng.

### 6.1. Kết quả mong đợi

Dấu `—` biểu thị chưa tìm được thuộc tính, không phải một giá trị nghiệp vụ đoán được:

| Event | Customer SK | Segment theo event time | Category theo R7 | Status theo S3 | Amount |
|---|---:|---|---|---|---:|
| E01 | 101 | RETAIL | ELECTRONICS | CAPTURED | 100 |
| E02 | 102 | VIP | BOOKS | CAPTURED | 80 |
| E03 | 201 | SMB | ELECTRONICS | CAPTURED | 120 |
| E04 | — | — | BOOKS | CAPTURED | 60 |
| E05 | 201 | SMB | — | — | 40 |
| E06 | 102 | VIP | ELECTRONICS | CAPTURED | 50 |

Mỗi event còn đúng một hàng. Amount không bị thay đổi, tổng vẫn là 450. E04 chưa có customer; E05 thiếu cả product và status mapping, nhưng không biến mất khỏi đầu ra làm giàu theo chính sách của bài.

### 6.2. Đánh giá mức phủ với mẫu số rõ ràng

| Kiểm tra | Số fact khớp | Tỷ lệ trên sáu fact |
|---|---:|---:|
| Customer version theo event time | 5 | 83,33% |
| Product theo R7 | 5 | 83,33% |
| Status theo S3 | 5 | 83,33% |
| Đầy đủ cả ba nhóm thuộc tính | 4 | 66,67% |

Có ba trường hợp thiếu theo từng phép tra, nhưng chỉ hai fact có ít nhất một vấn đề: E04 và E05. Không cộng các bộ đếm thiếu rồi gọi đó là số fact lỗi, vì chúng có thể chồng lấp.

Amount của bốn fact đầy đủ là 350; hai fact thiếu có tổng amount 100, tương đương khoảng 22,22% amount đầu vào. Tỷ lệ dòng thiếu và tỷ lệ giá trị liên quan là hai cách nhìn khác nhau.

Các tỷ lệ không cho biết mọi thiếu hụt đều có cùng ảnh hưởng. Một bảng báo cáo theo trạng thái có thể vẫn sử dụng E04 vì status đã ánh xạ, trong khi phân tích phân khúc cần công bố nhóm chưa biết hoặc xử lý thiếu customer.

### 6.3. Đối soát tổng theo nhóm chưa biết

Nếu báo cáo segment theo event time và giữ nhóm chưa biết riêng:

```text
RETAIL:           100
VIP:               80 + 50 = 130
SMB:              120 + 40 = 160
Chưa biết segment: 60
Tổng:             450
```

Category theo R7 có ELECTRONICS 270, BOOKS 140 và chưa biết 40. Status theo S3 có CAPTURED 410 và chưa ánh xạ 40.

Không gọi phần chưa ánh xạ là từ chối hoặc thất bại chỉ vì nó không ở CAPTURED. Nếu một metric chỉ tính CAPTURED, hợp đồng có thể chọn 410 trên tập này nhưng phải mô tả rõ phần 40 chưa phân loại và kiểm soát khả năng bổ sung sau đó.

Không lấy 350 của các hàng đầy đủ rồi gọi đó là toàn bộ amount của nguồn. Loại hàng vì thiếu một thuộc tính không liên quan đến metric có thể tạo thiên lệch không cần thiết.

## 7. Chọn chính sách cho fact không khớp

### 7.1. Giữ fact và để thuộc tính chưa biết

Đây là chính sách của bài: giữ trường nguồn, trả thuộc tính thiếu và cờ chất lượng. Có thể dùng một unknown member có surrogate key theo quy ước mô hình, nhưng không tự cấp cho nó một segment/category có ý nghĩa thật.

Nếu dùng key 0 hoặc một key riêng cho unknown, cần dành riêng và bảo đảm nó không đụng một thực thể thật. Null trong một thuộc tính hợp lệ cũng khác với không tìm thấy hàng dimension; nên dùng key/cờ match để phân biệt.

### 7.2. Chờ dữ liệu tham chiếu đến sau

Fact có thể tới trước dimension vì hai đường thu thập có tiến độ khác nhau. Có thể giữ công việc pending rồi retry sau, với thời hạn, danh tính và cách kiểm soát tải rõ ràng.

Chờ vô hạn làm tăng state hoặc backlog. Hết thời hạn cần có hành động như xuất trạng thái chưa biết, cách ly phạm vi hoặc chuyển đối soát. Việc snapshot D9 thiếu C3 chưa chứng minh C3 không bao giờ tồn tại; chỉ chứng minh phép tra trong phạm vi hiện tại chưa khớp.

### 7.3. Inferred member

Một số mô hình có thể tạo một hàng đại diện chưa đầy đủ cho khóa nghiệp vụ đã biết, rồi bổ sung thuộc tính sau. Việc này cần hợp đồng về surrogate key, cập nhật, hiệu lực và phân biệt dữ liệu suy ra với dữ liệu nguồn xác nhận.

Không gán bừa segment cho inferred member. Nếu sau đó nhận lịch sử có nhiều phiên bản, cần tra lại đúng phiên bản theo event time, không chỉ cập nhật tên trên một hàng đại diện rồi coi mọi fact lịch sử đều đúng.

### 7.4. Loại hoặc cách ly theo hợp đồng

Một quy trình có thể yêu cầu đầy đủ thuộc tính trước khi công bố vào bảng gold. Khi đó cần giữ raw/staging, số lượng/amount bị giữ lại và trách nhiệm giải quyết. Không dùng INNER JOIN như một cách loại âm thầm.

Một lỗi khóa nguồn, một mã tham chiếu mới chưa hỗ trợ và một dimension chưa tới là các nguyên nhân khác nhau. Cờ lỗi có thể phân loại cụ thể hơn `MISSING` khi có đủ bằng chứng; không suy nguyên nhân từ một lần join rỗng.

## 8. Đến muộn ở dimension và sửa kết quả đã làm giàu

### 8.1. Thêm C3 rồi bổ sung E04

Tình huống độc lập: một snapshot dimension sau D9 bổ sung một phiên bản C3 bao phủ event time 2026-02-12. Khi đó E04 có thể được làm giàu lại theo chính sách công bố.

Điều cần kiểm tra là hiệu lực của phiên bản vừa tới, không chỉ có key C3. Nếu C3 chỉ có hiệu lực từ tháng Ba, nó không giải quyết được phép tra lịch sử cho E04 tháng Hai.

Lần sửa cần giữ event ID E04 và ghi provenance mới, không append một sự kiện E04 thứ hai vào bảng fact chuẩn. Một bảng snapshot hoặc upsert theo khóa fact cần giao thức tránh bản cũ ghi đè bản mới.

### 8.2. Bản sửa hồi tố của một thuộc tính

Nếu dimension sửa segment quá khứ, các fact trong khoảng bị sửa có thể cần tái phân loại. Chỉ làm giàu các fact mới nhận sẽ để lịch sử đích không nhất quán với chính sách “theo bản sửa mới nhất”.

Có thể xác định các fact bị ảnh hưởng bằng khóa và giao khoảng event time, tính lại vào candidate rồi kiểm chứng grain, key và tổng. Cần ghi rõ báo cáo có chủ đích thay lịch sử hay giữ cách hiểu tại lần công bố đầu.

Nếu mục tiêu là tái hiện báo cáo đã biết tại một thời điểm, cần metadata/version hệ thống tương ứng. Một dimension có valid_from/valid_to nghiệp vụ chưa tự chứa toàn bộ lịch sử về lúc pipeline biết và chấp nhận các bản sửa.

### 8.3. Sửa mapping trạng thái không chỉ là thay một nhãn

Nếu S4 định nghĩa thêm `unknown` thành một giá trị chuẩn có thẩm quyền, các metric lọc theo trạng thái có thể thay đổi. Phải kiểm tra ý nghĩa mới, phạm vi hiệu lực và fact nào cần xử lý lại.

Không dùng một ánh xạ mới để “làm tỷ lệ match đạt 100%” mà không có xác nhận nghiệp vụ. Trạng thái chưa biết là một tín hiệu dữ liệu cần quản lý, không phải lỗi thẩm mỹ trong dashboard.
## 9. Chọn cách thực thi mà không đổi ý nghĩa join

### 9.1. Join theo lô trong kho dữ liệu hoặc lakehouse

Một lần biến đổi theo lô có thể đọc snapshot fact và các snapshot dimension/reference đã chốt, rồi tạo candidate. Cần giữ cùng bộ tra cứu trong toàn lần chạy; không để partition đầu dùng R7 còn partition sau dùng R8 chỉ vì bảng bị cập nhật giữa chừng.

Nếu nền tảng hỗ trợ snapshot/version đọc, có thể dùng chúng để cố định dữ liệu. Nếu không, cần một cách lấy bản tham chiếu ổn định tương ứng với mức nhất quán được yêu cầu. Ghi một timestamp chạy job không tự bảo đảm nhiều truy vấn đã thấy cùng trạng thái.

Trong Spark hoặc một engine phân tán, broadcast một bảng nhỏ có thể giảm chi phí trao đổi dữ liệu trong điều kiện phù hợp. Nó không sửa key trùng, khoảng chồng lấn hoặc mapping sai thời gian. Chiến lược thực thi và hợp đồng nghiệp vụ là hai quyết định riêng.

### 9.2. Lookup tới dịch vụ hoặc kho bên ngoài

Một pipeline có thể tra dimension qua API hoặc key–value store. Khi đó cần xét độ trễ, timeout, mức nhất quán và khả năng trả dữ liệu lịch sử.

Một API chỉ trả customer hiện tại không thể tự cung cấp segment theo event time của E01. Truyền event time vào log của lời gọi không làm API có thêm khả năng temporal nếu hợp đồng của nó không hỗ trợ.

Cần phân biệt `NOT_FOUND` với timeout, lỗi quyền và phụ thuộc không hoạt động. Chuyển mọi lỗi gọi dịch vụ thành “khách hàng chưa biết” có thể làm che một sự cố hạ tầng và công bố nhiều kết quả thiếu không đúng lý do.

Có thể dùng retry hữu hạn hoặc pending, nhưng phải giữ danh tính fact và không tạo thêm tác động khi kết quả cũ được xử lý lại.

### 9.3. Cache đúng cả khóa lẫn phiên bản thời gian

Cache chỉ theo `customer_id = C1` có thể trả cùng một segment cho E01 và E06, dù một fact cần RETAIL và một fact cần VIP.

Một cache temporal cần giữ lịch sử/khả năng tra khoảng hoặc khóa cache đủ phân biệt yêu cầu và bộ dữ liệu tham chiếu. Cache cho R7 có thể dùng product code cùng định danh snapshot nếu mọi giá trị trong snapshot bất biến theo hợp đồng.

TTL của cache giới hạn độ cũ theo cơ chế vận hành, không tự là valid_to nghiệp vụ. Một entry hết TTL không chứng minh khách hàng thay segment; một entry còn TTL cũng không chứng minh nó đúng cho mọi event date.

Cache kết quả không tìm thấy còn có thể giữ E04 ở trạng thái thiếu sau khi C3 đã được bổ sung. Cần chính sách hết hạn/vô hiệu hóa và đường re-enrichment rõ. Nếu lần chạy yêu cầu snapshot D9 cố định, việc C3 xuất hiện ở snapshot mới không nên ngầm thay kết quả giữa chừng của lần chạy D9.

### 9.4. Enrichment liên tục với một luồng dimension thay đổi

Khi fact và dimension đều cập nhật liên tục, pipeline cần biết phiên bản nào dùng cho một fact, cách xử lý tiến độ hai đầu vào và state lịch sử cần giữ.

Thứ tự nhận không tự là thứ tự hiệu lực. Nếu fact tới trước bản dimension có hiệu lực quá khứ, cần pending hoặc đường sửa; nếu dimension hiện tại được ghi đè, có thể mất dữ liệu cần cho fact đến muộn.

Một temporal join hoặc lookup được engine hỗ trợ có những điều kiện cụ thể về key, thời gian và state. Không suy ra semantics chỉ từ tên API. Khi hiện thực phải kiểm tra đúng phiên bản runtime và khả năng nguồn cung cấp lịch sử.

Giữ đủ lịch sử dimension có chi phí. Nếu state lịch sử bị dọn trước lúc E01 đến, pipeline có thể cần tra kho lịch sử bên ngoài hoặc chuyển đối soát, thay vì gán VIP hiện tại cho nó để làm match thành công.

## 10. Lineage của các trường được bổ sung

### 10.1. Giữ trường nguồn bên cạnh thuộc tính chuẩn

Đầu ra nên giữ customer ID, product code và raw status hoặc tham chiếu đáng tin cậy tới raw. Khi canonical status bị hỏi, có thể giải thích nó đến từ code nào và phiên bản ánh xạ nào.

Không ghi đè `raw_status = "unknown"` thành `CAPTURED` rồi mất dấu nguồn. Tương tự, không thay customer ID bằng surrogate key mà không giữ khả năng truy vết về khóa nghiệp vụ.

Một output có thể mang:

```text
event_id và namespace
raw record reference
customer_id, event_at
customer_sk được chọn, customer dimension snapshot
category và product snapshot
raw status, normalized lookup key, reference version
lookup status theo từng nhóm thuộc tính
logic version, computation run ID
```

Không phải mọi cột đều phải xuất vào bảng phục vụ người dùng. Có thể giữ lineage ở bảng kỹ thuật liên kết bằng khóa, miễn là đủ để điều tra và tính lại.

### 10.2. Surrogate key cần ngữ cảnh

Customer SK 101 nhận diện hàng RETAIL của C1 trong bộ dimension của ví dụ. Nếu dựng lại dimension bằng một hệ cấp key khác, số 101 không tự có ý nghĩa giống hệt ở môi trường mới.

Một fact chỉ giữ số SK mà không có catalog/snapshot và quan hệ với business key có thể khó phục hồi hoặc di chuyển. Cần xác định miền duy nhất của surrogate key và cách giữ ổn định qua các lần nạp.

Nếu một dimension thay lịch sử khiến fact cần trỏ sang một customer SK khác, đó là một lần cập nhật enrichment phải được theo dõi. Không tạo một event ID mới cho cùng fact chỉ vì key dimension đã đổi.

### 10.3. Chọn giữa tái lập và cập nhật theo bản mới

Replay với cùng D9/R7/S3 và cùng logic nhằm tái tạo kết quả trong bài. Replay với snapshot mới có thể là một lần tái phân loại có chủ đích.

Cả hai đều có thể hữu ích, nhưng không nên dùng nhãn “chạy lại” mà không ghi đang giữ hay thay bộ tham chiếu. Kết quả khác do R8 không nhất thiết là lỗi engine; cũng không được gọi là giống bản cũ nếu các thuộc tính đã đổi.

Có thể giữ kết quả nhiều lần chạy để so sánh rồi công bố một bản có thẩm quyền. Run ID là lineage, không phải khóa nghiệp vụ khiến cùng sự kiện được phép bị cộng nhiều lần trong bảng chuẩn.

### 10.4. Hạn chế trường nhạy cảm được mang tiếp

Consumer có quyền đọc dimension đầy đủ không có nghĩa mọi trường nên được sao chép vào bảng phân tích. Chọn các thuộc tính cần cho mục tiêu và cấp quyền phù hợp ở từng đích.

Log/debug của phép join có thể vô tình chứa hồ sơ khách hàng. Nên dùng key/tham chiếu có kiểm soát và giới hạn payload trong hệ thống quan sát. Dimension snapshot, cache và state enrichment cũng có thể chứa dữ liệu nhạy cảm và cần vòng đời lưu/khôi phục phù hợp.

## 11. Kiểm chứng đầu ra và metric phụ thuộc

### 11.1. Kiểm tra fact duy nhất trước và sau join

```sql
SELECT event_id, COUNT(*) AS row_count
FROM enriched_candidate
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Với grain của bài, kết quả cần rỗng. Cũng cần kiểm tra đầu vào có Event ID null/trùng; nếu upstream đã giao lặp, phải áp hợp đồng danh tính trước khi đánh giá enrichment.

Đếm dòng và tổng trước/sau:

```sql
SELECT COUNT(*) AS fact_count, SUM(amount) AS amount_total
FROM enriched_candidate;
```

Kỳ vọng là count 6, sum 450. Những con số này là cần thiết cho hợp đồng giữ fact, nhưng chưa đủ để xác nhận segment đúng thời điểm. Một join sai sang VIP cho E01 vẫn có thể giữ nguyên cả hai số.

### 11.2. Kiểm tra mapping và ranh giới hiệu lực

Đối chiếu từng Event ID với Customer SK, segment, category và canonical status expected. Các điểm đặc biệt của bài là:

```text
E01 -> SK 101, RETAIL dù nhận sau ngày chuyển VIP.
E06 -> SK 102, VIP ở đúng biên 2026-02-01.
E04 -> customer MISSING, fact vẫn có mặt.
E05 -> product/status MISSING, fact vẫn chỉ có một hàng.
```

Một bảng tham chiếu trùng key có thể làm nhân fact, một khoảng khách hàng chồng lấn có thể tạo hai SK, còn một điều kiện WHERE sai có thể loại fact thiếu. Mỗi loại cần bằng chứng riêng khi kiểm chứng.

### 11.3. Kiểm tra nhiều–nhiều nếu nghiệp vụ có chủ đích

Nếu thêm nhãn sản phẩm và mỗi sản phẩm có nhiều nhãn, bảng sự kiện–nhãn có grain khác enriched fact một hàng. Một báo cáo theo nhãn có thể cố ý đếm sự kiện ở nhiều nhóm, nhưng tổng xuyên nhóm sẽ có thể tính chồng.

Có thể giữ bridge riêng, cung cấp một nhãn chính có thẩm quyền hoặc phân bổ theo trọng số có tổng phù hợp. Lựa chọn phải nằm trong định nghĩa metric. Không dùng `COUNT(DISTINCT event_id)` để chữa mọi phép SUM đã bị nhân trước đó.

### 11.4. Unknown và số liệu công bố

Các bảng phục vụ nên cho biết cách dùng unknown member hoặc null. Người dùng cần phân biệt amount thật bằng 0, nhóm phân khúc chưa biết và không có dữ liệu nguồn.

Một metric theo customer segment có thể giữ E04 trong nhóm chưa biết; một metric cần chỉ các trạng thái đã chuẩn hóa có thể loại E05 theo điều kiện cụ thể. Mỗi metric cần công bố denominator và phần bị loại nếu ảnh hưởng cách diễn giải.

Không đặt một kiểm tra buộc match 100% rồi thêm mapping giả để vượt kiểm tra. Tốt hơn là có ngưỡng/chính sách phản ánh hợp đồng nguồn, cảnh báo đúng nguyên nhân và quy trình sửa các fact bị ảnh hưởng.

Các kiểm tra trên là tiêu chí được đề xuất cho môi trường phát triển và vận hành. Bài không tuyên bố đã thực thi các truy vấn hoặc chạy một vòng kiểm thử công cụ.

## 12. Vận hành quy trình enrichment

Có thể theo dõi các thông tin sau theo nguồn, miền code, snapshot và phiên bản logic:

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Cardinality | Fact đầu vào/đầu ra, key trùng, số ứng viên | Phát hiện mất hoặc nhân fact |
| Mức phủ | Match/missing theo từng phép tra và theo fact | Xác định thuộc tính chưa đầy đủ |
| Giá trị liên quan | Amount của fact thiếu hoặc bị giữ | Đánh giá tác động ngoài số dòng |
| Temporal | Không có khoảng phù hợp, khoảng chồng lấn, fact đến muộn | Kiểm tra lịch sử dimension |
| Tài nguyên tra cứu | Lookup latency, timeout, lỗi quyền, cache hit | Tách thiếu dữ liệu với lỗi dịch vụ |
| Phiên bản | D9/R7/S3 hoặc các version thực tế | Giải thích kết quả và replay |
| Sửa dữ liệu | Pending được giải quyết, fact làm giàu lại, lỗi tái diễn | Theo dõi công việc còn tồn |

Không gộp timeout với missing code vào cùng một bộ đếm mà mất nguyên nhân. Tỷ lệ cache hit cao cũng không chứng minh cache chứa phiên bản phù hợp theo event time.

Một runbook khi mức phủ giảm có thể bắt đầu bằng kiểm tra phiên bản tra cứu, phạm vi namespace, chuẩn hóa code, tiến độ dimension và tình trạng lookup. Sau đó xác định fact bị ảnh hưởng, sửa dữ liệu/logic đúng trách nhiệm và làm giàu lại vào candidate có thể đối soát.

Trước khi công bố candidate sửa, kiểm tra số Event ID, thuộc tính thay đổi, amount và quyền ghi so với luồng trực tiếp. Một candidate cũ không được ghi đè bản mới chỉ vì hoàn tất sau. Nếu dùng snapshot lakehouse, cần xác nhận người tiêu thụ đang đọc đúng snapshot đã được kiểm chứng.

Các bước staging, kiểm tra, re-enrichment và công bố có thể được điều phối bằng công cụ DataOps. Việc điều phối nên giữ mốc đầu vào và version tham chiếu, thay vì chỉ xếp lịch một câu join không có khả năng truy vết.
## 13. Bài tập củng cố

Dùng sáu fact và đúng D9, R7, S3 ở mục 3. Các tình huống bổ sung là độc lập; không tự thêm hàng dimension vào bộ dữ liệu chính.

### Bài 1: Grain và điều kiện join

Nêu grain của fact đầu vào và đầu ra mong muốn. Vì sao C1 có hai hàng trong D9 vẫn hợp lệ, còn join customer chỉ theo ID sẽ không đủ? Điều kiện nào bổ sung để có tối đa một phiên bản phù hợp cho mỗi event?

### Bài 2: Event time và observed time

E01 có event date 2026-01-20 nhưng được quan sát ngày 2026-02-08. Theo câu hỏi phân khúc khi sự kiện xảy ra, cần chọn Customer SK/segment nào? Nếu dùng observed time, câu hỏi và kết quả có thể đổi thế nào?

### Bài 3: Ranh giới khoảng

E06 nằm đúng ngày 2026-02-01 UTC. Nó khớp RETAIL hay VIP? Vì sao dùng điều kiện bao gồm cả valid_to cho RETAIL có thể nhân fact ở mốc này?

### Bài 4: Mức phủ

Tính số/tỷ lệ fact khớp customer, product và status. Bao nhiêu fact đầy đủ cả ba? Có thể cộng ba bộ đếm thiếu để suy số fact có vấn đề không? Tính tổng amount của các fact thiếu ít nhất một nhóm thuộc tính.

### Bài 5: Bảo toàn số liệu

Tính count và sum đầu ra theo chính sách giữ fact thiếu. Nếu chỉ giữ fact đầy đủ ba nhóm, count và sum còn bao nhiêu? Vì sao không nên coi phần còn lại đó là toàn bộ amount của nguồn?

### Bài 6: LEFT JOIN và WHERE

Một truy vấn LEFT JOIN customer rồi đặt điều kiện `event_at >= c.valid_from` trong WHERE. E04 không có customer trong D9 có thể bị xử lý thế nào? Cần đặt các điều kiện khớp ở đâu để giữ được fact này?

### Bài 7: Một code có nhiều kết quả

Tình huống độc lập: S3 có hai hàng `paid`, mỗi hàng trỏ tới một canonical status khác nhau. Vì sao DISTINCT sau join hoặc chọn dòng đầu bằng ROW_NUMBER chưa tự giải quyết đúng? Cần làm gì với candidate trước khi công bố?

### Bài 8: Product snapshot và lịch sử

R7 không có valid_from/valid_to. Có thể gọi category lấy từ nó là category tại ngày xảy ra sự kiện cho mọi fact không? Muốn trả lời câu hỏi category lịch sử, cần thêm loại dữ liệu hoặc hợp đồng nào?

### Bài 9: Dimension đến muộn và cache

Một snapshot mới bổ sung C3 nhưng chỉ có hiệu lực từ 2026-03-01. Nó đã giải quyết được thiếu customer cho E04 chưa? Nếu cache chỉ theo customer ID hoặc cache not-found quá lâu, có những rủi ro gì?

### Bài 10: Replay và lineage

Một lần chạy dùng D9/R7/S3, lần chạy sau dùng các bản mới hơn. Vì sao chỉ giữ event ID và computed time chưa đủ để giải thích khác biệt? Những thông tin nào nên đi cùng kết quả hoặc bảng lineage?

## 14. Tự đối chiếu

**Bài 1.** Một hàng đại diện cho một sự kiện logic, giữ một hàng ở đầu ra enrichment. D9 giữ lịch sử nên C1 có hai phiên bản hợp lệ trong các khoảng khác nhau. Join phải thêm `event_at >= valid_from` và `event_at < valid_to` khi có điểm kết thúc, cùng điều kiện key/namespace. Các khoảng không được chồng lấn tại mốc fact nếu hợp đồng yêu cầu một phiên bản.

**Bài 2.** Chọn SK 101, RETAIL theo event time tháng Một. Dùng observed time tháng Hai có thể chọn SK 102, VIP, tức phân loại theo thời điểm pipeline nhận dữ liệu chứ không theo thời điểm sự kiện. Sự khác nhau cần là lựa chọn có chủ đích, không một thay thế ngầm để tăng match rate.

**Bài 3.** Chọn VIP, SK 102. RETAIL kết thúc loại trừ ngay 02-01. Nếu cùng bao gồm điểm đó cho RETAIL và VIP, E06 có thể khớp hai hàng rồi amount 50 xuất hiện hai lần trong một phép tổng không được thiết kế cho nhiều–nhiều.

**Bài 4.** Mỗi phép tra khớp 5/6, khoảng 83,33%. Bốn fact đầy đủ cả ba là E01, E02, E03 và E06, tương đương 66,67%. Không cộng ba bộ đếm thiếu vì E05 thiếu hai nhóm. Hai fact có vấn đề E04/E05 mang amount `60 + 40 = 100`, khoảng 22,22% tổng 450.

**Bài 5.** Đầu ra giữ count 6, sum 450. Chỉ fact đầy đủ còn count 4, sum 350. Phần 100 bị bỏ vì thiếu thuộc tính không đồng nghĩa không có sự kiện hoặc không có amount; quyết định lọc phải theo metric cụ thể và có thể tạo thiên lệch nếu thiếu không liên quan tới metric đó.

**Bài 6.** Các cột customer của E04 là null, nên điều kiện WHERE dựa trên valid_from không đạt và có thể loại fact. Đặt điều kiện key và thời gian vào ON, sau đó giữ hàng với cờ customer MISSING. Nếu một bảng gold yêu cầu loại, thực hiện rõ như một quyết định có thống kê phần bị giữ lại.

**Bài 7.** Hai payload canonical khác nhau là một xung đột tham chiếu, không phải hai lần giao giống nhau. DISTINCT có thể còn hai hàng, còn ROW_NUMBER chỉ tạo lựa chọn kỹ thuật nếu không có quy tắc thẩm quyền. Cần phân giải hoặc chặn công bố phạm vi ảnh hưởng, giữ bằng chứng và kiểm tra lại cardinality trước khi dùng mapping.

**Bài 8.** Không thể khẳng định. Category được hiểu theo snapshot R7. Muốn lịch sử cần dimension/reference có hiệu lực hoặc thuộc tính được nguồn ghi nhận tại sự kiện, cùng quy tắc lựa chọn thời gian. Bảng hiện tại không tự cho biết quá khứ dù event date có trong fact.

**Bài 9.** Chưa, vì E04 có event time tháng Hai, trước valid_from tháng Ba. Cache C1 chỉ theo ID có thể trả VIP cho E01 sai lịch sử; cache not-found kéo dài có thể làm fact vẫn thiếu sau khi một phiên bản phù hợp đã tới. Khóa cache, lịch sử, version snapshot và chính sách refresh phải khớp câu hỏi đang trả lời.

**Bài 10.** Các bản tra cứu mới có thể chủ đích sửa phân loại hoặc mapping, trong khi computed time không chỉ ra nội dung nào được dùng. Nên giữ snapshot/version của từng dimension/reference, customer SK được chọn, business key/event time, raw code, lookup status, logic version, mốc fact đầu vào và run ID hoặc tham chiếu lineage đủ để tái tạo.

## 15. Ghi lại hợp đồng enrichment

Một bản thiết kế cho ví dụ có thể tóm tắt bằng các quyết định sau:

```text
Fact grain:
    một event_id trong namespace checkout

Customer enrichment:
    D9, business key customer_id, chọn phiên bản chứa event_at
    khoảng nửa mở; nhiều hơn một ứng viên là lỗi cần phân giải

Product enrichment:
    product_code, snapshot R7
    category là phân loại theo R7, không tự là lịch sử tại event time

Status enrichment:
    miền checkout/S3
    chuẩn hóa LOWER(TRIM) theo hợp đồng mã
    giữ raw code; giá trị chưa có mapping không được đoán

Missing policy:
    giữ fact, thuộc tính thiếu và cờ lookup riêng
    đường bổ sung/re-enrichment có danh tính và lineage

Cardinality:
    mỗi fact giữ đúng một hàng; không chữa nhân hàng bằng DISTINCT tùy ý

Công bố và replay:
    chốt fact và bộ tra cứu, kiểm tra candidate
    cập nhật theo khóa fact với giao thức chống bản cũ ghi đè
```

Trong bộ dữ liệu, E01 minh họa việc cần lịch sử đúng event time; E06 kiểm tra ranh giới khoảng; E04 và E05 làm rõ cách giữ dữ liệu chưa đủ thuộc tính. Sáu fact và tổng amount 450 được bảo toàn, trong khi những giới hạn của từng phép tra vẫn nhìn thấy được.

Làm giàu có giá trị khi các thuộc tính bổ sung có ý nghĩa, có thời điểm và có nguồn gốc rõ. Một phép join đúng cần bảo vệ cả grain của fact lẫn ngữ nghĩa của dimension/reference, rồi giữ đủ bằng chứng để giải thích hoặc sửa kết quả khi dữ liệu tham chiếu thay đổi.
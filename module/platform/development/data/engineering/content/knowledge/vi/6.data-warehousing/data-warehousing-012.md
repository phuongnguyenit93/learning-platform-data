# Dựng hub, link và satellite cho khách hàng và đơn hàng rồi so sánh với mô hình hình sao

Một thông báo nhận hôm nay có thể sửa cách phân loại những đơn đã nạp từ nhiều ngày trước. Mô hình tích hợp cần giữ bằng chứng nguồn đã báo gì và lúc nào nền tảng biết điều đó. Mô hình hình sao cần cung cấp fact và dimension dễ dùng cho phân tích, đồng thời phản ánh đúng quy tắc hiệu lực. Hai mục tiêu có liên quan nhưng không đồng nhất.

Bài học sử dụng tình huống **`sua-hoi-to-du-lieu` — Sửa hồi tố địa chỉ khách hàng** để dựng hub, link, satellite theo cách tiếp cận Data Vault, rồi xây chiều khách hàng SCD loại 2 và fact đơn hàng. Đây là bài thực hành mô hình hóa trong Data Engineering: các bảng có thể được triển khai trong kho dữ liệu hoặc trên lakehouse, nạp theo lô hay qua luồng thay đổi. dbt, Spark, kiểm tra chất lượng, lineage và DataOps giúp thực thi và vận hành các hợp đồng đó.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Xác định trách nhiệm và grain của hub, link và satellite.
- Tách khóa nghiệp vụ, khóa kỹ thuật và khóa phiên bản.
- Lưu chỉnh sửa hồi tố mà không ghi đè bằng chứng đã biết trước đó.
- Dẫn xuất khoảng hiệu lực theo một mốc biết, rồi liên kết đơn với vùng đúng.
- Xây mô hình hình sao hiện tại và giữ khả năng giải thích báo cáo trước sửa.
- Kiểm chứng việc nạp lại không tạo thêm lịch sử hoặc nhân đôi fact.

## 2. Đề thực hành và quy ước bắt buộc

### 2.1. Dữ kiện tình huống

Khách **C7** ban đầu thuộc vùng **Bắc** từ **01/01/2026**. Ngày **20/01/2026**, nguồn báo khách đã chuyển sang vùng **Nam** từ **10/01/2026**. Ba đơn đều đã nạp trước khi nhận thông báo sửa:

```csv
order_id,customer,day,amount
O1,C7,2026-01-09,80
O2,C7,2026-01-10,20
O3,C7,2026-01-11,50
```

Yêu cầu đối chiếu:

- Theo thông tin đã biết ngày **19/01**, cả ba đơn thuộc Bắc, tổng **150**.
- Tính lại ngày **21/01** theo hiệu lực, Bắc còn **80**, Nam có **70**.
- O2 thuộc Nam ngay ngày đổi vùng 10/01.
- Giữ được bằng chứng báo cáo trước sửa.
- Nạp lại cùng thông báo không sinh thêm khoảng lịch sử hoặc làm nhân đôi đơn.

`amount` giữ đúng đơn vị của đề; đề không đặt tên đơn vị tiền nên bài không tự quy đổi hay gán VND. Số 80, 20, 50 là giá trị của ba đơn độc lập, được cộng thành 150 trong cùng phạm vi.

### 2.2. Phạm vi và thông tin chưa có ngày cụ thể

Đề không nêu ngày nạp ban đầu chính xác. Ký hiệu **L0** là mốc nạp của trạng thái Bắc ban đầu, đã có trước mốc biết 19/01. Metadata thực tế của từng hub, link và đơn phải giữ ngày nạp thật; không tự điền một ngày giả để làm bảng đẹp.

Đề cho kết quả theo hiểu biết ngày 19/01 nên phần giải dùng tập ba đơn đã có tại mốc đối chiếu đó. Các lần nạp đầu của chúng không nhất thiết cùng L0; khi trình bày ngắn, ký hiệu **L_order** nghĩa là ngày nạp thật của từng đơn, đã nằm trong phần dữ liệu được biết ngày 19/01 theo tình huống.

Tình huống chỉ có độ phân giải ngày. Bài dùng kiểu ngày và so sánh theo các ngày đã cho, không tự thêm giờ nhận trong ngày 20/01. Nếu sản phẩm cần biết trạng thái giữa các thời điểm trong cùng ngày, phải có timestamp, múi giờ và thứ tự thay đổi đủ rõ.

Mọi khoảng hiệu lực dùng quy tắc **gồm đầu, loại cuối**: `[from, to)`. Khoảng biết cũng áp dụng cùng quy ước trong phương án giữ hai trục thời gian.

### 2.3. Bài cần tự làm

Trước khi đọc phần lời giải, hãy chuẩn bị:

1. Sơ đồ khóa của hub khách, hub đơn, link đặt hàng và các satellite cần thiết.
2. Bảng lịch sử vùng với ngày hiệu lực và ngày nạp.
3. Phép dựng vùng tại mốc biết 19/01 và 21/01.
4. Chiều khách hàng SCD loại 2 và fact đơn hàng.
5. Phép nối đơn với vùng theo khoảng nửa mở.
6. Bảng đối chiếu kết quả và cách truy ngược thay đổi từ hai mô hình.
7. Cách ngăn cùng thông báo hoặc cùng đơn bị nạp hai lần.

Các phần tiếp theo là kiến thức và lời giải đối chiếu cho đúng tình huống này; không mở thêm một ca thực hành khác.

## 3. Hub, link và satellite có trách nhiệm gì?

| Thành phần | Trách nhiệm | Không nên suy diễn |
|---|---|---|
| Hub | Giữ định danh nghiệp vụ của một loại đối tượng cùng metadata nguồn/nạp | Có hub không có nghĩa đã đối sánh thực thể giữa mọi nguồn |
| Link | Biểu diễn quan hệ giữa các định danh | Một link không tự nói quan hệ có hiệu lực suốt mọi thời điểm |
| Satellite | Giữ mô tả, thay đổi và provenance của hub hoặc link theo grain đã chọn | Ngày nạp không tự là ngày hiệu lực nghiệp vụ |

Trong bài:

- Hub khách nhận diện C7.
- Hub đơn nhận diện O1, O2, O3.
- Link đặt hàng cho biết C7 đặt từng đơn.
- Satellite khách giữ các khẳng định về vùng và hiệu lực.
- Satellite đơn giữ ngày đơn và `amount`.

Hub không chứa thuộc tính vùng thay đổi. Nếu ghi vùng trực tiếp vào hub rồi ghi đè, mục tiêu giữ bằng chứng lịch sử sẽ bị mất ở lớp này.

Có thể tách satellite theo nhóm thuộc tính, nguồn hoặc nhịp thay đổi trong dự án lớn. Bài chỉ tạo những phần cần thiết cho dữ kiện đã có, không mở rộng mô hình khi chưa có nhu cầu.

## 4. Sơ đồ khóa cho tình huống C7

### 4.1. Các khóa minh họa

Dùng các nhãn kỹ thuật sau để đọc sơ đồ; chúng là ký hiệu, không phải kết quả của một thuật toán hash cụ thể:

| Đối tượng | Khóa nghiệp vụ | Khóa kỹ thuật minh họa |
|---|---|---|
| Khách C7 | C7 trong namespace tình huống | HC7 |
| Đơn O1 | O1 trong namespace tình huống | HO1 |
| Đơn O2 | O2 trong namespace tình huống | HO2 |
| Đơn O3 | O3 trong namespace tình huống | HO3 |
| Quan hệ C7–O1 | C7 đặt O1 | L1 |
| Quan hệ C7–O2 | C7 đặt O2 | L2 |
| Quan hệ C7–O3 | C7 đặt O3 | L3 |

Nếu nhiều nguồn có thể dùng cùng mã, khóa nghiệp vụ cần namespace đầy đủ như nguồn và tenant. Tình huống không nêu nhiều nguồn, nên không tự thêm một hệ thống thực tế hoặc cho rằng mã C7 là duy nhất toàn doanh nghiệp.

### 4.2. Sơ đồ quan hệ

```mermaid
erDiagram
    HUB_CUSTOMER ||--o{ LINK_CUSTOMER_ORDER : customer
    HUB_ORDER ||--o{ LINK_CUSTOMER_ORDER : order
    HUB_CUSTOMER ||--o{ SAT_CUSTOMER_REGION : region_assertions
    HUB_ORDER ||--o{ SAT_ORDER_DETAILS : order_details
```

Trong phạm vi này, mỗi đơn có đúng một khách và quan hệ đặt hàng không được sửa. Link có ba dòng. Nếu sau này nguồn sửa khách của một đơn, cần mô hình hiệu lực hoặc trạng thái quan hệ; không được áp giả định tĩnh của bài cho tình huống khác.

### 4.3. Grain và khóa từng bảng

| Bảng | Grain | Khóa hoặc điều kiện duy nhất chính |
|---|---|---|
| `hub_customer` | Một định danh khách nghiệp vụ trong namespace | Khóa hub; khóa nghiệp vụ namespace/C7 duy nhất |
| `hub_order` | Một định danh đơn nghiệp vụ trong namespace | Khóa hub; khóa nghiệp vụ namespace/đơn duy nhất |
| `link_customer_order` | Một quan hệ đặt hàng được nhận diện | Khóa link; cặp khóa hub khách/đơn duy nhất trong phạm vi bài |
| `sat_customer_region` | Một khẳng định nguồn về vùng của khách tại hiệu lực được chỉ định | Khóa khách và định danh khẳng định ổn định |
| `sat_order_details` | Một khẳng định về chi tiết đơn trong dữ kiện | Khóa đơn và định danh khẳng định ổn định |

Mỗi bảng cần metadata ngày nạp và nguồn bản ghi phù hợp. Có thể dùng nhãn provenance như `practice:sua-hoi-to-du-lieu` trong môi trường học tập; đây là nhãn kỹ thuật được chọn cho fixture, không phải tên một hệ thống nguồn được đề cung cấp.

## 5. Lịch sử hai mốc thời gian trong satellite

### 5.1. Satellite vùng giữ khẳng định, không ghi đè

| Khách | Mã khẳng định minh họa | Vùng | Hiệu lực từ | Nạp ngày | Nghĩa |
|---|---|---|---|---|---|
| HC7 | R0 | Bắc | 01/01/2026 | L0 | Thông tin ban đầu |
| HC7 | R1 | Nam | 10/01/2026 | 20/01/2026 | Thông báo nhận muộn với hiệu lực hồi tố |

R0 và R1 là nhãn minh họa cho hai khẳng định. Trong thực tế nên dùng định danh thông báo/phiên bản nguồn hoặc một khóa idempotency được xác định từ dữ kiện ổn định của thông báo theo hợp đồng.

Không sửa R0 thành Nam và không đổi ngày nạp R0 thành 20/01. Cũng không dùng 20/01 làm ngày hiệu lực Nam. Hai cách đó lần lượt làm mất bằng chứng hoặc làm sai các đơn từ 10/01 đến trước ngày nhận.

Satellite trong thiết kế bài lưu mốc hiệu lực bắt đầu của từng khẳng định. Mốc kết thúc được dẫn xuất theo tập khẳng định đã biết ở mỗi mốc đối chiếu. Cách này tránh sửa ngầm phạm vi mà hệ thống từng tin khi chưa nhận thông báo mới.

### 5.2. Chi tiết đơn và quan hệ

Satellite đơn có các giá trị nghiệp vụ:

| Khóa đơn | Ngày đơn | `amount` | Ngày nạp |
|---|---|---:|---|
| HO1 | 09/01/2026 | 80 | L_order của O1 |
| HO2 | 10/01/2026 | 20 | L_order của O2 |
| HO3 | 11/01/2026 | 50 | L_order của O3 |

Link:

| Khóa link | Khách | Đơn |
|---|---|---|
| L1 | HC7 | HO1 |
| L2 | HC7 | HO2 |
| L3 | HC7 | HO3 |

Thông báo R1 chỉ sửa vùng, không tạo khách mới, đơn mới hoặc link đặt hàng mới. Ba đơn vẫn có tổng giá trị 150 ở mọi lần đối chiếu; chỉ cách phân loại vùng thay đổi.

## 6. Dẫn xuất lịch sử hiệu lực theo mốc biết

### 6.1. Mốc biết 19/01

Chỉ có R0 thuộc phần thông tin đã được nạp. Lịch sử được hiểu lúc đó:

```text
C7 / Bắc: [01/01/2026, không có kết thúc đã biết)
```

Không được lấy R1 để đóng Bắc ở 10/01 khi tái hiện mốc biết 19/01, vì R1 chỉ được biết ngày 20/01. Nếu dùng mọi dữ liệu hiện tại rồi gắn nhãn “báo cáo 19/01”, đã đưa thông tin biết sau vào kết quả cũ.

### 6.2. Mốc biết 21/01

R0 và R1 đều đã được biết. Lịch sử hiệu lực sau sửa:

```text
C7 / Bắc: [01/01/2026, 10/01/2026)
C7 / Nam: [10/01/2026, không có kết thúc đã biết)
```

Mốc kết thúc Bắc bằng mốc bắt đầu Nam. O2 ngày 10/01 thuộc Nam, không đồng thời thuộc cả hai vùng.

### 6.3. Trình tự tính tổng quát trong phạm vi bài

```text
Chọn mốc biết K
→ chỉ lấy khẳng định đã nạp đến K
→ xử lý bản gửi lại và xung đột
→ với mỗi mốc hiệu lực, chọn khẳng định được chấp nhận tại K
→ sắp theo mốc hiệu lực
→ lấy mốc bắt đầu tiếp theo làm mốc kết thúc
→ nối đơn bằng ngày đơn nằm trong khoảng nửa mở
```

Nếu có hai khẳng định khác nhau cùng ngày nạp và cùng hiệu lực, dữ kiện ngày có thể chưa đủ để chọn. Cần thêm thứ tự nguồn hoặc quy trình xử lý xung đột; không chọn theo thứ tự chữ của vùng. Tình huống hiện tại không có xung đột đó.

## 7. Phép nối từ mô hình hub–link–satellite

Các câu SQL minh họa dùng PostgreSQL, với tên cột theo mô hình trên. Ngày nạp ban đầu phải là metadata thật đáp ứng điều kiện đã nêu; không cần đoán L0 để giải phép phân loại.

Giả sử satellite vùng có các cột `customer_hk`, `assertion_key`, `region_name`, `effective_from`, `loaded_on`. Mỗi thông báo đã được chống trùng. Trong dữ kiện chỉ có một khẳng định chi tiết cho mỗi đơn.

```sql
WITH params AS (
    SELECT DATE '2026-01-19' AS known_on
),
known_assertions AS (
    SELECT s.*
    FROM sat_customer_region AS s
    CROSS JOIN params AS p
    WHERE s.loaded_on <= p.known_on
),
ranked_assertions AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_hk, effective_from
            ORDER BY loaded_on DESC
        ) AS assertion_rank
    FROM known_assertions AS s
),
accepted AS (
    SELECT *
    FROM ranked_assertions
    WHERE assertion_rank = 1
),
region_intervals AS (
    SELECT
        customer_hk,
        region_name,
        effective_from,
        LEAD(effective_from) OVER (
            PARTITION BY customer_hk
            ORDER BY effective_from
        ) AS effective_to
    FROM accepted
),
known_orders AS (
    SELECT
        o.order_hk,
        l.customer_hk,
        d.order_day,
        d.amount
    FROM hub_order AS o
    JOIN link_customer_order AS l
        ON l.order_hk = o.order_hk
    JOIN sat_order_details AS d
        ON d.order_hk = o.order_hk
    CROSS JOIN params AS p
    WHERE o.first_loaded_on <= p.known_on
      AND l.first_loaded_on <= p.known_on
      AND d.loaded_on <= p.known_on
)
SELECT
    r.region_name,
    SUM(o.amount) AS total_amount
FROM known_orders AS o
JOIN region_intervals AS r
    ON r.customer_hk = o.customer_hk
   AND o.order_day >= r.effective_from
   AND (r.effective_to IS NULL OR o.order_day < r.effective_to)
GROUP BY r.region_name;
```

Với `known_on = 2026-01-19`, kết quả là Bắc 150. Đổi đúng tham số thành `2026-01-21`, kết quả Bắc 80 và Nam 70.

`loaded_on <= known_on` chọn dữ kiện đã biết trong ngày đối chiếu với độ phân giải ngày của đề. Nó không phải điều kiện hiệu lực của vùng. Khoảng hiệu lực vẫn dùng `>= effective_from` và `< effective_to`.

Trước tổng hợp, cần kiểm tra cả ba đơn đều khớp đúng một khoảng. Inner join trong truy vấn cuối không được dùng để âm thầm loại đơn không tìm được vùng. Trong triển khai có thể dùng left join để chẩn đoán chưa khớp, chặn công bố nếu vi phạm điều kiện hoặc áp chính sách được chấp nhận.

Truy vấn này dựa trên những giới hạn của fixture: link đặt hàng không đổi, chi tiết đơn không có nhiều phiên bản và không có khẳng định xung đột cùng thứ tự. Nếu nguồn mở rộng, các grain đó phải được xử lý trước khi giữ nguyên câu truy vấn.

## 8. Dẫn xuất chiều khách hàng SCD loại 2

### 8.1. Chiều hiện tại sau sửa

Nếu chỉ cần cách hiểu hiệu lực mới nhất ngày 21/01, chiều Type 2 có thể là:

| Khóa phiên bản | Khách | Vùng | `valid_from` | `valid_to` |
|---|---|---|---|---|
| D2 | C7 | Bắc | 01/01/2026 | 10/01/2026 |
| D3 | C7 | Nam | 10/01/2026 | NULL |

Các khóa D2/D3 là nhãn minh họa cho khóa phiên bản. Khóa thực tế được cấp theo cơ chế của nền tảng. Một mã khách C7 không đủ làm khóa duy nhất vì có hai phiên bản.

Chiều trên biểu diễn đúng lịch sử theo hiểu biết mới nhất. Tuy nhiên, nếu chỉ giữ hai dòng này, nó không tự tái hiện niềm tin ngày 19/01 rằng Bắc còn mở qua ngày 10 và 11.

### 8.2. Giữ cả bằng chứng trước và sau bằng hai trục thời gian

Một phương án đầy đủ hơn là giữ khoảng hiệu lực và khoảng biết cho các phiên bản dẫn xuất:

| Khóa phiên bản | Khách | Vùng | Hiệu lực từ | Hiệu lực đến | Biết từ | Biết đến |
|---|---|---|---|---|---|---|
| D1 | C7 | Bắc | 01/01/2026 | NULL | L0 | 20/01/2026 |
| D2 | C7 | Bắc | 01/01/2026 | 10/01/2026 | 20/01/2026 | NULL |
| D3 | C7 | Nam | 10/01/2026 | NULL | 20/01/2026 | NULL |

D1 giữ nguyên phạm vi hiệu lực mà nền tảng từng biết, nhưng kết thúc khoảng biết khi có thông tin sửa. Nó không bị sửa `valid_to` thành 10/01 trong chính phiên bản bằng chứng cũ.

Tại mốc biết 19/01 chỉ chọn D1. Tại mốc biết 21/01 chọn D2 và D3, rồi tiếp tục chọn theo ngày đơn. Hai dòng có khoảng hiệu lực chồng nhau có thể hợp lệ nếu chúng thuộc những khoảng biết không chồng nhau. Vì vậy kiểm tra phải xét đúng cả hai trục.

Đây là mở rộng hai trục thời gian của lớp chiều, không phải khả năng tự có của mọi bảng SCD Type 2. Phương án khác là giữ snapshot báo cáo hoặc snapshot chiều/fact kèm phiên bản và dùng Vault để truy vết. Dự án cần chọn và kiểm chứng một phương án đủ cho yêu cầu giữ bằng chứng.

### 8.3. Các bất biến của chiều hai trục

- Khóa phiên bản duy nhất.
- Mỗi khoảng có đầu nhỏ hơn cuối khi cuối không null.
- Với một mốc biết cố định, mỗi ngày đơn trong phạm vi được bảo đảm có đúng một vùng.
- Không có hai dòng cùng khách vừa chồng khoảng hiệu lực vừa chồng khoảng biết ngoài chính sách.
- Nạp lại cùng thông báo không tạo D2/D3 mới hoặc một mốc biết mới không có sự kiện thật.

Không đặt kiểm tra “mọi khoảng valid của C7 phải không chồng nhau” trên toàn bảng hai trục mà bỏ qua khoảng biết, vì sẽ báo sai đối với chính D1 và D2/D3.

## 9. Fact đơn hàng và mô hình hình sao

### 9.1. Grain fact

Fact có grain một dòng/mỗi đơn trong namespace tình huống. Các thuộc tính đo và ngày không đổi khi vùng được sửa:

| Đơn | Khách định danh | Ngày đơn | `amount` |
|---|---|---|---:|
| O1 | C7 | 09/01/2026 | 80 |
| O2 | C7 | 10/01/2026 | 20 |
| O3 | C7 | 11/01/2026 | 50 |

Một giao diện hình sao hiện tại sau sửa có thể lưu hoặc dẫn xuất khóa phiên bản:

| Đơn | Khóa chiều khách hiện tại theo hiệu lực | `amount` |
|---|---|---:|
| O1 | D2 | 80 |
| O2 | D3 | 20 |
| O3 | D3 | 50 |

Nếu ban đầu fact đã gán D1 cho cả ba đơn, cần điều chỉnh liên kết hiện tại hoặc xây phiên bản fact/view mới phù hợp. Không thêm ba fact mới vào cùng bảng hiện tại rồi cộng cả cũ lẫn mới.

### 9.2. Sơ đồ lớp phục vụ

```mermaid
erDiagram
    DIM_CUSTOMER_VERSION ||--o{ FACT_ORDER_CURRENT : customer_at_order_day
    DIM_DATE ||--o{ FACT_ORDER_CURRENT : order_day
```

Fact hiện tại có khóa phiên bản cụ thể giúp truy vấn đơn giản. Để tái hiện mốc biết cũ, có thể đọc bản công bố cũ hoặc một giao diện dựng lại fact từ định danh khách cùng chiều hai trục.

Giữ một khóa phiên bản hiện tại trên fact không tự đủ để tái hiện mọi lần gán khóa trước đó. Phải chọn cách lưu bằng chứng và mô tả giới hạn của từng giao diện.

### 9.3. Phép nối với chiều hai trục

Giả sử `fact_order_base` giữ một dòng/đơn, định danh khách ổn định `customer_hk`, ngày và amount; `dim_customer_bitemporal` có thêm định danh này cùng các cột ở phần 8.2. Giao diện theo mốc biết có thể dựng:

```sql
WITH params AS (
    SELECT DATE '2026-01-21' AS known_on
)
SELECT
    f.order_id,
    d.customer_version_key,
    d.region_name,
    f.amount
FROM fact_order_base AS f
CROSS JOIN params AS p
JOIN dim_customer_bitemporal AS d
    ON d.customer_hk = f.customer_hk
   AND f.order_day >= d.valid_from
   AND (d.valid_to IS NULL OR f.order_day < d.valid_to)
   AND p.known_on >= d.known_from
   AND (d.known_to IS NULL OR p.known_on < d.known_to)
WHERE f.first_loaded_on <= p.known_on;
```

Đổi mốc biết sang 19/01 để dựng lại liên kết D1 trong phạm vi fixture. Sau đó nhóm `region_name` để đối chiếu tổng.

Nếu chỉ dùng chiều Type 2 hiện tại mà không có `known_from/known_to`, cần đọc đúng snapshot cũ để trả lời câu hỏi 19/01. Không bỏ hai điều kiện khoảng biết rồi vẫn gọi kết quả là “theo hiểu biết cũ”.

## 10. Kết quả đối chiếu bắt buộc

### 10.1. Theo từng đơn

| Đơn | Ngày | Amount | Vùng theo biết 19/01 | Vùng theo biết 21/01 và hiệu lực |
|---|---|---:|---|---|
| O1 | 09/01/2026 | 80 | Bắc | Bắc |
| O2 | 10/01/2026 | 20 | Bắc | Nam |
| O3 | 11/01/2026 | 50 | Bắc | Nam |

O2 là trường hợp biên quan trọng: ngày đơn bằng `valid_from` Nam nên thuộc Nam. Bắc kết thúc loại cuối tại 10/01 nên không còn chứa O2.

### 10.2. Theo vùng

| Mốc biết | Bắc | Nam | Tổng |
|---|---:|---:|---:|
| 19/01/2026 | 150 | 0 | 150 |
| 21/01/2026 | 80 | 70 | 150 |
| Chênh lệch | -70 | +70 | 0 |

Số 0 ở Nam ngày 19/01 là kết quả của việc không có đơn nào được phân vào Nam trong báo cáo này, không phải giả định mọi dữ liệu nguồn đã đầy đủ trong mọi phạm vi khác.

Tổng amount không đổi; chỉ vùng phân loại của O2/O3 đổi. Nếu tổng sau sửa là 220 hoặc 300, cần kiểm tra nhân fact hoặc cộng cả bản trước/sau. Nếu O2 vẫn ở Bắc, cần kiểm tra ranh giới và việc dùng ngày nhận thay ngày hiệu lực.

## 11. Nạp lại cùng thông báo không tạo dữ liệu mới

### 11.1. Khóa idempotency cho sự kiện nghiệp vụ

Nếu nguồn có mã thông báo hoặc phiên bản ổn định, dùng nó cùng namespace phù hợp để nhận diện R1. Nếu đề thực hành không có mã, người triển khai cần định nghĩa một khóa dẫn xuất ổn định từ thông tin thông báo theo phạm vi bài, chẳng hạn khách, thuộc tính, hiệu lực, vùng và provenance/chính sách đã chọn.

Không lấy timestamp của lần chạy hiện tại làm định danh duy nhất của cùng thông báo. Nếu mỗi lần chạy tạo một khóa mới, R1 được nhận lại sẽ tạo nhiều dòng không mang thông tin mới.

Trong dữ liệu thực, hai thông báo khác nhau có payload giống nhau vẫn có thể cần dấu vết riêng. Khóa dẫn xuất của fixture chỉ đủ trong phạm vi đã công bố; không thay thế semantics nguồn khi có những tình huống đó.

### 11.2. Các điểm ghi cần kiểm soát

| Thành phần | Sau nạp lại cùng dữ kiện phải giữ điều gì? |
|---|---|
| Hub khách | Vẫn một định danh C7 trong namespace |
| Hub đơn | Vẫn ba định danh O1/O2/O3 |
| Link đặt hàng | Vẫn ba quan hệ tương ứng |
| Satellite vùng | Vẫn hai khẳng định nghiệp vụ R0/R1; log lần tiếp nhận có thể tăng riêng |
| Chiều dẫn xuất | Không thêm khoảng hoặc phiên bản không có thay đổi thực |
| Fact hiện tại | Vẫn ba đơn, tổng amount 150 |
| Báo cáo | Kết quả theo mỗi mốc biết không đổi |

Metadata của lần thử kỹ thuật có thể được lưu trong log vận hành riêng. Nó không cần tạo thêm một phiên bản nghiệp vụ của vùng.

### 11.3. Công bố nhất quán

Cần tránh trạng thái chiều đã sửa nhưng fact hoặc bảng tổng hợp vẫn dùng liên kết cũ ngoài chính sách. Có thể xây ứng viên, kiểm tra rồi chuyển phiên bản hoặc cập nhật theo giao dịch được nền tảng hỗ trợ.

Nếu cập nhật nhiều bảng, phải kiểm tra phạm vi giao dịch thực tế. Một commit bảng lakehouse không tự bảo đảm nhiều bảng chuyển đồng thời; một job Spark hoàn tất hoặc một mô hình dbt đạt không tự chứng minh toàn đường phục vụ nhất quán.

Khi lỗi sau ghi nhưng trước xác nhận tiến độ, thử lại phải giữ các bất biến trên. Đây là điều kiện cần kiểm chứng bằng dữ liệu, không chỉ trạng thái tiến trình.

## 12. So sánh khả năng truy ngược thay đổi

| Câu hỏi | Hub–link–satellite của bài | Mô hình hình sao chỉ giữ SCD2 hiện tại | Hình sao có lịch sử biết hoặc snapshot phù hợp |
|---|---|---|---|
| C7 là định danh nào, đặt những đơn nào? | Đi qua hub và link | Đi qua dimension/fact và khóa nguồn được giữ | Tương tự, cùng thông tin phiên bản |
| Nguồn đã báo thay đổi gì? | Satellite R1: Nam, hiệu lực 10/01, nạp 20/01 | Có thể thấy khoảng Nam từ 10/01 nhưng chưa đủ biết thông báo gốc | Có thể thấy phiên bản biết; vẫn cần provenance tới nguồn |
| Vì sao báo cáo 19/01 là Bắc 150? | Chọn khẳng định biết tới 19/01 rồi dựng khoảng | Không tự tái hiện nếu chỉ còn D2/D3 | Chọn D1 hoặc snapshot công bố cũ |
| Vì sao 21/01 thành Bắc 80/Nam 70? | Kết hợp R0/R1, nối theo ngày đơn | Truy vấn thuận tiện theo chiều hiện tại đúng hiệu lực | Tương tự, có thêm mốc biết rõ |
| Đơn nào đổi phân loại? | So ánh xạ theo hai mốc, truy về link/satellite | Cần khóa nguồn và lịch sử liên kết hoặc tính lại | So các phiên bản fact/view hoặc hai mốc biết |
| Dễ dùng cho BI? | Thường cần lớp dẫn xuất và nhiều join hơn | Thuận tiện với fact/dimension đã chuẩn bị | Thuận tiện qua giao diện đã chọn mốc, nhưng mô hình sâu hơn |
| Chống nạp trùng có tự có không? | Không; cần khóa và cơ chế ghi phù hợp | Không; cần grain và cơ chế ghi phù hợp | Không; còn cần quản lý phiên bản công bố |

Data Vault trong bài làm lớp tích hợp và bằng chứng thay đổi. Hình sao làm lớp phục vụ phân tích dễ dùng. Chúng có thể được dùng cùng nhau, không bắt buộc chọn một để loại bỏ mô hình còn lại.

Mức truy vết đến từ grain, metadata và chính sách được thực thi, không chỉ từ tên mô hình. Một satellite chỉ giữ ngày nạp mà không giữ hiệu lực không đáp ứng đầy đủ tình huống. Một chiều hai trục không có provenance cũng có thể khó tìm lại thông báo nguồn.

## 13. Kiểm tra và hồ sơ nộp bài

### 13.1. Kiểm tra kỹ thuật và ngữ nghĩa

- Hub khách và hub đơn duy nhất theo namespace/khóa nghiệp vụ.
- Link không tạo nhiều quan hệ trùng cho cùng cặp trong phạm vi tĩnh của bài.
- Hai khẳng định vùng giữ đúng hiệu lực 01/01 và 10/01, ngày nhận sửa là 20/01.
- Thông tin R1 không xuất hiện khi dựng mốc biết 19/01.
- Mỗi đơn khớp đúng một vùng ở từng mốc đối chiếu.
- O2 thuộc Nam sau sửa tại đúng ngày hiệu lực 10/01.
- Tổng amount ở cả hai mốc bằng 150; phân vùng đúng 150/0 và 80/70.
- Nạp lại không thay số định danh, quan hệ, khẳng định hoặc fact nghiệp vụ.
- Giữ được dấu vết phiên bản logic, đầu vào, mốc biết và lần công bố.

Các kiểm tra khoảng thời gian phải phù hợp một trục hay hai trục. Không kiểm tra một mô hình hai trục bằng bất biến dành cho chỉ một lịch sử hiện tại.

### 13.2. Nội dung nộp đủ để người khác tự kiểm chứng

1. Sơ đồ khóa và phát biểu grain của từng bảng.
2. Satellite vùng và metadata ngày nạp, có ký hiệu L0 hoặc giá trị thật nếu được cung cấp.
3. Lịch sử tại mốc biết 19/01 và 21/01.
4. Chiều SCD2, fact và cách giữ bằng chứng báo cáo cũ.
5. SQL hoặc thuật toán nối nửa mở, kèm điều kiện mốc biết.
6. Bảng đối chiếu từng đơn và tổng theo vùng.
7. Bảng so sánh truy ngược cùng cơ chế idempotency và bằng chứng thử lại.

Không tự điền ngày nạp ban đầu thiếu từ đề thành một sự kiện thật. Nếu cần chạy fixture, truyền mốc ban đầu như tham số thỏa điều kiện đã nêu và đánh dấu đó là giá trị mô phỏng của lần thử, không phải dữ kiện nguồn bổ sung.

## 14. Câu hỏi tự kiểm tra

- Vì sao thông báo nhận 20/01 phải có thể ảnh hưởng O2 ngày 10/01?
- Tại sao đóng Bắc ở 20/01 sẽ làm sai yêu cầu phân loại sau sửa?
- Một chiều Type 2 chỉ giữ lịch sử hiệu lực mới nhất có tự giải thích báo cáo trước sửa không?
- D1 có hiệu lực đến null trong bản biết cũ nhưng D2 kết thúc 10/01 có mâu thuẫn không khi xét cả hai trục?
- Khi nào một lần tiếp nhận kỹ thuật mới không được tạo một khẳng định nghiệp vụ mới?
- Cần giữ những liên kết nào để từ tổng Nam 70 truy về O2/O3 và thông báo R1?

Bài thực hành cho thấy định danh, quan hệ, mô tả và lịch sử cần được tách theo trách nhiệm. Hub–link–satellite giữ được điều nguồn báo và lúc được nạp; lớp SCD2 và fact diễn giải đúng hiệu lực cho phân tích. Khi thêm mốc biết hoặc snapshot phù hợp, nền tảng vừa tính lại đúng Bắc 80/Nam 70 vừa giải thích được vì sao báo cáo trước đó là Bắc 150.
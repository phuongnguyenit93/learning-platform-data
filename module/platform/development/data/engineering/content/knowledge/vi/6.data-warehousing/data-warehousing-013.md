# Tách thời điểm có hiệu lực và thời điểm nạp khi sửa hồi tố một thuộc tính SCD loại 2

Một thuộc tính có thể có hiệu lực từ quá khứ nhưng chỉ được nguồn báo sau đó. Nếu dùng ngày nạp làm ngày bắt đầu hiệu lực, phân loại các giao dịch cũ sẽ sai. Nếu chỉ sửa khoảng hiệu lực hiện tại, hệ thống có thể mất khả năng giải thích báo cáo đã được công bố trước khi nhận sửa đổi.

Bài học này dùng tình huống **`sua-hoi-to-du-lieu` — Sửa hồi tố địa chỉ khách hàng** để phân biệt hai mốc thời gian, tổ chức Hub-Link-Satellite, xây chiều khách hàng SCD loại 2 và nối với fact đơn hàng. Mục tiêu là tính đúng lịch sử đã điều chỉnh, giữ được bằng chứng lịch sử đã biết và không nhân dữ liệu khi nhận lại thông báo.

Sau bài học, bạn có thể:

- Phân biệt ngày thuộc tính có hiệu lực với ngày nền tảng nhận thông tin.
- Tạo lịch sử hiệu lực theo một mốc thông tin đã biết.
- Dựng chiều SCD loại 2 cùng lịch sử ghi nhận bổ sung khi cần.
- Xác định các fact và kết quả phải phân loại lại sau sửa hồi tố.
- Giữ bằng chứng báo cáo trước sửa và kiểm tra việc nạp lại.

## 1. Đề bài thực hành

Khách **C7** ban đầu thuộc vùng **Bắc** từ **01/01/2026**. Ngày **20/01/2026**, nguồn báo khách đã chuyển sang vùng **Nam** từ **10/01/2026**.

Ba đơn dưới đây đã được nạp trước khi nhận thông báo sửa:

```csv
order_id,customer,day,amount
O1,C7,2026-01-09,80
O2,C7,2026-01-10,20
O3,C7,2026-01-11,50
```

Yêu cầu:

1. Dựng Hub cho khách và đơn; Link biểu diễn quan hệ đặt hàng.
2. Dựng Satellite lưu lịch sử vùng với ngày có hiệu lực và ngày nạp.
3. Dựng chiều khách hàng SCD loại 2 và fact đơn hàng.
4. Dùng khoảng hiệu lực gồm đầu, loại cuối: `[bắt đầu, kết thúc)`.
5. Giữ được bằng chứng báo cáo trước khi sửa.
6. Nhận lại cùng thông báo không tạo thêm khoảng lịch sử hoặc nhân đôi đơn.
7. Nộp sơ đồ khóa, lịch sử hai mốc thời gian, phép nối và bảng so sánh truy ngược thay đổi từ hai mô hình.

Kết quả cần đối chiếu:

- Theo thông tin đã biết vào **19/01**, cả ba đơn thuộc Bắc, tổng **150**.
- Tính lại ngày **21/01** theo ngày có hiệu lực: Bắc **80**, Nam **70**.
- O2 thuộc Nam ngay tại ngày đổi vùng **10/01**.

Trước khi đọc lời giải, hãy tự vẽ các khoảng mà hệ thống biết ở 19/01 và ở 21/01. Sau đó xác định những phép nối nào cần thay đổi và bằng chứng nào phải được giữ.

## 2. Quy ước và những điều không được tự suy ra

Đề bài cho ngày, không cho thời điểm trong ngày. Các bảng và truy vấn minh họa vì vậy dùng kiểu `DATE`. Một sản phẩm thực tế dùng timestamp cần xác định múi giờ, độ chính xác và thứ tự trong ngày theo hợp đồng nguồn.

Giá trị `amount` được giữ nguyên đơn vị của đề. Đề không chỉ định tiền tệ, nên không đổi tên nó thành `amount_vnd` hoặc tự gắn một loại tiền.

Ngày nạp ban đầu của vùng Bắc không được ấn định. Ký hiệu **L0** biểu thị ngày nạp thực tế của thông tin ban đầu, đủ sớm để có trong góc nhìn 19/01. Không coi L0 là 01/01 chỉ vì 01/01 là ngày bắt đầu hiệu lực.

Ngày nạp thực tế của từng đơn cũng không được tự gán. Metadata triển khai phải ghi các giá trị thật. Phần đối chiếu 19/01 của ca thực hành đã cho phạm vi gồm đủ ba đơn; khi triển khai truy vấn lịch sử, cần lọc phạm vi đơn đã biết tương ứng.

Các khóa như HC7, HO1 hoặc 701 ở lời giải là định danh kỹ thuật minh họa. Chúng không bổ sung sự kiện nghiệp vụ hay thay đổi số liệu đầu vào.

## 3. Hai câu hỏi khác nhau về cùng một ngày

Cần tách:

- **Ngày hiệu lực:** thuộc tính vùng được xem là đúng từ ngày nào trong nghiệp vụ.
- **Ngày biết thông tin:** thông báo trở thành dữ kiện nền tảng đã nhận từ ngày nào.

Với thông báo sửa:

```text
effective_from_day = 2026-01-10
first_loaded_day  = 2026-01-20
```

Tại ngày 19/01, nền tảng chưa nhận thông báo ngày 20/01 nên vẫn phân loại ba đơn vào Bắc. Tại ngày 21/01, khi xét hiệu lực của thông tin đã nhận, đơn từ 10/01 thuộc Nam.

```mermaid
flowchart LR
    A[01/01: Bắc bắt đầu hiệu lực] --> B[09/01: O1, amount 80]
    B --> C[10/01: Nam bắt đầu hiệu lực theo thông báo đến sau; O2, amount 20]
    C --> D[11/01: O3, amount 50]
    D --> E[19/01: hệ thống chưa biết sửa, Bắc 150]
    E --> F[20/01: nhận thông báo sửa]
    F --> G[21/01: tính lại theo hiệu lực, Bắc 80 và Nam 70]
```

Sơ đồ diễn tả hai trục trên cùng dòng ngày để dễ theo dõi. Nó không nói hệ thống đã biết vùng Nam từ 10/01; chính thông tin này chỉ được nạp 20/01.

## 4. Sơ đồ khóa của lớp tích hợp

Một thiết kế khái niệm cho phạm vi ca thực hành:

| Cấu trúc | Grain | Khóa và dữ liệu chính |
| --- | --- | --- |
| `hub_customer` | Một định danh khách | `customer_hk` và business key `customer_id` |
| `hub_order` | Một định danh đơn | `order_hk` và business key `order_id` |
| `link_order_customer` | Một quan hệ đơn-khách được ghi nhận | `order_customer_lk`, `order_hk`, `customer_hk` |
| `sat_customer_region` | Một thông tin thay đổi vùng có định danh ổn định | `region_assertion_key`, `customer_hk`, vùng, ngày hiệu lực, ngày nạp đầu |
| `sat_order_details` | Chi tiết đơn theo phiên bản được hỗ trợ | `order_hk`, ngày đơn, amount, metadata nguồn cần thiết |

Trong tình huống, mỗi đơn chỉ liên quan C7 và quan hệ đặt hàng không bị sửa. Nếu bài toán có đổi khách của đơn, cần thêm lịch sử quan hệ thích hợp, không mặc định mọi Link đã có đều đang hiệu lực.

```mermaid
flowchart TB
    HC[Hub Customer: HC7 ↔ C7] --> S[Satellite Region: thông tin Bắc và Nam]
    HO[Hub Order: HO1 ↔ O1; HO2 ↔ O2; HO3 ↔ O3] --> L[Link Order-Customer: ba quan hệ]
    HC --> L
    HO --> O[Satellite Order: ngày và amount]
    S --> D[Chiều vùng khách theo hiệu lực và mốc đã biết]
    O --> F[Fact đơn: một dòng mỗi đơn]
    L --> F
    D --> J[Phân loại fact theo ngày đơn và mốc đã biết]
    F --> J
```

`customer_hk` là khóa kỹ thuật trong ví dụ; hậu tố không quy định phải dùng một thuật toán băm cụ thể. Nếu dùng hash key, cần quy tắc định danh, biểu diễn chuẩn và kiểm tra nhất quán. Trong dữ liệu nhiều nguồn, phải xác minh C7 có cùng nghĩa và phạm vi trước khi tích hợp.

### 4.1. Các định danh đã biết

| Hub khách | Business key |
| --- | --- |
| HC7 | C7 |

| Hub đơn | Business key |
| --- | --- |
| HO1 | O1 |
| HO2 | O2 |
| HO3 | O3 |

| Link | Đơn | Khách |
| --- | --- | --- |
| L1 | HO1 | HC7 |
| L2 | HO2 | HC7 |
| L3 | HO3 | HC7 |

Sau khi sửa vùng vẫn có một Hub khách, ba Hub đơn và ba Link đặt hàng. Đổi vùng không tạo một khách C7 mới và không tạo lại ba đơn.

## 5. Satellite giữ bằng chứng thông tin nguồn

Trong mô hình minh họa, Satellite tiếp nhận hai thông tin:

| region_assertion_key | customer_hk | region | effective_from_day | first_loaded_day |
| --- | --- | --- | --- | --- |
| A_BAC_INITIAL | HC7 | Bắc | 2026-01-01 | L0 |
| A_NAM_20260110 | HC7 | Nam | 2026-01-10 | 2026-01-20 |

`first_loaded_day` là ngày thông tin được nạp lần đầu theo định danh ổn định, không phải ngày mỗi lần retry diễn ra. Có thể lưu nguồn bản ghi, mã lần nạp và metadata truy vết cần thiết theo thiết kế.

Không sửa dòng Bắc ban đầu thành “đã biết kết thúc từ 10/01 ngay lúc L0”. Làm vậy sẽ viết lại điều nền tảng từng biết. Điểm kết thúc vùng Bắc được suy ra khi đã có thông báo Nam phù hợp mốc kiến thức đang xét.

### 5.1. Định danh thông báo cho việc nạp lại

Đề không cung cấp mã thay đổi nguồn. Hai tên `region_assertion_key` ở bảng là định danh kỹ thuật minh họa, không phải mã do đề khẳng định nguồn có.

Ở hệ thống thực tế, ưu tiên một định danh thay đổi hoặc phiên bản nguồn đáng tin cậy nếu có. Trong phạm vi ca chỉ có một thông báo sửa này, có thể nhận diện ổn định cùng nội dung bằng các thành phần định danh khách, thuộc tính vùng, ngày hiệu lực và giá trị theo quy tắc đã chấp nhận.

Không đưa thời điểm retry mới vào khóa nhận diện cùng thông báo. Nếu cùng thông báo được nhận lại ngày 21/01, nó vẫn tham chiếu A_NAM_20260110 và ngày nạp đầu vẫn là 20/01.

Cách nhận diện theo nội dung của ca không phải quy tắc đầy đủ cho mọi nguồn. Nếu nguồn có nhiều lần sửa khác nhau cùng ngày hiệu lực hoặc thay đổi rồi quay về cùng giá trị, cần phiên bản, định danh và chính sách mâu thuẫn tương ứng.

## 6. Dựng khoảng hiệu lực theo mốc đã biết

Muốn tạo lịch sử tại một ngày kiến thức, phải lọc những thông tin đã được nạp đến ngày đó **trước khi** suy ra khoảng hiệu lực.

Với phạm vi đơn giản của ca, sau lọc chỉ có tối đa một thông tin được chấp nhận cho mỗi khách-ngày bắt đầu hiệu lực:

```sql
WITH visible_assertions AS (
    SELECT
        customer_hk,
        region,
        effective_from_day
    FROM sat_customer_region
    WHERE first_loaded_day <= :known_day
),
region_intervals AS (
    SELECT
        customer_hk,
        region,
        effective_from_day AS valid_from_day,
        LEAD(effective_from_day) OVER (
            PARTITION BY customer_hk
            ORDER BY effective_from_day
        ) AS valid_to_day
    FROM visible_assertions
)
SELECT
    customer_hk,
    region,
    valid_from_day,
    valid_to_day
FROM region_intervals;
```

`:known_day` là tham số minh họa; cú pháp truyền tham số phải theo bộ máy hoặc driver. L0 trong metadata là một ngày thật đã được lưu, không phải chuỗi ký tự để so sánh với ngày.

Nếu có nhiều phiên bản sửa cùng mốc hiệu lực, phải chọn thông tin được chấp nhận tại `known_day` trước bước `LEAD`; câu SQL này không tự giải quyết những mâu thuẫn ngoài ca.

### 6.1. Lịch sử theo thông tin đã biết 19/01

Chỉ dòng Bắc hiện diện:

| Khách | Vùng | valid_from_day | valid_to_day |
| --- | --- | --- | --- |
| C7 | Bắc | 2026-01-01 | NULL |

### 6.2. Lịch sử theo thông tin đã biết 21/01

Cả hai thông tin hiện diện:

| Khách | Vùng | valid_from_day | valid_to_day |
| --- | --- | --- | --- |
| C7 | Bắc | 2026-01-01 | 2026-01-10 |
| C7 | Nam | 2026-01-10 | NULL |

Nếu tính `LEAD` trên toàn bộ thông tin rồi mới lọc ngày nạp, dòng Bắc có thể bị đóng ở 10/01 ngay trong góc nhìn 19/01. Như vậy thông tin đến ngày 20/01 đã lọt vào quá khứ trước khi hệ thống biết nó.

## 7. Xây chiều SCD loại 2 và bổ sung trục ghi nhận

Chiều SCD loại 2 phục vụ cách nhìn hiệu lực hiện đã được điều chỉnh cần hai khoảng:

```text
Bắc: [01/01/2026, 10/01/2026)
Nam: [10/01/2026, vô hạn)
```

Nhưng chỉ hai dòng này không giữ toàn bộ hình dạng lịch sử mà báo cáo 19/01 đã dùng. Muốn giải thích cả hai góc nhìn, có thể giữ phiên bản lịch sử chiều theo mốc kiến thức hoặc lưu bản công bố cùng bằng chứng phù hợp.

Một cách biểu diễn hai trục:

| customer_version_key | customer_hk | region | valid_from_day | valid_to_day | known_from_day | known_to_day |
| --- | --- | --- | --- | --- | --- | --- |
| 701 | HC7 | Bắc | 2026-01-01 | NULL | L0 | 2026-01-20 |
| 702 | HC7 | Bắc | 2026-01-01 | 2026-01-10 | 2026-01-20 | NULL |
| 703 | HC7 | Nam | 2026-01-10 | NULL | 2026-01-20 | NULL |

Ý nghĩa:

- 701 giữ cách hiểu cũ: Bắc chưa có kết thúc đã biết.
- 702 và 703 giữ cách hiểu sau khi nhận thông báo ngày 20/01.
- `valid_*` trả lời thuộc tính đúng cho ngày nghiệp vụ nào.
- `known_*` trả lời cách hiểu đó dựa trên thông tin đã biết trong khoảng nào.
- Cả hai trục dùng khoảng gồm đầu, loại cuối.

`known_from_day` trong mô hình này là mốc tri thức dựa trên thông tin được nền tảng nhận, không nhất thiết là thời điểm một tác vụ dựng chiều thực sự chạy. Nếu chiều được vật chất hóa ngày 21/01 từ bằng chứng nhận ngày 20/01, cần giữ riêng metadata thực thi hoặc công bố; không tuyên bố chiều đã phục vụ người dùng từ 20/01 nếu điều đó chưa xảy ra.

### 7.1. Không kiểm tra chồng lấn sai trục

Dòng 701 và 703 có khoảng hiệu lực giao nhau, nhưng khoảng kiến thức không giao nhau. Điều đó hợp lệ trong biểu diễn hai chiều.

Cần kiểm tra rằng tại cùng mốc kiến thức, một ngày nghiệp vụ không khớp hai vùng trái với hợp đồng. Không áp dụng quy tắc “mọi khoảng hiệu lực trong toàn bảng đều không chồng” mà bỏ qua trục kiến thức.

### 7.2. Chiều hiệu lực tại mốc kiến thức

Có thể cung cấp một view logic bằng cách chọn:

```sql
SELECT
    customer_version_key,
    customer_hk,
    region,
    valid_from_day,
    valid_to_day
FROM dim_customer_region_history
WHERE known_from_day <= :known_day
  AND (:known_day < known_to_day OR known_to_day IS NULL);
```

Tại 19/01, view có dòng 701. Tại 21/01, view có 702 và 703. Người dùng không cần tự quyết cách xử lý ba dòng lịch sử trong mọi báo cáo.

## 8. Fact đơn hàng và khóa phiên bản chiều

Fact giao dịch có grain một dòng mỗi đơn:

| order_key | order_id | customer_hk | order_day | amount |
| --- | --- | --- | --- | ---: |
| HO1 | O1 | HC7 | 2026-01-09 | 80 |
| HO2 | O2 | HC7 | 2026-01-10 | 20 |
| HO3 | O3 | HC7 | 2026-01-11 | 50 |

Giữ `customer_hk` cùng ngày đơn cho phép xác định phiên bản chiều theo cách nhìn cần phục vụ. Trong ví dụ, giá trị và định danh của đơn không bị sửa; chỉ cách phân loại vùng thay đổi.

Một bảng phục vụ có thể lưu thêm `customer_version_key` đã được giải quyết tại mốc kiến thức. Khi đó cần ghi rõ mốc hoặc phiên bản công bố, vì khóa này không tự đúng cho mọi góc nhìn quá khứ.

| Đơn | Theo mốc 19/01 | Theo mốc 21/01 | Vùng có đổi không? |
| --- | --- | --- | --- |
| O1 | 701 — Bắc | 702 — Bắc | Không |
| O2 | 701 — Bắc | 703 — Nam | Có |
| O3 | 701 — Bắc | 703 — Nam | Có |

Trong cách đánh khóa minh họa này, O1 đổi khóa phiên bản từ 701 sang 702 vì khoảng được biểu diễn bằng một phiên bản tri thức mới, nhưng vùng vẫn Bắc. Thay đổi kỹ thuật này khác với tập giao dịch đổi ý nghĩa phân loại là O2 và O3.

Nếu chỉ giữ bảng fact hiện tại đã ghi đè các khóa phiên bản, không được dùng nó để suy ra báo cáo 19/01 mà không có lịch sử gán hoặc khả năng giải quyết lại theo mốc cũ. Lưu bản công bố hoặc giải quyết từ fact nền cùng chiều hai trục là những phương án có thể đáp ứng.

## 9. Phép nối theo ngày đơn và mốc thông tin

Với fact nền ở trên và chiều hai trục, truy vấn minh họa:

```sql
SELECT
    f.order_id,
    f.order_day,
    f.amount,
    d.customer_version_key,
    d.region
FROM fact_orders AS f
LEFT JOIN dim_customer_region_history AS d
    ON f.customer_hk = d.customer_hk
   AND f.order_day >= d.valid_from_day
   AND (f.order_day < d.valid_to_day OR d.valid_to_day IS NULL)
   AND d.known_from_day <= :known_day
   AND (:known_day < d.known_to_day OR d.known_to_day IS NULL);
```

Đối với một hệ thống có fact đến sau hoặc fact được sửa, còn phải giới hạn tập fact theo mốc kiến thức và phiên bản tương ứng. Trong ca này, đối chiếu 19/01 đã xác định đủ ba đơn trong phạm vi và không có sửa giá trị đơn.

### 9.1. Vì sao O2 thuộc Nam?

Tại mốc kiến thức 21/01:

```text
Ngày O2 = 10/01
Khoảng Bắc = [01/01, 10/01) -> không chứa O2
Khoảng Nam = [10/01, vô hạn) -> chứa O2
```

Điều kiện đúng là `order_day < valid_to_day`, không phải `<=`. Dùng hai đầu cùng bao gồm có thể khiến O2 khớp cả Bắc lẫn Nam và nhân amount.

### 9.2. Tổng hợp sau khi kiểm tra mức khớp

Sau khi xác nhận mỗi đơn khớp đúng một dòng chiều:

```sql
WITH classified_orders AS (
    SELECT
        f.order_id,
        f.amount,
        d.region
    FROM fact_orders AS f
    JOIN dim_customer_region_history AS d
        ON f.customer_hk = d.customer_hk
       AND f.order_day >= d.valid_from_day
       AND (f.order_day < d.valid_to_day OR d.valid_to_day IS NULL)
       AND d.known_from_day <= :known_day
       AND (:known_day < d.known_to_day OR d.known_to_day IS NULL)
)
SELECT region, SUM(amount) AS total_amount
FROM classified_orders
GROUP BY region;
```

Không dùng `INNER JOIN` làm cách che những đơn chưa khớp. Nhánh kiểm tra phải phát hiện đơn không có hoặc có nhiều phiên bản; chỉ công bố kết quả đầy đủ khi đáp ứng hợp đồng.

## 10. Tự đối chiếu kết quả

### 10.1. Theo thông tin đã biết 19/01

| Đơn | Ngày | Vùng | amount |
| --- | --- | --- | ---: |
| O1 | 09/01 | Bắc | 80 |
| O2 | 10/01 | Bắc | 20 |
| O3 | 11/01 | Bắc | 50 |

```text
Bắc = 80 + 20 + 50 = 150
```

### 10.2. Tính lại ngày 21/01 theo hiệu lực

| Đơn | Ngày | Vùng | amount |
| --- | --- | --- | ---: |
| O1 | 09/01 | Bắc | 80 |
| O2 | 10/01 | Nam | 20 |
| O3 | 11/01 | Nam | 50 |

```text
Bắc = 80
Nam = 20 + 50 = 70
Tổng chung = 80 + 70 = 150
```

Tổng chung không đổi vì không có thêm, mất hoặc sửa amount của đơn. Chỉ sự phân bổ theo vùng thay đổi. Giữ tổng chung bằng 150 là điều cần nhưng chưa đủ: một phép nối vẫn có thể phân loại sai vùng mà tổng không đổi.

## 11. Giữ bằng chứng báo cáo trước sửa

Muốn giải thích số Bắc 150 trước sửa, cần đi từ kết quả đã công bố về dữ liệu và quy tắc đã tạo nó. Trong phạm vi ca, có thể lưu:

- Mã bản công bố và mốc thông tin 19/01.
- Phạm vi gồm O1, O2 và O3 cùng amount đã dùng.
- Gán vùng hoặc khóa phiên bản tại lần công bố.
- Phiên bản quy tắc và quy ước khoảng.
- Metadata đầu vào, nguồn và lần thực hiện cần thiết.
- Kết quả tổng hợp đã công bố.

Ví dụ bằng chứng chi tiết:

| Bản công bố | Mốc kiến thức | Đơn | Khóa phiên bản | Vùng công bố | amount |
| --- | --- | --- | --- | --- | ---: |
| R19 | 2026-01-19 | O1 | 701 | Bắc | 80 |
| R19 | 2026-01-19 | O2 | 701 | Bắc | 20 |
| R19 | 2026-01-19 | O3 | 701 | Bắc | 50 |
| R21 | 2026-01-21 | O1 | 702 | Bắc | 80 |
| R21 | 2026-01-21 | O2 | 703 | Nam | 20 |
| R21 | 2026-01-21 | O3 | 703 | Nam | 50 |

Không ghi đè R19 bằng các gán mới của R21. R21 là kết quả đã điều chỉnh, không chứng minh R19 từng được tạo theo thông tin ngày 20/01.

Nếu không lưu chi tiết công bố, cần một cơ chế tái hiện tương đương đã được kiểm chứng. Khi fact hoặc logic có thể đổi, chỉ giữ chiều hai trục chưa chắc đủ. Một tính năng phiên bản bảng cũng chỉ hỗ trợ trong phạm vi dữ liệu và thời hạn mà nền tảng còn giữ, không thay thế cam kết bằng chứng dài hạn.

## 12. Nạp lại cùng thông báo phải là thao tác idempotent

Trong ca này, nạp lại thông báo Nam không phải một sự thay đổi vùng mới. Quy trình cần:

1. Nhận diện thông báo bằng định danh ổn định.
2. Nếu đã tiếp nhận cùng nội dung, không tạo thêm một assertion nghiệp vụ.
3. Giữ ngày nạp đầu 20/01; ghi lần thử lại ở metadata vận hành nếu cần.
4. Chỉ tạo phiên bản lịch sử chiều khi tập thông tin được chấp nhận thực sự thay đổi.
5. Ghi fact theo khóa đơn ổn định, không append lại O1–O3.
6. Kiểm tra lại các khoảng và kết quả trước công bố.

Nếu chỉ vì chạy lại ngày 21/01 mà tạo thêm một khoảng tri thức mới giống hệt, hệ thống đang mô hình hóa lần chạy thành thay đổi thuộc tính. Điều đó không đáp ứng yêu cầu “không sinh thêm khoảng lịch sử” của ca.

### 12.1. Số lượng cần giữ ổn định

Với thiết kế minh họa, sau nhận sửa và sau retry giống nhau:

| Đối tượng | Số dòng hoặc giá trị mong đợi |
| --- | ---: |
| Hub khách | 1 |
| Hub đơn | 3 |
| Link đơn-khách | 3 |
| Satellite thông tin vùng | 2 |
| Chiều lịch sử hai trục | 3 |
| Chiều hiệu lực tại mốc 21/01 | 2 |
| Fact đơn nền | 3 |
| Tổng amount | 150 |

Đây là số lượng của cấu trúc lời giải, không phải yêu cầu số dòng vật lý cho mọi cách triển khai Data Vault. Một thiết kế khác có thể có metadata hoặc cấu trúc phụ trợ khác, nhưng không được thêm thay đổi nghiệp vụ hoặc đơn trùng do retry.

### 12.2. Ghi và tiến độ cần được phối hợp

Nếu ghi Satellite thành công nhưng lần nạp bị lỗi trước khi cập nhật tiến độ, đọc lại phải nhận biết thông báo đã có. Nếu cập nhật tiến độ trước khi thông báo được lưu theo thiết kế khôi phục, có thể mất thay đổi.

Một quy trình gọi ghi rồi lưu checkpoint không tự tạo giao dịch giữa các hệ thống độc lập. Cơ chế thực tế cần xử lý khoảng lỗi này bằng khả năng ghi, khóa và phục hồi phù hợp nền tảng.

## 13. Kiểm tra trọng tâm của ca

| Kiểm tra | Kết quả cần chứng minh |
| --- | --- |
| Đúng định danh | C7 không bị tách thành khách mới khi đổi vùng; mỗi đơn có một khóa ổn định |
| Đúng ngày nạp | Thông báo Nam không xuất hiện trong góc nhìn 19/01 |
| Đúng hiệu lực | Ngày 10/01 thuộc Nam khi dùng thông tin đã nhận ngày 20/01 |
| Không chồng lấn tại cùng mốc kiến thức | Mỗi đơn chỉ khớp một vùng |
| Đủ bao phủ | Cả ba đơn đều có vùng trong hai góc nhìn cần hỗ trợ |
| Đối soát chi tiết | Chỉ O2 và O3 đổi vùng; O1 vẫn Bắc |
| Đối soát tổng | Trước sửa Bắc 150; sau sửa Bắc 80, Nam 70; tổng chung 150 |
| Bằng chứng công bố | R19 vẫn truy ra ba gán Bắc cùng dữ liệu và quy tắc đã dùng |
| Retry | Không thêm assertion, khoảng nghiệp vụ hoặc fact đơn |

Một kiểm tra số khớp có thể tổ chức theo đơn:

```sql
SELECT
    f.order_id,
    COUNT(d.customer_version_key) AS matched_versions
FROM fact_orders AS f
LEFT JOIN dim_customer_region_history AS d
    ON f.customer_hk = d.customer_hk
   AND f.order_day >= d.valid_from_day
   AND (f.order_day < d.valid_to_day OR d.valid_to_day IS NULL)
   AND d.known_from_day <= :known_day
   AND (:known_day < d.known_to_day OR d.known_to_day IS NULL)
GROUP BY f.order_id
HAVING COUNT(d.customer_version_key) <> 1;
```

Với phạm vi và dữ liệu ca, truy vấn kiểm tra không được trả dòng ở cả hai mốc 19/01 và 21/01. Cần kiểm tra riêng grain fact để một đơn bị lặp không làm sai cách diễn giải số khớp.

## 14. So sánh truy ngược thay đổi từ hai mô hình

Hai hướng dưới đây không có cùng mức bằng chứng nếu chỉ triển khai các bảng tối thiểu. Cần nêu rõ những cấu trúc bổ sung đang có.

| Câu hỏi truy ngược | Hub-Link-Satellite có metadata theo thiết kế | Chiều SCD loại 2 và fact |
| --- | --- | --- |
| C7 là định danh nào? | Từ Hub khách tới business key và nguồn liên quan | Từ chiều hoặc khóa thực thể giữ trên fact |
| Những đơn nào gắn C7? | Theo Link tới Hub đơn và chi tiết | Từ fact theo khóa khách hoặc phiên bản chiều |
| Vì sao vùng đổi? | Từ hai thông tin Satellite: Bắc ban đầu, Nam hiệu lực 10/01 nạp 20/01 | Từ khoảng hiệu lực mới; cần lineage hoặc lịch sử nạp để thấy thông báo nguồn |
| Hệ thống biết sửa khi nào? | Metadata ngày nạp đầu cùng định danh thông báo | Cần trục ghi nhận, nhật ký có đủ dữ kiện hoặc liên kết tới lớp tích hợp |
| Vì sao báo cáo 19/01 là Bắc 150? | Chọn thông tin đã nạp đến 19/01 và tái dựng theo quy tắc đúng | SCD hiện đã sửa một mình chưa đủ; dùng chiều hai trục hoặc bằng chứng R19 |
| Vì sao O2 thuộc Nam sau sửa? | Dựng khoảng hiệu lực từ thông tin đã biết rồi nối ngày đơn | Dùng khoảng [10/01, vô hạn) tại mốc kiến thức tương ứng |
| Retry có làm nhân bản không? | Phụ thuộc khóa, quy tắc nạp và ghi idempotent | Phụ thuộc khóa fact, phát hiện thay đổi và cách cập nhật khoảng |
| Người dùng báo cáo cần biết gì? | Thường cần mô hình diễn giải hoặc phục vụ phía sau | Fact-dimension có giao diện phân tích thuận tiện hơn khi hợp đồng rõ |

Data Vault không tự giữ một báo cáo đã công bố nếu không có dữ liệu, logic và metadata cần thiết. Một mô hình chiều được bổ sung lịch sử ghi nhận và bằng chứng công bố cũng có thể đáp ứng yêu cầu truy ngược. Khác biệt cần đánh giá nằm ở nơi lưu bằng chứng, mức độ dùng lại và công việc vận hành.

## 15. Tổ chức pipeline và công bố điều chỉnh

Một trình tự triển khai tham khảo:

```text
Tiếp nhận thông báo ngày 20/01
    -> Kiểm tra khóa, hiệu lực và nhận lại
    -> Ghi bằng chứng Satellite một lần theo hợp đồng
    -> Xác định C7 và đoạn lịch sử bị ảnh hưởng
    -> Dựng lịch sử hiệu lực theo mốc thông tin
    -> Cập nhật chiều và giao diện phục vụ phù hợp
    -> Giải quyết lại khóa phiên bản hoặc gán vùng của fact
    -> Kiểm tra O1/O2/O3 và các tổng
    -> Công bố R21, giữ R19
```

Trong dbt, có thể tổ chức các mô hình nhận dữ kiện, tạo khoảng, chiều và sản phẩm tổng hợp cùng kiểm tra theo khả năng môi trường. Với Spark, có thể tái tính những khách hoặc phân vùng bị ảnh hưởng khi khối lượng lớn. Phép biến đổi cửa sổ vẫn cần đúng thứ tự lọc mốc kiến thức và xử lý phiên bản.

DataOps cần nối phiên bản quy tắc, metadata lần chạy, lineage, kiểm tra và bản công bố. Nếu chỉ sửa chiều mà không cập nhật bảng tổng hợp đã vật chất hóa, báo cáo có thể tiếp tục giữ Bắc 150 trong khi truy vấn chi tiết mới đã là Bắc 80, Nam 70.

Không nên tái tính mọi lịch sử không cần thiết chỉ vì có sửa một khách. Nhưng phạm vi tối ưu phải bao phủ đủ đoạn cùng sản phẩm bị ảnh hưởng, và còn giữ dữ liệu cần cho việc giải quyết lại.

## 16. Những sai lầm cần tránh

| Sai lầm | Hệ quả trong ca |
| --- | --- |
| Dùng 20/01 làm ngày bắt đầu Nam | O2 và O3 tiếp tục bị phân loại Bắc khi tính lại theo hiệu lực |
| Ghi đè Bắc thành Nam cho toàn bộ quá khứ | O1 bị chuyển sai sang Nam |
| Sửa khoảng Bắc ban đầu mà không giữ lịch sử ghi nhận hoặc bản công bố | Không giải thích được góc nhìn Bắc 150 của 19/01 |
| Dùng hai đầu khoảng đều bao gồm | O2 có thể khớp hai vùng ở 10/01 |
| Tạo khoảng trên mọi dữ liệu rồi mới lọc ngày nạp | Thông báo 20/01 có thể ảnh hưởng sai góc nhìn 19/01 |
| Chỉ nối với dòng vùng mới nhất | Cả ba đơn có thể bị đưa vào Nam, sai O1 |
| Chỉ sửa dimension, không sửa fact gán sẵn hoặc tổng hợp | Các sản phẩm cùng hệ thống có kết quả mâu thuẫn |
| Dùng thời điểm retry làm định danh thay đổi | Nhận lại có thể tạo thêm khoảng giống nhau |
| Chỉ kiểm tra tổng chung bằng 150 | Có thể không phát hiện phân loại vùng sai |
| Chỉ có tên Hub/Satellite là đủ truy vết | Vẫn cần khóa, nguồn, thời gian, phiên bản logic và cách giữ bằng chứng |

## 17. Danh sách sản phẩm cần nộp cho bài thực hành

Khi hoàn thành, người học cần có:

1. Sơ đồ Hub khách, Hub đơn, Link và các Satellite với grain cùng khóa.
2. Hai thông tin vùng, giữ tách ngày hiệu lực và ngày nạp đầu.
3. Lịch sử hiệu lực theo mốc 19/01 và theo mốc 21/01.
4. Chiều SCD loại 2 cùng cách giữ lịch sử ghi nhận hoặc bằng chứng tương đương.
5. Fact ba đơn không bị nhân bản, với quy tắc giải quyết khóa phiên bản.
6. Phép nối gồm đầu, loại cuối và điều kiện mốc thông tin phù hợp.
7. Kết quả chi tiết cùng tổng Bắc 150 trước sửa; Bắc 80, Nam 70 sau sửa.
8. Bằng chứng R19 vẫn truy được sau khi R21 được công bố.
9. Kết quả kiểm tra retry không tạo thêm khoảng hoặc đơn.
10. Bảng so sánh truy ngược từ lớp tích hợp và từ mô hình chiều-fact.

Các con số cần được đối chiếu ở mức từng đơn trước khi so tổng. Với ca này, điểm quyết định là O1 giữ Bắc, O2 và O3 chuyển Nam theo hiệu lực, còn điều hệ thống đã biết trước 20/01 vẫn có thể được giải thích độc lập với kết quả đã điều chỉnh.

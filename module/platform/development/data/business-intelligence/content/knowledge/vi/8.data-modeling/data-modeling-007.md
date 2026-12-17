# Thiết kế quan hệ một nhiều, nhiều nhiều và bảng cầu nối

> **Chương:** Mô hình dữ liệu  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, đối soát số liệu và tổ chức cập nhật báo cáo trong Excel, Power BI, Tableau hoặc Looker.

Một dashboard có thể cho thấy doanh thu theo cửa hàng hoàn toàn chính xác, nhưng khi bổ sung bộ lọc chiến dịch tiếp thị thì tổng doanh thu đột nhiên tăng gấp đôi. Vấn đề không nhất thiết nằm ở hàm `SUM`: bảng đơn hàng và chiến dịch có thể đang được nối theo **quan hệ nhiều–nhiều**, làm một đơn xuất hiện ở nhiều dòng kết quả. Để thiết kế BI đáng tin cậy, cần xác định mức hạt, khóa, lực lượng quan hệ (*cardinality*) và cách phép lọc lan truyền trước khi xây chỉ số.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả đúng **mức hạt dữ liệu**, khóa chính, khóa ngoại, tính duy nhất và tính tùy chọn của quan hệ.
2. Thiết kế và kiểm tra quan hệ **một–nhiều (1:N)** giữa bảng chiều (*dimension*) và bảng sự kiện (*fact*).
3. Nhận diện quan hệ **nhiều–nhiều (M:N)** về nghiệp vụ, phân biệt nó với hiện tượng nhân bản dòng sau khi nối bảng.
4. Chuyển M:N thành hai quan hệ 1:N thông qua **bảng cầu nối (bridge/junction table)**, kèm ràng buộc và quy tắc thời gian khi cần.
5. Phân biệt **doanh thu của những đơn có liên quan** với **doanh thu được phân bổ** và kiểm tra vì sao kết quả có thể khác nhau.
6. Thiết kế luồng bộ lọc và kiểm tra KPI, số đếm DISTINCT, phân quyền để tránh tổng hợp sai trong các công cụ BI.

## 2. Nền tảng: mức hạt, khóa và lực lượng quan hệ

**Mức hạt (grain)** trả lời câu hỏi: “Một dòng của bảng đại diện cho một đơn vị thông tin nào?”. Đây là quyết định phải ghi trước khi thiết kế quan hệ.

| Bảng minh họa | Mức hạt mỗi dòng | Khóa nhận dạng |
|---|---|---|
| `dim_store` | Một cửa hàng | `store_id` |
| `dim_campaign` | Một chiến dịch | `campaign_id` |
| `fact_order` | Một đơn hàng tại một snapshot đã thống nhất | `order_id` |
| `fact_order_line` | Một dòng sản phẩm trong đơn | `order_id + order_line_id` |
| `bridge_order_campaign` | Một quan hệ giữa một đơn và một chiến dịch | `order_id + campaign_id` |

Trong một mô hình thực, mã ID có thể cần gắn với `source_system`, `tenant_id` hoặc phiên bản nghiệp vụ để tránh đụng khóa giữa các miền dữ liệu. **Không dùng số tiền, tên hay thời điểm làm khóa** chỉ vì các cột ấy có vẻ giống nhau.

Các khái niệm:

- **Khóa chính (PK):** trường hoặc tập trường xác định duy nhất một dòng của bảng.
- **Khóa ngoại (FK):** trường của bảng này tham chiếu khóa hợp lệ của bảng khác.
- **Cardinality:** một dòng ở bảng A được phép khớp với bao nhiêu dòng ở B: 1:1, 1:N hay M:N.
- **Optionality:** mối quan hệ có bắt buộc không? Ví dụ một đơn có thể chưa có chiến dịch, nhưng một đơn hợp lệ phải thuộc một cửa hàng.
- **Hướng lọc:** khi người dùng chọn một giá trị ở bảng A, bộ lọc có lan sang B không và lan theo hướng nào?

**Lưu ý:** PK/FK mô tả tính đúng đắn của dữ liệu; hướng lọc là hành vi của lớp truy vấn/semantic model. Một quan hệ đúng về PK/FK chưa bảo đảm dashboard tự lọc đúng theo mọi chiều.

## 3. Quan hệ một–nhiều (1:N): nền tảng của mô hình hình sao

Giả sử một cửa hàng có nhiều đơn, nhưng mỗi đơn chỉ thuộc một cửa hàng:

~~~text
dim_store                            fact_order
---------                            ----------
store_id (PK)       1 -------- N     order_id (PK)
store_name                           store_id (FK)
region                               completed_at
                                     net_revenue_vnd
~~~

Ví dụ:

| dim_store.store_id | Tên cửa hàng |
|---|---|
| CH-BAC | Cửa hàng Bắc |
| CH-NAM | Cửa hàng Nam |

| fact_order.order_id | store_id | net_revenue_vnd |
|---|---|---:|
| O-101 | CH-BAC | 1.000.000 |
| O-102 | CH-BAC | 500.000 |
| O-103 | CH-NAM | 300.000 |

**Lực lượng quan hệ:** một `dim_store.store_id` xuất hiện đúng một lần, còn `fact_order.store_id` được lặp trên nhiều đơn. Bộ lọc `CH-BAC` có thể đi từ `dim_store` sang `fact_order`, trả về hai đơn và **1.500.000 VND**. Toàn bộ ba đơn là **1.800.000 VND**.

### 3.1. Điều kiện của một quan hệ 1:N đáng tin

1. **Phía “1” thực sự duy nhất** theo khóa: không có hai dòng cửa hàng cùng `store_id`.
2. **Phía “N” có FK hợp lệ**, hoặc có chính sách rõ ràng cho đơn chưa gắn cửa hàng.
3. **Kiểu dữ liệu, khoảng trắng và mã hóa khóa nhất quán**; chú ý ID có số 0 đầu.
4. **Hạt của fact đã rõ**; không lẫn `fact_order` một dòng/đơn với `fact_order_line` nhiều dòng/đơn.
5. **Luồng lọc theo nhu cầu**: thường từ dimension phía “1” xuống fact phía “N”, tránh nhiều đường lọc vòng tròn không kiểm soát.

Trong mô hình hình sao (*star schema*), các chiều như ngày, cửa hàng, sản phẩm được chuẩn hóa ở bảng dimension; dữ liệu phát sinh hoặc số đo ở fact. Với mỗi fact, phải xác định **grain** trước để đo `SUM`, `COUNT`, `DISTINCTCOUNT` có ý nghĩa đúng.

### 3.2. Khi khóa của dimension không duy nhất

Giả sử `dim_store` chứa lịch sử thay đổi tên/khu vực cửa hàng, nên `CH-BAC` xuất hiện ở hai dòng có `valid_from` và `valid_to` khác nhau. `store_id` lúc này **không còn duy nhất trong toàn bảng**. Không thể đơn giản nối fact qua `store_id` mà vẫn coi dimension là phía “1”.

Giải pháp thường là dùng **surrogate key** theo từng phiên bản cửa hàng (ví dụ `store_sk`), rồi gán khóa phiên bản thích hợp vào fact theo ngày hiệu lực; hoặc dùng bảng chiều hiện hành riêng nếu mục tiêu chỉ cần trạng thái hiện tại. Đây là vấn đề **dimension thay đổi chậm (SCD)**, cần được xử lý trước khi khai báo cardinality.

## 4. Quan hệ nhiều–nhiều (M:N) xuất hiện như thế nào?

Giả sử một đơn có thể chịu ảnh hưởng bởi nhiều chiến dịch; mỗi chiến dịch lại liên quan nhiều đơn:

~~~text
Một đơn hàng  ---- nhiều chiến dịch
Một chiến dịch ---- nhiều đơn hàng
~~~

Quan hệ này là **M:N về nghiệp vụ**. Nếu cố gắng đặt một cột `campaign_id` trong `fact_order`, ta không biểu diễn được đơn O-101 có **hai chiến dịch** mà không nhân đôi dòng đơn hoặc lưu danh sách ID trong một ô.

Một tình huống tương tự:

- Một nhân viên tham gia nhiều dự án; một dự án có nhiều nhân viên.
- Một sản phẩm thuộc nhiều danh mục; mỗi danh mục có nhiều sản phẩm.
- Một khách hàng thuộc nhiều phân khúc; mỗi phân khúc chứa nhiều khách hàng.
- Một hợp đồng có nhiều người liên hệ và một người liên hệ có thể gắn nhiều hợp đồng.

**Quan hệ M:N hợp lệ không phải lỗi dữ liệu.** Lỗi phát sinh khi ta nối trực tiếp rồi **cộng một số đo ở hạt thấp hơn** nhiều lần mà không quy định cách diễn giải.

### 4.1. M:N trong nghiệp vụ khác với “join fanout”

- **M:N nghiệp vụ:** thực sự có nhiều mối liên hệ, nên cần **mô hình hóa** các liên hệ đó.
- **Fanout do JOIN:** kết quả truy vấn tạo nhiều dòng cho cùng một fact, làm số đo có thể được cộng lặp. Fanout có thể xuất hiện cả trong quan hệ 1:N hợp lệ khi mang số đo từ phía “1” sang phía “N”.
- **Khóa không duy nhất do lỗi:** bảng được cho là dimension một dòng/cửa hàng nhưng có hai dòng cùng mã; đây là lỗi hạt/khóa hoặc thiếu điều kiện hiệu lực, không nên mặc nhiên “sửa” bằng M:N.

Do đó, khi công cụ cảnh báo cả hai phía quan hệ đều có khóa lặp, phải kiểm tra **bản chất nghiệp vụ và chất lượng khóa**, không tự động chọn tùy chọn many-to-many để tắt cảnh báo.

## 5. Bảng cầu nối: biến một quan hệ M:N thành hai quan hệ 1:N

**Bảng cầu nối** lưu một dòng cho **một cặp liên hệ**. Với đơn–chiến dịch:

~~~text
fact_order                   bridge_order_campaign                 dim_campaign
----------                   ---------------------                 ------------
order_id (PK) 1 -------- N   order_id (FK)                        campaign_id (PK)
net_revenue_vnd              campaign_id (FK)    N -------- 1      campaign_name
store_id                     allocation_weight
                             PK(order_id, campaign_id)
~~~

Mỗi đơn có thể có nhiều dòng ở bridge; mỗi chiến dịch cũng có thể có nhiều dòng ở bridge. Mô hình vật lý có hai ràng buộc **1:N** quanh bảng cầu nối.

**Bảng cầu nối khác bảng fact doanh thu:** bridge mô tả mối liên hệ và có thể thêm thuộc tính như tỷ trọng, vai trò, thời gian hiệu lực. Doanh thu gốc vẫn thuộc về **đơn hàng**; không nên sao chép toàn bộ `net_revenue_vnd` vào mỗi dòng bridge rồi dùng `SUM` như doanh thu không bị trùng.

### 5.1. Các cột nên cân nhắc trong bridge

| Cột | Chức năng | Lưu ý |
|---|---|---|
| `order_id` | FK tới đơn; một phần khóa ghép | Cần cùng miền ID/hệ thống với fact |
| `campaign_id` | FK tới chiến dịch; phần còn lại của khóa ghép | Không được tham chiếu chiến dịch không tồn tại |
| `allocation_weight` | Tỷ trọng quy đổi doanh thu từ đơn sang chiến dịch | Chỉ dùng nếu nghiệp vụ chấp thuận phân bổ; không mặc định luôn chia đều |
| `association_type` | Loại liên hệ: khuyến mại áp dụng, điểm chạm tiếp thị, giới thiệu... | Không trộn các kiểu liên hệ khác nghĩa vào một phép phân bổ |
| `valid_from`, `valid_to` | Hiệu lực của liên hệ nếu cần theo thời gian | Khóa của bridge có thể phải thêm mã phiên bản/hiệu lực |
| `source_event_id`, `rule_version` | Truy vết nguồn và quy tắc tạo mối liên hệ | Giúp đối soát khi liên hệ thay đổi |

Nếu một đơn có thể liên hệ cùng một chiến dịch nhiều lần do các **điểm chạm riêng**, thì khóa `(order_id, campaign_id)` không đủ cho bảng lịch sử điểm chạm. Có thể cần `touch_id` và một bảng **quy tắc tổng hợp/attribution** riêng để rút ra mỗi cặp liên hệ ở hạt thích hợp. Không gộp nhầm hai sự kiện hợp lệ thành một chỉ vì hai mã ID trùng.

### 5.2. Khóa và ràng buộc tối thiểu

Trong ví dụ một dòng cho mỗi cặp đơn–chiến dịch:

- `fact_order.order_id` và `dim_campaign.campaign_id` duy nhất, không rỗng.
- Cặp `(order_id, campaign_id)` trong bridge duy nhất, không rỗng.
- Hai FK từ bridge phải tham chiếu tới dòng có thật; xử lý dữ liệu đến muộn bằng chính sách được công nhận, không tự gộp vào ID khác.
- Nếu có phân bổ doanh thu, trọng số mỗi dòng nằm trong khoảng phù hợp (thường **lớn hơn 0 và không quá 1**) và **tổng trọng số của một đơn có chiến dịch bằng 1**, trừ khi nghiệp vụ cho phép phân bổ một phần.
- Khi có thời gian hiệu lực, cần chặn **hai liên hệ trùng khoảng thời gian** nếu điều đó trái quy tắc.

## 6. Ví dụ xuyên suốt: một đơn gắn nhiều chiến dịch

**Bộ dữ liệu minh họa độc lập.** Để đơn giản, `fact_order` chỉ chứa đơn đã hoàn tất, một dòng/đơn, số tiền là doanh thu thuần theo VND. Chưa xét hoàn tiền sau chốt, VAT hoặc chính sách kế toán riêng. Mỗi đơn thuộc một cửa hàng.

### 6.1. Fact và dimension

| order_id | store_id | net_revenue_vnd |
|---|---|---:|
| O-101 | CH-BAC | 1.000.000 |
| O-102 | CH-BAC | 500.000 |
| O-103 | CH-NAM | 300.000 |

| campaign_id | campaign_name |
|---|---|
| CAM-A | Giới thiệu sản phẩm |
| CAM-B | Ưu đãi quay lại |

Doanh thu toàn bộ, lấy **trực tiếp từ fact ở hạt đơn**:

\[
1.000.000+500.000+300.000=\boxed{1.800.000\ \text{VND}}
\]

Số đơn toàn hệ thống: **3**. Doanh thu CH-BAC: **1.500.000 VND**; CH-NAM: **300.000 VND**.

### 6.2. Bridge và quy tắc phân bổ

Giả sử **chủ sở hữu KPI phê duyệt** quy tắc phân bổ trong ví dụ: O-101 thuộc hai chiến dịch với trọng số 60%/40%; O-102 chỉ thuộc CAM-B nên được phân bổ 100%; O-103 không gắn chiến dịch và phải được hiển thị trong nhóm **không phân bổ**.

| order_id | campaign_id | allocation_weight |
|---|---|---:|
| O-101 | CAM-A | 0,60 |
| O-101 | CAM-B | 0,40 |
| O-102 | CAM-B | 1,00 |

Kết quả từ công thức `net_revenue_vnd × allocation_weight`:

| Nhóm | Cách tính | Doanh thu được phân bổ |
|---|---|---:|
| CAM-A | O-101: 1.000.000 × 0,60 | **600.000 VND** |
| CAM-B | O-101: 1.000.000 × 0,40; O-102: 500.000 × 1,00 | **900.000 VND** |
| Không có chiến dịch | O-103: 300.000 | **300.000 VND** |
| **Tổng** | 600.000 + 900.000 + 300.000 | **1.800.000 VND** |

Nếu báo cáo chỉ chọn đơn có chiến dịch, tổng doanh thu được phân bổ là **1.500.000 VND**; còn khi xem toàn bộ hệ thống, phải giữ nhóm **không có chiến dịch** hoặc một chính sách phân bổ khác đã được duyệt để tổng khớp **1.800.000 VND**.

**Trọng số 60%/40% là giả định phục vụ học tập, không phải chuẩn attribution mặc định.** Trong thực tế cần quyết định rõ liên hệ là “chiến dịch được áp dụng”, “điểm chạm marketing” hay “nguồn mang về đơn”, bởi mỗi khái niệm có quy tắc ghi nhận khác nhau.

### 6.3. Ba KPI dễ bị gọi nhầm là “doanh thu chiến dịch”

| KPI | Câu hỏi | CAM-A | CAM-B |
|---|---|---:|---:|
| **Doanh thu được phân bổ** | Phần tiền được gán cho mỗi chiến dịch theo trọng số? | **600.000** | **900.000** |
| **Doanh thu đơn có liên quan** | Tổng tiền của các đơn có ít nhất một liên hệ với chiến dịch này? | **1.000.000** | **1.500.000** |
| **Số đơn có liên quan** | Có bao nhiêu đơn riêng biệt liên hệ với chiến dịch? | **1** | **2** |

Đơn O-101 liên hệ cả CAM-A và CAM-B. Vì vậy:

- Tổng **doanh thu được phân bổ** của hai chiến dịch là **1.500.000 VND**, bằng doanh thu của các đơn có chiến dịch.
- Cộng **doanh thu đơn có liên quan** theo hai chiến dịch cho **2.500.000 VND**: một đơn đã được tính trong hai nhóm. Đây **không phải tổng doanh thu của toàn hệ thống**.
- Cộng **số đơn có liên quan** của CAM-A và CAM-B cho **3**, nhưng chỉ có **2 đơn riêng biệt có chiến dịch** (O-101, O-102).

Điều này không làm sai KPI “đơn có liên quan” của từng chiến dịch, mà nhắc rằng KPI ấy **không cộng được qua chiều chiến dịch**. Khi tổng hợp các nhóm chồng lấn, phải tính lại `DISTINCT order_id` trên **toàn tập kết quả**, không cộng các distinct của từng nhóm.

## 7. Phép JOIN nào làm số liệu bị nhân?

Nếu nối fact đơn với bridge rồi cộng `net_revenue_vnd` trực tiếp:

~~~sql
-- SAI nếu được trình bày là tổng doanh thu toàn hệ thống
SELECT SUM(o.net_revenue_vnd) AS revenue_wrong
FROM fact_order o
LEFT JOIN bridge_order_campaign b
  ON b.order_id = o.order_id;
~~~

Dòng O-101 xuất hiện **hai lần**, O-102 một lần, O-103 một lần (với `campaign_id = NULL` do LEFT JOIN). Tổng sai:

\[
1.000.000+1.000.000+500.000+300.000
=\boxed{2.800.000\ \text{VND}}
\]

Nếu dùng INNER JOIN, O-103 biến mất nhưng O-101 vẫn bị lặp; kết quả **2.500.000 VND**, cũng không phải doanh thu toàn hệ thống.

**Tổng KPI doanh thu gốc đúng** phải tính trực tiếp từ fact ở mức đơn:

~~~sql
SELECT SUM(net_revenue_vnd) AS total_net_revenue_vnd
FROM fact_order;
-- 1.800.000 VND
~~~

Khi cần lọc theo chiến dịch, phải chọn một ý nghĩa cụ thể:

1. **Đơn có liên quan:** chọn tập đơn bằng `EXISTS` hoặc danh sách `order_id` duy nhất để tránh lặp; sau đó tổng tiền của từng đơn đúng một lần.
2. **Doanh thu phân bổ:** nối với bridge đã kiểm tra trọng số và nhân doanh thu với tỷ trọng trước khi cộng.

Không dùng `SUM(DISTINCT net_revenue_vnd)` để “chữa” fanout: hai đơn khác nhau có thể cùng số tiền, khi đó hàm này lại xóa bớt một khoản hợp lệ.

## 8. SQL minh họa: xây bảng cầu nối và kiểm tra phân bổ

### 8.1. Thiết lập khóa và quan hệ

Cú pháp sau là **SQL minh họa theo cấu trúc chung**; việc dùng khóa ngoại, kiểu decimal và cú pháp `CREATE TABLE` phụ thuộc hệ quản trị.

~~~sql
CREATE TABLE fact_order (
    order_id         VARCHAR(30) PRIMARY KEY,
    store_id         VARCHAR(30) NOT NULL,
    net_revenue_vnd  DECIMAL(18, 2) NOT NULL
);

CREATE TABLE dim_campaign (
    campaign_id      VARCHAR(30) PRIMARY KEY,
    campaign_name    VARCHAR(100) NOT NULL
);

CREATE TABLE bridge_order_campaign (
    order_id          VARCHAR(30) NOT NULL,
    campaign_id       VARCHAR(30) NOT NULL,
    allocation_weight DECIMAL(9, 6) NOT NULL,
    PRIMARY KEY (order_id, campaign_id),
    FOREIGN KEY (order_id) REFERENCES fact_order(order_id),
    FOREIGN KEY (campaign_id) REFERENCES dim_campaign(campaign_id),
    CHECK (allocation_weight > 0 AND allocation_weight <= 1)
);
~~~

Ràng buộc `CHECK` theo từng dòng **không bảo đảm tổng trọng số của một đơn bằng 1**. Cần một kiểm tra dữ liệu theo nhóm, có thể chạy trong pipeline trước khi công bố. Bảng trên cũng chưa bao gồm quản lý phiên bản, ngày hiệu lực, nguồn của liên hệ hoặc logic phân quyền; phải mở rộng khi yêu cầu nghiệp vụ đòi hỏi.

### 8.2. Kiểm tra tính duy nhất, tham chiếu và trọng số

Kiểm tra trùng cặp nếu nguồn staging chưa có ràng buộc:

~~~sql
SELECT order_id, campaign_id, COUNT(*) AS rows_per_pair
FROM staging_order_campaign
GROUP BY order_id, campaign_id
HAVING COUNT(*) > 1;
~~~

Kiểm tra tổng trọng số trên **các đơn có ít nhất một liên hệ**:

~~~sql
SELECT
    order_id,
    COUNT(*) AS campaign_links,
    SUM(allocation_weight) AS weight_sum
FROM bridge_order_campaign
GROUP BY order_id
HAVING ABS(SUM(allocation_weight) - 1.0) > 0.000001;
~~~

Kỳ vọng ví dụ: O-101 có tổng `0.60 + 0.40 = 1.00`; O-102 có `1.00`. O-103 **không xuất hiện** ở truy vấn vì không có dòng bridge; phải kiểm tra riêng quy tắc xử lý đơn không gắn chiến dịch. Sai số `0.000001` chỉ là ngưỡng kỹ thuật minh họa; cần chọn theo độ chính xác của `DECIMAL` và quy định nghiệp vụ.

Nếu nguồn không thực thi khóa ngoại, kiểm tra các mã đơn/chiến dịch **không tìm thấy** ở bảng tham chiếu; trường hợp này phải được cách ly hoặc xử lý theo chính sách, không tự tạo mã khác để khớp.

### 8.3. Tính doanh thu phân bổ và nhóm không có chiến dịch

~~~sql
SELECT
    COALESCE(b.campaign_id, 'NO_CAMPAIGN') AS campaign_group,
    SUM(
        o.net_revenue_vnd *
        CASE
            WHEN b.order_id IS NULL THEN 1.0
            ELSE b.allocation_weight
        END
    ) AS attributed_revenue_vnd,
    COUNT(DISTINCT o.order_id) AS distinct_orders_in_group
FROM fact_order o
LEFT JOIN bridge_order_campaign b
  ON b.order_id = o.order_id
GROUP BY COALESCE(b.campaign_id, 'NO_CAMPAIGN');
~~~

Kết quả mong đợi:

| campaign_group | attributed_revenue_vnd | distinct_orders_in_group |
|---|---:|---:|
| CAM-A | 600.000 | 1 |
| CAM-B | 900.000 | 2 |
| NO_CAMPAIGN | 300.000 | 1 |

Tổng doanh thu phân bổ **600.000 + 900.000 + 300.000 = 1.800.000 VND**. Tuy nhiên **không lấy 1 + 2 + 1 = 4** làm tổng số đơn toàn hệ thống: O-101 thuộc hai nhóm; số đơn đúng ở fact là **3**. Khi hiển thị dòng tổng của bảng, nên **tính lại DISTINCT trên tập đơn** thay vì cộng các dòng nhóm.

Trường `NO_CAMPAIGN` trong ví dụ là nhóm hiển thị của đơn không có liên hệ; trong môi trường thật phải bảo đảm mã này **không trùng ID chiến dịch thật** hoặc dùng khóa/nhãn đại diện được quản lý riêng.

### 8.4. Tính doanh thu của đơn liên quan bằng EXISTS

~~~sql
SELECT SUM(o.net_revenue_vnd) AS revenue_of_related_orders_vnd
FROM fact_order o
WHERE EXISTS (
    SELECT 1
    FROM bridge_order_campaign b
    WHERE b.order_id = o.order_id
      AND b.campaign_id = 'CAM-B'
);
-- CAM-B: O-101 (1.000.000) + O-102 (500.000)
-- Kết quả: 1.500.000 VND
~~~

`EXISTS` kiểm tra **có liên hệ** mà không tạo thêm bản sao fact do nhiều dòng match. Trường hợp người dùng lọc **nhiều chiến dịch cùng lúc**, `EXISTS` vẫn giúp mỗi đơn được cộng một lần trong KPI “doanh thu đơn có liên quan”; nếu là KPI “doanh thu được phân bổ” thì vẫn dùng trọng số và phạm vi liên hệ được chọn.

## 9. Thiết kế luồng bộ lọc trong semantic model

Trong mô hình hình sao đơn giản, luồng lọc phổ biến:

~~~text
dim_date  -----\
dim_store ----- >  fact_order
dim_region ----/
~~~

Với quan hệ M:N thông qua bridge, việc nối vật lý là chưa đủ:

~~~text
dim_campaign (1) --> (N) bridge_order_campaign
                              |
                              | (N)
                              v
                          (1) fact_order
~~~

Chú ý: mũi tên phía trên chỉ **mục tiêu lọc về nghiệp vụ**, không có nghĩa mọi công cụ tự động truyền bộ lọc xuyên qua mối quan hệ theo hướng đó. Trong nhiều mô hình, bộ lọc đi từ phía **“1” sang “N”**; từ bridge (“N”) trở về fact_order (“1”) có thể **không truyền** nếu chỉ dùng lọc một chiều.

Các cách triển khai hợp lý tùy nền tảng:

- **Dùng truy vấn hoặc mô hình phân bổ riêng:** chuẩn hóa `order_id, campaign_id, allocated_revenue_vnd` ở đúng hạt cặp liên hệ; dashboard lấy số đã phân bổ từ fact phân bổ.
- **Tạo tập khóa đơn hợp lệ:** dùng semi-join/`EXISTS` hoặc measure có **virtual relationship** để chỉ tính đơn trong chiến dịch được chọn.
- **Cấu hình đường lọc có chủ đích:** nếu nền tảng hỗ trợ lọc hai chiều hoặc M:N trực tiếp, chỉ bật khi mô hình, tính duy nhất và các đường lọc được kiểm tra đầy đủ.

**Tránh bật lọc hai chiều khắp mô hình** để “làm slicer hoạt động”. Nó có thể tạo nhiều đường lọc hoạt động, vùng lọc không rõ, số đo bất ngờ hoặc mở rộng phạm vi dữ liệu so với ý định. Đặc tả phải nêu filter context mà từng KPI mong đợi.

### 9.1. Không dùng bridge để né kiểm tra an toàn dữ liệu

Nếu người quản lý chỉ được xem CH-BAC, khi chọn CAM-B phải nhận **kết quả của các đơn CH-BAC được quyền xem**, không phải toàn bộ đơn liên quan CAM-B ở cửa hàng khác. Quyền truy cập cần được áp dụng ở lớp dữ liệu/truy vấn thích hợp và được kiểm tra trên **thẻ KPI, bảng, drill-through, xuất file và đường truy vấn trực tiếp**. Một bộ lọc giao diện không thay thế kiểm soát truy cập.

### 9.2. Một cặp thực thể có thể có nhiều vai trò

Ví dụ một bảng đơn có `created_date`, `completed_date`, `paid_date` đều tham chiếu `dim_date`. Đây là nhiều **vai trò** của chiều thời gian, không phải quan hệ M:N. Có thể dùng role-playing dimensions hoặc phép tính chọn quan hệ phù hợp, tùy công cụ. Cần tránh nhiều đường quan hệ hoạt động gây mơ hồ khi tính KPI “đơn hoàn tất theo tháng”.

## 10. Bảng cầu nối có ngày hiệu lực và thay đổi lịch sử

Không phải mọi liên hệ M:N đều bất biến. Ví dụ một nhân viên tham gia dự án từ 01/11 đến 15/11, sau đó chuyển sang dự án khác; một sản phẩm chuyển danh mục; một khách hàng đổi nhóm phân khúc.

Khi đó có thể cần bảng:

| employee_id | project_id | valid_from | valid_to (không bao gồm) | allocation_pct |
|---|---|---|---|---:|
| E-01 | P-A | 2026-11-01 | 2026-11-16 | 0,60 |
| E-01 | P-B | 2026-11-01 | 2026-11-16 | 0,40 |
| E-01 | P-B | 2026-11-16 | 2026-12-01 | 1,00 |

Nếu cần phân bổ **giờ làm** từ nhân viên sang dự án theo ngày, JOIN phải xét cả `employee_id` **và thời điểm có hiệu lực** của dòng giờ làm:

~~~text
work_date >= valid_from
AND work_date < valid_to
~~~

Với E-01, trọng số ở mỗi ngày có hiệu lực phải cộng về **1** nếu yêu cầu phân bổ 100% thời gian. Kiểm tra **khoảng hiệu lực chồng lấn** và tránh một giờ làm được phân bổ nhiều hơn 100%. Không chọn duy nhất “phân bổ hiện tại” để tính lại số liệu của tháng đã chốt nếu nghiệp vụ yêu cầu giữ lịch sử.

**Khóa bảng cầu nối theo thời gian** có thể gồm `employee_id, project_id, valid_from`, hoặc một surrogate key kèm ràng buộc không chồng lấn; cách chọn tùy hệ quản trị và quy tắc điều chỉnh lịch sử. Tỷ lệ phân bổ trong kỳ có thể thay đổi, nên tổng hợp tháng phải tính trên **các dòng hạt ngày/giờ** trước khi cộng lên tháng.

## 11. Áp dụng với Excel, Power BI, Tableau và Looker

| Nền tảng | Cách triển khai nên hướng tới | Cần tự kiểm tra |
|---|---|---|
| **Excel + Power Query / Data Model** | Chuẩn hóa khóa và bảng bridge; dùng Merge đúng hạt, hoặc tạo bảng tiền phân bổ đã đối soát trước khi PivotTable | Merge có làm nhân bản `order_total`? Tổng PivotTable có đang cộng tiền gốc lặp theo chiến dịch? |
| **Power BI** | Ưu tiên star schema với quan hệ 1:N rõ ràng; mô hình hóa bridge, chọn chiến lược measure/luồng lọc cho từng KPI, tách fact phân bổ nếu cần | Một chiều/hai chiều có tạo đường lọc mơ hồ? Grand total có tính lại DISTINCT? RLS và xuất dữ liệu có còn đúng? |
| **Tableau** | Thiết kế nguồn/quan hệ ở lớp dữ liệu phù hợp, khai báo đúng hạt và phân biệt tính tổng theo đơn với tính theo cặp đơn–chiến dịch | Khi thêm dimension chiến dịch, số tiền có nhân bản trong worksheet? Các filter có ảnh hưởng đúng measure? |
| **Looker** | Khai báo khóa và quan hệ của các view/join chính xác trong mô hình; thiết kế measure dựa trên hạt phù hợp, có thể dùng mô hình tiền phân bổ | Fanout nhiều-nhiều có làm tổng sai? Khóa khai báo có thật sự duy nhất? Quyền và bộ lọc còn nhất quán? |

Tính năng cụ thể của từng phiên bản phần mềm có thể khác nhau. Không dựa vào một thiết lập cardinality để thay thế **thiết kế dữ liệu và kiểm thử kết quả**. Tốt nhất nên có bộ dữ liệu thử với đáp án độc lập, rồi kiểm tra cùng KPI khi người dùng đổi cấp hiển thị, bộ lọc và công cụ.

## 12. Chọn giữa bridge và các mô hình thay thế

| Tình huống | Mô hình cân nhắc | Lý do |
|---|---|---|
| Một đơn thuộc đúng một cửa hàng | FK `store_id` trên `fact_order`, quan hệ 1:N với `dim_store` | Đơn giản, không cần bridge |
| Một đơn liên quan nhiều chiến dịch, muốn đếm đơn liên quan | Bridge `order_id, campaign_id`, dùng DISTINCT/EXISTS trên đơn | Bảo toàn quan hệ M:N, không tự phân bổ tiền |
| Một đơn có nhiều chiến dịch, cần chia doanh thu | Bridge có tỷ trọng hoặc **fact phân bổ** ở hạt đơn–chiến dịch | Có thước đo cộng được khi trọng số được chấp thuận |
| Một sản phẩm thuộc nhiều danh mục | Bridge sản phẩm–danh mục; xác định xem doanh thu theo danh mục được phép chồng lấn hay phải phân bổ | Một doanh thu có thể được gắn nhiều danh mục |
| Nhiều sự kiện/điểm chạm cho cùng đơn–chiến dịch | Fact sự kiện ở hạt touch/event, sau đó tạo bridge tóm tắt nếu cần | Không xóa mất sự kiện riêng |
| Một fact nối trực tiếp sang fact khác chỉ qua ngày/cửa hàng | Tách các fact, dùng chiều chung hoặc bảng tổng hợp đúng hạt | Tránh fanout giữa hai fact có nhiều dòng |
| Bản ghi dimension lặp do lịch sử | Dimension có phiên bản/surrogate key và thời điểm hiệu lực | Không “chữa” lỗi unique bằng quan hệ M:N không kiểm soát |

**Phân biệt bridge với factless fact:** một bảng ghi nhận “người tham gia sự kiện” không có số đo tiền vẫn có thể là một bảng fact không số đo, với hạt mỗi người–sự kiện. Tên gọi không quan trọng bằng **grain, khóa và câu hỏi phân tích**. Bridge thường là lớp nối mối quan hệ nhiều–nhiều; factless fact nhấn mạnh bản thân sự tồn tại của một sự kiện/liên hệ là điều được đếm.

## 13. Tiêu chí nghiệm thu mô hình và dashboard

Một mô hình đúng cần kiểm tra **khóa**, **tổng tiền**, **đếm thực thể**, **bộ lọc** và **quyền**. Bộ kiểm thử sau dùng dữ liệu ví dụ mục 6:

| AC | Điều kiện và thao tác | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Kiểm tra `dim_campaign` theo `campaign_id`, `fact_order` theo `order_id` | Khóa phía “1” không rỗng và duy nhất; fact có đúng **3 đơn** |
| **AC-02** | Kiểm tra cặp `(order_id, campaign_id)` trong bridge và khóa ngoại | Không trùng cặp, không có ID đơn/chiến dịch mồ côi |
| **AC-03** | Kiểm tra tổng `allocation_weight` của O-101 và O-102 | O-101 = **1,00**; O-102 = **1,00**; O-103 không có liên hệ |
| **AC-04** | Tính doanh thu từ `fact_order`, không nối bridge | Tổng toàn hệ thống = **1.800.000 VND**, số đơn = **3** |
| **AC-05** | Cố dùng `SUM(o.net_revenue_vnd)` sau LEFT JOIN chưa phân bổ | Phát hiện tổng sai **2.800.000 VND**; không công bố KPI theo truy vấn này |
| **AC-06** | Xem bảng doanh thu phân bổ theo chiến dịch và nhóm không chiến dịch | CAM-A **600.000**, CAM-B **900.000**, không chiến dịch **300.000**, tổng **1.800.000 VND** |
| **AC-07** | Xem `COUNT(DISTINCT order_id)` theo nhóm rồi xem tổng | CAM-A **1**, CAM-B **2**, không chiến dịch **1**; **grand total = 3**, không cộng 4 lượt nhóm |
| **AC-08** | Chọn CAM-B và xem hai KPI “doanh thu phân bổ” và “doanh thu đơn có liên quan” | Lần lượt **900.000** và **1.500.000 VND**; hai KPI có tên và công thức phân biệt |
| **AC-09** | Lọc chỉ CH-BAC | Doanh thu gốc **1.500.000**; CAM-A phân bổ **600.000**, CAM-B phân bổ **900.000**; không lộ O-103 |
| **AC-10** | Đăng nhập tài khoản chỉ xem CH-BAC, thử bộ lọc CAM-B, xuất file và truy cập trực tiếp | Không nhận dữ liệu CH-NAM; quyền được kiểm soát ở nguồn truy vấn/xuất, không chỉ ở slicer |
| **AC-11** | Nạp bridge có O-101 phân bổ 0,60 và 0,50, hoặc cặp khóa trùng | Kiểm tra chất lượng **thất bại**; không công bố số phân bổ như hợp lệ |
| **AC-12** | Chạy lại cùng phiên bản bridge, cùng fact, cùng cutoff và quy tắc | Khóa, quan hệ, số đơn, doanh thu và phân bổ **không đổi**; truy vết được phiên bản sử dụng |

Khi lưu bằng chứng, ghi **phiên bản dữ liệu, phiên bản quy tắc phân bổ, KPI, người dùng/quyền, bộ lọc, kỳ, kết quả mong đợi, kết quả thực tế và PASS/FAIL**. Nếu kiểm tra phân bổ hoặc quyền thất bại thì phải chặn báo cáo liên quan, không sửa số tổng trên giao diện cho đẹp.

## 14. Thực hành: mô hình đơn hàng với hai chương trình giới thiệu

**Bộ dữ liệu thực hành độc lập** với ví dụ mục 6. Một doanh nghiệp có ba đơn, giá trị VND theo một dòng/đơn:

| order_id | net_revenue_vnd |
|---|---:|
| S-01 | 400.000 |
| S-02 | 600.000 |
| S-03 | 200.000 |

Bảng cầu nối `bridge_order_program`:

| order_id | program_id | allocation_weight |
|---|---|---:|
| S-01 | PR-1 | 0,25 |
| S-01 | PR-2 | 0,75 |
| S-02 | PR-2 | 1,00 |

S-03 không có chương trình; quy tắc đã phê duyệt là đưa giá trị của S-03 vào nhóm “không phân bổ”. Mỗi đơn chỉ được tính một lần trong KPI doanh thu gốc; một đơn có thể được đếm là “có liên quan” ở nhiều chương trình.

**Yêu cầu thực hành:**

1. Vẽ sơ đồ cardinality và xác định PK, FK của ba bảng: đơn, chương trình và bridge.
2. Tính doanh thu toàn hệ thống; tính doanh thu phân bổ của PR-1, PR-2 và không phân bổ.
3. Nếu LEFT JOIN đơn với bridge rồi `SUM(net_revenue_vnd)` mà **không nhân trọng số**, kết quả là bao nhiêu? Vì sao sai?
4. Tính “doanh thu của các đơn có liên quan PR-2” và phân biệt với doanh thu đã phân bổ PR-2.
5. Tính số đơn riêng biệt toàn hệ thống, số đơn liên quan từng chương trình; giải thích vì sao không cộng số đơn của các nhóm.
6. Viết hai tiêu chí chấp nhận phát hiện trọng số sai và mối quan hệ sai sau JOIN.

### Gợi ý tự đối chiếu

- Sơ đồ là **`fact_order (1) → (N) bridge_order_program (N) ← (1) dim_program`**. Bridge có khóa ghép `(order_id, program_id)` và hai FK.
- Doanh thu gốc: **400.000 + 600.000 + 200.000 = 1.200.000 VND**.
- Doanh thu phân bổ: **PR-1 = 400.000 × 0,25 = 100.000**; **PR-2 = 400.000 × 0,75 + 600.000 = 900.000**; **không phân bổ = 200.000**. Tổng là **1.200.000 VND**.
- LEFT JOIN nhưng cộng tiền gốc: S-01 bị lặp hai lần nên tổng sai **400.000 + 400.000 + 600.000 + 200.000 = 1.600.000 VND**.
- Doanh thu **đơn có liên quan PR-2** là **1.000.000 VND** (S-01 và S-02), không phải 900.000 VND phân bổ.
- Có **3** đơn riêng biệt; PR-1 liên quan **1** đơn, PR-2 liên quan **2** đơn, nhóm không phân bổ **1** đơn. Cộng nhóm ra **4 lượt xuất hiện**, vì S-01 thuộc hai nhóm; grand total DISTINCT phải là **3**.
- Một AC yêu cầu tổng trọng số theo đơn có chương trình bằng **1**; một AC yêu cầu doanh thu gốc và phân bổ sau lọc bằng **1.200.000 VND**, không bằng 1.600.000.

## 15. Checklist khi bàn giao mô hình quan hệ

- [ ] Mỗi bảng có mô tả **grain** rõ ràng?
- [ ] Phía “1” có khóa duy nhất; FK phía “N” khớp kiểu và đúng namespace?
- [ ] Đã xác định quan hệ M:N là nghiệp vụ hợp lệ hay chỉ do lỗi trùng dữ liệu?
- [ ] Bridge có một dòng/cặp liên hệ theo đúng grain, khóa ghép và điều kiện tham chiếu?
- [ ] Có quy tắc xử lý thực thể không có liên hệ và liên hệ đến muộn?
- [ ] KPI “có liên quan” và KPI “được phân bổ” có tên, định nghĩa và nguồn khác biệt rõ?
- [ ] Nếu phân bổ, trọng số có được phê duyệt và **tổng trọng số theo thực thể bằng 1** trong phạm vi phù hợp?
- [ ] Đã kiểm tra fanout khi JOIN, doanh thu gốc, doanh thu phân bổ và DISTINCT ở grand total?
- [ ] Có kiểm tra chiều thời gian, thay đổi lịch sử và hiệu lực của quan hệ khi cần?
- [ ] Đã xác định hướng lọc, tránh nhiều đường lọc mơ hồ và kiểm tra RLS/quyền xuất?
- [ ] Các công cụ Excel/Power BI/Tableau/Looker có cho kết quả nhất quán ở cùng kỳ, cùng bộ lọc và snapshot?
- [ ] Có thể tái lập con số từ ID dữ liệu, phiên bản bridge, công thức KPI và bằng chứng nghiệm thu?

**Nguyên tắc ghi nhớ:** quan hệ 1:N giúp dimension lọc và tổng hợp fact ở đúng hạt; quan hệ M:N cần được biểu diễn bằng các mối liên hệ có khóa và ý nghĩa cụ thể. **Bảng cầu nối giải quyết việc mô hình hóa quan hệ, không tự giải quyết phép cộng số đo**. Mỗi KPI vẫn phải xác định rõ liệu một đơn được **đếm một lần, xuất hiện ở nhiều nhóm, hay được phân bổ bằng tỷ trọng**; đó là điều kiện để báo cáo BI hỗ trợ quyết định thay vì tạo số liệu bị nhân đôi.

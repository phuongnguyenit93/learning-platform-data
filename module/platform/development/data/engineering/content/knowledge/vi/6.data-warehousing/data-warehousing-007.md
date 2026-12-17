# Thiết kế bridge table, dimension phân cấp và quan hệ nhiều giá trị

Một đơn có thể liên quan nhiều chiến dịch, một hồ sơ có nhiều nhãn và một sản phẩm có thể nằm trong nhiều nhóm. Đồng thời, những thuộc tính như tổ chức, khu vực hoặc danh mục thường có cấu trúc phân cấp. Nếu mô hình giả định mọi quan hệ đều nhiều-một, join có thể nhân fact hoặc làm mất những quan hệ hợp lệ.

Bridge table và các mô hình phân cấp giúp biểu diễn những cấu trúc này trong kho dữ liệu. Nhưng thêm bảng nối chưa đủ: cần xác định grain, hiệu lực và quy tắc tổng hợp. Trong Data Engineering, các nguyên tắc đó phải được giữ khi biến đổi bằng dbt hoặc Spark, công bố trên warehouse hay lakehouse, kiểm tra chất lượng, theo dõi lineage và vận hành qua DataOps.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Nhận diện quan hệ nhiều giá trị không phù hợp với một khóa dimension đơn.
- Phân biệt bridge liên quan trực tiếp với bridge dùng nhóm thành viên.
- Tách chỉ số bao phủ khỏi chỉ số phân bổ để tránh cộng trùng.
- Thiết kế trọng số có grain và phạm vi hợp lệ.
- Chọn cách biểu diễn phân cấp cố định, parent–child hoặc closure.
- Phân tích thời gian, chu trình, nhiều đường đi và các kiểm tra cần thiết.

## 2. Hai nhóm bài toán liên quan nhưng khác nhau

| Bài toán | Ví dụ | Điều cần mô hình |
|---|---|---|
| Quan hệ nhiều giá trị | Một đơn liên quan hai chiến dịch | Tập thành viên, định danh quan hệ và cách dùng chỉ số |
| Phân cấp | Cửa hàng thuộc vùng, vùng thuộc công ty | Quan hệ cha–con, mức, đường đi và hiệu lực |

Một bridge có thể nối fact với nhiều thành viên dimension. Một closure table cũng là bảng quan hệ hỗ trợ duyệt phân cấp, nhưng ngữ nghĩa không giống bridge phân bổ chiến dịch.

Không nên dùng cùng một cột `weight` cho mọi kiểu quan hệ mà không nêu cách hiểu. Trọng số attribution, tỷ lệ sở hữu và hệ số quy đổi là những khái niệm khác nhau.

## 3. Vì sao cần bridge table?

### 3.1. Một khóa dimension không biểu diễn được nhiều thành viên

Nếu fact đơn hàng có đúng một `campaign_key` nhưng thực tế đơn liên quan hai chiến dịch, những lựa chọn đơn giản đều có giới hạn:

- Chọn một chiến dịch làm mất các liên quan còn lại nếu không có quy tắc chủ đạo.
- Tạo cột `campaign_1`, `campaign_2`, ... đặt một giới hạn cứng và làm truy vấn khó mở rộng.
- Lưu danh sách trong một chuỗi không tự cung cấp quan hệ có khóa, kiểm tra và phép tổng hợp rõ.
- Nhân fact thành nhiều dòng mà không đổi grain khiến tiền bị cộng trùng.

Bridge biểu diễn từng liên kết thành dòng có nghĩa và có thể kiểm tra. Nếu nguồn là mảng, bước chuẩn hóa có thể đưa mỗi phần tử thành một quan hệ, đồng thời giữ định danh nguồn và loại bỏ bản sao theo hợp đồng.

### 3.2. Grain bridge phải được công bố

Một bridge trực tiếp có thể có grain:

> Một dòng cho mỗi quan hệ được chấp nhận giữa một đơn thuộc nguồn và một chiến dịch, trong phạm vi hiệu lực hoặc phiên bản đã quy định.

Khóa hiện tại có thể là `(source_system, order_id, campaign_key)`. Nếu cùng quan hệ có lịch sử hoặc nhiều vai trò, cần bổ sung định danh tương ứng. Không mặc định ba cột trên đủ cho mọi nguồn.

Bridge không phải nơi bỏ mọi trường hợp chưa hiểu cardinality. Nó cần một quan hệ nghiệp vụ thực sự và quy tắc sử dụng.

## 4. Ví dụ: một đơn liên quan nhiều chiến dịch

### 4.1. Dữ kiện

Bộ dữ liệu học tập có fact một dòng/đơn, tiền tính bằng VND:

| Đơn | Giá trị |
|---:|---:|
| 101 | 100.000 |
| 102 | 200.000 |

Quan hệ được xác nhận:

| Đơn | Chiến dịch | Trọng số phân bổ |
|---:|---|---:|
| 101 | A | 0,60 |
| 101 | B | 0,40 |
| 102 | B | 1,00 |

Trọng số là dữ kiện nghiệp vụ đã được chấp nhận trong ví dụ, không phải kết quả tự suy từ số chiến dịch. Mục tiêu phân bổ là gán toàn bộ giá trị mỗi đơn cho các chiến dịch, nên tổng trọng số mỗi đơn phải bằng 1.

### 4.2. Chỉ số bao phủ: giá trị các đơn có liên quan

Nếu cộng nguyên giá trị đơn cho từng chiến dịch liên quan:

| Chiến dịch | Giá trị đơn liên quan |
|---|---:|
| A | 100.000 |
| B | 300.000 |

Tổng hai hàng là 400.000, lớn hơn tổng đơn duy nhất 300.000. Đây không tự là lỗi nếu chỉ số được định nghĩa là bao phủ hoặc liên quan, vì đơn 101 nằm trong cả hai tập.

Nhưng không được gọi tổng 400.000 là tổng giá trị bán duy nhất của doanh nghiệp. Các tập chiến dịch chồng lấn; chỉ số không cộng được theo chiều đó theo cách người dùng thường kỳ vọng.

### 4.3. Chỉ số phân bổ: giá trị theo trọng số

```text
A = 100.000 × 0,60 = 60.000 VND
B = 100.000 × 0,40 + 200.000 × 1,00 = 240.000 VND
Tổng = 300.000 VND
```

Chỉ số phân bổ có thể cộng về tổng trong đúng các giả định: mỗi đơn được bao phủ đầy đủ, trọng số đúng và không có quan hệ trùng.

“Giá trị liên quan” và “giá trị phân bổ” trả lời hai câu hỏi khác nhau. Không chọn trọng số chỉ để làm tổng đẹp; cần chủ sở hữu và quy tắc có ý nghĩa.

### 4.4. Đếm cũng có nhiều nghĩa

Chiến dịch A liên quan 1 đơn, B liên quan 2 đơn. Cộng được 3 lượt liên quan, nhưng chỉ có 2 đơn duy nhất.

Nếu có khái niệm “số đơn phân bổ”, có thể dùng tổng trọng số theo một quy tắc được chấp nhận, tạo số lẻ. Không gọi số lẻ đó là số đơn thực tế. Với distinct khách hàng hoặc các chỉ số tập hợp, không mặc định lấy trọng số của từng dòng là đủ để tính đúng distinct.

## 5. Hai cách tổ chức bridge

### 5.1. Bridge trực tiếp từ fact hoặc đối tượng nghiệp vụ

```mermaid
erDiagram
    FACT_ORDER ||--o{ BRIDGE_ORDER_CAMPAIGN : related_to
    DIM_CAMPAIGN ||--o{ BRIDGE_ORDER_CAMPAIGN : campaign
```

Mỗi liên kết mang khóa đơn và chiến dịch. Cách này dễ nhìn khi quan hệ gắn riêng với từng đơn và không có nhu cầu dùng lại tập thành viên.

Ưu điểm là provenance trực tiếp. Phần cần quản lý là số liên kết, lịch sử, thay đổi trọng số và các phép join. Nếu fact có nhiều dòng/đơn, việc bridge ở mức đơn phải được sử dụng có chủ đích với grain đó.

### 5.2. Bridge thông qua nhóm thành viên

Nhiều fact có thể cùng một tổ hợp chiến dịch và trọng số. Có thể dùng khóa nhóm:

```mermaid
erDiagram
    DIM_CAMPAIGN_GROUP ||--o{ FACT_ORDER : attribution_group
    DIM_CAMPAIGN_GROUP ||--|{ BRIDGE_GROUP_CAMPAIGN : contains
    DIM_CAMPAIGN ||--o{ BRIDGE_GROUP_CAMPAIGN : member
```

Fact giữ `campaign_group_key`. Bridge có grain một dòng cho mỗi thành viên của một nhóm. Một nhóm được dùng chung chỉ khi thành viên, trọng số và các thuộc tính xác định nghĩa nhóm đều tương đương.

Ví dụ:

| Nhóm | Chiến dịch | Trọng số |
|---|---|---:|
| G1 | A | 0,60 |
| G1 | B | 0,40 |
| G2 | B | 1,00 |

Đơn 101 dùng G1, đơn 102 dùng G2.

### 5.3. Nhóm dùng chung nên có semantics ổn định

Nếu sửa G1 thành A 0,50 và B 0,50, mọi fact đang tham chiếu G1 có thể đổi phân bổ. Nếu mục tiêu là giữ attribution tại lúc đơn được công bố, nên tạo nhóm hoặc phiên bản mới thay vì sửa ngầm nhóm cũ.

Muốn báo cáo theo attribution hiện tại là một nhu cầu khác, có thể cần quan hệ hiện tại hoặc lớp diễn giải riêng. Đừng để một khóa nhóm vừa nghĩa bất biến lịch sử vừa nghĩa tập thành viên luôn thay đổi.

### 5.4. Tạo định danh nhóm

Có thể dùng nơi cấp khóa hoặc định danh xác định từ một biểu diễn chuẩn của tập thành viên. Nếu dùng hash, phải quy định thứ tự sắp, cách biểu diễn khóa, trọng số, null và phiên bản chính sách.

Hai danh sách cùng thành viên nhưng khác thứ tự không nên tự tạo hai nhóm nếu thứ tự không có nghĩa. Ngược lại, cùng thành viên nhưng trọng số khác không được gộp nếu trọng số là một phần của ngữ nghĩa nhóm.

Hash không thay kiểm tra xung đột hoặc provenance. Nó chỉ là một cơ chế nhận diện theo đầu vào đã được chuẩn hóa.

## 6. Mô hình và truy vấn phân bổ minh họa

### 6.1. Cấu trúc bridge nhóm

DDL dưới đây dùng PostgreSQL và giả định bảng dimension nhóm cùng chiến dịch đã tồn tại:

```sql
CREATE TABLE bridge_group_campaign (
    campaign_group_key BIGINT NOT NULL,
    campaign_key BIGINT NOT NULL,
    allocation_weight DECIMAL(18, 12) NOT NULL,
    PRIMARY KEY (campaign_group_key, campaign_key),
    FOREIGN KEY (campaign_group_key)
        REFERENCES dim_campaign_group(campaign_group_key),
    FOREIGN KEY (campaign_key)
        REFERENCES dim_campaign(campaign_key),
    CHECK (allocation_weight >= 0 AND allocation_weight <= 1)
);
```

Ràng buộc trên từng dòng không bảo đảm tổng trọng số nhóm bằng 1 hoặc nhóm có ít nhất một thành viên. Cần kiểm tra ở cấp nhóm và kiểm tra các nhóm được fact sử dụng.

Ví dụ phát hiện nhóm sai tổng:

```sql
SELECT
    campaign_group_key,
    SUM(allocation_weight) AS total_weight
FROM bridge_group_campaign
GROUP BY campaign_group_key
HAVING SUM(allocation_weight) <> 1;
```

Với kiểu thập phân, ví dụ yêu cầu tổng chính xác 1 theo quy tắc làm tròn đã thiết kế. Nếu một tỷ lệ không thể biểu diễn hữu hạn ở độ chính xác chọn, cần phân bổ phần dư có chủ đích hoặc định nghĩa sai số chấp nhận có căn cứ. Không tùy tiện thêm dung sai lớn để bỏ qua nhóm thiếu thành viên.

### 6.2. Truy vấn giá trị phân bổ

```sql
SELECT
    c.campaign_name,
    SUM(f.order_amount_vnd * b.allocation_weight)
        AS allocated_order_amount_vnd
FROM fact_order AS f
JOIN bridge_group_campaign AS b
    ON b.campaign_group_key = f.campaign_group_key
JOIN dim_campaign AS c
    ON c.campaign_key = b.campaign_key
GROUP BY c.campaign_name;
```

Cần kiểm tra dimension chiến dịch duy nhất theo khóa. Kết quả ví dụ là A 60.000 và B 240.000 VND. Việc hiển thị hoặc làm tròn tiền phân bổ cần có quy tắc; làm tròn mỗi dòng và làm tròn sau tổng có thể khác nhau.

### 6.3. Fact chi tiết hơn quan hệ bridge

Nếu fact là dòng hàng nhưng attribution áp dụng toàn đơn, có thể nhân cùng trọng số đơn với giá trị từng dòng rồi tổng hợp, nếu đó là quy tắc được chấp nhận và mọi dòng dùng cùng tập phân bổ.

Nếu attribution phụ thuộc sản phẩm hoặc dòng, bridge mức đơn không đủ. Cần grain quan hệ chi tiết hơn hoặc mô hình riêng. Không tự dùng trọng số đơn cho mọi chỉ số chỉ vì join được.

### 6.4. Thành viên chưa xác định hoặc không có attribution

Nếu một đơn không có thành viên, inner join có thể làm mất toàn bộ giá trị. Cần quyết định “không áp dụng”, “chưa xác định” và “thiếu dữ liệu quan hệ” khác nhau thế nào.

Nếu yêu cầu phân bổ toàn bộ, có thể có nhóm hoặc thành viên “chưa phân bổ” với trọng số phù hợp. Nó phải được thiết kế và theo dõi, không dùng để che lỗi nguồn. Một nhóm không có dòng bridge không tự tương đương một nhóm có trọng số bằng 0.

## 7. Dimension phân cấp: chọn mô hình theo cấu trúc

### 7.1. Phân cấp cố định và chặt

Nếu tổ chức luôn có các mức cửa hàng → vùng → quốc gia, có thể giữ các thuộc tính cấp trong một dimension phẳng hoặc tách bằng snowflake.

Cần xác nhận mỗi thành viên chỉ có một cha tại thời điểm xét. Nếu cửa hàng đồng thời thuộc nhiều nhóm quản lý, cấu trúc đã khác một cây nhiều-một đơn giản.

### 7.2. Parent–child

Với độ sâu thay đổi, một bảng node có thể chứa:

```text
node_key
node_name
parent_node_key
node_type
```

Mỗi dòng là một node; `parent_node_key` tham chiếu node cha. Cách này linh hoạt với số mức, nhưng truy vấn nhiều cấp cần duyệt đệ quy hoặc một lớp chuẩn bị sẵn.

Phải kiểm tra không có chu trình, node cha tồn tại và quy tắc số gốc. `parent_node_key` null có thể biểu diễn node gốc theo hợp đồng; không nên dùng nó đồng thời cho “mất cha do lỗi” mà không có trạng thái phân biệt.

### 7.3. Phân cấp không đều — ragged hierarchy

Một cửa hàng có thể trực tiếp thuộc công ty trong khi cửa hàng khác đi qua vùng. Không nên chèn một node giả như một vùng có thật chỉ để sơ đồ đủ số tầng, trừ khi có quy ước đại diện rõ.

Nếu báo cáo theo cấp vùng, các cửa hàng không có cấp đó cần được xử lý theo chính sách: nhóm không áp dụng, nhóm chưa xác định hoặc một cách trình bày khác. Lọc một cấp có thể làm mất chúng nếu người dùng không biết cấu trúc ragged.

## 8. Closure table hỗ trợ truy vấn nhiều cấp

### 8.1. Grain của closure

Closure table có thể giữ:

```text
ancestor_key
 descendant_key
 depth
```

Trong một cây nghiêm ngặt, một dòng đại diện cho một cặp tổ tiên–hậu duệ, `depth` là số cạnh giữa chúng. Thường có dòng mỗi node với chính nó ở độ sâu 0 để truy vấn bao gồm bản thân một cách nhất quán.

Ví dụ cây:

```mermaid
flowchart TD
    A[1: All Company] --> B[10: North]
    B --> C[11: Store A]
    A --> D[20: Store B]
```

Các cặp quan trọng:

| Tổ tiên | Hậu duệ | Độ sâu |
|---:|---:|---:|
| 1 | 1 | 0 |
| 1 | 10 | 1 |
| 1 | 11 | 2 |
| 1 | 20 | 1 |
| 10 | 10 | 0 |
| 10 | 11 | 1 |
| 11 | 11 | 0 |
| 20 | 20 | 0 |

### 8.2. Tổng hợp dưới một node đã chọn

Giả sử fact bán tại Store A có 100.000 VND, Store B có 200.000 VND. Dimension cửa hàng gắn Store A với node 11, Store B với node 20.

```sql
SELECT
    SUM(f.net_amount_vnd) AS net_amount_vnd
FROM fact_sales AS f
JOIN dim_store AS s
    ON s.store_key = f.store_key
JOIN org_closure AS c
    ON c.descendant_key = s.org_node_key
WHERE c.ancestor_key = :selected_ancestor_key;
```

Chọn node 1 được 300.000 VND; chọn node 10 được 100.000. `:selected_ancestor_key` là ký hiệu tham số minh họa, cách truyền cụ thể tùy công cụ.

Đọc dưới một tổ tiên đã xác định khác việc nhóm theo mọi tổ tiên rồi cộng mọi hàng kết quả. Một fact xuất hiện ở cửa hàng, vùng và công ty là đúng để tính từng cấp, nhưng cộng các cấp với nhau sẽ lặp cùng giá trị.

### 8.3. Closure chuyển một phần công việc sang lúc xây dựng

Closure giúp truy vấn quan hệ nhiều cấp thuận tiện hơn, nhưng thêm dữ liệu dẫn xuất và trách nhiệm làm mới. Khi một node chuyển cha, nhiều cặp tổ tiên–hậu duệ có thể thay đổi.

Cần kiểm tra closure khớp cấu trúc nguồn, có đủ dòng self nếu quy ước yêu cầu và không có cặp trùng. Số dòng có thể tăng mạnh theo độ sâu và hình dạng cây; không mặc định closure luôn nhỏ hoặc luôn tốt hơn truy vấn đệ quy.

### 8.4. Chu trình không được âm thầm bỏ qua

Nếu A là cha của B và B lại là tổ tiên của A, duyệt đệ quy có thể không kết thúc hoặc cho kết quả vô nghĩa. Cần phát hiện và xử lý chu trình trước công bố.

Một truy vấn tránh lặp bằng cách bỏ node đã gặp có thể ngăn chạy vô hạn, nhưng không chứng minh phân cấp hợp lệ. Không báo xây closure thành công nếu đã âm thầm cắt một chu trình lỗi.

## 9. Nhiều cha và nhiều đường đi

Một cấu trúc có nhiều cha là đồ thị, không còn cây nghiêm ngặt. Một hậu duệ có thể đi tới cùng tổ tiên qua nhiều đường. Nếu closure lưu mọi đường rồi join fact, một fact có thể bị tính nhiều lần ngay cả khi chỉ chọn một tổ tiên.

Phải xác định câu hỏi:

- Cần biết một node có thuộc phạm vi tổ tiên hay không? Có thể cần quan hệ cặp duy nhất hoặc phép tồn tại.
- Cần phân tích từng đường? Grain phải giữ định danh đường và chỉ số không được hiểu là tổng duy nhất.
- Cần phân bổ qua nhiều cha? Phải có trọng số hoặc quy tắc được chấp nhận.

Ngay cả khi loại được đường trùng về cùng tổ tiên, các nhánh anh em vẫn có thể cùng chứa một hậu duệ. Tổng các nhánh không nhất thiết bằng tổng duy nhất ở gốc. Đây là vấn đề tập chồng lấn, không chỉ lỗi kỹ thuật ở closure.

Không đưa một cấu trúc nhiều cha vào cột `parent_node_key` duy nhất rồi chọn một cha tùy ý. Nếu nghiệp vụ có cha chủ đạo, quy tắc chủ đạo cần được công bố; các quan hệ khác có thể vẫn cần được giữ riêng.

## 10. Hiệu lực và phiên bản của quan hệ

### 10.1. Quan hệ thay đổi theo thời gian

Cửa hàng chuyển vùng, sản phẩm chuyển nhóm, attribution đơn được sửa. Cần quyết định báo cáo dùng quan hệ hiện tại hay quan hệ có hiệu lực tại lúc fact.

Với lịch sử, có thể dùng:

- Khoảng hiệu lực của cạnh hoặc quan hệ trực tiếp.
- Snapshot phân cấp theo kỳ.
- Phiên bản nhóm thành viên bất biến được fact tham chiếu.
- Closure theo phiên bản hoặc hiệu lực, nếu cần truy vấn lịch sử.

Các cách có chi phí và ngữ nghĩa khác nhau. Closure hiện tại không tự trả lời “cấu trúc tổ chức tại ngày bán năm trước”.

### 10.2. Chọn thời gian đúng khi join

Nếu quan hệ dùng khoảng `[valid_from, valid_to)`, fact phải được nối theo thời điểm nghiệp vụ đã chọn. Không dùng thời điểm nhận làm hiệu lực nếu yêu cầu là quan hệ có hiệu lực tại lúc bán.

Một chỉnh sửa hồi tố có thể làm thay đổi nhóm hoặc đường phân cấp của fact cũ. Cần xác định phạm vi trước/sau, các tổng hợp và báo cáo bị ảnh hưởng. Lineage giúp tìm phụ thuộc, nhưng cần thêm logic phạm vi thời gian.

### 10.3. Nhóm dùng chung và lịch sử dimension

Nếu `campaign_key` hoặc node key nhận diện phiên bản dimension, nhóm và closure phải dùng các phiên bản phù hợp. Nếu dùng định danh thực thể ổn định, lớp truy vấn cần chọn thuộc tính hiện tại hoặc lịch sử theo quy tắc khác.

Không trộn khóa thực thể và khóa phiên bản mà không nói rõ. Một tập khóa có cùng số lượng thành viên vẫn có thể mang ngữ nghĩa lịch sử khác khi thuộc tính hoặc chính sách attribution đổi.

## 11. Hai bridge độc lập có thể nhân lẫn nhau

Một đơn có 2 chiến dịch và 3 nhãn sản phẩm. Join đồng thời cả hai quan hệ tạo tới 6 cặp chiến dịch–nhãn cho đơn đó.

Nếu câu hỏi cần hai báo cáo riêng, tổng hợp từng quan hệ độc lập. Nếu cần kết hợp chiến dịch và nhãn, phải xác định ý nghĩa của cặp và quy tắc phân bổ chung.

Nhân trọng số của hai bridge không tự đúng chỉ vì tổng mỗi bridge bằng 1. Nó áp một giả định phân bổ kết hợp mà nghiệp vụ có thể không chấp nhận. Nếu có dữ liệu quan hệ chung trực tiếp, cần dùng hoặc đánh giá nó thay vì tự giả định độc lập.

Các kỹ thuật SQL như `DISTINCT` hoặc chọn một dòng không thay quyết định này. Chúng có thể làm tổng trông nhỏ hơn nhưng mất quan hệ hoặc giữ kết quả tùy ý.

## 12. Kiểm tra và vận hành

| Đối tượng | Kiểm tra cần cân nhắc |
|---|---|
| Bridge trực tiếp | Grain quan hệ duy nhất, đủ namespace, khóa thành viên hợp lệ |
| Bridge nhóm | Thành viên không trùng, nhóm không rỗng khi được dùng, semantics nhóm ổn định |
| Trọng số | Miền hợp lệ, tổng theo chính sách, quy tắc làm tròn và phần chưa phân bổ |
| Fact liên quan | Không mất fact ngoài chính sách; so tổng phân bổ với tổng gốc khi yêu cầu |
| Parent–child | Cha tồn tại, không tự làm cha, không chu trình, số gốc đúng mô hình |
| Closure | Cặp duy nhất theo grain, độ sâu đúng, self đầy đủ theo quy ước, khớp cạnh nguồn |
| Thời gian | Khoảng hợp lệ, không chồng lấn trái chính sách, đúng phiên bản tại thời điểm fact |
| Nhiều đường | Không nhân theo số đường nếu chỉ cần quan hệ tồn tại |
| Thử lại | Không tạo thành viên, nhóm hoặc cặp closure trùng |
| Thay đổi | Phạm vi fact và tổng hợp ảnh hưởng được tính lại, có dấu vết phiên bản |

Trong dbt, mô hình và kiểm tra có thể quản lý bridge, dimension và tổng hợp. Trong Spark, bước chuẩn hóa mảng, xây nhóm hoặc duyệt đồ thị cần kiểm soát skew, kích thước và số lần nhân dòng. Trên lakehouse hoặc warehouse, công bố nhiều bảng liên quan cần cơ chế nhất quán phù hợp phạm vi giao dịch của nền tảng.

DataOps nên giữ phiên bản chính sách attribution, cấu trúc phân cấp, mã và bằng chứng kiểm tra. Theo dõi số thành viên mỗi nhóm, độ sâu, số node không có cha hợp lệ, tỷ lệ chưa phân bổ và chênh tổng giúp phát hiện nguồn thay đổi.

## 13. Bài tập thực hành

### 13.1. Đề bài

Xét hai tình huống độc lập.

**A — Attribution.** Dùng hai đơn và trọng số ở phần 4: đơn 101 giá trị 100.000 VND, A/B có trọng số 0,60/0,40; đơn 102 giá trị 200.000 VND, chỉ B trọng số 1. Một báo cáo cần cả số đơn liên quan và giá trị phân bổ theo chiến dịch.

**B — Phân cấp.** Dùng cây ở phần 8: All Company → North → Store A và All Company → Store B. Fact Store A có 100.000 VND, Store B có 200.000 VND. Closure chứa các dòng self và tổ tiên như bảng đã cho.

Hãy:

1. Viết grain bridge phù hợp cho A và tính hai chỉ số theo chiến dịch.
2. Giải thích vì sao tổng số đơn liên quan là 3 nhưng số đơn duy nhất là 2.
3. Nếu đơn 101 thiếu dòng B trong bridge mà trọng số A vẫn 0,60, kiểm tra nào phải phát hiện?
4. Với B, tổng dưới node All Company và North là bao nhiêu?
5. Vì sao không cộng tất cả kết quả ở mọi cấp để gọi là tổng công ty?
6. Nếu Store B chuyển vào North từ một ngày hiệu lực, cần làm rõ và cập nhật gì để báo cáo hiện tại và quá khứ đúng?
7. Nêu một rủi ro khi nối đồng thời bridge chiến dịch và một bridge nhãn độc lập.

### 13.2. Phần tự đối chiếu

**Câu 1:** Bridge trực tiếp có grain một quan hệ đơn–chiến dịch trong phạm vi nguồn và phiên bản quy định. Số đơn liên quan: A là 1, B là 2. Giá trị phân bổ: A 60.000 VND, B 240.000 VND. Nếu dùng nhóm, G1 gồm A/B 0,60/0,40, G2 gồm B 1,00; fact tham chiếu nhóm tương ứng.

**Câu 2:** Đơn 101 thuộc cả hai tập, nên số lượt liên quan theo chiến dịch cộng lại không phải distinct của hợp hai tập. Cần chỉ số distinct toàn phạm vi nếu câu hỏi là số đơn duy nhất, không cộng các số distinct của từng nhóm chồng lấn.

**Câu 3:** Tổng trọng số theo đơn hoặc nhóm chỉ còn 0,60, không đạt quy tắc phân bổ toàn bộ bằng 1. Đối soát giá trị phân bổ với fact cũng thấy thiếu. Không tự chuẩn hóa A từ 0,60 lên 1 nếu chưa biết B thiếu do lỗi hay chính sách attribution đã đổi.

**Câu 4:** All Company là 300.000, North là 100.000 VND.

**Câu 5:** Store A được tính ở node cửa hàng, North và All Company; Store B ở node cửa hàng và All Company. Các cấp là những góc tổng hợp của cùng fact. Cộng toàn bộ cấp sẽ lặp giá trị, không phải tổng duy nhất.

**Câu 6:** Xác định báo cáo dùng phân cấp hiện tại hay tại lúc bán; giữ hiệu lực cạnh hoặc phiên bản phù hợp; cập nhật closure tương ứng; tính lại các tổng hợp bị ảnh hưởng và kiểm tra không tạo chu trình/cặp trùng. Nếu cần biết kết quả đã công bố trước thay đổi, cần provenance hoặc phiên bản công bố phù hợp.

**Câu 7:** Hai tập thành viên có thể tạo tích các cặp và nhân chỉ số. Nếu muốn phân bổ kết hợp, cần mô hình attribution có nghĩa; không tự lấy tích trọng số chỉ vì mỗi tập riêng có tổng bằng 1.

## 14. Câu hỏi tự kiểm tra

- Khi nào quan hệ nhiều giá trị cần bridge thay vì chọn một thành viên chủ đạo?
- Một nhóm thành viên dùng chung có thể bị thay đổi an toàn trong những điều kiện nào?
- Tại sao quan hệ có tổng trọng số bằng 1 vẫn có thể sai nếu thiếu một phần fact?
- Phân cấp ragged khác một cây có số mức cố định như thế nào khi báo cáo theo cấp?
- Một closure có cặp tổ tiên–hậu duệ duy nhất đã đủ giải quyết mọi trường hợp cộng trùng trong đồ thị nhiều cha chưa?
- Cần giữ những metadata nào để giải thích attribution và phân cấp được dùng cho một lần báo cáo cũ?

Bridge và mô hình phân cấp giúp kho dữ liệu biểu diễn các quan hệ thực tế thay vì ép chúng thành một khóa đơn. Thiết kế đáng tin cần công bố grain, thời gian, tập thành viên và quy tắc tổng hợp; khi đó người dùng mới phân biệt được liên quan, phân bổ và tổng duy nhất, còn nhóm vận hành có thể kiểm tra và sửa thay đổi có kiểm soát.
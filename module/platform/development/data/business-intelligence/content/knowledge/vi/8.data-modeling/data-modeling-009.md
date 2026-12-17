# Mô hình hóa phân cấp, vai trò ngày và nhiều đơn vị tiền tệ

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, số liệu được dùng để ra quyết định phải nhất quán khi người dùng **đi từ tổng quan xuống chi tiết**, **đổi loại ngày dùng để lọc** hoặc **xem doanh thu bằng các đơn vị tiền tệ khác nhau**. Cùng một bảng giao dịch có thể phục vụ ba yêu cầu đó, nhưng nếu mô hình quan hệ và quy tắc tổng hợp không rõ, báo cáo dễ nhân đôi doanh thu, bỏ sót đơn hàng hoặc cộng lẫn các đồng tiền.

Bài học thuộc chủ đề **Mô hình dữ liệu**, tập trung vào ba tình huống thường gặp khi xây hệ thống báo cáo với Excel, Power BI, Tableau và Looker:

1. **Phân cấp (hierarchy):** Ví dụ miền → thành phố → cửa hàng, nhóm ngành → nhóm sản phẩm → SKU, hoặc phòng ban → nhóm → nhân viên.
2. **Vai trò ngày (role-playing date dimensions):** Một giao dịch có ngày đặt, ngày xác nhận, ngày giao, ngày thanh toán và ngày ghi nhận doanh thu; mỗi mốc phục vụ một câu hỏi khác nhau.
3. **Nhiều đơn vị tiền tệ (multi-currency):** Giao dịch có thể là VND, USD hoặc loại tiền khác; phép cộng và quy đổi cần quy định rõ tỷ giá và kỳ áp dụng.

Sau bài này, bạn có thể:

- Xác định **grain** (mỗi dòng dữ liệu là gì), khóa và quan hệ trước khi xây phân cấp.
- Chọn giữa phân cấp cố định, phân cấp cha–con và bảng cầu nối khi cấu trúc tổ chức phức tạp.
- Dùng một bảng ngày theo nhiều vai trò mà không vô tình áp đồng thời hai điều kiện ngày.
- Thiết kế fact giao dịch và bảng tỷ giá cho báo cáo tiền gốc và tiền quy đổi.
- Kiểm tra **tổng theo cấp, tổng theo vai trò ngày và tổng theo tiền tệ** bằng ví dụ có thể đối soát.
- Nhận ra những tình huống cần lịch sử tổ chức, ngày hiệu lực và chính sách tài chính được phê duyệt.

> **Phạm vi ví dụ:** Dữ liệu đơn hàng, cơ cấu cửa hàng, tỷ giá và lịch tài chính trong bài đều là **giả định để học**, không phải số liệu thực tế, tỷ giá thị trường hay chính sách kế toán của một tổ chức.

## 1. Bắt đầu từ grain và câu hỏi nghiệp vụ

Giả sử giám đốc kinh doanh đặt ba câu hỏi:

- “Doanh số xác nhận theo miền, thành phố và cửa hàng là bao nhiêu?”
- “Có bao nhiêu đơn được **xác nhận trong tháng** và bao nhiêu đơn được **giao trong tháng**?”
- “Doanh số gốc theo USD/VND là bao nhiêu, còn tổng quy đổi VND theo chính sách quản trị là bao nhiêu?”

Trước khi tạo biểu đồ, cần xác định **đơn vị quan sát** của dữ liệu.

Nếu bảng **fact_orders** có **một dòng trên một đơn**, khóa tự nhiên có thể là **order_id**. Nếu chuyển sang bảng **fact_order_lines** có một dòng trên một mặt hàng trong đơn, mỗi order_id có thể xuất hiện nhiều lần; việc COUNT(order_id) không còn cho số đơn duy nhất. Nếu bảng lưu **sự kiện thay đổi trạng thái**, một đơn còn có nhiều sự kiện xác nhận, giao, hoàn.

| Câu hỏi | Grain thích hợp | Phép đo cần thận trọng |
|---|---|---|
| Giá trị đơn theo cửa hàng | Một đơn hoặc một dòng hàng theo quy ước | SUM số tiền đúng cấp; tránh JOIN nhân dòng |
| Số đơn được xác nhận | Một đơn đã xác nhận | COUNT DISTINCT order_id khi dữ liệu nhiều dòng/đơn |
| Số đơn giao thành công | Một đơn có thời điểm giao hợp lệ | Lọc và đếm theo ngày giao; xác định phạm vi đơn |
| Chi tiết sản phẩm | Một dòng sản phẩm trong đơn | SUM doanh số dòng hàng, không SUM tiền toàn đơn trên mỗi dòng |
| Tổng tiền VND từ nhiều đồng tiền | Một giao dịch đủ tỷ giá | Quy đổi theo quy tắc trước khi cộng các đồng tiền |

**Nguyên tắc:** Mọi quan hệ giữa fact và dimension phải bảo đảm **một bản ghi fact không vô tình ghép với nhiều dimension cùng vai trò**, trừ khi mô hình có bảng cầu nối và quy tắc phân bổ được thiết kế rõ.

## 2. Star schema và vị trí của ba bài toán

**Mô hình sao (star schema)** tổ chức các bảng sự kiện (**fact**) chứa phép đo và khóa ngoại, nối tới các bảng chiều (**dimension**) diễn giải ai, cái gì, ở đâu, khi nào và theo quy ước nào.

~~~mermaid
flowchart LR
    DO["DimOrderDate (vai trò xác nhận)"] --> F["FactOrders"]
    DS["DimShipDate (vai trò giao)"] --> F
    ST["DimStore: cửa hàng → thành phố → miền"] --> F
    CU["DimCurrency: mã tiền gốc"] --> F
    FX["DimFxRate: tỷ giá đã áp dụng"] --> F
    F --> K["KPI & báo cáo BI"]
~~~

Đây là sơ đồ khái niệm. Trong triển khai, **DimOrderDate** và **DimShipDate** có thể là **hai vai trò của cùng một bảng ngày logic**. Tỷ giá có thể được xử lý trong ETL để ghi vào fact, thay vì tạo quan hệ trực tiếp gây nhiều dòng.

### Thành phần gợi ý

| Bảng | Grain | Khóa / trường quan trọng |
|---|---|---|
| **fact_orders** | Một dòng/đơn hợp lệ | order_id, store_key, confirmed_date_key, shipped_date_key, original_amount, currency_code, reporting_amount_vnd |
| **dim_store** | Một dòng/cửa hàng hoặc một phiên bản cửa hàng | store_key, store_id, city, region, effective_from/to nếu lưu lịch sử |
| **dim_date** | Một dòng/ngày | date_key, calendar_date, calendar_year, fiscal_year, fiscal_period |
| **dim_currency** | Một dòng/mã tiền | currency_code, tên, định dạng hiển thị, đặc tính cần thiết |
| **fx_rate** | Một dòng/tổ hợp ngày hiệu lực, cặp tiền, loại tỷ giá, phiên bản | rate_date, from_currency, to_currency, rate_type, rate, version |

**Không mặc định** rằng mỗi quan hệ đều một–nhiều đúng chiều. Phải kiểm tra tính duy nhất khóa phía dimension và đường truyền bộ lọc, đặc biệt khi có phân cấp nhiều cha hoặc nhiều ngày.

## 3. Mô hình hóa phân cấp cố định

### 3.1. Phân cấp cân bằng theo các mức cố định

Ví dụ một doanh nghiệp bán lẻ quản lý:

**Miền → Thành phố → Cửa hàng**

| store_id | store_name | city_id | city_name | region_id | region_name |
|---|---|---|---|---|---|
| HN01 | Hà Nội 01 | HN | Hà Nội | NORTH | Miền Bắc |
| HN02 | Hà Nội 02 | HN | Hà Nội | NORTH | Miền Bắc |
| SG01 | Sài Gòn 01 | HCM | TP. Hồ Chí Minh | SOUTH | Miền Nam |
| SG02 | Sài Gòn 02 | HCM | TP. Hồ Chí Minh | SOUTH | Miền Nam |

Trong mô hình đơn giản, có thể đặt các thuộc tính **region_id, region_name, city_id, city_name, store_id, store_name** ngay trong **dim_store**. Người dùng drill-down từ miền → thành phố → cửa hàng bằng các trường được tổ chức theo thứ tự.

Ưu điểm:

- Dễ hiểu, dễ lập báo cáo.
- Mỗi fact có một **store_key** và thông qua đó thuộc một nhánh phân cấp.
- Tổng tiền theo cửa hàng có thể cuộn lên thành phố rồi miền mà không cần JOIN nhiều bảng.

Điều kiện cần kiểm tra:

1. **store_id** xác định được đúng một cửa hàng trong cùng phạm vi hiệu lực.
2. Một cửa hàng có **một thành phố và một miền** ở mỗi thời điểm theo quy ước đã chọn.
3. Tên miền/thành phố không được dùng thay khóa nếu có trùng tên hoặc đổi tên.
4. Khi cuộn cấp, tính từ **dòng fact**, không cộng những tổng đã được trình bày ở nhiều cấp.

**Ví dụ lỗi:** Bảng báo cáo có dòng tổng “Miền Bắc” và các dòng HN01, HN02. Nếu SUM toàn bộ cả dòng tổng miền lẫn dòng cửa hàng thì doanh số Bắc bị tính hai lần.

### 3.2. Phân cấp theo nhiều chiều khác nhau

Sản phẩm có thể vừa thuộc:

- **Danh mục bán hàng:** ngành → nhóm → SKU.
- **Thương hiệu:** thương hiệu → dòng → SKU.
- **Nhà cung cấp:** nhà cung cấp → nhóm cung ứng → SKU.

Không nên gộp tất cả vào một “cây” nếu các loại quan hệ có quy tắc khác nhau. Có thể thiết lập **các phân cấp riêng** trên dim_product hoặc tách thành những dimension phù hợp. Với quan hệ nhiều–nhiều như **một sản phẩm thuộc nhiều chiến dịch**, cần bảng cầu nối và quy tắc tổng hợp riêng.

## 4. Phân cấp cha–con khi số tầng không cố định

Một sơ đồ tổ chức có thể có trưởng khối → giám đốc vùng → quản lý cụm → cửa hàng, nhưng không phải nơi nào cũng đủ cả bốn tầng. Đây là dạng **phân cấp không đồng đều (ragged hierarchy)**.

Có ba cách biểu diễn thường gặp:

| Cách | Ví dụ | Phù hợp khi |
|---|---|---|
| **Các cột cấp cố định** | level_1, level_2, level_3 | Số cấp ít và tương đối ổn định |
| **Cha–con (adjacency list)** | node_id, parent_node_id | Số cấp linh hoạt, cần lưu cấu trúc gốc |
| **Bảng cầu nối tổ tiên–hậu duệ (closure/bridge)** | ancestor_id, descendant_id, depth | Cần truy vấn mọi cấp và cuộn tổng có kiểm soát |

Ví dụ bảng cha–con:

| node_id | parent_node_id | node_type |
|---|---|---|
| COMPANY | NULL | Company |
| NORTH | COMPANY | Region |
| HN | NORTH | City |
| HN01 | HN | Store |
| HN02 | HN | Store |
| SOUTH | COMPANY | Region |
| HCM | SOUTH | City |
| SG01 | HCM | Store |
| SG02 | HCM | Store |

Quy tắc cần có:

- Mỗi **node_id** là duy nhất trong phiên bản phân cấp.
- node_id không thể làm cha của chính nó; **không có chu trình** A → B → A.
- Nút con phải tham chiếu cha tồn tại, trừ nút gốc có parent NULL.
- Cần xác định xử lý các nhánh thiếu tầng, cấp ẩn hoặc node ngừng hoạt động.
- Với cây một cha, mỗi node có đúng một parent tại một thời điểm; nếu có **nhiều cha**, đây không còn là cây đơn giản.

### 4.1. Bảng cầu nối tổ tiên–hậu duệ

Một bảng cầu nối có thể lưu:

| ancestor_id | descendant_id | depth |
|---|---|---:|
| NORTH | HN | 1 |
| NORTH | HN01 | 2 |
| NORTH | HN02 | 2 |
| HN | HN01 | 1 |
| HN | HN02 | 1 |
| HN01 | HN01 | 0 |

Khi lọc **ancestor_id = NORTH** và chỉ lấy **descendant là cửa hàng lá**, doanh số các cửa hàng HN01/HN02 được cộng một lần mỗi cửa hàng.

**Rủi ro:** Nếu phép JOIN kéo cả HN, HN01, HN02 và các cấp khác vào cùng tập tổng, hoặc một cửa hàng có nhiều đường đi dẫn tới cùng ancestor, có thể nhân đôi fact. Cần kiểm tra **một descendant–ancestor thuộc cấp mong muốn chỉ được xuất hiện một lần** tại phiên bản và thời điểm báo cáo.

Nếu một cửa hàng được báo cáo đồng thời dưới **hai đơn vị phụ trách** vì quan hệ nhiều–nhiều, phải quyết định:

- Báo cáo theo từng nhánh có thể **cố ý đếm lặp** khi người dùng hiểu các nhánh chồng lấn; khi đó không được cộng tổng các nhánh.
- Hoặc dùng **trọng số phân bổ** (ví dụ 60%/40%) được nghiệp vụ phê duyệt nếu cần tổng không đếm lặp.

Không tự gán trọng số chia đều nếu thiếu quyết định của chủ sở hữu chỉ số.

## 5. Lịch sử phân cấp: báo cáo theo cơ cấu cũ hay mới?

Cơ cấu tổ chức có thể thay đổi theo thời gian: cửa hàng chuyển vùng quản lý, sản phẩm đổi ngành, phòng ban sáp nhập. Một giao dịch tháng trước có thể thuộc vùng A **tại thời điểm giao dịch** nhưng thuộc vùng B **theo cơ cấu hiện tại**.

Hai góc nhìn khác nhau:

- **As-was / historical:** Xem kết quả theo cơ cấu **có hiệu lực lúc giao dịch xảy ra**.
- **As-is / current:** Xem lại lịch sử theo cơ cấu **hiện tại** để đánh giá đội ngũ đang quản lý.

Cần ghi tên góc nhìn trên báo cáo; không để người dùng tự giả định.

### 5.1. Slowly Changing Dimension Type 2 (SCD2)

Với lịch sử thay đổi thuộc tính, một cách là tạo nhiều phiên bản trong **dim_store**:

| store_key | store_id | manager_area | effective_from | effective_to_exclusive | is_current |
|---:|---|---|---|---|---|
| 101 | HN02 | AREA_A | 2026-01-01 | 2027-05-01 | false |
| 205 | HN02 | AREA_B | 2027-05-01 | 9999-12-31 | true |

**store_id** là khóa nghiệp vụ; **store_key** là khóa thay thế của từng phiên bản. Khi tạo fact cho giao dịch ngày 15/04/2027, nối tới **store_key = 101**; giao dịch ngày 15/05/2027 nối tới **205**, nếu quy tắc cho phép và dữ liệu được cấp đầy đủ.

Điều kiện cốt lõi:

~~~text
effective_from <= business_date < effective_to_exclusive
~~~

Mỗi cặp **store_id + business_date** phải tìm ra **đúng một phiên bản hợp lệ**. Hai khoảng hiệu lực chồng nhau sẽ nhân dòng; thiếu khoảng hiệu lực sẽ tạo fact mồ côi hoặc rơi vào nhóm chưa phân loại.

### 5.2. Chọn ngày làm hiệu lực

“Cơ cấu tại thời điểm giao dịch” phải nói rõ ngày nào: ngày đặt đơn, ngày xác nhận, ngày giao hay ngày ghi nhận? Ví dụ theo doanh số xác nhận, có thể dùng ngày xác nhận; báo cáo vận hành giao hàng có thể dùng cơ cấu tại ngày giao.

Khi cần **as-is**, có thể dùng bảng ánh xạ store_id → cơ cấu hiện tại riêng hoặc mô hình được kiểm soát. Không tùy tiện thay mọi store_key lịch sử bằng key hiện tại, vì sẽ đánh mất khả năng tái hiện số cũ.

### 5.3. Kiểm tra phân cấp qua thời gian

Nên kiểm tra:

1. Không có hai phiên bản SCD2 trùng hiệu lực cho cùng store_id.
2. Mọi fact tìm được đúng một phiên bản dimension ở ngày được quy định.
3. Tổng toàn doanh nghiệp **không đổi** khi chỉ thay cách phân bổ giữa các vùng, nếu tập giao dịch và KPI vẫn như nhau.
4. Có thể giải thích vì sao số vùng theo **as-is** khác **as-was**.
5. Các bảng cầu nối có ngày hiệu lực phải dùng cùng lựa chọn thời điểm với fact.

## 6. Vai trò ngày: một fact có nhiều mốc thời gian

Một đơn hàng có thể có:

| Trường | Ý nghĩa | Câu hỏi thường dùng |
|---|---|---|
| created_date_key | Ngày tạo | Hôm nay có bao nhiêu đơn mới? |
| confirmed_date_key | Ngày xác nhận | Giá trị đơn xác nhận ngày này? |
| paid_date_key | Ngày thanh toán | Bao nhiêu đơn đã thanh toán? |
| shipped_date_key | Ngày xuất/giao vận | Hôm nay có bao nhiêu đơn xuất kho? |
| delivered_date_key | Ngày giao thành công | Đơn nào đã giao? |
| recognized_date_key | Ngày ghi nhận doanh thu theo chính sách | Doanh thu thuộc kỳ kế toán nào? |

Cần phân biệt **ngày** và **timestamp**: date_key dùng để nhóm theo ngày; timestamp gốc giúp tính thời lượng và xử lý ranh giới múi giờ.

**Role-playing dimension** nghĩa là cùng một tập thuộc tính ngày (năm, quý, tháng, tuần, kỳ tài chính) được dùng với nhiều **vai trò nghiệp vụ** khác nhau. Đây không phải phép nhân dữ liệu; đó là nhiều quan hệ với bảng ngày.

### 6.1. Hai cách mô hình thông dụng

**Cách A — Một bảng DimDate, nhiều quan hệ:**

- Quan hệ mặc định: DimDate[date_key] → FactOrders[confirmed_date_key].
- Quan hệ cho ngày giao: DimDate[date_key] → FactOrders[shipped_date_key].
- Trong công cụ cho phép, một quan hệ có thể hoạt động mặc định và quan hệ còn lại được kích hoạt trong phép đo cụ thể.

Ưu điểm: Một bảng lịch gốc và trải nghiệm chọn ngày đơn giản cho KPI mặc định. Nhược điểm: Phải thiết kế rõ measure nào dùng vai trò nào; có công cụ hạn chế quan hệ đồng thời hoặc việc áp dụng lọc, phân quyền theo vai trò.

**Cách B — Nhiều bảng ngày theo vai trò:**

- **DimConfirmedDate** và **DimShippedDate** là hai bản sao logic của lịch chuẩn.
- Mỗi bảng nối với một khóa ngày tương ứng trong fact.
- Người dùng có thể lọc ngày xác nhận và ngày giao **độc lập**, nếu đó là yêu cầu phân tích.

Ưu điểm: Tên bộ lọc rõ nghĩa, dễ trình bày đồng thời hai vai trò. Nhược điểm: Nhiều bảng và cần giải thích rõ khi áp dụng cả hai bộ lọc.

**Không chọn cách chỉ dựa vào số lượng bảng.** Hãy xác định người dùng cần câu hỏi nào, quan hệ nào phải hoạt động và bộ lọc nào có thể đồng thời áp dụng.

### 6.2. Khi áp cả hai bộ lọc ngày

Giả sử người dùng chọn:

- **Ngày xác nhận = 01/04**.
- **Ngày giao = 02/04**.

Nếu hai bộ lọc cùng tác động lên một bảng fact, tập dữ liệu thường là **giao của hai điều kiện**: những đơn được xác nhận ngày 01/04 **và** được giao ngày 02/04. Đây không phải “số xác nhận cộng số giao”.

Trường hợp người dùng muốn **hai thẻ KPI độc lập** (“đơn xác nhận hôm nay” và “đơn giao hôm nay”), mỗi phép đo phải sử dụng **vai trò ngày đúng** và bộ lọc theo thiết kế, tránh việc thẻ giao hàng vô tình vẫn bị giới hạn theo ngày xác nhận.

### 6.3. Cột ngày rỗng và đơn chưa hoàn tất

Đơn vừa xác nhận có thể chưa có ngày giao. **shipped_date_key = NULL** là hợp lệ nếu nghiệp vụ cho phép.

- Báo cáo **theo ngày xác nhận** vẫn phải giữ đơn đó.
- Báo cáo **số đơn đã giao** chỉ tính đơn có sự kiện giao hợp lệ và ngày giao.
- Khi nối thêm bảng ngày giao để hiển thị chi tiết, cân nhắc **LEFT JOIN** để không loại đơn chưa giao.

Không gán ngày giao bằng ngày xác nhận hoặc ngày hiện tại để loại bỏ NULL; cách đó sẽ tạo số liệu vận hành giả.

## 7. Mô hình ngày trong Power BI và SQL

### 7.1. Ví dụ Power BI với USERELATIONSHIP

Giả sử mô hình có:

- **DimDate[date_key]** duy nhất từng ngày.
- **FactOrders[confirmed_date_key]** nối hoạt động với DimDate.
- **FactOrders[shipped_date_key]** có quan hệ không hoạt động với cùng DimDate.
- Mỗi fact là một đơn, không trùng order_id.

Có thể đặt measure minh họa:

~~~dax
SoDon = COUNTROWS(FactOrders)

SoDonTheoNgayGiao =
    CALCULATE(
        [SoDon],
        USERELATIONSHIP(
            FactOrders[shipped_date_key],
            DimDate[date_key]
        )
    )
~~~

Trong mô hình được cấu hình đúng, measure thứ hai dùng quan hệ ngày giao thay cho quan hệ ngày xác nhận trong phạm vi tính toán. **Cần kiểm tra hành vi lọc thực tế của mô hình**, đặc biệt nếu còn quan hệ, bộ lọc hoặc quy tắc bảo mật phức tạp.

Nếu một đơn có thể xuất hiện nhiều lần, thay COUNTROWS bằng phép đếm **order_id duy nhất** phù hợp với grain và yêu cầu KPI.

### 7.2. SQL dùng bảng ngày theo hai vai trò

Cùng một dimension có thể được JOIN với hai bí danh:

~~~sql
SELECT
    d_confirm.calendar_date AS confirmed_date,
    d_ship.calendar_date    AS shipped_date,
    COUNT(*)                AS order_count
FROM fact_orders f
JOIN dim_date d_confirm
  ON f.confirmed_date_key = d_confirm.date_key
LEFT JOIN dim_date d_ship
  ON f.shipped_date_key = d_ship.date_key
GROUP BY
    d_confirm.calendar_date,
    d_ship.calendar_date
ORDER BY
    d_confirm.calendar_date,
    d_ship.calendar_date;
~~~

Truy vấn nhóm theo **cặp ngày xác nhận–ngày giao**. Nếu chỉ muốn “số đơn theo ngày giao”, nhóm theo **d_ship.calendar_date** và đặt điều kiện nghiệp vụ loại đơn chưa giao. Không lấy kết quả từng cặp ngày rồi cộng những nhóm đã được lồng tổng trong báo cáo.

### 7.3. Ngày dương lịch và ngày tài chính

Bảng **dim_date** có thể chứa:

- calendar_date, calendar_year, calendar_month, calendar_quarter.
- fiscal_year, fiscal_quarter, fiscal_period.
- iso_week_year, iso_week_number nếu báo cáo theo tuần ISO.
- Các thuộc tính ngày làm việc nếu chỉ có một quy ước, hoặc quan hệ tới lịch làm việc theo tổ chức.

Ví dụ giả định năm tài chính bắt đầu 01/04 và gọi FY theo **năm kết thúc**: ngày 01/04/2027 thuộc **FY2028-P01**, trong khi 31/03/2027 thuộc **FY2027-P12**.

Quan trọng là **vai trò ngày quyết định lấy ngày nào**, sau đó **bảng lịch quyết định ngày đó thuộc kỳ nào**. Không tự lấy tháng của ngày giao để gán kỳ doanh số xác nhận khi KPI được định nghĩa theo ngày xác nhận.

## 8. Nhiều tiền tệ: số gốc, tiền báo cáo và tỷ giá

### 8.1. Những khái niệm cần tách

| Thuật ngữ | Ví dụ | Ý nghĩa |
|---|---|---|
| **Transaction currency** | USD | Đơn vị tiền gốc của giao dịch |
| **Original amount** | 100.00 USD | Số tiền nguồn, đã kiểm tra dấu/độ chính xác |
| **Reporting currency** | VND | Đơn vị tiền chọn để tổng hợp trên báo cáo |
| **FX rate** | 24.500 VND/USD | Hệ số chuyển đổi, phải biết chiều quy đổi |
| **Rate date** | 01/04/2027 | Ngày áp dụng tỷ giá |
| **Rate type** | MANAGEMENT_DAILY | Loại tỷ giá theo mục đích sử dụng |
| **Converted amount** | 2.450.000 VND | Số tiền quy đổi theo quy tắc |

Giá trị **100 USD** và **1.000.000 VND** không cộng trực tiếp thành một số có đơn vị hợp lệ. Có thể hiển thị tổng **theo từng currency_code**, hoặc chuyển từng giao dịch về đồng tiền báo cáo **theo chính sách đã phê duyệt**.

### 8.2. Thiết kế bảng tỷ giá đủ khóa

Một bảng tỷ giá minh họa:

| rate_date | from_currency | to_currency | rate_type | rate_vnd_per_unit |
|---|---|---|---|---:|
| 2027-04-01 | USD | VND | MANAGEMENT_DAILY | 24.500 |
| 2027-04-02 | USD | VND | MANAGEMENT_DAILY | 24.600 |

Giả định tỷ giá là **số VND cho 1 đơn vị USD**, áp dụng theo **ngày xác nhận**. Với VND → VND, hệ số bằng **1**.

Khóa duy nhất phải bao gồm ít nhất **rate_date + from_currency + to_currency + rate_type**, và thêm **version/nguồn** nếu hệ thống lưu nhiều bản hiệu lực. Nếu tồn tại hai tỷ giá cho cùng bộ khóa mà chưa chọn phiên bản, JOIN sẽ nhân đôi dòng giao dịch và tổng tiền.

Đối với loại tiền khác, không được mặc định tỷ giá USD/VND áp dụng được. Nếu bảng có chiều USD/VND nhưng phép tính cần VND/USD, phải biết quy tắc nghịch đảo và độ chính xác, không tự đổi phép nhân thành chia khi chưa xác định quy ước.

### 8.3. Quy tắc ngày tỷ giá phải độc lập với ngày hiển thị

Một đơn USD có thể xác nhận ngày 01/04, giao ngày 03/04, thanh toán ngày 05/04.

- Dashboard giá trị đơn xác nhận có thể dùng **tỷ giá ngày xác nhận** theo quy tắc quản trị.
- Báo cáo doanh thu kế toán có thể dùng **ngày và loại tỷ giá khác** theo chính sách tài chính.
- Khi lọc dashboard **theo ngày giao**, có thể vẫn hiển thị số tiền quy đổi tại **ngày xác nhận**, nếu đó là measure đã định nghĩa.

**Đổi vai trò ngày lọc không tự động đổi tỷ giá.** Nếu yêu cầu quy đổi theo ngày giao hoặc ngày báo cáo, cần tạo một phép đo riêng có tên và quy tắc rõ ràng.

### 8.4. Làm tròn, nguồn tỷ giá và sự kiện thiếu tỷ giá

Với từng cặp tiền, cần xác định:

- Nguồn, ngày hiệu lực, múi giờ và loại tỷ giá.
- Quy tắc ngày cuối tuần/ngày nghỉ: sử dụng tỷ giá gần nhất trước đó hay chờ giá mới, **chỉ khi có chính sách**.
- Độ chính xác số tiền gốc, tỷ giá, kết quả quy đổi.
- Làm tròn **mỗi giao dịch** hay sau tổng; sai khác có thể xuất hiện.
- Xử lý điều chỉnh tỷ giá và khả năng tái hiện báo cáo đã chốt.

Nếu thiếu tỷ giá, ghi trạng thái **MISSING_FX_RATE**, giữ số tiền gốc và tách khỏi tổng quy đổi chính thức hoặc hiển thị phạm vi chưa xác minh. Không gán tỷ giá **1** cho USD/VND để “cho chạy được”.

### 8.5. Không cộng hoặc lấy trung bình tỷ giá tùy tiện

Tỷ giá là **hệ số**, không phải đại lượng cộng gộp. Không dùng SUM(rate), cũng không nên dùng trung bình đơn giản của các tỷ giá để quy đổi tổng các giao dịch ngày khác nhau nếu chính sách yêu cầu áp theo từng giao dịch.

Ví dụ:

~~~text
100 USD × 24.500 VND/USD = 2.450.000 VND
 50 USD × 24.600 VND/USD = 1.230.000 VND

Tổng USD gốc:          150 USD
Tổng VND quy đổi: 3.680.000 VND

Không dùng (24.500 + 24.600) / 2 = 24.550
rồi nhân 150 USD: cách đó cho 3.682.500 VND, lệch 2.500 VND.
~~~

Trong ví dụ này, cách lấy trung bình tỷ giá đã tạo sai lệch **2.500 VND**. Nếu cần tính tỷ giá hiệu dụng đã thực hiện, có thể tính **tổng VND quy đổi / tổng USD gốc = 3.680.000 / 150 ≈ 24.533,33 VND/USD**, và phải gọi đúng tên là tỷ giá hiệu dụng của tập giao dịch, không giả là tỷ giá niêm yết.

## 9. Hai cách tổ chức quy đổi trong mô hình BI

### Cách A — Quy đổi ở lớp chuẩn hóa/ETL

Fact có thể lưu:

~~~text
order_id
original_amount
currency_code
rate_id (hoặc bộ khóa rate_date, rate_type...)
rate_used
reporting_currency
reporting_amount_vnd
fx_conversion_status
~~~

Ưu điểm:

- Báo cáo theo tiền quản trị được tính nhanh và nhất quán.
- Có thể đối chiếu từng đơn và tái hiện tỷ giá đã dùng.
- Dễ cảnh báo đơn chưa có tỷ giá.

Giới hạn: Nếu muốn xem nhiều đồng tiền báo cáo (VND, USD, EUR) hoặc đổi chính sách tỷ giá, cần quản lý lại phép quy đổi hoặc có bảng kết quả nhiều đồng tiền.

### Cách B — Quy đổi trong lớp measure/ngữ nghĩa

Giữ tiền gốc và tỷ giá phù hợp rồi tính khi người dùng chọn đồng tiền báo cáo. Cần bảo đảm **mỗi dòng giao dịch chọn đúng một tỷ giá** tại thời điểm tính và kiểm soát hiệu năng, quyền truy cập, số lẻ.

Không đặt phép quy đổi chỉ bằng **SUM(original_amount) × một tỷ giá tùy chọn**, nếu các giao dịch có nhiều ngày, loại tiền hoặc tỷ giá.

### Khi nào dùng bảng bridge cho nhiều đồng tiền báo cáo?

Nếu mỗi giao dịch cần được thể hiện bằng nhiều loại tiền báo cáo, có thể tạo bảng:

**fact_order_reporting_amount** với khóa **(order_id, reporting_currency, rate_policy_version)** và số tiền quy đổi.

Đây là một dạng nhiều kết quả trên một giao dịch. Khi người dùng xem báo cáo VND, **phải lọc reporting_currency = VND và đúng rate_policy_version**. Nếu SUM mọi phiên bản/tiền báo cáo, cùng một đơn sẽ bị đếm nhiều lần.

## 10. Ví dụ xuyên suốt: bốn đơn, hai miền, hai vai trò ngày, hai tiền tệ

Giả sử bảng **fact_orders** có đúng **một dòng/đơn**; bốn đơn đều được xác nhận hợp lệ và sau đó được giao. Cần báo cáo **giá trị đơn đã xác nhận**, không tự đồng nhất với doanh thu kế toán.

Các quy tắc minh họa:

- Mã vùng và cửa hàng theo bảng ở mục 3.
- Ngày xác nhận và ngày giao theo giờ Việt Nam, đã chuẩn hóa thành DATE.
- Tiền gốc giữ đúng currency_code; đơn vị tiền gốc của mỗi dòng không trộn.
- **Báo cáo quản trị VND** quy đổi theo **ngày xác nhận** với rate_type = MANAGEMENT_DAILY.
- Tỷ giá USD/VND: **24.500** ngày 01/04/2027; **24.600** ngày 02/04/2027; VND/VND = 1.
- Kết quả được tính theo từng dòng; ví dụ không có sai số cần làm tròn.

### 10.1. Dữ liệu fact

| Đơn | Cửa hàng | Ngày xác nhận | Ngày giao | Tiền gốc | currency_code |
|---|---|---|---|---:|---|
| O101 | HN01 | 01/04/2027 | 02/04/2027 | 1.000.000 | VND |
| O102 | HN02 | 01/04/2027 | 03/04/2027 | 100.00 | USD |
| O103 | SG01 | 02/04/2027 | 02/04/2027 | 50.00 | USD |
| O104 | SG02 | 02/04/2027 | 04/04/2027 | 500.000 | VND |

Cần giữ cả **order_id** và **store_key** (đã chọn phiên bản phân cấp phù hợp). Dữ liệu ví dụ hiển thị store_id cho dễ đọc.

### 10.2. Quy đổi từng đơn

| Đơn | Tiền gốc | Tỷ giá VND/đơn vị | Giá trị quản trị VND |
|---|---:|---:|---:|
| O101 | 1.000.000 VND | 1 | 1.000.000 |
| O102 | 100 USD | 24.500 | 2.450.000 |
| O103 | 50 USD | 24.600 | 1.230.000 |
| O104 | 500.000 VND | 1 | 500.000 |
| **Tổng** | **Không cộng lẫn tiền gốc** | | **5.180.000** |

Kiểm tra:

~~~text
O101: 1.000.000 VND × 1      = 1.000.000 VND
O102: 100 USD × 24.500       = 2.450.000 VND
O103: 50 USD × 24.600        = 1.230.000 VND
O104: 500.000 VND × 1        =   500.000 VND

Tổng giá trị quản trị VND
= 1.000.000 + 2.450.000 + 1.230.000 + 500.000
= 5.180.000 VND
~~~

Tiền gốc nếu tổng hợp theo từng mã tiền là **1.500.000 VND** và **150 USD**. Không ghi “tổng tiền gốc = 1.500.150” vì đây là cộng các đơn vị khác nhau.

### 10.3. Cuộn số theo phân cấp

| Miền | Thành phố | Cửa hàng | Giá trị quy đổi VND |
|---|---|---|---:|
| Miền Bắc | Hà Nội | HN01 | 1.000.000 |
| Miền Bắc | Hà Nội | HN02 | 2.450.000 |
| **Miền Bắc (tổng)** | | | **3.450.000** |
| Miền Nam | TP. Hồ Chí Minh | SG01 | 1.230.000 |
| Miền Nam | TP. Hồ Chí Minh | SG02 | 500.000 |
| **Miền Nam (tổng)** | | | **1.730.000** |
| **Toàn doanh nghiệp** | | | **5.180.000** |

**Kiểm tra phép cuộn:** 3.450.000 + 1.730.000 = **5.180.000 VND**.

Khi tính trong mô hình BI, tổng miền đến từ **fact được lọc theo các cửa hàng thuộc miền**. Các hàng tổng được hiển thị trên bảng chỉ là kết quả trình bày; không đưa lại chúng vào một SUM cùng các hàng chi tiết.

### 10.4. Một dữ liệu, hai vai trò ngày

**Theo ngày xác nhận:**

| Ngày xác nhận | Đơn | Giá trị quy đổi VND |
|---|---|---:|
| 01/04/2027 | O101, O102 | 3.450.000 |
| 02/04/2027 | O103, O104 | 1.730.000 |
| **Tổng** | 4 đơn | **5.180.000** |

**Theo ngày giao:**

| Ngày giao | Đơn | Giá trị quy đổi VND |
|---|---|---:|
| 02/04/2027 | O101, O103 | 2.230.000 |
| 03/04/2027 | O102 | 2.450.000 |
| 04/04/2027 | O104 | 500.000 |
| **Tổng** | 4 đơn | **5.180.000** |

Tổng hai bảng bằng nhau vì **cùng bốn đơn đã giao**, cùng measure tiền được quy đổi tại **ngày xác nhận** và chỉ khác cách nhóm. Trong dữ liệu thật có đơn chưa giao, hủy, hoàn hoặc kỳ lọc khác nhau, hai tổng **có thể khác** một cách hợp lệ.

Nếu lọc **ngày xác nhận = 01/04** và **ngày giao = 02/04** cùng lúc, chỉ có **O101** phù hợp: 1 đơn, **1.000.000 VND**. Đây là phép giao của hai điều kiện, không phải tổng của hai nhóm.

### 10.5. Nhận biết vai trò ngày của KPI

- “Giá trị đơn **xác nhận** trong tháng”: lọc theo **confirmed_date_key**.
- “Số đơn **được giao** trong tháng”: lọc theo **shipped_date_key** và trạng thái giao hợp lệ.
- “Giá trị các đơn **giao trong tháng** theo giá trị đã xác nhận”: nhóm theo shipped_date_key, nhưng nếu chính sách quy đổi tiền theo ngày xác nhận thì **giữ tỷ giá ngày xác nhận**.
- “Doanh thu **ghi nhận** trong tháng”: cần **ngày ghi nhận doanh thu và quy tắc kế toán**; không thể suy ra từ chỉ hai mốc xác nhận và giao.

## 11. Truy vấn minh họa và kiểm tra quan hệ

### 11.1. Kiểm tra fact ở đúng grain

~~~sql
SELECT order_id, COUNT(*) AS row_count
FROM fact_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Nếu fact cam kết **một dòng/đơn**, truy vấn phải không trả ra dòng nào. Nếu bản thân dữ liệu có nhiều phiên bản đơn hoặc nhiều dòng hàng, phải xác định lại grain và khóa trước khi dùng phép đếm này.

### 11.2. Cuộn theo miền từ fact

~~~sql
SELECT
    s.region_id,
    SUM(f.reporting_amount_vnd) AS value_vnd
FROM fact_orders AS f
JOIN dim_store AS s
  ON f.store_key = s.store_key
GROUP BY s.region_id
ORDER BY s.region_id;
~~~

Điều kiện là **dim_store.store_key duy nhất**, fact đã tham chiếu đúng phiên bản hiệu lực và mỗi order chỉ được tính một lần. Tổng từ kết quả ví dụ phải là **3.450.000** cho NORTH và **1.730.000** cho SOUTH.

### 11.3. So sánh tổng theo hai vai trò ngày

~~~sql
SELECT
    d.calendar_date AS confirmed_date,
    COUNT(*) AS order_count,
    SUM(f.reporting_amount_vnd) AS value_vnd
FROM fact_orders AS f
JOIN dim_date AS d
  ON f.confirmed_date_key = d.date_key
GROUP BY d.calendar_date
ORDER BY d.calendar_date;
~~~

Muốn báo cáo theo **ngày giao**, đổi điều kiện JOIN thành **f.shipped_date_key = d.date_key** và lọc trạng thái giao theo định nghĩa chỉ số. Không giữ quan hệ ngày xác nhận hoạt động đồng thời nếu mục tiêu chỉ là nhóm theo ngày giao.

### 11.4. Kiểm tra tỷ giá đã áp dụng

Một bước ETL minh họa khi tỷ giá đúng khóa và không có bản ghi trùng:

~~~sql
SELECT
    f.order_id,
    f.original_amount,
    f.currency_code,
    f.confirmed_date,
    r.rate_vnd_per_unit,
    f.original_amount * r.rate_vnd_per_unit AS expected_amount_vnd
FROM fact_orders_raw AS f
JOIN fx_rate AS r
  ON r.rate_date = f.confirmed_date
 AND r.from_currency = f.currency_code
 AND r.to_currency = 'VND'
 AND r.rate_type = 'MANAGEMENT_DAILY';
~~~

Để truy vấn xử lý cả VND, bảng tỷ giá cần có hàng **VND → VND, rate = 1** cho những ngày áp dụng, hoặc ETL phải xử lý VND riêng theo quy tắc đã xác định.

**Cổng chặn bắt buộc:** Với mỗi đơn, tìm ra **đúng một tỷ giá** (hoặc xử lý trường hợp không cần đổi tiền). Không có tỷ giá thì không được ngầm bỏ đơn khỏi tổng; nhiều tỷ giá thì không được để JOIN nhân dòng. Trong triển khai thật cần kiểm tra riêng số đơn có **0, 1, hơn 1** tỷ giá phù hợp trước khi ghi kết quả.

## 12. Kiểm soát lỗi thường gặp

### 12.1. Cuộn cấp không theo đúng khóa

Dùng **tên thành phố** làm khóa nối có thể gộp nhầm hai địa điểm cùng tên. Dùng **store_id** và các khóa dimension phù hợp; tên chỉ dùng hiển thị.

### 12.2. JOIN bảng phân cấp nhiều đường gây nhân dòng

Một cửa hàng có hai đường từ root qua các node hoặc hai phiên bản phân cấp cùng hiệu lực; JOIN sẽ nhân giao dịch. Cần kiểm tra **đường đi duy nhất** hoặc áp quy tắc phân bổ.

### 12.3. Dùng cơ cấu hiện tại để báo cáo lịch sử mà không chú thích

Chuyển cửa hàng giữa vùng có thể làm số tháng trước đổi vùng dù đơn hàng không đổi. Cần cung cấp góc nhìn **as-was** hay **as-is** có tên rõ.

### 12.4. Lọc sai vai trò ngày

Thẻ “đơn đã giao hôm nay” nhưng thực tế nối theo confirmed_date_key sẽ hiển thị các đơn xác nhận hôm nay, không phải đơn giao hôm nay. Kiểm thử bằng những đơn có ngày xác nhận và ngày giao khác nhau.

### 12.5. Dùng INNER JOIN làm mất đơn chưa giao

Khi báo cáo theo ngày xác nhận, việc INNER JOIN bắt buộc tới bảng ngày giao sẽ loại những đơn có shipped_date_key NULL. Nên dùng LEFT JOIN cho vai trò ngày tùy chọn nếu cần giữ những đơn đó.

### 12.6. Cộng số tiền gốc khác loại

100 USD + 1.000.000 VND không phải là một tổng doanh số hợp lệ. Tách theo currency_code hoặc quy đổi theo chính sách đã được phê duyệt.

### 12.7. Dùng một tỷ giá cho nhiều ngày

Hai đơn USD trong ví dụ có tỷ giá khác nhau. Tính tỷ giá trung bình rồi quy đổi tổng USD làm sai **2.500 VND**; tính theo từng giao dịch hoặc theo nhóm đúng bộ khóa tỷ giá.

### 12.8. Đổi vai trò ngày rồi tự đổi tỷ giá

Bảng báo cáo theo ngày giao không mặc nhiên dùng tỷ giá ngày giao. Cần biết **rate_date** được quy định theo sự kiện nào, không suy từ tên trục ngày.

### 12.9. Giữ nhiều phiên bản tỷ giá mà không chọn phiên bản

Một tỷ giá có thể được hiệu chỉnh sau chốt. Nếu fact JOIN cả bản cũ và bản mới sẽ nhân đôi đơn. Cần khóa phiên bản, trạng thái phê duyệt, và khả năng tái tạo số tại thời điểm báo cáo đã chốt.

### 12.10. Ẩn lỗi dữ liệu bằng nhóm “khác”

Nếu store_key không khớp dimension hoặc USD thiếu tỷ giá, việc đưa dòng vào nhóm “Khác” mà không có cảnh báo có thể khiến báo cáo tổng vẫn hiện nhưng **mất khả năng giải thích**. Nên theo dõi số dòng mồ côi, số tiền chưa quy đổi và thời điểm xử lý.

## 13. Thiết kế báo cáo và dashboard theo mô hình

Với **Excel hoặc Power Query**, có thể đưa các bảng giao dịch, cửa hàng, ngày và tỷ giá vào mô hình dữ liệu. Cần bảo đảm khóa dimension duy nhất; khi dùng PivotTable, hiển thị các mức phân cấp theo đúng thứ tự và không SUM dòng tổng đã tồn tại trong dữ liệu thô.

Với **Power BI**, có thể xây hierarchy Region → City → Store trên dim_store; dùng một DimDate với quan hệ hoạt động/không hoạt động hoặc nhiều bảng ngày vai trò; tạo measure theo đơn vị tiền báo cáo. DAX phải dựa trên quan hệ thực tế, không chỉ đổi nhãn measure.

Với **Tableau và Looker**, mô hình hoặc nguồn dữ liệu cũng cần mô tả grain, join, vai trò ngày và đơn vị của measure. Khi người dùng chọn “ngày giao”, hệ thống phải áp lọc đúng trường; khi chọn VND, phải có phép quy đổi đã xác định và chỉ một bản ghi tỷ giá phù hợp.

Một dashboard phục vụ quyết định kinh doanh nên ghi rõ:

- **Measure:** Giá trị đơn xác nhận, số đơn giao hay doanh thu ghi nhận.
- **Ngày đang dùng:** Ngày xác nhận, ngày giao hoặc ngày kế toán.
- **Cơ cấu phân cấp:** Theo tổ chức tại thời điểm giao dịch hay hiện tại.
- **Tiền tệ:** VND báo cáo, USD gốc hoặc tiền gốc phân nhóm theo mã tiền.
- **Loại tỷ giá và ngày tỷ giá:** Ví dụ MANAGEMENT_DAILY theo ngày xác nhận.
- **Trạng thái dữ liệu:** Đã chốt hay tạm tính; cập nhật đến lúc nào; thiếu tỷ giá hoặc khóa không.

Không nên cho phép thay đổi trục ngày, lịch tổ chức và đồng tiền trên cùng dashboard mà không cập nhật đầy đủ chú giải. Người xem cần biết họ đang so sánh những tập dữ liệu và phép đo có cùng ngữ nghĩa.

## 14. Checklist kiểm thử mô hình trước khi phát hành

| Nội dung | Điều kiện chấp nhận |
|---|---|
| Grain của fact | Khóa không bị trùng ngoài quy tắc; số dòng được giải thích |
| Dimension phân cấp | Một store_key khớp đúng một bản dimension phù hợp |
| Cây tổ chức | Không có chu trình; đúng một đường tổ tiên trong mô hình cây một cha |
| Lịch sử SCD2 | Không chồng hiệu lực; fact gắn đúng phiên bản |
| Roll-up | Tổng cửa hàng = tổng thành phố = tổng miền = tổng toàn công ty khi các nhánh không chồng lấn |
| Vai trò ngày | Filter xác nhận và filter giao cho kết quả đúng từng câu hỏi |
| NULL ngày giao | Không làm rơi đơn ở báo cáo theo ngày xác nhận |
| Tiền gốc | Chỉ SUM trong cùng currency_code |
| Tỷ giá | Mỗi giao dịch cần quy đổi có đúng một tỷ giá theo bộ khóa và phiên bản |
| Tiền quy đổi | Tính theo từng giao dịch; đối soát với tổng đã chuẩn |
| Cảnh báo | Có chỉ số thiếu khóa, thiếu tỷ giá, báo cáo quá hạn cập nhật |
| Truy vết | Lưu lịch/phiên bản tổ chức, tỷ giá và chính sách tính KPI |

**Ca kiểm thử biên** nên bao gồm: cửa hàng đổi vùng đúng ngày đầu tháng; đơn xác nhận tháng trước nhưng giao tháng sau; ngày giao NULL; USD và VND trong cùng ngày; hai tỷ giá cùng ngày khác rate_type; tỷ giá đến muộn; nhóm phân cấp thiếu tầng; đơn nhiều dòng hàng; và báo cáo as-is so với as-was.

## 15. Bài tập thực hành

Dùng **bốn đơn O101–O104** ở mục 10 và các quy tắc đã nêu. Không tự thêm giao dịch hoặc thay chính sách tỷ giá.

### Bài 1 — Phân cấp

1. Tính tổng VND quy đổi của miền Bắc và miền Nam.
2. Vì sao không được SUM cả dòng “Miền Bắc tổng” và hai dòng HN01, HN02?
3. Nếu HN02 chuyển sang đơn vị quản lý khác từ 01/05/2027, muốn xem báo cáo tháng 4 theo cơ cấu lịch sử thì cần lưu thông tin nào?

### Bài 2 — Vai trò ngày

1. Ngày 01/04/2027 có bao nhiêu đơn được **xác nhận** và giá trị VND bao nhiêu?
2. Ngày 02/04/2027 có bao nhiêu đơn được **giao** và giá trị VND bao nhiêu?
3. Lọc đồng thời **xác nhận 01/04** và **giao 02/04** còn những đơn nào?
4. Vì sao trong thực tế tổng theo ngày giao và ngày xác nhận của cùng tháng có thể khác nhau?

### Bài 3 — Tiền tệ

1. Tổng tiền gốc VND là bao nhiêu? Tổng tiền gốc USD là bao nhiêu?
2. Tính tiền VND quy đổi của O102 và O103 theo đúng ngày xác nhận.
3. Tính tổng VND quy đổi của bốn đơn.
4. Vì sao lấy trung bình cộng hai tỷ giá rồi nhân tổng 150 USD cho kết quả không đúng?

### Bài 4 — Kiểm tra JOIN

Giả sử **fx_rate** vô tình chứa hai hàng **USD → VND, MANAGEMENT_DAILY, 01/04/2027** với cùng rate nhưng khác phiên bản, và truy vấn JOIN không lọc phiên bản. Điều gì có thể xảy ra cho O102 và tổng doanh số? Cách phát hiện?

### Bài 5 — Lựa chọn mô hình

Một tập dữ liệu tổ chức có hai cấp cố định “Miền → Cửa hàng”, nhưng vài tháng sau tổ chức thêm “Cụm” vào giữa và có lịch sử điều chuyển cửa hàng. Nêu một thiết kế có thể duy trì báo cáo theo cả **cơ cấu lịch sử** và **cơ cấu hiện tại**.

### Gợi ý tự đối chiếu

**Bài 1:** (1) **Miền Bắc = 3.450.000 VND**, **Miền Nam = 1.730.000 VND**; (2) dòng tổng là kết quả tổng hợp, cộng lại với chi tiết sẽ đếm đôi; (3) cần **phiên bản phân cấp hoặc SCD2**, thời điểm hiệu lực và quy tắc chọn ngày đối với fact.

**Bài 2:** (1) Ngày 01/04 có **2 đơn**, **3.450.000 VND**; (2) ngày 02/04 giao **2 đơn**, **2.230.000 VND**; (3) chỉ **O101**, **1.000.000 VND**; (4) vì có đơn chưa giao, giao khác tháng, hủy/hoàn, các mốc ngày và phạm vi lọc khác nhau.

**Bài 3:** (1) Tiền gốc **1.500.000 VND** và **150 USD**; (2) O102 **2.450.000 VND**, O103 **1.230.000 VND**; (3) **5.180.000 VND**; (4) tổng USD theo từng ngày phải dùng tỷ giá từng ngày, trung bình đơn giản tạo **3.682.500 VND** thay vì **3.680.000 VND**, lệch **2.500 VND**.

**Bài 4:** O102 có thể bị JOIN ra hai dòng, làm tăng giả 100 USD hoặc **2.450.000 VND** nếu cộng tiền sau JOIN. Kiểm tra số tỷ giá trên bộ khóa, COUNT(*) theo order_id trước/sau JOIN và đối soát số đơn, tổng tiền. Chọn **đúng một phiên bản tỷ giá được phép** hoặc chặn phát hành khi còn khóa trùng.

**Bài 5:** Có thể dùng **dim_store SCD2** và một bảng cơ cấu có lịch sử theo ngày hiệu lực. Fact lưu store_key/version hợp lệ tại ngày nghiệp vụ để báo cáo **as-was**; bảng ánh xạ store_id sang cơ cấu hiện tại phục vụ **as-is**. Kiểm tra mỗi store_id có một nhánh hợp lệ ở từng thời điểm theo quy tắc nghiệp vụ.

## Ghi nhớ để áp dụng

**Phân cấp** quyết định cách cộng gộp từ chi tiết lên tổng; **vai trò ngày** quyết định dùng mốc nghiệp vụ nào để chọn dữ liệu; **tiền tệ** quyết định một số có đơn vị gì và được quy đổi theo quy tắc nào. Cả ba đều phải được định nghĩa trước khi xây biểu đồ.

Đối với mọi KPI BI, hãy hỏi: **“Một dòng fact biểu thị gì? Nó thuộc nhánh phân cấp nào tại thời điểm nào? Tôi đang lọc theo ngày nào? Số tiền gốc là loại tiền gì, dùng tỷ giá và phiên bản nào?”**. Khi bốn câu hỏi này có câu trả lời rõ ràng, các phép đối soát từ Excel tới dashboard mới có cơ sở đáng tin cậy.

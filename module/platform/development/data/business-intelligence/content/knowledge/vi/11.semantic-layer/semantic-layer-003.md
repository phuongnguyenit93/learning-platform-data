# Thiết lập quan hệ, hướng lọc và phạm vi áp dụng bộ lọc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **mức hạt, khóa, lực lượng quan hệ (cardinality)** và chiều truyền bộ lọc giữa bảng dimension và fact trong mô hình BI.
2. Giải thích vì sao hướng lọc **một chiều** thường phù hợp với mô hình hình sao, và khi nào lọc hai chiều hoặc quan hệ nhiều-nhiều có thể gây kết quả bất ngờ.
3. Phân biệt **bộ lọc nguồn dữ liệu**, **bộ lọc báo cáo/trang/visual**, **slicer**, **bộ lọc do tương tác**, **ngữ cảnh tính measure** và **quyền truy cập dòng dữ liệu**.
4. Thiết lập quy tắc cho nhiều cột ngày, nhiều fact và bộ lọc động; dự đoán kết quả KPI sau khi thay đổi ngữ cảnh.
5. Kiểm thử các mối quan hệ và phạm vi bộ lọc để báo cáo Excel, Power BI, Tableau hoặc Looker phản ánh cùng định nghĩa kinh doanh.

## 1. Vì sao lớp ngữ nghĩa phải quản lý cả quan hệ và bộ lọc?

Trong module **BUSINESS_INTELLIGENCE**, mục đích của hệ thống báo cáo là hỗ trợ quyết định kinh doanh bằng **chỉ số được chuẩn hóa, mô hình dữ liệu có thể kiểm tra, bảng tính và dashboard có ngữ cảnh, cùng lịch cập nhật rõ ràng**. Một số tiền được tính đúng trong bảng giao dịch vẫn có thể xuất hiện sai trên dashboard nếu quan hệ giữa các bảng hoặc cách truyền bộ lọc không đúng.

Ví dụ, trưởng vùng chọn **Cửa hàng B**, **ngày 02/11** trên bảng điều khiển. Họ mong doanh thu và tồn kho đều chỉ phản ánh cửa hàng B tại thời gian đã chọn. Nếu bộ lọc chỉ áp dụng lên doanh thu nhưng không áp dụng lên tồn kho, hai KPI đang mô tả **hai phạm vi khác nhau** dù nằm cạnh nhau trên cùng màn hình.

**Lớp ngữ nghĩa (semantic layer)** kết nối khái niệm nghiệp vụ với dữ liệu kỹ thuật: bảng nào mô tả cửa hàng, ngày và sản phẩm; bảng nào chứa giao dịch; các bảng liên hệ ra sao; bộ lọc có thể đi từ đâu đến đâu; và một KPI được tính trong ngữ cảnh nào. Không nên coi “mối quan hệ có đường nối” là đủ: hướng lọc, khóa, mức hạt và quy tắc measure mới quyết định kết quả.

Ba câu hỏi cần trả lời trước khi làm dashboard:

- **Quan hệ:** một dòng dimension ứng với bao nhiêu dòng fact, các khóa có duy nhất và đầy đủ không?
- **Hướng lọc:** khi chọn một cửa hàng trên dimension, bảng nào bị giới hạn theo lựa chọn đó?
- **Phạm vi lọc:** lựa chọn tác động lên toàn báo cáo, một trang, một visual, hay chỉ một phép tính cụ thể?

## 2. Mức hạt và khóa quyết định khả năng tạo quan hệ đúng

**Mức hạt (grain)** là ý nghĩa của một dòng dữ liệu. Phân biệt rõ:

| Bảng | Mức hạt | Khóa mong đợi | Ví dụ dữ liệu |
|---|---|---|---|
| `dim_date` | Một ngày theo lịch phân tích | `date_key` duy nhất | Ngày, tháng, quý, năm |
| `dim_store` | Một cửa hàng hoặc một phiên bản cửa hàng theo chính sách lịch sử | `store_key` duy nhất | Mã cửa hàng, vùng |
| `dim_product` | Một sản phẩm hoặc một phiên bản sản phẩm | `product_key` duy nhất | SKU, nhóm sản phẩm |
| `fact_sales` | Một đơn hoàn thành trong tình huống minh họa | `order_id` duy nhất; khóa ngày/cửa hàng/sản phẩm | Doanh thu thuần, mã khách |
| `fact_stock_snapshot` | Một sản phẩm tại một cửa hàng vào một ngày chốt | Tổ hợp ngày–cửa hàng–sản phẩm duy nhất | Số lượng tồn cuối ngày |

Trong hệ thống thật, một đơn hàng có thể chứa nhiều dòng sản phẩm. Khi đó `fact_sales` ở cấp **dòng hàng** thay vì cấp **đơn**, và muốn đếm đơn phải dùng khóa đơn duy nhất; không được tự suy rằng `COUNT(*)` là số đơn. Mức hạt trong bài này được cố định riêng để người học tập trung vào quan hệ và bộ lọc.

Một **khóa của phía “một”** phải xác định duy nhất bản ghi dimension trong phạm vi quan hệ. Nếu `dim_store` có hai dòng cùng `store_key = A`, liên kết một-nhiều theo khóa đó không hợp lệ. Trường hợp lưu lịch sử thay đổi vùng bằng SCD Type 2 cần dùng khóa phiên bản duy nhất và liên kết fact với phiên bản có hiệu lực; không nối tùy tiện vào nhiều phiên bản cùng mã cửa hàng.

## 3. Lực lượng quan hệ và hướng truyền bộ lọc

### 3.1. Quan hệ một-nhiều (1:*) trong mô hình hình sao

Kiến trúc thường gặp:

~~~mermaid
flowchart TB
    D["dim_date: mỗi ngày duy nhất"] -->|"1 → *"| S["fact_sales: nhiều đơn/ngày"]
    D -->|"1 → *"| T["fact_stock_snapshot: nhiều SKU/ngày"]
    C["dim_store: mỗi cửa hàng duy nhất"] -->|"1 → *"| S
    C -->|"1 → *"| T
    P["dim_product: mỗi sản phẩm duy nhất"] -->|"1 → *"| S
    P -->|"1 → *"| T
~~~

Trong một mô hình hình sao chuẩn, bộ lọc thường truyền **một chiều từ dimension sang fact**:

~~~text
Chọn dim_store[A] → chỉ các dòng fact_sales có store_key = A
                   → chỉ các dòng fact_stock_snapshot có store_key = A

Chọn dim_date[02/11] + dim_store[B]
                   → chỉ các dòng fact tương ứng cả ngày 02/11 VÀ cửa hàng B
~~~

Các điều kiện lọc cùng áp dụng vào một bảng fact thường được kết hợp theo **giao (AND)**. Chọn nhiều giá trị trong cùng slicer, ví dụ cửa hàng A hoặc B, cho phép lấy các dòng có khóa nằm trong **tập giá trị đã chọn**; hành vi cụ thể của bộ điều khiển còn phụ thuộc cách công cụ cấu hình.

**Lợi ích của chiều lọc dimension → fact:** bộ lọc có đường đi dễ dự đoán, nhiều fact dùng chung dimension có thể được cắt theo cùng ngày/cửa hàng/sản phẩm, và giảm nguy cơ fact của một chủ đề làm thay đổi miền giá trị của chủ đề khác.

### 3.2. Chiều lọc hai chiều là gì?

Ở một số nền tảng, có thể thiết lập cho bộ lọc truyền **cả từ dimension xuống fact lẫn từ fact ngược lên dimension**. Tùy đường quan hệ, điều này có thể khiến điều kiện từ một bảng fact thu hẹp các dimension chung, rồi gián tiếp thu hẹp fact khác.

Ví dụ: trong ngày 01/11, cửa hàng B **không có giao dịch** sản phẩm P2 nhưng **vẫn có 15 sản phẩm P2 tồn kho**. Người dùng lọc ngày 01/11 và P2:

- Với quan hệ một chiều từ dimension, báo cáo bán hàng chỉ có P2 của cửa hàng A; dữ liệu tồn kho vẫn có cả A và B vì dimension ngày/sản phẩm được áp dụng độc lập lên fact tồn kho.
- Nếu bật lọc ngược qua fact bán hàng và cấu hình đường đi khiến tập cửa hàng bị giới hạn thành “cửa hàng có bán P2 hôm đó”, tồn kho B có thể bị loại khỏi kết quả dù hàng vẫn đang tồn.

Vì vậy, **không bật hai chiều chỉ để slicer “có vẻ hoạt động”**. Cần mô tả rõ mục đích nghiệp vụ, kiểm tra đường truyền và các trường hợp có sản phẩm/tài khoản/cửa hàng không phát sinh giao dịch nhưng vẫn tồn tại trong chiều dữ liệu.

Lọc hai chiều có thể hữu ích trong một số mô hình cầu nối, phân tích tập thành viên hoặc truy vấn cần lan truyền bộ lọc ngược. Tuy nhiên, nó có thể dẫn tới **đường lọc mơ hồ, vòng phụ thuộc, kết quả khó giải thích hoặc chi phí truy vấn lớn**. Khả năng bật hai chiều và cách hệ thống giải quyết đường mơ hồ phụ thuộc công cụ; không suy rằng Power BI, Tableau, Looker và Excel có cơ chế giống hệt nhau.

### 3.3. Quan hệ một-một, nhiều-nhiều và cầu nối

| Kiểu | Khi gặp | Lưu ý thiết kế |
|---|---|---|
| **1:1** | Một bảng hồ sơ cửa hàng và một bảng thuộc tính bổ sung có đúng một dòng/cửa hàng | Vẫn cần kiểm tra tính duy nhất và dữ liệu thiếu; đôi khi gộp hai bảng giúp đơn giản hơn |
| **1:\*** | Một cửa hàng có nhiều đơn bán hoặc nhiều bản chụp tồn kho | Thường truyền bộ lọc dimension → fact; xác nhận khóa phía một |
| **\*:*** | Một khách thuộc nhiều nhóm, một sản phẩm có nhiều thẻ phân loại | Xác định bảng cầu nối, quy tắc trùng thành viên và ý nghĩa khi cộng KPI |

**Ví dụ nhiều-nhiều:** sản phẩm P1 thuộc cả nhóm “Bán chạy” và “Hàng thiết yếu”. Nếu mỗi nhóm đều hiển thị toàn bộ doanh thu P1, cộng hai dòng nhóm sẽ **đếm doanh thu P1 hai lần**. Khi người dùng yêu cầu tổng “theo nhóm”, phải xác nhận nhóm có chồng lặp không; nếu có, giải thích tổng các nhóm không bằng tổng công ty, hoặc dùng quy tắc phân bổ có trọng số được nghiệp vụ phê duyệt.

Một bảng **bridge** có thể lưu các cặp `(product_key, group_key)` duy nhất, sau đó nối với dimension sản phẩm và nhóm. Bridge không tự giải quyết bài toán KPI cộng chồng; nó chỉ làm rõ quan hệ thành viên. Không nối hai fact ở mức chi tiết khác nhau bằng một khóa chung rồi kỳ vọng SUM luôn đúng.

## 4. Ví dụ đầy đủ: hai fact dùng chung ba dimension

Giả sử doanh nghiệp giả định có hai cửa hàng **A** và **B**, hai sản phẩm **P1** và **P2**, dữ liệu trong hai ngày **01–02/11/2026** (múi giờ Asia/Ho_Chi_Minh). Dữ liệu này chỉ dùng cho học tập, không phải số liệu thực.

Ba dimension có khóa:

| Bảng | Khóa | Giá trị mô tả |
|---|---|---|
| `dim_date` | D01 | 01/11/2026 |
| `dim_date` | D02 | 02/11/2026 |
| `dim_store` | A | Cửa hàng A |
| `dim_store` | B | Cửa hàng B |
| `dim_product` | P1 | Sản phẩm P1 |
| `dim_product` | P2 | Sản phẩm P2 |

**Fact bán hàng:** mỗi dòng biểu thị một đơn hoàn thành gồm đúng một sản phẩm trong ví dụ này; mọi đơn có ID duy nhất, doanh thu thuần đã tính theo cùng quy tắc, đơn vị **nghìn đồng**.

| order_id | date_key | store_key | product_key | customer_id | net_revenue (nghìn đồng) |
|---|---|---|---|---|---:|
| O01 | D01 | A | P1 | C1 | 300 |
| O02 | D01 | A | P2 | C2 | 200 |
| O03 | D01 | B | P1 | C1 | 150 |
| O04 | D02 | A | P1 | C3 | 100 |
| O05 | D02 | B | P2 | C4 | 400 |
| O06 | D02 | B | P1 | C2 | 250 |
| **Tổng** | | | | | **1.400** |

**Fact tồn kho cuối ngày:** mỗi dòng là một sản phẩm ở một cửa hàng tại một ngày chốt; tất cả bản chụp đều đầy đủ ở cùng thời điểm cuối ngày. Đơn vị là **sản phẩm**.

| date_key | store_key | product_key | ending_quantity |
|---|---|---|---:|
| D01 | A | P1 | 10 |
| D01 | A | P2 | 20 |
| D01 | B | P1 | 30 |
| D01 | B | P2 | 15 |
| D02 | A | P1 | 8 |
| D02 | A | P2 | 21 |
| D02 | B | P1 | 28 |
| D02 | B | P2 | 12 |

### 4.1. Kết quả khi đổi bộ lọc

Giả định các slicer ngày, cửa hàng, sản phẩm đều đến từ **dimension dùng chung** và truyền một chiều đến cả hai fact. Mọi số tồn kho bên dưới là **tồn tại mốc cuối cùng của phạm vi được chọn**, không cộng qua các ngày.

| Phạm vi bộ lọc | Doanh thu thuần (nghìn đồng) | Số đơn | Tồn kho cuối kỳ (sản phẩm) |
|---|---:|---:|---:|
| Cả hai ngày, tất cả cửa hàng/sản phẩm | **1.400** | **6** | **69** (D02) |
| Chỉ cửa hàng A, hai ngày | **600** | **3** | **29** (D02) |
| Chỉ cửa hàng B, hai ngày | **800** | **3** | **40** (D02) |
| Chỉ sản phẩm P1, hai ngày | **800** | **4** | **36** (D02) |
| Chỉ sản phẩm P2, hai ngày | **600** | **2** | **33** (D02) |
| Chỉ ngày D01, tất cả | **650** | **3** | **75** |
| Chỉ ngày D02, tất cả | **750** | **3** | **69** |
| Ngày D02 và cửa hàng B | **650** | **2** | **40** |
| Ngày D02, cửa hàng B, sản phẩm P1 | **250** | **1** | **28** |

Tự đối soát: tổng bán hàng theo cửa hàng là **600 + 800 = 1.400**; theo sản phẩm là **800 + 600 = 1.400**; theo ngày là **650 + 750 = 1.400**. Tồn cuối D02 là **8 + 21 + 28 + 12 = 69** sản phẩm.

**Không cộng tồn kho D01 và D02:** D01 có 10 + 20 + 30 + 15 = **75**; D02 có **69**. Phép cộng 75 + 69 = **144** là tổng của hai ảnh chụp, **không phải tồn kho cuối kỳ**. Đây là vấn đề về cách tổng hợp measure bán cộng được theo thời gian, dù quan hệ lọc đã đúng.

### 4.2. Một tình huống có thể phát hiện hướng lọc sai

Lọc **D01 + P2**:

- Doanh thu P2 trong D01: chỉ O02 của A = **200 nghìn đồng**. Cửa hàng B không có dòng bán P2 ngày đó.
- Tồn kho P2 cuối D01: A có **20** và B có **15**, tổng **35 sản phẩm**.

Nếu dashboard hiển thị tồn kho P2 chỉ **20** khi không hề chọn cửa hàng A, cần kiểm tra xem mô hình đã để fact bán hàng thu hẹp `dim_store` rồi truyền tiếp sang fact tồn kho hay chưa. Đây là một phép thử dễ phát hiện **lọc hai chiều không chủ đích**. Cũng cần kiểm tra mọi bộ lọc ẩn trên trang, visual và measure trước khi quy nguyên nhân cho quan hệ.

### 4.3. Distinct count cũng chịu ảnh hưởng của phạm vi

Sáu đơn có mã khách `C1, C2, C1, C3, C4, C2`. Do đó:

- Khách duy nhất toàn bộ phạm vi: **4** (`C1, C2, C3, C4`).
- Khách duy nhất tại A: **3** (`C1, C2, C3`).
- Khách duy nhất tại B: **3** (`C1, C2, C4`).
- Khách duy nhất khi lọc **B + P1**: **2** (`C1, C2`).

Không cộng **3 + 3 = 6** rồi gọi là khách duy nhất toàn công ty; C1 và C2 xuất hiện ở cả hai cửa hàng. Measure `COUNT(DISTINCT customer_id)` cần được tính lại trong ngữ cảnh lọc hiện tại. Với dữ liệu thật, quy tắc xử lý mã khách `NULL`, mã trùng hoặc định danh thay đổi cần được thống nhất trước.

## 5. Phạm vi áp dụng bộ lọc: từ dữ liệu gốc đến visual

Từ “bộ lọc” có thể chỉ những cơ chế ở **các tầng khác nhau**, không nên coi chúng tương đương:

| Tầng / phạm vi | Ví dụ | Ảnh hưởng chính |
|---|---|---|
| **Nguồn hoặc pipeline** | Chỉ nạp giao dịch đã hạch toán; loại bản ghi thử nghiệm | Thay đổi **tập dữ liệu sẵn có** cho mô hình và khả năng truy vết |
| **Mô hình/quan hệ** | `dim_store` lọc `fact_sales` và `fact_stock_snapshot` | Quyết định **đường dữ liệu nhận bộ lọc** |
| **Báo cáo (report-level)** | Chỉ năm tài chính 2026 trên toàn báo cáo | Có hiệu lực lên các trang/visual thuộc phạm vi báo cáo theo cơ chế công cụ |
| **Trang (page-level)** | Trang “Miền Nam” chỉ hiển thị vùng được chọn | Có hiệu lực lên các visual trên trang đó |
| **Visual** | Bảng “Top 5 sản phẩm” có thêm điều kiện doanh thu dương | Có hiệu lực với visual đó, không tự động đổi mọi KPI khác |
| **Slicer và tương tác** | Người dùng chọn cửa hàng B, bấm cột trên biểu đồ | Tác động lên những visual được cấu hình nhận tương tác |
| **Trong measure** | Tính tỷ trọng doanh thu bằng cách bỏ riêng bộ lọc cửa hàng ở mẫu số | Có hiệu lực trong **biểu thức tính toán cụ thể** |
| **Phân quyền dòng (RLS hoặc tương đương)** | Trưởng vùng B chỉ được xem dữ liệu vùng được cấp phép | Giới hạn dữ liệu được phép truy cập; **không phải bộ lọc giao diện tự chọn** |

Trong Power BI, các khái niệm report/page/visual filter và slicer thường thể hiện trực tiếp trên giao diện. Tableau, Looker và Excel có các cơ chế tương ứng như bộ lọc trang tính/dashboard/Explore, slicer hoặc PivotTable, nhưng tên gọi và quy tắc tương tác không hoàn toàn giống nhau. Khi thiết kế, phải ghi **bộ lọc tác động lên thành phần nào, theo đường nào và có thể được người dùng bỏ chọn hay không**.

### 5.1. Ngữ cảnh lọc (filter context) của measure

**Filter context** là tập điều kiện mà công cụ sử dụng để tính measure tại thời điểm hiển thị: bộ lọc từ dimension, lựa chọn trên slicer, hàng/cột của visual, điều kiện được measure thêm/bớt và quy tắc bảo mật.

Ví dụ biểu đồ doanh thu theo cửa hàng:

| Cửa hàng (ngữ cảnh hàng của visual) | Doanh thu (nghìn đồng) |
|---|---:|
| A | 600 |
| B | 800 |
| **Tổng** | **1.400** |

Khi chọn ngày D02, cùng measure đó cho **A = 100, B = 650, tổng = 750**. Không cần viết hai công thức doanh thu riêng, vì công thức cộng được đánh giá lại trong ngữ cảnh mới. Để tỷ lệ phần trăm đúng, phải chỉ rõ mẫu số sẽ **giữ hay bỏ những bộ lọc nào**.

### 5.2. Phần trăm trong tổng: bỏ đúng bộ lọc, giữ phần còn lại

Trong Power BI/DAX, các measure minh họa:

~~~dax
DoanhThuThuan =
SUM(fact_sales[net_revenue_kvnd])

TyTrongDoanhThuTheoCuaHang =
DIVIDE(
    [DoanhThuThuan],
    CALCULATE(
        [DoanhThuThuan],
        REMOVEFILTERS(dim_store)
    )
)
~~~

Giả định tên cột `net_revenue_kvnd` thể hiện **nghìn đồng** như bảng ví dụ, và quan hệ dimension → fact được cấu hình đúng. Với visual theo cửa hàng và không lọc ngày/sản phẩm:

- A = 600 / 1.400 = **42,86%**.
- B = 800 / 1.400 = **57,14%**.

Nếu lọc thêm **P1**, công thức giữ bộ lọc sản phẩm trong mẫu số: A có 300 + 100 = **400**, B có 150 + 250 = **400**, tổng P1 = **800**; tỷ trọng mỗi cửa hàng là **50%**.

**Chú ý:** `REMOVEFILTERS(dim_store)` còn bỏ lựa chọn cửa hàng từ slicer, nếu có, khi tính mẫu số. Nếu nghiệp vụ hỏi “tỷ trọng trong **các cửa hàng người dùng đang chọn**”, cần công thức khác phù hợp, chẳng hạn dựa trên tập lựa chọn hiện hành. Không được chọn kỹ thuật bỏ lọc trước khi xác định ý nghĩa của “tổng”. Trong DAX, cú pháp dấu phân cách tham số cũng có thể thay đổi theo thiết lập vùng của môi trường sử dụng.

**Bộ lọc bảo mật không bị vô hiệu hóa chỉ vì measure bỏ bộ lọc phân tích.** Tuy nhiên, việc bảo vệ dữ liệu phải được cấu hình và kiểm thử ở tầng phân quyền thực tế; không dùng công thức measure như một biện pháp thay thế kiểm soát truy cập.

### 5.3. Bỏ lọc không giống bỏ dữ liệu nguồn

Giả sử pipeline đã loại vĩnh viễn đơn `CANCELLED` khỏi fact báo cáo. Một công thức bỏ bộ lọc cửa hàng trong measure sẽ **không thể lấy lại** các đơn bị loại từ pipeline. Tương tự, nếu đã ẩn hoặc tổng hợp chi tiết trước khi tải, dashboard không thể mở sâu đến bản ghi gốc nếu dữ liệu không còn ở lớp có quyền truy cập.

Vì vậy, hãy tách yêu cầu **“tập dữ liệu nào có thể phân tích”** khỏi yêu cầu **“trong tập đó người dùng đang chọn những gì”**.

## 6. Nhiều quan hệ ngày và vai trò của quan hệ active/inactive

Một bảng đơn hàng có thể có nhiều ngày: `order_date` (đặt), `posted_date` (hạch toán), `shipped_date` (giao). Chúng trả lời các câu hỏi khác nhau.

Giả sử một báo cáo cho phép:

- Đếm **đơn đặt trong tháng** theo `order_date`.
- Tính **doanh thu hạch toán trong tháng** theo `posted_date`.
- Đếm **đơn giao trong tháng** theo `shipped_date`.

Không thể dùng một slicer ngày và mặc định cả ba KPI đều đang dựa trên cùng “ngày” nếu chưa định nghĩa **vai trò của ngày**.

Trong Power BI, một đường quan hệ giữa dimension ngày và fact có thể là **active**, các đường bổ sung ở trạng thái **inactive** và chỉ được dùng trong measure có chỉ định phù hợp. Ví dụ minh họa khi quan hệ theo `order_date_key` là active:

~~~dax
DoanhThuTheoNgayGiao =
CALCULATE(
    [DoanhThuThuan],
    USERELATIONSHIP(
        fact_sales[shipped_date_key],
        dim_date[date_key]
    )
)
~~~

Đoạn mã chỉ minh họa cơ chế chọn vai trò ngày: phải có cột `shipped_date_key` và quan hệ tương ứng trong mô hình; riêng KPI doanh thu theo ngày giao còn cần nghiệp vụ xác nhận có hợp lý không. Nếu đơn chưa giao hoặc thiếu ngày giao, việc không xuất hiện trong nhóm ngày giao có thể đúng theo yêu cầu; cần chỉ rõ cách theo dõi nhóm này.

Một phương án khác là dùng **các dimension ngày theo vai trò** (ví dụ `dim_order_date`, `dim_ship_date`) khi muốn các bộ lọc ngày hoạt động đồng thời và độc lập. Lựa chọn phụ thuộc mức dễ hiểu của báo cáo, số vai trò ngày và khả năng hỗ trợ của công cụ.

## 7. Nhiều fact, bộ lọc chéo và quan hệ mơ hồ

### 7.1. Vì sao không nên JOIN trực tiếp hai fact?

Trong ví dụ, `fact_sales` có nhiều đơn ở cùng một ngày/cửa hàng/sản phẩm; `fact_stock_snapshot` có một bản chụp cho tổ hợp đó. Nếu dữ liệu thật có nhiều dòng bán **và** nhiều ảnh chụp trong ngày, JOIN thẳng hai fact theo ngày/cửa hàng/sản phẩm có thể tạo nhiều tổ hợp, làm **nhân bản doanh thu hoặc tồn kho**.

Thiết kế phù hợp là để hai fact **độc lập theo mức hạt**, cùng liên hệ với các dimension chuẩn. Nếu cần một bảng so sánh bán hàng và tồn kho theo ngày/cửa hàng/sản phẩm, hãy tổng hợp từng fact về cùng mức trước, rồi ghép kết quả đã tổng hợp trên khóa phù hợp. Đồng thời, tồn kho phải dùng quy tắc ảnh chụp đúng thời điểm thay vì SUM qua ngày.

### 7.2. Không dùng lọc ngược để thay thế phân tích “có giao dịch”

Câu hỏi **“Cửa hàng nào có phát sinh bán P2 ngày D01?”** khác câu **“Cửa hàng nào đang tồn P2 cuối ngày D01?”**. Câu đầu cần một chỉ số/sự hiện diện ở fact bán hàng; câu sau cần fact tồn kho. Một thiết kế bật lọc hai chiều khiến danh sách cửa hàng trong slicer chỉ còn những nơi có bán P2 có thể làm người dùng tưởng B không còn tồn kho P2.

Nếu thực sự cần chọn tập cửa hàng “có bán”, nên mô tả đó là một phép lọc có chủ đích và kiểm tra tác động của nó lên các visual khác; tránh biến nó thành tính chất ngầm của toàn mô hình.

### 7.3. Khoá không khớp và phần tử “không xác định”

Khi fact chứa `store_key = X` nhưng dimension không có X, quan hệ có thể khiến một số dữ liệu rơi vào nhóm trống, không xuất hiện khi lọc hoặc bị mất trong phép JOIN loại bỏ dòng không khớp. Không “sửa” bằng cách tự gán X thành A. Cần ghi số bản ghi không ánh xạ được, xử lý tại nguồn hoặc trong bảng đối chiếu có phê duyệt, rồi đối soát tổng trước/sau.

Quan hệ 1:* chỉ chính xác nếu **khóa phía một là duy nhất**, còn khóa tham chiếu phía nhiều phải khớp theo quy tắc. Lỗi mã trùng và lịch sử dimension là vấn đề chất lượng dữ liệu, không thể giải quyết chỉ bằng việc đổi hướng bộ lọc.

## 8. Cách hiện thực trong công cụ báo cáo

| Công cụ | Vị trí/cơ chế thường gặp | Điều cần kiểm tra |
|---|---|---|
| **Excel / Power Pivot** | Data Model với quan hệ giữa bảng; PivotTable và slicer lọc bảng tổng hợp | Cột khóa phía lookup là duy nhất, slicer kết nối đúng Pivot, measure được tính ở grain phù hợp; tránh nối bảng bằng thao tác sao chép làm tăng dòng |
| **Power BI** | Model view: cardinality, cross-filter direction, active/inactive relationship; DAX measure với filter context; filter ở report/page/visual | Mô hình 1:* và hướng Single/Both, đường lọc mơ hồ, tương tác giữa visual, REMOVEFILTERS/USERELATIONSHIP, quyền RLS |
| **Tableau** | Logical relationships, physical joins khi dùng, bộ lọc worksheet/dashboard và hành vi “apply to worksheets” | Relationship và join không giống nhau; kiểm tra mức hạt, lựa chọn bản ghi, phạm vi áp dụng filter, số tổng khi đổi mức chi tiết |
| **Looker** | View/Explore, các join, dimension/measure trong LookML, bộ lọc Explore và dashboard | Khai báo cardinality/relationship đúng, khóa chính, fanout, cách measure được tổng hợp, phạm vi filter của từng tile |

Không có quy tắc kỹ thuật duy nhất có thể sao chép nguyên xi giữa các nền tảng. Một báo cáo Power BI có cơ chế quan hệ active/inactive không tương đương hoàn toàn với mô hình relationship trong Tableau hoặc cấu trúc join của Explore trong Looker. Cần bắt đầu từ **hợp đồng ngữ nghĩa**: bộ lọc nào, đi qua bảng nào, với kết quả mong đợi là gì; sau đó cấu hình đúng theo nền tảng.

### 8.1. Minh họa SQL cho ngữ cảnh lọc

SQL có thể mô tả logic bộ lọc cho một báo cáo cố định, trước khi chuyển thành measure có khả năng thay đổi theo slicer:

~~~sql
-- Giả định fact_sales ở mức một dòng/đơn và các dim_key duy nhất.
SELECT
    s.store_key,
    SUM(f.net_revenue_kvnd) AS net_revenue_kvnd,
    COUNT(*) AS completed_orders
FROM fact_sales AS f
JOIN dim_store AS s
  ON f.store_key = s.store_key
JOIN dim_date AS d
  ON f.date_key = d.date_key
JOIN dim_product AS p
  ON f.product_key = p.product_key
WHERE d.calendar_date = DATE '2026-11-02'
  AND s.store_key = 'B'
GROUP BY s.store_key;
-- Kết quả: B | 650 | 2
~~~

Nếu lọc thêm `p.product_key = 'P1'`, kết quả thành **B | 250 | 1**. Truy vấn chỉ minh họa cho fact bán hàng; tồn kho cần truy vấn riêng tại đúng ngày snapshot và không được JOIN vào fact bán hàng để tính tổng. Với nguồn thực tế, trạng thái giao dịch, tiền tệ và quyền truy cập còn cần được áp dụng theo chính sách.

## 9. Quy trình thiết kế và kiểm thử trước khi phát hành

Thực hiện theo trình tự:

1. **Chốt câu hỏi kinh doanh và KPI:** báo cáo cần doanh thu theo ngày bán hay ngày hạch toán, tồn kho cuối kỳ hay bình quân, khách duy nhất theo cửa hàng hay toàn công ty?
2. **Ghi mức hạt:** mỗi bảng một dòng biểu thị gì, khóa và tổ hợp khóa nào phải duy nhất.
3. **Vẽ đường quan hệ:** ưu tiên dimension → fact với các khóa dùng chung; đánh dấu mọi đường nhiều-nhiều, vai trò ngày và trường hợp SCD.
4. **Chốt phạm vi lọc:** bộ lọc nào áp dụng toàn báo cáo/trang/visual, bộ lọc nào chỉ dùng cho một measure và điều kiện bảo mật nào không được bỏ.
5. **Định nghĩa measure trong ngữ cảnh:** cộng được, bán cộng được, distinct count hoặc tỷ lệ phải dùng phép tổng hợp thích hợp; ghi rõ có giữ/bỏ các bộ lọc trong mẫu số hay không.
6. **Kiểm thử số liệu mẫu:** dùng trường hợp có giao dịch, không có giao dịch nhưng có tồn kho, khách xuất hiện nhiều nhóm, khóa không khớp và nhiều ngày chốt.
7. **Đối soát và phát hành:** kiểm tra số nguồn, tổng fact, tổng visual và các lựa chọn slicer; ghi phiên bản định nghĩa, lịch cập nhật và người chấp thuận.

### Bộ tiêu chí nghiệm thu mẫu

| Kiểm tra | Kết quả kỳ vọng |
|---|---|
| `dim_store.store_key`, `dim_product.product_key`, `dim_date.date_key` | Không trùng khóa phía một; mọi bản ghi fact có đường ánh xạ hợp lệ hoặc nằm trong danh sách ngoại lệ |
| Không áp dụng bộ lọc | Doanh thu **1.400 nghìn đồng**, 6 đơn; tồn kho cuối D02 = **69 sản phẩm** |
| Bộ lọc B + D02 | Doanh thu **650 nghìn đồng**, 2 đơn; tồn kho **40 sản phẩm** |
| Bộ lọc D01 + P2, không chọn cửa hàng | Doanh thu **200 nghìn đồng**; tồn kho **35 sản phẩm**, gồm B vẫn còn 15 |
| Lọc P1 và xem tỷ trọng theo cửa hàng | A **50%**, B **50%** trong tổng doanh thu P1 |
| Khách duy nhất toàn bộ | **4**, không dùng kết quả 3 + 3 theo cửa hàng |
| Chọn cả D01 và D02 cho tồn cuối kỳ | **69**, không phải 75 + 69 = 144 |
| Phân quyền theo cửa hàng B | Người dùng chỉ được xem dữ liệu được cấp quyền; slicer hay xuất dữ liệu không được làm lộ A |

Khi kết quả bất thường, kiểm tra lần lượt **bộ lọc ẩn trên visual**, quan hệ, chiều truyền lọc, mức hạt, measure, trạng thái tải dữ liệu và quyền truy cập. Việc một thẻ KPI khớp ở trạng thái không lọc chưa đủ chứng minh mô hình đúng: lỗi thường xuất hiện sau khi chọn nhiều chiều cùng lúc.

## 10. Bài thực hành

Dùng các bảng dữ liệu **giả định** ở mục 4; không cần truy cập hệ thống ngoài.

1. Vẽ mô hình gồm ba dimension và hai fact. Ghi **cardinality** và hướng lọc cho mỗi đường. Giải thích vì sao không nối trực tiếp `fact_sales` với `fact_stock_snapshot`.
2. Khi chọn **D02 + B**, tính doanh thu, số đơn và tồn kho; tiếp tục chọn **P1** và tính lại.
3. Khi chọn **D01 + P2**, tính doanh thu và tồn kho **toàn công ty**. Nếu hệ thống hiển thị tồn kho 20 thay vì 35, bạn sẽ kiểm tra những thiết lập nào?
4. Tính tỷ trọng doanh thu của A và B trên toàn kỳ; sau đó tính tỷ trọng **chỉ cho P1**. Nêu rõ bộ lọc nào giữ lại ở mẫu số.
5. Đếm khách duy nhất theo hai cửa hàng và toàn công ty. Giải thích vì sao các chỉ số theo nhóm không cộng được trong dữ liệu này.
6. Viết một tiêu chí nghiệm thu để bảo đảm người chỉ có quyền xem cửa hàng B không nhìn được dữ liệu A, kể cả khi thay đổi bộ lọc hoặc xuất dữ liệu.

### Gợi ý tự đối chiếu

- Mỗi dimension có khóa duy nhất ở phía **1** và liên hệ với từng fact ở phía **\***. Dùng hướng lọc dimension → fact; hai fact có mức hạt khác nhau.
- D02 + B: **650 nghìn đồng**, **2 đơn**, **40 sản phẩm tồn**. Thêm P1: **250 nghìn đồng**, **1 đơn**, **28 sản phẩm tồn**.
- D01 + P2: doanh thu **200 nghìn đồng**, tồn kho **20 + 15 = 35 sản phẩm**. Nếu thiếu 15 của B, kiểm tra lọc ngược từ fact bán, đường lọc mơ hồ, bộ lọc visual và measure.
- Toàn kỳ: A chiếm **600/1.400 = 42,86%**, B **800/1.400 = 57,14%**. Với P1: A = 400/800 = **50%**, B = 400/800 = **50%**; mẫu số bỏ bộ lọc cửa hàng nhưng **giữ P1**.
- Khách duy nhất A = **3**, B = **3**, toàn công ty = **4** vì C1 và C2 mua ở cả hai nơi.
- Kiểm thử vai trò B: khi mở trang, dùng slicer và xuất danh sách, tập bản ghi được phép truy cập luôn chỉ thuộc B; phải kiểm thử với danh tính/vai trò thực tế được cấu hình, không chỉ ẩn một visual.

## Ghi nhớ

**Quan hệ quyết định bảng nào liên kết; hướng lọc quyết định điều kiện được truyền theo đường nào; phạm vi lọc quyết định thành phần và phép tính nào chịu ảnh hưởng.** Thiết kế mô hình BI đáng tin bắt đầu từ mức hạt và khóa duy nhất, ưu tiên chiều dimension → fact có thể giải thích, quản lý rõ nhiều-nhiều và nhiều vai trò ngày, rồi thử nghiệm từng ngữ cảnh trên dữ liệu đã biết đáp án. Khi kết hợp cấu hình đúng với định nghĩa KPI, kiểm soát quyền và đối soát số liệu, lớp ngữ nghĩa mới giúp bảng tính và dashboard đưa ra cùng một câu trả lời kinh doanh khi người dùng thay đổi bộ lọc.

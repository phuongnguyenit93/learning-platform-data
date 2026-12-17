# Phân biệt cột tính toán, số đo và phép tính tại thời điểm truy vấn

## 1. Vì sao ba cách tính này dễ bị nhầm lẫn?

Khi xây báo cáo **Business Intelligence (BI)**, một nhóm có thể tạo cột **GiaTriThuanVND** trong bảng giao dịch, nhóm khác tạo measure **DoanhThuThuan** trong Power BI, còn một người dùng tạo phép tính “tỷ trọng doanh thu” trực tiếp trên bảng kết quả của Tableau hoặc Looker. Tất cả đều sử dụng công thức, nhưng **đối tượng được tính, thời điểm tính, mức tổng hợp và khả năng tái sử dụng** không giống nhau.

Nếu chọn sai nơi tính, kết quả có thể không đổi khi người dùng chọn cửa hàng, tỷ lệ bị cộng không hợp lệ, doanh thu bị nhân đôi sau khi join, hoặc báo cáo Excel và dashboard cho các con số khác nhau. Một lỗi đặc biệt phổ biến là **tính tỷ lệ ở từng dòng rồi lấy trung bình**, trong khi KPI đúng cần tính lại từ **tổng tử số và tổng mẫu số** trong ngữ cảnh hiện tại.

Bài thuộc chương **Lớp ngữ nghĩa**, module **BUSINESS_INTELLIGENCE**. Mục tiêu của module là chuẩn hóa chỉ số, mô hình dữ liệu, bảng tính và dashboard, kiểm tra số liệu và cập nhật báo cáo đáng tin cậy bằng **Excel, Power BI, Tableau hoặc Looker**. Vì vậy bài tập trung vào việc quyết định **đặt phép tính ở đâu** để có kết quả đúng, hiệu quả và nhất quán giữa các báo cáo.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **cột tính toán** (*calculated column*), **số đo/measure** và **phép tính tại thời điểm truy vấn** (*query-time calculation*) theo độ hạt, ngữ cảnh và vòng đời kết quả.
2. Giải thích vì sao **measure thường được tính khi truy vấn** nhưng vẫn khác về vai trò với **phép tính tạm chỉ sống trong một biểu đồ/bảng kết quả**.
3. Chọn đúng công thức cho **doanh thu thuần, số đơn, AOV, tỷ lệ giảm giá, tỷ trọng và tổng lũy kế**.
4. Phân tích **row context** và **filter context** ở mức đủ để tránh những lỗi DAX phổ biến.
5. Kiểm tra kết quả khi người dùng lọc theo tháng, cửa hàng và khi thay đổi chiều nhóm.
6. Đề xuất quy tắc quản trị, tái sử dụng và kiểm thử phép tính trong lớp ngữ nghĩa.

## 2. Đặt phép tính vào đúng tầng của hệ thống

Một hệ thống báo cáo có thể đi qua các tầng sau:

~~~mermaid
flowchart LR
    A["Nguồn giao dịch"] --> B["Làm sạch / tích hợp"]
    B --> C["Kho dữ liệu và bảng fact"]
    C --> D["Mô hình ngữ nghĩa"]
    D --> E["Truy vấn theo bộ lọc"]
    E --> F["Kết quả tổng hợp"]
    F --> G["Bảng / biểu đồ / xuất file"]
    B -. "Biến đổi lưu thành cột" .-> C
    D -. "Định nghĩa measure" .-> E
    F -. "Phép tính trên kết quả" .-> G
~~~

Ở từng tầng có các kiểu công thức khác nhau:

- **Biến đổi nguồn/tầng chuẩn hóa:** ví dụ tạo cột giá trị thuần từ giá gốc và giảm giá. Dữ liệu có thể được lưu vật lý vào warehouse, hoặc được định nghĩa qua view rồi tính khi được đọc.
- **Cột tính toán trong mô hình:** ví dụ cột DAX được tính theo từng dòng và thường lưu trong mô hình Import sau khi refresh. Kết quả từng dòng không tự thay đổi chỉ vì người dùng chọn slicer.
- **Measure trong semantic layer:** ví dụ tổng giá trị thuần theo cửa hàng, tháng hay vùng. Công thức được định nghĩa một lần và **đánh giá theo ngữ cảnh lọc của truy vấn hiện tại**.
- **Phép tính tại truy vấn/hiển thị:** ví dụ tính tỷ trọng từng dòng kết quả hoặc tổng lũy kế trên các tháng đang hiển thị; có thể là SQL biểu thức lúc chạy, Tableau table calculation, Looker table calculation hoặc visual calculation tùy nền tảng.

**Lưu ý quan trọng về thuật ngữ:** “phép tính tại thời điểm truy vấn” là khái niệm **rộng**. Measure cũng thường được đánh giá **tại thời điểm truy vấn**. Khi phân biệt ba mục trong bài, ta gọi nhóm thứ ba là **phép tính trực tiếp trong truy vấn hoặc trên kết quả truy vấn, chưa nhất thiết được quản trị như một measure dùng chung**. Không coi đây là ba nhóm loại trừ nhau về mặt thời gian.

## 3. Bảng so sánh cốt lõi

| Tiêu chí | Cột tính toán (*calculated column*) | Measure (*số đo*) | Phép tính tạm tại truy vấn/kết quả |
|---|---|---|---|
| **Đối tượng thường trả về** | Giá trị cho **mỗi dòng** ở độ hạt bảng. | Giá trị tổng hợp hoặc vô hướng trong một **ngữ cảnh lọc**. | Biểu thức cho bản ghi truy vấn, nhóm tổng hợp, hàng/ô hiển thị hoặc bảng kết quả. |
| **Thời điểm đánh giá điển hình** | Khi nạp/refresh mô hình Import; một số loại cột ở nguồn/view được tính khi đọc. | Khi truy vấn báo cáo đánh giá measure theo bộ lọc. | Khi SQL chạy, khi trực quan hóa tính toán hoặc sau khi đã nhận kết quả tổng hợp. |
| **Thay đổi theo slicer?** | **Giá trị của một dòng** thường giữ nguyên; bộ lọc thay đổi **dòng nào được dùng**. | Có, nếu slicer tác động tới filter context và measure không cố ý bỏ lọc. | Tùy ngữ cảnh truy vấn, tập hàng trả về và quy tắc tính của công cụ. |
| **Đơn vị tính** | Theo một dòng, ví dụ VND/đơn. | Theo nhóm, ví dụ VND/tháng/cửa hàng, % trên tập đang lọc. | Theo câu truy vấn hoặc ô biểu đồ, có thể phụ thuộc sort/partition. |
| **Lưu trữ** | Có thể chiếm bộ nhớ/dung lượng nếu vật hóa; tùy loại mô hình và nguồn. | Thường lưu **định nghĩa** chứ không lưu sẵn mọi kết quả cho mọi tổ hợp lọc. | Có thể không lưu kết quả ngoài phiên truy vấn/hiển thị; cũng có thể vật hóa nếu thiết kế chỉ định. |
| **Tái sử dụng** | Nhiều công thức có thể dựa trên cột đó. | Thường là thành phần trung tâm của semantic layer dùng chung. | Có thể chỉ tồn tại trong một báo cáo, SQL hoặc biểu đồ. |
| **Ví dụ** | Tiền thuần dòng = giá gốc − giảm giá. | Tổng tiền thuần = SUM; AOV = tổng tiền / số đơn. | Tỷ trọng trên nhóm đang hiển thị, xếp hạng hoặc running total theo thứ tự hiển thị. |
| **Rủi ro** | Tính ở sai grain, tốn lưu trữ, không phản ánh bộ lọc trong công thức từng dòng. | Ngữ cảnh lọc sai, quan hệ nhiều-nhiều, mẫu số sai. | Phụ thuộc tập kết quả/sắp xếp, khó quản trị nhất quán giữa các biểu đồ. |

Bảng mô tả hành vi **phổ biến**, không phải cam kết cho mọi connector/chế độ. Ví dụ, **Power BI Import** thường lưu cột DAX tính toán, còn **DirectQuery** có các hạn chế và cách thực thi khác; **SQL computed column** có thể là cột tính khi đọc hoặc cột vật hóa tùy cơ sở dữ liệu. Khi triển khai thật phải kiểm tra ngữ nghĩa cụ thể của nền tảng.

## 4. Khái niệm nền: độ hạt, ngữ cảnh dòng và ngữ cảnh lọc

### 4.1. Độ hạt (*grain*) quyết định công thức có nghĩa hay không

Độ hạt là câu trả lời cho câu hỏi **một dòng đại diện cho điều gì**.

- **Fact đơn hàng:** một dòng cho một đơn; **order_id** có thể là khóa duy nhất.
- **Fact dòng hàng:** một dòng cho một sản phẩm trong đơn; **order_id** có thể lặp; khóa thường là **order_id + line_id**.
- **Bảng tổng hợp tháng:** một dòng cho một cửa hàng × một tháng.
- **Bảng chiều:** một dòng cho một cửa hàng hiện tại, hoặc nhiều phiên bản lịch sử có ngày hiệu lực.

Cột **GiaTriDon** của bảng một dòng/đơn có thể cộng theo đơn hợp lệ. Nếu đem nguyên cột đó sang bảng dòng hàng, giá trị đơn có thể bị lặp trên các dòng sản phẩm; measure **SUM(GiaTriDon)** sẽ cộng thừa. **Công thức đúng không cứu được mô hình sai độ hạt.**

### 4.2. Row context là gì?

**Row context** là bối cảnh để biểu thức truy cập giá trị **của dòng đang được xét**. Trong cột DAX tính toán, công thức:

~~~dax
NetVND = Sales[gross_vnd] - Sales[discount_vnd]
~~~

được hiểu theo từng dòng bảng **Sales**. Nếu dòng có **gross_vnd = 1.200.000** và **discount_vnd = 200.000**, giá trị cột cho dòng đó là **1.000.000 VND**.

Các hàm lặp như **SUMX** cũng tạo bối cảnh đánh giá biểu thức từng dòng khi tính tổng. Tuy nhiên, đừng nhầm **row context** với **filter context** hoặc mặc định một row context tự lọc mọi bảng liên quan.

### 4.3. Filter context là gì?

**Filter context** là tập điều kiện đang áp dụng khi đánh giá một biểu thức tổng hợp, do slicer, bộ lọc trang, chiều nhóm, quan hệ mô hình, RLS hoặc hàm DAX tạo ra. Ví dụ:

- Dashboard không lọc: measure doanh thu tổng hợp **tất cả cửa hàng và tháng trong phạm vi truy cập**.
- Chọn **cửa hàng A**: measure tính lại trên các đơn của cửa hàng A.
- Chọn **tháng 01**: measure tính lại trên tập đơn tháng 01.
- Chọn cả **cửa hàng A và tháng 01**: chỉ còn giao dịch giao nhau của hai điều kiện.

Một measure có thể cố ý **giữ hoặc xóa một số bộ lọc** bằng các hàm như **CALCULATE** và **REMOVEFILTERS**, nhưng hành vi đó phải có mục đích và được tài liệu hóa. Bộ lọc do phân quyền an toàn không thể được coi là một tùy chọn giao diện tùy ý xóa bỏ.

## 5. Ví dụ xuyên suốt: dữ liệu đơn hàng đã chuẩn hóa

Một cửa hàng trực tuyến giả định có sáu đơn hàng đã thanh toán hợp lệ trong tháng 01 và 02 năm 2026. Mỗi dòng là **một đơn duy nhất**, không có hoàn tiền hay thay đổi sau chốt kỳ. Tất cả số tiền là **VND**, giảm giá là số đã áp dụng và đã trừ vào giá trị thực thanh toán. Tháng sử dụng kỳ lịch theo múi giờ **Asia/Ho_Chi_Minh**.

| order_id | store_id | Ky | gross_vnd | discount_vnd | qty |
|---|---|---|---:|---:|---:|
| O101 | A | 2026-01 | 1.200.000 | 200.000 | 2 |
| O102 | A | 2026-01 | 500.000 | 0 | 1 |
| O103 | B | 2026-01 | 900.000 | 100.000 | 3 |
| O104 | B | 2026-01 | 800.000 | 100.000 | 1 |
| O105 | A | 2026-02 | 800.000 | 0 | 2 |
| O106 | B | 2026-02 | 500.000 | 100.000 | 1 |

**Định nghĩa nghiệp vụ minh họa:**

- **Giá trị thuần một đơn** = giá gốc đơn − giảm giá đã áp dụng.
- **Doanh thu thuần vận hành** = tổng giá trị thuần của các đơn đủ điều kiện đang chọn; không mặc nhiên là doanh thu kế toán.
- **Số đơn** = số **order_id duy nhất** ở tập đủ điều kiện.
- **AOV** (*Average Order Value*) = doanh thu thuần / số đơn; chỉ tính khi số đơn khác 0.
- **Tỷ lệ giảm giá** = tổng giảm giá / tổng giá gốc trên cùng tập đơn; không phải trung bình tỷ lệ từng đơn.
- **Tỷ trọng doanh thu** = doanh thu một nhóm / doanh thu của toàn bộ tập nhóm tham chiếu được xác định rõ.

### 5.1. Tạo cột tính toán theo từng đơn

| order_id | gross_vnd | discount_vnd | NetVND = gross − discount |
|---|---:|---:|---:|
| O101 | 1.200.000 | 200.000 | **1.000.000** |
| O102 | 500.000 | 0 | **500.000** |
| O103 | 900.000 | 100.000 | **800.000** |
| O104 | 800.000 | 100.000 | **700.000** |
| O105 | 800.000 | 0 | **800.000** |
| O106 | 500.000 | 100.000 | **400.000** |

Giá trị **NetVND** của O101 là **1.000.000 VND** dù người xem lọc tháng 01, tháng 02 hoặc chỉ cửa hàng A. Nếu O101 bị lọc khỏi tập kết quả thì nó **không đóng góp vào tổng**, nhưng giá trị từng dòng không trở thành một công thức mới.

### 5.2. Tổng kiểm soát trước khi tạo measure

~~~text
Tháng 01:
  Gross    = 1.200.000 + 500.000 + 900.000 + 800.000 = 3.400.000
  Discount =   200.000 +       0 + 100.000 + 100.000 =   400.000
  Net      = 3.400.000 - 400.000 = 3.000.000 VND
  Orders   = 4
  AOV      = 3.000.000 / 4 = 750.000 VND/đơn

Tháng 02:
  Gross    = 800.000 + 500.000 = 1.300.000
  Discount =       0 + 100.000 =   100.000
  Net      = 1.300.000 - 100.000 = 1.200.000 VND
  Orders   = 2
  AOV      = 1.200.000 / 2 = 600.000 VND/đơn

Toàn kỳ:
  Gross    = 4.700.000 VND
  Discount =   500.000 VND
  Net      = 4.200.000 VND
  Orders   = 6
  Quantity = 10
  AOV      = 4.200.000 / 6 = 700.000 VND/đơn
~~~

Đây là bộ giá trị **đã tính độc lập** để kiểm chứng mọi công thức trên công cụ BI; không lấy kết quả dashboard làm “chuẩn” khi đang đánh giá dashboard.

## 6. Cột tính toán: khi phép biến đổi gắn với từng dòng

### 6.1. Khi nào nên dùng?

Cột tính toán phù hợp khi cần giá trị thuộc **một dòng có định nghĩa ổn định**, ví dụ:

- Giá trị thuần của từng đơn từ hai cột tiền cùng độ hạt.
- Nhóm kích thước sản phẩm dựa trên thông số vật lý của từng sản phẩm.
- Chuẩn hóa mã cửa hàng theo bảng ánh xạ đã phê duyệt.
- Trường phục vụ **nhóm, nhãn, quan hệ hoặc bộ lọc** mà công cụ yêu cầu lưu dưới dạng cột.
- Cột kỳ **YYYY-MM** từ ngày sự kiện, khi đã thống nhất múi giờ và lịch.

Những phép biến đổi thường được nhiều báo cáo sử dụng nên cân nhắc làm sớm trong **tầng chuẩn hóa hoặc warehouse** để mọi công cụ dùng chung. Chỉ tạo cột ở semantic model khi hợp lý về trách nhiệm, hiệu năng và quyền thay đổi.

### 6.2. Ví dụ DAX calculated column trong Power BI

Giả sử **Sales** là bảng Import có một dòng/đơn và hai cột tiền kiểu số.

~~~dax
-- Calculated column: đánh giá theo từng dòng Sales
NetVND = Sales[gross_vnd] - Sales[discount_vnd]
~~~

Nếu nguồn có **null** hoặc một giá trị không hợp lệ, phải xác định cách xử lý từ trước. Đừng tự thay mọi giá trị thiếu bằng 0 khiến báo cáo đánh đồng **“chưa biết”** với **“thực sự bằng 0”**.

Trong mô hình Import, kết quả của cột DAX tính toán thường được tính ở **lần xử lý/refresh dữ liệu** và lưu trong mô hình. Khi dữ liệu hoặc công thức thay đổi, cần quá trình tính lại tương ứng. Trong **DirectQuery**, một số công thức/tính năng cột có giới hạn và có thể được đẩy xuống nguồn; vì vậy không thể khẳng định mọi loại calculated column đều có cơ chế lưu giống Import.

### 6.3. Cột nào không nên tạo như một giá trị cố định?

Giả sử người dùng muốn **“tỷ trọng doanh thu của cửa hàng trong nhóm cửa hàng đang lọc”**. Nếu tạo cột tỷ trọng từng đơn bằng cách chia cho tổng toàn bộ dữ liệu lúc refresh, mẫu số đó **không tự thay đổi** khi người xem chọn tháng 02 hay một vùng cửa hàng. Kết quả sẽ không trả lời câu hỏi mới.

Tương tự, **AOV theo tháng hoặc cửa hàng** không phải thuộc tính của một đơn. Một cột có tên **AOV** lưu tại dòng đơn hàng dễ gây hiểu nhầm, trừ khi nó được định nghĩa đặc biệt cho một mục đích row-level khác (và khi đó không nên dùng tên KPI AOV).

### 6.4. Chi phí và bảo trì

Cột vật hóa có thể làm tăng dung lượng mô hình, thời gian refresh, độ phức tạp phụ thuộc, đặc biệt với cột có nhiều giá trị khác nhau. Không có nghĩa **mọi cột** đều nên thay bằng measure: cột dùng làm **khóa, nhãn phân nhóm hoặc điều kiện join** có vai trò khác một giá trị tổng hợp. Hãy đo tác động thực tế trên dung lượng và thời gian truy vấn thay vì áp dụng khẩu hiệu “cột luôn chậm” hoặc “measure luôn nhanh”.

## 7. Measure: định nghĩa dùng lại, đánh giá theo filter context

### 7.1. Tạo measures trên bảng Sales

Các công thức dưới đây minh họa trong DAX, dùng bảng **Sales** đã chuẩn hóa và cột **NetVND** ở mục trước:

~~~dax
-- Measures (tạo ở chế độ New measure)
Net Sales = SUM(Sales[NetVND])

Orders = DISTINCTCOUNT(Sales[order_id])

AOV = DIVIDE([Net Sales], [Orders])

Gross Sales = SUM(Sales[gross_vnd])

Discount Value = SUM(Sales[discount_vnd])

Discount Rate = DIVIDE([Discount Value], [Gross Sales])
~~~

**DIVIDE** trả kết quả xử lý trường hợp chia cho 0 theo cơ chế của DAX (nếu không truyền giá trị thay thế, mặc định là BLANK). Cần thống nhất hành vi hiển thị BLANK, “không đủ mẫu số” hay 0 theo quy tắc nghiệp vụ; không dùng tỷ lệ 0 để che trường hợp không có đơn.

Measure **Net Sales** không lưu sẵn một số duy nhất **4.200.000** cho mọi tình huống. Khi biểu đồ nhóm theo tháng hoặc cửa hàng, công cụ sẽ đánh giá **cùng định nghĩa** trong những bộ lọc tương ứng.

### 7.2. Nếu không muốn lưu cột NetVND

Có thể định nghĩa measure trực tiếp bằng iterator **SUMX**:

~~~dax
Net Sales Without Column =
    SUMX(
        Sales,
        Sales[gross_vnd] - Sales[discount_vnd]
    )
~~~

**SUMX** tính biểu thức giá trị thuần cho từng dòng **Sales còn nằm trong filter context**, rồi cộng các kết quả. Với bộ dữ liệu ví dụ, nếu chỉ chọn tháng 01 thì phép đo trả **3.000.000 VND**.

Công thức kiểu **SUM(Sales[gross_vnd] - Sales[discount_vnd])** không hợp lệ trong DAX vì **SUM** yêu cầu tham chiếu một cột, không nhận một biểu thức hiệu hai cột. Có thể dùng **SUMX** hoặc hai tổng trừ nhau:

~~~dax
Net Sales Using Sums =
    SUM(Sales[gross_vnd]) - SUM(Sales[discount_vnd])
~~~

Trên bộ dữ liệu này, hai cách tương đương vì **gross** và **discount** có cùng độ hạt, cùng tập dòng và không có xử lý ngoại lệ khác nhau. Trong hệ thống thật, nếu logic có điều kiện theo từng dòng, quy đổi tiền tệ, hoàn tiền hoặc null theo quy tắc đặc biệt, phải kiểm chứng trước khi coi chúng tương đương.

### 7.3. Kết quả theo bộ lọc minh họa

| Ngữ cảnh của visual | Net Sales | Orders | AOV |
|---|---:|---:|---:|
| **Toàn bộ** | **4.200.000** | 6 | **700.000** |
| **Chỉ tháng 01** | **3.000.000** | 4 | **750.000** |
| **Chỉ tháng 02** | **1.200.000** | 2 | **600.000** |
| **Chỉ cửa hàng A** | **2.300.000** | 3 | **766.666,67** |
| **Chỉ cửa hàng B** | **1.900.000** | 3 | **633.333,33** |
| **A và tháng 01** | **1.500.000** | 2 | **750.000** |
| **B và tháng 02** | **400.000** | 1 | **400.000** |

Đơn vị của **Net Sales** là VND; **AOV** là VND/đơn. Giá trị AOV hiển thị được làm tròn tới hai chữ số sau dấu thập phân. Hãy phân biệt **cột NetVND** không đổi ở từng dòng với **measure Net Sales** thay đổi theo tập dòng đang được chọn.

### 7.4. Vì sao không cộng hay lấy trung bình AOV của các nhóm?

Tại tháng 01, AOV là **750.000 VND/đơn**; tháng 02 là **600.000 VND/đơn**. Lấy trung bình hai con số:

~~~text
AOV trung bình hai tháng (không trọng số)
  = (750.000 + 600.000) / 2
  = 675.000 VND/đơn  (KHÔNG phải AOV toàn kỳ)

AOV toàn kỳ đúng
  = (3.000.000 + 1.200.000) / (4 + 2)
  = 4.200.000 / 6
  = 700.000 VND/đơn
~~~

Hai tháng có **số đơn khác nhau**, nên không thể bình quân các mức AOV một cách không trọng số. Measure đúng là **DIVIDE([Net Sales], [Orders])**; khi tổng hợp, nó **tính lại từ hai số đo thành phần** theo filter context mới.

### 7.5. Tỷ lệ giảm giá cũng cần mẫu số cùng phạm vi

~~~text
Tháng 01 = 400.000 / 3.400.000 ≈ 11,76%
Tháng 02 = 100.000 / 1.300.000 ≈  7,69%
Toàn kỳ  = 500.000 / 4.700.000 ≈ 10,64%
~~~

Trung bình không trọng số hai tỷ lệ tháng là khoảng **9,73%**, không phải tỷ lệ toàn kỳ **10,64%**. Trong semantic layer, hãy lưu hoặc tính được **tử số và mẫu số** để tái tổng hợp đúng.

## 8. Phép tính tại truy vấn: phải chỉ rõ giai đoạn và tập dữ liệu

### 8.1. SQL tính biểu thức tại lúc chạy

Một truy vấn SQL có thể vừa tạo biểu thức theo từng dòng, vừa tổng hợp theo nhóm tại thời điểm chạy mà **không ghi kết quả thành cột vật lý**:

~~~sql
-- SQL minh họa (cú pháp kiểu PostgreSQL)
SELECT
    store_id,
    sale_month,
    SUM(gross_vnd - discount_vnd) AS net_sales_vnd,
    COUNT(DISTINCT order_id) AS orders,
    SUM(gross_vnd - discount_vnd) * 1.0
        / NULLIF(COUNT(DISTINCT order_id), 0) AS aov_vnd
FROM sales
GROUP BY store_id, sale_month
ORDER BY store_id, sale_month;
~~~

Ở đây:

- Biểu thức **gross_vnd - discount_vnd** được tính trong truy vấn trên các dòng đầu vào.
- **SUM** và **COUNT(DISTINCT)** tạo giá trị ở **độ hạt cửa hàng × tháng**.
- Biểu thức chia tạo AOV **sau khi các thành phần được tổng hợp**.
- **NULLIF** tránh phép chia cho 0. Cách dùng **1.0** nhằm tránh chia nguyên trong một số hệ quản trị; hành vi kiểu số cụ thể vẫn cần xác minh theo hệ thống.

Nếu tạo **view** từ truy vấn trên, định nghĩa có thể được tái sử dụng nhưng kết quả thường được tính khi đọc view (trừ khi có cơ chế vật hóa riêng). Nếu ghi kết quả vào bảng tổng hợp bằng một tác vụ ETL thì nó lại được **vật hóa** tại thời điểm chạy ETL. **Một công thức SQL không tự xác định thời điểm lưu trữ; kiến trúc gọi công thức mới quyết định.**

### 8.2. Phép tính từ kết quả đã tổng hợp

Giả sử cần tính **tỷ trọng doanh thu cửa hàng trong tháng 02**. Bảng nhóm được tạo trước:

| store_id | Net Sales tháng 02 |
|---|---:|
| A | 800.000 |
| B | 400.000 |
| **Tổng** | **1.200.000** |

Phép tính trên kết quả nhóm:

~~~text
Tỷ trọng A = 800.000 / 1.200.000 = 66,67%
Tỷ trọng B = 400.000 / 1.200.000 = 33,33%
~~~

Ví dụ SQL với window function:

~~~sql
WITH by_store AS (
    SELECT
        store_id,
        SUM(gross_vnd - discount_vnd) AS net_sales_vnd
    FROM sales
    WHERE sale_month = DATE '2026-02-01'
    GROUP BY store_id
)
SELECT
    store_id,
    net_sales_vnd,
    CAST(net_sales_vnd AS DECIMAL(18, 2))
      / NULLIF(SUM(net_sales_vnd) OVER (), 0) AS share_of_month
FROM by_store
ORDER BY store_id;
~~~

Kết quả minh họa **share_of_month** khoảng **0,6667** và **0,3333**. Mẫu số phụ thuộc **tập nhóm còn trong bảng by_store**. Nếu lọc bớt cửa hàng trước khi tính, mẫu số có thể thay đổi; nếu nghiệp vụ yêu cầu chia cho **toàn vùng kể cả cửa hàng bị ẩn trong visual**, phải định nghĩa mẫu số ở phạm vi khác một cách chủ động.

### 8.3. Running total và thứ tự hiển thị

Phép tính lũy kế theo tháng trên toàn công ty (xếp tháng tăng dần):

| Ky | Net Sales tháng | Lũy kế |
|---|---:|---:|
| 2026-01 | 3.000.000 | 3.000.000 |
| 2026-02 | 1.200.000 | 4.200.000 |

Một **table calculation** hoặc **visual calculation** có thể lấy các hàng kết quả đang hiển thị, xác định **thứ tự tháng**, rồi tính lũy kế. Nếu đổi thứ tự, ẩn tháng, đổi cách chia nhóm hoặc filter sau truy vấn, kết quả có thể không còn mang nghĩa **lũy kế từ đầu năm** như mong đợi.

Vì vậy phải ghi rõ:

1. **Tập hàng tham gia**: mọi tháng trong năm hay chỉ tháng đang hiển thị?
2. **Thứ tự**: theo ngày tăng dần hay giảm dần?
3. **Partition**: lũy kế chung hay khởi động lại cho từng cửa hàng?
4. **Tác động của bộ lọc**: lọc trước khi truy vấn hay sau khi tính kết quả?
5. **Kỳ thiếu**: có lấp tháng thiếu bằng 0 hay giữ thiếu dữ liệu?

Phép tính lũy kế trực tiếp trên visual phù hợp phân tích nhanh; nếu là KPI chuẩn dùng cho nhiều báo cáo, nên có **định nghĩa ngữ nghĩa chung** và kiểm thử ngữ cảnh thời gian.

## 9. Measure và query-time calculation không phải hai “thời điểm” tách biệt

Đây là điểm quan trọng nhất về thuật ngữ.

**Measure trong mô hình BI thường chính là một phép tính được thực hiện khi công cụ truy vấn dữ liệu.** Phân biệt hữu ích nằm ở **vị trí định nghĩa, đơn vị ngữ nghĩa, khả năng tái sử dụng và cách áp dụng ngữ cảnh**, không chỉ thời gian thực thi.

| Tình huống | Phân loại hợp lý | Vì sao? |
|---|---|---|
| Tạo DAX **Net Sales = SUM(Sales[NetVND])** trong semantic model. | **Measure dùng chung**, đánh giá lúc truy vấn. | Định nghĩa có tên và có thể dùng ở nhiều visual; tôn trọng filter context. |
| Viết **SUM(net_vnd)** trong một câu SQL chạy theo yêu cầu. | **Phép tổng hợp tại truy vấn**; có thể nâng thành metric chính thức nếu quản trị. | Phụ thuộc WHERE, GROUP BY, khóa và ngữ nghĩa câu SQL. |
| Tạo **RUNNING_SUM(SUM([NetVND]))** ở một worksheet Tableau. | **Table calculation trên dữ liệu tổng hợp**, thường khi render/truy vấn. | Phụ thuộc addressing/partitioning và bố cục bảng. |
| Tạo Looker **table calculation** trong một Explore. | **Phép tính trên tập kết quả truy vấn**. | Thường chỉ xét các hàng trả về và phụ thuộc cách nhóm/sắp xếp/phân trang. |
| Tạo calculated column DAX **NetVND** trong bảng Import. | **Cột tính toán theo dòng**. | Giá trị từng dòng được tạo khi xử lý mô hình, không phải tính AOV động theo slicer. |
| Viết biểu thức ở SQL view **gross − discount**. | **Cột logic tính tại truy vấn**, có thể được xem như cột suy ra ở tầng nguồn. | Không nhất thiết được vật hóa; phụ thuộc cách triển khai view. |

Khi thảo luận thiết kế, thay vì chỉ hỏi “đây là measure hay query-time?”, hãy hỏi: **“Định nghĩa nằm ở đâu, phép tính chạy trên những dòng nào, ở grain nào, chịu những bộ lọc nào và ai bảo đảm kết quả nhất quán?”**

## 10. Row context và filter context trong DAX: lỗi thường gặp

### 10.1. Measure không tự có “dòng hiện tại” như calculated column

Trong một cột tính toán, tham chiếu **Sales[gross_vnd]** và **Sales[discount_vnd]** có giá trị của dòng đang xét. Nhưng khi viết measure, không thể coi:

~~~dax
-- KHÔNG phải công thức measure hợp lệ tổng quát:
-- Bad Net Sales = Sales[gross_vnd] - Sales[discount_vnd]
~~~

là doanh thu tổng của mọi nhóm. Measure cần có phép tổng hợp hoặc quy tắc chọn giá trị trong filter context: **SUM**, **SUMX**, **SELECTEDVALUE** cho trường hợp chỉ một giá trị, v.v.

Nếu visual có nhiều đơn, công thức phải nói rõ **lấy giá trị nào hoặc cộng những giá trị nào**. Không suy “Power BI tự biết dòng” khi measure được đánh giá cho tổng tháng.

### 10.2. SUMX tạo lặp theo dòng, nhưng vẫn chịu bộ lọc

Công thức:

~~~dax
Net Sales =
    SUMX(
        Sales,
        Sales[gross_vnd] - Sales[discount_vnd]
    )
~~~

duyệt các dòng **Sales được chọn trong ngữ cảnh hiện tại**. Trong mỗi lần lặp, biểu thức trừ được tính theo dòng; sau đó cộng lại. Nếu visual lọc cửa hàng B và tháng 02, chỉ còn O106 và kết quả là **400.000 VND**.

### 10.3. CALCULATE thay đổi ngữ cảnh theo thiết kế

Giả sử có bảng lịch **Calendar**, liên kết hợp lệ với cột ngày/kỳ của Sales. Có thể tính một measure cho kỳ cụ thể như sau:

~~~dax
Net Sales Jan 2026 =
    CALCULATE(
        [Net Sales],
        'Calendar'[MonthKey] = "2026-01"
    )
~~~

Ví dụ dùng **MonthKey** kiểu chuỗi trong bảng lịch. Trong dự án thật cần kiểm tra quan hệ, định dạng kỳ, cách kết hợp với slicer khác và quy tắc ghi nhận; một công thức hard-code tháng 01 không phù hợp làm KPI động chung qua nhiều kỳ.

Không dùng **REMOVEFILTERS** hoặc **ALL** chỉ để một số “không đổi” mà không giải thích. Xóa bộ lọc cửa hàng trong mẫu số có thể phù hợp để tính tỷ trọng trên toàn vùng, nhưng không phù hợp nếu báo cáo yêu cầu phần trăm **trong phạm vi cửa hàng mà người dùng đang chọn**.

### 10.4. Quan hệ mô hình có thể làm measure thay đổi ngoài dự định

Measure dựa trên bảng **Sales** không tự động chính xác khi:

- Bảng chiều có **khóa trùng**, khiến quan hệ hoặc join bị nhân dòng.
- Một bảng fact ở mức **dòng sản phẩm** nhưng measure đếm bằng **COUNTROWS** và được gọi “số đơn”.
- Bộ lọc vùng không truyền đúng qua quan hệ nên A và B không đổi khi chọn vùng.
- Quan hệ nhiều-nhiều hoặc hướng lọc hai chiều dẫn tới nhóm dữ liệu không mong đợi.
- Dữ liệu bảo mật bị lọc ở một tầng nhưng phép tính ở tầng khác sử dụng tập không tương thích.

Phải kiểm tra **grain, khóa, quan hệ và phạm vi quyền** trước khi kết luận lỗi nằm ở cú pháp measure.

## 11. Cách triển khai tương ứng trên các công cụ BI

### 11.1. Excel và Power Pivot

Trong bảng Excel có cột **GrossVND** và **DiscountVND**, công thức có cấu trúc cho mỗi dòng có thể là:

~~~text
=[@GrossVND]-[@DiscountVND]
~~~

Đây là **cột tính toán ở cấp hàng của bảng tính**. Nếu tạo PivotTable từ bảng có các dòng đơn và chỉ lấy **Sum of NetVND**, tổng sẽ thay đổi theo bộ lọc PivotTable, nhưng ý nghĩa KPI tỷ lệ vẫn đòi hỏi tính lại tử số/mẫu số.

Với **Data Model/Power Pivot**, có thể định nghĩa **DAX measures** để tính AOV cho đúng filter context. Nếu dùng công thức ở ngoài PivotTable để tính tỷ trọng các ô kết quả, cần kiểm tra **vùng tham chiếu, thao tác thêm dòng và trạng thái refresh**; công thức ô thường không tự tạo hợp đồng KPI dùng chung.

### 11.2. Power BI

- **Power Query:** xử lý dữ liệu nguồn, chuẩn hóa kiểu và có thể tạo cột giá trị thuần trước khi nạp vào mô hình.
- **Calculated column DAX:** thuộc tính ở cấp dòng, được đánh giá theo cách mô hình xử lý dữ liệu.
- **DAX measure:** định nghĩa trong semantic model; phục vụ KPI dùng chung, tính lại theo filter context.
- **Visual calculation hoặc phép tính chỉ riêng visual (khi được hỗ trợ):** dùng cho phép tính dựa trên cấu trúc hoặc tập kết quả hiển thị; kiểm tra hành vi trước khi dùng làm KPI cấp tổ chức.

Không đặt KPI quan trọng ở riêng một visual nếu nhiều báo cáo phải đồng nhất và có người sở hữu định nghĩa.

### 11.3. Tableau

- **Row-level calculated field:** ví dụ **[gross_vnd] - [discount_vnd]**, tính theo các dòng dữ liệu ở độ hạt tương ứng.
- **Aggregate calculation:** **SUM([NetVND])** hoặc **SUM([NetVND]) / COUNTD([order_id])**; kết quả phụ thuộc mức chi tiết và bộ lọc thích hợp.
- **Table calculation:** ví dụ **RUNNING_SUM(SUM([NetVND]))**; cần xác định **addressing, partitioning, thứ tự và các bộ lọc liên quan**.
- **LOD expressions:** có thể xác định phép tính ở độ hạt chỉ định; hành vi chịu tác động của thứ tự thực hiện các loại filter. Không coi FIXED LOD và table calculation là giống nhau.

Các tên hàm trên là minh họa cú pháp phổ biến; với dự án thực tế phải thử trên đúng dữ liệu, phiên bản sản phẩm và thứ tự bộ lọc.

### 11.4. Looker

- **Dimension suy ra:** mô tả giá trị theo một dòng/cấp hạt đã xác định trong model, ví dụ net amount.
- **Measure trong LookML:** định nghĩa phép tổng hợp dùng chung, ví dụ SUM giá trị thuần hoặc COUNT DISTINCT mã đơn (với loại measure và khóa đúng).
- **Table calculation trong Explore:** tính từ những trường đã trả về trong **tập kết quả truy vấn**, phù hợp phân tích bổ sung nhưng có thể bị giới hạn bởi số hàng trả về, sắp xếp và cấu trúc bảng.
- **Derived table/SQL:** có thể đưa phép tính xuống tầng truy vấn hoặc vật hóa tùy loại triển khai; cần ghi rõ cơ chế cập nhật và quyền sử dụng.

Với Looker, cần đặc biệt chú ý **quan hệ join và fanout**: một measure đúng trên view gốc chưa chắc giữ nghĩa khi Explore làm nở dòng.

## 12. Chọn loại phép tính bằng ma trận quyết định

| Nhu cầu | Lựa chọn thường phù hợp | Lý do | Điều cần xác minh |
|---|---|---|---|
| Giá trị thuần **một giao dịch** từ hai cột cùng grain | Cột ở tầng dữ liệu hoặc calculated column | Giá trị row-level ổn định và có thể tái sử dụng. | Dữ liệu null, điều chỉnh, đơn vị và refresh. |
| **Tổng doanh thu** theo slicer cửa hàng/tháng | Measure | Tổng thay đổi theo filter context và định nghĩa dùng chung. | Bộ lọc, grain, khóa, quan hệ. |
| **Số đơn duy nhất** trong tập đang chọn | Measure DISTINCTCOUNT | Không đếm trùng khi có nhiều dòng hàng/phiên bản hợp lệ. | Định nghĩa đơn hợp lệ và khóa kỹ thuật. |
| **AOV** hoặc **tỷ lệ giảm giá** theo nhiều chiều | Measure từ tử số và mẫu số | Tái tổng hợp đúng, không bình quân tỷ lệ. | Mẫu số bằng 0, cùng tập dữ liệu, xử lý ngoại lệ. |
| **Nhóm sản phẩm cố định** dùng để lọc | Thuộc tính/cột hoặc bảng chiều | Phục vụ nhóm, quan hệ và slicer. | Quy tắc nhóm và lịch sử thay đổi. |
| **Xếp hạng cửa hàng trong tập đang chọn** | Measure rank hoặc query/visual calc tùy yêu cầu | Thứ hạng phụ thuộc tập so sánh và bộ lọc. | Phạm vi so sánh, xử lý đồng hạng. |
| **Tổng lũy kế** theo lịch kinh doanh dùng chung | Measure thời gian hoặc lớp tổng hợp có quy tắc chuẩn | Có thể kiểm soát phạm vi kỳ, filter và điểm bắt đầu. | Thứ tự thời gian, lịch tài chính, kỳ thiếu. |
| **Running total** chỉ để khám phá một bảng kết quả cụ thể | Table/visual calculation | Nhanh, dựa trên hàng kết quả đã trả về. | Sắp xếp, partition, top-N, lọc sau truy vấn. |
| **Chỉ số có ngữ nghĩa dùng cho nhiều ứng dụng** | Semantic model/metric contract tập trung | Một định nghĩa, nhiều báo cáo, có kiểm thử và chủ sở hữu. | Version, lineage, cách công cụ thực thi. |
| **Biến đổi hàng triệu dòng dùng chung nhiều báo cáo** | Cân nhắc xử lý tại warehouse/ETL | Giảm lặp logic và dễ kiểm soát chất lượng nguồn. | Chi phí lưu trữ, refresh, cập nhật lịch sử. |

### 12.1. Cây quyết định ngắn

~~~mermaid
flowchart TD
    A["Cần tính giá trị gì?"] --> B{"Là thuộc tính của một dòng ở grain ổn định?"}
    B -- "Có" --> C["Cột nguồn / ETL / calculated column"]
    B -- "Không" --> D{"Là KPI cần dùng lại và lọc động?"}
    D -- "Có" --> E["Measure trong semantic layer"]
    D -- "Không" --> F{"Là phép tính trên tập hàng kết quả?"}
    F -- "Có" --> G["Query/table/visual calculation"]
    F -- "Không" --> H["Xác định lại grain, mục đích, phạm vi"]
    C --> I["Kiểm thử dữ liệu và refresh"]
    E --> J["Kiểm thử filter context và tổng hợp"]
    G --> K["Kiểm thử thứ tự, partition và tập hiển thị"]
~~~

Đây là **cây gợi ý**, không phải ranh giới tuyệt đối: một metric có thể được tối ưu bằng bảng tổng hợp vật hóa mà vẫn được công bố như một measure; một phép tính SQL có thể được chuẩn hóa thành view/metric được quản trị.

## 13. Các rủi ro tính toán và cách kiểm thử

### 13.1. Kiểm thử theo ngữ cảnh

| Kiểm thử | Kết quả kỳ vọng ở ví dụ | Phát hiện lỗi gì? |
|---|---|---|
| Không lọc | Net Sales = **4.200.000 VND**, Orders = **6** | Sai tổng, nạp thiếu/trùng, sai định nghĩa. |
| Tháng 01 | Net Sales = **3.000.000**, Orders = **4** | Slicer tháng không truyền đến fact. |
| Tháng 02 | Net Sales = **1.200.000**, Orders = **2** | Công thức hard-code hoặc dùng nhầm ngày. |
| Chỉ A | Net Sales = **2.300.000**, Orders = **3** | Lỗi khóa cửa hàng hoặc quan hệ. |
| A + tháng 01 | Net Sales = **1.500.000**, Orders = **2** | Hai bộ lọc không giao đúng tập. |
| AOV toàn kỳ | **700.000 VND/đơn** | Lấy trung bình tỷ lệ theo nhóm, sai mẫu số. |
| Tỷ lệ giảm giá toàn kỳ | **500.000 / 4.700.000 ≈ 10,64%** | Trung bình tỷ lệ từng đơn/tháng. |
| Tỷ trọng A trong tháng 02 | **800.000 / 1.200.000 = 66,67%** | Mẫu số giữ nhầm toàn kỳ hoặc lọc khác. |
| Tổng lũy kế đến hết tháng 02 | **4.200.000 VND** | Sai thứ tự tháng hoặc tập hàng. |
| Không có đơn sau khi lọc | AOV **không xác định/BLANK** theo hợp đồng | Chia 0 hoặc hiển thị 0 sai nghĩa. |

### 13.2. Kiểm thử những tình huống biên

1. **Hai đơn có cùng số tiền:** không dùng **SUM(DISTINCT amount)** để sửa phép join trùng.
2. **Một đơn có nhiều dòng hàng:** kiểm tra đếm **order_id** duy nhất và tiền cấp dòng được phân bổ đúng.
3. **Giảm giá null:** phải có quy tắc từ chủ dữ liệu trước khi coi là 0.
4. **Thay đổi lịch sử:** cột vật hóa và measure đều phải nhìn đúng bản ghi đã refresh, với phiên bản dataset cụ thể.
5. **Bộ lọc quyền truy cập:** người xem chỉ được thấy tập dữ liệu được cấp phép; tỷ trọng không được suy ra số của nhóm không được phép nếu chính sách cấm.
6. **Bộ lọc top-N:** phép tính dựa trên **các hàng hiển thị** có thể có mẫu số khác tổng toàn công ty.
7. **Tỷ lệ ở nhóm nhỏ:** hiển thị “không đủ mẫu” nếu KPI yêu cầu số quan sát tối thiểu; không dùng màu cảnh báo từ vài dòng thiếu tin cậy.
8. **Tiền tệ và đơn vị:** measure cộng VND với USD hoặc nghìn VND khi chưa quy đổi sẽ có kết quả vô nghĩa.
9. **Phân vùng lịch:** cột tháng tạo tại nguồn UTC có thể khác tháng theo múi giờ báo cáo.
10. **Hiệu năng:** calculated column thêm dung lượng hoặc measure phức tạp làm truy vấn chậm; đo bằng đúng dữ liệu và khối lượng thực tế.

### 13.3. Đối soát hai cách tính tương đương

Trên dữ liệu đã chuẩn hóa, hai measure:

~~~dax
Net Sales By Column = SUM(Sales[NetVND])

Net Sales By Iterator =
    SUMX(Sales, Sales[gross_vnd] - Sales[discount_vnd])
~~~

phải bằng nhau trên **mọi nhóm kiểm thử** nếu cột **NetVND** đúng là hiệu hai trường đó và không có khác biệt trong xử lý dữ liệu. Nếu khác nhau, điều tra phiên bản dữ liệu, giá trị null, biến đổi trước nạp, kiểu dữ liệu/rounding và công thức đã triển khai; không chỉ sửa số để chúng trùng.

## 14. Quản trị số đo trong lớp ngữ nghĩa

Một **measure dùng chung** cần được quản trị như một thành phần nghiệp vụ, không chỉ là dòng biểu thức DAX hoặc LookML.

| Thuộc tính cần lưu | Ví dụ |
|---|---|
| **Mã metric** | NET_SALES_VND |
| **Tên/diễn giải** | Doanh thu thuần vận hành, VND, trên các đơn thanh toán hợp lệ. |
| **Mục đích** | So sánh kết quả bán hàng theo cửa hàng, tháng và vùng. |
| **Độ hạt nguồn** | Một đơn hợp lệ; nếu dùng dòng hàng phải có quy tắc phân bổ. |
| **Cấu phần** | SUM(gross_vnd − discount_vnd), với các điều kiện đã duyệt. |
| **Ngữ cảnh lọc** | Cửa hàng, thời gian, trạng thái và phân quyền trong phạm vi được phép. |
| **Quy tắc tổng hợp** | Cộng giá trị thuần của các đơn không trùng; không cộng AOV hoặc tỷ lệ. |
| **Đơn vị/định dạng** | VND; hiển thị theo nghìn/triệu VND nhưng giữ đơn vị gốc rõ ràng. |
| **Nguồn/lineage** | Bảng Sales chuẩn hóa, các cột tiền, quy tắc xử lý hoàn/hủy. |
| **Thời điểm và phiên bản** | Dataset as-of, rule version, ngày hiệu lực. |
| **Chủ sở hữu** | Chủ chỉ số nghiệp vụ và nhóm semantic model. |
| **Kiểm thử** | Bộ số chuẩn gồm các tổng theo cửa hàng/tháng và ngoại lệ. |
| **Báo cáo phụ thuộc** | Dashboard, mô hình Power BI/Looker, báo cáo Excel/Tableau. |

Một số nhóm có thể cần **phép tính riêng** để thăm dò dữ liệu. Điều đó hợp lý khi kết quả được đặt tên rõ là tạm thời. Khi phép tính bắt đầu được dùng cho **quyết định lặp lại, đánh giá KPI hoặc nhiều phòng ban**, nên chuyển nó vào nơi định nghĩa chung, có phê duyệt, kiểm thử và lịch sử thay đổi.

### 14.1. Quy tắc thay đổi không phá báo cáo

Nếu từ tháng tới công ty thay định nghĩa AOV để loại đơn chưa thanh toán, cần xác định:

- Các đơn hiện tại đã loại theo điều kiện nào?
- KPI cũ và mới có khác **tập đơn/mẫu số** không?
- Có tính lại các kỳ cũ để so xu hướng không, hay lưu hai phiên bản?
- Những report/target/ngưỡng nào dùng định nghĩa cũ?
- Người dùng sẽ nhìn thấy **phiên bản, ngày hiệu lực và thời điểm cập nhật** ở đâu?

Không nên sửa một measure trong dashboard rồi cho rằng toàn bộ tổ chức đã thống nhất KPI mới.

## 15. Bài tập thực hành độc lập: chọn đúng nơi tính

Một doanh nghiệp giả định có bảng **Sales** gồm năm đơn thanh toán hợp lệ. Mỗi dòng là **một đơn**, cùng tiền tệ VND, không có hoàn tiền, dữ liệu đã chốt kỳ và không trùng khóa.

| order_id | store_id | Ky | gross_vnd | discount_vnd |
|---|---|---|---:|---:|
| K01 | S1 | 2026-01 | 900.000 | 100.000 |
| K02 | S1 | 2026-01 | 600.000 | 0 |
| K03 | S2 | 2026-01 | 800.000 | 200.000 |
| K04 | S1 | 2026-02 | 500.000 | 0 |
| K05 | S2 | 2026-02 | 1.000.000 | 100.000 |

Giả định **giá trị thuần** = gross − discount; **AOV** = tổng thuần / số đơn duy nhất; **tỷ lệ giảm giá** = tổng giảm giá / tổng gross; người dùng có thể lọc tháng và cửa hàng.

**Yêu cầu:**

1. Tính **NetVND theo từng đơn**; xác định đây là ứng viên cho cột tính toán hay measure, và giải thích.
2. Tính **Net Sales, Orders và AOV** theo tháng 01, tháng 02 và toàn kỳ.
3. Chỉ ra sai lệch nếu dùng **trung bình không trọng số AOV của hai tháng** thay cho AOV toàn kỳ.
4. Tính **tỷ lệ giảm giá toàn kỳ**; giải thích vì sao lấy trung bình tỷ lệ hai tháng là phép tính khác.
5. Khi chọn **cửa hàng S1**, Net Sales và AOV phải là bao nhiêu? Giá trị NetVND của đơn K01 có thay đổi không?
6. Nếu muốn hiển thị **tỷ trọng S1 trong tháng 02**, tính tỷ trọng và nêu cách đặt mẫu số.
7. Đề xuất nơi đặt công thức nếu (a) giá trị thuần cần tái sử dụng ở nhiều công cụ, (b) AOV phải đúng trên nhiều slicer, (c) chạy tổng lũy kế chỉ để thăm dò một bảng tháng; nêu ít nhất ba kiểm thử cần có.

### Gợi ý tự đối chiếu

1. NetVND từng đơn: **K01 = 800.000; K02 = 600.000; K03 = 600.000; K04 = 500.000; K05 = 900.000 VND**. Đây là giá trị **theo từng dòng**, phù hợp cột ở tầng dữ liệu hoặc calculated column; measure sẽ dùng để tổng hợp.
2. **Tháng 01:** Net = 2.000.000 VND, **3 đơn**, AOV ≈ **666.666,67 VND/đơn**. **Tháng 02:** Net = 1.400.000 VND, **2 đơn**, AOV = **700.000 VND/đơn**. **Toàn kỳ:** Net = **3.400.000 VND**, **5 đơn**, AOV = **680.000 VND/đơn**.
3. Trung bình không trọng số = (666.666,67 + 700.000) / 2 ≈ **683.333,33 VND/đơn**, cao hơn AOV đúng khoảng **3.333,33 VND/đơn** do tháng có số đơn khác nhau.
4. Gross toàn kỳ = **3.800.000 VND**, giảm giá = **400.000 VND**, nên tỷ lệ = 400.000 / 3.800.000 ≈ **10,53%**. Tháng 01: 300.000 / 2.300.000 ≈ **13,04%**; tháng 02: 100.000 / 1.500.000 ≈ **6,67%**. Trung bình hai tỷ lệ tháng ≈ **9,86%**, không phải tỷ lệ toàn kỳ.
5. S1 có K01, K02, K04: Net = **1.900.000 VND**, 3 đơn, AOV ≈ **633.333,33 VND/đơn**. NetVND của **K01 vẫn là 800.000 VND**; bộ lọc chỉ thay tập dòng dùng cho measure.
6. Tháng 02, S1 có **500.000 VND** trên tổng tháng **1.400.000 VND**, nên tỷ trọng ≈ **35,71%**. Mẫu số cần là toàn bộ cửa hàng thuộc tập so sánh trong tháng 02, theo phạm vi quyền và định nghĩa đã chọn.
7. (a) Tạo giá trị thuần ở **tầng chuẩn hóa dùng chung** hoặc cột có quản trị; (b) tạo **measure AOV từ Net Sales/Orders** trong semantic layer; (c) table/visual calculation có thể dùng thăm dò, nhưng kiểm tra thứ tự tháng và phạm vi lũy kế. Kiểm thử: tổng không lọc, chọn kỳ, chọn cửa hàng, mẫu số bằng 0, khóa trùng, giá trị thiếu và đối soát chéo công cụ.

## 16. Checklist lựa chọn phép tính trước khi công bố báo cáo

- [ ] Xác định một dòng của bảng nguồn là **đơn, dòng hàng, tháng–cửa hàng hay đối tượng khác**.
- [ ] Phân biệt **thuộc tính hàng**, **KPI/tổng hợp dùng chung** và **phép tính dựa trên kết quả hiển thị**.
- [ ] Nêu rõ công thức được **lưu khi refresh** hay **đánh giá khi truy vấn**, theo chế độ triển khai thực tế.
- [ ] Hiểu **row context** và **filter context**, đặc biệt với calculated column và measure DAX.
- [ ] Có khóa và quan hệ đúng grain; kiểm tra join 1:N, nhiều-nhiều và DISTINCTCOUNT.
- [ ] KPI tỷ lệ/bình quân được tính từ **tổng tử số/tổng mẫu số**, không lấy trung bình tỷ lệ không trọng số.
- [ ] Phép tính tỷ trọng ghi rõ **mẫu số tham chiếu** và bộ lọc có/không được loại bỏ.
- [ ] Phép tính lũy kế/xếp hạng ghi rõ **thứ tự, partition, top-N và tập hàng tham gia**.
- [ ] Xử lý rõ NULL, chia 0, tiền tệ, múi giờ, dữ liệu muộn và quyền truy cập.
- [ ] Đã kiểm thử cùng công thức ở mức tổng, theo tháng, theo cửa hàng và theo bộ lọc kết hợp.
- [ ] Các measure dùng cho quyết định lặp lại có **tên, owner, định nghĩa, version, lineage và bộ kiểm thử**.
- [ ] Trước khi dùng kết quả, có thể truy vết **phiên bản dữ liệu, thời điểm refresh và công cụ thực thi**.

**Ghi nhớ:** **Cột tính toán** diễn tả giá trị ở độ hạt dòng; **measure** diễn tả phép tổng hợp/KPI có thể tái sử dụng và thường được **đánh giá tại thời điểm truy vấn theo filter context**; còn **phép tính tạm trên truy vấn hoặc bảng kết quả** phục vụ thao tác phân tích cụ thể và phải kiểm soát thứ tự, tập hàng, mẫu số. Chọn nơi tính đúng giúp các số liệu BI nhất quán từ warehouse và semantic layer tới Excel, Power BI, Tableau hoặc Looker.

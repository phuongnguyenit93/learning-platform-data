# Lựa chọn dimension dùng chung và chuẩn hóa định nghĩa nghiệp vụ

Nhóm bán hàng báo cáo sản phẩm theo “ngành hàng”, nhóm tồn kho dùng “nhóm sản phẩm”, còn kênh trực tuyến có một bộ mã riêng. Nếu các nhóm này chỉ nối bảng dựa trên những tên cột gần giống nhau, báo cáo kết hợp có thể gắn nhầm sản phẩm, phân loại khác nhau hoặc cộng những đại lượng không cùng ý nghĩa.

Dimension dùng chung và định nghĩa nghiệp vụ thống nhất tạo ra các điểm liên kết giữa nhiều quy trình. Chúng giúp dữ liệu bán hàng, tồn kho, hoàn tiền hoặc dịch vụ có thể được phân tích cùng những chiều đã xác định, đồng thời giữ grain và chỉ tiêu riêng của mỗi fact.

Trong kho dữ liệu, đây là công việc thiết kế ngữ nghĩa và quản trị thay đổi, không chỉ là việc đặt một bảng trong schema có tên `shared`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt dimension dùng chung về vật lý với dimension đã được chuẩn hóa để phân tích nhất quán.
- Chọn các chiều cần dùng chung theo quy trình nghiệp vụ và nhu cầu kết hợp dữ liệu.
- Thiết kế khóa, ánh xạ nguồn, cấp độ và lịch sử của dimension.
- Chuẩn hóa chỉ tiêu theo grain, phạm vi, thời gian, đơn vị và quy tắc cộng gộp.
- Kết hợp các fact có grain khác nhau bằng những chiều phù hợp mà không nhân chỉ tiêu.
- Quản lý quyền sở hữu, kiểm tra, phiên bản và triển khai thay đổi bằng dbt, Spark và DataOps.

## 2. Dimension dùng chung phải thống nhất những gì?

### 2.1. Dimension mô tả góc nhìn để phân tích fact

Một fact ghi nhận sự kiện, trạng thái hoặc kết quả đo ở grain đã chọn. Dimension cung cấp thuộc tính mô tả để lọc, nhóm và diễn giải, chẳng hạn sản phẩm, khách hàng, cửa hàng, kênh và ngày.

Ví dụ:

```text
Fact dòng bán → sản phẩm nào, cửa hàng nào, ngày nào?
Fact tồn cuối ngày → sản phẩm nào, cửa hàng nào, ngày nào?
```

Cả hai có thể dùng các chiều sản phẩm, cửa hàng và ngày. Điều đó không làm doanh số và tồn kho trở thành cùng một loại measure.

### 2.2. Dùng cùng bảng chưa chắc dùng cùng nghĩa

Nếu hai pipeline cùng đọc `dim_product` nhưng một bên dùng thuộc tính ngành hàng hiện tại, bên kia gắn phiên bản lịch sử tại thời điểm giao dịch, kết quả vẫn có thể không so được trực tiếp.

Ngược lại, hai hệ thống có thể giữ hai bản sao vật lý của một dimension nhưng đáp ứng cùng hợp đồng về danh tính, thuộc tính, lịch sử và phiên bản công bố. Khi đó chúng có thể hỗ trợ phân tích nhất quán trong phạm vi đã xác nhận, với điều kiện đồng bộ được kiểm soát.

Khái niệm **conformed dimension** thường được dùng cho các dimension có ý nghĩa, miền giá trị và cấu trúc tương thích để sử dụng xuyên các fact hoặc data mart. Không nhất thiết mọi dimension phải có cùng số cột hoặc cùng grain; các biểu diễn rút gọn ở cấp cao hơn cần giữ cùng miền giá trị và định nghĩa tại cấp dùng chung.

### 2.3. Hợp đồng dimension gồm nhiều hơn khóa

| Thành phần | Câu hỏi cần thống nhất |
|---|---|
| Danh tính | Một sản phẩm, khách hoặc cửa hàng được hiểu là gì? |
| Phạm vi khóa | Khóa duy nhất toàn nền tảng hay chỉ trong một nguồn? |
| Cấp độ | Dòng dimension là SKU, biến thể, gói hàng, sản phẩm hay nhóm? |
| Thuộc tính | Mã ngành hàng và khu vực có cùng ý nghĩa không? |
| Phân cấp | Quan hệ từ cấp thấp lên cao có duy nhất và có lịch sử ra sao? |
| Thời gian | Dùng thuộc tính hiện tại hay tại thời điểm fact? |
| Ngoại lệ | Mã chưa biết, không áp dụng và dữ liệu lỗi có phân biệt không? |
| Vòng đời | Ai cập nhật, xóa, công bố và chịu trách nhiệm? |

Chỉ dùng cùng kiểu `INTEGER` cho khóa không chứng minh hai fact đang nói về cùng thực thể.

## 3. Chọn dimension từ các quy trình cần phân tích

Một ma trận quy trình/chiều, thường được gọi là bus matrix trong thiết kế kho dữ liệu chiều, giúp nhận diện cơ hội dùng chung.

| Quy trình hoặc fact | Ngày | Sản phẩm | Cửa hàng | Khách | Kênh | Lý do hoàn |
|---|---|---|---|---|---|---|
| Dòng bán hàng | Có, vai trò ngày bán | Có | Có | Khi có dữ liệu phù hợp | Có | Không |
| Hoàn tiền | Có, vai trò ngày hoàn và có thể ngày bán gốc | Có theo giao dịch gốc | Theo hợp đồng | Theo hợp đồng | Theo hợp đồng | Có |
| Tồn cuối ngày | Có, vai trò ngày chụp | Có | Có | Không | Không mặc định | Không |
| Tương tác hỗ trợ | Có, vai trò ngày mở/đóng | Khi liên quan | Khi liên quan | Theo danh tính được xác định | Kênh liên hệ có thể là khái niệm khác | Không mặc định |

Ma trận không yêu cầu thêm một chiều vào mọi fact. Tồn kho không có khách trực tiếp thì không nên tạo một khách giả rồi nói mọi fact cùng grain khách.

“Kênh bán” và “kênh liên hệ hỗ trợ” có thể có những giá trị cùng tên như `WEB`, nhưng không nhất thiết là cùng khái niệm. Cần xác nhận ý nghĩa trước khi quyết định dùng chung.

### 3.1. Ưu tiên những chiều tạo ra nhu cầu kết hợp rõ ràng

Nếu người dùng cần so doanh số với tồn theo sản phẩm/cửa hàng/ngày, ba chiều đó cần được chuẩn hóa sớm. Nếu chưa có nhu cầu nối khách giữa các miền phức tạp, không nhất thiết phải xây ngay một hồ sơ khách toàn tổ chức để hoàn thành báo cáo này.

Tập trung phạm vi dùng chung có thể kiểm chứng. Một dimension quá rộng, tập hợp mọi trường của mọi nguồn, có thể làm quyền, lịch sử và trách nhiệm cập nhật khó hơn.

## 4. Danh tính và ánh xạ nguồn

### 4.1. Tách mã nguồn khỏi danh tính tích hợp

Giả sử nguồn bán tại quầy dùng mã `A01`, nguồn trực tuyến dùng mã `9001`. Chỉ được ánh xạ cả hai thành sản phẩm P1 nếu có căn cứ chúng cùng một đơn vị bán có ý nghĩa trong hợp đồng.

Một bảng ánh xạ có thể gồm:

```text
map_product_identity
- source_system
- source_product_code
- integrated_product_id
- valid_from, valid_to nếu ánh xạ thay đổi theo thời gian
- mapping_status
- mapping_owner hoặc provenance phù hợp
```

Khóa nguồn cần namespace. Mã `100` ở hai nguồn không tự cùng sản phẩm. Tên hiển thị giống nhau cũng không phải bằng chứng đủ để hợp nhất.

### 4.2. Đơn vị bán là một phần danh tính và measure

Một lon và một lốc sáu lon có thể là hai đơn vị bán khác nhau. Nếu gộp về một sản phẩm để phân tích, cần giữ đơn vị nguồn và quy tắc chuyển đổi phù hợp.

Không cộng `quantity = 1` của lốc với `quantity = 1` của lon rồi gọi là hai lon. Có thể giữ fact theo đơn vị bán và thêm lượng quy đổi với tên, đơn vị và phiên bản quy tắc rõ ràng.

Tương tự, hai nguồn gọi cùng một người nhưng một bên ghi tài khoản thanh toán, bên kia ghi hộ gia đình. Không thể dùng một phép đổi tên khóa để coi đó là cùng grain khách.

### 4.3. Khóa tự nhiên, khóa tích hợp và khóa phiên bản

| Loại khóa | Vai trò |
|---|---|
| Khóa nguồn/tự nhiên | Định danh theo quy tắc của hệ thống nguồn hoặc nghiệp vụ |
| Khóa thực thể tích hợp | Liên kết cùng thực thể qua những nguồn đã được xác nhận |
| Khóa phiên bản dimension | Định danh một hàng thuộc tính theo mô hình lịch sử |

Một sản phẩm có thể giữ cùng khóa thực thể nhưng có nhiều khóa phiên bản khi phân loại đổi. Fact cần biết nó gắn với phiên bản lịch sử hay chỉ cần nhìn thuộc tính hiện tại.

Nếu một kho dùng khóa kỹ thuật được tạo riêng, không mặc định khóa số 101 trong kho khác có cùng nghĩa. Khi phân phối dimension, cần cơ chế giữ hoặc ánh xạ danh tính theo hợp đồng.

## 5. Thuộc tính, phân cấp và lịch sử phải có quy tắc chung

### 5.1. Một mã nhóm cần định nghĩa và chủ sở hữu

Ví dụ ngành hàng `BEVERAGE` cần biết gồm những sản phẩm nào, dùng ở thời điểm nào, ai sửa và có ngoại lệ không. Không nên để mỗi dashboard tự ánh xạ bằng một câu `CASE` riêng.

Nếu hai nhóm cần hai phân loại hợp lệ khác nhau, có thể giữ hai thuộc tính hoặc hai hệ phân loại có tên rõ. Chuẩn hóa không có nghĩa ép mọi nhu cầu vào một nhóm duy nhất khi ngữ nghĩa khác nhau.

### 5.2. Phân cấp không luôn là một-nhiều đơn giản

Một SKU có thể thuộc đúng một ngành hàng theo một hệ phân loại, nhưng có nhiều nhãn chiến dịch hoặc nhiều bộ sưu tập. Nối fact vào danh sách nhãn có thể làm một dòng bán xuất hiện nhiều lần.

Cần xác định quan hệ:

- Một phiên bản sản phẩm thuộc một nhóm tại một thời điểm.
- Hay một sản phẩm thuộc nhiều nhóm có chồng lấn.
- Nếu có nhiều nhóm, báo cáo có được cộng các nhóm thành tổng không?
- Có cần phân bổ theo trọng số và kiểm tra tổng trọng số không?

Một bridge nhiều-nhiều có thể mô tả quan hệ, nhưng không tự làm measure cộng được qua các nhóm chồng lấn. Phải có quy tắc dùng và tài liệu.

### 5.3. Hiện tại và lịch sử là hai cách nhìn

Một sản phẩm đổi từ nhóm X sang Y:

- Báo cáo theo phân loại tại thời điểm bán cần giữ lịch sử phù hợp.
- Báo cáo nhìn toàn bộ quá khứ theo phân loại hiện tại có thể cần áp Y cho các giao dịch cũ.

Cả hai có thể hữu ích. Cần đặt tên, mô hình và truy vấn rõ để người dùng không vô tình trộn hai cách nhìn.

Khi dùng dimension kiểu SCD có nhiều phiên bản, kiểm tra khoảng hiệu lực, phiên bản hiện hành và cách fact chọn phiên bản. Chỉ nối bằng product_id vào mọi phiên bản sẽ nhân fact.

### 5.4. Ngày là một dimension dùng chung có nhiều vai trò

Cùng dimension ngày có thể được dùng cho ngày đặt, ngày bán, ngày hoàn hoặc ngày chụp tồn. Đây là các vai trò khác nhau, thường được gọi là role-playing dimension.

Dùng cùng bảng ngày giúp thống nhất lịch, tuần, kỳ tài chính và ngày làm việc. Nó không cho phép thay `sale_date` bằng `refund_date` trong chỉ tiêu mà không đổi ý nghĩa.

Múi giờ và cách chuyển timestamp thành ngày phải được xác định trước. Lịch tuần hoặc lịch tài chính cũng cần chủ sở hữu và phiên bản nếu có thay đổi.

## 6. Chuẩn hóa chỉ tiêu nghiệp vụ theo một mẫu chung

Một chỉ tiêu nên có ít nhất:

```text
Tên và mục đích
Chủ sở hữu
Grain đầu vào và đầu ra
Công thức
Phạm vi nguồn, trạng thái và loại giao dịch
Đơn vị, tiền tệ, quy tắc làm tròn
Vai trò ngày, múi giờ và kỳ
Cách dùng thuộc tính hiện tại/lịch sử
Quy tắc cập nhật, hoàn, hủy và dữ liệu muộn
Khả năng cộng gộp
Điều kiện dữ liệu đủ và thời điểm công bố
Phiên bản định nghĩa và ví dụ đối chiếu
```

### 6.1. Những tên phổ biến vẫn có thể mang nhiều nghĩa

| Tên chưa đủ rõ | Câu hỏi phải chốt |
|---|---|
| Doanh thu | Giá trị đặt hàng, hàng đã bán, tiền đã thu hay một định nghĩa khác? |
| Doanh thu thuần | Đã trừ giảm giá, hoàn, phí và thuế nào; ghi theo ngày nào? |
| Khách hoạt động | Hoạt động nào, cửa sổ nào, người hay tài khoản? |
| Tồn kho | Đầu kỳ, cuối kỳ, khả dụng, thực tế hay đã trừ giữ chỗ? |
| Tỷ lệ hoàn | Hoàn theo số đơn, số dòng, số lượng hay số tiền; mẫu số là gì? |

Không chọn định nghĩa chỉ vì một nguồn có sẵn một cột cùng tên. Cột nguồn có thể là đầu vào, chưa phải chỉ tiêu chung.

### 6.2. Phân biệt measure cộng được, bán cộng được và không cộng được

- Giá trị bán của các dòng độc lập thường cộng được theo những chiều không chồng lấn trong cùng đơn vị/phạm vi.
- Tồn cuối ngày có thể cộng theo sản phẩm/cửa hàng tại một mốc tương ứng, nhưng không cộng qua ngày để gọi là tồn cuối kỳ. Đây là tính bán cộng được thường gặp ở snapshot.
- Tỷ lệ và trung bình cần giữ tử số/mẫu số hoặc trọng số thích hợp. Cộng hoặc lấy trung bình các tỷ lệ riêng có thể sai.
- Số khách distinct không tự cộng qua ngày, kênh hoặc nhóm chồng lấn.

Chuẩn hóa dimension giúp phân nhóm thống nhất; nó không thay đổi các quy tắc cộng gộp của measure.

## 7. Tình huống xuyên suốt: kết hợp bán hàng với tồn cuối ngày

Đây là tình huống học tập giả định. Tiền là **VND nguyên**, số lượng là **đơn vị bán đã được thống nhất** cho từng sản phẩm. Ngày dùng năm **2026**, múi giờ **Asia/Ho_Chi_Minh**. Bộ chuẩn không có hoàn hàng, phí, thuế hoặc thay đổi phân loại sản phẩm trong khoảng xét.

### 7.1. Các dimension đã được xác nhận

| product_key | integrated_product_id | product_name | category |
|---:|---|---|---|
| 11 | P1 | Trà chai | BEVERAGE |
| 12 | P2 | Bánh gói | FOOD |

| store_key | store_id | store_name |
|---:|---|---|
| 21 | S1 | Cửa hàng 1 |

Các mã nguồn bán và nguồn tồn đã được ánh xạ đúng về cùng sản phẩm và đơn vị bán. Đây là giả định bắt buộc của phép kết hợp trong bài, không được suy ra chỉ từ product_key trùng số.

Dimension ngày thống nhất các ngày 10/05 và 11/05. Fact bán dùng vai trò ngày bán; fact tồn dùng vai trò ngày chụp cuối ngày.

### 7.2. Fact bán có grain dòng hàng

| sale_line_id | sale_date | product_key | store_key | quantity | net_item_amount_vnd |
|---|---|---:|---:|---:|---:|
| L1 | 2026-05-10 | 11 | 21 | 2 | 180000 |
| L2 | 2026-05-10 | 11 | 21 | 1 | 90000 |
| L3 | 2026-05-10 | 12 | 21 | 2 | 100000 |
| L4 | 2026-05-11 | 11 | 21 | 1 | 95000 |
| L5 | 2026-05-11 | 12 | 21 | 4 | 180000 |

`net_item_amount_vnd` trong bài là giá trị hàng bán sau giảm giá ở dòng, chưa có hoàn, phí hoặc thuế. Không gọi nó là tiền ngân hàng đã thu nếu chưa có dữ kiện thanh toán.

### 7.3. Fact tồn có grain sản phẩm/cửa hàng/cuối ngày

| snapshot_date | product_key | store_key | closing_quantity |
|---|---:|---:|---:|
| 2026-05-10 | 11 | 21 | 7 |
| 2026-05-10 | 12 | 21 | 8 |
| 2026-05-11 | 11 | 21 | 6 |
| 2026-05-11 | 12 | 21 | 4 |

Các snapshot đã đầy đủ và cùng một mốc cuối ngày theo hợp đồng. Không suy từ lượng bán rằng mọi biến động tồn chỉ do bán: trong bộ bài không có dữ kiện nhập hàng, điều chỉnh hoặc chuyển kho để thực hiện phương trình biến động đầy đủ.

### 7.4. Kết quả đối chiếu độc lập

| Ngày | Lượng bán | Giá trị bán, VND | Tồn cuối ngày |
|---|---:|---:|---:|
| 2026-05-10 | 5 | 370000 | 15 |
| 2026-05-11 | 5 | 275000 | 10 |

Tổng lượng bán hai ngày là **10**, tổng giá trị bán **645000**. Tồn cuối kỳ 11/05 là **10**, không phải `15 + 10 = 25`.

Nếu muốn trung bình tồn của hai snapshot ngày đã đủ và được định nghĩa có trọng số bằng nhau, có thể tính `(15 + 10) / 2 = 12,5`. Con số đó là trung bình các snapshot trong phạm vi, không tự đại diện trung bình tồn theo mọi thời điểm trong ngày.

## 8. Kết hợp fact qua grain dùng chung

Dimension dùng chung cho phép đưa các fact về cùng grain phân tích. Nó không phải lý do nối trực tiếp mọi fact chi tiết.

SQL dưới đây dùng cấu trúc phổ biến; bảng được tạo theo schema ở phần tình huống và kiểu phù hợp engine thực hành:

```sql
WITH sales_daily AS (
    SELECT
        sale_date AS business_date,
        product_key,
        store_key,
        SUM(quantity) AS sold_quantity,
        SUM(net_item_amount_vnd) AS sold_amount_vnd
    FROM fct_sale_line
    GROUP BY sale_date, product_key, store_key
)
SELECT
    i.snapshot_date AS business_date,
    p.integrated_product_id,
    p.category,
    i.store_key,
    COALESCE(s.sold_quantity, 0) AS sold_quantity,
    COALESCE(s.sold_amount_vnd, 0) AS sold_amount_vnd,
    i.closing_quantity
FROM fct_inventory_daily AS i
JOIN dim_product AS p
    ON p.product_key = i.product_key
LEFT JOIN sales_daily AS s
    ON s.business_date = i.snapshot_date
   AND s.product_key = i.product_key
   AND s.store_key = i.store_key
ORDER BY business_date, p.integrated_product_id;
```

Ở đây tồn kho làm tập nền vì bài cần xem các snapshot tồn đã có. `COALESCE` phần bán về 0 chỉ đúng khi đã biết nguồn bán đủ trong phạm vi và không có bán thực sự là 0. Nếu nguồn bán thiếu, giá trị không có không được tự coi là không phát sinh.

Nếu cần mọi tổ hợp có bán hoặc có tồn, phải chọn tập nền khác, chẳng hạn hợp các khóa hoặc full outer join phù hợp. Cần kiểm tra sản phẩm bán nhưng không có snapshot thay vì để nó biến mất khỏi một báo cáo được tuyên bố là đầy đủ.

### 8.1. Vì sao nối fact bán chi tiết vào tồn làm sai?

Ngày 10/05, P1 có hai dòng bán L1/L2. Nối trực tiếp chúng với snapshot tồn P1 là 7 sẽ tạo hai dòng cùng tồn 7. Nếu cộng tồn sau phép nối, tổng ngày 10/05 thành `7 + 7 + 8 = 22`, thay vì 15.

Tổng hợp bán về ngày/sản phẩm/cửa hàng trước khi nối bảo vệ grain chung. Cách kết hợp này thường được gọi là drill-across khi tổng hợp các fact qua những dimension đã được chuẩn hóa phù hợp.

`SUM(DISTINCT closing_quantity)` không phải cách sửa tổng quát. Hai sản phẩm khác nhau có thể cùng tồn 7; phép distinct theo giá trị sẽ gộp hai số đo hợp lệ. Cần bảo vệ danh tính và grain, không loại trùng theo số lượng.

### 8.2. Grain cấp cao hơn cần cùng cấp cao

Nếu một nguồn chỉ có tồn theo nhóm sản phẩm còn nguồn bán có từng SKU, không thể nối nhóm tồn vào mọi SKU rồi cộng như thể có tồn từng SKU.

Có thể tổng hợp bán lên nhóm và kết hợp ở grain nhóm/cửa hàng/ngày nếu các nhóm thực sự tương thích. Phần chi tiết SKU không có ở nguồn tồn phải được thừa nhận là giới hạn, không được tự suy ra bằng phép join.

## 9. Các phép kiểm tra cho dimension dùng chung

| Phạm vi | Kiểm tra | Rủi ro được phát hiện |
|---|---|---|
| Khóa dimension | Duy nhất, không thiếu theo hợp đồng | Join nhân dòng hoặc không xác định thực thể |
| Ánh xạ nguồn | Một mã nguồn ở thời điểm cho phép khớp đúng danh tính | Gộp sai sản phẩm hoặc phân tách cùng thực thể |
| Lịch sử | Khoảng hợp lệ, không chồng lấn ngoài thiết kế | Một fact khớp nhiều phiên bản |
| Phạm vi thuộc tính | Mã nhóm thuộc danh mục, ý nghĩa có chủ sở hữu | Phân loại tự phát hoặc mã lạ bị hiểu nhầm |
| Khóa fact | Mỗi fact khớp phiên bản/miền đúng theo hợp đồng | Mồ côi, sai thời điểm, sai nguồn |
| Biểu diễn phân phối | Cùng phiên bản hoặc độ trễ trong giới hạn | Data mart dùng danh mục khác nhau |
| Tổng hợp nhiều fact | Grain đầu ra duy nhất, số dòng trước/sau hợp lý | Fanout và mất các tổ hợp dữ liệu |
| Chỉ tiêu | Công thức, thời gian, đơn vị và cộng gộp đúng | Cùng tên nhưng khác số hoặc cùng số nhưng khác nghĩa |

Không phải mọi bảng chiều có nhiều phiên bản đều cần khóa tự nhiên duy nhất toàn bảng. Với SCD, chính khóa phiên bản và điều kiện lịch sử phải được kiểm tra đúng thiết kế.

### 9.1. Thành viên chưa biết không che việc dữ liệu thiếu

Một unknown member có thể giữ fact không bị mất khi dimension đến muộn. Cần phân biệt chưa biết, không áp dụng và lỗi ánh xạ nếu chúng dẫn đến cách xử lý khác nhau.

Đếm và theo dõi phần fact đang ở trạng thái chưa biết. Khi có thông tin đúng, cần biết có gán lại fact hay giữ dấu vết quyết định cũ theo mục đích. Không gắn nhãn “đã đủ dữ liệu” chỉ vì mọi khóa ngoại đều trỏ được vào một dòng unknown.

### 9.2. Kiểm tra không chỉ tổng toàn kỳ

Hai sản phẩm bị ánh xạ nhầm có thể giữ tổng 645000 nhưng đổi số theo ngành hàng. Hai ngày bị lệch múi giờ có thể giữ tổng hai ngày nhưng làm sai báo cáo hằng ngày.

Đối soát tập khóa và giá trị theo các lát cắt nghiệp vụ quan trọng: nguồn, ngày, sản phẩm, cửa hàng, nhóm và phiên bản. Tổng chỉ là một mức bằng chứng.

## 10. Triển khai bằng dbt, Spark và kho dữ liệu

### 10.1. Tạo mô hình chuẩn hóa trước các mart

Một hướng tổ chức:

```mermaid
flowchart LR
    A[Nguồn bán tại quầy] --> S[Chuẩn hóa nguồn và định danh]
    B[Nguồn bán trực tuyến] --> S
    C[Nguồn tồn kho] --> S
    S --> D[Dimension và ánh xạ có chủ sở hữu]
    S --> F[Fact từng quy trình]
    D --> M[Mart và chỉ tiêu dùng chung]
    F --> M
    M --> U[Báo cáo và dịch vụ]
```

Sơ đồ là logic trách nhiệm, không yêu cầu tất cả dữ liệu đi qua cùng một chương trình. Một thay đổi ở ánh xạ hoặc dimension cần có đường ảnh hưởng tới các fact/mart liên quan.

### 10.2. dbt giúp tổ chức mô hình và kiểm tra

Trên nền tảng được hỗ trợ, có thể dùng dbt để tổ chức dimension, fact và mô hình phục vụ, định nghĩa phụ thuộc, kiểm tra và tài liệu.

Danh mục nhỏ, ổn định và được phép quản lý trong kho mã có thể dùng cơ chế dữ liệu có phiên bản phù hợp. Danh mục nhạy cảm hoặc thay đổi thường xuyên cần cơ chế chủ sở hữu, quyền và cập nhật tương ứng; không đưa vào tệp nguồn chỉ vì kích thước nhỏ.

Không để mỗi mart tự sao chép một câu `CASE` ngành hàng. Tái dùng mô hình hoặc định nghĩa đã được quản lý, đồng thời kiểm tra phạm vi và thời điểm mà mart đang dùng.

### 10.3. Spark xử lý quy mô nhưng không quyết định danh tính

Spark có thể thực hiện ánh xạ, range join, xây fact và tổng hợp. Nó không tự biết hai mã nguồn là cùng sản phẩm, một nhóm có chồng lấn hay tiêu chuẩn đơn vị đã thống nhất chưa.

Cần kiểm tra số dòng sau join, trường hợp không khớp/khớp nhiều, kiểu tiền và quy tắc thời gian. Bảng dimension có tên nhỏ không tự đủ điều kiện broadcast; xem kích thước thực, lịch sử và tài nguyên.

### 10.4. Lakehouse và nhiều engine cần một hợp đồng tương thích

Nhiều engine cùng đọc dimension/fact cần thống nhất schema, giao thức bảng, tính năng và catalog. Khả năng cùng đọc tệp không bảo đảm cùng ghi an toàn hoặc cùng áp dụng quyền.

Nếu phân phối dimension sang engine khác, cần biết khóa nào giữ nguyên, phiên bản nào được công bố và độ trễ đồng bộ. Chạy một bộ fixture chung giúp phát hiện khác biệt ngày giờ, null, kiểu và phép cộng gộp.

## 11. Quyền sở hữu và thay đổi định nghĩa

### 11.1. Phân công theo trách nhiệm

| Vai trò | Trách nhiệm cần rõ |
|---|---|
| Chủ sở hữu nghiệp vụ | Ý nghĩa thực thể, thuộc tính, chỉ tiêu và phạm vi sử dụng |
| Người quản lý dữ liệu/nhóm miền phù hợp | Ánh xạ, chất lượng danh mục, giải quyết ngoại lệ |
| Kỹ sư dữ liệu | Hiện thực, kiểm tra, lịch sử, điều phối và phục hồi |
| Nhóm nền tảng | Tài nguyên, quyền, catalog và khả năng dịch vụ theo phạm vi |
| Người sử dụng đầu ra | Xác nhận ví dụ, phản hồi giới hạn và dùng theo hợp đồng |

Cách đặt vai trò có thể khác giữa tổ chức. Điều cần có là không để một thay đổi ngành hàng hoặc chỉ tiêu quan trọng được quyết định ngầm trong một commit không có người chịu trách nhiệm về ý nghĩa.

### 11.2. Phân loại thay đổi để biết ảnh hưởng

- Thêm thuộc tính tùy chọn có thể không làm đổi chỉ tiêu hiện tại.
- Đổi nhãn hiển thị có thể chỉ ảnh hưởng cách trình bày.
- Đổi ánh xạ danh tính có thể đòi hợp nhất hoặc tách lịch sử fact.
- Đổi phân cấp có thể làm thay số theo nhóm.
- Đổi định nghĩa chỉ tiêu có thể đòi tính lại kỳ và công bố phiên bản mới.
- Đổi đơn vị có thể làm mọi tổng cũ không còn so trực tiếp.

Không coi tất cả là một thao tác cập nhật bảng chiều. Cần xem lineage, dữ liệu liên quan và những đầu ra đang được người dùng sử dụng.

### 11.3. Quy trình DataOps giữ thay đổi có dấu vết

Lưu phiên bản mô hình, ánh xạ, định nghĩa, cấu hình kiểm tra và điều kiện công bố. Trước thay đổi quan trọng, dùng fixture để so kết quả cũ/mới và giải thích phần thay đổi dự kiến.

Khi backfill, ghi phạm vi, code và phiên bản dimension/quy tắc đã dùng. Nếu có nhiều bảng phụ thuộc, cần công bố tập phiên bản phù hợp thay vì để người dùng đọc chiều mới với fact cũ không tương thích.

Phân loại và quyền cũng cần theo các thuộc tính dùng chung. Một dimension khách có thông tin hạn chế không nên được chia sẻ rộng chỉ vì nhiều mart cần một vài trường của nó. Có thể cung cấp các biểu diễn giảm trường theo mục đích, giữ danh tính và ngữ nghĩa được phép.

## 12. Quy trình áp dụng theo phạm vi nhỏ

1. Chọn những trường hợp sử dụng cần phân tích kết hợp và người sở hữu.
2. Lập ma trận quy trình/chiều, ghi grain của từng fact.
3. Chốt danh tính, đơn vị và ánh xạ nguồn cho các chiều cần dùng chung.
4. Chốt thuộc tính, phân cấp, cách nhìn lịch sử và vai trò ngày.
5. Viết hợp đồng các chỉ tiêu quan trọng, gồm quy tắc cộng gộp.
6. Xây fixture có đa dòng, mã nguồn khác nhau, dữ liệu muộn và thay đổi thuộc tính.
7. Hiện thực dimension/fact, kiểm tra và truy vấn kết hợp ở grain phù hợp.
8. Công bố tài liệu, quyền và trách nhiệm vận hành.
9. Theo dõi phần chưa biết, khác phiên bản, chênh lệch và thay đổi nhu cầu.

Không cần chuẩn hóa mọi danh mục của tổ chức trước khi tạo giá trị đầu tiên. Cần phạm vi đủ để đầu ra đang cam kết không có nhiều cách hiểu mâu thuẫn.

## 13. Những nhầm lẫn thường gặp

### “Cùng tên cột là cùng dimension”

`customer_id` có thể là người, tài khoản hoặc hộ gia đình tùy nguồn. Cần xác nhận danh tính, phạm vi và grain.

### “Dùng một bảng chung thì mọi báo cáo tự thống nhất”

Khác bộ lọc, ngày, lịch sử và công thức vẫn tạo chỉ tiêu khác nhau. Cần hợp đồng chỉ tiêu và truy vấn sử dụng đúng.

### “Dùng chung dimension thì có thể nối trực tiếp mọi fact”

Các fact có thể khác grain. Tổng hợp về mức chung hoặc dùng cách kết hợp có kiểm soát trước khi cộng measure.

### “Một định nghĩa cho tất cả nghĩa là không có cách nhìn khác”

Có thể có nhiều định nghĩa hợp lệ khi chúng trả lời các câu hỏi khác nhau. Điều cần tránh là cùng tên và không phân biệt phạm vi, thời gian hoặc đơn vị.

### “Tồn và doanh số đều là số lượng nên cộng giống nhau”

Doanh số là hoạt động trong kỳ, tồn cuối ngày là trạng thái tại mốc. Tính cộng theo thời gian khác nhau.

### “Tự động hóa ánh xạ sẽ giải quyết mọi xung đột”

Công cụ có thể hỗ trợ đề xuất và kiểm tra, nhưng các trường hợp không rõ cần căn cứ và người quyết định. Không biến một suy đoán tên giống thành danh tính có thẩm quyền.

## 14. Bài tập tự kiểm tra

### Bài 1: Chọn chiều cần dùng chung

Nhóm bán hàng và tồn kho cần phân tích lượng bán/tồn theo sản phẩm, cửa hàng và ngày. Bảng hỗ trợ khách có kênh liên hệ, còn bán hàng có kênh bán.

Hãy chọn chiều ưu tiên chuẩn hóa cho nhu cầu đầu tiên. Vì sao không tự gộp hai loại kênh chỉ vì cùng có giá trị `WEB`?

### Bài 2: Tính lỗi fanout

Dùng dữ liệu ngày 10/05 của bài. Nối snapshot tồn trực tiếp vào từng dòng bán, rồi cộng tồn.

Kết quả sai là bao nhiêu? Giá trị đúng là bao nhiêu? Cần đưa fact bán về grain nào trước khi kết hợp?

### Bài 3: Cộng qua thời gian

Tồn cuối ngày 10/05 là 15, cuối ngày 11/05 là 10. Một báo cáo ghi “tồn cuối kỳ hai ngày” là 25.

Sai ở đâu? Nếu cần tồn cuối kỳ và trung bình hai snapshot ngày, hai kết quả lần lượt là gì, với các giả định của bài?

### Bài 4: Đơn vị và ánh xạ

Nguồn A bán từng lon, nguồn B bán lốc sáu lon, cả hai cùng tên sản phẩm. Một pipeline gộp hai mã và cộng quantity trực tiếp.

Cần làm rõ điều gì về danh tính và đơn vị? Hãy đề xuất cách giữ dữ kiện nguồn và lượng quy đổi nếu có quy tắc được xác nhận.

### Bài 5: Đổi phân loại lịch sử

Sản phẩm chuyển từ nhóm X sang Y từ một ngày xác định. Người dùng cần cả báo cáo theo nhóm tại lúc bán và báo cáo nhìn lại lịch sử theo nhóm hiện tại.

Có nên sửa một cột nhóm trong mọi fact mà không giữ dấu vết không? Cần những biểu diễn, tên chỉ tiêu và phép kiểm tra nào để hai cách nhìn không bị trộn?

## 15. Gợi ý tự đối chiếu

**Bài 1:** Ưu tiên sản phẩm, cửa hàng và ngày, với cùng danh tính/đơn vị/cấp độ/lịch sử cần cho bán và tồn. Kênh liên hệ mô tả cách tương tác hỗ trợ, kênh bán mô tả nơi giao dịch được thực hiện; cùng nhãn không chứng minh cùng khái niệm. Có thể giữ riêng hoặc tạo quan hệ khi có nhu cầu và định nghĩa rõ.

**Bài 2:** Tồn sai là `7 + 7 + 8 = 22`; đúng là 15. P1 bị lặp do có hai dòng bán. Tổng hợp bán về ngày/sản phẩm/cửa hàng trước, kiểm tra mỗi bên duy nhất ở grain chung, rồi nối và theo dõi trường hợp không khớp.

**Bài 3:** 25 là tổng hai snapshot, không phải tồn cuối kỳ. Cuối kỳ là 10 tại 11/05. Trung bình hai snapshot ngày đủ với trọng số bằng nhau là 12,5, có tên và phạm vi rõ. Không suy ra trung bình tồn liên tục trong ngày từ hai mốc này.

**Bài 4:** Một lon và một lốc có thể là hai đơn vị bán khác nhau; cần xác định sản phẩm/pack, khóa nguồn và quy tắc quy đổi. Có thể giữ quantity cùng đơn vị nguồn, thêm lượng theo đơn vị chuẩn với hệ số 6 cho lốc nếu hợp đồng xác nhận và đúng thời điểm. Không làm mất dữ kiện gốc hoặc coi hai số 1 là cùng một đơn vị.

**Bài 5:** Không sửa không dấu vết vì hai yêu cầu lịch sử khác nhau. Có thể dùng dimension có phiên bản cho cách nhìn tại thời điểm bán và một biểu diễn hiện tại cho cách nhìn hiện nay, hoặc thiết kế tương đương có hợp đồng rõ. Kiểm tra fact khớp đúng phiên bản, thời gian không chồng lấn, ánh xạ nhóm đúng và tổng theo từng cách nhìn có ví dụ được xác nhận.

## 16. Ghi nhớ

Dimension dùng chung tạo điểm liên kết giữa các quy trình khi danh tính, thuộc tính, cấp độ và lịch sử được chuẩn hóa. Định nghĩa chỉ tiêu cần làm rõ thêm grain, phạm vi, đơn vị, vai trò thời gian và quy tắc cộng gộp.

Bắt đầu từ những trường hợp sử dụng cần kết hợp, giữ khác biệt có ý nghĩa, đưa fact về grain phù hợp và kiểm chứng bằng dữ liệu nhỏ có trường hợp biên. Khi phiên bản, quyền sở hữu, kiểm tra và công bố được quản lý trong DataOps, warehouse và lakehouse mới cung cấp được những con số có thể dùng và giải thích xuyên các nhóm.
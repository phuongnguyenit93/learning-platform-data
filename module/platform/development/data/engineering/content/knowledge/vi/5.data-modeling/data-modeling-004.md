# Xác định grain và ý nghĩa của từng bản ghi

Một bảng có cột `order_id` chưa cho biết mỗi dòng đại diện cho một đơn hàng. Nó có thể chứa dòng sản phẩm, lần thanh toán, sự kiện đổi trạng thái hoặc nhiều phiên bản của cùng đơn. Nếu người dùng đếm dòng như đếm đơn, hoặc cộng giá trị đầu đơn trên các dòng chi tiết, báo cáo có thể sai dù SQL chạy thành công.

**Grain — mức chi tiết của bản ghi** là một trong những quyết định nền tảng của mô hình dữ liệu. Nó xác định sự việc, trạng thái hoặc phạm vi mà một dòng đại diện. Trong Data Engineering, grain định hướng khóa, phép biến đổi, kiểm tra chất lượng và cách sử dụng đầu ra của kho dữ liệu hoặc lakehouse. dbt, Spark, bộ điều phối và các công cụ DataOps cần thực thi cùng một hợp đồng về grain khi xử lý theo lô, theo luồng, chạy lại hoặc tính lại lịch sử.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Viết một phát biểu grain rõ về đối tượng, thời gian và phạm vi.
- Phân biệt grain với khóa kỹ thuật, thực thể nghiệp vụ và kích thước bảng.
- Nhận diện grain giao dịch, sự kiện, snapshot và tổng hợp.
- Xác định chỉ số nào có thể cộng theo những chiều nào.
- Dự đoán tác động của join, phiên bản và dữ liệu đến trễ lên ý nghĩa bản ghi.
- Xây kiểm tra để xác nhận grain đã được giữ từ nguồn đến đầu ra.

## 2. Grain trả lời câu hỏi “một dòng nghĩa là gì?”

Một phát biểu tốt thường có dạng:

> Một dòng đại diện cho **đối tượng hoặc sự việc nào**, trong **phạm vi định danh nào**, tại **thời điểm hoặc kỳ nào**, theo **quy tắc phiên bản hoặc chốt nào**.

Ví dụ:

| Tên bảng minh họa | Phát biểu grain |
|---|---|
| `orders_current` | Một dòng cho mỗi đơn trong một hệ thống nguồn, ở phiên bản mới nhất đã được chấp nhận |
| `order_lines_current` | Một dòng cho mỗi số dòng hàng của một đơn trong một nguồn, ở trạng thái công bố hiện tại |
| `order_status_events` | Một dòng cho mỗi sự kiện đổi trạng thái duy nhất của đơn do nguồn phát ra |
| `inventory_daily` | Một dòng cho mỗi ngày nghiệp vụ, kho và sản phẩm, phản ánh lượng tồn tại mốc chốt quy định |
| `customer_versions` | Một dòng cho mỗi phiên bản có hiệu lực của một khách hàng trong một nguồn |
| `daily_channel_metrics` | Một dòng cho mỗi ngày nghiệp vụ và kênh bán, theo định nghĩa chỉ số và mốc công bố đã xác định |

“Một dòng cho mỗi đơn hàng” có thể đủ trong một cuộc trao đổi ban đầu. Khi thiết kế lịch sử hoặc hợp nhất nhiều nguồn, cần làm rõ những phần còn thiếu. Câu ngắn nhưng mơ hồ có thể khiến hai người sử dụng cùng bảng theo hai cách khác nhau.

### 2.1. Grain cần được chọn trước các chỉ số

Nếu một dòng là dòng hàng, số lượng và giá trị dòng hàng có nghĩa tự nhiên. Nếu một dòng là đơn, số đơn và giá trị đầu đơn có nghĩa tự nhiên. Nếu một dòng là lần thử thanh toán, số lần thử có nghĩa; số đơn không tự bằng số dòng.

Chọn chỉ số trước rồi cố nhét tất cả vào một bảng có thể tạo các giá trị lặp không an toàn. Cần biết chỉ số được đo ở grain nào và có được tổng hợp theo grain đích hay không.

### 2.2. Grain là ngữ nghĩa, không phải dung lượng

Bảng ít dòng không có nghĩa grain thô; một bảng chi tiết có thể ít dữ liệu vì mới vận hành. Bảng tổng hợp theo nhiều chiều có thể nhiều dòng hơn một bảng khác nhưng vẫn là tổng hợp.

Phân vùng theo ngày, chia tệp hoặc tạo chỉ mục không tự thay đổi grain. Đó là cách tổ chức vật lý. Khi `GROUP BY` từ dòng hàng thành ngày/kênh, grain logic thực sự thay đổi.

## 3. Phân biệt grain, khóa và định danh thực thể

### 3.1. Khóa biểu diễn cách nhận diện dòng theo grain

Nếu grain là một dòng hàng trong đơn, khóa có thể là:

```text
(source_system, order_id, line_no)
```

Nếu grain là một phiên bản của dòng hàng, có thể phải bổ sung phiên bản hoặc định danh sự kiện theo hợp đồng nguồn. Chọn khóa phụ thuộc grain; không nên lấy một cột đang duy nhất trong mẫu rồi suy ra đó là grain đúng.

### 3.2. Khóa kỹ thuật duy nhất chưa chứng minh đúng grain

Một bảng có `row_id` sinh mới cho mỗi lần nạp luôn có thể đạt kiểm tra `row_id` duy nhất, kể cả khi cùng đơn bị nạp ba lần. Khóa kỹ thuật phân biệt các dòng vật lý nhưng chưa chứng minh chúng đại diện cho ba sự việc nghiệp vụ khác nhau.

Cần kiểm tra khóa nghiệp vụ hoặc khóa grain. Nếu dùng khóa thay thế, vẫn giữ liên hệ với nguồn và các điều kiện duy nhất cần thiết.

### 3.3. Một thực thể có thể tạo nhiều dòng hợp lệ

Một đơn có nhiều dòng hàng và nhiều lần đổi trạng thái. Nhiều dòng cùng `order_id` có thể đúng ở những bảng đó. Xóa trùng theo riêng `order_id` sẽ làm mất dữ liệu hợp lệ.

Ngược lại, nhiều dòng cùng `order_id` trong bảng một dòng/đơn hiện tại là vấn đề nếu không có phạm vi nguồn hoặc chiều khác giải thích được. “Trùng” chỉ có nghĩa khi so với grain và khóa đã công bố.

### 3.4. Timestamp không mặc định là khóa phiên bản

Hai thay đổi có thể có cùng timestamp do độ chính xác giới hạn. Một sự kiện đến sau có thể thuộc thời điểm nghiệp vụ cũ. Cần định danh sự kiện hoặc thứ tự phiên bản nguồn phù hợp.

Nếu hai payload khác nhau có cùng khóa phiên bản đáng lẽ duy nhất, phải phát hiện xung đột và xử lý theo chính sách. Chọn ngẫu nhiên một dòng không làm grain trở nên đúng.

## 4. Những dạng grain thường gặp

### 4.1. Grain giao dịch hoặc sự kiện

Một dòng biểu diễn một sự việc: dòng bán hàng, giao dịch hoặc sự kiện thay đổi. Cần biết sự việc là bất biến hay có thể được sửa; nếu có bản gửi lại, cách phân biệt bản sao và sự việc mới là gì.

Ví dụ, nguồn phát hai thông điệp cùng `event_id` có thể là gửi lại. Hai thông điệp có hai định danh nhưng cùng đơn có thể là hai phiên bản hợp lệ. Chống trùng phải dựa vào semantics nguồn, không chỉ so tất cả cột rồi loại dòng giống nhau.

### 4.2. Snapshot định kỳ

Một dòng biểu diễn trạng thái tại mốc định kỳ, chẳng hạn tồn kho theo ngày/kho/sản phẩm. Cùng một sản phẩm xuất hiện nhiều ngày là hợp lệ vì mỗi dòng là một trạng thái tại một thời điểm khác nhau.

Phải định nghĩa:

- Mốc chốt theo múi giờ nào?
- Là lượng tồn cuối ngày hay đầu ngày?
- Sản phẩm tồn bằng 0 có một dòng hay vắng mặt?
- Thiếu snapshot có khác tồn bằng 0 không?
- Nếu ngày cũ được sửa, giữ phiên bản hay thay thế?

Không có dòng có thể mang nhiều nghĩa. Nếu chưa thống nhất, người dùng không được tự xem nó là số 0.

### 4.3. Accumulating snapshot

Một dòng có thể theo dõi một quy trình như xử lý đơn, được cập nhật khi các mốc đặt hàng, thanh toán, giao và hoàn tất xảy ra. Grain là một quy trình hoặc đối tượng quy trình, không phải mỗi lần cập nhật.

Dạng này thuận tiện tính thời gian giữa các mốc, nhưng không tự giữ mọi lần chuyển trạng thái hoặc những vòng quay lại. Nếu cần lịch sử chi tiết, phải có dữ liệu sự kiện hoặc mô hình lịch sử bổ sung.

### 4.4. Grain tổng hợp

Một dòng có thể đại diện một ngày/kênh/sản phẩm. Dữ liệu đã được rút gọn từ chi tiết và chỉ hỗ trợ những câu hỏi còn thông tin cần thiết.

Tổng số đơn theo ngày không cho phép tính chính xác số đơn duy nhất trong cả tháng nếu một đơn có thể xuất hiện nhiều ngày theo quy tắc của chỉ số. Tổng các số đếm distinct không tự là distinct của tập hợp.

Cần ghi dữ liệu gốc nào tạo ra tổng hợp, các chiều đã bị loại và phép tổng hợp nào còn hợp lệ.

## 5. Ý nghĩa của chỉ số phải khớp grain

### 5.1. Ví dụ đơn và dòng hàng

Dữ liệu nguồn đã chốt:

`orders` — một dòng/đơn:

| Đơn | Giá trị đầu đơn VND |
|---:|---:|
| 101 | 100.000 |
| 102 | 200.000 |

`order_lines` — một dòng/dòng hàng:

| Đơn | Dòng | Số lượng | Giá trị dòng VND |
|---:|---:|---:|---:|
| 101 | 1 | 2 | 60.000 |
| 101 | 2 | 1 | 40.000 |
| 102 | 1 | 2 | 200.000 |

Có **2 đơn**, **3 dòng hàng**, **5 đơn vị sản phẩm** và **300.000 VND giá trị dòng** theo dữ kiện. Bốn số đo này không thể thay thế nhau.

Sau join đầu đơn vào dòng hàng, đầu ra có ba dòng. Giá trị đầu đơn 100.000 của đơn 101 xuất hiện hai lần. Cộng cột đầu đơn tạo 400.000 VND, trong khi cộng giá trị dòng tạo 300.000 VND.

Một cột được lặp để tra cứu không tự trở thành chỉ số có thể cộng ở grain đó. Cần ghi cách dùng hoặc tách nó khỏi giao diện chỉ số dễ bị cộng nhầm.

### 5.2. Chỉ số cộng được và không cộng được

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Additive | Có thể cộng theo những chiều được chỉ định | Giá trị dòng bán hàng cùng đơn vị tiền theo các dòng không chồng lấn |
| Semi-additive | Cộng được theo một số chiều nhưng không theo chiều khác | Tồn kho có thể cộng theo kho ở cùng mốc, thường không cộng qua các ngày |
| Non-additive | Không thể cộng trực tiếp các giá trị để có chỉ số tổng | Tỷ lệ, phần trăm, giá trị trung bình hoặc số distinct trong trường hợp tập giao nhau |

Khả năng cộng luôn cần ngữ cảnh. Tiền ở nhiều loại tiền tệ không thể cộng thành một số tiền có nghĩa nếu chưa có quy tắc quy đổi. Một tổng giao dịch có hoàn trả cần quy tắc dấu và phạm vi rõ.

### 5.3. Ví dụ tồn kho theo snapshot

Bộ dữ liệu độc lập sau có grain ngày/kho/sản phẩm cho sản phẩm A:

| Ngày | Kho | Tồn cuối ngày |
|---|---|---:|
| 2025-06-01 | W1 | 10 |
| 2025-06-01 | W2 | 4 |
| 2025-06-02 | W1 | 7 |
| 2025-06-02 | W2 | 6 |

Tổng tồn của hai kho ngày 01/06 là 14; ngày 02/06 là 13. Cộng cả bốn dòng được 27 nhưng không phải “tồn hiện tại”. Nếu muốn tồn cuối ngày 02/06, chọn đúng snapshot rồi cộng theo kho.

Nếu muốn tồn trung bình theo thời gian, phải định nghĩa cách lấy mẫu và trọng số. Không tự lấy trung bình các dòng khi một số ngày hoặc kho bị thiếu.

### 5.4. Tỷ lệ nên đi cùng thành phần

Tỷ lệ thanh toán thành công theo ngày có thể được xây từ số lần thành công và tổng số lần thử, hoặc từ số đơn thanh toán thành công và tổng số đơn. Hai cách có mẫu số và nghĩa khác nhau.

Khi tổng hợp nhiều nhóm, thường cần cộng tử số và mẫu số rồi tính lại tỷ lệ, thay vì lấy trung bình không trọng số các tỷ lệ. Giữ các thành phần giúp kiểm chứng và tổng hợp đúng trong phạm vi được phép.

## 6. Grain thay đổi qua phép biến đổi

### 6.1. Join không mặc định giữ grain

```mermaid
flowchart LR
    A[Đơn: một dòng mỗi đơn] --> C[Join theo đơn]
    B[Dòng hàng: nhiều dòng mỗi đơn] --> C
    C --> D[Đầu ra mức dòng hàng nếu quan hệ đúng]
```

Join nhiều-một từ dòng hàng tới một bảng sản phẩm duy nhất thường giữ số dòng hàng, nếu mỗi dòng khớp tối đa một sản phẩm. Join một-nhiều từ đơn tới dòng hàng làm grain chi tiết hơn.

Nếu tiếp tục join nhiều lần thanh toán, mỗi dòng hàng có thể nhân với nhiều lần thanh toán. Một đơn có 2 dòng và 3 lần thử tạo tới 6 cặp. Đầu ra là sự kết hợp dòng hàng/lần thử, không còn đơn thuần một dòng/dòng hàng.

Nếu mục đích chỉ là biết đơn có thanh toán thành công, `EXISTS` có thể phù hợp. Nếu cần cả tổng dòng hàng và thanh toán theo đơn, tổng hợp từng nhánh về mức đơn trước khi join.

### 6.2. Tổng hợp thay grain và làm mất thông tin

```sql
SELECT
    business_date,
    channel_code,
    SUM(line_amount_vnd) AS line_amount_vnd
FROM sales_lines
GROUP BY business_date, channel_code;
```

Đầu ra có grain ngày/kênh. Không còn đủ thông tin để phân tích theo sản phẩm nếu sản phẩm không nằm trong khóa nhóm hoặc một cấu trúc khác còn giữ chi tiết.

Cần đặt tên bảng và mô tả để người dùng nhận ra mức tổng hợp. Tên `sales` quá chung có thể khiến người dùng nhầm bảng ngày/kênh với dữ liệu giao dịch.

### 6.3. Chọn phiên bản mới nhất thay đổi grain lịch sử thành hiện tại

Một bảng sự kiện có thể có nhiều phiên bản cho mỗi đơn. Sau chọn đúng phiên bản theo thứ tự nguồn, đầu ra có thể trở thành một dòng/đơn hiện tại.

Quá trình này làm mất lịch sử trong chính đầu ra đó. Nếu cần điều tra các thay đổi cũ, phải giữ nguồn sự kiện hoặc mô hình lịch sử theo chính sách. Không thể suy mọi lần chuyển trạng thái từ một dòng hiện tại.

### 6.4. Denormalization không luôn thay grain

Thêm tên sản phẩm vào mỗi dòng bán hàng không nhất thiết thay grain nếu mỗi dòng chỉ khớp một phiên bản sản phẩm phù hợp. Nhưng nó tạo trách nhiệm về thời gian và cập nhật: tên hiện tại hay tên tại lúc bán?

Ngược lại, gộp nhiều dòng hàng thành một dòng/đơn thực sự thay grain. Cần phân biệt thêm thuộc tính tra cứu với tổng hợp hoặc mở rộng số dòng.

## 7. Tránh trộn nhiều grain trong cùng giao diện

### 7.1. Chi tiết và tổng cộng cùng một bảng

Một tệp có thể chứa dòng từng cửa hàng và dòng tổng toàn vùng. Nếu người dùng cộng mọi dòng, tổng bị tính hai lần.

Có thể giữ dữ liệu tổng hợp nhiều mức khi có nhu cầu rõ, nhưng cần cột xác định mức tổng hợp, quy tắc lọc và giao diện sử dụng phù hợp. Không dùng một giá trị null ở chiều cửa hàng mà không phân biệt “tổng mọi cửa hàng” với “không biết cửa hàng”.

Các kết quả `ROLLUP` hoặc `GROUPING SETS` cần metadata phân biệt mức nhóm, chẳng hạn cờ grouping theo engine. Một nhãn “Total” trong cột nghiệp vụ cũng có thể trùng giá trị thực nếu không được thiết kế cẩn thận.

### 7.2. Sự kiện và snapshot cùng dòng thời gian

Một bảng vừa có “nhập 5 đơn vị” vừa có “tồn cuối ngày 20 đơn vị” mà không phân biệt loại bản ghi tạo ra hai nghĩa không thể cộng chung. Có thể tồn tại thiết kế thống nhất có trường loại và hợp đồng rõ, nhưng không nên công bố một cột `quantity` chung như thể mọi dòng cùng nghĩa.

### 7.3. Nhiều loại tiền hoặc đơn vị đo

Grain có thể giữ thêm loại tiền, đơn vị hoặc định danh sản phẩm cần thiết. Nếu một bảng tổng hợp bỏ loại tiền mà chưa quy đổi, đầu ra không có số tiền tổng hợp có nghĩa.

Tương tự, cộng kilogram với số hộp không cho một số lượng tổng hợp hữu ích. Đơn vị cần được giữ và tài liệu hóa cùng chỉ số.

## 8. Quan hệ nhiều giá trị và mô hình phân bổ

Một đơn có thể gắn nhiều chiến dịch. Join bảng đơn với bảng gán chiến dịch khiến mỗi đơn xuất hiện nhiều lần. Tổng theo từng chiến dịch có thể đúng là số đơn có liên quan, nhưng tổng các chiến dịch không nhất thiết bằng tổng đơn duy nhất.

Nếu nghiệp vụ muốn phân bổ giá trị, cần quy tắc trọng số được chấp nhận. Ví dụ một đơn 100.000 VND gắn hai chiến dịch có thể được chia 50/50 theo một mô hình đã thống nhất. Không được tự chia đều chỉ để tổng khớp.

Kiểm tra trọng số có tổng bằng 1 trong phạm vi phân bổ là một điều kiện hữu ích khi chính sách yêu cầu phân bổ toàn bộ. Nếu mô hình cho phép một phần chưa phân bổ hoặc ghi nhận toàn giá trị ở nhiều chiến dịch, quy tắc phải khác và chỉ số cần được đặt tên tương ứng.

Một bridge table biểu diễn quan hệ nhiều giá trị không tự quyết định phép tổng hợp. Grain của bridge và quy tắc dùng chỉ số từ bảng chính đều cần được công bố.

## 9. Thời gian và phiên bản là một phần của nghĩa bản ghi

### 9.1. Hiện tại, tại thời điểm và lịch sử thay đổi

Cần phân biệt ba câu hỏi:

- Đơn đang ở trạng thái nào theo dữ liệu mới nhất đã biết?
- Đơn ở trạng thái nào có hiệu lực tại thời điểm nghiệp vụ T?
- Nền tảng đã biết trạng thái nào tại thời điểm tiếp nhận K?

Một mô hình chỉ giữ hiện tại thường chỉ trả lời câu đầu. Khi cần hai trục thời gian hiệu lực và thời điểm biết, có thể cần mô hình lịch sử chi tiết hơn. Không cần đưa mọi bảng lên mức phức tạp đó nếu không có yêu cầu, nhưng phải biết giới hạn của bảng đang công bố.

### 9.2. Dữ liệu đến trễ không nhất thiết tạo grain mới

Một snapshot ngày cũ được sửa do dữ liệu đến trễ có thể vẫn giữ grain ngày/kho/sản phẩm nếu thay phiên bản hiện tại của ngày đó. Nếu muốn giữ mọi lần công bố, grain bảng lịch sử phải bổ sung lần chốt hoặc phiên bản.

Tạo thêm dòng cho cùng ngày/kho/sản phẩm mà không đổi hợp đồng sẽ làm kiểm tra duy nhất thất bại hoặc khiến người dùng cộng cả bản cũ và mới. Khóa và cách đọc phiên bản phải đi cùng quyết định lưu lịch sử.

### 9.3. Trạng thái dimension cũng có grain

Một bảng khách hàng có thể một dòng/khách hàng hiện tại hoặc một dòng/phiên bản khách hàng. Cùng `customer_id` xuất hiện nhiều lần là đúng trong loại thứ hai nhưng sẽ làm fact nhân dòng nếu join chỉ bằng mã khách hàng.

Cần chọn đúng phiên bản qua khóa thay thế hoặc điều kiện hiệu lực được thiết kế, đồng thời kiểm tra khoảng hiệu lực không chồng lấn ngoài chính sách. Grain không chỉ là vấn đề của fact.

## 10. Kiểm chứng grain trong pipeline

### 10.1. Kiểm tra khóa đầy đủ

Ví dụ SQL phổ biến để phát hiện nhiều dòng cùng grain nguồn/đơn/dòng:

```sql
SELECT
    source_system,
    order_id,
    line_no,
    COUNT(*) AS row_count
FROM order_lines_current
GROUP BY source_system, order_id, line_no
HAVING COUNT(*) > 1;
```

Kết quả kỳ vọng là không có vi phạm nếu bảng công bố grain đó. Cần kiểm tra riêng phần khóa null theo hợp đồng; chỉ kiểm tra duy nhất không chứng minh đầy đủ của khóa.

### 10.2. Đối soát mức chi tiết khác nhau

Có thể đồng thời theo dõi:

```text
Số dòng nhận
Số sự kiện duy nhất
Số phiên bản nguồn
Số đơn duy nhất
Số dòng hàng duy nhất
```

Các số này không cần bằng nhau. Điều cần là chênh lệch có thể giải thích theo ngữ nghĩa. Một kiểm tra yêu cầu số dòng nguồn bằng số dòng bảng trạng thái hiện tại có thể sai nếu nguồn là sự kiện nhiều phiên bản.

### 10.3. Kiểm tra cardinality sau join

So số dòng và số khóa grain trước/sau từng join quan trọng. Với join bổ sung thuộc tính nhiều-một, số dòng tăng có thể là dấu hiệu bảng tham chiếu không duy nhất hoặc thiếu điều kiện hiệu lực.

Không chỉ kiểm tra tổng số dòng. Một dòng bị mất và một dòng khác bị nhân có thể giữ nguyên tổng. So theo tập khóa, số lần xuất hiện và các giá trị quan trọng trong cùng phạm vi cho bằng chứng mạnh hơn.

### 10.4. Kiểm tra giá trị tại grain phù hợp

Đối soát tổng tiền ở mức đơn sau khi tổng hợp dòng; so phiên bản khi chọn trạng thái; so snapshot đúng mốc khi kiểm tra tồn kho. Tập dữ liệu mẫu nên có trường hợp nhiều dòng, bản sao, phiên bản và dữ liệu chưa liên kết.

Một phép `COUNT(DISTINCT order_id)` có thể là chỉ số đúng nếu câu hỏi là số đơn duy nhất trong phạm vi. Nó không tự sửa các cột tiền đã bị nhân hoặc chứng minh join là đúng.

### 10.5. Giữ bằng chứng và điều kiện công bố

Hợp đồng grain nên xuất hiện trong tài liệu mô hình, kiểm tra và giao diện sử dụng. Khi pipeline chạy bằng dbt hoặc Spark, cần giữ cùng khóa và ngữ nghĩa. Bộ điều phối chỉ công bố khi các điều kiện bắt buộc đạt theo thiết kế.

Metadata về phạm vi, phiên bản nguồn, mốc chốt và logic giúp lineage giải thích đầu ra. Khi grain thay đổi, cần đánh giá downstream và có kế hoạch chuyển đổi; không âm thầm đổi một dòng/đơn thành một dòng/phiên bản dưới cùng hợp đồng cũ.

## 11. Mẫu ghi grain của một bảng

| Mục | Nội dung cần làm rõ |
|---|---|
| Mục đích | Ai dùng và để trả lời câu hỏi nào? |
| Phát biểu grain | Một dòng đại diện cho sự việc hoặc trạng thái gì? |
| Phạm vi định danh | Nguồn, tổ chức, vùng hoặc phạm vi khác của mã |
| Khóa grain | Những thuộc tính nào nhận diện duy nhất dòng theo hợp đồng? |
| Thời gian | Event time, ngày nghiệp vụ, mốc snapshot và múi giờ |
| Phiên bản | Hiện tại, phiên bản nguồn hay các lần công bố? |
| Chỉ số | Đơn vị, cách tính và khả năng cộng theo từng chiều |
| Quan hệ | Join tới bảng nào, cardinality và điều kiện hiệu lực |
| Dữ liệu vắng hoặc lỗi | Không có dòng, null, 0 và cách ly mang nghĩa gì? |
| Thay đổi | Cập nhật, xóa, dữ liệu trễ và tính lại lịch sử được xử lý ra sao? |
| Kiểm chứng | Kiểm tra khóa, tham chiếu, đối soát và bằng chứng |

Không cần lặp nguyên toàn bộ hồ sơ trong mọi nơi. Có thể có một định nghĩa được quản lý và các liên kết tới mã, kiểm tra, lineage. Điều quan trọng là người triển khai và người sử dụng đọc cùng một nghĩa.

## 12. Bài tập thực hành

### 12.1. Đề bài

Các tình huống dưới đây độc lập.

**A — Dòng bán hàng.** Có hai đơn như phần 5.1: đơn 101 có hai dòng với số lượng 2 và 1, giá trị 60.000 và 40.000; đơn 102 có một dòng số lượng 2, giá trị 200.000. Một bảng xuất có một dòng/dòng hàng và lặp giá trị đầu đơn trên từng dòng.

**B — Snapshot tồn kho.** Dùng bốn dòng tồn kho sản phẩm A ở phần 5.3: W1/W2 lần lượt là 10/4 vào 01/06 và 7/6 vào 02/06.

**C — Phiên bản đơn.** Nguồn giữ sự kiện của một đơn qua ba phiên bản. Phiên bản 1 xuất hiện hai lần vì gửi lại; các bản gửi lại có cùng `event_id` và payload. Phiên bản 2, 3 mỗi phiên bản một sự kiện. Bảng đầu ra được yêu cầu một dòng/đơn hiện tại.

Trả lời:

1. Viết grain và số dòng đầu ra của A. Tính số đơn, dòng hàng, đơn vị sản phẩm và giá trị dòng.
2. Cộng cột giá trị đầu đơn của A cho ra bao nhiêu và vì sao sai với câu hỏi tổng đơn?
3. Với B, viết grain, tính tồn cuối mỗi ngày và giải thích vì sao 27 không phải tồn ngày 02/06.
4. Với C, phân biệt số dòng nhận, số sự kiện duy nhất, số phiên bản và số dòng đầu ra hiện tại.
5. Nêu hai kiểm tra grain và một kiểm tra chỉ số cho mỗi loại bảng bạn thấy cần thiết.

### 12.2. Phần tự đối chiếu

**A:** Grain là một dòng cho mỗi định danh dòng hàng trong một đơn thuộc nguồn tương ứng. Có 3 dòng, 2 đơn, 5 đơn vị sản phẩm, tổng giá trị dòng 300.000 VND. Nếu bảng có nhiều nguồn, khóa không thể chỉ là `(order_id, line_no)` nếu mã trùng giữa nguồn.

Cộng giá trị đầu đơn lặp theo dòng hàng được `100.000 + 100.000 + 200.000 = 400.000 VND`. Tổng đầu đơn đúng là 300.000. Cần tổng hợp từ dữ liệu một dòng/đơn hoặc dùng chỉ số giá trị dòng theo đúng quy tắc. Không dùng `SUM(DISTINCT amount)` để sửa tổng quát vì các đơn khác nhau có thể cùng giá trị.

**B:** Grain là ngày nghiệp vụ/kho/sản phẩm tại mốc chốt đã quy định. Tổng hai kho ngày 01/06 là 14, ngày 02/06 là 13. 27 cộng hai trạng thái của các ngày khác nhau, không phải tồn cuối 02/06. Cần chọn mốc snapshot phù hợp trước khi cộng theo kho.

**C:** Có 4 dòng nhận, 3 sự kiện duy nhất, 3 phiên bản và 1 dòng đầu ra hiện tại. Chọn phiên bản 3 theo thứ tự nguồn đã được xác nhận, không chọn đơn thuần theo thứ tự đến. Nếu chưa biết thứ tự phiên bản hoặc có payload xung đột, cần làm rõ trước khi công bố.

**Kiểm tra:** Với dòng hàng, kiểm tra khóa nguồn/đơn/dòng không rỗng và duy nhất, tham chiếu đơn, đối soát tổng dòng theo đơn. Với snapshot, kiểm tra ngày/kho/sản phẩm duy nhất, đầy đủ các đối tượng kỳ vọng và tổng theo đúng mốc. Với trạng thái đơn, kiểm tra một dòng/đơn hiện tại, phát hiện xung đột phiên bản và xác nhận trạng thái chọn là phiên bản hợp lệ mới nhất. Các kiểm tra phải cùng phạm vi đầu vào và mốc chốt.

## 13. Câu hỏi tự kiểm tra

- Vì sao nhiều dòng cùng mã đơn có thể đúng ở bảng này nhưng sai ở bảng khác?
- Thêm một khóa tự tăng có giải quyết bản sao nghiệp vụ không?
- Khi nào join bổ sung tên sản phẩm giữ nguyên grain, và khi nào làm phình dữ liệu?
- Một số lượng tồn có thể cộng theo những chiều nào trong mô hình của bạn?
- Nếu muốn giữ nhiều lần công bố của cùng ngày, cần thay đổi hợp đồng grain thế nào?
- Một tỷ lệ có cần giữ tử số và mẫu số để tổng hợp lên mức cao hơn không, và vì sao?

Grain là hợp đồng về ý nghĩa của mỗi dòng, không chỉ là một danh sách cột khóa. Khi đối tượng, phạm vi, thời gian và phiên bản được xác định rõ, Data Engineer có thể chọn chỉ số đúng, kiểm soát quan hệ và xây phép biến đổi mà người khác sử dụng được một cách nhất quán.
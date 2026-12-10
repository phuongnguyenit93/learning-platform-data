# Scenario Outline và bảng dữ liệu cho cùng một hành vi

## Mục tiêu và phạm vi

Khi nhiều trường hợp kiểm thử thực hiện cùng một hành vi nhưng dùng dữ liệu đầu vào khác nhau, nhóm có thể mô tả hành vi một lần rồi cung cấp nhiều bộ dữ liệu để kiểm tra. Trong đặc tả bằng ví dụ (Specification by Example), hai cấu trúc thường được dùng là **Scenario Outline với bảng Examples** và **bảng dữ liệu (Data Table) gắn với một bước**.

Cả hai đều giúp trình bày dữ liệu kiểm thử rõ ràng, nhưng phục vụ hai mục đích khác nhau:

- **Scenario Outline** mô tả một kịch bản có các giá trị tham số. Mỗi dòng trong bảng Examples tạo ra một lần thực thi kịch bản với bộ giá trị tương ứng.
- **Data Table** truyền một cấu trúc dữ liệu cho một bước trong kịch bản. Bảng có thể biểu diễn nhiều dòng sản phẩm, nhiều quy tắc, nhiều trường hoặc một tập kết quả cần đối chiếu trong cùng một lần thực thi.

Cả hai đều hữu ích khi mô tả cùng một hành vi, nhưng không thể thay thế nhau trong mọi trường hợp. Bảng dữ liệu không nên biến thành danh sách các kịch bản không liên quan; Scenario Outline cũng không nên được dùng để che giấu những bước thực hiện khác nhau đáng kể.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào cách chọn cấu trúc, thiết kế cột và dòng dữ liệu, xác định kết quả mong đợi, quản lý trường hợp biên và duy trì truy vết. Ví dụ dùng cú pháp Gherkin phổ biến; cách triển khai cụ thể có thể khác tùy công cụ BDD và quy ước của dự án.

Sau bài học, người học có thể:

- Phân biệt Scenario, Scenario Outline, Examples và Data Table.
- Xác định khi nào nhiều trường hợp thực sự là cùng một hành vi.
- Thay thế giá trị tham số trong bước và expected result một cách nhất quán.
- Dùng Data Table để truyền dữ liệu có cấu trúc cho một bước.
- Thiết kế bảng dữ liệu dễ đọc, có kiểu dữ liệu và kết quả kiểm chứng rõ.
- Kết hợp Scenario Outline và Data Table khi một hành vi cần nhiều bộ tham số và một tập dữ liệu con.
- Tránh trùng lặp, tổ hợp dữ liệu dư thừa và các bảng quá khó bảo trì.
- Liên kết từng ví dụ với yêu cầu, quy tắc và test case tương ứng.

## 1. Mô tả cùng một hành vi bằng nhiều ví dụ

Một yêu cầu thường có nhiều ví dụ để thể hiện các trường hợp đầu vào khác nhau. Ví dụ, quy tắc tính phí giao hàng có thể phụ thuộc vào khu vực, tổng tiền hàng và loại thành viên. Nhóm muốn kiểm tra rằng cùng một thao tác tính phí luôn tuân thủ quy tắc trong các trường hợp này.

Nếu viết mỗi trường hợp thành một kịch bản riêng, nội dung có thể lặp lại:

- Người dùng tạo giỏ hàng.
- Người dùng chọn địa chỉ giao hàng.
- Hệ thống tính phí giao hàng.
- Người dùng xem phí và tổng thanh toán.

Phần khác biệt chỉ nằm ở khu vực, tổng tiền, hạng thành viên và phí mong đợi. Scenario Outline giúp mô tả phần hành vi chung một lần, sau đó dùng các dòng Examples để thay thế dữ liệu.

Ví dụ, giả sử quy tắc học tập như sau:

- Khu vực nội thành có phí giao hàng cơ bản 30.000 đồng.
- Khu vực ngoại thành có phí cơ bản 45.000 đồng.
- Thành viên hạng Gold được miễn phí giao hàng.
- Đơn hàng từ 500.000 đồng được miễn phí giao hàng.
- Nếu đồng thời có nhiều điều kiện miễn phí, phí vẫn bằng 0.

Các quy tắc này là dữ liệu minh họa; dự án thực tế cần dùng chính sách đã được phê duyệt. Mục tiêu của ví dụ là cho thấy một hành vi tính phí có thể được kiểm tra với nhiều bộ dữ liệu.

## 2. Phân biệt Scenario, Scenario Outline, Examples và Data Table

### 2.1. Scenario

Scenario mô tả một trường hợp cụ thể với dữ liệu và kết quả cụ thể. Dùng khi hành vi chỉ cần một ví dụ riêng hoặc khi các bước của trường hợp đó khác biệt đáng kể.

~~~gherkin
Scenario: Thành viên Gold được miễn phí giao hàng
  Given khách hàng có hạng thành viên "Gold"
  And giỏ hàng có tổng tiền 300000 đồng
  And địa chỉ giao hàng thuộc khu vực "Nội thành"
  When khách hàng yêu cầu tính phí giao hàng
  Then phí giao hàng là 0 đồng
~~~

Scenario này mô tả một tình huống xác định. Dữ liệu đã được viết trực tiếp trong các bước, nên không cần bảng Examples.

### 2.2. Scenario Outline

Scenario Outline là mẫu kịch bản có tham số. Các giá trị nằm trong dấu ngoặc nhọn góc, ví dụ <membership>, được thay bằng dữ liệu trong bảng Examples.

~~~gherkin
Scenario Outline: Tính phí giao hàng theo hạng thành viên và khu vực
  Given khách hàng có hạng thành viên "<membership>"
  And giỏ hàng có tổng tiền <subtotal> đồng
  And địa chỉ giao hàng thuộc khu vực "<area>"
  When khách hàng yêu cầu tính phí giao hàng
  Then phí giao hàng là <shipping_fee> đồng

  Examples:
    | membership | subtotal | area        | shipping_fee |
    | Standard   | 300000   | Nội thành   | 30000        |
    | Standard   | 300000   | Ngoại thành | 45000        |
    | Gold       | 300000   | Nội thành   | 0            |
    | Standard   | 500000   | Ngoại thành | 0            |
~~~

Mỗi dòng trong Examples là một bộ dữ liệu độc lập cho cùng mẫu kịch bản. Với bốn dòng, công cụ BDD thông thường tạo bốn lần thực thi. Các bước vẫn giống nhau; chỉ các giá trị tham số thay đổi.

### 2.3. Examples

Examples là bảng chứa dữ liệu dùng để thay thế các placeholder trong Scenario Outline. Cần bảo đảm:

- Tên cột khớp chính xác với placeholder trong kịch bản.
- Mỗi dòng có đủ số giá trị và đúng thứ tự cột.
- Giá trị được viết theo định dạng mà step definition có thể chuyển đổi.
- Mỗi dòng thể hiện một trường hợp có mục tiêu kiểm thử rõ.
- Kết quả mong đợi có thể suy ra từ quy tắc hoặc oracle đã xác nhận.

Có thể dùng nhiều bảng Examples để phân nhóm trường hợp, ví dụ luồng thành công và luồng từ chối. Tùy công cụ, mỗi bảng Examples có thể có tên hoặc tag riêng để hỗ trợ lọc và báo cáo.

### 2.4. Data Table

Data Table là bảng gắn với một bước cụ thể trong Scenario hoặc Scenario Outline. Bảng được truyền như một đối số của bước đó. Nó thường mô tả một tập hợp phần tử hoặc một cấu trúc dữ liệu mà bước cần xử lý.

Ví dụ, một lần tính tổng giỏ hàng có nhiều dòng sản phẩm:

~~~gherkin
Scenario: Tính tổng giỏ hàng có nhiều sản phẩm
  Given giỏ hàng có các mặt hàng:
    | product  | quantity | unit_price |
    | Notebook | 2        | 50000      |
    | Pen      | 3        | 10000      |
    | Bag      | 1        | 200000     |
  When hệ thống tính tổng tiền hàng
  Then tổng tiền hàng là 330000 đồng
~~~

Bảng này là dữ liệu đầu vào của bước Given. Một Scenario duy nhất nhận toàn bộ bảng và thực hiện một lần tính tổng. Các dòng không tự động tạo ra nhiều lần chạy độc lập như Examples.

### 2.5. So sánh nhanh

| Tiêu chí | Scenario Outline + Examples | Data Table |
|---|---|---|
| Vai trò | Lặp cùng mẫu kịch bản với nhiều bộ tham số. | Truyền một tập dữ liệu có cấu trúc vào một bước. |
| Đơn vị lặp | Mỗi dòng Examples là một lần chạy kịch bản. | Toàn bộ bảng được xử lý trong một lần chạy của kịch bản. |
| Vị trí | Examples nằm sau Scenario Outline. | Gắn ngay sau bước Given, When hoặc Then. |
| Cách truy cập | Placeholder được thay bằng giá trị của dòng hiện tại. | Step definition nhận bảng như một đối số. |
| Dữ liệu phù hợp | Các biến thể của cùng hành vi: loại tài khoản, số tiền, kết quả. | Danh sách mặt hàng, nhiều quy tắc, nhiều bản ghi hoặc nhiều trường liên quan. |
| Kết quả | Có thể là một placeholder trong mỗi dòng Examples. | Có thể xác minh cả bảng hoặc một kết quả tổng hợp. |
| Sai lầm thường gặp | Đưa các hành vi khác nhau vào chung một outline. | Dùng bảng như một tập các kịch bản độc lập mà không xác định ý nghĩa của cả tập. |

Một cách ghi nhớ hữu ích: Examples trả lời “cùng kịch bản này cần chạy với những bộ tham số nào?”, còn Data Table trả lời “bước này cần nhận tập dữ liệu nào trong lần chạy hiện tại?”.

## 3. Xác định khi nào các trường hợp là cùng một hành vi

Không nên gom các trường hợp chỉ vì chúng thuộc cùng một tính năng. Trước khi tạo Scenario Outline, hãy so sánh cấu trúc hành vi.

Các trường hợp phù hợp với một Scenario Outline thường có:

- Cùng mục tiêu nghiệp vụ.
- Cùng chuỗi hành động hoặc cùng cấu trúc Given/When/Then.
- Cùng loại kết quả cần xác minh.
- Khác nhau chủ yếu ở giá trị đầu vào, trạng thái ban đầu hoặc kết quả tương ứng.
- Có thể diễn đạt bằng một mẫu kịch bản mà không phải thêm nhiều nhánh bước đặc biệt.

Ví dụ, kiểm tra phí giao hàng cho Standard và Gold là cùng hành vi nếu cả hai đều gọi thao tác tính phí và xác minh kết quả. Hạng thành viên chỉ là một tham số.

Ngược lại, các trường hợp sau có thể cần Scenario riêng:

- Một trường hợp khách hàng tự hủy đơn, trường hợp khác nhân viên quản trị cưỡng chế hủy.
- Một luồng xác thực bằng mật khẩu, luồng khác xác thực bằng sinh trắc học với các bước và rủi ro khác nhau.
- Một trường hợp thanh toán thành công đồng bộ, trường hợp khác xử lý webhook bất đồng bộ với trạng thái và điểm quan sát khác nhau.
- Một trường hợp chỉ kiểm tra giao diện, trường hợp khác cần xác minh giao dịch với hệ thống bên ngoài.

Nếu outline cần nhiều điều kiện kiểu “nếu loại A thì bước này, nếu loại B thì bỏ qua bước kia”, kịch bản có thể đã gộp những hành vi khác nhau. Hãy xem xét tách Scenario để người đọc hiểu mục tiêu và kết quả dễ hơn.

### 3.1. Bảng quyết định có thể hỗ trợ Examples

Khi hành vi phụ thuộc vào nhiều điều kiện, bảng quyết định giúp xác định các quy tắc cần có trước khi tạo Examples.

Ví dụ tính phí giao hàng:

| Quy tắc | Thành viên Gold | Đơn hàng đạt ngưỡng | Kết quả |
|---|---|---|---|
| R1 | Có | Không | Miễn phí |
| R2 | Không | Có | Miễn phí |
| R3 | Không | Không | Thu phí theo khu vực |
| R4 | Có | Có | Miễn phí |

Sau khi loại bỏ các tổ hợp trùng kết quả hoặc không cần thiết theo mục tiêu kiểm thử, chọn các dòng Examples đại diện. Nếu cần kiểm tra ưu tiên, thông báo hoặc nhánh riêng, hãy giữ các trường hợp đó dù kết quả cuối có thể giống nhau.

## 4. Thiết kế Scenario Outline

### 4.1. Viết tên kịch bản theo hành vi

Tên nên mô tả mục tiêu hoặc quy tắc đang được kiểm tra, không chỉ nói rằng dữ liệu thay đổi.

Tên chưa rõ:

- Tính phí với nhiều dữ liệu.
- Kiểm tra các trường hợp.
- Scenario Outline 1.

Tên rõ hơn:

- Tính phí giao hàng theo hạng thành viên, ngưỡng đơn hàng và khu vực.
- Từ chối áp dụng mã giảm giá khi đơn hàng chưa đạt ngưỡng.
- Xác định trạng thái đơn hàng sau mỗi kết quả thanh toán.

Tên rõ giúp người đọc hiểu mục tiêu ngay cả khi chưa xem bảng Examples.

### 4.2. Chọn placeholder có ý nghĩa

Placeholder nên có tên thể hiện ý nghĩa nghiệp vụ:

~~~gherkin
Given khách hàng có hạng thành viên "<membership>"
And giỏ hàng có tổng tiền <subtotal> đồng
When khách hàng yêu cầu tính phí giao hàng
Then phí giao hàng là <shipping_fee> đồng
~~~

Tránh tên chung chung như <value1>, <x>, <data> hoặc <result> nếu chúng không giải thích được dữ liệu. Nếu có nhiều loại kết quả, dùng tên phân biệt như <expected_fee>, <expected_status> hoặc <error_code>.

### 4.3. Giữ điều kiện chung ở trong kịch bản

Các tiền điều kiện giống nhau cho mọi dòng nên đặt trong Background hoặc trong các bước Given của Scenario Outline, tùy khả năng tái sử dụng và mức rõ ràng.

Ví dụ, nếu mọi test đều dùng một cấu hình phí giao hàng đã được chuẩn bị, có thể mô tả cấu hình đó trong Background. Nếu một điều kiện chỉ đúng với một số dòng Examples, nên biến nó thành tham số hoặc tách nhóm trường hợp.

Không đưa dữ liệu biến đổi vào Background nếu nó làm mất khả năng nhìn thấy dữ liệu của từng trường hợp. Người đọc cần biết mỗi dòng Examples thay đổi điều gì.

### 4.4. Đặt expected result trong Examples khi kết quả thay đổi theo đầu vào

Ví dụ:

~~~gherkin
Scenario Outline: Tính phí giao hàng theo khu vực
  Given địa chỉ giao hàng thuộc khu vực "<area>"
  When hệ thống tính phí giao hàng
  Then phí giao hàng là <expected_fee> đồng

  Examples:
    | area        | expected_fee |
    | Nội thành   | 30000        |
    | Ngoại thành | 45000        |
~~~

Đặt expected result trực tiếp trong bảng giúp người đọc so sánh đầu vào và đầu ra. Tuy nhiên, giá trị mong đợi phải được xác định độc lập từ oracle, không được lấy từ kết quả chạy của hệ thống đang kiểm thử mà chưa xác minh.

### 4.5. Dùng nhiều bảng Examples để nhóm trường hợp

Có thể chia các ví dụ theo mục tiêu:

~~~gherkin
Scenario Outline: Tính phí giao hàng theo chính sách
  Given khách hàng có hạng "<membership>"
  And tổng tiền hàng là <subtotal> đồng
  And khu vực giao hàng là "<area>"
  When hệ thống tính phí giao hàng
  Then phí giao hàng là <expected_fee> đồng

  Examples: Phí cơ bản
    | membership | subtotal | area        | expected_fee |
    | Standard   | 300000   | Nội thành   | 30000        |
    | Standard   | 300000   | Ngoại thành | 45000        |

  Examples: Miễn phí
    | membership | subtotal | area        | expected_fee |
    | Gold       | 300000   | Nội thành   | 0            |
    | Standard   | 500000   | Ngoại thành | 0            |
~~~

Tên bảng làm rõ nhóm quy tắc. Khả năng gắn tag, tên báo cáo và cách lọc của nhiều bảng Examples tùy công cụ BDD; cần kiểm tra cách framework đang dùng xử lý chúng.

## 5. Thiết kế bảng Examples có chất lượng

Một bảng Examples tốt phải giúp người đọc hiểu được mỗi dòng đang kiểm tra điều gì.

### 5.1. Mỗi dòng là một trường hợp có mục đích

Không thêm hàng chỉ để tăng số lượng. Mỗi dòng nên kiểm tra một biến thể, ranh giới, quy tắc hoặc rủi ro đã xác định.

Ví dụ, với ngưỡng tối thiểu 500.000 đồng, các dòng sau có mục tiêu rõ:

| subtotal | expected_eligibility | Mục tiêu |
|---:|---|---|
| 499999 | Rejected | Ngay dưới ngưỡng. |
| 500000 | Accepted | Đúng tại ngưỡng. |
| 500001 | Accepted | Ngay trên ngưỡng. |

Ba dòng thể hiện phân tích giá trị biên. Nếu chỉ dùng 300.000 và 900.000 đồng, nhóm chưa kiểm tra trực tiếp lỗi so sánh tại ngưỡng.

### 5.2. Bao phủ lớp tương đương và trường hợp biên

Có thể xây Examples từ các lớp tương đương:

- Đầu vào hợp lệ.
- Đầu vào không hợp lệ.
- Đầu vào thiếu.
- Đầu vào sai kiểu hoặc định dạng.
- Giá trị thấp nhất, cao nhất.
- Giá trị ngay dưới, tại và ngay trên biên.
- Trạng thái hợp lệ và không hợp lệ.

Không phải lúc nào cũng cần ba giá trị ở mọi biên. Chọn số điểm theo kỹ thuật áp dụng, loại dữ liệu và rủi ro. Với nhiều chiều đầu vào, hãy xác định biên của từng chiều và các tổ hợp quan trọng.

### 5.3. Tách biến đầu vào và kết quả mong đợi

Tên cột nên phân biệt rõ dữ liệu đầu vào và expected result. Ví dụ:

| customer_type | order_total | expected_discount | expected_status |
|---|---:|---:|---|
| Standard | 800000 | 80000 | Applied |
| Gold | 800000 | 80000 | Applied |
| Standard | 300000 | 0 | Rejected |

Tránh dùng một cột result vừa chứa số tiền, vừa chứa trạng thái hoặc thông báo. Khi có nhiều thuộc tính đầu ra, hãy tách cột để assertion rõ ràng.

### 5.4. Dùng kiểu dữ liệu nhất quán

Ví dụ, cột số tiền nên dùng số thuần như 800000, không trộn 800.000đ, 800000 VND, 0 và “miễn phí” trong cùng cột. Đơn vị và định dạng có thể được mô tả trong tên cột hoặc phần Given.

Tương tự:

- Boolean dùng một quy ước nhất quán như true và false.
- Ngày giờ dùng định dạng đã thống nhất, có múi giờ nếu cần.
- Enum dùng đúng giá trị mà đặc tả quy định.
- Giá trị rỗng phải phân biệt với chuỗi rỗng, null hoặc trường không được gửi.

Kiểu chuyển đổi dữ liệu phụ thuộc step definition và framework. Bảng chỉ rõ ràng khi cách đọc từng giá trị được thống nhất.

### 5.5. Không đưa quá nhiều ý nghĩa vào một ô

Một ô như “Gold, 800000, Nội thành, không lỗi” trộn nhiều trường, khó phân tích và dễ sai khi cập nhật. Mỗi cột nên biểu diễn một thuộc tính.

Nếu một trường chứa nội dung dài hoặc cấu trúc lồng nhau, cân nhắc dùng Data Table cho bước tương ứng hoặc tạo dữ liệu qua fixture có tên và mô tả rõ.

### 5.6. Đặt tên và định danh cho ví dụ khi cần truy vết

Một số framework cho phép thêm cột mô tả như case_id hoặc description:

~~~gherkin
Examples:
  | case_id  | description         | subtotal | expected_fee |
  | SHIP-001 | Dưới ngưỡng miễn phí | 499999   | 30000        |
  | SHIP-002 | Đúng ngưỡng miễn phí | 500000   | 0            |
~~~

case_id có thể được dùng trong log hoặc báo cáo nếu framework hỗ trợ. Nếu không, vẫn có thể dùng tên Examples, tag hoặc quy ước quản lý test case để liên kết kết quả thực thi với mã kiểm thử.

## 6. Dùng Data Table cho dữ liệu có cấu trúc trong một lần chạy

Data Table phù hợp khi một bước cần nhận nhiều hàng dữ liệu cùng lúc. Các hàng có quan hệ với nhau hoặc cùng tạo thành một đầu vào tổng hợp.

### 6.1. Bảng có header

Ví dụ, kiểm tra tổng giỏ hàng:

~~~gherkin
Scenario: Tính tổng giỏ hàng có nhiều sản phẩm
  Given giỏ hàng có các mặt hàng:
    | product  | quantity | unit_price |
    | Notebook | 2        | 50000      |
    | Pen      | 3        | 10000      |
    | Bag      | 1        | 200000     |
  When hệ thống tính tổng tiền hàng
  Then tổng tiền hàng là 330000 đồng
~~~

Step definition nhận bảng, đọc từng dòng thành một mặt hàng, sau đó thiết lập toàn bộ giỏ hàng. Expected result là tổng của tất cả dòng: 2 × 50.000 + 3 × 10.000 + 1 × 200.000 = 330.000 đồng.

Ở đây, ba dòng sản phẩm không tạo ba lần thực thi. Chúng là ba phần tử trong cùng một giỏ hàng.

### 6.2. Bảng không có header

Một bảng không có hàng tiêu đề phù hợp khi các hàng có cùng cấu trúc cố định và ý nghĩa cột đã rõ từ tên bước.

~~~gherkin
Given danh sách mã sản phẩm cần kiểm tra:
  | SKU-001 |
  | SKU-002 |
  | SKU-003 |
~~~

Cần bảo đảm step definition hiểu rõ mỗi hàng chỉ có một giá trị. Nếu có nhiều cột, nên dùng header để tránh phải nhớ vị trí.

### 6.3. Data Table biểu diễn dữ liệu kỳ vọng

Bảng có thể mô tả toàn bộ kết quả cần so sánh:

~~~gherkin
Then kết quả tồn kho theo kho là:
  | warehouse | available |
  | HCM-01    | 12        |
  | HN-01     | 8         |
~~~

Step này cần xác định rõ có yêu cầu đúng thứ tự hàng hay chỉ so sánh tập hợp theo khóa warehouse. Nếu thứ tự không thuộc hợp đồng, phép so sánh nên dựa trên khóa để tránh test phụ thuộc vào cách sắp xếp không được quy định.

### 6.4. Data Table truyền bảng quy tắc

Ví dụ một bước có thể nhận nhiều dòng điều kiện để cấu hình quy tắc:

~~~gherkin
Given bảng phí giao hàng được cấu hình:
  | area        | base_fee |
  | Nội thành   | 30000    |
  | Ngoại thành | 45000    |
~~~

Đây là dữ liệu cấu hình đầu vào của một lần chạy. Cần phân biệt cấu hình dùng để thiết lập fixture với dữ liệu mà test case đang xác minh. Nếu cả expected result và dữ liệu cấu hình đều được tạo từ cùng một nguồn không độc lập, test có thể không phát hiện lỗi cấu hình.

### 6.5. Cách đọc và xác minh Data Table

Tùy công cụ, Data Table có thể được chuyển thành danh sách hàng, bản đồ khóa-giá trị hoặc đối tượng theo header. Dù dùng kiểu nào, cần quy định:

- Header có bắt buộc không?
- Tên cột có phân biệt chữ hoa và chữ thường không?
- Cột nào bắt buộc, cột nào tùy chọn?
- Giá trị được chuyển đổi thành số, ngày hoặc boolean ra sao?
- Có cho phép hàng trùng không?
- Thứ tự hàng có ý nghĩa không?
- Bảng rỗng được xử lý thế nào?
- Lỗi khi thiếu cột hoặc thừa cột được báo ra sao?

Nếu Data Table chứa kết quả kỳ vọng, phải xác định phép so sánh và thuộc tính nào được kiểm tra. Không nên chỉ so sánh số hàng nếu nội dung và quan hệ giữa các trường mới là điều quan trọng.

## 7. Kết hợp Scenario Outline và Data Table

Có trường hợp cần nhiều lần chạy cho các tham số chính, nhưng mỗi lần chạy lại cần một tập dữ liệu có cấu trúc. Khi đó có thể kết hợp Scenario Outline với Data Table.

Ví dụ, cùng một hành vi tính tổng đơn hàng được chạy cho hai loại giỏ hàng. Mỗi dòng Examples chọn một tập dữ liệu có tên; bước Given dùng tên đó để nạp Data Table tương ứng từ fixture.

~~~gherkin
Scenario Outline: Tính tổng giỏ hàng
  Given giỏ hàng mẫu "<cart_fixture>"
  When hệ thống tính tổng tiền hàng
  Then tổng tiền hàng là <expected_total> đồng

  Examples:
    | cart_fixture | expected_total |
    | CART-SMALL   | 130000         |
    | CART-MIXED   | 330000         |
~~~

Trong trường hợp này, bảng Examples chứa tham số và expected result; fixture chứa các dòng sản phẩm của từng giỏ hàng. Cần quản lý fixture sao cho người đọc có thể tìm thấy dữ liệu và kiểm tra nó.

Nếu công cụ hỗ trợ truyền Data Table trực tiếp cùng mỗi ví dụ thì có thể dùng cách đó, nhưng phải xem xét khả năng đọc, báo cáo và bảo trì. Một bảng lồng quá sâu thường làm đặc tả khó hiểu; fixture có tên rõ có thể dễ quản lý hơn.

### 7.1. Ví dụ kết hợp trực tiếp

Một số công cụ hoặc quy ước step có thể cho phép Scenario Outline thay đổi một tham số, trong khi Data Table ở bước vẫn cung cấp danh sách mặt hàng giống nhau cho mọi dòng:

~~~gherkin
Scenario Outline: Tính tổng đơn hàng theo loại khách hàng
  Given khách hàng thuộc nhóm "<customer_type>"
  And giỏ hàng có các mặt hàng:
    | product  | quantity | unit_price |
    | Notebook | 2        | 50000      |
    | Pen      | 3        | 10000      |
  When hệ thống tính tổng đơn hàng
  Then tổng tiền hàng là 130000 đồng
  And nhóm khách hàng được ghi nhận là "<customer_type>"

  Examples:
    | customer_type |
    | Standard      |
    | Gold          |
~~~

Trong ví dụ này, Data Table là đầu vào cấu trúc cố định; Examples tạo hai lần chạy cho hai nhóm khách hàng. Nếu nhóm khách hàng làm thay đổi mức giá hoặc chiết khấu, expected result cũng cần thay đổi theo từng dòng và phải được thể hiện rõ trong Examples hoặc một oracle độc lập.

### 7.2. Khi không nên kết hợp

Không nên kết hợp chỉ để giảm số lượng Scenario. Nếu mỗi nhóm khách hàng có các bước khác nhau, quyền khác nhau hoặc kết quả khác bản chất, hãy tách kịch bản. Nếu Data Table chỉ có một giá trị đơn giản, placeholder trong Scenario Outline có thể dễ đọc hơn.

## 8. Từ yêu cầu đến Examples và Data Table

Có thể áp dụng quy trình sau:

1. **Xác định hành vi:** nêu một thao tác hoặc quy tắc cần kiểm tra.
2. **Xác định phần cố định:** tìm các bước và điều kiện giống nhau ở mọi trường hợp.
3. **Xác định biến số:** liệt kê đầu vào, trạng thái và kết quả thay đổi.
4. **Chọn cấu trúc:** dùng Scenario Outline cho bộ tham số lặp; dùng Data Table cho tập dữ liệu trong một lần chạy.
5. **Xác định oracle:** lấy kết quả từ yêu cầu, quy tắc, công thức hoặc nguồn đã phê duyệt.
6. **Chọn ví dụ đại diện:** bao gồm lớp tương đương, giá trị biên, tổ hợp điều kiện và ngoại lệ quan trọng.
7. **Đặt tên cột:** phân biệt đầu vào, kết quả mong đợi và định danh trường hợp.
8. **Rà soát tính nhất quán:** kiểm tra placeholder, header, kiểu dữ liệu và kết quả.
9. **Liên kết truy vết:** gắn từng dòng hoặc nhóm ví dụ với requirement ID, rule ID và test case ID.
10. **Thực thi và bảo trì:** xem báo cáo theo từng ví dụ, cập nhật dữ liệu khi quy tắc thay đổi.

### 8.1. Mẫu rà soát thiết kế

| Câu hỏi | Scenario Outline | Data Table |
|---|---|---|
| Mỗi dòng có tạo lần chạy riêng không? | Có. | Không, toàn bộ bảng thuộc một lần chạy. |
| Các giá trị khác nhau có cùng mục tiêu hành vi không? | Cần có. | Các hàng cần cùng cấu trúc và ý nghĩa trong bước. |
| Có thể xác định expected result cho từng trường hợp không? | Cần cho từng dòng hoặc thuộc tính. | Cần cho tập dữ liệu hoặc kết quả tổng hợp. |
| Có header và kiểu dữ liệu rõ không? | Header phải khớp placeholder. | Header cần khớp cách step đọc dữ liệu. |
| Có dữ liệu dư thừa không? | Loại bỏ dòng không bổ sung độ bao phủ có ý nghĩa. | Loại bỏ hàng trùng hoặc không có vai trò nghiệp vụ. |
| Có truy vết được không? | Dùng mã ví dụ, tag hoặc báo cáo từng dòng. | Liên kết với test case chứa bước sử dụng bảng. |

## 9. Quản lý số lượng ví dụ và tránh bùng nổ tổ hợp

Scenario Outline giúp giảm lặp, nhưng không tự động làm bộ kiểm thử hiệu quả. Khi có nhiều tham số, số tổ hợp có thể tăng rất nhanh.

Ví dụ, nếu có:

- 3 hạng thành viên.
- 4 khu vực giao hàng.
- 5 mức tổng tiền.
- 2 trạng thái khuyến mãi.

Tích Descartes tạo 3 × 4 × 5 × 2 = 120 tổ hợp. Không phải mọi tổ hợp đều có giá trị như nhau.

Để chọn tập ví dụ hợp lý:

- Dùng phân lớp tương đương để chọn đại diện.
- Dùng giá trị biên cho ngưỡng quan trọng.
- Dùng bảng quyết định để xác định các tổ hợp điều kiện làm thay đổi hành vi.
- Dùng pairwise hoặc kỹ thuật tổ hợp phù hợp khi tương tác giữa các tham số là rủi ro.
- Bổ sung trường hợp rủi ro cao, lịch sử lỗi và ngoại lệ nghiệp vụ.
- Tránh lặp lại nhiều dòng có cùng điều kiện và cùng expected result mà không thêm giá trị kiểm thử.

Pairwise có thể giảm số tổ hợp cần chạy, nhưng không bảo đảm phát hiện lỗi phụ thuộc vào ba hoặc nhiều điều kiện đồng thời. Nếu quy tắc nghiệp vụ có tương tác cụ thể, phải giữ tổ hợp đó dù kỹ thuật giảm tổ hợp không chọn ra.

### 9.1. Phân biệt độ bao phủ với số dòng

Một bảng có 100 dòng vẫn có thể bỏ sót biên quan trọng. Một bảng có 8 dòng có thể bao phủ tốt các quy tắc chính nếu mỗi dòng được chọn có chủ đích.

Đánh giá chất lượng dựa trên:

- Quy tắc nào được kiểm tra.
- Lớp đầu vào nào được đại diện.
- Biên nào được kiểm tra.
- Tổ hợp nào có ảnh hưởng đến kết quả.
- Nhánh thành công và từ chối nào được xác minh.
- Rủi ro nào còn chưa có ví dụ.
- Mỗi dòng có thể giải thích được mục đích hay không.

## 10. Viết bước rõ ràng và tránh phụ thuộc vào dữ liệu ngầm

Scenario Outline và Data Table chỉ hữu ích nếu các bước mô tả hành vi ở mức nghiệp vụ.

### 10.1. Tránh bước mang chi tiết triển khai

Bước chưa tốt:

~~~gherkin
When gửi POST tới /api/v2/shipping/calculate với JSON body
Then response có status 200
~~~

Bước rõ hơn:

~~~gherkin
When khách hàng yêu cầu tính phí giao hàng
Then phí giao hàng được tính theo chính sách hiện hành
~~~

Chi tiết HTTP có thể cần cho kiểm thử API chuyên biệt, nhưng trong đặc tả hành vi nghiệp vụ, nên mô tả hành động theo ngôn ngữ người dùng hoặc nghiệp vụ. Dù dùng cách viết nào, expected result vẫn phải xác định rõ thuộc tính cần kiểm tra.

### 10.2. Tránh dữ liệu ẩn trong step definition

Nếu một bước tự tạo tài khoản Gold, tự thêm sản phẩm và tự cấu hình phí mà không thể hiện trong Scenario, người đọc khó hiểu điều kiện đầu vào. Đưa các điều kiện quan trọng vào Given, Background hoặc fixture có tên và tài liệu rõ.

Dữ liệu kỹ thuật có thể được tạo trong bước hỗ trợ, nhưng không nên che giấu quy tắc nghiệp vụ ảnh hưởng đến kết quả.

### 10.3. Không biến bảng thành ngôn ngữ lập trình

Một Data Table với nhiều cột cờ điều khiển như skip_step_a, run_step_b, if_status_x, use_flow_y có thể khiến đặc tả trở thành cấu hình điều khiển phức tạp. Nếu các dòng cần hành vi khác nhau, tách Scenario.

Tương tự, không nên tạo một Scenario Outline với hàng chục placeholder mà người đọc không thể hiểu quan hệ. Chọn các tham số thực sự cần thiết cho mục tiêu của kịch bản.

## 11. Ví dụ hoàn chỉnh: áp dụng mã giảm giá bằng Scenario Outline và Data Table

Giả sử quy tắc minh họa đã được xác nhận:

- Mã SAVE10 đang hoạt động và còn hạn.
- Tài khoản chưa sử dụng mã.
- Tiền hàng từ 500.000 đồng trở lên.
- Mức giảm 10%, tối đa 150.000 đồng.
- Chỉ có một mã được áp dụng cho một đơn hàng.

### 11.1. Scenario Outline cho các mức tiền hàng

~~~gherkin
Scenario Outline: Áp dụng mã giảm giá theo ngưỡng và mức trần
  Given mã giảm giá "SAVE10" đang hoạt động
  And tài khoản chưa sử dụng mã
  And đơn hàng có tiền hàng <subtotal> đồng
  And đơn hàng chưa áp dụng mã khác
  When khách hàng áp dụng mã "SAVE10"
  Then kết quả áp dụng mã là "<expected_status>"
  And số tiền giảm là <expected_discount> đồng
  And tổng tiền sau giảm là <expected_total> đồng

  Examples:
    | subtotal | expected_status | expected_discount | expected_total |
    | 499999   | Rejected        | 0                 | 499999         |
    | 500000   | Applied         | 50000             | 450000         |
    | 800000   | Applied         | 80000             | 720000         |
    | 1500000  | Applied         | 150000            | 1350000        |
    | 2000000  | Applied         | 150000            | 1850000        |
~~~

Các dòng kiểm tra ngay dưới ngưỡng, đúng ngưỡng, trên ngưỡng, điểm chạm trần và trên mức trần. Mỗi dòng tạo một lần chạy riêng, còn các điều kiện chung được giữ trong cùng mẫu.

### 11.2. Data Table cho giỏ hàng nhiều mặt hàng

~~~gherkin
Scenario: Áp dụng mã giảm giá cho giỏ hàng có nhiều mặt hàng
  Given mã giảm giá "SAVE10" đang hoạt động
  And tài khoản chưa sử dụng mã
  And giỏ hàng có các mặt hàng:
    | product  | quantity | unit_price |
    | Notebook | 2        | 200000     |
    | Pen      | 5        | 10000      |
    | Bag      | 1        | 250000     |
  When khách hàng áp dụng mã "SAVE10"
  Then tiền hàng là 700000 đồng
  And số tiền giảm là 70000 đồng
  And tổng tiền sau giảm là 630000 đồng
~~~

Bảng Data Table là một giỏ hàng gồm ba dòng. Hệ thống tính tổng một lần trên toàn bộ giỏ hàng. Với tiền hàng 700.000 đồng, mức giảm là 70.000 đồng và tổng sau giảm là 630.000 đồng theo quy tắc minh họa.

### 11.3. Khi nào tách thành nhiều Scenario?

Nếu mã hết hạn, tài khoản đã dùng mã hoặc đơn hàng đang có mã khác, các điều kiện đầu vào và mục tiêu từ chối khác nhau. Có thể tạo Scenario riêng hoặc một Scenario Outline nhóm các nguyên nhân từ chối nếu hành động và kết quả kiểm tra cùng cấu trúc.

Ví dụ:

~~~gherkin
Scenario Outline: Từ chối mã giảm giá khi không đủ điều kiện
  Given mã giảm giá có trạng thái "<coupon_state>"
  And tài khoản có trạng thái sử dụng mã "<usage_state>"
  And đơn hàng có tiền hàng <subtotal> đồng
  When khách hàng áp dụng mã giảm giá
  Then mã bị từ chối với lý do "<expected_reason>"

  Examples:
    | coupon_state | usage_state | subtotal | expected_reason |
    | Expired      | Unused      | 800000   | CouponExpired   |
    | Active       | Used        | 800000   | AlreadyUsed     |
    | Active       | Unused      | 499999   | BelowMinimum    |
~~~

Outline này phù hợp nếu cùng một thao tác và cùng cách kiểm tra lỗi được dùng cho cả ba trường hợp. Nếu mỗi nguyên nhân yêu cầu bước chuẩn bị hoặc cơ chế quan sát khác nhau, tách thành Scenario riêng để tránh điều kiện ẩn.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm mỗi dòng Data Table là một lần chạy Scenario. | Hiểu sai số lần thực thi và cách dữ liệu được xử lý. | Nhớ rằng mỗi dòng Examples tạo lần chạy; Data Table được truyền nguyên bảng vào một bước. |
| Dùng Scenario Outline cho các hành vi khác nhau. | Kịch bản có nhiều nhánh, khó đọc và khó bảo trì. | Tách Scenario theo mục tiêu hoặc chuỗi hành động khác nhau. |
| Placeholder không khớp header. | Framework không thay được tham số hoặc bước nhận dữ liệu sai. | Kiểm tra tên placeholder, header và quy ước phân biệt chữ hoa/thường. |
| Không ghi expected result cho từng ví dụ. | Không thể kết luận rõ từng lần chạy. | Thêm cột expected hoặc mô tả thuộc tính kết quả có thể kiểm chứng. |
| Dùng một cột cho nhiều loại dữ liệu. | Khó chuyển đổi, so sánh và đọc bảng. | Tách cột theo thuộc tính và dùng kiểu dữ liệu nhất quán. |
| Tạo quá nhiều tổ hợp. | Bộ kiểm thử chậm, khó duy trì và nhiều dòng ít giá trị. | Dùng phân lớp, giá trị biên, bảng quyết định và lựa chọn tổ hợp theo rủi ro. |
| Dùng dữ liệu ngầm trong step definition. | Người đọc không biết điều kiện thực tế của kịch bản. | Hiển thị điều kiện quan trọng trong Given hoặc fixture có tên. |
| Dùng Data Table để điều khiển luồng. | Đặc tả trở nên giống cấu hình lập trình. | Tách các hành vi khác nhau thành Scenario riêng. |
| Bỏ qua ý nghĩa thứ tự trong Data Table. | Test có thể phụ thuộc vào thứ tự không được yêu cầu. | Xác định thứ tự có thuộc hợp đồng hay không và chọn cách so sánh phù hợp. |
| Không truy vết từng ví dụ. | Khó biết dòng nào bao phủ quy tắc nào khi thay đổi. | Gắn case ID, nhóm Examples hoặc liên kết test management. |

## 13. Danh sách rà soát trước khi bàn giao

Trước khi dùng Scenario Outline và Data Table làm cơ sở thực thi, hãy xác nhận:

- [ ] Mỗi Scenario Outline mô tả một hành vi và mục tiêu kiểm thử nhất quán.
- [ ] Các trường hợp có cùng cấu trúc hành động và kết quả cần kiểm tra.
- [ ] Placeholder có tên rõ và khớp chính xác với header Examples.
- [ ] Mỗi dòng Examples là một bộ dữ liệu có mục đích và expected result rõ.
- [ ] Đã chọn ví dụ cho lớp tương đương, giá trị biên và tổ hợp quan trọng.
- [ ] Data Table được gắn đúng bước và toàn bộ bảng có ý nghĩa trong một lần chạy.
- [ ] Header, kiểu dữ liệu, giá trị rỗng và quy tắc thứ tự được xác định.
- [ ] Không có dữ liệu ngầm quan trọng bị giấu trong step definition.
- [ ] Không dùng bảng để điều khiển các luồng hành vi khác nhau.
- [ ] Số lượng ví dụ phù hợp với rủi ro và mục tiêu bao phủ.
- [ ] Expected result được xác định từ oracle có thẩm quyền.
- [ ] Mỗi ví dụ hoặc nhóm ví dụ liên kết được với yêu cầu và test case ID.
- [ ] Báo cáo thực thi có thể xác định dòng dữ liệu nào đạt hoặc thất bại.

## Kết luận

Scenario Outline và Examples phù hợp khi nhiều trường hợp kiểm tra cùng một hành vi với các bộ tham số khác nhau. Data Table phù hợp khi một bước cần nhận một tập dữ liệu có cấu trúc trong một lần chạy. Hai cấu trúc có thể kết hợp để mô tả các biến thể của cùng hành vi, trong khi vẫn giữ được dữ liệu chi tiết cho từng lần thực thi.

Thiết kế tốt bắt đầu từ việc xác định hành vi chung, chọn đúng phần dữ liệu biến đổi, xác định oracle cho kết quả và chọn các ví dụ có giá trị bao phủ. Khi mỗi placeholder, dòng Examples và Data Table đều có ý nghĩa rõ ràng cùng liên kết truy vết, đặc tả trở nên dễ đọc, dễ thực thi và dễ bảo trì.


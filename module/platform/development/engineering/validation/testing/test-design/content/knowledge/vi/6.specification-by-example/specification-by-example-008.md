# Giữ kịch bản dễ đọc và tránh biến thành ngôn ngữ lập trình thu nhỏ

Đặc tả bằng ví dụ (*Specification by Example*) dùng những tình huống cụ thể để làm rõ quy tắc nghiệp vụ và xác nhận hệ thống phải phản hồi ra sao. Một kịch bản tốt giúp người làm nghiệp vụ, nhà phát triển và người kiểm thử cùng hiểu một hành vi theo cùng cách. Khi kịch bản được tự động hóa, nó còn trở thành bằng chứng có thể chạy lại và tài liệu sống của sản phẩm.

Tuy nhiên, khi thêm quá nhiều biến, điều kiện, vòng lặp và bước kỹ thuật, kịch bản có thể biến thành một chương trình khó đọc. Người đọc phải giải mã cú pháp trước khi hiểu quy tắc. Mục tiêu của bài này là giữ ví dụ ngắn, rõ ý nghĩa nghiệp vụ, đủ cụ thể để kiểm tra và có cấu trúc ổn định để tự động hóa.

## 1. Bắt đầu từ ví dụ nghiệp vụ cụ thể

Đặc tả bằng ví dụ hiệu quả khi nhóm cùng khám phá một quy tắc thông qua các trường hợp thực tế. Thay vì viết “hệ thống áp dụng giảm giá đúng”, hãy mô tả một đơn hàng, điều kiện áp dụng và số tiền được mong đợi.

Ví dụ yêu cầu:

> Khách hàng có mã giảm giá hợp lệ được giảm 10% giá trị hàng hóa khi đơn đạt tối thiểu 300.000 đồng.

Một ví dụ cụ thể:

```text
Đơn hàng có giá trị hàng hóa: 400.000 đồng
Mã giảm giá: SAVE10 (đang hiệu lực)
Khách hàng: đủ điều kiện sử dụng mã

Kết quả:
Tiền giảm giá: 40.000 đồng
Giá trị hàng hóa sau giảm: 360.000 đồng
```

Ví dụ này giúp cả nhóm thảo luận các điểm chưa rõ: ngưỡng có bao gồm đúng 300.000 đồng không, giảm giá có giới hạn tối đa không, phí giao hàng có được giảm không, mã có áp dụng cho mọi sản phẩm không và tiền được làm tròn như thế nào.

Hãy tạo thêm ví dụ để làm rõ ranh giới và ngoại lệ:

| Giá trị hàng hóa | Mã giảm giá | Kết quả mong đợi |
|---:|---|---|
| 299.999 đồng | SAVE10 còn hiệu lực | Từ chối vì chưa đạt ngưỡng |
| 300.000 đồng | SAVE10 còn hiệu lực | Chấp nhận; giảm 30.000 đồng |
| 300.001 đồng | SAVE10 còn hiệu lực | Chấp nhận; giảm theo quy tắc 10% |
| 400.000 đồng | Mã đã hết hạn | Từ chối vì mã không còn hiệu lực |

Các giá trị và kết quả trong ví dụ giả định chính sách giảm 10% trên toàn bộ giá trị hàng hóa, không có mức giảm tối đa và ngưỡng tối thiểu được tính trước khi giảm. Nếu sản phẩm có quy tắc khác, phải sửa ví dụ theo quy tắc đã được xác nhận.

### Ví dụ phải làm rõ quy tắc, không chỉ minh họa giao diện

Ảnh chụp màn hình hoặc mô tả thao tác có thể hữu ích, nhưng bản thân chúng chưa đủ để đặc tả logic. Một ví dụ cần thể hiện được:

- Điều kiện ban đầu có liên quan.
- Hành động hoặc sự kiện kích hoạt.
- Kết quả quan sát được.
- Quy tắc nghiệp vụ được làm rõ.

Ví dụ “nhấn nút Áp dụng và thấy thông báo thành công” chưa cho biết đơn có đủ điều kiện hay số tiền giảm được tính đúng. Kịch bản cần nói rõ dữ liệu đơn hàng, mã giảm giá, trạng thái khách hàng và kết quả tiền tệ.

## 2. Dùng ngôn ngữ miền nghiệp vụ

Kịch bản nên sử dụng những khái niệm mà người làm nghiệp vụ và người dùng sản phẩm nhận ra. Nếu nghiệp vụ gọi là “đơn hàng”, “mã giảm giá” và “khách hàng đủ điều kiện”, hãy dùng đúng những từ đó trong tiêu đề và bước kiểm tra.

Tránh để kịch bản bị chi phối bởi chi tiết triển khai như tên bảng cơ sở dữ liệu, selector giao diện, tên hàm nội bộ hoặc endpoint cụ thể, trừ khi chi tiết đó là một phần của hợp đồng cần kiểm tra.

| Cách viết khó đọc với nghiệp vụ | Cách viết theo ngôn ngữ miền |
|---|---|
| Set `coupon_status = 1` trong bảng `discount_codes` | Mã giảm giá đang còn hiệu lực |
| POST `/v2/cart/apply` với payload X | Khách hàng áp dụng mã giảm giá cho đơn hàng |
| Assert `discount_total == 40000` | Tiền giảm giá là 40.000 đồng |
| Click `#submit-order` | Khách hàng xác nhận đặt hàng |
| Set `user_role = 3` | Nhân viên có quyền xác nhận đơn hàng |

Các chi tiết kỹ thuật vẫn cần ở lớp triển khai test, nhưng nên được ẩn sau những thao tác có ý nghĩa nghiệp vụ. Khi API hoặc giao diện thay đổi mà quy tắc nghiệp vụ không đổi, kịch bản nên tiếp tục diễn đạt đúng hành vi.

### Thống nhất từ vựng

Nhóm nên thống nhất một từ cho mỗi khái niệm. Nếu cùng một đối tượng được gọi lúc là “đơn”, lúc là “phiếu mua”, lúc là “giao dịch”, người đọc có thể tưởng đó là ba khái niệm khác nhau.

Có thể duy trì một bảng thuật ngữ nhỏ:

| Thuật ngữ | Cách hiểu thống nhất | Tránh dùng lẫn |
|---|---|---|
| Đơn hàng | Yêu cầu mua hàng của khách hàng | Giao dịch thanh toán |
| Giao dịch thanh toán | Bản ghi thanh toán tại cổng hoặc hệ thống | Đơn hàng |
| Mã giảm giá | Mã khách nhập để nhận ưu đãi | Chiến dịch khuyến mại nếu hai khái niệm khác nhau |
| Đơn đầu tiên | Đơn thỏa định nghĩa đơn đầu tiên trong chính sách | Khách hàng mới nếu không tương đương |

Khi thuật ngữ nghiệp vụ chưa rõ, cần xác nhận ý nghĩa trước khi đặt tên bước hoặc viết assertion.

## 3. Cấu trúc kịch bản với Given, When, Then

Một cấu trúc phổ biến là **Given – When – Then**:

- **Given (Cho trước):** bối cảnh và điều kiện ban đầu liên quan.
- **When (Khi):** hành động hoặc sự kiện được kiểm tra.
- **Then (Thì):** kết quả có thể quan sát và xác minh.

Ví dụ:

```gherkin
Feature: Áp dụng mã giảm giá

  Scenario: Đơn hàng đạt ngưỡng được giảm giá
    Given khách hàng đủ điều kiện sử dụng mã SAVE10
    And mã SAVE10 đang còn hiệu lực
    And đơn hàng có giá trị hàng hóa là 400000 đồng
    When khách hàng áp dụng mã SAVE10
    Then mã giảm giá được chấp nhận
    And tiền giảm giá là 40000 đồng
    And giá trị hàng hóa sau giảm là 360000 đồng
```

Kịch bản tập trung vào một hành vi: đơn hàng đủ điều kiện được áp dụng mã. Các bước đầu mô tả dữ liệu nghiệp vụ; bước cuối mô tả kết quả cần kiểm tra.

### Giữ mỗi Scenario tập trung vào một mục tiêu

Một scenario nên có một mục tiêu kiểm thử chính. Có thể kiểm tra nhiều kết quả liên quan đến mục tiêu đó, ví dụ mã được chấp nhận, tiền giảm và tổng hàng sau giảm. Nhưng không nên gom nhiều quy tắc độc lập vào một scenario dài.

Kịch bản sau quá tải:

```gherkin
Scenario: Kiểm tra tất cả hành vi của mã giảm giá
  Given khách hàng đăng nhập
  And tạo ba đơn hàng khác nhau
  When áp dụng mã, hủy đơn, đăng nhập tài khoản khác,
       đổi địa chỉ và thử lại mã
  Then mã có thể được chấp nhận hoặc từ chối
  And dữ liệu được cập nhật đúng
```

Kịch bản này không chỉ rõ mỗi kết quả tương ứng với quy tắc nào. Nếu thất bại, rất khó xác định bước nào gây lỗi. Hãy tách thành scenario cho ngưỡng giá trị, mã hết hạn, giới hạn theo khách hàng, hủy đơn hoặc các quy tắc độc lập khác.

### Given chỉ chứa điều kiện cần thiết

Không cần đưa mọi thuộc tính của một khách hàng hoặc đơn hàng vào Given. Hãy giữ những điều kiện ảnh hưởng đến hành vi đang kiểm tra.

Ví dụ nếu test chỉ kiểm tra ngưỡng giảm giá, không cần mô tả màu giao diện, địa chỉ nhận hàng hay tên nhân viên tạo đơn, trừ khi các yếu tố đó ảnh hưởng đến quy tắc. Dữ liệu không liên quan làm kịch bản dài và che mất điều kiện quan trọng.

## 4. Tiêu đề Scenario phải nêu được hành vi

Tiêu đề là phần người đọc thường nhìn đầu tiên khi duyệt bộ đặc tả. Nó nên nêu điều kiện và kết quả chính.

| Tiêu đề yếu | Tiêu đề rõ hơn |
|---|---|
| Test mã giảm giá | Đơn hàng đạt ngưỡng được áp dụng mã giảm giá |
| Test lỗi | Mã đã hết hạn bị từ chối |
| Kiểm tra thanh toán | Callback thành công chuyển đơn sang trạng thái đã thanh toán |
| Kiểm tra quyền | Nhân viên không có quyền không thể xác nhận đơn nhóm lớn |
| Test dữ liệu | Số lượng khách vượt giới hạn bị từ chối |

Tránh tiêu đề chỉ chứa mã test, tên màn hình hoặc cụm “kiểm tra chức năng”. Có thể giữ ID trong metadata hoặc tên scenario nếu quy ước dự án yêu cầu, nhưng phần mô tả vẫn phải dễ hiểu.

## 5. Dùng Scenario Outline và Examples có chọn lọc

Khi cùng một quy tắc cần kiểm tra với nhiều bộ dữ liệu, *Scenario Outline* có thể giúp tránh lặp nội dung. Mỗi hàng trong bảng `Examples` là một trường hợp cụ thể.

Ví dụ kiểm tra giá trị biên:

```gherkin
Feature: Điều kiện giá trị tối thiểu của mã giảm giá

  Scenario Outline: Xác định khả năng áp dụng mã theo giá trị đơn hàng
    Given mã SAVE10 đang còn hiệu lực
    And khách hàng đủ điều kiện sử dụng mã
    And giá trị hàng hóa là <gia_tri> đồng
    When khách hàng áp dụng mã SAVE10
    Then kết quả áp dụng mã là <ket_qua>

    Examples:
      | gia_tri | ket_qua  |
      | 299999  | từ chối  |
      | 300000  | chấp nhận|
      | 300001  | chấp nhận|
```

Outline phù hợp vì các trường hợp đều kiểm tra cùng một quy tắc và chỉ thay đổi dữ liệu đầu vào. Người đọc có thể nhìn thấy ba giá trị biên ngay trong bảng.

### Khi nào không nên dùng Outline

Không nên gom các trường hợp vào một Outline nếu mỗi hàng cần một quy trình, tiền điều kiện hoặc kết quả khác nhau đến mức tiêu đề và bước chung trở nên khó hiểu.

Ví dụ mã hết hạn, khách hàng không đủ điều kiện và đơn chưa đạt ngưỡng có thể có thông báo khác nhau, thứ tự ưu tiên khác nhau và cách chuẩn bị dữ liệu khác nhau. Nếu bảng Examples chứa nhiều cột điều khiển như `is_expired`, `customer_eligible`, `amount_valid`, `expected_message`, `expected_status`, `should_notify`, `should_reserve`, kịch bản dễ biến thành một bảng điều khiển logic khó đọc.

Hãy tách scenario khi:

- Các trường hợp thể hiện những quy tắc nghiệp vụ khác nhau.
- Given hoặc When phải thay đổi đáng kể giữa các hàng.
- Kết quả mong đợi có ý nghĩa khác nhau.
- Bảng Examples cần nhiều cột boolean để điều khiển luồng.
- Người đọc phải hiểu cấu trúc dữ liệu mới giải thích được scenario.

Một Outline tốt làm nổi bật các biến thể của cùng một quy tắc; nó không phải cách nén mọi test case vào một khối.

## 6. Dùng bảng dữ liệu để thể hiện ví dụ, không mã hóa logic

Data table hữu ích khi một hành động nghiệp vụ nhận một nhóm dữ liệu có cấu trúc, ví dụ các dòng hàng trong đơn.

```gherkin
Scenario: Tổng tiền đơn hàng bằng tổng các dòng hàng
  Given đơn hàng có các dòng hàng:
    | sản phẩm | số lượng | đơn giá |
    | Sách A   | 2        | 50000   |
    | Sách B   | 1        | 80000   |
  When hệ thống tính tổng tiền hàng
  Then tổng tiền hàng là 180000 đồng
```

Bảng trên mô tả dữ liệu nghiệp vụ mà người đọc có thể kiểm tra bằng mắt. Nó không chứa biểu thức điều khiển, tên biến nội bộ hoặc cú pháp truy vấn.

Nếu bảng quá lớn, có nhiều cột kỹ thuật hoặc chứa hàng trăm dòng, nên lưu dữ liệu kiểm thử ở fixture riêng và để scenario mô tả mục đích, quy mô cùng nguồn dữ liệu. Kịch bản cần vẫn đủ thông tin để người đọc hiểu dữ liệu đó đại diện cho trường hợp nào.

### Không đưa thuật toán vào Examples

Một bảng Examples nên liệt kê đầu vào và kết quả cụ thể. Tránh đặt công thức, biểu thức điều kiện hoặc mã thực thi vào ô dữ liệu.

Ví dụ khó đọc:

```gherkin
Examples:
  | amount | expected_discount |
  | 400000 | amount * 0.1       |
```

Ví dụ rõ hơn:

```gherkin
Examples:
  | amount | expected_discount |
  | 400000 | 40000             |
```

Nếu muốn xác minh công thức, cần có oracle độc lập hoặc test riêng cho quy tắc tính toán. Tự dùng cùng công thức của mã nguồn để tính expected có thể khiến test lặp lại cùng một lỗi triển khai.

## 7. Tránh biến kịch bản thành ngôn ngữ lập trình thu nhỏ

Một đặc tả nên mô tả hành vi sản phẩm, không nên trở thành nơi viết thuật toán kiểm thử. Các dấu hiệu kịch bản đang quá thiên về lập trình gồm:

- Có vòng lặp, điều kiện `if/else` hoặc biểu thức lồng nhau trong nội dung scenario.
- Có biến tạm, phép gán hoặc phép tính dài để tạo dữ liệu ngay trong bước.
- Một bước nhận nhiều tham số kỹ thuật khó hiểu.
- Có tên hàm, class, selector, SQL hoặc cấu trúc payload nội bộ ở mọi dòng.
- Kịch bản phụ thuộc vào thứ tự chạy của nhiều scenario khác.
- Một bước tổng quát như “thực hiện toàn bộ quy trình” che giấu nhiều hành động không thể quan sát.

### Ví dụ kịch bản bị biến thành mã giả

```gherkin
Scenario: Tính giảm giá
  Given amount = 400000
  And rate = 0.1
  And threshold = 300000
  And expired = false
  And eligible = true
  When if amount >= threshold and not expired and eligible
       then discount = amount * rate else discount = 0
  Then assert discount == 40000
```

Kịch bản này yêu cầu người đọc hiểu cú pháp điều kiện và biến trước khi hiểu chính sách. Nó còn tự viết lại thuật toán giảm giá ngay trong đặc tả.

### Viết lại theo ngôn ngữ nghiệp vụ

```gherkin
Scenario: Đơn hàng đủ điều kiện được giảm 10 phần trăm
  Given mã SAVE10 đang còn hiệu lực
  And khách hàng đủ điều kiện sử dụng mã
  And đơn hàng có giá trị hàng hóa là 400000 đồng
  When khách hàng áp dụng mã SAVE10
  Then mã được chấp nhận
  And tiền giảm giá là 40000 đồng
```

Logic tính toán thuộc phần triển khai và kiểm tra chi tiết. Đặc tả cho biết quy tắc và kết quả quan sát mà sản phẩm phải đáp ứng.

### Đưa chi tiết kỹ thuật vào lớp hỗ trợ

Không có nghĩa là automation không cần mã. Mã vẫn cần tạo dữ liệu, gọi API, điều khiển giao diện và xác minh kết quả. Hãy đặt các chi tiết đó trong step definitions, fixtures, page objects, API clients hoặc helper phù hợp.

Ví dụ ánh xạ:

| Bước nghiệp vụ | Việc lớp automation thực hiện |
|---|---|
| Khách hàng đủ điều kiện sử dụng mã SAVE10 | Tạo hoặc chọn tài khoản có quyền dùng mã |
| Mã SAVE10 đang còn hiệu lực | Chuẩn bị cấu hình mã trong môi trường test |
| Đơn hàng có giá trị hàng hóa là 400000 đồng | Tạo giỏ hàng có tổng giá trị tương ứng |
| Khách hàng áp dụng mã SAVE10 | Gọi API hoặc thao tác giao diện để áp dụng mã |
| Tiền giảm giá là 40000 đồng | Đọc trường kết quả và so sánh với giá trị mong đợi |

Lớp hỗ trợ nên có tên và trách nhiệm rõ ràng. Một helper `apply_coupon` có thể thực hiện chi tiết API, nhưng kịch bản vẫn nói “khách hàng áp dụng mã giảm giá”.

## 8. Tránh các bước quá chung chung hoặc quá nhỏ

Một bước tốt có ý nghĩa với người đọc và có thể xác minh. Có hai thái cực cần tránh.

**Quá chung chung:**

```gherkin
When hệ thống xử lý đơn hàng
Then mọi thứ hoạt động đúng
```

Người đọc không biết hành động cụ thể hoặc điều kiện đạt.

**Quá nhỏ và thiên về giao diện:**

```gherkin
When người dùng nhấn nút X
And nhấn tab thứ hai
And nhập chuỗi vào ô có id coupon-input
And nhấn nút có class btn-primary
```

Kịch bản bị gắn chặt với bố cục và selector. Chỉ một thay đổi giao diện cũng có thể buộc sửa nhiều đặc tả dù hành vi nghiệp vụ không đổi.

**Mức phù hợp:**

```gherkin
When khách hàng nhập mã SAVE10 và áp dụng cho đơn hàng
Then mã được chấp nhận
And tiền giảm giá được cập nhật thành 40000 đồng
```

Kịch bản mô tả hành động ở mức nghiệp vụ, còn cách nhập liệu cụ thể thuộc lớp automation.

Với một số test giao diện, chi tiết thao tác có thể là mục tiêu kiểm thử, ví dụ bàn phím, điều hướng bằng bàn phím hoặc khả năng truy cập. Khi đó, cần nêu rõ mục tiêu giao diện trong tiêu đề và bước, thay vì vô tình làm mọi scenario phụ thuộc vào selector.

## 9. Thiết kế Background và dữ liệu dùng chung cẩn thận

Trong Gherkin, `Background` có thể mô tả bối cảnh chung cho các scenario trong một feature. Chỉ đưa vào đó những điều kiện thực sự chung và có ý nghĩa.

Ví dụ phù hợp:

```gherkin
Feature: Áp dụng mã giảm giá

  Background:
    Given khách hàng đã đăng nhập

  Scenario: Đơn hàng đạt ngưỡng được giảm giá
    Given mã SAVE10 đang còn hiệu lực
    And đơn hàng có giá trị hàng hóa là 400000 đồng
    When khách hàng áp dụng mã SAVE10
    Then tiền giảm giá là 40000 đồng
```

Không nên đưa các điều kiện chỉ đúng với một vài scenario vào Background. Nếu scenario kiểm tra khách chưa đăng nhập, Background đăng nhập sẵn sẽ tạo mâu thuẫn hoặc buộc step phải âm thầm thay đổi trạng thái.

### Tránh phụ thuộc ngầm giữa các scenario

Mỗi scenario nên có thể chạy độc lập. Scenario không nên phụ thuộc vào dữ liệu do scenario trước tạo ra, thứ tự chạy, trạng thái giao diện còn sót hoặc biến toàn cục dùng chung.

Ví dụ không tốt:

```gherkin
Scenario: Tạo mã giảm giá
  When quản trị viên tạo mã SAVE10
  Then mã được lưu

Scenario: Khách hàng dùng mã vừa tạo
  When khách hàng áp dụng SAVE10
  Then mã được chấp nhận
```

Scenario thứ hai phụ thuộc scenario thứ nhất đã chạy và tạo dữ liệu. Nếu chạy riêng hoặc chạy song song, nó có thể thất bại.

Tốt hơn, mỗi scenario tự chuẩn bị dữ liệu cần thiết hoặc dùng fixture được tạo trước một cách xác định:

```gherkin
Scenario: Khách hàng dùng mã SAVE10 đang hiệu lực
  Given mã SAVE10 đã được chuẩn bị và đang còn hiệu lực
  And khách hàng đủ điều kiện sử dụng mã
  And đơn hàng có giá trị hàng hóa là 400000 đồng
  When khách hàng áp dụng mã SAVE10
  Then mã được chấp nhận
```

Nếu việc tạo mã là mục tiêu nghiệp vụ, giữ scenario tạo mã riêng để kiểm tra quyền, validation và kết quả lưu. Dữ liệu của scenario dùng mã có thể được tạo bởi bước chuẩn bị độc lập.

## 10. Đặt ranh giới giữa đặc tả và kiểm thử chi tiết

Không phải mọi phép kiểm tra đều cần viết thành scenario nghiệp vụ. Đặc tả bằng ví dụ phù hợp với hành vi quan trọng mà nhiều vai trò cần hiểu. Một số kiểm tra kỹ thuật có thể phù hợp hơn với unit test, contract test hoặc test tích hợp chuyên biệt.

| Loại kiểm tra | Nội dung nên thể hiện ở đâu |
|---|---|
| Quy tắc nghiệp vụ | Scenario dễ đọc bằng ngôn ngữ miền |
| Giá trị biên quan trọng với nghiệp vụ | Scenario hoặc Scenario Outline có ví dụ cụ thể |
| Schema và kiểu dữ liệu API chi tiết | Contract test hoặc kiểm tra API chuyên biệt; liên kết với quy tắc nếu cần |
| Thuật toán nội bộ và nhánh nhỏ | Unit test |
| Selector, chờ phần tử và xử lý trình duyệt | Page object và lớp automation |
| Tích hợp dịch vụ ngoài | Integration/contract test với kịch bản nghiệp vụ liên quan |
| Hiệu năng và tải | Bộ test hiệu năng với ngưỡng đo riêng |

Đặc tả bằng ví dụ không thay thế mọi loại test. Nó giúp nhóm đồng thuận về hành vi và cung cấp các ví dụ có ý nghĩa để các lớp test khác triển khai.

## 11. Giữ kịch bản ổn định khi sản phẩm thay đổi

Một đặc tả tốt nên thay đổi khi quy tắc nghiệp vụ thay đổi. Nó không nên phải thay đổi chỉ vì tên nút, selector hoặc cấu trúc nội bộ được refactor.

Để duy trì tính ổn định:

- Dùng thuật ngữ nghiệp vụ thay cho tên thành phần giao diện.
- Ghi rõ điều kiện và kết quả, tránh phụ thuộc vào trạng thái ngầm.
- Giữ dữ liệu ví dụ nhỏ và có chủ đích.
- Tách scenario theo quy tắc, không theo từng trang giao diện.
- Tạo step definitions dùng chung nhưng giữ nội dung bước cụ thể.
- Loại bỏ step trùng lặp hoặc không còn liên quan sau khi kiểm tra ảnh hưởng.
- Gắn scenario với yêu cầu hoặc quy tắc nguồn để biết khi nào cần cập nhật.

### Tránh step definitions tổng quát quá mức

Một thư viện step có thể trở nên khó hiểu nếu mọi bước đều dùng một mẫu tổng quát như:

```gherkin
When I set "field" to "value"
Then I should see "expected" at "path"
```

Mẫu này có thể dùng được cho một số kiểm tra kỹ thuật, nhưng khi lạm dụng, người đọc phải hiểu `field`, `path` và quy ước chuỗi để biết kịch bản đang làm gì. Nhiều tham số còn khiến step có thể thực hiện những hành động không liên quan.

Các bước theo ngôn ngữ miền rõ hơn:

```gherkin
When khách hàng áp dụng mã SAVE10
Then đơn hàng được giảm 40000 đồng
```

Step definitions có thể dùng chung helper bên dưới. Tính tái sử dụng của mã không nên làm mất ý nghĩa của đặc tả.

## 12. Rà soát chất lượng kịch bản

Trước khi tự động hóa hoặc đưa một scenario vào bộ đặc tả chính thức, hãy rà soát:

| Tiêu chí | Câu hỏi |
|---|---|
| Ý nghĩa nghiệp vụ | Người làm nghiệp vụ có hiểu scenario mà không cần đọc mã không? |
| Mục tiêu | Scenario có một hành vi hoặc quy tắc chính không? |
| Given | Điều kiện ban đầu có đủ và không chứa dữ liệu thừa không? |
| When | Hành động hoặc sự kiện có cụ thể và có ý nghĩa không? |
| Then | Kết quả có quan sát được và đo được không? |
| Dữ liệu | Giá trị ví dụ có đại diện cho quy tắc, biên hoặc ngoại lệ cần kiểm tra không? |
| Ngôn ngữ | Thuật ngữ có nhất quán và gần với miền nghiệp vụ không? |
| Độc lập | Scenario có thể chạy riêng và theo thứ tự bất kỳ không? |
| Khả năng bảo trì | Thay đổi giao diện hoặc triển khai có buộc sửa scenario không cần thiết không? |
| Truy vết | Scenario có liên kết với yêu cầu hoặc quy tắc nguồn không? |

Một cách rà soát hữu ích là đọc scenario thành tiếng trong buổi trao đổi giữa nghiệp vụ, phát triển và kiểm thử. Nếu người đọc phải giải thích nhiều cú pháp, tên biến hoặc chi tiết kỹ thuật mới hiểu được hành vi, hãy viết lại ở mức nghiệp vụ.

## 13. Ví dụ xuyên suốt: đặc tả quy tắc mã giảm giá

Giả sử chính sách được xác nhận như sau:

- Mã `SAVE10` giảm 10% giá trị hàng hóa.
- Đơn phải có giá trị hàng hóa tối thiểu 300.000 đồng.
- Khách hàng phải thuộc nhóm được phép sử dụng mã.
- Mã phải đang trong thời hạn hiệu lực.
- Phí giao hàng không được giảm.

### Kịch bản thành công

```gherkin
Feature: Áp dụng mã giảm giá cho đơn hàng

  Scenario: Khách hàng đủ điều kiện được giảm 10 phần trăm tiền hàng
    Given khách hàng thuộc nhóm được phép sử dụng SAVE10
    And mã SAVE10 đang trong thời hạn hiệu lực
    And đơn hàng có giá trị hàng hóa là 400000 đồng
    And phí giao hàng là 20000 đồng
    When khách hàng áp dụng mã SAVE10
    Then mã SAVE10 được chấp nhận
    And tiền giảm giá là 40000 đồng
    And phí giao hàng vẫn là 20000 đồng
    And tổng tiền phải trả là 380000 đồng
```

### Kịch bản dưới ngưỡng

```gherkin
Scenario: Đơn hàng dưới ngưỡng không được áp dụng mã
  Given khách hàng thuộc nhóm được phép sử dụng SAVE10
  And mã SAVE10 đang trong thời hạn hiệu lực
  And đơn hàng có giá trị hàng hóa là 299999 đồng
  When khách hàng áp dụng mã SAVE10
  Then mã SAVE10 bị từ chối vì đơn hàng chưa đạt giá trị tối thiểu
  And tiền giảm giá là 0 đồng
```

### Kịch bản mã hết hạn

```gherkin
Scenario: Mã đã hết hạn bị từ chối
  Given khách hàng thuộc nhóm được phép sử dụng SAVE10
  And mã SAVE10 đã hết hạn
  And đơn hàng có giá trị hàng hóa là 400000 đồng
  When khách hàng áp dụng mã SAVE10
  Then mã SAVE10 bị từ chối vì đã hết hạn
  And tiền giảm giá là 0 đồng
```

Ba scenario trên diễn đạt ba hành vi rõ ràng. Mỗi scenario có dữ liệu, điều kiện và kết quả riêng. Người đọc không cần giải mã một chuỗi boolean để biết vì sao mã được chấp nhận hoặc từ chối.

### Bảng truy vết ví dụ

| Quy tắc | Scenario | Mục tiêu bao phủ |
|---|---|---|
| BR-CPN-01: Giảm 10% tiền hàng | Khách hàng đủ điều kiện được giảm 10 phần trăm tiền hàng | Giá trị giảm và phí giao hàng |
| BR-CPN-02: Đơn tối thiểu 300.000 đồng | Đơn hàng dưới ngưỡng không được áp dụng mã | Lớp dưới ngưỡng và thông báo từ chối |
| BR-CPN-03: Mã còn hiệu lực | Mã đã hết hạn bị từ chối | Điều kiện thời hạn mã |

Nếu cần kiểm tra đúng tại ngưỡng và ngay trên ngưỡng, có thể bổ sung một Scenario Outline riêng chỉ cho quy tắc ngưỡng. Không cần đưa trạng thái hết hạn, nhóm khách hàng và mọi điều kiện khác vào cùng một bảng nếu chúng không phải biến thể của một quy tắc duy nhất.

## 14. Quy trình thực hành

Khi chuyển một yêu cầu thành đặc tả bằng ví dụ, hãy làm theo trình tự:

1. Xác định quy tắc nghiệp vụ và người có thẩm quyền xác nhận.
2. Thảo luận các ví dụ thành công, thất bại, giá trị biên và ngoại lệ.
3. Ghi lại điểm chưa rõ và thống nhất thuật ngữ miền nghiệp vụ.
4. Chọn các ví dụ đại diện cho từng quy tắc hoặc lớp hành vi.
5. Viết tiêu đề scenario mô tả điều kiện và kết quả chính.
6. Dùng Given – When – Then để tách bối cảnh, hành động và kết quả quan sát.
7. Dùng Scenario Outline khi nhiều trường hợp chỉ khác dữ liệu của cùng một quy tắc.
8. Tách scenario khi điều kiện, hành động hoặc kết quả thuộc những quy tắc khác nhau.
9. Đưa chi tiết kỹ thuật vào step definitions, fixtures và helper; giữ kịch bản ở ngôn ngữ miền.
10. Rà soát tính độc lập, khả năng đọc, kết quả đo được và liên kết truy vết trước khi tự động hóa.

Đặc tả bằng ví dụ có giá trị khi người đọc có thể hiểu quy tắc qua tình huống cụ thể và nhóm có thể chạy lại tình huống đó để xác minh hành vi. Giữ scenario ngắn, dùng từ vựng thống nhất và đặt logic triển khai ở lớp hỗ trợ sẽ giúp tài liệu dễ trao đổi, dễ bảo trì và tiếp tục phản ánh đúng yêu cầu khi sản phẩm phát triển.

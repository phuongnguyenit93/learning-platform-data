# Chọn ví dụ thể hiện quy tắc thay vì mô tả thao tác giao diện quá chi tiết

## Mục tiêu

Một đặc tả tốt giúp người đọc hiểu hệ thống phải làm gì trong những tình huống cụ thể. Ví dụ thực tế thường diễn đạt quy tắc rõ hơn một đoạn mô tả chung như “áp dụng chính sách ưu đãi phù hợp”. Tuy nhiên, nếu ví dụ chỉ liệt kê từng lần nhấp, vị trí nút hoặc chi tiết bố cục giao diện, nhóm có thể tạo ra tài liệu dài nhưng không làm rõ logic nghiệp vụ.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, đặc tả bằng ví dụ (Specification by Example) sử dụng các ví dụ cụ thể, được thống nhất giữa nghiệp vụ, phát triển và kiểm thử, để làm rõ quy tắc và chuyển chúng thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết. Một ví dụ có giá trị cần thể hiện điều kiện quyết định, dữ liệu liên quan và kết quả quan sát được. Nó phải đủ cụ thể để kiểm chứng, nhưng không ràng buộc vào cách người dùng thao tác trên một giao diện cụ thể nếu giao diện không phải mục tiêu kiểm thử.

Bài học này hướng dẫn cách chọn ví dụ có ý nghĩa, phân biệt quy tắc nghiệp vụ với kịch bản thao tác giao diện, tổ chức ví dụ theo nhóm quy tắc, dùng bảng và Gherkin, xử lý ví dụ biên và ngoại lệ, đồng thời duy trì liên kết từ ví dụ đến test case.

## 1. Specification by Example là gì?

Specification by Example là cách làm rõ yêu cầu thông qua các ví dụ cụ thể về dữ liệu đầu vào, điều kiện và kết quả mong đợi. Các ví dụ được thảo luận và thống nhất trước khi trở thành cơ sở cho thiết kế, phát triển và kiểm thử.

Thay vì chỉ viết:

> Đơn hàng đủ điều kiện sẽ được miễn phí giao hàng.

Nhóm đưa ra một ví dụ có dữ liệu cụ thể:

> Đơn hàng giao trong nước có giá trị hàng đủ điều kiện là 350.000 đồng, mã miễn phí giao hàng còn hiệu lực và khách hàng thuộc nhóm được phép sử dụng. Khi áp dụng mã, phí giao hàng của đơn bằng 0.

Ví dụ cụ thể buộc nhóm làm rõ “đủ điều kiện” nghĩa là gì, giá trị nào được đem so sánh, mã có điều kiện thời gian hay không và kết quả nào cần quan sát. Nếu nhóm không thể thống nhất kết quả, đó là dấu hiệu yêu cầu còn thiếu hoặc mơ hồ.

### 1.1. Ví dụ không chỉ là dữ liệu mẫu

Một tập dữ liệu mẫu chỉ cho biết hệ thống được chạy với dữ liệu nào. Một ví dụ đặc tả còn nêu lý do dữ liệu đó quan trọng và kết quả nào phải xảy ra theo quy tắc.

| Thành phần | Dữ liệu mẫu thông thường | Ví dụ đặc tả |
|---|---|---|
| Đầu vào | Giá trị đơn hàng là 350.000 đồng | Giá trị hàng đủ điều kiện sau giảm giá là 350.000 đồng; địa chỉ trong phạm vi; khách hàng đủ điều kiện |
| Quy tắc | Không nêu | Mã miễn phí giao hàng áp dụng khi mọi điều kiện đều đạt |
| Hành động | Chạy chức năng | Áp dụng mã cho đơn hàng |
| Kết quả | Lưu ảnh hoặc ghi nhận màn hình | Mã được chấp nhận, phí giao hàng bằng 0 và tổng tiền được tính lại theo quy tắc |
| Ý nghĩa | Cho biết một lần chạy đã dùng dữ liệu gì | Minh họa và kiểm tra một quy tắc có thể truy vết |

### 1.2. Ví dụ là cách diễn đạt quy tắc có thể kiểm chứng

Một ví dụ tốt thường thể hiện một hoặc nhiều yếu tố sau:

- Điều kiện làm quy tắc được kích hoạt.
- Giá trị hoặc trạng thái quyết định nhánh xử lý.
- Kết quả nghiệp vụ được chấp nhận hoặc từ chối.
- Dữ liệu hoặc trạng thái phải thay đổi.
- Dữ liệu hoặc tác động phải được giữ nguyên.
- Ngoại lệ, giới hạn hoặc tương tác với quy tắc khác.

Ví dụ không cần kể toàn bộ hành trình của người dùng. Nếu quy tắc chỉ phụ thuộc vào giá trị đơn, phạm vi giao hàng và trạng thái mã, ba yếu tố đó nên nổi bật trong ví dụ.

## 2. Chọn ví dụ thể hiện quy tắc, không khóa vào giao diện

### 2.1. Mô tả hành vi nghiệp vụ trước

Một mô tả tập trung vào quy tắc nêu điều kiện, quyết định và kết quả:

> Khi giá trị hàng đủ điều kiện đạt ngưỡng tối thiểu và địa chỉ giao hàng nằm trong phạm vi áp dụng, hệ thống chấp nhận mã miễn phí giao hàng nếu mã còn hiệu lực và khách hàng đủ điều kiện. Phí giao hàng của đơn được đặt về 0.

Mô tả này có thể được kiểm tra qua giao diện web, ứng dụng di động, API hoặc kiểm thử dịch vụ. Nó giữ nguyên ý nghĩa khi cách trình bày giao diện thay đổi.

### 2.2. Tránh mô tả từng thao tác không liên quan đến quy tắc

Một kịch bản quá thiên về giao diện có thể viết:

> Mở trang chủ, nhấn biểu tượng giỏ hàng ở góc phải, cuộn xuống dưới, nhấn ô mã giảm giá, nhập `SHIPFREE`, nhấn nút màu xanh, chờ thông báo xuất hiện ở phía trên bên phải và kiểm tra dòng phí giao hàng.

Đoạn này có thể hữu ích cho kiểm thử giao diện hoặc hướng dẫn thao tác, nhưng nó chưa giải thích vì sao mã được chấp nhận, điều kiện nào làm mã bị từ chối hoặc cách tính giá trị đơn. Một thay đổi vị trí nút cũng khiến kịch bản phải sửa dù quy tắc nghiệp vụ không đổi.

Có thể viết gọn hơn theo hành vi:

> Given đơn hàng giao trong nước có giá trị hàng đủ điều kiện 350.000 đồng, mã `SHIPFREE` còn hiệu lực và khách hàng đủ điều kiện. When khách hàng áp dụng mã. Then mã được chấp nhận, phí giao hàng bằng 0 và tổng tiền được tính lại theo quy tắc thanh toán.

Nếu cần xác minh vị trí, màu sắc, khả năng truy cập hoặc trạng thái hiển thị của nút, hãy tạo test case giao diện riêng và liên kết với yêu cầu giao diện tương ứng.

### 2.3. Khi nào chi tiết giao diện là cần thiết?

Chi tiết giao diện vẫn quan trọng khi chính giao diện là hành vi cần xác minh, chẳng hạn:

- Một thông báo phải xuất hiện tại vùng cụ thể hoặc có nội dung đã được phê duyệt.
- Trường dữ liệu phải được đánh dấu bắt buộc và hỗ trợ bàn phím hoặc trình đọc màn hình.
- Nút phải bị vô hiệu hóa khi điều kiện không đạt.
- Người dùng phải nhận biết được trạng thái đang xử lý, thành công hoặc lỗi.
- Một luồng thao tác có yêu cầu sử dụng cụ thể, chẳng hạn xác nhận trước khi xóa dữ liệu.

Trong các trường hợp này, giao diện là một phần của yêu cầu. Hãy giữ chi tiết cần kiểm tra trong ví dụ giao diện, nhưng không để chúng che khuất quy tắc nghiệp vụ phía sau.

## 3. Bắt đầu từ quy tắc và câu hỏi quyết định

Trước khi viết ví dụ, xác định quy tắc nào cần làm rõ. Một cách hữu ích là hỏi: “Điều gì làm kết quả thay đổi?”

Với mã miễn phí giao hàng, kết quả có thể phụ thuộc vào:

- Giá trị hàng đủ điều kiện.
- Địa chỉ giao hàng.
- Thời hạn hiệu lực của mã.
- Nhóm khách hàng được phép sử dụng.
- Số lần mã đã được sử dụng, nếu có giới hạn.

Các yếu tố này là biến quyết định. Vị trí ô nhập mã hoặc màu nút áp dụng không làm thay đổi quy tắc chấp nhận, vì vậy không cần đưa vào ví dụ nghiệp vụ trừ khi yêu cầu giao diện quy định riêng.

### 3.1. Tách quy tắc ghép thành quy tắc có thể thảo luận

Một câu có nhiều điều kiện nối bằng “và”, “hoặc”, “nếu” có thể che giấu các nhánh chưa được xác định. Tách câu thành các mệnh đề:

1. Giá trị hàng đủ điều kiện phải đạt ngưỡng.
2. Địa chỉ giao hàng phải nằm trong phạm vi áp dụng.
3. Mã phải còn hiệu lực tại thời điểm áp dụng.
4. Khách hàng phải thuộc nhóm được phép.
5. Chỉ khi tất cả điều kiện bắt buộc đều đạt thì mã được chấp nhận.
6. Nếu có điều kiện không đạt, mã bị từ chối theo quy tắc thông báo đã xác nhận.

Sau khi tách, kiểm tra xem có điều kiện nào phụ thuộc vào điều kiện khác hoặc có ngoại lệ hay không. Ví dụ, một số mã chỉ áp dụng cho một số nhóm khách hàng và có ngưỡng đơn khác nhau. Khi đó, cần ví dụ riêng cho từng nhánh.

### 3.2. Xác định từ ngữ miền nghiệp vụ

Thống nhất thuật ngữ trước khi viết nhiều ví dụ. “Giá trị đơn hàng”, “giá trị hàng”, “tổng thanh toán” và “giá trị đủ điều kiện” có thể là các đại lượng khác nhau.

| Thuật ngữ | Ý nghĩa cần thống nhất |
|---|---|
| Giá trị hàng đủ điều kiện | Phần giá trị được dùng để xét ngưỡng theo quy tắc |
| Tổng giảm giá | Tổng các khoản giảm theo thứ tự áp dụng đã xác nhận |
| Phí giao hàng | Chi phí giao hàng trước hoặc sau ưu đãi, cần nêu rõ |
| Tổng thanh toán | Số tiền cuối cùng khách hàng phải trả theo quy tắc tính tiền |
| Mã còn hiệu lực | Mã được dùng trong khoảng thời gian và điều kiện đã quy định |

Không dùng một thuật ngữ cho nhiều khái niệm. Nếu nhóm chưa xác định được cách tính một đại lượng, hãy ghi câu hỏi cần xác nhận thay vì tự chọn một cách hiểu.

## 4. Xây dựng bộ ví dụ có độ bao phủ ý nghĩa

Một ví dụ thành công không đủ để đặc tả quy tắc có nhiều điều kiện. Bộ ví dụ cần bao phủ các nhánh quyết định quan trọng, các điểm biên và các trường hợp ngoại lệ có căn cứ.

Giả sử quy tắc minh họa đã được xác nhận như sau:

- Mã `SHIPFREE` áp dụng cho địa chỉ giao hàng trong nước.
- Giá trị hàng đủ điều kiện sau giảm giá theo từng mặt hàng phải từ 300.000 đồng trở lên.
- Mã phải còn hiệu lực và khách hàng phải thuộc nhóm được phép.
- Khi mọi điều kiện đạt, phí giao hàng bằng 0.
- Nếu có điều kiện không đạt, mã bị từ chối và phí giao hàng hiện tại được giữ nguyên.

Các ví dụ dưới đây sử dụng giả định này để minh họa kỹ thuật. Dự án thực tế phải thay bằng quy tắc đã được phê duyệt.

### 4.1. Ví dụ đại diện cho luồng thành công

| Địa chỉ | Giá trị đủ điều kiện | Mã còn hạn | Khách hàng đủ điều kiện | Kết quả |
|---|---:|---|---|---|
| Trong nước | 350.000 đồng | Có | Có | Chấp nhận mã; phí giao hàng bằng 0 |

Ví dụ này chứng minh một tổ hợp thỏa mãn mọi điều kiện. Nó là điểm bắt đầu, không phải toàn bộ bộ ví dụ.

### 4.2. Ví dụ cho từng nguyên nhân từ chối

| Ví dụ | Địa chỉ | Giá trị đủ điều kiện | Mã còn hạn | Khách hàng đủ điều kiện | Kết quả |
|---|---|---:|---|---|---|
| E-01 | Trong nước | 250.000 đồng | Có | Có | Từ chối vì chưa đạt ngưỡng |
| E-02 | Ngoài phạm vi | 350.000 đồng | Có | Có | Từ chối vì địa chỉ không thuộc phạm vi |
| E-03 | Trong nước | 350.000 đồng | Không | Có | Từ chối vì mã hết hạn |
| E-04 | Trong nước | 350.000 đồng | Có | Không | Từ chối vì khách hàng không thuộc nhóm được phép |

Những ví dụ này cô lập từng nguyên nhân từ chối. Khi thông báo hoặc xử lý khác nhau theo nguyên nhân, việc tách ví dụ giúp xác minh rõ nhánh nào đã được thực thi.

### 4.3. Ví dụ tại giá trị biên

Nếu ngưỡng là 300.000 đồng và phép so sánh là lớn hơn hoặc bằng, các ví dụ quan trọng là:

| Giá trị hàng đủ điều kiện | Kết quả |
|---:|---|
| 299.999 đồng | Từ chối do thấp hơn ngưỡng |
| 300.000 đồng | Chấp nhận nếu các điều kiện khác đạt |
| 300.001 đồng | Chấp nhận nếu các điều kiện khác đạt |

Ba ví dụ làm rõ điểm chuyển giữa hai lớp giá trị. Nếu hệ thống hỗ trợ phần lẻ hoặc nhiều loại tiền, cần xác nhận đơn vị nhỏ nhất, độ chính xác và quy tắc làm tròn trước khi xác định dữ liệu biên.

### 4.4. Ví dụ cho tương tác giữa nhiều điều kiện

Khi chỉ kiểm tra từng nguyên nhân riêng lẻ, nhóm có thể bỏ sót tương tác giữa điều kiện. Bảng quyết định giúp nhận diện những tổ hợp cần có ví dụ:

| Điều kiện | E-05 | E-06 | E-07 | E-08 |
|---|---|---|---|---|
| Địa chỉ trong nước | Có | Không | Có | Có |
| Giá trị đạt ngưỡng | Có | Có | Không | Có |
| Mã còn hạn | Có | Có | Có | Không |
| Khách hàng đủ điều kiện | Có | Có | Có | Có |
| Kết quả | Chấp nhận | Từ chối phạm vi | Từ chối ngưỡng | Từ chối hết hạn |

Ví dụ E-05 đến E-08 cho thấy mỗi điều kiện có thể quyết định kết quả. Nếu quy tắc có thứ tự ưu tiên thông báo, ví dụ E-09 có thể cố ý làm nhiều điều kiện cùng sai để xác định lý do nào được hiển thị. Chỉ thêm ví dụ đó khi thứ tự thông báo là một phần của yêu cầu.

### 4.5. Ví dụ cho trạng thái và thời điểm

Với mã ưu đãi, trạng thái có thể thay đổi theo thời gian hoặc số lần sử dụng. Các ví dụ nên xác định thời điểm áp dụng cụ thể:

- Mã còn hiệu lực ngay trước thời điểm hết hạn.
- Mã tại đúng thời điểm hết hạn.
- Mã ngay sau thời điểm hết hạn.
- Mã đã đạt giới hạn số lần sử dụng.
- Mã được áp dụng trước khi hết hạn nhưng đơn hàng được xác nhận sau đó, nếu quy tắc có phân biệt hai thời điểm.

Không suy đoán cách xử lý tại đúng thời điểm hết hạn. Đặc tả cần nói rõ khoảng thời gian có bao gồm điểm đầu hoặc điểm cuối hay không, múi giờ nào được dùng và thời điểm nào là thời điểm quyết định.

## 5. Viết ví dụ bằng Given–When–Then

Given–When–Then giúp trình bày bối cảnh, hành động và kết quả theo một cấu trúc nhất quán.

- **Given:** điều kiện trước, dữ liệu và trạng thái cần thiết.
- **When:** sự kiện hoặc hành động có ý nghĩa nghiệp vụ.
- **Then:** kết quả quan sát được và những điều phải giữ nguyên.

Ví dụ:

```gherkin
Feature: Áp dụng mã miễn phí giao hàng

  Scenario: Chấp nhận mã khi mọi điều kiện đều đạt
    Given đơn hàng giao trong nước
    And giá trị hàng đủ điều kiện là 350000 VND
    And mã SHIPFREE còn hiệu lực
    And khách hàng thuộc nhóm được phép sử dụng
    When khách hàng áp dụng mã SHIPFREE cho đơn hàng
    Then mã được chấp nhận
    And phí giao hàng của đơn bằng 0 VND
    And tổng thanh toán được tính lại theo quy tắc
```

Ví dụ từ chối:

```gherkin
  Scenario: Từ chối mã khi giá trị hàng thấp hơn ngưỡng
    Given đơn hàng giao trong nước
    And giá trị hàng đủ điều kiện là 299999 VND
    And mã SHIPFREE còn hiệu lực
    And khách hàng thuộc nhóm được phép sử dụng
    When khách hàng áp dụng mã SHIPFREE cho đơn hàng
    Then mã bị từ chối vì chưa đạt ngưỡng giá trị hàng
    And phí giao hàng được giữ nguyên
```

Các bước trên mô tả hành động nghiệp vụ “áp dụng mã”. Cách nhập mã trên trang web hoặc cách gửi request API được triển khai trong lớp tự động hóa tương ứng. Nhờ vậy, cùng một ví dụ có thể được thực thi qua nhiều giao diện hoặc tầng kiểm thử mà vẫn giữ nguyên ý nghĩa.

### 5.1. Tránh biến Given–When–Then thành kịch bản nhấp chuột

Given–When–Then không tự động làm một kịch bản trở thành đặc tả tốt. Nếu nội dung viết “Given đang ở trang chủ, When nhấn nút X, Then nhấn nút Y”, nó vẫn chỉ mô tả thao tác giao diện.

Hãy dùng tên hành động theo ngôn ngữ nghiệp vụ như “xác nhận đơn”, “giữ chỗ”, “áp dụng ưu đãi”, “phê duyệt yêu cầu” hoặc “hoàn tiền”. Chỉ dùng thao tác giao diện trong ví dụ khi giao diện đó là đối tượng được yêu cầu kiểm thử.

### 5.2. Mỗi scenario nên có một mục đích rõ

Một scenario nên minh họa một quy tắc hoặc một nhánh quyết định có kết quả nhất quán. Tránh gộp nhiều hành động không liên quan vào một scenario dài. Nếu một scenario có nhiều kết quả độc lập, việc xác định nguyên nhân thất bại và liên kết yêu cầu sẽ khó hơn.

Có thể dùng `Scenario Outline` khi nhiều bộ dữ liệu cùng xác minh một quy tắc và chỉ khác các giá trị đầu vào:

```gherkin
  Scenario Outline: Quyết định mã theo giá trị hàng
    Given đơn hàng có giá trị hàng đủ điều kiện là <gia_tri> VND
    And các điều kiện khác của mã đều đạt
    When khách hàng áp dụng mã SHIPFREE
    Then kết quả áp dụng mã là <ket_qua>

    Examples:
      | gia_tri | ket_qua  |
      | 299999  | Tu choi  |
      | 300000  | Chap nhan |
      | 300001  | Chap nhan |
```

Outline phù hợp khi cùng một cấu trúc hành vi được kiểm tra với dữ liệu khác nhau. Nếu mỗi hàng đại diện cho một nhánh có tiền điều kiện hoặc tác động khác nhau, hãy dùng scenario riêng để dễ hiểu và truy vết.

## 6. Dùng bảng ví dụ khi có nhiều biến đầu vào

Khi một quy tắc phụ thuộc nhiều biến, bảng ví dụ thường dễ đọc hơn nhiều scenario lặp lại. Một bảng tốt phải có tên cột rõ, giá trị cụ thể và kết quả có thể xác minh.

### 6.1. Bảng quyết định

Bảng quyết định biểu diễn các tổ hợp điều kiện và kết quả. Nó đặc biệt hữu ích khi điều kiện kết hợp bằng “và”, “hoặc”, hoặc có quy tắc ưu tiên.

Ví dụ, giả sử một yêu cầu được phê duyệt khi người gửi có quyền, hồ sơ đầy đủ và giá trị không vượt hạn mức:

| Quy tắc | Có quyền? | Hồ sơ đầy đủ? | Trong hạn mức? | Kết quả |
|---|---|---|---|---|
| D-01 | Có | Có | Có | Phê duyệt |
| D-02 | Không | Có | Có | Từ chối do thiếu quyền |
| D-03 | Có | Không | Có | Yêu cầu bổ sung hồ sơ |
| D-04 | Có | Có | Không | Chuyển cấp phê duyệt |
| D-05 | Không | Không | Không | Từ chối theo quy tắc ưu tiên đã xác nhận |

Quy tắc D-05 chỉ có expected result cụ thể khi sản phẩm đã xác định thứ tự ưu tiên xử lý nhiều điều kiện không đạt. Nếu chưa có, đó là câu hỏi nghiệp vụ cần giải quyết.

### 6.2. Bảng đầu vào và đầu ra

Với quy tắc tính toán, bảng có thể trình bày dữ liệu và kết quả trực tiếp:

| Số lượng | Đơn giá | Mức giảm được xác nhận | Tổng trước thuế kỳ vọng |
|---:|---:|---:|---:|
| 1 | 100.000 | 0% | 100.000 |
| 2 | 100.000 | 0% | 200.000 |
| 5 | 100.000 | 10% | 450.000 |

Đây là ví dụ minh họa cho cách trình bày. Khi dùng trong dự án, phải xác định thứ tự giảm giá, thuế, phí, đơn vị tiền và quy tắc làm tròn. Không đưa kết quả tính ra bảng nếu chưa có công thức nguồn.

### 6.3. Giữ bảng ngắn và có ý nghĩa

Không đưa mọi tổ hợp dữ liệu vào một bảng lớn. Hãy chọn các hàng làm rõ:

- Mỗi lớp đầu vào quan trọng.
- Điểm biên của ngưỡng.
- Mỗi nhánh quyết định.
- Các tương tác có nguy cơ cao.
- Ngoại lệ đã được xác nhận.

Nếu bảng có quá nhiều biến, tách thành các bảng theo quy tắc hoặc nhóm điều kiện. Dùng tên cột theo thuật ngữ miền nghiệp vụ, không đặt tên chung như `input1`, `flag2` hoặc `resultX`.

## 7. Chọn ví dụ tốt: tiêu chí đánh giá

Một ví dụ hữu ích có các đặc điểm sau:

1. **Cụ thể:** sử dụng dữ liệu, trạng thái và điều kiện xác định.
2. **Đại diện:** làm rõ một quy tắc hoặc nhánh có ý nghĩa.
3. **Có tính phân biệt:** thay đổi một điều kiện quan trọng có thể làm kết quả đổi theo quy tắc.
4. **Có thể quan sát:** kết quả có thể được xác minh qua giao diện, API, dữ liệu hoặc sự kiện phù hợp.
5. **Có nguồn:** liên kết đến yêu cầu hoặc quy tắc đã xác nhận.
6. **Ngắn gọn:** chỉ giữ chi tiết cần thiết để hiểu và kiểm chứng quy tắc.
7. **Không mâu thuẫn:** thống nhất với các ví dụ và quy tắc khác.
8. **Có thể duy trì:** không phụ thuộc vào chi tiết triển khai dễ thay đổi nếu chúng không thuộc yêu cầu.

### 7.1. Ví dụ quá chung

> Khi đơn hàng hợp lệ, hệ thống xử lý thành công.

Vấn đề: “hợp lệ” và “thành công” đều không có định nghĩa kiểm chứng.

### 7.2. Ví dụ quá chi tiết giao diện

> Người dùng nhấn nút màu xanh ở góc dưới, chờ ba giây rồi nhấn biểu tượng xác nhận.

Vấn đề: mô tả vị trí và thời gian thao tác nhưng không nêu điều kiện nghiệp vụ, dữ liệu hoặc kết quả cần bảo đảm.

### 7.3. Ví dụ thể hiện quy tắc

> Khi tồn kho khả dụng của SKU là 5 và yêu cầu giữ 6 đơn vị, hệ thống từ chối yêu cầu và số lượng đang giữ không thay đổi.

Điểm mạnh: có trạng thái ban đầu, đầu vào quyết định, nhánh xử lý và kết quả quan sát được.

### 7.4. Ví dụ kiểm tra bất biến

> Khi hai yêu cầu đồng thời cùng giữ một chỗ cuối cùng, tối đa một yêu cầu được chấp nhận và chỗ đó không được gắn với hai lượt giữ đang hoạt động.

Điểm mạnh: kiểm tra một quy tắc xuyên suốt tương tác đồng thời, không phụ thuộc yêu cầu nào nhận phản hồi trước nếu đặc tả không quy định thứ tự.

## 8. Quy trình cộng tác để thống nhất ví dụ

Specification by Example có hiệu quả khi người hiểu nghiệp vụ, người xây dựng và người kiểm thử cùng xem xét ví dụ. Mục tiêu là phát hiện cách hiểu khác nhau trước khi chúng trở thành lỗi trong triển khai hoặc test case.

### Bước 1: Chọn một quy tắc cần làm rõ

Chọn quy tắc có nhiều cách hiểu, có tác động nghiệp vụ đáng kể hoặc thường gây lỗi. Không bắt đầu bằng việc viết hàng chục ví dụ cho toàn bộ chức năng.

### Bước 2: Đưa ra ví dụ thành công và thất bại

Người hiểu nghiệp vụ nêu trường hợp thông thường và các ngoại lệ. Người phát triển chỉ ra điều kiện kỹ thuật hoặc trạng thái liên quan. Người kiểm thử hỏi về giá trị biên, dữ liệu không hợp lệ và tác động phụ.

### Bước 3: Thảo luận điểm khác biệt

Tập trung vào những ví dụ mà người tham gia dự đoán kết quả khác nhau. Đây thường là dấu hiệu của quy tắc chưa rõ. Ghi câu hỏi và người có thẩm quyền quyết định.

### Bước 4: Chốt thuật ngữ và kết quả

Thống nhất dữ liệu, điều kiện, hành động, expected result và nguồn quy tắc. Không chốt một ví dụ nếu các bên vẫn hiểu khác nhau về thuật ngữ hoặc điều kiện quyết định.

### Bước 5: Chuyển ví dụ thành test case

Gắn mã ví dụ, mã yêu cầu, dữ liệu, điều kiện trước, hành động và kết quả kỳ vọng. Xác định tầng thực thi phù hợp: kiểm thử đơn vị, thành phần, API, tích hợp hoặc giao diện.

### Bước 6: Duy trì ví dụ khi quy tắc thay đổi

Khi yêu cầu thay đổi, xác định ví dụ bị ảnh hưởng và cập nhật expected result. Nếu một ví dụ không còn phù hợp, đánh dấu đã thay thế hoặc ngừng sử dụng theo quy trình quản lý tài liệu; không để hai ví dụ mâu thuẫn cùng được xem là đặc tả hiện hành.

## 9. Từ ví dụ đến test case và tự động hóa

Một ví dụ có thể trở thành test case thủ công, test tự động hoặc cả hai. Tuy nhiên, ví dụ và cách thực thi nên được phân biệt để tránh khóa đặc tả vào công cụ.

### 9.1. Cấu trúc test case từ một ví dụ

| Trường | Nội dung |
|---|---|
| Example ID | Mã ví dụ ổn định |
| Requirement ID | Mã acceptance criteria hoặc quy tắc nguồn |
| Mục tiêu | Quy tắc hoặc nhánh cần xác minh |
| Given | Dữ liệu và trạng thái ban đầu |
| When | Hành động nghiệp vụ |
| Then | Kết quả và bất biến cần kiểm tra |
| Tầng kiểm thử | Unit, component, API, integration hoặc UI |
| Bằng chứng | Phản hồi, dữ liệu, sự kiện hoặc ảnh chụp phù hợp |

### 9.2. Giữ lớp tự động hóa tách khỏi ví dụ

Ví dụ nghiệp vụ có thể nói “khách hàng áp dụng mã”. Bộ tự động hóa web có thể thực hiện bằng cách nhập mã vào ô, nhấn nút và đọc kết quả. Bộ kiểm thử API có thể gửi request. Hai cách thực thi cùng xác minh một ví dụ nghiệp vụ.

Nếu vị trí nút thay đổi, chỉ lớp tự động hóa giao diện cần được cập nhật. Nếu ngưỡng giá trị đơn thay đổi, ví dụ và các test case dựa trên quy tắc đó phải được rà soát.

### 9.3. Chọn tầng kiểm thử theo câu hỏi

| Câu hỏi cần xác minh | Tầng phù hợp thường gặp |
|---|---|
| Công thức tính giá có đúng với các giá trị biên? | Unit hoặc component |
| API áp dụng mã có tuân thủ hợp đồng? | API hoặc contract test |
| Dữ liệu và trạng thái cập nhật nhất quán qua dịch vụ? | Integration |
| Người dùng nhận được thông báo và trạng thái đúng trên giao diện? | UI hoặc end-to-end |

Không cần thực thi mọi ví dụ qua giao diện nếu mục tiêu chỉ là xác minh quy tắc tính toán. Kiểm thử ở tầng phù hợp thường nhanh hơn và giúp xác định nguyên nhân lỗi rõ hơn. Những luồng xuyên hệ thống vẫn cần kiểm thử tích hợp hoặc end-to-end để xác nhận các thành phần kết nối đúng.

## 10. Quản lý ví dụ, thay đổi và truy vết

Ví dụ là một phần của đặc tả, vì vậy cần quản lý như tài sản có vòng đời.

### 10.1. Gắn mã và nguồn

Đặt mã ổn định cho ví dụ và liên kết đến quy tắc nguồn. Ví dụ:

| Example ID | Requirement / Rule ID | Mô tả |
|---|---|---|
| EX-SHIP-01 | AC-SHIP-01 | Mã được chấp nhận khi mọi điều kiện đạt |
| EX-SHIP-02 | BR-SHIP-02 | Từ chối khi giá trị dưới ngưỡng |
| EX-SHIP-03 | BR-SHIP-03 | Từ chối khi địa chỉ ngoài phạm vi |
| EX-SHIP-04 | BR-SHIP-04 | Từ chối khi mã hết hạn |
| EX-SHIP-05 | BR-SHIP-05 | Giá trị đúng tại ngưỡng được chấp nhận |

Các mã chỉ là ví dụ. Dùng mã theo quy ước của dự án và lưu phiên bản nguồn.

### 10.2. Đánh giá tác động khi thay đổi

Khi ngưỡng miễn phí giao hàng đổi từ 300.000 lên 350.000 đồng, nhóm cần tìm:

- Ví dụ có giá trị 299.999, 300.000 và 300.001 đồng.
- Ví dụ thành công đang dùng giá trị 350.000 đồng hoặc cao hơn.
- Test case và dữ liệu tự động hóa liên quan.
- Tài liệu hoặc bảng quyết định mô tả ngưỡng.

Những ví dụ dưới ngưỡng mới có thể đổi kết quả. Ví dụ 350.000 đồng trở lên vẫn có thể giữ kết quả cũ nếu các điều kiện khác không đổi. Truy vết giúp nhóm xác định chính xác phạm vi cần cập nhật.

### 10.3. Tránh trùng lặp và ví dụ lỗi thời

Nhiều ví dụ có thể cùng kiểm tra một quy tắc nhưng không thêm độ bao phủ. Trước khi thêm ví dụ mới, xác định nó đại diện cho lớp dữ liệu, nhánh hoặc rủi ro nào chưa có. Nếu không có khác biệt về điều kiện hoặc kết quả, cân nhắc dùng chung ví dụ hoặc dữ liệu dạng bảng.

Khi quy tắc thay đổi, ghi trạng thái của ví dụ cũ và liên kết đến ví dụ thay thế. Không xóa dấu vết lịch sử nếu nhóm cần biết test case trước đây đã dựa trên quy tắc nào.

## 11. Lỗi thường gặp khi viết đặc tả bằng ví dụ

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ có ví dụ thành công | Không làm rõ điều kiện từ chối và ngoại lệ | Bổ sung ví dụ âm tính và các nhánh quyết định quan trọng |
| Ví dụ chỉ mô tả thao tác giao diện | Dễ lỗi thời khi bố cục thay đổi; quy tắc vẫn mơ hồ | Mô tả điều kiện, hành động nghiệp vụ và kết quả trước |
| Dùng dữ liệu chung chung | Không thể tính hoặc xác định kết quả | Dùng giá trị, trạng thái và thời điểm cụ thể |
| Gộp nhiều quy tắc trong một scenario | Khó xác định quy tắc nào gây thất bại | Tách theo nhánh hoặc mục tiêu kiểm chứng |
| Không có ví dụ biên | Bỏ sót sai lệch tại điểm chuyển điều kiện | Chọn giá trị ngay dưới, tại và ngay trên biên |
| Từ ngữ không thống nhất | Người đọc hiểu khác nhau về cùng đại lượng | Xây dựng từ điển thuật ngữ miền nghiệp vụ |
| Tự giả định hành vi chưa được quy định | Ví dụ trở thành yêu cầu không được phê duyệt | Ghi câu hỏi và chờ chủ sở hữu xác nhận |
| Kịch bản phụ thuộc selector hoặc vị trí nút | Đặc tả bị khóa vào một giao diện | Đưa chi tiết thực thi vào lớp tự động hóa hoặc test UI riêng |
| Không liên kết ví dụ với yêu cầu | Khó cập nhật khi quy tắc đổi | Gắn Example ID, Requirement ID và phiên bản |
| Bảng ví dụ quá lớn | Khó hiểu nhánh và khó duy trì | Chia theo quy tắc và chỉ giữ tổ hợp có ý nghĩa |

## 12. Checklist trước khi chốt bộ ví dụ

- [ ] Mỗi ví dụ làm rõ một quy tắc hoặc nhánh quyết định cụ thể.
- [ ] Điều kiện, dữ liệu, hành động và kết quả được nêu rõ.
- [ ] Thuật ngữ nghiệp vụ được dùng nhất quán.
- [ ] Có ví dụ thành công, từ chối và ngoại lệ quan trọng.
- [ ] Giá trị biên và trạng thái thời gian được xem xét khi có liên quan.
- [ ] Các tương tác giữa nhiều điều kiện được làm rõ bằng ví dụ hoặc bảng quyết định.
- [ ] Kết quả mong đợi có thể quan sát và kiểm chứng độc lập.
- [ ] Chi tiết giao diện chỉ xuất hiện khi giao diện là một phần của yêu cầu.
- [ ] Mỗi ví dụ có liên kết đến yêu cầu hoặc quy tắc nguồn.
- [ ] Các điểm mơ hồ, giả định và mâu thuẫn đã được ghi nhận.
- [ ] Ví dụ có thể chuyển thành test case ở tầng kiểm thử phù hợp.
- [ ] Ví dụ trùng lặp hoặc lỗi thời được nhận diện và quản lý.

Một bộ ví dụ tốt làm cho quy tắc trở nên cụ thể và có thể thảo luận. Người đọc có thể nhìn vào dữ liệu và kết quả để hiểu điều kiện nào quyết định hành vi, đồng thời nhóm có thể chuyển ví dụ thành test case mà không phải suy đoán lại ý nghĩa nghiệp vụ.

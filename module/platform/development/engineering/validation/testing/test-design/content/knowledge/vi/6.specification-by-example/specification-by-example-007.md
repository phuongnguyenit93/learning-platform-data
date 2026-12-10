# Quan hệ giữa BDD, ATDD và đặc tả có thể thực thi

Một yêu cầu nghiệp vụ thường được viết bằng ngôn ngữ tự nhiên, nhưng câu chữ có thể để lại nhiều cách hiểu. “Áp dụng mã giảm giá hợp lệ” chưa cho biết mã hợp lệ theo điều kiện nào, cách tính giảm giá ra sao, trường hợp nào bị từ chối và dữ liệu nào phải được giữ nguyên. Đặc tả bằng ví dụ giúp nhóm biến những quy tắc đó thành các tình huống cụ thể có đầu vào, hành động và kết quả có thể quan sát.

Ba khái niệm thường xuất hiện cùng nhau là **BDD (Behavior-Driven Development)**, **ATDD (Acceptance Test-Driven Development)** và **đặc tả có thể thực thi (executable specification)**. Chúng có mối liên hệ chặt chẽ nhưng nhấn mạnh những khía cạnh khác nhau: BDD tạo hiểu biết chung về hành vi, ATDD dùng tiêu chí chấp nhận và ví dụ để định hướng phát triển trước khi hoàn tất triển khai, còn đặc tả có thể thực thi biến các ví dụ đã thống nhất thành kiểm tra mà máy có thể chạy.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, việc kết hợp ba cách tiếp cận này giúp biến yêu cầu và quy tắc nghiệp vụ thành test case có dữ liệu, kết quả mong đợi và khả năng truy vết rõ ràng. Mục tiêu là để người làm nghiệp vụ, kiểm thử và phát triển cùng hiểu một hành vi, đồng thời có bằng chứng kiểm tra được khi phần mềm thay đổi.

## 1. Đặc tả bằng ví dụ là gì?

Đặc tả bằng ví dụ (*specification by example*) dùng các ví dụ cụ thể để làm rõ quy tắc và hành vi mong đợi của hệ thống. Thay vì chỉ ghi “đơn hàng được miễn phí vận chuyển khi đủ điều kiện”, nhóm mô tả các tình huống như:

- Đơn hàng đạt đúng ngưỡng miễn phí vận chuyển thì phí vận chuyển bằng 0.
- Đơn hàng thấp hơn ngưỡng một đơn vị tiền thì vẫn tính phí.
- Đơn hàng có sản phẩm bị loại trừ thì điều kiện miễn phí được áp dụng theo quy tắc nào?
- Đơn hàng được thanh toán bằng phương thức nào có ảnh hưởng đến chính sách không?

Mỗi ví dụ cần thể hiện được điều kiện ban đầu, hành động hoặc sự kiện, và kết quả mong đợi. Các ví dụ được chọn tốt giúp phát hiện điểm mơ hồ, mâu thuẫn hoặc thiếu quy tắc trước khi nhóm đầu tư vào triển khai.

Đặc tả bằng ví dụ không có nghĩa liệt kê mọi dữ liệu có thể có. Nhóm chọn ví dụ đại diện cho các quy tắc, lớp tương đương, giá trị biên, nhánh quyết định, trạng thái và rủi ro quan trọng. Một ví dụ có giá trị khi nó làm rõ một quy tắc hoặc một khác biệt về hành vi.

## 2. BDD, ATDD và đặc tả có thể thực thi khác nhau thế nào?

### BDD: cùng mô tả hành vi có ý nghĩa với người dùng

BDD (*Behavior-Driven Development*) là cách tiếp cận phát triển phần mềm tập trung vào hành vi mà người dùng hoặc bên liên quan có thể nhận biết. Nhóm dùng ngôn ngữ chung và ví dụ cụ thể để thống nhất hệ thống cần làm gì trong một tình huống.

BDD khuyến khích trao đổi thường xuyên giữa người hiểu nghiệp vụ, người kiểm thử và người phát triển. Các câu hỏi như “điều gì phải xảy ra?”, “trường hợp nào bị từ chối?” và “người dùng quan sát được điều gì?” được làm rõ trước và trong quá trình phát triển.

BDD thường sử dụng cấu trúc **Given–When–Then**:

- **Given (Cho trước):** bối cảnh, dữ liệu và điều kiện ban đầu.
- **When (Khi):** hành động hoặc sự kiện được kiểm tra.
- **Then (Thì):** kết quả quan sát được và các hậu điều kiện cần thỏa mãn.

BDD không đồng nghĩa với việc viết mọi kiểm thử bằng Gherkin. Gherkin là một ngôn ngữ phổ biến để biểu diễn kịch bản; BDD là cách cộng tác và phát triển dựa trên hành vi. Nhóm có thể thực hành BDD bằng ví dụ, bảng hoặc ngôn ngữ chung ngay cả khi không dùng công cụ Gherkin.

### ATDD: xác định tiêu chí chấp nhận trước khi hoàn thành chức năng

ATDD (*Acceptance Test-Driven Development*) là cách tiếp cận trong đó nhóm cùng xác định tiêu chí chấp nhận và các kiểm thử chấp nhận trước khi triển khai xong chức năng. Những kiểm thử này thể hiện điều kiện để một yêu cầu được xem là hoàn thành.

Trong ATDD, nhóm thường:

1. Làm rõ mục tiêu và tiêu chí chấp nhận với bên liên quan.
2. Viết ví dụ hoặc kiểm thử chấp nhận cho trường hợp thành công, từ chối và biên quan trọng.
3. Xem xét các ví dụ để phát hiện cách hiểu khác nhau.
4. Dùng các kiểm thử đó làm mục tiêu phát triển.
5. Chạy lại kiểm thử khi chức năng được triển khai và khi có thay đổi liên quan.

ATDD đặt trọng tâm vào câu hỏi “làm thế nào biết yêu cầu đã được đáp ứng?”. Kiểm thử chấp nhận có thể được tự động hóa, nhưng bản thân ATDD không bắt buộc mọi tiêu chí phải được tự động hóa ngay lập tức. Một số tiêu chí có thể cần đánh giá thủ công, kiểm tra khả năng sử dụng hoặc xác nhận từ bên nghiệp vụ.

### Đặc tả có thể thực thi: ví dụ trở thành kiểm tra chạy được

Đặc tả có thể thực thi (*executable specification*) là đặc tả được nối với một cơ chế thực thi để kiểm tra hệ thống có đáp ứng ví dụ hay không. Khi chạy, hệ thống được đưa vào bối cảnh đã mô tả, nhận hành động tương ứng và kết quả thực tế được so sánh với kỳ vọng.

Một đặc tả có thể thực thi thường cần:

- Kịch bản có điều kiện ban đầu, hành động và kết quả rõ ràng.
- Dữ liệu và môi trường kiểm thử có thể chuẩn bị lặp lại.
- Phần liên kết giữa bước mô tả và thao tác kiểm thử thực tế.
- Cơ chế xác nhận kết quả và báo cáo đạt hoặc không đạt.
- Cách bảo trì khi quy tắc hoặc hệ thống thay đổi.

Một tệp Gherkin tự nó chỉ là nội dung đặc tả. Để thực thi, cần có test runner, phần triển khai các bước (*step definitions*), dữ liệu và môi trường phù hợp. Tương tự, một bảng ví dụ trong tài liệu chỉ trở thành đặc tả có thể thực thi khi có công cụ hoặc mã kiểm thử đọc và đánh giá các ví dụ đó.

### Mối quan hệ giữa ba cách tiếp cận

| Khái niệm | Trọng tâm | Câu hỏi chính | Đầu ra thường gặp |
|---|---|---|---|
| BDD | Hiểu và phát triển hành vi bằng ngôn ngữ chung | Hệ thống nên hành xử thế nào trong tình huống có ý nghĩa? | Ví dụ hành vi, kịch bản, mô tả quy tắc |
| ATDD | Xác định điều kiện chấp nhận trước khi triển khai xong | Điều gì chứng minh yêu cầu đã được đáp ứng? | Tiêu chí chấp nhận, kiểm thử chấp nhận |
| Đặc tả có thể thực thi | Kiểm tra ví dụ bằng cơ chế chạy được | Máy có thể thực hiện và đánh giá ví dụ này không? | Kịch bản tự động, báo cáo thực thi, tài liệu sống |

BDD và ATDD thường bổ trợ nhau. BDD tạo ngôn ngữ và ví dụ chung về hành vi; ATDD biến những ví dụ quan trọng thành tiêu chí chấp nhận định hướng phát triển. Đặc tả có thể thực thi là cách hiện thực hóa một phần hoặc toàn bộ những ví dụ đó thành kiểm tra tự động. Chúng không phải ba tên gọi thay thế cho cùng một hoạt động.

## 3. Phân biệt với TDD và kiểm thử truyền thống

TDD (*Test-Driven Development*) cũng viết kiểm thử trước khi viết mã, nhưng thường tập trung ở mức đơn vị hoặc thành phần nhỏ. Nhà phát triển tạo một kiểm thử thất bại, viết phần mã tối thiểu để kiểm thử đạt, sau đó cải thiện thiết kế. ATDD thường bắt đầu từ tiêu chí chấp nhận ở mức chức năng hoặc nghiệp vụ; BDD mở rộng trao đổi về hành vi và ngôn ngữ chung giữa các vai trò.

| Cách tiếp cận | Mức trọng tâm thường gặp | Ai thường tham gia | Điều gì được kiểm chứng? |
|---|---|---|---|
| TDD | Đơn vị, lớp, hàm hoặc thành phần nhỏ | Chủ yếu nhà phát triển | Logic và hợp đồng kỹ thuật của phần mã |
| ATDD | Tiêu chí chấp nhận của yêu cầu hoặc tính năng | Nghiệp vụ, kiểm thử, phát triển | Hành vi cần có để chấp nhận yêu cầu |
| BDD | Hành vi và quy tắc trong ngữ cảnh người dùng | Nghiệp vụ, kiểm thử, phát triển và bên liên quan | Hành vi có ý nghĩa và cách hiểu chung |
| Kiểm thử thủ công theo kịch bản | Tùy phạm vi | Người kiểm thử hoặc người xác nhận | Kết quả thực tế so với kỳ vọng được ghi |

Các cách tiếp cận có thể cùng tồn tại trong một dự án. Một tiêu chí chấp nhận ở ATDD có thể được kiểm tra bằng một kiểm thử đầu-cuối, trong khi TDD tạo các kiểm thử đơn vị để xác minh thuật toán tính toán bên trong. BDD giúp các bên thống nhất hành vi và có thể dùng chính các ví dụ ấy để tạo kiểm thử chấp nhận.

Không nên biến mọi chi tiết triển khai thành kịch bản BDD. Kịch bản ở mức hành vi nên mô tả điều người dùng hoặc bên liên quan quan tâm, thay vì phụ thuộc vào tên hàm, bảng cơ sở dữ liệu, selector giao diện hoặc thứ tự gọi nội bộ không thuộc hợp đồng hành vi.

## 4. Cấu trúc Given–When–Then

Một kịch bản Given–When–Then cần tách bối cảnh, hành động và kết quả để người đọc có thể hiểu độc lập.

```gherkin
Feature: Áp dụng mã giảm giá

  Scenario: Áp dụng mã khi giỏ hàng đủ điều kiện
    Given mã SAVE10 đang hoạt động
    And mã giảm 10 phần trăm, tối đa 50000 đồng
    And tổng giá trị sản phẩm đủ điều kiện là 400000 đồng
    When người mua áp dụng mã SAVE10
    Then đơn hàng được giảm 40000 đồng
    And tổng tiền phải trả giảm tương ứng
```

Trong ví dụ:

- `Feature` đặt tên năng lực nghiệp vụ đang mô tả.
- `Scenario` nêu một tình huống có ý nghĩa.
- `Given` thiết lập trạng thái ban đầu và dữ liệu.
- `When` mô tả một hành động hoặc sự kiện chính.
- `Then` mô tả kết quả có thể quan sát.
- `And` và `But` nối các điều kiện hoặc kết quả bổ sung.

Một kịch bản nên có một hành động chính và một mục tiêu hành vi rõ. Nếu có nhiều hành động độc lập, hãy tách thành nhiều kịch bản hoặc mô tả chúng thành chuỗi khi thứ tự thực sự là một phần của quy tắc.

### Viết Given rõ ràng

Given mô tả tiền điều kiện cần thiết để tái hiện tình huống. Dữ liệu phải đủ cụ thể để biết hệ thống đang ở trạng thái nào. “Given người dùng hợp lệ” có thể quá mơ hồ; nên nêu tài khoản đang hoạt động, đã xác thực và có quyền áp dụng chức năng nếu những điều kiện đó ảnh hưởng đến hành vi.

Không nên đưa toàn bộ dữ liệu kỹ thuật không liên quan vào Given. Chỉ giữ các chi tiết có tác động đến quy tắc đang kiểm tra. Các bước chuẩn bị dùng chung có thể được gom lại, nhưng cần bảo đảm người đọc vẫn hiểu từng kịch bản mà không phải suy đoán.

### Viết When rõ ràng

When mô tả hành động hoặc sự kiện kích hoạt hành vi, ví dụ người mua áp dụng mã, quản trị viên phê duyệt yêu cầu, hoặc hệ thống nhận sự kiện thanh toán. Tránh đưa nhiều thao tác độc lập vào một When khiến không rõ hành động nào tạo ra kết quả.

Nếu hành vi phụ thuộc vào thời gian hoặc sự kiện bất đồng bộ, cần nói rõ mốc thời gian hoặc sự kiện được kích hoạt. “When hệ thống xử lý” không đủ cụ thể nếu không xác định tác nhân hoặc điều kiện bắt đầu.

### Viết Then có thể quan sát

Then cần nêu kết quả có thể kiểm tra, chẳng hạn số tiền giảm, trạng thái đơn hàng, thông báo lỗi, số bản ghi hoặc tác động đến tài nguyên. Tránh các câu như “hệ thống hoạt động đúng”, “xử lý thành công” hoặc “hiển thị chính xác” nếu không chỉ rõ tiêu chí.

Một hành động có thể tạo nhiều hậu quả. Ví dụ, từ chối mã giảm giá cần xác nhận thông báo phù hợp và tổng tiền đơn hàng không thay đổi. Chỉ kiểm tra thông báo có thể bỏ sót lỗi hệ thống đã trừ tiền dù giao diện báo từ chối.

## 5. Từ quy tắc nghiệp vụ đến ví dụ BDD và kiểm thử chấp nhận

Xét một chính sách mã giảm giá đã được chủ sở hữu nghiệp vụ xác nhận:

- Mã phải đang hoạt động và nằm trong thời hạn sử dụng.
- Tổng giá trị sản phẩm đủ điều kiện phải từ 300.000 đồng trở lên.
- Mức giảm là 10% trên giá trị sản phẩm đủ điều kiện, tối đa 50.000 đồng.
- Sản phẩm không thuộc danh mục áp dụng không được tính vào cơ sở giảm giá.
- Khi không đủ điều kiện, hệ thống từ chối mã và không thay đổi tổng tiền.

Những quy tắc này là cơ sở kiểm thử. Nhóm cần xác nhận thêm múi giờ, điểm đầu và cuối của thời hạn, quy tắc làm tròn và thứ tự ưu tiên thông báo nếu nhiều điều kiện cùng không đạt. Ví dụ bên dưới giả định thời hạn bao gồm thời điểm bắt đầu và loại trừ thời điểm kết thúc; số tiền được tính theo đồng nguyên và không phát sinh phần lẻ trong các dữ liệu minh họa.

### Ví dụ hành vi thành công

```gherkin
Feature: Áp dụng mã giảm giá

  Rule: Mã chỉ áp dụng khi giỏ hàng đủ điều kiện

    Scenario: Giảm 10 phần trăm khi tổng giá trị đủ điều kiện là 400000 đồng
      Given mã SAVE10 đang hoạt động và còn trong thời hạn sử dụng
      And mã giảm 10 phần trăm, tối đa 50000 đồng
      And giỏ hàng có 400000 đồng sản phẩm thuộc danh mục áp dụng
      When người mua áp dụng mã SAVE10
      Then mức giảm của đơn hàng là 40000 đồng
      And tổng tiền phải trả giảm 40000 đồng
```

### Ví dụ từ chối tại ngưỡng tối thiểu

```gherkin
Scenario: Từ chối khi tổng giá trị đủ điều kiện thấp hơn mức tối thiểu
  Given mã SAVE10 đang hoạt động và còn trong thời hạn sử dụng
  And giỏ hàng có 299999 đồng sản phẩm thuộc danh mục áp dụng
  When người mua áp dụng mã SAVE10
  Then mã bị từ chối vì chưa đạt mức tối thiểu
  And tổng tiền phải trả không thay đổi
```

### Ví dụ kiểm tra mức giảm tối đa

```gherkin
Scenario: Không giảm vượt quá mức tối đa
  Given mã SAVE10 đang hoạt động và còn trong thời hạn sử dụng
  And mã giảm 10 phần trăm, tối đa 50000 đồng
  And giỏ hàng có 600000 đồng sản phẩm thuộc danh mục áp dụng
  When người mua áp dụng mã SAVE10
  Then mức giảm của đơn hàng là 50000 đồng
  And tổng tiền phải trả giảm 50000 đồng
```

Các kịch bản trên là ví dụ chấp nhận. Chúng làm rõ hành vi ở mức nghiệp vụ và có thể được chuyển thành test case tự động hoặc thủ công. Mỗi kịch bản cần liên kết tới mã yêu cầu hoặc quy tắc nguồn để khi chính sách thay đổi, nhóm biết kiểm tra nào cần xem xét lại.

## 6. Dùng Scenario Outline và Examples cho các biến thể dữ liệu

Khi cùng một quy tắc cần kiểm tra với nhiều bộ dữ liệu, Gherkin cung cấp `Scenario Outline` và bảng `Examples`. Mỗi dòng ví dụ tạo thành một lần chạy với giá trị tương ứng.

```gherkin
Scenario Outline: Kiểm tra ngưỡng tối thiểu và mức giảm tối đa của mã giảm giá
  Given mã SAVE10 đang hoạt động và còn trong thời hạn sử dụng
  And giỏ hàng có <subtotal> đồng sản phẩm thuộc danh mục áp dụng
  When người mua áp dụng mã SAVE10
  Then kết quả áp dụng mã là <result>
  And mức giảm là <discount> đồng

  Examples:
    | subtotal | result  | discount |
    | 299999   | REJECT  | 0        |
    | 300000   | ACCEPT  | 30000    |
    | 400000   | ACCEPT  | 40000    |
    | 500000   | ACCEPT  | 50000    |
    | 600000   | ACCEPT  | 50000    |
```

Bảng này giúp kiểm tra ngay dưới ngưỡng, tại ngưỡng, trong miền hợp lệ và vùng đã chạm mức giảm tối đa. Khi dùng Scenario Outline, mỗi dòng vẫn phải có ý nghĩa và kỳ vọng rõ ràng. Không nên gom nhiều quy tắc khác nhau vào một bảng chỉ vì chúng cùng có một vài cột dữ liệu.

Nếu kết quả từ chối phụ thuộc vào nguyên nhân, hãy thêm cột thể hiện lý do hoặc tách kịch bản để thông điệp và hậu điều kiện không bị mơ hồ. Nếu một dòng Examples không thể tái hiện ổn định, cần kiểm tra dữ liệu, đồng hồ và môi trường chuẩn bị.

## 7. Quy trình cộng tác: Three Amigos

Một thực hành thường dùng trong BDD và ATDD là buổi trao đổi “Three Amigos”, trong đó có ba góc nhìn:

- **Nghiệp vụ hoặc sản phẩm:** mục tiêu người dùng, quy tắc, ngoại lệ và ưu tiên.
- **Kiểm thử:** tình huống, dữ liệu biên, rủi ro, khả năng quan sát và bằng chứng.
- **Phát triển:** tính khả thi, cách diễn giải kỹ thuật, giới hạn hệ thống và các trường hợp tích hợp.

Ba góc nhìn không nhất thiết chỉ có đúng ba người. Tên gọi nhấn mạnh sự cân bằng giữa mục tiêu nghiệp vụ, khả năng kiểm chứng và cách triển khai. Có thể mời chuyên gia bảo mật, vận hành, dữ liệu hoặc bên tích hợp khi quy tắc liên quan đến họ.

Một buổi trao đổi hiệu quả thường đi theo trình tự:

1. Đọc yêu cầu và xác định kết quả người dùng cần đạt.
2. Nêu ví dụ thành công đơn giản nhất.
3. Nêu ví dụ không đạt, ngoại lệ và trường hợp biên.
4. Kiểm tra tổ hợp điều kiện và trạng thái liên quan.
5. Xác định dữ liệu, kết quả mong đợi và nguồn xác thực.
6. Ghi lại câu hỏi chưa được quyết định, người chịu trách nhiệm và thời điểm cần xác nhận.
7. Chuyển các ví dụ đã thống nhất thành tiêu chí chấp nhận và test case.

Mục tiêu của buổi trao đổi là thống nhất hành vi, không phải tranh luận về chi tiết triển khai trước khi quy tắc được hiểu. Nếu nhóm chưa thống nhất được một trường hợp, cần ghi rõ giả định hoặc để mở câu hỏi. Không nên đưa một cách hiểu chưa được phê duyệt vào đặc tả như thể đó là quy tắc chính thức.

## 8. Biến ví dụ thành đặc tả có thể thực thi

Để một kịch bản trở thành kiểm thử chạy được, cần nối các bước Given–When–Then với thao tác chuẩn bị, gọi chức năng và xác nhận kết quả. Ví dụ:

| Bước đặc tả | Trách nhiệm của phần thực thi |
|---|---|
| Given mã SAVE10 đang hoạt động | Tạo hoặc nạp mã giảm giá với trạng thái và thời hạn xác định |
| Given giỏ hàng có 400000 đồng sản phẩm đủ điều kiện | Chuẩn bị giỏ hàng với dữ liệu và danh mục tương ứng |
| When người mua áp dụng mã | Gọi chức năng áp dụng mã qua giao diện, API hoặc lớp kiểm thử phù hợp |
| Then mức giảm là 40000 đồng | Đọc kết quả trả về hoặc dữ liệu được lưu và so sánh với kỳ vọng |
| And tổng tiền phải trả giảm 40000 đồng | Xác nhận tổng tiền, không chỉ thông báo hiển thị |

Trong một dự án dùng Gherkin, mỗi bước được nối với một hàm thực thi. Minh họa rút gọn:

```python
@given('mã SAVE10 đang hoạt động và còn trong thời hạn sử dụng')
def active_coupon(context):
    context.coupon = create_coupon(
        code='SAVE10', active=True, discount_rate='0.10', max_discount=50000
    )

@when('người mua áp dụng mã SAVE10')
def apply_coupon(context):
    context.result = checkout.apply_coupon('SAVE10')

@then('mức giảm của đơn hàng là 40000 đồng')
def verify_discount(context):
    assert context.result.discount_amount == 40000
```

Đây chỉ là minh họa về cách liên kết bước đặc tả với mã kiểm thử. Tên hàm và đối tượng trong ví dụ không phải API của một hệ thống cụ thể. Trong triển khai thật, phần chuẩn bị dữ liệu cần cô lập giữa các lần chạy và phần xác nhận phải đọc đúng nguồn dữ liệu đáng tin cậy.

### Những lớp cần có để thực thi ổn định

- **Đặc tả:** kịch bản mô tả hành vi và kỳ vọng bằng ngôn ngữ chung.
- **Step definitions hoặc bộ chuyển đổi:** ánh xạ từng bước sang thao tác kiểm thử.
- **Fixture và dữ liệu:** chuẩn bị trạng thái, tài khoản, sản phẩm và cấu hình cần thiết.
- **Driver hoặc adapter:** tương tác với API, giao diện, dịch vụ hoặc hệ thống thử nghiệm.
- **Assertion:** so sánh kết quả thực tế với điều kiện chấp nhận.
- **Test runner và báo cáo:** thực thi, tổng hợp kết quả và lưu bằng chứng.

Đặc tả nên phụ thuộc vào hành vi quan sát được. Adapter có thể thay đổi khi kiến trúc hoặc giao diện thay đổi mà không buộc nhóm viết lại toàn bộ kịch bản, miễn là hợp đồng hành vi không đổi.

### Chọn mức tự động hóa phù hợp

Không phải kịch bản nào cũng cần tự động hóa ở giao diện đầu-cuối. Có thể thực thi ở nhiều mức:

- **API hoặc dịch vụ:** phù hợp để kiểm tra quy tắc nghiệp vụ, phản hồi, dữ liệu và hợp đồng tích hợp.
- **Tích hợp:** phù hợp khi hành vi phụ thuộc vào nhiều thành phần hoặc thông điệp giữa các dịch vụ.
- **Giao diện đầu-cuối:** phù hợp để xác nhận hành trình người dùng quan trọng và các kết quả thực sự nhìn thấy được.
- **Thủ công hoặc đánh giá chuyên gia:** phù hợp cho tiêu chí khó tự động hóa như cảm nhận sử dụng, nội dung hoặc phán đoán nghiệp vụ cần người xác nhận.

Nên chọn mức thấp nhất vẫn xác minh được hành vi cần quan tâm, đồng thời giữ một số kịch bản đầu-cuối cho hành trình quan trọng. Kiểm thử giao diện quá nhiều có thể chậm và dễ hỏng do thay đổi bố cục, trong khi kiểm tra ở API có thể không phát hiện lỗi điều hướng hoặc nội dung hiển thị.

## 9. Đặc tả sống và khả năng truy vết

Khi các kịch bản được duy trì cùng sản phẩm và có thể chạy thường xuyên, chúng trở thành tài liệu sống (*living documentation*). Tài liệu sống phản ánh hành vi hiện tại thông qua các ví dụ đã thống nhất và kết quả thực thi gần nhất.

Để tài liệu sống đáng tin cậy:

- Mỗi kịch bản cần liên kết tới yêu cầu, quy tắc hoặc tiêu chí chấp nhận nguồn.
- Tên kịch bản phải mô tả hành vi, tránh tên kỹ thuật khó hiểu với bên nghiệp vụ.
- Kết quả mong đợi cần có thể quan sát và có oracle rõ ràng.
- Dữ liệu và môi trường cần có thể tái tạo.
- Kịch bản phải được cập nhật khi quy tắc thay đổi.
- Báo cáo cần chỉ ra phiên bản, môi trường, thời điểm chạy và kết quả.

Một ma trận truy vết tối giản có thể như sau:

| Yêu cầu | Quy tắc | Kịch bản BDD | Kiểm thử chấp nhận | Bằng chứng |
|---|---|---|---|---|
| DISC-01 | Mã đang hoạt động mới được dùng | Áp dụng mã đang hoạt động | BDD-DISC-01 | Kết quả áp dụng và trạng thái mã |
| DISC-02 | Tổng đủ điều kiện tối thiểu 300.000 đồng | Từ chối dưới ngưỡng; chấp nhận tại ngưỡng | BDD-DISC-02, BDD-DISC-03 | Tổng đủ điều kiện và mức giảm |
| DISC-03 | Giảm 10%, tối đa 50.000 đồng | Tính giảm trong giới hạn; áp dụng mức trần | BDD-DISC-04, BDD-DISC-05 | Giá trị trước và sau giảm |
| DISC-04 | Sản phẩm ngoài danh mục không được tính | Giỏ hàng có sản phẩm không đủ điều kiện | BDD-DISC-06 | Chi tiết dòng hàng và cơ sở tính |

Truy vết hai chiều hỗ trợ phân tích tác động. Từ yêu cầu có thể tìm các kịch bản cần chạy; từ một kịch bản có thể giải thích nó đang bảo vệ quy tắc nào. Khi một kiểm thử thất bại, liên kết này giúp xác định phạm vi nghiệp vụ bị ảnh hưởng và bằng chứng cần xem xét.

## 10. Chất lượng của ví dụ và kịch bản

Một kịch bản tốt nên:

- **Có ý nghĩa nghiệp vụ:** người đọc hiểu vì sao hành vi quan trọng.
- **Tập trung:** kiểm tra một quy tắc hoặc một kết quả chính.
- **Đủ cụ thể:** dữ liệu, trạng thái, điều kiện và kết quả không để nhiều cách hiểu.
- **Có thể quan sát:** Then mô tả điều có thể xác nhận từ hệ thống.
- **Có thể tái hiện:** Given tạo được bối cảnh ổn định, không phụ thuộc dữ liệu ngẫu nhiên hoặc môi trường không kiểm soát.
- **Có nguồn truy vết:** liên kết tới yêu cầu hoặc quyết định nghiệp vụ.
- **Độc lập hợp lý:** không phụ thuộc thứ tự chạy của kịch bản khác nếu không có lý do nghiệp vụ.

### Tránh kịch bản quá kỹ thuật

Kịch bản sau khó trao đổi với người nghiệp vụ vì nó mô tả chi tiết triển khai:

```gherkin
Scenario: Cập nhật bản ghi coupon
  Given bảng coupons có một dòng với status = 1
  When gọi CouponService.apply() với userId = 42
  Then cột discount_value được cập nhật thành 40000
```

Nếu những chi tiết này không phải hợp đồng cần kiểm tra, hãy mô tả hành vi:

```gherkin
Scenario: Người mua nhận được mức giảm hợp lệ
  Given mã giảm giá đang hoạt động và giỏ hàng đủ điều kiện
  When người mua áp dụng mã
  Then đơn hàng được giảm theo chính sách của mã
```

Các kiểm thử kỹ thuật vẫn cần thiết, nhưng nên nằm ở lớp kiểm thử phù hợp và có tên thể hiện mục tiêu kỹ thuật. Kịch bản BDD ở mức nghiệp vụ nên bền vững trước những thay đổi nội bộ không làm đổi hành vi.

### Tránh kịch bản quá dài hoặc quá tổng quát

Một kịch bản dài với nhiều hành động và nhiều Then độc lập thường khó chẩn đoán khi thất bại. Hãy tách các kết quả độc lập thành các kịch bản riêng, hoặc dùng một kịch bản dài chỉ khi chuỗi hành động là một hành trình nghiệp vụ cần kiểm chứng xuyên suốt.

Scenario Outline cũng có thể bị lạm dụng. Nếu mỗi dòng ví dụ kiểm tra một quy tắc khác nhau hoặc cần một cách chuẩn bị khác nhau, hãy tách chúng để giữ rõ ý nghĩa. Ngược lại, nếu nhiều bộ dữ liệu chỉ khác giá trị nhưng cùng một quy tắc, bảng Examples giúp tránh lặp nội dung.

## 11. Những giới hạn và rủi ro khi áp dụng

- **Đặc tả không tự đảm bảo yêu cầu đúng.** Ví dụ chỉ chính xác khi các bên thống nhất đúng quy tắc nghiệp vụ và nguồn dữ liệu.
- **Tự động hóa không tự tạo ra hiểu biết chung.** Một bộ Gherkin có thể chạy xanh nhưng vẫn kiểm tra một cách hiểu sai nếu thiếu trao đổi với bên nghiệp vụ.
- **Kịch bản giao diện có thể mong manh.** Thay đổi bố cục hoặc selector có thể làm hỏng kiểm thử dù hành vi nghiệp vụ không đổi.
- **Step definitions trùng lặp gây khó bảo trì.** Cần dùng các bước có ý nghĩa rõ và tái sử dụng ở mức hợp lý.
- **Dữ liệu dùng chung tạo phụ thuộc.** Kịch bản có thể thất bại ngẫu nhiên nếu cùng sửa một tài khoản, mã giảm giá hoặc đơn hàng.
- **Đặc tả lỗi thời làm mất niềm tin.** Khi yêu cầu đổi mà ví dụ không được cập nhật, tài liệu sống có thể gây hiểu sai.
- **Chạy tự động quá thường xuyên nhưng không quản lý môi trường.** Kết quả không ổn định có thể đến từ dữ liệu, dịch vụ ngoài hoặc môi trường chứ không phải sản phẩm.
- **Đồng nhất BDD với cú pháp Given–When–Then.** Cú pháp chỉ là cách biểu diễn; giá trị cốt lõi nằm ở cộng tác, ví dụ và sự thống nhất về hành vi.

## 12. Quy trình thực hành từ yêu cầu đến đặc tả có thể thực thi

Áp dụng quy trình sau cho từng tính năng:

1. **Xác định mục tiêu người dùng và phạm vi.** Nêu rõ ai cần hành vi gì và vì sao.
2. **Tập hợp quy tắc nghiệp vụ.** Xác định điều kiện, ngoại lệ, trạng thái, giới hạn và các tác động phụ.
3. **Tổ chức trao đổi Three Amigos.** Làm rõ cách hiểu từ góc nhìn nghiệp vụ, kiểm thử và phát triển.
4. **Tạo ví dụ cụ thể.** Bắt đầu bằng trường hợp thành công, sau đó bổ sung từ chối, giá trị biên, tổ hợp điều kiện và trường hợp rủi ro.
5. **Xác định tiêu chí chấp nhận.** Viết kết quả mong đợi có thể quan sát và chỉ rõ oracle.
6. **Biểu diễn bằng Given–When–Then hoặc dạng phù hợp.** Giữ kịch bản ngắn, tập trung và dùng ngôn ngữ nghiệp vụ.
7. **Rà soát tính đầy đủ và nhất quán.** Đối chiếu ví dụ với bảng quyết định, mô hình trạng thái hoặc quy tắc nguồn khi cần.
8. **Chọn mức thực thi.** Quyết định kiểm tra qua API, tích hợp, giao diện hoặc thủ công theo hành vi cần xác minh.
9. **Tự động hóa và chạy kiểm thử.** Kết nối bước mô tả với thao tác, assertion và môi trường có thể tái tạo.
10. **Duy trì truy vết và tài liệu sống.** Cập nhật kịch bản, tiêu chí và liên kết khi yêu cầu thay đổi; xem xét báo cáo khi phát hành.

### Mẫu ghi nhận một đặc tả bằng ví dụ

| Trường | Nội dung cần ghi |
|---|---|
| Mã yêu cầu | ID hoặc liên kết tới yêu cầu nguồn |
| Mục tiêu nghiệp vụ | Kết quả người dùng cần đạt |
| Quy tắc | Điều kiện, giới hạn, ngoại lệ và chính sách liên quan |
| Tác nhân | Người dùng, quản trị viên, dịch vụ hoặc sự kiện |
| Given | Trạng thái ban đầu và dữ liệu cần thiết |
| When | Hành động hoặc sự kiện kích hoạt |
| Then | Kết quả quan sát và tác động phụ cần xác nhận |
| Oracle | Nguồn xác thực kết quả mong đợi |
| Mức thực thi | Thủ công, API, tích hợp hay giao diện đầu-cuối |
| Liên kết tự động hóa | ID kiểm thử, tên feature hoặc đường dẫn kịch bản |
| Rủi ro và giả định | Điểm chưa rõ, tác động nếu hành vi sai và người xác nhận |

## 13. Tự rà soát trước khi chấp nhận đặc tả

Trước khi đưa đặc tả vào phát triển hoặc tự động hóa, hãy kiểm tra:

- Các bên đã thống nhất mục tiêu và quy tắc nghiệp vụ chưa?
- Ví dụ có bao phủ trường hợp thành công, từ chối, biên và rủi ro quan trọng không?
- Given có đủ điều kiện để tái hiện tình huống không?
- When có xác định rõ hành động hoặc sự kiện chính không?
- Then có mô tả kết quả quan sát được, kể cả tác động dữ liệu quan trọng không?
- Kết quả mong đợi có oracle hoặc tiêu chí chấp nhận rõ không?
- Kịch bản có thể đọc được bởi người nghiệp vụ và đủ ổn định trước thay đổi nội bộ không?
- Nếu tự động hóa, bước mô tả đã được nối đúng với dữ liệu, thao tác và assertion chưa?
- Kịch bản có thể chạy độc lập, lặp lại và tạo bằng chứng đáng tin cậy không?
- Có liên kết truy vết từ yêu cầu tới kịch bản và kết quả thực thi không?

BDD giúp các bên nói cùng một ngôn ngữ về hành vi; ATDD biến tiêu chí chấp nhận thành mục tiêu phát triển có thể kiểm tra; đặc tả có thể thực thi đưa các ví dụ đã thống nhất vào quy trình kiểm chứng lặp lại. Khi được kết hợp đúng cách, chúng làm giảm hiểu sai, giúp test case bám sát quy tắc nghiệp vụ và duy trì bằng chứng rõ ràng về hành vi của hệ thống.

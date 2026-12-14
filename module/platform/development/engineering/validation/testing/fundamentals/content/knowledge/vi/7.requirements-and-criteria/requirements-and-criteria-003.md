# Ví dụ cụ thể giúp thống nhất cách hiểu yêu cầu

Một câu yêu cầu có thể được mọi người đọc giống nhau về mặt ngôn ngữ nhưng hiểu khác nhau khi phải triển khai. Chẳng hạn, “học viên có thể đăng ký khóa học còn chỗ” nghe có vẻ rõ ràng. Tuy nhiên, nhóm vẫn cần trả lời: học viên đã đăng ký trước đó có được đăng ký lần nữa không, chỗ được tính tại thời điểm nào, hai người cùng tranh chỗ cuối được xử lý ra sao, và hệ thống phản hồi thế nào khi khóa học đã đầy?

Những ví dụ cụ thể giúp các bên biến cách hiểu ngầm thành tình huống có thể cùng xem xét. Khi người làm nghiệp vụ, lập trình viên và người kiểm thử cùng thống nhất đầu vào, điều kiện và kết quả mong đợi, nhóm giảm được tranh luận muộn, phát hiện sớm các trường hợp bị bỏ sót và tạo được cơ sở kiểm thử đáng tin cậy.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Trong bài này, trọng tâm là dùng ví dụ để làm rõ yêu cầu và tiêu chí chấp nhận trước khi thiết kế, thực hiện kiểm thử.

Sau bài học, người học có thể:

- Giải thích vì sao yêu cầu bằng ngôn ngữ tự nhiên thường dẫn đến nhiều cách hiểu.
- Phân biệt yêu cầu, quy tắc nghiệp vụ, tiêu chí chấp nhận, ví dụ minh họa và test case.
- Đặt câu hỏi để làm rõ tác nhân, điều kiện, dữ liệu, thời điểm, kết quả và ngoại lệ.
- Dùng ví dụ thành công, thất bại, biên và tình huống bất thường để kiểm tra tính đầy đủ của yêu cầu.
- Viết tiêu chí chấp nhận có thể quan sát và kiểm chứng, bao gồm dạng Given–When–Then khi phù hợp.
- Dùng bảng quyết định, bảng dữ liệu và ví dụ đối chiếu để thống nhất các quy tắc có nhiều điều kiện.
- Liên kết yêu cầu với ví dụ, test case và bằng chứng kiểm thử; quản lý giả định và thay đổi để tránh mâu thuẫn.

## 1. Vì sao cần ví dụ cụ thể?

Yêu cầu thường được viết bằng ngôn ngữ tự nhiên vì nhiều người có thể đọc và thảo luận. Điểm mạnh này cũng là nguồn gây mơ hồ: các từ như “nhanh”, “hợp lệ”, “đủ điều kiện”, “đúng hạn”, “người dùng”, “thành công” hoặc “đã xử lý” có thể mang nghĩa khác nhau trong từng vai trò.

Ví dụ, câu “hệ thống gửi thông báo sau khi đăng ký thành công” chưa xác định:

- “Đăng ký thành công” là khi người dùng nhấn nút, khi máy chủ nhận yêu cầu hay khi giao dịch đã được lưu bền vững?
- Thông báo xuất hiện ngay trên màn hình, được gửi qua email hay cả hai?
- Nếu dịch vụ email tạm thời không hoạt động thì đăng ký có bị hủy không?
- Có gửi thông báo nhiều lần nếu người dùng bấm nút hai lần không?
- Thông báo phải chứa những thông tin nào và có được tiết lộ dữ liệu nhạy cảm không?

Một ví dụ được mô tả đầy đủ làm lộ ra những câu hỏi này. Nó tạo ra một tình huống chung để mọi người cùng phân tích thay vì dựa vào hình dung riêng.

Ví dụ có ích vì chúng:

1. **Làm rõ từ ngữ:** thay “đăng ký hợp lệ” bằng điều kiện cụ thể về trạng thái tài khoản, tiên quyết và thời hạn.
2. **Lộ ra quy tắc ẩn:** khi xem trường hợp hai người cùng đăng ký chỗ cuối, nhóm buộc phải xác định cách xử lý đồng thời.
3. **Tạo kết quả có thể kiểm tra:** nêu dữ liệu đầu vào và trạng thái mong đợi giúp người kiểm thử biết cần quan sát điều gì.
4. **Phát hiện ngoại lệ sớm:** ví dụ thất bại và dữ liệu biên cho thấy yêu cầu thiếu quy tắc ở đâu.
5. **Tạo ngôn ngữ chung:** nghiệp vụ, phát triển và kiểm thử có thể cùng tham chiếu một tình huống cụ thể.

Ví dụ không tự động làm cho yêu cầu đúng hoặc đầy đủ. Một ví dụ có thể phản ánh giả định sai, một trường hợp thuận lợi hoặc chỉ một phần của quy tắc. Nhóm phải hỏi xem ví dụ đại diện cho quy tắc tổng quát nào, có ngoại lệ nào và ai có thẩm quyền xác nhận.

## 2. Phân biệt yêu cầu, quy tắc, tiêu chí, ví dụ và test case

Các khái niệm này liên quan nhưng phục vụ những mục đích khác nhau.

| Khái niệm | Vai trò | Ví dụ trong chức năng đăng ký khóa học |
| --- | --- | --- |
| **Yêu cầu** | Mô tả nhu cầu hoặc khả năng mà sản phẩm cần đáp ứng. | Học viên đủ điều kiện có thể đăng ký khóa học đang mở đăng ký. |
| **Quy tắc nghiệp vụ** | Nêu điều kiện hoặc chính sách chi phối hành vi. | Chỉ học viên đang hoạt động và đã hoàn thành học phần tiên quyết mới đủ điều kiện đăng ký. |
| **Tiêu chí chấp nhận** | Xác định điều kiện có thể quan sát để xác nhận yêu cầu được đáp ứng. | Khi học viên đủ điều kiện gửi yêu cầu trong thời gian đăng ký và khóa học còn chỗ, hệ thống tạo đúng một lượt đăng ký đã xác nhận. |
| **Ví dụ minh họa** | Cho thấy một trường hợp cụ thể mà quy tắc phải xử lý. | Học viên A đã hoàn thành học phần tiên quyết; khóa học còn một chỗ; yêu cầu của A được xác nhận và số chỗ còn lại thành 0. |
| **Test case** | Hướng dẫn thực hiện một phép kiểm tra với dữ liệu, bước chạy và kết quả mong đợi. | Tạo tài khoản A, đánh dấu tiên quyết đã hoàn thành, tạo khóa học còn một chỗ, gửi yêu cầu đăng ký, kiểm tra phản hồi và bản ghi trong hệ thống. |

Một yêu cầu có thể có nhiều quy tắc; mỗi quy tắc có thể cần nhiều ví dụ; một ví dụ có thể hỗ trợ nhiều test case. Tiêu chí chấp nhận xác định điều kiện để đánh giá kết quả, còn test case chỉ ra cách thu thập bằng chứng trong một lần chạy cụ thể.

Không nên biến mọi ví dụ thành một yêu cầu riêng rời rạc. Hãy ghi rõ quy tắc tổng quát, sau đó dùng ví dụ để minh họa các nhóm tình huống quan trọng. Nếu chỉ có danh sách ví dụ mà không có quy tắc, người đọc có thể tưởng rằng hệ thống chỉ cần xử lý đúng các giá trị được liệt kê.

## 3. Cấu trúc của một ví dụ có thể kiểm chứng

Một ví dụ hữu ích cần đủ thông tin để người khác hiểu và kiểm tra được. Có thể dùng khung sau:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Bối cảnh và mục tiêu | Người dùng đang cố hoàn thành việc gì? |
| Tác nhân | Ai thực hiện hoặc chịu ảnh hưởng? Vai trò và quyền của họ là gì? |
| Tiền điều kiện | Hệ thống và dữ liệu đang ở trạng thái nào trước thao tác? |
| Sự kiện hoặc hành động | Điều gì kích hoạt xử lý? |
| Dữ liệu đầu vào | Giá trị cụ thể nào được gửi hoặc được đọc? |
| Quy tắc áp dụng | Điều kiện nào quyết định kết quả? |
| Kết quả mong đợi | Phản hồi, trạng thái, dữ liệu và tác động phụ phải ra sao? |
| Ngoại lệ | Điều gì xảy ra nếu thiếu điều kiện, dữ liệu sai hoặc phụ thuộc gặp lỗi? |
| Bằng chứng | Có thể quan sát kết quả ở giao diện, API, log, cơ sở dữ liệu hay chỉ số nào? |

Ví dụ sơ lược “A đăng ký khóa học và thành công” thiếu tiền điều kiện, trạng thái khóa học, sức chứa và bằng chứng. Một mô tả tốt hơn là:

> Trước thao tác, học viên A đang hoạt động, đã hoàn thành các học phần tiên quyết và chưa đăng ký khóa học K. K đang mở đăng ký, còn đúng một chỗ và không có danh sách chờ. A gửi một yêu cầu đăng ký hợp lệ. Hệ thống tạo một lượt đăng ký được xác nhận cho A, không tạo bản ghi trùng và số chỗ còn lại trở thành 0. Kết quả được thể hiện trong phản hồi và trạng thái đăng ký có thể truy vấn sau giao dịch.

Mô tả này vẫn là một ví dụ, chưa phải toàn bộ đặc tả. Nó cung cấp đủ chi tiết để nhóm kiểm tra xem có thống nhất về điều kiện, kết quả và cách quan sát hay chưa.

### 3.1. Làm rõ từ mơ hồ bằng câu hỏi

Khi gặp từ có thể diễn giải theo nhiều cách, hãy hỏi bằng tình huống cụ thể.

| Cụm từ mơ hồ | Câu hỏi làm rõ | Kết quả cần ghi lại |
| --- | --- | --- |
| “Người dùng hợp lệ” | Vai trò nào? Tài khoản phải ở trạng thái nào? Có cần xác minh email không? | Danh sách vai trò và điều kiện tài khoản. |
| “Còn chỗ” | Chỗ đang giữ tạm có được tính không? Chỗ đã hủy có được giải phóng ngay không? | Công thức hoặc quy tắc xác định sức chứa còn lại. |
| “Trước hạn” | Thời điểm bằng đúng hạn có được chấp nhận không? Dùng múi giờ nào? | Quy tắc biên thời gian và múi giờ. |
| “Gửi thông báo” | Kênh nào, khi nào, nội dung gì, thử lại ra sao? | Sự kiện kích hoạt, kênh, nội dung và hành vi khi lỗi. |
| “Nhanh” | Đo từ đâu đến đâu, ở tải nào, bao nhiêu phần trăm yêu cầu? | Chỉ số, điều kiện đo và ngưỡng chấp nhận. |
| “Không được truy cập” | Phản hồi lỗi nào? Có tiết lộ tài nguyên tồn tại không? Có ghi log không? | Hành vi từ chối, dữ liệu được phép lộ và bằng chứng bảo mật. |

Tránh hỏi “như vậy đã rõ chưa?” vì câu trả lời “rồi” không chứng minh mọi người có cùng cách hiểu. Hãy yêu cầu mỗi bên dự đoán kết quả của một vài tình huống khác nhau rồi so sánh câu trả lời. Nếu kết quả dự đoán khác nhau, đó là dấu hiệu cần làm rõ.

## 4. Cách tạo tập ví dụ bao phủ quy tắc

Không nên chỉ chọn trường hợp dễ thành công. Một tập ví dụ tốt cần thể hiện nhiều loại tình huống khác nhau. Có thể đi theo trình tự sau:

### 4.1. Bắt đầu với trường hợp thông thường

Chọn một tình huống phổ biến, dữ liệu hợp lệ và điều kiện không có ngoại lệ. Ví dụ: học viên đủ điều kiện đăng ký một khóa học đang mở và còn nhiều chỗ. Trường hợp này giúp nhóm thống nhất luồng chính và kết quả cơ bản.

### 4.2. Thêm trường hợp không thỏa điều kiện

Thay đổi từng điều kiện để hiểu hệ thống phải từ chối khi nào. Ví dụ: tài khoản bị khóa, chưa hoàn thành tiên quyết, khóa học chưa mở hoặc đã đóng đăng ký. Mỗi trường hợp cần xác định thông báo, trạng thái dữ liệu và tác động phụ.

### 4.3. Kiểm tra giá trị biên

Những điểm ngay trước, đúng tại và ngay sau ranh giới thường làm lộ cách hiểu khác nhau. Với thời hạn đăng ký lúc 17:00:

- Yêu cầu đến lúc 16:59:59 được xử lý thế nào?
- Yêu cầu có thời điểm đúng 17:00:00 được chấp nhận hay từ chối?
- Yêu cầu đến lúc 17:00:01 được xử lý thế nào?

Nhóm phải xác định nguồn thời gian, độ chính xác của đồng hồ, múi giờ và quy tắc so sánh. Không thể để người triển khai tự đoán dấu `>` hay `>=`.

### 4.4. Xem xét trạng thái và thứ tự sự kiện

Một thao tác có thể hợp lệ ở trạng thái này nhưng không hợp lệ ở trạng thái khác. Hãy xét trường hợp người dùng bấm hai lần, gửi lại sau timeout, hủy rồi đăng ký lại, hoặc một thao tác xảy ra cùng lúc với thao tác của người khác.

Ví dụ, nếu người dùng gửi yêu cầu đăng ký nhưng mất kết nối trước khi nhận phản hồi, họ có thể gửi lại. Nhóm cần thống nhất hệ thống có nhận diện yêu cầu lặp và tránh tạo hai lượt đăng ký hay không.

### 4.5. Xem xét quyền và dữ liệu của người khác

Đừng chỉ kiểm tra vai trò có quyền. Hãy kiểm tra cả trường hợp người dùng cố truy cập tài nguyên của tài khoản khác bằng cách thay mã định danh, gửi trực tiếp API hoặc sử dụng liên kết cũ. Kết quả mong đợi cần nêu rõ dữ liệu nào bị từ chối và dữ liệu nào được phép hiển thị.

### 4.6. Xem xét phụ thuộc và điều kiện vận hành

Nếu quy trình phụ thuộc email, thanh toán, hàng đợi hoặc dịch vụ ngoài, hãy hỏi điều gì xảy ra khi phụ thuộc chậm, mất kết nối hoặc trả lỗi. Một ví dụ cụ thể giúp xác định thao tác chính có được hoàn tất, được thử lại, được đưa vào hàng đợi hay phải hoàn tác.

### 4.7. Xem xét yêu cầu chất lượng

Ví dụ cần thể hiện điều kiện đo của hiệu năng, độ tin cậy, bảo mật, khả năng sử dụng và tương thích. “Trang đăng ký phải nhanh” chưa đủ; cần mô tả loại yêu cầu, tải, số đo, ngưỡng và cách thu thập. Không nên trộn các mục tiêu chất lượng khác nhau vào một tiêu chí không thể chẩn đoán.

## 5. Ví dụ xuyên suốt: thống nhất yêu cầu đăng ký khóa học

Giả sử nhóm nhận được user story:

> Là học viên, tôi muốn đăng ký khóa học phù hợp để có thể tham gia học trong kỳ tới.

User story nêu người dùng và mục tiêu, nhưng chưa xác định đủ quy tắc. Nhóm cần làm rõ trước khi xem story là sẵn sàng để phát triển và kiểm thử.

### 5.1. Liệt kê câu hỏi trước khi viết tiêu chí

| Chủ đề | Câu hỏi cần thống nhất |
| --- | --- |
| Tài khoản | Tài khoản nào được đăng ký? Tài khoản chờ xác minh hoặc bị khóa xử lý thế nào? |
| Điều kiện học tập | Học phần tiên quyết được xác định từ đâu? Trạng thái “đã hoàn thành” gồm những trạng thái nào? |
| Thời gian | Khóa học có khoảng đăng ký riêng không? Thời điểm đóng có được tính là còn hạn không? |
| Sức chứa | Số chỗ được tính theo đăng ký đang xác nhận, đang giữ chỗ hay cả hai? |
| Trùng lặp | Một học viên có thể gửi nhiều yêu cầu cho cùng khóa học không? Gửi lại sau timeout có tạo bản ghi mới không? |
| Hết chỗ | Từ chối, đưa vào danh sách chờ hay cho phép yêu cầu giữ chỗ? |
| Đồng thời | Hai học viên cùng gửi yêu cầu khi chỉ còn một chỗ thì kết quả ra sao? |
| Phản hồi | Người dùng nhìn thấy trạng thái và lý do từ chối ở đâu? |
| Thông báo | Email hoặc thông báo trong ứng dụng được gửi khi nào? Nếu gửi thất bại thì sao? |

Các câu hỏi về chính sách cần được người có thẩm quyền nghiệp vụ xác nhận. Người phát triển hoặc kiểm thử có thể đề xuất phương án và chỉ ra rủi ro, nhưng không nên tự quyết định chính sách thay cho chủ sở hữu yêu cầu.

### 5.2. Ghi lại các quy tắc đã thống nhất

Giả sử bên nghiệp vụ xác nhận các quy tắc minh họa sau cho bài tập:

1. Chỉ tài khoản học viên đang hoạt động mới được gửi yêu cầu đăng ký.
2. Học viên phải hoàn thành tất cả học phần tiên quyết được cấu hình cho khóa học.
3. Khóa học phải ở trạng thái mở đăng ký và thời điểm xử lý phải nằm trong khoảng đăng ký đã công bố.
4. Một học viên chỉ có tối đa một lượt đăng ký đang xác nhận cho cùng khóa học.
5. Khi còn chỗ, hệ thống xác nhận đăng ký và giữ số chỗ nhất quán trong giao dịch.
6. Khi hết chỗ, hệ thống từ chối với lý do rõ ràng; ví dụ này giả định chưa có danh sách chờ.
7. Nếu yêu cầu được gửi lại, hệ thống không tạo thêm lượt đăng ký trùng.
8. Việc gửi thông báo là tác vụ phụ; lỗi gửi thông báo không làm mất một đăng ký đã được xác nhận.

Đây là tập quy tắc giả định để minh họa phương pháp. Dự án thực tế có thể có danh sách chờ, đặt chỗ tạm, thanh toán hoặc chính sách khác. Những khác biệt đó phải được ghi thành quyết định nghiệp vụ rõ ràng.

### 5.3. Viết ví dụ theo Given–When–Then

Given–When–Then (Cho–Khi–Thì) là cách trình bày một tình huống bằng ba phần:

- **Given (Cho):** bối cảnh, tiền điều kiện và dữ liệu ban đầu.
- **When (Khi):** hành động hoặc sự kiện được kiểm tra.
- **Then (Thì):** kết quả có thể quan sát và xác nhận.

Ví dụ trường hợp thành công:

```gherkin
Scenario: Học viên đủ điều kiện đăng ký khóa học còn chỗ
  Given tài khoản học viên đang hoạt động
    And học viên đã hoàn thành tất cả học phần tiên quyết
    And khóa học đang mở đăng ký và còn 2 chỗ
    And học viên chưa có lượt đăng ký đang xác nhận cho khóa học
  When học viên gửi yêu cầu đăng ký hợp lệ
  Then hệ thống tạo đúng 1 lượt đăng ký ở trạng thái CONFIRMED
    And số chỗ còn lại giảm từ 2 xuống 1
    And học viên nhìn thấy trạng thái đăng ký đã được xác nhận
```

Ví dụ trường hợp không đủ tiên quyết:

```gherkin
Scenario: Từ chối đăng ký khi chưa hoàn thành học phần tiên quyết
  Given tài khoản học viên đang hoạt động
    And học viên chưa hoàn thành một học phần tiên quyết
    And khóa học đang mở đăng ký và còn chỗ
  When học viên gửi yêu cầu đăng ký
  Then hệ thống từ chối yêu cầu với lý do chưa đủ tiên quyết
    And không tạo lượt đăng ký CONFIRMED
    And số chỗ còn lại không thay đổi
```

Ví dụ hết chỗ:

```gherkin
Scenario: Từ chối đăng ký khi khóa học đã đủ sức chứa
  Given học viên đủ điều kiện đăng ký
    And khóa học đang mở đăng ký
    And số lượt đăng ký được xác nhận bằng sức chứa tối đa
  When học viên gửi yêu cầu đăng ký
  Then hệ thống từ chối vì khóa học đã hết chỗ
    And không tạo lượt đăng ký CONFIRMED
    And số lượt đăng ký được xác nhận không vượt sức chứa
```

Ví dụ giúp thống nhất cả bối cảnh lẫn kết quả. Tuy nhiên, Given–When–Then không tự giải quyết được quy tắc còn thiếu. Nếu nhóm chưa thống nhất “đang hoạt động” nghĩa là gì thì việc viết cụm từ đó vào Given chỉ chuyển sự mơ hồ sang một định dạng khác.

### 5.4. Dùng bảng quyết định cho nhiều điều kiện

Khi kết quả phụ thuộc nhiều điều kiện, bảng quyết định giúp nhìn thấy các tổ hợp và hành động tương ứng. Với ví dụ đăng ký, xét ba điều kiện cơ bản: tài khoản hoạt động, đủ tiên quyết và còn chỗ.

| Quy tắc | Tài khoản hoạt động | Đủ tiên quyết | Còn chỗ | Kết quả |
| --- | --- | --- | --- | --- |
| R1 | Có | Có | Có | Xác nhận đăng ký nếu các điều kiện khác cũng hợp lệ. |
| R2 | Không | Có | Có | Từ chối vì tài khoản không hoạt động. |
| R3 | Có | Không | Có | Từ chối vì chưa đủ tiên quyết. |
| R4 | Có | Có | Không | Từ chối vì khóa học đã hết chỗ. |
| R5 | Không | Không | Có | Từ chối; quy tắc ưu tiên thông báo cần được xác định. |
| R6 | Có | Không | Không | Từ chối; quy tắc ưu tiên thông báo cần được xác định. |

Bảng này chỉ là phần minh họa cho các tổ hợp đáng chú ý. Với ba điều kiện Boolean có thể có tám tổ hợp; nhóm cần quyết định tổ hợp nào không thể xảy ra, tổ hợp nào phải được kiểm tra và hệ thống hiển thị một hay nhiều lý do khi có nhiều điều kiện không đạt.

Một câu hỏi thường bị bỏ sót là **thứ tự ưu tiên thông báo**. Nếu học viên vừa bị khóa tài khoản vừa chưa đủ tiên quyết, hệ thống hiển thị lý do nào? Có thể hiển thị tất cả lý do an toàn và hữu ích, hoặc chỉ một lý do theo thứ tự ưu tiên. Dù chọn phương án nào, kết quả phải nhất quán và được ghi vào tiêu chí.

### 5.5. Làm rõ ranh giới thời gian

Giả sử khoảng đăng ký được công bố từ 09:00 ngày 01/06 đến 17:00 ngày 10/06. Cụm “trong khoảng đăng ký” vẫn cần xác định hai đầu mút có bao gồm hay không.

| Thời điểm xử lý theo múi giờ đã thống nhất | Câu hỏi | Ví dụ kết quả nếu khoảng là `[bắt đầu, kết thúc)` |
| --- | --- | --- |
| 08:59:59 ngày 01/06 | Trước giờ mở? | Từ chối vì chưa mở đăng ký. |
| 09:00:00 ngày 01/06 | Đúng thời điểm mở? | Chấp nhận nếu các điều kiện khác đạt. |
| 16:59:59 ngày 10/06 | Trước thời điểm đóng? | Chấp nhận nếu các điều kiện khác đạt. |
| 17:00:00 ngày 10/06 | Đúng thời điểm đóng? | Từ chối vì đã đóng. |
| 17:00:01 ngày 10/06 | Sau thời điểm đóng? | Từ chối vì đã đóng. |

Ký hiệu `[bắt đầu, kết thúc)` nghĩa là bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc. Đây chỉ là một lựa chọn chính sách. Nếu nghiệp vụ muốn cho phép đăng ký đúng tại thời điểm kết thúc thì phải dùng quy tắc khác và nêu rõ cách xử lý độ chính xác thời gian.

Nhóm cũng phải thống nhất đồng hồ nào là nguồn quyết định: thời gian máy chủ, thời gian hệ thống nghiệp vụ hay thời gian thiết bị người dùng. Đối với thao tác quan trọng, thời gian trên máy khách thường không nên là căn cứ duy nhất vì có thể sai lệch hoặc bị thay đổi.

### 5.6. Làm rõ yêu cầu gửi lại và xử lý đồng thời

Hai tình huống có vẻ giống nhau nhưng khác bản chất:

- **Gửi lại:** cùng một người gửi lại yêu cầu vì không nhận được phản hồi. Hệ thống cần xác định yêu cầu đó đã được xử lý hay chưa để tránh tạo giao dịch trùng.
- **Đồng thời:** hai người khác nhau cùng gửi yêu cầu khi chỉ còn một chỗ. Hệ thống phải bảo đảm chỉ một giao dịch nhận được chỗ cuối.

Ví dụ gửi lại:

```gherkin
Scenario: Gửi lại yêu cầu không tạo đăng ký trùng
  Given học viên đã có một lượt đăng ký CONFIRMED cho khóa học
  When học viên gửi lại cùng yêu cầu đăng ký
  Then hệ thống trả về trạng thái đăng ký hiện có hoặc kết quả tương đương đã thống nhất
    And không tạo thêm lượt đăng ký
    And số chỗ còn lại không bị giảm lần thứ hai
```

Ví dụ đồng thời:

```gherkin
Scenario: Hai học viên tranh một chỗ cuối
  Given khóa học còn đúng 1 chỗ
    And học viên A và học viên B đều đủ điều kiện
  When A và B gửi yêu cầu đăng ký gần như đồng thời
  Then chỉ một yêu cầu được xác nhận
    And yêu cầu còn lại bị từ chối vì khóa học đã hết chỗ
    And tổng số lượt đăng ký CONFIRMED không vượt sức chứa
```

Khi thực hiện kiểm thử, cần kiểm tra trạng thái dữ liệu sau khi cả hai yêu cầu hoàn tất, không chỉ kiểm tra thông báo trả về. Ví dụ này biến một yêu cầu chung chung về “còn chỗ” thành một quy tắc có thể kiểm tra trong điều kiện cạnh tranh tài nguyên.

## 6. Chuyển ví dụ thành tiêu chí chấp nhận tốt

Tiêu chí chấp nhận là điều kiện để các bên xác nhận một yêu cầu hoặc user story đáp ứng mục tiêu đã thống nhất. Tiêu chí tốt nên có các đặc điểm:

- **Rõ nghĩa:** tránh từ chủ quan hoặc thuật ngữ chưa được định nghĩa.
- **Có thể quan sát:** nêu hành vi, dữ liệu, trạng thái hoặc chỉ số mà người kiểm thử có thể thu thập.
- **Có thể kiểm chứng:** có kết quả mong đợi và nguồn xác định kết quả đó.
- **Có phạm vi:** xác định điều kiện và giới hạn áp dụng.
- **Nhất quán:** không mâu thuẫn với quy tắc hoặc tiêu chí khác.
- **Có giá trị nghiệp vụ:** kiểm tra mục tiêu người dùng và hậu quả quan trọng, không chỉ kiểm tra chi tiết giao diện.

So sánh:

| Tiêu chí yếu | Vấn đề | Tiêu chí có thể kiểm chứng hơn |
| --- | --- | --- |
| Học viên có thể đăng ký dễ dàng. | “Dễ dàng” không có cách đo; thiếu điều kiện và kết quả. | Học viên đủ điều kiện có thể gửi yêu cầu đăng ký trong thời gian mở; hệ thống trả trạng thái xác nhận hoặc lý do từ chối theo quy tắc. |
| Trang phải tải nhanh. | Không có tải, chỉ số, ngưỡng hoặc điểm đo. | Với tải và môi trường đã thống nhất, p95 thời gian phản hồi của API danh sách khóa học không vượt quá ngưỡng đã duyệt. |
| Người khác không xem được thông tin. | “Người khác” và “thông tin” chưa được xác định. | Học viên không có quyền đối với bản ghi đăng ký không thể đọc các trường dữ liệu được bảo vệ qua giao diện hoặc API. |
| Gửi thông báo khi đăng ký thành công. | Chưa xác định sự kiện thành công, kênh và hành vi khi gửi lỗi. | Sau khi giao dịch đăng ký được xác nhận bền vững, hệ thống tạo một thông báo trong ứng dụng; lỗi gửi email không hoàn tác giao dịch đăng ký. |

### 6.1. Viết Given–When–Then dễ đọc và ổn định

Một tiêu chí theo Given–When–Then nên tập trung vào một quy tắc hoặc một kết quả chính. Tránh nhồi nhiều điều kiện không liên quan vào một Scenario dài. Nếu nhiều trường hợp chỉ khác dữ liệu, có thể dùng Scenario Outline và Examples để tránh lặp lại.

```gherkin
Scenario Outline: Từ chối đăng ký khi thời điểm nằm ngoài khoảng cho phép
  Given học viên đủ điều kiện và khóa học đang mở theo lịch đăng ký
  When yêu cầu được xử lý tại thời điểm "<thoi_diem>"
  Then hệ thống trả kết quả "<ket_qua>"
    And không tạo lượt đăng ký CONFIRMED nếu kết quả là "TU_CHOI"

Examples:
  | thoi_diem              | ket_qua  |
  | 08:59:59 ngày 01/06    | TU_CHOI  |
  | 09:00:00 ngày 01/06    | CHAP_NHAN|
  | 16:59:59 ngày 10/06    | CHAP_NHAN|
  | 17:00:00 ngày 10/06    | TU_CHOI  |
```

Trong test tự động, nên dùng định dạng ngày giờ chuẩn, múi giờ rõ và đồng hồ có thể điều khiển trong môi trường kiểm thử. Các chuỗi tiếng Việt ở bảng trên nhằm giúp người đọc hiểu ví dụ, không phải định dạng dữ liệu máy bắt buộc.

### 6.2. Không biến tiêu chí thành hướng dẫn giao diện quá chi tiết

Tiêu chí chấp nhận nên tập trung vào hành vi và giá trị. Nếu yêu cầu nghiệp vụ không bắt buộc một cách trình bày cụ thể, tránh khóa chặt màu sắc, vị trí nút hoặc tên thành phần giao diện. Những chi tiết đó có thể thuộc thiết kế giao diện và thay đổi mà không làm thay đổi hành vi nghiệp vụ.

Tuy nhiên, khi cách trình bày ảnh hưởng đến khả năng sử dụng, khả năng tiếp cận hoặc an toàn, nó cần tiêu chí riêng có thể kiểm chứng. Ví dụ, thông báo lỗi phải được liên kết với trường nhập liệu tương ứng và có thể được công nghệ hỗ trợ đọc, nếu đó là yêu cầu đã thống nhất.

## 7. Dùng ví dụ cho yêu cầu ngoài chức năng

Yêu cầu ngoài chức năng cũng cần ví dụ cụ thể. Khác biệt là kết quả thường là số đo, mức độ hoặc hành vi dưới một điều kiện vận hành thay vì chỉ một phản hồi nghiệp vụ.

### 7.1. Hiệu năng

Yêu cầu “hệ thống phản hồi nhanh” cần làm rõ:

- Chức năng hoặc điểm cuối nào được đo?
- Đo từ lúc gửi yêu cầu đến lúc nào: byte đầu tiên, phản hồi đầy đủ hay giao diện hiển thị xong?
- Tải đồng thời và kích thước dữ liệu là bao nhiêu?
- Dùng p50, p95, p99 hay thời gian trung bình?
- Môi trường, cache, thời gian làm nóng và thời lượng đo ra sao?
- Tỷ lệ lỗi tối đa là bao nhiêu?

Ví dụ tiêu chí:

> Trong môi trường kiểm thử hiệu năng đã cấu hình theo hồ sơ tải được duyệt, với 300 phiên người dùng đồng thời và dữ liệu khóa học có kích thước đại diện, p95 thời gian phản hồi của API danh sách khóa học không vượt quá 1,5 giây trong giai đoạn đo ổn định; tỷ lệ phản hồi lỗi máy chủ dưới 1%.

Con số trong ví dụ là giả định để minh họa. Nhóm phải xác định ngưỡng từ nhu cầu người dùng, dữ liệu sử dụng, hạ tầng và cam kết dịch vụ. Một báo cáo đo không có cấu hình tải và môi trường đi kèm khó dùng làm bằng chứng.

### 7.2. Bảo mật

Yêu cầu “chỉ chủ tài khoản được xem đăng ký” nên có ví dụ về cả người có quyền và không có quyền:

- Học viên A truy cập bản ghi đăng ký của A: hệ thống trả dữ liệu được phép xem.
- Học viên A thay mã bản ghi bằng mã của B: hệ thống từ chối và không tiết lộ trường dữ liệu được bảo vệ.
- Nhân viên đào tạo có quyền phù hợp truy cập trong phạm vi được giao: hệ thống cho phép theo chính sách vai trò.
- Tài khoản đã bị thu hồi quyền tiếp tục dùng một phiên cũ: hệ thống áp dụng quy tắc hết hiệu lực phiên đã thống nhất.

Ví dụ phải nêu cả giao diện và API nếu cả hai đều có thể truy cập dữ liệu. Chỉ ẩn nút trên giao diện không đủ để chứng minh quyền truy cập được bảo vệ.

### 7.3. Độ tin cậy và phục hồi

Yêu cầu “đăng ký không bị mất khi dịch vụ thông báo lỗi” cần chỉ rõ ranh giới giao dịch. Ví dụ: sau khi đăng ký được lưu bền vững, dịch vụ email ngừng hoạt động; lượt đăng ký vẫn ở trạng thái CONFIRMED, thông báo được lưu vào hàng đợi hoặc cơ chế thử lại theo chính sách, và không tạo thêm đăng ký khi gửi lại thông báo.

### 7.4. Khả năng sử dụng và tiếp cận

Thay “quy trình đăng ký phải dễ dùng” bằng một kịch bản quan sát được: người tham gia thuộc nhóm người dùng mục tiêu được giao hoàn thành tác vụ đăng ký trong môi trường thử nghiệm; nhóm ghi nhận tỷ lệ hoàn thành, thời gian, lỗi thao tác và các điểm người dùng cần trợ giúp. Nếu có yêu cầu tiếp cận, hãy xác định tiêu chí cụ thể như điều hướng bàn phím, tên truy cập cho thành phần điều khiển, thứ tự focus và khả năng đọc thông báo lỗi.

Không nên tự đặt chỉ số sử dụng mà không thống nhất phương pháp. Kết quả phụ thuộc nhóm người tham gia, mức quen thuộc, thiết bị, tác vụ và cách tổ chức buổi thử nghiệm.

## 8. Tổ chức buổi làm rõ yêu cầu bằng ví dụ

Một buổi làm rõ ngắn có thể tạo ra kết quả hữu ích nếu chuẩn bị đúng người và tập trung vào quyết định.

### 8.1. Thành phần tham gia

- **Đại diện nghiệp vụ hoặc Product Owner:** giải thích mục tiêu, quy tắc và quyết định chính sách.
- **Người phát triển:** chỉ ra điều kiện kỹ thuật, trạng thái, tích hợp và những điểm có nhiều cách triển khai.
- **Người kiểm thử:** tìm trường hợp biên, ngoại lệ, dữ liệu và cách thu thập bằng chứng.
- **Người dùng hoặc chuyên gia miền nghiệp vụ:** xác nhận quy trình có phản ánh công việc thực tế hay không khi cần.

Không phải buổi nào cũng cần đông người. Cần có người hiểu nghiệp vụ và người có thể đánh giá tính khả thi, kiểm chứng của tiêu chí.

### 8.2. Quy trình đề xuất

1. **Nêu mục tiêu:** xác định người dùng cần hoàn thành việc gì và vì sao.
2. **Đọc yêu cầu hiện tại:** đánh dấu từ mơ hồ, điều kiện chưa định nghĩa và thuật ngữ có nhiều nghĩa.
3. **Đưa ra trường hợp thông thường:** thống nhất dữ liệu đầu vào, hành động và kết quả mong đợi.
4. **Thay đổi từng điều kiện:** tạo ví dụ không hợp lệ, biên, trạng thái khác và tình huống đồng thời.
5. **Đối chiếu dự đoán:** mỗi người nêu kết quả hệ thống nên có; mọi điểm bất đồng được ghi thành câu hỏi cần quyết định.
6. **Chốt quy tắc:** người có thẩm quyền xác nhận chính sách; nhóm ghi lại giả định chưa được quyết định.
7. **Viết tiêu chí:** chuyển kết quả thành câu có thể quan sát hoặc kịch bản Given–When–Then.
8. **Kiểm tra tính kiểm thử:** xác định test basis, dữ liệu, oracle, môi trường và bằng chứng.
9. **Rà soát truy vết:** liên kết yêu cầu, quy tắc, ví dụ và test case dự kiến.

### 8.3. Example Mapping

Example Mapping là một kỹ thuật thảo luận trực quan thường dùng để phân rã một user story thành các nhóm thông tin:

- **Story:** mục tiêu hoặc câu chuyện đang được làm rõ.
- **Rules:** các quy tắc nghiệp vụ chi phối hành vi.
- **Examples:** tình huống cụ thể minh họa từng quy tắc.
- **Questions:** câu hỏi chưa có câu trả lời hoặc cần người có thẩm quyền quyết định.

Ví dụ bản ghi dạng văn bản:

```text
STORY
Học viên đăng ký khóa học phù hợp.

RULES
R1: Tài khoản phải đang hoạt động.
R2: Học viên phải hoàn thành học phần tiên quyết.
R3: Khóa học phải đang trong thời gian mở đăng ký.
R4: Không được vượt sức chứa và không tạo đăng ký trùng.

EXAMPLES
E1: Đủ điều kiện, còn chỗ -> xác nhận đăng ký.
E2: Thiếu tiên quyết -> từ chối, không trừ chỗ.
E3: Đúng thời điểm đóng -> kết quả theo quy tắc biên đã chốt.
E4: Hai người tranh chỗ cuối -> tối đa một người được xác nhận.
E5: Gửi lại cùng yêu cầu -> không tạo bản ghi trùng.

QUESTIONS
Q1: Có danh sách chờ khi hết chỗ không?
Q2: Thời điểm đóng đăng ký có được bao gồm không?
Q3: Nếu có nhiều lý do từ chối, hiển thị một hay tất cả?
```

Kỹ thuật này giúp nhóm nhìn thấy quy tắc chưa có ví dụ và ví dụ chưa có quy tắc giải thích. Câu hỏi chưa giải quyết phải có người phụ trách và thời điểm cần trả lời; không nên âm thầm chuyển chúng thành giả định của lập trình viên.

## 9. Từ ví dụ đến test case và bằng chứng

Khi yêu cầu đã được làm rõ, người kiểm thử có thể chuyển ví dụ thành test case. Tuy nhiên, không nên sao chép máy móc một ví dụ thành một test case mà bỏ qua kỹ thuật thiết kế.

Ví dụ “khóa học còn một chỗ” gợi ý kiểm tra giá trị biên của sức chứa. Từ quy tắc tổng quát, có thể tạo các trường hợp:

| Số chỗ còn lại trước yêu cầu | Hành vi cần kiểm tra | Điểm cần xác nhận |
| --- | --- | --- |
| Nhiều hơn 1 | Đăng ký hợp lệ được xác nhận. | Số chỗ giảm đúng một. |
| Đúng 1 | Đăng ký hợp lệ được xác nhận. | Sau giao dịch, không còn chỗ. |
| 0 | Yêu cầu bị từ chối theo chính sách hết chỗ. | Không tạo đăng ký xác nhận. |
| Giá trị không hợp lệ trong dữ liệu | Hệ thống xử lý an toàn và phát hiện bất nhất. | Không âm thầm chấp nhận dữ liệu sai. |

Ví dụ giúp xác định các lớp và ranh giới; test case cụ thể bổ sung tiền điều kiện, dữ liệu, bước chạy và kết quả mong đợi. Người kiểm thử có thể áp dụng phân vùng tương đương, phân tích giá trị biên, bảng quyết định, chuyển trạng thái hoặc kiểm thử tổ hợp tùy cấu trúc quy tắc.

### 9.1. Ma trận truy vết đơn giản

Ma trận truy vết cho biết yêu cầu nào đã có ví dụ, test case và bằng chứng. Một cấu trúc tối thiểu:

| ID yêu cầu | Quy tắc | Ví dụ | Test case | Bằng chứng / trạng thái |
| --- | --- | --- | --- | --- |
| REQ-ENR-01 | Chỉ tài khoản hoạt động được đăng ký. | E1, E6 | TC-ENR-ACTIVE, TC-ENR-LOCKED | Kết quả API và trạng thái bản ghi |
| REQ-ENR-02 | Phải đủ tiên quyết. | E1, E2 | TC-ENR-PREREQ-PASS, TC-ENR-PREREQ-FAIL | Dữ liệu học tập và phản hồi |
| REQ-ENR-03 | Phải trong khoảng đăng ký. | E3 | TC-ENR-TIME-BOUNDARY | Thời điểm xử lý và kết quả |
| REQ-ENR-04 | Không vượt sức chứa. | E4 | TC-ENR-CAPACITY, TC-ENR-CONCURRENT | Bản ghi đăng ký và số chỗ sau giao dịch |
| REQ-ENR-05 | Không tạo đăng ký trùng. | E5 | TC-ENR-RETRY | Số lượng bản ghi và phản hồi gửi lại |

Tên ID trong bảng là ví dụ minh họa. Dự án nên dùng quy ước định danh thống nhất và liên kết đến nguồn yêu cầu thật.

Ma trận giúp trả lời các câu hỏi:

- Yêu cầu quan trọng nào chưa có ví dụ hoặc test case?
- Ví dụ nào chưa được giải thích bởi quy tắc đã thống nhất?
- Test case nào không còn liên kết với yêu cầu hiện hành?
- Bằng chứng nào đã được thu thập trên phiên bản và môi trường nào?
- Rủi ro nào còn lại vì chưa có dữ liệu, môi trường hoặc cách kiểm chứng?

Không nên chỉ đếm số lượng test case. Một yêu cầu rủi ro cao có thể cần nhiều ví dụ và nhiều loại kiểm thử; một yêu cầu đơn giản có thể được kiểm tra bằng ít test case. Độ bao phủ phải phản ánh mức rủi ro và phạm vi kiểm chứng, không phải số lượng tài liệu.

### 9.2. Xác định test oracle

Ví dụ chỉ có giá trị kiểm thử khi kết quả mong đợi có căn cứ. Test oracle có thể là:

- Quy tắc nghiệp vụ đã được người có thẩm quyền xác nhận.
- Tiêu chí chấp nhận hoặc hợp đồng API đã duyệt.
- Phép tính độc lập hoặc dữ liệu tham chiếu đã được kiểm tra.
- Trạng thái và bất biến dữ liệu đã được xác định.
- Chỉ số và ngưỡng trong yêu cầu chất lượng.
- Đánh giá của người dùng hoặc chuyên gia theo phương pháp đã thống nhất.

Không nên suy ra kết quả mong đợi chỉ bằng cách quan sát phần mềm đang kiểm thử. Nếu cùng một logic sai được dùng để tạo dữ liệu tham chiếu và tính kết quả thực tế, kiểm thử có thể không phát hiện được lỗi.

## 10. Ghi nhận giả định, câu hỏi và quyết định

Trong quá trình làm rõ, không phải câu hỏi nào cũng có thể trả lời ngay. Nhóm cần phân biệt ba loại thông tin:

- **Quyết định đã xác nhận:** chính sách hoặc hành vi đã được người có thẩm quyền thống nhất.
- **Giả định tạm thời:** điều nhóm đang tạm dùng để tiếp tục công việc, nhưng chưa được xác nhận.
- **Câu hỏi mở:** vấn đề cần trả lời trước một mốc hoặc trước khi kiểm thử có thể kết luận.

Ví dụ sổ quyết định:

| ID | Vấn đề | Trạng thái | Người xác nhận / phụ trách | Tác động nếu chưa giải quyết |
| --- | --- | --- | --- | --- |
| DEC-01 | Khoảng đăng ký có bao gồm thời điểm kết thúc không? | Đã xác nhận: không bao gồm | Chủ sản phẩm | Test biên thời gian |
| ASSUMP-02 | Tạm giả định không có danh sách chờ. | Chưa xác nhận | Đại diện nghiệp vụ | Luồng hết chỗ có thể phải thay đổi |
| Q-03 | Khi nhiều điều kiện không đạt, hiển thị một hay nhiều lý do? | Câu hỏi mở | Chủ sản phẩm | Tiêu chí và kiểm thử thông báo |

Khi ghi quyết định, nên lưu ngày xác nhận, phiên bản yêu cầu, lý do và các phần bị ảnh hưởng. Một quyết định thay đổi cần dẫn đến rà soát ví dụ, tiêu chí, test case, dữ liệu và tự động hóa liên quan.

Không nên biến giả định thành sự thật chỉ vì nó đã xuất hiện trong nhiều tài liệu. Nếu chưa có người xác nhận, hãy giữ nhãn “chưa xác nhận” để người đọc biết giới hạn của kết luận.

## 11. Xử lý ví dụ mâu thuẫn và thay đổi yêu cầu

Hai ví dụ có thể đưa ra kết quả khác nhau cho những tình huống tưởng như giống nhau. Đừng chọn một ví dụ theo cảm tính. Hãy:

1. So sánh tiền điều kiện và dữ liệu để tìm điểm khác biệt.
2. Kiểm tra xem chúng có áp dụng hai quy tắc hoặc hai phiên bản yêu cầu khác nhau không.
3. Xác định nguồn yêu cầu có thẩm quyền và người chịu trách nhiệm quyết định.
4. Ghi lại quy tắc được chọn, ví dụ nào cần sửa và lý do.
5. Cập nhật tiêu chí chấp nhận, test case và ma trận truy vết.
6. Đánh giá tác động đến dữ liệu, API, tích hợp, tài liệu và bộ kiểm thử tự động.

Ví dụ: một tài liệu nói thời điểm kết thúc đăng ký được chấp nhận, trong khi một ví dụ khác từ chối đúng thời điểm đó. Đây là mâu thuẫn về quy tắc biên, không nên giải quyết bằng cách để từng nhóm tự chọn. Chủ sở hữu nghiệp vụ cần xác nhận một chính sách, sau đó tất cả tài liệu và kiểm thử phải phản ánh chính sách đó.

Khi yêu cầu thay đổi, ví dụ cũ có thể trở nên sai hoặc thiếu. Hãy quản lý chúng như một phần của cơ sở kiểm thử: gắn phiên bản hoặc liên kết đến yêu cầu, xem xét ví dụ khi thay đổi chính sách và loại bỏ hoặc đánh dấu rõ các trường hợp đã lỗi thời. Không xóa lịch sử quyết định nếu lịch sử đó cần thiết để hiểu vì sao hành vi thay đổi.

## 12. Những lỗi thường gặp khi dùng ví dụ

- **Chỉ đưa ví dụ thành công:** luồng chính được hiểu nhưng điều kiện từ chối, ngoại lệ và biên bị bỏ qua.
- **Ví dụ không có dữ liệu cụ thể:** câu “một học viên đủ điều kiện” vẫn che giấu việc thế nào là đủ điều kiện.
- **Không ghi tiền điều kiện:** người đọc không biết trạng thái ban đầu, dẫn đến kết quả khác nhau khi thực hiện.
- **Không nêu kết quả quan sát:** chỉ mô tả hành động mà không nói trạng thái dữ liệu hoặc phản hồi mong đợi.
- **Nhầm ví dụ với toàn bộ đặc tả:** vài tình huống minh họa không bao phủ mọi trường hợp của quy tắc.
- **Để ví dụ tự quyết định chính sách:** người viết ví dụ không có thẩm quyền có thể vô tình áp đặt một quy tắc chưa được duyệt.
- **Dùng Given–When–Then để che sự mơ hồ:** định dạng đẹp không làm thuật ngữ chưa định nghĩa trở nên rõ ràng.
- **Bỏ qua thời gian và đồng thời:** những tình huống xảy ra gần ranh giới hoặc cùng lúc thường bị bỏ sót.
- **Không cập nhật sau thay đổi:** tiêu chí và test case tiếp tục kiểm tra một chính sách đã lỗi thời.
- **Không liên kết với bằng chứng:** nhóm có ví dụ nhưng không biết đã kiểm tra trên phiên bản, dữ liệu và môi trường nào.

## 13. Bài tập thực hành

Một nhóm nhận được yêu cầu: “Học viên có thể hủy đăng ký trước khi khóa học bắt đầu và được hoàn tiền phù hợp.” Hãy làm rõ yêu cầu bằng ví dụ.

Trước khi viết tiêu chí, hãy xác định các câu hỏi:

1. Trạng thái đăng ký nào được phép hủy?
2. “Trước khi khóa học bắt đầu” tính theo giờ nào và múi giờ nào?
3. Hủy đúng thời điểm bắt đầu có được chấp nhận không?
4. Mức hoàn tiền phụ thuộc thời điểm hủy, loại khóa học hay trạng thái thanh toán?
5. Nếu thanh toán đang chờ hoặc đã được hoàn một phần thì xử lý ra sao?
6. Nếu yêu cầu hoàn tiền tới cổng thanh toán thất bại thì trạng thái đăng ký thế nào?
7. Nếu người dùng gửi yêu cầu hủy nhiều lần, có tạo nhiều giao dịch hoàn tiền không?

Một tập ví dụ ban đầu có thể gồm:

| Tình huống | Dữ liệu cần xác định | Kết quả cần thống nhất |
| --- | --- | --- |
| Hủy trước thời điểm bắt đầu đủ xa | Thời điểm hủy, loại khóa học, số tiền đã thanh toán | Có được hủy không và tỷ lệ hoàn tiền là bao nhiêu? |
| Hủy sát thời điểm bắt đầu | Thời điểm đúng trước ranh giới | Chính sách hoàn tiền có thay đổi theo mốc không? |
| Hủy đúng thời điểm bắt đầu | Timestamp và múi giờ | Được chấp nhận hay bị từ chối? |
| Hủy sau khi khóa học bắt đầu | Trạng thái khóa học | Có cho hủy, bảo lưu hay cần quy trình khác? |
| Thanh toán chưa hoàn tất | Trạng thái giao dịch | Có cần tạo hoàn tiền không? |
| Cổng thanh toán lỗi | Mã lỗi và trạng thái giao dịch | Đăng ký có chuyển sang trạng thái đã hủy không? Có thử lại hoàn tiền không? |
| Gửi yêu cầu hủy lặp | Cùng mã yêu cầu hoặc cùng đăng ký | Có tránh hoàn tiền hai lần không? |

Ví dụ Given–When–Then cho một trường hợp cần được nghiệp vụ xác nhận:

```gherkin
Scenario: Gửi lại yêu cầu hủy không hoàn tiền hai lần
  Given đăng ký đã được hủy và giao dịch hoàn tiền đã được ghi nhận
  When học viên gửi lại cùng yêu cầu hủy
  Then hệ thống trả về kết quả hủy hiện có
    And không tạo thêm giao dịch hoàn tiền
    And tổng số tiền hoàn không vượt số tiền đủ điều kiện hoàn
```

Điểm quan trọng của bài tập không phải đoán tỷ lệ hoàn tiền. Người học phải nhận ra đây là chính sách nghiệp vụ cần được xác nhận, liệt kê các trường hợp cần ví dụ và nêu rõ kết quả nào phải được kiểm chứng.

## 14. Checklist trước khi chốt yêu cầu

Trước khi chuyển yêu cầu sang phát triển và kiểm thử, hãy kiểm tra:

- [ ] Mục tiêu, tác nhân và phạm vi của yêu cầu đã rõ.
- [ ] Thuật ngữ quan trọng đã được định nghĩa hoặc liên kết đến nguồn định nghĩa.
- [ ] Các quy tắc nghiệp vụ có điều kiện và kết quả cụ thể.
- [ ] Có ví dụ thông thường, thất bại, biên, trạng thái và tình huống rủi ro cao.
- [ ] Mỗi ví dụ có bối cảnh, tiền điều kiện, hành động, dữ liệu và kết quả mong đợi.
- [ ] Các điểm về thời gian, múi giờ, đồng thời, gửi lại và quyền truy cập đã được xem xét khi liên quan.
- [ ] Tiêu chí chấp nhận có thể quan sát, kiểm chứng và không mâu thuẫn.
- [ ] Người có thẩm quyền đã xác nhận chính sách; giả định và câu hỏi mở được gắn nhãn.
- [ ] Test oracle và cách thu thập bằng chứng đã được xác định.
- [ ] Yêu cầu, quy tắc, ví dụ, test case và kết quả có liên kết truy vết.
- [ ] Thay đổi yêu cầu có cách cập nhật ví dụ và kiểm thử liên quan.

## Kết luận

Ví dụ cụ thể là công cụ để biến cách hiểu ngầm thành tình huống mà các bên có thể cùng xem xét. Một ví dụ có giá trị phải nêu bối cảnh, điều kiện, dữ liệu, hành động và kết quả quan sát được; tập ví dụ cần có cả trường hợp thông thường, không hợp lệ, biên và tình huống rủi ro. Từ những ví dụ đã được xác nhận, nhóm có thể viết tiêu chí chấp nhận, thiết kế test case và tạo ma trận truy vết. Khi lưu rõ quyết định, giả định và câu hỏi mở, nhóm giảm nguy cơ mỗi vai trò tự diễn giải yêu cầu theo một cách khác nhau và có được bằng chứng kiểm thử gắn với nhu cầu thực tế.

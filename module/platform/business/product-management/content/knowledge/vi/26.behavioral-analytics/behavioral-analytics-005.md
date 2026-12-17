# Phân đoạn dữ liệu theo nhóm khách hàng, thiết bị và kênh tiếp cận

> **Trọng tâm bài học:** Phân đoạn để tìm đúng nhóm người dùng cần điều tra và chọn hành động sản phẩm có bằng chứng, thay vì xếp hạng các nhóm chỉ bằng tỷ lệ chung. **Nguyên tắc cốt lõi:** Giữ nhất quán đơn vị phân tích, mẫu số, cửa sổ quan sát và thời điểm gán nhóm; luôn kiểm tra cơ cấu trước khi diễn giải chênh lệch và không đồng nhất tương quan với nguyên nhân.

## Mục tiêu học tập

- Phân biệt chiều phân đoạn, phân đoạn và cohort; nhận diện nhóm chồng lấn trước khi cộng số người.
- Thiết kế hợp đồng đo lường có đơn vị, tập đủ điều kiện, cửa sổ kích hoạt và thời điểm gán thuộc tính rõ ràng.
- Tính tỷ lệ theo nhóm khách hàng, thiết bị và kênh; phân biệt điểm phần trăm với thay đổi tương đối.
- Kiểm chứng ảnh hưởng của cơ cấu bằng bảng chéo và trọng số chung, đồng thời nêu giới hạn của kết luận quan sát.
- Xử lý người đổi thiết bị, nhóm `unknown`, cohort chưa trưởng thành và trường hợp không quan sát được kết quả.
- Chuyển phát hiện thành bản tóm tắt quyết định, bước kiểm chứng tiếp theo và điều kiện chia sẻ dữ liệu an toàn.

Tỷ lệ kích hoạt chung giảm không cho biết sản phẩm vừa khó dùng hơn hay đơn giản là có thêm nhiều người dùng mới trên thiết bị di động. Một kênh có tỷ lệ chuyển đổi cao cũng chưa chắc mang lại trải nghiệm tốt hơn: kênh đó có thể thu hút chủ yếu những khách hàng vốn dễ chuyển đổi.

Trong quản lý sản phẩm, phân đoạn dữ liệu giúp xác định **ai đang gặp vấn đề, trong hoàn cảnh nào và vấn đề lớn đến đâu**. Kết quả phải hỗ trợ một quyết định như chọn nhóm để nghiên cứu, ưu tiên sửa một bước trong hành trình, điều chỉnh thông điệp định vị hoặc kiểm chứng lại giả thuyết thu hút khách hàng. Một bảng có nhiều bộ lọc nhưng không thay đổi được quyết định chưa phải là một phân tích hữu ích.

## 1. Phân đoạn là gì và cần phân biệt điều gì?

**Phân đoạn dữ liệu** là chia hoặc gắn nhãn tập quan sát theo những đặc điểm có ý nghĩa, sau đó tính và so sánh cùng một chỉ số giữa các nhóm. Ba chiều thường dùng trong phân tích hành vi là:

| Chiều phân đoạn | Ví dụ giá trị | Câu hỏi sản phẩm |
|---|---|---|
| Nhóm khách hàng | Cá nhân, nhóm nhỏ, doanh nghiệp | Nhóm nào chưa nhận được giá trị cốt lõi? |
| Thiết bị | Điện thoại, máy tính bảng, máy tính | Bối cảnh sử dụng nào có nhiều trở ngại? |
| Kênh tiếp cận | Tìm kiếm tự nhiên, quảng cáo trả phí, giới thiệu | Những nguồn tiếp cận khác nhau mang đến hành vi nào? |

Cần tách ba khái niệm:

- **Chiều phân đoạn** là thuộc tính dùng để chia dữ liệu, chẳng hạn loại thiết bị.
- **Phân đoạn** là một nhóm được xác định bằng điều kiện, chẳng hạn người đăng ký trên điện thoại từ kênh giới thiệu.
- **Cohort** là nhóm gắn với một sự kiện hoặc mốc thời gian chung, chẳng hạn những người đăng ký trong cùng một tuần. Có thể tiếp tục phân đoạn cohort đó theo thiết bị hoặc kênh.

Phân đoạn có thể loại trừ lẫn nhau hoặc chồng lấn. Mỗi người chỉ thuộc một nhóm `device_at_signup` nếu quy tắc chọn thiết bị tại đăng ký là duy nhất. Ngược lại, một người có thể vừa dùng tính năng A vừa dùng tính năng B. Không cộng số người của hai nhóm sử dụng tính năng để suy ra tổng người dùng khi chưa xử lý phần giao nhau.

Một persona dùng trong nghiên cứu cũng không tự động trở thành một phân đoạn đo được. Muốn phân tích persona “trưởng nhóm bận rộn”, nhóm sản phẩm cần định nghĩa dấu hiệu quan sát được, cách thu thập và giới hạn của dấu hiệu đó. Không suy ra nhu cầu hoặc động cơ chắc chắn chỉ từ một vài sự kiện click.

## 2. Bắt đầu từ quyết định, không bắt đầu từ danh sách bộ lọc

Trước khi mở công cụ phân tích, viết một câu theo mẫu:

> Tôi cần quyết định **[việc sẽ làm]**, nên muốn biết **[chỉ số/hành vi]** khác nhau thế nào giữa **[các nhóm]**, trong **[tập đủ điều kiện và khoảng quan sát]**.

Ví dụ:

> Tôi cần chọn nơi cải thiện luồng tạo công việc đầu tiên, nên muốn biết tỷ lệ kích hoạt trong bảy ngày của người dùng mới khác nhau thế nào theo loại khách hàng, thiết bị đăng ký và kênh thu hút.

Câu hỏi này tốt hơn “hãy phân tích tất cả các chiều” vì giới hạn được hành vi, đối tượng và quyết định. Có thể đặt trước giả thuyết: người mới trên điện thoại cần nhiều bước nhập liệu hơn nên ít hoàn thành tác vụ đầu tiên. Dữ liệu phân đoạn sẽ giúp xác định nơi cần điều tra, chưa đủ để xác nhận nguyên nhân đó.

Không nhất thiết phân tích mọi tổ hợp ngay từ đầu. Nếu có 5 nhóm khách hàng, 4 loại thiết bị và 8 kênh thì đã có 160 ô trước khi tách thêm thời gian. Càng chia nhỏ, mỗi ô càng ít quan sát và càng dễ xuất hiện những chênh lệch ngẫu nhiên.

Một trình tự hợp lý:

1. Xem chỉ số chung và chất lượng dữ liệu.
2. Tách từng chiều liên quan đến giả thuyết.
3. Kiểm tra cơ cấu của các nhóm có khác nhau không.
4. Chỉ mở các tổ hợp cần thiết để phân biệt những cách giải thích cạnh tranh.
5. Ghi nhận điều gì vẫn chưa thể kết luận và chọn bước kiểm chứng tiếp theo.

## 3. Lập hợp đồng đo lường trước khi so sánh

Hai tỷ lệ có cùng tên trên biểu đồ vẫn có thể không so sánh được nếu một bên đếm phiên, bên kia đếm người hoặc có thời gian quan sát khác nhau.

Giả sử sản phẩm minh họa là một ứng dụng quản lý công việc. Toàn bộ số liệu trong bài là **dữ liệu giả định phục vụ học tập**, không phải chuẩn ngành hay số liệu của một doanh nghiệp thực tế. Nhóm chọn định nghĩa sau:

| Thành phần | Quy ước trong ví dụ |
|---|---|
| Câu hỏi | Người mới hoàn thành công việc đầu tiên trong bảy ngày hay không? |
| Đơn vị phân tích | Một người dùng, nhận diện bằng `user_id` đã xử lý trùng lặp theo quy tắc của sản phẩm |
| Tập đủ điều kiện | Người đăng ký mới trong tuần A, không gồm tài khoản thử nghiệm nội bộ và tài khoản đã được xác định là tự động |
| Mốc bắt đầu | Thời điểm đăng ký thành công `signup_at` |
| Kích hoạt | Có ít nhất một sự kiện hoàn thành công việc hợp lệ trong khoảng từ `signup_at`, bao gồm mốc đầu, đến trước `signup_at + 168 giờ` |
| Độ trưởng thành dữ liệu | Chỉ phân tích khi mọi người trong tuần A đã có đủ 168 giờ theo dõi và đã qua độ trễ nhập dữ liệu đã thỏa thuận |
| Thời gian | Lưu và tính theo UTC; ghi rõ nếu báo cáo hiển thị theo múi giờ khác |
| Gán chiều | Loại khách hàng và thiết bị tại đăng ký; kênh theo quy tắc first-touch được định nghĩa ở phần dưới |
| Chỉ số phụ | Số người đủ điều kiện, số người kích hoạt, tỷ lệ thiếu thuộc tính và các bước chính của luồng |

Với phân đoạn S:

```text
N(S) = số người dùng đủ điều kiện thuộc S
A(S) = số người trong N(S) có ít nhất một lần kích hoạt hợp lệ
Tỷ lệ kích hoạt(S) = A(S) / N(S)
```

Khi `N(S) = 0`, kết quả là không xác định, không hiển thị như 0%. Một người hoàn thành năm công việc vẫn chỉ đóng góp một người vào tử số kích hoạt. Nếu sự kiện xảy ra đúng mốc kết thúc 168 giờ thì không thuộc cửa sổ này, do quy ước cận trên mở.

Nếu câu hỏi liên quan đến doanh nghiệp, có thể cần đổi đơn vị thành workspace hoặc tài khoản doanh nghiệp. Một công ty có 200 thành viên không nên tự động nặng gấp 200 lần một công ty có một thành viên khi đang trả lời câu hỏi “bao nhiêu doanh nghiệp đã kích hoạt”. Việc chọn đơn vị cần đi trước phép tính.

Người chưa có đủ bảy ngày theo dõi không được mặc định là không kích hoạt. Có thể chờ cohort trưởng thành hoặc xây dựng báo cáo theo một cửa sổ ngắn hơn, nhưng phải áp dụng nhất quán cho mọi nhóm và đổi nhãn chỉ số tương ứng.

## 4. Phân đoạn theo nhóm khách hàng

### 4.1. Chọn thuộc tính liên quan đến giá trị sản phẩm

Không phải thuộc tính nào có sẵn cũng đáng dùng. Hãy ưu tiên đặc điểm có thể giải thích nhu cầu hoặc cách nhận giá trị:

- **Vai trò:** người tạo workspace, thành viên được mời, quản trị viên.
- **Quy mô sử dụng:** cá nhân, nhóm nhỏ, tổ chức lớn, với ngưỡng phân nhóm được công bố.
- **Trường hợp sử dụng:** quản lý công việc cá nhân, phối hợp dự án, quản lý yêu cầu khách hàng.
- **Quan hệ với sản phẩm:** người mới, người quay lại, khách hàng hiện hữu.
- **Gói dịch vụ tại mốc đo:** miễn phí, dùng thử, trả phí.

Các thuộc tính này trả lời những câu hỏi khác nhau. “Trả phí” không phải là một nhu cầu; “quản trị viên” cũng không phải là một mức độ thành thạo. Khi dùng dấu hiệu thay thế cho nhu cầu, phải ghi rõ đó là dấu hiệu thay thế và kiểm chứng bằng nghiên cứu khách hàng.

Ví dụ, nếu khách hàng cá nhân kích hoạt tốt nhưng nhóm nhỏ kích hoạt thấp, có thể cần xem lại bước mời thành viên hoặc cách giải thích giá trị cộng tác. Chưa nên quyết định loại bỏ phân khúc nhóm nhỏ khi chưa kiểm tra chất lượng dữ liệu, độ lớn cơ hội và mức phù hợp với định vị sản phẩm.

### 4.2. Cố định thời điểm của thuộc tính

Một khách hàng có thể đổi gói, đổi vai trò và tăng quy mô đội ngũ. Chọn thuộc tính tùy câu hỏi:

- Muốn biết ai đã đi vào luồng đăng ký: dùng `plan_at_signup`, `role_at_signup` hoặc giá trị được ghi nhận tại mốc bắt đầu.
- Muốn mô tả cơ cấu hiện tại: dùng gói hoặc vai trò hiện tại, kèm thời điểm chụp dữ liệu.
- Muốn biết hành vi sau khi đổi gói: lấy thời điểm đổi gói làm mốc cho phân tích riêng.

Không dùng gói trả phí hiện tại để khẳng định rằng “người trả phí vốn kích hoạt tốt hơn ngay từ đầu”. Kích hoạt có thể xảy ra trước và góp phần dẫn đến việc nâng cấp. Dùng một kết quả xảy ra sau để phân nhóm cho kết quả trước đó dễ tạo diễn giải ngược chiều.

Tương tự, chia nhóm “đã mời đồng đội” và “chưa mời đồng đội” để so sánh chính tỷ lệ mời đồng đội chỉ tái mô tả định nghĩa của nhóm. Nếu muốn biết việc mời đồng đội có liên quan đến duy trì sử dụng sau này không, cần xác định giai đoạn hình thành nhóm trước, rồi đo kết quả trong giai đoạn sau mà mọi nhóm đều có cơ hội quan sát tương đương.

## 5. Phân đoạn theo thiết bị

### 5.1. Thiết bị phải gắn với một thời điểm hoặc một sự kiện

Có ít nhất ba cách phân tích khác nhau:

| Cách gán | Ý nghĩa | Điểm cần lưu ý |
|---|---|---|
| Thiết bị tại đăng ký | Bối cảnh người dùng bắt đầu hành trình | Người đó có thể kích hoạt trên thiết bị khác |
| Thiết bị tại từng sự kiện | Bước nào trên loại thiết bị nào có vấn đề | Cần nối hành trình đúng người và đúng thứ tự |
| Tập thiết bị trong kỳ | Chỉ di động, chỉ máy tính, nhiều thiết bị | Đây là phân nhóm dựa trên hành vi trong cả kỳ, không phải thuộc tính ban đầu |

Không lấy người bắt đầu trên điện thoại làm mẫu số rồi chỉ đếm người hoàn thành trên điện thoại trong tử số nếu chỉ số được gọi là “kích hoạt của người đăng ký trên điện thoại”. Theo định nghĩa ở phần 3, người bắt đầu trên điện thoại và hoàn thành trên máy tính vẫn được tính là kích hoạt cho nhóm thiết bị đăng ký là điện thoại.

Nếu muốn đo khả năng hoàn tất hoàn toàn trên điện thoại, đó là một chỉ số khác. Cần đặt tên và quy tắc nhận diện riêng.

### 5.2. Tách loại thiết bị khỏi các chiều liên quan

Điện thoại, máy tính bảng và máy tính là loại thiết bị. Android, iOS và hệ điều hành máy tính là chiều khác. Ứng dụng gốc, web di động và web máy tính là bề mặt sản phẩm. Không trộn các giá trị này vào cùng một danh mục rồi gọi tất cả là “device”.

Một chênh lệch giữa ứng dụng di động và web máy tính có thể đồng thời phản ánh:

- Kích thước màn hình và cách nhập liệu.
- Luồng sản phẩm hoặc bộ tính năng khác nhau.
- Phiên bản ứng dụng đang được triển khai.
- Chất lượng kết nối, tốc độ phản hồi hoặc lỗi tải.
- Loại công việc và nhu cầu của người dùng trong bối cảnh đó.

Vì vậy, “điện thoại có tỷ lệ thấp” là nơi bắt đầu điều tra. Muốn chọn thay đổi giao diện, cần xem thêm bước rơi, lỗi kỹ thuật và bằng chứng quan sát người dùng. Không suy ra mọi người dùng điện thoại đều không phù hợp với sản phẩm.

Giữ một nhóm `unknown` cho thiết bị chưa phân loại được. Nếu thay đổi bộ phân loại thiết bị giữa hai kỳ, ghi chú thay đổi và kiểm tra xem cơ cấu nhóm biến động do hành vi hay chỉ do cách gán nhãn.

## 6. Phân đoạn theo kênh tiếp cận

### 6.1. Chốt quy tắc ghi nhận trước khi đọc kết quả

Kênh tiếp cận phản ánh cách người dùng đến với sản phẩm theo dữ liệu quan sát được và quy tắc phân bổ đã chọn. Nó không phải là bản ghi đầy đủ mọi ảnh hưởng khiến họ đăng ký.

Các quy tắc phổ biến gồm:

- **First-touch:** gán cho điểm chạm đầu tiên quan sát được theo phạm vi và cửa sổ nhìn lại đã xác định.
- **Last-touch:** gán cho điểm chạm cuối cùng đủ điều kiện trước hành động mục tiêu.
- **Nhiều điểm chạm:** phân bổ đóng góp giữa nhiều điểm chạm theo mô hình được công bố.

Trong ví dụ của bài, `acquisition_channel` là nhóm kênh của **điểm chạm đầu tiên quan sát được trong 30 ngày trước hoặc tại đăng ký**. Quy tắc được cố định khi người dùng đăng ký. Nếu không có điểm chạm quan sát được trong cửa sổ, gán `unknown`; không tự suy đoán từ một lần truy cập xảy ra sau đăng ký.

Quy tắc 30 ngày này là hợp đồng riêng của ví dụ, không phải mặc định của mọi công cụ. Khi dùng Google Analytics, cần đối chiếu [phạm vi của các chiều nguồn truy cập](https://support.google.com/analytics/answer/11080067?hl=en): `First user`, `Session` và chiều ở phạm vi sự kiện không trả lời cùng một câu hỏi.

Cần có bảng ánh xạ các nguồn thu thập như source, medium và mã chiến dịch thành nhóm kênh dùng trong báo cáo. Chẳng hạn, quảng cáo tìm kiếm trả phí và quảng cáo mạng xã hội có thể được gom thành `paid` ở cấp tổng quan, rồi tách ra khi có câu hỏi cụ thể. Mọi nguồn chưa ánh xạ phải hiện thành nhóm chưa phân loại, không âm thầm bị loại khỏi mẫu số.

### 6.2. Những bẫy thường gặp

- **Nhầm kênh truy cập hiện tại với kênh thu hút:** người được quảng cáo thu hút ban đầu có thể quay lại trực tiếp nhiều lần.
- **Nhầm direct với không chịu tác động tiếp thị:** thiếu thông tin giới thiệu không chứng minh rằng người đó chưa từng thấy một chiến dịch.
- **Thay mô hình giữa các kỳ:** first-touch tuần này và last-touch tuần trước không tạo thành chuỗi so sánh nhất quán.
- **Đếm trùng trong mô hình nhiều điểm chạm:** nếu cho mỗi kênh nhận toàn bộ một người, tổng số người theo kênh có thể vượt tổng người duy nhất. Báo cáo cần nói rõ là số người chồng lấn hay tín dụng phân bổ; tín dụng có trọng số không phải số người nguyên.
- **Chỉ nhìn kích hoạt:** kênh kích hoạt cao chưa chắc có chi phí hợp lý, duy trì tốt hoặc thu hút đúng khách hàng mục tiêu.

Nếu quyết định liên quan đến phân bổ ngân sách, cần kết hợp chi phí, chất lượng khách hàng và kết quả dài hạn phù hợp. Không suy ra hiệu quả gia tăng của quảng cáo chỉ từ so sánh người đến từ quảng cáo với người đến tự nhiên. Hai nhóm có thể khác nhau trước khi tiếp xúc với sản phẩm.

## 7. Ví dụ hoàn chỉnh: từ phân đoạn đến quyết định cải thiện kích hoạt

Giả sử cohort tuần A có đúng 1.000 người đủ điều kiện, tất cả đã đủ thời gian quan sát. Để tập trung vào phép tính, bộ dữ liệu minh họa này chỉ có hai kênh `paid`, `organic` và hai loại thiết bị đăng ký `desktop`, `mobile`; không có giá trị thiếu. Mỗi người thuộc đúng một ô. Số người kích hoạt được đếm trên mọi thiết bị, theo định nghĩa ở phần 3.

| Kênh thu hút | Thiết bị đăng ký | Người đủ điều kiện | Người kích hoạt | Tỷ lệ kích hoạt |
|---|---|---:|---:|---:|
| Paid | Desktop | 600 | 360 | 60% |
| Paid | Mobile | 100 | 20 | 20% |
| Organic | Desktop | 100 | 80 | 80% |
| Organic | Mobile | 200 | 60 | 30% |
| **Tổng** | | **1.000** | **520** | **52%** |

### 7.1. Nếu chỉ nhìn theo kênh

```text
Paid:    (360 + 20) / (600 + 100) = 380 / 700 ≈ 54,3%
Organic: (80 + 60) / (100 + 200)  = 140 / 300 ≈ 46,7%
```

Paid cao hơn khoảng **7,6 điểm phần trăm** khi làm tròn chênh lệch từ số gốc. Nếu kết luận “paid mang đến người dùng dễ kích hoạt hơn” chỉ từ bảng này, nhóm sản phẩm đang bỏ qua cơ cấu thiết bị.

### 7.2. Nếu giữ nguyên thiết bị để so sánh

- Trên desktop, organic đạt 80%, cao hơn paid 60% là 20 điểm phần trăm.
- Trên mobile, organic đạt 30%, cao hơn paid 20% là 10 điểm phần trăm.
- Trong nhóm paid, desktop chiếm `600 / 700 ≈ 85,7%`; trong nhóm organic, desktop chỉ chiếm `100 / 300 ≈ 33,3%`.

Paid có phần lớn người đăng ký trên desktop, là nhóm có tỷ lệ kích hoạt cao trong cả hai kênh. Sự khác biệt về cơ cấu làm thứ tự ở mức tổng hợp đảo ngược so với thứ tự trong từng nhóm thiết bị. Đây là một dạng **nghịch lý Simpson**.

Một cách mô tả thêm là áp dụng cùng cơ cấu giả định 50% desktop và 50% mobile cho hai kênh:

```text
Paid với trọng số chung:    0,5 × 60% + 0,5 × 20% = 40%
Organic với trọng số chung: 0,5 × 80% + 0,5 × 30% = 55%
```

Các tỷ lệ 40% và 55% là **tỷ lệ chuẩn hóa theo một cơ cấu giả định**, không phải tỷ lệ thực tế của cohort và không phải dự báo chắc chắn khi đổi cơ cấu. Trọng số chung phải phù hợp với câu hỏi, chẳng hạn cơ cấu của thị trường mục tiêu, và được công bố. Không chọn trọng số chỉ để tạo kết quả mong muốn.

Dù đã kiểm soát bằng cách tách thiết bị, vẫn có thể còn khác biệt về nhu cầu, vai trò, quốc gia hoặc mức độ quen thuộc với sản phẩm. Bảng này mô tả mối liên hệ, chưa chứng minh kênh organic gây ra kích hoạt cao hơn hay việc chuyển người dùng sang desktop sẽ làm họ kích hoạt tốt hơn.

### 7.3. Biến kết quả thành hành động sản phẩm

Một kết luận thận trọng nhưng hữu ích:

> Trong cohort này, mobile có tỷ lệ kích hoạt thấp ở cả hai kênh. Paid có tỷ lệ chung cao hơn do cơ cấu nghiêng về desktop; trong từng nhóm thiết bị, organic cao hơn. Cần kiểm tra luồng mobile và sự phù hợp giữa thông điệp thu hút với tác vụ đầu tiên trước khi tăng ngân sách paid.

Các bước tiếp theo có thể là:

1. So sánh các bước của luồng tạo công việc trên mobile và desktop, theo cùng định nghĩa người đủ điều kiện.
2. Kiểm tra lỗi, độ trễ và sự kiện thiếu trên mobile để loại trừ sai số đo lường.
3. Quan sát một số người thuộc đúng phân đoạn gặp khó để hiểu nguyên nhân.
4. Nếu hình thành giả thuyết rõ, thử nghiệm một thay đổi phù hợp, định trước chỉ số chính và các chỉ số bảo vệ như lỗi hoặc tỷ lệ bỏ cuộc ở bước sau.

Không tự động tăng chi tiêu organic hoặc cắt paid chỉ dựa vào một tỷ lệ kích hoạt. Quyết định đó còn cần chi phí, khả năng mở rộng, mức phù hợp với khách hàng mục tiêu và chất lượng sử dụng dài hạn.

### 7.4. Sản phẩm đầu ra: bản ghi quyết định và điều kiện nghiệm thu

Đầu vào là cohort 1.000 người ở trên và hợp đồng phần 3. Đầu ra dưới đây có thể dùng làm bản tóm tắt cho buổi ưu tiên công việc; đây là quyết định minh họa cho dữ liệu giả định, chưa phải một thay đổi sản phẩm đã được thử nghiệm.

| Thành phần bàn giao | Nội dung hoàn chỉnh |
|---|---|
| Quyết định cần hỗ trợ | Chọn nơi điều tra trở ngại trong luồng kích hoạt trước khi ưu tiên một thay đổi sản phẩm |
| Phạm vi | Cohort tuần A đã trưởng thành, một người một hàng, thiết bị tại đăng ký và first-touch 30 ngày; dữ liệu mẫu không thiếu nhãn |
| Đối soát | 1.000 người đủ điều kiện, 520 người kích hoạt, tỷ lệ chung 52%; tổng bốn ô khớp tổng cohort |
| Quan sát chính | Desktop: 440/700 ≈ 62,9%; mobile: 80/300 ≈ 26,7%. Paid tổng hợp ≈ 54,3% nhưng thấp hơn organic trong cả hai nhóm thiết bị |
| Giải thích được phép | Cơ cấu desktop của paid lớn hơn làm đảo chiều so sánh tổng hợp; kết quả 40% và 55% chỉ là chuẩn hóa với trọng số chung 50:50 |
| Giới hạn | Chưa có bằng chứng nguyên nhân, độ bất định, chi phí kênh hoặc kết quả dài hạn; bảng chưa đủ để đánh giá riêng từng nhóm khách hàng |
| Hành động kế tiếp | Người phân tích kiểm tra độ phủ sự kiện và các bước rơi trên mobile; PM phối hợp nghiên cứu người dùng ở bước nghi ngờ. Chỉ đề xuất thay đổi sau khi có giả thuyết cụ thể |
| Điều kiện quay lại quyết định | Có kết quả kiểm tra đo lường và bằng chứng ở bước rơi; nếu thử nghiệm, thống nhất trước chỉ số kích hoạt, chỉ số lỗi và thiết kế đánh giá |
| Việc chưa làm | Chưa tăng/cắt ngân sách hoặc kết luận nên chuyển người dùng sang desktop chỉ từ bảng này |

**Ba lựa chọn thiết kế quan trọng:**

1. **Cố định thiết bị tại đăng ký nhưng đếm kết quả trên mọi thiết bị.** Cách này trả lời câu hỏi về bối cảnh bắt đầu và không biến một hành trình liên thiết bị thành thất bại giả. Điều kiện đi kèm là nhận diện cùng người đủ tin cậy.
2. **Đặt số lượng cạnh tỷ lệ, rồi xem cơ cấu.** Tổng 520/1.000 bảo đảm đối soát; bảng chéo giúp phát hiện đảo chiều mà tỷ lệ theo kênh đơn lẻ che mất. Trọng số 50:50 được ghi rõ để không bị nhầm thành kết quả thực tế.
3. **Tách quan sát, giả thuyết và quyết định.** Mobile là nơi điều tra, không phải nguyên nhân đã chứng minh. Bản ghi giao bước thu thập bằng chứng cụ thể thay vì cam kết tác động hoặc thay ngân sách thiếu dữ kiện.

**Điều kiện nghiệm thu Given–When–Then và nhánh ngoại lệ:**

| Tình huống | Given: điều kiện đầu vào | When: xử lý | Then: kết quả phải có |
|---|---|---|---|
| Hành trình liên thiết bị | Người trong cohort đăng ký mobile, hoàn thành trên desktop sau 24 giờ, nhận diện thống nhất | Tính kích hoạt theo thiết bị đăng ký | Một người trong mẫu số mobile và một người kích hoạt mobile; không cộng thêm một người desktop |
| Mốc kết thúc | Người đủ điều kiện chỉ hoàn thành đúng `signup_at + 168 giờ` | Áp dụng cửa sổ cận trên mở | Không tính sự kiện đó vào kích hoạt bảy ngày; vẫn giữ người trong mẫu số |
| Ngoại lệ thiếu nhãn | Người đủ quan sát nhưng thiết bị tại đăng ký không xác định | Gắn chiều phân đoạn | Giữ `unknown`, vẫn đối soát tổng; không tùy tiện gán theo thiết bị hoàn thành |
| Ngoại lệ chưa đủ thời gian | Người mới chỉ được theo dõi 100 giờ | Chuẩn bị bảng cohort trưởng thành | Chờ đủ thời gian, chưa đưa vào mẫu số kích hoạt bảy ngày và chưa gán thất bại |
| Ngoại lệ không quan sát kết quả | Đã đủ thời gian nhưng không thể biết hành vi do giới hạn thu thập | Lập báo cáo đo lường | Báo độ phủ và phạm vi loại trừ; không coi thiếu sự kiện là không kích hoạt. Chưa kết luận chênh lệch hành vi nếu độ phủ các nhóm khác nhau chưa được đánh giá |

Hai ngoại lệ thiếu nhãn và không quan sát kết quả cần xử lý khác nhau: thiếu nhãn không làm mất người khỏi tổng có thể đo, còn thiếu khả năng quan sát đòi hỏi công bố phạm vi chỉ số. Khi bổ sung phân đoạn khách hàng, phải dùng thuộc tính tại đăng ký trong cùng hợp đồng, không tự suy ra nhóm đó từ kênh hoặc thiết bị.

## 8. Chuẩn bị bảng phân tích đúng mức hạt

Một cấu trúc trung gian hữu ích cho câu hỏi kích hoạt là **mỗi hàng đúng một người đủ điều kiện**:

| Trường | Ý nghĩa |
|---|---|
| `user_id` | Khóa người dùng đã xử lý nhận diện theo quy ước |
| `signup_at` | Mốc bắt đầu quan sát |
| `customer_segment_at_signup` | Nhóm khách hàng tại đăng ký |
| `device_at_signup` | Thiết bị gắn với đăng ký thành công |
| `acquisition_channel` | Kênh theo quy tắc phân bổ cố định |
| `activated_7d` | Đúng nếu có ít nhất một hành động hợp lệ trong cửa sổ |

Quy trình xử lý ở mức khái niệm:

```mermaid
flowchart TD
    A["Chọn người đăng ký đủ điều kiện"] --> B{"Đủ 168 giờ và qua độ trễ?"}
    B -- "Chưa" --> C["Chờ cohort trưởng thành"]
    B -- "Rồi" --> D{"Quan sát được kết quả đầy đủ?"}
    D -- "Không" --> E["Báo độ phủ; không gán thất bại"]
    D -- "Có" --> F["Gắn nhóm tại đăng ký; giữ unknown"]
    F --> G["Một người một hàng; kiểm tra kích hoạt"]
    G --> H["Nhóm theo khách hàng, thiết bị và kênh"]
    H --> I["Tính N, A, tỷ lệ và tỷ trọng"]
    I --> J["Đối soát tổng và so sánh cơ cấu"]
    J --> K["Chọn giả thuyết và bước kiểm chứng"]
```

Cần tránh nối thẳng bảng người dùng với mọi sự kiện và mọi điểm chạm tiếp thị rồi đếm số hàng. Một người có ba sự kiện và bốn điểm chạm có thể tạo ra nhiều hàng khi nối, làm phình số lượng. Hãy tổng hợp từng nguồn về đúng mức hạt hoặc dùng điều kiện tồn tại sự kiện trước khi gộp thành bảng phân tích.

`COUNT(DISTINCT user_id)` có thể ngăn một số lỗi đếm trùng nhưng không sửa được mọi lỗi nối, chẳng hạn gán sai kênh hoặc chọn thuộc tính xảy ra sau kết quả. Kiểm tra cả ý nghĩa của hàng dữ liệu, không chỉ phép đếm cuối.

Khi dựng báo cáo bằng công cụ, kiểm tra cả **phạm vi bộ lọc**. [Amplitude: About segments](https://amplitude.com/docs/analytics/segments/about-segments) phân biệt phạm vi người dùng, phiên và sự kiện. [Amplitude: Create segments](https://amplitude.com/docs/analytics/segments/create-segments) minh họa bộ lọc thuộc tính nền tảng ở phạm vi sự kiện chỉ giữ sự kiện trên nền tảng đó. Vì vậy, đừng thay phân nhóm người đăng ký mobile bằng bộ lọc sự kiện mobile rồi vô tình bỏ kết quả hoàn thành trên desktop.

Với thuộc tính thiếu, giữ `unknown` trong báo cáo cơ cấu để tổng số người đối soát được. Nếu không thể quan sát hành vi của một số người do giới hạn thu thập hoặc lựa chọn quyền riêng tư, không mặc định họ thất bại. Phải mô tả rõ phạm vi có thể đo, tỷ lệ dữ liệu không quan sát được và nguy cơ khác biệt giữa các nhóm; thiếu nhãn phân đoạn và thiếu khả năng quan sát kết quả là hai vấn đề khác nhau.

## 9. Đọc chênh lệch mà không phản ứng quá mức

### 9.1. Luôn đi cùng quy mô và mức độ bất định

Một nhóm có 4/5 người kích hoạt và nhóm khác có 600/1.000 người kích hoạt không thể được đánh giá chỉ bằng 80% so với 60%. Nhóm đầu có thể thay đổi mạnh khi chỉ thêm một người.

Trình bày ít nhất số người đủ điều kiện, số người đạt kết quả và tỷ lệ. Khi quyết định quan trọng, cần ước lượng độ bất định phù hợp với thiết kế dữ liệu. Không có một ngưỡng số mẫu cố định bảo đảm mọi so sánh đều đáng tin; độ chính xác cần thiết phụ thuộc tỷ lệ nền, chênh lệch cần phát hiện và hậu quả của quyết định sai.

Nếu khám phá hàng chục tổ hợp, một ô nổi bật có thể xuất hiện do ngẫu nhiên. Gắn nhãn phát hiện là khám phá, ưu tiên các giả thuyết có cơ sở và kiểm tra lại trên kỳ độc lập hoặc bằng thiết kế thử nghiệm phù hợp. Nếu một người hoặc một tài khoản xuất hiện nhiều lần, cũng không được mặc định mọi quan sát độc lập.

### 9.2. Phân biệt điểm phần trăm và phần trăm tương đối

Tỷ lệ từ 20% lên 30% tăng 10 điểm phần trăm và tăng tương đối 50% so với mức 20%. Hai cách diễn đạt phục vụ mục đích khác nhau. Khi báo cáo cho nhóm sản phẩm, nêu giá trị gốc và ưu tiên điểm phần trăm cho chênh lệch tỷ lệ để giảm nhầm lẫn.

### 9.3. Phân biệt thay đổi hành vi và thay đổi cơ cấu

Khi tỷ lệ chung thay đổi giữa hai tuần, hãy kiểm tra:

- Tỷ lệ bên trong từng phân đoạn có thay đổi không?
- Tỷ trọng của từng phân đoạn trong tổng tập có thay đổi không?
- Hai thay đổi có diễn ra đồng thời không?
- Quy tắc thu thập, phân loại và cửa sổ quan sát có giữ nguyên không?

Tỷ lệ chung có thể giảm dù từng phân đoạn không giảm, nếu tỷ trọng chuyển sang nhóm có tỷ lệ nền thấp. Ngược lại, tỷ lệ chung có thể tăng chỉ vì có nhiều người thuộc nhóm vốn dễ kích hoạt hơn. Báo cáo nên thể hiện cả cơ cấu lẫn tỷ lệ trong nhóm.

## 10. Ưu tiên cơ hội và bảo vệ người dùng

Phân đoạn yếu nhất không luôn là ưu tiên cao nhất. Nhóm sản phẩm cần cân nhắc:

- Nhóm đó có thuộc khách hàng mục tiêu và phù hợp định vị không?
- Có bao nhiêu người bị ảnh hưởng và mức độ nghiêm trọng ra sao?
- Vấn đề có ngăn họ nhận giá trị cốt lõi hay chỉ làm chậm một hành động phụ?
- Bằng chứng về nguyên nhân mạnh đến đâu?
- Có giải pháp khả thi và có thể đo tác động sau khi thay đổi không?

Có thể ước lượng quy mô cơ hội bằng `số người bị ảnh hưởng × mức cải thiện tỷ lệ giả định`. Chẳng hạn, giả sử cải thiện được 5 điểm phần trăm ở nhóm 300 người thì tương đương 15 người kích hoạt thêm trong cùng kỳ. Đây chỉ là một kịch bản lập kế hoạch, chưa phải tác động đã chứng minh hay cam kết tăng trưởng.

Giới hạn việc thu thập và chia sẻ dữ liệu theo nhu cầu phân tích. Ưu tiên thuộc tính thực sự cần thiết, dữ liệu tổng hợp và phân quyền phù hợp. Không xuất danh sách định danh cá nhân chỉ để thảo luận một tỷ lệ chuyển đổi. Những ô quá nhỏ hoặc kết hợp quá nhiều thuộc tính có thể làm lộ người dùng, ngay cả khi đã bỏ tên; cần áp dụng quy tắc ẩn hoặc gộp nhóm phù hợp với chính sách của tổ chức và bối cảnh dữ liệu.

Một phân đoạn có kết quả thấp là tín hiệu để hiểu và cải thiện sản phẩm, không phải cơ sở để gắn nhãn năng lực hay giá trị của con người. Không suy luận đặc điểm nhạy cảm hoặc tạo cơ chế đối xử bất lợi từ những dấu hiệu hành vi yếu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Paid tốt hơn” chỉ vì tỷ lệ tổng hợp cao hơn | Kênh có cơ cấu thiết bị khác nhau; thứ tự có thể đảo khi giữ nguyên thiết bị | Đặt số lượng cạnh tỷ lệ, lập bảng kênh × thiết bị, công bố trọng số nếu chuẩn hóa; không biến so sánh này thành kết luận nhân quả |
| Chia tử số là số sự kiện cho mẫu số là số người | Một người có nhiều sự kiện khiến tỷ lệ kích hoạt bị phình, có thể vượt 100% | Sai: 150 lần hoàn thành/100 người = 150% kích hoạt. Đúng: đếm số người có ít nhất một lần hoàn thành hợp lệ, tối đa 100/100 |
| Đưa người mới theo dõi hai ngày vào tỷ lệ bảy ngày như người thất bại | Nhóm mới chưa có cùng cơ hội đạt kết quả, làm nhóm có nhiều đăng ký gần đây thấp giả | Chờ đủ 168 giờ và độ trễ; tách số chờ trưởng thành, hoặc đổi sang cửa sổ ngắn hơn áp dụng đồng đều |
| Dùng gói hiện tại hoặc thiết bị hoàn thành để phân nhóm lúc đăng ký | Thuộc tính xảy ra sau có thể là kết quả của hành vi; hành trình bị chuyển nhóm hoặc diễn giải ngược chiều | Lưu giá trị tại `signup_at`. Người đăng ký mobile, hoàn thành desktop vẫn kích hoạt cho nhóm mobile nếu đúng định nghĩa |
| Bỏ `unknown` hoặc gán người không có dữ liệu hành vi thành thất bại | Tổng không khớp và nhóm thiếu dữ liệu nhiều bị đánh giá thấp; thiếu nhãn khác thiếu khả năng quan sát | Giữ `unknown` khi chỉ thiếu nhãn. Nếu không quan sát được kết quả, báo riêng độ phủ và giới hạn mẫu số, không tự gán `activated_7d = false` |
| Dùng kênh phiên gần nhất thay cho first-touch 30 ngày nhưng giữ tên chỉ số cũ | Kết quả thay đổi vì quy tắc gán, dễ bị hiểu là chất lượng kênh thay đổi | Ghi phạm vi, cửa sổ và phiên bản ánh xạ kênh; giữ quy tắc cố định khi so sánh, tính lại hoặc ngắt chuỗi khi đổi quy tắc |
| Ưu tiên ô 4/5 chỉ vì đạt 80%, hoặc chia sẻ ô quá nhỏ kèm nhiều thuộc tính | Một người làm tỷ lệ đổi mạnh; kết hợp thuộc tính có thể tái nhận diện người dùng | Báo N và A, đánh giá độ bất định trước quyết định; ẩn/gộp theo chính sách và kiểm tra nguy cơ suy ngược từ tổng trước khi chia sẻ |

## Bài thực hành

Mỗi bài dưới đây dùng một bộ dữ kiện giả định **độc lập**, không cộng dồn với cohort 1.000 người hay với bài khác. Làm theo thứ tự từ phép tính cơ bản đến ngoại lệ và thiết kế báo cáo.

### Bài 1. So sánh nhóm khách hàng

Một cohort đã trưởng thành có dữ liệu đầy đủ; mỗi người thuộc đúng một nhóm tại đăng ký:

| Nhóm khách hàng | Người đủ điều kiện | Người kích hoạt |
|---|---:|---:|
| Cá nhân | 200 | 120 |
| Nhóm nhỏ | 150 | 60 |
| Doanh nghiệp | 50 | 15 |

**Đầu ra:** Tính ba tỷ lệ nhóm, tỷ lệ chung có trọng số đúng và chênh lệch cá nhân so với nhóm nhỏ bằng điểm phần trăm. Viết một kết luận mô tả kèm một dữ kiện cần bổ sung trước khi ưu tiên cải tiến cho nhóm thấp nhất; không giả định có thông tin chi phí hoặc nguyên nhân.

### Bài 2. Xử lý cửa sổ, đổi thiết bị và dữ liệu thiếu

Quy tắc bài này: chỉ tính người đã đủ 168 giờ và đã qua độ trễ nhập liệu; chỉ số hành vi báo riêng cho người có kết quả quan sát đầy đủ. Gán nhóm theo thiết bị tại đăng ký, cửa sổ là từ 0 giờ đến trước 168 giờ. Các mốc giờ đều tính từ đăng ký:

| Người | Thiết bị đăng ký | Dữ kiện |
|---|---|---|
| U1 | Mobile | Đã trưởng thành, quan sát đầy đủ; hoàn thành trên desktop ở giờ 167 |
| U2 | Desktop | Đã trưởng thành, quan sát đầy đủ; chỉ hoàn thành đúng giờ 168 |
| U3 | Mobile | Mới theo dõi 100 giờ, chưa có hoàn thành |
| U4 | Không xác định | Đã trưởng thành, quan sát đầy đủ; không có hoàn thành |
| U5 | Mobile | Đã trưởng thành, quan sát đầy đủ; hoàn thành hai lần ở giờ 2 và giờ 3 |
| U6 | Desktop | Đã trưởng thành nhưng không quan sát được hành vi do giới hạn thu thập |

**Đầu ra:** Gán mỗi người vào trạng thái kích hoạt/không kích hoạt/chờ trưởng thành/không quan sát được. Lập N, A và tỷ lệ cho mobile, desktop, `unknown` và toàn bộ tập có thể đo. Nêu cách báo U3, U6 mà không gán thất bại giả.

### Bài 3. Kiểm tra cơ cấu trước khi đề xuất ngân sách

Một cohort khác đã trưởng thành, không thiếu dữ liệu, có cùng định nghĩa kích hoạt trên mọi thiết bị:

| Kênh | Thiết bị đăng ký | Người đủ điều kiện | Người kích hoạt |
|---|---|---:|---:|
| Paid | Desktop | 80 | 56 |
| Paid | Mobile | 20 | 4 |
| Referral | Desktop | 20 | 16 |
| Referral | Mobile | 80 | 24 |

**Đầu ra:** Tính tỷ lệ từng ô và theo kênh; chuẩn hóa hai kênh với cùng cơ cấu 50% desktop, 50% mobile. Viết tối đa ba câu giải thích vì sao tổng hợp và phân tầng cho thứ tự khác nhau, liệu có thể quyết định chuyển ngân sách ngay không, và cần kiểm chứng thêm điều gì.

### Bài 4. Thiết kế bản phân tích có thể nghiệm thu

Ứng dụng quản lý công việc muốn cải thiện kích hoạt cho khách hàng mục tiêu là nhóm nhỏ. Sau khi loại tài khoản nội bộ và tự động theo quy tắc đã công bố, cohort mới có 300 người: 10 người chưa đủ bảy ngày; 290 người đã trưởng thành, trong đó 20 người không quan sát được kết quả, còn 270 người quan sát đầy đủ. Trong 270 người này, 18 người thiếu nhãn thiết bị và 25 người thiếu nhãn kênh; chưa biết hai tập thiếu nhãn giao nhau bao nhiêu. Có sẵn loại khách hàng và thiết bị tại đăng ký, các điểm chạm có thời gian, và sự kiện hoàn thành có `user_id`.

Nhóm chọn first-touch 30 ngày tại đăng ký. Quy ước chia sẻ của bài tập là ẩn/gộp ô dưới 10 người và kiểm tra khả năng suy ngược từ các tổng; đây là quy ước minh họa, không phải ngưỡng riêng tư bảo đảm an toàn cho mọi sản phẩm. Chưa có số người kích hoạt hoặc dữ liệu từng bước của luồng.

**Đầu ra:**

1. Viết hợp đồng đo lường ngắn nêu đơn vị, cửa sổ, thời điểm gán ba chiều, mẫu số hành vi, cách xử lý thiếu dữ liệu và độ phủ.
2. Tính độ phủ quan sát trong người trưởng thành; tính tỷ lệ `unknown` của thiết bị và kênh trong tập có thể đo. Nêu phép cộng nào chưa được phép thực hiện.
3. Đề xuất bảng kết quả có các cột cần thiết và ba điều kiện Given–When–Then để nghiệm thu, trong đó có một nhánh riêng tư. Kết thúc bằng một bước kiểm chứng phù hợp, không tự bịa tỷ lệ kích hoạt hoặc khẳng định mobile là nguyên nhân.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Cá nhân: 120/200 = 60%; nhóm nhỏ: 60/150 = 40%; doanh nghiệp: 15/50 = 30%. Toàn cohort: 195/400 = 48,75%, không phải trung bình đơn giản của ba tỷ lệ vì quy mô nhóm khác nhau. Cá nhân cao hơn nhóm nhỏ 20 điểm phần trăm. Có thể kết luận doanh nghiệp có tỷ lệ quan sát thấp nhất, chưa kết luận đó là ưu tiên cao nhất; cần biết nhóm này có thuộc khách hàng mục tiêu không, rồi kiểm tra bước rơi và mức nghiêm trọng của trở ngại trước khi chọn cải tiến.

**Bài 2.** U1 kích hoạt cho mobile vì thiết bị nhóm là lúc đăng ký; U2 không kích hoạt trong cửa sổ vì mốc 168 giờ bị loại; U3 chờ trưởng thành; U4 không kích hoạt trong nhóm `unknown` vì quan sát đầy đủ nhưng không có kết quả; U5 kích hoạt một người, không phải hai; U6 không quan sát được, không gán thất bại.

| Nhóm trong tập có thể đo | N | A | Tỷ lệ |
|---|---:|---:|---:|
| Mobile | 2 | 2 | 100% |
| Desktop | 1 | 0 | 0% |
| Unknown | 1 | 0 | 0% |
| Tổng | 4 | 2 | 50% |

Báo riêng 1 người chờ trưởng thành và 1 người trưởng thành không quan sát được; độ phủ trong người trưởng thành là 4/5 = 80%. Kết quả 50% chỉ mô tả bốn người có thể đo, không đại diện chắc chắn cho toàn bộ người trưởng thành; các ô rất nhỏ chỉ dùng để kiểm tra quy tắc, không để chọn ưu tiên sản phẩm hay chia sẻ định danh.

**Bài 3.** Paid desktop 70%, paid mobile 20%; referral desktop 80%, referral mobile 30%. Paid tổng hợp 60/100 = 60%, referral 40/100 = 40%. Với trọng số chung, paid = 0,5 × 70% + 0,5 × 20% = 45%; referral = 0,5 × 80% + 0,5 × 30% = 55%.

Ba câu kết luận mẫu: “Paid có tỷ lệ chung cao hơn vì 80% người đăng ký của paid thuộc desktop, trong khi referral chỉ có 20% desktop; referral cao hơn trong từng loại thiết bị. Chuẩn hóa 50:50 chỉ mô tả so sánh cùng cơ cấu, không chứng minh tác động nhân quả và chưa đủ để chuyển ngân sách khi thiếu chi phí, duy trì và mức độ bất định. Cần kiểm tra chất lượng đo lường, mức phù hợp khách hàng và giả thuyết khác biệt trong hành trình trước khi thiết kế kiểm chứng.”

**Bài 4.** Hợp đồng có thể viết: một hàng một `user_id`, cohort đăng ký mới đã loại tài khoản nội bộ/tự động theo quy tắc công bố; cửa sổ kích hoạt `[signup_at, signup_at + 168 giờ)`, chờ hết độ trễ đã thỏa thuận. Loại khách hàng và thiết bị chụp tại đăng ký; kênh là điểm chạm đầu tiên quan sát được trong 30 ngày trước hoặc tại đăng ký. Mẫu số hành vi hiện có 270 người trưởng thành quan sát đầy đủ; 10 người chờ và 20 người không quan sát được báo riêng. Giữ nhãn `unknown` cho người thiếu thiết bị/kênh, không loại họ khỏi 270, vì thiếu nhãn không đồng nghĩa thiếu khả năng quan sát kết quả.

- Độ phủ kết quả trong người trưởng thành: 270/290 ≈ 93,1%; nếu báo độ phủ trên toàn đăng ký thì 270/300 = 90% và phải đổi nhãn cho đúng mẫu số.
- Thiếu thiết bị: 18/270 ≈ 6,7%; thiếu kênh: 25/270 ≈ 9,3%. Không cộng thành 43 người duy nhất thiếu thuộc tính vì có thể giao nhau; số người thiếu ít nhất một nhãn nằm từ 25 đến 43 nếu chưa có thông tin khác.
- Bảng kết quả nên có nhóm khách hàng tại đăng ký, thiết bị tại đăng ký, kênh, N, A, tỷ lệ A/N, tỷ trọng cơ cấu, tỷ lệ thiếu nhãn và độ phủ kết quả theo nhóm nếu xác định được nhóm. Không điền số A hoặc tỷ lệ hành vi khi đề chưa cung cấp; khi N = 0 hiển thị không xác định. Giữ bảng tổng kiểm soát và chỉ mở tổ hợp phục vụ câu hỏi.

Ba điều kiện nghiệm thu mẫu:

| Given | When | Then |
|---|---|---|
| 290 người trưởng thành, 20 người không quan sát được, chưa áp dụng thêm loại trừ nào | Lập chỉ số hành vi | Mẫu số có thể đo là 270; báo độ phủ 270/290 và không gán 20 người thành thất bại |
| Một người đủ điều kiện thiếu nhãn kênh hoặc thiết bị | Lập bảng phân đoạn | Giữ người trong nhóm `unknown` tương ứng; tổng các ô loại trừ nhau phải khớp 270 trước khi ẩn/gộp |
| Một ô có 7 người, hoặc có thể suy ra ô bị ẩn từ tổng và các ô còn lại | Chia sẻ báo cáo | Gộp/ẩn theo quy ước, điều chỉnh cả tổng/ô liên quan nếu cần để tránh suy ngược, không xuất định danh cá nhân |

Bước tiếp theo là kiểm tra độ phủ và các bước luồng theo nhóm khách hàng mục tiêu, thiết bị và kênh đã định nghĩa; sau đó nghiên cứu bước nghi ngờ hoặc thiết kế thử nghiệm khi đã có giả thuyết. Không có dữ liệu kích hoạt hay funnel nên chưa thể chọn thiết bị yếu nhất hoặc định lượng cơ hội cải thiện.

</details>

## Câu hỏi tự kiểm tra

Dùng duy nhất bảng 1.000 người ở phần 7 và các định nghĩa đã cho. Không giả định có thêm chi phí quảng cáo hay dữ liệu doanh thu.

1. Tính tỷ lệ kích hoạt của desktop và mobile khi gộp hai kênh.
2. Một đồng nghiệp đề nghị tăng ngân sách paid vì 54,3% cao hơn 46,7%. Hãy nêu hai lý do chưa nên ra quyết định từ kết luận này.
3. Nếu muốn báo cáo “người đăng ký trên mobile”, người đăng ký trên mobile nhưng hoàn thành công việc trên desktop được tính vào đâu?
4. Nêu một dữ liệu cần bổ sung để đánh giá giả thuyết “luồng nhập liệu trên mobile gây trở ngại”.
5. Nếu nhóm khách hàng được gán theo gói hiện tại thay vì gói tại đăng ký, nguy cơ diễn giải nào có thể xuất hiện?
6. Viết một câu kết luận cho người phụ trách sản phẩm, bao gồm quan sát, giới hạn và bước hành động tiếp theo.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Desktop: `(360 + 80) / (600 + 100) = 440 / 700 ≈ 62,9%`. Mobile: `(20 + 60) / (100 + 200) = 80 / 300 ≈ 26,7%`. Cộng tử số và mẫu số của các ô cùng thiết bị rồi chia, không lấy trung bình đơn giản các tỷ lệ khi quy mô hai kênh khác nhau.
2. Cơ cấu thiết bị làm đảo thứ tự so sánh tổng hợp; đồng thời chưa có chi phí, kết quả dài hạn hoặc bằng chứng về tác động gia tăng của kênh. Có thể nêu thêm khác biệt nhu cầu và độ bất định của số liệu.
3. Người đó vẫn thuộc mẫu số nhóm mobile và được tính là một người kích hoạt trong tử số nhóm mobile nếu hoàn thành đúng cửa sổ. Chỉ số đang phân nhóm theo thiết bị đăng ký, không yêu cầu hoàn thành trên cùng thiết bị.
4. Ví dụ: số người đi qua từng bước nhập liệu và lỗi tương ứng theo thiết bị, kết hợp quan sát người dùng ở bước nghi ngờ. Thêm một tỷ lệ tổng hợp theo thiết bị không đủ để xác định nguyên nhân.
5. Gói hiện tại có thể đã thay đổi sau kích hoạt, khiến kết quả xảy ra sau bị dùng để diễn giải ngược hành vi trước đó. Cần giá trị tại mốc phù hợp hoặc thiết kế câu hỏi khác.
6. Ví dụ: “Mobile có tỷ lệ kích hoạt thấp ở cả hai kênh trong cohort này; dữ liệu quan sát chưa chỉ ra nguyên nhân, nên ưu tiên kiểm tra đo lường và các bước rơi trên mobile trước khi chọn thay đổi sản phẩm hoặc ngân sách.” Câu này đủ ba phần vì nêu quan sát có phạm vi, giới hạn bằng chứng và một hành động kiểm chứng cụ thể.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Câu hỏi phân tích chỉ rõ quyết định sản phẩm cần hỗ trợ và các chiều liên quan đến giả thuyết.
- [ ] Đơn vị người dùng hoặc tài khoản được chọn trước; mỗi hàng bảng phân tích đúng một đơn vị đã xử lý trùng lặp.
- [ ] Tập đủ điều kiện, loại trừ, múi giờ, cửa sổ cận đầu/cận cuối và độ trễ nhập liệu đều được ghi rõ.
- [ ] Người chưa trưởng thành được tách riêng; người không quan sát được kết quả không bị mặc định thành thất bại và có báo cáo độ phủ.
- [ ] Loại khách hàng, thiết bị và kênh đều có thời điểm/phạm vi gán; hành trình liên thiết bị được đếm đúng quy tắc.
- [ ] Mọi nhãn thiếu hoặc nguồn chưa ánh xạ có nhóm `unknown`; tổng các ô loại trừ nhau khớp tổng trước khi ẩn/gộp, nhóm chồng lấn không bị cộng như nhóm rời nhau.
- [ ] Mỗi tỷ lệ có N và A đi kèm, A không lớn hơn N; N = 0 được hiển thị là không xác định.
- [ ] Báo cáo so sánh cả tỷ lệ trong nhóm và tỷ trọng cơ cấu; mọi chuẩn hóa có trọng số công bố, cộng thành 100% và không bị gọi là tỷ lệ thực tế.
- [ ] Ô mẫu nhỏ và nhiều so sánh có ghi giới hạn bất định; phát hiện khám phá được tách khỏi giả thuyết đã kiểm chứng.
- [ ] Báo cáo chia sẻ đã kiểm tra ô nhỏ, suy ngược từ tổng, quyền truy cập và không kèm định danh không cần thiết.
- [ ] Kết luận tách quan sát khỏi nguyên nhân, chưa đề xuất ngân sách hoặc cam kết tăng trưởng khi thiếu bằng chứng phù hợp.
- [ ] Bản ghi cuối có hành động kiểm chứng, người/nhóm phụ trách và bằng chứng cần có để quay lại quyết định.

## 11. Tóm tắt áp dụng

Một phân tích phân đoạn tốt phải giữ được bốn mối liên hệ: **câu hỏi với quyết định, chỉ số với mẫu số, thuộc tính với thời điểm và kết luận với giới hạn bằng chứng**.

Trước khi chia sẻ kết quả, cần nêu rõ đơn vị phân tích, tập đủ điều kiện, cửa sổ quan sát, thời điểm gán nhóm và quy tắc kênh. Bảng so sánh cần có số lượng, tỷ lệ, cơ cấu và dữ liệu thiếu. Sau cùng, biến phát hiện thành một giả thuyết hoặc bước kiểm chứng cụ thể, thay vì chỉ tuyên bố nhóm nào “tốt hơn”.

## Tài liệu tham khảo

1. [Google Analytics Help: Scopes of traffic-source dimensions](https://support.google.com/analytics/answer/11080067?hl=en). Tra cứu phạm vi người dùng, phiên, sự kiện và cách phân biệt nguồn thu hút ban đầu với nguồn của một phiên; không đồng nhất các trường này với hợp đồng first-touch 30 ngày của ví dụ.
2. [Amplitude Docs: About segments](https://amplitude.com/docs/analytics/segments/about-segments). Tra cứu cách phân đoạn theo thuộc tính/hành vi và ý nghĩa của phạm vi người dùng, phiên, sự kiện khi so sánh các nhóm.
3. [Amplitude Docs: Create segments](https://amplitude.com/docs/analytics/segments/create-segments). Tra cứu bộ lọc thuộc tính, điều kiện người dùng và nhóm; đặc biệt xem ví dụ Android/Web để tránh loại nhầm sự kiện trong hành trình liên thiết bị.

# Làm rõ khả năng sử dụng, khả năng tiếp cận và tính nhất quán trải nghiệm

“Hệ thống phải dễ dùng” diễn đạt một mong muốn nhưng chưa đủ để thiết kế hoặc nghiệm thu. BA cần làm rõ ai sử dụng, làm việc gì, trong điều kiện nào, rào cản nào phải được loại bỏ và bằng chứng nào cho thấy yêu cầu đã đạt.

Trong chương **Yêu cầu phi chức năng** của module Business Analysis, bài học này nối nhu cầu người dùng với quy tắc nghiệp vụ, hành vi giao diện và tiêu chí kiểm tra. Ví dụ chính là luồng gửi phiếu đề nghị: giao diện phải giúp người dùng nhập đúng, hiểu kết quả xử lý và tiếp tục công việc bằng phương thức tương tác phù hợp với họ.

## 1. Ba góc nhìn cần phân biệt

### 1.1. Khả năng sử dụng

Khả năng sử dụng, thường gọi là usability, quan tâm đến việc người dùng xác định có thể đạt mục tiêu một cách hiệu quả, với công sức phù hợp và mức hài lòng trong bối cảnh sử dụng cụ thể. Khả năng tiếp cận tập trung vào việc người khuyết tật có thể nhận biết, hiểu, điều hướng và tương tác với sản phẩm. Hai lĩnh vực có phần giao nhau nhưng cần cùng được xem xét. Xem [W3C WAI: Accessibility, Usability, and Inclusion](https://www.w3.org/WAI/fundamentals/accessibility-usability-inclusion/).

Trong một bài toán BA, có thể chuyển góc nhìn usability thành ba nhóm câu hỏi:

- **Đạt mục tiêu:** người dùng có hoàn tất đúng nhiệm vụ không? Ví dụ, phiếu được gửi với đúng số tiền và người dùng hiểu phiếu đang chờ ai.
- **Công sức và thời gian:** cần bao nhiêu lần tìm kiếm, sửa lỗi hoặc nhờ trợ giúp? Mốc bắt đầu và kết thúc được tính thế nào?
- **Cảm nhận:** người dùng có hiểu kết quả, tin rằng thao tác đã được ghi nhận và biết bước tiếp theo không?

Số lần bấm ít không tự chứng minh dễ dùng. Một nút tự gửi phiếu ngay khi nhập xong có thể giảm thao tác nhưng khiến người dùng chưa kịp kiểm tra số tiền. Tối ưu chỉ số phải gắn với kết quả đúng và mức kiểm soát phù hợp.

### 1.2. Khả năng tiếp cận

Trong bài này, khả năng tiếp cận là accessibility của trải nghiệm số. Cần xem xét người dùng bàn phím, trình đọc màn hình, phóng đại nội dung, phương thức nhập thay thế, người có hạn chế thị giác, thính giác, vận động hoặc nhận thức.

Không suy ra rằng một nhãn chẩn đoán tương ứng với một cách sử dụng duy nhất. Hỏi người tham gia cách họ thực hiện nhiệm vụ, công cụ họ sử dụng và rào cản họ gặp. Một người dùng có thể thay đổi phương thức tương tác tùy tình huống.

Một màn hình nhìn rõ bằng mắt vẫn có thể có nút không được trình đọc màn hình nhận diện. Một tác vụ làm được bằng chuột vẫn có thể bế tắc với bàn phím. Khả năng tiếp cận cũng khác tính sẵn sàng của hệ thống: dịch vụ hoạt động liên tục chưa chứng minh người dùng có thể thao tác được.

### 1.3. Tính nhất quán trải nghiệm

Tính nhất quán giúp người dùng nhận ra chức năng quen thuộc và dự đoán tác động của thao tác. Cần làm rõ ít nhất bốn lớp:

| Lớp | Ví dụ yêu cầu cần thống nhất |
|---|---|
| Thuật ngữ và nội dung | “Lưu nháp” luôn có nghĩa lưu mà chưa gửi duyệt |
| Tương tác | Cùng loại thao tác có cách kích hoạt và phản hồi có thể nhận biết |
| Trạng thái và thông báo | “Chờ duyệt” không bị dùng như từ đồng nghĩa với “Đã duyệt” |
| Trình bày và điều hướng | Thành phần dùng lại có vị trí, hình thức và cách nhận diện quen thuộc trong bối cảnh tương ứng |

Nhất quán không bắt mọi vai trò nhìn cùng một tập nút. Người gửi và người duyệt có quyền khác nhau; giao diện điện thoại có thể sắp xếp khác máy tính. Điều cần giữ là ý nghĩa chức năng, quy tắc và cách nhận biết tương đương.

WCAG 2.2 có tiêu chí 3.2.4 về nhận diện nhất quán các thành phần có cùng chức năng trong một tập trang. Điều đó không yêu cầu mọi nhãn phải giống hệt trong mọi ngữ cảnh. Xem [W3C: Consistent Identification](https://www.w3.org/WAI/WCAG22/Understanding/consistent-identification.html).

## 2. Từ phản ánh của người dùng đến yêu cầu có thể kiểm tra

### 2.1. Bắt đầu bằng nhiệm vụ cụ thể

Khi nghe “màn hình khó dùng”, đừng vội chốt màu sắc hoặc số cột. Hãy tìm một lần thực hiện nhiệm vụ cụ thể:

| Cần khai thác | Câu hỏi gợi ý | Đầu ra BA cần ghi |
|---|---|---|
| Người dùng | Ai thực hiện? Mới dùng hay đã quen? Có nhu cầu hỗ trợ nào? | Nhóm người dùng và đặc điểm liên quan đến nhiệm vụ |
| Mục tiêu | Muốn đạt kết quả gì, biết hoàn tất bằng dấu hiệu nào? | Kết quả nghiệp vụ và dấu hiệu hoàn tất |
| Bối cảnh | Thiết bị, môi trường làm việc, ngôn ngữ, phương thức nhập? | Điều kiện sử dụng và tổ hợp cần kiểm tra |
| Rào cản | Bị kẹt ở bước nào? Có ví dụ quan sát được không? | Vấn đề kèm bằng chứng, chưa mặc nhiên là nguyên nhân |
| Hậu quả | Không làm được thì dừng việc, nhờ người khác hay gửi sai? | Mức ảnh hưởng đến người dùng và nghiệp vụ |
| Phục hồi | Khi nhập sai, mất mạng hoặc chưa rõ kết quả thì làm gì? | Nhu cầu sửa lỗi, giữ dữ liệu và xác nhận trạng thái |
| Mức chấp nhận | Ai quyết định thế nào là đủ tốt? | Ngưỡng dự kiến, người xác nhận, việc còn cần kiểm chứng |

Ví dụ: “Người gửi dùng bàn phím không tới được nút chọn tệp” cụ thể hơn “phần chứng từ không thân thiện”. Nhưng vẫn phải tìm hiểu nút đó thuộc ứng dụng hay hộp thoại hệ điều hành, có đường thay thế nào và người dùng cần hoàn tất tác vụ gì.

### 2.2. Quan sát và hỏi bổ sung

Có thể đề nghị người dùng thực hiện một tác vụ trên nguyên mẫu hoặc hệ thống thử nghiệm, ghi lại bước họ chọn, chỗ dừng, điều họ nghĩ sẽ xảy ra và kết quả thật. Không hướng dẫn từng bước rồi tính đó là hoàn tất độc lập.

Đối với khả năng tiếp cận, cần kết hợp kiểm tra chuyên môn và sự tham gia của người dùng có nhu cầu liên quan. Không dùng riêng một người tham gia để đại diện cho mọi dạng khuyết tật, cũng không thay toàn bộ kiểm tra bằng việc tự mô phỏng một hạn chế.

Nếu ghi hình hoặc lưu lời nhận xét, thống nhất cách tham gia và cách sử dụng dữ liệu nghiên cứu trước buổi thử. Dùng dữ liệu giả lập cho nhiệm vụ tiền và chứng từ để tránh đưa thông tin thật vào bản thử không cần thiết.

### 2.3. Phân biệt vấn đề, nhu cầu và giải pháp

```text
Quan sát: Người dùng nhập xong nhưng không biết phải sửa trường nào.
Nhu cầu: Nhận biết lỗi, hiểu cách sửa và tới được vị trí cần sửa.
Yêu cầu: Khi gửi không thành công do dữ liệu sai, có mô tả lỗi bằng chữ,
liên kết được với trường liên quan và có đường thao tác phù hợp để sửa.
Giải pháp đề xuất: Bảng tóm tắt lỗi và thông báo cạnh trường.
```

Bảng tóm tắt là một phương án thiết kế. Không biến nó thành quy tắc duy nhất của tiêu chuẩn nếu tiêu chuẩn chỉ yêu cầu kết quả về nhận diện lỗi. Với mỗi giải pháp được chọn, vẫn cần kiểm tra nó có đáp ứng nhu cầu trong tổ hợp sử dụng đã xác định hay không.

## 3. Cấu trúc một yêu cầu chất lượng

Một yêu cầu có thể kiểm tra cần đủ bối cảnh để hai người đánh giá đưa ra cùng một kết luận:

```text
Mã và mục đích:
Nhóm người dùng, nhiệm vụ:
Phạm vi màn hình và trạng thái:
Điều kiện thiết bị, trình duyệt, phương thức tương tác:
Hành vi hoặc kết quả cần đạt:
Ngưỡng và cách đo:
Nguồn quy tắc hoặc tiêu chuẩn tham chiếu:
Bằng chứng nghiệm thu:
Mức ưu tiên, người xác nhận, giả định còn mở:
```

### Ví dụ usability do bài học đề xuất

> USAB-01: Trong buổi thử có 10 lượt thực hiện đầu tiên đã lên kế hoạch, ít nhất 8 lượt người dùng hoàn tất nhiệm vụ gửi hoặc sửa phiếu theo kịch bản đúng trong 180 giây, không có chỉ dẫn từng bước từ người điều phối. Báo riêng các lượt thất bại và kết quả theo nhóm người dùng.

Đây là **ngưỡng giả lập cần xác nhận**, không phải chuẩn usability áp dụng chung. Cần chốt cách tuyển người, nhiệm vụ, điểm bắt đầu/kết thúc, ý nghĩa “đúng”, cách ghi hỗ trợ và điều kiện dừng. Một thử nghiệm nhỏ giúp tìm vấn đề trong mẫu đã quan sát, chưa đủ để suy ra tỷ lệ thành công của toàn bộ người dùng.

Không dùng mốc 8/10 để cho phép một nhóm bị chặn khỏi nhiệm vụ. Yêu cầu loại bỏ rào cản tiếp cận và bảo vệ kết quả nghiệp vụ được đánh giá riêng; không lấy điểm trung bình để bù cho một lỗi chặn tác vụ trọng yếu.

### Ví dụ consistency do bài học đề xuất

> CONS-01: Trong các màn hình tạo, sửa và xem lại phiếu thuộc phạm vi phát hành, chức năng lưu chưa gửi dùng nhãn “Lưu nháp”; chức năng chuyển phiếu đi kiểm tra và định tuyến dùng nhãn “Gửi phiếu”. Nhãn, tên mà công nghệ hỗ trợ nhận được và thông báo kết quả phải diễn tả đúng tác động tương ứng.

CONS-01 là quy ước sản phẩm để nghiệm thu, không đồng nghĩa tiêu chuẩn bên ngoài bắt buộc dùng đúng hai cụm từ này.

## 4. Chốt phạm vi và tham chiếu khả năng tiếp cận

### 4.1. Ghi rõ phiên bản và mức mục tiêu

WCAG 2.2 là khuyến nghị của W3C với các mức A, AA và AAA. Mục tiêu mức AA bao gồm các tiêu chí mức A và AA áp dụng. Việc đánh giá sự phù hợp còn có yêu cầu về toàn trang và toàn bộ quy trình liên quan; kiểm tra vài thành phần chưa đủ để tuyên bố phù hợp toàn sản phẩm. Xem [WCAG 2.2 và phần Conformance](https://www.w3.org/TR/WCAG22/#conformance).

Ví dụ đề xuất cho dự án: “Luồng tạo, sửa, gửi, nhận kết quả và bổ sung phiếu trên web lấy WCAG 2.2 mức AA làm mục tiêu trong phạm vi đánh giá đã chốt.” Đây là lựa chọn mục tiêu minh họa; BA cần xác nhận với bên có trách nhiệm và ghi rõ tập trang, quy trình, công nghệ hỗ trợ, nền tảng, bằng chứng cũng như các vấn đề chưa giải quyết.

Đừng ghi chung “đạt accessibility” mà thiếu phạm vi. Cần hỏi cả đăng nhập, hộp thoại chọn chứng từ, thông báo lỗi, trạng thái chờ, liên kết tới trợ giúp và thành phần bên thứ ba trong hành trình. Nếu có tài liệu, hình ảnh hướng dẫn hoặc video trong nhiệm vụ, xác định nhu cầu tiếp cận của chúng thay vì chỉ xét biểu mẫu chính.

Các tiêu chí dưới đây là **ví dụ chọn lọc để học cách làm rõ yêu cầu**, không phải danh mục đầy đủ để đánh giá mọi tiêu chí của mức AA.

### 4.2. Chuyển tiêu chí thành hành vi trong luồng

| Mã ví dụ | Hành vi cần làm rõ và kiểm tra | Tham chiếu |
|---|---|---|
| ACC-01 | Người dùng hoàn tất các chức năng của luồng bằng giao diện bàn phím; có cách đi tới và kích hoạt nhập liệu, chọn chứng từ, gửi, sửa lỗi và quay lại; không bị kẹt ở thành phần tùy biến | [2.1.1 Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html); quy tắc không kẹt là phần cần kiểm tra riêng trong luồng |
| ACC-02 | Trường và điều khiển có tên, vai trò, trạng thái/giá trị mà công nghệ hỗ trợ nhận diện được; người dùng cũng có nhãn hoặc hướng dẫn phù hợp để biết cần nhập gì | [4.1.2 Name, Role, Value](https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html), [3.3.2 Labels or Instructions](https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html) |
| ACC-03 | Khi tự động phát hiện lỗi đầu vào, chỉ rõ mục sai và mô tả lỗi bằng chữ; trong thiết kế ví dụ, người dùng có đường tới đúng trường để sửa | [3.3.1 Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html) |
| ACC-04 | Thông báo trạng thái động thuộc phạm vi tiêu chí có thể được công nghệ hỗ trợ nhận biết mà không cần nhận focus; ví dụ kết quả gửi được thêm ngay trên trang | [4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) |
| ACC-05 | Kiểm tra tương phản chữ và nền theo loại nội dung; với 1.4.3, chữ thường tối thiểu 4,5:1, chữ lớn tối thiểu 3:1, xét đúng ngoại lệ của tiêu chí | [1.4.3 Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) |
| ACC-06 | Vùng đích của thao tác con trỏ đáp ứng tối thiểu 24 × 24 CSS pixel hoặc một ngoại lệ được quy định đúng; không đánh giá chỉ bằng kích thước hình biểu tượng | [2.5.8 Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) |
| ACC-07 | Nội dung cuộn dọc có thể trình bày ở bề rộng tương đương 320 CSS pixel mà không mất thông tin/chức năng và không bắt cuộn hai chiều, trừ phần thật sự cần bố cục hai chiều | [1.4.10 Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) |
| ACC-08 | Có thể nhận biết vị trí focus khi dùng bàn phím; riêng 2.4.11 mức AA yêu cầu thành phần nhận focus không bị nội dung do tác giả tạo che hoàn toàn | [2.4.11 Focus Not Obscured (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html); kiểm tra focus hiển thị theo yêu cầu liên quan |

Nhãn nhìn thấy và tên truy cập cho công nghệ hỗ trợ có quan hệ nhưng không thay thế nhau. Trong ví dụ thiết kế, giữ nhãn trường rõ ràng khi đã nhập dữ liệu; không dựa riêng vào chữ gợi ý biến mất trong ô. Kiểm tra cả thông tin người dùng nhìn thấy và thông tin công nghệ hỗ trợ nhận được.

Với tương phản, “chữ lớn” có định nghĩa cụ thể: từ 18 pt hoặc từ 14 pt khi đậm trong tiêu chí tham chiếu, không đơn giản là chữ trông lớn hơn một chút. Có ngoại lệ như chữ trang trí, logo hoặc thành phần không hoạt động theo điều kiện của tiêu chí; cần phân loại đúng trước khi kết luận.

Mốc 24 × 24 CSS pixel của ACC-06 có các ngoại lệ, trong đó có trường hợp khoảng cách đủ theo cách xác định của tiêu chí. Không biến nó thành câu “mọi biểu tượng đều phải có hình vẽ 24 pixel”. Nếu dự án chọn vùng bấm 44 × 44 cho nút chính thì ghi đó là quy ước thiết kế của dự án, không gọi là ngưỡng tối thiểu chung của WCAG 2.2 mức AA.

Với ACC-07, bề rộng 320 CSS pixel có thể tương đương khung nhìn ban đầu 1280 CSS pixel ở mức zoom 400%. Ghi cách tạo điều kiện thử và đo khung nhìn; không dùng kích thước màn hình vật lý thay cho CSS pixel. Bảng dữ liệu có thể cần bố cục hai chiều, nhưng không vì có một bảng mà toàn bộ biểu mẫu được miễn kiểm tra reflow.

Riêng ACC-08, “không bị che hoàn toàn” khác yêu cầu mạnh hơn “không bị che một phần nào”. Đội có thể chọn yêu cầu mạnh hơn cho sản phẩm, nhưng phải đặt tên đúng để không diễn giải sai mức AA.

### 4.3. Đừng biến tiêu chuẩn thành một điểm số tổng

Một luồng có tương phản đạt nhưng không thể gửi bằng bàn phím vẫn còn rào cản. Một nút có tên truy cập đúng nhưng lời hướng dẫn khó hiểu vẫn có thể làm người dùng đi sai. Giữ từng tiêu chí với kết luận và bằng chứng riêng; đừng cộng trung bình rồi bỏ qua lỗi chặn nhiệm vụ.

## 5. Áp dụng vào phiếu đề nghị

### 5.1. Quy tắc nghiệp vụ làm nền cho trải nghiệm

Dữ liệu giả lập bắt buộc của bài toán phiếu:

1. Trước tiên, số tiền phải là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Giao diện dễ dùng phải giúp người dùng hiểu đúng các kết quả đó. Không dùng yêu cầu trải nghiệm để bỏ điều kiện đầu vào hoặc cho người dùng chọn một cấp trái quy tắc. Tại đúng 20 triệu đồng, kết quả chọn cấp là giám đốc.

### 5.2. Nội dung và phản hồi đề xuất

Các thông điệp sau là **phương án nội dung để thảo luận**, cần được xác nhận về từ ngữ và cách hiển thị:

| Tình huống | Nội dung có thể dùng | Điều phải kiểm chứng |
|---|---|---|
| Số tiền bằng 0 hoặc không là số nguyên dương | “Số tiền phải là số nguyên dương, tính bằng đồng.” | Chỉ rõ trường số tiền; chưa chọn cấp hoặc tạo hàng chờ |
| Số tiền hợp lệ, thiếu chứng từ | “Phiếu cần bổ sung chứng từ trước khi gửi duyệt.” | Nêu phần cần bổ sung nếu đã biết; chưa hiển thị như đã vào hàng chờ duyệt |
| Đủ điều kiện, 19.999.999 đồng | “Phiếu đang chờ trưởng bộ phận duyệt.” | Trạng thái hiển thị khớp cấp thực tế được giao |
| Đủ điều kiện, 20.000.000 đồng | “Phiếu đang chờ giám đốc duyệt.” | Không dùng “trên 20 triệu” khiến người dùng hiểu sai tại ranh giới |
| Chưa nhận được kết quả sau khi gửi | “Chưa xác nhận được kết quả gửi. Hãy kiểm tra trạng thái phiếu.” | Không khẳng định thất bại hoặc thành công khi chưa đủ bằng chứng |

Một cách trình bày lỗi do bài học đề xuất là đặt tóm tắt lỗi ở đầu biểu mẫu, cho phép đi tới trường tương ứng, giữ nội dung đã nhập và có mô tả cạnh trường. Cách đặt focus sau lỗi cần được thiết kế, kiểm tra với bàn phím và công nghệ hỗ trợ, rồi ghi thành yêu cầu sản phẩm; không nói tiêu chí 3.3.1 bắt buộc đúng một bố cục này.

Nếu thông báo kết quả được thêm động mà không chuyển ngữ cảnh, cần xét ACC-04. Không tùy tiện đưa focus tới mọi thông báo nhỏ hoặc phát thông báo lặp đến mức cản trở người dùng đang nhập.

### 5.3. Số tiền, chứng từ và trạng thái

**Số tiền:** nhãn và hướng dẫn phải nêu đơn vị. Ví dụ, dữ liệu số `20000000` có thể được hiển thị thành `20.000.000 đồng`. Cần thống nhất định dạng nhập và dấu phân cách được chấp nhận, đặc biệt khi có nhiều thiết lập ngôn ngữ. Không âm thầm làm tròn một giá trị có phần thập phân để vượt qua quy tắc số nguyên.

**Chứng từ:** tải tệp lên chưa tự chứng minh bộ chứng từ đã đủ. Nếu có bước xác minh, giao diện phải phân biệt đã tải tệp, đang chờ xác minh và đã đủ chứng từ theo quy trình được xác nhận. Bài chưa cung cấp thời gian hoặc người chịu trách nhiệm xác minh, nên đó là câu hỏi cần khai thác.

**Trạng thái:** màu có thể bổ sung khả năng nhận biết nhưng trong phương án này luôn có nhãn chữ và ý nghĩa rõ. “Cần bổ sung” phải dẫn tới việc người dùng cần làm; “Chờ duyệt” phải cho biết tình trạng đã ghi nhận, không bị diễn đạt thành “Đã duyệt”.

### 5.4. Nhất quán giữa nhiều màn hình và vai trò

| Thành phần | Quy ước đề xuất | Trường hợp cần khác biệt rõ |
|---|---|---|
| Lưu nháp | Cùng ý nghĩa chưa gửi ở màn hình tạo và sửa | Không dùng cùng nhãn cho một thao tác vừa lưu vừa gửi duyệt |
| Gửi phiếu | Chuyển phiếu vào kiểm tra và định tuyến theo quy tắc | Nút bắt đầu xử lý của người duyệt có tác động khác, cần nhãn khác |
| Cấp duyệt | Cùng cách gọi “trưởng bộ phận”, “giám đốc” trong thông báo và lịch sử | Có thể ẩn thao tác không thuộc quyền, nhưng trạng thái không bị đổi nghĩa |
| Chứng từ | Cùng cách phân biệt tệp đã tải và kết quả đủ chứng từ | Màn hình người gửi và người kiểm tra có trách nhiệm khác nhau |
| Lỗi tiền | Cùng quy tắc số nguyên dương trên tạo và sửa | Thông báo có thể nêu thêm ngữ cảnh nhưng không chấp nhận giá trị khác |

Sự nhất quán cần cả dữ liệu và lời hiển thị. Nếu màn hình danh sách ghi “chờ trưởng bộ phận” còn chi tiết đã giao giám đốc, việc cùng màu và cùng kiểu chữ không giải quyết được vấn đề.

## 6. Tổ chức kiểm chứng và bằng chứng nghiệm thu

### 6.1. Ma trận môi trường

Không viết “hoạt động với trình đọc màn hình” mà không có tổ hợp thử. Một ma trận dự kiến có thể gồm:

| Tổ hợp | Điều kiện cần điền trước khi thử | Nhiệm vụ chính |
|---|---|---|
| ENV-01 | Hệ điều hành và trình duyệt máy tính thuộc phạm vi hỗ trợ, chỉ bàn phím | Nhập, chọn chứng từ, gửi, xử lý lỗi, theo dõi kết quả |
| ENV-02 | Hệ điều hành, trình duyệt và trình đọc màn hình với phiên bản cụ thể | Nhận biết trường, trạng thái điều khiển, lỗi và thông báo động |
| ENV-03 | Thiết bị/trình duyệt được hỗ trợ, kích thước khung nhìn và mức zoom cụ thể | Đọc hướng dẫn, không mất chức năng, tiếp cận nút hành động |
| ENV-04 | Thiết bị cảm ứng thuộc phạm vi hỗ trợ, hướng màn hình và phương thức nhập | Nhập số tiền, chọn tệp, kích hoạt đúng vùng đích |

Đây là mẫu lựa chọn môi trường, chưa khẳng định đã kiểm tra một thiết bị cụ thể. Nếu hỗ trợ nhiều tổ hợp, chọn phạm vi theo người dùng và rủi ro rồi ghi rõ; một tổ hợp đạt chưa chứng minh tất cả tổ hợp đều đạt.

### 6.2. Kết hợp nhiều cách đánh giá

- Rà soát yêu cầu và nguyên mẫu để phát hiện thuật ngữ mơ hồ, nút có tác động khó đoán và trạng thái còn thiếu.
- Kiểm tra tự động các vấn đề mà công cụ hỗ trợ phát hiện được.
- Kiểm tra thủ công bàn phím, focus, nhãn, lỗi, thông báo và thay đổi bố cục.
- Kiểm tra với công nghệ hỗ trợ trong tổ hợp đã chốt.
- Quan sát người dùng thực hiện nhiệm vụ để tìm rào cản và đo kết quả usability.

Công cụ không thể tự kiểm tra mọi khía cạnh tiếp cận và vẫn cần đánh giá của con người. Kết quả không báo lỗi không tự chứng minh toàn bộ luồng tiếp cận được. Xem [W3C WAI: Selecting Web Accessibility Evaluation Tools](https://www.w3.org/WAI/test-evaluate/tools/selecting/).

### 6.3. Bằng chứng nên gắn với từng yêu cầu

| Yêu cầu | Bằng chứng gợi ý |
|---|---|
| USAB-01 | Kịch bản, bảng từng lượt thử, thời gian, có/không có hỗ trợ, lý do thất bại |
| ACC-01 | Đường đi bằng bàn phím và kết quả từng bước, bao gồm hộp thoại và sửa lỗi |
| ACC-02 đến ACC-04 | Kết quả kiểm tra tên/vai trò/trạng thái, ghi nhận thông tin công nghệ hỗ trợ thông báo |
| ACC-05 đến ACC-08 | Số đo và trạng thái đã kiểm tra, khung nhìn/zoom, trường hợp focus gần vùng che |
| CONS-01 | Danh mục màn hình và đối chiếu nhãn, tác động, trạng thái trước/sau |
| Quy tắc định tuyến | Mã phiếu thử, dữ liệu, kết quả kiểm tra, cấp được giao và trạng thái thực tế |

Ảnh chụp có thể ghi lại trình bày nhưng không chứng minh mọi hành vi bàn phím hoặc nội dung trình đọc màn hình nhận được. Kết hợp đúng loại bằng chứng với kết luận cần đưa ra.

## 7. Đọc kết quả đo mà không nhầm nguyên nhân

### 7.1. Chỉ số của tác vụ người dùng

Có thể đề xuất bộ chỉ số sau; mỗi chỉ số cần có định nghĩa, cách thu và người xác nhận:

```text
Tỷ lệ hoàn tất đúng nhiệm vụ trong tập lượt thử
= Số lượt đạt đúng kết quả theo kịch bản / Tổng lượt được đánh giá × 100%
```

Thời gian tác vụ có thể tính từ lúc người tham gia bắt đầu nhiệm vụ đến khi nhận biết đúng kết quả hoặc đến điều kiện dừng. Cần định nghĩa có tính thời gian chờ hệ thống, đọc hướng dẫn hay chuẩn bị tệp không. Báo các lượt không hoàn tất riêng, tránh chỉ tính thời gian của người làm được rồi kết luận cả luồng đều nhanh.

Một số dữ liệu khác là số lần nhập sai, số lần cần người điều phối hỗ trợ, số lần quay lại tìm thông tin và đánh giá tự báo của người tham gia. Mức hài lòng không thay thế bằng chứng hoàn tất đúng. Người dùng có thể thấy màn hình đẹp nhưng vẫn hiểu sai trạng thái phiếu.

Nếu thử lại cùng người với cùng kịch bản, cần lưu ý ảnh hưởng học được từ lần trước. So sánh hai phiên bản phải ghi điều kiện thử, dữ liệu nhiệm vụ và cách sắp xếp lượt; không mặc nhiên quy toàn bộ chênh lệch cho thay đổi giao diện.

### 7.2. Thời gian chờ duyệt là phép đo khác

Tình huống bắt buộc có đo thời gian chờ. Một định nghĩa đề xuất cần xác nhận là:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Công thức này không phải thời gian người dùng điền biểu mẫu và cũng không phải toàn bộ thời gian tới quyết định cuối cùng. Cần thống nhất thời gian liên tục hay giờ làm việc, cách nhận diện từng lượt, lượt còn mở và dữ liệu thiếu mốc.

Ví dụ giả lập: người dùng mất 2 phút gửi đúng phiếu; phiếu vào hàng lúc 09:00 và người duyệt bắt đầu lúc 10:00. Theo thời gian liên tục, thời gian chờ là 60 phút. Cải thiện biểu mẫu có thể giảm 2 phút thao tác nhưng không đủ căn cứ kết luận tự nó sẽ giảm 60 phút trong hàng chờ.

Nếu một lượt chưa bắt đầu xử lý, có thể báo tuổi chờ tại thời điểm chốt theo định nghĩa đã chọn; không coi thời gian chờ bằng 0. Nếu mốc thiếu hoặc đảo ngược, tách dữ liệu cần xử lý trước khi tính tổng hợp.

### 7.3. Tỷ lệ sai cấp và tính nhất quán dữ liệu

Đề xuất đo lần định tuyến đầu:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần giữ cấp thực tế chọn lần đầu, phiên bản đầu vào và quy tắc dùng để đối chiếu. Cấp hiện tại sau khi sửa không thay thế lịch sử lần đầu. Phiếu số tiền không hợp lệ hoặc thiếu chứng từ nhưng vẫn bị đẩy vào hàng chờ là vi phạm điều kiện tiếp nhận, báo riêng theo định nghĩa này.

Nếu có 10 phiếu đủ điều kiện được định tuyến lần đầu và 1 phiếu sai cấp thì tỷ lệ là 10%. Nếu trong kỳ không có phiếu thuộc mẫu số, báo chưa có tập dữ liệu để đánh giá, không tự ghi 0%.

Nhất quán trải nghiệm cần kiểm tra xem người dùng nhìn thấy cấp nào; chỉ số sai cấp cần đối chiếu cấp thực tế hệ thống giao. Một nhãn hiển thị sai và một quyết định định tuyến sai có thể cùng gây hiểu nhầm nhưng là hai lỗi cần phân biệt để tìm nguyên nhân và sửa đúng nơi.

## 8. Bài tập thực hành

Các ngưỡng và bối cảnh bổ sung trong mục này là dữ liệu giả lập để thực hành. Không tự coi chúng là yêu cầu đã phê duyệt của một tổ chức.

### Bài 1. Viết lại yêu cầu mơ hồ

Viết lại ba câu sau thành yêu cầu có thể kiểm tra:

1. “Biểu mẫu phải dễ dùng.”
2. “Người dùng khuyết tật cũng sử dụng được.”
3. “Các màn hình phải nhất quán.”

Với mỗi câu, ghi nhiệm vụ, nhóm người dùng, điều kiện thử, kết quả quan sát được và điểm còn cần xác nhận. Nếu tự đặt ngưỡng, đánh dấu đó là ngưỡng đề xuất.

### Bài 2. Thiết kế phản hồi đúng quy tắc

Người gửi thao tác trên biểu mẫu bằng bàn phím. Với từng trường hợp, ghi kết quả nghiệp vụ, thông điệp đề xuất và bằng chứng cần kiểm tra về tương tác:

| Ca | Số tiền, đồng | Chứng từ |
|---|---:|---|
| F1 | 0 | Thiếu |
| F2 | 19.999.999 | Thiếu |
| F3 | 19.999.999 | Đủ |
| F4 | 20.000.000 | Đủ |
| F5 | 20.000.000,5 | Đủ |

F5 được hiểu là giá trị có phần thập phân. Không tự làm tròn. Với F1, chỉ ra vì sao chưa được chọn cấp theo nhánh “dưới 20 triệu”.

### Bài 3. Đánh giá thông báo lỗi và thông báo trạng thái

Một nguyên mẫu có ba đặc điểm:

- Khi số tiền sai, chỉ viền ô bằng màu đỏ, không có mô tả bằng chữ.
- Sau khi gửi thành công, chữ “Đã gửi” xuất hiện trên trang nhưng người dùng trình đọc màn hình không nhận biết được thay đổi đó; không có chuyển ngữ cảnh.
- Sau khi người dùng sửa lỗi, ứng dụng luôn đưa focus về đầu trang dù chưa gửi lại.

Nêu vấn đề của từng đặc điểm. Liên hệ tiêu chí phù hợp khi có căn cứ; với lựa chọn tương tác do sản phẩm tự quy định, đừng gọi nó là một yêu cầu bắt buộc nguyên văn của tiêu chuẩn.

### Bài 4. Đọc kết quả thử nghiệm

Mục tiêu giả lập là USAB-01 với 10 lượt thử. Có 8 lượt đạt đúng trong 180 giây không cần chỉ dẫn từng bước, 1 lượt nhờ chỉ dẫn và 1 lượt không thể hoàn tất vì hộp thoại chọn tệp không thao tác được bằng bàn phím.

Tính kết quả theo ngưỡng giả lập. Có thể kết luận toàn bộ trải nghiệm đã đạt để bỏ qua lỗi bàn phím không? Nêu thông tin cần bổ sung trước khi so sánh với phiên bản trước.

### Bài 5. Phát hiện diễn giải quá mức về WCAG

Đánh giá các phát biểu:

1. “Nút có hình biểu tượng 16 × 16 pixel chắc chắn không đạt 2.5.8.”
2. “Mọi chữ chỉ cần 3:1 vì nhìn đủ lớn.”
3. “Focus chỉ bị che một phần thì luôn đạt mọi tiêu chí về focus.”
4. “Công cụ tự động không báo lỗi nên toàn bộ quy trình đã phù hợp mức AA.”
5. “Người gửi và giám đốc phải có màn hình giống hệt để nhất quán.”

Với mỗi câu chưa đủ căn cứ, chỉ ra dữ liệu hoặc điều kiện còn thiếu.

### Bài 6. Phân biệt các phép đo

Một người dùng cần 2 phút hoàn tất gửi đúng phiếu. Phiếu vào hàng lúc 09:00, bắt đầu xử lý lúc 10:00, có quyết định cuối cùng lúc 10:20 cùng ngày. Trong kỳ có 10 phiếu đủ điều kiện định tuyến lần đầu, 1 phiếu chọn sai cấp; có thêm 2 phiếu thiếu chứng từ vẫn bị đẩy vào hàng.

Tính thời gian chờ liên tục theo công thức mục 7 và tỷ lệ sai cấp theo định nghĩa của bài. Nêu cách báo hai phiếu thiếu chứng từ. Vì sao không dùng 80 phút làm thời gian chờ theo định nghĩa đã chọn?

## 9. Tự đối chiếu

### Bài 1

Có thể dùng USAB-01 làm mẫu cho câu dễ dùng, nhưng phải bổ sung tuyển người, kịch bản, điều kiện hỗ trợ và cách chấm kết quả đúng. Với tiếp cận, xác định rõ phạm vi hành trình, mục tiêu tham chiếu và các tổ hợp kiểm tra, rồi viết một hành vi như hoàn tất luồng bằng bàn phím. Với nhất quán, dùng danh mục chức năng và quy ước nhãn/tác động tương tự CONS-01.

Một câu hợp lệ không nhất thiết có tỷ lệ hoặc số giây. “Mọi chức năng trong luồng này thao tác được bằng giao diện bàn phím theo điều kiện đã xác định” có thể kiểm tra bằng đường đi và kết quả. Điều quan trọng là bỏ tính mơ hồ và có đủ bằng chứng.

### Bài 2

| Ca | Kết quả nghiệp vụ | Nội dung cần giúp người dùng hiểu |
|---|---|---|
| F1 | Chưa qua điều kiện số tiền; chưa chọn cấp, chưa vào hàng | Số tiền phải là số nguyên dương; biết vị trí sửa |
| F2 | Trả lại để bổ sung; chưa chọn cấp, chưa vào hàng | Cần bổ sung chứng từ trước khi gửi duyệt |
| F3 | Chờ trưởng bộ phận duyệt | Đã ghi nhận vào đúng hàng chờ, chưa phải đã duyệt |
| F4 | Chờ giám đốc duyệt | Đúng 20 triệu thuộc giám đốc |
| F5 | Chưa qua điều kiện số nguyên; chưa chọn cấp | Phần thập phân không hợp lệ, không âm thầm làm tròn |

Với F1 và F5, kiểm tra mô tả lỗi bằng chữ, trường liên quan và đường thao tác sửa bằng bàn phím. Với F2, kiểm tra đường bổ sung và sự phân biệt giữa tệp đã tải với kết quả đủ chứng từ. Với F3–F4, kiểm tra trạng thái thực tế khớp thông báo và công nghệ hỗ trợ nhận biết kết quả theo cách trình bày được chọn.

Không định tuyến F1 chỉ vì 0 nhỏ hơn 20 triệu: kiểm tra số nguyên dương đứng trước chọn cấp. Nếu mẫu biểu đồng thời chỉ ra thông tin chứng từ chưa hoàn thiện, điều đó không cho phép bỏ qua hoặc đảo thứ tự xử lý nghiệp vụ bắt buộc.

### Bài 3

Chỉ dùng viền đỏ không cung cấp mô tả lỗi bằng chữ, cần sửa theo yêu cầu nhận diện lỗi ở 3.3.1; trong phương án của bài cũng không dựa riêng màu để truyền đạt kết quả. Thông báo động “Đã gửi” trong trường hợp đã nêu cần được xem xét theo 4.1.3 để công nghệ hỗ trợ có thể thông báo mà không phải chuyển focus.

Việc luôn đưa focus về đầu trang sau mỗi lần sửa có thể làm người dùng mất vị trí và tốn công quay lại. Cần xác định hành vi focus phù hợp và kiểm chứng với luồng thực tế. Không kết luận mọi trường hợp đưa focus lên đầu trang đều vi phạm cùng một tiêu chí; phải xem điều gì kích hoạt, ý nghĩa thay đổi và hành vi cụ thể.

### Bài 4

Có 8/10 lượt đáp ứng định nghĩa thành công của USAB-01, tương ứng 80%; ngưỡng số lượng giả lập đạt. Lượt cần chỉ dẫn không nằm trong 8 lượt thành công độc lập. Lỗi chặn bàn phím vẫn cần được ghi và xử lý theo yêu cầu tương ứng, không được bù bằng tỷ lệ chung.

Chưa thể kết luận cho toàn bộ người dùng hay cho mọi tổ hợp tiếp cận. Khi so sánh phiên bản, cần biết nhóm người tham gia, mức quen hệ thống, nhiệm vụ, thứ tự thử, dữ liệu, điều kiện hỗ trợ, thiết bị và cách tính thời gian/thành công có tương đương không.

### Bài 5

1. Chưa đủ căn cứ: cần đo vùng đích thật bằng CSS pixel và xét ngoại lệ, không chỉ đo hình biểu tượng.
2. Không đúng: 3:1 là mốc cho chữ lớn theo định nghĩa tiêu chí; chữ thường cần 4,5:1 khi thuộc phạm vi, đồng thời xét ngoại lệ đúng.
3. Không đủ căn cứ: 2.4.11 mức AA nói về không che hoàn toàn thành phần; còn phải kiểm tra khả năng thấy focus và các tiêu chí liên quan. Dự án có thể chọn yêu cầu mạnh hơn.
4. Không đúng: công cụ không tự kiểm tra mọi khía cạnh; còn cần kiểm tra thủ công, hành trình đầy đủ và điều kiện của phạm vi đánh giá.
5. Không đúng: vai trò có thể có chức năng khác nhau; cần giữ ý nghĩa, thuật ngữ và hành vi dễ nhận biết của chức năng tương đương.

### Bài 6

Thời gian tác vụ người dùng là 2 phút theo dữ kiện, còn thời gian chờ duyệt là 60 phút. Khoảng 09:00–10:20 gồm cả lúc đã bắt đầu xử lý, nên 80 phút không phải thời gian chờ theo định nghĩa đã chọn.

Tỷ lệ sai cấp lần đầu là `1/10 × 100% = 10%`. Hai phiếu thiếu chứng từ bị đẩy vào hàng là vi phạm điều kiện tiếp nhận và báo riêng; không thêm chúng vào mẫu số 10 của chỉ số này. Việc nhìn thấy kết quả trên màn hình phải được đối chiếu với dữ liệu định tuyến, không chỉ với nhãn đang hiển thị sau khi đã sửa lỗi.

## 10. Phối hợp để yêu cầu không dừng ở bản mô tả

| Bên tham gia | Nội dung cần thống nhất trong bài toán |
|---|---|
| Người dùng và đại diện nghiệp vụ | Mục tiêu, thuật ngữ, hậu quả sai thao tác, điều gì được coi là hoàn tất đúng |
| BA | Phạm vi, quy tắc, giả định, tiêu chí và truy vết đến bằng chứng |
| Người thiết kế trải nghiệm và nội dung | Cách trình bày, đường tương tác, phản hồi, trạng thái rỗng/lỗi/chờ |
| Nhóm phát triển | Hành vi thành phần, dữ liệu trạng thái, tương thích với tổ hợp hỗ trợ |
| Người kiểm thử và chuyên môn tiếp cận | Phương pháp đánh giá, ca kiểm tra, giới hạn bằng chứng và phát hiện rào cản |
| Người chịu trách nhiệm sản phẩm | Mức mục tiêu và thứ tự xử lý dựa trên ảnh hưởng, yêu cầu đã cam kết và bằng chứng |

Không chỉ kiểm tra trạng thái lý tưởng có dữ liệu đẹp. Cần cả số tiền không hợp lệ, chứng từ thiếu, phản hồi chưa rõ, bố cục hẹp và lần quay lại sửa. Nếu một thành phần được dùng lại ở nhiều màn hình, thay đổi nó cần được đánh giá ở các bối cảnh có ảnh hưởng thay vì mặc nhiên cho rằng một lần kiểm tra bao phủ mọi nơi.

Khi đưa bài vào hồ sơ năng lực BA, có thể trình bày một chuỗi ngắn: quan sát rào cản → nhu cầu → yêu cầu có phạm vi → nguyên mẫu → ca kiểm tra → bằng chứng → quyết định cần làm tiếp. Giữ nhãn “giả lập” cho ngưỡng và số liệu của bài; không trình bày chúng như kết quả nghiên cứu đã diễn ra trong một tổ chức thật.
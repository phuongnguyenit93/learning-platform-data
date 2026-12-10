# Thiết kế điều kiện tiếp cận bằng bàn phím hoặc công nghệ hỗ trợ

Một chức năng chỉ thực sự sử dụng được khi người dùng có thể tìm thấy, hiểu và thao tác với nó bằng phương thức nhập phù hợp. Người dùng có thể điều hướng hoàn toàn bằng bàn phím, dùng trình đọc màn hình, phóng to nội dung, bật chế độ tương phản cao, dùng điều khiển bằng giọng nói hoặc kết hợp nhiều công nghệ hỗ trợ. Nếu một nút chỉ hoạt động khi click chuột, một hộp thoại không quản lý focus hoặc một thông báo lỗi không được đọc lên, luồng nghiệp vụ có thể bị chặn dù giao diện vẫn hiển thị đúng với người dùng chuột.

Trong kiểm thử phần mềm, khả năng tiếp cận (accessibility, thường viết tắt là a11y) cần được chuyển thành các điều kiện kiểm thử có thể quan sát và truy vết. Không nên dừng ở nhận xét chung như “trang hỗ trợ screen reader” hoặc “có thể dùng bàn phím”. Cần xác định người dùng có thể đi tới thành phần nào, phím nào kích hoạt hành động, focus di chuyển ra sao, công nghệ hỗ trợ nhận được tên/vai trò/trạng thái nào và thông tin thay đổi được thông báo như thế nào.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này hướng dẫn thiết kế test condition cho bàn phím và công nghệ hỗ trợ. Nội dung bao gồm tiêu chí WCAG liên quan, thứ tự focus, thao tác của các widget, tên và ngữ nghĩa truy cập, biểu mẫu, thông báo động, hộp thoại, điều hướng trong ứng dụng web, kiểm thử thủ công với trình đọc màn hình và cách kết hợp kiểm thử tự động với kiểm thử thực tế.

## 1. Chuyển yêu cầu accessibility thành điều kiện kiểm thử

Yêu cầu phi chức năng thường được viết ở mức mục tiêu: “Người dùng có thể sử dụng toàn bộ chức năng mà không cần chuột” hoặc “Trình đọc màn hình có thể đọc các thành phần trên trang”. Để kiểm thử được, cần chia mục tiêu thành hành vi cụ thể.

Ví dụ với yêu cầu “người dùng có thể gửi biểu mẫu đăng ký bằng bàn phím”:

- Người dùng có thể đưa focus tới từng trường và nút gửi bằng phím Tab.
- Thứ tự focus phản ánh thứ tự thao tác hợp lý.
- Focus đang ở đâu luôn nhận biết được bằng dấu hiệu trực quan.
- Người dùng có thể nhập, chọn tùy chọn và kích hoạt nút bằng phím phù hợp.
- Trường bắt buộc, hướng dẫn và lỗi được liên kết với trường tương ứng.
- Trình đọc màn hình nhận được tên, vai trò, trạng thái và thông tin lỗi.
- Khi gửi biểu mẫu thất bại, người dùng được hướng tới hoặc được thông báo về lỗi.
- Khi gửi thành công, kết quả được thông báo mà không làm mất focus một cách khó hiểu.

Mỗi điều kiện cần có đầu vào, thao tác, kết quả mong đợi và bằng chứng. Ví dụ, “nhấn Tab qua biểu mẫu” là thao tác; “focus đi qua tên, email, mật khẩu, điều khoản và nút gửi theo thứ tự có ý nghĩa, không bỏ sót điều khiển” là kết quả có thể quan sát.

### Các nhóm điều kiện cần phân rã

| Nhóm | Câu hỏi kiểm thử |
|---|---|
| Khả năng vận hành bằng bàn phím | Mọi chức năng có thể thực hiện mà không cần chuột hoặc thao tác chạm không? |
| Điều hướng và focus | Người dùng biết focus ở đâu, đi tới và rời khỏi thành phần như thế nào? |
| Ngữ nghĩa truy cập | Tên, vai trò, giá trị và trạng thái được công bố cho công nghệ hỗ trợ không? |
| Trình đọc màn hình | Nội dung, cấu trúc, hướng dẫn và kết quả có được đọc theo trình tự có ý nghĩa không? |
| Nội dung động | Thay đổi, lỗi, trạng thái tải và kết quả bất đồng bộ có được thông báo không? |
| Biểu mẫu | Nhãn, hướng dẫn, trường bắt buộc và lỗi có được nhận biết và liên kết không? |
| Hộp thoại và widget | Focus được đưa vào, giữ trong phạm vi cần thiết và trả về đúng nơi không? |
| Tương thích | Hành vi có hoạt động trong tổ hợp trình duyệt và công nghệ hỗ trợ được hỗ trợ không? |

## 2. Xác định tiêu chuẩn và phạm vi áp dụng

WCAG (Web Content Accessibility Guidelines) là bộ hướng dẫn được dùng rộng rãi để đánh giá khả năng tiếp cận nội dung web. Khi thiết kế test, cần ghi rõ phiên bản và mức tuân thủ mà sản phẩm cam kết, chẳng hạn WCAG 2.2 mức AA. Không nên chỉ ghi “đạt WCAG” vì điều đó không xác định phiên bản, mức A/AA/AAA hay phạm vi trang và trạng thái được đánh giá.

Các tiêu chí WCAG thường liên quan đến bàn phím và công nghệ hỗ trợ gồm:

| Tiêu chí | Mức | Nội dung cần chuyển thành test |
|---|---:|---|
| 1.3.1 Info and Relationships | A | Nhãn, nhóm trường, heading, danh sách và quan hệ được biểu diễn bằng cấu trúc có thể nhận biết |
| 1.3.2 Meaningful Sequence | A | Trình tự nội dung có ý nghĩa khi được đọc tuần tự |
| 1.4.3 Contrast (Minimum) | AA | Độ tương phản của văn bản đáp ứng ngưỡng theo loại nội dung |
| 1.4.11 Non-text Contrast | AA | Thành phần giao diện và trạng thái cần thiết có đủ tương phản |
| 2.1.1 Keyboard | A | Chức năng vận hành được bằng giao diện bàn phím |
| 2.1.2 No Keyboard Trap | A | Focus có thể đi vào và rời khỏi thành phần bằng bàn phím |
| 2.1.4 Character Key Shortcuts | A | Nếu có phím tắt chỉ dùng ký tự đơn, người dùng có thể tắt, remap hoặc giới hạn phím tắt theo focus, theo điều kiện của tiêu chí |
| 2.4.3 Focus Order | A | Thứ tự focus giữ được ý nghĩa và khả năng thao tác |
| 2.4.7 Focus Visible | AA | Có chỉ báo trực quan khi điều khiển nhận focus |
| 2.4.11 Focus Not Obscured (Minimum) | AA, WCAG 2.2 | Thành phần đang focus không bị che khuất hoàn toàn bởi nội dung do tác giả tạo |
| 2.5.7 Dragging Movements | AA, WCAG 2.2 | Có cách thực hiện tương đương không cần kéo nếu thao tác kéo không thiết yếu |
| 2.5.8 Target Size (Minimum) | AA, WCAG 2.2 | Mục tiêu tương tác đạt tối thiểu 24 x 24 CSS px hoặc thuộc ngoại lệ được quy định |
| 3.3.2 Labels or Instructions | A | Có nhãn hoặc hướng dẫn khi nội dung yêu cầu người dùng nhập liệu |
| 4.1.2 Name, Role, Value | A | Tên, vai trò và trạng thái/giá trị của thành phần được xác định bằng chương trình |
| 4.1.3 Status Messages | AA | Thông báo trạng thái có thể được công nghệ hỗ trợ nhận biết mà không cần chuyển focus |

Danh sách trên chỉ là các tiêu chí tiêu biểu cho chủ đề, không phải toàn bộ WCAG. Một giao diện còn có thể chịu các tiêu chí về màu sắc, phóng to, reflow, lỗi nhập liệu, ngôn ngữ, thời gian và nhiều nội dung khác.

### Ghi rõ nguồn yêu cầu

Với mỗi test condition, lưu:

- Phiên bản tiêu chuẩn, ví dụ WCAG 2.2.
- Success Criterion ID và mức A/AA/AAA.
- Yêu cầu sản phẩm hoặc chính sách nội bộ liên quan.
- Thành phần và trạng thái giao diện được kiểm tra.
- Tổ hợp trình duyệt/công nghệ hỗ trợ nếu có yêu cầu tương thích.

Không kết luận một trang tuân thủ toàn bộ WCAG chỉ vì một số test bàn phím hoặc trình đọc màn hình đã pass. Phạm vi kết luận phải khớp phạm vi đánh giá.

## 3. Phân biệt bàn phím, trình đọc màn hình và các công nghệ hỗ trợ

Các phương thức này có liên quan nhưng cần test riêng.

**Kiểm thử bàn phím** xác minh người dùng có thể di chuyển focus, kích hoạt điều khiển và hoàn thành tác vụ bằng bàn phím. Có thể thực hiện mà không bật trình đọc màn hình.

**Kiểm thử trình đọc màn hình** xác minh nội dung và giao diện được công bố qua accessibility tree có tên, vai trò, trạng thái, cấu trúc và thông báo phù hợp. Người kiểm thử thường kết hợp bàn phím với lệnh đọc hoặc chế độ điều hướng của trình đọc màn hình.

**Kiểm thử công nghệ hỗ trợ khác** có thể bao gồm điều khiển bằng giọng nói, phóng to, kính lúp, bàn phím ảo, switch control hoặc chế độ tương phản cao. Mỗi công nghệ có cách tương tác riêng, nên cần gắn test với nhóm người dùng và nền tảng được sản phẩm hỗ trợ.

### Ma trận phương thức

| Phương thức | Bằng chứng cần thu thập |
|---|---|
| Chỉ bàn phím | Thứ tự focus, chỉ báo focus, phím kích hoạt, khả năng thoát |
| Trình đọc màn hình + bàn phím | Tên, vai trò, trạng thái, hướng dẫn, thông báo và thứ tự đọc |
| Điều khiển bằng giọng nói | Thành phần có tên dễ gọi, lệnh có thể xác định đúng đích |
| Phóng to/kính lúp | Focus và nội dung quan trọng vẫn tìm thấy được khi vùng nhìn bị thu hẹp |
| Switch control | Điều khiển có thể được duyệt và kích hoạt bằng cơ chế chuyển mục |
| Tương phản cao | Focus, trạng thái và đường viền điều khiển vẫn nhận biết được |

Không nên dùng một test “screen reader pass” để đại diện cho mọi công nghệ hỗ trợ. Cũng không nên coi việc bật trình đọc màn hình là điều kiện bắt buộc cho test bàn phím cơ bản, vì hai nhóm lỗi có thể độc lập.

## 4. Xây dựng ma trận hỗ trợ trình duyệt và công nghệ hỗ trợ

Trình đọc màn hình sử dụng accessibility API của hệ điều hành và trình duyệt. Cùng một trang có thể được công bố khác nhau tùy tổ hợp trình duyệt, hệ điều hành và công nghệ hỗ trợ.

Ví dụ các tổ hợp thường được đưa vào ma trận kiểm thử:

| Nền tảng | Trình duyệt | Công nghệ hỗ trợ |
|---|---|---|
| Windows | Chrome hoặc Edge | NVDA |
| Windows | Firefox hoặc Chrome | NVDA |
| Windows | Edge | Narrator |
| macOS | Safari | VoiceOver |
| iOS | Safari | VoiceOver |
| Android | Chrome | TalkBack |
| Windows, nếu sản phẩm yêu cầu | Chrome/Edge | JAWS |

Đây là ví dụ để xây dựng ma trận, không phải cam kết rằng mọi sản phẩm phải hỗ trợ tất cả tổ hợp. Nhóm sản phẩm cần xác định tổ hợp chính thức dựa trên người dùng mục tiêu, nền tảng phát hành, dữ liệu sử dụng và yêu cầu hợp đồng.

### Chọn mức kiểm tra

- **Tổ hợp chính:** chạy đầy đủ luồng bàn phím và trình đọc màn hình quan trọng.
- **Tổ hợp phụ:** chạy smoke test trên các mẫu trang và widget có rủi ro.
- **Thiết bị thực:** dùng khi hành vi phụ thuộc cảm ứng, switch control hoặc VoiceOver/TalkBack trên thiết bị.
- **Kiểm tra phiên bản:** ghi lại phiên bản trình duyệt, hệ điều hành và screen reader khi tạo bằng chứng.

Không giả định lời đọc phải giống hệt từng từ giữa các screen reader. Cần xác minh thông tin được công bố là đầy đủ và đúng ngữ nghĩa; câu chữ, thứ tự đọc chi tiết hoặc phím tắt có thể khác nhau theo công cụ.

## 5. Thiết kế test cho điều hướng bàn phím cơ bản

Các phím phổ biến:

| Phím | Hành vi thường gặp |
|---|---|
| Tab | Chuyển tới phần tử có thể nhận focus tiếp theo |
| Shift + Tab | Chuyển tới phần tử có thể nhận focus trước đó |
| Enter | Kích hoạt link hoặc button theo semantics của phần tử |
| Space | Kích hoạt button và checkbox; với một số widget, có semantics riêng |
| Escape | Đóng hoặc hủy một lớp giao diện nếu widget hỗ trợ |
| Mũi tên | Di chuyển bên trong một số widget như tablist, radio group, menu hoặc listbox |
| Home / End | Đi tới phần tử đầu/cuối trong một số widget |

Không áp đặt cùng một phím cho mọi thành phần. Hành vi cần tuân theo semantics HTML hoặc mẫu tương tác đã chọn cho widget. Ví dụ, Tab thường di chuyển giữa các điểm focus trong trang; với một tablist theo mẫu ARIA Authoring Practices, phím mũi tên thường di chuyển giữa các tab còn Tab rời tablist tới vùng nội dung.

### Test case điều hướng toàn trang

1. Tải trang ở trạng thái ban đầu.
2. Không dùng chuột hoặc chạm.
3. Nhấn Tab tuần tự qua các điều khiển.
4. Ghi nhận từng phần tử nhận focus.
5. Xác minh chỉ báo focus nhìn thấy được.
6. Nhấn Shift + Tab để đi ngược.
7. Kích hoạt các chức năng bằng phím tương ứng.
8. Xác minh focus không bị mất hoặc nhảy tới vị trí khó hiểu sau cập nhật.
9. Xác minh có thể rời khỏi mọi thành phần bằng bàn phím.

### Các trường hợp cần kiểm tra

- Link, button và các điều khiển biểu mẫu đều có thể nhận focus khi cần.
- Phần tử không tương tác không xuất hiện trong thứ tự Tab nếu không có lý do thiết kế.
- Thứ tự focus phù hợp với thứ tự đọc và luồng nghiệp vụ.
- Không có phần tử bị bỏ qua dù vẫn là chức năng bắt buộc.
- Không có focus ẩn dưới header cố định, banner hoặc dialog khác.
- Khi nội dung được thêm hoặc xóa, focus vẫn ở vị trí có ý nghĩa.
- Không có vòng lặp focus ngoài hành vi modal có chủ đích.

## 6. Thứ tự focus và chỉ báo focus

Focus order là thứ tự mà người dùng bàn phím đi qua các thành phần. Thứ tự này cần hỗ trợ ý nghĩa và thao tác, không chỉ phản ánh thứ tự DOM một cách máy móc nếu DOM không hợp lý.

### Test Focus Order

Với một form gồm họ tên, email, mật khẩu, checkbox điều khoản và nút gửi:

- Tab đi theo thứ tự thao tác hợp lý.
- Shift + Tab đi ngược theo thứ tự tương ứng.
- Focus không nhảy từ đầu trang xuống footer rồi quay lại giữa form.
- Thành phần được mở bằng bàn phím có thứ tự focus phù hợp với nội dung mới.
- Khi đóng lớp giao diện, focus trở lại điểm gọi phù hợp.

Không nên dùng tabindex dương để ép thứ tự focus nếu có thể sửa thứ tự DOM. tabindex dương tạo một thứ tự ưu tiên riêng, khó duy trì và dễ lệch khỏi thứ tự đọc.

### Test Focus Visible

Khi từng điều khiển nhận focus:

- Có đường viền, nền, gạch chân hoặc chỉ báo tương đương đủ rõ.
- Chỉ báo không bị cắt bởi overflow hoặc bị che bởi lớp khác.
- Chỉ báo khác biệt với trạng thái hover và trạng thái chọn.
- Không phụ thuộc duy nhất vào thay đổi màu rất nhỏ.
- Focus vẫn nhận biết được trong các chế độ tương phản hoặc theme được hỗ trợ.

WCAG 2.2 mức AA có tiêu chí Focus Not Obscured (Minimum). Tiêu chí này tập trung vào việc thành phần đang focus không bị che khuất hoàn toàn bởi nội dung do tác giả tạo. Tiêu chí Focus Appearance là mức AAA; không tự động áp dụng nó như điều kiện AA trừ khi sản phẩm cam kết mức đó.

### Ví dụ test case

| ID | Đầu vào/thao tác | Kết quả mong đợi |
|---|---|---|
| KB-FOCUS-01 | Nhấn Tab từ đầu trang | Focus tới phần tử tương tác đầu tiên theo luồng |
| KB-FOCUS-02 | Nhấn Shift + Tab | Focus quay về phần tử trước đó |
| KB-FOCUS-03 | Tab qua header cố định | Focus đang chọn không bị che hoàn toàn |
| KB-FOCUS-04 | Focus button trong theme tương phản cao | Chỉ báo focus vẫn nhận biết được |
| KB-FOCUS-05 | Mở rồi đóng dialog | Focus trở về nút đã mở dialog hoặc điểm thay thế hợp lý |

## 7. Kiểm tra không có keyboard trap

Keyboard trap xảy ra khi người dùng đưa focus vào một thành phần nhưng không thể rời khỏi bằng bàn phím. Đây là lỗi nghiêm trọng vì có thể chặn toàn bộ hành trình.

### Kịch bản kiểm tra

- Dùng Tab để đưa focus vào thành phần.
- Thử các phím điều hướng được công bố.
- Dùng Shift + Tab để đi ngược.
- Dùng Escape hoặc phím thoát nếu widget quy định.
- Xác minh có thể rời khỏi thành phần và tiếp tục điều hướng trang.

**KB-FOCUS-08:** Đưa focus vào từng widget tương tác, dùng các phím được công bố rồi thử Tab và Shift + Tab để rời widget. Expected result: người dùng luôn có lối thoát bằng bàn phím; nếu cần một phím thoát đặc biệt, hướng dẫn đó phải có thể tìm thấy và hiểu được.

### Phân biệt modal focus containment với keyboard trap

Một dialog modal có thể giữ focus bên trong dialog trong khi nó đang mở. Đây là hành vi có chủ đích nếu người dùng có thể thao tác và đóng dialog bằng bàn phím, sau đó focus được trả về điểm gọi. Nó không phải keyboard trap nếu có lối thoát hoạt động và được nhận biết.

Test dialog modal cần:

- Focus được đưa vào dialog khi mở.
- Tab và Shift + Tab tuần hoàn trong các phần tử focusable của dialog theo thiết kế modal.
- Có nút đóng hoặc phương thức đóng bằng bàn phím được hỗ trợ.
- Khi đóng, focus quay về phần tử gọi hoặc vị trí hợp lý nếu phần tử gọi đã bị xóa.
- Nội dung nền không nhận thao tác khi modal còn mở, theo semantics modal.

Không đánh dấu lỗi chỉ vì Tab không đi ra nền khi modal đang mở. Hãy xác minh người dùng có thể đóng modal và tiếp tục luồng.

## 8. Kiểm tra ngữ nghĩa: tên, vai trò và trạng thái

Trình đọc màn hình cần nhận được thông tin về từng điều khiển. Một phần tử có thể nhìn giống nút nhưng nếu chỉ là div không có role và không hỗ trợ bàn phím, công nghệ hỗ trợ có thể công bố nó như văn bản thông thường.

Ba thuộc tính quan trọng:

- **Name (tên truy cập):** nội dung nhận diện mục đích của điều khiển.
- **Role (vai trò):** loại điều khiển như button, link, checkbox, textbox, tab hoặc dialog.
- **Value/State (giá trị/trạng thái):** giá trị hiện tại và trạng thái như checked, expanded, selected, disabled hoặc invalid.

Ví dụ, một nút có biểu tượng kính lúp cần tên truy cập như “Tìm kiếm”. Nếu screen reader chỉ đọc “button” hoặc tên rỗng, người dùng không biết mục đích.

### Nguồn tên truy cập

Tên truy cập có thể đến từ:

- Nội dung văn bản bên trong button hoặc link.
- label được liên kết với input.
- aria-label.
- aria-labelledby trỏ tới nội dung có ý nghĩa.
- alt của ảnh khi ảnh là nội dung hoặc điều khiển.

Ưu tiên nhãn hiển thị và quan hệ HTML chuẩn khi phù hợp. aria-label có thể cung cấp tên nhưng không thay thế nhãn hiển thị cần thiết cho người dùng khác. Nếu tên hiển thị và tên truy cập khác nhau, điều khiển bằng giọng nói có thể khó tìm đúng phần tử.

### Test Name, Role, Value

Với mỗi thành phần tương tác, kiểm tra:

- Tên truy cập mô tả đúng mục đích.
- Vai trò phù hợp với hành vi.
- Trạng thái hiện tại được công bố.
- Khi trạng thái thay đổi, accessibility tree được cập nhật.
- Thành phần disabled hoặc read-only được nhận biết đúng.
- Không có tên trùng gây nhầm lẫn trong cùng ngữ cảnh.

Ví dụ với nút mở bộ lọc:

| Trạng thái | Thông tin mong đợi |
|---|---|
| Đang đóng | Tên “Bộ lọc”, vai trò button, expanded=false |
| Đang mở | Tên “Bộ lọc”, vai trò button, expanded=true |
| Panel hiển thị | Panel có quan hệ điều khiển hoặc cấu trúc phù hợp |

Không chỉ kiểm tra attribute có tồn tại trong HTML. Cần xác minh semantics được công bố trong accessibility tree của trình duyệt và được screen reader nhận biết.

## 9. Ưu tiên HTML native trước ARIA

Các phần tử HTML native thường có semantics và hành vi bàn phím sẵn có. Ví dụ:

- button cho hành động.
- a có href cho điều hướng.
- input cho nhập liệu.
- select cho lựa chọn.
- textarea cho văn bản nhiều dòng.
- details/summary cho nội dung mở rộng đơn giản.
- fieldset/legend để nhóm trường.

Một div được thêm role=button không tự có đầy đủ hành vi bàn phím của button. Nếu buộc phải tạo custom widget, nhóm phát triển phải triển khai focusability, phím kích hoạt, role, name, state và hành vi tương tác phù hợp.

### Những lỗi thường gặp

- Dùng div hoặc span có click handler nhưng không thể Tab tới.
- Dùng role=button nhưng chỉ xử lý click, không xử lý Enter/Space theo semantics mong đợi.
- Dùng role=link nhưng không hỗ trợ điều hướng và phím kích hoạt tương ứng.
- Thêm aria-hidden=true vào phần tử cha chứa điều khiển đang cần dùng.
- Dùng role không phù hợp với hành vi thực tế.
- Gán aria-label chung chung như “Mở” cho nhiều nút mà không có ngữ cảnh.
- Dùng aria-disabled=true nhưng vẫn cho thao tác kích hoạt ngoài ý muốn.

### Mẫu kiểm tra custom button

Nếu một widget bắt buộc dùng phần tử tùy chỉnh:

- Có role=button.
- Có tên truy cập rõ.
- Có thể nhận focus bằng bàn phím.
- Enter và Space kích hoạt theo hành vi đã chọn.
- Trạng thái disabled được công bố và không kích hoạt.
- Sau khi kích hoạt, focus và trạng thái được cập nhật hợp lý.

Tốt hơn hết, dùng button native nếu không có lý do kỹ thuật hoặc thiết kế đủ mạnh để tạo custom button.

## 10. Kiểm thử link và button

Link điều hướng tới đích; button thực hiện hành động. Phân biệt đúng semantics giúp người dùng screen reader hiểu điều gì sẽ xảy ra.

### Link

- Có href và đích hợp lệ.
- Tên truy cập mô tả nơi đến hoặc mục đích.
- Có thể kích hoạt bằng bàn phím.
- Mở tab mới được thông báo khi đó là thông tin quan trọng theo thiết kế.
- Không dùng link giả chỉ để chạy hành động nếu semantics button phù hợp hơn.

### Button

- Có tên truy cập mô tả hành động.
- Kích hoạt được bằng Enter và Space theo semantics button.
- Trạng thái disabled được công bố và không thể kích hoạt.
- Nút loading hoặc busy có trạng thái rõ ràng.
- Sau khi thao tác, focus không bị mất vô cớ.

### Test case đại diện

| ID | Thao tác | Kết quả mong đợi |
|---|---|---|
| KB-ACT-01 | Tab tới link, nhấn Enter | Điều hướng tới đúng đích |
| KB-ACT-02 | Tab tới button, nhấn Enter | Hành động được kích hoạt một lần |
| KB-ACT-03 | Tab tới button, nhấn Space | Hành động được kích hoạt một lần |
| KB-ACT-04 | Focus button disabled và thử kích hoạt | Không có hành động; trạng thái disabled được công bố |
| SR-ACT-01 | Đọc danh sách link/button | Tên và vai trò phân biệt được mục đích |

Không giả định Space phải kích hoạt link. Link và button có semantics bàn phím khác nhau.

## 11. Kiểm thử các widget phức tạp

Widget tùy chỉnh thường có nhiều trạng thái và quy tắc phím. Cần xác định mẫu tương tác trước khi viết test.

### Accordion

- Heading chứa button hoặc điều khiển tương đương có tên rõ.
- Trạng thái mở/đóng được công bố.
- Enter/Space mở hoặc đóng theo thiết kế.
- Focus vẫn ở điều khiển sau khi panel thay đổi.
- Nội dung panel chỉ được đưa vào thứ tự đọc/focus khi phù hợp.

### Tabs

- Các tab được công bố với role và quan hệ đúng nếu dùng ARIA tabs pattern.
- Tab đang chọn có trạng thái selected.
- Phím mũi tên di chuyển giữa tab theo hướng của tablist.
- Tab hoặc Shift + Tab rời tablist theo mẫu tương tác.
- Khi dùng activation tự động, nội dung chuyển theo focus; khi activation thủ công, Enter/Space kích hoạt tab đang focus.
- Focus và tab được chọn không bị lệch ngoài chính sách đã chọn.

### Radio group

- Nhóm có tên hoặc legend.
- Mỗi lựa chọn có tên và trạng thái checked.
- Tab vào nhóm theo quy tắc của radio group.
- Phím mũi tên thay đổi lựa chọn theo mẫu native hoặc ARIA được triển khai.
- Chỉ một lựa chọn được chọn trong nhóm đơn.

### Menu và menu button

- Nút mở menu có tên và expanded state.
- Enter/Space mở menu theo thiết kế.
- Focus được chuyển tới phần tử menu phù hợp.
- Phím mũi tên di chuyển giữa các menu item nếu triển khai menu pattern.
- Escape đóng menu và trả focus về nút mở.
- Click ngoài hoặc điều hướng khác đóng menu mà không làm focus biến mất.

Không gán role=menu cho một danh sách điều hướng trang thông thường chỉ vì nó được gọi là “menu” trong thiết kế. Role ARIA menu có mô hình bàn phím kiểu ứng dụng; navigation list HTML thường phù hợp hơn với nav, list và link.

### Combobox và autocomplete

- Tên trường được công bố.
- Giá trị hiện tại được đọc.
- Trạng thái expanded được cập nhật.
- Kết quả gợi ý được công bố và liên kết với input.
- Mũi tên di chuyển trong danh sách gợi ý theo mẫu.
- Enter chọn mục đang active.
- Escape đóng danh sách hoặc xóa gợi ý theo quy tắc.
- Người dùng vẫn có thể nhập giá trị hợp lệ nếu cho phép.
- Focus DOM và active descendant không bị nhầm lẫn.

### Listbox và grid

- Vai trò và cấu trúc nhóm được công bố.
- Có quy tắc rõ giữa Tab để vào/ra widget và mũi tên để di chuyển nội bộ.
- Phần tử đang chọn hoặc active được nhận biết.
- Home/End hoặc phím tắt khác hoạt động theo pattern đã chọn.
- Nội dung ảo hóa (virtualized) vẫn cung cấp thông tin vị trí và trạng thái cần thiết.

### Date picker

- Trường ngày có tên rõ.
- Nút mở lịch có tên và trạng thái.
- Tháng/năm hiện tại được đọc.
- Phím mũi tên di chuyển ngày theo quy tắc đã công bố.
- Home/End hoặc Page Up/Page Down có hành vi nhất quán nếu được hỗ trợ.
- Ngày được chọn, ngày hiện tại và ngày disabled được phân biệt.
- Khi đóng lịch, focus trở lại trường hoặc nút mở.

## 12. Kiểm thử biểu mẫu với bàn phím và trình đọc màn hình

Biểu mẫu là nơi dễ phát sinh lỗi vì có nhiều trường, trạng thái validation và thông báo động.

### Nhãn và hướng dẫn

- Mỗi trường có label được liên kết bằng chương trình.
- Placeholder không được dùng làm nhãn duy nhất.
- Trường bắt buộc được thông báo bằng văn bản và semantics phù hợp.
- Định dạng mong đợi được giải thích trước khi người dùng nhập.
- Các trường liên quan được nhóm bằng fieldset/legend hoặc cấu trúc phù hợp.
- Hướng dẫn không chỉ dựa vào màu sắc hoặc vị trí.

### Kiểm tra lỗi

Khi nhập dữ liệu không hợp lệ:

- Lỗi được xác định bằng văn bản.
- Lỗi được liên kết với trường tương ứng, chẳng hạn qua aria-describedby.
- Trường có trạng thái invalid được công bố khi phù hợp.
- Người dùng biết cách sửa.
- Khi submit nhiều lỗi, có summary hoặc cơ chế điều hướng tới lỗi phù hợp.
- Focus được chuyển tới summary hoặc trường đầu tiên bị lỗi theo chính sách có thể dự đoán.
- Khi sửa lỗi, thông tin invalid/error được cập nhật hoặc gỡ bỏ.

Không chỉ đổi viền đỏ mà không có thông báo. Người dùng screen reader hoặc người không nhận biết màu sắc có thể không biết trường nào sai.

### Kiểm tra required và trạng thái

Với trường bắt buộc:

- Có dấu hiệu trực quan hoặc hướng dẫn rõ.
- Trình đọc màn hình nhận biết trạng thái required.
- Submit khi bỏ trống trả lỗi đúng.
- Thông báo lỗi nêu trường cần bổ sung.

Không thêm aria-required một cách máy móc nếu semantics native đã cung cấp đủ. Điều quan trọng là trạng thái được công bố đúng và không mâu thuẫn với hành vi.

### Ví dụ test case biểu mẫu

| ID | Đầu vào/thao tác | Kết quả mong đợi |
|---|---|---|
| FORM-A11Y-01 | Tab qua các trường | Từng trường có focus và thứ tự hợp lý |
| FORM-A11Y-02 | Screen reader đọc trường email | Đọc tên, vai trò và trạng thái required |
| FORM-A11Y-03 | Submit khi email sai định dạng | Lỗi được công bố và liên kết với email |
| FORM-A11Y-04 | Có nhiều lỗi, gửi form | Summary được thông báo; có đường tới từng trường lỗi |
| FORM-A11Y-05 | Sửa trường sai | Trạng thái invalid và thông báo lỗi được cập nhật |
| FORM-A11Y-06 | Chọn checkbox điều khoản bằng Space | Trạng thái checked thay đổi và được công bố |
| FORM-A11Y-07 | Kiểm tra quan hệ label với trường email | Label xác định đúng trường; kích hoạt label đưa focus hoặc chọn đúng điều khiển theo semantics |

## 13. Kiểm thử thông báo động và nội dung bất đồng bộ

Ứng dụng hiện đại thường cập nhật nội dung mà không tải lại trang. Ví dụ:

- Kết quả tìm kiếm xuất hiện sau khi nhập.
- Giỏ hàng cập nhật số lượng.
- Form hiển thị lỗi sau khi submit.
- Tác vụ tải tệp hoàn tất.
- Có thông báo lưu thành công.
- Kết quả lọc hoặc phân trang thay đổi.

Nếu chỉ thay đổi DOM mà không có cơ chế công bố phù hợp, người dùng screen reader có thể không biết điều gì đã xảy ra.

### Status message

WCAG 4.1.3 yêu cầu thông báo trạng thái có thể được xác định bằng chương trình để công nghệ hỗ trợ trình bày cho người dùng mà không cần focus chuyển tới thông báo. Trong HTML/ARIA, các mẫu thường gặp gồm:

- role=status cho thông tin trạng thái không khẩn cấp.
- role=alert cho thông báo khẩn cấp cần được công bố ngay.
- aria-live=polite hoặc assertive khi cần vùng live phù hợp.
- aria-busy khi vùng nội dung đang được cập nhật và semantics đó hữu ích.

Không dùng alert cho mọi thay đổi nhỏ. Thông báo quá nhiều hoặc quá thường xuyên có thể làm gián đoạn người dùng. Chọn mức ưu tiên theo tác động và tính khẩn cấp.

### Test thông báo động

- Kích hoạt hành động làm thay đổi dữ liệu.
- Xác minh trạng thái được cập nhật trong giao diện.
- Xác minh vùng thông báo có semantics phù hợp.
- Dùng screen reader xác minh nội dung thay đổi được công bố.
- Xác minh thông báo không yêu cầu focus bị chuyển tới nếu tiêu chí yêu cầu status message không làm mất vị trí hiện tại.
- Xác minh không đọc lặp nhiều lần ngoài ý muốn.
- Xác minh vùng live không bị ẩn khỏi accessibility tree theo cách làm mất thông báo.

**SR-STATUS-01:** Đang focus ở nút thêm sản phẩm, kích hoạt thêm vào giỏ. Expected result: số lượng giỏ cập nhật và screen reader công bố thông báo thành công có ý nghĩa mà không cần chuyển focus tới vùng status.

### Ví dụ

Khi người dùng thêm một sản phẩm vào giỏ:

- Số lượng trong biểu tượng giỏ được cập nhật.
- Có thông báo như “Đã thêm sản phẩm vào giỏ”.
- Focus vẫn ở nút thêm nếu người dùng cần tiếp tục duyệt sản phẩm.
- Screen reader nhận được thông báo một lần.

Không nhất thiết phải kiểm tra chính xác giọng đọc hoặc ngữ điệu. Cần xác minh thông tin có ý nghĩa được công bố trong tổ hợp hỗ trợ.

## 14. Kiểm thử dialog, popover và lớp giao diện

Dialog và popover thường được mở từ một nút, sau đó thay đổi vùng tương tác. Đây là nơi focus dễ bị mất hoặc bị kẹt.

### Dialog modal

- Có tên truy cập.
- Vai trò dialog hoặc alertdialog phù hợp.
- Có trạng thái modal khi thật sự chặn tương tác nền.
- Khi mở, focus chuyển tới vị trí đầu phù hợp bên trong dialog.
- Thứ tự Tab nằm trong dialog khi modal mở.
- Có cách đóng bằng bàn phím.
- Escape đóng nếu được thiết kế hỗ trợ và không xung đột với tác vụ không thể hủy.
- Khi đóng, focus trở về nút gọi hoặc vị trí thay thế hợp lý.
- Nội dung nền không nhận focus hoặc tương tác khi modal còn mở.

### Dialog không modal

Không áp dụng vòng focus như modal nếu người dùng được phép tương tác với nền. Test phải phản ánh đúng semantics và thiết kế.

### Popover hoặc menu nhỏ

- Focus và trạng thái mở/đóng nhất quán.
- Click ngoài không làm mất focus tới một vị trí không rõ.
- Escape đóng theo thiết kế.
- Nội dung có thể truy cập bằng bàn phím và screen reader.
- Quan hệ giữa nút điều khiển và vùng nội dung được biểu diễn khi cần.

### Bằng chứng

Ghi lại:

- Phần tử mở dialog.
- Phần tử nhận focus đầu tiên.
- Thứ tự focus bên trong.
- Phím đóng.
- Phần tử nhận focus sau khi đóng.
- Trạng thái accessibility tree trước và sau.

## 15. Skip link, landmark và cấu trúc trang

Trang dài hoặc có nhiều vùng điều hướng cần cách bỏ qua các khối lặp lại.

### Skip link

- Là phần tử link thực sự.
- Có thể nhận focus sớm trong thứ tự Tab.
- Hiển thị khi nhận focus nếu thiết kế ẩn mặc định.
- Kích hoạt sẽ chuyển tới vùng nội dung chính.
- Focus hoặc vị trí đọc tiếp theo có ý nghĩa.

### Landmark

Các vùng như banner/header, navigation, main, complementary và contentinfo giúp người dùng screen reader di chuyển nhanh. Test cần xác minh:

- Có vùng main phù hợp.
- Các navigation landmark có tên riêng nếu có nhiều vùng cùng loại.
- Landmark không lồng sai hoặc đặt tên gây nhầm.
- Heading phản ánh cấu trúc nội dung.

### Heading và danh sách

- Heading có cấp bậc hợp lý, không chọn cấp chỉ để định dạng.
- Tiêu đề mô tả phần nội dung.
- Danh sách được công bố như danh sách nếu ngữ nghĩa danh sách có ý nghĩa.
- Bảng dữ liệu có quan hệ tiêu đề ô/hàng phù hợp.
- Nội dung có thứ tự đọc phù hợp khi dùng screen reader.

Các cấu trúc này không thay thế test bàn phím, nhưng giúp công nghệ hỗ trợ hiểu và điều hướng nội dung.

## 16. Điều hướng trong ứng dụng một trang (SPA)

Trong SPA, URL hoặc nội dung có thể thay đổi mà không tải trang mới. Trình đọc màn hình có thể không tự biết route đã thay đổi nếu title, focus và thông báo không được cập nhật phù hợp.

### Test khi chuyển route

- Document title phản ánh trang mới.
- Có thông báo hoặc quản lý focus phù hợp với kiểu điều hướng.
- Focus không bị giữ ở một phần tử đã bị xóa.
- Vùng main mới có thể được tìm thấy.
- Người dùng không phải Tab qua toàn bộ header lặp lại nếu có skip link.
- Back/Forward của trình duyệt hoạt động hợp lý.
- Nội dung lỗi tải route được thông báo.

Không có một chiến lược focus duy nhất phù hợp mọi SPA. Có sản phẩm đưa focus tới heading chính sau điều hướng; sản phẩm khác giữ focus ở thành phần điều khiển route và thông báo trang mới. Chọn chính sách rõ, nhất quán và test theo hành vi thực tế.

### Nội dung được tải động

Khi danh sách kết quả được cập nhật:

- Người dùng biết số kết quả hoặc trạng thái cập nhật khi điều đó quan trọng.
- Focus không bị đẩy về đầu trang ngoài ý muốn.
- Nếu phần tử đang focus bị loại khỏi DOM, focus được chuyển tới vị trí thay thế hợp lý.
- Trạng thái tải và lỗi được công bố.

## 17. Kiểm thử bằng trình đọc màn hình

Kiểm thử screen reader cần một kịch bản cụ thể. Người kiểm thử nên xác định:

- Nền tảng và phiên bản công cụ.
- Trình duyệt và phiên bản.
- Chế độ đọc đang dùng: browse/virtual cursor, forms/focus mode hoặc tương đương.
- Phím hoặc lệnh điều hướng.
- Nội dung mong đợi được công bố.

### Các thao tác thường dùng

- Đọc từ vị trí hiện tại.
- Duyệt heading.
- Duyệt link.
- Duyệt button.
- Duyệt form field.
- Duyệt landmark.
- Mở danh sách heading hoặc link.
- Chuyển sang chế độ tương tác khi cần thao tác trong widget.

Phím tắt cụ thể khác nhau theo trình đọc màn hình và nền tảng. Test case cần ghi lệnh tương ứng cho tổ hợp đã chọn thay vì giả định một phím hoạt động giống nhau ở mọi công cụ.

### Kiểm tra thông tin được đọc

Với mỗi thành phần:

- Tên có mô tả đúng mục đích không?
- Vai trò có chính xác không?
- Trạng thái checked/expanded/selected/disabled có được đọc không?
- Hướng dẫn hoặc lỗi có liên kết không?
- Thứ tự đọc có làm thay đổi ý nghĩa không?
- Nội dung hình ảnh có alternative text phù hợp nếu ảnh truyền tải thông tin không?
- Nội dung trang trí có được bỏ qua hợp lý không?

### Kiểm tra khi tương tác

- Mở và đóng menu.
- Chọn tab.
- Mở dialog.
- Nhập và gửi form.
- Thay đổi checkbox/radio/select.
- Dùng combobox/autocomplete.
- Nhận thông báo lưu thành công hoặc lỗi.

Không chỉ nghe một lần đọc tuần tự. Nhiều lỗi chỉ xuất hiện khi dùng lệnh điều hướng theo vai trò, ví dụ danh sách button hoặc heading.

## 18. Kiểm tra điều khiển bằng giọng nói và tên hiển thị

Điều khiển bằng giọng nói thường tìm thành phần dựa trên nhãn hiển thị hoặc tên truy cập. Nếu nút hiển thị “Tìm kiếm” nhưng tên truy cập là “Submit query”, lệnh nói “Tìm kiếm” có thể không khớp.

### Test condition

- Tên truy cập chứa hoặc phù hợp với nhãn hiển thị.
- Các điều khiển cùng loại có tên đủ phân biệt.
- Icon-only button có tên rõ.
- Link không dùng nhiều tên “Xem thêm” mà thiếu ngữ cảnh.
- Nhãn không thay đổi bất ngờ sau khi focus.
- Có thể gọi đúng thành phần trong ngữ cảnh được hỗ trợ.

WCAG 2.5.3 Label in Name (mức A) liên quan đến việc tên truy cập chứa nhãn hiển thị của thành phần có nhãn văn bản. Đây là tiêu chí hữu ích khi thiết kế test cho điều khiển bằng giọng nói.

**VOICE-LABEL-01:** Chọn một nút có nhãn hiển thị “Tìm kiếm”, kiểm tra accessible name và gọi nút bằng lệnh giọng nói tương ứng trong công cụ được hỗ trợ. Expected result: tên truy cập chứa nhãn hiển thị cần thiết và lệnh gọi xác định đúng nút, không kích hoạt một điều khiển khác có tên gần giống.

## 19. Kiểm tra tương phản cao, zoom và vùng nhìn

Mặc dù chủ đề tập trung vào bàn phím và công nghệ hỗ trợ, focus và trạng thái tương tác phải còn nhận biết được khi người dùng thay đổi cách hiển thị.

### Chế độ tương phản cao

- Focus indicator vẫn hiển thị.
- Viền điều khiển không biến mất do màu nền.
- Trạng thái checked/selected/expanded không chỉ thể hiện bằng màu.
- Icon hoặc trạng thái có ý nghĩa không bị mất.

### Zoom và reflow

- Khi phóng to, điều khiển đang focus vẫn nhìn thấy được.
- Header sticky không che hoàn toàn focus.
- Dialog không bị cắt tới mức không thể đóng.
- Menu hoặc tooltip không nằm ngoài vùng nhìn mà không có cách truy cập.
- Không cần cuộn ngang hai chiều cho nội dung thông thường trong điều kiện áp dụng của WCAG reflow.

### Chỉ báo focus và non-text contrast

Nếu đường viền hoặc chỉ báo trạng thái là yếu tố cần thiết để nhận biết thành phần hoặc trạng thái, kiểm tra tiêu chí tương phản phi văn bản phù hợp. Cần phân biệt kiểm tra chỉ báo focus nhìn thấy với kiểm tra ngưỡng tương phản; hai điều kiện liên quan nhưng không đồng nhất.

## 20. Thiết kế test cho drag-and-drop và thao tác con trỏ

Một số giao diện yêu cầu kéo thả để sắp xếp, tải tệp hoặc thay đổi thứ tự. Người dùng chỉ dùng bàn phím hoặc switch control có thể không thực hiện được thao tác kéo.

WCAG 2.2 có tiêu chí Dragging Movements (2.5.7, mức AA): chức năng dùng thao tác kéo cần có cách thực hiện tương đương bằng một con trỏ đơn mà không cần kéo, trừ các ngoại lệ được quy định.

Đối với test bàn phím, xác minh có phương thức không kéo:

- Nút “Di chuyển lên” và “Di chuyển xuống”.
- Menu hành động chọn vị trí.
- Trường nhập thứ tự.
- Các lệnh bàn phím có hướng dẫn.

Test phải xác minh:

- Có thể hoàn tất cùng mục tiêu nghiệp vụ.
- Thứ tự sau thao tác đúng.
- Thay đổi được công bố cho screen reader.
- Focus vẫn ở vị trí có ý nghĩa.
- Không phụ thuộc vào thao tác kéo duy nhất.

Với WCAG 2.5.7, cần kiểm tra phương thức thay thế bằng một con trỏ đơn, chẳng hạn các nút hoặc thao tác chạm riêng lẻ; chỉ cung cấp phương thức bàn phím không đủ để chứng minh tiêu chí này. Khả năng hoàn tất bằng bàn phím vẫn được kiểm tra riêng theo 2.1.1.

**DRAG-ALT-01:** Trên danh sách có thể kéo để sắp xếp, dùng phương thức thay thế bằng click/tap đơn lẻ để di chuyển một mục. Expected result: có thể đạt cùng kết quả mà không cần kéo; thứ tự và thông báo sau thay đổi chính xác. Thực hiện thêm test bàn phím riêng để xác minh chức năng cũng không bị giới hạn ở con trỏ.

## 21. Thiết kế bộ test theo thành phần và trạng thái

Để không bỏ sót trạng thái, hãy liệt kê từng thành phần và các trạng thái có thể xuất hiện.

| Thành phần | Trạng thái cần xem xét |
|---|---|
| Button | enabled, disabled, loading, pressed/toggled |
| Link | bình thường, visited, mở tab mới nếu có |
| Input | rỗng, có giá trị, required, invalid, disabled, read-only |
| Checkbox | unchecked, checked, indeterminate nếu hỗ trợ |
| Radio group | từng lựa chọn, chưa chọn, disabled option |
| Accordion | collapsed, expanded |
| Tabs | từng tab focus, selected, panel tương ứng |
| Dialog | đóng, mở, focus bên trong, lỗi, đóng và trả focus |
| Menu | đóng, mở, item focus, submenu nếu có |
| Combobox | rỗng, có gợi ý, expanded, active option, selected |
| Live region | không có thông báo, thông báo mới, thông báo thay thế |
| SPA route | trước chuyển, đang tải, sau chuyển, lỗi |

Mỗi trạng thái cần kiểm tra cả thao tác bàn phím và thông tin công nghệ hỗ trợ. Không cần lặp mọi tổ hợp nếu có thể dùng phân lớp tương đương, nhưng phải bao phủ các trạng thái có hành vi khác nhau.

## 22. Ví dụ hoàn chỉnh: kiểm thử luồng đăng ký

Giả sử trang đăng ký gồm:

- Họ tên.
- Email.
- Mật khẩu.
- Checkbox đồng ý điều khoản.
- Nút tạo tài khoản.
- Vùng thông báo lỗi hoặc thành công.

### Điều kiện trước

- Trang đã tải.
- Chưa có tài khoản cho email test.
- Người dùng chỉ dùng bàn phím hoặc bật trình đọc màn hình.
- Trình duyệt và công nghệ hỗ trợ nằm trong ma trận hỗ trợ.

### Kịch bản bàn phím

1. Tải trang và nhấn Tab.
2. Xác minh focus tới phần tử tương tác đầu tiên.
3. Đi qua từng trường theo thứ tự.
4. Nhập họ tên, email và mật khẩu.
5. Dùng Space để chọn checkbox.
6. Dùng Tab tới nút tạo tài khoản.
7. Dùng Enter hoặc Space để gửi.
8. Xác minh focus và thông báo kết quả.

### Kịch bản lỗi

1. Để trống email hoặc nhập sai định dạng.
2. Gửi bằng bàn phím.
3. Xác minh lỗi được hiển thị bằng văn bản.
4. Dùng screen reader xác minh lỗi gắn với trường email.
5. Xác minh người dùng có thể chuyển tới trường lỗi và sửa.
6. Gửi lại và xác minh thông báo lỗi được cập nhật/gỡ bỏ.

### Ma trận test case

| ID | Phương thức | Đầu vào/thao tác | Kết quả mong đợi |
|---|---|---|---|
| SIGN-A11Y-01 | Bàn phím | Tab qua trang đăng ký | Focus đi qua các điều khiển theo thứ tự hợp lý |
| SIGN-A11Y-02 | Bàn phím | Shift + Tab từ nút gửi | Focus quay ngược đúng thứ tự |
| SIGN-A11Y-03 | Bàn phím | Space trên checkbox | Checked thay đổi và có chỉ báo trực quan |
| SIGN-A11Y-04 | Bàn phím | Enter trên nút gửi | Form được gửi một lần |
| SIGN-A11Y-05 | Screen reader | Đọc trường email | Có tên, vai trò và required nếu áp dụng |
| SIGN-A11Y-06 | Screen reader | Gửi email sai | Lỗi được thông báo và liên kết với email |
| SIGN-A11Y-07 | Screen reader | Gửi thành công | Thông báo thành công được công bố mà không làm mất focus ngoài ý muốn |
| SIGN-A11Y-08 | Bàn phím | Đi qua toàn trang | Không có keyboard trap |
| SIGN-A11Y-09 | Zoom/keyboard | Phóng to rồi focus nút gửi | Nút và chỉ báo focus không bị che hoàn toàn |
| SIGN-A11Y-10 | Tương thích | Chạy trên tổ hợp hỗ trợ chính | Luồng đăng ký hoàn tất, semantics và thông báo vẫn đúng |

## 23. Mẫu đặc tả test case accessibility

Test case accessibility cần đủ chi tiết để người khác có thể tái hiện mà không cần đoán thao tác.

| Trường | Nội dung |
|---|---|
| Test ID | Mã test duy nhất |
| Requirement ID | Yêu cầu sản phẩm hoặc WCAG Success Criterion |
| Component/page | Thành phần hoặc trang được kiểm tra |
| User scenario | Tác vụ người dùng cần hoàn thành |
| Input mode | Keyboard, screen reader, voice, switch hoặc zoom |
| Environment | OS, browser, screen reader và version |
| Preconditions | Trạng thái trang, dữ liệu và focus ban đầu |
| Steps | Chuỗi phím, lệnh đọc hoặc hành động cụ thể |
| Expected focus | Phần tử nhận focus sau mỗi bước quan trọng |
| Expected semantics | Name, role, value/state và quan hệ |
| Expected announcement | Thông tin screen reader cần công bố |
| Expected result | Tác vụ hoàn thành và trạng thái giao diện |
| Evidence | Video, ảnh, log, accessibility tree hoặc ghi chú phiên bản |
| Severity/risk | Tác động khi người dùng không thể hoàn thành tác vụ |

### Ví dụ đặc tả

**Test ID:** DIALOG-KB-01  
**Requirement:** Dialog modal có thể sử dụng và đóng bằng bàn phím.  
**Precondition:** Trang có nút “Xem chi tiết”; dialog đang đóng.  
**Steps:** Tab tới nút; nhấn Enter; kiểm tra focus; nhấn Tab qua các điều khiển; nhấn Shift + Tab; nhấn Escape.  
**Expected focus:** Focus chuyển vào dialog khi mở, đi qua các điều khiển trong dialog và trở về nút gọi khi đóng.  
**Expected semantics:** Dialog có tên truy cập và vai trò phù hợp; trạng thái modal được công bố nếu dialog thực sự modal.  
**Expected result:** Người dùng không cần chuột để mở, thao tác và đóng dialog; không bị keyboard trap.  
**Evidence:** Tổ hợp browser/OS/screen reader, chuỗi phím, phần tử focus trước/sau và ghi chú accessibility tree.

## 24. Tạo ma trận truy vết WCAG tới test case

Truy vết giúp nhóm biết tiêu chí nào đã có test, test nào thất bại và phần nào chưa được đánh giá.

| WCAG/Requirement | Điều kiện kiểm thử | Test ID ví dụ |
|---|---|---|
| 2.1.1 Keyboard | Mọi chức năng có thể vận hành bằng bàn phím | KB-ACT-01 đến KB-ACT-04 |
| 2.1.2 No Keyboard Trap | Focus có thể rời mọi thành phần | KB-FOCUS-08 |
| 2.4.3 Focus Order | Thứ tự focus có ý nghĩa | KB-FOCUS-01/02 |
| 2.4.7 Focus Visible | Focus có chỉ báo trực quan | KB-FOCUS-04 |
| 2.4.11 Focus Not Obscured | Focus không bị che khuất hoàn toàn | KB-FOCUS-03 |
| 4.1.2 Name, Role, Value | Tên/vai trò/trạng thái được công bố | SR-ACT-01 |
| 4.1.3 Status Messages | Thông báo động được công nghệ hỗ trợ nhận biết | SR-STATUS-01 |
| 3.3.2 Labels or Instructions | Trường nhập có nhãn/hướng dẫn | FORM-A11Y-01/02 |
| 2.5.3 Label in Name | Tên truy cập phù hợp nhãn hiển thị | VOICE-LABEL-01 |
| 2.5.7 Dragging Movements | Có phương thức không cần kéo | DRAG-ALT-01 |

Các ID trong bảng là ví dụ. Dự án cần ánh xạ tới test ID thực tế và không đánh dấu tiêu chí pass chỉ vì có một test mang tên tương tự.

### Trạng thái truy vết

- **Covered:** đã có test phù hợp và có bằng chứng.
- **Passed:** test đã chạy và đạt expected result trong phạm vi đã ghi.
- **Failed:** có lỗi tái hiện được.
- **Not tested:** chưa chạy hoặc chưa có bằng chứng.
- **Not applicable:** có phân tích lý do tiêu chí không áp dụng cho phạm vi đánh giá.

Không dùng “not applicable” để bỏ qua tiêu chí khó test. Cần ghi lý do và người phê duyệt phạm vi khi quy trình yêu cầu.

## 25. Ưu tiên theo rủi ro và mức độ ảnh hưởng

Không phải lỗi accessibility nào cũng có mức ảnh hưởng như nhau. Ưu tiên dựa trên khả năng người dùng bị chặn khỏi tác vụ và hậu quả nghiệp vụ.

### Rủi ro rất cao

- Không thể đăng nhập hoặc gửi biểu mẫu bằng bàn phím.
- Keyboard trap chặn toàn bộ trang.
- Dialog không thể đóng bằng bàn phím.
- Nút thanh toán hoặc xác nhận không có tên truy cập.
- Lỗi validation không được nhận biết và không thể sửa.
- Focus bị mất sau hành động quan trọng khiến người dùng không biết trạng thái.

### Rủi ro cao

- Thứ tự focus gây bỏ qua hoặc thao tác sai.
- Trạng thái checked/expanded/selected không được công bố.
- Kết quả lưu hoặc lỗi bất đồng bộ không được thông báo.
- Widget tùy chỉnh không có phím điều hướng phù hợp.
- Điều khiển bằng giọng nói không thể nhận diện nút theo nhãn.

### Rủi ro trung bình

- Landmark hoặc heading thiếu làm việc điều hướng dài hơn.
- Tên link chung chung nhưng vẫn có thể suy ra từ ngữ cảnh.
- Focus indicator khó nhận biết trong một theme ít dùng.
- Thông báo phụ không quan trọng chưa được công bố rõ.

Mức độ cụ thể phải theo tác động thực tế, tần suất sử dụng và nhóm người dùng bị ảnh hưởng. Một lỗi có thể là blocker nếu nó ngăn hoàn thành tác vụ cốt lõi dù chỉ xảy ra trên một tổ hợp hỗ trợ chính.

## 26. Kiểm thử tự động và giới hạn của công cụ

Các công cụ accessibility tự động có thể phát hiện một số vấn đề như:

- Thiếu tên truy cập trong trường hợp có thể suy ra bằng DOM.
- ID trùng.
- Cấu trúc heading hoặc landmark bất thường.
- Một số lỗi ARIA.
- Một số vấn đề tương phản.
- Quan hệ label và input không hợp lệ.

Nhưng công cụ tự động không thể xác minh đầy đủ:

- Thứ tự focus có thực sự hợp lý với tác vụ.
- Người dùng có thể hoàn thành mọi chức năng bằng bàn phím.
- Focus có bị che trong mọi trạng thái và kích thước màn hình.
- Screen reader có đọc đúng ngữ cảnh và thông báo khi tương tác.
- Tên truy cập có thực sự mô tả mục đích với người dùng.
- Dialog có trả focus đúng sau các luồng lỗi.
- Một widget tùy chỉnh có hành vi dễ hiểu trong mọi tổ hợp.

Do đó, quy trình tốt kết hợp:

1. Lint/static check trong code.
2. Automated accessibility scan trên các trang và trạng thái.
3. Test bàn phím thủ công.
4. Test với screen reader trên tổ hợp chính.
5. Kiểm thử luồng nghiệp vụ hoàn chỉnh.
6. Kiểm thử hồi quy sau thay đổi component dùng chung.

Không coi điểm số từ một công cụ tự động là chứng nhận tuân thủ WCAG.

## 27. Kiểm tra accessibility tree

Accessibility tree là cấu trúc mà trình duyệt công bố cho công nghệ hỗ trợ. Nó thường chứa tên, vai trò, trạng thái và quan hệ của các node.

Khi debug hoặc tạo bằng chứng, có thể dùng:

- Accessibility panel trong Developer Tools.
- Accessibility Inspector trên nền tảng tương ứng.
- Thông tin được đọc bởi screen reader.

### Các câu hỏi cần xác minh

- Phần tử có xuất hiện trong tree khi cần không?
- Tên truy cập có đúng không?
- Vai trò có phù hợp không?
- Trạng thái checked, expanded, selected, disabled hoặc invalid có cập nhật không?
- Quan hệ label, description, controls, labelledby hoặc describedby có đúng không?
- Phần tử trang trí có bị đưa vào tree gây nhiễu không?
- Nội dung cần đọc có bị aria-hidden hoặc hidden sai cách không?

Không chỉ nhìn vào source HTML. Browser có thể tính tên truy cập và semantics từ nhiều thuộc tính; test cần xác minh kết quả được công bố cuối cùng.

## 28. Kiểm thử nội dung ẩn và trạng thái hiển thị

Nội dung có thể bị ẩn bằng CSS, thuộc tính hidden, aria-hidden hoặc cơ chế render có điều kiện. Cần xác định nội dung đó có nên xuất hiện trong thứ tự focus và accessibility tree không.

### Test condition

- Thành phần đóng không để các điều khiển ẩn nhận focus.
- Nội dung mở được đưa vào thứ tự đọc và điều hướng khi cần.
- aria-hidden=true không bao phủ phần tử đang focus hoặc con cháu còn tương tác.
- Nội dung disabled/hidden không bị công bố như một lựa chọn đang hoạt động.
- Khi trạng thái đổi, tree được cập nhật.
- Focus không bị đặt vào node đã bị xóa hoặc ẩn.

### Ví dụ accordion

Khi accordion đóng:

- Button điều khiển vẫn có thể nhận focus.
- Expanded=false được công bố.
- Các control trong panel không nhận focus nếu panel thực sự đóng và không tương tác.

Khi mở:

- Expanded=true.
- Panel hiển thị và có thể được đọc.
- Focus vẫn ở button hoặc chuyển theo thiết kế rõ ràng.

## 29. Kiểm tra lỗi và trạng thái tải trong luồng bất đồng bộ

Khi người dùng kích hoạt hành động, hệ thống có thể cần thời gian để phản hồi. Người dùng cần biết:

- Hành động đã được nhận.
- Đang xử lý.
- Thành công hoặc thất bại.
- Có thể thử lại hay cần sửa dữ liệu.

### Test trạng thái loading

- Nút hoặc vùng tác vụ thông báo trạng thái đang xử lý.
- Trạng thái disabled/busy được công bố nếu áp dụng.
- Người dùng không kích hoạt lặp gây tác động trùng ngoài chính sách.
- Khi hoàn tất, trạng thái loading được gỡ bỏ.
- Focus không bị mất.

### Test lỗi mạng

- Lỗi được hiển thị bằng văn bản.
- Thông báo được công bố.
- Người dùng có thể tới nút thử lại bằng bàn phím.
- Sau khi retry, trạng thái được cập nhật.
- Không để aria-busy=true vĩnh viễn nếu thao tác đã kết thúc.

### Test nội dung thay đổi liên tục

Với số liệu cập nhật thường xuyên, không thông báo mọi thay đổi nếu gây nhiễu. Hãy xác định tần suất và mức ưu tiên phù hợp; test kiểm tra nội dung quan trọng được công bố mà không liên tục ngắt việc đọc.

## 30. Kiểm thử trên thiết bị di động và switch control

Trên thiết bị di động, bàn phím vật lý có thể không phải phương thức chính. Người dùng có thể dùng VoiceOver, TalkBack, switch control hoặc bàn phím ngoài.

### Test mobile screen reader

- Vuốt để chuyển qua các phần tử theo thứ tự có ý nghĩa.
- Tên, vai trò và trạng thái được đọc.
- Các điều khiển có thể kích hoạt bằng double tap hoặc thao tác tương đương.
- Dialog và menu không làm mất khả năng quay lại.
- Vùng nội dung mới được thông báo khi cần.
- Không có phần tử focus ẩn hoặc bị trùng lặp gây nhiễu.

### Test switch control

- Các điều khiển tương tác xuất hiện trong luồng scan.
- Người dùng có thể chọn, mở và đóng widget.
- Không có thao tác bắt buộc cần giữ và kéo nếu không có phương thức thay thế.
- Focus/selection sau thao tác vẫn có thể xác định.

Test trên thiết bị thực khi có thể, vì mô phỏng trình duyệt desktop không phản ánh đầy đủ cách hệ điều hành di động cung cấp accessibility API.

## 31. Kiểm tra khả năng phục hồi và thay đổi trạng thái

Accessibility cần được duy trì khi giao diện thay đổi, không chỉ ở lần tải đầu.

Các thời điểm nên kiểm tra:

- Mở/đóng menu, accordion, dialog.
- Thêm/xóa hàng trong bảng.
- Thay đổi filter hoặc sort.
- Chuyển trang trong SPA.
- Hiển thị lỗi validation.
- Tải thêm dữ liệu.
- Thay đổi kích thước viewport hoặc zoom.
- Chuyển theme hoặc contrast mode.
- Cập nhật trạng thái sau request bất đồng bộ.

Với mỗi thay đổi, xác minh:

- Focus còn ở vị trí có ý nghĩa.
- Tên/vai trò/trạng thái cập nhật.
- Nội dung mới được công bố khi cần.
- Nội dung đã ẩn không còn nhận focus.
- Người dùng có thể tiếp tục tác vụ mà không cần khởi động lại từ đầu.

## 32. Ví dụ ma trận bao phủ một trang quản trị

Giả sử trang quản trị có sidebar, bảng dữ liệu, bộ lọc, phân trang, dialog xác nhận xóa và thông báo kết quả.

| Khu vực | Bàn phím | Screen reader | Trạng thái cần kiểm tra |
|---|---|---|---|
| Sidebar | Tab, Enter, focus order | Link name, navigation landmark | Trang hiện tại, menu mở |
| Bộ lọc | Tab, nhập, chọn, reset | Label, role, value, result status | Rỗng, có giá trị, đang lọc |
| Bảng | Điều hướng và kích hoạt action | Table headers, row/column context | Có dữ liệu, rỗng, tải, lỗi |
| Phân trang | Tab, Enter, disabled | Tên nút, trang hiện tại | Đầu, giữa, cuối |
| Dialog xóa | Mở, di chuyển, Escape/đóng | Dialog name, modal, thông báo | Mở, lỗi, xác nhận, đóng |
| Thông báo | Focus không bị cướp | Status message | Thành công, thất bại |

### Test case tiêu biểu

- ADMIN-KB-01: đi qua sidebar bằng Tab và mở trang bằng Enter.
- ADMIN-SR-01: đọc tên navigation landmark và link trang hiện tại.
- ADMIN-FILTER-01: nhập bộ lọc, xác minh label và trạng thái kết quả.
- ADMIN-TABLE-01: đọc tiêu đề cột và quan hệ với dữ liệu hàng.
- ADMIN-PAGE-01: phân trang bằng bàn phím, xác minh nút disabled.
- ADMIN-DIALOG-01: mở dialog xóa, xác minh focus ban đầu và lối thoát.
- ADMIN-STATUS-01: xác nhận xóa, xác minh kết quả được công bố và focus hợp lý.

## 33. Sai lầm thường gặp khi thiết kế test accessibility

- **Chỉ chạy automated scan.** Bỏ sót thứ tự focus, keyboard trap và ngữ cảnh screen reader.
- **Chỉ test bằng chuột.** Không phát hiện chức năng không thể vận hành bằng bàn phím.
- **Gộp keyboard test và screen reader test.** Hai nhóm kiểm tra có mục tiêu khác nhau.
- **Kiểm tra có aria-label là đủ.** Attribute tồn tại không chứng minh tên truy cập có ý nghĩa.
- **Dùng ARIA để thay HTML native không cần thiết.** Có thể tạo widget thiếu hành vi bàn phím.
- **Dùng role=menu cho navigation thông thường.** Áp sai mô hình phím và semantics.
- **Dùng tabindex dương để sửa focus order.** Làm thứ tự focus khó dự đoán.
- **Cho rằng modal focus containment là trap.** Bỏ qua yêu cầu có lối đóng và trả focus.
- **Chỉ kiểm tra focus indicator ở trạng thái mặc định.** Bỏ sót theme, zoom, sticky header và dialog.
- **Chỉ xác minh thông báo lỗi hiển thị.** Không kiểm tra liên kết và thông báo qua screen reader.
- **Dùng role=alert cho mọi cập nhật.** Có thể gây gián đoạn và thông báo quá nhiều.
- **Giả định lời đọc giống nhau giữa các screen reader.** Assertion quá chặt gây test không ổn định.
- **Không ghi tổ hợp OS/browser/AT.** Khó tái hiện lỗi tương thích.
- **Không test sau khi DOM thay đổi.** Focus có thể bị mất khi route hoặc danh sách cập nhật.
- **Không kiểm tra tên hiển thị và tên truy cập.** Điều khiển bằng giọng nói có thể không gọi được thành phần.
- **Không liên kết test với WCAG hoặc requirement.** Khó chứng minh phạm vi bao phủ.

## 34. Quy trình thiết kế test cho bàn phím và công nghệ hỗ trợ

1. **Xác định phạm vi.** Trang, luồng nghiệp vụ, thiết bị và tổ hợp công nghệ hỗ trợ được cam kết.
2. **Đọc yêu cầu.** Ghi phiên bản WCAG, mức A/AA/AAA và tiêu chí liên quan.
3. **Liệt kê thành phần.** Link, button, form, widget, dialog, menu, bảng và nội dung động.
4. **Liệt kê trạng thái.** Mở/đóng, enabled/disabled, selected, invalid, loading, success và error.
5. **Xác định input mode.** Bàn phím, screen reader, voice, switch, zoom hoặc contrast mode.
6. **Mô tả thao tác.** Chuỗi phím hoặc lệnh đọc cụ thể.
7. **Định nghĩa expected focus.** Phần tử nhận focus sau từng hành động quan trọng.
8. **Định nghĩa expected semantics.** Name, role, value/state và quan hệ.
9. **Định nghĩa expected announcement.** Thông tin cần được công nghệ hỗ trợ công bố.
10. **Kiểm tra luồng hoàn chỉnh.** Đăng nhập, tìm kiếm, gửi form, thanh toán hoặc tác vụ cốt lõi.
11. **Chọn công cụ.** Automated scan, browser accessibility tree, screen reader và thiết bị thực.
12. **Ưu tiên theo rủi ro.** Chức năng cốt lõi, lỗi chặn thao tác, keyboard trap và lỗi mất dữ liệu.
13. **Lưu bằng chứng.** Video, chuỗi phím, môi trường, kết quả tree và phiên bản công cụ.
14. **Truy vết.** Gắn test ID với requirement/WCAG Success Criterion.
15. **Kiểm tra hồi quy.** Chạy lại khi component dùng chung, style focus, route hoặc semantics thay đổi.

## 35. Checklist trước khi chấp nhận test accessibility

- Phạm vi trang, luồng và tổ hợp hỗ trợ được ghi rõ.
- Phiên bản WCAG và mức tuân thủ được xác định.
- Mọi chức năng cốt lõi có thể vận hành bằng bàn phím.
- Thứ tự focus hợp lý và có chỉ báo nhìn thấy được.
- Focus không bị che hoàn toàn trong các trạng thái quan trọng.
- Không có keyboard trap ngoài modal containment có lối thoát hợp lệ.
- Link và button dùng đúng semantics và phím kích hoạt.
- Custom widget có mô hình bàn phím nhất quán.
- Tên, vai trò, giá trị và trạng thái được công bố chính xác.
- Nhãn, hướng dẫn, required và lỗi được liên kết với trường.
- Thông báo động được công nghệ hỗ trợ nhận biết.
- Dialog mở, đóng và trả focus đúng.
- SPA route và nội dung cập nhật không làm mất ngữ cảnh.
- Có test screen reader trên tổ hợp chính.
- Có test voice/switch/zoom/contrast khi thuộc phạm vi hỗ trợ.
- Automated scan được bổ sung bằng test thủ công.
- Accessibility tree được kiểm tra khi cần chẩn đoán.
- Bằng chứng có OS, browser, screen reader và phiên bản.
- Mỗi test có ID và liên kết tới yêu cầu hoặc WCAG criterion.
- Lỗi được ưu tiên theo tác động tới khả năng hoàn thành tác vụ.

Thiết kế test accessibility hiệu quả bắt đầu từ tác vụ mà người dùng cần hoàn thành. Khi từng thao tác bàn phím, điểm focus, ngữ nghĩa truy cập và thông báo được mô tả bằng điều kiện cụ thể, nhóm có thể kiểm tra cả giao diện lẫn trải nghiệm công nghệ hỗ trợ. Kết quả không chỉ là một trang có thể điều hướng bằng Tab, mà là một luồng nghiệp vụ có thể tìm thấy, hiểu, thao tác và hoàn tất bằng những phương thức truy cập mà sản phẩm cam kết hỗ trợ.

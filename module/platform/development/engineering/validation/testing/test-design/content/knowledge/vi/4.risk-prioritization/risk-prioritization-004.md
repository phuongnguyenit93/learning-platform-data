# Cân đối luồng phổ biến với tình huống hiếm nhưng hậu quả lớn

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử theo rủi ro giúp nhóm phân bổ thời gian vào những hành vi có khả năng gây thiệt hại đáng kể nếu hoạt động sai. Một quy trình thường có luồng chính được sử dụng hàng ngày và nhiều nhánh ít xuất hiện hơn. Nếu chỉ dựa vào tần suất, nhóm dễ tập trung vào những thao tác quen thuộc mà bỏ qua các sự cố hiếm như thu tiền hai lần, cấp quyền sai, mất dữ liệu hoặc xử lý không thể đảo ngược.

Một chiến lược kiểm thử tốt cần xem xét đồng thời tần suất, xác suất lỗi, mức độ ảnh hưởng, phạm vi phơi nhiễm và khả năng phát hiện. Luồng phổ biến cần được kiểm tra đủ rộng để bảo vệ hoạt động thường ngày. Tình huống hiếm nhưng có hậu quả nghiêm trọng cần được kiểm tra có chủ đích, ngay cả khi dữ liệu lịch sử cho thấy rất ít lần xảy ra.

Sau bài học, người học có thể:

- Phân biệt tần suất sử dụng, xác suất xảy ra lỗi và mức độ ảnh hưởng.
- Nhận diện rủi ro trong luồng chính, nhánh thay thế và ngoại lệ.
- Ước lượng và xếp hạng rủi ro bằng tiêu chí minh bạch.
- Chọn độ sâu kiểm thử phù hợp cho luồng phổ biến và tình huống hiếm nhưng nghiêm trọng.
- Gắn test case với rủi ro, kết quả kiểm thử và quyết định chấp nhận rủi ro còn lại.

## 1. Vì sao tần suất không thể là tiêu chí duy nhất?

Tần suất cho biết một hành vi hoặc sự kiện xuất hiện thường xuyên đến mức nào. Mức độ ảnh hưởng cho biết hậu quả nếu hành vi đó sai. Hai đại lượng này trả lời hai câu hỏi khác nhau.

Ví dụ:

- Người dùng thường xuyên nhập sai mã giảm giá. Hệ thống hiển thị thông báo không hợp lệ có thể gây bất tiện nhưng thường không làm mất tiền hoặc dữ liệu.
- Dịch vụ thanh toán hiếm khi hết thời gian chờ sau khi đã ghi nhận giao dịch. Nếu hệ thống gửi lại mà không kiểm tra trạng thái, khách hàng có thể bị thu tiền hai lần.
- Một thao tác quản trị hiếm khi được thực hiện nhưng nếu cấp nhầm quyền có thể làm lộ dữ liệu của nhiều người.

Trường hợp đầu có thể xảy ra thường xuyên nhưng hậu quả thấp. Hai trường hợp sau ít xuất hiện hơn nhưng hậu quả có thể rất lớn. Chỉ đếm số lần xuất hiện sẽ xếp sai thứ tự ưu tiên.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Tần suất sử dụng | Số lần một luồng hoặc chức năng được sử dụng trong một khoảng thời gian | Tạo đơn hàng diễn ra hàng nghìn lần mỗi ngày. |
| Xác suất lỗi | Khả năng một lỗi hoặc điều kiện thất bại xuất hiện trong một cơ hội xử lý | Một lỗi đồng bộ có thể xảy ra ở một tỷ lệ nhỏ giao dịch thanh toán. |
| Mức độ ảnh hưởng | Mức thiệt hại nếu lỗi xảy ra | Một lần cấp quyền sai có thể làm lộ dữ liệu nhạy cảm. |
| Mức phơi nhiễm | Số người, giao dịch, bản ghi hoặc hệ thống có thể chịu tác động | Một lỗi ở bước tính phí dùng chung có thể ảnh hưởng mọi đơn hàng. |
| Khả năng phát hiện | Khả năng lỗi được nhận biết kịp thời trước khi gây hậu quả kéo dài | Giao dịch trùng có thể khó phát hiện nếu không đối soát. |

Tần suất của một luồng không đồng nghĩa với xác suất lỗi của luồng đó. Một luồng có thể chạy rất thường xuyên và ổn định; một nhánh ít dùng vẫn có thể chứa điểm lỗi nghiêm trọng. Cần phân tích từng điều kiện, bước xử lý và điểm chuyển trạng thái.

### Xem xét xác suất cùng quy mô phơi nhiễm

Một sự kiện có xác suất thấp trên mỗi giao dịch vẫn có thể xuất hiện nhiều lần khi số giao dịch rất lớn. Ngược lại, một thao tác hiếm có thể không tạo ra nhiều lần xảy ra nhưng hậu quả của mỗi lần lại rất nghiêm trọng.

Ví dụ minh họa:

- Một lỗi có xác suất 0,1% trên 100.000 giao dịch tạo ra khoảng 100 cơ hội xảy ra lỗi theo ước lượng đơn giản.
- Một lỗi có xác suất 1 trên 1.000.000 giao dịch có thể không xuất hiện trong một tập dữ liệu nhỏ, nhưng không vì vậy mà có thể bỏ qua nếu mỗi lần xảy ra gây mất dữ liệu không thể phục hồi.

Các phép tính này chỉ giúp hình dung quy mô. Chúng không thay thế việc đánh giá hậu quả, giả định thống kê và sự khác biệt giữa môi trường kiểm thử với môi trường thực tế.

## 2. Xác định rủi ro từ mô hình hành vi

Rủi ro kiểm thử thường gắn với một hành vi, điều kiện, điểm quyết định, trạng thái hoặc hoạt động cụ thể. Có thể bắt đầu từ mô hình luồng nghiệp vụ và lần theo từng đường đi:

1. Xác định luồng chính, nhánh thay thế và nhánh ngoại lệ.
2. Đánh dấu các bước có tiền, quyền, dữ liệu quan trọng, tài nguyên dùng chung hoặc tác động khó đảo ngược.
3. Tìm điều kiện có thể làm hệ thống chọn sai nhánh hoặc bỏ qua kiểm tra.
4. Xem xét tình huống thất bại giữa chừng, gửi lại, chạy đồng thời hoặc mất phản hồi từ hệ thống ngoài.
5. Xác định người dùng, giao dịch và dữ liệu có thể bị ảnh hưởng.
6. Ghi nguồn yêu cầu và bằng chứng dùng để đánh giá rủi ro.

Một phát biểu rủi ro nên diễn đạt rõ điều kiện, lỗi có thể xảy ra và hậu quả:

**Nếu** dịch vụ thanh toán đã ghi nhận giao dịch nhưng phản hồi bị mất, **thì** hệ thống có thể gửi lại yêu cầu thu tiền, **dẫn đến** khách hàng bị tính phí hai lần.

Hoặc:

**Nếu** kiểm tra quyền bị bỏ qua ở nhánh phê duyệt thay thế, **thì** người không có thẩm quyền có thể phê duyệt hồ sơ, **dẫn đến** vi phạm chính sách và ảnh hưởng dữ liệu hoặc tài chính.

Tránh ghi rủi ro chung chung như “có thể phát sinh lỗi” hoặc “chức năng không ổn định”. Một phát biểu cụ thể giúp nhóm chọn dữ liệu, điều kiện và kết quả cần kiểm tra.

### Các nguồn rủi ro thường gặp

- **Quy tắc nghiệp vụ:** điều kiện tính toán, giới hạn, ngoại lệ, ưu tiên hoặc miễn trừ.
- **Ranh giới dữ liệu:** giá trị biên, dữ liệu rỗng, định dạng, độ chính xác, dữ liệu cũ hoặc không nhất quán.
- **Chuyển trạng thái:** thao tác không hợp lệ, chuyển trạng thái thiếu bước, cập nhật đồng thời hoặc trạng thái cuối sai.
- **Phân quyền:** vai trò không đúng, quyền thừa, quyền thiếu hoặc kiểm tra quyền chỉ có ở một đường đi.
- **Tích hợp:** timeout, phản hồi chậm, phản hồi trùng, mất kết nối hoặc dữ liệu ngoài không đúng hợp đồng.
- **Tính toàn vẹn:** giao dịch một phần, gửi lại, ghi trùng, mất cập nhật hoặc hoàn tác không đầy đủ.
- **Vận hành:** tải cao, xử lý theo lô, tác vụ định kỳ, khôi phục sau sự cố hoặc cấu hình môi trường.

Không phải mọi rủi ro đều có thể suy ra từ số liệu lịch sử. Một thiết kế mới, thay đổi kiến trúc hoặc đường đi chưa từng được sử dụng có thể chưa có dữ liệu để ước lượng xác suất. Hãy ghi rõ mức độ tin cậy của nhận định.

## 3. Đánh giá xác suất và mức độ ảnh hưởng

Để xếp hạng nhất quán, nhóm cần thống nhất tiêu chí trước khi chấm điểm. Có thể dùng thang định tính 1–5, sau đó hiệu chỉnh theo dữ liệu thực tế của sản phẩm.

### Thang xác suất

| Điểm | Mức | Hướng dẫn diễn giải |
|---:|---|---|
| 1 | Rất hiếm | Chưa thấy trong dữ liệu hiện có hoặc chỉ có thể xảy ra dưới tổ hợp điều kiện rất đặc biệt. |
| 2 | Hiếm | Có thể xảy ra nhưng ít gặp trong điều kiện vận hành thông thường. |
| 3 | Thỉnh thoảng | Đã có bằng chứng hoặc có thể xuất hiện trong một số tình huống lặp lại. |
| 4 | Thường gặp | Có khả năng xuất hiện trong nhiều phiên xử lý hoặc nhóm người dùng. |
| 5 | Rất thường gặp | Đã xảy ra nhiều lần hoặc có điều kiện kích hoạt phổ biến. |

Điểm xác suất cần dựa trên cơ hội xảy ra của lỗi, không chỉ dựa vào số lần chức năng được gọi. Nếu có số liệu, ghi rõ mẫu quan sát, khoảng thời gian, mẫu số và điều kiện môi trường. Nếu không có số liệu, dùng đánh giá chuyên gia nhưng phải đánh dấu là ước lượng.

### Thang mức độ ảnh hưởng

Đánh giá hậu quả theo nhiều chiều và lấy mức nghiêm trọng nhất có căn cứ:

| Điểm | Mức | Hướng dẫn diễn giải |
|---:|---|---|
| 1 | Không đáng kể | Bất tiện nhỏ, dễ khắc phục, không ảnh hưởng dữ liệu hoặc giao dịch. |
| 2 | Thấp | Ảnh hưởng giới hạn tới một người dùng hoặc một thao tác; có cách khắc phục đơn giản. |
| 3 | Trung bình | Làm gián đoạn quy trình, cần hỗ trợ hoặc xử lý lại; có thể ảnh hưởng một nhóm người dùng hay một phần dữ liệu. |
| 4 | Cao | Gây thiệt hại tài chính đáng kể, gián đoạn dịch vụ quan trọng hoặc ảnh hưởng nhiều người dùng/dữ liệu. |
| 5 | Nghiêm trọng | Có thể gây mất dữ liệu không thể phục hồi, lộ dữ liệu nhạy cảm, vi phạm pháp lý, ảnh hưởng an toàn hoặc thiệt hại lớn trên diện rộng. |

Mức ảnh hưởng cần phản ánh hậu quả hợp lý có thể xảy ra, kể cả khi xác suất thấp. Đừng giảm mức ảnh hưởng chỉ vì sự cố chưa từng xuất hiện. Cũng không nên đánh giá mọi lỗi giao diện là nghiêm trọng nếu hậu quả thực tế chỉ là bất tiện nhỏ.

### Các yếu tố bổ sung

Ngoài xác suất và ảnh hưởng, xem xét:

- **Phơi nhiễm:** có bao nhiêu giao dịch, người dùng hoặc dữ liệu có thể bị tác động?
- **Khả năng phát hiện:** lỗi có được phát hiện trước khi gây hậu quả hay chỉ xuất hiện qua khiếu nại hoặc đối soát?
- **Khả năng đảo ngược:** có thể hoàn tác, phục hồi hoặc bù trừ an toàn không?
- **Phạm vi lan truyền:** lỗi nằm ở một màn hình hay thành phần dùng chung cho nhiều quy trình?
- **Độ tin cậy của bằng chứng:** điểm số dựa trên dữ liệu, sự cố đã ghi nhận hay nhận định chưa kiểm chứng?

Các yếu tố này giúp giải thích thứ tự ưu tiên và độ sâu kiểm thử. Không nhất thiết cộng tất cả vào một công thức duy nhất, vì một điểm tổng hợp có thể che khuất rủi ro nghiêm trọng.

## 4. Dùng điểm rủi ro có kiểm soát

Một cách sàng lọc đơn giản là tính:

~~~text
Điểm rủi ro sơ bộ = Điểm xác suất × Điểm ảnh hưởng
~~~

Với thang 1–5, điểm sơ bộ nằm trong khoảng 1–25. Nhóm có thể dùng các dải tham khảo sau:

| Điểm sơ bộ | Mức ưu tiên ban đầu | Hướng xử lý |
|---:|---|---|
| 1–4 | Thấp | Kiểm thử cơ bản, có thể chọn mẫu đại diện. |
| 5–9 | Trung bình | Bao phủ điều kiện và nhánh chính; xem xét bổ sung kiểm thử khi có thay đổi. |
| 10–16 | Cao | Thiết kế nhiều trường hợp có mục tiêu, kiểm tra biên và ngoại lệ liên quan. |
| 17–25 | Rất cao | Ưu tiên kiểm thử sâu, kiểm tra phục hồi và các điều kiện thất bại. |

Các dải này chỉ là điểm khởi đầu. Nhóm cần hiệu chỉnh theo sản phẩm, ngành và khẩu vị rủi ro của tổ chức. Không dùng điểm số để tự động loại bỏ kiểm thử.

### Quy tắc ưu tiên vượt ngưỡng

Một số hậu quả cần được ưu tiên cao dù điểm xác suất thấp. Có thể đặt quy tắc bắt buộc xem xét riêng nếu rủi ro liên quan tới:

- Lộ dữ liệu cá nhân hoặc dữ liệu mật.
- Cấp quyền trái phép hoặc vượt qua kiểm soát phê duyệt.
- Thu tiền, hoàn tiền hoặc ghi nhận tài chính sai.
- Mất dữ liệu không thể phục hồi hoặc làm sai lệch dữ liệu gốc.
- Vi phạm yêu cầu pháp lý, hợp đồng hoặc an toàn.
- Tác động diện rộng tới dịch vụ hoặc nhiều khách hàng.

Với các trường hợp này, mức ảnh hưởng nghiêm trọng là lý do đủ để đưa rủi ro vào nhóm ưu tiên xem xét, kể cả khi xác suất được chấm 1. Nhóm cần quyết định kiểm thử, biện pháp kiểm soát và người có thẩm quyền chấp nhận rủi ro còn lại.

### Không để điểm tổng che khuất bản chất

Hai rủi ro có cùng điểm có thể cần chiến lược khác nhau. Rủi ro xác suất cao nhưng ảnh hưởng thấp có thể cần nhiều kiểm thử lặp lại và kiểm tra tính ổn định. Rủi ro rất hiếm nhưng ảnh hưởng nghiêm trọng có thể cần một số ít kịch bản được thiết kế kỹ, mô phỏng điều kiện lỗi, kiểm tra quyền hoặc xác minh khả năng phục hồi.

Ghi riêng xác suất, ảnh hưởng và lý do xếp hạng. Điểm tổng chỉ hỗ trợ so sánh; nó không thay thế phán đoán kỹ thuật và quyết định nghiệp vụ.

## 5. Ví dụ: ưu tiên kiểm thử quy trình đặt hàng và thanh toán

Giả sử một cửa hàng trực tuyến có các đường đi dưới đây. Các tỷ lệ và điểm số chỉ mang tính minh họa để thực hành cách đánh giá.

| ID rủi ro | Đường đi hoặc tình huống | Tần suất/khả năng ước lượng | Ảnh hưởng | Điểm P×I | Nhận định |
|---|---|---:|---:|---:|---|
| R-01 | Tạo đơn thành công với giỏ hàng hợp lệ | Luồng rất phổ biến | 3 | Không áp dụng trực tiếp | Phải bảo vệ luồng nền tảng vì ảnh hưởng tới phần lớn giao dịch. |
| R-02 | Nhập mã giảm giá sai định dạng | Khá thường gặp | 1 | Không áp dụng trực tiếp | Cần kiểm tra thông báo và dữ liệu đầu vào; hậu quả thường thấp. |
| R-03 | Thanh toán timeout sau khi nhà cung cấp đã ghi nhận giao dịch | Hiếm, khó quan sát | 5 | 5 nếu P=1 | Rủi ro nghiêm trọng vì có thể thu tiền trùng hoặc tạo trạng thái không nhất quán. |
| R-04 | Người dùng không có quyền vẫn phê duyệt hoàn tiền | Rất hiếm | 5 | 5 nếu P=1 | Cần kiểm tra quyền ở mọi đường đi và xác minh dấu vết kiểm toán. |
| R-05 | Hai yêu cầu đồng thời giữ cùng một đơn vị hàng cuối cùng | Thỉnh thoảng khi tải cao | 4 | 12 nếu P=3 | Có thể bán vượt tồn kho hoặc tạo cam kết giao hàng không thực hiện được. |

R-01 không có điểm P×I vì đây là một luồng thành công, không phải bản thân một lỗi đã xác định. Tuy vậy, luồng này cần kiểm thử nền tảng do tần suất và phạm vi sử dụng lớn. R-03 và R-04 cần được ưu tiên đặc biệt dù rất hiếm, vì hậu quả có thể nghiêm trọng. R-05 cần kiểm tra đồng thời để bảo vệ tính nhất quán của tồn kho.

### Chuyển đánh giá thành chiến lược kiểm thử

| Rủi ro | Trọng tâm kiểm thử | Bằng chứng mong đợi |
|---|---|---|
| R-01: Luồng đặt hàng phổ biến | Kiểm tra dữ liệu hợp lệ, tổng tiền, phí, giữ hàng, thanh toán và trạng thái đơn; bao phủ các lớp dữ liệu đại diện. | Đơn được tạo đúng một lần; tổng tiền và trạng thái nhất quán; thông báo đúng. |
| R-02: Mã giảm giá sai | Phân lớp mã hợp lệ/không hợp lệ, giá trị rỗng, định dạng sai và giới hạn độ dài nếu có quy định. | Mã không hợp lệ bị từ chối; không làm thay đổi tổng tiền hoặc trạng thái ưu đãi ngoài dự kiến. |
| R-03: Timeout sau khi thu tiền | Mô phỏng mất phản hồi sau khi giao dịch được ghi nhận; tra cứu trạng thái; gửi lại cùng mã định danh giao dịch; kiểm tra đối soát. | Chỉ có một khoản thu; đơn được xác nhận đúng một lần hoặc chuyển trạng thái chờ xử lý theo quy tắc. |
| R-04: Phê duyệt trái phép | Kiểm tra vai trò hợp lệ/không hợp lệ qua giao diện, API và đường xử lý thay thế; thử thay đổi định danh hoặc gửi trực tiếp yêu cầu. | Yêu cầu trái phép bị từ chối; dữ liệu không đổi; sự kiện bị từ chối được ghi nhận theo chính sách. |
| R-05: Giữ hàng đồng thời | Gửi các yêu cầu cạnh tranh trong điều kiện tồn kho chỉ còn một đơn vị; kiểm tra khóa, giao dịch và kết quả cuối. | Chỉ số lượng đơn được xác nhận phù hợp với tồn kho; không tạo dữ liệu giữ hàng mâu thuẫn. |

Ví dụ cho thấy nhóm cần hai lớp bảo vệ cùng lúc:

1. Kiểm thử luồng phổ biến với dữ liệu đại diện và các biến thể thường gặp để bảo đảm trải nghiệm hàng ngày.
2. Kiểm thử có mục tiêu cho tình huống hiếm nhưng có hậu quả lớn, thường cần mô phỏng lỗi, kiểm tra trạng thái nội bộ, đối soát hoặc phối hợp với hệ thống tích hợp.

Không nên chỉ tăng số lượng test case cho luồng phổ biến rồi xem đó là bao phủ rủi ro. Cũng không nên dành toàn bộ thời gian cho một số sự cố hiếm mà bỏ qua lỗi cơ bản ảnh hưởng tới phần lớn người dùng.

## 6. Cân đối độ rộng và độ sâu kiểm thử

Độ rộng là số lượng luồng, nhánh, lớp dữ liệu và điều kiện được bao phủ. Độ sâu là mức chi tiết khi kiểm tra một tình huống, bao gồm trạng thái trước/sau, tác động dữ liệu, lỗi tích hợp, khả năng phục hồi và các lần thử lại.

### Với luồng phổ biến

Ưu tiên độ rộng hợp lý:

- Kiểm tra luồng thành công từ đầu tới cuối.
- Bao phủ các lớp dữ liệu và vai trò thường gặp.
- Kiểm tra giá trị biên ở các quy tắc ảnh hưởng trực tiếp tới kết quả.
- Kiểm tra các nhánh thay thế được sử dụng thường xuyên.
- Theo dõi lỗi hồi quy sau mỗi thay đổi.

Luồng phổ biến cũng cần kiểm thử sâu ở những điểm có rủi ro cao. Ví dụ, một thao tác tính tổng tiền được gọi trong hầu hết giao dịch nên cần kiểm tra chính xác về đơn vị, làm tròn, thuế, giảm giá và phí.

### Với tình huống hiếm nhưng hậu quả lớn

Ưu tiên độ sâu có mục tiêu:

- Tái tạo chính xác điều kiện kích hoạt lỗi.
- Kiểm tra trạng thái trước, trong và sau sự cố.
- Xác minh không có tác động một phần hoặc tác động trùng.
- Kiểm tra hoàn tác, bù trừ, phục hồi và đối soát.
- Kiểm tra quyền, nhật ký kiểm toán và cảnh báo khi liên quan.
- Xác minh hệ thống có thể phục hồi an toàn sau khi dịch vụ ngoài hoạt động trở lại.

Một tình huống hiếm không nhất thiết cần hàng trăm test case. Một số test case có dữ liệu, thời điểm và điều kiện lỗi được kiểm soát tốt có thể cung cấp bằng chứng mạnh hơn nhiều trường hợp ngẫu nhiên.

### Ma trận lựa chọn độ sâu

| Tần suất | Ảnh hưởng thấp | Ảnh hưởng cao hoặc nghiêm trọng |
|---|---|---|
| Cao | Bao phủ rộng, kiểm tra dữ liệu đại diện, thông báo và hồi quy. | Bao phủ rộng và kiểm tra sâu các điểm tính toán, trạng thái, dữ liệu hoặc quyền quan trọng. |
| Thấp | Chọn mẫu theo rủi ro, kiểm tra các điều kiện kích hoạt chính. | Ưu tiên có chủ đích; mô phỏng lỗi, kiểm tra phục hồi, quyền và tác động cuối. |

Ma trận giúp thảo luận phân bổ nguồn lực. Quyết định cuối vẫn cần xét phạm vi phơi nhiễm, khả năng phát hiện, khả năng đảo ngược và yêu cầu tuân thủ.

## 7. Chọn kỹ thuật kiểm thử theo dạng rủi ro

Các kỹ thuật thiết kế test case hỗ trợ những loại rủi ro khác nhau:

- **Phân lớp tương đương:** dùng khi đầu vào có các nhóm dự kiến được xử lý giống nhau. Ví dụ mã ưu đãi hợp lệ, hết hạn, chưa tồn tại hoặc sai định dạng.
- **Giá trị biên:** dùng cho số lượng, hạn mức, ngày hiệu lực, độ dài và ngưỡng tiền. Kiểm tra sát dưới, đúng tại và sát trên biên.
- **Bảng quyết định:** dùng khi kết quả phụ thuộc nhiều điều kiện như vai trò, trạng thái giao dịch, hạn mức và loại khách hàng.
- **Chuyển trạng thái:** dùng để kiểm tra sự kiện có được phép ở trạng thái hiện tại và trạng thái mới có hợp lệ không.
- **Kiểm thử luồng và nhánh:** dùng để kiểm tra trình tự, nhánh thay thế, điểm hợp nhất và đường đi ngoại lệ.
- **Kiểm thử lỗi và phục hồi:** dùng để mô phỏng timeout, mất kết nối, phản hồi sai, xử lý một phần, thử lại và bù trừ.
- **Kiểm thử đồng thời:** dùng khi nhiều yêu cầu có thể cập nhật cùng tài nguyên hoặc cùng trạng thái.
- **Kiểm thử phân quyền:** dùng để kiểm tra vai trò, quyền trên từng đường đi và khả năng gọi trực tiếp điểm xử lý.

Không cần áp dụng mọi kỹ thuật cho mọi rủi ro. Chọn kỹ thuật dựa trên cơ chế lỗi cần phát hiện và bằng chứng cần thu thập. Với rủi ro thu tiền trùng, chỉ kiểm tra thông báo trên giao diện là chưa đủ; cần xác minh số giao dịch, trạng thái đơn và dữ liệu đối soát.

## 8. Quản lý rủi ro còn lại và cập nhật ưu tiên

Không có chiến lược kiểm thử nào loại bỏ hoàn toàn rủi ro. Sau khi kiểm thử, cần ghi nhận:

- Rủi ro đã được kiểm tra bằng test case nào.
- Kết quả thực thi và bằng chứng thu được.
- Những điều kiện chưa thể mô phỏng hoặc chưa có môi trường kiểm thử.
- Lỗi đã phát hiện, biện pháp sửa và kết quả kiểm tra lại.
- Rủi ro còn lại và người có thẩm quyền quyết định chấp nhận hoặc xử lý tiếp.

Rủi ro còn lại không nên bị ẩn sau một tỷ lệ bao phủ chung. Nếu không thể kiểm tra một tình huống nghiêm trọng do thiếu môi trường hoặc phụ thuộc bên ngoài, ghi rõ giới hạn và phương án giảm thiểu như giám sát, cảnh báo, giới hạn giao dịch hoặc quy trình đối soát.

### Khi nào cần đánh giá lại?

- Yêu cầu hoặc quy tắc nghiệp vụ thay đổi.
- Có sự cố mới, lỗi nghiêm trọng hoặc khiếu nại lặp lại.
- Lưu lượng, nhóm người dùng hoặc quy mô dữ liệu thay đổi.
- Thay đổi kiến trúc, nhà cung cấp hoặc hợp đồng tích hợp.
- Có thêm cơ chế quyền, phê duyệt hoặc xử lý tự động.
- Một biện pháp kiểm soát được thêm, gỡ bỏ hoặc không còn hiệu quả.

Số liệu vận hành giúp điều chỉnh ước lượng, nhưng không nên dùng việc “chưa từng xảy ra” làm bằng chứng duy nhất để hạ ưu tiên. Một tình huống có thể chưa xảy ra vì chưa có đủ cơ hội, chưa được quan sát hoặc chưa được phát hiện.

## 9. Những sai lầm thường gặp khi ưu tiên kiểm thử

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Chỉ kiểm thử chức năng được dùng nhiều | Bỏ qua nhánh ít gặp nhưng có hậu quả lớn | Đánh giá riêng xác suất và ảnh hưởng của từng rủi ro. |
| Coi lỗi chưa từng xảy ra là không thể xảy ra | Dữ liệu lịch sử có thể ít hoặc thiếu khả năng quan sát | Ghi mức tin cậy và xem xét cơ chế lỗi, thay đổi hệ thống. |
| Chỉ dùng điểm P×I | Điểm tổng có thể che khuất hậu quả nghiêm trọng | Đặt quy tắc ưu tiên bắt buộc cho bảo mật, dữ liệu, tài chính và an toàn. |
| Dùng tần suất luồng thay cho xác suất lỗi | Luồng phổ biến không có nghĩa là lỗi phổ biến | Xác định mẫu số và cơ hội xảy ra lỗi. |
| Chỉ kiểm tra thông báo lỗi | Bỏ sót dữ liệu, trạng thái và tác động một phần | Kiểm tra cả trạng thái cuối, tài nguyên và khả năng phục hồi. |
| Phân bổ số test case bằng nhau cho mọi chức năng | Không phản ánh mức rủi ro và hậu quả | Phân bổ theo rủi ro, độ phức tạp và yêu cầu tuân thủ. |
| Không cập nhật xếp hạng sau thay đổi | Ưu tiên có thể không còn phù hợp với sản phẩm hiện tại | Đánh giá lại khi có thay đổi, sự cố hoặc bằng chứng mới. |

## 10. Checklist lập kế hoạch kiểm thử theo rủi ro

- [ ] Đã liệt kê luồng chính, nhánh thay thế và tình huống ngoại lệ.
- [ ] Mỗi rủi ro có điều kiện kích hoạt, lỗi có thể xảy ra và hậu quả cụ thể.
- [ ] Tần suất sử dụng được phân biệt với xác suất lỗi.
- [ ] Đã xem xét quy mô phơi nhiễm và phạm vi ảnh hưởng.
- [ ] Xác suất và ảnh hưởng dùng tiêu chí chấm điểm thống nhất.
- [ ] Rủi ro nghiêm trọng được xem xét riêng dù xác suất thấp.
- [ ] Mức độ tin cậy và nguồn bằng chứng của từng đánh giá được ghi lại.
- [ ] Luồng phổ biến có kiểm thử nền tảng và bao phủ dữ liệu đại diện.
- [ ] Tình huống hiếm nhưng nghiêm trọng có kịch bản kiểm tra sâu, phục hồi hoặc đối soát.
- [ ] Mỗi test case liên kết được với rủi ro và yêu cầu liên quan.
- [ ] Kết quả, giới hạn kiểm thử và rủi ro còn lại được ghi nhận.
- [ ] Có người chịu trách nhiệm xem xét và chấp nhận rủi ro còn lại.

## Kết luận

Cân đối kiểm thử theo rủi ro đòi hỏi nhìn đồng thời vào khả năng xảy ra và hậu quả của lỗi. Luồng phổ biến cần độ bao phủ đủ rộng để bảo vệ hoạt động thường ngày; tình huống hiếm nhưng nghiêm trọng cần được ưu tiên bằng các kịch bản có mục tiêu và bằng chứng phục hồi rõ ràng. Khi tiêu chí đánh giá minh bạch và được cập nhật theo dữ liệu mới, nhóm có thể phân bổ nguồn lực hợp lý và tăng độ bao phủ có ý nghĩa.

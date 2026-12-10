# Xác định mức bao phủ mục tiêu theo rủi ro

Một bộ kiểm thử có nhiều test case chưa chắc đã bảo vệ tốt những phần quan trọng nhất của sản phẩm. Nếu dành phần lớn thời gian cho các lỗi ít ảnh hưởng trong khi luồng thanh toán, phân quyền hoặc dữ liệu quan trọng chỉ được kiểm tra sơ sài, nhóm vẫn có thể bỏ sót lỗi gây thiệt hại lớn. Thiết kế kiểm thử cần trả lời hai câu hỏi: điều gì có thể hỏng và mức độ kiểm tra nào là phù hợp với rủi ro đó?

**Kiểm thử dựa trên rủi ro** dùng thông tin về khả năng xảy ra và hậu quả của lỗi để xác định thứ tự ưu tiên, phạm vi và chiều sâu kiểm thử. Từ kết quả đánh giá, nhóm đặt ra **mức bao phủ mục tiêu** cho từng yêu cầu, chức năng hoặc kịch bản rủi ro. Mức bao phủ này định hướng việc chọn kỹ thuật, dữ liệu, môi trường và bằng chứng cần thu thập.

Trong thiết kế kiểm thử, mục tiêu không phải là tạo một tỷ lệ phần trăm đẹp cho toàn hệ thống. Mục tiêu là có bằng chứng đủ mạnh cho những rủi ro quan trọng, hiểu rõ phần còn chưa được kiểm tra và giúp người có trách nhiệm đưa ra quyết định về rủi ro còn lại.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt rủi ro sản phẩm với rủi ro dự án kiểm thử.
- Nhận diện các tình huống lỗi có thể ảnh hưởng đến người dùng, dữ liệu và hoạt động nghiệp vụ.
- Ước lượng khả năng xảy ra và mức độ ảnh hưởng theo tiêu chí đã thống nhất.
- Xếp hạng rủi ro và xác định thứ tự ưu tiên kiểm thử.
- Chuyển mức rủi ro thành mục tiêu bao phủ có thể kiểm tra và có bằng chứng.
- Kết hợp phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro.
- Theo dõi mức bao phủ thực tế, rủi ro còn lại và tác động khi sản phẩm thay đổi.

## 1. Rủi ro trong kiểm thử là gì?

**Rủi ro sản phẩm (product risk)** là khả năng một điều kiện, lỗi hoặc hành vi của sản phẩm dẫn đến hậu quả không mong muốn. Hậu quả có thể là mất tiền, sai dữ liệu, lộ thông tin, gián đoạn dịch vụ, vi phạm cam kết, giảm khả năng sử dụng hoặc mất niềm tin của người dùng.

Ví dụ trong một nền tảng học trực tuyến:

- Người học bị thu tiền hai lần khi cổng thanh toán gửi lại thông báo.
- Hai người cùng đăng ký chỗ cuối cùng và hệ thống xác nhận vượt sức chứa.
- Người học chưa hoàn thành điều kiện nhưng vẫn nhận chứng chỉ.
- Người dùng có thể xem tiến độ hoặc kết quả học tập của tài khoản khác.
- Một lỗi hiển thị nhỏ làm nhãn của một trường tùy chọn bị lệch.

Các tình huống trên có mức hậu quả khác nhau. Lỗi thu tiền hai lần hoặc lộ dữ liệu có thể gây ảnh hưởng lớn hơn lỗi trình bày nhỏ. Vì vậy, mức độ kiểm thử cần phản ánh rủi ro thay vì chỉ dựa trên số lượng chức năng.

**Rủi ro dự án kiểm thử (project risk)** là yếu tố có thể làm cản trở việc lập kế hoạch hoặc thực hiện kiểm thử, chẳng hạn môi trường không ổn định, thiếu dữ liệu, phụ thuộc bên thứ ba, thiếu người có kiến thức nghiệp vụ hoặc thời gian kiểm thử bị rút ngắn. Rủi ro dự án có thể làm tăng rủi ro sản phẩm vì một số kiểm tra không thể thực hiện hoặc bằng chứng không đủ tin cậy.

Hai loại rủi ro cần được theo dõi riêng. Một tính năng có rủi ro sản phẩm cao vẫn cần ưu tiên, kể cả khi việc kiểm thử nó khó khăn. Khi có rủi ro dự án, nhóm cần ghi rõ ảnh hưởng đến mức bao phủ và kế hoạch xử lý.

## 2. Nhận diện rủi ro sản phẩm

Rủi ro nên được mô tả thành tình huống cụ thể, có nguyên nhân và hậu quả. Cách viết hữu ích:

**Do [điều kiện hoặc nguyên nhân], [lỗi hoặc hành vi sai] có thể xảy ra, dẫn đến [hậu quả đối với người dùng hoặc nghiệp vụ].**

Ví dụ: Do hệ thống không xử lý thông báo thanh toán lặp một cách idempotent, cùng một khoản thanh toán có thể được ghi nhận nhiều lần, dẫn đến người học bị thu tiền trùng hoặc số dư giao dịch sai.

Khi tìm rủi ro, hãy xem xét các nguồn sau:

| Nguồn xem xét | Câu hỏi gợi ý | Ví dụ rủi ro |
|---|---|---|
| Yêu cầu và quy tắc nghiệp vụ | Quy tắc nào gây hậu quả lớn nếu tính sai? | Tính sai học phí hoặc điều kiện hoàn tiền |
| Dữ liệu và trạng thái | Dữ liệu nào cần chính xác, nhất quán hoặc không được mất? | Ghi sai tiến độ, cấp chứng chỉ sai trạng thái |
| Vai trò và quyền truy cập | Ai được xem, sửa hoặc phê duyệt dữ liệu? | Người học xem được hồ sơ của người khác |
| Tích hợp và giao tiếp | Điều gì xảy ra khi dịch vụ chậm, lỗi hoặc gửi thông điệp lặp? | Giao dịch thanh toán trùng hoặc đăng ký không được xác nhận |
| Luồng phức tạp và đồng thời | Có nhiều nhánh, giới hạn hoặc thao tác cạnh tranh không? | Hai yêu cầu cùng giữ một chỗ cuối cùng |
| Thay đổi gần đây | Thành phần nào vừa được sửa hoặc có lịch sử lỗi? | Thay đổi cách tính tiến độ làm sai điều kiện cấp chứng chỉ |
| Mức độ sử dụng | Luồng nào được dùng thường xuyên hoặc vào thời điểm cao tải? | Đăng nhập hoặc ghi danh bị gián đoạn |
| Yêu cầu phi chức năng | Có ngưỡng hiệu năng, bảo mật, khả năng truy cập hoặc sẵn sàng nào? | Thời gian phản hồi vượt cam kết |

Không chỉ tìm rủi ro trong chức năng mới. Một thay đổi nhỏ ở thành phần dùng chung có thể ảnh hưởng đến nhiều luồng cũ. Hãy kết hợp yêu cầu, kiến trúc, hợp đồng, mô hình, lịch sử lỗi, phản hồi người dùng và ý kiến của người am hiểu nghiệp vụ.

### 2.1. Mô tả rủi ro đủ cụ thể

Một mục rủi ro chỉ ghi “thanh toán có thể lỗi” chưa giúp thiết kế kiểm thử. Cần cụ thể hóa:

- **Tình huống:** người dùng gửi yêu cầu thanh toán, nhưng phản hồi từ cổng thanh toán bị timeout.
- **Nguyên nhân có thể:** hệ thống thử lại hoặc nhận lại callback mà không kiểm tra mã giao dịch.
- **Hậu quả:** tạo hai giao dịch hoặc hiển thị trạng thái thanh toán không khớp với số tiền đã thu.
- **Phạm vi:** API thanh toán, xử lý callback, dữ liệu giao dịch và màn hình lịch sử.
- **Bằng chứng cần có:** mã giao dịch, số bản ghi, trạng thái cuối cùng, số tiền và phản hồi hiển thị.

Mô tả càng cụ thể thì càng dễ xác định điều kiện, test case và oracle. Tránh ghi rủi ro theo tên chức năng chung chung mà không chỉ ra lỗi và hậu quả có thể xảy ra.

## 3. Ước lượng mức rủi ro

Mức rủi ro thường được xem xét từ hai yếu tố:

- **Khả năng xảy ra (likelihood):** xác suất hoặc mức dễ xảy ra của tình huống lỗi trong điều kiện sử dụng dự kiến.
- **Mức độ ảnh hưởng (impact):** hậu quả nếu lỗi xảy ra, xét theo nghiệp vụ, tài chính, dữ liệu, bảo mật, vận hành, tuân thủ và trải nghiệm người dùng.

Một cách chấm điểm đơn giản là dùng thang 1 đến 5 cho mỗi yếu tố và tính điểm tham khảo:

\[
R = P \times I
\]

Trong đó \(P\) là điểm khả năng xảy ra, \(I\) là điểm ảnh hưởng. Điểm số giúp sắp xếp và thảo luận, không phải xác suất thống kê hoặc kết luận khách quan tuyệt đối. Nhóm cần thống nhất định nghĩa từng mức và áp dụng nhất quán.

### 3.1. Ví dụ thang điểm

| Điểm | Khả năng xảy ra | Mức độ ảnh hưởng |
|---:|---|---|
| 1 | Hiếm gặp; ít điều kiện kích hoạt và chưa có dấu hiệu tái diễn | Bất tiện nhỏ, dễ khôi phục, không ảnh hưởng dữ liệu quan trọng |
| 2 | Ít gặp; cần một số điều kiện đặc biệt | Ảnh hưởng nhỏ đến một nhóm người dùng hoặc một thao tác phụ |
| 3 | Có thể xảy ra; luồng có độ phức tạp hoặc đã có lỗi tương tự | Làm gián đoạn một chức năng chính hoặc cần hỗ trợ xử lý |
| 4 | Dễ xảy ra trong điều kiện sử dụng thường gặp hoặc thay đổi có nhiều điểm nhạy cảm | Ảnh hưởng lớn đến nghiệp vụ, nhiều người dùng hoặc dữ liệu quan trọng |
| 5 | Rất dễ xảy ra, có dấu hiệu tái diễn hoặc khó kiểm soát | Thiệt hại nghiêm trọng về tài chính, dữ liệu, bảo mật, tuân thủ hoặc hoạt động |

Điểm khả năng xảy ra nên dựa trên bằng chứng như tần suất sử dụng, độ phức tạp, lịch sử lỗi, mức độ thay đổi và phụ thuộc bên ngoài. Điểm ảnh hưởng cần xét hậu quả lớn nhất hợp lý trong phạm vi đã xác định, không chỉ mức bất tiện trung bình.

Nếu một lỗi có khả năng xảy ra thấp nhưng hậu quả rất nghiêm trọng, không nên để điểm tích đơn giản làm nó bị xếp thấp. Nhóm có thể đặt quy tắc nâng mức ưu tiên cho rủi ro bảo mật, an toàn, mất dữ liệu hoặc tuân thủ, bất kể điểm tích. Quy tắc nâng mức phải được ghi trong phương pháp đánh giá.

### 3.2. Xếp hạng tham khảo

Với thang điểm trên, nhóm có thể dùng các khoảng minh họa sau:

| Điểm R | Mức tham khảo | Cách xử lý ban đầu |
|---:|---|---|
| 15–25 | Rất cao | Ưu tiên thiết kế và thực hiện kiểm thử; cần có người chịu trách nhiệm chấp nhận rủi ro còn lại |
| 8–14 | Cao | Bao phủ đầy đủ các kịch bản quan trọng và kiểm tra các nhánh lỗi chính |
| 4–7 | Trung bình | Bao phủ luồng chính, ngoại lệ phổ biến và đại diện dữ liệu |
| 1–3 | Thấp | Bao phủ cơ bản hoặc kiểm tra theo mẫu phù hợp với mức ảnh hưởng |

Đây là ngưỡng ví dụ, không phải chuẩn bắt buộc. Dự án cần điều chỉnh ngưỡng theo sản phẩm, mức chấp nhận rủi ro, yêu cầu pháp lý, chính sách nội bộ và năng lực kiểm thử. Khi nhiều rủi ro có cùng điểm, có thể ưu tiên rủi ro có hậu quả nghiêm trọng hơn, xuất hiện ở luồng dùng thường xuyên hơn hoặc khó phát hiện hơn.

### 3.3. Khả năng phát hiện và các yếu tố bổ sung

Một số nhóm đánh giá thêm **khả năng phát hiện**: lỗi có dễ được nhận ra trước khi gây hậu quả hay không. Lỗi khó phát hiện, không có log hoặc không có đối soát có thể cần ưu tiên cao hơn. Có thể ghi nhận yếu tố này thành cột riêng hoặc dùng như tiêu chí điều chỉnh mức ưu tiên.

Không nên trộn nhiều thang điểm khác nhau vào một công thức mà không giải thích. Nếu nhóm dùng phương pháp như Risk Priority Number trong FMEA, cần định nghĩa rõ điểm mức độ nghiêm trọng, khả năng xảy ra và khả năng phát hiện, cách tính cũng như cách xử lý trường hợp điểm số bằng nhau. Công thức chỉ hỗ trợ quyết định; người phụ trách vẫn phải xem xét bản chất của từng hậu quả.

## 4. Từ mức rủi ro đến mức bao phủ mục tiêu

**Mức bao phủ mục tiêu (target coverage)** là phạm vi và chiều sâu kiểm thử mà nhóm dự định đạt cho một yêu cầu, quy tắc, chức năng hoặc kịch bản rủi ro. Mục tiêu này cần trả lời:

1. Những kịch bản rủi ro nào phải được kiểm tra?
2. Cần kiểm tra bao nhiêu nhánh, trạng thái, giá trị biên hoặc tương tác?
3. Cần kiểm tra ở cấp nào: thành phần, API, tích hợp, giao diện hay toàn luồng?
4. Bằng chứng nào chứng minh hành vi đạt yêu cầu?
5. Điều kiện nào cho phép kết luận đã đạt mục tiêu?

Mức bao phủ không chỉ là tỷ lệ dòng lệnh được thực thi. Code coverage có thể cho biết đoạn mã đã chạy, nhưng không chứng minh dữ liệu biên, quy tắc nghiệp vụ, quyền truy cập, trạng thái lỗi hoặc hậu quả đối với người dùng đã được kiểm tra đúng.

Hãy xác định mục tiêu ở mức có ý nghĩa với rủi ro. Ví dụ, với nguy cơ thu tiền hai lần, mục tiêu có thể yêu cầu kiểm tra callback lặp, retry sau timeout, giao dịch thành công và thất bại, đối soát số tiền và bảo đảm chỉ có một kết quả chi trả. Một con số bao phủ dòng mã cao không thay thế được các kiểm tra này.

### 4.1. Các chiều bao phủ cần cân nhắc

| Chiều bao phủ | Câu hỏi cần trả lời | Bằng chứng điển hình |
|---|---|---|
| Yêu cầu và quy tắc | Mỗi quy tắc quan trọng có test case liên kết chưa? | Ma trận truy vết yêu cầu - test case |
| Kịch bản rủi ro | Các cách lỗi có thể xảy ra đã được thử chưa? | Danh sách kịch bản và kết quả |
| Điều kiện và quyết định | Các nhánh chấp nhận, từ chối và tổ hợp điều kiện đã được kiểm tra chưa? | Bảng quyết định và rule coverage |
| Dữ liệu và giá trị biên | Miền hợp lệ, không hợp lệ, biên dưới và biên trên đã được đại diện chưa? | Bộ dữ liệu và kết quả xác thực |
| Trạng thái và chuyển đổi | Các trạng thái quan trọng, chuyển đổi hợp lệ và bị cấm đã được thử chưa? | Mô hình trạng thái và test log |
| Vai trò và quyền | Các vai trò có được phép đúng phạm vi dữ liệu và hành động không? | Ma trận vai trò - quyền và bằng chứng truy cập |
| Tích hợp và lỗi phụ thuộc | Timeout, retry, thông điệp lặp và phản hồi lỗi có được xử lý đúng không? | Log trao đổi, mã giao dịch và trạng thái cuối |
| Phi chức năng | Ngưỡng hiệu năng, bảo mật, sẵn sàng hoặc khả năng truy cập có được đo không? | Báo cáo đo và điều kiện môi trường |

Không phải rủi ro nào cũng cần mọi chiều bao phủ. Hãy chọn các chiều liên quan đến nguyên nhân và hậu quả của rủi ro, đồng thời ghi lý do khi một chiều được xem là không áp dụng.

### 4.2. Mục tiêu bao phủ theo mức rủi ro

Bảng dưới đây là gợi ý để nhóm bắt đầu thảo luận. Mục tiêu cụ thể cần được điều chỉnh theo độ phức tạp, phạm vi, dữ liệu, môi trường và yêu cầu chất lượng của sản phẩm.

| Mức rủi ro | Mục tiêu thiết kế | Mức kiểm tra thường cần |
|---|---|---|
| Rất cao | Bao phủ tất cả kịch bản rủi ro đã nhận diện; kiểm tra đầy đủ quy tắc quan trọng, giá trị biên, đường lỗi, chuyển trạng thái và tác dụng phụ | Test case dương/âm, biên, lỗi tích hợp, retry, đồng thời hoặc khôi phục nếu liên quan; kiểm tra hồi quy trước phát hành |
| Cao | Bao phủ các kịch bản chính và ngoại lệ quan trọng; không bỏ qua điều kiện có thể gây hậu quả lớn | Các lớp tương đương chính, giá trị biên, nhánh quyết định, trạng thái và quyền liên quan |
| Trung bình | Bao phủ luồng chính và các lỗi có khả năng gặp; dùng dữ liệu đại diện cho nhóm ít rủi ro hơn | Phân lớp tương đương, một số giá trị biên và tổ hợp điều kiện đại diện |
| Thấp | Xác minh hành vi cơ bản và tránh hồi quy rõ ràng; có thể lấy mẫu theo mức sử dụng | Smoke test, luồng chính hoặc dữ liệu đại diện; kiểm tra bổ sung khi có thay đổi |

Không hiểu bảng này như tỷ lệ test case cố định cho từng mức. Một rủi ro rất cao có thể chỉ có vài kịch bản nhưng cần kiểm tra sâu từng kịch bản; một chức năng ít rủi ro có thể có nhiều dữ liệu nhưng chỉ cần chọn đại diện. Mục tiêu phải nói rõ điều gì được bao phủ, thay vì chỉ ghi “kiểm thử 100%”.

## 5. Ví dụ xuyên suốt: đặt mục tiêu bao phủ cho nền tảng học trực tuyến

Giả sử một nền tảng học trực tuyến chuẩn bị phát hành các thay đổi liên quan đến thanh toán, ghi danh, tiến độ học tập và cấp chứng chỉ. Nhóm xác định năm rủi ro sau. Điểm số chỉ minh họa cách áp dụng thang 1–5 đã nêu.

| Mã rủi ro | Tình huống lỗi và hậu quả | P | I | R | Mức |
|---|---|---:|---:|---:|---|
| RISK-01 | Callback thanh toán lặp tạo nhiều giao dịch hoặc thu tiền trùng | 3 | 5 | 15 | Rất cao |
| RISK-02 | Hai người cùng giữ chỗ cuối cùng, dẫn đến ghi danh vượt sức chứa | 3 | 5 | 15 | Rất cao |
| RISK-03 | Hệ thống cấp chứng chỉ dù người học chưa đạt điều kiện hoàn thành | 3 | 4 | 12 | Cao |
| RISK-04 | Người học xem được tiến độ hoặc kết quả của tài khoản khác | 2 | 5 | 10 | Cao |
| RISK-05 | Nhãn của một trường thông tin tùy chọn hiển thị lệch | 3 | 1 | 3 | Thấp |

RISK-01 và RISK-02 có cùng điểm nhưng cần các kịch bản kiểm thử khác nhau. RISK-01 tập trung vào tính idempotent và đối soát giao dịch; RISK-02 tập trung vào tính nhất quán khi có yêu cầu đồng thời và sức chứa. Không nên gộp hai rủi ro chỉ vì chúng có cùng mức điểm.

### 5.1. Xác định mục tiêu cho từng rủi ro

| Mã rủi ro | Mục tiêu bao phủ | Ví dụ test case hoặc kiểm tra |
|---|---|---|
| RISK-01 | Bao phủ callback lần đầu, callback lặp, retry sau timeout, kết quả thành công/thất bại và đối soát trạng thái, số tiền, số giao dịch | Cùng mã giao dịch gửi callback nhiều lần; timeout sau khi cổng đã xử lý rồi gửi lại; xác minh chỉ ghi nhận một kết quả chi trả |
| RISK-02 | Bao phủ sức chứa còn 0, 1 và nhiều chỗ; yêu cầu đơn lẻ và đồng thời; lỗi lưu dữ liệu; bảo đảm tổng số ghi danh không vượt giới hạn | Hai tài khoản cùng đăng ký chỗ cuối; một yêu cầu được xác nhận, yêu cầu còn lại nhận kết quả phù hợp; kiểm tra sức chứa cuối cùng |
| RISK-03 | Bao phủ mọi điều kiện cấp chứng chỉ, giá trị biên tiến độ/điểm đánh giá, trạng thái khóa học và chuyển đổi hợp lệ/bị cấm | Hoàn thành thấp hơn ngưỡng, đúng ngưỡng, thiếu bài đánh giá bắt buộc; xác minh chỉ trạng thái đủ điều kiện mới được cấp |
| RISK-04 | Bao phủ vai trò, chủ sở hữu dữ liệu, truy cập đúng quyền và truy cập chéo tài khoản qua các điểm truy cập liên quan | Người học A đọc dữ liệu của A thành công; A truy cập ID của B bị từ chối; kiểm tra API và giao diện |
| RISK-05 | Xác minh trường tùy chọn hiển thị và thao tác cơ bản trên các kích thước màn hình hoặc trình duyệt thuộc phạm vi hỗ trợ | Mở trang, kiểm tra nhãn và khả năng nhập; xác nhận không ảnh hưởng đến thao tác chính |

Mục tiêu cho RISK-01 và RISK-02 bao gồm cả tình huống bình thường lẫn đường lỗi vì hậu quả có thể lớn. Với RISK-04, chỉ kiểm tra giao diện là chưa đủ; cần kiểm tra quyền ở phía máy chủ hoặc API theo hợp đồng. Với RISK-05, kiểm tra đại diện có thể hợp lý nếu thay đổi chỉ ảnh hưởng một trường hiển thị và không làm thay đổi chức năng cốt lõi.

### 5.2. Chuyển mục tiêu thành điều kiện đạt

Một mục tiêu tốt cần có tiêu chí kết luận. Ví dụ:

- **RISK-01:** mọi kịch bản callback lặp và retry trong phạm vi đều có test case; kết quả xác nhận một giao dịch duy nhất cho cùng mã giao dịch, số tiền và trạng thái cuối khớp với hợp đồng; không có giao dịch chi trả trùng.
- **RISK-02:** mọi kịch bản tranh chỗ cuối đã được thực thi trong môi trường hỗ trợ kiểm thử đồng thời; tổng số ghi danh không vượt sức chứa; trạng thái và phản hồi của các yêu cầu nhất quán.
- **RISK-03:** mọi quy tắc điều kiện cấp chứng chỉ đã có test case cho đạt và không đạt; kiểm tra ngưỡng và trạng thái bắt buộc; không cấp chứng chỉ khi thiếu bất kỳ điều kiện bắt buộc nào.
- **RISK-04:** các cặp vai trò - tài nguyên quan trọng đã được kiểm tra; chủ sở hữu truy cập được dữ liệu của mình và không thể truy cập dữ liệu ngoài quyền.
- **RISK-05:** luồng chính vẫn dùng được và trường tùy chọn hiển thị trong các cấu hình giao diện đã chọn.

Các tiêu chí này là ví dụ. Khi áp dụng, phải thay nội dung bằng mã lỗi, trạng thái, ngưỡng, số lượng hoặc điều kiện cụ thể trong hợp đồng của sản phẩm. Không thể tuyên bố “đã đạt” nếu chưa có bằng chứng thực thi tương ứng.

## 6. Kết hợp kỹ thuật thiết kế để đạt mục tiêu

Đánh giá rủi ro cho biết cần kiểm tra điều gì và sâu đến đâu. Các kỹ thuật thiết kế giúp tạo ra tập test case phù hợp.

| Kỹ thuật | Dùng khi | Ví dụ theo rủi ro |
|---|---|---|
| Phân lớp tương đương | Đầu vào có nhóm hành vi tương tự | Nhóm vai trò được phép và không được phép xem dữ liệu |
| Phân tích giá trị biên | Có ngưỡng hoặc giới hạn | Sức chứa còn 0, 1 hoặc đúng bằng số chỗ yêu cầu; tiến độ ngay dưới, tại và trên ngưỡng cấp chứng chỉ |
| Bảng quyết định | Kết quả phụ thuộc nhiều điều kiện | Đủ tiến độ, đạt đánh giá, khóa học còn hiệu lực và điều kiện cấp chứng chỉ |
| Chuyển trạng thái | Đối tượng có vòng đời | Thanh toán Chờ xử lý, Đã xác nhận, Thất bại; ghi danh Chờ xác nhận, Đã ghi danh, Đã hủy |
| Kiểm thử theo rủi ro | Cần ưu tiên nguồn lực và chiều sâu | Tập trung sâu vào giao dịch lặp, tranh chỗ cuối và truy cập chéo tài khoản |

Ví dụ, RISK-03 nên dùng bảng quyết định để liệt kê các điều kiện cấp chứng chỉ và mô hình trạng thái để kiểm tra thời điểm được phép chuyển sang Đã cấp. RISK-02 cần giá trị biên cho sức chứa và kiểm thử đồng thời để xác minh hành vi khi nhiều yêu cầu cạnh tranh. Một kỹ thuật đơn lẻ hiếm khi đủ để bao phủ toàn bộ rủi ro phức tạp.

### 6.1. Chọn chiều sâu dựa trên nguyên nhân và hậu quả

Không cần kiểm tra mọi thứ ở mọi cấp. Hãy chọn cấp kiểm thử nơi có thể tạo bằng chứng tin cậy:

- Kiểm thử thành phần xác minh quy tắc tính toán, kiểm tra dữ liệu và xử lý lỗi cục bộ.
- Kiểm thử API xác minh hợp đồng, xác thực, phân quyền, mã lỗi và tính nhất quán dữ liệu.
- Kiểm thử tích hợp xác minh tương tác giữa dịch vụ, callback, retry, timeout và giao dịch.
- Kiểm thử đầu cuối xác minh hành trình người dùng và kết quả nhìn thấy được.
- Kiểm thử phi chức năng đo hiệu năng, tải, bảo mật, độ sẵn sàng hoặc khả năng truy cập theo tiêu chí đã xác định.

Một test đầu cuối có thể xác minh hành trình, nhưng khó cô lập nguyên nhân khi thất bại. Một test thành phần có thể chạy nhanh và kiểm tra nhiều giá trị, nhưng không chứng minh các dịch vụ tích hợp đúng. Mức rủi ro và bằng chứng cần có sẽ quyết định nên phối hợp các cấp nào.

## 7. Theo dõi mức bao phủ thực tế

Sau khi thiết kế và thực thi, cần so sánh mục tiêu với kết quả thực tế. Có thể dùng ma trận sau:

| Mã rủi ro | Mức rủi ro | Kịch bản cần bao phủ | Test case liên kết | Đã thực thi | Kết quả | Bằng chứng / khoảng trống |
|---|---|---|---|---|---|---|
| RISK-01 | Rất cao | Callback lặp, retry, timeout, đối soát giao dịch | TC-PAY-01 đến TC-PAY-06 | 5/6 | 4 đạt, 1 lỗi, 1 chưa chạy | Liên kết log giao dịch; cần xử lý lỗi và chạy lại |
| RISK-02 | Rất cao | Chỗ cuối, yêu cầu đồng thời, sức chứa sau xử lý | TC-ENR-01 đến TC-ENR-05 | 3/5 | 3 đạt | Chưa có môi trường mô phỏng hai yêu cầu đồng thời |
| RISK-03 | Cao | Điều kiện cấp chứng chỉ và giá trị biên | TC-CERT-01 đến TC-CERT-08 | 8/8 | 8 đạt | Báo cáo test và bản ghi chứng chỉ |
| RISK-04 | Cao | Truy cập đúng quyền và truy cập chéo tài khoản | TC-AUTH-01 đến TC-AUTH-06 | 6/6 | 6 đạt | Bằng chứng API và phản hồi truy cập |
| RISK-05 | Thấp | Hiển thị trường tùy chọn | TC-UI-01 đến TC-UI-02 | 2/2 | 2 đạt | Ảnh chụp và kết quả thao tác |

Bảng trên là ví dụ về cách báo cáo. RISK-01 có 5 trong 6 kịch bản đã chạy, nhưng chưa thể kết luận đạt mục tiêu vì còn một test chưa chạy và một test thất bại. RISK-02 chưa đạt mục tiêu vì thiếu môi trường cho kịch bản đồng thời. RISK-03 và RISK-04 có kết quả thực thi đầy đủ theo ví dụ, nhưng vẫn cần kiểm tra chất lượng dữ liệu và bằng chứng trước khi chấp nhận.

### 7.1. Phân biệt trạng thái bao phủ

Nên tách các trạng thái:

- **Đã thiết kế:** có test case liên kết với rủi ro.
- **Đã sẵn sàng:** có dữ liệu, môi trường và điều kiện để chạy.
- **Đã thực thi:** test case đã được chạy và có kết quả.
- **Đạt:** kết quả thực tế phù hợp với oracle.
- **Không đạt:** có sai khác so với kết quả mong đợi.
- **Bị chặn:** không thể chạy vì phụ thuộc hoặc môi trường.
- **Được miễn có phê duyệt:** có quyết định ghi nhận lý do không thực hiện.

Không tính test case chỉ mới thiết kế là đã thực thi. Không xem test bị chặn là đạt. Nếu test case được miễn, cần ghi người phê duyệt, lý do, phạm vi ảnh hưởng và rủi ro còn lại.

### 7.2. Đo tỷ lệ mà không che khuất rủi ro

Có thể tính tỷ lệ bao phủ theo một phạm vi xác định:

\[
\text{Tỷ lệ bao phủ kịch bản} =
\frac{\text{Số kịch bản đã thực thi}}{\text{Tổng kịch bản trong phạm vi}}
\times 100\%
\]

Tỷ lệ này phản ánh việc đã chạy các kịch bản, không phản ánh số kịch bản đạt. Nên báo cáo riêng tỷ lệ đạt:

\[
\text{Tỷ lệ đạt} =
\frac{\text{Số kịch bản đã thực thi và đạt}}{\text{Số kịch bản đã thực thi}}
\times 100\%
\]

Nếu cần một chỉ số bao phủ có trọng số rủi ro, nhóm có thể gán trọng số cho từng rủi ro theo phương pháp đã thống nhất. Ví dụ:

\[
\text{Bao phủ có trọng số} =
\frac{\sum \text{trọng số của rủi ro đã đạt mục tiêu}}
{\sum \text{trọng số của các rủi ro trong phạm vi}}
\times 100\%
\]

Chỉ số có trọng số hữu ích cho tổng quan nhưng có thể che khuất một rủi ro rất cao chưa được kiểm tra nếu các rủi ro thấp khác đã đạt. Vì vậy, luôn báo cáo riêng các rủi ro rất cao/cao chưa đạt, bị chặn hoặc được miễn. Không dùng một tỷ lệ tổng hợp để tuyên bố toàn bộ sản phẩm an toàn.

## 8. Ưu tiên khi thời gian và nguồn lực hạn chế

Khi không thể thực hiện tất cả test case, nhóm cần đưa ra quyết định có căn cứ. Một thứ tự ưu tiên có thể dựa trên:

1. Rủi ro có hậu quả nghiêm trọng, đặc biệt liên quan đến tiền, dữ liệu, quyền truy cập, an toàn hoặc tuân thủ.
2. Rủi ro có khả năng xảy ra cao do thay đổi lớn, độ phức tạp, lịch sử lỗi hoặc phụ thuộc bên ngoài.
3. Luồng được sử dụng thường xuyên hoặc là điều kiện để các chức năng khác hoạt động.
4. Kịch bản khó phát hiện, khó khôi phục hoặc gây hậu quả lan rộng.
5. Test case có thể phát hiện lỗi sớm với chi phí hợp lý, chẳng hạn kiểm tra thành phần hoặc API trước kiểm thử đầu cuối.

Nếu phải giảm phạm vi, hãy giảm có chủ đích. Giữ lại kiểm tra các rủi ro nghiêm trọng, các biên quan trọng và các hành vi lỗi có hậu quả lớn. Ghi rõ test case bị hoãn, lý do, rủi ro còn lại, người chấp nhận và thời điểm cần xem xét lại.

Không nên loại bỏ một kịch bản rủi ro cao chỉ vì nó khó tự động hóa. Có thể cần kiểm tra thủ công, tạo môi trường riêng, dùng mô phỏng có kiểm soát hoặc bổ sung giám sát vận hành. Nếu chưa thể tạo bằng chứng đáng tin cậy, phải nêu rõ giới hạn đó.

## 9. Rủi ro còn lại và quyết định phát hành

Sau khi kiểm thử, rủi ro không tự động biến mất. Một số test có thể phát hiện lỗi đã được sửa; một số kịch bản không thể thực hiện; một số hậu quả vẫn có khả năng xảy ra dù test đã đạt.

**Rủi ro còn lại (residual risk)** là phần rủi ro vẫn tồn tại sau các biện pháp kiểm soát và kiểm thử. Khi đánh giá rủi ro còn lại, hãy xem:

- Kịch bản nào đã được thực thi và đạt?
- Kịch bản nào thất bại, chưa chạy hoặc bị chặn?
- Có giới hạn nào trong dữ liệu, môi trường, công cụ hoặc phạm vi không?
- Biện pháp giảm thiểu khác có tồn tại không, ví dụ đối soát, giới hạn giao dịch, giám sát hoặc quy trình hỗ trợ?
- Ai có thẩm quyền chấp nhận rủi ro và trong điều kiện nào?

Việc chấp nhận rủi ro cần được ghi nhận bởi người có thẩm quyền theo quy trình dự án. Người thiết kế kiểm thử cung cấp bằng chứng và giải thích khoảng trống; không tự coi một rủi ro nghiêm trọng là chấp nhận được chỉ vì lịch phát hành đã gần.

Một quyết định phát hành có thể yêu cầu mọi rủi ro rất cao đạt mục tiêu, mọi lỗi nghiêm trọng được xử lý, và các rủi ro còn lại có người chịu trách nhiệm chấp nhận. Tiêu chí cụ thể phải được xác định trong kế hoạch chất lượng hoặc quy trình phát hành của dự án.

## 10. Cập nhật mục tiêu khi sản phẩm thay đổi

Mức rủi ro và mục tiêu bao phủ không cố định trong suốt dự án. Cần xem xét lại khi:

- Yêu cầu, quy tắc nghiệp vụ hoặc ngưỡng thay đổi.
- Thành phần tích hợp, nhà cung cấp hoặc giao thức thay đổi.
- Phát hiện lỗi mới hoặc lỗi cũ tái diễn.
- Số lượng người dùng, lưu lượng hoặc loại dữ liệu thay đổi.
- Phạm vi quyền truy cập hoặc chính sách bảo mật thay đổi.
- Môi trường kiểm thử hoặc cấu hình triển khai thay đổi.
- Có sự cố thực tế, phản hồi người dùng hoặc yêu cầu tuân thủ mới.

Khi cập nhật, hãy đánh giá lại khả năng xảy ra và mức ảnh hưởng, xác định test case bị tác động, bổ sung kịch bản mới và điều chỉnh mục tiêu. Một thay đổi ở xử lý callback có thể ảnh hưởng cả thanh toán, ghi danh và báo cáo doanh thu. Vì vậy, truy vết theo rủi ro cần được kết hợp với phân tích tác động giữa các thành phần.

## 11. Danh sách rà soát trước khi chốt mức bao phủ mục tiêu

- [ ] Rủi ro được mô tả thành tình huống, nguyên nhân và hậu quả cụ thể.
- [ ] Đã phân biệt rủi ro sản phẩm và rủi ro dự án kiểm thử.
- [ ] Tiêu chí chấm khả năng xảy ra và mức ảnh hưởng đã được thống nhất.
- [ ] Các rủi ro nghiêm trọng có quy tắc nâng ưu tiên khi cần.
- [ ] Mỗi rủi ro quan trọng có mục tiêu bao phủ và test case liên kết.
- [ ] Mục tiêu nêu rõ kịch bản, nhánh, biên, trạng thái, quyền hoặc tích hợp cần kiểm tra.
- [ ] Oracle và bằng chứng đạt được đã xác định.
- [ ] Độ bao phủ thiết kế được phân biệt với thực thi và kết quả đạt.
- [ ] Test bị chặn, không đạt hoặc được miễn đều có lý do và chủ sở hữu.
- [ ] Rủi ro còn lại và quyết định chấp nhận được ghi nhận đúng thẩm quyền.
- [ ] Mục tiêu được xem xét lại khi yêu cầu, dữ liệu hoặc môi trường thay đổi.

## Kết luận

Xác định mức bao phủ mục tiêu theo rủi ro giúp nhóm phân bổ công sức kiểm thử vào những hành vi có thể gây hậu quả lớn nhất. Bằng cách mô tả rủi ro cụ thể, đánh giá khả năng xảy ra và mức ảnh hưởng, chọn các chiều bao phủ phù hợp và đặt tiêu chí đạt có thể kiểm chứng, nhóm tạo được kế hoạch kiểm thử có căn cứ. Việc theo dõi riêng test đã thiết kế, đã thực thi, đạt, thất bại và bị chặn giúp người ra quyết định hiểu chính xác phần nào đã được kiểm tra và rủi ro nào vẫn còn.

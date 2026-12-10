# Nhận diện bùng nổ tổ hợp khi có nhiều yếu tố

## Mục tiêu học tập

Sau bài học, bạn có thể nhận diện các tham số ảnh hưởng đến hành vi hệ thống; ước lượng số tổ hợp khi nhiều tham số cùng thay đổi; giải thích vì sao kiểm thử toàn bộ tổ hợp có thể quá tốn kém; lựa chọn giữa kiểm thử toàn bộ, pairwise và kiểm thử t-way; áp dụng ràng buộc và ưu tiên rủi ro để giảm số ca có căn cứ; đồng thời xác minh độ bao phủ tổ hợp và truy vết từng ca tới yêu cầu.

## 1. Bùng nổ tổ hợp là gì?

Một chức năng thường chịu ảnh hưởng của nhiều yếu tố đầu vào và điều kiện môi trường. Chẳng hạn, kết quả đăng nhập có thể phụ thuộc vào trình duyệt, loại tài khoản, trạng thái tài khoản, phương thức xác thực, cấu hình bảo mật và chất lượng kết nối. Mỗi yếu tố có nhiều giá trị; khi kết hợp chúng, số trường hợp tăng rất nhanh.

**Bùng nổ tổ hợp (combinatorial explosion)** là hiện tượng số tổ hợp có thể có tăng mạnh khi số tham số hoặc số giá trị của từng tham số tăng. Nếu kiểm thử mọi tổ hợp, nhóm có thể cần quá nhiều test case, dữ liệu, môi trường và thời gian thực thi.

Ví dụ, một màn hình có năm tham số:

- Trình duyệt: Chrome, Firefox, Safari.
- Vai trò: Admin, Editor, Viewer, Guest.
- Trạng thái tài khoản: Active, Locked, Pending.
- Mạng: Stable, Slow.
- Ngôn ngữ: Vietnamese, English, Japanese.

Nếu mọi giá trị đều có thể kết hợp, số tổ hợp là:

\[
3 \times 4 \times 3 \times 2 \times 3 = 216
\]

Chỉ năm tham số đã tạo ra 216 cấu hình. Nếu thêm thiết bị, hệ điều hành, phương thức đăng nhập hoặc cấu hình bảo mật, số tổ hợp sẽ còn tăng.

Kiểm thử toàn bộ tổ hợp có thể phù hợp với hệ thống nhỏ, số tham số ít hoặc chức năng có hậu quả rất cao. Với nhiều yếu tố, nhóm thường cần chiến lược chọn tập hợp có độ bao phủ rõ ràng, tập trung vào tương tác có khả năng gây lỗi và giữ lại những ca bắt buộc theo yêu cầu.

## 2. Tham số, giá trị và tổ hợp

Trước khi chọn chiến lược giảm số ca, cần xác định đúng những gì đang được kết hợp.

- **Tham số (parameter/factor):** một yếu tố có thể thay đổi và có khả năng ảnh hưởng đến kết quả kiểm thử.
- **Giá trị tham số (parameter value/level):** một lựa chọn cụ thể của tham số.
- **Tổ hợp (combination):** tập giá trị được chọn đồng thời cho nhiều tham số trong một cấu hình kiểm thử.
- **Ca kiểm thử (test case):** tổ hợp cùng tiền điều kiện, hành động, kết quả mong đợi, dữ liệu và bằng chứng cần thu thập.

Ví dụ:

| Tham số | Giá trị |
|---|---|
| Trình duyệt | Chrome, Firefox |
| Vai trò | Admin, User |
| Kết nối | Stable, Slow |

Một tổ hợp có thể là Chrome + Admin + Stable. Tổ hợp này mới chỉ mô tả cấu hình; để trở thành test case, cần xác định hành động cần thực hiện, dữ liệu tài khoản, kết quả mong đợi và cách quan sát kết quả.

Không phải mọi biến trong hệ thống đều cần trở thành tham số. Hãy chọn những yếu tố có thể làm thay đổi hành vi hoặc tạo rủi ro cần kiểm tra. Các giá trị không liên quan đến mục tiêu có thể được cố định trong tiền điều kiện.

## 3. Tính số tổ hợp và hiểu chi phí kiểm thử

Nếu có \(n\) tham số và tham số thứ \(i\) có \(v_i\) giá trị, số tổ hợp toàn phần là:

\[
N = \prod_{i=1}^{n} v_i
\]

Nếu tất cả tham số đều có cùng \(v\) giá trị, công thức là:

\[
N = v^n
\]

Ví dụ, sáu tham số nhị phân tạo ra \(2^6 = 64\) tổ hợp. Nếu mỗi tham số có ba giá trị, sáu tham số tạo ra \(3^6 = 729\) tổ hợp.

| Số tham số | 2 giá trị mỗi tham số | 3 giá trị mỗi tham số | 4 giá trị mỗi tham số |
|---:|---:|---:|---:|
| 2 | 4 | 9 | 16 |
| 3 | 8 | 27 | 64 |
| 4 | 16 | 81 | 256 |
| 5 | 32 | 243 | 1.024 |
| 6 | 64 | 729 | 4.096 |

Bảng này giả định mọi tổ hợp đều có thể xảy ra. Trong hệ thống thực tế, một số tổ hợp có thể bị loại bởi quy tắc nghiệp vụ hoặc giới hạn kỹ thuật. Khi đó, số tổ hợp hợp lệ nhỏ hơn tích toàn phần.

### 3.1. Số tổ hợp không phải toàn bộ chi phí

Một tổ hợp có thể yêu cầu chuẩn bị dữ liệu hoặc môi trường riêng. Ví dụ, đổi vai trò có thể cần tạo tài khoản và gán quyền; đổi ngôn ngữ cần cấu hình locale; đổi trình duyệt cần môi trường tương thích; trạng thái Locked có thể cần thao tác quản trị.

Khi ước lượng, hãy cân nhắc:

- Thời gian tạo và khôi phục dữ liệu.
- Số môi trường hoặc thiết bị cần có.
- Thời gian thực thi và thu thập bằng chứng.
- Khả năng chạy song song.
- Chi phí kiểm tra kết quả ở các hệ thống phụ thuộc.
- Rủi ro khi bỏ qua một tương tác quan trọng.

Một bộ ca nhỏ hơn vẫn có thể tốn kém nếu mỗi ca cần môi trường hiếm hoặc thiết lập phức tạp. Ngược lại, nhiều tổ hợp có thể chạy nhanh nếu dữ liệu và môi trường được tự động hóa.

## 4. Vì sao tương tác giữa tham số quan trọng?

Lỗi có thể xuất hiện khi một tham số được kết hợp với tham số khác. Một vai trò có thể hoạt động đúng trên Chrome nhưng sai trên Firefox; một phương thức xác thực có thể thất bại khi mạng chậm; một ngôn ngữ có thể làm vỡ bố cục trên màn hình nhỏ.

Kiểm tra từng tham số riêng lẻ không bảo đảm đã kiểm tra tương tác giữa chúng. Ví dụ, dùng Chrome + Admin + Stable làm cấu hình cơ sở, sau đó chỉ thay từng tham số:

- Chrome + Admin + Stable (cấu hình cơ sở).
- Firefox + Admin + Stable (chỉ đổi trình duyệt).
- Chrome + User + Stable (chỉ đổi vai trò).
- Chrome + Admin + Slow (chỉ đổi kết nối).

Bộ ca này kiểm tra từng thay đổi riêng, nhưng không kiểm tra các thay đổi đồng thời như Firefox + User + Stable hoặc Firefox + Admin + Slow. Một lỗi chỉ xuất hiện khi nhiều giá trị thay đổi cùng lúc có thể bị bỏ sót.

Một số lỗi do tương tác giữa hai yếu tố; một số khác chỉ xuất hiện khi ba hoặc nhiều yếu tố cùng kết hợp. Vì vậy, chiến lược kiểm thử cần trả lời rõ mức tương tác nào được bao phủ và vì sao mức đó phù hợp với rủi ro.

### 4.1. Các loại tương tác thường gặp

- **Tương tác hai tham số:** vai trò và quyền truy cập; trình duyệt và phiên bản giao diện; phương thức thanh toán và loại tiền tệ.
- **Tương tác ba tham số:** vai trò, trạng thái tài khoản và loại tài nguyên; trình duyệt, độ phân giải và ngôn ngữ.
- **Tương tác nhiều tham số:** cấu hình bảo mật, thiết bị, phương thức xác thực, trạng thái tài khoản và mạng cùng ảnh hưởng đến một luồng nhạy cảm.

Không nên mặc định mọi lỗi đều do hai tham số. Pairwise là một mức bao phủ hữu ích, nhưng cần tăng độ mạnh khi có căn cứ rủi ro hoặc lịch sử lỗi tương tác nhiều chiều.

## 5. Các chiến lược xử lý bùng nổ tổ hợp

Có nhiều cách chọn tập hợp kiểm thử. Mỗi cách phù hợp với mục tiêu và mức rủi ro khác nhau.

| Chiến lược | Cách chọn | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Toàn bộ tổ hợp (full factorial) | Kiểm tra mọi tổ hợp hợp lệ. | Bao phủ đầy đủ các tổ hợp trong miền đã mô hình hóa. | Chi phí tăng rất nhanh. |
| Mỗi lần một yếu tố (one-factor-at-a-time) | Thay đổi từng tham số, giữ các yếu tố khác cố định. | Dễ thiết kế và phân tích tác động riêng. | Bỏ sót nhiều lỗi do tương tác. |
| Pairwise / 2-way | Bảo đảm mọi cặp giá trị của mọi cặp tham số đều xuất hiện ít nhất một lần. | Giảm đáng kể số ca và có mục tiêu bao phủ rõ. | Không bảo đảm phát hiện lỗi chỉ xuất hiện ở tương tác ba yếu tố trở lên. |
| t-way | Bảo đảm mọi tổ hợp giá trị của mọi nhóm gồm t tham số đều được bao phủ. | Có thể tăng độ bao phủ tương tác theo rủi ro. | Số ca thường tăng theo t và số giá trị; vẫn phụ thuộc mô hình và ràng buộc. |
| Theo rủi ro | Ưu tiên tổ hợp có xác suất lỗi hoặc hậu quả cao. | Tập trung nguồn lực vào hành vi quan trọng. | Cần căn cứ rủi ro; không tự tạo ra bảo đảm bao phủ tổ hợp. |
| Ngẫu nhiên | Chọn tổ hợp ngẫu nhiên từ miền hợp lệ. | Dễ bổ sung biến thể và tìm lỗi bất ngờ. | Không bảo đảm một cặp hoặc tổ hợp cụ thể đã được kiểm tra. |

Các chiến lược có thể kết hợp. Ví dụ, nhóm có thể dùng pairwise cho các cấu hình thông thường, kiểm thử t-way cho vùng thanh toán có rủi ro cao, thêm ca biên bắt buộc và chạy ngẫu nhiên có seed để mở rộng khám phá.

### 5.1. Kiểm thử toàn bộ tổ hợp

Dùng khi:

- Số tham số và giá trị ít.
- Hậu quả bỏ sót rất lớn.
- Tổ hợp có thể gây sai lệch tiền, quyền hoặc dữ liệu quan trọng.
- Quy định hoặc hợp đồng yêu cầu kiểm tra toàn bộ.
- Hệ thống có thể tự động hóa và thực thi đủ nhanh.

Nếu miền tổ hợp lớn, hãy cân nhắc kiểm thử toàn bộ ở một phạm vi hẹp có rủi ro cao, thay vì mặc định cần kiểm tra toàn bộ mọi tham số của toàn hệ thống.

### 5.2. One-factor-at-a-time

Phương pháp này lấy một cấu hình cơ sở rồi thay đổi từng yếu tố. Ví dụ, giữ trình duyệt Chrome, vai trò Admin và mạng Stable; lần lượt thay đổi ngôn ngữ. Sau đó, giữ các yếu tố khác và đổi vai trò.

Cách này giúp xác định tác động riêng của một tham số và có ích trong phân tích nguyên nhân. Tuy nhiên, nó không bảo đảm kiểm tra các cặp giá trị giữa những tham số khác nhau. Vì vậy, không nên dùng riêng phương pháp này khi mục tiêu là phát hiện lỗi tương tác.

### 5.3. Pairwise (2-way)

Pairwise yêu cầu mọi cặp giá trị của mỗi cặp tham số đều xuất hiện trong ít nhất một test case. Ví dụ, với trình duyệt, vai trò và kết nối, cần bao phủ:

- Mọi cặp Trình duyệt–Vai trò.
- Mọi cặp Trình duyệt–Kết nối.
- Mọi cặp Vai trò–Kết nối.

Một bộ pairwise có thể ít ca hơn rất nhiều so với toàn bộ tổ hợp. Nó không có nghĩa là chỉ kiểm tra từng cặp riêng biệt hoặc chỉ có hai tham số trong mỗi test case. Mỗi test case vẫn có thể chứa giá trị của tất cả tham số; mục tiêu là các cặp giá trị giữa mọi cặp tham số được bao phủ trên toàn bộ bộ ca.

### 5.4. Kiểm thử t-way

t-way mở rộng pairwise. Với t = 2, đây là pairwise; với t = 3, mọi bộ ba tham số và mọi tổ hợp giá trị hợp lệ của chúng phải xuất hiện ít nhất một lần.

Chọn t dựa trên:

- Lịch sử lỗi và mức độ tương tác đã quan sát.
- Mức độ phụ thuộc giữa các tham số.
- Hậu quả khi hành vi sai.
- Độ phức tạp của logic và cấu hình.
- Khả năng chuẩn bị dữ liệu, môi trường và thời gian thực thi.

Tăng t thường làm tăng số ca. Không cần áp dụng cùng một mức t cho mọi chức năng. Có thể chọn t = 2 cho giao diện ít rủi ro, t = 3 cho luồng có nhiều điều kiện tương tác, và kiểm thử toàn bộ hoặc kiểm thử chuyên biệt cho một số quy tắc nhạy cảm.

## 6. Ví dụ pairwise: trình duyệt, vai trò và kết nối

Giả sử một chức năng quản lý tài khoản có ba tham số độc lập:

| Tham số | Các giá trị |
|---|---|
| Trình duyệt | Chrome, Firefox |
| Vai trò | Admin, User |
| Kết nối | Stable, Slow |

Kiểm thử toàn bộ cần:

\[
2 \times 2 \times 2 = 8 \text{ tổ hợp}
\]

Bộ pairwise sau dùng bốn test case:

| Test case | Trình duyệt | Vai trò | Kết nối |
|---|---|---|---|
| TC-PC-01 | Chrome | Admin | Stable |
| TC-PC-02 | Chrome | User | Slow |
| TC-PC-03 | Firefox | Admin | Slow |
| TC-PC-04 | Firefox | User | Stable |

### 6.1. Xác minh các cặp đã được bao phủ

| Cặp tham số | Các cặp giá trị cần có | Test case cung cấp |
|---|---|---|
| Trình duyệt–Vai trò | Chrome–Admin; Chrome–User; Firefox–Admin; Firefox–User | TC-PC-01; TC-PC-02; TC-PC-03; TC-PC-04 |
| Trình duyệt–Kết nối | Chrome–Stable; Chrome–Slow; Firefox–Slow; Firefox–Stable | TC-PC-01; TC-PC-02; TC-PC-03; TC-PC-04 |
| Vai trò–Kết nối | Admin–Stable; Admin–Slow; User–Slow; User–Stable | TC-PC-01; TC-PC-03; TC-PC-02; TC-PC-04 |

Mọi cặp giá trị của ba cặp tham số đều xuất hiện. Do đó, bộ bốn ca đạt pairwise cho mô hình ba tham số này.

### 6.2. Điều pairwise chưa bảo đảm

Bộ bốn ca trên không bao phủ mọi tổ hợp ba chiều. Chẳng hạn, Firefox + Admin + Stable không xuất hiện. Nếu một lỗi chỉ xảy ra khi đúng cả ba giá trị này cùng xuất hiện, bộ pairwise có thể bỏ sót.

Đây là lý do phải chọn độ mạnh kiểm thử theo rủi ro. Pairwise cung cấp bằng chứng rằng mọi cặp đã được kiểm tra trong phạm vi mô hình; nó không chứng minh mọi tương tác ba chiều hoặc mọi lỗi có thể có đều đã được phát hiện.

### 6.3. Từ tổ hợp sang test case thực thi

Tổ hợp TC-PC-03 mới chỉ nêu Firefox + Admin + Slow. Để thực thi, cần bổ sung:

- **Mục tiêu:** xác minh Admin truy cập chức năng quản lý tài khoản trên Firefox khi mạng chậm.
- **Tiền điều kiện:** tài khoản Admin đang hoạt động; chức năng được bật; môi trường Firefox và mô phỏng mạng Slow đã sẵn sàng.
- **Dữ liệu:** một tài khoản thử nghiệm và tập dữ liệu quản lý đã xác định.
- **Hành động:** đăng nhập, mở chức năng, thực hiện thao tác được chọn trong phạm vi kiểm thử.
- **Kết quả mong đợi:** quyền Admin được áp dụng đúng; nội dung tải và thao tác phản hồi theo giới hạn hiệu năng đã xác nhận; không mất hoặc nhân đôi dữ liệu.
- **Bằng chứng:** phiên bản trình duyệt, cấu hình mạng, tài khoản/role, phản hồi, log và trạng thái dữ liệu.

Nếu mục tiêu là kiểm tra tải trang, cần có ngưỡng thời gian cụ thể từ yêu cầu hiệu năng. Không tự đặt một ngưỡng rồi coi đó là tiêu chí chính thức.

## 7. Xác định tham số đúng trước khi tạo tổ hợp

Chất lượng của bộ pairwise hoặc t-way phụ thuộc trực tiếp vào mô hình tham số. Nếu bỏ sót một yếu tố quan trọng, công cụ có thể tạo ra bộ ca hoàn hảo theo mô hình nhưng vẫn không kiểm tra hành vi cần thiết.

### 7.1. Bắt đầu từ hành vi và quy tắc

Đọc yêu cầu, quy tắc nghiệp vụ, API contract và các lỗi đã biết. Hỏi:

- Yếu tố nào làm thay đổi kết quả?
- Điều kiện nào làm thay đổi quyền, trạng thái hoặc dữ liệu?
- Cấu hình môi trường nào có thể làm thay đổi hành vi?
- Những tương tác nào đã từng gây lỗi?
- Hệ thống có xử lý khác nhau theo loại người dùng, dữ liệu hoặc trạng thái không?

Không tạo tham số chỉ vì một biến tồn tại trong cấu hình. Phải có lý do kiểm thử cho từng tham số.

### 7.2. Chọn giá trị đại diện có căn cứ

Mỗi tham số có thể có rất nhiều giá trị. Dùng phân lớp tương đương để nhóm các giá trị có hành vi giống nhau, sau đó chọn giá trị đại diện. Bổ sung giá trị biên nếu tham số có giới hạn.

Ví dụ, thay vì dùng hàng trăm độ dài chuỗi khác nhau, có thể mô hình hóa các lớp:

- Rỗng hoặc thiếu.
- Ngắn hơn giới hạn tối thiểu.
- Trong phạm vi hợp lệ.
- Đúng giới hạn tối đa.
- Vượt giới hạn tối đa.
- Chứa ký tự không được phép.

Nếu các lớp có hành vi khác nhau, giữ chúng thành giá trị tham số riêng. Không gộp các giá trị chỉ vì chúng cùng kiểu dữ liệu.

### 7.3. Không nhầm tham số với dữ liệu ngẫu nhiên

Một tham số phải có ý nghĩa đối với mục tiêu. Nếu thay đổi một trường dữ liệu không làm thay đổi hành vi đang kiểm tra, trường đó có thể được cố định trong test fixture. Tuy nhiên, nếu trường đó tương tác với một điều kiện khác, cần cân nhắc giữ nó trong mô hình.

Ví dụ, màu giao diện có thể không liên quan tới việc tính phí giao hàng; nhưng khu vực nhận hàng và phương thức giao có thể tương tác trực tiếp. Chọn tham số theo mục tiêu kiểm thử giúp mô hình vừa đủ và dễ giải thích.

### 7.4. Cân nhắc trạng thái và lịch sử

Một số hành vi phụ thuộc vào trạng thái trước đó hoặc chuỗi sự kiện, chẳng hạn tài khoản vừa đổi mật khẩu, đơn đã thanh toán một phần hoặc mã ưu đãi đã được dùng. Không thể biểu diễn đầy đủ lịch sử bằng một giá trị tham số đơn giản nếu thứ tự sự kiện ảnh hưởng kết quả.

Trong trường hợp đó, kết hợp kiểm thử tổ hợp với kiểm thử chuyển trạng thái hoặc kịch bản nghiệp vụ. Ghi rõ trạng thái ban đầu và cách tạo trạng thái đó.

## 8. Ràng buộc giữa các tham số

Không phải mọi tổ hợp đều hợp lệ. Ví dụ:

- Phương thức COD chỉ được hỗ trợ ở một số khu vực.
- Trình duyệt cũ không hỗ trợ một tính năng bảo mật.
- Tài khoản Guest không thể chọn thao tác chỉ dành cho Admin.
- Một loại thiết bị không có camera nên không thể chọn quét mã QR.
- Trạng thái CLOSED không thể đồng thời là trạng thái ACTIVE.

Các điều kiện như vậy được gọi là **ràng buộc (constraints)**. Khi tạo bộ tổ hợp, cần mô tả ràng buộc để loại những cấu hình không thể xảy ra hoặc không có ý nghĩa.

### 8.1. Ghi ràng buộc rõ ràng

Một ràng buộc nên có:

- Các tham số liên quan.
- Điều kiện đúng/sai hoặc biểu thức xác định.
- Lý do nghiệp vụ hoặc kỹ thuật.
- Nguồn xác nhận.
- Cách xử lý khi tổ hợp vi phạm.

Ví dụ: nếu phương thức nhận là Pickup, trường địa chỉ giao tận nơi không bắt buộc; nếu phương thức là HomeDelivery, địa chỉ hợp lệ là bắt buộc. Ràng buộc này cho biết dữ liệu cần chuẩn bị theo từng phương thức.

### 8.2. Phân biệt tổ hợp bất khả thi và tổ hợp chưa được hỗ trợ

- **Bất khả thi:** không thể xảy ra theo quy tắc hoặc kiến trúc đã xác nhận.
- **Chưa được hỗ trợ:** người dùng có thể tạo yêu cầu nhưng hệ thống phải từ chối theo chính sách.
- **Chưa rõ:** tài liệu chưa xác định tổ hợp đó có hợp lệ hay không.

Ba trường hợp không được xử lý giống nhau. Tổ hợp chưa được hỗ trợ có thể chính là đầu vào cần kiểm thử để xác minh thông báo từ chối. Tổ hợp chưa rõ cần được làm rõ trước khi chốt expected result.

### 8.3. Ràng buộc có thể làm giảm số cặp cần kiểm tra

Khi một cặp giá trị không thể mở rộng thành bất kỳ cấu hình đầy đủ nào thỏa mãn mọi ràng buộc, không thể yêu cầu bộ pairwise thực thi cặp đó như một cấu hình hợp lệ. Hãy đánh dấu cặp bị loại cùng lý do. Công cụ sinh bộ kiểm thử cần hiểu ràng buộc để không tạo dữ liệu vô nghĩa. Một cặp có vẻ hợp lệ khi nhìn riêng vẫn có thể không khả thi khi xét thêm tham số thứ ba.

Sau khi tạo bộ ca, hãy kiểm tra rằng mọi cặp hợp lệ trong mô hình đều được bao phủ. Không tính cặp bất khả thi vào mẫu số độ bao phủ mà không giải thích, vì điều đó làm tỷ lệ bao phủ sai lệch.

## 9. Quy trình thiết kế bộ kiểm thử tổ hợp

### Bước 1: Xác định mục tiêu kiểm thử

Nêu hành vi cần xác minh và ranh giới hệ thống. Ví dụ: xác minh quyền truy cập chức năng quản lý theo vai trò, trạng thái tài khoản và loại thiết bị.

### Bước 2: Lập danh sách tham số

Liệt kê các yếu tố ảnh hưởng, loại bỏ biến không liên quan và ghi lý do chọn từng tham số. Phân biệt tham số nghiệp vụ, dữ liệu, môi trường và trạng thái.

### Bước 3: Xác định miền giá trị

Với mỗi tham số, xác định các giá trị đại diện bằng quy tắc nghiệp vụ, phân lớp tương đương và giá trị biên. Ghi rõ đơn vị, định dạng và trạng thái.

### Bước 4: Xác định ràng buộc

Mô tả tổ hợp không thể xảy ra, không được hỗ trợ hoặc cần điều kiện bổ sung. Xác nhận các ràng buộc với chủ sở hữu nghiệp vụ hoặc kỹ thuật.

### Bước 5: Ước lượng kích thước toàn phần

Tính tích số giá trị của các tham số để thấy chi phí nếu kiểm tra toàn bộ. Dùng con số này làm cơ sở so sánh các chiến lược.

### Bước 6: Chọn mức bao phủ

Chọn full factorial, pairwise, t-way hoặc chiến lược kết hợp dựa trên rủi ro, mục tiêu bao phủ, lịch sử lỗi và chi phí. Ghi rõ vì sao chọn mức đó.

### Bước 7: Sinh hoặc xây dựng tập tổ hợp

Dùng công cụ tạo covering array nếu phù hợp, hoặc thiết kế thủ công cho mô hình nhỏ. Giữ lại seed, phiên bản công cụ, cấu hình và ràng buộc để có thể tái tạo kết quả.

### Bước 8: Xác minh độ bao phủ

Đối chiếu bộ ca với tất cả cặp hoặc nhóm t tham số hợp lệ. Kiểm tra tổ hợp trùng lặp, tổ hợp vi phạm ràng buộc và giá trị bị bỏ sót.

### Bước 9: Bổ sung ca bắt buộc

Thêm các ca riêng cho:

- Giá trị biên và lớp tương đương quan trọng.
- Quy tắc nghiệp vụ bắt buộc.
- Tương tác ba chiều hoặc nhiều chiều có rủi ro cao.
- Lỗi từng xảy ra.
- Trạng thái chuyển tiếp và thao tác lặp.
- Các trường hợp cần kiểm tra toàn bộ theo quy định.

Không bỏ ca bắt buộc chỉ vì pairwise đã bao phủ các cặp liên quan.

### Bước 10: Chuyển tổ hợp thành test case và thực thi

Bổ sung tiền điều kiện, fixture, bước thực hiện, expected result, bằng chứng, cleanup và liên kết truy vết. Chạy theo thứ tự phù hợp, cô lập dữ liệu và ghi nhận môi trường.

### Bước 11: Đánh giá kết quả và cập nhật mô hình

Khi có lỗi hoặc yêu cầu thay đổi, cập nhật tham số, giá trị, ràng buộc và mức bao phủ. Nếu một lỗi chỉ xuất hiện với một tổ hợp ba chiều, xem xét tăng t cho nhóm tham số liên quan hoặc thêm ca hồi quy cụ thể.

## 10. Tối ưu tập hợp kiểm thử mà vẫn giữ độ bao phủ

Giảm số ca không có nghĩa là bỏ ngẫu nhiên những trường hợp ít gặp. Cần có chiến lược và bằng chứng rằng các tương tác mục tiêu vẫn được bao phủ.

### 10.1. Dùng covering array

**Covering array** là cách biểu diễn tập hợp các ca sao cho mọi tổ hợp giá trị của từng nhóm t tham số đều xuất hiện ít nhất một lần, theo miền giá trị và ràng buộc đã xác định. Pairwise là covering array với t = 2.

Công cụ có thể sinh tập ca nhỏ hơn full factorial. Tuy nhiên, kết quả phụ thuộc vào số tham số, số giá trị, độ mạnh t và ràng buộc. Không có một số lượng ca cố định áp dụng cho mọi mô hình.

### 10.2. Dùng orthogonal array khi phù hợp

**Orthogonal array** là cấu trúc thiết kế có tính cân bằng và phân bố tổ hợp theo các quy tắc toán học. Nó có thể hữu ích khi các tham số có số mức phù hợp với cấu trúc của mảng.

Không phải mô hình nào cũng khớp một orthogonal array chuẩn. Khi số giá trị không đồng đều hoặc có ràng buộc phức tạp, covering array tổng quát thường linh hoạt hơn.

### 10.3. Giảm miền giá trị trước khi sinh tổ hợp

Có thể giảm số giá trị bằng cách:

- Gộp các giá trị thuộc cùng lớp tương đương khi chúng có cùng hành vi.
- Chọn đại diện cho các nhóm cấu hình tương tự.
- Cố định tham số không liên quan tới mục tiêu.
- Tách các trạng thái có hành vi khác nhau thành các giá trị riêng.
- Giữ các giá trị biên hoặc giá trị đặc biệt cần kiểm tra riêng.

Việc giảm miền giá trị cần được giải thích bằng quy tắc, không chỉ vì muốn bộ ca ngắn hơn.

### 10.4. Nhóm tham số theo quan hệ nghiệp vụ

Một số tham số chỉ có ý nghĩa khi đi cùng nhau. Có thể tổ chức chúng thành nhóm để dễ quản lý dữ liệu và ràng buộc. Tuy nhiên, nếu sinh pairwise riêng cho từng nhóm, các cặp giữa hai nhóm có thể không được bao phủ. Chỉ tách nhóm khi đã xác định rõ các tương tác xuyên nhóm không cần thiết hoặc đã được kiểm tra bằng chiến lược khác.

### 10.5. Kết hợp pairwise với kiểm thử theo rủi ro

Một chiến lược thực tế có thể gồm:

- Pairwise cho các tham số cấu hình phổ biến.
- T-way cao hơn cho tham số có phụ thuộc hoặc lịch sử lỗi.
- Full factorial cho một tập nhỏ tham số nhạy cảm.
- Ca riêng cho giá trị biên, phân quyền, tiền và dữ liệu quan trọng.
- Kiểm thử ngẫu nhiên có seed để khám phá thêm tổ hợp.

Ghi rõ phần nào được bao phủ bởi từng chiến lược. Tránh cộng số ca của nhiều bộ mà không kiểm tra chúng có bao phủ cùng một miền và cùng mục tiêu hay không.

## 11. Đánh giá và báo cáo độ bao phủ

Một bộ kiểm thử tổ hợp cần báo cáo mức bao phủ cụ thể, không chỉ tổng số test case.

Có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tổng số tổ hợp lý thuyết | Tích số giá trị trước khi xét ràng buộc. |
| Tổ hợp hợp lệ | Các tổ hợp có thể xảy ra trong phạm vi mô hình. |
| Tổ hợp bất khả thi | Các tổ hợp bị loại kèm căn cứ. |
| Số test case được sinh | Kích thước tập hợp sau khi chọn chiến lược. |
| Cặp giá trị cần bao phủ | Mọi cặp hợp lệ của từng cặp tham số. |
| Cặp đã bao phủ | Các cặp thực sự xuất hiện trong bộ test. |
| Nhóm t-way cần bao phủ | Các tổ hợp giá trị hợp lệ của mọi nhóm t tham số. |
| Nhóm t-way đã bao phủ | Các tổ hợp thực sự có mặt trong bộ test. |
| Ca bổ sung theo rủi ro | Các ca ngoài covering array, cùng lý do. |
| Ca thực thi đạt/không đạt/bị chặn | Kết quả thực tế của lần chạy. |

Với pairwise, có thể tính:

\[
\text{Pairwise coverage} =
\frac{\text{Số cặp giá trị hợp lệ đã bao phủ}}
{\text{Tổng số cặp giá trị hợp lệ cần bao phủ}}
\times 100\%
\]

Mẫu số cần tính theo các cặp tham số và giá trị hợp lệ trong mô hình sau khi áp dụng ràng buộc. Nếu có cặp bị loại, báo rõ lý do. Không gộp “không thể xảy ra”, “chưa kiểm thử” và “đã kiểm thử” thành cùng một trạng thái.

Báo cáo nên ghi cả mô hình tham số, phiên bản, ràng buộc, mức t, công cụ hoặc phương pháp sinh, và những ca bổ sung. Một tỷ lệ 100% pairwise chỉ chứng minh các cặp hợp lệ trong mô hình đã được bao phủ; nó không chứng minh toàn bộ hành vi hệ thống không còn lỗi.

## 12. Những lỗi thường gặp

- **Chỉ kiểm tra từng tham số riêng:** không phát hiện lỗi do tương tác. Hãy xác định mức bao phủ cặp hoặc t-way phù hợp.
- **Dùng pairwise như bảo đảm tuyệt đối:** lỗi ba chiều hoặc nhiều chiều có thể bị bỏ sót. Hãy tăng t hoặc thêm ca rủi ro khi cần.
- **Mô hình hóa thiếu tham số:** bộ sinh bao phủ đúng mô hình nhưng bỏ qua yếu tố quan trọng. Hãy rà soát tham số từ yêu cầu, kiến trúc, lịch sử lỗi và dữ liệu thực tế.
- **Đưa quá nhiều giá trị không có ý nghĩa:** số ca tăng mà không tăng hành vi được kiểm tra. Hãy dùng lớp tương đương và giá trị đại diện có căn cứ.
- **Gộp các trạng thái có hành vi khác nhau:** lớp dữ liệu trở nên quá rộng và che khuất quy tắc. Hãy tách giá trị khi expected result khác.
- **Bỏ qua ràng buộc:** công cụ tạo tổ hợp không thể xảy ra hoặc dữ liệu không nhất quán. Hãy mô hình hóa ràng buộc và xác minh đầu ra.
- **Loại tổ hợp khó chuẩn bị mà không có căn cứ:** một tình huống hợp lệ có thể bị bỏ sót. Hãy phân biệt khó tạo dữ liệu với bất khả thi về nghiệp vụ.
- **Chỉ báo cáo số ca:** không biết những cặp hoặc nhóm t nào thực sự được bao phủ. Hãy báo cáo độ bao phủ và các ngoại lệ.
- **Không tái tạo được bộ ca:** thay đổi công cụ hoặc seed làm kết quả khác mà không có dấu vết. Hãy lưu phiên bản, cấu hình và seed.
- **Không thêm ca biên và ca rủi ro:** covering array không tự thay thế mọi kỹ thuật thiết kế test. Hãy kết hợp phân lớp, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro.
- **Không cập nhật mô hình khi yêu cầu đổi:** bộ ca cũ có thể không còn bao phủ miền mới. Hãy đánh giá tác động tới tham số, giá trị, ràng buộc và mức t.

## 13. Checklist trước khi bàn giao

Trước khi bàn giao bộ kiểm thử tổ hợp, hãy xác nhận:

- Mục tiêu và phạm vi hành vi cần kiểm tra được nêu rõ.
- Mỗi tham số có lý do liên quan đến hành vi hoặc rủi ro.
- Miền giá trị được định nghĩa, có căn cứ từ yêu cầu và phân lớp tương đương.
- Giá trị biên và trạng thái đặc biệt quan trọng được giữ lại.
- Số tổ hợp toàn phần đã được ước lượng.
- Ràng buộc được ghi rõ và có nguồn xác nhận.
- Tổ hợp bất khả thi được phân biệt với trường hợp chưa hỗ trợ hoặc chưa rõ.
- Mức bao phủ full, pairwise hay t-way được chọn có lý do.
- Bộ test được kiểm tra để xác nhận mọi cặp hoặc nhóm t hợp lệ đều xuất hiện.
- Các tương tác nhiều chiều có rủi ro được bổ sung.
- Mỗi tổ hợp được chuyển thành test case có tiền điều kiện, dữ liệu, hành động và expected result.
- Dữ liệu và môi trường có thể chuẩn bị, cô lập và khôi phục.
- Phiên bản công cụ, cấu hình và seed được lưu khi dùng công cụ sinh.
- Báo cáo phân biệt tổ hợp đã bao phủ, chưa bao phủ và bất khả thi.
- Mỗi test case có liên kết tới yêu cầu, quy tắc và rủi ro liên quan.

## 14. Nguyên tắc thực hành

Hãy bắt đầu từ hành vi cần kiểm tra, xác định những tham số thực sự có thể làm thay đổi hành vi và chọn giá trị đại diện có căn cứ. Tính số tổ hợp toàn phần để hiểu chi phí, sau đó chọn mức bao phủ phù hợp với rủi ro. Pairwise có thể giảm đáng kể số ca khi lỗi chủ yếu đến từ tương tác hai yếu tố; t-way hoặc kiểm thử toàn bộ phù hợp hơn khi có bằng chứng về tương tác nhiều chiều hoặc hậu quả cao.

Mỗi lần giảm số ca cần đi kèm một lời giải thích về phần tương tác vẫn được bao phủ, phần bị loại do ràng buộc và các ca rủi ro được bổ sung. Khi mô hình, ràng buộc, dữ liệu và kết quả được truy vết, nhóm có thể kiểm soát bùng nổ tổ hợp mà vẫn duy trì độ bao phủ có ý nghĩa.

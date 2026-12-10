# Xác định cơ sở kiểm thử từ yêu cầu, đặc tả, hợp đồng và mô hình

Một test case có giá trị phải chứng minh được nó đang kiểm tra quy tắc nào và vì sao kết quả mong đợi là đúng. Vì vậy, công việc thiết kế kiểm thử bắt đầu bằng việc xác định **cơ sở kiểm thử**: tập hợp tài liệu, quy tắc, giao diện và mô hình mô tả hành vi mà hệ thống cần thực hiện. Nếu bỏ qua bước này, người kiểm thử dễ tạo ra các ca kiểm thử dựa trên suy đoán, bỏ sót điều kiện quan trọng hoặc không giải thích được phạm vi bao phủ.

Trong thiết kế kiểm thử, cơ sở kiểm thử được chuyển thành điều kiện kiểm thử, rồi thành test case có tiền điều kiện, dữ liệu đầu vào, bước thực hiện và kết quả mong đợi. Mỗi mắt xích cần truy ngược được về nguồn đã được xác nhận. Cách làm này giúp kiểm thử có căn cứ, phát hiện mâu thuẫn sớm và tập trung công sức vào những rủi ro có ảnh hưởng lớn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện yêu cầu, đặc tả, hợp đồng và mô hình có thể dùng làm cơ sở kiểm thử.
- Đánh giá nguồn thông tin về tính rõ ràng, đầy đủ, nhất quán, khả năng kiểm thử và khả năng truy vết.
- Tách quy tắc nghiệp vụ thành các điều kiện kiểm thử có thể xác minh.
- Chọn kỹ thuật phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro phù hợp với thông tin nguồn.
- Liên kết test case với yêu cầu và quy tắc nguồn để theo dõi độ bao phủ và tác động khi yêu cầu thay đổi.

## 1. Cơ sở kiểm thử là gì?

**Cơ sở kiểm thử (test basis)** là thông tin được dùng để xác định điều gì cần kiểm thử và kết quả nào được xem là đúng. Tùy dự án, cơ sở này có thể gồm yêu cầu nghiệp vụ, user story, tiêu chí chấp nhận, đặc tả chức năng, đặc tả API, hợp đồng giữa các dịch vụ, quy tắc dữ liệu, sơ đồ quy trình, mô hình trạng thái và các yêu cầu phi chức năng.

Các khái niệm liên quan cần được phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Cơ sở kiểm thử | Nguồn đã xác nhận mô tả hành vi hoặc ràng buộc cần kiểm tra | Quy định mỗi tài khoản được đặt tối đa 4 vé cho một sự kiện |
| Điều kiện kiểm thử (test condition) | Một khía cạnh cụ thể cần xác minh, rút ra từ cơ sở kiểm thử | Hệ thống từ chối đặt vé nếu tổng số vé của tài khoản vượt giới hạn |
| Test case | Tập hợp tiền điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi để kiểm tra một hoặc nhiều điều kiện | Tài khoản đã có 4 vé gửi yêu cầu đặt thêm 1 vé; hệ thống trả lỗi giới hạn và không tạo lượt đặt |
| Oracle kiểm thử | Căn cứ để xác định kết quả thực tế là đúng hay sai | Mã lỗi, trạng thái lượt đặt, số chỗ còn lại và dữ liệu lưu trong hệ thống |

Chuỗi liên kết cơ bản:

**Nguồn và phiên bản → Quy tắc hoặc phần tử mô hình → Điều kiện kiểm thử → Test case → Kết quả thực thi và bằng chứng.**

Ví dụ, yêu cầu REQ-BOOK-02 quy định giới hạn 4 vé mỗi tài khoản. Từ yêu cầu đó, người thiết kế xác định điều kiện “không cho phép tổng số vé vượt quá 4”, tạo các test case cho trường hợp tổng bằng 4 và tổng bằng 5, rồi lưu kết quả thực thi cùng mã yêu cầu. Khi giới hạn thay đổi, nhóm có thể tìm ngay các test case chịu ảnh hưởng.

Không phải lúc nào một yêu cầu cũng tương ứng với đúng một test case. Một yêu cầu có thể cần nhiều test case để bao phủ dữ liệu hợp lệ, dữ liệu không hợp lệ, giá trị biên và các trạng thái khác nhau. Ngược lại, một test case tích hợp có thể xác minh nhiều yêu cầu, nhưng phải ghi rõ từng liên kết để tránh làm mờ phạm vi bao phủ.

## 2. Nhận diện các nguồn làm cơ sở kiểm thử

Mỗi loại nguồn mô tả hệ thống từ một góc nhìn khác nhau. Người thiết kế nên kết hợp các nguồn có liên quan và xác định rõ phiên bản đang có hiệu lực.

| Nguồn | Thông tin cần trích xuất | Câu hỏi kiểm thử cần đặt ra |
|---|---|---|
| Yêu cầu nghiệp vụ và yêu cầu người dùng | Mục tiêu, vai trò, quy tắc nghiệp vụ, luồng chính, ngoại lệ, tiêu chí chấp nhận | Ai được thực hiện hành động? Điều kiện nào cho phép hoặc từ chối? Giá trị nào bị giới hạn? |
| Đặc tả chức năng và giao diện | Trường dữ liệu, kiểu dữ liệu, tính bắt buộc, giá trị mặc định, thông báo, mã lỗi, hành vi màn hình hoặc API | Đầu vào nào được chấp nhận? Hệ thống phản hồi thế nào khi thiếu, sai định dạng hoặc không đủ quyền? |
| Hợp đồng giữa các thành phần | Tiền điều kiện, hậu điều kiện, bất biến, cấu trúc request/response, sự kiện, quy tắc lỗi, tính nhất quán và cam kết dịch vụ | Bên gọi phải bảo đảm điều gì? Bên nhận cam kết điều gì? Khi thất bại, dữ liệu có bị thay đổi không? |
| Mô hình và sơ đồ | Trạng thái, sự kiện, nhánh quyết định, thứ tự xử lý, quan hệ dữ liệu và tương tác giữa thành phần | Có trạng thái hoặc nhánh nào chưa được kiểm tra? Chuyển đổi nào không hợp lệ? Dữ liệu liên quan có nhất quán không? |

### 2.1. Yêu cầu nghiệp vụ và yêu cầu người dùng

Yêu cầu cho biết giá trị mà hệ thống phải cung cấp và những giới hạn nghiệp vụ cần tuân thủ. Nguồn có thể là tài liệu yêu cầu, epic, user story, quy định nghiệp vụ hoặc tiêu chí chấp nhận.

Khi đọc yêu cầu, hãy tìm:

- **Tác nhân:** người dùng, quản trị viên, dịch vụ ngoài hoặc tác vụ chạy nền.
- **Điều kiện kích hoạt:** hành động hoặc sự kiện bắt đầu luồng.
- **Điều kiện cho phép:** quyền, trạng thái, thời gian, hạn mức hoặc dữ liệu cần có.
- **Kết quả:** dữ liệu được tạo, cập nhật, trả về hoặc thông báo được hiển thị.
- **Ngoại lệ:** trường hợp bị từ chối, hết hạn, trùng lặp hoặc không thể hoàn tất.
- **Yêu cầu phi chức năng:** thời gian phản hồi, độ sẵn sàng, bảo mật, khả năng truy cập, khả năng chịu tải hoặc tính tương thích.

Những từ như “nhanh”, “an toàn”, “dễ sử dụng” hoặc “hợp lệ” chưa đủ để tạo oracle kiểm thử nếu không có tiêu chí đo lường. Cần tìm ngưỡng, điều kiện và cách đo đã được thống nhất. Chẳng hạn, “phản hồi nhanh” cần được cụ thể hóa thành thời gian phản hồi tối đa, tải thử, môi trường và cách tính phần trăm yêu cầu đạt ngưỡng.

### 2.2. Đặc tả chức năng và đặc tả giao diện

Đặc tả làm rõ cách yêu cầu được thể hiện trong sản phẩm. Với màn hình, cần xem nhãn trường, kiểu nhập, trạng thái bật/tắt, thông báo xác thực và hành vi khi tải hoặc gửi dữ liệu. Với API, cần xem phương thức, đường dẫn, header, schema, kiểu dữ liệu, trường bắt buộc, mã phản hồi và cấu trúc lỗi.

Đặc tả dữ liệu cũng là nguồn quan trọng. Kiểu dữ liệu, độ dài, miền giá trị, tính duy nhất, quan hệ khóa và quy tắc chuyển đổi có thể tạo ra các điều kiện kiểm thử riêng. Ví dụ, một trường số nguyên không nên được kiểm tra chỉ bằng giá trị hợp lệ; cần xem cả số thập phân, chuỗi, giá trị rỗng, giá trị âm và giới hạn lưu trữ nếu đặc tả quy định.

Đặc tả kỹ thuật không tự động thay thế quy tắc nghiệp vụ. Nếu tài liệu API cho phép một giá trị nhưng quy tắc nghiệp vụ cấm giá trị đó trong một ngữ cảnh cụ thể, cần ghi nhận cả hai lớp điều kiện và xác minh hợp đồng đã mô tả đúng quy tắc.

### 2.3. Hợp đồng và quy tắc giữa các thành phần

Hợp đồng mô tả điều mà một thành phần được phép giả định và điều mà thành phần đó phải bảo đảm. Các yếu tố thường gặp gồm:

- **Tiền điều kiện (precondition):** điều phải đúng trước khi gọi thao tác, chẳng hạn người dùng đã xác thực và sở hữu tài nguyên.
- **Hậu điều kiện (postcondition):** điều phải đúng sau khi thao tác thành công, chẳng hạn một bản ghi được tạo và trả về mã định danh.
- **Bất biến (invariant):** điều luôn phải đúng, chẳng hạn số vé đã giữ không vượt quá sức chứa.
- **Quy tắc lỗi:** mã lỗi, nội dung lỗi, hành vi thử lại và bảo đảm không tạo tác dụng phụ khi thất bại.
- **Cam kết dịch vụ:** thời gian phản hồi, giới hạn lưu lượng, thời gian lưu giữ hoặc độ sẵn sàng nếu có quy định.

Với hệ thống phân tán, hãy kiểm tra thêm tính nhất quán, thứ tự sự kiện, xử lý thông điệp lặp, tính idempotent và hành vi khi một thành phần phụ thuộc không phản hồi. Chỉ đưa các hành vi này vào test basis khi hợp đồng hoặc yêu cầu có quy định; nếu chưa rõ, hãy ghi thành câu hỏi cần xác nhận thay vì tự giả định.

### 2.4. Mô hình và sơ đồ

Mô hình giúp biểu diễn những quan hệ khó đọc hết trong văn bản:

- **Sơ đồ luồng hoặc activity:** chỉ ra các bước, nhánh điều kiện và điểm kết thúc.
- **Bảng quyết định:** liệt kê tổ hợp điều kiện và hành động tương ứng.
- **Máy trạng thái:** mô tả trạng thái hợp lệ, sự kiện kích hoạt và chuyển đổi.
- **Sơ đồ tuần tự:** thể hiện thứ tự trao đổi giữa người dùng, API và dịch vụ phụ thuộc.
- **Mô hình miền hoặc dữ liệu:** thể hiện thực thể, thuộc tính, quan hệ và ràng buộc.

Khi dùng mô hình, cần xác định phiên bản, phạm vi và ý nghĩa của ký hiệu. Một mũi tên trong sơ đồ có thể biểu thị luồng điều khiển, sự kiện hoặc quan hệ; không nên suy ra hành vi chi tiết nếu chú giải không xác định. Mô hình và văn bản mâu thuẫn nhau là dấu hiệu cần làm rõ với chủ sở hữu yêu cầu.

## 3. Đánh giá chất lượng của cơ sở kiểm thử

Một tài liệu tồn tại không có nghĩa nó đã đủ tốt để thiết kế kiểm thử. Trước khi rút ra test condition, hãy đánh giá các đặc tính sau:

| Đặc tính | Dấu hiệu đạt | Dấu hiệu cần làm rõ |
|---|---|---|
| Rõ ràng | Câu chữ xác định được tác nhân, điều kiện và kết quả | Dùng từ mơ hồ như “thường”, “nhanh”, “hợp lý” |
| Đầy đủ | Có luồng chính, ngoại lệ, dữ liệu và ràng buộc liên quan | Chỉ mô tả trường hợp thành công, không nói khi lỗi |
| Nhất quán | Các tài liệu và mô hình không đưa ra quy tắc trái ngược | Hai tài liệu quy định hai giới hạn khác nhau |
| Có thể kiểm thử | Có thể thiết lập đầu vào và quan sát kết quả | Kết quả không đo lường được hoặc không có oracle |
| Có thể truy vết | Có mã định danh, chủ sở hữu và liên kết đến nguồn | Quy tắc chỉ xuất hiện trong trao đổi không lưu lại |
| Có phiên bản | Biết tài liệu nào đang có hiệu lực và thời điểm áp dụng | Không rõ thay đổi nào đã được phê duyệt |

Không có một thứ tự ưu tiên chung cho mọi dự án khi hai nguồn mâu thuẫn. Nhóm cần tuân theo quy tắc quản lý yêu cầu và nguồn chuẩn đã được chủ sở hữu dự án xác nhận. Nếu chưa có quy tắc đó, ghi lại mã nguồn, nội dung mâu thuẫn, tác động dự kiến và người cần quyết định. Không tự chọn một phiên bản chỉ vì nó mới hơn hoặc dễ triển khai hơn.

Một yêu cầu chưa đủ rõ vẫn có thể tạo ra một **điều kiện cần xác minh**. Ví dụ, nếu quy định “đơn hàng hết hạn sau 15 phút” nhưng không nói thời điểm đúng 15 phút được xử lý thế nào, hãy ghi câu hỏi về tính bao gồm của biên thời gian. Không biến một giả định cá nhân thành kết quả mong đợi chính thức.

## 4. Quy trình chuyển nguồn thành điều kiện kiểm thử

Thực hiện theo trình tự sau để giữ được mối liên hệ giữa yêu cầu và test case:

1. **Thu thập nguồn có hiệu lực.** Ghi tên tài liệu, mã yêu cầu, phiên bản, ngày hiệu lực, chủ sở hữu và phạm vi chức năng.
2. **Xác định ranh giới kiểm thử.** Làm rõ thành phần, vai trò, luồng nghiệp vụ, tích hợp và yêu cầu phi chức năng thuộc phạm vi.
3. **Tách quy tắc thành đơn vị nhỏ.** Mỗi quy tắc nên diễn đạt một điều kiện hoặc một kết quả có thể xác minh. Giữ nguyên mã nguồn để truy vết.
4. **Nhận diện điều kiện kiểm thử.** Xem xét dữ liệu hợp lệ và không hợp lệ, quyền, trạng thái, thời gian, giới hạn, nhánh quyết định, tác dụng phụ và hành vi lỗi.
5. **Đối chiếu các nguồn.** Kiểm tra xem yêu cầu, đặc tả, hợp đồng và mô hình có bổ sung hay mâu thuẫn nhau không. Ghi câu hỏi còn mở.
6. **Chọn kỹ thuật thiết kế.** Dùng phân lớp tương đương cho các nhóm dữ liệu, giá trị biên cho giới hạn, bảng quyết định cho tổ hợp điều kiện, chuyển trạng thái cho vòng đời và phân tích rủi ro để ưu tiên.
7. **Tạo test case và oracle.** Mỗi ca phải có tiền điều kiện, dữ liệu đầu vào, bước thực hiện, kết quả mong đợi và bằng chứng có thể quan sát.
8. **Lập liên kết truy vết và rà soát khoảng trống.** Kiểm tra mọi quy tắc quan trọng đã có điều kiện và test case tương ứng; đồng thời kiểm tra test case có căn cứ rõ ràng hay không.

Khi tách một yêu cầu, có thể dùng mẫu câu: **Với [tác nhân], khi [điều kiện và hành động], hệ thống phải [kết quả quan sát được]; nếu [ngoại lệ], hệ thống phải [hành vi lỗi hoặc bảo đảm dữ liệu].** Mẫu này giúp phát hiện phần còn thiếu, nhưng không thay thế việc xác nhận nội dung với chủ sở hữu yêu cầu.

## 5. Chọn kỹ thuật thiết kế theo thông tin nguồn

Các kỹ thuật thiết kế kiểm thử là cách biến quy tắc thành tập dữ liệu và tình huống có chủ đích. Chọn kỹ thuật dựa trên cấu trúc của test basis:

| Kỹ thuật | Dấu hiệu trong cơ sở kiểm thử | Cách tạo điều kiện kiểm thử |
|---|---|---|
| Phân lớp tương đương | Một miền dữ liệu có các nhóm được xử lý giống nhau | Chia miền thành lớp hợp lệ và không hợp lệ; chọn đại diện cho mỗi lớp |
| Phân tích giá trị biên | Có giới hạn dưới, giới hạn trên, ngưỡng hoặc điểm chuyển | Kiểm tra ngay dưới, tại và ngay trên từng biên |
| Bảng quyết định | Kết quả phụ thuộc vào nhiều điều kiện kết hợp | Liệt kê tổ hợp điều kiện và hành động; loại bỏ tổ hợp bất khả thi có lý do |
| Kiểm thử chuyển trạng thái | Đối tượng có trạng thái và sự kiện làm thay đổi trạng thái | Kiểm tra trạng thái ban đầu, sự kiện, trạng thái tiếp theo và chuyển đổi không hợp lệ |
| Kiểm thử theo rủi ro | Các lỗi có mức ảnh hưởng hoặc khả năng xảy ra khác nhau | Ưu tiên luồng, dữ liệu và tích hợp có rủi ro cao; xác định rõ phần bao phủ giảm nếu thiếu nguồn lực |

### 5.1. Phân lớp tương đương

Phân lớp tương đương chia miền đầu vào thành các nhóm mà hệ thống được kỳ vọng xử lý theo cùng một quy tắc. Mục tiêu là giảm số lượng dữ liệu cần thử mà vẫn giữ được các nhóm hành vi khác nhau.

Ví dụ, nếu số vé mỗi lần đặt phải là số nguyên từ 1 đến 4:

- Lớp hợp lệ: số nguyên 1, 2, 3 hoặc 4.
- Lớp không hợp lệ phía dưới: số nguyên nhỏ hơn 1.
- Lớp không hợp lệ phía trên: số nguyên lớn hơn 4.
- Lớp sai kiểu: số thập phân, chuỗi hoặc giá trị không thể chuyển thành số nguyên.
- Lớp thiếu dữ liệu: không gửi trường số lượng hoặc gửi giá trị rỗng, nếu hợp đồng phân biệt các trường hợp này.

Chọn ít nhất một đại diện cho mỗi lớp có ý nghĩa. Nếu hai lớp có thể tạo ra mã lỗi hoặc tác dụng phụ khác nhau, cần tách chúng thay vì gộp chỉ vì đều bị từ chối.

### 5.2. Phân tích giá trị biên

Lỗi thường tập trung ở nơi hành vi thay đổi giữa hợp lệ và không hợp lệ. Với giới hạn từ 1 đến 4, tập giá trị kiểm tra điển hình là 0, 1, 2, 3, 4 và 5. Với sức chứa còn lại là 10 chỗ, có thể kiểm tra yêu cầu đặt 9, 10 và 11 chỗ nếu giới hạn nghiệp vụ khác cho phép.

Biên phải được lấy từ nguồn đã xác nhận. Cần làm rõ hệ thống dùng dấu lớn hơn hay lớn hơn hoặc bằng, làm tròn theo quy tắc nào, đơn vị thời gian nào và múi giờ nào. Với một hạn thanh toán 15 phút, các thời điểm ngay trước, đúng tại và ngay sau mốc 15 phút chỉ có ý nghĩa khi hợp đồng xác định cách xử lý tại đúng mốc.

### 5.3. Bảng quyết định

Bảng quyết định phù hợp khi kết quả phụ thuộc vào nhiều điều kiện. Mỗi cột đại diện cho một quy tắc hoặc một tổ hợp điều kiện; mỗi hàng ghi điều kiện hay hành động.

Ví dụ, việc tạo lượt đặt vé cần xét trạng thái đăng ký, sức chứa, xác thực người dùng và giới hạn vé của tài khoản. Trước khi tạo test case, cần xác định rõ điều kiện nào là bắt buộc và điều kiện nào có thể xảy ra đồng thời.

| Điều kiện / hành động | Quy tắc A | Quy tắc B | Quy tắc C |
|---|---:|---:|---:|
| Người dùng đã xác thực | Có | Có | Có |
| Đăng ký đang mở | Có | Có | Không |
| Còn đủ chỗ | Có | Không | Có |
| Tổng vé sau yêu cầu không vượt giới hạn | Có | Có | Có |
| Kết quả | Tạo lượt đặt chờ thanh toán | Từ chối vì thiếu chỗ | Từ chối vì đã đóng đăng ký |

Bảng trên là ví dụ rút gọn, không phải toàn bộ tổ hợp. Khi thiết kế thực tế, cần bổ sung các trường hợp chưa xác thực, vượt giới hạn và các tổ hợp có thể đồng thời xảy ra. Nếu nhiều điều kiện cùng sai, đặc tả cần cho biết lỗi nào được trả trước hoặc có cơ chế trả nhiều lỗi hay không.

### 5.4. Kiểm thử chuyển trạng thái

Khi nguồn mô tả vòng đời của một đối tượng, hãy liệt kê trạng thái, sự kiện, điều kiện chuyển và tác dụng phụ. Bao phủ không chỉ trạng thái đích mà cả các chuyển đổi hợp lệ, chuyển đổi bị cấm và sự kiện lặp nếu hợp đồng có quy định.

Ví dụ một lượt đặt vé có trạng thái Chờ thanh toán, Đã xác nhận và Hết hạn:

    Chờ thanh toán -- thanh toán thành công trước hạn --> Đã xác nhận
    Chờ thanh toán -- hết thời hạn thanh toán -------> Hết hạn

Từ mô hình này, có thể tạo test case cho thanh toán thành công trước hạn, hết hạn mà chưa thanh toán, cố thanh toán sau khi hết hạn và yêu cầu chuyển trạng thái không hợp lệ. Nếu hệ thống nhận thông báo thanh toán lặp, cần kiểm tra tính idempotent khi hợp đồng yêu cầu thông báo lặp không tạo xác nhận hoặc giao dịch trùng.

### 5.5. Kiểm thử theo rủi ro

Không phải điều kiện nào cũng có mức ưu tiên như nhau. Đánh giá rủi ro dựa trên khả năng xảy ra, mức ảnh hưởng và khả năng phát hiện hoặc kiểm soát lỗi theo cách nhóm đã thống nhất. Có thể dùng thang điểm định tính hoặc điểm số, nhưng phải nêu rõ cách chấm; không xem một công thức điểm đơn giản là chuẩn chung cho mọi dự án.

Trong ví dụ đặt vé, các rủi ro đáng ưu tiên có thể gồm bán vượt sức chứa, đặt vé không có quyền, tính sai giới hạn tài khoản, thu tiền nhưng không xác nhận lượt đặt và giữ chỗ quá hạn. Các tình huống hiếm gặp nhưng gây mất dữ liệu hoặc thiệt hại lớn vẫn có thể cần ưu tiên cao. Ghi lại lý do ưu tiên và phần kiểm thử chưa thực hiện để người liên quan hiểu được mức bao phủ thực tế.

## 6. Ví dụ xuyên suốt: xác định test basis cho chức năng đặt vé workshop

Giả sử nhóm phát triển chức năng đặt vé cho một workshop. Các quy tắc đã được chủ sở hữu nghiệp vụ xác nhận như sau:

- **REQ-BOOK-01:** Người dùng đã đăng nhập chỉ được đặt vé khi đăng ký sự kiện đang mở và còn đủ chỗ.
- **REQ-BOOK-02:** Mỗi tài khoản được giữ tối đa 4 vé cho một sự kiện, tính cả số vé đã có và số vé đang yêu cầu.
- **REQ-BOOK-03:** Số lượng vé trong một yêu cầu là số nguyên từ 1 đến 4.
- **REQ-BOOK-04:** Lượt đặt mới ở trạng thái Chờ thanh toán. Nếu thanh toán thành công trong thời hạn 15 phút thì chuyển sang Đã xác nhận; nếu hết hạn thì chuyển sang Hết hạn và giải phóng chỗ đã giữ.

Hợp đồng API bổ sung rằng yêu cầu tạo lượt đặt phải được xác thực; khi thành công, hệ thống trả mã lượt đặt và trạng thái Chờ thanh toán, đồng thời giữ chỗ một cách nhất quán. Khi yêu cầu thất bại, hệ thống không tạo lượt đặt và không giảm sức chứa. Mô hình trạng thái mô tả hai chuyển đổi từ Chờ thanh toán sang Đã xác nhận hoặc Hết hạn.

Từ các nguồn trên, có thể lập bảng phân tích:

| Mã nguồn | Điều kiện kiểm thử | Kỹ thuật phù hợp | Ví dụ dữ liệu hoặc tình huống |
|---|---|---|---|
| REQ-BOOK-01 | Chỉ đặt được khi đăng ký mở và còn đủ chỗ | Bảng quyết định, giá trị biên | Đăng ký đóng; sức chứa còn ít hơn, bằng hoặc nhiều hơn số vé yêu cầu |
| REQ-BOOK-02 | Tổng vé của tài khoản không vượt quá 4 | Giá trị biên, bảng quyết định | Đã có 3 vé và yêu cầu 1; đã có 4 vé và yêu cầu 1 |
| REQ-BOOK-03 | Số lượng là số nguyên từ 1 đến 4 | Phân lớp tương đương, giá trị biên | 0, 1, 2, 3, 4, 5 và một giá trị thập phân |
| REQ-BOOK-04 | Lượt đặt chuyển trạng thái đúng theo kết quả và thời hạn thanh toán | Chuyển trạng thái, giá trị biên thời gian | Thanh toán trước hạn; hết hạn; thanh toán tại mốc thời hạn theo quy tắc đã xác nhận |
| Hợp đồng API | Thành công tạo lượt đặt và giữ chỗ; thất bại không thay đổi dữ liệu | Kiểm thử hợp đồng, kiểm tra bất biến | Gửi yêu cầu hợp lệ và không hợp lệ; so sánh lượt đặt và sức chứa trước/sau |

Một nhóm test case đại diện có thể được mô tả như sau:

| Mã test case | Tiền điều kiện và đầu vào | Kết quả mong đợi | Truy vết |
|---|---|---|---|
| TC-BOOK-001 | Người dùng đã đăng nhập; đăng ký mở; còn ít nhất 1 chỗ; tài khoản chưa có vé; yêu cầu 1 vé | Tạo lượt đặt Chờ thanh toán; sức chứa giảm đúng 1 | REQ-BOOK-01, REQ-BOOK-02, REQ-BOOK-03, hợp đồng API |
| TC-BOOK-002 | Như trên nhưng số lượng bằng 0 | Từ chối đầu vào; không tạo lượt đặt; sức chứa không đổi | REQ-BOOK-03, hợp đồng API |
| TC-BOOK-003 | Như trên nhưng số lượng bằng 5 | Từ chối đầu vào; không tạo lượt đặt; sức chứa không đổi | REQ-BOOK-03, hợp đồng API |
| TC-BOOK-004 | Tài khoản đã có 3 vé; đăng ký mở; còn đủ chỗ; yêu cầu thêm 1 vé | Chấp nhận nếu các điều kiện khác hợp lệ; tổng số vé bằng 4 | REQ-BOOK-02 |
| TC-BOOK-005 | Tài khoản đã có 4 vé; đăng ký mở; còn đủ chỗ; yêu cầu thêm 1 vé | Từ chối vì vượt giới hạn; không giữ thêm chỗ | REQ-BOOK-02, hợp đồng API |
| TC-BOOK-006 | Đăng ký mở nhưng số chỗ còn lại ít hơn số vé yêu cầu | Từ chối vì không đủ chỗ; không tạo lượt đặt một phần | REQ-BOOK-01, hợp đồng API |
| TC-BOOK-007 | Lượt đặt đang Chờ thanh toán; thanh toán thành công trước hạn | Chuyển sang Đã xác nhận; không giải phóng chỗ đã giữ | REQ-BOOK-04, mô hình trạng thái |
| TC-BOOK-008 | Lượt đặt đang Chờ thanh toán; thời hạn đã kết thúc mà chưa thanh toán | Chuyển sang Hết hạn và giải phóng chỗ theo hợp đồng | REQ-BOOK-04, mô hình trạng thái |

Các test case trên chỉ là tập đại diện. Bộ kiểm thử hoàn chỉnh cần bổ sung các tổ hợp điều kiện, trường hợp chưa xác thực, đăng ký đã đóng, sức chứa đúng bằng số vé yêu cầu, số vé đang giữ đồng thời và các lỗi tích hợp có liên quan. Đặc biệt, yêu cầu “giữ chỗ một cách nhất quán” cần được làm rõ trong hợp đồng về xử lý hai yêu cầu đồng thời cùng tranh chỗ cuối cùng. Nếu hợp đồng chưa nói rõ, đó là khoảng trống của test basis cần được chủ sở hữu xác nhận.

## 7. Duy trì truy vết và kiểm soát thay đổi

Truy vết hai chiều giúp trả lời hai câu hỏi:

- **Từ yêu cầu đến kiểm thử:** mỗi yêu cầu quan trọng đã có điều kiện và test case nào? Có quy tắc nào chưa được kiểm tra hoặc chỉ được kiểm tra một phần?
- **Từ test case về nguồn:** mỗi test case đang xác minh quy tắc nào? Có test case nào dựa trên giả định chưa được phê duyệt hoặc không còn phù hợp với phiên bản hiện tại?

Một ma trận truy vết tối thiểu có thể gồm các cột sau:

| Mã nguồn và phiên bản | Quy tắc / điều kiện | Mã test case | Mức bao phủ | Trạng thái / bằng chứng |
|---|---|---|---|---|
| REQ-BOOK-02 v1.2 | Tổng vé tài khoản không vượt quá 4 | TC-BOOK-004, TC-BOOK-005 | Biên hợp lệ và vượt giới hạn | Ghi kết quả chạy và liên kết báo cáo |
| REQ-BOOK-04 v1.0 | Chờ thanh toán chuyển sang Đã xác nhận hoặc Hết hạn | TC-BOOK-007, TC-BOOK-008 | Hai chuyển đổi được mô tả | Ghi trạng thái thực tế và thời điểm chạy |

Khi yêu cầu thay đổi, hãy xác định:

1. Quy tắc, đặc tả hoặc phần tử mô hình nào đã đổi.
2. Điều kiện kiểm thử và test case nào liên kết với nguồn đó.
3. Dữ liệu, tiền điều kiện, oracle hoặc môi trường nào cần cập nhật.
4. Tích hợp và luồng liên quan nào có thể chịu ảnh hưởng dù không có liên kết trực tiếp.
5. Test case nào cần chạy lại và bằng chứng nào xác nhận thay đổi đã được kiểm tra.

Ma trận truy vết không thay thế việc phân tích tác động. Một thay đổi ở quy tắc giữ chỗ có thể ảnh hưởng đến sức chứa, thanh toán, hủy lượt đặt và báo cáo, kể cả khi các phần đó nằm trong tài liệu khác.

## 8. Các khoảng trống thường gặp cần phát hiện sớm

Khi đọc test basis, hãy chủ động tìm những điểm dễ bị bỏ qua:

- **Từ ngữ không đo được:** “nhanh”, “hợp lệ”, “đủ”, “thường xuyên” chưa có ngưỡng hoặc định nghĩa.
- **Biên chưa xác định:** không rõ giới hạn có bao gồm giá trị biên hay không, hoặc xử lý tại đúng thời điểm hết hạn.
- **Dữ liệu chưa rõ:** không phân biệt trường bị thiếu, null, chuỗi rỗng, số 0 và giá trị mặc định.
- **Quy tắc lỗi thiếu:** không nói mã lỗi, thông báo, thứ tự ưu tiên lỗi hoặc tác dụng phụ khi thất bại.
- **Trạng thái chưa đầy đủ:** thiếu trạng thái kết thúc, chuyển đổi bị cấm hoặc cách khôi phục sau lỗi.
- **Tương tác chưa mô tả:** không nói cách xử lý yêu cầu đồng thời, thông điệp lặp, timeout hoặc dịch vụ phụ thuộc ngừng hoạt động.
- **Yêu cầu phi chức năng chưa đo lường:** thiếu tải, ngưỡng, môi trường, cách thu thập và tiêu chí đạt.
- **Nguồn không rõ hiệu lực:** thiếu phiên bản, chủ sở hữu hoặc quyết định phê duyệt.

Với mỗi khoảng trống, ghi lại nội dung chưa rõ, nguồn liên quan, ảnh hưởng đến thiết kế kiểm thử và người cần xác nhận. Nếu nhóm phải tiếp tục trước khi có câu trả lời, mọi giả định tạm thời cần được đánh dấu rõ, có người chấp thuận và có kế hoạch cập nhật khi nguồn chính thức được bổ sung.

## 9. Danh sách rà soát trước khi hoàn tất thiết kế

- [ ] Đã xác định tài liệu, mô hình, hợp đồng và phiên bản có hiệu lực.
- [ ] Mỗi quy tắc quan trọng có mã định danh hoặc tham chiếu nguồn ổn định.
- [ ] Đã tách luồng chính, luồng thay thế, ngoại lệ và yêu cầu phi chức năng liên quan.
- [ ] Đã xác định dữ liệu, quyền, tiền điều kiện, hậu điều kiện, trạng thái và tác dụng phụ.
- [ ] Đã kiểm tra lớp tương đương và giá trị biên cho các miền dữ liệu có giới hạn.
- [ ] Đã dùng bảng quyết định cho các tổ hợp điều kiện và mô hình trạng thái cho vòng đời có chuyển đổi.
- [ ] Đã ưu tiên các điều kiện theo rủi ro và ghi rõ phần chưa được bao phủ.
- [ ] Mỗi test case có đầu vào, bước thực hiện, kết quả mong đợi và oracle quan sát được.
- [ ] Có thể truy từ yêu cầu đến test case và từ test case ngược về nguồn.
- [ ] Mâu thuẫn, giả định và câu hỏi chưa được xác nhận đã được ghi nhận.

## Kết luận

Xác định đúng cơ sở kiểm thử giúp nhóm biết mình đang kiểm tra hành vi nào, dựa trên quy tắc nào và cần bằng chứng gì để kết luận. Yêu cầu cho biết mục tiêu và ràng buộc nghiệp vụ; đặc tả mô tả cách hành vi được thể hiện; hợp đồng xác định cam kết giữa các thành phần; mô hình làm rõ luồng, quyết định và trạng thái. Khi kết hợp các nguồn này, đánh giá chất lượng của chúng và duy trì truy vết đến từng test case, nhóm có thể tạo bộ kiểm thử có đầu vào, kỳ vọng và độ bao phủ rõ ràng, đồng thời phát hiện sớm những điểm chưa được đặc tả.

# Đọc quy định về tài liệu, mã nguồn và công cụ được sử dụng

Trước khi luyện giải một đề trong thời gian và bộ nhớ giới hạn, bạn cần biết **những nguồn hỗ trợ nào được phép sử dụng và sử dụng theo cách nào**. Quy định có thể áp dụng khác nhau cho tài liệu thuật toán, mã chuẩn bị trước, thư viện, Internet, công cụ AI, sự trợ giúp của người khác và môi trường chạy chương trình.

Không thể suy quyền sử dụng chỉ từ việc một trang web mở được, một phần mềm đã cài sẵn hoặc hệ thống chấm chấp nhận mã nguồn. Chương trình chạy đúng và hoạt động thi đấu đúng quy định là hai yêu cầu cần được kiểm tra riêng.

Bài học hướng dẫn cách đọc và áp dụng quy định. Các tình huống về cuộc thi bên dưới đều là **giả định phục vụ học tập**, không mô tả quy định hiện hành của một nền tảng hay giải đấu cụ thể. Khi tham gia thật, phải đối chiếu tài liệu chính thức của đúng cuộc thi và đúng hình thức tham dự.

Sau bài học, bạn cần có khả năng:

- Xác định bộ quy định áp dụng cho lượt thi của mình.
- Tách các điều kiện về tài liệu, mã nguồn, giao tiếp và công cụ thành các hành động cụ thể.
- Phân biệt quyền truy cập, quyền tham khảo, quyền sao chép và quyền nộp một nội dung.
- Kiểm tra IDE, trợ lý AI và công cụ có kết nối mạng theo đúng phạm vi được cho phép.
- Xử lý điều khoản chưa rõ bằng câu hỏi có thể được ban tổ chức trả lời chính xác.
- Chuẩn bị môi trường hợp lệ trước giờ thi để tập trung vào phân tích ràng buộc, cài đặt và kiểm thử.

## 1. Đọc quy định là một phần của chuẩn bị kỹ thuật

Trong một buổi luyện tập tự do, bạn có thể chọn đọc lời giải, dùng trình gỡ lỗi hoặc nhờ người khác giải thích. Trong một lượt thi có xếp hạng, các hành động ấy có thể bị giới hạn. Ngay cả khi cùng dùng một hệ thống chấm, chế độ luyện tập, thi trực tiếp, thi theo đội và thi cá nhân cũng có thể có quy định khác nhau.

Một số nhầm lẫn thường xuất phát từ việc gộp nhiều quyền thành một:

| Điều quan sát được | Điều chưa thể tự kết luận |
|---|---|
| Website có thể truy cập | Nội dung trên đó được phép dùng trong giờ thi |
| Tài liệu đã tải về máy | Tài liệu ngoại tuyến đó được phép mang vào |
| Một thư viện được phép import | Mọi mã lấy từ bên ngoài đều được phép nộp |
| Được dùng IDE | Mọi extension của IDE đều được phép hoạt động |
| Được tìm tài liệu API | Được tìm lời giải cho bài đang thi |
| Được làm việc theo đội | Được hỏi bất kỳ người quen nào ngoài đội |
| Mã biên dịch và nhận Accepted | Nguồn gốc mã và cách sử dụng công cụ đều hợp lệ |

Hệ thống chấm chủ yếu kiểm tra chương trình theo cơ chế chấm của nó. Một quy định về chia sẻ mã hoặc dùng công cụ có thể không được thể hiện trực tiếp trong verdict. Vì vậy, không nên dùng “chưa bị chặn” làm bằng chứng cho phép.

## 2. Xác định đúng bộ quy định áp dụng

### 2.1. Ghi rõ bối cảnh của lượt thi

Trước khi đọc các điều khoản chi tiết, xác định:

- Tên, vòng và phiên thi đang tham gia.
- Thi cá nhân hay thi theo đội; thành viên nào được công nhận trong đội.
- Trực tuyến, tại địa điểm tổ chức hay kết hợp.
- Thi có xếp hạng, thi thử, luyện tập sau thi hay tham dự ngoài bảng.
- Thời gian bắt đầu và kết thúc, múi giờ, và thời điểm quy định bắt đầu có hiệu lực.
- Tài khoản, máy tính hoặc môi trường được chỉ định.

Không lấy quy định của một buổi luyện tập áp dụng tự động cho vòng chính thức. Cũng không lấy một câu trả lời dành cho đội thi tại chỗ áp dụng cho người tham gia trực tuyến nếu phạm vi khác nhau.

Các mốc thời gian cần được đọc cùng múi giờ. Chẳng hạn, một hạn đăng ký được mô tả theo giờ máy chủ phải được quy đổi rõ trước khi so với giờ địa phương. Đây là phép đối chiếu dữ kiện của cuộc thi, không nên dựa vào suy đoán về vị trí của ban tổ chức.

### 2.2. Tìm các nguồn chính thức liên quan

Tùy cuộc thi, thông tin có thể được tách thành:

- Quy định chung của hệ thống hoặc nền tảng.
- Quy định riêng của cuộc thi, vòng thi hoặc bảng thi.
- Hướng dẫn môi trường: ngôn ngữ, phiên bản trình biên dịch, công cụ và mạng.
- Hướng dẫn nộp tài liệu hoặc mã chuẩn bị trước.
- Thông báo, bản sửa đổi và câu trả lời làm rõ chính thức.

Cần kiểm tra ngày công bố, phiên bản và đối tượng áp dụng. Một bài viết kinh nghiệm của thí sinh có thể giúp bạn tìm đúng mục cần đọc, nhưng không thay thế được điều khoản chính thức.

Không tự đặt quy tắc “văn bản mới hơn luôn thắng” hay “FAQ luôn thắng quy định”. Hãy xem ban tổ chức có nêu thứ tự ưu tiên và phạm vi sửa đổi hay không. Nếu hai nguồn có vẻ mâu thuẫn, ghi lại cả hai đoạn cùng nguồn, thời điểm và tình huống đang gặp rồi yêu cầu làm rõ qua kênh được chỉ định.

### 2.3. Đọc cả ngoại lệ và điều kiện đi kèm

Một câu cho phép có thể phụ thuộc vào nhiều điều kiện:

> Trong tình huống giả định: Được dùng tài liệu cá nhân ngoại tuyến đã đăng ký trước giờ thi, tối đa 20 trang, không chứa lời giải riêng cho bài đang thi.

Từ câu này, cần tách ít nhất bốn điều kiện:

1. Là tài liệu cá nhân thuộc phạm vi được định nghĩa.
2. Đã đăng ký trước mốc thời gian yêu cầu.
3. Không vượt số trang.
4. Không chứa loại nội dung bị loại trừ.

Thỏa ba trong bốn điều kiện chưa đủ. “Được dùng tài liệu” không phải là phần kết luận duy nhất của câu.

Các từ như “chỉ”, “trước”, “trong thời gian thi”, “công khai”, “tự chuẩn bị”, “đã đăng ký”, “thành viên đội” và “ngoại trừ” thường quyết định phạm vi quyền sử dụng. Nên gạch chân chúng khi đọc.

## 3. Biến một điều khoản thành quyết định có thể kiểm tra

### 3.1. Tách thành sáu câu hỏi

Với mỗi nguồn hoặc công cụ, hãy ghi:

| Thành phần | Cần xác định | Ví dụ mô tả rõ |
|---|---|---|
| Đối tượng | Nội dung hoặc công cụ nào? | Tệp PDF thuật toán cá nhân, extension hoàn thành mã |
| Hành động | Đọc, tìm kiếm, sửa, sao chép, gửi hay nộp? | Sao chép hàm từ PDF vào chương trình |
| Thời điểm | Trước, trong hay sau thời gian bị giới hạn? | Tạo tệp trước thi nhưng dùng trong thi |
| Chủ thể | Ai được làm, ai được trao đổi? | Ba thành viên đã đăng ký của cùng đội |
| Điều kiện | Giới hạn và thủ tục nào kèm theo? | Phải đăng ký, được duyệt, chỉ dùng ngoại tuyến |
| Căn cứ | Điều khoản hoặc xác nhận nào hỗ trợ quyết định? | Mục quy định và câu trả lời làm rõ chính thức |

Cách này giúp tránh câu hỏi quá rộng như “Có được dùng máy tính không?”. Một máy tính có thể chứa trình biên dịch được cho phép, tiện ích đồng bộ cần tắt và một trợ lý AI không được sử dụng.

### 3.2. Phân biệt các động từ về nội dung

Quyền **đọc** một tài liệu không tự động là quyền **chép mã** từ tài liệu đó. Quyền **dùng một đoạn mã chuẩn bị trước** cũng không tự động là quyền **nhận một lời giải mới từ bên ngoài trong giờ thi**.

Ví dụ, các hành động sau cần được đối chiếu riêng:

- Xem cú pháp của hàm thư viện chuẩn.
- Đọc cách triển khai một thuật toán tổng quát.
- Dán một hàm đã chuẩn bị vào bài làm.
- Tìm bài viết có cùng đề bài và lấy lời giải.
- Gửi mã hiện tại cho một dịch vụ để xin sửa lỗi.
- Nhận tệp mã từ người không thuộc đội.
- Công khai mã hoặc ý tưởng trong lúc cuộc thi vẫn diễn ra.

“Chỉ tham khảo một chút” không mô tả đủ hành động. Hãy xác định nội dung được xem là gì, có sao chép hay không, đến từ đâu và được nhận vào thời điểm nào.

### 3.3. Dùng ba trạng thái khi rà soát

Có thể đánh dấu mỗi hành động là:

- **Được phép có căn cứ:** có điều khoản hoặc xác nhận áp dụng rõ và các điều kiện đã được đáp ứng.
- **Không được phép:** có điều khoản cấm áp dụng cho hành động đó.
- **Chưa rõ:** thiếu thông tin, chưa đáp ứng điều kiện hoặc có các văn bản cần làm rõ.

“Chưa rõ” không nên bị tự chuyển thành “được phép” chỉ vì không thấy nút chặn trong phần mềm. Cũng không nên ghi thành “bị cấm” nếu văn bản chưa kết luận như vậy. Hướng xử lý là làm rõ trước khi dùng; trong lúc chờ, chuẩn bị phương án làm bài không phụ thuộc vào nguồn đó.

## 4. Đối chiếu theo từng nhóm tài nguyên

### 4.1. Tài liệu giấy và tài liệu ngoại tuyến

Kiểm tra các giới hạn có liên quan:

- Loại tài liệu: sách, ghi chú cá nhân, bản in, PDF hay tệp văn bản.
- Số trang, khổ giấy, số bản hoặc dung lượng.
- Thời điểm hoàn thành, thời điểm đăng ký và khả năng sửa sau khi đăng ký.
- Tài liệu chỉ được đọc hay được sao chép mã trực tiếp.
- Tài liệu dùng riêng hay chia sẻ trong đội.
- Phương thức đưa tài liệu vào môi trường thi.

“Tài liệu ngoại tuyến” mô tả cách truy cập. Nó không tự trả lời tài liệu có được duyệt, có đúng giới hạn hay có chứa loại nội dung bị cấm không.

Nếu tài liệu phải được chốt trước giờ thi, cần hiểu rõ quy định nói về thời điểm tạo nội dung, gửi tệp, duyệt tệp hay in bản giấy. Đây là các sự kiện khác nhau; không thay thế cho nhau khi chưa có hướng dẫn.

### 4.2. Mã nguồn, template và thư viện chuẩn bị trước

Một template có thể chỉ chứa phần đọc đầu vào, khai báo kiểu và hàm tiện ích. Một kho mã lớn có thể chứa thuật toán hoặc lời giải hoàn chỉnh. Quy định có thể phân biệt các mức này.

Khi đối chiếu, ghi rõ:

- Mã do ai viết, được tạo trước hay trong cuộc thi?
- Là mã tổng quát hay lời giải cụ thể cho đề đang thi?
- Có yêu cầu đăng ký, trích nguồn hoặc giới hạn kích thước không?
- Có được sửa mã đã đăng ký trong giờ thi không?
- Có được đưa tệp vào máy hay phải nhập lại từ tài liệu đã duyệt?
- Có được dùng thư viện bên ngoài thư viện chuẩn không?

Ghi nguồn không làm một hành động vốn bị cấm trở thành được phép. Ngược lại, việc được phép dùng trong cuộc thi cũng không có nghĩa mọi điều kiện sử dụng của nguồn bên ngoài tự biến mất. Khi có nội dung từ bên ngoài, cần kiểm tra các điều kiện áp dụng của cả nguồn lẫn cuộc thi.

Đối với chất lượng lời giải, dùng template vẫn cần hiểu tiền điều kiện của nó. Ví dụ, một hàm tìm kiếm nhị phân có thể giả định dãy đã sắp xếp; một hàm lũy thừa mô đun có thể giả định số mũ không âm. Được phép sử dụng mã không bảo đảm mã phù hợp với ràng buộc bài đang giải.

### 4.3. Tài liệu trực tuyến và chức năng tìm kiếm

Nếu Internet được phép ở một mức nào đó, cần đọc phạm vi cụ thể:

- Truy cập toàn mạng hay chỉ danh sách địa chỉ đã cho?
- Được tìm tài liệu cú pháp, tài liệu thư viện hay cả thuật toán?
- Có được xem diễn đàn, kho mã, lời giải và bình luận không?
- Có được đăng nội dung, đặt câu hỏi hoặc trao đổi qua tài khoản cá nhân không?
- Có được tải tệp hoặc cài thêm công cụ không?

Một trang tài liệu có thể kèm ô bình luận, liên kết đến lời giải hoặc công cụ hỏi đáp. Quyền đọc phần tài liệu không mặc nhiên bao gồm mọi chức năng trên cùng tên miền.

Đề bài, bảng điểm và hệ thống nộp bài thường cũng là các trang web, nhưng quyền dùng chúng cần được hiểu trong phạm vi công cụ thi chính thức. Không suy từ việc được mở trang nộp bài sang việc được mở các trang ngoài khác.

### 4.4. IDE, trình biên dịch và công cụ kiểm thử cục bộ

“IDE” là một tập hợp chức năng, không phải một quyền duy nhất. Các thành phần cần rà soát có thể gồm:

| Thành phần | Câu hỏi đối chiếu |
|---|---|
| Tô màu cú pháp, định dạng mã | Có nằm trong bộ công cụ được cho phép không? |
| Gợi ý tên biến và API cục bộ | Có được phép dùng dạng hoàn thành mã này không? |
| Snippet hoặc template | Có phải là mã chuẩn bị trước cần đăng ký không? |
| Trình gỡ lỗi | Có được chạy và truy cập môi trường cần thiết không? |
| Tiện ích sinh ca kiểm thử | Có được dùng, và dữ liệu có gửi ra ngoài không? |
| Extension kết nối dịch vụ ngoài | Chức năng mạng và loại trợ giúp có được phép không? |
| Trình quản lý gói | Có được tải phụ thuộc trong giờ thi không? |

Cũng phải đối chiếu chuẩn ngôn ngữ và phiên bản môi trường chấm. Mã chạy trên máy cá nhân có thể dùng API không có trong môi trường được chọn. Việc này ảnh hưởng trực tiếp đến Compile Error, thời gian chạy và bộ nhớ, dù thuật toán không thay đổi.

Trước giờ thi, nên thử biên dịch và chạy một chương trình nhỏ trong đúng cấu hình được cho phép. Không tự suy rằng phiên bản mới nhất trên máy cá nhân là phiên bản hệ thống chấm đang dùng.

### 4.5. AI và công cụ sinh mã

Công cụ AI có thể xuất hiện dưới nhiều dạng:

- Trang chat nhận câu hỏi và trả lời.
- Extension gợi ý nhiều dòng mã.
- Chức năng giải thích lỗi biên dịch hoặc sửa mã.
- Công cụ sinh ca kiểm thử, phân tích độ phức tạp hoặc đề xuất thuật toán.
- Mô hình chạy cục bộ trên máy.

Cần đọc quy định theo **chức năng thực hiện**, thay vì chỉ tìm một tên sản phẩm. Nếu điều khoản cấm nhận lời giải hoặc sinh mã bằng AI, việc chuyển sang công cụ có tên khác hoặc chạy ngoại tuyến không tự thay đổi bản chất trợ giúp.

Ngược lại, nếu một cuộc thi cho phép AI với điều kiện cụ thể, cần kiểm tra điều kiện đó áp dụng cho việc gì: tạo mã, giải thích, kiểm thử, sửa lỗi hay công bố lịch sử sử dụng. Không mở rộng một quyền hẹp thành quyền cho mọi chức năng.

Đừng đồng nhất mọi dạng hoàn thành mã với AI sinh mã. Một IDE có thể chỉ gợi ý định danh từ mã hiện tại hoặc chữ ký hàm từ thư viện; một extension khác có thể gửi nội dung đến dịch vụ bên ngoài và sinh lời giải. Hãy xác định cấu hình thực tế rồi đối chiếu định nghĩa của cuộc thi. Nếu không rõ, nêu cụ thể chức năng để hỏi ban tổ chức.

Nếu cần tắt một chức năng theo quy định, việc chuẩn bị phải bảo đảm nó thực sự ngừng hoạt động trong môi trường thi, kể cả hoàn thành mã tự động. Không đợi đến lúc nhận gợi ý rồi mới quyết định có dùng hay không.

### 4.6. Giao tiếp và cộng tác

Tách hai câu hỏi:

1. Được nhận trợ giúp từ ai?
2. Được trao đổi nội dung gì qua kênh nào?

Thi theo đội có thể cho phép các thành viên đã đăng ký thảo luận, nhưng chưa chắc cho phép hỏi người huấn luyện hoặc người ngoài đội trong giờ thi. Thi cá nhân có thể cấm trao đổi ý tưởng dù không gửi mã nguồn.

Nội dung trao đổi cũng có nhiều mức: thông báo lỗi đăng nhập, hỏi cách hiểu đề qua kênh chính thức, chia sẻ một phản ví dụ, đề xuất thuật toán hoặc đưa cả lời giải. Cần xem phạm vi từng loại, không quy tất cả thành “chỉ nhắn tin”.

Thời điểm công khai bài giải cần được đọc riêng. Một người đã nộp xong có thể vẫn phải chờ kết thúc khoảng thời gian được quy định trước khi chia sẻ, nhất là khi các thí sinh không bắt đầu cùng lúc. Không lấy mốc hoàn thành cá nhân làm mốc kết thúc chung nếu quy định không nói vậy.

## 5. Lập bảng chuẩn bị trước cuộc thi

Một bảng ngắn giúp gom các kết luận đã có căn cứ. Mẫu dưới đây chưa điền quyền cho một cuộc thi thật:

| Tài nguyên hoặc hành động | Điều khoản cần tra | Kết luận và điều kiện | Việc cần làm trước giờ thi |
|---|---|---|---|
| Tài liệu PDF cá nhân | Tài liệu mang vào | Chưa điền | Xác minh giới hạn, đăng ký nếu có |
| Template thuật toán | Mã chuẩn bị trước | Chưa điền | Ghi nguồn và chốt đúng phiên bản nếu cần |
| Tài liệu thư viện trực tuyến | Truy cập Internet | Chưa điền | Kiểm tra tên miền và chức năng được dùng |
| Gợi ý mã trong IDE | Công cụ hỗ trợ | Chưa điền | Xác định chức năng, cấu hình theo kết luận |
| Trợ lý AI | AI và trợ giúp bên ngoài | Chưa điền | Đọc phạm vi, điều kiện và yêu cầu ghi nhận |
| Sinh ca kiểm thử cục bộ | Công cụ kiểm thử | Chưa điền | Kiểm tra cách chạy, nguồn mã và kết nối mạng |
| Trao đổi trong đội | Thành phần đội, giao tiếp | Chưa điền | Chốt thành viên và kênh phù hợp |
| Công khai lời giải | Bảo mật đề và chia sẻ | Chưa điền | Xác định mốc được phép công khai |

Bảng nên dẫn được đến mục văn bản hoặc xác nhận cụ thể. Dòng “được phép vì lần trước từng dùng” chưa phải căn cứ cho cuộc thi hiện tại.

Sau khi hoàn tất, thử một buổi mô phỏng bằng chính bộ công cụ hợp lệ. Hãy kiểm tra việc đọc dữ liệu, biên dịch, chạy thử, đo thời gian và xem kết quả trong cấu hình đó. Mục đích là phát hiện sớm việc lời giải đang phụ thuộc vào một công cụ không có trong môi trường thi.

## 6. Thực hành đọc một bộ quy định giả định

### 6.1. Dữ kiện dùng riêng cho bài tập

Giả sử có cuộc thi cá nhân **Luyện tập A** kéo dài từ **09:00 đến 11:00, múi giờ UTC+7**, vào một ngày đã được ban tổ chức công bố. Để làm bài tập này, chỉ sử dụng các quy định giả định sau:

1. Trong khoảng từ 09:00 đến 11:00, thí sinh làm bài độc lập; chỉ được gửi câu hỏi về đề qua chức năng làm rõ của ban tổ chức.
2. Được sử dụng một tệp PDF cá nhân tối đa 20 trang đã được ban tổ chức xác nhận trước 08:30. Tệp không được sửa sau khi xác nhận. PDF được phép chứa thuật toán tổng quát và mã tổng quát; được đọc và chép mã từ PDF đã xác nhận vào bài làm.
3. Trong giờ thi, chỉ được mở các trang của hệ thống thi và bản tài liệu thư viện ngoại tuyến do ban tổ chức cung cấp. Không được truy cập trang web ngoài hai nhóm này.
4. Được dùng trình soạn thảo, trình biên dịch và trình gỡ lỗi đã cài sẵn. Được dùng chức năng định dạng và gợi ý định danh cục bộ. Không được nhận mã hoặc lời giải do công cụ AI sinh ra trong giờ thi, kể cả AI chạy ngoại tuyến.
5. Được tự viết chương trình sinh ca và lời giải vét cạn trong giờ thi, chạy trên máy thi để kiểm tra lời giải của mình.
6. Không được gửi đề bài, ý tưởng hoặc mã cho người khác trong khoảng 09:00–11:00. Được công khai lời giải từ 11:00 nếu không có thông báo gia hạn chính thức.
7. Kênh làm rõ chỉ trả lời câu hỏi về đề và quy định, không cung cấp thuật toán hoặc sửa mã cho thí sinh.

Câu “cá nhân” và khoảng thời gian là dữ kiện quan trọng. Mỗi tình huống bên dưới độc lập; không cộng dồn chúng thành một lịch sử hành vi duy nhất.

### 6.2. Tình huống cần tự quyết định

Với mỗi tình huống, hãy xác định được phép, không được phép hay chưa rõ; viện dẫn số quy định và giải thích ngắn.

**A.** Một PDF 18 trang đã được xác nhận lúc 08:20 chứa hàm tìm ước chung lớn nhất. Thí sinh chép hàm đó vào chương trình lúc 09:30, không sửa PDF.

**B.** Sau khi PDF được xác nhận, thí sinh thêm một trang vào tệp lúc 08:45. Tệp mới vẫn chưa quá 20 trang nhưng không được xác nhận lại.

**C.** Lúc 10:00, thí sinh mở một trang tài liệu API công khai vì bản ngoại tuyến không có mục cần xem.

**D.** IDE gợi ý tên biến đã tồn tại trong chính tệp đang sửa bằng chức năng cục bộ, không có AI sinh mã.

**E.** Thí sinh dùng mô hình AI đã tải sẵn, ngắt mạng rồi yêu cầu mô hình tìm thuật toán cho bài đang thi.

**F.** Thí sinh tự viết vét cạn duyệt mọi tập con cho `n ≤ 16`, sinh các ca nhỏ trên máy thi và so với lời giải tối ưu hơn.

**G.** Lúc 10:10, thí sinh hỏi bạn cùng lớp qua tin nhắn xem một ý tưởng tham lam có đúng không, không gửi mã.

**H.** Thí sinh đã hoàn thành lúc 10:30 và định đăng lời giải ngay vì không còn ý định nộp thêm.

**I.** Một extension được mô tả bằng câu “hoàn thành mã thông minh”, nhưng chưa biết nó chỉ gợi ý định danh hay gọi mô hình AI.

**J.** Thí sinh gửi câu hỏi qua chức năng làm rõ: “Hai đoạn kết thúc và bắt đầu cùng một thời điểm có được xem là chồng lấn không?”.

### 6.3. Đối chiếu lời giải

| Tình huống | Kết luận theo dữ kiện giả định | Căn cứ |
|---|---|---|
| A | Được phép | Quy định 2 cho phép đọc và chép mã tổng quát từ PDF đúng điều kiện |
| B | Không được dùng tệp đã sửa theo quyền của PDF đã xác nhận | Quy định 2 yêu cầu không sửa sau xác nhận; số trang chưa vượt giới hạn không khắc phục điều kiện này |
| C | Không được phép | Quy định 3 chỉ cho hai nhóm trang; thiếu nội dung ngoại tuyến không tạo ngoại lệ |
| D | Được phép | Quy định 4 cho phép gợi ý định danh cục bộ |
| E | Không được phép | Quy định 4 áp dụng cả AI ngoại tuyến; ngắt mạng không thay đổi loại trợ giúp |
| F | Được phép | Quy định 5 cho phép tự viết và chạy công cụ kiểm tra cục bộ |
| G | Không được phép | Quy định 1 yêu cầu làm độc lập và quy định 6 cấm gửi ý tưởng cho người khác trong giờ thi |
| H | Chưa được công khai vào 10:30 | Quy định 6 dùng mốc kết thúc chung, không dùng thời điểm thí sinh làm xong |
| I | Chưa rõ | Cần xác định chức năng thực tế để đối chiếu quy định 4 trước khi dùng |
| J | Được phép | Đây là câu hỏi cách hiểu đề qua đúng kênh quy định 1 và 7 |

Với tình huống B, kết luận chỉ nói tệp đã sửa không còn thỏa điều kiện được nêu. Nếu muốn dùng bản đã xác nhận hoặc xin xác nhận lại, phải thực hiện theo quy trình của ban tổ chức; không tự suy thêm quyền sửa hay quyền được duyệt lại sau hạn.

Với tình huống I, tên tiếp thị của extension chưa đủ dữ kiện. Một câu hỏi làm rõ tốt sẽ mô tả khả năng của công cụ, thay vì chỉ đưa tên rồi yêu cầu câu trả lời chung.

## 7. Đặt câu hỏi làm rõ có thể trả lời chính xác

Câu hỏi nên gồm hành động dự kiến, điều khoản liên quan và điểm còn thiếu. Không đưa toàn bộ lời giải hoặc mã nguồn lên kênh công khai nếu điều đó chưa được phép.

Ví dụ câu hỏi về công cụ:

> Tôi dự định dùng chức năng gợi ý tên biến từ tệp mã đang mở. Chức năng này chạy cục bộ, không sinh nhiều dòng mã và không gửi nội dung ra dịch vụ bên ngoài. Theo mục quy định về công cụ hỗ trợ, chức năng này có được phép trong phiên thi cá nhân hiện tại không?

Ví dụ câu hỏi về tài liệu:

> Mục tài liệu chuẩn bị trước cho phép một PDF đã đăng ký. PDF của tôi chứa mã thuật toán tổng quát. Xin xác nhận quy định cho phép chỉ đọc mã hay cho phép chép mã từ PDF vào bài nộp?

Ví dụ câu hỏi về thời điểm:

> Quy định yêu cầu tài liệu được chốt trước giờ thi. Xin xác nhận mốc chốt là thời điểm gửi tệp hay thời điểm ban tổ chức xác nhận, và tài liệu có được sửa sau mốc đó không?

Một câu trả lời chỉ có giá trị trong phạm vi nó đã làm rõ. Xác nhận “được gợi ý tên biến cục bộ” không đồng nghĩa với “được bật mọi tính năng của extension”. Nếu cần lưu căn cứ, lưu đúng nguồn chính thức, nội dung và thời điểm theo phương thức mà cuộc thi cho phép.

Nếu trong lúc thi phát hiện đang dùng nhầm một chức năng, hãy dừng chức năng đó và làm theo quy trình liên hệ hoặc báo cáo do ban tổ chức quy định. Không tự kết luận rằng chưa dùng kết quả sinh ra thì mọi yêu cầu đều đã được đáp ứng; tình huống cụ thể cần được xử lý theo điều khoản áp dụng.

## 8. Giữ việc luyện tập phù hợp với mục tiêu học

Không phải buổi luyện nào cũng cần cùng một bộ công cụ. Điều quan trọng là đặt mục tiêu rõ trước khi bắt đầu và không nhầm kết quả giữa các chế độ.

| Mục tiêu luyện tập | Cách tổ chức phù hợp |
|---|---|
| Đo khả năng làm bài như thi thật | Dùng đúng thời lượng, tài liệu và công cụ mà lượt thi mục tiêu cho phép |
| Học một thuật toán mới | Có thể đọc tài liệu và ví dụ theo kế hoạch học; tự diễn giải giả thiết và tính đúng đắn |
| Rèn cài đặt | Thử viết từ hiểu biết của mình, tự tạo ca biên và truy vết lỗi |
| Học cách kiểm thử | Dùng lời giải đối chứng nhỏ, sinh ca và phân tích trường hợp sai |
| Phân tích sau thi | Đọc lời giải chính thức khi đã được công bố, so sánh với hướng của mình rồi cài đặt lại |

Nếu một bài được hoàn thành sau khi đọc lời giải hoặc nhận gợi ý đáng kể, hãy ghi nhận mức hỗ trợ trong nhật ký học. Kết quả ấy vẫn có giá trị học tập, nhưng không đo cùng năng lực với việc tự giải trong thời gian thi.

Một bản ghi ngắn có thể gồm:

```text
Bài đã luyện:
Chế độ: mô phỏng thi / học có hướng dẫn / phân tích sau thi
Thời gian tự làm trước khi nhận gợi ý:
Tài liệu hoặc công cụ đã dùng:
Phần đã tự giải thích được:
Lỗi thuật toán, cài đặt hoặc kiểm thử cần sửa:
```

Sau khi dùng nguồn hỗ trợ, nên tự trả lời: thuật toán dựa vào ràng buộc nào, vì sao đúng, độ phức tạp là gì và ca kiểm thử nào dễ làm hỏng một cài đặt sai. Đây là cách chuyển việc tham khảo thành năng lực giải bài, thay vì chỉ có thêm một lần nộp thành công.

## 9. Tự kiểm tra trước một phiên thi

Trước khi bắt đầu, bạn cần trả lời được các câu hỏi sau bằng căn cứ áp dụng cho chính phiên thi đó:

1. Tôi đang thi theo hình thức nào và khoảng thời gian nào bị giới hạn?
2. Tài liệu nào được mang vào, phải chốt hoặc đăng ký trước thời điểm nào?
3. Tôi có được sao chép mã chuẩn bị trước không, hay chỉ được đọc tài liệu?
4. Những trang web, thư viện và chức năng của IDE nào được sử dụng?
5. Quy định nói gì về AI, gợi ý mã và dịch vụ bên ngoài?
6. Tôi được trao đổi với ai, về điều gì và qua kênh nào?
7. Ngôn ngữ, trình biên dịch và giới hạn tài nguyên của môi trường chấm là gì?
8. Khi một điều khoản chưa rõ, kênh làm rõ chính thức nằm ở đâu?
9. Khi nào tôi được công khai đề, ý tưởng và mã nguồn?

Nếu một mục chưa có câu trả lời, ghi rõ điều còn thiếu và xử lý trước khi phụ thuộc vào nguồn đó. Khi bộ công cụ và phạm vi sử dụng đã được xác định, bạn có thể dành thời gian thi cho công việc chính: hiểu đề, phân tích ràng buộc, chọn thuật toán, cài đặt, kiểm thử và đọc kết quả chấm.
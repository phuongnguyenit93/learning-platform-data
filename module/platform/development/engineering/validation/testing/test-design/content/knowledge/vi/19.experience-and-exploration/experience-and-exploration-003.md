# Heuristic giúp đặt câu hỏi và tìm tình huống ít được chú ý

Khi thiết kế kiểm thử, yêu cầu và đặc tả thường mô tả luồng chính, điều kiện hợp lệ và một số trường hợp lỗi đã biết. Tuy nhiên, nhiều vấn đề chỉ xuất hiện khi người dùng thao tác khác dự kiến, dữ liệu có hình dạng bất thường, dịch vụ phụ thuộc phản hồi chậm hoặc trạng thái thay đổi giữa chừng. Nếu chỉ chuyển từng câu trong yêu cầu thành test case, nhóm có thể bỏ sót những tình huống này.

Heuristic kiểm thử là một quy tắc kinh nghiệm hoặc góc nhìn gợi ý giúp người kiểm thử đặt câu hỏi, khám phá rủi ro và chọn hướng điều tra. Heuristic không phải đặc tả, không bảo đảm tìm ra mọi lỗi và cũng không thay thế phân tích yêu cầu. Giá trị của nó nằm ở việc giúp người kiểm thử nhìn hệ thống từ nhiều phía, nhận ra giả định chưa được kiểm chứng và biến câu hỏi thành test case có thể thực hiện.

Bài học này trình bày cách dùng heuristic để khám phá các tình huống ít được chú ý, kết hợp chúng với phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro. Mục tiêu là tạo ra những câu hỏi cụ thể, có căn cứ và có thể truy vết tới hành vi cần xác minh.

## 1. Heuristic kiểm thử là gì?

Heuristic là một cách suy nghĩ có ích trong một bối cảnh nhất định. Trong kiểm thử, heuristic có thể là:

- Một danh sách góc nhìn để xem xét sản phẩm.
- Một câu hỏi giúp tìm giả định chưa được kiểm tra.
- Một mẫu lỗi thường gặp trong loại hệ thống tương tự.
- Một cách khám phá luồng hoặc dữ liệu ngoài đường đi chính.
- Một quy tắc ưu tiên khi thời gian kiểm thử có hạn.

Ví dụ, khi kiểm tra chức năng đăng ký khóa học, thay vì chỉ hỏi “Đăng ký thành công không?”, người kiểm thử có thể hỏi:

- Điều gì xảy ra nếu người học nhấn nút đăng ký hai lần?
- Nếu chỗ cuối cùng được hai người chọn gần như đồng thời thì sao?
- Nếu thanh toán thành công nhưng phản hồi về trình duyệt bị mất thì trạng thái nào được hiển thị?
- Nếu người học bị khóa sau khi chọn lớp nhưng trước khi xác nhận thì sao?
- Nếu lịch học thay đổi trong lúc biểu mẫu đang mở thì sao?
- Nếu người dùng quay lại trang trước và gửi lại request thì sao?

Các câu hỏi này mở rộng phạm vi khám phá từ luồng bình thường sang thao tác lặp, cạnh tranh tài nguyên, lỗi mạng, thay đổi trạng thái và dữ liệu cũ.

### 1.1. Heuristic không phải quy tắc bắt buộc

Heuristic gợi ý điều cần xem xét; yêu cầu và hợp đồng sản phẩm quyết định hành vi đúng. Ví dụ, “thử nhấn nút hai lần” là một gợi ý. Kết quả mong đợi có thể là chỉ tạo một đăng ký, tạo hai đăng ký nếu sản phẩm cho phép, hoặc chặn lần gửi thứ hai trong lúc request đang xử lý. Không thể tự chọn kỳ vọng chỉ từ heuristic.

Khi một câu hỏi phát hiện hành vi chưa được quy định, hãy ghi nhận đó là điểm cần làm rõ với chủ sở hữu yêu cầu. Không biến một giả định cá nhân thành expected result.

### 1.2. Heuristic, test oracle và test case

Ba khái niệm này có vai trò khác nhau:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Heuristic | Gợi ý hướng đặt câu hỏi hoặc khám phá | Thử gửi lại thao tác khi phản hồi mạng bị mất |
| Test oracle | Căn cứ để quyết định kết quả đúng hay sai | Hợp đồng quy định một mã yêu cầu chỉ được tạo một đăng ký |
| Test case | Mô tả dữ liệu, điều kiện, thao tác và kết quả cần xác minh | Gửi request đăng ký hai lần với cùng khóa idempotency và xác minh chỉ có một đăng ký |

Một heuristic tốt giúp tìm ra câu hỏi; oracle cung cấp kỳ vọng; test case biến chúng thành hoạt động có thể tái hiện.

## 2. Bắt đầu từ bối cảnh và mục tiêu kiểm thử

Trước khi chọn heuristic, cần hiểu chức năng đang được kiểm tra và điều gì có thể gây tác động lớn. Cùng một câu hỏi có thể quan trọng ở hệ thống thanh toán nhưng ít rủi ro ở một màn hình lọc danh sách.

Hãy xác định:

- Người dùng và vai trò nào sử dụng chức năng?
- Mục tiêu nghiệp vụ của chức năng là gì?
- Dữ liệu nào được tạo, đọc, cập nhật hoặc xóa?
- Hệ thống phụ thuộc vào API, cơ sở dữ liệu, hàng đợi hoặc dịch vụ bên ngoài nào?
- Trạng thái nào có thể thay đổi trong khi thao tác đang diễn ra?
- Hành động nào có tác động khó hoàn tác?
- Điều gì đã được quy định và điều gì còn chưa rõ?
- Lỗi nào có thể gây thiệt hại lớn hoặc ảnh hưởng nhiều người?

Sau đó, viết một mục tiêu khám phá có phạm vi đủ rõ. Ví dụ: “Khám phá tính nhất quán của đăng ký khóa học khi nhiều người cùng chọn chỗ cuối cùng và phản hồi thanh toán bị gián đoạn.”

### 2.1. Dùng câu hỏi mở để tìm giả định

Một số mẫu câu hỏi hữu ích:

- Điều gì xảy ra nếu dữ liệu bị thiếu, rỗng, trùng hoặc sai định dạng?
- Điều gì xảy ra nếu người dùng thực hiện thao tác này nhiều lần?
- Điều gì xảy ra nếu thao tác đến sai thứ tự?
- Điều gì xảy ra nếu trạng thái thay đổi ngay trước hoặc sau thao tác?
- Điều gì xảy ra nếu một dịch vụ phụ thuộc chậm, lỗi hoặc trả kết quả không nhất quán?
- Điều gì xảy ra nếu hai người cùng thay đổi một tài nguyên?
- Điều gì xảy ra nếu người dùng không có quyền hoặc quyền vừa bị thu hồi?
- Điều gì xảy ra nếu phiên làm việc hết hạn giữa chừng?
- Điều gì xảy ra nếu dữ liệu cũ được gửi lại?
- Điều gì xảy ra nếu quy trình bị dừng và tiếp tục từ một thiết bị khác?

Câu hỏi cần đủ cụ thể để có thể tạo dữ liệu và quan sát kết quả. “Kiểm tra lỗi mạng” quá rộng; “ngắt kết nối sau khi máy chủ đã ghi nhận đăng ký nhưng trước khi trình duyệt nhận phản hồi” xác định được điểm cần điều tra.

## 3. Heuristic SFDIPOT: xem hệ thống từ nhiều góc nhìn

SFDIPOT là một nhóm góc nhìn thường dùng để mở rộng phạm vi khám phá. Tên viết tắt đại diện cho Structure, Function, Data, Interfaces, Platform, Operations và Time.

| Góc nhìn | Câu hỏi trọng tâm | Tình huống có thể khám phá |
|---|---|---|
| Structure – Cấu trúc | Hệ thống gồm thành phần và quan hệ nào? | Thiếu thành phần, quan hệ sai, dữ liệu lồng nhau bất thường |
| Function – Chức năng | Hệ thống thực hiện hành động gì? | Chức năng bị gọi sai, thiếu bước, tác động lặp |
| Data – Dữ liệu | Dữ liệu có hình dạng, giá trị và vòng đời nào? | Rỗng, null, trùng, biên, dữ liệu cũ |
| Interfaces – Giao diện | Các thành phần trao đổi dữ liệu thế nào? | Sai schema, timeout, thứ tự sự kiện, lỗi ánh xạ |
| Platform – Nền tảng | Môi trường chạy có khác biệt gì? | Trình duyệt, thiết bị, hệ điều hành, cấu hình |
| Operations – Vận hành | Triển khai, giám sát, sao lưu và phục hồi ra sao? | Restart, mất tài nguyên, cấu hình sai, phục hồi |
| Time – Thời gian | Thời điểm và thời lượng ảnh hưởng thế nào? | Hết hạn, múi giờ, chuyển ngày, race condition |

Không cần tạo một test cho mọi ô trong bảng. Dùng các góc nhìn này để tìm những câu hỏi liên quan đến chức năng và rủi ro đang kiểm tra.

### 3.1. Structure – Cấu trúc

Câu hỏi khám phá:

- Thành phần nào chịu trách nhiệm xác thực dữ liệu?
- Có nhánh dữ liệu lồng sâu hoặc mảng rỗng không?
- Có quan hệ cha-con hoặc tham chiếu nào có thể bị thiếu?
- Nếu một phần tử con không hợp lệ, toàn bộ request được xử lý ra sao?
- Có thành phần nào bị bỏ qua trong một cấu hình triển khai?

Ví dụ: Một đơn hàng chứa nhiều dòng hàng và mỗi dòng có danh sách tùy chọn. Hãy kiểm tra dòng không có tùy chọn, một tùy chọn sai schema và một dòng tham chiếu sản phẩm đã bị xóa.

### 3.2. Function – Chức năng

Câu hỏi khám phá:

- Mỗi hành động có thể được thực hiện bao nhiêu lần?
- Hành động có thể bị hủy hoặc đảo ngược không?
- Có chức năng nào chỉ hoạt động khi một bước trước hoàn tất?
- Nếu thao tác thất bại giữa chừng, dữ liệu nào đã thay đổi?
- Một chức năng có thể được gọi qua nhiều kênh không?

Ví dụ: Đăng ký khóa học qua giao diện và API có tạo cùng quy tắc kiểm tra số chỗ, điều kiện học viên và trạng thái thanh toán không?

### 3.3. Data – Dữ liệu

Câu hỏi khám phá:

- Dữ liệu rỗng, thiếu, null và chuỗi trắng có khác nhau không?
- Giá trị có giới hạn tối thiểu hoặc tối đa nào?
- Dữ liệu Unicode, dấu tiếng Việt hoặc emoji được xử lý ra sao?
- Có trường hợp trùng lặp, sai thứ tự hoặc không chuẩn hóa không?
- Dữ liệu cũ có còn hợp lệ sau khi quy tắc thay đổi không?

Ví dụ: Tên học viên có dấu tiếng Việt được nhập, lưu, tìm kiếm và xuất báo cáo có giữ nguyên không?

### 3.4. Interfaces – Giao diện và tích hợp

Câu hỏi khám phá:

- Request có thể bị gửi hai lần không?
- Dịch vụ phụ thuộc trả timeout nhưng vẫn xử lý thành công ở phía sau thì sao?
- Phản hồi có thể đến sai thứ tự không?
- Phiên bản schema của hai dịch vụ có tương thích không?
- Hệ thống xử lý trường không biết hoặc trường mới như thế nào?

Ví dụ: Dịch vụ thanh toán gửi callback thành công hai lần. Hệ thống có ghi nhận giao dịch hai lần hoặc chuyển trạng thái đơn lặp không?

### 3.5. Platform – Nền tảng

Câu hỏi khám phá:

- Hành vi có khác giữa thiết bị hoặc trình duyệt không?
- Cấu hình ngôn ngữ, múi giờ hoặc định dạng số có ảnh hưởng không?
- Bộ nhớ, CPU hoặc băng thông thấp có làm thay đổi kết quả không?
- Phiên bản runtime hoặc thư viện có khác nhau giữa môi trường không?
- Tính năng có hoạt động khi quyền trình duyệt hoặc thiết bị bị hạn chế không?

Ví dụ: Một biểu mẫu thanh toán mở trên thiết bị di động, người dùng chuyển ứng dụng rồi quay lại. Trạng thái biểu mẫu và phiên thanh toán có còn nhất quán không?

### 3.6. Operations – Vận hành

Câu hỏi khám phá:

- Điều gì xảy ra khi dịch vụ khởi động lại giữa quy trình?
- Cấu hình thiếu hoặc sai có được phát hiện sớm không?
- Hệ thống có thể tiếp tục sau khi mất kết nối cơ sở dữ liệu không?
- Log có đủ thông tin truy vết mà không lộ dữ liệu nhạy cảm không?
- Backup và restore có giữ được trạng thái nghiệp vụ không?

Ví dụ: Một đăng ký đã ghi vào cơ sở dữ liệu nhưng sự kiện gửi email chưa được xử lý. Sau khi worker khởi động lại, sự kiện có được xử lý đúng một lần theo yêu cầu không?

### 3.7. Time – Thời gian

Câu hỏi khám phá:

- Điều gì xảy ra ngay trước, đúng tại và ngay sau thời điểm hết hạn?
- Múi giờ hoặc giờ mùa hè có ảnh hưởng không?
- Thao tác kéo dài qua nửa đêm hoặc ngày nghỉ được xử lý thế nào?
- Timeout có xảy ra trước hay sau khi dữ liệu được commit?
- Hai sự kiện gần như đồng thời có thể tạo kết quả khác nhau không?

Ví dụ: Hạn đăng ký kết thúc lúc 23:59 theo múi giờ của khóa học. Người dùng gửi request ở sát ranh giới; cần xác định hệ thống dùng thời gian máy chủ hay múi giờ nghiệp vụ và cách xử lý thời điểm bằng nhau.

## 4. Dùng các tour để khám phá chức năng

Tour là một cách tiếp cận có mục tiêu: người kiểm thử đi qua sản phẩm theo một góc nhìn nhất định và đặt câu hỏi tại từng điểm. Tour giúp tránh việc chỉ thao tác theo luồng quen thuộc.

Các tour dưới đây là gợi ý thực hành; có thể đổi tên hoặc kết hợp tùy sản phẩm.

### 4.1. Feature tour – Tour chức năng

Đi qua từng chức năng chính và tìm:

- Đầu vào, đầu ra và trạng thái.
- Quyền truy cập.
- Thông báo thành công và lỗi.
- Tác động đến dữ liệu khác.
- Cách hủy hoặc quay lại.

Ví dụ với đăng ký khóa học: tìm khóa học, xem chi tiết, chọn lớp, xác nhận đăng ký, thanh toán, xem lịch học và hủy đăng ký.

### 4.2. Scenario tour – Tour theo kịch bản

Theo một mục tiêu người dùng từ đầu đến cuối, bao gồm cả những thay đổi bất ngờ.

Ví dụ: Người học đăng ký khóa học, bị mất kết nối, mở lại trên điện thoại, hoàn tất thanh toán và kiểm tra lịch học. Mỗi bước gợi ý câu hỏi về tính liên tục của trạng thái.

### 4.3. Data tour – Tour dữ liệu

Đi qua các kiểu dữ liệu và lớp giá trị:

- Giá trị thông thường.
- Giá trị rỗng hoặc thiếu.
- Giá trị nhỏ nhất và lớn nhất.
- Chuỗi dài, ký tự đặc biệt và Unicode.
- Dữ liệu trùng hoặc không nhất quán.
- Dữ liệu cũ hoặc đã bị xóa.
- Dữ liệu có quan hệ tham chiếu.

Tour dữ liệu đặc biệt hữu ích khi giao diện có nhiều trường hoặc API nhận payload phức tạp.

### 4.4. State tour – Tour trạng thái

Xem chức năng ở các trạng thái khác nhau:

- Trước khi bắt đầu.
- Đang xử lý.
- Thành công.
- Thất bại.
- Đang chờ.
- Đã hết hạn.
- Đã hủy.
- Đang phục hồi.

Hỏi xem mỗi hành động có được phép ở trạng thái đó không, và trạng thái nào sẽ xuất hiện sau hành động.

### 4.5. Interruption tour – Tour gián đoạn

Chủ động dừng quy trình ở những điểm khác nhau:

- Trước khi gửi request.
- Sau khi gửi nhưng trước phản hồi.
- Sau khi máy chủ commit nhưng trước khi client nhận kết quả.
- Khi dịch vụ phụ thuộc đang xử lý.
- Sau khi trạng thái thay đổi nhưng trước khi giao diện cập nhật.
- Trong lúc người dùng chuyển thiết bị hoặc hết phiên.

Tour này thường tìm được lỗi trùng giao dịch, trạng thái không nhất quán và khả năng khôi phục yếu.

### 4.6. Claims tour – Tour theo lời hứa của sản phẩm

Liệt kê những điều sản phẩm tuyên bố, ví dụ:

- “Đăng ký chỉ được ghi nhận một lần.”
- “Dữ liệu được lưu tự động.”
- “Chỉ quản trị viên mới được thay đổi học phí.”
- “Bạn có thể tiếp tục trên thiết bị khác.”

Với mỗi tuyên bố, hỏi: điều kiện nào làm tuyên bố đúng, điều gì có thể khiến nó sai và bằng chứng nào xác minh được? Tour này nối thông điệp sản phẩm với test oracle và yêu cầu.

## 5. Heuristic CRUD và vòng đời dữ liệu

CRUD đại diện cho Create, Read, Update và Delete. Đây là góc nhìn đơn giản nhưng hữu ích để kiểm tra các thao tác dữ liệu và tương tác giữa chúng.

| Thao tác | Câu hỏi cơ bản | Câu hỏi mở rộng |
|---|---|---|
| Create | Có tạo được dữ liệu hợp lệ không? | Gửi lặp có tạo bản ghi trùng? Thiếu trường thì sao? |
| Read | Có đọc đúng dữ liệu không? | Quyền lọc có đúng? Dữ liệu đã xóa còn xuất hiện? |
| Update | Có cập nhật đúng trường không? | Hai người sửa cùng lúc? Cập nhật một phần? |
| Delete | Có xóa được dữ liệu theo quy tắc không? | Xóa mềm hay xóa cứng? Quan hệ con xử lý thế nào? |

Không nên chỉ kiểm tra bốn thao tác độc lập. Nhiều lỗi xuất hiện ở chuỗi thao tác:

- Tạo → đọc → cập nhật → đọc lại.
- Tạo → xóa → đọc.
- Tạo → cập nhật hai lần → kiểm tra lịch sử.
- Tạo → người dùng A cập nhật → người dùng B cập nhật dữ liệu cũ.
- Xóa bản ghi cha khi vẫn còn bản ghi con.

### 5.1. Kiểm tra tính nhất quán sau thao tác

Sau mỗi thao tác, hãy hỏi:

- Dữ liệu trả về có khớp dữ liệu lưu không?
- Chỉ các trường được phép có thay đổi không?
- Các bảng hoặc dịch vụ liên quan có được cập nhật đồng bộ không?
- Lịch sử và audit trail có phản ánh đúng không?
- Một request lặp có gây thêm tác động không?
- Người dùng khác có nhìn thấy trạng thái nhất quán không?

Ví dụ: Sau khi hủy đăng ký, trạng thái đăng ký phải chuyển đúng; chỗ học có được giải phóng theo quy tắc; giao dịch hoàn tiền hoặc thông báo có được xử lý; lịch sử có ghi lại người thực hiện và thời điểm hay không?

## 6. Heuristic theo người dùng, vai trò và quyền

Cùng một chức năng có thể có hành vi khác theo người dùng, vai trò hoặc phạm vi dữ liệu. Hãy kiểm tra quyền ở cả giao diện và phía máy chủ.

Câu hỏi gợi ý:

- Người chưa đăng nhập có thể truy cập không?
- Người dùng có quyền thấp hơn có thể gọi trực tiếp API không?
- Quyền bị thu hồi trong lúc phiên đang mở thì sao?
- Người dùng có thể xem hoặc sửa dữ liệu của người khác không?
- Người dùng thuộc hai vai trò cùng lúc được xử lý thế nào?
- Người dùng chuyển tổ chức hoặc nhóm thì phạm vi dữ liệu thay đổi ra sao?
- Tài khoản bị khóa nhưng token còn hạn có thể tiếp tục thao tác không?

Ví dụ ma trận khám phá:

| Vai trò | Xem khóa học | Đăng ký | Sửa học phí |
|---|---|---|---|
| Khách | Theo chính sách công khai | Không hoặc yêu cầu đăng nhập | Không |
| Học viên | Xem khóa học được phép | Có nếu đủ điều kiện | Không |
| Giảng viên | Xem lớp được phân công | Theo chính sách | Không |
| Quản trị viên | Theo phạm vi quản trị | Theo quyền được cấp | Có |

Các quyền trong bảng chỉ là ví dụ. Kỳ vọng phải lấy từ ma trận phân quyền chính thức. Heuristic giúp tìm các phép thử như truy cập trực tiếp URL, sửa ID trong request, dùng token cũ hoặc thay đổi vai trò giữa phiên.

## 7. Heuristic thời gian, thứ tự và thao tác lặp

Thời gian và thứ tự thường bị bỏ qua khi test chỉ chạy một lần theo trình tự chuẩn.

Các câu hỏi nên đặt:

- Nếu cùng một request được gửi hai lần thì sao?
- Nếu thao tác thứ hai đến trước phản hồi của thao tác thứ nhất thì sao?
- Nếu timeout xảy ra nhưng máy chủ vẫn hoàn tất thì sao?
- Nếu callback đến sau khi người dùng đã hủy thì sao?
- Nếu dữ liệu thay đổi giữa lúc xem và lúc lưu thì sao?
- Nếu phiên hết hạn đúng lúc người dùng xác nhận thì sao?
- Nếu tác vụ nền chạy lại sau khi worker bị khởi động lại thì sao?

### 7.1. Kiểm tra idempotency

Một thao tác được thiết kế idempotent sẽ không tạo thêm tác động ngoài dự kiến khi được lặp lại với cùng định danh hoặc điều kiện. Không phải mọi thao tác đều cần idempotent; hãy căn cứ vào hợp đồng.

Ví dụ, request tạo đăng ký có khóa idempotency. Gửi cùng request hai lần cần cho kết quả nhất quán và chỉ tạo một đăng ký nếu đó là quy tắc được quy định. Test nên xác minh số bản ghi, trạng thái và phản hồi của lần gửi lại.

### 7.2. Kiểm tra thứ tự sự kiện

Ví dụ hai sự kiện có thể cạnh tranh:

- PaymentConfirmed: thanh toán thành công.
- OrderExpired: đơn hết hạn.

Các thứ tự cần xem xét:

1. PaymentConfirmed đến trước OrderExpired.
2. OrderExpired đến trước PaymentConfirmed.
3. Hai sự kiện đến gần như đồng thời.
4. Một sự kiện được gửi lại.
5. Sự kiện đến sau khi trạng thái cuối đã được ghi nhận.

Kết quả mong đợi cần dựa trên quy tắc ưu tiên và tính nhất quán của hệ thống. Nếu đặc tả chưa nêu cách giải quyết cạnh tranh, ghi nhận câu hỏi cần làm rõ thay vì tự đặt thứ tự.

## 8. Heuristic lỗi, phục hồi và khả năng quan sát

Một chức năng không chỉ cần hoạt động khi mọi phụ thuộc đều khỏe mạnh. Hãy khám phá cách hệ thống phản ứng khi một thành phần lỗi và cách người dùng hoặc vận hành nhận biết, khôi phục.

Câu hỏi gợi ý:

- Nếu API phụ thuộc trả 500, chức năng hiển thị gì?
- Nếu dịch vụ trả timeout nhưng kết quả thực tế đã được ghi nhận thì sao?
- Nếu cơ sở dữ liệu mất kết nối giữa hai bước thì dữ liệu nào được commit?
- Nếu hàng đợi bị dừng, sự kiện có được giữ lại không?
- Nếu retry tiếp tục thất bại, có giới hạn và thông báo rõ không?
- Nếu một bước thất bại sau khi bước trước đã thành công, có rollback hoặc hành động bù không?
- Người vận hành có thể tìm lỗi bằng correlation ID không?
- Log có tránh ghi token, mật khẩu hoặc dữ liệu nhạy cảm không?

### 8.1. Phân biệt lỗi có thể phục hồi và lỗi kết thúc

Một số lỗi chỉ tạm thời, như mất kết nối ngắn. Một số lỗi cần người dùng sửa dữ liệu hoặc yêu cầu hỗ trợ. Hãy xác định hệ thống có retry, cho phép tiếp tục, hủy hay chuyển sang trạng thái lỗi.

Ví dụ: Thanh toán bị timeout. Hệ thống không nên mặc định rằng giao dịch thất bại nếu cổng thanh toán có thể đã thu tiền. Cần kiểm tra cơ chế truy vấn trạng thái, chống ghi nhận trùng và hướng dẫn người dùng rõ ràng.

### 8.2. Quan sát cả kết quả và dấu vết

Bằng chứng có thể gồm:

- Phản hồi API hoặc thông báo giao diện.
- Trạng thái bản ghi trong nguồn dữ liệu có thẩm quyền.
- Lịch sử chuyển trạng thái.
- Sự kiện được phát hoặc nhận.
- Log có mã tương quan.
- Số lượng giao dịch hoặc bản ghi được tạo.
- Kết quả tác vụ nền và thời điểm xử lý.

Chỉ dùng log làm bằng chứng khi log có độ tin cậy và không phải nguồn dữ liệu duy nhất cho trạng thái nghiệp vụ.

## 9. Chuyển câu hỏi heuristic thành test case

Một câu hỏi khám phá chỉ trở thành test case khi xác định được điều kiện, dữ liệu, hành động và kết quả mong đợi.

Có thể dùng mẫu:

1. **Câu hỏi:** Tình huống nào cần điều tra?
2. **Giả định:** Điều gì đang được giả định nhưng chưa được xác minh?
3. **Căn cứ:** Yêu cầu, quy tắc hoặc chủ sở hữu nào xác định hành vi đúng?
4. **Tiền điều kiện:** Trạng thái và dữ liệu ban đầu là gì?
5. **Biến cần thay đổi:** Chỉ thay đổi dữ liệu hoặc sự kiện nào?
6. **Thao tác:** Thực hiện theo trình tự nào?
7. **Quan sát:** Kiểm tra phản hồi, trạng thái và tác động nào?
8. **Kết quả mong đợi:** Điều gì phải đúng hoặc phải bị từ chối?
9. **Bằng chứng:** Lưu dữ liệu, log hoặc kết quả nào?
10. **Truy vết:** Liên kết với yêu cầu, rủi ro hoặc câu hỏi khám phá nào?

### 9.1. Ví dụ: hai người cùng đăng ký chỗ cuối

**Câu hỏi heuristic:** Điều gì xảy ra nếu hai học viên cùng đăng ký khi lớp chỉ còn một chỗ?

- **Mục tiêu:** Kiểm tra tính nhất quán của số chỗ và đăng ký khi có cạnh tranh đồng thời.
- **Căn cứ cần xác nhận:** Mỗi lớp không được vượt quá sức chứa; một học viên không có đăng ký trùng.
- **Tiền điều kiện:** Lớp còn đúng một chỗ; hai học viên đủ điều kiện và chưa đăng ký.
- **Dữ liệu:** Hai tài khoản riêng biệt, cùng chọn một lớp.
- **Bước thực hiện:** Gửi hai request đăng ký gần như đồng thời; ghi nhận phản hồi và trạng thái lưu.
- **Kết quả mong đợi:** Theo quy tắc một chỗ cuối chỉ cấp cho một học viên; số đăng ký không vượt sức chứa; học viên còn lại nhận kết quả hết chỗ hoặc thông báo tương ứng.
- **Assertion:** Chỉ một đăng ký được xác nhận; số chỗ còn lại bằng 0; không có đăng ký trùng hoặc trạng thái xác nhận sai.
- **Bằng chứng:** Hai request ID, phản hồi, bản ghi đăng ký và số chỗ sau xử lý.
- **Rủi ro:** Vượt sức chứa, dữ liệu đăng ký không nhất quán và tranh chấp quyền lợi.

Nếu sản phẩm có cơ chế giữ chỗ tạm thời, cần bổ sung thời hạn giữ, hành vi khi thanh toán thất bại và cách giải phóng chỗ. Những kỳ vọng này phải được xác nhận trong quy tắc nghiệp vụ.

### 9.2. Ví dụ: phản hồi thanh toán bị mất

**Câu hỏi heuristic:** Điều gì xảy ra nếu thanh toán đã thành công ở cổng thanh toán nhưng client không nhận được phản hồi?

- **Mục tiêu:** Xác minh khả năng khôi phục và tránh ghi nhận thanh toán hai lần.
- **Tiền điều kiện:** Đơn ở trạng thái Chờ thanh toán; cổng thanh toán thử nghiệm có thể ghi nhận giao dịch thành công.
- **Thao tác:** Cho cổng thanh toán xử lý thành công, chặn phản hồi về client, sau đó tải lại trang hoặc gửi lại thao tác theo luồng được hỗ trợ.
- **Kết quả mong đợi:** Hệ thống tra cứu hoặc đồng bộ trạng thái giao dịch; đơn không tạo thêm khoản thanh toán; người dùng nhìn thấy trạng thái chính xác.
- **Assertion:** Một giao dịch hợp lệ được liên kết với đơn; trạng thái đơn và thanh toán nhất quán; request lặp không gây thu tiền hoặc ghi nhận trùng.
- **Bằng chứng:** Mã giao dịch, mã idempotency, lịch sử trạng thái và phản hồi sau phục hồi.

## 10. Kết hợp heuristic với kỹ thuật thiết kế test

Heuristic mở rộng câu hỏi; các kỹ thuật thiết kế test giúp chọn dữ liệu và cấu trúc trường hợp có hệ thống.

| Kỹ thuật | Cách kết hợp với heuristic | Ví dụ |
|---|---|---|
| Phân lớp tương đương | Nhóm dữ liệu có hành vi dự kiến giống nhau | Tài khoản hoạt động, bị khóa, chưa xác minh |
| Giá trị biên | Chuyển câu hỏi về ngưỡng thành dữ liệu sát biên | Còn 1 chỗ, còn 0 chỗ, số người đăng ký đồng thời |
| Bảng quyết định | Liệt kê điều kiện và hành động khi nhiều điều kiện kết hợp | Tài khoản, số chỗ, thanh toán và thời hạn |
| Chuyển trạng thái | Khám phá sự kiện đúng thứ tự, sai thứ tự và lặp | Chờ thanh toán → Đã thanh toán → Hủy |
| Pairwise / t-way | Chọn tương tác giữa nhiều tham số | Trình duyệt, vai trò, phương thức thanh toán |
| Kiểm thử theo rủi ro | Ưu tiên câu hỏi có tác động cao | Thanh toán trùng, vượt sức chứa, lộ dữ liệu |

### 10.1. Từ câu hỏi sang lớp tương đương

Câu hỏi “Điều gì xảy ra khi tài khoản không thể đăng ký?” có thể được phân rã thành các lớp khác nhau:

- Tài khoản bị khóa.
- Tài khoản chưa xác minh.
- Tài khoản đã đăng ký lớp đó.
- Tài khoản thiếu điều kiện tiên quyết.
- Tài khoản không thuộc nhóm được phép.

Không gộp các lớp này nếu hành vi hoặc thông báo khác nhau. Mỗi lớp cần một đại diện và kết quả mong đợi theo quy tắc.

### 10.2. Từ câu hỏi sang giá trị biên

Câu hỏi “Điều gì xảy ra khi lớp gần đầy?” gợi ý kiểm tra:

- Còn 2 chỗ.
- Còn 1 chỗ.
- Còn 0 chỗ.
- Số người đăng ký bằng sức chứa.
- Request đồng thời tại thời điểm còn một chỗ.

Giá trị biên kiểm tra giới hạn đơn; trường hợp đồng thời kiểm tra tương tác giữa trạng thái và thời gian. Đây là hai mục tiêu khác nhau.

### 10.3. Từ câu hỏi sang bảng quyết định

Giả sử đăng ký chỉ được xác nhận khi tài khoản hợp lệ, còn chỗ và đã thanh toán:

| Tài khoản hợp lệ | Còn chỗ | Đã thanh toán | Hành động dự kiến |
|---|---|---|---|
| Có | Có | Có | Xác nhận đăng ký |
| Không | Có | Có | Từ chối theo quy tắc tài khoản |
| Có | Không | Có | Từ chối hoặc xử lý danh sách chờ theo chính sách |
| Có | Có | Không | Giữ ở trạng thái chờ thanh toán |
| Không | Không | Không | Áp dụng quy tắc ưu tiên đã xác định |

Bảng này là ví dụ rút gọn. Khi có nhiều điều kiện hoặc thứ tự ưu tiên, cần mở rộng bảng và xác nhận các tổ hợp khả thi. Heuristic giúp tìm câu hỏi; bảng quyết định giúp đảm bảo các quy tắc kết hợp được xem xét.

### 10.4. Từ câu hỏi sang chuyển trạng thái

Một câu hỏi về việc hủy sau thanh toán có thể trở thành chuỗi:

- Chờ thanh toán → Đã thanh toán.
- Đã thanh toán → Yêu cầu hủy.
- Yêu cầu hủy → Đã hủy hoặc Chờ hoàn tiền.
- Chờ hoàn tiền → Đã hoàn tiền.

Cần hỏi thêm: hủy hai lần thì sao, hoàn tiền thất bại thì sao, callback thanh toán đến muộn thì sao? Mô hình trạng thái giúp biểu diễn các đường đi và xác định chuyển tiếp hợp lệ.

## 11. Ưu tiên câu hỏi theo rủi ro

Một buổi khám phá có giới hạn thời gian không thể trả lời mọi câu hỏi. Hãy chọn câu hỏi theo khả năng xảy ra lỗi và mức ảnh hưởng.

Có thể đánh giá:

- **Tác động:** lỗi ảnh hưởng tiền, dữ liệu, quyền, an toàn hoặc uy tín ở mức nào?
- **Khả năng:** điều kiện gây lỗi có thường xảy ra không?
- **Phơi nhiễm:** bao nhiêu người dùng hoặc quy trình có thể gặp?
- **Khả năng phát hiện:** lỗi có dễ được phát hiện trước khi gây hậu quả không?
- **Độ mới và phức tạp:** chức năng mới, tích hợp mới hoặc thay đổi lớn đến đâu?
- **Lịch sử:** khu vực này đã từng có lỗi tương tự chưa?

Ví dụ bảng ưu tiên:

| Câu hỏi khám phá | Tác động | Khả năng | Ưu tiên gợi ý |
|---|---|---|---|
| Hai người cùng lấy chỗ cuối | Cao | Trung bình | Cao |
| Thanh toán thành công nhưng phản hồi mất | Cao | Trung bình | Cao |
| Tên hiển thị có emoji | Thấp đến trung bình | Trung bình | Trung bình |
| Màu biểu tượng khác nhẹ ở trình duyệt cũ | Thấp | Thấp | Thấp |

Mức ưu tiên là gợi ý, cần điều chỉnh theo sản phẩm và dữ liệu thực tế. Không bỏ qua khả năng truy cập, bảo mật hoặc yêu cầu tuân thủ chỉ vì một ước lượng xác suất thấp.

### 11.1. Dùng ma trận rủi ro để quyết định độ sâu

- Rủi ro cao: kiểm tra luồng thành công, lỗi, phục hồi, thao tác lặp và tương tác.
- Rủi ro trung bình: kiểm tra lớp tương đương chính, giá trị biên và các nhánh phổ biến.
- Rủi ro thấp: chọn đại diện phù hợp và ghi nhận giới hạn khám phá.

Khi một heuristic tạo ra nhiều câu hỏi, nhóm có thể gom câu hỏi cùng nguyên nhân và chọn test có khả năng phân biệt nhiều giả thuyết. Nhưng không gộp các câu hỏi nếu chúng cần dữ liệu, oracle hoặc trạng thái ban đầu khác nhau.

## 12. Thực hiện exploratory testing có định hướng

Exploratory testing kết hợp học hỏi, thiết kế test và thực thi trong cùng một hoạt động. Người kiểm thử không chỉ chạy một kịch bản viết sẵn; họ quan sát phản hồi, hình thành giả thuyết, điều chỉnh hướng khám phá và ghi lại phát hiện.

Một buổi exploratory testing nên có charter (nhiệm vụ khám phá) rõ:

- **Mục tiêu:** khu vực hoặc rủi ro cần khám phá.
- **Phạm vi:** chức năng, vai trò, môi trường và loại dữ liệu.
- **Heuristic:** các góc nhìn hoặc câu hỏi sẽ sử dụng.
- **Thời lượng:** khoảng thời gian dự kiến.
- **Oracle:** nguồn xác định kết quả đúng.
- **Bằng chứng:** dữ liệu, ảnh chụp, log hoặc mã giao dịch cần lưu.
- **Điều kiện dừng:** hết thời gian, đạt mục tiêu, môi trường không còn tin cậy hoặc phát hiện lỗi cần điều tra.

Ví dụ charter:

**Charter EX-REG-01 — Khám phá đăng ký lớp gần đầy**

- **Mục tiêu:** Tìm lỗi về sức chứa và đăng ký trùng.
- **Phạm vi:** API đăng ký lớp và trang xác nhận.
- **Vai trò:** Hai học viên hợp lệ.
- **Heuristic:** Data, Interfaces, Time, Interruption và CRUD.
- **Câu hỏi:** Hai request đồng thời; gửi lại request; mất phản hồi; hủy sau khi giữ chỗ.
- **Oracle:** Quy tắc sức chứa, chính sách idempotency và mô hình trạng thái đăng ký.
- **Bằng chứng:** Request ID, phản hồi, bản ghi đăng ký, số chỗ và lịch sử trạng thái.
- **Thời lượng:** 45 phút.

### 12.1. Ghi chú trong khi khám phá

Ghi lại:

- Hành động đã thực hiện.
- Dữ liệu và trạng thái trước khi thực hiện.
- Phản hồi và trạng thái sau đó.
- Câu hỏi hoặc giả thuyết mới.
- Bằng chứng có thể tái hiện.
- Kết quả đã xác minh và điều còn chưa rõ.
- Test case cần chuyển thành regression test.

Không cần ghi mọi cú nhấp chuột nếu không có giá trị. Tập trung vào những hành động và quan sát giúp người khác hiểu, tái hiện và đánh giá phát hiện.

### 12.2. Phân biệt phát hiện, giả thuyết và lỗi xác nhận

Trong khám phá, có thể gặp hành vi bất ngờ nhưng chưa đủ bằng chứng để kết luận là lỗi.

| Loại ghi nhận | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Quan sát | Hệ thống đã phản hồi theo cách cụ thể | Lưu bằng chứng |
| Giả thuyết | Có khả năng hành vi vi phạm quy tắc | Tạo phép thử phân biệt |
| Câu hỏi yêu cầu | Đặc tả chưa xác định kỳ vọng | Làm rõ với chủ sở hữu |
| Lỗi có thể tái hiện | Hành vi sai theo oracle đã xác nhận | Ghi bug và test hồi quy |
| Rủi ro chưa kiểm tra | Chưa đủ thời gian hoặc điều kiện | Ghi vào danh sách còn lại |

Cách phân loại này giúp báo cáo khám phá trung thực và tránh biến một phỏng đoán thành kết luận.

## 13. Chuyển phát hiện khám phá thành test hồi quy

Một lỗi được tìm thấy trong exploratory testing nên được chuyển thành test có thể chạy lại khi phù hợp. Test hồi quy cần giữ lại điều kiện làm lỗi xuất hiện và assertion chứng minh lỗi đã được sửa.

Các bước:

1. Tái hiện lỗi bằng dữ liệu và trạng thái tối thiểu.
2. Xác định yêu cầu hoặc quy tắc bị vi phạm.
3. Ghi lại chuỗi thao tác và điều kiện môi trường cần thiết.
4. Viết expected result có căn cứ.
5. Tạo test tự động hoặc thủ công phù hợp với lớp kiểm thử.
6. Chạy test trước khi sửa để xác nhận nó phát hiện lỗi nếu có thể.
7. Chạy lại sau khi sửa và xác nhận kết quả.
8. Liên kết test với mã lỗi, yêu cầu và rủi ro.

Nếu không thể tự động hóa do phụ thuộc môi trường hoặc thao tác khó mô phỏng, hãy giữ kịch bản thủ công có thể tái hiện và nêu rõ giới hạn.

## 14. Tránh sử dụng heuristic một cách máy móc

Heuristic có thể làm bộ câu hỏi dài nhưng không có trọng tâm nếu áp dụng như checklist bắt buộc cho mọi chức năng.

Những dấu hiệu sử dụng máy móc:

- Mọi chức năng đều nhận cùng một danh sách test mà không xét bối cảnh.
- Câu hỏi không liên quan đến dữ liệu, trạng thái hoặc kiến trúc thực tế.
- Tạo test cho hành vi không được phép hoặc không thể xảy ra.
- Đặt expected result theo cảm tính.
- Chỉ ghi số lượng câu hỏi mà không ghi kết quả khám phá.
- Lặp lại cùng một test dưới nhiều tên.
- Bỏ qua rủi ro lớn vì không xuất hiện trong danh sách heuristic.

Cách sử dụng tốt:

- Chọn vài góc nhìn phù hợp với chức năng.
- Dựa vào kiến trúc, người dùng và dữ liệu thực tế để điều chỉnh.
- Hỏi “điều gì có thể sai?” rồi kiểm tra bằng oracle.
- Ghi giả định chưa được xác nhận.
- Ưu tiên câu hỏi có khả năng phân biệt hành vi đúng và sai.
- Dừng hoặc đổi hướng khi câu hỏi không còn tạo thêm thông tin.

## 15. Mẫu câu hỏi heuristic theo chủ đề

Có thể dùng bảng dưới đây làm điểm bắt đầu và bổ sung câu hỏi riêng theo sản phẩm.

| Chủ đề | Câu hỏi gợi ý |
|---|---|
| Dữ liệu | Thiếu, rỗng, null, trùng, sai thứ tự hoặc quá lớn thì sao? |
| Biên | Ngay dưới, đúng tại và ngay trên giới hạn có hành vi gì? |
| Quyền | Người dùng không có quyền có thể gọi trực tiếp API không? |
| Trạng thái | Hành động có được phép ở mọi trạng thái không? |
| Thời gian | Hết hạn, đổi ngày hoặc sự kiện đến muộn ảnh hưởng thế nào? |
| Lặp | Gửi lại hoặc nhấn nhiều lần có tạo tác động trùng không? |
| Đồng thời | Hai người cập nhật cùng dữ liệu thì kết quả ra sao? |
| Tích hợp | Dịch vụ phụ thuộc chậm, lỗi hoặc trả dữ liệu sai thì sao? |
| Gián đoạn | Mất mạng hoặc restart ở từng điểm thì phục hồi thế nào? |
| Tương thích | Dữ liệu hoặc client phiên bản cũ có còn được hỗ trợ không? |
| Khả năng truy cập | Người dùng chỉ dùng bàn phím hoặc công nghệ hỗ trợ có hoàn tất được không? |
| Quan sát | Có đủ bằng chứng để truy vết lỗi mà không lộ dữ liệu nhạy cảm không? |
| Khôi phục | Có thể thử lại, hủy hoặc tiếp tục mà không làm sai dữ liệu không? |
| Vận hành | Triển khai, cấu hình, sao lưu và phục hồi ảnh hưởng ra sao? |

### 15.1. Mẫu chuyển câu hỏi thành test

| Trường | Nội dung cần ghi |
|---|---|
| Question ID | Mã câu hỏi heuristic |
| Heuristic | Góc nhìn đã dùng, ví dụ Data hoặc Time |
| Câu hỏi | Tình huống cần điều tra |
| Giả định | Điều chưa được xác minh |
| Requirement / Rule | Nguồn xác định expected result |
| Risk | Tác động nếu xảy ra lỗi |
| Preconditions | Trạng thái và dữ liệu ban đầu |
| Input / Event | Dữ liệu và sự kiện |
| Steps | Thao tác có thể tái hiện |
| Expected result | Kết quả có căn cứ |
| Assertions | Thuộc tính cần kiểm tra |
| Evidence | Log, phản hồi, bản ghi hoặc ảnh |
| Follow-up | Test hồi quy, câu hỏi cần làm rõ hoặc rủi ro còn lại |

## 16. Đánh giá độ bao phủ của hoạt động khám phá

Không đo hiệu quả exploratory testing chỉ bằng số câu hỏi hoặc số test case được tạo. Hãy đánh giá những khu vực và rủi ro nào đã được xem xét, điều gì đã được xác minh và điều gì còn chưa rõ.

Có thể theo dõi:

- Các góc nhìn SFDIPOT đã được áp dụng.
- Các tour đã hoàn thành.
- Vai trò và trạng thái đã khám phá.
- Các lớp dữ liệu và giá trị biên đã thử.
- Các chuyển tiếp và thứ tự sự kiện đã kiểm tra.
- Các lỗi và câu hỏi yêu cầu được phát hiện.
- Các test hồi quy được tạo.
- Rủi ro còn lại và lý do chưa kiểm tra.

Một phiên khám phá có thể không tìm thấy lỗi nhưng vẫn có giá trị nếu nó xác minh được giả thuyết quan trọng và lưu bằng chứng. Ngược lại, tìm thấy nhiều lỗi nhỏ không có nghĩa các rủi ro lớn đã được bao phủ.

### 16.1. Báo cáo kết quả khám phá

Báo cáo ngắn nên gồm:

- Mục tiêu và phạm vi.
- Môi trường và dữ liệu chính.
- Heuristic và tour đã dùng.
- Những câu hỏi đã trả lời.
- Phát hiện và bằng chứng.
- Test hồi quy được đề xuất.
- Giả định hoặc yêu cầu cần làm rõ.
- Rủi ro còn lại.
- Giới hạn của phiên khám phá.

## 17. Quy trình thực hành

Có thể áp dụng quy trình sau cho một chức năng mới hoặc khu vực có nhiều lỗi:

1. **Hiểu chức năng:** đọc yêu cầu, luồng, vai trò, dữ liệu và phụ thuộc.
2. **Xác định rủi ro:** chọn các tác động cần ưu tiên.
3. **Chọn heuristic:** dùng SFDIPOT, CRUD, tour hoặc câu hỏi phù hợp.
4. **Tạo câu hỏi:** viết câu hỏi cụ thể về dữ liệu, trạng thái, thời gian, quyền, lỗi và tương tác.
5. **Xác nhận oracle:** tìm yêu cầu hoặc chủ sở hữu xác định hành vi đúng.
6. **Chọn kỹ thuật thiết kế:** phân lớp, biên, bảng quyết định, trạng thái hoặc t-way.
7. **Viết charter:** xác định mục tiêu, phạm vi, thời lượng và bằng chứng.
8. **Thực thi khám phá:** quan sát, hình thành giả thuyết và điều chỉnh hướng đi.
9. **Ghi nhận:** lưu hành động, kết quả, lỗi, giả định và rủi ro chưa kiểm tra.
10. **Tạo test hồi quy:** chuyển các phát hiện có giá trị thành test có thể chạy lại.
11. **Truy vết:** liên kết câu hỏi, test, yêu cầu và rủi ro.
12. **Rà soát:** đánh giá phạm vi, giới hạn và bước khám phá tiếp theo.

### 17.1. Checklist trước khi kết thúc phiên

- Mục tiêu khám phá có rõ không?
- Câu hỏi có liên quan đến chức năng và rủi ro không?
- Expected result có oracle hoặc căn cứ không?
- Đã xem xét dữ liệu, quyền, trạng thái, thời gian và phụ thuộc phù hợp chưa?
- Có thử các thao tác lặp, sai thứ tự hoặc gián đoạn khi rủi ro yêu cầu không?
- Dữ liệu và bước thực hiện có thể tái hiện không?
- Đã phân biệt quan sát, giả thuyết, câu hỏi yêu cầu và lỗi xác nhận chưa?
- Phát hiện có bằng chứng đủ để điều tra không?
- Lỗi đáng chú ý đã được chuyển thành test hồi quy chưa?
- Rủi ro chưa kiểm tra đã được ghi lại chưa?

## 18. Những sai sót thường gặp

**Coi heuristic là đặc tả:** Heuristic chỉ gợi ý câu hỏi. Hãy lấy expected result từ yêu cầu hoặc xác nhận với chủ sở hữu.

**Dùng danh sách câu hỏi giống nhau cho mọi chức năng:** Câu hỏi có thể không liên quan đến bối cảnh. Hãy chọn góc nhìn theo kiến trúc, dữ liệu và rủi ro.

**Chỉ khám phá luồng thành công:** Lỗi thường xuất hiện ở thao tác lặp, gián đoạn, sai thứ tự và phục hồi. Hãy thêm các tình huống đó khi có căn cứ.

**Không ghi lại dữ liệu và trạng thái:** Phát hiện không thể tái hiện sẽ khó xác minh và sửa. Hãy lưu tiền điều kiện, đầu vào, sự kiện và bằng chứng.

**Đặt kỳ vọng theo cảm tính:** Hành vi bất ngờ chưa chắc là lỗi nếu chưa có quy tắc. Hãy phân biệt giả thuyết với lỗi đã xác nhận.

**Chỉ đếm số test được tạo:** Số lượng không chứng minh phạm vi hoặc chất lượng. Hãy ghi câu hỏi đã trả lời, rủi ro được kiểm tra và khoảng trống còn lại.

**Bỏ qua quyền và dữ liệu người khác:** Một thao tác hợp lệ với chủ sở hữu có thể không hợp lệ với người dùng khác. Hãy khám phá phạm vi quyền và truy cập trực tiếp.

**Không xem xét thời gian và đồng thời:** Một luồng tuần tự có thể đúng trong khi hai request cạnh tranh tạo dữ liệu sai. Hãy kiểm tra cạnh tranh khi tài nguyên hoặc trạng thái dùng chung.

**Không chuyển phát hiện thành hồi quy:** Lỗi đã tìm thấy có thể tái xuất hiện nếu không có test bảo vệ. Hãy chuyển phát hiện có giá trị thành test có thể chạy lại.

**Không ghi rủi ro còn lại:** Người đọc có thể hiểu nhầm rằng toàn bộ chức năng đã được khám phá. Hãy nêu rõ phạm vi và giới hạn.

## Kết luận

Heuristic giúp người kiểm thử mở rộng góc nhìn và đặt câu hỏi về dữ liệu, chức năng, giao diện, nền tảng, vận hành, thời gian, quyền, trạng thái và gián đoạn. SFDIPOT, CRUD và các tour cung cấp điểm khởi đầu để tìm tình huống ít được chú ý; exploratory charter giúp giữ hoạt động có mục tiêu; các kỹ thuật phân lớp, giá trị biên, bảng quyết định và chuyển trạng thái giúp biến câu hỏi thành test case cụ thể. Khi expected result có căn cứ, dữ liệu và bước thực hiện có thể tái hiện, phát hiện có bằng chứng và rủi ro còn lại được ghi rõ, hoạt động khám phá sẽ đóng góp trực tiếp vào thiết kế test và khả năng truy vết của bộ kiểm thử.

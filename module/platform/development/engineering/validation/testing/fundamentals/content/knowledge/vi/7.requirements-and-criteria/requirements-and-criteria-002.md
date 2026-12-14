# Nhận diện yêu cầu mơ hồ, thiếu điều kiện hoặc mâu thuẫn

> **Chương: Yêu cầu và tiêu chí** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Kiểm thử hiệu quả bắt đầu trước khi chạy phần mềm: người kiểm thử phải hiểu **hệ thống cần làm gì, trong điều kiện nào và làm sao biết kết quả đúng**. Một yêu cầu mơ hồ, thiếu điều kiện hoặc mâu thuẫn có thể dẫn tới mã nguồn khác với mong đợi, test case không có kết quả chuẩn, tranh cãi khi nghiệm thu và defect lọt tới sản phẩm bàn giao. Bài học này hướng dẫn nhận diện những vấn đề đó, đặt câu hỏi làm rõ và chuyển yêu cầu thành tiêu chí có thể kiểm chứng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **yêu cầu mơ hồ**, **yêu cầu thiếu điều kiện** và **các yêu cầu mâu thuẫn**, kể cả khi chúng cùng tồn tại trong một câu.
2. Tìm dấu hiệu không rõ nghĩa về đối tượng, hành động, phạm vi, thời gian, đơn vị, giá trị biên, phân quyền và điều kiện ngoại lệ.
3. Phát hiện hai quy tắc không thể đồng thời thỏa mãn trong **cùng một tình huống**, và phân biệt xung đột thực sự với khác biệt do phạm vi hoặc phiên bản.
4. Đặt câu hỏi trung lập với người quyết định nghiệp vụ; ghi nhận quyết định thay vì tự ý sửa ý nghĩa yêu cầu.
5. Viết lại yêu cầu dưới dạng **điều kiện → hành vi → kết quả quan sát được**, thiết kế tiêu chí chấp nhận, test case, dữ liệu thử và test oracle.
6. Liên kết yêu cầu với verification, validation, rủi ro, mức độ ưu tiên kiểm thử và quyết định bàn giao.

## 2. Một yêu cầu “kiểm thử được” cần những gì?

**Yêu cầu (requirement)** mô tả nhu cầu, khả năng hoặc ràng buộc mà giải pháp phải đáp ứng. Nó có thể là yêu cầu nghiệp vụ, yêu cầu người dùng, yêu cầu chức năng hoặc phi chức năng. **Tiêu chí chấp nhận (acceptance criteria)** làm rõ những tình huống và kết quả để các bên thống nhất cách xác định yêu cầu đã được đáp ứng.

Chẳng hạn, “Ứng dụng phải tìm kiếm nhanh” nêu kỳ vọng hữu ích, nhưng chưa đủ để test vì không biết:

- Tìm kiếm **đối tượng nào** và theo trường dữ liệu nào?
- Với **bao nhiêu bản ghi**, bao nhiêu người dùng đồng thời và môi trường nào?
- “Nhanh” là tối đa **bao nhiêu thời gian**, đo từ lúc nào tới lúc nào?
- Tỷ lệ yêu cầu phải đạt ngưỡng và cách xử lý request lỗi là gì?
- Ai là người sử dụng và trong công việc nào?

Khi được làm rõ, một tiêu chí có thể là: “Với tập dữ liệu thử gồm 100.000 sản phẩm và cấu hình hiệu năng được thống nhất, **95%** yêu cầu tìm kiếm hợp lệ hoàn tất trong **không quá 800 ms**, đo tại ranh giới API trong bài thử tải định nghĩa sẵn.” Những số này **chỉ là ví dụ minh họa**, không phải chuẩn áp dụng chung; chủ sở hữu sản phẩm và nhóm kỹ thuật phải phê duyệt mục tiêu.

Một yêu cầu chất lượng tốt thường có các thuộc tính sau:

| Thuộc tính | Câu hỏi kiểm tra | Ví dụ vấn đề |
| --- | --- | --- |
| **Rõ ràng, ít cách hiểu** | Hai người đọc có xác định cùng hành vi không? | “Tự động gửi thông báo khi thích hợp” |
| **Đầy đủ trong phạm vi** | Đã biết tác nhân, điều kiện, dữ liệu, ngoại lệ và kết quả chưa? | Chỉ mô tả trường hợp đăng nhập thành công |
| **Nhất quán** | Có quy tắc nào trái với quy tắc khác trong cùng hoàn cảnh không? | Một nơi “cấm đặt trùng”, nơi khác “cho phép đặt trùng” |
| **Có thể xác minh** | Có kết quả quan sát hoặc phương pháp đánh giá khách quan không? | “Giao diện phải đẹp” không có tiêu chí quan sát |
| **Khả thi và có ranh giới** | Quy tắc có thể thực hiện với công nghệ, quyền, thời gian và ngân sách không? | “Không bao giờ xảy ra bất kỳ lỗi nào” |
| **Truy vết được** | Có ID, nguồn quyết định, phiên bản và quan hệ tới test không? | Không rõ lý do và người phê duyệt một thay đổi |
| **Phù hợp nhu cầu** | Người dùng có thực sự giải quyết được công việc bằng hành vi này không? | Tìm đơn đúng theo mã, nhưng nhân viên thường không có mã |

**Verification** hỏi “Giải pháp có thỏa yêu cầu đã xác định không?”; **validation** hỏi “Những yêu cầu và giải pháp ấy có đáp ứng đúng nhu cầu sử dụng không?”. Một đặc tả **rất rõ** vẫn có thể không phù hợp nhu cầu; ngược lại, một nhu cầu thực tế đúng nhưng được viết **mơ hồ** vẫn khó triển khai và kiểm chứng.

## 3. Ba nhóm vấn đề cần nhận diện

### 3.1. Mơ hồ (ambiguity): một câu có nhiều cách hiểu hợp lý

Yêu cầu mơ hồ không chỉ là câu văn khó đọc. Vấn đề nằm ở chỗ **hai cách giải thích khác nhau đều có vẻ phù hợp với câu chữ**, nhưng tạo ra hành vi hoặc test khác nhau.

| Dấu hiệu | Ví dụ mơ hồ | Những cách hiểu có thể khác nhau | Câu hỏi làm rõ |
| --- | --- | --- | --- |
| **Từ định tính** | “Hệ thống phản hồi nhanh.” | Dưới 500 ms hay 5 giây? | Đo chỉ số nào, ngưỡng bao nhiêu và trong điều kiện nào? |
| **Lượng từ không rõ** | “Hầu hết người dùng được hỗ trợ.” | 70%, 90% hay 99%? | Nhóm người dùng nào, tỷ lệ mục tiêu nào? |
| **Đại từ/tham chiếu** | “Khi nhân viên sửa đơn của khách, hệ thống gửi thông báo cho họ.” | “Họ” là nhân viên hay khách? | Gửi cho ai, qua kênh nào? |
| **Từ chỉ thời điểm** | “Gửi email ngay sau khi thanh toán.” | Khi người dùng bấm nút, cổng thanh toán xác nhận, hay đối soát xong? | Sự kiện kích hoạt chính xác là gì, thời hạn xử lý bao lâu? |
| **Đơn vị và cách làm tròn** | “Giảm 10% cho đơn lớn hơn 500.” | 500 VND/nghìn VND/USD? Trước hay sau thuế? | Đơn vị, cơ sở tính, quy tắc làm tròn? |
| **Phạm vi định ngữ** | “Nhân viên có quyền sửa tất cả đơn chưa giao và hủy.” | “Chưa giao” chỉ áp dụng sửa, hay cả hủy? | Động từ nào áp dụng cho từng trạng thái? |
| **Toán tử biên** | “Đơn từ 500.000 được miễn phí.” | Bao gồm đúng 500.000 không? | Dùng `>=` hay `>`, tính trước hay sau giảm? |
| **Từ ngữ không thống nhất** | “Đơn hoàn tất” ở màn hình A, “đơn đóng” ở API B. | Cùng trạng thái hay hai trạng thái? | Có từ điển thuật ngữ và ánh xạ trạng thái không? |

Ví dụ “Hệ thống hiển thị **đơn hàng gần nhất**” cũng rất mơ hồ: gần nhất theo **ngày tạo**, **ngày thanh toán**, **ngày cập nhật**, hay đơn được giao gần nhất? Nếu hai đơn có cùng thời điểm, phải sắp xếp phụ bằng tiêu chí nào? Không có câu trả lời, hai cách hiện thực khác nhau có thể đều “đúng” theo những cách đọc khác nhau.

**Cách xử lý:** liệt kê ít nhất hai cách hiểu dẫn tới kết quả khác nhau; cung cấp **một dữ liệu cụ thể để phân biệt**; nhờ người có thẩm quyền quyết định rồi cập nhật nguồn yêu cầu. Không tự xem một cách hiểu là mặc định chỉ vì “thường các hệ thống làm vậy”.

### 3.2. Thiếu điều kiện (incompleteness): chưa mô tả tình huống hoặc quy tắc cần thiết

Một yêu cầu có thể **rõ ràng với đường đi thuận lợi** nhưng chưa đủ để thực hiện hay kiểm thử các tình huống quan trọng.

> “Khi người dùng nhập đúng mã giảm giá, hệ thống trừ 10% tổng tiền.”

Câu trên chưa giải đáp: ai được dùng mã; mã áp dụng cho mặt hàng nào; giới hạn thời gian; có dùng lại không; áp dụng trước hay sau thuế/phí; làm tròn ra sao; giỏ trống xử lý thế nào; nếu mã hết hạn trong lúc xác nhận thì sao; nếu dịch vụ áp mã lỗi thì có tạo đơn không?

Một cách rà soát có hệ thống là kiểm tra:

| Nhóm điều kiện | Cần hỏi | Lỗi có thể lọt nếu thiếu |
| --- | --- | --- |
| **Tác nhân và quyền** | Ai được thực hiện? Phải đăng nhập/đủ vai trò không? | Người không có quyền xem hoặc sửa dữ liệu |
| **Tiền điều kiện** | Trạng thái dữ liệu, cấu hình và phụ thuộc trước thao tác là gì? | Xác nhận đơn khi giỏ trống hoặc mã hết hạn |
| **Sự kiện kích hoạt** | Khi bấm nút, khi nhận callback hay khi giao dịch đã được chốt? | Gửi thông báo hoặc thu tiền trùng |
| **Miền dữ liệu và giới hạn** | Cho phép giá trị nào, đơn vị gì, biên có bao gồm không? | Giá trị âm, tràn số, sai điều kiện bằng ngưỡng |
| **Ngoại lệ và kết quả từ chối** | Nếu dữ liệu sai, hết hạn, không tìm thấy, mất kết nối? | Trả thông báo sai, ghi dữ liệu dang dở |
| **Trạng thái và chuyển trạng thái** | Tác vụ đã hoàn tất, hủy, chờ xử lý, bị thực hiện lại? | Hủy đơn đã giao hoặc trừ tiền lần hai |
| **Thứ tự và đồng thời** | Hai yêu cầu cùng lúc, thao tác lặp, retry? | Đặt vượt tồn kho, cập nhật mất dữ liệu |
| **Thời gian, múi giờ và hiệu năng** | Thời điểm nào, theo đồng hồ nào, hạn chót nào? | Sai khi chuyển ngày, test không tái hiện được |
| **Hậu điều kiện và tác động phụ** | Giá trị nào được lưu, sự kiện nào phát, có rollback không? | API báo thành công nhưng DB chưa cập nhật |
| **Ranh giới hệ thống** | UI, API, dịch vụ ngoài và dữ liệu liên quan cùng chịu quy tắc gì? | Chặn trên UI nhưng API vẫn cho thực hiện |

**Không phải mọi câu yêu cầu đều cần nhồi tất cả điều kiện vào một đoạn văn.** Có thể viện dẫn rõ một quy tắc chung hoặc yêu cầu khác. Điều cốt lõi là thông tin phải **tồn tại, có thẩm quyền, nhất quán và truy vết được**.

### 3.3. Mâu thuẫn (inconsistency): hai quy tắc đòi hỏi kết quả không thể cùng đúng

Hai yêu cầu thực sự mâu thuẫn khi có **ít nhất một tình huống thuộc phạm vi chung** mà thực hiện yêu cầu này sẽ vi phạm yêu cầu kia.

Ví dụ:

- **R-A:** “Không cho phép đặt phòng trùng thời gian với lịch đã xác nhận.”
- **R-B:** “Đối với cuộc họp khẩn, hệ thống vẫn cho xác nhận đặt phòng dù trùng lịch đã xác nhận.”

Với cuộc họp khẩn có thời gian trùng một lịch đã xác nhận, R-A yêu cầu **từ chối**, còn R-B yêu cầu **chấp nhận**. Hai quy tắc không thể đồng thời thỏa nếu không có **ngoại lệ/ưu tiên đã được phê duyệt** hoặc thiết kế khác như chọn phòng thay thế.

Để xác định một xung đột có thật, hỏi ba câu:

1. **Cùng đối tượng và phạm vi?** Cùng phòng, cùng loại người dùng, cùng thao tác và cùng phiên bản chính sách?
2. **Điều kiện có thể đồng thời xảy ra?** Có dữ liệu cụ thể làm cả hai quy tắc áp dụng?
3. **Kết quả có loại trừ nhau?** Một quy tắc yêu cầu chấp nhận, quy tắc kia yêu cầu từ chối trong cùng tình huống?

Nếu khác phạm vi, đó có thể là **ngoại lệ hợp lệ** chứ không phải mâu thuẫn. Ví dụ “người dùng thường không được xem hồ sơ người khác” và “quản trị viên có quyền được xem hồ sơ theo nhiệm vụ” có thể cùng đúng khi vai trò/phạm vi đã được định nghĩa. Nhưng không thể **tự suy đoán** một ngoại lệ chưa được người chịu trách nhiệm chấp thuận.

| Dạng xung đột | Ví dụ | Điều cần đối chiếu |
| --- | --- | --- |
| **Quy tắc nghiệp vụ** | “Không giảm giá quá 20%” và “Mã VIP giảm 30%” | Phạm vi và thứ tự áp dụng ngoại lệ |
| **Phân quyền** | “Chỉ chủ đơn được hủy” và “Nhân viên hỗ trợ hủy mọi đơn” | Vai trò, trạng thái, ủy quyền, nhật ký |
| **Giá trị / đơn vị** | “Timeout 5 giây” và “Timeout 10 giây” | Cùng API, loại timeout, môi trường? |
| **Trạng thái** | “Đơn đã giao không thể hủy” và “Cho hủy mọi đơn trong 24 giờ” | Nếu giao trước 24 giờ thì quy tắc nào thắng? |
| **Phi chức năng** | “Mọi request tối đa 100 ms” và “Phải chờ xử lý đồng bộ của dịch vụ có SLA 2 giây” | Cùng điểm đo, tỷ lệ request, kiến trúc và khả thi? |
| **Phiên bản tài liệu** | Đặc tả cũ ngưỡng 500.000, tài liệu mới 600.000 | Ngày hiệu lực, nguồn chuẩn, phiên bản phát hành |

**Một số mâu thuẫn là mâu thuẫn ngữ nghĩa; số khác là mâu thuẫn về tính khả thi.** Cần đưa bằng chứng, phạm vi và các phương án xử lý cho người có trách nhiệm ra quyết định.

## 4. Phân biệt ba dạng bằng cùng một ví dụ

Xét câu: “**Nhân viên có thể hủy đơn gần đây, trừ khi đơn đã hoàn tất, và luôn được hủy trong vòng 24 giờ.**”

| Loại vấn đề | Dấu hiệu trong câu | Câu hỏi quan trọng |
| --- | --- | --- |
| **Mơ hồ** | “Gần đây” theo ngày tạo hay ngày thanh toán? “Hoàn tất” là đã giao hay đã thanh toán? | Cần định nghĩa thuật ngữ và mốc thời gian. |
| **Thiếu điều kiện** | Không nói ai được hủy đơn của ai, cách tính 24 giờ, trạng thái chờ hoàn tiền, hậu điều kiện. | Có quyền gì, quy tắc nào áp dụng khi hoàn tiền đang xử lý? |
| **Có thể mâu thuẫn** | “Không hủy nếu hoàn tất” nhưng “luôn được hủy trong 24 giờ”. | Nếu đơn vừa hoàn tất sau 2 giờ thì được hủy hay không? |

Một câu có thể mắc **cả ba** nhóm vấn đề. Khi ghi nhận, nên tạo những mục cần làm rõ riêng, nêu **tình huống minh họa** và **tác động tới test** cho từng mục. Việc gắn nhãn chỉ hỗ trợ xử lý; mục đích là đạt được **hành vi thống nhất và kiểm chứng được**.

## 5. Ví dụ xuyên suốt: hệ thống đặt phòng họp

Phần còn lại dùng một sản phẩm **giả định**: nhân viên công ty đặt phòng họp qua giao diện hoặc API. Các chính sách, vai trò, thời gian và số liệu trong bài **chỉ phục vụ học tập**, không phải quy định của một doanh nghiệp cụ thể.

### 5.1. Tập yêu cầu ban đầu có vấn đề

Nhóm nhận những câu sau từ nhiều bên:

| ID gốc | Nội dung nhận được |
| --- | --- |
| RAW-01 | “Mọi nhân viên đều có thể đặt bất kỳ phòng họp nào một cách nhanh chóng.” |
| RAW-02 | “Một phòng không được có hai cuộc họp trùng lịch.” |
| RAW-03 | “Nếu cuộc họp khẩn cấp, cho phép đặt phòng ngay cả khi phòng đã có lịch.” |
| RAW-04 | “Chỉ được đặt phòng trong giờ làm việc.” |
| RAW-05 | “Hệ thống cho phép đặt phòng 24/7.” |
| RAW-06 | “Nhân viên có thể hủy lịch bất cứ lúc nào.” |
| RAW-07 | “Mỗi lần đặt phòng tối đa hai giờ.” |
| RAW-08 | “Những phòng không còn hoạt động phải được ẩn khỏi danh sách.” |

Nếu lập trình viên và tester tự hiểu mỗi câu theo kinh nghiệm của mình, có thể xuất hiện các hành vi bất đồng: một nhóm hiểu RAW-05 là **thời điểm gửi yêu cầu**, nhóm khác hiểu là **thời gian có thể sử dụng phòng**. RAW-03 có thể khiến một phòng có hai cuộc họp cùng giờ. RAW-01 không nói phòng hỏng/đang bảo trì có được đặt không.

### 5.2. Phân tích từng yêu cầu theo bằng chứng

| ID | Vấn đề nhận diện | Tình huống phân biệt | Câu hỏi cần xác nhận |
| --- | --- | --- | --- |
| RAW-01 | “Mọi”, “bất kỳ”, “nhanh chóng” mơ hồ; thiếu phân quyền/phòng khả dụng | Khách chưa đăng nhập đặt phòng đang bảo trì | Ai được đặt phòng nào? “Nhanh” đo ra sao? |
| RAW-02 | Thiếu định nghĩa “trùng” và trạng thái nào chặn phòng | Cuộc họp A 09:00–10:00, B 10:00–11:00 | Hai khoảng sát nhau có hợp lệ? Lịch đã hủy có chặn không? |
| RAW-03 | Xung đột trực tiếp với RAW-02 nếu có lịch đã xác nhận | Họp khẩn 09:30–10:30 trên phòng đã đặt 09:00–10:00 | Có ngoại lệ thực sự hay phải đề xuất phòng khác? Ai duyệt? |
| RAW-04 | “Giờ làm việc” thiếu lịch, múi giờ và ngữ nghĩa | Đặt lúc 22:00 cho cuộc họp 09:00 ngày mai | Giới hạn lúc **gửi yêu cầu** hay lúc **sử dụng phòng**? |
| RAW-05 | “24/7” có thể chỉ UI/API hoặc lịch sử dụng; xung đột tiềm ẩn với RAW-04 | Nhân viên gửi yêu cầu lúc 23:00 | Gửi yêu cầu ngoài giờ có được không? Có cam kết uptime tuyệt đối không? |
| RAW-06 | “Bất cứ lúc nào” thiếu quyền, trạng thái và hạn cuối | Hủy lịch đã bắt đầu, hoặc hủy lịch của đồng nghiệp | Ai được hủy? Tới lúc nào? Hậu điều kiện gì? |
| RAW-07 | Thiếu thời lượng tối thiểu, quy tắc đúng bằng 120 phút, thời điểm kết thúc | Đặt 0 phút, 120 phút, 121 phút | Có chấp nhận 120 phút không? Cho kết thúc ngày hôm sau không? |
| RAW-08 | “Ẩn” chỉ nói về giao diện; thiếu quy tắc API và trạng thái phòng | Gửi trực tiếp room ID đang bảo trì qua API | Có từ chối xác nhận dù không dùng UI không? |

**Kỹ thuật mạnh nhất khi review:** viết được **một dữ liệu cụ thể** khiến hai cách hiểu cho **hai kết quả khác nhau**. Nếu không tìm ra ví dụ phân biệt, phản hồi “câu này mơ hồ” có thể chưa đủ để người viết yêu cầu sửa đúng vấn đề.

### 5.3. Đặt câu hỏi với người quyết định nghiệp vụ

Thay vì hỏi “Có phải anh/chị muốn theo cách em nghĩ không?”, nên đưa lựa chọn và hệ quả:

> “Với lịch A từ 09:00 đến 10:00 và lịch B từ 10:00 đến 11:00 **cùng phòng**, hệ thống nên chấp nhận B hay từ chối B? Nếu chấp nhận, chúng ta sẽ coi khoảng thời gian kết thúc không còn chiếm phòng.”

> “RAW-04 ghi ‘giờ làm việc’, RAW-05 ghi ‘24/7’. Nhân viên gửi yêu cầu **lúc 22:00** để sử dụng phòng vào **09:00 ngày làm việc tiếp theo** có được không? Còn yêu cầu dùng phòng lúc 22:00 thì sao?”

> “Khi một phòng đã được đặt 09:00–10:00, yêu cầu họp khẩn 09:30–10:30 phải được xử lý như thế nào? Nếu cho phép chồng lịch, ai chịu trách nhiệm giải quyết hai cuộc họp tại cùng một phòng?”

> “Nếu lịch đã bắt đầu lúc 10:00, người tạo lịch gửi yêu cầu hủy đúng 10:00 thì chấp nhận hay từ chối? Quản trị viên có ngoại lệ không?”

Đây là **câu hỏi ra quyết định**, không phải lời đề nghị người kiểm thử tự thiết kế lại chính sách. Ghi rõ câu trả lời, người quyết định, phiên bản và tình huống áp dụng.

## 6. Một bộ yêu cầu đã làm rõ để tiếp tục kiểm thử

Giả sử sau khi review, **chủ sở hữu nghiệp vụ phê duyệt** các quyết định minh họa:

- “24/7” chỉ có nghĩa là **có thể gửi thao tác đặt/hủy ngoài giờ hành chính khi dịch vụ sẵn sàng**; thời gian sử dụng phòng vẫn bị giới hạn.
- Cuộc họp khẩn **không được ghi đè lịch đã xác nhận**; người dùng phải chọn khoảng thời gian hoặc phòng khác. RAW-03 được **thay thế bằng quy tắc mới**, không giữ song song.
- Lịch đặt theo giờ địa phương **Asia/Ho_Chi_Minh**, từ **08:00 tới 18:00, thứ Hai đến thứ Sáu**. Ví dụ không xét thêm lịch nghỉ lễ; nếu sản phẩm thực cần nghỉ lễ, phải có yêu cầu riêng.
- Khoảng thời gian là **[bắt đầu, kết thúc)**: chiếm phòng tại thời điểm bắt đầu, không còn chiếm phòng tại thời điểm kết thúc. Hai lịch sát ranh giới được phép.
- Chỉ lịch ở trạng thái **CONFIRMED** chặn phòng; lịch **CANCELLED** không chặn. Phạm vi ví dụ không có trạng thái giữ chỗ tạm.
- Chỉ **nhân viên có tài khoản đang hoạt động và đã xác thực** được tạo đặt phòng đang hoạt động. Người tạo được hủy **trước thời điểm bắt đầu**; quản trị viên có quyền xử lý riêng cần được đặc tả bổ sung nếu thực sự cần.

**Đây là quyết định giả định để minh họa kết quả của quá trình làm rõ**, không phải phương án bắt buộc cho mọi hệ thống.

### 6.1. Yêu cầu có ID, phạm vi và hành vi kiểm chứng được

| ID mới | Yêu cầu đã xác định |
| --- | --- |
| **REQ-ROOM-01** | Nhân viên đã xác thực, tài khoản hoạt động, được phép tạo đặt phòng đối với **phòng trạng thái ACTIVE**. API từ chối thao tác không đủ quyền hoặc đặt phòng INACTIVE; UI không trình bày phòng INACTIVE như một lựa chọn đặt mới. |
| **REQ-ROOM-02** | Khoảng đặt phải nằm **trong cùng một ngày làm việc địa phương, thứ Hai–thứ Sáu, 08:00–18:00 theo Asia/Ho_Chi_Minh**; thời lượng từ **15 tới 120 phút, bao gồm hai giá trị biên**; thời điểm bắt đầu phải ở tương lai so với thời điểm hệ thống xác nhận yêu cầu. |
| **REQ-ROOM-03** | Với một phòng, hệ thống **không xác nhận** một lịch mới nếu khoảng thời gian đó **giao nhau** với bất kỳ lịch **CONFIRMED** nào. Hai khoảng chỉ chạm nhau ở thời điểm kết thúc/bắt đầu được phép; lịch CANCELLED không chặn. |
| **REQ-ROOM-04** | Nếu có xung đột, kể cả cuộc họp khẩn, hệ thống **từ chối xác nhận trên phòng/giờ xung đột**, không thay đổi lịch đã xác nhận. Có thể gợi ý lựa chọn thay thế nhưng không tự xác nhận lịch trùng. |
| **REQ-ROOM-05** | Nhân viên tạo lịch có thể hủy lịch CONFIRMED của chính mình **trước thời điểm bắt đầu**; thao tác thành công đổi trạng thái sang CANCELLED và giải phóng khả năng đặt phòng trong khoảng đó. Yêu cầu hủy từ người không đủ quyền hoặc khi đã bắt đầu phải bị từ chối, không đổi trạng thái. |
| **REQ-ROOM-06** | Người dùng có thể gửi yêu cầu đặt/hủy vào bất kỳ giờ nào **khi dịch vụ sẵn sàng**; thời điểm gửi không làm thay đổi quy tắc thời gian sử dụng trong REQ-ROOM-02. Yêu cầu này không đưa ra cam kết tuyệt đối về uptime. |

Một bản đặc tả triển khai thực còn cần nêu chính sách khi đồng hồ nguồn không đáng tin cậy, xử lý dữ liệu giờ không có múi giờ, quy định ngày nghỉ, thời điểm lưu lịch và hành vi khi phụ thuộc lỗi. Bảng trên chỉ chứa những quy tắc đã được giả định và nhất quán **trong phạm vi bài toán**; các điểm chưa định nghĩa phải được quản lý riêng.

### 6.2. Diễn giải khoảng thời gian để tránh lỗi biên

Với hai cuộc họp A và B trên **cùng phòng**, đặt:

\[
A=[a_s,a_e),\quad B=[b_s,b_e)
\]

Hai khoảng **giao nhau** khi:

\[
a_s < b_e \quad\text{và}\quad b_s < a_e.
\]

Ví dụ:

| Lịch A | Lịch B | Có giao nhau không? | Kết quả dự kiến khi A đã CONFIRMED |
| --- | --- | :---: | --- |
| 09:00–10:00 | 09:30–10:30 | **Có** | Từ chối xác nhận B |
| 09:00–10:00 | 10:00–11:00 | Không | Có thể xác nhận B nếu điều kiện khác đạt |
| 09:00–10:00 | 08:00–09:00 | Không | Có thể xác nhận B nếu điều kiện khác đạt |
| 09:00–10:00 | 09:00–10:00 | **Có** | Từ chối xác nhận B |
| 09:00–10:00 | 09:59–10:14 | **Có** | Từ chối xác nhận B |

Việc ghi rõ **[start, end)** loại bỏ tranh cãi “hai phòng họp sát giờ có trùng không?”. Nhưng còn giả định nghiệp vụ thực tế như **cần 5 phút dọn phòng giữa hai cuộc họp**: nếu có, phải bổ sung quy tắc khoảng đệm; không được tự chèn vào test khi đặc tả chưa phê duyệt.

### 6.3. Ví dụ mã kiểm tra giao nhau và giới hạn của unit test

```python
# interval_rules.py — minh họa quy tắc giao nhau, đầu vào đã được chuẩn hóa
from datetime import datetime


def overlaps(
    first_start: datetime,
    first_end: datetime,
    second_start: datetime,
    second_end: datetime,
) -> bool:
    """Giả sử bốn mốc giờ cùng hệ quy chiếu và mỗi khoảng có start < end."""
    return first_start < second_end and second_start < first_end
```

Điều kiện tiên quyết được nêu ngay trong docstring. Hàm **không tự** xác thực vai trò, kiểm tra giờ hành chính, lọc lịch CONFIRMED hoặc bảo vệ thao tác ghi cơ sở dữ liệu. Các điều kiện ấy thuộc yêu cầu hệ thống khác và phải được kiểm chứng ở cấp độ phù hợp.

Unit test minh họa với thời điểm **cùng ngày, cùng múi giờ**:

```python
# test_interval_rules.py
from datetime import datetime, timedelta, timezone
from interval_rules import overlaps

ICT = timezone(timedelta(hours=7))


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2029, 1, 8, hour, minute, tzinfo=ICT)


def test_adjacent_meetings_do_not_overlap():
    assert overlaps(at(9), at(10), at(10), at(11)) is False


def test_intersecting_meetings_overlap():
    assert overlaps(at(9), at(10), at(9, 30), at(10, 30)) is True


def test_identical_intervals_overlap():
    assert overlaps(at(9), at(10), at(9), at(10)) is True
```

Đây là **mã minh họa thiết kế test**, chưa phải bằng chứng đã chạy trên hệ thống thực tế. Việc sử dụng mốc giờ có timezone trong ví dụ tránh so sánh dữ liệu thiếu hệ quy chiếu. Ở hệ thống thật nên chuẩn hóa mốc thời gian và xác định quy ước lưu trữ, đặc biệt nếu có người dùng ở nhiều múi giờ.

### 6.4. Một xung đột khác: đặt phòng đồng thời

Ngay cả khi REQ-ROOM-03 rõ ràng, triển khai theo quy trình “đọc lịch → kiểm tra không trùng → tạo lịch” **không đồng nghĩa** bảo đảm tính đúng dưới tương tranh:

1. Nhân viên A đọc lịch phòng P, thấy 09:00–10:00 còn trống.
2. Nhân viên B đọc **cùng trạng thái cũ**, cũng thấy trống.
3. A tạo lịch CONFIRMED cho 09:00–10:00.
4. B cũng tạo lịch CONFIRMED cho 09:00–10:00.

Nếu lưu dữ liệu không kiểm soát tranh chấp, cả hai có thể thành công và vi phạm yêu cầu dù mỗi request riêng lẻ đã được kiểm tra đúng. Đó là lý do một tiêu chí như **“không bao giờ có hai lịch CONFIRMED giao nhau trên cùng phòng”** cần được đánh giá ở tầng giao dịch/tích hợp với **nhiều yêu cầu đồng thời**, thay vì chỉ unit test phép so sánh.

Giải pháp kỹ thuật cụ thể có thể là transaction với khóa hoặc cập nhật có điều kiện, ràng buộc dữ liệu phù hợp hay cơ chế đồng bộ khác. Người kiểm thử không cần áp đặt một giải pháp duy nhất; họ cần xác định **bất biến nghiệp vụ**, kịch bản có thể phá bất biến và phép đo hậu điều kiện.

## 7. Viết tiêu chí chấp nhận sau khi làm rõ

**Acceptance criteria** nên chỉ ra hoàn cảnh có thể tái tạo và kết quả có thể quan sát. Dạng **Given–When–Then** thường hữu ích:

```gherkin
Feature: Đặt phòng họp không trùng lịch

  Scenario: Từ chối lịch giao nhau trên cùng phòng
    Given nhân viên đã xác thực và có quyền đặt phòng P
    And phòng P đang ACTIVE
    And phòng P đã có lịch CONFIRMED từ 09:00 tới 10:00
    When nhân viên yêu cầu đặt phòng P từ 09:30 tới 10:30 cùng ngày làm việc
    Then yêu cầu mới bị từ chối với lý do xung đột lịch
    And không có lịch CONFIRMED mới cho khoảng 09:30 tới 10:30
    And lịch CONFIRMED ban đầu không thay đổi

  Scenario: Cho phép hai cuộc họp sát giờ
    Given nhân viên đã xác thực và có quyền đặt phòng P
    And phòng P đang ACTIVE
    And phòng P đã có lịch CONFIRMED từ 09:00 tới 10:00
    When nhân viên yêu cầu đặt phòng P từ 10:00 tới 11:00 cùng ngày làm việc
    Then hệ thống có thể xác nhận lịch mới nếu các quy tắc còn lại đều đạt
    And lịch CONFIRMED ban đầu không thay đổi
```

Các scenario ngầm áp dụng **ngày làm việc ở tương lai**, lịch đặt không vượt giới hạn thời lượng và không có ràng buộc khác; trong test thực tế, phải thiết lập những tiền điều kiện này rõ ràng. “Có thể xác nhận” ở scenario thứ hai không nên dùng làm test oracle cuối cùng: khi dữ liệu đã thỏa **tất cả** điều kiện còn lại, kết quả kỳ vọng phải được viết dứt khoát là **“xác nhận thành công”**.

Để tránh điều kiện tiền đề thiếu trong bộ test thực tế, có thể diễn đạt scenario thứ hai đầy đủ hơn:

```gherkin
Scenario: Xác nhận phòng liền kề khi tất cả điều kiện hợp lệ
  Given thời điểm hệ thống hiện tại là 07:00 ngày thứ Hai 08/01/2029 tại Asia/Ho_Chi_Minh
  And nhân viên đang hoạt động, đã đăng nhập và có quyền đặt phòng P
  And phòng P đang ACTIVE
  And lịch duy nhất đang chặn phòng P là CONFIRMED từ 09:00 tới 10:00 cùng ngày
  When nhân viên đặt phòng P từ 10:00 tới 11:00 cùng ngày
  Then lịch mới được tạo ở trạng thái CONFIRMED
  And lịch cũ vẫn ở trạng thái CONFIRMED
  And không có hai lịch CONFIRMED giao nhau trên phòng P
```

Đặt đồng hồ giả lập giúp test có thể chạy lại sau nhiều năm mà không bị lỗi vì ngày đã qua. Những nơi kiểm thử dùng đồng hồ thật phải lựa chọn ngày trong tương lai và ghi rõ thời điểm chạy.

## 8. Thiết kế test case từ yêu cầu đã được sửa

Sau khi làm rõ, người kiểm thử có thể lập ma trận **đầu vào – tiền điều kiện – mong đợi**. Bảng dưới dùng ngày làm việc giả định trong tương lai so với đồng hồ test, cùng giờ Việt Nam, thời gian tồn tại trong một ngày.

| Test ID | Yêu cầu | Điều kiện quan trọng | Kết quả mong đợi |
| --- | --- | --- | --- |
| TC-ROOM-01 | REQ-ROOM-01 | Nhân viên đủ quyền, phòng ACTIVE, thời gian hợp lệ, trống lịch | Xác nhận đặt phòng |
| TC-ROOM-02 | REQ-ROOM-01 | Người chưa đăng nhập gửi request đặt | Từ chối, không tạo lịch |
| TC-ROOM-03 | REQ-ROOM-01 | Phòng INACTIVE gửi qua API trực tiếp | Từ chối, không tạo lịch |
| TC-ROOM-04 | REQ-ROOM-02 | 08:00–08:15 vào ngày làm việc, trong tương lai | Hợp lệ về giờ và thời lượng |
| TC-ROOM-05 | REQ-ROOM-02 | 07:59–08:14 | Từ chối vì trước giờ cho phép |
| TC-ROOM-06 | REQ-ROOM-02 | 17:45–18:00 | Hợp lệ về giờ và thời lượng |
| TC-ROOM-07 | REQ-ROOM-02 | 17:46–18:01 | Từ chối vì vượt giờ kết thúc |
| TC-ROOM-08 | REQ-ROOM-02 | Thời lượng 14 phút | Từ chối dưới mức tối thiểu |
| TC-ROOM-09 | REQ-ROOM-02 | Thời lượng đúng 120 phút trong khung 08:00–18:00 | Hợp lệ về thời lượng |
| TC-ROOM-10 | REQ-ROOM-02 | Thời lượng 121 phút | Từ chối quá giới hạn |
| TC-ROOM-11 | REQ-ROOM-02 | Thứ Bảy 09:00–10:00 | Từ chối vì không phải ngày cho phép |
| TC-ROOM-12 | REQ-ROOM-02 | Yêu cầu bắt đầu tại thời điểm quá khứ | Từ chối |
| TC-ROOM-13 | REQ-ROOM-03 | Lịch CONFIRMED 09:00–10:00, đặt 09:30–10:30 | Từ chối lịch trùng |
| TC-ROOM-14 | REQ-ROOM-03 | Lịch CONFIRMED 09:00–10:00, đặt 10:00–11:00 | Xác nhận nếu các điều kiện khác đạt |
| TC-ROOM-15 | REQ-ROOM-03 | Chỉ có lịch CANCELLED 09:00–10:00, đặt cùng khoảng | Xác nhận nếu các điều kiện khác đạt |
| TC-ROOM-16 | REQ-ROOM-04 | Cuộc họp được gắn “khẩn”, trùng lịch CONFIRMED | Vẫn từ chối, không ghi đè lịch cũ |
| TC-ROOM-17 | REQ-ROOM-05 | Người tạo hủy lịch CONFIRMED trước giờ bắt đầu | Đổi thành CANCELLED, không còn chặn phòng |
| TC-ROOM-18 | REQ-ROOM-05 | Người tạo yêu cầu hủy đúng lúc lịch bắt đầu | Từ chối, giữ nguyên trạng thái |
| TC-ROOM-19 | REQ-ROOM-05 | Người không phải chủ lịch và không có quyền đặc biệt yêu cầu hủy | Từ chối, giữ nguyên trạng thái |
| TC-ROOM-20 | REQ-ROOM-06 | Gửi yêu cầu lúc 22:00 cho phòng vào 09:00 ngày làm việc kế tiếp | Được xử lý theo quy tắc bình thường nếu dịch vụ sẵn sàng |
| TC-ROOM-21 | REQ-ROOM-06 | Gửi yêu cầu lúc 22:00 cho phòng ngay 22:30 | Từ chối vì giờ sử dụng ngoài phạm vi |
| TC-ROOM-22 | REQ-ROOM-03 | Hai request đồng thời đặt 09:00–10:00 cho cùng phòng | Tối đa một lịch được CONFIRMED; không chồng lịch |

**Chú ý khi triển khai test:** những dòng chỉ ghi “hợp lệ về thời lượng” mới kiểm tra **một quy tắc**, không thể tự suy ra cả thao tác đặt thành công. Test hệ thống cần bổ sung các tiền điều kiện như phòng ACTIVE, nhân viên đủ quyền, giờ trong tương lai và không có xung đột.

### 8.1. Phân vùng tương đương và giá trị biên

Với REQ-ROOM-02, có thể chia:

- **Ngày:** thứ Hai–thứ Sáu so với thứ Bảy/Chủ Nhật.
- **Thời lượng:** nhỏ hơn 15; từ 15 tới 120 (bao gồm); lớn hơn 120 phút.
- **Khung giờ:** trước 08:00; trong [08:00, 18:00]; sau 18:00. Cần đánh giá **cả start và end**.
- **Thời điểm:** quá khứ/hiện tại so với tương lai; định nghĩa chính xác so với đồng hồ test.
- **Kiểu dữ liệu:** thời điểm có múi giờ hợp lệ so với sai định dạng hoặc thiếu múi giờ, theo hợp đồng API.

Với REQ-ROOM-03, các lớp quan trọng là **không giao nhau – sát ranh giới – giao nhau một phần – bao trùm – trùng hoàn toàn**, kết hợp trạng thái CONFIRMED/CANCELLED.

Một lỗi phổ biến là chỉ test “10:00–11:00” vì tưởng đó là đại diện đủ tốt cho khoảng hợp lệ, nhưng không test **08:00, 18:00, 15 phút và 120 phút**. Các biên là nơi sự khác biệt giữa `<` và `<=` thường dẫn tới failure.

### 8.2. Bảng quyết định cho xác nhận đặt phòng

Khi nhiều điều kiện kết hợp, bảng quyết định giúp phát hiện **trường hợp bỏ sót hoặc quy tắc ưu tiên chưa rõ**:

| Điều kiện / quy tắc | R1 | R2 | R3 | R4 | R5 |
| --- | :---: | :---: | :---: | :---: | :---: |
| Nhân viên hợp lệ, đủ quyền? | Không | Có | Có | Có | Có |
| Phòng ACTIVE? | — | Không | Có | Có | Có |
| Khoảng thời gian hợp lệ? | — | — | Không | Có | Có |
| Có lịch CONFIRMED giao nhau? | — | — | — | Có | Không |
| **Quyết định** | Từ chối do quyền | Từ chối do phòng | Từ chối do thời gian | Từ chối vì trùng | Xác nhận |

Dấu “—” nghĩa là **không ảnh hưởng tới quyết định ở cột đang xét theo thứ tự ưu tiên minh họa**. Nếu một request vừa không có quyền, vừa có thời gian sai, cần thống nhất **phản hồi ưu tiên** (ví dụ không tiết lộ thông tin phòng cho người không có quyền). Thứ tự ưu tiên lỗi nếu quan trọng phải là quy tắc được phê duyệt, không nên để test tự áp đặt.

### 8.3. Test khác với bằng chứng thực thi

**Test case** là thiết kế điều kiện, bước thực hiện và kết quả mong đợi. **Test run** là một lần chạy test trên một **phiên bản và môi trường cụ thể**, có kết quả thực tế. “TC-ROOM-13 đã được viết” **không đồng nghĩa** “TC-ROOM-13 đã pass trên bản phát hành”.

Khi chạy, ghi ít nhất:

| Thuộc tính | Ví dụ |
| --- | --- |
| Test ID | TC-ROOM-13 |
| Requirement ID | REQ-ROOM-03 |
| Bản build | Commit / artifact chính xác |
| Môi trường | Staging, cấu hình múi giờ, DB và phiên bản API |
| Dữ liệu trước chạy | Phòng P ACTIVE, một lịch CONFIRMED 09:00–10:00 |
| Đầu vào | Yêu cầu 09:30–10:30 cùng phòng P |
| Mong đợi | Từ chối, không tạo lịch trùng |
| Thực tế | Phản hồi API, số bản ghi, log/trace liên quan |
| Kết quả | Pass/fail/block và lý do, defect ID nếu có |

## 9. Tìm mâu thuẫn bằng review và kiểm tra logic

Kiểm tra mâu thuẫn không nhất thiết đòi chạy chương trình. Có thể thực hiện **static testing** qua review tài liệu:

1. **Gom yêu cầu cùng đối tượng** (cùng chức năng, trạng thái, quyền, dữ liệu hoặc điểm thời gian).
2. **Chuẩn hóa thuật ngữ và điều kiện** thành dạng có thể so sánh: “khi X”, “trừ Y”, “người có quyền Z”.
3. **Tìm phần giao điều kiện:** có tồn tại một trường hợp mà cả hai quy tắc cùng áp dụng không?
4. **So sánh kết quả bắt buộc:** có yêu cầu vừa cho phép vừa cấm, vừa ghi vừa không ghi, hoặc hai ngưỡng khác nhau không?
5. **Kiểm tra nguồn và phiên bản:** đó có thể là chính sách đã thay thế, ngoại lệ được duyệt hoặc hai môi trường khác nhau.
6. **Gửi tình huống phân biệt** tới người quyết định, ghi kết luận và cập nhật tất cả hiện vật liên quan.

### 9.1. Ví dụ một tình huống đối chứng

Để chứng minh RAW-02 và RAW-03 có xung đột:

> Phòng P có lịch CONFIRMED 09:00–10:00. Nhân viên tạo cuộc họp khẩn cùng phòng P, 09:30–10:30. RAW-02 yêu cầu **từ chối**; RAW-03 yêu cầu **chấp nhận**. Hệ thống phải làm gì?

Ví dụ này tốt hơn nhận xét chung “hai câu có vẻ không khớp” vì chứa **đối tượng, tiền điều kiện, thời gian và hai đầu ra loại trừ nhau**.

### 9.2. Quy tắc ưu tiên phải minh bạch

Trong dự án thực tế, nhiều tài liệu có mức thẩm quyền khác nhau: hợp đồng, chính sách pháp lý/bảo mật, yêu cầu sản phẩm, quy tắc thiết kế, ghi chú cuộc họp. Nếu có hai giá trị khác nhau, cần xác định **nguồn chuẩn, phiên bản và ngày hiệu lực**. Không nên mặc định “tài liệu mới hơn luôn thắng” hoặc “mệnh đề đặc thù luôn thắng” khi dự án chưa có quy tắc quản trị thay đổi.

Với cùng một chính sách, nếu cần ngoại lệ, hãy ghi ngoại lệ **trong một yêu cầu được kiểm soát** hoặc liên kết trực tiếp hai quy tắc và thứ tự ưu tiên. Tránh để hai câu mâu thuẫn tồn tại song song rồi hy vọng tester nhớ cách giải thích qua trao đổi miệng.

## 10. Khi yêu cầu chưa rõ, báo defect hay vấn đề yêu cầu?

Người kiểm thử nên phân biệt ba tình huống:

| Quan sát | Nhận định ban đầu | Hành động phù hợp |
| --- | --- | --- |
| Yêu cầu đã thống nhất “đúng 120 phút được phép” nhưng hệ thống từ chối | **Failure/defect so với yêu cầu** | Tạo defect có bước tái hiện và bằng chứng trên build cụ thể |
| Tài liệu chỉ ghi “tối đa hai giờ”, nhóm chưa thống nhất 120 phút có bao gồm không | **Điểm cần làm rõ yêu cầu** | Gửi câu hỏi, ghi quyết định; chưa tự khẳng định pass/fail của biên |
| Hai tài liệu hiện hành cho phép/cấm đặt trùng cùng tình huống | **Mâu thuẫn đặc tả** | Chuyển chủ sở hữu quyết định và cập nhật nguồn chuẩn |
| Sản phẩm đáp ứng đặc tả đặt phòng nhưng nhân viên thường cần đặt ngoài khung đã nêu | **Có thể là khoảng trống nhu cầu** | Validation với người dùng, đánh giá đổi chính sách |
| Bản kiểm thử chờ 3 giây dù đặc tả chưa có ngưỡng hiệu năng | **Test oracle chưa có cơ sở** | Thống nhất tiêu chí đo và môi trường trước khi đánh giá |

**Error – defect – failure** có liên hệ nhưng không giống nhau: một người có thể **hiểu sai yêu cầu** (error), đưa quy tắc sai vào mã (defect), rồi hệ thống trả kết quả sai khi gặp tình huống cụ thể (failure). Nhưng **mâu thuẫn trong tài liệu** cũng là vấn đề chất lượng cần xử lý sớm, ngay cả khi chưa có phần mềm để chạy.

Một yêu cầu chưa rõ **không nên được “xử lý” bằng cách sửa assertion để test xanh**. Nếu đã có defect trên hệ thống thực, phải phân tích cả kết quả thực thi và nguồn yêu cầu; chỉ cập nhật kỳ vọng sau khi đã được xác nhận.

## 11. Quản lý câu hỏi và quyết định để không tái phát mơ hồ

Một hồ sơ làm rõ yêu cầu có thể ghi theo mẫu:

| Trường | Ví dụ |
| --- | --- |
| Issue ID | CLARIFY-ROOM-03 |
| Nguồn | RAW-02 và RAW-03, phiên bản yêu cầu đang review |
| Loại | Mâu thuẫn |
| Tình huống phân biệt | Phòng P đã CONFIRMED 09:00–10:00; họp khẩn 09:30–10:30 |
| Các cách hiểu / phương án | A: từ chối; B: cho chồng lịch; C: chọn phòng hoặc giờ khác |
| Tác động / rủi ro | Hai cuộc họp cùng phòng; tranh cãi khi nghiệm thu; không rõ oracle |
| Người quyết định | Chủ sở hữu nghiệp vụ/phòng họp được phân công |
| Quyết định và lý do | Không cho chồng lịch, kể cả họp khẩn; có thể đề xuất lựa chọn khác |
| Hiện vật cần sửa | RAW-03 thay thế bằng REQ-ROOM-04, test liên quan và hướng dẫn UI |
| Trạng thái | Đã phê duyệt / chờ quyết định / cần thêm thông tin |

Với mỗi vấn đề, nên ghi rõ **mức ảnh hưởng**: tính tiền, bảo mật, quyền truy cập, mất dữ liệu hoặc đặt trùng tài nguyên thường cần được ưu tiên cao hơn khác biệt từ ngữ không tác động tới hành vi.

### 11.1. Quy trình review yêu cầu theo vai trò

| Vai trò | Góc nhìn hữu ích |
| --- | --- |
| **Chủ sản phẩm / nghiệp vụ** | Công việc người dùng, chính sách, trường hợp ngoại lệ, mục tiêu |
| **Tester / QA** | Kết quả nào có thể kiểm tra, dữ liệu biên, điều kiện sai, oracle |
| **Lập trình viên / kiến trúc sư** | Đầu vào, trạng thái, tương tranh, điểm tích hợp, khả thi kỹ thuật |
| **Thiết kế UX** | Ngữ cảnh thao tác, thông báo lỗi, hiểu nhầm của người dùng |
| **Bảo mật / vận hành khi phù hợp** | Phân quyền, riêng tư, tính sẵn sàng, ghi log, giới hạn môi trường |

Review sớm thường tiết kiệm hơn phát hiện muộn: khi yêu cầu được làm rõ trước triển khai, có thể đồng thời điều chỉnh thiết kế, code, test và tài liệu. Tuy nhiên, việc **có đầy đủ chữ ký review** vẫn không chứng minh yêu cầu đã đáp ứng nhu cầu; cần kết hợp **validation** trong bối cảnh sử dụng.

### 11.2. Ma trận truy vết sau khi làm rõ

| Yêu cầu mới | Nguồn quyết định | Kiểm thử chính | Rủi ro cần chú ý |
| --- | --- | --- | --- |
| REQ-ROOM-01 | Làm rõ RAW-01, RAW-08 | TC-ROOM-01, 02, 03 | Đặt trái quyền, đặt phòng không hoạt động |
| REQ-ROOM-02 | Làm rõ RAW-04, RAW-07 | TC-ROOM-04 đến 12 | Lỗi biên giờ, thời lượng, múi giờ |
| REQ-ROOM-03 | Làm rõ RAW-02 | TC-ROOM-13, 14, 15, 22 | Chồng lịch và tranh chấp khi đồng thời |
| REQ-ROOM-04 | Quyết định thay RAW-03 | TC-ROOM-16 | Họp khẩn phá lịch đã xác nhận |
| REQ-ROOM-05 | Làm rõ RAW-06 | TC-ROOM-17, 18, 19 | Hủy trái quyền hoặc sau khi bắt đầu |
| REQ-ROOM-06 | Phân biệt RAW-04 và RAW-05 | TC-ROOM-20, 21 | Nhầm thời điểm gửi yêu cầu với giờ sử dụng |

Đây là **ma trận thiết kế**, chưa phải chứng nhận test đã được chạy. Khi triển khai thực tế, bổ sung trạng thái test run, commit/build, môi trường và defect liên quan.

## 12. Tác động tới kế hoạch kiểm thử và bàn giao

Yêu cầu mơ hồ hoặc mâu thuẫn thường gây hệ quả xuyên suốt:

```mermaid
flowchart TD
    A["Yêu cầu ban đầu"] --> B{"Rõ, đủ, nhất quán?"}
    B -->|"Chưa"| C["Đưa tình huống phân biệt & câu hỏi"]
    C --> D["Quyết định có thẩm quyền"]
    D --> E["Cập nhật yêu cầu, tiêu chí, phiên bản"]
    E --> B
    B -->|"Đạt trong phạm vi"| F["Thiết kế test case & oracle"]
    F --> G["Dữ liệu biên, trạng thái, phân quyền, ngoại lệ"]
    G --> H["Thực thi theo cấp độ trên build cụ thể"]
    H --> I["Báo cáo kết quả, defect, rủi ro còn lại"]
    I --> J["Quyết định bàn giao & giám sát"]
```

### 12.1. Chọn cấp độ và loại kiểm thử

- **Review tĩnh:** phù hợp để phát hiện từ định tính, quy tắc mâu thuẫn, tình huống chưa định nghĩa trước khi có code.
- **Unit test:** phù hợp để kiểm tra toán tử thời lượng, tính giao nhau của khoảng thời gian, hàm chuyển trạng thái nhỏ.
- **Integration test:** cần cho API đặt phòng, DB, phân quyền, kiểm soát tranh chấp, giải phóng chỗ khi hủy.
- **System / end-to-end test:** xác minh nhân viên có thể tìm phòng, đặt/hủy và xem lịch nhất quán trên giao diện.
- **Acceptance / validation:** xác nhận chính sách giờ làm việc và quy trình đặt phòng giải quyết được nhu cầu người dùng; có thể cần thử nghiệm trong ngày làm việc thực tế.
- **Kiểm thử phi chức năng:** nếu có yêu cầu độ trễ/khả dụng thì cần tiêu chí, tải và môi trường rõ; “nhanh chóng” không đủ làm oracle.

**Tự động hóa** thường phù hợp với các biên, quy tắc và regression đã được làm rõ. **Kiểm thử thủ công/khám phá** có ích để phát hiện ngữ cảnh sử dụng và những điều kiện chưa ai nghĩ tới. Không phương pháp nào thay thế việc **có yêu cầu được thống nhất**.

### 12.2. Đánh giá mức bao phủ theo rủi ro

Số test không phải chỉ số duy nhất. Một báo cáo có thể ghi:

| Chỉ số | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| **Requirement coverage** | Yêu cầu nào có hoạt động kiểm thử liên kết | Liên kết không chứng minh mọi ngoại lệ được thử |
| **Test pass rate** | Tỷ lệ test đã chạy và đạt trên build/môi trường cụ thể | Không bao gồm kịch bản chưa được viết, oracle có thể sai |
| **Code/branch coverage** | Phần mã hoặc nhánh đã được thực thi | Không chứng minh ngưỡng thời gian và điều kiện nghiệp vụ đúng |
| **Risk coverage** | Các tình huống có ảnh hưởng cao đã có test/bằng chứng tương xứng | Phụ thuộc việc nhận diện đầy đủ rủi ro |
| **Open clarification issues** | Bao nhiêu câu hỏi nghiệp vụ quan trọng chưa có quyết định | Không thể dùng 100% test pass để xóa bỏ các câu hỏi này |

Ví dụ, **100% test pass** cho quy tắc “không cho chồng lịch” vẫn chưa đủ nếu chưa kiểm tra **hai request đồng thời** hoặc chưa thống nhất liệu lịch CANCELLED có chặn phòng. Với rủi ro quan trọng, cần nêu rõ những điều kiện **chưa kiểm tra**, tác động và người chịu trách nhiệm quyết định.

### 12.3. Tiêu chí sẵn sàng bàn giao

Trước khi giao một tính năng, cần biết:

1. Các yêu cầu quan trọng có **nguồn chuẩn, phiên bản và kết quả phê duyệt**.
2. Các mơ hồ/mâu thuẫn có tác động lớn đã được **giải quyết hoặc được chấp nhận rủi ro rõ ràng**.
3. Tiêu chí chấp nhận nêu **đầu vào, tiền điều kiện, kết quả, ngoại lệ và hậu điều kiện**.
4. Test chính đã chạy trên **đúng artifact/build** được bàn giao, cùng dữ liệu và môi trường được ghi nhận.
5. Defect quan trọng đã được sửa hoặc có phương án xử lý/giám sát phù hợp.
6. Tài liệu sử dụng, thông báo giới hạn và quy trình vận hành phản ánh **hành vi đã thống nhất**.

Không nên đánh dấu một test là **pass** chỉ vì yêu cầu “chưa nói rõ” và hành vi hệ thống “không sai theo một cách hiểu nào đó”. Nên dùng trạng thái như **blocked / pending clarification** theo quy ước dự án nếu chưa có oracle đủ tin cậy.

## 13. Quy trình thực hành nhanh để review một yêu cầu

Bạn có thể áp dụng chu trình **Đọc → Đối chứng → Hỏi → Quyết định → Viết lại → Kiểm thử**:

1. **Đọc nguyên văn và tìm thuật ngữ mờ:** “nhanh”, “thường”, “mọi”, “hợp lý”, “gần nhất”, “khi cần”, “càng sớm càng tốt”.
2. **Xác định tác nhân, dữ liệu, điều kiện:** ai, làm gì, trên đối tượng nào, khi nào, ở trạng thái nào, kết quả gì?
3. **Tạo ví dụ đối chứng:** hai dữ liệu hoặc hai hoàn cảnh khác nhau mà yêu cầu cho ra nhiều cách hiểu.
4. **Đối chiếu quy tắc liên quan:** tìm tình huống thuộc giao điều kiện để phát hiện kết quả loại trừ nhau.
5. **Đặt câu hỏi trung lập:** đưa ra phương án và tác động, tránh câu hỏi dẫn dắt.
6. **Ghi quyết định chính thức:** người phê duyệt, nguồn, ngày hiệu lực, ID và yêu cầu được thay thế.
7. **Viết tiêu chí chấp nhận:** đầu vào và trạng thái cụ thể, kết quả quan sát được, quy tắc ngoại lệ và hậu điều kiện.
8. **Thiết kế test theo rủi ro:** biên, phân quyền, dữ liệu sai, trạng thái, sự kiện lặp và đồng thời.
9. **Truy vết thay đổi:** cập nhật test, code, hướng dẫn sử dụng, release notes và báo cáo rủi ro.

### Checklist hỏi nhanh cho một câu yêu cầu

- [ ] Thuật ngữ và đơn vị đã có định nghĩa thống nhất?
- [ ] Người thao tác, vai trò và phạm vi dữ liệu đã rõ?
- [ ] Sự kiện kích hoạt và tiền điều kiện đã biết?
- [ ] Điều kiện đúng bằng ngưỡng, giá trị nhỏ/lớn nhất đã xác định?
- [ ] Trường hợp không hợp lệ, không tìm thấy, hết hạn, lỗi phụ thuộc có hành vi đúng rõ?
- [ ] Hậu điều kiện và tác động phụ có thể kiểm tra?
- [ ] Thời điểm, múi giờ và độ đo hiệu năng (nếu có) đã xác định?
- [ ] Trạng thái trước/sau và thao tác lặp/đồng thời đã được cân nhắc?
- [ ] Không có yêu cầu liên quan tạo ra kết quả trái ngược trong cùng trường hợp?
- [ ] Đã có người có quyền quyết định, ID, phiên bản và tiêu chí chấp nhận?
- [ ] Test oracle có thể được viết mà không phải tự đoán chính sách?

## 14. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Phân loại vấn đề

Cho các yêu cầu:

1. “Báo cáo phải tải rất nhanh.”
2. “Cho phép nhân viên sửa lịch đã xác nhận.”
3. “Không ai được sửa lịch đã xác nhận”, nhưng một tài liệu hiện hành khác ghi “Nhân viên được sửa lịch đã xác nhận”.
4. “Thông báo cho họ khi lịch thay đổi” trong ngữ cảnh có người tạo và người tham dự.

**Câu hỏi:** Câu nào mơ hồ, câu nào thiếu điều kiện, câu nào mâu thuẫn? Một câu có thể thuộc nhiều loại không?

**Đáp án gợi ý:** (1) mơ hồ và thiếu chỉ số đo/điều kiện tải; (2) thiếu đối tượng, phân quyền, hạn sửa và hậu điều kiện; (3) mâu thuẫn nếu cùng đối tượng, trạng thái, vai trò và phiên bản; (4) mơ hồ về người nhận và thiếu thời điểm/kênh thông báo. Một câu có thể đồng thời mơ hồ và thiếu điều kiện.

### Bài tập 2 — Chỉ ra giá trị biên

Yêu cầu: “Mỗi cuộc họp kéo dài từ 15 tới 120 phút, bao gồm hai đầu, phải nằm trong khung 08:00–18:00 của ngày làm việc.”

**Câu hỏi:** Chọn ít nhất sáu test có kết quả rõ ràng.

**Đáp án gợi ý:**

- Thời lượng 14 phút → từ chối.
- Thời lượng 15 phút → hợp lệ về thời lượng.
- Thời lượng 120 phút → hợp lệ về thời lượng.
- Thời lượng 121 phút → từ chối.
- 08:00–08:15 → hợp lệ về khung giờ.
- 07:59–08:14 → từ chối vì trước khung giờ.
- 17:45–18:00 → hợp lệ về khung giờ.
- 17:46–18:01 → từ chối vì quá 18:00.

Với mỗi test “hợp lệ về một quy tắc”, muốn kết luận **đặt thành công** phải bảo đảm cả quyền, phòng ACTIVE, trạng thái lịch và thời điểm tương lai.

### Bài tập 3 — Phân biệt mâu thuẫn thật và ngoại lệ hợp lệ

Quy tắc A: “Người dùng thông thường không được xem lịch riêng tư của người khác.” Quy tắc B: “Quản trị viên được cấp quyền có thể xem lịch riêng tư để xử lý sự cố.”

**Câu hỏi:** Hai quy tắc có chắc chắn mâu thuẫn không?

**Đáp án:** Chưa chắc. Nếu vai trò “người dùng thông thường” không bao gồm “quản trị viên được cấp quyền” và mục đích/phạm vi ngoại lệ được định nghĩa, hai quy tắc có thể cùng đúng. Cần ghi rõ quyền, điều kiện sử dụng và giới hạn truy cập; không tự suy đoán rằng mọi nhân viên đều là ngoại lệ.

### Bài tập 4 — Xung đột giữa hai chính sách hủy

- R1: “Không thể hủy khi cuộc họp đã bắt đầu.”
- R2: “Người tạo được hủy trong vòng 30 phút sau thời điểm tạo lịch.”

**Câu hỏi:** Đưa ra dữ liệu chứng minh xung đột và đặt câu hỏi cho chủ sở hữu.

**Đáp án gợi ý:** Một cuộc họp bắt đầu lúc 10:00, được tạo lúc 09:50; người tạo gửi yêu cầu hủy lúc 10:05. Theo R1 phải từ chối, theo R2 vẫn trong 30 phút nên cho hủy. Cần thống nhất quy tắc ưu tiên, chẳng hạn “chỉ được hủy trước khi bắt đầu, kể cả trong 30 phút từ khi tạo” nếu được phê duyệt.

### Bài tập 5 — Đề xuất test cho lỗi đồng thời

REQ-ROOM-03 không cho hai lịch CONFIRMED giao nhau. Hai nhân viên gửi request cùng lúc đặt phòng P từ 09:00 tới 10:00.

**Câu hỏi:** Test nào quan trọng ngoài unit test hàm `overlaps`?

**Đáp án:** Cần integration/concurrency test trên API và DB, điều phối hoặc tạo hai request đồng thời từ trạng thái phòng trống, rồi xác minh **tối đa một lịch CONFIRMED** cho khoảng đó, phản hồi đúng theo hợp đồng và không để lại bản ghi thiếu nhất quán. Test phải được gắn với build, trạng thái dữ liệu và cấu hình giao dịch.

### Bài tập 6 — Viết lại một yêu cầu phi chức năng

Yêu cầu: “Hệ thống đặt phòng không được chậm khi nhiều người dùng.”

**Nhiệm vụ:** Đề xuất những thông tin cần hỏi trước khi viết thành tiêu chí hiệu năng.

**Đáp án gợi ý:** Cần biết hành động đo (xem lịch, tìm phòng hay tạo đặt), số người dùng đồng thời, kích thước dữ liệu, môi trường, điểm đo (tại API hay giao diện), phân vị mong muốn (p95/p99), ngưỡng thời gian, tỷ lệ lỗi được phép và cách xử lý request bị từ chối. Sau đó mới đề xuất số liệu, nhờ chủ sở hữu xác nhận, xây dựng kiểm thử tải và đo trên môi trường đại diện. Không tự đặt ngưỡng rồi gọi đó là tiêu chí nghiệp vụ.

### Bài tập 7 — Đánh giá báo cáo “tất cả test xanh”

Một nhóm chạy 60 test tự động cho chức năng đặt phòng: 60/60 pass. Nhưng còn hai câu hỏi chưa được quyết định: lịch CANCELLED có chặn phòng không, và quản trị viên có được hủy lịch đã bắt đầu không.

**Câu hỏi:** Có thể kết luận gì, chưa thể kết luận gì?

**Đáp án:** Có thể nói **60 test trong tập đã chạy đạt trên phiên bản/môi trường được ghi nhận**. Chưa có cơ sở để kết luận hai hành vi chưa rõ là đúng; không nên báo “toàn bộ yêu cầu đã hoàn tất” khi còn câu hỏi ảnh hưởng tới oracle. Cần làm rõ chính sách, bổ sung/điều chỉnh test, rồi đánh giá mức ảnh hưởng và rủi ro trước bàn giao.

---

## Ghi nhớ

**Yêu cầu mơ hồ** khiến nhiều cách hiểu đều có vẻ đúng; **yêu cầu thiếu điều kiện** bỏ ngỏ tình huống cần xử lý; **yêu cầu mâu thuẫn** đòi hỏi những kết quả không thể cùng thỏa trong cùng hoàn cảnh. Cách phát hiện hiệu quả là **đưa ra dữ liệu đối chứng cụ thể**, hỏi đúng tác nhân – trạng thái – thời điểm – phạm vi – hậu điều kiện, và so sánh các quy tắc liên quan. Người kiểm thử **không tự quyết chính sách thay nghiệp vụ**: hãy ghi câu hỏi, quyết định có thẩm quyền, cập nhật đặc tả, viết tiêu chí chấp nhận có oracle rõ và chọn test theo rủi ro. Nhờ vậy, verification mới kiểm tra được điều đã thống nhất, validation mới đánh giá được điều người dùng thật sự cần, và bản bàn giao mới có bằng chứng chất lượng đáng tin cậy.

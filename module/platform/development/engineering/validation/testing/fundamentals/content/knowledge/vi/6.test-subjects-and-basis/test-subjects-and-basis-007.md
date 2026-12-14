# Nhận diện giả định chưa được xác minh trong căn cứ kiểm thử

## 1. Vì sao một ca kiểm thử có thể được viết rất rõ nhưng vẫn sai?

Một ứng dụng cho phép khách đặt lịch sửa xe. Tài liệu yêu cầu chỉ ghi: **“Khách có thể đặt một khung giờ còn trống.”** Tester tạo ca: chọn khung 09:00, gửi yêu cầu, mong đợi API trả về trạng thái \`CONFIRMED\`. Ca chạy thành công. Nhưng khi nhân viên cửa hàng kiểm tra, họ nói lịch mới phải ở trạng thái **chờ xác nhận**; cửa hàng chỉ giữ chỗ sau khi nhân viên duyệt. Test đã chạy đúng theo một giả định chưa được xác minh: “gửi yêu cầu đặt lịch đồng nghĩa với xác nhận lịch”.

Đây không phải lỗi cú pháp trong test script. Vấn đề nằm sâu hơn: **căn cứ dùng để thiết kế test chưa đủ rõ**, nhưng người viết test đã tự lấp khoảng trống bằng suy đoán. Khi suy đoán được đưa vào expected result, nó trông giống một yêu cầu chính thức và có thể tạo ra báo cáo PASS/FAIL gây hiểu nhầm.

Trong kiểm thử phần mềm, **test basis (căn cứ kiểm thử)** là tập thông tin được dùng để xác định điều gì cần kiểm thử và kết quả nào được coi là đúng. Nó có thể bao gồm yêu cầu, user story, acceptance criteria, hợp đồng API, quy tắc nghiệp vụ, thiết kế, mô hình dữ liệu, chính sách bảo mật, quy định, tài liệu vận hành và thông tin từ người có trách nhiệm.

Một **giả định chưa được xác minh** là một nhận định được dùng như thể đúng để xây dựng phạm vi, điều kiện, dữ liệu hoặc expected result, trong khi chưa có đủ bằng chứng hoặc xác nhận đáng tin cậy. Giả định có thể hợp lý, phổ biến hoặc từng đúng ở phiên bản trước; những điều đó không tự biến nó thành sự thật của sản phẩm hiện tại.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng về error, defect, failure, verification, validation, cấp độ và loại kiểm thử, thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động và đánh giá coverage theo rủi ro. Bài này thuộc chương **Đối tượng và căn cứ**, tập trung vào kỹ năng đọc căn cứ một cách phản biện để không biến điều chưa biết thành kỳ vọng kiểm thử không có cơ sở.

Sau bài học, bạn có thể:

- Phân biệt **test basis**, **test object**, **test condition**, **test case**, **test oracle** và giả định.
- Nhận diện giả định ẩn trong yêu cầu, dữ liệu, trạng thái, thời gian, vai trò, tích hợp và môi trường.
- Đánh giá nguồn thông tin theo thẩm quyền, tính hiện hành, tính đầy đủ và khả năng kiểm chứng.
- Ghi nhận giả định chưa rõ, đặt câu hỏi cụ thể và thu thập bằng chứng để xác minh hoặc bác bỏ.
- Quyết định khi nào có thể thiết kế test tạm thời, khi nào phải đánh dấu BLOCKED/INCONCLUSIVE và khi nào cần yêu cầu làm rõ trước khi kết luận.
- Duy trì liên kết giữa căn cứ, giả định, rủi ro, test case, kết quả và quyết định chấp nhận.

## 2. Phân biệt căn cứ kiểm thử với đối tượng được kiểm thử

Các thuật ngữ dưới đây thường xuất hiện cùng nhau nhưng trả lời những câu hỏi khác nhau:

| Thuật ngữ | Câu hỏi | Ví dụ ứng dụng đặt lịch |
| --- | --- | --- |
| **Test basis (căn cứ kiểm thử)** | Dựa vào đâu để xác định cần kiểm thử gì và kết quả đúng? | Yêu cầu đặt lịch, quy tắc giữ chỗ, hợp đồng API, chính sách hủy, mục tiêu người dùng. |
| **Test object (đối tượng kiểm thử)** | Thành phần/sản phẩm nào đang được kiểm tra? | API tạo lịch, dịch vụ quản lý slot, ứng dụng di động, hệ thống gửi thông báo. |
| **Test condition (điều kiện kiểm thử)** | Khía cạnh/hành vi nào cần được kiểm tra? | Không xác nhận vượt sức chứa; lịch chờ không được hiển thị như đã xác nhận. |
| **Test case (ca kiểm thử)** | Dữ liệu, tiền điều kiện, bước thực hiện và kết quả mong đợi cụ thể là gì? | Slot có hai lịch xác nhận; khách gửi lịch thứ ba; mong đợi không có xác nhận thứ ba. |
| **Test oracle (căn cứ phán định kết quả)** | Làm thế nào biết actual là đúng hay sai? | Quy tắc sức chứa đã được chủ nghiệp vụ phê duyệt, trạng thái DB và phản hồi API. |
| **Giả định (assumption)** | Điều gì đang được xem là đúng nhưng chưa có đủ bằng chứng? | “Một lịch PENDING đã chiếm một suất.” |

Một yêu cầu có thể là test basis, nhưng không nhất thiết đủ để làm căn cứ cho mọi khía cạnh. Ví dụ câu “đặt lịch thành công” không nói rõ trạng thái, khả năng giữ chỗ, thời hạn giữ, thông báo hay xử lý yêu cầu đồng thời. Tester phải chỉ ra những điều chưa rõ thay vì tự tạo quy tắc.

### 2.1. Giả định khác với yêu cầu, ràng buộc và giả thuyết

| Loại thông tin | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **Yêu cầu đã được xác nhận** | Quy tắc/hành vi được bên có thẩm quyền thống nhất | Dùng làm căn cứ và lưu nguồn/phiên bản |
| **Ràng buộc** | Điều kiện giới hạn thiết kế hoặc sử dụng, ví dụ chỉ hỗ trợ Android phiên bản xác định | Xác nhận phạm vi và đưa vào test basis |
| **Giả định** | Nhận định tạm được coi là đúng nhưng chưa được xác minh | Ghi rõ, đánh giá rủi ro và tìm cách xác minh |
| **Giả thuyết chẩn đoán** | Lời giải thích có thể cho một failure đang điều tra | Thiết kế quan sát/thử nghiệm để bác bỏ hoặc ủng hộ |
| **Quyết định đã được phê duyệt** | Lựa chọn có người chịu trách nhiệm và thời điểm hiệu lực | Ghi người quyết định, phạm vi và điều kiện xem lại |
| **Thông tin quan sát được** | Bằng chứng về hành vi thực tế trong một môi trường/thời điểm | Ghi nguồn, điều kiện và giới hạn suy rộng |

Ví dụ, “API hiện trả PENDING” là thông tin quan sát từ một phiên bản. Nó không chứng minh rằng **quy tắc nghiệp vụ yêu cầu** PENDING hay rằng phiên bản tương lai phải tiếp tục hành xử như vậy. Hành vi hiện tại có thể chính là defect.

### 2.2. Không phải mọi giả định đều sai

Trong dự án, không thể xác minh mọi chi tiết trước khi bắt đầu công việc. Một số giả định là cần thiết để lập kế hoạch ban đầu. Vấn đề không nằm ở việc có giả định, mà ở việc:

- Không ghi nhận nó là giả định.
- Không biết ai có thể xác nhận.
- Không đánh giá hậu quả nếu giả định sai.
- Dùng nó làm expected result mà không thông báo.
- Tiếp tục báo PASS hoặc đóng test dù căn cứ chưa được xác nhận.

Một giả định có thể được xác minh là đúng, bị bác bỏ, được chấp nhận tạm thời có thẩm quyền hoặc vẫn chưa thể kết luận. Mỗi trạng thái dẫn tới cách xử lý khác nhau.

## 3. Những nguồn căn cứ kiểm thử thường gặp

Test basis không chỉ là một file requirement. Tùy sản phẩm, các nguồn sau có thể bổ sung hoặc kiểm chứng lẫn nhau:

| Nguồn | Thông tin có thể lấy | Câu hỏi cần đặt |
| --- | --- | --- |
| **Business requirements / BRD** | Mục tiêu kinh doanh, chính sách, giới hạn | Ai phê duyệt? Có còn hiệu lực? Có ngoại lệ? |
| **User story / acceptance criteria** | Vai trò, nhiệm vụ, điều kiện chấp nhận | Có mô tả đủ trường hợp lỗi, trạng thái và quyền không? |
| **Đặc tả chức năng / phi chức năng** | Input, output, quy tắc, hiệu năng, độ tin cậy | Ngưỡng, đơn vị, mẫu số và điều kiện đo là gì? |
| **API contract / schema / event contract** | Kiểu dữ liệu, mã lỗi, trường bắt buộc, idempotency | Contract là bản đang triển khai hay bản cũ? |
| **Thiết kế / kiến trúc / mô hình dữ liệu** | Thành phần, luồng, quan hệ và ràng buộc | Thiết kế đã được phê duyệt và đồng bộ với code chưa? |
| **Prototype / UI / content design** | Bố cục, nhãn, hành vi tương tác | Đây là thiết kế tham khảo hay yêu cầu đã chốt? |
| **Chính sách / hợp đồng / quy định** | Quyền, bảo vệ dữ liệu, nghĩa vụ tuân thủ | Phạm vi pháp lý, vùng áp dụng và ngày hiệu lực nào? |
| **Runbook / vận hành / SLO** | Cảnh báo, phục hồi, sao lưu, năng lực vận hành | Ngưỡng nào bắt buộc? Ai sở hữu và xử lý sự cố? |
| **Incident / defect history** | Failure từng xảy ra, điều kiện kích hoạt, tác động | Đây là nguyên nhân đã xác nhận hay chỉ là suy đoán sau sự cố? |
| **Người dùng và chuyên gia nghiệp vụ** | Quy trình thực, ngoại lệ, kỳ vọng và nhu cầu | Người tham gia có đại diện đúng vai trò và thẩm quyền không? |
| **Hành vi hệ thống hiện tại / telemetry** | Điều gì đang xảy ra trong môi trường thật | Dữ liệu có đại diện, đủ mới, có thiên lệch hoặc thiếu quan sát không? |

### 3.1. Xếp hạng độ tin cậy của nguồn

Không nên chỉ dựa vào tên tài liệu hoặc việc thông tin nằm trong mã nguồn. Khi đánh giá nguồn, cân nhắc:

1. **Thẩm quyền:** người/đơn vị cung cấp có quyền xác định quy tắc đó không?
2. **Tính hiện hành:** nguồn áp dụng cho phiên bản, khách hàng, vùng và thời điểm nào?
3. **Tính nhất quán:** có mâu thuẫn với nguồn khác hoặc chính sách mới hơn không?
4. **Tính cụ thể:** có đủ điều kiện, ngưỡng, ngoại lệ và định nghĩa không?
5. **Khả năng truy nguyên:** có liên kết đến quyết định, ticket, phiên bản hoặc người phê duyệt không?
6. **Khả năng kiểm chứng:** có thể quan sát hoặc đo được kết quả không?

Một đoạn code đang chạy có thẩm quyền mô tả **hành vi hiện tại**, nhưng không nhất thiết có thẩm quyền định nghĩa **hành vi mong muốn**. Một tin nhắn trao đổi có thể chứa thông tin hữu ích, nhưng nếu mâu thuẫn với chính sách đã phê duyệt thì cần làm rõ trước khi dùng làm oracle.

### 3.2. Xung đột giữa các nguồn là tín hiệu cần xử lý

Ví dụ:

- User story nói lịch được xác nhận ngay.
- API contract mô tả trạng thái ban đầu là \`PENDING\`.
- Nhân viên cửa hàng nói phải xác nhận thủ công.

Không nên tự chọn một trong ba nguồn dựa trên sở thích. Cần xác định **quy trình nghiệp vụ có hiệu lực**, người sở hữu quyết định, phạm vi áp dụng và tài liệu cần cập nhật. Trong lúc chưa thống nhất, test có thể kiểm tra một số hành vi kỹ thuật đã rõ, nhưng không nên kết luận mục tiêu “đặt lịch thành công” đã được validation.

## 4. Những loại giả định ẩn trong căn cứ kiểm thử

Giả định có thể xuất hiện ở mọi chiều của một ca kiểm thử. Các nhóm dưới đây là checklist để rà soát, không phải danh sách đầy đủ.

### 4.1. Giả định về thuật ngữ và ý nghĩa nghiệp vụ

Các từ như “thành công”, “đã gửi”, “đã đặt”, “hoàn tất”, “hợp lệ”, “người dùng”, “đúng hạn” thường bị hiểu khác nhau.

| Câu trong tài liệu | Giả định chưa được xác minh | Câu hỏi cần làm rõ |
| --- | --- | --- |
| “Đặt lịch thành công” | Yêu cầu được tạo là đã giữ chỗ chắc chắn | Trạng thái nào xác nhận? Ai xác nhận? |
| “Đã gửi thông báo” | Nhà cung cấp nhận request nghĩa là người dùng đã nhận tin | Cần phân biệt queued, accepted, delivered hay read? |
| “Người dùng hợp lệ” | Chỉ cần có tài khoản | Cần kích hoạt, xác minh danh tính hay vai trò nào? |
| “Đơn bị hủy” | Đơn không còn tác dụng phụ | Có cần giải phóng kho, hoàn tiền và thông báo không? |

**Cách xử lý:** tạo từ điển thuật ngữ hoặc state model, thống nhất định nghĩa với người sở hữu nghiệp vụ và liên kết từng định nghĩa với acceptance criteria.

### 4.2. Giả định về giá trị biên, đơn vị và cách tính

Một con số thiếu đơn vị hoặc dấu so sánh có thể tạo ra expected result sai. Ví dụ “hủy trước 2 giờ” có thể có nghĩa:

- Còn ít nhất 2 giờ thì được hủy, đúng mốc 2 giờ vẫn được.
- Phải còn nhiều hơn 2 giờ, đúng mốc không được.
- Tính theo giờ lịch hay thời lượng thực đã trôi qua?
- Tính theo múi giờ cửa hàng hay múi giờ thiết bị?

Với tiền, cần làm rõ đơn vị nhỏ nhất, làm tròn, thuế, giảm giá trước/sau, tỷ giá và thời điểm khóa giá. Với dung lượng, cần phân biệt MB/MiB; với thời gian, cần quy định timezone và nguồn đồng hồ.

### 4.3. Giả định về trạng thái và thứ tự sự kiện

Tài liệu thường mô tả đường đi bình thường nhưng không nêu:

- Một trạng thái có thể chuyển sang những trạng thái nào?
- Sự kiện lặp hoặc đến muộn được xử lý ra sao?
- Có trạng thái trung gian, retry, timeout hay rollback không?
- Người dùng có thể thao tác ở hai thiết bị cùng lúc không?
- Điều gì xảy ra khi hai người cùng tranh một tài nguyên?

Ví dụ, “khách hủy lịch” chưa xác định có thể hủy khi lịch đang PENDING, CONFIRMED hay đang xử lý thanh toán. Một ca chỉ kiểm tra hủy lịch CONFIRMED không đại diện cho mọi trạng thái.

### 4.4. Giả định về vai trò, danh tính và quyền

“Người dùng có thể xem lịch của mình” ẩn nhiều điều:

- “Của mình” xác định theo user ID, số điện thoại, người đặt hay người được phục vụ?
- Nhân viên cửa hàng có quyền xem mọi lịch của chi nhánh hay chỉ lịch được phân công?
- Tài khoản bị khóa hoặc token hết hạn có được xem dữ liệu không?
- Quản trị viên có quyền vượt qua mọi ràng buộc không?
- API có tin user ID do client gửi lên không?

Không làm rõ mô hình quyền có thể khiến test pass trong vai trò đơn giản nhưng bỏ sót lỗ hổng truy cập chéo.

### 4.5. Giả định về dữ liệu và chất lượng dữ liệu

Test có thể giả định dữ liệu luôn đầy đủ, duy nhất, sạch, đúng chuẩn hóa hoặc đến đúng thứ tự. Trong thực tế có thể có:

- Giá trị null, rỗng, trùng, cũ hoặc không nhất quán.
- Unicode, khoảng trắng, chữ hoa/thường, định dạng ngày và số khác vùng.
- Bản ghi được nhập từ hệ thống cũ hoặc đồng bộ chậm.
- Dữ liệu đã thay đổi giữa lúc đọc và ghi.
- Dữ liệu nhạy cảm cần được ẩn hoặc giới hạn truy cập.

Nếu chỉ thử fixture “đẹp”, nhóm có thể vô tình xác nhận một giả định chưa đúng về chất lượng dữ liệu.

### 4.6. Giả định về tích hợp và hệ thống bên ngoài

Ví dụ “dịch vụ SMS trả thành công” chưa cho biết:

- Thành công ở đây là request được chấp nhận hay tin nhắn đã được chuyển tới điện thoại?
- Đối tác có retry không? Có thể gửi trùng không?
- Callback có chữ ký, có thể đến sai thứ tự hoặc sau nhiều phút không?
- Rate limit, timeout và lỗi tạm thời được xử lý thế nào?
- Sandbox có giống production về mã lỗi, timing và dữ liệu không?

Test dùng mock có thể xác nhận logic nội bộ, nhưng không chứng minh mọi hành vi của đối tác. Phải ghi rõ loại tích hợp được dùng làm bằng chứng.

### 4.7. Giả định về môi trường và điều kiện vận hành

Những câu như “hệ thống phản hồi nhanh”, “hỗ trợ Android”, “khôi phục được” không có nghĩa nếu thiếu:

- Build, cấu hình, phần cứng, browser/OS và phiên bản.
- Mô hình tải, số người dùng đồng thời, thời lượng và phân bố dữ liệu.
- Điều kiện mạng, độ trễ, mất kết nối và khôi phục.
- Tài nguyên, backup, vùng triển khai và phụ thuộc.
- Ngưỡng SLO, phân vị độ trễ, tỷ lệ lỗi và thời gian phục hồi.

### 4.8. Giả định về khả năng sử dụng và nhu cầu thật

“Giao diện dễ dùng” có thể chỉ là ý kiến của đội phát triển. Cần xác định ai dùng, mục tiêu nào, thiết bị nào, ngôn ngữ nào, khả năng tiếp cận nào và cách đo nhiệm vụ thành công. Đặc biệt, **đạt đặc tả không tự chứng minh validation** nếu căn cứ ban đầu bỏ sót nhu cầu người dùng.

## 5. Dấu hiệu nhận biết căn cứ có giả định chưa được xác minh

Khi đọc test basis, chú ý những dấu hiệu sau:

| Dấu hiệu | Rủi ro | Câu hỏi phản biện |
| --- | --- | --- |
| Từ định tính: “nhanh”, “dễ”, “thường”, “hợp lệ”, “ngay lập tức” | Không có tiêu chí đo hoặc nhiều cách hiểu | Nhanh bao lâu? Hợp lệ theo quy tắc nào? |
| Thiếu chủ thể hoặc vai trò | Không biết ai có quyền thực hiện | Khách, nhân viên hay quản trị viên? |
| Thiếu điều kiện trước/sau | Expected result phụ thuộc trạng thái không được nêu | Trạng thái ban đầu và tác dụng phụ là gì? |
| Thiếu biên và đơn vị | Có thể hiểu sai mốc, làm tròn, thời hạn | Đúng mốc có được tính không? Đơn vị và timezone nào? |
| Dùng từ “luôn”, “không bao giờ”, “mọi” | Khẳng định tuyệt đối không có phạm vi | Có ngoại lệ, giới hạn và điều kiện nào? |
| Một câu mô tả nhiều quy tắc | Bỏ sót nhánh và thứ tự ưu tiên | Các điều kiện xung đột được giải quyết ra sao? |
| Chỉ có happy path | Thiếu failure, retry, hủy, phân quyền và dữ liệu sai | Khi phụ thuộc lỗi hoặc hành động lặp thì sao? |
| Nguồn không ghi phiên bản/ngày hiệu lực | Có thể dùng chính sách cũ | Ai xác nhận nguồn còn hiệu lực? |
| Mâu thuẫn giữa tài liệu, UI, API và hành vi hiện tại | Không biết oracle nào đúng | Ai là owner có thẩm quyền giải quyết? |
| Expected result được suy ra từ code hiện tại | Có nguy cơ hợp thức hóa defect | Có yêu cầu hoặc quyết định độc lập xác nhận không? |
| Test không chỉ ra nguồn của expected result | Khó review và truy nguyên | Expected lấy từ requirement, contract hay giả định nào? |

Một câu hỏi rất hữu ích khi review test case là:

> **“Nếu người khác hỏi vì sao kết quả mong đợi phải là như vậy, tôi có thể chỉ ra nguồn có thẩm quyền và điều kiện áp dụng không?”**

Nếu câu trả lời chỉ là “tôi nghĩ người dùng sẽ muốn thế”, “hệ thống cũ làm vậy” hoặc “API hiện đang trả như vậy”, cần ghi nhận giả định và xác minh thêm.

## 6. Ví dụ xuyên suốt: làm rõ chính sách giữ chỗ trong ứng dụng đặt lịch

Giả sử căn cứ ban đầu có ba câu:

1. “Mỗi khung giờ có sức chứa tối đa 2 xe.”
2. “Khách có thể gửi yêu cầu đặt lịch cho khung giờ còn chỗ.”
3. “Nhân viên xử lý yêu cầu đặt lịch.”

Ba câu trên chưa đủ để thiết kế đầy đủ các ca kiểm thử. Các giả định có thể xuất hiện:

| ID | Giả định ẩn | Vì sao ảnh hưởng kết quả test? | Câu hỏi cần xác minh |
| --- | --- | --- | --- |
| A-01 | Yêu cầu gửi lên lập tức chiếm một suất | Quyết định có cho khách thứ ba đặt cùng slot không | Suất bị chiếm ở trạng thái PENDING hay chỉ CONFIRMED? |
| A-02 | PENDING tự hết hạn sau một khoảng thời gian | Ảnh hưởng sức chứa và luồng khôi phục slot | Có thời hạn giữ không? Bao lâu? Hết hạn theo đồng hồ nào? |
| A-03 | Nhân viên có thể xác nhận bất cứ lúc nào | Có thể vượt sức chứa nếu nhiều lịch chờ | Khi xác nhận cần kiểm tra lại capacity hay đã giữ suất từ đầu? |
| A-04 | Hai yêu cầu đồng thời được xử lý tuần tự | Có thể bỏ sót race condition | Hệ thống bảo đảm nguyên tử/đồng bộ bằng cách nào? |
| A-05 | Hủy lịch luôn giải phóng suất ngay | Ảnh hưởng slot hiển thị và khách khác | Lịch nào được giải phóng? Có trạng thái chờ hoàn tiền không? |
| A-06 | Sức chứa 2 áp dụng cho mọi dịch vụ và nhân viên | Có thể có dịch vụ cần thời lượng/tài nguyên khác nhau | Capacity được xác định theo cửa hàng, dịch vụ, kỹ thuật viên hay slot? |
| A-07 | Giờ hẹn dùng timezone của thiết bị | Có thể lệch giờ khi khách ở vùng khác | Múi giờ chuẩn và cách xử lý giờ đổi mùa là gì? |

### 6.1. Viết câu hỏi làm rõ thay vì gửi một câu “yêu cầu chưa rõ”

Một yêu cầu làm rõ hữu ích cần nêu:

- **Nguồn:** câu hoặc tài liệu nào đang thiếu thông tin.
- **Điều chưa biết:** có những cách hiểu nào đang có thể xảy ra.
- **Hệ quả:** mỗi cách hiểu dẫn đến kết quả kiểm thử/sản phẩm khác nhau thế nào.
- **Người trả lời:** ai có thẩm quyền xác định quy tắc.
- **Thời điểm cần có câu trả lời:** trước khi thiết kế, trước khi chạy hay trước quyết định phát hành.

Ví dụ câu hỏi cho A-01:

> “Khi khách gửi yêu cầu đặt lịch, trạng thái PENDING có chiếm một trong hai suất của khung giờ không? Nếu hai khách gửi đồng thời khi còn một suất, hệ thống phải giữ chỗ theo thứ tự nhận request, theo thời điểm nhân viên xác nhận hay theo cơ chế khác? Vui lòng xác định trạng thái nào làm giảm capacity và hành vi mong đợi khi hết suất.”

Câu hỏi này đưa ra điểm chưa rõ và tình huống có tác động. Nó không gợi ý rằng một trong các phương án đã được quyết định.

### 6.2. Xác minh giả định bằng bằng chứng

Giả sử chủ nghiệp vụ xác nhận:

1. PENDING **không** chiếm suất.
2. Chỉ khi nhân viên xác nhận, hệ thống mới giữ một suất; lúc đó phải kiểm tra capacity một cách nguyên tử.
3. Nếu đã hết suất khi nhân viên xác nhận, yêu cầu không được chuyển sang CONFIRMED; nhân viên cần đề xuất khung khác.
4. PENDING hết hạn sau 30 phút nếu chưa được xử lý; thời điểm được tính theo đồng hồ máy chủ UTC.

Lúc này, bốn quy tắc trên có thể trở thành căn cứ mới nếu được ghi nhận trong yêu cầu hoặc quyết định được phê duyệt. Các ca kiểm thử được thiết kế lại:

| Test ID | Tiền điều kiện / hành động | Expected result theo căn cứ đã xác nhận |
| --- | --- | --- |
| BK-01 | Slot có 2 suất, 0 lịch CONFIRMED; hai khách gửi PENDING | Cả hai yêu cầu có thể ở PENDING; capacity xác nhận chưa giảm |
| BK-02 | Slot có 2 suất, đã có 2 lịch CONFIRMED; khách gửi yêu cầu mới | Hệ thống không cho tạo yêu cầu như thể còn suất; phản hồi hết chỗ theo hợp đồng |
| BK-03 | Slot còn 1 suất; hai nhân viên xác nhận hai PENDING gần đồng thời | Chỉ một lịch mới chuyển CONFIRMED; lịch còn lại vẫn ở trạng thái phù hợp và có thông báo không còn suất |
| BK-04 | PENDING được tạo cách thời điểm test 29 phút 59 giây | Chưa hết hạn nếu đồng hồ chuẩn hóa và quy tắc là hết hạn sau 30 phút |
| BK-05 | PENDING đúng mốc 30 phút theo quy tắc hết hạn đã chốt | Hết hạn; không được xác nhận theo quy trình PENDING còn hiệu lực |
| BK-06 | PENDING đã hết hạn, nhân viên cố xác nhận | Từ chối; không giữ suất và yêu cầu tạo/đề xuất lịch mới theo chính sách |
| BK-07 | Một lịch CONFIRMED bị hủy hợp lệ | Capacity được giải phóng đúng theo quy tắc; trạng thái và số suất nhất quán |

Lưu ý: BK-01 cho thấy **số yêu cầu PENDING không đồng nghĩa số suất đã giữ**. Nếu test trước đó kỳ vọng hai PENDING chiếm cả hai suất, expected result cần sửa theo quy tắc mới được xác nhận. Đây là thay đổi căn cứ, không phải sửa test tùy tiện.

### 6.3. Nếu chưa có câu trả lời thì làm gì?

Không được tự chọn quy tắc để làm test trông hoàn chỉnh. Có thể:

- Tiếp tục test những điều kiện đã rõ, chẳng hạn kiểm tra API yêu cầu có schema hợp lệ.
- Ghi A-01 là **UNVERIFIED**, đánh giá rủi ro và người chịu trách nhiệm.
- Đánh dấu test cần oracle cho hành vi capacity là **BLOCKED** hoặc **INCONCLUSIVE**, tùy việc chưa chạy hay đã chạy nhưng chưa thể kết luận.
- Đưa yêu cầu làm rõ vào backlog với hạn cần giải quyết.
- Nếu dự án cần quyết định tạm thời, yêu cầu người có thẩm quyền chấp nhận giả định, ghi rõ phạm vi, thời hạn và rủi ro; không biến quyết định tạm thời thành quy tắc vĩnh viễn.

## 7. Quy trình nhận diện và xác minh giả định trong test basis

### Bước 1 — Xác định câu hỏi kiểm thử trước khi đọc chi tiết

Làm rõ mục tiêu: đang kiểm tra hành vi nào, rủi ro nào, cho nhóm người dùng nào và trên phiên bản nào? Nếu không có mục tiêu, việc rà soát dễ trở thành danh sách câu hỏi rời rạc.

### Bước 2 — Thu thập và lập nguồn căn cứ

Liệt kê tài liệu, quyết định, hợp đồng, mô hình, người có trách nhiệm và dữ liệu vận hành được sử dụng. Ghi phiên bản/ngày hiệu lực và đường dẫn truy nguyên. Nếu hai nguồn mâu thuẫn, đánh dấu xung đột; không âm thầm ưu tiên nguồn dễ truy cập nhất.

### Bước 3 — Đọc bằng checklist giả định

Rà các chiều:

1. Thuật ngữ và định nghĩa.
2. Vai trò, quyền và danh tính.
3. Dữ liệu, kiểu, đơn vị, biên và chuẩn hóa.
4. Trạng thái, sự kiện, thứ tự, retry và timeout.
5. Thời gian, múi giờ, thời hạn và đồng hồ.
6. Tích hợp, contract, phụ thuộc và lỗi ngoài hệ thống.
7. Môi trường, cấu hình, tải và nền tảng.
8. Bảo mật, riêng tư, tuân thủ và lưu trữ.
9. Nhu cầu người dùng và bối cảnh thực tế.
10. Ngoại lệ, điều kiện không khả thi và phạm vi ngoài hỗ trợ.

### Bước 4 — Chuyển nhận định thành câu hỏi có thể trả lời

Tránh câu “cần làm rõ logic”. Viết câu hỏi cụ thể, nêu các lựa chọn có thể xảy ra và kết quả khác nhau. Một câu hỏi có thể được trả lời bằng văn bản yêu cầu, quyết định của owner, contract, prototype, thử nghiệm thực tế hoặc bằng chứng khác tùy bản chất.

### Bước 5 — Đánh giá mức độ ảnh hưởng nếu giả định sai

Xem xét tác động đến tiền, dữ liệu, quyền riêng tư, an toàn, tuân thủ, trải nghiệm, vận hành và độ tin cậy. Giả định về màu sắc nút có thể có ảnh hưởng nhỏ; giả định về ai được xem hồ sơ có thể gây rủi ro nghiêm trọng.

### Bước 6 — Xác minh với đúng nguồn

Chọn cách xác minh phù hợp:

| Loại chưa biết | Nguồn/phương pháp xác minh |
| --- | --- |
| Quy tắc nghiệp vụ | Product owner, nghiệp vụ, quyết định được phê duyệt |
| Hành vi API | Contract hiện hành, API owner, kiểm tra schema và phiên bản |
| Kiến trúc/transaction | Kiến trúc sư, code path, thiết kế dữ liệu, thử nghiệm tích hợp |
| Quyền riêng tư/bảo mật | Owner bảo mật, chính sách, ma trận quyền và kiểm thử có thẩm quyền |
| Nhu cầu/khả năng sử dụng | Người dùng đại diện, quan sát nhiệm vụ, nghiên cứu UX |
| Hiệu năng/vận hành | SLO, chủ dịch vụ, mô hình tải, metrics và môi trường đại diện |
| Dữ liệu thực tế | Data owner, data dictionary, profiling có kiểm soát và khử định danh |

Không phải mọi giả định đều có thể giải quyết bằng cách hỏi một người. Với giả định kỹ thuật, cần kiểm tra thiết kế hoặc thử nghiệm; với giả định về nhu cầu, cần bằng chứng từ người dùng chứ không chỉ ý kiến nội bộ.

### Bước 7 — Cập nhật test basis và thiết kế test

Sau khi xác minh, ghi lại quyết định ở nguồn có thẩm quyền, cập nhật phiên bản hoặc liên kết, rồi sửa test condition, dữ liệu và expected result chịu ảnh hưởng. Nếu quyết định chỉ có hiệu lực trong một phiên bản hoặc một nhóm khách, cần thể hiện điều kiện áp dụng.

### Bước 8 — Theo dõi phần chưa giải quyết

Không đóng một giả định chỉ vì nhóm đã hỏi. Chỉ chuyển trạng thái khi có bằng chứng, quyết định hoặc chấp nhận rủi ro được ghi nhận. Đặt người chịu trách nhiệm, ngày cần xem lại và hành động khi điều kiện thay đổi.

## 8. Đánh giá ưu tiên cho các giả định chưa được xác minh

Không phải giả định nào cũng cần dừng toàn bộ kiểm thử. Hãy ưu tiên theo hậu quả nếu sai, khả năng sai, độ không chắc chắn và mức độ ảnh hưởng tới expected result.

### 8.1. Ma trận ưu tiên minh họa

| Mức | Mô tả | Hành động thường phù hợp |
| --- | --- | --- |
| **Critical** | Nếu sai có thể gây mất tiền/dữ liệu, lộ thông tin, rủi ro an toàn hoặc vi phạm nghĩa vụ nghiêm trọng; test phụ thuộc trực tiếp vào nó | Làm rõ trước khi kết luận; xem xét dừng phạm vi bị ảnh hưởng hoặc cần quyết định có thẩm quyền |
| **High** | Có thể làm sai hành vi nghiệp vụ cốt lõi, trạng thái hoặc quyết định phát hành | Ưu tiên xác minh trong refinement/test planning; không báo PASS dựa trên suy đoán |
| **Medium** | Ảnh hưởng một phần trải nghiệm hoặc nhánh ít dùng, có thể kiểm soát tạm thời | Ghi nhận, xác minh theo mốc và thêm test khi đủ căn cứ |
| **Low** | Ảnh hưởng nhỏ, ít khả năng thay đổi kết luận chính | Có thể theo dõi trong backlog, vẫn ghi nguồn và điều kiện |

Ví dụ:

| ID | Giả định | Hậu quả nếu sai | Ưu tiên minh họa |
| --- | --- | --- | --- |
| A-01 | PENDING có chiếm suất không? | Đặt vượt capacity hoặc từ chối khách hợp lệ | High |
| A-02 | Ai được xem lịch cá nhân? | Lộ dữ liệu riêng tư | Critical |
| A-03 | Thời hạn 30 phút tính từ UTC hay giờ thiết bị? | Giữ/hết chỗ sai thời điểm | High |
| A-04 | Nhãn nút phụ dùng màu xanh hay xám? | Có thể giảm nhất quán thị giác, tùy bối cảnh | Low/Medium |
| A-05 | SMS accepted đồng nghĩa đã delivered? | Khách không nhận thông tin nhưng hệ thống tưởng đã gửi | Medium/High tùy quy trình |

Các mức là đánh giá định tính minh họa. Đội dự án cần thống nhất thang đo, người đánh giá và hậu quả cụ thể. Không nên dùng phép nhân điểm số giả chính xác để thay thế phán đoán về rủi ro nghiêm trọng.

### 8.2. Khi nào được tiếp tục với giả định tạm thời?

Có thể tiếp tục một phần công việc nếu:

- Giả định được ghi rõ và có người sở hữu.
- Phạm vi phụ thuộc vào giả định được nhận diện.
- Có thể tách các test không phụ thuộc giả định khỏi các test cần oracle chưa rõ.
- Người có thẩm quyền chấp nhận tạm thời nếu cần đưa ra quyết định.
- Có ngày hết hạn hoặc điều kiện phải xác minh lại.
- Báo cáo không trình bày bằng chứng tạm thời như kết luận đã xác minh.

Ví dụ, nhóm có thể tiếp tục kiểm tra schema API đặt lịch, xác thực token và lỗi dữ liệu độc lập với chính sách giữ chỗ. Nhưng không nên kết luận số suất sau khi gửi PENDING là đúng nếu chưa biết PENDING có giữ suất hay không.

## 9. Sổ đăng ký giả định (Assumption Register)

Một bảng ghi nhận ngắn giúp các nhóm nhìn thấy những điều đang được coi là đúng. Có thể dùng cấu trúc:

| Trường | Ý nghĩa |
| --- | --- |
| **Assumption ID** | Mã định danh ổn định để truy vết |
| **Phát biểu giả định** | Viết một câu rõ, không gộp nhiều nhận định |
| **Nguồn liên quan** | Tài liệu/đoạn yêu cầu/API/quan sát làm phát sinh câu hỏi |
| **Lý do cần xác minh** | Mâu thuẫn, thiếu định nghĩa, nguồn cũ hoặc suy luận |
| **Rủi ro nếu sai** | Hậu quả đối với sản phẩm, test và quyết định |
| **Mức ưu tiên** | Critical/High/Medium/Low theo thang của đội |
| **Người xác minh / owner** | Người có thẩm quyền hoặc người chịu trách nhiệm thu bằng chứng |
| **Cách xác minh** | Review, câu hỏi, contract, thử nghiệm, dữ liệu hoặc nghiên cứu người dùng |
| **Trạng thái** | Unverified, In progress, Verified, Rejected, Accepted temporarily, Obsolete |
| **Bằng chứng / quyết định** | Liên kết, phiên bản, ngày và kết luận |
| **Test bị ảnh hưởng** | Test ID, oracle, dữ liệu, môi trường |
| **Ngày xem lại** | Mốc hoặc sự kiện phải kiểm tra lại |

### 9.1. Ví dụ sổ đăng ký cho ứng dụng đặt lịch

| ID | Giả định | Rủi ro | Owner / cách xác minh | Trạng thái minh họa |
| --- | --- | --- | --- | --- |
| A-01 | PENDING không giữ chỗ | Đặt trùng/capacity sai | Chủ nghiệp vụ xác nhận state model | Verified — theo quyết định BK-DEC-04 |
| A-02 | Hết hạn sau 30 phút theo UTC | Hết hạn sớm/muộn | Product owner + API owner xác nhận đồng hồ | In progress |
| A-03 | SMS accepted nghĩa là đã giao đến điện thoại | Khách không nhận thông báo | Đối chiếu contract nhà cung cấp và delivery receipt | Unverified |
| A-04 | Nhân viên chỉ được xem lịch thuộc cửa hàng mình | Lộ dữ liệu chéo chi nhánh | Owner phân quyền phê duyệt ma trận quyền | Verified — policy phiên bản 2 |
| A-05 | Mỗi slot có sức chứa cố định 2 xe | Đặt vượt/đặt thiếu suất | Nghiệp vụ kiểm tra theo dịch vụ và kỹ thuật viên | Rejected — capacity phụ thuộc loại dịch vụ |

Đây là dữ liệu minh họa. Trong dự án, cần lưu liên kết thực tế và nội dung quyết định, không tạo mã/phiên bản giả như thể đã tồn tại.

### 9.2. Định nghĩa trạng thái cho nhất quán

- **Unverified:** đã nhận diện nhưng chưa có bằng chứng đủ tin cậy.
- **In progress:** đã có người phụ trách và đang thu thập bằng chứng.
- **Verified:** có nguồn/quan sát/đồng thuận có thẩm quyền xác nhận phát biểu đúng trong phạm vi cụ thể.
- **Rejected:** bằng chứng cho thấy phát biểu giả định sai.
- **Accepted temporarily:** người có thẩm quyền chấp nhận dùng tạm, kèm phạm vi, rủi ro và hạn xem lại.
- **Obsolete:** không còn áp dụng vì yêu cầu/phạm vi đã thay đổi; giữ lịch sử để truy vết.

**Verified không có nghĩa đúng trong mọi phiên bản hoặc mọi môi trường.** Cần ghi điều kiện áp dụng. Một quyết định verified cho V2 không tự động đúng với V3 nếu chính sách thay đổi.

## 10. Biến giả định đã được xác minh thành căn cứ và test case

Khi nhận được câu trả lời, đừng chỉ sửa một dòng expected result. Hãy đảm bảo toàn bộ căn cứ và test liên quan được cập nhật đồng bộ:

1. Ghi quyết định hoặc yêu cầu mới tại nguồn chính thức.
2. Ghi người xác nhận, ngày, phiên bản và phạm vi áp dụng.
3. Cập nhật từ điển thuật ngữ, mô hình trạng thái, API contract hoặc dữ liệu nếu có liên quan.
4. Liên kết assumption ID với requirement/risk ID.
5. Xem lại test condition, tiền điều kiện, dữ liệu, expected result và điểm quan sát.
6. Chạy lại các test bị ảnh hưởng, retest defect nếu có và regression theo rủi ro.
7. Cập nhật sổ giả định và báo cáo những giả định còn mở.

### 10.1. Ví dụ chuyển từ giả định sang test

**Trước xác minh**

~~~text
Assumption A-01: PENDING có giữ một suất.
Nguồn: Câu "khách gửi yêu cầu đặt lịch".
Trạng thái: UNVERIFIED.
Test phụ thuộc: BK-01, BK-03.
Không đủ căn cứ để kết luận capacity sau khi tạo PENDING.
~~~

**Sau xác minh**

~~~text
Decision BK-DEC-04:
  PENDING không giữ suất.
  Chỉ chuyển CONFIRMED mới chiếm capacity.
  Khi xác nhận, kiểm tra capacity nguyên tử.
  Owner: Product owner / nghiệp vụ cửa hàng.
  Áp dụng: Booking policy V2.

Assumption A-01:
  Status: REJECTED (giả định ban đầu sai).
  Test basis: Booking policy V2, decision BK-DEC-04.
  Test update: BK-01, BK-03 và các ca hết hạn/đồng thời.
~~~

Khi giả định bị bác bỏ, cần ghi **phát biểu cũ sai** và liên kết quyết định mới. Không nên đơn giản đổi trạng thái thành Verified vì điều đó làm mất lịch sử hiểu sai ban đầu.

## 11. Cách viết câu hỏi làm rõ hiệu quả

Một câu hỏi tốt giúp người nhận trả lời bằng quyết định hoặc bằng chứng cụ thể:

| Câu hỏi yếu | Câu hỏi tốt hơn |
| --- | --- |
| “Logic đặt lịch chưa rõ, giải thích giúp.” | “PENDING có giữ suất không? Nếu hai yêu cầu cùng gửi khi còn một suất, quy tắc chọn yêu cầu được xác nhận là gì?” |
| “Hệ thống nhanh không?” | “Ngưỡng p95 của API tạo lịch là bao nhiêu, đo với tải và môi trường nào, tỷ lệ lỗi tối đa là bao nhiêu?” |
| “Có hỗ trợ hủy không?” | “Vai trò nào được hủy ở trạng thái PENDING/CONFIRMED, trước giờ hẹn bao lâu, và trạng thái sau hủy là gì?” |
| “SMS thành công nghĩa là sao?” | “Contract phân biệt accepted, sent, delivered và failed thế nào? Hệ thống có nhận delivery callback không?” |
| “Dữ liệu hợp lệ là gì?” | “Trường số điện thoại chấp nhận mã quốc gia, khoảng trắng, số 0 đầu và định dạng nào? Quy tắc chuẩn hóa trước khi so trùng ra sao?” |
| “Ai được xem dữ liệu?” | “Vai trò khách, nhân viên cửa hàng, quản lý chi nhánh và hỗ trợ có quyền đọc/sửa trường nào, trong phạm vi chi nhánh nào?” |

Nếu người nhận không thể trả lời ngay, có thể đưa các lựa chọn và nêu hệ quả của mỗi lựa chọn, nhưng không nên dẫn dắt họ chọn phương án thuận tiện cho test. Cần ghi quyết định cuối cùng và người chịu trách nhiệm.

## 12. Tránh biến giả định thành defect giả hoặc bỏ sót defect thật

| Tình huống | Nguy cơ kết luận sai | Cách xử lý |
| --- | --- | --- |
| Expected result dựa trên giả định chưa được duyệt | Báo defect dù sản phẩm có thể đúng | Tạm dừng kết luận, xác minh oracle |
| Test lấy behavior hiện tại làm expected | Hợp thức hóa defect cũ | Tìm nguồn yêu cầu độc lập |
| Hai tài liệu mâu thuẫn | Chọn tùy tiện một nguồn và mở bug sai | Tạo issue làm rõ, xác định owner và phạm vi |
| Test PASS trên mock | Tưởng đã xác minh phụ thuộc ngoài | Ghi loại môi trường, thêm contract/integration test phù hợp |
| Dữ liệu production quan sát được nhưng không đại diện | Suy rộng hành vi từ một mẫu nhỏ | Kiểm tra phân bố, sampling và bối cảnh |
| Requirement thiếu ngoại lệ | Test chỉ chạy happy path | Đặt câu hỏi về failure, trạng thái, quyền, retry và biên |
| Người có quyền quyết định chấp nhận giả định tạm thời | Nhóm coi đó là quy tắc vĩnh viễn | Ghi phạm vi, hạn, risk owner và điều kiện xem lại |

Khi căn cứ chưa rõ, kết quả hợp lệ có thể là **INCONCLUSIVE** hoặc **BLOCKED**. Đó là thông tin về mức độ sẵn sàng của test basis, không phải thất bại của người kiểm thử. Ghi nhận sớm giúp dự án đưa ra quyết định có hiểu biết hơn.

## 13. Thực hành: phát hiện giả định trước khi viết test

### Bài 1 — Tìm giả định trong một câu yêu cầu

Yêu cầu: “Hệ thống tự động gửi thông báo cho khách khi đơn hoàn tất.”

Hãy liệt kê ít nhất sáu câu hỏi cần làm rõ trước khi thiết kế test.

**Gợi ý trả lời:**

1. “Hoàn tất” là trạng thái nào, ai được phép chuyển?
2. Kênh thông báo là SMS, email, push hay nhiều kênh?
3. “Gửi” là tạo yêu cầu gửi, nhà cung cấp chấp nhận hay người dùng nhận được?
4. Có retry khi lỗi tạm thời không? Có thể gửi trùng không?
5. Dữ liệu nào được phép đưa vào nội dung thông báo?
6. Nếu địa chỉ liên hệ không hợp lệ thì trạng thái đơn có đổi không?
7. Có SLA/thời gian tối đa để gửi không?
8. Người dùng có thể tắt thông báo hay thay đổi tùy chọn không?

### Bài 2 — Phân loại thông tin

Gắn nhãn **REQUIREMENT**, **ASSUMPTION**, **OBSERVATION**, **HYPOTHESIS** hoặc **DECISION**:

1. “API hiện trả PENDING khi tạo lịch.” (Quan sát từ build staging.)
2. “PENDING chắc chắn giữ một suất.” (Chưa ai xác nhận.)
3. “Có thể race condition vì hai request cùng đọc capacity trước khi ghi.” (Giả thuyết điều tra.)
4. “Chủ nghiệp vụ phê duyệt PENDING không giữ chỗ trong policy V2.” (Quyết định được ghi nhận.)
5. “Không được xác nhận quá hai lịch trong một slot.” (Yêu cầu đã được phê duyệt.)

**Gợi ý:** (1) OBSERVATION; (2) ASSUMPTION; (3) HYPOTHESIS; (4) DECISION; (5) REQUIREMENT. Một quyết định có thể được chuyển vào test basis như căn cứ chính thức sau khi được quản lý đúng cách.

### Bài 3 — Đánh giá nguồn căn cứ

Bạn nhận ba thông tin:

- Tài liệu yêu cầu cũ nói chỉ quản lý được hủy lịch.
- API mới cho phép chủ lịch gửi request hủy.
- Nhân viên vận hành nói khách thường gọi điện để hủy.

Bạn sẽ dùng thông tin nào làm expected result? Cần hỏi ai và bằng chứng gì?

**Gợi ý:** Chưa nên chọn một nguồn đơn lẻ. Xác định chính sách hiện hành và owner nghiệp vụ, phạm vi API mới, quy trình vận hành và mục tiêu người dùng. Có thể kiểm tra hành vi API quan sát được, nhưng không coi nó là yêu cầu đúng. Cần một quyết định/requirement có thẩm quyền về vai trò, trạng thái và điều kiện hủy.

### Bài 4 — Tạo Assumption Register

Với câu “Báo cáo được tải nhanh”, viết ba giả định, đánh giá hậu quả nếu sai và chỉ ra cách xác minh.

**Gợi ý:** “Nhanh” có thể là thời gian tạo file, tải xuống hay hiển thị; dữ liệu có thể có 100 hoặc 1 triệu dòng; đo trên mạng nội bộ hay thiết bị người dùng. Làm rõ p95/giới hạn thời gian, khối lượng, môi trường, số người dùng đồng thời và loại file. Ghi người sở hữu tiêu chí và cách đo.

### Bài 5 — Quyết định có nên tiếp tục kiểm thử

Một yêu cầu thanh toán nói “giao dịch thành công thì đơn được hoàn tất”, nhưng không định nghĩa:

- Thành công tại cổng thanh toán hay khi callback được xác minh?
- Callback có thể đến lặp không?
- Nếu đơn bị hủy trước khi callback đến thì xử lý thế nào?

Bạn có thể tiếp tục kiểm thử những gì, và phần nào cần BLOCKED/INCONCLUSIVE?

**Gợi ý:** Có thể tiếp tục kiểm tra schema, quyền, dữ liệu đầu vào và những quy tắc độc lập đã rõ. Các test kết luận trạng thái cuối, retry, callback lặp hoặc giao dịch đến muộn cần oracle đã được xác nhận; nếu chưa có thì đánh dấu chưa thể kết luận và yêu cầu làm rõ vì rủi ro tài chính cao.

## 14. Checklist review căn cứ trước khi thiết kế test

- [ ] Đã xác định **test basis** và nguồn/phiên bản/ngày hiệu lực của từng phần quan trọng.
- [ ] Đã phân biệt test basis với test object, test condition, test case và test oracle.
- [ ] Các thuật ngữ nghiệp vụ có định nghĩa thống nhất.
- [ ] Các vai trò, quyền, phạm vi dữ liệu và ngoại lệ đã rõ.
- [ ] Giá trị biên, đơn vị, timezone, làm tròn và cách tính có căn cứ.
- [ ] Trạng thái, sự kiện, thứ tự, retry, timeout, hủy và phục hồi đã được xem xét.
- [ ] Contract tích hợp và khác biệt mock/sandbox/production được ghi nhận.
- [ ] Môi trường, nền tảng, tải và ngưỡng đo được xác định khi cần.
- [ ] Nhu cầu người dùng và bối cảnh validation không chỉ dựa vào ý kiến của đội phát triển.
- [ ] Các giả định chưa xác minh có ID, owner, mức rủi ro, cách xác minh và ngày xem lại.
- [ ] Mâu thuẫn giữa nguồn được xử lý qua người có thẩm quyền, không tự chọn một nguồn.
- [ ] Test có oracle chưa rõ được đánh dấu BLOCKED/INCONCLUSIVE hoặc có quyết định tạm thời được ghi rõ.
- [ ] Sau khi xác minh, requirement, test case, dữ liệu và báo cáo được cập nhật đồng bộ.

## 15. Ghi nhớ

**Căn cứ kiểm thử quyết định ta đang hỏi câu gì và dựa vào đâu để đánh giá câu trả lời.** Nếu căn cứ chứa giả định chưa được xác minh, test có thể được thực thi hoàn hảo nhưng vẫn đưa ra kết luận sai. Người kiểm thử cần nhận ra những từ mơ hồ, điều kiện thiếu, nguồn mâu thuẫn và quy tắc được suy ra từ hành vi hiện tại.

Hãy ghi giả định thành thông tin có thể truy vết, xác minh với đúng nguồn hoặc bằng chứng, đánh giá hậu quả nếu sai, rồi mới dùng nó làm oracle. Khi chưa đủ căn cứ, nói rõ điều chưa biết và giới hạn kết luận. **Một bộ test đáng tin không chỉ có bước chạy đúng; nó phải dựa trên hiểu biết đúng và được xác nhận về điều cần kiểm thử.**

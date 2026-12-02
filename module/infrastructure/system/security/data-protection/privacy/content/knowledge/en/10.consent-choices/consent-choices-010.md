# Bằng chứng và audit trail của đồng ý

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một hệ thống cần lưu **bằng chứng về sự đồng ý** khi hoạt động xử lý thực sự dựa trên đồng ý, và vì sao một cờ `consent=true` thường không đủ để giải trình.
2. Xác định những yếu tố cần kiểm chứng: **ai đã thực hiện hành động, đồng ý cho mục đích nào, được thông tin gì, bằng cách nào, tại thời điểm nào và đã thay đổi/rút lại ra sao**.
3. Thiết kế **audit trail (dấu vết kiểm toán)** dạng sự kiện, bảo đảm truy vết lịch sử mà không ghi thừa dữ liệu cá nhân.
4. Phân biệt **sự kiện đồng ý**, **trạng thái đồng ý hiện hành**, **bản thông báo được hiển thị** và **quyết định cho phép xử lý** của hệ thống.
5. Xử lý trường hợp thay đổi lựa chọn, rút lại đồng ý, đổi phiên bản thông báo, đổi mục đích, đồng bộ với đối tác và yêu cầu của chủ thể dữ liệu.
6. Kết hợp bằng chứng và audit trail với **Privacy by Design**, bảo mật, thời hạn lưu, giảm thu thập, minh bạch và đánh giá tác động quyền riêng tư.

> **Ý chính:** Bằng chứng đồng ý không phải là một ô checkbox hay chuỗi chữ “đã đồng ý”. Cần có khả năng xác định **nội dung và phạm vi mà cá nhân thực sự lựa chọn**, kiểm tra việc hệ thống chỉ xử lý trong phạm vi còn hiệu lực và chứng minh các thay đổi được ghi nhận. Audit trail phải phục vụ trách nhiệm giải trình, không trở thành một kho theo dõi người dùng vô hạn.

**Phạm vi pháp lý:** Bài học trình bày mô hình kỹ thuật và quản trị. Điều kiện đồng ý hợp lệ, trường hợp phải có đồng ý, quyền của người đại diện, nghĩa vụ chứng minh, thời hạn lưu bằng chứng và quy định về rút lại đồng ý **phụ thuộc hệ thống pháp luật và loại hoạt động xử lý áp dụng**. Những nguyên tắc quen thuộc như đồng ý rõ ràng, có thông tin, theo mục đích và có thể rút lại được nêu như khuôn mẫu thiết kế; không mặc định một quốc gia sử dụng nguyên vẹn tất cả điều kiện của quốc gia khác.

## 2. Sự đồng ý, lựa chọn và cơ sở xử lý

### 2.1. Không phải mọi hoạt động xử lý đều phải dựa trên đồng ý

**Sự đồng ý (consent)** có thể là một căn cứ hoặc điều kiện cho phép xử lý dữ liệu cá nhân trong một số tình huống. Tùy pháp luật áp dụng, một hoạt động có thể được phép hoặc yêu cầu thực hiện theo căn cứ/điều kiện khác. Vì thế:

- Không nên buộc người dùng nhấn “Đồng ý” cho mọi xử lý mà tổ chức thực hiện.
- Không nên ngụ ý rằng nếu người dùng không đồng ý thì tổ chức luôn không thể xử lý bất kỳ dữ liệu nào.
- Không nên gộp chức năng cốt lõi và những mục đích phụ trợ độc lập thành một lựa chọn nếu quy định và thực tế đòi phân tách.
- Không nên dùng đồng ý như cách biện minh cho một hoạt động **thu thập vượt mức, không rõ mục đích hoặc không phù hợp**.

Trong thiết kế hệ thống, cần xác định **mục đích và điều kiện pháp lý** trước; chỉ đưa hoạt động vào quy trình quản lý consent nếu đồng ý là căn cứ hoặc điều kiện phù hợp.

### 2.2. “Lựa chọn” không phải lúc nào cũng là “đồng ý pháp lý”

Một người dùng có thể chọn **giao diện tối**, **ngôn ngữ hiển thị**, **nhận thông báo trong ứng dụng** hoặc **đề xuất theo chủ đề**. Những lựa chọn này có thể là cài đặt sản phẩm, không nhất thiết là sự đồng ý theo nghĩa pháp lý. Ngược lại, việc cho phép chia sẻ dữ liệu với đối tác quảng cáo có thể đòi quản lý sự đồng ý hoặc điều kiện riêng theo quy định áp dụng.

Nên phân loại rõ:

| Tình huống | Bản chất có thể có | Điều cần lưu |
| --- | --- | --- |
| Chọn ngôn ngữ giao diện | Cài đặt trải nghiệm | Giá trị lựa chọn, thời điểm thay đổi nếu cần |
| Chọn kênh nhắc lịch | Lựa chọn chức năng; có thể liên quan điều kiện xử lý | Kênh được chọn và các điều kiện xử lý phù hợp |
| Cho phép mục đích phân tích phụ trợ khi đồng ý là căn cứ áp dụng | Sự đồng ý cho mục đích xác định | Bằng chứng về phạm vi, thông tin đã xem, hành động và thời điểm |
| Rút lại đồng ý tiếp thị | Thay đổi căn cứ/lựa chọn cho mục đích liên quan | Sự kiện rút lại, thời điểm hiệu lực và kết quả đồng bộ |
| Từ chối quảng cáo cá nhân hóa | Một lựa chọn có thể gắn với quyền hoặc điều kiện riêng | Trạng thái từ chối và luồng ngừng xử lý tương ứng |

**Không được suy ra tư cách pháp lý của lựa chọn chỉ từ tên trường** như `opt_in`, `marketing_consent` hay `preferences`. Cần biết cách thức và điều kiện người dùng đưa ra lựa chọn.

### 2.3. Bằng chứng không thể “chữa” một lựa chọn không hợp lệ

Dù hệ thống lưu chính xác thời gian, IP và bản ghi nút bấm, điều đó không tự chứng minh sự đồng ý có **tính tự nguyện, cụ thể, được thông tin, rõ ràng** hoặc đáp ứng các điều kiện cần thiết trong trường hợp áp dụng. Nếu giao diện ép người dùng, mặc định bật mọi mục đích hoặc che lựa chọn từ chối, log của hành động vẫn có thể chỉ ghi nhận **một luồng thiết kế không phù hợp**.

Do vậy cần kiểm tra **cả quy trình tạo lựa chọn** lẫn bằng chứng về hành động được ghi nhận.

## 3. Bằng chứng đồng ý phải trả lời những câu hỏi nào?

Một hồ sơ bằng chứng đủ hữu ích cần giúp người kiểm tra tái dựng sự kiện mà không phải phỏng đoán:

1. **Ai** là chủ thể dữ liệu hoặc người có thẩm quyền đại diện? Có thể xác định đúng người mà không lưu thêm định danh quá mức không?
2. **Ai thực hiện hành động?** Chính người dùng, người đại diện, nhân viên hỗ trợ theo quy trình hay một hệ thống khác?
3. **Đồng ý cho mục đích gì?** Một mục đích, nhóm mục đích hoặc hành động cụ thể nào đã được trình bày?
4. **Thông tin nào được cung cấp?** Bản thông báo, nội dung lựa chọn, danh sách bên nhận, phiên bản và ngữ cảnh hiển thị là gì?
5. **Hành động nào thể hiện lựa chọn?** Nhấn nút, bật công tắc từ trạng thái tắt, ký, xác nhận qua kênh khác...?
6. **Khi nào và qua kênh nào?** Thời gian hành động và thời gian hiệu lực, trang web, ứng dụng, tổng đài hoặc biểu mẫu giấy?
7. **Trạng thái sau đó ra sao?** Đồng ý còn hiệu lực, đã sửa, đã hết hiệu lực, bị thay thế hoặc đã rút lại?
8. **Dữ liệu đã được xử lý thế nào?** Hệ thống/đối tác nào nhận trạng thái, xử lý nào đã diễn ra trong khoảng hiệu lực?
9. **Bằng chứng có đáng tin không?** Có thể nhận diện lỗi ghi, thay đổi trái phép hoặc bản thông báo bị ghi đè không?
10. **Ai được xem và lưu đến khi nào?** Có chính sách bảo vệ và vòng đời phù hợp cho chính bằng chứng này không?

### 3.1. Các thành phần cốt lõi

| Nhóm | Thông tin minh họa | Vì sao cần |
| --- | --- | --- |
| Định danh bản ghi | `event_id` / `consent_record_id` | Phân biệt các hành động và tránh ghi trùng |
| Định danh chủ thể | Mã nội bộ có kiểm soát | Liên hệ sự kiện với người có dữ liệu |
| Người thực hiện | Mã actor, vai trò đại diện nếu có | Phân biệt người dùng và người thay mặt |
| Mục đích | `purpose_id` cùng phiên bản mô tả | Xác định phạm vi xử lý được lựa chọn |
| Hành động | `grant`, `withdraw`, `change`, `reject` khi phù hợp | Dựng lại lịch sử thay vì chỉ xem trạng thái cuối |
| Thông báo | Mã phiên bản, nội dung lưu chiếu, dấu kiểm tính toàn vẹn | Xác định cá nhân đã được thông tin những gì |
| Phương thức và ngữ cảnh | Kênh, màn hình/luồng, hành động xác nhận | Kiểm tra cách lựa chọn được hình thành |
| Thời gian | Thời điểm ghi, thời điểm có hiệu lực | Xác định thứ tự và phạm vi thời gian xử lý |
| Trạng thái xử lý | Kết quả ghi nhận, đồng bộ và lỗi nếu có | Kiểm chứng lựa chọn đã được thực thi |
| Nguồn gốc dữ liệu | Hệ thống ghi sự kiện, ID tương quan | Truy vết qua các dịch vụ |

**Không phải mọi trường đều luôn cần hoặc được phép thu**. Ví dụ, lưu IP, vị trí chính xác, dấu vân tay thiết bị, ảnh màn hình hoặc toàn bộ nội dung request của từng lượt đồng ý có thể tạo rủi ro lớn hơn giá trị chứng minh. Chỉ thu khi có mục đích và nhu cầu thực tế, điều kiện pháp lý phù hợp và biện pháp bảo vệ tương xứng.

## 4. Audit trail khác trạng thái hiện tại thế nào?

### 4.1. Trạng thái chỉ nói “bây giờ ra sao”

Một cơ sở dữ liệu có thể lưu:

```json
{
  "subject_ref": "U-1042",
  "purpose_id": "OPTIONAL_ANALYTICS",
  "consent_active": false
}
```

Bản ghi này giúp ứng dụng biết **không nên chạy xử lý đang yêu cầu consent** tại thời điểm hiện tại. Nhưng nó **không trả lời** người dùng đã từ chối từ đầu, từng đồng ý rồi rút lại, rút lại từ lúc nào, đồng ý cho phiên bản thông báo nào hay vì sao trạng thái thay đổi.

### 4.2. Audit trail mô tả chuỗi sự kiện

Ví dụ:

| Thời điểm (UTC, minh họa) | Mục đích | Sự kiện | Kết quả |
| --- | --- | --- | --- |
| 2026-11-01 09:10 | Phân tích tùy chọn | Người dùng chọn “Đồng ý” | Ghi sự kiện cấp đồng ý |
| 2026-11-03 11:25 | Thông báo tiếp thị | Người dùng chọn “Không đồng ý” | Không kích hoạt tiếp thị |
| 2026-11-15 07:40 | Phân tích tùy chọn | Người dùng rút lại | Ngừng xử lý dựa vào đồng ý theo phạm vi áp dụng |
| 2026-11-15 07:41 | Phân tích tùy chọn | Hệ thống đồng bộ trạng thái | Đã xác nhận từ một đích; đích khác đang chờ |

Khi xảy ra tranh chấp “hệ thống có tiếp tục gửi sự kiện sau khi rút lại không?”, dấu vết theo thời gian cùng log thực thi có thể giúp điều tra. Nếu chỉ có một giá trị boolean mới nhất, không thể tái dựng đầy đủ.

### 4.3. Tách nhật ký sự kiện và bảng trạng thái

Một kiến trúc phổ biến có hai tầng:

- **Sổ sự kiện (event log):** ghi các hành động theo thứ tự; dữ liệu được kiểm soát tính toàn vẹn, không tùy tiện ghi đè lịch sử.
- **Bảng trạng thái hiện hành (current state):** được tính từ các sự kiện hợp lệ gần nhất, phục vụ quyết định truy cập/xử lý nhanh.

**Không dùng bảng trạng thái để thay thế sổ sự kiện.** Ngược lại, cũng không nên yêu cầu mọi API phải đọc toàn bộ lịch sử trước khi ra quyết định, vì có thể thiết kế bản trạng thái hiện hành được tính và đối soát đúng cách.

### 4.4. “Append-only” không có nghĩa “giữ vĩnh viễn”

Một audit trail có thể dùng thiết kế **chỉ bổ sung sự kiện** để tránh chỉnh sửa lịch sử bằng cách ghi đè. Tuy nhiên, “chỉ bổ sung” không tự tạo quyền lưu dữ liệu vô thời hạn; vẫn phải có thời hạn, giới hạn mục đích, bảo mật, quy trình xử lý quyền và cơ chế hết hạn/xóa phù hợp với nghĩa vụ áp dụng.

Có thể sử dụng phân vùng lưu, hạn lưu, che định danh, tổng hợp hoặc các phương án bảo vệ khác khi hết mục đích chứng minh. Phải cân bằng nhu cầu truy vết với quyền riêng tư của chính người có dữ liệu.

## 5. Sự kiện nào cần xuất hiện trong lịch sử?

Tùy tình huống, có thể phân biệt các loại sự kiện sau:

| Event | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `consent_granted` | Một lựa chọn đồng ý hợp lệ được hệ thống ghi nhận | Gắn mục đích, thông báo, kênh và hành động |
| `consent_rejected` | Cá nhân chủ động từ chối một yêu cầu đồng ý | Có thể cần ghi để tránh hỏi lại sai ngữ cảnh; không đồng nghĩa consent |
| `consent_withdrawn` | Cá nhân rút lại sự đồng ý đã cấp | Phải kéo theo ngừng xử lý liên quan theo quy định áp dụng |
| `consent_updated` | Thay đổi tập mục đích hoặc phạm vi lựa chọn | Nên có sự kiện theo từng mục đích để tránh mơ hồ |
| `notice_presented` | Hệ thống trình bày một bản thông báo | Chỉ là một dấu hiệu trong luồng; **không chứng minh người dùng đã hiểu hoặc đồng ý** |
| `confirmation_verified` | Xác nhận qua bước bổ sung khi quy trình yêu cầu | Phân biệt yêu cầu xác nhận và việc xác nhận thành công |
| `consent_expired` | Trạng thái hết hiệu lực theo điều kiện thực tế/policy áp dụng | Không được tự đặt hạn hết hiệu lực giống nhau cho mọi loại đồng ý |
| `propagation_requested` | Yêu cầu đồng bộ trạng thái gửi đến đích | Chưa chứng minh đích đã áp dụng |
| `propagation_acknowledged` | Đích xác nhận đã áp dụng trạng thái | Có thể cần đối soát theo phiên bản/timestamp |
| `processing_blocked` | Quyết định từ chối hoạt động do điều kiện không thỏa | Chỉ lưu metadata tối thiểu nếu hữu ích cho giám sát |

**Cẩn trọng với sự kiện tự động:** Một script tự đánh dấu `consent_granted` sau khi người dùng tạo tài khoản không phải bằng chứng họ đã chủ động đồng ý cho một mục đích riêng. Event phải phản ánh **hành động thực sự có ý nghĩa**, theo điều kiện áp dụng.

### 5.1. Từ chối và “chưa từng được hỏi” là hai trạng thái khác nhau

Đối với một mục đích dựa trên đồng ý, thường cần phân biệt:

- **Chưa có lựa chọn:** hệ thống không có sự kiện hoặc trạng thái phù hợp.
- **Đã từ chối:** cá nhân chủ động không đồng ý.
- **Đã cấp và còn hiệu lực:** điều kiện cần thiết được thỏa.
- **Đã rút lại:** đã từng cấp nhưng hiện không còn được xử lý dựa vào consent ấy.
- **Cần đánh giá lại:** mục đích, nội dung thông báo hoặc điều kiện thay đổi khiến bằng chứng cũ không đủ chứng minh phạm vi mới.

Nếu chỉ dùng hai giá trị true/false, hệ thống dễ nhầm giữa **không có dữ liệu**, **từ chối** và **rút lại**.

## 6. Phiên bản thông báo và nội dung mà người dùng đã thấy

### 6.1. Tại sao `notice_version` quan trọng?

Giả sử năm đầu hệ thống hỏi:

> “Cho phép dùng số liệu sử dụng để cải thiện hiệu năng ứng dụng?”

Năm sau, cùng nút đồng ý được đổi thành:

> “Cho phép chia sẻ lịch sử sử dụng ở cấp cá nhân với các đối tác để cá nhân hóa quảng cáo?”

Nếu chỉ lưu `consent_active=true` và ghi đè văn bản thông báo, tổ chức có thể không biết **phạm vi lúc đồng ý ban đầu khác hiện tại**. Không nên suy diễn rằng sự đồng ý với phiên bản cũ tự bao phủ mục đích mới.

Nên quản lý **phiên bản nội dung** gồm: mô tả mục đích, trường dữ liệu, loại bên nhận, cách rút lại, lời giải thích trong giao diện và các điều kiện liên quan. Khi thay đổi đáng kể, cần đánh giá liệu có phải thông báo lại hoặc thu lựa chọn mới theo quy định áp dụng.

### 6.2. Cần giữ bản nào?

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| `notice_id` | `NOTICE-ANALYTICS` | Nhận diện loại thông báo |
| `notice_version` | `v3` | Đối chiếu lịch sử |
| Nội dung đã được công bố | Bản nội dung lưu có kiểm soát | Biết người dùng đã được trình bày những gì |
| Thời gian hiệu lực của phiên bản | Khoảng ngày áp dụng | Đối chiếu với thời điểm lựa chọn |
| Ngôn ngữ/biến thể giao diện | `vi`, phiên bản mobile/web | Hiểu nội dung hiển thị theo kênh |
| Cấu hình mặc định và nút lựa chọn | Không chọn sẵn, lựa chọn tách mục đích | Kiểm tra thiết kế luồng tại thời điểm đó |
| `content_hash` khi dùng | Mã kiểm tra tính toàn vẹn nội dung | Phát hiện nội dung lưu bị thay đổi, **không tự chứng minh nó đã được hiển thị** |

**Không chỉ lưu một URL:** Nội dung trên URL có thể thay đổi. Cần cách lưu trữ/tái dựng được phiên bản đã công bố, với quyền truy cập và vòng đời phù hợp.

### 6.3. Bằng chứng không chỉ là ảnh chụp màn hình

Ảnh chụp màn hình có thể hữu ích cho kiểm thử và kiểm toán giao diện, nhưng thu ảnh toàn màn hình mỗi lần người dùng bấm nút dễ chứa dữ liệu cá nhân ngoài mục đích. Một phương án giảm dữ liệu là lưu **phiên bản giao diện đã kiểm thử**, bản thông báo tương ứng và event có mã phiên bản. Khi cần kiểm tra, kết hợp bản cấu hình sản phẩm, bằng chứng triển khai và sự kiện lựa chọn.

**Dấu hash không tự bảo đảm tính hợp lệ pháp lý.** Hash chỉ giúp so sánh tính toàn vẹn của bản nội dung nếu nguồn tạo hash và quá trình lưu đáng tin.

## 7. Thiết kế luồng xin đồng ý tạo bằng chứng đáng tin

### 7.1. Giao diện phải hỗ trợ lựa chọn thực chất

Một thiết kế thường cần xem xét:

- Mục đích được diễn đạt **cụ thể và dễ hiểu**.
- Các mục đích độc lập có lựa chọn riêng khi quy định hoặc thiết kế phù hợp yêu cầu.
- Người dùng biết họ đang cho phép điều gì trước khi xác nhận.
- Không nhầm lẫn lựa chọn cần cho dịch vụ với mục đích không cần cho chức năng cốt lõi.
- Không mặc định tích chọn sẵn hoặc thiết kế gây áp lực trong những bối cảnh đồng ý phải là hành động chủ động/tự nguyện.
- Có cách thay đổi/rút lại lựa chọn khi được yêu cầu, dễ tìm và không gây cản trở không hợp lý.
- Người gặp rào cản ngôn ngữ hoặc khuyết tật có cách tiếp cận tương đương để hiểu và thao tác.

Những điều kiện cụ thể được áp dụng tùy luật và hoạt động; mục tiêu kỹ thuật là **không tạo ra bằng chứng giả tạo bởi một giao diện ép buộc**.

### 7.2. Ví dụ luồng hai mục đích

Một nền tảng học tập có hai mục đích phụ trợ độc lập, giả sử đã xác định rằng mỗi mục đích cần được quản lý theo cơ chế đồng ý:

| Mục đích | Lời giải thích ngắn | Lựa chọn |
| --- | --- | --- |
| `OPTIONAL_ANALYTICS` | Dùng các sự kiện cần thiết để đo hiệu quả tính năng theo phạm vi đã công bố | Đồng ý / Không đồng ý |
| `MARKETING_MESSAGES` | Sử dụng kênh liên hệ đã chọn để gửi thông tin tiếp thị theo phạm vi công bố | Đồng ý / Không đồng ý |

Không nên gắn cả hai vào một ô “Đồng ý mọi hoạt động để có trải nghiệm tốt nhất”. Nếu người dùng chỉ chấp thuận mục đích thứ nhất, hệ thống không được suy ra họ đã chấp thuận mục đích thứ hai.

### 7.3. Gửi lựa chọn lên máy chủ

Một quy trình đáng tin cậy thường gồm:

1. Hiển thị phiên bản thông báo phù hợp với người dùng và ngữ cảnh.
2. Ghi nhận **hành động rõ ràng của cá nhân**, với mục đích và phạm vi xác định.
3. Kiểm tra phiên đăng nhập, người thực hiện và khả năng lựa chọn trong bối cảnh đó.
4. Phía máy chủ đối chiếu `purpose_id` và `notice_version` với danh mục đã phê duyệt.
5. Lưu sự kiện cùng thời gian đáng tin và ID duy nhất.
6. Cập nhật trạng thái hiện hành và kích hoạt các đích cần đồng bộ.
7. Phản hồi kết quả rõ ràng, không tuyên bố đã đồng bộ mọi bên nếu chưa có bằng chứng.

Client có thể bị giả mạo hoặc gọi lại API. Vì vậy, không nên tin một giá trị `consent=true` từ trình duyệt mà không xác minh người gọi, phạm vi mục đích, phiên bản thông báo và quy tắc chống ghi trùng/lặp không hợp lệ.

## 8. Mẫu sự kiện audit trail

Ví dụ JSON dưới đây chỉ minh họa cách ghi **một sự kiện cấp đồng ý**. Các ID là giả lập; không chứa thông tin cá nhân thật:

```json
{
  "event_id": "evt-20261130-00021",
  "subject_ref": "USR-1042",
  "actor": {
    "type": "data_subject",
    "ref": "USR-1042"
  },
  "event_type": "consent_granted",
  "purpose_id": "OPTIONAL_ANALYTICS",
  "purpose_version": "2",
  "notice_id": "NOTICE-ANALYTICS",
  "notice_version": "3",
  "notice_locale": "vi",
  "capture_channel": "web_account_settings",
  "capture_action": "selected_accept_and_confirmed",
  "occurred_at": "2026-11-30T02:14:20Z",
  "recorded_at": "2026-11-30T02:14:21Z",
  "effective_at": "2026-11-30T02:14:21Z",
  "correlation_id": "req-example-1042",
  "evidence_ref": "approved-notice-analytics-v3"
}
```

### 8.1. Giải thích những trường dễ nhầm

- `subject_ref` phải liên kết được đúng cá nhân trong hệ thống, nhưng không nhất thiết cần lưu họ tên, số giấy tờ, IP và địa chỉ đầy đủ.
- `actor` có thể khác chủ thể dữ liệu trong tình huống đại diện hợp lệ; cần phân biệt hai vai trò.
- `purpose_id` cùng `purpose_version` giúp xác định **mục đích đã được công bố tại lúc lựa chọn**, không chỉ tên trường đang có.
- `occurred_at` là thời điểm hành động được ghi nhận; `recorded_at` là thời điểm hệ thống lưu. Nếu thiết bị hoạt động offline, các giá trị này có thể khác nhau và cần xác định nguồn thời gian nào đáng tin.
- `effective_at` cho biết từ khi nào trạng thái được hệ thống áp dụng theo chính sách. Không được tự gán thời điểm hiệu lực trước khi có bằng chứng phù hợp.
- `evidence_ref` trỏ tới **nội dung và cấu hình đã lưu để đối chiếu**; nó không đồng nghĩa với văn bản đã chắc chắn được người dùng đọc hoặc hiểu.
- `correlation_id` phục vụ đối soát nhiều hệ thống, nên không chứa thông tin cá nhân thô.

**Ví dụ không phải tiêu chuẩn bắt buộc.** Các trường cần được xác định theo mức rủi ro và nghĩa vụ thực tế. Không đưa token xác thực, nội dung hội thoại, định vị chi tiết hoặc toàn bộ request vào event nếu không thật sự cần.

### 8.2. Mẫu sự kiện rút lại

```json
{
  "event_id": "evt-20261205-00008",
  "subject_ref": "USR-1042",
  "event_type": "consent_withdrawn",
  "purpose_id": "OPTIONAL_ANALYTICS",
  "actor": {
    "type": "data_subject",
    "ref": "USR-1042"
  },
  "capture_channel": "web_account_settings",
  "occurred_at": "2026-12-05T09:05:10Z",
  "recorded_at": "2026-12-05T09:05:11Z",
  "effective_at": "2026-12-05T09:05:11Z",
  "correlation_id": "req-example-202",
  "prior_consent_event_id": "evt-20261130-00021"
}
```

Sự kiện rút lại **không được xóa sự kiện cấp đồng ý trước đó bằng thao tác ghi đè** nếu tổ chức cần giữ lịch sử để chứng minh phạm vi trước đây, trong thời hạn được phép. Trạng thái hiện hành phải phản ánh việc đồng ý không còn hiệu lực cho mục đích ấy.

## 9. Thiết kế data model và đường đi của bằng chứng

### 9.1. Sơ đồ thành phần

```mermaid
flowchart TD
    A["Màn hình/luồng lựa chọn"] --> B["Consent API: xác thực người và mục đích"]
    B --> C["Consent event store: dấu vết lịch sử"]
    B --> D["Bảng trạng thái hiện hành"]
    C --> E["Kiểm tra, đối soát, xử lý quyền"]
    D --> F["Policy decision: xử lý có được phép?"]
    F --> G["Dịch vụ ứng dụng / phân tích / thông báo"]
    D --> H["Outbox: thay đổi cần truyền"]
    H --> I["Đích nội bộ và nhà cung cấp"]
    I --> J["Ack / retry / đối soát"]
    J --> E
    K["Kho phiên bản thông báo và mục đích"] --> B
    K --> E
```

Có thể có các mô hình kỹ thuật khác. Sơ đồ nêu các trách nhiệm chính: **ghi bằng chứng, duy trì trạng thái, kiểm tra chính sách, truyền thay đổi và xác minh kết quả**.

### 9.2. Phân tách bảng/sổ

Một mô hình dữ liệu có thể gồm:

| Thành phần | Mục đích | Điều cần kiểm soát |
| --- | --- | --- |
| `consent_events` | Dấu vết các lựa chọn và thay đổi | Tính toàn vẹn, truy cập hạn chế, thời hạn |
| `consent_current_state` | Trạng thái mới nhất theo người và mục đích | Đồng bộ chính xác, xử lý thứ tự sự kiện |
| `purpose_registry` | Danh mục mục đích và phiên bản | Không cho client tự thêm mục đích không được duyệt |
| `notice_versions` | Lưu bản nội dung/thiết kế thông báo | Phiên bản ổn định, có thể tra cứu theo thời điểm |
| `propagation_outbox` | Các thay đổi cần đồng bộ tới đích | Retry, idempotency, đối soát lỗi |
| `propagation_receipts` | Bằng chứng đích xác nhận áp dụng thay đổi | Phân biệt “đã gửi” với “đã áp dụng” |
| `audit_access_log` | Theo dõi ai đã xem/xuất bằng chứng khi cần | Chỉ log metadata cần thiết, không tạo nhật ký theo dõi vô hạn |

Nếu hệ thống đơn giản, một số thành phần có thể được hợp nhất mà vẫn bảo đảm mục tiêu. Không nên tạo nhiều kho sao chép toàn bộ lịch sử chỉ vì mô hình này có nhiều hộp.

### 9.3. Ví dụ cấu trúc bảng khái niệm

```sql
-- Minh họa, không phải DDL production đã qua đánh giá bảo mật.
CREATE TABLE consent_events (
    event_id           VARCHAR(80) PRIMARY KEY,
    subject_ref        VARCHAR(80) NOT NULL,
    purpose_id         VARCHAR(80) NOT NULL,
    event_type         VARCHAR(40) NOT NULL,
    notice_version     VARCHAR(40),
    actor_type         VARCHAR(40) NOT NULL,
    capture_channel    VARCHAR(60) NOT NULL,
    occurred_at        TIMESTAMP NOT NULL,
    recorded_at        TIMESTAMP NOT NULL,
    effective_at       TIMESTAMP NOT NULL,
    correlation_id     VARCHAR(80)
);

CREATE TABLE consent_current_state (
    subject_ref        VARCHAR(80) NOT NULL,
    purpose_id         VARCHAR(80) NOT NULL,
    state              VARCHAR(40) NOT NULL,
    last_event_id      VARCHAR(80) NOT NULL,
    effective_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (subject_ref, purpose_id)
);
```

Các cột thực tế cần kiểm tra cách lưu thời gian theo UTC và xử lý múi giờ, khóa/quan hệ, phân vùng theo hạn lưu, quyền truy cập, giá trị trạng thái, mã hóa, tính nhất quán và khả năng phục hồi. Không biến câu lệnh SQL ví dụ thành bằng chứng rằng hệ thống đáp ứng quy định pháp luật.

## 10. Từ lịch sử sang quyết định xử lý hiện tại

### 10.1. Consent status là điều kiện cần, không phải mọi điều kiện

Một dịch vụ định dùng thông tin cho mục đích dựa trên consent cần kiểm tra:

1. Hoạt động thật sự có thuộc mục đích đã được định nghĩa?
2. Quy trình và khuôn khổ pháp lý có yêu cầu hoặc cho phép xử lý dựa trên consent cho trường hợp này không?
3. Người dùng/đại diện đã có lựa chọn phù hợp và còn hiệu lực chưa?
4. Mục đích, bản thông báo và phạm vi bên nhận có còn tương ứng với bằng chứng đã lưu không?
5. Có yêu cầu hạn chế, rút lại, xóa hoặc tình huống thay đổi khiến phải dừng không?
6. Có thỏa điều kiện khác về dữ liệu nhạy cảm, trẻ em, phạm vi xử lý và chia sẻ không?

**Không suy diễn:** `consent_active=true` không có nghĩa tất cả mục đích và tất cả trường dữ liệu đều được phép.

### 10.2. Ví dụ kiểm tra quyền xử lý có giới hạn

```javascript
// Mô phỏng một điều kiện kỹ thuật; không tự quyết định tính hợp pháp.
const policyByPurpose = {
  OPTIONAL_ANALYTICS: {
    reliesOnConsent: true,
    approved: true,
    allowedOperations: ["record_minimal_event"]
  },
  MARKETING_MESSAGES: {
    reliesOnConsent: true,
    approved: true,
    allowedOperations: ["send_opt_in_message"]
  }
};

function canProcess({ purposeId, operation, consentState }) {
  const policy = policyByPurpose[purposeId];
  if (!policy || !policy.approved) return false;
  if (!policy.allowedOperations.includes(operation)) return false;

  if (policy.reliesOnConsent) {
    if (!consentState || consentState.purposeId !== purposeId) {
      return false;
    }
    if (consentState.status !== "granted") return false;
    if (!consentState.isCurrentlyValid) return false;
  }

  return true;
}

canProcess({
  purposeId: "MARKETING_MESSAGES",
  operation: "send_opt_in_message",
  consentState: {
    purposeId: "MARKETING_MESSAGES",
    status: "withdrawn",
    isCurrentlyValid: false
  }
}); // false
```

Đây là minh họa **fail closed** khi không có sự đồng ý mà hoạt động thực sự dựa trên consent. Hệ thống thật còn phải xác thực người gọi, ràng buộc tài khoản, thời gian và phiên bản thông báo, quyền truy cập, căn cứ/điều kiện bổ sung, kênh bên nhận và chính sách lưu/xóa. Đừng cho phép client tự gửi `isCurrentlyValid=true` rồi tin ngay: quyết định phải dựa trên **trạng thái được máy chủ kiểm soát**.

### 10.3. Bằng chứng được cấp vào thời điểm nào?

Trong vận hành bất đồng bộ, thời điểm người dùng bấm nút, thời điểm API nhận và thời điểm trạng thái được ghi có thể khác nhau. Hệ thống cần định nghĩa **mốc hiệu lực đáng tin**. Không nên coi sự kiện bấm nút trên thiết bị chưa truyền được là chứng cứ chắc chắn rằng máy chủ đã có quyền thực hiện xử lý.

Ở luồng cần xử lý trước khi tiếp nhận sự đồng ý, nên kiểm tra trạng thái theo mốc máy chủ đã xác minh; khi không có bằng chứng hợp lệ và đồng ý là điều kiện bắt buộc, mặc định **không chạy hoạt động phụ thuộc đồng ý**.

## 11. Thay đổi và rút lại đồng ý: lưu dấu và thực thi

### 11.1. Rút lại là thay đổi trạng thái và có hệ quả hệ thống

Rút lại đồng ý không chỉ là thay giá trị giao diện từ “Bật” sang “Tắt”. Cần:

1. Xác minh người thực hiện hoặc người đại diện phù hợp.
2. Xác định mục đích/phạm vi bị rút lại.
3. Ghi sự kiện rút lại với thời gian và nguồn đáng tin.
4. Cập nhật trạng thái hiện hành để chặn xử lý mới dựa trên consent ấy.
5. Truyền thay đổi đến các dịch vụ và bên nhận cần áp dụng.
6. Theo dõi trạng thái truyền và xử lý lỗi/độ trễ.
7. Đánh giá dữ liệu đã được xử lý và các yêu cầu lưu/xóa/hạn chế theo quy định áp dụng.
8. Phản hồi rõ cho người dùng về kết quả, không khẳng định mọi bên đã đồng bộ nếu chưa kiểm chứng.

### 11.2. Xử lý trước và sau thời điểm rút lại

Ví dụ người dùng đồng ý nhận một mục đích tiếp thị vào ngày 1 và rút lại ngày 15. Một thông điệp đã được gửi hợp lệ trước khi rút lại có thể cần được đánh giá khác với thông điệp hệ thống định gửi **sau thời điểm rút lại**. Không nên khẳng định chung rằng rút lại làm mọi hoạt động trước đó tự động trở thành bất hợp pháp, hoặc rằng không cần đánh giá dữ liệu còn lại.

Cần phân biệt:

- **Hợp lệ tại thời điểm xử lý:** Các điều kiện có được đáp ứng lúc hoạt động diễn ra không?
- **Trạng thái hiện tại:** Hoạt động mới có còn được thực hiện không?
- **Dữ liệu đã thu:** Phải xóa, ngừng sử dụng, hạn chế, giữ theo nghĩa vụ hoặc xử lý thế nào trong trường hợp cụ thể?

### 11.3. Đừng tiếp tục xử lý vì đồng bộ chậm

Một hệ thống có thể lưu đồng ý tại dịch vụ A, trong khi dịch vụ B dùng cache và đối tác C nhận bản export hằng ngày. Nếu A nhận yêu cầu rút lại nhưng B/C chưa biết, việc xử lý có thể tiếp tục ngoài phạm vi hợp lệ.

Những biện pháp cần đánh giá:

- Chặn hoạt động mới ngay tại cổng quyết định tin cậy phù hợp.
- Gửi sự kiện thay đổi theo cơ chế có xác nhận, retry và idempotency.
- Giới hạn tuổi thọ của cache trạng thái và xử lý cache bị lỗi thời.
- Đối soát định kỳ các bên nhận và những hàng đợi đang chờ.
- Trong trường hợp nhạy cảm hoặc rủi ro cao, cân nhắc cơ chế xác minh trạng thái gần thời gian thực và không xử lý khi trạng thái không xác định.

### 11.4. Sơ đồ xử lý rút lại

```mermaid
flowchart TD
    A["Người dùng chọn rút lại mục đích P"] --> B["Xác minh và ghi sự kiện"]
    B --> C["Cập nhật trạng thái P: không còn hiệu lực"]
    C --> D["Chặn xử lý mới dựa vào consent P"]
    C --> E["Gửi yêu cầu đồng bộ đến đích liên quan"]
    E --> F["Theo dõi xác nhận, retry, lỗi"]
    F --> G["Đối soát hệ thống và bên nhận"]
    C --> H["Đánh giá dữ liệu đã thu, lưu/xóa và quyền"]
    G --> I["Ghi kết quả xử lý và phản hồi phù hợp"]
    H --> I
```

**Lưu ý:** Có những hoạt động có căn cứ/điều kiện khác không phụ thuộc consent bị rút lại. Quy trình phải tránh ngừng nhầm những hoạt động được phép tiếp tục, đồng thời không dùng căn cứ khác như một nhãn thay thế cơ hội để né yêu cầu của người dùng.

## 12. Tính nhất quán, độ trễ, sự kiện trùng và hành động đồng thời

### 12.1. Vì sao thứ tự sự kiện quan trọng?

Giả sử hai thiết bị cùng đăng nhập:

- Thiết bị A gửi `consent_granted`.
- Thiết bị B gửi `consent_withdrawn` gần cùng thời điểm.
- Do mạng trễ, event cấp consent đến sau event rút lại.

Nếu hệ thống chỉ lấy **sự kiện đến cuối cùng** mà không có chính sách thứ tự đáng tin, trạng thái có thể bị bật lại sai.

Thiết kế cần định nghĩa phiên bản/trình tự sự kiện, nguồn thời gian đáng tin, điều kiện xung đột, idempotency và cách xử lý bất thường. Không nên dùng đồng hồ client làm nguồn quyết định duy nhất cho thứ tự hiệu lực.

### 12.2. Chống gửi trùng

Khi người dùng nhấn hai lần hoặc mạng tự retry, hệ thống có thể nhận cùng hành động nhiều lần. Một `event_id` hoặc **idempotency key** được kiểm tra phía máy chủ có thể giúp tránh nhân đôi. Nhưng cũng cần phân biệt **cùng yêu cầu được retry** với **hai lựa chọn mới có ý nghĩa** ở hai thời điểm.

### 12.3. Phản hồi giao diện sau khi ghi

Nếu lưu trạng thái thất bại, giao diện không nên hiển thị “Đã lưu lựa chọn” như thể thao tác thành công. Tùy mức độ rủi ro, nên có thông báo trạng thái rõ và cơ chế thử lại an toàn, đặc biệt với rút lại đồng ý.

Nếu người dùng rút lại nhưng đồng bộ với đối tác đang chờ, phản hồi phải chính xác về kết quả đã thực hiện và bước còn tồn, theo quy trình xử lý thích hợp.

### 12.4. Luồng offline

Trong ứng dụng có hỗ trợ offline, lựa chọn có thể được ghi cục bộ trước khi đồng bộ. Phải xác định:

- Liệu xử lý dựa trên consent có được bật **trước khi máy chủ nhận và xác minh** hay không.
- Thời điểm client ghi có đáng tin và có thể bị sửa không.
- Khi online trở lại, thứ tự và hiệu lực được xác định thế nào.
- Nếu người dùng thay đổi nhiều lần offline, sự kiện nào được giữ làm bằng chứng và trạng thái nào có hiệu lực.

Đối với một hoạt động đòi có consent đã được xác minh, **không nên suy đoán** rằng lựa chọn đang chờ đồng bộ đủ để cho phép mọi xử lý từ phía máy chủ.

## 13. Bằng chứng trên nhiều kênh: web, mobile, điện thoại và giấy

### 13.1. Web và ứng dụng di động

Dấu vết cần nối sự kiện với phiên bản giao diện và nội dung tương ứng, không dựa hoàn toàn vào văn bản đang hiển thị trên website tại ngày kiểm tra. Ở mobile, cần chú ý **phiên bản ứng dụng cũ** có thể vẫn trình bày nội dung và cấu hình lựa chọn khác bản mới.

Một sự kiện có thể cần tham chiếu cả `notice_version` và `app_release` nếu điều đó thực sự giúp đối chiếu bằng chứng. Không mặc định ghi toàn bộ dấu vân tay thiết bị để chứng minh người dùng đã bấm nút.

### 13.2. Tổng đài và nhân viên hỗ trợ

Nếu một quy trình cho phép ghi nhận lựa chọn qua nhân viên, cần phân biệt:

- Ai là người có dữ liệu, đã được xác minh thế nào ở mức phù hợp.
- Ai là nhân viên thực hiện và theo kịch bản/thông báo nào.
- Người dùng đã được giải thích nội dung gì và có thực sự đưa ra lựa chọn được yêu cầu không.
- Cách hệ thống ghi nhận hành động và kiểm tra lạm dụng quyền.

Một nhân viên tự chọn “Đồng ý” thay người dùng chỉ vì muốn xử lý nhanh **không phải bằng chứng về sự đồng ý hợp lệ**. Ghi âm cuộc gọi có thể là phương tiện chứng minh trong trường hợp thích hợp, nhưng bản ghi âm tự chứa dữ liệu cá nhân và có thể rất riêng tư; cần xem nhu cầu, điều kiện, phạm vi, thời hạn và phương án ghi nhận ít xâm lấn hơn.

### 13.3. Biểu mẫu giấy hoặc sự kiện trực tiếp

Có thể cần ghi mã biểu mẫu/phiên bản, người nhận, ngày, cách đối chiếu người ký và quá trình nhập lại lên hệ thống. Không nên tự động coi một dòng nhập liệu của nhân viên là bằng chứng người có dữ liệu đã ký và hiểu nội dung.

Nếu số hóa ảnh biểu mẫu, phải quản lý bản gốc, ảnh quét, quyền truy cập và thời hạn phù hợp; không dùng tài liệu này cho mục đích khác ngoài phạm vi được phép.

### 13.4. Đồng bộ giữa các sản phẩm

Một người dùng có thể có tài khoản ở nhiều ứng dụng. Cần xác định **lựa chọn ở sản phẩm A áp dụng cho những mục đích, dữ liệu và sản phẩm nào**. Không nên dùng một “consent toàn công ty” chỉ vì tổ chức có ID tài khoản dùng chung. Audit trail cần thể hiện phạm vi đã được thông tin và điều kiện chuyển lựa chọn sang hệ thống khác.

## 14. Trẻ em và người đại diện: bằng chứng phải phản ánh đúng vai trò

Với trẻ em hoặc người có người đại diện theo quy định áp dụng, cần xem xét thêm:

1. Ai là **chủ thể dữ liệu**?
2. Ai **thực hiện hành động** và có thẩm quyền đại diện trong hoạt động đó không?
3. Người dùng/trẻ có được cung cấp giải thích phù hợp độ tuổi và được tham gia quyết định ở mức phù hợp không?
4. Tư cách đại diện đã được xác minh bằng phương thức **tương xứng và giảm dữ liệu** chưa?
5. Quyền đại diện, điều kiện áp dụng hoặc khả năng tự quyết có thay đổi theo thời gian không?
6. Khi có xung đột lợi ích, việc gửi bản sao hồ sơ/lịch sử cho người đại diện có thể gây rủi ro không?

**Không có một ngưỡng tuổi và cách xác minh đồng nhất cho mọi quốc gia/tính năng.** Cần thẩm định quy định cụ thể. Đồng thời, không lưu bản chụp giấy tờ người giám hộ vô thời hạn chỉ để “dự phòng bằng chứng” nếu có phương thức xác nhận tương xứng khác.

### 14.1. Lưu vai trò đại diện và thời gian áp dụng

Nếu một người đại diện thực hiện lựa chọn hợp lệ, event có thể phân biệt `subject_ref` và `actor_ref`, thêm tham chiếu đến cơ chế xác minh đại diện ở mức tối thiểu. Khi người dùng đạt một mốc tuổi hoặc vai trò đại diện thay đổi, tổ chức phải xem lại hiệu lực của các lựa chọn/cơ chế truy cập theo quy định áp dụng, không chỉ đổi một cờ tuổi.

## 15. Bảo vệ tính toàn vẹn và khả năng kiểm toán

### 15.1. Rủi ro giả mạo và sửa lịch sử

Nếu người quản trị hoặc một tiến trình lỗi có thể sửa `consent_withdrawn` thành `consent_granted` mà không để lại dấu vết, lịch sử không đáng tin. Cần kiểm soát phù hợp:

- Chỉ dịch vụ được ủy quyền mới ghi sự kiện consent.
- Xác thực người thực hiện và quyền của hệ thống nguồn.
- Phân quyền riêng cho đọc bằng chứng, xuất báo cáo và vận hành kho sự kiện.
- Ghi nhận hoạt động quản trị và truy cập bất thường ở mức cần thiết.
- Phân tách khả năng thay đổi chính sách và khả năng thay đổi sự kiện đã ghi.
- Sử dụng kỹ thuật phát hiện sửa đổi trái phép (ví dụ chuỗi hash, chữ ký, lưu trữ có khả năng chống sửa theo mức rủi ro) nếu phù hợp.
- Kiểm tra tính toàn vẹn và khả năng phục hồi theo quy trình được phê duyệt.

### 15.2. Hash chain là gì và không giải quyết điều gì?

Một cách kỹ thuật là lưu dấu kiểm `hash(event_content + previous_hash)` để việc sửa/xóa/tráo một event trở nên dễ phát hiện khi có điểm neo đáng tin. Tuy nhiên:

- Nếu toàn bộ dữ liệu và điểm neo đều có thể bị sửa bởi cùng chủ thể, chuỗi hash **không tự bảo đảm** tính toàn vẹn.
- Hash không chứng minh người dùng hiểu thông báo hoặc đồng ý tự nguyện.
- Hash không miễn việc kiểm tra quyền, thời hạn lưu và tính cần thiết.
- Thiết kế cần có cách xử lý sự cố, phục hồi và vòng đời hợp lệ.

**Chống sửa đổi tùy tiện không đồng nghĩa giữ dữ liệu mãi mãi.** Một quy trình hủy hoặc giảm định danh theo chính sách phải được thiết kế có kiểm soát và ghi nhận phù hợp.

### 15.3. Mã hóa và phân quyền

Bằng chứng consent có thể tiết lộ người dùng tham gia một chương trình, sở thích riêng tư, kênh liên hệ hoặc lịch sử lựa chọn. Nên áp dụng bảo vệ khi truyền/lưu, quản lý khóa, hạn chế quyền đọc và xuất, chống truy vấn hàng loạt và theo dõi sử dụng không phù hợp.

Dữ liệu chứng minh quyền riêng tư **cũng là dữ liệu cần quyền riêng tư**.

## 16. Tối thiểu hóa và thời hạn lưu audit trail

### 16.1. Không biến việc chứng minh thành theo dõi quá mức

Việc cần chứng minh người dùng đã đồng ý không mặc nhiên đòi lưu mọi điểm chạm giao diện, lịch sử vị trí, bàn phím, toàn bộ URL, thiết bị, IP và hình ảnh người dùng. Những thuộc tính này có thể làm tăng rủi ro tái nhận diện hoặc tạo hồ sơ riêng tư ngoài mục đích.

Hãy đặt câu hỏi:

- Trường bằng chứng này trả lời câu hỏi kiểm toán cụ thể nào?
- Có thể thay bằng ID có kiểm soát hoặc mã phiên bản không?
- Có cần lưu nội dung thật hay chỉ tham chiếu tới một bản thông báo chuẩn đã lưu?
- Có cách xác minh người thực hiện mà không tích lũy thông tin nhạy cảm mới không?
- Cần giữ chi tiết này trong bao lâu, ai có thể đọc hoặc xuất?

### 16.2. Thời hạn lưu phụ thuộc mục đích và nghĩa vụ

Audit trail có thể cần được giữ để chứng minh hoạt động xử lý trong một khoảng phù hợp, giải quyết tranh chấp hoặc đáp ứng nghĩa vụ xác định. Tuy nhiên **không có thời hạn chung duy nhất** cho mọi loại consent, mọi tổ chức và hệ thống pháp luật.

Mẫu tư duy:

| Thành phần | Lý do có thể giữ | Cách giới hạn |
| --- | --- | --- |
| Sự kiện cấp/rút lại consent | Kiểm chứng trạng thái và lịch sử cần thiết | Giữ theo thời hạn và điều kiện đã phê duyệt |
| Phiên bản thông báo | Đối chiếu nội dung từng được sử dụng | Quản lý phiên bản, giảm trùng lặp dữ liệu |
| Trạng thái hiện hành | Ra quyết định cho hoạt động còn hiệu lực | Cập nhật khi lựa chọn thay đổi |
| Log gọi API consent | Giám sát lỗi/an toàn ở mức cần | Hạn chế payload, thời hạn ngắn theo mục đích |
| Xác nhận đồng bộ đối tác | Chứng minh lệnh dừng được thực thi | Chỉ lưu ID, thời điểm và kết quả cần thiết |
| Bản ghi xác minh đại diện | Kiểm tra thẩm quyền trong phạm vi phù hợp | Hạn chế chi tiết tài liệu, thời hạn riêng |

Không nên tự động giữ toàn bộ bằng chứng **vô hạn** vì lo có thể bị kiện trong tương lai. Phải xác định nhu cầu và yêu cầu thực tế, cùng cơ chế hủy/giảm định danh và những ngoại lệ hợp lệ.

### 16.3. Yêu cầu xóa dữ liệu và lịch sử chứng minh

Một người có thể yêu cầu xóa dữ liệu, trong khi tổ chức còn nhu cầu/nghĩa vụ hợp lệ giữ **một phần lịch sử lựa chọn** để chứng minh việc xử lý trước đó hoặc cách đáp ứng yêu cầu. Cần đánh giá từng loại dữ liệu và căn cứ giữ, hạn chế truy cập và mục đích sử dụng.

Không trả lời máy móc rằng “đã xóa tài khoản nên phải xóa toàn bộ log ngay” hoặc “audit log bất biến nên không bao giờ xóa”. Cả hai cực đoan có thể không phản ánh điều kiện áp dụng.

## 17. Audit trail khi thay đổi mục đích hoặc phiên bản thông báo

### 17.1. Những thay đổi cần sàng lọc

Không phải mọi chỉnh sửa chính tả trong thông báo đều có cùng hệ quả. Nhưng cần đánh giá sâu hơn khi:

- Thêm mục đích mới hoặc mở rộng mục đích cũ.
- Thêm loại dữ liệu hoặc kết hợp nguồn dữ liệu.
- Thêm bên nhận hoặc cho phép bên nhận dùng lại dữ liệu.
- Thay đổi phạm vi theo dõi, suy luận hoặc quảng cáo.
- Chuyển sang hoạt động có tác động lớn hơn với người dùng.
- Thay đổi đối tượng, độ tuổi, cơ chế đại diện hoặc điều kiện pháp lý liên quan.

Nếu bằng chứng cũ không bao phủ xử lý mới, phải xác định biện pháp hợp lệ **trước khi bắt đầu xử lý mở rộng**. Không tự động chuyển một lựa chọn “đồng ý với v1” thành “đồng ý với v2” khi hai phiên bản khác nhau về mục đích hoặc phạm vi.

### 17.2. Cách ghi nhận chuyển phiên bản

Một hồ sơ thay đổi nên có:

1. Phiên bản cũ/mới và nội dung khác biệt.
2. Kết luận về việc có cần thông báo mới hoặc lựa chọn mới theo luật áp dụng không.
3. Các người dùng/mục đích bị ảnh hưởng.
4. Ngày và cách phát hành giao diện mới.
5. Chính sách xử lý những người chưa đưa ra lựa chọn đối với phạm vi mới.
6. Cách ghi nhận sự kiện mới, trạng thái chờ và xử lý bên nhận.

**Không suy ra “người dùng tiếp tục sử dụng ứng dụng” là sự đồng ý mới** trong những hoàn cảnh đòi hành động đồng ý cụ thể.

## 18. Kiểm chứng tuân thủ bằng audit trail

### 18.1. Một bài kiểm tra theo mốc thời gian

Giả sử hệ thống marketing dự định gửi thông điệp vào 10:00 UTC:

1. Xác định **mục đích chính xác** của việc gửi.
2. Tìm trạng thái và sự kiện đồng ý tương ứng tại **thời điểm quyết định xử lý**, không chỉ trạng thái hiện tại sau nhiều ngày.
3. Kiểm tra phiên bản thông báo và phạm vi có bao gồm hành động gửi đó không.
4. Kiểm tra đã có sự kiện rút lại hoặc hạn chế có hiệu lực trước 10:00 chưa.
5. Kiểm tra đối tác gửi tin đã nhận các thay đổi trạng thái cần thiết chưa.
6. Đối chiếu log thực thi để biết lệnh gửi có thật sự diễn ra và khi nào.

Bằng chứng đồng ý và **dấu vết thực tế của việc xử lý** là hai tập thông tin khác nhau. Có consent hợp lệ không tự chứng minh một dịch vụ đã tuân thủ phạm vi; cần kiểm chứng các thao tác thực sự đã làm.

### 18.2. Mẫu câu hỏi kiểm toán

| Câu hỏi | Nguồn kiểm tra |
| --- | --- |
| Người dùng đã đồng ý cho mục đích X chưa? | Event theo chủ thể và mục đích, đánh giá hiệu lực |
| Nội dung nào đã được trình bày lúc đó? | Kho phiên bản thông báo, cấu hình luồng |
| Sau khi rút lại, luồng xử lý đã dừng chưa? | Event rút lại, trạng thái hiện hành, log quyết định và xác nhận đích |
| Có mục đích nào chưa được phê duyệt vẫn gửi dữ liệu không? | Danh mục mục đích, API/SDK, hệ thống phân tích và đối soát |
| Có sự kiện giả hoặc sửa lịch sử không? | Quyền ghi, kiểm tra toàn vẹn, audit quản trị và điều tra |
| Có xử lý ngoài khoảng hiệu lực không? | Dòng thời gian consent và hoạt động processing |
| Có thu quá nhiều dữ liệu chứng minh không? | Data inventory, chính sách lưu, đánh giá mục đích từng trường |

### 18.3. Phân tích số liệu kiểm toán không cần giám sát từng cá nhân

Các báo cáo vận hành như tỷ lệ đồng bộ thành công, số sự kiện lỗi, số trường hợp mục đích không rõ phiên bản, thời gian xử lý rút lại hoặc tỷ lệ bản ghi thiếu thông tin có thể được **tổng hợp**, tránh tạo thêm dashboard theo dõi chi tiết mọi lựa chọn cá nhân nếu không cần thiết.

## 19. Phân tích tình huống: Nền tảng học tập và đồng ý phân tích tùy chọn

### 19.1. Bối cảnh

Một nền tảng học trực tuyến cung cấp bài học, tiến độ và thông báo khóa học. Nhóm sản phẩm muốn thêm công cụ đo hành vi sử dụng ở cấp cá nhân cho mục đích tối ưu trải nghiệm; giả sử đã có đánh giá cho thấy hoạt động phụ trợ này cần một cơ chế đồng ý theo quy định áp dụng.

Luồng hiện tại có những vấn đề:

- Khi tạo tài khoản, ô “Tôi đồng ý các điều khoản và mọi hoạt động xử lý dữ liệu” được tích sẵn.
- Database chỉ lưu `analytics_consent=true`, không biết thông báo phiên bản nào.
- Công cụ phân tích chạy ngay khi trang tải, **trước khi** người dùng chọn.
- Khi tắt analytics trong cài đặt, giao diện đổi trạng thái nhưng SDK vẫn gửi sự kiện cho đến lần đăng nhập sau.
- Nhà cung cấp phân tích lưu dữ liệu trong thời hạn riêng, chưa có cơ chế nhận sự kiện rút lại.
- Nhóm dự định dùng dữ liệu đã thu để huấn luyện mô hình dự đoán năng lực học, ngoài mô tả ban đầu.

### 19.2. Phân tích lỗi

| Vấn đề | Vì sao không thể chỉ sửa `consent=true/false`? | Hành động cần đánh giá |
| --- | --- | --- |
| Tích sẵn lựa chọn | Không chứng minh hành động chủ động khi điều kiện áp dụng đòi hỏi | Thiết kế lại trải nghiệm lựa chọn công bằng |
| Không lưu phiên bản thông báo | Không biết phạm vi thực tế được người dùng thấy | Version nội dung và event gắn phiên bản |
| SDK gửi trước khi có lựa chọn | Xử lý có thể xảy ra khi chưa đáp ứng điều kiện | Chặn SDK/pipeline ở phía thực thi trước khi được phép |
| Tắt giao diện nhưng SDK vẫn chạy | Trạng thái không được thực thi nhất quán | Đồng bộ, invalidation, giám sát và xử lý độ trễ |
| Đối tác chưa hỗ trợ rút lại | Không kiểm soát luồng downstream | Rà soát bên nhận, hợp đồng, API và khả năng ngừng xử lý |
| Huấn luyện mô hình theo mục đích mới | Consent cho thống kê không tự bao phủ dự đoán năng lực | Đánh giá mục đích mới, căn cứ, tác động và biện pháp thích hợp |

### 19.3. Thiết kế lại

1. Tách thông báo về chức năng học tập khỏi phần xử lý phân tích tùy chọn; xác định cụ thể trường, mục đích và lựa chọn theo quy định.
2. Chỉ kích hoạt xử lý dựa vào consent khi trạng thái hợp lệ **đã được máy chủ ghi nhận và có thể kiểm chứng**.
3. Ghi event cho từng mục đích, gồm mã chủ thể, hành động, phiên bản thông báo, thời gian và kênh ở mức cần thiết.
4. Giữ kho phiên bản thông báo ổn định để truy lại nội dung đã hiển thị.
5. Khi người dùng thay đổi/rút lại, ghi event mới, cập nhật trạng thái và **chặn hoạt động mới** trong phạm vi bị ảnh hưởng.
6. Truyền thay đổi đến SDK, hàng đợi và nhà cung cấp; xử lý retry, kiểm chứng xác nhận hoặc có cơ chế kiểm soát khác phù hợp.
7. Đánh giá dữ liệu đã thu, thời hạn, yêu cầu xóa/hạn chế và phạm vi xử lý tiếp theo.
8. Trước khi triển khai suy luận năng lực học hoặc huấn luyện mô hình, thực hiện đánh giá mục đích và cơ sở/điều kiện mới, quyền trẻ em nếu liên quan, PIA/DPIA khi cần và phương án ít xâm lấn hơn.

### 19.4. Bài học từ tình huống

Audit trail có thể chứng minh lựa chọn nào được ghi khi nào. **Nó không sửa được pipeline đang gửi dữ liệu trước khi có lựa chọn, hoặc một đối tác tiếp tục sử dụng dữ liệu ngoài phạm vi.** Vì vậy, khả năng quản trị consent phải đi cùng **chính sách thực thi trên các luồng xử lý**.

## 20. Tình huống thứ hai: Thay đổi số điện thoại và nhận thông báo

Một người dùng đổi số điện thoại nhận tin nhắn. Hồ sơ cũ cho biết người dùng đã đồng ý nhận một loại thông báo tiếp thị; hệ thống đang có hàng đợi SMS và một bản export cho nhà cung cấp.

Cần tách ít nhất ba sự kiện:

1. **Cập nhật thông tin liên hệ:** số điện thoại thay đổi sau khi xác minh thích hợp.
2. **Lựa chọn về mục đích:** sự đồng ý/điều kiện xử lý cho mục đích gửi tin có còn phù hợp về phạm vi và kênh với dữ liệu mới không? Cần xác định theo quy định và cách lựa chọn đã thu.
3. **Thực thi downstream:** hủy hoặc cập nhật các tin đang chờ để tránh gửi đến số cũ; phối hợp với nhà cung cấp khi cần.

Không nên suy ra rằng **đổi số điện thoại luôn đồng nghĩa rút lại đồng ý**, cũng không nên tự động lấy bằng chứng đồng ý gắn với số cũ để cho phép mọi hình thức liên hệ tại số mới mà không đánh giá ngữ cảnh. Quản trị đúng cần ghi được **sự kiện nào thay đổi dữ liệu liên hệ, sự kiện nào thay đổi lựa chọn và việc gửi tin đã dùng trạng thái nào**.

## 21. Quyền chủ thể dữ liệu và dữ liệu chứng minh đồng ý

### 21.1. Các loại yêu cầu có thể liên quan

Tùy pháp luật áp dụng, cá nhân có thể yêu cầu:

- Biết hoạt động xử lý nào dựa trên sự đồng ý và mục đích tương ứng.
- Xem hoặc truy cập thông tin về lựa chọn, thời điểm và trạng thái của mình trong phạm vi quyền áp dụng.
- Điều chỉnh hoặc rút lại lựa chọn phù hợp.
- Yêu cầu xử lý dữ liệu đã thu, gồm xóa, hạn chế hoặc phản đối theo quyền và ngoại lệ cụ thể.
- Khiếu nại khi cho rằng hệ thống ghi nhận đồng ý không đúng hành động thực tế.

### 21.2. Không tiết lộ dữ liệu của người khác

Một event có thể chứa mã nhân viên, người đại diện, hoặc liên quan đến nhiều cá nhân. Khi trả lời yêu cầu truy cập, phải xem quyền và lợi ích của những người khác; có thể cần giới hạn hoặc che một phần theo quy định áp dụng.

### 21.3. Kiểm tra trước khi phản hồi

- Người yêu cầu có đúng thẩm quyền với dữ liệu không?
- Bằng chứng thuộc mục đích và thời gian nào?
- Có thể giải thích trạng thái bằng ngôn ngữ dễ hiểu, không chỉ gửi các mã `event_id`?
- Có cần che thông tin kỹ thuật hoặc dữ liệu cá nhân bên thứ ba không?
- Nếu ghi nhận sai, hệ thống có quy trình điều tra, sửa trạng thái và **ghi thêm sự kiện điều chỉnh có giải trình** thay vì lặng lẽ sửa lịch sử không?

Kiểm tra danh tính phải tương xứng, tránh buộc cá nhân gửi thêm giấy tờ nhạy cảm không cần thiết chỉ để thực hiện quyền.

## 22. Đánh giá tác động quyền riêng tư cho cơ chế consent

Bản thân hệ thống ghi bằng chứng đồng ý cũng là hoạt động xử lý dữ liệu cá nhân, có thể có các rủi ro riêng:

1. **Thu quá mức**: lưu IP, dấu vân tay thiết bị, vị trí chính xác cho tất cả sự kiện mà không có mục đích rõ.
2. **Lộ lịch sử lựa chọn**: cho phép nhân viên hoặc đối tác biết người dùng quan tâm các mục đích nhạy cảm.
3. **Giả mạo hành động**: event bị ghi bởi hệ thống hoặc nhân viên mà không có hành động hợp lệ.
4. **Sửa hoặc xóa trái phép**: lịch sử rút lại bị thay thành cấp đồng ý.
5. **Sai lệch trạng thái**: event được ghi nhưng dịch vụ thực thi còn dùng cache cũ.
6. **Quá hạn lưu**: bằng chứng tồn tại lâu hơn nhu cầu được phép, tạo hồ sơ hành vi.
7. **Nhầm mục đích**: một sự kiện được dùng để “mở khóa” các hoạt động rộng hơn phạm vi đã đồng ý.
8. **Lỗi quyền đại diện**: ghi nhận hành động của người không có thẩm quyền hoặc tiết lộ thông tin cho người đại diện không phù hợp.

### 22.1. Khi nên sàng lọc PIA/DPIA

Đặc biệt nên xem xét đánh giá tác động khi quản lý lựa chọn cho **số lượng lớn cá nhân, dữ liệu có khả năng nhạy cảm, trẻ em, giám sát/nhắm mục tiêu cá nhân hoặc nhiều đối tác xuyên hệ thống**. Việc có bắt buộc thực hiện PIA/DPIA hay hồ sơ tương đương phụ thuộc pháp luật và bối cảnh.

Một đánh giá tốt không chỉ hỏi “log có bị hack không?” mà còn hỏi **việc dùng bằng chứng có làm hạn chế lựa chọn, tạo hồ sơ quá chi tiết hoặc bỏ qua hành động rút lại không?**

## 23. Phân công trách nhiệm và quy trình kiểm soát

| Vai trò | Trách nhiệm cốt lõi |
| --- | --- |
| **Chủ sản phẩm** | Xác định mục đích, luồng lựa chọn, giá trị chức năng và tác động tới người dùng |
| **Privacy/pháp chế/tuân thủ** | Đánh giá khi nào dùng consent, điều kiện hợp lệ, phạm vi thông báo, quyền và thời hạn |
| **Thiết kế trải nghiệm** | Tạo lựa chọn rõ, công bằng, dễ tiếp cận và thay đổi/rút lại |
| **Backend/kiến trúc** | Event store, phiên bản, trạng thái hiện hành, tính nhất quán và API kiểm tra |
| **Data/analytics/ML** | Đảm bảo các pipeline chỉ dùng dữ liệu theo mục đích/điều kiện được phép, xử lý trạng thái mới |
| **Security** | Phân quyền, tính toàn vẹn bằng chứng, xác thực actor và giám sát truy cập/lạm dụng |
| **SRE/vận hành** | Đảm bảo đồng bộ, retry, xử lý lỗi, backup, khôi phục và đối soát |
| **Hỗ trợ người dùng** | Giải thích, tiếp nhận rút lại/khiếu nại, xác minh yêu cầu và chuyển tiếp đúng |
| **Đối tác/nhà cung cấp** | Nhận và thực thi thay đổi được yêu cầu; dùng dữ liệu đúng phạm vi, báo lỗi/sự cố |

### 23.1. Các chỉ số giám sát có ích

Có thể đo tỷ lệ event thiếu phiên bản thông báo, tỷ lệ ghi trùng, tỷ lệ đồng bộ không thành công, độ trễ rút lại đến khi đích xác nhận, số trường hợp pipeline xử lý khi trạng thái không hợp lệ hoặc số phiên bản thông báo chưa có bằng chứng triển khai.

Ưu tiên **chỉ số vận hành tổng hợp** khi đủ; không nên tạo thêm bảng phân tích hành vi từng người chỉ để đo hiệu quả consent.

## 24. Checklist thiết kế bằng chứng và audit trail

- [ ] Đã xác định hoạt động nào thực sự dựa trên **sự đồng ý**, thay vì mặc định mọi xử lý đều cần checkbox.
- [ ] Mỗi mục đích có mã và mô tả riêng, không dùng một cờ toàn tài khoản cho mọi hoạt động.
- [ ] Giao diện trình bày thông tin và lựa chọn theo điều kiện áp dụng; không tạo sự đồng ý giả bằng mặc định hoặc ép buộc.
- [ ] Có cơ chế xác định người thực hiện và thẩm quyền đại diện khi phù hợp.
- [ ] Sự kiện ghi rõ **ai, mục đích nào, hành động nào, phiên bản thông báo, kênh và thời điểm** ở mức cần thiết.
- [ ] Lưu được nội dung/phiên bản thông báo tương ứng; không chỉ lưu URL luôn bị cập nhật.
- [ ] Phân biệt **chưa lựa chọn, từ chối, đã cấp, rút lại và cần rà soát lại**.
- [ ] Có sổ sự kiện và trạng thái hiện hành hoặc cơ chế tương đương để vừa truy vết vừa ra quyết định.
- [ ] Đã xử lý ghi trùng, sự kiện đến sai thứ tự, chênh lệch thời gian và lựa chọn offline theo chính sách rõ.
- [ ] API không tin mục đích, trạng thái và thời gian do client tự khai báo mà thiếu xác thực/kiểm tra.
- [ ] Hoạt động dựa trên consent không bắt đầu **trước khi các điều kiện cần được đáp ứng**.
- [ ] Khi rút lại, hệ thống ghi event, chặn xử lý mới liên quan và đồng bộ đến các đích phù hợp.
- [ ] Có cách kiểm tra đồng bộ thành công/thất bại, retry, cache và hàng đợi còn công việc cũ.
- [ ] Không suy ra đồng ý với phiên bản cũ bao phủ mọi mục đích/bên nhận mới.
- [ ] Bằng chứng có quyền truy cập hạn chế, kiểm soát thay đổi trái phép và lịch sử quản trị khi cần.
- [ ] Không thu IP, vị trí, giấy tờ, ảnh chụp màn hình hoặc nội dung request chỉ để “cho chắc” khi chưa chứng minh cần.
- [ ] Đã quy định thời hạn lưu/xóa cho audit trail, log phụ trợ, phiên bản thông báo và bằng chứng đại diện.
- [ ] Có quy trình giải thích, truy cập, khiếu nại, thay đổi/rút lại và xử lý quyền của chủ thể dữ liệu theo quy định.
- [ ] Đã đánh giá nhu cầu PIA/DPIA và rủi ro với trẻ em, người dễ bị tổn thương, dữ liệu nhạy cảm và nhiều đối tác khi liên quan.
- [ ] Có người chịu trách nhiệm kiểm tra định kỳ rằng **hành vi xử lý thực tế** khớp lịch sử lựa chọn.

## 25. Những hiểu nhầm thường gặp

**“Lưu `consent=true` là đủ chứng minh đồng ý.”** Không đúng trong nhiều tình huống: không biết mục đích, cách hình thành, nội dung đã trình bày, thời điểm hay lịch sử rút lại.

**“Có timestamp và IP tức là đồng ý hợp lệ.”** Không đúng. Điều kiện hợp lệ còn liên quan đến tự nguyện, rõ ràng, thông tin, phạm vi và quy định áp dụng; IP còn có thể là dữ liệu thu thừa.

**“Lưu ảnh màn hình mỗi lần bấm nút sẽ giải quyết mọi tranh chấp.”** Không chắc. Ảnh có thể chứa dữ liệu riêng tư khác, không chứng minh người dùng hiểu; quản lý phiên bản thông báo và event thường là phương án đáng xem xét.

**“Nếu không đồng ý analytics thì ứng dụng cũng phải chặn mọi xử lý.”** Không thể suy ra. Hoạt động nào cần consent và hoạt động nào dựa trên căn cứ/điều kiện khác phải được đánh giá riêng.

**“Từ chối, chưa lựa chọn và rút lại đều giống nhau.”** Không đúng. Chúng thể hiện lịch sử và hệ quả có thể khác, dù một số hoạt động đều phải không được thực hiện.

**“Rút lại đồng ý chỉ là tắt nút trong giao diện.”** Không đúng. Hệ thống thực thi và các bên nhận cần được cập nhật theo phạm vi áp dụng.

**“Đã gửi lệnh rút lại cho đối tác nghĩa là đối tác đã thực hiện.”** Không đúng. Cần phân biệt yêu cầu đã gửi, đã nhận, đã áp dụng và lỗi cần xử lý.

**“Consent đã cấp sẽ có hiệu lực vĩnh viễn cho mọi phiên bản chính sách.”** Không đúng. Mục đích, phạm vi và điều kiện có thể thay đổi; cần đánh giá lại khi nội dung thay đổi đáng kể.

**“Audit log dạng append-only thì không bao giờ được xóa.”** Không đúng như một quy tắc chung. Tính toàn vẹn phải kết hợp với thời hạn lưu và nghĩa vụ quyền riêng tư.

**“Hash hoặc blockchain tự chứng minh hành động là tự nguyện.”** Không đúng. Chúng có thể hỗ trợ kiểm tra tính toàn vẹn của thông tin đã lưu, không chứng minh tính hợp lệ của giao diện hoặc tư cách người thao tác.

**“Nếu người dùng đổi số điện thoại, consent chắc chắn vẫn áp dụng cho mọi số mới.”** Không thể mặc định. Cần xem phạm vi theo mục đích, kênh, nội dung và quy định.

**“Người đại diện có thể đồng ý cho mọi dữ liệu của trẻ trong mọi hoàn cảnh.”** Không đúng. Vai trò và thẩm quyền phụ thuộc trường hợp và pháp luật, đồng thời cần xem lợi ích/quyền của trẻ.

**“Audit trail là một dự án security, không liên quan privacy.”** Không đúng. Chính log bằng chứng có thể chứa dữ liệu cá nhân; đồng thời cần phục vụ minh bạch và thực thi lựa chọn.

## 26. Câu hỏi tự kiểm tra

1. Vì sao một cờ `consent_active=true` không thể thay thế lịch sử sự kiện đồng ý?
2. Để biết người dùng đã đồng ý với nội dung nào vào một ngày trước, hệ thống cần lưu những tham chiếu nào?
3. Phân biệt `notice_presented` với `consent_granted`. Vì sao việc trang đã hiển thị không tự chứng minh đồng ý?
4. Người dùng rút lại đồng ý nhưng đối tác vẫn nhận sự kiện phân tích. Bạn sẽ kiểm tra những thành phần nào?
5. Vì sao “đã gửi sự kiện rút lại” và “đích đã áp dụng trạng thái” là hai mốc khác nhau?
6. Khi hai thiết bị cùng thay đổi lựa chọn và mạng gửi sự kiện sai thứ tự, cách ghi đè theo request đến cuối có thể gây lỗi gì?
7. Vì sao lưu IP và vị trí chính xác cho mọi sự kiện đồng ý có thể trái nguyên tắc tối thiểu hóa?
8. Khi bản thông báo được sửa để thêm mục đích chia sẻ dữ liệu với đối tác, có thể tự dùng sự đồng ý với phiên bản cũ không?
9. Audit trail dạng append-only có đồng nghĩa với quyền giữ vô thời hạn không? Vì sao?
10. Một nhân viên hỗ trợ nhập “đã đồng ý” thay khách hàng. Những điều kiện và bằng chứng nào phải được xem xét?
11. Phân biệt bằng chứng đồng ý, bản thông báo, trạng thái hiện hành và log thực thi xử lý.
12. Một thiếu niên chuyển sang nhóm tuổi có cơ chế tự quản lý dữ liệu khác. Vì sao cần rà soát bằng chứng và quyền đại diện?
13. Khi đáp ứng yêu cầu xóa tài khoản, tổ chức có thể giữ một phần lịch sử consent không? Cần căn cứ vào yếu tố nào?
14. Làm sao kiểm toán việc gửi thông báo tiếp thị vào một thời điểm quá khứ mà không chỉ xem boolean hiện tại?

**Gợi ý trả lời:**

1. Boolean không có mục đích/phiên bản/thời gian/hành động và không cho biết lịch sử cấp–rút.
2. Mã mục đích, phiên bản thông báo và bản nội dung lưu, event, thời gian và kênh.
3. Hiển thị trang không phải hành động chấp thuận; cần event phản ánh lựa chọn phù hợp.
4. Consent API, trạng thái hiện hành, cache, pipeline, SDK, queue, outbox và xác nhận đối tác.
5. Network hoặc consumer có thể lỗi/chậm; cần đối soát và xử lý retry.
6. Consent có thể bị bật lại bởi event cũ, nên cần thứ tự/phiên bản đáng tin và idempotency.
7. Đây là dữ liệu cá nhân mới có rủi ro riêng, phải chứng minh thực sự cần cho mục đích bằng chứng.
8. Không tự động; phải sàng lọc thay đổi mục đích/điều kiện và thiết kế lựa chọn phù hợp.
9. Không; còn nghĩa vụ giới hạn mục đích và lưu giữ theo thời hạn phù hợp.
10. Xác minh khách, tư cách nhân viên, nội dung đã giải thích, hành động thật và cách ghi nhận theo quy định.
11. Bản thông báo là nội dung; event ghi hành động; trạng thái là kết luận hiện hành; log thực thi ghi thao tác thực tế.
12. Điều kiện tuổi, thẩm quyền đại diện và quyền tự quyết có thể thay đổi.
13. Phải xem mục đích chứng minh, nghĩa vụ/căn cứ giữ, thời hạn, giới hạn truy cập và quyền/ngoại lệ áp dụng.
14. Đối chiếu event theo thời gian, phiên bản, rút lại có hiệu lực, bản ghi quyết định và thao tác gửi thực tế.

## 27. Ghi nhớ

- **Bằng chứng đồng ý phải gắn với một mục đích và phiên bản thông tin cụ thể**, không chỉ một cờ trong hồ sơ người dùng.
- **Audit trail là chuỗi sự kiện** thể hiện cấp, từ chối, thay đổi, rút lại và việc thực thi lựa chọn; **trạng thái hiện hành** chỉ là một ảnh chụp tại thời điểm kiểm tra.
- **Đồng ý hợp lệ không được tạo ra bằng log**. Giao diện, quyền lựa chọn, thông báo và tư cách người thực hiện phải phù hợp với quy định và hoàn cảnh thực tế.
- **Rút lại đồng ý cần được thực thi trong các luồng liên quan**, bao gồm cache, queue, hệ thống phân tích và đối tác khi cần; không dừng ở đổi nút trên giao diện.
- **Tính toàn vẹn, khả năng kiểm toán và tối thiểu hóa phải đi cùng nhau**: bảo vệ bằng chứng, tránh thu thừa và xác định thời hạn lưu.
- **Privacy by Design** đòi hỏi kiểm tra điều kiện và trạng thái trước khi xử lý, ghi nhận thay đổi có thể truy vết, hỗ trợ quyền chủ thể dữ liệu và đánh giá tác động khi rủi ro tăng.

Câu hỏi kết thúc: **“Nếu một cá nhân hỏi ‘Tôi đã đồng ý cho điều gì, lúc nào, và sau khi tôi rút lại thì điều gì thực sự dừng?’, hệ thống có thể trả lời bằng bằng chứng đáng tin, đúng phạm vi và không thu thừa dữ liệu hay không?”**

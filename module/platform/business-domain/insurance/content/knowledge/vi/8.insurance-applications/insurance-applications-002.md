# Thông tin định danh, liên hệ và quan hệ giữa các bên

> **Trọng tâm:** Một người có thể xuất hiện trong nhiều hồ sơ và giữ nhiều vai trò, nhưng thông tin liên hệ, quan hệ gia đình và quyền thực hiện giao dịch không thay thế cho nhau. Phân tích đúng hồ sơ tham gia bảo hiểm phải trả lời được: **ai là chủ thể, giữ vai trò gì, đối với hợp đồng hoặc quyền lợi nào, trong khoảng thời gian nào, và dựa trên bằng chứng nào?**

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu định danh, dữ liệu liên hệ, vai trò trong hồ sơ và quan hệ giữa các chủ thể.
2. Xác định riêng bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng, người nộp hồ sơ, người đóng tiền và người nhận tiền thực tế.
3. Mô tả bằng chứng và trạng thái kiểm chứng cho từng nhóm thông tin, thay vì dùng một cờ “đã xác thực” cho tất cả.
4. Phân tích tình huống trùng tên, dùng chung số liên hệ, đổi giấy tờ, sửa lỗi tên, ủy quyền và thay đổi người thụ hưởng.
5. Giữ được lịch sử vai trò và phiên bản hợp đồng để xử lý sự kiện quá khứ, hồ sơ bổ sung và các yêu cầu cùng sử dụng một hạn mức.
6. Chuyển các quyết định nghiệp vụ thành dữ liệu và tiêu chí kiểm thử có thể đối chiếu.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Hồ sơ tham gia**, tập trung vào nghiệp vụ bảo hiểm thương mại. Những khái niệm BA nền tảng được giả định đã học ở module BUSINESS_ANALYSIS. Bài không hướng dẫn thu thập toàn bộ thông tin cá nhân của khách hàng, cũng không thay thế việc đối chiếu pháp luật, quy tắc sản phẩm và quy trình được doanh nghiệp phê duyệt.

Toàn bộ tên ngắn, mã người, chứng từ, địa chỉ và số tiền trong tình huống dưới đây là **dữ liệu tổng hợp phục vụ học tập**. Các mã `SYN-*` không phải số giấy tờ do cơ quan có thẩm quyền cấp. Không dùng dữ liệu khách hàng thật để làm bài tập.

## 2. Bốn lớp thông tin phải tách biệt

Một biểu mẫu thường đặt họ tên, số giấy tờ, điện thoại và “quan hệ với người được bảo hiểm” cạnh nhau. Cách trình bày này thuận tiện cho việc nhập liệu, nhưng không có nghĩa bốn nhóm dữ liệu có cùng ý nghĩa hoặc cùng vòng đời.

| Lớp | Câu hỏi nghiệp vụ | Ví dụ tổng hợp | Sai lầm cần tránh |
|---|---|---|---|
| Chủ thể và định danh | Người hoặc tổ chức này là ai? | `SYN-P02`, hồ sơ định danh đã kiểm chứng | Dùng điện thoại làm mã định danh duy nhất |
| Điểm liên hệ | Có thể liên lạc qua đâu, với ai, cho mục đích nào? | Điểm liên hệ `SYN-C02` của Lan, dùng nhận thông báo hợp đồng | Người trả lời điện thoại đương nhiên có quyền sửa hợp đồng |
| Vai trò theo hồ sơ | Chủ thể tham gia với tư cách gì? | Minh là bên mua của hợp đồng `SYN-H07`; Lan là người được bảo hiểm | Chỉ lưu một cột “khách hàng chính” |
| Quan hệ giữa các chủ thể | Hai chủ thể liên quan với nhau thế nào? | Minh khai quan hệ vợ chồng với Lan, có hồ sơ đối chiếu | Quan hệ vợ chồng tự động cho phép nhận mọi khoản tiền |

**Định danh trả lời “là ai”; vai trò trả lời “được tham gia với tư cách gì”; quan hệ trả lời “liên hệ thế nào”; thẩm quyền giao dịch trả lời “được làm việc gì”.** Bốn câu hỏi cần bằng chứng phù hợp, không được suy diễn từ một câu sang các câu còn lại.

Ví dụ: một nhân viên công ty có tên trong danh sách người được bảo hiểm nhóm. Việc đó không biến nhân viên thành bên mua của hợp đồng nhóm. Nhân sự phụ trách gửi danh sách là đầu mối liên hệ của tổ chức, chưa chắc là người đại diện có quyền ký sửa hợp đồng. Tài khoản ngân hàng của công ty dùng chuyển phí cũng không phải tài khoản nhận mọi quyền lợi của từng nhân viên.

### 2.1. Nền tảng pháp lý và phạm vi vận dụng

Điều 4 của Luật Kinh doanh bảo hiểm phân biệt bên giao kết và đóng phí, chủ thể có đối tượng được bảo hiểm, và người được chỉ định nhận tiền theo hợp đồng. Điều 41 quy định việc chỉ định, thay đổi người thụ hưởng; hợp đồng nhóm cần đối chiếu riêng Điều 42. Không dùng quan hệ thân nhân thay cho thủ tục chỉ định hoặc chấp thuận cần thiết. Tham chiếu bản hợp nhất 31/VBHN-VPQH năm 2026, đồng thời kiểm tra quy định áp dụng cho hợp đồng cụ thể. [Nguồn chính thức: Luật Kinh doanh bảo hiểm, Điều 4, 41 và 42](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Phần còn lại trình bày **mô hình phân tích đề xuất** và **quy tắc giả định của tình huống**, không khẳng định mọi doanh nghiệp sử dụng cùng cấu trúc dữ liệu, cùng bộ giấy tờ hay cùng cơ chế hiệu lực. Các trường cụ thể phải được chủ sở hữu nghiệp vụ chốt theo sản phẩm và kênh giao dịch.

## 3. Phân vai trước khi thiết kế trường thông tin

### 3.1. Vai trò không phải nhãn cố định của một người

Không nên gắn thuộc tính toàn cục `is_policyholder = true` vào một người rồi dùng cho mọi hợp đồng. Một người có thể là bên mua ở hợp đồng A, người được bảo hiểm ở hợp đồng B, và người thụ hưởng cho một quyền lợi ở hợp đồng C.

Một quan hệ vai trò đủ rõ thường cần:

```text
Chủ thể + loại vai trò + hồ sơ/hợp đồng/quyền lợi áp dụng
+ khoảng hiệu lực + trạng thái phê duyệt + căn cứ ghi nhận
```

| Vai trò | Cần xác định | Không tự động suy ra |
|---|---|---|
| Bên mua bảo hiểm | Chủ thể giao kết; phạm vi quyền theo hợp đồng và quy định áp dụng | Luôn là người được bảo hiểm hoặc người nhận bồi thường |
| Người được bảo hiểm | Người/tổ chức gắn với đối tượng và quyền lợi được bảo hiểm | Luôn là người nộp phí hoặc người gửi hồ sơ |
| Người thụ hưởng | Chỉ định hợp lệ cho quyền lợi nào, thứ tự hoặc tỷ lệ nào | Nhận mọi loại quyền lợi trên cùng hợp đồng |
| Người đóng tiền thực tế | Giao dịch thu phí nào, cho hợp đồng nào, đã phân bổ ra sao | Có quyền thay đổi người thụ hưởng |
| Người nộp hồ sơ | Ai gửi hồ sơ tham gia, bổ sung hoặc yêu cầu chi trả | Là người có quyền nhận tiền |
| Người liên hệ | Được nhận loại thông báo nào, qua kênh nào | Được xem toàn bộ hồ sơ sức khỏe |
| Người đại diện/được ủy quyền | Đại diện cho ai, làm việc gì, trong thời hạn nào | Có quyền thực hiện mọi giao dịch của người được đại diện |
| Người nhận tiền thực tế | Nhận thay hay nhận theo quyền của chính mình, với căn cứ nào | Là người thụ hưởng chỉ vì đứng tên tài khoản |

Các vai trò vận hành như người nộp hồ sơ và người liên hệ không nhất thiết là thuật ngữ được định nghĩa trong luật. Cần ghi rõ đây là khái niệm phục vụ quy trình của hệ thống.

### 3.2. Quan hệ phải có hướng và có phạm vi

Trường “quan hệ: con” thiếu chủ thể gốc sẽ khó sử dụng. Phải biết **ai là con của ai**, và khai báo đó dùng để đánh giá điều kiện tham gia, kiểm tra đại diện hay diễn giải quan hệ của người thụ hưởng.

Ví dụ:

```text
SYN-P03 --là con của--> SYN-P02
SYN-P01 --là bên mua của--> SYN-H07
SYN-P02 --là người được bảo hiểm của--> SYN-H07 / quyền lợi sức khỏe
SYN-P03 --được chỉ định thụ hưởng--> SYN-H07 / quyền lợi tử vong / phiên bản B1
```

Dòng thứ nhất không tự tạo ra ba dòng sau. Dòng thứ tư không cho phép `SYN-P03` yêu cầu thay đổi mức phí hoặc nhận quyền lợi điều trị của `SYN-P02`.

Các trạng thái nên phân biệt: **khách hàng khai báo**, **đang kiểm chứng**, **đã kiểm chứng cho mục đích xác định**, **có mâu thuẫn**, **đã kết thúc hiệu lực**. Chẳng hạn, một tài liệu được chấp nhận để chứng minh quan hệ trong hồ sơ tham gia không mặc nhiên là căn cứ ủy quyền nhận tiền.

### 3.3. Tổ chức và người đại diện

Với bên mua là tổ chức, cần tách ít nhất ba chủ thể:

- Tổ chức giao kết hợp đồng.
- Cá nhân đại diện hoặc ký giao dịch thay mặt tổ chức.
- Cá nhân đầu mối nhận, gửi thông tin vận hành.

Hồ sơ cần xác định căn cứ đại diện và phạm vi giao dịch. Việc một nhân viên dùng email tên miền doanh nghiệp, đính kèm danh sách nhân viên và nộp phí đúng không đủ để hệ thống tự xác nhận quyền ký sửa điều khoản. Khi nhân sự đầu mối nghỉ việc, thay điểm liên hệ không đồng nghĩa thay bên mua bảo hiểm.

Với người chưa thành niên hoặc trường hợp cần đại diện khác, dữ liệu về quan hệ gia đình và dữ liệu về tư cách đại diện cũng phải tách riêng. Không tự đặt quy tắc “cha/mẹ luôn ký thay cho mọi giao dịch”; cần đối chiếu căn cứ và yêu cầu pháp lý áp dụng cho đúng hành vi.

## 4. Định danh: nhận diện đúng người, không chỉ nhập đúng định dạng

### 4.1. Khóa nội bộ ổn định và bằng chứng có vòng đời

Nên dùng một mã chủ thể nội bộ ổn định để liên kết hồ sơ. Số giấy tờ là thuộc tính của bằng chứng định danh, có thể được thay đổi, cấp lại, hết hạn hoặc đính chính. Không thay toàn bộ lịch sử hợp đồng chỉ vì khách hàng có giấy tờ mới.

| Nhóm dữ liệu | Nội dung cần phân tích | Cách kiểm soát gợi ý |
|---|---|---|
| Tên | Tên pháp lý, tên từng được ghi nhận, tên thể hiện trên hồ sơ ký | Giữ nguyên dữ liệu gốc; tách giá trị chuẩn hóa để tìm kiếm |
| Ngày sinh hoặc thông tin thành lập | Độ chính xác, nguồn, tình trạng mâu thuẫn | Không tự điền ngày mặc định cho dữ liệu thiếu |
| Bằng chứng định danh | Loại, cơ quan hoặc quốc gia cấp khi cần, tình trạng và thời hạn | Không chỉ kiểm tra độ dài chuỗi |
| Liên kết bằng chứng với chủ thể | Vì sao kết luận giấy tờ thuộc người này? | Ghi kết quả đối chiếu và người/hệ thống kiểm chứng |
| Lịch sử | Giá trị trước/sau, thời điểm, căn cứ thay đổi | Không ghi đè làm mất bằng chứng từng dùng khi giao kết |
| Nguồn | Khách hàng khai, tư vấn viên nhập, tài liệu đối chiếu, nguồn được phép kiểm tra | Không coi mọi nguồn có độ tin cậy như nhau |

Không dùng số căn cước mẫu có vẻ hợp lệ, ảnh giấy tờ thật hoặc số điện thoại cá nhân trong dữ liệu kiểm thử. Ví dụ của bài chỉ dùng `SYN-ID-P02` và điểm liên hệ có nhãn, không tạo số có khả năng trùng người thật.

### 4.2. Ba câu hỏi kiểm chứng khác nhau

NIST SP 800-63A-4 tách việc phân giải danh tính, kiểm tra bằng chứng và xác minh người xuất trình có đúng là người gắn với bằng chứng. Cách tách này hữu ích để phân tích trạng thái định danh; đây là tham chiếu kỹ thuật, không phải quy định bắt buộc cho mọi sản phẩm bảo hiểm Việt Nam. [NIST: Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

Vận dụng vào hồ sơ tham gia:

1. **Phân giải chủ thể:** dữ liệu đang mô tả một người duy nhất hay nhiều người có thông tin gần giống nhau?
2. **Kiểm tra bằng chứng:** tài liệu và thuộc tính khai báo có đủ căn cứ để chấp nhận theo quy trình không?
3. **Liên kết người giao dịch:** người đang yêu cầu có đúng là chủ thể đó hoặc người đại diện hợp lệ không?

Kiểm tra chuỗi định danh đúng mẫu chỉ giải quyết một phần rất nhỏ. Một giấy tờ đọc được chưa chứng minh người nộp hồ sơ có quyền sửa hợp đồng. Một mã OTP nhập đúng thường chỉ là một tín hiệu trong xác thực giao dịch theo thiết kế kênh; không nên diễn giải thành bằng chứng độc lập cho mọi quan hệ, thẩm quyền và quyền nhận tiền.

### 4.3. Bảng trạng thái có thể dùng trong phân tích

| Trạng thái | Ý nghĩa đề xuất | Hành vi tiếp theo |
|---|---|---|
| `DECLARED` | Đã ghi nhận thông tin khai báo | Cho lưu nháp; không hiển thị là đã kiểm chứng |
| `PENDING_EVIDENCE` | Thiếu bằng chứng cần cho hành vi cụ thể | Nêu rõ tài liệu hoặc dữ kiện còn thiếu |
| `UNDER_REVIEW` | Đủ đầu vào để đối chiếu, chưa kết luận | Theo dõi người xử lý và yêu cầu đang chờ |
| `VERIFIED_FOR_PURPOSE` | Đã đạt yêu cầu kiểm chứng cho mục đích được ghi rõ | Chỉ cho phép hành vi trong phạm vi tương ứng |
| `CONFLICT` | Nguồn hoặc thuộc tính quan trọng mâu thuẫn | Tạm dừng quyết định phụ thuộc vào mâu thuẫn; chuyển xử lý |
| `SUPERSEDED` | Bằng chứng cũ đã được thay thế | Giữ để truy vết, không mặc nhiên dùng cho giao dịch mới |

Không buộc mọi trường hợp thiếu giấy tờ đi vào cùng một trạng thái “từ chối”. Phải phân biệt hồ sơ cần bổ sung, hồ sơ có dữ liệu mâu thuẫn, giao dịch chưa được xác minh và kết luận cuối cùng do người có thẩm quyền đưa ra.

### 4.4. Khi nào là sửa dữ liệu, khi nào là đổi chủ thể?

- **Sửa lỗi tên:** bằng chứng xác nhận vẫn là cùng một người; ghi nhận đính chính và giữ bản khai gốc. Không tạo người mới chỉ vì thiếu dấu.
- **Đổi giấy tờ:** liên kết giấy tờ cũ và mới sau khi kiểm chứng; không thay mã chủ thể một cách máy móc.
- **Trùng tên, khác người:** giữ hai mã khác nhau, dù tên, năm sinh hoặc địa chỉ gần giống nhau.
- **Đã gộp nhầm:** cần quy trình tách có kiểm soát, rà lại vai trò, hợp đồng, chứng từ, yêu cầu chi trả và phân bổ hạn mức bị ảnh hưởng.
- **Thực sự đổi bên mua/người có vai trò:** đây là thay đổi vai trò hoặc hợp đồng theo quy trình phù hợp, không phải “đính chính thông tin cá nhân”.

Không sửa ngày sinh chỉ để hồ sơ qua kiểm tra tuổi tham gia. Nếu ngày sinh thay đổi làm ảnh hưởng điều kiện, phí hoặc thẩm định, cần phân tích tác động và chuyển đúng người xử lý thay vì coi là cập nhật liên hệ thông thường.

## 5. Liên hệ: điểm nhận thông tin không phải quyền xem mọi thông tin

### 5.1. Mỗi điểm liên hệ cần ngữ nghĩa riêng

Địa chỉ thường trú, địa chỉ liên lạc, email nhận chứng từ, số dùng xác thực giao dịch và đầu mối hỗ trợ không nhất thiết giống nhau. Trường “địa chỉ khách hàng” duy nhất sẽ che mất khác biệt này.

Một điểm liên hệ nên được phân tích theo các chiều:

| Chiều | Câu hỏi cần chốt |
|---|---|
| Chủ thể gắn với điểm liên hệ | Điểm này của ai, hay là điểm dùng chung được khai báo? |
| Người thực tế nhận | Chính chủ thể, người hỗ trợ hay đầu mối tổ chức? |
| Mục đích | Nhắc phí, chứng từ, bổ sung hồ sơ, xác thực giao dịch, thông báo chi trả? |
| Trạng thái kiểm chứng | Chưa kiểm chứng, đã kiểm tra khả năng tiếp nhận, có tranh chấp, ngừng dùng? |
| Ưu tiên | Kênh nào chính, kênh nào dự phòng cho từng loại thông báo? |
| Khoảng hiệu lực | Bắt đầu/kết thúc khi nào, đã được chấp thuận hay mới yêu cầu? |
| Phạm vi sử dụng | Hợp đồng nào, loại nội dung nào, có hạn chế dữ liệu nhạy cảm nào? |
| Kết quả gửi | Đã phát sinh thông báo, đã gửi, gửi lỗi, có xác nhận theo quy trình? |

**“Đã gửi”, “đã đến điểm nhận” và “đã được đúng người đọc/xác nhận” là các kết quả khác nhau.** Không tự đánh dấu hoàn tất yêu cầu bổ sung chỉ vì một hệ thống trả trạng thái gửi thành công.

### 5.2. Dùng chung điện thoại hoặc địa chỉ

Một gia đình có thể dùng chung địa chỉ; người lớn tuổi có thể nhờ người thân nhận thông báo. Đây là tình huống cần xử lý, không phải bằng chứng chắc chắn của hồ sơ trùng hoặc gian lận.

Thiết kế nên cho phép ghi rõ “điểm liên hệ dùng chung” và người nhận thực tế, nhưng phải kiểm tra loại thông báo có được gửi qua đó không. Ví dụ, thông báo chung “có yêu cầu bổ sung đang chờ” khác với việc đính kèm toàn bộ hồ sơ sức khỏe. Kênh nhận nhắc phí không mặc nhiên là kênh được phép nhận chẩn đoán hoặc tài khoản thanh toán.

Khi phát hiện một số liên hệ được dùng ở nhiều người, hệ thống có thể sinh tín hiệu rà soát. Kết luận gộp người hoặc dừng hồ sơ phải dựa trên thêm dữ kiện và quy trình đã chốt, không chỉ trên số lần xuất hiện của số điện thoại.

### 5.3. Thay liên hệ là giao dịch có rủi ro riêng

Yêu cầu đổi số liên hệ ngay trước khi yêu cầu chi trả có thể ảnh hưởng khả năng kiểm tra giao dịch. Cần xác định:

- Ai yêu cầu, đã xác thực và kiểm tra quyền thực hiện bằng cách nào?
- Thay cho một hợp đồng hay toàn bộ hồ sơ chủ thể?
- Thời điểm tiếp nhận khác gì thời điểm được chấp thuận và bắt đầu sử dụng?
- Có thông báo qua kênh cũ hoặc kênh độc lập theo quy trình được duyệt không?
- Nếu kênh cũ không còn dùng được, nhánh ngoại lệ nào giúp khách hàng hợp lệ tiếp tục?
- Những yêu cầu đang xử lý sẽ dùng điểm liên hệ nào, và gửi thông tin ở mức nào?

Không đặt quy tắc “phải có OTP số cũ trong mọi trường hợp” rồi làm người mất số không thể khôi phục. Cũng không cho phép thay số chỉ vì người gọi biết họ tên và số hợp đồng. Cần một nhánh xử lý ngoại lệ có bằng chứng, người phê duyệt và dấu vết riêng.

## 6. Quan hệ, đại diện và chỉ định thụ hưởng

### 6.1. Ba quan hệ thường bị nhầm

| Loại | Ví dụ | Căn cứ cần làm rõ |
|---|---|---|
| Quan hệ nhân thân hoặc tổ chức | Vợ chồng, con, nhân viên của tổ chức | Dùng cho điều kiện, quan hệ khai báo hoặc mục đích nghiệp vụ cụ thể |
| Quan hệ đại diện | Được nộp hồ sơ thay, nhận thông báo thay | Ai trao quyền, quyền gì, thời hạn, hạn chế và trạng thái |
| Chỉ định quyền lợi | Nhận 60% quyền lợi tử vong của một người được bảo hiểm | Quyền lợi, phiên bản chỉ định, hiệu lực, thứ tự hoặc tỷ lệ |

Một người có thể có cả ba quan hệ nhưng mỗi quan hệ vẫn cần dữ liệu riêng. Người nộp bổ sung tài liệu được chấp nhận chưa chắc có quyền ký thay đổi người thụ hưởng. Người được ủy quyền trao đổi hồ sơ chưa chắc được nhận tiền vào tài khoản của mình.

### 6.2. Không lưu tỷ lệ thụ hưởng thành thuộc tính của người

Tỷ lệ phải gắn với **hợp đồng, người được bảo hiểm, quyền lợi, nhóm/thứ tự chỉ định nếu có, và phiên bản**. Một người có thể được chỉ định 60% ở quyền lợi này và không có chỉ định ở quyền lợi khác.

Biểu mẫu PS03 V5/2026 của Prudential tách thông tin người thụ hưởng, quan hệ với người được bảo hiểm, thứ tự và tỷ lệ; mẫu cũng nêu hồ sơ nhân thân kèm theo khi điều chỉnh, cùng điều kiện xác nhận hiệu lực. Đây là minh họa thực tế của một doanh nghiệp, không phải quy tắc chung cho mọi sản phẩm. [Prudential: Phiếu yêu cầu điều chỉnh/bổ sung người thụ hưởng](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/pyc-dieu-chinh-bo-sung-nguoi-thu-huong.pdf).

Ví dụ giả định của bài:

| Phiên bản | Quyền lợi | Người được bảo hiểm | Người thụ hưởng | Tỷ lệ | Khoảng hiệu lực |
|---|---|---|---|---:|---|
| B1 | Tử vong | Lan, `SYN-P02` | An, `SYN-P03` | 60% | Trước 01/07/2026 |
| B1 | Tử vong | Lan, `SYN-P02` | Hà, `SYN-P04` | 40% | Trước 01/07/2026 |
| B2 | Tử vong | Lan, `SYN-P02` | An, `SYN-P03` | 50% | Từ 01/07/2026 |
| B2 | Tử vong | Lan, `SYN-P02` | Hà, `SYN-P04` | 50% | Từ 01/07/2026 |

Tổng tỷ lệ của **mỗi tập chỉ định đồng thời cùng phạm vi** trong giả định này là 100%. Không cộng tỷ lệ của B1 với B2 rồi báo lỗi 200%, cũng không cộng tỷ lệ của hai người được bảo hiểm khác nhau. Nếu sản phẩm có thứ tự ưu tiên hay người thụ hưởng dự phòng, phải chốt riêng cách kích hoạt từng nhóm; đừng tự dùng phép chia đều để xử lý dữ liệu thiếu.

### 6.3. Hồ sơ đại diện cần cụ thể hóa quyền

Với giấy ủy quyền hoặc căn cứ đại diện, BA cần mô tả kết quả kiểm tra chứ không chỉ trường “có giấy ủy quyền: Có/Không”. Ví dụ:

```text
Người đại diện: SYN-P05
Đại diện cho: SYN-P02
Phạm vi: nộp tài liệu bổ sung và nhận thông báo tình trạng hồ sơ SYN-C11
Không gồm: thay người thụ hưởng, nhận tiền vào tài khoản của SYN-P05
Hiệu lực: khoảng thời gian đã được xác nhận theo hồ sơ
Căn cứ: SYN-E-AUTH-01, trạng thái kiểm tra đã đạt cho phạm vi trên
```

Nếu tài liệu mới mở rộng phạm vi, phải ghi nhận phiên bản và kiểm tra lại. Không sửa nội dung phạm vi cũ mà xóa mất căn cứ vì sao một giao dịch trước đó được cho phép hoặc bị từ chối.

## 7. Mô hình dữ liệu nghiệp vụ tối thiểu

Sơ đồ dưới đây nhằm thể hiện sự tách biệt khái niệm, không bắt buộc triển khai theo đúng số lượng bảng.

```mermaid
erDiagram
    PARTY ||--o{ IDENTITY_EVIDENCE : has
    PARTY ||--o{ CONTACT_LINK : uses
    CONTACT_POINT ||--o{ CONTACT_LINK : linked_by
    PARTY ||--o{ PARTY_ROLE : holds
    APPLICATION ||--o{ PARTY_ROLE : proposes
    POLICY_VERSION ||--o{ PARTY_ROLE : confirms
    PARTY ||--o{ PARTY_RELATIONSHIP : participates
    PARTY_ROLE ||--o{ BENEFICIARY_ALLOCATION : scoped_to
    PARTY ||--o{ AUTHORITY : represents
    POLICY_VERSION ||--o{ CLAIM_CONTEXT : governs
    CLAIM_CONTEXT ||--o{ EVIDENCE_SUBMISSION : receives
```

`PARTY_RELATIONSHIP` cần xác định hai đầu của quan hệ, dù sơ đồ chỉ dùng một đường minh họa. `AUTHORITY` cần có người đại diện và người được đại diện. Các tên tiếng Anh trong sơ đồ là nhãn minh họa, không phải hệ thống thật.

### 7.1. Từ điển dữ liệu gợi ý

| Thực thể/nhóm | Thuộc tính nghiệp vụ tiêu biểu | Điều kiện nhất quán quan trọng |
|---|---|---|
| Chủ thể | Mã nội bộ, loại cá nhân/tổ chức, trạng thái | Không đổi mã vì thay một điểm liên hệ |
| Bằng chứng định danh | Chủ thể, loại, tham chiếu tài liệu, giá trị được bảo vệ, trạng thái kiểm tra | Có thể truy vết nguồn và thời điểm kiểm tra |
| Liên kết điểm liên hệ | Chủ thể, điểm liên hệ, người nhận, mục đích, ưu tiên, hiệu lực | Không có hai điểm “chính” cùng phạm vi nếu quy tắc không cho phép |
| Vai trò | Chủ thể, loại vai trò, phạm vi hồ sơ/hợp đồng/quyền lợi, hiệu lực | Tách vai trò đề nghị với vai trò đã được chấp thuận |
| Quan hệ | Chủ thể nguồn, chủ thể đích, loại, căn cứ, trạng thái | Không chỉ ghi “vợ/chồng/con” mà thiếu đối tượng tham chiếu |
| Phân bổ thụ hưởng | Vai trò thụ hưởng, quyền lợi, nhóm, tỷ lệ/thứ tự, phiên bản | Kiểm tra tổng trên đúng nhóm, đúng khoảng hiệu lực |
| Đại diện | Hai chủ thể, giao dịch được phép, thời hạn, hạn chế, căn cứ | Có quyền gửi tài liệu không đồng nghĩa có quyền nhận tiền |
| Thay đổi | Đối tượng, giá trị trước/sau, yêu cầu, quyết định, hiệu lực, lý do | Không đồng nhất ngày yêu cầu với ngày bắt đầu áp dụng |
| Bản chụp hồ sơ | Phiên bản biểu mẫu, dữ liệu đã khai/ký, tài liệu gắn kèm | Phân biệt bản gốc giao kết với dữ liệu hiện tại đã đính chính |

Tài liệu định danh và nội dung nhạy cảm nên được tham chiếu qua cơ chế được kiểm soát. Không sao chép toàn bộ ảnh giấy tờ vào mọi thực thể nghiệp vụ, bảng báo cáo hay nhật ký lỗi.

### 7.2. Dữ liệu thiếu phải có ý nghĩa

Các giá trị “chưa khai”, “chưa được yêu cầu”, “đang chờ kiểm chứng”, “không áp dụng” và “không xác định được” dẫn tới hành vi khác nhau. Không biểu diễn tất cả bằng chuỗi rỗng rồi tự suy luận sau.

Ví dụ, hồ sơ tham gia chưa tới bước chỉ định người thụ hưởng khác với một sản phẩm không áp dụng trường chỉ định cho quyền lợi đang xét. Ngày kết thúc ủy quyền chưa được kiểm tra cũng khác với một ủy quyền được chấp nhận không có ngày kết thúc theo hồ sơ và quy trình áp dụng. Hệ thống phải thể hiện đúng trạng thái, không tự biến dữ liệu chưa biết thành quyền vô thời hạn.

## 8. Trình tự kiểm tra và quản lý thời gian

### 8.1. Luồng từ hồ sơ tham gia đến vai trò được xác nhận

```mermaid
flowchart TD
    A[Tiếp nhận bản khai và phạm vi yêu cầu] --> B[Nhận diện các chủ thể và vai trò đề nghị]
    B --> C[Kiểm tra định danh và dấu hiệu trùng người]
    C --> D{Có mâu thuẫn quan trọng?}
    D -->|Có| E[Ghi vấn đề cụ thể và chuyển xử lý]
    D -->|Không| F[Kiểm tra quan hệ, đại diện và chấp thuận cần thiết]
    F --> G[Kiểm tra liên hệ theo người nhận và mục đích]
    G --> H{Đạt điều kiện của bước nghiệp vụ?}
    H -->|Chưa| I[Yêu cầu bổ sung đúng nội dung còn thiếu]
    I --> C
    H -->|Đạt| J[Ghi nhận quyết định và phiên bản được chấp thuận]
    J --> K[Lưu thời điểm hiệu lực và bằng chứng]
```

Đạt kiểm tra định danh không có nghĩa đã được nhận bảo hiểm. Kết quả thẩm định, điều kiện sản phẩm và quyết định phát hành là các quyết định nghiệp vụ khác. Bài này chỉ xác định đầu vào về chủ thể đủ tin cậy đến đâu và còn vướng điều kiện nào.

### 8.2. Bốn mốc không được nhập làm một

1. **Thời điểm phát sinh thông tin hoặc sự kiện:** ngày sự kiện bảo hiểm xảy ra; ngày thực tế đổi nơi liên hệ nếu đã xác định được.
2. **Thời điểm tiếp nhận yêu cầu:** ngày doanh nghiệp nhận thông báo hoặc tài liệu.
3. **Thời điểm quyết định/ghi nhận:** ngày yêu cầu được chấp thuận, từ chối hoặc hoàn tất kiểm tra.
4. **Thời điểm bắt đầu có hiệu lực:** mốc áp dụng được xác định theo hợp đồng và quy định của giao dịch.

Có trường hợp các mốc trùng nhau, nhưng không nên mặc định như vậy. Một thay đổi tiếp nhận hôm nay có thể chỉ có hiệu lực từ tháng sau. Một tài liệu đến sau sự kiện có thể chứng minh một tình trạng đã tồn tại trước đó; việc đó cần được xử lý như bổ sung bằng chứng, không tự coi là tạo mới quyền lợi hồi tố.

### 8.3. Chọn đúng phiên bản, không lấy dữ liệu mới nhất cho mọi mục đích

Khi xét một yêu cầu chi trả:

- Dùng phiên bản hợp đồng có hiệu lực tại ngày sự kiện để xác định phạm vi bảo hiểm, người/đối tượng được bảo hiểm, khấu trừ, giới hạn và các điều kiện liên quan.
- Xác định người có quyền đối với khoản chi trả theo quyền lợi và căn cứ áp dụng; nếu có tranh chấp hoặc tình huống đặc biệt, chuyển thẩm quyền xử lý thay vì tự chọn người đang có nhãn “thụ hưởng” mới nhất.
- Kiểm tra thẩm quyền người đang làm giao dịch và thông tin nhận tiền tại thời điểm thực hiện giao dịch phù hợp với quy trình. Không dùng tài khoản đã ngừng dùng chỉ vì nó tồn tại ở ngày sự kiện.
- Giữ đủ lịch sử để giải thích cả quyền lợi tại ngày sự kiện và cách xác minh người nhận tiền ở ngày chi trả.

**Phiên bản quyền lợi** và **thông tin vận hành hiện tại** là hai nguồn có thể cần đồng thời, nhưng dùng cho hai quyết định khác nhau. Không đóng băng toàn bộ điểm liên hệ quá khứ khi gửi thông báo mới, cũng không dùng điểm liên hệ mới để viết lại người được bảo hiểm của một sự kiện cũ.

## 9. Ví dụ hoàn chỉnh: một hồ sơ, nhiều vai trò và hai mốc hiệu lực

### 9.1. Dữ kiện chung

Doanh nghiệp giả định phát hành hợp đồng `SYN-H07`. Đây là bài toán học tập, không phải sản phẩm của một doanh nghiệp thật. Tất cả số tiền sau đây tính bằng **triệu đồng**.

| Chủ thể | Mã | Vai trò hoặc quan hệ đã ghi nhận |
|---|---|---|
| Minh | `SYN-P01` | Bên mua và người nộp phí của `SYN-H07` |
| Lan | `SYN-P02` | Người được bảo hiểm; là vợ của Minh theo hồ sơ đã đối chiếu |
| An | `SYN-P03` | Người thụ hưởng quyền lợi tử vong theo B1, không phải người nhận mọi quyền lợi |
| Hà | `SYN-P04` | Người thụ hưởng quyền lợi tử vong theo B1 |
| Nguyên | `SYN-P05` | Người hỗ trợ Lan nộp tài liệu và nhận thông báo tình trạng hồ sơ, trong phạm vi đã được xác nhận |

Giả định mọi chủ thể trong tình huống đều là người trưởng thành. Hai người thụ hưởng không có quyền tự sửa hợp đồng. Nguyên không được ủy quyền thay người thụ hưởng hoặc nhận tiền vào tài khoản của mình.

Thông tin liên hệ:

- Minh và Lan cùng khai điểm liên hệ gia đình `SYN-C-FAMILY`. Hệ thống ghi rõ là điểm dùng chung, không gộp hai người.
- Lan có điểm liên hệ riêng `SYN-C-LAN-OLD`, sau đó đề nghị thay bằng `SYN-C-LAN-NEW`.
- Điểm `SYN-C-NGUYEN` chỉ dùng cho thông báo tình trạng hồ sơ trong phạm vi hỗ trợ được chấp nhận. Không mặc định gửi toàn bộ tài liệu sức khỏe qua điểm này.

### 9.2. Các phiên bản và quy tắc tính giả định

| Thành phần | V1, áp dụng trước 01/07/2026 | V2, áp dụng từ 01/07/2026 |
|---|---|---|
| Người được bảo hiểm | Lan, `SYN-P02` | Vẫn Lan, cùng mã chủ thể |
| Quyền lợi điều trị đang xét | Chi phí hợp lệ theo hồ sơ | Cùng loại quyền lợi nhưng hạn mức được điều chỉnh |
| Hạn mức năm của quyền lợi cho Lan | 40 | 60 |
| Khấu trừ mỗi yêu cầu độc lập đủ điều kiện | 3 | 2 |
| Phân bổ thụ hưởng tử vong | An 60%, Hà 40% theo B1 | An 50%, Hà 50% theo B2 |

Quy tắc tính của bài: chi phí được chấp nhận đã loại các khoản không thuộc phạm vi; sau đó trừ khấu trừ theo từng yêu cầu độc lập, chặn dưới ở 0, rồi giới hạn theo số còn khả dụng của **cùng mã hạn mức năm**. Không có đồng chi trả, giới hạn phụ hoặc nguồn chi trả khác trong bài. Thứ tự phân bổ là thứ tự phê duyệt có ghi nhận giữ chỗ; không tự suy ra từ ngày sự kiện.

Điều chỉnh V2/B2 được tiếp nhận ngày 20/06, được chấp thuận ngày 27/06, và được xác nhận hiệu lực từ 01/07. Bản yêu cầu chưa được chấp thuận không thay thế V1/B1. Các hồ sơ trong ví dụ đều liên quan tới cùng năm bảo hiểm, cùng mã hạn mức `SYN-LIM-H07-LAN-Y1`; không có chuyển năm.

### 9.3. Dòng thời gian và quyết định

| Ngày | Dữ kiện | Quyết định cần ghi nhận |
|---|---|---|
| 10/06/2026 | Phát hiện bản khai ghi tên Lan thiếu dấu; đối chiếu xác nhận vẫn là `SYN-P02` | Lưu đính chính và căn cứ, không tạo người được bảo hiểm mới; giữ bản khai gốc |
| 18/06/2026 | Sự kiện điều trị của Lan, sinh yêu cầu `SYN-C11` | Dùng V1 để xác định điều kiện và tính quyền lợi |
| 20/06/2026 | Tiếp nhận đề nghị V2/B2 | Ghi trạng thái đang xử lý; chưa áp dụng vào `SYN-C11` |
| 22/06/2026 | Chấp thuận thay điểm liên hệ của Lan sang `SYN-C-LAN-NEW`, có hiệu lực cùng ngày | Dùng liên hệ mới cho thông báo được phép; không đổi quyền lợi hoặc người được bảo hiểm |
| 24/06/2026 | Sự kiện điều trị độc lập thứ hai, sinh `SYN-C12` | Vẫn dùng V1; đây là yêu cầu độc lập, không phải bổ sung của `SYN-C11` |
| 25/06/2026 | Nguyên nộp bổ sung chứng từ của `SYN-C11` và gửi lại cùng bản ở kênh khác | Một lần là bổ sung; bản gửi lại được liên kết là bản trùng, không tạo thêm quyền lợi |
| 27/06/2026 | Chấp thuận V2/B2, hiệu lực từ 01/07 | Lưu ngày quyết định và ngày hiệu lực riêng |
| 02/07/2026 | Xử lý chi trả `SYN-C11`, rồi `SYN-C12` | Ngày xử lý sau 01/07 không biến sự kiện tháng 6 thành sự kiện theo V2 |

Trước khi xét hai hồ sơ này, sổ hạn mức có **12 đã chi trả**, không có khoản giữ chỗ nào khác. Chi phí hợp lệ của `SYN-C11` sau khi kiểm tra tài liệu là **21**. Chi phí hợp lệ của `SYN-C12` là **16**. Cả hai yêu cầu đã được xác nhận khác sự kiện, không trùng chi phí với khoản đã trả 12.

### 9.4. Không nhầm người nhận tiền

Theo điều khoản giả định, quyền lợi điều trị của hai yêu cầu trên được chi cho Lan sau khi kiểm tra đúng tư cách và hướng dẫn thanh toán hợp lệ. Danh sách An/Hà chỉ áp dụng cho quyền lợi tử vong đã nêu, nên không được dùng để chia khoản điều trị này.

Nguyên nộp hồ sơ thay không làm phát sinh quyền nhận tiền. Minh là bên mua và người đóng phí cũng không tự động thay Lan làm người nhận khoản điều trị. Nếu có đề nghị thanh toán vào tài khoản khác, đó là yêu cầu cần kiểm tra căn cứ và thẩm quyền riêng; không được duyệt chỉ vì chủ tài khoản có cùng địa chỉ hoặc cùng họ.

### 9.5. Tính đúng phần còn lại của hạn mức dùng chung

Theo V1:

```text
Hạn mức năm                         = 40
Đã chi trả trước hai yêu cầu        = 12
Khả dụng ban đầu                    = 40 - 12 = 28

SYN-C11 sau khấu trừ                = max(0, 21 - 3) = 18
Phê duyệt và giữ chỗ cho SYN-C11     = min(18, 28) = 18
Còn khả dụng sau giữ chỗ            = 28 - 18 = 10

SYN-C12 sau khấu trừ                = max(0, 16 - 3) = 13
Phê duyệt theo số còn khả dụng      = min(13, 10) = 10
Tổng cuối cùng đã chi trả           = 12 + 18 + 10 = 40
Số còn lại                         = 0
```

Khi 18 chuyển từ “giữ chỗ” sang “đã chi trả”, phải đồng thời giải phóng khoản giữ chỗ tương ứng. Không trừ 18 hai lần. Nếu quyết định thay đổi, cần cập nhật hoặc hoàn trả đúng khoản giữ chỗ có liên kết, không tự cộng lại hạn mức bằng thao tác không truy vết.

Nếu hai hồ sơ được xét đồng thời, không để cả hai cùng đọc 28 rồi cùng phê duyệt 18 và 13; tổng cuối sẽ thành 43, vượt hạn mức 3. Yêu cầu nghiệp vụ là kiểm tra và ghi nhận phân bổ nhất quán trên cùng mã hạn mức. Cách hiện thực kỹ thuật phải bảo đảm một quyết định không bỏ qua phân bổ đã được chấp nhận của quyết định kia.

Việc Minh và Lan dùng chung điểm liên hệ không quyết định hạn mức. Ở đây hạn mức dùng chung vì **hai yêu cầu cùng người được bảo hiểm, cùng quyền lợi, cùng năm và cùng mã hạn mức theo sản phẩm giả định**. Với hạn mức gia đình hoặc nhóm, khóa phạm vi sẽ khác. Không tự gom tất cả hợp đồng của một người, hay mọi người cùng số điện thoại, vào một quỹ chung.

### 9.6. Bổ sung, trùng lặp và yêu cầu mới

| Đầu vào | Phân loại đúng trong tình huống | Tác động hạn mức |
|---|---|---|
| Tài liệu còn thiếu của `SYN-C11`, có tham chiếu hồ sơ và sự kiện | Bổ sung của yêu cầu hiện có | Có thể thay đổi căn cứ xét, không tự thêm khoản chi độc lập |
| Cùng tài liệu đó gửi lại qua kênh khác | Bản gửi trùng liên kết với lần nộp trước | Không thêm giữ chỗ hoặc chi trả |
| Sự kiện 24/06 đã xác nhận độc lập | Yêu cầu mới `SYN-C12` | Xét riêng khấu trừ và cùng kiểm tra mã hạn mức năm |
| Tên Lan được đính chính thiếu dấu | Cập nhật định danh cùng chủ thể, có lịch sử | Không đặt lại số đã chi trả về 0 |
| Đề nghị tăng hạn mức từ 01/07 | Thay đổi hợp đồng tương lai đã được xác nhận | Không tăng hạn mức cho hai sự kiện tháng 6 |

Bản tài liệu khác mã băm chưa chắc là nội dung mới: cùng hóa đơn có thể được chụp lại. Ngược lại, tài liệu có phần thông tin giống nhau chưa chắc là yêu cầu trùng. Cần đối chiếu sự kiện, người được bảo hiểm, quyền lợi, chứng từ/chi phí và kết quả đã xử lý. Tín hiệu trùng phải có đường xử lý ngoại lệ; không tự kết luận gian lận chỉ từ một thuộc tính trùng.

### 9.7. Sản phẩm đầu ra và điều kiện bàn giao

Bản tổng hợp dưới đây là đầu ra hoàn chỉnh của bước đối chiếu chủ thể, vai trò và phân bổ trong ví dụ. Đây là **ảnh chụp ngay sau phê duyệt và giữ chỗ ngày 02/07, trước khi chuyển tiền**; không phải kết luận rằng hai lệnh thanh toán đã thành công.

| Thành phần bản bàn giao `SYN-HANDOFF-H07-01` | Giá trị và kết quả đã xác định |
|---|---|
| Phạm vi | `SYN-H07`, Lan `SYN-P02`, quyền lợi điều trị, năm Y1 |
| Bên mua và người được bảo hiểm | Minh `SYN-P01` là bên mua/người đóng phí; Lan là người được bảo hiểm; giữ hai chủ thể dù dùng chung `SYN-C-FAMILY` |
| Định danh | Đính chính tên ngày 10/06 giữ cùng `SYN-P02` và bản khai gốc; không tạo mã mới hay xóa lịch sử đã trả 12 |
| Phiên bản xét quyền lợi | `SYN-C11`: sự kiện 18/06, V1; `SYN-C12`: sự kiện 24/06, V1. V2/B2 được chấp thuận nhưng chỉ hiệu lực từ 01/07 |
| Căn cứ người có quyền | Điều khoản giả định chỉ định Lan nhận quyền lợi điều trị; An/Hà chỉ thuộc phạm vi tử vong; không dùng B1/B2 để chia khoản điều trị |
| Người hỗ trợ | Nguyên được nộp bổ sung và nhận thông báo tình trạng; không có quyền đổi người thụ hưởng hoặc nhận tiền thay theo phạm vi đã xác nhận |
| Điểm liên hệ sử dụng | `SYN-C-LAN-NEW` cho thông báo được phép từ 22/06; `SYN-C-NGUYEN` chỉ nhận tình trạng trong phạm vi hỗ trợ, không kèm toàn bộ tài liệu sức khỏe |
| Tài liệu | Lần nộp 25/06 gắn vào `SYN-C11`; bản gửi lại qua kênh khác liên kết bản nộp trước, không tạo yêu cầu hoặc phân bổ mới |
| Sổ hạn mức sau hai quyết định | `SYN-LIM-H07-LAN-Y1`: trần V1 = 40; đã trả = 12; giữ chỗ C11 = 18; giữ chỗ C12 = 10; khả dụng = 0 |
| Bước tiếp theo và bên nhận bàn giao | Bộ phận có thẩm quyền kiểm tra hướng dẫn thanh toán cho Lan và phê duyệt lệnh chi theo quy trình; hai khoản 18/10 chưa được diễn giải là tiền đã nhận |
| Điều kiện hoàn tất | Chỉ khi từng khoản thanh toán thành công mới chuyển đúng khoản giữ chỗ sang đã trả. Sau cả hai khoản: đã trả 40, giữ chỗ 0, khả dụng 0; thất bại/chưa rõ kết quả phải được đối soát trước khi thử lại |

Ba quyết định thiết kế giải thích vì sao đầu ra này không chỉ là danh sách người:

1. **Tách chủ thể ổn định khỏi liên hệ và bằng chứng.** Đính chính tên hay đổi liên hệ vẫn giữ liên kết chi trả với Lan, tránh cấp lại hạn mức do tạo người mới. Điểm dùng chung được thể hiện nhưng không biến hai người thành một.
2. **Tách vai trò, quyền giao dịch và người có quyền nhận từng khoản.** Phạm vi hỗ trợ của Nguyên được dùng để tiếp nhận tài liệu, không dùng để phê duyệt tài khoản nhận tiền. Việc giữ lại hành vi nộp hợp lệ trong khi chặn hành vi ngoài quyền tránh buộc khách hàng làm lại toàn bộ hồ sơ.
3. **Tách phiên bản quyền lợi quá khứ khỏi dữ liệu vận hành hiện tại.** V1 giải thích hạn mức/khấu trừ cho sự kiện tháng 6; liên hệ mới dùng cho thông báo hiện tại theo phạm vi được duyệt. Cùng mã hạn mức và khoản giữ chỗ gắn từng yêu cầu giúp kiểm tra đồng thời, không chi trùng hoặc trừ hai lần.

**Nhánh ngoại lệ:** nếu hướng dẫn thanh toán chưa đủ căn cứ, giữ trạng thái chờ kiểm tra của lệnh chi; không đổi người có quyền sang Nguyên, không ghi “đã trả”, cũng không tự giải phóng khoản giữ chỗ để hồ sơ khác dùng. Việc giữ, hết hạn hoặc giải phóng phải theo quyết định có căn cứ và dấu vết của quy trình giả định. Nếu mới phát hiện mâu thuẫn định danh chưa giải quyết, tạm dừng quyết định phụ thuộc, chuyển đơn vị kiểm chứng và giữ liên kết hồ sơ/sổ hạn mức; không sửa tên thành người khác để tiếp tục thanh toán. Nếu kết quả thanh toán chưa rõ, đối soát cùng tham chiếu giao dịch trước khi gửi lại để tránh hai lần chuyển tiền.

## 10. Quy tắc nghiệp vụ và tiêu chí kiểm thử mẫu

Các quy tắc sau áp dụng cho mô hình giả định của bài, cần được hiệu chỉnh trước khi sử dụng ở hệ thống thật.

| Mã | Quy tắc | Kết quả cần quan sát |
|---|---|---|
| ID-01 | Không gộp chủ thể chỉ vì trùng tên hoặc điểm liên hệ | Tồn tại hai người riêng và một vấn đề rà soát nếu cần |
| ID-02 | Đính chính định danh phải có căn cứ và lịch sử | Giữ được bản khai gốc, bản đính chính và người thực hiện |
| ROLE-01 | Vai trò đề nghị chưa được chấp thuận không thay vai trò hiệu lực | Truy vấn quyền lợi quá khứ vẫn trả về phạm vi đúng |
| REL-01 | Quan hệ gia đình không tự tạo thẩm quyền giao dịch | Yêu cầu thay/nhận tiền được kiểm tra riêng |
| CON-01 | Đổi liên hệ không thay người được bảo hiểm hay người thụ hưởng | Chỉ phạm vi liên hệ đã chấp thuận được cập nhật |
| BEN-01 | Tổng tỷ lệ được kiểm tra theo cùng quyền lợi, nhóm, phiên bản và thời gian | B1 và B2 không bị cộng chồng |
| AUTH-01 | Đại diện chỉ thao tác trong phạm vi được xác nhận | Nộp bổ sung được phép, nhận tiền ngoài phạm vi bị chuyển xử lý |
| TIME-01 | Phiên bản hợp đồng được chọn theo ngày sự kiện trong bài | Hai yêu cầu tháng 6 dùng V1 dù xét vào tháng 7 |
| DOC-01 | Tài liệu bổ sung hoặc bản gửi lại không tạo yêu cầu chi trả độc lập | Một yêu cầu giữ một lịch sử xử lý, không thêm khoản trừ hạn mức |
| LIM-01 | Phân bổ cùng mã hạn mức phải tính cả khoản giữ chỗ còn hiệu lực | Tổng đã trả và giữ chỗ không vượt 40 trong ví dụ |

### 10.1. Tiêu chí chấp nhận có dữ kiện và kết quả

**Ca 1: hai người dùng chung điểm liên hệ**

- Cho trước Minh và Lan có hai mã chủ thể, cùng dùng `SYN-C-FAMILY`.
- Khi tiếp nhận hồ sơ của Lan, hệ thống giữ hai chủ thể và liên kết dùng chung.
- Không tự chuyển Lan thành cùng người với Minh; không thay vai trò bên mua.
- Nếu cần rà soát, thông báo phải nói rõ thuộc tính trùng, không gán nhãn gian lận.

**Ca 2: người hỗ trợ yêu cầu nhận tiền**

- Cho trước Nguyên chỉ có phạm vi nộp bổ sung và nhận thông báo tình trạng `SYN-C11`.
- Khi Nguyên chỉ định tài khoản của mình làm nơi nhận khoản điều trị, hệ thống không duyệt dựa trên quyền nộp hồ sơ.
- Kết quả ghi rõ cần kiểm tra căn cứ nhận tiền; việc tiếp nhận tài liệu hợp lệ không bị xóa.

**Ca 3: áp dụng phiên bản quá mới**

- Cho trước sự kiện 18/06, V2 hiệu lực 01/07, ngày xét 02/07.
- Khi tính `SYN-C11`, hệ thống dùng V1: khấu trừ 3, hạn mức 40 trước các phân bổ.
- Nhật ký quyết định thể hiện V1 và mã hạn mức; không dùng khấu trừ 2 chỉ vì giao diện đang hiển thị V2.

**Ca 4: gửi lại sau khi đã giữ chỗ**

- Cho trước `SYN-C11` đã giữ chỗ 18; bản chứng từ được gửi lại có tham chiếu cùng hồ sơ.
- Khi nhận bản gửi lại, hệ thống gắn lần nộp và kết quả đối chiếu vào `SYN-C11`.
- Không sinh thêm giữ chỗ 18. Khi thanh toán thành công, chỉ có một chuyển đổi từ giữ chỗ sang đã trả.

**Ca 5: đính chính tên sau khi đã có chi trả**

- Cho trước Lan có số đã trả 12 và giấy tờ mới xác nhận cùng người.
- Khi tên được đính chính theo quyết định hợp lệ, mã chủ thể và lịch sử liên kết vẫn được giữ.
- Hai hồ sơ tiếp theo vẫn nhìn thấy 12 đã sử dụng, không nhận hạn mức năm mới.

## 11. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Một cột “khách hàng” cho cả bên mua và người được bảo hiểm | Gửi thông tin, tính tuổi hoặc xử lý quyền lợi nhầm người | Tách vai trò và phạm vi hợp đồng/quyền lợi |
| Điện thoại là khóa duy nhất của người | Gộp gia đình hoặc làm mất hồ sơ khi đổi số | Mã chủ thể ổn định, điểm liên hệ có liên kết và lịch sử |
| Bất kỳ chữ ký nào trên biểu mẫu đều được coi là đủ | Người nộp tài liệu ký thay giao dịch ngoài quyền | Xác định ai phải xác nhận cho hành vi nào và căn cứ đã kiểm tra |
| “Đã KYC” là đủ cho mọi giao dịch | Bỏ qua đại diện, chỉ định, quyền nhận tiền | Tách định danh, xác thực giao dịch và thẩm quyền |
| Cập nhật người thụ hưởng ngay khi nhận yêu cầu | Áp dụng danh sách chưa được chấp thuận | Giữ trạng thái yêu cầu và phiên bản hiệu lực riêng |
| Tổng tỷ lệ tính trên toàn bộ lịch sử | Báo lỗi dù từng phiên bản hợp lệ | Kiểm tra đúng nhóm đồng thời, không cộng các giai đoạn |
| Bên mua đóng tiền nên nhận mọi khoản bảo hiểm | Chi sai đối tượng | Đọc người có quyền theo đúng loại quyền lợi và căn cứ nhận tiền |
| Sửa tên bằng cách tạo người mới | Tách lịch sử rủi ro và số đã chi trả | Kiểm chứng cùng người rồi đính chính có dấu vết |
| Mọi tài liệu gửi sau đều thành hồ sơ mới | Chi trả hoặc giữ chỗ trùng | Liên kết hồ sơ bổ sung, phiên bản tài liệu và kết quả đối chiếu |
| Dùng dữ liệu hiện tại xét mọi sự kiện quá khứ | Tính sai hạn mức, khấu trừ và phạm vi | Chọn phiên bản hiệu lực tại ngày sự kiện, tách kiểm tra vận hành hiện tại |
| Tất cả người cùng địa chỉ dùng chung hạn mức | Khấu trừ hoặc giới hạn sai | Xác định phạm vi hạn mức theo sản phẩm, không theo điểm liên hệ |

### 11.1. Bảo vệ dữ liệu trong tài liệu và vận hành

Không cần đưa toàn bộ ảnh định danh, bệnh án hay tài khoản vào một bản mô tả yêu cầu để giải thích quy tắc. Với tài liệu phân tích, dùng mã thay thế và chỉ nêu thuộc tính cần cho quyết định. Các biện pháp thiết kế cần thảo luận gồm:

- Người dùng nào được xem dữ liệu đầy đủ, dữ liệu đã che và tài liệu nguồn?
- Quyền xem hồ sơ tham gia có bao gồm quyền xem tài liệu sức khỏe hoặc hồ sơ thanh toán không?
- Nhật ký ghi mã chủ thể, loại thay đổi và tham chiếu bằng chứng thay vì sao chép toàn bộ giá trị nhạy cảm được không?
- Việc xuất báo cáo có loại bỏ trường không cần thiết và ngăn chuyển tài liệu sang người không được phép không?
- Khi điểm liên hệ dùng chung hoặc người nhận là người hỗ trợ, nội dung thông báo nào được phép gửi?
- Hồ sơ hết thời hạn sử dụng được xử lý theo chính sách lưu giữ đã được phê duyệt như thế nào?

Đây là câu hỏi thiết kế cần chốt với đơn vị có trách nhiệm, không phải một thời hạn lưu trữ hay cơ chế đồng ý áp dụng chung. Việc xóa hoặc sửa thông tin hiện tại cũng không được âm thầm làm mất hồ sơ cần giữ để giải thích quyết định trước đây; phải xử lý theo căn cứ và chính sách phù hợp.

## 12. Bài thực hành

Tự làm trước khi mở phần gợi ý. Mỗi bài độc lập, không cộng số tiền giữa các bài.

### Bài 1. Phân vai và phát hiện suy diễn

Hồ sơ tổng hợp `SYN-A21` ghi: tổ chức `SYN-ORG21` là bên mua, Chi là nhân viên được bảo hiểm, Dũng là đầu mối nhân sự gửi hồ sơ. Tổ chức chuyển phí. Chi chỉ định Mai cho quyền lợi tử vong theo điều kiện của hợp đồng giả định. Mai và Chi dùng chung địa chỉ liên lạc. Dũng yêu cầu gửi toàn bộ tài liệu điều trị của Chi qua điểm liên hệ nhân sự.

Yêu cầu:

1. Lập danh sách chủ thể và vai trò, không gộp người với tổ chức.
2. Chỉ ra ba kết luận không thể rút ra từ dữ kiện đã có.
3. Liệt kê thông tin cần kiểm tra trước khi đáp ứng yêu cầu của Dũng.

### Bài 2. Sửa định danh hay đổi người?

Một hồ sơ có tên `Lan`, mã `SYN-P02`, đã sử dụng 12 của hạn mức năm. Khách hàng nộp giấy tờ mới và yêu cầu sửa tên. Nguồn cũ ghi ngày sinh khác với giấy tờ mới; chưa có kết quả kiểm chứng liên kết hai bộ giấy tờ. Nhân viên đề xuất tạo `SYN-P22`, sao chép hợp đồng sang đó và cho hưởng toàn bộ hạn mức chưa sử dụng là 40.

Yêu cầu:

1. Nêu vì sao đề xuất chưa đủ căn cứ.
2. Đề xuất trạng thái và bước xử lý phù hợp.
3. Nếu sau đó xác nhận cùng người, mô tả dữ liệu phải được giữ nguyên hoặc ghi lịch sử. Nếu xác nhận khác người, có được tự chuyển vai trò hợp đồng không?

### Bài 3. Đúng người, đúng phiên bản, đúng số tiền

Bài độc lập, dùng dữ kiện sau:

- Người được bảo hiểm là Lan, bên mua là Minh; Nguyên chỉ được nộp bổ sung.
- V1 hiệu lực tại sự kiện 15/06/2026: hạn mức năm 30, khấu trừ 2 cho từng yêu cầu độc lập.
- V2 hiệu lực từ 01/07/2026: hạn mức 45, khấu trừ 1.
- Ngày xử lý là 03/07/2026. Đã chi trả 8, đang giữ chỗ 4 cho một yêu cầu độc lập khác cùng mã hạn mức.
- Chi phí hợp lệ của yêu cầu đang xét là 25, không trùng với hai khoản trên. Theo hợp đồng giả định, khoản điều trị chi cho Lan.
- Nguyên nộp cùng bản tài liệu qua hai kênh và xin nhận tiền vào tài khoản của mình. Chưa có căn cứ nhận tiền thay.

Yêu cầu: xác định phiên bản, người có quyền theo giả định, số khả dụng trước khi phân bổ, số tối đa có thể phê duyệt, và cách xử lý hai bản gửi.

### Bài 4. Lịch sử chỉ định và phạm vi liên hệ

Bài độc lập: quyền lợi tử vong giả định có số tiền đủ điều kiện chi là 200, không có giới hạn khác. B1 chỉ định An 70%, Hà 30%. Yêu cầu B2 đổi thành 50%/50% được tiếp nhận 20/08, chấp thuận 28/08 và xác nhận hiệu lực từ 01/09/2026. Sự kiện xảy ra 25/08. Quy tắc của bài yêu cầu xác định chỉ định có hiệu lực tại ngày sự kiện. Điểm liên hệ của bên mua thay đổi hợp lệ ngày 26/08, dùng nhận thông báo hợp đồng; không có quyền nhận tiền thay hai người thụ hưởng.

Ngày xét là 02/09. Hai kênh cùng gửi yêu cầu `SYN-BEN44` cho chính sự kiện trên; chưa có lệnh chi nào được thực hiện. Người nhận thông báo đề nghị nhận toàn bộ 200 vào tài khoản của mình, chưa cung cấp căn cứ nhận thay. Không có dữ kiện mới thay đổi người có quyền nhận tiền. Một biến thể kiểm thử riêng là sự kiện xảy ra đúng ngày 01/09; không cộng biến thể này thành yêu cầu thứ hai của bài.

Yêu cầu:

1. Chọn phiên bản chỉ định và tính phân bổ theo giả định.
2. Phân biệt việc chọn người có quyền với việc chọn điểm liên hệ cho thông báo mới.
3. Viết hai tiêu chí kiểm thử để tránh áp dụng B2 quá sớm hoặc chi tiền cho người chỉ nhận thông báo.
4. Thiết kế bảng quyết định tối thiểu bốn dòng: sự kiện 25/08, biến thể 01/09, bản gửi lại cùng sự kiện, và đề nghị nhận tiền ngoài phạm vi. Mỗi dòng nêu đầu vào, phiên bản/người có quyền, hành vi được phép, điều kiện còn thiếu. Hoàn thiện bản bàn giao ngắn nêu tham chiếu hồ sơ, kết quả phân bổ, vấn đề đang chờ, nơi xử lý tiếp và điều kiện đóng; không ghi “đã trả” khi mới tính xong.

## 13. Gợi ý đối chiếu

<details>
<summary>Bài 1: phân vai tổ chức và cá nhân</summary>

- `SYN-ORG21`: tổ chức, bên mua và chủ thể giao dịch thu phí trong dữ kiện. Chi: người được bảo hiểm. Dũng: đầu mối nhân sự/người gửi hồ sơ. Mai: người được chỉ định cho quyền lợi tử vong trong giả định.
- Không kết luận Dũng có quyền ký sửa hợp đồng; Mai có quyền nhận quyền lợi điều trị; hoặc Mai và Chi là cùng người vì chung địa chỉ. Không suy ra tổ chức được xem mọi dữ liệu sức khỏe chỉ vì đã đóng phí.
- Trước khi gửi tài liệu cần kiểm tra tư cách và phạm vi yêu cầu của Dũng, căn cứ cho việc cung cấp dữ liệu, loại nội dung được phép gửi, người nhận và điểm liên hệ đã được chấp thuận. Nếu thiếu căn cứ, chuyển xử lý đúng phần thiếu, không tự gửi toàn bộ tài liệu.

</details>

<details>
<summary>Bài 2: mâu thuẫn định danh chưa được giải quyết</summary>

- Tên gần giống và yêu cầu của người nộp chưa chứng minh hai bộ giấy tờ thuộc cùng người. Ngày sinh mâu thuẫn có thể ảnh hưởng điều kiện và quyết định hợp đồng. Tạo mã mới không giải quyết được mâu thuẫn mà còn có thể xóa dấu vết 12 đã sử dụng.
- Ghi `CONFLICT` hoặc trạng thái tương đương cho vấn đề định danh, lưu tham chiếu nguồn, yêu cầu kiểm chứng liên kết và chuyển người có thẩm quyền. Tạm dừng quyết định phụ thuộc vào mâu thuẫn, không tự hủy toàn bộ quyền lợi.
- Nếu xác nhận cùng người: giữ mã chủ thể, liên kết hợp đồng, lịch sử chi trả/hạn mức, bản khai gốc; thêm bằng chứng mới và bản đính chính có ngày/căn cứ. Nếu thực sự khác người: giữ hai chủ thể, điều tra sai gắn kết; không tự chuyển vai trò hoặc quyền lợi bằng thao tác sửa tên.

</details>

<details>
<summary>Bài 3: tính theo V1 và giữ chỗ còn hiệu lực</summary>

```text
Phiên bản theo ngày sự kiện           = V1
Khả dụng trước phân bổ               = 30 - 8 - 4 = 18
Chi phí sau khấu trừ                  = max(0, 25 - 2) = 23
Số tối đa có thể phê duyệt            = min(23, 18) = 18
Đã trả + giữ chỗ sau quyết định       = 8 + 4 + 18 = 30
```

Lan là người có quyền đối với khoản điều trị theo giả định đã cho; vẫn cần kiểm tra hướng dẫn nhận tiền hợp lệ trước thanh toán. Nguyên được nộp bổ sung, chưa có căn cứ nhận tiền thay. Hai bản gửi cần đối chiếu và liên kết với cùng yêu cầu, không thêm lần chi hoặc giữ chỗ. Không dùng V2 chỉ vì ngày xử lý đã qua 01/07. Khoản giữ chỗ 4 chỉ được loại khỏi số trừ nếu có quyết định giải phóng hợp lệ, không phải vì nó chưa thanh toán.

</details>

<details>
<summary>Bài 4: quyền tại ngày sự kiện, liên hệ cho giao dịch hiện tại</summary>

B1 có hiệu lực ngày 25/08 theo quy tắc của bài. Phân bổ An: `200 × 70% = 140`; Hà: `200 × 30% = 60`; tổng 200. Đây chỉ là phân bổ quyền lợi đủ điều kiện đã cho, chưa thay thế kiểm tra người nhận và chứng từ chi trả.

Điểm liên hệ mới có thể dùng cho thông báo mới trong đúng phạm vi được chấp thuận. Nó không đổi B1 thành B2 và không biến người nhận thông báo thành người có quyền nhận 200.

Hai tiêu chí mẫu:

1. **Given** sự kiện 25/08 và B2 hiệu lực 01/09; **When** xét ngày 02/09; **Then** kết quả vẫn tham chiếu B1 và phân bổ 140/60, không dùng 100/100.
2. **Given** một điểm liên hệ hợp lệ chỉ nhận thông báo; **When** người nhận qua điểm đó yêu cầu tiền chuyển cho mình; **Then** hệ thống yêu cầu kiểm tra căn cứ nhận tiền, không duyệt chỉ dựa trên việc đã nhận thông báo.

Một bảng quyết định đạt yêu cầu:

| Đầu vào | Phiên bản/người có quyền theo dữ kiện | Hành vi và điều kiện còn thiếu |
|---|---|---|
| Sự kiện 25/08, xét ngày 02/09 | B1; An 140, Hà 60 | Lưu phân bổ theo quyền; kiểm tra người nhận và hướng dẫn thanh toán hợp lệ trước khi chi |
| Biến thể độc lập sự kiện 01/09 | B2; An 100, Hà 100 | Áp dụng biên hiệu lực đã cho, không cộng kết quả biến thể vào sự kiện 25/08 |
| `SYN-BEN44` gửi lại qua kênh khác cho cùng sự kiện 25/08 | Vẫn một kết quả B1, không tạo thêm 140/60 | Đối chiếu và liên kết lần nộp; không tạo lệnh chi thứ hai chỉ vì khác kênh |
| Người nhận thông báo xin nhận toàn bộ 200, chưa có căn cứ nhận thay | Không đổi người có quyền theo B1 | Ghi yêu cầu cần kiểm tra, không tự thanh toán cho người nhận thông báo; chuyển bộ phận có thẩm quyền |

Bản bàn giao mẫu: `SYN-BEN44`, sự kiện 25/08, B1, An 140/Hà 60, hai lần nộp cùng hồ sơ đã liên kết. **Trạng thái:** hoàn tất tính phân bổ, chưa chi; đề nghị nhận thay đang chờ căn cứ. **Bên nhận:** bộ phận kiểm tra tư cách/hướng dẫn thanh toán. **Điều kiện đóng:** có kết luận về đề nghị nhận thay, hướng dẫn thanh toán hợp lệ được phê duyệt và đối soát thành công từng khoản, không tạo lệnh trùng; nếu không đủ căn cứ nhận thay thì không dùng đề nghị đó làm nơi chi. Bảng tách ngày sự kiện, phạm vi liên hệ và lần nộp vì chúng tác động các quyết định khác nhau.

</details>

## 14. Câu hỏi tự kiểm tra

1. Tại sao một mã chủ thể nội bộ không nên thay đổi chỉ vì khách hàng đổi điện thoại?
2. Khi nào cùng tên và cùng địa chỉ vẫn cần giữ hai chủ thể?
3. “Đã kiểm chứng giấy tờ” khác gì “được phép thay người thụ hưởng”?
4. Vì sao phải gắn người thụ hưởng với quyền lợi và phiên bản thay vì chỉ với hợp đồng?
5. Tài liệu bổ sung đến sau sự kiện có luôn là thay đổi quyền lợi hồi tố không?
6. Điều gì cần giữ lại khi đính chính tên trên hồ sơ đã giao kết?
7. Tại sao không dùng người nộp hồ sơ để mặc định người nhận tiền?
8. Trong tình huống `SYN-H07`, vì sao hai yêu cầu dùng chung hạn mức nhưng Minh và Lan không bị gộp thành một người?

<details>
<summary>Đáp án ngắn</summary>

1. Điểm liên hệ thay đổi, còn chủ thể và lịch sử hợp đồng vẫn là một đối tượng cần truy vết ổn định.
2. Khi chưa có căn cứ xác nhận cùng người, hoặc bằng chứng cho thấy khác người; tên/địa chỉ chỉ là tín hiệu đối chiếu.
3. Một việc kiểm tra danh tính; việc kia cần vai trò, quyền thực hiện, chấp thuận và điều kiện của giao dịch cụ thể.
4. Vì mỗi quyền lợi và mỗi giai đoạn có thể có chỉ định khác nhau; danh sách mới không tự thay danh sách cũ cho sự kiện cũ.
5. Không. Nó có thể là bằng chứng mới cho tình trạng hoặc chi phí đã tồn tại; cần phân loại và thẩm định, không tự tạo quyền lợi mới.
6. Bản khai gốc, bản đính chính, căn cứ, thời điểm, người thực hiện và liên kết tới cùng chủ thể/hợp đồng/chi trả.
7. Người nộp chỉ thực hiện hành vi gửi; quyền nhận tiền cần căn cứ riêng.
8. Vì cùng `SYN-P02`, quyền lợi, năm và mã hạn mức theo sản phẩm; điểm liên hệ gia đình không xác định chủ thể hay khóa hạn mức.

</details>

## 15. Checklist áp dụng cho một hồ sơ cụ thể

- [ ] Đã liệt kê các chủ thể, không gộp cá nhân với tổ chức hoặc các người cùng điểm liên hệ.
- [ ] Đã tách bên mua, người được bảo hiểm, người thụ hưởng, người nộp, người đóng tiền và người nhận tiền.
- [ ] Mỗi vai trò có phạm vi hồ sơ/hợp đồng/quyền lợi và trạng thái chấp thuận rõ ràng.
- [ ] Quan hệ nêu đủ hai đầu, loại quan hệ, căn cứ và mục đích sử dụng.
- [ ] Tư cách đại diện có phạm vi giao dịch, thời hạn và hạn chế; không suy ra từ quan hệ thân nhân.
- [ ] Bằng chứng định danh có nguồn, kết quả kiểm tra và lịch sử; mâu thuẫn chưa bị che bằng giá trị mặc định.
- [ ] Điểm liên hệ có người nhận thực tế, mục đích và trạng thái; không bị dùng như quyền xem mọi dữ liệu.
- [ ] Thay đổi phân biệt ngày yêu cầu, ngày quyết định và ngày hiệu lực.
- [ ] Chỉ định thụ hưởng và tỷ lệ được kiểm tra trên đúng nhóm cùng hiệu lực, không cộng chồng lịch sử.
- [ ] Sự kiện quá khứ được đối chiếu phiên bản hợp đồng đúng ngày sự kiện.
- [ ] Hồ sơ bổ sung, bản gửi trùng và yêu cầu độc lập được phân loại bằng căn cứ, không chỉ theo tên file.
- [ ] Hạn mức gắn đúng người/nhóm, quyền lợi và kỳ; đã tính cả khoản giữ chỗ hợp lệ, không trừ hai lần.
- [ ] Dữ liệu phân tích và kiểm thử dùng mã tổng hợp; quyền truy cập và nội dung xuất được giới hạn theo mục đích.

**Điểm cần nhớ:** một hồ sơ bảo hiểm đáng tin cậy không chỉ có đủ ô nhập liệu. Nó phải giữ được liên kết giữa **đúng chủ thể, đúng vai trò, đúng căn cứ, đúng phạm vi và đúng thời điểm**, đồng thời không biến việc biết thông tin liên hệ hay có quan hệ thân nhân thành quyền sửa hợp đồng hoặc nhận tiền.

## 16. Tài liệu tham khảo và cách đọc

1. [Văn bản hợp nhất 31/VBHN-VPQH năm 2026: Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đối chiếu Điều 4 về các chủ thể, Điều 41 về chỉ định/thay đổi người thụ hưởng và Điều 42 về hợp đồng nhóm. Cần đọc cùng quy định áp dụng và hợp đồng đang phân tích, không dùng ví dụ giả định của bài làm điều khoản thực tế.
2. [Prudential Việt Nam: Phiếu yêu cầu điều chỉnh/bổ sung người thụ hưởng, PS03 V5/2026](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/pyc-dieu-chinh-bo-sung-nguoi-thu-huong.pdf). Dùng quan sát cách một biểu mẫu phân tách thông tin, quan hệ, tỷ lệ và bước xác nhận. Không sao chép yêu cầu của mẫu này sang mọi doanh nghiệp.
3. [NIST SP 800-63A-4: Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/). Tham khảo cách phân biệt các hoạt động kiểm chứng danh tính. Các trạng thái, mã quy tắc và sơ đồ trong bài là mô hình đề xuất riêng, không phải tuyên bố hệ thống đã tuân thủ chuẩn NIST.


# Đối chiếu tài liệu nhận diện với dữ liệu khách hàng đã có

> Một giấy tờ mới có thể thuộc về khách hàng cũ, nhưng việc trùng tên hoặc dùng chung số điện thoại chưa đủ chứng minh điều đó. Kết quả đối chiếu phải chỉ rõ đúng con người nào, đang giữ vai trò nào trong hồ sơ bảo hiểm, dữ kiện nào đã được xác minh và thay đổi nào còn cần một yêu cầu riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách người thực hiện giao dịch, chủ thể trên tài liệu nhận diện và các vai trò bên mua, người được bảo hiểm, người thụ hưởng.
- Lập bảng đối chiếu giữa tài liệu mới, dữ liệu trích xuất, thông tin khai báo và hồ sơ khách hàng hiện hữu mà không xóa mất giá trị gốc.
- Phân biệt khác biệt trình bày, thay đổi hợp lệ, mâu thuẫn trọng yếu và trường hợp chưa đủ bằng chứng.
- Xử lý giấy tờ mới thay giấy tờ cũ, nhiều ứng viên khách hàng, tài liệu bổ sung và tài liệu gửi trùng.
- Thiết kế đầu ra bàn giao đủ căn cứ cho tiếp nhận hồ sơ, thẩm định và cập nhật thông tin theo đúng thẩm quyền.
- Truy vết tác động của việc liên kết danh tính tới hợp đồng và hồ sơ quyền lợi, không làm thay đổi hồi tố phạm vi bảo hiểm hoặc tái tạo hạn mức.
- Viết tiêu chí nghiệm thu kiểm tra được cả nhánh thành công, thiếu thông tin, mâu thuẫn và cập nhật đồng thời.

## 1. Phạm vi: đối chiếu danh tính để nối đúng hồ sơ bảo hiểm

Trong một hồ sơ tham gia, khách hàng có thể đã tồn tại trong hệ thống vì đang có hợp đồng khác, từng là người thụ hưởng, từng nộp yêu cầu chưa phát hành hoặc đã giao dịch ở kênh khác. Hồ sơ mới có thể sử dụng tài liệu nhận diện khác với tài liệu được lưu trước đây. Nếu chỉ tạo một khách hàng mới mỗi khi thấy số giấy tờ khác, lịch sử bảo hiểm bị chia cắt. Nếu cứ chọn bản ghi đầu tiên có cùng họ tên, hồ sơ của hai người có thể bị nối nhầm.

Bài này tập trung vào quyết định nghiệp vụ: **tài liệu đang nhận có liên hệ như thế nào với bản ghi khách hàng đã có, và bước xử lý bảo hiểm nào được phép tiếp tục sau quyết định đó?** Đây không phải bài hướng dẫn tổng quát về quản trị dữ liệu, xây dựng thuật toán nhận diện khuôn mặt hoặc đánh giá quyền lợi bảo hiểm thay cho người có thẩm quyền.

Một ví dụ thực tế về nhu cầu cập nhật là thông báo ngày 24/12/2024 của Prudential: doanh nghiệp đề nghị cập nhật căn cước cho cả bên mua bảo hiểm, người được bảo hiểm và người thụ hưởng. Ví dụ này cho thấy dữ liệu nhận diện không chỉ gắn với người đóng phí. Không dùng hướng dẫn kênh giao dịch của thông báo cũ làm mặc định cho mọi doanh nghiệp hoặc mọi thời điểm. [Thông báo cập nhật căn cước của Prudential](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-va-chinh-sach/thong-tin-moi/thong-bao-ve-viec-cap-nhat-can-cuoc-cong-dan-theo-luat-can-cuoc/).

Toàn bộ mã khách hàng, số hiệu tài liệu, sản phẩm, số tiền, thời điểm và quy tắc quyết định trong các ví dụ dưới đây là **giả lập phục vụ học tập**. Các ký hiệu `GT-A1`, `GT-A2` là mã tham chiếu tài liệu, không phải số căn cước. Khi triển khai thật, danh mục giấy tờ được chấp nhận, cách xác minh, yêu cầu đối với trẻ em, người đại diện và thời hạn lưu trữ phải được bộ phận phụ trách phê duyệt theo sản phẩm, giao dịch và quy định áp dụng.

## 2. Bốn câu hỏi không được gộp thành một ô “đã khớp”

### 2.1 Đang tìm bản ghi nào?

Câu hỏi đầu tiên là tìm các bản ghi có khả năng mô tả cùng một người. Kết quả chỉ là **ứng viên**, chưa phải quyết định cùng danh tính. Một bản ghi có thể được tìm ra nhờ giấy tờ lịch sử, họ tên và ngày sinh, hoặc một liên kết đã được xác minh trước đó. Không có ứng viên cũng chưa chắc là khách hàng hoàn toàn mới: dữ liệu cũ có thể thiếu, bị nhập sai hoặc nằm trong phạm vi hệ thống chưa được kết nối.

### 2.2 Tài liệu và thuộc tính đã được xác minh tới đâu?

Ảnh đủ rõ để đọc không đồng nghĩa tài liệu đã được xác thực. OCR đọc được một dãy ký tự cũng không chứng minh dãy đó đúng, còn hiệu lực hoặc thuộc một nguồn phát hành đáng tin cậy. Cần ghi kết quả của phương thức kiểm tra được doanh nghiệp chấp nhận, phạm vi kiểm tra, thời điểm và mã bằng chứng.

### 2.3 Người đang giao dịch có phải chủ thể được nhận diện?

Tài liệu đúng chưa trả lời người gửi tài liệu là ai. Một bên mua có thể nộp tài liệu của con là người được bảo hiểm; người hỗ trợ có thể tải tài liệu hộ khách hàng. Mối liên hệ giữa người xuất trình và tài liệu cần được kiểm chứng theo quy trình của giao dịch, thay vì suy ra từ tài khoản đăng nhập hoặc ảnh đính kèm.

NIST SP 800-63A-4 phân biệt việc xác lập danh tính duy nhất trong tập người phục vụ, kiểm tra bằng chứng/thuộc tính và xác minh người xuất trình gắn với danh tính đó. Tài liệu cũng nêu việc quyết định ai đủ điều kiện nhận một dịch vụ hoặc quyền lợi nằm ngoài phạm vi hướng dẫn nhận diện này. Có thể dùng cách phân biệt đó để rà soát thiết kế bảo hiểm, nhưng không mặc nhiên coi tiêu chuẩn của NIST là quy định bắt buộc cho mọi giao dịch bảo hiểm tại Việt Nam. [NIST: Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

### 2.4 Người đó có quyền thực hiện yêu cầu này không?

Nhận diện đúng Lan không tự động cho Lan quyền thay đổi thông tin của một khách hàng khác. Nhận diện đúng người thụ hưởng không tự động cho người đó quyền sửa phương án bảo hiểm hoặc nhận mọi khoản tiền phát sinh từ hợp đồng. Thẩm quyền phụ thuộc vai trò, nội dung yêu cầu, bằng chứng đại diện nếu có và điều kiện giao dịch.

| Lớp quyết định | Kết quả cần lưu | Không được suy ra từ kết quả đó |
|---|---|---|
| Tìm ứng viên | Danh sách mã khách hàng phù hợp và lý do tìm thấy | Đã cùng người |
| Xác minh tài liệu/thuộc tính | Hợp lệ trong phạm vi phương thức đã kiểm tra, không đạt hoặc chưa đủ | Người gửi có quyền giao dịch |
| Gắn người với danh tính | Người giao dịch đã được kiểm chứng theo phương thức yêu cầu | Được thay đổi mọi hợp đồng |
| Kiểm tra vai trò/thẩm quyền | Được thực hiện hành động cụ thể trên đối tượng cụ thể | Hợp đồng đã có hiệu lực hoặc quyền lợi đã được duyệt |

Một thiết kế tốt có thể cho kết quả: “Đã xác minh cùng người với `KH-401`; chưa được phép đổi người thụ hưởng vì chưa hoàn tất thủ tục của yêu cầu đó”. Đây là một kết quả đầy đủ, không phải trạng thái hệ thống bị lỗi.

## 3. Nhìn đúng chủ thể trước khi so từng trường dữ liệu

Trong bảo hiểm, một con người có thể có nhiều vai trò; một hồ sơ có thể liên quan nhiều con người. Cần gắn từng tài liệu với chủ thể dự kiến ngay khi tiếp nhận, đồng thời cho phép sửa việc gắn nhầm bằng một dấu vết có kiểm soát.

| Chủ thể hoặc vai trò | Câu hỏi cần giải quyết | Ví dụ nhầm lẫn phải tránh |
|---|---|---|
| Bên mua bảo hiểm | Tài liệu có thuộc bên mua của yêu cầu này; người nộp có tư cách phù hợp không? | Ghi số giấy tờ của người được bảo hiểm vào hồ sơ bên mua |
| Người được bảo hiểm | Danh tính có nối đúng người/đối tượng được bảo vệ trong sản phẩm không? | Chọn người cùng tên làm thay đổi tuổi thẩm định hoặc lịch sử sức khỏe |
| Người thụ hưởng | Tài liệu có thuộc đúng người đã được chỉ định; đang xác minh danh tính hay yêu cầu thay đổi chỉ định? | Cập nhật tài liệu bị biến thành đổi người thụ hưởng |
| Người đại diện | Người đại diện là ai; căn cứ và phạm vi đại diện đã được kiểm tra tới đâu? | Dùng giấy tờ của người đại diện làm giấy tờ của trẻ |
| Người thực hiện thao tác | Ai đăng nhập, tải lên, sửa và xác nhận? | Coi tư vấn viên tải ảnh là người trong ảnh |
| Người nhận tiền trong giao dịch | Quy trình chi trả xác định người nhận và tài khoản bằng căn cứ nào? | Cứ có tên trong hồ sơ là nhận được tiền |

Đừng tạo ba khách hàng chỉ vì một người vừa là bên mua, vừa là người được bảo hiểm và người thụ hưởng trong các quan hệ khác nhau. Cũng đừng ép ba vai trò trong một hợp đồng về một mã khách hàng để giao diện bớt ô nhập.

Với bên mua là tổ chức, phải tách bản ghi tổ chức, người đại diện và người thực hiện giao dịch. Tài liệu nhận diện cá nhân của đại diện không thay thế bằng chứng nhận diện tổ chức hoặc căn cứ đại diện. Việc thay đại diện cũng không có nghĩa tổ chức trở thành một bên mua mới. Bài tập chính dưới đây dùng cá nhân; khi áp dụng cho tổ chức cần có ma trận chứng từ riêng đã được phê duyệt.

## 4. Bốn lớp dữ liệu: gốc, trích xuất, khai báo và đã chấp thuận

Một trường “Họ tên” có thể đồng thời xuất hiện trong bốn nguồn. Nếu ghi đè tất cả bằng giá trị từ lần tải ảnh mới nhất, không còn căn cứ giải thích ai đã khai gì hoặc vì sao hệ thống đổi tên trên bộ hồ sơ.

| Lớp dữ liệu | Ví dụ | Cách sử dụng trong đối chiếu |
|---|---|---|
| Tài liệu gốc nhận được | Ảnh mặt trước `TL-01`, tham chiếu kho chứng từ, dấu kiểm toàn vẹn | Bằng chứng đã nhận; quyền truy cập theo nhiệm vụ |
| Dữ liệu trích xuất | OCR đọc `NGUYEN THI LAN`, ngày sinh `05/09/1989` | Dữ liệu hỗ trợ; lưu kết quả sửa lỗi và người sửa |
| Dữ liệu khách hàng khai | Lan khai `Nguyễn Thị Lan`, ngày sinh `05/08/1989` | Lời khai có phiên bản và xác nhận; không âm thầm thay thế |
| Dữ liệu đã chấp thuận | Hồ sơ `KH-401/v6` ghi tên không dấu, ngày sinh `05/08/1989` | Nguồn hiện hành theo phạm vi đã được duyệt; vẫn có thể cần sửa bằng chứng cứ |

**Quy tắc thiết kế minh họa:** giữ giá trị gốc và giá trị phục vụ so sánh riêng. Việc chuẩn hóa để tìm ứng viên không tự tạo một thay đổi đã có hiệu lực trong hồ sơ khách hàng.

Ví dụ, loại bỏ khoảng trắng thừa ở hai đầu giúp so sánh. Bỏ toàn bộ dấu tiếng Việt có thể tăng khả năng tìm thấy một ứng viên nhưng cũng làm hai tên khác nhau trông giống nhau. Vì vậy cần phân biệt “khớp sau chuẩn hóa để tìm ứng viên” và “đã quyết định cùng người bằng bộ bằng chứng”.

Đối với số nhận diện, giữ kiểu chuỗi để không mất số 0 đầu; lưu kèm loại tài liệu, quốc gia/cơ quan phát hành theo danh mục và thời hạn liên quan. Không coi hai chuỗi giống nhau thuộc hai hệ thống cấp khác nhau là cùng một số định danh toàn cục. Không tự chuyển đổi số giấy tờ cũ sang số mới bằng một công thức suy đoán.

### 4.1 Thông tin tối thiểu của một lần đối chiếu

| Nhóm | Thành phần cần thể hiện |
|---|---|
| Phạm vi | Mã yêu cầu, phiên bản yêu cầu, sản phẩm, vai trò đang đối chiếu, hành động dự kiến |
| Đầu vào | Mã tài liệu/phiên bản, chủ thể khai, thời điểm nhận, nguồn tiếp nhận |
| Ứng viên | Mã khách hàng và phiên bản dữ liệu; lý do ứng viên được đưa vào |
| So sánh | Giá trị từng nguồn, kết quả kiểm tra, loại khác biệt, bằng chứng liên quan |
| Quyết định | Cùng người/không cùng người/chưa kết luận; lý do, người hoặc cơ chế quyết định |
| Tác động | Được nối hồ sơ nào; cập nhật nào chỉ là đề nghị; bước nào vẫn bị giữ |
| Kiểm soát | Phiên bản quy tắc, thời điểm quyết định, thẩm quyền, lịch sử xử lý |

Không cần đưa ảnh tài liệu và số giấy tờ đầy đủ vào mọi màn hình. Người tiếp nhận có thể chỉ cần trạng thái và một phần đã che, trong khi người xử lý mâu thuẫn có quyền xem bằng chứng theo nhiệm vụ. Dữ liệu cần để quyết định không đồng nghĩa mọi người dùng đều được xem toàn bộ dữ liệu.

## 5. Phân loại khác biệt để chọn đúng hành động

Các nhóm dưới đây là mô hình phân tích minh họa, không phải danh mục pháp lý mặc định. Một hồ sơ có thể chứa đồng thời nhiều nhóm khác biệt và phải xử lý theo vấn đề còn chưa được giải quyết có ảnh hưởng tới hành động sắp thực hiện.

| Nhóm khác biệt | Ví dụ | Hướng xử lý nghiệp vụ | Không được làm |
|---|---|---|---|
| Trình bày | Tên viết hoa, khoảng trắng, thứ tự địa chỉ hiển thị khác | Dùng quy tắc so sánh được phê duyệt; giữ giá trị nguồn | Tự sửa dữ liệu đã xác nhận chỉ vì muốn đồng nhất chữ hoa |
| Lỗi trích xuất | OCR đọc ngày `05/09` nhưng ảnh là `05/08` | Đối chiếu tài liệu, sửa lớp trích xuất có dấu vết | Sửa ngày sinh khách hàng thành giá trị OCR |
| Thông tin liên hệ thay đổi | Số điện thoại/địa chỉ nhận thư mới | Tách yêu cầu cập nhật liên hệ và kiểm tra quyền thực hiện | Dùng số điện thoại mới để nối danh tính ngay |
| Giấy tờ thay thế | Tài liệu mới có số khác tài liệu lịch sử | Xác minh liên hệ cũ–mới bằng phương thức được chấp nhận | Tạo người mới hoặc nối người chỉ vì khách hàng nói đã đổi |
| Mâu thuẫn trọng yếu | Cùng số giấy tờ nhưng hai ngày sinh khác nhau | Chuyển xác minh nguyên nhân, phạm vi ảnh hưởng và nguồn đáng tin cậy | Chọn giá trị mới nhất làm đúng mặc định |
| Nhiều ứng viên | Trùng tên/ngày sinh hoặc dữ liệu lịch sử phân mảnh | Rà soát riêng từng ứng viên; chưa chọn khi chưa đủ căn cứ | Gộp tất cả các hợp đồng để “dọn trùng” |
| Thiếu thông tin | Chỉ có năm sinh, ảnh thiếu trang, thiếu mặt cần thiết | Yêu cầu đúng phần thiếu và cho đường xử lý thay thế phù hợp | Điền ngày 01/01 rồi coi là ngày sinh đã xác minh |
| Dấu hiệu rủi ro | Một tài liệu bị dùng cho nhiều chủ thể không có giải thích | Giữ bước nhạy cảm, chuyển bộ phận có thẩm quyền; mô tả sự kiện khách quan | Kết luận khách hàng gian lận chỉ từ một tín hiệu |

### 5.1 Phải trả lời “khác ở thời điểm nào?”

Địa chỉ của khách hàng tại lúc tham gia có thể khác địa chỉ hiện tại mà cả hai đều đúng ở thời điểm của chúng. Tài liệu đã từng dùng hợp lệ trong hồ sơ cũ không vì vậy trở thành tài liệu còn được chấp nhận cho giao dịch hiện tại. Ngược lại, việc có tài liệu mới không biến tài liệu lịch sử thành tài liệu chưa từng tồn tại.

Cần phân biệt ít nhất:

- Ngày tài liệu được cấp và mốc hết hiệu lực nếu có, theo nguồn kiểm tra.
- Ngày khách hàng khai hoặc xác nhận dữ liệu.
- Ngày doanh nghiệp tiếp nhận và kiểm chứng.
- Mốc thông tin thay đổi có hiệu lực trong nghiệp vụ, nếu quy trình có quy định.
- Ngày hệ thống ghi nhận thay đổi.

Nếu khách hàng thông báo hôm nay rằng ngày sinh từng bị nhập sai từ trước, đó là yêu cầu sửa dữ liệu cần xem xét ảnh hưởng, không phải căn cứ để âm thầm tính lại mọi hợp đồng. BA cần chỉ rõ nơi chuyển xử lý: thẩm định, quản lý hợp đồng, tính phí, quyền lợi hoặc tuân thủ tùy phạm vi. Không tự đặt hệ quả pháp lý hoặc kết quả tài chính khi chưa có quyết định phù hợp.

## 6. Nối tài liệu cũ–mới mà không đổi người được bảo vệ

Một mô hình quan hệ dễ kiểm soát là:

```text
Khách hàng KH-401
  ├─ Tài liệu GT-A1: lịch sử, phạm vi sử dụng tại các giao dịch cũ
  ├─ Tài liệu GT-A2: tài liệu hiện tại đã được kiểm tra cho giao dịch mới
  ├─ Bằng chứng LK-27: xác nhận liên hệ GT-A1 ↔ GT-A2
  ├─ Vai trò bên mua tại HĐ-11
  └─ Vai trò người được bảo hiểm tại HĐ-19
```

`KH-401` là mã nội bộ của chủ thể, không phải số tài liệu. Mỗi tài liệu có lịch sử riêng, mỗi quan hệ hợp đồng có hiệu lực và bằng chứng riêng. Không “đổi khóa” của mọi hồ sơ chỉ bằng cách thay số giấy tờ trong một cột dùng chung.

### 6.1 Bộ câu hỏi cần chốt cho đổi tài liệu

1. Tài liệu mới thuộc loại được chấp nhận cho **giao dịch hiện tại** hay chưa?
2. Các thuộc tính có đủ để kiểm tra và phân biệt người hay còn thiếu?
3. Có bằng chứng được chấp nhận về liên hệ giữa tài liệu cũ và mới không?
4. Tồn tại ứng viên khác có dấu hiệu xung đột không?
5. Kết quả kiểm chứng người thực hiện giao dịch đã đáp ứng quy trình chưa?
6. Ai có quyền duyệt cập nhật và kết quả được áp dụng ở phạm vi nào?
7. Những yêu cầu/hợp đồng nào cần thông báo ảnh hưởng, và nơi nào vẫn phải giữ ảnh chụp lịch sử?

Không yêu cầu khách hàng cung cấp lại vô hạn một bằng chứng đã nhận và còn phù hợp. Tuy nhiên, “đã nhận” không đồng nghĩa “đã chấp nhận”: cần biết bằng chứng trước đó đã giải quyết vấn đề nào, được ai kiểm tra và còn phù hợp với giao dịch đang xét không.

### 6.2 Gắn hồ sơ không đồng nghĩa gộp khách hàng

**Gắn hồ sơ** là nối một vai trò trong yêu cầu đang xét với một chủ thể đã xác minh. **Cập nhật thông tin** là thay đổi một hoặc nhiều thuộc tính theo quy trình. **Gộp bản ghi khách hàng** là xử lý hai mã nội bộ đã được xác minh cùng mô tả một chủ thể. Ba việc này có ảnh hưởng khác nhau.

Nếu phát hiện `KH-401` và `KH-488` có khả năng là một người, chưa được phép tự gộp lịch sử sức khỏe, hợp đồng, công nợ, quyền truy cập và quyền lợi. Cần hồ sơ xử lý trùng riêng, danh sách tác động, người phê duyệt và cách khôi phục nếu quyết định sai. Yêu cầu tham gia có thể được giữ ở bước cần danh tính duy nhất trong lúc bộ phận phụ trách phân giải; không dùng việc “tạo thêm mã mới” để né xung đột.

## 7. Luồng đối chiếu từ tiếp nhận tới bàn giao

```mermaid
flowchart TD
    A["Nhận yêu cầu và vai trò cần đối chiếu"] --> B["Kiểm tra tài liệu và dữ liệu đầu vào"]
    B --> C{"Đủ đầu vào để kiểm tra?"}
    C -->|"Chưa"| D["Yêu cầu bổ sung đúng phần thiếu"]
    D --> B
    C -->|"Đủ"| E["Xác minh tài liệu và tìm ứng viên"]
    E --> F["So sánh thuộc tính và lịch sử cũ–mới"]
    F --> G{"Còn mâu thuẫn hoặc nhiều ứng viên?"}
    G -->|"Có"| H["Chuyển rà soát có thẩm quyền"]
    H --> F
    G -->|"Không"| I["Chốt cùng người hoặc đủ căn cứ là người mới"]
    I --> J["Kiểm tra người giao dịch và quyền thực hiện"]
    J --> K{"Đủ điều kiện cho bước tiếp theo?"}
    K -->|"Chưa"| L["Giữ đúng bước và ghi lý do"]
    K -->|"Đủ"| M["Lưu quyết định và bàn giao ảnh chụp hồ sơ"]
```

Luồng là mô hình nghiệp vụ, không bắt buộc các kiểm tra kỹ thuật luôn chạy tuần tự. Doanh nghiệp có thể thực hiện một số kiểm tra song song, nhưng không được phát hành kết luận cuối từ kết quả cũ đã bị một tài liệu bổ sung trọng yếu làm mất căn cứ.

Đầu ra ở nút I cũng có thể là “không cùng ứng viên đang xét”. Điều đó chỉ loại một ứng viên, chưa tự động chứng minh người mới nếu phạm vi tìm kiếm hoặc dữ kiện còn thiếu. Nhánh rà soát có thể kết thúc bằng từ chối xử lý yêu cầu cụ thể theo quy trình; không buộc mọi hồ sơ phải đi tới bàn giao thành công.

### 7.1 Tách ba trục trạng thái

| Trục | Ví dụ trạng thái | Ý nghĩa |
|---|---|---|
| Tài liệu | Đã nhận; cần bản rõ hơn; đang xác minh; chấp nhận trong phạm vi kiểm tra; không chấp nhận | Tình trạng của bằng chứng |
| Đối chiếu danh tính | Chưa chạy; có ứng viên; cần rà soát; cùng người; khác người; chưa kết luận | Tình trạng liên kết chủ thể |
| Yêu cầu bảo hiểm | Nháp; chờ bổ sung; sẵn sàng bàn giao; đang thẩm định; chờ quyết định khác | Tiến trình nghiệp vụ của yêu cầu |

Ví dụ: tài liệu nhận diện đã được chấp nhận, danh tính đã nối đúng, nhưng hồ sơ tham gia vẫn chờ tờ khai sức khỏe của người được bảo hiểm. Không hiển thị “Hồ sơ đã duyệt” chỉ vì một kiểm tra nhận diện đã hoàn tất. Cũng không xóa kết quả nhận diện còn giá trị chỉ vì hồ sơ bảo hiểm thiếu một loại chứng từ khác.

## 8. Ví dụ hoàn chỉnh: tài liệu mới của bên mua và hai ứng viên cùng tên

### 8.1 Bối cảnh và quy tắc của tình huống

Công ty giả lập An Tâm tiếp nhận yêu cầu bảo hiểm sức khỏe `APP-ND008/v1` lúc 09:00 ngày 03/06/2026, múi giờ UTC+07:00. Bà Nguyễn Thị Lan là bên mua, con gái Trần Ngọc Mai là người được bảo hiểm, bà Trần Thị Hòa là người thụ hưởng theo phần quyền lợi có áp dụng chỉ định. Việc đối chiếu ở ví dụ chỉ cho phép kết luận về danh tính và bàn giao; không chứng minh mọi quyền lợi đều trả cho người thụ hưởng.

Quy tắc mẫu `DX-08/v3` quy định:

- Có thể gắn vào mã khách hàng hiện hữu khi tài liệu hiện tại đã được xác minh, liên hệ tài liệu cũ–mới được xác nhận nếu cần và không còn xung đột trọng yếu chưa giải quyết.
- Trùng tên hoặc số điện thoại chỉ dùng tìm ứng viên; không tự quyết định cùng người.
- Thay số liên hệ là một yêu cầu riêng; bằng chứng danh tính không tự động chấp thuận thay số.
- Không sửa ảnh chụp của hợp đồng cũ; lưu quan hệ tài liệu lịch sử và quyết định mới.
- Việc cập nhật khách hàng phải kiểm tra phiên bản nền trước khi ghi, tránh ghi đè một sửa đổi đã được duyệt trong lúc rà soát.

Đây là quy tắc của tình huống giả lập, không phải quy tắc của doanh nghiệp được dẫn trong tài liệu tham khảo.

### 8.2 Dữ liệu đã có và tài liệu mới

| Đối tượng | Dữ liệu trước đối chiếu | Dữ liệu/tài liệu mới | Điểm cần giải quyết |
|---|---|---|---|
| `KH-401/v6` | `NGUYEN THI LAN`, sinh 05/08/1989; tài liệu lịch sử `GT-A1`; điện thoại `DT-OLD` | Khai `Nguyễn Thị Lan`, sinh 05/08/1989; tài liệu hiện tại `GT-A2`; khai điện thoại `DT-NEW` | Chứng minh liên hệ tài liệu, phân biệt khác dấu và thay liên hệ |
| `KH-449/v2` | `Nguyễn Thị Lan`, sinh 05/08/1990; tài liệu `GT-X9`; từng dùng số liên hệ gia đình `DT-NEW` | Không có tài liệu của người này trong yêu cầu | Là ứng viên tìm kiếm, không phải bên mua đã được chọn |
| `KH-402/v3` | `Trần Ngọc Mai`, sinh 12/04/2012; tài liệu nhận diện phù hợp danh mục trẻ em của sản phẩm là `GT-M1` | Bản rõ của `GT-M1`; kết quả kiểm tra đã chấp nhận | Không được gắn tài liệu của Lan sang Mai |
| `KH-403/v4` | `Trần Thị Hòa`, sinh 16/02/1960; tài liệu `GT-H1` | Không đề nghị thay thông tin trong giao dịch này | Giữ nguyên vai trò/chỉ định hiện có |

Các số điện thoại trong bảng là ký hiệu. Chưa có bằng chứng rằng người đang khai `DT-NEW` có quyền sử dụng số này cho cập nhật liên hệ. Sự xuất hiện của số đó ở `KH-449` phải được xem xét nhưng không đủ khẳng định Lan khai gian hoặc hai khách hàng là một người.

Danh mục bằng chứng của trường hợp:

| Mã | Nội dung đã nhận/kiểm tra | Kết quả tại thời điểm 10:30 ngày 05/06/2026 |
|---|---|---|
| `TL-01/v1`, `TL-02/v1` | Hai phần cần thiết của tài liệu `GT-A2` theo quy trình mẫu | Đủ chất lượng; phương thức kiểm tra được phê duyệt cho kết quả chấp nhận |
| `TL-03/v1` | Kết quả xác minh liên hệ tài liệu `GT-A1` và `GT-A2`, mã `LK-27` | Người kiểm tra có thẩm quyền xác nhận cùng chủ thể; tài liệu hiện tại thuộc Lan |
| `TL-04/v1` | Tài liệu của Mai và căn cứ đại diện trong phạm vi yêu cầu tham gia | Đã được người có thẩm quyền kiểm tra theo quy tắc tình huống |
| `TX-18` | Kiểm chứng người giao dịch và xác nhận nộp yêu cầu của Lan theo phương thức được chấp nhận | Đạt cho việc nộp yêu cầu này; không bao gồm thay số liên hệ |
| `TL-05/v1` | Khách hàng gửi lại đúng bản `TL-03/v1` qua kênh thứ hai | Bản gửi trùng; liên kết cùng yêu cầu bổ sung, không làm phát sinh kết luận mới |

Thông tin về phương thức chấp nhận ở bảng là **dữ kiện đầu vào của bài tập**, không phải bài học đang thực hiện một truy vấn thật tới cơ quan phát hành. Khi xây dựng sản phẩm thật, BA phải mô tả bằng chứng đầu ra nào được chấp nhận, ai chịu trách nhiệm và cách xử lý dịch vụ kiểm tra không sẵn sàng.

### 8.3 Bảng đối chiếu đã xử lý

| Trường/vấn đề | Kết quả phân tích | Quyết định và dấu vết |
|---|---|---|
| Tên không dấu/có dấu | Khác biệt trình bày; không dùng riêng dấu để kết luận | Lưu hai giá trị nguồn; kết luận cùng người dựa toàn bộ bằng chứng, không dựa riêng tên |
| Ngày sinh `KH-401` | Khớp với tài liệu đã kiểm tra và khai báo | Không có yêu cầu đổi ngày sinh |
| `GT-A1` so với `GT-A2` | Khác số hiệu tài liệu, nhưng `LK-27` xác nhận liên hệ | Bổ sung quan hệ tài liệu hiện tại–lịch sử cho `KH-401`, không tạo người mới |
| Ứng viên `KH-449` | Năm sinh và tài liệu khác; không có bằng chứng nối tới tài liệu của Lan | Không chọn ứng viên này; lưu lý do loại khỏi quyết định của yêu cầu |
| `DT-OLD` so với `DT-NEW` | Là thay đổi thông tin liên hệ đang được đề nghị | Tạo tham chiếu yêu cầu cập nhật riêng `UPD-08`, trạng thái chờ kiểm tra; không đổi ngay |
| Tài liệu của Mai | Thuộc vai trò người được bảo hiểm `KH-402` | Giữ liên kết riêng; bằng chứng đại diện không biến Lan thành người được bảo hiểm |
| Người thụ hưởng Hòa | Không có yêu cầu thay chỉ định | Không sửa hoặc thay người chỉ vì hồ sơ bên mua được cập nhật |
| Bản `TL-05` | Cùng nội dung với bằng chứng bổ sung đã nhận | Ghi nhận lần nhận mới, nối tới bằng chứng hiện có; không tạo thêm nhiệm vụ xác minh giống hệt |

### 8.4 Bản bàn giao hoàn chỉnh

Bản bàn giao giả lập `HANDOFF-ND008/01` dưới đây là kết quả đã chốt, không phải danh sách trường chờ điền. Trong kịch bản, người phụ trách được phân quyền duyệt kết luận nhận diện và quan hệ tài liệu cho yêu cầu này; quyền đó không bao gồm đổi liên hệ, gộp khách hàng hoặc sửa hợp đồng. Tại điểm chốt 10:30 ngày 05/06/2026, phiên bản nền vẫn là `KH-401/v6`, bộ bằng chứng đã liệt kê không đổi và quyết định được ghi thành công.

Kết quả bàn giao:

| Thuộc tính bàn giao | Giá trị đã chốt |
|---|---|
| Mã quyết định | `DX-ND008-01`, ngày 05/06/2026 lúc 10:30 UTC+07:00 |
| Bản bàn giao và trạng thái | `HANDOFF-ND008/01`; phần nhận diện đã chốt và sẵn sàng bàn giao; không phải trạng thái duyệt toàn bộ hồ sơ |
| Nền và kết quả ghi | Kiểm tra `KH-401/v6` cùng bộ bằng chứng trước ghi; tạo thành công `KH-401/v7`; quyết định lưu cả tham chiếu đầu vào v6 và kết quả v7 |
| Yêu cầu và vai trò | `APP-ND008/v1`; bên mua bảo hiểm |
| Tài liệu đã xét | `TL-01/v1`, `TL-02/v1`, `TL-03/v1`; `TL-05/v1` là lần nhận trùng |
| Ứng viên nền | `KH-401/v6`, `KH-449/v2` |
| Kết luận | Cùng người với `KH-401`; không chọn `KH-449` |
| Bằng chứng trọng tâm | `LK-27`, kết quả kiểm tra tài liệu, `TX-18` và bảng so sánh thuộc tính |
| Cập nhật được duyệt | Quan hệ tài liệu `GT-A2` hiện tại với `GT-A1` lịch sử; lưu quyết định, tạo `KH-401/v7` |
| Cập nhật chưa duyệt | Điện thoại `DT-NEW`, theo `UPD-08`; dữ liệu liên hệ hiện hành chưa đổi |
| Liên kết hồ sơ | Bên mua `KH-401`; người được bảo hiểm `KH-402`; người thụ hưởng `KH-403` trong phần có áp dụng |
| Được tiếp tục | Bàn giao kết quả nhận diện để quy trình tiếp nhận kiểm tra các thành phần còn lại |
| Chưa được suy ra | Chấp thuận thẩm định, phát hành hợp đồng, thay chỉ định thụ hưởng hoặc chấp thuận chi trả |
| Người nhận xử lý tiếp | Bộ phận tiếp nhận hồ sơ; bộ phận cập nhật liên hệ nhận `UPD-08` riêng |
| Quy tắc và người duyệt | `DX-08/v3`; vai trò duyệt nhận diện được phân quyền trong tình huống |

Không sao chép ảnh tài liệu đầy đủ sang bản bàn giao phổ thông. Dùng tham chiếu bằng chứng và giới hạn truy cập. Người nhận cần đủ căn cứ hiểu kết luận, không cần mặc nhiên có quyền tải toàn bộ giấy tờ của mọi ứng viên.

### 8.5 Ba quyết định thiết kế và đánh đổi

**Quyết định 1: tách khách hàng khỏi số tài liệu.** Lợi ích là giữ nguyên chủ thể khi thay tài liệu hợp lệ và truy được lịch sử hợp đồng. Đánh đổi là phải quản lý quan hệ tài liệu, thời điểm và bằng chứng thay vì chỉ có một cột số giấy tờ. Nếu chọn ghi đè, các yêu cầu cũ sẽ khó giải thích và việc tìm bằng giấy tờ lịch sử dễ thất bại.

**Quyết định 2: tách kết luận danh tính khỏi cập nhật liên hệ.** Lợi ích là hoàn tất phần nhận diện đã đủ căn cứ mà không tự đổi nơi nhận thông báo. Đánh đổi là phải hiển thị rõ `UPD-08` đang chờ, tránh khách hàng hiểu rằng mọi thay đổi đã được chấp thuận. Một kết quả tổng quát “thành công” sẽ che mất phần này.

**Quyết định 3: quyết định theo ảnh chụp có phiên bản.** Lợi ích là truy được dữ liệu mà người duyệt đã nhìn thấy và chặn ghi đè sửa đổi đồng thời. Đánh đổi là có thể phải rà soát lại khi `KH-401` hoặc tài liệu thay đổi trước lúc ghi. Không được bỏ kiểm tra phiên bản chỉ để giảm một thao tác của người dùng.

### 8.6 Nhánh ngoại lệ và tiêu chí chấp nhận

Nếu chưa có `LK-27`, kết luận phải là cần bổ sung hoặc rà soát quan hệ cũ–mới, không tạo `KH-401/v7` như trên. Nếu tài liệu sau đó cho ngày sinh khác, phải mở lại phần bị ảnh hưởng, không giữ kết luận chỉ vì từng thấy tên khớp. Nếu bộ phận khác đã tạo `KH-401/v7` trước lúc ghi, quyết định dựa trên v6 cần được đối chiếu lại; không ghi đè phiên bản mới.

Yêu cầu nghiệm thu tại điểm chốt là không công bố kết quả nhận diện mới nếu chỉ một phần cập nhật bắt buộc được ghi thành công. Nếu kiểm tra nền, lưu bằng chứng hoặc lưu quyết định thất bại, giữ tác vụ ở trạng thái chưa chốt, ghi lỗi có thể xử lý lại theo quy trình và không phát sinh bản bàn giao thành công thứ hai khi thử lại. Đây là yêu cầu nhất quán nghiệp vụ; cách bảo đảm giữa các hệ thống phải được nhóm thiết kế xác định, không giả định chỉ kiểm tra phiên bản khi mở màn hình là đủ.

Các tiêu chí mẫu:

1. **Given** tài liệu mới được chấp nhận, `LK-27` xác nhận liên hệ và không có xung đột trọng yếu; **When** người có thẩm quyền chốt đối chiếu trên phiên bản nền còn đúng; **Then** vai trò bên mua của `APP-ND008/v1` nối `KH-401`, lưu đủ bằng chứng và không tạo khách hàng mới.
2. **Given** chỉ trùng họ tên và số điện thoại với `KH-449`; **When** chạy tìm ứng viên; **Then** hệ thống chỉ liệt kê ứng viên, không tự gắn vai trò hoặc hiển thị hợp đồng của ứng viên cho người không có quyền.
3. **Given** thiếu xác minh liên hệ `GT-A1`–`GT-A2`; **When** người dùng yêu cầu hoàn tất; **Then** bước cần kết luận danh tính được giữ, nêu rõ phần thiếu, không gộp hoặc tạo người mới để vượt qua kiểm tra.
4. **Given** `UPD-08` chưa đạt quy trình đổi liên hệ; **When** kết luận cùng người được lưu; **Then** số liên hệ hiện hành vẫn là `DT-OLD`, giao diện chỉ rõ `DT-NEW` đang chờ xử lý.
5. **Given** `TL-05` là bản gửi trùng `TL-03`; **When** tiếp nhận lần hai; **Then** lưu sự kiện nhận và liên kết bằng chứng, không tạo hai nhiệm vụ hoặc hai kết luận đối nghịch từ một bản.
6. **Given** phiên bản nền đã chuyển từ v6 sang v7 bởi giao dịch khác; **When** quyết định cũ chuẩn bị ghi; **Then** không ghi đè, yêu cầu kiểm tra ảnh hưởng và tạo quyết định mới nếu cần.
7. **Given** một tài liệu của Lan bị gắn vào vai trò của Mai; **When** kiểm tra chủ thể; **Then** yêu cầu sửa liên kết có dấu vết, không cập nhật ngày sinh hoặc tài liệu của Mai bằng dữ liệu của Lan.
8. **Given** các điều kiện nhận diện đã đạt nhưng việc lưu quyết định chưa hoàn tất; **When** tác vụ báo lỗi rồi được thử lại; **Then** chưa công bố bàn giao thành công, giữ tham chiếu lần xử lý và không tạo hai kết quả chốt cho cùng ý định chỉ vì thử lại.

## 9. Bổ sung, gửi trùng và trả kết quả muộn

### 9.1 Bổ sung phải giải quyết đúng điểm còn thiếu

Yêu cầu “bổ sung giấy tờ” quá chung khiến khách hàng gửi lại tài liệu cũ hoặc đưa thêm thông tin không cần thiết. Một phiếu bổ sung cần nêu:

- Đang đối chiếu chủ thể/vai trò nào và thuộc yêu cầu nào.
- Vấn đề cần làm rõ, chẳng hạn ảnh không đọc được ngày sinh hoặc chưa có căn cứ nối giấy tờ lịch sử với giấy tờ mới.
- Loại bằng chứng hoặc đường xử lý thay thế được chấp nhận trong quy trình.
- Phần nào đã đạt, không yêu cầu làm lại nếu chưa có lý do thay đổi.
- Người/bộ phận xem xét kết quả và điều kiện đóng yêu cầu bổ sung.

Khi nhận tài liệu, phải phân loại là bản rõ hơn của cùng nội dung, phiên bản có nội dung mới, hay bằng chứng khác bổ trợ. Ba loại này có thể tác động khác nhau tới kết luận đã có.

### 9.2 Ba loại trùng không giống nhau

| Loại trùng | Đặc điểm | Cách xử lý mẫu |
|---|---|---|
| Trùng tệp | Cùng nội dung kỹ thuật, gửi lại nhiều lần | Giữ lịch sử lần nhận; có thể tái sử dụng tham chiếu nội dung theo kiểm soát truy cập |
| Trùng chứng từ nghiệp vụ | Hai ảnh khác kích thước nhưng cùng tài liệu, cùng chủ thể và cùng nội dung liên quan | Cần nhận định nghiệp vụ; không chỉ dựa dấu kiểm tệp |
| Trùng yêu cầu | Hai yêu cầu xử lý cùng mục đích, cùng phạm vi chủ thể và tài liệu | Xác định yêu cầu chính/liên quan; không để hai luồng đồng thời ghi kết quả trái nhau |

Cùng tệp không chứng minh có cùng quyền sử dụng trong hai hồ sơ. Ví dụ, ảnh tài liệu của một người xuất hiện ở hồ sơ do người khác nộp có thể cần kiểm tra thẩm quyền và mục đích sử dụng, không tự chia sẻ tài liệu giữa các nhóm xử lý chỉ vì dấu kiểm trùng.

### 9.3 Kết quả xác minh phải gắn với đầu vào đã gửi

Giả sử dịch vụ kiểm tra trả kết quả cho `TL-01/v1` sau khi người dùng đã nộp `TL-01/v2` có ngày sinh khác. Không đánh dấu v2 đã đạt bằng kết quả của v1. Cần lưu mã yêu cầu kiểm tra, phiên bản tài liệu, phạm vi thuộc tính và thời điểm để áp dụng đúng kết quả.

Nếu dịch vụ không phản hồi, trạng thái là chưa có kết quả hoặc cần đường xử lý thay thế đã được phê duyệt; không chuyển thành không đạt hoặc đạt chỉ để kết thúc hàng đợi. Đường xử lý thủ công phải có người chịu trách nhiệm và bằng chứng quyết định, không phải nút “bỏ qua kiểm tra”.

## 10. Bàn giao không làm thay đổi âm thầm các hợp đồng đã có

Việc đối chiếu có thể xác định thông tin hiện hành của khách hàng, nhưng mỗi hồ sơ bảo hiểm còn có ảnh chụp và các quan hệ có hiệu lực tại thời điểm liên quan.

| Đối tượng nhận kết quả | Được dùng kết quả để làm gì? | Điều phải giữ ranh giới |
|---|---|---|
| Hồ sơ tham gia đang mở | Nối đúng chủ thể; xác định phần nhận diện đã đạt/chưa đạt | Không tự thay câu trả lời sức khỏe hoặc sự chấp thuận phương án |
| Hồ sơ khách hàng | Cập nhật thuộc tính được phê duyệt, giữ lịch sử | Không ghi đè mọi trường bằng dữ liệu mới nhận |
| Hợp đồng đã phát hành | Phục vụ yêu cầu cập nhật phù hợp, nối tài liệu hiện tại với lịch sử | Không sửa mất ảnh chụp phát hành, không đổi vai trò/bảo vệ ngầm |
| Hồ sơ quyền lợi đang mở | Xác minh liên hệ giữa người yêu cầu, người được bảo hiểm và tài liệu | Không coi cùng người là đủ điều kiện chi trả |
| Đối soát công nợ/chi trả | Hỗ trợ kiểm tra đúng chủ thể theo quy trình | Không chuyển tài khoản nhận tiền hoặc công nợ vì thay tài liệu |

Thông báo cập nhật thông tin khách hàng ngày 20/10/2026 của Prudential liệt kê thông tin cá nhân và thông tin liên hệ thành các nhóm riêng; đồng thời công bố phương thức cập nhật theo nhóm thông tin. Đây là một dẫn chứng để BA hỏi rõ phạm vi của từng yêu cầu, không phải căn cứ sao chép toàn bộ quy trình của doanh nghiệp đó sang hệ thống khác. [Prudential: Cập nhật thông tin khách hàng](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-va-chinh-sach/thong-tin-moi/cap-nhat-thong-tin-khach-hang/).

### 10.1 Khi phát hiện dữ liệu ảnh hưởng thẩm định

Một lỗi ngày sinh hoặc việc nối nhầm người có thể ảnh hưởng tuổi tính phí, người đã kê khai, hồ sơ thẩm định hoặc quyền truy cập tài liệu sức khỏe. Đầu ra BA cần là danh sách đối tượng bị ảnh hưởng, cơ chế giữ bước nhạy cảm và tuyến xử lý, không phải một phép sửa hàng loạt không có phê duyệt.

Nếu việc đối chiếu đã sai, trước hết ngăn tiếp tục sử dụng liên kết sai trong các thao tác bị ảnh hưởng theo quy trình. Sau đó điều tra phạm vi, sửa bằng quyết định có dấu vết và thông báo đúng bộ phận. Không xóa lịch sử quyết định để màn hình trông sạch. Cũng không phát tán dữ liệu của người bị nối nhầm sang mọi người xử lý dưới danh nghĩa “để cùng kiểm tra”.

## 11. Danh tính đúng không thay thế kiểm tra phiên bản quyền lợi và hạn mức

Tình huống sau **độc lập** với ví dụ hồ sơ tham gia ở mục 8. Mục đích là nhìn ra tác động của danh tính tới xử lý quyền lợi, không học công thức áp dụng cho mọi sản phẩm.

### 11.1 Dữ kiện của sản phẩm giả lập

Hợp đồng `HD-S008` bảo vệ gia đình và có một hạn mức chi phí y tế dùng chung theo năm hợp đồng. Quy tắc giả lập cho tình huống:

- Phiên bản `V2` có hiệu lực tại ngày sự kiện 10/06/2026: hạn mức năm 100 triệu đồng, khấu trừ 5 triệu đồng cho sự kiện đang xét, không có đồng chi trả hoặc giới hạn phụ khác trong ví dụ.
- Phiên bản `V3` nâng hạn mức lên 150 triệu đồng từ 15/06/2026; không hồi tố cho sự kiện ngày 10/06.
- Trước yêu cầu hiện tại, đã ghi chi trả 30 triệu đồng và có khoản giữ hợp lệ 20 triệu đồng của một hồ sơ khác trong cùng quỹ hạn mức. Khoản giữ này dành cho sự kiện thuộc cùng năm và phải được tính khi xác định số còn phân bổ.
- Hồ sơ `CL-08` có chi phí thuộc phạm vi đã được bộ phận thẩm định quyền lợi xác nhận là 30 triệu đồng. Tài liệu nhận diện mới đã được xác minh nối đúng người được bảo hiểm với mã lịch sử.
- Bản bổ sung `CL-08-BS1` chỉ bổ sung tài liệu nhận diện cho `CL-08`, không có chi phí hay sự kiện mới.

### 11.2 Kết quả cần giữ nhất quán

Theo đúng giả định của tình huống:

```text
Số còn có thể phân bổ trước CL-08 = 100 − 30 − 20 = 50 triệu đồng.
Số xét sau khấu trừ của CL-08     = max(30 − 5, 0) = 25 triệu đồng.
Số có thể dành cho CL-08         = min(25, 50) = 25 triệu đồng.
```

Tài liệu mới giúp nối đúng người, **không tạo người được bảo hiểm mới, không đổi mốc sự kiện sang ngày xử lý và không nâng hạn mức lên 150 triệu đồng**. Khi giữ 25 triệu cho `CL-08`, số chưa phân bổ còn 25 triệu. Khi thực chi thành công, chuyển khoản giữ 25 triệu đó thành chi trả; không cộng thêm 25 triệu vào cả hai cột. Nếu không còn khoản giữ của `CL-08` sau thực chi, tổng đã trả là 55 triệu, khoản giữ khác còn 20 triệu, số chưa phân bổ vẫn là 25 triệu.

`CL-08-BS1` không phát sinh thêm một khoản giữ 25 triệu. Số giấy tờ mới của cùng người cũng không được tạo một quỹ hạn mức mới. Nếu có yêu cầu khác đồng thời dùng quỹ này, thao tác phân bổ phải kiểm tra cùng sổ hạn mức theo cơ chế nhất quán, không để hai người xử lý cùng đọc số còn lại cũ rồi mỗi người tự dành toàn bộ số đó.

BA cần kiểm chứng theo từng sản phẩm: quỹ hạn mức gắn với người, gia đình, hợp đồng hay một quyền lợi; chu kỳ năm nào; khoản giữ nào được tính; cách xử lý điều chỉnh hoặc hủy; hồ sơ trùng ở mức sự kiện, chi phí hay yêu cầu; và công thức khấu trừ/giới hạn theo điều khoản. Không dùng công thức mẫu trên cho bảo hiểm trả tiền cố định, sản phẩm có giới hạn phụ, nhiều lớp bảo hiểm hoặc cách tính khác.

Ranh giới quan trọng: bộ phận nhận diện cung cấp kết luận về chủ thể. Bộ phận quyền lợi vẫn phải kiểm tra hiệu lực, phạm vi, loại trừ, điều kiện, phiên bản và số tiền còn được chi trả. Chưa đủ tài liệu nhận diện cũng không tự chứng minh sự kiện nằm ngoài bảo hiểm; cần giữ đúng bước xử lý và lý do thay vì suy ra kết luận từ chối quyền lợi.

## 12. Lỗi thường gặp và cách sửa

| Lỗi thiết kế hoặc xử lý | Hậu quả trong bảo hiểm | Cách sửa đúng trọng tâm |
|---|---|---|
| Dùng số điện thoại làm khóa người duy nhất | Nối hồ sơ của vợ/chồng hoặc người thân; lộ hợp đồng | Dùng làm dấu hiệu tìm ứng viên, yêu cầu bằng chứng nhận diện phù hợp |
| Coi tên bỏ dấu là cùng danh tính | Nối nhầm người có tên gần nhau | Tách quy tắc tìm kiếm khỏi quyết định; lưu các thuộc tính và bằng chứng đã kiểm tra |
| Lấy OCR ghi đè dữ liệu đã xác nhận | Sai ngày sinh kéo theo sai hồ sơ thẩm định | Giữ lớp trích xuất; xử lý mâu thuẫn trước khi duyệt cập nhật |
| Đổi tài liệu là tạo khách hàng mới | Chia cắt lịch sử, có thể tính sai quỹ hạn mức | Xác minh liên hệ cũ–mới; giữ mã chủ thể nếu đủ căn cứ |
| Trùng số tài liệu là tự gộp ngay | Có thể che lỗi nhập, nối nhầm quốc gia/loại giấy tờ | Xét phạm vi phát hành và thuộc tính, chuyển rà soát xung đột |
| Dùng tài liệu bên mua cho người được bảo hiểm | Sai người kê khai, sai tuổi, sai liên kết sức khỏe | Gắn tài liệu với vai trò và chủ thể riêng; kiểm tra trước bàn giao |
| Nhận diện đúng là duyệt mọi thay đổi | Thay số liên hệ hoặc người thụ hưởng trái phạm vi yêu cầu | Tách nhận diện, thẩm quyền và từng yêu cầu cập nhật |
| Yêu cầu bổ sung không nói rõ vấn đề | Gửi lại nhiều lần nhưng hồ sơ vẫn chờ | Nêu điểm thiếu, chủ thể, bằng chứng chấp nhận và điều kiện đóng |
| Bản gửi trùng tạo thêm tác vụ độc lập | Hai kết luận hoặc hai khoản giữ cho cùng một yêu cầu | Nhận diện trùng ở mức tệp/chứng từ/yêu cầu, giữ lịch sử nhận |
| Kết quả trả muộn áp cho tài liệu mới | Một thuộc tính chưa được kiểm tra lại vẫn mang nhãn đạt | Gắn kết quả với phiên bản đầu vào và phạm vi thuộc tính |
| Cập nhật hồ sơ hiện tại xóa lịch sử hợp đồng | Không còn biết khi phát hành đã sử dụng dữ liệu nào | Giữ ảnh chụp và quan hệ lịch sử; thay đổi qua quyết định có phạm vi |
| Chỉ lưu kết luận “khớp” | Không giải trình được với vận hành, khiếu nại hoặc kiểm toán | Lưu ứng viên, bảng khác biệt, bằng chứng, quy tắc và người duyệt |
| Không kiểm tra phiên bản trước ghi | Ghi đè sửa đổi khác; quyết định dựa dữ liệu đã cũ | Kiểm tra phiên bản nền, phân tích lại phần thay đổi |
| Mở toàn bộ tài liệu của mọi ứng viên | Người không liên quan nhìn thấy dữ liệu nhạy cảm | Giới hạn hiển thị, che thông tin và cấp quyền theo nhiệm vụ |

## 13. Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập, không cộng dữ kiện hoặc số tiền giữa các bài. Các quy tắc giả lập của bài là đủ để đưa ra đầu ra yêu cầu; không tự điền bằng chứng còn thiếu.

### Bài 1. Khớp tên nhưng chưa chứng minh cùng người

**Dữ kiện:** Yêu cầu `APP-B1` khai bên mua Hoàng Minh An, sinh 09/11/1985, tài liệu hiện tại `GT-N1`. Tìm kiếm trả `KH-A` cùng tên/ngày sinh, có tài liệu lịch sử `GT-O1`; `KH-B` cùng tên nhưng sinh 09/11/1986, dùng cùng số liên hệ gia đình mà người nộp đang khai. Tài liệu `GT-N1` đã được chấp nhận cho giao dịch, nhưng chưa có bằng chứng nối `GT-N1` với `GT-O1`. Quy tắc bài không cho tự nối khác số tài liệu chỉ bằng tên/ngày sinh và không cho dùng số điện thoại làm căn cứ quyết định cùng người.

**Yêu cầu:** lập bảng kết luận cho hai ứng viên; nêu phần cần bổ sung và bước chưa được tiếp tục. Có được tạo ngay một khách hàng mới để hồ sơ không bị chậm không? Giải thích.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

- `KH-A`: ứng viên mạnh hơn nhưng chưa đủ kết luận cùng người vì thiếu bằng chứng liên hệ tài liệu theo quy tắc bài. Giữ kết quả tìm kiếm, yêu cầu đường xác minh cũ–mới hoặc rà soát thay thế được quy trình chấp nhận.
- `KH-B`: số liên hệ chung không bù được khác năm sinh và không có bằng chứng liên quan; không tự chọn làm bên mua. Ghi rõ lý do chưa chọn, không sửa năm sinh để làm khớp.
- Bước cần một liên kết danh tính đã xác minh chưa được hoàn tất; nêu trạng thái cần bổ sung/rà soát, không ghi “đã duyệt” hay kết luận gian lận.
- Không tạo ngay khách hàng mới chỉ để vượt kiểm tra. Chưa loại trừ khả năng người nộp chính là `KH-A`; phải giải quyết theo quy tắc phân giải danh tính hoặc quy trình tạo mới được phê duyệt.
- Phiếu bổ sung cần nêu đúng chủ thể, hai tài liệu cần xác minh liên hệ và bộ phận xử lý; không yêu cầu gửi lại toàn bộ tờ khai khi các phần đó không có vấn đề.

</details>

### Bài 2. Lỗi OCR hay thay đổi ngày sinh?

**Dữ kiện:** `APP-B2/v1` nối tới ứng viên `KH-C/v4`. Khách hàng khai ngày sinh 14/03/1992; hồ sơ v4 cũng ghi ngày này. OCR của ảnh `TL-B2/v1` đọc 14/08/1992. Nhân viên có quyền xem ảnh xác nhận ảnh rõ và thể hiện 14/03/1992, phương thức kiểm tra tài liệu đã đạt, không còn xung đột nhận diện khác. Trong tình huống, nhân viên có quyền sửa lớp OCR có dấu vết nhưng không có quyền tự thay ngày sinh đã duyệt. Khách hàng đồng thời ghi một địa chỉ liên hệ mới chưa được xử lý theo quy trình cập nhật liên hệ.

**Yêu cầu:** xác định lớp dữ liệu cần sửa, nội dung phải giữ, và hai kết quả riêng cần hiển thị cho người tiếp nhận. Viết một tiêu chí Given–When–Then để không dùng lỗi OCR làm thay đổi ngày sinh.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Sửa giá trị trích xuất thành 14/03/1992 theo quyền và quy trình đã nêu, lưu giá trị OCR ban đầu, tài liệu nguồn, người sửa, thời điểm và lý do. Không tạo yêu cầu đổi ngày sinh vì dữ kiện cho thấy hồ sơ khách hàng và tài liệu cùng một ngày, chỉ OCR sai. Không sửa tài liệu ảnh hoặc mất dấu vết của kết quả trích xuất cũ.

Hiển thị riêng: phần đối chiếu nhận diện không còn mâu thuẫn ngày sinh trong phạm vi đã kiểm tra; địa chỉ liên hệ mới còn chờ quy trình cập nhật. Không coi việc sửa OCR là chấp thuận địa chỉ mới.

Tiêu chí mẫu: **Given** OCR là 14/08/1992 nhưng tài liệu đã được người có quyền kiểm tra thể hiện 14/03/1992 và hồ sơ nền cũng là 14/03/1992; **When** hoàn tất sửa trích xuất; **Then** lưu lịch sử sửa lớp OCR và giữ nguyên ngày sinh đã duyệt của `KH-C/v4`, không phát sinh thay đổi ngày sinh ngầm.

</details>

### Bài 3. Hai tài liệu bổ sung và một kết quả trả muộn

**Dữ kiện:** Yêu cầu bổ sung `BS-B3` cho vai trò người được bảo hiểm của `APP-B3` đang chờ bản rõ của tài liệu `TL-X/v1`. Bản `TL-X/v2` được gửi lúc 09:00, đọc rõ và có ngày sinh khác giá trị đang khai. Lúc 09:05, khách hàng gửi lại đúng nội dung v2 qua kênh khác. Lúc 09:10, dịch vụ trả kết quả kiểm tra đã đạt cho v1, mã `KT-OLD`, nhưng phạm vi của kết quả chỉ là nội dung v1. Quy tắc bài yêu cầu giải quyết mâu thuẫn ngày sinh trước khi chốt danh tính.

**Yêu cầu:** lập bảng ba sự kiện, liên kết tài liệu và trạng thái. Có được đóng `BS-B3` và đánh dấu v2 đã đạt dựa trên `KT-OLD` không? Đề xuất nội dung thông báo nội bộ không kết luận gian lận.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

| Sự kiện | Ghi nhận đúng | Trạng thái cần giữ |
|---|---|---|
| Nhận v2 lúc 09:00 | Phiên bản mới của tài liệu trong đúng `BS-B3`; ghi khác biệt ngày sinh | Chờ kiểm tra v2 và làm rõ mâu thuẫn |
| Nhận lại lúc 09:05 | Sự kiện nhận mới tham chiếu cùng nội dung v2 | Không tạo tác vụ đối chiếu độc lập chỉ vì khác kênh |
| Nhận `KT-OLD` lúc 09:10 | Lưu vào yêu cầu kiểm tra v1 đúng mã và phạm vi | Không áp kết quả v1 cho v2 |

Không đóng yêu cầu bằng nhãn đã hoàn tất toàn bộ. Có thể ghi nhận vấn đề chất lượng ảnh đã giải quyết nhưng vấn đề nhận diện còn mở; cách tách tác vụ phải giữ được mối liên hệ và người chịu trách nhiệm. Không tự thay ngày sinh ở hồ sơ khách hàng hoặc ở tờ khai đã xác nhận.

Thông báo mẫu: “Đã nhận bản rõ `TL-X/v2`; giá trị ngày sinh khác thông tin khai hiện tại. Kết quả `KT-OLD` chỉ áp dụng v1. Cần kiểm tra v2 và làm rõ nguồn ngày sinh trước khi chốt đối chiếu; chưa có kết luận về nguyên nhân khác biệt.”

</details>

### Bài 4. Đổi giấy tờ không mở lại hạn mức

**Dữ kiện:** Sản phẩm chi phí y tế giả lập `SP-B4` có hạn mức dùng chung năm hợp đồng 80 triệu đồng theo phiên bản hiệu lực tại sự kiện, không có giới hạn phụ hay đồng chi trả khác trong bài. Đã trả 24 triệu, đang giữ hợp lệ 16 triệu cho hồ sơ khác. Hồ sơ `CL-B4` có chi phí được chấp nhận 34 triệu, khấu trừ sự kiện 4 triệu. Người được bảo hiểm đã thay tài liệu; quan hệ cũ–mới được xác minh là cùng mã `KH-D`. Một hồ sơ bổ sung `CL-B4-BS` chỉ gửi tài liệu mới, không có chi phí mới. Quy tắc bài tính khoản giữ khi xác định số còn phân bổ và chuyển giữ thành đã trả khi thực chi, không cộng trùng.

**Yêu cầu:** tính số còn phân bổ trước `CL-B4`, số có thể dành cho hồ sơ và số còn chưa phân bổ sau khi dành. Nêu cách xử lý `CL-B4-BS` và kết quả khi khoản giữ của `CL-B4` chuyển thành chi trả thành công.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

- Còn trước `CL-B4`: `80 − 24 − 16 = 40` triệu đồng.
- Sau khấu trừ: `max(34 − 4, 0) = 30` triệu đồng.
- Có thể dành: `min(30, 40) = 30` triệu đồng.
- Sau khi dành: khoản giữ tổng là `16 + 30 = 46` triệu; chưa phân bổ `80 − 24 − 46 = 10` triệu.
- `CL-B4-BS` chỉ bổ sung nhận diện, không tạo khoản giữ mới hoặc quỹ hạn mức mới cho `KH-D`.
- Khi thực chi thành công, chuyển khoản giữ 30 triệu của hồ sơ này thành đã trả: đã trả `24 + 30 = 54` triệu, còn khoản giữ khác 16 triệu, chưa phân bổ vẫn `80 − 54 − 16 = 10` triệu. Không giữ tiếp 30 triệu đã chuyển sang chi trả.
- Mọi phép tính chỉ theo dữ kiện sản phẩm giả lập. Việc nhận diện cùng người không thay thế thẩm định phạm vi chi phí hoặc cho phép áp dụng phiên bản quyền lợi muộn hơn.

</details>

### Bài 5. Thiết kế quyết định có thể bàn giao và không ghi đè đồng thời

**Dữ kiện:** `APP-B5/v3` đang gắn người được bảo hiểm với ứng viên `KH-E/v9`. Tài liệu mới `TL-E/v2` và bằng chứng liên hệ tài liệu đã được chấp nhận; người giao dịch được kiểm chứng và có quyền nộp yêu cầu theo quy trình bài. Không còn mâu thuẫn thuộc tính trên v9. Trong lúc người duyệt mở màn hình, bộ phận khác sửa ngày sinh bằng một quyết định đã được phê duyệt, tạo `KH-E/v10`. Yêu cầu hiện tại cũng có đề nghị đổi địa chỉ nhận thư nhưng chưa đủ thủ tục cập nhật. Quy tắc bài cấm ghi quyết định cuối lên nền cũ mà chưa kiểm tra ảnh hưởng của thay đổi mới.

Bốn nhánh cần thiết kế là **các biến thể độc lập**, không cộng dồn: (a) giả sử cập nhật v10 không xảy ra và nền vẫn v9; (b) diễn biến gốc đã có v10; (c) nền còn đúng nhưng tài liệu `TL-E/v2` bị thay bằng nội dung khác trước ghi, chưa được kiểm tra; (d) nền còn đúng, bằng chứng nhận diện không đổi và phần duy nhất còn chờ là địa chỉ. Quyền của người duyệt trong các nhánh là chốt nhận diện và quan hệ tài liệu, không bao gồm tự duyệt đổi địa chỉ.

**Yêu cầu:** thiết kế một mẫu đầu ra bàn giao tối thiểu tám trường và bảng quyết định cho bốn nhánh trên, nêu điều kiện cho phép hoặc giữ bước cùng việc chuyển xử lý. Viết ít nhất hai tiêu chí Given–When–Then và nêu hành động không được phép tự động thực hiện.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Mẫu bàn giao cần có: mã quyết định; mã/phiên bản yêu cầu; vai trò và mã khách hàng; phiên bản nền; danh sách phiên bản tài liệu; bằng chứng kiểm tra và thẩm quyền; kết luận/lý do; phạm vi cập nhật được duyệt; việc còn chờ; quy tắc/người/thời điểm chốt; bước tiếp theo và bộ phận nhận. Có thể nhiều hơn tám trường nếu giúp tách rõ phạm vi.

| Nhánh | Kết quả/hành động mẫu |
|---|---|
| Nền vẫn v9 và các điều kiện còn đúng | Có thể chốt trong thẩm quyền, lưu ảnh chụp quyết định và bằng chứng; địa chỉ vẫn tách riêng |
| Nền đã v10 | Không ghi đè; đọc phần thay đổi theo quyền, kiểm tra ảnh hưởng tới nhận diện và yêu cầu đang mở; ra quyết định mới trên nền phù hợp sau rà soát |
| Tài liệu đổi trước khi ghi | Kết quả cũ chỉ còn áp dụng đầu vào cũ; xác định phần cần kiểm tra lại, chưa tự gắn nhãn đạt cho phiên bản mới |
| Chỉ địa chỉ đang chờ, các điều kiện nhận diện khác đã hoàn tất trên nền đúng | Có thể chốt phần nhận diện theo quy tắc; chỉ rõ cập nhật địa chỉ chưa chấp thuận và nơi xử lý |

Tiêu chí 1: **Given** màn hình dùng v9 nhưng khách hàng hiện ở v10; **When** bấm chốt; **Then** không ghi đè, nêu cần rà soát thay đổi ngày sinh và giữ lịch sử dự thảo quyết định theo quy trình.

Tiêu chí 2: **Given** nhận diện đã đủ căn cứ trên phiên bản nền còn đúng nhưng địa chỉ chưa đủ thủ tục; **When** bàn giao; **Then** kết quả nêu rõ nhận diện hoàn tất trong phạm vi đó, địa chỉ hiện hành chưa đổi, tham chiếu yêu cầu cập nhật riêng còn mở.

Không tự sửa tờ khai đã ký, không tự thay phạm vi bảo hiểm/ngày hiệu lực, không đổi người được bảo hiểm, không gộp mã khách hàng hay duyệt quyền lợi chỉ để hoàn tất luồng nhận diện.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một tài liệu được OCR đọc đúng vẫn chưa đủ để kết luận danh tính và thẩm quyền giao dịch?
2. Trùng họ tên và số điện thoại có thể dùng vào việc gì, và không đủ cho quyết định nào?
3. Khi có giấy tờ mới, tại sao phải giữ liên hệ với giấy tờ lịch sử thay vì chỉ ghi đè số cũ?
4. Phân biệt gắn một yêu cầu với khách hàng, cập nhật thuộc tính và gộp hai mã khách hàng.
5. Trường hợp nào một tài liệu đã được chấp nhận nhưng hồ sơ tham gia vẫn cần chờ?
6. Tài liệu bổ sung nhận diện và một yêu cầu quyền lợi mới khác nhau ở đâu khi dùng chung hạn mức?
7. Một kết quả kiểm tra trả muộn cần gắn với những tham chiếu nào để không áp nhầm?
8. Cần làm gì khi phiên bản khách hàng thay đổi trước lúc người duyệt lưu kết luận?

<details>
<summary>Gợi ý tự đối chiếu tám câu hỏi</summary>

1. OCR là lớp trích xuất. Còn phải kiểm tra bằng chứng, liên hệ người giao dịch với danh tính và quyền thực hiện hành động cụ thể. Mỗi lớp có phạm vi và kết quả riêng.
2. Có thể tìm hoặc sắp xếp ứng viên theo quy tắc; không đủ để tự nối hợp đồng, cấp quyền xem hồ sơ, gộp khách hàng hoặc chấp thuận chi trả.
3. Để tìm đúng người bằng thông tin lịch sử, giải thích các giao dịch cũ và tránh tạo khách hàng/quỹ hạn mức mới. Việc lưu lịch sử không biến tài liệu cũ thành còn được chấp nhận cho giao dịch hiện tại.
4. Gắn yêu cầu chọn đúng chủ thể cho một vai trò; cập nhật thuộc tính sửa thông tin trong phạm vi đã duyệt; gộp mã ảnh hưởng nhiều lịch sử và quan hệ nên cần quy trình tác động riêng.
5. Khi còn thiếu tờ khai khác, chưa kiểm chứng người nộp/thẩm quyền, còn xung đột chưa giải quyết hoặc điều kiện của bước tiếp theo chưa đạt. Không suy từ trạng thái một tài liệu ra toàn bộ hồ sơ đã duyệt.
6. Bổ sung chỉ giải quyết vấn đề của yêu cầu đã có, không tự tạo chi phí/sự kiện hoặc khoản giữ mới. Yêu cầu mới cần được phân loại theo sự kiện, chi phí và quy tắc sản phẩm; cả hai vẫn phải nối đúng chủ thể và quỹ hạn mức.
7. Mã yêu cầu kiểm tra, mã/phiên bản tài liệu, chủ thể, phạm vi thuộc tính và thời điểm liên quan. Không dùng kết quả của một phiên bản cho bản mới đã đổi nội dung.
8. Chặn ghi đè, kiểm tra phần thay đổi và ảnh hưởng theo quyền, rà soát lại kết luận trên nền phù hợp. Giữ lịch sử quyết định thay vì im lặng thay phiên bản trong bản ghi bàn giao.

</details>

## 15. Checklist trước khi bàn giao kết quả đối chiếu

- [ ] Đã xác định đúng yêu cầu, phiên bản, sản phẩm và hành động cần tiếp tục.
- [ ] Đã tách người giao dịch với người trên tài liệu và các vai trò trong hồ sơ bảo hiểm.
- [ ] Mỗi tài liệu có chủ thể, phiên bản, nguồn và phạm vi sử dụng rõ.
- [ ] Giá trị gốc, OCR, dữ liệu khai và dữ liệu được duyệt không bị trộn thành một trường không có lịch sử.
- [ ] Quy tắc chuẩn hóa chỉ phục vụ đúng mục đích, không tự quyết định cùng người.
- [ ] Danh sách ứng viên và lý do chọn/không chọn còn truy vết được.
- [ ] Tài liệu mới–cũ đã có căn cứ liên hệ nếu kết luận yêu cầu căn cứ đó.
- [ ] Mọi mâu thuẫn trọng yếu ảnh hưởng bước sắp thực hiện đã được giải quyết hoặc giữ bước rõ lý do.
- [ ] Kết quả kiểm tra tài liệu và người giao dịch có đúng phạm vi của yêu cầu hiện tại.
- [ ] Quyền thay đổi thuộc tính, vai trò hoặc hợp đồng đã được xem xét riêng.
- [ ] Yêu cầu bổ sung nêu đúng phần thiếu, không bắt gửi lại toàn bộ vô cớ.
- [ ] Tài liệu/yêu cầu trùng được liên kết, không tạo tác vụ hay khoản giữ lặp.
- [ ] Kết quả trả muộn chỉ áp dụng đúng đầu vào đã được kiểm tra.
- [ ] Phiên bản nền được kiểm tra lại trước khi ghi, không ghi đè cập nhật đồng thời.
- [ ] Bản bàn giao nói rõ điều được tiếp tục và điều chưa được suy ra.
- [ ] Cập nhật nhận diện không xóa ảnh chụp hợp đồng hoặc thay quyền lợi tại ngày sự kiện.
- [ ] Nếu có liên quan quyền lợi, đã chuyển đúng đầu mối kiểm tra phiên bản, khấu trừ và quỹ hạn mức theo sản phẩm.
- [ ] Bằng chứng được tham chiếu và bảo vệ theo nhiệm vụ, không lộ toàn bộ dữ liệu các ứng viên.

## 16. Tài liệu tham khảo và cách sử dụng

1. [NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/): tham khảo cách tách các lớp xác lập, kiểm tra và xác minh danh tính, cùng ranh giới với quyết định hưởng dịch vụ. Không dùng để tự tuyên bố một quy trình bảo hiểm đáp ứng NIST hoặc để thay quy định áp dụng tại Việt Nam.
2. [Prudential Việt Nam — Thông báo về việc cập nhật căn cước theo luật căn cước, ngày 24/12/2024](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-va-chinh-sach/thong-tin-moi/thong-bao-ve-viec-cap-nhat-can-cuoc-cong-dan-theo-luat-can-cuoc/): ví dụ công bố của một doanh nghiệp về cập nhật nhận diện cho các vai trò bảo hiểm. Kênh và hướng dẫn trong thông báo có tính thời điểm; không phải yêu cầu chung cho mọi doanh nghiệp.
3. [Prudential Việt Nam — Thông báo quan trọng: Cập nhật thông tin khách hàng, ngày 20/10/2026](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-va-chinh-sach/thong-tin-moi/cap-nhat-thong-tin-khach-hang/): tham khảo việc phân nhóm thông tin cần cập nhật và phương thức theo nhóm. Không suy ra rằng mọi thay đổi được duyệt tự động sau khi tải một tài liệu.

Các nguồn trên được kiểm tra ngày 17/12/2026. Mô hình dữ liệu, trạng thái, bảng quyết định và các phép tính trong bài là thiết kế học tập tự xây dựng; phải được đối chiếu với điều khoản sản phẩm, quy trình và yêu cầu pháp lý thực tế trước khi dùng trong vận hành.

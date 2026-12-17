# Luân chuyển secret, chứng chỉ và thông tin truy cập

> **Trọng tâm bài học:** phân biệt hồ sơ đủ điều kiện rà soát giai đoạn hai phiên bản với hồ sơ đủ căn cứ đề nghị kết thúc chuyển tiếp. **Nguyên tắc cốt lõi:** mỗi quyết định phải gắn với đúng phạm vi, cặp phiên bản, bằng chứng và phê duyệt riêng; cờ đạt không cấp quyền thực hiện thay đổi hay tự kéo dài chồng lấp.

## Mục tiêu học tập

- Phân biệt luân chuyển theo kế hoạch, gia hạn chứng chỉ, vô hiệu hóa quyền truy cập và xử lý nghi ngờ lộ lọt.
- Lập hồ sơ phê duyệt không chứa dữ liệu bí mật.
- Giải thích điều kiện để hai phiên bản cùng sẵn sàng trong một giai đoạn có giới hạn.
- Xác định bằng chứng còn thiếu trước khi đề nghị vô hiệu hóa phiên bản cũ.
- Suy luận hai cờ kết quả của mô hình Python thuần túy đánh giá tính đầy đủ của hồ sơ giả lập.

## Bối cảnh và giới hạn của bài học

Trong vận hành ứng dụng Python, luân chuyển không chỉ là có một phiên bản mới. Đội vận hành còn phải biết ai được phê duyệt thay đổi, thành phần nào đã sẵn sàng, bằng chứng nào cho phép kết thúc giai đoạn chuyển tiếp và ai chịu trách nhiệm xác nhận hoàn tất. Một dịch vụ web vẫn trả lời bình thường chưa chứng minh công cụ dòng lệnh, tác vụ nền và công việc bảo trì của cùng ứng dụng đã chuyển sang phiên bản mới.

Bài này thuộc phần **Vận hành và bảo trì** của **PYTHON_APPLICATION_DEVELOPMENT**. Phạm vi là quản trị thay đổi phòng vệ cho ứng dụng Python từ công cụ dòng lệnh đến dịch vụ web, có cơ sở dữ liệu, API, tác vụ nền và máy chủ WSGI hoặc ASGI.

**Giới hạn thực hành:** toàn bộ tình huống là hồ sơ tổng hợp tĩnh, do nhóm học tập sở hữu. Dữ liệu chỉ có nhãn phiên bản, cờ xác nhận và cờ hiện diện của phê duyệt/bằng chứng. Không có giá trị secret, chuỗi xác thực, vật liệu khóa, nội dung chứng chỉ, tài khoản thật, đường dẫn tệp hay địa chỉ dịch vụ để thao tác. Không thu thập, đọc, hiển thị hoặc thử sử dụng bất kỳ thông tin truy cập nào. Không có lệnh cấp, đổi, thu hồi, nạp lại hay triển khai chứng chỉ hoặc thông tin xác thực. Không liên hệ bên thứ ba và không tự động hóa luân chuyển trực tiếp.

Mô hình dưới đây phục vụ thảo luận và rà soát hồ sơ, không phải công cụ điều khiển hệ thống. Kết quả “đủ hồ sơ để rà soát” không phải quyền thực hiện thay đổi.

## 1. Đặt đúng tên cho từng quyết định

### 1.1. Những khái niệm không nên gộp chung

| Khái niệm | Câu hỏi quản trị cần trả lời | Điều không được suy ra |
|---|---|---|
| Secret | Đối tượng bí mật thuộc trách nhiệm của ai, được dùng cho mục đích gì? | Người rà soát cần xem giá trị của nó |
| Thông tin truy cập | Danh tính và quyền liên quan có còn đúng phạm vi được duyệt không? | Có phiên bản mới là quyền cũ đã hết hiệu lực |
| Chứng chỉ | Hồ sơ về danh tính, thời hạn và sự chấp nhận của bên sử dụng đã được rà soát chưa? | Có chứng chỉ mới là mọi thành phần đã sử dụng nó |
| Luân chuyển | Việc sử dụng đã chuyển từ phiên bản cũ sang phiên bản mới theo kế hoạch nào? | Chỉ thay nhãn cấu hình là hoàn tất |
| Gia hạn | Vấn đề thời hạn đã được xử lý theo chính sách nào? | Gia hạn đồng nghĩa đã thay vật liệu khóa hoặc xử lý lộ lọt |
| Vô hiệu hóa | Quyền sử dụng phiên bản cũ đã bị chấm dứt ở phạm vi có thẩm quyền nào? | Xóa một bản sao trong ứng dụng đã chấm dứt mọi quyền liên quan |
| Lưu hồ sơ | Bằng chứng về quyết định có còn tra cứu được không? | Phải lưu kèm giá trị bí mật để có thể kiểm toán |

Ở mức khái niệm, chứng chỉ X.509 gắn danh tính với khóa công khai; nó không phải khóa riêng. RFC 5280 mô tả thời hạn chứng chỉ bằng `notBefore` và `notAfter`, đồng thời có nội dung riêng về thu hồi và kiểm tra đường dẫn chứng thực. Vì vậy, còn trong thời hạn không tự nó chứng minh toàn bộ điều kiện chấp nhận đã đạt. Bài này chỉ dùng cờ xác nhận hồ sơ, không phân tích chứng chỉ. [Nguồn: RFC 5280, mục 3.1, 3.3, 4.1.2.5 và 6](https://www.rfc-editor.org/rfc/rfc5280.html).

### 1.2. Luân chuyển định kỳ khác xử lý sự cố

Với thay đổi theo kế hoạch, tổ chức có thể cho phép một khoảng chuyển tiếp nếu nền tảng và chính sách hỗ trợ. Với nghi ngờ lộ lọt, không được mặc định tiếp tục giữ phiên bản cũ hoạt động chỉ để bảo toàn sự tiện lợi của kế hoạch. Hồ sơ phải chuyển sang quy trình ứng phó đã được tổ chức phê duyệt, với người chịu trách nhiệm về cả an toàn và ảnh hưởng dịch vụ.

Trong bài học, cờ xác nhận “không có lệnh giữ do sự cố” chỉ là điều kiện của **luồng định kỳ**. Nếu điều kiện này không được xác nhận, mô hình dừng đánh giá luồng định kỳ. Điều đó không có nghĩa trì hoãn ứng phó hay chờ thu thập đủ bộ hồ sơ định kỳ mới xử lý sự cố. Bài không mô phỏng các thao tác ứng phó.

Không áp đặt một chu kỳ chung cho mọi đối tượng. NIST SP 800-57 Part 1 Revision 5 bàn về thời gian được phép sử dụng khóa theo loại, mục đích và rủi ro. Chính sách cho khóa mật mã không thể được sao chép nguyên xi thành lịch đổi mọi thông tin truy cập của ứng dụng. Ở đây chỉ ghi nhận rằng việc rà soát chính sách vòng đời đã có mặt trong hồ sơ; không đặt số ngày hay cấu hình mật mã. [Nguồn: NIST SP 800-57 Part 1 Rev. 5, mục 5.3](https://nvlpubs.nist.gov/nistpubs/specialpublications/nist.sp.800-57pt1r5.pdf).

## 2. Hồ sơ thay đổi phải đi trước quyết định

### 2.1. Phân công trách nhiệm, không chia sẻ giá trị

Một mô hình quản trị dùng cho lớp học có các vai trò sau:

| Vai trò | Trách nhiệm trong hồ sơ | Không đồng nghĩa với |
|---|---|---|
| Chủ sở hữu ứng dụng | Xác nhận phạm vi ảnh hưởng và tiêu chí chấp nhận dịch vụ | Tự phê duyệt mọi quyết định an ninh |
| Chủ sở hữu nền tảng | Xác nhận khả năng hỗ trợ chuyển tiếp và giới hạn của nền tảng | Chỉ cần xác nhận kho lưu trữ đã thay đổi |
| Người rà soát an toàn | Rà soát quyền, thời hạn chuyển tiếp, điều kiện dừng và phục hồi | Cần đọc dữ liệu bí mật |
| Người thực hiện được ủy quyền | Chịu trách nhiệm theo quy trình vận hành riêng của tổ chức | Có quyền bỏ qua phê duyệt khi gặp lỗi |
| Người xác nhận độc lập | Đối chiếu bằng chứng với đúng phạm vi và cặp phiên bản | Chỉ lặp lại lời xác nhận của người thực hiện |

Đây là phân công sư phạm, không phải yêu cầu rằng mọi tổ chức phải dùng đúng tên vai trò này. Điều quan trọng là tránh một người vừa tự thay đổi, vừa tự đặt mọi cờ thành đạt, vừa tự tuyên bố hoàn tất mà không có cơ chế kiểm tra độc lập.

### 2.2. Hồ sơ tối thiểu cần trả lời những gì?

Trước khi xem xét chuyển tiếp, cần có xác nhận về:

- Quyền sở hữu và quyền tiến hành thay đổi đối với phạm vi do tổ chức quản lý.
- Đúng cặp nhãn phiên bản cũ/mới và đúng phạm vi sử dụng.
- Danh sách nhóm thành phần tiêu thụ đã được rà soát đầy đủ.
- Chính sách hiện hành về thời hạn, quyền và khoảng chuyển tiếp đã được rà soát.
- Tiêu chí sẵn sàng, tiêu chí dừng, điều kiện phục hồi và người ra quyết định.
- Phê duyệt riêng cho kết thúc chuyển tiếp và kế hoạch xác nhận sau thay đổi.

Trong bài tập, các nội dung này được rút gọn thành cờ xác nhận. Ví dụ, `version_binding_present: True` chỉ nói rằng **hồ sơ tổng hợp có xác nhận ràng buộc phê duyệt với đúng cặp nhãn**. Nó không xác thực người ký, không chứng minh chữ ký và không cấp quyền cho phần mềm thực hiện bất cứ việc gì.

Một phê duyệt cũ không tự động áp dụng cho cặp phiên bản mới. Nếu phạm vi hoặc nhãn phiên bản thay đổi, phải xem lại tính phù hợp của phê duyệt. Không được lấy việc “đã từng luân chuyển thành công” làm bằng chứng cho lần thay đổi hiện tại.

### 2.3. Tách hiện diện, sẵn sàng và hiệu lực

Ba câu sau mô tả ba điều khác nhau:

1. “Có hồ sơ về phiên bản mới.”
2. “Có xác nhận phiên bản mới đáp ứng tiêu chí sẵn sàng.”
3. “Có xác nhận các nhóm thành phần thuộc phạm vi đã sử dụng phiên bản mới theo tiêu chí được duyệt.”

Câu thứ nhất không đủ để suy ra hai câu còn lại. Tương tự, có bản sao phiên bản cũ không nói lên nó còn được phép sử dụng, và không thấy hoạt động trong một nguồn quan sát không chứng minh nó không còn được dùng ở mọi nơi.

Để tránh nhập nhằng, bài dùng hậu tố `present` cho sự hiện diện của hồ sơ và `attested` hoặc `confirmed` cho việc hồ sơ có lời xác nhận tương ứng. Tất cả vẫn là dữ liệu giả lập. Ngoài thực tế, chất lượng và phạm vi bằng chứng mới quyết định một lời xác nhận có đáng tin hay không.

## 3. Bao phủ toàn bộ ứng dụng Python, không chỉ luồng web

Giả sử nhóm học tập sở hữu một ứng dụng Python tổng hợp. Ứng dụng có công cụ dòng lệnh, dịch vụ web, tác vụ nền và công việc bảo trì. Không có hệ thống thật nào nằm sau mô hình này.

| Nhóm thành phần | Câu hỏi rà soát bằng chứng | Rủi ro quản trị khi bỏ sót |
|---|---|---|
| Công cụ dòng lệnh | Hồ sơ có bao phủ cả công việc ít chạy và người phụ trách của nó không? | Chỉ phát hiện phụ thuộc cũ khi có nhu cầu sử dụng lại |
| Tiến trình web WSGI hoặc ASGI | Xác nhận có bao phủ mọi nhóm tiến trình thuộc phạm vi không? | Kết luận từ một nhóm đang khỏe sang toàn bộ dịch vụ |
| Tác vụ nền | Hồ sơ có xét công việc đang chờ, công việc dài và công việc được thử lại không? | Chỉ kiểm tra thời điểm yên tĩnh rồi bỏ sót công việc đến muộn |
| Thành phần dùng cơ sở dữ liệu | Bằng chứng có phân biệt hoạt động sẵn có với khả năng sử dụng phiên bản mới theo tiêu chí đã duyệt không? | Hoạt động đang tiếp diễn che khuất phụ thuộc chưa được rà soát |
| Thành phần gọi API | Chủ sở hữu và phạm vi quyền đã được xác nhận riêng chưa? | Có thể đánh đồng thành công của một chức năng với mọi quyền cần thiết |
| Lớp chịu trách nhiệm TLS | Có xác nhận đúng lớp chịu trách nhiệm và đúng nhóm bên sử dụng không? | Gán nhầm trách nhiệm chứng chỉ cho mã ứng dụng |
| Công việc đóng gói và phát hành | Hồ sơ có xác nhận gói phát hành không chứa dữ liệu bí mật không? | Biến đầu ra phát hành thành một bản sao thông tin truy cập |

Không suy ra cơ chế xử lý chứng chỉ từ việc ứng dụng dùng WSGI hay ASGI. Đó là câu hỏi về ranh giới triển khai phải được chủ sở hữu xác nhận. Bài không hướng dẫn thay cấu hình máy chủ, kiểm tra kết nối hay nạp lại tiến trình.

Quản lý môi trường và phụ thuộc cũng liên quan đến quản trị thay đổi: khi đổi gói phụ thuộc đồng thời với đổi phiên bản thông tin truy cập, việc giải thích bằng chứng trở nên khó hơn. Hồ sơ cần nêu rõ phạm vi thay đổi đã được rà soát, thay vì để một phê duyệt hẹp bị hiểu thành cho phép cả thay đổi ứng dụng lẫn hạ tầng. Đây là nguyên tắc giới hạn phạm vi của mô hình, không phải hướng dẫn triển khai.

## 4. Cổng hai phiên bản cùng sẵn sàng

### 4.1. “Dual availability” không phải bật mọi thứ vô thời hạn

Trong bài, **hai phiên bản cùng sẵn sàng** nghĩa là hồ sơ xác nhận phiên bản cũ và mới đủ điều kiện tham gia giai đoạn chuyển tiếp đã được duyệt. Nó không có nghĩa mọi thành phần phải dùng cả hai, không phải gửi thử hai thông tin truy cập cho mỗi yêu cầu và không phải cơ chế tự tìm phiên bản nào còn dùng được.

Khả năng hỗ trợ đồng thời là điều kiện phải được xác nhận, không phải giả định mặc định. Nếu nền tảng hoặc chính sách không cho phép, không được cưỡng ép mô hình này lên hệ thống. Nhóm chịu trách nhiệm phải dùng một kế hoạch khác đã được phê duyệt; bài học không cung cấp cách vượt giới hạn đó.

OWASP phân biệt mô hình chuyển tiếp có hai thông tin truy cập đồng thời với trường hợp chỉ hỗ trợ một thông tin truy cập đang hoạt động. Với mô hình đồng thời được hỗ trợ, khoảng chồng lấp cần có giới hạn và việc kết thúc gắn với hoàn thành chuyển đổi. Ở đây chỉ học các cổng phê duyệt, không triển khai các cơ chế luân chuyển mà tài liệu nguồn mô tả. [Nguồn: OWASP Secrets Management Cheat Sheet, mục 2.4.1](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html#241-architectural-patterns-for-automated-rotation).

### 4.2. Điều kiện để hồ sơ có thể được đưa ra rà soát

Cổng hai phiên bản yêu cầu đồng thời:

- Hồ sơ chung về sở hữu, phạm vi, rà soát độc lập và ràng buộc phiên bản đã đầy đủ.
- Có xác nhận bằng chứng còn phù hợp với thay đổi đang xét.
- Không có lệnh giữ của luồng ứng phó sự cố đối với thay đổi định kỳ này.
- Có xác nhận hiện diện và đủ điều kiện sử dụng của cả hai phiên bản ở mức hồ sơ. Hiện diện không thay thế điều kiện về thời hạn hoặc quyết định an toàn; không coi một phiên bản hết hạn hay không còn được phép dùng là sẵn sàng.
- Có xác nhận nền tảng và chính sách cho phép giai đoạn đồng thời.
- Có phê duyệt khoảng chuyển tiếp có giới hạn, cùng trách nhiệm xử lý khi chưa thể kết thúc.
- Có xác nhận sẵn sàng của phiên bản mới và rà soát phương án phục hồi.

Không điền thời hạn chuyển tiếp bằng một con số tùy ý chỉ để đóng hồ sơ. Trong thực tế, giới hạn phải xét chính sách, thời hạn hợp lệ và các nhóm công việc trong phạm vi. Trong bài tập, chỉ có cờ cho biết phê duyệt giới hạn đó đã hiện diện; không có mốc thời gian thật.

Nếu thiếu bất kỳ điều kiện nào, kết quả là **chưa đủ hồ sơ để rà soát cổng này**. Kết quả đó không yêu cầu thực hiện thay đổi, cũng không cho phép tự gia hạn chuyển tiếp.

### 4.3. Sơ đồ đọc hồ sơ qua hai cổng

```mermaid
flowchart TD
    A["Hồ sơ nhãn và cờ tổng hợp"] --> B{"Đúng mẫu cố định?"}
    B -- Không --> X["Chưa đủ hồ sơ cho cả hai cổng"]
    B -- Có --> C{"Nhóm COMMON và DUAL đều đạt?"}
    C -- Không --> X
    C -- Có --> D["Đủ hồ sơ rà soát cổng đồng thời"]
    D --> E{"Nhóm CLOSE đều đạt?"}
    E -- Không --> F["Chưa đủ hồ sơ cho cổng kết thúc"]
    E -- Có --> G["Đủ hồ sơ rà soát cổng kết thúc"]
```

Ba nhóm cờ được định nghĩa ở sản phẩm mẫu phần 6. Sơ đồ chỉ thể hiện phép đọc hồ sơ trước quyết định: mọi nút kết thúc đều là kết luận rà soát, không có nút thực hiện thay đổi. Nhánh đạt cổng đồng thời vẫn có thể dừng ở cổng kết thúc vì thiếu bằng chứng hoặc phê duyệt bổ sung.

## 5. Cổng đề nghị vô hiệu hóa phiên bản cũ

### 5.1. Đây là quyết định riêng, không phải hệ quả tự động

Có đủ điều kiện thảo luận giai đoạn đồng thời chưa đủ để đề nghị vô hiệu hóa phiên bản cũ. Cổng thứ hai cần bằng chứng bổ sung về phạm vi chuyển đổi và phê duyệt kết thúc.

| Điều kiện bổ sung | Ý nghĩa trong hồ sơ giả lập | Không đủ nếu chỉ có |
|---|---|---|
| Bao phủ thành phần tiêu thụ | Có xác nhận mọi nhóm thuộc phạm vi đã được xét | Một dịch vụ đại diện hoạt động bình thường |
| Sử dụng phiên bản mới | Có xác nhận tiêu chí sử dụng phiên bản mới đã đạt | Chỉ có cờ hiện diện phiên bản mới |
| Không còn phụ thuộc phiên bản cũ trong phạm vi được duyệt | Có lời xác nhận dựa trên bằng chứng phù hợp | Không thấy lỗi hoặc không thấy hoạt động ở một nguồn |
| Rà soát công việc đến muộn | Có xác nhận về công việc ít chạy, đang chờ, dài hoặc thử lại | Chỉ có bằng chứng của luồng web thường xuyên |
| Phê duyệt vô hiệu hóa cũ | Có phê duyệt riêng cho đúng cặp nhãn và phạm vi | Phê duyệt mở đầu chuyển tiếp |
| Kế hoạch xác nhận sau thay đổi | Có người chịu trách nhiệm và tiêu chí đóng hồ sơ | Dừng theo dõi ngay sau quyết định |

“Không còn phụ thuộc” phải được hiểu trong phạm vi đã được chủ sở hữu phê duyệt. Không có bằng chứng thì giữ trạng thái chưa xác nhận, thay vì diễn giải khoảng trống quan sát thành thành công. Bài không yêu cầu thử dùng phiên bản cũ để chứng minh điều gì.

### 5.2. Trước và sau khi kết thúc là hai loại hồ sơ

Mô hình Python ở phần sau chỉ đánh giá **hồ sơ trước quyết định** của một thay đổi định kỳ có giai đoạn đồng thời. Nó không dùng để xác nhận thay đổi đã xảy ra.

Sau một thay đổi do người có thẩm quyền xử lý bằng quy trình riêng, hồ sơ hoàn tất phải có xác nhận kết quả trong phạm vi liên quan và người chịu trách nhiệm đóng hồ sơ. Không được suy ra kết quả sau thay đổi từ phê duyệt trước thay đổi. Cũng không được sửa ngược hồ sơ cũ để làm như điều kiện đã đạt từ đầu.

Cần phân biệt vô hiệu hóa quyền sử dụng với xử lý các bản sao và yêu cầu lưu giữ. Đặc biệt, việc quản lý khóa dùng cho dữ liệu lịch sử có trách nhiệm vòng đời riêng; bài này không hướng dẫn xóa, hủy, khôi phục hay thao tác khóa. Không dùng một cờ “xong” chung để bỏ qua việc rà soát trách nhiệm đó.

### 5.3. Phục hồi có ranh giới

Hồ sơ phục hồi phải nói rõ ai được quyết định và điều kiện nào còn hợp lệ. “Quay lại phiên bản cũ” không phải lựa chọn mặc định nếu phiên bản đó không còn đủ điều kiện, đã bị vô hiệu hóa hoặc liên quan đến nghi ngờ lộ lọt. Không giả định một quyết định vô hiệu hóa luôn có thể đảo ngược.

Trong phạm vi bài, `recovery_review_present` chỉ xác nhận việc rà soát phương án phục hồi đã được ghi nhận. Nó không cam kết phiên bản cũ luôn sẵn dùng, không chứa cách khôi phục quyền và không cho phép bỏ qua chính sách an toàn để giữ dịch vụ hoạt động.

## 6. Sản phẩm mẫu: mô hình Python chỉ đánh giá hồ sơ tổng hợp tĩnh

**Kịch bản đầu-cuối:** nhóm học tập rà soát hồ sơ của ứng dụng giả lập ở phần 3, bao phủ công cụ dòng lệnh, web, tác vụ nền và bảo trì. Đầu vào là đúng hai nhãn cố định cùng 20 cờ Boolean; mọi cờ đạt trừ `old_unused_attested=False`. Đầu ra cần có hai cờ kết quả và phiếu kết luận giải thích vì sao chưa đủ hồ sơ kết thúc, dù đã có phê duyệt riêng.

Sản phẩm đầy đủ gồm định nghĩa mô hình ở phần 6.2, hồ sơ tĩnh và kết quả dự kiến ở phần 6.3, cùng phiếu kết luận ở phần 6.5. Người học đối chiếu bằng đọc mã; không chạy mô hình hay kết nối nó với nguồn dữ liệu hoặc dịch vụ nào.

### 6.1. Quy ước dữ liệu

Mô hình sử dụng hai nhãn duy nhất: `revision-old` và `revision-new`. Chúng là nhãn học tập, không phải giá trị xác thực, số sê-ri, dấu vân tay hay định danh hệ thống. Các trường còn lại là Boolean. Không có đầu vào từ tệp, biến môi trường, mạng hay người sử dụng.

Ý nghĩa nhóm cờ:

| Nhóm | Vai trò |
|---|---|
| `COMMON_FLAGS` | Hồ sơ sở hữu, phạm vi, rà soát độc lập, ràng buộc phiên bản và điều kiện của luồng định kỳ |
| `DUAL_FLAGS` | Hồ sơ về hiện diện, đủ điều kiện sử dụng, hỗ trợ đồng thời, giới hạn chuyển tiếp, sẵn sàng và phục hồi |
| `CLOSE_FLAGS` | Hồ sơ bổ sung trước khi đưa đề nghị vô hiệu hóa cũ ra rà soát |

Mỗi cờ `True` trong ví dụ chỉ có nghĩa hồ sơ tổng hợp **khai báo có xác nhận tương ứng**. Hàm không thể chứng minh lời khai đúng. Để mô hình này trở thành bộ điều khiển thật sẽ cần những cơ chế khác hoàn toàn; việc kết nối hoặc mở rộng nó theo hướng đó nằm ngoài bài học.

### 6.2. Hàm thuần túy, không có thao tác thông tin truy cập

Đoạn mã được trình bày theo cú pháp Python 3.12. Nó chỉ tính hai cờ kết quả trong bộ nhớ và không in hồ sơ. Kết quả đều là điều kiện để **người có trách nhiệm tiếp tục rà soát**, không phải sự cho phép thực hiện hành động.

```python
COMMON_FLAGS = (
    "ownership_approval_present",
    "scope_approval_present",
    "independent_review_present",
    "version_binding_present",
    "evidence_current_confirmed",
    "no_incident_hold_confirmed",
)

DUAL_FLAGS = (
    "old_presence_attested",
    "new_presence_attested",
    "old_eligibility_attested",
    "new_eligibility_attested",
    "dual_support_attested",
    "bounded_overlap_approval_present",
    "new_readiness_attested",
    "recovery_review_present",
)

CLOSE_FLAGS = (
    "consumer_coverage_attested",
    "new_use_attested",
    "old_unused_attested",
    "delayed_work_review_present",
    "disable_old_approval_present",
    "postchange_review_plan_present",
)

ALL_FLAGS = COMMON_FLAGS + DUAL_FLAGS + CLOSE_FLAGS
EXPECTED_FIELDS = {"old_version", "new_version"} | set(ALL_FLAGS)


def review_readiness(record):
    # Chỉ dành cho dict tổng hợp tĩnh trong bài học.
    blocked = {
        "dual_review_ready": False,
        "disable_old_review_ready": False,
    }
    if type(record) is not dict:
        return blocked
    if set(record) != EXPECTED_FIELDS:
        return blocked
    if type(record["old_version"]) is not str:
        return blocked
    if type(record["new_version"]) is not str:
        return blocked
    if record["old_version"] != "revision-old":
        return blocked
    if record["new_version"] != "revision-new":
        return blocked
    if any(type(record[name]) is not bool for name in ALL_FLAGS):
        return blocked

    common_ready = all(record[name] for name in COMMON_FLAGS)
    dual_ready = common_ready and all(record[name] for name in DUAL_FLAGS)
    close_ready = dual_ready and all(record[name] for name in CLOSE_FLAGS)

    return {
        "dual_review_ready": dual_ready,
        "disable_old_review_ready": close_ready,
    }
```

Thiết kế có ba điểm đáng chú ý:

- Danh sách cổng được cố định trong đoạn mã học tập, không lấy từ hồ sơ. Vì vậy một hồ sơ không thể tự bỏ tên điều kiện để làm cho kết quả dễ đạt hơn.
- Thiếu trường, thừa trường, sai nhãn hoặc sai kiểu đều làm cả hai kết quả thành `False`. Quy tắc này chủ ý bảo thủ để tránh diễn giải dữ liệu không đúng mẫu; nó không phải xác thực an toàn cho đầu vào không tin cậy.
- Cổng thứ hai phụ thuộc cổng thứ nhất. Trong mô hình **trước quyết định** này, không thể có `disable_old_review_ready=True` khi `dual_review_ready=False`. Không áp dụng quan hệ đó cho một hồ sơ sau thay đổi, khi phiên bản cũ có thể đã không còn hiện diện.

Theo tài liệu Python 3.12, `all()` trả về `True` cả khi iterable rỗng. Vì vậy bài dùng các nhóm điều kiện cố định, không rỗng. `bool()` chuyển đổi theo quy tắc truth-value, không phải bộ phân tích trạng thái phê duyệt. Bài kiểm tra đúng kiểu `bool` thay vì chuyển dữ liệu tùy ý sang Boolean. [Nguồn: Python 3.12, Built-in Functions, `all()` và `bool()`](https://docs.python.org/3.12/library/functions.html).

### 6.3. Hồ sơ mẫu và kết quả để đối chiếu bằng đọc mã

Hồ sơ sau cố ý có một xác nhận chưa đạt. Không có dữ liệu bí mật bị lược bằng dấu sao; hoàn toàn không có trường dành cho dữ liệu bí mật.

```python
synthetic_record = {
    "old_version": "revision-old",
    "new_version": "revision-new",
    "ownership_approval_present": True,
    "scope_approval_present": True,
    "independent_review_present": True,
    "version_binding_present": True,
    "evidence_current_confirmed": True,
    "no_incident_hold_confirmed": True,
    "old_presence_attested": True,
    "new_presence_attested": True,
    "old_eligibility_attested": True,
    "new_eligibility_attested": True,
    "dual_support_attested": True,
    "bounded_overlap_approval_present": True,
    "new_readiness_attested": True,
    "recovery_review_present": True,
    "consumer_coverage_attested": True,
    "new_use_attested": True,
    "old_unused_attested": False,
    "delayed_work_review_present": True,
    "disable_old_approval_present": True,
    "postchange_review_plan_present": True,
}
```

Đọc theo các nhóm điều kiện, kết quả dự kiến của `review_readiness(synthetic_record)` là:

```python
{
    "dual_review_ready": True,
    "disable_old_review_ready": False,
}
```

Có sẵn phê duyệt đề nghị vô hiệu hóa cũ không bù được việc thiếu xác nhận không còn phụ thuộc cũ. Cần trả hồ sơ cho người chịu trách nhiệm xác minh bằng chứng theo quy trình đã duyệt. Không sửa cờ để có kết quả đẹp và không coi bảng kết quả là lệnh tác động hệ thống.

### 6.4. Các ca đối chiếu độc lập

Mỗi dòng dưới đây là một hồ sơ tổng hợp riêng. Trừ điều kiện được nêu, giả định mọi điều kiện còn lại có xác nhận đạt và đúng mẫu. Không cộng dồn thay đổi giữa các dòng.

| Điều kiện của hồ sơ | `dual_review_ready` | `disable_old_review_ready` | Cách giải thích |
|---|---|---|---|
| Mọi nhóm điều kiện đều đạt | `True` | `True` | Chỉ đủ hồ sơ để tiếp tục rà soát hai quyết định |
| `new_presence_attested=False` | `False` | `False` | Hiện diện của phiên bản mới chưa được xác nhận |
| `old_eligibility_attested=False` | `False` | `False` | Có mặt không đồng nghĩa còn đủ điều kiện sử dụng |
| `dual_support_attested=False` | `False` | `False` | Không được giả định hỗ trợ đồng thời |
| `old_unused_attested=False` | `True` | `False` | Chưa đủ căn cứ cho đề nghị kết thúc |
| `delayed_work_review_present=False` | `True` | `False` | Chưa có rà soát công việc đến muộn |
| `disable_old_approval_present=False` | `True` | `False` | Thiếu phê duyệt riêng của cổng thứ hai |
| `evidence_current_confirmed=False` | `False` | `False` | Bằng chứng chưa được xác nhận còn phù hợp |
| `no_incident_hold_confirmed=False` | `False` | `False` | Dừng luồng định kỳ; không trì hoãn luồng ứng phó riêng |
| Thiếu một trường hoặc có trường ngoài mẫu | `False` | `False` | Hồ sơ không đúng mẫu học tập |
| Nhãn phiên bản không đúng cặp cố định | `False` | `False` | Không dùng phê duyệt cho cặp khác |

Đây là kết quả dự kiến bằng phân tích logic; bài không mô tả một lần chạy kiểm tra trên hệ thống vận hành.

### 6.5. Phiếu kết luận mẫu và nhánh ngoại lệ

| Nội dung phiếu | Kết luận từ đúng hồ sơ ở phần 6.3 |
|---|---|
| Cặp nhãn được xét | `revision-old` và `revision-new` trong phạm vi giả lập đã khai báo |
| Cổng đồng thời | `dual_review_ready=True`: nhóm chung và nhóm đồng thời đều có xác nhận đạt |
| Cổng kết thúc | `disable_old_review_ready=False`: thiếu xác nhận không còn phụ thuộc cũ |
| Khoảng trống cần người phụ trách rà soát | `old_unused_attested=False`; phê duyệt kết thúc không thay thế bằng chứng này |
| Giới hạn của kết luận | Chưa đưa đề nghị kết thúc qua cổng rà soát; không tác động hệ thống, tự đổi cờ hoặc tự gia hạn chuyển tiếp |

Phiếu khép kín từ dữ kiện đến kết luận nhưng không tuyên bố thay đổi đã hoàn tất. Ba lựa chọn thiết kế ở phần 6.2 giữ danh sách điều kiện cố định, dừng khi sai mẫu và giữ quan hệ phụ thuộc giữa hai cổng. Nhờ vậy, kết quả phản ánh các điều kiện đã khai báo thay vì chỉ dựa vào một phê duyệt thuận lợi.

**Nhánh ngoại lệ:** nếu một hồ sơ độc lập thiếu trường `new_use_attested`, cả hai cờ kết quả đều là `False`, kể cả khi các trường hiện diện đều đạt. Người rà soát ghi nhận hồ sơ sai mẫu và yêu cầu chủ sở hữu hồ sơ làm rõ theo quy trình đã duyệt; không tự điền trường thiếu thành `True`, không tìm dữ liệu bí mật để bổ sung. Đây là kiểm tra tính đầy đủ của mô hình học tập, không phải xác minh một hệ thống thật.

## Lỗi thường gặp và cách sửa

### Lỗi 1: Nhìn thấy mới nên coi cũ đã hết tác dụng

Đây là lỗi nhầm hiện diện với chuyển đổi. Hệ quả là đề nghị kết thúc có thể dựa trên hồ sơ vẫn còn phụ thuộc phiên bản cũ. Cách sửa trong hồ sơ: tách xác nhận hiện diện mới, sẵn sàng mới, bao phủ thành phần, sử dụng mới và không còn phụ thuộc cũ. Một cờ chung “rotation done” làm mất những khác biệt quan trọng này.

**Sai → Đúng:** coi hiện diện mới là hoàn tất → ghi riêng từng xác nhận, để thiếu bằng chứng vẫn là chưa đạt.

### Lỗi 2: Lấy sự khỏe mạnh của web làm bằng chứng toàn ứng dụng

Công cụ dòng lệnh và tác vụ định kỳ có thể không xuất hiện trong bằng chứng của luồng web; suy rộng từ đó làm bỏ sót phụ thuộc của các nhóm này. Cách sửa: yêu cầu xác nhận phạm vi nhóm thành phần và rà soát công việc đến muộn trước cổng kết thúc. Không tự bổ sung kiểm tra trực tiếp bên ngoài bài học để lấp khoảng trống hồ sơ.

**Sai → Đúng:** web khỏe nên mọi nhóm đạt → mỗi nhóm thuộc phạm vi cần xác nhận tương ứng.

### Lỗi 3: Giữ chồng lấp không giới hạn vì chưa có lỗi

Không có lỗi không tạo ra phê duyệt kéo dài; cách làm này biến giới hạn đã duyệt thành ngoại lệ không có người chịu trách nhiệm. Cách sửa: yêu cầu hồ sơ giới hạn chuyển tiếp và người chịu trách nhiệm khi kế hoạch chưa đạt. Nếu giới hạn không còn phù hợp, phải quay lại quyết định quản trị có thẩm quyền, không lặng lẽ sửa cờ thành đạt.

**Sai → Đúng:** không lỗi nên tự kéo dài → ghi nhận thiếu phê duyệt phù hợp và trả về người có thẩm quyền.

### Lỗi 4: Coi phục hồi là quyền tái sử dụng phiên bản cũ

Một kế hoạch phục hồi được rà soát không đảm bảo mọi phương án vẫn hợp lệ sau mọi sự kiện. Suy diễn ngược lại có thể hợp thức hóa việc dùng một phiên bản không còn đủ điều kiện. Cách sửa: ghi rõ giới hạn quyết định và điều kiện dừng; không phục hồi quyền sử dụng một phiên bản không còn đủ điều kiện chỉ vì nó từng hoạt động.

**Sai → Đúng:** có kế hoạch nên cũ luôn dùng được → tách việc có rà soát phục hồi khỏi điều kiện sử dụng cũ.

### Lỗi 5: Đưa dữ liệu bí mật vào bằng chứng

Đưa giá trị bí mật vào hồ sơ tạo thêm bản sao ngoài nhu cầu rà soát và có thể làm lộ dữ liệu qua việc chia sẻ hồ sơ. Hồ sơ nên chứng minh **ai đã xác nhận điều gì đối với phiên bản nào**, không trưng ra giá trị để tạo cảm giác chắc chắn. Cách sửa trong bài tập: chỉ dùng nhãn và cờ, không thêm trường nhận giá trị bí mật. Trong bài tập, không có ảnh chụp màn hình vận hành, nội dung tệp, nhật ký xác thực hay bản xuất cấu hình. Bằng chứng tổng hợp chỉ được biểu diễn bằng nhãn và cờ.

**Sai → Đúng:** hồ sơ chứa giá trị để chứng minh → hồ sơ học tập chỉ có nhãn và cờ, không có trường chứa giá trị.

### Lỗi 6: Nhầm phê duyệt với kết quả hoàn tất

Cờ có phê duyệt là bằng chứng trước quyết định. Xác nhận sau thay đổi là bằng chứng khác, có người chịu trách nhiệm khác theo phân công. Gộp hai loại làm hồ sơ tuyên bố hoàn tất khi chưa có xác nhận kết quả và làm mất dấu vết quyết định. Cách sửa: giữ nguyên hồ sơ phê duyệt ban đầu và ghi nhận kết quả ở hồ sơ hoàn tất riêng, không thay lịch sử để loại bỏ những lần dừng hợp lệ.

**Sai → Đúng:** phê duyệt có mặt nên đã xong → giữ hồ sơ phê duyệt riêng với xác nhận kết quả sau thay đổi.

## Bài thực hành

Không cần chạy mã, mở tệp hệ thống hay tiếp cận dịch vụ nào. Chỉ dùng các dữ kiện tổng hợp dưới đây.

### Bài 1: Đủ phê duyệt nhưng còn thiếu căn cứ kết thúc

Cho hồ sơ tổng hợp đúng mẫu như phần 6.3: nhóm chung và nhóm đồng thời đều đạt; nhóm kết thúc đều đạt trừ `old_unused_attested=False`. Có người đề nghị kết thúc chuyển tiếp vì `disable_old_approval_present=True`. Đầu ra là hai kết quả Boolean và ba ý giải thích theo yêu cầu dưới đây.

1. Cổng nào đủ hồ sơ để đưa ra rà soát?
2. Cờ nào đang chặn cổng còn lại?
3. Vì sao phê duyệt có mặt không thay thế được xác nhận còn thiếu?
4. Viết một câu trả hồ sơ, không chứa dữ liệu vận hành.

### Bài 2: Phạm vi kiểm tra chưa đầy đủ

Một hồ sơ độc lập đúng mẫu khai báo các cờ thuộc nhóm chung và nhóm đồng thời đều đạt. Hồ sơ có xác nhận sử dụng mới của web, nhưng chưa có xác nhận rà soát công việc đến muộn. Trong bản tổng hợp, `delayed_work_review_present=False`; các cờ khác đạt. Đầu ra là hai kết quả, lời giải thích giới hạn bằng chứng và vai trò chịu trách nhiệm bổ sung xác nhận.

1. Hai cờ kết quả dự kiến là gì?
2. Tại sao không thể dùng xác nhận của web để tự đổi cờ còn thiếu?
3. Nhóm trách nhiệm nào cần cung cấp sự xác nhận còn thiếu?

### Bài 3: Điều kiện của luồng định kỳ không còn được xác nhận

Một hồ sơ độc lập đúng mẫu có `no_incident_hold_confirmed=False`; các cờ khác đạt. Không có mô tả sự cố hay dữ liệu thật nào được cung cấp. Đầu ra là kết quả hai cổng và câu trả lời có lý do cho ba quyết định phạm vi dưới đây.

1. Mô hình có tiếp tục đánh giá thay đổi định kỳ là đủ hồ sơ không?
2. Có được hiểu kết quả này là chờ đủ hồ sơ định kỳ rồi mới xử lý sự cố không?
3. Có được giữ chồng lấp cũ/mới theo quán tính để “đảm bảo sẵn sàng” không?

### Bài 4: Thiết kế bảng rà soát ba hồ sơ độc lập

Xét ba hồ sơ riêng biệt, đều có đúng hai nhãn cố định và đủ trường. Trừ điều kiện được nêu, các cờ đều là Boolean `True`; không cộng dồn thay đổi giữa các hồ sơ:

1. Hồ sơ I có `bounded_overlap_approval_present=False`.
2. Hồ sơ II có `new_presence_attested` là chuỗi `"True"`, không phải Boolean.
3. Hồ sơ III không có điều kiện thiếu hay sai mẫu nào.

Lập bảng gồm tên hồ sơ, hai kết quả dự kiến, lý do và giới hạn của kết luận. Sau đó viết một bất biến nối hai cổng và giải thích vì sao ngay cả hồ sơ III cũng không cho phép thực hiện thay đổi. Không chuyển kiểu, sửa cờ, chạy mã hay bổ sung trường chứa dữ liệu vận hành.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho Bài 1–4</summary>

**Bài 1:** Cổng đồng thời có kết quả `True`; cổng đề nghị vô hiệu hóa cũ là `False` do `old_unused_attested=False`. Phê duyệt không chứng minh một điều kiện thực tế đã đạt. Câu trả hồ sơ phù hợp: “Chưa đủ hồ sơ cho đề nghị kết thúc; cần xác nhận không còn phụ thuộc phiên bản cũ trong phạm vi đã duyệt.” Không biến câu trả hồ sơ thành yêu cầu gửi giá trị bí mật.

**Bài 2:** Kết quả dự kiến là `True` và `False`. Phạm vi của web không tự bao phủ công việc đến muộn. Chủ sở hữu các nhóm công việc liên quan cần cung cấp xác nhận; người rà soát độc lập đối chiếu phạm vi và tiêu chí theo phân công. Không tự đánh dấu đạt từ sự vắng mặt của lỗi.

**Bài 3:** Cả hai kết quả là `False`. Đây là dừng luồng định kỳ, không phải trì hoãn ứng phó. Nhóm có thẩm quyền áp dụng quy trình ứng phó riêng đã được phê duyệt; không mặc định tiếp tục chuyển tiếp hoặc quay lại phiên bản cũ. Bài không chỉ dẫn thao tác ứng phó trực tiếp.

**Bài 4:** Bảng dự kiến:

| Hồ sơ | `dual_review_ready` | `disable_old_review_ready` | Lý do và giới hạn |
|---|---|---|---|
| I | `False` | `False` | Chưa có phê duyệt giới hạn chồng lấp; không tự gia hạn hay coi các cờ khác là bù đủ |
| II | `False` | `False` | Chuỗi không đúng kiểu Boolean nên dừng ở kiểm tra mẫu; không chuyển chuỗi để làm hồ sơ đạt |
| III | `True` | `True` | Mọi nhóm cờ đạt, chỉ đủ hồ sơ đưa cả hai quyết định ra rà soát |

Bất biến của hồ sơ trước quyết định là: nếu `disable_old_review_ready=True` thì `dual_review_ready=True`, vì nhóm kết thúc phụ thuộc kết quả cổng đồng thời. Hồ sơ III vẫn chỉ chứa lời xác nhận giả lập, không xác thực bằng chứng, cấp quyền hay chứng minh thay đổi đã xảy ra.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “có phiên bản mới”, “phiên bản mới sẵn sàng” và “đã sử dụng phiên bản mới” cần ba xác nhận khác nhau?
2. Gia hạn chứng chỉ có tự chứng minh đã thay vật liệu khóa hoặc xử lý nghi ngờ lộ lọt không? Vì sao?
3. Vì sao mô hình dùng các nhóm điều kiện cố định, không rỗng khi kết hợp bằng `all()`?
4. `recovery_review_present=True` có bảo đảm được quay lại phiên bản cũ sau mọi quyết định không?
5. Phê duyệt trước thay đổi khác xác nhận hoàn tất sau thay đổi ở điểm nào?
6. Vì sao vô hiệu hóa quyền sử dụng và xử lý bản sao hoặc dữ liệu lịch sử không nên dùng chung một cờ “xong”?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. Hiện diện chỉ xác nhận có hồ sơ phiên bản; sẵn sàng nói về tiêu chí chấp nhận; sử dụng nói về chuyển đổi của các nhóm trong phạm vi. Tách chúng tránh suy ra chuyển đổi hoàn tất từ việc có mặt phiên bản mới.
2. Không. Gia hạn giải quyết yêu cầu về thời hạn theo chính sách, còn thay vật liệu khóa và ứng phó lộ lọt là những vấn đề có điều kiện, bằng chứng và trách nhiệm riêng.
3. `all()` cho kết quả `True` với iterable rỗng. Nhóm cố định, không rỗng giữ đủ các điều kiện cần đánh giá; hồ sơ không được quyết định bớt điều kiện bằng cách bỏ tên cờ.
4. Không. Cờ chỉ ghi nhận đã có rà soát phục hồi; tính hợp lệ của phương án còn phụ thuộc điều kiện và quyết định có thẩm quyền, đặc biệt khi phiên bản cũ không còn đủ điều kiện sử dụng.
5. Phê duyệt thể hiện quyết định cho đúng phạm vi trước thay đổi; xác nhận hoàn tất ghi nhận kết quả sau đó. Không thể suy ra kết quả chỉ từ phê duyệt, nên cần hồ sơ riêng và giữ lịch sử ban đầu.
6. Chấm dứt quyền không tự giải quyết trách nhiệm lưu giữ và vòng đời dữ liệu lịch sử. Một cờ chung che khuất nghĩa vụ còn lại; bài chỉ ghi nhận việc rà soát trách nhiệm, không hướng dẫn thao tác khóa hoặc dữ liệu.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ học tập chỉ có hai nhãn cố định và cờ xác nhận; không thu thập hay hiển thị giá trị bí mật, đường dẫn hoặc địa chỉ dịch vụ thật.
- [ ] Bộ trường trùng khớp mẫu cố định; thiếu hoặc thừa trường đều có kết luận hai cổng `False`.
- [ ] Mọi cờ đúng kiểu Boolean, không dùng chuyển kiểu để diễn giải trạng thái phê duyệt.
- [ ] Hồ sơ có xác nhận sở hữu, phạm vi, ràng buộc đúng cặp phiên bản và rà soát độc lập.
- [ ] Bằng chứng còn phù hợp và điều kiện không có lệnh giữ do sự cố được xác nhận; nếu không, dừng kết luận đủ hồ sơ cho luồng định kỳ.
- [ ] Cổng đồng thời xét riêng hiện diện, đủ điều kiện, sẵn sàng, hỗ trợ đồng thời và phê duyệt chồng lấp có giới hạn.
- [ ] Phạm vi bằng chứng bao phủ CLI, web, tác vụ nền và công việc đến muộn, không suy rộng từ một luồng thành công.
- [ ] Cổng kết thúc có xác nhận dùng mới, không còn phụ thuộc cũ, phê duyệt riêng và kế hoạch xác nhận sau thay đổi.
- [ ] Hồ sơ phục hồi không mặc định cho phép tái sử dụng phiên bản cũ; phê duyệt và xác nhận hoàn tất được phân biệt.
- [ ] Kết quả chỉ được trình bày là đủ/chưa đủ hồ sơ rà soát; không chạy mã, tác động dịch vụ, tự đổi cờ hoặc tự kéo dài chuyển tiếp.

## 7. Kết luận

Luân chuyển an toàn là chuỗi quyết định có chủ sở hữu và bằng chứng, không phải phép thay một giá trị. Cần phân biệt ít nhất ba mức: có phiên bản mới, đủ điều kiện chuyển tiếp và đủ căn cứ đề nghị vô hiệu hóa cũ. Hồ sơ phê duyệt trước thay đổi cũng không thay thế xác nhận hoàn tất sau thay đổi.

Với ứng dụng Python, phạm vi phải bao phủ công cụ dòng lệnh, tiến trình web, tác vụ nền và các công việc ít xuất hiện, không chỉ một luồng thành công. Duy trì hai phiên bản chỉ là lựa chọn có điều kiện và có giới hạn. Khi điều kiện an toàn không được xác nhận, không được dùng yêu cầu sẵn sàng để tự hợp thức hóa việc tiếp tục sử dụng phiên bản cũ.

Mô hình nhãn và Boolean giúp luyện tư duy cổng kiểm soát mà không cần tiếp cận dữ liệu bí mật. Nó cố ý dừng ở việc rà soát hồ sơ. Không dùng mã minh họa để điều khiển luân chuyển, thăm dò phiên bản còn hiệu lực hoặc tác động tới bất kỳ hệ thống thật nào.

## Tài liệu tham khảo

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): tra cứu quản trị vòng đời secret và các điều kiện của mô hình chuyển tiếp có hoặc không hỗ trợ đồng thời; bài chỉ sử dụng góc nhìn rà soát hồ sơ.
- [RFC 5280: Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280.html): tra cứu khái niệm chứng chỉ, thời hạn, thu hồi và kiểm tra đường dẫn chứng thực để phân biệt các loại điều kiện chấp nhận.
- [NIST SP 800-57 Part 1 Revision 5](https://nvlpubs.nist.gov/nistpubs/specialpublications/nist.sp.800-57pt1r5.pdf): tra cứu quản lý vòng đời và thời gian sử dụng khóa theo loại, mục đích, rủi ro; không suy ra một chu kỳ chung cho mọi thông tin truy cập.
- [Python 3.12: Built-in Functions](https://docs.python.org/3.12/library/functions.html): tra cứu `all()` và `bool()` để đọc đúng phép kết hợp cờ của mô hình tổng hợp tĩnh.

# Tài khoản chờ phân bổ và tiền chưa xác định hợp đồng

> **Trọng tâm nghiệp vụ:** Tiền đã vào tài khoản thu của doanh nghiệp bảo hiểm chưa chắc đã xác định được hợp đồng, kỳ phí hoặc mục đích sử dụng. Quản lý khoản chờ phân bổ phải giữ được đường đi của từng đồng tiền, giải quyết đúng người có quyền chỉ dẫn và không biến việc “đã nhận tiền” thành kết luận tự động rằng hợp đồng hay quyền lợi bảo hiểm đã có hiệu lực.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tiền chưa xác định hợp đồng, tiền đã biết hợp đồng nhưng chưa đủ điều kiện phân bổ, phí còn thiếu và giao dịch chưa có bằng chứng thực nhận.
- Mô tả các thực thể và trạng thái cần giữ riêng để một khoản thu có thể phân bổ nhiều lần mà không tạo tiền hoặc trừ tiền hai lần.
- Thiết kế bộ bằng chứng nhận diện hợp đồng, người nộp, người có quyền chỉ dẫn và nghĩa vụ phí, kể cả trường hợp một người nộp cho nhiều hợp đồng.
- Xây dựng quy tắc phân bổ, giữ chỗ hoàn tiền, đảo phân bổ và xử lý nhận diện nhầm theo từng sản phẩm.
- Kiểm tra phương trình số dư chờ phân bổ, tách số đã chi, số còn giữ chỗ và số chưa đủ căn cứ sử dụng.
- Đánh giá ảnh hưởng của nhận diện muộn tới quản lý hiệu lực và hồ sơ quyền lợi mà không sửa lịch sử để hợp thức hóa kết quả.
- Viết tiêu chí nghiệm thu, gói bàn giao ngoại lệ và báo cáo tuổi tồn giúp vận hành xử lý dứt điểm thay vì chỉ làm giảm số dư báo cáo.

## 1. Tại sao một doanh nghiệp bảo hiểm cần quản lý tiền chờ phân bổ?

Một khách hàng chuyển 12 triệu đồng với nội dung “đóng bảo hiểm cho gia đình”. Ngân hàng xác nhận tài khoản của doanh nghiệp đã nhận tiền. Trong hệ thống có ba hợp đồng liên quan tới gia đình đó, một yêu cầu khôi phục hiệu lực và một hồ sơ mới chưa được chấp thuận. Từ bằng chứng dòng tiền, doanh nghiệp biết đã nhận 12 triệu đồng; từ nội dung chuyển khoản, doanh nghiệp chưa thể kết luận dùng toàn bộ số tiền cho nghĩa vụ nào.

Nếu hệ thống chọn hợp đồng có khoản phải thu gần bằng 12 triệu đồng, số dư đối soát có thể đẹp ngay trong ngày. Nhưng người nộp thực ra muốn chia cho hai hợp đồng khác. Hệ quả có thể là nhắc thiếu phí sai, thu tiếp một khoản không cần thiết, ghi nhận nhầm tình trạng đóng phí và cung cấp thông tin sai cho bộ phận giải quyết quyền lợi. Đây không chỉ là một sai lệch kế toán cuối ngày mà là lỗi nối dòng tiền với cam kết bảo hiểm.

**Khoản chờ phân bổ** là số tiền đã có căn cứ ghi nhận vào phạm vi quản lý thu nhưng chưa được sử dụng hết cho các đích hợp lệ. **Tiền chưa xác định hợp đồng** là một tập con: chưa đủ căn cứ gắn tiền với đúng hợp đồng hoặc hồ sơ yêu cầu bảo hiểm. Khoản đã biết hợp đồng vẫn có thể ở trạng thái chờ vì chưa rõ kỳ phí, chưa có quyết định thẩm định, chỉ dẫn mâu thuẫn hoặc đang chờ hoàn.

Trong bài này, “tài khoản chờ phân bổ” được dùng theo nghĩa **sổ theo dõi nghiệp vụ và số dư chi tiết**. Nó có thể được tích hợp với tài khoản kế toán do đơn vị phụ trách kế toán xác định; không mặc định là một tài khoản ngân hàng riêng, không ấn định số hiệu tài khoản kế toán và không đồng nhất với giá trị tài khoản của hợp đồng bảo hiểm liên kết đầu tư. Cách ghi nhận kế toán, trình bày báo cáo và chứng từ liên quan phải có đặc tả riêng được bộ phận có thẩm quyền phê duyệt.

Các tên trạng thái, thời hạn nội bộ, con số và mã hồ sơ trong các ví dụ dưới đây đều là **giả định học tập**. Chúng không phải quy tắc chung của thị trường, không mô tả hệ thống của một doanh nghiệp cụ thể và không thay điều khoản sản phẩm.

### 1.1. Những gì thuộc và không thuộc phạm vi

| Thuộc phạm vi bài học | Liên quan nhưng phải bàn giao riêng |
|---|---|
| Tiếp nhận khoản thực thu chưa có đích phân bổ rõ ràng | Xác định thuế, hóa đơn và tài khoản kế toán chi tiết |
| Xác minh đích, mục đích, số tiền và căn cứ chỉ dẫn | Quyết định nhận bảo hiểm, khôi phục, thay đổi quyền lợi |
| Quản lý phần còn lại sau phân bổ hoặc hoàn tiền | Kết luận một sự kiện có thuộc trách nhiệm bảo hiểm không |
| Điều chỉnh có dấu vết khi nhận diện hoặc phân bổ nhầm | Điều tra gian lận, giải quyết tranh chấp pháp lý chuyên sâu |
| Tuổi tồn, người phụ trách, bằng chứng và đối soát số dư | Quy trình ngân hàng thu hồi, phong tỏa hoặc tra soát giao dịch |

Mục tiêu là thiết kế điểm giao tiếp đủ rõ để các nhóm trên ra quyết định đúng, không gom mọi ngoại lệ vào một nút “xử lý xong”.

## 2. Phân biệt năm sự kiện thường bị đánh đồng

Một khoản thanh toán đi qua nhiều sự kiện độc lập. Trật tự thông báo giữa các hệ thống có thể khác trật tự thực tế, vì vậy không nên biểu diễn toàn bộ bằng một trường `payment_status`.

| Sự kiện | Điều đã biết | Điều chưa thể suy ra |
|---|---|---|
| Khách tạo lệnh chuyển tiền | Có ý định thanh toán | Doanh nghiệp đã nhận tiền |
| Đối tác báo giao dịch thành công | Có kết quả theo giao thức của kênh | Đã đối chiếu đầy đủ với thực thu và hợp đồng |
| Xác nhận thực nhận được đối chiếu | Có khoản tiền trong phạm vi quản lý thu | Khoản tiền thuộc hợp đồng, kỳ phí nào |
| Phân bổ được ghi nhận | Số tiền đã được sử dụng cho nghĩa vụ xác định | Mọi điều kiện phát sinh trách nhiệm bảo hiểm đã thỏa mãn |
| Bộ phận quản lý hợp đồng kết luận | Có kết quả theo sản phẩm và thẩm quyền | Không cần xem lại bằng chứng nếu sau đó phát hiện sai lệch |

Một lệnh đang chờ xử lý và chưa có căn cứ thực nhận không được cộng vào số tiền chờ phân bổ như thể đã có tiền. Ngược lại, thực nhận đã được chứng minh nhưng chưa nhận được thông báo ứng dụng vẫn cần có đường ghi nhận và xử lý ngoại lệ; không bỏ tiền ngoài sổ chỉ vì luồng thông báo bị lỗi.

### 2.1. Không suy diễn quyền lợi từ màn hình số dư

Một khoản chờ phân bổ lớn hơn phí đến hạn chưa đủ để tuyên bố hợp đồng đã đóng đủ. Phải biết số tiền có được phép dùng cho nghĩa vụ đó không, có bị giữ chỗ hoàn hoặc tranh chấp không, điều kiện sản phẩm là gì và căn cứ xác định thời điểm đóng phí nào được áp dụng. Cũng không được tuyên bố hợp đồng chắc chắn mất hiệu lực chỉ vì nhân viên nhận diện tiền muộn.

Điểm phân biệt pháp lý cần giữ đúng: trong bảo hiểm nhân thọ, bảo hiểm tạm thời gắn với việc nhận cả yêu cầu bảo hiểm và phí tạm tính; thời hạn, số tiền và điều kiện theo thỏa thuận. Bảo hiểm tạm thời kết thúc khi doanh nghiệp chấp nhận hoặc từ chối bảo hiểm, hoặc trường hợp khác theo thỏa thuận. Đây không phải việc hợp đồng chính thức tự động phát hành khi có một khoản chuyển khoản. [Luật Kinh doanh bảo hiểm, Điều 36, bản hợp nhất 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=20).

Đặc tả khoản chờ cần chuyển được bằng chứng sang đúng quy trình quyết định hiệu lực, bao gồm cả trường hợp có căn cứ về thu đúng hạn nhưng việc xử lý nội bộ bị chậm. Người phân bổ không được tự đặt một ngày hiệu lực để làm cho hai màn hình trông nhất quán.

## 3. Nhận diện đúng các vai trò liên quan đến tiền

Trong một giao dịch bảo hiểm, người chuyển tiền có thể không phải người giao kết hợp đồng hoặc người được bảo hiểm. Khi xây dựng trường dữ liệu và màn hình xử lý, không dùng một ô “khách hàng” cho tất cả các vai trò này.

| Vai trò | Câu hỏi nghiệp vụ | Lỗi nếu đồng nhất với người chuyển tiền |
|---|---|---|
| Bên mua bảo hiểm | Ai có quan hệ giao kết và nghĩa vụ phí theo hợp đồng? | Tự đổi chủ thể hợp đồng vì thấy tên trên sao kê |
| Người được bảo hiểm | Rủi ro của ai hoặc đối tượng nào được bảo vệ? | Dùng tên người nộp để chọn sai người được bảo hiểm |
| Người thụ hưởng | Ai được chỉ định nhận quyền lợi theo căn cứ áp dụng? | Tự chuyển hoàn tiền cho người thụ hưởng dù chưa có căn cứ |
| Người thực hiện thanh toán | Ai thực hiện giao dịch ở kênh thu? | Mặc định họ có quyền sửa mọi chỉ dẫn của hợp đồng |
| Người có quyền đưa chỉ dẫn cho khoản tiền | Căn cứ nào cho phép yêu cầu phân bổ, điều chỉnh hoặc hoàn? | Chỉ cần biết mã giao dịch là có thể yêu cầu chuyển tiền đi |
| Đại lý hoặc người hỗ trợ | Họ được xác nhận, thu thập hay quyết định nội dung gì? | Coi một tin nhắn tư vấn viên là phê duyệt cuối cùng |
| Người lập và người duyệt phân bổ | Ai chịu trách nhiệm lựa chọn và ai kiểm soát? | Không truy được người quyết định khi có tranh chấp |

Các thuật ngữ bên mua, người được bảo hiểm và người thụ hưởng có nội hàm riêng trong Luật Kinh doanh bảo hiểm; việc trả thay không tự đổi những vai trò đã được xác lập. [Luật Kinh doanh bảo hiểm, Điều 4](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=5).

**Ví dụ:** Chị Mai là bên mua hợp đồng A bảo hiểm cho con. Anh Nam chuyển tiền từ tài khoản của mình. Việc tên anh Nam xuất hiện trong dòng tiền là dữ kiện cần xác minh, không phải lý do thay bên mua thành anh Nam. Nếu có yêu cầu hoàn sang tài khoản thứ ba, phải xác minh quyền yêu cầu, quan hệ với khoản nộp và điều kiện hoàn; không chỉ kiểm tra tên người thụ hưởng bảo hiểm rồi chi tiền.

Một người có quyền nhận thông tin về giao dịch mình thực hiện không có nghĩa được xem toàn bộ dữ liệu sức khỏe, tài chính hoặc hợp đồng của người khác. Màn hình tra soát phải chỉ cung cấp dữ liệu cần cho việc xác minh, có phân quyền và ghi dấu vết truy cập.

## 4. Phân loại lý do chờ trước khi thiết kế hành động

“Treo” là một trạng thái quá rộng để giao việc. Một danh mục lý do tốt phải giải thích được thiếu dữ kiện gì, ai bổ sung và điều kiện nào cho phép rời hàng chờ.

| Mã lý do minh họa | Tình huống | Hành động hợp lý tiếp theo | Không được làm |
|---|---|---|---|
| `UNKNOWN_TARGET` | Thiếu mã hợp đồng hoặc mã hồ sơ | Tra soát theo bằng chứng giao dịch, yêu cầu chỉ dẫn xác thực | Chọn hợp đồng đầu tiên trùng tên |
| `MULTIPLE_CANDIDATES` | Hai hợp đồng đều có thể khớp | Giữ danh sách ứng viên và lý do chưa chọn | Chia đều để xóa khoản chờ |
| `UNKNOWN_PURPOSE` | Biết hợp đồng nhưng chưa rõ định kỳ, đóng thêm hay khôi phục | Xác minh mục đích và điều kiện tương ứng | Dùng tất cả cho phí định kỳ |
| `PENDING_DECISION` | Thu cho yêu cầu mới hoặc thay đổi đang thẩm định | Nối đúng yêu cầu và đợi kết quả có thẩm quyền | Suy ra quyền lợi tăng thêm từ tiền nộp |
| `SURPLUS` | Đã hoàn thành nghĩa vụ được chỉ dẫn, còn dư | Xin chỉ dẫn hoặc áp dụng quy tắc đã có căn cứ | Tự chuyển sang kỳ sau hoặc hợp đồng khác |
| `DISPUTED_INSTRUCTION` | Hai yêu cầu sử dụng cùng một khoản tiền mâu thuẫn | Khóa phần bị tranh chấp và bàn giao | Làm theo người gọi điện trước |
| `REFUND_RESERVED` | Đã giữ chỗ để hoàn nhưng chưa chi xong | Theo dõi kết quả hoàn và đối chiếu | Cho phép phân bổ tiếp phần đang giữ chỗ |
| `RETURN_OR_REVERSAL_REVIEW` | Ngân hàng hoặc kênh báo thu hồi khoản đã nhận | Xác thực, chặn dùng tiếp phần chịu ảnh hưởng | Xóa khoản gốc khỏi lịch sử |
| `CURRENCY_OR_ENTITY_MISMATCH` | Nhầm loại tiền hoặc pháp nhân nhận | Bàn giao tài chính theo tuyến đúng | Tự bù chéo giữa hai pháp nhân |

Một khoản thu có thể có nhiều dòng xử lý: 9 triệu đã phân bổ, 3 triệu dư đang chờ hoàn. Không nên bắt cả khoản mang duy nhất nhãn “đã phân bổ” rồi mất dấu phần 3 triệu. Lý do chờ nên gắn với **phần số dư còn lại**, đồng thời vẫn xem được lịch sử toàn khoản.

Đừng biến “đang chờ khách” thành nơi lưu vô thời hạn. Mỗi lý do cần có người phụ trách, bằng chứng còn thiếu, lần liên hệ gần nhất, thời điểm hành động tiếp theo và tuyến xử lý khi không nhận được trả lời. Việc hết thời hạn nội bộ chỉ kích hoạt bước xử lý tiếp, không tự làm thay đổi quyền sở hữu tiền.

## 5. Mô hình thông tin: từ khoản thực thu đến từng đích sử dụng

Không cần bắt đầu bằng thiết kế bảng cơ sở dữ liệu. Trước hết, BA phải làm rõ các khái niệm nghiệp vụ và quan hệ giữa chúng.

### 5.1. Các thực thể tối thiểu

| Thực thể | Nội dung cần giữ | Câu hỏi phải trả lời được |
|---|---|---|
| Khoản thực thu | Mã nội bộ, nguồn thu, pháp nhân, tài khoản nhận, loại tiền, số tiền, tham chiếu bên ngoài | Đây là tiền nào và có bị nhập trùng không? |
| Bằng chứng nguồn | Dòng sao kê, xác nhận đối tác, chứng từ, thời điểm nhận và kết quả đối chiếu | Vì sao tin rằng tiền đã thực nhận? |
| Hồ sơ nhận diện | Thông tin ứng viên, dữ kiện khớp, dữ kiện mâu thuẫn, người xác minh | Vì sao chọn hợp đồng này thay vì hợp đồng khác? |
| Chỉ dẫn sử dụng tiền | Chủ thể chỉ dẫn, phạm vi thẩm quyền, hợp đồng hoặc yêu cầu, loại phí, số tiền, thời điểm và phiên bản | Ai cho phép dùng tiền vào việc gì? |
| Nghĩa vụ hoặc đích phân bổ | Hợp đồng, kỳ phí, mục đích, yêu cầu thay đổi hoặc khôi phục liên quan | Số tiền này đang giải quyết nhu cầu nào? |
| Dòng phân bổ | Khoản nguồn, đích, số tiền, trạng thái, căn cứ, người lập/duyệt và thời điểm | Đã sử dụng bao nhiêu, có thể điều chỉnh theo cách nào? |
| Giữ chỗ hoàn | Khoản nguồn, số tiền, mã yêu cầu, người duyệt, lý do, thời hạn theo dõi | Có bao nhiêu tiền không còn được dùng cho phân bổ khác? |
| Giao dịch hoàn | Yêu cầu hoàn, kênh chi, người nhận đã xác minh, trạng thái và bằng chứng chi | Tiền đã ra thực tế hay mới gửi lệnh? |
| Điều chỉnh hoặc đảo | Liên kết giao dịch gốc, lý do, số tiền, thẩm quyền và tác động | Có thể giải thích kết quả trước và sau sửa không? |

Một khoản thực thu có thể được phân bổ cho nhiều đích nếu có chỉ dẫn hợp lệ. Một nghĩa vụ phí có thể nhận tiền từ nhiều khoản thu khác nhau. Quan hệ nhiều–nhiều này cần được biểu diễn qua từng dòng phân bổ, không bằng việc lưu danh sách mã hợp đồng trong một ô ghi chú.

### 5.2. Dữ liệu thời gian không được ghi đè

Phải phân biệt ít nhất các mốc sau, có định nghĩa theo từng kênh:

- Thời điểm khách khởi tạo giao dịch, nếu có dữ liệu đáng tin cậy.
- Thời điểm thực nhận hoặc ngày giá trị theo bằng chứng nguồn và quy tắc ghi nhận đã thống nhất.
- Thời điểm hệ thống tiếp nhận dữ liệu giao dịch.
- Thời điểm xác minh được hợp đồng và mục đích.
- Thời điểm phê duyệt và ghi nhận dòng phân bổ.
- Thời điểm kết quả phân bổ được hệ thống quản lý hợp đồng tiếp nhận.
- Ngày hoặc thời điểm đóng phí được công nhận theo căn cứ sản phẩm và kênh thu.
- Thời điểm lập, phê duyệt, gửi lệnh và hoàn tất hoàn tiền.

Ví dụ tiền được ngân hàng ghi có ngày 05, dữ liệu nhập hệ thống ngày 06 và nhận diện ngày 08. Không được thay cả ba thành ngày 08. Cũng không được tự lấy ngày 05 làm ngày hiệu lực bảo hiểm. Lưu các dữ kiện nguyên gốc trước, sau đó ghi riêng quyết định nghiệp vụ và căn cứ áp dụng.

### 5.3. Định danh nguồn và thông tin gợi ý

Mã giao dịch của nguồn phải được hiểu trong đúng phạm vi: đối tác, tài khoản hoặc đơn vị thu và quy ước mã. Hai ngân hàng có thể sinh cùng một chuỗi ký tự. Cùng một ngân hàng có thể gửi lại cùng giao dịch ở tệp mới. BA phải xác định khóa nhận diện đủ để phân biệt hai trường hợp này, thay vì tuyên bố mọi mã bên ngoài đều duy nhất toàn hệ thống.

Tên, số tiền và ngày chuyển là thông tin gợi ý đối chiếu, không phải luôn là khóa duy nhất. Cặp “5 triệu đồng, anh Nam, cùng ngày” có thể là hai lần chuyển thực sự. Dòng sao kê được nhập hai lần có thể mang cùng mã ngân hàng, cùng tài khoản nhận và cùng số tiền: đó lại chỉ là một khoản thu. Khi nghi có dữ liệu sửa từ nguồn, không tự coi phiên bản mới là khoản tiền mới; chuyển sang kiểm tra chênh lệch theo giao thức của kênh.

## 6. Ba vòng đời cần quản lý độc lập

### 6.1. Vòng đời bằng chứng dòng tiền

Có thể dùng các nhãn minh họa: `AWAITING_EVIDENCE`, `RECEIVED_CONFIRMED`, `SOURCE_CONFLICT`, `RETURN_REVIEW`, `RETURN_CONFIRMED`. Mỗi nhãn phải mô tả việc biết gì về dòng tiền, không chứa kết luận về hiệu lực hợp đồng.

Nếu chỉ có ảnh màn hình do khách cung cấp, hệ thống có thể mở hồ sơ tra soát nhưng chưa cộng số tiền đó vào thực nhận đã xác nhận. Khi có bằng chứng nguồn phù hợp, ghi nhận khoản thu và liên kết hồ sơ tra soát cũ để không tạo hai bản ghi độc lập cho cùng giao dịch.

### 6.2. Vòng đời nhận diện và sử dụng

Một khoản có thể `UNIDENTIFIED`, `UNDER_REVIEW`, `IDENTIFIED`, `PARTIALLY_ALLOCATED` hoặc `FULLY_DISPOSED`. “Đã xử lý hết” phải giải thích được toàn bộ số tiền đã được dùng vào đâu: phân bổ, hoàn hoặc điều chỉnh nguồn có căn cứ. Không nên gọi `FULLY_ALLOCATED` cho một khoản được hoàn hết, vì người đọc dễ hiểu nhầm thành đã đóng phí.

Nhận diện được hợp đồng không đồng nghĩa đã được phép phân bổ. Hai trạng thái này có thể thay đổi ở các thời điểm khác nhau. Nếu một phần nhận diện sai được phát hiện sau khi đã dùng tiền, hồ sơ phải được mở lại theo quy trình điều chỉnh; không đổi nhãn cũ mà không có giao dịch liên quan.

### 6.3. Vòng đời từng dòng phân bổ hoặc hoàn

Một dòng phân bổ có thể được đề nghị, giữ chỗ, phê duyệt, ghi nhận thành công, bị từ chối hoặc được đảo một phần/toàn bộ. Một lệnh hoàn có thể đã duyệt nhưng chưa gửi, đã gửi nhưng chưa rõ kết quả, chi thành công hoặc thất bại có xác nhận. Tiền đang giữ chỗ cho một giao dịch chưa rõ kết quả không được tự trả về số có thể dùng chỉ vì hết thời gian chờ giao diện.

Bất kỳ thao tác “thử lại” nào cũng phải xác định đang thử truyền lại cùng yêu cầu hay tạo yêu cầu sử dụng tiền mới. Nếu lần trước đã thành công nhưng phản hồi bị mất, thao tác lặp không được tạo dòng phân bổ thứ hai hoặc lệnh hoàn thứ hai.

## 7. Luồng từ nhận tiền đến xử lý hết số dư

```mermaid
flowchart TD
    A[Tiếp nhận thông tin giao dịch] --> B{Đủ bằng chứng thực nhận?}
    B -- Chưa --> C[Mở tra soát, chưa cộng tiền thực thu]
    B -- Có --> D{Khoản nguồn đã ghi nhận?}
    D -- Có --> E[Đối chiếu phiên bản và liên kết dữ liệu lặp]
    D -- Chưa --> F[Tạo khoản thu và số dư chi tiết]
    F --> G{Xác định duy nhất đích và chỉ dẫn?}
    G -- Chưa --> H[Hàng chờ có lý do và người phụ trách]
    H --> G
    G -- Có --> I{Đủ điều kiện sử dụng số tiền?}
    I -- Chưa --> J[Giữ phần chờ, yêu cầu quyết định phù hợp]
    J --> I
    I -- Có --> K[Giữ chỗ và duyệt hành động]
    K --> L{Phân bổ hay hoàn?}
    L -- Phân bổ --> M[Ghi nhận đúng nghĩa vụ phí]
    L -- Hoàn --> N[Theo dõi lệnh và bằng chứng chi]
    M --> O[Đối chiếu số dư và kết quả liên hệ thống]
    N --> O
    O --> P{Còn số dư chưa xử lý?}
    P -- Có --> H
    P -- Không --> Q[Đóng hồ sơ xử lý, giữ lịch sử]
```

Không phải mọi giao dịch đều được tự động phân bổ. Với quy tắc khớp duy nhất đã được duyệt, có thể tự xử lý trong đúng phạm vi cho phép. Với trường hợp mơ hồ, thiết kế tốt là dừng có lý do và có lối giải quyết, không phải cố đoán để đạt tỷ lệ tự động hóa cao.

### 7.1. Cổng kiểm tra trước một lần sử dụng tiền

Trước khi ghi nhận, tối thiểu phải trả lời:

1. Khoản nguồn có căn cứ thực nhận và thuộc đúng pháp nhân, loại tiền không?
2. Bản ghi này có phải dữ liệu lặp của khoản đã xử lý không?
3. Chủ thể chỉ dẫn đã được xác thực và có quyền đối với yêu cầu này không?
4. Đích phân bổ có tồn tại, còn phù hợp và không mâu thuẫn với mục đích đã xác minh không?
5. Chính sách sản phẩm cho phép nhận loại phí đó trong trạng thái hiện tại không?
6. Có đủ số dư chưa bị sử dụng hoặc giữ chỗ, tại đúng thời điểm ghi nhận không?
7. Còn chỉ dẫn hoặc tranh chấp khác trên cùng phần tiền không?
8. Người lập, người duyệt và điều kiện tự động hóa có đúng thẩm quyền không?
9. Việc ghi nhận có thể được tra lại và truyền kết quả đúng một lần về nghĩa vụ không?
10. Nếu bước tiếp theo lỗi, trạng thái nào được giữ và ai chịu trách nhiệm xử lý?

### 7.2. Một chỉ dẫn không bao trùm mọi mục đích

“Đóng cho hợp đồng A” có thể vẫn thiếu kỳ phí hoặc loại nghĩa vụ. Với một hợp đồng đang có phí định kỳ đến hạn, yêu cầu khôi phục và đề nghị tăng số tiền bảo hiểm, việc chọn sai mục đích có hậu quả khác nhau. Nếu quy tắc ưu tiên đã được thỏa thuận và đủ điều kiện áp dụng thì lưu đúng quy tắc; nếu chưa có, cần xác minh thêm chứ không mặc định dùng cho mục đích thuận tiện nhất.

Hướng dẫn công khai của Manulife tách bước chọn hợp đồng/loại phí và thông tin người thanh toán; đây là một ví dụ thực tế cho việc không gom các dữ kiện đó thành một khái niệm. Các lựa chọn cụ thể của doanh nghiệp này không mặc nhiên áp dụng cho sản phẩm khác. [Hướng dẫn thanh toán phí bảo hiểm trực tuyến của Manulife](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/Huong-dan-dong-phi-bao-hiem-truc-tuyen.pdf).

## 8. Bảo toàn số dư và chặn sử dụng tiền hai lần

### 8.1. Công thức cho một khoản nguồn

Để minh họa, xét một khoản thu cùng loại tiền, đã xác nhận thực nhận, chưa có phí kênh hoặc chênh lệch tỷ giá. Dùng các đại lượng:

- `R`: số tiền nguồn được xác nhận ban đầu.
- `A`: tổng phân bổ đang có hiệu lực, sau khi trừ những dòng đã đảo hợp lệ.
- `F`: tổng hoàn tiền đã xác nhận chi thành công, sau điều chỉnh hợp lệ nếu có.
- `V`: tổng giảm nguồn do giao dịch trả lại hoặc thu hồi đã xác nhận, không bao gồm hoàn tiền đã tính ở `F`.
- `U`: số dư còn phải quản lý của khoản nguồn.
- `H`: phần trong `U` đang giữ chỗ cho các hành động chưa hoàn tất và chưa được ghi nhận vào `A` hoặc `F`.

```text
U = R - A - F - V
Số chưa bị sử dụng hoặc giữ chỗ = U - H
Điều kiện kiểm soát: U >= 0 và 0 <= H <= U
```

`H` là một phần của `U`, không phải số tiền được trừ thêm khi tính tổng số dư chờ trên sổ. Khi hoàn thành một phân bổ, chuyển số tiền tương ứng từ giữ chỗ sang `A` trong cùng kết quả nghiệp vụ; không để một hành động vừa còn giữ chỗ vừa bị tính như một lần sử dụng khác.

Công thức này là mô hình kiểm soát cho các đại lượng đã định nghĩa, không phải bút toán kế toán. Nếu sản phẩm, kênh hoặc cơ chế kế toán cần phân biệt thêm các số tiền khác, đặc tả phải mở rộng rõ ràng và đối chiếu được. Không đổi nghĩa biến giữa hai báo cáo để làm cho tổng khớp.

**Điểm dễ nhầm:** `U - H` cho biết chưa bị dùng hoặc giữ chỗ, không có nghĩa toàn bộ số đó đã được phép phân bổ cho bất kỳ hợp đồng nào. Tiền vẫn có thể chưa rõ chủ thể chỉ dẫn, sai pháp nhân hoặc có điều kiện chặn khác.

### 8.2. Ví dụ ngắn về cạnh tranh giữa phân bổ và hoàn

Khoản thu R có 10 triệu đồng chưa sử dụng. Nhân viên X đề nghị phân bổ 7 triệu, trong khi nhân viên Y đề nghị hoàn 6 triệu. Hai người cùng nhìn một màn hình cũ báo 10 triệu; nếu cả hai thao tác đều thành công thì sử dụng 13 triệu từ nguồn 10 triệu.

Yêu cầu nghiệp vụ phải chặn việc đó tại thời điểm ghi nhận, không chỉ khi mở màn hình. Sau khi giữ chỗ 7 triệu thành công, số chưa bị sử dụng hoặc giữ chỗ chỉ còn 3 triệu; yêu cầu hoàn 6 triệu phải bị từ chối hoặc chuyển để người có thẩm quyền điều chỉnh phương án. Người dùng được biết kết quả là “số dư đã thay đổi”, không nhận thông báo thành công giả rồi cuối ngày mới thấy số dư âm.

Với cùng một chỉ dẫn được gửi lại do mạng chập chờn, trả về kết quả của yêu cầu cũ hoặc trạng thái tiếp tục xử lý. Không trừ thêm 7 triệu. Chống lặp yêu cầu và kiểm tra đủ số dư là hai kiểm soát khác nhau, cần cả hai.

### 8.3. Phí kênh, chuyển thiếu và loại tiền

Nếu khách trả 10 triệu đồng nhưng ngân hàng ghi có 9,98 triệu do một cơ chế phí đã được thống nhất, cần phân biệt tiền gốc, phí kênh và số thực chuyển. Ai chịu 20 nghìn, số nào được tính cho nghĩa vụ phí và chứng từ nào đối chiếu phải được thỏa thuận với tài chính và đối tác. Không tự coi chênh lệch là tiền thiếu của khách, cũng không tạo thêm 20 nghìn không có nguồn.

Với nhiều loại tiền, kiểm tra và báo cáo theo từng loại trước khi quy đổi. Tỷ giá, ngày quy đổi và bên chịu chênh lệch phải có căn cứ; không cộng trực tiếp 100 đơn vị ngoại tệ với 2 triệu đồng rồi gọi là số dư tiền mặt. Với hai pháp nhân, không tự lấy tiền ở đơn vị này bù nghĩa vụ ở đơn vị kia chỉ vì dùng chung nhãn hiệu.

## 9. Bằng chứng đủ để nhận diện: không chỉ là một con số khớp

Một bộ hồ sơ xác minh tốt không nhất thiết dài, nhưng phải kiểm tra được tính nhất quán của nguồn, người yêu cầu và đích sử dụng.

| Nhóm bằng chứng | Ví dụ cần kiểm tra | Cách sử dụng an toàn |
|---|---|---|
| Nguồn thu | Mã giao dịch, tài khoản nhận, loại tiền, số tiền, thời điểm | Đối chiếu với dữ liệu nguồn đã xác nhận |
| Dữ liệu người nộp | Thông tin kênh cung cấp, thông tin được xác minh thêm | Làm rõ người thanh toán, không tự thay vai trò hợp đồng |
| Chỉ dẫn ban đầu | Nội dung chuyển, mã yêu cầu thu, mã hồ sơ | Giữ nguyên bản gốc và khả năng liên kết |
| Chỉ dẫn bổ sung | Yêu cầu qua kênh được chấp nhận, người xác nhận, phạm vi | Kiểm tra thẩm quyền và mâu thuẫn với chỉ dẫn trước |
| Đích sử dụng | Hợp đồng, kỳ phí, loại phí, số phải thu còn lại | Kiểm tra tồn tại, đúng pháp nhân và phù hợp sản phẩm |
| Kết quả quyết định | Phê duyệt phân bổ, kết luận tra soát, giải thích ngoại lệ | Lưu người quyết định, thời điểm và căn cứ |

Không nhất thiết yêu cầu toàn bộ thông tin định danh nhạy cảm qua email thường. Cần dùng kênh đã được doanh nghiệp chấp thuận, chỉ thu dữ liệu cần thiết và gắn quyền xem với nhiệm vụ xử lý. Giao diện hỗ trợ nhận diện có thể che một phần dữ liệu; quyền xem đầy đủ phải có mục đích phù hợp.

**Ba mức kết quả nên tách:** gợi ý ứng viên, nhận diện đã xác minh và cho phép sử dụng tiền. Một mô hình dò khớp có thể rất tự tin về ứng viên nhưng vẫn không biết quyền chỉ dẫn hoặc quyết định thẩm định. Điểm tin cậy cao không thay thế những điều kiện mà mô hình không kiểm tra.

Trang hướng dẫn đóng phí công khai của Manulife khuyến nghị lưu chứng từ và kiểm tra xác nhận khoản phí đã ghi nhận; ví dụ này cho thấy cần nối được bằng chứng khách có với kết quả tiếp nhận của doanh nghiệp. Nó không phải nguồn quy định thời hạn tra soát chung cho mọi doanh nghiệp. [Hướng dẫn đóng phí bảo hiểm của Manulife](https://www.manulife.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

## 10. Ví dụ hoàn chỉnh: năm khoản thu, một lần nhập lặp và số dư còn lại

### 10.1. Bối cảnh và quy tắc giả định

Doanh nghiệp giả định **An Tín** vận hành một sổ thu bằng VND cho một pháp nhân. Đầu ngày 15/06, có 7 triệu đồng tiền chưa nhận diện từ khoản `S0`. Số này chưa bị phân bổ, hoàn hay giữ chỗ. Mọi số dưới đây tính bằng **triệu đồng**, không có phí kênh, tỷ giá hay thu hồi nguồn trong ngày.

Bên mua chị Mai có hai hợp đồng A và B. Hợp đồng A có nghĩa vụ định kỳ còn 12; B còn 6. Anh Nam là người chuyển tiền trả thay. Hợp đồng C thuộc một bên mua khác, còn nghĩa vụ định kỳ 9. Hợp đồng D còn nghĩa vụ định kỳ 5. Các nghĩa vụ trong ca đã được hệ thống quản lý hợp đồng xác nhận là đích được phép nhận phân bổ theo quy tắc sản phẩm; phân bổ xong không thay thế quyết định hiệu lực.

Quy tắc học tập của An Tín yêu cầu xác minh chỉ dẫn khi người nộp không ghi rõ đích; phần dư không tự chuyển sang kỳ sau; hoàn tiền phải có phê duyệt và bằng chứng chi. Giả định các bước xác thực, quyền chỉ dẫn và điều kiện nhận tiền nêu trong từng diễn biến đều được kiểm tra đầy đủ. Không dùng các giả định này làm chính sách thật của bất kỳ doanh nghiệp nào.

### 10.2. Dữ liệu tiếp nhận

| Khoản nguồn | Số tiền thực nhận | Thông tin ban đầu | Vấn đề cần xử lý |
|---|---:|---|---|
| `S0` | 7, tồn đầu ngày | Chưa đủ thông tin hợp đồng | Tiếp tục nhận diện và theo dõi tuổi tồn |
| `R101` | 18 | Anh Nam, nội dung “phí gia đình” | Có nhiều đích tiềm năng, chưa được tự chia |
| `R102` | 12 | Thiếu mã hợp đồng | Chưa rõ đích và mục đích |
| `R103` | 10 | Mã yêu cầu bảo hiểm đã bị từ chối | Kiểm tra và thực hiện hoàn, không phân bổ phí chính thức |
| `R104` | 5 | Mã nguồn ngân hàng `BK-4104` | Cần xác minh chỉ dẫn cho hợp đồng D |
| `R105` | 5 | Mã nguồn ngân hàng `BK-4105`, cùng người gửi với R104 | Là khoản thu riêng, chưa rõ mục đích |

Tệp buổi chiều gửi lại dòng `BK-4105` đã có trong tệp buổi sáng. Đối chiếu trong phạm vi nguồn, tài khoản nhận và giao dịch gốc xác định đây là bản nhập lặp của `R105`, không phải khoản 5 triệu thứ ba. Ngoài ra có một thông báo ứng dụng “đang xử lý 5 triệu” chưa đối chiếu được thực nhận; thông báo đó chỉ tạo việc tra soát, không cộng thêm vào sổ tiền.

Vì vậy, tổng thực nhận mới trong ngày là:

```text
18 + 12 + 10 + 5 + 5 = 50
Tổng tiền cần giải thích, kể cả tồn đầu ngày = 7 + 50 = 57
```

### 10.3. Xác minh và quyết định theo từng khoản

**R101 — phân bổ một khoản cho hai hợp đồng.** Sau xác minh, có chỉ dẫn hợp lệ dùng 12 cho nghĩa vụ của A và 6 cho B. Hồ sơ lưu việc anh Nam là người thực hiện chuyển tiền và căn cứ chấp nhận chỉ dẫn, không đổi bên mua của hai hợp đồng. Hệ thống tạo hai dòng phân bổ cùng trỏ về R101: `A101-A = 12`, `A101-B = 6`. R101 còn 0.

**R102 — phân bổ một phần và giữ phần dư.** Hồ sơ nhận diện xác nhận tiền dành cho nghĩa vụ của C. Số phải thu phù hợp là 9. Theo chỉ dẫn được xác minh, phân bổ 9 cho C; 3 còn lại là tiền dư, không tự biến thành phí đóng thêm. Một yêu cầu hoàn 3 được phê duyệt và giữ chỗ, nhưng cuối ngày chưa có kết quả chi thành công. R102 còn số dư 3 và toàn bộ 3 đang giữ chỗ hoàn.

**R103 — hoàn thực tế sau quyết định phù hợp.** Bộ phận nghiệp vụ xác nhận hồ sơ yêu cầu bảo hiểm bị từ chối, không có nghĩa vụ khác được chỉ dẫn dùng khoản này. Yêu cầu hoàn 10 được duyệt, thông tin người nhận/kênh hoàn được xác minh theo quy trình. Bằng chứng chi 10 thành công được đối chiếu trong ngày. R103 còn 0. Ca không giả định có phát sinh quyền lợi bảo hiểm tạm thời hay khấu trừ nào khác; nếu có, phải đưa các căn cứ đó vào việc xử lý thay vì suy từ số dư.

**R104 — khoản có đích hợp lệ.** Sau xác minh, 5 được phân bổ cho nghĩa vụ định kỳ của D. Mã nguồn `BK-4104` khác giao dịch R105 nên không gộp hai khoản. R104 còn 0; D được ghi nhận nhận 5 từ đúng khoản nguồn này.

**R105 — chưa đủ căn cứ cho phần tiền còn lại.** D đã nhận đủ 5 từ R104. Không có chỉ dẫn hợp lệ dùng tiếp R105 cho kỳ sau hoặc hợp đồng khác. R105 giữ nguyên số dư 5 với lý do `UNKNOWN_PURPOSE`, có người phụ trách xác minh. Việc cùng người gửi, cùng số tiền và gần thời điểm không làm R105 trở thành dữ liệu lặp; chỉ bản nhập lại của chính `BK-4105` bị chặn.

**S0 — không bị xóa khỏi báo cáo vì không có thay đổi trong ngày.** 7 còn nguyên, có mã lý do và hồ sơ nhận diện đang mở. Tuổi tồn tiếp tục tính theo quy tắc đã thống nhất từ khoản gốc, không tính lại từ ngày nhân viên mở màn hình.

### 10.4. Bảng kết quả cuối ngày

| Khoản | Nguồn cần giải thích | Phân bổ còn hiệu lực | Hoàn đã chi | Thu hồi nguồn | Số dư còn quản lý | Trong đó giữ chỗ |
|---|---:|---:|---:|---:|---:|---:|
| S0 | 7 | 0 | 0 | 0 | 7 | 0 |
| R101 | 18 | 18 | 0 | 0 | 0 | 0 |
| R102 | 12 | 9 | 0 | 0 | 3 | 3 |
| R103 | 10 | 0 | 10 | 0 | 0 | 0 |
| R104 | 5 | 5 | 0 | 0 | 0 | 0 |
| R105 | 5 | 0 | 0 | 0 | 5 | 0 |
| **Tổng** | **57** | **32** | **10** | **0** | **15** | **3** |

```text
Tồn cuối = Tồn đầu + Thực nhận mới - Phân bổ ròng - Hoàn đã chi - Giảm nguồn khác
         = 7 + 50 - 32 - 10 - 0
         = 15 triệu đồng

Số chưa bị sử dụng hoặc giữ chỗ = 15 - 3 = 12 triệu đồng
12 = S0 chưa nhận diện 7 + R105 chưa rõ mục đích 5
```

Không được trừ yêu cầu hoàn 3 thêm một lần vào tồn cuối để báo cáo còn 12. Tiền đó chưa chi nên vẫn thuộc số dư 15, chỉ khác là không được dùng cho hành động khác. Cũng không được báo “còn 12 sẵn sàng đóng phí” vì cả hai phần cấu thành đều chưa đủ căn cứ phân bổ.

### 10.5. Bốn quyết định thiết kế và lý do

1. **Dùng từng khoản nguồn, không gộp theo tên người nộp.** Nhờ vậy, R104 và R105 vẫn tách được hai lần chuyển có thật, trong khi bản nhập lại R105 không tạo tiền mới. Nếu gộp theo người nộp và ngày, rất khó biết chính xác đang hoàn lại khoản nào.
2. **Tách nhận diện khỏi sử dụng.** R102 đã biết hợp đồng C nhưng chỉ 9 có đích sử dụng được chấp nhận. Nếu “đã nhận diện” tự động tương đương “đã phân bổ hết”, phần dư 3 sẽ biến mất hoặc làm tăng khoản phí sai.
3. **Giữ chỗ hoàn là một phần của tồn.** R102 có số dư 3 nhưng không được phân bổ tiếp, vì đã có yêu cầu hoàn đang xử lý. Điều này ngăn chi và phân bổ cùng một khoản tiền trong hai luồng song song.
4. **Phân quyền kết luận hiệu lực khỏi thao tác sổ thu.** Kết quả cho A, B, C, D là các dòng phân bổ và bằng chứng thời gian, không phải lệnh tùy ý kích hoạt bảo hiểm. Bộ phận quản lý hợp đồng dùng gói bằng chứng đó cùng điều khoản để quyết định theo thẩm quyền.

### 10.6. Ba ngoại lệ độc lập để thử độ bền của thiết kế

Các nhánh dưới đây là **ba giả định độc lập**, không cộng dồn vào bảng cuối ngày ở trên.

- **Nhánh X — khách rút yêu cầu hoàn R102 khi lệnh chưa gửi.** Nếu kiểm tra cho thấy chưa chi và việc hủy giữ chỗ được chấp thuận, giải phóng giữ chỗ 3 bằng một kết quả có dấu vết. Số dư R102 vẫn là 3, không tăng thành 6. Việc dùng 3 cho mục đích mới vẫn cần chỉ dẫn và điều kiện tương ứng.
- **Nhánh Y — nhận thông báo ngân hàng thu hồi R101 sau khi đã phân bổ.** Không xóa R101 hoặc âm thầm đánh dấu A, B chưa đóng. Mở hồ sơ xác minh nguồn và chuỗi điều chỉnh được duyệt; bàn giao tác động tới nghĩa vụ, ngày đóng phí và quyết định hợp đồng. Nếu nguồn thực bị giảm, mô hình phải xử lý các dòng đã sử dụng để khôi phục phương trình, không để số dư âm tồn tại như kết quả bình thường.
- **Nhánh Z — phát hiện R104 thực ra chỉ dẫn cho một đích khác.** Giữ lịch sử phân bổ D là sự kiện đã xảy ra, tạo yêu cầu đảo liên kết với dòng gốc, kiểm tra các tác động đã phát sinh và chỉ chuyển sang đích mới sau quyết định phù hợp. Không sửa mã hợp đồng trực tiếp trên dòng cũ để làm như sai sót chưa từng tồn tại.

## 11. Hoàn tiền và điều chỉnh: rời hàng chờ đúng cách

### 11.1. Hoàn không phải là thao tác “xóa treo”

Một khoản tiền quá hạn xử lý không tự trở thành thu nhập và cũng không tự phải hoàn cho người vừa gọi điện. Cần xác định bản chất khoản nộp, căn cứ được giữ hoặc phải trả, chủ thể có quyền yêu cầu, tình trạng tranh chấp, nghĩa vụ liên quan và quy trình kiểm soát phù hợp. Khi chưa rõ, chuyển tới tuyến có thẩm quyền thay vì đặt một quy tắc tự động chung.

Với hoàn tiền, gói quyết định cần nêu số tiền, khoản nguồn, lý do, căn cứ người nhận, phương thức hoàn, kiểm tra chống trùng và điều kiện thay đổi thông tin. Ưu tiên đường hoàn có khả năng truy vết về nguồn theo quy trình được phê duyệt; trường hợp đổi tài khoản, nguồn đóng không còn khả dụng hoặc tranh chấp chủ thể phải có bước xác minh tăng cường. Không mặc định chuyển vào tài khoản bất kỳ được gửi kèm tin nhắn.

Nếu lệnh hoàn đã gửi nhưng chưa có kết quả rõ ràng, giữ trạng thái chưa chắc chắn và phần tiền tương ứng. Trước khi gửi lại, phải tra kết quả của lệnh cũ theo cơ chế kênh. Nếu có xác nhận thất bại và quyết định giải phóng giữ chỗ, số dư chưa giữ chỗ tăng lại nhưng tổng tồn không đổi. Nếu chi thành công, số đã hoàn tăng và số dư còn quản lý giảm đúng một lần.

### 11.2. Điều chỉnh khi đã ảnh hưởng nghĩa vụ phí

Sai đích phân bổ có thể đã khiến hệ thống dừng nhắc phí, xác nhận đóng đủ hoặc kích hoạt một bước xử lý hợp đồng. Vì vậy, đảo phân bổ không chỉ là đổi dấu số tiền ở một màn hình. BA cần liệt kê kết quả phụ thuộc, thông điệp phải gửi lại, quyết định cần xem xét và trách nhiệm thông báo cho khách.

Một gói điều chỉnh nên chứa: dòng gốc; loại sai sót; số tiền đề nghị đảo; số tiền đã đảo trước đó; căn cứ mới; ảnh hưởng tới nghĩa vụ; trạng thái hợp đồng liên quan; hồ sơ quyền lợi đang mở; người duyệt; thời điểm và kết quả cuối cùng. Đảo một phần phải không vượt phần còn có thể đảo, và không được tạo đồng thời hai lần tăng lại số dư nguồn do hai yêu cầu giống nhau.

Nếu sau điều chỉnh cần dùng tiền cho đích khác, hãy biểu diễn thành chuỗi có liên kết: đảo hoặc điều chỉnh hợp lệ, khôi phục phần số dư tương ứng, sau đó phân bổ mới theo chỉ dẫn. Cách này giúp giải thích cho khách vì sao kết quả thay đổi, thay vì để một dòng lịch sử duy nhất mang nội dung mới mà không ai biết nội dung cũ.

## 12. Liên hệ với hiệu lực, phiên bản hợp đồng và hồ sơ quyền lợi

Một hồ sơ quyền lợi có thể được mở khi tiền còn trong hàng chờ hoặc khi việc nhận diện đã được sửa sau đó. Bản ghi sổ thu phải cung cấp các sự kiện thật; không cố tự giải quyết tranh luận về trách nhiệm bảo hiểm chỉ bằng một nhãn “chưa phân bổ”.

Bộ phận xem xét quyền lợi cần biết khoản nào có liên quan, căn cứ thực nhận, thời điểm, chỉ dẫn ban đầu và bổ sung, lý do xử lý chậm, quyết định phân bổ cùng mọi điều chỉnh. Từ đó họ dùng **phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện**, điều khoản sản phẩm, ngày hiệu lực liên quan và quyết định có thẩm quyền. Không lấy phiên bản mới nhất đang hiển thị để thay thế lịch sử.

Ví dụ, ngày 10 có sự kiện; ngày 12 mới nhận diện khoản đã thực nhận ngày 08. Cả việc “phân bổ ngày 12 nên sự kiện ngày 10 chắc chắn không được bảo hiểm” lẫn “tiền vào ngày 08 nên chắc chắn được bảo hiểm” đều vượt quá dữ kiện. Cần xem căn cứ công nhận thời điểm đóng phí, tình trạng hợp đồng và những điều kiện khác. Mọi quyết định bổ sung phải lưu riêng, không sửa ngày thực nhận thành ngày khác.

Khoản đóng phí bổ sung cũng không tự tái lập hạn mức đã dùng, tăng số tiền bảo hiểm hoặc thay đổi mức khấu trừ. Nếu có nhiều hồ sơ cùng dùng một hạn mức, bộ phận quyền lợi vẫn phải kiểm tra các khoản đã chi, đã giữ chỗ và còn được sử dụng theo đúng sản phẩm. Sổ thu chỉ nên bàn giao những thay đổi đã được chấp nhận, không tự tăng hạn mức vì còn tiền dư trong hàng chờ.

Với hồ sơ có dấu hiệu trùng yêu cầu hoặc nhiều hồ sơ dùng chung một số tiền còn được chi trả, cần chỉ rõ mã liên kết và tuyến xử lý. Không dùng việc có thêm tiền nộp để bỏ qua việc kiểm tra yêu cầu trùng hoặc dùng hạn mức hai lần. Đồng thời, không giữ việc tra soát tiền trong một hộp thư riêng khiến nhóm quyền lợi không biết có bằng chứng mới có thể ảnh hưởng kết quả đang xem xét.

## 13. Gói bàn giao, hàng chờ và báo cáo vận hành

### 13.1. Một công việc phải có đầu ra quan sát được

Một bản ghi ngoại lệ nên có cấu trúc đủ rõ để người nhận tiếp tục mà không đọc lại toàn bộ trao đổi:

```text
Mã việc: UNAP-R105
Khoản nguồn: R105 / BK-4105 / đúng tài khoản nhận và pháp nhân
Số tiền nguồn: 5.000.000 VND
Đã phân bổ / đã hoàn / giữ chỗ: 0 / 0 / 0
Số dư còn quản lý: 5.000.000 VND
Lý do chờ: chưa rõ mục đích sử dụng
Đã kiểm tra: khoản thật riêng với R104; bản nhập lặp đã được liên kết
Chưa đủ: chỉ dẫn xác thực về hợp đồng và mục đích cho chính R105
Người xử lý và bước tiếp theo: nhóm tra soát, liên hệ qua kênh được phép
Thời điểm theo dõi tiếp: theo mức ưu tiên và quy định nội bộ của ca
Điều kiện đóng việc: dùng hết đúng căn cứ hoặc hoàn tất hướng xử lý được duyệt
Liên kết: nguồn thu, hồ sơ xác minh, chỉ dẫn và mọi kết quả điều chỉnh
```

Đây là nội dung minh họa, không phải bản ghi chứa thông tin khách hàng thật. Khi vận hành, trường người phụ trách phải gắn một người hoặc một hàng đợi có cơ chế nhận việc, không chỉ một tên phòng ban không ai theo dõi.

### 13.2. Tuổi tồn và mức ưu tiên

Tách tuổi khoản tiền từ mốc gốc đã định nghĩa với thời gian đang nằm ở bước hiện tại. Chuyển từ “chưa biết hợp đồng” sang “chờ khách xác nhận” không làm tuổi tồn tổng về 0. Cần giữ ngày thực nhận, ngày mở hồ sơ, ngày chuyển trạng thái và lịch sử tạm dừng nếu có quy tắc tạm dừng thước đo nội bộ.

Mức ưu tiên không chỉ dựa vào số tiền lớn. Một khoản nhỏ nhưng liên quan thời hạn phí gần kề, hồ sơ quyền lợi đang giải quyết, khiếu nại đang mở hoặc dấu hiệu sai chủ thể có thể cần xử lý sớm hơn. Cần thể hiện lý do ưu tiên và tuyến phối hợp; không dùng ưu tiên cao để bỏ qua cổng xác minh.

Thời hạn giải quyết nội bộ, tần suất nhắc và số ngày phân nhóm tuổi tồn phải do đơn vị xác lập theo sản phẩm, kênh và quy định áp dụng. Bài này không đặt một số ngày chung hoặc cho phép tự xử lý tiền khi hết một khoảng thời gian bất kỳ.

### 13.3. Báo cáo phải giải thích được chuyển động của số dư

Nên có đồng thời:

- Bảng chuyển động: tồn đầu, thực nhận mới, phân bổ ròng, hoàn thực chi, giảm nguồn khác, tồn cuối.
- Bảng chi tiết theo khoản nguồn, phần còn lại, lý do, tuổi tồn, chủ thể xử lý và hành động tiếp.
- Phần giữ chỗ: loại yêu cầu, số tiền, trạng thái chưa rõ kết quả, thời gian chưa được xác nhận.
- Chênh lệch giữa sổ thu, nguồn ngân hàng/kênh, sổ nghiệp vụ hợp đồng và sổ kế toán cần đối chiếu.
- Luồng điều chỉnh: số nhận diện nhầm, phân bổ nhầm, đảo phân bổ và thời gian xử lý tác động.
- Chất lượng đầu vào: kênh hoặc mẫu nội dung thường thiếu mã, lý do bị chặn, tình trạng lặp dữ liệu.

Báo cáo tổng hợp phải cho phép đi xuống giao dịch góp vào tổng, với cùng thời điểm chốt và quy tắc cắt kỳ. Một khoản nhận muộn sau thời điểm chốt không được âm thầm chèn vào báo cáo đã phát hành mà không có phiên bản hoặc báo cáo điều chỉnh. Người đọc cần biết đang xem dữ liệu “tại thời điểm chốt” hay trạng thái mới nhất hiện nay.

Không coi số lượng việc được đóng là thước đo duy nhất. Đóng nhầm 100 hồ sơ bằng cách chuyển tiền bừa sang các hợp đồng là kết quả xấu hơn xử lý đúng 80 và giữ 20 ngoại lệ có lý do rõ ràng. Nên theo dõi cả tỷ lệ mở lại, sai đích, sử dụng trùng, thời gian chờ theo nguyên nhân và số vụ ảnh hưởng khách hàng.

## 14. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Các tiêu chí sau là mẫu để BA điều chỉnh theo sản phẩm và hệ thống thực tế. Chúng không thay thế quy trình kế toán, điều khoản hợp đồng hay chính sách phê duyệt của doanh nghiệp.

| Mã | Điều kiện và hành động | Kết quả quan sát được |
|---|---|---|
| AC01 | Chỉ có lệnh thanh toán đang chờ, chưa có bằng chứng thực nhận | Có hồ sơ tra soát nếu cần, không tăng số thực nhận đã xác nhận |
| AC02 | Nhập lại cùng giao dịch nguồn trong phạm vi định danh đã thống nhất | Liên kết dữ liệu lặp, không tạo khoản thu hoặc số dư mới |
| AC03 | Hai lần thực nhận cùng người gửi, cùng số tiền nhưng khác giao dịch nguồn hợp lệ | Có hai khoản nguồn riêng, không tự gộp hoặc bỏ một khoản |
| AC04 | Có nhiều hợp đồng ứng viên nhưng chưa đủ căn cứ chọn | Không tự phân bổ; hiển thị lý do chờ, bằng chứng thiếu và nơi nhận xử lý |
| AC05 | Chỉ dẫn hợp lệ chia 18 cho A 12 và B 6 | Hai dòng phân bổ nối cùng nguồn, tổng 18, số dư nguồn 0 |
| AC06 | Nguồn 12, chỉ có nghĩa vụ C 9 được chỉ dẫn và cho phép nhận | Phân bổ 9, còn 3 chờ đúng lý do; không tạo phí đóng thêm tùy ý |
| AC07 | Còn 3 và đã giữ chỗ hoàn 3, chưa chi thành công | Số dư còn quản lý 3, giữ chỗ 3, phần có thể đề nghị dùng khác bằng 0 |
| AC08 | Lệnh hoàn đã gửi nhưng mất phản hồi | Không coi thất bại chắc chắn, không giải phóng giữ chỗ hoặc gửi lệnh mới thiếu kiểm tra |
| AC09 | Hai thao tác đồng thời vượt số chưa dùng hoặc giữ chỗ | Chỉ phương án đủ điều kiện được ghi nhận, không phát sinh số dư âm |
| AC10 | Cùng yêu cầu phân bổ được gửi lại | Có một kết quả nghiệp vụ có hiệu lực, không giảm tiền lần thứ hai |
| AC11 | Nhận diện ngày 08 khoản thực nhận ngày 05 | Giữ cả hai mốc; quyết định công nhận đóng phí tách riêng với căn cứ |
| AC12 | Phát hiện sai đích sau khi phân bổ | Có chuỗi điều chỉnh nối giao dịch gốc, kiểm soát phần đã đảo và thông báo hệ thống liên quan |
| AC13 | Yêu cầu hoàn sang chủ thể hoặc tài khoản chưa được xác minh | Chặn chi; chuyển đúng tuyến kiểm tra, không dựa riêng vào người gọi điện |
| AC14 | Hợp đồng hoặc sản phẩm chưa cho phép nhận loại phí được đề nghị | Giữ tiền ở trạng thái phù hợp; không thay đổi hiệu lực hoặc quyền lợi để hợp thức hóa |
| AC15 | Chốt ca S0 và R101–R105 như ví dụ | Nguồn 57, phân bổ 32, hoàn chi 10, tồn 15, giữ chỗ trong tồn là 3 |
| AC16 | Mở lại khoản cũ hoặc chuyển người phụ trách | Tuổi tồn gốc không bị đặt lại, lịch sử chuyển bước còn truy được |

Các cổng kiểm tra phải hoạt động ở lần ghi nhận thực tế, không chỉ trên giao diện. Cần kiểm tra cả trường hợp phản hồi đến chậm, hai người thao tác và tiến trình đối soát chạy lại. Mỗi tiêu chí phải có bằng chứng kiểm thử chỉ rõ khoản nguồn, hành động, kết quả từng số dư và trạng thái bên nhận kết quả.

## 15. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả cụ thể | Cách sửa |
|---|---|---|
| Coi mọi tiền vào là phí đã hoàn thành | Khách có thể được xác nhận đóng đủ sai hoặc quyền lợi bị hiểu sai | Tách thực nhận, nhận diện, phân bổ và quyết định hợp đồng |
| Chỉ dùng tên và số tiền để khớp | Chọn nhầm người trùng tên hoặc bỏ một lần chuyển thật | Dùng tham chiếu nguồn, bằng chứng chỉ dẫn và dữ kiện đích |
| Mặc định người nộp là bên mua hoặc người thụ hưởng | Thay vai trò hoặc hoàn cho sai chủ thể | Lưu vai trò riêng và kiểm tra quyền cho từng yêu cầu |
| Chọn hợp đồng có khoản phải thu gần nhất | Ghi nhận phí đúng tiền nhưng sai nghĩa vụ | Chỉ tự động khi có quy tắc duy nhất được duyệt; mơ hồ thì xác minh |
| Dùng phần dư để đóng kỳ tiếp theo mà không có căn cứ | Thực hiện sai ý định hoặc sai điều kiện sản phẩm | Giữ phần dư và lấy chỉ dẫn hoặc quy tắc đã được chấp nhận |
| Trừ yêu cầu hoàn đã duyệt khỏi tồn như đã chi | Báo cáo thiếu tiền và không thấy nghĩa vụ hoàn còn mở | Giữ tiền trong tồn, biểu diễn riêng phần giữ chỗ |
| Cho phân bổ tiền đang giữ chỗ hoàn | Chi và dùng phí cùng một khoản nguồn | Kiểm tra số chưa sử dụng/giữ chỗ tại lúc ghi nhận |
| Giải phóng giữ chỗ vì hết thời gian phản hồi | Có thể hoàn hai lần khi phản hồi đầu đến muộn | Tra kết quả lệnh cũ, chỉ giải phóng khi có căn cứ phù hợp |
| Sửa trực tiếp đích trên dòng phân bổ cũ | Không giải thích được báo cáo trước hoặc thông báo đã gửi | Dùng điều chỉnh liên kết, giữ lịch sử và kiểm tra tác động |
| Lấy ngày phân bổ làm ngày đóng phí cho mọi ca | Xử lý chậm nội bộ có thể làm sai quyết định hợp đồng | Lưu các mốc gốc và quyết định công nhận thời điểm riêng |
| Đặt lại tuổi tồn khi chuyển nhóm | Che giấu khoản kéo dài và bỏ lỡ ưu tiên thực sự | Giữ tuổi khoản nguồn và đo riêng thời gian từng bước |
| Xóa khỏi báo cáo khoản chưa có thay đổi | Không còn đối chiếu được tồn đầu với tồn cuối | Luôn giải thích đầy đủ số dư và các thành phần chuyển động |
| Tự bù tiền giữa loại tiền hoặc pháp nhân | Tổng có vẻ khớp nhưng nguồn và nghĩa vụ không hợp lệ | Tách sổ, quy tắc chuyển/đổi và thẩm quyền cần thiết |
| Thu thông tin hợp đồng vượt nhu cầu tra soát | Rò rỉ dữ liệu của người không liên quan | Chỉ yêu cầu dữ kiện cần thiết, qua kênh và quyền xem phù hợp |

## 16. Bài thực hành

Các bài độc lập với nhau và với ca An Tín, trừ khi đề nêu rõ. Tất cả số tiền là VND, không có phí kênh hay tỷ giá. Hãy nêu cả con số và quyết định cần kiểm soát; không chỉ viết một trạng thái “đã xử lý”.

### Bài 1 — Phần dư có được coi là phí không?

Khoản thực nhận 14.000.000 đã xác minh dành cho hợp đồng P. Chỉ dẫn hợp lệ hiện có là thanh toán nghĩa vụ định kỳ 11.000.000. Phần còn lại chưa có chỉ dẫn, sản phẩm không có quy tắc tự động dùng phần dư đã được áp dụng cho ca này. Không có hoàn hoặc giữ chỗ.

Hãy xác định số được phân bổ, số còn quản lý và hành động tiếp theo. Có được gửi xác nhận “đã đóng thêm 3.000.000” không?

<details>
<summary>Tự đối chiếu bài 1</summary>

Phân bổ 11.000.000 cho nghĩa vụ đã xác minh; số dư còn quản lý là 3.000.000 và chưa bị giữ chỗ. Không được gọi 3.000.000 là phí đóng thêm vì chưa có chỉ dẫn và điều kiện sản phẩm phù hợp. Cần ghi lý do phần dư, người phụ trách và bước lấy chỉ dẫn hoặc xử lý hoàn theo căn cứ được duyệt. Xác nhận cho khách phải mô tả đúng phần đã ghi nhận và phần đang chờ.

</details>

### Bài 2 — Giữ chỗ hoàn và số dư

Một khoản nguồn 20.000.000 đã phân bổ còn hiệu lực 8.000.000. Có 4.000.000 hoàn tiền đã chi thành công. Từ phần còn lại, hệ thống giữ chỗ 5.000.000 cho một yêu cầu hoàn khác chưa chi; không có thu hồi nguồn hoặc hành động nào khác.

Tính số dư còn quản lý, số chưa bị sử dụng hoặc giữ chỗ. Nhân viên có được phân bổ thêm 4.000.000 ngay không? Nếu lệnh hoàn 5.000.000 sau đó được xác nhận chi thành công thì hai con số thay đổi thế nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

Ban đầu số dư còn quản lý `20.000.000 - 8.000.000 - 4.000.000 = 8.000.000`. Trong đó 5.000.000 giữ chỗ nên chỉ còn 3.000.000 chưa bị sử dụng hoặc giữ chỗ. Đề nghị phân bổ 4.000.000 phải bị chặn vì vượt 3.000.000, kể cả khi mục đích hợp lệ. Khi lệnh hoàn 5.000.000 chi thành công, số đã hoàn là 9.000.000, số dư còn quản lý là 3.000.000, giữ chỗ tương ứng được kết thúc; số chưa bị sử dụng hoặc giữ chỗ vẫn 3.000.000. Không trừ thêm giữ chỗ một lần nữa.

</details>

### Bài 3 — Hai khoản giống nhau hay một dòng lặp?

Nguồn ngân hàng đã thống nhất phạm vi định danh. Dữ liệu nhận lần lượt gồm: giao dịch T1 trị giá 6.000.000, giao dịch T2 trị giá 6.000.000 cùng người gửi, và một bản ghi gửi lại chính T1. Cả T1 và T2 đều có bằng chứng thực nhận. Không có thay đổi nội dung hay tranh chấp nguồn.

Có bao nhiêu khoản thực thu và bao nhiêu tiền mới? Cần lưu bằng chứng gì để phân biệt dữ liệu lặp với hai lần chuyển thật? Có nên loại T2 chỉ vì số tiền và người gửi giống T1 không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Có hai khoản thực thu, tổng 12.000.000. Bản gửi lại T1 được liên kết với khoản đã có, không cộng thêm 6.000.000. Giữ mã nguồn trong đúng phạm vi đã thống nhất, tài khoản/pháp nhân nhận, thông tin thời gian, số tiền và dữ liệu đối chiếu cho từng giao dịch. T2 là giao dịch thực riêng nên không được loại chỉ vì tên và số tiền trùng. Chưa có thông tin chỉ dẫn nên cũng không tự kết luận cả hai đều dành cho cùng một nghĩa vụ.

</details>

### Bài 4 — Nhận diện muộn và hồ sơ quyền lợi

Tiền được nguồn xác nhận thực nhận ngày 03, hệ thống nhập ngày 04, nhận diện đúng hợp đồng ngày 07. Ngày 05 có sự kiện được khách thông báo trong hồ sơ quyền lợi. Chưa có kết luận về căn cứ công nhận ngày đóng phí và các điều kiện hợp đồng liên quan.

BA phải giữ và bàn giao những dữ kiện nào? Có thể kết luận được bảo hiểm hay không được bảo hiểm chỉ từ ngày phân bổ không? Việc tra soát có được sửa ngày thực nhận thành ngày 07 cho dễ đối chiếu không?

<details>
<summary>Tự đối chiếu bài 4</summary>

Giữ riêng ngày thực nhận 03, ngày nhập 04, ngày nhận diện 07, thời điểm sự kiện 05, chỉ dẫn gốc/bổ sung, căn cứ nguồn, lý do chậm và quyết định phân bổ. Bàn giao cho nhóm có thẩm quyền xác định thời điểm đóng phí được công nhận, tình trạng hợp đồng và phiên bản có hiệu lực tại thời điểm sự kiện, cùng các điều kiện sản phẩm. Không đủ căn cứ để kết luận quyền lợi chỉ từ ngày phân bổ. Không sửa ngày thực nhận thành 07; quyết định và mốc xử lý phải được lưu thành dữ kiện riêng có dấu vết.

</details>

### Bài 5 — Đảo phân bổ nhầm và nhận lặp yêu cầu

Khoản nguồn 9.000.000 đã bị phân bổ nhầm toàn bộ cho nghĩa vụ Q. Hồ sơ xác minh mới cho thấy đích đúng là nghĩa vụ R, còn cần 7.000.000; 2.000.000 còn lại chưa có chỉ dẫn. Đề giả định người có thẩm quyền đã chấp thuận đảo toàn bộ Q sau khi xem xét tác động, và đủ điều kiện phân bổ 7.000.000 cho R. Yêu cầu phân bổ R bị gửi lại hai lần do lỗi mạng.

Mô tả chuỗi giao dịch, kết quả cuối của nguồn và những liên kết lịch sử phải có. Việc gửi lại có được làm giảm thêm 7.000.000 không?

<details>
<summary>Tự đối chiếu bài 5</summary>

Giữ nguyên dòng phân bổ nhầm Q trong lịch sử, ghi một giao dịch đảo 9.000.000 liên kết đúng dòng gốc theo phê duyệt. Sau đảo, tổng phân bổ còn hiệu lực từ nguồn trở về 0, số dư nguồn là 9.000.000. Ghi đúng một kết quả phân bổ 7.000.000 cho R, cùng mã yêu cầu ổn định hoặc cơ chế chống lặp nghiệp vụ phù hợp; lần gửi lại nhận kết quả cũ hoặc trạng thái đang xử lý, không trừ thêm. Kết quả cuối: phân bổ còn hiệu lực 7.000.000, chưa hoàn, số dư chờ 2.000.000 chưa có chỉ dẫn. Liên kết cần có gồm nguồn, dòng Q, quyết định đảo, giao dịch đảo, chỉ dẫn mới, dòng R và việc thông báo tác động tới các hệ thống liên quan.

</details>

## 17. Câu hỏi tự kiểm tra

1. Vì sao tiền chưa xác định hợp đồng chỉ là một loại trong tiền chờ phân bổ?
2. Người chuyển tiền, bên mua và người thụ hưởng có thể khác nhau như thế nào, và điều đó ảnh hưởng gì tới hoàn tiền?
3. Một giao dịch được nhập hai lần khác hai lần chuyển cùng số tiền ở điểm nào?
4. Vì sao số giữ chỗ hoàn vẫn nằm trong số dư còn quản lý trước khi chi thành công?
5. Nếu số chưa bị sử dụng hoặc giữ chỗ là 5 triệu, có phải được phân bổ 5 triệu cho bất kỳ hợp đồng nào không?
6. Cần giữ riêng những mốc nào để xử lý đúng nhận diện muộn?
7. Vì sao sửa mã hợp đồng trên dòng phân bổ cũ không phải cách điều chỉnh tốt?
8. Cần bàn giao gì khi tiền chờ có liên quan tới một hồ sơ quyền lợi đang mở?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Có khoản đã biết hợp đồng nhưng còn thiếu mục đích, quyết định thẩm định, điều kiện sử dụng hoặc đang chờ hoàn; chúng vẫn phải được theo dõi dù không còn thiếu mã hợp đồng.
2. Người trả thay không tự trở thành bên mua hay người thụ hưởng. Việc hoàn cần căn cứ quyền yêu cầu và người nhận được xác minh theo quy trình, không chỉ dựa tên trong một vai trò bảo hiểm.
3. Dòng lặp trỏ về cùng giao dịch nguồn đã có trong phạm vi định danh phù hợp; hai lần chuyển thật có hai giao dịch nguồn riêng được xác nhận. Số tiền và tên giống nhau không đủ để quyết định.
4. Tiền chưa ra thực tế nên chưa được tính vào hoàn đã chi. Giữ chỗ hạn chế việc dùng cho hành động khác nhưng không làm tổng tiền còn quản lý biến mất.
5. Không. Vẫn phải kiểm tra nguồn, pháp nhân, loại tiền, quyền chỉ dẫn, đích, điều kiện sản phẩm và mọi điều kiện chặn khác.
6. Giữ mốc khởi tạo nếu có, thực nhận/ngày giá trị, tiếp nhận hệ thống, nhận diện, phê duyệt và ghi nhận phân bổ, cùng thời điểm đóng phí được công nhận theo quyết định riêng. Không ghi đè mốc gốc để thay thế nhau.
7. Nó xóa dấu vết về kết quả đã từng được dùng để nhắc phí, báo cáo hoặc quyết định hợp đồng. Điều chỉnh có liên kết cho phép thấy sai ở đâu, ai duyệt và đã xử lý các tác động gì.
8. Bàn giao nguồn, thời điểm, chỉ dẫn, lý do chờ, kết quả xác minh và điều chỉnh; nhóm quyền lợi dùng đúng phiên bản hợp đồng tại sự kiện và quy tắc sản phẩm, không suy kết luận chỉ từ nhãn hàng chờ.

</details>

## 18. Checklist nghiệm thu

- [ ] Định nghĩa rõ khoản thực thu và bằng chứng được chấp nhận cho từng kênh.
- [ ] Không cộng lệnh đang chờ hoặc ảnh chụp chưa đối chiếu thành tiền đã nhận.
- [ ] Có phạm vi định danh giao dịch nguồn đủ để chặn nhập lặp.
- [ ] Không loại hai khoản thu thật chỉ vì cùng tên, ngày và số tiền.
- [ ] Tách người chuyển, bên mua, người được bảo hiểm, người thụ hưởng và chủ thể chỉ dẫn.
- [ ] Tách nhận diện hợp đồng khỏi quyền sử dụng tiền và kết quả phân bổ.
- [ ] Chỉ rõ hợp đồng, nghĩa vụ, kỳ phí hoặc yêu cầu làm đích của từng dòng.
- [ ] Có xử lý một nguồn nhiều đích và nhiều nguồn một nghĩa vụ.
- [ ] Phần dư có lý do, số tiền, người xử lý và bước tiếp theo.
- [ ] Số dư, giữ chỗ, phân bổ, hoàn và giảm nguồn có định nghĩa nhất quán.
- [ ] Cổng kiểm tra số dư hoạt động tại thời điểm ghi nhận, kể cả thao tác đồng thời.
- [ ] Lặp cùng yêu cầu không tạo thêm một lần sử dụng tiền.
- [ ] Hoàn tiền chưa rõ kết quả không bị coi là thất bại chắc chắn hoặc chi thành công giả.
- [ ] Người nhận hoàn và thay đổi thông tin nhận tiền được xác minh đúng thẩm quyền.
- [ ] Có điều chỉnh liên kết giao dịch gốc, không sửa mất lịch sử.
- [ ] Giữ các mốc nguồn và quyết định công nhận đóng phí riêng biệt.
- [ ] Không suy hiệu lực, tăng quyền lợi hoặc phục hồi hạn mức chỉ từ tiền chờ.
- [ ] Có bàn giao tới quản lý hợp đồng/quyền lợi khi bằng chứng tiền thay đổi.
- [ ] Tuổi tồn không đặt lại khi chuyển nhóm, báo cáo truy xuống được từng khoản.
- [ ] Đối chiếu được tồn đầu, phát sinh, sử dụng và tồn cuối theo pháp nhân, loại tiền, thời điểm chốt.

## 19. Kết luận

Một hàng chờ lành mạnh không phải hàng chờ luôn bằng 0. Nó là nơi mỗi khoản tiền còn lại đều có nguồn, lý do chưa dùng, người chịu trách nhiệm, bước giải quyết và lịch sử đủ để bảo vệ quyết định đã đưa ra. Làm rõ những điểm đó giúp doanh nghiệp vừa giảm sai lệch tài chính vừa tránh làm sai nghĩa vụ phí và cam kết bảo hiểm của khách hàng.

Nguyên tắc cốt lõi là: **xác nhận có tiền trước, nhận diện đúng đích và quyền chỉ dẫn, dùng tiền trong điều kiện cho phép, rồi đối chiếu toàn bộ kết quả**. Không bước nào được thay thế bằng một phép dò tên hoặc một lần đổi nhãn trạng thái.

## 20. Tài liệu tham khảo

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Tham chiếu thuật ngữ vai trò tại Điều 4 và phân biệt bảo hiểm tạm thời tại Điều 36; không dùng văn bản này để suy ra một mô hình tài khoản chờ kế toán bắt buộc.
2. [Manulife Việt Nam — Hướng dẫn thanh toán phí bảo hiểm trực tuyến](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/Huong-dan-dong-phi-bao-hiem-truc-tuyen.pdf). Ví dụ nguồn sơ cấp về việc tách thông tin hợp đồng, loại phí và người thanh toán; chỉ áp dụng hướng dẫn doanh nghiệp trong phạm vi được công bố.
3. [Manulife Việt Nam — Hướng dẫn đóng phí bảo hiểm](https://www.manulife.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html). Tham khảo việc lưu chứng từ và xác nhận ghi nhận phí, không sao chép thời hạn hoặc quy tắc kênh thành chuẩn chung.

Các nguồn trên được kiểm tra ngày 17/12/2026. Các bảng trạng thái, công thức kiểm soát, ví dụ An Tín và bài tập là thiết kế minh họa của bài học, không phải trích dẫn quy trình nội bộ của các tổ chức được nêu. Khi triển khai, cần xác nhận phiên bản điều khoản, chính sách thu/hoàn và quy định áp dụng cho đúng thời điểm nghiệp vụ.

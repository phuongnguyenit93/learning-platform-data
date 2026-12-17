# Thực hiện lại theo yêu cầu được phê duyệt và giữ liên kết ca trước

> **Trọng tâm bài học:** Ghi nhận một yêu cầu thực hiện lại từ quyết định đã ban hành, giữ riêng ca trước, ca mới và chuỗi báo cáo của từng ca. **Nguyên tắc cốt lõi:** Chỉ thay đổi đúng đối tượng theo nguồn, quyền và phiên bản; gửi lại hoặc đính chính tài liệu không tạo hoạt động mới, còn nghĩa vụ phí và tiền hoàn cần bằng chứng riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt yêu cầu mới theo quyết định đã có với sửa hành chính, bản báo cáo đính chính và lần gửi lại kỹ thuật.
- Thiết kế quan hệ giữa ca mới, ca trước và đúng phiên bản quyết định, không xóa lịch sử ca trước.
- Tách người nhập, người cung cấp quyết định, người nhận việc, nguồn xác nhận tiến độ và người phê duyệt tài chính.
- Mô tả điều kiện ghi nhận, tiếp nhận, đóng việc hoặc đưa vào hàng đợi bất đồng cho từng đối tượng.
- Đối chiếu số yêu cầu, ca, bản báo cáo, phiên bản và khoản tiền theo từng bên trong một ca giả lập.

## 1. Phạm vi: quản trị quyết định đã ban hành, không quyết định khi nào thực hiện lại

Trong luồng hình ảnh của cơ sở y tế, cụm từ “làm lại ca này” có thể chỉ nhiều thay đổi khác nhau: gửi lại một thông điệp chưa nhận phản hồi, sửa thông tin hành chính, phát hành bản báo cáo đính chính hoặc ghi nhận một yêu cầu thực hiện khác đã được người có thẩm quyền phê duyệt. Nếu phần mềm dùng cùng một thao tác cho mọi trường hợp, một lần gửi lặp có thể trở thành hai dịch vụ; ngược lại, một ca mới có thật có thể bị ghi đè lên ca trước và mất nguồn gốc.

Bài thuộc **BUSINESS_DOMAIN_HEALTHCARE**, vận dụng nền tảng BA trong BUSINESS_ANALYSIS vào chuỗi hồ sơ → lịch hẹn → lượt → chỉ định → ca thực hiện → bản ghi đầu ra → viện phí và bảo hiểm. Trọng tâm là ranh giới đối tượng, quyết định đầu vào, phiên bản, chủ việc, quyền và bằng chứng đối soát; không học lại phương pháp BA tổng quát.

> **Giới hạn bắt buộc:** Mọi mã, người, tổ chức, thời điểm, giá và chính sách trong bài đều giả lập. Quyết định cho thực hiện lại đã được nguồn có thẩm quyền ban hành sẵn; hệ thống vận hành chỉ xác minh và ghi nhận tham chiếu của quyết định đó. Bài không giải thích khi nào cần chụp lại, không đưa tiêu chí chất lượng lâm sàng, không hướng dẫn kỹ thuật, vận hành thiết bị, thông số, thủ thuật, diễn giải ảnh, chẩn đoán hay điều trị. Báo cáo và ảnh chỉ là các tham chiếu trừu tượng, không mở nội dung chuyên môn.

Một hồ sơ hành chính đầy đủ không thay thế việc cho phép thực hiện về mặt chuyên môn. Khi thiếu hoặc mâu thuẫn đầu vào, chức năng trong bài giữ việc xác minh có chủ; không tự quyết định chăm sóc, không suy từ tình trạng thanh toán sang quyết định dừng hay trì hoãn chăm sóc thực tế.

## 2. Bốn hiện tượng phải phân loại trước khi tạo bản ghi

Cùng một ca nguồn có thể được nhắc đến trong nhiều thông điệp. Phần mềm cần phân biệt mục đích của từng thông điệp trước khi thay đổi trạng thái hoặc sinh đối tượng.

| Hiện tượng | Đối tượng thay đổi | Bằng chứng cần có ở mức vận hành | Không được suy ra |
|---|---|---|---|
| Gửi lại do mất phản hồi | Thêm một lần truyền/nhận của cùng yêu cầu | Khóa nguồn, mã yêu cầu, cùng nội dung và phiên bản | Có ca mới hoặc được tính thêm phí |
| Sửa thông tin hành chính | Phiên bản dữ liệu của đúng đối tượng bị sai | Đề nghị sửa, nguồn xác minh, người có quyền và giá trị trước/sau | Có hoạt động thực hiện mới |
| Đính chính bản báo cáo | Phiên bản của cùng một bản báo cáo | Bằng chứng phát hành bản đính chính và quan hệ thay thế phiên bản | Ca trước bị xóa hoặc có phí dịch vụ mới |
| Yêu cầu thực hiện lại đã được phê duyệt | Yêu cầu/phạm vi công việc mới theo chính sách đã xác định | Quyết định có mã, nguồn, phiên bản, phạm vi và chủ thể có thẩm quyền | Tự hủy ca cũ, tự miễn phí hoặc tự tính thêm tiền |

Ví dụ: hệ thống nhận lại `MSG-06-02` hai lần vì bên gửi không thấy phản hồi. Nếu đó vẫn là nội dung `CD-06-02/v1`, kết quả đúng là một yêu cầu với hai lần nhận, không phải hai yêu cầu. Nếu lần thứ hai giữ cùng mã nhưng đổi ca trước được tham chiếu, đây là mâu thuẫn nội dung cần xử lý, không được coi là một lần gửi lại vô hại.

Một báo cáo `BC-06-01/v2` sửa tham chiếu hành chính của `v1` cũng khác với báo cáo `BC-06-02/v1` thuộc ca mới. Chuỗi phiên bản trả lời “cùng tài liệu đã thay đổi thế nào”; chuỗi ca trả lời “những hoạt động nào đã được ghi nhận riêng”. Hai câu hỏi không dùng chung một bộ đếm.

### 2.1. Phân loại chưa rõ phải là một trạng thái có trách nhiệm

Nếu nội dung đầu vào chỉ ghi “làm lại” nhưng không xác định là sửa dữ liệu hay một yêu cầu đã được phê duyệt, BA không bổ sung ý nghĩa thay người gửi. Tạo việc làm rõ có nguồn, người theo dõi, câu hỏi còn thiếu và mốc rà soát hành chính. Chưa được sinh một ca hiệu lực hoặc hủy ca trước chỉ để đưa hồ sơ ra khỏi hàng đợi.

Mốc rà soát minh họa trong bài là mục tiêu quản trị dữ liệu, không phải thời hạn lâm sàng hoặc quy định pháp lý.

## 3. Các đối tượng và định danh cần giữ riêng

Không lấy mã hồ sơ, mã lịch hoặc mã báo cáo làm khóa thay cho toàn bộ hành trình. Mỗi đối tượng có nguồn chịu trách nhiệm, thời điểm và vòng đời riêng.

| Đối tượng | Ý nghĩa trong mô hình | Ví dụ giả lập | Điều cần giữ riêng |
|---|---|---|---|
| Hồ sơ người bệnh | Bản ghi đại diện cho một chủ thể | `HS-06-A` | Ánh xạ định danh được xác minh, không chỉ họ tên |
| Lịch hẹn tiếp nhận | Cam kết thời gian của hoạt động tiếp nhận | `LH-06-A` | Một lịch không chứng minh có bao nhiêu ca đã thực hiện |
| Lượt dịch vụ | Ngữ cảnh phục vụ theo chính sách cơ sở | `LK-06-A` | Không tự mở hoặc đóng lượt chỉ vì nhận thông điệp |
| Chỉ định/yêu cầu dịch vụ | Phạm vi được yêu cầu từ nguồn có thẩm quyền | `CD-06-01`, `CD-06-02` | Tách mã yêu cầu, phiên bản nội dung và ý nghĩa từng phạm vi |
| Quyết định đầu vào | Căn cứ đã ban hành để ghi nhận yêu cầu thực hiện lại | `QD-06/v1` | Tác giả quyết định khác người nhập tham chiếu |
| Công việc điều phối | Việc hành chính phải được giao và nhận | `CV-06-02` | Gửi, nhận kỹ thuật và nhận trách nhiệm là các mốc khác nhau |
| Ca thực hiện | Đơn vị hoạt động được nguồn có quyền ghi nhận | `CA-06-01`, `CA-06-02` | Giữ bằng chứng của từng ca, không đổi số lần bằng bản in |
| Lịch dịch vụ/giữ chỗ | Cam kết thời gian và nguồn lực của ca được xếp | `LICH-06-02` | Có hạn, phạm vi và phiên bản; không phải bằng chứng đã thực hiện |
| Bản báo cáo/đầu ra | Tài liệu trừu tượng liên kết đến ca và yêu cầu | `BC-06-01/v2`, `BC-06-02/v1` | Phát hành, phiên bản hiện hành, quyền xem và xác nhận thông báo |
| Tài khoản/dòng phí | Nghĩa vụ tài chính theo căn cứ riêng | `TK-06-A`, `PG-06-02` | Không nhân theo số công việc, ca hiển thị hay số phiên bản báo cáo |
| Giao dịch tiền | Sự kiện thu hoặc hoàn đã được nguồn xác nhận | `THU-NB-06`, `HOAN-06` | Mã giao dịch, người nộp/nhận, phân bổ và kết quả |

Các ID phải có không gian cấp phát. `CA-006` ở cơ sở A không mặc nhiên là `CA-006` ở cơ sở B. Bộ tham chiếu nên thể hiện loại đối tượng, hệ thống/cơ sở cấp mã, ID, phiên bản khi cần và căn cứ ánh xạ. Không xác nhận liên kết chỉ vì hai ID nhìn giống nhau.

### 3.1. Cùng lượt hay khác lượt là quy tắc được khai báo

Trong ca chính của bài, chính sách giả lập cho phép hai ca thuộc cùng `LK-06-A`, nhưng mỗi ca mới có chỉ định riêng. Đây không phải yêu cầu bắt buộc đối với mọi cơ sở hoặc chuẩn trao đổi.

Một cơ sở khác có thể quản lý nhiều lần đáp ứng trên cùng yêu cầu hoặc yêu cầu một lượt mới. BA cần ghi rõ cách đếm, liên kết và phân quyền theo chính sách ấy. Dù chọn mô hình nào, vẫn phải truy được phạm vi của từng lần, quyết định cho phép, phần đã được đáp ứng và căn cứ tính phí; không dùng việc đổi cấu trúc mã để xóa hoạt động đã xảy ra.

## 4. Quyết định được phê duyệt là đầu vào có nguồn và phiên bản

Chức năng điều phối không tạo ra quyết định chuyên môn. Nó cần biết quyết định nào được cung cấp, áp dụng cho đối tượng nào và tại mốc ghi nhận còn đủ căn cứ để sử dụng hay không.

| Nhóm dữ liệu | Dữ kiện cần nêu trong đặc tả | Trường hợp cần chuyển làm rõ |
|---|---|---|
| Nguồn quyết định | Hệ thống/cơ sở cấp, mã quyết định, phiên bản | Có tệp đính kèm nhưng không biết nguồn hoặc mã |
| Chủ thể và ngữ cảnh | Hồ sơ chuẩn, lượt, chỉ định và ca trước | Một quyết định tham chiếu ca thuộc hồ sơ khác |
| Người chịu trách nhiệm | Vai trò ban hành và bằng chứng thẩm quyền tại thời điểm phù hợp | Người nhập dữ liệu được ghi nhầm là người phê duyệt |
| Phạm vi được cho phép | Tham chiếu phạm vi đã được nguồn có thẩm quyền xác nhận | Chỉ có câu “làm lại” không xác định được đối tượng |
| Hiệu lực | Thời điểm có hiệu lực, trạng thái, phiên bản thay thế nếu có | Có thông tin đã rút hoặc có bản mới mâu thuẫn |
| Quan hệ với ca trước | Loại liên kết và đúng ID/phiên bản đầu vào | Dùng nhãn chung “thay thế” nhưng không rõ thay điều gì |
| Quyền sử dụng | Ai được xem tham chiếu và ai được xác nhận ghi nhận | Được thấy ID nhưng không có quyền sử dụng trong phạm vi tổ chức |
| Tài chính | Mã hồ sơ/phê duyệt tài chính riêng nếu đã có | Nhầm quyết định thực hiện lại với quyết định miễn hoặc hoàn phí |

Bài chỉ dùng **mã phạm vi trừu tượng**, không giải thích nội dung chuyên môn trong quyết định. Người kiểm tra hành chính xác minh cấu trúc tham chiếu, nguồn, quyền và tình trạng hiệu lực; họ không đánh giá quyết định ấy có phù hợp với tình trạng sức khỏe hay không.

### 4.1. Cập nhật quyết định không phải cập nhật thầm yêu cầu đã nhận

Nếu `QD-06/v2` đến sau khi đơn vị nhận đã chấp nhận yêu cầu dựa trên `v1`, cần lập hồ sơ tác động:

- Nội dung tham chiếu nào đã đổi và có ảnh hưởng phạm vi đã nhận hay không?
- Nơi nhận đang giữ phiên bản yêu cầu nào?
- Công việc đã ở mốc nào theo bằng chứng nguồn?
- Ai có quyền kết luận sử dụng tiếp, thay đổi hoặc đóng phạm vi cũ?
- Bằng chứng phản hồi nào còn phải có để cập nhật đầu việc liên quan?

Không thay `v1` thành `v2` trên bản ghi lịch sử rồi mô tả như thể nơi nhận đã biết bản mới từ đầu. Tình trạng chưa rõ phải giữ cả hai nguồn, một chủ việc xử lý và mốc rà soát; không tự rút quyết định chuyên môn.

## 5. Liên kết ca trước và ca mới: không mặc định “lặp” là “thay thế”

Quan hệ giữa các ca cần có ý nghĩa nghiệp vụ riêng. Tên trường quan hệ bên dưới là thiết kế nội bộ của bài học, không khẳng định là tên trường chuẩn FHIR.

| Quan hệ | Câu hỏi được trả lời | Ví dụ | Giới hạn |
|---|---|---|---|
| `repeat_of` | Ca nào là đầu mối lịch sử của yêu cầu thực hiện lại này? | `CA-06-02 → CA-06-01` | Không tự vô hiệu hóa ca trước hoặc báo cáo trước |
| `authorized_by` | Yêu cầu/ca mới dựa trên quyết định nào? | `CD-06-02 → QD-06/v1` | Không thay cho bằng chứng tiếp nhận hoặc thực hiện |
| `fulfills` | Ca đáp ứng phạm vi yêu cầu nào? | `CA-06-02 → CD-06-02/v1` | Không được gắn sang chỉ định cũ chỉ vì cùng mã dịch vụ |
| `report_for` | Bản báo cáo mô tả đầu ra của ca nào? | `BC-06-02 → CA-06-02` | Không suy từ tồn tại tài liệu sang việc người nhận đã được thông báo |
| `supersedes_version` | Phiên bản nào của cùng tài liệu đã bị thay bằng bản mới? | `BC-06-01/v2 → v1` | Không mang nghĩa có ca mới |
| `corrects_link` | Bản ghi nào đính chính một liên kết sai? | `DC-LK-06 → LK-REL-06/v1` | Giữ bản sai như lịch sử, không xóa nguồn |

### 5.1. Dữ liệu tối thiểu của một liên kết có thể kiểm tra

Một dòng quan hệ không chỉ có hai mã. Cần có ID quan hệ, loại quan hệ, hai đầu tham chiếu có nguồn cấp, phiên bản được sử dụng, thời điểm hiệu lực, trạng thái, căn cứ, người đề nghị/xác nhận và quan hệ đính chính nếu có.

Các bất biến nên được đặc tả rõ:

1. Không có quan hệ tự tham chiếu `CA-X repeat_of CA-X`.
2. Không tạo vòng A → B → A trong chuỗi liên hệ lịch sử của ca học tập.
3. Không gắn ca khác chủ thể khi chưa có ánh xạ định danh đã được phê duyệt và còn phù hợp.
4. Một ca mới có một phạm vi thực hiện được nhận biết rõ; không lấy nhiều lần gửi làm nhiều phạm vi.
5. Quyết định cho phép và quan hệ ca trước được ghim theo dữ kiện dùng tại thời điểm xác nhận; bản mới không xóa bản đã sử dụng.
6. Một ca mới không tự làm báo cáo ca trước mất hiệu lực. Tình trạng từng tài liệu do đúng nguồn phát hành xác nhận.
7. Sửa quan hệ không tự tạo hoạt động chuyên môn hoặc giao dịch tiền.

Nếu cơ sở cần chuỗi nhiều lần, từng ca tiếp theo vẫn giữ ID riêng cùng căn cứ của lần đó. Không suy từ một quyết định cho một ca sang quyền tạo số lượng ca không giới hạn.

## 6. Năm trục trạng thái không được gộp thành “đã làm lại”

| Trục | Trạng thái minh họa | Nguồn có trách nhiệm | Không thay thế được |
|---|---|---|---|
| Ghi nhận quyết định | Chưa xác minh, hợp lệ theo phạm vi, có bản mới cần rà soát | Đầu mối quản trị quyết định | Tiếp nhận của đơn vị thực hiện |
| Yêu cầu và điều phối | Nháp, chờ nhận, đã nhận, chờ xử lý ngoại lệ, đóng phạm vi | Bên gửi/nhận theo ma trận quyền | Xác nhận hoạt động thật |
| Ca thực hiện | Chưa có xác nhận, đang được nguồn báo tiến độ, đã được nguồn xác nhận kết thúc | Nguồn được phân quyền ghi nhận tiến độ | Phát hành báo cáo |
| Đầu ra và thông báo | Chưa có bản phát hành, đã phát hành, có đính chính, thông báo chờ xác nhận | Nguồn phát hành và đầu mối theo dõi | Đã thanh toán đủ |
| Tài chính | Chưa đối soát, đã ghi nghĩa vụ, còn phải thu, phải hoàn, hoàn chờ xác minh, đã đối soát | Viện phí/thu ngân theo quyền | Hoàn tất toàn bộ hành trình |

Các nhãn ở đây là mô hình nội bộ, không phải danh sách mã chuẩn. Một công việc hành chính có thể đóng khi đầu ra của nó đã được nghiệm thu dù công nợ còn mở, nhưng báo cáo phải nói rõ phạm vi đã đóng và đầu mối theo dõi phần còn lại.

### 6.1. Bảng chuyển trạng thái ghi nhận yêu cầu

| Từ | Sự kiện/bằng chứng | Sang | Kiểm soát bắt buộc |
|---|---|---|---|
| Nháp | Đã đủ tham chiếu và người nhập nộp hồ sơ | Chờ kiểm tra | Lưu bản nộp; chưa đưa vào hàng đợi hiệu lực |
| Chờ kiểm tra | Nguồn, quyền và phiên bản quyết định được xác minh | Chờ nhận việc | Đúng ca trước, chủ thể và phạm vi |
| Chờ kiểm tra | Thiếu/mâu thuẫn đầu vào | Ngoại lệ có chủ | Không tự tạo quyết định còn thiếu |
| Chờ nhận việc | Đơn vị nhận xác nhận đúng bản | Đã nhận | Lưu người, thời gian, phạm vi và mã phản hồi |
| Chờ nhận việc | Nơi nhận từ chối hành chính hoặc phản hồi cũ | Còn chờ xử lý | Giữ chủ bên gửi và lý do, không giả đã nhận |
| Đã nhận | Có quyết định đầu vào mới hoặc liên kết bị tranh chấp | Chờ rà soát tác động | Không ghi đè phạm vi đã nhận hoặc xóa phần đã xảy ra |
| Đã nhận | Đủ đầu ra và xác nhận theo phạm vi việc hành chính | Đóng việc điều phối | Tài liệu, thông báo, viện phí còn mở vẫn có chủ riêng |

Việc chuyển trạng thái ca thực hiện không được thực hiện chỉ bằng bảng này. Nó cần nguồn xác nhận riêng trong hệ thống giả lập.

## 7. Vai trò và quyền phải gắn với hành động cụ thể

| Vai trò giả lập | Được làm trong ca học tập | Không được suy ra |
|---|---|---|
| Đầu mối cung cấp quyết định | Cung cấp/đính chính tham chiếu quyết định từ nguồn sở hữu | Tự sửa mọi đối tượng ở hệ thống nhận |
| Nhân viên nhập hành chính | Lập hồ sơ nháp, đối chiếu trường bắt buộc, chuyển làm rõ | Trở thành tác giả quyết định chỉ vì là người nhập |
| Điều phối viên | Gửi việc, theo dõi phản hồi, giữ liên kết ca/lịch và phân công ngoại lệ | Quyền sửa báo cáo hoặc phê duyệt miễn phí |
| Đơn vị nhận | Chấp nhận/từ chối phạm vi hành chính được giao, cung cấp trạng thái qua nguồn hợp lệ | Xác nhận cho phiên bản chưa xem hoặc tạo thêm ca ngoài phạm vi |
| Nguồn phát hành | Cung cấp ID, phiên bản và tình trạng bản báo cáo | Quyền hoàn tiền hoặc tự thay chủ thể của ca |
| Viện phí | Kiểm tra căn cứ phí, bên chịu và điều chỉnh được duyệt | Tạo ca mới để giải thích một khoản thu |
| Người duyệt hoàn | Phê duyệt đúng số tiền, nguồn và người có quyền nhận trong phạm vi được giao | Bằng chứng đã chi hoàn |
| Thu ngân | Thực hiện và đối soát giao dịch theo phê duyệt | Sửa quyết định, quan hệ ca hoặc báo cáo |
| Quản trị dữ liệu | Xử lý sai liên kết theo quy trình có thẩm quyền | Xóa lịch sử để báo cáo trông khớp |

Cùng một cá nhân có thể được giao nhiều vai trò trong mô hình thật, nhưng hệ thống vẫn cần ghi vai trò, phạm vi và căn cứ của từng thao tác. Có quyền xem ca trước không mặc nhiên có quyền sửa ca trước; có quyền xem báo cáo mới không mặc nhiên được mở toàn bộ lịch sử của chủ thể.

Phản hồi từ một người đã hết phân công cần được giữ như bằng chứng nhận được, nhưng không được dùng để chuyển quyền chỉ vì người đó từng có quyền trong ca trước.

## 8. Luồng đầu-cuối từ tiếp nhận quyết định đến đối soát

```mermaid
flowchart TD
    A["Nhận tham chiếu quyết định đã ban hành"] --> B["Phân loại mục đích thông điệp"]
    B --> C{"Yêu cầu thực hiện khác đã có căn cứ?"}
    C -- Chưa rõ --> X["Mở việc làm rõ và giữ chủ theo dõi"]
    C -- Có --> D["Đối chiếu chủ thể ca trước phạm vi và phiên bản"]
    D --> E{"Nguồn quyền và liên kết hợp lệ?"}
    E -- Không --> X
    E -- Có --> F["Ghi yêu cầu và quan hệ có lịch sử"]
    F --> G["Gửi việc và chờ nhận đúng phiên bản"]
    G --> H{"Đã có xác nhận nhận hợp lệ?"}
    H -- Chưa --> I["Giữ trách nhiệm bên gửi và xử lý ngoại lệ"]
    H -- Có --> J["Theo dõi ca mới từ nguồn được phép"]
    J --> K["Liên kết đầu ra và theo dõi thông báo riêng"]
    K --> L["Đối soát số lượng quan hệ nghĩa vụ và tiền"]
    L --> M["Lưu kết luận theo phạm vi và các việc còn mở"]
```

Sơ đồ mô tả quản trị dữ liệu và trách nhiệm, không mô tả cách tạo ra hoạt động thực tế hoặc quyết định chuyên môn.

### 8.1. Tiếp nhận và phân loại

Ghi nguồn gửi, mã thông điệp, mã yêu cầu nghiệp vụ, phiên bản, thời điểm nguồn và thời điểm nhận. Kiểm tra đây là yêu cầu mới theo quyết định hay lần gửi lại. Không dùng thời điểm hệ thống nhận được làm bằng chứng thời điểm quyết định được ban hành.

### 8.2. Đối chiếu bộ tham chiếu

Kiểm tra loại ID, nguồn cấp, quan hệ hồ sơ–lượt–chỉ định–ca trước và phiên bản quyết định. Hồ sơ nghi trùng cần luồng xác minh định danh có thẩm quyền; không tự gộp vì cùng tên rồi nối ca mới. Lịch hẹn bị đặt trùng cần được xử lý ở sổ lịch, không bằng cách xóa một ca nguồn đã có bằng chứng.

### 8.3. Tạo hồ sơ điều phối có ranh giới

Theo chính sách của ca học tập, ghi yêu cầu mới và quan hệ `repeat_of`, `authorized_by`. Lưu khóa chống tác động lặp theo nguồn/yêu cầu/phiên bản. Chỉ mở phạm vi hành chính đã được xác minh; chưa có quyền đưa ca mới vào lịch hoặc hàng đợi hiệu lực thì giữ trạng thái chờ theo quy tắc.

### 8.4. Giao và nhận việc đúng phiên bản

Bên gửi chịu trách nhiệm theo dõi đến khi bên nhận xác nhận hợp lệ. Phản hồi phải gắn đúng yêu cầu, bản nội dung và phạm vi. Một tín hiệu đường truyền hoặc việc dòng xuất hiện trên màn hình không phải nhận trách nhiệm. Khi gửi lại, tìm hồ sơ cũ, không tạo thêm một công việc độc lập chỉ để có mã khác.

### 8.5. Ghi nhận tiến độ và đầu ra từ nguồn được phân quyền

Ca mới giữ liên kết tới ca trước nhưng có chuỗi bằng chứng riêng. Nếu nguồn có quyền cung cấp xác nhận kết thúc ca, hệ thống ghi nhận sự kiện đó; nó không tự phát hành báo cáo. Báo cáo ca trước được đính chính không được gắn làm báo cáo của ca mới chỉ vì đến sau lúc tạo ca mới.

### 8.6. Đối soát và đóng đúng phạm vi

Đối soát số yêu cầu, ca, tài liệu/phiên bản, quan hệ và nghĩa vụ. Việc ghi nhận yêu cầu, giao nhận, phát hành tài liệu, thông báo và hoàn tiền có điều kiện đóng riêng. Kết luận phải cho thấy phần đã khớp, phần chưa có bằng chứng và chủ việc tiếp theo.

## 9. Sản phẩm mẫu: giữ ca trước và quản lý một yêu cầu được phê duyệt mới

### 9.1. Bộ dữ kiện đóng của tình huống

Cơ sở giả lập `CS-06` sử dụng một lượt `LK-06-A`, hồ sơ chuẩn `HS-06-A`. Hai dịch vụ đều dùng mã trừu tượng `DV-A`; bài không giải thích nội dung dịch vụ. Ngày D và mọi mốc sau đây dùng UTC+07:00. Các khoản tiền không có thuế, phí cổng thanh toán, tiền ứng trước ngoài phạm vi hoặc giao dịch ngoại tệ.

Ca trước đã có:

- Chỉ định `CD-06-01/v1`, ca `CA-06-01`, bằng chứng kết thúc từ nguồn có thẩm quyền ở ngày D−1.
- Báo cáo `BC-06-01/v1` được phát hành ngày D−1; ở ngày D có `v2` chỉ sửa tham chiếu hành chính theo quyết định của nguồn phát hành. Không có hoạt động mới từ việc sửa báo cáo.
- Phí hợp lệ 800.000 đồng: người bệnh chịu 320.000, bảo hiểm giả lập chịu 480.000. Trách nhiệm bảo hiểm đã được nguồn có quyền xác nhận trong ca, không phải quyền lợi mới dự kiến.
- Người bệnh đã nộp 320.000, bảo hiểm đã trả 180.000. Do đó còn phải thu bảo hiểm 300.000 cho ca trước.

Đầu vào mới đã được cung cấp:

- Quyết định `QD-06/v1` do nguồn `NG-QD-06` có thẩm quyền phát hành, tham chiếu ca trước và cho ghi nhận đúng một yêu cầu mới `CD-06-02/v1` theo phạm vi `PV-06-B`. Không diễn giải căn cứ chuyên môn của quyết định.
- Chính sách giả lập `CS-MA-06/v3` quy định tạo mã chỉ định và mã ca mới trong cùng lượt; quan hệ `repeat_of` giữ ca trước, không thay hoặc xóa nó.
- Phê duyệt tài chính riêng `QD-TC-06/v1`: giá niêm yết ca mới 500.000, giảm 100.000, nghĩa vụ cuối 400.000; người bệnh 160.000, bảo hiểm 240.000. Bảo hiểm chưa trả phần ca mới.
- Người bệnh đã nộp trước 280.000 cho yêu cầu mới, có chứng từ và phân bổ đúng vào tài khoản của ca. Chính sách ca yêu cầu hoàn phần dư đã được xác định cho đúng người có quyền nhận, không giữ làm ứng trước.
- Không có cơ chế cộng thêm phí theo số thông điệp, lần gửi, công việc điều phối hoặc bản báo cáo.

### 9.2. Dòng thời gian và người chịu trách nhiệm

| Mốc ngày D | Sự kiện đã xác nhận trong dữ kiện | Kết quả hành chính đúng | Không được kết luận |
|---|---|---|---|
| 09:00 | Hệ thống nhận `QD-06/v1` | Lập việc kiểm tra nguồn/phạm vi, điều phối A theo dõi | Đã có ca mới hoàn thành |
| 09:05 | Người có quyền xác minh bộ tham chiếu và chính sách mã | Tạo `CD-06-02/v1`, hồ sơ dự kiến `CA-06-02`, quan hệ tới `CA-06-01` và quyết định | Ca trước bị hủy |
| 09:06 | B ghi nhận tiếp nhận kỹ thuật `MSG-06-02`, nội dung CD-06-02/v1 | Một lần nhận của cùng công việc `CV-06-02` | Đơn vị B đã nhận trách nhiệm |
| 09:07 | Nhận lại chính `MSG-06-02` cùng nội dung | Thêm dấu vết truyền, trả lại kết quả tiếp nhận cũ | Có `CD-06-03` hoặc ca thứ ba |
| 09:10 | B xác nhận nhận đúng `CD-06-02/v1` | B nhận trách nhiệm phạm vi được giao, A giữ việc theo dõi thông báo nếu có | B được sửa báo cáo ca trước |
| 09:12 | Nguồn phát hành cung cấp `BC-06-01/v2` | Gắn v2 vào ca trước, giữ v1 và quan hệ đính chính | Có báo cáo cho ca mới |
| 10:00 | Nguồn được phép cung cấp xác nhận kết thúc `CA-06-02` | Ghi một ca mới đã được xác nhận; yêu cầu được đối chiếu theo chính sách | Báo cáo mới đã phát hành hoặc đã thanh toán đủ |
| 10:20 | Nguồn phát hành cung cấp `BC-06-02/v1` | Liên kết với đúng `CA-06-02` và `CD-06-02`; theo dõi thông báo theo quyền | Người nhận đã đọc hoặc chấp nhận nội dung |
| 10:25 | Chốt đợt đối soát; hoàn mới được duyệt | Lưu bảng tiền trước chi và một việc hoàn 120.000 do viện phí theo dõi | Đã hoàn chỉ vì có phê duyệt |
| 10:30 | Nguồn chi xác nhận `HOAN-06` thành công 120.000 | Ghi thực hoàn đúng một lần, liên kết thu gốc/phê duyệt | Bảo hiểm đã trả số còn thiếu |

Trong ca này chỉ có hai lần nhận kỹ thuật của yêu cầu mới ở 09:06 và 09:07, nhưng một chỉ định mới, một công việc điều phối mới và một ca mới. Hai mốc kỹ thuật không được dùng thay cho hai ca. Các mốc đã xảy ra ở ngày D−1 là lịch sử của ca trước, không bị tính như hoạt động phát sinh ngày D.

### 9.3. Bảng quan hệ cuối ca

| Bản ghi | Liên kết hiện hành | Căn cứ | Phần lịch sử vẫn giữ |
|---|---|---|---|
| `CA-06-01` | `CD-06-01/v1`, `LK-06-A`, `HS-06-A` | Nguồn và bằng chứng ngày D−1 | Tất cả mốc và ID gốc |
| `CD-06-02/v1` | `QD-06/v1`, phạm vi `PV-06-B` | Kết luận xác minh 09:05 | Bản nộp, người nhập và nguồn quyết định riêng |
| `CA-06-02` | Đáp ứng `CD-06-02/v1`; `repeat_of CA-06-01` | Chính sách `CS-MA-06/v3` và xác nhận của B | Không đổi CA-06-01 thành chưa thực hiện |
| `BC-06-01/v2` | Báo cáo của `CA-06-01`, thay v1 của cùng báo cáo | Quyết định phát hành đính chính của nguồn | v1 còn tra theo quyền, không dùng làm bản hiện hành |
| `BC-06-02/v1` | Báo cáo của `CA-06-02` | Nguồn phát hành 10:20 | Không sao chép thành phiên bản 3 của BC-06-01 |
| `HOAN-06` | Hoàn từ khoản nộp 280.000 của yêu cầu mới | `QD-TC-06/v1`, phê duyệt hoàn và xác nhận 10:30 | Chứng từ thu ban đầu không sửa thành 160.000 |

Kết luận số lượng: **hai chỉ định, hai ca, hai tài liệu báo cáo và ba phiên bản báo cáo**. Trong đó ca trước có một tài liệu/hai phiên bản; ca mới có một tài liệu/một phiên bản. Quan hệ lặp ca không gộp hai tài liệu thành một, còn phiên bản báo cáo không tạo ca thứ ba.

### 9.4. Sổ phí và trách nhiệm theo bên

| Dòng sổ | Phạm vi/căn cứ | Giá trị | Người bệnh | Bảo hiểm giả lập |
|---|---|---:|---:|---:|
| `PG-06-01` | Ca trước, nghĩa vụ không đổi | +800.000 | +320.000 | +480.000 |
| `PG-06-02` | Ca mới, giá niêm yết theo ca | +500.000 | +200.000 | +300.000 |
| `DC-06-02` | Giảm theo phê duyệt tài chính riêng, tham chiếu PG-06-02 | −100.000 | −40.000 | −60.000 |
| **Nghĩa vụ hiện hành** | Hai ca, không tính theo bản tin | **1.200.000** | **480.000** | **720.000** |

Cách phân bổ dòng giảm đã được quyết định `QD-TC-06/v1` cung cấp trong tình huống; không suy tỷ lệ này cho ca khác. Phí ca mới ròng 400.000 = 160.000 người bệnh + 240.000 bảo hiểm. Giá trị cũ 800.000 không được ghi âm chỉ vì có `repeat_of`.

Phê duyệt thực hiện lại và phê duyệt tài chính là hai bằng chứng khác nhau. Có `QD-06/v1` chưa đủ để tự tính ca mới miễn phí; có quyết định giảm phí cũng không tự tạo quyền thực hiện một ca mới.

### 9.5. Tiền trước và sau hoàn

Tiền đã được nguồn thanh toán xác nhận trước 10:25:

- Người bệnh: 320.000 cho ca trước + 280.000 cho yêu cầu mới = 600.000.
- Bảo hiểm: 180.000 cho ca trước, 0 cho ca mới.
- Tổng tiền nhận: 780.000.
- Phải thu bảo hiểm: 300.000 ca trước + 240.000 ca mới = 540.000.
- Người bệnh dư theo phạm vi đã đối soát: 280.000 − 160.000 = 120.000, được duyệt hoàn.

| Chỉ tiêu | 10:25, mới duyệt hoàn | Sau xác nhận chi 10:30 |
|---|---:|---:|
| Nghĩa vụ ròng hai ca | 1.200.000 | 1.200.000 |
| Người bệnh đã nộp lũy kế | 600.000 | 600.000 |
| Bảo hiểm đã trả lũy kế | 180.000 | 180.000 |
| Đã hoàn người bệnh | 0 | 120.000 |
| Tiền thuần theo sổ đã xác nhận | 780.000 | 660.000 |
| Còn phải thu bảo hiểm | 540.000 | 540.000 |
| Còn phải hoàn người bệnh | 120.000 | 0 |

Đối chiếu trước chi: **1.200.000 = 780.000 + 540.000 − 120.000**.

Đối chiếu sau chi: **1.200.000 = 660.000 + 540.000**.

Sau hoàn, tiền người bệnh ròng 480.000 bằng nghĩa vụ của họ; bảo hiểm đã trả 180.000 và còn 540.000 bằng nghĩa vụ 720.000. Khoản 120.000 trả lại người nộp không được bù cho công nợ bảo hiểm để báo đã thu đủ. Đã hoàn xong cũng không có nghĩa tài khoản đã tất toán vì còn phải thu bảo hiểm.

Hai bảng là hai ảnh chụp độc lập theo mốc. Báo cáo 10:25 chưa thể ghi đã biết giao dịch thành công lúc 10:30. Nếu giao dịch chưa rõ kết quả, bảng theo sổ giữ khoản phải hoàn và chủ việc tra giao dịch gốc; không khẳng định nguồn chi chắc chắn chưa trả, không gửi một lệnh khác để bỏ qua giao dịch đang xác minh.

### 9.6. Bộ đầu ra nghiệm thu và lý do thiết kế

Bộ sản phẩm hành chính sau đây được dựng từ dữ kiện đã có, không phát sinh quyết định chuyên môn hoặc giao dịch thật. Mỗi dòng là một phạm vi nghiệm thu, không phải một nút đóng toàn bộ hồ sơ.

| Đầu ra | Nội dung cần bàn giao và điều kiện đạt |
|---|---|
| Sổ phân loại tiếp nhận | Một yêu cầu mới CD-06-02/v1; hai lần nhận kỹ thuật cùng MSG-06-02; một công việc CV-06-02. Bản nhận lặp chỉ thêm lưu vết, không tăng ca hoặc phí. |
| Hồ sơ quan hệ và giao nhận | CA-06-02 có repeat_of CA-06-01, authorized_by QD-06/v1, đúng HS-06-A/LK-06-A/PV-06-B; lưu xác minh 09:05 và xác nhận trách nhiệm B 09:10 riêng tín hiệu kỹ thuật 09:06. |
| Danh mục ca và báo cáo lúc 10:25 | Hai ca đã được nguồn xác nhận kết thúc; hai tài liệu/ba phiên bản, hai bản hiện hành là BC-06-01/v2 và BC-06-02/v1. Lưu v1 cũ theo quyền; việc thông báo chưa có bằng chứng thì còn mở với chủ theo dõi. |
| Bảng viện phí lúc 10:25 | Nghĩa vụ 1.200.000 = NB 480.000 + BH 720.000; đã nhận 780.000; phải thu BH 540.000; phải hoàn NB 120.000; viện phí theo dõi việc hoàn chưa có bằng chứng chi. |
| Bản bổ sung sau 10:30 | HOAN-06 được xác nhận thành công đúng một lần: đã hoàn 120.000, tiền thuần 660.000, phải thu BH 540.000. Giữ bản chốt 10:25 và liên kết bản bổ sung, không sửa ảnh chụp cũ. |

**Bốn lý do thiết kế:**

1. Tách định danh nghiệp vụ khỏi định danh lần truyền để một thông điệp gửi lại không nhân yêu cầu, công việc hoặc khoản thu; nội dung khác trên cùng phiên bản phải được giữ như mâu thuẫn để nguồn giải quyết.
2. Tách quan hệ giữa ca với quan hệ phiên bản báo cáo để sửa tài liệu ca trước không đáp ứng nhầm đầu ra ca mới. Cách này cũng ngăn phép nối bảng biến ba phiên bản thành ba dịch vụ.
3. Giữ phiên bản và hai mốc thời gian nguồn/ghi nhận để chứng minh B đã nhận bản nào và hệ thống biết bằng chứng gì tại từng lần chốt. Xác nhận 10:30 không được xuất hiện như dữ kiện đã biết lúc 10:25.
4. Đóng từng phạm vi và đối chiếu từng bên vì chấp nhận công việc không cấp quyền báo cáo, phê duyệt ca mới không miễn phí, và hoàn NB không xóa nợ BH. Mỗi phần còn mở phải có chủ, căn cứ và mốc rà soát theo chính sách giả lập.

| Mã | Given — dữ kiện | When — sự kiện hành chính | Then — kết quả nghiệm thu |
|---|---|---|---|
| SP-01 | CD-06-02/v1 đã được nhận kỹ thuật | Nhận lại MSG-06-02 cùng nội dung | Giữ một yêu cầu/công việc/ca mới, thêm dấu vết nhận; không có dòng phí mới. |
| SP-02 | CA-06-02 đang chờ đầu ra riêng | BC-06-01/v2 đến từ nguồn phát hành | Chỉ chuỗi báo cáo CA-06-01 đổi bản hiện hành, vẫn giữ v1; không đóng việc chờ BC-06-02. |
| SP-03 | Đã có bằng chứng nguồn xác nhận hai ca kết thúc và phát hành các báo cáo trong tình huống | Chốt danh mục sau 10:20 | Hai ca, hai tài liệu, ba phiên bản, hai bản hiện hành; quyền xem kiểm tra theo từng tài liệu. |
| SP-04 | HOAN-06 mới được duyệt ở 10:25 | Lập bảng tiền tại 10:25 | Tiền theo sổ 780.000, phải thu 540.000, phải hoàn 120.000; 1.200.000 = 780.000 + 540.000 − 120.000. |
| SP-05 | Đã ghi HOAN-06 thành công 120.000 | Nhận lại cùng thông báo thành công | Không chi/ghi hoàn lần hai; thuần vẫn 660.000, phải thu vẫn 540.000; giữ lịch sử tiếp nhận lặp. |

**Nhánh biên:** Nếu QD-06/v2 đề nghị đổi ca trước sau khi B đã chấp nhận v1, mở hồ sơ tác động với chủ điều phối và nguồn sở hữu quyết định; lưu bản B thực sự đã nhận, kiểm tra định danh, quyền và xác nhận phạm vi mới trước khi đính chính đúng nguồn. Không đổi ngầm quan hệ cũ, không xóa ca hoặc báo cáo đã phát sinh, không tự ra quyết định về hoạt động thực tế. Nếu kết quả HOAN-06 chưa rõ, giữ một hồ sơ chờ xác minh theo mã gốc và chủ việc viện phí; không tạo lệnh khác mã hoặc ghi chắc chắn đã/chưa chi khi thiếu bằng chứng.

## 10. Ngoại lệ và cách bảo toàn trách nhiệm

| Ngoại lệ | Xử lý ở mức hành chính | Bằng chứng để kết luận | Điều không được làm |
|---|---|---|---|
| Quyết định tham chiếu ca khác hồ sơ | Mở bất đồng liên kết, giao đúng người xác minh | Căn cứ định danh và đính chính có quyền | Đổi mã hồ sơ cho khớp hoặc tự gộp |
| Cùng mã yêu cầu, cùng phiên bản, khác nội dung | Giữ thông điệp như mâu thuẫn, không áp đè | Kết luận của nguồn sở hữu về bản đúng | Coi đó là gửi lại thông thường |
| B nhận v1 sau khi bên gửi đã có v2 | Giữ phản hồi v1 như lịch sử, đối chiếu tác động | ACK hợp lệ gắn bản hiện hành hoặc quyết định xử lý ngoại lệ | Đổi ACK v1 thành ACK v2 |
| Quyết định bị rút sau khi nơi nhận đã nhận việc | Ghi nguồn rút và mở hồ sơ tác động | Kết luận từ người có thẩm quyền và xác nhận các bên bị ảnh hưởng | Tự xóa ca mới hoặc đảo phần đã xảy ra |
| Báo cáo ca cũ được đính chính | Cập nhật chuỗi báo cáo cũ và thông báo theo quyền | ID tài liệu, ca nguồn, quan hệ phiên bản | Gắn nó làm đầu ra của ca mới |
| Một yêu cầu được đưa vào hai hàng đợi | Xác minh phạm vi độc quyền và bên có trách nhiệm theo căn cứ nhận việc | Quyết định giao/nhận hợp lệ trên đúng phiên bản | Xóa phần đã làm hoặc coi cả hai cùng được phép từ nhãn “đã gửi” |
| Nguồn xác nhận tiến độ không truy cập được | Giữ trạng thái dữ kiện chưa đủ và chủ việc đối soát | Phản hồi/căn cứ đáng tin cậy từ nguồn | Suy kết thúc từ lịch đã qua giờ |
| Hoàn bị mất phản hồi | Giữ một hồ sơ hoàn chờ xác minh, tra mã gốc | Kết quả giao dịch có thẩm quyền và đối soát nguồn tiền | Tạo lần hoàn mới khác mã khi kết quả cũ còn mơ hồ |
| Người nhận hết quyền xem lịch sử | Hạn chế dữ liệu theo quyền; giao việc xác minh qua đầu mối được phép | Phân công và phạm vi truy cập hiện hành | Gửi bản sao toàn bộ hồ sơ để vượt quyền |

### 10.1. Liên kết ca trước sai được phát hiện sau phát hành

Không “sửa nhanh” một cột ca trước rồi xóa quan hệ cũ. Hồ sơ đính chính cần chỉ ra:

1. Bản liên kết nào bị tranh chấp và ai phát hiện bằng chứng gì.
2. Những báo cáo, thông báo, công việc, báo cáo tổng hợp và sổ phí nào đã sử dụng liên kết đó.
3. Nguồn sở hữu có quyền ban hành quan hệ đúng, phiên bản thay thế và thời điểm hiệu lực.
4. Các nơi nhận cần được thông báo theo quyền và phản hồi còn thiếu.
5. Kết quả đối soát lại số lượng và tiền; không mặc định sửa liên kết luôn dẫn đến giảm phí hoặc chi hoàn.

Nếu đã có tiền ra hoặc dữ liệu đã được tải, một thao tác thu hồi liên kết ở hệ thống gửi không chứng minh mọi nơi đã xóa hoặc ngừng sử dụng bản cũ. Phải ghi điều có thể xác nhận và theo dõi phần không quan sát được theo quy trình được phê duyệt.

## 11. Bảng kiểm chứng nghiệp vụ cho ca chính

| Mã | Dữ kiện và hành động kiểm thử trên dữ liệu giả lập | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Nhận QD-06/v1 rồi người nhập lưu hồ sơ | Lưu riêng người nhập và nguồn/người chịu trách nhiệm quyết định; chưa có ca đã hoàn thành |
| AC-02 | Quyết định không xác định được ca trước hoặc phạm vi | Giữ việc làm rõ có chủ và mốc rà soát; chưa tạo ca hiệu lực để phục vụ |
| AC-03 | Gửi lại MSG-06-02 cùng nội dung | Vẫn một CD-06-02, một công việc, một ca mới; có hai dấu vết nhận |
| AC-04 | Giữ MSG-06-02 nhưng thay tham chiếu ca trước | Báo mâu thuẫn, không ghi đè nội dung đã nhận |
| AC-05 | B xác nhận đúng CD-06-02/v1 | Chuyển trách nhiệm đúng phạm vi; không cấp quyền sửa BC-06-01 |
| AC-06 | BC-06-01/v2 đến sau tạo ca mới | Vẫn thuộc CA-06-01; bản v1 còn lịch sử; không tạo ca thứ ba |
| AC-07 | Nguồn xác nhận CA-06-02 kết thúc lúc 10:00 | Trục ca cập nhật; trước 10:20 chưa báo đã có BC-06-02 phát hành |
| AC-08 | Chốt số đếm sau phát hành 10:20 | Hai chỉ định, hai ca, hai tài liệu, ba phiên bản; không đếm mỗi lần nhận thành dịch vụ |
| AC-09 | Đối soát phí ca cũ và mới | Nghĩa vụ 1.200.000, NB 480.000/BH 720.000; ca cũ không tự bị đảo |
| AC-10 | Hoàn mới được duyệt lúc 10:25 | Tiền theo sổ 780.000, phải thu 540.000, phải hoàn 120.000; chưa ghi đã chi |
| AC-11 | HOAN-06 thành công rồi nhận lại cùng thông báo | Một lần hoàn 120.000; thuần 660.000, phải thu 540.000; có dấu vết lần nhận lại |
| AC-12 | Chỉ vai trò điều phối yêu cầu sửa giá hoặc đọc toàn bộ báo cáo cũ | Từ chối phần vượt quyền, giữ việc theo dõi và đầu mối xử lý; không chuyển dữ liệu không cần thiết |

Các ca kiểm thử không yêu cầu hệ thống thực hiện dịch vụ hay phát lệnh giao dịch thật. Chúng chỉ kiểm chứng phản ánh dữ kiện, quyền và số liệu trong mô hình học tập.

## 12. Lưu vết phải dựng lại được cả quyết định lẫn thời điểm biết dữ kiện

Cần tách ba lớp bằng chứng:

- **Sổ sự kiện nghiệp vụ:** đã nhận yêu cầu nào, ai nhận việc, trạng thái ca nào do nguồn nào xác nhận, tài liệu nào được phát hành.
- **Nguồn gốc dữ liệu:** phiên bản đối tượng được tạo hoặc sửa từ đầu vào nào, hoạt động đính chính nào và vai trò nào chịu trách nhiệm.
- **Nhật ký truy cập:** ai đã đọc, xuất hoặc yêu cầu thay đổi gì; thao tác có được cho phép hay không, trong phạm vi nào.

Một dòng nhật ký tối thiểu nên có mã sự kiện, đối tượng đích và phiên bản, loại hành động, thời điểm hiệu lực tại nguồn, thời điểm ghi nhận, nguồn gửi, tài khoản/vai trò thao tác, căn cứ, mã tương quan và kết quả. Chỉ lưu nội dung nhạy cảm khi thực sự cần theo quyền; không sao chép toàn bộ nội dung báo cáo vào nhật ký để tiện đối soát.

Ví dụ mô tả sự kiện hành chính, không phải schema triển khai đầy đủ:

```text
EV-06-ACK
Đích: CD-06-02/v1; CV-06-02
Hành động: B chấp nhận phạm vi PV-06-B
Căn cứ đầu vào: QD-06/v1; liên kết tới CA-06-01 đã xác minh
Người/vai trò: NV-B-06 trong phạm vi phân công đang hiệu lực
Thời điểm nguồn: D 09:10 UTC+07:00
Thời điểm ghi nhận: D 09:10:20 UTC+07:00
Kết quả: chấp nhận đúng bản; không có quyền sửa báo cáo hoặc viện phí
Mã tương quan: ACK-06-02-01
```

Không dùng việc có một mã log để kết luận đã phê duyệt hoặc đã chi tiền. Nhật ký tham chiếu bằng chứng tương ứng, không thay thế bằng chứng đó. Khi nguồn sửa một thời điểm hiệu lực, lưu cả dữ kiện cũ và lý do chạy lại báo cáo, không viết lại lịch sử “hệ thống đã biết gì” tại một mốc trước đó.

## 13. Màn hình và báo cáo không nên che mất ca nguồn

Một màn hình chi tiết ca mới có thể hiển thị:

- Ca mới, yêu cầu, lượt và hồ sơ theo quyền; quan hệ rõ tên với ca trước.
- Tham chiếu quyết định/phiên bản và trạng thái xác minh, không lộ nội dung ngoài nhu cầu vai trò.
- Chủ việc hiện tại, nơi nhận đã xác nhận bản nào và phần còn chờ.
- Trạng thái ca, bản báo cáo và thông báo trên các dòng riêng.
- Liên kết “xem lịch sử được phép” thay vì sao chép toàn bộ báo cáo cũ lên màn hình mới.
- Tóm tắt tài chính có nhãn nghĩa vụ, đã thu, phải thu và phải hoàn; chưa có căn cứ thì nêu chưa xác minh.

Đối với báo cáo tổng hợp, cần khai báo một dòng là chỉ định, ca, tài liệu hay phiên bản. Ca chính có hai tài liệu/ba phiên bản không được cho ra ba dịch vụ chỉ vì nối bảng báo cáo với bảng ca rồi đếm dòng. Sổ thông điệp và sổ tiền phải tổng hợp theo khóa đúng trước khi nối, không khử trùng bằng cách loại các dòng có cùng số tiền.

Các chỉ số vận hành phù hợp có thể là số hồ sơ thiếu tham chiếu, số liên kết chờ xác nhận, thời gian chờ nhận việc và số ngoại lệ còn thiếu nguồn. Không dùng số ca thực hiện lại hoặc thời gian xử lý hành chính để suy ra chất lượng chuyên môn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả đối với nghiệp vụ | Cách làm rõ trong đặc tả |
|---|---|---|
| Đổi CA-06-01 thành chưa làm rồi dùng lại mã | Mất sự thật về ca trước và báo cáo đã phát hành | Giữ ca trước; tạo ca mới theo chính sách và quan hệ có căn cứ |
| Thấy cùng mã dịch vụ thì kết luận trùng | Có thể gộp mất một yêu cầu độc lập đã được phê duyệt | Đối chiếu quyết định, phạm vi, ID nguồn và kết luận có thẩm quyền |
| Gửi lại tạo một chỉ định mới | Nhân công việc, ca và phí | Tách khóa nghiệp vụ khỏi lần truyền; cùng nội dung tìm về hồ sơ cũ |
| Bản báo cáo v2 được coi là ca lần hai | Đếm sai số dịch vụ, thu thêm không có căn cứ | Tách ID tài liệu, phiên bản và quan hệ với ca |
| Người nhập được ghi là người phê duyệt | Không chứng minh được trách nhiệm nguồn | Lưu riêng người thao tác và vai trò ban hành quyết định |
| Quyết định thực hiện lại tự tạo miễn phí | Nhầm hai thẩm quyền, sai phân bổ viện phí | Dùng phê duyệt tài chính riêng hoặc giữ việc đối soát chưa kết luận |
| Hoàn mới được duyệt đã trừ khỏi tiền giữ | Báo sai số tiền thực tế và đóng mất việc hoàn | Phân biệt phê duyệt, lệnh gửi, kết quả xác nhận và đối soát |
| Bù tiền dư NB cho nợ BH | Che quyền nhận hoàn và sai chủ thể công nợ | Đối chiếu từng bên, nguồn thu, phê duyệt và người có quyền nhận |
| Có QD/v2 thì sửa mọi bản ghi lịch sử thành v2 | Mất căn cứ nơi nhận thực sự từng chấp nhận | Giữ ảnh chụp, ghi tác động và xác nhận phiên bản kế tiếp |
| Đóng việc điều phối làm đóng tài chính | Khoản phải thu hoặc phải hoàn biến mất khỏi theo dõi | Điều kiện đóng riêng, liên kết đầu mối và trạng thái còn mở |
| Nối được ca trước thì cho xem mọi báo cáo | Quyền bị mở rộng chỉ bằng quan hệ dữ liệu | Kiểm tra từng tài liệu/hành động/phạm vi, giới hạn trường hiển thị |

## Bài thực hành

Mỗi bài dưới đây bắt đầu từ bộ dữ kiện riêng. Không cộng số của các bài vào ca chính hoặc cộng lẫn các lần chạy thử. Người học chỉ mô hình hóa hồ sơ, không tạo quyết định chuyên môn, không liên hệ hay giao dịch thật.

### Bài A — Ba bản tin nhưng bao nhiêu ca mới?

Ca nguồn `CA-A01` đã kết thúc và có báo cáo `BC-A01/v1`. Quyết định giả lập `QD-A/v1` cho ghi nhận đúng một yêu cầu `CD-A02/v1`, cùng hồ sơ/lượt, liên kết tới CA-A01. Bên nhận nhận ba thông điệp:

1. `MSG-A1`, yêu cầu CD-A02/v1, phạm vi `P-A`, tham chiếu CA-A01.
2. Nhận lại chính MSG-A1 với cùng dấu nội dung.
3. `MSG-A2`, vẫn CD-A02/v1 nhưng tham chiếu `CA-X99`; chưa có xác minh cho thay đổi này.

Bên nhận đã chấp nhận dữ kiện thứ nhất. Chưa có xác nhận hoạt động hoặc tài liệu của ca mới.

Yêu cầu: lập bảng phân loại từng lần nhận; nêu số yêu cầu hiệu lực, công việc điều phối và ca đã hoàn thành mà dữ kiện cho phép kết luận; xác định ai giữ việc mâu thuẫn và bằng chứng cần trước khi sửa. Viết hai tiêu chí kiểm chứng chống tác động lặp và chống ghi đè cùng phiên bản.

### Bài B — Bản báo cáo cũ đến sau yêu cầu mới

Có hai ca `CA-B01` và `CA-B02` theo hai yêu cầu riêng, cùng hồ sơ đã được xác minh. CA-B02 liên kết repeat_of CA-B01. Báo cáo `BC-B01/v1` của CA-B01 đã phát hành; nguồn gửi `BC-B01/v2` đính chính tham chiếu hành chính lúc 11:00 và hệ thống nhận đúng bản lúc 11:01. Mốc 10:50 nguồn đã xác nhận CA-B02 kết thúc, nhưng báo cáo BC-B02 chưa phát hành. 11:10 mới nhận `BC-B02/v1`. Vai trò điều phối chỉ được xem metadata cần thiết, không được mở nội dung hoặc sửa báo cáo.

Yêu cầu: lập ảnh chụp 11:05 và 11:15 về ca, tài liệu và phiên bản; chỉ ra vì sao BC-B01/v2 không hoàn thành nghĩa vụ phát hành BC-B02; mô tả quyền và việc theo dõi còn mở mà không thay đổi nội dung tài liệu.

### Bài C — Tính nghĩa vụ và tiền theo từng bên

Đây là hai ca độc lập với ca chính. Ca trước có phí 600.000, NB chịu 240.000 và đã nộp đủ; BH chịu 360.000, đã trả 100.000. Ca mới có giá gốc 450.000, quyết định tài chính giả lập giảm 50.000; nghĩa vụ cuối 400.000, NB 160.000/BH 240.000. NB đã tạm nộp 260.000 cho ca mới; BH chưa trả ca mới. Cả hai ca đã được nguồn xác nhận kết thúc, không có phí khác, ứng trước ngoài phạm vi hoặc tiền chưa phân bổ. Người có quyền đã duyệt hoàn phần NB dư, nhưng lúc T1 chưa có chứng từ chi. Lúc T2 nguồn chi xác nhận đã hoàn đủ phần dư thành công.

Yêu cầu: lập bảng phí ròng, nghĩa vụ NB/BH, tiền đã nhận, phải thu BH, phải hoàn NB và tiền thuần tại T1/T2. Nêu vì sao quyết định giảm 50.000 không đồng nghĩa khoản hoàn là 50.000; giữ nguyên những chứng từ nào; nếu thông báo thành công T2 đến hai lần thì số tiền nào không được tăng lần hai.

### Bài D — Ca trước bị nối nhầm sau khi bên nhận đã nhận việc

Yêu cầu `CD-D02/v1` được nhận theo `QD-D/v1`, tham chiếu CA-D01 thuộc hồ sơ HS-D1. Sau đó nguồn quản trị phát hiện QD-D/v1 tham chiếu sai; có bản đính chính `QD-D/v2` và đề nghị liên kết CA-D09 thuộc HS-D9. Chưa có ánh xạ định danh được phê duyệt giữa HS-D1/HS-D9; chưa biết nguồn đã xác nhận hoạt động cho ca mới hay chưa. Người nhập đề nghị “sửa thẳng ca trước và mã hồ sơ để hết cảnh báo”. Viện phí chưa có quyết định điều chỉnh tiền.

Yêu cầu: thiết kế hồ sơ ngoại lệ, người theo dõi, dữ liệu cần xác minh, phạm vi chưa được tự áp dụng; mô tả cách xử lý phản hồi v1 đến muộn và bằng chứng để đính chính đúng nguồn. Nêu rõ những gì không được xóa hoặc tự kết luận về thực hiện, báo cáo và tài chính.

<details>
<summary>Đáp án gợi ý Bài A–D</summary>

**A — Phân loại và giữ một yêu cầu hiệu lực**

| Lần nhận | Phân loại | Tác động được phép |
|---|---|---|
| MSG-A1 lần đầu | Yêu cầu nghiệp vụ mới đã có căn cứ | Một CD-A02/v1 và một công việc; ghi nhận việc bên nhận đã chấp nhận đúng bản. |
| MSG-A1 lần hai | Gửi lại cùng thông điệp/nội dung | Thêm dấu vết nhận, trả kết quả cũ; không tăng yêu cầu, ca hoặc phí. |
| MSG-A2 | Cùng yêu cầu/phiên bản nhưng nội dung khác | Giữ bản mâu thuẫn, không áp đè CA-A01 bằng CA-X99 khi chưa được nguồn xác minh. |

Có ba lần nhận, hai mã thông điệp khác nhau, **một yêu cầu hiệu lực và một công việc điều phối mới**. Chưa có bằng chứng kết thúc ca mới nên **số ca mới đã hoàn thành được xác nhận là 0**; CA-A01 đã kết thúc là lịch sử ca nguồn, không phải ca mới. Không suy từ việc nhận yêu cầu rằng hoạt động thực tế đã hoặc chưa xảy ra.

Điều phối giữ việc mâu thuẫn, chuyển nguồn sở hữu quyết định/yêu cầu và đầu mối định danh có thẩm quyền xác minh ca đúng, phiên bản, phạm vi và tác động tới bên đã nhận; lưu cả hai nội dung cùng kết luận trước khi đính chính. Hai tiêu chí kiểm chứng:

- Given đã có kết quả nhận MSG-A1; When nhận lại cùng nội dung; Then vẫn một CD-A02/v1/một công việc, chỉ tăng dấu vết nhận.
- Given CD-A02/v1 đang tham chiếu CA-A01; When MSG-A2 giữ phiên bản nhưng đổi ca; Then mở mâu thuẫn có chủ, không sửa quan hệ hiệu lực hay che bản đã chấp nhận.

**B — Hai ảnh chụp báo cáo tách biệt**

| Mốc | Ca | Tài liệu và phiên bản đã nhận | Bản hiện hành và việc còn mở |
|---|---|---|---|
| 11:05 | Hai ca; CA-B02 có xác nhận kết thúc 10:50. Đề không cho mốc kết thúc CA-B01 nên không tự bổ sung. | Một tài liệu BC-B01, hai phiên bản v1/v2 | BC-B01/v2 hiện hành; BC-B02 chưa phát hành theo dữ kiện, giữ việc chờ nguồn phát hành và chủ điều phối theo dõi. |
| 11:15 | Vẫn hai ca, không tạo ca thứ ba từ v2 | Hai tài liệu BC-B01 và BC-B02, tổng ba phiên bản | BC-B01/v2 và BC-B02/v1 hiện hành; giữ lịch sử BC-B01/v1 theo quyền. |

BC-B01/v2 thuộc CA-B01 và chỉ sửa tham chiếu hành chính; thời điểm đến sau yêu cầu CA-B02 không đổi đối tượng được đáp ứng. Điều phối đối chiếu ID/phiên bản và metadata được cấp, không mở hoặc sửa nội dung báo cáo. Việc thông báo, xác nhận nơi nhận và khoản tiền chưa được đề cung cấp bằng chứng thì không tự kết luận đã xong; mỗi phần còn mở giữ chủ theo quy trình. Không suy từ việc nhận tài liệu rằng người có quyền đã đọc.

**C — Không nhầm giảm nghĩa vụ với hoàn tiền dư**

| Chỉ tiêu | T1: mới duyệt hoàn | T2: đã có xác nhận chi |
|---|---:|---:|
| Phí ca trước + ca mới ròng | 600.000 + 400.000 = 1.000.000 | 1.000.000 |
| Nghĩa vụ NB | 240.000 + 160.000 = 400.000 | 400.000 |
| Nghĩa vụ BH | 360.000 + 240.000 = 600.000 | 600.000 |
| NB đã nộp lũy kế | 240.000 + 260.000 = 500.000 | 500.000 |
| BH đã trả lũy kế | 100.000 | 100.000 |
| Tổng nhận lũy kế | 600.000 | 600.000 |
| Đã hoàn NB | 0 | 100.000 |
| Phải hoàn NB | 260.000 − 160.000 = 100.000 | 0 |
| Phải thu BH | (360.000 − 100.000) + 240.000 = 500.000 | 500.000 |
| Tiền thuần theo sổ đã xác nhận | 600.000 | 500.000 |

T1: **1.000.000 = 600.000 + 500.000 − 100.000**. T2: **1.000.000 = 500.000 + 500.000**. Khoản giảm 50.000 là chênh giá gốc 450.000 với nghĩa vụ ca mới 400.000; khoản hoàn 100.000 là NB nộp 260.000 trừ nghĩa vụ NB 160.000, nên hai đại lượng không đồng nhất. Đề không cho phân bổ 50.000 giảm theo bên nên không tự thêm một tỷ lệ giảm.

Giữ chứng từ thu gốc 240.000/260.000 của NB và 100.000 của BH, dòng giá gốc/điều chỉnh được duyệt, phê duyệt hoàn và xác nhận chi T2; không sửa chứng từ nộp 260.000 thành 160.000. Thông báo thành công cùng giao dịch đến hai lần chỉ thêm dấu vết, không tăng tổng hoàn quá 100.000, không giảm tiền thuần lần hai, không giảm phải thu BH. T1 không được dùng bằng chứng T2 như đã biết từ trước.

**D — Đính chính liên kết phải có kiểm soát tác động**

Mở một hồ sơ bất đồng gắn CD-D02/v1, QD-D/v1, QD-D/v2, CA-D01/HS-D1 và đề nghị CA-D09/HS-D9; lưu nguồn phát hiện, hai thời điểm nguồn/ghi nhận, nội dung đã nhận, người đề nghị và lý do. Điều phối giữ đầu mối, phân việc nguồn sở hữu quyết định xác minh phiên bản/phạm vi; quản trị định danh có thẩm quyền xác minh quan hệ hai hồ sơ; bên nhận và nguồn tiến độ xác nhận phần việc thực sự đã xảy ra. Viện phí giữ đối soát riêng.

Bản QD-D/v2 tự nó chưa thay cho ánh xạ định danh được phê duyệt, chưa chứng minh việc đổi bệnh nhân hoặc ca là hợp lệ tại hệ thống nhận. Vì thiếu căn cứ này và chưa rõ tiến độ, không sửa thẳng hồ sơ/ca trước, không tự áp phạm vi mới và không quyết định hoạt động thực tế. Cần kết luận liên kết đúng từ nguồn có quyền, bằng chứng định danh, đối tượng/phiên bản đích, thời điểm hiệu lực, đánh giá tác động và xác nhận của các bên bị ảnh hưởng trước khi đính chính có lịch sử.

ACK v1 đến muộn được giữ là bằng chứng bên nhận từng xác nhận đúng v1, đối chiếu thời điểm và phạm vi; không đổi nhãn thành ACK v2. Phạm vi mới cần xác nhận đúng bản hoặc kết luận xử lý ngoại lệ có thẩm quyền. Không xóa QD-D/v1, liên kết cũ, ACK, sự kiện ca, báo cáo, lịch sử truy cập hoặc chứng từ; không suy chưa/có thực hiện, không gắn báo cáo ca khác và không tự giảm phí, hoàn tiền hay đảo sổ khi chưa có quyết định tài chính. Phần chưa xác minh phải còn chủ và điều kiện đóng, không kết luận toàn bộ hồ sơ đã sạch chỉ vì cảnh báo biến mất.

</details>

## 14. Câu hỏi cần chốt trước khi bàn giao đặc tả

- Một quyết định cho phép phạm vi nào và bao nhiêu yêu cầu? Nguồn nào chịu trách nhiệm về hiệu lực và đính chính?
- Cơ sở dùng một yêu cầu/nhiều lần đáp ứng hay tạo yêu cầu mới? Cách giữ lượt và đếm ca đã được thống nhất chưa?
- Loại quan hệ nào chỉ giữ lịch sử, loại nào thay phiên bản tài liệu và ai có quyền xác nhận từng loại?
- Mốc nào chuyển trách nhiệm hành chính từ bên gửi sang bên nhận? Nếu từ chối, quá hạn hoặc nhận sai phiên bản thì ai giữ việc?
- Ca trước còn giữ nguyên báo cáo, nghĩa vụ và quyền truy cập nào sau khi có ca mới?
- Bản sửa nào không có hoạt động mới? Bằng chứng nào ngăn đề xuất phí theo số bản báo cáo?
- Người nào duyệt giảm nghĩa vụ, người nào duyệt hoàn và nguồn nào chứng minh tiền đã ra? Có tiền của bên thứ ba chưa nhận không?
- Báo cáo tổng hợp chọn hạt dữ liệu và mốc biết dữ kiện thế nào? Các nguồn tới muộn được bổ sung mà không viết lại ảnh chụp cũ ra sao?
- Khi phát hiện liên kết sai sau phát hành, những nơi sử dụng nào phải được đối soát lại và bằng chứng đóng việc là gì?

## Câu hỏi tự kiểm tra

1. Vì sao cùng mã dịch vụ và cùng lượt chưa đủ để kết luận hai yêu cầu là trùng?
2. Quan hệ repeat_of giữa ca khác supersedes_version giữa báo cáo ở đâu? Nhầm hai quan hệ làm sai số đếm thế nào?
3. Một phản hồi tiếp nhận kỹ thuật chứng minh được gì và chưa chứng minh được gì về trách nhiệm nhận việc?
4. Quyết định cho yêu cầu mới có tự tạo quyền xem báo cáo cũ hoặc miễn phí ca mới không? Vì sao?
5. Vì sao ảnh chụp tiền lúc 10:25 không được dùng số thuần 660.000 dù sau đó hoàn thành công lúc 10:30?
6. Nếu người đã xác nhận nhận việc hợp lệ sau đó bị thu hồi quyền xem lịch sử, cần giữ và thay đổi những gì?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã dịch vụ/lượt chỉ là thuộc tính chung; hai yêu cầu có thể có quyết định, phạm vi và định danh nghiệp vụ độc lập. Phải đối chiếu nguồn, phiên bản và kết luận có thẩm quyền; không gộp vì giống tên hoặc mã.
2. repeat_of liên kết hai ca riêng, còn supersedes_version thể hiện bản sau thay bản hiện hành của cùng tài liệu, vẫn giữ lịch sử bản trước. Nhầm lẫn sẽ biến v2 thành ca mới hoặc gộp mất ca thật; ca chính vẫn hai ca/hai báo cáo/ba phiên bản.
3. Tiếp nhận kỹ thuật chỉ chứng minh thông điệp được đầu nhận kỹ thuật ghi nhận theo bằng chứng đó; chưa chứng minh đơn vị nhận trách nhiệm đúng phiên bản/phạm vi. Bên gửi còn chủ theo dõi đến khi có xác nhận hợp lệ hoặc bàn giao theo ngoại lệ được duyệt.
4. Không. Quyền truy cập cần kiểm tra trên từng tài liệu/hành động/phạm vi hiện hành; nghĩa vụ phí dựa quyết định tài chính riêng. Quan hệ giữa ca hay việc có quyết định thực hiện mới không thay thế hai căn cứ này.
5. 10:25 chỉ có phê duyệt hoàn, nên sổ giữ 780.000, phải hoàn 120.000 và phải thu 540.000: 1.200.000 = 780.000 + 540.000 − 120.000. 660.000 chỉ có căn cứ sau xác nhận chi 10:30; đưa về trước làm sai điều hệ thống đã biết ở mốc chốt.
6. Giữ ACK lịch sử cùng người, vai trò, thời điểm và phiên bản đã xác nhận; thu hồi quyền hiện hành không viết lại quá khứ. Hạn chế truy cập/tải mới theo quyền hiện tại, phân công đầu mối thay thế có thẩm quyền và theo dõi việc chưa xong; không gửi toàn bộ hồ sơ để vượt quyền hoặc coi dữ liệu đã tải trước chắc chắn được xóa.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đầu vào được phân loại rõ: yêu cầu mới, sửa hành chính, đính chính báo cáo hay gửi lại; không dùng chung tác động tạo ca.
- [ ] Tham chiếu quyết định, nguồn, phiên bản, hồ sơ, lượt, ca trước và phạm vi đã có căn cứ xác minh; thiếu/mâu thuẫn còn việc có chủ.
- [ ] repeat_of giữ hai ca riêng; thay phiên bản báo cáo không đổi ca nguồn, không xóa bản lịch sử.
- [ ] Khóa chống lặp dùng đúng nguồn/yêu cầu/phiên bản; cùng mã nhưng khác nội dung mở mâu thuẫn thay vì ghi đè.
- [ ] Tiếp nhận kỹ thuật và xác nhận trách nhiệm có ID/thời điểm/phạm vi riêng; phản hồi cũ không bị đổi thành bản mới.
- [ ] Quyền nhập, ban hành, nhận việc, truy cập tài liệu, duyệt phí và hoàn được kiểm tra riêng theo phạm vi hiện hành.
- [ ] Ca chính đếm đúng hai chỉ định, hai ca, hai báo cáo/ba phiên bản và hai bản báo cáo hiện hành; không đếm thông điệp thành dịch vụ.
- [ ] Sổ nghĩa vụ ca chính khớp 1.200.000 = NB 480.000 + BH 720.000, giữ ca cũ và phê duyệt tài chính ca mới riêng.
- [ ] Ảnh chụp 10:25 khớp 780.000 + 540.000 − 120.000; chỉ sau xác nhận chi 10:30 mới dùng thuần 660.000 và phải thu 540.000.
- [ ] Hoàn cùng giao dịch không ghi hai lần; kết quả mơ hồ được xác minh theo mã gốc và chủ việc, không phát lệnh thay thế tự động.
- [ ] Nhật ký dựng lại được bản nguồn, bản đích, người/vai trò, hai mốc thời gian và lý do; không sao chép nội dung nhạy cảm ngoài nhu cầu.
- [ ] Đóng điều phối không đóng báo cáo/thông báo/tài chính còn mở; mọi ví dụ chỉ quản trị hành chính giả lập, không đưa tiêu chí hay thao tác lâm sàng.

## Kết luận

Yêu cầu thực hiện lại đã được phê duyệt cần được quản trị như một phạm vi có căn cứ, quan hệ và trách nhiệm rõ ràng. Giữ ca trước không phải giữ mọi dữ liệu ở trạng thái bất biến vĩnh viễn; đó là giữ được bằng chứng lịch sử trong khi đính chính đúng nguồn và đúng quyền. Tách chuỗi ca, chuỗi báo cáo, chuỗi quyết định và sổ tiền giúp hệ thống nhận ra cái gì thực sự mới, cái gì chỉ là một bản sửa hoặc một lần gửi lại, mà không tự suy ra quyết định chuyên môn hay làm phát sinh nghĩa vụ trùng.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để phân biệt loại bản ghi, yêu cầu, tiến độ và nguồn gốc. Chúng không quy định chính sách thực hiện lại, biểu phí, phân quyền cụ thể hoặc cách xử trí chuyên môn của ca học tập. Các mã nội bộ, bảng chuyển trạng thái và công thức của bài phải được cơ sở xác nhận khi đặc tả một hệ thống thật.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), phần Scope and Usage và Boundaries and Relationships: tham khảo sự tách biệt giữa yêu cầu dịch vụ và bản ghi đáp ứng/đầu ra. Không suy mọi yêu cầu tương tự là trùng.
2. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html), phần Scope and Usage và Boundaries and Relationships: tham khảo bản ghi công việc theo dõi tiến độ. Task không được dùng thay cho mọi bằng chứng thực hiện hoặc báo cáo.
3. [HL7 FHIR R4 — ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html), phần Resource Content: tham khảo quan hệ với subject, encounter và basedOn ở mức định danh. Bài không triển khai thu nhận, lưu ảnh hoặc vận hành thiết bị; không xem một tham chiếu là quyền mở nội dung.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html), phần Scope and Usage: tham khảo nguồn gốc hoạt động tạo/sửa và phiên bản đích. Cần giữ sự khác biệt với nhật ký truy cập và với quyết định nghiệp vụ gốc.
5. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html), phần Scope and Usage: tham khảo bản ghi căn cứ tính phí, tách khỏi kết luận tiền đã thu hoặc đã hoàn. Các mức tiền và phân bổ trong bài là giả lập.

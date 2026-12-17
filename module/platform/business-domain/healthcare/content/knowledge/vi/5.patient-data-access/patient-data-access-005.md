# Phân quyền riêng cho tạo, sửa, duyệt, phát hành và hủy kết quả

> **Trọng tâm bài học:** Đặc tả riêng quyền tạo, sửa, duyệt, phát hành và hủy/thu hồi kết quả, gắn từng quyết định với phạm vi dữ liệu, trạng thái và phiên bản cụ thể. **Nguyên tắc cốt lõi:** Có vai trò chưa đủ để được thao tác; phải kiểm tra phân công và sự độc lập giữa những người tham gia, đồng thời giữ nguyên bằng chứng của bản đã công bố.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ và từng phiên bản kết quả khi xác định đối tượng phân quyền.
- Lập ma trận quyền theo hành động, cơ sở, nhóm dịch vụ và phân công, kèm quy tắc không tự duyệt hoặc tự chấp thuận thu hồi.
- Đặc tả luồng từ nháp đến phát hành, điều chỉnh hoặc thu hồi mà không ghi đè lịch sử và không phát hành sai phiên bản.
- Kiểm chứng thao tác đồng thời, yêu cầu lặp và quyền hết hiệu lực bằng các ca giả lập có trạng thái trước/sau rõ ràng.
- Tách quyết định về kết quả khỏi gộp hồ sơ, xử lý lịch trùng và điều chỉnh phần viện phí của từng bên chịu.

## 1. Vì sao không thể dùng một quyền “quản lý kết quả”

Trong vận hành cơ sở y tế, một kết quả có thể đi qua nhiều người và nhiều hệ thống: người nhập dữ liệu, người được giao kiểm tra, bộ phận trả kết quả, cổng người bệnh và hệ thống nhận liên thông. Nếu tất cả cùng có quyền “quản lý kết quả”, một người có thể vừa nhập, tự duyệt, phát hành rồi xóa dấu vết khi phát hiện sai. Quy trình có đủ màn hình nhưng không có điểm kiểm soát độc lập.

Mục tiêu của phân quyền là xác định riêng:

- Ai được tạo kết quả cho một chỉ định hợp lệ.
- Ai được sửa nội dung, trong trạng thái nào và ở phiên bản nào.
- Ai được duyệt một nội dung đã cố định.
- Ai được đưa đúng nội dung đã duyệt tới đúng đối tượng nhận.
- Ai được đề nghị, chấp thuận và thực hiện việc hủy hoặc thu hồi hiệu lực.

Bài học tập trung vào nghiệp vụ và kiểm soát dữ liệu, không hướng dẫn đánh giá chuyên môn, chẩn đoán hoặc điều trị. Các mã, tên vai trò, mức phí và quy tắc dưới đây đều là dữ liệu hoặc chính sách giả lập để phân tích yêu cầu; không phải quy định bắt buộc áp dụng cho mọi cơ sở.

### Tình huống xuyên suốt

Cơ sở giả lập An Bình có hai cơ sở vận hành CS-A và CS-B. Một dịch vụ tại CS-A đã hoàn thành bước tạo dữ liệu và đang chờ nhập kết quả. Bốn người được phân công:

| Người dùng giả lập | Vai trò được giao | Phạm vi |
|---|---|---|
| NV-NHAP-01 | Nhập kết quả | Nhóm dịch vụ DV-A tại CS-A, theo phân công |
| NV-DUYET-02 | Duyệt kết quả | Nhóm DV-A tại CS-A |
| NV-TRA-03 | Phát hành kết quả | CS-A, kênh trả kết quả được cấp quyền |
| NV-THUHOI-04 | Phê duyệt thu hồi | CS-A, theo hồ sơ đề nghị được phân công |

Cần kiểm chứng rằng NV-NHAP-01 có thể làm công việc của mình nhưng không thể tự duyệt; NV-TRA-03 có thể trả kết quả đã duyệt nhưng không được thay nội dung; người duyệt không mặc nhiên được hủy kết quả đã phát hành.

## 2. Xác định đúng đối tượng được phân quyền

### 2.1. Không đồng nhất hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả

| Đối tượng | Ý nghĩa nghiệp vụ | Mã giả lập | Điểm cần phân biệt |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh và liên kết các lần sử dụng dịch vụ | NB-G001 | Có thể có nhiều lịch hẹn và nhiều lượt khám |
| Lịch hẹn | Dự kiến thời gian, địa điểm và nguồn lực | LH-G101 | Chưa chứng minh đã tiếp nhận hay đã có chỉ định |
| Lượt khám | Lần tiếp nhận và xử lý nghiệp vụ cụ thể | LK-G201 | Gắn bối cảnh cơ sở, thời điểm và người phụ trách |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong lượt khám | CD-G301 | Có trạng thái thực hiện, hủy và quan hệ với viện phí riêng |
| Kết quả | Nội dung được tạo để đáp ứng chỉ định | KQ-G401 | Có các phiên bản, trạng thái duyệt và trạng thái phát hành |

Chuỗi liên kết dùng trong bài:

```mermaid
flowchart LR
    NB["Hồ sơ NB-G001"] --> LH["Lịch hẹn LH-G101"]
    LH --> LK["Lượt khám LK-G201"]
    LK --> CD["Chỉ định CD-G301"]
    CD --> KQ["Kết quả KQ-G401"]
    KQ --> V1["Phiên bản v1"]
    KQ --> V2["Phiên bản v2 nếu điều chỉnh"]
    V2 -.->|Thay thế khi phát hành hợp lệ| V1
```

Sơ đồ biểu diễn các liên kết của tình huống, không áp đặt rằng mọi lượt khám đều phải có lịch hẹn. Mũi tên thay thế chỉ có hiệu lực sau khi v2 được duyệt và phát hành; việc tạo nháp v2 chưa thay đổi hiệu lực v1.

Có lịch hẹn không đồng nghĩa được tạo kết quả. Có quyền xem hồ sơ người bệnh không đồng nghĩa được sửa kết quả. Có quyền hủy chỉ định không đồng nghĩa được thu hồi kết quả của chỉ định đó.

Một chỉ định có thể có nhiều phần kết quả nếu danh mục dịch vụ cho phép. Khi đó, khóa kiểm soát trùng phải gồm phần kết quả hoặc lần thực hiện được xác định rõ, không chỉ kiểm tra mã chỉ định. Với CD-G301, giả định chỉ có một phần kết quả cuối cùng; việc tạo phiên bản điều chỉnh không phải tạo một kết quả độc lập thứ hai.

### 2.2. Tách quyền thao tác khỏi phạm vi dữ liệu

Một quyền chỉ có ý nghĩa khi đi cùng điều kiện áp dụng. Ví dụ:

```text
Quyền: result.edit
Phạm vi: CS-A + nhóm DV-A + kết quả được phân công
Trạng thái cho phép: NHAP
Điều kiện: đúng phiên bản nháp được giao và số lần sửa dự kiến, tài khoản còn hiệu lực
```

Người có `result.edit` tại CS-A không được sửa KQ-G402 thuộc CS-B. Người có quyền duyệt nhóm DV-A không mặc nhiên được duyệt nhóm DV-B. Việc chuyển phân công phải là thao tác nghiệp vụ có thẩm quyền và có nhật ký, không phải thay mã cơ sở trên biểu mẫu.

Quyết định cho phép thường cần đồng thời kiểm tra:

1. Danh tính và tài khoản đang có hiệu lực.
2. Quyền thao tác cụ thể.
3. Cơ sở, nhóm dịch vụ, quan hệ phân công và bối cảnh lượt khám.
4. Trạng thái chỉ định và trạng thái phiên bản kết quả.
5. Quy tắc phân tách người tạo, người sửa, người duyệt và người phát hành.
6. Điều kiện công bố, đối tượng nhận và kênh nhận được phép.

Thiếu một điều kiện bắt buộc thì từ chối hoặc đưa vào quy trình xử lý ngoại lệ đã được phê duyệt. Không suy ra quyền ghi chỉ từ quyền đọc.

## 3. Danh mục quyền và trách nhiệm độc lập

### 3.1. Năm nhóm hành động chính

| Nhóm | Quyền nghiệp vụ minh họa | Được làm gì | Không bao gồm |
|---|---|---|---|
| Tạo | `result.create` | Khởi tạo bản nháp gắn đúng chỉ định | Tự duyệt, tự phát hành, tạo cho chỉ định đã hủy |
| Sửa | `result.edit` | Sửa bản nháp trong phạm vi được giao | Ghi đè nội dung đã duyệt hoặc đã phát hành |
| Duyệt | `result.approve` | Chấp thuận một phiên bản đã nộp, theo phân công | Sửa nội dung trong lúc duyệt, tự duyệt nội dung mình đã nhập |
| Phát hành | `result.release` | Công bố đúng phiên bản đã duyệt tới đúng kênh | Đổi nội dung, đổi người bệnh, tự bỏ điều kiện công bố |
| Hủy/thu hồi | Các quyền chuyên biệt theo bước | Kết thúc hiệu lực theo lý do và thẩm quyền | Xóa lịch sử, tự hủy viện phí, thu hồi được mọi bản đã tải xuống |

Ngoài ra còn có các quyền độc lập như xem, tải, in, gửi lại, phân công và xem nhật ký. Không gộp chúng vào quyền sửa. Việc in lại không phải tạo một lần duyệt mới nhưng vẫn cần quyền, xác định đúng phiên bản còn hiệu lực và lưu sự kiện.

### 3.2. Vì sao “hủy” phải tách thêm

Từ “hủy” trên giao diện có thể che giấu các tác động khác nhau:

| Hành động | Phạm vi và tác động |
|---|---|
| Hủy bản nháp | Đóng bản nháp không còn sử dụng; giữ lịch sử; không thu hồi một bản đã công bố |
| Đề nghị hủy bản đã duyệt nhưng chưa phát hành | Tạo hồ sơ chờ chấp thuận; chặn phát hành phiên bản đang được xem xét theo chính sách của bài |
| Đề nghị thu hồi bản đã phát hành | Tạo hồ sơ xử lý hiệu lực và thông báo; chưa tự thay nội dung kết quả |
| Phê duyệt hủy/thu hồi | Người có thẩm quyền độc lập quyết định theo hồ sơ và lý do |
| Thực thi quyết định | Hệ thống đổi hiệu lực, lưu dấu vết và tạo nhiệm vụ thông báo hoặc đồng bộ |

Trong mô hình này, dùng các quyền riêng: `result.draft_void`, `result.cancel_request`, `result.cancel_approve` và `result.cancel_execute`. Quyền thực thi được giao cho dịch vụ hệ thống sau khi có quyết định hợp lệ, không phải nút tùy ý để mọi người quản lý sử dụng.

Việc từ chối một đề nghị thu hồi cũng phải được ghi nhận. Hệ thống gỡ chặn phát hành nếu phù hợp với trạng thái ban đầu, nhưng không tự tạo một lần phát hành mới.

### 3.3. Ma trận vai trò tham chiếu

Dấu “Có điều kiện” luôn phải được cụ thể hóa bằng cơ sở, nhóm dịch vụ, phân công và trạng thái.

| Vai trò | Tạo | Sửa nháp | Duyệt | Phát hành | Đề nghị hủy/thu hồi | Phê duyệt hủy/thu hồi |
|---|---|---|---|---|---|---|
| Nhập kết quả | Có điều kiện | Có điều kiện | Không | Không | Có điều kiện | Không |
| Duyệt kết quả | Không | Không | Có điều kiện | Không | Có điều kiện | Không mặc định |
| Phát hành kết quả | Không | Không | Không | Có điều kiện | Có điều kiện | Không |
| Phê duyệt thu hồi | Không | Không | Không mặc định | Không | Không tự duyệt đề nghị của mình | Có điều kiện |
| Tiếp nhận | Không | Không | Không | Không | Không | Không |
| Thu ngân | Không | Không | Không | Không | Không | Không |
| Đối chiếu bảo hiểm | Không | Không | Không | Không | Không | Không |
| Quản trị tài khoản | Không | Không | Không | Không | Không | Không |

Quản trị tài khoản có thể được giao cấu hình quyền theo quy trình quản trị, nhưng không vì thế được thực hiện các thao tác nghiệp vụ hoặc tự cấp quyền cho mình để xử lý một kết quả. Truy cập nội dung nhạy cảm để hỗ trợ phải có phạm vi, thời hạn và dấu vết riêng theo chính sách cơ sở.

Tiếp nhận có thể xem trạng thái “đã có kết quả” để hướng dẫn trả kết quả; thu ngân xem thông tin khoản thu; đối chiếu bảo hiểm xem phần chứng từ cần cho nhiệm vụ đã được cấp quyền. Các vai trò này không mặc nhiên được xem toàn bộ nội dung kết quả, kể cả khi họ biết mã người bệnh.

### 3.4. Phân tách theo người, không chỉ theo tên vai trò

Một nhân sự có thể được gán nhiều vai trò để làm việc ở các ca khác nhau. Vì vậy, kiểm tra “tài khoản có vai trò duyệt” chưa đủ. Trong chính sách giả lập:

- Người tạo hoặc từng sửa nội dung của phiên bản không được duyệt phiên bản đó.
- Người phát hành phải khác người duyệt và khác người tạo/sửa phiên bản đó.
- Người chấp thuận hủy/thu hồi phải khác người đề nghị và không phải người tạo/sửa phiên bản bị xử lý.
- Tài khoản dịch vụ không được dùng để che danh tính người yêu cầu thao tác; phải lưu cả chủ thể yêu cầu và dịch vụ thực thi.

Đây là chính sách phân tách nhiệm vụ được chọn cho tình huống học tập. Một cơ sở có thể chọn cấu hình khác cho từng loại kết quả, nhưng phải nêu rõ ai độc lập với ai và chứng minh kiểm soát thay thế. Không giải quyết thiếu nhân lực bằng dùng chung tài khoản hoặc âm thầm tắt kiểm tra. Có thể bố trí người thay thế được cấp quyền đúng phạm vi và thời hạn.

## 4. Trạng thái, phiên bản và điểm kiểm soát

### 4.1. Vòng đời một phiên bản

| Trạng thái | Ý nghĩa | Thao tác chính được phép |
|---|---|---|
| NHAP | Nội dung đang được nhập | Sửa, nộp duyệt, hủy nháp nếu có quyền riêng |
| CHO_DUYET | Nội dung đã nộp và bị khóa sửa | Duyệt hoặc trả lại kèm lý do |
| TRA_LAI | Phiên bản không được chấp thuận | Chỉ đọc lịch sử; tạo phiên bản nháp kế tiếp |
| DA_DUYET | Đã được duyệt nhưng chưa công bố | Phát hành nếu đủ điều kiện; đề nghị hủy |
| DA_PHAT_HANH | Đã được công bố | Xem theo quyền; đề nghị điều chỉnh hoặc thu hồi |
| DA_THAY_THE | Đã có phiên bản mới được phát hành thay thế | Xem lịch sử theo quyền; không dùng như bản hiện hành |
| DA_HUY | Bản chưa phát hành đã bị hủy hợp lệ | Chỉ đọc dấu vết, không phát hành |
| DA_THU_HOI | Bản đã phát hành không còn hiệu lực | Hiển thị tình trạng thu hồi, theo dõi thông báo |

Đề nghị hủy/thu hồi là một hồ sơ riêng có trạng thái của nó, chẳng hạn `CHO_CHAP_THUAN`, `TU_CHOI`, `DA_CHAP_THUAN`, `DA_THUC_THI`. Không thay trạng thái kết quả thành “đã thu hồi” chỉ vì có người bấm đề nghị.

### 4.2. Quy tắc phiên bản

`KQ-G401` là định danh kết quả ổn định. `v1`, `v2` là các phiên bản nội dung của kết quả đó. Trong bài này:

- Khi còn NHAP, mỗi lần lưu có số lần sửa và ảnh chụp thay đổi để truy vết.
- Khi nộp duyệt, nội dung phiên bản bị khóa. Dấu duyệt phải gắn với đúng phiên bản và dấu kiểm tra nội dung, không chỉ với mã KQ-G401.
- Nếu bị trả lại, v1 giữ nguyên ở trạng thái TRA_LAI. Người nhập tạo v2 từ v1, sửa và nộp lại; v2 không thừa hưởng phê duyệt.
- Nếu cần sửa sau khi duyệt hoặc phát hành, tạo phiên bản kế tiếp. Không mở khóa để sửa đè phiên bản đã được chấp thuận.
- Chỉ có một phiên bản hiện hành đã phát hành cho một phần kết quả trong tình huống này. Bản mới được phát hành thì bản trước chuyển DA_THAY_THE trong cùng giao dịch nghiệp vụ.

Cần tách hai khái niệm: **phiên bản đang soạn mới nhất** và **phiên bản hiện hành được phép sử dụng**. Nếu v2 đang NHAP, không được tự đưa v2 ra cổng người bệnh thay cho v1 đã phát hành. Với chính sách bài này, v1 vẫn là bản hiện hành cho tới khi v2 được phát hành hoặc v1 bị thu hồi hợp lệ; giao diện nội bộ có thể hiển thị “đang có yêu cầu điều chỉnh”. Nếu cơ sở muốn tạm ngưng sử dụng ngay, phải có trạng thái và thẩm quyền rõ ràng cho việc tạm ngưng đó.

### 4.3. Duyệt không phải phát hành

Duyệt trả lời câu hỏi: “Phiên bản này đã được người có thẩm quyền chấp thuận theo quy trình chưa?”. Phát hành trả lời câu hỏi: “Phiên bản đã được chấp thuận này có được công bố tới đối tượng và kênh nhận cụ thể không?”.

Trước khi phát hành, hệ thống kiểm tra ít nhất:

- Đúng kết quả, chỉ định, lượt khám và người bệnh.
- Phiên bản được phát hành đúng là phiên bản đã duyệt; nội dung và tệp đính kèm không đổi sau duyệt.
- Chỉ định không có trạng thái xung đột và không có đề nghị hủy đang chặn phát hành.
- Người thực hiện có phạm vi quyền và đáp ứng phân tách nhiệm vụ.
- Kênh nhận, đối tượng nhận và điều kiện công bố được xác định hợp lệ.
- Điều kiện viện phí, nếu cơ sở có chính sách ràng buộc công bố với thanh toán, được xác nhận bởi quy trình tài chính có thẩm quyền.

Người phát hành không được tự đổi người nhận hoặc bỏ điều kiện thanh toán để làm thao tác thành công. Quyền sửa thông tin liên hệ, xác minh người nhận, mở khóa tài chính và phát hành là các quyền khác nhau.

### 4.4. Tự động phát hành vẫn phải có quyền và dấu vết

Nếu cấu hình tự động phát hành sau duyệt, tài khoản dịch vụ phải có quyền `result.release` với phạm vi giới hạn, không có quyền sửa nội dung. Quy tắc phân tách trong bài được đáp ứng bằng chủ thể dịch vụ riêng, hành động theo sự kiện và điều kiện đã được phê duyệt; không mượn danh tính người duyệt.

Cần lưu rõ người duyệt, dịch vụ phát hành, phiên bản, quy tắc áp dụng và đối tượng nhận. Tự động hóa chỉ thay cách thực thi, không xóa bước kiểm soát. Lỗi gửi thông báo không được khiến hệ thống tạo thêm kết quả hay duyệt lại nội dung.

## 5. Luồng nghiệp vụ có kiểm soát

### 5.1. Tạo và nộp duyệt

1. NV-NHAP-01 mở danh sách chỉ định được phân công tại CS-A.
2. Hệ thống kiểm tra CD-G301 đủ điều kiện tạo kết quả, đúng liên kết LK-G201 và NB-G001.
3. NV-NHAP-01 tạo KQ-G401/v1. Hệ thống ghi nguồn tạo, thời điểm, cơ sở, chỉ định và người tạo.
4. Người nhập lưu nội dung giả lập và tệp đính kèm được phép; từng thay đổi có số lần sửa.
5. Khi nộp duyệt, hệ thống kiểm tra dữ liệu nghiệp vụ bắt buộc, khóa nội dung v1 và ghi dấu phiên bản.
6. Nhiệm vụ chuyển đến người duyệt đúng nhóm DV-A, không tự chuyển cho người nhập dù người đó có thêm vai trò duyệt.

Nếu hai yêu cầu tạo tới cùng lúc cho cùng phần kết quả, hệ thống chỉ chấp nhận một kết quả gốc. Yêu cầu còn lại phải nhận biết kết quả đã tồn tại, không tạo bản trùng. Điều này không cấm tạo một phiên bản điều chỉnh theo đúng luồng.

### 5.2. Duyệt hoặc trả lại

NV-DUYET-02 mở phiên bản được giao ở CHO_DUYET. Có hai lựa chọn:

- **Duyệt:** tạo bản ghi chấp thuận gắn v1 và nội dung đã khóa, chuyển DA_DUYET.
- **Trả lại:** ghi lý do, chuyển v1 sang TRA_LAI. Người nhập tạo v2 để sửa; v1 vẫn còn trong lịch sử.

Nếu người duyệt thấy cần sửa dữ liệu, họ trả lại thay vì trực tiếp chỉnh nội dung rồi duyệt cùng lượt. Nếu phân công hoặc điều kiện quyền đã thay đổi trong lúc mở màn hình, hệ thống phải kiểm tra lại khi nhận thao tác duyệt.

### 5.3. Phát hành

NV-TRA-03 chọn v1 ở DA_DUYET. Hệ thống hiển thị thông tin đối chiếu tối thiểu để tránh phát hành nhầm: mã hồ sơ, mã lượt, mã chỉ định, phần kết quả, phiên bản và kênh trả. Sau khi xác nhận:

1. Kiểm tra lại toàn bộ điều kiện tại thời điểm xử lý.
2. Ghi sự kiện phát hành và xác định phiên bản hiện hành.
3. Cập nhật quyền hiển thị cho đối tượng nhận phù hợp.
4. Tạo nhiệm vụ thông báo hoặc đồng bộ tới các kênh được cấu hình.
5. Theo dõi kết quả xử lý của từng kênh.

Cần định nghĩa rõ mốc “phát hành”: trong bài, đó là lúc giao dịch công bố được ghi nhận thành công. Trạng thái gửi thông báo, người nhận đã mở và hệ thống liên thông đã xác nhận là các trạng thái phân phối riêng. Không gọi “chưa phát hành” chỉ vì tin nhắn thông báo gửi lỗi khi kết quả đã hiển thị trên cổng.

### 5.4. Điều chỉnh sau phát hành

Sau khi v1 đã phát hành, một sai khác dữ liệu hành chính được phát hiện. Quy trình giả lập:

1. Người được cấp quyền tạo yêu cầu điều chỉnh, nêu trường cần đổi và lý do. Không đưa dữ liệu thật vào môi trường thử nghiệm.
2. NV-NHAP-01 tạo v2 từ v1; hệ thống giữ liên kết `thay_the_cho = v1`.
3. v2 được sửa ở NHAP, nộp duyệt, rồi được người độc lập duyệt lại.
4. NV-TRA-03 phát hành v2. Hệ thống chuyển v1 sang DA_THAY_THE, đưa v2 thành bản hiện hành và tạo nhiệm vụ thông báo cập nhật.
5. Người được phép xem lịch sử thấy được bản cũ, bản mới, lý do, người sửa, người duyệt và thời điểm chuyển hiệu lực.

Một đường dẫn đã phát hành trước đó không được âm thầm hiển thị nội dung mới như thể đó vẫn là v1. Khi truy cập bản cũ, người nhận được phép cần thấy cảnh báo đã thay thế và đường dẫn tới bản hiện hành nếu quyền cho phép. Không khẳng định có thể xóa mọi bản sao người nhận đã tải xuống.

### 5.5. Hủy hoặc thu hồi

Ví dụ v1 bị phát hành gắn nhầm liên kết hồ sơ. Không sửa mã người bệnh trực tiếp trên v1 để “làm sạch” lịch sử. Cần xử lý theo hồ sơ sự cố và quy trình hiệu lực:

- Ghi nhận yêu cầu, lý do, kết quả và phiên bản bị ảnh hưởng.
- Xác định phạm vi bản đã công bố, kênh nhận và các đối tượng cần thông báo.
- Người có quyền độc lập chấp thuận hoặc từ chối; ghi rõ quyết định.
- Khi chấp thuận, hệ thống chuyển bản liên quan sang DA_THU_HOI và ghi thời điểm mất hiệu lực. Không xóa nội dung và bằng chứng phát hành.
- Kênh người bệnh, bản in lại và hệ thống nhận đồng bộ phải được cập nhật tình trạng theo khả năng tích hợp. Các lần gửi thất bại trở thành nhiệm vụ cần theo dõi.
- Việc tạo kết quả đúng cho chỉ định đúng là một bước riêng có quyền và kiểm soát riêng, không tự sao chép công khai sang hồ sơ khác.

Nếu thu hồi một phiên bản vốn đã DA_THAY_THE, phải xác định đó chỉ là cập nhật lịch sử của phiên bản cũ hay còn làm mất hiệu lực của bản hiện hành. Không tự động vô hiệu hóa mọi phiên bản chỉ vì một phiên bản cũ bị xử lý.

## 6. Quyền dữ liệu không được thay thế quy trình định danh và viện phí

### 6.1. Gộp hồ sơ trùng

Giả lập NB-G001 và NB-G009 được xác minh là hai hồ sơ trùng của cùng một người. Gộp hồ sơ không phải là quyền sửa kết quả:

- Quyết định gộp thuộc quy trình quản lý định danh riêng, có người thực hiện và người kiểm tra theo chính sách.
- Giữ được ánh xạ mã cũ, mã đích, các liên kết lượt khám, chỉ định và kết quả, cùng lịch sử gộp.
- Không xóa người tạo, người duyệt, bản nội dung hoặc sự kiện phát hành trước khi gộp.
- Đánh giá lại quyền của người xem, tài khoản cổng và người đại diện; không tự hợp nhất quyền đăng nhập chỉ vì có cùng tên.
- Nếu xác định không phải cùng một người, không dùng gộp hồ sơ để giải quyết kết quả gắn nhầm. Phải xử lý sự cố liên kết và thu hồi hiệu lực theo quy trình tương ứng.

Bài kiểm chứng phải phân biệt “gộp hai hồ sơ trùng đã được xác minh” với “chuyển kết quả từ người này sang người khác”. Hai nghiệp vụ có rủi ro và thẩm quyền khác nhau.

### 6.2. Đặt lịch trùng và chỉ định trùng

LH-G101 và LH-G102 có thể là hai lịch hẹn trùng bị xử lý trước tiếp nhận. Hủy LH-G102 không được tự hủy LK-G201, CD-G301 hoặc KQ-G401 nếu các đối tượng đó thuộc lịch còn hiệu lực. Nếu hệ thống cho tiếp nhận không qua lịch hẹn, việc thiếu lịch hẹn cũng không phải lý do tự từ chối mọi thao tác kết quả.

Quyền và trạng thái phải kiểm tra trên đúng quan hệ nghiệp vụ. Không lấy “lịch hẹn đã hủy” làm điều kiện chung để xóa mọi kết quả của người bệnh trong ngày.

### 6.3. Thu hồi kết quả không đồng nghĩa hủy dịch vụ đã thu tiền

Giả lập CD-G301 có tổng khoản phí được phân bổ như sau, đơn vị đồng:

| Bên chịu | Số tiền | Trạng thái giả lập |
|---|---:|---|
| Người bệnh | 250.000 | Đã thu đủ |
| Bên bảo hiểm | 700.000 | Hồ sơ đang chờ đối chiếu, chưa quyết toán |
| Đơn vị tài trợ | 50.000 | Đã ghi nhận phần hỗ trợ, chưa thanh toán |
| Tổng | 1.000.000 | Bằng tổng ba phần phân bổ |

Các khoản này chỉ là số liệu học tập, không mô tả mức hưởng bảo hiểm thực tế. Phần bảo hiểm chờ đối chiếu không được trình bày như tiền chắc chắn đã được thanh toán.

Khi KQ-G401/v1 bị thu hồi vì sai dữ liệu, không tự kết luận dịch vụ chưa thực hiện, không tự hoàn 1.000.000 đồng và không chuyển 700.000 đồng sang người bệnh. Có ít nhất ba luồng độc lập cần xác định:

1. **Kết quả:** thu hồi hay phát hành bản thay thế, do người có quyền kết quả xử lý.
2. **Dịch vụ:** giữ trạng thái đã thực hiện hay đề nghị hủy theo căn cứ nghiệp vụ, do người có quyền dịch vụ xử lý.
3. **Tài chính:** giữ khoản thu hay lập điều chỉnh, hoàn tiền, giảm công nợ hoặc sửa hồ sơ đối chiếu, do người có quyền tài chính xử lý.

Nếu yêu cầu hủy dịch vụ đã thu tiền được chấp thuận, cần lập chứng từ điều chỉnh có liên kết CD-G301, khoản thu gốc, từng bên chịu, số đã thu, số được hoàn hoặc giảm và lý do. Số tiền người bệnh được hoàn không thể vượt số đã thu của họ trong tình huống không có khoản bù riêng được phê duyệt. Các phần bảo hiểm và tài trợ được xử lý theo trạng thái đối chiếu tương ứng, không hoàn tiền mặt cho người bệnh thay cho các bên này.

Quyền phát hành chỉ đọc điều kiện tài chính cần thiết, chẳng hạn “đủ điều kiện công bố”, không trao quyền điều chỉnh khoản thu. Ngược lại, hoàn tiền thành công không trao quyền hủy hoặc sửa kết quả.

## 7. Yêu cầu hệ thống và nhật ký cần đặc tả

### 7.1. Dữ liệu tối thiểu để kiểm soát

| Nhóm dữ liệu | Ví dụ trường cần có |
|---|---|
| Liên kết nghiệp vụ | Mã hồ sơ, lượt khám, chỉ định, cơ sở, phần kết quả |
| Phiên bản | Mã kết quả, số phiên bản, trạng thái, phiên bản nguồn, số lần sửa |
| Phân công | Người hoặc nhóm chịu trách nhiệm, phạm vi dịch vụ, thời hạn phân công |
| Duyệt | Người duyệt, thời điểm, phiên bản được duyệt, dấu kiểm tra nội dung |
| Công bố | Người/dịch vụ phát hành, thời điểm, kênh, tham chiếu đối tượng nhận, phiên bản |
| Hủy/thu hồi | Mã đề nghị, loại tác động, lý do, người đề nghị, người chấp thuận, thời điểm hiệu lực |
| Phân phối | Mã sự kiện, kênh đích, trạng thái gửi, lần thử lại, xác nhận nhận nếu có |

Thông tin người nhận và nội dung kết quả không nên bị sao chép không cần thiết vào nhật ký chung. Nhật ký nghiệp vụ có thể giữ mã tham chiếu tới dữ liệu được bảo vệ; quyền xem nhật ký cũng cần hạn chế. Nội dung trước/sau và tệp đính kèm phục vụ kiểm toán phải được bảo vệ tương ứng, không chỉ bảo vệ màn hình chính.

### 7.2. Bản ghi kiểm toán

Mỗi hành động quan trọng phải trả lời được:

- Ai yêu cầu, ai thực thi và với quyền/phân công nào?
- Tác động lên đối tượng, phiên bản và trường dữ liệu nào?
- Trạng thái trước và sau là gì?
- Lý do và hồ sơ phê duyệt nào cho phép thay đổi?
- Thao tác thành công hay bị từ chối, vào thời điểm nào?
- Sự kiện phát hành, thay thế hoặc thu hồi đã được gửi tới kênh nào và còn tồn đọng ở đâu?

Không dùng nhật ký thay cho dữ liệu phiên bản: nhật ký “đã sửa” nhưng không xác định được nội dung được duyệt là chưa đủ. Người có quyền sửa kết quả không được sửa hoặc xóa nhật ký để làm thay đổi bằng chứng.

Thời hạn lưu, cách bảo quản và quyền xuất nhật ký cần được cơ sở xác lập với các bộ phận liên quan. Bài này không ấn định một thời hạn pháp lý chung.

### 7.3. Bảo vệ nhất quán trên mọi điểm truy cập

Ẩn nút trên giao diện chỉ giúp hướng dẫn người dùng. Kiểm tra quyền và trạng thái phải nằm ở phía xử lý nghiệp vụ, áp dụng nhất quán cho màn hình, ứng dụng di động, tác vụ hàng loạt và tích hợp. Một tác vụ hàng loạt cần kiểm tra từng kết quả và trả về từng kết quả xử lý, không cho phép một bản hợp lệ che lấp các bản ngoài phạm vi.

Các yêu cầu cần nêu rõ:

- **Kiểm soát đồng thời:** thao tác mang số phiên bản dự kiến; nếu có thay đổi hoặc thu hồi trong lúc người dùng đang mở màn hình, yêu cầu tải lại thay vì ghi đè.
- **Kiểm tra và cập nhật cùng giao dịch:** không có khoảng trống để phát hành một phiên bản đã bị hủy giữa lúc kiểm tra và lúc ghi.
- **Chống lặp nghiệp vụ:** nhấn phát hành hai lần hoặc hệ thống gửi lại cùng yêu cầu không tạo hai bản công bố hay hai chuỗi thông báo độc lập.
- **Đồng bộ có theo dõi:** ghi giao dịch phát hành/thu hồi và nhiệm vụ gửi đồng bộ một cách nhất quán; lỗi kênh đích phải có trạng thái để xử lý lại.
- **Thất bại an toàn:** nếu không xác định được quyền hoặc phân công, không tự coi là được phép.
- **Thu hồi quyền:** tài khoản đã hết quyền không được duyệt hoặc phát hành chỉ vì đã mở màn hình trước đó.

Thông báo từ chối nên đủ để người thực hiện biết bước tiếp theo nhưng không tiết lộ nội dung người bệnh ngoài phạm vi. Ví dụ: “Không thể phát hành: phiên bản đã thay đổi hoặc không còn đủ điều kiện. Hãy tải lại danh sách được phân công.”

## 8. Sản phẩm mẫu: đặc tả phát hành và điều chỉnh một kết quả

### 8.1. Đầu vào và ranh giới

Đây là một kịch bản đầu-cuối tại CS-A, nhóm DV-A: NB-G001 có LH-G101 hợp lệ, đã tiếp nhận thành LK-G201 và có CD-G301 đủ điều kiện tạo một phần kết quả. Chưa có KQ-G401. NV-NHAP-01 được tạo/sửa nháp; NV-DUYET-02 được duyệt; NV-TRA-03 được phát hành qua cổng người bệnh và kênh liên thông đã cấu hình, với đối tượng nhận đã xác minh theo từng kênh. Ba người độc lập theo mục 3.4. Điều kiện công bố đã được bộ phận có thẩm quyền xác nhận; ca này không kiểm tra chặn tài chính.

Nội dung minh họa chỉ là nhãn bản in giả lập: v1 có nhãn `BAN-G01`, sau phát hành cần sửa thành `BAN-G01-A`. Không đổi người bệnh, chỉ định hay nội dung chuyên môn. Các quyền đề nghị điều chỉnh và tạo phiên bản kế tiếp đã được cấp đúng phạm vi cho NV-NHAP-01. Các bước dưới đây là đặc tả nghiệp vụ, không phải mẫu thông điệp FHIR.

### 8.2. Sản phẩm đầu ra: bảng chuyển bước và bằng chứng

| Bước | Chủ thể, điều kiện đầu vào | Quyết định và trạng thái sau | Bằng chứng phải truy xuất được |
|---|---|---|---|
| 1. Tạo | NV-NHAP-01; CD-G301 hợp lệ, chưa có phần kết quả | Tạo KQ-G401/v1 NHAP, nhãn BAN-G01 | Liên kết NB/LK/CD, người tạo và lần sửa ban đầu |
| 2. Nộp | Cùng người nhập; đủ dữ liệu bắt buộc | Khóa nội dung v1, chuyển CHO_DUYET | Phiên bản nộp, thời điểm và dấu kiểm tra nội dung |
| 3. Duyệt | NV-DUYET-02; được giao và không tạo/sửa v1 | Chuyển v1 sang DA_DUYET, không sửa nhãn | Bản ghi duyệt gắn đúng v1 và nội dung bị khóa |
| 4. Phát hành | NV-TRA-03; đủ điều kiện tại lúc xác nhận | v1 DA_PHAT_HANH, là bản hiện hành; tạo nhiệm vụ gửi | Sự kiện PH-G01, phiên bản, kênh và trạng thái gửi riêng |
| 5. Điều chỉnh | Yêu cầu DC-G01 nêu nhãn cần sửa và lý do | Tạo v2 NHAP từ v1, nhãn BAN-G01-A; v1 vẫn hiện hành | Liên kết thay_the_cho=v1, người yêu cầu, nội dung trước/sau |
| 6. Nộp và duyệt lại | NV-NHAP-01 nộp; NV-DUYET-02 duyệt v2 độc lập | v2 DA_DUYET với phê duyệt mới; v1 chưa bị thay thế | Bằng chứng nộp và duyệt riêng của v2, không sao chép dấu duyệt v1 |
| 7. Phát hành thay thế | NV-TRA-03; kiểm tra lại v2, quyền và kênh | Cùng giao dịch: v2 DA_PHAT_HANH, v1 DA_THAY_THE, bản hiện hành=v2 | Sự kiện PH-G02, DC-G01, liên kết thay thế và nhiệm vụ báo cập nhật |

Ảnh chụp nghiệp vụ cuối ca: `KQ-G401: hiện hành v2`; `v1: DA_THAY_THE, nhãn BAN-G01`; `v2: DA_PHAT_HANH, nhãn BAN-G01-A`; cả hai phiên bản vẫn liên kết CD-G301, LK-G201 và NB-G001. Bộ bằng chứng gồm bản nội dung v1/v2 được bảo vệ, hai phê duyệt, hai sự kiện phát hành và hồ sơ DC-G01. Trong nhánh thành công, hai nhiệm vụ cập nhật của PH-G02 đều đã có xác nhận đã nhận từ cổng và kênh liên thông. Kết luận này dựa trên xác nhận từng kênh, không chỉ trên sự kiện phát hành tại nguồn.

**Bộ tiêu chí Given–When–Then của ca:**

| Mã | Given (điều kiện) | When (thao tác) | Then (kết quả kiểm chứng) |
|---|---|---|---|
| SP-01 | v1 đang CHO_DUYET, NV-NHAP-01 cũng có vai trò duyệt | Người nhập thử duyệt v1 | Từ chối vì cùng người tạo; không có bản ghi duyệt thành công |
| SP-02 | v1 DA_DUYET, người phát hành hợp lệ | Phát hành đúng v1 với yêu cầu mới | Có một sự kiện công bố và nhiệm vụ phân phối; nội dung v1 không đổi |
| SP-03 | v1 đã phát hành, v2 đang NHAP | Cổng người bệnh đọc bản hiện hành | Chỉ trả v1 theo quyền; không lộ nháp v2 |
| SP-04 | v2 DA_DUYET và đủ điều kiện công bố | Phát hành v2 | Chỉ v2 hiện hành; giữ v1 cùng nhãn cũ và liên kết thay thế |
| SP-05 | PH-G02 đã thành công, chưa nhận phản hồi phía người thao tác | Gửi lại cùng mã yêu cầu và cùng nội dung | Trả kết quả đã xử lý, không sinh sự kiện công bố hay nhiệm vụ gửi mới |
| SP-06 | v2 đã duyệt nhưng vừa có chặn hủy hợp lệ | Xác nhận phát hành từ màn hình cũ | Từ chối; không có PH-G02 mới, v1 chưa tự mất hiệu lực |

### 8.3. Phân tích thiết kế và nhánh ngoại lệ

1. **Gắn quyền với quan hệ gốc:** Kiểm tra CS-A, DV-A, CD-G301 và phân công ở mỗi bước để người biết mã kết quả vẫn không thao tác được ngoài phạm vi.
2. **Khóa bản được duyệt:** Nhãn bản in cũng thuộc nội dung được chấp thuận trong chính sách ca này. Sửa nhãn sau phát hành vẫn tạo v2 để bản công bố và bằng chứng duyệt luôn khớp nhau.
3. **Tách bản nháp khỏi bản hiện hành:** Giữ v1 trong thời gian soạn v2 tránh công bố dữ liệu chưa duyệt; thay hai trạng thái cùng giao dịch tránh có hai bản hiện hành.
4. **Tách công bố khỏi phân phối:** Nếu gửi PH-G02 tới kênh liên thông lỗi, v2 vẫn đã công bố tại nguồn. Theo dõi nhiệm vụ gửi lại có tham chiếu PH-G02, không duyệt hoặc phát hành v2 lần nữa chỉ để sửa lỗi truyền.

**Ngoại lệ độc lập SP-06:** Khôi phục trạng thái cuối bước 6, chưa phát hành v2. Một người đủ quyền đề nghị hủy v2, tạo chặn phát hành trong lúc NV-TRA-03 đang mở màn hình. Khi NV-TRA-03 xác nhận, hệ thống từ chối dựa trên trạng thái mới; v2 vẫn DA_DUYET kèm chặn, v1 vẫn DA_PHAT_HANH. Nếu đề nghị bị từ chối, gỡ chặn theo quyết định và kiểm tra lại mọi điều kiện khi phát hành; không tự phát hành từ thao tác cũ. Ca này không cộng dồn với ảnh chụp thành công ở bước 7.

## 9. Bộ tình huống kiểm chứng bằng dữ liệu giả lập

### 9.1. Dữ kiện để tự thực hành

Dùng duy nhất các mã giả lập sau:

- NB-G001 tại CS-A; LH-G101 còn hiệu lực, LH-G102 là lịch trùng đã hủy; LK-G201 gắn LH-G101.
- CD-G301 thuộc LK-G201, nhóm DV-A, đủ điều kiện tạo một phần kết quả.
- KQ-G401/v1 do NV-NHAP-01 tạo; NV-DUYET-02 được giao duyệt; NV-TRA-03 được giao phát hành.
- NV-NHAP-01 được gán thêm vai trò duyệt để phục vụ một ca khác, nhưng vẫn chịu quy tắc không tự duyệt phiên bản mình tạo/sửa.
- KQ-G402 thuộc CS-B, ngoài phạm vi của ba tài khoản trên.
- NB-G009 đã được xác minh là hồ sơ trùng của NB-G001 trong tình huống này.
- Phân bổ phí CD-G301: 250.000 người bệnh đã nộp, 700.000 bảo hiểm chờ đối chiếu, 50.000 tài trợ chưa thanh toán.

Các tình huống độc lập, trừ khi nêu rõ “tiếp nối”. Khôi phục trạng thái giả lập đầu vào trước mỗi tình huống; không cộng dồn số tiền hoặc chuyển trạng thái từ ca trước sang ca sau.

Thiết lập riêng: T01 và T02 chưa có kết quả cho CD-G301; T03, T04 và bước đầu T05 có v1 ở CHO_DUYET; T09 có v1 ở DA_DUYET; T06, T10, T11, T13 và T14 có v1 ở DA_PHAT_HANH. T07 nối tiếp luồng tạo v2 từ v1 đã phát hành. T08 có KQ-G402/v1 đã duyệt tại CS-B để chỉ kiểm tra giới hạn cơ sở. T12 có cả hai hồ sơ nguồn và đích cùng lịch sử cần bảo toàn. T15 đã có lần phát hành thành công với mã yêu cầu xác định.

### 9.2. Bộ ca kiểm chứng hồi quy

Với mỗi ca, xác định: hành động cho phép hay từ chối, đối tượng bị tác động, trạng thái sau xử lý và bằng chứng cần có.

| Ca | Thiết lập và yêu cầu |
|---|---|
| T01 | NV-NHAP-01 tạo nháp cho CD-G301 tại CS-A |
| T02 | Hai yêu cầu tạo đồng thời cho cùng phần kết quả của CD-G301 |
| T03 | NV-NHAP-01 tự duyệt v1 mình tạo, dù có thêm vai trò duyệt |
| T04 | NV-DUYET-02 sửa nội dung trực tiếp khi v1 ở CHO_DUYET |
| T05 | NV-DUYET-02 duyệt v1; NV-TRA-03 phát hành đúng v1 đã duyệt |
| T06 | Người nhập yêu cầu sửa trực tiếp v1 sau khi v1 đã phát hành |
| T07 | Tiếp nối luồng điều chỉnh hợp lệ: v2 đã được duyệt độc lập và được phát hành thay v1 |
| T08 | NV-TRA-03 phát hành KQ-G402 của CS-B |
| T09 | NV-TRA-03 mở màn hình khi v1 đã duyệt; trước lúc xác nhận, một đề nghị hủy hợp lệ đặt chặn phát hành |
| T10 | Có đề nghị thu hồi v1 đã phát hành; người đề nghị cũng thử chấp thuận đề nghị của mình |
| T11 | v1 được thu hồi hợp lệ nhưng kênh liên thông chưa xác nhận đã nhận sự kiện |
| T12 | Gộp NB-G009 vào NB-G001 theo quyết định định danh; người nhập đề nghị xóa lịch sử cũ cho gọn |
| T13 | Hủy LH-G102 là lịch hẹn trùng; kiểm tra hiệu lực KQ-G401 thuộc LK-G201 |
| T14 | Thu hồi KQ-G401 do sai dữ liệu; thu ngân đề nghị hệ thống tự hoàn toàn bộ 1.000.000 đồng cho người bệnh |
| T15 | Người phát hành gửi lại đúng yêu cầu phát hành đã thành công vì chưa thấy thông báo trả về |

### 9.3. Tự đối chiếu kết quả mong đợi

<details>
<summary>Mở kết quả mong đợi của T01–T15</summary>

| Ca | Kết quả mong đợi và bằng chứng chính |
|---|---|
| T01 | Cho phép nếu đủ phân công và điều kiện chỉ định; có KQ-G401/v1 NHAP và nhật ký tạo |
| T02 | Chỉ một kết quả gốc cho cùng phần kết quả; yêu cầu còn lại được thông báo đã tồn tại hoặc nhận lại kết quả của cùng yêu cầu lặp; không sinh bản trùng |
| T03 | Từ chối vì xung đột người tạo/người duyệt; v1 giữ CHO_DUYET; ghi nhận từ chối phù hợp |
| T04 | Từ chối sửa nội dung đã nộp; người duyệt có thể trả lại có lý do; việc sửa diễn ra trên phiên bản kế tiếp theo luồng |
| T05 | Cho phép sau kiểm tra; có bản ghi duyệt v1, sự kiện phát hành v1 và trạng thái từng kênh phân phối |
| T06 | Từ chối ghi đè; đề nghị điều chỉnh tạo v2 NHAP, v1 và phê duyệt cũ vẫn nguyên vẹn |
| T07 | v2 là bản hiện hành; v1 DA_THAY_THE; có liên kết thay thế, lý do và nhiệm vụ thông báo; không có hai bản hiện hành |
| T08 | Từ chối do ngoài phạm vi CS-A; không lộ nội dung của KQ-G402 trong thông báo lỗi |
| T09 | Từ chối phát hành tại thời điểm xác nhận; không lấy trạng thái cũ trên màn hình làm căn cứ; ghi đúng chặn đang có hiệu lực |
| T10 | Đề nghị chưa đồng nghĩa thu hồi; từ chối tự chấp thuận; chờ người độc lập có thẩm quyền |
| T11 | Bản tại nguồn DA_THU_HOI; nhiệm vụ đồng bộ còn chờ hoặc lỗi cần xử lý; không báo “đã thu hồi tại mọi nơi” |
| T12 | Giữ lịch sử, mã nguồn và ánh xạ gộp; từ chối xóa dấu vết; đánh giá lại quyền xem và liên kết tài khoản cổng |
| T13 | Lịch trùng bị hủy không làm mất hiệu lực kết quả của lượt hợp lệ; không thay đổi KQ-G401 chỉ do cùng người bệnh hoặc cùng ngày |
| T14 | Không tự hoàn tiền; kết quả, dịch vụ và tài chính đi theo các luồng riêng; 1.000.000 không phải số đã thu từ người bệnh; cần quyết định điều chỉnh và phân bổ từng bên |
| T15 | Trả lại thông tin lần phát hành đã xử lý; không tạo lần công bố hoặc nhiệm vụ thông báo trùng từ cùng yêu cầu |

</details>

Khi ghi nhận bằng chứng thử nghiệm, lưu mã giả lập, người thao tác, thời điểm, trạng thái trước/sau, phiên bản và tham chiếu nhật ký. Không dùng hồ sơ người bệnh thật để chứng minh kiểm soát.

## 10. Tiêu chí nghiệm thu và câu hỏi phải chốt

### 10.1. Tiêu chí nghiệm thu tiêu biểu

- **AC-01:** Có thể cấp riêng quyền tạo mà không cấp quyền sửa, duyệt, phát hành hoặc hủy; hệ thống không tự suy diễn quyền còn lại.
- **AC-02:** Tài khoản có cả quyền nhập và duyệt vẫn không duyệt được phiên bản do mình tạo hoặc sửa trong chính sách đã chọn.
- **AC-03:** Duyệt gắn đúng phiên bản và nội dung; tạo bản điều chỉnh không mang theo dấu duyệt cũ.
- **AC-04:** Người phát hành không thay nội dung hoặc người bệnh; mọi điều kiện được kiểm tra lại tại thời điểm xử lý.
- **AC-05:** Đề nghị hủy/thu hồi, chấp thuận và thực thi có quyền, trạng thái và bằng chứng riêng; không có chức năng xóa lịch sử kết quả đã phát hành.
- **AC-06:** Điều chỉnh sau phát hành giữ bản cũ, chỉ rõ bản hiện hành và theo dõi việc thông báo tới các kênh liên quan.
- **AC-07:** Quyền đọc, in và tải không cho phép ghi; các bộ phận tài chính chỉ thấy dữ liệu cần thiết theo nhiệm vụ được cấp.
- **AC-08:** Hủy lịch hẹn, gộp hồ sơ, hủy dịch vụ và điều chỉnh viện phí không tự biến thành quyền hủy kết quả.
- **AC-09:** Các yêu cầu đồng thời hoặc lặp lại không tạo bản gốc trùng, hai bản hiện hành hoặc phát hành một bản đã bị chặn.
- **AC-10:** Báo cáo phân phối phân biệt rõ đã công bố tại nguồn, gửi lỗi, đã nhận tại kênh đích và chưa có xác nhận.

### 10.2. Câu hỏi phân tích cần làm rõ trước triển khai

1. Đơn vị phân quyền là cơ sở, khoa, nhóm dịch vụ, từng chỉ định hay tổ hợp nào? Ai được thay phân công?
2. Với từng loại kết quả, những cặp người nào bắt buộc phải độc lập? Người thay ca được cấp quyền và hết quyền khi nào?
3. Mốc khóa nội dung là lúc nộp duyệt hay một mốc khác? Khi trả lại có tạo phiên bản mới không?
4. Phát hành là lúc công bố tại nguồn hay lúc bên nhận xác nhận? Kênh nào phải được theo dõi riêng?
5. Có chặn phát hành theo viện phí không? Ngoại lệ do ai duyệt, theo căn cứ nào, và có làm thay đổi công nợ không?
6. Ai được đề nghị và ai được chấp thuận thu hồi? Việc chặn trong thời gian chờ ảnh hưởng đúng phiên bản nào?
7. Khi điều chỉnh, bản cũ còn dùng được tới mốc nào? Ai được xem lịch sử và người nhận được thông báo bằng cách nào?
8. Gộp hồ sơ ảnh hưởng thế nào đến tài khoản cổng, người đại diện và các bản đã gửi? Cách xử lý gắn nhầm khác gì hồ sơ trùng?
9. Nếu kênh nhận không hỗ trợ thu hồi tự động, ai nhận nhiệm vụ xử lý và bằng chứng hoàn tất là gì?
10. Dữ liệu kiểm toán, nội dung phiên bản và tệp đính kèm được lưu, bảo vệ và xuất theo chính sách nào?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cấp một quyền “quản lý kết quả” cho cả nhập, duyệt và phát hành | Gộp hành động làm mất điểm kiểm tra độc lập; người nhập có thể tự hoàn tất toàn bộ chuỗi | Sai: có role quản lý là qua. Đúng: cấp riêng create/edit/approve/release và kiểm tra người tạo/sửa, người duyệt, người phát hành theo mục 3.4 |
| Chỉ ẩn nút phát hành ở giao diện | Lớp xử lý khác có thể không kiểm tra cùng quy tắc; một yêu cầu trực tiếp hoặc tác vụ nền vẫn tác động được dữ liệu | Mọi điểm xử lý áp dụng cùng điều kiện quyền, phạm vi, trạng thái và phiên bản; kiểm thử yêu cầu ngoài phạm vi phải bị từ chối dù giao diện không có nút |
| Người có hai vai trò tự duyệt phiên bản mình nhập | Chỉ so tên vai trò mà không đối chiếu chủ thể; phân tách nhiệm vụ tồn tại trên giấy | Lưu tập người tạo/sửa của từng phiên bản; so danh tính người duyệt với tập này, từ chối xung đột và phân công người thay thế hợp lệ |
| Sửa nhãn bản in v1 đã phát hành rồi giữ nguyên dấu duyệt | Xem thay đổi “nhỏ” là không đáng ghi nhận; bản đã phát hành không còn khớp nội dung từng được duyệt | Tạo v2 có lý do, duyệt lại và phát hành thay thế; giữ v1 nguyên nội dung, phê duyệt và thời điểm công bố |
| Đề nghị thu hồi xong hiển thị ngay “đã thu hồi mọi nơi” | Lẫn yêu cầu, chấp thuận, thực thi và xác nhận kênh nhận; người vận hành tưởng đã xử lý hết sự cố | Tách trạng thái hồ sơ đề nghị, hiệu lực bản tại nguồn và trạng thái từng kênh; chỉ ghi “đã nhận” khi có bằng chứng xác nhận tương ứng |
| Hủy lịch trùng hoặc gộp hồ sơ rồi xóa lịch sử kết quả liên quan | Dùng liên kết cùng người bệnh thay cho quan hệ đúng lượt/chỉ định; mất bằng chứng hoặc tác động nhầm kết quả | Xác định mã đối tượng đích: hủy riêng LH-G102, gộp giữ ánh xạ NB-G009→NB-G001; không sửa nội dung, hiệu lực hoặc nhật ký KQ-G401 bằng hai quyền đó |
| Thu hồi kết quả thì tự hoàn toàn bộ phí dịch vụ cho người bệnh | Lẫn hiệu lực kết quả với trạng thái thực hiện và phần từng bên chịu; hoàn vượt số người bệnh đã nộp | Tách ba luồng kết quả/dịch vụ/tài chính. Với dữ kiện bài, khoản người bệnh đã thu là 250.000 đồng; phần 700.000 bảo hiểm và 50.000 tài trợ chưa thanh toán không thành tiền mặt trả cho họ |

## Bài thực hành

Bốn bài dưới đây độc lập, tăng dần từ phân quyền đến xử lý tổng hợp. Mỗi bài khởi tạo lại dữ liệu được nêu, không cộng dồn với bộ ca hồi quy T01–T15. Chỉ dùng mã giả lập; đầu ra là đặc tả nghiệp vụ và bằng chứng kiểm thử, không phải quyết định chuyên môn hay tư vấn pháp lý.

### Bài 1. Lập quyền tối thiểu

**Đầu vào:** Tại CS-A/DV-A, NV-NHAP-01 được tạo và sửa nháp được giao; NV-DUYET-02 được duyệt; NV-TRA-03 được phát hành; NV-THUHOI-04 được quyền chấp thuận đề nghị thu hồi. Mọi thao tác phải tuân thủ mục 3.4. KQ-G401/v1 do NV-NHAP-01 tạo, hiện ở CHO_DUYET. NV-NHAP-01 có thêm vai trò duyệt cho ca khác, không được miễn quy tắc độc lập.

**Đầu ra:** Lập ma trận bốn người × năm hành động (tạo, sửa nháp, duyệt, phát hành, chấp thuận thu hồi). Phân biệt quyền theo vai trò với thao tác thực tế trên v1. Kết luận yêu cầu NV-NHAP-01 tự duyệt v1; chỉ ra ít nhất ba điều kiện ngoài tên vai trò phải kiểm tra.

### Bài 2. Phát hành trước biến động và yêu cầu lặp

**Đầu vào:** Hai nhánh không nối tiếp nhau. Nhánh A: v1 DA_DUYET, NV-TRA-03 đủ quyền; trước lúc xác nhận, đề nghị hủy hợp lệ đặt chặn trên v1. Nhánh B: không có chặn; yêu cầu phát hành mã YC-G01 đã thành công cho v1, nhưng phản hồi bị mất. Người dùng gửi lại cùng mã, cùng phiên bản, cùng kênh và cùng nội dung. Mọi quyền còn hiệu lực trong cả hai nhánh.

**Đầu ra:** Với từng nhánh, ghi quyết định, trạng thái kết quả, số sự kiện công bố mới và bằng chứng cần có. Giải thích tại sao gửi lại yêu cầu khác với phát hành lần mới. Nêu cách xử lý nếu mã YC-G01 được dùng lại với nội dung khác.

### Bài 3. Điều chỉnh có lưu vết và gửi lỗi

**Đầu vào:** v1 DA_PHAT_HANH và đang hiện hành. Người nhập được giao tạo v2 để sửa nhãn bản in giả lập, không đổi người bệnh hoặc nội dung chuyên môn. NV-DUYET-02 duyệt v2 độc lập, NV-TRA-03 phát hành v2 hợp lệ. Cổng người bệnh nhận cập nhật; kênh liên thông gửi lỗi và chưa xác nhận. Không có đề nghị thu hồi v1 trong ca này.

**Đầu ra:** Lập bảng trạng thái v1/v2 ở ba mốc: v2 còn NHAP, v2 vừa được duyệt, v2 vừa phát hành. Liệt kê tối thiểu sáu bằng chứng cần giữ, kèm trạng thái hai kênh nhận và bước xử lý lỗi tiếp theo. Nêu nội dung người được phép xem cần thấy khi mở đường dẫn v1 sau thay thế.

### Bài 4. Giới hạn quyền trong lịch trùng, gộp hồ sơ và hủy dịch vụ đã thu tiền

**Đầu vào:** Trong bài này, LH-G101 đã giữ cùng một nguồn lực tại CS-A từ 08:00 đến 08:30 ngày 15/08/2030. LH-G102 là yêu cầu mới chưa được chấp nhận, xin 08:15 đến 08:45 cùng ngày và nguồn lực; chính sách giả lập không cho đặt chồng. NB-G009 đã được xác minh trùng NB-G001 và có quyết định gộp hợp lệ. LK-G201 gắn LH-G101, CD-G301 thuộc lượt này, KQ-G401/v1 DA_PHAT_HANH. Một nhánh nghiệp vụ độc lập đã chấp thuận hủy toàn bộ CD-G301 và đảo toàn bộ phân bổ phí theo chứng từ gốc: 250.000 đồng người bệnh đã nộp, 700.000 đồng bảo hiểm chờ đối chiếu/chưa thanh toán, 50.000 đồng tài trợ chưa thanh toán. Chưa có quyết định thu hồi kết quả; các quyền định danh, lịch, dịch vụ và tài chính được giao cho các bộ phận tương ứng, không giao cho người nhập kết quả.

**Đầu ra:** Lập bốn dòng xử lý cho (1) yêu cầu lịch chồng, (2) gộp hồ sơ, (3) chứng từ đảo phân bổ/hoàn tiền, (4) hiệu lực kết quả. Mỗi dòng nêu bộ phận có thẩm quyền, đối tượng thay đổi và bằng chứng giữ lại. Tính tổng phí đảo, số tiền hoàn cho người bệnh, phần giảm chờ đối chiếu và phần giảm hỗ trợ chưa thanh toán; giải thích vì sao quyền nhập kết quả không thực hiện được các thay đổi này.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Ma trận quyền nền trong phạm vi và phân công được cấp:

| Người | Tạo | Sửa nháp | Duyệt | Phát hành | Chấp thuận thu hồi |
|---|---|---|---|---|---|
| NV-NHAP-01 | Có điều kiện | Có điều kiện | Có ở ca khác, không trên v1 tự tạo | Không | Không |
| NV-DUYET-02 | Không | Không | Có điều kiện | Không | Không |
| NV-TRA-03 | Không | Không | Không | Có điều kiện | Không |
| NV-THUHOI-04 | Không | Không | Không mặc định | Không | Có điều kiện |

Trên v1 đang CHO_DUYET, người nhập không được sửa vì không còn NHAP và không được tự duyệt dù có vai trò duyệt. Cần đối chiếu ít nhất phạm vi CS-A/DV-A, phân công còn hiệu lực, trạng thái/phiên bản và danh tính người tạo/sửa; khi phát hành còn kiểm tra người nhận/kênh. Quyền nền không loại bỏ điều kiện trên đối tượng cụ thể.

**Bài 2.** Nhánh A từ chối phát hành; v1 giữ DA_DUYET kèm chặn hủy, tạo 0 sự kiện công bố mới. Giữ tham chiếu đề nghị chặn, thời điểm và kết quả từ chối, vì điều kiện phải được kiểm tra ở lúc xử lý chứ không dựa màn hình đã mở. Nhánh B trả lại kết quả thành công đã lưu cho YC-G01; v1 vẫn DA_PHAT_HANH, tạo 0 sự kiện công bố và 0 nhiệm vụ gửi mới. Giữ tham chiếu yêu cầu gốc, sự kiện gốc và lần gửi lại để chứng minh cùng một quyết định được trả lại. Nếu cùng mã nhưng khác nội dung thì báo xung đột yêu cầu, không coi là lần lặp hợp lệ và không dùng nó để phát hành nội dung mới. Một yêu cầu mới vẫn phải qua đầy đủ kiểm tra; mã mới không tự cho phép tái công bố cùng phiên bản.

**Bài 3.** Khi v2 NHAP: v1 DA_PHAT_HANH/hiện hành, v2 chưa công bố. Khi v2 DA_DUYET: v1 vẫn DA_PHAT_HANH/hiện hành; dấu duyệt v2 độc lập. Khi phát hành v2: v1 DA_THAY_THE, v2 DA_PHAT_HANH/hiện hành trong cùng giao dịch. Giữ: nội dung v1/v2, yêu cầu và lý do điều chỉnh, liên kết nguồn v1, người tạo/sửa, phê duyệt đúng v2, hai sự kiện phát hành và trạng thái phân phối từng kênh. Đây là các bằng chứng để phân biệt nội dung từng được dùng với nội dung mới.

Cổng người bệnh ghi đã nhận cập nhật; kênh liên thông ghi gửi lỗi/chưa xác nhận, có người phụ trách và nhiệm vụ gửi lại tham chiếu cùng sự kiện thay thế. Không tạo lần phát hành mới để chữa lỗi gửi. Đường dẫn v1 hiển thị “đã thay thế” và hướng đến bản hiện hành khi quyền cho phép; vẫn giữ nội dung v1 trong lịch sử được bảo vệ. Không nói đã cập nhật ở mọi nơi khi còn một kênh lỗi.

**Bài 4.**

| Dòng | Bộ phận và kết quả | Bằng chứng / lý do |
|---|---|---|
| 1. Lịch | Bộ phận đặt lịch từ chối LH-G102 ở khung xin đặt hoặc đề nghị khung khác; giữ LH-G101 | Hai khoảng giao nhau 08:15–08:30 trên cùng nguồn lực; giữ yêu cầu, lý do từ chối, không hủy LK-G201/CD-G301/KQ-G401 |
| 2. Định danh | Bộ phận quản lý định danh thực hiện gộp có kiểm tra, giữ ánh xạ NB-G009→NB-G001 | Quyết định xác minh, mã nguồn/đích, liên kết lịch sử và đánh giá lại tài khoản cổng/người đại diện; không xóa v1 hoặc tự gộp quyền đăng nhập |
| 3. Dịch vụ/tài chính | Bộ phận dịch vụ ghi hủy theo quyết định; bộ phận tài chính lập điều chỉnh tham chiếu CD-G301 và khoản thu gốc | Đảo tổng 1.000.000 = hoàn người bệnh 250.000 + giảm phần bảo hiểm chờ đối chiếu 700.000 + giảm hỗ trợ chưa thanh toán 50.000 đồng. Hai phần chưa thanh toán không tạo khoản hoàn tiền mặt cho người bệnh |
| 4. Kết quả | Người có quyền kết quả đánh giá yêu cầu xử lý hiệu lực riêng; chưa tự đổi v1 DA_PHAT_HANH | Hủy dịch vụ không phải quyết định thu hồi kết quả. Giữ liên kết sự kiện hủy để xử lý tiếp và lịch sử v1; chỉ đổi hiệu lực theo hồ sơ, thẩm quyền và thông báo của quy trình kết quả |

Quyền result.create/edit chỉ tác động nháp được giao; không bao gồm quyền đặt lịch, gộp định danh, hủy dịch vụ hoặc hoàn tiền. Các con số trên là phép đảo phân bổ của tình huống giả lập đã được chấp thuận, không suy ra mức hưởng bảo hiểm hay nghĩa vụ pháp lý ngoài bài.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biết mã hồ sơ người bệnh và có quyền xem chưa đủ để sửa một kết quả?
2. Một người có hai vai trò nhập và duyệt có luôn vi phạm phân tách nhiệm vụ không? Điều kiện nào quyết định?
3. Dấu duyệt chỉ gắn mã KQ-G401 nhưng không xác định phiên bản gây rủi ro gì?
4. Đề nghị thu hồi, mất hiệu lực tại nguồn và xác nhận đã nhận ở kênh đích khác nhau thế nào?
5. Vì sao bản nháp mới nhất không nhất thiết là bản hiện hành trên cổng người bệnh?
6. Quản trị viên tài khoản và bộ phận đối chiếu bảo hiểm có mặc nhiên được xem toàn bộ nội dung hoặc sửa kết quả không?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Mã định danh giúp tìm đúng đối tượng, không cấp thẩm quyền. Cần quyền sửa riêng, phạm vi cơ sở/nhóm, phân công, trạng thái NHAP và đúng phiên bản; nếu không, quyền đọc sẽ bị biến thành quyền ghi trái mục đích.
2. Không luôn vi phạm: một người có thể nhập ca này và duyệt ca khác được phân công. Trong chính sách bài, vi phạm xuất hiện khi họ duyệt đúng phiên bản mình tạo hoặc sửa; phải đối chiếu danh tính với lịch sử phiên bản, không chỉ so tên vai trò.
3. Nội dung có thể đã thay đổi hoặc có v2 mà vẫn bị hiểu là đã được duyệt. Gắn phê duyệt với đúng phiên bản và nội dung đã khóa giúp chứng minh thứ được công bố chính là thứ được chấp thuận.
4. Đề nghị là hồ sơ chờ quyết định; mất hiệu lực tại nguồn là kết quả thực thi quyết định hợp lệ; xác nhận kênh đích là bằng chứng phân phối riêng. Một mốc không tự chứng minh hai mốc còn lại đã hoàn tất.
5. Nháp chưa qua duyệt và công bố. Nếu đưa bản mới nhất ra cổng ngay khi lưu thì bỏ qua kiểm soát; bản hiện hành trước đó còn được sử dụng theo chính sách cho tới khi thay thế hoặc thu hồi hợp lệ.
6. Không. Quản trị tài khoản không tự có thẩm quyền xử lý nội dung nghiệp vụ; bộ phận bảo hiểm chỉ truy cập chứng từ cần thiết theo nhiệm vụ đã được cấp. Cả quyền đọc lẫn quyền sửa phải được xác định rõ, tránh quyền quá mức chỉ vì nhu cầu hỗ trợ hoặc đối chiếu.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ đối tượng được tác động bằng mã hồ sơ, lượt khám, chỉ định, phần kết quả và phiên bản; không suy ra quyền từ mã người bệnh.
- [ ] Ma trận tách tạo, sửa, duyệt, phát hành, đề nghị và chấp thuận hủy/thu hồi; thử tài khoản chỉ có một quyền không được tự có quyền khác.
- [ ] Ca người có nhiều vai trò tự duyệt/tự chấp thuận bị từ chối theo chính sách độc lập; có người thay thế đúng phạm vi, không dùng chung tài khoản.
- [ ] Bản nộp duyệt bị khóa; phê duyệt xác định đúng phiên bản và nội dung, bản điều chỉnh không mang dấu duyệt cũ.
- [ ] Kiểm tra quyền và chặn được thực hiện lại tại thời điểm ghi ở mọi điểm truy cập; quyền hết hiệu lực hoặc màn hình cũ không cho phát hành.
- [ ] Hai yêu cầu tạo đồng thời không sinh phần kết quả gốc trùng; yêu cầu phát hành lặp không sinh thêm sự kiện công bố hoặc nhiệm vụ gửi.
- [ ] Thay thế giữ bản cũ, lý do và liên kết; chỉ một bản hiện hành sau giao dịch, không công bố nháp cho người bệnh.
- [ ] Hủy/thu hồi giữ bằng chứng, tách chấp thuận khỏi thực thi; báo cáo thể hiện nguồn đã đổi hiệu lực và từng kênh gửi lỗi/chưa nhận.
- [ ] Ca đặt chồng nguồn lực và gộp hồ sơ đã xác minh được kiểm chứng; không làm mất liên kết đúng lượt, lịch sử kết quả hoặc tự gộp quyền cổng.
- [ ] Điều chỉnh dịch vụ đã thu tiền có chứng từ gốc và phân bổ từng bên; không hoàn phần chưa thu của bảo hiểm/tài trợ cho người bệnh.
- [ ] Nhật ký ghi người yêu cầu/thực thi, quyết định, phiên bản và trước/sau, được bảo vệ khỏi sửa/xóa và truy cập ngoài nhiệm vụ; chỉ dùng dữ liệu giả lập khi kiểm thử.

## Ghi nhớ

**Điểm cốt lõi:** tạo, sửa, duyệt, phát hành và hủy là những quyết định nghiệp vụ khác nhau. Phân quyền tốt phải gắn từng quyết định với đúng người, đúng phạm vi, đúng trạng thái và đúng phiên bản, đồng thời giữ được dấu vết khi kết quả đã đến người nhận. Kiểm soát kết quả không thay thế kiểm soát định danh, lịch hẹn, chỉ định hoặc phần viện phí từng bên chịu.

## Tài liệu tham khảo

Các liên kết dưới đây đã được kiểm tra trực tiếp từ nguồn chính thức trong lượt biên tập. FHIR R4 được chọn làm bản tham chiếu cố định, không tuyên bố là bản mới nhất. Các trạng thái và ma trận quyền trong bài là mô hình nghiệp vụ giả lập, không ánh xạ một-một bắt buộc sang FHIR; đây không phải hướng dẫn chẩn đoán, điều trị hay kết luận tuân thủ pháp luật.

1. [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final). Tra nhóm Access Control về phân tách nhiệm vụ/quyền tối thiểu và nhóm Audit and Accountability về kiểm soát nhật ký để xây dựng danh sách câu hỏi đặc tả quyền.
2. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html). Tra cấu trúc báo cáo kết quả, quan hệ với người bệnh, lượt khám, yêu cầu dịch vụ và trạng thái; hỗ trợ tránh gộp chỉ định với kết quả thành một đối tượng.
3. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html). Tra nguồn gốc dữ liệu, chủ thể và hoạt động tạo/sửa một phiên bản; dùng để rà bằng chứng của bản điều chỉnh và quan hệ với bản nguồn.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra nhật ký sự kiện, chủ thể, đối tượng và kết quả thao tác, cùng sự khác biệt với Provenance; hỗ trợ yêu cầu bảo vệ dấu vết truy cập và thay đổi dữ liệu.

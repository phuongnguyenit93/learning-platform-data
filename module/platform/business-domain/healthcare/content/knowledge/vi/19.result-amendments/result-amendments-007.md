# Thông báo đính chính đến các bên đã nhận và ghi trạng thái xác nhận

> **Trọng tâm bài học:** Theo dõi từng chủ thể đã nhận bản cũ từ bằng chứng phân phối đến quyết định quyền hiện tại, định tuyến giả lập và xác nhận tiếp nhận đúng bản đính chính. **Nguyên tắc cốt lõi:** Chuyển thành công không phải ACK, đóng ngoại lệ không phải đã xác nhận; mọi kết luận hoàn tất phải đối soát được với phạm vi và lịch sử phiên bản.

## Mục tiêu học tập

- Phân biệt lịch sử phát hành, danh sách bên từng nhận, quyền nhận hiện tại và ACK trên cùng một bộ dữ liệu giả lập.
- Lập danh sách nghĩa vụ có tham chiếu phân phối, kể cả khi có hồ sơ trùng, quyền bị thu hồi hoặc đầu mối tiếp nhận thay đổi.
- Thiết kế hai trục định tuyến và xác nhận, giữ lịch sử khi có lỗi, nhắc lại hoặc phiên bản đính chính tiếp theo.
- Kiểm chứng thẩm quyền, chủ thể và phạm vi phiên bản trước khi công nhận một ACK.
- Tính số nghĩa vụ, số lần thử, tỷ lệ ACK và số ngoại lệ để quyết định một đợt có được kết thúc hay không.

## 1. Phạm vi của bài

Khi một kết quả đã được phát hành rồi được đính chính theo quy trình phê duyệt, việc có phiên bản mới chưa đồng nghĩa các bên từng nhận phiên bản cũ đã biết. Cơ sở cần trả lời riêng ba câu hỏi: **ai đã nhận bản nào; thông báo đính chính nào được phép chuyển cho họ lúc này; họ đã xác nhận đúng thông báo đó chưa**.

Bài học tập trung vào nghiệp vụ lập danh sách bên nhận, định tuyến giả lập, theo dõi và ghi nhận xác nhận (ACK) của đính chính đã được phê duyệt. Không bàn về nội dung chuyên môn của kết quả, cách tạo ra kết quả, chẩn đoán hoặc điều trị. Không dùng ACK để suy ra ai đã hiểu, đã có quyết định chuyên môn hoặc đã thực hiện hành động chăm sóc.

> **Ranh giới thực hành:** Toàn bộ mã, vai trò, thời hạn và số tiền dưới đây là giả lập. `MOCK_BOX_*` chỉ là nhãn đích nội bộ của bộ dữ liệu học tập, không phải địa chỉ có thể liên hệ. “Gửi”, “chuyển” và “nhắc” trong bài chỉ có nghĩa tạo hoặc chuyển trạng thái một bản ghi mô phỏng. Không gửi thông báo thật, không gọi hệ thống ngoài, không có liên kết truy cập kết quả và không chứa dữ liệu người bệnh thật.

## 2. Phân biệt đúng các đối tượng trước khi định tuyến

| Đối tượng | Ý nghĩa trong nghiệp vụ | Không được đánh đồng với |
|---|---|---|
| Hồ sơ người bệnh | Định danh quản lý người được phục vụ; có thể có mã cũ được liên kết sau gộp có phê duyệt | Đích nhận thông báo hoặc một lần đến cơ sở |
| Lịch hẹn | Kế hoạch phục vụ dự kiến; có thể đổi, trùng hoặc hủy | Lượt khám đã phát sinh |
| Lượt khám | Lần tiếp nhận thực tế, gắn với bối cảnh vận hành | Một chỉ định hoặc một bản kết quả |
| Chỉ định dịch vụ | Yêu cầu cung cấp dịch vụ trong quy trình | Bằng chứng kết quả đã phát hành hoặc đã được chuyển cho bên nào |
| Kết quả logic | Đối tượng nghiệp vụ có định danh ổn định | Một phiên bản riêng lẻ |
| Phiên bản kết quả | Bản nội dung được phát hành tại một mốc, có quan hệ thay thế/đính chính | Thông báo hoặc ACK |
| Lần phân phối | Dấu vết một phiên bản được chuyển cho một bên theo quyền tại thời điểm đó | Quyền nhận vĩnh viễn |
| Thông báo đính chính | Bản ghi quản trị cho biết một phiên bản đã được thay thế và cần xử lý việc tiếp nhận | Toàn bộ nội dung kết quả |
| Xác nhận nghiệp vụ | Bằng chứng một chủ thể có thẩm quyền xác nhận tiếp nhận đúng đính chính | Việc hạ tầng đã nhận dữ liệu |

Người chi trả một khoản viện phí không mặc nhiên có quyền xem kết quả. Người đặt lịch cũng không mặc nhiên là người được đại diện nhận kết quả. Ngược lại, người đã nhận kết quả theo quyền hợp lệ trước đây có thể không còn được phép nhận nội dung ở hiện tại.

Một lịch hẹn trùng cần được giải quyết ở nghiệp vụ đặt lịch; không tạo thêm bên nhận chỉ vì thấy hai mã lịch. Một chỉ định bị hủy sau khi đã thu tiền cần đi qua quy trình hủy, hoàn hoặc điều chỉnh viện phí riêng; không dùng ACK đính chính làm chứng từ hoàn tiền.

## 3. Điểm bắt đầu và hồ sơ xử lý đính chính

### 3.1. Điều kiện đầu vào

Chỉ mở đợt thông báo sau khi có đủ:

1. Mã kết quả logic và phiên bản cũ từng được phát hành.
2. Phiên bản thay thế đã được phê duyệt, phát hành theo quy trình của cơ sở.
3. Quan hệ rõ ràng giữa bản cũ và bản thay thế; không xóa hoặc ghi đè lịch sử bản cũ.
4. Nhật ký phân phối bản cũ, hoặc một việc đối soát có chủ sở hữu nếu nhật ký thiếu.
5. Chính sách phạm vi bên nhận và yêu cầu ACK đã được cơ sở phê duyệt.
6. Vai trò chịu trách nhiệm xử lý từng ngoại lệ và điều kiện kết thúc.

Không tự suy rằng bản nháp là bản phát hành, hoặc phiên bản có số thứ tự lớn nhất luôn là bản được phép sử dụng. Nếu có hai bản cùng được đánh dấu hiện hành, giữ đợt định tuyến ở trạng thái chờ xử lý xung đột; không chọn một bản dựa vào tên tệp.

### 3.2. Danh sách gốc không phải danh sách liên hệ hiện tại

Danh sách bên từng nhận nên được lập từ **nhật ký phân phối phiên bản cũ**, không phải từ danh bạ hôm nay hoặc danh sách người từng mở hồ sơ. Danh sách người đã truy cập, nếu có, là bằng chứng bổ sung để đối soát theo chính sách, không được âm thầm nhập vào danh sách nhận mới.

Mỗi bên thuộc phạm vi phải có một dòng xử lý. Không xóa dòng của bên đã mất quyền, không loại dòng vì khó tìm đầu mối, không bỏ qua lần phân phối cũ chưa rõ trạng thái. Nếu không chứng minh được nhật ký đã đầy đủ, ghi rõ `RECIPIENT_SCOPE_INCOMPLETE`; chưa được tuyên bố đã thông báo đủ.

Tách hai lớp:

- **Ảnh chụp phạm vi:** ai đã nhận bản nào theo bằng chứng nào. Khi có bằng chứng bổ sung, tạo lần bổ sung có nguồn gốc, không sửa âm thầm ảnh chụp đã chốt.
- **Quyết định xử lý hiện tại:** có còn quyền nhận không, đích giả lập nào được dùng, có cần ACK không, ai được xác nhận thay và vì sao.

Kiểm tra lại quyền ngay trước mỗi lần chuyển bản ghi, kể cả lần nhắc. Ảnh chụp quyền ở thời điểm chốt danh sách chỉ là bằng chứng lịch sử, không phải giấy phép bỏ qua thay đổi sau đó.

## 4. Quy tắc định tuyến tối thiểu dữ liệu

### 4.1. Ma trận quyết định

| Tình huống | Xử lý mô phỏng | Bằng chứng bắt buộc |
|---|---|---|
| Bên nhận cũ còn quyền, đích còn hợp lệ | Tạo bản ghi ở đích giả lập đã được duyệt | Căn cứ phân phối cũ, lần kiểm tra quyền, phiên bản chính sách |
| Quyền đã hết hoặc bị thu hồi | Giữ dòng, đặt chờ rà soát quyền; không chuyển nội dung | Lý do, mốc hiệu lực, chủ sở hữu rà soát |
| Có người nhận thay nhưng chưa xác minh ủy quyền | Chưa chuyển sang người thay | Hồ sơ xác minh hoặc quyết định từ chối |
| Đầu mối cũ không còn đảm nhiệm vai trò | Tạm dừng định tuyến; người quản lý xác minh đầu mối kế nhiệm | Vai trò, phạm vi đại diện, người phê duyệt ánh xạ mới |
| Không tìm thấy đích đã duyệt | Ghi lỗi định tuyến, phân công xử lý | Mã lỗi, thời điểm, người phụ trách |
| Nhật ký cho thấy đã phân phối nhưng không rõ bên nhận | Giữ ngoại lệ phạm vi chưa đầy đủ | Nguồn nhật ký và kết quả đối soát |
| Bên mới yêu cầu nhận nhưng chưa từng nhận bản cũ | Không tự thêm như bên nhận cũ | Nếu được duyệt, lập luồng cấp quyền/phân phối mới riêng |

Với bên đã mất quyền, ngay cả thông tin “có đính chính” cũng có thể là thông tin cần bảo vệ. Không mặc định chuyển một thông báo rút gọn ra ngoài. Chủ thể có thẩm quyền quyết định có phương án hợp lệ hay phải kết thúc bằng ngoại lệ được duyệt. Bài thực hành chỉ ghi quyết định giả lập, không thực hiện liên hệ.

### 4.2. Nội dung bản ghi thông báo

Một bản ghi định tuyến quản trị có thể gồm:

- Mã thông báo và mã đợt đính chính.
- Mã kết quả nội bộ, mã phiên bản cũ và phiên bản thay thế.
- Mã bên nhận, vai trò nhận và mã đích giả lập.
- Nhãn “bản cũ đã được thay thế”, không chép nội dung chuyên môn.
- Thời điểm phát hành thông báo, hạn xác nhận theo quy ước nội bộ.
- Yêu cầu ACK nào được áp dụng và mã tham chiếu để ghi ACK trong bộ mô phỏng.

Không đưa họ tên thật, số liên lạc, địa chỉ, thông tin bảo hiểm hoặc nội dung kết quả vào nhãn đích hay nhật ký lỗi. Nếu cần nhận diện trong hệ thống thật, đó phải là thiết kế riêng được phê duyệt về quyền và dữ liệu tối thiểu; bài học không triển khai kết nối đó.

### 4.3. Tách quyền theo vai trò

- **Điều phối đính chính:** lập danh sách, theo dõi trạng thái và xử lý nhắc theo chính sách; không tự phê duyệt quyền mới.
- **Người quản lý quyền:** quyết định tính hợp lệ của bên nhận và người đại diện; mọi thay đổi có mốc hiệu lực và căn cứ.
- **Người phê duyệt phát hành:** xác nhận phiên bản được phát hành; không tự ghi ACK thay các bên nhận.
- **Bên nhận hoặc đại diện được xác minh:** xác nhận đúng phạm vi đã được giao.
- **Người đối soát:** kiểm tra phạm vi, ngoại lệ và bằng chứng kết thúc; không sửa nhật ký gốc để làm đẹp tỷ lệ hoàn thành.
- **Nhân sự viện phí:** chỉ nhận thông tin tài chính thuộc quyền. Không thêm họ vào danh sách nhận kết quả vì có khoản thu liên quan.

Một người có nhiều vai trò vẫn phải để lại dấu vết vai trò đang dùng. Quyền quản trị hệ thống không tự tạo quyền đọc nội dung kết quả hoặc quyền ACK đại diện.

## 5. Dữ liệu cần giữ để truy vết

| Nhóm | Trường gợi ý | Ý nghĩa |
|---|---|---|
| Đợt đính chính | `amendment_id`, `result_id`, `old_version`, `new_version`, `release_ref` | Khóa quan hệ giữa các phiên bản và lần phát hành được duyệt |
| Phạm vi | `scope_revision`, `recipient_id`, `distribution_refs`, `scope_reason` | Chứng minh vì sao một bên nằm trong phạm vi |
| Quyền | `authorization_ref`, `checked_at`, `effective_status`, `policy_version` | Tái dựng quyết định quyền tại từng lần định tuyến |
| Định tuyến | `notification_id`, `route_generation`, `mock_destination`, `routing_state` | Không mất dấu khi đổi đích đã được duyệt |
| Lần chuyển | `attempt_id`, `attempted_at`, `technical_outcome`, `error_code` | Phân biệt một nghĩa vụ thông báo với nhiều lần thử |
| ACK | `ack_id`, `notification_id`, `ack_state`, `actor_id`, `actor_role`, `acted_at`, `recorded_at` | Xác định ai xác nhận điều gì, khi nào |
| Bằng chứng ACK | `ack_scope`, `authority_ref`, `evidence_ref` | Chứng minh xác nhận đúng bên, đúng đợt, đúng phiên bản |
| Ngoại lệ | `exception_code`, `owner`, `due_at`, `decision_ref` | Không làm mất trách nhiệm khi chưa thể định tuyến |
| Kết thúc | `closure_state`, `closed_by`, `closed_at`, `closure_reason` | Phân biệt hoàn tất ACK với đóng có ngoại lệ |

`evidence_ref` và các trường tham chiếu chỉ là mã bản ghi giả lập, không phải liên kết. Không cần đưa nội dung đính chính vào từng lần thử. Mã bên nhận đại diện cho đúng chủ thể nhận, không chỉ cho một hộp nhận dùng chung.

Lưu cả `acted_at` và `recorded_at` để phân biệt thời điểm sự kiện và thời điểm được ghi nhận. Không sửa ngược mốc thời gian khi nhận ACK muộn. Mọi lần thay đổi trạng thái cần người hoặc tác nhân thực hiện, trạng thái trước/sau và lý do; sửa sai bằng sự kiện bổ sung có tham chiếu đến bản ghi cần sửa.

## 6. Mô hình trạng thái: chuyển được chưa khác với xác nhận chưa

### 6.1. Hai trục riêng biệt

**Trục định tuyến** có thể gồm `PLANNED`, `READY`, `HELD`, `MOCK_QUEUED`, `MOCK_DELIVERED`, `FAILED`, `CANCELLED_BEFORE_ROUTE`. `MOCK_DELIVERED` chỉ chứng minh bộ mô phỏng ghi nhận chuyển đến đích; không chứng minh một người đã tiếp nhận.

**Trục ACK** có thể gồm:

| Trạng thái ACK | Ý nghĩa |
|---|---|
| `NOT_REQUIRED` | Chính sách xác định không bắt buộc ACK, có căn cứ được lưu |
| `AWAITING` | Đang chờ người có quyền xác nhận đúng đính chính |
| `ACK_RECORDED` | Đã có ACK hợp lệ về đúng bên nhận, thông báo và phiên bản |
| `DECLINED` | Bên nhận phản hồi không tiếp nhận theo vai trò/phạm vi được ghi; cần xử lý ngoại lệ |
| `DISPUTED` | Có tranh chấp về chủ thể hoặc phạm vi xác nhận, chưa được tính hoàn tất |
| `OVERDUE` | Quá hạn quản trị chưa có ACK hợp lệ |
| `SUPERSEDED` | Nghĩa vụ đang chờ thuộc đợt cũ đã được thay bằng nghĩa vụ đợt mới theo quyết định có lưu vết |

ACK tiếp nhận không phải sự đồng ý với tính đúng đắn của nội dung. Nếu bên nhận xác nhận đã tiếp nhận nhưng có phản ánh khác, giữ sự kiện ACK và mở việc phản ánh riêng theo chính sách, không diễn giải ACK thành chấp thuận chuyên môn.

### 6.2. Luồng quản trị tổng quát

```mermaid
flowchart TD
    A["Đính chính đã được phê duyệt và phát hành"] --> B["Chốt phạm vi từ lịch sử phân phối và lập nghĩa vụ"]
    B --> C{"Đủ bằng chứng và quyền hiện tại?"}
    C -- Chưa --> H["Giữ xử lý và giao chủ sở hữu ngoại lệ"]
    C -- Có --> D["Chuẩn bị bản ghi định tuyến giả lập đã được duyệt"]
    D --> E{"Kết quả định tuyến giả lập"}
    E -- Lỗi --> F["Ghi lần thử lỗi và xem xét thử lại"]
    F --> C
    E -- Thành công --> G{"Chính sách bắt buộc ACK?"}
    G -- Không --> N["Ghi căn cứ không yêu cầu ACK"]
    G -- Có --> I["Chờ ACK đúng chủ thể và phiên bản"]
    I --> J{"ACK hợp lệ trong phạm vi?"}
    J -- Có --> K["Ghi sự kiện ACK bất biến"]
    J -- Không --> L["Giữ ngoại lệ hoặc quá hạn và phân công"]
    H --> M["Đối soát phạm vi và quyết định kết thúc"]
    N --> M
    K --> M
    L --> M
    M --> O{"Còn nghĩa vụ mở hoặc bằng chứng thiếu?"}
    O -- Có --> P["Chưa hoàn tất, tiếp tục theo chủ sở hữu"]
    O -- Không --> Q["Kết thúc với nhãn kết quả trung thực"]
```

Các nhánh tới bước đối soát không có nghĩa được phép đóng ngay. Ngoại lệ còn mở, quyền chưa rõ hoặc phạm vi chưa đầy đủ đều chặn kết thúc “đã hoàn tất”.

### 6.3. Điều kiện công nhận ACK

Một ACK chỉ được tính khi:

1. Có mã thông báo thuộc đúng bên nhận và đúng đợt đính chính.
2. Phạm vi ACK chỉ rõ phiên bản thay thế hoặc tập phiên bản được xác nhận.
3. Chủ thể thực hiện có quyền xác nhận tại thời điểm ACK; trường hợp đại diện có căn cứ ủy quyền hợp lệ.
4. Không có tranh chấp chưa giải quyết về danh tính hoặc phạm vi.
5. Bằng chứng và thời điểm được ghi mà không ghi đè lịch sử.

Phản hồi “đã thấy” không có tham chiếu đủ rõ được giữ làm bằng chứng chờ làm rõ, chưa tính `ACK_RECORDED`. Xác nhận ở hộp tiếp nhận của một tổ chức chỉ hoàn thành nghĩa vụ ở cấp tổ chức khi chính sách quy định như vậy; không suy ra mọi cá nhân trong tổ chức đã tiếp nhận.

## 7. Chống lặp, nhắc lại và phiên bản đính chính tiếp theo

### 7.1. Một nghĩa vụ có thể có nhiều lần thử

Khóa nghĩa vụ gợi ý là `(amendment_id, recipient_id, ack_scope)`. Mỗi lần thử dùng `attempt_id` riêng. Khi một bên từng nhận cùng phiên bản qua hai lần phân phối, giữ cả hai tham chiếu nguồn nhưng không mặc nhiên tạo hai nghĩa vụ giống hệt nhau.

Không gộp hai chủ thể chỉ vì họ dùng cùng mã hộp nhận. Không tách một chủ thể thành hai nghĩa vụ chỉ vì đổi đầu mối hợp lệ. Nếu phạm vi trách nhiệm thực sự khác nhau, chính sách phải quy định rõ trước khi tạo nghĩa vụ riêng.

Nhận lặp cùng một ACK không làm tăng số bên đã xác nhận. Giữ dấu vết sự kiện lặp và tham chiếu ACK đầu tiên. Ghi nhận nhiều lần thử chuyển không làm tăng số bên đã được xử lý.

### 7.2. Nhắc và quá hạn

Quy ước minh họa: hạn ACK là bốn giờ làm việc theo lịch vận hành giả lập; chuyển cấp quản trị sau khi quá hạn. Đây không phải thời hạn pháp lý hay chỉ dẫn xử lý chuyên môn. Cơ sở phải tự phê duyệt lịch làm việc, múi giờ, thời điểm bắt đầu đếm và quy tắc khi tạm giữ quyền.

Trước mỗi lần nhắc, kiểm tra ACK mới nhất, đợt đính chính còn hiệu lực và quyền hiện tại. Nếu ACK vừa được ghi, hủy lần nhắc chưa chuyển và lưu lý do. Quá hạn chỉ đổi nhãn và tạo trách nhiệm xử lý; không tự xác nhận thay bên nhận, không tự mở rộng quyền và không chuyển nội dung cho người không có quyền.

### 7.3. Khi xuất hiện phiên bản tiếp theo

Nếu bản `V3` được phát hành trong lúc một nghĩa vụ thông báo `V1 → V2` còn mở:

- Lưu nguyên đợt `V1 → V2`, các lần thử và mọi ACK đã có.
- Mở đợt mới có quan hệ phiên bản rõ ràng. Phạm vi bên nhận cần xét các lần phân phối liên quan và chính sách, không chỉ sao chép danh sách hôm trước.
- Chỉ đánh dấu nghĩa vụ cũ `SUPERSEDED` bằng quyết định có căn cứ; trạng thái này không phải đã ACK.
- ACK đến muộn cho `V2` vẫn được ghi đúng vào đợt cũ; không tự đổi thành ACK cho `V3`.
- Nếu cho phép ACK tích lũy, bằng chứng phải chỉ rõ tập phiên bản bao phủ. Không tự suy ra từ thời điểm phản hồi.

Nếu nghĩa vụ cũ đã có quyết định `SUPERSEDED`, ghi ACK đến muộn thành sự kiện bổ sung gắn đúng đợt cũ, không ghi đè quyết định thay thế. Báo cáo phân biệt sự kiện ACK lịch sử với số nghĩa vụ ACK của đợt đang hoạt động, tránh cộng ACK cũ vào tỷ lệ của đợt mới.

## 8. Sản phẩm mẫu: tình huống xuyên suốt hoàn toàn giả lập

### 8.1. Bối cảnh và dữ kiện

Hồ sơ `DEMO-P021` có lịch hẹn `DEMO-A011`, lượt khám `DEMO-E031`, chỉ định `DEMO-O041` và kết quả logic `DEMO-R051`. Các mã có quan hệ nhưng không thay thế nhau. Bản `V1` của `DEMO-R051` đã được phát hành. Bản đính chính `V2` đã được phê duyệt qua `DEMO-REL02`. Không mô tả nội dung kết quả.

Đợt quản trị là `DEMO-AM02`, áp dụng chính sách giả lập `DEMO-POL03`. Chính sách yêu cầu ACK cho mỗi chủ thể từng nhận trong phạm vi; không cho phép hộp dùng chung tự ACK thay tất cả các chủ thể.

Nhật ký phân phối có năm dòng:

| Mã dòng | Phiên bản | Bên nhận | Đích ở lần phân phối cũ |
|---|---|---|---|
| `DEMO-D01` | `V1` | `DEMO-U01`, bộ phận vận hành A | `MOCK_BOX_A` |
| `DEMO-D02` | `V1` | `DEMO-U02`, bộ phận vận hành B | `MOCK_BOX_B_OLD` |
| `DEMO-D03` | `V1` | `DEMO-U03`, đại diện đã được ghi nhận trước đây | `MOCK_BOX_C` |
| `DEMO-D04` | `V1` | `DEMO-U04`, đầu mối nhận D | `MOCK_BOX_D` |
| `DEMO-D05` | `V1` | `DEMO-U01`, lần phân phối lặp | `MOCK_BOX_A` |

Có **bốn chủ thể trong phạm vi**, không phải năm. Kiểm tra hiện tại cho thấy:

- `DEMO-U01` còn quyền, đích hợp lệ.
- `DEMO-U02` còn quyền ở cấp bộ phận; đích cũ hết hiệu lực. Đích `MOCK_BOX_B_NEW` chỉ được dùng sau khi có quyết định ánh xạ `DEMO-AUTH22`.
- `DEMO-U03` đã bị thu hồi quyền trước khi mở đợt này. Không chuyển bất kỳ nội dung nào, kể cả nhãn đính chính, ra đích cũ.
- `DEMO-U04` còn quyền nhưng lần định tuyến giả lập đầu bị lỗi.

### 8.2. Diễn tiến và kết quả đối soát

1. Lập bốn nghĩa vụ, lưu hai tham chiếu `DEMO-D01` và `DEMO-D05` cho cùng `DEMO-U01`.
2. `DEMO-U01`: một lần chuyển giả lập thành công, một ACK hợp lệ cho `DEMO-AM02/V2`. Ghi `ACK_RECORDED`.
3. `DEMO-U02`: ban đầu `HELD` do đích cũ hết hiệu lực. Sau quyết định `DEMO-AUTH22`, tạo thế hệ định tuyến mới, chuyển giả lập thành công và nhận ACK đúng vai trò. Giữ lịch sử đích cũ, không sửa nó thành đích mới.
4. `DEMO-U03`: giữ ngoại lệ quyền. Người quản lý quyền xác nhận không có tuyến nhận hợp lệ trong phạm vi và phê duyệt kết thúc ngoại lệ bằng `DEMO-EX03`. Ghi `CLOSED_WITH_APPROVED_EXCEPTION`, không ghi ACK và không ghi “đã chuyển”.
5. `DEMO-U04`: ghi lần thử lỗi `DEMO-T41`; sau kiểm tra lại quyền, lần thử `DEMO-T42` thành công. ACK hợp lệ đến sau hạn quản trị. Ghi ACK muộn và giữ dấu vết từng quá hạn.

Bảng cuối:

| Bên nhận | Lần thử định tuyến | Chuyển giả lập thành công | ACK hợp lệ | Kết quả nghĩa vụ |
|---|---:|---:|---:|---|
| `DEMO-U01` | 1 | 1 | 1 | Hoàn tất ACK |
| `DEMO-U02` | 1 | 1 | 1 | Hoàn tất ACK sau xác minh đích |
| `DEMO-U03` | 0 | 0 | 0 | Đóng ngoại lệ có phê duyệt |
| `DEMO-U04` | 2 | 1 | 1 | Hoàn tất ACK muộn |
| **Tổng** | **4** | **3** | **3** | **3 ACK và 1 ngoại lệ được duyệt** |

Đối soát cuối: `4 nghĩa vụ = 3 hoàn tất ACK + 1 đóng ngoại lệ + 0 còn mở`. Tỷ lệ ACK trên toàn phạm vi là `3/4 = 75%`; không công bố “100% các bên đã xác nhận”. Có thể báo “100% nghĩa vụ đã có kết quả xử lý” kèm ngay phân tách ba ACK và một ngoại lệ. Trước khi `DEMO-EX03` được phê duyệt, nghĩa vụ thứ tư vẫn mở và đợt chưa được kết thúc.

Lần định tuyến lỗi không làm tổng bên nhận thành năm. ACK muộn không xóa sự kiện quá hạn. Quyết định đóng ngoại lệ không biến thành bằng chứng bên nhận đã biết đính chính.

### 8.3. Nhánh liên quan cần giữ độc lập

- **Hồ sơ trùng:** nếu `DEMO-P021` được gộp vào mã chuẩn sau phê duyệt, giữ ánh xạ mã cũ, tham chiếu phân phối và lịch sử phiên bản. Không chuyển các ACK của một người khác chỉ vì có mã hồ sơ trùng trước đây. Nếu quan hệ danh tính còn tranh chấp, tạm giữ tuyến liên quan.
- **Lịch hẹn trùng:** hủy một lịch hẹn dự kiến không xóa bằng chứng phân phối kết quả của lượt khám đã phát sinh; cũng không tạo thông báo cho người chỉ gắn với lịch hẹn chưa được xác minh quyền.
- **Hủy dịch vụ đã thu tiền:** giả sử một dịch vụ khác, `DEMO-O099`, có tổng thu giả lập 600.000 đồng, người bệnh chịu 200.000 đồng và bên chi trả mô phỏng chịu 400.000 đồng. Nếu toàn bộ khoản đã thu được phê duyệt hoàn, sổ tài chính theo dõi hoàn riêng 200.000 và 400.000 đồng cho đúng bên, tổng 600.000 đồng. Không nhập khoản này vào đợt `DEMO-AM02`; không coi ACK là đã hoàn tiền; không cấp quyền nhận kết quả cho bên chi trả chỉ vì có khoản hoàn.

### 8.4. Bộ tiêu chí nghiệm thu đầu-cuối

Đầu ra của người phân tích gồm ảnh chụp năm dòng phân phối, bốn nghĩa vụ, các lần kiểm tra quyền và định tuyến, ba bằng chứng ACK, quyết định ngoại lệ cùng báo cáo kết thúc. Mọi mã bằng chứng trong bảng dưới là mã bản ghi mô phỏng, không phải đích truy cập.

| Mã | Given: dữ kiện đã có | When: sự kiện mô phỏng | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| AC01 | `DEMO-D01` và `DEMO-D05` cùng chủ thể `DEMO-U01`, cùng phạm vi `V2` | Chốt phạm vi `DEMO-AM02` | Chỉ một nghĩa vụ của `DEMO-U01`, giữ cả hai tham chiếu; tổng phạm vi là bốn nghĩa vụ |
| AC02 | `DEMO-U02` còn quyền nhưng đích cũ hết hiệu lực | Chưa có `DEMO-AUTH22` | Giữ `HELD`, số lần thử bằng 0; sau phê duyệt mới tạo thế hệ đích mới, không sửa lịch sử đích cũ |
| AC03 | `DEMO-U03` đã mất quyền | Đánh giá định tuyến và kết thúc ngoại lệ | Không tạo lần chuyển ra `MOCK_BOX_C`; trước `DEMO-EX03` vẫn mở, sau quyết định ghi đóng ngoại lệ, số ACK bằng 0 |
| AC04 | `DEMO-U04` còn quyền, `DEMO-T41` lỗi | Kiểm tra lại quyền rồi thực hiện `DEMO-T42` thành công | Một nghĩa vụ có hai lần thử, một chuyển giả lập thành công; chưa có ACK thì vẫn chưa hoàn tất ACK |
| AC05 | ACK của `DEMO-U04` hợp lệ nhưng được ghi sau hạn quản trị | Ghi nhận ACK rồi nhận lặp cùng bằng chứng | Ghi ACK muộn, giữ sự kiện quá hạn; lần nhận lặp chỉ tham chiếu ACK đầu, không tăng tổng ACK |
| AC06 | Ba ACK hợp lệ, `DEMO-EX03` đã duyệt, phạm vi đầy đủ, không còn nghĩa vụ mở | Đối soát kết thúc | `CLOSED_WITH_APPROVED_EXCEPTIONS`; báo 3/4 ACK, một ACK muộn, một ngoại lệ, bốn lần thử và ba chuyển giả lập thành công |

Để kiểm thử AC05 nhất quán, chính sách giả lập của ca này tính hạn theo thời điểm **ghi nhận ACK hợp lệ** (`recorded_at`) trong lịch làm việc mô phỏng; vẫn lưu `acted_at` độc lập. Nếu thiếu một trong hai mốc hoặc không xác minh được bằng chứng, giữ việc đối soát, không sửa giờ để tránh nhãn muộn. Đây là lựa chọn của bộ dữ liệu, không phải quy tắc thời hạn chung cho cơ sở y tế.

### 8.5. Vì sao chọn thiết kế này

1. **Định danh theo chủ thể, không theo hộp nhận:** giữ đủ nguồn phân phối để kiểm toán nhưng không làm năm dòng thành năm nghĩa vụ. Hai chủ thể chung hộp vẫn có trách nhiệm riêng theo chính sách.
2. **Tách quyền lịch sử khỏi quyền hiện tại:** giải thích được vì sao `DEMO-U03` vẫn thuộc phạm vi mà không được nhận nội dung mới. Quyền mất không làm biến mất trách nhiệm xử lý ngoại lệ.
3. **Tách nghĩa vụ, lần thử và ACK:** phản ánh đúng một lỗi và lần thử lại ở `DEMO-U04`, đồng thời ngăn chuyển thành công hoặc ACK lặp làm tăng sai tỷ lệ hoàn tất.
4. **Đóng bằng kết quả có căn cứ:** nhãn kết thúc có ngoại lệ bảo toàn sự thật rằng một bên chưa ACK; quyết định `DEMO-EX03` không được thay bằng xác nhận của quản trị viên.

Nhánh biên bổ sung: nếu sau khi đóng mới phát hiện một lần phân phối cũ cho chủ thể thứ năm, lưu nguồn chứng minh, mở lại hoặc lập đợt bổ sung theo chính sách và giao người đối soát. Báo cáo 3/4 chỉ là ảnh chụp phạm vi cũ, không tiếp tục dùng như khẳng định đủ toàn bộ bên nhận; giữ nguyên lịch sử quyết định đóng để truy vết.

## 9. Quy tắc kết thúc và báo cáo

Một đợt chỉ được kết thúc khi phạm vi đã được chứng minh, không có nghĩa vụ còn mở và mọi kết quả cuối có bằng chứng hợp lệ. Hai nhãn phải tách biệt:

- `CLOSED_ALL_ACKED`: mọi nghĩa vụ bắt buộc ACK đều có ACK hợp lệ, các nghĩa vụ không yêu cầu ACK có căn cứ riêng, không có ngoại lệ chưa giải quyết. Khi có nghĩa vụ `NOT_REQUIRED`, báo rõ số lượng, không nói tất cả các bên đã ACK.
- `CLOSED_WITH_APPROVED_EXCEPTIONS`: đã xử lý xong các nghĩa vụ theo quyết định được duyệt nhưng vẫn có bên không ACK. Báo số lượng và loại ngoại lệ, không đổi nhãn thành hoàn tất ACK.

Nếu phạm vi phân phối còn thiếu hoặc chưa giải quyết xung đột phiên bản, trạng thái vẫn mở dù tất cả các dòng hiện thấy đều đã ACK. Khi phát hiện bằng chứng mới sau đóng, mở lại hoặc tạo đợt bổ sung có liên kết theo chính sách; giữ nguyên quyết định đóng trước đó để giải thích diễn tiến.

Báo cáo nên tách: tổng bên thuộc phạm vi, số chưa rõ quyền, số chưa định tuyến, số lỗi, số đã chuyển giả lập, số ACK hợp lệ, số ACK muộn, số quá hạn đang mở, số ngoại lệ đã duyệt và số nghĩa vụ bị thay thế. Các chỉ số này có thể giao nhau; ví dụ ACK muộn là tập con của ACK hợp lệ, không cộng nó lần nữa vào tổng nghĩa vụ.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hậu quả nghiệp vụ | Cách xử lý |
|---|---|---|
| Dùng danh bạ hiện tại thay lịch sử phân phối | Bỏ sót bên từng nhận hoặc phát sinh bên nhận trái phạm vi | Lập phạm vi từ bằng chứng phân phối, giữ ngoại lệ chưa rõ |
| Lấy quyền cũ làm quyền gửi hiện tại | Chuyển thông tin sau khi quyền đã hết | Kiểm tra quyền lại trước từng lần định tuyến |
| Dùng số lần gửi làm số bên đã thông báo | Báo tỷ lệ cao giả do thử lại | Đếm chủ thể/nghĩa vụ, hiển thị lần thử riêng |
| Xem chuyển kỹ thuật thành công là ACK | Kết thúc khi chưa có xác nhận hợp lệ | Tách hai trục trạng thái và bằng chứng |
| Đổi người nhận mà sửa đè đích cũ | Không truy lại ai từng có thể tiếp nhận | Tạo thế hệ định tuyến mới và lưu phê duyệt |
| ACK không gắn phiên bản | ACK cũ bị dùng cho đính chính mới | Khóa ACK vào thông báo, chủ thể và phạm vi phiên bản |
| Nhờ quản trị viên ACK hàng loạt | Mất tính xác thực của xác nhận | Chỉ công nhận vai trò xác nhận có căn cứ |
| Đóng ngoại lệ rồi báo tất cả đã biết | Che khuất bên không nhận được đính chính | Báo kết quả xử lý và kết quả ACK tách biệt |
| Cho bên bảo hiểm nhận toàn bộ vì chịu viện phí | Mở rộng quyền không có căn cứ | Tách thông tin thanh toán khỏi quyền nhận kết quả |

## Bài thực hành

Các bài sau chỉ thao tác bằng bảng giấy hoặc dữ liệu mô phỏng; không có đích thật để gửi.

1. **Chốt phạm vi:** một đợt có sáu dòng phân phối bản cũ: `EX-D01`, `EX-D02` của bên A; `EX-D03` của B; `EX-D04`, `EX-D05` của C; `EX-D06` của D. A và C dùng cùng một hộp giả lập nhưng là hai chủ thể độc lập. Chính sách quy định mỗi chủ thể một nghĩa vụ và cùng phạm vi phiên bản. Hãy lập bảng nghĩa vụ, danh sách tham chiếu nguồn và số chủ thể; nêu vì sao không gộp A với C.
2. **Quyền thay đổi trước lần nhắc:** ở một ca độc lập, B từng nhận hợp lệ nhưng bị thu hồi quyền trước lần nhắc. Lần chuyển giả lập trước đó thành công, chưa có ACK và chưa tới hạn. Hãy ghi trạng thái cho lần chuyển cũ, tuyến nhắc mới, trục ACK, chủ sở hữu ngoại lệ và điều kiện được kết thúc. Có được dùng trạng thái “đã chuyển” để bỏ qua kiểm tra quyền lần nhắc không?
3. **ACK đến sai đợt đang hoạt động:** đợt `EX-AM12` cho `V1 → V2` chưa có ACK thì `V3` được phát hành trong đợt `EX-AM23`. Quyết định `EX-SUP12` đã thay thế nghĩa vụ cũ, sau đó ACK chỉ nêu `EX-AM12/V2` đến muộn. Hãy lập hai dòng xử lý riêng cho hai đợt, mô tả bản ghi nhận ACK, lịch sử thay thế phải giữ và bằng chứng còn thiếu để công nhận ACK cho `V3`.
4. **Thiết kế báo cáo và điều kiện chặn:** một đợt độc lập `EX-AM40/V4` có năm chủ thể đã được chứng minh phạm vi và cùng yêu cầu ACK. N01 chuyển thành công một lần, ACK hợp lệ đúng hạn; N02 lỗi một lần rồi chuyển thành công, ACK hợp lệ muộn; N03 không có tuyến hợp lệ và đã được duyệt đóng ngoại lệ, không thử chuyển; N04 chuyển thành công một lần nhưng ACK đang quá hạn; N05 bị giữ quyền, chưa thử chuyển và chưa tới hạn ACK. Không có lần thử hay sự kiện khác. Lập báo cáo tách số nghĩa vụ, lần thử, chuyển thành công, ACK, ACK muộn, ngoại lệ và nghĩa vụ mở; tính tỷ lệ ACK; chọn nhãn mở/đóng và viết hai tiêu chí Given–When–Then chặn đóng sai. Không cộng dữ liệu bài này với mục 8 hoặc các bài khác.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bốn nghĩa vụ:** A giữ `EX-D01`, `EX-D02`; B giữ `EX-D03`; C giữ `EX-D04`, `EX-D05`; D giữ `EX-D06`. Giữ đủ sáu tham chiếu vì đó là bằng chứng phạm vi; A và C không được gộp chỉ vì chung đích. Khóa chống lặp dựa vào đợt, chủ thể và phạm vi ACK, không dựa vào nhãn hộp.
2. **Lịch sử và tuyến mới khác nhau:** giữ lần chuyển cũ là `MOCK_DELIVERED`; tuyến nhắc mới là `HELD`, chưa tạo lần thử mới; trục ACK vẫn `AWAITING` vì chưa tới hạn và chưa có ACK. Giao người quản lý quyền rà soát, điều phối theo dõi chủ sở hữu và hạn xử lý. Chỉ kết thúc sau ACK hợp lệ trong quyền được xác minh hoặc quyết định ngoại lệ phù hợp chính sách. Thành công cũ không miễn kiểm tra quyền mới và không cho phép chuyển cả nhãn đính chính khi quyền đã mất.
3. **Hai dòng không thay thế lẫn nhau:** `EX-AM12/V2` giữ quyết định `EX-SUP12` và trạng thái nghĩa vụ `SUPERSEDED`; thêm sự kiện ACK muộn có tham chiếu đúng nghĩa vụ cũ, vai trò, bằng chứng, `acted_at` và `recorded_at`. `EX-AM23/V3` vẫn chờ ACK theo trạng thái hiện tại, không tăng số ACK. Chưa có bằng chứng chủ thể có thẩm quyền xác nhận phạm vi `V3`; chỉ được công nhận ACK bao phủ nhiều phiên bản khi chính sách cho phép và bằng chứng nêu rõ tập phiên bản. Đến muộn không tự mở rộng phạm vi ACK.
4. **Báo cáo đợt vẫn mở:** có 5 nghĩa vụ, 4 lần thử (N01: 1; N02: 2; N04: 1), 3 lần chuyển giả lập thành công, 2 ACK hợp lệ trong đó 1 muộn, 1 ngoại lệ đã duyệt và 2 nghĩa vụ mở (N04 quá hạn, N05 giữ quyền). Tỷ lệ ACK toàn phạm vi là `2/5 = 40%`; đối soát `5 = 2 ACK + 1 ngoại lệ + 2 mở`. Không cộng ACK muộn như nghĩa vụ thứ sáu. Hai tiêu chí: **Given** N04 có `MOCK_DELIVERED` nhưng chưa ACK và N05 đang `HELD`, **When** yêu cầu đóng đợt, **Then** từ chối vì còn hai nghĩa vụ mở; **Given** N03 đã đóng ngoại lệ không ACK, **When** xuất tỷ lệ ACK, **Then** tử số vẫn bằng 2 và báo riêng một ngoại lệ, không ghi tất cả đã xác nhận. Đây là báo cáo mô phỏng, không chứng minh thông báo thật đã được chuyển.

</details>

## Câu hỏi tự kiểm tra

1. Nhật ký truy cập hồ sơ có tự động thay thế được lịch sử phân phối bản cũ để chốt phạm vi không? Vì sao?
2. ACK tiếp nhận có chứng minh bên nhận đồng ý với tính đúng đắn của nội dung hoặc đã thực hiện hành động chuyên môn không?
3. Vì sao chỉ lưu `recorded_at` mà không lưu `acted_at` có thể làm khó đối soát ACK?
4. Khi nào một ACK ở hộp dùng chung được tính cho cấp tổ chức, và vì sao không suy ra mọi cá nhân đã xác nhận?
5. Nếu tất cả nghĩa vụ đang nhìn thấy đều có ACK nhưng phạm vi vẫn `RECIPIENT_SCOPE_INCOMPLETE`, có được đóng đợt không?
6. Vì sao nhân sự viện phí không được tự thêm bên chi trả vào danh sách nhận đính chính kết quả khi xử lý hoàn tiền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không tự động.** Truy cập và phân phối là hai loại bằng chứng khác nhau, với ngữ cảnh và chủ thể có thể khác nhau. Nhật ký truy cập có thể giúp phát hiện thiếu sót để đối soát nhưng không tự tạo quyền phân phối mới.
2. **Không.** ACK chỉ chứng minh tiếp nhận đúng đính chính theo vai trò và phạm vi được xác minh. Suy diễn thành chấp thuận nội dung hoặc hành động chuyên môn làm sai bản chất bằng chứng.
3. `recorded_at` cho biết lúc hệ thống ghi nhận, còn `acted_at` cho biết lúc chủ thể thực hiện. Thiếu một mốc khiến khó giải thích sự chậm ghi nhận hoặc thứ tự sự kiện; quy tắc đánh giá muộn phải theo chính sách đã chốt, không sửa giờ lịch sử.
4. Chỉ khi chính sách yêu cầu ACK cấp tổ chức và người thực hiện có thẩm quyền đại diện đúng phạm vi. Nhãn hộp không chứng minh quyền đại diện hay xác nhận của từng cá nhân; phải lưu căn cứ vai trò và bằng chứng ACK.
5. **Không.** ACK của tập đang thấy chưa chứng minh không còn bên nhận bị bỏ sót. Cần giao đối soát phạm vi, bổ sung bằng chứng hoặc kết quả xử lý theo chính sách trước khi kết luận đợt đã đủ điều kiện kết thúc.
6. Trách nhiệm tài chính không tự cấp quyền nhận kết quả. Sổ hoàn tiền theo dõi đúng bên và số tiền riêng; thông báo đính chính phải có căn cứ phân phối, quyền hiện tại và dữ liệu tối thiểu, tránh lộ thông tin ngoài mục đích thanh toán.

</details>

## Checklist nghiệm thu

- [ ] Đợt có mã kết quả logic, bản cũ, bản thay thế và tham chiếu phát hành đã duyệt; không định tuyến bản nháp hoặc phiên bản xung đột.
- [ ] Mỗi nghĩa vụ truy được về bằng chứng phân phối; đã chứng minh phạm vi đầy đủ và giữ mọi tham chiếu phân phối lặp.
- [ ] Chủ thể được đếm độc lập với hộp nhận; khóa chống lặp bao gồm đợt, chủ thể và phạm vi ACK.
- [ ] Mọi lần định tuyến hoặc nhắc đều có kiểm tra quyền mới; quyền mất dẫn tới giữ xử lý, không chuyển cả nhãn đính chính.
- [ ] Đổi đích có thế hệ và quyết định ánh xạ riêng, không sửa đè lịch sử hoặc tạo thêm nghĩa vụ chỉ do đổi đầu mối.
- [ ] Trạng thái chuyển, lần thử, ACK và kết quả nghĩa vụ được đối soát riêng; chuyển thành công chưa đủ để hoàn tất ACK.
- [ ] Mỗi ACK hợp lệ có đúng bên, vai trò/ủy quyền, đợt, phạm vi phiên bản, bằng chứng và hai mốc thời gian; ACK lặp không tăng số đếm.
- [ ] Lỗi, quá hạn, ACK muộn và quyết định thay thế còn nguyên lịch sử; ACK cũ không bị chuyển sang đợt mới.
- [ ] Mỗi ngoại lệ có chủ sở hữu và căn cứ kết thúc; đợt chưa đóng nếu còn nghĩa vụ mở hoặc phạm vi thiếu; tỷ lệ ACK báo riêng ngoại lệ.
- [ ] Gộp hồ sơ có phê duyệt, hủy lịch hoặc hoàn viện phí không xóa phân phối, phiên bản hay ACK; khoản 600.000 đồng minh họa vẫn tách đúng hai bên 200.000 và 400.000 đồng.
- [ ] Thực hành chỉ có mã giả lập, đích `MOCK_BOX_*` và nội dung kết quả không hiển thị; không có dữ liệu thật, đường dẫn kết quả, liên hệ hay thao tác thông báo thật.

## Ghi nhớ

Mục tiêu cuối cùng là một chuỗi bằng chứng trung thực: **phiên bản cũ đã được phân phối → bản thay thế đã được phê duyệt → từng bên được xem xét quyền → định tuyến được ghi nhận → ACK hoặc ngoại lệ có căn cứ → đối soát trước khi kết thúc**. Không có mắt xích nào được thay bằng suy đoán rằng “chắc họ đã biết”.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả FHIR R4 để tra cứu ranh giới dữ liệu, không phải hướng dẫn triển khai thông báo thật. Các nhãn `MOCK_DELIVERED`, `ACK_RECORDED` và trạng thái kết thúc viết HOA trong bài là mô hình nghiệp vụ học tập, không phải bộ mã chuẩn FHIR; chính sách ACK và hạn bốn giờ cũng là giả định riêng của bài.

1. [HL7 FHIR R4 — CommunicationRequest](https://hl7.org/fhir/R4/communicationrequest.html): tra cứu bản ghi yêu cầu truyền thông tin và quan hệ với Communication; dùng để phân biệt nghĩa vụ/yêu cầu với sự kiện đã xảy ra ở mục 3–6.
2. [HL7 FHIR R4 — Communication](https://hl7.org/fhir/R4/communication.html): tra cứu bản ghi trao đổi thông tin, chủ thể nhận, trạng thái và quan hệ phản hồi; không diễn giải trạng thái truyền thông thành ACK nghiệp vụ hợp lệ nếu thiếu kiểm chứng phạm vi.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu nhật ký sự kiện, tác nhân, quyết định quyền và tính toàn vẹn nhật ký; hỗ trợ thiết kế giữ lỗi, lần thử và quyền hiện tại ở mục 4–7.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu nguồn gốc thay đổi, tác nhân và tham chiếu đích có phiên bản; dùng khi bảo toàn quan hệ bản cũ/bản thay thế và bằng chứng của quyết định ở mục 5, 7–9.

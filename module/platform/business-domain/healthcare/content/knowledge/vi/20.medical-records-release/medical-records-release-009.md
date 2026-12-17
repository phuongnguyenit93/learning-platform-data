# Ghi nhận từ chối hoặc thu hồi yêu cầu cung cấp hồ sơ

> **Trọng tâm bài học:** Ghi nhận từ chối hoặc rút yêu cầu phải chỉ ra được phạm vi từng mục, người quyết định và bằng chứng dừng ở cổng phát hành. **Nguyên tắc cốt lõi:** Phần đã giao giữ nguyên lịch sử; chặn truy cập còn kiểm soát được không có nghĩa đã thu hồi bản sao bên ngoài, và kết thúc phạm vi cung cấp không đồng nghĩa đã hoàn tiền.

## Mục tiêu học tập

- Phân biệt quyết định từ chối, yêu cầu rút, việc thay đổi căn cứ chia sẻ và việc xử lý sau khi tài liệu đã được giao.
- Mô tả trạng thái theo từng phần tài liệu, tránh ghi “đã thu hồi” cho dữ liệu người nhận đã tải về.
- Thiết kế bản ghi quyết định, cơ chế chặn phát hành, thông báo và đối soát phí có thể kiểm chứng bằng dữ liệu giả lập.
- Chỉ ra bằng chứng cần có để xác nhận một yêu cầu đã kết thúc đúng phạm vi.
- Tính khoản giữ lại, nghĩa vụ hoàn phí cung cấp và kiểm chứng việc tách biệt với viện phí của từng bên chi trả.

## 1. Phạm vi và cách đọc bài

Trong nghiệp vụ cung cấp hồ sơ, một yêu cầu không kết thúc bằng việc gửi tài liệu trong mọi trường hợp. Cơ sở có thể quyết định **không cung cấp một phần hoặc toàn bộ phạm vi được yêu cầu**; người yêu cầu có thể **rút yêu cầu chưa hoàn tất**; căn cứ cho phép chia sẻ cũng có thể thay đổi trong khi nhân viên đang chuẩn bị gói tài liệu. Hệ thống cần ghi rõ ai quyết định, điều gì bị dừng, phần nào đã được cung cấp và hành động nào còn phải xử lý.

Bài học tập trung vào phân tích vận hành tại cơ sở y tế, từ tiếp nhận yêu cầu đến kiểm soát phát hành, thông báo hành chính, đối soát phí và lưu dấu vết. Không trình bày lại phương pháp BA tổng quát, không xác định quyền pháp lý được tiếp cận hồ sơ, không hướng dẫn chẩn đoán hay điều trị.

> **Quy ước của bài:** toàn bộ mã, thời điểm, số tiền, vai trò và quy trình dưới đây là dữ liệu giả lập. Các điều kiện từ chối, thẩm quyền duyệt, thời hạn và quy tắc hoàn phí là **giả định chính sách nội bộ để thiết kế và kiểm thử**, không phải yêu cầu pháp luật. Khi triển khai thật phải được đơn vị có thẩm quyền xác nhận. Không dùng hồ sơ thật, không liên hệ người nhận thật và không thực hiện thao tác phát hành thật trong bài tập.

## 2. Đừng nhập nhằng các đối tượng nghiệp vụ

### 2.1. Đối tượng nguồn và đối tượng cung cấp

| Đối tượng | Vai trò trong bài | Từ chối hoặc rút yêu cầu tác động thế nào? |
|---|---|---|
| Hồ sơ người bệnh | Định danh và liên kết dữ liệu của một người bệnh | Không bị xóa chỉ vì một yêu cầu cung cấp bị rút |
| Lịch hẹn | Kế hoạch đến cơ sở trong tương lai hoặc đã hủy | Hủy lịch hẹn không tự hủy yêu cầu cung cấp tài liệu của lượt trước |
| Lượt khám/lượt dịch vụ | Đơn vị hoạt động đã diễn ra tại cơ sở | Không tự đổi trạng thái khi bộ phận hồ sơ ngừng cung cấp bản sao |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ gắn với lượt | Không bị hủy bởi quyết định từ chối cung cấp hồ sơ |
| Kết quả | Đối tượng có phiên bản, trạng thái phát hành và lịch sử điều chỉnh riêng | Phải nhận diện đúng phiên bản; rút yêu cầu không phải sửa hay hủy kết quả |
| Yêu cầu cung cấp hồ sơ | Đề nghị của một chủ thể về phạm vi tài liệu, mục đích, người nhận và kênh giao | Là đối tượng chính bị từ chối hoặc rút trong bài |
| Gói cung cấp | Tập bản sao được chuẩn bị cho một lần giao cụ thể | Có thể bị chặn, vô hiệu hóa quyền truy cập còn hiệu lực hoặc ghi nhận đã giao |
| Chứng từ phí cung cấp | Theo dõi tiền dịch vụ sao chụp/xử lý theo chính sách giả lập | Đối soát riêng, không tự thay đổi công nợ khám chữa bệnh |

Một yêu cầu có thể gồm nhiều nhóm tài liệu và được giao thành nhiều lần. Vì vậy `request_id` không đủ để diễn tả đầy đủ kết quả: cần biết `item_id`, `package_id`, phiên bản tài liệu nguồn và sự kiện giao tương ứng.

### 2.2. Bốn hành vi khác nhau

| Hành vi | Chủ thể khởi phát | Đối tượng bị tác động | Kết luận được phép ghi |
|---|---|---|---|
| Từ chối cung cấp | Người có thẩm quyền của cơ sở theo chính sách giả lập | Toàn bộ hoặc một phần phạm vi yêu cầu | “Đã từ chối phạm vi X theo quyết định Y” |
| Người yêu cầu rút yêu cầu | Người yêu cầu hoặc đại diện đã được xác minh | Phần công việc chưa hoàn tất của yêu cầu | “Đã dừng xử lý phần chưa giao”; không nói đã lấy lại bản đã nhận |
| Rút/thay đổi căn cứ cho phép chia sẻ | Chủ thể có thẩm quyền đối với căn cứ đó | Căn cứ và các yêu cầu đang phụ thuộc vào nó | “Cần đánh giá lại điều kiện phát hành”; không mặc định mọi hồ sơ đều bị xóa |
| Ngừng quyền truy cập sau phát hành | Vai trò được phép vận hành kênh giao | Liên kết, phiên truy cập hoặc quyền truy cập do cơ sở còn kiểm soát | “Đã vô hiệu hóa truy cập trên kênh X”; không cam kết xóa bản sao ở ngoài kênh |

Trong bài, **thu hồi yêu cầu** được hiểu là rút yêu cầu hành chính, không phải bảo đảm thu hồi mọi bản sao đã giao. Nên hiển thị “Rút yêu cầu” trong giao diện để giảm nhầm lẫn. Nếu nghiệp vụ dùng từ “thu hồi”, mô tả và kết quả xử lý vẫn phải ghi rõ giới hạn này.

## 3. Giả định chính sách để có một bài toán xác định

Cơ sở giả lập `CS-G01` áp dụng các giả định sau, chỉ trong bài học:

1. Người yêu cầu hoặc đại diện cần được xác minh trước khi chấp nhận thay đổi yêu cầu. Bằng chứng xác minh được tham chiếu bằng mã; không sao chép giấy tờ định danh vào mọi nhật ký.
2. Nhân viên tiếp nhận được ghi đề nghị rút và đặt yêu cầu vào trạng thái tạm chặn phát hành. Quyết định từ chối và chốt kết quả dừng do cán bộ hồ sơ được phân quyền thực hiện.
3. Một yêu cầu có thể được chấp nhận một phần. Phạm vi bị từ chối phải chỉ rõ từng mục; phạm vi còn lại không được hiểu là đã được duyệt tự động.
4. Đề nghị rút hợp lệ trước khi giao làm dừng phần chưa giao. Nếu đã giao một phần, chỉ phần chưa giao có thể được dừng; phần đã giao giữ nguyên lịch sử.
5. Trước mỗi lần giao, hệ thống kiểm tra lại trạng thái yêu cầu, căn cứ chia sẻ còn phù hợp, người nhận, phạm vi và phiên bản gói. Kết quả kiểm tra cũ không thay thế kiểm tra tại cổng phát hành.
6. Yêu cầu thiếu thông tin được đưa về bổ sung theo luồng riêng, không lập tức ghi là “bị từ chối”. Lỗi kỹ thuật khi tạo gói cũng không phải một lý do từ chối nghiệp vụ.
7. Một mốc xử lý nội bộ giả lập là phản hồi bước tiếp theo trong hai ngày làm việc. Đây không phải thời hạn pháp định và không dùng để suy ra quyền được cung cấp.
8. Yêu cầu đã kết thúc không được mở lại bằng cách xóa quyết định. Nếu người yêu cầu nộp thông tin mới, tạo lần xem xét hoặc yêu cầu mới có liên kết với bản cũ theo chính sách đã duyệt.

Hai câu hỏi phải trả lời độc lập là **“còn được phép giao không?”** và **“tiền phải xử lý thế nào?”**. Đang chờ hoàn tiền không cho phép tiếp tục giao tài liệu; ngừng giao cũng không chứng minh đã hoàn tiền.

## 4. Trạng thái: phải biết dừng ở đâu

### 4.1. Trạng thái mức yêu cầu

| Mã dùng trong bài | Ý nghĩa | Không được suy diễn |
|---|---|---|
| `RECEIVED` | Đã nhận yêu cầu, chưa xong kiểm tra | Đã chấp thuận cung cấp |
| `NEEDS_INFO` | Chờ bổ sung thông tin để xem xét | Đã có quyết định từ chối cuối cùng |
| `IN_REVIEW` | Đang đánh giá phạm vi và điều kiện cung cấp | Mọi mục trong yêu cầu đều hợp lệ |
| `APPROVED_FOR_PREPARATION` | Được chuẩn bị gói theo phạm vi đã duyệt | Đã có thể giao mà không kiểm tra lại |
| `PREPARING` | Đang thu thập bản sao theo phiên bản cụ thể | Người nhận đã có tài liệu |
| `STOP_PENDING` | Có đề nghị dừng, đang khóa phát hành và xác nhận kết quả | Đã dừng thành công mọi tác vụ |
| `CLOSED_REFUSED` | Phạm vi yêu cầu đã được quyết định từ chối toàn bộ | Hồ sơ nguồn đã bị xóa |
| `CLOSED_WITHDRAWN` | Yêu cầu rút đã xử lý xong, không có mục nào đã giao | Bản sao ngoài kênh đã được thu hồi |
| `CLOSED_MIXED` | Đã kết thúc với nhiều kết quả, ví dụ một phần đã giao, phần còn lại rút | Tất cả đều được giao hoặc tất cả đều bị rút |
| `CLOSED_FULFILLED` | Tất cả mục yêu cầu đã giao, không còn mục bị từ chối hoặc rút | Không còn nghĩa vụ đối soát phí hay xử lý sai lệch |

Để tránh tạo quá nhiều trạng thái tổng hợp, lưu thêm kết quả của từng mục: `PENDING_REVIEW`, `APPROVED`, `REFUSED`, `WITHDRAWN`, `DELIVERED`. Trạng thái gói như `READY`, `BLOCKED`, `DELIVERED` và trạng thái phí là các trục riêng. Mã ở đây là mô hình học tập, không phải mã bắt buộc của một chuẩn liên thông. Trong bộ quy tắc giả lập này, chỉ tính trạng thái kết thúc khi mọi mục đã có kết quả cuối: tất cả từ chối là `CLOSED_REFUSED`, tất cả rút là `CLOSED_WITHDRAWN`, tất cả đã giao là `CLOSED_FULFILLED`; các tổ hợp kết quả cuối khác là `CLOSED_MIXED`. Còn mục `APPROVED` chưa giao hoặc kết quả giao chưa rõ thì chưa chốt trạng thái kết thúc.

### 4.2. Luồng từ tiếp nhận quyết định đến kết thúc

```mermaid
flowchart TD
    A["Nhận đề nghị rút hoặc phát hiện căn cứ từ chối"] --> B["Xác minh chủ thể, phạm vi và phiên bản yêu cầu"]
    B --> C{"Đủ thông tin để xử lý?"}
    C -- Chưa --> D["Chờ bổ sung; áp dụng chặn tạm theo chính sách"]
    D --> B
    C -- Đủ --> E["Đặt chặn phát hành phần liên quan"]
    E --> F["Đối chiếu gói đã chuẩn bị và bằng chứng giao"]
    F --> G{"Kết quả giao đã xác định?"}
    G -- Chưa --> M["Giữ chặn lần giao mới; mở tác vụ đối chiếu có người phụ trách"]
    M --> F
    G -- Rồi --> N{"Có phần đã giao?"}
    N -- Không --> H["Dừng tác vụ chưa giao; chốt quyết định theo thẩm quyền"]
    N -- Có --> I["Giữ lịch sử phần đã giao; dừng phần còn lại"]
    H --> J["Đối soát phí và soạn thông báo hành chính"]
    I --> J
    J --> K["Kiểm tra bằng chứng dừng, thông báo và việc còn mở"]
    K --> L["Kết thúc phạm vi cung cấp; theo dõi riêng việc tài chính còn mở"]
```

“Chặn phát hành” cần là trạng thái được hệ thống giao kiểm tra, không chỉ là một ghi chú tự do trên màn hình nhân viên. Khi việc xác minh chưa xong, cơ sở giả lập ưu tiên tạm chặn thao tác chia sẻ nhạy cảm trong phạm vi có tranh chấp; người được phân quyền sẽ quyết định duy trì hoặc gỡ chặn. Không dùng thao tác chặn này để thay đổi trạng thái khám hoặc chỉ định nguồn.

## 5. Phân tích luồng từ chối cung cấp

### Bước 1: Xác định đây là từ chối hay chỉ cần bổ sung

Ví dụ người gửi chưa cung cấp đủ thông tin về phạm vi ngày tháng. Nếu có thể hỏi bổ sung theo chính sách thì dùng `NEEDS_INFO`, ghi rõ mục còn thiếu và đầu việc tiếp theo. Không dùng một mã từ chối chung để giảm số lượng yêu cầu đang mở.

Ví dụ khác: người nhận được đề nghị khác với người nhận nằm trong căn cứ đã được duyệt. Đây là sai lệch cần xem xét; không tự sửa căn cứ, không tự mở rộng phạm vi cho tiện. Tùy chính sách đã phê duyệt, yêu cầu có thể được yêu cầu điều chỉnh hoặc chuyển người có thẩm quyền quyết định từ chối phần vượt phạm vi.

### Bước 2: Ghi căn cứ áp dụng cho đúng phiên bản

Quyết định cần gắn với:

- Phiên bản yêu cầu: người nhận, mục đích, loại tài liệu và khoảng thời gian đã được xem xét.
- Phạm vi từ chối: một mục, một nhóm hay toàn bộ; không chỉ ghi “không đạt”.
- Mã lý do nội bộ và diễn giải phù hợp để gửi ra ngoài.
- Phiên bản chính sách nội bộ, người lập, người duyệt và thời điểm quyết định có hiệu lực.
- Tham chiếu bằng chứng cần thiết cho người có quyền xem, không nhúng toàn văn hồ sơ vào quyết định hành chính.

Danh mục lý do giả lập có thể gồm `RECIPIENT_OUT_OF_SCOPE`, `AUTHORITY_NOT_CONFIRMED_AFTER_REVIEW` hoặc `REQUEST_SCOPE_NOT_SUPPORTED`. Cơ sở thật phải kiểm tra từng mã có phù hợp với chính sách và nghĩa vụ của mình hay không. Không biến ví dụ thành danh sách căn cứ từ chối theo pháp luật.

### Bước 3: Chặn phần đã bị quyết định từ chối

Nếu tác vụ tạo gói đã chạy, ghi rõ gói nào bị chặn. Nếu gói chứa cả phần được duyệt và bị từ chối, không gửi nguyên gói rồi giải thích trong email. Tạo một phiên bản gói mới chỉ chứa phần được phép và giữ quan hệ với gói cũ đã bị chặn.

### Bước 4: Thông báo hành chính có thể hiểu được

Thông báo cần có mã yêu cầu, phạm vi bị từ chối, lý do diễn đạt phù hợp, thời điểm quyết định và cách yêu cầu xem xét lại theo quy trình giả lập. Không tiết lộ thêm rằng tồn tại một tài liệu nhạy cảm chỉ để giải thích vì sao không gửi nó. Phần lý do nội bộ có thể cần mức truy cập chặt hơn phần giải thích cho người yêu cầu.

Một mẫu ngắn, **chỉ để kiểm thử, không gửi thật**:

> Yêu cầu giả lập YC-0901: cơ sở chưa cung cấp mục TL-B trong phạm vi đã nộp vì người nhận đề nghị chưa khớp phạm vi đã được xác nhận. Các mục khác tiếp tục được xem xét riêng. Bạn có thể bổ sung hoặc đề nghị xem xét lại qua kênh nội bộ mô phỏng. Thông báo này không làm thay đổi hồ sơ nguồn.

Không ghi “đã thông báo” chỉ vì thông báo đã được tạo. Theo dõi riêng `notice_created`, `notice_sent`, `notice_delivery_confirmed` hoặc `notice_delivery_failed` bằng bằng chứng phù hợp với kênh giả lập.

## 6. Phân tích luồng rút yêu cầu

### 6.1. Xác minh ai đang rút điều gì

Thông tin tối thiểu là mã yêu cầu, chủ thể gửi đề nghị, phạm vi muốn rút và tham chiếu xác minh. Không bắt buộc người yêu cầu cung cấp một lý do riêng tư chi tiết nếu chính sách không cần; có thể ghi `reason_not_provided` thay vì tự suy đoán.

Nếu đại diện gửi đề nghị, kiểm tra thẩm quyền đối với chính yêu cầu đó tại thời điểm xử lý. Một tài khoản có thể gửi yêu cầu không đồng nghĩa nó được quyền rút mọi yêu cầu gắn với cùng người bệnh. Khi có mâu thuẫn giữa các chủ thể, giữ chặn có kiểm soát và chuyển người có thẩm quyền; nhân viên không tự chọn bên bằng cách ghi đè lịch sử.

### 6.2. Dừng công việc còn kiểm soát được

Ngay sau khi chấp nhận đề nghị rút hợp lệ trong tình huống giả lập:

1. Ghi sự kiện nhận đề nghị và đặt chặn phát hành trên phạm vi liên quan.
2. Thông báo cho hàng đợi xử lý nội bộ và yêu cầu dừng tác vụ chưa hoàn tất.
3. Xác định tác vụ đang tạo gói, gói chờ giao, liên kết truy cập và lần giao đã hoàn tất.
4. Chặn gói chưa giao; vô hiệu hóa quyền truy cập còn do hệ thống quản lý nếu thuộc phạm vi và chính sách cho phép.
5. Thu bằng chứng tác vụ đã dừng hoặc gói đã bị chặn, không chỉ bằng chứng đã gửi lệnh dừng.
6. Đánh dấu kết quả từng mục; phần đã giao giữ `DELIVERED`.
7. Đối soát phí, tạo thông báo kết quả có giới hạn rõ ràng và đóng các đầu việc cần đóng.

Không xóa yêu cầu để biểu diễn “đã rút”. Xóa sẽ làm mất khả năng trả lời vì sao có phí, gói nào từng được tạo và liệu đã có lần giao nào xảy ra.

### 6.3. Đã giao rồi thì ghi gì?

Nếu có chứng cứ đã giao một mục, kết luận phải tách ra:

- Mục TL-A: đã giao qua lần giao DG-01, giữ lịch sử và dấu thời gian.
- Mục TL-B: chưa giao, đã chặn và rút khỏi yêu cầu.
- Liên kết LK-01: đã bị vô hiệu hóa lúc được xác nhận; việc này không chứng minh người nhận chưa lưu bản sao trước đó.
- Phí: xử lý theo phần việc thực tế và chính sách giả lập, không tính bằng trạng thái tổng hợp duy nhất.

Nếu không rõ bên nhận đã tải về hay chưa, ghi `delivery_outcome_unknown` và mở đầu việc đối chiếu. Không “chốt chưa giao” chỉ vì màn hình chưa nhận phản hồi. Trường hợp có dấu hiệu giao sai phạm vi phải đi luồng xử lý sai lệch của cơ sở, không che bằng một quyết định rút yêu cầu.

## 7. Mô hình bản ghi phục vụ vận hành và kiểm thử

### 7.1. Các nhóm dữ liệu cần tách

| Nhóm | Trường minh họa | Điểm kiểm soát |
|---|---|---|
| Định danh yêu cầu | `request_id`, `request_version`, `subject_ref` | Dùng tham chiếu người bệnh đã được xác minh, không nhúng thông tin định danh dư thừa |
| Phạm vi | `item_id`, `document_ref`, `document_version`, `requested_recipient_ref` | Biết chính xác bản nào được xét và bản nào đã giao |
| Đề nghị dừng | `stop_request_id`, `initiator_ref`, `verification_ref`, `received_at`, `requested_scope` | Phân biệt người gửi đề nghị với người duyệt |
| Quyết định | `decision_id`, `decision_type`, `reason_code`, `policy_version`, `approved_by`, `effective_at` | Không sửa mất quyết định cũ; điều chỉnh bằng phiên bản hoặc sự kiện mới |
| Thực thi dừng | `package_id`, `dispatch_blocked_at`, `job_stop_ack`, `access_disable_ack` | Lệnh đã gửi và kết quả đã xác nhận là hai bằng chứng khác nhau |
| Giao nhận | `dispatch_id`, `item_outcome`, `delivery_receipt_ref`, `delivered_at` | Không suy ra việc đã giao chỉ từ thao tác nhấn gửi |
| Thông báo | `notice_id`, `template_version`, `recipient_ref`, `notice_outcome` | Nội dung gửi ra ngoài không nhất thiết chứa toàn bộ lý do nội bộ |
| Phí | `fee_account_ref`, `charged`, `retained`, `refundable`, `refund_status` | Có chứng từ, đơn vị tiền và đối soát tổng |
| Lưu dấu vết | `event_id`, `actor_ref`, `action`, `object_ref`, `old_state`, `new_state`, `recorded_at` | Hạn chế sửa/xóa, phân quyền xem và theo dõi việc truy cập nhật ký |

Thời điểm tiếp nhận, quyết định và xác nhận dừng nên ghi cả múi giờ. Nếu một bản ghi sự kiện được nhập muộn, giữ `occurred_at` và `recorded_at` riêng để không làm sai thứ tự diễn biến nghiệp vụ.

### 7.2. Ví dụ bản ghi rút một phần

Đây là cấu trúc minh họa nội bộ, không phải payload của một hệ thống thật hay tiêu chuẩn bắt buộc:

```json
{
  "request_id": "YC-0902",
  "request_version": 3,
  "decision_id": "QD-0902-01",
  "decision_type": "WITHDRAW_REMAINING_SCOPE",
  "initiator_ref": "NGUOI-YEU-CAU-GIA-02",
  "verification_ref": "XM-GIA-021",
  "policy_version": "CS-G01-v1",
  "dispatch_blocked_at": "2030-06-03T10:03:00+07:00",
  "effective_at": "2030-06-03T10:08:00+07:00",
  "items": [
    {
      "item_id": "TL-A",
      "document_ref": "KQ-GIA-A",
      "document_version": "v1",
      "outcome": "DELIVERED",
      "dispatch_ref": "DG-0902-01"
    },
    {
      "item_id": "TL-B",
      "document_ref": "KQ-GIA-B",
      "document_version": "v2",
      "outcome": "WITHDRAWN",
      "blocked_package_ref": "GOI-0902-02"
    }
  ],
  "request_outcome": "CLOSED_MIXED",
  "external_copy_recovery_claimed": false,
  "fee_account_ref": "PHI-GIA-0902"
}
```

Ở ví dụ này, chặn có hiệu lực tại cổng phát hành lúc 10:03; quyết định chốt kết quả có hiệu lực lúc 10:08 sau khi nhận xác nhận dừng lúc 10:04. Hai mốc thuộc hai sự kiện khác nhau, không ghi lùi thời điểm phê duyệt quyết định.

Không đặt `all_documents_recalled=true` vì quyết định này không chứng minh được điều đó. Tên biến và nội dung hiển thị đều phải phản ánh giới hạn năng lực vận hành.

## 8. Sản phẩm mẫu: dừng phần còn lại sau một lần giao

### 8.1. Dữ kiện giả lập

Yêu cầu `YC-0902` của chủ thể giả `NGUOI-YEU-CAU-GIA-02` đề nghị hai mục TL-A và TL-B của hồ sơ `HS-GIA-20`. Hai mục liên kết đến hai đối tượng kết quả khác nhau. TL-B đã có phiên bản v2 sau một lần điều chỉnh nguồn; việc cung cấp phải giữ dấu vết v1 → v2, không sửa đè v1 để che lịch sử.

| Thời điểm giả lập ngày 03/06/2030, UTC+07:00 | Sự kiện | Bằng chứng |
|---|---|---|
| 09:00 | Nhận yêu cầu gồm TL-A v1 và TL-B v2 | YC-0902 phiên bản 3 |
| 09:20 | Phạm vi được duyệt chuẩn bị theo chính sách giả lập | PheDuyet-GIA-02 |
| 09:45 | TL-A được giao qua gói GOI-0902-01 | Biên nhận DG-0902-01 xác nhận giao |
| 10:00 | Người yêu cầu gửi đề nghị rút phần còn lại | Đề nghị RUT-0902-01 |
| 10:02 | Nhân viên hoàn tất xác minh chủ thể | XM-GIA-021 |
| 10:03 | Đặt chặn phát hành TL-B | Sự kiện CHAN-0902-01 |
| 10:04 | Tiến trình chuẩn bị xác nhận dừng gói GOI-0902-02 | ACK-DUNG-0902-02 |
| 10:08 | Cán bộ hồ sơ chốt kết quả từng mục | QD-0902-01 |
| 10:10 | Tạo thông báo kết quả và đầu việc hoàn phí | TB-GIA-0902; HT-GIA-0902 |

Bộ dữ liệu chỉ chứa mã và mô tả hành chính, không chứa nội dung y khoa của TL-A/TL-B. Người học không cần và không được bổ sung nội dung hồ sơ thật để giải tình huống.

### 8.2. Kết quả xử lý đúng

- TL-A giữ `DELIVERED`, tham chiếu DG-0902-01 và phiên bản đã giao v1.
- TL-B chuyển `WITHDRAWN` sau khi xác nhận gói đã bị chặn và tiến trình chuẩn bị dừng.
- Yêu cầu chuyển `CLOSED_MIXED`, không phải `CLOSED_WITHDRAWN` cho toàn bộ.
- Hồ sơ HS-GIA-20, lượt dịch vụ và kết quả nguồn không bị xóa hoặc đổi trạng thái nghiệp vụ chỉ vì yêu cầu rút.
- Thông báo nêu rõ phần đã giao, phần đã dừng và tình trạng phí. Không nói “đã thu hồi toàn bộ hồ sơ”.
- Đầu việc hoàn phí có thể vẫn mở sau khi phạm vi cung cấp đã được chốt; người phụ trách và mốc xử lý phải còn được theo dõi.

### 8.3. Phí cung cấp và phần các bên chịu

Giả định chính sách riêng của `YC-0902`: đã thu trước **150.000 VND** từ người yêu cầu; phí xử lý yêu cầu 30.000 VND được giữ lại khi công việc đã bắt đầu; mỗi mục đã giao tính 40.000 VND; mục chưa giao không thu. Không có phí phụ, thuế hoặc khoản bên thứ ba trong phép tính giả lập này.

| Thành phần | Số tiền |
|---|---:|
| Đã thu | 150.000 VND |
| Giữ lại cho xử lý và TL-A đã giao: 30.000 + 40.000 | 70.000 VND |
| Phải hoàn: 150.000 − 70.000 | 80.000 VND |
| Phần cơ sở bảo hiểm hoặc bên tài trợ chịu cho yêu cầu cung cấp này | 0 VND |

Đối soát trước hoàn: `150.000 = 70.000 giữ lại + 80.000 nghĩa vụ hoàn`. Sau khi có bằng chứng hoàn thành: `tiền vào ròng 70.000 = 150.000 thu − 80.000 hoàn`. Nếu hoàn tiền chưa xong, trạng thái là `REFUND_PENDING`, không ghi đã trả.

Đây là phí cung cấp bản sao giả lập, **không phải viện phí của lượt dịch vụ**. Nếu lượt nguồn có công nợ riêng của người bệnh hoặc bên chi trả khác, giữ nguyên phân bổ đó trừ khi có một nghiệp vụ điều chỉnh viện phí độc lập được duyệt. Rút yêu cầu cung cấp không tạo ra một khoản hoàn viện phí mặc nhiên, cũng không chuyển phần bảo hiểm chịu sang người bệnh.

### 8.4. Bộ đầu ra nghiệm thu đầu-cuối

Bộ đầu ra gồm bản ghi JSON tại mục 7.2, bảng kết quả mục 8.2, bảng phí mục 8.3 và các quy tắc kiểm thử sau. Đây là các sản phẩm thiết kế để đọc/kiểm tra, không kết nối hệ thống thật.

| Mã | Given – Dữ kiện | When – Sự kiện | Then – Kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | YC-0902 gồm TL-A v1 đã giao, TL-B v2 chưa giao; XM-GIA-021 hợp lệ | Chặn TL-B lúc 10:03, nhận ACK dừng lúc 10:04, cán bộ chốt lúc 10:08 | TL-A vẫn DELIVERED; TL-B WITHDRAWN; GOI-0902-02 BLOCKED; YC-0902 CLOSED_MIXED, tham chiếu đủ biên nhận và quyết định |
| AC-02 | Gói TL-B đã được tạo nhưng chặn được cổng phát hành chấp nhận trước | Tác vụ nền cũ hoặc nhân viên thử giao lại bằng phiên bản trước khi chặn | Không có lần giao mới được chấp nhận cho TL-B; phản hồi muộn không tự gỡ chặn; có sự kiện ghi nhận kết quả |
| AC-03 | Đã thu 150.000 VND, giữ lại 70.000 VND theo chính sách riêng; chưa có chứng từ hoàn | Tạo HT-GIA-0902 tại 10:10 | Có đúng một nghĩa vụ hoàn 80.000 VND, REFUND_PENDING, có người phụ trách; không ghi đã hoàn, không đổi công nợ lượt nguồn |
| AC-04 | RUT-0902-01 đã được xử lý và trả lại kết quả | Nhận lại cùng đề nghị với cùng phạm vi | Trả tham chiếu QD-0902-01 và HT-GIA-0902; không tạo khoản hoàn hoặc quyết định trùng |
| AC-05 | Kênh giao báo kết quả chưa xác định thay vì có biên nhận TL-A | Nhận đề nghị dừng phần liên quan | Không áp dụng ngay kết luận của AC-01; giữ chặn lần mới, đánh dấu delivery_outcome_unknown và giao đầu việc đối chiếu, chưa chốt kết quả chưa giao |

**Bốn điểm phân tích thiết kế:**

1. **Kết quả theo mục, không theo một nút hủy:** vì TL-A đã giao còn TL-B chưa giao, một trạng thái “đã rút tất cả” sẽ phủ nhận bằng chứng DG-0902-01. Trạng thái tổng hợp chỉ được tính từ các kết quả cuối đã xác minh.
2. **Chặn và xác nhận dừng tách khỏi phê duyệt:** CHAN-0902-01 ngăn lần giao mới; ACK-DUNG-0902-02 chứng minh tiến trình đã dừng; QD-0902-01 chốt kết quả. Tách ba bằng chứng tránh kết luận thành công chỉ từ một lệnh đã gửi.
3. **Sổ phí riêng với đầu việc còn mở:** CLOSED_MIXED mô tả phạm vi cung cấp, còn REFUND_PENDING mô tả nghĩa vụ 80.000 VND. Không dùng một cờ “hoàn tất” để che khoản chưa hoàn, không đổi phần viện phí của người bệnh/bảo hiểm.
4. **Giữ phiên bản và giới hạn quan sát:** TL-A v1 đã giao không đổi, TL-B v2 đã chuẩn bị vẫn truy được v1 → v2. Khi kênh chưa trả kết quả, nhánh đối chiếu giữ sự không chắc chắn thay vì đoán tài liệu chưa đến người nhận.

**Mẫu thông báo kết quả, chỉ dùng trong bộ kiểm thử:**

> YC-0902: TL-A đã giao theo biên nhận DG-0902-01. Phần TL-B chưa giao đã được dừng theo QD-0902-01; lịch sử tài liệu nguồn không thay đổi. Phí cung cấp giữ lại 70.000 VND, nghĩa vụ hoàn 80.000 VND đang chờ xử lý qua HT-GIA-0902. Thông báo này không xác nhận đã thu hồi bản sao bên ngoài kênh quản lý.

Tại mốc 10:10 mới tạo TB-GIA-0902, vì vậy chỉ ghi notice_created; trạng thái gửi/nhận phải chờ bằng chứng kênh. Bảng phí là sổ kế hoạch đối soát, không phải chứng từ chứng minh tiền đã đến người nhận.

## 9. Xử lý cạnh tranh giữa lệnh rút và lệnh giao

Một rủi ro quan trọng là nhân viên A nhận đề nghị rút trong khi nhân viên B đang bấm giao. Ghi chú “đã rút” xuất hiện sau đó trên giao diện không đủ chứng minh tài liệu chưa rời hệ thống.

### 9.1. Điểm cam kết và phiên bản trạng thái

Thiết kế giả lập cần quy định một cổng phát hành duy nhất kiểm tra trạng thái mới nhất và phiên bản yêu cầu ngay trước khi chấp nhận lệnh giao. Hai thao tác “chấp nhận dừng” và “chấp nhận giao” phải được phân xử theo cơ chế nhất quán tại cổng này; không chỉ dựa vào đồng hồ máy nhân viên.

- Nếu chặn dừng được chấp nhận trước, lệnh giao dựa trên phiên bản cũ phải bị từ chối, dù gói đã được tạo.
- Nếu giao đã cam kết trước, ghi nhận phạm vi đã đi vào bước giao; theo dõi kết quả thật của kênh và không tuyên bố dừng thành công khi chưa có bằng chứng.
- Nếu kênh ngoài xử lý bất đồng bộ, tạo chặn đối với lần giao tiếp theo và đối chiếu lần đang chạy. Trạng thái chưa rõ phải được thể hiện, không tự gán “chưa giao”.

Mỗi lệnh dừng có khóa chống xử lý lặp theo đề nghị gốc. Gửi lại cùng đề nghị không tạo thêm quyết định hoặc thêm khoản hoàn tiền. Cùng khóa nhưng nội dung phạm vi khác cần bị phát hiện và chuyển kiểm tra, không tự coi là bản sao hợp lệ.

### 9.2. Tiêu chí nghiệm thu vận hành

1. Khi lệnh rút hợp lệ được chấp nhận trước cổng giao, không mục nào thuộc phạm vi bị chặn được đi vào lần giao mới.
2. Nếu đã giao một phần, hệ thống giữ bằng chứng từng mục và không ghi kết quả toàn bộ là “chưa giao”.
3. Tiến trình nền gửi phản hồi muộn không được tự gỡ chặn hoặc mở lại gói đã bị chặn.
4. Một đề nghị được gửi lại nhiều lần không làm thay đổi số tiền phải hoàn sau lần xử lý hợp lệ đầu tiên.
5. Nếu kết quả kênh giao chưa xác định, yêu cầu có đầu việc đối chiếu với chủ sở hữu; không kết thúc bằng kết luận không có căn cứ.
6. Nhật ký thể hiện người đề nghị, người xử lý, người duyệt, các mốc và phiên bản áp dụng mà không phát tán nội dung hồ sơ.

## 10. Ngoại lệ liên quan đến các quy trình khác

| Tình huống | Cách xử lý trong luồng cung cấp | Điều không được tự làm |
|---|---|---|
| Hai yêu cầu rút trùng nhau | Liên kết về cùng đề nghị gốc và trả kết quả đã có | Hoàn tiền hai lần hoặc tạo hai bản kết luận mâu thuẫn |
| Hai lịch hẹn trùng được hợp nhất/hủy một lịch | Kiểm tra phạm vi yêu cầu dựa trên lượt và tài liệu nguồn thực tế | Tự rút yêu cầu vì lịch hẹn đã hủy |
| Hồ sơ trùng được phát hiện khi chuẩn bị gói | Tạm dừng nếu chưa chắc liên kết chủ thể; chờ quy trình xác minh/gộp có người duyệt và dấu vết | Tự gộp hồ sơ chỉ để hoàn thành yêu cầu cung cấp |
| Hồ sơ nguồn đã gộp hợp lệ | Giữ ánh xạ mã cũ–mã mới, đối chiếu phạm vi và quyền trước lần giao tiếp theo | Đổi mã tham chiếu làm mất khả năng truy vết gói đã giao |
| Kết quả nguồn được điều chỉnh từ v1 sang v2 | Giữ lịch sử phiên bản; xem lại gói chưa giao và quyết định bản cần cung cấp theo chính sách | Ghi đè v1 của gói đã giao hoặc coi rút yêu cầu là sửa kết quả |
| Dịch vụ nguồn bị hủy sau khi thu tiền | Luồng dịch vụ xử lý hủy, hoàn và phần các bên chịu riêng; luồng cung cấp chỉ dùng tài liệu được phép | Tự hoàn toàn bộ viện phí vì một bản sao không còn được yêu cầu |
| Thay đổi căn cứ chia sẻ trong khi có nhiều yêu cầu đang mở | Xác định các yêu cầu phụ thuộc, chặn phần liên quan và đánh giá từng phạm vi | Xóa tất cả yêu cầu hoặc coi mọi căn cứ khác tự mất hiệu lực |
| Thông báo gửi thất bại | Giữ nguyên quyết định đã duyệt, mở tác vụ thông báo lại theo kênh phù hợp | Đổi `notice_delivery_failed` thành đã nhận mà không có bằng chứng |
| Người yêu cầu đổi ý sau khi đã rút | Tạo yêu cầu/lần xem xét mới có liên kết và xác minh lại theo chính sách giả lập | Xóa sự kiện rút cũ để khôi phục lịch sử giả |

Các nhánh này chỉ kiểm soát hành chính và liên kết dữ liệu. Chúng không quyết định có thực hiện dịch vụ y khoa hay không và không đánh giá nội dung chuyên môn của kết quả.

## 11. Phân quyền và bảo vệ dấu vết

| Vai trò giả lập | Được thực hiện | Giới hạn |
|---|---|---|
| Nhân viên tiếp nhận | Ghi đề nghị, tham chiếu xác minh, đặt chặn tạm theo phân quyền | Không duyệt lý do từ chối cuối cùng, không sửa tài liệu nguồn |
| Cán bộ hồ sơ | Xem phạm vi được phân công, lập/chốt quyết định trong thẩm quyền | Không tự mở rộng phạm vi hoặc bỏ qua người duyệt bắt buộc |
| Người duyệt ngoại lệ | Xem phần cần thiết và duyệt xử lý ngoại lệ được giao | Không có quyền mặc nhiên với mọi hồ sơ của cơ sở |
| Bộ phận thu phí | Xem mã yêu cầu, số tiền và căn cứ tính phí cần thiết | Không cần xem nội dung kết quả hoặc toàn bộ lý do nhạy cảm |
| Người quản trị kênh giao | Chặn gói hoặc vô hiệu hóa quyền truy cập theo lệnh có tham chiếu | Không sửa quyết định nghiệp vụ hoặc xác nhận đã thu hồi bản sao ngoài kênh |
| Người kiểm tra được phân công | Đối chiếu quyết định, sự kiện và chứng từ trong phạm vi nhiệm vụ | Không xuất toàn bộ nhật ký hoặc hồ sơ chỉ vì có quyền kiểm tra |

Mọi thay đổi quyết định phải giữ người thay đổi, lý do và bản trước. Trường ghi chú tự do cần hướng dẫn tránh nhập nội dung y khoa hoặc thông tin định danh không cần thiết. Thời hạn giữ các loại bằng chứng phải theo chính sách lưu giữ đã được xác nhận; bài không đặt ra một thời hạn chung hay yêu cầu xóa ngay khi rút.

Một báo cáo quản lý có thể chỉ cần mã yêu cầu, nhóm kết quả, thời gian xử lý và nghĩa vụ hoàn tiền. Không đưa tên tài liệu nhạy cảm hoặc diễn giải lý do riêng tư vào bảng tổng hợp nếu không cần cho mục đích đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng một nút “Hủy” cho mọi tình huống | Trộn chủ thể quyết định và đối tượng bị dừng, không biết đang từ chối cung cấp hay hủy tác vụ | Tách đề nghị rút, quyết định từ chối và hủy tác vụ kỹ thuật; yêu cầu tham chiếu người có thẩm quyền cho từng hành vi |
| Coi gửi lệnh dừng là đã dừng thành công | Tác vụ nền vẫn có thể phát hành trong lúc giao diện đã báo xong | Lưu xác nhận dừng, kiểm tra gói và cổng phát hành; chưa rõ thì giữ STOP_PENDING và đầu việc đối chiếu |
| Báo “đã thu hồi toàn bộ” sau một lần giao | Người nhận có thể đã lưu bản sao ngoài kênh, thông báo vượt quá bằng chứng | Giữ DELIVERED từng mục, ghi biên nhận; chỉ xác nhận vô hiệu hóa truy cập thuộc kênh còn kiểm soát được |
| Dùng lý do từ chối để giấu lỗi tạo gói | Biến sự cố kỹ thuật có thể phục hồi thành quyết định nghiệp vụ, làm sai hàng đợi và thông báo | Dùng trạng thái tác vụ lỗi và đầu việc phục hồi riêng; không tạo quyết định REFUSED chỉ vì hệ thống lỗi |
| Xóa yêu cầu để giảm hàng đợi | Mất liên kết giữa quyết định, gói từng tạo và chứng từ đã thu | Kết thúc bằng trạng thái có phiên bản và dấu vết; giữ liên kết cũ, không xóa sự kiện từ chối/rút |
| Hoàn phí theo trạng thái tổng hợp hoặc mỗi lần gửi lại | Có thể hoàn sai phần đã làm, hoàn lặp hoặc chuyển nhầm nghĩa vụ viện phí | Tính theo hạng mục và chính sách đã duyệt; khóa xử lý lặp theo đề nghị gốc, đối chiếu chứng từ hoàn với nghĩa vụ duy nhất |
| Nhầm rút căn cứ chia sẻ với rút một yêu cầu | Có thể bỏ sót yêu cầu phụ thuộc hoặc dừng nhầm phạm vi còn căn cứ khác | Ghi thay đổi căn cứ riêng, liệt kê yêu cầu phụ thuộc và đánh giá từng phạm vi trước khi quyết định |
| Ghi đủ chi tiết nhưng chia sẻ quá rộng | Thu phí hay báo cáo quản lý nhận cả nội dung hồ sơ/lý do riêng tư không cần thiết | Tách lý do nội bộ, thông báo và báo cáo; bộ phận thu phí chỉ nhận mã yêu cầu, tiền và căn cứ tính phí cần cho nhiệm vụ |

## Bài thực hành

### Bài 1. Từ chối một phần trước khi giao

Yêu cầu giả lập `YC-0903` có ba mục M1, M2, M3. Chưa có mục nào được giao. Sau xem xét theo chính sách CS-G01-v1, M2 bị từ chối do người nhận nằm ngoài phạm vi đã được xác nhận; M1 và M3 được duyệt. Tác vụ nền đã tạo gói G-CU gồm cả ba mục nhưng gói chưa được cổng phát hành chấp nhận. Chưa thu phí.

Hãy xác định:

1. Kết quả từng mục và trạng thái phù hợp của gói G-CU.
2. Vì sao không được đóng cả yêu cầu bằng `CLOSED_REFUSED`?
3. Cần tạo gói thay thế thế nào và giữ liên kết nào?
4. Nội dung thông báo tối thiểu cho phần M2, không tiết lộ thêm nội dung tài liệu.
5. Bằng chứng để kết luận không có M2 trong lần giao tiếp theo.

### Bài 2. Đề nghị rút được gửi lặp

Yêu cầu giả lập `YC-0904` có một mục, chưa giao; đã thu 100.000 VND. Chính sách riêng của bài tập này giữ lại 20.000 VND khi đã bắt đầu xử lý, hoàn phần còn lại. Đề nghị rút hợp lệ `RUT-0904-01` được gửi lại ba lần do giao diện không nhận được phản hồi. Hệ thống đã chặn phát hành và nhận xác nhận dừng; chưa có bằng chứng hoàn tiền.

Hãy xác định:

1. Bao nhiêu quyết định và bao nhiêu nghĩa vụ hoàn tiền được tạo?
2. Số tiền giữ lại, số tiền phải hoàn và trạng thái hoàn hiện tại.
3. Trạng thái yêu cầu có thể kết thúc và đầu việc tài chính nào vẫn phải theo dõi?
4. Sự kiện nào chứng minh dừng được, sự kiện nào mới chứng minh hoàn tiền xong?

Các bài tập độc lập với YC-0902; không cộng dồn số tiền hoặc phạm vi tài liệu giữa các ca. Khi tự giải, hãy trình bày bảng sự kiện và kết quả từng mục trước, rồi mới viết thông báo hành chính. Mục tiêu là không biến một kết luận ngắn như “đã hủy” thành tuyên bố vượt quá bằng chứng mà hệ thống thực sự có.

### Bài 3. Giao đã cam kết nhưng kết quả còn chờ

Yêu cầu giả lập YC-0905 có một mục T1 v1, không thu phí. Cổng phát hành chấp nhận lần giao DG-0905-01 trước khi nhận đề nghị rút hợp lệ. Sau đó nhân viên đặt chặn thành công đối với mọi lần giao mới, nhưng kênh bất đồng bộ chưa trả kết quả lần đang chạy; chưa có biên nhận và chưa có xác nhận thất bại. Trong phạm vi giả lập, người quản trị kênh đã nhận lệnh vô hiệu hóa liên kết nhưng chưa trả xác nhận.

Yêu cầu đầu ra: (a) bảng trạng thái đã biết/chưa biết cho yêu cầu, lần giao và liên kết; (b) đầu việc cần mở, người phụ trách theo vai trò và bằng chứng để chốt; (c) hai câu thông báo nội bộ không tuyên bố quá mức; (d) kết quả cuối tương ứng nếu đối chiếu xác nhận đã giao hoặc xác nhận chưa giao và đã dừng. Không được biến thời điểm nhận đề nghị rút thành bằng chứng đảo ngược lần giao đã cam kết.

### Bài 4. Tách hoàn phí cung cấp khỏi điều chỉnh viện phí

Ca tổng hợp giả lập YC-0906 có hai mục U1 v1 và U2 v2, thuộc hai kết quả khác nhau; U2 giữ lịch sử điều chỉnh v1 → v2. U1 đã giao, U2 chưa giao. Đại diện đã được xác minh rút U2, cổng phát hành đã chặn và có xác nhận dừng. Phí cung cấp thu từ người yêu cầu 200.000 VND; theo chính sách riêng ca này giữ phí xử lý 20.000 VND và 60.000 VND cho mỗi mục đã giao; mục chưa giao không thu. Chưa hoàn khoản nào, bảo hiểm không chịu phí cung cấp.

Độc lập với việc rút yêu cầu, một dịch vụ nguồn đã có **quyết định hủy và điều chỉnh tài chính riêng được duyệt** trước khi thực hiện. Sổ dịch vụ ban đầu 600.000 VND: người bệnh chịu và đã trả 200.000 VND; bên bảo hiểm giả lập chịu 400.000 VND, đã trả 150.000 VND, còn phải trả 250.000 VND. Quyết định riêng quy định giảm toàn bộ khoản phải thu, hoàn từng bên đúng phần đã nhận, chưa có chứng từ hoàn. Không có phí khác hay khấu trừ; không suy ra các quy tắc này cho cơ sở thật.

Yêu cầu đầu ra: (a) kết quả từng mục, gói, yêu cầu và phiên bản cần giữ; (b) hai bảng đối soát riêng cho phí cung cấp và dịch vụ nguồn, ghi rõ bên nhận hoàn và khoản công nợ bị giảm; (c) các đầu việc còn mở và bằng chứng cần có để ghi đã hoàn; (d) giới hạn thông tin cho bộ phận thu phí. Không cộng tiền hai sổ để ra một lệnh hoàn chung, không sửa tài liệu nguồn vì quyết định rút.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** M2 là REFUSED theo quyết định có phạm vi; M1 và M3 vẫn APPROVED, chưa phải DELIVERED. G-CU phải BLOCKED vì chứa mục M2 không được phép giao. Tạo G-MOI chỉ gồm M1/M3 theo phiên bản nguồn được duyệt, liên kết thay thế G-CU và quyết định loại M2; không sửa mất danh mục cũ. Yêu cầu tiếp tục chuẩn bị, chưa đóng CLOSED_REFUSED vì còn hai mục được duyệt nhưng chưa giao. Thông báo giả lập tối thiểu: “YC-0903: mục M2 chưa được cung cấp vì người nhận chưa khớp phạm vi đã xác nhận; M1/M3 tiếp tục được xử lý. Có thể đề nghị xem xét lại qua kênh nội bộ mô phỏng theo quyết định đã ghi.” Kèm mã quyết định và thời điểm thực tế của bản ghi, không bịa thêm dữ kiện. Bằng chứng là danh mục G-MOI không có M2, G-CU bị chặn, kết quả kiểm tra cổng giao và biên nhận khớp danh mục lần giao; việc chỉ sửa nhãn giao diện không đủ.

**Bài 2.** Tạo đúng một quyết định và một nghĩa vụ hoàn liên kết RUT-0904-01; ba lần gửi lại cùng nội dung chỉ trả tham chiếu kết quả gốc. Giữ 20.000 VND, phải hoàn 80.000 VND: 100.000 = 20.000 + 80.000. Trạng thái hoàn là REFUND_PENDING do chưa có chứng từ. Có thể chốt phạm vi YC-0904 là CLOSED_WITHDRAWN vì không có mục đã giao và đã xác nhận dừng, nhưng đầu việc hoàn 80.000 VND vẫn mở với bộ phận thu phí. Xác nhận chặn tại cổng và ACK dừng chứng minh ngừng phát hành; chứng từ hoàn thành và kết quả đối soát đúng người nhận mới chứng minh đã hoàn. Tách hai nhóm bằng chứng tránh đóng tiền chỉ vì đã đóng yêu cầu.

**Bài 3.** Lần DG-0905-01 có kết quả chưa xác định; chặn lần mới đã có hiệu lực; việc vô hiệu hóa liên kết còn chờ ACK. Giữ STOP_PENDING và delivery_outcome_unknown cho phạm vi đang đối chiếu, chưa đặt T1 WITHDRAWN hoặc DELIVERED. Giao cán bộ hồ sơ theo dõi đối chiếu, người quản trị kênh thu phản hồi lần giao và ACK vô hiệu hóa. Thông báo nội bộ: “Đã chặn lần phát hành mới của YC-0905. DG-0905-01 và kết quả vô hiệu hóa liên kết đang chờ xác nhận; chưa kết luận tài liệu chưa giao hoặc đã thu hồi.” Nếu biên nhận xác nhận đã giao T1 thì giữ DELIVERED; với một mục đã giao, kết thúc phạm vi là CLOSED_FULFILLED và ghi riêng đề nghị dừng sau cam kết, không giả lập đã rút thành công. Nếu xác nhận chưa giao, lần đang chạy đã dừng và không còn tác vụ có thể giao thì T1 WITHDRAWN, yêu cầu CLOSED_WITHDRAWN. Trong cả hai nhánh, chỉ ghi liên kết đã vô hiệu hóa sau ACK; không coi ACK là bằng chứng xóa bản sao đã tải.

**Bài 4.** U1 v1 giữ DELIVERED và biên nhận; U2 v2 WITHDRAWN, gói chưa giao BLOCKED; yêu cầu CLOSED_MIXED. Giữ cả lịch sử v1 → v2 của U2 và phiên bản v1 thực tế đã giao của U1, không gộp hai kết quả thành một tài liệu.

| Sổ phí cung cấp YC-0906 | Kết quả |
|---|---:|
| Đã thu người yêu cầu | 200.000 VND |
| Giữ lại: 20.000 + 60.000 | 80.000 VND |
| Nghĩa vụ hoàn người yêu cầu | 120.000 VND, REFUND_PENDING |
| Bảo hiểm chịu phí cung cấp | 0 VND |

| Sổ dịch vụ nguồn theo quyết định riêng | Kết quả |
|---|---:|
| Giảm nghĩa vụ ban đầu | Người bệnh 200.000 VND; bảo hiểm 400.000 VND |
| Hoàn khoản đã nhận người bệnh | 200.000 VND, chờ hoàn |
| Hoàn khoản đã nhận bảo hiểm | 150.000 VND, chờ hoàn |
| Giảm công nợ bảo hiểm chưa thu | 250.000 VND; không tạo khoản hoàn cho phần này |

Kiểm tra sổ nguồn: 600.000 = 200.000 đã nhận người bệnh + 150.000 đã nhận bảo hiểm + 250.000 chưa thu. Sau quyết định riêng, 350.000 VND tiền đã nhận chuyển thành nghĩa vụ hoàn, 250.000 VND công nợ bị giảm về 0; không ghi đã hoàn trước chứng từ. Sổ cung cấp: 200.000 = 80.000 giữ lại + 120.000 nghĩa vụ hoàn. Mỗi nghĩa vụ hoàn có khóa riêng, chứng từ và người nhận đúng theo từng sổ; bộ phận thu phí theo dõi tới khi có bằng chứng hoàn và đối soát khớp, không dùng lại quyết định rút để hoàn lặp. Cán bộ hồ sơ theo dõi thông báo riêng nếu chưa có bằng chứng gửi/nhận. Bộ phận thu phí chỉ xem mã yêu cầu/quyết định tài chính, bên chi trả và số tiền cần thiết, không xem nội dung U1/U2 hoặc lý do riêng tư. Hai nghiệp vụ độc lập nên rút bản sao không thể là căn cứ duy nhất điều chỉnh viện phí.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hủy lịch hẹn không tự rút yêu cầu cung cấp hồ sơ của một lượt đã hoàn tất?
2. Trường hợp nào dùng NEEDS_INFO thay vì REFUSED? Vì sao lỗi tạo gói không phải lý do từ chối nghiệp vụ?
3. Vì sao phải lưu đồng thời phiên bản yêu cầu và phiên bản tài liệu trong quyết định/gói?
4. Vì sao rút một căn cứ chia sẻ cần đánh giá các yêu cầu phụ thuộc thay vì xóa hàng loạt?
5. Một yêu cầu đã kết thúc có bảo đảm mọi nghĩa vụ phí và thông báo đều hoàn tất không?
6. Vì sao bộ phận thu phí không cần xem toàn bộ nhật ký và nội dung kết quả để xử lý hoàn phí?
7. Khi người yêu cầu đổi ý sau khi đã rút, vì sao không xóa sự kiện rút cũ để mở lại yêu cầu?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–7</summary>

1. Lịch hẹn là kế hoạch đến cơ sở, còn yêu cầu cung cấp có phạm vi và lượt/tài liệu nguồn riêng. Một lịch tương lai bị hủy không làm mất căn cứ hay dữ liệu của lượt trước; cần quyết định riêng cho yêu cầu cung cấp.
2. Thiếu thông tin có thể bổ sung theo chính sách thì dùng NEEDS_INFO với phần thiếu và đầu việc rõ ràng. REFUSED là kết quả quyết định theo thẩm quyền; lỗi tạo gói là lỗi tác vụ cần phục hồi, không tự chứng minh phạm vi yêu cầu không hợp lệ.
3. Phiên bản yêu cầu xác định người nhận, mục đích và phạm vi đã xét; phiên bản tài liệu xác định bản thực tế chuẩn bị hoặc đã giao. Thiếu một trong hai sẽ không truy được việc giao có đúng quyết định tại thời điểm đó không.
4. Một căn cứ có thể được nhiều yêu cầu sử dụng và một yêu cầu có thể còn căn cứ khác. Phải xác định quan hệ phụ thuộc, chặn phần liên quan rồi đánh giá theo thẩm quyền; xóa hàng loạt sẽ mất dấu vết và có thể dừng nhầm.
5. Không. Kết thúc yêu cầu nói về kết quả phạm vi cung cấp. Nghĩa vụ hoàn tiền và trạng thái thông báo là các trục riêng; còn REFUND_PENDING hoặc notice_delivery_failed thì cần đầu việc có người phụ trách và bằng chứng hoàn tất.
6. Nhiệm vụ thu phí chỉ cần khoản phải thu/hoàn, đối tượng nhận, căn cứ tài chính và mã liên kết để đối soát. Mở rộng sang nội dung hồ sơ/lý do nhạy cảm không làm phép tính đúng hơn và tạo truy cập không cần thiết.
7. Quyết định rút cũ giải thích các lần chặn, phí và thông báo đã phát sinh. Tạo yêu cầu hoặc lần xem xét mới có liên kết, xác minh lại theo chính sách sẽ bảo toàn lịch sử; xóa sự kiện cũ làm hồ sơ vận hành sai thực tế.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt hồ sơ nguồn, lịch hẹn, lượt, chỉ định, kết quả, yêu cầu cung cấp và gói giao; rút yêu cầu không sửa trạng thái nguồn.
- [ ] Mỗi quyết định có phạm vi từng mục, phiên bản yêu cầu, mã lý do, chính sách áp dụng, người có thẩm quyền và thời điểm rõ múi giờ.
- [ ] Kết quả từng mục khớp biên nhận hoặc xác nhận dừng; không ghi WITHDRAWN cho mục đã giao.
- [ ] Trạng thái tổng hợp được tính từ kết quả cuối; mục còn chờ/không rõ không bị che bởi một trạng thái đóng.
- [ ] Gói chứa phần bị từ chối được chặn, gói thay thế giữ liên kết và danh mục chỉ gồm phần được phép.
- [ ] Cổng phát hành kiểm tra trạng thái/phiên bản mới nhất và có kiểm thử chặn trước/giao trước cùng phản hồi muộn.
- [ ] Lệnh dừng, ACK dừng, ACK vô hiệu hóa truy cập và biên nhận giao được lưu riêng, không thay thế lẫn nhau.
- [ ] Đề nghị gửi lặp không tạo quyết định hoặc nghĩa vụ hoàn trùng; cùng khóa khác phạm vi được chuyển kiểm tra.
- [ ] Sổ phí cung cấp đối soát thu = giữ lại + phải hoàn; chưa có chứng từ thì không ghi đã hoàn.
- [ ] Viện phí và phần từng bên chi trả chỉ điều chỉnh theo nghiệp vụ tài chính độc lập đã duyệt, không tự đổi vì rút bản sao.
- [ ] Phân quyền tách nội dung hồ sơ, lý do nội bộ, thông báo và dữ liệu thu phí; báo cáo chỉ chứa phần cần cho nhiệm vụ.
- [ ] Toàn bộ tình huống dùng mã giả lập, thông báo không gửi thật, không nêu quyền pháp lý hoặc hướng dẫn chuyên môn y khoa.

## 12. Kết luận

Một quy trình từ chối hoặc rút yêu cầu tốt phải trả lời được bốn câu: **ai quyết định, phần nào bị dừng, phần nào đã giao và việc gì còn mở**. Giữ riêng hồ sơ nguồn, yêu cầu cung cấp, gói phát hành và chứng từ phí giúp tránh sửa nhầm dữ liệu hoặc hoàn nhầm nghĩa vụ của các bên. Giá trị của trạng thái kết thúc nằm ở bằng chứng có thể đối chiếu, không nằm ở việc người dùng đã bấm một nút “hủy”.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu dữ liệu và quy trình của HL7 FHIR R4 v4.0.1, dùng tham khảo khái niệm, không phải hướng dẫn pháp lý hay quy định mức phí tại Việt Nam. Các trạng thái CLOSED_MIXED, STOP_PENDING, mã quyết định và chính sách CS-G01 trong bài là thiết kế giả lập riêng, không tuyên bố là ánh xạ FHIR chuẩn. Việc áp dụng và ánh xạ cần được xác nhận theo hồ sơ tích hợp của đơn vị.

1. [HL7 FHIR R4 — Consent](https://hl7.org/fhir/R4/consent.html): Tra cứu biểu diễn lựa chọn cho phép/hạn chế chia sẻ theo chủ thể nhận, mục đích, thời gian và bối cảnh chính sách; giúp phân biệt thay đổi căn cứ với rút một yêu cầu hành chính.
2. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): Tra cứu theo dõi hoạt động và trạng thái hoàn thành, đầu vào/đầu ra, người phụ trách; dùng đối chiếu việc tách yêu cầu nghiệp vụ với tác vụ chuẩn bị, dừng hoặc đối soát.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu dấu vết truy cập, hành động, chủ thể, thời điểm và kết quả phục vụ kiểm tra; chú ý giới hạn truy cập và tính toàn vẹn của nhật ký.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu nguồn gốc và hoạt động ảnh hưởng tới từng phiên bản tài nguyên; đối chiếu việc giữ mối liên hệ bản nguồn, bản điều chỉnh và bản đã giao.

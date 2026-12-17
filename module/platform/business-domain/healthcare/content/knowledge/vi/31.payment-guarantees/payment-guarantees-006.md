# Xử lý phản hồi bảo lãnh chậm hoặc bị từ chối

> **Trọng tâm bài học:** Thiết kế quy trình theo dõi, phân công và đối chiếu một yêu cầu bảo lãnh thanh toán khi chưa có phản hồi rõ ràng hoặc nhận nhãn từ chối. **Nguyên tắc cốt lõi:** Tách bằng chứng phản hồi, công việc rà soát, phân bổ đã xác nhận và dòng tiền; trạng thái chậm, chờ hay từ chối không tự xác lập khoản người bệnh phải trả và không được dùng làm điều kiện tự động chặn chăm sóc.

## Mục tiêu học tập

- Phân biệt trạng thái vận chuyển, phản hồi nghiệp vụ, công việc nội bộ và tình trạng tài chính trên cùng một yêu cầu.
- Đối chiếu phản hồi với đúng định danh đã xác minh, lượt khám, phiên bản yêu cầu và dòng dịch vụ.
- Thiết kế việc theo dõi có chủ sở hữu, lần kiểm tra tiếp theo và điều kiện kết thúc dựa trên bằng chứng.
- Kiểm chứng các nhánh phản hồi muộn, phát lại và xung đột mà không ghi đè lịch sử hoặc tạo giao dịch lặp.
- Tính riêng giá trị hiện hành, phần từng bên chịu theo phân bổ giả lập và tiền thuần đã nhận sau hủy dịch vụ.
- Xác định quyền xem bằng chứng, quyền duyệt và dấu vết phải giữ khi gộp hồ sơ hoặc thay phiên bản kết quả.

Bài học thuộc nghiệp vụ vận hành cơ sở y tế, tập trung vào đầu mối bảo lãnh, tiếp nhận, thu ngân, kế toán và kiểm soát truy cập. Các mã hồ sơ, bên bảo lãnh, mốc thời gian, số tiền và quyết định trong bài đều là dữ liệu giả lập. Đây không phải quy tắc bảo hiểm thực tế, hướng dẫn xử lý quyền lợi của một người cụ thể, tư vấn tài chính, pháp lý, chẩn đoán hoặc điều trị. Không có thao tác liên hệ người bệnh, bên bảo lãnh, gửi hồ sơ hay thực hiện thanh toán thật.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một yêu cầu đã được gửi đi có thể chưa được xác nhận tiếp nhận, đã được tiếp nhận nhưng chưa có quyết định, hoặc đã có thông điệp mà cơ sở chưa đủ căn cứ diễn giải. Nếu hệ thống chỉ có hai ô “được bảo lãnh” và “không được bảo lãnh”, những tình huống này dễ bị gộp thành một kết luận sai.

Ví dụ, nhãn `PENDING_OPAQUE` chỉ nói rằng dữ liệu mô phỏng cho biết yêu cầu đang chờ, không cho biết nguyên nhân. Nhãn `DENIED_OPAQUE` chỉ nói có một phản hồi mang nhãn từ chối trong bộ dữ liệu, không cho biết lý do, tính cuối cùng hay trách nhiệm tài chính của các bên. Không được tự bổ sung các giả thuyết về hợp đồng, điều kiện hưởng, thời hạn hay nghĩa vụ thanh toán thật.

Một thiết kế phù hợp cần trả lời được:

- Đang chờ xác nhận kỹ thuật, chờ phản hồi nghiệp vụ hay chờ người có thẩm quyền rà soát phản hồi?
- Ai đang nhận việc, lần kiểm tra tiếp theo là khi nào và việc quá hạn được chuyển cho ai?
- Phản hồi áp dụng cho yêu cầu, phiên bản và dòng dịch vụ nào?
- Điều gì đã được xác nhận; điều gì còn chưa phân bổ hoặc chưa rõ?
- Khi hủy dịch vụ, gộp hồ sơ trùng hoặc sửa kết quả, những tài liệu nào cần rà soát lại?
- Có thể tái dựng lịch sử xử lý mà không sửa mất dữ liệu cũ hay không?

Trọng tâm là kiểm soát ngoại lệ của quy trình bảo lãnh. Các kiến thức BA tổng quát như cách viết yêu cầu hay tổ chức hội thảo không được lặp lại ở đây.

## 2. Đúng đối tượng trước khi xử lý phản hồi

Không dùng một mã người bệnh thay thế cho toàn bộ giao dịch. Cùng một người có thể có nhiều lịch hẹn, nhiều lượt khám và nhiều yêu cầu bảo lãnh.

| Đối tượng | Vai trò trong quy trình | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh `P-SIM-006` | Nhận diện người và liên kết định danh đã được kiểm chứng | Hai hồ sơ có tên giống nhau đương nhiên là một người |
| Lịch hẹn `AP-SIM-006` | Giữ chỗ theo lịch; có thể được đổi hoặc hủy | Hủy lịch hẹn luôn đồng nghĩa hủy dịch vụ hay hoàn tiền |
| Lượt khám `ENC-SIM-006` | Ngữ cảnh tiếp nhận và thực hiện nghiệp vụ của một lượt | Một phản hồi áp dụng cho mọi lượt của người đó |
| Chỉ định/dòng dịch vụ `SR-A`, `SR-B`, `SR-C` | Xác định dịch vụ, số lượng và phiên bản giá trong phạm vi yêu cầu | Tên dịch vụ giống nhau cho phép nhập hai dòng làm một |
| Kết quả `RES-A/v1`, `RES-A/v2` | Tài liệu có phiên bản, thuộc dòng dịch vụ xác định | Kết quả bị sửa thì khoản thu tự động đổi theo |
| Yêu cầu bảo lãnh `G-SIM-006/v1`, `/v2` | Ảnh chụp phạm vi yêu cầu tại thời điểm lập phiên bản | Phản hồi cho `/v1` tự động có hiệu lực với `/v2` |
| Phản hồi `R-SIM-...` | Bằng chứng nhận được từ nguồn mô phỏng, gắn yêu cầu và phạm vi | Có phản hồi là đã nhận được tiền |
| Phiếu thu, phiếu hoàn, giao dịch nhận tiền | Ghi nhận chuyển động tiền đã được đối chiếu trong bài | Số được bảo lãnh chính là số tiền đang có trong quỹ |

Một yêu cầu có thể bao gồm nhiều dòng dịch vụ, còn một dòng có thể được đề cập trong nhiều phiên bản yêu cầu. Phải xác định phiên bản có hiệu lực trước khi tổng hợp số tiền, tránh đếm cả yêu cầu cũ và yêu cầu thay thế.

### Gộp hồ sơ và xử lý lịch hẹn trùng

Nếu phát hiện `P-OLD-006` có thể trùng `P-SIM-006`, tạo việc xác minh định danh riêng. Chỉ sau quyết định gộp được người có thẩm quyền phê duyệt mới dùng quan hệ định danh cũ–mới để đối chiếu. Lưu mã gốc trên yêu cầu và phản hồi; không sửa lịch sử cho giống như yêu cầu đã được lập dưới mã mới ngay từ đầu.

Tương tự, khi hai lịch hẹn trùng được xử lý, phải kiểm tra chúng có thực sự dẫn đến cùng lượt khám hay không. Bỏ một lịch hẹn dư không được tạo thêm yêu cầu bảo lãnh, nhân đôi viện phí hoặc xóa chứng từ của lượt đang có. Hai quy trình này cung cấp dữ kiện liên kết, không thay thế quyết định về bảo lãnh.

## 3. Tách các trục trạng thái

Các nhãn dưới đây là mô hình nội bộ phục vụ bài tập, không phải bộ mã bảo hiểm hay bộ mã FHIR chuẩn.

### 3.1. Trạng thái vận chuyển thông điệp

- `NOT_SENT_SIM`: Chưa ghi nhận một lần gửi trong môi trường mô phỏng.
- `SEND_UNCERTAIN`: Có lần gửi giả lập nhưng chưa biết phía nhận có ghi nhận hay không.
- `RECEIPT_CONFIRMED`: Có bằng chứng tiếp nhận cho đúng lần gửi.

Xác nhận tiếp nhận không xác nhận nội dung yêu cầu đã được chấp thuận. Khi `SEND_UNCERTAIN`, phải giữ mã lần gửi và đối chiếu trạng thái trước khi quyết định thử lại trong mô hình. Không tạo một giao dịch nghiệp vụ mới chỉ vì giao diện chờ quá lâu.

### 3.2. Trạng thái phản hồi nghiệp vụ

| Nhãn nội bộ | Điều biết được | Điều chưa biết hoặc không được kết luận |
|---|---|---|
| `NO_RESPONSE` | Chưa ghi nhận phản hồi nghiệp vụ khớp yêu cầu | Không biết bên nhận đang xử lý hay chưa |
| `PENDING_OPAQUE` | Có nhãn chờ, đã lưu nguồn và thời điểm | Không biết nguyên nhân, kết quả cuối hoặc phần bên nào chịu |
| `DENIED_OPAQUE` | Có nhãn từ chối trên phạm vi được ghi nhận | Không tự biết lý do; không tự kết luận người bệnh phải chịu toàn bộ |
| `RESPONSE_UNDER_REVIEW` | Có dữ liệu cần người có thẩm quyền kiểm tra | Không được trình bày là một quyết định đã xác nhận |
| `SCOPED_RESPONSE_VERIFIED` | Đã xác minh nội dung và phạm vi cụ thể trong mô phỏng | Không đồng nghĩa đã nhận tiền, đã quyết toán hoặc mọi dịch vụ đều được xử lý |

Có thể nhận phản hồi cho một dòng trong khi các dòng khác vẫn chờ. Màn hình tổng hợp phải thể hiện “phản hồi một phần theo dòng”, thay vì đổi toàn bộ yêu cầu sang một nhãn chấp thuận hoặc từ chối.

### 3.3. Trạng thái công việc nội bộ

Công việc theo dõi có thể là `OPEN`, `OWNED`, `ESCALATED` hoặc `RESOLVED`. Một việc đã `ESCALATED` vẫn có thể đang chờ phản hồi. Một việc đã `RESOLVED` có thể được mở lại khi có phản hồi thay thế hoặc phát hiện ghép nhầm phạm vi.

Đóng việc theo dõi chậm phản hồi không đóng khoản phải thu đang được kế toán theo dõi. Ngược lại, một khoản tiền đến trước cũng không tự giải quyết được phản hồi đang gắn sai lượt khám.

### 3.4. Phân bổ tài chính và dòng tiền

Luôn giữ riêng:

1. Tổng giá trị dịch vụ hiện hành sau các điều chỉnh đã được duyệt trong bài.
2. Số tiền đã được xác nhận phân bổ cho từng bên trong bộ dữ liệu giả lập.
3. Số tiền chưa đủ căn cứ phân bổ.
4. Số tiền thực thu giả lập và số tiền đã hoàn giả lập.

Trước khi có căn cứ phân bổ, ghi “chưa xác định” hoặc “chờ đối chiếu”, không thay dữ liệu thiếu bằng khoản nợ của người bệnh. Một số tiền dự kiến yêu cầu bên bảo lãnh xem xét cũng chưa phải khoản phải thu đã được xác nhận đối với bên đó.

## 4. Luồng xử lý ngoại lệ có chủ sở hữu

```mermaid
flowchart TD
    A["Nhận sự kiện chậm hoặc phản hồi mới"] --> B["Đối chiếu nguồn, mã yêu cầu, phiên bản và phạm vi"]
    B --> C{"Khớp và đủ dữ kiện?"}
    C -- Không --> D["Giữ nguyên bằng chứng; giao việc xác minh"]
    C -- Có --> E{"Loại dữ liệu nhận được"}
    E -- Chưa có hoặc nhãn chờ --> F["Theo dõi chờ; đặt lần kiểm tra tiếp theo"]
    E -- Nhãn từ chối --> G["Giao rà soát; lý do chưa rõ thì giữ chưa rõ"]
    E -- Phản hồi có phạm vi cụ thể --> H["Người có thẩm quyền xác minh phạm vi"]
    D --> I["Chủ việc và hạn kiểm tra nội bộ"]
    F --> I
    G --> I
    H --> J["Ghi quyết định và bàn giao tài chính nếu có căn cứ"]
    I --> K{"Đến hạn nội bộ?"}
    K -- Có --> L["Chuyển cấp nội bộ; không tự kết luận tài chính"]
    K -- Chưa --> M["Giữ việc trong hàng đợi có người nhận"]
    L --> M
    M --> A
    J --> N["Đóng việc ngoại lệ khi đủ bằng chứng; theo dõi tiền riêng"]
```

Sơ đồ chỉ mô tả hàng đợi bảo lãnh. Nó không có nhánh “không bảo lãnh thì ngừng chăm sóc”, “khóa kết quả” hay “buộc thu tiền ngay”. Luồng chuyên môn và các quyết định về chăm sóc nằm ngoài quy trình này; không cho trạng thái tài chính tự điều khiển chúng.

### Bước 1: Xác định chính xác sự kiện

Với phản hồi mới, ghi nguồn, mã thông điệp, thời điểm phát hành, thời điểm tiếp nhận và dấu vết kiểm tra nguồn. Trong môi trường thật, cách xác thực phải được đơn vị có trách nhiệm phê duyệt; bài này chỉ dùng dấu xác thực giả lập.

Với sự kiện chậm, xác định nó chậm ở mốc nào: chờ xác nhận tiếp nhận hay chờ kết quả nghiệp vụ. Không tạo một phản hồi từ chối giả để thoát khỏi hàng đợi chờ.

### Bước 2: Kiểm tra tương quan và phiên bản

Đối chiếu tối thiểu: yêu cầu gốc, phiên bản, lượt khám, định danh người bệnh đã được kiểm chứng, mã dòng dịch vụ, phạm vi số tiền và đơn vị tiền nếu thông điệp có chứa tiền. Không đối chiếu chỉ bằng họ tên hoặc tổng số tiền.

Nếu thiếu mã tham chiếu, tạo việc xác minh liên kết. Nếu phản hồi thuộc phiên bản cũ, vẫn lưu thông điệp nhưng đánh dấu không được tự áp dụng cho phiên bản hiện hành. Không xóa phản hồi chỉ vì nó đến muộn.

### Bước 3: Phân công và đặt lần kiểm tra tiếp theo

Mỗi ngoại lệ có một chủ việc chính, người thay thế khi bàn giao ca, thời điểm nhận việc và `nextReviewAt`. Nếu chưa có người nhận, chính việc thiếu người nhận phải xuất hiện trong hàng đợi quản lý, không được nằm im trong hộp thư cá nhân.

Mốc chuyển cấp chỉ điều phối công việc nội bộ. Hết thời gian chờ không phải là bằng chứng chấp thuận, từ chối hoặc nghĩa vụ thanh toán của bất kỳ bên nào.

### Bước 4: Xác minh nội dung mà không đoán lý do

Khi nhận `DENIED_OPAQUE`, ghi đúng nhãn và phạm vi đã biết; để lý do ở “chưa được cung cấp” nếu không có dữ liệu. Một nhân viên thu ngân không được chọn một lý do có vẻ hợp lý để hệ thống cho đóng hồ sơ.

Trong bài tập, có thể tạo nhiệm vụ “cần làm rõ phản hồi” cho đầu mối mô phỏng được giao quyền. Bài học không chỉ dẫn khiếu nại quyền lợi thật, không xác định thời hạn nộp bổ sung hoặc hướng dẫn liên hệ một bên bảo hiểm thực tế.

### Bước 5: Ghi kết quả rà soát và bàn giao

Kết quả có thể là tiếp tục chờ, cần xác minh phạm vi, đã nhận phản hồi thay thế hoặc đủ dữ kiện cho việc đối chiếu tài chính độc lập. Ghi rõ người duyệt, căn cứ giả lập, phiên bản và phần còn mở.

Nếu có phân bổ tài chính mới, chuyển một đầu việc đối chiếu có bằng chứng cho kế toán. Không để thao tác “đóng ngoại lệ” ngầm sinh phiếu thu, khoản nợ, phiếu hoàn hay giao dịch thanh toán.

## 5. Theo dõi thời gian và bàn giao ca

Trong bộ dữ liệu thực hành, giả định cơ sở dùng mốc rà soát nội bộ đầu tiên sau **15 phút mô phỏng** kể từ `sentAt`. Đây chỉ là tham số của bài, không phải cam kết của bên bảo lãnh, hạn xử lý bắt buộc hoặc khuyến nghị áp dụng thực tế.

Hai bộ đếm có ý nghĩa khác nhau:

- **Tuổi yêu cầu:** Từ lần gửi nghiệp vụ đầu tiên của phiên bản đang xét đến hiện tại hoặc đến phản hồi kết thúc phù hợp.
- **Tuổi việc nội bộ:** Từ lúc tạo việc chậm/từ chối đến lúc giải quyết việc đó.

Nếu chuyển người phụ trách, không đặt lại tuổi yêu cầu. Nếu tạo phiên bản mới do thay đổi phạm vi, hiển thị tuổi của phiên bản mới và thời gian tồn đọng từ yêu cầu gốc. Không làm biến mất lịch sử chậm bằng cách gửi lại hoặc đổi số phiên bản không có thay đổi nghiệp vụ.

Ví dụ bản ghi bàn giao trong môi trường mô phỏng:

| Thuộc tính | Giá trị giả lập |
|---|---|
| Việc | `TASK-G006-01` |
| Phiên bản đang theo dõi | `G-SIM-006/v2` |
| Chủ việc | `ROLE-GUARANTEE-02` |
| Trạng thái | `ESCALATED`, đang chờ dữ liệu đủ phạm vi |
| Lần kiểm tra tiếp theo | Mốc `T+50` của kịch bản |
| Dữ kiện đã biết | Có phản hồi từ chối mơ hồ cho `/v2` |
| Chưa rõ | Lý do và kết quả phân bổ tài chính |
| Điều không được làm | Tự chuyển số tiền chưa rõ thành nợ người bệnh |

Hàng đợi cần chống tạo việc trùng cho cùng yêu cầu, phiên bản và loại ngoại lệ còn mở. Những lần nhắc tiếp theo là sự kiện của cùng việc, không phải mỗi lần lại sinh một yêu cầu bảo lãnh mới.

## 6. Nhận phản hồi muộn, trùng hoặc trái thứ tự

### Phản hồi trùng

Mã thông điệp trong phạm vi nguồn gửi cùng dấu kiểm tra nội dung giúp nhận biết bản phát lại. Lưu dấu đã tiếp nhận lại nhưng không cộng tiền hoặc tạo quyết định lần hai. Nếu cùng mã thông điệp nhưng nội dung khác nhau, giữ cả bằng chứng nhận và chuyển xác minh xung đột, không âm thầm ghi đè.

### Phản hồi muộn cho phiên bản cũ

Sau khi `SR-C` bị hủy, `/v1` vẫn có thể nhận phản hồi. Dữ liệu này thuộc lịch sử `/v1`; nó không tự áp dụng cho `/v2` đã bỏ `SR-C`. Việc rà soát có thể ghi nhận một phần dữ kiện liên quan, nhưng phải có người xác nhận phạm vi trước khi dùng.

### Phản hồi trái thứ tự

Thông điệp đến sau có thể được phát hành sớm hơn. Không dùng quy tắc “bản đến cuối luôn thắng”. Cần tham chiếu phiên bản, quan hệ thay thế, nguồn và kết quả xác minh. Nếu không xác định được bản nào thay thế bản nào, đưa vào trạng thái cần rà soát và giữ nguyên các phân bổ đã được duyệt cho đến khi có quyết định thay đổi hợp lệ trong mô phỏng.

### Nguồn hoặc phạm vi chưa đáng tin cậy

Một ảnh chụp không đủ tham chiếu không tự trở thành bằng chứng quyết định. Cho vào vùng bằng chứng chờ xác minh, hạn chế người xem và ghi nguồn. Dữ liệu từ ngoài không có quyền chỉ thị hệ thống gửi thêm toàn bộ hồ sơ hay đổi người chịu phí.

## 7. Mô hình dữ liệu ngoại lệ và phân quyền

### 7.1. Nhóm trường tối thiểu

| Nhóm | Trường nghiệp vụ cần lưu |
|---|---|
| Tham chiếu | Người bệnh đã xác minh, lượt khám, yêu cầu gốc, phiên bản và dòng dịch vụ |
| Thông điệp | Nguồn, mã thông điệp, mã lần gửi, thời điểm phát hành/tiếp nhận, quan hệ thay thế |
| Nội dung nhận được | Nhãn gốc, mô tả gốc nếu có, phạm vi; lý do để trống có kiểm soát nếu chưa được cung cấp |
| Công việc | Loại ngoại lệ, trạng thái, chủ việc, lần kiểm tra tiếp, mức chuyển cấp nội bộ |
| Rà soát | Người rà soát, thời điểm, bằng chứng, kết luận về phạm vi, phần chưa giải quyết |
| Tài chính | Phiên bản bảng phí, phân bổ đã duyệt, phần chưa phân bổ, liên kết thu/hoàn/nhận tiền |
| Lưu vết | Người và vai trò thao tác, hành động, đối tượng/phiên bản, giá trị trước–sau, lý do, mã tương quan |

Không đưa toàn bộ hồ sơ chuyên môn vào nội dung công việc chỉ để người nhận dễ xem. Công việc bảo lãnh chỉ chứa dữ liệu tối thiểu cần thiết; tài liệu liên quan nằm ở vùng có quyền truy cập riêng.

### 7.2. Ma trận trách nhiệm trong mô phỏng

| Vai trò | Được thực hiện | Ranh giới |
|---|---|---|
| Tiếp nhận | Xem tình trạng tóm tắt, xác minh liên kết lịch hẹn/lượt khám được giao | Không đổi kết quả bảo lãnh hoặc xem mọi tài liệu tài chính |
| Đầu mối bảo lãnh | Nhận việc, kiểm tra phản hồi trong phạm vi được cấp, lập đề nghị rà soát | Không tự suy ra lý do mơ hồ; không tự xác lập khoản người bệnh chịu |
| Người duyệt nghiệp vụ | Xác nhận liên kết và phạm vi theo bằng chứng giả lập được giao | Không sửa nội dung gốc để hợp thức hóa quyết định |
| Thu ngân | Xem số được phép xử lý theo chứng từ đã duyệt trong bài | Không thu/hoàn chỉ vì có nhãn chờ hoặc từ chối |
| Kế toán/đối chiếu | Kiểm tra phân bổ, chứng từ và tiền đã nhận giả lập | Không sửa chỉ định hay nội dung kết quả |
| Người duyệt hoàn giả lập | Kiểm tra căn cứ hủy và khoản đã thu, duyệt việc hoàn theo phân quyền của bài | Người lập đề nghị không tự duyệt nếu mô hình yêu cầu tách vai trò |
| Quản trị quyền/kiểm tra lưu vết | Cấp/thu hồi quyền theo phê duyệt; xem nhật ký phù hợp nhiệm vụ | Quyền quản trị kỹ thuật không tự tạo quyền đọc toàn bộ hồ sơ |

Ghi nhận cả truy cập, tải tài liệu, đổi chủ việc, xác nhận phạm vi, duyệt phân bổ và thay đổi trạng thái. Nhật ký nghiệp vụ cần chỉ ra căn cứ của quyết định; nhật ký an toàn thông tin giúp kiểm tra việc truy cập. Chúng có thể liên kết nhưng không thay thế nhau.

## 8. Sản phẩm mẫu: chậm phản hồi, hủy một phần và nhận nhãn từ chối

### 8.1. Dữ kiện ban đầu

Cơ sở giả lập `FAC-SIM-01` có người bệnh giả lập `P-SIM-006`, lượt `ENC-SIM-006`. Hai lịch hẹn trùng đã được nhân sự tiếp nhận kiểm tra và giữ một lịch hợp lệ; chỉ có một lượt khám và một bộ dòng dịch vụ bên dưới.

Một hồ sơ cũ `P-OLD-006` đã được gộp sau phê duyệt xác minh định danh. Mã cũ còn trong bảng liên kết lưu vết. Yêu cầu không được gửi lần hai chỉ vì sự kiện gộp này.

Các dịch vụ dùng tên trung tính, không mô tả chỉ định lâm sàng:

| Dòng | Giá trị giả lập (VND) | Tình trạng ban đầu | Phần tạm thu giả lập đã gắn dòng |
|---|---:|---|---:|
| `SR-A` | 900.000 | Hiện hành | 300.000 |
| `SR-B` | 600.000 | Hiện hành | 100.000 |
| `SR-C` | 500.000 | Hiện hành | 200.000 |
| **Tổng** | **2.000.000** | | **600.000** |

`RC-SIM-006` ghi nhận đã tạm thu giả lập 600.000 VND. Tạm thu là dòng tiền chờ đối chiếu, không phải bằng chứng xác lập trách nhiệm cuối cùng của người bệnh. Ban đầu chưa có phân bổ được xác nhận cho bên nào; giá trị chờ phân bổ là 2.000.000 VND. Chưa có tiền nhận từ bên bảo lãnh giả lập `ORG-G-SIM`.

### 8.2. Diễn tiến và quyết định được phép

| Mốc trong kịch bản | Sự kiện giả lập | Cách hệ thống xử lý |
|---|---|---|
| `T+0` | Lập `G-SIM-006/v1`, bao gồm ba dòng, tổng 2.000.000 | Lưu ảnh chụp phạm vi, mã lần gửi và đầu mối phụ trách |
| `T+5` | Có xác nhận tiếp nhận | Đổi trục vận chuyển; không ghi đã được bảo lãnh |
| `T+20` | Có nhãn `PENDING_OPAQUE`, đã qua mốc rà soát nội bộ đầu tiên | Mở một việc theo dõi, giao chủ việc, đặt lần xem tiếp; lý do vẫn chưa rõ |
| `T+25` | `SR-C` được hủy theo quyết định nghiệp vụ giả lập đã duyệt; phần 200.000 đã tạm thu của dòng này có chứng từ hoàn giả lập | Lập điều chỉnh giảm 500.000; tạo và ghi nhận lần gửi giả lập `/v2` chỉ gồm A và B; lưu vết hoàn 200.000, không xóa phiếu thu cũ |
| `T+30` | `R-SIM-01` mang `DENIED_OPAQUE` nhưng tham chiếu `/v1` | Giữ vào lịch sử `/v1`; không áp nhãn từ chối cho `/v2` và không phục hồi dòng C |
| `T+40` | `R-SIM-02` mang `DENIED_OPAQUE` cho đúng `/v2`, không có lý do | Lưu phạm vi, giao rà soát; không tự chuyển 1.500.000 thành phần người bệnh chịu |
| `T+50` | Bộ dữ liệu cung cấp `R-SIM-03`, tham chiếu thay thế `R-SIM-02`, cùng phụ lục phân bổ giả lập đã được vai trò có thẩm quyền xác nhận | Người duyệt kiểm tra yêu cầu, phiên bản, các dòng và dấu nguồn trước khi ghi kết quả xác minh |
| `T+60` | Hoàn tất rà soát phản hồi thay thế và bàn giao tài chính | Đóng việc chậm/từ chối với bằng chứng; khoản tiền còn phải đối chiếu được quản lý riêng |

Phụ lục ở `T+50` là dữ kiện bổ sung do kịch bản cung cấp, không phải kết quả hệ thống tự tính từ nhãn từ chối. Bài không mô tả điều kiện xét duyệt hay cách yêu cầu một tổ chức bảo hiểm thật thay đổi quyết định. Nếu không có dữ kiện bổ sung này, việc vẫn mở với phần tài chính chưa xác định.

### 8.3. Đối chiếu sau khi hủy dịch vụ

Giả định chứng từ điều chỉnh và chứng từ hoàn đã được duyệt, ghi nhận thành công trong môi trường mô phỏng:

```text
Giá trị ban đầu                 = 2.000.000 VND
Giảm do hủy SR-C                =   500.000 VND
Giá trị dịch vụ hiện hành       = 1.500.000 VND

Tạm thu giả lập ban đầu         =   600.000 VND
Hoàn giả lập cho SR-C           =   200.000 VND
Tiền người bệnh thuần đang giữ  =   400.000 VND
```

Hủy 500.000 VND giá trị dịch vụ không có nghĩa phải hoàn 500.000 VND nếu mới tạm thu 200.000 VND cho dòng đó. Trong ca này, số hoàn 200.000 là dữ kiện chứng từ giả lập đã duyệt, không phải quy tắc hoàn áp dụng ngoài bài. Nếu giao dịch hoàn chưa được xác nhận thành công, phải hiển thị “hoàn đang xử lý” và chưa trừ nó khỏi tiền thuần thực tế.

Ở `T+40`, tổng còn chờ phân bổ là 1.500.000 VND. Tiền tạm thu thuần 400.000 VND được theo dõi riêng; không dùng phép trừ `1.500.000 - 400.000` để tự gán 1.100.000 VND thành khoản người bệnh nợ.

### 8.4. Phân bổ được xác nhận bằng dữ kiện mới

Phụ lục giả lập tại `T+50` xác nhận phân bổ để kiểm thử đối chiếu như sau:

| Dòng hiện hành | Tổng dòng | Bên bảo lãnh giả lập chịu | Người bệnh giả lập chịu | Chưa phân bổ |
|---|---:|---:|---:|---:|
| `SR-A` | 900.000 | 600.000 | 300.000 | 0 |
| `SR-B` | 600.000 | 200.000 | 400.000 | 0 |
| **Tổng VND** | **1.500.000** | **800.000** | **700.000** | **0** |

Cả hai cột chịu phí đều xuất phát từ dữ kiện được xác nhận trong bài. Không lấy số bị từ chối trừ tổng rồi tự gán phần còn lại cho người bệnh.

Tại `T+60`:

- Phần người bệnh theo phân bổ giả lập: 700.000; đã đối chiếu tiền thuần 400.000; còn 300.000.
- Phần bên bảo lãnh theo phân bổ giả lập: 800.000; tiền đã nhận là 0; còn 800.000.
- Tổng còn đối chiếu: 1.100.000 VND, bằng `300.000 + 800.000`.
- Tổng giá trị hiện hành: `400.000 + 1.100.000 = 1.500.000 VND`.

Số 800.000 là phân bổ được xác nhận của mô phỏng, không được ghi thành tiền đã nhận. Việc tạo khoản theo dõi tài chính trong bài chỉ xảy ra sau bước kiểm tra chứng từ và phân bổ có thẩm quyền, không do bộ đếm thời gian hoặc nhãn từ chối kích hoạt.

Nếu sau đó tại `T+90` bộ dữ liệu ghi nhận tiền của bên bảo lãnh giả lập đã được đối chiếu là 500.000 VND, kết quả mới là:

```text
Tiền thuần người bệnh             = 400.000 VND
Tiền bên bảo lãnh đã nhận         = 500.000 VND
Tổng tiền thuần đã nhận           = 900.000 VND
Còn theo dõi phía người bệnh      = 300.000 VND
Còn theo dõi phía bên bảo lãnh     = 300.000 VND
Tổng còn theo dõi                 = 600.000 VND
Kiểm tra                         = 900.000 + 600.000 = 1.500.000 VND
```

Không cộng thêm 800.000 tiền “được bảo lãnh” vào 900.000 tiền đã nhận. Không cộng giá trị `/v1` với `/v2`. Việc ngoại lệ đã đóng tại `T+60` và việc đối chiếu tiền tiếp tục sau đó là hai vòng đời khác nhau.

### 8.5. Nhánh điều chỉnh kết quả có lưu vết

Trong cùng lượt, `RES-A/v1` đã được thay bằng `RES-A/v2` qua quy trình sửa kết quả có thẩm quyền. Ca này chỉ xét liên kết tài liệu và không mô tả nội dung chuyên môn.

Nếu bằng chứng từng được gắn vào yêu cầu là `/v1`, đánh dấu quan hệ thay thế và giao rà soát xem tập tài liệu của yêu cầu có cần cập nhật theo phạm vi đã được duyệt hay không. Giữ bản cũ cho truy vết với quyền phù hợp, hiển thị rõ bản hiện hành và không tự gửi bản mới ra ngoài.

Sửa kết quả không tự đổi giá, không tự hoàn tiền và không tự chuyển phần bên bảo lãnh sang người bệnh. Nếu có thay đổi tài chính thực sự trong dữ liệu, phải có quyết định nghiệp vụ, phiên bản điều chỉnh và đối chiếu riêng. Đầu mối bảo lãnh không được sửa hoặc diễn giải lại nội dung chuyên môn.

### 8.6. Bộ đầu ra nghiệm thu của ca

Bảng sau là bản ghi bàn giao hoàn chỉnh tại `T+60`, được dựng từ diễn tiến và phân bổ ở trên. Các mã quyết định, bằng chứng và vai trò bên dưới được bổ sung làm định danh giả lập cho sản phẩm mẫu; chúng không chứng minh một phê duyệt ngoài đời.

| Thành phần đầu ra | Giá trị và căn cứ tại thời điểm bàn giao |
|---|---|
| Phạm vi hiện hành | `P-SIM-006`, `ENC-SIM-006`, `G-SIM-006/v2`; chỉ `SR-A`, `SR-B`; tổng 1.500.000 VND |
| Liên kết lịch sử | `P-OLD-006` liên kết hồ sơ hiện hành qua quyết định gộp đã duyệt; `/v1` và dòng C đã hủy vẫn tra cứu được theo quyền |
| Tiếp nhận và phản hồi | Bằng chứng tiếp nhận ở `T+5` thuộc `/v1`, không sao chép sang `/v2`; lưu bằng chứng phản hồi `/v2` ở `T+40` và `T+50` theo đúng loại sự kiện. Nhãn gốc của `R-SIM-02` vẫn là `DENIED_OPAQUE`, lý do chưa được cung cấp; kết quả rà soát hiện hành là `SCOPED_RESPONSE_VERIFIED` dựa trên `R-SIM-03` và phụ lục thay thế |
| Quyết định rà soát | `DEC-G006-01`, người duyệt giả lập `ROLE-REVIEW-01`, tại `T+60`; xác nhận đúng nguồn, phiên bản và hai dòng A/B; không áp dụng phản hồi `/v1` cho `/v2` |
| Công việc ngoại lệ | `TASK-G006-01 = RESOLVED`; lưu căn cứ `DEC-G006-01`, lịch sử chủ việc và biên nhận bàn giao cho kế toán; không xóa các lần chờ hoặc chuyển cấp |
| Phân bổ được xác nhận | Phụ lục của `R-SIM-03`: người bệnh 700.000; bên bảo lãnh 800.000; chưa phân bổ 0 VND |
| Chứng từ và tiền | Giữ `RC-SIM-006 = 600.000`; liên kết chứng từ hoàn thành công 200.000 cho C; tiền thuần người bệnh 400.000; tiền bên bảo lãnh đã nhận 0 VND |
| Việc tài chính tiếp nối | `FIN-G006-01`, chủ việc `ROLE-ACCOUNT-01` đã nhận bàn giao ở `T+60`, lần kiểm tra mô phỏng tiếp theo `T+90`; còn theo dõi người bệnh 300.000 và bên bảo lãnh 800.000 VND theo phân bổ, không phải lệnh thu tiền |
| Bằng chứng kết quả có phiên bản | Giữ liên kết `RES-A/v1` đã dùng và quan hệ thay thế bởi `/v2`; công việc rà soát tập tài liệu có chủ riêng nếu chưa xong, không chia sẻ bản mới tự động |
| Ranh giới tác động | Không tạo lệnh liên hệ, gửi hồ sơ, thu/hoàn thật; không đổi lịch, luồng chăm sóc hoặc nội dung kết quả do nhãn bảo lãnh |

Nếu nhánh 8.5 đang mở tại `T+60`, chỉ được đóng **việc chậm/từ chối** sau khi đã bàn giao việc rà soát bằng chứng có người nhận và lần kiểm tra tiếp; không đánh dấu toàn bộ hồ sơ đã hoàn tất. Sự kiện tiền 500.000 tại `T+90` cập nhật việc tài chính và lưu vết riêng, không sửa nội dung kết luận ở `T+60`.

### 8.7. Điểm thiết kế và tiêu chí chấp nhận

1. **Ảnh chụp phạm vi theo phiên bản:** `/v2` chỉ gồm A/B để phản hồi muộn cho `/v1` không làm sống lại C. Quan hệ thay thế giữ khả năng tái dựng yêu cầu cũ mà không cộng cả hai phiên bản.
2. **Nhãn gốc khác kết luận rà soát:** Giữ nguyên nhãn và lý do thiếu của `R-SIM-02`; quyết định mới tham chiếu `R-SIM-03` thay vì sửa phản hồi cũ thành một thông điệp thuận lợi hơn.
3. **Phân bổ khác dòng tiền:** Hai nhóm 700.000/800.000 đến từ phụ lục đã xác nhận; 400.000 đến từ chứng từ thu/hoàn. Việc tách này ngăn báo cáo “đã thu 800.000” khi chưa nhận tiền bên bảo lãnh.
4. **Hai vòng đời có bàn giao rõ:** Ngoại lệ có thể đóng trước việc đối chiếu tiền, nhưng chỉ khi công việc tiếp nối có người nhận và mốc xem tiếp. Điều này ngăn đóng việc để che phần chưa xong.

| Mã | Given – Đầu vào giả lập | When – Sự kiện kiểm thử | Then – Kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | `/v2` đang hiện hành, C đã hủy | Nhận `R-SIM-01` cho `/v1` | Lưu phản hồi ở lịch sử `/v1`; không đổi phân bổ `/v2`, không khôi phục C |
| AC-02 | `/v2` còn chờ phân bổ 1.500.000 | Nhận `DENIED_OPAQUE` không có lý do | Giữ lý do chưa được cung cấp, tạo hoặc cập nhật việc có chủ; phần chưa phân bổ không thành nợ tự động; luồng chăm sóc không bị chặn |
| AC-03 | Đã xử lý một phản hồi có mã nguồn và dấu nội dung xác định | Phát lại đúng thông điệp đó | Ghi nhận lần tiếp nhận lại, không tạo quyết định, việc còn mở cùng loại hoặc phân bổ lần hai |
| AC-04 | Có `R-SIM-03`, phụ lục và người duyệt đúng quyền | Hoàn tất kiểm tra nguồn, phạm vi và quan hệ thay thế | Lưu `DEC-G006-01`, phân bổ 700.000/800.000; tiền đã nhận từ bên bảo lãnh vẫn 0 tại `T+60`; bàn giao tài chính có người nhận |
| AC-05 | Hoàn 200.000 cho C mới đang xử lý, chưa xác nhận thành công | Chốt bảng tiền tại mốc này | Tiền thực đang giữ vẫn 600.000; 200.000 hoàn đang xử lý hiển thị riêng, chưa báo tiền thuần thực giữ là 400.000; phân bổ không bị sửa theo trạng thái hoàn |
| AC-06 | Người tiếp nhận chỉ có quyền tóm tắt; kết quả `/v2` vừa thay `/v1` | Người đó yêu cầu tải toàn bộ tập bằng chứng | Không cung cấp tài liệu vượt quyền; lưu quyết định truy cập; giao rà soát tài liệu cho vai trò được cấp quyền, không tự gửi kết quả mới |

Nhánh AC-05 là biến thể của ca để kiểm thử trạng thái hoàn, không cộng gộp với nhánh hoàn thành công trong bảng tiền 8.3–8.4. Các tiêu chí chỉ được chạy trên dữ liệu mô phỏng, không nối đến dịch vụ hay tổ chức thật.

## 9. Điều kiện kết thúc và mở lại việc

Việc theo dõi chậm/từ chối chỉ được kết thúc trong mô hình khi:

- Đã xác định phản hồi liên quan phiên bản và dòng nào, hoặc có kết luận có thẩm quyền về việc không áp dụng phản hồi đó.
- Đã ghi phần được xác nhận và phần còn chưa rõ; không che phần chưa rõ bằng một quyết định tài chính tự sinh.
- Mỗi phần còn mở đã có công việc tiếp nối, người nhận và lần kiểm tra tiếp theo.
- Nếu có ảnh hưởng phân bổ, đã bàn giao được cho vai trò tài chính với bằng chứng, không chỉ gửi một thông báo không người nhận.
- Có mã quyết định, người xử lý, người duyệt khi cần và lịch sử trạng thái đầy đủ.

Nhận một phản hồi mới chỉ là sự kiện đầu vào, chưa đủ để đóng việc. Chuyển ca hoặc chuyển cấp cũng không phải kết thúc.

Mở lại việc hoặc tạo việc liên quan khi có phản hồi thay thế, phát hiện nhầm định danh/lượt khám, thay đổi phạm vi dịch vụ, hoặc tập bằng chứng bị thay thế. Không xóa kết luận cũ; ghi quyết định mới với quan hệ đến quyết định trước. Các chứng từ đã phát sinh chỉ được điều chỉnh bằng quy trình tương ứng, không sửa ngược lịch sử.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả vận hành | Cách sửa trong mô hình |
|---|---|---|
| Quá mốc chờ thì đổi thành từ chối | Biến thiếu thông tin thành quyết định không có căn cứ | Giữ trạng thái chờ, tạo/chuyển cấp việc nội bộ |
| Gặp từ chối thì thu phần còn lại từ người bệnh | Gán trách nhiệm tài chính chưa được xác nhận | Giữ phần chưa phân bổ và chuyển rà soát có thẩm quyền |
| Khóa lượt, kết quả hoặc luồng chăm sóc theo nhãn bảo lãnh | Trộn ngoại lệ tài chính với quyết định chuyên môn | Tách luồng; không tạo điều kiện chặn chăm sóc tự động |
| Mọi phản hồi đều tìm theo mã người bệnh | Áp nhầm sang lượt hay yêu cầu khác | Đối chiếu yêu cầu, phiên bản, lượt và từng dòng |
| Bản đến cuối ghi đè toàn bộ | Phản hồi cũ đến muộn làm mất quyết định mới | Lưu thứ tự phát hành/tiếp nhận và quan hệ thay thế; xử lý xung đột |
| Gửi lại khi chưa rõ lần trước đã nhận chưa | Tạo yêu cầu trùng, khó đối chiếu | Theo dõi mã lần gửi, đối chiếu và chống xử lý lặp |
| Gộp hồ sơ thì gộp luôn các khoản thu | Mất nguồn gốc, tính hai lần hoặc gán sai người | Quyết định gộp riêng, giữ định danh gốc và đối chiếu từng chứng từ |
| Hủy lịch hẹn là tự hoàn toàn bộ viện phí | Không xét dịch vụ thực tế và tiền đã thu | Kiểm tra từng đối tượng; hoàn theo chứng từ giả lập được duyệt |
| Sửa kết quả rồi thay luôn tài liệu đã gửi | Không biết quyết định cũ dựa trên bằng chứng nào | Giữ phiên bản và dấu vết công bố/chia sẻ; rà soát quyền trước mọi lần chia sẻ |
| Được bảo lãnh là đã thu tiền | Báo cáo quỹ và khoản còn theo dõi sai | Tách phân bổ, khoản theo dõi và dòng tiền |
| Đóng việc để làm đẹp số liệu | Ngoại lệ bị thất lạc giữa các ca | Điều kiện đóng có bằng chứng và việc bàn giao có người nhận |

## 10. Chỉ số phục vụ quản lý hàng đợi

Chỉ số nên phản ánh tình trạng công việc, không phán đoán quyền lợi bảo hiểm:

- Số yêu cầu chưa có xác nhận tiếp nhận, tách khỏi số đã tiếp nhận nhưng chưa có phản hồi nghiệp vụ.
- Số việc `PENDING_OPAQUE` và `DENIED_OPAQUE` theo phiên bản hiện hành; giữ riêng các phản hồi lịch sử.
- Số việc chưa có chủ, quá lần kiểm tra tiếp theo hoặc bàn giao chưa được nhận.
- Tuổi yêu cầu và tuổi việc theo nhóm; ghi rõ cách tính, thời điểm chốt và quy tắc đối với việc mở lại.
- Số phản hồi trùng, sai phiên bản, không đủ tham chiếu hoặc có xung đột.
- Giá trị chưa phân bổ, phân bổ đã xác nhận và tiền đã nhận trong ba nhóm riêng, không dùng chúng thay cho nhau.

Ví dụ, “10 việc từ chối mơ hồ” không đồng nghĩa “10 người bệnh có nợ mới”. “Đã nhận 80% phản hồi” cũng không có nghĩa “đã thu 80% tiền”. Khi báo cáo số liệu theo dòng dịch vụ, không trộn mẫu số với số yêu cầu hoặc số người bệnh.

## Bài thực hành

Bốn bài dưới đây là bốn bộ dữ liệu giả lập độc lập, không cộng tiền hoặc ghép lịch sử giữa các bài. Chỉ thiết kế và kiểm tra bản ghi trên giấy hoặc trong vùng mô phỏng; không liên hệ, gửi tài liệu hoặc thao tác tiền thật.

### Bài 1. Tách trạng thái và giao việc còn thiếu chủ

**Đầu vào:** `G-B01/v3` có tổng hiện hành 1.200.000 VND, chưa có phân bổ được xác nhận. Đã tạm thu giả lập 250.000 VND, không có hoàn. Lần gửi ở `T+0` có xác nhận tiếp nhận đúng phiên bản ở `T+3`. Phản hồi ở `T+8` mang `PENDING_OPAQUE`, không có lý do. Việc `TASK-B01` được mở ở `T+15`, chưa có người nhận, lần kiểm tra là `T+15`; hiện tại `T+20`. Quy tắc nội bộ của bộ dữ liệu chỉ định vai trò dự phòng `ROLE-B01` nhận việc và đặt lần kiểm tra mới `T+30`.

**Yêu cầu đầu ra:** Lập một bảng tách vận chuyển, phản hồi, công việc, phân bổ và dòng tiền; bổ sung chủ việc/lần kiểm tra. Tính tuổi yêu cầu và tuổi việc; chỉ ra hai thay đổi không được tự phát sinh do đã quá mốc kiểm tra.

### Bài 2. Phản hồi cũ, phát lại và xung đột

**Đầu vào:** `G-B02/v1` có X = 400.000 và Y = 300.000 VND. `/v2` hiện hành chỉ có X sau khi Y được hủy qua quyết định đã duyệt; phân bổ X vẫn chưa xác định. Cả bốn lần nhận dưới đây đều từ nguồn mô phỏng `SRC-B02` và chưa có quyết định phân bổ nào:

| Lần nhận | Mã thông điệp | Tham chiếu | Nhãn và dấu kiểm tra nội dung |
|---|---|---|---|
| E1 | `R-OLD` | `/v1`, X/Y | `DENIED_OPAQUE`, `H-OLD` |
| E2 | `R-CUR` | `/v2`, X | `PENDING_OPAQUE`, `H-CUR` |
| E3 | `R-CUR` | `/v2`, X | Giống hệt E2, `H-CUR` |
| E4 | `R-CUR` | `/v2`, X | Nội dung khác E2, `H-DIFF`; chưa có quan hệ thay thế được xác nhận |

**Yêu cầu đầu ra:** Viết bảng xử lý cho E1–E4 gồm phạm vi lưu, tác động được phép và việc cần mở/cập nhật. Nêu giá trị hiện hành/chưa phân bổ sau E4 và bằng chứng phải giữ để người rà soát giải quyết xung đột. Không tự chọn bản thắng.

### Bài 3. Đối chiếu sau hủy và nhận tiền một phần

**Đầu vào:** `G-B03/v1` có A = 800.000, B = 400.000, C = 300.000 VND. Tạm thu đã đối chiếu theo từng dòng lần lượt 200.000, 100.000, 100.000 VND. C bị hủy qua quyết định đã duyệt; chứng từ hoàn 100.000 cho C đã thành công. `/v2` chỉ gồm A/B. Phụ lục giả lập được người đúng quyền xác nhận quy định: A chia bên bảo lãnh 500.000, người bệnh 300.000; B chia bên bảo lãnh 100.000, người bệnh 300.000. Tiền bên bảo lãnh đã nhận và đối chiếu là 250.000 VND; tiền thuần người bệnh đã gắn A/B là 300.000 VND. Không có điều chỉnh khác.

**Yêu cầu đầu ra:** Lập bảng giá trị hiện hành, phân bổ hai bên, tiền đã nhận, phần còn theo dõi của mỗi bên và phương trình kiểm tra tổng. Với biến thể độc lập “hoàn 100.000 mới đang xử lý”, nêu cách hiển thị khoản này mà không coi hoàn đã thành công hoặc tự phân bổ tiền của C sang A/B.

### Bài 4. Bằng chứng thay phiên bản và quyền đóng việc

**Đầu vào:** `G-B04/v2` nhận `DENIED_OPAQUE`, lý do chưa được cung cấp; có chủ việc `ROLE-G04`, chưa có phụ lục phân bổ hoặc kết luận rà soát. Người bệnh/lượt đã được liên kết đúng. `RES-B04/v1` từng là bằng chứng kèm yêu cầu; kết quả nay được thay bằng `/v2` qua quy trình chuyên môn đã duyệt, không có thay đổi phí trong bộ dữ liệu. Tiếp nhận chỉ được xem tóm tắt, đầu mối bảo lãnh được xem tài liệu trong phạm vi được giao, người duyệt nghiệp vụ xác nhận phạm vi, kế toán chỉ nhận phân bổ/chứng từ đã duyệt. Việc kiểm tra tập tài liệu chưa có người nhận. Quản lý hàng đợi đề nghị “đóng việc và tải toàn bộ kết quả cho tiếp nhận để đỡ chờ”; đây chỉ là tình huống cần đánh giá, không phải quyền phê duyệt.

**Yêu cầu đầu ra:** Viết quyết định giữ mở hay đóng việc kèm lý do; lập bảng bốn vai trò trên với dữ liệu được xem/hành động được phép; đề xuất việc rà soát bằng chứng có chủ và mốc kiểm tra mô phỏng cụ thể. Viết ba tiêu chí Given–When–Then về truy cập, phiên bản tài liệu và bảo vệ phân bổ/luồng chăm sóc. Không diễn giải nội dung kết quả hoặc tự chia sẻ tài liệu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng cần giữ đúng các lớp sau:

| Lớp | Kết quả |
|---|---|
| Vận chuyển | `RECEIPT_CONFIRMED` cho `/v3`, căn cứ xác nhận ở `T+3` |
| Phản hồi | `PENDING_OPAQUE`; lý do chưa được cung cấp, không ghi “từ chối” |
| Công việc | Giữ `TASK-B01`, ghi sự kiện quá mốc/điều phối nhận việc; `ROLE-B01` nhận, `nextReviewAt = T+30`; nếu đã nhận thì `OWNED`, lịch sử thiếu chủ vẫn còn |
| Phân bổ | 1.200.000 VND chưa phân bổ, không tự gán cho bên nào |
| Dòng tiền | Tạm thu thuần 250.000 VND, theo dõi riêng với phân bổ |

Tuổi yêu cầu là 20 phút mô phỏng, tuổi việc là 5 phút. Đổi chủ không làm hai tuổi này về 0. Quá mốc không được tự tạo khoản người bệnh phải trả hoặc chặn chăm sóc; mốc chỉ làm phát sinh điều phối công việc, không cung cấp bằng chứng tài chính.

**Bài 2.**

| Lần nhận | Kết quả xử lý |
|---|---|
| E1 | Lưu lịch sử `/v1` với X/Y; không gán nhãn cho `/v2` hoặc phục hồi Y; ghi kết quả kiểm tra phạm vi cũ |
| E2 | Lưu phản hồi `/v2` cho X; mở/cập nhật việc chờ có chủ và lần xem tiếp; lý do vẫn chưa rõ |
| E3 | Lưu dấu tiếp nhận phát lại gắn E2; không tạo quyết định, phân bổ hoặc việc chờ cùng loại lần hai |
| E4 | Giữ cả nội dung `H-CUR` và `H-DIFF`, ghi xung đột cùng mã trong cùng nguồn; mở việc xác minh xung đột liên quan hoặc cập nhật việc đó nếu đã có, không ghi đè E2 |

Giá trị hiện hành vẫn 400.000 VND và chưa phân bổ vẫn 400.000 VND. Bộ bằng chứng phải có nguồn, mã thông điệp, tham chiếu phiên bản/dòng, nội dung nhận từng lần, dấu kiểm tra, thời điểm phát hành nếu có và tiếp nhận, quan hệ thay thế chưa được xác minh cùng kết luận của người rà soát về sau. Chỉ dấu nội dung khác nhau chưa chỉ ra bản nào đúng hoặc thay thế bản nào.

**Bài 3.** Giá trị ban đầu 1.500.000, giảm C 300.000, hiện hành 1.200.000 VND. Tổng tạm thu ban đầu 400.000, hoàn thành công 100.000, còn thuần 300.000 VND từ người bệnh, khớp tiền đã gắn A/B.

| Bên theo phân bổ giả lập | Được xác nhận chịu | Tiền đã đối chiếu | Còn theo dõi |
|---|---:|---:|---:|
| Người bệnh | 600.000 | 300.000 | 300.000 |
| Bên bảo lãnh | 600.000 | 250.000 | 350.000 |
| **Tổng VND** | **1.200.000** | **550.000** | **650.000** |

Kiểm tra: `1.200.000 = 600.000 + 600.000 = 550.000 + 650.000`. Chưa phân bổ bằng 0 vì phụ lục đã xác nhận toàn bộ A/B. Đây là đối chiếu dữ kiện đề cho, không phải lệnh thu phần còn lại.

Trong biến thể hoàn đang xử lý, tiền thực đang giữ từ người bệnh còn 400.000 VND, trong đó 300.000 đã gắn A/B và 100.000 của C chờ hoàn hiển thị riêng. Không báo tiền thực giữ là 300.000 trước khi hoàn được xác nhận; không dùng 100.000 của C để giảm phần còn theo dõi A/B khi chưa có quyết định phân bổ lại. Khoản chờ hoàn khác với phần giá trị dịch vụ hiện hành, nên không cộng toàn bộ tiền giữ với khoản còn theo dõi rồi buộc nó bằng 1.200.000.

**Bài 4.** Giữ mở việc từ chối/rà soát: chưa có kết luận đủ phạm vi, chưa có căn cứ phân bổ và nhánh bằng chứng chưa được nhận. Đề nghị của quản lý hàng đợi không thay thế quyền duyệt và không cấp thêm quyền xem.

| Vai trò | Quyền phù hợp với dữ kiện bài |
|---|---|
| Tiếp nhận | Xem tóm tắt trạng thái và liên kết đã được giao, không tải toàn bộ kết quả |
| Đầu mối bảo lãnh | Xem tài liệu thuộc đúng yêu cầu được giao; nhận việc rà soát tập bằng chứng, không sửa kết quả hoặc tự gửi ra ngoài |
| Người duyệt nghiệp vụ | Xác nhận phạm vi/tập tài liệu và lưu quyết định theo quyền, không viết lại phản hồi gốc |
| Kế toán | Xem phần phân bổ/chứng từ đã duyệt được bàn giao, không tự lấp phần phân bổ còn thiếu bằng nợ người bệnh |

Ví dụ đầu việc: `TASK-B04-EVID`, chủ nhận giả lập `ROLE-G04` trong vai đầu mối đã được cấp phạm vi, `nextReviewAt = T+30` của bài 4; bước duyệt giao người duyệt nghiệp vụ. Mốc này là lựa chọn thiết kế cho mô phỏng, không phải hạn của một tổ chức bảo lãnh thật. Giữ `/v1`, quan hệ bị thay bởi `/v2`, người/phê duyệt thay thế và lịch sử dùng tài liệu; chỉ xem xét cập nhật tập bằng chứng theo quyền, không tự công bố bản mới.

- **Truy cập:** Given tiếp nhận chỉ có quyền tóm tắt, When yêu cầu tải toàn bộ kết quả, Then không trả dữ liệu vượt quyền và lưu quyết định truy cập vì vai trò chưa được cấp phạm vi đó.
- **Phiên bản:** Given `/v1` từng được dùng và `/v2` đã thay, When tạo việc rà soát bằng chứng, Then giữ cả liên kết lịch sử và người nhận/lần xem tiếp; không tự gửi `/v2` vì thay tài liệu cần kiểm soát phạm vi riêng.
- **Tác động:** Given chỉ có nhãn từ chối mơ hồ và không thay phí, When nhắc việc quá mốc, Then chỉ cập nhật điều phối, giữ phần phân bổ chưa xác định và luồng chăm sóc không bị chặn vì chưa có căn cứ cho quyết định tài chính/chuyên môn.

</details>

## Câu hỏi tự kiểm tra

1. Xác nhận tiếp nhận thông điệp khác xác minh phản hồi theo phạm vi ở điểm nào?
2. Vì sao `DENIED_OPAQUE` không đủ để tự điền lý do từ chối hoặc khoản người bệnh chịu?
3. Một việc ngoại lệ đã `RESOLVED` nhưng tiền bên bảo lãnh chưa nhận đủ có luôn mâu thuẫn không? Cần kiểm tra gì?
4. Gộp hồ sơ người bệnh được phê duyệt có cho phép sửa mã gốc trên mọi phản hồi cũ và cộng gộp mọi phiếu thu không? Vì sao?
5. Khi kết quả `/v2` thay `/v1`, vì sao không tự cập nhật tài liệu đã chia sẻ hoặc thay đổi viện phí?
6. Trong tài liệu FHIR R4, `ClaimResponse.outcome = complete` có đủ để kết luận đã bảo lãnh toàn bộ và đã nhận tiền không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tiếp nhận xác nhận một lần gửi đã được ghi nhận; xác minh phản hồi cần đối chiếu nguồn, yêu cầu, phiên bản và dòng rồi lưu kết luận có thẩm quyền. Bằng chứng lớp thứ nhất không chứng minh mọi nội dung đã được chấp thuận.
2. Nhãn chỉ phản ánh điều bộ dữ liệu cung cấp, còn lý do và phân bổ chưa có bằng chứng. Tự điền sẽ biến dữ liệu thiếu thành quyết định; phải giữ “chưa được cung cấp/chưa xác định” và giao rà soát.
3. Không luôn mâu thuẫn vì công việc ngoại lệ và đối chiếu tiền có vòng đời riêng. Cần kiểm tra kết luận đủ phạm vi, căn cứ đóng, phần còn mở và biên nhận bàn giao việc tài chính có chủ/lần kiểm tra, thay vì chỉ nhìn trạng thái đóng.
4. Không. Quyết định gộp cung cấp quan hệ định danh được xác minh, không làm các giao dịch cũ trở thành một giao dịch. Giữ mã gốc, liên kết lượt/yêu cầu và đối chiếu từng chứng từ để tránh mất truy vết hoặc tính lặp.
5. Tài liệu đã dùng thuộc một thời điểm và phạm vi truy cập cụ thể, cần giữ để tái dựng quyết định. Phiên bản kết quả mới chỉ kích hoạt rà soát bằng chứng theo quyền; giá, hoàn tiền hay phân bổ cần căn cứ điều chỉnh riêng, không phát sinh từ việc sửa kết quả.
6. Không. `complete` nói về việc xử lý đánh giá yêu cầu đã hoàn tất, không khẳng định mọi dòng đều được chấp thuận hoặc tiền đã về. Cần xem nội dung theo dòng, phạm vi và dữ kiện phân bổ, đồng thời đối chiếu dòng tiền độc lập. Tra mục `ClaimResponse.outcome` trong nguồn HL7 cuối bài.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi phản hồi mẫu có nguồn, mã thông điệp và liên kết đúng yêu cầu/phiên bản/dòng; trường thiếu được biểu thị rõ thay vì tự đoán.
- [ ] Tách được vận chuyển, nhãn phản hồi gốc, kết luận rà soát, công việc nội bộ, phân bổ và dòng tiền trên sản phẩm đầu ra.
- [ ] Mỗi việc đang mở có chủ nhận hoặc hàng đợi thiếu chủ rõ ràng, lần kiểm tra tiếp và lịch sử bàn giao; đổi chủ không đặt lại tuổi yêu cầu.
- [ ] Mốc rà soát chỉ điều phối công việc; kiểm thử không tự tạo từ chối, nợ người bệnh hoặc điều kiện chặn chăm sóc khi quá mốc.
- [ ] Nhánh phản hồi cũ, phát lại cùng nội dung và cùng mã khác nội dung đều có kết quả kiểm thử, không cộng lặp hoặc ghi đè âm thầm.
- [ ] Dòng hủy và phiên bản yêu cầu cũ vẫn có lưu vết; chỉ tổng hợp một phạm vi hiện hành và giữ căn cứ điều chỉnh/hoàn riêng.
- [ ] Mọi số từng bên chịu truy được về phân bổ giả lập đã xác nhận; phần chưa phân bổ không bị thay bằng khoản một bên phải trả.
- [ ] Bảng tiền phân biệt tạm thu, hoàn đang xử lý, hoàn thành công và tiền đã nhận từ bên bảo lãnh; phương trình đối chiếu nêu đúng phạm vi.
- [ ] Gộp hồ sơ/lịch hẹn trùng không tạo thêm yêu cầu hoặc gộp tiền tự động; kết quả thay phiên bản không tự đổi phí hay chia sẻ tài liệu.
- [ ] Ma trận quyền và dấu vết truy cập bảo vệ tập bằng chứng; đóng việc có căn cứ và biên nhận cho mọi công việc tiếp nối còn mở.
- [ ] Cả 4 bài thực hành và 6 câu tự kiểm có đáp án khớp trong thẻ ẩn; nguồn chính thống cuối bài không được trình bày thành quy tắc quyền lợi thực tế.
- [ ] Toàn bộ dữ liệu và thao tác là mô phỏng, không có liên hệ, gửi hồ sơ, thu/hoàn thật hoặc hướng dẫn chẩn đoán/điều trị.

## Ghi nhớ

Kết quả mong muốn của quy trình là mọi phản hồi chậm, mơ hồ hoặc từ chối đều có đúng phạm vi, người chịu trách nhiệm và dấu vết xử lý. Khi chưa đủ dữ kiện, hệ thống phải thể hiện trung thực phần chưa xác định, thay vì tự quyết định quyền lợi, trách nhiệm tài chính hay việc chăm sóc của người bệnh.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ cách tách lớp dữ liệu, không quy định điều kiện bảo lãnh, thời hạn xử lý hay phần viện phí thực tế của một cơ sở tại Việt Nam. Mô hình nhãn, phân quyền, mốc thời gian và các phép tính trong bài là thiết kế học tập, không phải ánh xạ chuẩn đã được chứng nhận.

- **HL7 FHIR R4, ClaimResponse:** `status` biểu diễn trạng thái tài nguyên; `outcome` mô tả kết quả xử lý tổng thể với các mã như `queued`, `complete`, `error`, `partial`. Vì vậy, không ánh xạ đơn giản `complete` thành “được bảo lãnh toàn bộ” hoặc `error` thành “người bệnh phải trả”. Nội dung phản hồi và phạm vi cần được đối chiếu riêng. [Định nghĩa chính thức ClaimResponse](https://hl7.org/fhir/R4/claimresponse-definitions.html).
- **HL7 FHIR R4, Task:** Có các trường tách trạng thái công việc, lý do trạng thái và sắc thái nghiệp vụ qua `status`, `statusReason`, `businessStatus`. Đây là cơ sở tham khảo cho việc giữ riêng hàng đợi xử lý và nhãn phản hồi; không có nghĩa các nhãn nội bộ trong bài là mã FHIR. [Định nghĩa chính thức Task](https://hl7.org/fhir/R4/task-definitions.html).
- **HL7 FHIR R4, AuditEvent:** Mô tả bản ghi sự kiện phục vụ nhật ký an toàn thông tin. Thiết kế của bài vận dụng ý tưởng ghi dấu tác nhân, hành động và đối tượng, đồng thời giữ quyết định nghiệp vụ có bằng chứng riêng. Nhật ký truy cập không thay cho chứng từ thu/hoàn hay hồ sơ phê duyệt. [Tài liệu chính thức AuditEvent](https://hl7.org/fhir/R4/auditevent.html).


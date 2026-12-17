# Mở lại lượt khám đã kết thúc và giới hạn phần được chỉnh sửa

> **Trọng tâm bài học:** Thiết kế việc mở lại một phần công việc của lượt đã kết thúc bằng quyền gắn với đúng đối tượng, trường, thao tác và thời hạn. **Nguyên tắc cốt lõi:** Mỗi lần can thiệp phải giữ được bằng chứng trước/sau, không tự mở quyền sửa kết quả hoặc chứng từ tiền, và không biến việc hành chính thành một lượt phục vụ mới.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại được yêu cầu sau kết thúc thành bổ sung, mở lại giới hạn, nhu cầu mới hoặc luồng chuyên trách, kèm lý do và người quyết định.
2. Lập được một quyền mở lại có mã lượt, mã tác vụ, danh sách trường/thao tác, người thực hiện và thời điểm hết hiệu lực cụ thể.
3. Đặc tả được điều kiện lưu, từ chối và đóng lại để chặn trường ngoài phạm vi, quyền hết hạn, quyền bị thu hồi và ghi đồng thời.
4. Dựng được chuỗi bằng chứng từ lần đóng gốc đến lần đóng lại, giữ riêng phiên bản kết quả và lịch sử chứng từ.
5. Tính được phí thuần, trách nhiệm từng bên, tiền thuần và khoản còn xử lý khi hủy một dịch vụ đã thu tiền.
6. Viết được tiêu chí chấp nhận chứng minh mở lại không tạo trùng lịch, trùng lượt hoặc tự gộp hồ sơ nghi trùng.

## 1. Vì sao “mở lại” phải là một nghiệp vụ có kiểm soát?

Một lượt khám đã kết thúc vẫn có thể phát sinh việc cần xử lý: bổ sung bằng chứng bàn giao, sửa một thông tin hành chính nhập nhầm, tiếp nhận yêu cầu điều chỉnh kết quả hoặc hủy một dịch vụ đã thu tiền. Nếu hệ thống giải quyết tất cả bằng nút **Mở lại và cho phép sửa toàn bộ**, người dùng có thể vô tình đổi người bệnh, thay nội dung đã phát hành hoặc làm sai số phải thu mà không còn thấy dữ liệu trước đó.

Bài học này xem xét nghiệp vụ của cơ sở y tế từ góc nhìn phân tích hệ thống: chọn đúng luồng xử lý sau kết thúc, phê duyệt quyền sửa có phạm vi, lưu bằng chứng và đóng lại phần việc được mở. Không bàn về điều kiện chuyên môn để tiếp tục khám, chỉ định hay điều trị.

Toàn bộ mã định danh, thời điểm, chức danh, số tiền và thời hạn cấp quyền trong ví dụ đều là **giả lập để kiểm thử thiết kế**, không phải quy định pháp luật, quy tắc bảo hiểm hoặc chính sách áp dụng cho một cơ sở cụ thể. Kiến thức BA nền tảng không được trình bày lại; trọng tâm là ranh giới giữa các đối tượng và bộ phận trong vận hành y tế.

Kết quả cần đạt của thiết kế là trả lời được bốn câu hỏi:

1. Vì sao cần can thiệp vào một lượt đã kết thúc, và có thật sự phải mở lại không?
2. Ai được sửa đối tượng nào, trường nào, bằng thao tác nào, trong thời gian nào?
3. Dữ liệu, kết quả và chứng từ trước can thiệp được giữ lại, truy xuất và đối chiếu thế nào?
4. Phần việc mở lại đã kết thúc chưa, còn nhánh kết quả hoặc tài chính nào đang chờ riêng?

## 2. Xác định đúng đối tượng trước khi mở quyền

“Lượt khám đã đóng” thường chỉ là nhãn tổng hợp trên giao diện. Bên dưới có nhiều đối tượng với chủ sở hữu và vòng đời khác nhau.

| Đối tượng | Vai trò trong nghiệp vụ | Mở lại lượt có được tự động sửa không? |
|---|---|---|
| Hồ sơ người bệnh | Định danh người nhận dịch vụ, thông tin hành chính và liên kết định danh | Không. Thay đổi định danh hoặc gộp trùng thuộc luồng quản lý hồ sơ |
| Lịch hẹn | Cam kết về khung giờ, địa điểm, nguồn lực trước tiếp nhận | Không. Mở lại lượt không tự tạo, khôi phục hay dời lịch |
| Lượt khám | Ghi nhận một tương tác phục vụ và các liên kết tác nghiệp | Chỉ các phần được yêu cầu, duyệt và còn hiệu lực |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu có mã riêng, người yêu cầu, trạng thái thực hiện | Không. Việc tạo, hủy hay sửa đi qua quyền và quy trình dịch vụ riêng |
| Kết quả/tài liệu đã phát hành | Sản phẩm có tác giả, phiên bản và lịch sử phát hành | Không. Điều chỉnh phải đi qua quy trình quản lý kết quả/tài liệu |
| Chứng từ tính phí, thu, hoàn tiền | Bằng chứng về nghĩa vụ và giao dịch tài chính | Không. Hủy dịch vụ, điều chỉnh phải thu và hoàn tiền là các bước riêng |
| Tác vụ bàn giao | Công việc của một bộ phận, người nhận và bằng chứng hoàn tất | Có thể nằm trong phạm vi mở lại hẹp được duyệt |

Một quyền `sửa lượt khám` quá rộng không nói rõ được các ranh giới này. BA cần chuyển nó thành các quyền cụ thể như `hoàn tất tác vụ bàn giao HT-009`, `thêm phụ lục hành chính` hoặc `gửi yêu cầu điều chỉnh kết quả`. Quyền gửi yêu cầu không đồng nghĩa quyền thực hiện hoặc phê duyệt yêu cầu đó.

## 3. Phân biệt bổ sung, mở lại và nhu cầu mới

### 3.1. Bổ sung sau kết thúc

Dùng khi cần thêm thông tin về sự kiện đã xảy ra mà không khôi phục công việc đang thực hiện. Ví dụ: thêm xác nhận rằng biên bản bàn giao đã được tiếp nhận, kèm thời điểm thực tế và thời điểm nhập hệ thống.

Thiết kế phù hợp là một phụ lục có tác giả, lý do, liên kết tới bản gốc và thời điểm ghi nhận. Không thay bản gốc bằng văn bản “đã sửa cho đúng”. Nếu bổ sung thuộc tài liệu có cơ chế ký/phát hành riêng, người dùng vẫn phải theo cơ chế đó.

### 3.2. Mở lại có giới hạn

Dùng khi một phần công việc thuộc chính lượt cũ còn phải được thực hiện lại hoặc hoàn tất và cơ sở cho phép mở cửa sổ xử lý có kiểm soát. Ví dụ: đóng tác nghiệp nhầm khi tác vụ bàn giao hành chính vẫn chưa hoàn tất.

Phải xác định trước:

- Công việc còn thiếu hoặc sai, và bằng chứng xác minh nó thuộc lượt cũ.
- Mã đối tượng, nhóm trường và thao tác được phép.
- Người chịu trách nhiệm, người duyệt, người thực hiện và người kiểm tra đóng lại.
- Thời hạn, điều kiện thu hồi quyền và ảnh hưởng tới các hệ thống khác.

Không dùng khoảng cách thời gian làm tiêu chí duy nhất. “Cùng ngày” không chứng minh hai yêu cầu là cùng một lượt; “khác ngày” cũng không tự chứng minh yêu cầu sửa dữ liệu cũ là nhu cầu mới.

### 3.3. Nhu cầu phục vụ mới

Nếu phát sinh một nhu cầu phục vụ độc lập sau khi tương tác trước đã hoàn thành, cần phân loại qua quy trình tiếp nhận để xác định lịch hẹn/lượt mới và liên kết tham chiếu phù hợp. Không tận dụng lượt cũ chỉ để tránh bước tiếp nhận, tránh kiểm tra trùng hoặc dùng lại mức giá cũ.

BA mô tả điểm giao cho bộ phận có thẩm quyền xác nhận phân loại nghiệp vụ. Bài học không đặt tiêu chí lâm sàng để quyết định người bệnh cần dịch vụ nào.

### 3.4. Sự cố ở đối tượng khác

| Yêu cầu sau kết thúc | Luồng ưu tiên | Điều không được suy ra |
|---|---|---|
| Thêm bằng chứng giao nhận đã diễn ra | Bổ sung có lưu dấu | Được sửa giờ kết thúc thực tế để khớp giờ nhập |
| Hoàn tất một tác vụ hành chính bị bỏ sót do đóng nhầm | Xét duyệt mở lại phạm vi tác vụ | Được sửa mọi trường trong lượt |
| Sửa tài liệu kết quả đã phát hành | Yêu cầu điều chỉnh, tạo phiên bản theo quyền của đơn vị phát hành | Người mở lượt được thay tệp kết quả cũ |
| Hủy dịch vụ đã thu tiền | Hủy nghiệp vụ dịch vụ, điều chỉnh phí, xử lý hoàn tiền có liên kết | Đã hủy là tiền đã được hoàn |
| Hai hồ sơ có dấu hiệu trùng | Xác minh định danh, phê duyệt gộp theo luồng riêng | Được đổi trực tiếp người bệnh của lượt để “gộp nhanh” |
| Có hai lịch cùng nguồn lực và thời gian | Xử lý xung đột lịch và thông báo tác nghiệp theo quy trình | Mở lại lượt sẽ tự xóa lịch trùng |
| Có nhu cầu phục vụ độc lập | Tiếp nhận và phân loại nhu cầu mới | Được tái dùng mã lượt cũ cho mọi lần phục vụ |

Khi thiếu bằng chứng, trạng thái đúng là **chờ làm rõ**, không phải tự cấp quyền rộng để người dùng thử sửa.

## 4. Không gom mọi trạng thái vào một cờ “đã đóng”

### 4.1. Các chiều trạng thái phải tách

Trong mô hình giả lập của bài, một lượt có thể đồng thời mang các trạng thái:

| Chiều trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| Tương tác phục vụ | Đã kết thúc | Sự kiện phục vụ được ghi nhận là đã kết thúc |
| Khóa tác nghiệp nội bộ | Đang mở lại có giới hạn | Có một yêu cầu được duyệt để xử lý phần việc xác định |
| Tác vụ bàn giao | Chờ hoàn tất | Công việc của bộ phận chưa đủ bằng chứng hoàn tất |
| Kết quả | Đã phát hành; có yêu cầu điều chỉnh đang chờ | Bản đã phát hành còn được quản lý theo quy trình riêng |
| Phí | Đã lập; có điều chỉnh đang chờ | Không phản ánh tiền đã nhận hoặc đã hoàn |
| Thanh toán | Đã thu một phần; hoàn đang chờ | Phản ánh các giao dịch tiền và nghĩa vụ liên quan |
| Tích hợp | Đang chờ xác nhận tiếp nhận | Chưa được coi là hệ thống nhận đã cập nhật |

Việc mở cửa sổ xử lý nội bộ không mặc nhiên làm người bệnh quay lại trạng thái đang được phục vụ, không xếp lại hàng đợi và không phát sinh thêm lượt trong báo cáo sản lượng.

### 4.2. Lưu ý khi tham chiếu FHIR

FHIR R4 có `Encounter.status`, trong đó có `finished`, và `statusHistory`. Tài liệu nêu rằng quy tắc nghiệp vụ nội bộ quyết định các chuyển trạng thái phù hợp. R4 không có mã trạng thái `reopened`; không được tự gán mã này vào trường có bộ mã bắt buộc. [HL7 FHIR R4: định nghĩa Encounter](https://hl7.org/fhir/R4/encounter-definitions.html).

Trong ví dụ của bài, mở lại chỉ nhằm xử lý tác vụ hành chính. Trạng thái tương tác vẫn là đã kết thúc; ứng dụng quản lý một trạng thái mở lại tác nghiệp riêng. Nếu triển khai cần thay đổi trạng thái tương tác thực, phải có đặc tả chuyển trạng thái và ánh xạ được chủ sở hữu nghiệp vụ, tích hợp thống nhất. Không lấy một chuyển trạng thái kỹ thuật làm bằng chứng rằng sự kiện phục vụ thực tế đã diễn ra.

`statusHistory` hỗ trợ lịch sử trạng thái, không thay cho toàn bộ nội dung thay đổi trường, nguồn gốc tài liệu, phê duyệt và nhật ký truy cập.

### 4.3. Vòng đời yêu cầu mở lại

```mermaid
flowchart TD
    A["Đề nghị can thiệp sau kết thúc"] --> B{"Phân loại yêu cầu"}
    B -->|Bổ sung có lưu dấu| C["Luồng bổ sung, không mở quyền rộng"]
    B -->|Nhu cầu mới| D["Tiếp nhận và kiểm tra lịch/lượt mới"]
    B -->|Kết quả, định danh hoặc tiền| E["Luồng chuyên trách có liên kết"]
    B -->|Cần mở lại phần việc cũ| F["Kiểm tra bằng chứng và tác động"]
    F --> G{"Đủ điều kiện và được duyệt?"}
    G -->|Không| H["Từ chối hoặc chờ làm rõ"]
    G -->|Có| I["Cấp quyền theo đối tượng, trường, thao tác, thời hạn"]
    I --> J["Thực hiện và lưu phiên bản, nhật ký"]
    J --> K{"Đủ bằng chứng đóng lại?"}
    K -->|Có| L["Đóng tác nghiệp, thu hồi quyền, đối chiếu liên kết"]
    K -->|Chưa| M["Giữ việc tồn đọng có người chịu trách nhiệm"]
    M -->|Quyền còn hiệu lực và đúng phạm vi| J
    I -->|Hết hạn hoặc bị thu hồi| N["Khóa ghi và ghi nhận việc chưa xong"]
    J -->|Hết hạn hoặc bị thu hồi| N
    M -->|Quyền không còn hiệu lực| N
```

Hết hạn quyền chỉ chấm dứt khả năng ghi. Nó không biến một tác vụ chưa hoàn tất thành hoàn tất. Nếu cần tiếp tục, phải được xét lại; không tự gia hạn bằng cách tải lại màn hình.

## 5. Hồ sơ yêu cầu và cấp quyền có phạm vi

### 5.1. Thông tin tối thiểu của yêu cầu

| Nhóm dữ liệu | Nội dung cần có |
|---|---|
| Định danh | Mã yêu cầu, mã hồ sơ người bệnh đã xác minh, mã lượt, cơ sở/đơn vị sở hữu |
| Bản gốc | Trạng thái và phiên bản lượt lúc gửi; lần đóng liên quan |
| Lý do | Mã lý do và diễn giải cụ thể, tránh chỉ ghi “sửa sai” |
| Bằng chứng | Tham chiếu tác vụ, biên bản hoặc sự kiện; nguồn cung cấp; phiên bản cần đối chiếu |
| Phạm vi | Đối tượng con, trường cho phép, thao tác cho phép, phần bị cấm |
| Trách nhiệm | Người đề nghị, người duyệt, người được thực hiện, người kiểm tra đóng |
| Hiệu lực | Thời điểm bắt đầu/kết thúc, điều kiện thu hồi, số lần thao tác nếu có |
| Tác động | Kết quả đã phát hành, chứng từ đã lập, hồ sơ bảo hiểm đã gửi, hệ thống nhận liên quan |
| Kết thúc | Kết quả thực hiện, thay đổi thực tế, bằng chứng xác nhận, việc tồn đọng và người nhận tiếp |

Bằng chứng nên được tham chiếu tới kho được kiểm soát thay vì chép toàn bộ tài liệu người bệnh vào phần lý do hay nhật ký chung. Người xét duyệt chỉ được xem nội dung cần cho quyết định trong phạm vi được phép.

### 5.2. Cấu trúc một quyền giả lập

```text
Grant ID: GR-009
Request ID: RR-009
Encounter: ENC-009
Facility: CS-MO-PHONG-01
Executor: NV-BANGIAO-07
Object: handoff-task/HT-009
Allowed actions:
  - assign-within-own-unit
  - complete-with-evidence
Allowed fields:
  - assignedTo
  - completedAt
  - evidenceRef
Additional action:
  - append workflow addendum linked to RR-009
Valid from: 2026-06-10T09:15:00+07:00
Valid until: 2026-06-10T09:45:00+07:00
Excluded:
  - patient identity and encounter subject
  - service orders and performed-service facts
  - issued result content and document binaries
  - invoices, receipts, refunds, payer allocation
  - original closure event and audit records
```

Các tên quyền và trường trên là từ điển thiết kế nội bộ của ví dụ, không phải cấu trúc tài nguyên FHIR. Thời hạn 30 phút chỉ giúp kiểm thử hết hạn, không phải hạn chuẩn cho mọi cơ sở.

Quyền này không cấp thêm quyền đọc toàn bộ hồ sơ. Nếu bằng chứng cần đọc nằm ngoài phạm vi hiện có, hệ thống từ chối hoặc chuyển người có thẩm quyền; không lấy lý do “đã được mở lại” để bỏ qua kiểm tra truy cập.

### 5.3. Ma trận trách nhiệm minh họa

| Vai trò giả lập | Được làm trong luồng này | Không được tự làm |
|---|---|---|
| Tiếp nhận | Lập yêu cầu và cung cấp bằng chứng hành chính được phép xem | Duyệt yêu cầu của chính mình; thay hồ sơ người bệnh của lượt |
| Điều phối vận hành | Kiểm tra tác động, duyệt hoặc từ chối phạm vi tác vụ thuộc đơn vị | Cấp quyền sửa kết quả hoặc sửa chứng từ ngoài thẩm quyền |
| Nhân viên bàn giao | Hoàn tất đúng tác vụ và trường trong quyền còn hiệu lực | Mở thêm phạm vi; đổi thời điểm thực tế để khớp báo cáo |
| Đơn vị phát hành kết quả | Nhận yêu cầu điều chỉnh và xử lý theo luồng riêng được phân quyền | Để quyền mở lại hành chính thay thế quy trình phát hành |
| Tài chính | Đánh giá điều chỉnh phí, nghĩa vụ từng bên và giao dịch hoàn | Xem mở lại lượt là phê duyệt hoàn tiền |
| Quản lý hồ sơ định danh | Xác minh và xử lý đề nghị gộp trùng | Gộp chỉ dựa trên họ tên giống nhau |
| Quản trị kỹ thuật | Vận hành cơ chế quyền và hỗ trợ theo quy trình được phép | Tự quyết định đúng sai nghiệp vụ hoặc sửa trực tiếp dữ liệu để bỏ qua phê duyệt |
| Kiểm tra/kiểm toán được phân quyền | Xem chuỗi bằng chứng cần thiết và báo cáo can thiệp | Sửa hoặc xóa nhật ký của can thiệp |

Mô hình giả lập yêu cầu tách người đề nghị và người duyệt. Khi áp dụng thật, cơ sở phải chốt ma trận thẩm quyền và các trường hợp ngoại lệ, không giao mặc định mọi quyền cho tài khoản quản trị.

FHIR cung cấp mô hình dữ liệu để hỗ trợ trao đổi, nhưng không tự thực thi toàn bộ chính sách bảo mật của ứng dụng. Quyền truy cập và cơ chế bảo vệ phải được thiết kế ở hệ thống triển khai. [HL7 FHIR R4: Security](https://hl7.org/fhir/R4/security.html).

## 6. Giới hạn chỉnh sửa và bảo toàn lịch sử

### 6.1. Phân nhóm trường theo cách xử lý

| Nhóm | Cách xử lý trong mô hình bài học | Ví dụ |
|---|---|---|
| Thông tin tác vụ chưa phát hành thành tài liệu độc lập | Cho sửa trong danh sách trường được duyệt; giữ trước/sau và phiên bản | Người nhận bàn giao thuộc đúng đơn vị |
| Bổ sung cho sự kiện đã xảy ra | Thêm bản ghi mới có liên kết và lý do | Ghi nhận bổ sung mã bằng chứng giao nhận |
| Dữ kiện sự kiện gốc | Không sửa bằng quyền mở lại thông thường; chuyển quy trình hiệu chỉnh chuyên biệt nếu sai | Thời điểm phục vụ thực tế, mã người bệnh gắn với lượt |
| Kết quả hoặc tài liệu đã phát hành | Luồng điều chỉnh riêng; giữ phiên bản cũ, quan hệ thay thế/bổ sung và lịch sử phát hành | Bản kết quả V1 và bản điều chỉnh V2 |
| Chứng từ tài chính đã lập | Lập nghiệp vụ điều chỉnh liên kết theo cơ chế chứng từ của hệ thống | Phiếu điều chỉnh phí tham chiếu chứng từ gốc |
| Nhật ký, quyết định duyệt và quyền đã cấp | Bổ sung sự kiện mới, không sửa để che giấu sự kiện cũ | Thu hồi quyền bằng sự kiện thu hồi, không xóa quyền khỏi lịch sử |

“Không ghi đè” ở đây nghĩa là không làm mất bằng chứng bản trước. Màn hình có thể hiển thị bản hiện hành nhưng phải nhận biết được đó là phiên bản mới; người có quyền truy xuất được bản trước và lý do chuyển đổi. Bản phát hành không được thay nội dung âm thầm dưới cùng một liên kết tải xuống khiến bên đã nhận không biết có thay đổi.

### 6.2. Bốn loại thời điểm không được đánh đồng

- **Thời điểm sự kiện thực tế:** việc giao nhận hoặc phục vụ đã diễn ra khi nào.
- **Thời điểm ghi nhận:** người dùng nhập thông tin khi nào.
- **Thời điểm phê duyệt/cấp quyền:** quyết định có hiệu lực khi nào.
- **Thời điểm hệ thống khác tiếp nhận:** bên nhận xác nhận cập nhật khi nào.

Ví dụ, bằng chứng cho thấy giao nhận lúc 08:50 nhưng nhập bổ sung lúc 09:25. Hệ thống phải giữ cả hai, không chuyển giờ nhập thành 08:50 để tạo cảm giác dữ liệu luôn đầy đủ. Ghi bổ sung muộn không tự chứng minh giờ thực tế đúng; cần nguồn bằng chứng.

### 6.3. Chuỗi bằng chứng cần truy được

Một lần can thiệp cần nối được:

```text
Sự kiện đóng gốc
  -> yêu cầu RR-009 và bằng chứng được viện dẫn
  -> quyết định duyệt, phạm vi GR-009
  -> phiên bản trước / thao tác / phiên bản sau
  -> người thực hiện và thời điểm ghi nhận
  -> kết quả kiểm tra đóng lại
  -> các yêu cầu kết quả, tài chính hoặc tích hợp còn liên quan
```

Phân biệt hai góc nhìn khi đặc tả lưu vết:

- **Nguồn gốc bản ghi:** ai tạo/sửa một phiên bản, dựa trên tài liệu hay phiên bản nào. Có thể tham chiếu mô hình [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).
- **Sự kiện truy cập và thao tác:** ai đọc, yêu cầu ghi, bị từ chối hoặc thực hiện thành công, ở ứng dụng nào. Có thể tham chiếu [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Thiết kế của bài yêu cầu kho nhật ký có kiểm soát chống sửa/xóa tùy tiện, quyền xem riêng và liên kết đủ để điều tra. Một dòng “đã cập nhật thành công” không thay được giá trị trước/sau, quyết định cấp quyền và phiên bản nguồn. Ngược lại, không nên sao chép toàn bộ nội dung kết quả nhạy cảm vào log ứng dụng để đạt mục tiêu lưu vết.

## 7. Quy trình mở lại từ yêu cầu đến đóng lại

### Bước 1: Nhận yêu cầu và xác minh đối tượng

Tìm lượt bằng mã và thông tin định danh được phép sử dụng; hiển thị rõ cơ sở, thời điểm, trạng thái và lần đóng. Nếu có cảnh báo hồ sơ trùng hoặc sai người bệnh, chuyển xác minh, không cho người dùng “đổi sang hồ sơ đúng” trong màn hình mở lại.

Yêu cầu phải chỉ ra chênh lệch có thể kiểm tra: “tác vụ HT-009 chưa đủ bằng chứng hoàn tất” rõ hơn “mở lại vì sai dữ liệu”.

### Bước 2: Chọn đúng nhánh

Đối chiếu bảng ở mục 3. Nếu chỉ cần phụ lục, không đổi trạng thái tác nghiệp. Nếu là nhu cầu mới, chuyển tiếp nhận. Nếu thuộc kết quả hoặc tài chính, tạo yêu cầu đúng chủ sở hữu, có thể liên kết với yêu cầu hành chính nhưng không hợp nhất quyền.

### Bước 3: Đánh giá tác động

Người duyệt xem những phần liên quan: lượt đã có tài liệu phát hành chưa, chứng từ đã lập chưa, yêu cầu bảo hiểm đã gửi chưa, có hệ thống đang nhận dữ liệu hay không. Tạo ảnh chụp phiên bản hoặc tham chiếu phiên bản cần thiết để so sánh sau này.

Một tài liệu đã phát hành hay hồ sơ tài chính đã khóa không nhất thiết cấm thêm bằng chứng hành chính. Nó là lý do để giới hạn phạm vi, tách nhánh hoặc từ chối phần gây ảnh hưởng, thay vì chọn một trong hai cực “cấm tất cả” hoặc “mở tất cả”.

### Bước 4: Duyệt và cấp quyền ngắn hạn

Quyết định phải gắn với đúng phiên bản yêu cầu. Nếu người đề nghị đổi trường cần sửa từ `evidenceRef` sang `patientId`, quyết định cũ không còn bao phủ phần mới. Phải xét lại, không sửa nội dung yêu cầu sau duyệt để hợp thức hóa.

Hệ thống chỉ chuyển sang trạng thái mở lại có giới hạn khi đã ghi thành công quyết định, quyền và liên kết kiểm toán cần thiết. Khi thiếu thành phần này, giữ trạng thái có thể khôi phục và báo lỗi rõ ràng, không để lại một lượt đang mở rộng quyền mà không có chủ sở hữu.

### Bước 5: Thực hiện đúng phạm vi

Mỗi lần lưu phải kiểm tra ở phía máy chủ:

1. Đúng người thực hiện, đơn vị và lượt được cấp quyền.
2. Quyền còn hiệu lực, chưa bị thu hồi, yêu cầu chưa đóng.
3. Đúng đối tượng con, thao tác và danh sách trường cho phép.
4. Dữ liệu đang dựa trên phiên bản hiện hành và thỏa điều kiện nghiệp vụ.
5. Có bằng chứng và thông tin lưu vết cần thiết.

Ẩn ô trên giao diện chỉ hỗ trợ người dùng. Nó không đủ để ngăn yêu cầu từ giao diện cũ, ứng dụng khác, tệp nhập hoặc tác vụ nền ghi trường bị cấm.

### Bước 6: Kiểm tra kết quả và đóng lại

Người được giao kiểm tra so sánh trước/sau, xác nhận các trường ngoài phạm vi không đổi, bằng chứng hợp lệ và nhánh tích hợp đã được đánh dấu đúng. Đóng tác nghiệp phải thu hồi quyền còn lại và tạo sự kiện đóng mới tham chiếu lần đóng trước; không xóa lần đóng nhầm khỏi lịch sử.

Nếu còn nhánh tài chính hoặc kết quả, ghi rõ chủ sở hữu và trạng thái chờ. Có thể đóng phần mở lại hành chính khi chính sách cho phép và nó đã hoàn tất, nhưng không hiển thị “mọi việc đã xong” trong khi hoàn tiền vẫn chờ. Các điều kiện chặn đóng phải được định nghĩa riêng theo loại việc tồn đọng.

## 8. Sản phẩm mẫu: đóng nhầm khi bàn giao chưa hoàn tất

### 8.1. Dữ kiện đầu vào

Ngày 10/06/2026, tại cơ sở giả lập `CS-MO-PHONG-01`:

| Đối tượng | Trạng thái đã xác minh |
|---|---|
| Hồ sơ `PAT-009` | Đã được xác minh theo quy trình mô phỏng; không nằm trong yêu cầu gộp hồ sơ |
| Lịch `APT-009` | Đã tiếp nhận; không còn là một chỗ trống để đặt lại |
| Lượt `ENC-009`, phiên bản `v7` | Tương tác phục vụ kết thúc lúc 09:00; khóa tác nghiệp cũng bị đóng |
| Tác vụ `HT-009` | Bàn giao hành chính còn thiếu người nhận và bằng chứng hoàn tất |
| Tài liệu `RES-009-V1` | Đã phát hành, không có quyền sửa trong yêu cầu mở lại |
| Quy tắc giả lập | Cho phép mở lại phần bàn giao theo phê duyệt riêng; cấm đổi định danh, dịch vụ, kết quả và tài chính |

Không có dữ liệu chẩn đoán, chỉ số chuyên môn hay hướng dẫn xử trí trong ca này. Tài liệu `RES-009-V1` chỉ được dùng để kiểm tra quyền và phiên bản, không phân tích nội dung.

### 8.2. Diễn biến hợp lệ

1. **09:05:** tiếp nhận tạo `RR-009`, nêu việc thiếu của `HT-009`, đính kèm tham chiếu bằng chứng và phiên bản `ENC-009/v7`.
2. **09:10:** điều phối xác minh đây là phần việc của lượt cũ, không phải một tương tác phục vụ mới; loại khỏi phạm vi yêu cầu mọi thay đổi kết quả và phí.
3. **09:15:** cấp `GR-009` như mục 5.2, hiệu lực đến 09:45. Mở cửa sổ tác nghiệp giới hạn, không đưa `ENC-009` vào hàng đợi phục vụ và không thay thời điểm kết thúc thực tế 09:00.
4. **09:20:** nhân viên `NV-BANGIAO-07` nhận tác vụ; hệ thống ghi người nhận thuộc đúng đơn vị.
5. **09:25:** công việc bàn giao hoàn tất; nhân viên nhập thời điểm thực tế 09:25 và mã bằng chứng `EV-HT-009`. Hệ thống ghi thêm thời điểm lưu, tác giả và phiên bản mới của tác vụ.
6. **09:30:** người kiểm tra đối chiếu đúng phạm vi, đóng cửa sổ xử lý, thu hồi `GR-009` và tạo sự kiện đóng lại. `RES-009-V1`, định danh người bệnh và các chứng từ tài chính không đổi.

Đầu ra chấp nhận được là **một lượt cũ, một yêu cầu mở lại, một quyền có giới hạn, một tác vụ hoàn tất và một chuỗi lịch sử không bị mất**. Không tạo lượt thứ hai chỉ vì mở lại giao diện; không tạo dịch vụ hoặc khoản thu mới từ chính sự kiện mở lại.

### 8.3. Nhánh ngoại lệ cần chứng minh

| Tình huống thử | Kết quả mong đợi | Bằng chứng kiểm tra |
|---|---|---|
| Nhân viên gửi kèm thay đổi `patientId` | Từ chối toàn bộ yêu cầu lưu có trường ngoài phạm vi; không cập nhật một phần âm thầm | Phiên bản trước còn nguyên; sự kiện từ chối và lý do |
| Hai màn hình của người có quyền đồng thời gửi hoàn tất `HT-009` từ cùng bản cũ | Chỉ một thao tác có hiệu lực; thao tác còn lại phải đọc lại trạng thái | Không có hai lần hoàn tất hoặc hai bằng chứng mâu thuẫn được coi là cùng bản cuối |
| Lưu lúc 09:46 khi chưa đóng lại | Khóa ghi do hết hạn; tác vụ chưa xong vẫn hiện chưa xong | Sự kiện hết hạn và người chịu trách nhiệm phần tồn đọng |
| Đã đóng lại lúc 09:30 nhưng màn hình cũ vẫn mở | Mọi lần ghi tiếp theo bị từ chối dù chưa đến 09:45 | Kiểm tra trạng thái quyền ở máy chủ |
| Người dùng muốn thay tệp `RES-009-V1` | Không cho phép; hướng tới yêu cầu điều chỉnh tài liệu riêng | Bản V1 không đổi và không xuất hiện quyền phát hành mới |
| Lỗi kết nối sau khi máy chủ đã hoàn tất tác vụ | Kiểm tra kết quả bằng mã thao tác trước khi gửi lại | Không nhân đôi sự kiện hoàn tất hoặc tạo yêu cầu mở lại thứ hai |
| Có bằng chứng mới cho thấy đây là nhu cầu phục vụ khác | Dừng phạm vi hiện tại và chuyển phân loại tiếp nhận | Không biến nhu cầu mới thành nội dung sửa của lượt cũ |

Nếu dùng FHIR REST có hỗ trợ cập nhật theo phiên bản, `ETag`/`If-Match` giúp tránh ghi mất thay đổi đồng thời; phiên bản không khớp nhận `412 Precondition Failed`. Đây là cơ chế kiểm soát xung đột, không thay cho phê duyệt hay kiểm tra quyền theo trường. [HL7 FHIR R4: Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency).

### 8.4. Bộ quy tắc đầu ra và lý do thiết kế

Đây là phần đặc tả có thể bàn giao cùng dữ kiện mục 8.1, dòng thời gian mục 8.2 và phép thử ngoại lệ mục 8.3. Tất cả mã sau vẫn là mô hình nội bộ giả lập, không phải một gói tài nguyên FHIR.

| Thành phần đầu ra | Nội dung hoàn chỉnh của nhánh thành công |
|---|---|
| Quyết định `RR-009` | Duyệt lúc 09:15; chỉ hoàn tất `HT-009` thuộc `ENC-009`, cơ sở `CS-MO-PHONG-01`; tham chiếu lượt nguồn `v7`; người đề nghị khác người duyệt |
| Quyền `GR-009` | Người thực hiện `NV-BANGIAO-07`; trường `assignedTo`, `completedAt`, `evidenceRef`; thao tác và phần phụ lục đúng mục 5.2; kiểm tra tại mỗi lần lưu |
| Quy tắc thời hạn | Cho ghi từ 09:15 đến **trước** 09:45 theo giờ máy chủ; chặn ngay nếu đã đóng/thu hồi sớm; đúng 09:45 cũng bị từ chối |
| Tác vụ cuối nhánh | `HT-009` hoàn tất; `assignedTo=NV-BANGIAO-07`, `completedAt=2026-06-10T09:25:00+07:00`, `evidenceRef=EV-HT-009`; giữ phiên bản trước và giờ hệ thống ghi nhận |
| Kết thúc tác nghiệp | Ghi sự kiện đóng lại 09:30, tham chiếu lần đóng 09:00; thu hồi `GR-009`; lượt phục vụ vẫn kết thúc 09:00 |
| Đối tượng được bảo toàn | `PAT-009`, `APT-009`, các chỉ định, `RES-009-V1` và chứng từ tiền không đổi bởi quyền này; không sinh lịch/lượt/dịch vụ/phí mới |
| Bằng chứng nghiệm thu | Quyết định có người duyệt; quyền có phạm vi; thay đổi trước/sau tác vụ; tác giả/giờ lưu; bằng chứng giao nhận; sự kiện đóng lại/thu hồi và kết quả thử bị từ chối |

Bốn quyết định thiết kế cần giải thích cho các bộ phận:

1. **Tách kết thúc phục vụ khỏi khóa tác nghiệp:** bàn giao hành chính diễn ra sau 09:00 không chứng minh có một lần phục vụ mới. Giữ hai chiều trạng thái giúp không tăng sản lượng hoặc tái chiếm suất lịch.
2. **Cấp quyền bằng danh sách trường cho phép thay vì quyền sửa cả lượt:** nhu cầu chỉ liên quan ba trường của một tác vụ. Cách này chặn đổi định danh, tệp kết quả và số tiền ngay cả khi người dùng gửi dữ liệu ngoài giao diện.
3. **Giữ bản gốc và ghi thêm sự kiện đóng lại:** xóa lần đóng nhầm sẽ làm mất nguyên nhân phải can thiệp. Chuỗi trước/sau giúp người kiểm tra đối chiếu được ai quyết định, thực hiện việc gì và bằng chứng nào được dùng.
4. **Chọn thời hạn nửa mở và kiểm tra theo giờ máy chủ:** quy tắc `09:15 ≤ giờ lưu < 09:45` loại bỏ tranh cãi ở đúng thời điểm hết hạn và khi đồng hồ máy người dùng lệch. Màn hình còn mở không giữ quyền đã thu hồi.

Tiêu chí nghiệm thu đầu-cuối bằng **Given–When–Then**:

- **Given:** `ENC-009/v7` đã kết thúc 09:00, `HT-009` chưa hoàn tất, `RR-009` đã duyệt và `GR-009` chưa hết hạn/thu hồi. **When:** đúng nhân viên nhận tác vụ và lưu hoàn tất lúc 09:25 với `EV-HT-009`. **Then:** chỉ các trường cho phép của đúng tác vụ có phiên bản mới; giữ sự kiện kết thúc 09:00, tài liệu V1 và chứng từ; sau kiểm tra 09:30 quyền bị thu hồi, không tạo lượt mới.
- **Given:** các điều kiện trên nhưng cùng lần lưu gửi thêm `patientId`. **When:** máy chủ xét yêu cầu. **Then:** từ chối toàn bộ lần lưu, giữ bản trước và ghi lý do; không trả thông báo thành công cho một bản cập nhật một phần.
- **Given:** người thực hiện chưa lưu hoàn tất trước 09:45. **When:** gửi lưu đúng 09:45 hoặc muộn hơn. **Then:** không thay đổi tác vụ, ghi sự kiện từ chối do hết hạn, giữ việc chưa xong với người chịu trách nhiệm; muốn làm tiếp phải xét lại quyền.

## 9. Hủy dịch vụ đã thu tiền: xử lý liên kết, không “sửa tổng tiền”

Để kiểm thử ranh giới với tài chính, bổ sung một nhánh độc lập liên kết cùng `ENC-009`. Các số sau là giả định phân bổ trong hợp đồng mô phỏng, không mô tả mức hưởng bảo hiểm thực tế.

### 9.1. Trước yêu cầu hủy

| Dòng phí | Giá trị giả lập | Người bệnh chịu | Bên bảo hiểm mô phỏng chịu |
|---|---:|---:|---:|
| Dịch vụ A | 800.000 đồng | 320.000 đồng | 480.000 đồng |
| Dịch vụ B | 200.000 đồng | 80.000 đồng | 120.000 đồng |
| **Tổng** | **1.000.000 đồng** | **400.000 đồng** | **600.000 đồng** |

- Chứng từ phí gốc `BILL-009` ghi 1.000.000 đồng.
- Phiếu thu `RCPT-009` ghi đã thu người bệnh 400.000 đồng.
- Chưa nhận tiền bảo hiểm; đã gửi yêu cầu thanh toán `CLM-009` với giá trị 600.000 đồng.
- Đơn vị thực hiện xác minh dịch vụ B chưa thực hiện; bộ phận có thẩm quyền duyệt hủy theo tình huống giả lập.

Việc có yêu cầu thanh toán 600.000 đồng đã gửi không phải bằng chứng bảo hiểm đã chấp nhận trả hoặc đã chuyển tiền.

### 9.2. Sau khi hủy được duyệt

Phần tài chính tạo nghiệp vụ điều chỉnh `ADJ-009` tham chiếu dòng B của `BILL-009`, giảm 200.000 đồng. `BILL-009` và `RCPT-009` được giữ nguyên trong chuỗi chứng từ. Giá trị thuần sau điều chỉnh là:

```text
Phí thuần:                     1.000.000 - 200.000 = 800.000 đồng
Phần người bệnh sau điều chỉnh:  400.000 -  80.000 = 320.000 đồng
Phần bảo hiểm mô phỏng:          600.000 - 120.000 = 480.000 đồng
Kiểm tra phân bổ:               320.000 + 480.000 = 800.000 đồng
```

Hai công việc còn lại được theo dõi riêng:

1. **Hoàn cho người bệnh 80.000 đồng:** tạo đề nghị và phê duyệt hoàn; chỉ đánh dấu đã hoàn khi có giao dịch thành công và đối chiếu. Nếu đang chờ, tiền đã thu vẫn là 400.000 đồng và khoản phải hoàn 80.000 đồng vẫn còn mở.
2. **Điều chỉnh yêu cầu bảo hiểm:** xử lý bản đã gửi 600.000 đồng theo quy trình kết nối mô phỏng, theo dõi hủy/thay thế hoặc điều chỉnh và phản hồi bên nhận. Phân bổ nội bộ mới là 480.000 đồng; không sửa lịch sử thành “chưa từng gửi 600.000 đồng”, không cộng cả yêu cầu cũ và yêu cầu thay thế thành hai khoản thu.

Khi hoàn 80.000 đồng đã thành công, dòng tiền thuần từ người bệnh là 320.000 đồng. Khi yêu cầu thay thế 480.000 đồng đã được bên nhận xác nhận tiếp nhận, trạng thái tích hợp mới phản ánh điều đó; tiếp nhận vẫn không đồng nghĩa chấp nhận quyền lợi hoặc trả tiền.

Không nhận thêm tiền bảo hiểm trong ca này, nên đối chiếu giả lập cuối nhánh là:

```text
Tiền thuần đã nhận:               320.000 đồng
Phần dự kiến thu từ bảo hiểm:     480.000 đồng
Tổng theo phân bổ mô phỏng:       800.000 đồng
```

Chênh lệch bị từ chối chi trả, nếu có ở thực tế, phải đi qua luồng phân bổ trách nhiệm được duyệt; không tự chuyển sang người bệnh bằng thao tác mở lại lượt.

### 9.3. Các ranh giới bắt buộc giữ

- Hủy dịch vụ chưa làm không phải thu hồi một kết quả đã có. Nếu nguồn thực hiện cho biết dịch vụ đã hoàn thành hoặc có tài liệu phát hành, phải xử lý mâu thuẫn trước, không tự đảo trạng thái để đạt số tiền mong muốn.
- Nhân viên giữ `GR-009` không có quyền tạo `ADJ-009`, duyệt hoàn hay gửi lại `CLM-009`.
- Đóng lại tác vụ `HT-009` không đánh dấu nhánh hoàn tiền là hoàn tất.
- Thay đổi kết quả không tự tạo bút toán tiền. Tác động phí, nếu có, phải được đánh giá và phê duyệt riêng.
- Báo cáo phải tách phí gốc, điều chỉnh, phí thuần, phân bổ trách nhiệm, tiền đã thu, tiền đã hoàn và khoản còn phải xử lý.

## 10. Điều chỉnh kết quả, hồ sơ trùng và lịch trùng trong bối cảnh mở lại

### 10.1. Yêu cầu điều chỉnh tài liệu kết quả

Giả sử đơn vị phát hành xác nhận cần điều chỉnh một thông tin hành chính trên `RES-009-V1`. Nhân viên bàn giao chỉ được tạo yêu cầu `COR-009` nếu có quyền gửi; không được thay tệp.

Luồng riêng phải thể hiện được:

1. Bản gốc V1 và yêu cầu điều chỉnh gắn với bằng chứng.
2. Người được phân quyền tạo bản V2, nội dung thay đổi và lý do.
3. Kiểm tra/phê duyệt và phát hành theo thẩm quyền của đơn vị phát hành.
4. Quan hệ V2 bổ sung hay thay thế V1; bản nào là hiện hành, bản nào không còn dùng làm bản hiện hành.
5. Những nơi đã nhận V1 và trạng thái gửi/tiếp nhận bản điều chỉnh; chỉ chia sẻ cho bên được phép.

Nhật ký cần chứng minh nguồn gốc V2 và truy được V1. Mở lại lượt không làm mất chữ ký, dấu vết phát hành hay lịch sử phân phối của V1. Bài học chỉ đặc tả quản lý phiên bản và giao nhận, không hướng dẫn nội dung chuyên môn nào phải được sửa.

### 10.2. Phát hiện hồ sơ nghi trùng

Nếu trong lúc xét duyệt phát hiện `PAT-009` có khả năng trùng `PAT-091`, ghi nhận yêu cầu xác minh định danh riêng. Không sửa `ENC-009.patientId` trực tiếp, không gộp tự động theo họ tên hoặc số điện thoại.

Sau khi người có thẩm quyền duyệt gộp trong ca mô phỏng, cần giữ ánh xạ mã cũ sang mã giữ lại và nguồn gốc liên kết của lượt, chỉ định, kết quả, chứng từ. Các liên kết đến phiên bản cũ vẫn phải giải thích được. Quyền `GR-009` không được mở rộng sang luồng gộp; nếu định danh của đối tượng thay đổi, hệ thống kiểm tra lại phạm vi trước mọi lần ghi tiếp theo.

### 10.3. Phát hiện lịch trùng

Nếu có yêu cầu đặt lịch mới `APT-010` cùng khung giờ và nguồn lực với một lịch còn hiệu lực, bộ phận lịch xử lý xung đột theo quy trình. Không đặt trùng rồi gắn vào lượt cũ để bỏ qua kiểm tra.

Đặc biệt, mở lại `ENC-009` không được tự khôi phục `APT-009` thành lịch chưa đến hoặc chiếm thêm suất. Kiểm thử bằng cách quan sát cả danh sách lịch, hàng đợi, mã lượt và sự kiện tích hợp, thay vì chỉ nhìn dòng chữ trên màn hình lượt khám.

## 11. Yêu cầu hệ thống và tiêu chí chấp nhận

### 11.1. Các bất biến nghiệp vụ

1. Mỗi lần ghi phải có quyền hiện hành bao phủ đúng đối tượng, thao tác và trường; quyền đọc và quyền ghi được đánh giá riêng.
2. Quyết định duyệt gắn với một phạm vi có phiên bản; thay phạm vi phải xét lại.
3. Lần đóng gốc, dữ kiện sự kiện gốc và các bản phát hành không bị xóa bởi hành động mở lại.
4. Một yêu cầu hết hạn không làm hoàn tất việc còn thiếu và không tự tạo quyền mới.
5. Mở lại không tự tạo lịch, lượt, chỉ định, kết quả hay chứng từ tiền mới.
6. Hủy dịch vụ, điều chỉnh phí, hoàn tiền và điều chỉnh yêu cầu bảo hiểm có trạng thái, quyền và bằng chứng riêng.
7. Mã thao tác gửi lại được nhận diện để tránh lặp tác động; phản hồi không rõ phải được đối chiếu trước khi thực hiện lần nữa.
8. Số liệu phục vụ được tính theo sự kiện đã định nghĩa, không tăng chỉ vì có thêm lần mở/đóng tác nghiệp.

Các bất biến trên là yêu cầu của mô hình giả lập. Khi triển khai, BA cần chốt nguồn dữ liệu có thẩm quyền và cách chứng minh từng bất biến, không chỉ viết thành hướng dẫn sử dụng.

### 11.2. Bộ kiểm thử chấp nhận tối thiểu

| Mã | Dữ kiện và hành động | Điều kiện đạt |
|---|---|---|
| AC-01 | Lượt đã kết thúc; yêu cầu chỉ thêm phụ lục | Tạo phụ lục có liên kết; không kích hoạt cửa sổ sửa toàn bộ |
| AC-02 | `RR-009` được duyệt đúng `HT-009` | Chỉ người được cấp quyền sửa đúng trường trong thời hạn |
| AC-03 | Gửi thay đổi trường ngoài phạm vi cùng một lần lưu | Từ chối, không ghi một phần trái với thông báo; có sự kiện kiểm tra |
| AC-04 | Thu hồi quyền khi màn hình đang mở | Lần ghi tiếp bị chặn ở máy chủ |
| AC-05 | Hai thao tác được cấp quyền ghi cùng phiên bản tác vụ | Không ghi mất thay đổi; thao tác xung đột phải đối chiếu bản hiện hành |
| AC-06 | Mở lại và đóng lại nhưng không phát sinh phục vụ mới | Không tăng số lượt phục vụ; không sinh lịch hoặc chiếm suất mới |
| AC-07 | Yêu cầu sửa kết quả đã phát hành | Quyền mở lại hành chính không thay được V1; yêu cầu chuyển đơn vị phát hành |
| AC-08 | Dịch vụ B hủy, tiền hoàn đang chờ | Phí thuần 800.000; người bệnh chịu 320.000; tiền đã nhận 400.000; phải hoàn 80.000 |
| AC-09 | Hoàn thành công 80.000; chưa nhận bảo hiểm | Tiền thuần 320.000; phần dự kiến thu bảo hiểm 480.000; không báo đã thu đủ 800.000 |
| AC-10 | Có cảnh báo hồ sơ trùng | Chuyển xác minh; không đổi trực tiếp chủ thể của lượt bằng quyền tác vụ |
| AC-11 | Mạng mất sau khi đã ghi thành công | Tra cứu theo mã thao tác; không nhân đôi quyền, tác vụ hoặc hoàn tiền |
| AC-12 | Đóng phần hành chính khi yêu cầu bảo hiểm điều chỉnh còn chờ | Thu hồi quyền hành chính; hiển thị rõ việc tồn đọng, người nhận và trạng thái tích hợp |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Hướng sửa thiết kế |
|---|---|---|
| Chỉ có một quyền “mở lại lượt” | Người dùng đi từ tác vụ nhỏ sang sửa toàn bộ hồ sơ | Cấp quyền theo đối tượng con, trường, thao tác, thời hạn |
| Chỉ khóa ở giao diện | Ứng dụng khác hoặc màn hình cũ vẫn ghi được | Kiểm tra quyền và trạng thái ở mọi đường ghi phía máy chủ |
| Đổi giờ kết thúc để che việc bổ sung muộn | Sai lịch sử, thời gian vận hành và báo cáo | Giữ riêng giờ sự kiện, giờ nhập và giờ phê duyệt |
| Thay tệp kết quả dưới cùng đường dẫn mà không có phiên bản | Bên đã nhận không nhận biết nội dung thay đổi | Giữ bản phát hành và tạo quan hệ phiên bản rõ ràng |
| Mở lại đồng nghĩa khôi phục hàng đợi/lịch | Tạo trùng lượt hoặc chiếm nguồn lực không có thật | Tách trạng thái tác nghiệp khỏi sự kiện phục vụ và lập lịch |
| Hủy phí rồi sửa số trên phiếu thu | Không đối chiếu được tiền đã thực nhận | Tách điều chỉnh nghĩa vụ khỏi giao dịch hoàn tiền |
| Đóng lại đồng nghĩa mọi hệ thống đã đồng bộ | Bỏ sót lỗi tích hợp và việc tồn đọng | Theo dõi phản hồi tiếp nhận từng hệ thống với người chịu trách nhiệm |
| Duyệt cho một tác vụ nhưng cho sửa đối tượng cùng loại bất kỳ | Phạm vi quyền bị vượt qua bằng đổi mã đối tượng | Kiểm tra mã lượt và mã tác vụ cụ thể ở máy chủ |
| Giữ quyền đến hết ca dù việc đã xong | Tăng cơ hội chỉnh sửa ngoài ý định | Thu hồi khi đóng hoặc khi có sự kiện thay đổi điều kiện |
| Sửa trực tiếp định danh để xử lý hồ sơ nghi trùng | Đứt nguồn gốc kết quả, chỉ định và chứng từ | Dùng luồng xác minh/gộp có phê duyệt và ánh xạ lịch sử |

## Bài thực hành

Mỗi bài dưới đây là **một tình huống độc lập**; không cộng số tiền hoặc tái sử dụng quyền giữa các bài. Mọi dữ kiện đều giả lập. Sản phẩm cần nêu nguồn bằng chứng, chủ sở hữu quyết định và điều kiện đạt/không đạt, không thêm quy tắc chuyên môn.

### Bài 1. Chọn luồng và dữ liệu xét duyệt

**Đầu vào:** `ENC-A` kết thúc lúc 10:00. Yêu cầu A1 đính kèm biên nhận chứng minh giao nhận đã xảy ra lúc 09:55 nhưng chưa nhập. Yêu cầu A2 muốn nhân viên thực hiện tác vụ bàn giao `HT-A` còn thiếu. Yêu cầu A3 là một nhu cầu phục vụ độc lập đã được bộ phận tiếp nhận xác nhận. Cả ba đều được gửi lúc 10:10; chưa yêu cầu đổi định danh, kết quả hoặc tiền.

**Đầu ra:** bảng ba dòng chọn luồng xử lý và lý do; danh sách tối thiểu sáu thông tin người duyệt A2 cần thấy, hai loại dữ liệu không cần mở rộng quyền đọc, và một thay đổi làm quyết định cũ phải xét lại.

### Bài 2. Ma trận quyền theo đúng tác vụ

**Đầu vào:** `ENC-B` bị khóa khi `HT-B` chưa hoàn tất. Đề nghị `RR-B` chỉ yêu cầu điền `assignedTo`, `completedAt`, `evidenceRef` cho `HT-B` của đơn vị B; dự kiến cho nhân viên bàn giao `NV-B` ghi từ 13:00 đến trước 13:20. Có đơn vị phát hành quản lý `RES-B-V1`, tài chính quản lý `BILL-B`, điều phối B có quyền duyệt tác vụ nội bộ. Nhân viên đề nghị đồng thời xin tự duyệt để nhanh hơn.

**Đầu ra:** ma trận năm vai trò (tiếp nhận/người đề nghị, điều phối, nhân viên bàn giao, đơn vị phát hành, tài chính) phân biệt gửi yêu cầu, duyệt và thực hiện; một quyền giới hạn đầy đủ; quyết định đối với đề nghị tự duyệt và yêu cầu đọc toàn bộ hồ sơ.

### Bài 3. Hết hạn, thu hồi và màn hình cũ

**Đầu vào:** hai lần thử độc lập trên `HT-C` chưa hoàn tất và quyền `GR-C` cho ghi từ 14:00 đến trước 14:15 theo máy chủ. Lần C1 không có thu hồi sớm, người dùng gửi lưu lúc 14:16, trong khi máy cá nhân hiện 14:14. Lần C2 hệ thống đã đóng lại/thu hồi lúc 14:08; màn hình mở từ 14:05 gửi lưu lúc 14:09. Trong mỗi lần thử, chưa có lần ghi hoàn tất thành công nào.

**Đầu ra:** kết quả cho mỗi lần lưu; chuỗi bằng chứng ít nhất năm mắt xích; cách hiển thị công việc chưa xong mà không tự gia hạn; hai tiêu chí Given–When–Then cho đúng 14:15 và thu hồi sớm.

### Bài 4. Hủy dịch vụ và đối chiếu từng bên

**Đầu vào:** `ENC-D` có dịch vụ D1 giá 900.000 đồng, người bệnh chịu 360.000, bên bảo hiểm mô phỏng chịu 540.000; D2 giá 300.000, lần lượt chịu 120.000 và 180.000. Người bệnh đã nộp 480.000 đồng; bảo hiểm chưa trả tiền, yêu cầu 720.000 đã gửi. D2 được xác nhận chưa thực hiện và duyệt hủy. Phiếu điều chỉnh giảm 300.000 đã được lập; yêu cầu bảo hiểm cũ phải được theo dõi hủy/thay thế thành 540.000; không có khoản khác.

**Đầu ra:** bảng tại hai mốc hoàn người bệnh đang chờ và đã hoàn thành công, gồm phí thuần, phần từng bên chịu, thu gốc, hoàn thành công, tiền thuần, phải hoàn còn mở và dự kiến thu bảo hiểm. Nêu cách giữ chứng từ gốc, tránh tính trùng yêu cầu bảo hiểm và ai được xử lý hoàn; không coi mở lại lượt là duyệt hoàn.

### Bài 5. Thiết kế tổng hợp khi có nhiều nhánh

**Đầu vào:** `ENC-E` đã kết thúc, `HT-E` cần mở lại; `RES-E-V1` đã được đơn vị nhận K có quyền đọc xác nhận tiếp nhận. Đơn vị phát hành đã phê duyệt và phát hành bản V2 sửa thông tin hành chính, xác định V2 thay thế V1, nhưng K chưa xác nhận nhận V2. Có cảnh báo nghi trùng `PAT-E/PAT-E2` chưa được xác minh; lịch mới `APT-E2` đang xung đột nguồn lực với lịch còn hiệu lực. Các đối tượng này chỉ có liên kết với lượt, không nằm trong quyền bàn giao. Không có số tiền mới trong bài này.

**Đầu ra:** bảng trạng thái và người phụ trách cho bốn nhánh (bàn giao, kết quả, định danh, lịch); mẫu hiển thị phiên bản cho người được phép; ít nhất bốn tiêu chí nghiệm thu chặn sửa ngoài phạm vi, giữ V1 và lịch sử phân phối, không gộp tự động, không đặt trùng. Chỉ rõ điều gì có thể đóng riêng khi bàn giao xong theo chính sách giả lập, điều gì vẫn chờ và ai cần xem xét tiếp.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** A1 đi luồng bổ sung có lưu dấu, giữ giờ giao nhận 09:55 và giờ nhập riêng; A2 xét duyệt mở lại đúng `HT-A` vì công việc thực sự còn thiếu; A3 chuyển tiếp nhận cho nhu cầu mới, không dùng lại lượt cũ. Người duyệt A2 cần mã lượt/cơ sở, định danh đã xác minh, phiên bản và lần đóng, tác vụ/trạng thái, lý do/bằng chứng, trường/thao tác xin sửa, người thực hiện, thời hạn và tác động liên quan. Không cần mở toàn bộ nội dung kết quả hoặc hồ sơ tài chính không liên quan. Nếu đổi phạm vi từ bằng chứng bàn giao sang `patientId`, phải xét lại và chuyển đúng chủ sở hữu, vì quyền cũ không bao phủ đối tượng mới.

**Bài 2.** Tiếp nhận gửi yêu cầu/bằng chứng được phép xem, không tự duyệt. Điều phối B duyệt hoặc từ chối đúng phần việc nội bộ, kiểm tra đóng lại; không cấp quyền sửa kết quả/tiền. `NV-B` chỉ thực hiện ba trường của `HT-B` và bổ sung bằng chứng trong quyền hợp lệ, không duyệt hay nới phạm vi. Đơn vị phát hành xử lý riêng yêu cầu điều chỉnh `RES-B-V1`; tài chính xử lý riêng điều chỉnh/hoàn của `BILL-B`, với quyền thực hiện và duyệt theo ma trận tài chính, không kế thừa quyền của điều phối. Quyền cần ghi `RR-B`, `ENC-B`, `HT-B`, cơ sở/đơn vị B, `NV-B`, ba trường, thao tác nhận/hoàn tất, điều kiện bằng chứng và phiên bản, mốc `13:00 ≤ giờ lưu < 13:20`, thu hồi khi đóng hoặc có thay đổi điều kiện và các phần bị cấm. Từ chối tự duyệt theo mô hình tách trách nhiệm của bài; không cấp quyền đọc toàn bộ hồ sơ vì quyền ghi tác vụ không chứng minh nhu cầu đọc mọi dữ liệu.

**Bài 3.** C1 bị từ chối do giờ máy chủ đã quá hạn; C2 bị từ chối do đã thu hồi, dù chưa đến 14:15. Chuỗi bằng chứng: lần đóng gốc → `RR-C`/bằng chứng → quyết định/phạm vi `GR-C` → trạng thái tác vụ trước → sự kiện hết hạn hoặc thu hồi → yêu cầu lưu với tác giả/giờ máy chủ/lý do từ chối → xác nhận tác vụ chưa có bản hoàn tất và người nhận xử lý tiếp. Không được ghi ngược giờ hoặc biến trạng thái đóng tác nghiệp thành bằng chứng hoàn tất tác vụ. Hiển thị “chưa hoàn tất, quyền không còn hiệu lực”, người phụ trách và yêu cầu xét lại nếu cần. Given quyền chỉ còn đến trước 14:15, When lưu đúng 14:15, Then từ chối và giữ bản trước. Given thu hồi 14:08, When màn hình cũ gửi 14:09, Then máy chủ chặn và lưu sự kiện từ chối. Cả hai phép thử đều chứng minh điều kiện quyền tại lần ghi, không dựa vào lúc mở giao diện.

**Bài 4.** Bảng đối chiếu mong đợi, đơn vị đồng:

| Chỉ tiêu | Hoàn đang chờ | Hoàn đã thành công |
|---|---:|---:|
| Phí thuần sau giảm | 900.000 | 900.000 |
| Người bệnh chịu | 360.000 | 360.000 |
| Bảo hiểm mô phỏng chịu | 540.000 | 540.000 |
| Tiền thu gốc từ người bệnh | 480.000 | 480.000 |
| Tiền hoàn thành công | 0 | 120.000 |
| Tiền thuần đã nhận từ người bệnh | 480.000 | 360.000 |
| Phải hoàn còn mở | 120.000 | 0 |
| Tiền bảo hiểm đã nhận | 0 | 0 |
| Dự kiến thu bảo hiểm sau điều chỉnh | 540.000 | 540.000 |

Phí thuần = 1.200.000 − 300.000; phân bổ = 360.000 + 540.000. Lúc chờ hoàn, tiền thuần 480.000 − phải hoàn 120.000 + dự kiến thu 540.000 = 900.000; không được coi 480.000 là trách nhiệm cuối cùng của người bệnh. Giữ phiếu phí/phiếu thu gốc, tạo điều chỉnh tham chiếu D2, đề nghị/phê duyệt hoàn và giao dịch thành công riêng. Tài chính được phân quyền thực hiện/duyệt theo ma trận, nhân viên mở bàn giao không được hoàn. Lưu lịch sử yêu cầu 720.000 và quan hệ thay thế 540.000, theo dõi phản hồi để chỉ tính một nghĩa vụ hiện hành. Chưa có tiền bảo hiểm, nên không báo đã thu đủ; phản hồi tiếp nhận không phải chấp nhận chi trả.

**Bài 5.** Bàn giao do điều phối/nhân viên được cấp quyền phụ trách; kết quả do đơn vị phát hành phụ trách, V2 hiện hành theo quyết định đã duyệt nhưng phân phối tới K còn chờ xác nhận; định danh do quản lý hồ sơ xác minh, chưa gộp; lịch do bộ phận lịch giải quyết xung đột, chưa xác nhận đặt trùng. Mẫu hiển thị với người có quyền: mã lượt; V2 “hiện hành, thay thế V1”, tác giả/lý do/mốc phê duyệt-phát hành; V1 “bản trước, không còn hiện hành” với liên kết lịch sử có kiểm soát; K “đã nhận V1, V2 chờ xác nhận”. Bốn tiêu chí tối thiểu: (1) quyền `HT-E` gửi sửa `RES-E` phải bị chặn; (2) V2 phát hành không xóa V1 và phân biệt trạng thái gửi/nhận; (3) cảnh báo trùng không đổi chủ thể lượt khi chưa xác minh/phê duyệt; (4) `APT-E2` xung đột không được xác nhận chiếm cùng suất bằng quyền mở lại. Khi bàn giao hoàn tất và chính sách cho phép, đóng riêng cửa sổ tác nghiệp, thu hồi quyền; vẫn theo dõi K chờ nhận V2, hồ sơ chờ xác minh và lịch chờ xử lý với đúng người phụ trách. Lý do là các nhánh có quyền, điều kiện hoàn tất và bằng chứng độc lập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng nhãn “lượt đã đóng” để suy ra kết quả, phí và thanh toán đều đã hoàn tất?
2. Trong mô hình FHIR R4 đang tham chiếu, có thể tự đặt `Encounter.status=reopened` để biểu diễn mở lại tác nghiệp không? Vì sao?
3. `statusHistory`, `Provenance` và `AuditEvent` cung cấp ba góc nhìn khác nhau nào khi truy lại một lần can thiệp?
4. Tại sao một yêu cầu cập nhật đúng phiên bản vẫn có thể bị từ chối, còn một quyền hợp lệ vẫn chưa bảo đảm cập nhật không gây ghi mất dữ liệu?
5. Điều gì xảy ra nếu hệ thống tăng số lượt phục vụ sau mỗi lần mở rồi đóng cửa sổ hành chính?
6. Khi bên nhận xác nhận đã nhận yêu cầu bảo hiểm điều chỉnh, vì sao chưa được hiển thị “đã thu tiền bảo hiểm” hoặc tự chuyển phần chênh lệch sang người bệnh?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Các đối tượng có vòng đời riêng: tương tác có thể kết thúc nhưng kết quả chờ điều chỉnh, phí chờ điều chỉnh và tiền chờ hoàn. Một cờ chung sẽ che việc tồn đọng và làm đóng sai trách nhiệm.
2. Không. Bộ mã trạng thái R4 không có `reopened` và trường có ràng buộc bộ mã bắt buộc; ví dụ quản lý khóa tác nghiệp riêng. Mở lại hành chính không chứng minh tương tác phục vụ đã diễn ra lại.
3. `statusHistory` cho lịch sử các trạng thái của lượt; `Provenance` mô tả nguồn gốc, tác nhân và hoạt động tạo/sửa phiên bản; `AuditEvent` phục vụ kiểm tra các sự kiện truy cập/thao tác. Không phần nào tự thay thế quyết định duyệt và phạm vi quyền của ứng dụng.
4. Khớp phiên bản chỉ xử lý một điều kiện xung đột; người lưu có thể sai vai trò, sai trường hoặc đã hết quyền. Ngược lại, quyền đúng nhưng dựa trên bản cũ có thể ghi mất thay đổi mới nếu không kiểm soát phiên bản. Cần kiểm tra cả quyền hiện hành lẫn điều kiện dữ liệu tại lần ghi.
5. Báo cáo sẽ đếm nhiều lần cùng một tương tác, dù không có phục vụ mới; đối chiếu lịch, hàng đợi và sản lượng bị sai. Phải đếm theo sự kiện phục vụ đã thống nhất, giữ lần mở/đóng hành chính trong lịch sử riêng.
6. Xác nhận tiếp nhận chỉ là mốc tích hợp, không phải quyết định quyền lợi hay giao dịch tiền thành công. Tình trạng thanh toán phải dựa vào bằng chứng tương ứng; thay đổi trách nhiệm từng bên cần luồng đánh giá/phê duyệt riêng, không suy từ việc đã nhận thông điệp.

</details>

## Checklist nghiệm thu

- [ ] Phân loại mỗi yêu cầu thành đúng luồng, có bằng chứng và người chịu trách nhiệm quyết định.
- [ ] Quyền nêu mã cơ sở, lượt, tác vụ, người thực hiện, thao tác và danh sách trường; không có quyền sửa cả lượt ngầm định.
- [ ] Kiểm tra quyền đọc riêng với quyền ghi; người duyệt chỉ truy cập bằng chứng cần cho quyết định.
- [ ] Có phép thử từ chối ghi đúng lúc hết hạn, sau thu hồi và từ màn hình cũ, dùng giờ máy chủ đã thống nhất.
- [ ] Gửi kèm trường ngoài phạm vi bị từ chối, không cập nhật một phần âm thầm hoặc thay đổi `patientId`.
- [ ] Ghi đồng thời từ cùng bản cũ và gửi lại sau mất mạng không tạo hai tác động hợp lệ hoặc ghi mất thay đổi.
- [ ] Giữ được lần đóng gốc, phiên bản trước/sau, người thực hiện, lý do, giờ thực tế, giờ ghi và sự kiện đóng lại.
- [ ] Kết quả đã phát hành giữ V1, quan hệ với V2, quyền phát hành riêng và lịch sử phân phối/xác nhận từng bên.
- [ ] Hủy dịch vụ có xác minh trạng thái thực hiện; điều chỉnh phí, trách nhiệm, hoàn tiền và yêu cầu bảo hiểm theo dõi riêng, giữ chứng từ gốc.
- [ ] Đối chiếu được phí thuần bằng phân bổ từng bên và tách tiền đã nhận, đã hoàn, phải hoàn, dự kiến thu; không báo đã thu theo trạng thái gửi yêu cầu.
- [ ] Mở lại không tái chiếm suất lịch, không tăng số lượt phục vụ, không tự gộp hồ sơ hoặc tạo dịch vụ mới.
- [ ] Đóng phần hành chính thu hồi quyền nhưng vẫn hiển thị nhánh tồn đọng và người nhận xử lý; toàn bộ kiểm thử dùng dữ liệu giả lập, không có hướng dẫn chuyên môn.

## Tài liệu tham khảo

Các tài liệu dưới đây đã được mở đối chiếu ở phiên bản FHIR R4 v4.0.1. Chúng hỗ trợ khái niệm trạng thái, phiên bản và lưu vết; không quy định sẵn nút mở lại, thời hạn cấp quyền, ma trận duyệt hoặc chính sách hoàn tiền của ví dụ.

- [HL7 FHIR R4: Encounter, Detailed Descriptions](https://hl7.org/fhir/R4/encounter-definitions.html): tra cấu trúc trạng thái và lịch sử của lượt; chuyển trạng thái cần quy tắc nghiệp vụ nội bộ.
- [HL7 FHIR R4: EncounterStatus](https://hl7.org/fhir/R4/valueset-encounter-status.html): đối chiếu đầy đủ bộ mã trạng thái của lượt trong R4, tránh tự thêm mã `reopened` vào trường có bộ mã bắt buộc.
- [HL7 FHIR R4: HTTP, Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency): tham khảo cập nhật theo phiên bản để kiểm soát ghi đồng thời; cần kiểm tra khả năng hỗ trợ của máy chủ triển khai.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo mô tả nguồn gốc và hoạt động tạo/sửa một phiên bản dữ liệu.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ghi nhận sự kiện phục vụ kiểm tra truy cập và thao tác hệ thống.
- [HL7 FHIR R4: Security](https://hl7.org/fhir/R4/security.html): tham khảo ranh giới giữa mô hình trao đổi dữ liệu và cơ chế bảo vệ, phân quyền của hệ thống triển khai.

Không suy ra việc tuân thủ pháp luật hoặc quy định bảo hiểm chỉ từ việc lưu dữ liệu theo FHIR. Trước khi áp dụng thực tế, chủ sở hữu vận hành, quản lý hồ sơ, đơn vị phát hành và tài chính cần xác nhận chính sách phù hợp với phạm vi cơ sở và hệ thống liên quan.

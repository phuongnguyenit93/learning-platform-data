# Quyền tạo, xác nhận và thay đổi chỉ định theo vai trò được giao

> **Trọng tâm bài học:** phân quyền riêng cho nhập hộ, xác nhận, đề nghị và chấp nhận sửa/hủy trên đúng đối tượng, phạm vi, thời hạn và phiên bản. **Nguyên tắc cốt lõi:** một hành động chỉ có hiệu lực khi được kiểm tra tại điểm xử lý và phải giữ được người thao tác, người chịu trách nhiệm, bản trước/sau cùng tác động chuyển giao và viện phí; quyền nhập hoặc đã thu tiền không thay thế quyền xác nhận.

## Mục tiêu học tập

- Phân biệt trách nhiệm người nhập hộ, người cung cấp quyết định, người xác nhận, bộ phận thực hiện và viện phí bằng dữ liệu lưu tương ứng.
- Lập ma trận quyền cho tạo, xác nhận, sửa và hủy, có điều kiện về hành động, đối tượng, phạm vi và thời hạn.
- Mô tả luồng thay thế phiên bản và xử lý hai thứ tự giữa bắt đầu thực hiện với chấp nhận thay đổi.
- Tính riêng nghĩa vụ, tiền ròng, công nợ và phải hoàn của từng bên trong ca giả lập.
- Viết tiêu chí nghiệm thu và dấu vết đủ để kiểm chứng quyền hết hạn, bản cũ, yêu cầu hủy và thông báo nhận lặp.

## Phạm vi bài học

Trong vận hành y tế, một dòng chỉ định có thể đi qua nhiều người: người tiếp nhận thông tin, người nhập hộ, người có thẩm quyền xác nhận, bộ phận thực hiện và bộ phận viện phí. Hệ thống cần diễn đạt đúng trách nhiệm của từng người, thay vì ghi chung mọi thao tác vào tên người đang đăng nhập hoặc cho rằng ai nhìn thấy nút cũng có quyền quyết định.

Bài học thuộc BUSINESS_DOMAIN_HEALTHCARE, tập trung vào luồng vận hành từ lịch, tiếp nhận, lượt, chỉ định và kết quả đến viện phí/bảo hiểm. Kiến thức BA nền tảng như tác nhân, use case, trạng thái, quy tắc nghiệp vụ và tiêu chí nghiệm thu được vận dụng trực tiếp, không trình bày lại thành khóa BA tổng quát.

**Giới hạn:** mọi mã, số tiền, tỷ lệ phân bổ và tình huống dưới đây đều giả lập. Bài học không xác định ai có thẩm quyền chuyên môn theo pháp luật tại một địa phương, không đưa tiêu chí chỉ định, chẩn đoán hoặc điều trị. Đầu vào về quyết định chuyên môn phải do vai trò có thẩm quyền của đơn vị cung cấp theo quy trình được phê duyệt. Phân tích ở đây bắt đầu từ việc nhận, xác nhận, chuyển giao và lưu vết đầu vào đó.

## 1. Xác định đúng đối tượng trước khi phân quyền

Không nên áp dụng một quyền rộng tên là `sửa hồ sơ` cho tất cả dữ liệu liên quan đến người bệnh. Các đối tượng có vòng đời và chủ thể chịu trách nhiệm khác nhau.

| Đối tượng | Ý nghĩa trong bài | Không được suy ra từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin liên kết của người bệnh giả lập | Có hồ sơ không có nghĩa đã có lịch, lượt hoặc chỉ định hợp lệ |
| Lịch hẹn | Kế hoạch sử dụng khung thời gian, nguồn lực | Lịch được xác nhận không thay thế xác nhận chỉ định |
| Lượt tiếp nhận | Bối cảnh vận hành tại cơ sở, đơn vị, thời điểm cụ thể | Có lượt không đồng nghĩa mọi tài khoản tại cơ sở được sửa mọi chỉ định của lượt |
| Chỉ định dịch vụ | Yêu cầu dịch vụ có người chịu trách nhiệm, nội dung và phiên bản xác nhận | Người nhập hộ không tự trở thành người quyết định |
| Lần thực hiện | Bản ghi bộ phận tiếp nhận và thực hiện theo chỉ định đã xác nhận | Nhân viên thực hiện không được tự thay đổi nội dung đã xác nhận vì thuận tiện |
| Kết quả | Sản phẩm/bản ghi đầu ra, có quy trình phát hành và hiệu chỉnh riêng | Sửa hoặc hủy chỉ định không xóa kết quả đã phát hành |
| Khoản viện phí | Nghĩa vụ thu, điều chỉnh, phân bổ, hoàn tiền và công nợ | Đã thu tiền không chứng minh chỉ định đã được xác nhận đúng thẩm quyền |

Ví dụ, nhân viên tiếp nhận có quyền sửa số điện thoại liên hệ theo quy trình định danh nhưng chưa chắc được đổi liên kết lượt của một chỉ định đã xác nhận. Việc đổi liên kết có thể ảnh hưởng đến bộ phận thực hiện, nguồn chi trả và lịch sử kết quả. Cần một luồng hiệu chỉnh được phê duyệt, không sửa như lỗi gõ thông thường.

Ba bất biến quan trọng:

1. Bộ phận thực hiện chỉ nhận bản chỉ định đang có hiệu lực và đã được xác nhận đúng thẩm quyền trong phạm vi được giao.
2. Mọi thay đổi đã được chấp nhận phải giữ được quan hệ với nội dung cũ, người yêu cầu, người nhập và người xác nhận tương ứng.
3. Trạng thái chỉ định, trạng thái kết quả và trạng thái viện phí được liên kết nhưng không bị gộp thành một trạng thái duy nhất.

## 2. Tách năm trách nhiệm thường bị nhập nhằng

Một người có thể được giao nhiều vai trò, nhưng mỗi hành động vẫn cần ghi rõ người đó đang thực hiện trách nhiệm nào.

| Trách nhiệm | Câu hỏi phải trả lời | Ví dụ dữ liệu lưu |
|---|---|---|
| Người cung cấp quyết định đầu vào | Ai chịu trách nhiệm về quyết định được đưa vào luồng? | `decision_owner_id`, tham chiếu nguồn quyết định được phép dùng |
| Người thao tác | Ai thực sự đăng nhập và gửi lệnh? | `actor_id`, mã phiên, kênh nhập |
| Người nhập hộ | Ai chuyển thông tin có sẵn vào biểu mẫu? | `entered_by`, `entry_mode=ON_BEHALF` |
| Người xác nhận | Ai có thẩm quyền chấp nhận đúng nội dung/phiên bản? | `confirmed_by`, `confirmed_revision`, thời điểm xác nhận |
| Người/bộ phận tiếp nhận thực hiện | Ai nhận việc theo bản đã có hiệu lực? | `accepted_by`, `accepted_revision`, đơn vị thực hiện |

`decision_owner_id` do nhân viên nhập vào chỉ là một trường dữ liệu cần kiểm chứng, không phải quyền đăng nhập hoặc bằng chứng người đó đã xác nhận. Hệ thống không được cho nhân viên nhập hộ lựa chọn tên một người có quyền rồi tự chuyển chỉ định sang trạng thái đã xác nhận.

Nếu quy trình cho phép một người vừa soạn vừa xác nhận, hệ thống vẫn lưu hai sự kiện với vai trò và phiên bản cụ thể. Nếu chính sách yêu cầu tách người lập và người duyệt cho một loại thao tác, cùng một tài khoản không được thực hiện cả hai bước. Quy tắc này phải được quyết định và cấu hình theo từng quy trình, không suy ra từ việc hai nút xuất hiện trên cùng một màn hình.

Quyền quản trị tài khoản cũng khác quyền xác nhận chỉ định. Người cấp vai trò không mặc nhiên có quyền dùng vai trò đó để xử lý nghiệp vụ.

## 3. Ma trận quyền phải là quyền trên hành động và phạm vi

Ma trận sau là thiết kế minh họa. Các tên vai trò biểu thị trách nhiệm được đơn vị giao, không khẳng định một chức danh cụ thể đương nhiên có quyền chuyên môn.

| Hành động | Tiếp nhận/nhập hộ được giao | Vai trò có thẩm quyền xác nhận trong phạm vi | Bộ phận thực hiện được giao | Viện phí được giao | Quản trị phân quyền | Kiểm tra/audit |
|---|---|---|---|---|---|---|
| Tạo nháp | Có điều kiện | Có điều kiện | Chỉ nếu được giao thêm quyền riêng | Không mặc định | Không mặc định | Không |
| Nhập hộ theo nguồn hợp lệ | Có điều kiện | Có điều kiện | Không mặc định | Không | Không mặc định | Không |
| Gửi chờ xác nhận | Có điều kiện | Có điều kiện | Không mặc định | Không | Không mặc định | Không |
| Xác nhận nội dung chỉ định | Không chỉ vì có quyền nhập hộ | Có điều kiện | Không chỉ vì nhận thực hiện | Không | Không chỉ vì quản trị hệ thống | Không |
| Đề nghị thay đổi hoặc hủy | Có điều kiện, ghi lý do | Có điều kiện | Có thể gửi yêu cầu theo phạm vi | Chỉ yêu cầu liên quan tài chính, không đổi nội dung chỉ định | Không mặc định | Không |
| Chấp nhận thay đổi/hủy nghiệp vụ | Không mặc định | Có điều kiện và theo trạng thái | Chỉ bước phối hợp được giao | Không thay vai trò xác nhận | Không mặc định | Không |
| Ghi nhận tiếp nhận/bắt đầu/hoàn thành thực hiện | Không mặc định | Không chỉ vì đã xác nhận | Có điều kiện | Không | Không mặc định | Không |
| Lập điều chỉnh viện phí/hoàn tiền | Không mặc định | Không chỉ vì xác nhận chỉ định | Không | Có điều kiện, theo phân cấp tài chính | Không mặc định | Không |
| Cấp, thu hồi quyền | Không | Không mặc định | Không | Không mặc định | Theo phân công, có kiểm soát riêng | Không |
| Xem dấu vết chi tiết | Theo nhu cầu công việc | Theo phạm vi | Theo phạm vi | Phần cần cho đối soát | Không mặc định toàn bộ nội dung | Theo nhiệm vụ kiểm tra |

“Có điều kiện” phải được phân rã thành điều kiện có thể kiểm thử, ít nhất gồm:

- Tài khoản và phân công đang có hiệu lực tại thời điểm xử lý lệnh.
- Đúng cơ sở, đơn vị, nhóm dịch vụ và quan hệ công việc được giao.
- Đúng đối tượng và trạng thái: sửa nháp khác sửa bản đã được xác nhận.
- Đúng trường dữ liệu: sửa ghi chú vận hành không mặc nhiên được đổi dịch vụ hoặc số lượng.
- Đúng khoảng hiệu lực của ủy quyền, giới hạn ủy quyền và yêu cầu tách nhiệm vụ nếu có.
- Đúng phiên bản đang xử lý, không xác nhận nội dung đã bị thay thế.

Ví dụ, vai trò `ORDER_CONFIRMER` được giao ở cơ sở `CS-A`, đơn vị `DV-01`, nhóm dịch vụ `NHOM-X` không cho phép xác nhận một chỉ định ở `CS-B` chỉ vì người đó mở được danh sách liên cơ sở. Quyền xem, quyền đề nghị và quyền chấp nhận là ba quyền riêng.

Không thiết kế “quản lý được làm tất cả”. Nếu cần xử lý ngoại lệ, phải định nghĩa ngoại lệ được phép, người phê duyệt, phạm vi, thời hạn và dấu vết. Bài học không cung cấp cơ chế vượt kiểm soát hoặc hướng dẫn khai thác hệ thống.

Để tra cứu cách kết hợp thuộc tính người dùng, đối tượng, hành động và điều kiện môi trường khi xét quyền, xem [NIST SP 800-162 về ABAC](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). Ma trận và tên vai trò ở đây là thiết kế giả lập của đơn vị, không phải quy định thẩm quyền chuyên môn của NIST.

## 4. Các mốc quyết định và trạng thái

Có thể dùng vòng đời minh họa sau cho chỉ định:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Người được giao tạo nháp
    DRAFT --> PENDING_CONFIRMATION: Gửi đủ đầu vào
    PENDING_CONFIRMATION --> DRAFT: Trả lại để bổ sung
    PENDING_CONFIRMATION --> CONFIRMED: Vai trò có thẩm quyền xác nhận phiên bản
    DRAFT --> CANCELLED: Bỏ nháp có lưu vết theo quy trình
    PENDING_CONFIRMATION --> CANCELLED: Rút yêu cầu đúng quyền
    CONFIRMED --> IN_PROGRESS: Bắt đầu theo đúng bản hiệu lực
    CONFIRMED --> CANCELLED: Hủy được chấp nhận và hoàn tất phối hợp
    IN_PROGRESS --> COMPLETED: Ghi nhận hoàn thành theo phân công
    COMPLETED --> [*]
    CANCELLED --> [*]
```

Đây là sơ đồ tối giản của vòng đời chính, không phải toàn bộ trạng thái của yêu cầu sửa/hủy. Một chỉ định `CONFIRMED` có thể có một **yêu cầu thay đổi đang chờ**. Yêu cầu đó là đối tượng riêng, không tự chuyển nội dung đang hiệu lực thành nội dung mới.

Các mã trạng thái trong sơ đồ là mã nghiệp vụ nội bộ, không phải bộ mã `ServiceRequest.status` của FHIR. [HL7 FHIR R4 ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html) phân biệt bên yêu cầu, bên thực hiện và quan hệ thay thế giữa yêu cầu; khi liên thông phải đặc tả ánh xạ riêng, không đổi tên mã nội bộ rồi coi là đã tuân thủ chuẩn. `replaces` giữa các yêu cầu cũng không mặc nhiên đồng nhất với tăng số phiên bản trong cùng một chỉ định của ca này.

| Mốc quyết định | Đầu vào phải có | Chủ thể quyết định | Kết quả nghiệp vụ |
|---|---|---|---|
| Có được lập nháp không? | Người bệnh/lượt được chọn, phạm vi nhập, nguồn đầu vào theo yêu cầu | Người lập và kiểm soát quyền của hệ thống | Nháp hoặc từ chối có lý do |
| Có đủ điều kiện gửi duyệt không? | Trường bắt buộc và nguồn quyết định có thể truy vết | Người gửi trong phạm vi được giao | Hồ sơ chờ xác nhận, chưa chuyển thực hiện |
| Có chấp nhận nội dung không? | Toàn bộ phiên bản cần xác nhận, nguồn quyết định, thẩm quyền hiện tại | Vai trò có thẩm quyền | Xác nhận đúng phiên bản hoặc trả lại/từ chối |
| Có được bắt đầu thực hiện không? | Bản hiệu lực, trạng thái và phân công bộ phận | Bộ phận thực hiện được giao | Chấp nhận bắt đầu theo đúng bản; tiếp nhận việc đơn thuần chưa phải bắt đầu |
| Có chấp nhận thay đổi/hủy không? | Nội dung trước/sau, lý do, trạng thái thực tế và tác động liên quan | Vai trò được giao cho từng bước | Bản mới, từ chối, hoặc chuyển luồng phối hợp |
| Có được ghi điều chỉnh tài chính không? | Thay đổi nghiệp vụ được chấp nhận, quy tắc giá/phân bổ và chứng từ gốc | Vai trò tài chính theo phân cấp | Khoản điều chỉnh/hoàn/công nợ riêng, có truy vết |

Không dùng việc thu tiền, in phiếu, phân công phòng hoặc có chữ ký dưới dạng ảnh đính kèm làm điều kiện thay thế cho xác nhận có thẩm quyền.

Nếu đơn vị cần tạm dừng giao việc khi đang xem xét thay đổi, hãy có trạng thái tạm giữ hoặc cờ điều phối được giao quyền rõ ràng. Tạo yêu cầu thay đổi **không tự mang nghĩa đã dừng thực hiện**. Màn hình phải cho biết bản nào vẫn hiệu lực và việc thực hiện có đang được phép tiếp tục hay đang được giữ theo một quyết định được lưu vết. Khi người dùng không có thẩm quyền quyết định tiếp tục hay giữ, chuyển việc đến người chịu trách nhiệm thay vì tự suy diễn.

## 5. Tạo nháp và nhập hộ: bảo toàn nguồn quyết định

### 5.1. Dữ kiện tối thiểu cho nháp

Một bản nháp có thể cần các trường sau, tùy loại dịch vụ và thiết kế được duyệt:

| Nhóm | Dữ liệu minh họa | Mục đích vận hành |
|---|---|---|
| Định danh | `patient_id`, `encounter_id`, cơ sở | Liên kết đúng người và đúng lượt |
| Nội dung được nhập | Mã dịch vụ, số lượng, đơn vị tính, đơn vị tiếp nhận dự kiến | Truyền đạt đầu vào đã được cung cấp, không tự tạo quyết định |
| Nguồn trách nhiệm | Người cung cấp quyết định, tham chiếu nguồn, thời điểm nguồn được lập | Phân biệt nguồn đầu vào và người nhập hộ |
| Người thao tác | Tài khoản, vai trò đang dùng, kênh, thời điểm | Xác định ai thực sự thao tác |
| Phạm vi | Cơ sở, đơn vị, mã phân công/ủy quyền nếu có | Kiểm tra quyền trên đúng đối tượng |
| Vòng đời | Trạng thái nháp, phiên bản nháp, lý do cập nhật | Ngăn dùng nháp như chỉ định đã xác nhận |

Thiếu thông tin làm căn cứ cho quyết định thì có thể lưu nháp chưa đầy đủ nếu chính sách cho phép, nhưng không tự điền thay bằng một giá trị “thường dùng” rồi gửi thực hiện. Dữ liệu chưa được xác nhận phải được biểu thị rõ.

### 5.2. Nhập hộ không phải đăng nhập hộ

Người nhập hộ sử dụng tài khoản của mình, ghi nhận đang nhập theo nguồn nào. Không dùng chung tài khoản, không ghi người có thẩm quyền là người thao tác khi người đó chưa thực hiện hành động tương ứng.

Luồng nhập hộ nên gồm:

1. Chọn đúng người bệnh giả lập và lượt đang xử lý.
2. Kiểm tra quyền nhập trong cơ sở/đơn vị tương ứng.
3. Ghi nguồn quyết định được phép dùng và người chịu trách nhiệm nguồn.
4. Nhập đúng nội dung đã nhận. Nếu nguồn thiếu hoặc mâu thuẫn, tạo yêu cầu làm rõ và giữ nháp.
5. Hiển thị bản tổng hợp để người có thẩm quyền đối chiếu.
6. Gửi chờ xác nhận; chưa phát hành nhiệm vụ cho bộ phận thực hiện.

Việc kiểm tra trường bắt buộc chỉ cho biết biểu mẫu đầy đủ, không chứng minh quyết định đầu vào phù hợp về chuyên môn. Hệ thống và người nhập hộ không thay thế người chịu trách nhiệm quyết định đó.

## 6. Xác nhận: chấp nhận đúng nội dung, đúng người, đúng thời điểm

Tại mốc xác nhận, hệ thống phải trình bày đủ nội dung mà người có thẩm quyền cần đối chiếu, trong phạm vi họ được phép xem. Không chỉ hiển thị một dòng “xác nhận tất cả” che khuất cơ sở, lượt, dịch vụ, số lượng hoặc bản thay đổi.

Một xác nhận hợp lệ về mặt vận hành cần gắn với:

- Danh tính đã được xác thực của người xác nhận.
- Vai trò và phạm vi phân công còn hiệu lực tại thời điểm hệ thống quyết định chấp nhận lệnh.
- Mã chỉ định và chính xác phiên bản được xem xét.
- Nguồn quyết định đầu vào và các điểm đang chờ làm rõ, nếu có.
- Thời điểm, kết quả kiểm tra quyền và bằng chứng xác nhận theo cơ chế của đơn vị.

Nếu nội dung thay đổi trong lúc người dùng đang mở màn hình, yêu cầu xác nhận bản cũ phải bị từ chối với lý do xung đột phiên bản. Hệ thống hiển thị lại nội dung mới để người đó quyết định; không tự áp xác nhận cũ lên bản mới.

Quyền cần được kiểm tra tại nơi thực thi nghiệp vụ, không chỉ khi dựng giao diện. Nút bị ẩn giúp giảm thao tác nhầm nhưng không phải nguồn quyết định quyền. Ngược lại, nút hiện do màn hình chưa cập nhật cũng không đủ cho phép lệnh được chấp nhận khi phân công đã hết hạn.

### Thu hồi và thay đổi phân công

- Người dùng bị thu hồi quyền sau khi mở biểu mẫu nhưng trước lúc gửi: kiểm tra lại tại thời điểm xử lý, không chấp nhận chỉ dựa vào quyền lúc mở màn hình.
- Người dùng có xác nhận hợp lệ trước thời điểm thu hồi: giữ nguyên sự kiện lịch sử và phân công đã áp dụng lúc đó. Nếu chính sách yêu cầu rà soát lại những việc chưa thực hiện, mở một nhiệm vụ rà soát riêng, không sửa người xác nhận cũ.
- Chỉ định đang chờ người có thẩm quyền nhưng người đó đổi đơn vị: định tuyến lại theo quy trình phân công, ghi người nhận mới và lý do. Không chuyển tên người xác nhận trên một sự kiện đã xảy ra.
- Nguồn đầu vào bị thu hồi hoặc cần làm rõ: đánh dấu yêu cầu xem xét, giao người có thẩm quyền xử lý trước bước được chính sách quy định. Không để nhân viên nhập hộ tự quyết định tiếp tục.

## 7. Sửa đổi: tách bản đề nghị và bản đang có hiệu lực

### 7.1. Phân loại theo ý nghĩa, không chỉ theo tên trường

| Loại thay đổi | Ví dụ giả lập | Cách xử lý cần phân tích |
|---|---|---|
| Bổ sung ở nháp | Thêm tham chiếu nguồn còn thiếu | Người được quyền sửa nháp cập nhật, tăng phiên bản nháp và lưu vết |
| Hiệu chỉnh vận hành không đổi nội dung được xác nhận | Bổ sung ghi chú giao nhận theo danh sách trường cho phép | Quyền riêng, lịch sử thay đổi; không được dùng ghi chú để ghi đè nội dung chính |
| Thay đổi nội dung đã xác nhận | Đổi dịch vụ, số lượng, đơn vị tính hoặc thông tin làm đổi việc thực hiện | Lập đề nghị thay đổi, người có thẩm quyền chấp nhận bản mới theo trạng thái |
| Chuyển cơ sở/đơn vị hoặc liên kết lượt | Chuyển nơi tiếp nhận hoặc sửa liên kết nhầm | Đánh giá phạm vi quyền, việc đã chuyển giao, tài chính và liên kết kết quả; không coi là sửa nhãn |
| Chỉ điều chỉnh tài chính | Áp dụng lại biểu giá/nguồn chi trả theo quyết định tài chính có thẩm quyền | Luồng tài chính riêng; không sửa lùi nội dung chỉ định để hợp thức hóa chứng từ |
| Hiệu chỉnh sau khi có kết quả | Phát hiện sai liên kết hoặc thông tin cần hiệu chỉnh | Quy trình hiệu chỉnh có kiểm soát, giữ nguồn gốc kết quả và các bản đã phát hành |

Một trường trông “hành chính” vẫn có thể ảnh hưởng đến quyền, nguồn chi trả hoặc liên kết kết quả. BA cần xác định trường có ý nghĩa gì đối với các bên trước khi xếp nó vào nhóm được sửa trực tiếp.

### 7.2. Ba loại phiên bản không nên gộp

1. **Phiên bản nghiệp vụ:** nội dung nào được người có thẩm quyền xác nhận, ví dụ `revision=2`.
2. **Phiên bản khóa cập nhật:** giá trị giúp phát hiện hai người cùng sửa, ví dụ `row_version=18`. Một thay đổi ghi chú có thể tăng giá trị này nhưng không tạo quyết định nghiệp vụ mới.
3. **Phiên bản chính sách/phân công:** căn cứ quyền và quy tắc được áp dụng tại thời điểm hành động, ví dụ `policy_version=PV-07` cùng `assignment_id`.

Không cần bắt buộc dùng chính các tên trường trên, nhưng phải truy được ba ý nghĩa khác nhau. Sự kiện “ai đã xác nhận bản nào” không thể được khôi phục chắc chắn nếu hệ thống chỉ giữ bản ghi cuối cùng và một cột `updated_by`.

### 7.3. Quy tắc thay thế

Trong bài, chỉ định `CD-004` giữ cùng mã gốc và có các phiên bản nghiệp vụ nối tiếp. Khi phiên bản 2 được chấp nhận thay phiên bản 1:

- Phiên bản 1 vẫn tồn tại và được đánh dấu bị thay thế kể từ thời điểm chấp nhận phiên bản 2.
- Phiên bản 2 chỉ có hiệu lực sau khi đủ xác nhận/phối hợp bắt buộc, không phải khi nhân viên nhập xong.
- Có liên kết `supersedes_revision=1`, lý do và người chấp nhận.
- Bộ phận thực hiện nhận thông báo rõ bản mới thay bản nào; việc tiếp nhận lại phải gắn đúng phiên bản.
- Bản phiếu hoặc nhiệm vụ cũ không được coi là lệnh hiện hành sau khi đã bị thay thế. Màn hình kiểm tra hiệu lực phải chỉ ra bản hiện tại.

Một đơn vị cũng có thể dùng mô hình hủy và lập chỉ định mới. Khi đó phải có quan hệ thay thế giữa hai mã, không tạo một bản mới không liên kết khiến người nhận có thể hiểu là hai việc độc lập. Không trộn hai mô hình trong cùng một luồng mà không định nghĩa rõ.

## 8. Hủy: yêu cầu hủy và hủy được chấp nhận là hai sự kiện

Người được phép đề nghị hủy có thể không phải người được phép chấp nhận hủy. Màn hình phải phân biệt ít nhất: ai đề nghị, lý do, trạng thái phối hợp, ai quyết định và việc nào thực tế đã xảy ra.

| Trạng thái thực tế khi nhận yêu cầu | Hướng xử lý minh họa |
|---|---|
| Còn là nháp chưa chuyển giao | Người có quyền bỏ/rút nháp thực hiện theo quy trình; vẫn giữ dấu vết cần thiết |
| Chờ xác nhận | Rút yêu cầu hoặc trả lại theo quyền, không ghi như đã từng thực hiện dịch vụ |
| Đã xác nhận, chưa bắt đầu | Người có thẩm quyền xem xét; phối hợp thu hồi nhiệm vụ, kiểm tra tài chính trước khi hoàn tất trạng thái hủy theo thiết kế |
| Bộ phận thực hiện đã bắt đầu | Chuyển luồng phối hợp chuyên trách được duyệt; ghi nhận phần việc thực tế, không tự hoàn tác như chưa bắt đầu |
| Đã hoàn thành hoặc đã phát hành kết quả | Không dùng thao tác hủy đơn giản để xóa lịch sử; mở luồng hiệu chỉnh/điều chỉnh phù hợp do người được giao xử lý |

Một yêu cầu “hủy vì nhập nhầm” không tự chứng minh chưa thực hiện. Cần kiểm tra trạng thái từ bộ phận chịu trách nhiệm thực hiện và xử lý xung đột trước khi chấp nhận chuyển trạng thái.

Tương tự, chỉ định đã hủy không tự động có nghĩa tiền đã hoàn. Có thể tồn tại đồng thời:

- Chỉ định: `CANCELLED`.
- Khoản điều chỉnh viện phí: đã được phê duyệt.
- Lệnh hoàn tiền: chờ thực hiện.
- Tiền thực hoàn: chưa ghi nhận.

Người xem cần thấy trạng thái của từng phần để không hứa sai với người bệnh giả lập hoặc ghi nhận sai công nợ. Chính sách về phần đã thực hiện, phần còn phải thu và điều kiện hoàn tiền phải do đơn vị cung cấp; không suy ra từ tên dịch vụ hay trạng thái hủy.

## 9. Từ chối an toàn và bàn giao có người chịu trách nhiệm

Từ chối an toàn là không ghi nhận một hành động chưa đủ căn cứ, đồng thời chỉ rõ cách đưa công việc về đúng người. Không nên chỉ hiện “có lỗi” rồi để người dùng thử thay thông tin đến khi được chấp nhận.

| Tình huống | Không được làm | Phản hồi và bước tiếp theo |
|---|---|---|
| Không thuộc cơ sở/đơn vị được giao | Tự mở rộng phạm vi vì cùng hệ thống | Không ghi thay đổi; thông báo thiếu phạm vi ở mức người dùng được biết, chuyển yêu cầu phân công |
| Ủy quyền hết hạn | Dùng lại quyền lúc mở màn hình | Từ chối lệnh hiện tại, giữ nháp nếu được phép, chỉ định người tiếp nhận theo quy trình |
| Nguồn quyết định thiếu/mâu thuẫn | Người nhập tự chọn một phương án | Giữ nháp hoặc trả lại, yêu cầu vai trò có thẩm quyền làm rõ |
| Phiên bản đã thay đổi | Ghi đè hoặc tự xác nhận lại bản mới | Hiển thị chênh lệch phù hợp quyền, yêu cầu xem xét lại |
| Thực hiện đã bắt đầu khi có đề nghị hủy | Đánh dấu hủy để khớp yêu cầu từ quầy | Ghi nhận xung đột, định tuyến phối hợp; không tuyên bố hủy thành công |
| Không có người xác nhận được phân công | Cho tài khoản quản trị xác nhận thay theo mặc định | Đưa vào hàng đợi có đầu mối, ưu tiên và thời hạn theo quy trình được duyệt |
| Không đọc được trạng thái quyền hoặc trạng thái thực hiện | Cho qua vì người dùng đang cần nhanh | Chưa chấp nhận hành động phụ thuộc dữ kiện đó; nêu trạng thái chưa xác định và chuyển quy trình dự phòng được duyệt |
| Đồng bộ viện phí chưa nhận bản mới | Sửa tay số tiền không liên kết chứng từ gốc | Đánh dấu chờ đối soát, giao việc cho đầu mối; không báo đã hoàn tất toàn bộ |

Thông báo không được làm lộ người bệnh, cơ sở hoặc nội dung ngoài phạm vi của người nhận. Có thể trả mã yêu cầu hỗ trợ và lý do tổng quát cho người dùng, trong khi ghi căn cứ chi tiết vào vùng audit chỉ người có nhiệm vụ được truy cập.

Nếu có quy trình vận hành dự phòng khi hệ thống gián đoạn, phải ghi rõ ai được tiếp nhận, ai quyết định, nguồn ghi nhận và cách nhập bù/đối soát sau đó. Không biến quy trình dự phòng thành quyền vượt kiểm soát thường trực. Nội dung chuyên môn và mức ưu tiên chăm sóc do người có thẩm quyền của đơn vị xử lý, không do quy tắc trong bài học quyết định.

## 10. Audit phải trả lời được cả quyền lẫn nội dung

Nhật ký cần đủ để tái dựng: ai yêu cầu, ai thao tác, theo quyền nào, trên bản nào, hệ thống quyết định ra sao, và đã thông báo cho bên nào. Nhật ký “cập nhật thành công” không đủ.

Một sự kiện minh họa:

```json
{
  "event_id": "EVT-GIA-LAP-018",
  "correlation_id": "CHANGE-CD-004-02",
  "command_id": "CMD-CD-004-CONFIRM-02",
  "event_type": "ORDER_REVISION_CONFIRMED",
  "actor_id": "U-XACNHAN-02",
  "acting_role": "ORDER_CONFIRMER",
  "assignment_id": "PC-CS-A-DV01-02",
  "policy_version": "PV-07",
  "scope": {
    "facility_id": "CS-A",
    "unit_id": "DV-01",
    "service_group": "NHOM-X"
  },
  "order_id": "CD-004",
  "previous_revision": 1,
  "confirmed_revision": 2,
  "entered_by": "U-NHAPHO-01",
  "decision_source_ref": "NGUON-GIA-LAP-02",
  "change_reason": "Theo dau vao thay doi da duoc cung cap",
  "authorization_result": "ALLOWED",
  "business_result": "REVISION_REPLACED",
  "occurred_at": "2026-01-15T09:20:00+07:00"
}
```

Các giá trị trên chỉ minh họa cấu trúc sự kiện nội bộ, không phải payload FHIR AuditEvent, dữ liệu người bệnh hoặc cơ chế chứng thực thực tế. Trong thiết kế thật, nội dung trước/sau có thể được lưu ở kho phiên bản được bảo vệ và nhật ký giữ tham chiếu, tránh nhân bản toàn bộ dữ liệu nhạy cảm vào mọi log.

Khi cần liên thông, [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) giúp tra nguồn hình thành/sửa một phiên bản và các tác nhân tham gia; [FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) giúp tra cấu trúc ghi sự kiện, chủ thể và kết quả. Hai loại bằng chứng bổ trợ nhau, không thay thế việc đơn vị quy định ai được xác nhận hoặc phê duyệt hoàn tiền.

Cần lưu thêm hoặc liên kết được:

- Bản trước và bản sau, trường thay đổi, lý do và nguồn yêu cầu.
- Hành động bị từ chối, loại từ chối và căn cứ quyền tại thời điểm đó, với mức chi tiết phù hợp bảo mật.
- Việc bộ phận thực hiện tiếp nhận bản nào, thời điểm và kết quả thông báo thay thế/thu hồi.
- Mã điều chỉnh viện phí, hoàn tiền, công nợ và trạng thái đối soát liên quan.
- Sự kiện cấp/thu hồi phân công ảnh hưởng đến hành động, thay vì chỉ nhìn danh sách quyền hiện tại.

Người dùng không được sửa hoặc xóa lịch sử để thay lý do sau sự kiện. Nếu cần bổ sung giải trình, tạo sự kiện bổ sung có người lập và thời điểm riêng. Truy cập nhật ký cũng phải được phân quyền và lưu vết; tài khoản quản trị kỹ thuật không mặc nhiên được đọc toàn bộ nội dung nhạy cảm.

## 11. Sản phẩm mẫu: nhập hộ, thay đổi có xác nhận và đối soát từng bên

### 11.1. Bối cảnh và dữ kiện

Tất cả dữ liệu sau thuộc một ca học tập độc lập tại cơ sở giả lập `CS-A`, đơn vị `DV-01`:

- Hồ sơ người bệnh: `NB-004`; lượt tiếp nhận: `LUOT-004`; lịch hẹn liên quan: `LH-004`.
- Chỉ định: `CD-004`, dịch vụ giả lập `DV-X`; không mô tả nội dung chuyên môn của dịch vụ.
- `U-NHAPHO-01`: được nhập nháp, gửi xác nhận và đề nghị thay đổi tại `CS-A/DV-01`, không có quyền xác nhận.
- `U-XACNHAN-02`: vai trò có thẩm quyền xác nhận trong đúng phạm vi `CS-A/DV-01/NHOM-X`; phân công còn hiệu lực suốt các lần xác nhận trong ca.
- `U-THUCHIEN-03`: được tiếp nhận và cập nhật tiến độ thực hiện, không có quyền sửa nội dung chỉ định đã xác nhận.
- `U-VIENPHI-04`: được lập chứng từ điều chỉnh; lệnh hoàn và phê duyệt hoàn tuân theo phân cấp tài chính riêng.
- Nguồn đầu vào `NGUON-GIA-LAP-01` cung cấp số lượng 2. Nguồn thay đổi hợp lệ `NGUON-GIA-LAP-02` sau đó cung cấp số lượng 1. Bài học không xác lập lý do hoặc tiêu chí chuyên môn cho hai quyết định này.
- Đơn giá cố định giả lập: 600.000 đồng/đơn vị. Trong ca này không có thuế, phí hay làm tròn bổ sung.
- Theo thỏa thuận giả lập đã được xác nhận cho ca: người bệnh chịu 1/3, bên bảo hiểm giả lập chịu 2/3. Đây không phải quyền lợi bảo hiểm thực tế và không được suy rộng sang ca khác.
- Tại mốc thay đổi được xem xét, bộ phận thực hiện xác nhận chưa bắt đầu dịch vụ; chưa có kết quả.

### 11.2. Dòng sự kiện và điểm kiểm soát

| Mốc | Hành động | Kiểm soát và kết quả |
|---|---|---|
| A | Người nhập hộ tạo nháp số lượng 2 theo nguồn 01 | Ghi đúng người thao tác và người chịu trách nhiệm nguồn; trạng thái `DRAFT` |
| B | Người nhập hộ gửi chờ xác nhận | Kiểm tra trường bắt buộc và quyền gửi; chưa phát hành nhiệm vụ thực hiện |
| C | Người có thẩm quyền đối chiếu và xác nhận phiên bản 1 | Kiểm tra phạm vi/phân công hiện tại; ghi `confirmed_revision=1`; bản 1 có hiệu lực |
| D | Bộ phận viện phí lập nghĩa vụ theo bản 1, thu người bệnh 400.000 đồng và nhận bảo hiểm 500.000 đồng | Ghi riêng hai nguồn; bảo hiểm còn phải trả 300.000 đồng |
| E | Người nhập hộ nhận nguồn 02 và lập đề nghị số lượng 1 | Đề nghị trỏ về bản 1; không ghi đè bản 1, không tự điều chỉnh viện phí |
| F | Bộ phận thực hiện xác nhận chưa bắt đầu; người có thẩm quyền xem chênh lệch và chấp nhận phiên bản 2 | Tại thời điểm chấp nhận, kiểm tra lại quyền, phiên bản và điều kiện trạng thái; bản 2 thay bản 1 |
| G | Bộ phận thực hiện nhận thông tin thay thế, xác nhận tiếp nhận bản 2 | Nhiệm vụ bản 1 không còn được dùng để bắt đầu; lưu xác nhận tiếp nhận bản 2 |
| H | Viện phí đối soát bản 2 và lập điều chỉnh giảm 600.000 đồng | Liên kết chứng từ gốc, phân bổ giảm đúng từng bên; không sửa xóa chứng từ bản 1 |
| I | Hoàn tiền theo đúng phê duyệt tài chính và người nhận từng khoản | Hoàn người bệnh 200.000 đồng; hoàn bên bảo hiểm 100.000 đồng; chỉ báo hoàn tất khi có chứng từ thực hoàn |

Trong khoảng E đến trước F, bản 1 vẫn là bản có hiệu lực theo quy tắc của tình huống. Đơn vị phải hiển thị có đề nghị thay đổi và điều phối việc tạm giữ nếu quy trình yêu cầu. Ca này giả định chưa bắt đầu tại F; nếu bộ phận thực hiện đã bắt đầu thì không áp dụng nhánh thay đổi trước thực hiện này, mà chuyển luồng phối hợp đã được duyệt.

### 11.3. Đối soát nghĩa vụ, tiền đã nhận và khoản phải hoàn

**Trước thay đổi, theo phiên bản 1:**

| Bên chi trả | Nghĩa vụ ban đầu | Đã nhận | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh giả lập | 400.000 | 400.000 | 0 |
| Bảo hiểm giả lập | 800.000 | 500.000 | 300.000 |
| Tổng | 1.200.000 | 900.000 | 300.000 |

**Sau khi phiên bản 2 được chấp nhận và chứng từ điều chỉnh được ghi nhận, trước khi hoàn tiền:**

| Bên chi trả | Nghĩa vụ mới | Giảm nghĩa vụ | Tiền đã nhận chưa hoàn | Phải hoàn |
|---|---:|---:|---:|---:|
| Người bệnh giả lập | 200.000 | 200.000 | 400.000 | 200.000 |
| Bảo hiểm giả lập | 400.000 | 400.000 | 500.000 | 100.000 |
| Tổng | 600.000 | 600.000 | 900.000 | 300.000 |

Giải thích phần bảo hiểm: nghĩa vụ ban đầu 800.000 đồng, đã nhận 500.000 đồng nên còn phải thu 300.000 đồng. Sau điều chỉnh, nghĩa vụ chỉ còn 400.000 đồng. Khoản giảm 400.000 đồng làm hết 300.000 đồng còn phải thu và phát sinh 100.000 đồng phải hoàn. Không ghi “hoàn bảo hiểm 400.000 đồng” vì số đó là mức giảm nghĩa vụ, không phải số tiền đã thu thừa.

Sau khi cả hai khoản thực hoàn được xác nhận:

```text
Nghĩa vụ mới = 1 × 600.000 = 600.000 đồng
Người bệnh chịu = 200.000 đồng
Bảo hiểm chịu = 400.000 đồng

Tiền ròng người bệnh = 400.000 - 200.000 = 200.000 đồng
Tiền ròng bảo hiểm = 500.000 - 100.000 = 400.000 đồng
Tiền ròng tổng = 900.000 - 300.000 = 600.000 đồng
Công nợ phải thu còn lại = 0 đồng
Khoản phải hoàn còn lại = 0 đồng
```

Trước khi hoàn, tiền đang giữ 900.000 đồng gồm nghĩa vụ 600.000 đồng và khoản phải hoàn 300.000 đồng. Sau hoàn, tiền ròng mới bằng nghĩa vụ. Không so sánh “tổng tiền đã từng thu” với nghĩa vụ mới mà bỏ qua hoàn tiền.

Không hoàn khoản bảo hiểm sang tài khoản người bệnh chỉ vì cùng một chỉ định. Mỗi khoản điều chỉnh và hoàn gắn đúng bên đã chi trả, chứng từ gốc và quy trình được phép. Nếu thực tế hợp đồng quy định bù trừ thay vì hoàn, cần mô hình hóa riêng theo dữ kiện được cung cấp, không áp dụng giả định bù trừ vào ca này.

### 11.4. Ai chịu trách nhiệm cho từng kết quả?

- Người nhập hộ chịu trách nhiệm chuyển đúng đầu vào và khai báo đúng nguồn, không chịu thay trách nhiệm xác nhận quyết định.
- Người xác nhận chịu trách nhiệm cho hành động chấp nhận phiên bản thuộc phạm vi được giao; việc hệ thống tính ra số tiền không biến họ thành người phê duyệt hoàn tiền.
- Bộ phận thực hiện chịu trách nhiệm đối chiếu bản hiệu lực và phản hồi trạng thái thực tế; không sửa số lượng trên phiếu để bỏ qua bước xác nhận.
- Bộ phận viện phí chịu trách nhiệm dùng đúng bản và quy tắc phân bổ để điều chỉnh, đối soát công nợ, xử lý hoàn theo phân cấp; không tự tạo quyết định chỉ định nhằm làm khớp tiền.
- Người quản trị phân công chịu trách nhiệm về việc cấp/thu hồi quyền theo phê duyệt; không sửa lịch sử quyền để làm một thao tác trước đó trông hợp lệ.

### 11.5. Quyết định thiết kế và sản phẩm nghiệm thu

Bộ đầu ra của ca gồm ma trận quyền ở mục 3, sự kiện xác nhận ở mục 10, chuỗi A–I, hai bảng đối soát và các tiêu chí dưới đây. Khi kết thúc nhánh thành công, bản 2 có hiệu lực, bản 1 vẫn truy vết được, bộ phận thực hiện đã nhận bản 2 nhưng chưa bắt đầu; nghĩa vụ và tiền ròng đều là 600.000 đồng, không còn phải thu hoặc phải hoàn. Đây là hoàn tất **thay đổi và đối soát**, không phải hoàn thành dịch vụ.

1. **Tách người nhập khỏi người xác nhận:** nguồn 02 được lưu cùng người thao tác thực tế để chứng minh nội dung đến từ đâu; chọn tên người có quyền không tạo ra hành động xác nhận của họ.
2. **Tách đề nghị khỏi bản hiệu lực:** ở E, bản 1 chưa bị thay, tránh để bộ phận thực hiện nhận nội dung chưa được chấp nhận. Tạm giữ phải có quyết định và trạng thái riêng nếu quy trình yêu cầu.
3. **Gắn tiếp nhận và điều chỉnh với bản 2:** bước G chứng minh bên nhận đã biết bản thay thế; liên kết chứng từ ở H giúp đối soát mà không sửa xóa quá khứ.
4. **Tách giảm nghĩa vụ khỏi hoàn thực tế:** giảm 600.000 đồng chỉ phát sinh phải hoàn tổng 300.000 đồng vì còn 300.000 đồng công nợ bảo hiểm được xóa giảm; hoàn đúng từng bên và chỉ đóng sau bằng chứng thực hoàn.

| Mã | Given — Dữ kiện đã có | When — Hành động | Then — Kết quả nghiệm thu |
|---|---|---|---|
| MC-01 | Nháp theo nguồn 01; người nhập không có quyền xác nhận | Người nhập gửi chờ, người có thẩm quyền xác nhận đúng bản và phạm vi | Chỉ bước xác nhận hợp lệ mới làm bản 1 có hiệu lực; ghi hai người và hai sự kiện riêng |
| MC-02 | Bản 1 hiệu lực; nguồn 02 và đề nghị thay đổi; bộ phận thực hiện xác nhận chưa bắt đầu | Người có thẩm quyền chấp nhận đúng bản và bên thực hiện tiếp nhận bản 2 | Bản 2 thay bản 1 có lưu vết; bản 1 không dùng để bắt đầu nữa; dịch vụ chưa bị ghi hoàn thành |
| MC-03 | Bản 2 và điều chỉnh đã chấp nhận, tiền nhận theo bảng 11.3 | Hai khoản thực hoàn có chứng từ theo phân cấp | Tiền ròng người bệnh 200.000 đồng, bảo hiểm 400.000 đồng; phải thu/phải hoàn bằng 0; sự kiện H nhận lại không tạo giảm hoặc hoàn lần hai |
| MC-04 | Đề nghị đang chờ nhưng bộ phận thực hiện đã bắt đầu bản 1 trước khi xử lý thay thế | Người xác nhận gửi chấp nhận thay đổi trước thực hiện | Không chấp nhận theo nhánh MC-02; giữ sự kiện bắt đầu, chuyển phối hợp có đầu mối và audit; không tự đổi tiền hoặc xóa lịch sử |

**Nhánh biên bổ sung:** nếu tại F quyền xác nhận đã hết hạn hoặc không đọc được trạng thái thực hiện, chưa chấp nhận bản 2. Đề nghị vẫn được theo dõi, bản 1 chưa bị thay thế và việc tiếp tục hay tạm giữ do quy trình điều phối được duyệt quyết định; không áp các bảng “sau thay đổi” trước khi đủ căn cứ.

## 12. Đồng thời và liên thông: giữ đúng bản qua ranh giới hệ thống

### 12.1. Hai người cùng sửa

Người A mở bản 1. Người B đã được chấp nhận bản 2. Nếu A gửi yêu cầu dựa trên bản 1, hệ thống từ chối cập nhật cũ, trả mã xung đột và hướng dẫn xem bản hiện hành trong phạm vi quyền. Không hợp nhất tự động số lượng hoặc dịch vụ vì đó là nội dung cần người có thẩm quyền quyết định.

### 12.2. Bắt đầu thực hiện đồng thời với xác nhận thay đổi

Nếu lệnh bắt đầu thực hiện bản 1 và lệnh thay thế bản 1 cùng đến, hệ thống phải kiểm soát thứ tự tại điểm quyết định trạng thái:

- Nếu bắt đầu thực hiện đã được chấp nhận trước, yêu cầu thay đổi không còn đủ điều kiện của nhánh “chưa bắt đầu”; chuyển phối hợp.
- Nếu thay thế đã được chấp nhận trước, yêu cầu bắt đầu bản 1 bị từ chối vì bản cũ không còn hiệu lực; người nhận xem lại bản 2.

Không chấp nhận cả hai rồi chỉ sửa màn hình cho giống nhau. Cần bảo toàn sự kiện thực tế và trách nhiệm của bên đã nhận lệnh.

### 12.3. Chỉ định đã đổi nhưng viện phí chưa cập nhật

Không giả định mọi phân hệ cùng hoàn tất trong một thao tác. Có thể lưu trạng thái riêng như `financial_reconciliation=PENDING`, theo dõi thông báo chuyển giao và có hàng đợi đối soát được giao người xử lý.

Mỗi thông báo/điều chỉnh cần một khóa nghiệp vụ ổn định, ví dụ tổ hợp chỉ định, phiên bản và loại điều chỉnh, để nhận lại cùng một sự kiện không tạo thêm một khoản giảm hoặc một lệnh hoàn mới. Đây là yêu cầu chống ghi nhận lặp nghiệp vụ, không phải cơ chế bỏ qua phê duyệt.

Nếu chưa biết lệnh hoàn đã thành công hay chưa, phải kiểm tra trạng thái của lệnh cũ trước khi tạo lệnh mới. “Gửi lại” không đồng nghĩa “lập khoản hoàn khác”.

### 12.4. Dữ liệu kết quả đã tồn tại

Nếu phát hiện đã có kết quả gắn với phiên bản cũ, không chuyển liên kết sang bản mới một cách âm thầm. Phải giữ được nguồn gốc: kết quả phát sinh từ chỉ định/bản nào, ai phát hành, đã có hiệu chỉnh hay chưa. Người có thẩm quyền của quy trình kết quả quyết định bước tiếp theo; quyền sửa chỉ định không tự bao gồm quyền hiệu chỉnh hoặc thu hồi kết quả.

## 13. Dữ liệu và yêu cầu để BA bàn giao rõ ràng

### 13.1. Nhóm dữ liệu cốt lõi

| Nhóm đối tượng | Dữ liệu cần làm rõ | Câu hỏi thiết kế |
|---|---|---|
| Chỉ định gốc | Mã, người bệnh, lượt, cơ sở, đơn vị, trạng thái | Những liên kết nào được phép đổi, theo quy trình nào? |
| Phiên bản chỉ định | Số bản, nội dung, bản bị thay, người xác nhận, hiệu lực | Khi nào một bản mới thực sự thay bản cũ? |
| Yêu cầu thay đổi/hủy | Loại yêu cầu, bản cơ sở, chênh lệch, nguồn, lý do, trạng thái xử lý | Ai được đề nghị và ai được chấp nhận? |
| Phân công/ủy quyền | Người được giao, hành động, phạm vi, hiệu lực, người phê duyệt | Có yêu cầu tách nhiệm vụ không; có được ủy quyền tiếp không? |
| Tiếp nhận thực hiện | Bộ phận, người nhận, bản nhận, trạng thái thực tế | Bản thay thế đã được nhận và bản cũ đã được thu hồi chưa? |
| Giá và phân bổ | Mã biểu giá/bản giá, số lượng, đơn vị, nghĩa vụ từng bên | Thay đổi nào kích hoạt tính lại và ai phê duyệt? |
| Tài chính | Chứng từ gốc, điều chỉnh, tiền nhận, khoản hoàn, công nợ | Giảm nghĩa vụ khác số phải hoàn ở đâu? |
| Audit và đối soát | Tương quan sự kiện, người thao tác, căn cứ quyền, kết quả chuyển giao | Có dựng lại được diễn biến mà không sửa dữ liệu quá khứ không? |

Khi dùng giá chụp tại một thời điểm, phải xác định thời điểm chụp và quy tắc tính lại. Không lấy giá hiện tại trong danh mục để thay ngược giá lịch sử mà không có quyết định tài chính được phép. Ca học tập giữ nguyên đơn giá để tập trung vào trách nhiệm và số lượng.

### 13.2. Các quy tắc nghiệp vụ có thể bàn giao

- **QT-01:** quyền tạo nháp không bao gồm quyền xác nhận. Xác nhận phải kiểm tra vai trò, phạm vi, thời hạn và đúng bản.
- **QT-02:** chỉ định nhập hộ phải lưu người thao tác thực tế và nguồn quyết định; không thay người thao tác bằng tên người chịu trách nhiệm nguồn.
- **QT-03:** đề nghị thay đổi không ghi đè bản đang có hiệu lực. Thay thế chỉ xảy ra khi đủ điều kiện của luồng được duyệt.
- **QT-04:** yêu cầu dựa trên bản cũ không được ghi đè bản mới hoặc tự chuyển thành xác nhận bản mới.
- **QT-05:** bộ phận thực hiện chỉ bắt đầu theo bản còn hiệu lực và thuộc phân công; thay đổi/hủy phải phối hợp theo trạng thái thực tế.
- **QT-06:** hủy hoặc thay thế chỉ định không xóa chứng từ viện phí, kết quả hoặc nhật ký đã có.
- **QT-07:** tài chính theo dõi riêng nghĩa vụ, đã thu, còn phải thu và phải hoàn của từng bên; hoàn tiền theo phê duyệt tài chính riêng.
- **QT-08:** cấp hoặc thu hồi quyền có hiệu lực cho các hành động theo thời điểm được quy định, không chỉnh lại danh tính/sự kiện lịch sử.
- **QT-09:** khi quyền hoặc trạng thái quyết định chưa xác định, chưa chấp nhận hành động phụ thuộc chúng và bàn giao đúng đầu mối.
- **QT-10:** hoàn tất nghiệp vụ và hoàn tất liên thông/đối soát là các kết quả riêng; trạng thái chờ phải có người phụ trách và cách theo dõi.

### 13.3. Tiêu chí nghiệm thu minh họa

**TC-01: Người nhập hộ không tự xác nhận.** Với `U-NHAPHO-01` có quyền nhập nhưng không có quyền xác nhận trong ca, khi gửi hành động xác nhận, hệ thống không đổi chỉ định sang `CONFIRMED`, lưu kết quả từ chối phù hợp và không phát hành nhiệm vụ thực hiện. Nháp đã có không bị mất.

**TC-02: Đúng vai trò nhưng sai phạm vi.** Với một người xác nhận chỉ được giao `CS-A/DV-01`, khi xử lý chỉ định tại `CS-B`, hệ thống không chấp nhận vì vai trò trùng tên. Phản hồi không tiết lộ nội dung ngoài quyền xem.

**TC-03: Xác nhận đúng bản.** Với màn hình mở bản 1 nhưng bản 2 đã có hiệu lực, khi người dùng gửi xác nhận bản 1, hệ thống không áp hành động đó lên bản 2 và yêu cầu xem lại bản hiện hành.

**TC-04: Quyền hết hạn trong lúc mở biểu mẫu.** Với phân công hết hiệu lực trước lúc xử lý lệnh, hệ thống từ chối lệnh phụ thuộc phân công đó, ghi căn cứ thời điểm và đưa việc đến người có trách nhiệm theo quy trình.

**TC-05: Thay đổi đi trước thực hiện.** Khi bản 2 đã thay bản 1, lệnh bắt đầu thực hiện dựa trên bản 1 bị từ chối; chỉ bản 2 còn hiệu lực mới được xét tiếp nhận trong đúng phạm vi.

**TC-06: Đối soát đúng từng bên.** Với dữ kiện ca ở mục 11, sau điều chỉnh nghĩa vụ mới là 600.000 đồng, công nợ phải thu bằng 0 (không còn khoản bảo hiểm nợ 300.000 đồng), phát sinh phải hoàn người bệnh 200.000 đồng và bảo hiểm 100.000 đồng. Trước khi có chứng từ thực hoàn không được hiển thị “đã hoàn tiền”.

**TC-07: Nhận lại cùng một điều chỉnh.** Khi phân hệ tài chính nhận lại sự kiện điều chỉnh của cùng `CD-004`, cùng bản 2 và cùng loại điều chỉnh, hệ thống nhận diện việc đã xử lý, không giảm thêm 600.000 đồng hoặc tạo khoản hoàn thứ hai.

**TC-08: Có kết quả không bị xóa lịch sử.** Với một chỉ định đã có kết quả, yêu cầu hiệu chỉnh liên kết phải đi qua luồng được giao; kết quả và bản chỉ định gốc vẫn truy được, không bị xóa bởi thao tác hủy thông thường.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Một cột `created_by` đại diện cho cả người nhập và người quyết định | Không xác định được ai thực sự thao tác và ai chấp nhận | Giữ `entered_by`, nguồn quyết định và sự kiện `confirmed_by`/`confirmed_revision` riêng; không thay danh tính người nhập bằng người xác nhận |
| Phân quyền bằng chức danh chung, không có phạm vi | Người đúng vai trò nhưng sai cơ sở vẫn được xử lý | Gắn hành động với cơ sở, đơn vị, đối tượng và thời hạn |
| Thay số lượng trực tiếp trên bản đã xác nhận | Bộ phận thực hiện và viện phí có thể dùng hai nội dung khác nhau | Tạo đề nghị, xác nhận bản mới, chuyển giao có kiểm soát |
| Cho thu tiền xong là được thực hiện | Gộp phê duyệt tài chính với thẩm quyền chỉ định | Kiểm tra riêng bản chỉ định hiệu lực và trạng thái thanh toán theo quy trình |
| Hủy chỉ định bằng xóa dòng dữ liệu | Mất dấu phần đã thực hiện, kết quả, tiền và trách nhiệm | Hủy/hiệu chỉnh bằng trạng thái và bản ghi liên kết |
| Hoàn toàn bộ số giảm nghĩa vụ cho người bệnh | Sai bên nhận, sai công nợ bảo hiểm | Đối soát riêng từng bên, tách giảm nghĩa vụ với tiền thu thừa |
| Thông báo hoàn thành ngay khi gửi liên thông | Người dùng tưởng các bên đã cập nhật và tiền đã hoàn | Hiển thị chờ nhận/chờ đối soát/chờ hoàn, theo dõi đến kết quả thực |
| Sửa người xác nhận sau khi họ chuyển đơn vị | Làm sai lịch sử trách nhiệm | Giữ sự kiện cũ, thêm nhiệm vụ rà soát hoặc phân công mới |

## Bài thực hành

### Bài tập 1: Tách quyền và trách nhiệm

Tài khoản `A` được nhập hộ tại `CS-A/DV-01` đến 17:00. Tài khoản `B` có quyền xác nhận tại cùng phạm vi đến 16:00. Lúc 15:50, A gửi bản nháp đủ trường bắt buộc và nguồn hợp lệ; hệ thống đã chấp nhận gửi chờ xác nhận. B mở biểu mẫu lúc 15:55 nhưng đến 16:05 mới gửi xác nhận. Chưa có xác nhận nào khác và chưa thực hiện dịch vụ.

Hãy lập bảng: hành động nào đã được chấp nhận; hành động nào chưa đủ quyền tại thời điểm xử lý; trạng thái hiện tại; thông tin cần lưu audit; và người/bộ phận cần nhận việc tiếp theo. Không tự gia hạn phân công hoặc cho tài khoản quản trị xác nhận thay.

### Bài tập 2: Xung đột bản và thực hiện

Bản 1 của một chỉ định đang hiệu lực. Một đề nghị bản 2 đang chờ. Bộ phận thực hiện gửi lệnh bắt đầu theo bản 1 cùng lúc người có thẩm quyền gửi lệnh chấp nhận bản 2.

Hãy mô tả hai thứ tự sự kiện hợp lệ có thể xảy ra và phản hồi tương ứng. Chỉ rõ vì sao không thể vừa coi bản 1 đã bắt đầu bình thường, vừa coi bản 2 là thay đổi trước thực hiện mà không có bước phối hợp.

### Bài tập 3: Nghĩa vụ khác tiền hoàn

Một ca độc lập dùng đúng bộ số liệu của mục 11: bản 1 có số lượng 2, đơn giá 600.000 đồng, người bệnh chịu 1/3 và bảo hiểm giả lập chịu 2/3; đã thu người bệnh 400.000 đồng và bảo hiểm 500.000 đồng. Bản 2 có số lượng 1 đã được chấp nhận và lập chứng từ điều chỉnh; chỉ mới thực hoàn người bệnh 200.000 đồng, còn khoản hoàn bảo hiểm 100.000 đồng chưa thực hiện. Không có thuế, phí, làm tròn, thu hoặc hoàn nào khác.

Hãy tính tiền ròng đang giữ của từng bên, tổng tiền ròng, nghĩa vụ mới và khoản phải hoàn còn lại. Viết một câu trạng thái để người dùng không hiểu nhầm rằng toàn bộ ca đã hoàn tất tài chính. Sau đó liệt kê bằng chứng cần có trước khi đóng việc đối soát.

### Bài tập 4: Thiết kế luồng hủy sau khi có kết quả

Ca độc lập `CD-B4` ở trạng thái `COMPLETED`, bản nghiệp vụ 3, đã có kết quả `KQ-B4-v1` phát hành từ bản 3 và chứng từ viện phí gắn cùng chỉ định. Nhân viên `C` chỉ được xem và đề nghị hủy trong đúng đơn vị, không có quyền chấp nhận hủy, hiệu chỉnh kết quả hoặc hoàn tiền. C nhận thông tin “nhập nhầm” và gửi đề nghị. Không có quyết định hiệu chỉnh hay điều chỉnh tài chính được phê duyệt.

Thiết kế bảng bàn giao gồm tác nhân, việc được làm, việc cần quyết định riêng và bằng chứng; viết 4 tiêu chí Given–When–Then phủ: quyền của C, bảo toàn kết quả/bản gốc, phân cấp viện phí và nhận lại cùng đề nghị. Không quyết định nội dung chuyên môn hoặc tự tính khoản hoàn khi chưa có dữ kiện.

<details>
<summary>Đáp án gợi ý 4 bài thực hành</summary>

**Bài tập 1.**

| Thời điểm / hành động | Kết quả và trạng thái | Dấu vết / bàn giao |
|---|---|---|
| A gửi lúc 15:50 | Chấp nhận gửi nếu đầu vào đầy đủ; `PENDING_CONFIRMATION`, chưa chuyển thực hiện | A, nguồn, bản gửi, phạm vi, phân công và kết quả kiểm tra |
| B mở lúc 15:55 | Việc mở không tạo xác nhận; vẫn chờ | Sự kiện truy cập theo chính sách; không ghi `confirmed_by` chỉ vì mở biểu mẫu |
| B gửi lúc 16:05 | Từ chối vì phân công xác nhận đã hết hiệu lực; vẫn chờ, giữ nháp/bản gửi | Ghi B, hành động, bản, mốc xử lý và căn cứ hết hạn; chuyển hàng đợi phân công người xác nhận hợp lệ |

Không ghi sự kiện xác nhận thành công rồi sửa người ký. Quyền lúc mở màn hình không bảo đảm còn hiệu lực lúc xử lý lệnh; quản trị chỉ điều phối phân công theo thẩm quyền, không xác nhận thay mặc định.

**Bài tập 2.** Nếu bắt đầu bản 1 được chấp nhận trước, giữ sự kiện này và không chấp nhận bản 2 theo nhánh trước thực hiện; giao luồng phối hợp. Nếu thay thế được chấp nhận trước, bản 2 có hiệu lực và lệnh bắt đầu bản 1 bị từ chối vì dựa trên bản cũ; bộ phận thực hiện phải nhận lại bản 2 trước khi xét tiếp. Mỗi nhánh lưu thứ tự quyết định, bản và người xử lý. Hai lệnh không thể cùng thành công theo điều kiện “chưa bắt đầu” vì chúng cùng tiêu thụ một điều kiện trạng thái.

**Bài tập 3.** Nghĩa vụ mới: người bệnh 200.000 đồng, bảo hiểm 400.000 đồng, tổng 600.000 đồng. Tiền ròng đang giữ: người bệnh `400.000 − 200.000 = 200.000`, bảo hiểm `500.000 − 0 = 500.000`, tổng 700.000 đồng. Không còn phải thu; còn phải hoàn bảo hiểm 100.000 đồng. Tiền giữ 700.000 đồng bằng nghĩa vụ 600.000 đồng cộng phải hoàn 100.000 đồng, nên chưa thể đóng tài chính.

Câu trạng thái: “Đã điều chỉnh theo bản 2 và hoàn người bệnh 200.000 đồng; còn chờ thực hoàn bảo hiểm 100.000 đồng, chưa hoàn tất đối soát.” Trước khi đóng cần bản 2 đã chấp nhận, chứng từ điều chỉnh liên kết bản/chứng từ gốc, phê duyệt và chứng từ thực hoàn đúng từng bên, kiểm tra không xử lý lặp, số dư phải thu/phải hoàn bằng 0 và đầu mối viện phí xác nhận đối soát.

**Bài tập 4.**

| Tác nhân | Việc được làm | Quyết định riêng cần có / bằng chứng |
|---|---|---|
| C | Gửi đề nghị kèm lý do/nguồn trong phạm vi | Không đổi trạng thái hiệu lực; giữ người gửi, bản 3, mã đề nghị và thời điểm |
| Đầu mối xử lý chỉ định | Phân loại đề nghị sau hoàn thành, điều phối theo quy trình được giao | Quyết định của người có thẩm quyền; không dùng nhánh hủy trước thực hiện |
| Đầu mối kết quả | Rà soát nhu cầu hiệu chỉnh theo thẩm quyền riêng | Nếu được duyệt, lưu quan hệ bản hiệu chỉnh với `KQ-B4-v1`; không xóa bản đã phát hành |
| Viện phí | Rà soát chứng từ và tác động từ quyết định được chấp nhận | Điều chỉnh/phê duyệt hoàn riêng, đúng bên chi trả; chưa có căn cứ thì chưa ghi hoàn |

- **B4-01:** Given C chỉ được đề nghị, When gửi đề nghị hợp lệ, Then lưu đề nghị để xử lý, không tự chuyển `CD-B4` sang hủy.
- **B4-02:** Given đã phát hành `KQ-B4-v1`, When tiếp nhận lý do “nhập nhầm”, Then vẫn truy được kết quả và bản 3, chuyển luồng hiệu chỉnh có thẩm quyền thay vì xóa/liên kết lại âm thầm.
- **B4-03:** Given chưa có phê duyệt điều chỉnh tài chính, When đề nghị hủy được lưu, Then viện phí chưa tự giảm nghĩa vụ hoặc ghi đã hoàn tiền; ghi nhận việc chờ đánh giá riêng.
- **B4-04:** Given cùng mã đề nghị đã nhận, When thông báo đó đến lần nữa, Then nhận diện cùng việc, không tạo thêm quyết định, chứng từ hoặc lệnh hoàn; nhật ký nhận thông báo vẫn có thể ghi riêng.

Tách các trách nhiệm vì hoàn thành dịch vụ, phát hành kết quả và tài chính là các vòng đời khác nhau; một yêu cầu từ C không cấp thêm quyền cho C hoặc các bên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao điền `decision_owner_id` của người có quyền không chứng minh họ đã xác nhận?
2. Người có quyền xem danh sách nhiều cơ sở có mặc nhiên được xác nhận mọi chỉ định trong danh sách không?
3. `revision`, `row_version` và `policy_version` trả lời ba câu hỏi khác nhau nào?
4. Chỉ định `CANCELLED` có đủ chứng minh đã hoàn tiền chưa? Cần kiểm chứng thêm gì?
5. Thu hồi quyền hôm nay có làm mất tính xác thực của sự kiện xác nhận hợp lệ hôm qua không? Nếu cần rà soát việc chưa thực hiện thì làm thế nào?
6. Vì sao không nên sao chép toàn bộ nội dung nhạy cảm của chỉ định vào thông báo lỗi quyền và mọi dòng audit?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Đó là dữ liệu nguồn do người thao tác khai báo. Bằng chứng xác nhận phải là hành động được xác thực, xét quyền và gắn đúng người/bản/thời điểm; không được suy ra từ một ô tên.
2. Không. Quyền xem và xác nhận là quyền khác nhau; lệnh xác nhận còn phải đúng cơ sở, đơn vị, đối tượng, nhóm dịch vụ và thời hạn được giao.
3. `revision` chỉ nội dung nghiệp vụ được chấp nhận; `row_version` phát hiện cập nhật đồng thời; `policy_version` truy căn cứ chính sách quyền. Gộp chúng khiến thay đổi kỹ thuật bị hiểu nhầm thành quyết định nghiệp vụ hoặc mất căn cứ quyền lịch sử.
4. Chưa. Cần phân biệt điều chỉnh đã duyệt, lệnh hoàn chờ và chứng từ thực hoàn đúng người nhận; trạng thái hủy không phải bằng chứng tiền đã chuyển.
5. Không được sửa hoặc xóa sự kiện hợp lệ đã xảy ra. Nếu chính sách yêu cầu, tạo nhiệm vụ rà soát có người nhận và quyết định mới, vì quyền hiện tại khác căn cứ quyền lịch sử.
6. Thông báo có thể đến người không có quyền xem chi tiết, còn nhiều bản sao làm tăng phạm vi lộ dữ liệu. Dùng mã tương quan/tham chiếu đến kho được bảo vệ, phân quyền đọc audit và chỉ ghi phần đủ phục vụ điều tra, đối soát.

</details>

## Checklist trước khi xuất bản

- [ ] Ma trận tách quyền tạo/gửi, xác nhận, đề nghị và chấp nhận sửa/hủy; mỗi quyền có phạm vi và thời hạn kiểm thử được.
- [ ] Nhập hộ dùng tài khoản người thao tác, giữ nguồn đầu vào; không biến việc chọn tên thành xác nhận.
- [ ] Lệnh được kiểm tra lại ở điểm xử lý khi quyền hết hạn, bị thu hồi hoặc không đọc được dữ kiện quyết định.
- [ ] Phân biệt phiên bản nghiệp vụ, khóa cập nhật và căn cứ chính sách; từ chối lệnh trên bản cũ mà không tự áp lên bản mới.
- [ ] Đề nghị thay đổi không ghi đè bản hiệu lực; việc tạm giữ có quyết định riêng và bản thay thế có xác nhận tiếp nhận.
- [ ] Hai thứ tự giữa bắt đầu thực hiện và thay thế có kết quả loại trừ phù hợp; nhánh đã bắt đầu có đầu mối phối hợp.
- [ ] Hủy sau hoàn thành/khi có kết quả không xóa lịch sử; quyền hiệu chỉnh kết quả được xét riêng.
- [ ] Bảng tiền của ca khớp: nghĩa vụ mới 600.000 đồng, phải hoàn người bệnh 200.000 đồng và bảo hiểm 100.000 đồng trước thực hoàn.
- [ ] Giảm nghĩa vụ, phải thu, phải hoàn và tiền ròng được tách theo bên chi trả; không báo đã hoàn khi chỉ mới gửi lệnh.
- [ ] Nhận lại cùng sự kiện không nhân đôi điều chỉnh/hoàn; trạng thái chờ và bằng chứng đóng đối soát có người phụ trách.
- [ ] Audit tái dựng được người/nguồn/bản/phạm vi/kết quả, giữ lịch sử phân công và giới hạn người xem thông tin nhạy cảm.
- [ ] Dữ liệu ghi rõ giả lập; mã trạng thái nội bộ không bị gán là mã FHIR hay quy định thẩm quyền thực tế; không có hướng dẫn quyết định chuyên môn.

## Kết luận

Quyền trên chỉ định phải đi cùng hành động cụ thể, đối tượng, phạm vi, thời hạn và phiên bản. Người nhập hộ giữ đúng nguồn đầu vào; người có thẩm quyền xác nhận đúng bản; bộ phận thực hiện đối chiếu bản còn hiệu lực; viện phí xử lý đúng nghĩa vụ và tiền của từng bên. Khi thiếu quyền, thiếu nguồn hoặc có xung đột, hệ thống cần giữ nguyên sự thật đã ghi nhận, từ chối hành động chưa đủ căn cứ và chuyển việc có lưu vết đến đúng người chịu trách nhiệm.

## Tài liệu tham khảo

1. [NIST SP 800-162 — Guide to Attribute Based Access Control Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). Tra cách đánh giá thuộc tính chủ thể, đối tượng, thao tác và môi trường theo chính sách để phân rã điều kiện quyền; không dùng để suy ra thẩm quyền chuyên môn.
2. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html). Tra `requester`, `performer`, `status`, `intent`, `replaces` và ranh giới yêu cầu với thực hiện; cần ánh xạ riêng khi áp dụng cho mô hình phiên bản nội bộ.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra `target`, tác nhân, vai trò, `onBehalfOf` và nguồn hình thành/sửa phiên bản; việc ghi đại diện không tự cấp quyền quyết định.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra sự kiện, thời điểm, tác nhân, đối tượng và kết quả phục vụ audit; phân biệt nhật ký sự kiện với bằng chứng nguồn dữ liệu trong Provenance.

Các trang chính thức trên đã được mở để đối chiếu khi biên soạn. FHIR R4 được dùng như một bản tham chiếu xác định, không tuyên bố là bản mới nhất; ma trận quyền, quy tắc thay thế và phân bổ viện phí trong bài là thiết kế học tập, cần đơn vị xác nhận trước khi áp dụng thực tế.

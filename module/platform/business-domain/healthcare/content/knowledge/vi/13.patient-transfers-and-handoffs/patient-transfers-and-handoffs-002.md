# Chuyển khoa và xác định khi nào mở lượt mới theo chính sách cơ sở

> **Trọng tâm bài học:** Chuyển khoa làm thay đổi nơi phục vụ hoặc bên chịu trách nhiệm, nhưng không mặc nhiên làm phát sinh một lượt khám mới. **Nguyên tắc cốt lõi:** BA cần mô tả riêng quy tắc định danh lượt, thời điểm bàn giao trách nhiệm, quyền truy cập và cách ghi nhận viện phí. Mọi chính sách, mã và số tiền trong bài đều là giả lập, không phải quy định áp dụng cho cơ sở thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chuyển địa điểm, chuyển trách nhiệm và mở lượt mới trong ít nhất bốn tình huống vận hành.
2. Lập bảng quyết định giữ lượt hoặc tạo lượt mới, chỉ rõ phiên bản chính sách và người xử lý ngoại lệ.
3. Xác định chính xác bên sở hữu công việc trước, trong và sau bàn giao, kể cả khi khoa nhận chưa chấp nhận.
4. Đối chiếu một chuỗi chuyển khoa theo ba đơn vị đếm: người bệnh, lượt và lần bàn giao; không cộng trùng dịch vụ hoặc viện phí.
5. Viết điều kiện nghiệm thu cho bàn giao bị từ chối, gửi yêu cầu lặp, kết quả về muộn và hủy dịch vụ đã thu tiền.

Bài thuộc phạm vi phân tích vận hành cơ sở y tế: từ đặt lịch, tiếp nhận, quản lý lượt đến thực hiện dịch vụ, trả kết quả, thu phí và đối chiếu bên chi trả. Bài không xác định ai cần chuyển khoa, không đưa tiêu chí y khoa và không hướng dẫn chẩn đoán hoặc điều trị. Quyết định chuyên môn được xem là đầu vào có mã tham chiếu từ bên có thẩm quyền; hệ thống chỉ kiểm tra tính hợp lệ hành chính, thẩm quyền và trạng thái của đầu vào đó.

Đây không phải bài hướng dẫn dựng lưu đồ BA từ đầu. Điểm khó đặc thù là một hành trình phục vụ có nhiều loại hồ sơ cùng tồn tại, có thời điểm hiệu lực khác nhau và không nhất thiết kết thúc đồng thời.

## 1. Những đối tượng không được dùng thay cho nhau

| Đối tượng | Câu hỏi đối tượng trả lời | Khi chuyển khoa |
|---|---|---|
| Hồ sơ người bệnh | Người đang được phục vụ là ai trong hệ thống định danh? | Giữ liên kết định danh đã xác minh; không tạo người bệnh mới chỉ vì đổi khoa |
| Lịch hẹn | Kế hoạch đến đâu, lúc nào, với bên nào? | Có thể đổi lịch hoặc có lịch tiếp theo; bản thân lịch hẹn không quyết định số lượt |
| Lượt khám/lượt phục vụ | Một đơn vị tương tác được cơ sở quản lý theo chính sách nào? | Có thể giữ hoặc mở mới theo chính sách đã phê duyệt |
| Phân đoạn khoa/địa điểm | Trong khoảng thời gian nào đơn vị nào tham gia phục vụ? | Thêm phân đoạn, giữ lịch sử; không ghi đè khoa cũ |
| Yêu cầu bàn giao | Ai đề nghị chuyển trách nhiệm, chuyển những việc gì, bên nhận đã xác nhận chưa? | Có định danh và vòng đời riêng, kể cả khi không mở lượt mới |
| Chỉ định/yêu cầu dịch vụ | Dịch vụ nào đã được yêu cầu, ở trạng thái nào? | Không sao chép thành chỉ định mới chỉ để khoa nhận nhìn thấy |
| Kết quả | Sản phẩm được phát hành từ yêu cầu nào, phiên bản nào? | Giữ liên kết gốc và lịch sử phiên bản; không biến kết quả cũ thành kết quả của lần thực hiện mới |
| Tài khoản viện phí | Các khoản phí, thu tiền và điều chỉnh được đối chiếu trong phạm vi nào? | Có thể dùng chung hoặc tách theo quy tắc tài chính, độc lập với số lượt |

HL7 FHIR R4 nêu rằng một Encounter có thể trải qua nhiều người tham gia và địa điểm; cách xác định sự kiện bắt đầu Encounter mới thay đổi theo tổ chức. Chuẩn cho phép quan hệ `partOf` để biểu diễn lượt thuộc một lượt lớn hơn. Điều đó không quy định rằng cứ chuyển khoa là phải tạo Encounter mới. [Nguồn: HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html).

Trong bài, từ **lượt** là đơn vị nghiệp vụ do cơ sở định nghĩa, không mặc nhiên bằng một dòng Encounter ở mọi hệ thống. Khi tích hợp, BA phải lập bảng ánh xạ cụ thể. Đổi nhãn trên màn hình mà không thống nhất đơn vị nghiệp vụ có thể làm báo cáo đúng cú pháp nhưng sai ý nghĩa.

### Ba trục cần tách biệt

- **Định danh lượt:** giữ mã `E-100` hay sinh mã mới `E-200`?
- **Trách nhiệm vận hành:** khoa A hay khoa B đang giữ hàng đợi và các việc chưa hoàn tất?
- **Tài chính:** tiếp tục tài khoản `AC-01` hay mở thêm `AC-02`; khoản nào đã thu, ai còn phải trả?

Không suy ra trục này từ trục kia. Ví dụ, có thể có hai lượt liên quan dùng chung một tài khoản; một lượt cũng có thể liên quan đến nhiều phạm vi hạch toán. Mọi tổ hợp thực tế phải được chính sách cơ sở và thiết kế tích hợp cho phép, không áp dụng như quy luật phổ quát.

## 2. Chuyển khoa khác mở lượt mới như thế nào?

### 2.1. Chuyển khoa trong cùng lượt

Mã người bệnh và mã lượt không đổi. Hệ thống đóng khoảng trách nhiệm của khoa A tại thời điểm bàn giao có hiệu lực, mở khoảng của khoa B và lưu yêu cầu bàn giao. Một màn hình tổng hợp có thể hiển thị khoa hiện tại, nhưng dữ liệu lịch sử vẫn trả lời được khoa nào đã yêu cầu, thực hiện hoặc xác nhận từng việc.

Không nên chỉ cập nhật `currentDepartment = B` rồi xóa liên hệ với A. Cách đó mất căn cứ phân bổ công việc, đối chiếu thời gian chờ và xác định bên nhận thông báo kết quả về muộn.

### 2.2. Mở lượt mới có liên hệ với lượt trước

Hệ thống giữ lượt nguồn, sinh lượt đích, lưu loại quan hệ và lý do theo chính sách. Những việc chưa hoàn tất phải có quyết định riêng: tiếp tục từ yêu cầu gốc, kết thúc, hoặc phát sinh yêu cầu mới được cho phép. Mở lượt mới không tự động tạo lại toàn bộ dịch vụ.

Phân biệt hai quan hệ:

- **Tiếp nối:** lượt đích tiếp nhận bàn giao từ lượt nguồn. Quan hệ nội bộ có thể là `predecessorEncounterId`; tên trường chỉ là ví dụ thiết kế.
- **Bao thuộc:** lượt con thực sự nằm trong phạm vi một lượt cha theo mô hình cơ sở. Chỉ trường hợp này mới cân nhắc ánh xạ `Encounter.partOf` sau khi thống nhất profile tích hợp.

Không dùng `partOf` như đồng nghĩa của “xảy ra sau”. Cũng không tạo vòng liên kết cha-con hoặc gán lượt của cơ sở khác vào một lượt cha khi chưa có thỏa thuận dữ liệu.

### 2.3. Chuyển nơi thực hiện một dịch vụ, không chuyển chủ lượt

Khoa B có thể chỉ thực hiện một công việc cho lượt do A quản lý. Khi đó, người sở hữu tác vụ thay đổi hoặc có tác vụ thực hiện tại B, nhưng khoa phụ trách lượt vẫn là A. Nếu BA coi mọi dịch vụ ở khoa B là chuyển khoa, hệ thống sẽ đóng/mở lượt sai, đổi quyền sai và làm phình số lượt.

### 2.4. Quan hệ dài hơn một lượt

Một đợt quản lý có thể tập hợp nhiều lượt, nhưng không nên tạo thêm đối tượng chỉ để che việc chưa định nghĩa rõ lượt. `EpisodeOfCare` trong FHIR mô tả mối liên hệ trách nhiệm theo thời gian giữa người bệnh và tổ chức; nó không phải từ đồng nghĩa với Encounter. Việc dùng đối tượng này cần mục đích nghiệp vụ riêng. [Nguồn: HL7 FHIR R4 EpisodeOfCare](https://hl7.org/fhir/R4/episodeofcare.html).

## 3. Chuyển chính sách thành bảng quyết định kiểm chứng được

### 3.1. Bộ chính sách giả lập CS-LUOT-03, phiên bản 1

Để có thể kiểm thử, giả sử cơ sở mô phỏng CS-M có chính sách hành chính sau:

- Đổi phòng hoặc đổi khoa phụ trách trong cùng tổ chức và cùng phạm vi phục vụ đã được phê duyệt: giữ lượt đang mở.
- Yêu cầu có mã `NEW-SCOPE`, đã được người có thẩm quyền xác nhận là phạm vi hành chính độc lập: mở lượt mới có liên hệ. Bài không mô tả cách quyết định chuyên môn tạo ra mã này.
- Lượt đã kết thúc: không tự mở lại vì có người chọn khoa khác. Nếu chỉ bổ sung chứng từ/kết quả muộn, cập nhật đối tượng liên quan theo luồng được phép; nếu có lần tiếp nhận mới được phê duyệt thì tạo lượt mới.
- Chuyển sang tổ chức có định danh pháp nhân khác: bên nguồn chỉ ghi nhận gửi và bằng chứng bên đích tiếp nhận theo thỏa thuận; không tự sinh lượt thật trong hệ thống bên đích nếu không có cơ chế được ủy quyền.
- Chưa đủ dữ kiện hoặc hai quy tắc mâu thuẫn: đưa yêu cầu vào chờ xác minh hành chính. Không tự chọn quy tắc “mới nhất trên màn hình”.
- Mỗi quyết định lưu `policyId`, `policyVersion`, thời điểm đánh giá, thời điểm hiệu lực, đầu vào đã dùng và người phê duyệt ngoại lệ nếu có.

Các quy tắc trên chỉ phục vụ bài tập. Khi khảo sát cơ sở thật, BA phải xác nhận với chủ sở hữu chính sách, nhóm vận hành, tài chính, quản trị hồ sơ và bên quản lý quyền; không dùng giả định trong bài thay cho quy định tại cơ sở.

### 3.2. Bảng quyết định mẫu

| Tình huống đã xác minh | Quyết định lượt theo CS-LUOT-03 v1 | Xử lý trách nhiệm | Không được tự suy ra |
|---|---|---|---|
| Đổi phòng trong khoa A, không đổi phạm vi | Giữ lượt | Cập nhật phân đoạn địa điểm | Không sinh lượt vì đổi số phòng |
| A bàn giao cho B, cùng tổ chức, cùng phạm vi được phê duyệt | Giữ lượt | Chuyển chủ trách nhiệm sau xác nhận nhận | Gửi yêu cầu chưa phải đã nhận |
| B chỉ làm một dịch vụ được giao từ A | Giữ lượt chủ A | B nhận tác vụ cụ thể | Không chuyển toàn bộ hàng đợi của A sang B |
| Có mã `NEW-SCOPE` hợp lệ và phê duyệt đúng quyền | Tạo lượt đích mới, liên hệ lượt nguồn | Ghi rõ việc kết thúc ở nguồn và việc B nhận | Không sao chép chỉ định, kết quả, phí |
| Lượt nguồn đã kết thúc, chỉ có kết quả phát hành muộn | Không tạo lượt chỉ vì kết quả đến | Giữ đầu mối tiếp nhận thông báo theo quy tắc | Không sửa ngày kết thúc để “nhét” kết quả vào |
| Lượt nguồn đã kết thúc, có lần tiếp nhận độc lập được phê duyệt | Tạo lượt mới | Phân công trách nhiệm cho lượt mới | Không dùng lịch hẹn cũ như bằng chứng duy nhất |
| Chuyển sang tổ chức khác | Ghi bàn giao ngoài tổ chức; chờ ánh xạ lượt đích nếu có | Xác nhận gửi và nhận theo thỏa thuận | Không coi một mã người bệnh nội bộ là mã toàn hệ thống |
| Chưa rõ cùng phạm vi hay phạm vi mới | Chờ xác minh, chưa sinh lượt đích | Duy trì đầu mối chịu trách nhiệm đã có | Không để người bệnh rơi khỏi mọi hàng đợi |

Quy tắc “cùng ngày thì một lượt, khác ngày thì lượt mới” không có trong chính sách giả lập. Nếu cơ sở thực sự có quy tắc theo ngày, phải ghi rõ múi giờ, thời điểm cắt ngày, phạm vi áp dụng và ngoại lệ. Không tự bổ sung giới hạn giờ hoặc tiêu chí y khoa vào bảng quyết định.

### 3.3. Phiên bản và thứ tự ưu tiên

Một yêu cầu đã được duyệt theo v1 không tự đổi kết quả khi cấu hình v2 được phát hành. Chính sách phải nêu phiên bản được chọn theo thời điểm nào và cách xử lý yêu cầu đang dở. Với bài tập, phiên bản được chốt khi phê duyệt hành chính; áp dụng lại chính sách cần hành động có thẩm quyền và lưu cả quyết định cũ lẫn mới.

Các lớp kiểm tra nên có kết quả riêng: định danh hợp lệ, quyết định đầu vào hợp lệ, phân loại lượt, khả năng tiếp nhận, quyền, tài chính. Một tài khoản còn công nợ không mặc nhiên đồng nghĩa “cấm bàn giao”; nếu có điều kiện chặn hành chính thì điều kiện đó phải được phê duyệt và mô tả rõ. Bài không đặt điều kiện tài chính lên quyết định chuyên môn.

## 4. Bàn giao là một cam kết có xác nhận, không phải một lần đổi trường dữ liệu

### 4.1. Các mốc thời gian

| Mốc | Ý nghĩa vận hành | Chủ trách nhiệm trong mô hình giả lập |
|---|---|---|
| `requestedAt` | A gửi yêu cầu | A vẫn giữ trách nhiệm tổng thể đã được giao |
| `acknowledgedAt` | B xác nhận đã thấy yêu cầu | Chưa tự chuyển trách nhiệm |
| `acceptedAt` | B chấp nhận gói công việc và phạm vi nhận | Thực hiện bước chuyển theo mốc hiệu lực đã thống nhất |
| `effectiveAt` | Chuyển trách nhiệm có hiệu lực | B là chủ mới của phạm vi nhận; A giữ việc còn lại nếu có |
| `recordedAt` | Hệ thống ghi nhận sự kiện | Có thể khác thời điểm hiệu lực; phải giữ cả hai |

Trong luồng thông thường của CS-M, `effectiveAt` là thời điểm xác nhận nhận được ghi nhận thành công; không cho đặt hiệu lực tương lai ở luồng này. Sửa hồi tố là luồng ngoại lệ cần quyền riêng và bằng chứng. Không suy ra người bệnh đã được nhận chỉ vì một thiết bị báo đã tới khu vực của B.

Mô hình đặt một chủ trách nhiệm tổng thể cho phạm vi đang bàn giao để tránh khoảng trống. Những tác vụ con có thể có chủ khác nhau. Đây là lựa chọn thiết kế vận hành của tình huống giả lập, không phải quy định lâm sàng hoặc quy tắc áp dụng cho mọi cơ sở.

### 4.2. Trạng thái yêu cầu bàn giao

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Requested: A gửi yêu cầu hợp lệ
    Requested --> UnderReview: B xác nhận đã xem
    Requested --> Cancelled: A hủy trước nhận
    UnderReview --> Rejected: B từ chối có lý do
    UnderReview --> Accepted: B chấp nhận đúng quyền
    Accepted --> Effective: Ghi chuyển trách nhiệm thành công
    Accepted --> ReconciliationNeeded: Lỗi ghi nhận liên hệ thống
    ReconciliationNeeded --> Effective: Đối chiếu và xác nhận hoàn tất
    Rejected --> [*]
    Cancelled --> [*]
    Effective --> [*]
```

Đây là trạng thái nội bộ của **yêu cầu bàn giao**, không phải bộ mã `Encounter.status` của FHIR. Trạng thái nhận và trạng thái lượt phải được ánh xạ riêng. Không đánh dấu lượt nguồn kết thúc chỉ vì yêu cầu vừa sang `Requested`.

Trước khi ghi được sự kiện `Effective`, kể cả khi ở `Accepted` hoặc `ReconciliationNeeded`, A vẫn là đầu mối chịu trách nhiệm cho phạm vi chờ chuyển trong mô hình giả lập; điều phối có nhiệm vụ theo dõi và xử lý đối chiếu. Sau khi đã có `Effective`, lỗi đồng bộ tài chính phát hiện sau đó không tự đảo chủ trách nhiệm về A; nó tạo việc đối chiếu riêng có người phụ trách.

Nếu ghi nhận trong một hệ thống, việc chuyển chủ trách nhiệm, cập nhật phân đoạn và liên kết lượt đích cần nhất quán. Nếu nhiều hệ thống không thể cập nhật đồng thời, giữ hồ sơ đối chiếu, chủ xử lý sự cố và trạng thái rõ ràng. Không để khoa A thấy “đã chuyển” trong khi khoa B thấy “chưa từng nhận” mà không có cảnh báo.

### 4.3. Bàn giao một phần

Gói bàn giao phải liệt kê từng việc, chủ mới, chủ cũ và cách xử lý thông báo phát sinh. Ví dụ, B nhận tác vụ thực hiện `DV-14`, trong khi nhóm tài chính của A tiếp tục hoàn khoản `DV-13`. Đổi khoa phụ trách lượt không chuyển quyền hoàn tiền sang mọi nhân viên B.

Bên gửi không được xóa những việc bên nhận chưa chấp nhận. Nếu B từ chối một việc, yêu cầu phải chỉ rõ toàn bộ gói bị từ chối hay chỉ việc đó cần bổ sung; cơ sở chọn một cơ chế và hiển thị nhất quán. Trong tình huống chính của bài, B chỉ nhận toàn gói sau khi đủ dữ kiện; không có chấp nhận ngầm.

## 5. Hồ sơ dữ liệu tối thiểu và các bất biến

### 5.1. Trường cần thống nhất trong đặc tả

| Nhóm | Dữ liệu ví dụ | Điều cần bảo toàn |
|---|---|---|
| Định danh người bệnh | Mã nội bộ, tổ chức cấp mã, trạng thái xác minh | Không xác định cùng người chỉ bằng họ tên |
| Nguồn/đích | Lượt nguồn, lượt đích nếu có, khoa gửi/nhận, tổ chức | Không mất nguồn gốc khi thay khoa hiện tại |
| Chính sách | Mã/phiên bản chính sách, đầu vào, kết quả quyết định | Tái dựng được lý do giữ/mở lượt |
| Phê duyệt | Tham chiếu quyết định đầu vào, người xác nhận, phạm vi quyền | Không diễn giải nội dung chuyên môn trong bộ quy tắc hành chính |
| Trách nhiệm | Phạm vi, chủ cũ/mới, khoảng hiệu lực | Không có hai chủ tổng thể ngoài cấu hình đã cho phép |
| Công việc | Mã chỉ định gốc, mã tác vụ, trạng thái, hạn xử lý vận hành | Một việc được gửi lại không thành việc mới |
| Kết quả | Mã kết quả, phiên bản, chỉ định gốc, nơi phát hành | Bản điều chỉnh không xóa bản đã phát hành |
| Tài chính | Mã dòng phí, tài khoản, phân bổ chi trả, giao dịch thu/hoàn | Không thu lại chỉ vì lượt đích có mã khác |
| Giao tiếp | Mã yêu cầu, khóa chống lặp, phiên bản dữ liệu | Gửi lại hoặc nhấp đôi không mở hai lượt |
| Kiểm toán | Ai làm, khi nào, trước/sau, lý do, kết quả | Sửa sai bằng sự kiện có lưu vết, không xóa dấu vết |

Các tên trường ở đây là mô hình phân tích, không phải cam kết rằng FHIR có sẵn từng trường cùng tên.

### 5.2. Bất biến nghiệp vụ

1. Một yêu cầu bàn giao có một định danh ổn định từ khi tạo đến khi kết thúc.
2. Cùng khóa yêu cầu và cùng nội dung được xử lý lặp phải trả về cùng quyết định và cùng mã lượt đích, nếu đã có.
3. Cùng khóa nhưng nội dung khác phải được cảnh báo xung đột, không âm thầm dùng dữ liệu mới ghi đè quyết định cũ.
4. Mỗi dòng phí gắn với một nguồn phát sinh rõ ràng. Hiển thị ở cả màn hình A và B không làm phát sinh hai khoản phải thu.
5. Chỉ định đã hoàn thành không trở về “chưa thực hiện” vì đổi khoa hoặc đổi lượt.
6. Kết quả về sau bàn giao vẫn giữ liên kết với chỉ định và lần thực hiện gốc. Bên nhận xem bằng quyền được cấp, không bằng bản sao mất liên kết.
7. Thay chủ trách nhiệm không tự thay bên chi trả. Mọi phân bổ mới phải có căn cứ và phiên bản riêng.
8. Quyết định gộp hồ sơ người bệnh trùng không đồng nghĩa gộp lượt, hủy hóa đơn hoặc chuyển toàn bộ quyền.
9. Sửa nhầm lượt đã mở phải giữ mã cũ để truy vết, ghi trạng thái xử lý phù hợp và làm điều chỉnh có phê duyệt; không xóa dữ liệu đã được hệ thống khác sử dụng.

## 6. Luồng đầu-cuối cần đặc tả

```mermaid
sequenceDiagram
    participant A as Khoa A
    participant H as Điều phối lượt
    participant B as Khoa B
    participant F as Viện phí
    participant Q as Quản lý quyền
    A->>H: Gửi yêu cầu và danh sách việc, mã quyết định đầu vào
    H->>H: Kiểm tra định danh, quyền, phiên bản và chống lặp
    H->>Q: Kiểm tra quyền xem gói của người nhận
    Q-->>H: Trả phạm vi được phép
    H->>H: Áp dụng chính sách giữ lượt hoặc mở lượt
    H->>B: Gửi gói bàn giao tối thiểu để xem xét
    B-->>H: Chấp nhận có xác nhận người nhận
    H->>H: Ghi mốc hiệu lực, chủ mới, lịch sử và liên kết lượt
    H->>Q: Áp dụng phạm vi quyền theo bàn giao đã hiệu lực
    Q-->>H: Xác nhận hoặc ghi việc đối chiếu quyền
    H->>F: Thông báo kết quả hành chính để đối chiếu tài khoản
    F-->>H: Xác nhận liên kết hoặc đưa hàng đợi đối chiếu
    H-->>A: Trả biên nhận và danh sách việc A còn giữ
    H-->>B: Hiển thị hàng đợi được nhận và quyền tương ứng
```

Diễn giải các điểm thiết kế:

- Đối chiếu định danh phải diễn ra trước khi xác nhận bàn giao. Nếu phát hiện khả năng trùng hồ sơ, giữ yêu cầu ở trạng thái cần xác minh; không tự gộp vì đang cần chuyển nhanh.
- Quyết định lượt có thể được tính trước để B xem, nhưng không tạo lượt đích đang hoạt động và chuyển chủ trước khi đủ điều kiện hiệu lực. Một bản chuẩn bị, nếu cần, phải thể hiện rõ chưa phải lượt đã bắt đầu.
- Tài chính nhận sự kiện bàn giao để đối chiếu. Lỗi đồng bộ tài khoản cần hiện rõ và có người xử lý; không âm thầm thu lại tiền tại B. Việc lỗi này có chặn một bước hành chính hay không phải do chính sách phê duyệt, không do BA tự chọn.
- Biên nhận gồm mã yêu cầu, quyết định giữ/mở lượt, mã liên quan, thời điểm hiệu lực, người nhận và phần việc chưa bàn giao. Thông báo “thành công” đơn thuần chưa đủ làm bằng chứng.
- Nếu đồng bộ quyền lỗi sau hiệu lực, B vẫn là chủ phạm vi đã nhận nhưng quyền đọc/sửa chỉ được thực thi trong phạm vi đã xác minh; điều phối giao việc khôi phục quyền và kênh xử lý được phép. Không cấp toàn bộ lịch sử để vượt qua lỗi và không cho A mất phần quyền cần thiết với việc còn giữ.
- Nếu phải hủy hoặc sửa một yêu cầu đã có hiệu lực, dùng quy trình đảo/điều chỉnh có phê duyệt, không coi như xóa một bản nháp.

## 7. Sản phẩm mẫu: cùng hành trình, một lượt hay hai lượt?

### 7.1. Dữ kiện ban đầu

Cơ sở CS-M có khoa vận hành A và B. Các tên này không gắn với một chuyên khoa hoặc mức độ bệnh. Người bệnh giả lập `NB-07` có lịch hẹn `LH-10`, đã được tiếp nhận vào lượt `E-100` tại A; tài khoản viện phí là `AC-01`.

Một đề nghị bàn giao `BG-20` được tạo với bốn mục sau. Không có dữ liệu chẩn đoán, tên thuốc hoặc nội dung kết quả chuyên môn trong bộ dữ liệu.

| Mã dịch vụ | Trạng thái lúc gửi bàn giao | Giá giả lập | Phần người bệnh | Phần bên bảo hiểm giả lập | Đã thu |
|---|---|---:|---:|---:|---:|
| `DV-11` | Hoàn thành; kết quả `KQ-11` v1 đã phát hành | 300.000 | 100.000 | 200.000 | Người bệnh 100.000 |
| `DV-12` | Hoàn thành | 500.000 | 200.000 | 300.000 | Người bệnh 200.000 |
| `DV-13` | Chưa thực hiện; đã thu, đã được duyệt hủy và hoàn | 200.000 | 200.000 | 0 | Người bệnh 200.000 |
| `DV-14` | Đã yêu cầu, chưa thực hiện, chưa ghi phí | 600.000 | 200.000 | 400.000 | 0 |

Đơn vị tiền là đồng giả lập. Các tỷ lệ/phần chi trả là dữ kiện bài tập đã được xác nhận, không phải quyền lợi bảo hiểm thực tế. Chưa có tiền từ bên bảo hiểm. Hủy `DV-13` dẫn tới điều chỉnh phí 200.000 và hoàn người bệnh 200.000; hai hành động này cần đối chiếu riêng, không coi “đã hủy” đồng nghĩa “đã trả tiền”.

B nhận tiếp tục công việc `DV-14` từ yêu cầu gốc. Mô hình cần lưu nơi yêu cầu, nơi thực hiện và lượt thực hiện theo chính sách tích hợp; không sửa mất nguồn gốc yêu cầu. Sau khi hoàn thành mới ghi phí 600.000 và thu phần người bệnh 200.000. Không tạo lại `DV-11` hay `DV-12` ở B.

### 7.2. Nhánh A: giữ lượt theo chính sách cùng phạm vi

Đầu vào đã được xác minh là cùng phạm vi hành chính. `BG-20` được B chấp nhận; `E-100` vẫn là lượt duy nhất. Hệ thống kết thúc phân đoạn trách nhiệm của A và mở phân đoạn B tại mốc hiệu lực.

- `DV-11`, `DV-12` giữ trạng thái hoàn thành và nguồn phát sinh ở A.
- `DV-13` vẫn hiển thị là dịch vụ bị hủy, có giao dịch điều chỉnh và hoàn tiền; nhóm tài chính được giao việc tiếp tục xử lý nếu chưa hoàn xong.
- B nhận tác vụ tiếp tục `DV-14`, không sao chép chỉ định. `AC-01` tiếp tục được dùng theo chính sách tài chính giả lập.
- Một người bệnh, một lượt, một lần bàn giao có hiệu lực, hai phân đoạn khoa.

Nếu B chỉ xác nhận đã đọc nhưng chưa nhận, không được ghi hai phân đoạn có hiệu lực như thể đã bàn giao xong. Màn hình A vẫn phải thấy phần việc mình đang giữ.

### 7.3. Nhánh B: mở lượt mới theo phạm vi đã được phê duyệt

Đây là **phương án thay thế độc lập** để so sánh, không cộng vào nhánh A. Giả sử đầu vào mang mã `NEW-SCOPE` hợp lệ. Khi xác nhận nhận được ghi hiệu lực thành công, tạo `E-200` và quan hệ tiếp nối với `E-100`. Chính sách của nhánh này cho phép kết thúc hoạt động của `E-100` khi các việc còn lại đã có chủ xử lý; kết quả đến muộn và hoàn tiền vẫn được xử lý qua tác vụ liên quan, không mở lại hoạt động lượt.

- Phần đã hoàn thành và phí gốc của `DV-11`, `DV-12`, `DV-13` ở `E-100` không bị chuyển bằng cách sửa lịch sử.
- `DV-14` giữ chỉ định gốc từ `E-100`; tác vụ thực hiện tại B liên kết `E-200`. Phải phân biệt quan hệ yêu cầu gốc và quan hệ thực hiện, không ép một trường “lượt” duy nhất đại diện cho cả hai.
- Chính sách tài chính của nhánh B mở `AC-02` cho phí phát sinh từ lần thực hiện `DV-14`; không mang lại các dòng đã hoàn thành của `AC-01` như khoản phải thu mới.
- Một người bệnh, hai lượt liên quan, một lần bàn giao có hiệu lực và một chuỗi hành trình `HT-01` theo định nghĩa báo cáo nội bộ.

Không gọi `E-200` là lượt con của `E-100` chỉ vì được tạo sau. Trong nhánh này chúng là hai lượt tiếp nối; nếu hệ thống cần một cấu trúc cha-con khác, phải đặc tả và kiểm thử riêng.

### 7.4. Sổ đối chiếu cuối hành trình

Sau khi `DV-13` đã được hoàn và `DV-14` đã hoàn thành, người bệnh đã trả đủ phần của mình:

| Chỉ tiêu | Công thức | Số tiền |
|---|---|---:|
| Tổng phí đã ghi trước điều chỉnh | 300.000 + 500.000 + 200.000 + 600.000 | 1.600.000 |
| Giảm phí do hủy `DV-13` | 200.000 | 200.000 |
| Phí thuần | 1.600.000 − 200.000 | 1.400.000 |
| Người bệnh chịu sau điều chỉnh | 100.000 + 200.000 + 200.000 của `DV-14` | 500.000 |
| Bên bảo hiểm giả lập chịu | 200.000 + 300.000 + 400.000 | 900.000 |
| Tổng thu người bệnh trước hoàn | 100.000 + 200.000 + 200.000 + 200.000 | 700.000 |
| Đã hoàn người bệnh | 200.000 | 200.000 |
| Tiền thuần đã nhận | 700.000 − 200.000; bảo hiểm chưa trả | 500.000 |
| Phải thu còn lại | 1.400.000 − 500.000 | 900.000 |

Kiểm tra: phí thuần 1.400.000 = người bệnh chịu 500.000 + bảo hiểm chịu 900.000 = tiền thuần đã nhận 500.000 + phải thu 900.000.

Ở nhánh A, toàn bộ thuộc `AC-01`. Ở nhánh B, `AC-01` có phí thuần 800.000, người bệnh chịu 300.000, bảo hiểm chịu 500.000; `AC-02` có phí thuần 600.000, người bệnh chịu 200.000, bảo hiểm chịu 400.000. Tổng hai tài khoản vẫn là 1.400.000, không phải 2.200.000 do mang lại 800.000 đã có ở nguồn.

FHIR R4 Account dùng để theo dõi phạm vi tài chính và bên chịu trách nhiệm; bản thân Account không thay thế sổ chi tiết phí, thu, hoàn và điều chỉnh. Những phép đối chiếu trong bài là thiết kế của tình huống giả lập, không phải công thức thanh toán do FHIR quy định. [Nguồn: HL7 FHIR R4 Account](https://hl7.org/fhir/R4/account.html).

### 7.5. Bốn ngoại lệ gắn với tình huống

**Lịch hẹn trùng:** Sau bàn giao, hệ thống lịch vẫn gửi `LH-10` lần nữa. Bộ tiếp nhận tra liên kết đã có tới `E-100` và `BG-20`, không tạo người bệnh hoặc lượt bổ sung chỉ vì thông điệp lặp. Nếu có lịch hẹn khác cùng thời điểm, đưa vào kiểm tra xung đột theo chính sách, không tự gộp hai lịch vì cùng người.

**Nghi hồ sơ người bệnh trùng:** B phát hiện mã `NB-70` có dấu hiệu trùng `NB-07`. Yêu cầu xác minh được giao quản trị hồ sơ; nhân viên nhận không được tự gộp. Nếu sau đó có phê duyệt gộp, giữ mã trước/sau và các liên hệ lịch sử, kiểm tra lại quyền, viện phí và khóa chống lặp. Gộp hồ sơ không làm biến mất `E-100` hoặc `E-200`.

**Hoàn tiền chưa xong:** B đã nhận `DV-14` nhưng tiền `DV-13` chưa hoàn. Hiển thị trạng thái “đã giảm phí, còn chờ hoàn 200.000”, có chủ xử lý tài chính. Không trừ thêm 200.000 lần nữa ở B và không yêu cầu B thu lại dịch vụ đã hủy.

**Kết quả điều chỉnh:** Sau bàn giao, bên phát hành sửa thông tin hành chính của `KQ-11`, tạo v2 có lý do và tham chiếu v1. Không sửa nội dung chuyên môn trong bài tập. B nhận thông báo có phiên bản mới theo quyền; v1 vẫn truy vết được. Không tạo dịch vụ mới, không tính một kết quả thành hai lần thực hiện và không mở lượt chỉ để nhận v2. FHIR tách báo cáo kết quả khỏi yêu cầu tạo ra nó; khi tích hợp cần bảo toàn các liên kết đó thay vì sao chép báo cáo vào lượt đích. [Nguồn: HL7 FHIR R4 DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

### 7.6. Bộ đầu ra bàn giao và lý do thiết kế

Biên nhận dưới đây là mẫu nghiệp vụ nội bộ, không phải cấu trúc FHIR bắt buộc. Hai cột là hai phương án độc lập; mỗi lần chạy chỉ chọn một cột.

| Thành phần đầu ra của `BG-20` | Nhánh A | Nhánh B |
|---|---|---|
| Người bệnh và lịch hẹn gốc | `NB-07`, `LH-10` | `NB-07`, `LH-10` |
| Căn cứ quyết định | `CS-LUOT-03 v1`, cùng phạm vi đã được duyệt | `CS-LUOT-03 v1`, mã `NEW-SCOPE` được duyệt đúng quyền |
| Trạng thái và trách nhiệm sau cam kết | `Effective`; A kết thúc phạm vi chuyển, B nhận phạm vi đó | `Effective`; A kết thúc phạm vi chuyển, B nhận phạm vi đó |
| Liên kết lượt | `E-100` giữ nguyên; hai phân đoạn A/B | Nguồn `E-100`, đích `E-200`, quan hệ tiếp nối trong `HT-01` |
| Công việc nhận và giữ lại | B nhận tác vụ `DV-14`; tài chính A giữ hoàn `DV-13` nếu chưa xong | B nhận tác vụ `DV-14` từ chỉ định gốc; tài chính A giữ hoàn `DV-13` nếu chưa xong |
| Chứng cứ hiệu lực | Có người nhận được phân công, mốc `effectiveAt`, mốc ghi `recordedAt` và khóa chống lặp | Có cùng nhóm chứng cứ; thêm ánh xạ lượt đích duy nhất |
| Đối chiếu khi hành trình hoàn tất | `AC-01`: 1.400.000; người bệnh 500.000, bảo hiểm 900.000 | `AC-01`: 800.000; `AC-02`: 600.000; tổng người bệnh 500.000, bảo hiểm 900.000 |

Ba quyết định thiết kế cần giải thích được khi nghiệm thu:

1. **Tách quyết định lượt khỏi sự kiện nhận:** phân loại hành chính có thể chuẩn bị trước, nhưng chỉ cập nhật chủ và lượt hoạt động khi ghi hiệu lực thành công. Như vậy B từ chối hoặc hệ thống lỗi trước cam kết không để A mất việc đang giữ.
2. **Tách liên kết gốc khỏi nơi thực hiện:** chỉ định `DV-14` vẫn truy về nguồn, còn tác vụ của B liên kết đúng lượt thực hiện. Nhờ vậy không sao chép dịch vụ, không gọi nhầm quan hệ tiếp nối là `partOf` và không đếm hai lần.
3. **Tách giảm phí, hoàn tiền và quyền hạn:** dòng giảm 200.000 không thay chứng từ hoàn 200.000; B nhận công việc không nhận mặc định quyền hoàn tiền. Cấu trúc này giữ được đối chiếu 1.400.000 = 500.000 + 900.000 khi tác vụ tài chính kết thúc muộn.

Hai điều kiện nghiệm thu mẫu cho bộ đầu ra:

- **Cho trước** nhánh B đã được duyệt và B đủ quyền; **khi** yêu cầu nhận được ghi hiệu lực; **thì** trả một `E-200`, một biên nhận `BG-20`, liên kết `E-100` và danh sách việc còn ở A; nhận bàn giao không tự tạo dòng phí.
- **Cho trước** nhánh B đã có hiệu lực nhưng đồng bộ viện phí thất bại; **khi** hệ thống thử lại cùng khóa; **thì** giữ nguyên lượt và chủ B, mở/duy trì việc đối chiếu có người phụ trách, không sao chép 800.000 của tài khoản nguồn sang tài khoản đích. Nếu lỗi trước hiệu lực thì A vẫn là đầu mối theo mô hình đã nêu.

## 8. Quyền truy cập thay đổi theo phạm vi công việc, không theo tên khoa đơn thuần

| Vai trò giả lập | Trước khi B nhận | Sau bàn giao hiệu lực | Không có quyền mặc định |
|---|---|---|---|
| Điều phối A | Tạo/gửi yêu cầu, xem việc thuộc A | Xem biên nhận và phần việc còn giữ theo quyền | Sửa quyết định nhận của B |
| Người nhận B được phân công | Xem gói tối thiểu được phép để quyết định nhận | Xem/sửa tác vụ được giao trong phạm vi B | Xem toàn bộ lịch sử người bệnh chỉ vì thuộc khoa B |
| Nhân viên tài chính | Xem dữ liệu phí, thu, hoàn cần thiết | Đối chiếu tài khoản và xử lý giao dịch đúng quyền | Sửa kết quả hoặc phê duyệt gộp hồ sơ |
| Quản trị hồ sơ | Xử lý nghi trùng theo quy trình | Quản lý ánh xạ định danh được duyệt | Tự thay người chịu phí hoặc phê duyệt hoàn tiền |
| Bên phát hành kết quả | Quản lý phiên bản kết quả của mình | Phát hành điều chỉnh có lưu vết | Chuyển trách nhiệm lượt chỉ vì sửa kết quả |
| Người duyệt ngoại lệ | Xem đúng hồ sơ cần cho quyết định | Duyệt điều chỉnh trong phạm vi được giao | Thay đổi mọi dữ liệu bằng một quyền “quản lý” chung |

Việc B được xem gói trước khi nhận phải có căn cứ quyền và mục đích xử lý rõ ràng. Nếu thiếu căn cứ thì chuyển sang quy trình xin quyền được phép, không gửi tệp ngoài hệ thống để bỏ qua hạn chế.

Khi quyền của A hết hiệu lực, thu hẹp quyền thao tác theo phạm vi đã bàn giao. Nhu cầu tra cứu, giải quyết khiếu nại hoặc đối chiếu tài chính phải được cấp riêng theo chính sách. Không xóa lịch sử A đã làm, cũng không duy trì toàn bộ quyền cũ vô thời hạn cho tiện.

Nhật ký cần ghi việc xem gói, chấp nhận/từ chối, đổi quyền, điều chỉnh lượt, mở tài khoản và truy cập kết quả. AuditEvent của FHIR phục vụ nhật ký an ninh; nó không thay cho hồ sơ bàn giao hoặc bằng chứng phê duyệt nghiệp vụ. Quyền đọc nhật ký thô cũng cần được giới hạn. [Nguồn: HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 9. Đơn vị đếm và báo cáo tránh trùng

Với cùng dữ liệu tình huống, hai nhánh cho kết quả sau:

| Đơn vị báo cáo | Nhánh A: giữ lượt | Nhánh B: mở lượt tiếp nối | Khóa/định nghĩa cần chốt |
|---|---:|---:|---|
| Người bệnh duy nhất | 1 | 1 | Định danh đã được quản trị, phạm vi tổ chức |
| Lượt thực tế hợp lệ | 1 | 2 | Mã lượt, loại trừ bản nháp/hủy do nhập sai theo chính sách báo cáo |
| Chuỗi hành trình nội bộ | 1 | 1 | `HT-01`; không gọi nhầm là số lượt |
| Bàn giao có hiệu lực | 1 | 1 | `BG-20`, không đếm lại khi gửi lặp |
| Lần tham gia khoa | 2 | 2 | Các phân đoạn A và B được công nhận |
| Dịch vụ hoàn thành | 3 | 3 | `DV-11`, `DV-12`, `DV-14`; không tính `DV-13` đã hủy |
| Đối tượng kết quả `KQ-11` | 1 | 1 | Định danh báo cáo; v1/v2 là hai phiên bản, không hai dịch vụ |
| Phí thuần toàn hành trình | 1.400.000 | 1.400.000 | Dòng phát sinh và điều chỉnh duy nhất |

Cần chỉ rõ báo cáo phân bổ cho khoa theo **nơi yêu cầu**, **nơi thực hiện** hay **khoa phụ trách tại thời điểm phát sinh**. Ba chiều này đều hữu ích nhưng không thể cộng tất cả thành một tổng viện phí. Chuyển người bệnh từ A sang B không phải ghi nhận lại doanh thu nguồn của A ở B.

Nếu mô hình có lượt cha và lượt con, phải chọn mức đếm cho từng chỉ tiêu. Không cộng một lượt cha với hai lượt con thành ba lượt phục vụ nếu chỉ tiêu chỉ đếm lượt con. Tương tự, không đếm một lần bàn giao qua các trạng thái Requested, Accepted, Effective thành ba lần chuyển khoa.

## 10. Điều kiện nghiệm thu có thể dùng cho workshop

| Mã | Dữ kiện và hành động | Kết quả chấp nhận được |
|---|---|---|
| AC-01 | Chuyển A sang B cùng phạm vi, đủ quyền và B nhận | Giữ `E-100`, có phân đoạn cũ/mới, `BG-20` có mốc hiệu lực |
| AC-02 | Có `NEW-SCOPE` hợp lệ, B nhận | Chỉ một lượt đích được tạo; liên kết tiếp nối và chính sách được lưu |
| AC-03 | B từ chối yêu cầu chưa có hiệu lực | Không có chuyển chủ, không thu phí mới; A còn thấy việc đang giữ và lý do từ chối |
| AC-04 | Hai lần nhấp nhận đồng thời cho cùng yêu cầu | Một kết quả có hiệu lực, không sinh hai lượt/tài khoản hoặc hai dòng phí |
| AC-05 | Một người hủy trong khi B đang nhận | Hệ thống kiểm tra phiên bản; chỉ một chuyển trạng thái hợp lệ thắng, bên còn lại nhận trạng thái hiện tại |
| AC-06 | Yêu cầu thiếu căn cứ phân loại phạm vi | Chờ xác minh, không tự đoán mở lượt và không làm mất chủ trách nhiệm |
| AC-07 | Dịch vụ hủy đã giảm phí nhưng chưa hoàn tiền | Phí thuần và số tiền còn phải hoàn được hiển thị riêng, có người xử lý |
| AC-08 | Kết quả v2 đến sau kết thúc lượt nguồn | Lưu phiên bản, gắn nguồn gốc, thông báo đúng người có quyền, không sinh phí/lượt mới |
| AC-09 | Lịch hẹn/thông điệp tiếp nhận bị gửi lại | Trả liên kết đã có hoặc cảnh báo xung đột; không tăng số lượt |
| AC-10 | Nghi trùng hồ sơ người bệnh | Chuyển quy trình xác minh; không tự gộp hoặc đổi liên kết tài chính |
| AC-11 | B đã nhận nhưng đồng bộ tài chính lỗi | Có trạng thái đối chiếu và chủ xử lý; không thu trùng, không tuyên bố toàn bộ đã khớp |
| AC-12 | Tài khoản A và B được cộng tổng ở nhánh B | Phí thuần 800.000 + 600.000 = 1.400.000; công nợ bảo hiểm 900.000 |

Bằng chứng kiểm thử nên gồm ảnh/trích xuất trạng thái, định danh liên kết, lịch sử trách nhiệm, nhật ký quyết định và sổ giao dịch giả lập. Không chỉ nhìn số lượt trên màn hình tổng rồi kết luận mọi luồng phía sau đã đúng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa đặc tả |
|---|---|---|
| Cứ đổi khoa là tạo lượt | Tăng số lượt, phát sinh phí tiếp nhận trùng | Tách thay đổi địa điểm, chủ trách nhiệm và phạm vi lượt trong bảng quyết định |
| Cứ cùng người bệnh là nối vào lượt cũ | Gộp các lần phục vụ độc lập, sai kỳ báo cáo | Xét trạng thái và phạm vi được phê duyệt, không chỉ định danh người bệnh |
| Xem gửi bàn giao là bàn giao xong | Không khoa nào thực sự giữ việc | Có xác nhận nhận, mốc hiệu lực và chủ xử lý khi lỗi |
| Đóng lượt đồng nghĩa đóng tài khoản | Bỏ sót công nợ/hoàn tiền/kết quả muộn | Quản lý vòng đời từng đối tượng và tác vụ còn lại riêng |
| Sao chép danh sách chỉ định sang lượt mới | Làm lại việc đã xong, tính tiền hai lần | Giữ chỉ định gốc, tạo liên kết/tác vụ cần thiết có nguồn gốc |
| Chuyển mọi quyền từ A sang B | Lộ dữ liệu ngoài phạm vi công việc | Cấp quyền theo vai trò, mục đích, việc nhận và thời hạn |
| Dùng `partOf` cho mọi quan hệ trước-sau | Sai cấu trúc lượt, báo cáo cộng trùng | Định nghĩa tiếp nối khác bao thuộc; thống nhất profile tích hợp |
| Dùng phiên bản cấu hình hiện tại cho mọi hồ sơ cũ | Không giải thích được quyết định lịch sử | Chốt phiên bản chính sách và lưu căn cứ tại thời điểm quyết định |
| Xóa lượt mở nhầm | Mất liên kết với hệ thống và chứng từ đã phát hành | Dùng luồng sửa sai có phê duyệt, trạng thái và ánh xạ truy vết |

## Bài thực hành

### Bài tập 1: xác định loại sự kiện

Theo đúng CS-LUOT-03 v1, hãy xác định giữ lượt, mở lượt mới hay chờ xác minh cho bốn tình huống độc lập:

1. Đổi từ phòng A1 sang A2 trong cùng khoa, không thay phạm vi.
2. B chỉ nhận thực hiện một tác vụ của A, không nhận chủ trách nhiệm lượt.
3. Có mã `NEW-SCOPE`, nhưng chưa có người đủ quyền xác nhận.
4. Lượt đã kết thúc; bên phát hành gửi phiên bản kết quả điều chỉnh, không có lần tiếp nhận mới.

Với mỗi tình huống, nêu một đối tượng phải cập nhật và một đối tượng không được tự tạo thêm.

### Bài tập 2: đối chiếu sau bàn giao

Dùng riêng nhánh B của tình huống. Đầu vào sổ giả lập: phí gốc `DV-11` 300.000, `DV-12` 500.000, `DV-13` 200.000, `DV-14` 600.000; đã giảm phí `DV-13` 200.000 nhưng chưa hoàn tiền. Người bệnh đã nộp 100.000 + 200.000 + 200.000 + 200.000 = 700.000; phần phải chịu sau điều chỉnh là 500.000, bảo hiểm chịu 900.000 và chưa trả tiền. `DV-14` đã hoàn thành.

Hãy tính phí thuần, tiền thuần thực nhận lúc này, nghĩa vụ còn phải hoàn người bệnh và phải thu bảo hiểm. Giải thích vì sao không được lấy tiền thuần thực nhận trừ thẳng phí thuần để kết luận toàn bộ chênh lệch là khoản bảo hiểm phải trả.

### Bài tập 3: xử lý yêu cầu lặp

Hai máy trạm gửi nhận `BG-20` thuộc nhánh B (`NEW-SCOPE` đã được duyệt) với cùng khóa yêu cầu. Máy thứ nhất đã ghi hiệu lực và tạo `E-200`; máy thứ hai hết thời gian chờ rồi gửi lại. `DV-14` vẫn chưa thực hiện, chưa ghi phí. Hãy viết kết quả mong đợi về mã lượt đích, số lần bàn giao có hiệu lực và số dòng phí mới do nhận bàn giao. Nêu cách xử lý nếu lần gửi lại có nội dung khoa đích khác.

### Bài tập 4: thiết kế gói nghiệm thu cho bàn giao bị lỗi

Ca độc lập tại cùng cơ sở giả lập: `NB-18` có lượt nguồn `E-310`, yêu cầu `BG-31`, chính sách chốt `CS-LUOT-03 v1`, `NEW-SCOPE` đã được duyệt đúng quyền. Khoa B đã xác nhận chấp nhận nhưng chưa ghi được `Effective` do lỗi cập nhật liên kết lượt; chưa có lượt đích hoạt động. Tác vụ `DV-31` chưa thực hiện, chưa có phí. Sau đó một người dùng B đề nghị xem toàn bộ lịch sử người bệnh dù chỉ được phân công nhận `DV-31`.

Hãy lập bảng tối thiểu năm dòng gồm: trạng thái/chủ trách nhiệm hiện tại, việc đối chiếu được giao cho ai, điều kiện thử lại an toàn, quyền được xem, và kết quả cần có sau khi ghi hiệu lực thành công. Viết thêm hai điều kiện Cho trước–Khi–Thì: thử lại cùng nội dung và truy cập vượt phạm vi. Không tự đặt tiêu chí y khoa hoặc mức phí mới.

### Gợi ý tự đối chiếu

<details>
<summary>Xem gợi ý sau khi làm bài</summary>

**Bài 1:** (1) Giữ lượt, thêm/cập nhật phân đoạn địa điểm, không sinh người bệnh/lượt mới vì chỉ đổi phòng, không đổi phạm vi. (2) Giữ lượt chủ A, cập nhật tác vụ B nhận, không chuyển toàn bộ trách nhiệm lượt vì B chỉ nhận một công việc. (3) Chờ xác minh, ghi việc cần bổ sung phê duyệt, chưa tạo lượt đích hoạt động vì mã `NEW-SCOPE` chưa đủ nếu thiếu xác nhận đúng quyền. (4) Không tạo lượt chỉ để nhận kết quả, lưu phiên bản và thông báo đúng quyền, không tạo chỉ định hay khoản phí mới vì không có lần tiếp nhận hoặc thực hiện mới.

**Bài 2:** Phí thuần vẫn 1.400.000; tiền đã nhận là 700.000, chưa có dòng hoàn; phải hoàn người bệnh 200.000 và phải thu bảo hiểm 900.000. Đối chiếu tại thời điểm này: 1.400.000 = 700.000 + 900.000 − 200.000. Chênh lệch 700.000 giữa phí thuần và tiền đang giữ không phải toàn bộ công nợ bảo hiểm, vì cơ sở còn giữ 200.000 phải trả lại người bệnh. Sau hoàn, tiền thuần 500.000 và phải thu bảo hiểm 900.000.

**Bài 3:** Trả cùng kết quả đã xử lý và cùng mã `E-200` của nhánh mở lượt. Chỉ một bàn giao có hiệu lực; nhận bàn giao không tự sinh dòng phí, việc hoàn thành `DV-14` mới phát sinh một dòng phí theo quy tắc đã nêu. Cùng khóa nhưng khoa đích khác là xung đột nội dung, cần từ chối/đưa đối chiếu; không dùng thông điệp gửi sau để sửa kết quả đã cam kết.

**Bài 4:** Bảng đầu ra có thể dùng các dòng sau:

| Nội dung | Kết quả gợi ý và lý do |
|---|---|
| Hiện tại | `ReconciliationNeeded`; A vẫn giữ phạm vi chờ chuyển vì chưa có `Effective`, B chấp nhận không đồng nghĩa đã nhận hiệu lực |
| Chủ xử lý đối chiếu | Điều phối theo dõi; nhóm tích hợp được phân công sửa liên kết và trả bằng chứng, không để yêu cầu nằm trong hàng đợi không người nhận |
| Thử lại | Tra cùng khóa `BG-31`, so nội dung/phiên bản và trạng thái hiện tại; dùng hoặc hoàn tất liên kết chuẩn bị đã có, không tạo thêm lượt hoạt động do mỗi lần gửi |
| Quyền B | Chỉ xem gói tối thiểu hợp lệ của `DV-31`; từ chối xem toàn lịch sử nếu không có quyền riêng và ghi sự kiện truy cập bị từ chối |
| Sau hiệu lực | Một lượt đích duy nhất liên kết `E-310`; B giữ phạm vi nhận, A giữ việc không chuyển nếu có; biên nhận có người nhận/mốc hiệu lực; vẫn chưa có phí vì dịch vụ chưa thực hiện |

Điều kiện 1: **Cho trước** `BG-31` chưa hiệu lực, lỗi đã xử lý và cùng nội dung; **khi** thử lại, kể cả gửi lặp; **thì** chỉ một lượt đích được hoạt động và một lần bàn giao hiệu lực. Lý do: khóa chống lặp bảo toàn kết quả nghiệp vụ, không chỉ chống hai lần nhấp.

Điều kiện 2: **Cho trước** người nhận chỉ có quyền với gói `DV-31`; **khi** yêu cầu toàn bộ lịch sử; **thì** không trả dữ liệu ngoài phạm vi, ghi từ chối và hướng sang luồng xin quyền được phép. Lý do: việc chấp nhận bàn giao không mở rộng quyền vô hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai lượt có liên hệ tiếp nối chưa đủ căn cứ để ánh xạ quan hệ `Encounter.partOf`?
2. `acknowledgedAt`, `acceptedAt` và `effectiveAt` khác nhau về trách nhiệm vận hành như thế nào?
3. Vì sao một tài khoản vẫn có thể cần xử lý sau khi lượt nguồn đã kết thúc hoạt động?
4. Nếu `KQ-11` có v1 và v2, vì sao báo cáo không được đếm thành hai dịch vụ hoàn thành?
5. Một người nhận B được xem gói bàn giao có được mặc định xem mọi dữ liệu của người bệnh không? Cần kiểm tra thêm gì?
6. Vì sao báo cáo số người bệnh, số lượt và số lần tham gia khoa có thể khác nhau mà không sai?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. `partOf` biểu diễn bao thuộc, còn tiếp nối chỉ mô tả quan hệ trước–sau. Phải xác nhận mô hình lượt cha/con và profile tích hợp trước; dùng sai sẽ làm báo cáo tổng hợp cộng trùng hoặc hiểu sai phạm vi.
2. Xác nhận đã thấy chưa phải chấp nhận; chấp nhận là đồng ý nhận gói, còn hiệu lực là cam kết chuyển đã ghi thành công. Trong mô hình giả lập, trước hiệu lực A vẫn giữ phạm vi chờ chuyển nên sự cố giữa các mốc không làm mất chủ.
3. Khoản phải thu bảo hiểm, nghĩa vụ hoàn tiền hoặc việc đối chiếu có vòng đời riêng. Kết thúc tương tác không chứng minh tiền đã thanh toán xong; tác vụ tài chính cần chủ xử lý và quyền phù hợp.
4. v1/v2 là phiên bản của cùng đối tượng kết quả và cùng lần thực hiện gốc, không phải bằng chứng có dịch vụ mới. Giữ định danh, lý do sửa và liên kết phiên bản để tra cứu mà không nhân số lần hoặc số tiền.
5. Không. Kiểm tra vai trò, người được phân công, mục đích, phạm vi đối tượng và thời hạn quyền; dữ liệu ngoài gói chỉ được xem nếu có căn cứ cấp quyền riêng. Nếu không, từ chối và ghi nhật ký thay vì gửi bản sao ngoài hệ thống.
6. Mỗi chỉ tiêu có đơn vị đếm và khóa khác nhau. Một người có thể có hai lượt tiếp nối và hai phân đoạn khoa; phải công bố mức đếm, không cộng các cấp này thành một tổng “lượt”.

</details>

## Checklist nghiệm thu

- [ ] Đã định nghĩa lượt, phân đoạn khoa, yêu cầu bàn giao và chuỗi hành trình theo ngôn ngữ cơ sở.
- [ ] Đã có chủ sở hữu, phiên bản và thứ tự ưu tiên của chính sách giữ/mở lượt.
- [ ] Đã tách quyết định chuyên môn khỏi bộ quy tắc hành chính, không đặt tiêu chí y khoa trong đặc tả bài này.
- [ ] Đã phân biệt khoa thực hiện dịch vụ với khoa giữ trách nhiệm tổng thể.
- [ ] Đã có chủ trách nhiệm trong lúc chờ, từ chối và lỗi đồng bộ.
- [ ] Đã giữ định danh người bệnh, lịch hẹn, chỉ định và kết quả độc lập với lượt đích.
- [ ] Đã mô tả khoản phí gốc, giảm phí, thu, hoàn và bên chi trả; không thu lại do đổi lượt.
- [ ] Đã chốt quyền trước/sau nhận và quyền xử lý việc còn lại ở nguồn.
- [ ] Đã kiểm thử gửi lặp, xung đột đồng thời, sửa sai, kết quả muộn và hồ sơ nghi trùng.
- [ ] Đã công bố đơn vị đếm của từng báo cáo để không cộng lượt, phân đoạn và hành trình vào cùng một chỉ tiêu.
- [ ] Đã đối chiếu cả hai phương án độc lập: 1.400.000 = 500.000 + 900.000; nhánh B có 800.000 + 600.000, không sao chép khoản nguồn.
- [ ] Đã kiểm tra trước hoàn: 1.400.000 = 700.000 + 900.000 − 200.000, nghĩa vụ hoàn không bị nhầm thành giảm công nợ bảo hiểm.

**Kết luận:** Quyết định mở lượt mới phải giải thích được bằng chính sách định danh và phạm vi trách nhiệm đã phê duyệt, không bằng thao tác đổi khoa trên giao diện. Một thiết kế đúng giữ nguyên nguồn gốc công việc và tiền, cho biết ai đang chịu trách nhiệm, và cho ra tổng đối chiếu nhất quán dù hành trình được biểu diễn bằng một hay nhiều lượt.

## Tài liệu tham khảo

Các trang dưới đây là bản HL7 FHIR R4 4.0.1 cố định đã được đối chiếu. Dùng để tra mô hình dữ liệu và ranh giới tài nguyên; chúng không ban hành chính sách giữ/mở lượt, tỷ lệ bảo hiểm hay quy trình hành chính của CS-M.

1. [HL7 FHIR R4 — Encounter: Scope and Usage, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html). Tra sự khác nhau giữa tổ chức khi xác định lượt mới, lịch sử địa điểm và quan hệ bao thuộc `partOf`.
2. [HL7 FHIR R4 — EpisodeOfCare](https://hl7.org/fhir/R4/episodeofcare.html). Tra mối liên hệ trách nhiệm theo thời gian giữa người bệnh và tổ chức, phân biệt với một Encounter cụ thể.
3. [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html). Tra phạm vi tài khoản và bên chịu trách nhiệm chi trả; lưu ý tài nguyên không chứa thay toàn bộ sổ chi tiết phí, thu và điều chỉnh.
4. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html). Tra liên kết báo cáo với yêu cầu gốc và ngữ cảnh lượt; dùng cho bài toán kết quả đến muộn hoặc điều chỉnh có giữ nguồn gốc, không diễn giải nội dung chuyên môn.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra nhật ký an ninh, quyết định truy cập và đối tượng được đọc nhật ký thô; không dùng nhật ký thay bằng chứng chấp nhận bàn giao.

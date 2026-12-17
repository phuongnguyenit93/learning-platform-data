# Đặt lịch thay cho trẻ em hoặc người được giám hộ

> **Trọng tâm bài học:** Mô hình hóa đặt lịch thay bằng đúng người bệnh, đúng cá nhân thao tác và quyết định quyền có phạm vi, thay vì dùng nhãn người thân hay số điện thoại để cấp quyền. **Nguyên tắc cốt lõi:** Quyền tạo/đổi/hủy lịch, quyền nhận liên hệ, quyền xem kết quả và trách nhiệm tài chính phải được kiểm tra riêng; mọi thay đổi quyền cần chặn hành động tương lai nhưng không xóa lịch sử đã ghi nhận.

## Mục tiêu học tập

- Phân biệt tài khoản thao tác, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả trong một yêu cầu đặt thay.
- Thiết kế ma trận quyền theo người bệnh, hành động, cơ sở, khoảng hiệu lực và đối chiếu quyết định đã duyệt với quan hệ mới khai báo.
- Kiểm chứng yêu cầu gửi lại, hai đại diện đặt đồng thời và quyền thay đổi tại thời điểm xác nhận mà không tiết lộ lịch của người khác.
- Tính riêng khoản dự tính, tiền đã thu, tiền đã hoàn và phần từng bên chịu; xác định bằng chứng cần có trước khi ghi hoàn thành.
- Xây dựng tiêu chí nghiệm thu cho thu hồi quyền, rà soát hồ sơ trùng và kết quả điều chỉnh mà không tự mở rộng quyền truy cập.

Đặt lịch thay xuất hiện khi người thao tác trên cổng đặt lịch không phải người sẽ được tiếp nhận. Sai sót thường bắt đầu từ việc hệ thống dùng chung một thông tin cho nhiều ý nghĩa: số điện thoại vừa được coi là định danh người bệnh, vừa là bằng chứng đại diện, vừa là nơi nhận kết quả, vừa xác định người trả tiền. Một lịch hẹn có thể được tạo thành công nhưng gắn sai người bệnh hoặc làm lộ thông tin cho người chỉ có nhiệm vụ đưa đón.

Bài học tập trung vào quy trình hành chính trong vận hành cơ sở y tế: chọn đúng hồ sơ, kiểm tra quyền thao tác, giữ chỗ, xác nhận, nhắc lịch, tiếp nhận và bàn giao tài chính. Kiến thức BA nền tảng không được trình bày lại. Mọi mã, nhân vật, kênh liên hệ, khoản tiền và quy tắc dưới đây đều là **dữ liệu giả lập dùng để thiết kế và kiểm thử**, không phải quy định của một cơ sở có thật.

## 1. Phạm vi nghiệp vụ và các ranh giới bắt buộc

Trong bài, “trẻ em” và “người được giám hộ” là nhãn tình huống do hồ sơ nghiệp vụ giả lập cung cấp. Bài không đưa ra mốc tuổi, không xác định ai có tư cách đại diện theo pháp luật và không hướng dẫn về đồng ý điều trị. Việc xác nhận căn cứ đại diện trong triển khai thật thuộc quy trình chuyên trách đã được tổ chức phê duyệt. BA chỉ mô hình hóa đầu vào, trạng thái và quyết định mà quy trình đó cung cấp cho hệ thống đặt lịch.

Cần trả lời riêng sáu câu hỏi:

| Chiều thông tin | Câu hỏi phải trả lời | Điều không được suy ra |
|---|---|---|
| Định danh | Ai đang thao tác, người được đặt lịch là ai? | Cùng số điện thoại không chứng minh cùng người bệnh |
| Quan hệ được khai báo | Người thao tác khai có quan hệ gì với người bệnh? | Nhãn cha, mẹ, người thân hay giám hộ không tự cấp quyền |
| Quyền đặt thay | Người này được tạo, đổi, hủy lịch nào, trong phạm vi nào? | Có quyền tạo lịch không mặc nhiên có quyền hủy hoặc sửa hồ sơ |
| Liên hệ | Ai được nhận loại thông báo nào qua kênh nào? | Nhận nhắc lịch không đồng nghĩa được xem kết quả |
| Xem dữ liệu | Người này được xem trường dữ liệu và đối tượng nào? | Thấy lịch hẹn không đồng nghĩa thấy toàn bộ lượt khám |
| Chi trả | Ai chịu phần phí nào, ai thực tế nộp tiền, ai nhận hoàn? | Nộp tiền không tạo quyền đại diện hoặc quyền xem dữ liệu chuyên môn |

Một người có thể giữ nhiều vai trò nhưng mỗi vai trò cần căn cứ và phạm vi riêng. Ngược lại, một lịch có thể có người đặt, người nhận nhắc lịch và người chi trả khác nhau. Không thiết kế một cờ duy nhất `isGuardian=true` rồi mở tất cả chức năng.

## 2. Phân biệt đối tượng trước khi vẽ luồng

### 2.1. Người thao tác, tài khoản và hồ sơ người bệnh

- **Tài khoản người thao tác:** chủ thể đăng nhập, ví dụ `TK-A`, liên kết với cá nhân `CN-A`. Đăng nhập thành công xác nhận tài khoản theo cơ chế của hệ thống, chưa xác nhận quyền thao tác với mọi người bệnh.
- **Hồ sơ người bệnh:** đối tượng được đặt lịch, ví dụ `NB-TE-A`. Hồ sơ này không đổi thành hồ sơ của `CN-A` khi `CN-A` đặt thay.
- **Quan hệ khai báo:** thông tin như “người thân” phục vụ tiếp nhận và rà soát. Trạng thái mới khai báo phải phân biệt với kết quả xét duyệt nghiệp vụ.
- **Quyền đặt thay đã được duyệt:** bản ghi chỉ rõ cá nhân nào được làm hành động nào cho người bệnh nào, tại cơ sở nào và trong khoảng hiệu lực nào.
- **Nhân viên nhập hộ:** nếu tổng đài nhập theo yêu cầu, phải lưu cả nhân viên thực hiện và người yêu cầu. Nhân viên không được dùng tài khoản của người bệnh hoặc ghi mình thành người đại diện.

### 2.2. Lịch hẹn không phải lượt khám hoặc kết quả

| Đối tượng | Ý nghĩa trong mô hình bài học | Liên kết cần giữ |
|---|---|---|
| Yêu cầu đặt lịch | Ý định đang được kiểm tra, có thể bị từ chối | Người yêu cầu, người bệnh dự kiến, mã yêu cầu |
| Lịch hẹn | Cam kết hành chính về thời gian và nguồn lực sau khi đủ điều kiện | Người bệnh, khung giờ, người tạo, căn cứ quyền tại thời điểm tạo |
| Lượt khám | Đối tượng vận hành theo quy trình tiếp nhận của cơ sở | Người bệnh, lịch nguồn nếu có, trạng thái riêng |
| Chỉ định dịch vụ | Yêu cầu dịch vụ phát sinh theo quy trình chuyên môn được phân quyền | Người bệnh, lượt, dịch vụ, trạng thái thực hiện |
| Kết quả | Sản phẩm dữ liệu có phiên bản và quy tắc phát hành riêng | Chỉ định, người bệnh, phiên bản, quyền xem riêng |
| Hồ sơ tài chính | Tập hợp khoản phí, phân bổ, thu, điều chỉnh và hoàn | Người bệnh, lượt hoặc dịch vụ, bên chịu phí, giao dịch gốc |

Bài chỉ xử lý quan hệ vận hành giữa các đối tượng, không đề xuất dịch vụ chuyên môn cho người bệnh. Lịch được xác nhận không tự sinh chỉ định, không chứng minh dịch vụ đã thực hiện và không cho người đặt quyền xem kết quả.

## 3. Mô hình quyền đặt thay có phạm vi

### 3.1. Bản ghi quyền đặt thay

Các tên trường và trạng thái trong phần này là **thiết kế nội bộ giả lập**, không phải bộ trường bắt buộc của FHIR.

| Thuộc tính | Ví dụ giả lập | Ý nghĩa kiểm soát |
|---|---|---|
| `grantId`, `version` | `QD-A`, `3` | Tham chiếu đúng phiên bản quyết định |
| `actorPersonId` | `CN-A` | Cá nhân được phép thao tác, không phải số điện thoại |
| `patientId` | `NB-TE-A` | Chỉ áp dụng cho đúng người bệnh |
| `actions` | Tạo lịch, đổi lịch, hủy lịch | Kiểm tra từng hành động, không dùng nhãn quyền chung |
| `bookingViewScope` | Thông tin hành chính tối thiểu của lịch thuộc phạm vi | Quyền đọc tách khỏi quyền ghi và khỏi dữ liệu kết quả |
| `facilityScope` | `CS-MO-PHONG-A` | Không tự mở quyền sang cơ sở khác |
| `serviceScope` | Nhóm đặt lịch hành chính `NHOM-A` | Giới hạn phạm vi lịch được thao tác |
| `validFrom`, `validUntil` | Các mốc thời gian giả lập do bộ đề cung cấp | Kiểm tra hiệu lực khi thực hiện hành động |
| `appointmentWindow` | Khoảng thời gian hẹn được phép chọn | Tách ngày thao tác khỏi ngày diễn ra lịch |
| `status` | `ACTIVE` | Kết quả hiện hành của vòng đời quyền |
| `reviewDecisionRef` | `XET-A-03` | Tham chiếu quyết định của đầu mối được phân công |
| `reviewedBy`, `reviewedAt` | Nhân viên xét duyệt và thời điểm giả lập | Truy vết người quyết định |
| `supersedes` | Phiên bản trước nếu có | Không ghi đè mất lịch sử cấp hoặc thu hồi |

Không ghi toàn bộ tài liệu nhạy cảm vào màn hình lịch. Bộ phận đặt lịch chỉ cần biết kết quả xét duyệt còn hiệu lực, phạm vi và tham chiếu đến hồ sơ do bộ phận có trách nhiệm quản lý. Quyền mở tài liệu căn cứ là một quyền khác.

Điều kiện khái niệm để chấp nhận một thao tác:

```text
ChoPhepThaoTac =
  TaiKhoanDuocXacThuc
  VA DungLienKetCaNhanTaiKhoan
  VA DungNguoiBenh
  VA QuyenDatThayDangHieuLuc
  VA HanhDongNamTrongPhamVi
  VA DungCoSoVaPhamViLich
  VA ThoiDiemHenNamTrongKhoangChoPhepNeuCo
  VA TrangThaiDoiTuongChoPhepThaoTac
```

Đây là biểu thức nghiệp vụ, không phải mã thực thi. Quy tắc giữ chỗ, đặt trùng, thanh toán và gửi thông báo vẫn là các kiểm tra bổ sung. Hết hiệu lực đặt thay không đồng nghĩa tự xóa hồ sơ hoặc tự hủy mọi lịch đã được tạo trước đó.

### 3.2. Vòng đời và người ra quyết định

| Trạng thái nội bộ | Ý nghĩa | Ứng xử của cổng đặt lịch |
|---|---|---|
| `PENDING_REVIEW` | Đã tiếp nhận thông tin, chưa có quyết định | Chỉ cho xem tiến độ xử lý tối thiểu của chính yêu cầu |
| `ACTIVE` | Được đầu mối có thẩm quyền nghiệp vụ duyệt trong phạm vi | Cho phép hành động phù hợp sau các kiểm tra khác |
| `REJECTED` | Yêu cầu không được chấp thuận | Không xác nhận lịch bằng yêu cầu này; trả hướng xử lý được duyệt |
| `SUSPENDED` | Tạm ngừng trong lúc cần rà soát | Chặn thao tác thay mới thuộc phạm vi tạm ngừng |
| `EXPIRED` | Đã qua khoảng hiệu lực | Yêu cầu rà soát mới, không tự kéo dài |
| `REVOKED` | Đã bị thu hồi từ mốc được ghi nhận | Chặn sử dụng tiếp, giữ quyết định và lịch sử cũ |

Nhân viên đặt lịch không tự xét tư cách đại diện chỉ vì người gọi nêu một quan hệ gia đình. Khi đầu vào mâu thuẫn hoặc chưa đủ, chuyển hàng đợi rà soát cho vai trò được chỉ định. Mọi xử lý thủ công vẫn cần tài khoản nhân viên, lý do, phạm vi và quyết định được lưu; không có lối tắt “bỏ qua quyền vì đã quen khách”.

Nếu một người được duyệt cho hai người bệnh, cần hai phạm vi người bệnh rõ ràng. Quyền với `NB-TE-A` không tự áp dụng cho anh, chị, em hoặc người cùng địa chỉ. Nhiều người đại diện cũng có thể được duyệt độc lập cho cùng một người bệnh; khi đó kiểm tra đặt trùng phải dựa trên người bệnh chứ không dựa trên từng tài khoản.

## 4. Tách liên hệ, quyền xem và tài chính khỏi quan hệ đại diện

### 4.1. Liên hệ theo mục đích

Một tuyến liên hệ cần có người nhận, kênh đã kiểm tra, loại thông báo được phép nhận, phạm vi người bệnh hoặc lịch, khoảng hiệu lực và trạng thái. Ví dụ `LH-A` cho `CN-A` nhận nhắc lịch của `NB-TE-A` qua kênh giả lập `KENH-A` không được dùng để gửi kết quả.

Cần tách ba việc:

1. **Kiểm tra kênh:** người thao tác kiểm soát được kênh liên hệ theo cơ chế đã chọn.
2. **Kiểm tra quyền nhận:** cá nhân đó được nhận nội dung gì cho người bệnh nào.
3. **Kiểm tra trước khi gửi:** ở thời điểm gửi, quyền nhận và tuyến liên hệ còn phù hợp hay không.

Mã xác thực kênh chỉ giải quyết bước đầu theo mức bảo đảm của cơ chế đó. Nó không tự chứng minh quan hệ đại diện, quyền xem dữ liệu hoặc trách nhiệm trả tiền. Với kênh dùng chung, mẫu nhắc lịch phải được giảm thông tin theo chính sách đã duyệt; không đưa nội dung chuyên môn vào thông báo đặt lịch.

### 4.2. Ma trận quyền cho một tình huống giả lập

Mỗi ô “Có” dưới đây là quyền đã được cấp riêng trong bộ dữ liệu mẫu. Không suy ô khác từ một ô có quyền.

| Vai trò/cá nhân trong ca mẫu | Tạo lịch cho người bệnh | Đổi/hủy lịch | Nhận nhắc lịch | Xem kết quả | Thực hiện nộp tiền |
|---|---|---|---|---|---|
| `CN-A` được duyệt cho `NB-TE-A` | Có, trong `QD-A-v3` | Có, trong phạm vi và trạng thái cho phép | Có, qua `LH-A` | Không được cấp trong ca mẫu | Chỉ khi có giao dịch nộp tiền riêng |
| `CN-B` khai là người thân của `NB-TE-A` | Chưa được cấp | Chưa được cấp | Chưa được cấp | Chưa được cấp | Có thể nộp theo quy trình thu đã duyệt, không phát sinh các quyền bên trái |
| `CN-C` được duyệt cho `NB-GH-B` | Có, trong `QD-B-v1` | Không được cấp | Không được cấp | Không được cấp | Không được xác định là bên chi trả trong ca mẫu |
| `CN-TT` nộp tiền cho `NB-TE-A` | Không được cấp | Không được cấp | Không được cấp | Không được cấp | Có, đối với giao dịch thu được chỉ định |

Quyền xem thông tin hành chính tối thiểu để kiểm tra yêu cầu vừa tạo phải được mô tả rõ trong thiết kế, không biến thành quyền đọc toàn bộ lịch sử. Người có quyền tạo nhưng không có quyền đổi chỉ được gửi yêu cầu đổi tới kênh xử lý phù hợp, không được thao tác trực tiếp bằng cách tạo một lịch khác rồi tự hủy lịch cũ.

### 4.3. Bên chịu phí, người nộp và người nhận hoàn

Hồ sơ tài chính cần phân biệt:

- Người bệnh là đối tượng được ghi nhận dịch vụ.
- Bên chịu phí là bên được phân bổ nghĩa vụ trong phương án đã được duyệt hoặc đang ở trạng thái dự tính.
- Người nộp tiền là bên thực hiện một giao dịch thu cụ thể, có thể nộp thay phần của người bệnh.
- Bên bảo hiểm dự kiến hỗ trợ chưa phải khoản đã được chấp nhận hoặc tiền đã nhận.
- Người nhận hoàn phải được xác định theo giao dịch gốc và quyết định hoàn đã duyệt, không mặc định là người có quyền hủy lịch.

## 5. Luồng đặt thay từ yêu cầu đến tiếp nhận

```mermaid
flowchart TD
    A[Người thao tác được xác thực] --> B[Chọn đúng người bệnh trong phạm vi được phép]
    B --> C{Có quyết định đặt thay phù hợp?}
    C -->|Chưa đủ hoặc mâu thuẫn| D[Chuyển hàng đợi rà soát hạn chế dữ liệu]
    C -->|Có| E[Chọn lịch và đối chiếu nguồn lực]
    E --> F[Kiểm tra trùng theo người bệnh và nguồn lực]
    F --> G[Xác nhận người được đặt, phạm vi, liên hệ và dự tính phí]
    G --> H{Kiểm tra lại quyền, phiên bản và chỗ trước khi ghi}
    H -->|Không đạt| I[Không xác nhận; trả hướng xử lý phù hợp]
    H -->|Đạt| J[Ghi lịch cùng căn cứ quyền và dấu vết]
    J --> K[Kiểm tra quyền nhận trước khi gửi thông báo tối thiểu]
    J --> L[Tiếp nhận: đối chiếu người đến và quyền hiện hành]
    L --> M[Tạo hoặc liên kết lượt theo quy trình riêng]
```

### Bước 1. Nhận yêu cầu và xác định người đang thao tác

Cổng trực tuyến ghi nhận tài khoản; tổng đài ghi nhân viên thực hiện và cá nhân yêu cầu. Các kiểm tra định danh theo quy trình được duyệt phải diễn ra trước khi tiết lộ dữ liệu người bệnh. Không dùng câu hỏi “có cùng số điện thoại không?” làm quyết định cuối cùng về danh tính hoặc quyền.

Đối với người chưa được duyệt liên kết, hệ thống chỉ tiếp nhận dữ liệu tối thiểu để xử lý yêu cầu. Không trả danh sách người bệnh có tên hoặc số liên hệ tương tự cho người đang tự khai quan hệ. Kết quả ngoài phạm vi quyền dùng thông báo trung tính, tránh xác nhận rằng một người bệnh cụ thể đã có hồ sơ hay lịch tại cơ sở.

### Bước 2. Chọn đúng hồ sơ người bệnh

Màn hình cần làm nổi bật đối tượng đang được đặt thay và yêu cầu xác nhận trước khi chốt. Việc lựa chọn chỉ diễn ra trong tập hồ sơ người thao tác được phép thấy. Nếu chưa khớp được hồ sơ, tạo yêu cầu rà soát định danh, không tạo ngay hồ sơ mới chỉ vì số liên hệ của người đại diện khác số đã lưu.

Ở quầy có quyền rà soát phù hợp, nhân viên có thể phát hiện hai hồ sơ nghi trùng. Khi đó dừng quyết định tự động, chuyển quy trình đối soát. Người đặt thay không có quyền gộp hồ sơ từ màn hình đặt lịch.

### Bước 3. Kiểm tra quyết định và phạm vi đặt thay

Đọc phiên bản quyết định đang hiệu lực cho đúng cá nhân và người bệnh. Kiểm tra hành động, cơ sở, phạm vi dịch vụ đặt lịch, thời điểm thực hiện và khoảng ngày hẹn nếu có. Nhãn quan hệ chỉ là thông tin bổ sung.

Trong mô hình mẫu, yêu cầu đang chờ duyệt **không chiếm một lịch hẹn đã xác nhận**. Nếu cơ sở thiết kế cơ chế giữ chỗ tạm, đó phải là đối tượng có hạn tự giải phóng, trạng thái rõ và quy tắc riêng; không hiển thị như lịch đã được cơ sở chấp nhận.

### Bước 4. Kiểm tra khung giờ và trùng lịch

Đánh giá đồng thời:

- Nguồn lực của lịch: cơ sở, khung giờ và nguồn lực được quản lý bởi lịch.
- Người bệnh chuẩn hóa: có lịch hoạt động chồng khoảng trong phạm vi kiểm tra đã cấu hình hay không.
- Quan hệ phụ thuộc của lịch: các điều kiện hành chính cần có trước khi được xác nhận.

Trong bộ mẫu, lịch hoạt động chồng khoảng của cùng người bệnh tại cùng cơ sở không được xác nhận tự động. Trường hợp nghiệp vụ cho phép khác đi phải có quy tắc và người xử lý được phê duyệt; không suy ra từ việc hai tài khoản khác nhau cùng gửi yêu cầu.

Số điện thoại, người nộp tiền và người đại diện không phải khóa xác định trùng. Hai trẻ dùng chung liên hệ vẫn là hai người bệnh khác nhau; một người bệnh có hai người đại diện vẫn là một người bệnh để kiểm tra trùng.

### Bước 5. Chốt dữ liệu hành chính và dự tính chi trả

Người thao tác được xem bản tóm tắt thuộc quyền: đúng người bệnh, khung giờ, cơ sở, hành động, tuyến liên hệ và dự tính phí cần biết. Không yêu cầu người đặt chọn nội dung chẩn đoán hoặc tự thiết lập chỉ định chuyên môn.

Dự tính phí phải có nhãn trạng thái. Nếu phần bảo hiểm mới là dự tính, không ghi thành khoản bảo hiểm chắc chắn chi trả, không tự chuyển phần chưa được xác nhận sang người đại diện. Nếu thu một khoản trước, giao dịch phải gắn người bệnh và mục đích thu, không chỉ gắn tài khoản người đặt.

### Bước 6. Kiểm tra lại tại thời điểm ghi xác nhận

Giữa lúc mở trang và bấm xác nhận, chỗ có thể đã hết hoặc quyền vừa bị thu hồi. Hệ thống phải kiểm tra lại quyền, phiên bản hồ sơ liên quan và chỗ trống ở điểm chốt, sau đó ghi lịch và sự kiện liên quan theo cơ chế bảo đảm nhất quán của hệ thống.

Mỗi yêu cầu gửi lại cần mã chống tạo lặp. Cùng mã với cùng nội dung trả kết quả đã ghi; cùng mã nhưng đổi người bệnh hoặc khung giờ phải bị từ chối sử dụng lại mã. Kiểm soát này không thay thế phát hiện hai yêu cầu khác mã từ hai người đại diện.

Nếu đã thu tiền nhưng xác nhận lịch chưa thành công, trả trạng thái đang đối soát cùng mã giao dịch, không yêu cầu thu lần nữa và không nói đã đặt thành công. Bộ phận đặt lịch và thu ngân cần nhìn được cùng mã yêu cầu để xử lý treo giao dịch.

### Bước 7. Thông báo và tiếp nhận

Trước khi gửi, kiểm tra tuyến liên hệ và quyền nhận hiện hành. Ghi nhận phiên bản mẫu và kết quả gửi; gửi thành công không đồng nghĩa người nhận đã đọc hoặc người bệnh đã đến. Nếu thông báo thất bại nhưng lịch đã được ghi thành công, giữ trạng thái lịch, tách trạng thái liên hệ và chuyển xử lý theo quy trình.

Tại tiếp nhận, đối chiếu đúng người bệnh và vai trò người đi cùng. Người đi cùng khác người đặt không khiến hồ sơ người bệnh bị thay đổi. Lịch được đặt hợp lệ trước đây cũng không tự cấp cho người đi cùng quyền xem dữ liệu hiện tại. Các thủ tục ngoài phạm vi đặt lịch được xử lý ở quy trình riêng.

## 6. Sản phẩm mẫu: hai người bệnh, nhiều vai trò

### 6.1. Dữ kiện đầu vào

Cơ sở giả lập `CS-MO-PHONG-A` có khung giờ `KH-A` từ 09:00 đến 09:30 của ngày mô phỏng `D1`. Khung giờ có một chỗ trong bộ đề. Các quyền dưới đây đều còn hiệu lực tại thời điểm bắt đầu tình huống và chỉ áp dụng tại cơ sở này.

| Mã | Dữ kiện được cung cấp |
|---|---|
| `NB-TE-A` | Người bệnh thuộc nhóm tình huống trẻ em; có hồ sơ định danh đã được bộ phận phụ trách đối chiếu |
| `NB-GH-B` | Người bệnh khác, thuộc nhóm tình huống cần quy trình đại diện đã được phân loại; không chia sẻ quyền với `NB-TE-A` |
| `CN-A` / `TK-A` | Được cấp `QD-A-v3`: tạo, đổi, hủy và xem tóm tắt hành chính các lịch thuộc phạm vi của `NB-TE-A` |
| `CN-B` / `TK-B` | Khai là người thân của `NB-TE-A`, chưa có quyền đặt thay đã duyệt |
| `CN-C` / `TK-C` | Được cấp `QD-B-v1`: tạo lịch cho `NB-GH-B` và xem tóm tắt hành chính của yêu cầu mình tạo; không có quyền đổi/hủy |
| `CN-TT` | Người thực tế nộp tiền thay phần của `NB-TE-A`, không có quyền đặt, hủy hay xem kết quả |
| `LH-A` | Cho `CN-A` nhận nhắc lịch của `NB-TE-A` qua kênh giả lập `KENH-A` |
| Phương án phí `PA-A` | Tổng dự tính 600.000 đồng; phần người bệnh dự tính 240.000 đồng, phần bảo hiểm dự tính 360.000 đồng, chưa xác nhận quyền lợi cuối cùng |
| Thu trước `THU-A` | `CN-TT` nộp 240.000 đồng cho `NB-TE-A`, liên kết yêu cầu đặt và chứng từ thu; đây chưa phải toàn bộ phí cuối cùng |

Các khoản của `PA-A` là một phương án dự tính duy nhất: 240.000 + 360.000 = 600.000 đồng. Tiền đã nhận trong nhánh này chỉ là 240.000 đồng. Không ghi thêm 360.000 đồng vào tiền thu hoặc công nợ bảo hiểm đã được chấp nhận.

### 6.2. Diễn biến và kết quả cần ghi nhận

1. `CN-A` chọn đúng `NB-TE-A` trong phạm vi được xem, đặt `KH-A` bằng yêu cầu `YC-A`. Hệ thống kiểm tra `QD-A-v3`, trùng lịch và chỗ còn lại, sau đó tạo `LHEN-A`.
2. Lịch tham chiếu `NB-TE-A`, người yêu cầu `CN-A`, tài khoản thực hiện `TK-A`, quyết định `QD-A-v3`, khung `KH-A` và yêu cầu `YC-A`. Việc nộp tiền bởi `CN-TT` nằm ở `THU-A`, không làm đổi người tạo lịch.
3. Bộ phận tài chính giữ `PA-A` ở trạng thái dự tính, ghi đúng khoản đã thu. Người đặt chỉ thấy phần tài chính được cấp quyền xem; không nhận thêm quyền mở chứng từ của người khác.
4. Hệ thống gửi nhắc lịch tối thiểu cho `CN-A` theo `LH-A`. Không gửi kết quả hoặc lịch sử dịch vụ trong thông báo đó.
5. `CN-B` yêu cầu đổi `LHEN-A`. Vì chưa có quyền, cổng không thực hiện đổi, không tiết lộ chi tiết lịch; nhân viên tiếp nhận có thể tạo phiếu rà soát tối thiểu theo đúng vai trò.
6. `CN-C` yêu cầu tạo lịch cho `NB-GH-B` ở `KH-A` sau khi chỗ đã được xác nhận cho `LHEN-A`. Quyền đặt thay của `CN-C` đạt, nhưng khung giờ không còn chỗ. Hệ thống mời chọn khung khác, không tiết lộ danh tính người đã chiếm chỗ.
7. Khi `NB-TE-A` đến, bộ phận tiếp nhận đối chiếu người bệnh và xử lý lượt `LUOT-A` theo quy trình của cơ sở. Không đổi `patientId` thành người đi cùng; không cho `CN-A` xem kết quả chỉ vì lịch do tài khoản này tạo.

### 6.3. Nhánh độc lập: hai người đại diện cùng đặt cho một người bệnh

Nhánh này dùng lại trạng thái ban đầu có chỗ trống, không cộng với lịch đã chiếm chỗ ở mục trên. Giả sử `CN-D` cũng có quyền hợp lệ riêng cho `NB-TE-A`.

`CN-A` và `CN-D` gửi hai yêu cầu khác mã cho cùng người bệnh, cùng khung giờ gần như đồng thời. Hệ thống cần bảo đảm chỉ một yêu cầu chiếm được chỗ theo quy tắc mẫu. Yêu cầu còn lại nhận thông báo phù hợp với quyền xem của người gửi, ví dụ không thể tạo thêm lịch theo lựa chọn hiện tại. Cổng không tự công bố tài khoản nào đã tạo lịch hoặc mở lịch của người đại diện kia.

Nếu hệ thống chỉ kiểm tra trùng theo `createdBy`, cả hai yêu cầu sẽ vượt kiểm tra dù người bệnh chỉ có một. Nếu chỉ kiểm tra chống gửi lặp theo mã yêu cầu, hai mã khác nhau vẫn có thể tạo trùng. Vì vậy cần cả kiểm tra trùng nghiệp vụ theo người bệnh và cơ chế ghi nhận chỗ nhất quán ở thời điểm xác nhận.

### 6.4. Nhánh hủy trước tiếp nhận sau khi đã thu tiền

Trong một nhánh riêng, `LHEN-A` đã tạo và `THU-A` đã thu 240.000 đồng, chưa phát sinh dịch vụ. `CN-A` gửi hủy khi quyền hủy còn hiệu lực. Quy tắc giả lập của nhánh này cho phép hoàn toàn bộ khoản thu trước sau khi đầu mối tài chính duyệt.

Kết quả phải tách được:

- Lịch chuyển hủy và chỗ được giải phóng theo quy tắc nguồn lực.
- Yêu cầu hoàn tham chiếu `THU-A`, người nộp gốc `CN-TT`, số tiền 240.000 đồng và quyết định duyệt hoàn. Chưa xác nhận hoàn thành nếu chỉ mới tạo yêu cầu.
- Sau khi giao dịch hoàn thành được đối soát: tiền nhận 240.000 đồng, tiền hoàn 240.000 đồng, tiền thu ròng bằng 0; không có khoản bảo hiểm đã thu trong nhánh này.
- `CN-A` không được tự chọn người nhận hoàn khác chỉ vì có quyền hủy; `CN-TT` không được hủy lịch chỉ vì đã nộp tiền.

Nếu lượt đã bắt đầu hoặc đã có dịch vụ, không áp dụng máy móc nhánh “hủy trước tiếp nhận”. Hệ thống chuyển tới quy trình hủy dịch vụ, điều chỉnh khoản phí và hoàn phù hợp với trạng thái thực tế.

### 6.5. Bộ đầu ra nghiệm thu của ca chính

Bảng dưới là sản phẩm đầu ra sau mục 6.2, **trước các nhánh độc lập**. Đây là bộ liên kết nghiệp vụ nội bộ, không phải thông điệp FHIR hay bảng công khai cho mọi vai trò.

| Đối tượng | Nội dung phải đối chiếu được | Bằng chứng đạt |
|---|---|---|
| Yêu cầu `YC-A` và lịch `LHEN-A` | Người bệnh `NB-TE-A`; cá nhân `CN-A`; tài khoản `TK-A`; cơ sở `CS-MO-PHONG-A`; khung `KH-A`; căn cứ `QD-A-v3` | Một lịch được xác nhận, một chỗ đã chiếm; lịch sử giữ kết quả kiểm tra tại thời điểm chốt |
| Kiểm soát quyền | `CN-B` chưa được đổi; `CN-C` được tạo cho `NB-GH-B` nhưng không còn chỗ | Nhật ký nội bộ tách lý do thiếu quyền với hết chỗ; phản hồi bên ngoài không lộ người đặt hoặc người chiếm chỗ |
| Liên hệ theo `LH-A` | Người nhận `CN-A`, kênh `KENH-A`, nội dung nhắc lịch hành chính tối thiểu | Có lần kiểm tra quyền nhận, mẫu thông báo và kết quả gửi; không gộp trạng thái gửi với trạng thái lịch |
| Phương án `PA-A` và thu `THU-A` | Dự tính 600.000 đồng = phần người bệnh 240.000 + phần bảo hiểm 360.000; thực thu 240.000 từ `CN-TT` | Chứng từ thu liên kết đúng người bệnh và yêu cầu; phần bảo hiểm vẫn dự tính, không có tiền bảo hiểm đã nhận |
| Lượt `LUOT-A` khi tiếp nhận | Liên kết `NB-TE-A` và lịch nguồn `LHEN-A` | Có bằng chứng tiếp nhận theo quy trình riêng; không đổi người bệnh thành người đi cùng |
| Quyền kết quả | Không cấp cho `CN-A`, `CN-C` hoặc `CN-TT` từ việc đặt/nộp tiền | Mở kết quả phải đi qua kiểm tra quyền riêng; nhắc lịch không kèm dữ liệu kết quả |

**Bốn điểm lựa chọn thiết kế:**

1. Lưu cả người bệnh, cá nhân yêu cầu và tài khoản thực hiện để phân biệt đối tượng nhận dịch vụ với người chịu trách nhiệm thao tác; không dùng một trường “chủ lịch” cho cả ba.
2. Gắn đúng phiên bản `QD-A-v3` để giải thích vì sao lịch đã được tạo hợp lệ; thao tác tiếp theo vẫn dùng quyền hiện hành, không dùng phiên bản lịch sử làm quyền vĩnh viễn.
3. Tách kiểm tra quyền với kiểm tra chỗ vì `CN-C` có quyền nhưng không đủ điều kiện nguồn lực. Tách mã lý do nội bộ khỏi thông báo ngoài giúp hỗ trợ vận hành mà không lộ lịch của người khác.
4. Tách `PA-A`, `THU-A` và yêu cầu hoàn để dự tính không bị ghi thành tiền đã nhận, hủy lịch không bị ghi thành hoàn tiền, và người đặt không tự trở thành người nhận hoàn.

**Tiêu chí chấp nhận để chạy ca mẫu và các nhánh:**

| Mã | Given – điều kiện đầu | When – sự kiện | Then – kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | `QD-A-v3` hợp lệ, `NB-TE-A` chưa trùng lịch và `KH-A` còn chỗ | `CN-A` xác nhận `YC-A`, rồi gửi lại cùng mã và cùng nội dung | Chỉ một `LHEN-A`; lần gửi lại trả kết quả đã ghi, không thu tiền hoặc gửi tác vụ trùng |
| AC-02 | Ca chính đã chiếm chỗ; `CN-C` có quyền cho `NB-GH-B` | `CN-C` chọn `KH-A` | Không tạo thêm lịch; không dùng lỗi quyền để che lỗi nguồn lực trong nhật ký, không lộ danh tính người đang giữ chỗ |
| AC-03 | Nhánh độc lập có hai đại diện hợp lệ cho cùng người bệnh và một chỗ trống | Hai yêu cầu khác mã cùng chốt | Tối đa một lịch được xác nhận; yêu cầu còn lại không chiếm thêm chỗ, không mở lịch ngoài phạm vi đọc |
| AC-04 | Nhánh hủy có `THU-A` 240.000 đồng, chưa có dịch vụ, quyền hủy còn hiệu lực | Hủy lịch rồi tài chính duyệt và đối soát hoàn | Trước đối soát chỉ ghi chờ hoàn; sau bằng chứng hoàn 240.000 đồng mới ghi thu ròng 0, giữ người nộp gốc `CN-TT` |
| AC-05 | Lịch đã hợp lệ, sau đó quyền đặt thay bị thu hồi và tuyến liên hệ cũ cần rà soát | Có yêu cầu đổi hoặc tác vụ nhắc lịch đang xếp hàng | Chặn thao tác không còn quyền, kiểm tra lại tuyến nhận trước gửi; giữ lịch và dấu vết, chuyển đầu mối xử lý thay vì tự hủy |

## 7. Ngoại lệ liên thông cần giữ đúng biên

| Tình huống | Rủi ro nếu xử lý tắt | Cách mô hình hóa trong phạm vi đặt thay |
|---|---|---|
| Hai trẻ dùng chung kênh liên hệ | Gộp hồ sơ hoặc chặn nhầm lịch | Khóa kiểm tra theo từng người bệnh; liên hệ là liên kết riêng, không là khóa duy nhất |
| Chọn nhầm người trong danh sách được phép | Lịch, khoản thu và thông báo gắn sai người | Hiển thị rõ người được đặt trước chốt; sửa sai qua quy trình truy vết, không lặng lẽ thay người bệnh sau khi đã có đối tượng liên quan |
| Hai hồ sơ nghi cùng một người bệnh | Tạo lịch chồng hoặc chuyển quyền nhầm | Rà soát định danh và duyệt gộp thủ công theo quy trình; giữ mã nguồn và liên kết lịch sử |
| Hồ sơ được gộp sau khi đã đặt | Hợp nhất mọi quyền của hai hồ sơ thành quyền rộng hơn | Dùng ánh xạ định danh đã duyệt để rà soát lịch và quyền; không tự hợp nhất quyền truy cập; phạm vi chưa rõ chuyển rà soát |
| Quyền bị thu hồi sau khi lịch đã xác nhận | Tiếp tục đổi/hủy và nhắc lịch cho người đã mất quyền | Chặn thao tác tương lai; đánh giá lại tuyến liên hệ, hàng đợi gửi và quyền đọc; giữ lịch để đầu mối xử lý thay vì tự hủy |
| Quyền thay đổi trong lúc người dùng mở trang | Xác nhận bằng trạng thái cũ | Kiểm tra phiên bản quyền ở thời điểm chốt; báo cần rà soát lại khi không còn phù hợp |
| Hai bên đưa thông tin đại diện mâu thuẫn | Cổng tự chọn một bên theo thứ tự gọi điện | Chuyển vai trò rà soát; không tiết lộ thông tin bên còn lại; quyết định xử lý phải có người chịu trách nhiệm |
| Một bên có quyền tạo, bên khác có quyền hủy | Dùng quyền của người tạo cho mọi thao tác sau | Mỗi thao tác dùng quyền hiện hành của người đang thực hiện, kết hợp trạng thái lịch |
| Hủy dịch vụ đã thu tiền | Hủy lịch rồi coi tiền đã được hoàn | Tách lịch, dịch vụ, khoản phí và giao dịch hoàn; giữ chứng từ gốc và trạng thái đối soát |
| Kết quả có phiên bản điều chỉnh | Người đặt cũ tiếp tục mở bản đã thay thế qua đường dẫn cũ | Quyền xem do quy trình phát hành kết quả quyết định; quản lý phiên bản và dấu vết; không phát hành qua quyền đặt lịch |

Ví dụ tài chính độc lập cho dòng hủy dịch vụ: hai dịch vụ giả lập `DV-X` 300.000 đồng và `DV-Y` 200.000 đồng đã thu tổng 500.000 đồng từ `CN-NOP-X`. Sau đó `DV-Y` chưa thực hiện được hủy theo quyết định đã duyệt, khoản phí của nó được điều chỉnh giảm 200.000 đồng và hoàn đủ 200.000 đồng đã được đối soát. Khi đó phí ròng và tiền thu ròng đều là 300.000 đồng. Bên bảo hiểm trong ví dụ độc lập này chịu 0 đồng; bên chi trả theo phương án là bên nộp thay cho người bệnh. Không cộng các số này với `PA-A` ở mục 6, không tự hủy `DV-X` và không cấp quyền xem kết quả cho `CN-NOP-X`.

Ví dụ phiên bản kết quả cũng chỉ xét luồng dữ liệu: `KQ-A-v1` được thay thế bởi `KQ-A-v2`, với lý do, người thực hiện và thời điểm được ghi nhận trong quy trình chuyên trách. Lịch `LHEN-A` vẫn liên kết đúng người bệnh và lượt nguồn. Người có quyền đặt thay chỉ thấy thông tin thuộc phạm vi của mình; quyền truy cập bản kết quả hiện hành hay lịch sử là quyết định riêng. Không xóa `v1` để làm mất dấu vết hoặc coi thông báo nhắc lịch là thông báo phát hành kết quả.

## 8. Thay đổi quyền không được phá vỡ lịch sử

Khi một quyết định đặt thay bị thay thế hoặc thu hồi, cần xử lý cả hiện tại lẫn các công việc đã xếp hàng:

1. Ngừng cấp thao tác mới dựa trên phiên bản không còn hiệu lực và kiểm tra lại quyền ở hệ thống xử lý, không chỉ ẩn nút trên giao diện.
2. Đánh giá lại thông báo chưa gửi, đường dẫn xem lịch và phiên làm việc theo cơ chế thu hồi đã thiết kế. Đường dẫn sở hữu sẵn không được tự trở thành quyền truy cập vĩnh viễn.
3. Chuyển các lịch tương lai cần rà soát liên hệ tới đầu mối vận hành. Không tự chỉ định một người thân khác làm người nhận mới.
4. Giữ lịch sử người đã tạo, căn cứ đã dùng và thời điểm đã xác nhận. Bản ghi quyết định tại thời điểm cũ giải thích hành động quá khứ, không cho phép tiếp tục dùng quyền cũ.
5. Không xóa giao dịch thu hoặc đổi người nộp trong chứng từ lịch sử khi thay người đại diện. Nếu có điều chỉnh tài chính, tạo bản ghi điều chỉnh liên kết đúng nguồn.

Việc lưu lịch sử không có nghĩa mọi người từng liên quan được đọc lịch sử đó. Dữ liệu giám sát và tài liệu căn cứ cần quyền truy cập riêng, theo mục đích và vai trò nghiệp vụ.

## 9. Dấu vết nghiệp vụ và khả năng vận hành

Với mỗi thao tác quan trọng, lưu tối thiểu các thông tin cần thiết theo thiết kế đã duyệt:

| Nhóm thông tin | Nội dung cần truy vết |
|---|---|
| Ai | Tài khoản thực hiện, cá nhân yêu cầu, nhân viên nhập hộ nếu có |
| Cho ai | Mã người bệnh được xác định; tham chiếu ánh xạ định danh nếu qua rà soát |
| Làm gì | Tạo, đổi, hủy, xem, gửi thông báo hoặc ghi nhận yêu cầu hoàn |
| Dựa vào đâu | Mã và phiên bản quyết định quyền, phạm vi, kết quả đánh giá |
| Trên đối tượng nào | Yêu cầu, lịch, khung giờ, lượt hoặc chứng từ liên quan |
| Kết quả | Thành công, từ chối, chờ rà soát; mã lý do và trạng thái trước/sau phù hợp |
| Khi nào và bằng luồng nào | Thời điểm, kênh tiếp nhận, mã tương quan để theo dõi liên hệ thống |

Không ghi mật khẩu, mã xác thực hoặc bản sao toàn bộ tài liệu căn cứ vào nhật ký đặt lịch. Người xử lý lịch thông thường không cần xem chi tiết tài liệu nhạy cảm của người đại diện. Màn hình ngoài phạm vi quyền nên dùng thông báo trung tính; mã lý do chi tiết dành cho đúng người xử lý nội bộ.

Các chỉ số vận hành hữu ích gồm tỷ lệ yêu cầu chuyển rà soát quyền, số lần chọn sai người bệnh được phát hiện trước xác nhận, số xung đột đặt đồng thời, số thông báo bị dừng do quyền thay đổi và số khoản hoàn còn chờ đối soát. Khi phân tích, tách lỗi xác thực, thiếu quyền, hết chỗ và gửi thông báo thất bại; chúng có chủ sở hữu xử lý khác nhau. Báo cáo tổng hợp không cần đưa nội dung kết quả hoặc tài liệu căn cứ vào bảng điều hành đặt lịch.

## Lỗi thường gặp và cách sửa

| Thiết kế dễ sai | Hậu quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Lưu một tài khoản gia đình rồi dùng một hồ sơ người bệnh | Gắn nhầm lịch, lượt và khoản phí giữa các thành viên | Duy trì hồ sơ từng người bệnh, tài khoản chỉ liên kết qua các quyền có phạm vi |
| Xem nhãn người thân là quyền đại diện | Người tự khai có thể thao tác ngoài quyền | Tách khai báo quan hệ khỏi quyết định đã duyệt và trạng thái hiệu lực |
| Kiểm tra quyền một lần khi đăng nhập | Quyền thu hồi vẫn dùng được trong phiên cũ | Kiểm tra tại từng thao tác nhạy cảm và khi gửi thông báo |
| Cấp quyền xem kết quả cùng quyền đặt | Lộ dữ liệu ngoài mục đích hành chính | Tách quyền đọc theo đối tượng và mục đích; không tự kế thừa |
| Lấy người nộp làm người hủy hoặc nhận hoàn | Hủy sai lịch, hoàn sai bên | Tách quyền hủy, giao dịch nộp và quyết định hoàn có đối soát |
| Đồng bộ gộp hồ sơ bằng cách cộng toàn bộ quyền | Mở rộng truy cập ngoài căn cứ ban đầu | Giữ nguồn, rà soát từng phạm vi quyền sau ánh xạ, chặn phần chưa rõ |
| Xóa lịch khi có tranh chấp đại diện | Mất dấu vết và làm gián đoạn vận hành | Giữ lịch sử, tạm chặn thao tác thuộc phạm vi cần rà soát và chuyển đúng đầu mối |
| Xác nhận lịch chỉ dựa trên chỗ trống trên màn hình | Ghi đè hoặc đặt chồng khi nhiều người thao tác | Kiểm tra lại quyền và nguồn lực lúc chốt; kết hợp chống gửi lặp với kiểm tra trùng nghiệp vụ |

## 10. Câu hỏi phân tích để làm rõ với chủ quy trình

Khi chuyển mô hình giả lập thành yêu cầu của một tổ chức, BA cần làm rõ bằng quy trình được phê duyệt, không tự quyết thay:

- Đầu mối nào cung cấp kết quả xét duyệt quyền đặt thay, ai được thay đổi hoặc thu hồi và phạm vi trách nhiệm của nhân viên đặt lịch là gì?
- Mỗi quyền gồm hành động, người bệnh, cơ sở, khoảng hiệu lực và giới hạn ngày hẹn nào? Quyền đọc tối thiểu sau khi tạo yêu cầu được mô tả ra sao?
- Khi thiếu căn cứ, có tiếp nhận yêu cầu chờ rà soát không, có giữ chỗ tạm không và điều gì bảo đảm không nhầm với lịch xác nhận?
- Khi nhiều đại diện cùng có quyền, quy tắc phát hiện đặt trùng và xử lý yêu cầu đổi/hủy xung đột là gì?
- Những thông báo nào được gửi cho ai, cần kiểm tra lại quyền lúc nào, ai xử lý khi không còn tuyến liên hệ phù hợp?
- Khoản nào là dự tính, khoản nào đã chấp nhận, khoản nào đã thu? Ai được nhận hoàn, ai duyệt và dùng bằng chứng đối soát nào?
- Sau rà soát gộp hồ sơ, thay quyền hoặc điều chỉnh kết quả, hệ thống nào là nguồn quyết định và hệ thống đặt lịch nhận cập nhật theo cách nào?

Tài liệu yêu cầu đủ rõ khi có thể tái dựng: **ai đã thao tác cho người bệnh nào, hành động nào được phép tại thời điểm đó, thông báo đến đúng ai và tiền được ghi nhận cho đúng bên**. Những quyết định về chuyên môn, tư cách pháp lý hay đồng ý điều trị nằm ngoài phạm vi bài học đặt lịch thay này.

## Bài thực hành

Các bài dưới đây độc lập, không cộng lịch hoặc tiền giữa các bài. Mọi kết quả xét duyệt, quy tắc và dữ kiện là giả lập; không yêu cầu người học tự xác định tư cách pháp lý.

### Bài 1. Lập ma trận từ bằng chứng có sẵn

**Đầu vào:** `NB-T1` và `NB-G2` dùng chung kênh `KENH-CHUNG`. `CN-P` có quyết định `Q-P-v1` còn hiệu lực cho phép tạo và xem tóm tắt hành chính lịch của `NB-T1`, không cho đổi/hủy; tuyến `LH-P` cho nhận nhắc lịch của người bệnh này. `CN-Q` chỉ khai là người thân của `NB-G2`, đã kiểm tra kênh nhưng chưa có quyết định đặt thay. `CN-N` chỉ được ghi là người nộp một khoản thu cho `NB-T1`. Không ai được cấp quyền xem kết quả trong bộ đề.

**Đầu ra:** Lập ma trận 3 cá nhân × 5 hành động: tạo, đổi/hủy, nhận nhắc lịch, xem kết quả, mở tài liệu căn cứ; ghi rõ người bệnh và căn cứ cho ô được phép. Viết hai quy tắc ngăn suy quyền từ kênh dùng chung hoặc giao dịch nộp tiền. Không suy quyền mở tài liệu căn cứ khi đầu vào không cấp.

### Bài 2. Xác nhận đồng thời và gửi lại

**Đầu vào:** Hai đại diện `CN-R`, `CN-S` đều có quyền tạo lịch cho `NB-X`, cùng cơ sở và khung `KH-X` một chỗ. Người bệnh chưa có lịch trùng. `YC-R` và `YC-S` khác mã cùng được gửi gần đồng thời. Giả sử `YC-R` được ghi thành công trước. Sau đó có lần gửi lại `YC-R` nguyên nội dung, rồi một lần dùng `YC-R` nhưng đổi sang người bệnh `NB-Y`; quyền với `NB-Y` không được cung cấp.

**Đầu ra:** Viết bảng kết quả cho bốn lần gửi, nêu một bất biến về số lịch/chỗ, ba nhóm dữ liệu dấu vết cần giữ và giải thích vì sao chỉ kiểm tra mã chống lặp chưa đủ. Không tiết lộ người thắng cho tài khoản không có quyền xem lịch đó.

### Bài 3. Thu hồi giữa lúc mở trang và gửi thông báo

**Đầu vào:** `CN-U` đã tạo lịch `LHEN-U` hợp lệ cho `NB-U` bằng `Q-U-v2`. Sau đó màn hình đổi lịch còn mở, tác vụ nhắc lịch chưa gửi và một đường dẫn xem lịch cũ còn được lưu. Đầu mối có trách nhiệm phát hành sự kiện `THUHOI-U` thu hồi phạm vi tạo/đổi/hủy/xem lịch của `CN-U`; tuyến nhận cũ chỉ dựa trên quyết định này và chưa có tuyến thay thế được duyệt. Một cuộc gọi tự khai yêu cầu chuyển nhắc lịch sang `CN-V`, chưa được đối chiếu.

**Đầu ra:** Lập bảng xử lý bốn đối tượng: yêu cầu đổi, tác vụ nhắc lịch, đường dẫn cũ, lịch đã tạo. Nêu bằng chứng cần đối chiếu trước khi nhận tuyến mới và tối thiểu bốn trường truy vết sự kiện thu hồi; không xóa lịch, không tự chuyển người nhận.

### Bài 4. Tách hủy dịch vụ khỏi hoàn tiền

**Đầu vào:** `NB-F` có hai dịch vụ giả lập `DV-F1` 400.000 đồng và `DV-F2` 200.000 đồng. Phương án đã duyệt phân bổ toàn bộ 600.000 đồng cho phía người bệnh, bảo hiểm 0 đồng; `CN-F` nộp thay đủ 600.000 đồng qua `THU-F`. `CN-H` được cấp riêng quyền yêu cầu hủy `DV-F2` trong nhánh này và gửi yêu cầu khi dịch vụ chưa thực hiện; không suy quyền này từ quyền hủy lịch. Đầu mối có trách nhiệm duyệt hủy, điều chỉnh giảm 200.000 đồng và duyệt hoàn về bên nộp gốc. Tại mốc `M1` chưa có bằng chứng hoàn; tại `M2` có giao dịch hoàn 200.000 đồng được đối soát. `CN-F` không có quyền hủy hay xem kết quả.

**Đầu ra:** Lập bảng tại `M1` và `M2` gồm phí ròng, phân bổ người bệnh/bảo hiểm, tiền đã nhận, tiền đã hoàn, tiền thu ròng, phần chờ hoàn. Nêu ba liên kết bằng chứng cần giữ và phản hồi khi `CN-H` đề nghị tự đổi người nhận hoàn. Không cộng số liệu từ ca chính.

### Bài 5. Đối chiếu hồ sơ nghi trùng và phiên bản kết quả

**Đầu vào:** `NB-M1`, `NB-M2` nghi cùng một người nhưng mới trùng kênh liên hệ; chưa có quyết định gộp. `CN-M` chỉ có quyền đặt và xem tóm tắt lịch của `NB-M1`, không có quyền kết quả. `LHEN-M` đã liên kết `NB-M1`; quy trình chuyên trách thông báo `KQ-M-v2` thay `KQ-M-v1` và có tham chiếu lượt/chỉ định nguồn, lý do, người sửa, thời điểm. Chưa có căn cứ cho phép `CN-M` đọc kết quả. Sau đó đầu mối rà soát mới cung cấp quyết định gộp đã duyệt `GOP-M`, có ánh xạ nguồn–đích và phạm vi xử lý quyền cần rà soát.

**Đầu ra:** Viết hai chặng xử lý trước/sau `GOP-M`, chỉ ra dữ liệu cần giữ cho lịch và kết quả, dữ liệu không được tự hợp nhất, cùng ba tiêu chí Given–When–Then. Chỉ xử lý định danh, truy cập và phiên bản; không diễn giải nội dung chuyên môn của kết quả.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Ma trận tối thiểu:

| Cá nhân | Tạo lịch | Đổi/hủy | Nhận nhắc lịch | Xem kết quả | Mở tài liệu căn cứ |
|---|---|---|---|---|---|
| `CN-P` | Có, chỉ `NB-T1` theo `Q-P-v1` và các điều kiện đặt lịch khác | Không được cấp | Có, chỉ `NB-T1` theo `LH-P`, kiểm tra lại trước gửi | Không được cấp | Không được cấp |
| `CN-Q` | Chưa được cấp cho `NB-G2`; chuyển rà soát | Không được cấp | Chưa được cấp | Không được cấp | Không được cấp |
| `CN-N` | Không được cấp | Không được cấp | Không được cấp | Không được cấp | Không được cấp |

Hai quy tắc: khóa theo người bệnh chứ không theo kênh, vì kênh dùng chung không hợp nhất hai hồ sơ; giao dịch nộp tiền chỉ chứng minh nghiệp vụ thu, không tạo quyền đặt hoặc đọc. Với mọi người bệnh khác ngoài phạm vi đã nêu, không suy thêm quyền. Kiểm tra kênh của `CN-Q` không thay thế quyết định quyền nhận hoặc đặt thay.

**Bài 2.** Bảng bốn lần gửi:

| Lần gửi | Kết quả | Giải thích |
|---|---|---|
| `YC-R` lần đầu | Một lịch, chiếm một chỗ | Quyền và điều kiện được kiểm tra tại lúc chốt |
| `YC-S` lần đầu | Không tạo thêm; phản hồi trung tính | Xung đột người bệnh/nguồn lực, không lộ lịch ngoài quyền |
| `YC-R` gửi lại nguyên nội dung | Trả kết quả đã lưu, không tạo tác vụ lặp | Cùng mã và cùng nội dung thuộc cùng yêu cầu |
| `YC-R` đổi sang `NB-Y` | Từ chối dùng lại mã; không tạo lịch hoặc tiết lộ `NB-Y` | Mã cũ không được tái sử dụng cho nội dung khác, cũng không cấp quyền cho người bệnh khác |

Bất biến: với bộ quy tắc này có tối đa một lịch xác nhận cho `NB-X` tại `KH-X` và số chỗ đã chiếm không vượt một. Lưu nhóm chủ thể/người bệnh, mã yêu cầu–đối tượng–phiên bản quyền, và thời điểm–kết quả–lý do kiểm tra. Mã chống lặp không chặn được hai mã khác nhau; vẫn cần kiểm tra trùng theo người bệnh và ghi nhận nguồn lực nhất quán tại điểm chốt.

**Bài 3.** Bốn đối tượng được xử lý riêng:

| Đối tượng | Xử lý | Lý do |
|---|---|---|
| Yêu cầu đổi còn trên màn hình | Kiểm tra lại ở hệ thống xử lý và chặn | Quyền hiện hành đã bị thu hồi, màn hình cũ không cấp quyền |
| Tác vụ nhắc lịch chưa gửi | Dừng dùng tuyến cũ và chuyển rà soát | Chưa có tuyến nhận thay thế hợp lệ |
| Đường dẫn xem lịch cũ | Không trả dữ liệu khi quyền đọc không còn | Biết đường dẫn không thay thế quyền hiện hành |
| `LHEN-U` đã tạo | Giữ lịch sử, chuyển đầu mối nếu cần cập nhật liên hệ | Thu hồi quyền không đồng nghĩa hủy lịch đã hợp lệ |

Đối chiếu sự kiện `THUHOI-U`, nguồn ra quyết định, phiên bản/phạm vi và hiệu lực; tuyến mới cần danh tính người nhận, kết quả xét duyệt quyền nhận theo người bệnh/mục đích và kiểm tra kênh theo quy trình, không chỉ cuộc gọi. Dấu vết gồm mã sự kiện, quyết định nguồn/phiên bản, cá nhân/người bệnh, phạm vi thu hồi, mốc hiệu lực, người quyết định và các tác vụ bị dừng. Lịch từng hợp lệ không thành vô hiệu tự động, nhưng quyết định cũ không cho phép hành động mới.

**Bài 4.** Tách điều chỉnh khoản phí và tiền thực chuyển:

| Mốc | Phí ròng | Phân bổ người bệnh / bảo hiểm | Đã nhận | Đã hoàn được đối soát | Thu ròng | Chờ hoàn |
|---|---:|---|---:|---:|---:|---:|
| `M1` | 400.000 | 400.000 / 0 đồng | 600.000 | 0 | 600.000 | 200.000 |
| `M2` | 400.000 | 400.000 / 0 đồng | 600.000 | 200.000 | 400.000 | 0 |

Đơn vị là đồng. Ở `M1`, tiền thu ròng lớn hơn phí ròng 200.000 đồng là khoản chờ hoàn, không phải doanh thu thêm hoặc phí của bảo hiểm. Giữ liên kết `DV-F2`–khoản phí–quyết định hủy/điều chỉnh; `THU-F`–`NB-F`–người nộp `CN-F`; yêu cầu/duyệt hoàn–giao dịch gốc–bằng chứng đối soát. Không chấp nhận `CN-H` tự đổi người nhận vì quyền hủy không bao gồm quyền quyết định nhận tiền; yêu cầu thay đổi phải qua quy trình tài chính riêng đã duyệt. Không hủy `DV-F1`, không cấp quyền hủy hay xem kết quả cho `CN-F` từ việc nộp tiền.

**Bài 5.** Trước `GOP-M`, không gộp chỉ từ kênh trùng, không mở `NB-M2` cho `CN-M`; chuyển rà soát có kiểm soát dữ liệu. Sau `GOP-M`, dùng ánh xạ đã duyệt để rà soát liên kết lịch và kiểm tra trùng theo định danh chuẩn, giữ mã nguồn, quyết định và lịch sử; không cộng quyền hai hồ sơ, phần chưa rõ tiếp tục chặn/chuyển rà soát. Giữ đường dẫn nguồn lịch–người bệnh–lượt–chỉ định của kết quả; giữ `v1`, `v2`, quan hệ thay thế, lý do, người sửa và thời điểm trong phạm vi đọc phù hợp. Việc liên kết qua ánh xạ không tự cấp cho `CN-M` quyền xem kết quả.

Ba tiêu chí: (1) Given chưa có quyết định gộp, When thấy kênh trùng, Then không tự gộp hay chuyển quyền; (2) Given `GOP-M` hợp lệ, When đối chiếu liên kết, Then có ánh xạ và lịch sử nguồn–đích, từng quyền được rà soát riêng; (3) Given `KQ-M-v2` thay `v1` nhưng `CN-M` không có quyền kết quả, When mở đường dẫn kết quả, Then không trả nội dung/phiên bản cho người này, vẫn bảo toàn dấu vết cho vai trò được phép. Những tiêu chí này kiểm tra liên thông dữ liệu, không đánh giá chuyên môn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đăng nhập thành công và đã kiểm tra số liên hệ vẫn chưa đủ cho phép đặt thay?
2. Một người có quyền tạo lịch nhưng không có quyền hủy có thể dùng lịch vừa tạo để tự cấp quyền hủy không? Vì sao?
3. Quyền đặt thay đã hết hiệu lực có làm lịch hợp lệ đã tạo trước đó tự chuyển hủy không?
4. Vì sao phải lưu phiên bản quyền cũ nhưng không dùng phiên bản đó để cho phép mọi hành động sau này?
5. Khi gửi nhắc lịch thất bại nhưng ghi lịch thành công, trạng thái nào phải giữ và trạng thái nào cần xử lý riêng?
6. Khoản bảo hiểm dự tính khác khoản bảo hiểm đã chấp nhận và tiền bảo hiểm đã nhận ở điểm nào?
7. Vì sao người được xem lịch hành chính chưa được mặc nhiên biết một kết quả đã có bản điều chỉnh?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Đăng nhập xác thực tài khoản; kiểm tra kênh xác định khả năng sử dụng kênh theo cơ chế đã chọn. Cả hai không chứng minh người này có quyết định quyền phù hợp cho đúng người bệnh, hành động và phạm vi.
2. Không. Quyền tạo và quyền hủy là hai hành động riêng; liên kết “người tạo” phục vụ truy vết, không thay thế quyết định cho phép hủy hiện hành và điều kiện trạng thái lịch.
3. Không tự động. Hết quyền chặn hành động tương lai trong phạm vi đó; lịch và lịch sử vẫn được giữ để đầu mối có trách nhiệm rà soát vận hành, không suy một sự kiện quyền thành sự kiện hủy lịch.
4. Phiên bản cũ giải thích cơ sở của hành động quá khứ và hỗ trợ kiểm toán. Nếu dùng nó để cấp quyền tiếp, thu hồi hoặc thay đổi phạm vi hiện hành sẽ mất tác dụng.
5. Giữ trạng thái lịch đã được xác nhận, tách trạng thái gửi thất bại để xử lý liên hệ theo tuyến phù hợp. Tự tạo lại hoặc hủy lịch chỉ vì lỗi gửi có thể gây đặt trùng, mất chỗ và sai đối soát.
6. Dự tính là phương án chưa có xác nhận cuối cùng; đã chấp nhận là kết quả đối chiếu/duyệt trong phạm vi được nêu; đã nhận là sự kiện tiền có bằng chứng giao dịch. Không đổi trạng thái này sang trạng thái kia chỉ bằng phép cộng dự tính.
7. Tồn tại và phiên bản kết quả cũng là thông tin ngoài mục đích đặt lịch nếu chưa được cấp quyền. Chỉ quy trình phát hành/truy cập riêng mới xác định người được xem bản hiện hành hay lịch sử; quyền đọc lịch không mở rộng theo liên kết dữ liệu.

</details>

## Checklist nghiệm thu

- [ ] Từng lịch tham chiếu đúng người bệnh, cá nhân yêu cầu và tài khoản/nhân viên thao tác, không dùng một mã cho mọi vai trò.
- [ ] Phân biệt quan hệ tự khai, quyết định đã duyệt và tài liệu căn cứ; không dùng nhãn người thân hoặc mốc tuổi tự đặt để cấp quyền.
- [ ] Ma trận kiểm tra riêng tạo, đổi, hủy, xem lịch, nhận liên hệ và xem kết quả theo người bệnh, cơ sở và hiệu lực.
- [ ] Thiếu/mâu thuẫn căn cứ chuyển đúng đầu mối rà soát; phản hồi ngoài phạm vi không xác nhận thông tin hồ sơ hoặc lịch của bên khác.
- [ ] Hai người bệnh dùng chung kênh không bị gộp hoặc chặn nhầm; hai đại diện của một người bệnh vẫn được kiểm tra trùng theo người bệnh.
- [ ] Kiểm tra lại quyền và chỗ lúc chốt; gửi lại cùng mã/cùng nội dung không tạo lặp; đổi nội dung cùng mã bị từ chối.
- [ ] Thu hồi quyền tác động đến thao tác, quyền đọc, đường dẫn cũ và hàng đợi liên hệ theo phạm vi; không tự xóa lịch hoặc chọn người nhận mới.
- [ ] Phương án phí tách phần từng bên, trạng thái dự tính/chấp nhận và tiền thực nhận; không coi phần bảo hiểm dự tính là đã thu.
- [ ] Hủy dịch vụ, điều chỉnh khoản phí và hoàn tiền có trạng thái riêng; chỉ ghi hoàn thành sau bằng chứng đối soát đúng khoản và đúng bên nhận.
- [ ] Hồ sơ nghi trùng được rà soát và duyệt gộp trước khi dùng ánh xạ; giữ nguồn, lịch sử và rà soát từng quyền thay vì hợp nhất tất cả quyền.
- [ ] Kết quả điều chỉnh giữ quan hệ phiên bản, lý do, người sửa và thời điểm; người đặt/người nộp không tự có quyền xem.
- [ ] Dấu vết đủ tái dựng ai làm gì cho ai dựa vào phiên bản nào, nhưng không ghi mật khẩu, mã xác thực hay sao chép tài liệu căn cứ nhạy cảm vào nhật ký đặt lịch.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu chính thức HL7 FHIR R4, đã được mở đối chiếu để phân biệt đối tượng và ranh giới dữ liệu. Chúng **không tự cấp quyền đại diện**, không thay quy trình xét duyệt của cơ sở và không được dùng để suy mốc tuổi hay đồng ý điều trị. Tên trường/quy tắc quyền và toàn bộ ca mẫu trong bài là thiết kế giả lập, không phải yêu cầu bắt buộc của FHIR.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): Tra cứu dữ liệu định danh, nhân khẩu, hành chính của người nhận dịch vụ và `Patient.contact`. Thông tin liên hệ không thay thế hồ sơ người bệnh hoặc quyết định đặt thay.
2. [HL7 FHIR R4 — RelatedPerson](https://hl7.org/fhir/R4/relatedperson.html): Tra cứu người có liên hệ với người bệnh, phân biệt với thông tin liên hệ đơn thuần và người nhận dịch vụ. Bản ghi quan hệ không phải bằng chứng hệ thống đã cấp quyền.
3. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): Tra cứu đối tượng lên lịch, người tham gia và bước kiểm tra khả dụng. Chỗ hiện là trống không bảo đảm yêu cầu sẽ được xác nhận vì còn điều kiện quyền và nguồn lực.
4. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): Tra cứu tương tác trong quá trình cung cấp dịch vụ, khác lịch hẹn. Một `Encounter` có thể được chuẩn bị ở trạng thái dự kiến; chỉ sự tồn tại của nó không chứng minh người bệnh đã đến.
5. [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html): Tra cứu điểm tham chiếu tài chính và bên chịu trách nhiệm; tính toán phân bổ, số dư thuộc nghiệp vụ hệ thống thanh toán. Không suy quyền truy cập hồ sơ hoặc đặt thay từ tài khoản tài chính.
6. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu mô hình sự kiện giám sát an toàn, gồm quyết định truy cập. BA vẫn phải mô tả sự kiện, trường dữ liệu, đối tượng được đọc và cách liên kết dấu vết cho từng luồng.

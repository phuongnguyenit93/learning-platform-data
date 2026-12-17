# Ghi nhận dịch vụ bổ sung vào lượt khám đang mở

> **Trọng tâm bài học:** ghi nhận đúng một dòng dịch vụ từ yêu cầu có thẩm quyền vào đúng lượt còn nhận bổ sung, rồi truy vết riêng việc chuyển tiếp, thực hiện, kết quả và tiền của từng bên. **Nguyên tắc cốt lõi:** lượt đang mở không thay thế căn cứ yêu cầu; gửi lại, đổi phiên bản hoặc sửa kết quả không tự tạo quyền thêm dịch vụ hay thu tiền lần nữa.

## Mục tiêu học tập

Sau khi học, người học có thể:

- Xác định tối thiểu những dữ kiện còn thiếu trong một yêu cầu “thêm dịch vụ” trước khi cho phép ghi nhận.
- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, yêu cầu dịch vụ, thực hiện dịch vụ, kết quả và dòng phí.
- Viết điều kiện thêm dịch vụ khi lượt còn mở, kể cả trường hợp hai người thao tác đồng thời.
- Thiết kế kiểm soát chống ghi trùng mà không chặn nhầm hai yêu cầu độc lập hợp lệ.
- Truy ngược từ khoản thu hoặc kết quả về đúng dòng dịch vụ và phiên bản yêu cầu; mô tả hủy sau thu tiền mà không xóa lịch sử.

## 1. Phạm vi: bổ sung có căn cứ, không tự đề xuất dịch vụ

Trong vận hành cơ sở y tế, sau khi một lượt khám đã được tiếp nhận, hệ thống có thể nhận thêm yêu cầu dịch vụ từ người có thẩm quyền. Công việc của BA là xác định cách **ghi nhận đúng yêu cầu đã được xác thực vào đúng lượt đang mở**, chuyển tiếp cho đúng bộ phận và giữ liên kết đến chi phí, chứng từ, kết quả cùng lịch sử thay đổi.

Bài học không quyết định người bệnh cần dịch vụ gì, không hướng dẫn chỉ định, chẩn đoán, điều trị hay bán thêm dịch vụ. Tính phù hợp chuyên môn của yêu cầu là đầu vào do quy trình chuyên môn có thẩm quyền cung cấp. Hệ thống vẫn phải kiểm tra căn cứ, quyền và tính toàn vẹn của đầu vào đó; câu “đã được duyệt” không tự nó là bằng chứng đủ để ghi sổ.

Tất cả mã, nhân vật, thời điểm, giá và cách chia tiền trong bài đều là **giả lập để thiết kế và kiểm thử nghiệp vụ**. Chúng không mô tả mức giá, mức hưởng bảo hiểm hoặc quy định pháp lý của cơ sở thực tế. Kiến thức BA nền tảng đã có ở module BUSINESS_ANALYSIS; bài này tập trung vào ranh giới và liên kết nghiệp vụ y tế.

## 2. Phân biệt những đối tượng thường bị nhập làm một

| Đối tượng | Trả lời câu hỏi | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Đây là người nào, mã định danh nào đang có hiệu lực? | Cùng người bệnh không có nghĩa cùng lượt khám |
| Lịch hẹn | Đã giữ thời gian, nguồn lực nào? | Có lịch không chứng minh lượt đã mở hay yêu cầu được duyệt |
| Lượt khám | Tương tác nghiệp vụ đang thuộc đợt tiếp nhận nào? | Lượt đang mở không cho phép mọi người thêm mọi dịch vụ |
| Yêu cầu/chỉ định dịch vụ | Ai yêu cầu việc gì, cho ai, trong ngữ cảnh nào, ở phiên bản nào? | Có yêu cầu không có nghĩa đã thực hiện hoặc đã thu tiền |
| Dòng dịch vụ trong lượt | Yêu cầu nào đã được ghi nhận để theo dõi tại lượt này? | Không phải bản sao thay thế toàn bộ yêu cầu nguồn |
| Nhiệm vụ thực hiện | Đơn vị nào đã nhận, đang chờ hay đã hoàn thành? | Gửi thành công thông điệp chưa có nghĩa đơn vị đã nhận việc |
| Kết quả | Sản phẩm nào được phát hành cho lần thực hiện nào? | Đã có kết quả không cho phép sửa/xóa yêu cầu gốc |
| Dòng phí, hóa đơn, thanh toán | Giá trị phải tính, phải thu, đã thu và điều chỉnh là bao nhiêu? | Dòng phí không phải biên nhận; phân bổ bảo hiểm không phải tiền đã về |

HL7 FHIR phân biệt Appointment với Encounter; quy tắc một cơ sở bắt đầu và gom nhóm Encounter có thể khác cơ sở khác. Vì vậy BA phải chốt định nghĩa “lượt đang mở” cho hệ thống cụ thể, không lấy tên màn hình hoặc trạng thái lịch hẹn thay thế điều kiện nghiệp vụ. [Tham khảo: HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html).

Trong bài, “dòng dịch vụ trong lượt” là đối tượng thiết kế nội bộ để quản lý liên kết và tiến trình, không phải tên một resource FHIR bắt buộc. Một yêu cầu nguồn có nhiều dòng có thể sinh nhiều dòng dịch vụ, nhưng mỗi dòng phải biết mình bắt nguồn từ dòng nào. Nếu hệ thống sử dụng trực tiếp yêu cầu dịch vụ làm dòng theo dõi, vẫn cần giữ nguyên các ranh giới với thực hiện, kết quả và tài chính.

## 3. Giải nghĩa đầu vào mờ “yêu cầu đã được duyệt”

Một tin nhắn “bổ sung DV-BS-A cho người bệnh An” còn thiếu căn cứ. Có thể có nhiều người cùng tên, nhiều lượt trong ngày, mã dịch vụ đã đổi, hoặc phê duyệt chỉ áp dụng một phần số lượng. Nhân viên ghi nhận không được tự điền những chỗ thiếu bằng suy luận chuyên môn.

### 3.1. Bộ dữ liệu tối thiểu của yêu cầu nguồn

| Nhóm | Dữ kiện cần làm rõ | Kiểm soát trước khi nhận |
|---|---|---|
| Định danh | Cơ sở, mã người bệnh, mã lượt, dòng yêu cầu nguồn | Người bệnh của yêu cầu phải khớp người bệnh của lượt; không chỉ so tên |
| Nguồn | Hệ thống phát, mã yêu cầu, số dòng, phiên bản | Truy cập được nguồn hoặc bằng chứng hợp lệ theo quy trình cơ sở |
| Nội dung | Mã dịch vụ, phiên bản danh mục, số lượng, đơn vị | Dịch vụ có hiệu lực cho ngữ cảnh được phép; không tự đổi sang mã gần giống |
| Thẩm quyền | Người yêu cầu, vai trò, người duyệt nếu quy trình tách duyệt | Vai trò và phạm vi cho phép phải hợp lệ tại thời điểm quyết định |
| Hiệu lực | Trạng thái, thời điểm lập/duyệt, thời hạn nếu có | Không nhận yêu cầu đã rút, thay thế hoặc hết hiệu lực |
| Ngữ cảnh thực hiện | Đơn vị nhận, khung thời gian hoặc ràng buộc đã được nguồn xác định | Không tự diễn giải mức ưu tiên hay điều kiện chuyên môn |
| Tài chính | Căn cứ bảng giá, đối tượng chi trả, tình trạng xác minh | Không suy ra bảo hiểm trả chỉ từ một ô “có bảo hiểm” |
| Chấp thuận cần thiết | Loại xác nhận, chủ thể xác nhận, phạm vi, bằng chứng | Phân biệt đồng ý chuyên môn, ghi nhận tiếp nhận và xác nhận chi phí |

Nếu thông tin chưa đủ, tạo **hồ sơ tiếp nhận chờ làm rõ** có mã theo dõi, lý do và người phụ trách, nhưng chưa tạo dòng dịch vụ đủ điều kiện chuyển thực hiện hoặc ghi thu. Không âm thầm tạo một dòng hoạt động với ghi chú “bổ sung sau”. Thời hạn xử lý và tuyến liên hệ do cơ sở quy định; BA không tự đặt ngoại lệ chuyên môn.

### 3.2. Bốn loại “được phép” không thay thế nhau

1. **Yêu cầu có thẩm quyền:** nguồn được phép yêu cầu đúng dịch vụ trong ngữ cảnh đó.
2. **Người nhập có quyền ghi nhận:** nhân viên được thao tác tại cơ sở, đơn vị và lượt cụ thể.
3. **Các chấp thuận cần thiết có hiệu lực:** được quản lý theo đúng loại, mục đích và phạm vi của quy trình thực tế.
4. **Căn cứ tài chính đã xác minh:** giá, bên chịu tiền và các phê duyệt chi phí cần thiết được xác lập.

Một người có quyền thu tiền không vì thế được sửa nội dung yêu cầu chuyên môn. Một yêu cầu đã duyệt không tự giải quyết quyền truy cập hồ sơ, quyền lợi bảo hiểm hoặc đồng ý thanh toán của người bệnh. Cũng không được mặc định rằng thiếu tiền thu trước đồng nghĩa mọi quy trình thực hiện đều phải dừng: các điều kiện chặn/chờ tài chính phải được cơ sở phê duyệt riêng theo phạm vi dịch vụ; bài học không thiết kế ngoại lệ xử trí chuyên môn.

## 4. Thế nào là “lượt đang mở” tại thời điểm ghi?

Không kiểm tra duy nhất `encounter.status = OPEN` trên màn hình. Cần một quyết định phía hệ thống khi ghi dữ liệu, dựa trên trạng thái mới nhất và phiên bản đã đọc.

Bảng dưới là **quy ước giả lập của bài**, không phải bộ mã trạng thái FHIR hoặc quy tắc dùng chung cho mọi cơ sở.

| Trạng thái lượt nội bộ | Xử lý yêu cầu bổ sung |
|---|---|
| CHUA_TIEP_NHAN | Chưa được ghi vào lượt hoạt động; chuyển quy trình tiếp nhận, không tự mở lượt |
| DANG_MO | Có thể ghi nếu mọi điều kiện còn lại đạt |
| DANG_CHOT | Tạm chặn ghi mới; yêu cầu người có quyền xử lý quy trình chốt hoặc trả lại lượt theo chính sách |
| DA_DONG | Không thêm thông thường; đi tuyến điều chỉnh sau đóng hoặc tạo lượt khác theo quyết định có thẩm quyền |
| DA_HUY | Từ chối ghi bổ sung vào lượt này; giữ mã yêu cầu và lý do xử lý |

Các bất biến quan trọng:

- Không tự mở lại lượt đã đóng vì một nhân viên nhấn “thêm dịch vụ”.
- Không tự tạo lượt mới khi lượt cũ không phù hợp; việc chọn một lượt mới là quyết định nghiệp vụ riêng có chủ thể và căn cứ.
- Không chuyển dịch vụ sang một lượt khác của cùng người bệnh để vượt điều kiện chặn.
- Kiểm tra cả cơ sở, người bệnh, phạm vi đơn vị và giới hạn dịch vụ của lượt, không chỉ ngày mở.
- Nếu trạng thái thay đổi giữa lúc xem và lúc lưu, phải đánh giá lại. Không “lưu theo trạng thái cũ”.
- Sau khi thêm thành công, không để quy trình đóng lượt bỏ qua dịch vụ đang chờ mà chưa có quyết định xử lý. Đơn vị phải chốt rõ trường hợp nào cản đóng, trường hợp nào được chuyển tiếp có kiểm soát.

Một dịch vụ được thực hiện vào ngày khác có được tiếp tục cùng lượt không là câu hỏi về ranh giới lượt của cơ sở. BA ghi lại quyết định và nguồn quy tắc; không dùng “cùng ngày” hay “khác ngày” làm quy tắc tuyệt đối.

## 5. Phân quyền và phân tách trách nhiệm

Ma trận sau là phương án vận hành giả lập để khảo sát và kiểm thử. Cơ sở phải xác nhận vai trò thực tế; không hiểu đây là quy định hành nghề.

| Vai trò | Được làm trong phạm vi được cấp | Không được mặc định có quyền |
|---|---|---|
| Chủ thể yêu cầu có thẩm quyền | Lập/duyệt, rút hoặc thay thế yêu cầu theo quy trình nguồn | Thay đổi sổ thu hoặc xóa dấu vết |
| Nhân viên ghi nhận dịch vụ | Đối chiếu định danh, liên kết nguồn đã xác thực, ghi vào lượt đủ điều kiện | Tự chọn dịch vụ khác, tăng số lượng, ký thay người duyệt |
| Điều phối đơn vị thực hiện | Nhận việc, xếp lịch/nguồn lực theo yêu cầu đã được chấp nhận | Tự tăng phí hay sửa bên chi trả |
| Nhân viên tài chính | Xác minh giá và phân bổ, lập chứng từ, đối chiếu thu | Sửa yêu cầu nguồn để hợp thức hóa khoản tiền |
| Người duyệt điều chỉnh/hoàn tiền | Duyệt đúng hạn mức và loại điều chỉnh được giao | Xóa hóa đơn đã phát hành hoặc bỏ kiểm tra hoàn trùng |
| Kiểm soát/kiểm toán | Xem chứng cứ và báo cáo theo phạm vi được cấp | Mặc nhiên xem toàn bộ nội dung hồ sơ của mọi người bệnh |
| Tài khoản tích hợp | Gửi/nhận đúng loại giao dịch trong phạm vi cho phép | Nhận quyền người duyệt chỉ vì là tài khoản hệ thống |

Quyền phải kiểm tra phía máy chủ khi xem, ghi, chuyển, hủy và điều chỉnh; ẩn nút trên giao diện không đủ. Quyền có thể phụ thuộc đồng thời vào vai trò, cơ sở, quan hệ công việc với lượt, mục đích và trạng thái bản ghi.

Màn hình điều phối chỉ cần mã dịch vụ, thông tin định danh đủ đối chiếu, khung thời gian và nội dung cần cho việc được giao; không mặc định sao chép toàn bộ hồ sơ. Tài chính chỉ đọc dữ kiện cần xác minh chi phí. Nhật ký cũng là dữ liệu cần bảo vệ, không phải nơi sao chép mọi thông tin nhạy cảm. Nếu có cơ chế truy cập đặc biệt, phải theo quy trình riêng của cơ sở và được ghi nhận; cơ chế đó không tự cấp quyền lập yêu cầu dịch vụ.

## 6. Luồng nghiệp vụ chuẩn

### 6.1. Điều kiện đầu và kết quả đầu ra

**Điều kiện đầu:** có yêu cầu nguồn đủ căn cứ; đã xác minh người bệnh; xác định lượt đích; có người/tài khoản ghi nhận đúng quyền. Các điều kiện tài chính hoặc chấp thuận nào phải hoàn tất trước chuyển thực hiện phải được cấu hình theo quy tắc đã phê duyệt, không chôn trong thao tác cá nhân.

**Kết quả khi ghi nhận thành công:** đúng một dòng dịch vụ hợp lệ cho một dòng yêu cầu nguồn; liên kết đúng lượt và phiên bản nguồn; tiến trình thực hiện/tài chính được thể hiện riêng; có lịch sử thao tác và trạng thái chuyển tiếp có thể truy vết. “Thành công ghi nhận” không đồng nghĩa “đã thu tiền” hay “đã thực hiện”.

### 6.2. Các bước chính

1. Nhận yêu cầu nguồn, cấp mã theo dõi cho lần tiếp nhận và xác định khóa chống lặp.
2. Kiểm tra quyền, cơ sở và định danh người bệnh. Nếu đang có tranh chấp định danh hoặc gộp hồ sơ chưa được duyệt, chuyển tuyến xác minh; không tự gộp.
3. Đọc lại trạng thái, phiên bản lượt và điều kiện nhận dịch vụ. Xác định lượt đang mở đúng phạm vi.
4. Kiểm tra phiên bản yêu cầu, thẩm quyền, mã dịch vụ, số lượng và tình trạng nguồn. Giữ nguyên nội dung chuyên môn đã được nguồn xác lập.
5. Đối chiếu dòng đã tồn tại. Phân biệt gửi lại cùng yêu cầu với một yêu cầu độc lập mới.
6. Xác định giá/phân bổ hoặc ghi trạng thái chờ xác minh. Hiển thị rõ ước tính, đang chờ và đã xác nhận.
7. Ghi nhận dòng dịch vụ, nguồn, trạng thái ban đầu và sự kiện thay đổi theo một cơ chế nhất quán. Nếu có lỗi chưa hoàn tất, không báo thành công một phần như đã xong toàn bộ.
8. Chuyển đơn vị thực hiện bằng thông điệp có mã riêng. Theo dõi đã gửi, đã nhận, bị từ chối hoặc cần xử lý, không dùng một ô “đã chuyển” cho tất cả.
9. Điều phối lịch, kiểm tra xung đột nếu dịch vụ cần nguồn lực. Đã thêm dòng không đồng nghĩa đã giữ được lịch.
10. Thực hiện, kết quả, tính phí, thu và đối chiếu tiếp tục qua các quy trình riêng có liên kết. Mọi thay đổi sau đó phải tham chiếu dòng dịch vụ ban đầu.

```mermaid
flowchart TD
    A["Nhận yêu cầu bổ sung"] --> B{"Đủ căn cứ và đúng quyền?"}
    B -- Không --> C["Chờ làm rõ hoặc từ chối có lý do"]
    B -- Có --> D{"Đúng người bệnh và lượt còn nhận dịch vụ?"}
    D -- Không --> E["Chặn ghi; chuyển tuyến xử lý lượt hoặc định danh"]
    D -- Có --> F{"Cùng dòng nguồn đã ghi?"}
    F -- "Có, nội dung khớp" --> G["Trả dòng hiện có; không tạo phí mới"]
    F -- "Có, nội dung khác" --> H["Báo xung đột; xử lý phiên bản"]
    F -- "Chưa có" --> I["Ghi dòng và dấu vết nhất quán"]
    I --> J["Chờ xác minh tài chính nếu cần"]
    J --> K{"Đủ điều kiện chuyển thực hiện theo quy tắc?"}
    K -- Chưa --> L["Giữ chờ có chủ thể xử lý"]
    K -- Đủ --> M["Gửi đơn vị và chờ xác nhận nhận việc"]
    M --> N["Điều phối lịch và theo dõi thực hiện"]
```

Hệ thống có thể không cần chờ xác minh tài chính cho mọi loại dịch vụ. Nút quyết định trong sơ đồ biểu diễn **quy tắc đã được cơ sở xác nhận**, không yêu cầu nhân viên tự đánh giá việc trì hoãn chuyên môn.

## 7. Mô hình dữ liệu đủ để truy vết

Một mô hình tối thiểu có thể dùng các nhóm trường sau. Đây là trường nội bộ minh họa, không phải payload FHIR tiêu chuẩn.

| Nhóm | Trường minh họa | Ý nghĩa vận hành |
|---|---|---|
| Định danh dòng | `service_line_id`, `facility_id` | Không tái dùng mã dòng đã hủy cho yêu cầu mới |
| Liên kết | `patient_id_at_entry`, `encounter_id`, `encounter_version_at_accept` | Biết đối tượng được đối chiếu khi ghi |
| Nguồn | `source_system`, `source_request_id`, `source_line_id`, `source_version`, `source_reference` | Xác định dòng gốc và bằng chứng phiên bản |
| Trách nhiệm | `requester_ref`, `approver_ref`, `entered_by`, `entered_at`, `approved_at` | Người yêu cầu, duyệt và nhập không bị ghi đè thành một người |
| Nội dung | `service_code`, `catalog_version`, `quantity`, `unit` | Giữ ý nghĩa đã chấp nhận dù danh mục đổi sau đó |
| Tiến trình | `recording_status`, `execution_status`, `dispatch_status` | Tách ghi nhận, thực hiện và chuyển tin |
| Tài chính | `price_basis_ref`, `allocation_version`, `financial_status`, `charge_ref` | Liên kết căn cứ tính và phân bổ, không thay sổ thanh toán |
| Chống lặp | `source_line_key`, `idempotency_key`, `request_fingerprint` | Phân biệt lặp truyền, lặp nghiệp vụ và xung đột nội dung |
| Thay đổi | `record_version`, `replacement_of`, `change_reason`, `correlation_id` | Xâu chuỗi các phiên bản, sự kiện và bản thay thế |

Nên tách liên kết đến hóa đơn, khoản thu, hoàn tiền và kết quả thành quan hệ có mã/phiên bản, thay vì nhồi toàn bộ vào một trường ghi chú. Một dòng dịch vụ có thể có nhiều lần thực hiện hoặc kết quả theo mô hình nghiệp vụ đã xác định; số lượng quan hệ phải được khảo sát, không mặc định luôn một-một.

Nếu hồ sơ người bệnh sau này được gộp với hồ sơ khác qua quy trình có duyệt, cần giữ mã gốc và ánh xạ định danh hiện hành. Không sửa mất lịch sử liên kết ban đầu; không nhân bản dòng dịch vụ sang hồ sơ đích để “chuyển cho đủ”.

## 8. Chống trùng và xử lý đồng thời

### 8.1. Ba tình huống khác nhau

| Tình huống | Cách nhận diện | Kết quả mong đợi |
|---|---|---|
| Gửi lại do mất phản hồi | Cùng khóa thao tác và cùng nội dung | Trả cùng kết quả ghi nhận cho người có quyền, không tạo dòng/thu mới |
| Hai nơi cùng nhập một yêu cầu nguồn | Khác khóa thao tác nhưng cùng cơ sở, hệ thống nguồn, yêu cầu và dòng nguồn | Chỉ một dòng được chấp nhận; nơi còn lại nhận tham chiếu dòng đó |
| Hai yêu cầu độc lập cùng mã dịch vụ | Khác mã dòng nguồn hợp lệ | Không tự coi là bản sao; nếu có dấu hiệu trùng nghiệp vụ thì cảnh báo để người có thẩm quyền xác nhận |

Khóa nghiệp vụ giả lập: `(facility_id, source_system, source_request_id, source_line_id)`. Phiên bản nguồn được lưu để phát hiện thay đổi, **không** đưa vào khóa theo cách làm mỗi lần nguồn đổi phiên bản đều sinh một dòng mới. Khi nguồn đổi nội dung, đi quy trình sửa/thay thế có kiểm soát.

Khóa thao tác phải gắn với phạm vi phù hợp và nội dung đã chuẩn hóa. Cùng khóa nhưng khác số lượng, người bệnh, lượt hoặc mã dịch vụ phải trả lỗi xung đột, không lặng lẽ trả “thành công”. Trước khi trả một kết quả cũ cũng phải kiểm tra quyền hiện tại; không để khóa chống lặp thành đường đọc dữ liệu trái phép.

### 8.2. Hai nhân viên cùng thao tác

Nhân viên A và B đều nhìn thấy lượt phiên bản 7 đang mở. A thêm yêu cầu R-21, B đồng thời đóng lượt. Hệ thống phải quy định thứ tự quyết định nhất quán:

- Nếu thao tác đóng được chấp nhận trước, thao tác thêm phải kiểm tra lại và bị chặn theo trạng thái mới.
- Nếu thao tác thêm được chấp nhận trước, việc đóng phải đánh giá dịch vụ vừa phát sinh theo quy tắc đóng lượt.
- Không được chỉ kiểm tra ở trình duyệt rồi ghi riêng rẽ, để tạo dòng sau khi lượt đã đóng mà không qua tuyến điều chỉnh.

Đây là yêu cầu nghiệp vụ về tính nhất quán; đội kỹ thuật lựa chọn giao dịch, khóa hoặc cơ chế tương đương. Khóa phiên bản của **chỉ dòng dịch vụ mới** không tự bảo vệ trạng thái của lượt. Cần bảo vệ cả điều kiện trên lượt và việc tạo dòng trong cùng ranh giới nhất quán đã thiết kế.

FHIR REST mô tả cập nhật có kiểm tra phiên bản bằng `ETag`/`If-Match` và conditional create bằng `If-None-Exist` khi hệ thống hỗ trợ. Chúng là công cụ tham khảo cho triển khai liên thông, không thay định nghĩa khóa nghiệp vụ hoặc tự bảo đảm nhất quán xuyên hệ thống. [HL7 FHIR R4 RESTful API](https://hl7.org/fhir/R4/http.html#ccreate).

### 8.3. Lưu thành công nhưng gửi đơn vị bị lỗi

Không nhập lại dịch vụ để “gửi lần nữa”. Giữ dòng đã tạo với `dispatch_status = CHO_GUI_LAI`, dùng mã thông điệp ổn định và cơ chế gửi lại có đối chiếu. Bên nhận cũng phải chống nhận trùng. Khi quá hạn, đưa vào hàng đợi xử lý có người phụ trách; số lần thử gửi không phải số lần thực hiện và không phải số dòng phí.

## 9. Không gộp mọi trạng thái vào một ô “hoàn thành”

Ví dụ tại một thời điểm:

```text
Dòng dịch vụ DVLINE-091:
  Ghi nhận: HOP_LE
  Chuyển tiếp: DA_NHAN_BOI_DON_VI
  Thực hiện: CHO_XEP_LICH
  Tài chính: PHAN_BO_DA_XAC_NHAN, CHUA_THU
  Kết quả: CHUA_CO
```

Một dòng có thể hợp lệ nhưng chưa được xếp lịch, đã thực hiện nhưng chưa thu, hoặc đã hủy thực hiện nhưng đang chờ hoàn. Vì thế trạng thái hiện hành phải trả lời từng câu hỏi cụ thể.

Quy tắc chuyển trạng thái phải ghi người có quyền, điều kiện, tác động tài chính và bằng chứng. Chẳng hạn, `DA_NHAN_BOI_DON_VI` không được đổi thành `DA_THUC_HIEN` chỉ do hệ thống hết thời gian chờ. Không chuyển `CHO_HOAN` thành `DA_HOAN` chỉ vì phiếu đề nghị hoàn đã được duyệt.

## 10. Giá, bên chịu tiền và dòng tiền phải tách biệt

Khi thêm dịch vụ, cần chốt cách xác định giá theo phiên bản danh mục/bảng giá, thời điểm áp dụng và căn cứ được phép. Nếu chưa đủ điều kiện xác định thì ghi “chờ xác minh” hoặc “ước tính”, không ghi bằng 0 như đã miễn phí.

Mỗi lần phân bổ cần giữ:

- Tổng giá trị của dòng và đơn vị tiền tệ.
- Phần người bệnh chịu, bảo hiểm chịu và bên khác chịu nếu có.
- Trạng thái của từng phần: ước tính, chờ xác nhận, đã xác nhận nội bộ hoặc theo chứng cứ bên chi trả.
- Nguồn quy tắc, mã bằng chứng, thời điểm và người xác minh.
- Liên kết từ phần phải thu tới hóa đơn/đề nghị thanh toán, khoản thực nhận và điều chỉnh.

Không tự chuyển phần bảo hiểm đang chờ sang người bệnh khi chưa có căn cứ và các xác nhận cần thiết. Nếu bên chi trả từ chối sau đó, cần một phiên bản phân bổ/điều chỉnh có lý do, chủ thể và quy trình trao đổi phù hợp; không ghi đè bản cũ.

Trong mô hình đơn giản không có thuế/chiết khấu của bài:

```text
Giá trị thuần = Người bệnh chịu + Bảo hiểm chịu + Bên khác chịu
Tiền thực nhận thuần của một bên = Tổng khoản đã nhận - Tổng khoản đã hoàn
Công nợ còn lại = Phần phải thu thuần - Tiền thực nhận thuần đã phân bổ
```

Nếu thực nhận vượt phải thu, phải thể hiện số dư có/thu thừa theo quy trình, không ép công nợ về 0 rồi bỏ mất phần thừa. Khi có thuế, chiết khấu, gói hoặc nhiều loại tiền, BA cần bổ sung quy tắc tương ứng; không dùng công thức giản lược này thay mô hình kế toán thực tế.

ChargeItem trong FHIR là dữ liệu hành chính làm cơ sở cho tính phí, không phải một giao dịch tiền thực tế. Việc một dòng dịch vụ có dữ liệu tính phí chưa chứng minh đã lập hóa đơn, đã thu hoặc đã được bảo hiểm thanh toán. [HL7 FHIR R4 ChargeItem](https://hl7.org/fhir/R4/chargeitem.html).

## 11. Sản phẩm mẫu: bổ sung, chống lặp và hủy sau thu

### 11.1. Dữ kiện đầu vào

Cơ sở giả lập CS-MO có hồ sơ NB-042 và lượt LK-2601 đang `DANG_MO`, phiên bản 7. Lịch hẹn LH-088 chỉ là nguồn lịch ban đầu. Không có dữ liệu người bệnh thật.

- Dòng cơ bản D0 đã được ghi nhận trước đó: 500.000 VND, người bệnh chịu 200.000, bảo hiểm chịu 300.000.
- Nguồn yêu cầu YC-081 phiên bản 1 có hai dòng đã được chủ thể có thẩm quyền xác thực cho đúng NB-042/LK-2601: dòng 01 là DV-BS-A, số lượng 1; dòng 02 là DV-BS-B, số lượng 1.
- Người nhập là NV-TN-03 có quyền ghi nhận tại CS-MO, không có quyền đổi mã/số lượng nguồn hoặc duyệt hoàn.
- Giá giả lập đã xác minh: DV-BS-A là 300.000 VND, phân bổ người bệnh 120.000 và bảo hiểm 180.000; DV-BS-B là 200.000 VND, người bệnh chịu toàn bộ.
- Phân bổ trên là dữ kiện bài tập đã được quy trình tài chính giả lập xác nhận, không phải quy tắc tỷ lệ bảo hiểm. Chưa có tiền bảo hiểm về.
- Các xác nhận chi phí cần thiết trong ca đã có bằng chứng. DV-BS-B chưa được thực hiện khi phát sinh yêu cầu hủy hợp lệ.

### 11.2. Diễn biến và điểm kiểm soát

| Bước | Diễn biến | Điểm thiết kế và bằng chứng cần có |
|---|---|---|
| 1 | NV-TN-03 mở LK-2601 | Kiểm tra mã NB-042, cơ sở, quyền và phiên bản lượt mới nhất |
| 2 | Ghi YC-081/01 và YC-081/02 | Tạo D1, D2 với hai khóa dòng nguồn khác nhau; giữ phiên bản 1, người yêu cầu/duyệt và người nhập |
| 3 | Trình duyệt mất phản hồi, gửi lại YC-081/01 | Trả D1 đã có; không tạo D3, không tăng phí |
| 4 | Đơn vị thực hiện nhận D1 | Có xác nhận nhận việc; nếu cần lịch thì kiểm tra nguồn lực riêng, không đổi lịch hẹn ban đầu một cách ngầm định |
| 5 | Tài chính phát hành chứng từ giả lập HD-01 | Tổng 1.000.000; người bệnh chịu 520.000; bảo hiểm chịu 480.000 |
| 6 | Người bệnh thanh toán 520.000 | Ghi PT-01 và phân bổ 200.000 cho D0, 120.000 cho D1, 200.000 cho D2; bảo hiểm thực nhận vẫn 0 |
| 7 | Có yêu cầu hủy hợp lệ D2 trước thực hiện | Xác minh quyền, trạng thái đơn vị và căn cứ hủy; khóa việc nhận thực hiện tiếp theo theo quy trình |
| 8 | Duyệt điều chỉnh và hoàn D2 | Giữ HD-01, tạo DC-01 giảm 200.000 và đề nghị hoàn tham chiếu D2/PT-01; không xóa D2 |
| 9 | Hoàn thành hoàn 200.000 | Ghi chứng từ HT-01 và bằng chứng tiền đã hoàn; chỉ lúc đó mới là `DA_HOAN` |

Nếu bước 7 đơn vị thông báo đã thực hiện hoặc có tranh chấp trạng thái, không áp dụng tự động nhánh “hủy trước thực hiện”. Dừng nhánh hoàn này và chuyển xử lý điều chỉnh theo chính sách có thẩm quyền, giữ các chứng cứ hiện có.

### 11.3. Đối chiếu tài chính

| Dòng | Giá trị gốc | NB chịu gốc | BH chịu gốc | Điều chỉnh giảm | Giá trị thuần sau hủy |
|---|---:|---:|---:|---:|---:|
| D0 | 500.000 | 200.000 | 300.000 | 0 | 500.000 |
| D1 | 300.000 | 120.000 | 180.000 | 0 | 300.000 |
| D2 | 200.000 | 200.000 | 0 | 200.000 | 0 |
| Tổng | 1.000.000 | 520.000 | 480.000 | 200.000 | 800.000 |

Sau khi HT-01 được xác nhận hoàn xong:

- Người bệnh phải chịu thuần: 520.000 − 200.000 = **320.000 VND**.
- Tiền người bệnh thực nộp thuần: 520.000 − 200.000 = **320.000 VND**; công nợ người bệnh bằng 0.
- Bảo hiểm chịu thuần theo dữ kiện giả lập: **480.000 VND**; tiền bảo hiểm thực nhận 0; công nợ bảo hiểm **480.000 VND**.
- Tổng giá trị thuần: **800.000 VND** = tiền thực nhận thuần 320.000 + công nợ 480.000.

Ở thời điểm đã duyệt nhưng **chưa hoàn**, khoản thực nhận vẫn là 520.000; cần thể hiện 200.000 đang phải hoàn, không báo tiền thực nhận thuần đã còn 320.000. Hai báo cáo ở hai thời điểm khác nhau phải có cùng chuỗi chứng từ để giải thích chênh lệch.

### 11.4. Tiêu chí chấp nhận cốt lõi của ca

- Có đúng D0, D1, D2; lần gửi lại không tạo dòng dịch vụ hay dòng phí mới.
- D1 và D2 truy được YC-081, đúng dòng nguồn và phiên bản 1, đúng người nhập, người yêu cầu/duyệt.
- D2 sau hủy vẫn hiện trong lịch sử với trạng thái và lý do; không còn ở hàng đợi được phép thực hiện.
- HD-01, DC-01, PT-01, HT-01 liên kết được tới dòng tương ứng; gửi lại lệnh hoàn đã hoàn tất không làm hoàn thêm 200.000.
- Tổng sau hủy là 800.000, không phải 1.000.000; phần bảo hiểm chưa thực nhận không được cộng vào tiền mặt.
- Người chỉ được điều phối không xem chứng từ ngoài phạm vi; người thu không tự sửa nguồn hoặc tự duyệt hoàn nếu không được cấp quyền.

### 11.5. Vì sao chọn thiết kế này và cách nghiệm thu

Ba quyết định thiết kế gắn trực tiếp với đầu ra của ca:

1. **Định danh theo dòng nguồn, không theo mã dịch vụ:** YC-081/01 và YC-081/02 có khóa riêng nên ghi được hai yêu cầu hợp lệ; lần gửi lại /01 chỉ trả D1. Lưu phiên bản để phát hiện sửa đổi, không biến mỗi phiên bản thành dòng tính tiền mới.
2. **Chứng từ điều chỉnh và hoàn là hai bằng chứng khác nhau:** DC-01 giảm nghĩa vụ, còn HT-01 xác nhận tiền đã trả ra. Nhờ giữ cả PT-01 và phân bổ theo D0/D1/D2, hệ thống biết phải hoàn đúng 200.000 từ phần người bệnh đã nộp cho D2, không hoàn cả phần bảo hiểm đang là công nợ.
3. **Liên kết nhưng không đồng nhất tiến trình:** xác nhận nhận D1, trạng thái hủy D2 và trạng thái tài chính tồn tại riêng. Điều này ngăn việc thu tiền bị diễn giải thành đã thực hiện, hoặc hủy thực hiện bị diễn giải thành tiền đã hoàn.

Bảng nghiệm thu sau đây cùng chuỗi chứng từ và bảng đối chiếu ở trên là sản phẩm nghiệp vụ đầu-cuối của ca, không phải hướng dẫn quyết định chuyên môn:

| Mã | Given — Dữ kiện trước | When — Sự kiện | Then — Kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | YC-081/01 đã tạo D1; người gửi có quyền hiện tại | Gửi lại đúng nội dung /01 | Trả mã D1; số dòng và giá trị phí không tăng |
| AC-02 | D2 chưa thực hiện; hủy, giảm và hoàn đã được duyệt đúng quyền | DC-01 được ghi nhưng chưa có bằng chứng HT-01 hoàn xong | D2 giữ lịch sử hủy; phải chịu thuần NB 320.000/BH 480.000; thực nhận NB vẫn 520.000, phải hoàn 200.000 |
| AC-03 | D2 có PT-01 phân bổ 200.000; lệnh hoàn có mã đối chiếu duy nhất | HT-01 hoàn xong rồi nhận lại cùng lệnh | Chỉ hoàn một lần 200.000 cho nguồn tiền NB; thực nhận thuần 320.000, công nợ BH 480.000 |
| AC-04 | Trạng thái D2 tại đơn vị chưa rõ hoặc đã thực hiện | Có yêu cầu áp dụng nhánh hủy trước thực hiện | Không tự duyệt/chi hoàn theo nhánh này; tạo việc xác minh/điều chỉnh có người phụ trách và giữ chứng cứ |

## 12. Các nhánh ngoại lệ phải được mô tả riêng

| Nhánh | Xử lý mong đợi | Điều phải giữ lại |
|---|---|---|
| Có hai lượt mở của cùng người bệnh | Yêu cầu người có quyền xác định lượt đích từ căn cứ nguồn; không chọn lượt mới nhất theo phỏng đoán | Mã hai lượt, quyết định và người quyết định |
| Yêu cầu ghi NB-043 nhưng lượt là NB-042 | Chặn ghi, chuyển xác minh; không sửa NB của yêu cầu cho khớp màn hình | Mã nguồn, lý do từ chối, quyền truy cập phù hợp |
| Yêu cầu bị rút ngay trước khi ghi | Kiểm tra lại hiệu lực; không nhận phiên bản cũ theo ảnh chụp màn hình | Phiên bản đã đọc, phiên bản hiện hành, thời điểm quyết định |
| Mã dịch vụ hết hiệu lực | Chờ chủ thể có thẩm quyền xác định yêu cầu/danh mục hợp lệ | Mã cũ, phiên bản danh mục, quyết định thay thế |
| Lượt chuyển sang DANG_CHOT | Chặn bổ sung thông thường, không tự mở lại | Người chốt, phiên bản và tuyến xử lý |
| Chưa xác minh phần bảo hiểm | Để chờ xác minh/ước tính theo quy tắc; không mặc định toàn bộ sang người bệnh | Trạng thái phân bổ và người chịu trách nhiệm xác minh |
| Đã giữ lịch 10:00–10:30, dịch vụ mới cần cùng nguồn lực 10:15–10:45 | Báo xung đột và chuyển điều phối; không tạo đặt trùng, không đổi yêu cầu chuyên môn | Mã lịch/nguồn lực, lựa chọn được phê duyệt |
| Nguồn đổi từ phiên bản 1 sang 2 với số lượng khác | Xử lý sửa/thay thế có thẩm quyền; không cộng thêm dòng vì phiên bản khác | Cả hai phiên bản, quan hệ thay thế và tác động phí |
| Có hai hồ sơ nghi trùng | Chuyển xác minh/gộp theo quy trình có duyệt; không gộp tự động từ cùng số điện thoại | Mã định danh gốc, quyết định và lịch sử ánh xạ |
| Hủy khi chưa rõ đơn vị đã thực hiện chưa | Chờ xác minh trạng thái và chặn phát sinh mâu thuẫn theo quy trình, chưa coi hoàn được duyệt | Xác nhận đơn vị, thời điểm và quyết định có thẩm quyền |

Những nhánh này là tình huống kiểm thử vận hành. Chúng không cho phép người nhập tự quyết định cần làm lại hay thay thế bằng dịch vụ nào.

## 13. Giữ dấu vết từ yêu cầu đến kết quả và tiền

Một chuỗi truy vết mong muốn:

```text
Nguồn YC-081/01 phiên bản 1
  -> Dòng dịch vụ D1 tại LK-2601 / NB-042
  -> Nhiệm vụ thực hiện TH-01
  -> Kết quả KQ-01 phiên bản 1
  -> Dòng phí PHI-01 -> Dòng HD-01
  -> Phân bổ NB/BH -> Khoản thu hoặc công nợ tương ứng
```

Đây là các quan hệ truy vết, không bắt buộc mọi bước xảy ra theo đúng thứ tự thời gian trong sơ đồ. Ví dụ cơ sở có thể thu trước thực hiện theo chính sách; thu tiền không được dùng thay xác nhận thực hiện.

Mỗi sự kiện cần đủ để biết: ai hoặc tài khoản nào thao tác, quyền/vai trò tại thời điểm đó, hành động, đối tượng và phiên bản, thời gian phát sinh/ghi nhận, căn cứ, kết quả thành công/thất bại, lý do và mã đối chiếu giữa các hệ thống. Quyền xem nhật ký, thời gian lưu và cơ chế bảo vệ sửa đổi do chính sách cơ sở xác định.

Nếu kết quả KQ-01 cần điều chỉnh, tạo phiên bản 2 hoặc bản thay thế theo mô hình được duyệt, chỉ rõ quan hệ với phiên bản 1, người có thẩm quyền, lý do và lần phát hành. Không sửa chìm nội dung cũ; không tạo dịch vụ mới hoặc thu lại phí chỉ vì cần sửa kết quả. Việc có phát sinh điều chỉnh tài chính hay không là quyết định riêng có căn cứ, không tự động đi theo việc tăng phiên bản kết quả. Khi đã phát hành bản cũ, quy trình cũng phải xác định những bên được phép nhận thông báo thay thế.

Nguồn gốc dữ liệu trả lời “bản ghi này hình thành từ đâu, do ai và qua hoạt động nào”. Nhật ký sự kiện trả lời “ai đã truy cập hoặc thao tác, khi nào, kết quả gì”. Chúng bổ sung cho nhau, không thay thế nhau. Có thể tham khảo [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) cho nguồn gốc/phiên bản và [FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) cho nhật ký bảo mật và hoạt động.

## 14. Gợi ý liên thông mà không đồng nhất mô hình nội bộ với FHIR

ServiceRequest trong FHIR ghi nhận yêu cầu dịch vụ và có thể mang định danh, chủ thể, ngữ cảnh Encounter, người yêu cầu, thời điểm lập và quan hệ thay thế. Nó không phải bản thân kết quả thực hiện. Trường `ServiceRequest.encounter` nói về lượt nơi yêu cầu được tạo, nên không được tùy tiện ghi đè trường đó để mô tả một lượt thực hiện khác. [HL7 FHIR R4 ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html).

Khi tích hợp, BA cần cùng đội chuyên môn và kỹ thuật lập bảng ánh xạ có phiên bản:

| Nhu cầu nội bộ | Câu hỏi phải chốt trước ánh xạ |
|---|---|
| Nguồn phê duyệt | Tài nguyên/trường nào là nguồn thật; chữ “active” có đủ chứng cứ duyệt theo quy trình không? |
| Người yêu cầu và người nhập hộ | Trường chuẩn và cơ chế nguồn gốc nào thể hiện hai vai trò không trộn lẫn? |
| Lượt tạo yêu cầu và lượt thực hiện | Có cùng lượt không; liên kết riêng nào được giữ khi không cùng? |
| Trạng thái nội bộ | Các trạng thái chờ tài chính/chờ gửi không có ánh xạ một-một thì lưu ở đâu? |
| Giá và thanh toán | Đâu là nguồn bảng giá, đâu là dòng tính phí, đâu là chứng từ thật? |
| Chống lặp và phiên bản | Hệ thống nhận có hỗ trợ tương tác điều kiện không; đối chiếu được mã nguồn và phiên bản nào? |

Không quảng bá một JSON tự đặt trường là FHIR hợp chuẩn. Hồ sơ triển khai, khả năng máy chủ và quy tắc liên thông cụ thể mới quyết định ràng buộc thực tế. Các trạng thái, khóa và mã giả lập của bài là lựa chọn thiết kế để thảo luận, không phải yêu cầu bắt buộc của chuẩn.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ cần lượt đang mở là cho thêm | Dịch vụ không có căn cứ hoặc nhập vượt quyền | Kiểm tra đồng thời nguồn, quyền, định danh và điều kiện lượt |
| Chọn người bệnh theo tên rồi thêm | Nhầm hồ sơ hoặc nhầm lượt | Đối chiếu định danh theo quy trình và liên kết nguồn |
| Một nút vừa thêm, vừa tạo lịch, vừa thu | Khó biết bước nào thật sự thành công | Tách kết quả nghiệp vụ và cơ chế phục hồi từng chặng |
| Chặn mọi dòng cùng mã dịch vụ | Từ chối yêu cầu độc lập hợp lệ | Dùng khóa dòng nguồn; cảnh báo trùng nghiệp vụ có người quyết định |
| Nhấn gửi lại tạo dòng phí mới | Thu hoặc đòi tiền hai lần | Chống lặp từ tiếp nhận đến phí, chuyển tin và hoàn tiền |
| Giá danh mục đổi làm đổi cả dòng cũ | Không giải thích được hóa đơn cũ | Giữ căn cứ/phiên bản giá đã áp dụng; thay đổi qua điều chỉnh |
| Dùng “đã thu” cho phần bảo hiểm dự kiến | Báo cáo sai tiền thực nhận và công nợ | Tách phân bổ, đề nghị thanh toán, chấp nhận và thực nhận |
| Xóa dịch vụ đã hủy | Đứt liên kết thu/hoàn và audit | Giữ dòng, trạng thái hủy, lý do và chứng từ điều chỉnh |
| Sửa kết quả bằng ghi đè | Không biết bản nào đã phát hành | Quản lý phiên bản và quan hệ thay thế; giữ dấu vết phát hành |
| Ghi toàn bộ hồ sơ vào log | Mở rộng lộ lọt ngoài mục đích | Chỉ lưu dữ liệu cần truy vết, bảo vệ và phân quyền log |

## Bài thực hành

Năm bài dưới đây là **năm ca độc lập**, không cộng tiền, dòng dịch vụ hay phiên bản giữa các bài hoặc vào ca YC-081. Mọi dịch vụ và phân bổ đều giả lập; quyết định chuyên môn đã được nguồn có thẩm quyền cung cấp.

### Bài 1. Ghi nhận đủ căn cứ, không làm thay quy trình khác

**Đầu vào:** tại CS-KT, NB-101 có LK-101 đang `DANG_MO` phiên bản 2. Nguồn SRC-KT gửi YC-101/01 phiên bản 1 cho đúng NB-101/LK-101, dịch vụ DV-101, số lượng 1, danh mục DM-KT-1. Người yêu cầu NQ-101 và người duyệt ND-101 đã được xác minh; mọi điều kiện ghi nhận đã đạt. NV-101 chỉ có quyền ghi nhận tại cơ sở này. Giá đã xác nhận 180.000 VND, NB chịu toàn bộ; chưa thu, chưa gửi đơn vị. Có lịch hẹn LH-101 nhưng chưa giữ nguồn lực riêng cho DV-101.

**Đầu ra:** lập một bản ghi minh họa với tối thiểu 10 dữ kiện nhận diện/nguồn/trách nhiệm/trạng thái; tính phải thu và thực nhận; nêu hai kết luận không được tự suy ra từ việc ghi thành công.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

Một bản ghi đạt có: `service_line_id = D-101`, `facility_id = CS-KT`, `patient_id_at_entry = NB-101`, `encounter_id = LK-101`, `encounter_version_at_accept = 2`, `source_system = SRC-KT`, `source_request_id = YC-101`, `source_line_id = 01`, `source_version = 1`, `service_code = DV-101`, `catalog_version = DM-KT-1`, `quantity = 1`, `requester_ref = NQ-101`, `approver_ref = ND-101`, `entered_by = NV-101`. Trạng thái ghi nhận hợp lệ, chuyển tiếp chưa gửi, thực hiện chưa bắt đầu; kèm căn cứ giá/phân bổ đã xác nhận và thời điểm ghi thực tế của ca kiểm thử.

Phải thu NB 180.000, BH 0; thực nhận 0, nên công nợ NB 180.000 VND. Không được kết luận đã giữ lịch cho DV-101 chỉ từ LH-101, cũng không kết luận đã thu/đã thực hiện từ dòng đã ghi. NV-101 không trở thành người duyệt nguồn hoặc người duyệt hoàn chỉ vì đã nhập, vì quyền các quy trình được tách riêng.

</details>

### Bài 2. Phân loại gửi lại, xung đột và yêu cầu độc lập

**Đầu vào:** CS-KL đã nhận YC-202/01 phiên bản 1 từ SRC-KL cho NB-202/LK-202 đang mở, DV-202 số lượng 1; đã tạo D-202 bằng khóa thao tác K-202. Nhân viên B có quyền gửi lại cùng dòng nguồn/cùng nội dung với khóa K-B. Tiếp đó có thông điệp dùng lại K-202 nhưng đổi số lượng thành 2, chưa qua thay đổi có thẩm quyền. Cuối cùng YC-203/01 yêu cầu cùng mã DV-202 cho đúng lượt, nhưng quy trình giả lập đã xác nhận đây là yêu cầu độc lập hợp lệ và đủ điều kiện ghi nhận.

**Đầu ra:** lập bảng ba thông điệp với kết quả trả về, số dòng tăng thêm và lý do; viết khóa nghiệp vụ; xác định tổng số dòng sau ba thông điệp.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

| Thông điệp | Xử lý | Dòng tăng thêm | Vì sao |
|---|---|---:|---|
| K-B, cùng YC-202/01 và nội dung | Trả D-202 sau kiểm tra quyền hiện tại | 0 | Khác khóa thao tác không làm khác dòng nguồn |
| K-202, đổi số lượng thành 2 | Báo xung đột, không sửa D-202 và không tạo dòng mới | 0 | Cùng khóa với nội dung khác không được coi là gửi lại thành công |
| YC-203/01 độc lập đã xác nhận | Tạo dòng mới sau kiểm tra điều kiện mới nhất | 1 | Cùng mã dịch vụ không đồng nghĩa cùng yêu cầu |

Khóa nghiệp vụ gồm `(CS-KL, SRC-KL, mã yêu cầu, mã dòng nguồn)`; phiên bản và nội dung dùng để đối chiếu thay đổi. Cuối ca có **2 dòng**: D-202 và dòng của YC-203/01. Nếu nguồn thực sự muốn đổi YC-202 thì phải qua quy trình thay đổi, không dùng thông điệp xung đột để hợp thức hóa sửa ngầm.

</details>

### Bài 3. Hủy một dòng có hai nguồn tiền

**Đầu vào:** tại CS-HO, D-303 của NB-303/LK-303 có giá 400.000 VND: NB chịu 160.000, BH chịu 240.000. PT-NB-303 đã thu 160.000 từ NB; PT-BH-303 đã nhận 100.000 từ BH, còn phải thu BH 140.000. Dòng chưa thực hiện. Việc hủy toàn dòng, điều chỉnh giảm NB 160.000/BH 240.000 và hoàn đúng các khoản đã nhận đã được duyệt theo quy trình giả lập. Sau ghi điều chỉnh, kế toán mới hoàn xong 160.000 cho NB; 100.000 của BH vẫn chờ hoàn về nguồn đã nhận. Không có phí, thuế hay chiết khấu khác.

**Đầu ra:** lập bảng theo từng bên ở ba thời điểm: điều chỉnh đã ghi/chưa hoàn, đã hoàn NB/chưa hoàn BH, hoàn xong cả hai. Mỗi dòng báo phải chịu thuần, đã nhận, đã hoàn, thực nhận thuần, phải thu còn lại và phải hoàn còn lại; nêu chứng từ liên kết và quy tắc chống hoàn trùng.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

Đơn vị: VND. Sau khi điều chỉnh hủy toàn dòng được ghi, phần phải chịu thuần của cả hai bên đều bằng 0.

| Thời điểm | Bên | Phải chịu thuần | Đã nhận | Đã hoàn | Thực nhận thuần | Phải thu còn lại | Phải hoàn còn lại |
|---|---|---:|---:|---:|---:|---:|---:|
| Điều chỉnh xong, chưa hoàn | NB | 0 | 160.000 | 0 | 160.000 | 0 | 160.000 |
| Điều chỉnh xong, chưa hoàn | BH | 0 | 100.000 | 0 | 100.000 | 0 | 100.000 |
| Hoàn xong NB, BH còn chờ | NB | 0 | 160.000 | 160.000 | 0 | 0 | 0 |
| Hoàn xong NB, BH còn chờ | BH | 0 | 100.000 | 0 | 100.000 | 0 | 100.000 |
| Hoàn xong cả hai | NB | 0 | 160.000 | 160.000 | 0 | 0 | 0 |
| Hoàn xong cả hai | BH | 0 | 100.000 | 100.000 | 0 | 0 | 0 |

Khoản BH chưa thu 140.000 được giảm theo điều chỉnh, **không phải khoản được hoàn**. Chỉ hoàn tổng 260.000 đã thực nhận, trong đó 160.000 về nguồn NB và 100.000 về nguồn BH theo quy trình đã duyệt, không chuyển cả 260.000 cho NB. Khi mới hoàn NB, trạng thái hoàn toàn dòng chưa được là `DA_HOAN`; phần BH còn 100.000 phải hoàn, không phải công nợ phải thu âm bị bỏ qua.

Giữ D-303, chứng từ gốc, điều chỉnh và hai chứng từ hoàn riêng; mỗi khoản hoàn tham chiếu D-303, phiếu thu/phân bổ tương ứng, phê duyệt và bằng chứng chi tiền. Mỗi lệnh có mã chống lặp ổn định; gửi lại trả kết quả khoản hoàn cũ, đồng thời kiểm tra tổng đã hoàn không vượt số tiền còn được phép hoàn của nguồn đó. Vì vậy số tiền BH đã hoàn không thể “mượn” hạn mức của NB hoặc ngược lại.

</details>

### Bài 4. Thiết kế tổng hợp: đồng thời, phiên bản và xung đột lịch

Bài này là một ca khác, **không cộng vào** số tiền ca YC-081.

Tại cơ sở CS-TH, hồ sơ NB-090 có lượt LK-090 đang mở phiên bản 4. Yêu cầu nguồn YC-500/01 phiên bản 1 đã đủ căn cứ cho dịch vụ giả lập DV-X, số lượng 2, đơn giá 150.000 VND/đơn vị. Phân bổ đã được quy trình giả lập xác nhận: người bệnh chịu 100.000 VND, bảo hiểm chịu 200.000 VND cho cả dòng. Chưa thu tiền, chưa thực hiện.

Nhân viên A và B cùng gửi ghi nhận YC-500/01 với hai khóa thao tác khác nhau. Sau đó bên nguồn gửi phiên bản 2 đổi số lượng thành 3, nhưng chưa có xác nhận thay đổi cần thiết. Đồng thời có một lịch của NB-090 giữ nguồn lực R từ 09:00 đến 09:30; yêu cầu điều phối dòng DV-X dự kiến cần chính nguồn lực R từ 09:15 đến 09:45. Cuối cùng có người đề nghị chuyển phần bảo hiểm sang người bệnh chỉ vì chưa có tiền bảo hiểm về.

Yêu cầu:

1. Xác định số dòng dịch vụ được tạo bởi hai lần gửi của A/B và dữ liệu dùng chống trùng.
2. Nêu cách giữ phiên bản 2 khi chưa đủ căn cứ thay đổi, không làm mất phiên bản 1 đã được chấp nhận.
3. Nêu kết quả xếp lịch và các đối tượng không được tự động thay đổi.
4. Lập phân bổ, tiền thực nhận và công nợ sau phiên bản 1. Có được tự chuyển 200.000 sang người bệnh không?
5. Nếu lượt đóng trước khi một yêu cầu độc lập khác được ghi, mô tả phản hồi và tuyến xử lý thay vì tự mở lại.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

1. Chỉ một dòng cho YC-500/01; khóa nghiệp vụ có cơ sở, hệ thống nguồn, mã yêu cầu và mã dòng. Hai khóa thao tác không tạo quyền ghi hai lần. Người gửi sau có quyền hợp lệ nhận kết quả tham chiếu dòng hiện có.
2. Lưu thông tin tiếp nhận phiên bản 2 trong tuyến chờ xác minh/thay đổi có kiểm soát; không đổi số lượng đang chấp nhận từ 2 thành 3 và không tạo thêm một dòng tự động. Khi đủ căn cứ mới xử lý phiên bản/thay thế và đánh giá lại tác động tài chính.
3. Hai khung giờ chồng nhau tại cùng nguồn lực R, nên không xác nhận đặt trùng. Giữ trạng thái chờ điều phối; không tự đổi lượt, đổi người bệnh, đổi dịch vụ hoặc thay yêu cầu chuyên môn.
4. Tổng 2 × 150.000 = 300.000 VND; NB chịu 100.000, BH chịu 200.000; thực nhận cả hai bằng 0; công nợ tương ứng 100.000 và 200.000 theo dữ kiện giả lập. Chưa nhận tiền bảo hiểm không phải căn cứ tự chuyển nghĩa vụ sang người bệnh.
5. Từ chối ghi thông thường theo trạng thái lượt mới nhất, giữ mã tiếp nhận và lý do; đi tuyến điều chỉnh sau đóng hoặc xác định lượt mới theo quyết định có thẩm quyền. Không tự mở lại.

</details>

### Bài 5. Điều chỉnh kết quả mà không phát sinh dịch vụ hoặc phí mới

**Đầu vào:** D-505 tại NB-505/LK-505 đã có KQ-505 phiên bản 1, phát hành cho đơn vị nhận DN-505 và cổng NB-505 đúng phạm vi được phép. Chủ thể có thẩm quyền đã duyệt đính chính mã đơn vị phát hành, không thay đổi yêu cầu dịch vụ và không có điều chỉnh tài chính được duyệt. NV-TC-505 chỉ có quyền tài chính, đề nghị sửa trực tiếp bản cũ; NV-KQ-505 có quyền phát hành bản đính chính. Không cung cấp hay yêu cầu diễn giải nội dung chuyên môn của kết quả.

**Đầu ra:** mô tả chuỗi phiên bản, xử lý đề nghị của NV-TC-505, bên cần nhận thông báo theo phạm vi đã cho và ít nhất 6 dữ kiện audit/nguồn gốc. Nêu số dòng dịch vụ và dòng thu mới chỉ do lần đính chính này.

<details>
<summary>Đáp án gợi ý Bài 5</summary>

Giữ KQ-505/v1 cùng bằng chứng đã phát hành; NV-KQ-505 tạo v2 hoặc bản thay thế theo mô hình đã duyệt, liên kết v1 và ghi căn cứ đính chính mã đơn vị. Không sửa chìm v1, không tạo D-505 mới; phát sinh **0 dòng dịch vụ và 0 khoản thu mới** chỉ vì đính chính. Việc thay phiên bản kết quả không tự tạo căn cứ tài chính.

Chặn thao tác sửa của NV-TC-505 phía máy chủ, ghi lý do thiếu quyền, chuyển công việc đến vai trò có quyền thay vì cho mượn tài khoản. Phát hành bản hợp lệ và thông báo thay thế tới DN-505/cổng NB-505 sau kiểm tra quyền hiện tại, theo dõi đã gửi/đã nhận hoặc lỗi; không phát tán toàn bộ hồ sơ sang nơi chưa được phép.

Dấu vết tối thiểu gồm: mã và phiên bản đối tượng đích; bản nguồn v1/quan hệ thay thế; căn cứ và lý do đính chính; người duyệt; người phát hành và vai trò/phạm vi; thời điểm tạo/phát hành; người nhận/trạng thái thông báo; mã đối chiếu và kết quả sự kiện cho cả lần sửa bị từ chối. Nguồn gốc giải thích v2 hình thành thế nào, nhật ký giải thích ai đã thao tác gì, nên cần cả hai loại bằng chứng chứ không chỉ một dòng “đã sửa”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái lịch hẹn “đã xác nhận” chưa đủ cho phép ghi dịch vụ bổ sung vào một lượt?
2. Khóa thao tác, khóa dòng nguồn và phiên bản nguồn giải quyết ba vấn đề khác nhau nào?
3. Một phần chi phí đã được phân bổ cho BH nhưng chưa nhận tiền phải xuất hiện ở báo cáo tiền thực nhận như thế nào?
4. Nếu màn hình vẫn hiển thị lượt đang mở nhưng lượt đã bị chốt ở nơi khác, vì sao chỉ khóa dòng dịch vụ mới chưa đủ?
5. Tại sao không được xóa dòng đã hủy dù đã hoàn xong, và vì sao sửa kết quả không tự tạo khoản thu mới?
6. Bằng chứng nguồn gốc bản ghi có thay được nhật ký truy cập không? Nêu một câu hỏi riêng mà mỗi loại trả lời.

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Lịch giữ thời gian/nguồn lực, không xác lập quyền nhận dịch vụ của lượt. Cần đối chiếu đúng người bệnh/lượt, trạng thái lượt mới nhất, yêu cầu có thẩm quyền và các điều kiện ghi nhận đã được phê duyệt.
2. Khóa thao tác nhận diện gửi lại một hành động; khóa dòng nguồn ngăn hai nơi ghi hai lần cùng yêu cầu; phiên bản phát hiện nguồn đã thay đổi để đi tuyến sửa/thay thế. Không dùng phiên bản làm cớ sinh thêm dòng tính phí.
3. Tiền thực nhận của phần đó bằng 0 cho tới khi có bằng chứng nhận tiền; phần phải thu được theo dõi riêng theo căn cứ phân bổ. Gắn nhãn “đã phân bổ” không biến khoản phải thu thành tiền mặt và không cho phép tự chuyển nghĩa vụ sang NB.
4. Trạng thái quyết định nằm ở lượt, không chỉ dòng mới. Hệ thống cần bảo đảm kiểm tra trạng thái/phiên bản lượt và ghi dòng có thứ tự nhất quán với thao tác chốt, tránh ghi sau đóng theo dữ liệu cũ.
5. Dòng hủy nối căn cứ nguồn, chứng từ điều chỉnh, thu và hoàn; xóa sẽ mất khả năng đối chiếu và kiểm soát hoàn trùng. Đính chính kết quả là thay đổi phiên bản của đầu ra đã có, còn thay đổi phí cần căn cứ và phê duyệt tài chính riêng.
6. Không. Nguồn gốc trả lời “v2 được tạo từ bản nào, bởi ai và theo căn cứ nào”; nhật ký trả lời “ai đã xem hoặc thử sửa v1 vào lúc nào, được phép hay bị chặn”. Hai loại bổ sung cho nhau và đều cần phân quyền, bảo vệ dữ liệu.

</details>

## Câu hỏi chốt với đơn vị trước khi triển khai

- Ai có quyền lập, duyệt, nhập hộ, rút hoặc thay thế từng loại yêu cầu? Bằng chứng nguồn nằm ở đâu?
- Lượt nào được nhận bổ sung; trạng thái chốt/đóng xử lý thế nào; thời điểm ghi và đóng được phân xử ra sao?
- Điều kiện tài chính/chấp thuận nào chặn ghi nhận, điều kiện nào chỉ chặn chuyển tiếp theo quy tắc đã được phê duyệt?
- Hai dòng nào là cùng một yêu cầu; phiên bản mới là sửa hay thay thế; ai quyết định khi nghi trùng nghiệp vụ?
- Khi đơn vị nhận không phản hồi, ai xử lý và bằng chứng nhận việc là gì?
- Hủy trước/sau thực hiện và trước/sau thu có những tuyến điều chỉnh nào? Ai được duyệt, ai được thực hiện hoàn?
- Kết quả sửa, hồ sơ gộp hoặc thay đổi bên chi trả ảnh hưởng liên kết cũ thế nào mà không mất lịch sử?

Một thiết kế tốt không chỉ cho phép “thêm được dịch vụ”. Nó giải thích được **vì sao dòng đó được ghi vào lượt này, do ai, dựa trên nguồn nào, đã đi đến đâu và tiền của từng bên đang ở trạng thái nào**.

## Checklist nghiệm thu

- [ ] Yêu cầu nguồn có mã người bệnh/lượt/dòng/phiên bản và chứng cứ thẩm quyền; không chọn lượt chỉ từ tên hoặc lịch hẹn.
- [ ] Quyền ghi, duyệt, thu, hủy, hoàn và phát hành kết quả được kiểm thử riêng phía máy chủ theo cơ sở/phạm vi.
- [ ] Trường hợp lượt đổi từ mở sang chốt/đóng khi đang lưu không tạo dòng ngoài quy trình; có phản hồi và người xử lý.
- [ ] Gửi lại cùng nội dung không tăng dòng/phí; cùng khóa khác nội dung báo xung đột; yêu cầu độc lập hợp lệ không bị chặn chỉ vì cùng mã dịch vụ.
- [ ] Phiên bản nguồn mới đi tuyến sửa/thay thế, giữ bản cũ và tác động tài chính; không tự nhân bản dịch vụ.
- [ ] Ghi nhận, gửi, nhận việc, xếp lịch, thực hiện, kết quả và tài chính có bằng chứng riêng; lỗi gửi lại không tạo việc/thu trùng.
- [ ] Lịch dịch vụ bổ sung được kiểm tra chồng nguồn lực; không tự đổi yêu cầu chuyên môn hoặc lịch ban đầu để vượt xung đột.
- [ ] Mỗi dòng có căn cứ giá và phiên bản phân bổ; tổng phần từng bên khớp giá trị thuần; tiền BH dự kiến không được tính là tiền đã nhận.
- [ ] Ca hủy sau thu giữ dòng gốc/chứng từ điều chỉnh; chỉ hoàn số đã nhận đúng nguồn, tách duyệt hoàn với hoàn xong và chặn chi hoàn lặp.
- [ ] Kết quả đính chính giữ chuỗi phiên bản, người có quyền, lý do và bên nhận thông báo; không tự tạo dịch vụ/phí mới.
- [ ] Gộp hồ sơ chỉ theo quyết định có duyệt; còn ánh xạ định danh gốc và không nhân đôi dòng dịch vụ sau gộp.
- [ ] Nhật ký đủ chủ thể, đối tượng/phiên bản, thời gian, căn cứ, kết quả và mã đối chiếu; chỉ chứa dữ kiện cần thiết, được bảo vệ và phân quyền.

## Tài liệu tham khảo

Các nguồn dưới đây thuộc **HL7 FHIR R4, phiên bản 4.0.1**; dùng tra cứu ranh giới dữ liệu và tương tác liên thông, không xác lập chính sách giá, bảo hiểm hoặc thẩm quyền của cơ sở. Các khóa, trạng thái và phân bổ giả lập trong bài là lựa chọn thiết kế cần đơn vị xác nhận, không phải yêu cầu mặc định của FHIR.

1. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): tra cứu phạm vi lượt, trạng thái và khác biệt giữa Encounter với lịch hẹn, cũng như cách tổ chức lượt tùy cơ sở.
2. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): tra cứu yêu cầu dịch vụ, chủ thể, người yêu cầu, lượt tạo yêu cầu và quan hệ với tài nguyên thực hiện/kết quả.
3. [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html): tra cứu quản lý xung đột phiên bản với `ETag`/`If-Match`, conditional create với `If-None-Exist` và giới hạn hỗ trợ của máy chủ.
4. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tra cứu dữ liệu làm căn cứ tính phí; phân biệt với giao dịch tài chính, hóa đơn và dòng tiền thực tế.
5. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu nguồn gốc, tác nhân và hoạt động tạo/sửa một bản ghi hoặc phiên bản, phục vụ truy vết yêu cầu và kết quả đính chính.
6. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu nhật ký truy cập/thao tác, kết quả sự kiện và ranh giới với Provenance để bảo vệ dấu vết vận hành.

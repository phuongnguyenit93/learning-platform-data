# Thông tin một chỉ định và quan hệ với người bệnh, lượt khám và người yêu cầu

> **Trọng tâm bài học:** Đặc tả một chỉ định bằng các quan hệ có kiểm chứng với người bệnh, lượt khám và vai trò yêu cầu, đồng thời phân biệt người nhập với người có thẩm quyền xác nhận. **Nguyên tắc cốt lõi:** Mọi thay đổi có hiệu lực phải giữ được nguồn gốc, phiên bản và quyền tại thời điểm thao tác; trạng thái yêu cầu không thay thế trạng thái tiếp nhận, kết quả hoặc dòng tiền.

## Mục tiêu học tập

1. Phân loại một dữ kiện vào đúng đối tượng: người bệnh, hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả hoặc khoản phải thu.
2. Mô tả đủ ba quan hệ cốt lõi của một chỉ định: người bệnh, lượt khám và người yêu cầu, kèm điều kiện nhất quán.
3. Viết từ điển dữ liệu phân biệt người yêu cầu, người nhập, người xác nhận và đơn vị tiếp nhận.
4. Xác định trường nào được sửa ở trạng thái nào, ai có quyền và phải ghi nhận bằng chứng gì.
5. Đối chiếu một chỉ định qua các hệ thống mà không nhầm hoàn tất yêu cầu với có kết quả, đã thu tiền hoặc đã được bảo hiểm chấp nhận.

## 1. Phạm vi bài học

Trong bài này, **chỉ định dịch vụ** được xem là một đối tượng dữ liệu ghi nhận yêu cầu đã được một vai trò có thẩm quyền đưa ra. Công việc của BA là làm rõ đối tượng đó thuộc về ai, phát sinh trong ngữ cảnh nào, ai chịu trách nhiệm yêu cầu, ai nhập dữ liệu, trạng thái nào cho phép chuyển giao và bằng chứng nào phải giữ lại.

> **Ranh giới chuyên môn:** Bài học chỉ đặc tả dữ liệu, quyền, vòng đời, lưu vết và đối chiếu vận hành. Quyết định chuyên môn là đầu vào đã có từ vai trò được cơ sở cho phép, được tham chiếu như một nội dung opaque, tức hệ thống vận hành không diễn giải để tự quyết định. Bài không hướng dẫn lựa chọn dịch vụ, chẩn đoán, điều trị hay thao tác lâm sàng. Mọi mã, người, đơn vị, số tiền và tình huống dưới đây đều giả lập.

Nền tảng về thực thể, khóa, quan hệ, yêu cầu chức năng và quy tắc nghiệp vụ đã có trong `BUSINESS_ANALYSIS`. Ở đây, chúng được áp dụng vào chuỗi vận hành cơ sở y tế: đặt lịch → tiếp nhận → lượt khám → chỉ định → chuyển giao → kết quả → viện phí và bảo hiểm. Không nên dùng một mã duy nhất cho cả chuỗi, vì mỗi đối tượng có người quản lý, thời điểm phát sinh và vòng đời khác nhau.

Các lực lượng nghiệp vụ, trạng thái và quy tắc cụ thể trong bài là **mô hình giả định phục vụ học tập**, không phải quy định áp dụng chung cho mọi cơ sở hay điều kiện thanh toán bảo hiểm thực tế.

## 2. Bảy đối tượng dễ bị gộp nhầm

| Đối tượng | Câu hỏi mà đối tượng trả lời | Mã giả lập | Không được suy ra chỉ từ đối tượng này |
|---|---|---|---|
| Người bệnh | Yêu cầu liên quan tới cá nhân nào trong phạm vi định danh của cơ sở? | `NB-1042` | Hôm nay có lượt khám hay không |
| Hồ sơ | Tập thông tin có quản lý và liên kết về người đó là gì? | `HS-1042` | Mọi thông tin trong hồ sơ thuộc cùng một lượt khám |
| Lịch hẹn | Cơ sở đã dự kiến tiếp đón vào khung nào? | `LH-2071` | Người bệnh đã đến, đã được tiếp nhận hoặc đã phát sinh chỉ định |
| Lượt khám | Ngữ cảnh tương tác được cơ sở ghi nhận trong lần tiếp nhận này là gì? | `LK-3108` | Tất cả yêu cầu trong lượt đều đã hoàn thành |
| Chỉ định | Yêu cầu cụ thể nào được ghi nhận cho người bệnh trong ngữ cảnh đã xác định? | `CD-4201` | Đơn vị tiếp nhận đã xử lý, đã có kết quả hoặc đã thu tiền |
| Kết quả | Tài liệu hoặc dữ liệu đầu ra nào phản hồi yêu cầu, ở phiên bản nào? | `KQ-5101/v1` | Yêu cầu gốc được quyền ghi đè, hoặc khoản phải thu đã được tất toán |
| Khoản phải thu | Ai chịu khoản tiền nào theo hồ sơ tài chính đã xác nhận? | `PT-6101` | Bên chịu tiền đã trả tiền hoặc chấp nhận chi trả |

Một người bệnh có thể có nhiều lượt khám. Một lượt khám có thể có nhiều chỉ định. Một chỉ định có thể chưa có kết quả; một tài liệu kết quả có thể phản hồi nhiều yêu cầu nếu mô hình tích hợp của cơ sở cho phép và có liên kết rõ ràng. Không suy quan hệ chỉ bằng việc tên người bệnh, ngày hoặc tên dịch vụ giống nhau.

HL7 phân biệt thông tin đặt lịch với thông tin của lượt tương tác trong phần ranh giới của `Encounter`. Phạm vi gộp một lượt cũng có thể khác giữa các tổ chức. Vì vậy, BA cần thống nhất định nghĩa “một lượt khám” trước khi ràng buộc chỉ định vào lượt. [HL7 FHIR R4: Encounter, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html)

### Ví dụ nhận diện

`LH-2071` được đổi giờ và tạo ra lịch hẹn thay thế `LH-2072`. Khi người bệnh đến, cơ sở ghi nhận một lượt `LK-3108`. Sau đó tiếp nhận hai yêu cầu độc lập `CD-4201`, `CD-4202` từ vai trò có thẩm quyền.

Dữ liệu đúng không phải là “hai lịch hẹn nên có hai chỉ định”. Số chỉ định đến từ các yêu cầu đầu vào đã được xác nhận. Lịch hẹn chỉ hỗ trợ truy vết ngữ cảnh đặt lịch; lượt khám ghi nhận ngữ cảnh phát sinh yêu cầu. Nếu hai lịch hẹn thực ra là trùng, xử lý trùng lịch không được tự sinh, hủy hoặc hợp nhất chỉ định.

## 3. Mô hình quan hệ cốt lõi

### 3.1. Chọn đơn vị của một chỉ định

Trong mô hình của bài:

- Một chỉ định là một đơn vị yêu cầu có mã riêng, một người bệnh, một mã dịch vụ giả lập và vòng đời riêng.
- Nhiều chỉ định có thể nằm trong một **nhóm yêu cầu** để tiện nhập và chuyển giao cùng đợt.
- Mã nhóm không thay cho mã từng chỉ định. Hủy một thành viên không mặc nhiên hủy cả nhóm.
- Nếu một lần nhập có ba dịch vụ độc lập, mô hình tạo ba chỉ định có cùng `requestGroupId`, thay vì một bản ghi có ba dòng không thể quản lý riêng.
- Nếu cơ sở dùng cấu trúc phiếu và dòng phiếu, BA phải chỉ rõ “chỉ định” trong từng màn hình, API và báo cáo là cấp phiếu hay cấp dòng. Trong bài này, nó luôn là cấp đơn vị yêu cầu.

Đây là quyết định thiết kế của tình huống, không phải yêu cầu mọi cơ sở phải tổ chức dữ liệu giống nhau.

### 3.2. Quan hệ và lực lượng nghiệp vụ

```mermaid
erDiagram
    NGUOI_BENH ||--o{ LUOT_KHAM : co
    NGUOI_BENH ||--o{ CHI_DINH : la_chu_the
    LUOT_KHAM ||--o{ CHI_DINH : la_ngu_canh
    VAI_TRO_YEU_CAU ||--o{ CHI_DINH : chiu_trach_nhiem
    TAI_KHOAN_NHAP ||--o{ CHI_DINH : ghi_nhan
    NHOM_YEU_CAU o|--|{ CHI_DINH : gom
    CHI_DINH ||--o{ LIEN_KET_KET_QUA : duoc_phan_hoi
    PHIEN_BAN_KET_QUA ||--o{ LIEN_KET_KET_QUA : lien_quan
    CHI_DINH ||--o{ DONG_PHAI_THU : duoc_doi_chieu
```

Cách đọc sơ đồ trong phạm vi bài:

| Quan hệ | Quy tắc giả định | Điểm BA cần xác nhận với cơ sở |
|---|---|---|
| Chỉ định → người bệnh | Đúng một người bệnh, không để trống | Định danh có phạm vi chi nhánh hay toàn hệ thống? |
| Lượt khám → người bệnh | Đúng một người bệnh | Lượt con, lượt cha hoặc chuyển đơn vị được mô hình thế nào? |
| Chỉ định → lượt khám | Đúng một lượt khi chuyển sang có hiệu lực | Có chấp nhận yêu cầu ngoài lượt khám? Nếu có, cần loại ngữ cảnh riêng nào? |
| Chỉ định → vai trò yêu cầu | Đúng một vai trò chịu trách nhiệm chính tại thời điểm có hiệu lực | Cần kèm người cụ thể, tổ chức và phạm vi ủy quyền nào? |
| Chỉ định → tài khoản nhập | Một tài khoản hoặc định danh dịch vụ tích hợp ghi nhận bản đầu | Có nhập hộ, nhập từ nguồn ngoài hoặc nhập bù sau gián đoạn không? |
| Chỉ định → nhóm | Không hoặc một nhóm | Nhóm có cùng người bệnh và cùng người yêu cầu không? |
| Chỉ định ↔ phiên bản kết quả | Qua bảng liên kết có loại quan hệ và phiên bản | Một kết quả có thể phản hồi nhiều yêu cầu không? Ai được xác nhận liên kết? |
| Chỉ định → dòng phải thu | Không hoặc nhiều dòng điều chỉnh có truy vết | Cách xử lý khoản chia cho các bên, hủy, giảm và hoàn tiền là gì? |

Trong FHIR R4, `ServiceRequest` có các phần tử `subject`, `encounter`, `requester`, `identifier`, `status`, `intent`. `subject` bắt buộc, còn `encounter` và `requester` có lực lượng `0..1`. Ràng buộc chặt hơn trong bài là lựa chọn của mô hình nội bộ, không phải yêu cầu chung của FHIR. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html)

### 3.3. Bất biến giữa người bệnh và lượt khám

Quy tắc quan trọng nhất trong mô hình giả lập:

```text
CD.patientRef = LK.patientRef
trong cùng phạm vi cơ sở và ngữ cảnh định danh đã được xác nhận.
```

Không kiểm tra bằng cách so tên, tuổi hoặc số điện thoại. Cũng không chỉ kiểm tra hai chuỗi mã giống nhau nếu hai hệ thống có thể cấp cùng mã cho các người khác nhau.

Ví dụ `NB-1042` ở cơ sở `CS-A` khác `NB-1042` ở cơ sở `CS-B`, trừ khi có ánh xạ đã được cơ quan quản lý định danh của hệ thống xác nhận. Tham chiếu nên chứa tối thiểu phạm vi cấp mã và mã định danh, hoặc dùng khóa nội bộ có tính duy nhất trong phạm vi đã thống nhất.

Khi người dùng chọn lượt `LK-3108`, hệ thống lấy người bệnh từ lượt để đối chiếu với ngữ cảnh đang mở. Nếu không khớp, giao dịch bị chặn và chuyển xử lý sai liên kết. Không tự thay người bệnh để “cho lưu được”.

### 3.4. Người yêu cầu không đồng nhất với tài khoản nhập

Một bản ghi cần phân biệt:

- **Người/vai trò yêu cầu:** chịu trách nhiệm về yêu cầu đầu vào trong phạm vi đã được cơ sở xác nhận.
- **Người nhập:** đưa dữ liệu vào hệ thống. Có thể nhập hộ theo quyền, nhưng việc nhập hộ không biến người này thành người yêu cầu.
- **Người xác nhận có hiệu lực:** thực hiện hành vi xác nhận theo quy trình. Có thể là người yêu cầu hoặc người được ủy quyền hợp lệ, tùy chính sách đã phê duyệt.
- **Đơn vị tiếp nhận:** nhận yêu cầu để xử lý vận hành. Không vì nhận yêu cầu mà trở thành người yêu cầu.
- **Tài khoản tích hợp:** chuyển thông điệp giữa các hệ thống. Không mặc nhiên đại diện cho thẩm quyền của người có tên trong thông điệp.

Ví dụ tài khoản `TK-NHAP-08` nhập yêu cầu của vai trò `VT-YC-17` theo bằng chứng `UQ-071`. Khi tạo chỉ định, cả ba tham chiếu phải được ghi nhận. Hệ thống vẫn cần kiểm tra ai được xác nhận và hiệu lực của bằng chứng ủy quyền tại thời điểm sử dụng. Không lấy `createdBy` để điền tự động vào `requester` rồi coi là đủ.

Tên hiển thị hoặc khoa/phòng hiện tại của một người có thể thay đổi. Lưu tham chiếu ổn định để nhận diện, đồng thời giữ ảnh chụp ngữ cảnh cần thiết tại thời điểm yêu cầu: tên vai trò, đơn vị và mã bằng chứng có hiệu lực. Ảnh chụp này phục vụ lịch sử, không cấp quyền hiện tại.

## 4. Từ điển dữ liệu tối thiểu của một chỉ định

Bảng sau là **đề xuất cho hệ thống giả lập**, không phải cấu trúc FHIR, mẫu hồ sơ pháp lý hay danh sách đầy đủ cho mọi cơ sở.

| Nhóm | Trường nội bộ | Ý nghĩa và ràng buộc |
|---|---|---|
| Định danh | `orderId` | Khóa nội bộ ổn định, không tái dùng khi chỉ định bị vô hiệu |
| Định danh | `businessIdentifiers[]` | Mã tại từng nguồn, luôn kèm đơn vị cấp mã và loại mã |
| Định danh | `sourceSystem` | Nguồn tạo yêu cầu; không dùng tên người nhập để thay |
| Chống lặp | `submissionKey` | Khóa của cùng một lần gửi; phạm vi duy nhất theo nguồn đã thỏa thuận |
| Liên kết | `patientRef` | Người bệnh được xác nhận, gồm phạm vi định danh |
| Liên kết | `encounterRef` | Lượt khám làm ngữ cảnh; bắt buộc trước khi có hiệu lực trong bài |
| Liên kết | `appointmentRef` | Lịch hẹn nguồn nếu có; không thay `encounterRef` |
| Nhóm | `requestGroupId` | Nhóm nhập/chuyển giao nếu có; không mang vòng đời thay từng thành viên |
| Nội dung | `serviceCode`, `catalogVersion` | Mã dịch vụ và phiên bản danh mục tương ứng với đầu vào đã nhận |
| Nội dung | `quantity`, `unitCode` | Số lượng và đơn vị có định nghĩa; không suy từ số dòng hiển thị |
| Nguồn thẩm quyền | `decisionRef` | Tham chiếu opaque tới đầu vào từ vai trò có thẩm quyền; không chứa lời khuyên do hệ thống tự sinh |
| Trách nhiệm | `requesterRoleRef` | Vai trò chịu trách nhiệm tại thời điểm yêu cầu |
| Trách nhiệm | `requesterPartyRef`, `requesterOrgRef` | Cá nhân/tổ chức gắn với vai trò; xác nhận theo chính sách cơ sở |
| Thao tác | `enteredBy`, `createdAt` | Ai ghi nhận bản đầu và thời điểm máy chủ ghi nhận |
| Xác nhận | `confirmedBy`, `confirmedAt`, `authorityEvidenceRef` | Ai xác nhận có hiệu lực và căn cứ quyền hoặc ủy quyền |
| Tiếp nhận | `receivingUnitRef` | Đơn vị nhận theo tuyến chuyển giao đã cấu hình |
| Thời gian | `requestedAt`, `expectedWindow` | Thời điểm yêu cầu nguồn và khung dự kiến nếu đầu vào có; không đồng nhất thời điểm nhập |
| Vòng đời | `requestStatus`, `statusReason` | Trạng thái yêu cầu và lý do thay đổi có mã/diễn giải phù hợp |
| Đồng bộ | `recordVersion`, `lastEventId` | Phiên bản nội bộ, sự kiện gần nhất để phát hiện cập nhật cũ |
| Thay thế | `replacesOrderRef` | Chỉ định cũ được thay thế, nếu có quyết định thay thế đã được xác nhận |
| Đối chiếu | `fulfillmentRefs[]`, `resultRefs[]`, `chargeRefs[]` | Liên kết tới đối tượng xử lý, phiên bản kết quả, khoản phải thu; không chép trạng thái của chúng vào một cờ chung |

### Không chỉ ghi “bắt buộc: có/không”

Cần ghi rõ **bắt buộc ở bước nào**. Ví dụ bản nháp có thể thiếu đơn vị tiếp nhận, nhưng khi chuyển giao thì phải xác định đơn vị nhận. Nếu cho phép nháp chưa hoàn chỉnh, màn hình phải phân biệt rõ nháp với chỉ định có hiệu lực để nháp không xuất hiện trong hàng chờ tiếp nhận.

Đối với mỗi trường, đặc tả nên trả lời thêm:

1. Ai là nguồn có thẩm quyền cung cấp dữ liệu?
2. Khi dữ liệu nguồn đổi, chỉ định cũ giữ nguyên hay cập nhật có phiên bản?
3. Ai được xem hoặc sửa trường đó, ở trạng thái nào?
4. Có cần giữ giá trị tại thời điểm phát sinh để đối chiếu không?
5. Nếu không có dữ liệu, dùng trạng thái thiếu/chưa xác nhận nào thay vì bịa mặc định?

Không mặc định `requester` là người đăng nhập, `requestedAt` là thời điểm import hoặc đơn giá hiện hành là đơn giá đã thỏa thuận. Những mặc định này dễ làm bản ghi trông đầy đủ nhưng sai trách nhiệm hoặc sai lịch sử.

### 4.1. Ví dụ dữ liệu nội bộ

Ví dụ chỉ minh họa liên kết và trách nhiệm. Các mã dịch vụ không mang ý nghĩa chuyên môn; JSON không phải tài nguyên FHIR và không dùng như mẫu tích hợp thực tế.

```json
{
  "orderId": "CD-4201",
  "recordVersion": 2,
  "businessIdentifiers": [
    {"system": "HIS-GIA-LAP-A", "value": "YC-88701"}
  ],
  "sourceSystem": "HIS-GIA-LAP-A",
  "submissionKey": "SEND-88701-01",
  "patientRef": {"scope": "CS-A", "id": "NB-1042"},
  "encounterRef": {"scope": "CS-A", "id": "LK-3108"},
  "appointmentRef": "LH-2072",
  "requestGroupId": "NYC-7301",
  "service": {
    "serviceCode": "DV-MP-01",
    "catalogVersion": "DM-2026-10",
    "quantity": 1,
    "unitCode": "DON-VI-MO-PHONG"
  },
  "authority": {
    "decisionRef": "QD-OPAQUE-8801",
    "requesterRoleRef": "VT-YC-17",
    "requesterPartyRef": "NS-017",
    "requesterOrgRef": "DV-CHUYEN-MON-A",
    "authorityEvidenceRef": "UQ-071"
  },
  "entry": {
    "enteredBy": "TK-NHAP-08",
    "createdAt": "2026-10-12T09:05:00+07:00"
  },
  "confirmation": {
    "confirmedBy": "TK-XN-17",
    "confirmedAt": "2026-10-12T09:07:00+07:00"
  },
  "requestedAt": "2026-10-12T09:03:00+07:00",
  "receivingUnitRef": "DV-TIEP-NHAN-B",
  "requestStatus": "AUTHORIZED",
  "lastEventId": "EVT-9002"
}
```

Bản ghi cần qua kiểm tra tham chiếu thực tế mới chứng minh được `LK-3108` thuộc `NB-1042` và `UQ-071` cho phép thao tác tương ứng. Một JSON đủ trường chưa tự chứng minh các điều đó.

### 4.2. Nhiều loại thời điểm

Trong ví dụ, yêu cầu nguồn có lúc 09:03, hệ thống ghi nhận lúc 09:05 và việc xác nhận có hiệu lực lúc 09:07. Cần giữ cả ba để hiểu độ trễ và trách nhiệm. Nếu nguồn nhập bù sau gián đoạn, ghi rõ thời điểm sự kiện nguồn và thời điểm nhận dữ liệu, không sửa thời gian máy chủ để giả tạo việc hệ thống đã biết sớm hơn.

Chọn quy ước múi giờ thống nhất. Báo cáo phải ghi rõ dùng thời điểm phát sinh, tiếp nhận hay xác nhận. Hai báo cáo tính theo hai mốc khác nhau có thể khác số lượng dù cùng dữ liệu. Nếu nguồn không cung cấp thời điểm đáng tin cậy, giữ trạng thái “chưa xác định” thay vì thay bằng thời gian gửi rồi coi là sự thật lịch sử.

## 5. Vòng đời và quyền thay đổi

### 5.1. Tách trạng thái của các đối tượng

Một chỉ định có ít nhất bốn góc nhìn vận hành độc lập:

| Trục | Trả lời | Ví dụ trạng thái nội bộ |
|---|---|---|
| Yêu cầu | Yêu cầu còn hiệu lực không? | `DRAFT`, `AUTHORIZED`, `SUSPENDED`, `WITHDRAWN`, `CLOSED`, `VOIDED` |
| Xử lý của đơn vị nhận | Đơn vị đã nhận và xử lý công việc tới đâu? | Chưa nhận, đã nhận, đang xử lý, đã kết thúc, cần đối chiếu |
| Kết quả | Đầu ra đang ở phiên bản và trạng thái công bố nào? | Chưa có, bản nháp, đã phát hành v1, đã hiệu chỉnh v2 |
| Tài chính | Nghĩa vụ và dòng tiền đã được xác nhận tới đâu? | Chưa lập phải thu, đã lập, đã thu một phần, chờ hoàn, đã hoàn |

Đây là các nhãn giả định, không phải bộ trạng thái chuẩn áp dụng chung. Không dùng một trường `done=true` cho cả bốn trục.

Ví dụ `AUTHORIZED` chỉ nói yêu cầu đã được xác nhận có hiệu lực theo quy trình. Nó không chứng minh đơn vị đã nhận, đã có đầu ra hay đã thu tiền. Tương tự, tiền đã thu không cấp thẩm quyền tạo hoặc sửa yêu cầu. Nếu cơ sở có điều kiện chuyển giao phụ thuộc tài chính, đó phải là quy tắc riêng, có người phê duyệt và ngoại lệ rõ, không gộp nghĩa của trạng thái yêu cầu.

### 5.2. Chuyển trạng thái giả lập

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> AUTHORIZED: Nhận xác nhận hợp lệ
    DRAFT --> VOIDED: Ghi nhận nhầm và có xác nhận
    AUTHORIZED --> SUSPENDED: Có yêu cầu tạm dừng hợp lệ
    SUSPENDED --> AUTHORIZED: Có xác nhận tiếp tục hợp lệ
    AUTHORIZED --> WITHDRAWN: Xác nhận thu hồi và phối hợp đơn vị nhận
    SUSPENDED --> WITHDRAWN: Xác nhận thu hồi
    AUTHORIZED --> CLOSED: Đủ bằng chứng kết thúc theo quy tắc cơ sở
    AUTHORIZED --> VOIDED: Xác nhận bản ghi sai và đối chiếu liên quan
    VOIDED --> [*]
    WITHDRAWN --> [*]
    CLOSED --> [*]
```

Sơ đồ chỉ mô tả vòng đời bản ghi yêu cầu. Đầu vào “tạm dừng”, “tiếp tục”, “thu hồi” đến từ vai trò có thẩm quyền, không do BA hoặc thuật toán suy từ tình trạng người bệnh. Nhánh `VOIDED` khi đã có dữ liệu liên quan phải qua đối chiếu, không xóa những gì đã được ghi nhận ở đơn vị khác.

| Chuyển đổi | Điều kiện dữ liệu/quyền cần kiểm tra | Bằng chứng cần giữ |
|---|---|---|
| Nháp → có hiệu lực | Người bệnh khớp lượt; mã danh mục có phiên bản; đầu vào thẩm quyền và quyền xác nhận hợp lệ | Phiên bản được xác nhận, người xác nhận, thời điểm, căn cứ quyền |
| Có hiệu lực → tạm dừng | Có thông điệp hợp lệ; đúng phiên bản; xác định đơn vị đã nhận hay chưa | Lý do, nguồn thông điệp, yêu cầu chuyển tiếp và phản hồi |
| Có hiệu lực → thu hồi | Đúng người có quyền; đối chiếu trạng thái của đơn vị nhận; có quy tắc xử lý nếu đã phát sinh dữ liệu | Yêu cầu thu hồi, phản hồi từng bên, công việc tài chính/kết quả còn mở |
| Có hiệu lực → kết thúc | Đạt định nghĩa kết thúc đã được cơ sở phê duyệt | Tham chiếu bằng chứng kết thúc, các việc còn tồn nếu được phép |
| Bản ghi → vô hiệu do ghi nhầm | Xác nhận đây là bản ghi sai, không phải yêu cầu hợp lệ được thu hồi | Hồ sơ xác minh, người phê duyệt, liên kết thay thế nếu có, đối chiếu ảnh hưởng |

Phân biệt **đề nghị thu hồi đang chờ xử lý** với **đã thu hồi được xác nhận**. Có thể lưu đề nghị như một đối tượng công việc riêng, trong khi yêu cầu vẫn ở trạng thái cũ kèm cờ đang đối chiếu. Không hiển thị “đã hủy toàn bộ” khi chỉ mới gửi thông điệp mà đơn vị nhận chưa phản hồi.

Các trạng thái nội bộ trên cần có bảng ánh xạ nếu kết nối với chuẩn bên ngoài. Không mặc nhiên ánh xạ `CLOSED` thành mọi nghĩa “đã hoàn thành” ở các hệ thống khác. Trong FHIR R4, trạng thái hoạt động của bên thực hiện có thể được biểu diễn bằng đối tượng sự kiện hoặc `Task`, tách với trạng thái yêu cầu. `requisition` dùng gom các yêu cầu, còn `replaces` biểu thị quan hệ thay thế. [HL7 FHIR R4: ServiceRequest, Detailed Descriptions](https://hl7.org/fhir/R4/servicerequest-definitions.html)

### 5.3. Ma trận quyền phải có điều kiện

Ma trận dưới đây là ví dụ chính sách nội bộ của cơ sở giả lập:

| Vai trò | Xem | Nhập/sửa nháp | Xác nhận có hiệu lực | Đề nghị thay đổi sau xác nhận | Tài chính |
|---|---|---|---|---|---|
| Tiếp nhận | Thông tin định danh, liên kết và trạng thái cần cho nhiệm vụ | Chỉ phần được cấp quyền, không thay đầu vào chuyên môn | Không | Báo sai liên kết, chuyển xử lý | Không sửa phân bổ |
| Người nhập được ủy quyền | Nội dung trong phạm vi được giao | Có, theo bằng chứng ủy quyền | Không mặc định; chỉ khi có quyền riêng hợp lệ | Có thể gửi đề nghị theo phạm vi | Không mặc nhiên có quyền |
| Vai trò chịu trách nhiệm yêu cầu | Thông tin phục vụ yêu cầu được phân công | Theo phạm vi chức trách | Có khi quyền còn hiệu lực | Xác nhận theo quy trình và bằng chứng | Không tự đổi dòng tiền |
| Đơn vị tiếp nhận | Phần dữ liệu được phép cho yêu cầu đã giao | Không sửa chủ thể/người yêu cầu | Không | Phản hồi tiếp nhận, tình trạng đối chiếu | Chỉ thông tin cần thiết nếu được cấp |
| Thu ngân/đối soát | Mã chỉ định, mã dịch vụ, phân bổ và trạng thái liên quan | Không | Không | Gửi yêu cầu xử lý chênh lệch | Theo phân quyền tài chính |
| Kiểm soát dữ liệu/audit | Theo nhiệm vụ và phạm vi kiểm tra đã cấp | Không sửa lịch sử gốc | Không | Tạo hồ sơ xác minh | Đọc bằng chứng được phép |

Mỗi ô “có” vẫn cần kiểm tra cơ sở, đơn vị, quan hệ được phân công, thời hạn quyền, trạng thái bản ghi và mục đích truy cập. Chỉ có vai trò đúng tên chưa đủ. Tài khoản tích hợp cũng phải bị giới hạn nguồn, phạm vi dữ liệu và hành động, không được quyền ghi mọi người bệnh hoặc bỏ qua xác nhận.

Khi quyền của một người bị thu hồi, quyền thao tác mới thay đổi theo thời điểm có hiệu lực của chính sách. Lịch sử vẫn ghi người đó đã làm gì lúc còn quyền. Nếu phát hiện thao tác cũ không có thẩm quyền, tạo hồ sơ xử lý có kết luận và lưu vết; không sửa nhật ký cho giống một người khác đã thao tác.

## 6. Tính bất biến, sửa sai và phiên bản

### 6.1. Đừng cho sửa âm thầm sau khi có hiệu lực

Đối với mô hình của bài, các trường sau bị khóa sau xác nhận: người bệnh, lượt khám, mã dịch vụ, số lượng có ý nghĩa của yêu cầu, vai trò yêu cầu và tham chiếu đầu vào thẩm quyền. Nếu cần thay đổi, phải đi qua quy trình điều chỉnh hoặc tạo yêu cầu thay thế được cơ sở phê duyệt.

Tùy loại thay đổi, BA cần phân biệt:

- **Bổ sung dữ liệu vận hành:** ví dụ thêm mã tham chiếu của đơn vị nhận, không đổi nội dung yêu cầu. Có thể tạo phiên bản mới của cùng chỉ định, giữ phiên bản trước.
- **Sửa thông tin hiển thị của danh mục:** không làm đổi mã hoặc ý nghĩa đã xác nhận; lịch sử vẫn cần biết nhãn/phiên bản đã dùng.
- **Thay đổi làm đổi chủ thể hoặc nội dung có hiệu lực:** không xem như sửa lỗi chính tả. Cần quy trình có thẩm quyền, đối chiếu các bên liên quan và giữ quan hệ thay thế hoặc hiệu chỉnh.
- **Ghi nhầm từ đầu:** vô hiệu hóa có lý do theo quy trình, không xóa cứng để làm mất dấu.

Chính sách thực tế có thể cho phép một số điều chỉnh trên cùng bản ghi có phiên bản. Điều kiện chấp nhận là người xem lịch sử vẫn xác định được nội dung trước/sau, người phê duyệt và ảnh hưởng xuống hệ thống khác. Không mặc định mọi thay đổi đều cần yêu cầu mới, cũng không cho phép mọi thay đổi chỉ bằng thao tác “Sửa”.

### 6.2. Hai loại trùng cần xử lý khác nhau

**Trùng do gửi lại:** Nguồn gửi `SEND-88701-01` nhiều lần vì chưa nhận được phản hồi. Với cùng khóa và cùng nội dung, hệ thống trả lại `CD-4201`, không tạo thêm chỉ định hay khoản phải thu. Nếu cùng khóa nhưng nội dung khác, từ chối xử lý tự động và báo xung đột.

**Nghi trùng nghiệp vụ:** Hai khóa gửi khác nhau nhưng cùng người bệnh, lượt khám và mã dịch vụ. Hệ thống có thể đưa vào danh sách cần xác minh. Không tự kết luận chỉ định thứ hai là thừa. Có thể đó là yêu cầu độc lập hợp lệ; quyết định giữ, thu hồi hoặc thay thế phải đến từ người có thẩm quyền theo quy trình.

Tách số đo “thông điệp đã nhận” với “chỉ định duy nhất” và “yêu cầu nghi trùng”. Nếu báo cáo đếm số thông điệp làm số chỉ định, việc gửi lại sẽ làm tăng giả khối lượng và có nguy cơ tính tiền lặp.

### 6.3. Cập nhật đồng thời và thông điệp tới muộn

Ví dụ hai người cùng mở phiên bản 2. Người thứ nhất bổ sung mã tiếp nhận, tạo phiên bản 3. Người thứ hai gửi yêu cầu thu hồi dựa trên phiên bản 2. Hệ thống không ghi đè phiên bản 3; phải trả xung đột và yêu cầu đối chiếu lại theo quyền.

Một sự kiện “đã tiếp nhận” gửi đến sau sự kiện thu hồi không được tự làm yêu cầu có hiệu lực trở lại. Lưu thời điểm nguồn, thời điểm nhận, số phiên bản hoặc trình tự nguồn; chuyển trường hợp không thể xác định sang hàng đối chiếu. Cơ chế này là bảo vệ tính nhất quán dữ liệu, không phải cơ chế quyết định chuyên môn.

## 7. Lưu vết ba lớp

### 7.1. Lịch sử của bản ghi

Lịch sử trả lời: chỉ định đã có những phiên bản nào, trường nào thay đổi, giá trị trước/sau và lý do là gì? Phiên bản cũ vẫn cần truy xuất cho người có quyền. Không chỉ giữ `updatedBy` và `updatedAt`, vì hai trường đó mất thông tin các lần thay đổi trước.

### 7.2. Nguồn gốc và trách nhiệm

Nguồn gốc trả lời: phiên bản này dựa trên đầu vào nào, đến từ hệ thống nào, ai nhập, ai yêu cầu, ai xác nhận và bằng chứng ủy quyền nào đã được áp dụng? Nếu một nguồn bên ngoài gửi dữ liệu, giữ cả người/đơn vị nguồn và tài khoản dịch vụ tiếp nhận, không thay nguồn bằng tên tài khoản tích hợp.

FHIR `Provenance` mô tả hoạt động và các tác nhân liên quan đến việc tạo, sửa hoặc ký một phiên bản tài nguyên. Đây là điểm tham chiếu để thiết kế bằng chứng nguồn gốc, không thay cho chính sách thẩm quyền của cơ sở. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html)

### 7.3. Nhật ký truy cập và hành động

Nhật ký trả lời: ai đã xem, xuất, tạo, thay đổi hoặc cố thực hiện hành động bị từ chối, vào lúc nào, với kết quả gì? Dữ liệu log chỉ nên chứa các tham chiếu và chi tiết cần thiết. Không chép toàn bộ hồ sơ nhạy cảm vào log dễ truy cập.

FHIR `AuditEvent` phục vụ ghi nhận sự kiện cho mục đích audit, bao gồm thông tin tác nhân, thời điểm và kết quả. Nó có mục đích khác với bằng chứng nguồn gốc của một phiên bản dữ liệu. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

Bộ trường audit nội bộ có thể gồm:

```text
eventId, eventType, occurredAt, recordedAt,
actorAccount, actorRole, actingFor, authorityEvidenceRef,
orderId, orderVersionBefore, orderVersionAfter,
action, outcome, reasonCode, correlationId, sourceSystem.
```

`actingFor` không phải trường để người dùng tự chọn bất kỳ ai. Nó phải gắn với bằng chứng ủy quyền đã kiểm tra. Với thao tác bị từ chối, không tạo phiên bản nghiệp vụ thành công; vẫn lưu sự kiện từ chối trong phạm vi chính sách log.

Cơ sở giả lập sử dụng nhật ký chỉ ghi bổ sung và phân quyền riêng cho người xem log. Điều chỉnh log sai phải để lại dấu hiệu đính chính, không xóa dấu vết. Thời gian lưu, người được đọc và cơ chế bảo vệ log cần được cơ sở xác định theo nghĩa vụ thực tế; bài này không đặt ra một thời hạn pháp lý.

## 8. Sản phẩm mẫu: ghi nhận và đối chiếu một chỉ định

### 8.1. Dữ kiện đầu vào

Cơ sở giả lập `CS-A` đã xác nhận:

- Người bệnh `NB-1042`, hồ sơ `HS-1042`.
- Lịch hẹn cũ `LH-2071` được thay bằng `LH-2072`; chỉ `LH-2072` dẫn tới lượt `LK-3108` trong ca này.
- `LK-3108` thuộc `NB-1042` tại `CS-A` và đang cho phép ghi nhận yêu cầu theo quy trình nội bộ.
- Vai trò `VT-YC-17`, gắn với `NS-017` tại `DV-CHUYEN-MON-A`, đã cung cấp đầu vào `QD-OPAQUE-8801`. Nội dung chuyên môn không được mô tả hoặc đánh giá trong bài.
- `TK-NHAP-08` được phép nhập theo bằng chứng `UQ-071`; `TK-XN-17` có quyền xác nhận theo phạm vi được cơ sở phê duyệt.
- Dịch vụ giả lập `DV-MP-01`, số lượng 1, thuộc phiên bản danh mục `DM-2026-10`; đơn vị tiếp nhận là `DV-TIEP-NHAN-B`.
- Nguồn gửi có mã `YC-88701`, khóa gửi `SEND-88701-01`.

Các mốc thời gian giả lập dùng múi giờ `+07:00` trong ngày 12/10/2026.

### 8.2. Luồng ghi nhận đúng

| Mốc | Sự kiện | Kết quả dữ liệu mong đợi |
|---|---|---|
| 09:03 | Nguồn có đầu vào yêu cầu | Ghi `requestedAt`; chưa khẳng định hệ thống đích đã biết |
| 09:05 | Tài khoản nhập ghi nhận nháp | Tạo `CD-4201/v1`; lưu người nhập, nguồn, người yêu cầu riêng |
| 09:06 | Kiểm tra ngữ cảnh và quyền | Đối chiếu người bệnh/lượt, danh mục, phạm vi quyền, đầu vào opaque và bằng chứng |
| 09:07 | Nhận xác nhận hợp lệ | Tạo `CD-4201/v2`, trạng thái `AUTHORIZED`, lưu người và thời điểm xác nhận |
| 09:08 | Gửi sang đơn vị nhận | Lưu sự kiện gửi với `correlationId`; chưa tự ghi đã tiếp nhận |
| 09:09 | Đơn vị nhận phản hồi | Lưu mã tiếp nhận và trạng thái xử lý riêng; giữ nguyên quan hệ gốc |
| 09:10 | Nguồn gửi lại cùng khóa, cùng nội dung | Trả lại `CD-4201`, không tạo chỉ định thứ hai |

Khi người dùng xem `CD-4201`, giao diện cần cho thấy người bệnh và lượt khám để kiểm tra ngữ cảnh; người yêu cầu và người nhập để kiểm tra trách nhiệm; trạng thái yêu cầu và trạng thái tiếp nhận ở hai vị trí có nhãn rõ. Không cần cho mọi vai trò xem nội dung opaque hoặc toàn bộ hồ sơ để đạt mục tiêu này.

### 8.3. Nhánh tài chính độc lập

Để học đối chiếu liên kết, giả định bộ phận tài chính đã phê duyệt phân bổ mô phỏng sau. Đây không phải mức hưởng bảo hiểm, bảng giá hay điều kiện chi trả thực tế:

| Khoản | Người bệnh | Bên bảo hiểm giả lập | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ đã ghi nhận trong tình huống | 200.000 đồng | 300.000 đồng | 500.000 đồng |
| Đã thu | 200.000 đồng | 0 đồng | 200.000 đồng |
| Còn phải thu | 0 đồng | 300.000 đồng | 300.000 đồng |

Tổng nghĩa vụ bằng 500.000 đồng, bằng 200.000 đồng đã thu cộng 300.000 đồng còn phải thu. “Đã ghi nhận bên chịu tiền” và “đã nhận tiền” là hai dữ kiện khác nhau. Khi bên bảo hiểm mới chỉ được kỳ vọng chi trả, phải thể hiện là dự kiến/chờ xác nhận, không dùng nhãn “đã phê duyệt” của bảng trên.

Giả sử sau đó có yêu cầu thu hồi hợp lệ **trước khi đơn vị nhận ghi nhận phát sinh tính phí**, và chính sách giả lập xác nhận hoàn toàn bộ. Các bước tài chính vẫn độc lập:

1. Xác nhận thu hồi và phản hồi đơn vị nhận, giữ `CD-4201` trong lịch sử.
2. Lập điều chỉnh giảm nghĩa vụ người bệnh 200.000 đồng và bên bảo hiểm 300.000 đồng; không ghi đè dòng gốc.
3. Nghĩa vụ ròng trở về 0 đồng; khoản phải thu bảo hiểm ròng là 0 đồng, không tạo “hoàn bảo hiểm” vì chưa thu khoản đó.
4. Tạo khoản phải hoàn người bệnh 200.000 đồng. Khi mới lập yêu cầu hoàn, trạng thái vẫn là chờ hoàn, tiền cơ sở đang giữ chưa tự biến mất.
5. Chỉ khi có bằng chứng chi hoàn 200.000 đồng mới ghi nhận đã hoàn. Dòng tiền ròng của ca này sau hoàn là 200.000 − 200.000 = 0 đồng.

Nếu đã phát sinh phần tính phí, dữ kiện trên không còn đủ để tính hoàn. Hệ thống chuyển sang đối chiếu theo chính sách được phê duyệt, không suy “thu hồi yêu cầu thì hoàn toàn bộ”. Những ca khác trong module không được cộng dồn vào ca độc lập này.

### 8.4. Bốn ngoại lệ về liên kết

**Ngoại lệ A: chọn nhầm lượt.** Người nhập đang mở `NB-1042` nhưng chọn `LK-9999` thuộc `NB-2099`. Hệ thống chặn trước khi có hiệu lực, không đổi người bệnh cho khớp lượt. Lưu sự kiện lỗi phù hợp và cho người dùng chọn lại trong phạm vi được phép. Nếu chỉ phát hiện sau khi đã chuyển giao, tạo hồ sơ xác minh và phối hợp các hệ thống liên quan; không tự sửa khóa trên bản ghi đã phát hành.

**Ngoại lệ B: phát hiện hai hồ sơ có thể cùng người.** `NB-1042` và `NB-7788` được đưa vào quy trình rà soát trùng. Chừng nào chưa có kết luận/phê duyệt, không tự chuyển chỉ định từ người này sang người kia. Sau hợp nhất đã được phép, giữ định danh gốc, hồ sơ phê duyệt và ánh xạ sang định danh còn hiệu lực. Việc hiển thị theo người bệnh chuẩn hóa phải phân biệt với việc viết lại lịch sử. Kết quả, phải thu và sự kiện tích hợp cần được đối chiếu riêng để tránh nhân đôi hoặc mất liên kết.

**Ngoại lệ C: kết quả có phiên bản hiệu chỉnh.** Trong một nhánh độc lập không thu hồi yêu cầu, `CD-4201` được liên kết với `KQ-5101/v1`; sau đó có phiên bản `v2` được phát hành bởi vai trò có thẩm quyền. Hệ thống giữ liên kết tới cả hai phiên bản, quan hệ thay thế/hiệu chỉnh và trạng thái công bố theo quyền. Không tạo chỉ định mới hoặc tính tiền mới chỉ vì xuất hiện phiên bản kết quả mới. Nội dung hiệu chỉnh là đầu vào opaque; bài chỉ xử lý phiên bản và truy vết.

**Ngoại lệ D: quyền yêu cầu không phù hợp.** Tài khoản nhập có quyền tạo nháp nhưng bằng chứng `UQ-071` không bao phủ hành động xác nhận. Nháp có thể được giữ theo chính sách nhưng không được chuyển thành có hiệu lực. Không mượn danh người khác hoặc lấy việc đã thu tiền làm điều kiện thay thế quyền. Ghi nhận từ chối và chuyển đúng vai trò xử lý.

### 8.5. Điểm thiết kế và tiêu chí nghiệm thu của ca

Sản phẩm bàn giao của ca là bộ quy tắc và tiêu chí dưới đây, đi cùng bản ghi `CD-4201/v2` ở mục 4.1 và nhật ký chuyển giao ở mục 8.2. Bốn lựa chọn thiết kế cần bảo vệ khi rà soát:

1. **Kiểm tra cả mã và phạm vi định danh:** vì cùng chuỗi mã có thể xuất hiện ở hai cơ sở, chỉ kiểm tra mã sẽ cho phép liên kết nhầm người bệnh/lượt mà giao diện vẫn có vẻ hợp lệ.
2. **Tách người nhập, người yêu cầu và người xác nhận:** vì thao tác nhập hộ hoặc import chỉ chứng minh dữ liệu được ghi nhận, không chứng minh ai chịu trách nhiệm hoặc có quyền làm yêu cầu có hiệu lực.
3. **Tách bốn trục trạng thái và giữ liên kết tài chính:** vì xác nhận yêu cầu, nhận việc, phát hành kết quả và thu/hoàn tiền xảy ra độc lập; một cờ chung sẽ che nợ bảo hiểm hoặc hoàn tiền đang chờ.
4. **Giữ phiên bản và khóa gửi theo nguồn:** vì khi gửi lại, hiệu chỉnh hoặc có phản hồi tới muộn, hệ thống cần phân biệt sự kiện mới với việc lặp thông điệp và vẫn truy ra nội dung đã chuyển cho bên nhận.

| Điểm thiết kế | Tiêu chí có thể quan sát |
|---|---|
| Định danh đúng phạm vi | Hai mã `NB-1042` ở hai phạm vi không bị coi tự động là một người |
| Nhất quán người bệnh/lượt | Ca `NB-1042` + `LK-9999` bị chặn; không có chỉ định có hiệu lực sai liên kết |
| Tách người nhập/người yêu cầu | Lịch sử của `CD-4201/v2` thể hiện cả hai cùng người xác nhận và bằng chứng |
| Chống gửi lặp | Gửi lại `SEND-88701-01` cùng nội dung chỉ trả một `orderId`; không phát sinh thêm dòng phải thu |
| Xung đột cùng khóa | Gửi lại cùng khóa nhưng đổi người bệnh bị báo xung đột, không ghi đè |
| Trạng thái độc lập | Lúc 09:08, giao diện phân biệt “đã gửi” với “đơn vị nhận đã tiếp nhận” |
| Đối chiếu tiền | Sau hoàn đã xác nhận, nghĩa vụ ròng và tiền ròng đều 0; chứng từ gốc vẫn truy vết được |
| Phiên bản kết quả | Từ yêu cầu có thể truy ra v1 và v2 theo quyền, không làm mất liên kết lịch sử |
| Truy cập tối thiểu | Thu ngân được đối chiếu tiền nhưng không vì thế được xem mọi nội dung hồ sơ |

Các tiêu chí nghiệm thu mẫu theo **Given–When–Then** giúp kiểm thử được cả luồng chính và ngoại lệ:

| Mã | Given: điều kiện đã có | When: sự kiện kiểm thử | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Nháp `CD-4201/v1`; `LK-3108` thuộc `NB-1042`; danh mục và quyền xác nhận hợp lệ | `TK-XN-17` xác nhận đúng phiên bản | Có `v2/AUTHORIZED`, lưu tác nhân và bằng chứng; chưa tự ghi đơn vị nhận đã tiếp nhận hoặc đã có kết quả |
| AC-02 | `SEND-88701-01` đã tạo `CD-4201` cho nguồn đã xác định | Nhận lại cùng khóa và cùng nội dung | Trả mã cũ, lưu lần nhận để đối chiếu; số chỉ định duy nhất và dòng phải thu không tăng |
| AC-03 | Ngữ cảnh `NB-1042` nhưng lượt chọn `LK-9999` thuộc `NB-2099` | Đề nghị xác nhận có hiệu lực | Từ chối chuyển trạng thái, không tự đổi người bệnh; lưu lý do và tham chiếu lỗi cần thiết, không sao chép toàn hồ sơ vào log |
| AC-04 | Nhánh 8.3 đã xác nhận thu hồi, giảm nghĩa vụ về 0 và lập phải hoàn 200.000 đồng | Chưa có bằng chứng chi hoàn | Hiển thị chờ hoàn 200.000 đồng; tiền ròng vẫn 200.000 đồng; chỉ chuyển đã hoàn khi có chứng từ chi hợp lệ |
| AC-05 | Nhánh 8.4C không thu hồi, đã có `KQ-5101/v1` | Vai trò có quyền phát hành `v2` theo đầu vào hiệu chỉnh | Giữ cả hai liên kết phiên bản và quyền công bố; không tự sinh chỉ định hoặc khoản phải thu mới |

Khi kết thúc luồng chính tại 09:10, gói đối chiếu có một chỉ định duy nhất `CD-4201`, lịch sử nháp/xác nhận, mã tương quan của lần gửi, bằng chứng đơn vị nhận phản hồi và dấu vết lần gửi lặp. Nếu đi theo nhánh thu hồi/hoàn ở mục 8.3, gói đó bổ sung xác nhận thu hồi, các dòng giảm nghĩa vụ và chứng từ chi hoàn; không đưa dữ kiện kết quả của nhánh độc lập 8.4C vào để giả định cùng xảy ra.

## 9. Hợp đồng đối chiếu giữa các hệ thống

Trước khi tích hợp, BA cần thống nhất bản ghi nào là nguồn của từng phần dữ liệu. Ví dụ trong mô hình giả lập, hệ thống tiếp nhận quản lý lượt khám, hệ thống ghi nhận yêu cầu quản lý chỉ định, đơn vị nhận quản lý trạng thái xử lý của mình, bộ phận kết quả quản lý phiên bản đầu ra và tài chính quản lý chứng từ tiền. Không hệ thống nào được tự sửa toàn bộ các đối tượng chỉ vì nó đang hiển thị màn hình tổng hợp.

Một gói đối chiếu nên cung cấp được:

- Mã chỉ định nội bộ và mã nguồn có phạm vi cấp mã.
- Người bệnh, lượt khám và nhóm yêu cầu nếu có.
- Người yêu cầu, đơn vị, bằng chứng xác nhận và phiên bản yêu cầu đã chuyển.
- Mã thông điệp, mã tương quan, khóa chống gửi lặp và kết quả tiếp nhận.
- Mã công việc của đơn vị nhận, không thay bằng mã lịch hẹn.
- Tham chiếu phiên bản kết quả và mức công bố được phép.
- Dòng phải thu, phân bổ bên chịu tiền, chứng từ thu/hoàn hoặc tình trạng chờ đối chiếu.
- Các sự kiện bị từ chối, tới muộn hoặc cần xác minh mà không bị che bởi trạng thái tổng hợp.

Đặc tả lỗi cần nói rõ **thao tác nào chưa thành công và dữ liệu nào đã tồn tại**. Ví dụ: “Chỉ định đã lưu; chuyển giao chưa được xác nhận” khác “Không tạo được chỉ định”. Nếu thông báo chung “thất bại”, người dùng có thể tạo lại yêu cầu và làm phát sinh bản trùng.

Với yêu cầu nhập từ bên ngoài không có lượt nội bộ, mô hình này đưa vào khu vực chờ đối chiếu, chưa cho có hiệu lực. Nếu cơ sở thực tế chấp nhận loại yêu cầu đó, phải bổ sung loại ngữ cảnh, người chịu trách nhiệm xác nhận và quy tắc tham chiếu riêng. Không tạo một lượt khám giả chỉ để vượt điều kiện bắt buộc.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả vận hành | Cách làm rõ trong đặc tả |
|---|---|---|
| Dùng mã hồ sơ làm mã mọi lượt và chỉ định | Không biết yêu cầu nào thuộc lần tiếp nhận nào | Tách `patientRef`, `encounterRef`, `orderId`; kiểm tra người bệnh của lượt trước khi xác nhận |
| Chỉ lưu tên người bệnh hoặc tên người yêu cầu | Trùng tên, đổi tên, không đối chiếu được nguồn | Dùng tham chiếu ổn định có phạm vi, giữ nhãn lịch sử khi cần |
| Dùng `createdBy` làm người yêu cầu | Sai trách nhiệm khi nhập hộ hoặc import | Lưu riêng `enteredBy`, `requesterRoleRef`, `confirmedBy` và bằng chứng quyền; không tự gán từ tài khoản đăng nhập |
| Coi có lịch hẹn là có chỉ định | Tự tạo khối lượng và nghĩa vụ không có căn cứ | Yêu cầu đầu vào và bước xác nhận riêng |
| Một cờ hoàn tất cho yêu cầu, kết quả và tiền | Báo cáo che phần việc còn tồn | Tách bốn trục trạng thái; kiểm thử ca đã có hiệu lực nhưng chưa nhận việc và còn phải thu bảo hiểm |
| Sửa trực tiếp người bệnh/lượt sau chuyển giao | Kết quả và tiền có thể vẫn trỏ quan hệ cũ | Quy trình điều chỉnh có thẩm quyền, phiên bản và đối chiếu |
| Hủy nhóm là xóa mọi thành viên | Mất lịch sử và ảnh hưởng yêu cầu không thuộc phạm vi hủy | Mỗi thành viên có vòng đời; thao tác nhóm trả kết quả từng thành viên |
| Tự bỏ bản nghi trùng nghiệp vụ | Có thể làm mất một yêu cầu độc lập hợp lệ | Chỉ tự chống gửi lặp; nghi trùng cần xác minh |
| Có kết quả mới thì ghi đè kết quả cũ | Không truy ra phiên bản đã công bố | Liên kết theo phiên bản, giữ quan hệ hiệu chỉnh |
| Thu hồi yêu cầu là tự hoàn tiền | Lệch chứng từ, hoàn nhầm bên chưa trả | Tách xác nhận thu hồi, giảm nghĩa vụ và chi hoàn |
| Ghi toàn bộ nội dung nhạy cảm vào audit | Mở thêm một nơi lộ dữ liệu | Chỉ lưu dữ kiện cần, tham chiếu có bảo vệ và phân quyền riêng |

## Bài thực hành

Các bài sau chỉ yêu cầu đặc tả dữ liệu và vận hành, không yêu cầu quyết định chuyên môn.

### Bài 1: phân vai trong bản ghi

Dữ kiện: `TK-NHAP-22` nhập đầu vào `QD-OPAQUE-91` của vai trò `VT-YC-04`; `TK-XN-04` xác nhận trong phạm vi `CS-A`; `DV-NHAN-03` phản hồi tiếp nhận bằng mã `TN-501`. Người bệnh là `NB-600`, lượt `LK-700` đã được xác nhận thuộc người này.

Hãy liệt kê ít nhất tám trường cần lưu để người kiểm tra biết: ai là chủ thể, ngữ cảnh nào, ai yêu cầu, ai nhập, ai xác nhận và ai tiếp nhận. Viết thêm điều kiện để ngăn tài khoản nhập tự trở thành người yêu cầu.

### Bài 2: xử lý gửi lại và nghi trùng

Nguồn gửi hai lần cùng khóa `SEND-991` và cùng nội dung cho `CD-991`. Sau đó có một thông điệp khác khóa `SEND-992`, cùng người bệnh, lượt và mã dịch vụ nhưng tham chiếu đầu vào khác.

Hãy xác định trường hợp nào được tự xử lý bằng chống gửi lặp; trường hợp nào cần xác minh nghiệp vụ; các bản ghi audit và số đo báo cáo nào phải phân biệt. Không tự kết luận yêu cầu nào nên được thực hiện.

### Bài 3: các trục trạng thái không đồng bộ

Yêu cầu đã có hiệu lực, đơn vị nhận chưa phản hồi, người bệnh đã nộp 120.000 đồng. Bên bảo hiểm giả lập mới được kỳ vọng chi trả 180.000 đồng nhưng chưa có xác nhận phân bổ.

Hãy đề xuất các nhãn trạng thái và trường tiền phù hợp. Giải thích vì sao không thể gán “đã hoàn tất” hoặc “đã được bảo hiểm duyệt” chỉ từ dữ kiện đã nộp tiền. Nếu có đề nghị thu hồi, liệt kê dữ kiện còn thiếu để xác định điều chỉnh và hoàn tiền, không tự tính mức hoàn.

### Bài 4: thiết kế đối chiếu khi thu hồi và có phản hồi muộn

Dữ kiện độc lập với ca mẫu: `CD-780/v4` thuộc `NB-780`, lượt `LK-780` đã được xác nhận đúng người bệnh. Các bằng chứng thẩm quyền và đối chiếu đơn vị nhận đều hợp lệ. Phân bổ giả lập đã được duyệt là 360.000 đồng: người bệnh chịu 144.000 đồng, đã nộp đủ; bảo hiểm chịu 216.000 đồng, chưa trả. Chính sách giả lập cho hoàn toàn bộ khi thu hồi trước phát sinh tính phí, và ca này đã được xác nhận thỏa điều kiện.

Một xác nhận thu hồi hợp lệ tạo `v5/WITHDRAWN` và các dòng giảm nghĩa vụ. Ngay sau đó, tài khoản khác gửi bổ sung đơn vị nhận dựa trên `v4`; tiếp theo là thông điệp nguồn báo “đã tiếp nhận” có thời điểm phát sinh trước thu hồi nhưng đến hệ thống sau thu hồi. Chưa có chứng từ chi hoàn.

Yêu cầu đầu ra:

1. Lập bảng quyết định cho hai cập nhật đến sau, nêu dữ liệu được lưu, thao tác bị chặn và trạng thái yêu cầu cuối cùng; không xóa phản hồi nguồn.
2. Tính nghĩa vụ ròng, số còn phải thu bảo hiểm, số phải hoàn người bệnh và tiền ròng tại thời điểm này; tính lại tiền ròng khi sau đó có chứng từ hoàn đủ 144.000 đồng. Phân biệt giảm phải thu với hoàn một khoản đã nhận.
3. Chỉ ra bằng chứng thuộc lịch sử phiên bản, nguồn gốc/thẩm quyền và audit; đề xuất hai tiêu chí nghiệm thu để thu ngân đối chiếu được tiền nhưng không sửa chỉ định hoặc xem toàn bộ nội dung opaque.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho 4 bài thực hành</summary>

**Bài 1.** Bộ trường tối thiểu có thể gồm `patientRef={scope:CS-A,id:NB-600}`, `encounterRef={scope:CS-A,id:LK-700}`, `decisionRef=QD-OPAQUE-91`, `requesterRoleRef=VT-YC-04`, `enteredBy=TK-NHAP-22`, `confirmedBy=TK-XN-04`, `authorityEvidenceRef`, `receivingUnitRef=DV-NHAN-03` và mã tiếp nhận `TN-501` trong đối tượng xử lý được liên kết. Cần có thêm `orderId`, phiên bản và các thời điểm tương ứng để truy vết. Đề chưa cho mã bằng chứng quyền hoặc thời điểm, nên chỉ nêu trường và yêu cầu xác minh, không bịa giá trị. Khi xác nhận, đối chiếu `LK-700` thuộc `NB-600` tại `CS-A`, quyền của `TK-XN-04` còn hiệu lực và phạm vi bằng chứng phù hợp. `enteredBy` ghi người nhập thực tế, không dùng làm giá trị mặc định của `requesterRoleRef`; nếu một người kiêm nhiều vai trò, vẫn phải có quan hệ vai trò và căn cứ quyền riêng. Nhờ vậy nhập hộ không trở thành giả mạo trách nhiệm.

**Bài 2.** Hai lần nhận `SEND-991` trong cùng phạm vi nguồn và cùng nội dung là gửi lại của một lần gửi: trả `CD-991`, không sinh bản nghiệp vụ hoặc dòng tiền mới. `SEND-992` có đầu vào khác nên phải được xử lý riêng và gắn trường hợp nghi trùng để vai trò có quyền xác minh; không tự gộp, hủy hoặc khẳng định có thể thực hiện. Lưu riêng `eventId`, nguồn, khóa gửi, mã tương quan, kết quả xử lý và mã chỉ định liên quan cho từng lần nhận. Với dữ kiện đề bài, có ba lần nhận thông điệp, hai khóa gửi và ít nhất một chỉ định xác định là `CD-991`; số chỉ định có hiệu lực cuối cùng chưa kết luận được nếu chưa biết kết quả xác minh `SEND-992`. Báo cáo cần tách số lần nhận, số bản duy nhất, số đang nghi trùng và số có hiệu lực vì chúng đo các sự kiện khác nhau.

**Bài 3.** Trục yêu cầu có thể là `AUTHORIZED`; tiếp nhận là “chưa có phản hồi”; kết quả là “chưa đủ dữ kiện xác nhận có kết quả”, không suy nhãn “đã phát hành”. Tài chính ghi đã thu người bệnh 120.000 đồng và phần kỳ vọng bảo hiểm 180.000 đồng ở trạng thái chờ xác nhận, không cộng thành nghĩa vụ 300.000 đồng đã được duyệt. Chưa đủ dữ liệu để kết luận phải thu ròng của từng bên. Khi có đề nghị thu hồi, cần quyền và xác nhận thu hồi, phản hồi đơn vị nhận, phần đã phát sinh tính phí, phân bổ nghĩa vụ đã duyệt, chính sách giảm/hoàn, các chứng từ đã thu và người nhận tiền hoàn hợp lệ. Có thu tiền chỉ chứng minh một giao dịch tiền đã xảy ra, không chứng minh yêu cầu đã kết thúc hay bảo hiểm đã chấp nhận.

**Bài 4.** Bảng xử lý hai cập nhật:

| Cập nhật | Xử lý và bằng chứng giữ lại | Trạng thái cuối |
|---|---|---|
| Bổ sung đơn vị nhận dựa trên `v4` trong khi hiện tại là `v5` | Trả xung đột phiên bản, không ghi đè `v5`; giữ audit lần thao tác và yêu cầu người có quyền đối chiếu lại phiên bản mới | `WITHDRAWN` |
| Phản hồi “đã tiếp nhận” tới muộn | Lưu sự kiện, thời điểm nguồn và thời điểm nhận, mã tương quan, đánh dấu cần đối chiếu theo trình tự; không tự đảo ngược quyết định thu hồi | `WITHDRAWN`, trục tiếp nhận ghi nhận bằng chứng muộn/cần đối chiếu riêng |

Sau các dòng giảm: nghĩa vụ người bệnh `144.000 − 144.000 = 0`, bảo hiểm `216.000 − 216.000 = 0`; tổng nghĩa vụ ròng bằng 0, phải thu bảo hiểm bằng 0. Phải hoàn người bệnh là 144.000 đồng, đang chờ; tiền ròng vẫn là `144.000 − 0 = 144.000 đồng`. Khi có chứng từ chi hoàn đủ, phải hoàn còn 0 và tiền ròng `144.000 − 144.000 = 0 đồng`. Không hoàn cho bảo hiểm vì chưa nhận 216.000 đồng; đó là giảm khoản phải thu.

Lịch sử giữ `v4`, `v5`, thay đổi trạng thái và lý do. Bằng chứng nguồn gốc gắn `v5` với thông điệp thu hồi, người yêu cầu, người xác nhận và căn cứ quyền. Audit lưu hành động được phép, lần xung đột và truy cập/đối chiếu với tác nhân, thời gian, kết quả; log chỉ chứa tham chiếu cần thiết. Hai tiêu chí: (a) với vai trò thu ngân hợp lệ, khi mở đối chiếu `CD-780` thì đọc được phân bổ, chứng từ và số phải hoàn nhưng nội dung opaque ngoài phạm vi bị chặn, có audit; (b) khi thu ngân thử đổi người bệnh hoặc xác nhận yêu cầu thì bị từ chối, `v5` không đổi và sự kiện từ chối được lưu. Các kiểm tra này chứng minh quyền tài chính không kéo theo quyền nội dung hoặc quyền sửa yêu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ định cần vừa có `patientRef` vừa có `encounterRef` trong mô hình này?
2. Điều gì bị mất nếu chỉ lưu tài khoản nhập mà không lưu vai trò yêu cầu và bằng chứng xác nhận?
3. Thay đổi tên hiển thị của người yêu cầu có cho phép viết lại người chịu trách nhiệm lịch sử không?
4. Khi hồ sơ người bệnh được hợp nhất có phê duyệt, cần giữ bằng chứng gì để không làm mất nguồn gốc chỉ định?
5. Vì sao phản hồi đến muộn không được tự khôi phục hiệu lực của yêu cầu đã thu hồi?
6. Kết quả được hiệu chỉnh sang v2 có tự làm phát sinh chỉ định hoặc khoản phải thu mới không? Quy tắc nào còn cần xác nhận?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án cho 6 câu hỏi tự kiểm tra</summary>

1. `patientRef` xác định chủ thể, còn `encounterRef` xác định ngữ cảnh của lần tương tác. Một người có nhiều lượt nên chỉ biết người bệnh chưa đủ để gắn đúng yêu cầu; hệ thống phải kiểm tra hai tham chiếu nhất quán trong cùng phạm vi. Việc yêu cầu có lượt là ràng buộc của mô hình bài, không phải mọi hệ thống đều bắt buộc như vậy.
2. Chỉ lưu tài khoản nhập sẽ mất người chịu trách nhiệm đầu vào và bằng chứng cho phép xác nhận. Một tài khoản nhập hộ hoặc tài khoản tích hợp không tự chứng minh quyền của người yêu cầu; cần cả các tác nhân, nguồn và căn cứ quyền tại thời điểm thao tác.
3. Không. Tên hiển thị thay đổi không làm thay người đã chịu trách nhiệm trong quá khứ. Giữ tham chiếu ổn định và ảnh chụp ngữ cảnh cần thiết; thay đổi trách nhiệm có hiệu lực phải có quy trình và phiên bản, không sửa lịch sử cho trông giống tên hiện tại.
4. Giữ định danh nguồn/phạm vi ban đầu, hồ sơ xác minh và phê duyệt hợp nhất, ánh xạ sang định danh còn hiệu lực, tác nhân và thời điểm áp dụng. Đối chiếu liên kết lượt, chỉ định, kết quả và tiền để không nhân đôi; việc tìm theo định danh chuẩn hóa không có nghĩa được xóa quan hệ gốc.
5. Thời điểm nhận thông điệp không phải trình tự nghiệp vụ thực tế, và thông điệp tiếp nhận không có thẩm quyền tái kích hoạt yêu cầu. Giữ cả thời điểm nguồn/nhận và phiên bản để đối chiếu; một thay đổi hiệu lực mới chỉ được thực hiện bằng quy trình được phép.
6. Không tự phát sinh chỉ vì có `v2`. Cần giữ liên kết `v1 → v2`, căn cứ hiệu chỉnh, trạng thái công bố và quyền xem. Nếu có yêu cầu mới hoặc điều chỉnh phí, phải có căn cứ nghiệp vụ và thẩm quyền riêng đã xác nhận; quy tắc quản lý kết quả không thay cho chính sách tài chính.

</details>

## Checklist trước khi xuất bản

- [ ] Tách được người bệnh, hồ sơ, lịch hẹn, lượt, chỉ định, phiên bản kết quả và khoản phải thu bằng định danh/tham chiếu riêng.
- [ ] Quy tắc xác nhận kiểm tra `patientRef` khớp người bệnh của `encounterRef` trong đúng phạm vi, có ca sai liên kết bị chặn.
- [ ] `enteredBy`, vai trò/người yêu cầu, người xác nhận và đơn vị nhận không bị gộp; căn cứ quyền được kiểm tra theo thời điểm và hành động.
- [ ] Mã dịch vụ, phiên bản danh mục, số lượng và đơn vị có nguồn rõ; đầu vào chuyên môn chỉ được tham chiếu, không diễn giải để sinh lời khuyên.
- [ ] Có từ điển phân biệt trạng thái yêu cầu, xử lý, kết quả và tài chính; màn hình không dùng một cờ hoàn tất thay cả bốn.
- [ ] Mọi trường bị khóa sau xác nhận có quy trình sửa sai/thay thế; truy được phiên bản trước/sau, lý do và người phê duyệt.
- [ ] Kiểm thử gửi lại cùng khóa/cùng nội dung không tăng chỉ định hoặc dòng tiền; cùng khóa/khác nội dung bị báo xung đột.
- [ ] Ca nghi trùng nghiệp vụ và hợp nhất hồ sơ đều cần xác minh/phê duyệt; giữ định danh nguồn và ánh xạ, không tự viết lại lịch sử.
- [ ] Cập nhật từ phiên bản cũ không ghi đè; phản hồi muộn được lưu và đối chiếu mà không tự khôi phục hiệu lực.
- [ ] Truy được lịch sử bản ghi, bằng chứng nguồn gốc và audit; log được phân quyền riêng, không sao chép toàn bộ nội dung nhạy cảm.
- [ ] Đối chiếu được từng bên chịu tiền, khoản thực thu, giảm nghĩa vụ và chi hoàn; ca chờ hoàn không bị báo đã hoàn hoặc hoàn cho bên chưa trả.
- [ ] Kết quả hiệu chỉnh giữ được liên kết các phiên bản và quyền công bố; không tự tạo yêu cầu/phí mới, tài liệu tham khảo dùng cùng phiên bản chuẩn.

## Tổng kết

Một chỉ định có thể truy vết được khi trả lời rõ: **cho ai, trong lượt nào, theo đầu vào của ai, ai ghi nhận, ai xác nhận, đang có hiệu lực ra sao và đã được đối chiếu với những đối tượng nào**. Chất lượng mô hình không nằm ở việc có nhiều trường mà ở việc mỗi trường có đúng nguồn, đúng quyền và giữ được lịch sử khi quy trình đổi nhánh.

Các sơ đồ, quy tắc khóa trường, tên trạng thái, ma trận quyền, hợp đồng đối chiếu và ví dụ tài chính trong bài là thiết kế minh họa của tình huống. Khi triển khai, chúng cần được các chủ sở hữu nghiệp vụ xác nhận, không suy là yêu cầu bắt buộc của chuẩn tham chiếu.

## Tài liệu tham khảo

- [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): cấu trúc tham chiếu của yêu cầu dịch vụ.
- [HL7 FHIR R4: ServiceRequest, Detailed Descriptions](https://hl7.org/fhir/R4/servicerequest-definitions.html): ngữ nghĩa của các phần tử.
- [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html): phạm vi lượt và ranh giới với lịch hẹn.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc và tác nhân tạo phiên bản.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): sự kiện audit.

Bài dùng đường dẫn cố định của R4 để giữ nhất quán ngữ nghĩa. Nếu hợp đồng tích hợp chọn phiên bản khác hoặc hồ sơ triển khai riêng, cần đối chiếu lại thay vì trộn các tên trường giữa phiên bản.

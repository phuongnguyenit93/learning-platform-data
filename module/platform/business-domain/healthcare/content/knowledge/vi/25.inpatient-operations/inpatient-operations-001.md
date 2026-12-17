# Đợt nội trú và quan hệ với lượt tiếp nhận hoặc lượt ngoại trú ban đầu

> **Trọng tâm bài học:** Thiết kế liên kết từ nguồn tiếp nhận đến đợt nội trú sao cho mỗi hồ sơ, lượt, chỉ định, kết quả và tài khoản vẫn truy vết được ngữ cảnh gốc. **Nguyên tắc cốt lõi:** Mở đợt mới chỉ tạo phạm vi quản lý hành chính đã được phê duyệt, không tự chuyển quyền truy cập, ghi nhận lại phí hay ghi đè lịch sử của nguồn.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt tiếp nhận, lượt ngoại trú, đợt nội trú và lượt nội trú.
- Vẽ quan hệ truy vết từ nguồn ban đầu đến đợt nội trú mà không biến trình tự thời gian thành quan hệ cha–con sai.
- Xác định dữ liệu được liên kết, được chụp phiên bản tại thời điểm bàn giao và được quản lý độc lập.
- Viết quy tắc chống mở đợt trùng, không ghi nhận phí hai lần, bảo toàn kết quả có sửa đổi và kiểm soát quyền theo vai trò.
- Đối chiếu số tiền thuộc người bệnh, bên bảo hiểm giả lập, khoản đã thu, khoản còn phải thu và khoản hoàn.

## 1. Phạm vi của bài

Một người bệnh có thể đi qua lịch hẹn, quầy tiếp nhận, lượt ngoại trú rồi phát sinh một đợt nội trú. Các bước có quan hệ nghiệp vụ nhưng không dùng chung một mã và không tự động xóa bỏ lịch sử của bước trước. Bài học tập trung vào cách BA xác định ranh giới đợt nội trú, liên kết nguồn tiếp nhận, bàn giao dữ liệu và đối chiếu viện phí giữa các ngữ cảnh đó.

Toàn bộ mã, thời điểm, dịch vụ và số tiền dưới đây là giả lập. Quyết định tiếp nhận nội trú, kết thúc đợt và những quyết định chuyên môn khác được coi là đầu vào đã được người có thẩm quyền phê duyệt; bài chỉ dùng mã tham chiếu của chúng. Không mô tả tiêu chí nhập viện, phân loại mức độ bệnh, chẩn đoán, chỉ định chuyên môn hoặc điều trị. Các quy tắc quyền truy cập và thanh toán là yêu cầu của hệ thống giả lập, không phải tư vấn pháp lý hay quy định bảo hiểm áp dụng ngoài thực tế.

## 2. Chốt nghĩa trước khi thiết kế mã đợt

### 2.1. Sáu đối tượng dễ bị nhập làm một

| Đối tượng | Câu hỏi nghiệp vụ mà đối tượng trả lời | Định danh ví dụ | Ranh giới cần giữ |
|---|---|---|---|
| Hồ sơ người bệnh | Đây là người nào trong hệ thống? | `PAT-SIM-025` | Có thể được nhiều lượt và nhiều đợt tham chiếu; không phải một lần sử dụng dịch vụ |
| Lịch hẹn | Đã đặt một khung thời gian cho hoạt động nào? | `APT-SIM-025` | Đặt chỗ theo kế hoạch; không chứng minh người bệnh đã đến hoặc đã phát sinh nội trú |
| Lượt tiếp nhận hành chính | Quầy đã ghi nhận lần đến và kiểm tra thông tin nào? | `INT-SIM-025` | Là phiếu nghiệp vụ nội bộ của ví dụ, không mặc định tương đương một Encounter riêng |
| Lượt ngoại trú | Tương tác ngoại trú nào thực sự được quản lý? | `ENC-OP-SIM-025` | Giữ lịch sử, trạng thái, dịch vụ và tài khoản của lượt ngoại trú |
| Đợt nội trú | Những hoạt động nội trú nào cùng thuộc một phạm vi quản lý hành chính? | `STAY-SIM-025` | Là hồ sơ đợt nội trú nội bộ, có nguồn phát sinh, vòng đời và trách nhiệm quản lý riêng |
| Lượt nội trú tổng | Tương tác nội trú tổng nào đại diện cho đợt trong mô hình này? | `ENC-IP-SIM-025` | Trong ví dụ có một lượt tổng cho một đợt; đây là lựa chọn mô hình, không phải quy tắc cho mọi cơ sở |

“Lượt tiếp nhận” có thể đang được một cơ sở dùng để gọi phiếu quầy, lượt khám hoặc toàn bộ lần đến. BA phải yêu cầu chủ nghiệp vụ thống nhất từ điển. Trong bài, `IntakeRecord` chỉ là phiếu hành chính. Nếu phần mềm thực tế đã tạo Encounter tại quầy, cần mô tả rõ nó là lượt độc lập hay một phần của lượt khác; không tự tạo thêm Encounter chỉ vì có một màn hình tiếp nhận.

Đợt nội trú không phải một bản sao hồ sơ người bệnh. Nó giữ tham chiếu người bệnh và ngữ cảnh của đợt, thay vì nhân bản toàn bộ lịch sử vào một hồ sơ mới. Một người có thể có nhiều đợt ở những thời kỳ khác nhau. Chuyển đơn vị nội bộ không mặc nhiên sinh một đợt mới; việc tách hay giữ đợt phải có quy tắc hành chính được duyệt.

### 2.2. Không mặc định “đợt nội trú = EpisodeOfCare”

HL7 FHIR R4 mô tả `EpisodeOfCare` là phạm vi theo dõi quan hệ trách nhiệm giữa người bệnh và tổ chức, có thể liên kết nhiều Encounter. Phạm vi đó có thể rộng hơn một lần nằm nội trú. Vì vậy, tên tiếng Việt “đợt” chưa đủ để ánh xạ tự động `STAY` sang tài nguyên này. [Tham khảo: HL7 FHIR R4 EpisodeOfCare](https://hl7.org/fhir/R4/episodeofcare.html).

Trong mô hình bài học:

- `InpatientStay` là thực thể nội bộ cho một đợt nội trú hành chính.
- `Encounter` nội trú tổng ghi nhận ngữ cảnh tương tác nội trú của đợt.
- `EpisodeOfCare` chỉ xuất hiện nếu triển khai có nhu cầu quản lý một phạm vi trách nhiệm rộng hơn và đã thống nhất ánh xạ.
- Các tên trạng thái viết hoa ở những phần sau là trạng thái nội bộ, không phải bộ mã FHIR.

FHIR R4 cho phép các mức tổng hợp Encounter khác nhau; `partOf` biểu diễn một Encounter thuộc Encounter khác. Lịch hẹn là đối tượng kế hoạch riêng. Vì vậy, một lượt ngoại trú diễn ra trước nội trú không đương nhiên là lượt con của nội trú. [Tham khảo: HL7 FHIR R4 Encounter, Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html).

## 3. Quan hệ với nguồn ban đầu

### 3.1. Bốn quan hệ phải được gọi đúng tên

| Quan hệ | Ý nghĩa trong ví dụ | Cách biểu diễn nội bộ | Điều không được suy ra |
|---|---|---|---|
| Cùng người bệnh | Hai lượt tham chiếu cùng danh tính đã được xác nhận | `patientRef` | Hai lượt là cùng một lần phục vụ |
| Phát sinh từ | Đợt nội trú được mở dựa trên nguồn hành chính đã xác nhận | `originLink` có loại nguồn | Mọi phí hoặc kết quả của nguồn đều chuyển sang nội trú |
| Là bộ phận của | Một lượt thành phần được chủ nghiệp vụ xác định nằm trong lượt tổng | `parentEncounterRef` | Mọi lượt có thời điểm sớm hơn đều là lượt cha |
| Bàn giao dữ liệu | Bên nhận đã nhận bộ thông tin có phiên bản cụ thể | `handoffRef` | Quyền xem toàn bộ hồ sơ đã được cấp cho mọi nhân viên bên nhận |

Ví dụ, `STAY-SIM-025` có nguồn `ENC-OP-SIM-025`, còn `ENC-IP-SIM-025` là lượt tổng của đợt mới. Hai Encounter vẫn có mã riêng. Phiếu tiếp nhận `INT-SIM-025` và lịch hẹn `APT-SIM-025` có thể được truy ngược qua nguồn, nhưng không trở thành đợt nội trú.

Không dùng tên, số phòng hoặc thời điểm gần nhau làm khóa liên kết. Hai người cùng tên có thể xuất hiện cùng ngày; một người có thể có nhiều lịch hẹn. Mỗi liên kết phải chứa định danh, hệ thống cấp mã và bằng chứng xác nhận nguồn.

### 3.2. Nguồn không nhất thiết là một lượt ngoại trú

Để kiểm tra thiết kế không phụ thuộc duy nhất vào đường đi từ ngoại trú, mô hình cho phép ba loại nguồn hành chính:

1. `OUTPATIENT_ENCOUNTER`: tham chiếu lượt ngoại trú có thật và mã xác nhận được phép mở đợt.
2. `INTAKE_RECORD`: tham chiếu phiếu tiếp nhận hợp lệ cùng xác nhận mở đợt đã có từ quy trình được phê duyệt.
3. `EXTERNAL_REFERENCE`: tham chiếu chứng từ nguồn của tổ chức khác, ghi rõ nơi cấp mã và tác vụ đối chiếu danh tính tại cơ sở nhận.

Đây là phân loại dữ liệu đầu vào, không phải các con đường hướng dẫn quyết định nhập viện. Với nguồn bên ngoài, một chuỗi ký tự trùng nhau không đủ để kết luận đó là cùng người hoặc cùng đợt tại hai tổ chức. Hệ thống giữ nguyên nguồn cấp mã và không mạo nhận quyền xem hồ sơ ở nơi khác.

Nếu thiếu nguồn hoặc chưa xác định đúng người bệnh, tạo một tác vụ đối soát hành chính theo quy trình của cơ sở; không đoán nguồn từ “lượt gần nhất”. Một kiểm soát dữ liệu trên phần mềm không phải chỉ dẫn từ chối hay trì hoãn chăm sóc.

## 4. Mô hình liên kết tối thiểu

```mermaid
flowchart LR
    P["Hồ sơ PAT-SIM-025"] --> A["Lịch hẹn APT-SIM-025"]
    P --> I["Phiếu tiếp nhận INT-SIM-025"]
    A -. kế hoạch liên quan .-> I
    I --> O["Lượt ngoại trú ENC-OP-SIM-025"]
    O -. nguồn phát sinh đã xác nhận .-> S["Đợt nội trú STAY-SIM-025"]
    P --> S
    D["Xác nhận đã phê duyệt APR-SIM-025"] --> S
    S --> E["Lượt nội trú tổng ENC-IP-SIM-025"]
    S --> H["Bàn giao HOF-SIM-025 phiên bản 1"]
    O --> AO["Tài khoản ACC-OP-SIM-025"]
    E --> AI["Tài khoản ACC-IP-SIM-025"]
```

Các mũi tên thể hiện quan hệ nghiệp vụ của ví dụ, không phải tên thuộc tính hoặc hướng tham chiếu bắt buộc trong FHIR. Đường nét đứt “nguồn phát sinh” không phải quan hệ Encounter `partOf`.

### 4.1. Dữ liệu đề xuất cho hồ sơ đợt

| Trường nội bộ | Ý nghĩa | Kiểm soát cần mô tả |
|---|---|---|
| `stayId` | Mã đợt ổn định | Không tái sử dụng sau khi hủy; có phạm vi cấp mã |
| `patientRef` | Hồ sơ người bệnh hiện hành | Lưu dấu vết nếu đã đối soát hoặc gộp hồ sơ |
| `originLinks[]` | Loại nguồn và mã nguồn | Xác định một nguồn chính; nguồn bổ sung có vai trò rõ ràng |
| `authorizationRef` | Tham chiếu xác nhận đã phê duyệt | Chỉ giữ dữ kiện hành chính cần thiết; không tự suy ra nội dung chuyên môn |
| `mainEncounterRef` | Lượt nội trú tổng | Kiểm tra cùng người bệnh, cùng cơ sở và đúng đợt |
| `administrativeStatus` | Trạng thái đợt nội bộ | Mỗi chuyển trạng thái có người thực hiện, thời điểm và lý do |
| `effectiveStart`, `effectiveEnd` | Khoảng hiệu lực thực tế đã xác nhận | Khác thời điểm nhập bản ghi; hiệu chỉnh có phiên bản |
| `createdAt`, `recordedAt` | Thời điểm tạo và ghi sự kiện | Không thay bằng giờ hiệu lực để che nhập muộn |
| `managingUnitRef` | Đơn vị đang quản lý đợt | Lưu lịch sử đơn vị; không ghi đè mất đơn vị trước |
| `handoffRefs[]` | Các gói bàn giao | Có phiên bản dữ liệu, bên gửi, bên nhận và xác nhận nhận |
| `accountRefs[]` | Tài khoản tài chính liên quan | Phân biệt tài khoản ngoại trú và nội trú trong ví dụ |
| `version` | Phiên bản hồ sơ đợt | Ngăn hai thao tác đồng thời ghi đè thay đổi của nhau |

Không dùng một trường `visitId` duy nhất cho cả nguồn ngoại trú và lượt nội trú. Màn hình hoặc tệp xuất dùng nhãn chung “mã lượt” phải chỉ rõ loại và hệ thống cấp mã. Nếu báo cáo cần chuỗi liên tục, tạo một nhóm truy vết, không thay tất cả mã bằng mã mới.

### 4.2. Ví dụ dữ liệu nghiệp vụ, không phải tài nguyên FHIR

```json
{
  "stayId": "STAY-SIM-025",
  "patientRef": "PAT-SIM-025",
  "originLinks": [
    {
      "sourceSystem": "SIM-FACILITY-A",
      "type": "OUTPATIENT_ENCOUNTER",
      "reference": "ENC-OP-SIM-025",
      "role": "PRIMARY"
    }
  ],
  "authorizationRef": "APR-SIM-025",
  "mainEncounterRef": "ENC-IP-SIM-025",
  "administrativeStatus": "ACTIVE",
  "effectiveStart": "2026-11-10T10:00:00+07:00",
  "recordedAt": "2026-11-10T10:03:00+07:00",
  "managingUnitRef": "UNIT-SIM-A",
  "handoffRefs": ["HOF-SIM-025:v1"],
  "accountRefs": ["ACC-IP-SIM-025"],
  "version": 1
}
```

Lượt ngoại trú có tài khoản riêng nên `ACC-OP-SIM-025` không được âm thầm thêm vào danh sách tài khoản thu tiền của đợt nội trú. Giao diện truy vết vẫn có thể hiển thị tài khoản ngoại trú dưới nhãn “tài khoản của nguồn”, với quyền xem phù hợp.

## 5. Mở đợt và bàn giao mà không mất lịch sử

### 5.1. Trình tự hành chính trong ví dụ

1. **Tra cứu nguồn.** Nhân viên được phân quyền mở đúng `ENC-OP-SIM-025`, xác minh `PAT-SIM-025` theo quy trình nhận diện đã được cơ sở phê duyệt.
2. **Kiểm tra xác nhận đầu vào.** Hệ thống nhận `APR-SIM-025` từ quy trình có thẩm quyền. Không phân tích nội dung để tự ra quyết định chuyên môn.
3. **Đối chiếu trùng.** Kiểm tra khóa yêu cầu và các đợt hiện hành có khả năng trùng để ngăn mở lặp. Trường hợp có nhiều đợt hợp lệ phải được xử lý theo quy tắc phạm vi tổ chức, không tự gộp.
4. **Tạo bộ liên kết.** Tạo `STAY-SIM-025`, liên kết `ENC-IP-SIM-025` và `ACC-IP-SIM-025`. Giữ `originLink` đến lượt ngoại trú.
5. **Chuẩn bị bàn giao.** Lập gói `HOF-SIM-025:v1` gồm mã người bệnh, đợt, nguồn, lượt nội trú, tài khoản liên quan và danh sách tham chiếu dữ liệu được phép chuyển.
6. **Xác nhận nhận.** Bên nhận ghi tài khoản người dùng, thời điểm nhận, phiên bản gói và các mục còn cần đối soát.
7. **Cập nhật vòng đời độc lập.** Lượt ngoại trú được kết thúc theo tác vụ của chính lượt đó; đợt nội trú được kích hoạt theo sự kiện hành chính đã xác nhận. Không dùng việc mở đợt để tự đánh dấu hoàn thành mọi việc của ngoại trú.

Nếu phần mềm tích hợp nhiều hệ thống, không giả định mọi bản ghi xuất hiện đồng thời. Trạng thái `LINK_PENDING` của tác vụ tích hợp phải chỉ ra thành phần còn thiếu, người xử lý và cách thử lại. Không tạo đợt thứ hai để “sửa nhanh” khi tài khoản của đợt thứ nhất chưa trả mã.

### 5.2. Cái gì liên kết, cái gì chụp phiên bản?

| Nhóm dữ liệu | Cách xử lý trong ví dụ | Lý do |
|---|---|---|
| Danh tính người bệnh | Liên kết hồ sơ hiện hành; lưu mã đã xác minh lúc bàn giao | Có thể cần đối soát hồ sơ trùng sau này |
| Mã nguồn, mã đợt, mã lượt | Tham chiếu ổn định có nơi cấp mã | Giữ nguồn gốc và tránh lẫn phạm vi |
| Trạng thái quyền lợi dùng cho dự toán | Lưu phiên bản hoặc thời điểm tra cứu, người xác nhận | Không lấy giá trị hiện tại để sửa ngầm căn cứ dự toán cũ |
| Danh sách chỉ định dịch vụ | Giữ mã chỉ định, lượt gốc, trạng thái và quy tắc tiếp nối | Không phát sinh lại chỉ định chỉ vì đổi ngữ cảnh hành chính |
| Tham chiếu kết quả | Lưu đối tượng, phiên bản đã bàn giao, trạng thái hiệu lực | Phân biệt bản đã nhận với bản được hiệu chỉnh sau đó |
| Phí, thu, hoàn và phân bổ | Giữ bút toán tại tài khoản gốc; chuyển chỉ qua chứng từ được duyệt | Không thu trùng và không mất khả năng giải trình |
| Đơn vị quản lý | Ghi sự kiện chuyển và thời gian hiệu lực | Báo cáo biết đơn vị chịu trách nhiệm tại từng thời đoạn |

Đối với chỉ định và kết quả, bài chỉ quản lý mã, trạng thái, phiên bản và quyền xem. Nội dung chuyên môn được giữ ngoài ví dụ. “Dùng lại tham chiếu” không đồng nghĩa xác nhận kết quả có giá trị cho một quyết định chuyên môn mới.

## 6. Các vòng đời phải tách nhau

Ví dụ dùng các trạng thái đợt nội trú nội bộ sau:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> READY: Đủ liên kết và xác nhận hành chính
    DRAFT --> CANCELLED: Hủy trước kích hoạt có lý do
    READY --> ACTIVE: Ghi nhận sự kiện bắt đầu đã xác nhận
    READY --> CANCELLED: Hủy trước kích hoạt có phê duyệt
    ACTIVE --> ENDED: Ghi nhận sự kiện kết thúc đã phê duyệt
    ENDED --> ARCHIVED: Hoàn tất lưu hồ sơ theo quy trình
```

Đây là mô hình minh họa, không phải quy trình quyết định bắt đầu hay kết thúc chăm sóc. Nếu một đợt đã kích hoạt bị ghi sai, dùng quy trình hiệu chỉnh có kiểm soát và dấu vết thay vì biến nó thành một đợt “chưa từng tồn tại”. Không dùng `CANCELLED` như nút xóa mọi phát sinh đã có.

Bên cạnh trạng thái đợt, cần các chiều trạng thái khác:

| Chiều | Ví dụ giá trị nội bộ | Vì sao phải tách |
|---|---|---|
| Lượt ngoại trú | `OPEN`, `FINISHED` | Có thể còn công việc hành chính cần đóng riêng |
| Bàn giao | `PREPARED`, `ACKNOWLEDGED`, `RECONCILIATION_REQUIRED` | Đợt có thể đã hiện diện nhưng một dữ liệu cần đối soát |
| Tài khoản | `OPEN`, `RECONCILING`, `SETTLED` | Kết thúc đợt không có nghĩa đã thu đủ tiền |
| Quyền lợi giả lập | `ESTIMATED`, `CONFIRMED`, `ADJUSTED` | Dự kiến thanh toán không đồng nghĩa bên bảo hiểm đã trả |
| Sự kiện hiệu chỉnh | `REQUESTED`, `APPROVED`, `APPLIED` | Sửa dữ liệu không được giả dạng sự kiện mở đợt mới |

Đóng tài khoản không phải điều kiện chuyên môn để kết thúc đợt trong bài. Ngược lại, đợt đã kết thúc không làm biến mất công nợ. Báo cáo phải trình bày cả hai trạng thái để bộ phận vận hành không hiểu nhầm.

## 7. Sản phẩm mẫu: từ ngoại trú sang một đợt nội trú

### 7.1. Dữ kiện đã xác nhận

Ngày giả lập `10/11/2026`, tại cơ sở `SIM-FACILITY-A`:

- `APT-SIM-025` là lịch hẹn của `PAT-SIM-025` lúc 08:00, múi giờ `+07:00`.
- `INT-SIM-025` ghi nhận tiếp nhận lúc 07:55; lượt ngoại trú thực tế là `ENC-OP-SIM-025`.
- Lúc 09:40, hệ thống nhận tham chiếu xác nhận đã phê duyệt `APR-SIM-025`. Nội dung và căn cứ chuyên môn không nằm trong bộ dữ liệu học tập.
- Sự kiện bắt đầu nội trú có hiệu lực lúc 10:00; nhân viên ghi nhận lúc 10:03.
- Đợt mới là `STAY-SIM-025`, lượt tổng `ENC-IP-SIM-025`, đơn vị quản lý `UNIT-SIM-A`.
- `HOF-SIM-025:v1` được đơn vị nhận xác nhận lúc 10:05. Lượt ngoại trú được nhân viên phụ trách kết thúc lúc 10:10 theo quy trình riêng.
- Tại một thời điểm kết thúc giả lập sau đó, quy trình có thẩm quyền cung cấp `END-APR-SIM-025`; kế toán vẫn có thể tiếp tục đối chiếu công nợ của đợt.

Khoảng thời gian lượt ngoại trú chưa hoàn tất tác vụ hành chính trong khi đợt nội trú đã bắt đầu là một trường hợp thử của mô hình. Nó không phải hướng dẫn cho phép tính trùng dịch vụ hoặc quy tắc áp dụng ở mọi cơ sở. Báo cáo dùng thời gian sự kiện phù hợp, không lấy giờ bấm “đóng lượt” để quyết định toàn bộ phân bổ phí.

### 7.2. Đối chiếu chỉ định và kết quả

Giả sử lượt ngoại trú có `ORD-OP-SIM-01` và đối tượng kết quả `RES-SIM-01:v1`. Gói bàn giao chỉ chứa tham chiếu và siêu dữ liệu được phép xem:

| Dữ kiện | Sau khi mở đợt nội trú |
|---|---|
| Chủ thể | Vẫn là `PAT-SIM-025` |
| Lượt phát sinh chỉ định | Vẫn là `ENC-OP-SIM-025` |
| Mã chỉ định | Vẫn là `ORD-OP-SIM-01` |
| Kết quả đã bàn giao | `RES-SIM-01:v1` nằm trong `HOF-SIM-025:v1` |
| Phí của dịch vụ ngoại trú | Giữ ở `ACC-OP-SIM-025`; không phát sinh thêm chỉ vì có liên kết nội trú |
| Màn hình nội trú | Có thể hiển thị tham chiếu nếu người xem đủ quyền, kèm nhãn nguồn ngoại trú |

Nếu sau đó có hiệu chỉnh đã được phê duyệt thành `RES-SIM-01:v2`, hệ thống giữ cả hai phiên bản và quan hệ thay thế. Lịch sử gói bàn giao vẫn cho thấy đã nhận `v1`; danh sách hiện hành phải cảnh báo có phiên bản mới và ghi nhận thông báo đến bên nhận có quyền. Không ghi đè `v1`, không chuyển nguồn sang nội trú và không tự thêm phí cho việc tạo phiên bản kết quả. Quy trình phê duyệt nội dung sửa nằm ngoài bài.

### 7.3. Ranh giới tài khoản và số tiền

Trong ví dụ, cơ sở chọn tách hai tài khoản. Đây là lựa chọn để kiểm chứng truy vết; nơi khác có thể tổ chức tài khoản khác nhưng vẫn phải chứng minh từng khoản được ghi nhận một lần. FHIR R4 `Account` hỗ trợ ngữ cảnh quản lý giá trị và bên chịu trách nhiệm; cách tính, phân bổ và đối chiếu chi tiết thuộc hệ thống tài chính. [Tham khảo: HL7 FHIR R4 Account](https://hl7.org/fhir/R4/account.html).

Các số tiền sau là VND, giả định không có thuế, chênh lệch làm tròn hoặc khoản thứ ba. Phân bổ là dữ liệu đã được phê duyệt trong bài, không suy ra từ một tỷ lệ bảo hiểm thực tế.

| Tài khoản | Phí gốc | Điều chỉnh giảm | Phí thuần | Người bệnh chịu | Bên bảo hiểm giả lập chịu |
|---|---:|---:|---:|---:|---:|
| `ACC-OP-SIM-025` | 600.000 | 0 | 600.000 | 200.000 | 400.000 |
| `ACC-IP-SIM-025` | 3.600.000 | 400.000 | 3.200.000 | 960.000 | 2.240.000 |
| Tổng hai ngữ cảnh | 4.200.000 | 400.000 | 3.800.000 | 1.160.000 | 2.640.000 |

Điều chỉnh giảm 400.000 ở nội trú thuộc dịch vụ hành chính mã `SVC-SIM-X` đã thu riêng rồi được phép hủy trước khi thực hiện. Phân bổ giả lập của riêng khoản này ban đầu là người bệnh chịu toàn bộ; vì vậy, nó không làm thay đổi phần bảo hiểm 2.240.000. Dữ kiện này phải được nêu rõ, không tùy ý chia khoản hủy theo tỷ lệ của tổng tài khoản.

### 7.4. Luồng thu và hoàn không được đếm trùng

- Ngoại trú: người bệnh đã trả 200.000; bên bảo hiểm đã trả 400.000. Tài khoản ngoại trú đủ 600.000.
- Nội trú: nhận tạm ứng 2.000.000 từ người bệnh, **chưa bao gồm** 400.000 thu riêng cho `SVC-SIM-X`.
- Khi hủy `SVC-SIM-X`, lập điều chỉnh giảm 400.000 tham chiếu phí gốc, đồng thời hoàn đúng 400.000 đã thu riêng. Trạng thái hủy dịch vụ, giảm phí và hoàn tiền được theo dõi riêng.
- Khi chốt phần người bệnh chịu 960.000 của nội trú, sử dụng 960.000 từ tạm ứng và hoàn phần tạm ứng dư 1.040.000. Đây là khoản hoàn khác với hoàn dịch vụ 400.000.
- Bên bảo hiểm trả 1.500.000 cho nội trú; còn phải thu 740.000. Không tự chuyển công nợ này sang người bệnh chỉ vì chưa nhận tiền.

```text
Phí nội trú thuần = 3.600.000 - 400.000 = 3.200.000
Phân bổ nội trú = 960.000 + 2.240.000 = 3.200.000
Tạm ứng dư = 2.000.000 - 960.000 = 1.040.000
Còn phải thu bảo hiểm nội trú = 2.240.000 - 1.500.000 = 740.000

Thu từ người bệnh nội trú trước hoàn = 2.000.000 + 400.000 = 2.400.000
Hoàn người bệnh nội trú = 400.000 + 1.040.000 = 1.440.000
Tiền cơ sở giữ từ người bệnh nội trú = 2.400.000 - 1.440.000 = 960.000

Tiền thực giữ toàn ca = 600.000 + 960.000 + 1.500.000 = 3.060.000
Tiền thực giữ + công nợ = 3.060.000 + 740.000 = 3.800.000
```

Tạm ứng không tự trở thành doanh thu hay một khoản phí mới. Phí thuần, nghĩa vụ từng bên và tiền thực nhận là ba tập số liệu khác nhau. Báo cáo tổng có thể gộp để xem chuỗi liên quan nhưng không cộng lại phí ngoại trú vào nội trú. Mỗi dòng tài chính phải giữ mã khoản phí, tài khoản, chứng từ thu/hoàn, chứng từ điều chỉnh và nguồn phê duyệt liên quan.

### 7.5. Bộ đầu ra đối chiếu đầu-cuối

Sau khi đã nhận sự kiện kết thúc `END-APR-SIM-025` và ghi nhận các khoản thu/hoàn ở mục 7.4, bản tổng hợp hành chính phải có các kết quả dưới đây. Đây là đầu ra kỳ vọng của ca giả lập, không phải dữ liệu trích từ hệ thống thực tế.

| Thành phần đầu ra | Giá trị và bằng chứng phải giữ |
|---|---|
| Chuỗi nguồn | `APT-SIM-025` → `INT-SIM-025` → `ENC-OP-SIM-025`; nguồn chính của `STAY-SIM-025` là lượt ngoại trú, kèm `APR-SIM-025` |
| Đợt và lượt nội trú | `STAY-SIM-025` liên kết lượt tổng `ENC-IP-SIM-025`; không biến lượt ngoại trú thành lượt con chỉ vì diễn ra trước |
| Vòng đời | Ngoại trú `FINISHED`, đợt `ENDED`; tài khoản ngoại trú `SETTLED`, tài khoản nội trú `RECONCILING` vì còn phải thu bảo hiểm 740.000 |
| Bàn giao | `HOF-SIM-025:v1`, bên nhận đã xác nhận 10:05, giữ tham chiếu `RES-SIM-01:v1` và nguồn chỉ định `ORD-OP-SIM-01` |
| Nghĩa vụ và tiền | Tổng phí thuần 3.800.000 = người bệnh 1.160.000 + bảo hiểm 2.640.000; tiền thực giữ 3.060.000 + phải thu 740.000 = 3.800.000 |
| Chứng từ hoàn | Tách hoàn dịch vụ 400.000 với hoàn dư tạm ứng 1.040.000; mỗi khoản có tham chiếu thu gốc, phê duyệt và bằng chứng chi tiền riêng |

Các quyết định thiết kế chính:

1. **Giữ nguồn thay vì đổi mã lượt:** đối chiếu được chỉ định và phí gốc; tránh biến 600.000 ngoại trú thành một khoản thu nội trú mới.
2. **Tách trạng thái đợt và tài khoản:** ghi nhận đúng sự kiện kết thúc đã được phê duyệt mà vẫn giữ công nợ 740.000 cho bộ phận đối soát, không đặt điều kiện chuyên môn từ tình trạng tiền.
3. **Chụp đúng phiên bản bàn giao:** chứng minh bên nhận đã nhận `v1`; nếu nhánh hiệu chỉnh tạo `v2` được kích hoạt, giữ lịch sử cũ, hiển thị bản hiện hành theo quyền và theo dõi xác nhận nhận thông báo mới.
4. **Liên kết hoàn tiền đến khoản thu cụ thể:** tách khoản hủy khỏi tạm ứng giúp ngăn vừa hoàn 400.000 theo dịch vụ vừa cộng lại khoản đó vào phần tạm ứng dư.

Nhánh gửi lại yêu cầu mở đợt phải trả đúng bộ định danh đã có, không nhân đôi các dòng trên. Nhánh hiệu chỉnh kết quả `v2` và các nhánh tại mục 8 là các phép thử riêng trên ca gốc; không coi chúng đã xảy ra đồng thời hoặc cộng thêm tiền vào báo cáo. Bộ quy tắc, bảng đầu ra này và các tiêu chí IP-01 đến IP-12 ở mục 10 tạo thành sản phẩm để nghiệm thu đầu-cuối.

## 8. Nhánh ngoại lệ ảnh hưởng trực tiếp đến liên kết đợt

### 8.1. Hai thao tác cùng mở một đợt

Hai nhân viên gửi yêu cầu cho cùng `PAT-SIM-025`, nguồn `ENC-OP-SIM-025` và xác nhận `APR-SIM-025`. Hệ thống giả lập dùng khóa nghiệp vụ `(cơ sở, authorizationRef)` để chỉ chấp nhận một đợt cho xác nhận này. Yêu cầu gửi lại cùng mã yêu cầu trả về kết quả đã tạo, không phát sinh thêm đợt hay tài khoản.

Nếu cùng người bệnh nhưng khác xác nhận, hệ thống đưa vào đối soát theo phạm vi đợt hiện hành, không tự kết luận là trùng hoặc hợp lệ. Quy tắc duy nhất này thuộc mô hình giả lập; không áp dụng toàn cục theo họ tên hay chỉ theo mã người bệnh.

### 8.2. Có hai lịch hẹn trùng nhưng chỉ một lần đến

Giả sử còn `APT-SIM-025-B` trùng khung giờ do gửi lại yêu cầu đặt lịch. Sau xác minh, nhân viên có quyền xử lý lịch trùng theo quy trình, giữ lý do và lịch sử. Nguồn của `STAY-SIM-025` vẫn là lượt đã xác nhận `ENC-OP-SIM-025`, không tự mở thêm đợt cho lịch thứ hai.

Nếu hai lịch thực sự có mục đích khác nhau, không tự hủy lịch còn lại chỉ vì người bệnh có đợt nội trú. Cần tác vụ đối soát lịch với người có thẩm quyền quản lý lịch. Tình trạng đặt chỗ và trạng thái đợt là hai loại dữ liệu độc lập.

### 8.3. Phát hiện hồ sơ trùng sau khi mở đợt

Giả sử `PAT-SIM-025-OLD` và `PAT-SIM-025` được phát hiện có khả năng là hai hồ sơ của cùng người. Chỉ sau đối soát và phê duyệt gộp bởi vai trò được ủy quyền mới lập ánh xạ từ mã cũ sang mã chuẩn. Lưu mã cũ, người duyệt, lý do, thời điểm và phạm vi thay đổi.

Không gộp hai đợt chỉ vì hai hồ sơ đã được gộp. Cần kiểm tra riêng `authorizationRef`, nguồn, sự kiện hiệu lực và phát sinh tài chính. Chứng từ, nhật ký và kết quả cũ vẫn có thể truy vết về mã đã dùng lúc tạo; các tham chiếu hiện hành được cập nhật có kiểm soát, không xóa hồ sơ nguồn để che lịch sử.

### 8.4. Liên kết nhầm lượt ngoại trú

Nếu phát hiện nguồn phải là `ENC-OP-SIM-025` nhưng đã gắn `ENC-OP-SIM-024`, không sửa trực tiếp bằng cách đổi mã rồi xóa lịch sử. Quy trình hiệu chỉnh cần:

1. Xác định đối tượng bị ảnh hưởng: đợt, gói bàn giao, tài khoản, tham chiếu chỉ định/kết quả và báo cáo.
2. Kiểm tra đúng người bệnh, đúng nguồn bằng quy trình được ủy quyền; người không đủ quyền chỉ gửi yêu cầu hiệu chỉnh.
3. Lưu liên kết cũ, liên kết mới, lý do, người đề nghị và người phê duyệt.
4. Tạo phiên bản gói bàn giao mới nếu phạm vi bàn giao thay đổi, thông báo đúng bên nhận.
5. Đối chiếu lại tài chính trước khi lập bất kỳ bút toán chuyển nào. Đổi nguồn không tự di chuyển tiền.

### 8.5. Nhập muộn hoặc nhận sự kiện sai thứ tự

Sự kiện bắt đầu có hiệu lực lúc 10:00 nhưng được nhập lúc 10:03 phải giữ cả hai mốc. Nếu thông báo đóng lượt ngoại trú đến sau thông báo mở đợt, hệ thống đối chiếu mã và số phiên bản trước khi áp dụng. Một bản tin cũ không được đổi lại trạng thái mới hơn.

Khi cần hiệu chỉnh thời gian hiệu lực, lưu yêu cầu và phiên bản sửa, rồi xác định báo cáo nào cần tính lại. Không suy luận khoản phí thuộc nội trú chỉ vì được nhập sau 10:00; cần căn cứ lượt phát sinh, dịch vụ, chứng từ và quy tắc phân bổ được duyệt.

## 9. Quyền truy cập theo tác vụ, không theo việc “có cùng người bệnh”

Bảng dưới là thiết kế quyền tối thiểu của hệ thống giả lập:

| Vai trò | Thao tác được giao | Giới hạn |
|---|---|---|
| Tiếp nhận | Tra cứu định danh, xác nhận nguồn, lập đề nghị mở đợt | Không tự phê duyệt gộp hồ sơ, sửa kết quả hoặc sửa nghĩa vụ bảo hiểm |
| Điều phối nội trú | Mở và cập nhật phần hành chính của đợt theo xác nhận hợp lệ | Không xem toàn bộ tài liệu chỉ vì cùng người bệnh; chỉ xem đúng phạm vi công việc |
| Đơn vị nhận bàn giao | Xem gói được giao, xác nhận nhận, báo thiếu hoặc sai liên kết | Không ghi đè bản nguồn và không tự cấp quyền cho người khác |
| Thu ngân | Xem số tiền, tài khoản, chứng từ cần cho thu/hoàn | Không sửa chỉ định hoặc nội dung kết quả; hoàn theo phê duyệt và hạn mức được cấu hình |
| Đối soát quyền lợi | Ghi phiên bản phân bổ và phản hồi thanh toán trong phạm vi được giao | Không coi dự toán là tiền đã nhận; không tự đẩy công nợ bảo hiểm sang người bệnh |
| Quản trị định danh được ủy quyền | Xử lý hồ sơ trùng theo cơ chế đề nghị/phê duyệt | Không tự gộp đợt, xóa bút toán hoặc sửa nội dung chuyên môn |
| Kiểm soát/kiểm toán | Xem nhật ký và bằng chứng trong phạm vi nhiệm vụ | Không sửa chứng từ qua màn hình tra cứu |

Khi xem, in, xuất hoặc chia sẻ dữ liệu, kiểm tra lại vai trò, đơn vị, phạm vi được giao và phiên bản tài liệu. Giao diện ẩn nút chưa đủ nếu API hoặc tệp xuất vẫn trả dữ liệu vượt quyền. Nhật ký cần nhận diện người dùng hoặc dịch vụ, tác vụ, đối tượng, thời điểm, kết quả và mã lý do; không sao chép toàn bộ nội dung nhạy cảm vào nhật ký chỉ để chứng minh đã truy cập.

Thay đổi đơn vị quản lý phải kích hoạt rà soát lại quyền theo quy trình. Bên giao không tự động có quyền sửa dữ liệu phát sinh tại bên nhận; bên nhận cũng không mặc nhiên có quyền xem mọi lượt cũ. Mọi cơ chế truy cập ngoại lệ, nếu tổ chức có, phải được mô tả riêng và có kiểm soát, không coi là quyền mặc định của đợt.

## 10. Yêu cầu chấp nhận cho tình huống mẫu

Các điểm sau là yêu cầu kiểm thử nghiệp vụ của bài, không phải kết quả đánh giá một hệ thống có thật:

| Mã | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| IP-01 | Tạo đợt từ `ENC-OP-SIM-025` với `APR-SIM-025` hợp lệ | Có đúng một `STAY-SIM-025`, một lượt tổng liên kết và mã nguồn không đổi |
| IP-02 | Gửi lại cùng yêu cầu tạo đợt | Trả lại định danh đã có; không thêm tài khoản hoặc khoản phí |
| IP-03 | Mở màn hình đợt và lần về nguồn | Phân biệt được lịch hẹn, phiếu tiếp nhận, lượt ngoại trú và lượt nội trú |
| IP-04 | Xác nhận gói bàn giao phiên bản 1 | Lưu bên gửi, bên nhận, thời điểm và chính xác phiên bản đã nhận |
| IP-05 | Lượt ngoại trú còn tác vụ đóng lúc đợt nội trú đã bắt đầu | Hai vòng đời không ghi đè nhau; không tự cộng lại 600.000 ngoại trú vào nội trú |
| IP-06 | Hủy `SVC-SIM-X` đã thu riêng 400.000 | Có liên kết giữa hủy dịch vụ, giảm phí và hoàn 400.000; không hoàn lần hai khi gửi lại |
| IP-07 | Chốt nội trú theo dữ kiện mẫu | Phí thuần 3.200.000; người bệnh 960.000; bảo hiểm 2.240.000; công nợ bảo hiểm 740.000 |
| IP-08 | Tạo phiên bản kết quả `v2` đã được phê duyệt | Bảo toàn `v1`, chỉ rõ phiên bản hiện hành, giữ nguồn ngoại trú và lịch sử bàn giao |
| IP-09 | Thu ngân yêu cầu sửa kết quả | Từ chối tác vụ do không đủ quyền, không lộ nội dung vượt phạm vi và ghi nhật ký phù hợp |
| IP-10 | Phê duyệt gộp hồ sơ người bệnh | Giữ ánh xạ mã cũ; không tự gộp đợt hoặc xóa chứng từ |
| IP-11 | Ghi nhận kết thúc đợt khi công nợ bảo hiểm còn 740.000 | Trạng thái đợt kết thúc, tài khoản còn trạng thái đối soát; công nợ không mất |
| IP-12 | Đối chiếu tổng hai ngữ cảnh | Tiền thực giữ 3.060.000 cộng công nợ 740.000 bằng phí thuần 3.800.000 |

Dữ kiện tối thiểu để nghiệm thu từng điểm gồm bản ghi nguồn, mã yêu cầu, phiên bản trước/sau, nhật ký và chứng từ liên quan. Không dùng ảnh màn hình có tên trạng thái đúng làm bằng chứng duy nhất cho việc tiền đã hoàn hoặc hệ thống khác đã nhận bàn giao.

## 11. Những câu hỏi BA phải chốt với chủ nghiệp vụ

- Tại cơ sở này, “lượt tiếp nhận”, “lượt khám”, “đợt nội trú” và “lượt nội trú” có định nghĩa nào? Đối tượng nào đang dùng chung mã nhưng cần tách nghĩa?
- Nguồn nào được phép tham chiếu và đâu là bằng chứng hành chính cho việc mở đợt đã được phê duyệt?
- Một xác nhận mở đợt có phạm vi cấp mã ra sao? Quy tắc chống trùng cần xét cơ sở, nguồn và khoảng hiệu lực nào?
- Việc kết thúc lượt ngoại trú độc lập như thế nào với kích hoạt nội trú? Các báo cáo sử dụng mốc hiệu lực hay mốc ghi nhận?
- Mỗi chỉ định, kết quả, khoản phí và khoản thu giữ ngữ cảnh gốc nào? Ai có quyền phê duyệt chuyển phân bổ?
- Bàn giao giữ tham chiếu động, ảnh chụp phiên bản hay cả hai? Khi kết quả có phiên bản mới, ai phải được thông báo và ai xác nhận đã nhận?
- Những khoản tài chính nào còn đối soát sau khi đợt kết thúc? Màn hình có phân biệt nghĩa vụ, tiền đã nhận và công nợ không?
- Khi sửa nhầm nguồn hoặc gộp hồ sơ người bệnh, hệ thống nào cần được thông báo và bằng chứng hoàn tất là gì?

Đầu ra cần có của việc phân tích bài này là một mô hình định danh và liên kết nhất quán, không phải bản mô tả lại lý thuyết BA chung. Người đọc bất kỳ dòng phí hoặc tham chiếu kết quả nào phải lần được về đúng người bệnh, đúng lượt gốc, đúng đợt liên quan, đúng phiên bản và đúng người có quyền xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng một `visitId` cho lịch hẹn, phiếu tiếp nhận và đợt nội trú | Gộp các đối tượng khác vòng đời; hủy lịch có thể làm mất đường truy vết đợt | Sai: thay mã nguồn bằng `stayId`. Đúng: giữ từng mã và loại nguồn, liên kết bằng `originLinks` có hệ thống cấp mã |
| Đặt lượt ngoại trú vào `partOf` của lượt nội trú chỉ vì xảy ra trước | Nhầm quan hệ thời gian với quan hệ thành phần; báo cáo có thể tính phí nguồn hai lần | Ghi quan hệ phát sinh từ; chỉ dùng quan hệ thành phần khi chủ nghiệp vụ đã xác nhận đúng phạm vi tổng–thành phần |
| Đợt `ENDED` thì đánh dấu tài khoản đã đủ tiền | Trộn vòng đời hành chính với tiền thực nhận; công nợ bảo hiểm biến mất | Hiển thị hai trạng thái riêng và bảng nghĩa vụ/đã thu/còn nợ; ca mẫu vẫn giữ 740.000 ở bên bảo hiểm |
| Dịch vụ `CANCELLED` thì coi như tiền đã về người bệnh | Gộp hủy dịch vụ, giảm phí và chi tiền thành một bước; dễ hoàn thiếu hoặc hoàn lặp | Theo dõi ba trạng thái riêng; chỉ hoàn tất khoản hoàn khi có bằng chứng chi thành công, khóa chống lặp và liên kết khoản thu gốc |
| Ghi đè `RES-SIM-01:v1` bằng `v2` trong mọi gói bàn giao | Không còn chứng minh bên nhận từng nhận gì; lịch sử bị viết lại | Giữ `v1`, tạo quan hệ thay thế sang `v2`, đánh dấu bản hiện hành và theo dõi thông báo đúng bên nhận có quyền |
| Cấp quyền xem mọi lượt cũ cho người có quyền mở đợt | Suy quyền từ việc cùng người bệnh; màn hình hoặc tệp xuất có thể lộ thông tin ngoài nhiệm vụ | Kiểm tra vai trò, đơn vị, phạm vi và tác vụ ở cả API lẫn xuất dữ liệu; thu ngân chỉ nhận dữ liệu cần cho thu/hoàn |
| Gộp hai hồ sơ người bệnh rồi tự gộp đợt, tài khoản và chứng từ | Nhầm một danh tính với một lần phục vụ; mất nguồn gốc giao dịch | Sau phê duyệt chỉ lập ánh xạ mã danh tính; đối soát từng đợt riêng, giữ mã đã dùng và chứng từ nguồn |

## Bài thực hành

Năm bài dưới đây dùng dữ liệu giả lập độc lập, không cộng dồn với ca `STAY-SIM-025` hoặc với nhau. Mọi xác nhận mở/kết thúc đợt đều là đầu vào đã được phê duyệt; không yêu cầu giải thích quyết định chuyên môn.

### Bài 1. Tách đối tượng và gọi đúng quan hệ

Tại `SIM-FACILITY-B`, có người bệnh `PAT-SIM-A11`, lịch `APT-SIM-A11`, phiếu tiếp nhận `INT-SIM-A11`, lượt ngoại trú `ENC-OP-SIM-A11`, xác nhận `APR-SIM-A11`, đợt `STAY-SIM-A11` và lượt nội trú tổng `ENC-IP-SIM-A11`. Nguồn chính đã xác nhận là lượt ngoại trú; không có bằng chứng lượt này là thành phần nội trú.

**Đầu ra:** Lập bảng phân loại đủ bảy mã; viết bốn liên kết gồm người bệnh của đợt, nguồn chính có nơi cấp mã, xác nhận của đợt và lượt tổng của đợt. Nêu một quan hệ không được tự thêm và lý do.

### Bài 2. Hai yêu cầu đồng thời và phản hồi bị thất lạc

Tại `SIM-FACILITY-C`, hai yêu cầu `REQ-SIM-B21-1` và `REQ-SIM-B21-2` cùng mang người bệnh `PAT-SIM-B21`, nguồn `ENC-OP-SIM-B21` và xác nhận `APR-SIM-B21`. Quy tắc đã duyệt cho phép đúng một đợt trên khóa `(cơ sở, authorizationRef)`; các đầu vào khác của hai yêu cầu giống nhau. Yêu cầu thứ nhất đã tạo `STAY-SIM-B21`, `ENC-IP-SIM-B21`, `ACC-IP-SIM-B21` nhưng phản hồi bị thất lạc. Sau đó yêu cầu thứ nhất được gửi lại. Một biến thể khác dùng lại `REQ-SIM-B21-1` nhưng đổi nguồn sang `ENC-OP-SIM-B22`.

**Đầu ra:** Viết bảng kết quả cho ba lần đến sau: yêu cầu thứ hai, gửi lại nguyên yêu cầu thứ nhất và biến thể đổi nguồn. Nêu số đợt/lượt tổng/tài khoản cuối cùng, kiểm soát ngăn đua tranh và bằng chứng cần lưu. Không tạo dữ liệu mới để bù cho phản hồi thất lạc.

### Bài 3. Phiên bản bàn giao và ranh giới quyền

Gói `HOF-SIM-C31:v1` đã được đơn vị `UNIT-SIM-C` xác nhận nhận, chứa tham chiếu `RES-SIM-C31:v1` phát sinh ở `ENC-OP-SIM-C31`. Một hiệu chỉnh có phê duyệt `COR-SIM-C31` tạo `RES-SIM-C31:v2`. Nhân viên nhận bàn giao được xem siêu dữ liệu phiên bản này trong phạm vi nhiệm vụ; thu ngân chỉ được xem số tiền và chứng từ, không được xem nội dung kết quả.

**Đầu ra:** Viết bảng bốn đối tượng sau hiệu chỉnh: bản `v1`, bản `v2`, gói bàn giao cũ và tác vụ thông báo. Soạn hai tiêu chí Given–When–Then cho người nhận đủ quyền và cho thu ngân yêu cầu nội dung kết quả. Chỉ dùng mã và siêu dữ liệu, không tạo nội dung chuyên môn.

### Bài 4. Đối chiếu nghĩa vụ, tạm ứng và hoàn tiền

Tài khoản nội trú độc lập `ACC-IP-SIM-D41` có phí gốc 5.000.000 VND, gồm một dịch vụ chưa thực hiện được phê duyệt hủy với phí 500.000 do người bệnh chịu toàn bộ. Sau giảm phí, phân bổ đã duyệt là người bệnh 1.500.000 và bảo hiểm giả lập 3.000.000. Người bệnh đã nộp tạm ứng 2.000.000 và trả riêng 500.000 cho dịch vụ hủy, không nằm trong tạm ứng. Bảo hiểm đã trả 1.800.000; chưa có khoản hoàn nào. Không có thuế, làm tròn hoặc bên thứ ba.

**Đầu ra:** Tính phí thuần, hai khoản phải hoàn cho người bệnh, số tiền cơ sở giữ từ người bệnh sau hoàn, công nợ bảo hiểm và tổng tiền thực giữ sau các khoản hoàn thành công. Viết phương trình kiểm tra tiền giữ cộng công nợ bằng phí thuần. Nêu điều gì phải thể hiện nếu khoản hoàn dịch vụ chưa được chi thành công.

### Bài 5. Sửa liên kết sai khi danh tính còn chờ đối soát

`STAY-SIM-E51` thuộc `PAT-SIM-E51` nhưng đang gắn sai nguồn `ENC-OP-SIM-E50` của `PAT-SIM-E50`. Hồ sơ tác vụ cung cấp nguồn đề xuất `ENC-OP-SIM-E51` và yêu cầu phải kiểm chứng trước khi áp dụng. Có nghi vấn `PAT-SIM-E51-OLD` là hồ sơ trùng với `PAT-SIM-E51`, chưa có phê duyệt gộp. Gói `HOF-SIM-E51:v1` đã gửi; các tài khoản giữ nguyên chứng từ. Người phát hiện chỉ có quyền đề nghị sửa. Không cần tính lại số tiền trong bài này.

**Đầu ra:** Thiết kế luồng sáu bước từ ghi nhận lỗi đến xác minh sau sửa, ghi rõ người đề nghị/người phê duyệt, liên kết trước/sau, xử lý gói đã gửi và kiểm tra tài chính. Viết hai tiêu chí chấp nhận: trước phê duyệt không tự sửa/gộp, sau phê duyệt sửa nguồn không tự chuyển tiền. Tác vụ đối soát dữ liệu không phải chỉ dẫn trì hoãn chăm sóc.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Bảng phân loại:

| Mã | Loại |
|---|---|
| `PAT-SIM-A11` | Hồ sơ người bệnh |
| `APT-SIM-A11` | Lịch hẹn |
| `INT-SIM-A11` | Phiếu tiếp nhận hành chính |
| `ENC-OP-SIM-A11` | Lượt ngoại trú |
| `APR-SIM-A11` | Tham chiếu xác nhận đã phê duyệt |
| `STAY-SIM-A11` | Đợt nội trú |
| `ENC-IP-SIM-A11` | Lượt nội trú tổng |

Bốn liên kết của `STAY-SIM-A11` là `patientRef=PAT-SIM-A11`; nguồn chính loại `OUTPATIENT_ENCOUNTER`, mã `ENC-OP-SIM-A11`, nơi cấp `SIM-FACILITY-B`; `authorizationRef=APR-SIM-A11`; `mainEncounterRef=ENC-IP-SIM-A11`. Không tự thêm `ENC-OP-SIM-A11 partOf ENC-IP-SIM-A11` vì dữ kiện chỉ chứng minh nguồn phát sinh, không chứng minh quan hệ thành phần.

**Bài 2.** Kết quả kỳ vọng:

| Lần đến sau | Kết quả |
|---|---|
| `REQ-SIM-B21-2` cùng khóa nghiệp vụ và cùng nội dung | Trả bộ định danh đã tạo; không thêm đợt, lượt tổng hoặc tài khoản |
| Gửi lại `REQ-SIM-B21-1` nguyên nội dung | Trả kết quả đã lưu theo mã yêu cầu; không tạo mới |
| Dùng lại `REQ-SIM-B21-1` nhưng đổi nguồn | Báo xung đột nội dung yêu cầu, chuyển tác vụ đối soát; không âm thầm sửa nguồn hoặc trả thành công cho nội dung mới |

Cuối cùng vẫn có **1 đợt, 1 lượt tổng, 1 tài khoản**. Kiểm soát tính duy nhất của khóa nghiệp vụ phải có hiệu lực cả khi hai yêu cầu đến đồng thời; kiểm tra trên giao diện trước khi lưu là chưa đủ. Lưu mã yêu cầu, dấu nhận diện nội dung, khóa nghiệp vụ, bộ mã đã tạo và nhật ký kết quả; nếu tích hợp tài khoản chưa xong thì theo dõi tác vụ chờ trên cùng đợt. Nhờ vậy phản hồi mất không bị hiểu thành nghiệp vụ chưa xảy ra.

**Bài 3.** Trạng thái dữ liệu sau sửa:

| Đối tượng | Xử lý |
|---|---|
| `RES-SIM-C31:v1` | Bảo toàn, có liên kết sang bản thay thế; không còn được trình bày như bản hiện hành |
| `RES-SIM-C31:v2` | Là bản hiện hành theo phê duyệt `COR-SIM-C31`, vẫn giữ nguồn `ENC-OP-SIM-C31` |
| `HOF-SIM-C31:v1` | Giữ nguyên tham chiếu bản `v1` đã bàn giao và xác nhận nhận cũ |
| Tác vụ thông báo | Gửi đúng bên nhận được phép, ghi bản mới/bản thay thế và theo dõi xác nhận nhận; chưa có xác nhận thì chưa coi thông báo đã được tiếp nhận |

- Given người nhận thuộc `UNIT-SIM-C` còn đủ quyền và có `v2` đã phê duyệt, When xem danh sách phiên bản hiện hành, Then thấy siêu dữ liệu `v2`, liên hệ với `v1` và nguồn cũ; lịch sử bàn giao vẫn cho thấy đã nhận `v1`. Điều này tách dữ kiện quá khứ với bản hiện hành.
- Given thu ngân chỉ có quyền tài chính, When yêu cầu nội dung kết quả qua màn hình, API hoặc tệp xuất, Then bị từ chối phần vượt quyền, không nhận nội dung và có nhật ký phù hợp. Cùng mã người bệnh không mở rộng quyền đã giao.

**Bài 4.** Phí thuần = 5.000.000 − 500.000 = **4.500.000**. Hoàn dịch vụ **500.000** từ khoản thu riêng; hoàn dư tạm ứng = 2.000.000 − 1.500.000 = **500.000**. Sau hai khoản hoàn thành công, tiền cơ sở giữ từ người bệnh = 2.000.000 + 500.000 − 500.000 − 500.000 = **1.500.000**. Công nợ bảo hiểm = 3.000.000 − 1.800.000 = **1.200.000**. Tổng tiền thực giữ = 1.500.000 + 1.800.000 = **3.300.000**; kiểm tra 3.300.000 + 1.200.000 = 4.500.000.

Nếu mới hoàn dư tạm ứng thành công còn hoàn dịch vụ đang chờ, tiền thực giữ là 3.800.000 và còn phải trả lại người bệnh 500.000. Khi đó đối chiếu là 3.800.000 + 1.200.000 − 500.000 = 4.500.000; không ghi khoản hoàn chờ như tiền đã chi. Trạng thái dịch vụ hủy không thay bằng chứng chuyển tiền.

**Bài 5.** Luồng sáu bước:

1. Người phát hiện lập đề nghị hiệu chỉnh, đánh dấu liên kết đang bị nghi sai và khoanh các bản ghi ảnh hưởng; không tự đổi nguồn.
2. Vai trò đối soát xác minh danh tính và nguồn đề xuất theo quy trình; nghi vấn hồ sơ trùng được xử lý thành tác vụ riêng, chưa có phê duyệt thì chưa lập ánh xạ gộp.
3. Người có thẩm quyền phê duyệt hoặc từ chối sửa nguồn dựa trên bằng chứng; lưu riêng danh tính người đề nghị, người phê duyệt, quyết định, lý do và thời điểm.
4. Khi được duyệt, tạo dấu vết trước/sau từ `ENC-OP-SIM-E50` sang nguồn `ENC-OP-SIM-E51` đã kiểm chứng; giữ phiên bản cũ, không xóa liên kết cũ khỏi lịch sử.
5. Tạo gói bàn giao hiệu chỉnh có phiên bản mới, giữ gói `v1`, thông báo bên gửi/nhận đúng quyền và theo dõi xác nhận; rà soát để tham chiếu sai không tiếp tục lộ dữ liệu ngoài phạm vi.
6. Đối soát tài khoản, phí, chứng từ và báo cáo sau sửa; xác minh nguồn hiện hành đúng nhưng không có bút toán chuyển tự động. Chỉ thực hiện chuyển tài chính nếu có phê duyệt riêng.

- Given người phát hiện chỉ có quyền đề nghị và chưa có phê duyệt sửa/gộp, When gửi yêu cầu, Then có tác vụ chờ và nhật ký, còn nguồn hiện hành chưa bị thay và hồ sơ nghi trùng chưa bị gộp. Cách này giữ ranh giới quyền giữa phát hiện và áp dụng.
- Given sửa nguồn đã được phê duyệt và kiểm chứng, When áp dụng phiên bản mới, Then thấy liên kết trước/sau, gói hiệu chỉnh và chứng từ gốc còn nguyên, không tự chuyển tiền hay gộp đợt. Sửa tham chiếu không phải bằng chứng cho phép sửa nghĩa vụ tài chính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn đã tồn tại không chứng minh đã có đợt nội trú?
2. Quan hệ “phát sinh từ” khác “là thành phần của” ở điểm nào khi liên kết ngoại trú với nội trú?
3. Vì sao bản bàn giao đã xác nhận không được âm thầm đổi từ tham chiếu kết quả `v1` sang `v2`?
4. Điều gì cần xuất hiện trên báo cáo nếu đợt đã kết thúc nhưng bên bảo hiểm mới thanh toán một phần?
5. Vì sao thời điểm ghi nhận sự kiện không đủ để quyết định tài khoản chịu một khoản phí?
6. Sau khi gộp danh tính có phê duyệt, điều gì vẫn cần kiểm chứng riêng trước khi kết luận hai đợt là trùng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch hẹn là dữ liệu đặt chỗ theo kế hoạch; đợt cần nguồn và sự kiện hành chính đã được xác nhận trong mô hình. Một lịch có thể bị hủy hoặc không có lần đến thực tế nên không thể thay thế hồ sơ đợt.
2. “Phát sinh từ” giữ nguồn hành chính dẫn tới đợt mới; “là thành phần của” khẳng định phạm vi lượt con thuộc lượt tổng. Thứ tự trước/sau không chứng minh phạm vi thành phần, vì thế không tự dùng `partOf` cho hai lượt nối tiếp.
3. Xác nhận nhận gắn với nội dung và phiên bản tại thời điểm bàn giao. Đổi ngầm tham chiếu sẽ làm sai bằng chứng bên nhận từng thấy gì; cần giữ bản cũ, liên hệ bản mới và theo dõi thông báo theo quyền.
4. Báo cáo phải tách trạng thái đợt, trạng thái tài khoản, nghĩa vụ bảo hiểm, tiền bảo hiểm đã trả và số còn phải thu. Đợt kết thúc không xóa khoản nợ và không tự chuyển trách nhiệm sang người bệnh.
5. Một khoản có thể được nhập muộn hoặc điều chỉnh sau thời điểm bắt đầu đợt. Phải dựa thêm lượt phát sinh, mã dịch vụ, tài khoản, chứng từ và quy tắc phân bổ đã duyệt để tránh chuyển phí chỉ vì giờ nhập.
6. Cần đối chiếu xác nhận mở đợt, nguồn cấp mã, thời gian hiệu lực và các phát sinh/chứng từ riêng. Một danh tính có thể có nhiều lần phục vụ hợp lệ nên ánh xạ người bệnh không phải phê duyệt gộp đợt hoặc gộp tiền.

</details>

## Checklist nghiệm thu

- [ ] Từ `stayId` lần được về người bệnh, nguồn chính có loại/nơi cấp mã, xác nhận đầu vào và lượt nội trú tổng.
- [ ] Lịch hẹn, phiếu tiếp nhận, lượt ngoại trú và đợt giữ mã và vòng đời riêng; không tự tạo `partOf` từ thứ tự thời gian.
- [ ] Hai yêu cầu đồng thời cùng khóa nghiệp vụ chỉ tạo một đợt; gửi lại không thêm lượt, tài khoản hay khoản phí.
- [ ] Mỗi gói bàn giao giữ đúng phiên bản, người gửi/nhận và xác nhận; bản kết quả sửa không ghi đè bản từng bàn giao.
- [ ] Ca mẫu khớp phí thuần 3.800.000, người bệnh chịu 1.160.000 và bảo hiểm chịu 2.640.000 trên hai tài khoản không đếm trùng.
- [ ] Hoàn dịch vụ 400.000 và hoàn dư tạm ứng 1.040.000 có liên kết khoản thu, phê duyệt và bằng chứng chi riêng; không hoàn lặp.
- [ ] Ca mẫu khớp tiền thực giữ 3.060.000 cộng phải thu bảo hiểm 740.000; đợt kết thúc vẫn hiển thị khoản phải thu này.
- [ ] Sửa nguồn hoặc gộp hồ sơ giữ phiên bản trước/sau, người duyệt và chứng từ cũ; không tự gộp đợt hoặc di chuyển tiền.
- [ ] Kiểm thử quyền xem/sửa/in/xuất ở cả giao diện và API; thu ngân không nhận nội dung kết quả vượt nhiệm vụ.
- [ ] Thời gian hiệu lực khác thời gian ghi nhận được giữ riêng; dữ liệu kiểm thử chỉ chứa mã giả lập, không có tiêu chí quyết định chuyên môn hoặc hồ sơ thật.

## Tài liệu tham khảo

Các trang dưới đây đã được mở để kiểm tra nội dung tham chiếu. Bài dùng cố định FHIR R4 v4.0.1 để tránh trộn thuộc tính giữa các phiên bản; ví dụ nội bộ không phải mẫu triển khai FHIR hoàn chỉnh.

1. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html): ranh giới Encounter, mức tổng hợp, quan hệ `partOf` và phân biệt với lịch hẹn.
2. [HL7 FHIR R4: EpisodeOfCare](https://hl7.org/fhir/R4/episodeofcare.html): phạm vi theo dõi trách nhiệm và quan hệ với các Encounter.
3. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html): ngữ cảnh tài khoản và phân biệt tài nguyên trao đổi với tính toán tài chính nội bộ.

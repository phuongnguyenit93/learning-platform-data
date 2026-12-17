# Kiểm tra danh mục và đơn vị tính để giao nhận đúng dòng thuốc

> **Trọng tâm bài học:** kiểm chứng một bản ghi dòng bằng đúng ngữ cảnh, định danh danh mục, phiên bản và mã đơn vị tồn ảo, thay vì dựa vào nhãn hiển thị. **Nguyên tắc cốt lõi:** thiếu hoặc khác bằng chứng thì giữ ngoại lệ có lý do; chỉ xác nhận tính nhất quán hành chính cho bộ tham chiếu đã kiểm tra, không mở rộng sang cấp phát hay thanh toán.

## Mục tiêu học tập

- Phân biệt khóa danh mục, nhãn hiển thị, phiên bản danh mục và phiên bản dòng trên một thông điệp giả lập.
- Thiết kế bảng đối chiếu danh mục và mã đơn vị tồn ảo, nêu được lý do giữ chờ khi thiếu hoặc lệch bằng chứng.
- Kiểm chứng việc gửi lại, xung đột nội dung và thay đổi phiên bản chen ngang bằng kết quả cùng dấu vết mong đợi.
- Xây dựng bộ tiêu chí nghiệm thu cho luồng nhận, phát hiện sai định danh, nhận bản sửa và ghi xác nhận hành chính.
- Xác định quyền của từng tác nhân và tách kết quả đối chiếu khỏi gộp hồ sơ, sửa kết quả và trách nhiệm viện phí.

> Phạm vi: phân tích **giao nhận bản ghi hành chính** giữa các phân hệ trong cơ sở y tế. Toàn bộ mã danh mục, phiên bản, nhãn và mã đơn vị tồn trong bài đều giả lập. Mã `U-INV-A` hoặc `U-INV-B` chỉ là ký hiệu phân loại của mô hình tồn kho ảo, không đại diện đơn vị dùng thuốc, quy cách thực tế hay hướng dẫn sử dụng. Bài không mô tả cấp phát thực tế, không xác nhận tính phù hợp chuyên môn và không hướng dẫn chẩn đoán, điều trị hoặc áp dụng quy định pháp luật.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một dòng trên bản ghi đơn có thể đi qua phân hệ quản lý đơn, hàng đợi hành chính và phân hệ đối chiếu viện phí. Nếu mỗi bên chỉ giữ nhãn hiển thị, một nhãn giống nhau có thể bị hiểu thành các đối tượng danh mục khác nhau. Nếu chỉ giữ mã mà bỏ phiên bản, bên nhận có thể kiểm tra trên dữ liệu khác thời điểm bên gửi tạo yêu cầu. Nếu bỏ mã đơn vị tồn ảo, hai bên có thể xác nhận cùng một dòng dù đang dùng hai cách phân loại dữ liệu khác nhau.

Đích của bước kiểm tra là trả lời được: **bên nhận đang xác nhận chính xác bản ghi dòng nào, tham chiếu danh mục nào, ở phiên bản nào và theo mã đơn vị tồn ảo nào?** Kết quả chỉ có ý nghĩa về tính nhất quán dữ liệu hành chính.

Sau bài học, người học cần phân tích được khóa đối chiếu của một dòng; phân biệt lỗi danh mục, lỗi phiên bản và lỗi mã đơn vị; thiết kế trạng thái chờ xử lý ngoại lệ; giữ được quan hệ với hồ sơ, lượt khám và dòng viện phí mà không tự sửa nội dung chuyên môn.

## 2. Đặt dòng đơn trong đúng ngữ cảnh

| Đối tượng | Vai trò trong bài | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh `PAT-A` | Định danh hồ sơ giả lập mà bản ghi đơn tham chiếu | Hai hồ sơ có nhãn giống nhau không tự động là cùng người |
| Lịch hẹn `APT-A` | Ghi nhận kế hoạch tiếp nhận | Trùng lịch không có nghĩa là được gộp bản ghi đơn |
| Lượt khám `ENC-A` | Ngữ cảnh vận hành của bản ghi đơn | Không dùng lịch hẹn thay cho lượt khám |
| Bản ghi chỉ định dịch vụ `SRV-A` | Đối tượng riêng nếu quy trình có dịch vụ liên quan | Không coi dòng đơn là chỉ định dịch vụ |
| Bản ghi kết quả `RES-A@r2` | Kết quả có định danh và phiên bản riêng | Sửa kết quả không tự sửa danh mục trên dòng đơn |
| Bản ghi đơn `RX-A@r3` | Chứa tham chiếu dòng cần đối chiếu | Một phiên bản mới không xóa bằng chứng phiên bản cũ |
| Dòng đơn `LINE-A@r3` | Đơn vị đối chiếu hành chính trong bài | Đúng danh mục không đồng nghĩa nội dung chuyên môn đã được thẩm định |
| Dòng viện phí `CHG-A` | Liên kết riêng để đối chiếu trách nhiệm thanh toán | Xác nhận bản ghi không tự xác nhận quyền lợi bảo hiểm |

Nếu phát hiện hồ sơ trùng, yêu cầu gộp phải đi qua quy trình rà soát, phê duyệt và lưu vết riêng. Bước kiểm tra danh mục chỉ có thể ghi nhận ngữ cảnh đang chờ xác minh. Không lấy sự giống nhau của dòng đơn làm bằng chứng gộp hồ sơ; không tự chuyển bản ghi sang một người bệnh hoặc lượt khám khác.

## 3. Tách danh tính, phiên bản, nhãn và mã đơn vị tồn

### 3.1. Khóa danh mục khác nhãn hiển thị

Một tham chiếu danh mục trong mô hình học tập gồm `catalogNamespace`, `catalogItemId` và `catalogVersion`. `catalogNamespace` cho biết không gian mã; `catalogItemId` chỉ có nghĩa bên trong không gian đó; `catalogVersion` xác định bản phát hành được dùng để đối chiếu. Nhãn chỉ phục vụ người đọc.

Ví dụ, `CAT-A` trong `CATALOG-X` khác `CAT-A` trong `CATALOG-Y`. Hai mục `CAT-A` và `CAT-B` cùng có nhãn giả lập “Mục minh họa” vẫn là hai đối tượng khác nhau. Không chọn dòng đầu tiên trong kết quả tìm kiếm và không nối dữ liệu bằng nhãn.

FHIR R4 Medication mô tả định danh nghiệp vụ và mã nhận diện đối tượng. Đây là cơ sở tham khảo để tách định danh khỏi phần hiển thị, không phải yêu cầu rằng mọi hệ thống phải dùng mô hình dữ liệu minh họa của bài. [HL7 FHIR R4 Medication](https://hl7.org/fhir/R4/medication.html)

### 3.2. Phiên bản danh mục khác phiên bản dòng

`catalogVersion=cat-r3` là phiên bản danh mục được tham chiếu. `lineRevision=line-r7` là phiên bản nội dung của dòng. Hai giá trị có vòng đời riêng; tăng phiên bản dòng không làm phiên bản danh mục tự tăng theo.

Trong bài, phiên bản danh mục được hiểu là bản phát hành bất biến, tra cứu lại được. Đây là giả định thiết kế của tình huống. Nếu hệ thống thực chỉ có phiên bản từng mục, BA phải xác định rõ ý nghĩa và ánh xạ trước khi trao đổi dữ liệu. Không gán nhầm phiên bản tài nguyên kỹ thuật thành phiên bản danh mục nghiệp vụ.

Mỗi lần kiểm tra lưu cả phiên bản được tham chiếu và phiên bản chính sách kiểm tra hiện hành. Danh mục cũ có thể còn cần để giải thích lịch sử nhưng điều đó không tự cho phép mở một lần giao nhận bản ghi mới. Nếu chính sách chưa xác định cách xử lý bản cũ, kết quả là chờ làm rõ, không tự chọn bản mới nhất.

FHIR phân biệt tham chiếu tài nguyên và thông tin phiên bản. Bài vận dụng nguyên tắc định danh rõ đối tượng được tham chiếu; không tuyên bố các khóa tùy biến dưới đây là trường FHIR. [HL7 FHIR R4 Resource References](https://hl7.org/fhir/R4/references.html)

### 3.3. Mã đơn vị tồn ảo khác cách ghi tự do

`unitNamespace=VIRTUAL-INV` cùng `inventoryUnitCode=U-INV-A` là khóa của một loại đơn vị tồn ảo. Trên dòng nguồn, trong mục danh mục và trong thông điệp nhận phải có tham chiếu tương thích theo chính sách mô phỏng đã phê duyệt.

Bài chỉ dùng đối chiếu **đồng nhất mã**, không có bảng tỷ lệ, phép tính, làm tròn hay quy đổi. `U-INV-A` và `U-INV-B` được coi là khác nhau. Không suy ra chúng tương đương từ nhãn gần giống hoặc từ cùng một mã danh mục.

Nếu hệ thống khác sử dụng không gian mã khác, cần hồ sơ ánh xạ đồng nhất do quản trị dữ liệu phê duyệt, có nguồn, đích, phạm vi và phiên bản. Khi chưa có bằng chứng đó, để chờ đối chiếu. Hồ sơ ánh xạ trong phạm vi này chỉ nói về danh tính dữ liệu; không xác nhận thay thế đối tượng hay chuyển đổi chỉ dẫn chuyên môn.

## 4. Hợp đồng dữ liệu tối thiểu cho một lần kiểm tra

| Nhóm | Trường minh họa | Mục đích |
|---|---|---|
| Khóa nghiệp vụ | `prescriptionId`, `lineId`, `lineRevision` | Chốt bản ghi dòng nào đang được kiểm tra |
| Ngữ cảnh | `patientRecordId`, `encounterId` | Ngăn gắn kết quả vào sai hồ sơ hoặc lượt khám |
| Danh mục | `catalogNamespace`, `catalogItemId`, `catalogVersion` | Tra đúng đối tượng và bản phát hành |
| Đơn vị tồn ảo | `unitNamespace`, `inventoryUnitCode` | Đối chiếu chính xác ký hiệu được khai báo |
| Nguồn và đích | `senderSystem`, `receiverSystem`, `facilityScope` | Kiểm tra phạm vi trao đổi được cấp quyền |
| Tương quan | `exchangeId`, `idempotencyKey`, `payloadFingerprint` | Nối yêu cầu với phản hồi và nhận biết gửi lại |
| Chính sách | `validationPolicyVersion`, `checkedAt` | Giải thích kiểm tra được làm theo bản quy tắc nào |
| Kết quả | `validationState`, `reasonCodes`, `evidenceRef` | Ghi nhận quyết định, lý do và bằng chứng |
| Truy vết | `actorId`, `priorDecisionRef`, `createdAt` | Xác định ai tạo hoặc sửa quyết định hành chính |

Định danh người bệnh ở đây là mã giả lập. Trong triển khai, chỉ gửi thông tin tối thiểu phù hợp mục đích và quyền truy cập. Không đưa toàn bộ hồ sơ, kết quả hoặc nội dung chuyên môn vào thông điệp lỗi danh mục.

Ví dụ thông điệp học tập, cố ý không chứa tên thật, thông số chuyên môn, số lượng hoặc dữ liệu cấp phát:

```json
{
  "exchangeId": "EX-A",
  "idempotencyKey": "EX-A-LINE-A-line-r7",
  "prescriptionId": "RX-A",
  "lineId": "LINE-A",
  "lineRevision": "line-r7",
  "patientRecordId": "PAT-A",
  "encounterId": "ENC-A",
  "catalogNamespace": "CATALOG-X",
  "catalogItemId": "CAT-A",
  "catalogVersion": "cat-r3",
  "unitNamespace": "VIRTUAL-INV",
  "inventoryUnitCode": "U-INV-A",
  "senderSystem": "SYS-S",
  "receiverSystem": "SYS-R",
  "facilityScope": "FAC-A",
  "validationPolicyVersion": "POL-A"
}
```

`payloadFingerprint` chỉ là bằng chứng hỗ trợ nhận biết nội dung, không thay cho phân quyền hoặc xác thực nguồn. Việc xác định trường nào tham gia dấu vân tay phải nhất quán ở hai phía. Cùng khóa gửi lại nhưng nội dung khác là xung đột, không phải yêu cầu mới hợp lệ.

## 5. Quy tắc đối chiếu hành chính

Các quy tắc dưới đây là **chính sách giả lập cho bài học**, không phải tiêu chuẩn bắt buộc hoặc chỉ dẫn thực hành chuyên môn.

| Mã | Kiểm tra | Khi không đạt | Bằng chứng cần giữ |
|---|---|---|---|
| ADM-CTX | Nguồn, đích, cơ sở và vai trò được phép; ngữ cảnh hồ sơ/lượt khám nhất quán | `ACCESS_OR_CONTEXT_HOLD` | Phạm vi quyền, mã đối tượng, lý do; không ghi dữ liệu nhạy cảm dư thừa |
| ADM-REV | Phiên bản dòng vẫn là bản có hiệu lực cho yêu cầu hành chính này | `STALE_LINE_HOLD` | Bản gửi, bản hiện hành, quan hệ bị thay thế hoặc hủy |
| CAT-ID | Không gian mã và mã danh mục xác định đúng một mục, đồng thời khớp định danh trên dòng nguồn | `CATALOG_ID_HOLD` | Khóa gửi, khóa nguồn và kết quả tra cứu; kể cả mục có tồn tại nhưng khác mục trên nguồn |
| CAT-VER | Bản phát hành khớp phiên bản được dòng nguồn tham chiếu, tra cứu được và được chính sách hiện hành cho phép dùng cho lần kiểm tra | `CATALOG_VERSION_HOLD` | Bản nguồn, bản gửi, bản danh mục, trạng thái và bản chính sách |
| INV-UNIT | Mã đơn vị tồn ảo đã khai báo thuộc mục đó trong bản danh mục và khớp dòng nguồn | `UNIT_IDENTITY_HOLD` | Các khóa được so sánh; không sinh tỷ lệ quy đổi |
| ADM-DUP | Khóa gửi lại chưa bị dùng cho nội dung khác | `EXCHANGE_CONFLICT` | Khóa yêu cầu và tham chiếu hai nội dung xung đột |
| ADM-FINAL | Ngữ cảnh, phiên bản dòng và chính sách chưa thay đổi trước khi ghi kết quả | `RECHECK_REQUIRED` | Phiên bản đã đọc, phiên bản lúc ghi và quyết định thử lại |

Thiếu dữ liệu không được coi là đã khớp. Không tìm thấy danh mục không được diễn giải thành mục đã ngừng hoạt động. Danh mục bị khóa không được diễn giải thành có thể tự chọn mục khác. Mỗi lý do cần tách riêng để người phụ trách biết phải sửa dữ liệu ở đâu.

Với một yêu cầu hoàn chỉnh, bên nhận kiểm tra quyền trước khi trả thông tin chi tiết. Nếu phát hiện nhiều lỗi được phép hiển thị, có thể trả tập mã lý do để giảm trao đổi lặp. Tuy nhiên, không lộ thông tin ngoài phạm vi chỉ vì cần giải thích lỗi.

## 6. Trạng thái và ranh giới xác nhận

```mermaid
flowchart TD
    A["Nhận yêu cầu hành chính"] --> B{"Nguồn và ngữ cảnh hợp lệ?"}
    B -- Không --> H["Chờ xử lý ngoại lệ"]
    B -- Có --> C{"Đúng dòng và phiên bản?"}
    C -- Không --> H
    C -- Có --> D{"Danh mục và mã đơn vị tồn ảo khớp?"}
    D -- Không --> H
    D -- Có --> E{"Kiểm tra cuối còn hiệu lực?"}
    E -- Không --> R["Yêu cầu kiểm tra lại"]
    R --> B
    E -- Có --> F["Ghi xác nhận dữ liệu hành chính"]
    H --> G["Chuyển chủ thể có quyền kèm bằng chứng"]
    G --> I["Nhận bản sửa hoặc quyết định xử lý có lưu vết"]
    I --> A
```

| Trạng thái minh họa | Ý nghĩa | Giới hạn |
|---|---|---|
| `RECEIVED` | Đã ghi nhận thông điệp | Chưa xác nhận đúng danh mục hoặc đơn vị |
| `CHECKING` | Đang đối chiếu dữ liệu | Chưa có kết quả cuối |
| `HOLD` | Còn lỗi hoặc thiếu bằng chứng | Không tự sửa mã để vượt kiểm tra |
| `RECHECK_REQUIRED` | Phiên bản, ngữ cảnh hoặc chính sách thay đổi trong lần kiểm tra, cần mở lại bước đối chiếu | Không ghi xác nhận từ kết quả đã đọc trước thay đổi |
| `ADMIN_MATCHED` | Bản ghi qua các kiểm tra hành chính đã nêu | Không xác nhận tồn thực tế, cấp phát, nội dung chuyên môn hoặc quyền thanh toán |
| `SUPERSEDED` | Quyết định cũ bị bản ghi mới thay thế | Vẫn giữ nguyên bằng chứng lịch sử |
| `CANCELLED` | Yêu cầu hành chính đã hủy hợp lệ | Không xóa thông điệp đã nhận hoặc tự hoàn tiền |

Quyết định `ADMIN_MATCHED` phải gắn với bộ tham chiếu cụ thể, không gắn chung cho toàn bộ hồ sơ người bệnh. Khi dòng thay đổi hoặc bị hủy, không tái sử dụng quyết định của phiên bản trước như thể nó vẫn xác nhận phiên bản mới.

Mã lỗi và trạng thái có vai trò khác nhau: `HOLD` là trạng thái hàng đợi; `UNIT_IDENTITY_HOLD` giải thích vì sao. Nếu sửa mã đơn vị nhưng vẫn còn lỗi phiên bản, không chuyển dòng sang `ADMIN_MATCHED` chỉ vì lỗi đầu tiên đã được xử lý.

Trong mô hình này, các mã kết thúc bằng `_HOLD` và `EXCHANGE_CONFLICT` là lý do của `HOLD`; `RECHECK_REQUIRED` là trạng thái yêu cầu kiểm tra lại, đi kèm bằng chứng thay đổi theo ADM-FINAL. Cột “Khi không đạt” ở bảng quy tắc nêu kết quả tương ứng, không có nghĩa mọi giá trị trong cột đều là trạng thái.

## 7. Sản phẩm mẫu: cùng nhãn nhưng khác định danh

### 7.1. Dữ liệu khởi đầu

Tất cả mã dưới đây là dữ liệu giả lập độc lập với các hệ thống thực. Không có khối lượng, số lượng, quy cách hoặc thông tin sử dụng.

| Đối tượng | Dữ kiện |
|---|---|
| Ngữ cảnh | `PAT-A`, `ENC-A`, phạm vi cơ sở `FAC-A` đã được kiểm tra hành chính |
| Dòng nguồn hiện hành | `RX-A`, `LINE-A`, `line-r7`, tham chiếu `CATALOG-X/CAT-A@cat-r3`, đơn vị tồn ảo `VIRTUAL-INV/U-INV-A` |
| Bản danh mục | `CAT-A@cat-r3` có nhãn “Mục minh họa”, trạng thái hành chính cho phép dùng theo `POL-A`, mã đơn vị `U-INV-A` |
| Mục khác | `CAT-B@cat-r3` cũng có nhãn “Mục minh họa”, mã đơn vị `U-INV-B`; không có quan hệ tương đương được khai báo |
| Bản nháp thông điệp | Người nhập đã chọn `CAT-B@cat-r3`, `U-INV-B` do dựa vào nhãn |
| Dòng đối chiếu tài chính | `CHG-A` đang chờ đối chiếu, liên kết `LINE-A@line-r7`; chưa có quyết định chốt phần mỗi bên chịu |

### 7.2. Diễn tiến đối chiếu

**Phát hiện:** Bên nhận không so nhãn. So với dòng nguồn, cả mã danh mục và mã đơn vị tồn ảo của bản nháp đều khác. Yêu cầu được giữ ở `HOLD` với bằng chứng tham chiếu nguồn và nội dung đã nhận.

**Phân loại:** Đây là lỗi chọn định danh của thông điệp hành chính trong tình huống đã cho. Bằng chứng là bản nguồn `line-r7` vẫn nguyên vẹn, không có bản thay thế. Bên nhận không tự đổi dòng nguồn và cũng không xác nhận `CAT-B` là đối tượng có thể thay cho `CAT-A`.

**Xử lý dữ liệu:** Chủ thể có quyền ở bên gửi kiểm tra nguyên nhân và tạo bản thông điệp sửa trỏ đúng tham chiếu đang tồn tại trên nguồn. Bản sửa có mã trao đổi mới, liên kết bản lỗi trước đó và được gửi kiểm tra lại. Nếu chính dòng nguồn cần sửa, đó phải là yêu cầu thay đổi riêng theo quyền tương ứng, tạo phiên bản mới; không sửa âm thầm trong bước giao nhận.

**Kết thúc hành chính:** Khi bản sửa khớp `CAT-A@cat-r3` và `U-INV-A`, các kiểm tra ngữ cảnh, phiên bản và chính sách đều còn đạt tại lúc ghi, bên nhận lưu `ADMIN_MATCHED`. Giữ bản lỗi, mã lý do, người xử lý và quan hệ giữa hai thông điệp. Không có thao tác giao thuốc, điều chỉnh số lượng hay suy luận chuyên môn trong diễn tiến này.

**Liên kết viện phí:** `CHG-A` nhận được tham chiếu tới quyết định hành chính mới để tiếp tục quy trình tài chính riêng. Trạng thái này không tự biến khoản chờ đối chiếu thành khoản bảo hiểm chấp nhận hoặc khoản người bệnh phải trả.

### 7.3. Nhánh ngoại lệ cần giữ riêng

- **Danh mục đổi trong lúc kiểm tra:** Nếu `POL-A` đã bị thay thế trước khi ghi quyết định, trả `RECHECK_REQUIRED`. Tra cứu lại theo chính sách hiện hành; không tự đổi `cat-r3` thành bản khác.
- **Dòng bị hủy:** Một sự kiện hủy hợp lệ của `LINE-A` đến trước lúc ghi xác nhận thì ngừng lần kiểm tra đó. Nếu đã có xác nhận trước đó, tạo sự kiện cập nhật trạng thái liên quan, giữ lịch sử; không xóa xác nhận cũ.
- **Mất phản hồi:** Bên gửi dùng đúng khóa gửi lại và nguyên nội dung để tra hoặc nhận lại kết quả đã ghi. Chưa biết kết quả thì ghi trạng thái cần đối soát, không giả định thất bại rồi tạo các lần xử lý trùng.
- **Hồ sơ đang chờ gộp:** Giữ vấn đề danh tính ở hàng đợi có người rà soát. Chỉ khi có quyết định gộp đã phê duyệt, hệ thống mới cập nhật quan hệ theo quy trình riêng, lưu tham chiếu trước và sau; không gộp từ bước kiểm tra danh mục.
- **Có bản điều chỉnh kết quả:** Phiên bản kết quả mới được lưu theo chuỗi nguồn gốc của kết quả. Nó không tự đổi danh mục trên `LINE-A`; nếu có yêu cầu thay đổi dòng, phải có sự kiện và quyền thay đổi riêng.

### 7.4. Bộ đầu ra hoàn chỉnh và tiêu chí nghiệm thu

Để kết thúc ca, đặt mã bản gửi lỗi là `EX-A-ERR`, bản sửa là `EX-A-FIX`. Cả hai cùng tham chiếu `PAT-A`, `ENC-A`, `FAC-A`, `RX-A/LINE-A@line-r7`; nguồn không đổi trong nhánh thành công. Người sửa có quyền tạo lại thông điệp, không có quyền thay nội dung dòng nguồn. `POL-A` còn hiệu lực ở thời điểm ghi quyết định cuối.

| Sản phẩm lưu | Nội dung bắt buộc của ca hoàn chỉnh |
|---|---|
| Quyết định `DEC-A-ERR` | Gắn `EX-A-ERR`; trạng thái `HOLD`; lý do `CATALOG_ID_HOLD` và `UNIT_IDENTITY_HOLD`; bằng chứng `EV-A-ERR` ghi nguồn `CATALOG-X/CAT-A@cat-r3`, `VIRTUAL-INV/U-INV-A` và bản gửi `CATALOG-X/CAT-B@cat-r3`, `VIRTUAL-INV/U-INV-B` |
| Thông điệp sửa `EX-A-FIX` | Dùng khóa gửi lại mới `KEY-A-FIX`; liên kết `EX-A-ERR`; trỏ đúng `CATALOG-X/CAT-A@cat-r3`, `VIRTUAL-INV/U-INV-A`; giữ `line-r7`; lưu tác nhân sửa và lý do chọn lại đúng tham chiếu nguồn |
| Quyết định `DEC-A-OK` | Gắn `EX-A-FIX`; `ADMIN_MATCHED`; không còn mã lỗi; lưu toàn bộ bộ tham chiếu đã kiểm tra, `POL-A`, tác nhân, thời điểm kiểm tra/ghi và bằng chứng `EV-A-OK`; `priorDecisionRef=DEC-A-ERR` |
| Chuỗi lịch sử và liên kết tài chính | Giữ `EX-A-ERR → DEC-A-ERR → EX-A-FIX → DEC-A-OK`; `CHG-A` chỉ bổ sung tham chiếu `DEC-A-OK`, vẫn chờ quy trình tài chính; không thay số liệu hay tự chốt bên chịu |

Liên kết quyết định trước không xóa kết quả `HOLD` trong lịch sử. Bằng chứng từng lần vẫn cho biết nội dung đã nhận và phiên bản đã dùng; trạng thái xử lý hiện tại được suy ra từ chuỗi sự kiện được phép xem.

| Mã nghiệm thu | Given — When — Then |
|---|---|
| AC-1 | **Given** nguồn `line-r7` trỏ `CAT-A/U-INV-A` nhưng bản gửi trỏ `CAT-B/U-INV-B`, cả hai mục đều tồn tại; **When** đối chiếu khóa; **Then** lưu `DEC-A-ERR` ở `HOLD` với hai lý do đã nêu, không chọn theo nhãn và không sửa nguồn |
| AC-2 | **Given** `EX-A-FIX` được gửi đúng quyền, ngữ cảnh và mọi khóa khớp; **When** kiểm tra cuối xác nhận dòng và chính sách không đổi; **Then** chỉ tạo `DEC-A-OK` cho bộ tham chiếu đó, giữ quan hệ tới quyết định lỗi |
| AC-3 | **Given** `DEC-A-OK` đã ghi nhưng phản hồi bị mất; **When** nhận lại `KEY-A-FIX` với nguyên nội dung; **Then** trả cùng quyết định đã ghi, không tạo xác nhận mới và không hiểu phản hồi lịch sử là kiểm tra lại hiện trạng |
| AC-4 | **Given** đã đọc `line-r7` và `POL-A`; **When** một trong hai bị thay trước lúc ghi; **Then** không tạo `ADMIN_MATCHED` từ kết quả cũ, trả `RECHECK_REQUIRED` kèm các phiên bản quan sát được để mở lần kiểm tra phù hợp |
| AC-5 | **Given** `CHG-A` đang chờ đối chiếu; **When** có `DEC-A-OK`; **Then** chỉ bổ sung liên kết bằng chứng, không tự đổi trạng thái thu, hoàn hoặc quyết định phần người bệnh/bảo hiểm/cơ sở chịu |

**Vì sao chọn thiết kế này?**

1. **So bộ khóa thay vì nhãn:** phát hiện được cả trường hợp mục gửi có tồn tại nhưng không phải mục nguồn; kiểm tra “có trong danh mục” riêng lẻ chưa đủ.
2. **Tách sửa thông điệp khỏi sửa nguồn:** truy ra lỗi phát sinh ở bước chọn tham chiếu và không trao cho bên nhận quyền thay nội dung dòng.
3. **Chốt lại phiên bản trước khi ghi:** ngăn kết quả đối chiếu đúng ở lúc đọc nhưng sai đối tượng hiệu lực ở lúc lưu.
4. **Giữ chuỗi quyết định và khóa gửi lại:** phục hồi được kết quả khi mất phản hồi mà không xóa lỗi cũ hoặc tạo xác nhận trùng.
5. **Chỉ chuyển bằng chứng sang viện phí:** tránh biến xác nhận dữ liệu thành quyết định quyền lợi khi chưa có quy trình tài chính độc lập.

## 8. Quyền truy cập và trách nhiệm giữa các bên

| Vai trò giả lập | Được làm trong bài | Không được làm từ quyền này |
|---|---|---|
| Tác nhân nhập dữ liệu hành chính | Xem các mã thuộc phạm vi được phân công, gửi yêu cầu đối chiếu, thấy mã lỗi phù hợp | Sửa nội dung chuyên môn hoặc tự phê duyệt ánh xạ |
| Quản trị danh mục | Quản lý định danh, bản phát hành và hồ sơ ánh xạ đồng nhất theo quy trình phê duyệt | Tuyên bố hai mục có thể thay thế trong thực tế |
| Bên nhận dữ liệu | Kiểm tra khóa tham chiếu, ghi kết quả hành chính, gửi trả ngoại lệ | Tự đổi mã nguồn hoặc thực hiện cấp phát từ `ADMIN_MATCHED` |
| Người xử lý ngoại lệ được phân công | Đối chiếu bằng chứng, trả về đúng đầu mối, ghi lý do giải quyết trong phạm vi quyền | Vượt kiểm tra bằng cách sửa trực tiếp lịch sử |
| Nhân sự tài chính | Xem liên kết dòng viện phí và trạng thái đối chiếu cần thiết | Sửa danh mục để một khoản được hệ thống khác chấp nhận |
| Người kiểm tra có quyền | Xem chuỗi quyết định và sự thay đổi liên quan | Truy cập toàn bộ hồ sơ ngoài phạm vi nhiệm vụ |

Quyền tạo thay đổi danh mục và quyền phê duyệt bản phát hành cần tách trong mô hình này. Quyền nhận thông điệp không đồng nghĩa quyền đọc nội dung hồ sơ gốc. Phản hồi cho hệ thống ngoài phạm vi nên chỉ nêu mã tham chiếu, trạng thái và lý do tối thiểu.

Nếu hành động sửa bị từ chối vì không đủ quyền, hệ thống lưu sự kiện từ chối theo chính sách, giữ nguyên dữ liệu và chuyển đúng đầu mối. Không dùng tài khoản chung hoặc thay mã người thực hiện để làm cho bản ghi có vẻ hợp lệ.

## 9. Tách kiểm tra danh mục khỏi phần viện phí từng bên chịu

Đối chiếu tài chính cần liên kết rõ dòng nguồn, phiên bản dòng và bản quy tắc tài chính được áp dụng. Danh mục khớp chỉ là một bằng chứng đầu vào, không quyết định giá hoặc quyền lợi.

Trong mô hình học tập, hồ sơ tài chính tách bốn nhóm thông tin:

- Phần dự kiến do người bệnh chịu, còn trạng thái dự kiến cho đến khi quy trình tài chính xác nhận.
- Phần gửi bên bảo hiểm hoặc bên chi trả xem xét; tách số được đề nghị, được chấp nhận và đã nhận bằng các trường riêng nếu bài toán tài chính cần.
- Phần thuộc trách nhiệm cơ sở theo quyết định đối chiếu; không tự dồn phần bị từ chối sang người bệnh.
- Trạng thái thu, điều chỉnh hoặc hoàn độc lập với kết quả khớp danh mục.

Bài không đặt giá trị tiền hoặc quy tắc bảo hiểm. Nếu yêu cầu bị hủy khi đã có giao dịch thu, tạo liên kết tới hồ sơ xem xét điều chỉnh/hoàn; không tự hoàn chỉ từ sự kiện hủy, không xóa giao dịch thu và không sửa lịch sử danh mục để làm cho sổ khớp.

Trường hợp hủy một dịch vụ đã thu là luồng của dịch vụ đó. Nó không mặc nhiên hủy dòng đơn đang xét. Tương tự, kết quả được điều chỉnh có phiên bản mới không tự phát sinh thay đổi trách nhiệm thanh toán. Phải giữ đúng đối tượng gây ra mỗi sự kiện và quyết định tài chính liên quan.

## 10. Bằng chứng, gửi lại và kiểm tra đồng thời

Một dấu vết đủ dùng cần trả lời: yêu cầu nào được nhận; đối chiếu với bản nguồn nào; tra bản danh mục và chính sách nào; phát hiện gì; ai giải quyết; quyết định mới thay thế quyết định nào. Lưu cả thời điểm sự kiện được báo và thời điểm hệ thống ghi nhận để giải thích thông điệp đến muộn.

HL7 FHIR R4 Provenance mô tả nguồn gốc tạo hoặc sửa một phiên bản tài nguyên; trang này cũng phân biệt với AuditEvent dùng cho theo dõi sự kiện. Bài tham khảo sự phân biệt đó để không đánh đồng lịch sử nội dung với nhật ký truy cập. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html)

Với xử lý đồng thời, yêu cầu nghiệm thu là: kiểm tra phiên bản và ghi quyết định phải được bảo vệ khỏi thay đổi chen ngang. Nếu không thể bảo đảm, trả trạng thái kiểm tra lại. Không để hai tác nhân cùng xác nhận hai phiên bản nguồn khác nhau dưới cùng khóa nghiệp vụ.

Với gửi lại, yêu cầu nghiệm thu là: cùng khóa và cùng nội dung cho cùng kết quả đã ghi; cùng khóa nhưng khác nội dung bị chặn; thông điệp sửa có liên kết tới thông điệp trước. Đây là quy tắc thiết kế của tình huống, không phải tuyên bố hạ tầng tự bảo đảm mỗi thông điệp chỉ được chuyển một lần.

Không đưa nhãn chứa dữ liệu nhạy cảm vào nhật ký lỗi nếu mã tham chiếu đã đủ. Dấu vết phải được xem theo quyền và được bảo vệ khỏi sửa âm thầm. Nếu sửa quyết định, tạo bản mới kèm lý do và liên kết, không viết đè bằng chứng cũ.

## 11. Các phép kiểm thử nghiệp vụ trọng yếu

| Ca thử độc lập | Dữ kiện khác biệt | Kết quả mong đợi |
|---|---|---|
| T-A | Khóa danh mục, phiên bản, ngữ cảnh và đơn vị tồn ảo đều khớp; không có thay đổi chen ngang | `ADMIN_MATCHED`, kèm đúng bộ tham chiếu đã kiểm tra |
| T-B | Cùng nhãn, khác `catalogItemId` | `HOLD`; không tự chọn theo nhãn |
| T-C | Cùng mã nhưng khác `catalogNamespace` | `HOLD` nếu chưa có ánh xạ đồng nhất đã phê duyệt |
| T-D | Mã đơn vị tồn ảo không khớp | `HOLD`; không sinh phép quy đổi hoặc thay đổi nội dung dòng |
| T-E | Không truy xuất được bản danh mục được tham chiếu | `HOLD` chờ bằng chứng; không đọc bản mới nhất để thay thế ngầm |
| T-F | Dòng bị thay phiên bản sau khi mở màn hình kiểm tra | `RECHECK_REQUIRED`; không ghi xác nhận cho bản mới bằng kết quả của bản cũ |
| T-G | Gửi lại cùng khóa, nguyên nội dung, quyết định đã được ghi | Trả lại kết quả đã ghi; không tạo xác nhận trùng |
| T-H | Gửi cùng khóa nhưng thay mã đơn vị tồn ảo | `EXCHANGE_CONFLICT`; giữ bằng chứng để đối soát |
| T-I | Người không có quyền sửa danh mục gửi yêu cầu thay đổi | Từ chối thay đổi, dữ liệu giữ nguyên, phản hồi tối thiểu |
| T-K | Bản ghi hủy đến trong lúc đang chờ kết quả và có dòng thu liên quan | Chặn xác nhận mới khi kiểm tra trạng thái cuối; chuyển liên kết tài chính sang quy trình riêng, không tự hoàn |

Mỗi ca là một tình huống riêng, không cộng gộp sự kiện hoặc dùng kết quả ca trước làm điều kiện ngầm. Với ca đồng thời, cần kiểm chứng cả trạng thái cuối và bằng chứng phiên bản đã kiểm tra, không chỉ thông báo trên màn hình.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu nhãn, chọn kết quả đầu tiên có cùng nhãn | Dùng phần hiển thị làm khóa khiến không truy lại được danh mục thực sự đã chọn | Sai: nối bằng “Mục minh họa” → Đúng: lưu không gian mã, mã mục, bản danh mục; đối chiếu với dòng nguồn |
| Mỗi lần xem lịch sử đều nạp bản mới nhất | Bỏ phiên bản tham chiếu khiến người đọc thấy dữ liệu khác lần kiểm tra | Sai: thay `cat-r3` bằng bản hiện hành → Đúng: giữ `cat-r3` để tái hiện; kiểm tra chính sách hiện hành riêng cho lần xử lý mới |
| Coi mã đơn vị tồn ảo gần giống là tương đương | Suy đoán theo nhãn làm mất bằng chứng đồng nhất | Sai: nhận `U-INV-B` thay `U-INV-A` → Đúng: giữ `UNIT_IDENTITY_HOLD` khi khác khóa; chỉ xét hồ sơ ánh xạ danh tính đã phê duyệt nếu tình huống có cung cấp |
| Nút xác nhận vừa sửa mã vừa hoàn tất | Gộp quyền sửa với quyền kiểm tra khiến không biết nội dung nào đã được xác nhận | Sai: đổi mã ngay khi bấm xác nhận → Đúng: tác nhân có quyền tạo bản sửa có liên kết, sau đó kiểm tra lại toàn bộ bộ tham chiếu |
| Mất phản hồi thì tạo khóa yêu cầu mới ngay | Nhầm chưa nhận phản hồi với chưa xử lý, có thể sinh xác nhận trùng | Sai: phát sinh yêu cầu mới để đoán kết quả → Đúng: gửi lại nguyên khóa, nguyên nội dung hoặc tra quyết định đã ghi trước khi xử lý tiếp |
| Hủy bằng cách xóa dòng | Dùng xóa dữ liệu thay sự kiện nghiệp vụ làm đứt liên kết thông điệp, viện phí và quyết định cũ | Sai: xóa `LINE-A` và lịch sử → Đúng: ghi sự kiện hủy có quyền, giữ bản cũ; chỉ chuyển liên kết cần thiết sang xem xét tài chính |
| Dùng `ADMIN_MATCHED` cho cả tồn thực tế, chuyên môn và thanh toán | Một trạng thái bị mở rộng quá phạm vi khiến bên nhận thực hiện quyết định chưa có căn cứ | Sai: tự chốt bảo hiểm sau khớp mã → Đúng: ghi phạm vi hành chính và dùng trạng thái riêng cho các quy trình khác |

## Bài thực hành

Các bài là **bốn tình huống độc lập**, không kế thừa dữ liệu hay kết quả của nhau hoặc của sản phẩm mẫu. Chỉ phân tích định danh, phiên bản và bằng chứng hành chính; không bổ sung đối tượng thực, thông số sử dụng, số lượng hoặc phép quy đổi.

### Bài 1. Khóa giống một phần, nhãn giống hoàn toàn

**Đầu vào:** nguồn `LINE-N@line-n1` trỏ `CATALOG-N/CAT-N@cat-n1`, đơn vị `VIRTUAL-INV/U-INV-N`. Thông điệp giữ đúng phiên bản dòng, mã mục và mã đơn vị nhưng ghi `CATALOG-M/CAT-N@cat-n1`. Cả hai không gian mã đều tra được một mục có nhãn “Nhãn N”; chưa có hồ sơ ánh xạ đồng nhất. Ngữ cảnh và quyền hợp lệ, dữ liệu không đổi trong lúc kiểm tra.

**Đầu ra:** lập bảng so bốn nhóm khóa (dòng, không gian danh mục/mục, bản danh mục, đơn vị tồn ảo); chọn trạng thái và mã lý do; nêu bằng chứng và đầu mối cần làm rõ. Không sửa mã theo phỏng đoán.

### Bài 2. Sai mã đơn vị và phiên bản đến muộn

**Đầu vào:** dòng `LINE-Q@line-r4` trỏ `CATALOG-Z/CAT-Q@cat-r2`, đơn vị tồn ảo `U-INV-Q`. Bên nhận tra được danh mục nhưng thông điệp ghi `U-INV-R`. Trong khi chờ xử lý, dòng nguồn bị thay bởi `line-r5`. Chưa có bằng chứng ánh xạ đồng nhất và chưa biết nội dung `line-r5`; không có vấn đề quyền truy cập.

**Đầu ra:** trả lời đủ năm yêu cầu:

1. Liệt kê những điều đã biết, điều còn thiếu và điều không được tự suy diễn.
2. Đề xuất trạng thái và mã lý do cho lần kiểm tra đang mở.
3. Xác định bằng chứng cần giữ và đầu mối dữ liệu cần yêu cầu làm rõ.
4. Giải thích vì sao sửa riêng mã đơn vị tồn ảo trong thông điệp cũ chưa đủ để xác nhận dòng hiện hành.
5. Nếu có dòng viện phí liên quan, chỉ ra thông tin liên kết nào cần giữ và quyết định tài chính nào chưa được phép suy ra.

### Bài 3. Phân biệt gửi lại với xung đột nội dung

**Đầu vào:** `DEC-R` đã ghi `ADMIN_MATCHED` cho `EX-R`, khóa `KEY-R`, dòng `LINE-R@line-r1`, danh mục `CATALOG-R/CAT-R@cat-r1`, đơn vị `VIRTUAL-INV/U-INV-R`, ngữ cảnh `PAT-R/ENC-R/FAC-R`, chính sách `POL-R`. Phản hồi bị mất. Sau đó nhận hai thông điệp độc lập: (a) cùng `KEY-R`, nguyên nội dung cũ; (b) cùng `KEY-R` nhưng đổi đơn vị thành `U-INV-S`. Người gửi có quyền tra kết quả; các bằng chứng gốc còn đủ.

**Đầu ra:** lập bảng xử lý (a)/(b), cho biết có tạo quyết định xác nhận mới hay không, phản hồi gì, lưu bằng chứng gì. Nêu cách gửi một bản sửa hợp lệ nếu người gửi thực sự muốn thay nội dung thông điệp, nhưng không tự quyết định giá trị đơn vị mới.

### Bài 4. Thiết kế ranh giới sau xác nhận hành chính

**Đầu vào:** `DEC-S` xác nhận `LINE-S@line-s2` trong `FAC-S`; dòng không đổi. Tác nhân ngoài cơ sở không có quyền xem dòng này nhưng yêu cầu lấy toàn bộ hồ sơ vì biết mã `DEC-S`. Độc lập với yêu cầu đó, cơ sở nhận bản kết quả `RES-S@res-s2` thay `res-s1` và sự kiện hủy dịch vụ `SRV-S` đã thu theo `CHG-S`; `CHG-S` thuộc `SRV-S`, không phải `LINE-S`. Chưa có quyết định hoàn hoặc phân bổ trách nhiệm mới.

**Đầu ra:** thiết kế bảng bốn quyết định cho yêu cầu truy cập, kết quả điều chỉnh, dòng đơn và khoản thu dịch vụ. Với mỗi quyết định, ghi được làm gì, không được suy ra gì và bằng chứng giữ lại; viết hai tiêu chí Given–When–Then kiểm chứng quyền và ranh giới tài chính.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Dòng `LINE-N@line-n1` khớp; mã mục cùng là `CAT-N` nhưng **bộ không gian/mục không khớp** (`CATALOG-N` khác `CATALOG-M`); chuỗi phiên bản bằng nhau không làm hai danh mục thành một; khóa đơn vị giữ nguyên. Ghi `HOLD` với `CATALOG_ID_HOLD`, chưa kết luận các khóa thuộc mục gửi có hợp lệ như một bộ hay không nếu chưa đối chiếu đầy đủ. Giữ bản nguồn, bản gửi, kết quả tra hai không gian và kết quả chưa có ánh xạ. Chuyển bên gửi/quản trị dữ liệu kiểm tra tham chiếu; không tự chọn không gian chỉ vì nhãn giống nhau. Bản sửa phải dựa vào nguồn đã xác minh và được kiểm tra lại.

**Bài 2.**

1. Đã biết đơn vị gửi khác đơn vị trên `line-r4`, bản danh mục cũ tra được và dòng đã có `line-r5`. Chưa biết nội dung, hiệu lực và bộ tham chiếu của bản mới; chưa có bằng chứng ánh xạ. Không suy ra hai đơn vị tương đương, bản mới giữ nguyên danh mục hoặc phí đã được xác nhận.
2. Kết quả kiểm tra đơn vị ban đầu là `HOLD/UNIT_IDENTITY_HOLD`. Khi phát hiện thay đổi trước bước ghi cuối, trả `RECHECK_REQUIRED` theo ADM-FINAL, giữ lỗi đã quan sát trong bằng chứng. Nếu một yêu cầu mới vẫn gửi `line-r4` khi `line-r5` đã hiện hành, đó là `HOLD/STALE_LINE_HOLD` theo ADM-REV. Các kết quả thuộc những thời điểm kiểm tra khác nhau, không ghi đồng thời `ADMIN_MATCHED`.
3. Giữ yêu cầu cũ, khóa nguồn/danh mục/đơn vị đã đọc, bằng chứng thay phiên bản, thứ tự sự kiện và người xử lý. Hỏi chủ thể quản lý dòng về `line-r5`; bên gửi xác minh nội dung thông điệp; quản trị danh mục chỉ làm rõ danh tính dữ liệu theo quyền.
4. Sửa riêng đơn vị trên bản gửi cũ không chứng minh điều gì về `line-r5`. Phải đọc đúng nguồn hiện hành, tạo thông điệp phù hợp có quan hệ tới lần trước và kiểm tra lại, gồm cả bước chốt phiên bản.
5. Giữ mã dòng viện phí nếu có, liên kết dòng nguồn/phiên bản và quyết định hành chính liên quan. Chưa được suy ra giá, bảo hiểm chấp nhận, phần người bệnh/cơ sở chịu hoặc quyền hoàn, vì quy trình tài chính chưa ra quyết định riêng.

**Bài 3.** Với (a), trả `DEC-R` đã ghi, không tạo xác nhận mới; giữ dấu vết lần gửi lại và quan hệ tới `EX-R`. Phản hồi thể hiện rõ đây là kết quả đã lưu cho bộ tham chiếu cũ, không phải phép kiểm chứng hiện trạng mới. Với (b), chặn `EXCHANGE_CONFLICT`, không thay `DEC-R` hoặc đơn vị trong nguồn; lưu khóa và bằng chứng hai nội dung khác nhau theo phạm vi được phép xem. Một bản sửa hợp lệ cần mã trao đổi/khóa mới, liên kết bản trước, tác nhân có quyền và nội dung được đối chiếu lại với nguồn hiện hành; khóa mới không miễn kiểm tra và không cho phép tự chọn đơn vị khác.

**Bài 4.**

| Quyết định | Được làm | Không được suy ra | Bằng chứng |
|---|---|---|---|
| Truy cập từ ngoài cơ sở | Từ chối theo quyền, phản hồi tối thiểu không tiết lộ dữ liệu dòng/hồ sơ | Biết mã quyết định đồng nghĩa có quyền đọc | Tác nhân, phạm vi, quyết định từ chối và lý do tối thiểu |
| Kết quả điều chỉnh | Lưu `res-s2` nối `res-s1` trong chuỗi kết quả, theo quyền riêng | Đã đổi danh mục trên dòng đơn | Liên kết phiên bản kết quả và sự kiện sửa |
| `LINE-S@line-s2` | Giữ lịch sử `DEC-S` cho bản đã kiểm tra; chỉ mở kiểm tra mới khi có căn cứ và quyền | Hủy dịch vụ hay sửa kết quả tự hủy/sửa dòng | Bộ tham chiếu đã kiểm tra và bằng chứng dòng không đổi |
| Thu dịch vụ `CHG-S` | Giữ giao dịch, nối sự kiện hủy `SRV-S` tới hồ sơ xem xét tài chính | Tự hoàn, tự chuyển phần chịu sang người bệnh hoặc ghi `CHG-S` thành phí dòng đơn | Dịch vụ gốc, khoản thu, sự kiện hủy, hồ sơ xem xét và quyết định tài chính khi có |

Tiêu chí 1: **Given** tác nhân không có quyền `FAC-S`; **When** yêu cầu toàn bộ hồ sơ bằng mã `DEC-S`; **Then** từ chối không trả nội dung hoặc chi tiết xác thực sự tồn tại của hồ sơ, lưu nhật ký từ chối tối thiểu. Tiêu chí 2: **Given** `CHG-S` đã thu và chỉ có sự kiện hủy `SRV-S`; **When** xử lý liên kết; **Then** giữ khoản thu, tạo liên kết xem xét điều chỉnh/hoàn, không tự hoàn và không đổi `LINE-S` vì chưa có quyết định tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mục có tồn tại trong danh mục” chưa đủ để xác nhận thông điệp khớp dòng nguồn?
2. Phiên bản dòng, phiên bản danh mục và phiên bản chính sách giải thích ba điều khác nhau nào?
3. Không tra được một bản danh mục có đồng nghĩa mục đã ngừng hoạt động không? Vì sao?
4. `HOLD` khác `UNIT_IDENTITY_HOLD` như thế nào, và xử lý xong một lý do có đủ để thoát chờ không?
5. Vì sao nhận lại kết quả cũ bằng khóa gửi lại không phải kiểm tra lại hiện trạng?
6. Lịch sử sửa quyết định và nhật ký truy cập có thể thay thế nhau không?
7. Khớp toàn bộ mã có đủ để kết luận bên bảo hiểm chấp nhận hoặc người bệnh phải thanh toán không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Một mục có thể tồn tại và tra duy nhất nhưng vẫn khác mục trên dòng nguồn. Phải so bộ không gian mã/mục, bản tham chiếu và mã đơn vị tồn ảo trong đúng ngữ cảnh, không chỉ kiểm tra có trong danh mục.
2. Phiên bản dòng xác định nội dung dòng đã đọc; phiên bản danh mục xác định bản phát hành dùng để nhận diện mục; phiên bản chính sách giải thích bộ quy tắc đã cho phép kiểm tra. Chúng có vòng đời riêng nên không tăng hoặc thay thế lẫn nhau.
3. Không. Có thể thiếu quyền, thiếu bản lịch sử hoặc lỗi truy xuất; thiếu bằng chứng không xác định trạng thái đối tượng. Giữ chờ có lý do và tìm đúng bằng chứng thay vì đoán hoặc tự thay bản mới nhất.
4. `HOLD` là trạng thái xử lý, còn `UNIT_IDENTITY_HOLD` là một lý do. Chỉ được thoát chờ sau khi các kiểm tra liên quan đều đạt và phiên bản còn hiệu lực ở lúc ghi; sửa một lỗi không làm các lỗi còn lại biến mất.
5. Phản hồi gửi lại chỉ cho biết quyết định đã lưu đối với bộ tham chiếu trước đó. Nguồn có thể đã thay đổi sau khi ghi; một yêu cầu xác minh hiện trạng phải qua quyền, phiên bản và chính sách của lần kiểm tra mới.
6. Không. Lịch sử nguồn gốc giải thích ai tạo/sửa phiên bản quyết định, từ dữ liệu nào; nhật ký sự kiện giải thích việc truy cập và các hành động hệ thống. Hai nhóm có liên hệ nhưng phục vụ câu hỏi truy vết khác nhau nên cần giữ đúng bằng chứng cho mỗi nhóm.
7. Không. Đó chỉ là một bằng chứng hành chính; quy trình tài chính còn phải xác nhận phần từng bên chịu và tách đề nghị, chấp nhận, đã thu/nhận, điều chỉnh hoặc hoàn. Không được tự dồn khoản chưa được chấp nhận sang người bệnh.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi quyết định ghi đúng hồ sơ, lượt khám, dòng và phiên bản; không dùng lịch hẹn thay cho lượt khám.
- [ ] Bộ không gian mã/mục danh mục được so với nguồn, không nối bằng nhãn và không chỉ kiểm tra mục có tồn tại.
- [ ] Bản danh mục được tham chiếu tra lại được; bản chính sách kiểm tra được lưu riêng.
- [ ] Mã đơn vị tồn ảo được đối chiếu chính xác; không có số lượng, tỷ lệ, phép quy đổi hay suy luận thay thế đối tượng thực.
- [ ] Kiểm thử dòng hoặc chính sách đổi chen ngang trả `RECHECK_REQUIRED`, không lưu xác nhận từ bộ dữ liệu cũ.
- [ ] Gửi lại nguyên khóa/nguyên nội dung trả đúng quyết định cũ; cùng khóa khác nội dung bị chặn và giữ bằng chứng.
- [ ] Bản sửa có khóa riêng, tác nhân, lý do và liên kết bản trước; không sửa âm thầm nguồn hoặc xóa quyết định lỗi.
- [ ] Phản hồi từ chối truy cập không tiết lộ dữ liệu ngoài phạm vi; quyền sửa và phê duyệt danh mục được tách.
- [ ] `ADMIN_MATCHED` chỉ mô tả phạm vi hành chính; không xác nhận cấp phát, tồn thực tế hoặc nội dung chuyên môn.
- [ ] Hủy dịch vụ đã thu giữ khoản thu và chuyển xem xét tài chính riêng; không tự hoàn hoặc đổi phần mỗi bên chịu.
- [ ] Gộp hồ sơ cần người phê duyệt và lưu quan hệ trước/sau; sửa kết quả giữ chuỗi phiên bản và không tự sửa dòng đơn.
- [ ] Ca kiểm thử lưu cả trạng thái cuối và bằng chứng phiên bản; toàn bài chỉ dùng mã giả lập và không chứa hướng dẫn chẩn đoán/điều trị.

## Tóm tắt

Giao nhận đúng dòng trong phạm vi bài là giao nhận **đúng tham chiếu dữ liệu**: đúng ngữ cảnh, định danh, phiên bản và mã đơn vị tồn ảo. Khi thiếu hoặc khác bằng chứng, giữ ngoại lệ rõ lý do và chuyển đúng chủ thể có quyền. Bản sửa phải có quan hệ với bản trước; xác nhận cũ không tự áp dụng cho dòng mới.

Tách kết quả kiểm tra hành chính khỏi hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ, kết quả và quyết định viện phí. Nhờ đó có thể giải thích điều gì đã được kiểm tra mà không biến việc khớp danh mục thành xác nhận chuyên môn hoặc hành động cấp phát thực tế.

Các trạng thái, mã lỗi, mã đơn vị tồn ảo, tên trường tùy biến và chính sách nêu trong bài là thiết kế minh họa, không phải mã chuẩn FHIR, quy định pháp lý hoặc hướng dẫn vận hành cấp phát.

## Tài liệu tham khảo

Các trang dưới đây là bản FHIR R4 v4.0.1 cố định. Chỉ vận dụng phần nhận diện, tham chiếu và truy nguyên dữ liệu được mô tả; không lấy ví dụ hoặc trường chuyên môn của nguồn để bổ sung thao tác thực tế vào bài.

- [HL7 FHIR R4 Medication](https://hl7.org/fhir/R4/medication.html): tham khảo phần nhận diện và mã đối tượng. Bài không sử dụng các trường mô tả chuyên môn của tài nguyên.
- [HL7 FHIR R4 Resource References](https://hl7.org/fhir/R4/references.html): tham khảo phân biệt định danh, phần hiển thị và tham chiếu phiên bản.
- [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo truy nguyên phiên bản và ranh giới với nhật ký sự kiện.

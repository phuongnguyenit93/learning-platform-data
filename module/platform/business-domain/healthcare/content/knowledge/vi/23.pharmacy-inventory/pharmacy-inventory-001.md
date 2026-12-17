# Danh mục thuốc vận hành và ánh xạ mã giữa kê đơn, kho và thanh toán

> **Trọng tâm bài học:** Đặc tả đường liên kết từ mã nguồn qua SKU vận hành đến mã phí bằng định danh đầy đủ, phạm vi và phiên bản được phê duyệt. **Nguyên tắc cốt lõi:** Ánh xạ mã không phải quyết định tương đương chuyên môn; một thay đổi danh mục cũng không được tự sửa chứng từ, phần mỗi bên chịu hoặc tiền đã thu trong quá khứ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt danh mục nguồn, SKU, mã phí, dòng yêu cầu, sự kiện nghiệp vụ và chứng từ thu/hoàn bằng vai trò cùng định danh riêng.
- Thiết kế khóa tra cứu và bản ghi ánh xạ có hướng, đủ phiên bản, phạm vi, hiệu lực và bằng chứng phê duyệt.
- Xác định kết quả `RESOLVED`, `UNMAPPED`, `AMBIGUOUS` hoặc `BLOCKED` từ dữ kiện cụ thể mà không đoán mã đích.
- Kiểm chứng việc phát lại sự kiện, tiếp nhận muộn và công bố phiên bản mới không làm mất snapshot hoặc sinh phí lặp.
- Đối chiếu nghĩa vụ, tiền nhận, khoản chờ hoàn và công nợ của từng bên trước và sau điều chỉnh tài chính đã duyệt.
- Viết tiêu chí nghiệm thu về tách nhiệm vụ, quyền đọc lịch sử và bảo toàn chuỗi chứng từ khi hợp nhất hồ sơ hoặc sửa kết quả.

## 1. Phạm vi: liên kết đúng dữ liệu, không suy diễn chuyên môn

Một dòng trên hệ thống kê đơn có thể mang mã khác với mã trong danh mục kho và mã tính phí. Vấn đề vận hành không phải là làm cho mọi hệ thống dùng cùng một chuỗi ký tự. Vấn đề là chứng minh một giao dịch đã đi qua **đúng định danh, đúng phiên bản, đúng phạm vi cơ sở và đúng quy tắc tài chính**.

Bài này thuộc phân tích nghiệp vụ vận hành cơ sở y tế. Người học tập trung vào thiết kế danh mục, hợp đồng ánh xạ, điểm kiểm soát, truy vết và đối chiếu tài chính. Kiến thức BA nền tảng không được trình bày lại.

> **Ranh giới bắt buộc:** Tất cả mã, nhãn, chứng từ và số tiền dưới đây là giả lập. `RX-A`, `SKU-A`, `BILL-A` chỉ là định danh trừu tượng để phân tích dữ liệu. Không có tên thuốc thật, hàm lượng, liều, số lượng dùng thuốc, quy đổi đơn vị, quyết định thay thế, điều kiện bảo quản hay nghiệp vụ mua sắm. Một ánh xạ mã vận hành không chứng minh các sản phẩm tương đương điều trị và không cho phép cấp phát hay sử dụng thuốc. Các quyết định chuyên môn nằm ngoài bài.

Đầu ra mong muốn của việc phân tích là một bộ quy tắc trả lời được:

- Ai sở hữu danh mục nguồn, danh mục SKU và danh mục mã phí?
- Một mã được nhận diện bằng những thành phần nào, có hiệu lực trong ngữ cảnh nào?
- Khi nào hệ thống chọn được đúng một đường liên kết; khi nào phải giữ chờ?
- Chứng từ cũ còn tái hiện được sau khi danh mục thay đổi không?
- Một sửa đổi mã ảnh hưởng đến khoản thu, trách nhiệm người bệnh và bên chi trả ra sao?

## 2. Những đối tượng không được gộp làm một

### 2.1. Phân biệt danh mục với chứng từ phát sinh

| Đối tượng | Vai trò trong vận hành | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Danh mục của hệ thống kê đơn | Tập mã mà hệ thống nguồn sử dụng để định danh dòng yêu cầu | Chưa chứng minh giao dịch kho hoặc khoản thu đã phát sinh |
| Danh mục SKU vận hành của kho | Định danh trừu tượng mà hệ thống kho quản lý | Không tự xác nhận nội dung chuyên môn của dòng yêu cầu |
| Danh mục mã phí | Phân loại dòng tính phí, gắn quy tắc tài chính có phiên bản | Không tự xác định đã thu tiền hoặc bên bảo hiểm đã chấp nhận |
| Bản ghi ánh xạ | Khẳng định liên kết có hướng giữa hai định danh, trong ngữ cảnh xác định | Không phải chứng từ cấp phát, hóa đơn hay quyết định chuyên môn |
| Dòng yêu cầu `ORD-A/L-A` | Một dòng chứng từ nguồn cụ thể | Không phải bản thân mã danh mục `RX-A` |
| Sự kiện kho `EVT-A` | Tham chiếu nghiệp vụ đã được hệ thống có thẩm quyền ghi nhận | Không phải tự động là khoản đã thanh toán |
| Dòng phí `CHG-A` | Căn cứ vận hành cho bước tính phí | Không đồng nhất với hóa đơn, thanh toán tiền hoặc kết quả đối soát |
| Phân bổ trách nhiệm chi trả | Xác định phần người bệnh và bên chi trả theo bộ quy tắc giả lập | Không phải bằng chứng bên chi trả đã chuyển tiền |

FHIR R4 cũng tách dữ liệu phục vụ tính phí khỏi giao dịch tài chính thực tế: `ChargeItem` hỗ trợ xử lý tính phí và phân bổ chi phí, không tự nó là một giao dịch chuyển tiền. Đây là điểm tham chiếu mô hình, không phải yêu cầu mọi hệ thống phải triển khai FHIR. [HL7 FHIR R4 – ChargeItem](https://hl7.org/fhir/R4/chargeitem.html)

### 2.2. Giữ chuỗi ngữ cảnh người bệnh

Hệ thống cần giữ các định danh riêng:

```text
Hồ sơ người bệnh PAT-A
  └─ Lịch hẹn APT-A                  (có thể không có ở một số luồng)
       └─ Lượt khám ENC-A
            ├─ Dòng yêu cầu ORD-A/L-A
            │    └─ Sự kiện kho EVT-A
            │         └─ Dòng phí CHG-A
            └─ Chỉ định dịch vụ SRV-A
                 └─ Kết quả RES-A, phiên bản RES-A/v2
```

Đây là sơ đồ tham chiếu chứng từ, không mô tả thao tác điều trị. `APT-A` không thay thế `ENC-A`; mã danh mục không thay thế ID dòng yêu cầu; kết quả `RES-A` không phải sự kiện kho. Một kết quả được điều chỉnh lên phiên bản mới không tự động đổi SKU, mã phí hoặc nghĩa vụ thanh toán của dòng khác.

Nếu hai lịch hẹn có cùng người bệnh và khung lịch, hệ thống xử lý kiểm tra trùng lịch ở luồng đặt hẹn; không khử trùng sự kiện kho bằng tiêu chí đó. Nếu `PAT-A` được xác nhận trùng với `PAT-B`, việc hợp nhất tham chiếu phải qua phê duyệt của người có quyền, giữ quan hệ nguồn và nhật ký. Không xóa lịch sử chứng từ hoặc chạy lại tính phí chỉ vì thay định danh người bệnh chuẩn.

Trong tham chiếu FHIR R4, `MedicationDispense` có thể liên kết tới `MedicationRequest` qua `authorizingPrescription`, giúp minh họa việc tách chứng từ yêu cầu và sự kiện đáp ứng yêu cầu. Bài chỉ sử dụng ý tưởng liên kết định danh, không triển khai nội dung hướng dẫn sử dụng thuốc. [HL7 FHIR R4 – MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html)

## 3. Khóa định danh: không tra cứu bằng tên hiển thị

### 3.1. Mã phải đi cùng không gian mã và phiên bản

Hai hệ thống có thể cùng dùng chuỗi `A01` nhưng chỉ hai đối tượng khác nhau. Vì vậy, khóa tra cứu trong bài được quy ước là:

```text
CodeKey = (catalog_namespace, catalog_version, code)
```

Ví dụ:

| Tầng | Namespace giả lập | Phiên bản | Mã | Nhãn hiển thị giả lập |
|---|---|---|---|---|
| Nguồn kê đơn | `urn:demo:order-catalog` | `R7` | `RX-A` | Mục nguồn A |
| Kho | `urn:demo:warehouse-catalog` | `K4` | `SKU-A` | Mục kho A |
| Thanh toán | `urn:demo:billing-catalog` | `B3` | `BILL-A` | Nhóm phí A |

Trong FHIR R4, kiểu dữ liệu `Coding` có các thành phần `system`, `version`, `code` và `display`. Bài vận dụng cách phân biệt mã với nhãn, đồng thời đặt quy tắc nội bộ chặt hơn là bắt buộc xác định phiên bản khi tra cứu. Không nên hiểu rằng chuẩn yêu cầu mọi bản ghi `Coding` đều bắt buộc có `version`. [HL7 FHIR R4 – Coding](https://hl7.org/fhir/R4/datatypes.html#Coding)

Nhãn có thể thay đổi cách viết để dễ tìm kiếm nhưng không được dùng làm khóa ghép. Nếu nhãn đổi mà ý nghĩa định danh không đổi, ghi nhận phiên bản/nhật ký thay đổi theo chính sách danh mục. Nếu ý nghĩa thay đổi, chủ sở hữu danh mục phải xác định có cần mã mới; không tái sử dụng mã đã có lịch sử cho một ý nghĩa khác.

### 3.2. Tách những phiên bản thường bị nhầm

| Phiên bản | Trả lời câu hỏi |
|---|---|
| `catalog_version` | Định danh được giải thích theo bản danh mục nào? |
| `mapping_version` | Bộ liên kết nào đã được dùng để dịch mã? |
| `financial_rule_version` | Bộ quy tắc tài chính nào đã tạo giá trị dòng phí? |
| `document_revision` | Chứng từ nguồn đã sửa nội dung ở lần nào? |
| `record_revision` | Bản ghi kỹ thuật đã thay đổi bao nhiêu lần, dùng kiểm soát ghi đồng thời ra sao? |

Không dùng `record_revision` thay cho phiên bản danh mục. Một lần bổ sung ghi chú kiểm toán có thể làm tăng revision kỹ thuật nhưng không làm thay đổi mã đích của ánh xạ.

## 4. Ánh xạ có hướng và có mục đích

### 4.1. Hai bước ánh xạ tách biệt

```mermaid
flowchart LR
    O["Dòng yêu cầu: RX-A / R7"] --> M1["MAP-OK / v1: liên kết mã vận hành"]
    M1 --> K["SKU-A / K4"]
    K --> M2["MAP-KB / v3: phân loại tính phí"]
    M2 --> B["BILL-A / B3"]
    B --> F["Quy tắc tài chính FIN-A / v1"]
    F --> C["Dòng phí CHG-A: phân bổ trách nhiệm riêng"]
```

Đường `RX-A → SKU-A` và đường `SKU-A → BILL-A` có chủ sở hữu, ngữ cảnh và vòng đời riêng. Kết quả ở bước đầu không được thay cho việc kiểm tra bước sau. Có ánh xạ sang mã phí không có nghĩa dòng đó chắc chắn được tính tiền, được bảo hiểm chấp nhận hoặc đã có sự kiện nghiệp vụ hợp lệ.

Ánh xạ nhiều SKU vào cùng một nhóm phí có thể hợp lệ cho mục đích tài chính. Tuy nhiên, tra ngược từ nhóm phí đó không xác định được SKU ban đầu. Tương tự, việc một mã nguồn có các đích khác nhau theo cơ sở không cho phép hệ thống tự chọn đích dựa vào tên gần giống.

FHIR R4 mô tả `ConceptMap` là ánh xạ có hướng, phụ thuộc ngữ cảnh sử dụng; không được mặc nhiên coi ánh xạ ngược cũng hợp lệ. Một mã nguồn có thể có nhiều đích hoặc không có đích hợp lệ. Trong bài, mọi quan hệ chỉ là liên kết phục vụ vận hành/tài chính, không là tuyên bố tương đương điều trị. [HL7 FHIR R4 – ConceptMap](https://hl7.org/fhir/R4/conceptmap.html)

### 4.2. Cấu trúc bản ghi ánh xạ tối thiểu

| Nhóm trường | Trường đề xuất | Lý do cần có |
|---|---|---|
| Định danh | `mapping_id`, `mapping_version` | Truy lại chính xác bản liên kết đã sử dụng |
| Nguồn | Namespace, phiên bản, mã nguồn | Chặn va chạm mã giữa hệ thống |
| Đích | Namespace, phiên bản, mã đích | Không lẫn danh mục kho và danh mục phí |
| Phạm vi | Cơ sở, tổ chức, loại luồng, mục đích | Chỉ áp dụng trong ngữ cảnh được phê duyệt |
| Hiệu lực | `effective_from`, `effective_to` | Chọn theo thời điểm nghiệp vụ được quy định |
| Vòng đời | Trạng thái, chủ sở hữu, người duyệt | Không dùng bản nháp hoặc bản đã bị chặn |
| Bằng chứng | ID yêu cầu thay đổi, căn cứ xác nhận liên kết | Có người chịu trách nhiệm về dữ liệu |
| Lưu vết | Người tạo/sửa/duyệt, thời điểm, lý do | Giải thích được thay đổi và kiểm soát phân quyền |

Bản ghi minh họa dưới đây là mô hình nội bộ, **không phải tài nguyên FHIR hợp lệ để gửi thẳng**:

```json
{
  "mapping_id": "MAP-OK",
  "mapping_version": "v1",
  "purpose": "operational-code-link",
  "source": {
    "namespace": "urn:demo:order-catalog",
    "catalog_version": "R7",
    "code": "RX-A"
  },
  "target": {
    "namespace": "urn:demo:warehouse-catalog",
    "catalog_version": "K4",
    "code": "SKU-A"
  },
  "scope": {"facility_id": "FAC-A", "flow": "FLOW-A"},
  "effective_from": "2030-04-01T00:00:00+07:00",
  "effective_to": "2030-05-01T00:00:00+07:00",
  "status": "ACTIVE",
  "approved_change_id": "CHGREQ-A",
  "approved_by": "ROLE-APPROVER-A"
}
```

Không đặt giá, phần bảo hiểm chịu hay tiền đã thu vào bản ánh xạ nguồn-kho. Các dữ liệu đó thuộc bản quy tắc tài chính và chứng từ phân bổ/thu tiền riêng.

### 4.3. Quy tắc chọn kết quả

Trong thiết kế giả lập này, khoảng hiệu lực được hiểu là **bao gồm đầu, không bao gồm cuối**: `[effective_from, effective_to)`. `effective_to` rỗng nghĩa là chưa xác định thời điểm kết thúc, không có nghĩa bỏ qua mọi kiểm soát trạng thái.

Một lần giải mã phải nhận đủ khóa nguồn, cơ sở, loại luồng, mục đích và thời điểm nghiệp vụ. Kết quả được phân loại:

| Số bản ghi phù hợp | Kết quả nghiệp vụ | Xử lý dữ liệu được phép |
|---|---|---|
| Không có | `UNMAPPED` | Giữ chờ phần liên kết/tính phí liên quan; trả mã lý do và mở yêu cầu rà soát |
| Một bản hợp lệ | `RESOLVED` | Lưu bằng chứng lựa chọn và chuyển sang bước kiểm tra tiếp theo |
| Hơn một bản | `AMBIGUOUS` | Chặn tự động chọn; chuyển chủ sở hữu danh mục xử lý xung đột |
| Có bản nhưng bị khóa hoặc tham chiếu đích không hợp lệ | `BLOCKED` | Không tiếp tục bằng bản ghi đó; giữ thông tin phục vụ điều tra |

Không dùng quy tắc “lấy bản mới nhất” để che xung đột. Nếu có một ngoại lệ và một quy tắc chung cùng khớp, chính sách phải định nghĩa độ ưu tiên rõ ràng, kiểm thử được và được phê duyệt. Nếu chưa định nghĩa, coi là mơ hồ.

**Giữ chờ ở đây là trạng thái xử lý dữ liệu tự động**, không phải khuyến nghị trì hoãn chăm sóc hoặc chỉ dẫn xử lý người bệnh. Hệ thống phải thông báo đầu mối có thẩm quyền theo quy trình của cơ sở.

## 5. Vòng đời danh mục và quy tắc thời gian

Một vòng đời có thể dùng cho **bản ghi ánh xạ** là:

```text
DRAFT → REVIEWED → APPROVED → SCHEDULED → ACTIVE → RETIRED
                                              └→ BLOCKED
```

Các tên trên là đề xuất nội bộ, không phải bộ mã trạng thái FHIR. Trạng thái ánh xạ không đồng nhất với trạng thái dòng yêu cầu, sự kiện kho hay khoản thu.

- Người soạn tạo bản nháp, không tự làm bản đó có hiệu lực.
- Người kiểm tra xác nhận định danh, phạm vi và mốc hiệu lực.
- Người duyệt chịu trách nhiệm cho phép công bố; áp dụng nguyên tắc người lập khác người duyệt.
- Khi kích hoạt, hệ thống kiểm tra đích còn hợp lệ và không có khoảng hiệu lực chồng lấn trong cùng ngữ cảnh.
- Khi ngừng sử dụng, giữ bản cũ để đọc lịch sử, không xóa cứng chứng từ đã tham chiếu.
- Nếu phát hiện lỗi, chặn sử dụng mới và lập danh sách giao dịch bị ảnh hưởng. Sửa lịch sử là quy trình điều chỉnh riêng, không phải tác dụng ngầm của thao tác sửa danh mục.

### 5.1. Thời điểm nghiệp vụ khác thời điểm nhận thông điệp

Cơ sở giả lập quy định ánh xạ nguồn-kho được chọn theo thời điểm của sự kiện nghiệp vụ được chứng từ xác nhận. Bộ quy tắc tài chính cũng có thời điểm áp dụng được xác định riêng. Không tự mặc định cả hai cùng dùng thời điểm máy chủ nhận thông điệp.

Ví dụ, sự kiện `EVT-A` có thời điểm nghiệp vụ trong tháng 4 nhưng được tiếp nhận lại sau ngày bắt đầu tháng 5. Nếu đây là gửi lại cùng một sự kiện, hệ thống trả kết quả đã xử lý theo snapshot cũ, không đổi sang danh mục tháng 5. Nếu đây là lần tiếp nhận đầu tiên và cần áp dụng phiên bản lịch sử, hệ thống phải có đủ bằng chứng về thời điểm nghiệp vụ và chính sách tiếp nhận muộn. Nếu thiếu, giữ chờ thay vì đoán phiên bản.

Bản cũ `RETIRED` vẫn được đọc để truy vết. Việc cho phép dùng bản đó trong **một giao dịch tiếp nhận muộn mới** cần chính sách riêng; không coi `RETIRED` là tự động hợp lệ cho mọi yêu cầu quá khứ.

### 5.2. Snapshot cần giữ trên giao dịch

Một dòng đã xử lý cần lưu hoặc tham chiếu bất biến tới:

```text
PAT-A, ENC-A, ORD-A/L-A và revision nguồn
EVT-A, hệ thống phát, thời điểm nghiệp vụ, thời điểm nhận
Khóa mã nguồn R7/RX-A
MAP-OK/v1 → K4/SKU-A
MAP-KB/v3 → B3/BILL-A
FIN-A/v1 → bằng chứng tạo dòng phí CHG-A
Bộ phân bổ ALLOC-A/v1 và từng bên chịu
Khóa chống xử lý lặp, correlation_id, người/hệ thống thực hiện
```

Snapshot không có nghĩa sao chép toàn bộ hồ sơ người bệnh vào danh mục. Chỉ giữ dữ liệu và tham chiếu cần thiết; hạn chế quyền đọc các chứng từ có thông tin người bệnh.

## 6. Hợp đồng tích hợp và chống tính phí lặp

Một thông điệp minh họa chỉ nên chứa các định danh vận hành cần thiết:

```json
{
  "event_id": "EVT-A",
  "source_system": "SYS-WH-A",
  "event_revision": "1",
  "event_type": "OPERATIONAL_EVENT_CONFIRMED",
  "facility_id": "FAC-A",
  "flow": "FLOW-A",
  "patient_ref": "PAT-A",
  "encounter_ref": "ENC-A",
  "order_line_ref": "ORD-A/L-A",
  "order_line_revision": "1",
  "occurred_at": "2030-04-15T09:00:00+07:00",
  "source_code": {
    "namespace": "urn:demo:order-catalog",
    "catalog_version": "R7",
    "code": "RX-A"
  },
  "correlation_id": "CORR-A"
}
```

Tên sự kiện là nhãn giả lập cho tích hợp, không chỉ dẫn thao tác cấp phát. Một triển khai thật phải xác định rõ sự kiện do hệ thống nào có thẩm quyền phát và cần những xác nhận nghiệp vụ nào trước khi được ghi nhận.

Quy tắc cần đặc tả:

1. **Chống lặp:** Khóa `(source_system, event_id, event_revision)` xác định một lần tiếp nhận nghiệp vụ. Gửi lại cùng khóa và cùng nội dung trả kết quả cũ, không tạo thêm dòng phí.
2. **Phát hiện xung đột:** Cùng khóa nhưng payload khác bị từ chối và ghi cảnh báo. Không ghi đè chỉ vì thông điệp đến sau.
3. **Bản sửa không phải sự kiện mới độc lập:** Revision tăng cần quan hệ `supersedes` hoặc quan hệ điều chỉnh và kiểm tra ảnh hưởng tới chứng từ đã xử lý.
4. **Ràng buộc đối tượng:** `order_line_ref` phải thuộc đúng lượt khám và hồ sơ tham chiếu được phép. Không nối chỉ bằng mã `RX-A` vì nhiều người có thể cùng có mã này.
5. **Chống trùng ở hệ thống nhận:** Ngoài khóa tiếp nhận, có ràng buộc duy nhất cho dòng phí sinh từ cùng một căn cứ nghiệp vụ trong cùng chính sách.
6. **Khôi phục lỗi giữa chừng:** Nếu chọn được ánh xạ nhưng dịch vụ phí lỗi, lưu trạng thái chờ tái thử cùng khóa. Khi phí đã ghi nhưng phản hồi bị mất, truy vấn kết quả theo khóa trước khi ghi lại.

Không thể chỉ dựa vào việc “thông điệp gửi đúng một lần”. Đích nhận phải chứng minh rằng các lần giao lại không tạo thêm khoản phải thu.

## 7. Sản phẩm mẫu: từ mã nguồn tới phần mỗi bên chịu

### 7.1. Dữ kiện được chốt

Cơ sở giả lập `FAC-A`, luồng `FLOW-A` có các bản đã phê duyệt:

| Thành phần | Giá trị dùng cho ca |
|---|---|
| Hồ sơ, lượt khám | `PAT-A`, `ENC-A` |
| Dòng yêu cầu, sự kiện | `ORD-A/L-A` revision 1, `EVT-A` revision 1 |
| Liên kết nguồn-kho | `R7/RX-A → K4/SKU-A`, qua `MAP-OK/v1` |
| Liên kết kho-phí | `K4/SKU-A → B3/BILL-A`, qua `MAP-KB/v3` |
| Quy tắc tài chính | `FIN-A/v1` |
| Giá trị dòng phí `CHG-A` | 240.000 VND |
| Phân bổ `ALLOC-A/v1` | Người bệnh chịu 90.000 VND; bên chi trả `PAYER-A` chịu 150.000 VND |
| Tiền đã nhận | Người bệnh 90.000 VND; `PAYER-A` 60.000 VND |

Đây là **giá trị cố định của một dòng tài chính mô phỏng**, không phải đơn giá thuốc hoặc phép tính từ số lượng/liều. Quy tắc phân bổ là giả định bài tập, không mô tả chính sách bảo hiểm thật, quyền lợi pháp lý hoặc mức chi trả mặc định.

### 7.2. Diễn biến và điểm kiểm soát

1. Hệ thống nhận `EVT-A`, xác thực nguồn phát và kiểm tra chứng từ liên quan. Cùng mã nguồn nhưng khác người bệnh/lượt khám không được dùng làm bằng chứng đối chiếu.
2. Bộ ánh xạ nhận đúng khóa `R7/RX-A`, cơ sở, luồng và thời điểm; tìm được duy nhất `MAP-OK/v1`.
3. Kết quả `K4/SKU-A` tiếp tục qua `MAP-KB/v3`. Thiếu liên kết kho-phí sẽ dừng tự động tạo phí, không coi là miễn phí.
4. Hệ thống tài chính áp dụng `FIN-A/v1`, tạo `CHG-A` và phân bổ `ALLOC-A/v1`. Cơ sở tính phí được giữ cùng snapshot.
5. Chứng từ thu tiền người bệnh và khoản bên chi trả chuyển đến được ghi riêng. Việc thu đủ phần người bệnh không có nghĩa đã thu đủ tổng dòng phí.
6. Lần gửi lại `EVT-A` cùng revision được nhận diện là lặp; trả tham chiếu `CHG-A` cũ, không tạo `CHG-A-2`.

Đối chiếu trạng thái cuối:

```text
Phần người bệnh chịu       90.000 = đã nhận 90.000 + còn phải thu 0
Phần PAYER-A chịu         150.000 = đã nhận 60.000 + còn phải thu 90.000
Tổng giá trị dòng phí     240.000 = 90.000 + 150.000
Tổng đã nhận             150.000 = 90.000 + 60.000
Tổng còn phải thu         90.000
Kiểm tra                 240.000 = 150.000 + 90.000
```

Phần `PAYER-A` chịu trong ca này là trách nhiệm được chốt theo giả định. Trong hệ thống thật cần phân biệt phân bổ dự kiến, hồ sơ đã gửi, giá trị được xác nhận và tiền thực nhận. Nếu còn tranh chấp hoặc chờ xác nhận, giữ đúng trạng thái đó; không âm thầm chuyển hết sang người bệnh.

### 7.3. Thay phiên bản không được đổi giao dịch cũ

Sau đó có `FIN-A/v2` với giá trị dòng giả lập mới là 260.000 VND cho các giao dịch thuộc phạm vi hiệu lực mới. Khi mở `CHG-A`, hệ thống vẫn hiển thị 240.000 VND cùng `FIN-A/v1`. Khi gửi lại `EVT-A`, số tiền không đổi. Một báo cáo lịch sử không được join với bảng “giá hiện tại” rồi làm tổng tháng trước tăng lên.

Nếu cần sửa `CHG-A`, phải mở quy trình điều chỉnh có người phê duyệt, không sửa đè snapshot tài chính cũ.

### 7.4. Điều chỉnh tài chính có lưu vết

Giả sử chủ sở hữu nghiệp vụ phát hiện căn cứ phân loại tài chính của `CHG-A` không đúng. Một quyết định điều chỉnh `ADJ-A` đã được phê duyệt, đưa ra **dữ liệu đầu vào mới**: dòng đúng là 200.000 VND, người bệnh chịu 75.000 VND, `PAYER-A` chịu 125.000 VND. Các con số này không được bộ ánh xạ tự suy ra.

Hệ thống giữ dòng gốc và chứng từ thu gốc, thêm các bản ghi điều chỉnh có tham chiếu tới `ADJ-A`:

| Thành phần | Trước sửa | Sau sửa | Chênh lệch nghĩa vụ |
|---|---:|---:|---:|
| Người bệnh | 90.000 | 75.000 | -15.000 |
| `PAYER-A` | 150.000 | 125.000 | -25.000 |
| Tổng | 240.000 | 200.000 | -40.000 |

Theo giả định ca, khoản hoàn người bệnh 15.000 VND đã được phê duyệt và được hệ thống thanh toán xác nhận thành công. Không hoàn cho `PAYER-A` vì khoản đã nhận 60.000 VND vẫn nhỏ hơn nghĩa vụ mới 125.000 VND; phần còn phải thu giảm từ 90.000 xuống 65.000 VND.

```text
Nghĩa vụ ròng                   200.000 = 75.000 + 125.000
Tiền nhận ròng từ người bệnh     75.000 = 90.000 - 15.000
Tiền nhận từ PAYER-A             60.000
Tổng tiền nhận ròng             135.000 = 75.000 + 60.000
Còn phải thu PAYER-A             65.000 = 125.000 - 60.000
Đối chiếu                       200.000 = 135.000 + 65.000
```

Nếu lệnh hoàn mới được yêu cầu nhưng chưa thành công, chưa được trình bày tiền ròng như đã hoàn; cần thể hiện khoản chờ hoàn riêng. Nếu bên chi trả đã trả vượt nghĩa vụ mới, phần vượt phải được ghi nhận là khoản cần xử lý theo quy trình tài chính được duyệt, không tùy tiện chuyển sang dòng khác.

### 7.5. Hủy dòng đã thu tiền là luồng riêng

Xét **một ca độc lập, không cộng với `CHG-A`**: dòng `CHG-X` tổng 180.000 VND, người bệnh chịu 80.000 VND và đã trả đủ; bên chi trả chịu 100.000 VND nhưng chưa trả. Chưa có sự kiện nghiệp vụ được xác nhận. Yêu cầu hủy đã được người có thẩm quyền phê duyệt theo chính sách giả lập.

Hệ thống phải liên kết yêu cầu hủy tới dòng yêu cầu và dòng phí, ghi điều chỉnh nghĩa vụ về 0, giảm phải thu bên chi trả 100.000 VND và mở khoản hoàn người bệnh 80.000 VND. Chỉ khi hệ thống thanh toán xác nhận hoàn thành mới ghi đã hoàn. Hủy chứng từ không đồng nghĩa tiền đã tự quay về.

Nếu đã có sự kiện kho được xác nhận, hệ thống không được tự suy ra phải đảo trạng thái nghiệp vụ đó chỉ vì hủy phí. Cần tách quyết định nghiệp vụ, quyết định tài chính và các bằng chứng tương ứng; bài không hướng dẫn xử lý hàng thực tế.

### 7.6. Bộ tiêu chí nghiệm thu đầu-cuối

Bộ quy tắc dưới đây cùng các bảng đối chiếu ở trên là sản phẩm phân tích dùng cho ca `CHG-A`; nhánh `CHG-X` chỉ dùng để kiểm chứng hủy độc lập. Các giả định về số tiền và thẩm quyền phải được chủ sở hữu nghiệp vụ xác nhận khi áp dụng vào một hệ thống cụ thể.

| Mã | Given — điều kiện đã có | When — biến cố | Then — kết quả kiểm chứng được |
|---|---|---|---|
| AC01 | `EVT-A` revision 1 thuộc `ORD-A/L-A`, đúng `PAT-A`, `ENC-A`, `FAC-A`, `FLOW-A`; hai ánh xạ hợp lệ duy nhất | Tiếp nhận lần đầu | Ghi một `CHG-A` 240.000 VND; lưu `MAP-OK/v1`, `MAP-KB/v3`, `FIN-A/v1`, `ALLOC-A/v1` và các tham chiếu nguồn |
| AC02 | `CHG-A` đã tồn tại, tiền nhận người bệnh 90.000 và bên chi trả 60.000 VND | Nhận lại cùng khóa và nội dung `EVT-A` | Trả `CHG-A` cũ; vẫn chỉ một căn cứ phí; tiền nhận 150.000 và còn phải thu 90.000 VND |
| AC03 | `EVT-A` revision 1 đã xử lý | Nhận cùng khóa nhưng payload khác, hoặc nhận revision mới chưa xác định quan hệ điều chỉnh | Ghi xung đột hoặc chuyển rà soát revision; không ghi đè và không coi revision mới là lý do đủ để tự tạo thêm phí |
| AC04 | `FIN-A/v2` đã công bố | Đọc hoặc lập lại báo cáo của `CHG-A` trước điều chỉnh | Tái hiện 240.000 VND theo `FIN-A/v1`, không dùng 260.000 VND của phiên bản mới |
| AC05 | `ADJ-A` đã duyệt, có đầu vào nghĩa vụ mới; hoàn người bệnh 15.000 VND được xác nhận thành công | Đối chiếu sau điều chỉnh | Giữ gốc và chênh lệch -40.000; nghĩa vụ ròng 200.000, tiền ròng 135.000, công nợ bên chi trả 65.000 VND |
| AC06 | Ca độc lập `CHG-X` đã được duyệt hủy, chưa có sự kiện nghiệp vụ xác nhận; khoản hoàn 80.000 VND còn chờ | Xem trạng thái sau hủy phí | Nghĩa vụ bằng 0, phải thu bên chi trả bằng 0; vẫn hiện khoản chờ hoàn 80.000, không đánh dấu đã hoàn |
| AC07 | Ánh xạ nguồn-kho hợp lệ nhưng thiếu ánh xạ kho-phí | Tiếp nhận một sự kiện mới trong phạm vi này | Giữ chờ phần tính phí, có mã lý do và đầu mối xử lý; không tạo dòng phí giá 0 và không suy diễn quyết định chuyên môn |

Ba quyết định thiết kế cần giải thích trong hồ sơ bàn giao:

1. **Tách hai đường ánh xạ và quy tắc tài chính:** chủ sở hữu xác nhận từng quan hệ riêng; việc `RX-A` liên kết tới `SKU-A` không đủ để quyết định mã phí, giá trị hay bên chịu. Cách tách này khoanh vùng lỗi ở đúng tầng thay vì sửa đồng loạt cả chuỗi.
2. **Giữ snapshot và khóa chống lặp cùng chứng từ nguồn:** báo cáo lịch sử vẫn tái hiện được khi phiên bản mới xuất hiện hoặc phản hồi tích hợp bị mất. Chỉ ID sự kiện mà không kiểm tra nội dung, revision và căn cứ dòng phí chưa đủ để kiểm soát xung đột.
3. **Tách nghĩa vụ, điều chỉnh và tiền thực nhận:** người duyệt tài chính cho phép thay đổi trách nhiệm; hệ thống thanh toán mới xác nhận dòng tiền. Vì vậy AC05 và AC06 quan sát cả chứng từ duyệt lẫn trạng thái hoàn, không kết luận hoàn thành chỉ từ thao tác hủy.

## 8. Phân quyền, phê duyệt và truy vết

| Vai trò | Có thể làm | Không được tự làm |
|---|---|---|
| Quản trị danh mục nguồn | Đề xuất/kiểm tra định danh nguồn và lịch sử phiên bản | Duyệt phần tiền bên chi trả chịu |
| Quản trị danh mục kho | Xác nhận định danh SKU, đề xuất liên kết vận hành | Suy diễn tính tương đương điều trị từ liên kết mã |
| Quản trị danh mục phí | Quản lý mã phí và đề xuất quy tắc tài chính | Xác nhận tiền đã nhận thay hệ thống thanh toán |
| Người duyệt ánh xạ | Duyệt phạm vi, phiên bản và bằng chứng liên kết | Tự duyệt thay đổi do chính mình lập nếu chính sách tách nhiệm vụ yêu cầu |
| Nhân viên tài chính được phân công | Đối chiếu nghĩa vụ, thu, công nợ; lập hồ sơ điều chỉnh | Sửa đè dòng đã khóa hoặc tự động đổi người chịu phí |
| Tài khoản tích hợp | Gửi/nhận theo API, phạm vi cơ sở được cấp | Sửa danh mục, duyệt điều chỉnh hoặc đọc toàn bộ hồ sơ |
| Kiểm toán | Đọc phiên bản, lịch sử và chứng từ trong phạm vi được giao | Kích hoạt ánh xạ hoặc thực hiện hoàn tiền |

Danh mục thuần túy không cần chứa thông tin nhận diện người bệnh. Màn hình rà soát giao dịch chỉ lộ thông tin tối thiểu để giải quyết lỗi và giới hạn theo cơ sở/vai trò. Nhật ký truy cập và nhật ký thay đổi phải xác định ai, lúc nào, thao tác gì, giá trị trước-sau, lý do, yêu cầu phê duyệt và correlation ID. Nhật ký không được dùng làm nơi sao chép tràn lan dữ liệu nhạy cảm.

Đối với một giao dịch đã điều chỉnh, người có quyền cần đọc được chuỗi:

```text
CHG-A gốc → ADJ-A được duyệt → dòng điều chỉnh liên quan
                          ├→ phân bổ trách nhiệm mới
                          └→ yêu cầu hoàn → xác nhận hoàn thành
```

Mã danh mục bị khóa không làm mất quyền tra lịch sử của kiểm toán viên được phép; ngược lại, quyền tra lịch sử không cho phép kích hoạt lại mã đã khóa.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghép bằng tên hiển thị | Nối sai mục khi đổi nhãn hoặc trùng nhãn | Khóa nguồn/đích đầy đủ; nhãn chỉ để đọc và tìm kiếm |
| Chỉ lưu mã, bỏ namespace/phiên bản | Không tái hiện được liên kết | Bắt buộc khóa đầy đủ hoặc một tham chiếu bất biến tương đương |
| Đảo chiều ánh xạ tự động | Mã phí nhiều-đến-một bị dùng để đoán SKU | Mỗi chiều/mục đích phải được định nghĩa và duyệt riêng |
| Coi thiếu mã phí là giá 0 | Bỏ sót khoản cần rà soát | Trả `UNMAPPED`, giữ chờ phần tính phí và mở yêu cầu rà soát; quyết định không tính phí cần căn cứ riêng |
| Dùng danh mục hiện tại cho lịch sử | Tự đổi khoản phải thu kỳ trước | Lưu snapshot và quy tắc áp dụng thời gian |
| Dùng cùng trạng thái cho ánh xạ và chứng từ | Mã ngừng dùng bị hiểu nhầm là giao dịch đã hủy | Vòng đời riêng cho từng loại đối tượng |
| Phát lại thông điệp tạo dòng phí mới | Thu trùng/công nợ trùng | Khóa chống lặp và kiểm tra nội dung, trả kết quả đã có |
| Sửa mã rồi tự tính lại tất cả | Làm thay đổi nghĩa vụ mà không có phê duyệt | Báo cáo ảnh hưởng, quy trình điều chỉnh theo từng phạm vi được duyệt |
| Coi phần bên chi trả chịu là tiền đã nhận | Báo cáo tiền mặt sai | Sổ nghĩa vụ, khoản phải thu và sổ thu tách biệt |
| Gộp hồ sơ rồi xóa chứng từ cũ | Mất đường truy vết và khóa chống lặp | Quan hệ hồ sơ chuẩn/nguồn, phê duyệt và bảo toàn ID chứng từ |

## 9. Kiểm chứng thiết kế bằng tình huống dữ liệu

Các tiêu chí sau chỉ kiểm tra hệ thống thông tin và tài chính mô phỏng, không chứng minh tính phù hợp chuyên môn của bất kỳ thuốc nào.

| Mã kiểm chứng | Đầu vào/biến cố | Kết quả cần quan sát |
|---|---|---|
| T01 | `R7/RX-A`, đúng cơ sở/luồng/thời điểm | Đúng `MAP-OK/v1`, tiếp tục đúng `MAP-KB/v3`; giữ bằng chứng |
| T02 | Cùng chuỗi `RX-A` nhưng namespace khác | Không chọn nhầm liên kết của namespace cũ |
| T03 | Hai ánh xạ cùng hiệu lực, cùng ngữ cảnh | `AMBIGUOUS`, không tự lấy bản mới nhất |
| T04 | Chỉ có ánh xạ nguồn-kho, thiếu kho-phí | Giữ chờ tính phí; không tự gán giá 0 |
| T05 | Hai khoảng hiệu lực liền kề tại cùng mốc | Tại mốc bắt đầu bản mới chỉ bản mới khớp quy tắc `[từ, đến)` |
| T06 | Gửi lại `EVT-A`, cùng revision và nội dung | Trả cùng dòng phí, tổng nghĩa vụ không tăng |
| T07 | Cùng khóa sự kiện nhưng khác mã nguồn | Báo xung đột, không sửa đè |
| T08 | Công bố `FIN-A/v2` sau khi `CHG-A` đã chốt | Xem lại `CHG-A` vẫn 240.000 VND trước điều chỉnh có duyệt |
| T09 | Thực hiện `ADJ-A`, hoàn xác nhận thành công | Nghĩa vụ 200.000; tiền ròng 135.000; còn phải thu 65.000 VND |
| T10 | Hủy `CHG-X`, tiền hoàn còn chờ | Nghĩa vụ về 0 theo duyệt nhưng chưa ghi “đã hoàn 80.000” |
| T11 | Hợp nhất hồ sơ trùng được duyệt | Vẫn lần được người bệnh nguồn, lượt khám và `EVT-A`; không sinh phí lặp |
| T12 | `RES-A/v1` được sửa thành `RES-A/v2` | Giữ lineage kết quả; không tự sửa SKU/mã phí của dòng không liên quan |
| T13 | Người chỉ có quyền xem danh mục gọi API đổi giá | Bị từ chối và có dấu vết kiểm soát phù hợp |

Trong mỗi kiểm chứng, không chỉ xem màn hình có thông báo thành công. Cần đối chiếu ID chứng từ, phiên bản dùng, số dòng phí, phân bổ từng bên, tình trạng hoàn và bản ghi kiểm toán. Với lỗi giữa chừng, lặp lại bước gửi để xác nhận khôi phục không tạo giao dịch thừa.

## Bài thực hành

Bốn bài dùng dữ liệu giả lập độc lập, không cộng nghĩa vụ hoặc dòng tiền giữa các bài hay với sản phẩm mẫu. Thứ tự đi từ đối chiếu cơ bản tới xung đột, hợp đồng lịch sử và thiết kế điều chỉnh có phân quyền.

### Bài 1. Đối chiếu phần mỗi bên chịu

Một ca **độc lập** có dòng phí giả lập 300.000 VND. Người bệnh chịu 120.000 VND và đã trả đủ. Bên chi trả chịu 180.000 VND, đã trả 70.000 VND. Hãy lập bảng nghĩa vụ, tiền đã nhận, phần còn phải thu; sau đó nêu điều gì thay đổi nếu cùng sự kiện được gửi lại nhưng nội dung không đổi. Không cộng ca này vào `CHG-A`.

### Bài 2. Xung đột phạm vi ánh xạ

Có hai bản cho cùng khóa nguồn và cùng thời điểm:

- `MAP-Q/v1`: phạm vi `FAC-A`, luồng `FLOW-A`, đích `K4/SKU-Q`.
- `MAP-Q/v2`: phạm vi `FAC-A`, luồng `FLOW-A`, đích `K4/SKU-R`.

Cả hai đều được đánh dấu có hiệu lực, không có quy tắc ưu tiên được phê duyệt. Hãy xác định trạng thái trả về, dữ liệu phải ghi để rà soát và ai cần tham gia xử lý. Không chọn một đích theo tên hoặc phiên bản lớn hơn.

### Bài 3. Lập hợp đồng phiên bản

Giao dịch độc lập `EVT-H` revision 1 của `SYS-H` đã được xử lý thành `CHG-H`. Thời điểm nghiệp vụ có bằng chứng là `2031-06-30T10:00:00+07:00`; lần nhận đầu là `2031-06-30T10:01:00+07:00`. Snapshot chốt khóa nguồn `urn:demo:order-h` / `R1` / `RX-H`, ánh xạ nguồn-kho `MAP-H1/v1`, đích kho `K1/SKU-H`, ánh xạ kho-phí `MAP-H2/v1`, đích phí `B1/BILL-H-OLD` và quy tắc `FIN-H/v1` trong phạm vi `FAC-H`, `FLOW-H`.

Ngày `2031-07-01`, phiên bản mới có hiệu lực với mã phí `B2/BILL-H-NEW` và `FIN-H/v2`; bản cũ vẫn đọc được. Ngày `2031-07-02`, cùng sự kiện và nội dung được gửi lại. Hãy lập **năm nhóm trường bắt buộc** trong hợp đồng truy vết để chứng minh vì sao `CHG-H` vẫn dùng mã cũ; đây không phải tuyên bố rằng chỉ năm trường đơn lẻ là đủ cho mọi hợp đồng. Phân biệt thời điểm nghiệp vụ với thời điểm nhận. Sau đó nêu chính sách cần xác định nếu một sự kiện lịch sử khác được tiếp nhận **lần đầu** sau ngày đổi phiên bản, thay vì phát lại giao dịch đã xử lý.

### Bài 4. Thiết kế điều chỉnh và khoản chờ hoàn

Ca độc lập `CHG-Z` có nghĩa vụ 400.000 VND: người bệnh 160.000, bên chi trả 240.000. Đã nhận tương ứng 160.000 và 100.000 VND. Quyết định `ADJ-Z` được duyệt đưa nghĩa vụ xuống 350.000 VND, gồm người bệnh 140.000 và bên chi trả 210.000. Khoản hoàn người bệnh 20.000 VND mới ở trạng thái chờ. Nhân viên xem danh mục đề nghị sửa trực tiếp dòng gốc; sau đó thông báo hoàn thành công được hệ thống thanh toán gửi lại hai lần cùng khóa và nội dung.

Hãy nộp ba đầu ra: (a) bảng nghĩa vụ, tiền nhận và công nợ/khoản phải hoàn khi còn chờ, kèm đối chiếu sau hoàn thành công; (b) ba tiêu chí Given–When–Then cho quyền sửa, giữ lịch sử và chống ghi nhận hoàn lặp; (c) danh sách chứng từ/bằng chứng tối thiểu cần truy vết. Không tự đổi SKU hoặc quyết định nghiệp vụ kho từ điều chỉnh tài chính này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đối chiếu đúng là:

| Bên chịu | Nghĩa vụ | Đã nhận | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh | 120.000 | 120.000 | 0 |
| Bên chi trả | 180.000 | 70.000 | 110.000 |
| Tổng | 300.000 | 190.000 | 110.000 |

Kiểm tra `300.000 = 190.000 + 110.000`. Gửi lại đúng khóa và nội dung chỉ trả tham chiếu kết quả cũ; số dòng phí, nghĩa vụ và tiền nhận không tăng. Trách nhiệm 180.000 của bên chi trả không thể ghi thành tiền đã nhận vì mới có bằng chứng nhận 70.000 VND.

**Bài 2.** Trả `AMBIGUOUS` và không tự chọn SKU. Ghi khóa nguồn đầy đủ, phạm vi, thời điểm tra cứu, hai ID/phiên bản ánh xạ ứng viên, ID sự kiện, lý do xung đột và correlation ID. Chủ sở hữu danh mục nguồn/kho xác nhận liên kết; người có thẩm quyền duyệt xử lý phạm vi hoặc ưu tiên, rồi kiểm thử lại trước khi cho tiếp tục phần dữ liệu liên quan. Nếu đã ảnh hưởng phí, tài chính rà soát riêng. Số phiên bản lớn hơn không chứng minh được ưu tiên hay tính tương đương của hai đích.

**Bài 3.** Một cách nhóm hợp lệ:

1. **Nguồn và chống lặp:** hệ thống phát `SYS-H`, `EVT-H`, revision 1, dấu kiểm tra nội dung và tham chiếu kết quả `CHG-H` để nhận ra cùng một sự kiện.
2. **Ngữ cảnh chứng từ:** tham chiếu hồ sơ/lượt khám/dòng yêu cầu kèm revision nguồn, `FAC-H`, `FLOW-H` và mục đích ánh xạ để không dùng snapshot của giao dịch khác. Các ID chưa nêu trong đề phải là trường bắt buộc cần lấy từ chứng từ nguồn, không tự bịa giá trị.
3. **Thời gian và căn cứ lựa chọn:** thời điểm nghiệp vụ `2031-06-30T10:00:00+07:00`, thời điểm nhận đầu `10:01:00` cùng ngày, thời điểm nhận lại và tham chiếu chính sách thời gian đã dùng. Ngày nhận lại không thay thế thời điểm nghiệp vụ.
4. **Chuỗi định danh/ánh xạ:** khóa nguồn đủ namespace–phiên bản–mã, `MAP-H1/v1`, `K1/SKU-H`, `MAP-H2/v1`, `B1/BILL-H-OLD`; mỗi tham chiếu phải bất biến hoặc truy lại được bản đã chốt.
5. **Căn cứ tài chính và lưu vết:** `FIN-H/v1`, tham chiếu phân bổ đã chốt, người/hệ thống xử lý và bằng chứng phê duyệt. Báo cáo đọc snapshot này, không join sang `FIN-H/v2` chỉ vì bản mới hiện đang hiệu lực.

Lần nhận lại trả `CHG-H` và mã cũ do đã có kết quả bất biến. Với tiếp nhận muộn lần đầu, phải xác định chính sách chọn theo thời điểm nào cho từng tầng, bằng chứng thời điểm, quyền sử dụng bản lịch sử đã ngừng dùng cho giao dịch mới và quy trình khi thiếu bằng chứng. Nếu chưa có chính sách hoặc bằng chứng, giữ chờ phần dữ liệu liên quan, không đoán bản cũ hay mới. Như vậy truy lịch sử và tạo giao dịch tiếp nhận muộn là hai quyền/quyết định khác nhau.

**Bài 4.** Khi hoàn còn chờ, bảng đối chiếu bằng VND là:

| Bên chịu | Nghĩa vụ mới | Tiền đã nhận, chưa trừ hoàn | Còn phải thu | Khoản phải hoàn còn chờ |
|---|---:|---:|---:|---:|
| Người bệnh | 140.000 | 160.000 | 0 | 20.000 |
| Bên chi trả | 210.000 | 100.000 | 110.000 | 0 |
| Tổng | 350.000 | 260.000 | 110.000 | 20.000 |

Người bệnh đã trả vượt nghĩa vụ mới 20.000 VND; bên chi trả còn phải thu `210.000 - 100.000 = 110.000`. Đối chiếu có tách khoản phải hoàn: `350.000 = 260.000 + 110.000 - 20.000`. Không trình bày 240.000 là tiền ròng thực tế khi khoản hoàn chưa thành công.

Sau xác nhận hoàn thành công, tiền ròng người bệnh là 140.000, bên chi trả 100.000, tổng 240.000; công nợ bên chi trả 110.000; `350.000 = 240.000 + 110.000`. Chênh lệch nghĩa vụ được giữ riêng: người bệnh -20.000, bên chi trả -30.000, tổng -50.000 VND.

- Given tài khoản chỉ xem danh mục, When gọi thao tác sửa dòng gốc, Then từ chối và ghi dấu vết theo chính sách; quyền đọc danh mục không cấp quyền điều chỉnh tài chính.
- Given `ADJ-Z` đã duyệt, When ghi điều chỉnh, Then giữ nguyên dòng gốc cùng snapshot và thêm dòng chênh lệch liên kết `ADJ-Z`; không sửa đè hoặc tự đổi SKU.
- Given khoản hoàn đã ghi thành công, When nhận lại thông báo cùng khóa/nội dung, Then trả kết quả cũ, chỉ một lần ghi nhận hoàn 20.000; nội dung khác cùng khóa phải được báo xung đột.

Chuỗi bằng chứng tối thiểu gồm `CHG-Z` và phiên bản gốc, phân bổ cũ/mới, `ADJ-Z` cùng người duyệt/lý do, dòng chênh lệch, chứng từ nhận 160.000 và 100.000, yêu cầu hoàn, xác nhận hoàn 20.000, khóa chống lặp và nhật ký người/hệ thống thao tác. Tách các bằng chứng này giúp chứng minh thay đổi nghĩa vụ lẫn dòng tiền mà không diễn giải thành thay đổi chuyên môn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai hệ thống có cùng chuỗi `RX-A` vẫn chưa đủ để kết luận chúng định danh cùng một mục?
2. Nếu nhiều SKU cùng liên kết tới một mã phí, có thể dùng mã phí để tìm chắc chắn SKU nguồn không? Vì sao?
3. Khi tra cứu trả `UNMAPPED`, điều gì sai nếu hệ thống tự tạo dòng phí giá 0 để thông điệp được coi là hoàn thành?
4. Vì sao bản ánh xạ `RETIRED` vẫn cần đọc được nhưng chưa chắc được phép dùng cho một giao dịch tiếp nhận muộn lần đầu?
5. Nếu hồ sơ người bệnh được hợp nhất có phê duyệt hoặc kết quả được sửa sang phiên bản mới, điều gì phải giữ và điều gì không được tự động thay đổi ở chuỗi phí?
6. Vì sao “người bệnh đã trả đủ phần mình chịu” và “đã thu đủ dòng phí” có thể là hai trạng thái khác nhau?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cần biết namespace, phiên bản và định nghĩa mã, không chỉ chuỗi ký tự. Hai danh mục có thể dùng trùng mã cho hai đối tượng khác nhau; nhãn giống nhau cũng không thay bằng chứng định danh.
2. Không. Quan hệ nhiều-đến-một làm mất khả năng xác định duy nhất chiều ngược; phải đọc chứng từ/snapshot nguồn hoặc một ánh xạ ngược được đặc tả và duyệt riêng. Không suy ra tính tương đương chuyên môn từ việc cùng nhóm phí.
3. `UNMAPPED` là thiếu liên kết dữ liệu, không phải quyết định miễn phí. Giá 0 sẽ che lỗi và có thể bỏ sót nghĩa vụ; cần mã lý do, giữ chờ phần tính phí cùng đầu mối rà soát, tách khỏi mọi quyết định chăm sóc.
4. Quyền đọc lịch sử nhằm giải thích chứng từ đã xử lý. Dùng bản cũ để tạo kết quả cho lần nhận đầu là quyết định mới, cần chính sách tiếp nhận muộn, bằng chứng thời điểm và phạm vi áp dụng; trạng thái `RETIRED` tự nó không cấp quyền này.
5. Giữ quan hệ hồ sơ nguồn–chuẩn, ID chứng từ, revision, khóa chống lặp, lịch sử kết quả và bằng chứng phê duyệt. Không tự tạo lại phí hoặc đổi SKU, mã phí, phân bổ chỉ vì hợp nhất hồ sơ hay đổi phiên bản kết quả; ảnh hưởng tài chính nếu có cần quy trình riêng có duyệt.
6. Phần bên chi trả chịu có thể chưa nhận đủ hoặc còn chờ xác nhận. Phải đối chiếu nghĩa vụ và tiền nhận từng bên; thu đủ phần người bệnh không xóa khoản còn phải thu của bên khác và không cho phép tự chuyển công nợ sang người bệnh.

</details>

## Checklist nghiệm thu

- [ ] Khóa nguồn/đích lưu đủ namespace, phiên bản, mã hoặc tham chiếu bất biến; đổi nhãn không làm đổi liên kết.
- [ ] Hai đường ánh xạ nguồn-kho và kho-phí có mục đích, chủ sở hữu, phạm vi, bằng chứng và phê duyệt riêng; không suy diễn tương đương chuyên môn.
- [ ] Kiểm thử đủ `RESOLVED`, `UNMAPPED`, `AMBIGUOUS`, `BLOCKED`; không tự lấy bản mới nhất hoặc gán giá 0 để vượt lỗi.
- [ ] Khoảng `[từ, đến)` được thử tại mốc giao phiên bản; chính sách tiếp nhận muộn phân biệt rõ với phát lại sự kiện đã xử lý.
- [ ] Snapshot giữ phiên bản hai ánh xạ, quy tắc tài chính, phân bổ và căn cứ nguồn; báo cáo cũ không đổi khi công bố bản mới.
- [ ] Gửi lại cùng khóa/nội dung trả kết quả cũ; khác nội dung bị phát hiện; lỗi giữa chừng không tạo dòng phí hoặc khoản hoàn thứ hai.
- [ ] Mỗi dòng yêu cầu/sự kiện được kiểm tra đúng hồ sơ và lượt khám; hợp nhất hồ sơ có duyệt vẫn giữ ID nguồn cùng lịch sử kết quả.
- [ ] Đối chiếu riêng nghĩa vụ, tiền nhận, công nợ và khoản chờ hoàn từng bên; tổng khớp trước và sau điều chỉnh, không cộng các ca độc lập.
- [ ] Hủy/điều chỉnh giữ dòng gốc, lý do, người duyệt và dòng chênh lệch; chỉ xác nhận đã hoàn khi có bằng chứng thanh toán thành công.
- [ ] Tài khoản chỉ xem không sửa được danh mục/phí; người lập và người duyệt được tách theo chính sách, kiểm toán chỉ đọc trong phạm vi được cấp.
- [ ] Nhật ký xác định người/hệ thống, thời điểm, trước-sau, căn cứ duyệt và correlation ID mà không sao chép hồ sơ nhạy cảm không cần thiết.
- [ ] Dữ liệu học tập chỉ dùng định danh và tiền giả lập; không có tên thuốc, hàm lượng, liều, quy đổi dùng thuốc, chỉ dẫn kho thực tế hay quyết định chẩn đoán/điều trị.

## Tài liệu tham khảo

Các liên kết dưới đây là nguồn chính thức, dùng nhất quán **FHIR R4 v4.0.1** cho tham chiếu mô hình. Các trạng thái nội bộ, namespace, ID, mốc thời gian, quy tắc hiệu lực và số tiền trong bài là thiết kế giả lập, không được HL7 quy định như quy trình bắt buộc tại cơ sở y tế Việt Nam.

- [HL7 FHIR R4 – Coding](https://hl7.org/fhir/R4/datatypes.html#Coding): thành phần định danh mã, phân biệt mã với nhãn hiển thị.
- [HL7 FHIR R4 – ConceptMap](https://hl7.org/fhir/R4/conceptmap.html): quan hệ ánh xạ có hướng, phụ thuộc ngữ cảnh và có thể có nhiều đích.
- [HL7 FHIR R4 – MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html): tham chiếu để phân biệt yêu cầu nguồn và sự kiện đáp ứng yêu cầu, không sử dụng phần nội dung chuyên môn.
- [HL7 FHIR R4 – ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): dữ liệu hỗ trợ tính phí khác với giao dịch tài chính thực tế.

Điểm cần giữ khi phân tích là: **mã xác định đối tượng; ánh xạ xác định quan hệ có ngữ cảnh; chứng từ xác định sự kiện; quy tắc tài chính xác định giá trị và phân bổ; chứng từ thu/hoàn xác định dòng tiền. Không đối tượng nào được thay thế cho các đối tượng còn lại.**

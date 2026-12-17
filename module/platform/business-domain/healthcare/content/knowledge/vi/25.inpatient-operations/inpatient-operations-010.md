# Phân biệt xác nhận ra viện với đóng tài khoản viện phí

> **Trọng tâm bài học:** Thiết kế và kiểm chứng hai luồng dữ liệu độc lập: ghi nhận thông báo ra viện từ nguồn có thẩm quyền và chốt một phạm vi sổ viện phí có phiên bản. **Nguyên tắc cốt lõi:** Công nợ, khoản hoàn và ngoại lệ sổ chỉ thay đổi công việc đối chiếu, không tạo, hủy hay trì hoãn quyết định ra viện; mỗi luồng phải giữ định danh, quyền thao tác và lịch sử riêng.

## Mục tiêu học tập

- Phân biệt bản ghi hành chính ra viện, đợt nội trú, hồ sơ người bệnh và tài khoản viện phí qua đối tượng, nguồn và quyền sửa.
- Lập bảng trạng thái kép mà không suy diễn trạng thái ra viện từ số dư hoặc trạng thái sổ.
- Tính phí thuần, phân bổ trách nhiệm, khoản phải thu và phải hoàn riêng cho từng bên trong ca giả lập.
- Đặc tả tiếp nhận thông điệp trùng, xung đột nội dung và đính chính đến muộn có lưu vết.
- Viết tiêu chí chấp nhận cho chốt sổ đúng phiên bản, tách người lập/người duyệt và kiểm soát quyền theo phạm vi.
- Kiểm chứng rằng hủy dịch vụ, gộp hồ sơ hoặc đính chính kết quả không tự sửa tài khoản hay bản ghi ra viện ngoài luồng được phép.

## 1. Phạm vi của bài học

Trong vận hành nội trú, thông tin xác nhận ra viện và thông tin đóng tài khoản viện phí phục vụ hai câu hỏi khác nhau:

- **Xác nhận ra viện đã được ghi nhận chưa?** Đây là câu hỏi về bản ghi hành chính tiếp nhận sự kiện ra viện từ nguồn có thẩm quyền.
- **Tài khoản viện phí đã kết thúc đối chiếu trong phạm vi được xác định chưa?** Đây là câu hỏi về sổ viện phí, phân bổ trách nhiệm chi trả và các khoản còn phải xử lý.

> Bài học chỉ mô hình hóa dữ liệu hành chính và sổ đối chiếu giả lập. Quyết định ra viện là đầu vào độc lập, không phân tích nội dung hay tiêu chí của quyết định đó. Không dùng tiền, trạng thái bảo hiểm, hồ sơ còn thiếu hoặc trạng thái phần mềm để quyết định cho ra viện, trì hoãn ra viện hay giữ người bệnh. Các ví dụ không phải hướng dẫn chẩn đoán, điều trị, pháp lý, kế toán hoặc tài chính thực tế.

Kiến thức BA nền tảng đã được trình bày trong BUSINESS_ANALYSIS. Trọng tâm ở đây là ranh giới nghiệp vụ y tế: gắn đúng sự kiện với đúng đợt nội trú, tách quyền sửa thông tin, giữ vết điều chỉnh và không biến công nợ thành trạng thái của người bệnh.

Sau bài học, người học có thể lập một bảng trạng thái kép, truy ngược nguồn xác nhận ra viện, đối chiếu riêng từng bên chi trả và mô tả cách xử lý các thông điệp trùng hoặc điều chỉnh đến muộn mà không làm sai trạng thái còn lại.

## 2. Hai khái niệm cần định nghĩa riêng

### 2.1. Xác nhận ra viện trong phạm vi hệ thống hành chính

Trong mô hình của bài, “xác nhận ra viện” nghĩa là **ghi nhận rằng một thông báo ra viện đã được nhận từ nguồn được chỉ định và được gắn đúng định danh đợt nội trú**. Người nhập liệu hoặc thành phần tích hợp không tạo quyết định ra viện bằng việc bấm nút xác nhận.

Bản ghi cần chỉ ra:

- Thông báo nào đã được tiếp nhận, từ hệ thống nguồn nào.
- Thông báo áp dụng cho người bệnh và đợt nội trú nào.
- Mã tham chiếu quyết định nguồn, được xem là dữ liệu không diễn giải trong bài.
- Thời điểm sự kiện do nguồn cung cấp và thời điểm hệ thống nhận dữ liệu.
- Phiên bản nào đang có hiệu lực trong màn hình hành chính; phiên bản trước được thay thế bởi bản nào.

Nếu một thông điệp chưa ghép được với đợt nội trú, hệ thống có một **lỗi xử lý dữ liệu**. Lỗi đó không có nghĩa người bệnh chưa được ra viện, và không trao cho hệ thống hành chính quyền thay đổi quyết định nguồn.

### 2.2. Đóng tài khoản viện phí

“Tài khoản viện phí” trong bài là nơi liên kết các dòng phí giả lập, phân bổ người chịu phí, các khoản thu giả lập, khoản hoàn và các điều chỉnh có phiên bản.

“Đóng tài khoản” là việc chốt một phạm vi sổ đối chiếu theo quy tắc mô phỏng đã nêu, kèm phiên bản và người phê duyệt. Nó không đồng nghĩa với:

- Xóa tài khoản hoặc xóa lịch sử phí.
- Đóng hồ sơ người bệnh.
- Tạo hay thay đổi quyết định ra viện.
- Kết luận mọi hồ sơ chuyên môn đã đầy đủ.
- Xác định quyền lợi bảo hiểm theo quy định thực tế.

Trong bài, quy tắc đóng được chọn là: các dòng phí thuộc phạm vi chốt đã được đối chiếu, tổng phân bổ khớp tổng phí thuần, không còn khoản phải thu hoặc phải hoàn trong phạm vi đó, không còn ngoại lệ sổ đang mở và thao tác được phê duyệt theo phân quyền mô phỏng. Đây là quy tắc cho bài tập dữ liệu, không phải quy định áp dụng cho cơ sở y tế thực.

### 2.3. Bảng so sánh nghiệp vụ

| Khía cạnh | Ghi nhận xác nhận ra viện | Đóng tài khoản viện phí |
|---|---|---|
| Đối tượng chính | Bản ghi sự kiện hành chính gắn với đợt nội trú | Tài khoản và phiên bản sổ đối chiếu |
| Nguồn thông tin | Thông báo từ nguồn có thẩm quyền đã được xác định | Dòng phí, phân bổ chi trả, chứng từ thu/hoàn giả lập và kết quả đối chiếu |
| Kết quả lưu | Bản ghi tiếp nhận có nguồn, định danh và phiên bản | Bản chốt có phạm vi, phiên bản, số liệu và người duyệt |
| Câu hỏi không được suy ra | Đã thanh toán đủ hay chưa | Người bệnh được ra viện hay chưa |
| Khi có sửa sai | Thêm bản đính chính liên kết bản nguồn cũ | Thêm điều chỉnh hoặc phiên bản sổ mới theo luồng được duyệt |
| Không được tự động kéo theo | Xóa công nợ, hoàn tiền, đóng tài khoản | Sửa sự kiện ra viện, xóa lịch sử đợt nội trú |

## 3. Phân biệt các đối tượng liên quan

Không dùng một mã “hồ sơ” để đại diện cho mọi thứ trong ca nội trú.

| Đối tượng giả lập | Ví dụ mã | Vai trò trong bài |
|---|---|---|
| Hồ sơ người bệnh | `P-SIM-401` | Định danh người bệnh; có thể liên kết nhiều đợt, không bị đóng vì một tài khoản đã đóng |
| Lịch hẹn | `APT-SIM-401` | Dữ liệu kế hoạch; thông báo lịch hẹn trùng không tự tạo thêm đợt nội trú hoặc tài khoản |
| Đợt nội trú | `IP-SIM-401` | Phạm vi hoạt động đã được hệ thống nguồn định danh; không thay thế hồ sơ người bệnh |
| Bản ghi xác nhận ra viện | `DR-SIM-401-v1` | Ghi nhận thông báo nguồn cho `IP-SIM-401`; không chứa lập luận ra quyết định |
| Chỉ định dịch vụ | `SR-SIM-401` | Đối tượng vận hành đặt dịch vụ; trạng thái hủy không tự chứng minh đã đảo phí hay hoàn tiền |
| Kết quả | `RES-SIM-401-v1`, `v2` | Các phiên bản kết quả; bài chỉ theo dõi tham chiếu và lịch sử, không diễn giải nội dung |
| Tài khoản viện phí | `AC-SIM-401` | Tập hợp liên kết phục vụ sổ đối chiếu theo phạm vi giả lập |
| Bản chốt viện phí | `CLOSE-SIM-401-v1` | Ảnh chụp sổ được duyệt ở một phiên bản cụ thể |

Quan hệ dùng trong ca thực hành là một đợt nội trú liên kết một tài khoản. Không khái quát quan hệ một-một này cho mọi hệ thống. Nếu bài toán triển khai có nhiều tài khoản hoặc nhiều bên chi trả, cần ghi rõ tài khoản nào và phạm vi nào đã chốt.

Trong FHIR R4, `Encounter` và `Account` là hai tài nguyên riêng; `Encounter` mô tả tương tác cung cấp dịch vụ, còn `Account` phục vụ theo dõi tài chính. `Encounter` cũng được phân biệt với `Appointment`, vốn phục vụ việc lập lịch. Các ranh giới này giúp tham khảo khi đặt mô hình dữ liệu, không tự tạo quy tắc đóng tài khoản của bài. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html), [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html).

## 4. Mô hình trạng thái kép

### 4.1. Trạng thái ghi nhận hành chính

Dùng trường `dischargeRecordingState`, với hai giá trị minh họa:

- `CHUA_GHI_NHAN`: hệ thống này chưa có bản ghi nguồn được ghép thành công với đợt tương ứng.
- `DA_GHI_NHAN`: đã lưu bản ghi nguồn và tham chiếu phiên bản đang được hiển thị.

`CHUA_GHI_NHAN` không được hiển thị thành “không được ra viện”. Bản đính chính được quản lý bằng `version` và `supersedes`, không bằng cách xóa sự kiện cũ hoặc suy đoán lại quyết định nguồn.

Hàng đợi lỗi tích hợp có trạng thái riêng như `CAN_DOI_CHIEU_DINH_DANH`. Không biến trạng thái hàng đợi thành trạng thái người bệnh.

### 4.2. Trạng thái sổ viện phí

Dùng trường `accountState`, với ba giá trị minh họa:

- `DANG_DOI_CHIEU`: đang theo dõi phí và các khoản chưa đối chiếu xong.
- `CHO_DIEU_CHINH`: có ngoại lệ hoặc đề nghị điều chỉnh đang được xử lý.
- `DA_DONG`: có bản chốt hợp lệ cho phiên bản và phạm vi sổ đã xác định.

Đây là từ vựng nội bộ của bài. FHIR R4 `Account.status` mô tả khả năng sử dụng tài khoản với các mã như `active`, `inactive`, `on-hold`; không có mã nội bộ `DA_DONG` của bài. Vì vậy, không tự gán `inactive` thành bằng chứng “đã thanh toán đủ”, cũng không đưa mã nội bộ vào trường chuẩn mà chưa thiết kế ánh xạ. [HL7 FHIR R4: AccountStatus](https://hl7.org/fhir/R4/codesystem-account-status.html).

### 4.3. Đọc đúng các tổ hợp

| Ghi nhận ra viện | Tài khoản | Cách đọc đúng |
|---|---|---|
| Chưa ghi nhận | Đang đối chiếu | Hai luồng dữ liệu đều chưa có kết quả cuối trong hệ thống đang xem; không suy ra tình trạng thực tế của người bệnh |
| Đã ghi nhận | Đang đối chiếu hoặc chờ điều chỉnh | Thông báo ra viện đã được ghi nhận; sổ vẫn còn việc phải xử lý riêng |
| Chưa ghi nhận | Đã đóng | Phạm vi sổ đã có bản chốt; cần kiểm tra riêng luồng tiếp nhận thông báo, không suy ra đã hay chưa ra viện |
| Đã ghi nhận | Đã đóng | Cả hai bản ghi đều có kết quả; vẫn phải xem phạm vi, phiên bản và nguồn của từng kết quả |

Không xây dựng quy tắc `đã thu đủ ⇒ tự xác nhận ra viện` hoặc `còn nợ ⇒ hủy xác nhận ra viện`. Không dùng mức độ hoàn chỉnh hồ sơ làm điều kiện quyết định ra viện. Các hàng đợi hồ sơ và thu phí chỉ mô tả công việc hành chính tương ứng.

```mermaid
flowchart LR
    S["Thông báo ra viện từ nguồn được chỉ định"] --> I["Tiếp nhận và ghép định danh"]
    I --> D["Bản ghi xác nhận ra viện có phiên bản"]
    F["Phí và phân bổ chi trả giả lập"] --> R["Đối chiếu sổ viện phí"]
    P["Thu và hoàn giả lập"] --> R
    R --> A["Bản chốt tài khoản theo phạm vi"]
    D --> V["Màn hình hai trạng thái độc lập"]
    A --> V
```

Hai nhánh cùng hiển thị trên một màn hình nhưng không có mũi tên từ số tiền sang quyết định ra viện. Sơ đồ không mô tả quy trình quyết định chuyên môn hay quyền giữ người bệnh.

## 5. Dữ liệu và quyền thao tác

### 5.1. Bộ trường tối thiểu trong mô hình bài tập

**Bản ghi tiếp nhận sự kiện:**

- `sourceSystem`, `sourceEventId`, `payloadHash`: nhận diện thông điệp và chống xử lý trùng.
- `patientRef`, `encounterRef`: định danh đã đối chiếu đúng phạm vi.
- `opaqueDecisionRef`: mã nguồn không diễn giải nội dung.
- `occurredAt`, `receivedAt`: phân biệt thời điểm nguồn ghi nhận với thời điểm tích hợp nhận được.
- `sourceVersion`, `recordVersion`, `supersedes`: phân biệt phiên bản nguồn và phiên bản lưu cục bộ.
- `recordedBy`, `recordedAt`, `correlationId`: truy vết thao tác và các bản ghi liên quan.

Các kiểm tra định danh hoặc cấu trúc thông điệp chỉ quyết định cách lưu dữ liệu. Chúng không phải tiêu chí đánh giá người bệnh có thể ra viện hay không.

**Tài khoản và bản chốt:**

- `accountId`, `encounterRef`, `scopeId`, `currency`, `ledgerVersion`.
- `chargeRefs`, `allocationRefs`, `receiptAllocationRefs`, `refundRefs`.
- `receivableByParty`, `refundPayableByParty`, `openExceptionRefs`.
- `closureId`, `closedLedgerVersion`, `approvedBy`, `approvedAt`.
- Tham chiếu bản điều chỉnh nếu phát sinh thay đổi sau chốt.

Một khoản thu giả lập cần có phân bổ vào đúng tài khoản và đúng bên chi trả trước khi được tính vào số đã thu của tài khoản. Không đếm hai lần cùng một khoản thu chỉ vì có hai lần nhận thông điệp.

### 5.2. Ma trận quyền minh họa

| Vai trò giả lập | Được làm | Không được tự làm |
|---|---|---|
| Nhân sự hành chính nội trú | Xem và ghi nhận thông báo nguồn trong phạm vi phân công | Tạo quyết định nguồn; sửa số tiền để làm tài khoản hết nợ |
| Nhân sự viện phí | Đối chiếu phí, phân bổ và khoản thu/hoàn giả lập | Thay đổi bản ghi xác nhận ra viện hoặc nội dung kết quả |
| Người duyệt sổ | Duyệt điều chỉnh và bản chốt theo phân công | Tự duyệt đề nghị do chính mình lập trong mô hình tách nhiệm vụ của bài |
| Thành phần tích hợp | Tiếp nhận thông điệp đúng hợp đồng dữ liệu và quyền được cấp | Bỏ qua phân quyền, suy đoán quyết định ra viện từ trạng thái thu phí |
| Người kiểm tra truy vết | Đọc lịch sử trong phạm vi được giao | Sửa hoặc xóa lịch sử đã ghi |

Màn hình viện phí chỉ cần thông tin định danh và tham chiếu đợt cần đối chiếu, không cần đọc toàn bộ nội dung chuyên môn. Màn hình hành chính có thể hiển thị tóm tắt sổ theo quyền nhưng không cung cấp nút thay đổi người chịu phí cho mọi vai trò.

Tất cả dữ liệu ở bài tập dùng mã giả lập. Không đưa hồ sơ thật, thông tin thanh toán thật hoặc nội dung kết quả thật vào bản mô phỏng.

## 6. Sản phẩm mẫu: đã ghi nhận ra viện nhưng còn đối chiếu viện phí

### 6.1. Dữ kiện độc lập của ca

Ca sử dụng `P-SIM-401`, `IP-SIM-401`, `AC-SIM-401`, đơn vị tiền là VND giả lập. Không áp dụng thuế, lãi, phí bổ sung hay quy tắc bảo hiểm ngoài dữ kiện dưới đây.

Phân bổ trách nhiệm được cung cấp sẵn như một đầu vào mô phỏng đã được duyệt; người học không tự tính tỷ lệ quyền lợi bảo hiểm thực tế.

| Dữ kiện ban đầu | Người bệnh giả lập | Bên bảo hiểm giả lập | Tổng |
|---|---:|---:|---:|
| Phân bổ phí ban đầu | 2.000.000 | 4.000.000 | 6.000.000 |
| Khoản thu đã phân bổ vào tài khoản | 2.000.000 | 2.500.000 | 4.500.000 |

Sau đó, dịch vụ `SR-SIM-401` được nguồn vận hành thông báo hủy. Phí 500.000 của dịch vụ này đã nằm trong phần 2.000.000 của người bệnh. Một điều chỉnh phí giả lập được duyệt, làm giảm trách nhiệm người bệnh 500.000; phần bảo hiểm không đổi. Khoản hoàn 500.000 chưa được ghi nhận hoàn tất ở thời điểm đang xét.

Thông báo ra viện nguồn `EVT-DR-SIM-401`, tham chiếu `DEC-OPAQUE-401`, đã được cung cấp độc lập. Bài không nêu hay đánh giá lý do, điều kiện hoặc thời điểm nên ra viện. Hệ thống chỉ tiếp nhận thông báo đã có.

### 6.2. Phân biệt hủy dịch vụ, đảo phí và hoàn tiền

Ba sự kiện có ba kết quả khác nhau:

1. **Hủy dịch vụ:** trạng thái vận hành của chỉ định được cập nhật theo thông báo nguồn.
2. **Điều chỉnh phí:** một dòng điều chỉnh âm 500.000 liên kết dòng phí gốc, làm thay đổi số phải chịu của người bệnh.
3. **Hoàn tiền giả lập:** chỉ khi có bản ghi hoàn đã hoàn tất và được phân bổ đúng tài khoản thì số thu thuần mới giảm 500.000.

Bước 1 không được coi là đã thực hiện bước 2 hoặc bước 3. Khi nhận lại cùng thông báo hủy, không tạo thêm dòng giảm phí hoặc thêm yêu cầu hoàn mới.

### 6.3. Đối chiếu ngay sau điều chỉnh phí, trước hoàn

```text
Phí thuần = 6.000.000 - 500.000 = 5.500.000
Trách nhiệm người bệnh = 2.000.000 - 500.000 = 1.500.000
Trách nhiệm bảo hiểm = 4.000.000
Tổng phân bổ = 1.500.000 + 4.000.000 = 5.500.000
```

Bảng theo từng bên:

| Bên | Trách nhiệm sau điều chỉnh | Đã thu | Đã hoàn | Thu thuần | Còn phải thu | Còn phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh giả lập | 1.500.000 | 2.000.000 | 0 | 2.000.000 | 0 | 500.000 |
| Bảo hiểm giả lập | 4.000.000 | 2.500.000 | 0 | 2.500.000 | 1.500.000 | 0 |
| Tổng | 5.500.000 | 4.500.000 | 0 | 4.500.000 | 1.500.000 | 500.000 |

Công thức dùng riêng cho từng bên trong ca đơn giản này:

```text
Thu thuần = Đã thu - Đã hoàn
Còn phải thu = max(Trách nhiệm - Thu thuần, 0)
Còn phải hoàn = max(Thu thuần - Trách nhiệm, 0)

Kiểm tra tổng:
5.500.000 = 4.500.000 + 1.500.000 - 500.000
Phí thuần = Thu thuần + Còn phải thu - Còn phải hoàn
```

Không bù trừ khoản phải hoàn người bệnh 500.000 với khoản phải thu bảo hiểm 1.500.000 để chỉ hiển thị “còn thiếu 1.000.000”. Cách hiển thị gộp đó che mất hai chủ thể và hai việc cần theo dõi khác nhau. Bài không cho phép chuyển trách nhiệm giữa các bên khi chưa có đầu vào điều chỉnh riêng.

Kết quả trạng thái tại thời điểm này:

- Ghi nhận ra viện: `DA_GHI_NHAN`, liên kết `DR-SIM-401-v1` và sự kiện nguồn.
- Tài khoản: `DANG_DOI_CHIEU`, còn phải thu bảo hiểm 1.500.000 và còn phải hoàn người bệnh 500.000.
- Không thay đổi bản ghi ra viện vì còn hai khoản sổ đang mở.

### 6.4. Theo dõi tiếp sổ, không tạo lại sự kiện ra viện

| Mốc dữ liệu | Thay đổi của sổ giả lập | Ghi nhận ra viện | Trạng thái tài khoản |
|---|---|---|---|
| M1 | Đã nhận thông báo nguồn và tính các khoản tồn ở trên | Đã ghi nhận | Đang đối chiếu |
| M2 | Ghi nhận hoàn 500.000 cho người bệnh; thu thuần người bệnh còn 1.500.000 | Giữ nguyên cùng bản ghi | Đang đối chiếu; bảo hiểm còn 1.500.000 |
| M3 | Ghi nhận khoản thu bảo hiểm bổ sung 1.500.000; không còn phải thu/phải hoàn | Giữ nguyên cùng bản ghi | Chờ hoàn tất thao tác chốt sổ, chưa tự coi là đã đóng |
| M4 | Người có quyền duyệt bản chốt đúng phiên bản, không còn ngoại lệ sổ trong phạm vi ca | Giữ nguyên cùng bản ghi | Đã đóng theo bản chốt `CLOSE-SIM-401-v1` |

Tại M4:

```text
Thu thuần người bệnh = 2.000.000 - 500.000 = 1.500.000
Thu thuần bảo hiểm = 2.500.000 + 1.500.000 = 4.000.000
Tổng thu thuần = 5.500.000 = Phí thuần
Còn phải thu = 0; Còn phải hoàn = 0
```

Số dư bằng không chỉ là một kiểm tra trong quy tắc chốt sổ mô phỏng. Còn cần phạm vi rõ, phiên bản không xung đột, các khoản phân bổ hợp lệ và dấu vết phê duyệt. Ngược lại, việc chưa đóng sổ không làm mất hiệu lực bản ghi nguồn đã tiếp nhận.

### 6.5. Gói đặc tả đầu-cuối và lý do thiết kế

Sản phẩm mẫu gồm các bảng ở mục 6.3–6.4, bộ quy tắc QT-01–QT-10 ở mục 9 và bộ bản ghi bàn giao dưới đây. Trong riêng gói mẫu này, đặt tên phiên bản sổ tại M1, M2, M3 lần lượt là `L1`, `L2`, `L3`; M4 chốt đúng `L3` vì không phát sinh thay đổi số liệu từ M3. Đây là phiên bản dữ liệu, không phải mã trạng thái chuẩn.

| Mốc | Bản ghi đầu ra phải có | Điều kiện kiểm chứng |
|---|---|---|
| M1 | `DR-SIM-401-v1` liên kết `EVT-DR-SIM-401`, `DEC-OPAQUE-401`, `IP-SIM-401`; ảnh chụp `AC-SIM-401/L1` | `DA_GHI_NHAN` độc lập với `DANG_DOI_CHIEU`; còn phải thu bảo hiểm 1.500.000 và phải hoàn người bệnh 500.000 |
| M2 | Bản ghi hoàn giả lập `RF-SIM-401`, số tiền 500.000, bên nhận người bệnh, phân bổ `AC-SIM-401`; ảnh chụp `L2` | Phải hoàn người bệnh về 0; phải thu bảo hiểm giữ 1.500.000; không tạo lại `DR-SIM-401-v1` |
| M3 | Bản ghi thu giả lập `RC-SIM-402`, bên chi trả bảo hiểm, số tiền 1.500.000, phân bổ `AC-SIM-401`; ảnh chụp `L3` | Thu thuần tổng 5.500.000, khoản tồn từng bên bằng 0 nhưng chưa có bản chốt |
| M4 | `CLOSE-SIM-401-v1`, `accountId=AC-SIM-401`, `scopeId=SCOPE-SIM-401`, `closedLedgerVersion=L3`, `preparedBy=VP-SIM-01`, `approvedBy=DUYET-SIM-02` | Bản chốt giữ đúng ảnh chụp `L3` đã duyệt, thời điểm duyệt và truy vết; người lập khác người duyệt; tài khoản chuyển `DA_DONG` |

Phạm vi `SCOPE-SIM-401` gồm đúng các dòng phí, phân bổ, thu và hoàn của ca ở mục 6, không gồm tài khoản hoặc đợt khác. Bản chốt giữ danh sách tham chiếu đầu vào và bản ghi ra viện chỉ giữ tham chiếu nguồn; không sao chép nội dung kết quả hoặc dữ liệu thật vào gói mẫu.

Các lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Hai trường trạng thái thay vì một nhãn hoàn tất:** người đọc biết luồng nào còn việc; thu bổ sung không thể tạo thêm xác nhận ra viện.
2. **Tồn theo từng bên thay vì số dư tổng:** giữ đúng khoản hoàn người bệnh và khoản phải thu bảo hiểm, tránh che việc còn mở bằng bù trừ.
3. **Bản chốt gắn phạm vi và phiên bản:** kết quả duyệt chỉ áp dụng cho dữ liệu đã xem, không vô tình bao trùm một dòng phí đến muộn.
4. **Tách quyền và lưu nguồn bất biến:** người viện phí không sửa thông báo ra viện; bản đính chính và bản chốt mới liên kết bản cũ thay vì xóa dấu vết.

**Nhánh ngoại lệ đầu-cuối, xét riêng với dòng chính:** sau khi đề nghị chốt `L3` được gửi, một điều chỉnh phí được duyệt đến trước lúc ghi chốt. Hệ thống lưu điều chỉnh thành phiên bản mới, từ chối yêu cầu chốt dựa trên `L3` với lý do xung đột phiên bản, tính lại các khoản tồn và yêu cầu duyệt ảnh chụp mới. Chỉ tạo bản chốt cho phiên bản mới sau khi đối chiếu lại và mọi điều kiện sổ đạt; `DR-SIM-401-v1` và `DEC-OPAQUE-401` giữ nguyên. Không cộng nhánh này vào số liệu M1–M4 của dòng chính. Ngoại lệ là việc của sổ, không phải điều kiện quyết định ra viện.

### 6.6. Phiếu đối chiếu sản phẩm mẫu

| Điểm rà soát của ca | Kết quả mẫu để đối chiếu |
|---|---|
| Hai trạng thái tại M1–M4 và phiên bản có bản chốt | Ra viện giữ `DA_GHI_NHAN` cả bốn mốc; tài khoản `DANG_DOI_CHIEU` tại M1–M3, chỉ `DA_DONG` tại M4 với `L3` và `CLOSE-SIM-401-v1` |
| Nhãn “còn thiếu tổng 1.000.000” tại M1 | Không đủ: che khoản phải thu bảo hiểm 1.500.000 và phải hoàn người bệnh 500.000; phải hiển thị cả hai chủ thể |
| Nhận lại `EVT-DR-SIM-401` | Cùng mã và nội dung: trả kết quả cũ, không thêm bản ghi nghiệp vụ; cùng mã nhưng khác nội dung: ghi ngoại lệ đối chiếu, giữ bản hiện hành, không ghi đè |
| Có `RES-SIM-401-v2` sau M4 nhưng không có điều chỉnh phí | Giữ liên kết v1/v2, nguồn, lý do và quyền xem; không tự sửa tài khoản, chỉ định, đợt nội trú hoặc bản ghi ra viện |
| Hai ca kiểm thử quyền | Người lập viện phí sửa bản ghi ra viện và hành chính sửa trách nhiệm bảo hiểm đều bị từ chối, dữ liệu không đổi; ghi truy vết yêu cầu theo chính sách mô phỏng |

## 7. Các luồng thao tác phải tách biệt

### 7.1. Tiếp nhận bản ghi xác nhận ra viện

1. Nhận thông báo từ nguồn đã được chỉ định trong cấu hình mô phỏng.
2. Kiểm tra nguồn, mã sự kiện, định danh đợt và phiên bản dữ liệu để lưu đúng bản ghi.
3. Nếu đã có cùng mã sự kiện và cùng nội dung, trả lại kết quả xử lý trước đó, không ghi thêm một lần xác nhận.
4. Nếu cùng mã nhưng nội dung khác, ghi ngoại lệ tích hợp để đối chiếu; không âm thầm ghi đè.
5. Lưu sự kiện tiếp nhận, tham chiếu nguồn và lịch sử phiên bản.
6. Cập nhật phần hiển thị hành chính; không gọi thao tác đóng tài khoản, không ghi khoản thu và không kiểm tra số tiền làm điều kiện ra viện.

Nếu thông điệp chưa ghép được định danh, chỉ đưa thông điệp vào hàng đợi xử lý dữ liệu. Màn hình phải ghi rõ “Chưa đối chiếu được thông báo nguồn”, không ghi “Người bệnh phải chờ thanh toán/hoàn thiện hồ sơ để ra viện”.

### 7.2. Đóng tài khoản theo quy tắc mô phỏng

1. Người dùng chọn đúng tài khoản và phạm vi sổ, không chỉ chọn tên người bệnh.
2. Hệ thống lấy phiên bản sổ hiện tại cùng các dòng phí, phân bổ, thu/hoàn và ngoại lệ liên quan.
3. Đối chiếu tổng phí thuần với tổng phân bổ trách nhiệm; tính riêng số còn phải thu và phải hoàn từng bên.
4. Kiểm tra không còn khoản tồn hay ngoại lệ trong phạm vi chốt theo quy tắc của ca; kiểm tra người duyệt khác người lập đề nghị.
5. Khi ghi chốt, so sánh phiên bản hiện tại với phiên bản đã được duyệt. Nếu có thay đổi đồng thời, yêu cầu đối chiếu lại sổ thay vì chốt số cũ.
6. Lưu bản chốt bất biến và sự kiện truy vết. Không ghi trạng thái ra viện, không đóng hồ sơ người bệnh, không sửa kết quả.

Nếu bước 3 đến 5 chưa đạt, kết quả là “Chưa thể chốt phiên bản sổ này” kèm ngoại lệ đối chiếu. Kết quả đó chỉ áp dụng cho sổ, không áp dụng cho quyết định ra viện hoặc việc di chuyển của người bệnh.

### 7.3. Sửa đổi sau chốt

Không sửa trực tiếp số tiền trong bản chốt cũ. Mô hình bài chọn cơ chế tạo một phiên bản sổ điều chỉnh có liên kết `adjustsClosureId`, đưa tài khoản vào `CHO_DIEU_CHINH` và giữ nguyên bản chốt cũ để truy vết. Khi điều chỉnh đã được duyệt và đối chiếu xong, tạo bản chốt mới thay thế cho mục đích hiển thị hiện hành.

Nếu một kết quả được nguồn cập nhật từ `RES-SIM-401-v1` sang `v2`, hệ thống giữ liên kết phiên bản và nguồn đính chính. Không đọc nội dung kết quả để tự tính thêm phí; không tự mở lại đợt nội trú, tự tạo chỉ định hoặc đổi bản ghi ra viện. Nếu có tác động viện phí đã được phê duyệt riêng, tác động đó đi qua luồng điều chỉnh phí độc lập, không được suy ra từ việc tồn tại phiên bản kết quả mới.

## 8. Các ngoại lệ dễ làm lẫn hai nghiệp vụ

| Tình huống | Xử lý dữ liệu trong mô hình | Thao tác không được tự suy ra |
|---|---|---|
| Thông báo ra viện đến trước bản ghi khoản thu | Lưu thông báo theo định danh; sổ tiếp tục chờ khoản thu và đối chiếu | Trì hoãn ghi nhận chỉ vì chưa thấy tiền |
| Khoản thu đến hai lần với cùng mã | Nhận diện trùng, không cộng tiền lần hai | Đóng tài khoản dựa trên tổng thu bị nhân đôi |
| Sổ có số dư tổng bằng không nhưng lệch từng bên | Hiển thị khoản phải thu và phải hoàn theo từng bên; để ngoại lệ đối chiếu | Bù trừ trách nhiệm giữa người bệnh và bảo hiểm |
| Hủy dịch vụ đã thu tiền | Theo dõi riêng hủy dịch vụ, điều chỉnh phí và hoàn tiền | Xem trạng thái “đã hủy” là chứng từ hoàn |
| Có đề nghị gộp hai hồ sơ người bệnh | Tạo yêu cầu rà soát định danh, cần phê duyệt thủ công; giữ ánh xạ mã cũ/mới và truy vết | Tự cộng hai sổ, xóa một bản xác nhận hoặc chuyển tiền sang người khác |
| Lịch hẹn được nhận trùng | Đối chiếu sự kiện lập lịch; không tạo thêm đợt hay tài khoản từ bản tin trùng | Xem hai lịch hẹn là bằng chứng có hai đợt nội trú |
| Kết quả được đính chính sau khi sổ đã đóng | Giữ quan hệ v1/v2 và thông báo cho luồng được phân quyền; viện phí chỉ thay đổi khi có đầu vào điều chỉnh riêng | Sửa số tiền hoặc trạng thái ra viện theo nội dung kết quả |
| Hai người cùng chốt một phiên bản | Chỉ một thao tác thành công; thao tác còn lại nhận kết quả trùng hoặc xung đột tùy mã yêu cầu | Tạo hai bản chốt cạnh tranh mà không biết bản nào hiện hành |

Đối với hồ sơ trùng, phê duyệt định danh không đồng nghĩa phê duyệt gộp tài khoản. Cần giữ nguyên nguồn của phí, khoản thu, kết quả và xác nhận ra viện; mọi thay đổi liên kết là thao tác được cấp quyền và có lịch sử. Không xóa bằng chứng cũ để màn hình trông “sạch”.

## 9. Đặc tả quy tắc và tiêu chí kiểm chứng

Các quy tắc sau là đặc tả cho dữ liệu giả lập của bài, không phải hướng dẫn vận hành lâm sàng:

| Mã | Quy tắc | Cách kiểm chứng |
|---|---|---|
| QT-01 | Hai trạng thái có trường và lịch sử riêng | Thay đổi một trạng thái không ghi sự kiện thay đổi trạng thái còn lại |
| QT-02 | Bản ghi ra viện tham chiếu thông báo nguồn và đúng đợt | Từ màn hình truy ngược được mã nguồn, phiên bản, mã đợt và người ghi nhận |
| QT-03 | Tiền và độ đầy đủ hồ sơ không tạo/hủy quyết định ra viện | Ca có khoản phải thu hoặc hàng đợi hồ sơ vẫn giữ nguyên bản ghi thông báo đã nhận |
| QT-04 | Tổng phân bổ bằng tổng phí thuần ở cùng phiên bản | Sau điều chỉnh 500.000, hai bên có trách nhiệm tổng 5.500.000 |
| QT-05 | Không bù trừ khác bên chi trả | Trước hoàn, hiển thị riêng phải thu 1.500.000 và phải hoàn 500.000 |
| QT-06 | Thông điệp trùng không làm thay đổi tổng lần hai | Gửi lại cùng sự kiện hủy, thu hoặc xác nhận; số dòng nghiệp vụ hiệu lực không tăng |
| QT-07 | Bản chốt gắn đúng phiên bản | Phát sinh điều chỉnh trong lúc duyệt làm thao tác chốt số cũ bị từ chối vì xung đột phiên bản |
| QT-08 | Đính chính không xóa lịch sử | Xem được v1, v2, quan hệ thay thế, người thao tác và lý do dữ liệu |
| QT-09 | Chốt sổ không đóng hồ sơ người bệnh | Sau chốt, hồ sơ và các đợt khác vẫn giữ nguyên liên kết, quyền và lịch sử |
| QT-10 | Quyền sửa được giới hạn theo vai trò và phạm vi | Vai trò viện phí không thể sửa bản ghi ra viện; hành chính nội trú không thể tự sửa phân bổ tiền |

Ví dụ kiểm thử chấp nhận trọng tâm:

```text
Cho trước:
- EVT-DR-SIM-401 đã được nguồn cung cấp và ghép đúng IP-SIM-401.
- AC-SIM-401 còn phải thu bảo hiểm 1.500.000 VND giả lập.
- AC-SIM-401 còn phải hoàn người bệnh 500.000 VND giả lập.

Khi:
- Hệ thống lưu sự kiện tiếp nhận thông báo ra viện.

Thì:
- dischargeRecordingState = DA_GHI_NHAN.
- accountState vẫn là DANG_DOI_CHIEU.
- Hai khoản tồn giữ nguyên đúng chủ thể.
- Không sinh khoản thu, khoản hoàn hay bản chốt tài khoản.
- Không suy ra bất kỳ chỉ dẫn nào về việc cho ra viện hoặc giữ người bệnh.
```

Một kiểm thử khác phải chạy theo hướng ngược lại: duyệt chốt sổ tại M4 không tạo thêm bản ghi ra viện và không sửa `opaqueDecisionRef`. Nhờ đó, tính độc lập được chứng minh theo cả hai chiều.

## 10. Màn hình và báo cáo không gây hiểu nhầm

Màn hình tóm tắt nên có hai vùng rõ ràng:

**Vùng xác nhận hành chính:** trạng thái ghi nhận, mã đợt, tham chiếu nguồn, phiên bản, thời điểm nguồn và thời điểm nhận. Chỉ hiển thị chi tiết theo quyền.

**Vùng viện phí:** trạng thái sổ, phạm vi, phiên bản, phí thuần, tổng phân bổ, phải thu theo từng bên, phải hoàn theo từng bên và ngoại lệ chưa xử lý.

Tránh một nhãn duy nhất “Đã hoàn tất” vì người đọc không biết hoàn tất sự kiện nào. Tránh nút “Thanh toán và cho ra viện” vì vừa nhập nhằng trách nhiệm vừa tạo liên kết không có trong phạm vi bài.

Ví dụ hiển thị tại M1:

```text
Đợt giả lập: IP-SIM-401
Ghi nhận ra viện: Đã ghi nhận thông báo nguồn, bản DR-SIM-401-v1
Sổ viện phí: Đang đối chiếu
Bảo hiểm giả lập còn phải thu: 1.500.000 VND
Người bệnh giả lập còn phải hoàn: 500.000 VND
Nguồn và lịch sử: Xem theo quyền
```

Báo cáo “đã ghi nhận ra viện nhưng tài khoản còn mở” là báo cáo khối lượng công việc hành chính và đối chiếu sổ. Không gọi đó là danh sách người bệnh “chưa được ra viện”.

Khi đo tiến độ, tách thời gian tiếp nhận/ghép thông báo nguồn khỏi thời gian xử lý ngoại lệ viện phí. Không dùng chỉ số chốt sổ nhanh để thúc đẩy thay đổi quyết định ra viện hoặc bỏ qua quyền duyệt điều chỉnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một trường `completed` vừa chỉ ra viện vừa chỉ sổ đã đóng | Gom hai đối tượng làm khoản thu mới vô tình tạo hoặc hủy xác nhận ra viện | Tách `dischargeRecordingState` và `accountState`; thử đổi từng trường và kiểm tra không có sự kiện ghi sang luồng còn lại |
| Chỉ hiển thị số dư tổng, ví dụ “thiếu 1.000.000” tại M1 | Bù trừ khác chủ thể che khoản hoàn 500.000 và khoản phải thu 1.500.000 | Tính `receivableByParty` và `refundPayableByParty`; kiểm tra tổng bằng công thức ở mục 6.3, nhưng vẫn hiển thị từng bên |
| Dịch vụ đã hủy nên đánh dấu đã hoàn tiền | Nhầm trạng thái chỉ định với dòng điều chỉnh và chứng từ hoàn; người đối chiếu mất dấu khoản còn phải hoàn | Gắn ba sự kiện riêng bằng tham chiếu gốc; chỉ giảm thu thuần sau bản ghi hoàn giả lập hoàn tất, không khi vừa nhận hủy |
| Cùng `sourceEventId` thì luôn bỏ qua hoặc luôn ghi đè | Chỉ kiểm tra mã mà không kiểm tra nội dung: có thể bỏ mất xung đột hoặc ghi đè bằng dữ liệu không rõ nguồn | So sánh cả nguồn, mã và `payloadHash`; cùng nội dung trả kết quả cũ, khác nội dung mở ngoại lệ; đính chính hợp lệ cần phiên bản và liên kết riêng |
| Số dư bằng 0 nên cho người lập tự chốt ảnh chụp cũ | Bỏ qua quyền duyệt, phạm vi và thay đổi đồng thời; bản chốt không khớp sổ hiện hành | Duyệt đúng phạm vi, tách người lập/người duyệt và so sánh `ledgerVersion` khi ghi; lệch phiên bản phải tính lại và duyệt lại |
| Gộp hồ sơ trùng rồi tự cộng tài khoản hoặc xóa xác nhận cũ | Đồng nhất phê duyệt định danh với phê duyệt tài chính; làm sai chủ thể, nguồn và lịch sử | Yêu cầu rà soát thủ công trước gộp định danh, giữ ánh xạ mã cũ/mới; thay đổi liên kết tài khoản phải có quyền và phê duyệt riêng, không tự chuyển tiền |
| Đính chính kết quả v2 làm mở lại đợt hoặc sửa phí; cấp toàn quyền cho viện phí để “xử lý nhanh” | Trộn quyền đọc kết quả, xử lý viện phí và ghi nhận ra viện; tăng phạm vi truy cập không cần thiết | Chỉ lưu tham chiếu v1/v2 theo quyền; điều chỉnh phí cần đầu vào được duyệt riêng; thử các yêu cầu vượt quyền và xác nhận dữ liệu không đổi |

## Bài thực hành

Bốn bài dưới đây là bốn ca độc lập, không cộng số liệu với nhau hoặc với mục 6. Mọi số tiền là VND giả lập; phân bổ trách nhiệm là đầu vào đã được duyệt trong mô phỏng, không yêu cầu tính quyền lợi bảo hiểm thật. Chỉ lập đặc tả và bảng dữ liệu, không thực hiện thanh toán hay liên hệ bên ngoài.

### Bài 1. Ghi nhận thông báo khi sổ còn khoản tồn

Đợt `IP-SIM-511` thuộc `P-SIM-511`, tài khoản `AC-SIM-511` có phí thuần 2.500.000, phân bổ người bệnh 900.000 và bảo hiểm 1.600.000. Đã thu đúng tài khoản: người bệnh 900.000, bảo hiểm 1.000.000; chưa có hoàn hoặc ngoại lệ sổ khác. Ban đầu `dischargeRecordingState=CHUA_GHI_NHAN`, `accountState=DANG_DOI_CHIEU`.

Nguồn `SRC-SIM-511` gửi lần đầu `EVT-DR-SIM-511`, tham chiếu độc lập `DEC-OPAQUE-511`, phiên bản nguồn 1, đã ghép đúng đợt. Không có đề nghị chốt sổ.

**Đầu ra:** bảng theo từng bên gồm trách nhiệm, thu thuần, phải thu, phải hoàn; hai trạng thái sau tiếp nhận; danh sách tối thiểu năm trường của bản ghi nguồn cần lưu. Nêu những bản ghi không được tự phát sinh từ sự kiện này.

### Bài 2. Hủy dịch vụ đã thu và khoản tồn khác bên

Đợt `IP-SIM-522` đã có `DR-SIM-522-v1` hợp lệ. `AC-SIM-522` đang đối chiếu, phí ban đầu 3.000.000: người bệnh chịu 1.400.000, bảo hiểm chịu 1.600.000. Đã thu người bệnh 1.400.000 và bảo hiểm 1.100.000. Nguồn thông báo hủy `SR-SIM-522`; điều chỉnh giảm phí 200.000, toàn bộ thuộc phần người bệnh, đã được duyệt. Chưa ghi nhận hoàn. Sau đó, một bản ghi hoàn giả lập 200.000 cho người bệnh được xác nhận hoàn tất và phân bổ đúng tài khoản. Không có khoản thu bảo hiểm bổ sung.

**Đầu ra:** hai bảng đối chiếu, trước và sau hoàn; phép kiểm tra tổng phí thuần; ba sự kiện phân biệt hủy/điều chỉnh/hoàn. Kết luận có thể chốt sổ theo quy tắc bài không và trạng thái ra viện có thay đổi không.

### Bài 3. Thông điệp trùng, xung đột và kết quả đến muộn

Đợt `IP-SIM-533` có sổ `AC-SIM-533` đã đóng hợp lệ với bản chốt `CL-SIM-533-v1`, không có khoản tồn. Thông báo ra viện từ nguồn `SRC-SIM-533` đến theo thứ tự:

| Lần nhận | Mã sự kiện | Nhãn hash nội dung giả lập | Dữ liệu khác |
|---|---|---|---|
| 1 | `EVT-DR-SIM-533` | `H-A` | Định danh đúng; tham chiếu `DEC-OPAQUE-533`; phiên bản nguồn 1 |
| 2 | `EVT-DR-SIM-533` | `H-A` | Giống hoàn toàn lần 1 |
| 3 | `EVT-DR-SIM-533` | `H-B` | Cùng mã nhưng đổi nội dung; không có phiên bản đính chính hoặc liên kết thay thế hợp lệ |

Sau ba lần nhận, nguồn kết quả gửi `RES-SIM-533-v2` thay `v1`, có thông tin phiên bản hợp lệ. Không có đầu vào điều chỉnh phí. Các nhãn `H-A`, `H-B` chỉ biểu diễn so sánh nội dung trong bài, không phải giá trị hash thực.

**Đầu ra:** bảng xử lý ba lần nhận, số bản ghi xác nhận có hiệu lực, hai trạng thái cuối cùng, trường truy vết cần giữ cho kết quả v2. Nêu ít nhất ba đối tượng không tự đổi vì có v2.

### Bài 4. Chốt đồng thời, quyền thao tác và hồ sơ trùng

`IP-SIM-544` có `DR-SIM-544-v1` đã ghi nhận. `AC-SIM-544` đang đối chiếu tại `ledgerVersion=L8`, phạm vi `SCOPE-SIM-544` chỉ gồm tài khoản này: phí thuần 3.000.000; người bệnh chịu và đã nộp giả lập 1.000.000; bảo hiểm chịu và đã nộp giả lập 2.000.000; không có khoản tồn. `VP-SIM-544` lập đề nghị chốt `L8`, `DUYET-SIM-544` là người duyệt độc lập, đều có quyền trong phạm vi tài khoản.

Trước lúc ghi chốt, một điều chỉnh phí được duyệt riêng giảm trách nhiệm người bệnh 100.000 được ghi thành `L9`; chưa hoàn. Cùng lúc, có đề nghị gộp `P-SIM-544` với `P-SIM-545` chưa được con người phê duyệt. Nhân sự viện phí yêu cầu sửa `DR-SIM-544-v1`; nhân sự hành chính nội trú yêu cầu sửa phân bổ bảo hiểm, cả hai không có quyền tương ứng.

**Đầu ra:** bảng kết quả các yêu cầu chốt/sửa/gộp, số phải hoàn và phải thu sau `L9`, trạng thái hai luồng, bộ trường cho bản chốt tương lai sau khi khoản tồn được xử lý hợp lệ. Viết bốn tiêu chí Cho trước–Khi–Thì cho xung đột phiên bản, sửa vượt quyền, gộp chưa duyệt và tính độc lập của bản ghi ra viện. Không giả định khoản hoàn đã được thực hiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Bên | Trách nhiệm | Thu thuần | Phải thu | Phải hoàn |
|---|---:|---:|---:|---:|
| Người bệnh | 900.000 | 900.000 | 0 | 0 |
| Bảo hiểm | 1.600.000 | 1.000.000 | 600.000 | 0 |
| Tổng | 2.500.000 | 1.900.000 | 600.000 | 0 |

Sau tiếp nhận, `dischargeRecordingState=DA_GHI_NHAN`, `accountState=DANG_DOI_CHIEU`. Lưu `sourceSystem=SRC-SIM-511`, `sourceEventId=EVT-DR-SIM-511`, `patientRef=P-SIM-511`, `encounterRef=IP-SIM-511`, `opaqueDecisionRef=DEC-OPAQUE-511`, `sourceVersion=1`, cùng hash, thời điểm nguồn/thời điểm nhận và người/thành phần ghi nhận. Không tự tạo khoản thu, hoàn, bản chốt hoặc quyết định ra viện mới: sự kiện chỉ cung cấp đầu vào ghi nhận hành chính, còn 600.000 là công việc đối chiếu của bảo hiểm.

**Bài 2.** Phí thuần mới là 2.800.000; trách nhiệm người bệnh 1.200.000, bảo hiểm 1.600.000.

| Mốc / bên | Thu thuần | Phải thu | Phải hoàn |
|---|---:|---:|---:|
| Trước hoàn / người bệnh | 1.400.000 | 0 | 200.000 |
| Trước hoàn / bảo hiểm | 1.100.000 | 500.000 | 0 |
| Trước hoàn / tổng | 2.500.000 | 500.000 | 200.000 |
| Sau hoàn / người bệnh | 1.200.000 | 0 | 0 |
| Sau hoàn / bảo hiểm | 1.100.000 | 500.000 | 0 |
| Sau hoàn / tổng | 2.300.000 | 500.000 | 0 |

Trước hoàn: `2.800.000 = 2.500.000 + 500.000 - 200.000`; sau hoàn: `2.800.000 = 2.300.000 + 500.000`. Ba sự kiện là hủy `SR-SIM-522`, dòng điều chỉnh -200.000 liên kết phí gốc và bản ghi hoàn hoàn tất 200.000 liên kết đúng bên/tài khoản. Chưa thể chốt vì bảo hiểm còn phải thu 500.000. Tài khoản vẫn `DANG_DOI_CHIEU`, ra viện vẫn `DA_GHI_NHAN`; trạng thái chỉ định không phải bằng chứng đã hoàn tiền.

**Bài 3.**

| Lần nhận | Kết quả nghiệp vụ | Truy vết |
|---|---|---|
| 1 | Tạo một bản ghi xác nhận có nguồn, chuyển ghi nhận thành `DA_GHI_NHAN` | Lưu nguồn, mã, hash, đợt, phiên bản, tham chiếu quyết định và thời điểm |
| 2 | Trả kết quả xử lý trước đó; không tạo thêm xác nhận có hiệu lực | Có thể lưu lần nhận lặp với tham chiếu kết quả cũ, không nhân bản nghiệp vụ |
| 3 | Giữ bản hiện hành; đưa vào ngoại lệ xung đột nội dung | Giữ dấu vết hai nội dung theo quyền và lý do cần đối chiếu; không xem đây là bản đính chính hợp lệ |

Có đúng một bản ghi xác nhận có hiệu lực. Cuối ca, `DA_GHI_NHAN` và `DA_DONG` giữ độc lập; xung đột thông báo không tự mở sổ vì không có tác động phí được duyệt. Với kết quả, lưu mã v1/v2, quan hệ thay thế, nguồn, phiên bản và thông tin người/thành phần, thời điểm, lý do đính chính theo hợp đồng dữ liệu. Không tự đổi đợt nội trú, chỉ định, bản ghi ra viện hoặc tài khoản/bản chốt vì kết quả v2 chỉ là cập nhật đối tượng kết quả.

**Bài 4.**

| Yêu cầu / thay đổi | Kết quả đúng |
|---|---|
| Chốt dựa trên `L8` sau khi `L9` tồn tại | Từ chối vì xung đột phiên bản; không tạo bản chốt dựa trên dữ liệu cũ |
| Điều chỉnh được duyệt -100.000 | Phí thuần còn 2.900.000; trách nhiệm người bệnh 900.000, bảo hiểm 2.000.000; thu thuần tổng vẫn 3.000.000 nên phải hoàn người bệnh 100.000; phải thu từng bên đều 0 |
| Hai yêu cầu sửa vượt quyền | Từ chối, giữ dữ liệu đích nguyên vẹn, lưu vết yêu cầu theo mô hình phân quyền |
| Đề nghị gộp hồ sơ chưa duyệt | Giữ trong hàng đợi rà soát thủ công; không gộp định danh, tài khoản hoặc chuyển liên kết/tiền |

Giữ `dischargeRecordingState=DA_GHI_NHAN`; đặt sổ vào `CHO_DIEU_CHINH` theo luồng điều chỉnh, chưa `DA_DONG` vì còn khoản hoàn. Bản chốt tương lai phải có `closureId`, `accountId`, `scopeId`, `closedLedgerVersion` sau xử lý hoàn và đối chiếu lại, tham chiếu phí/phân bổ/thu/hoàn, số tồn từng bên, người lập/người duyệt khác nhau, thời điểm duyệt và liên kết lịch sử. Chưa có số phiên bản tương lai nên không tự khẳng định vẫn chốt `L9` hoặc đã có bản hoàn.

Bốn tiêu chí mẫu:

1. **Cho trước** đề nghị dựa trên `L8` và sổ hiện tại `L9`; **Khi** ghi chốt; **Thì** báo xung đột, không tạo bản chốt, yêu cầu đối chiếu/duyệt phiên bản mới.
2. **Cho trước** vai trò viện phí không có quyền sửa ra viện và hành chính không có quyền sửa phân bổ; **Khi** gửi hai yêu cầu sửa; **Thì** cả hai bị từ chối, dữ liệu không đổi và truy vết đủ chủ thể/đối tượng/kết quả.
3. **Cho trước** đề nghị gộp hai hồ sơ chưa được con người duyệt; **Khi** tiếp nhận đề nghị; **Thì** chỉ tạo việc rà soát, giữ nguyên các định danh, nguồn và tài khoản; không tự hợp nhất.
4. **Cho trước** `DR-SIM-544-v1` và khoản phải hoàn 100.000; **Khi** sổ chuyển `CHO_DIEU_CHINH`; **Thì** bản ghi ra viện và tham chiếu quyết định nguồn giữ nguyên, không tạo chỉ dẫn về việc ra viện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bản ghi xác nhận ra viện không phải là nơi tạo quyết định ra viện?
2. `CHUA_GHI_NHAN` và hàng đợi lỗi định danh cho biết điều gì, và không cho biết điều gì về người bệnh?
3. Vì sao không thể đọc FHIR R4 `Account.status=inactive` thành “đã thanh toán đủ”?
4. Tổng thu thuần bằng phí thuần đã đủ để kết luận không còn khoản tồn chưa? Vì sao?
5. Vì sao thông điệp cùng mã nhưng khác hash không được xử lý như một bản gửi trùng giống hệt hoặc một đính chính hợp lệ?
6. Kết quả có v2 sau khi chốt sổ thì cần giữ điều gì, và khi nào luồng viện phí mới được thay đổi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Bản ghi chỉ tiếp nhận một sự kiện đã có từ nguồn có thẩm quyền, gắn đúng đợt và giữ tham chiếu không diễn giải. Tạo quyết định là trách nhiệm độc lập ngoài phạm vi bài; quyền bấm ghi nhận không trao quyền ra quyết định.
2. Chúng mô tả hệ thống đang thiếu bản ghi ghép thành công hoặc cần sửa liên kết dữ liệu. Không đủ để suy ra người bệnh chưa ra viện, chưa được ra viện hay phải chờ tiền/hồ sơ.
3. Bộ mã chuẩn mô tả tài khoản có sẵn để sử dụng hay không, không xác nhận kết quả đối chiếu hoặc số dư từng bên. Cần bản chốt nội bộ có phạm vi, phiên bản và kiểm chứng riêng, không suy ra từ mã chuẩn.
4. Chưa đủ: một bên nộp thừa và bên khác thiếu có thể làm tổng khớp mà vẫn còn phải thu và phải hoàn. Ngay cả khi từng bên bằng 0 vẫn phải kiểm tra phạm vi, ngoại lệ, phiên bản và quyền duyệt theo quy tắc mô phỏng.
5. Mã trùng với nội dung khác tạo xung đột về danh tính sự kiện; tự bỏ qua sẽ che dữ liệu khác, ghi đè sẽ mất dấu vết. Chỉ tiếp nhận đính chính khi có hợp đồng dữ liệu về phiên bản/liên kết thay thế và quyền phù hợp; nếu chưa đủ thì đối chiếu ngoại lệ, giữ bản hiện hành.
6. Giữ v1/v2, nguồn và quan hệ đính chính cùng truy vết theo quyền, không diễn giải nội dung kết quả. Viện phí chỉ thay đổi qua đầu vào điều chỉnh riêng đã được phê duyệt; sau chốt phải tạo phiên bản điều chỉnh liên kết bản chốt cũ, không sửa/xóa bản cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Hai trạng thái ra viện hành chính và sổ có trường, lịch sử và nhãn màn hình riêng; đổi một trạng thái không tự sửa trạng thái kia.
- [ ] Mỗi bản ghi xác nhận truy được nguồn, sự kiện, đợt, tham chiếu quyết định không diễn giải, phiên bản và thời điểm nguồn/nhận.
- [ ] Phân biệt được hồ sơ người bệnh, lịch hẹn, đợt nội trú, chỉ định, kết quả và tài khoản trong bảng dữ liệu; không dùng chung một mã hồ sơ.
- [ ] Tổng phân bổ khớp phí thuần cùng phiên bản; khoản phải thu và phải hoàn được tính riêng từng bên, không bù trừ khác chủ thể.
- [ ] Hủy chỉ định, điều chỉnh phí và hoàn giả lập có bản ghi và tham chiếu riêng; nhận lặp không tạo thêm giảm phí/hoàn.
- [ ] Có kiểm thử thông điệp cùng mã/cùng hash và cùng mã/khác hash; nhánh xung đột giữ được bản hiện hành và dấu vết.
- [ ] Bản chốt xác định rõ tài khoản, phạm vi, phiên bản; so sánh phiên bản khi ghi để từ chối chốt dữ liệu cũ.
- [ ] Quyền theo vai trò/phạm vi được thử bằng yêu cầu vượt quyền; người lập không tự duyệt đề nghị của mình.
- [ ] Nhánh điều chỉnh sau chốt và kết quả v2 giữ liên kết lịch sử, không tự mở lại đợt hoặc thay bản ghi ra viện.
- [ ] Đề nghị gộp hồ sơ trùng đòi hỏi rà soát/phê duyệt thủ công, không tự cộng sổ hoặc chuyển tiền/liên kết tài khoản.
- [ ] Màn hình và tiêu chí kiểm thử không biến tiền, bảo hiểm, thiếu hồ sơ hoặc trạng thái phần mềm thành điều kiện giữ người bệnh, trì hoãn ra viện hay giữ lại dịch vụ.
- [ ] Toàn bộ mã, số tiền và chứng từ là giả lập; không dùng dữ liệu/thanh toán thật, tiêu chí chuyên môn ra viện hoặc hướng dẫn chẩn đoán/điều trị.

## 11. Tóm tắt

Xác nhận ra viện trong hệ thống hành chính là bản ghi tiếp nhận một sự kiện nguồn có thẩm quyền. Đóng tài khoản viện phí là kết quả đối chiếu một phạm vi sổ có phiên bản. Hai nghiệp vụ liên kết qua định danh đợt nội trú nhưng có nguồn dữ liệu, quyền sửa và lịch sử riêng.

Ca giả lập cho thấy có thể đã ghi nhận thông báo ra viện trong khi bảo hiểm còn phải thu và người bệnh còn phải hoàn. Các khoản tồn tiếp tục được theo dõi đúng chủ thể, không làm thay đổi quyết định nguồn. Khi sổ được chốt, hồ sơ người bệnh, bản ghi ra viện và các phiên bản kết quả không bị sửa theo.

## Tài liệu tham khảo

Các nguồn được dùng để đối chiếu ranh giới dữ liệu và tên trường chuẩn, không dùng làm quy định ra viện hay quy tắc chi trả tại Việt Nam:

- [HL7 FHIR R4, Encounter](https://hl7.org/fhir/R4/encounter.html): phạm vi đợt tương tác và sự phân biệt với lịch hẹn.
- [HL7 FHIR R4, Account](https://hl7.org/fhir/R4/account.html): vai trò của tài khoản và trách nhiệm chi trả; việc tính số dư chi tiết thuộc hệ thống viện phí.
- [HL7 FHIR R4, AccountStatus](https://hl7.org/fhir/R4/codesystem-account-status.html): ý nghĩa trạng thái khả dụng của tài khoản; không đồng nhất với bộ trạng thái sổ nội bộ của bài.

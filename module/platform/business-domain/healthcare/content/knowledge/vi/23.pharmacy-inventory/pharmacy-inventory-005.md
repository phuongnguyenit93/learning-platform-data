# Nhập kho từ nhà cung cấp với chứng từ và lô nhận thực tế

> **Trọng tâm nghiệp vụ:** Phân tích cách hệ thống ghi nhận và đối chiếu một bộ chứng từ nhập đã phát sinh, dữ liệu lô nhận được ghi lại trong lịch sử và quyết định ghi sổ đã được phê duyệt. **Nguyên tắc cốt lõi:** giữ riêng số nguồn, số lịch sử, số được duyệt và số đã ghi sổ; mọi bút toán phải truy nguyên đến từng dòng và phiên bản, không ghi đè để xóa chênh lệch.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chứng từ nguồn, bản ghi nhận lịch sử theo lô, quyết định được duyệt và bút toán tăng số dư.
2. Lập quan hệ truy nguyên từ một bút toán đến đúng dòng chứng từ và đúng phiên bản bản ghi lô.
3. Tính riêng số chứng từ, số được ghi nhận trong lịch sử, số được phép ghi sổ và số chưa ghi sổ cho từng dòng.
4. Thiết kế trạng thái và quyền truy cập để dữ liệu chưa đủ căn cứ không tự tạo số dư.
5. Mô tả cách chống ghi sổ trùng và sửa sai bằng sự kiện liên kết, không xóa lịch sử.

## 1. Bối cảnh và phạm vi

Trong chương **Kho thuốc**, từ “nhập kho” ở bài này chỉ sự kiện tăng số dư trên sổ dữ liệu. Tình huống được đóng kín bằng mã SKU trừu tượng, số đếm quy ước và hồ sơ lịch sử. Không có tên sản phẩm, nhà cung cấp thật, giao dịch mua sắm, hướng dẫn vận chuyển, bảo quản, thao tác vật lý hoặc tiêu chí y tế, chất lượng. Các quyết định chấp thuận được xem như đầu vào đã được người có thẩm quyền duyệt; hệ thống không suy ra căn cứ chuyên môn của chúng.

Bài không nhắc lại kỹ thuật BA cơ bản đã có trong BUSINESS_ANALYSIS. Nội dung tập trung vào đối tượng và quy tắc nghiệp vụ riêng của hệ thống vận hành cơ sở y tế.

## 2. Đặt đối tượng nhập kho đúng chỗ trong hệ thống y tế

Một bản ghi nhập kho không đại diện cho hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định hay kết quả. Những đối tượng đó có định danh và vòng đời riêng:

| Đối tượng | Vai trò trong phạm vi bài | Giới hạn liên kết |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện người sử dụng dịch vụ ở phân hệ khác | Không đưa thông tin cá nhân vào bộ dữ liệu nhập kho này |
| Lịch hẹn và lượt khám | Tổ chức lịch và ghi nhận một lần sử dụng dịch vụ | Không tạo hay sửa theo việc ghi sổ kho |
| Chỉ định và kết quả | Ghi nhận yêu cầu và đầu ra của dịch vụ ở phân hệ khác | Không được suy ra từ số dư SKU |
| Chứng từ nguồn | Nguồn số liệu đối chiếu cho bộ nhập lịch sử | Chưa phải bút toán và chưa làm tăng số dư |
| Bản ghi lô nhận lịch sử | Ghi lại dòng SKU, mã lô và số đếm đã được xác lập ở đầu vào | Không phải hướng dẫn xác lập số liệu ngoài đời |
| Bút toán nhập | Sự kiện dữ liệu làm tăng số dư khi đủ căn cứ được duyệt | Không tự tạo nghĩa vụ thanh toán hoặc khoản thu người bệnh |

Ví dụ, việc sổ tăng 19 đơn vị trừu tượng của SKU-B không chứng minh có 19 lượt khám, 19 người bệnh hay 19 khoản thu. Hệ thống viện phí và đối chiếu quyền lợi bảo hiểm phải có căn cứ dịch vụ, bên chịu phí và trạng thái tài chính riêng. Không gán trách nhiệm thanh toán của người bệnh hoặc bên bảo hiểm từ một dòng nhập kho.

## 3. Bốn lớp dữ liệu cần tách biệt

### 3.1. Chứng từ nguồn

Chứng từ nguồn là một bản chụp dữ liệu lịch sử đã được cung cấp cho hệ thống, gồm mã chứng từ, mã chủ thể phát hành giả lập, phiên bản và các dòng số liệu. Tên chương vẫn dùng từ “nhà cung cấp”, nhưng bài chỉ giữ `issuerRef` vô danh để truy nguyên hồ sơ; không mô tả quan hệ đặt mua hoặc nguồn cung thực tế.

Mỗi dòng chứng từ cần có định danh bền vững. Số thứ tự hiển thị có thể đổi khi sắp xếp giao diện, nên không dùng nó thay cho định danh dòng.

### 3.2. Bản ghi nhận lịch sử theo lô

Đây là dữ liệu đã có về SKU, lô và số đếm được ghi nhận. Mã lô nội bộ là định danh phân biệt đối tượng trong bộ dữ liệu, không chỉ là một chuỗi nhãn hiển thị. Hai nhãn giống nhau không đủ căn cứ tự gộp lô.

Một dòng chứng từ có thể liên hệ nhiều bản ghi lô; một lô có thể xuất hiện trong nhiều bộ nhập. Vì vậy, khóa ghi nhận phải phân biệt được **lần nhập, dòng nhận và lô**, không chỉ chứa SKU hoặc mã lô.

### 3.3. Quyết định ghi sổ đã duyệt

Quyết định là đầu vào độc lập, cho biết chính xác dòng nào, phiên bản nào và số đếm nào được phép ghi sổ. Bài học không xây thuật toán quyết định chấp thuận. Một số đếm “hợp lý” trên màn hình không thay thế quyết định được duyệt.

Các thuộc tính dữ liệu cần đối chiếu gồm: mã quyết định, phiên bản, định danh người duyệt theo vai trò, trạng thái hiệu lực và phạm vi tham chiếu. Không yêu cầu đưa căn cứ y tế hoặc chất lượng vào hệ thống học tập.

### 3.4. Sổ sự kiện và số dư

Sổ sự kiện lưu các lần ghi tăng hoặc đảo sự kiện đã có. Số dư là kết quả tổng hợp từ sự kiện hợp lệ, không phải ô nhập tay trên chứng từ.

```mermaid
flowchart LR
    D[Chứng từ nguồn có phiên bản] --> M[Liên kết theo dòng]
    R[Bản ghi lô nhận lịch sử] --> M
    M --> C[Kiểm tra tính nhất quán dữ liệu]
    A[Quyết định đã duyệt, đúng phạm vi] --> C
    C -->|Đủ căn cứ dữ liệu| J[Sự kiện ghi sổ bất biến]
    C -->|Thiếu hoặc mâu thuẫn| E[Hồ sơ ngoại lệ, chưa tạo số dư]
    J --> B[Số dư suy ra từ sổ]
    J --> T[Tra cứu nguồn và lịch sử]
```

“Đủ căn cứ dữ liệu” ở sơ đồ chỉ là trạng thái liên kết, phiên bản và thẩm quyền phù hợp với quyết định có sẵn. Nó không xác nhận tính phù hợp chuyên môn của bất kỳ vật phẩm nào.

## 4. Mô hình dữ liệu tối thiểu để không mất dấu

| Thực thể | Trường tiêu biểu | Ý nghĩa kiểm soát |
|---|---|---|
| Bộ chứng từ nguồn | `sourceId`, `sourceVersion`, `issuerRef`, `sourceDigest` | Phân biệt hai bản chụp nguồn và phát hiện việc thay nội dung |
| Dòng chứng từ | `sourceLineId`, `skuId`, `documentCount` | Cố định số liệu đối chiếu theo dòng |
| Bản ghi nhận | `receiptId`, `receiptVersion`, `receiptLineId`, `lotId`, `observedCount` | Lưu đúng dữ liệu lịch sử đang được sử dụng |
| Liên kết dòng | `sourceLineId`, `receiptLineId`, `mappedCount` | Phân bổ số tham chiếu khi một dòng nguồn gắn nhiều dòng nhận |
| Quyết định | `decisionId`, `decisionVersion`, `targetReceiptVersion`, `authorizedCount`, `approvalRef` | Xác định phạm vi số đếm được phép ghi sổ |
| Phiên ghi sổ | `postingId`, `idempotencyKey`, `inputDigest`, `postedAt` | Kiểm soát một yêu cầu hợp lệ chỉ sinh một kết quả |
| Dòng sổ | `entryId`, `receiptLineId`, `lotId`, `signedCount`, `decisionId`, `reversesEntryId` | Gắn biến động số dư với nguyên nhân và sự kiện bị đảo nếu có |
| Ngoại lệ | `exceptionId`, `targetLineId`, `differenceType`, `openCount`, `resolutionRef` | Không làm mất phần lệch còn chưa giải quyết |
| Nhật ký truy cập, thay đổi | `actorRef`, `action`, `targetVersion`, `occurredAt`, `outcome` | Phục vụ tra cứu ai đã làm gì trên phiên bản nào |

Các trường là đề xuất mô hình phân tích, không phải một chuẩn dữ liệu bắt buộc. `sourceDigest` hỗ trợ phát hiện thay đổi nội dung nhưng không tự chứng minh nguồn đáng tin cậy hoặc người dùng có thẩm quyền.

### Quy tắc định danh và phiên bản

- `skuId` trong bộ dữ liệu chỉ mang nghĩa phân loại trừu tượng. Bài không sử dụng tên thương mại, thành phần hoặc quy cách thực tế.
- Mọi số đếm dùng chung một đơn vị quy ước 1:1, không có chuyển đổi đơn vị.
- `lotId` là định danh nội bộ ổn định; nhãn lô chỉ là thuộc tính hiển thị.
- Bản ghi nhận phiên bản 2 không tự thừa hưởng quyết định chỉ tham chiếu phiên bản 1.
- Thời điểm ghi dữ liệu nguồn và thời điểm ghi sổ là hai trường riêng. Không sửa một trường để làm khớp trường kia.
- Một chứng từ có thể được ghi sổ qua nhiều phần đã duyệt. Mỗi phần phải có phạm vi không chồng lấn và số còn lại truy nguyên được.

### Phân biệt nguồn gốc, nhật ký và biên nhận dữ liệu

Ba loại bằng chứng sau bổ trợ nhau, không thay thế nhau:

- **Nguồn gốc dữ liệu:** giải thích dòng sổ được tạo từ bản nguồn, quyết định và hoạt động nào. Có thể tham khảo các quan hệ `target`, `entity`, `agent`, cùng thời điểm hoạt động và thời điểm ghi nhận của [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html). Trong mô hình bài học, cần trỏ đúng phiên bản để việc nguồn đổi về sau không làm thay đổi lời giải thích của bút toán cũ.
- **Nhật ký kiểm toán:** ghi tác nhân, hành động, đối tượng, thời điểm và kết quả truy cập hoặc thay đổi. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) phân biệt nhật ký sự kiện với nguồn gốc dữ liệu. Một bản ghi “đã xem RC-SIM-024/v1” không chứng minh đã được duyệt ghi sổ; quyền đọc nhật ký cũng cần được giới hạn.
- **Biên nhận xử lý dữ liệu:** trả mã yêu cầu, kết quả đã xác nhận và tham chiếu phiên ghi sổ để tra cứu khi mất phản hồi. [HL7 FHIR R4 Bundle, Transaction/Batch Response](https://hl7.org/fhir/R4/bundle.html) là nguồn tham khảo về phản hồi từng phần tử và các trường trạng thái, vị trí kết quả, phiên bản, thông tin cảnh báo. Đây không phải chứng từ giao nhận vật lý, hóa đơn hay biên lai thu tiền.

Các trường và biên nhận trong bài là **thiết kế nội bộ**, không tuyên bố tuân thủ một hồ sơ FHIR. Tham khảo chuẩn không tự quyết định quyền ghi sổ, quy tắc chống lặp hay số được duyệt của cơ sở. Tương tự, [HL7 FHIR R5 InventoryReport](https://hl7.org/fhir/R5/inventoryreport.html) giúp phân biệt báo cáo số hiện có (`snapshot`) với báo cáo chênh lệch (`difference`); không được cộng một bản chụp tổng như một lần tăng sổ mới. Đây là tài nguyên R5 ở mức Trial Use, không phải tài nguyên R4 hoặc chuẩn bắt buộc cho mô hình này.

## 5. Trạng thái nghiệp vụ và điều kiện chuyển trạng thái

### 5.1. Vòng đời bộ dữ liệu nhập

| Trạng thái | Ý nghĩa | Có ảnh hưởng số dư? |
|---|---|---|
| `DRAFT` | Đã có bản chụp nguồn hoặc bản ghi nhận nhưng liên kết còn đang bổ sung | Không |
| `PENDING_DECISION` | Đã ghi nhận chênh lệch, chưa có quyết định hiệu lực đủ phạm vi | Không |
| `AUTHORIZED` | Có quyết định được duyệt cho một phạm vi dòng, phiên bản và số đếm cụ thể | Chưa |
| `POSTED` | Phạm vi được duyệt đã có sự kiện ghi sổ thành công | Có, đúng phần đã ghi |
| `VOIDED` | Bộ dữ liệu chưa ghi sổ đã bị hủy về mặt hành chính, có lý do lưu lại | Không |

`POSTED` không đồng nghĩa mọi chênh lệch của bộ chứng từ đã được giải quyết. Ví dụ, có thể đã ghi sổ 97 đơn vị trong khi vẫn còn 2 đơn vị trên bản ghi nhận chưa có quyết định ghi sổ. Trạng thái ngoại lệ phải được lưu riêng, không buộc chúng biến mất khi phiên ghi sổ hoàn tất.

Bản ghi đã `POSTED` không chuyển trực tiếp sang `VOIDED` để làm mất ảnh hưởng sổ. Nếu có sai dữ liệu, phải tạo hồ sơ điều chỉnh liên kết với sự kiện cũ và sử dụng quyết định điều chỉnh đã được duyệt.

### 5.2. Các điểm kiểm soát trước khi tạo sự kiện dữ liệu

1. Nguồn, dòng nhận và lô tham chiếu đều tồn tại trong đúng phạm vi bộ nhập.
2. SKU trên các liên kết không mâu thuẫn và tổng phân bổ không lặp số đếm.
3. Quyết định hiệu lực trỏ đúng phiên bản bản ghi nhận, đúng dòng và đúng số được phép ghi.
4. Người thực hiện có quyền ghi sổ, không tự cấp quyền phê duyệt cho chính mình.
5. Phạm vi yêu cầu chưa được sử dụng để tạo một bút toán nhập khác.
6. Mọi chênh lệch chưa được xử lý vẫn có hồ sơ ngoại lệ, không tự biến thành số đã ghi sổ.

Nếu một điểm không đạt, hệ thống trả lý do cụ thể theo mã dòng hoặc mã phiên bản. Không thông báo chung “nhập kho thất bại” khi chỉ một liên kết dữ liệu bị thiếu.

## 6. Đối chiếu số lượng: giữ riêng từng nguồn sự thật

Với mỗi dòng nhận `i`, ký hiệu:

- `Dᵢ`: số trên dòng chứng từ được phân bổ cho dòng nhận.
- `Oᵢ`: số được ghi nhận ở bản ghi lịch sử.
- `Aᵢ`: số được quyết định đã duyệt cho phép ghi sổ.
- `Pᵢ`: số đã ghi sổ cho chính phạm vi dòng này.
- `Uᵢ = Oᵢ − Pᵢ`: số trên bản ghi nhận chưa có trong sổ nhập của phạm vi đang xét.

Trong ca đơn giản của bài, chưa có sự kiện điều chỉnh và chỉ có một quyết định cho mỗi dòng:

```text
0 ≤ Pᵢ ≤ Aᵢ ≤ Oᵢ
Sai lệch lịch sử so với chứng từ: Oᵢ − Dᵢ
Sai lệch đã ghi sổ so với chứng từ: Pᵢ − Dᵢ
Số trên bản ghi nhận chưa ghi sổ: Uᵢ = Oᵢ − Pᵢ
Sau khi ghi đủ phần được duyệt: Pᵢ = Aᵢ
```

`Aᵢ` không nhất thiết nhỏ hơn hoặc bằng `Dᵢ`: số chứng từ và số được duyệt là hai lớp dữ liệu khác nhau. Trong bài thực hành, quyết định được cung cấp sẵn; hệ thống không tự lấy `min(Dᵢ, Oᵢ)` làm số được phép ghi.

`Uᵢ` không phải số dư khả dụng, không mang ý nghĩa y tế và không tự dẫn đến thao tác với hàng hóa. Nó chỉ biểu thị phần dữ liệu lịch sử chưa được phản ánh trong sổ ở phạm vi đang đối chiếu.

Khi có nhiều lần ghi sổ hoặc đảo sổ, không lấy một phép trừ đơn giản để kết luận quyết định cũ còn được phép dùng lại. Hệ thống phải theo dõi phạm vi quyết định đã sử dụng và các sự kiện điều chỉnh liên kết. Quyết định bổ sung, thay thế hay hủy hiệu lực phải được ghi rõ ở phiên bản tương ứng.

### Không bù trừ chênh lệch giữa các dòng

Một dòng thiếu 2 và dòng khác thừa 2 có tổng chênh lệch bằng 0 nhưng vẫn có hai sai lệch cần theo dõi. Không dùng tổng toàn bộ chứng từ để kết luận từng lô đã khớp. Phải đối chiếu ít nhất theo bộ nhập, dòng, SKU và lô; không chuyển số giữa hai lô chỉ để báo cáo đẹp hơn.

## 7. Sản phẩm mẫu: bộ nhập lịch sử RC-SIM-024 đầu-cuối

### 7.1. Dữ liệu đầu vào đóng kín

Toàn bộ mã dưới đây là giả lập. Chủ thể phát hành chỉ có mã `ISS-SIM-07`. Chứng từ `DOC-SIM-024/v1` và bản ghi nhận `RC-SIM-024/v1` đã được cung cấp từ trước. Không có hoạt động mua, giao nhận hoặc đánh giá vật phẩm trong tình huống.

Trước bộ nhập này, sổ đang có tổng số đếm SKU-A là 10 và SKU-B là 5. Cả hai là số dư tổng theo SKU của các sự kiện trước, không được mặc định thuộc các lô mới bên dưới.

Quyết định `DEC-SIM-024/v1` đã được duyệt độc lập và chỉ định đúng các số ở cột “được phép ghi”. Căn cứ ra quyết định nằm ngoài bài. Phiên ghi sổ lần đầu cần sử dụng trọn phạm vi đã duyệt này.

| Dòng nhận | Dòng nguồn | SKU | Lô nội bộ | Số chứng từ D | Số lịch sử O | Được phép ghi A |
|---|---|---|---|---:|---:|---:|
| RL-01 | DL-01 | SKU-A | LOT-SIM-A1 | 50 | 48 | 48 |
| RL-02 | DL-02 | SKU-A | LOT-SIM-A2 | 30 | 32 | 30 |
| RL-03 | DL-03 | SKU-B | LOT-SIM-B1 | 20 | 19 | 19 |
| **Tổng** | | | | **100** | **99** | **97** |

Cả ba dòng dùng một đơn vị số đếm trừu tượng. Không có giá, tiền, tỷ lệ bảo hiểm hoặc nghĩa vụ thanh toán được cung cấp; không được tự suy ra các giá trị này.

### 7.2. Diễn giải từng dòng

- **RL-01:** lịch sử ghi nhận 48 so với chứng từ 50, lệch −2. Quyết định cho phép ghi 48. Ghi xong không còn phần lịch sử chưa ghi sổ, nhưng sai lệch chứng từ −2 vẫn cần hồ sơ theo dõi.
- **RL-02:** lịch sử ghi nhận 32 so với chứng từ 30, lệch +2. Quyết định chỉ cho ghi 30. Hai đơn vị còn lại giữ trong hồ sơ ngoại lệ; không tự cộng vào sổ và không tự sửa lịch sử thành 30.
- **RL-03:** lịch sử ghi nhận 19 so với chứng từ 20, lệch −1. Quyết định cho ghi 19. Sai lệch chứng từ −1 vẫn tồn tại sau khi ghi sổ phần được duyệt.

Tổng lệch lịch sử so với chứng từ là `99 − 100 = −1`. Tuy nhiên, tổng độ lớn chênh lệch từng dòng là `2 + 2 + 1 = 5`. Hai chỉ số trả lời hai câu hỏi khác nhau; báo cáo chỉ nêu “thiếu 1” sẽ che mất dòng có số lịch sử cao hơn chứng từ.

### 7.3. Kết quả cần có sau ghi sổ

| Dòng nhận | P đã ghi sổ | U chưa ghi sổ | P − D | Hồ sơ cần giữ |
|---|---:|---:|---:|---|
| RL-01 | 48 | 0 | −2 | Sai lệch với chứng từ 2 |
| RL-02 | 30 | 2 | 0 | Sai lệch lịch sử +2 và phần chưa ghi 2 |
| RL-03 | 19 | 0 | −1 | Sai lệch với chứng từ 1 |
| **Tổng** | **97** | **2** | **−3** | Theo dõi riêng từng dòng |

Với RL-02, chênh lệch lịch sử +2 và phần chưa ghi 2 là hai góc nhìn trên cùng phạm vi số đếm. Không cộng chúng thành 4 đơn vị ngoại lệ.

Số dư sau phiên này, xét tổng theo SKU:

```text
SKU-A: 10 + 48 + 30 = 88
SKU-B:  5 + 19      = 24
Tổng:  15 + 97     = 112
```

Báo cáo theo lô mới chỉ hiển thị tăng 48 cho LOT-SIM-A1, tăng 30 cho LOT-SIM-A2 và tăng 19 cho LOT-SIM-B1. Không phân bổ 15 đơn vị số dư đầu kỳ vào các lô mới khi không có dữ liệu về lô đầu kỳ.

### 7.4. Dấu vết của một dòng ghi sổ

Một dòng sổ tăng 30 của RL-02 cần truy nguyên được:

```text
POST-SIM-024 / ENTRY-02
  -> RC-SIM-024/v1 / RL-02
  -> SKU-A / LOT-SIM-A2
  -> DOC-SIM-024/v1 / DL-02 / số chứng từ 30
  -> số lịch sử 32
  -> DEC-SIM-024/v1 / phạm vi RL-02 / được phép ghi 30
  -> EX-SIM-024-02 / số lịch sử chưa ghi 2 / trạng thái OPEN
```

Một mã chứng từ chung ở đầu phiếu không thay thế chuỗi truy nguyên này. Người đối chiếu phải nhìn được vì sao sổ là 30 trong khi bản ghi lịch sử vẫn là 32, mà không cần sửa một trong hai nguồn để chúng bằng nhau.

### 7.5. Tiêu chí chấp nhận của tình huống

1. Một phiên ghi sổ thành công tạo ba dòng sổ với số đếm 48, 30, 19 và đúng lô.
2. Tổng tăng số dư là 97; tổng số dư theo SKU sau phiên là 112.
3. Dữ liệu chứng từ vẫn là 100 và dữ liệu lịch sử vẫn là 99, không bị ghi đè thành 97.
4. RL-02 còn 2 đơn vị trên hồ sơ ngoại lệ, chưa nằm trong sổ nhập.
5. Các sai lệch theo dòng vẫn truy vấn được dù trạng thái phiên ghi sổ đã thành công.
6. Không phát sinh hồ sơ người bệnh, lượt khám, khoản thu hoặc khoản phải trả chỉ từ phiên ghi sổ này.

### 7.6. Ba lựa chọn thiết kế và lý do

1. **Giữ bốn lớp số liệu D/O/A/P:** nếu chỉ lưu số cuối 97, người đối chiếu không giải thích được nguồn 100 và lịch sử 99. Các bảng trên giữ nguyên số của từng lớp, còn quyết định xác định phần được ghi, không lấy tổng làm căn cứ duyệt.
2. **Tách kết quả ghi sổ và ngoại lệ:** `POSTED` xác nhận ba bút toán đã hoàn tất, không tuyên bố các sai lệch đã hết. RL-02 vẫn gắn hồ sơ `EX-SIM-024-02`, vì đóng ngoại lệ theo trạng thái phiên sẽ làm mất phần chưa được phép ghi.
3. **Chốt phiên bản và phạm vi trong một lần ghi nhận nhất quán:** liên kết nguồn, quyết định, ba dòng sổ và kết quả chống lặp cùng xác định một phiên. Nhờ vậy, phiên đến sau không thể dùng một khóa khác để ghi lại phần quyết định đã dùng; lỗi giữa chừng cũng không để lại tổng tăng dở dang.

### 7.7. Biên nhận và bảng nghiệm thu hành vi

Với các đầu vào mục 7.1, người có quyền gửi `POSTKEY-SIM-024-01` khi bộ dữ liệu đang `AUTHORIZED`. Hệ thống kiểm tra mục 5.2, ghi ba sự kiện rồi mới trả biên nhận dưới đây. Đây là toàn bộ biên nhận kết quả của phiên mẫu; bảng mục 7.3 và chuỗi mục 7.4 là các phần truy nguyên được liên kết với nó, không phải dữ liệu thay thế nguồn.

| Trường biên nhận nội bộ | Giá trị kết quả |
|---|---|
| `requestKey` / `postingId` | `POSTKEY-SIM-024-01` / `POST-SIM-024` |
| `receiptRef` / `decisionRef` | `RC-SIM-024/v1` / `DEC-SIM-024/v1` |
| `result` / `entryRefs` | `POSTED` / `ENTRY-01`, `ENTRY-02`, `ENTRY-03` thuộc `POST-SIM-024` |
| `postedByLine` / `totalPosted` | RL-01: 48; RL-02: 30; RL-03: 19 / 97 |
| `unpostedByLine` | RL-01: 0; RL-02: 2; RL-03: 0 |
| `exceptionRef` | `EX-SIM-024-02` vẫn `OPEN`; các sai lệch chứng từ khác vẫn truy vấn được theo mục 7.3 |
| `financialConclusion` | `NOT_DETERMINED`: không có dữ kiện xác định nghĩa vụ tài chính |

| Given: tiền điều kiện | When: sự kiện | Then: kết quả quan sát được |
|---|---|---|
| Đúng v1, đủ quyền, chưa dùng phạm vi quyết định | Gửi yêu cầu lần đầu | Có đúng ba dòng 48/30/19; số dư SKU-A 88, SKU-B 24; trả biên nhận trên |
| Phiên đã thành công nhưng phản hồi bị mất | Gửi lại cùng khóa và nội dung | Trả cùng `POST-SIM-024`; số dòng vẫn là 3, tổng tăng vẫn là 97 |
| Bộ dữ liệu là v2, quyết định chỉ bao phủ v1 | Gửi một yêu cầu chưa được ghi sổ dùng v2 | Chặn vì lệch phiên bản; không tạo bút toán, không tự sửa quyết định |
| Một phiên khác vừa dùng hết phạm vi được duyệt | Gửi với khóa mới trên cùng phạm vi | Không ghi thêm; nêu phạm vi đã dùng và tham chiếu kết quả mà người dùng được quyền xem |
| Người gửi không có quyền ghi sổ | Yêu cầu được gửi dù giao diện còn hiển thị nút | Từ chối trước khi tạo bút toán; ghi nhật ký kết quả từ chối, không lộ dữ liệu ngoài quyền |

Nhánh mất phản hồi cho thấy cần tra cứu **kết quả đã cam kết** chứ không đoán từ trạng thái trình duyệt. Biên nhận xử lý thành công không đóng hồ sơ lệch, không xác nhận vật phẩm và không tạo quyền thanh toán.

## 8. Nhánh ngoại lệ và tính toàn vẹn khi hệ thống có sự cố

### 8.1. Người dùng gửi lại yêu cầu sau khi mất kết nối

Giả sử yêu cầu dùng khóa `POSTKEY-SIM-024-01` đã được ghi thành công nhưng trình duyệt không nhận phản hồi. Khi gửi lại cùng khóa và cùng nội dung, hệ thống trả về `POST-SIM-024`, không tạo thêm ba dòng sổ.

Nếu cùng khóa nhưng khác phiên bản bản ghi nhận hoặc khác số đếm, trả lỗi xung đột và yêu cầu tra cứu kết quả cũ. Không im lặng coi nội dung mới là một yêu cầu mới hợp lệ.

Hai khóa khác nhau cũng không cho phép ghi hai lần cùng phạm vi quyết định. Ngoài khóa chống lặp của yêu cầu, cần kiểm soát việc sử dụng phạm vi đã duyệt. Đây là hai lớp bảo vệ khác nhau.

### 8.2. Hai phiên cùng ghi một bộ dữ liệu

Hai người có thể cùng mở màn hình khi trạng thái còn `AUTHORIZED`. Việc đã xem thấy nút ghi sổ không giữ chỗ cho một phiên. Tại thời điểm chấp nhận yêu cầu, hệ thống phải kiểm tra lại phiên bản và phạm vi chưa được ghi sổ, rồi lưu kết quả trong một đơn vị nhất quán.

Trong tình huống này, thiết kế chọn tính nguyên vẹn cho cả ba dòng của một phiên: hoặc lưu đủ ba dòng cùng trạng thái `POSTED`, hoặc chưa có dòng nào ảnh hưởng số dư. Nếu hệ thống khác cho phép ghi từng phần, phải có phạm vi và trạng thái thành công riêng cho mỗi phần, không được áp dụng kết luận “đã ghi toàn phiếu”.

### 8.3. Phiên bản nguồn đổi trước khi ghi sổ

Bản ghi nhận được thay từ v1 sang v2 sau khi quyết định đã tham chiếu v1. Yêu cầu ghi sổ dùng v2 phải bị chặn vì phạm vi quyết định không khớp. Không sửa thầm quyết định, không dựa vào việc tổng số vẫn bằng nhau để bỏ qua thay đổi dòng hoặc lô.

Nếu v1 đã được ghi sổ, phiên bản v2 không ghi đè các bút toán của v1. Nó trở thành đầu vào của hồ sơ xem xét điều chỉnh riêng.

### 8.4. Phát hiện sai liên kết lô sau khi ghi sổ

Giả sử hồ sơ lịch sử có một liên kết bị ghi nhầm và đã có quyết định điều chỉnh được duyệt để sửa liên kết. Không sửa trực tiếp `lotId` trên sự kiện cũ. Hồ sơ điều chỉnh cần chỉ rõ sự kiện gốc, dữ liệu trước và sau, quyết định cho phép sửa và quan hệ giữa các sự kiện mới.

Nếu quyết định điều chỉnh quy định đảo một dòng rồi ghi dòng thay thế có cùng số đếm, tổng theo SKU không đổi nhưng số theo lô thay đổi. Báo cáo phải thể hiện cả hai chiều, không chỉ kết luận “tổng không đổi nên không có thay đổi”. Bài không tự tạo hay suy luận quyết định điều chỉnh này.

### 8.5. Quyết định chưa bao phủ phần còn lại

Đối với 2 đơn vị chưa ghi của RL-02, hồ sơ giữ trạng thái mở. Không tự chuyển chúng vào một lô khác, tự cấp phát, tự tạo hoàn trả hoặc tự tạo thanh toán để “đóng phiếu”. Một quyết định hành chính mới, nếu có, là đầu vào của nghiệp vụ riêng với phạm vi rõ ràng.

## 9. Phân quyền và ranh giới tài chính

| Vai trò giả lập | Được làm trong mô hình | Không được tự làm |
|---|---|---|
| Người nhập dữ liệu | Tạo bản nháp, gắn chứng từ nguồn, lập liên kết và hồ sơ sai lệch | Phê duyệt chính bản nháp rồi tự ghi sổ |
| Người duyệt hành chính | Ghi nhận quyết định đã được cấp thẩm quyền tương ứng cho phạm vi cụ thể | Sửa ngầm chứng từ, bản ghi lịch sử hoặc sự kiện đã ghi |
| Người ghi sổ | Thực hiện phiên trên phạm vi được duyệt còn hiệu lực | Tăng số đếm vượt quyết định hoặc bỏ qua phiên bản |
| Người đối chiếu tài chính | Xem dữ liệu cần thiết để đối chiếu với hồ sơ tài chính được phân quyền | Mặc định số nhập kho bằng số phải thanh toán |
| Kiểm tra nội bộ | Xem lịch sử phiên bản, quyết định, sổ và nhật ký trong phạm vi được giao | Thay đổi bút toán để làm báo cáo khớp |
| Quản trị kỹ thuật | Quản lý tài khoản, cấu hình kỹ thuật theo quyền được cấp | Tự có quyền duyệt nghiệp vụ chỉ vì là quản trị viên |

Quyền cần gắn với hành động và phạm vi dữ liệu, không chỉ tên vai trò. Người xem tổng số theo SKU có thể không cần xem toàn bộ nội dung chứng từ. Các lượt xem hoặc tải hồ sơ nhạy cảm cũng cần được kiểm soát và lưu vết theo chính sách của hệ thống.

Ở ranh giới tài chính, ba phát biểu sau phải tách riêng:

- **Sổ kho:** đã ghi tăng bao nhiêu đơn vị trừu tượng và vào dòng, lô nào.
- **Hồ sơ tài chính:** có căn cứ nào được duyệt cho nghĩa vụ tài chính nào ở phân hệ riêng.
- **Viện phí và quyền lợi:** bên nào chịu khoản phí của dịch vụ nào, dựa trên hồ sơ dịch vụ và quyền lợi tương ứng.

Tình huống RC-SIM-024 chỉ cung cấp dữ liệu cho phát biểu thứ nhất. Hai phát biểu còn lại chưa có dữ kiện. Vì vậy, kết luận đúng là “chưa xác định trong bài”, không phải số tiền 0, không phải toàn bộ thuộc người bệnh và cũng không phải toàn bộ thuộc bên bảo hiểm.

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả dữ liệu | Cách khắc phục trong đặc tả |
|---|---|---|
| Lấy số chứng từ làm số tự động ghi sổ | Che mất số nhận lịch sử khác nguồn | Tách D, O, A và P, lưu quyết định được duyệt |
| Lấy số lịch sử làm số tự động ghi sổ | Phần chưa được cho phép vẫn làm tăng số dư | Chỉ ghi trong phạm vi quyết định hiệu lực |
| Xóa số lệch khi phiên ghi sổ hoàn tất | Mất khả năng theo dõi việc chưa giải quyết | Tách trạng thái phiên ghi sổ và trạng thái ngoại lệ |
| Gộp lô chỉ vì cùng nhãn | Mất định danh và gán nhầm biến động | Dùng định danh lô ổn định cùng liên kết nguồn |
| Chỉ so tổng chứng từ | Bù trừ mất chênh lệch giữa các dòng | Đối chiếu từng dòng, SKU và lô trước tổng hợp |
| Chống lặp chỉ ở giao diện | Gửi lại hoặc mở hai cửa sổ gây ghi đôi | Chống lặp yêu cầu và chống sử dụng lại phạm vi quyết định |
| Sửa trực tiếp bút toán cũ | Báo cáo lịch sử đổi nhưng không giải thích được | Giữ sự kiện cũ, dùng hồ sơ điều chỉnh liên kết |
| Suy công nợ hoặc viện phí từ số kho | Gán nghĩa vụ tài chính không có căn cứ | Tách hồ sơ và thẩm quyền của các phân hệ |

## 11. Bài thực hành

Mỗi bài dùng một bộ dữ liệu giả lập độc lập, cùng đơn vị số đếm trừu tượng 1:1; không cộng dồn giữa các bài. Mọi quyết định được nêu đều là đầu vào hành chính đã duyệt, không phải kết luận về vật phẩm.

### Bài 1. Đối chiếu bốn lớp số liệu

Một bộ dữ liệu giả lập khác, độc lập với RC-SIM-024, có chứng từ `DOC-SIM-EX/v1`, bản ghi nhận `RC-SIM-EX/v1` và quyết định `DEC-SIM-EX/v1` đã được duyệt. Số dư ban đầu của SKU-X là 4 và SKU-Y là 6. Không có lần ghi sổ hoặc điều chỉnh trước đó của bộ dữ liệu này.

| Dòng | SKU | Lô | D | O | A |
|---|---|---|---:|---:|---:|
| EX-01 | SKU-X | LOT-SIM-X1 | 12 | 11 | 10 |
| EX-02 | SKU-Y | LOT-SIM-Y1 | 8 | 9 | 9 |

1. Ghi đủ phạm vi được duyệt thì từng dòng có P, U, O − D và P − D bằng bao nhiêu?
2. Tổng tăng số dư và tổng số dư sau phiên bằng bao nhiêu? Có thể dùng tổng O = tổng D để kết luận không có ngoại lệ không?
3. Trình duyệt gửi lại cùng khóa và cùng nội dung sau khi phiên đã thành công. Kết quả nghiệp vụ phải là gì?
4. Một người đổi EX-01 sang phiên bản bản ghi nhận mới nhưng vẫn dùng quyết định tham chiếu phiên bản cũ. Hệ thống cần phản hồi thế nào?
5. Có thể xác định số tiền người bệnh hoặc bảo hiểm chịu từ đề bài không?

### Bài 2. Gửi lặp và dùng lại phạm vi

`RC-SIM-E2/v1` có một dòng SKU-Z, LOT-SIM-Z1: D = O = A = 6; số dư ban đầu bằng 0. `DEC-SIM-E2/v1` duyệt đúng dòng đó, chưa dùng lần nào. Người gửi có quyền và mọi liên kết đều hợp lệ. Các yêu cầu dưới đây đến theo thứ tự, không có điều chỉnh giữa chừng:

| Lần gửi | Khóa | Nội dung |
|---|---|---|
| 1 | K-E2-A | Ghi đủ 6 theo v1; máy chủ lưu thành công `POST-SIM-E2`, phản hồi bị mất |
| 2 | K-E2-A | Giống hệt lần 1 |
| 3 | K-E2-A | Đổi số yêu cầu thành 5, giữ nguyên các tham chiếu |
| 4 | K-E2-B | Giống lần 1, chỉ khác khóa |

Lập bảng kết quả bốn lần gửi, số bút toán mới mỗi lần và số dư cuối. Nêu vì sao chặn lần 3 và lần 4 dựa trên hai điều kiện khác nhau.

### Bài 3. Sửa liên kết lô nhưng không sửa lịch sử

Sổ giả lập SKU-Q đang có LOT-SIM-OLD = 9 và LOT-SIM-NEW = 4. Trong số 9 của lô OLD, có dòng `ENTRY-SIM-Q0` tăng 7 từ `RC-SIM-E3/v1`; hai đơn vị còn lại có nguồn độc lập. Quyết định điều chỉnh `COR-SIM-E3/v1` được duyệt sẵn, yêu cầu đảo đúng 7 của `ENTRY-SIM-Q0` tại OLD rồi ghi thay thế +7 tại NEW. Không đổi SKU, đơn vị hoặc nghĩa vụ tài chính.

Đầu ra: bảng hai sự kiện điều chỉnh với liên kết cần giữ, số dư từng lô và tổng trước/sau, cùng một điều kiện ngăn sử dụng lại quyết định này. Giải thích vì sao không sửa trực tiếp lô trên `ENTRY-SIM-Q0` dù tổng SKU không đổi.

### Bài 4. Thiết kế bằng chứng và phân quyền

`DOC-SIM-E4/v1`, `RC-SIM-E4/v1` và `DEC-SIM-E4/v1` đã liên kết đúng một dòng SKU-T, LOT-SIM-T1: D = 10, O = 8, A = 8; số dư ban đầu bằng 0, chưa ghi sổ. Vai trò Nhập dữ liệu chỉ sửa nháp; vai trò Ghi sổ được ghi đúng phạm vi quyết định còn hiệu lực; vai trò Kiểm tra nội bộ chỉ được xem sổ và nhật ký của bộ E4. Chỉ định danh vai trò giả lập được dùng, không có dữ liệu người bệnh hay dữ kiện tài chính.

Theo thứ tự, Nhập dữ liệu gửi yêu cầu ghi 8, sau đó Ghi sổ gửi yêu cầu hợp lệ bằng khóa mới và máy chủ xác nhận thành công. Thiết kế: (a) kết quả và nhật ký cho hai yêu cầu; (b) biên nhận cho yêu cầu thành công; (c) chuỗi nguồn gốc từ bút toán đến chứng từ/quyết định; (d) phản hồi khi Kiểm tra nội bộ thử sửa bút toán và kết luận tài chính được phép nêu. Mỗi phần phải thể hiện dữ liệu hoặc điều kiện có thể kiểm chứng, không chỉ ghi “có audit”.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.**

- EX-01: P = 10, U = 1, O − D = −1, P − D = −2.
- EX-02: P = 9, U = 0, O − D = +1, P − D = +1. Việc A lớn hơn D là dữ kiện quyết định đã duyệt được đề bài cung cấp; không phải quy tắc hệ thống tự cho phép.
- Tổng D = 20, tổng O = 20, tổng P = 19. Hai chênh lệch lịch sử −1 và +1 không được bù trừ để xóa ngoại lệ từng dòng.
- Số dư SKU-X sau phiên: 4 + 10 = 14. Số dư SKU-Y: 6 + 9 = 15. Tổng số dư là 29, bằng số dư đầu 10 cộng số tăng 19.
- Gửi lại cùng khóa và nội dung trả về kết quả đã có, không tăng thêm 19.
- Phiên bản mới không khớp phạm vi quyết định thì chặn yêu cầu và nêu phiên bản xung đột; không tự đổi quyết định.
- Chưa xác định trách nhiệm tài chính. Đề bài không có căn cứ dịch vụ, khoản phí hoặc quyền lợi.

**Bài 2.**

| Lần gửi | Kết quả | Bút toán mới | Số dư sau lần gửi |
|---|---|---:|---:|
| 1 | Đã ghi `POST-SIM-E2`; mất phản hồi không hủy kết quả | 1 | 6 |
| 2 | Trả lại kết quả `POST-SIM-E2` | 0 | 6 |
| 3 | Xung đột cùng khóa nhưng khác nội dung | 0 | 6 |
| 4 | Phạm vi quyết định đã được sử dụng | 0 | 6 |

Lần 3 vi phạm tính đồng nhất của yêu cầu, dù số 5 không lớn hơn 6. Lần 4 không xung đột khóa, nhưng không còn phạm vi được duyệt chưa dùng. Chỉ kiểm tra khóa sẽ bỏ sót lần 4.

**Bài 3.**

| Sự kiện mới | Lô / biến động | Liên kết bắt buộc của tình huống |
|---|---|---|
| `ENTRY-SIM-Q1` | OLD / −7 | Đảo `ENTRY-SIM-Q0`, cùng SKU-Q, tham chiếu `COR-SIM-E3/v1` |
| `ENTRY-SIM-Q2` | NEW / +7 | Thay thế Q0, liên kết Q1 và cùng quyết định điều chỉnh |

Hai sự kiện được ghi nhất quán, đúng phạm vi đã duyệt. OLD còn `9 − 7 = 2`, NEW thành `4 + 7 = 11`; tổng trước và sau đều là 13. Giữ nguyên Q0 để tái hiện báo cáo trước điều chỉnh và giải thích hai biến động theo lô. Phạm vi sửa Q0 của `COR-SIM-E3/v1` phải được đánh dấu đã dùng cùng lúc ghi hai sự kiện, để khóa mới cũng không đảo thêm lần nữa. Không suy ra quyết định nhập ban đầu có thể được dùng lại.

**Bài 4.**

- (a) Yêu cầu của Nhập dữ liệu bị từ chối, không tạo bút toán và không tiêu thụ phạm vi duyệt. Nhật ký ghi vai trò, hành động ghi sổ, `RC-SIM-E4/v1`, thời điểm và kết quả từ chối. Yêu cầu của Ghi sổ tạo một dòng +8 và nhật ký thành công với cùng các nhóm trường, liên kết phiên mới.
- (b) Biên nhận nội bộ chứa khóa mới, mã phiên, `RC-SIM-E4/v1`, `DEC-SIM-E4/v1`, mã dòng sổ, `POSTED`, số tăng 8 và số dư 8. D − O = 2 vẫn là chênh lệch với chứng từ, dù U = 0; biên nhận không tuyên bố “hết ngoại lệ”.
- (c) Dòng sổ +8 → dòng nhận của `RC-SIM-E4/v1` và LOT-SIM-T1 → dòng nguồn của `DOC-SIM-E4/v1` (D = 10); đồng thời → `DEC-SIM-E4/v1` (A = 8), vai trò thực hiện và thời điểm. Chuỗi này giải thích vì sao không ghi 10, khác với nhật ký về ai đã truy cập.
- (d) Kiểm tra nội bộ được xem bằng chứng trong phạm vi E4 nhưng yêu cầu sửa bị từ chối và lưu nhật ký, sổ vẫn +8. Trách nhiệm thanh toán chưa xác định vì thiếu căn cứ dịch vụ, mức phí và quyền lợi, không gán 0 đồng hoặc gán toàn bộ cho bất kỳ bên nào.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao số chứng từ, số nhận lịch sử và số đã ghi sổ có thể khác nhau mà không được sửa cho bằng nhau?
2. Phần nào của RL-02 còn mở sau khi phiên ghi sổ hoàn tất?
3. Vì sao cùng mã lô hiển thị chưa đủ để xác định hai dòng là cùng đối tượng?
4. Khóa chống gửi lặp khác gì kiểm soát phạm vi quyết định đã được sử dụng?
5. Vì sao việc điều chỉnh liên kết lô có thể không đổi tổng SKU nhưng vẫn cần lưu lịch sử?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Chúng phản ánh ba lớp dữ liệu có nguồn và ý nghĩa khác nhau. Chênh lệch phải có giải thích và liên kết, không bị xóa bằng ghi đè.
2. Hai đơn vị trên bản ghi lịch sử chưa ghi sổ; đồng thời phải giữ góc nhìn sai lệch +2 với chứng từ. Đây là cùng một phạm vi số đếm, không cộng thành 4.
3. Nhãn có thể trùng. Định danh nội bộ, phạm vi bộ nhập và liên kết nguồn mới giúp phân biệt chính xác.
4. Khóa chống gửi lặp nhận biết cùng yêu cầu được gửi lại. Kiểm soát phạm vi đã dùng còn ngăn một yêu cầu khác khóa ghi lại cùng phần được duyệt.
5. Số được phân bổ giữa các lô đã đổi. Chỉ xem tổng SKU sẽ không giải thích được báo cáo theo lô trước và sau điều chỉnh.

</details>

## 13. Checklist nghiệm thu

- [ ] Chứng từ, bản ghi nhận, quyết định và bút toán có định danh riêng.
- [ ] Quan hệ từ bút toán tới dòng nguồn, dòng nhận, lô và phiên bản truy nguyên được.
- [ ] Không tự suy ra quyết định chấp thuận từ chênh lệch hoặc số tổng.
- [ ] Các phép tính D, O, A, P và U có phạm vi rõ ràng và không bù trừ sai giữa các dòng.
- [ ] Trạng thái ghi sổ thành công không làm đóng ngầm hồ sơ ngoại lệ.
- [ ] Đã mô tả gửi lặp, gửi đồng thời, thay phiên bản và sửa sai sau ghi sổ.
- [ ] Đã tách quyền nhập dữ liệu, phê duyệt, ghi sổ, xem và điều chỉnh.
- [ ] Không suy khoản phải trả, viện phí hoặc quyền lợi bảo hiểm từ số đếm kho.
- [ ] Tất cả tình huống chỉ dùng hồ sơ lịch sử giả lập, SKU trừu tượng và quyết định được duyệt có sẵn.
- [ ] Biên nhận ghi sổ chỉ trỏ kết quả đã xác nhận; gửi lại không tạo thêm sự kiện và không bị hiểu là biên lai tiền hoặc chứng từ giao nhận vật lý.

Kết quả mong muốn của bài là một luồng dữ liệu giải thích được: **nguồn nói gì, lịch sử ghi nhận gì, quyết định cho phép gì, sổ đã phản ánh gì và phần nào còn chưa được giải quyết**. Tính đầy đủ của dấu vết quan trọng hơn việc làm cho mọi cột có cùng một số.

## 14. Tài liệu tham khảo

1. [HL7 FHIR R4 — Provenance, v4.0.1](https://hl7.org/fhir/R4/provenance.html): tra cứu quan hệ giữa dữ liệu đích, thực thể nguồn, tác nhân và thời điểm để thiết kế chuỗi truy nguyên chứng từ–bản ghi nhận–bút toán.
2. [HL7 FHIR R4 — AuditEvent, v4.0.1](https://hl7.org/fhir/R4/auditevent.html): tra cứu tác nhân, hành động, đối tượng và kết quả sự kiện; dùng để phân biệt nhật ký truy cập/thay đổi với bằng chứng nguồn gốc và quyết định duyệt.
3. [HL7 FHIR R4 — Bundle, Transaction/Batch Response, v4.0.1](https://hl7.org/fhir/R4/bundle.html): tra cứu phản hồi cho từng phần tử và các trường `response.status`, `location`, `etag`, `outcome`; tham khảo cho biên nhận xử lý dữ liệu, không phải chứng từ nhận hàng hay thanh toán.
4. [HL7 FHIR R5 — InventoryReport, v5.0.0](https://hl7.org/fhir/R5/inventoryreport.html): tra cứu báo cáo số hiện có và báo cáo chênh lệch để tránh cộng trùng bản chụp lịch sử vào sổ. Tài nguyên Trial Use của R5 này không tồn tại trong R4; chỉ tham khảo về ngữ nghĩa báo cáo dữ liệu.

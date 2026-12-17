# Ghi nhận lô, số lượng và đơn vị tính khi nhận lại

> **Trọng tâm bài học:** Đặc tả một dòng chứng từ nhận lại mô phỏng sao cho truy được đúng phân bổ nguồn, metadata lô lịch sử, lượng nhập và lượng chuẩn đã quy đổi. **Nguyên tắc cốt lõi:** Giữ nguyên căn cứ phiên bản đã dùng, kiểm soát hạn mức ở từng nguồn và dùng sự kiện điều chỉnh có lưu vết thay vì sửa đè chứng từ đã xác nhận.

## Mục tiêu học tập

- Phân biệt khóa lô, nhãn lô và phiên bản metadata để phát hiện ghép nhầm nguồn dù tên hiển thị giống nhau.
- Tính lượng chuẩn và lượng còn được ghi nhận từ lượng nhập, ánh xạ lịch sử, lượng đã xác nhận và phần đang giữ của yêu cầu khác.
- Đặc tả chuyển trạng thái nhất quán, kiểm tra xung đột số dư và chống ghi nhận trùng khi gửi lại yêu cầu.
- Thiết kế chuỗi hiệu chỉnh truy được chứng từ ban đầu, lý do, người xác nhận và số dư sau điều chỉnh.
- Viết tiêu chí nghiệm thu tách quyền ghi lượng, quyền đọc lịch sử và đối chiếu phần viện phí từng bên chịu.

## Phạm vi: ghi nhận dữ liệu có thể đối chiếu

Trong chương Hoàn trả thuốc của BUSINESS_DOMAIN_HEALTHCARE, bài này phân tích cách một hệ thống nghiệp vụ ghi nhận **dòng chứng từ nhận lại mô phỏng** theo lô lịch sử, số lượng và đơn vị tính. Mục đích là giải thích được dòng ghi nhận đã dựa trên giao dịch nào, dùng cách quy đổi nào và còn bao nhiêu số lượng nguồn chưa được ghi nhận nhận lại.

Toàn bộ mã hàng, mã lô, đơn vị và số liệu dưới đây đều giả lập. `ITEM-SIM`, `LOT-SIM`, `U-BASE` và `U-C6` chỉ là ký hiệu dữ liệu học tập, không biểu diễn thuốc thật, liều dùng hay quy cách sử dụng. Các trạng thái trong bài là trạng thái của **bản ghi phần mềm**. “Xác nhận nhận lại” chỉ có nghĩa xác nhận một nghiệp vụ dữ liệu trong mô hình này.

Bài không xác định có được nhận lại hàng thật hay không; không hướng dẫn tiếp nhận vật lý, kiểm tra chất lượng, tái sử dụng, xử lý hay tiêu hủy. Trạng thái hợp lệ của dữ liệu không tạo ra kết luận chuyên môn hoặc quyết định xử lý vật phẩm. Không dùng mô hình này thay cho quy trình chuyên môn hay quy định thực tế của cơ sở.

Ba câu hỏi cần trả lời cho từng dòng chứng từ:

1. **Đúng nguồn:** dòng này liên kết tới dòng giao dịch cấp phát mô phỏng nào và định danh lô nào ở thời điểm đó?
2. **Đúng lượng:** người nhập khai bao nhiêu, theo đơn vị nào và tương đương bao nhiêu đơn vị chuẩn dữ liệu?
3. **Đúng lịch sử:** khi danh mục, hồ sơ người bệnh hoặc chứng từ được hiệu chỉnh, có còn tái hiện được căn cứ đã dùng không?

Kiến thức BA cơ bản được học ở BUSINESS_ANALYSIS. Ở đây chỉ đặc tả những điểm dễ sai trong liên kết và đối chiếu nghiệp vụ y tế.

## Phân biệt các đối tượng trước khi ghi số lượng

Một yêu cầu nhận lại không nên được gắn vào người bệnh rồi tự chọn giao dịch gần nhất. Cùng một hồ sơ có thể có nhiều lịch hẹn, nhiều lượt khám và nhiều dòng chỉ định.

| Đối tượng | Vai trò khi đối chiếu dòng nhận lại mô phỏng |
|---|---|
| Hồ sơ người bệnh | Xác định hồ sơ liên quan; giữ mã hồ sơ tại giao dịch nguồn và liên kết tới hồ sơ hợp nhất hiện hành nếu có |
| Lịch hẹn | Cung cấp ngữ cảnh lịch; thay đổi hoặc trùng lịch không làm phát sinh số lượng được nhận lại |
| Lượt khám | Xác định ngữ cảnh vận hành cụ thể của chứng từ nguồn |
| Chỉ định | Cho biết yêu cầu dịch vụ liên quan; không thay thế bằng chứng giao dịch đã ghi nhận cấp phát |
| Giao dịch cấp phát mô phỏng | Căn cứ trực tiếp để xác định dòng hàng, lô, đơn vị và giới hạn số lượng |
| Kết quả | Đối tượng riêng có phiên bản nếu được điều chỉnh; thay đổi kết quả không tự sửa dòng nhận lại |
| Dòng viện phí và phân bổ trách nhiệm | Căn cứ cho quy trình tài chính riêng; người nhập yêu cầu không mặc nhiên là người được hoàn tiền |

**Đơn vị đối chiếu tối thiểu là dòng giao dịch nguồn có phân bổ lô.** Nếu một dòng nguồn có hai phân bổ lô, phải tạo các dòng nhận lại riêng theo từng phân bổ. Không trừ chung vào tổng người bệnh hoặc tổng lượt khám rồi chọn lô sau.

Ví dụ: `SRC-101/L1` liên quan tới `ENC-SIM-01`, `ORD-SIM-01` và `ITEM-SIM-01`. Lô của nó là `BATCH-SIM-A`. Một giao dịch khác cùng mã hàng nhưng ở lượt khám khác không trở thành nguồn thay thế chỉ vì thuận tiện tìm kiếm.

Nếu sau đó hai hồ sơ giả lập được hợp nhất theo luồng đã được phê duyệt, hệ thống có thể hiển thị mã hồ sơ chuẩn hiện hành. Tuy nhiên, mã hồ sơ gốc và đường liên kết của `SRC-101/L1` phải còn trong lịch sử. Việc hợp nhất không tạo thêm hạn mức số lượng và không gộp hai dòng nguồn thành một.

## Định danh lô và lưu ảnh chụp dữ liệu lịch sử

### Mã hiển thị không đủ để xác định lô

Chuỗi `LOT-SIM-A` là nhãn hiển thị. Trong mô hình giả lập, khóa lô được phân biệt bằng:

```text
organization_id + item_id + batch_id
```

`batch_id` là định danh nội bộ ổn định của lô trong phạm vi tổ chức và mã hàng. Hai tổ chức có thể cùng dùng nhãn `LOT-SIM-A`; hai mã hàng cũng có thể có nhãn lô giống nhau. Không tìm thấy lô theo khóa đầy đủ thì chuyển sang đối chiếu dữ liệu, không tự ghép theo nhãn gần giống.

Một dòng nhận lại cần giữ cả khóa ổn định lẫn thông tin đã hiển thị ở nguồn:

| Nhóm | Trường minh họa | Ý nghĩa |
|---|---|---|
| Nguồn | `source_transaction_id`, `source_line_id`, `source_allocation_id` | Xác định đúng phần phân bổ số lượng nguồn |
| Hàng và lô | `organization_id`, `item_id`, `batch_id` | Đối chiếu danh tính, không chỉ so sánh tên |
| Ảnh chụp lịch sử | `source_lot_label`, `source_batch_metadata_version` | Tái hiện nhãn và phiên bản metadata đã dùng |
| Liên kết hồ sơ | `patient_record_id_at_source`, `encounter_id`, `order_line_id` | Truy xuất ngữ cảnh gốc, không suy ra từ lịch gần nhất |
| Dòng nhận lại | `return_request_id`, `return_line_id`, `line_revision` | Phân biệt dòng, yêu cầu và các lần sửa |

Ảnh chụp lịch sử là dữ liệu được lưu cùng chứng từ để đọc lại sau này. Nó không phải việc lấy dữ liệu danh mục hiện tại rồi gắn nhãn “lịch sử”.

### Danh mục ngừng dùng không có nghĩa lịch sử biến mất

Giả sử danh mục hiện hành đã ẩn `BATCH-SIM-A` khỏi lựa chọn giao dịch mới. Màn hình đối chiếu giao dịch `SRC-101/L1` vẫn phải đọc được metadata lịch sử của lô đó. Không tự chọn `BATCH-SIM-B` đang hoạt động để thay thế.

Trong bài này, quyền đọc phiên bản lịch sử và quyền chọn cho nghiệp vụ mới là hai quyền khác nhau. Người dùng có thể được xem dòng cũ nhưng không được dùng nó làm nguồn cho yêu cầu mới nếu trạng thái nguồn chưa được đối chiếu. Khi cần xác minh, yêu cầu dừng ở `NEEDS_RECONCILIATION`, không được coi trạng thái danh mục là bằng chứng đã hoàn tất đối chiếu.

### Sửa metadata phải thêm phiên bản

Nếu nhãn lô tại nguồn được phát hiện ghi sai, cần có bản hiệu chỉnh chỉ rõ:

- Phiên bản bị thay thế và trường đã đổi.
- Giá trị trước, sau và lý do hiệu chỉnh dữ liệu.
- Người lập, người xác nhận theo phân quyền giả lập và thời điểm ghi nhận.
- Những dòng nhận lại có thể bị ảnh hưởng.

Không sửa đè ảnh chụp trên chứng từ đã xác nhận. Khi đọc lịch sử, phải phân biệt được “chứng từ đã dùng dữ liệu nào” với “giá trị đã được hiệu chỉnh sau đó là gì”. Hiệu chỉnh nhãn không mặc nhiên thay đổi số lượng; hiệu chỉnh tỷ lệ quy đổi có thể ảnh hưởng lượng và cần luồng điều chỉnh riêng.

Để tham chiếu mô hình dữ liệu, [FHIR R5 InventoryItem](https://hl7.org/fhir/R5/inventoryitem-definitions.html) mô tả trường số lô của một bản thể; [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) mô tả nguồn gốc tạo hoặc sửa phiên bản dữ liệu. Khóa ghép, ảnh chụp lịch sử và luồng phê duyệt ở đây là thiết kế mô phỏng của bài, không phải quy trình nhận lại do các tài liệu này quy định.

## Lưu cả số lượng nhập và số lượng chuẩn dữ liệu

### Bộ đơn vị giả lập của bài

Mô hình học tập quy định:

| Mã | Ý nghĩa thuần dữ liệu | Quy tắc trong ví dụ |
|---|---|---|
| `U-BASE` | Một đơn vị chuẩn đếm dữ liệu | Tỷ lệ `1/1` |
| `U-C6` | Một cụm logic giả lập | Phiên bản `MAP-V1`: `6/1` đơn vị `U-BASE` |

Các mã này không phải mã đơn vị lâm sàng hay tiêu chuẩn thực tế. Tên `U-C6` cũng không phải căn cứ tính toán: phải đọc tỷ lệ từ phiên bản ánh xạ được cho phép đối với dòng nguồn.

Một dòng ghi nhận cần giữ đồng thời:

```text
entered_quantity
entered_unit_code
base_quantity
base_unit_code
conversion_numerator
conversion_denominator
conversion_version
conversion_source_reference
```

Công thức:

```text
base_quantity = entered_quantity × conversion_numerator / conversion_denominator
```

Ví dụ, `2 U-C6` theo `MAP-V1` là `12 U-BASE`. Nếu chỉ lưu số `2`, người xem sau này không biết đó là 2 đơn vị chuẩn hay 2 cụm logic. Nếu chỉ lưu số `12`, người đối chiếu không biết người nhập đã khai gì và phép chuyển đổi nào tạo ra kết quả.

### Dùng phiên bản nào?

Giả định `SRC-101/L1` được ghi với `MAP-V1`, tỷ lệ `6/1`. Sau này danh mục có `MAP-V2`, tỷ lệ `8/1` cho một cấu hình khác. Mô hình bài học yêu cầu `SRC-101/L1` tiếp tục được đối chiếu theo ảnh chụp và ánh xạ lịch sử `MAP-V1`.

Không dùng `MAP-V2` chỉ vì đó là phiên bản mới nhất. Cũng không cho người nhập tự thay `6` thành `8` để vượt qua kiểm tra. Trường hợp cần thay đổi căn cứ lịch sử phải tạo yêu cầu hiệu chỉnh dữ liệu có phê duyệt và phân tích các dòng liên quan trước khi ghi nhận điều chỉnh.

Nếu đơn vị được khai chưa có ánh xạ lịch sử gắn với đúng mã hàng và dòng nguồn, trạng thái là chờ đối chiếu. Hệ thống không đoán tỷ lệ từ tên đơn vị, lô tương tự hay giao dịch khác.

### Độ chính xác và số lẻ

Để bài toán đếm rõ ràng, dữ liệu giả lập ở đây chỉ chấp nhận:

- Số lượng nhập là số nguyên dương theo `U-BASE` hoặc `U-C6`.
- Kết quả quy đổi là số nguyên dương theo `U-BASE`.
- Tỷ lệ có tử và mẫu là số nguyên dương, được xác định trước trong phiên bản ánh xạ.

Không làm tròn để biến một dòng không hợp lệ thành hợp lệ. `0`, số âm, giá trị rỗng hoặc chuỗi không phải số phải bị từ chối theo quy tắc dữ liệu của bài. Dòng điều chỉnh có chiều tăng, giảm riêng; không nhập số âm vào một dòng nhận lại thông thường.

Đây là giả định của bài tập, không phải quy định đơn vị cho hoạt động thật. Nếu một hệ thống khác cho phép số thập phân, đặc tả của hệ thống đó phải nêu rõ độ chính xác và cách biểu diễn; không được mặc nhiên kế thừa giả định số nguyên này.

Khi đối chiếu cách biểu diễn giá trị và đơn vị, có thể tra [FHIR R4 Quantity](https://hl7.org/fhir/R4/datatypes.html). Bộ trường JSON và các mã `U-BASE`, `U-C6` trong bài là mô hình riêng, không phải một tài nguyên FHIR hay mã đơn vị chuẩn được công bố.

## Giới hạn số lượng phải tính ở đúng dòng nguồn

Định nghĩa theo từng `source_allocation_id`, cùng mã hàng, lô và `U-BASE`:

- `Q_source`: số lượng nguồn đã được xác nhận trong mô hình.
- `Q_return_net`: tổng nhận lại đã xác nhận còn hiệu lực, sau các sự kiện điều chỉnh hợp lệ.
- `Q_reserved_other`: tổng lượng đã giữ hạn mức cho các yêu cầu sẵn sàng khác.
- `Q_new`: lượng chuẩn của dòng đang xin ghi nhận.

Khi tạo giữ hạn mức mới:

```text
Q_available = Q_source - Q_return_net - Q_reserved_other
0 < Q_new <= Q_available
```

Khi một yêu cầu đã có phần giữ của chính nó, không trừ phần đó thêm lần nữa khi xác nhận. Chuyển lượng từ “đang giữ” sang “đã xác nhận” phải diễn ra như một thay đổi nhất quán.

Các ràng buộc của ví dụ:

```text
Q_return_net >= 0
Q_reserved_total >= 0
Q_return_net + Q_reserved_total <= Q_source
```

Các giới hạn này chỉ ngăn ghi trùng hoặc vượt số lượng trên chứng từ giả lập. Chúng không chứng minh đủ điều kiện nhận lại vật phẩm thật.

### Vì sao không chỉ kiểm tra ở màn hình?

Hai nhân viên có thể cùng mở số dư `6 U-BASE`. Nếu một người ghi `4`, người kia ghi `3` và cả hai chỉ dựa trên màn hình cũ thì tổng mới là `7`, vượt phần còn lại.

Hệ thống cần kiểm tra lại ở thời điểm giữ hạn mức và khi xác nhận bằng phiên bản số dư hiện hành. Nếu dữ liệu đã đổi, trả kết quả xung đột và số dư mới để đối chiếu lại. Không tự giảm số lượng người nhập xuống mức còn lại mà không tạo bản sửa và cho người có quyền xem lại.

Giữ hạn mức trong bài chỉ là cơ chế tránh ghi trùng số lượng chứng từ. Nó không phải thao tác giữ hàng, đặt chỗ kho hay điều phối vật phẩm.

Một điểm tham chiếu kỹ thuật cho kiểm tra phiên bản là mục Managing Resource Contention của [FHIR R4 RESTful API](https://hl7.org/fhir/R4/http.html), trình bày cách tránh ghi đè cập nhật bằng phiên bản. Hạn mức nhiều dòng, khóa chống ghi trùng và tính nhất quán toàn yêu cầu vẫn là các quy tắc riêng phải đặc tả và kiểm thử trong mô hình này.

## Trạng thái và các bước ghi nhận dữ liệu

```mermaid
flowchart TD
    A["Nháp dòng yêu cầu"] --> B{"Đủ liên kết nguồn và ánh xạ lịch sử?"}
    B -->|Không| C["Chờ đối chiếu dữ liệu"]
    C -->|Bổ sung có lưu vết| A
    B -->|Có| D{"Kiểm tra lượng và phiên bản số dư"}
    D -->|Xung đột hoặc vượt lượng| E["Trả lỗi cụ thể và số dư mới"]
    E --> A
    D -->|Đạt| F["Sẵn sàng và giữ hạn mức dữ liệu"]
    F --> G{"Người có quyền xác nhận"}
    G -->|Xác nhận nhất quán| H["Chứng từ dữ liệu đã xác nhận"]
    G -->|Hủy yêu cầu| I["Hủy và giải phóng hạn mức"]
    H --> J["Nếu sai: tạo yêu cầu điều chỉnh liên kết"]
```

Quy ước trạng thái nội bộ:

| Trạng thái | Có dùng hạn mức? | Được sửa trực tiếp? |
|---|---|---|
| `DRAFT` | Không | Có, lưu lịch sử bản sửa cần thiết |
| `NEEDS_RECONCILIATION` | Không | Chỉ bổ sung dữ liệu theo quyền; không tự xác nhận |
| `READY` | Có, ở phần đang giữ | Sửa lượng phải kiểm tra lại và cập nhật phần giữ nhất quán |
| `CONFIRMED` | Có, ở tổng đã xác nhận | Không sửa đè; dùng sự kiện điều chỉnh |
| `CANCELLED` | Không | Không mở lại âm thầm; lập yêu cầu mới nếu cần |

Trong mô hình này, việc chuyển `DRAFT` sang `READY` tạo phần giữ sau khi kiểm tra số dư. Chuyển `READY` sang `CONFIRMED` đồng thời giảm phần giữ và tăng tổng đã xác nhận cùng một lượng. Hủy `READY` phải giải phóng đúng phần giữ đó và không tạo dòng nhận lại đã xác nhận.

Nếu có giới hạn thời gian giữ hạn mức trong thiết kế thực tế, cần ghi rõ thời điểm hết hạn và cách chuyển trạng thái. Bài không giả định một thời lượng mặc định. Không để một yêu cầu đã hết phần giữ vẫn được xác nhận như thể hạn mức còn được bảo đảm.

## Sản phẩm mẫu: hai dòng nguồn, hai cách nhập

### Dữ kiện ban đầu

Mọi đối tượng dưới đây thuộc `ORG-SIM-01`, hồ sơ giả lập `PAT-SIM-01`, lượt khám `ENC-SIM-01`. Không có yêu cầu khác đang giữ hạn mức tại thời điểm bắt đầu.

| Thuộc tính | Dòng nguồn A | Dòng nguồn B |
|---|---|---|
| Định danh phân bổ nguồn | `SRC-101/L1/A1` | `SRC-101/L2/A1` |
| Mã hàng giả lập | `ITEM-SIM-01` | `ITEM-SIM-02` |
| Định danh lô | `BATCH-SIM-A` | `BATCH-SIM-B` |
| Nhãn lô lịch sử | `LOT-SIM-A` | `LOT-SIM-B` |
| Phiên bản metadata lô | `BATCH-A/V1` | `BATCH-B/V1` |
| Lượng nguồn | `4 U-C6` | `15 U-BASE` |
| Ánh xạ nguồn | `MAP-V1`, tỷ lệ `6/1` | `BASE-V1`, tỷ lệ `1/1` |
| Lượng nguồn chuẩn | `24 U-BASE` | `15 U-BASE` |
| Đã ghi nhận nhận lại còn hiệu lực | `6 U-BASE` | `3 U-BASE` |
| Còn có thể ghi nhận trước yêu cầu mới | `18 U-BASE` | `12 U-BASE` |

Yêu cầu `RET-SIM-01` khai:

- Dòng `R1`: `2 U-C6`, tham chiếu `SRC-101/L1/A1`, `BATCH-SIM-A`.
- Dòng `R2`: `5 U-BASE`, tham chiếu `SRC-101/L2/A1`, `BATCH-SIM-B`.

Không cộng `2 + 5 = 7` rồi lưu thành tổng số lượng không đơn vị. Hai giá trị nhập có đơn vị khác nhau. Sau quy đổi, tổng dùng để đối chiếu bộ số liệu giả lập là `17 U-BASE`; từng dòng và từng lô vẫn phải được giữ tách biệt.

### Đối chiếu và tính lượng

Dòng `R1`:

```text
Lượng khai:                  2 U-C6
Ánh xạ lịch sử:              MAP-V1, 6/1
Lượng chuẩn xin ghi nhận:    2 × 6 = 12 U-BASE
Số dư trước yêu cầu:         24 - 6 = 18 U-BASE
Kiểm tra:                   12 <= 18, đạt về dữ liệu số lượng
```

Dòng `R2`:

```text
Lượng khai:                  5 U-BASE
Ánh xạ lịch sử:              BASE-V1, 1/1
Lượng chuẩn xin ghi nhận:    5 × 1 = 5 U-BASE
Số dư trước yêu cầu:         15 - 3 = 12 U-BASE
Kiểm tra:                   5 <= 12, đạt về dữ liệu số lượng
```

Khi cả hai dòng sang `READY`, hệ thống giữ `12` trên nguồn A và `5` trên nguồn B. Trong ví dụ này, yêu cầu có chính sách **cả hai dòng cùng thành công hoặc cùng không đổi**; nếu một dòng gặp xung đột thì không để dòng kia bị ghi nhận ngầm. Thiết kế cho phép xác nhận từng dòng phải mô tả chính sách khác một cách rõ ràng.

### Kết quả sau xác nhận

| Chỉ số, cùng đơn vị `U-BASE` | Nguồn A | Nguồn B | Tổng đối chiếu giả lập |
|---|---:|---:|---:|
| Số lượng nguồn | 24 | 15 | 39 |
| Đã nhận lại trước yêu cầu | 6 | 3 | 9 |
| Nhận lại thêm ở `RET-SIM-01` | 12 | 5 | 17 |
| Nhận lại lũy kế còn hiệu lực | 18 | 8 | 26 |
| Chưa ghi nhận nhận lại | 6 | 7 | 13 |

Kiểm tra: `39 = 26 + 13`. Tổng ở đây chỉ dùng vì hai dòng dùng chung `U-BASE` giả lập cho bài tập; không diễn giải rằng các mã hàng có thể thay thế nhau. Hạn mức vẫn tách ở từng nguồn, không chuyển `7` còn lại của B sang A.

Sau xác nhận, phần đang giữ của chính yêu cầu bằng `0`. Nếu gửi lại đúng yêu cầu xác nhận do kết nối bị gián đoạn, kết quả vẫn phải là chứng từ `RET-SIM-01` đã có, không cộng thêm `17` lần nữa.

### Những nhánh ngoại lệ cần chứng minh

**Nhánh 1: dùng nhầm danh mục hiện hành.** Nếu đổi sang `MAP-V2`, dòng `R1` bị tính thành `2 × 8 = 16 U-BASE`. Số này vẫn nhỏ hơn số dư cũ `18`, nên chỉ kiểm tra không vượt lượng sẽ không phát hiện sai. Kiểm tra phiên bản ánh xạ là điều kiện độc lập, bắt buộc. Phải giữ `MAP-V1`, không chấp nhận kết quả `16`.

**Nhánh 2: nhận yêu cầu khác sau khi nguồn A chỉ còn 6.** Yêu cầu mới `7 U-BASE` trên A phải bị từ chối về hạn mức, dù tổng còn lại của cả A và B là `13`. Không được dùng phần của B để bù.

**Nhánh 3: nhãn lô giống nhưng khóa khác.** Người nhập chọn `LOT-SIM-A` của `ORG-SIM-02`. Dòng không khớp tổ chức và định danh lô nguồn; giữ trạng thái chờ đối chiếu, không xác nhận bằng cách sửa nhãn hiển thị.

**Nhánh 4: đã ghi nhận nhưng phát hiện khai dư một đơn vị chuẩn.** Không sửa đè dòng `R2` từ `5` về `4`. Tạo yêu cầu điều chỉnh liên kết `RET-SIM-01/R2`, đề xuất giảm `1 U-BASE`, kèm lý do và người xác nhận. Chỉ khi sự kiện điều chỉnh được xác nhận, tổng của B mới từ `8` còn `7`, phần chưa ghi nhận của B từ `7` thành `8`. Khi đó tổng nhận lại cả hai nguồn là `25`, phần chưa ghi nhận là `14`, vẫn có `39 = 25 + 14`. Nhánh này là tình huống tiếp theo riêng, không được trộn vào bảng kết quả trước điều chỉnh.

**Nhánh 5: chưa nhận được phản hồi xác nhận.** Tra cứu bằng mã yêu cầu và khóa chống ghi trùng trước khi gửi lại. Nếu chứng từ đã có, trả lại kết quả đó; nếu chưa có, mới tiếp tục theo trạng thái hiện hành. Không dựa vào việc màn hình quay lâu để kết luận giao dịch thất bại.

### Quyết định thiết kế và bộ tiêu chí đầu ra

Sản phẩm của ca này là bảng đối chiếu trước/sau, dòng dữ liệu ở phần kế tiếp và bộ tiêu chí dưới đây. Bốn quyết định cần giải thích khi bàn giao:

1. **Giữ từng phân bổ nguồn:** A và B có số dư độc lập, ngăn lấy phần còn của B để hợp thức hóa yêu cầu vượt ở A.
2. **Lưu cả lượng nhập và ánh xạ lịch sử:** `2 U-C6` chỉ tái hiện thành `12 U-BASE` khi còn `MAP-V1`; phép kiểm tra hạn mức đơn thuần không phát hiện việc dùng nhầm `MAP-V2`.
3. **Xử lý hai dòng cùng thành công hoặc cùng không đổi:** Không để một chứng từ trông như đã xác nhận đầy đủ trong khi chỉ một dòng được ghi. Cùng một lần xác nhận phải chuyển phần giữ sang tổng đã xác nhận và ghi sự kiện liên kết nhất quán.
4. **Tách lượng khỏi tiền:** Chứng từ lượng mang liên kết phân bổ trách nhiệm nguồn A `40%/60%`, B `100%` người bệnh; không mang lệnh hoàn tiền. Nhờ vậy, hiệu chỉnh lượng không âm thầm sửa lịch sử thu hoặc công nợ.

| Mã | Given: dữ kiện và trạng thái | When: hành động | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | A còn `18`, B còn `12`; nguồn và phiên bản đều khớp | Người có quyền đưa `RET-SIM-01` sang `READY` | Giữ đúng `12` ở A và `5` ở B; chưa tăng tổng đã xác nhận |
| AC-02 | Hai phần giữ còn hiệu lực; bản sửa chưa đổi | Người có quyền xác nhận yêu cầu | Cùng ghi hai dòng; tổng còn hiệu lực A `18`, B `8`; phần giữ của yêu cầu bằng `0`; tra được người, phiên bản và sự kiện xác nhận |
| AC-03 | `RET-SIM-01` đã xác nhận | Gửi lại cùng khóa và cùng nội dung | Trả chứng từ cũ; tổng nhận lại vẫn `26`, không phải `43` |
| AC-04 | A sau xác nhận còn `6`, B còn `7` | Yêu cầu mới xin `7` ở A | Báo vượt hạn mức A; cả hai nguồn không đổi; không bù từ B |
| AC-05 | Chứng từ R2 ban đầu là `5`; chưa xác nhận điều chỉnh giảm `1` | Lần lượt lưu đề xuất rồi xác nhận điều chỉnh | Khi chỉ đề xuất, tổng B vẫn `8`; sau xác nhận, tổng B thành `7`, còn lại `8`, giữ được cả dòng cũ và sự kiện giảm |
| AC-06 | Một dòng dùng `MAP-V2` hoặc lô khác tổ chức | Thử xác nhận yêu cầu hai dòng | Không ghi nhận một phần; báo nguyên nhân trong phạm vi quyền, không tạo giao dịch tiền |

## Một dòng dữ liệu tối thiểu để tái hiện phép tính

Ví dụ minh họa dòng `R1` sau xác nhận, không phải định dạng bắt buộc của hệ thống thật:

```json
{
  "returnRequestId": "RET-SIM-01",
  "returnLineId": "R1",
  "lineRevision": 1,
  "organizationId": "ORG-SIM-01",
  "sourceAllocationId": "SRC-101/L1/A1",
  "patientRecordIdAtSource": "PAT-SIM-01",
  "encounterId": "ENC-SIM-01",
  "orderLineId": "ORD-SIM-01/L1",
  "itemId": "ITEM-SIM-01",
  "batchId": "BATCH-SIM-A",
  "sourceLotLabel": "LOT-SIM-A",
  "sourceBatchMetadataVersion": "BATCH-A/V1",
  "enteredQuantity": 2,
  "enteredUnitCode": "U-C6",
  "baseQuantity": 12,
  "baseUnitCode": "U-BASE",
  "conversionNumerator": 6,
  "conversionDenominator": 1,
  "conversionVersion": "MAP-V1",
  "conversionSourceReference": "SRC-101/L1/A1#unit-snapshot",
  "sourceBalanceVersionAtConfirmation": 12,
  "status": "CONFIRMED",
  "confirmationEventId": "EVT-RET-SIM-01",
  "confirmedBy": "USER-SIM-APPROVER-01",
  "idempotencyKey": "ORG-SIM-01:RET-SIM-01:CONFIRM:1"
}
```

`sourceBalanceVersionAtConfirmation` là số phiên bản kỹ thuật để đối chiếu trạng thái số dư, không phải số lượng. Khi ghi thật trong mô hình thử nghiệm, sự kiện kiểm toán còn phải có thời điểm hệ thống, người thực hiện, vai trò, bản sửa và mã liên kết các sự kiện. Không dùng các giá trị minh họa như một hồ sơ thật.

Khóa chống ghi trùng phải phân biệt đúng tổ chức, yêu cầu, hành động và bản sửa. Gửi lại cùng khóa với cùng nội dung thì trả cùng kết quả. Gửi cùng khóa nhưng đổi lượng hoặc đổi lô thì báo xung đột, không âm thầm coi nội dung mới đã được xác nhận. Tạo khóa mới cho nội dung trùng cũng không được vượt qua kiểm tra số dư nguồn.

## Phân quyền, lưu vết và liên kết phần viện phí

### Tách quyền theo hành động dữ liệu

| Vai trò giả lập | Được làm trong bài | Không được suy ra |
|---|---|---|
| Người lập yêu cầu | Chọn nguồn được phép xem, khai lượng và đơn vị, gửi đối chiếu | Không tự sửa giao dịch nguồn hoặc xác nhận thay người có quyền |
| Người đối chiếu | Xem lịch sử lô, ánh xạ đơn vị và số dư thuộc phạm vi được giao | Không sửa âm thầm metadata hoặc dùng dữ liệu của tổ chức khác |
| Người xác nhận | Kiểm tra bản sửa cuối và xác nhận chứng từ dữ liệu theo quyền | Không đồng thời có quyền chi tiền chỉ vì đã xác nhận lượng |
| Người quản lý dữ liệu danh mục | Lập phiên bản metadata và ánh xạ mới theo luồng riêng | Không làm phiên bản mới ghi đè ảnh chụp lịch sử |
| Nhân sự tài chính được phân quyền | Đọc lượng đã xác nhận và chứng từ tài chính liên kết | Không mặc định mọi lượng nhận lại đều tương đương số tiền trả trực tiếp cho người bệnh |
| Người kiểm tra độc lập | Xem chuỗi nguồn, nhận lại, điều chỉnh và nhật ký trong phạm vi được cấp | Không được thay đổi số liệu qua quyền đọc |

Màn hình ghi lượng chỉ cần thông tin hồ sơ tối thiểu để tránh nhầm nguồn. Không đưa chẩn đoán, nội dung kết quả hoặc dữ liệu không liên quan vào bảng lô và số lượng. Mỗi lần đổi lô, đơn vị hoặc nguồn ở bản nháp cần xác định lại ánh xạ và kiểm tra quyền, không giữ số lượng chuẩn cũ như thể dữ liệu chưa đổi.

### Số lượng không thay thế trách nhiệm tài chính

Trong tình huống giả lập, dòng viện phí nguồn A ghi trách nhiệm dự kiến của người bệnh là `40%`, bên bảo hiểm giả lập là `60%`; nguồn B ghi người bệnh `100%`. Đây là dữ kiện riêng của tình huống, không phải quy tắc quyền lợi bảo hiểm thực tế.

Khi xác nhận dòng lượng, cần lưu tham chiếu tới **phiên bản phân bổ tài chính nguồn** tương ứng. Không suy ra phần từng bên chịu từ người nộp yêu cầu, người đang giữ chứng từ hoặc tỷ lệ mới nhất của hồ sơ. Nếu không xác định được phiên bản phân bổ, đánh dấu liên kết tài chính cần đối chiếu và không tạo giao dịch tiền tự động.

Nhận lại thêm `12 U-BASE` ở A và `5 U-BASE` ở B chưa đủ để kết luận số tiền cần hoàn. Quy trình tài chính riêng còn phải đối chiếu dòng phí, điều chỉnh đã có, bên chịu trách nhiệm, bên đã thanh toán và trạng thái công nợ. Người chịu phí và người đã nộp tiền có thể khác nhau; tiền đã thu, phần công nợ cần giảm và tiền thực trả là những dữ liệu khác nhau.

Bài này chỉ bàn giao mã chứng từ, dòng lượng, phiên bản và liên kết trách nhiệm tới bước tài chính. Không tự hoàn tiền, không tự điều chỉnh quyền lợi, không dùng chứng từ nhận lại dữ liệu làm lệnh thanh toán. Nếu dòng lượng được hiệu chỉnh sau đó, phát sự kiện liên kết để tài chính đối chiếu; không âm thầm sửa chứng từ tiền đã được ghi nhận.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hậu quả dữ liệu | Yêu cầu cần viết rõ |
|---|---|---|
| Chỉ lưu nhãn lô | Ghép nhầm tổ chức hoặc mã hàng vì nhãn không duy nhất | Sai: tìm mỗi `LOT-SIM-A` → Đúng: so tổ chức, mã hàng, `batch_id` và `source_allocation_id` trước khi ghi |
| Lấy hệ số mới nhất | Lịch sử tính lại ra lượng khác dù chưa vượt hạn mức | Sai: dùng `MAP-V2` ra `16` → Đúng: đọc ảnh chụp `MAP-V1`, lưu tỷ lệ `6/1` và lượng `12` |
| Cộng số lượng khác đơn vị | Tổng `2 + 5 = 7` mất ý nghĩa đơn vị và không tái hiện được | Giữ lượng nhập từng dòng, quy đổi ra `12 + 5 = 17 U-BASE` cho đối chiếu; vẫn tách nguồn A/B |
| Làm tròn để vượt kiểm tra | Che dữ liệu sai, chứng từ không khớp phép tính | Sai: ép `1,5` thành `2` → Đúng: từ chối theo giả định số nguyên, yêu cầu bản sửa có lưu vết |
| Tính hạn mức theo tổng lượt khám | Bù chéo giữa các dòng, lô làm A vượt nguồn | Sai: cho A dùng tổng còn `13` → Đúng: kiểm A còn `6`, chặn yêu cầu `7` dù B còn `7` |
| Chỉ kiểm tra khi mở màn hình | Hai yêu cầu cùng tiêu thụ một số dư do dữ liệu màn hình đã cũ | Với A còn `6`, kiểm lại phiên bản khi giữ `4`; yêu cầu `3` đến sau phải đọc số dư mới hoặc nhận lỗi xung đột |
| Chưa rõ kết quả xác nhận nhưng gửi lại không tra cứu | Mất phản hồi bị nhầm thành thất bại, dẫn tới ghi nhận lặp | Tra cứu mã yêu cầu và khóa chống ghi trùng; cùng khóa, cùng nội dung trả chứng từ cũ; khác nội dung báo xung đột |
| Sửa trực tiếp chứng từ đã xác nhận | Mất lịch sử đối chiếu và căn cứ số dư | Sai: sửa R2 từ `5` về `4` → Đúng: giữ R2, lập sự kiện giảm `1` có người xác nhận, lý do và liên kết |
| Ẩn danh mục cũ làm mất lịch sử | Nguồn còn nhưng không đọc được lô và ánh xạ đã dùng | Giữ khả năng đọc `BATCH-A/V1` và `MAP-V1` theo quyền; tách quyền đọc lịch sử khỏi quyền dùng danh mục mới |
| Xác nhận lượng đồng thời tự hoàn tiền | Nhầm người chịu phí với người đã trả tiền, dễ trả sai phần trách nhiệm | Chỉ chuyển liên kết lượng và phân bổ nguồn sang đối chiếu tài chính; chưa tạo lệnh chi từ sự kiện xác nhận lượng |

Thông báo lỗi nên nêu dữ liệu cần xử lý. Ví dụ:

- `CONVERSION_VERSION_MISMATCH`: “Dòng nguồn dùng MAP-V1. Ánh xạ hiện được khai không khớp; chưa xác nhận lượng.”
- `QUANTITY_EXCEEDS_AVAILABLE`: “Nguồn SRC-101/L1/A1 còn 6 U-BASE; yêu cầu mới là 7 U-BASE.”
- `SOURCE_BALANCE_CHANGED`: “Số dư nguồn đã thay đổi từ lần kiểm tra trước. Cần đối chiếu lại bản sửa này.”
- `BATCH_SOURCE_MISMATCH`: “Định danh lô không thuộc phân bổ nguồn đã chọn.”
- `DUPLICATE_KEY_PAYLOAD_CONFLICT`: “Khóa xác nhận này đã dùng với nội dung khác. Không ghi thêm giao dịch.”

Không đưa thông tin hồ sơ hay giao dịch mà người dùng không có quyền xem vào thông báo. Với nguồn ngoài phạm vi quyền, trả hướng xử lý theo vai trò thay vì tiết lộ số dư chi tiết của nguồn đó.

## Bài thực hành

Các bài độc lập với `RET-SIM-01` và với nhau. Mọi mã, lượng và tỷ lệ dưới đây tiếp tục là dữ liệu mô phỏng; không suy ra thao tác với vật phẩm thật.

### Bài 1. Nhận diện nguồn và lô

Dòng `SRC-EX-11/L1/A1` thuộc `ORG-EX-01`, `ITEM-EX-11`, `BATCH-EX-X`, nhãn `LOT-EX-X`, metadata `BATCH-EX-X/V1`. Ba kết quả tìm kiếm đều hiển thị nhãn này: (a) cùng đủ tổ chức, mã hàng và `batch_id`; (b) cùng mã hàng và `batch_id` nhưng thuộc `ORG-EX-02`; (c) cùng tổ chức và `batch_id` nhưng thuộc `ITEM-EX-12`.

**Đầu ra:** Viết khóa lô, chọn kết quả được phép tiếp tục đối chiếu với dòng nguồn và nêu hai dữ liệu lịch sử cần giữ. Không coi việc chọn đúng lô là đã đủ điều kiện xác nhận lượng.

### Bài 2. Quy đổi theo phiên bản lịch sử

`SRC-EX-22/A1` có `30 U-BASE`, đã ghi nhận còn hiệu lực `6`, yêu cầu khác đang giữ `6`. Yêu cầu mới khai `2 U-C6`; nguồn lưu `MAP-EX-V1 = 6/1`, danh mục hiện hành có `MAP-EX-V2 = 8/1`. Mọi quyền và liên kết khác đều hợp lệ; phần giữ của yêu cầu khác không thay đổi suốt bài.

**Đầu ra:** Tính lượng chuẩn, số dư trước yêu cầu, quyết định cho giữ hay chặn, tổng đã xác nhận và lượng tự do sau khi xác nhận thành công. Giải thích vì sao lấy phiên bản hiện hành vẫn sai ngay cả khi phép kiểm hạn mức tình cờ đạt.

### Bài 3. Hai yêu cầu cạnh tranh và hủy phần giữ

`SRC-EX-33/A1` có nguồn `20 U-BASE`, đã ghi nhận còn hiệu lực `12`, yêu cầu khác đang giữ `2`. Hai yêu cầu mới `X=4`, `Y=3 U-BASE` cùng mở màn hình lúc đó. X hoàn tất giữ hạn mức trước; ngay sau đó Y thử giữ. Sau khi Y nhận kết quả, X bị hủy khi vẫn ở `READY`; không có thao tác nào khác.

**Đầu ra:** Lập ba dòng số dư tại lúc ban đầu, sau X giữ và sau X hủy; nêu kết quả của Y, phần giữ được giải phóng và tổng đã xác nhận cuối cùng. Viết một tiêu chí Given–When–Then ngăn cả X/Y cùng giữ thành công từ số dư màn hình cũ.

### Bài 4. Điều chỉnh và gửi lặp

`SRC-EX-44/A1` có nguồn `18 U-BASE`, tổng đã ghi nhận còn hiệu lực `10`, không có phần đang giữ. Trong tổng `10` có dòng `RET-EX-44/R1 = 4 U-BASE`. Phát hiện dòng đó phải là `3`; người có quyền lập rồi xác nhận sự kiện `ADJ-EX-44` giảm `1`, khóa `ORG-EX-01:ADJ-EX-44:CONFIRM:1`. Sau đó gửi lại cùng khóa, cùng nội dung do mất phản hồi.

**Đầu ra:** Nêu tổng còn hiệu lực và số dư khi mới lập đề xuất, sau xác nhận và sau gửi lặp; liệt kê tối thiểu năm thuộc tính sự kiện cần lưu. Nêu cách xử lý nếu cùng khóa lại yêu cầu giảm `2`.

### Bài 5. Bộ yêu cầu hai dòng và ranh giới tài chính

Yêu cầu `RET-EX-55` có chính sách hai dòng cùng thành công hoặc cùng không đổi. P có nguồn `12 U-BASE`, đã ghi nhận `2`, không giữ khác; dòng mới khai `1 U-C6` theo ánh xạ lịch sử `6/1`. Q có nguồn `8 U-BASE`, đã ghi nhận `5`, không giữ khác; dòng mới xin `4 U-BASE`. Các khóa nguồn, lô và phiên bản hợp lệ. Người lập chỉ có quyền tạo yêu cầu, không có quyền xác nhận. Phân bổ trách nhiệm nguồn P là người bệnh `40%`, bảo hiểm giả lập `60%`; Q là người bệnh `100%`. Chưa có giá, số tiền đã thu hoặc trạng thái công nợ.

**Đầu ra:** Lập bảng kết quả kiểm tra hai dòng, nêu số dư sau lần thử chuyển toàn yêu cầu sang `READY`, viết bốn tiêu chí nghiệm thu bao gồm ngoại lệ lượng, quyền xác nhận, gửi lặp và bàn giao tài chính. Liệt kê thông tin tài chính còn thiếu; không tự tính số tiền hoàn từ tỷ lệ trách nhiệm.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Khóa là `ORG-EX-01 + ITEM-EX-11 + BATCH-EX-X`; chỉ (a) khớp khóa và được tiếp tục kiểm tra tham chiếu `SRC-EX-11/L1/A1`. (b) khác tổ chức, (c) khác mã hàng nên không được ghép dù nhãn giống. Cần giữ nhãn nguồn `LOT-EX-X` và phiên bản `BATCH-EX-X/V1`; chúng giúp đọc lại căn cứ đã dùng. Vẫn phải kiểm lượng, ánh xạ và quyền trước xác nhận.

**Bài 2.** Lượng mới `2 × 6 = 12 U-BASE`; số dư `30 - 6 - 6 = 18`, nên cho giữ `12`. Sau xác nhận, tổng còn hiệu lực `6 + 12 = 18`, phần giữ của chính yêu cầu `0`, phần giữ khác `6`, lượng tự do `30 - 18 - 6 = 6`. Nếu dùng V2 sẽ ra `16`, tuy `16 ≤ 18` nhưng sai căn cứ lịch sử. Cần lưu V1, lượng nhập `2 U-C6` và lượng chuẩn `12`, không chỉ lưu kết quả vượt/không vượt.

**Bài 3.** Bảng số dư cùng đơn vị chuẩn:

| Thời điểm | Đã xác nhận | Giữ khác ban đầu | X giữ | Y giữ | Lượng tự do |
|---|---:|---:|---:|---:|---:|
| Ban đầu | 12 | 2 | 0 | 0 | 6 |
| X giữ xong, Y bị chặn | 12 | 2 | 4 | 0 | 2 |
| X hủy | 12 | 2 | 0 | 0 | 6 |

Y không được giữ `3` từ số dư cũ `6`: hệ thống trả xung đột phiên bản hoặc kiểm lại rồi báo hiện chỉ còn `2`. X hủy giải phóng đúng `4`; không giảm tổng đã xác nhận vì X chưa xác nhận lượng. Tiêu chí: Given cả hai mở cùng phiên bản, When X giữ `4` trước và Y gửi `3` sau, Then không thể đồng thời tạo đủ cả hai phần giữ; Y chưa tiêu thụ hạn mức và phải được đối chiếu lại.

**Bài 4.** Khi mới lập đề xuất: tổng `10`, còn `18 - 10 = 8`. Sau xác nhận giảm `1`: tổng `9`, còn `9`. Gửi lặp cùng sự kiện không giảm lần nữa, nên vẫn `9/9`; dòng ban đầu `4` vẫn đọc được bên cạnh sự kiện giảm. Sự kiện cần có mã riêng, liên kết `RET-EX-44/R1` và bản sửa nguồn, chiều giảm và lượng `1 U-BASE`, lý do, người và vai trò xác nhận, thời điểm hệ thống, phiên bản số dư và khóa chống ghi trùng. Cùng khóa nhưng giảm `2` phải báo xung đột nội dung, không sửa sự kiện cũ vì khóa đã đại diện một hành động cụ thể.

**Bài 5.** Kết quả kiểm tra:

| Dòng | Lượng chuẩn mới | Số dư trước thử | Kết quả dòng | Phần giữ mới toàn yêu cầu | Số dư sau thử |
|---|---:|---:|---|---:|---:|
| P | 6 | 10 | Đạt về lượng | 0 | 10 |
| Q | 4 | 3 | Vượt 1 | 0 | 3 |

Toàn yêu cầu chưa được giữ; trạng thái kiểm tra từng dòng phải cho thấy lỗi Q để sửa có lưu vết. Bốn tiêu chí phù hợp:

1. Given P đạt nhưng Q vượt `1`, When thử đưa yêu cầu sang `READY`, Then không giữ riêng P, không tăng tổng đã xác nhận, trả lỗi Q trong phạm vi quyền.
2. Given người lập không có quyền xác nhận, When thử xác nhận dù dữ liệu đã được sửa hợp lệ, Then từ chối hành động, không tạo sự kiện xác nhận hoặc giao dịch tiền.
3. Given sau khi sửa Q qua một bản sửa mới, người có quyền đã xác nhận thành công, When gửi lại cùng khóa/cùng nội dung, Then trả chứng từ cũ; cùng khóa/khác nội dung phải báo xung đột.
4. Given dòng lượng đã xác nhận, When bàn giao tài chính, Then chỉ chuyển mã chứng từ, nguồn, lượng, phiên bản và phân bổ P `40%/60%`, Q `100%` người bệnh; không tự phát lệnh chi.

Còn thiếu dòng phí và phiên bản giá, điều chỉnh tài chính đã có, ai đã thanh toán bao nhiêu, phần công nợ và liên kết phân bổ nguồn. Vì tỷ lệ trách nhiệm chưa nói lên tiền đã thu hay người thực nộp, chưa xác định được số tiền hoặc người nhận hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai nhãn lô giống nhau chưa đủ để kết luận hai dòng có thể dùng chung hạn mức?
2. Nếu tỷ lệ hiện hành khác tỷ lệ lịch sử nhưng cả hai kết quả đều không vượt số dư, cần kiểm thêm điều kiện nào?
3. Khi xác nhận một yêu cầu đang `READY`, vì sao không trừ lại phần giữ của chính nó như một yêu cầu mới?
4. Dòng nhận lại thông thường và sự kiện điều chỉnh giảm khác nhau về cách biểu diễn lượng và dấu vết ra sao?
5. Tổng `17 U-BASE` của ca mẫu có cho phép thay thế nguồn A bằng nguồn B không? Vì sao?
6. Vì sao người nộp yêu cầu không mặc nhiên là người được nhận tiền, ngay cả khi lượng đã xác nhận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nhãn chỉ để hiển thị, có thể trùng giữa tổ chức hoặc mã hàng. Hạn mức gắn với đúng phân bổ nguồn, nên phải kiểm khóa tổ chức/mã hàng/lô và tham chiếu nguồn, không chuyển lượng giữa các khóa chỉ vì trùng tên.
2. Kiểm ánh xạ lịch sử gắn với nguồn và phiên bản được phép. Không vượt lượng chỉ chứng minh một bất đẳng thức, không chứng minh căn cứ quy đổi đúng; ca mẫu dùng V2 ra `16` vẫn sai dù còn `18`.
3. Phần giữ đã chiếm hạn mức từ lúc `READY`. Khi xác nhận chỉ chuyển nhất quán phần đó sang tổng đã xác nhận; trừ hai lần có thể từ chối sai, còn cộng tổng mà không bỏ phần giữ sẽ làm số dư bị thiếu giả.
4. Dòng nhận lại thường khai lượng nguyên dương theo giả định bài. Điều chỉnh giảm giữ lượng giảm dương kèm chiều tác động riêng, tham chiếu dòng cũ, lý do và người xác nhận; không ghi lượng âm vào dòng thường hoặc sửa đè quá khứ.
5. Không. Tổng chỉ là kiểm tra số học của bộ dữ liệu có chung đơn vị trừu tượng; từng mã hàng, lô và nguồn giữ hạn mức riêng. Hai mã hàng không được suy ra là có thể thay thế nhau.
6. Người chịu phí, người đã nộp và người lập yêu cầu là các vai trò khác nhau. Phải đối chiếu chứng từ thu, công nợ, phân bổ trách nhiệm và quyền tài chính; xác nhận lượng chỉ tạo căn cứ dữ liệu cho bước riêng đó.

</details>

## Checklist nghiệm thu

Một buổi nghiệm thu có thể dùng trực tiếp bộ số liệu `RET-SIM-01` để chứng minh:

- [ ] Đọc lại dòng `R1` thấy cả `2 U-C6`, `12 U-BASE`, `MAP-V1`, khóa lô và phân bổ nguồn. Đổi danh mục hiện hành sang `MAP-V2` không làm lịch sử biến thành `16 U-BASE`.
- [ ] Sau xác nhận hai dòng, lượng còn lại trên A là `6`, trên B là `7`, phần giữ của yêu cầu bằng `0`; các tổng khớp bảng đối chiếu.
- [ ] Gửi lại cùng hành động xác nhận không tạo thêm dòng hoặc tăng tổng; gửi cùng khóa với nội dung khác bị báo xung đột.
- [ ] Một yêu cầu mới `7 U-BASE` ở nguồn A bị chặn; thay lô khác hoặc đổi lượt khám không được dùng để vượt kiểm tra.
- [ ] Hai yêu cầu mới đồng thời lần lượt xin `4` và `3` trên phần còn lại `6` của A không thể cùng được giữ hạn mức thành công. Yêu cầu đến sau phải nhận số dư cập nhật hoặc kết quả xung đột.
- [ ] Khi dữ liệu nguồn hoặc phiên bản ánh xạ thiếu, yêu cầu ở trạng thái chờ đối chiếu, chưa tăng tổng nhận lại và chưa giữ lượng.
- [ ] Sau sự kiện điều chỉnh giảm `1` ở `R2`, vẫn xem được chứng từ ban đầu, sự kiện điều chỉnh và số dư sau điều chỉnh; không chỉ thấy con số cuối cùng.
- [ ] Người lập không có quyền xác nhận không thể tự xác nhận; người xem dữ liệu lượng không tự có quyền xem toàn bộ hồ sơ hoặc thực hiện tài chính.
- [ ] Liên kết viện phí chỉ chuyển thông tin lượng và căn cứ phân bổ sang bước đối chiếu; xác nhận lượng không tự tạo giao dịch chi tiền.
- [ ] Thử hủy một yêu cầu `READY`: chỉ giải phóng phần giữ của nó, không sửa tổng đã xác nhận hoặc phần giữ của yêu cầu khác.
- [ ] Thử lỗi ở một dòng của yêu cầu hai dòng: không có phần giữ hoặc chứng từ xác nhận bị ghi ngầm ở dòng còn lại.
- [ ] Rà toàn bộ dữ liệu: chỉ có metadata lô lịch sử và đơn vị đếm trừu tượng; không có thuốc thật, liều, đánh giá chất lượng hay hướng dẫn nhận lại vật lý.

Các điểm kiểm chứng này xác nhận hành vi của phần mềm trong dữ liệu mô phỏng. Chúng không xác nhận điều kiện chuyên môn để nhận lại bất kỳ thuốc hoặc vật phẩm thật nào.

## Kết luận

Dòng nhận lại có thể đối chiếu phải giữ được **nguồn cụ thể, định danh lô, lượng khai, lượng chuẩn, đơn vị và phiên bản quy đổi**. Giới hạn số lượng được bảo vệ ở từng phân bổ nguồn, có kiểm tra đồng thời và chống ghi trùng. Dữ liệu đã xác nhận được hiệu chỉnh bằng chuỗi sự kiện có liên kết thay vì sửa đè.

Kết quả của bước này là một chứng từ dữ liệu có căn cứ và lịch sử rõ ràng. Quyền truy cập, quyết định chuyên môn và đối chiếu tài chính vẫn có phạm vi riêng; không suy diễn các quyền hoặc kết quả đó chỉ từ việc ghi nhận đủ lô và số lượng.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu cấu trúc và lịch sử dữ liệu. Tỷ lệ, trạng thái, hạn mức, khóa chống ghi trùng và quy tắc nghiệm thu của bài là thiết kế mô phỏng, không phải quy định nhận lại hoặc xử lý vật phẩm. Mẫu JSON ở trên không tuyên bố tuân thủ FHIR; nguồn R4 và R5 được ghi riêng để tránh lẫn phiên bản.

1. [HL7 FHIR R5: InventoryItem, Detailed Descriptions](https://hl7.org/fhir/R5/inventoryitem-definitions.html). Tra định danh bản ghi và `InventoryItem.instance.lotNumber`; tài nguyên này ở mức Draft trong R5, chỉ dùng tham chiếu metadata lô, không suy ra quy trình thực địa.
2. [HL7 FHIR R4: Data Types, Quantity](https://hl7.org/fhir/R4/datatypes.html). Tra sự phân biệt giữa giá trị, nhãn đơn vị và mã đơn vị khi thiết kế dòng số lượng có thể đọc lại.
3. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html). Tra liên kết phiên bản đích, hoạt động tạo/sửa và các tác nhân liên quan để thiết kế chuỗi hiệu chỉnh truy vết được.
4. [HL7 FHIR R4: RESTful API, Managing Resource Contention](https://hl7.org/fhir/R4/http.html). Tra kiểm tra phiên bản khi cập nhật, đọc phiên bản cụ thể và lịch sử; dùng làm điểm tham chiếu cho kiểm thử xung đột số dư dữ liệu.

# Tiếp nhận xác nhận bảo lãnh theo phạm vi, hạn mức và thời hạn

> **Trọng tâm bài học:** Ghi nhận nguyên trạng phạm vi bất khả diễn giải, hạn mức và thời hạn của một thông báo giả lập đã tiền kiểm, đồng thời phân biệt thông điệp, lần nhận và phiên bản. **Nguyên tắc cốt lõi:** Chỉ chú giải cấu trúc và nguồn gốc dữ liệu; trạng thái tiếp nhận hay vị trí thời gian không tạo kết luận quyền lợi, nghĩa vụ chi trả hoặc điều kiện cho hoạt động chăm sóc.

**Giới hạn thực hành:** Chỉ mô hình hóa trên giấy hoặc bằng bảng dữ liệu hư cấu. Không tích hợp hồ sơ hay cổng chi trả, không nộp yêu cầu thật, không giao dịch, không xử lý dữ liệu riêng tư và không đưa ra tư vấn lâm sàng, pháp lý hoặc tài chính.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ được luồng tiếp nhận một thông báo giả lập mà không lẫn với luồng duyệt quyền lợi.
2. Chỉ ra bộ trường tối thiểu để giữ nguyên phạm vi, hạn mức, thời hạn và nguồn gốc của thông báo.
3. Phân biệt bản nhận lại, bản đến sau và bản được ghi rõ là thay thế bản trước.
4. Mô tả được phản ứng an toàn khi thiếu trường, sai định dạng, khác phiên bản hoặc có thông báo ngoài cửa sổ thời gian được ghi nhận.
5. Xây dựng dấu vết tiếp nhận đủ để tái hiện sự kiện, không làm lộ nội dung nhạy cảm và không phát sinh tác động viện phí.

## 1. Bài toán tiếp nhận và ranh giới của bài học

Trong mô hình học tập này, cơ sở y tế đã có một kênh tiếp nhận nội bộ giả lập. Kênh đó chuyển tới bộ phận tiếp nhận một thông báo bảo lãnh **đã được tiền kiểm trong bộ dữ liệu huấn luyện**. Công việc được phân tích ở đây là ghi nhận đúng thông báo, giữ nguyên nội dung tham chiếu, phân biệt bản trùng với bản mới và lưu dấu vết của quá trình tiếp nhận.

**Tiếp nhận một thông báo không đồng nghĩa với xác minh quyền lợi, chấp thuận chi trả, xác nhận công nợ hoặc cho phép thực hiện dịch vụ.** Các nhãn trạng thái trong bài chỉ mô tả trạng thái của bản ghi tiếp nhận. Chúng không được dùng làm điều kiện cho tiếp nhận người bệnh, lịch hẹn, lượt khám hay hoạt động chuyên môn.

Phạm vi, hạn mức và thời hạn đều được coi là dữ liệu đầu vào đã có sẵn từ tình huống giả lập:

- **Phạm vi:** một tham chiếu bất khả diễn giải trong bài, chẳng hạn `SCOPE-DEMO-17`. Người tiếp nhận giữ nguyên tham chiếu và phiên bản, không suy luận dịch vụ nào được hoặc không được bảo lãnh.
- **Hạn mức:** giá trị và đơn vị được sao chép nguyên trạng từ thông báo. Không tính hạn mức còn lại, số phải thu hoặc phần phải trả của bất kỳ bên nào.
- **Thời hạn:** khoảng thời gian ghi trên thông báo, lưu cả múi giờ. Có thể mô tả vị trí của thời điểm nhận so với khoảng đó, nhưng không biến mô tả thành kết luận về quyền lợi.
- **Lưu vết:** ai hoặc thành phần nào đã ghi nhận, lúc nào, từ đầu vào nào và vì sao bản ghi thay đổi.

Tất cả mã, mốc giờ, hạn mức, nội dung sự kiện và tổ chức trong bài đều là hư cấu. Bài không hướng dẫn xác minh bảo hiểm thật, nộp yêu cầu thật, thực hiện giao dịch, xử lý dữ liệu người bệnh thật hoặc đưa ra tư vấn tài chính, pháp lý, chẩn đoán hay điều trị.

## 2. Đặt bản xác nhận đúng chỗ trong mô hình nghiệp vụ

### 2.1. Không dùng một mã cho nhiều đối tượng

Mô hình y tế có nhiều đối tượng khác nhau. Một thông báo bảo lãnh không được dùng làm vật thay thế cho các đối tượng này.

| Đối tượng | Ý nghĩa trong mô hình học tập | Điều không được suy ra từ thông báo nhận được |
|---|---|---|
| Hồ sơ người bệnh | Hồ sơ định danh, ngoài phạm vi dữ liệu bài này | Không tạo, gộp hoặc xác nhận danh tính từ thông báo |
| Lịch hẹn | Kế hoạch về một thời điểm tiếp đón | Không xác nhận, đổi hoặc hủy lịch vì thông báo đã đến |
| Lượt khám | Một lần tương tác nghiệp vụ tại cơ sở | Không mở, đóng hoặc chặn lượt khám từ trạng thái tiếp nhận |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ trong quy trình khác | Không diễn giải tham chiếu phạm vi thành chỉ định |
| Kết quả | Sản phẩm đầu ra có phiên bản riêng | Không phát hành, sửa hoặc thu hồi kết quả từ thông báo |
| Thông báo bảo lãnh nhận vào | Một nội dung đầu vào và lịch sử tiếp nhận | Không biến nội dung này thành bút toán, hóa đơn hoặc xác nhận thanh toán |

Ví dụ, `INTAKE-DEMO-003` chỉ là mã bản ghi tiếp nhận. Nó không phải mã hồ sơ, lịch hẹn, lượt khám hoặc hóa đơn. Bài thực hành không cần bất kỳ dữ liệu định danh người bệnh nào.

### 2.2. Tách ba lớp thông tin

Để không vô tình diễn giải quyền lợi, thiết kế tách ba lớp:

1. **Nội dung gốc:** bản thông báo giả lập được giữ nguyên, không ghi đè.
2. **Dữ liệu tiếp nhận:** mã tiếp nhận, thời điểm nhận, tham chiếu nguồn giả lập và trạng thái ghi nhận.
3. **Chú giải kỹ thuật:** thiếu trường nào, thông điệp đến lại hay có xung đột phiên bản. Chú giải không sửa nội dung gốc và không kết luận nghĩa vụ chi trả.

Nếu nội dung gốc thiếu đơn vị tiền tệ, không điền đơn vị dựa trên thói quen. Nếu tham chiếu phạm vi chưa có trong dữ liệu đầu vào, không tự tạo danh sách dịch vụ để thay thế. Ghi nhận vấn đề trong mô hình tiếp nhận và giữ nguyên bản đã nhận.

## 3. Hợp đồng dữ liệu cho bộ thông báo giả lập

### 3.1. Các trường cần lưu

Bảng sau là thiết kế riêng cho tình huống học tập, không phải biểu mẫu bảo lãnh hay chuẩn giao dịch y tế.

| Nhóm | Trường ví dụ | Cách sử dụng được phép trong bài |
|---|---|---|
| Định danh thông điệp | `messageRef` | Phân biệt một thông điệp với những thông điệp khác |
| Định danh thông báo | `noticeRef`, `noticeVersion` | Lưu các phiên bản theo mã được cung cấp, không tự đánh số thay nguồn |
| Nguồn đầu vào | `sourceRef` | Tham chiếu một nguồn hư cấu đã được quy định trong bộ dữ liệu |
| Bối cảnh tiền kiểm | `prevalidatedContextRef` | Ghi nguyên mã tiền kiểm giả lập; không coi sự hiện diện của mã là bằng chứng quyền lợi trong thực tế |
| Phạm vi nguyên trạng | `opaqueScopeRef`, `opaqueScopeVersion` | Giữ nguyên mã và phiên bản, không bung thành dịch vụ hoặc tỷ lệ |
| Hạn mức nguyên trạng | `capValue`, `capCurrency` | Hiển thị và lưu đúng giá trị, đơn vị; không khấu trừ hoặc phân bổ |
| Thời hạn nguyên trạng | `validFrom`, `validUntil` | Giữ nguyên thời điểm và độ lệch múi giờ |
| Liên kết thay thế | `supersedesVersion` | Chỉ lưu nếu thông báo có cung cấp rõ; không tự suy từ giờ đến |
| Bằng chứng đầu vào | `payloadDigest`, `originalRef` | Đối chiếu tính nguyên vẹn của cùng một nội dung và truy nguyên bản gốc giả lập |
| Sự kiện nhận | `receivedAt`, `intakeRef` | Ghi thời điểm hệ thống nhận, tách khỏi thời điểm nguồn ghi trên thông báo |

`payloadDigest` là dấu vân tay nội dung phục vụ phát hiện cùng một dữ liệu hoặc thay đổi dữ liệu. Nó **không chứng minh danh tính người gửi, tính pháp lý, hiệu lực bảo lãnh hoặc sự đúng đắn của nội dung**.

### 3.2. Những trường tuyệt đối không tự sinh

Thiết kế tiếp nhận này không tự thêm:

- Danh sách dịch vụ được hưởng, mức hưởng hoặc điều kiện loại trừ.
- Trạng thái đã xác minh quyền lợi, đã duyệt chi trả hoặc đã nhận tiền.
- Số tiền người bệnh, bên bảo lãnh hoặc đơn vị khác phải trả.
- Hạn mức đã sử dụng, hạn mức còn lại hoặc nghĩa vụ phải thu.
- Quyền mở dịch vụ, chặn dịch vụ hoặc ưu tiên xử lý chuyên môn.

Một màn hình hiển thị hạn mức `5.000.000 VND` không có nghĩa cơ sở đã thu `5.000.000 VND`, được phép thu con số đó hoặc một bên chắc chắn chịu con số đó. Bài này chỉ yêu cầu hiển thị nhãn **“Hạn mức theo thông báo giả lập”** bên cạnh đúng giá trị được cung cấp.

### 3.3. Ví dụ thông báo

```json
{
  "messageRef": "MSG-DEMO-003-A",
  "noticeRef": "NOTICE-DEMO-003",
  "noticeVersion": "v1",
  "sourceRef": "SOURCE-DEMO-A",
  "prevalidatedContextRef": "PRECHECK-DEMO-003",
  "opaqueScopeRef": "SCOPE-DEMO-17",
  "opaqueScopeVersion": "s1",
  "capValue": "5000000",
  "capCurrency": "VND",
  "validFrom": "2030-04-12T08:00:00+07:00",
  "validUntil": "2030-04-12T17:00:00+07:00",
  "supersedesVersion": null,
  "originalRef": "ORIGINAL-DEMO-003-V1"
}
```

Giá trị `capValue` được biểu diễn dạng chuỗi trong ví dụ để không cần phép tính số thực. Đây là lựa chọn cho mô hình học tập, không phải khuyến nghị tích hợp với một hệ thống chi trả thật.

## 4. Luồng tiếp nhận từ đầu vào đến bản ghi có lưu vết

### 4.1. Các bước nghiệp vụ

**Bước 1: Ghi nhận lần nhận.** Tạo mã sự kiện nhận và thời điểm nhận từ đồng hồ của môi trường giả lập. Giữ lại thông điệp gốc trước khi tạo bản hiển thị. Không ghi đè một lần nhận cũ khi nguồn gửi lại.

**Bước 2: Kiểm tra cấu trúc dữ liệu.** Kiểm tra các trường bắt buộc của hợp đồng giả lập có mặt và đọc được không. Đây chỉ là kiểm tra định dạng: có mã phiên bản, có đơn vị đi kèm hạn mức, thời điểm có múi giờ. Không kiểm tra điều khoản bảo hiểm hoặc đánh giá quyền lợi.

**Bước 3: Đối chiếu bản nhận lại.** Trong cùng nguồn giả lập, đối chiếu `messageRef` với dữ liệu đã lưu. Nếu cùng mã và cùng dấu vân tay, ghi thêm sự kiện nhận lại nhưng không tạo thông báo độc lập thứ hai. Nếu cùng mã mà khác dấu vân tay, đánh dấu xung đột dữ liệu tiếp nhận, không tự chọn một bản làm đúng.

**Bước 4: Lưu phạm vi, hạn mức và thời hạn nguyên trạng.** Không mở rộng phạm vi, làm tròn hạn mức hoặc bù múi giờ bị thiếu. Tách các giá trị gốc khỏi chú giải kỹ thuật.

**Bước 5: Gắn mô tả thời gian.** Dựa trên quy ước thời gian của bộ dữ liệu giả lập ở mục 5, gắn nhãn “nhận trước”, “nhận trong” hoặc “nhận từ cuối khoảng trở đi”. Nhãn này không được truyền sang một cơ chế kiểm soát dịch vụ hoặc thanh toán.

**Bước 6: Ghi nhận quan hệ phiên bản nếu có.** Chỉ dùng quan hệ `supersedesVersion` đã được cung cấp. Một thông báo đến muộn không tự trở thành bản được sử dụng thay thế.

**Bước 7: Hoàn tất bản ghi tiếp nhận.** Lưu kết quả kiểm tra kỹ thuật và lịch sử sự kiện. Kết quả cuối cùng của luồng là dữ liệu được ghi nhận hoặc cần xử lý dữ liệu, không phải quyết định bảo lãnh.

```mermaid
flowchart TD
    A["Nhận thông báo giả lập đã tiền kiểm"] --> B["Lưu bản gốc và sự kiện nhận"]
    B --> C{"Đủ trường và đọc được?"}
    C -- Không --> D["Ghi vấn đề dữ liệu; giữ bản gốc"]
    C -- Có --> E{"Mã thông điệp đã tồn tại trong cùng nguồn?"}
    E -- Chưa --> F["Lưu phạm vi, hạn mức, thời hạn nguyên trạng"]
    E -- "Có, cùng nội dung" --> G["Ghi nhận lại; không nhân đôi thông báo"]
    E -- "Có, khác nội dung" --> H["Ghi xung đột; không tự chọn bản"]
    F --> I["Ghi mô tả thời gian và liên kết phiên bản được cung cấp"]
    I --> J["Hoàn tất bản ghi tiếp nhận có lịch sử"]
    D --> K["Không tạo tác động dịch vụ hoặc viện phí"]
    G --> K
    H --> K
    J --> K
```

### 4.2. Trạng thái bản ghi tiếp nhận

| Trạng thái nội bộ giả lập | Điều kiện | Ý nghĩa duy nhất |
|---|---|---|
| `RECEIVED` | Bản gốc và sự kiện nhận đã lưu | Đã ghi nhận đầu vào |
| `NEEDS_DATA_REVIEW` | Thiếu trường hoặc không đọc được định dạng | Cần xem lại dữ liệu tiếp nhận trong môi trường học tập |
| `RECORDED` | Đủ cấu trúc, các trường đã lưu nguyên trạng | Hoàn tất ghi nhận dữ liệu |
| `CONFLICT_RECORDED` | Cùng mã thông điệp nhưng nội dung khác | Đã lưu một xung đột chưa được tự giải quyết |

`DUPLICATE_RECEIPT` nên là loại sự kiện, không phải một quyết định về giá trị của thông báo. Ví dụ, một bản ghi đang `RECORDED` vẫn giữ trạng thái đó khi nhận thêm một bản sao giống hệt; hệ thống chỉ bổ sung sự kiện nhận lại.

Không dùng các tên `APPROVED`, `COVERED`, `PAYABLE` hoặc “bảo lãnh hợp lệ” cho kết quả luồng này vì chúng gây hiểu nhầm rằng đã thực hiện một bước đánh giá nằm ngoài bài.

## 5. Ghi thời hạn mà không biến nó thành quyết định nghiệp vụ khác

### 5.1. Phân biệt thời điểm trên thông báo với thời điểm nhận

- `validFrom` và `validUntil` là dữ liệu trên thông báo.
- `receivedAt` là thời điểm hệ thống giả lập nhận đầu vào.
- `recordedAt` là thời điểm lưu xong bản ghi tiếp nhận.

Không sửa `validFrom` thành `receivedAt` nếu thông báo đến trễ. Không sửa `receivedAt` để làm nó nằm trong khoảng thời gian được ghi trên thông báo.

Bộ thực hành quy định một khoảng mô tả dạng **[bắt đầu, kết thúc)**: bao gồm điểm bắt đầu, không bao gồm điểm kết thúc. Đây chỉ là quy ước toán học của bài, không phải cách diễn giải điều khoản bảo lãnh thực tế.

| Thời điểm nhận giả lập | Nhãn thời gian |
|---|---|
| `2030-04-12T07:59:59+07:00` | `BEFORE_RECORDED_WINDOW` |
| `2030-04-12T08:00:00+07:00` | `WITHIN_RECORDED_WINDOW` |
| `2030-04-12T16:59:59+07:00` | `WITHIN_RECORDED_WINDOW` |
| `2030-04-12T17:00:00+07:00` | `AT_OR_AFTER_RECORDED_END` |

Cả bốn trường hợp đều được ghi nhận. Nhãn thứ nhất hoặc thứ tư không có nghĩa từ chối tiếp đón, hủy lịch, đình chỉ dịch vụ hoặc thu thêm tiền. Nếu có nhu cầu xác định hệ quả nghiệp vụ thật, đó là một bài toán khác cần đầu vào và thẩm quyền riêng, không được suy từ mô hình này.

### 5.2. Các dữ liệu thời gian chưa đủ rõ

- **Thiếu múi giờ:** giữ nguyên chuỗi và ghi vấn đề dữ liệu, không đoán theo vị trí cơ sở.
- **Không đọc được một mốc:** vẫn lưu bản gốc, không tạo nhãn so sánh thời gian.
- **Mốc cuối đứng trước mốc đầu:** ghi nhận bất nhất cấu trúc, không tráo hai mốc.
- **Hai thông báo dùng hai múi giờ:** giữ nguyên cả hai giá trị gốc; nếu có bản hiển thị chuẩn hóa thì phải được đánh dấu là dữ liệu dẫn xuất, không thay bản gốc.
- **Chỉ có ngày, không có giờ:** không tự gán đầu ngày hoặc cuối ngày; hợp đồng giả lập đang yêu cầu đủ thời điểm nên bản ghi được đánh dấu cần xem dữ liệu.

## 6. Xử lý bản trùng, khác phiên bản và bản đến muộn

### 6.1. Không gộp nhầm hai khái niệm

“Nhận lại thông điệp” khác với “nhận một phiên bản thông báo mới”. Trong dữ liệu mẫu:

- `MSG-DEMO-003-A` được nhận hai lần với cùng nội dung: hai sự kiện nhận, một thông điệp, một phiên bản thông báo.
- `MSG-DEMO-003-B` có `noticeRef = NOTICE-DEMO-003`, `noticeVersion = v2`: một thông điệp khác và một phiên bản khác.
- `MSG-DEMO-003-C` có `noticeRef = NOTICE-DEMO-004`: một thông báo khác, không gộp chỉ vì phạm vi và hạn mức trông giống nhau.

Không dùng tên tổ chức, giá trị hạn mức hoặc thời điểm gần nhau làm tiêu chí duy nhất để gộp bản ghi.

### 6.2. Quan hệ thay thế phải đến từ dữ liệu được cung cấp

Giả sử `v2` chỉ rõ `supersedesVersion = v1`, cùng mã thông báo và cùng nguồn hư cấu. Hệ thống lưu quan hệ đó dưới nhãn **“quan hệ thay thế theo thông báo”**. Nó không xóa `v1`, không sửa nội dung `v1` và không khẳng định hiệu lực pháp lý của `v2`.

Nếu `v2` không có trường thay thế thì chỉ ghi nhận có hai phiên bản. Không áp dụng quy tắc “số lớn nhất thắng” hoặc “đến cuối cùng thắng”. Nếu một tham chiếu thay thế trỏ tới bản chưa nhận, giữ tham chiếu chưa giải được thay vì tự tạo bản còn thiếu.

### 6.3. Bảng quyết định tiếp nhận

| Tình huống | Ghi nhận | Không thực hiện |
|---|---|---|
| Cùng nguồn, cùng mã thông điệp, cùng nội dung | Thêm sự kiện nhận lại | Không nhân đôi thông báo hoặc hạn mức |
| Cùng nguồn, cùng mã thông điệp, khác nội dung | Lưu xung đột và tham chiếu cả hai bản | Không sửa âm thầm bản cũ |
| Cùng thông báo, phiên bản mới, có quan hệ thay thế rõ | Lưu phiên bản và quan hệ được cung cấp | Không xóa bản trước hoặc tự tính tác động tiền |
| Cùng thông báo, phiên bản mới, không có quan hệ thay thế | Lưu đồng thời, ghi thiếu quan hệ | Không chọn bản mới nhất làm kết luận |
| Phiên bản cũ đến sau phiên bản mới | Lưu đúng giờ nhận và nhãn phiên bản | Không làm lịch sử quay ngược hoặc ghi đè |
| Khác nguồn nhưng trùng mã thông điệp | Giữ tách biệt theo nguồn giả lập | Không mặc định là một thông điệp |

Để hai lần nhận đồng thời không tạo hai thông điệp, mô hình có thể yêu cầu khóa duy nhất trên cặp `(sourceRef, messageRef)` và một sổ sự kiện nhận riêng. Đây là tính nhất quán của kho dữ liệu tiếp nhận, không phải kiểm soát giao dịch tài chính.

## 7. Ví dụ hoàn chỉnh: ghi nhận NOTICE-DEMO-003

### 7.1. Dữ kiện

Các bản dưới đây là những thông báo hư cấu đã được tiền kiểm cho thực hành. Phạm vi không được diễn giải thành bất kỳ dịch vụ nào.

| Lần nhận | Giờ nhận giả lập | Nội dung đầu vào |
|---|---|---|
| A1 | `2030-04-12T08:15:00+07:00` | `MSG-DEMO-003-A`, `v1`, `SCOPE-DEMO-17/s1`, hạn mức `5.000.000 VND`, khoảng `08:00–17:00 +07:00` ngày 12/04/2030 |
| A2 | `2030-04-12T08:16:00+07:00` | Cùng mã thông điệp và cùng nội dung với A1 |
| B1 | `2030-04-12T09:00:00+07:00` | `MSG-DEMO-003-B`, `v2`, `SCOPE-DEMO-17/s2`, hạn mức `6.000.000 VND`, cùng khoảng giờ; ghi rõ thay thế `v1` |
| A3 | `2030-04-12T09:05:00+07:00` | Cùng mã thông điệp và cùng nội dung với A1, đến lại sau khi đã nhận `v2` |

`08:00–17:00` trong bảng là cách rút gọn để đọc. Bản gốc vẫn lưu đầy đủ các thời điểm có ngày và múi giờ như ví dụ ở mục 3.

### 7.2. Diễn biến được mong đợi

1. **A1:** lưu bản gốc `v1`, tạo bản ghi tiếp nhận ở trạng thái `RECORDED`, mô tả giờ nhận nằm trong khoảng đã ghi.
2. **A2:** ghi `DUPLICATE_RECEIPT` cho A2, liên kết tới thông điệp A; vẫn chỉ có một bản gốc cho A.
3. **B1:** lưu bản gốc `v2` và quan hệ thay thế `v1` theo thông báo; không sửa hạn mức `v1` và không ghi tăng một khoản phải thu.
4. **A3:** ghi một sự kiện nhận lại A. Không vì A3 đến sau mà chuyển tham chiếu phiên bản về `v1`.

Kết thúc có **bốn sự kiện nhận, hai thông điệp khác nhau, hai phiên bản thông báo và một quan hệ thay thế được cung cấp**. Hai hạn mức `5.000.000 VND` và `6.000.000 VND` thuộc hai phiên bản; không cộng thành `11.000.000 VND`.

### 7.3. Tiêu chí chấp nhận

- Tra từ A2 hoặc A3 đều tìm được bản gốc A và đúng giờ của từng lần nhận.
- `SCOPE-DEMO-17/s1` và `SCOPE-DEMO-17/s2` giữ nguyên, không sinh danh sách dịch vụ.
- Người xem lịch sử thấy đủ hạn mức của `v1` và `v2`, không chỉ một giá trị mới nhất.
- Quan hệ thay thế có nguồn là trường trên B1, không phải quyết định tự suy của người tiếp nhận.
- Không tạo hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả, hóa đơn, hoàn tiền hoặc bút toán từ bốn lần nhận.
- Không gửi xác nhận bảo lãnh, yêu cầu chi trả hoặc bất kỳ nội dung nào ra một tổ chức bên ngoài.

**Sản phẩm đầu ra của ca chính:** Bảng mô tả tiếp nhận dưới đây đi cùng hai bản gốc, không thay thế bản gốc. Các mã sự kiện có hậu tố A1, A2, B1, A3 là ký hiệu riêng của bảng minh họa.

| Sự kiện nhận | Thông điệp tham chiếu | Phiên bản / phạm vi giữ nguyên | Kết quả ghi nhận | Dấu vết bắt buộc |
|---|---|---|---|---|
| A1, `08:15:00+07:00` | `MSG-DEMO-003-A` | `v1` / `SCOPE-DEMO-17/s1` | `RECORDED`; `WITHIN_RECORDED_WINDOW` | Bản gốc `ORIGINAL-DEMO-003-V1`, hạn mức `5.000.000 VND` |
| A2, `08:16:00+07:00` | Cùng A | Không tạo thêm phiên bản | Thêm `DUPLICATE_RECEIPT`; bản ghi A vẫn `RECORDED` | Trỏ bản gốc A; giữ riêng giờ nhận A2 |
| B1, `09:00:00+07:00` | `MSG-DEMO-003-B` | `v2` / `SCOPE-DEMO-17/s2` | `RECORDED`; `WITHIN_RECORDED_WINDOW` | Bản gốc `ORIGINAL-DEMO-003-V2`, hạn mức `6.000.000 VND`; quan hệ `v2 → v1` theo nguồn |
| A3, `09:05:00+07:00` | Cùng A | Không tạo thêm phiên bản | Thêm `DUPLICATE_RECEIPT`; không đảo quan hệ phiên bản | Trỏ bản gốc A; giữ riêng giờ nhận A3 |

Ngày của cả bốn dòng là `2030-04-12`; mốc đầy đủ lấy từ bảng đầu vào, không lấy ngày hệ thống để điền lại. Mọi dòng hiển thị cùng cảnh báo: **“Chỉ ghi nhận thông báo giả lập; không xác định quyền lợi hay phần viện phí từng bên chịu.”**

| Given (đầu vào đã có) | When (tình huống) | Then (kết quả kiểm chứng được) |
|---|---|---|
| Bản gốc A đã lưu sau A1 | Nhận A2 giống nguyên nội dung | Đếm được hai sự kiện nhận nhưng chỉ một thông điệp A; không cộng hạn mức |
| A và quan hệ nguồn trên B1 | Ghi B1 | Còn nguyên hạn mức từng phiên bản và truy được `v2` tham chiếu thay thế `v1` |
| A, B đã có sau B1 | A3 đến muộn | Lịch sử thêm A3; hai bản gốc và chiều quan hệ thay thế không đổi |
| Dòng tiếp nhận đã đủ cấu trúc | Người xem mở bảng | Chỉ thấy trạng thái ghi nhận và dữ liệu giả lập; không có kết luận duyệt, khoản phải thu hoặc điều khiển dịch vụ |

### 7.4. Nhánh ngoại lệ độc lập

Xét riêng một lần nhận C, không cộng vào kết quả bốn lần nhận trên. C dùng cùng `MSG-DEMO-003-A` nhưng nội dung bị thay hạn mức thành `7.000.000 VND`.

C phải tạo sự kiện xung đột, giữ nguyên nội dung A đã lưu và tham chiếu nội dung C nhận được. Không đổi hạn mức của `v1` thành `7.000.000 VND`; cũng không gọi đó là một phiên bản `v3` vì nguồn không cung cấp mã như vậy. Trạng thái vấn đề là xung đột dữ liệu tiếp nhận, không phải kết luận giả mạo, gian lận hoặc hết quyền lợi.

### 7.5. Vì sao chọn thiết kế này?

1. **Tách sự kiện nhận khỏi thông điệp:** A2 và A3 cần xuất hiện trong lịch sử nhưng không phải hai thông báo mới. Nhờ vậy việc truy giờ nhận không làm tăng số bản gốc hoặc tạo ý nghĩa tài chính.
2. **Giữ phạm vi và hạn mức theo từng phiên bản:** `s1` và `s2` không bị trộn; người xem tái hiện được đúng nội dung mỗi bản mà không tự hiểu mã phạm vi thành dịch vụ.
3. **Lưu quan hệ thay thế có nguồn riêng:** B1 cung cấp chiều `v2 → v1`; A3 chỉ bổ sung sự kiện vận chuyển, không có quyền đảo chiều đó. Khi thiếu trường thay thế, không dựng quan hệ tương tự.
4. **Tách kết quả tiếp nhận khỏi hệ thống khác:** Cùng một bảng có thể giải thích trùng hoặc xung đột mà không cần hồ sơ người bệnh, cổng chi trả, giao dịch hay cơ chế cho phép/chặn chăm sóc. Đây là giới hạn của mô hình học tập, không phải quy tắc xử lý một ca thật.

## 8. Quyền truy cập và dấu vết kiểm toán

### 8.1. Quyền theo tác vụ tiếp nhận

| Vai trò giả lập | Được xem hoặc làm trong bài | Không được làm |
|---|---|---|
| Tiếp nhận | Xem các trường giả lập cần thiết, tạo chú giải dữ liệu | Sửa bản gốc, mở rộng phạm vi, xác nhận chi trả |
| Điều phối dữ liệu | Xem lịch sử tiếp nhận và ghi bổ sung kết quả xử lý lỗi dữ liệu giả lập | Xóa dấu vết, đổi nghĩa thông báo hoặc tạo giao dịch |
| Kiểm tra lịch sử | Đọc sự kiện, mã phiên bản và quan hệ nguồn gốc | Ghi đè dữ liệu hoặc tự duyệt bảo lãnh |
| Thành phần ghi nhận tự động | Lưu bản gốc, dấu vân tay và thời điểm nhận giả lập | Truy cập hồ sơ người bệnh, chặn dịch vụ hoặc gửi yêu cầu thật |

Màn hình tiếp nhận chỉ cần dữ liệu của thông báo hư cấu. Không lấy thêm hồ sơ người bệnh “cho đủ thông tin”. Nếu người học muốn minh họa phân quyền, dùng tài khoản vai trò giả lập, không dùng dữ liệu hay quyền truy cập thật.

### 8.2. Sổ sự kiện tối thiểu

```text
eventRef: EVT-DEMO-003-02
intakeRef: INTAKE-DEMO-003
sourceRef: SOURCE-DEMO-A
messageRef: MSG-DEMO-003-A
noticeRef: NOTICE-DEMO-003
noticeVersion: v1
eventType: DUPLICATE_RECEIPT
occurredAt: 2030-04-12T08:16:00+07:00
actorRef: ACTOR-DEMO-INGEST
originalRef: ORIGINAL-DEMO-003-V1
reasonCode: SAME_MESSAGE_SAME_CONTENT
```

Sự kiện nên cho biết **đã làm gì với bản ghi tiếp nhận**, không chép toàn bộ nội dung gốc vào mọi dòng nhật ký. Mã tham chiếu vẫn có thể trở thành dữ liệu nhạy cảm trong hệ thống thật; vì vậy ví dụ này chỉ dùng mã giả và không hướng dẫn đưa dữ liệu thật vào sổ thực hành.

Nếu một chú giải được sửa, ghi chú giải mới liên kết chú giải cũ cùng người sửa, thời điểm và lý do. Không sửa nhật ký để làm lịch sử trông như chưa từng xảy ra lỗi. Việc giữ lịch sử trong mô hình này nhằm khả năng giải thích, không thay thế một chính sách lưu trữ, tuân thủ hoặc bằng chứng pháp lý của cơ sở thật.

### 8.3. Tách khỏi trách nhiệm viện phí

Thông báo có thể được tham chiếu từ một quy trình viện phí được thiết kế độc lập, nhưng bản ghi tiếp nhận trong bài không được ghi số tiền từng bên chịu. Cụ thể:

- Không có dữ kiện để kết luận người bệnh phải trả bao nhiêu.
- Không có dữ kiện để kết luận đơn vị bảo lãnh hoặc bảo hiểm chắc chắn trả bao nhiêu.
- Hạn mức không phải số đã thu, không phải số đã duyệt và không phải khoản phải thu.
- Không trừ tiền đã thu khỏi hạn mức hoặc cộng hạn mức của các phiên bản.
- Khi mô tả giao diện, để các mục trách nhiệm chi trả ngoài phạm vi hoặc ghi rõ “Không được xác định trong luồng tiếp nhận này”, thay vì tự điền `0`.

Cách phân tách này giữ cho trạng thái của một tài liệu đầu vào không bị hiểu nhầm thành trạng thái tài chính của một lượt khám.

## Lỗi thường gặp và cách sửa

| Sai sót | Hệ quả trong thiết kế | Cách sửa trong bài |
|---|---|---|
| Gọi `RECORDED` là “bảo lãnh được duyệt” | Lẫn ghi nhận với quyết định quyền lợi | Đổi nhãn thành “Đã ghi nhận thông báo”, giữ cảnh báo phạm vi |
| Dùng hạn mức làm số đã thanh toán | Tạo nghĩa tài chính không có dữ kiện | Hiển thị đúng “Hạn mức theo thông báo giả lập”; không tạo bút toán |
| Đổi phạm vi dạng mã thành danh sách dịch vụ | Tự diễn giải nội dung bất khả diễn giải | Giữ nguyên mã và phiên bản, không tự ánh xạ |
| Lấy bản đến sau cùng ghi đè bản trước | Mất lịch sử và sai thứ tự phiên bản | Tách giờ nhận, mã phiên bản và quan hệ thay thế |
| Nhận lại là tạo thêm một bản thông báo độc lập | Nhân đôi dữ liệu và có thể cộng nhầm hạn mức | Lưu sự kiện nhận lại riêng, liên kết về cùng thông điệp |
| Thiếu múi giờ thì tự dùng giờ máy người nhập | Tạo mô tả thời gian sai | Lưu vấn đề dữ liệu; chưa gắn nhãn so sánh |
| Ngoài khoảng giờ là tự hủy lịch hoặc chặn dịch vụ | Đem dữ liệu tiếp nhận điều khiển hoạt động khác | Chỉ ghi mô tả thời gian; không có liên kết thực thi |
| Chú giải lỗi ghi đè bản gốc | Không tái hiện được điều đã nhận | Lưu bản gốc bất biến và chú giải có phiên bản |
| Thấy `prevalidatedContextRef` thì coi mọi thứ đúng | Nhầm dấu hiệu dữ liệu với bằng chứng ngoài thực tế | Xác định rõ đây chỉ là điều kiện đầu vào của bộ bài tập |

## Bài thực hành

Mỗi bài sau là một tình huống riêng. Không cộng số thông báo hay hạn mức giữa các bài. Chỉ xử lý dữ liệu giả lập trên giấy hoặc trong bản mô tả, không gửi đến hệ thống thật.

### Bài tập 1: Đủ cấu trúc nhưng nhận sau khoảng giờ

Một thông báo có mã `NOTICE-EX-01/v1`, phạm vi `SCOPE-EX-A/s1`, hạn mức `3.000.000 VND`. Thời hạn ghi đầy đủ là từ `2030-05-06T09:00:00+07:00` đến `2030-05-06T12:00:00+07:00`. Thời điểm nhận là `2030-05-06T12:00:00+07:00`. Các trường cấu trúc còn lại đều có đủ trong bộ giả lập.

Yêu cầu:

1. Chọn trạng thái tiếp nhận và nhãn thời gian theo quy ước của bài.
2. Viết một dòng mô tả trên màn hình không gợi ý kết luận quyền lợi.
3. Nêu ba tác động hệ thống không được tự tạo từ kết quả đó.

### Bài tập 2: Thiếu đơn vị của hạn mức

Thông báo `NOTICE-EX-02/v1` có `capValue = "4000000"` nhưng không có `capCurrency`; các trường còn lại đọc được. Một người trong nhóm đề xuất mặc định `VND` vì các ví dụ trước dùng đơn vị đó.

Yêu cầu:

1. Chỉ rõ dữ liệu nào được giữ và dữ liệu nào không được tự điền.
2. Chọn trạng thái bản ghi tiếp nhận.
3. Viết sự kiện chú giải không sửa bản gốc.

### Bài tập 3: Bản đến muộn

Thông điệp X mang `NOTICE-EX-03/v2`, ghi rõ thay thế `v1`, đến lúc `10:00 +07:00` ngày 06/05/2030. Thông điệp Y mang `NOTICE-EX-03/v1` đến lúc `10:05 +07:00` cùng ngày. Hai thông điệp có mã khác nhau, cùng nguồn hư cấu và đủ cấu trúc.

Yêu cầu:

1. Mô tả cách lưu quan hệ khi lúc nhận X chưa có `v1`.
2. Mô tả việc bổ sung liên kết khi nhận Y.
3. Giải thích tại sao thời điểm đến của Y không làm `v1` trở thành bản thay thế `v2`.

### Bài tập 4: Tổng hợp nhận lại, xung đột và phân quyền

Bộ dữ liệu hư cấu riêng có nguồn `SOURCE-EX-D`, thông báo `NOTICE-EX-04/v1`, phạm vi `SCOPE-EX-D/s1`, hạn mức `"2000000"` và đơn vị `VND`. Thời hạn ghi từ `2030-05-07T08:00:00+07:00` đến `2030-05-07T10:00:00+07:00`; các trường cấu trúc còn lại đều đủ. Có ba lần nhận:

| Lần nhận | Thời điểm nhận | Mã thông điệp và nội dung |
|---|---|---|
| D1 | `2030-05-07T08:30:00+07:00` | `MSG-EX-D`, đúng bản nêu trên |
| D2 | `2030-05-07T08:31:00+07:00` | Cùng mã và cùng nội dung với D1 |
| D3 | `2030-05-07T08:32:00+07:00` | Cùng mã với D1 nhưng `capValue = "2500000"`; vẫn ghi `v1`, không có quan hệ thay thế |

Một vai trò “Kiểm tra lịch sử” đề nghị sửa bản gốc D1 theo D3 và thêm cột “Người bệnh chịu = 0”.

Yêu cầu đầu ra:

1. Lập ba dòng kết quả nhận, chỉ rõ trạng thái hoặc loại sự kiện, bản gốc tham chiếu và cách giữ nội dung D3.
2. Đếm sự kiện nhận, khóa thông điệp, nội dung gốc cần bảo toàn và mã phiên bản được cung cấp. Nêu vì sao không được tự tạo `v2`.
3. Viết phản hồi phân quyền cho hai đề nghị, cùng một tiêu chí nghiệm thu Given–When–Then không đụng đến hệ thống thật.

### Gợi ý tự đối chiếu bài tập

<details>
<summary>Mở sau khi đã tự làm</summary>

**Bài 1:** trạng thái tiếp nhận có thể là `RECORDED` vì dữ liệu đủ cấu trúc. Nhãn thời gian là `AT_OR_AFTER_RECORDED_END`, do bài quy định khoảng không bao gồm điểm cuối. Dòng mô tả phù hợp: “Đã ghi nhận thông báo giả lập; thời điểm nhận từ mốc cuối khoảng thời gian ghi trên thông báo trở đi. Chưa có kết luận quyền lợi hoặc chi trả.” Không tự hủy lịch, chặn dịch vụ hay tạo khoản phải thu.

**Bài 2:** giữ nguyên `"4000000"` và sự thiếu vắng đơn vị; không gán `VND`. Ghi `NEEDS_DATA_REVIEW` với chú giải thiếu `capCurrency`, kèm mã thông điệp, giờ nhận và người/thành phần ghi chú. Nội dung gốc không thay đổi; không định dạng thành một số tiền đã biết đơn vị.

Nội dung chú giải mẫu: “`NOTICE-EX-02/v1`: thiếu `capCurrency`; giữ `capValue = "4000000"` nguyên trạng; vấn đề `MISSING_CAP_CURRENCY`; trạng thái `NEEDS_DATA_REVIEW`; không bổ sung đơn vị mặc định.” Mã thông điệp, giờ nhận và người ghi lấy đúng dữ liệu giả lập tương ứng khi lập sổ; đề chưa nêu giá trị cụ thể nên không tự bịa các giá trị đó. Chú giải là dữ liệu bổ sung, không phải bản sửa thông báo.

**Bài 3:** khi nhận X, lưu quan hệ tham chiếu tới `v1` dưới dạng chưa giải được vì bản đích chưa có. Khi Y đến, liên kết tham chiếu tới bản `v1` đã nhận và bổ sung sự kiện giải được liên kết, không viết lại lịch sử X. Giờ nhận của Y là sự kiện vận chuyển dữ liệu; nó không đảo chiều quan hệ thay thế đã được X cung cấp.

**Bài 4:**

| Lần nhận | Kết quả mô hình | Cách giữ nội dung |
|---|---|---|
| D1 | Bản ghi đạt `RECORDED`; nhãn `WITHIN_RECORDED_WINDOW` | Giữ bản gốc D1 và giá trị `"2000000"` |
| D2 | Sự kiện `DUPLICATE_RECEIPT`; không thêm thông điệp | Tham chiếu bản gốc D1 và giữ giờ D2 riêng |
| D3 | Ghi `CONFLICT_RECORDED`; không tự giải quyết | Giữ nguyên D1, bảo toàn nội dung D3 với giá trị `"2500000"` dưới tham chiếu xung đột riêng |

Có **ba sự kiện nhận, một khóa `(SOURCE-EX-D, MSG-EX-D)`, hai nội dung gốc khác nhau cần bảo toàn và một mã phiên bản nguồn cung cấp là `v1`**. Hai nội dung cùng mang `v1` đang xung đột, không phải hai phiên bản đã được xác nhận; không đặt `v2` để làm mất dấu vấn đề.

Vai trò kiểm tra lịch sử chỉ được đọc trong ma trận của bài nên không được sửa bản gốc. Không thêm “Người bệnh chịu = 0” vì không có dữ kiện phân bổ chi trả; nếu cần dòng mô tả thì dùng “Không được xác định trong luồng tiếp nhận này”. **Given** D1 đã lưu và vai trò chỉ đọc, **When** xem D3, **Then** thấy đủ hai tham chiếu nội dung và chú giải xung đột, không có sửa bản gốc, tạo phiên bản, kết luận chi trả hoặc tác động dịch vụ. Tiêu chí kiểm tra tính bảo toàn dữ liệu và ranh giới quyền, không kiểm tra quyền lợi thật.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao “đã ghi nhận thông báo” không đồng nghĩa “đã xác minh quyền lợi”?
2. Cặp trường nào giúp phân biệt bản nhận lại trong cùng nguồn giả lập? Vì sao còn cần so sánh nội dung?
3. Khi cùng mã thông điệp nhưng khác hạn mức, có được tự nâng phiên bản không?
4. Hạn mức có đủ để xác định phần viện phí từng bên chịu không?
5. Việc `v1` đến sau `v2` có cho phép ghi đè `v2` không?
6. Mục đích của việc lưu đồng thời thời điểm trên thông báo và thời điểm nhận là gì?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Luồng chỉ lưu và kiểm tra cấu trúc đầu vào giả lập; không thực hiện đánh giá quyền lợi, thẩm quyền chi trả hoặc hiệu lực của thông báo.
2. `(sourceRef, messageRef)` xác định thông điệp trong mô hình; so sánh dấu vân tay giúp phân biệt nhận lại cùng nội dung với xung đột cùng mã nhưng khác nội dung. Dấu vân tay không xác thực quyền lợi.
3. Không. Phải ghi xung đột và giữ cả dấu vết; phiên bản không được tự bịa ra.
4. Không. Bài không có dữ liệu hay thẩm quyền xác định phân bổ chi trả. Hạn mức không phải khoản đã thanh toán hoặc nghĩa vụ chắc chắn của một bên.
5. Không. Giờ đến không thay thế quan hệ phiên bản được cung cấp và không cho phép xóa bản đã lưu.
6. Để phân biệt nội dung nguồn ghi với lịch sử vận chuyển, hỗ trợ giải thích đến muộn hoặc nhận lại mà không sửa khoảng thời gian gốc.

</details>

## Checklist trước khi xuất bản

Kiểm tra bản mô tả và sản phẩm tiếp nhận giả lập trước khi dùng làm tài liệu học tập:

- [ ] Có bản gốc bất biến và mã tham chiếu để truy lại nội dung đã nhận.
- [ ] Đã tách mã tiếp nhận, mã thông điệp, mã thông báo và mã phiên bản.
- [ ] Phạm vi được giữ như tham chiếu bất khả diễn giải, không tự bung thành dịch vụ.
- [ ] Hạn mức và đơn vị được lưu nguyên trạng, không làm tròn hoặc tính số còn lại.
- [ ] Thời hạn giữ đủ ngày, giờ, múi giờ; không dùng giờ nhận thay giờ trên thông báo.
- [ ] Nhãn thời gian chỉ có tác dụng mô tả dữ liệu, không tác động chăm sóc hoặc viện phí.
- [ ] Đã phân biệt bản sao, xung đột nội dung và phiên bản mới.
- [ ] Mọi quan hệ thay thế đều có nguồn từ thông báo được cung cấp, không suy từ thứ tự đến.
- [ ] Người xem lịch sử có thể tái hiện từng lần nhận và từng chú giải mà không cần đọc dữ liệu người bệnh thật.
- [ ] Không tạo quyết định quyền lợi, giao dịch, yêu cầu gửi ra ngoài hoặc tác động tới hồ sơ, lịch hẹn, lượt khám, chỉ định hay kết quả.

**Điểm chốt:** Luồng tiếp nhận đáng tin cậy là luồng giải thích được “đã nhận gì, nhận lúc nào, lưu ra sao và liên hệ phiên bản nào”, đồng thời không tự trả lời những câu hỏi ngoài thẩm quyền như “ai phải trả tiền” hoặc “dịch vụ nào được thực hiện”.

## Tài liệu tham khảo

Các nguồn dưới đây chỉ dùng để đối chiếu **khái niệm và ranh giới dữ liệu**. Bảng trường, mã trạng thái, khoảng `[bắt đầu, kết thúc)` và ví dụ trong bài là quy ước học tập riêng, không phải hồ sơ FHIR, mẫu bảo lãnh chuẩn hay quy tắc quyền lợi. Không suy ra hướng dẫn tích hợp, gửi yêu cầu hoặc quyết định về một cá nhân từ các nguồn này.

1. [HL7 FHIR R4 v4.0.1 — CoverageEligibilityResponse, Scope and Usage / Boundaries and Relationships](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): Tra cứu sự phân biệt giữa thông tin quyền lợi và phản hồi xét duyệt. Dùng để nhận diện những nghĩa nghiệp vụ mà luồng ghi nhận nguyên trạng trong bài **không thực hiện**, không để đánh giá quyền lợi của ai.
2. [HL7 FHIR R4 v4.0.1 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu nguồn gốc của một phiên bản, hoạt động tạo hoặc sửa và tác nhân liên quan; tham khảo khái niệm liên kết phiên bản mà không xóa nguồn gốc.
3. [HL7 FHIR R4 v4.0.1 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu mục đích nhật ký sự kiện và sự khác biệt với Provenance; hỗ trợ phân biệt “đã nhận/xem gì” với “phiên bản này được hình thành từ đâu”. Không coi nhật ký là bằng chứng đã duyệt hay đã thanh toán.
4. [IETF / RFC Editor — RFC 3339, Date and Time on the Internet: Timestamps, mục 5.6](https://www.rfc-editor.org/info/rfc3339/): Tra cứu cách biểu diễn thời điểm có ngày, giờ và độ lệch UTC. Chuẩn biểu diễn thời điểm không quy định hiệu lực bảo lãnh hay quy ước bao gồm/không bao gồm mốc cuối của bài.

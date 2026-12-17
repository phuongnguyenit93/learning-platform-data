# Quyết định nhập lại tồn khả dụng hoặc chuyển khu cách ly theo phê duyệt

> **Trọng tâm bài học:** phân tích cách ghi nhận một quyết định đầu vào đã phê duyệt vào sổ hành chính cho đúng phiếu, dòng và phiên bản. **Nguyên tắc cốt lõi:** giữ nguyên mã `CAT` không diễn giải, không tự chọn nhãn khi đầu vào thiếu hoặc xung đột, và tách sự kiện ghi nhãn khỏi điều chỉnh tài chính. Phạm vi thực hành chỉ là dữ liệu giả lập và dấu vết chứng từ; tên bài không được dùng để suy ra thao tác bên ngoài sổ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và phiếu hoàn qua mã định danh riêng.
2. Kiểm chứng một quyết định áp dụng đúng phiếu, dòng và phiên bản bằng bộ tham chiếu đầy đủ.
3. Lập ma trận quyền tách người tạo yêu cầu, người ghi sổ và người duyệt điều chỉnh tài chính.
4. Tính riêng phần phải chịu, đã thu, chờ hoàn và còn phải thu của từng bên trong tình huống giả lập.
5. Thiết kế phản hồi cho quyết định cũ, gửi lại, xung đột nội dung và thông báo chưa hoàn tất mà không sinh ghi sổ trùng.
6. Viết tiêu chí nghiệm thu chứng minh lịch sử phiên bản còn truy vết được sau một quyết định thay thế.

## 1. Phạm vi của bài học

Bài học thuộc chương **Hoàn trả thuốc** trong module `BUSINESS_DOMAIN_HEALTHCARE`. Nội dung chỉ xét lớp hồ sơ hành chính: tiếp nhận một quyết định đã được cấp từ bên ngoài, xác minh quyết định thuộc đúng chứng từ và phiên bản, ghi nhận nhãn phân loại vào sổ nghiệp vụ, rồi đối chiếu với các chứng từ tài chính liên quan.

**Mọi mã phân loại trong bài là nhãn dữ liệu không diễn giải.** Chẳng hạn `CAT-A`, `CAT-B` và `CAT-C` do một nguồn có thẩm quyền bên ngoài phạm vi bài cung cấp. Bài học không định nghĩa ý nghĩa thực tế của các nhãn, không xây dựng cách lựa chọn nhãn và không suy ra hành động thực tế từ nhãn. Hệ thống được mô tả chỉ ghi đúng quyết định đã được phê duyệt.

Các trạng thái, vai trò, trường dữ liệu và số tiền dưới đây là thiết kế giả lập để luyện phân tích nghiệp vụ. Chúng không phải quy định áp dụng chung cho cơ sở y tế. Bài không đưa ra hướng dẫn chuyên môn y tế hay diễn giải quyền lợi bảo hiểm thực tế.

## 2. Xác định đúng đối tượng trước khi ghi nhận quyết định

Một phiếu hoàn trong hệ thống có thể liên kết nhiều loại hồ sơ. Không dùng một mã chung thay cho tất cả các đối tượng.

| Đối tượng | Vai trò trong ví dụ | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `PAT-2405` | Xác định chủ thể của liên kết hành chính | Có hồ sơ không có nghĩa là đã có giao dịch tài chính |
| Lịch hẹn `APT-2405` | Bối cảnh đặt lịch của quy trình trước đó | Trùng lịch hẹn không chứng minh trùng phiếu hoàn |
| Lượt khám `ENC-2405` | Liên kết lần phục vụ đã ghi nhận | Một người có thể có nhiều lượt khác nhau |
| Chỉ định `ORD-2405` | Tham chiếu chứng từ yêu cầu trong quy trình gốc | Hủy một tham chiếu không tự sinh bút toán hoàn tiền |
| Kết quả `RES-2405/v2` | Tham chiếu phiên bản nếu hồ sơ hành chính có liên quan | Phiên bản kết quả không quyết định mã phân loại sổ |
| Dòng chứng từ gốc `LINE-91` | Phạm vi trực tiếp được phiếu hoàn tham chiếu | Hai phiếu cùng người bệnh chưa chắc cùng dòng gốc |
| Phiếu hoàn `RET-2405/rev2` | Hồ sơ yêu cầu đang được xem xét | Yêu cầu không phải quyết định được phê duyệt |
| Quyết định `DEC-88/v1` | Đầu vào đã phê duyệt cho việc ghi nhận nhãn | Có quyết định phân loại không có nghĩa đã duyệt hoàn tiền |

Trong bài, dữ liệu người bệnh chỉ là mã giả lập. Nhật ký ghi sổ không cần sao chép nội dung chỉ định hoặc kết quả. Khi cần chứng minh nguồn gốc, lưu mã tham chiếu và phiên bản tương ứng.

### 2.1. Liên kết hồ sơ sau khi phát hiện trùng

Giả sử `PAT-OLD` đã được một quy trình độc lập xác nhận liên kết với `PAT-2405`. Người phân tích không được thiết kế tác vụ thay toàn bộ mã trong lịch sử để làm cho các phiếu trông giống như luôn thuộc một hồ sơ duy nhất.

Ở lớp chứng từ của bài này, cần giữ:

1. Mã chủ thể ghi nhận tại thời điểm phiếu được tạo.
2. Mã chủ thể đối chiếu hiện tại, nếu đã có quyết định liên kết được cấp sẵn.
3. Tham chiếu quyết định liên kết và thời điểm áp dụng.
4. Quan hệ giữa dòng gốc, phiếu hoàn và quyết định phân loại.

Nếu quyết định phân loại vẫn trỏ đến một phiên bản phiếu không còn là phiên bản được đề nghị ghi nhận, hệ thống đưa hồ sơ về trạng thái chờ làm rõ. Hệ thống không tự sửa nội dung quyết định để khớp dữ liệu mới.

## 3. Tách ba loại chứng từ có thẩm quyền khác nhau

### 3.1. Phiếu yêu cầu

Phiếu yêu cầu ghi nhận nhu cầu xử lý hành chính, người tạo, dòng gốc, phạm vi đề nghị và phiên bản. Phiếu chỉ cho biết **có yêu cầu**, chưa cho biết nhãn nào đã được cấp hoặc số tiền nào được điều chỉnh.

### 3.2. Quyết định phân loại được cấp sẵn

Quyết định này cung cấp đúng mã phân loại để ghi vào sổ cho một phạm vi đã xác định. Trong bài, nguồn cấp và nội dung phân loại được xem là đầu vào độc lập. Hệ thống không đánh giá lại cơ sở hình thành quyết định.

Các kiểm tra thuộc phạm vi bài chỉ là kiểm tra tính tương ứng của hồ sơ: mã phiếu, phiên bản, dòng gốc, mã quyết định, phiên bản quyết định và thẩm quyền ghi nhận đã cấu hình cho môi trường giả lập.

### 3.3. Quyết định điều chỉnh tài chính

Đây là đầu vào riêng, xác định phần điều chỉnh được chấp thuận, bên chịu trách nhiệm và số tiền tương ứng. Một nhãn phân loại được ghi sổ thành công không tạo ra quyết định điều chỉnh tài chính thay cho người có thẩm quyền.

Ví dụ có thể đồng thời tồn tại:

- Quyết định phân loại đã được ghi nhận, tài chính chưa có đầu vào được duyệt.
- Tài chính đã ghi điều chỉnh, lệnh hoàn tiền còn chờ thực hiện.
- Hoàn tiền đã được xác nhận, hồ sơ đối chiếu còn thiếu liên kết chứng từ.

Nếu dùng một trường `completed = true` cho cả ba việc, màn hình có thể hiển thị hoàn tất trong khi vẫn còn nghĩa vụ đối chiếu. Nên lưu trạng thái riêng và một trạng thái tổng hợp chỉ để trình bày.

## 4. Bộ dữ liệu tối thiểu cho việc ghi sổ

Bảng dưới là hợp đồng dữ liệu giả lập cho tác vụ ghi nhận nhãn. Đây không phải mẫu quy định chuyên ngành.

| Nhóm | Trường minh họa | Mục đích |
|---|---|---|
| Định danh yêu cầu | `return_id`, `return_revision`, `return_line_id` | Xác định đúng đơn vị hồ sơ được ghi nhận |
| Nguồn gốc | `original_document_id`, `original_line_id`, `encounter_ref` | Dựng lại quan hệ với chứng từ ban đầu |
| Quyết định đầu vào | `decision_id`, `decision_version`, `approved_request_revision` | Chứng minh quyết định dành cho phiên bản yêu cầu nào |
| Phân loại đầu vào | `category_code`, `category_dictionary_version` | Giữ nguyên nhãn được cấp mà không diễn giải |
| Nguồn phê duyệt | `approval_reference`, `authority_reference`, `approved_at` | Dẫn tới bản phê duyệt và nguồn có thẩm quyền |
| Ghi nhận | `posting_id`, `posted_by`, `posted_at`, `posting_state` | Chứng minh ai đã ghi và kết quả ghi nhận |
| Chống lặp | `business_event_key`, `payload_digest` | Phân biệt gửi lại cùng sự kiện với nội dung xung đột |
| Liên quan tài chính | `financial_decision_ref`, `financial_posting_ref`, `refund_ref` | Cho phép đối chiếu mà không gộp các luồng |
| Dấu vết | `correlation_id`, `supersedes_ref`, `reversal_of_ref` | Nối các sự kiện và các điều chỉnh về sau |

Không bắt buộc một phiếu phải có sẵn mọi tham chiếu tài chính mới được lưu ở trạng thái chờ. Tuy nhiên, màn hình phải thể hiện rõ tham chiếu nào chưa có, thay vì thay ô trống bằng một trạng thái hoàn tất giả định.

### 4.1. Ví dụ bản ghi hành chính

```json
{
  "return_id": "RET-2405",
  "return_revision": 2,
  "return_line_id": "RET-L1",
  "original_line_id": "LINE-91",
  "decision_id": "DEC-88",
  "decision_version": 1,
  "approved_request_revision": 2,
  "category_code": "CAT-B",
  "category_dictionary_version": "CAT-DICT-07",
  "approval_reference": "APR-88",
  "authority_reference": "AUTH-EXTERNAL-01",
  "business_event_key": "RET-2405:RET-L1:REV2:DEC-88:V1"
}
```

`CAT-B` được truyền nguyên trạng từ quyết định đầu vào. Không được tạo quy tắc suy ra `CAT-B` từ giá trị hóa đơn, thời điểm tạo phiếu, ghi chú người nhập hoặc bất kỳ dữ liệu chuyên môn nào. Bài học không gắn nhãn này với kết quả thực tế nào bên ngoài sổ.

### 4.2. Hai loại xác minh phải phân biệt

**Xác minh sự tương ứng của chứng từ** trả lời: quyết định này có áp dụng cho `RET-2405/rev2/RET-L1` và `LINE-91` hay không? Đây là việc hệ thống trong bài được phép thực hiện.

**Xác định nội dung quyết định** trả lời: phải cấp nhãn nào? Việc này nằm ngoài bài. Khi đầu vào thiếu nhãn hoặc có hai bản phê duyệt mâu thuẫn, hệ thống trả trạng thái chờ làm rõ, không chọn hộ một nhãn.

## 5. Phân quyền theo tác vụ hành chính

Ma trận sau chỉ là cấu hình phục vụ tình huống giả lập.

| Vai trò | Được xem | Được ghi nhận | Không được làm trong luồng này |
|---|---|---|---|
| Người tạo yêu cầu | Phiếu thuộc phạm vi công việc và tham chiếu cần thiết | Tạo hoặc sửa bản nháp, gửi yêu cầu | Tự cấp quyết định phân loại cho yêu cầu của mình |
| Đầu mối tiếp nhận quyết định | Phiếu, bản quyết định được cấp và lịch sử liên kết | Gắn bản quyết định vào đúng hồ sơ | Sửa mã phân loại bên trong quyết định |
| Người ghi sổ | Phiên bản đã được chốt để ghi và quyết định tương ứng | Xác nhận ghi nhận theo đầu vào hợp lệ | Thay nhãn được cấp hoặc tự duyệt số tiền điều chỉnh |
| Người duyệt tài chính | Chứng từ gốc, phần trách nhiệm, đầu vào điều chỉnh | Xác nhận quyết định tài chính riêng | Dùng quyền duyệt tài chính để thay quyết định phân loại |
| Người thực hiện hoàn tiền | Chứng từ tài chính đã được duyệt và thông tin cần thiết | Cập nhật kết quả giao dịch hoàn tiền được xác nhận | Tự tăng số tiền hoặc đổi bên nhận ngoài phạm vi được duyệt |
| Người đối chiếu | Chuỗi tham chiếu và số liệu theo quyền được cấp | Ghi kết quả đối chiếu, mở yêu cầu làm rõ | Xóa sự kiện đã ghi để làm khớp báo cáo |

Cần phân biệt quyền đọc một quyết định với quyền sử dụng quyết định đó cho một lần ghi nhận. Người có thể tìm thấy hồ sơ không mặc nhiên được đổi trạng thái của hồ sơ.

Với bản xuất báo cáo, chỉ đưa các cột phục vụ đối chiếu. Không sao chép nội dung hồ sơ người bệnh vào nhật ký tác vụ nếu mã tham chiếu đã đủ cho mục đích kiểm tra.

## 6. Luồng trạng thái của việc ghi nhận nhãn

Luồng dưới đây chỉ thể hiện trạng thái dữ liệu hành chính.

```mermaid
flowchart TD
    A[Nháp yêu cầu] --> B[Chờ quyết định đầu vào]
    B --> C{Đủ liên kết và đúng phiên bản?}
    C -->|Chưa| D[Chờ làm rõ chứng từ]
    D --> B
    C -->|Đúng| E[Sẵn sàng ghi nhận]
    E --> F{Đã có cùng sự kiện?}
    F -->|Có và nội dung trùng| G[Trả lại kết quả đã ghi]
    F -->|Có nhưng nội dung khác| D
    F -->|Chưa| H[Ghi nhãn và dấu vết]
    H --> I[Đã ghi nhận]
    I --> J[Đối chiếu liên kết]
    J --> K[Hoàn tất đối chiếu sổ]
```

### 6.1. Điều kiện của bước “sẵn sàng ghi nhận”

Trong thiết kế giả lập này, tác vụ chỉ sẵn sàng khi:

1. Phiếu và dòng được tham chiếu tồn tại trong phạm vi người thực hiện được phép truy cập.
2. Phiên bản quyết định trỏ đúng phiên bản phiếu đã chốt.
3. Mã phân loại và phiên bản bộ mã được cung cấp đầy đủ.
4. Bản phê duyệt được xác thực theo cơ chế có sẵn của hệ thống giả lập.
5. Người ghi sổ có quyền thực hiện tác vụ đó.
6. Chưa có sự kiện khác chiếm cùng phạm vi nghiệp vụ mà chưa được làm rõ.

Các điều kiện trên không lựa chọn hoặc đánh giá nội dung phân loại. Trường hợp `category_code` bị thiếu phải quay lại nguồn đầu vào; không được điền giá trị mặc định.

### 6.2. Gửi lại do mất phản hồi

Giả sử người ghi sổ bấm xác nhận, hệ thống đã lưu thành công nhưng màn hình mất kết nối trước khi nhận phản hồi. Lần thử tiếp theo phải tìm được kết quả của cùng sự kiện, thay vì tạo một bản ghi thứ hai.

Cần phân biệt:

- **Cùng khóa, cùng nội dung:** trả lại `posting_id` đã tồn tại.
- **Cùng khóa, khác nội dung:** ghi nhận xung đột để làm rõ; không sửa đè.
- **Khác khóa, cùng phạm vi phiếu và quyết định:** vẫn phải phát hiện trùng nghiệp vụ. Chỉ thay mã gửi lại không tạo quyền ghi thêm một lần.

Nếu chưa biết lần ghi trước thành công hay chưa, màn hình thể hiện “đang xác minh kết quả ghi nhận”. Trạng thái chưa biết không được trình bày như đã thất bại chắc chắn.

### 6.3. Ghi nhận dở dang

Sổ và nhật ký không được báo hai kết quả trái ngược mà không có trạng thái đối chiếu. Một thiết kế có thể hoàn tất việc lưu nhãn, mã sự kiện và dấu vết trong cùng một lần xác nhận dữ liệu; thông báo cho hệ thống khác được theo dõi riêng.

Nếu thông báo chưa đến bên tài chính, `posting_state` có thể đã hoàn tất trong khi `notification_state` vẫn chờ. Không tạo thêm lần ghi nhãn chỉ để gửi lại thông báo.

## 7. Sản phẩm mẫu: ghi sổ độc lập với điều chỉnh viện phí

### 7.1. Dữ kiện ban đầu

Tất cả dữ kiện sau là giả lập, đơn vị tiền là đồng. Không dùng để suy ra mức hưởng bảo hiểm thực tế.

- Hồ sơ: `PAT-2405`; lượt khám: `ENC-2405`; dòng gốc: `LINE-91`.
- Phiếu: `RET-2405/rev2`, dòng `RET-L1`.
- Quyết định phân loại được cấp sẵn: `DEC-88/v1`, áp dụng cho `rev2`, nhãn `CAT-B`.
- Bản phê duyệt: `APR-88`; phiên bản bộ mã: `CAT-DICT-07`.
- Tổng giá trị tài chính gốc: **1.200.000**.
- Phần người bệnh chịu: **400.000**, đã thu đủ.
- Phần bên bảo hiểm chịu theo dữ kiện của bài: **800.000**, đã nhận **300.000**, còn phải thu **500.000**.
- Quyết định tài chính riêng `FIN-31/v1` đã phê duyệt mức điều chỉnh **300.000**, gồm **100.000** thuộc phần người bệnh và **200.000** thuộc phần bên bảo hiểm.
- Theo dữ kiện đã được phê duyệt, **100.000** sẽ được hoàn cho người bệnh; **200.000** làm giảm số còn phải thu của bên bảo hiểm. Không có giao dịch hoàn lại cho bên bảo hiểm trong ca này.

Số tiền được cho trực tiếp từ `FIN-31/v1`. Không tính ra số tiền này từ `CAT-B` và không dùng số tiền để chọn `CAT-B`.

### 7.2. Bước 1: đối chiếu quyết định phân loại

Người tiếp nhận xác định `DEC-88/v1` trỏ đến `RET-2405/rev2/RET-L1`. Người ghi sổ xem đúng cặp tham chiếu, xác nhận tác vụ và nhận `posting_id = POST-501`.

Kết quả cần thấy trên sổ:

| Nội dung | Kết quả |
|---|---|
| Phiếu và dòng | `RET-2405/rev2/RET-L1` |
| Quyết định | `DEC-88/v1` |
| Nhãn ghi nhận | `CAT-B` |
| Bộ mã | `CAT-DICT-07` |
| Sự kiện ghi sổ | `POST-501` |
| Trạng thái phân loại | Đã ghi nhận |
| Trạng thái tài chính | Chưa ghi điều chỉnh |

Ở mốc này, số liệu viện phí vẫn là số liệu gốc. Không thể chỉ nhìn “đã ghi nhận” để kết luận tiền đã được hoàn.

### 7.3. Bước 2: ghi điều chỉnh tài chính theo quyết định riêng

Đầu mối tài chính sử dụng `FIN-31/v1`, đối chiếu dòng gốc và xác nhận chứng từ `FPOST-31`. Khi đó:

| Chỉ tiêu | Trước điều chỉnh | Điều chỉnh giảm | Sau điều chỉnh |
|---|---:|---:|---:|
| Tổng giá trị phải chịu | 1.200.000 | 300.000 | 900.000 |
| Người bệnh chịu | 400.000 | 100.000 | 300.000 |
| Bên bảo hiểm chịu | 800.000 | 200.000 | 600.000 |

Các đẳng thức để đối chiếu:

```text
300.000 + 600.000 = 900.000
100.000 + 200.000 = 300.000
600.000 - 300.000 đã nhận từ bên bảo hiểm = 300.000 còn phải thu
400.000 đã thu người bệnh - 300.000 người bệnh chịu = 100.000 chờ hoàn
```

Ở thời điểm này, tổng tiền đã nhận vẫn là **700.000**. Hệ thống phải hiển thị riêng **100.000 chờ hoàn**, không giảm tiền thực nhận chỉ vì đã có quyết định.

### 7.4. Bước 3: xác nhận kết quả hoàn tiền

Chứng từ hoàn `REF-100` được xác nhận thành công cho đúng **100.000** theo dữ kiện của bài. Khi đó:

```text
Tiền nhận ban đầu = 400.000 + 300.000 = 700.000
Tiền ròng sau hoàn = 700.000 - 100.000 = 600.000
Phải thu còn lại = 300.000
Tiền ròng + phải thu còn lại = 600.000 + 300.000 = 900.000
```

Chuỗi đối chiếu hoàn chỉnh là:

```text
LINE-91
  -> RET-2405/rev2/RET-L1
      -> DEC-88/v1 -> POST-501
      -> FIN-31/v1 -> FPOST-31 -> REF-100
```

Liên kết chung cho phép kiểm tra cùng một hồ sơ, nhưng hai nhánh không thay thế thẩm quyền của nhau. `POST-501` không phải biên nhận hoàn tiền. `REF-100` không cho phép thay nhãn trong `DEC-88/v1`.

### 7.5. Khi nào có thể báo hoàn tất?

Với ca giả lập này, màn hình chỉ báo **hoàn tất đối chiếu hồ sơ** khi kiểm tra được:

- Có đúng một sự kiện ghi nhãn hiệu lực cho phạm vi phiếu đang xét.
- Có đủ tham chiếu quyết định đầu vào và chứng từ gốc.
- Các số điều chỉnh khớp `FIN-31/v1` theo từng bên chịu trách nhiệm.
- Giao dịch hoàn tiền `REF-100` đã có xác nhận, không chỉ mới được yêu cầu.
- Số còn phải thu của bên bảo hiểm là **300.000**, vẫn được thể hiện là khoản chưa thu.

“Hoàn tất đối chiếu hồ sơ” trong ví dụ không có nghĩa mọi khoản tiền đã thu đủ. Trạng thái hồ sơ và trạng thái công nợ phải đọc được độc lập.

### 7.6. Các điểm phân tích thiết kế

| Lựa chọn thiết kế | Vì sao cần trong ca mẫu | Bằng chứng nghiệm thu |
|---|---|---|
| Khóa phạm vi gồm phiếu, phiên bản, dòng và quyết định | Một phiếu có thể đổi phiên bản; chỉ dùng mã người bệnh sẽ gộp nhầm các sự kiện | `POST-501` dẫn đúng `RET-2405/rev2/RET-L1` và `DEC-88/v1` |
| Lưu nhãn và phiên bản bộ mã như dữ liệu chỉ đọc | Người ghi sổ thực hiện đầu vào đã cấp, không có thẩm quyền định nghĩa lại `CAT-B` | Bản ghi giữ `CAT-B` cùng `CAT-DICT-07`; thiếu mã thì chờ làm rõ |
| Tách nhánh phân loại, điều chỉnh và hoàn tiền | Ba tác vụ có chứng từ và thời điểm xác nhận riêng | Trước `REF-100`, màn hình vẫn hiện 100.000 chờ hoàn |
| Chống trùng theo phạm vi nghiệp vụ và đối chiếu nội dung | Gửi lại có thể dùng mã gọi mới; chỉ kiểm khóa kỹ thuật sẽ bỏ sót trùng | Cùng sự kiện trả về `POST-501`; nội dung khác tạo xung đột, không ghi đè |
| Lưu quan hệ thay thế thay vì viết lại lịch sử | Báo cáo phải dựng lại đầu vào đã dùng ở thời điểm ghi | Bản ghi sau dẫn đến bản ghi trước và quyết định thay thế cụ thể |

### 7.7. Bộ tiêu chí nghiệm thu đầu-cuối

Đây là sản phẩm yêu cầu nghiệp vụ của ca mẫu, không phải quy tắc chọn nhãn hay quy trình tác nghiệp ngoài sổ. Mỗi tiêu chí có thể kiểm tra bằng bộ dữ liệu giả lập ở mục 7.1; các hàng ngoại lệ là nhánh độc lập, không cộng thêm tiền vào ca chuẩn.

| Mã | Given — dữ kiện đã có | When — sự kiện kiểm thử | Then — kết quả cần quan sát |
|---|---|---|---|
| AC-01 | Đủ tham chiếu `RET-2405/rev2/RET-L1`, `DEC-88/v1`, `APR-88`, quyền ghi sổ phù hợp; chưa có sự kiện | Xác nhận ghi nhãn được cấp | Tạo một `POST-501`, giữ nguyên `CAT-B` và bộ mã; tài chính chưa tự thay đổi |
| AC-02 | `POST-501` đã lưu nhưng phản hồi bị mất | Gửi lại cùng sự kiện và cùng nội dung | Trả `POST-501`, không tạo bản ghi nhãn hay chứng từ tài chính thứ hai |
| AC-03 | Cùng khóa sự kiện đã có `CAT-B` | Gửi lại nhưng nội dung đổi thành `CAT-C` | Báo xung đột, giữ sự kiện cũ, ghi dấu vết lần gửi; không chọn giữa hai nhãn |
| AC-04 | Quyết định duyệt `rev2` nhưng phiếu đang mở là `rev3` | Yêu cầu ghi theo tổ hợp lệch phiên bản | Chờ làm rõ với cả hai tham chiếu; không tạo sự kiện ghi nhãn mới và không sửa quyết định |
| AC-05 | `FIN-31/v1` hợp lệ cho số dư gốc, `FPOST-31` đã được ghi; `REF-100` chưa xác nhận | Xem bảng đối chiếu | Tổng phải chịu 900.000; đã nhận 700.000; chờ hoàn người bệnh 100.000; còn phải thu bảo hiểm 300.000 |
| AC-06 | Hoàn 100.000 được xác nhận qua `REF-100` | Đối chiếu trạng thái cuối ca | Tiền ròng 600.000, còn phải thu 300.000; tổng khớp 900.000 và truy vết đủ hai nhánh chứng từ |
| AC-07 | Người xem được đọc quyết định nhưng không có quyền ghi sổ | Gửi tác vụ xác nhận | Từ chối tác vụ, không tạo `POST`; nhật ký ghi người thực hiện, tham chiếu và kết quả trong phạm vi được phép |

## 8. Những nhánh ngoại lệ cần làm rõ trong yêu cầu nghiệp vụ

### 8.1. Quyết định áp dụng cho phiên bản cũ

`DEC-88/v1` duyệt `rev2`, nhưng người dùng đang mở `rev3`. Hệ thống không cho ghi theo tổ hợp này. Lưu mã xung đột và tham chiếu cả hai phiên bản để người có thẩm quyền cấp đầu vào tương ứng.

Không đổi `approved_request_revision` từ `2` thành `3` trên bản quyết định chỉ để vượt kiểm tra.

### 8.2. Hai quyết định có nhãn khác nhau

Cùng một phạm vi phiếu nhận `DEC-88/v1` với `CAT-B` và `DEC-89/v1` với `CAT-C`. Bài không cung cấp quy tắc chọn một nhãn. Hồ sơ phải chờ nguồn có thẩm quyền xác nhận quan hệ giữa hai quyết định.

Không chọn theo thời điểm đến hệ thống, thứ tự chữ cái hoặc vai trò của người đang thao tác. Các thông tin đó không thay thế quyết định phân loại đầu vào.

### 8.3. Lịch hẹn trùng nhưng phiếu không trùng

Hai lịch hẹn có cùng người bệnh và thời điểm hiển thị không đủ để kết luận hai phiếu hoàn là một. Cần so dòng gốc, lượt liên quan, phạm vi yêu cầu và quyết định đang áp dụng.

Ngược lại, một sự kiện bị gửi lại qua hai màn hình có thể có hai mã yêu cầu kỹ thuật khác nhau nhưng vẫn cùng phiếu, cùng dòng và cùng quyết định. Thiết kế chống lặp phải kiểm tra phạm vi nghiệp vụ, không chỉ mã của lần gọi.

### 8.4. Chứng từ gốc đã có điều chỉnh khác

Trước khi ghi điều chỉnh tài chính, hệ thống đối chiếu phiên bản số liệu mà `FIN-31/v1` đã phê duyệt. Nếu một chứng từ điều chỉnh khác đã làm số dư thay đổi, không tự giảm số tiền để “vừa phần còn lại”. Đưa nhánh tài chính về trạng thái chờ đầu vào được xác nhận lại.

Nhánh phân loại chỉ giữ kết quả của mình nếu chưa có quyết định khác được cấp. Xung đột tài chính không cho phép tự sửa nhãn sổ.

### 8.5. Kết quả liên quan có phiên bản điều chỉnh

Giả sử tham chiếu `RES-2405/v1` có bản kế tiếp `v2`. Nhật ký giữ nguyên phiên bản đã gắn với sự kiện trước đó; quan hệ phiên bản mới được lưu bổ sung.

Không sửa nội dung cũ để làm như sự kiện trước luôn tham chiếu `v2`. Việc có `v2` cũng không tự thay đổi nhãn phân loại hoặc số tiền. Nếu cần điều chỉnh hồ sơ hành chính, phải có quyết định đầu vào riêng cho phạm vi đó.

### 8.6. Giao dịch hoàn tiền chưa rõ kết quả

Nếu `REF-100` chưa trả kết quả chắc chắn, giữ trạng thái “đang xác minh”. Đối chiếu bằng mã giao dịch trước khi tạo một lệnh khác. Không ghi thêm một khoản hoàn chỉ vì người dùng bấm lại.

Đây là ngoại lệ tài chính. Nó không tạo thêm `POST-501` và không làm mất lịch sử quyết định phân loại.

## 9. Điều chỉnh sau khi đã ghi nhận

Một sự kiện đã hoàn tất cần còn truy vết được, kể cả khi về sau có quyết định thay thế. Bài sử dụng nguyên tắc thiết kế giả lập: lưu sự kiện mới có tham chiếu thay thế hoặc đảo ghi sổ; không ghi đè nhãn của sự kiện lịch sử.

Ví dụ nguồn có thẩm quyền cấp `DEC-90/v1`, xác định rõ nó thay thế `DEC-88/v1` cho đúng phạm vi `RET-2405/rev2/RET-L1`. Nguồn này cũng cấp nhãn mới, còn bài học không giải thích nhãn đó.

Chuỗi dữ liệu cần thể hiện:

1. `POST-501` đã ghi theo `DEC-88/v1` tại thời điểm ban đầu.
2. Bản ghi điều chỉnh sổ `REV-501` dẫn tới `POST-501` và quyết định cho phép điều chỉnh.
3. Bản ghi mới `POST-502` dẫn tới `DEC-90/v1`.
4. Màn hình hiện tại phân biệt được bản ghi còn hiệu lực và bản ghi đã được thay thế.
5. Báo cáo lịch sử vẫn dựng lại được trạng thái tại từng mốc.

Chuỗi này chỉ nói về các bản ghi trong sổ hành chính. Không có hành động bên ngoài sổ nào được mô tả hoặc suy ra từ tên sự kiện.

Nếu quyết định thay thế chỉ liên quan đến nhãn, chứng từ tài chính giữ nguyên. Nếu có quyết định tài chính mới, lưu và đối chiếu theo nhánh tài chính riêng; không dùng chênh lệch nhãn để tự tính tiền.

## 10. Các màn hình và báo cáo cần phân biệt

### 10.1. Màn hình tác nghiệp

Người ghi sổ cần thấy trên cùng một khung đối chiếu:

- Phiếu, dòng và phiên bản đang mở.
- Quyết định và phiên bản mà tác vụ sẽ sử dụng.
- Nhãn đầu vào ở chế độ chỉ đọc.
- Mã sự kiện đã tồn tại nếu có.
- Thông báo cụ thể khi thiếu chứng từ hoặc lệch phiên bản.

Nút xác nhận ghi sổ không được đồng thời mang nghĩa phê duyệt hoàn tiền. Nhãn nút và thông báo kết quả phải nói đúng tác vụ vừa hoàn thành.

### 10.2. Báo cáo theo dõi tồn đọng hồ sơ

“Tồn đọng” trong báo cáo này là hồ sơ hành chính chưa xong, được nhóm theo:

| Nhóm theo dõi | Câu hỏi cần trả lời |
|---|---|
| Chờ quyết định đầu vào | Thiếu mã, phiên bản hay bản phê duyệt nào? |
| Chờ làm rõ xung đột | Hai chứng từ nào đang không khớp? |
| Đã ghi nhận, chưa đối chiếu | Thiếu tham chiếu hoặc xác nhận nào? |
| Chờ điều chỉnh tài chính | Đã có quyết định tài chính riêng chưa? |
| Chờ xác nhận hoàn tiền | Đang chờ kết quả của mã giao dịch nào? |
| Có khoản còn phải thu | Bên nào còn phải trả và số liệu lấy từ phiên bản nào? |

Không gộp các nhóm trên thành một tỷ lệ “đã xử lý” mà không có định nghĩa. Trong ca mẫu, sau khi hoàn tiền, hồ sơ có thể hoàn tất đối chiếu nhưng vẫn còn **300.000** phải thu.

### 10.3. Báo cáo lịch sử

Báo cáo lịch sử cần phân biệt thời điểm phê duyệt, thời điểm ghi nhận và thời điểm nhận phản hồi. Khi thứ tự các mốc khác nhau, người kiểm tra vẫn nhìn được bản nào được dùng cho sự kiện nào.

Bản xuất thông thường chỉ cần mã hồ sơ, mã chứng từ, phiên bản, trạng thái và số tiền đúng phạm vi người xem. Quyền đọc nội dung liên quan không được mở rộng chỉ vì một người có quyền xuất báo cáo.

## 11. Câu hỏi phân tích cho một buổi làm rõ nghiệp vụ

Các câu hỏi dưới đây chỉ nhằm làm rõ hợp đồng dữ liệu và thẩm quyền hành chính:

1. Nguồn nào cấp mã quyết định và phiên bản; hệ thống nhận bằng tham chiếu nào?
2. Quyết định áp dụng ở cấp phiếu hay cấp dòng; có chốt phiên bản yêu cầu không?
3. Khi có hai quyết định cho cùng phạm vi, đầu vào nào xác nhận quan hệ thay thế?
4. Ai được ghi sổ; ai được xem lại bản phê duyệt; hai quyền đó có tách nhau không?
5. Mã sự kiện nào được dùng khi người dùng gửi lại sau mất kết nối?
6. Phân biệt “đã ghi nhận” với “đã gửi thông báo” ở đâu?
7. Quyết định tài chính có định danh, phiên bản và người xác nhận riêng không?
8. Mỗi số tiền thuộc trách nhiệm của bên nào; đã thu, chờ hoàn và còn phải thu được thể hiện ra sao?
9. Nếu hồ sơ người bệnh có liên kết mới, chứng từ cũ được truy vết bằng tham chiếu nào?
10. Người đối chiếu cần bằng chứng gì để xác nhận xong mà không xóa lịch sử?

Không dùng buổi làm rõ này để xây tiêu chí lựa chọn nhãn. Nếu đầu vào phân loại còn thiếu, việc cần ghi nhận là một khoảng trống dữ liệu từ nguồn có thẩm quyền.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `PAT-2405` làm khóa duy nhất của sự kiện | Nhầm chủ thể với đơn vị chứng từ; các lượt và phiếu khác nhau bị gộp | Dùng phạm vi phiếu, phiên bản, dòng và quyết định; giữ mã người bệnh ở vai trò liên kết |
| Điền mặc định `CAT-A` khi thiếu nhãn hoặc bộ mã | Biến khoảng trống dữ liệu thành quyết định không được cấp | Giữ trạng thái chờ làm rõ; chỉ ghi khi nguồn đã cung cấp đủ nhãn và phiên bản bộ mã |
| Chỉ chống trùng bằng mã lần gọi | Lần gửi lại đổi mã kỹ thuật sẽ tạo thêm bản ghi cho cùng sự kiện | Kiểm tra thêm phạm vi nghiệp vụ; cùng nội dung trả kết quả cũ, khác nội dung tạo xung đột |
| Cho phép ghi vì người dùng xem được bản quyết định | Gộp quyền đọc với quyền thay đổi; người chỉ được đối chiếu cũng có thể ghi sổ | Kiểm tra quyền ghi của người dùng tại thời điểm xác nhận; từ chối thì không tạo sự kiện nghiệp vụ |
| Hiển thị “đã hoàn tiền” ngay khi tạo `POST-501` | Một cờ trạng thái che lấp ba nhánh chứng từ độc lập | Hiển thị riêng trạng thái ghi nhãn, điều chỉnh và hoàn; chỉ đổi nhánh hoàn khi có xác nhận giao dịch |
| Sửa `RES-2405/v1` thành `v2` trong nhật ký cũ | Muốn báo cáo trông khớp hiện tại nhưng làm sai nguồn gốc sự kiện | Giữ phiên bản đã dùng; thêm quan hệ phiên bản mới và quyết định điều chỉnh nếu được cấp |
| Trừ 100.000 khỏi tiền nhận ngay khi `FIN-31/v1` được duyệt | Nhầm nghĩa vụ chờ hoàn với dòng tiền đã xảy ra; báo cáo tiền mặt sai mốc | Trước xác nhận hoàn: đã nhận 700.000, chờ hoàn 100.000; sau xác nhận mới có tiền ròng 600.000 |

## Bài thực hành

Các bài độc lập; không cộng dữ kiện hay số tiền giữa các bài. Chỉ thiết kế bản ghi, trạng thái và đối chiếu dữ liệu; không giải thích ý nghĩa của các nhãn `CAT`.

### Bài tập 1: nhận diện liên kết và đầu vào còn thiếu

Dữ kiện giả lập: `PAT-801`, `APT-801`, `ENC-801`, `ORD-801`, `RES-801/v1` lần lượt là hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả. Phiếu `RET-801/rev2/L1` dẫn tới dòng gốc `LINE-801`. Quyết định `DEC-801/v1` áp dụng đúng phiếu và dòng trên, có `APR-801` và nhãn `CAT-A`, nhưng chưa có phiên bản bộ mã. Người thao tác chỉ có quyền đọc.

Yêu cầu đầu ra:

1. Lập bảng năm đối tượng liên kết với đúng mã; nêu cặp tham chiếu trực tiếp giữa phiếu và quyết định.
2. Chỉ ra hai điều kiện ngăn tác vụ ghi sổ dù quyết định đã có nhãn.
3. Viết một phản hồi hành chính nêu rõ thiếu dữ liệu nào và quyền nào, không tự điền mã còn thiếu.

### Bài tập 2: phiên bản và gửi lại

Dữ kiện:

- `RET-701/rev4`, dòng `RET-L2`, là phiên bản đang được đề nghị ghi nhận.
- `DEC-701/v1` áp dụng cho `rev3`, nhãn `CAT-A`.
- `DEC-702/v1` áp dụng cho `rev4`, nhãn `CAT-C`, có đầy đủ tham chiếu phê duyệt.
- Một sự kiện sử dụng `DEC-702/v1` đã được ghi thành `POST-702` nhưng màn hình chưa nhận phản hồi.
- Dòng gốc là `LINE-702`, bộ mã là `CAT-DICT-12`, bản phê duyệt là `APR-702`; người ghi có quyền phù hợp. Lần gửi lại có cùng phạm vi phiếu, dòng và quyết định.

Yêu cầu:

1. Chỉ ra quyết định nào không tương ứng với phiên bản yêu cầu và vì sao.
2. Mô tả phản hồi của hệ thống khi nhận lại cùng sự kiện của `POST-702`.
3. Liệt kê các tham chiếu tối thiểu để chứng minh không có lần ghi trùng.
4. Nêu cách phản hồi nếu lần gửi lại dùng cùng khóa nhưng đổi nhãn. Không xác định nhãn nào nên được cấp.

### Bài tập 3: trách nhiệm tài chính riêng

Ca này độc lập với ca xuyên suốt, không cộng các số tiền giữa hai ca.

- Giá trị gốc: **900.000**.
- Người bệnh chịu và đã trả: **300.000**.
- Bên bảo hiểm chịu: **600.000**, đã nhận **200.000**.
- Quyết định tài chính riêng duyệt điều chỉnh **180.000**: giảm phần người bệnh **60.000**, giảm phần bên bảo hiểm **120.000**.
- Dữ kiện phê duyệt yêu cầu hoàn cho người bệnh **60.000**, phần **120.000** giảm khoản còn phải thu của bên bảo hiểm.
- Ghi nhận nhãn đã hoàn tất; giao dịch hoàn tiền mới ở trạng thái chờ xác nhận.

Yêu cầu:

1. Tính trách nhiệm còn lại của mỗi bên và tổng giá trị sau điều chỉnh.
2. Tách số đã nhận, số chờ hoàn và số còn phải thu ở mốc hiện tại.
3. Tính tiền ròng sau khi giao dịch hoàn tiền được xác nhận thành công.
4. Viết một câu trạng thái không khiến người đọc hiểu lầm rằng ghi nhận nhãn đã đồng nghĩa hoàn tiền.

### Bài tập 4: tổng hợp lịch sử, quyền và thông báo

Dữ kiện độc lập:

- `RET-904/rev1/L1`, dòng gốc `LINE-904`, đã có `POST-904` theo `DEC-904/v1`, nhãn `CAT-A`, bộ mã `CAT-DICT-20`.
- Nguồn có thẩm quyền cấp sẵn `DEC-905/v1`, `APR-905`, cho đúng phạm vi trên, ghi rõ thay thế `DEC-904/v1` và cho phép điều chỉnh bản ghi `POST-904`. Nhãn mới được cấp nguyên trạng là `CAT-C`, cùng phiên bản bộ mã; không có quyết định tài chính mới.
- Người `U-904` có quyền ghi điều chỉnh sổ. Sau khi ghi, thông báo đến hệ thống liên quan vẫn `PENDING`.
- Sự kiện cũ dẫn tới `RES-904/v1`; nguồn kết quả độc lập đã công bố `RES-904/v2`. Người `R-904` chỉ được xem mã, phiên bản và trạng thái để đối chiếu, không được xem nội dung kết quả.

Yêu cầu đầu ra:

1. Vẽ chuỗi bản ghi dùng mã `REV-904` và `POST-905`, nêu tham chiếu quyết định và bản ghi lịch sử cần giữ.
2. Lập bảng trạng thái sau ghi cho nhánh phân loại, thông báo và tài chính; giải thích việc gửi lại thông báo có tạo thêm bản ghi nhãn không.
3. Chọn các cột cho bản xuất của `R-904`, giữ được dấu vết kết quả mà không lộ nội dung ngoài quyền.
4. Viết bốn tiêu chí Given–When–Then: thay thế hợp lệ, gửi lại cùng sự kiện, thông báo chậm và xuất báo cáo theo quyền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài tập 1**

| Đối tượng | Mã |
|---|---|
| Hồ sơ người bệnh | `PAT-801` |
| Lịch hẹn | `APT-801` |
| Lượt khám | `ENC-801` |
| Chỉ định | `ORD-801` |
| Kết quả và phiên bản | `RES-801/v1` |

Phiếu `RET-801/rev2/L1` dẫn tới `LINE-801`; `DEC-801/v1` và `APR-801` dẫn đúng phạm vi phiếu đó. Hai điều kiện chưa đạt là thiếu phiên bản bộ mã và người dùng không có quyền ghi. Phản hồi có thể là: “Chưa ghi nhận: cần nguồn quyết định bổ sung phiên bản bộ mã; tài khoản hiện tại chỉ có quyền đọc.” Không tạo `POST` và không mặc định phiên bản bộ mã vì không có đầu vào xác nhận.

**Bài tập 2**

1. `DEC-701/v1` áp dụng `rev3` nên không tương ứng với `rev4`; không sửa nó thành `rev4`. `DEC-702/v1` mới khớp dữ kiện được cấp.
2. Khi cùng sự kiện và cùng nội dung được gửi lại, trả `POST-702`. Không tạo lần ghi thứ hai vì lần trước đã lưu thành công.
3. Bằng chứng gồm `RET-701/rev4/RET-L2`, `LINE-702`, `DEC-702/v1`, `APR-702`, `CAT-C`, `CAT-DICT-12`, khóa sự kiện và dấu kiểm nội dung đã lưu, cùng `POST-702` và dấu vết người ghi. Đối chiếu cả phạm vi nghiệp vụ để phát hiện gửi lại qua mã gọi khác.
4. Cùng khóa nhưng nhãn khác phải báo xung đột, giữ nguyên `POST-702` và ghi dấu vết lần gửi bị từ chối. Bài không cho phép hệ thống tự chọn nhãn từ hai nội dung mâu thuẫn.

**Bài tập 3**

- Sau điều chỉnh: người bệnh chịu `300.000 - 60.000 = 240.000`; bảo hiểm chịu `600.000 - 120.000 = 480.000`; tổng `720.000`, khớp `900.000 - 180.000`.
- Trước xác nhận hoàn: đã nhận `300.000 + 200.000 = 500.000`; chờ hoàn người bệnh `60.000`; còn phải thu bảo hiểm `480.000 - 200.000 = 280.000`. Đối chiếu mốc này: `500.000 - 60.000 + 280.000 = 720.000`.
- Khi xác nhận hoàn thành công: tiền ròng `500.000 - 60.000 = 440.000`; cộng khoản phải thu `280.000` bằng `720.000`. Không phát sinh hoàn cho bảo hiểm vì đầu vào chỉ giảm khoản phải thu.
- Câu trạng thái: “Đã ghi nhãn và điều chỉnh tài chính; 60.000 chờ xác nhận hoàn cho người bệnh, bảo hiểm còn phải thu 280.000.” Câu này tách được dữ liệu đã ghi với dòng tiền chưa được xác nhận.

**Bài tập 4**

1. Giữ `POST-904 -> DEC-904/v1 -> CAT-A`, với tham chiếu kết quả lịch sử `RES-904/v1`. Thêm `REV-904` có `reversal_of_ref=POST-904` và dẫn `DEC-905/v1`, `APR-905`; thêm `POST-905 -> DEC-905/v1 -> CAT-C`, dẫn đúng `RET-904/rev1/L1`, `LINE-904`, `CAT-DICT-20`. Quan hệ thay thế nối bản mới với bản cũ; bản cũ vẫn dựng lại được. Đây chỉ là chuỗi sự kiện sổ giả lập.
2. Trạng thái phân loại: `POST-905` hiện hành, `POST-904` đã được thay thế; thông báo: `PENDING`; tài chính: không thay đổi do không có quyết định mới. Gửi lại thông báo giữ nguyên các mã ghi sổ, bởi gửi tin không phải một quyết định đầu vào mới.
3. Bản xuất có thể gồm mã phiếu/dòng/phiên bản, mã sự kiện, mã quyết định/phiên bản, quan hệ thay thế, trạng thái, tham chiếu `RES-904/v1` đã dùng và quan hệ tới `RES-904/v2`. Không xuất nội dung kết quả hoặc ghi chú người bệnh. Chỉ mã và quan hệ phiên bản đã đủ mục đích đối chiếu của `R-904`.
4. Bốn tiêu chí minh họa:
   - Given `DEC-905/v1` và `APR-905` áp dụng đúng phạm vi, `U-904` có quyền; When xác nhận điều chỉnh; Then lưu `REV-904`, `POST-905`, giữ `POST-904` và không tự đổi tài chính.
   - Given sự kiện thay thế đã lưu; When nhận lại cùng sự kiện, cùng nội dung; Then trả các mã đã lưu, không thêm một cặp ghi sổ khác.
   - Given ghi sổ đã xong và thông báo `PENDING`; When gửi lại thông báo; Then chỉ cập nhật kết quả thông báo khi có xác nhận, không tái tạo `POST-905`.
   - Given `R-904` chỉ có quyền đọc mã/phiên bản/trạng thái; When xuất báo cáo; Then có chuỗi tham chiếu cho phép đối chiếu nhưng không có nội dung kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có đầy đủ mã phân loại nhưng chưa có phiên bản bộ mã vẫn chưa đủ để ghi nhận theo thiết kế của bài?
2. Một phiếu có hai dòng cùng liên kết tới một lượt khám có phải là cùng một sự kiện ghi sổ không? Vì sao?
3. Nhiều dòng nhật ký về cùng một lần thao tác có nhất thiết là nhiều lần ghi sổ nghiệp vụ không?
4. Khi `posting_state` hoàn tất còn `notification_state` chờ, có thể báo toàn bộ công nợ đã kết thúc không?
5. Vì sao một bản kết quả mới không cho phép viết lại tham chiếu phiên bản trong sự kiện trước?
6. “Hoàn tất đối chiếu hồ sơ” khác “đã thu đủ tiền” ở tiêu chí nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phiên bản bộ mã xác định bối cảnh của nhãn đầu vào. Thiếu nó thì không chứng minh được hệ thống đã ghi đúng tổ hợp dữ liệu được cấp; phải làm rõ, không tự mặc định.
2. Không. Lượt khám là liên kết chung, còn phạm vi sự kiện phải xác định được dòng, phiếu, phiên bản và quyết định; hai dòng có thể có đầu vào độc lập.
3. Không nhất thiết. Nhật ký có thể ghi cả lần gửi lại và kết quả kiểm tra; số sự kiện sổ phải đếm theo mã và phạm vi nghiệp vụ, không theo số dòng nhật ký. Một lần gửi lại hợp lệ không tạo thêm `POST`.
4. Không. Hai trạng thái này chỉ mô tả ghi sổ và việc thông báo. Công nợ còn phụ thuộc chứng từ tài chính, kết quả hoàn tiền và khoản chưa thu của từng bên.
5. Sự kiện trước phải chỉ ra dữ liệu mà nó thực sự dùng lúc đó. Lưu quan hệ tới bản mới giúp đối chiếu, còn sửa đè sẽ làm sai lịch sử và không chứng minh được nguồn của quyết định đã ghi.
6. Đối chiếu kiểm tra liên kết và số liệu nhất quán; thu đủ tiền đòi hỏi khoản phải thu đã được thanh toán. Trong ca mẫu, hồ sơ đối chiếu xong nhưng vẫn còn bảo hiểm phải trả 300.000.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định riêng hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và phiếu; không dùng một mã thay tất cả.
- [ ] Mỗi sự kiện dẫn đúng phiếu, dòng, dòng gốc và phiên bản được quyết định phê duyệt.
- [ ] Nhãn `CAT` và phiên bản bộ mã giữ nguyên đầu vào; thiếu hoặc mâu thuẫn thì có trạng thái chờ làm rõ.
- [ ] Quyền đọc và quyền ghi được kiểm tra riêng; ca người chỉ có quyền đọc không sinh `POST`.
- [ ] Gửi lại cùng nội dung trả mã cũ; cùng khóa khác nội dung bị chặn mà không sửa lịch sử.
- [ ] Phát hiện trùng nghiệp vụ dù mã gọi kỹ thuật thay đổi; có dấu vết cho lần gửi lại.
- [ ] Trạng thái ghi nhãn, thông báo, điều chỉnh tài chính và xác nhận hoàn tiền hiển thị độc lập.
- [ ] Bảng đối chiếu tách rõ số từng bên phải chịu, đã thu, chờ hoàn và còn phải thu tại cùng mốc.
- [ ] Chỉ giảm tiền thực nhận khi có xác nhận hoàn; các đẳng thức của ca mẫu và bài tập tiền đều khớp.
- [ ] Quyết định thay thế tạo chuỗi tham chiếu mới; bản ghi cũ và phiên bản kết quả đã dùng còn truy vết được.
- [ ] Bản xuất chỉ có mã, phiên bản, trạng thái và số liệu được phép; không lộ nội dung hồ sơ ngoài mục đích đối chiếu.
- [ ] Toàn bài chỉ dùng mô hình quyết định, nhãn không diễn giải và sổ giả lập; nguồn tham khảo chỉ phục vụ metadata, không suy ra thao tác bên ngoài sổ.

## 12. Tóm tắt

Điểm trung tâm của bài là **ghi nhận trung thực một quyết định đã được cấp sẵn cho đúng phạm vi chứng từ**. Hệ thống giữ nguyên nhãn đầu vào, kiểm soát phiên bản, phát hiện ghi trùng và bảo toàn dấu vết. Khi thiếu hoặc xung đột đầu vào, hệ thống chờ làm rõ thay vì tự chọn nhãn.

Phân loại sổ, điều chỉnh viện phí, hoàn tiền và đối chiếu là các kết quả có liên kết nhưng độc lập về chứng từ. Một thiết kế rõ ràng phải cho thấy quyết định nào được dùng, bản nào còn hiệu lực, bên nào chịu số tiền nào và còn bước xác nhận nào chưa hoàn tất.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây chỉ được dùng để tra cứu **metadata của hồ sơ, phiên bản và nhật ký**. Bộ trường, trạng thái, mã `CAT`, số tiền và tiêu chí nghiệm thu trong bài là thiết kế giả lập riêng, không phải một hồ sơ FHIR hợp chuẩn hay quy định chuyên môn.

1. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu metadata về nguồn gốc, tác nhân, hoạt động và tham chiếu tới phiên bản hồ sơ để phân tích dấu vết của quyết định đầu vào.
2. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu cấu trúc metadata của sự kiện nhật ký, gồm tác nhân, đối tượng liên quan và kết quả; không đồng nhất một dòng nhật ký với một lần ghi sổ nghiệp vụ.
3. [HL7 FHIR R4 — Resource Metadata](https://hl7.org/fhir/R4/resource.html#Meta): tra cứu `versionId`, `lastUpdated`, `source` và sự phân biệt các loại phiên bản; phục vụ thiết kế tham chiếu phiên bản, không suy ra ý nghĩa của nhãn phân loại.

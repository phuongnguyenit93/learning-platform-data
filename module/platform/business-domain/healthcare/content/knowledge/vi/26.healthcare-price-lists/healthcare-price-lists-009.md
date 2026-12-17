# Bảo toàn đơn giá gốc khi điều chỉnh dịch vụ đã thu tiền

> **Trọng tâm bài học:** Thiết kế điều chỉnh dịch vụ đã thu bằng ảnh chụp giá đã chốt, dòng điều chỉnh có tham chiếu và đối chiếu riêng từng bên chịu phí. **Nguyên tắc cốt lõi:** Giữ nguyên căn cứ của dòng gốc; quyết định giảm nghĩa vụ chỉ làm thay đổi sổ phí, còn sổ tiền chỉ ghi nhận hoàn khi có xác nhận phù hợp.

## Mục tiêu học tập

- Chỉ ra những dữ liệu phải được đóng băng khi chốt giá một dòng dịch vụ.
- Phân biệt giảm nghĩa vụ thanh toán với thực hiện hoàn tiền.
- Tính được khoản giảm, phần từng bên chịu và số tiền cần đối chiếu mà không dùng lại giá danh mục mới.
- Mô tả luồng phê duyệt, phân quyền và lưu vết khi điều chỉnh một dịch vụ đã thu tiền.
- Viết tiêu chí kiểm thử cho thay giá danh mục, hoàn một phần, gửi lặp yêu cầu và điều chỉnh sai đối tượng.

## 1. Vấn đề nghiệp vụ cần giải quyết

Danh mục giá có thể thay đổi sau ngày người bệnh thanh toán. Khi một dịch vụ cần giảm số lượng, hủy một phần hoặc thay thế bằng dịch vụ khác, cơ sở không được để thao tác điều chỉnh vô tình lấy giá hiện hành rồi ghi đè lên giá của giao dịch cũ. Nếu làm vậy, chứng từ ban đầu, khoản đã thu, phần mỗi bên chịu và khoản hoàn sẽ không còn giải thích được với nhau.

Bảo toàn đơn giá gốc nghĩa là giữ lại **đơn giá và căn cứ giá đã được chốt cho dòng dịch vụ gốc**, đồng thời phản ánh thay đổi bằng những bản ghi điều chỉnh có tham chiếu. Nó không có nghĩa là cấm sửa sai hoặc cấm thay đổi giá cho dịch vụ mới. Điểm cần bảo toàn là khả năng tái dựng: trước điều chỉnh đã ghi nhận gì, ai cho phép thay đổi, thay đổi bao nhiêu và tiền đã đi đến trạng thái nào.

> **Phạm vi:** Bài học phân tích vận hành của cơ sở y tế, không hướng dẫn chẩn đoán, điều trị hoặc quyết định có nên thực hiện một dịch vụ. Toàn bộ mã, thời điểm, số tiền, bên thanh toán và tỷ lệ dưới đây là giả lập để kiểm thử phần mềm. Chúng không phải giá thực tế, quy định bảo hiểm, quy định pháp luật hay tư vấn tài chính. Các sổ trong bài là mô hình học tập, không phát sinh giao dịch thật.

## 2. Phân biệt các đối tượng trước khi thiết kế điều chỉnh

| Đối tượng | Vai trò trong bài toán | Không được hiểu thay cho |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện người liên quan đến dịch vụ và chứng từ | Một hóa đơn hoặc một lần thanh toán |
| Lịch hẹn | Dự kiến thời gian, tài nguyên và nhu cầu phục vụ | Bằng chứng dịch vụ đã được thực hiện hoặc đã thu tiền |
| Lượt khám | Ngữ cảnh vận hành của một lần tiếp nhận | Toàn bộ lịch sử tài chính của người bệnh |
| Chỉ định/yêu cầu dịch vụ | Mô tả dịch vụ được yêu cầu và trạng thái xử lý | Một bản ghi tiền đã thu |
| Kết quả | Sản phẩm thông tin gắn với dịch vụ, có thể có phiên bản | Lệnh tự động hoàn tiền hoặc thay đổi giá |
| Dòng tính phí | Chốt khối lượng, đơn giá, căn cứ giá và số tiền cho một phạm vi dịch vụ | Mục danh mục luôn phản ánh giá mới nhất |
| Phân bổ bên chịu phí | Xác định số tiền thuộc trách nhiệm của mỗi bên | Tiền thực tế đã nhận từ từng bên |
| Bản ghi thu/hoàn | Theo dõi tiền đã được xác nhận thu hoặc hoàn | Số tiền dịch vụ được duyệt sau điều chỉnh |

Một lần sửa kết quả không tự động làm phát sinh giảm phí. Một lần gộp hồ sơ trùng cũng không tự động cho phép tính giá lại. Hệ thống phải chuyển những tình huống này đến đúng luồng xác minh, có người chịu trách nhiệm quyết định nghiệp vụ tài chính theo chính sách được cấu hình cho tình huống giả lập.

## 3. “Giá gốc” là một ảnh chụp giao dịch, không chỉ là một con số

### 3.1. Ba lớp dữ liệu phải tách biệt

1. **Danh mục giá:** có mã dịch vụ, phiên bản, phạm vi áp dụng, đơn vị tính, thời điểm hiệu lực và trạng thái phê duyệt. Giá của phiên bản mới phục vụ những lần chốt giá mới thỏa điều kiện.
2. **Dòng tính phí đã chốt:** lưu ảnh chụp giá được áp dụng, cùng phiên bản danh mục và căn cứ lựa chọn. Dòng này vẫn giải thích được kể cả khi danh mục đã có phiên bản tiếp theo.
3. **Dòng điều chỉnh:** ghi tác động tăng hoặc giảm, tham chiếu đến dòng gốc, số lượng bị tác động, lý do và quyết định phê duyệt. Nó không xóa dòng gốc.

Chỉ lưu `price_list_id` rồi mỗi lần xem lại đều tra giá hiện tại là không đủ. Một mã danh mục có thể có nhiều phiên bản. Ngay cả khi hệ thống có lịch sử danh mục, dòng giao dịch vẫn cần lưu đủ căn cứ để không phụ thuộc vào một phép tra cứu thay đổi theo thời gian.

### 3.2. Bộ dữ liệu tối thiểu của ảnh chụp giá

| Nhóm | Dữ liệu ví dụ | Mục đích |
|---|---|---|
| Định danh | `charge_line_id`, `service_order_id`, `encounter_id` | Tránh điều chỉnh nhầm dòng hoặc nhầm lượt |
| Danh mục | `service_code`, `price_list_version`, `pricing_rule_version` | Giải thích nguồn giá |
| Giá và khối lượng | Đơn giá gốc, đơn vị tính, số lượng gốc, tiền tệ | Tính lại được số tiền ban đầu |
| Thành phần giá | Các khoản giảm, phụ phí hoặc thành phần khác nếu có | Không bỏ sót phần cấu thành khi điều chỉnh |
| Phân bổ | Phiên bản quy tắc phân bổ và số tiền từng bên | Đối chiếu đúng người chịu phí |
| Thời gian | Lúc chốt giá, lúc ghi nhận, thời điểm áp dụng được chọn | Phân biệt hiệu lực nghiệp vụ với thời điểm thao tác |
| Kiểm soát | Người chốt, căn cứ chấp thuận, phiên bản dòng | Truy tìm trách nhiệm và phát hiện cập nhật đồng thời |

Không dùng thời điểm bấm nút hoàn làm căn cứ mặc định để tra lại giá. Cũng không mặc định ngày đặt lịch luôn là ngày quyết định giá: thời điểm quyết định giá là một quy tắc nghiệp vụ phải được xác định và lưu lại cho dòng gốc. Bài này giả định giá đã được chốt hợp lệ tại lúc tiếp nhận, trước khi thu tiền.

### 3.3. Những gì được đổi và những gì phải giữ

- **Giữ nguyên:** đơn giá gốc, số lượng gốc, thành tiền gốc, ảnh chụp quy tắc gốc, mã giao dịch thu đã xác nhận và lịch sử các quyết định.
- **Bổ sung:** đề nghị điều chỉnh, quyết định duyệt/từ chối, dòng giảm hoặc tăng được phép, phân bổ điều chỉnh, yêu cầu hoàn và kết quả hoàn.
- **Được cập nhật dưới kiểm soát:** trạng thái xử lý của đề nghị hoặc yêu cầu hoàn, với lịch sử chuyển trạng thái; không dùng trạng thái mới để che mất quyết định hoặc kết quả trước.
- **Được tính lại để hiển thị:** số lượng còn được tính phí, tổng phí sau điều chỉnh và số dư cần xử lý. Các giá trị này phải suy ra được từ bản gốc cộng các điều chỉnh đã có hiệu lực.

Một màn hình có thể hiển thị “còn 2 đơn vị”, nhưng dữ liệu đối chiếu vẫn phải thấy dòng gốc 3 đơn vị và dòng giảm 1 đơn vị. Không đổi số lượng gốc thành 2 rồi xóa dấu vết của đơn vị bị hủy.

## 4. Phân loại tình huống trước khi tính khoản điều chỉnh

| Tình huống | Cách xử lý trong mô hình bài học | Căn cứ giá |
|---|---|---|
| Hủy một phần khối lượng chưa thực hiện, đủ điều kiện theo chính sách giả lập | Giảm phần đủ điều kiện và tạo nghĩa vụ hoàn nếu tiền đã thu vượt nghĩa vụ còn lại | Giá và thành phần của dòng gốc |
| Hủy toàn bộ dòng đủ điều kiện | Đảo phần giá trị còn có thể đảo, không vượt phần gốc chưa bị điều chỉnh | Ảnh chụp của dòng gốc |
| Bổ sung một dịch vụ độc lập sau đó | Tạo yêu cầu và dòng tính phí mới, qua quy trình chấp thuận riêng | Quy tắc áp dụng cho giao dịch mới |
| Thay dịch vụ A bằng dịch vụ B | Ghi nhận xử lý A và tạo mới B thành hai việc có liên kết | Giá gốc của A; giá được chốt riêng cho B |
| Phát hiện chốt nhầm giá ban đầu | Mở quy trình sửa sai được phê duyệt; dùng bút ghi đảo/điều chỉnh và dòng thay thế nếu cần | Căn cứ đúng được xác minh, không sửa lịch sử âm thầm |
| Chỉ sửa nội dung hoặc phiên bản kết quả | Không tự phát sinh thay đổi tiền; chuyển đánh giá riêng nếu có yêu cầu tài chính | Không áp giá mới chỉ vì kết quả đổi |
| Gộp hồ sơ người bệnh trùng | Giữ nguồn gốc chứng từ, cập nhật liên kết nhận diện có duyệt và lưu vết | Không tính lại giá vì đổi hồ sơ quy chiếu |

“Đã thu tiền” không chứng minh mọi yêu cầu hủy đều hợp lệ. Trước khi giảm phí, phải kiểm tra trạng thái thực hiện, phạm vi được phép hủy và quyết định của người có thẩm quyền. Khi chưa rõ, giữ yêu cầu ở trạng thái chờ xác minh, không tự giảm hoặc hoàn tiền.

## 5. Tính số tiền mà không ghi đè giá gốc

### 5.1. Quy ước của ví dụ đơn giản

Ví dụ chính không có giảm giá, phụ phí, thuế hoặc quy đổi tiền tệ. Tiền được biểu diễn bằng số nguyên VND giả lập. Quy ước dấu ở **sổ phí** là: ghi nhận nghĩa vụ mang dấu dương, giảm nghĩa vụ mang dấu âm. Ở **sổ tiền**, thu và hoàn được lưu riêng bằng số tiền dương cùng loại nghiệp vụ. Không cộng nhầm hai sổ như thể chúng cùng biểu diễn một đại lượng.

Khi mọi đơn vị của dòng có cùng đơn giá và không có thành phần khác:

```text
Phí gốc = số lượng gốc × đơn giá gốc
Mức giảm được duyệt = số lượng được giảm × đơn giá gốc
Phí sau điều chỉnh = phí gốc + tổng tác động phí đã duyệt
Khối lượng còn được tính phí = số lượng gốc − tổng khối lượng đã giảm có hiệu lực
```

Đối với dòng có nhiều mức giá hoặc thành phần theo từng đơn vị, phải chỉ rõ những đơn vị/phần giá trị nào bị điều chỉnh; không lấy một đơn giá bình quân mới để thay cho căn cứ gốc.

### 5.2. Không đồng nhất phí được giảm với tiền được hoàn

Xét riêng từng bên chịu phí, tại thời điểm đối chiếu:

```text
Trách nhiệm sau điều chỉnh
  = trách nhiệm gốc + tổng phân bổ điều chỉnh đã duyệt

Tiền thu ròng đã xác nhận
  = tổng tiền thu xác nhận − tổng tiền hoàn xác nhận

Số dư đối chiếu
  = trách nhiệm sau điều chỉnh − tiền thu ròng đã xác nhận
```

- Số dư dương: còn một khoản phải thu cần đối chiếu.
- Số dư âm: có tiền thu vượt trách nhiệm hiện tại cần xử lý theo luồng hoàn/bù trừ được phê duyệt.
- Số dư bằng không: phí và tiền của bên đó khớp tại thời điểm kiểm tra.

Đây là quy ước sổ vận hành của bài học, không phải hướng dẫn ghi sổ kế toán. Khoản hoàn đang chờ chưa làm giảm tiền đã thu xác nhận. Nó được theo dõi thành một yêu cầu/nghĩa vụ xử lý riêng. Nếu một phần phí chưa thu, giảm phí có thể chỉ làm giảm khoản phải thu chứ không tạo ra cùng một lượng tiền cần hoàn.

### 5.3. Khi có giảm giá và làm tròn

Không thể luôn hoàn `số lượng × đơn giá niêm yết` nếu ban đầu có giảm giá hoặc các thành phần khác. Bản thiết kế phải lưu:

- Phần giá trị gốc được phân bổ cho từng đơn vị hoặc một quy tắc phân bổ đã chốt.
- Phiên bản chính sách điều chỉnh các khoản giảm/phụ phí.
- Độ chính xác, thứ tự tính và cách giao phần dư làm tròn.
- Phần giá trị còn có thể giảm sau các lần điều chỉnh trước.

Chẳng hạn một khoản giảm cố định cho cả dòng không tự nhiên biến thành khoản giảm trên mỗi đơn vị. Muốn hoàn một phần phải có quy tắc phân bổ được duyệt, thay vì tự chia lại ở thời điểm hoàn. Tổng các phần sau làm tròn phải khớp tổng đã chốt; lần giảm cuối không được vượt số tiền còn có thể đảo. Không tự lấy quy tắc giảm giá hoặc làm tròn mới của danh mục hiện tại áp ngược vào dòng cũ.

## 6. Sản phẩm mẫu: giá mới xuất hiện trước khi hủy một phần

### 6.1. Dữ kiện được chốt

Cơ sở giả lập `CS-SIM` tiếp nhận người bệnh giả `NB-SIM-026`. Hồ sơ `HS-026`, lịch hẹn `LH-026`, lượt tiếp nhận `LK-026` và yêu cầu dịch vụ `YC-026` là các đối tượng riêng có liên kết.

Dịch vụ `DV-A` trong bài chỉ là một mã hạng mục mô phỏng khối lượng phục vụ, không mô tả can thiệp lâm sàng. Quy trình giả lập cho phép hủy phần khối lượng chưa thực hiện sau khi xác minh và phê duyệt.

| Dữ kiện | Giá trị giả lập |
|---|---:|
| Dòng tính phí | `CP-026` |
| Phiên bản giá đã chốt | `BG-A-V1` |
| Số lượng gốc | 3 đơn vị |
| Đơn giá gốc | 300.000 VND/đơn vị |
| Thành tiền gốc | 900.000 VND |
| Phần người bệnh chịu | 40% = 360.000 VND |
| Phần bên chi trả mô phỏng `BCT-SIM` chịu | 60% = 540.000 VND |
| Tiền đã thu xác nhận từ người bệnh | 360.000 VND |
| Tiền đã thu xác nhận từ `BCT-SIM` | 540.000 VND |
| Phiên bản danh mục xuất hiện sau đó | `BG-A-V2`: 330.000 VND/đơn vị |

Tỷ lệ 40/60 là thỏa thuận giả lập, không đại diện cho quyền lợi bảo hiểm thực tế. Cả hai bên đã thanh toán đủ trong nhánh chính này. Hai khoản thu phải có định danh và nguồn riêng, không gộp thành một khoản thu vô danh.

Sau khi `BG-A-V2` có hiệu lực, bộ phận vận hành xác nhận 1 đơn vị của `YC-026` chưa được thực hiện và đủ điều kiện hủy trong tình huống học tập. Người có thẩm quyền duyệt giảm 1 đơn vị. Hai đơn vị còn lại giữ nguyên căn cứ của `CP-026`.

### 6.2. Tính mức giảm và phân bổ

```text
Mức giảm phí = 1 × 300.000 = 300.000 VND
Phí còn lại = 900.000 − 300.000 = 600.000 VND

Giảm trách nhiệm người bệnh = 300.000 × 40% = 120.000 VND
Giảm trách nhiệm BCT-SIM = 300.000 × 60% = 180.000 VND

Trách nhiệm còn lại của người bệnh = 360.000 − 120.000 = 240.000 VND
Trách nhiệm còn lại của BCT-SIM = 540.000 − 180.000 = 360.000 VND
```

Không dùng 330.000 VND để tính giảm dòng cũ. Nếu lấy giá mới làm khoản giảm, tổng sẽ thành 570.000 VND; sai lệch 30.000 VND không thể giải thích bằng khối lượng 2 đơn vị còn lại ở giá gốc.

### 6.3. Sổ phí có phiên bản và quan hệ nguồn gốc

| ID bản ghi | Loại | Tham chiếu | Số lượng tác động | Tác động phí | Người bệnh | BCT-SIM |
|---|---|---|---:|---:|---:|---:|
| `PHI-001` | Ghi nhận gốc | `CP-026`, `BG-A-V1` | +3 | +900.000 | +360.000 | +540.000 |
| `PHI-002` | Giảm đã duyệt | `PHI-001`, `DC-026` | −1 | −300.000 | −120.000 | −180.000 |
| **Tổng hiệu lực** | | | **2** | **600.000** | **240.000** | **360.000** |

`PHI-001` không bị đổi thành 600.000. `PHI-002` bổ sung lý do giảm, phạm vi khối lượng, người đề nghị, người duyệt và phiên bản dữ liệu được duyệt. Cả hai cùng tồn tại để đối chiếu.

Ảnh chụp dữ liệu dưới đây minh họa một mô hình logic; không phải cấu trúc bắt buộc của mọi hệ thống:

```json
{
  "chargeLineId": "CP-026",
  "chargeRevision": 1,
  "balanceRevisionBefore": 1,
  "balanceRevisionAfter": 2,
  "pricingSnapshot": {
    "priceListVersion": "BG-A-V1",
    "unitPriceVnd": 300000,
    "originalQuantity": 3,
    "originalAmountVnd": 900000,
    "allocationRuleVersion": "PB-SIM-V1"
  },
  "adjustment": {
    "id": "DC-026",
    "decisionVersion": 1,
    "originalFeeEntryId": "PHI-001",
    "expectedBalanceRevision": 1,
    "quantityDelta": -1,
    "amountDeltaVnd": -300000,
    "allocationDeltaVnd": {
      "NB-SIM-026": -120000,
      "BCT-SIM": -180000
    },
    "decision": "APPROVED",
    "reasonCode": "SIM_UNUSED_UNIT_CANCELLED",
    "idempotencyKey": "SIM-DC-026-APPROVE-1"
  }
}
```

`chargeRevision` trong ví dụ là phiên bản của dòng nguồn được lưu cố định. Phiên bản tổng hợp số dư được quản lý riêng: lệnh yêu cầu `expectedBalanceRevision = 1`, ghi thành công thì số dư chuyển từ phiên bản 1 sang 2; lệnh mới phải đối chiếu với phiên bản 2. Đây là kiểm soát cập nhật đồng thời, không phải thay giá trong ảnh chụp gốc. Các mã người đề nghị, người duyệt và mốc thời gian đầy đủ được lưu trong hồ sơ quyết định, không cần đưa thông tin nhạy cảm lên mọi màn hình.

### 6.4. Sổ tiền và trạng thái hoàn

Ngay sau khi duyệt giảm nhưng trước khi hoàn:

| Bên | Trách nhiệm sau giảm | Đã thu ròng xác nhận | Số dư đối chiếu |
|---|---:|---:|---:|
| Người bệnh | 240.000 | 360.000 | −120.000 |
| BCT-SIM | 360.000 | 540.000 | −180.000 |
| **Tổng** | **600.000** | **900.000** | **−300.000** |

Hệ thống tạo hai yêu cầu hoàn có nguồn gốc từ `DC-026`. Chưa được coi chúng là tiền đã hoàn chỉ vì quyết định giảm phí đã duyệt.

Sau khi cả hai khoản hoàn đã có kết quả xác nhận, sổ tiền có thể biểu diễn:

| ID | Loại | Bên nguồn/nhận | Số tiền dương | Liên kết |
|---|---|---|---:|---|
| `THU-01` | Thu xác nhận | Người bệnh | 360.000 | `CP-026` |
| `THU-02` | Thu xác nhận | BCT-SIM | 540.000 | `CP-026` |
| `HOAN-01` | Hoàn xác nhận | Người bệnh | 120.000 | `DC-026`, `THU-01` |
| `HOAN-02` | Hoàn xác nhận | BCT-SIM | 180.000 | `DC-026`, `THU-02` |

Đối chiếu cuối:

```text
Tổng phí sau điều chỉnh = 900.000 − 300.000 = 600.000
Tiền thu ròng = 900.000 − (120.000 + 180.000) = 600.000
Người bệnh: 360.000 − 120.000 = 240.000
BCT-SIM: 540.000 − 180.000 = 360.000
Khoản phải thu còn lại = 0; khoản hoàn chờ = 0
```

Không ghi thêm một dòng giảm phí −300.000 khi nhận kết quả hoàn. Dòng giảm phí đã phát sinh ở bước duyệt `DC-026`; kết quả hoàn chỉ cập nhật sổ tiền và trạng thái thực hiện nghĩa vụ hoàn.

### 6.5. Nhánh riêng: bên chi trả chưa thanh toán đủ

Xét **một ca kiểm thử thay thế**, không cộng dồn vào nhánh đã thu đủ ở trên. Dữ kiện giữ nguyên, riêng `BCT-SIM` mới chuyển 300.000 VND trên nghĩa vụ gốc 540.000 VND.

Sau giảm, trách nhiệm của bên này còn 360.000 VND và tiền đã thu là 300.000 VND. Hệ thống còn phải thu 60.000 VND, **không** tạo hoàn 180.000 VND cho bên này. Khoản giảm 180.000 VND đã làm giảm phải thu từ 240.000 xuống 60.000 VND.

Người bệnh vẫn đã nộp 360.000 VND và có trách nhiệm còn lại 240.000 VND, nên có khoản cần hoàn 120.000 VND. Sau khi hoàn cho người bệnh, tiền thu ròng của ca thay thế là 540.000 VND; cộng phải thu còn lại 60.000 VND thì khớp phí 600.000 VND.

### 6.6. Nhánh riêng: phát sinh dịch vụ mới

Nếu sau việc giảm có một yêu cầu bổ sung dịch vụ độc lập đủ điều kiện lấy giá `BG-A-V2`, dòng mới có thể được chốt 330.000 VND cho 1 đơn vị, sau khi thông báo và chấp thuận theo luồng mô phỏng. Đó là dòng mới, không phải lý do sửa 300.000 thành 330.000 trên `CP-026`.

Phải trình bày rõ phần giảm dòng cũ và phần tăng dòng mới, kể cả khi màn hình có thêm một số tiền chênh lệch tổng hợp. Người kiểm tra vẫn cần truy ngược được cả hai quyết định, nguồn tiền và bên chịu phí. Không tự động thu thêm hoặc bù trừ chỉ vì phép trừ giữa hai dòng cho ra một số dương.

### 6.7. Giải thích lựa chọn thiết kế và đầu ra nghiệm thu

| Điểm thiết kế | Vì sao chọn | Bằng chứng kiểm tra trong sản phẩm mẫu |
|---|---|---|
| Ảnh chụp gốc và điều chỉnh là hai bản ghi | Giữ giải thích cho lần thu 900.000 dù danh mục mới đã tăng giá | `PHI-001` vẫn +900.000; `PHI-002` là −300.000, dẫn về `DC-026` và `BG-A-V1` |
| Đối chiếu riêng phí, phân bổ và tiền từng bên | Giảm trách nhiệm chưa chứng minh đã hoàn; bên chưa trả đủ có thể vẫn còn phải thu | Nhánh chính hoàn 120.000/180.000 sau xác nhận; nhánh 6.5 chỉ hoàn người bệnh 120.000 và còn phải thu bên chi trả 60.000 |
| Phiên bản số dư tách khỏi ảnh chụp bất biến | Phát hiện lệnh đến muộn mà không cần sửa dòng gốc | Lệnh mới mang phiên bản cũ phải tính lại; gửi lại cùng `DC-026` đã thành công chỉ trả kết quả đã có |
| Phân quyền quyết định và xác nhận tiền | Không cho một thao tác đổi giá tự tạo bằng chứng hoàn | Có người duyệt điều chỉnh và bằng chứng hoàn riêng, không cần mở quyền đọc kết quả chuyên môn |

Đầu ra hoàn chỉnh gồm ảnh chụp giá và quyết định ở 6.3, sổ phí có phân bổ, sổ tiền sau xác nhận ở 6.4 và bộ tiêu chí chấp nhận ở 9.2. Nhánh 6.5 là ca thay thế, không gộp số tiền vào nhánh chính; nhánh 6.6 chỉ tạo dòng mới sau chấp thuận riêng. Nếu bằng chứng hủy hoặc nguồn tiền chưa rõ, đầu ra là hồ sơ chờ xác minh có lý do, không phải một khoản giảm/hoàn tự động.

## 7. Luồng xử lý và các điểm chặn

```mermaid
flowchart TD
    A["Đề nghị điều chỉnh dòng đã thu"] --> B["Đọc ảnh chụp giá và số dư hiện tại"]
    B --> C{"Đúng đối tượng và còn phần được điều chỉnh?"}
    C -- Không --> X["Từ chối hoặc chuyển xác minh, lưu lý do"]
    C -- Có --> D["Kiểm tra trạng thái dịch vụ và bằng chứng"]
    D --> E["Tính tác động phí và phân bổ theo căn cứ gốc"]
    E --> F{"Người có thẩm quyền phê duyệt?"}
    F -- Không --> Y["Chờ hoặc từ chối, chưa ghi giảm hiệu lực"]
    F -- Có --> G["Kiểm tra lại phiên bản và ghi điều chỉnh một lần"]
    G --> H["Đối chiếu riêng từng bên"]
    H --> I{"Có tiền thu vượt trách nhiệm?"}
    I -- Không --> J["Cập nhật phải thu và kết thúc nhánh phí"]
    I -- Có --> K["Tạo yêu cầu hoàn theo nguồn tiền được xác minh"]
    K --> L["Theo dõi kết quả hoàn, không ghi nhận sớm"]
    L --> M["Đối chiếu phí, tiền và hồ sơ quyết định"]
```

### 7.1. Trước phê duyệt

- Xác minh hồ sơ, lượt, yêu cầu dịch vụ và dòng phí có liên kết đúng; không chỉ tìm bằng tên người bệnh.
- Kiểm tra có điều chỉnh đang chờ nào cùng chiếm phần khối lượng hoặc giá trị đó không.
- Xác minh phần khối lượng đề nghị giảm có đủ điều kiện trong chính sách giả lập. Nếu đã thực hiện một phần, chỉ người có thẩm quyền mới quyết định phạm vi được giảm; hệ thống không suy đoán từ việc thiếu kết quả.
- Cho người duyệt xem giá gốc, giá danh mục hiện tại nếu cần tham khảo, tổng đã điều chỉnh, khoản sẽ giảm và tác động từng bên. Hai giá phải được ghi nhãn rõ.
- Tách ý kiến đề nghị và quyết định duyệt. Bản nháp không được ảnh hưởng tổng phí hiệu lực.

### 7.2. Khi ghi điều chỉnh

Ghi tác động phí, phân bổ từng bên và quan hệ nguồn gốc như một đơn vị nhất quán. Không để trạng thái “đã duyệt giảm” tồn tại mà thiếu dòng phí hoặc thiếu phân bổ.

Kiểm tra lại số dư và phiên bản tại lúc ghi, vì một yêu cầu khác có thể đã được duyệt sau khi màn hình tính thử được mở. Nếu phiên bản đã đổi, buộc tính lại và xin phê duyệt lại khi nội dung quyết định thay đổi; không âm thầm dùng số liệu cũ.

Khóa nghiệp vụ chống lặp phải gắn với quyết định cụ thể, không chỉ với mã người bệnh. Gửi lại cùng quyết định đã ghi thành công phải trả về kết quả cũ, không tạo `PHI-003` có cùng tác động.

### 7.3. Khi thực hiện hoàn

Quyền duyệt giảm phí và quyền xác nhận hoàn là hai quyền khác nhau. Người làm hoàn cần đủ dữ liệu nhận diện nguồn tiền và người/bên được nhận, nhưng không cần xem toàn bộ nội dung kết quả chuyên môn.

Yêu cầu hoàn có thể đi qua các trạng thái `DRAFT → APPROVED → PROCESSING → CONFIRMED` hoặc nhánh `FAILED/CANCELLED`. `CONFIRMED` đòi hỏi bằng chứng xác nhận phù hợp với kênh thanh toán giả lập. Khi đang `PROCESSING` hoặc chưa biết kết quả, kiểm tra và đối chiếu trước khi thử lại; không tạo một khoản hoàn mới chỉ vì giao diện báo chờ lâu.

Nếu hoàn thất bại, dòng giảm phí đã duyệt vẫn tồn tại và số tiền cần hoàn vẫn phải được theo dõi. Không phục hồi phí gốc chỉ để làm cho màn hình hết chênh lệch tiền.

## 8. Phân quyền và lưu vết tối thiểu

| Vai trò nghiệp vụ | Được làm trong mô hình | Giới hạn cần kiểm tra |
|---|---|---|
| Quản trị danh mục | Tạo và trình duyệt phiên bản giá mới | Không sửa trực tiếp giá giao dịch đã chốt |
| Bộ phận vận hành dịch vụ | Xác minh tình trạng thực hiện, đề nghị giảm | Không tự xác nhận tiền đã hoàn |
| Người duyệt điều chỉnh | Duyệt phạm vi và tác động phí trong thẩm quyền | Không xóa dấu vết bản gốc; không tự duyệt nếu chính sách cấm |
| Thu ngân/bộ phận thanh toán | Xử lý yêu cầu hoàn hợp lệ, đối chiếu kết quả | Không đổi tỷ lệ chịu phí hoặc giá gốc để khớp tiền |
| Kiểm soát/đối soát | Xem chuỗi phí, phân bổ, thu và hoàn được cấp quyền | Không cần quyền xem kết quả chuyên môn không liên quan |
| Người bệnh/bên chi trả | Xem thông tin thuộc phạm vi được phép | Không xem thông tin người bệnh khác hay dữ liệu nội bộ ngoài quyền |

Nhật ký cần trả lời được: ai làm, bằng vai trò nào, trên dòng nào, từ trạng thái nào sang trạng thái nào, dùng phiên bản nào, lý do gì, có người duyệt nào và liên quan khoản thu/hoàn nào. Nếu sửa nhầm chính điều chỉnh, tạo quyết định đảo có tham chiếu rồi lập điều chỉnh đúng; không sửa giá trị một bản ghi đã có hiệu lực để xóa lỗi.

Hồ sơ gộp trùng phải giữ cả định danh nguồn và liên kết đến hồ sơ quy chiếu hiện hành. Không mất quan hệ giữa khoản thu ban đầu và người/bên đã thanh toán khi gộp hồ sơ. Quyền xem chuỗi nguồn gốc vẫn phải tuân theo phạm vi được cấp, không mặc định mở rộng quyền vì hai hồ sơ vừa được liên kết.

## 9. Các bất biến và tiêu chí chấp nhận

### 9.1. Bất biến của dữ liệu

1. Ảnh chụp giá gốc không đổi sau khi một điều chỉnh được duyệt.
2. Tổng phân bổ tác động cho các bên bằng tác động phí của cùng quyết định.
3. Tổng số lượng giảm hiệu lực không vượt số lượng đủ điều kiện còn lại của dòng.
4. Tổng giá trị giảm không vượt phần giá trị còn được giảm theo phạm vi đang xét; sửa sai có phát sinh tăng được phân loại riêng.
5. Tiền hoàn xác nhận không vượt phần được phép hoàn từ nguồn tiền đã xác minh, sau khi trừ các khoản hoàn đã xác nhận và giữ chỗ đang xử lý.
6. Cùng một quyết định không được ghi hiệu lực hai lần.
7. Bản ghi phí, bản ghi tiền và trạng thái dịch vụ có liên kết nhưng không thay thế lẫn nhau.
8. Một kết quả sửa đổi hoặc một lần đổi hồ sơ nhận diện không tự làm thay đổi giá đã chốt.

### 9.2. Tiêu chí chấp nhận cho ca chính

- **Giá mới không hồi tố:** Khi `BG-A-V2` đã có hiệu lực, duyệt hủy 1 đơn vị của `CP-026` vẫn tạo giảm 300.000 VND; trường `unitPriceVnd` của ảnh chụp gốc vẫn là 300.000.
- **Phân bổ khớp:** Dòng giảm 300.000 có phân bổ người bệnh giảm 120.000, bên chi trả giảm 180.000; tổng phân bổ bằng 300.000.
- **Không ghi sớm:** Khi khoản hoàn còn `PROCESSING`, tổng tiền hoàn xác nhận chưa tăng; số tiền thu vượt trách nhiệm vẫn hiển thị để theo dõi.
- **Không ghi đôi:** Gửi lại duyệt `DC-026` với cùng khóa chống lặp trả cùng kết quả; chỉ có một tác động phí −300.000.
- **Không vượt phần còn lại:** Sau khi đã giảm 1/3 đơn vị, đề nghị giảm thêm 3 đơn vị bị chặn vì chỉ còn tối đa 2 đơn vị trước khi xét các điều kiện khác.
- **Xung đột phải tính lại:** Hai người mở cùng số dư và cùng đề nghị giảm phần cuối; người ghi sau không được duyệt dựa trên phiên bản đã cũ.
- **Đóng đối chiếu có căn cứ:** Chỉ khi hai khoản hoàn được xác nhận mới kết luận ca chính có thu ròng 600.000 và không còn khoản hoàn chờ.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả | Cách sửa |
|---|---|---|
| Tra giá hiện tại lúc hoàn | Mức giảm lệch giá đã thu | Dùng ảnh chụp và phần giá trị còn lại: ca chính giảm 300.000, không giảm 330.000 theo danh mục mới |
| Đổi số lượng gốc từ 3 thành 2 | Mất giải thích vì sao từng thu 900.000 | Giữ dòng gốc, thêm dòng giảm −1 |
| Hoàn toàn bộ khoản giảm cho người bệnh | Sai phần người bệnh và bên chi trả | Đối chiếu từng nguồn: ca chính lập yêu cầu 120.000 cho người bệnh và 180.000 cho bên chi trả, không hoàn 300.000 cho một bên |
| Coi chấp thuận giảm là tiền đã hoàn | Báo cáo tiền sai, bỏ quên khoản hoàn chưa xong | Sau duyệt giữ khoản hoàn ở trạng thái chờ; chỉ giảm thu ròng khi có xác nhận hoàn hợp lệ |
| Giảm phí lần nữa lúc nhận kết quả hoàn | Phí bị giảm hai lần | Khi xác nhận `HOAN-01`, chỉ ghi hoàn 120.000 vào sổ tiền; không thêm dòng phí sau `PHI-002` |
| Giảm đúng tiền nhưng gắn nhầm lượt | Báo cáo người bệnh và doanh thu sai đối tượng | Kiểm tra chuỗi định danh, không chỉ số tiền |
| Mất kết quả phản hồi rồi gửi lệnh hoàn mới | Nguy cơ hoàn trùng | Dùng định danh yêu cầu, kiểm tra trạng thái, đối chiếu trước thử lại |
| Cho quản trị giá sửa mọi dòng đã thu | Lịch sử giao dịch bị thay theo danh mục | Từ chối sửa ảnh chụp từ vai trò quản trị giá; yêu cầu mở đề nghị điều chỉnh qua người có quyền duyệt |
| Đổi người chịu phí bằng cách xóa phân bổ cũ | Không tái dựng được trách nhiệm trước đó | Ghi cặp điều chỉnh phân bổ có duyệt, dù tổng phí không đổi |
| Cho hủy vì chưa thấy kết quả | Bỏ qua dịch vụ đã thực hiện hoặc dữ liệu cập nhật chậm | Xác minh trạng thái và bằng chứng, chuyển ngoại lệ khi chưa rõ |

## Bài thực hành

### Bài 1. Giảm một phần ở giá đã chốt

Một dòng giả lập có 4 đơn vị, giá gốc 125.000 VND/đơn vị, không có khoản giảm hay phụ phí. Người bệnh chịu 30%, bên chi trả mô phỏng chịu 70%; cả hai đã thanh toán đủ. Danh mục mới là 140.000 VND/đơn vị. Có quyết định hợp lệ giảm 2 đơn vị chưa thực hiện.

Hãy xác định mức giảm phí, trách nhiệm còn lại, khoản cần hoàn cho từng bên và những dữ liệu gốc không được sửa. Nêu điều kiện để kết luận hoàn tất đối chiếu.

### Bài 2. Không còn đủ khối lượng để giảm

Dòng gốc có 5 đơn vị ở giá 80.000 VND/đơn vị. Trước đó đã có hai điều chỉnh hiệu lực, mỗi điều chỉnh giảm 1 đơn vị. Một đề nghị mới muốn giảm 4 đơn vị; một đề nghị khác đồng thời muốn giảm 2 đơn vị.

Hãy xác định phần còn lại trước khi xử lý đề nghị mới, yêu cầu nào phải bị chặn ngay và lý do phải kiểm tra phiên bản khi ghi. Không mặc định mọi khối lượng còn lại đều đủ điều kiện hủy.

### Bài 3. Giảm trách nhiệm không đồng nghĩa hoàn tiền

Một ca độc lập có 4 đơn vị ở giá gốc 125.000 VND/đơn vị, không giảm giá hay phụ phí. Người bệnh chịu 30%, bên chi trả mô phỏng chịu 70%. Người bệnh đã nộp 150.000 VND, bên chi trả mới nộp 100.000 VND. Danh mục mới là 140.000 VND/đơn vị; quyết định hợp lệ giảm 2 đơn vị chưa thực hiện theo căn cứ giá gốc.

Hãy tính số phải thu hoặc khoản cần hoàn của mỗi bên sau điều chỉnh. Tách rõ số dư ngay sau duyệt và trạng thái sau khi khoản hoàn hợp lệ đã được xác nhận.

### Bài 4. Thiết kế kiểm soát cạnh tranh và phản hồi hoàn đến muộn

Dòng giả lập `CP-X` có 2 đơn vị định danh `U1`, `U2`, giá đã chốt 200.000 VND/đơn vị, không phụ phí/giảm giá. Người bệnh chịu 100% và đã nộp đủ 400.000 VND. `U1` đã thực hiện; chỉ `U2` được xác minh đủ điều kiện hủy. Hai đề nghị `DX-1`, `DX-2` cùng nhắm `U2` và cùng đọc phiên bản số dư 7. `DX-1` đã ghi giảm 200.000, chuyển phiên bản số dư lên 8 và tạo yêu cầu hoàn `RX-1` đang `PROCESSING`. Sau đó có ba sự kiện: gửi lại đúng `DX-1` với cùng khóa chống lặp, gửi `DX-2` với phiên bản 7, rồi nhận hai lần cùng một phản hồi xác nhận thành công của `RX-1`. Mọi mã và phản hồi đều mô phỏng.

Lập bảng kết quả cho ba loại sự kiện trên, chỉ rõ số bản ghi phí/tiền được thêm và số dư trước/sau xác nhận hoàn. Viết hai tiêu chí Given–When–Then: một cho chống điều chỉnh trùng cùng đơn vị, một cho giới hạn quyền của người xử lý hoàn không cần đọc nội dung kết quả chuyên môn. Không tạo hoặc gửi lệnh thanh toán thật.

### Gợi ý tự đối chiếu

<details>
<summary>Xem số liệu và lập luận tham khảo</summary>

**Bài 1:** Phí gốc 500.000; giảm 250.000; phí còn lại 250.000. Người bệnh từ 150.000 còn 75.000, nên cần hoàn 75.000. Bên chi trả từ 350.000 còn 175.000, nên cần hoàn 175.000. Giữ giá 125.000, số lượng gốc 4, thành tiền gốc 500.000 và phiên bản giá/phân bổ gốc. Chỉ kết luận tiền khớp khi các khoản hoàn đã được xác nhận, không còn giao dịch chờ hoặc chênh lệch cần xử lý; giá 140.000 không dùng để giảm dòng cũ.

**Bài 2:** Còn 3 đơn vị chưa bị giảm, trước khi kiểm tra tính đủ điều kiện hủy. Đề nghị giảm 4 bị chặn vì vượt phần còn lại. Đề nghị giảm 2 chỉ có thể tiếp tục xác minh và phê duyệt; không tự coi là hợp lệ chỉ vì không vượt số lượng. Khi ghi phải đọc lại phiên bản/số dư để không dùng số liệu trước một quyết định khác đã có hiệu lực.

**Bài 3:** Phí còn lại 250.000, người bệnh chịu 75.000 và bên chi trả chịu 175.000. Ngay sau duyệt, người bệnh thu vượt 75.000; bên chi trả còn phải nộp 75.000. Không hoàn 175.000 cho bên chi trả vì họ chưa thanh toán đủ. Khi hoàn người bệnh 75.000 đã xác nhận, tiền thu ròng cả ca là 175.000; cộng phải thu 75.000 thì khớp phí 250.000. Khoản phải thu chưa biến thành tiền đã thu.

**Bài 4:** Chỉ có một lần giảm 200.000 cho `U2`, vì hai đề nghị không đại diện hai phần khối lượng độc lập. Kết quả mong đợi:

| Sự kiện | Xử lý | Ghi nhận mới |
|---|---|---|
| Gửi lại cùng `DX-1` và khóa chống lặp | Trả quyết định đã thành công, không xét như một đề nghị mới | Không thêm dòng phí hoặc yêu cầu hoàn |
| Gửi `DX-2` với phiên bản 7 | Chặn phiên bản cũ; khi đọc lại thấy `U2` đã giảm, không còn phần hợp lệ cho đề nghị này | Không thêm dòng phí; không hoàn cho `U1` để thay thế |
| Hai phản hồi cùng xác nhận `RX-1` | Kiểm tra định danh và bằng chứng mô phỏng; ghi xác nhận một lần, phản hồi lặp không tạo tác động mới | Chỉ một bản ghi hoàn xác nhận 200.000; không giảm phí lần nữa |

Trước xác nhận: phí còn 200.000; thu ròng xác nhận 400.000; số dư −200.000 và hoàn chờ 200.000. Sau xác nhận một lần: thu ròng 200.000; số dư 0 và hoàn chờ 0. Không tăng phiên bản số dư lần nữa chỉ vì nhận lại cùng một sự kiện đã xử lý.

- **Given** `U2` đã có giảm hiệu lực của `DX-1`, **When** đề nghị khác muốn giảm tiếp chính `U2`, **Then** không ghi tác động mới và lưu lý do từ chối, dù người gửi có yêu cầu tính lại phiên bản.
- **Given** vai trò xử lý hoàn chỉ được xem quyết định duyệt, nguồn thu và thông tin nhận tiền cần thiết, **When** vai trò đó yêu cầu đọc nội dung kết quả chuyên môn ngoài phạm vi, **Then** từ chối quyền đọc và lưu sự kiện kiểm soát; đối chiếu hoàn vẫn dựa vào dữ liệu được cấp quyền.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao chỉ lưu mã danh mục giá mà không lưu ảnh chụp giá của dòng đã thu là chưa đủ?
2. Vì sao phải tách quyết định giảm phí khỏi xác nhận tiền hoàn?
3. Trong ca chính, 30.000 VND sai lệch sẽ xuất hiện như thế nào nếu dùng giá danh mục mới?
4. Nếu gộp hồ sơ người bệnh trùng sau khi thu tiền, những quan hệ nguồn gốc nào phải giữ?
5. Khi yêu cầu hoàn chưa rõ thành công hay thất bại, vì sao không nên tạo một yêu cầu mới ngay?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Mã danh mục có thể dẫn tới phiên bản hoặc quy tắc mới. Ảnh chụp giữ căn cứ đã được chốt và cho phép tái dựng giao dịch cũ.
2. Giảm phí làm thay đổi nghĩa vụ; tiền chỉ thay đổi khi hoàn được xác nhận. Hai việc có thể xảy ra khác thời điểm và có trạng thái lỗi khác nhau.
3. Dùng 330.000 thay vì 300.000 để giảm làm phí còn lại thành 570.000 thay vì 600.000, trong khi 2 đơn vị còn lại vẫn phải đối chiếu với giá gốc 300.000.
4. Giữ dòng phí, chỉ định/yêu cầu, lượt, định danh hồ sơ nguồn, bên đã thanh toán, các khoản thu/hoàn và liên kết đến hồ sơ quy chiếu được duyệt; không tự tính giá lại.
5. Yêu cầu trước có thể đã được xử lý nhưng phản hồi chưa về. Phải tra trạng thái, đối chiếu theo định danh và bảo vệ chống lặp để tránh hoàn hai lần.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt hồ sơ, lịch hẹn, lượt, yêu cầu dịch vụ, kết quả, dòng phí và bản ghi tiền.
- [ ] Xác định rõ thời điểm chốt giá và lưu đủ phiên bản/căn cứ gốc.
- [ ] Không để giá danh mục mới ghi đè ảnh chụp của giao dịch đã thu.
- [ ] Tách dòng gốc, điều chỉnh phí, phân bổ và thực hiện thu/hoàn.
- [ ] Kiểm tra số lượng, giá trị còn được điều chỉnh và điều kiện nghiệp vụ.
- [ ] Đối chiếu riêng phần người bệnh và từng bên chi trả thực sự chịu.
- [ ] Phân biệt phải thu, thu vượt trách nhiệm và tiền hoàn đã xác nhận.
- [ ] Có người phê duyệt, phân quyền, lý do và lịch sử chuyển trạng thái.
- [ ] Có chống lặp, kiểm soát phiên bản và xử lý yêu cầu chưa rõ kết quả.
- [ ] Mọi ví dụ kiểm thử dùng dữ liệu giả lập; không biến quyết định vận hành thành hướng dẫn lâm sàng.

**Điểm cốt lõi:** Bảo toàn đơn giá gốc là bảo toàn lời giải thích của giao dịch. Giá mới dùng cho phạm vi mới theo quy tắc được chốt; thay đổi đối với dịch vụ đã thu phải đi qua một chuỗi điều chỉnh có nguồn gốc, được phê duyệt và đối chiếu riêng giữa phí, trách nhiệm từng bên và tiền thực nhận/thực hoàn.

## Tài liệu tham khảo

1. [HL7 FHIR R5 – ChargeItemDefinition](https://hl7.org/fhir/R5/chargeitemdefinition.html): Tra cứu quy tắc áp dụng giá, phiên bản nghiệp vụ `version`, thời gian hiệu lực và thành phần giá; phân biệt định nghĩa giá với lần ghi nhận dịch vụ cụ thể.
2. [HL7 FHIR R5 – Invoice](https://hl7.org/fhir/R5/invoice.html): Tra cứu dòng hóa đơn, liên kết hạng mục tính phí và `priceComponent` để phân tích cách trình bày căn cứ của tổng tiền.
3. [HL7 FHIR R5 – PaymentReconciliation](https://hl7.org/fhir/R5/paymentreconciliation.html): Tra cứu liên kết khoản thanh toán với hóa đơn, yêu cầu và điều chỉnh khi đối chiếu; phân biệt chấp thuận nghĩa vụ với bằng chứng tiền đã thanh toán.
4. [HL7 FHIR R5 – AuditEvent](https://hl7.org/fhir/R5/auditevent.html): Tra cứu ghi nhận chủ thể, đối tượng, thời điểm và ngữ cảnh sự kiện để kiểm tra quyền truy cập, quyết định điều chỉnh và thao tác đối soát.

Các nguồn trên là tài liệu mô hình trao đổi dữ liệu, không quy định đơn giá, tỷ lệ chi trả hay quyền hoàn của tình huống này. Ảnh chụp giá bất biến, sổ phí/sổ tiền, tên trường JSON, khóa chống lặp và luồng hoàn trong bài là lựa chọn thiết kế mô phỏng, không phải hồ sơ FHIR hoàn chỉnh hoặc yêu cầu pháp lý. Khi tích hợp thực tế cần đặc tả ánh xạ và quy tắc được thẩm định riêng.

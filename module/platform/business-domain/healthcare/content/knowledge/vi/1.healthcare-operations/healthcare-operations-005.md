# Tách trạng thái thực hiện dịch vụ khỏi trạng thái thu tiền

> **Trọng tâm bài học:** Theo dõi riêng tiến độ thực hiện, tình trạng kết quả và số tiền phải thu hoặc phải hoàn theo từng dòng dịch vụ, từng bên chịu tiền. **Nguyên tắc cốt lõi:** Sự kiện thu tiền, hoàn thành công việc và duyệt hồ sơ bảo hiểm không thay thế cho nhau; chỉ một sự kiện có đủ bằng chứng và thẩm quyền mới được cập nhật đúng trục của nó.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, lần thực hiện, kết quả và giao dịch tiền bằng mã định danh và liên kết nghiệp vụ.
- Thiết kế các chuyển trạng thái độc lập, chỉ rõ điều kiện bắt đầu, hủy, hoàn thành và điều chỉnh kết quả.
- Tính nghĩa vụ hiện hành, thu ròng, số còn phải thu và số còn phải hoàn cho từng dòng và từng bên chịu tiền.
- Kiểm chứng các ngoại lệ đặt trùng lịch, hợp nhất hồ sơ trùng, hủy dịch vụ đã thu tiền và sửa kết quả có lưu vết bằng dữ liệu giả lập.
- Xác định quyền thao tác, bằng chứng phê duyệt và dữ liệu đối chiếu để nghiệm thu màn hình cùng báo cáo.

## Vì sao không thể dùng một trạng thái chung?

Tại một cơ sở y tế, “dịch vụ đã xong” và “dịch vụ đã được thanh toán” trả lời hai câu hỏi khác nhau. Câu thứ nhất nói về công việc chuyên môn đã thực hiện; câu thứ hai nói về nghĩa vụ tài chính và khoản tiền thực sự được ghi nhận. Một dịch vụ có thể đã thu đủ nhưng chưa thực hiện, đã thực hiện nhưng còn chờ bên bảo hiểm thanh toán, hoặc đã hủy nhưng cơ sở vẫn đang giữ khoản tiền phải hoàn.

Nếu hệ thống gộp tất cả thành nhãn “hoàn tất”, nhân viên có thể cho rằng khoản tiền đã được xử lý chỉ vì công việc đã kết thúc. Ngược lại, thao tác thu tiền có thể vô tình đánh dấu đã cung cấp dịch vụ. Hậu quả là sai hàng đợi, khó hoàn tiền, sai công nợ và không giải thích được báo cáo khiếu nại.

Bài này tập trung vào phân tích nghiệp vụ vận hành y tế: xác định đối tượng, trạng thái, chuyển trạng thái, quyền thao tác và đối chiếu viện phí. Không đưa ra quy tắc chẩn đoán, điều trị hoặc kết luận chuyên môn. Các số tiền, điều kiện bảo hiểm và quy tắc vận hành bên dưới đều là dữ liệu giả lập để kiểm chứng thiết kế, không phải hướng dẫn áp dụng chính sách bảo hiểm thực tế.

Sau bài học, người học cần thiết kế được một luồng trong đó:

- Thu tiền không tự xác nhận đã cung cấp dịch vụ.
- Hoàn thành dịch vụ không tự xác nhận đã thu đủ tiền.
- Hủy dịch vụ không xóa giao dịch đã thu, cũng không tự tạo một khoản hoàn đã chi.
- Quyền lợi bảo hiểm, phần người bệnh chịu và phần bên bảo hiểm chịu được theo dõi riêng.
- Mọi điều chỉnh kết quả, nghĩa vụ trả tiền và giao dịch đều truy nguyên được.

## 1. Chọn đúng đối tượng trước khi đặt trạng thái

Các đối tượng sau có liên hệ nhưng không thay thế cho nhau:

| Đối tượng | Câu hỏi nghiệp vụ chính | Không được suy diễn thành |
|---|---|---|
| Hồ sơ người bệnh | Đây là người nào? Có hồ sơ trùng cần hợp nhất không? | Một lần đặt lịch hoặc một lần trả tiền |
| Lịch hẹn | Người bệnh dự kiến đến lúc nào, dùng tài nguyên nào? | Dịch vụ đã được thực hiện |
| Lượt khám | Lần tiếp nhận này thuộc đợt phục vụ nào? | Một phiếu thu duy nhất |
| Chỉ định | Dịch vụ nào được yêu cầu, ai yêu cầu, gắn với lượt nào? | Kết quả hoặc chứng từ thu tiền |
| Dòng chỉ định/dòng dịch vụ | Một khoản dịch vụ cụ thể, số lượng và đơn vị thực hiện là gì? | Toàn bộ trạng thái của lượt khám |
| Lần thực hiện | Đơn vị đã tiếp nhận và thực hiện công việc đến đâu? | Nghĩa vụ thanh toán đã được tất toán |
| Kết quả | Nội dung đầu ra nào đã được duyệt, ban hành hoặc điều chỉnh? | Bằng chứng đã thu tiền |
| Khoản phải thu | Ai chịu bao nhiêu tiền cho dịch vụ? | Khoản tiền đã nhận |
| Giao dịch thu, phân bổ, hoàn | Tiền đã đi vào, gắn cho khoản nào và đi ra bao nhiêu? | Tiến độ thực hiện dịch vụ |
| Yêu cầu thanh toán bảo hiểm | Hồ sơ đang được gửi, xét duyệt hay đối chiếu đến đâu? | Tiền đã về tài khoản cơ sở |

Một lượt khám có thể có nhiều chỉ định; một phiếu chỉ định có thể chứa nhiều dòng dịch vụ. Một phiếu thu có thể phân bổ cho nhiều dòng; một dòng có thể được thu nhiều lần và do nhiều bên trả. Vì vậy, đơn vị kiểm soát không nên chỉ là “trạng thái thanh toán của lượt khám”. Cần truy được tới dòng dịch vụ, bên chịu tiền và giao dịch phân bổ tương ứng.

Ví dụ: lượt `LK-501` có ba dòng. Dòng A đã thực hiện, dòng B đang thực hiện, dòng C đã hủy. Lượt khám không thể được tóm tắt đơn giản thành “đã thực hiện” mà bỏ mất hai dòng còn lại. Tương tự, nếu chỉ có dòng A đã thu đủ thì không thể kết luận toàn bộ lượt đã thu đủ.

Nếu một dòng có thể thực hiện nhiều lần, cần định nghĩa thêm các lần thực hiện con hoặc số lượng đã làm. Không dùng cờ “đã thực hiện” cho cả gói năm lần chỉ vì đã dùng lần đầu.

## 2. Các trục trạng thái độc lập nhưng có ràng buộc

“Tách trạng thái” không có nghĩa là các bộ phận vận hành không liên quan. Các trạng thái độc lập về ý nghĩa, nhưng chuyển trạng thái có thể có điều kiện phối hợp.

Để đối chiếu thuật ngữ, HL7 FHIR R4 phân biệt nhóm tài nguyên yêu cầu công việc với nhóm ghi nhận sự kiện đã xảy ra. Bài học vận dụng cách phân biệt này vào mô hình nghiệp vụ giả lập, không coi các nhãn trạng thái dưới đây là bộ mã FHIR bắt buộc hay quy định vận hành chung. Xem [HL7 FHIR R4 — Workflow](https://hl7.org/fhir/R4/workflow.html).

Ví dụ, cơ sở giả lập yêu cầu xác nhận điều kiện tài chính trước khi tiếp nhận một nhóm dịch vụ. Đây là điều kiện cho phép thực hiện, không phải định nghĩa của “đã thực hiện”. Khi được miễn thu trước hoặc có bảo lãnh hợp lệ, dịch vụ vẫn có thể tiếp nhận dù chưa thu đủ tiền.

### 2.1. Trục thực hiện dịch vụ

Một mô hình minh họa cho dịch vụ thực hiện một lần:

```mermaid
flowchart LR
    A["Đã chỉ định"] -->|Đơn vị nhận yêu cầu| B["Đã tiếp nhận"]
    B -->|Đủ điều kiện, xác nhận bắt đầu| C["Đang thực hiện"]
    C -->|Xác nhận đủ phạm vi| D["Đã thực hiện"]
    A -->|Hủy hợp lệ trước bắt đầu| E["Đã hủy"]
    B -->|Hủy hợp lệ trước bắt đầu| E
    C -->|Dừng, ghi nhận phần đã làm| F["Dừng có thực hiện một phần"]
```

| Trạng thái | Ý nghĩa nghiệp vụ | Bằng chứng tối thiểu |
|---|---|---|
| Đã chỉ định | Yêu cầu được ghi nhận, chưa xác nhận tiếp nhận tại đơn vị thực hiện | Mã dòng, lượt khám, người chỉ định, thời điểm |
| Đã tiếp nhận | Đơn vị thực hiện nhận yêu cầu, kiểm tra điều kiện phục vụ | Đơn vị, người tiếp nhận, thời điểm |
| Đang thực hiện | Công việc đã bắt đầu | Lần thực hiện, người xác nhận bắt đầu |
| Đã thực hiện | Công việc thuộc phạm vi dòng đã hoàn thành | Người xác nhận, thời điểm kết thúc, tham chiếu đầu ra nếu có |
| Đã hủy | Dòng chưa thực hiện đã được hủy hợp lệ | Lý do, người yêu cầu, người có quyền xác nhận |
| Dừng có thực hiện một phần | Công việc đã bắt đầu nhưng không hoàn thành toàn bộ | Phần đã làm, phần chưa làm, lý do và người phê duyệt cách xử lý |

Đây là mô hình mẫu, không phải danh mục trạng thái áp dụng cho mọi dịch vụ y tế. BA cần thống nhất với đơn vị vận hành thế nào là “bắt đầu”, “đã thực hiện” và khi nào được hủy. Đặc biệt, không biến “dừng sau khi đã làm một phần” thành “chưa hề thực hiện” để đơn giản hóa hoàn tiền.

Một dịch vụ đã thực hiện nhưng có sai sót không nhất thiết trở về “đã chỉ định”. Cần ghi nhận quy trình xử lý sai sót, sửa đầu ra hoặc thực hiện lại theo thẩm quyền, giữ lịch sử lần thực hiện ban đầu. Việc có thu thêm, không thu thêm hay giảm phí là một quyết định tài chính riêng có căn cứ.

### 2.2. Trục kết quả

Một dòng đã thực hiện có thể vẫn đang chờ kết quả được duyệt. Với dịch vụ có đầu ra dạng kết quả, có thể quản lý:

```text
CHƯA_CÓ → BẢN_NHÁP → CHỜ_DUYỆT → ĐÃ_BAN_HÀNH
                                      ↓
                             CÓ_PHIÊN_BẢN_ĐIỀU_CHỈNH
```

Cần định nghĩa quan hệ giữa “đã thực hiện” và “đã ban hành” cho từng nhóm dịch vụ. Nếu nghiệp vụ coi ban hành kết quả là điều kiện hoàn thành, hệ thống phải kiểm tra điều kiện đó; nếu không, hiển thị hai trạng thái riêng. Không suy ra kết quả đã được duyệt chỉ từ trạng thái hoàn thành thao tác kỹ thuật.

Ở mức tham chiếu trao đổi dữ liệu, [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html) mô tả báo cáo kết quả và liên kết tới yêu cầu, khác với giao dịch thu phí. Nguồn này dùng để phân biệt đối tượng dữ liệu, không dùng để diễn giải nội dung chuyên môn của kết quả.

Điều chỉnh kết quả phải tạo phiên bản có tham chiếu bản cũ, người sửa, người duyệt, lý do và thời điểm. Phiên bản cũ được giữ theo quyền truy cập, không ghi đè âm thầm. Điều chỉnh này không tự mở lại hóa đơn, hủy phiếu thu hoặc đổi số tiền bên bảo hiểm chịu.

### 2.3. Trục nghĩa vụ và thanh toán

Không nên biểu diễn toàn bộ tài chính bằng một cột nhập tay “chưa thu/đã thu”. Ít nhất cần phân biệt:

1. Nghĩa vụ trả tiền hiện hành: mỗi bên phải chịu bao nhiêu sau các điều chỉnh đã được duyệt.
2. Giao dịch thực tế: đã thu, đã phân bổ và đã hoàn bao nhiêu.
3. Tiền ứng trước chưa phân bổ: cơ sở đang giữ nhưng chưa gắn vào dòng dịch vụ nào.
4. Chênh lệch: còn phải thu hoặc còn phải hoàn bao nhiêu.
5. Tiến độ xử lý: yêu cầu hoàn đang chờ duyệt, đang chi hay đã chi; hồ sơ bảo hiểm đang ở bước nào.

Chứng từ tính phí, hóa đơn và chứng từ thu cũng không đồng nghĩa với nhau. Một chứng từ tính phí được lập chưa chứng minh đã nhận tiền. Tương tự, một phiếu thu đã ghi nhận chưa chứng minh mọi dòng được phân bổ đều đã thực hiện. Việc điều chỉnh chứng từ cần đi theo quy trình được cơ sở áp dụng; bài này không quy định yêu cầu pháp lý về hóa đơn.

## 3. Công thức đối chiếu theo từng bên chịu tiền

Để kiểm thử rõ ràng, dùng một mô hình đơn giản cho từng dòng dịch vụ `s` và từng bên chịu tiền `p`:

- `O(s,p)`: nghĩa vụ trả tiền hiện hành đã được xác nhận của bên `p`.
- `R(s,p)`: tổng tiền thu đã ghi sổ và phân bổ hợp lệ cho dòng, bên đó.
- `F(s,p)`: tổng tiền hoàn đã thực sự ghi sổ, gắn với các khoản phân bổ đó.
- `C(s,p) = R(s,p) - F(s,p)`: tiền thu ròng đã phân bổ.
- `D(s,p) = O(s,p) - C(s,p)`: chênh lệch cần xử lý.

Trong mô hình này, mọi khoản đều dùng cùng đơn vị tiền và cùng phạm vi đối chiếu. Dữ liệu ví dụ dùng VND, không có thuế, ngoại tệ hoặc phí hoàn riêng. Nếu có điều chuyển phân bổ giữa các dòng, phải thể hiện bằng cặp bút toán giảm/tăng phân bổ có liên kết; không cộng một khoản vào hai dòng.

| Điều kiện | Cách đọc |
|---|---|
| `O > 0`, `C = 0` | Chưa thu cho nghĩa vụ hiện hành |
| `0 < C < O` | Đã thu một phần, còn phải thu `D` |
| `C = O > 0` | Đã thu đủ cho bên và dòng đang xét |
| `C > O` | Có tiền thu thừa/còn phải hoàn `C - O` |
| `O = 0`, `C = 0` | Không còn nghĩa vụ và không giữ tiền ở dòng này |

Với `O = 0`, `C = 0`, nguyên nhân có thể là miễn phí, hủy trước thu hoặc đã hoàn hết. Do đó, nhãn “không còn nghĩa vụ” cần đi kèm lịch sử, không được biến tất cả thành “đã thanh toán”.

Một yêu cầu hoàn tiền đã duyệt nhưng chưa chi không được đưa vào `F`. Một thông báo thanh toán đang chờ xác nhận không được đưa vào `R`. Nếu một giao dịch bị ghi nhận nhầm rồi được đảo, phần đảo phải có tham chiếu giao dịch gốc và chỉ được tính một lần trong số hiệu lực. Không vừa xóa phiếu gốc vừa trừ thêm một lần hoàn.

### Ví dụ cơ bản: đã thu đủ nhưng chưa thực hiện

Dòng `DV-01` giá 800.000, người bệnh chịu toàn bộ, chưa có bên bảo hiểm tham gia.

| Mốc | Thực hiện | `O` | `R` | `F` | `C` | `D` |
|---|---|---:|---:|---:|---:|---:|
| Chỉ định | Đã chỉ định | 800.000 | 0 | 0 | 0 | 800.000 |
| Thu lần 1 | Đã chỉ định | 800.000 | 300.000 | 0 | 300.000 | 500.000 |
| Thu lần 2 | Đã chỉ định | 800.000 | 800.000 | 0 | 800.000 | 0 |
| Bắt đầu dịch vụ | Đang thực hiện | 800.000 | 800.000 | 0 | 800.000 | 0 |
| Kết thúc dịch vụ | Đã thực hiện | 800.000 | 800.000 | 0 | 800.000 | 0 |

Hai thao tác thu tiền đầu không làm thay đổi trục thực hiện. Hai thao tác thực hiện sau không tạo thêm phiếu thu.

Không cộng bù giữa các bên để che công nợ: người bệnh trả thừa 100.000 không có nghĩa bên bảo hiểm đã trả được 100.000. Việc chuyển khoản thu sang một nghĩa vụ khác phải có căn cứ, quyền và lịch sử riêng.

Khi tổng hợp nhiều dòng và nhiều bên, tính **tổng còn phải thu = tổng các `max(D(s,p), 0)`**, **tổng còn phải hoàn = tổng các `max(-D(s,p), 0)`** trong cùng phạm vi, cùng thời điểm. Không chỉ lấy `max(tổng D, 0)`: một dòng còn phải thu 600.000 và một dòng còn phải hoàn 300.000 phải hiển thị cả hai số, không rút thành “còn phải thu 300.000”. Tiền ứng trước chưa phân bổ được đối chiếu ở nhóm riêng, không tự cộng vào `R(s,p)`.

## 4. Bảng phối hợp trạng thái: trạng thái nào có thể cùng tồn tại?

| Thực hiện | Tài chính | Có thể hợp lệ? | Điều cần thể hiện |
|---|---|---|---|
| Đã chỉ định | Chưa thu | Có | Dòng còn chờ phục vụ; kiểm tra điều kiện thu trước nếu có |
| Đã chỉ định | Đã thu đủ | Có | Người bệnh đã trả trước, chưa nhận dịch vụ |
| Đang thực hiện | Chưa thu đủ | Có, nếu được phép phục vụ | Bảo lãnh hoặc ngoại lệ còn hiệu lực, phần nợ theo bên |
| Đã thực hiện | Còn phải thu | Có | Tách công việc đã xong khỏi công nợ |
| Đã thực hiện | Người bệnh thu đủ, bảo hiểm chưa trả | Có | Không gắn nhãn toàn bộ “đã thu đủ” |
| Đã hủy | Chưa thu | Có | Không còn nghĩa vụ nếu quyết định hủy cũng đã điều chỉnh phí |
| Đã hủy | Còn phải hoàn | Có | Đã giảm nghĩa vụ nhưng tiền hoàn chưa chi |
| Đã hủy | Đã hoàn hết | Có | Giữ chứng từ thu, điều chỉnh và hoàn gốc |
| Đã thực hiện | Kết quả có phiên bản điều chỉnh, tài chính không đổi | Có | Lịch sử kết quả và lý do điều chỉnh |
| Đã hủy | Có xác nhận thực hiện phát sinh sau hủy | Cần chặn hoặc xử lý xung đột | Không tự chọn một trạng thái và làm mất sự kiện còn lại |

Có thể hợp lệ không có nghĩa là mọi nhân viên đều được tạo trạng thái đó. Ví dụ “đã thực hiện, chưa thu” có thể chỉ xảy ra theo chính sách bảo lãnh đã được cơ sở phê duyệt. BA cần ghi rõ điều kiện và người có quyền, không mã hóa thành một ngoại lệ chung không kiểm soát.

## 5. Luồng hủy dịch vụ đã thu tiền

Hủy dịch vụ là điểm thường lộ rõ thiết kế bị gộp trạng thái. Giả sử dòng chưa bắt đầu, đã thu toàn bộ 800.000 và quy tắc giả lập cho phép hủy miễn phí:

```text
Yêu cầu hủy
  → Kiểm tra dòng và lần thực hiện hiện tại
  → Xác nhận chưa bắt đầu, phê duyệt hủy
  → Ghi ĐÃ_HỦY ở trục thực hiện
  → Ghi điều chỉnh nghĩa vụ về 0, có căn cứ
  → Phát sinh số còn phải hoàn 800.000
  → Lập và duyệt yêu cầu hoàn
  → Thực hiện chi hoàn, xác nhận giao dịch
  → Ghi tiền hoàn 800.000, chênh lệch về 0
```

Đây là các bước logic; hệ thống có thể điều phối bằng nhiều giao dịch kỹ thuật. Tuy nhiên, không được báo “đã hoàn tiền” trong khoảng từ lúc hủy đến lúc có xác nhận chi hoàn.

### 5.1. Ba thời điểm phải tách

| Thời điểm | Trạng thái thực hiện | Nghĩa vụ | Thu ròng | Còn phải hoàn |
|---|---|---:|---:|---:|
| Trước hủy | Đã chỉ định | 800.000 | 800.000 | 0 |
| Hủy và điều chỉnh phí đã có hiệu lực | Đã hủy | 0 | 800.000 | 800.000 |
| Hoàn đã được ghi sổ | Đã hủy | 0 | 0 | 0 |

Trạng thái yêu cầu hoàn có thể là “chờ duyệt”, “đã duyệt”, “đang chi”, “chi thất bại”, “đã chi” hoặc “từ chối”. Một yêu cầu ở trạng thái “chi thất bại” vẫn để lại khoản phải hoàn, không khôi phục dịch vụ đã hủy.

Nếu cơ sở chưa duyệt điều chỉnh phí thì phải hiển thị “hủy dịch vụ, điều chỉnh phí đang chờ xử lý”. Không âm thầm giả định nghĩa vụ đã bằng 0 chỉ vì trục thực hiện là “đã hủy”.

### 5.2. Khi chỉ hủy một phần

Nếu phiếu thu 1.200.000 gồm dòng A 800.000 và dòng B 400.000, hủy A không được hoàn cả phiếu 1.200.000. Quyết định hoàn phải truy về phân bổ của A; B vẫn có nghĩa vụ và khoản thu riêng.

Nếu đã thực hiện một phần hoặc có chi phí được giữ lại theo thỏa thuận giả lập, phải xác định số nghĩa vụ sau điều chỉnh bằng quyết định có thẩm quyền. Không mặc định hoàn 100%, cũng không mặc định giữ toàn bộ. Ví dụ giả lập: nghĩa vụ ban đầu 800.000, quyết định sau dừng cho phép giữ 200.000, đã thu 800.000; khoản phải hoàn là 600.000. Nhãn thực hiện lúc này phải phản ánh “dừng có thực hiện một phần”, không phải “chưa thực hiện”.

### 5.3. Ai nhận tiền hoàn?

Cần phân biệt bên chịu tiền, người thực nộp, phương thức nộp và người được nhận hoàn. Người nhà nộp tiền không tự động có quyền xem toàn bộ hồ sơ y tế. Việc hoàn cho ai, theo phương thức nào và cần xác nhận gì phải theo quy tắc của cơ sở, không chỉ lấy tên người bệnh trên màn hình.

Nếu chuyển khoản hoàn chưa có xác nhận cuối cùng, phải giữ trạng thái đang xử lý và đối chiếu giao dịch. Không tạo một lệnh hoàn mới chỉ vì người dùng bấm lại khi màn hình chậm.

## 6. Phần người bệnh chịu và phần bảo hiểm chịu

Cần phân biệt ít nhất ba khái niệm:

- Quyền lợi hoặc bảo lãnh dự kiến: cơ sở có cơ sở phục vụ hoặc tạm tính phân chia chi phí.
- Nghĩa vụ thanh toán đã xác nhận: số phải thu được ghi nhận cho từng bên theo thông tin đã được duyệt.
- Tiền đã nhận: giao dịch đối tác thực sự thanh toán và cơ sở đã đối chiếu.

Hồ sơ bảo hiểm “đã gửi” hoặc “đã duyệt” không có nghĩa là “đã thu tiền”. Cần lưu mã hợp đồng/chính sách được dùng, phiên bản áp dụng, thời điểm kiểm tra, phạm vi dịch vụ và người xác nhận. Nếu chưa xác định được số cuối cùng, hiển thị rõ là tạm tính hoặc chờ xác minh; không biến con số dự kiến thành kết luận chắc chắn.

Điểm phân biệt này cũng được nêu trong [HL7 FHIR R4 — PaymentReconciliation, mục Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html): phản hồi xét duyệt yêu cầu bảo hiểm không chứng minh thanh toán đã xảy ra; dữ liệu đối chiếu dùng để nối khoản thanh toán với các khoản được thanh toán. Quy tắc ghi sổ trong bài là thiết kế giả lập cần cơ sở xác nhận, không phải yêu cầu pháp lý do FHIR đặt ra.

### Ví dụ đối chiếu riêng từng bên

Dòng `DV-BH-01` trị giá 1.000.000. Trong tình huống giả lập này, phân bổ đã xác nhận ban đầu là người bệnh 400.000, bên bảo hiểm 600.000. Người bệnh đã trả 400.000; dịch vụ đã hoàn thành, bên bảo hiểm chưa chuyển tiền.

| Bên chịu tiền | Nghĩa vụ ban đầu | Thu ròng | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh | 400.000 | 400.000 | 0 |
| Bên bảo hiểm | 600.000 | 0 | 600.000 |
| Tổng dòng | 1.000.000 | 400.000 | 600.000 |

Kết luận đúng là “người bệnh đã trả đủ phần hiện hành; bên bảo hiểm còn phải trả 600.000”. Kết luận sai là “dịch vụ đã thanh toán đầy đủ”.

Sau đối chiếu, bên bảo hiểm chỉ chấp nhận 550.000. Trong bộ dữ liệu giả lập, hợp đồng cho phép chuyển phần chênh 50.000 sang người bệnh sau khi có xác nhận điều kiện, phê duyệt của bộ phận phụ trách và thông báo cho người bệnh. Chỉ sau khi hoàn thành quy trình đó, hệ thống tạo phiên bản phân bổ mới:

| Bên chịu tiền | Nghĩa vụ sau điều chỉnh | Thu ròng trước thu bổ sung | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh | 450.000 | 400.000 | 50.000 |
| Bên bảo hiểm | 550.000 | 0 | 550.000 |
| Tổng dòng | 1.000.000 | 400.000 | 600.000 |

Bản phân bổ cũ vẫn phải truy được. Khi bảo hiểm trả 550.000, người bệnh vẫn còn nợ 50.000. Khi thu thêm 50.000, tổng thu ròng mới bằng 1.000.000.

Không áp dụng quy tắc chuyển chênh này cho mọi hợp đồng. Nếu không có căn cứ, chênh lệch phải vào hàng chờ xử lý với trách nhiệm rõ ràng; không tự động ép người bệnh chịu, giảm giá hoặc ghi đã thu đủ. Quyết định chuyển nghĩa vụ giữa các bên không tạo ra tiền mới và không được đổi trạng thái thực hiện.

## 7. Dữ liệu cần giữ để không mất dấu

Mô hình dữ liệu dưới đây là góc nhìn nghiệp vụ, không bắt buộc phải triển khai thành đúng số bảng này:

| Nhóm dữ liệu | Thuộc tính hoặc liên kết quan trọng |
|---|---|
| Hồ sơ người bệnh | Mã gốc, mã đang hoạt động, liên kết hợp nhất, thời điểm và người duyệt hợp nhất |
| Lịch hẹn | Mã lịch, người bệnh, tài nguyên phục vụ, khoảng thời gian, trạng thái lịch |
| Lượt khám | Mã lượt, người bệnh, thời điểm tiếp nhận, đơn vị phụ trách |
| Dòng dịch vụ | Mã dòng, mã chỉ định, mã lượt, dịch vụ, số lượng, phiên bản giá |
| Lần thực hiện | Mã lần, mã dòng, trạng thái, thời điểm, người và đơn vị thực hiện |
| Kết quả | Mã kết quả, lần thực hiện, phiên bản, trạng thái duyệt, bản trước, lý do điều chỉnh |
| Nghĩa vụ tài chính | Mã dòng, bên chịu tiền, số tiền, phiên bản, hiệu lực, căn cứ thay đổi |
| Thu và phân bổ | Mã giao dịch thu, trạng thái ghi sổ, bên trả, người nộp, số phân bổ cho từng dòng và bên |
| Điều chỉnh/hoàn | Mã yêu cầu, giao dịch/phân bổ gốc, số tiền, lý do, người duyệt, kết quả chi |
| Bảo hiểm | Hồ sơ yêu cầu, bên chi trả, mức tạm tính, mức chấp nhận, phần tranh chấp, giao dịch đối chiếu |
| Nhật ký | Ai làm gì, khi nào, đối tượng nào, giá trị trước/sau, lý do, tham chiếu yêu cầu |

Không dùng tên người bệnh hoặc số điện thoại làm khóa cho giao dịch. Khi hợp nhất hồ sơ trùng, các khoản thu vẫn giữ mã giao dịch, người nộp và tham chiếu ban đầu. Hệ thống cung cấp đường truy từ mã cũ sang hồ sơ hiện hành, thay vì tạo lại các khoản thu dưới mã mới rồi làm tổng tiền tăng gấp đôi.

Các thay đổi tài chính cần thể hiện bằng chứng từ hoặc bản điều chỉnh có liên kết, không sửa số tiền lịch sử mà không để lại dấu vết. Nhật ký truy cập và nhật ký thay đổi có mục tiêu khác nhau: một bên cho biết ai đã xem dữ liệu; bên kia cho biết ai đã sửa hoặc phê duyệt dữ liệu.

Khi đặc tả dấu vết, có thể tra [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html) về sự kiện phục vụ kiểm soát truy cập và phân biệt với Provenance về nguồn gốc hình thành dữ liệu. Đây là gợi ý phân tích; không coi một nhật ký truy cập đơn lẻ là đủ để thay thế lịch sử phiên bản kết quả hoặc sổ giao dịch tài chính.

## 8. Quy tắc kiểm soát tại các điểm giao nhau

### 8.1. Trước khi thực hiện

Kiểm tra dòng còn hiệu lực, người bệnh và lượt khám đúng, không có sự kiện bắt đầu cạnh tranh hoặc hủy đã hiệu lực. Nếu có điều kiện thu trước, kiểm tra điều kiện được đáp ứng hoặc có ngoại lệ hợp lệ. Không để nhân viên thu ngân tự đổi trạng thái chuyên môn để vượt điều kiện.

Không phải mọi dịch vụ đều áp dụng cùng điều kiện thu trước. Thiết kế phải cho phép cơ sở xác định luồng phù hợp cho tiếp nhận, bảo lãnh và các tình huống cần xử lý theo quy trình ưu tiên; không tạo một chặn tài chính cứng áp dụng cho mọi trường hợp.

### 8.2. Khi thu tiền

Kiểm tra nghĩa vụ hiện hành, số đã phân bổ và khoản thu đang chờ xác nhận. Ghi nhận phương thức, người nộp và phạm vi phân bổ. Nếu chỉ là ứng trước, ghi rõ là ứng trước; không tự gắn vào một dịch vụ chưa được xác định.

Một phiếu thu 500.000 được phân bổ 300.000 cho dòng A và 200.000 cho dòng B có tổng phân bổ đúng bằng 500.000. Không đồng thời giữ cả 500.000 là “ứng trước khả dụng” nữa. Tiền ứng trước còn khả dụng và tiền đã phân bổ là hai phần không được đếm trùng.

### 8.3. Khi hủy và bắt đầu xảy ra gần nhau

Nếu một người đang duyệt hủy còn đơn vị thực hiện đang bấm bắt đầu, hệ thống phải kiểm tra lại trạng thái tại lúc ghi nhận, không chỉ lúc mở màn hình. Chỉ một chuyển trạng thái hợp lệ được chấp nhận trước; thao tác còn lại nhận thông báo xung đột và hướng xử lý.

Không xử lý bằng cách để hai bên cùng thành công rồi âm thầm chọn bản cập nhật sau cùng. Nếu sự kiện thực tế đã xảy ra nhưng cập nhật bị chậm, cần ghi nhận ngoại lệ có người xử lý, không dùng thao tác hủy để làm mất lịch sử phục vụ.

### 8.4. Khi nhận thông báo thu/hoàn lặp

Dùng mã giao dịch bên thanh toán và mã yêu cầu nghiệp vụ để nhận diện cùng một giao dịch. Một thông báo thành công được gửi hai lần vẫn chỉ tạo một khoản thu hoặc một khoản hoàn. Khi chưa rõ lệnh hoàn đã chi hay chưa, đưa vào đối chiếu, không cho phép bấm lại tạo thêm một khoản chi không liên kết.

### 8.5. Khi thay giá hoặc quyền lợi

Giữ phiên bản giá và phân bổ đã dùng, xác định ngày hiệu lực và dòng nào bị ảnh hưởng. Một cập nhật danh mục giá không nên tự viết lại mọi nghĩa vụ đã chốt. Nếu cần điều chỉnh hồi tố, phải có phạm vi và thẩm quyền riêng, tạo ra khoản phải thu/hoàn có thể đối chiếu.

### 8.6. Khi kết thúc lượt khám

“Tạm đóng tiếp nhận”, “đã hoàn tất phục vụ” và “đã đối chiếu tài chính” có thể là ba mốc khác nhau. Cơ sở có thể đóng luồng phục vụ trong khi còn công nợ bảo hiểm. Khi đó, hệ thống vẫn phải cho phép bộ phận tài chính đối chiếu đúng quyền, không mở lại toàn bộ lượt chỉ để ghi nhận tiền về.

## 9. Quyền truy cập theo vai trò và phạm vi công việc

Không chỉ kiểm soát quyền xem/sửa chung chung. Cần gắn quyền với hành động, đơn vị phụ trách, đối tượng cụ thể và mức dữ liệu được xem.

| Vai trò giả lập | Được thao tác chính | Giới hạn cần có |
|---|---|---|
| Tiếp đón | Đặt lịch, tiếp nhận, đề xuất xử lý hồ sơ trùng | Không tự hợp nhất khi chưa đủ bằng chứng; không sửa kết quả hoặc giao dịch tiền |
| Người chỉ định | Tạo chỉ định, đề nghị hủy theo phạm vi được cấp | Không tự đánh dấu đã chi hoàn tiền |
| Đơn vị thực hiện | Tiếp nhận, bắt đầu, xác nhận thực hiện và ghi đầu ra theo quyền | Không sửa nghĩa vụ của người bệnh để bỏ qua điều kiện tài chính |
| Người duyệt kết quả | Duyệt hoặc ban hành phiên bản điều chỉnh | Không xóa bản cũ, không tự đổi khoản thu |
| Thu ngân | Thu và phân bổ tiền, lập đề nghị hoàn | Chỉ xem thông tin cần cho thu phí, không cần toàn bộ nội dung kết quả |
| Người duyệt hoàn/điều chỉnh phí | Duyệt theo hạn mức và căn cứ | Không tự phê duyệt yêu cầu do chính mình lập nếu quy tắc phân tách nhiệm vụ yêu cầu |
| Bộ phận bảo hiểm | Kiểm tra quyền lợi, gửi hồ sơ, đối chiếu phần bên chi trả | Chỉ truy cập hồ sơ cần thiết trong phạm vi được phép |
| Quản lý hồ sơ được ủy quyền | Xác minh và duyệt hợp nhất hồ sơ trùng | Không biến hợp nhất hồ sơ thành hợp nhất mọi lượt hoặc mọi giao dịch |
| Kiểm soát/đối chiếu | Xem giao dịch, thay đổi trạng thái và số chênh | Không sửa dữ liệu nguồn chỉ để khớp báo cáo |

Với thông tin nhạy cảm, nên giới hạn theo cơ sở, đơn vị và nhiệm vụ được giao. Truy cập ngoại lệ cần có lý do, dấu vết và cơ chế rà soát. Người bệnh hoặc người đại diện chỉ được xem phần được xác thực và cho phép; không suy từ việc có tên trên phiếu thu rằng người đó có quyền đọc kết quả.

## 10. Màn hình và báo cáo phải cho thấy hai sự thật cùng lúc

### 10.1. Một dòng hiển thị mẫu

```text
Dòng dịch vụ: DV-501-A       Lượt: LK-501
Thực hiện: ĐÃ THỰC HIỆN      Kết quả: ĐÃ BAN HÀNH, phiên bản 1
Giá trị nghĩa vụ hiện hành: 1.000.000 VND
Người bệnh: phải chịu 400.000 | đã thu ròng 400.000 | còn 0
Bảo hiểm:   phải chịu 600.000 | đã thu ròng       0 | còn 600.000
Hồ sơ bảo hiểm: ĐÃ GỬI, CHỜ ĐỐI CHIẾU
```

Đừng rút gọn màn hình này thành một nhãn màu xanh “hoàn tất”. Nếu buộc phải có trạng thái tổng hợp, nêu rõ nó tổng hợp cho trục nào và cho phép mở xuống chi tiết. Trạng thái trục thực hiện không được ghi vào cột trạng thái tài chính.

### 10.2. Các hàng đợi cần tách

- Dịch vụ đã thu trước nhưng chưa thực hiện: phục vụ và theo dõi lịch, không phải bằng chứng doanh thu dịch vụ đã hoàn thành.
- Dịch vụ đã thực hiện nhưng còn phải thu: phân theo bên chịu tiền, không chỉ theo người bệnh.
- Dịch vụ đã hủy nhưng còn giữ tiền: theo số phải hoàn và thời gian chờ.
- Dịch vụ đã hủy nhưng điều chỉnh phí chưa xử lý: chuyển đúng bộ phận phụ trách.
- Hồ sơ bảo hiểm có chênh lệch hoặc chưa nhận tiền: không đóng bằng cờ “đã duyệt”.
- Kết quả đã điều chỉnh: theo phiên bản và việc thông báo theo quy trình, không tự mở hồ sơ hoàn tiền.

### 10.3. Tránh nhân đôi số liệu báo cáo

Nếu nối một dòng dịch vụ có hai lần thực hiện với ba giao dịch thu, kết quả nối thô có thể có sáu dòng. Cộng tiền trực tiếp trên đó sẽ sai. Phải tổng hợp các nhóm thực hiện, nghĩa vụ, thu và hoàn theo đúng cấp trước khi đối chiếu.

Báo cáo sản lượng thực hiện, báo cáo thu tiền và báo cáo khoản phải thu có căn cứ thời gian khác nhau. Ví dụ dịch vụ thực hiện ngày 12/08/2026 nhưng bảo hiểm trả ngày 10/09/2026 thuộc hai kỳ theo dõi khác nhau. Không buộc các tổng theo hai kỳ này phải bằng nhau nếu không có bảng cầu nối công nợ và tiền thu trước. Số thu tiền cũng không tự động được gọi là doanh thu; chính sách kế toán là một nội dung cần phối hợp riêng.

## 11. Bộ tình huống giả lập để kiểm chứng

Mọi tên và mã trong phần này đều giả lập. Các tình huống độc lập, không cộng số tiền giữa các ca. Thời gian sử dụng giờ Việt Nam. Mỗi ca phải kiểm tra trạng thái trước/sau, số tiền và nhật ký, không chỉ kiểm tra thông báo “thành công”.

### Ca A: đặt trùng lịch không được tạo hai nghĩa vụ dịch vụ

**Dữ kiện**

- Người bệnh thử nghiệm `NB-A`, tài nguyên `PHONG-A` có sức chứa một lịch tại một thời điểm.
- Lịch `LH-A1`: ngày 12/08/2026, khoảng `[09:00, 09:30)`, đã xác nhận.
- Chính sách giả lập chặn giao nhau trên cùng tài nguyên, dùng khoảng đầu đóng cuối mở.
- Chưa tạo lượt khám, chỉ định hoặc khoản thu.

**Thao tác kiểm thử**

1. Tạo `LH-A2` cho cùng tài nguyên trong khoảng `[09:15, 09:45)`.
2. Thử tạo lịch khác trong khoảng `[09:30, 10:00)`.
3. Gửi lại cùng yêu cầu tạo `LH-A1` do trình duyệt gửi lặp, giữ nguyên mã yêu cầu.

**Kết quả cần có**

- Bước 1 bị từ chối do giao nhau; không tạo lịch thứ hai và không phát sinh khoản phải thu.
- Bước 2 được phép theo quy tắc khoảng thời gian, nếu không có xung đột khác.
- Bước 3 trả lại lịch đã tạo thay vì thêm lịch mới.
- Không bước nào tự tạo trạng thái “đã thực hiện” hoặc “đã thu”. Có lịch hẹn không đồng nghĩa đã có lượt khám.

### Ca B: hợp nhất hồ sơ trùng không nhân đôi tiền

**Dữ kiện**

- Hai hồ sơ `NB-B1`, `NB-B2` được bộ phận có thẩm quyền xác minh là cùng một người giả lập.
- `LK-B1` liên kết `NB-B1`, có `DV-B1` nghĩa vụ 300.000 và khoản thu `THU-B1` đã phân bổ 300.000.
- `LK-B2` liên kết `NB-B2`, có `DV-B2` nghĩa vụ 200.000, chưa thu.
- Hai lượt là hai lần phục vụ riêng, không phải bản sao của nhau.

**Thao tác kiểm thử**

Hợp nhất nhận diện về hồ sơ đang hoạt động `NB-B1`, giữ tham chiếu `NB-B2` như mã cũ; mở lịch sử từng lượt và xem số dư tổng hợp.

**Kết quả cần có**

- Vẫn có hai lượt, hai dòng dịch vụ, một khoản thu gốc.
- Tổng nghĩa vụ 500.000, thu ròng 300.000, còn phải thu 200.000.
- `DV-B2` không tự thành đã thu chỉ vì hai hồ sơ đã hợp nhất.
- Có nhật ký ai duyệt, căn cứ xác minh, mã trước/sau. Lịch sử chứng từ giữ tham chiếu gốc và truy được về hồ sơ hiện hành.
- Quyền truy cập được đánh giá lại trên hồ sơ hợp nhất; không tự cấp cho nhân viên quyền xem nội dung ngoài phạm vi công việc.

### Ca C: hủy dịch vụ đã thu đủ, hoàn có hai lần chi

**Dữ kiện**

- `DV-C1` chưa bắt đầu, người bệnh chịu 600.000, đã thu và phân bổ 600.000.
- Quy tắc giả lập cho phép hủy miễn phí trước bắt đầu.
- Đề nghị hoàn được duyệt toàn bộ 600.000, thực hiện thành hai lần chi 400.000 và 200.000.

**Thao tác và kết quả số học**

| Mốc | Thực hiện | `O` | `R` | `F` | `C` | Còn phải hoàn |
|---|---|---:|---:|---:|---:|---:|
| Ban đầu | Đã chỉ định | 600.000 | 600.000 | 0 | 600.000 | 0 |
| Hủy, điều chỉnh phí hiệu lực | Đã hủy | 0 | 600.000 | 0 | 600.000 | 600.000 |
| Đã duyệt hoàn, chưa chi | Đã hủy | 0 | 600.000 | 0 | 600.000 | 600.000 |
| Ghi sổ lần chi 1 | Đã hủy | 0 | 600.000 | 400.000 | 200.000 | 200.000 |
| Ghi sổ lần chi 2 | Đã hủy | 0 | 600.000 | 600.000 | 0 | 0 |

Gửi lại thông báo thành công của lần chi 1 phải không làm `F` tăng thêm 400.000. Sau khi hoàn đủ, thử lập một khoản hoàn bổ sung cùng phạm vi phải bị chặn hoặc chuyển xử lý ngoại lệ có căn cứ; không được cho tổng hoàn vượt khoản có thể hoàn chỉ bằng việc tạo yêu cầu mới. Phiếu thu gốc 600.000 vẫn tồn tại.

### Ca D: điều chỉnh kết quả có lưu vết, không sửa tiền

**Dữ kiện**

- `DV-D1` đã thực hiện, người bệnh chịu 250.000 và đã thu đủ 250.000.
- Kết quả `KQ-D1` phiên bản 1 đã ban hành ngày 12/08/2026 lúc 10:00.
- Lúc 10:20 phát hiện lỗi nhập nhãn hành chính trong bản hiển thị; người có quyền lập phiên bản 2, nêu lý do “sửa nhãn hành chính”. Không dùng ca này để kết luận nội dung chuyên môn.
- Người duyệt được cấp quyền duyệt phiên bản 2 lúc 10:30.

**Kết quả cần có**

- Phiên bản 1 và 2 liên kết rõ ràng; bản hiện hành là phiên bản 2 sau khi duyệt, bản trước không bị xóa.
- Nhật ký có người sửa, người duyệt, thời điểm, trường thay đổi và lý do. Tài khoản thu ngân không có quyền sửa kết quả.
- Dịch vụ vẫn đã thực hiện; `O = 250.000`, `C = 250.000`, `D = 0` không đổi.
- Nếu sau đó phát sinh đề nghị giảm phí, đó là một luồng quyết định riêng; không suy ra việc giảm phí từ thao tác sửa kết quả.

### Ca E: người bệnh đủ phần mình nhưng bảo hiểm chưa trả

**Dữ kiện**

- Dòng `DV-E1` đã thực hiện, nghĩa vụ tổng 900.000.
- Phân bổ đã xác nhận: người bệnh 300.000, bên bảo hiểm 600.000.
- Người bệnh đã trả 300.000. Hồ sơ bảo hiểm được chấp nhận 600.000 nhưng chưa có giao dịch tiền về.

**Kết quả cần có**

Trước tiền bảo hiểm về: người bệnh còn 0, bảo hiểm còn 600.000, tổng còn phải thu 600.000. Sau khi đối chiếu giao dịch bảo hiểm 600.000: từng bên còn 0, tổng thu ròng 900.000. Sự kiện duyệt hồ sơ và sự kiện nhận tiền phải là hai sự kiện riêng. Cả hai mốc không thay đổi trạng thái thực hiện.

## 12. Các điều kiện nghiệm thu nên viết rõ

Các điều kiện sau kiểm tra riêng ranh giới vận hành và tài chính, không thay thế cho toàn bộ bộ kiểm thử của cơ sở:

1. **Thu tiền trước:** Với dòng chưa thực hiện, khi giao dịch thu được ghi sổ thành công thì chỉ số thu và chênh lệch thay đổi; trạng thái thực hiện giữ nguyên.
2. **Hoàn thành khi còn công nợ:** Với dòng được phép phục vụ theo bảo lãnh còn hiệu lực, xác nhận thực hiện thành công không phát sinh khoản thu giả và vẫn hiển thị bên còn phải trả.
3. **Hủy trước thực hiện:** Khi người có quyền hủy dòng chưa bắt đầu, hệ thống giữ giao dịch đã thu và chuyển điều chỉnh phí qua đúng thẩm quyền; không xóa phiếu thu.
4. **Chờ hoàn:** Sau khi nghĩa vụ về 0 nhưng chưa có chi hoàn, hệ thống hiển thị số phải hoàn, không hiển thị đã hoàn đủ.
5. **Chống chi lặp:** Cùng một mã giao dịch hoàn thành công được nhận lại không tạo thêm dòng hoàn và không giảm thu ròng thêm lần nữa.
6. **Không hoàn lẫn dòng:** Hủy một dòng trong phiếu nhiều dòng chỉ xử lý phần tiền phân bổ tương ứng, giữ nguyên các dòng khác.
7. **Không bù lẫn bên chịu:** Khoản thu thừa của người bệnh không tự khấu trừ công nợ bảo hiểm.
8. **Bảo hiểm chưa trả:** Trạng thái chấp nhận hồ sơ bảo hiểm không tự ghi một khoản thu; chỉ sau xác nhận tiền về và phân bổ mới giảm công nợ tương ứng.
9. **Hợp nhất hồ sơ:** Hợp nhất nhận diện không tạo lại lượt, chỉ định hoặc giao dịch; tổng số nghĩa vụ và thu không đổi chỉ vì hợp nhất.
10. **Điều chỉnh kết quả:** Bản điều chỉnh có lịch sử và quyền duyệt, không tự làm thay đổi nghĩa vụ tài chính.
11. **Xung đột hủy/bắt đầu:** Hai thao tác cạnh tranh phải được kiểm tra ở thời điểm ghi nhận; không cùng thành công trên cùng phiên bản dòng.
12. **Truy nguyên báo cáo:** Từ một số tổng phải mở được danh sách dòng, bên chịu, giao dịch và điều chỉnh tạo nên số đó theo cùng thời điểm chốt dữ liệu.

## 13. Sản phẩm mẫu: đặc tả một lượt có dịch vụ thực hiện và dịch vụ hủy

### Bối cảnh và dữ kiện đầu vào

Ngày 12/08/2026, người bệnh giả lập `NB-M` có lịch `LH-M` đã xác nhận, được tiếp nhận thành lượt `LK-M`. Lịch chỉ giữ chỗ, không tự tạo bằng chứng thực hiện hay tiền thu. Người có quyền tạo chỉ định `CD-M` gồm hai dòng độc lập:

- `DV-M1`: giá trị 1.000.000 VND; nghĩa vụ đã xác nhận của người bệnh 400.000, bên bảo hiểm 600.000. Bảo lãnh giả lập cho phép bắt đầu khi người bệnh đã trả đủ phần mình.
- `DV-M2`: giá trị 300.000 VND; người bệnh chịu toàn bộ. Chính sách giả lập cho phép hủy miễn phí trước bắt đầu, nhưng phải có quyết định điều chỉnh phí riêng được duyệt.
- Thu ngân nhận `THU-M` 700.000 và phân bổ 400.000 cho `DV-M1/người bệnh`, 300.000 cho `DV-M2/người bệnh`. Không còn ứng trước khả dụng từ khoản này.
- `DV-M1` được thực hiện, kết quả `KQ-M1` được ban hành; sau đó sửa nhãn hành chính bằng phiên bản 2 có người duyệt. Không có thay đổi phí do sửa kết quả.
- `DV-M2` bị hủy trước bắt đầu, điều chỉnh nghĩa vụ về 0 được duyệt; yêu cầu hoàn 300.000 được duyệt rồi chi thành công. Bên bảo hiểm cũng thanh toán 600.000 cho `DV-M1`, có đối chiếu tiền về.

Các điều kiện và số tiền trên chỉ áp dụng cho ca giả lập này. Cột `O tổng` và `C tổng` dưới đây tổng hợp mọi dòng, mọi bên; hai cột cuối phải cộng số dương theo từng cặp dòng/bên, không bù chéo.

### Đầu ra hoàn chỉnh: sổ chuyển trạng thái và số dư

| Mốc được ghi nhận | Thực hiện M1 / M2 | `O tổng` | `C tổng` | Tổng phải thu | Tổng phải hoàn |
|---|---|---:|---:|---:|---:|
| Chỉ định, xác nhận nghĩa vụ | Đã chỉ định / Đã chỉ định | 1.300.000 | 0 | 1.300.000 | 0 |
| Thu và phân bổ `THU-M` | Đã chỉ định / Đã chỉ định | 1.300.000 | 700.000 | 600.000 | 0 |
| M1 bắt đầu rồi hoàn thành | Đã thực hiện / Đã chỉ định | 1.300.000 | 700.000 | 600.000 | 0 |
| Hủy M2, điều chỉnh phí hiệu lực | Đã thực hiện / Đã hủy | 1.000.000 | 700.000 | 600.000 | 300.000 |
| Duyệt hoàn M2; sửa nhãn, duyệt KQ-M1 v2 | Đã thực hiện / Đã hủy | 1.000.000 | 700.000 | 600.000 | 300.000 |
| Đối chiếu bảo hiểm đã trả 600.000 | Đã thực hiện / Đã hủy | 1.000.000 | 1.300.000 | 0 | 300.000 |
| Ghi sổ hoàn `HOAN-M` 300.000 thành công | Đã thực hiện / Đã hủy | 1.000.000 | 1.000.000 | 0 | 0 |

Tại mốc vừa hủy M2, chi tiết bắt buộc có ba cặp: M1/người bệnh `O=C=400.000`; M1/bảo hiểm `O=600.000, C=0`; M2/người bệnh `O=0, C=300.000`. Vì vậy, số chênh ròng toàn lượt 300.000 không thể thay thế hai hàng đợi thu 600.000 và hoàn 300.000.

Kết thúc ca: tổng thu gốc `R=1.300.000`, tổng hoàn thực tế `F=300.000`, thu ròng `C=1.000.000`. M1 giữ trạng thái đã thực hiện, kết quả hiện hành v2 có liên kết v1; M2 giữ trạng thái đã hủy. Không còn phải thu hoặc phải hoàn ở từng cặp dòng/bên. Hồ sơ nhận diện, lịch, lượt, chỉ định, kết quả và giao dịch giữ mã riêng cùng đường truy nguyên.

### Bộ điều kiện chấp nhận dùng được để nghiệm thu

| Mã | Given — điều kiện ban đầu | When — sự kiện | Then — kết quả phải quan sát được |
|---|---|---|---|
| M-01 | Hai dòng còn đã chỉ định, chưa thu | Ghi sổ và phân bổ `THU-M` đúng 700.000 | Hai dòng chưa đổi trạng thái thực hiện; phần người bệnh còn phải thu bằng 0; bảo hiểm còn 600.000 |
| M-02 | M1 có bảo lãnh hợp lệ, phần người bệnh đã đủ | Đơn vị thực hiện xác nhận hoàn thành | M1 đã thực hiện; không tự sinh giao dịch bảo hiểm; công nợ bảo hiểm vẫn 600.000 |
| M-03 | M2 chưa bắt đầu, đã thu 300.000 | Người có quyền duyệt hủy và điều chỉnh phí về 0 | M2 đã hủy; giữ phiếu thu gốc; phát sinh phải hoàn 300.000, chưa tăng `F` |
| M-04 | KQ-M1 v1 đã ban hành, không có quyết định giảm phí | Người được phân quyền sửa nhãn và người duyệt ban hành v2 | Giữ cả hai phiên bản, lý do và người duyệt; `O`, `R`, `F` không đổi; thu ngân không được sửa kết quả |
| M-05 | `HOAN-M` đã chi và ghi sổ thành công 300.000 | Nhận lại cùng thông báo giao dịch thành công | Trả trạng thái đã xử lý; `F` vẫn 300.000; không tạo thêm khoản hoàn |
| M-06 | M2 đang ở phiên bản cho phép bắt đầu hoặc hủy, chưa thao tác nào ghi thành công | Đơn vị thực hiện và người duyệt hủy gửi thao tác cạnh tranh | Chỉ một thao tác hợp lệ được ghi trước; bên còn lại thấy xung đột, không tự ghi đè hoặc chi hoàn |

### Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Mỗi trục có bằng chứng riêng:** hoàn thành cần xác nhận thực hiện; tiền thu cần giao dịch đã ghi sổ; kết quả cần phiên bản đã duyệt. Nhờ vậy không có nhãn “hoàn tất” làm mất một phần nghĩa vụ.
2. **Phân bổ theo dòng và bên chịu:** hủy M2 không làm giảm khoản bảo hiểm phải trả cho M1. Quy tắc cộng riêng phải thu/phải hoàn giữ được cả hai trách nhiệm, thay vì bù chéo ẩn khoản nợ.
3. **Lưu giao dịch gốc và khóa nhận diện giao dịch lặp:** duyệt hoàn không phải chi hoàn; cùng mã giao dịch không được tăng `F` lần nữa. Mã yêu cầu, đối tác và mã giao dịch phải đủ phạm vi phân biệt theo quy ước tích hợp của cơ sở.
4. **Tách quyền và dấu vết:** đơn vị thực hiện xác nhận công việc; thu ngân lập thu/hoàn; người có quyền duyệt điều chỉnh phí và kết quả. Mỗi hành động kiểm tra cả quyền và phiên bản dữ liệu tại lúc ghi nhận.

Ngoại lệ M-06: nếu bắt đầu được ghi hợp lệ trước, yêu cầu hủy miễn phí trước bắt đầu không còn đủ điều kiện; chuyển xử lý dừng/phần đã thực hiện theo thẩm quyền, không tự đặt M2 thành chưa làm. Nếu hủy hợp lệ được ghi trước, thao tác bắt đầu bị từ chối. Nếu công việc thực tế đã xảy ra nhưng dữ liệu cập nhật muộn, lập hồ sơ ngoại lệ để người phụ trách xác minh; không dùng thứ tự ghi dữ liệu để phủ nhận sự kiện thực tế. Nếu lệnh hoàn không rõ đã chi hay chưa, giữ hàng chờ đối chiếu, không tạo khoản chi mới bằng mã khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nhấn thu đủ làm dòng tự thành đã thực hiện | Một cột trạng thái bị dùng cho hai ý nghĩa; hàng đợi mất dịch vụ chưa làm | Tách trục thực hiện và số dư tài chính. Sai: thu 320.000 → đã thực hiện; đúng: thu 320.000 → `C` tăng, thực hiện giữ nguyên |
| Bảo hiểm duyệt hồ sơ thì công nợ về 0 | Nhầm chấp nhận nghĩa vụ với nhận tiền; số phải thu bị thiếu | Giữ sự kiện duyệt và sự kiện tiền về riêng; chỉ giảm số dư khi giao dịch đối chiếu và phân bổ hợp lệ |
| Hủy dòng bằng cách xóa phiếu thu hoặc đánh dấu đã hoàn ngay | Xóa bằng chứng tiền đã nhận, hoặc đưa tiền chưa chi vào `F` | Giữ thu gốc; lưu quyết định điều chỉnh `O`; ghi yêu cầu hoàn riêng và chỉ tăng `F` theo chi hoàn thành công |
| Tổng hợp bằng `tổng O - tổng C` rồi chỉ hiển thị một nhãn | Cộng bù khoản phải thu và phải hoàn của các dòng/bên khác nhau, che công việc cần xử lý | Tính `max(D,0)` và `max(-D,0)` ở cấp dòng/bên rồi cộng riêng; cho mở chi tiết từ số tổng |
| Sửa nhãn kết quả làm phát sinh hóa đơn hoặc hoàn tiền tự động | Liên kết sai luồng kết quả với quyết định phí; tiền thay đổi dù chưa có căn cứ | Tạo phiên bản kết quả có lý do và duyệt; chỉ điều chỉnh nghĩa vụ khi có quyết định tài chính riêng |
| Hợp nhất hồ sơ bằng cách sao chép lại lượt và giao dịch | Nhầm hợp nhất nhận diện với hợp nhất sự kiện; số tiền bị nhân đôi và quyền xem bị mở rộng | Giữ mã giao dịch/lượt gốc, liên kết mã hồ sơ cũ tới mã hiện hành, kiểm tra tổng trước/sau và đánh giá lại quyền |

## Bài thực hành

Mỗi bài là một ca độc lập, dùng VND và dữ liệu giả lập; không cộng số tiền giữa các bài. Áp dụng công thức `O`, `R`, `F`, `C`, `D` ở mục 3; không có thuế, phí hoàn hoặc giao dịch khác ngoài dữ kiện.

### Bài 1. Thu trước không xác nhận đã phục vụ

`DV-T1` có nghĩa vụ người bệnh chịu 320.000, trạng thái đã chỉ định; ban đầu `R=F=0`. Thu thành công hai lần lần lượt 120.000 và 200.000, phân bổ toàn bộ vào dòng này. Sau đó đơn vị thực hiện mới bắt đầu và hoàn thành; chưa có kết quả được ban hành. Quy tắc giả lập cho phép xác nhận đã thực hiện trước khi duyệt kết quả.

**Đầu ra:** Lập bảng ở năm mốc (ban đầu, thu lần 1, thu lần 2, bắt đầu, hoàn thành) gồm trạng thái thực hiện, `O`, `C`, phải thu, phải hoàn. Viết một câu cho biết vì sao không được suy ra trạng thái kết quả từ số thu.

### Bài 2. Hủy một dòng, kết quả dòng khác được điều chỉnh

Một lượt khám giả lập có hai dòng, người bệnh chịu toàn bộ, không có bảo hiểm:

- Dòng A nghĩa vụ 500.000, đã thực hiện, đã thu và phân bổ 500.000.
- Dòng B nghĩa vụ ban đầu 700.000, chưa bắt đầu, đã thu và phân bổ 400.000.
- Một yêu cầu hợp lệ đã hủy B và điều chỉnh nghĩa vụ B về 0.
- Đề nghị hoàn 400.000 cho B đã được duyệt nhưng chi mới thành công 150.000.
- Dòng A được ban hành phiên bản kết quả điều chỉnh sau đó; không có quyết định thay đổi phí.

**Đầu ra:** Xác định trạng thái thực hiện từng dòng, nghĩa vụ hiện hành, thu ròng, số còn phải thu và số còn phải hoàn; giải thích điều gì sai nếu màn hình chỉ hiển thị “lượt đã hoàn tất thanh toán”.

### Bài 3. Quyền lợi điều chỉnh không tạo tiền về

`DV-T3` đã thực hiện, tổng nghĩa vụ 1.200.000: người bệnh 400.000, bảo hiểm 800.000. Người bệnh đã trả đủ 400.000. Bảo hiểm sau đó chỉ chấp nhận 700.000, chưa trả tiền. Chưa có căn cứ hoặc phê duyệt chuyển phần chênh 100.000 sang người bệnh, cũng chưa có quyết định giảm nghĩa vụ. Sau đó, một giao dịch bảo hiểm 700.000 được xác nhận tiền về và phân bổ vào `DV-T3/bảo hiểm`; thông báo thành công của chính giao dịch này được gửi lại một lần.

**Đầu ra:** Lập số dư theo hai bên trước và sau tiền về, ghi riêng phần chênh đang chờ xử lý. Chỉ rõ ai còn trách nhiệm đối chiếu, điều kiện để điều chỉnh nghĩa vụ và số thu sau thông báo lặp. Không tự quyết định người bệnh phải trả thêm.

### Bài 4. Thiết kế bộ kiểm chứng liên kết hồ sơ và quyền truy cập

Hai hồ sơ `NB-T41`, `NB-T42` đã được người có thẩm quyền xác minh là cùng một người. `LK-T41` thuộc hồ sơ thứ nhất, có `DV-T41` đã thực hiện, người bệnh chịu và đã thu 220.000, kết quả v1 đã ban hành. `LK-T42` thuộc hồ sơ thứ hai, có `DV-T42` đã chỉ định, người bệnh chịu 180.000, chưa thu. Hai lượt là hai lần phục vụ riêng. Hợp nhất nhận diện về `NB-T41`. Một người có quyền đề xuất sửa nhãn hành chính của kết quả T41; người duyệt kết quả duyệt v2. Không có quyết định điều chỉnh phí.

Ngoài ra, tài nguyên `PHONG-T4` có sức chứa một lịch, đã có lịch xác nhận ngày 14/08/2026 khoảng `[08:00,08:30)`; chính sách chặn giao nhau, dùng khoảng đầu đóng cuối mở. Có hai yêu cầu mới `[08:15,08:45)` và `[08:30,09:00)` trên cùng tài nguyên, chưa tạo lượt, chỉ định hoặc khoản thu cho chúng.

**Đầu ra:** Viết bốn kiểm thử Given–When–Then cho (1) tổng tiền và mã đối tượng sau hợp nhất, (2) đặt hai lịch biên, (3) sửa kết quả có lịch sử, (4) thu ngân thử sửa kết quả và người duyệt kết quả thử chi hoàn khi không có quyền thu ngân. Nêu số dư kỳ vọng, những mã cần giữ và dấu vết cho mỗi thao tác nhạy cảm.

## Câu hỏi tự kiểm tra

1. Vì sao “đã thu đủ” không chứng minh một dịch vụ đã được thực hiện?
2. Một dòng có `O=0`, `C=0` có luôn nghĩa là “người bệnh đã thanh toán” không?
3. Điều kiện tài chính cho phép bắt đầu khác gì trạng thái công việc đã hoàn thành?
4. Vì sao duyệt yêu cầu hoàn chưa được đưa vào `F`? Khi chi thất bại, khoản phải hoàn thay đổi thế nào?
5. Người nộp tiền, bên chịu tiền và người được nhận hoàn khác nhau ở điểm nào? Có thể suy ra quyền xem kết quả từ phiếu thu không?
6. Vì sao phải tổng hợp tiền và số lần thực hiện riêng trước khi nối báo cáo? Số thu trong tháng có bắt buộc bằng giá trị dịch vụ thực hiện cùng tháng không?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Mốc | Thực hiện | `O` | `C` | Phải thu | Phải hoàn |
|---|---|---:|---:|---:|---:|
| Ban đầu | Đã chỉ định | 320.000 | 0 | 320.000 | 0 |
| Thu lần 1 | Đã chỉ định | 320.000 | 120.000 | 200.000 | 0 |
| Thu lần 2 | Đã chỉ định | 320.000 | 320.000 | 0 | 0 |
| Bắt đầu | Đang thực hiện | 320.000 | 320.000 | 0 | 0 |
| Hoàn thành | Đã thực hiện | 320.000 | 320.000 | 0 | 0 |

`F=0` ở mọi mốc. Hai giao dịch chỉ thay đổi số tiền; hai xác nhận thực hiện chỉ thay đổi tiến độ. Kết quả vẫn chưa ban hành theo dữ kiện vì cần bằng chứng duyệt riêng, không phụ thuộc vào việc thu đủ.

### Bài 2

| Phạm vi | Thực hiện | Nghĩa vụ hiện hành | Thu ròng | Còn phải thu | Còn phải hoàn |
|---|---|---:|---:|---:|---:|
| Dòng A | Đã thực hiện | 500.000 | 500.000 | 0 | 0 |
| Dòng B | Đã hủy | 0 | 250.000 | 0 | 250.000 |
| Tổng lượt | Cần xem từng dòng | 500.000 | 750.000 | 0 | 250.000 |

Tổng tiền đã thu là 900.000, tổng đã hoàn là 150.000, nên thu ròng là 750.000. So với nghĩa vụ hiện hành 500.000, cơ sở còn phải hoàn 250.000. Khoản hoàn được duyệt nhưng chưa chi 250.000 chưa thể đưa vào tiền đã hoàn. Phiên bản kết quả điều chỉnh của A không làm thay đổi bất kỳ số tiền nào trong bảng.

Nhãn “đã hoàn tất thanh toán” làm mất khoản phải hoàn. Nhãn đúng hơn ở cấp tổng hợp là “không còn phải thu, còn phải hoàn 250.000”, đồng thời giữ trạng thái thực hiện từng dòng. Nếu sử dụng tiêu chí đóng hồ sơ tài chính, hồ sơ này chưa đạt vì vẫn còn nghĩa vụ hoàn tiền.

### Bài 3

| Mốc / bên | `O` hiện hành | `C` | Phải thu theo sổ hiện hành | Phải hoàn |
|---|---:|---:|---:|---:|
| Trước tiền về / người bệnh | 400.000 | 400.000 | 0 | 0 |
| Trước tiền về / bảo hiểm | 800.000 | 0 | 800.000 | 0 |
| Sau tiền về / người bệnh | 400.000 | 400.000 | 0 | 0 |
| Sau tiền về / bảo hiểm | 800.000 | 700.000 | 100.000 | 0 |

Khi chưa nhận tiền, số 800.000 còn phải thu theo sổ cần tách giải thích: 700.000 đã chấp nhận nhưng chưa trả, 100.000 chênh lệch chờ xử lý. Sau tiền về, tổng thu ròng là 1.100.000; còn chênh 100.000 trên bên bảo hiểm theo phân bổ hiện hành, **không phải kết luận bên bảo hiểm đã cam kết trả khoản chênh**. Bộ phận bảo hiểm phối hợp người có thẩm quyền điều chỉnh phí/phân bổ để giải quyết. Chỉ đổi `O` khi có căn cứ hợp đồng/chính sách và quyết định hợp lệ, giữ phiên bản cũ; không tự tăng phần người bệnh hoặc ghi giảm để khớp báo cáo. Thông báo lặp không tạo giao dịch mới, nên tổng thu vẫn 1.100.000 và trạng thái thực hiện không đổi.

### Bài 4

1. **Hợp nhất:** Given hai hồ sơ đã được xác minh và hai lượt riêng; When người có quyền duyệt hợp nhất; Then hồ sơ hiện hành là `NB-T41`, vẫn truy được mã cũ `NB-T42`, hai lượt và hai dòng. Tổng `O=400.000`, `C=220.000`, phải thu 180.000, phải hoàn 0; giữ giao dịch gốc, không thu lại hoặc sao chép. Nhật ký giữ căn cứ, người duyệt, thời điểm, mã trước/sau vì chỉ thay nhận diện, không thay sự kiện tài chính.
2. **Lịch biên:** Given `PHONG-T4` đã có `[08:00,08:30)`; When gửi hai yêu cầu mới; Then từ chối `[08:15,08:45)` do giao nhau, chấp nhận `[08:30,09:00)` nếu không có xung đột khác. Hai khoảng chạm mốc cuối không giao nhau theo quy tắc đã cho; không tự tạo lượt, nghĩa vụ, khoản thu hoặc trạng thái thực hiện.
3. **Kết quả:** Given T41 đã thực hiện, v1 đã ban hành và không có quyết định phí; When người được cấp quyền đề xuất sửa nhãn, người có quyền duyệt ban hành v2; Then giữ v1, liên kết v2 và xác định v2 là hiện hành. Lưu người sửa/người duyệt, thời điểm, lý do, trường trước/sau; T41 vẫn `O=C=220.000`, T42 vẫn còn phải thu 180.000 vì sửa nhãn không phải quyết định phí.
4. **Phân quyền:** Given hai vai trò không được cấp chéo quyền; When thu ngân sửa kết quả hoặc người duyệt kết quả chi hoàn; Then từ chối cả hai, dữ liệu không đổi. Ghi sự kiện bị từ chối theo cơ chế kiểm soát, gồm tài khoản, hành động, đối tượng, thời điểm và kết quả; không ghi các nội dung nhạy cảm không cần thiết vào thông báo lỗi. Phân quyền phải dựa vào hành động và phạm vi, không dựa vào việc cùng xem được lượt khám.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Thu đủ chỉ chứng minh tiền đã được ghi nhận và phân bổ đủ cho nghĩa vụ đang xét. Công việc cần bằng chứng từ đơn vị thực hiện; có thể thu trước trong khi dịch vụ vẫn đang chờ.
2. Không. Có thể đã miễn phí, hủy trước khi thu hoặc đã hoàn đủ. Cần xem lịch sử nghĩa vụ và giao dịch để phân biệt, không dùng một nhãn thanh toán cho mọi nguyên nhân.
3. Điều kiện tài chính là điều kiện cho phép chuyển sang bước tiếp nhận/bắt đầu theo chính sách được duyệt, không phải sự kiện hoàn thành. Có bảo lãnh có thể cho phép thực hiện khi chưa nhận đủ tiền; công việc vẫn phải được xác nhận riêng.
4. `F` đo tiền hoàn đã thực sự ghi sổ, không đo cam kết chi. Duyệt rồi chi thất bại chưa làm tiền rời khỏi phạm vi đối chiếu, nên khoản phải hoàn vẫn còn; không đưa dịch vụ về chưa hủy.
5. Bên chịu tiền có nghĩa vụ; người nộp là người thực hiện việc trả; người nhận hoàn phải đủ căn cứ nhận lại theo quy tắc cơ sở. Ba vai có thể khác nhau. Phiếu thu không tự tạo quyền xem kết quả vì quyền truy cập hồ sơ cần xác thực và phân quyền riêng.
6. Một dòng có nhiều lần thực hiện và nhiều khoản thu sẽ bị nhân bản khi nối thô, làm tổng tiền sai. Phải tổng hợp từng nhóm đúng cấp trước; thu trước hoặc tiền bảo hiểm về kỳ sau cũng khiến hai tổng trong tháng khác nhau hợp lệ, cần bảng cầu nối thay vì ép bằng nhau.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ, lịch, lượt, chỉ định, dòng dịch vụ, kết quả và giao dịch có mã riêng; kiểm thử truy được liên kết mà không thay thế đối tượng cho nhau.
- [ ] Thu trước đủ tiền không tự đổi trạng thái thực hiện; hoàn thành dịch vụ không tự sinh khoản thu.
- [ ] Đã kiểm thử dịch vụ cho phép phục vụ theo bảo lãnh, còn hiển thị đúng công nợ bảo hiểm sau hoàn thành.
- [ ] Màn hình và báo cáo tính `O`, `R`, `F`, `C`, `D` theo dòng/bên; tách tổng phải thu và phải hoàn, không bù chéo hoặc đếm ứng trước hai lần.
- [ ] Hủy trước bắt đầu, chờ điều chỉnh phí, duyệt hoàn và chi hoàn thành công là các mốc riêng; chứng từ gốc còn truy được.
- [ ] Thông báo thu/hoàn lặp không ghi tiền hai lần; lệnh hoàn chưa rõ kết quả được đưa đối chiếu, không chi mới bằng mã khác.
- [ ] Xung đột hủy/bắt đầu kiểm tra quyền và phiên bản lúc ghi; chỉ một chuyển hợp lệ thành công, có cách xử lý sự kiện thực tế cập nhật muộn.
- [ ] Ca đặt lịch giao nhau bị chặn, lịch chạm mốc cuối được xử lý theo quy tắc khoảng thời gian đã công bố, không sinh nghĩa vụ ngoài yêu cầu.
- [ ] Hợp nhất hồ sơ giữ các lượt, giao dịch và số dư trước/sau; quyền xem được đánh giá lại, không mở rộng tự động.
- [ ] Điều chỉnh kết quả giữ bản cũ, bản hiện hành, lý do và người duyệt; thử bằng tài khoản thu ngân bị từ chối và không thay tiền.
- [ ] Quyền của thu ngân, đơn vị thực hiện, người duyệt kết quả và người duyệt hoàn được kiểm thử cả thao tác được phép lẫn bị cấm.
- [ ] Số tổng báo cáo truy được tới dòng/bên, giao dịch và phiên bản tại cùng thời điểm; chênh lệch do thu trước, công nợ kỳ sau hoặc tranh chấp có diễn giải.

## Kết luận

Đối tượng được phục vụ, công việc đã thực hiện và dòng tiền phải trả không phải cùng một thứ. Mô hình tốt giữ riêng trạng thái thực hiện, kết quả, nghĩa vụ theo bên và giao dịch tiền, rồi nối chúng bằng các quy tắc có kiểm soát. Nhờ vậy, cơ sở có thể trả lời rõ: dịch vụ nào đã làm, phần nào chưa làm, ai còn phải trả, ai còn được hoàn, ai đã thay đổi dữ liệu và thay đổi đó dựa trên căn cứ nào.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả chính thức HL7 FHIR **R4 v4.0.1**, dùng làm mốc tham chiếu cố định, không khẳng định đây là phiên bản mới nhất. Chúng hỗ trợ phân biệt đối tượng và ranh giới quy trình, không ấn định giá, tỷ lệ hưởng bảo hiểm, chính sách hoàn tiền hoặc nghĩa vụ pháp lý tại Việt Nam. Quy tắc trạng thái, quyền và số tiền trong bài là bộ thiết kế giả lập, cần xác nhận với cơ sở khi áp dụng thực tế.

1. [HL7 FHIR R4 — Workflow](https://hl7.org/fhir/R4/workflow.html)
   - Tra nhóm yêu cầu, sự kiện và quan hệ giữa chúng để phân biệt chỉ định với hoạt động đã xảy ra.
2. [HL7 FHIR R4 — Financial Module](https://hl7.org/fhir/R4/financial-module.html)
   - Tra tổng quan các đối tượng quyền lợi, yêu cầu bảo hiểm, phản hồi xét duyệt và thanh toán; không đồng nhất quyền lợi với tiền đã nhận.
3. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html)
   - Tra mục Scope and Usage cùng Boundaries and Relationships về liên kết khoản thanh toán với nghĩa vụ được thanh toán và phân biệt xét duyệt với thanh toán.
4. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html)
   - Tra đối tượng báo cáo kết quả và liên kết tới yêu cầu, chỉ để phân tích dữ liệu vận hành, không diễn giải chẩn đoán hoặc điều trị.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html)
   - Tra mục đích nhật ký an toàn, tác nhân/sự kiện/đối tượng và quan hệ với Provenance khi đặc tả truy nguyên, kiểm soát truy cập.

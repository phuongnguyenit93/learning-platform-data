# Phân biệt hủy chuẩn bị, hủy xuất và nhận lại thuốc đã giao

> **Trọng tâm bài học:** phân biệt ba loại hồ sơ bằng đối tượng tham chiếu và lịch sử đã được nguồn xác nhận, không bằng một nhãn “Hủy” chung. **Nguyên tắc cốt lõi:** giữ nguyên sự kiện gốc, tách hồ sơ hành chính khỏi khoản giảm và tiền hoàn, rồi đối chiếu trách nhiệm từng bên bằng bằng chứng riêng.

## Mục tiêu học tập

- Phân biệt ba loại hồ sơ dựa trên các mốc đã được xác nhận, thay vì dựa trên tên màn hình.
- Chỉ ra chứng từ gốc, phần được điều chỉnh và dấu vết cần giữ cho từng loại.
- Tách trạng thái hồ sơ hành chính, điều chỉnh viện phí và dòng tiền để không ghi hoàn tiền hai lần.
- Tính phần phải chịu, tiền nhận ròng, còn phải thu và còn phải hoàn của từng bên trong một ca giả lập.
- Thiết kế tiêu chí nghiệm thu cho dữ liệu đến trễ, bản tin gửi lại và quyền ghi tách biệt.

## 1. Phạm vi: đọc đúng lịch sử hành chính, không suy diễn thao tác thực tế

Trong chương **Hoàn trả thuốc**, ba nhãn “hủy chuẩn bị”, “hủy xuất” và “nhận lại thuốc đã giao” dễ bị gom thành một nút **Hủy**. Khi đó, lịch sử có thể bị viết lại như chưa từng có sự kiện, trong khi chứng từ tài chính và các hệ thống liên quan vẫn giữ thông tin khác.

Bài học thuộc **BUSINESS_DOMAIN_HEALTHCARE**, chỉ phân tích dữ liệu vận hành của cơ sở y tế: phân loại sự kiện hành chính đã được ghi nhận, giữ liên kết chứng từ và đối chiếu phần viện phí từng bên chịu. Toàn bộ mã, người bệnh, chứng từ và số tiền dưới đây đều giả lập.

> **Ranh giới bắt buộc:** bài không chỉ dẫn tiếp nhận vật chất, đánh giá chất lượng, bảo quản, tái sử dụng, tiêu hủy hay xử lý thuốc. Không có tên thuốc, liều dùng, cách tìm nguồn, tiêu chí chuyên môn, hướng dẫn pháp lý, chẩn đoán hoặc điều trị. Các quyết định nghiệp vụ chuyên trách được coi là đầu vào đã có từ bên ngoài mô hình; bài không mô tả cách đưa ra các quyết định đó.

Trong bài, **“nhận lại thuốc đã giao” là tên loại hồ sơ hành chính lịch sử**. Dữ liệu chỉ cho biết một quyết định tương ứng đã được hệ thống nguồn xác nhận. Nó không hướng dẫn thực hiện việc nhận lại và không chứng minh bất kỳ khả năng sử dụng hay điều chuyển nào của vật phẩm ngoài đời.

## 2. Các đối tượng không được dùng thay thế cho nhau

Một người bệnh có thể có nhiều lịch hẹn, mỗi lịch hẹn có thể dẫn đến một lượt khám riêng. Các hồ sơ hành chính liên quan đến cấp phát không được nhận diện chỉ bằng mã người bệnh hoặc ngày đến cơ sở.

| Đối tượng | Vai trò trong phạm vi bài | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện chủ thể và các bí danh đã được xác minh | Một người bệnh chỉ có một giao dịch |
| Lịch hẹn | Ngữ cảnh đặt lịch | Hủy lịch hẹn đồng nghĩa hủy mọi chứng từ phía sau |
| Lượt khám | Ngữ cảnh vận hành phát sinh các yêu cầu | Đóng lượt khám đồng nghĩa đã đối chiếu xong viện phí |
| Yêu cầu/chỉ định gốc | Điểm liên kết nghiệp vụ của dòng hồ sơ | Có yêu cầu đồng nghĩa đã có bản ghi giao |
| Hồ sơ chuẩn bị | Ghi nhận một mốc hành chính trước bản ghi xuất trong mô hình giả lập | Đã xuất hoặc đã giao |
| Chứng từ xuất | Một sự kiện hành chính riêng, có định danh và lịch sử | Người bệnh đã nhận chỉ vì chứng từ xuất tồn tại |
| Bản ghi giao | Mốc giao đã được hệ thống nguồn xác nhận | Tiền đã thu đủ hoặc trách nhiệm bảo hiểm đã quyết toán |
| Hồ sơ nhận lại sau giao | Liên kết một quyết định bên ngoài với bản ghi giao gốc | Bản ghi giao gốc chưa từng tồn tại |
| Dòng viện phí và chứng từ điều chỉnh | Biểu diễn khoản thu và phần giảm đã được phê duyệt trong sổ giả lập | Đã thực hiện hoàn tiền |
| Bản ghi kết quả | Đối tượng kết quả của nghiệp vụ liên quan, nếu có | Bị xóa hoặc sửa chỉ vì hồ sơ cấp phát thay đổi |

Nếu hai hồ sơ người bệnh trùng đã được hợp nhất ở hệ thống định danh, màn hình có thể hiển thị chủ thể thống nhất. Chứng từ cũ vẫn giữ mã chủ thể gốc và liên kết đối chiếu. Không dùng việc hợp nhất đó để gộp nhầm hai bản ghi giao hoặc bỏ qua phê duyệt thủ công đã có của quy trình xử lý hồ sơ trùng.

Việc tách yêu cầu khỏi sự kiện đã xảy ra là một cách áp dụng tư duy workflow; HL7 FHIR mô tả nhóm tài nguyên yêu cầu và nhóm sự kiện riêng biệt. Các trạng thái trong bài là quy ước học tập, không phải bộ mã chuẩn FHIR. [HL7 FHIR R4: Workflow](https://hl7.org/fhir/R4/workflow.html).

## 3. Ba nhãn khác nhau ở đối tượng bị tác động

### 3.1. Hủy chuẩn bị: kết thúc một hồ sơ ở mốc chuẩn bị

Trong tập dữ liệu giả lập, loại `PREPARATION_CANCEL_RECORDED` cho biết hệ thống nguồn đã xác nhận việc kết thúc hồ sơ chuẩn bị. Lịch sử được cung cấp xác định chưa có chứng từ xuất và chưa có bản ghi giao tương ứng.

Điểm cần giữ là **hồ sơ chuẩn bị gốc đã từng tồn tại** và sự kiện kết thúc liên kết về nó. Không chuyển cả chuỗi sang trạng thái trống và không xóa dấu vết người đã ghi nhận.

Loại hồ sơ này tự nó không chứng minh có khoản phải hoàn. Nếu có khoản thu ở một hệ thống khác, đó là dữ kiện tài chính cần đối chiếu riêng; không suy ra số tiền bằng tên loại hủy.

### 3.2. Hủy xuất: có chứng từ xuất nhưng chưa có bản ghi giao được xác nhận

Loại `ISSUE_CANCEL_RECORDED` liên kết tới một chứng từ xuất đã tồn tại. Trong tình huống giả lập hợp lệ của bài, lịch sử nguồn xác nhận chưa có bản ghi giao tương ứng và có quyết định hủy xuất riêng.

Nếu chỉ sửa trường “đã xuất” thành “chưa xuất”, người xem sẽ mất khả năng giải thích vì sao từng xuất hiện một chứng từ. Thiết kế dữ liệu cần giữ chứng từ gốc và sự kiện điều chỉnh liên quan, không giả vờ rằng chứng từ đó chưa từng phát sinh.

Không đồng nhất sự kiện hủy xuất với việc hủy yêu cầu gốc, hoàn tiền hay một biến động tồn kho cụ thể. Bài không quy định cách xử lý tồn kho; các hệ thống chuyên trách có phạm vi quyết định riêng bên ngoài mô hình.

### 3.3. Nhận lại sau giao: lịch sử đã có bản ghi giao

Loại `POST_DELIVERY_RETURN_RECORDED` chỉ được dùng để biểu diễn hồ sơ lịch sử mà hệ thống nguồn đã xác nhận là trường hợp sau giao. Nó tham chiếu bản ghi giao và phần dữ liệu hành chính được quyết định bên ngoài bao phủ.

Điểm khác căn bản là **mốc giao vẫn đúng trong lịch sử**. Một hồ sơ phát sinh sau giao không làm mốc đó trở thành “chưa giao”. Nếu bản ghi giao từng được nhập sai, đó là trường hợp sửa sai dữ liệu với bằng chứng và phiên bản riêng, không phải lý do để đổi nhãn một hồ sơ nhận lại.

Cũng không thể suy ra từ nhãn này rằng một khoản viện phí đã giảm, tiền đã được hoàn, hay có quyền sử dụng lại bất kỳ vật phẩm nào. Mỗi kết luận nằm ở một chuỗi bằng chứng khác; các vấn đề vật chất và chuyên môn không thuộc bài.

### 3.4. Bảng so sánh tại thời điểm lập hồ sơ

| Tiêu chí | Hủy chuẩn bị | Hủy xuất | Hồ sơ nhận lại sau giao |
|---|---|---|---|
| Đối tượng tham chiếu chính | Hồ sơ chuẩn bị | Chứng từ xuất | Bản ghi giao |
| Chứng từ xuất trong lịch sử đã xác minh | Chưa có trong ca giả lập | Đã có | Liên kết theo lịch sử nguồn |
| Mốc giao đã được xác nhận | Chưa có | Chưa có | Đã có |
| Dữ liệu mới cần bảo toàn | Sự kiện kết thúc chuẩn bị | Sự kiện điều chỉnh chứng từ xuất | Hồ sơ phát sinh sau giao |
| Điều không được viết lại | Hồ sơ chuẩn bị gốc | Chứng từ xuất gốc | Sự kiện giao gốc |
| Tác động tiền tự động từ tên loại | Không | Không | Không |

**“Chưa có” phải là kết luận từ tập lịch sử đã đối chiếu đủ**, không phải vì màn hình chưa tải được dữ liệu. Nếu nguồn chưa trả lời, dữ liệu đến trễ hoặc các nguồn mâu thuẫn, kết quả là **chưa xác định**, không mặc định chọn nhánh sớm hơn.

## 4. Biểu diễn các mốc trên dòng thời gian

Sơ đồ dưới đây chỉ minh họa quan hệ giữa các bản ghi lịch sử. Mũi tên không phải hướng dẫn cấp phát, thu hồi hay tiếp nhận thuốc ngoài đời.

```mermaid
flowchart LR
    P["Hồ sơ chuẩn bị đã ghi nhận"] --> I["Chứng từ xuất đã ghi nhận"]
    I --> D["Bản ghi giao đã xác nhận"]
    P -. Quyết định nguồn đã có .-> CP["Sự kiện hủy chuẩn bị"]
    I -. Quyết định nguồn đã có .-> CI["Sự kiện hủy xuất"]
    D -. Quyết định nguồn đã có .-> R["Hồ sơ nhận lại sau giao"]
    CP --> H["Lịch sử được giữ nguyên"]
    CI --> H
    R --> H
```

Sơ đồ không nói rằng mọi hồ sơ đều đi qua tất cả các nhánh. Với một phần tham chiếu cụ thể, dữ liệu nguồn xác định nhánh nào đã xảy ra. Nhiều phần của một yêu cầu có thể có lịch sử khác nhau; không dùng một nhãn chung trên đầu yêu cầu để che mất khác biệt ở từng dòng.

### Hai thời điểm cần phân biệt

- **Thời điểm sự kiện có hiệu lực trong nguồn:** cho biết sự kiện nằm ở đâu trong lịch sử nghiệp vụ đã xác nhận.
- **Thời điểm hệ thống hiện tại tiếp nhận:** cho biết vì sao màn hình trước đó chưa hiển thị sự kiện.

Ví dụ, bản ghi giao xuất hiện sau một bản tin hủy xuất do đến trễ. Đây là xung đột cần đối chiếu nguồn, không phải căn cứ để tự xóa một trong hai. Báo cáo phải chỉ rõ thời điểm chốt dữ liệu và trạng thái chưa xác định trong lúc chờ kết luận.

## 5. Bộ dữ liệu tối thiểu để giữ đúng ngữ nghĩa

Đây là đề xuất cấu trúc hồ sơ hành chính cho bài tập, không phải yêu cầu triển khai chuẩn hay mẫu chứng từ có hiệu lực pháp lý.

| Nhóm trường | Nội dung | Tác dụng |
|---|---|---|
| Định danh | `case_id`, `event_id`, `source_system`, `source_event_id` | Phân biệt hồ sơ và nhận biết bản tin gửi lại |
| Chủ thể, ngữ cảnh | `patient_ref`, `encounter_ref`, `request_ref` | Tránh gắn nhầm lượt khám hoặc yêu cầu |
| Phạm vi | `source_line_ref`, `target_document_ref`, `target_version` | Biết sự kiện tác động phần nào và phiên bản nào |
| Phân loại nguồn | `event_type`, `source_decision_ref` | Ghi lại loại và quyết định đầu vào, không tự tạo quyết định |
| Thời gian | `effective_at`, `recorded_at` | Phân biệt lịch sử nghiệp vụ với độ trễ tiếp nhận |
| Liên kết tài chính | `charge_ref`, `adjustment_ref`, `refund_ref` nếu có | Tách khoản phí, khoản giảm và khoản tiền đã hoàn |
| Truy vết | `recorded_by`, `previous_version_ref`, `reason_code` | Giải thích thay đổi mà không ghi đè lịch sử |

`source_decision_ref` chỉ là mã tham chiếu tới quyết định đã có. Người phân tích không suy diễn tiêu chí chuyên trách từ mã đó. Chỉ đưa nội dung tối thiểu cần thiết lên màn hình theo vai trò; phần tài chính không cần đọc thông tin chuyên môn ngoài phạm vi đối chiếu.

**Ba nguyên tắc ở cấp bản ghi:**

1. Một sự kiện nhận lại sau giao phải tham chiếu đúng bản ghi giao hoặc dòng của bản ghi giao. Mã người bệnh giống nhau chưa đủ.
2. Một sự kiện điều chỉnh tài chính phải chỉ ra khoản gốc và quyết định tài chính tương ứng. Không sao chép số tiền từ một hồ sơ khác chỉ vì cùng lượt khám.
3. Bản tin được gửi lại không tạo thêm sự kiện nghiệp vụ hoặc khoản giảm. Tuy nhiên, nhật ký kỹ thuật có thể vẫn ghi nhận từng lần tiếp nhận; không xóa nhật ký để “khử trùng”.

HL7 FHIR phân biệt thông tin nguồn gốc tạo/sửa một phiên bản tài nguyên với nhật ký hoạt động kiểm toán. Sự phân biệt đó hữu ích khi thiết kế lịch sử hồ sơ và lịch sử truy cập như hai lớp bổ sung nhau. [Provenance](https://hl7.org/fhir/R4/provenance.html), [AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 6. Ba trục trạng thái không được gộp thành một chữ “xong”

| Trục | Ví dụ nhãn hành chính giả lập | Câu hỏi được trả lời |
|---|---|---|
| Hồ sơ nghiệp vụ | Đã ghi nhận hủy chuẩn bị; đã ghi nhận hủy xuất; đã ghi nhận sau giao; đang đối chiếu | Lịch sử nào đã được xác nhận? |
| Khoản phí | Chưa có khoản phí; đang chờ quyết định điều chỉnh; đã ghi khoản giảm | Số phải chịu đã thay đổi chưa? |
| Thanh toán | Chưa có giao dịch; đang chờ hoàn; hoàn đã xác nhận; đối chiếu chưa khớp | Dòng tiền nào thực sự đã xảy ra? |

Một hồ sơ có thể đã ghi nhận sự kiện sau giao nhưng chưa có quyết định giảm viện phí. Cũng có thể khoản giảm đã được ghi, trong khi hoàn tiền chưa có xác nhận. Giao diện nên hiển thị rõ từng trục, không dùng “đã hoàn trả” cho tất cả vì người dùng có thể hiểu nhầm là đã hoàn tiền.

Trong mô hình học tập này, khoản phí gốc, khoản giảm và khoản hoàn là các bản ghi sổ trừu tượng riêng. Không mô tả cách xuất hóa đơn điều chỉnh thực tế, không xác lập quyền lợi bảo hiểm và không đặt quy tắc pháp lý cho khoản hoàn.

HL7 FHIR R4 mô tả Invoice ở lớp lập hóa đơn có liên kết các khoản phí. Tham khảo này giúp định vị lớp dữ liệu tài chính, không quy định mô hình khoản giảm, quy trình hoàn tiền hay điều kiện nhận lại của bài. [HL7 FHIR R4: Invoice](https://hl7.org/fhir/R4/invoice.html).

## 7. Ba ví dụ độc lập để tránh chọn nhầm nhánh

Các ca A, B và C là **ba bộ dữ kiện tách biệt**, không cộng dồn tiền hoặc sự kiện giữa các ca.

### Ca A: hồ sơ chuẩn bị kết thúc, chưa có khoản phí

Nguồn cung cấp `PREP-A01`, xác nhận chưa có chứng từ xuất, chưa có bản ghi giao và đã có quyết định `DEC-A01` kết thúc hồ sơ chuẩn bị. Sổ tài chính của ca này không có khoản phí hay giao dịch tiền.

Kết luận: hồ sơ được phân loại **hủy chuẩn bị**. Lịch sử giữ `PREP-A01` và sự kiện liên kết tới `DEC-A01`. Khoản phí và tiền hoàn đều bằng 0 trong đúng bộ dữ kiện này; không biến kết luận của ca A thành quy tắc “hủy chuẩn bị luôn không có tiền”.

### Ca B: chứng từ xuất tồn tại, nguồn xác nhận chưa có mốc giao

Nguồn cung cấp `ISSUE-B01`, xác nhận chưa có bản ghi giao, cùng quyết định hủy xuất `DEC-B01`. Sổ giả lập đã có khoản phí 600.000 đồng, phân bổ người bệnh 200.000 đồng và bảo hiểm 400.000 đồng. Người bệnh đã nộp 200.000 đồng, bảo hiểm chưa chuyển tiền.

Bộ dữ kiện còn cung cấp **riêng** quyết định giảm toàn bộ khoản phí `FIN-B01` và khoản giảm đã được ghi. Kết quả: phí ròng bằng 0; trách nhiệm ròng của mỗi bên bằng 0. Có nghĩa vụ hoàn 200.000 đồng cho người bệnh, nhưng khi chưa có bản ghi tiền hoàn được xác nhận thì dòng tiền vẫn thể hiện 200.000 đồng đã nhận và 200.000 đồng chờ hoàn.

Kết luận: loại hồ sơ là **hủy xuất**, không phải sau giao. Việc có nghĩa vụ hoàn là do dữ kiện tài chính riêng, không phải phép suy ra từ `DEC-B01`. Không có căn cứ để ghi “đã hoàn 200.000 đồng”.

### Ca C: hồ sơ phát sinh sau bản ghi giao

Nguồn cung cấp `DEL-C01` là bản ghi giao đã xác nhận, kèm hồ sơ sau giao `RET-C01` và quyết định nguồn `DEC-C01`. Phạm vi của `RET-C01` tham chiếu một dòng cụ thể của `DEL-C01`.

Kết luận: **hồ sơ nhận lại sau giao**, không đổi `DEL-C01` thành “chưa giao” và không thay thế nó bằng một sự kiện hủy xuất. Tác động viện phí phải đọc từ quyết định tài chính riêng. Phần tiếp theo dùng chính ca C để đối chiếu số liệu.

## 8. Sản phẩm mẫu: ca C từ lịch sử hồ sơ tới sổ đối chiếu

### 8.1. Dữ kiện đầu vào đã được cho sẵn

- Người bệnh giả lập `PAT-C`, lịch hẹn `APT-C`, lượt khám `ENC-C`, yêu cầu gốc `REQ-C`.
- Các bản ghi `PREP-C01`, `ISSUE-C01`, `DEL-C01` đã tồn tại, liên kết đúng ngữ cảnh.
- `RET-C01` tham chiếu dòng `DEL-C01/L1`. Quyết định `DEC-C01` do nguồn cung cấp; nội dung ra quyết định nằm ngoài bài.
- Khoản phí gốc `CHG-C01`: **600.000 đồng**, phần người bệnh **200.000 đồng**, phần bảo hiểm **400.000 đồng**.
- Tiền đã nhận trước điều chỉnh: từ người bệnh **200.000 đồng**, từ bảo hiểm **250.000 đồng**. Không có khoản trả trước khác hay tiền thừa chưa phân bổ.
- Quyết định tài chính riêng `FIN-C01` cho phép ghi khoản giảm `ADJ-C01`: **150.000 đồng**, gồm giảm phần người bệnh **50.000 đồng**, giảm phần bảo hiểm **100.000 đồng**. Đây là phân bổ được cho sẵn, không phải quy tắc bảo hiểm thực tế.
- Bản ghi tiền hoàn `REF-C01` sau đó xác nhận **50.000 đồng** đã hoàn cho người bệnh. Không có giao dịch hoàn nào cho bảo hiểm.
- Không có thuế, phụ phí, khoản giảm khác hoặc thay đổi tỷ giá trong ca này. Tất cả số tiền tính bằng đồng Việt Nam, chỉ để học đối chiếu.

### 8.2. Chuỗi bằng chứng

```text
PAT-C → ENC-C → REQ-C
                  └─ PREP-C01 → ISSUE-C01 → DEL-C01/L1
                                               └─ RET-C01 → DEC-C01

CHG-C01 → ADJ-C01 → FIN-C01
                  └─ liên kết hồ sơ RET-C01

Khoản nhận từ PAT-C → REF-C01
                       └─ liên kết phần người bệnh của ADJ-C01
```

`APT-C` là ngữ cảnh lịch hẹn, không phải chứng từ gốc để tạo khoản giảm. Nếu lịch hẹn có nhãn “đã hủy” thì nhãn đó không xóa `ENC-C`, `DEL-C01` hoặc `CHG-C01`. Tương tự, không thay phiên bản kết quả của nghiệp vụ khác chỉ vì đã xuất hiện `RET-C01`.

### 8.3. Đối chiếu trách nhiệm và dòng tiền

| Chỉ tiêu | Người bệnh | Bảo hiểm | Tổng |
|---|---:|---:|---:|
| Phải chịu ban đầu | 200.000 | 400.000 | 600.000 |
| Khoản giảm được cho sẵn | 50.000 | 100.000 | 150.000 |
| Phải chịu sau điều chỉnh | 150.000 | 300.000 | 450.000 |
| Đã thu trước hoàn | 200.000 | 250.000 | 450.000 |
| Đã hoàn có xác nhận | 50.000 | 0 | 50.000 |
| Tiền nhận ròng | 150.000 | 250.000 | 400.000 |
| Còn phải thu | 0 | 50.000 | 50.000 |
| Còn phải hoàn | 0 | 0 | 0 |

Các phép đối chiếu:

```text
Phí ròng = 600.000 - 150.000 = 450.000
Phần người bệnh ròng = 200.000 - 50.000 = 150.000
Phần bảo hiểm ròng = 400.000 - 100.000 = 300.000

Tiền nhận ròng = 200.000 + 250.000 - 50.000 = 400.000
Còn phải thu bảo hiểm = 300.000 - 250.000 = 50.000

Phí ròng = Tiền nhận ròng + Còn phải thu - Còn phải hoàn
450.000 = 400.000 + 50.000 - 0
```

Ngay sau khi `ADJ-C01` được ghi nhưng **trước** xác nhận `REF-C01`, hệ thống vẫn giữ tiền nhận ròng 450.000 đồng, còn phải thu bảo hiểm 50.000 đồng và còn phải hoàn người bệnh 50.000 đồng. Phép đối chiếu vẫn đúng: `450.000 = 450.000 + 50.000 - 50.000`. Không lấy số tiền dự kiến hoàn trừ vào dòng tiền đã xảy ra.

Khoản bảo hiểm 50.000 đồng còn phải thu không được cộng sang người bệnh để làm hồ sơ “khớp tiền”. Muốn thay đổi bên chịu phải có một quyết định tài chính khác được cung cấp và lưu vết; bài không đặt tiêu chí cho quyết định đó.

### 8.4. Điều kiện nhận biết báo cáo ca C đúng

- Báo cáo còn truy được `DEL-C01/L1`; mốc giao không bị xóa.
- `RET-C01`, `ADJ-C01` và `REF-C01` là ba đối tượng khác nhau, liên kết rõ ràng.
- Tổng giảm 150.000 đồng chỉ được tính một lần, dù nguồn gửi lại cùng sự kiện.
- Màn hình xác nhận người bệnh đã được hoàn 50.000 đồng chỉ sau khi có `REF-C01`.
- Phần bảo hiểm còn phải thu 50.000 đồng vẫn hiển thị riêng; hồ sơ hành chính đã ghi nhận không đồng nghĩa sổ tài chính đã tất toán.
- Không hiển thị hay suy ra bất kỳ trạng thái chất lượng, khả năng tái sử dụng hoặc cách xử lý vật phẩm nào từ ca đối chiếu.

### 8.5. Vì sao thiết kế như vậy?

1. **Liên kết ở cấp dòng và phiên bản:** `RET-C01` gắn với `DEL-C01/L1`, không chỉ với `PAT-C`, vì cùng một chủ thể có thể có nhiều lượt khám và nhiều dòng chứng từ. Khi bản ghi gốc có phiên bản sửa sai do nguồn cung cấp, báo cáo phải giữ phiên bản từng được dùng và chỉ ra liên kết thay thế.
2. **Ba lớp bằng chứng độc lập:** `DEC-C01` giải thích loại hồ sơ, `FIN-C01` giải thích khoản giảm, `REF-C01` chứng minh tiền hoàn đã xác nhận. Tách ba lớp ngăn việc dùng một sự kiện hành chính để tự tạo tác động tiền.
3. **Đối chiếu theo từng bên trước khi cộng tổng:** người bệnh đã trả đủ phần ròng 150.000 đồng, trong khi bảo hiểm còn thiếu 50.000 đồng. Chỉ nhìn tổng tiền sẽ che mất bên còn phải thu hoặc còn phải hoàn.
4. **Giữ phiên bản và nhận diện bản tin gửi lại:** cặp `source_system` + `source_event_id` nhận diện một sự kiện nguồn trong mô hình này. Bản tin cùng khóa, cùng nội dung không tạo khoản giảm mới; cùng khóa nhưng khác nội dung cần giữ dấu vết xung đột, không ghi đè phiên bản đã dùng.

### 8.6. Bộ tiêu chí nghiệm thu đầu-cuối và nhánh ngoại lệ

Đầu ra mẫu gồm chuỗi chứng từ ở mục 8.2, sổ đối chiếu ở mục 8.3 và các tiêu chí dưới đây. Đây là yêu cầu cho báo cáo dữ liệu lịch sử giả lập, không phải quy trình thực hiện giao hay nhận vật phẩm.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| C-01 | Có `DEL-C01/L1`, `RET-C01` và `DEC-C01` đã được nguồn xác nhận | Lập báo cáo hồ sơ ca C | Hiển thị loại sau giao; truy được dòng giao gốc, lượt khám và yêu cầu; không xóa hay đổi mốc giao thành chưa giao |
| C-02 | `ADJ-C01` đã ghi theo `FIN-C01`, chưa có xác nhận `REF-C01` | Chốt báo cáo trước hoàn | Phí ròng 450.000; tiền nhận ròng 450.000; còn phải thu bảo hiểm 50.000; còn phải hoàn người bệnh 50.000; không ghi đã hoàn |
| C-03 | Có thêm `REF-C01` xác nhận đã hoàn 50.000 cho người bệnh | Chốt báo cáo sau hoàn | Tiền nhận ròng 400.000; còn phải thu bảo hiểm 50.000; còn phải hoàn 0; các phần phải chịu vẫn là 150.000 và 300.000 |
| C-04 | Bản tin nguồn của `RET-C01` hoặc `ADJ-C01` đã được ghi nhận | Nhận lại cùng khóa nguồn và cùng nội dung | Giữ một sự kiện nghiệp vụ và một khoản giảm; ghi nhận lần tiếp nhận kỹ thuật nếu cần; sổ không thay đổi |
| C-05 | Một thông điệp mới dùng lại khóa nguồn nhưng trỏ sang dòng giao khác | Đối chiếu thông điệp với bản đã lưu | Đánh dấu xung đột, giữ dấu vết cả hai nội dung; không đổi dòng gốc hay cộng khoản giảm lần hai để đóng hồ sơ |
| C-06 | Tài khoản chỉ có quyền xem hồ sơ hành chính | Tài khoản yêu cầu ghi khoản giảm hoặc xác nhận tiền hoàn | Từ chối ghi vượt quyền, lưu nhật ký quyết định truy cập; khoản phí và tiền nhận ròng không đổi |

**Nhánh thiếu bằng chứng tài chính:** nếu báo cáo chỉ có `RET-C01` và `DEC-C01`, chưa nhận `FIN-C01` hoặc `ADJ-C01`, phải hiển thị chưa đủ căn cứ xác nhận khoản giảm; không tự tính giảm 150.000 từ tên loại hồ sơ. Nếu báo cáo chỉ có dữ liệu đến bước C-02, trạng thái hồ sơ có thể đã ghi nhận nhưng trạng thái thanh toán vẫn còn phải hoàn. Mỗi lần chốt cần ghi thời điểm và các phiên bản nguồn được dùng để giải thích vì sao hai báo cáo khác số dư.

## 9. Ngoại lệ dữ liệu cần biểu diễn rõ

| Tình huống trong tập hồ sơ | Cách thể hiện ở lớp hành chính | Điều không được tự làm |
|---|---|---|
| Có yêu cầu hủy nhưng chưa có quyết định nguồn | Chờ thông tin quyết định | Hiển thị đã hủy hoặc tự tạo khoản giảm |
| Không tìm thấy mốc giao vì nguồn mất kết nối | Chưa xác định, có trạng thái lỗi đối chiếu | Kết luận chắc chắn chưa giao |
| Cùng một sự kiện được nhận hai lần | Một sự kiện nghiệp vụ, nhiều lần tiếp nhận kỹ thuật nếu cần | Nhân đôi hồ sơ hoặc khoản giảm |
| Mã sự kiện trùng nhưng nội dung khác | Xung đột dữ liệu, giữ dấu vết hai thông điệp | Ghi đè im lặng bằng bản đến sau |
| Mốc giao đến trễ, xung đột với phân loại hủy xuất | Đánh dấu phân loại cần đối chiếu lại, giữ phiên bản trước | Tự chuyển thành sau giao hoặc xóa mốc giao |
| Hồ sơ cùng người bệnh nhưng khác lượt khám | Giữ riêng các liên kết ngữ cảnh | Dùng một khoản giảm bù sang hồ sơ kia |
| Một dòng có nhiều điều chỉnh lịch sử | Đối chiếu tổng khoản giảm với phạm vi và giá trị gốc đã cho | Tính lại toàn bộ khoản gốc cho mỗi lần |
| Có khoản giảm nhưng chưa có tiền hoàn xác nhận | Hiển thị khoản còn phải hoàn | Gắn nhãn đã hoàn tiền |
| Giao dịch hoàn có trạng thái chưa rõ | Chờ đối chiếu kết quả giao dịch | Ghi thêm giao dịch tiền chỉ để đóng hồ sơ |
| Bản ghi nguồn được xác nhận là nhập sai | Giữ liên kết phiên bản sửa sai và lý do được cung cấp | Dùng loại nhận lại sau giao để che lỗi nhập |

Trong một dòng có nhiều điều chỉnh, không chỉ cần chặn tổng giảm vượt giá trị gốc. Hai khoản có thể cùng điều chỉnh một phạm vi mặc dù tổng chưa vượt. Vì vậy, phải giữ cả phạm vi dòng, mã quyết định và liên kết khoản gốc để nhận diện chồng lấn; không tự động hợp thức hóa khoản thứ hai từ việc “vẫn còn số dư”.

## 10. Quyền truy cập và trách nhiệm trên hồ sơ

Ma trận dưới đây là thiết kế quyền cho hệ thống học tập giả lập, không phải quy định nghề nghiệp áp dụng cho mọi cơ sở.

| Vai trò trong mô hình | Thông tin cần đọc | Quyền ghi giới hạn |
|---|---|---|
| Người ghi nhận hành chính | Mã chủ thể, lượt khám, chứng từ mục tiêu, quyết định nguồn trong phạm vi được giao | Lập bản ghi hành chính theo quyết định đã có; không quyết định tiêu chí chuyên trách |
| Người đối chiếu tài chính | Khoản gốc, phân bổ từng bên, khoản giảm và giao dịch tiền liên quan | Ghi dữ liệu tài chính có quyết định riêng; không sửa mốc giao để cân sổ |
| Người xử lý định danh | Liên kết chủ thể gốc và chủ thể thống nhất | Quản lý liên kết định danh được phân quyền; không sửa số tiền hoặc xóa lịch sử chứng từ |
| Người kiểm tra lịch sử | Các liên kết, phiên bản và nhật ký trong phạm vi được cấp | Chỉ đọc hoặc ghi kết luận kiểm tra riêng; không ghi đè chứng từ gốc |
| Tài khoản tích hợp | Dữ liệu của nguồn và phạm vi đã được cấp | Gửi sự kiện có định danh nguồn; không dùng một quyền chung để tự phê duyệt mọi lớp dữ liệu |

Quyền xem hồ sơ không tự bao gồm quyền tạo khoản giảm hoặc xác nhận tiền hoàn. Mỗi lần thay đổi phải gắn người/tài khoản thực hiện và nguồn quyết định tương ứng. Quyền đọc nhật ký cũng cần giới hạn vì nhật ký có thể chứa định danh và chi tiết truy cập nhạy cảm.

Nếu quyết định nguồn được thay thế bởi một phiên bản khác, lịch sử cần chỉ ra phiên bản cũ, phiên bản thay thế và các báo cáo bị ảnh hưởng. Điều đó là yêu cầu truy vết dữ liệu, không phải quyền tự thay đổi nội dung quyết định.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng một trạng thái “Hủy” cho mọi hồ sơ | Bỏ qua đối tượng tham chiếu; người đọc không biết lịch sử nào đã kết thúc hay tiền đã thay đổi chưa | Sai: chỉ lưu `Hủy`. Đúng: lưu loại sự kiện, chứng từ mục tiêu và ba trục hành chính, khoản phí, thanh toán riêng |
| Thấy chứng từ xuất là ghi đã giao | Đồng nhất hai mốc dữ liệu; phân loại nhầm hủy xuất thành sau giao | Đọc bản ghi giao đã xác nhận và phiên bản nguồn. Khi nguồn chưa trả lời, hiển thị chưa xác định thay vì suy từ `ISSUE-B01` |
| Đổi mốc giao thành chưa giao khi có hồ sơ sau giao | Coi sự kiện mới là phép quay lùi; làm mất khả năng giải thích chứng từ cũ | Giữ `DEL-C01/L1`, thêm liên kết `RET-C01`; nếu nguồn xác nhận nhập sai thì dùng lịch sử sửa sai riêng, không đổi nghĩa hồ sơ nhận lại |
| Có khoản giảm là ghi đã hoàn tiền | Trộn trách nhiệm tài chính với dòng tiền; báo sai tiền nhận ròng | Trước `REF-C01`, giữ tiền nhận ròng 450.000 và khoản phải hoàn 50.000. Chỉ sau xác nhận tiền hoàn mới ghi ròng 400.000 |
| Chuyển 50.000 bảo hiểm còn thiếu sang người bệnh | Muốn làm số dư bằng 0 mà bỏ qua phân bổ gốc; thu sai bên trong mô hình | Giữ phần bảo hiểm còn phải thu riêng. Chỉ phản ánh thay đổi bên chịu khi có quyết định tài chính khác được cung cấp và truy vết |
| Dùng nhãn hồ sơ để kết luận về vật phẩm ngoài đời | Nhầm hồ sơ hành chính với đánh giá chuyên trách; vượt khỏi bằng chứng và phạm vi bài | Chỉ báo loại hồ sơ, liên kết, phiên bản và sổ tiền; bỏ mọi kết luận chất lượng, cách xử lý hoặc khả năng sử dụng vật phẩm |

## Bài thực hành

### Bài 1: xác định đối tượng tham chiếu

Ba bộ hồ sơ độc lập có dữ kiện sau:

1. `H1` có hồ sơ chuẩn bị; nguồn xác nhận không có chứng từ xuất, không có bản ghi giao và cung cấp quyết định kết thúc chuẩn bị.
2. `H2` có chứng từ xuất; nguồn xác nhận không có bản ghi giao và cung cấp quyết định hủy xuất.
3. `H3` có bản ghi giao đã xác nhận và một hồ sơ sau giao có quyết định riêng.

Với mỗi bộ hồ sơ, ghi loại hồ sơ hành chính, đối tượng tham chiếu chính và một dữ kiện tài chính còn thiếu nếu muốn kết luận “đã hoàn tiền”.

### Bài 2: đối chiếu dòng tiền chưa hoàn

Một ca độc lập có phí gốc 900.000 đồng: người bệnh chịu 300.000 đồng, bảo hiểm chịu 600.000 đồng. Tiền đã nhận tương ứng là 300.000 đồng và 400.000 đồng. Một khoản giảm đã được ghi theo quyết định có sẵn, giảm người bệnh 60.000 đồng và bảo hiểm 120.000 đồng. Chưa có bản ghi tiền hoàn nào, không có khoản khác.

Tính phí ròng, trách nhiệm ròng của từng bên, tiền nhận ròng, còn phải thu và còn phải hoàn. Giải thích vì sao chưa được báo “đã hoàn 60.000 đồng”.

### Bài 3: đọc dữ liệu đến trễ

Màn hình đang hiển thị hủy xuất vì tập dữ liệu tại lần chốt trước chưa có mốc giao. Một bản ghi giao có hiệu lực trước đó vừa được nguồn bổ sung; quyết định giải quyết xung đột chưa được cung cấp.

Nêu trạng thái cần hiển thị, các liên kết phải giữ và hai hành động tự động sẽ làm sai lịch sử.

### Bài 4: thiết kế nghiệm thu bản tin và quyền ghi

Ca D độc lập có bản ghi giao lịch sử `DEL-D/L2` thuộc `ENC-D`. Thông điệp thứ nhất từ `SRC-D` có mã sự kiện `D-77`, liên kết hồ sơ sau giao `RET-D` với `DEL-D/L2` và quyết định nguồn `DEC-D` đã có. Thông điệp thứ hai giữ nguyên khóa nguồn và toàn bộ nội dung. Thông điệp thứ ba cũng dùng khóa `SRC-D/D-77` nhưng đổi đối tượng tham chiếu thành `DEL-X/L1` thuộc lượt khám khác. Không có quyết định tài chính hoặc bản ghi giảm/hoàn tiền trong tập dữ kiện. Tài khoản `ADMIN-D` chỉ có quyền ghi nhận hồ sơ hành chính trong `ENC-D`, không có quyền ghi tài chính.

Lập bảng ba dòng mô tả kết quả tiếp nhận từng thông điệp; viết ba tiêu chí Given–When–Then cho gửi lại giống hệt, xung đột nội dung và yêu cầu ghi tài chính vượt quyền. Chỉ ra các định danh và dấu vết phải giữ để báo cáo không nhận nhầm lượt khám. Không đề xuất cách xử lý vật phẩm hay tự bổ sung quyết định nguồn.

<details>
<summary>Gợi ý tự đối chiếu bài tập</summary>

**Bài 1:** H1 là hủy chuẩn bị, tham chiếu hồ sơ chuẩn bị; H2 là hủy xuất, tham chiếu chứng từ xuất; H3 là hồ sơ nhận lại sau giao, tham chiếu bản ghi giao. Cả ba đều thiếu bằng chứng giao dịch tiền hoàn được xác nhận. Để tính khoản phải hoàn, còn cần khoản phí, tiền đã nhận và quyết định điều chỉnh tài chính liên quan; tên loại hồ sơ chưa đủ.

**Bài 2:** Tổng giảm là 180.000 đồng; phí ròng 720.000 đồng. Người bệnh chịu ròng 240.000 đồng, bảo hiểm chịu ròng 480.000 đồng. Tiền nhận ròng vẫn là 700.000 đồng vì chưa có tiền hoàn được xác nhận. Còn phải thu bảo hiểm 80.000 đồng; còn phải hoàn người bệnh 60.000 đồng. Đối chiếu: `720.000 = 700.000 + 80.000 - 60.000`. Khoản giảm không thay thế chứng từ tiền hoàn.

**Bài 3:** Hiển thị xung đột/chờ đối chiếu, kèm thời điểm chốt. Giữ chứng từ xuất, bản ghi giao, phân loại cũ, nguồn và các phiên bản liên quan. Không xóa bản ghi giao; không tự đổi hồ sơ thành sau giao hoặc tạo khoản giảm/hoàn tiền để hợp thức hóa dữ liệu.

**Bài 4:** Một bảng kết quả đạt yêu cầu:

| Lần nhận | Kết quả ở hồ sơ lịch sử | Tác động sổ tài chính |
|---|---|---|
| 1 | Ghi nhận một hồ sơ sau giao theo `DEC-D`, trỏ đúng `DEL-D/L2` trong `ENC-D` | Không tạo khoản giảm hoặc hoàn vì thiếu bằng chứng tài chính |
| 2 | Nhận diện cùng `SRC-D/D-77`, cùng nội dung; giữ một sự kiện nghiệp vụ và dấu vết lần nhận | Không nhân đôi bất kỳ bản ghi tài chính nào |
| 3 | Đánh dấu xung đột cùng khóa khác nội dung; giữ nội dung ban đầu và thông điệp xung đột riêng | Không ghi đè liên kết sang lượt khám khác hoặc tự tạo tác động tiền |

Ba tiêu chí mẫu: (1) **Given** sự kiện thứ nhất đã lưu, **When** nhận lần hai giống hệt, **Then** chỉ có một `RET-D` được tính, vì gửi lại kỹ thuật không phải sự kiện mới. (2) **Given** khóa `SRC-D/D-77` đã gắn `DEL-D/L2`, **When** nhận lần ba trỏ `DEL-X/L1`, **Then** đánh dấu xung đột và không thay bản gốc, vì cùng khóa không chứng minh hai nội dung đều hợp lệ. (3) **Given** `ADMIN-D` chỉ có quyền hành chính, **When** yêu cầu ghi khoản giảm hoặc xác nhận tiền hoàn, **Then** từ chối, lưu nhật ký và không đổi sổ, vì quyền ghi hành chính không cấp quyền ghi tài chính.

Giữ `SRC-D`, `D-77`, `RET-D`, `DEC-D`, dòng và phiên bản nguồn, `ENC-D`, hai nội dung xung đột, thời điểm hiệu lực/tiếp nhận và tài khoản thực hiện. Không coi `DEL-X/L1` là phiên bản sửa sai đã được xác nhận. Không suy ra số tiền giảm hoặc “đã hoàn” từ việc thiếu dữ liệu tài chính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hủy lịch hẹn không đủ để kết luận chứng từ xuất hoặc bản ghi giao đã bị hủy?
2. Thiếu mốc giao do nguồn mất kết nối khác gì với nguồn xác nhận chưa có mốc giao?
3. Bằng chứng nào phân biệt khoản giảm đã ghi với tiền hoàn đã xác nhận?
4. Vì sao tổng tiền nhận ròng khớp tổng phí vẫn chưa chứng minh từng bên đã hoàn tất nghĩa vụ?
5. Nguồn gốc phiên bản và nhật ký truy cập trả lời hai câu hỏi khác nhau như thế nào?
6. Vì sao tổng giảm chưa vượt giá trị gốc vẫn chưa đủ để chấp nhận một khoản điều chỉnh tiếp theo?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lịch hẹn chỉ là ngữ cảnh đặt lịch, còn chứng từ xuất và bản ghi giao có định danh, sự kiện và quyết định nguồn riêng. Hủy đối tượng trước không tự xóa lịch sử đối tượng sau.
2. Mất kết nối là thiếu bằng chứng nên kết quả phải là chưa xác định. Xác nhận chưa có mốc giao là dữ kiện đã đối chiếu trong phạm vi và thời điểm chốt, mới có thể dùng cùng các dữ kiện khác để phân loại.
3. Khoản giảm có liên kết khoản phí gốc và quyết định tài chính riêng; tiền hoàn cần bản ghi giao dịch hoàn đã được xác nhận. Hai bằng chứng có thể xuất hiện ở hai thời điểm, nên không được dùng thay nhau.
4. Một bên có thể trả thừa trong khi bên kia còn thiếu với cùng độ lớn, làm số tổng bằng nhau. Cần đối chiếu trách nhiệm và tiền của từng bên trước khi cộng tổng, không tự bù chéo nghĩa vụ.
5. Nguồn gốc phiên bản giải thích dữ liệu hiện có được tạo hoặc sửa từ đâu, bởi ai và liên quan phiên bản nào. Nhật ký truy cập giải thích ai đã đọc hoặc tác động gì, lúc nào, thành công hay bị từ chối; nó bổ sung chứ không thay thế nguồn gốc dữ liệu.
6. Hai khoản có thể cùng giảm một phạm vi dòng hoặc cùng một quyết định dù tổng tiền chưa vượt khoản gốc. Phải đối chiếu phạm vi, định danh quyết định, khoản gốc và lịch sử để nhận diện trùng hoặc chồng lấn thay vì chỉ kiểm tra giới hạn tổng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ xác định được đối tượng tham chiếu là hồ sơ chuẩn bị, chứng từ xuất hay dòng giao, không chỉ có nhãn “Hủy”.
- [ ] Phân loại dựa trên lịch sử nguồn đã xác nhận và thời điểm chốt; dữ liệu mất kết nối hoặc mâu thuẫn có nhãn chưa xác định.
- [ ] Mã chủ thể, lịch hẹn, lượt khám, yêu cầu và dòng chứng từ không bị dùng thay thế nhau; gộp định danh không xóa mã gốc.
- [ ] Sự kiện gốc, quyết định nguồn và các phiên bản sửa sai vẫn truy được sau khi ghi hồ sơ mới.
- [ ] Hồ sơ hành chính, khoản phí và thanh toán hiển thị thành ba trục, không dùng một nhãn “xong” chung.
- [ ] Khoản giảm trỏ đúng khoản gốc, phạm vi và quyết định tài chính riêng; không suy số tiền từ tên loại hồ sơ.
- [ ] Chỉ ghi tiền hoàn đã xảy ra khi có bản ghi hoàn xác nhận; giao dịch chưa rõ vẫn chờ đối chiếu.
- [ ] Sổ ca C đúng cả trước và sau hoàn: phí ròng bằng tiền nhận ròng cộng còn phải thu trừ còn phải hoàn, đồng thời từng bên khớp riêng.
- [ ] Bản tin giống hệt không nhân đôi hồ sơ hoặc khoản giảm; cùng khóa khác nội dung giữ dấu vết xung đột.
- [ ] Quyền đọc, ghi hành chính, ghi khoản giảm, xác nhận tiền hoàn và xem nhật ký được kiểm chứng riêng bằng ca bị từ chối vượt quyền.
- [ ] Phần bảo hiểm còn phải thu không tự chuyển sang người bệnh; các điều chỉnh chồng lấn được nhận diện theo phạm vi chứ không chỉ theo tổng tiền.
- [ ] Mọi ví dụ chỉ dùng hồ sơ giả lập và sổ đối chiếu; không có chỉ dẫn hoặc kết luận về đánh giá, xử lý hay sử dụng vật phẩm ngoài đời.

## Tổng kết

Ba nhãn khác nhau vì chúng gắn với ba vị trí khác nhau trong lịch sử hành chính: hồ sơ chuẩn bị, chứng từ xuất và bản ghi giao. Một hồ sơ phát sinh sau giao không xóa sự kiện giao. Một sự kiện nghiệp vụ không tự chứng minh đã giảm viện phí, và một khoản giảm không chứng minh tiền đã hoàn.

Đối với người phân tích nghiệp vụ, kết quả cần đạt là **đúng đối tượng, đúng liên kết, đúng phiên bản và đúng phần tài chính từng bên**, trong khi mọi quyết định chuyên trách và việc xử lý thuốc ngoài đời vẫn nằm ngoài mô hình của bài.

## Tài liệu tham khảo

- [HL7 FHIR R4 — Workflow](https://hl7.org/fhir/R4/workflow.html): phân biệt yêu cầu với sự kiện, quan hệ giữa các bản ghi workflow.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc tạo/sửa tài nguyên và liên kết phiên bản.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): nhật ký hoạt động và kiểm toán truy cập.
- [HL7 FHIR R4 — Invoice](https://hl7.org/fhir/R4/invoice.html): lớp dữ liệu lập hóa đơn và liên kết khoản phí.

Các nguồn trên được dùng cho khái niệm mô hình dữ liệu. Chúng không đặt ra ba loại hồ sơ nội bộ, số tiền, phân bổ bảo hiểm, quyền hoàn tiền hoặc quy trình xử lý thuốc của các ca giả lập trong bài.

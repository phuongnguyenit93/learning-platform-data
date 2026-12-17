# Đối chiếu thuốc đã giao với phiếu xuất kho và khoản thu

> **Trọng tâm bài học:** Đối chiếu từng dòng bằng chứng giao nhận, xuất ghi sổ, viện phí và thanh toán để chỉ ra chênh lệch còn tồn tại ở đâu. **Nguyên tắc cốt lõi:** Chỉ kết luận theo bằng chứng có hiệu lực trong cùng ảnh chụp; khớp chứng từ không đồng nghĩa đã thu đủ tiền, và số dư của các bên không được bù trừ để che nghĩa vụ còn lại.

## Mục tiêu học tập

- Truy vết một dòng giao nhận giả lập về đúng hồ sơ, lượt khám, dòng yêu cầu và các chứng từ liên quan mà không dùng lịch hẹn làm khóa thay thế.
- Tính chênh lệch số lượng ở cấp dòng, phát hiện trường hợp tổng số khớp nhưng hai mã lệch ngược chiều.
- Phân biệt và tính giá trị phải trả, trách nhiệm người bệnh/bên bảo hiểm giả lập, tiền đã phân bổ, khoản hoàn và công nợ còn lại.
- Thiết kế đầu ra ngoại lệ có bằng chứng, người phê duyệt và phiên bản báo cáo, không sửa ngầm dữ liệu lịch sử để ép khớp.
- Kiểm chứng nhập lặp, dữ liệu đến muộn và quyền xem theo nhiệm vụ bằng tiêu chí chấp nhận có kết quả quan sát được.

## 1. Bối cảnh và phạm vi

> **Phạm vi:** Bài học phân tích hồ sơ nghiệp vụ và chứng từ **giả lập đã phát sinh trong quá khứ**. Các mã `MH-A`, `MH-B` và đơn vị `ĐVMP` hoàn toàn trừu tượng, không đại diện thuốc, dạng bào chế hay liều dùng. Số tiền chỉ là dữ liệu học tập. Bài không hướng dẫn cấp phát, bảo quản, mua bán, xử lý vật lý hoặc quản lý tồn kho thuốc thật; không đưa ra chẩn đoán hay điều trị.

Trong vận hành cơ sở y tế, câu “đã giao và đã thu” dễ che khuất ba sự kiện độc lập: có bằng chứng giao nhận, có chứng từ xuất được ghi sổ, và có tiền được ghi nhận đúng đối tượng chịu phí. Một phiếu thu không chứng minh đã giao. Một phiếu xuất kho không tự chứng minh người nhận đã nhận. Một bản ghi giao nhận hoàn tất cũng không chứng minh mọi bên đã thanh toán.

Đối chiếu ở đây là tái dựng và giải thích mối liên hệ giữa **bản ghi giao nhận, phiếu xuất kho kế toán và dòng viện phí**, sau đó tách phần phải thu, thực thu, đã hoàn và còn chờ xử lý của từng bên. Kết quả đúng không nhất thiết là mọi số dư bằng không; một khoản phải thu bảo hiểm có căn cứ vẫn có thể tồn tại trong một bộ chứng từ đã khớp.

## 2. Ba lớp bằng chứng phải tách riêng

| Lớp | Câu hỏi đối chiếu | Bằng chứng trong bộ dữ liệu giả lập | Không được suy ra chỉ từ lớp này |
|---|---|---|---|
| Giao nhận | Dòng nào có xác nhận đã giao, cho ai, thuộc lượt nào? | Mã bản ghi giao nhận, dòng, phiên bản, số lượng trừu tượng, trạng thái và tham chiếu xác nhận | Đã thu tiền; đúng giá; bên bảo hiểm đã trả |
| Xuất ghi sổ | Phiếu xuất kế toán nào đã ghi nhận dòng đó? | Mã phiếu, dòng, trạng thái ghi sổ, số lượng, tham chiếu điều chỉnh đã duyệt | Người nhận đã nhận; tồn kho vật lý đúng |
| Viện phí và thanh toán | Dòng phí nào được tính, ai chịu, khoản tiền nào được phân bổ? | Dòng tính phí, phân chia trách nhiệm, chứng từ thu/hoàn, phân bổ thanh toán | Đã giao; có quyền hưởng bảo hiểm thực tế |

“Xuất ghi sổ” trong bài chỉ là nội dung trên chứng từ lịch sử. Đối chiếu số liệu này **không phải** kiểm kê, kiểm định hay hướng dẫn thao tác kho thực tế. Nếu hồ sơ không đủ, kết luận là thiếu bằng chứng, không tự khẳng định có thất thoát hay đã giao sai.

HL7 FHIR R4 phân biệt bản ghi `MedicationDispense` với các tài nguyên yêu cầu và ghi nhận sử dụng. Đó là một tham chiếu hữu ích để không đánh đồng các sự kiện; bài chỉ dùng ý niệm sự kiện, chủ thể và ngữ cảnh, không triển khai nội dung lâm sàng của tài nguyên. [HL7 FHIR R4: MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html).

### 2.1. Đúng người chưa đủ, phải đúng ngữ cảnh

| Đối tượng | Vai trò trong đối chiếu |
|---|---|
| Hồ sơ người bệnh | Xác định chủ thể; giữ được định danh gốc và ánh xạ đã được duyệt nếu có gộp hồ sơ trùng |
| Lịch hẹn | Bằng chứng kế hoạch đến; hai lịch hẹn trùng không đồng nghĩa hai lượt thực tế hay hai lần phát sinh phí |
| Lượt khám | Ngữ cảnh vận hành thực tế để gom các dòng liên quan; một người có thể có nhiều lượt |
| Chỉ định/yêu cầu | Chỉ ra dòng yêu cầu nghiệp vụ mà chứng từ đang tham chiếu; không thay cho bằng chứng đã giao |
| Kết quả | Đối tượng riêng có thể được điều chỉnh và có phiên bản; không dùng việc có kết quả để tự xác nhận đã giao hoặc đã thu |
| Dòng giao nhận | Bằng chứng nghiệp vụ cần đối chiếu với phiếu xuất ghi sổ và dòng phí |

Không nối chứng từ chỉ bằng tên người, ngày sinh, tổng tiền hoặc ngày gần nhau. Hai người có thể trùng tên; hai lượt có thể cùng ngày; hai khoản thu có thể cùng số tiền.

Khóa đối chiếu được thiết kế cho ca học tập gồm: cơ sở giả lập, định danh chủ thể đã xác minh, lượt khám, dòng yêu cầu, mã hàng trừu tượng và đơn vị. Mã chứng từ, dòng, hệ thống nguồn và phiên bản giúp xác định từng bằng chứng cụ thể. Nếu thiếu thành phần bắt buộc, đưa vào hàng chờ làm rõ thay vì tự ghép gần đúng.

### 2.2. Quan hệ nhiều-nhiều là nơi dễ đếm trùng

Một dòng giao nhận có thể được liên kết với nhiều dòng chứng từ kế toán; một khoản thu có thể thanh toán nhiều dòng phí. Ngược lại, một dòng phí có thể nhận tiền từ nhiều khoản thu và nhiều bên.

Vì vậy cần **bảng phân bổ** thay vì giả định mọi liên kết đều một-một:

- Liên kết số lượng: mã dòng giao nhận, mã dòng phiếu xuất, số lượng trừu tượng được đối chiếu và căn cứ liên kết.
- Liên kết viện phí: mã dòng giao nhận, mã dòng phí, phần giá trị được giải thích bởi liên kết.
- Phân bổ thanh toán: mã giao dịch thu/hoàn, dòng phí, bên chịu phí và số tiền phân bổ.
- Lưu người xác nhận, trạng thái, phiên bản và lý do điều chỉnh của mỗi liên kết.

Không cộng tổng số lượng giao nhận sau khi trải dữ liệu qua mọi khoản thu. Ví dụ, dòng giao nhận `6 ĐVMP` liên kết hai khoản thanh toán sẽ xuất hiện hai lần trong bảng phẳng; tổng thành `12` là lỗi nhân bản do phép nối, không phải hai lần giao. Tổng hợp độc lập từng lớp theo khóa nghiệp vụ trước khi đối chiếu qua bảng phân bổ.

## 3. Bộ dữ liệu tối thiểu và thời điểm chốt

Đây là các yêu cầu thông tin cho báo cáo giả lập, không phải một bộ trường FHIR bắt buộc hoặc biểu mẫu pháp lý.

| Nhóm | Thông tin cần có | Mục đích |
|---|---|---|
| Nguồn | Hệ thống nguồn, mã sự kiện/chứng từ, dòng, phiên bản | Chống đếm trùng và truy lại nguồn |
| Ngữ cảnh | Cơ sở, hồ sơ gốc, hồ sơ quy chiếu, lượt, dòng yêu cầu | Tránh gán nhầm người/lượt |
| Giao nhận | Mã hàng trừu tượng, đơn vị, số lượng, trạng thái, tham chiếu xác nhận | Xác định lượng có bằng chứng hợp lệ |
| Xuất ghi sổ | Dòng phiếu xuất, lượng, trạng thái, dòng đảo/điều chỉnh tham chiếu bản gốc | Tính lượng ròng trên sổ chứng từ |
| Tính phí | Dòng phí, phiên bản quy tắc giá giả lập, số lượng tính phí, đơn giá, điều chỉnh | Giải thích giá trị phải trả |
| Trách nhiệm | Bên chịu phí, giá trị đã được xác lập, trạng thái xác lập | Không coi dự kiến bảo hiểm là trách nhiệm đã chốt |
| Thanh toán | Mã giao dịch, loại thu/hoàn, trạng thái, tiền tệ, phân bổ và bằng chứng xác nhận | Phân biệt đã yêu cầu với đã hoàn tất |
| Thời gian | Thời điểm nghiệp vụ, thời điểm được ghi nhận vào hệ thống | Xử lý chứng từ đến muộn |
| Quản trị | Người tạo/duyệt, lý do, tham chiếu chứng cứ, phiên bản báo cáo | Giải trình và kiểm tra độc lập |

### 3.1. Một báo cáo phải nói rõ nó biết những gì

Giả sử bộ dữ liệu học tập có thời điểm nghiệp vụ chốt là `T0`. Báo cáo còn cần thời điểm dữ liệu đã nhận tới là `S0` và phạm vi các nguồn đã phản hồi. Một phiếu có thời điểm nghiệp vụ trước `T0` nhưng chỉ được nhập sau `S0` chưa có mặt trong ảnh chụp đầu tiên.

Phân biệt:

1. **Chờ dữ liệu:** nguồn chưa xác nhận đã gửi đủ; chưa đủ điều kiện kết luận thiếu chứng từ.
2. **Thiếu liên kết:** đã có chứng từ nhưng không nối được về đúng dòng.
3. **Lệch có bằng chứng:** các nguồn cần thiết đã có, nhưng số lượng hoặc tiền không khớp.
4. **Khớp chứng từ:** đủ bằng chứng, các quan hệ và phép tính được giải thích.

Mỗi lần công bố lưu `report_id`, phiên bản, phạm vi, `T0`, `S0`, các nguồn đã nhận và danh sách ngoại lệ. Dữ liệu đến muộn tạo phiên bản đối chiếu tiếp theo, không làm biến mất kết luận đã từng công bố. Sai lệch do trễ dữ liệu vẫn phải được theo dõi tới khi có đủ bằng chứng, không được đóng vĩnh viễn dưới nhãn “lỗi đồng bộ”.

### 3.2. Không dùng một trạng thái “xong” cho mọi việc

Báo cáo nên có các chiều độc lập:

- **Bằng chứng/liên kết:** đủ, thiếu, mâu thuẫn.
- **Số lượng:** khớp, lệch, chưa đánh giá được.
- **Tính phí và trách nhiệm:** khớp, chờ xác lập, cần xem lại.
- **Thanh toán:** đã thanh toán đủ, còn phải thu, có khoản hoàn chờ xử lý, chưa phân bổ.
- **Hồ sơ đối chiếu:** đang mở, đang giải trình, đã được phê duyệt đóng, mở lại ở phiên bản mới.

“Khớp chứng từ, bảo hiểm còn phải thu” là một kết luận hợp lệ. Ngược lại, tổng tiền đã đủ nhưng còn ghép nhầm người thì không đủ điều kiện đóng hồ sơ đối chiếu.

## 4. Quy tắc tính và bất biến đối chiếu

### 4.1. Số lượng chỉ được so trên cùng dòng và cùng đơn vị

Với một khóa dòng đã xác minh, trong cùng phạm vi ảnh chụp:

```text
Q_giao = tổng lượng giao nhận hợp lệ
         + các lượng điều chỉnh giao nhận có dấu đã được duyệt

Q_xuat = tổng lượng trên phiếu xuất đã ghi sổ
         + các lượng điều chỉnh phiếu xuất có dấu đã được duyệt

Q_phi  = tổng lượng tính phí hợp lệ
         + các lượng điều chỉnh tính phí có dấu đã được duyệt

Lech_xuat = Q_xuat - Q_giao
Lech_phi  = Q_phi  - Q_giao
```

Mỗi sự kiện hiệu lực chỉ được tính một lần. Cơ chế lấy phiên bản hiện hành và cơ chế cộng bút toán điều chỉnh phải được khai báo rõ: **không vừa lấy số đã sửa trên bản thay thế vừa cộng lại cùng bút toán điều chỉnh**. Dòng bị ghi nhầm được loại khỏi tập hiệu lực theo quyết định có lưu vết, không xóa khỏi lịch sử.

Trong bài, quy tắc tính phí giả lập là một `ĐVMP` có bằng chứng giao nhận tương ứng một `ĐVMP` tính phí; không có gói, tặng, miễn hoặc quy đổi. Vì thế điều kiện số lượng là `Lech_xuat = 0` và `Lech_phi = 0`. Đây không phải quy tắc chung cho mọi cơ sở. Nếu hệ thống có ngoại lệ được phép, báo cáo phải chỉ ra quy tắc và phiên bản áp dụng, không tự nhân chia để ép bằng nhau.

Một lượng điều chỉnh âm là dấu của dữ liệu kế toán/nghiệp vụ, **không tự chứng minh có hoàn trả vật lý**. Lý do “hủy phần chưa có bằng chứng giao” phải được phân biệt với một sự kiện giao nhận đã phát sinh rồi được đính chính. Bài không chỉ dẫn cách xử lý hàng thật trong cả hai trường hợp.

### 4.2. Tiền phải khớp ở cả cấp dòng và cấp bên chịu phí

Trong mô hình đơn giản của bài, không có thuế, chiết khấu, phí ngoài dòng hoặc ngoại tệ:

```text
Gia_tri_rong_dong = Gia_tri_ban_dau + tong_dieu_chinh_co_dau
Gia_tri_rong_dong = Trach_nhiem_NB + Trach_nhiem_BH

Với mỗi bên p:
Tien_rong_p = Thu_da_phan_bo_p - Hoan_da_phan_bo_p
So_du_p = Trach_nhiem_p - Tien_rong_p
Con_phai_thu_p = max(So_du_p, 0)
Thu_thua_p = max(-So_du_p, 0)
```

`NB` là người bệnh giả lập; `BH` là bên bảo hiểm giả lập. Phân chia trách nhiệm trong bài đã được xác lập theo dữ liệu hợp đồng hư cấu, không suy ra quyền lợi bảo hiểm thực tế hay tỷ lệ đồng chi trả theo pháp luật.

- “Phải trả” không phải “đã thu”.
- “Được bên bảo hiểm chấp nhận” không phải “tiền đã về”.
- “Có tiền vào” không phải “đã phân bổ cho đúng dòng”.
- “Đã lập đề nghị hoàn” không phải “đã hoàn thành hoàn tiền”.
- Tiền chưa phân bổ phải được báo riêng, không làm giảm tùy tiện công nợ của một người.

Các khoản thu, hoàn trong công thức chỉ gồm giao dịch hoàn tất theo bằng chứng của dữ liệu giả lập. Một khoản thu dùng chung cho nhiều dòng không được phân bổ vượt tổng tiền hiệu lực; mỗi khoản hoàn phải tham chiếu nguồn thu và phần phân bổ gốc, không tính vượt phần còn có thể hoàn trong ca học tập.

FHIR R4 `ChargeItem` là dữ liệu nền cho tính phí, không tự thân là giao dịch tiền đã chuyển. FHIR R4 `PaymentReconciliation` hỗ trợ mô tả khoản thanh toán và phân bổ; tài liệu cũng phân biệt quyết định của bên chi trả với việc thanh toán đã xảy ra. Hai ranh giới này hỗ trợ thiết kế ba lớp bằng chứng của bài. [HL7: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html), [HL7: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html).

### 4.3. Không bù trừ công nợ của hai bên

Nếu NB có `75.000` thu thừa, còn BH nợ `375.000`, số dư có dấu toàn bộ là `300.000`. Chỉ báo cáo “còn thiếu 300.000” sẽ giấu nghĩa vụ hoàn NB và làm mờ công nợ BH. Phải trình bày riêng `75.000` cần giải quyết phía NB và `375.000` còn phải thu phía BH.

Tương tự, chênh lệch `+1 ĐVMP` của `MH-A` không được bù chênh lệch `-1 ĐVMP` của `MH-B`. Khớp tổng không thay cho khớp từng dòng.

## 5. Luồng xử lý hồ sơ đối chiếu

```mermaid
flowchart TD
    A[Chọn ảnh chụp chứng từ lịch sử giả lập] --> B[Kiểm tra phạm vi và độ đầy đủ nguồn]
    B --> C{Đủ định danh và liên kết?}
    C -- Không --> D[Giữ ngoại lệ chờ xác minh]
    C -- Có --> E[Loại bản nhập lặp theo khóa nguồn]
    E --> F[Đối chiếu giao nhận và xuất ghi sổ theo dòng]
    F --> G[Đối chiếu dòng phí và trách nhiệm từng bên]
    G --> H[Đối chiếu thu hoàn và tiền chưa phân bổ]
    H --> I{Có chênh lệch chưa giải thích?}
    I -- Có --> J[Lập hồ sơ giải trình kèm bằng chứng]
    J --> K[Người có thẩm quyền xem xét độc lập]
    K --> L[Đọc chứng từ điều chỉnh đã được duyệt]
    L --> M[Tạo phiên bản đối chiếu mới]
    M --> B
    I -- Không --> N[Phê duyệt báo cáo và lưu các số dư còn phải thu]
```

Sơ đồ mô tả luồng thông tin và trách nhiệm trên bộ hồ sơ đã có, không là lệnh xuất hàng hay thanh toán. Màn hình đối chiếu không được âm thầm sửa nguồn, tự tạo chứng từ hoàn hoặc tự biến một khoản bảo hiểm dự kiến thành tiền thực thu.

### Các điểm quyết định cần thể hiện trong yêu cầu nghiệp vụ

1. **Chọn phạm vi:** một cơ sở, tiền tệ, tập lượt và ảnh chụp có mã rõ ràng; tránh cộng ca học tập độc lập.
2. **Xác minh liên kết:** chứng từ sai lượt hoặc chưa xác minh người phải được tách khỏi tập “đã khớp”.
3. **Nhận diện nhập lặp:** cùng nguồn, mã sự kiện, dòng và phiên bản chỉ tính một lần; cùng mã nhưng nội dung khác là xung đột, không tự bỏ qua.
4. **Đánh giá từng chiều:** số lượng khớp không bỏ qua tiền; tiền đủ không bỏ qua thiếu bằng chứng giao nhận.
5. **Lập ngoại lệ:** ghi số kỳ vọng, số thực tế, chênh lệch, chứng từ liên quan, chủ sở hữu, hạn phản hồi theo quy định nội bộ giả lập.
6. **Tiếp nhận kết quả giải trình:** chỉ chứng từ điều chỉnh đã được duyệt mới thay đổi số hiệu lực; giải thích bằng lời không tự làm số lệch bằng không.
7. **Phê duyệt báo cáo:** người kiểm tra độc lập xác nhận phạm vi, bằng chứng và ngoại lệ; lưu mọi phiên bản đã công bố.

## 6. Sản phẩm mẫu: đối chiếu đầu-cuối một dòng chưa giao đủ nhưng đã ghi sổ và thu tiền

### 6.1. Bối cảnh và quy tắc ca học tập

Cơ sở giả lập `CS-SIM-01` có hồ sơ `NB-SIM-011`, lịch hẹn `LH-SIM-011A` và lượt khám `LK-SIM-011`. Lịch `LH-SIM-011B` là bản đặt trùng đã được xác minh và hủy trước khi tạo lượt; nó không tạo dòng giao nhận, dòng phí hay khoản thu thứ hai.

Yêu cầu nghiệp vụ `YC-SIM-011` có hai dòng `A` và `B`. Toàn bộ chứng từ dưới đây đã nằm trong bộ hồ sơ lịch sử của cùng ca. Mỗi `ĐVMP` là một đơn vị mô phỏng không có cách quy đổi sang thuốc thật. Quy tắc giá và trách nhiệm là dữ liệu hư cấu, đã được xác lập riêng theo dòng. Không có thuế, giảm giá hoặc khoản tiền chưa phân bổ trong ca.

Ảnh chụp đầu tiên `DC-SIM-011/v1` đã nhận đủ các nguồn cần thiết tới mốc `S0`, nhưng chưa có các chứng từ điều chỉnh được duyệt ở mốc sau `S1`.

### 6.2. Hồ sơ tại ảnh chụp ban đầu

| Dòng | Mã trừu tượng | Giao nhận có xác nhận | Phiếu xuất ghi sổ | Lượng tính phí | Đơn giá giả lập | Giá trị ban đầu |
|---|---|---:|---:|---:|---:|---:|
| A | MH-A | 6 ĐVMP | 6 ĐVMP | 6 ĐVMP | 100.000 đ/ĐVMP | 600.000 đ |
| B | MH-B | 3 ĐVMP | 4 ĐVMP | 4 ĐVMP | 150.000 đ/ĐVMP | 600.000 đ |

Các mã bằng chứng: `GN-A/1`, `GN-B/1` là giao nhận; `PX-A/1`, `PX-B/1` là dòng xuất ghi sổ; `VP-A/1`, `VP-B/1` là dòng viện phí. Dòng B có lượng xuất ghi sổ và tính phí lớn hơn lượng giao nhận mỗi loại `1 ĐVMP`.

| Dòng | NB chịu ban đầu | BH chịu ban đầu | Tổng trách nhiệm |
|---|---:|---:|---:|
| A | 200.000 đ | 400.000 đ | 600.000 đ |
| B | 300.000 đ | 300.000 đ | 600.000 đ |
| Tổng tiền | 500.000 đ | 700.000 đ | 1.200.000 đ |

Chứng từ thu hoàn tất `TH-NB-01` là `500.000 đ`, phân bổ A `200.000 đ`, B `300.000 đ`. Chứng từ `TH-BH-01` là `250.000 đ`, toàn bộ phân bổ vào A. BH còn phải thu ban đầu `450.000 đ`; chưa có hoàn tiền.

**Kết luận v1:** A khớp số lượng; B lệch `+1 ĐVMP` ở cả xuất ghi sổ và tính phí. Việc đã thu đủ `500.000 đ` từ NB không làm B trở thành đã giao đủ. Hồ sơ đối chiếu chưa được đóng, dù các phép cộng trách nhiệm ban đầu tự cân bằng.

### 6.3. Bằng chứng giải trình và điều chỉnh lịch sử

Hồ sơ giải trình `GT-SIM-011` xác nhận phần `1 ĐVMP` ở B đã bị hủy trước khi có giao nhận; hai phiếu giao nhận hiện có không thiếu bản ghi. Không có sự kiện trả lại vật lý trong dữ kiện. Người có thẩm quyền đã duyệt các chứng từ sau, và chúng được đưa vào ảnh chụp `S1`:

| Chứng từ đã duyệt | Tham chiếu gốc | Tác động trong hồ sơ mô phỏng |
|---|---|---|
| `DC-PX-B-01` | `PX-B/1` | Điều chỉnh số lượng xuất ghi sổ `-1 ĐVMP` |
| `DC-VP-B-01` | `VP-B/1` | Điều chỉnh lượng tính phí `-1 ĐVMP`, giá trị `-150.000 đ` |
| `DC-TN-B-01` | Phân chia trách nhiệm B | NB giảm `75.000 đ`; BH giảm `75.000 đ` |
| `HT-NB-01` | `TH-NB-01`, phần phân bổ B | Hoàn đã hoàn tất cho NB `75.000 đ` |

Đây là dữ liệu đầu vào đã được phê duyệt của tình huống, không phải đề nghị người học thực hiện điều chỉnh kho hoặc chuyển tiền. Các dòng gốc vẫn còn nguyên trong lịch sử. Báo cáo v2 sử dụng dòng gốc cộng chứng từ điều chỉnh có dấu, không đồng thời cộng thêm một bản thay thế đã mang số ròng.

Nếu ở `S1` chỉ mới có đề nghị hoàn mà chưa có bằng chứng hoàn tất, `HT-NB-01` **chưa** được trừ vào tiền ròng. Khi đó NB vẫn có `75.000 đ` thu thừa đang chờ xử lý. Phiên bản báo cáo phải nói rõ trạng thái này thay vì ghi “đã hoàn”.

### 6.4. Đối chiếu lại ở phiên bản v2

| Dòng | Q_giao | Q_xuat ròng | Q_phi ròng | Lệch xuất | Lệch phí | Giá trị ròng |
|---|---:|---:|---:|---:|---:|---:|
| A | 6 | 6 | 6 | 0 | 0 | 600.000 đ |
| B | 3 | 4 − 1 = 3 | 4 − 1 = 3 | 0 | 0 | 450.000 đ |

Tất cả lượng trong bảng là `ĐVMP`; chỉ so cùng dòng. Không dùng một tổng lượng chung của hai mã làm bằng chứng khớp.

| Dòng | NB chịu sau điều chỉnh | BH chịu sau điều chỉnh | Giá trị ròng |
|---|---:|---:|---:|
| A | 200.000 đ | 400.000 đ | 600.000 đ |
| B | 225.000 đ | 225.000 đ | 450.000 đ |
| Tổng tiền | 425.000 đ | 625.000 đ | 1.050.000 đ |

Đối chiếu thanh toán theo từng dòng và từng bên:

| Dòng / bên | Trách nhiệm | Thu hoàn tất đã phân bổ | Hoàn hoàn tất đã phân bổ | Tiền ròng | Còn phải thu | Thu thừa |
|---|---:|---:|---:|---:|---:|---:|
| A / NB | 200.000 | 200.000 | 0 | 200.000 | 0 | 0 |
| B / NB | 225.000 | 300.000 | 75.000 | 225.000 | 0 | 0 |
| A / BH | 400.000 | 250.000 | 0 | 250.000 | 150.000 | 0 |
| B / BH | 225.000 | 0 | 0 | 0 | 225.000 | 0 |
| Tổng tiền | 1.050.000 | 750.000 | 75.000 | 675.000 | 375.000 | 0 |

Đơn vị tiền của bảng là đồng giả lập. Kiểm tra chéo:

```text
Giá trị ròng = 600.000 + 450.000 = 1.050.000
Trách nhiệm = 425.000 NB + 625.000 BH = 1.050.000
Tiền ròng = 500.000 NB + 250.000 BH - 75.000 hoàn NB = 675.000
BH còn phải thu = 150.000 A + 225.000 B = 375.000
Tiền ròng + còn phải thu = 675.000 + 375.000 = 1.050.000
```

**Kết luận v2:** Chứng từ số lượng và tính phí đã khớp theo quy tắc ca học tập; NB không còn thu thừa sau bằng chứng hoàn tất; BH còn công nợ `375.000 đ`. Báo cáo có thể được phê duyệt đóng phần giải trình chênh lệch, trong khi khoản phải thu BH tiếp tục được theo dõi riêng. Không ghi “đã thanh toán đủ”.

### 6.5. Các điểm cần nghiệm thu từ ca

- Tìm từ dòng B phải xem được giao nhận, phiếu xuất gốc, điều chỉnh và các khoản thu/hoàn đã phân bổ.
- Nhập lại cùng bản tin `TH-BH-01` không làm tiền BH tăng từ `250.000` lên `500.000`.
- Giao dịch cùng mã nhưng khác số tiền bị nhận diện là xung đột cần xác minh, không âm thầm thay bản cũ.
- Trước chứng từ điều chỉnh, B vẫn báo lệch; chỉ có biên bản giải trình chưa đủ để làm số lệch biến mất.
- Trước bằng chứng hoàn tất `HT-NB-01`, hiển thị thu thừa NB `75.000` và phải thu BH `375.000` riêng biệt.
- Sau điều chỉnh, v1 vẫn tra cứu được cùng số liệu và phạm vi ban đầu; v2 dẫn tới các chứng từ làm thay đổi kết luận.

### 6.6. Các quyết định thiết kế và lý do

1. **Giữ ba lớp bằng chứng, không dùng một cờ hoàn tất:** v1 cho thấy NB đã trả đủ trách nhiệm ban đầu nhưng B vẫn lệch lượng. Vì vậy đầu ra cần độc lập các chiều bằng chứng, số lượng, trách nhiệm và thanh toán; việc một chiều khớp không ghi đè chiều khác.
2. **Tách dòng và bên chi trả trước khi cộng tiền:** v2 phải giữ BH còn phải thu ở A `150.000 đ`, B `225.000 đ`. Chọn cấu trúc này để truy ra mỗi khoản thiếu; tổng `375.000 đ` chỉ là kết quả tổng hợp, không thay bằng chứng cấp dòng.
3. **Dựng số ròng từ lịch sử có tham chiếu:** chọn dòng gốc cộng chứng từ điều chỉnh đã duyệt, không lấy số ròng rồi cộng điều chỉnh lần nữa. Nhờ đó người kiểm tra có thể tái lập cả v1 và v2 mà không sửa hoặc xóa nguồn.
4. **Tách đóng giải trình khỏi đóng công nợ:** khi đủ bằng chứng ở v2, người phê duyệt có thể đóng phần giải trình lệch chứng từ theo quy tắc ca học tập; khoản phải thu BH vẫn ở đầu ra thanh toán. Quyết định này tránh biến “khớp” thành xác nhận tiền đã về.

### 6.7. Bộ tiêu chí chấp nhận của sản phẩm mẫu

Các bảng ở 6.2–6.4 là bộ báo cáo đầu ra hoàn chỉnh của ca; bảng dưới dùng để nghiệm thu việc đọc lại hồ sơ. Chỉ tạo kết quả đối chiếu, không phát lệnh sửa chứng từ nguồn, điều chỉnh kho hay chuyển tiền.

| Mã | Given — dữ kiện có sẵn | When — thao tác trên báo cáo | Then — đầu ra cần kiểm chứng |
|---|---|---|---|
| AC-01 | Ảnh chụp `S0`, B có giao nhận `3`, xuất ghi sổ `4`, tính phí `4 ĐVMP` | Xem `DC-SIM-011/v1` | Hai chênh lệch của B đều `+1 ĐVMP`; hồ sơ đối chiếu còn mở, dù NB đã nộp `500.000 đ` |
| AC-02 | `S1` có đầy đủ chứng từ đã duyệt và bằng chứng hoàn tất như 6.3 | Đọc lại v2 theo quy tắc dòng gốc cộng điều chỉnh | B có ba lượng đều `3 ĐVMP`; phí ròng `450.000 đ`; NB/BH chịu lần lượt `225.000/225.000 đ` |
| AC-03 | Các khoản thu/hoàn hoàn tất đã phân bổ như 6.4 | Xem tổng thanh toán v2 | Phí ròng `1.050.000 đ`, tiền ròng `675.000 đ`, BH còn phải thu `375.000 đ`, NB thu thừa `0`; không báo đã thanh toán đủ |
| AC-04 | Nhánh độc lập: các điều chỉnh đã hiệu lực nhưng hoàn NB `75.000 đ` mới là đề nghị | Xem trạng thái tiền tại ảnh chụp của nhánh | Chưa trừ khoản hoàn khỏi tiền ròng: tổng tiền ròng `750.000 đ`; NB thu thừa `75.000 đ` và BH còn phải thu `375.000 đ` được hiển thị riêng |
| AC-05 | `TH-BH-01` được nguồn gửi lại với cùng khóa và nội dung | Đọc lại tập bằng chứng hiệu lực | Khoản thu BH vẫn `250.000 đ`, không tăng gấp đôi; lịch sử tiếp nhận lặp vẫn tra được. Nếu cùng khóa nhưng nội dung khác, tạo ngoại lệ xung đột, không tự chọn số mới |
| AC-06 | v1 đã công bố, sau đó có v2 | Truy vết từ dòng B của v2 và mở v1 | Tìm được dòng gốc, điều chỉnh và phân bổ thu/hoàn; v1 giữ nguyên phạm vi/số liệu ban đầu, v2 nêu được căn cứ thay đổi |

## 7. Phân loại ngoại lệ để không kết luận vượt bằng chứng

| Tình huống | Phân loại phù hợp | Kết quả cần thể hiện trên hồ sơ |
|---|---|---|
| Có phiếu xuất ghi sổ, chưa tìm thấy giao nhận | Thiếu bằng chứng hoặc lệch số lượng, tùy độ đầy đủ nguồn | Mã dòng, nguồn đã kiểm tra, trạng thái chờ xác minh; không tự đánh dấu đã giao |
| Có giao nhận, chưa nối được phiếu xuất | Thiếu liên kết/chứng từ kế toán | Giữ giao nhận là bằng chứng độc lập, lập ngoại lệ; không tự tạo phiếu nguồn |
| Thu đủ tiền nhưng không có giao nhận | Ngoại lệ giao nhận và phân bổ phí | Không dùng phiếu thu để thay xác nhận giao |
| Cùng tổng tiền nhưng khoản thu gán sang lượt khác | Sai ngữ cảnh/phân bổ | Không chấp nhận “khớp” chỉ vì tổng tiền bằng nhau |
| Quyết định BH chấp nhận đã có nhưng chưa có tiền | Công nợ BH | Tách trách nhiệm xác lập và thực thu; không báo đã thanh toán |
| Nguồn gửi lặp một giao dịch thu | Nhập lặp | Chỉ một tác động tài chính; vẫn có dấu vết tiếp nhận lặp |
| Phiếu nguồn đến muộn sau thời điểm báo cáo | Chênh lệch thời điểm | Ghi thời điểm nghiệp vụ và ghi nhận; công bố bản đối chiếu mới khi đủ căn cứ |
| Hủy dịch vụ/dòng chưa giao sau khi đã thu | Điều chỉnh nghĩa vụ và hoàn chờ xử lý hoặc đã hoàn | Theo dõi riêng hiệu lực hủy, giảm phí, trách nhiệm và giao dịch hoàn |
| Hai hồ sơ nghi trùng | Ngoại lệ định danh | Không tự gộp; chỉ dùng ánh xạ sau khi con người xác minh, phê duyệt và lưu vết |
| Kết quả liên quan được đính chính v1 → v2 | Sự kiện thay đổi hồ sơ chuyên môn | Giữ liên kết và phiên bản; không tự đổi giao nhận, nghĩa vụ trả hay khoản thu |

Một kết quả được đính chính có thể là lý do một nhóm có thẩm quyền xem xét tác động nghiệp vụ. Tuy nhiên, bản thân thay đổi kết quả không phải bằng chứng để hệ thống đối chiếu tự đảo phí, tự hủy chứng từ hay thay đổi trách nhiệm bảo hiểm. Chỉ xử lý các chứng từ tác động đã được duyệt trong phạm vi công việc của từng nhóm.

Nếu gộp hồ sơ trùng được phê duyệt sau v1, v2 cần cho phép lần về định danh trên chứng từ gốc và hồ sơ quy chiếu mới. Gộp người không đồng nghĩa gộp mọi lượt, xóa lịch sử hay cộng lại cùng một khoản thu đã nhập lặp.

## 8. Quyền truy cập và trách nhiệm giải trình

Bảng dưới là phương án thiết kế cho cơ sở hư cấu. Phân quyền triển khai thực tế phải theo chính sách được cơ sở phê duyệt, không suy từ vai trò trong bảng thành quyền mặc định.

| Vai trò trong ca mô phỏng | Cần xem | Có thể ghi trong hồ sơ đối chiếu | Không được làm chỉ nhờ quyền đối chiếu |
|---|---|---|---|
| Người kiểm tra bằng chứng giao nhận | Dòng, xác nhận, trạng thái, liên kết lượt đã được phân công | Giải thích và tham chiếu bằng chứng | Thay trách nhiệm bên chi trả; tự hoàn tiền |
| Người phụ trách chứng từ xuất kế toán | Phiếu nguồn, dòng điều chỉnh đã duyệt, liên kết cần thiết | Phản hồi ngoại lệ chứng từ | Sửa xác nhận người nhận; thay dữ liệu chuyên môn |
| Nhân viên viện phí/đối chiếu thanh toán | Dòng phí, trách nhiệm, khoản thu/hoàn và phân bổ | Đề nghị làm rõ tài chính theo quyền | Đánh dấu giao nhận; xem toàn bộ kết quả chuyên môn không liên quan |
| Người phê duyệt độc lập | Chứng cứ đủ cho quyết định trong phạm vi được giao | Phê duyệt hoặc từ chối kết luận và nêu lý do | Tự phê duyệt đề nghị của chính mình |
| Kiểm tra tuân thủ/kiểm toán nội bộ | Báo cáo và lịch sử cần thiết, theo nhiệm vụ | Nhận xét kiểm tra | Sửa hoặc xóa chứng từ nguồn và nhật ký |

Áp dụng quyền theo cơ sở, phạm vi lượt, nhiệm vụ và thời hạn; mã hóa danh tính trên báo cáo tổng hợp khi không cần nhận diện. Không đưa toàn bộ bệnh án hoặc nội dung kết quả lên màn hình tài chính chỉ để giải thích một chênh lệch số lượng. Bản xuất gửi bên bảo hiểm giả lập chỉ chứa các dữ liệu thuộc phạm vi được phép chia sẻ, không gồm mọi lịch sử ghi chú nội bộ.

Cần lưu vết xem dữ liệu nhạy cảm, xuất báo cáo, thay đổi liên kết, phản hồi ngoại lệ và quyết định phê duyệt. Nhật ký ghi người thực hiện, thời điểm, mục đích, đối tượng, hành động và kết quả; phần trước/sau có thể tham chiếu phiên bản được bảo vệ thay vì sao chép nội dung nhạy cảm vào thông báo. Nhật ký không thay cho bằng chứng giao nhận hay chứng từ thu/hoàn.

FHIR R4 `AuditEvent` là tham chiếu cho việc ghi sự kiện phục vụ kiểm tra an ninh và truy cập; tài liệu phân biệt với thông tin về nguồn gốc hình thành bản ghi. Vì vậy báo cáo đối chiếu vẫn cần liên kết tới phiên bản chứng từ nguồn, không chỉ có một dòng log “đã sửa”. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 9. Báo cáo đối chiếu cần giúp người dùng quyết định gì?

### 9.1. Thông tin cấp dòng

Một dòng báo cáo cần chỉ ra người/lượt đã xác minh, khóa dòng, số lượng ba lớp, chênh lệch, giá trị phí ròng, trách nhiệm từng bên, thu/hoàn đã phân bổ, tiền chưa phân bổ nếu có, số dư và chứng từ chứng minh. Ngoại lệ phải có người phụ trách và trạng thái giải trình, không chỉ một ô màu đỏ.

Tách rõ:

- **Không có bản ghi** và **có bản ghi giá trị bằng không**.
- **Chưa biết** và **đã xác minh không phát sinh**.
- **Đã phê duyệt điều chỉnh** và **đã nhận đủ chứng từ điều chỉnh có hiệu lực**.
- **Khớp chứng từ** và **đã thu đủ tiền**.

### 9.2. Thông tin tổng hợp

Có thể theo dõi tỷ lệ dòng đủ liên kết, số ngoại lệ định danh, số dòng lệch lượng, giá trị chưa phân bổ, công nợ từng bên, khoản hoàn chưa hoàn tất và tuổi ngoại lệ. Mẫu số của tỷ lệ phải công khai, chẳng hạn “số dòng đủ các nguồn cần thiết trong ảnh chụp”, không thay đổi âm thầm giữa hai lần báo cáo.

Khi nói số chênh lệch giảm, cần phân biệt do có chứng từ giải quyết, do nhận dữ liệu đến muộn hay do thay phạm vi. Không cộng các giá trị khác tiền tệ, không coi tổng số lượng của nhiều mã là thước đo đã giao chính xác, và không công bố danh tính người bệnh trên bảng điều hành không cần dữ liệu đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một nút “đã xong” đồng thời chốt giao, xuất và thu | Gộp các sự kiện độc lập nên không biết lớp nào đủ bằng chứng | Tách trạng thái từng chiều; v2 có thể “khớp chứng từ” nhưng “BH còn phải thu 375.000 đ” |
| Chỉ khớp tổng hóa đơn với tổng thu | Tổng bằng nhau vẫn che nhầm dòng, nhầm người và nghĩa vụ hoàn | Khớp khóa dòng, bên chịu và phân bổ trước khi tổng hợp; không bù NB thu thừa với BH còn nợ |
| Lấy phiên bản số ròng rồi cộng thêm điều chỉnh cũ | Áp dụng hai cách dựng số cùng lúc nên tính giảm hai lần | Khai báo một cách dựng số; B là `4 − 1 = 3`, không lấy `3 − 1 = 2`; truy được từng sự kiện hiệu lực |
| Tính bản tin nhập lặp là nghiệp vụ mới | Không kiểm soát khóa nguồn nên đếm đôi số lượng hoặc thu tiền | Khớp nguồn/sự kiện/dòng/phiên bản và so nội dung; cùng `TH-BH-01` không tăng thu từ `250.000` lên `500.000`; khác nội dung thì lập ngoại lệ |
| Sửa số gốc để không còn ngoại lệ | Mất căn cứ giải trình và không tái lập được báo cáo cũ | Giữ bản gốc, liên kết chứng từ điều chỉnh đã duyệt, công bố phiên bản mới; v1 vẫn xem được số B ban đầu |
| Tự phân bổ tiền dư cho dòng đang thiếu | Đồng nhất tiền có mặt với tiền đã gán đúng, dẫn tới sai người hoặc sai bên chịu phí | Để tiền chưa phân bổ riêng; chỉ đưa vào số ròng của dòng khi có phân bổ đã xác minh và có lưu vết |
| Mặc định hủy là đã hoàn tiền | Trộn hiệu lực hủy với hoàn tất giao dịch nên báo sai thực thu | Tách hủy, giảm phí, đề nghị hoàn, hoàn tất hoàn; thiếu bằng chứng hoàn thì NB vẫn thu thừa `75.000 đ` trong nhánh AC-04 |
| Dùng quyền đối chiếu làm quyền xem mọi dữ liệu | Quyền quá rộng làm lộ nội dung không cần cho nhiệm vụ | Giới hạn theo cơ sở/lượt/nhiệm vụ; tài chính xem dòng phí và chứng từ liên quan, không mặc định xem toàn bộ kết quả chuyên môn |

## Bài thực hành

Năm bài dưới đây là các tập dữ liệu học tập **độc lập**, không cộng dồn với nhau hoặc với sản phẩm mẫu. Chỉ đọc bằng chứng và lập đầu ra đối chiếu; không tạo giao dịch hay thay chứng từ nguồn. Mọi lượng là `ĐVMP`, mọi số tiền là đồng giả lập.

### Bài 1 — Khóa liên kết đúng ngữ cảnh

**Đầu vào:** Cùng cơ sở `CS-X`, hồ sơ `NB-X` có lịch `LH-X1` và lịch đặt trùng `LH-X2` đã hủy; lượt được xác nhận trong phạm vi báo cáo là `LK-X`. Hai dòng bằng chứng có xác nhận là `E1` gắn `LK-X/YC-X/A` và `E2` gắn `LK-Y/YC-Y/A`. Nguồn khẳng định đã gửi đủ; không có ánh xạ được duyệt nối `LK-Y` sang `LK-X`. Báo cáo được yêu cầu chỉ cho `LK-X`.

**Đầu ra:** Lập bảng gồm `E1`, `E2`, `LH-X2`, quyết định tính vào báo cáo hay không và lý do. Nêu khóa tối thiểu cần kiểm tra thêm trước khi coi `E1` là dòng đã khớp ba lớp; không tự ghép `E2` vì cùng người.

### Bài 2 — Phát hiện tổng lượng bị nhân bởi phép nối

**Đầu vào:** Một dòng đã xác minh có lượng giao nhận `6`, xuất ghi sổ `6`, tính phí `6`. Dòng phí liên kết hai bản phân bổ thanh toán khác mã. Bảng phẳng sau phép nối có hai hàng, mỗi hàng lặp lại lượng giao nhận `6`; chưa có điều chỉnh hoặc xung đột nguồn.

**Đầu ra:** Tính lượng sai nếu cộng bảng phẳng, lượng hợp lệ và hai chênh lệch đúng. Mô tả bảng tổng hợp tối thiểu cần có để số bản phân bổ không làm tăng lượng giao nhận.

### Bài 3 — Hủy đã hiệu lực nhưng hoàn chưa hoàn tất

**Đầu vào:** Chỉ xét một dòng độc lập: phí ban đầu `600.000`, NB chịu `300.000`, BH chịu `300.000`; thu NB hoàn tất `300.000`, thu BH `0`. Chứng từ đã duyệt giảm phí `150.000`, giảm trách nhiệm NB/BH mỗi bên `75.000` đã có hiệu lực. Hồ sơ có đề nghị hoàn NB `75.000` nhưng **chưa** có bằng chứng hoàn tất. Không có tiền chưa phân bổ hoặc khoản khác.

**Đầu ra:** Lập một dòng cho mỗi bên với trách nhiệm mới, thu, hoàn hoàn tất, tiền ròng, còn phải thu, thu thừa. Viết kết luận hai câu và phép kiểm tra chéo tiền ròng + phải thu − thu thừa = phí ròng.

### Bài 4 — Nhập lặp và xung đột trên cùng khóa

**Đầu vào:** Một tập độc lập có bằng chứng thu đã xác minh `R1` khóa `(Nguồn-X, TH-X, dòng-A, v1)`, giá trị `250.000`. `R2` lặp đúng khóa và nội dung của `R1`. `R3` cũng đúng khóa đó nhưng giá trị `275.000`, chưa có giải trình hay chứng từ điều chỉnh được duyệt. Quy tắc ca: giữ bản đã xác minh để truy vết, không tự giải quyết xung đột, báo cáo có xung đột chưa được phê duyệt đóng.

**Đầu ra:** Phân loại `R2`, `R3`; nêu số thu đã xác minh được giữ trong báo cáo tạm và trạng thái kết luận. Viết hai tiêu chí Given–When–Then ngăn đếm đôi và ngăn thay số âm thầm.

### Bài 5 — Báo cáo nhiều phiên bản và giới hạn quyền xem

**Đầu vào:** Tập độc lập có một dòng trừu tượng: ảnh chụp `S0` có giao nhận `3`, xuất ghi sổ `4`, tính phí `4`; mọi nguồn xác nhận đủ tới `S0`. Tại `S1` nhận được hai chứng từ đã duyệt, cùng hiệu lực nghiệp vụ trước `S0`: điều chỉnh xuất `−1` và lượng tính phí `−1`; không có điều chỉnh giao nhận. Không có dữ liệu tiền trong bài này. Người xem thuộc nhóm tài chính, được phân công đúng cơ sở/lượt và xem chứng từ liên quan nhưng không được xem toàn bộ nội dung kết quả chuyên môn; chỉ người phê duyệt độc lập có quyền duyệt báo cáo.

**Đầu ra:** Lập bảng lượng và chênh lệch cho v1/v2, ghi căn cứ vì sao v2 khác v1. Viết bốn tiêu chí chấp nhận về giữ v1, công khai mốc nhận dữ liệu, quyền xem và phê duyệt; không suy ra thanh toán đủ từ việc lượng đã khớp.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.**

| Bản ghi | Quyết định cho báo cáo `LK-X` | Lý do |
|---|---|---|
| E1 | Đưa vào phạm vi xem xét, chưa kết luận khớp ba lớp | Đúng lượt/dòng yêu cầu nhưng chưa đủ liên kết xuất ghi sổ và viện phí |
| E2 | Không tính vào `LK-X`; phản hồi ngoại lệ nếu nguồn gán vào báo cáo này | Khác lượt/dòng yêu cầu; cùng hồ sơ không thay được khóa lượt |
| LH-X2 | Không tạo dòng tính lần hai | Lịch đặt trùng đã hủy, không có bằng chứng lượt thứ hai trong phạm vi |

Trước khi khớp `E1`, kiểm tra cơ sở, chủ thể đã xác minh, lượt, dòng yêu cầu, mã trừu tượng, đơn vị và khóa nguồn/dòng/phiên bản của mỗi bằng chứng. Thiếu mã/đơn vị thì chờ xác minh, không tự bổ sung.

**Bài 2.** Cộng sai bảng phẳng cho `6 + 6 = 12`. Lượng hợp lệ vẫn `6`; lệch xuất `6 − 6 = 0`, lệch phí `6 − 6 = 0`. Tổng hợp độc lập giao nhận, xuất và tính phí theo khóa dòng, mã trừu tượng, đơn vị và tập sự kiện hiệu lực; giữ phân bổ trong bảng riêng theo mã khoản thu/dòng phí/bên chi trả. Hai phân bổ giải thích thanh toán, không là hai sự kiện giao nhận.

**Bài 3.** Phí ròng `450.000`; mỗi bên chịu `225.000`.

| Bên | Trách nhiệm mới | Thu | Hoàn hoàn tất | Tiền ròng | Còn phải thu | Thu thừa |
|---|---:|---:|---:|---:|---:|---:|
| NB | 225.000 | 300.000 | 0 | 300.000 | 0 | 75.000 |
| BH | 225.000 | 0 | 0 | 0 | 225.000 | 0 |

Giảm trách nhiệm đã có hiệu lực, nhưng tiền NB vẫn ròng `300.000` vì hoàn mới là đề nghị. Báo cáo phải giữ riêng NB thu thừa `75.000` và BH phải thu `225.000`, không kết luận đã hoàn hoặc bù hai bên. Kiểm tra `300.000 + 225.000 − 75.000 = 450.000` khớp phí ròng.

**Bài 4.** `R2` là nhập lặp, không thêm tác động; `R3` là xung đột nội dung, không là điều chỉnh hợp lệ. Báo cáo tạm giữ số thu đã xác minh `250.000`, chỉ rõ xung đột chưa giải quyết và không phê duyệt đóng; không chọn `275.000` hoặc cộng thành `775.000`. Tiêu chí 1: **Given** `R1` đã được tính, **When** nhận `R2` trùng khóa/nội dung, **Then** số thu vẫn `250.000` và có vết nhận lặp. Tiêu chí 2: **Given** khóa đã có `R1`, **When** nhận `R3` khác giá trị, **Then** giữ bản gốc, tạo ngoại lệ liên kết cả hai nội dung, không thay số hiệu lực khi chưa có căn cứ được duyệt. Quy tắc giữ số tạm không đồng nghĩa xung đột đã được chấp nhận.

**Bài 5.**

| Phiên bản | Mốc dữ liệu nhận | Giao nhận | Xuất ghi sổ ròng | Tính phí ròng | Lệch xuất | Lệch phí |
|---|---|---:|---:|---:|---:|---:|
| v1 | S0 | 3 | 4 | 4 | +1 | +1 |
| v2 | S1 | 3 | 3 | 3 | 0 | 0 |

Đơn vị mọi lượng là `ĐVMP`. Bốn tiêu chí chấp nhận: (1) mở lại v1 vẫn thấy `3/4/4` và `+1/+1`, không bị ghi đè; (2) v2 công khai `S1`, thời điểm nghiệp vụ của hai điều chỉnh và tham chiếu về gốc để giải thích số mới; (3) người tài chính được xem chứng từ cần cho dòng được phân công nhưng yêu cầu xem toàn bộ nội dung kết quả bị từ chối và lưu vết; (4) đề nghị duyệt từ người không có quyền không làm báo cáo thành đã duyệt, chỉ quyết định của người độc lập được phân quyền mới có hiệu lực. Vì không có dữ liệu tiền, kết luận thanh toán là chưa đánh giá được, dù lượng v2 đã khớp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có phiếu xuất ghi sổ vẫn chưa đủ để kết luận đã có xác nhận giao nhận?
2. Khóa chống nhập lặp khác khóa ghép cùng ngữ cảnh như thế nào?
3. “Không tìm thấy bản ghi” có thể được trình bày như số không đã xác minh trong mọi trường hợp không? Vì sao?
4. Một hồ sơ đối chiếu đã đóng phần giải trình có bắt buộc mọi công nợ phải bằng không không?
5. Vì sao điều chỉnh kết quả chuyên môn hoặc gộp hồ sơ người bệnh không tự tạo ra khoản hoàn tiền?
6. Nhật ký truy cập khác tham chiếu phiên bản chứng từ nguồn ở điểm nào, và vì sao báo cáo cần cả hai?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phiếu xuất phản ánh lớp ghi sổ, còn xác nhận giao nhận là lớp bằng chứng khác. Thiếu xác nhận phải giữ ngoại lệ theo độ đầy đủ nguồn; không suy từ số đã ghi sổ sang sự kiện giao nhận đã được chứng minh.
2. Khóa chống nhập lặp nhận diện cùng sự kiện nguồn/dòng/phiên bản để không tính hai lần và phát hiện nội dung xung đột. Khóa ngữ cảnh bảo đảm các sự kiện khác nhau thực sự thuộc cùng cơ sở, chủ thể, lượt, dòng yêu cầu, mã và đơn vị; cùng ngữ cảnh không có nghĩa là cùng sự kiện.
3. Không. Nguồn chưa gửi đủ có thể làm thiếu bản ghi; số không đã xác minh lại là một kết quả có căn cứ trong phạm vi cụ thể. Trộn hai trạng thái sẽ biến “chưa biết” thành “đã biết không phát sinh”.
4. Không. Đóng giải trình xác nhận các chênh lệch chứng từ đã được giải thích và duyệt theo quy tắc của ca. Công nợ đã xác lập, như phần BH chưa trả, vẫn có thể tiếp tục theo dõi ở chiều thanh toán.
5. Hai sự kiện đó thay đổi phiên bản nội dung hoặc ánh xạ định danh, không chứng minh giảm nghĩa vụ tài chính hay tiền đã chuyển. Chỉ chứng từ tác động tài chính được duyệt và bằng chứng hoàn tất tương ứng mới làm thay đổi các số liên quan; giữ liên kết gốc, không tự đảo tiền.
6. Nhật ký cho biết ai đã truy cập hoặc làm gì, khi nào, với kết quả nào để kiểm tra an ninh và trách nhiệm. Tham chiếu phiên bản cho biết báo cáo đã dùng bằng chứng nào để dựng số; chỉ log “đã sửa” không tái lập được v1/v2, còn chỉ có chứng từ không giải thích được việc truy cập vượt quyền.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ cơ sở, chủ thể/lượt trong phạm vi, tiền tệ, thời điểm nghiệp vụ và mốc dữ liệu đã nhận của ảnh chụp.
- [ ] Phân biệt hồ sơ, lịch hẹn, lượt, dòng yêu cầu và kết quả; lịch đặt trùng đã hủy không sinh dòng tính hai lần.
- [ ] Truy được từng dòng tới bằng chứng giao nhận, xuất ghi sổ, tính phí và khóa nguồn/dòng/phiên bản tương ứng.
- [ ] Chỉ so lượng cùng dòng/mã/đơn vị trừu tượng; không bù chênh lệch giữa hai mã hoặc cộng lượng sau phép nối nhân bản.
- [ ] Chọn một quy tắc dựng số hiệu lực, không vừa lấy số ròng vừa cộng lại cùng điều chỉnh; giữ bản gốc.
- [ ] Kiểm tra nhập lặp không tăng tác động và cùng khóa khác nội dung tạo ngoại lệ chưa tự giải quyết.
- [ ] Phân chia trách nhiệm khớp giá trị ròng từng dòng; thu/hoàn chỉ gồm phần hoàn tất đã phân bổ đúng bên.
- [ ] Hiển thị riêng tiền chưa phân bổ, công nợ từng bên và thu thừa; không coi đề nghị hoàn là tiền đã hoàn.
- [ ] Báo cáo nêu độc lập trạng thái bằng chứng, lượng, tính phí, thanh toán và phê duyệt; khớp chứng từ không đổi thành “đã thanh toán đủ”.
- [ ] Ngoại lệ có căn cứ, người phụ trách và quyết định có thẩm quyền; dữ liệu đến muộn tạo phiên bản mới, không ghi đè bản công bố.
- [ ] Quyền xem/xuất báo cáo theo nhiệm vụ và phạm vi; kiểm thử từ chối xem nội dung không liên quan, từ chối tự duyệt và lưu vết.
- [ ] Chỉ dùng hồ sơ mô phỏng và đơn vị trừu tượng; đầu ra là báo cáo đọc lại, không gồm thao tác sản phẩm y tế thật, điều chỉnh kho hoặc chuyển tiền.

## 10. Kết luận

Đối chiếu đáng tin cậy phải giải thích được từng dòng từ bằng chứng giao nhận đến xuất ghi sổ, viện phí và thanh toán. Ba điều cần giữ là **đúng chủ thể/ngữ cảnh**, **đúng tác động hiệu lực của từng chứng từ** và **đúng trách nhiệm tài chính của từng bên**. Với ca giả lập, kết quả cuối là phí ròng `1.050.000 đ`, tiền ròng `675.000 đ`, BH còn phải thu `375.000 đ`, không còn thu thừa NB sau hoàn tất hoàn tiền. Hồ sơ cũ và mọi điều chỉnh vẫn truy lại được; không cần xóa sai lệch lịch sử để chứng minh kết quả hiện tại.

## Tài liệu tham khảo

Các liên kết đã đối chiếu theo bản FHIR R4 `4.0.1`, một phiên bản xuất bản cố định, không khẳng định là phiên bản FHIR mới nhất. Đây là tham chiếu khái niệm về ranh giới tài nguyên, không thay thế quy trình của cơ sở, quy định tài chính, hóa đơn hay quyền lợi bảo hiểm tại Việt Nam. Các công thức, trạng thái báo cáo, mã chứng từ và luồng phê duyệt trong bài là **thiết kế giả lập của tình huống**, không phải yêu cầu bắt buộc của HL7.

1. [HL7 FHIR R4 — MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html): tham khảo việc tách sự kiện giao theo chủ thể và ngữ cảnh khỏi các loại sự kiện liên quan.
2. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tham khảo ranh giới giữa dữ liệu phục vụ tính phí và giao dịch tài chính.
3. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): tham khảo việc liên kết khoản thanh toán với các phần được thanh toán, tách quyết định bên chi trả khỏi tiền thực trả.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo sự kiện kiểm tra truy cập/an ninh; không coi nhật ký là chứng từ nghiệp vụ thay thế.


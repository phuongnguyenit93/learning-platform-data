# Phân tích tác động khi giảm công suất lúc còn nhiều lịch đã xác nhận

> **Trọng tâm bài học:** Xác định chính xác từng lịch chịu tác động của giảm công suất, theo dõi lựa chọn đổi/hủy và đối soát cam kết với người bệnh cùng khoản tiền liên quan. **Nguyên tắc cốt lõi:** Công suất đã giảm không làm nghĩa vụ với lịch cũ tự biến mất; chỉ ghi đã giải quyết khi có kết quả được xác minh, không dùng số lịch thực thi được để che lịch còn tồn hoặc dùng trạng thái hủy để suy ra đã hoàn tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập bản chênh lệch công suất theo phiên bản, phạm vi và đơn vị đặt lịch; tính đúng mức giảm và thiếu hụt của bộ dữ liệu.
2. Xác định đủ năm lịch chịu tác động bằng quan hệ lịch–chỗ, phân biệt với bảy lịch còn có chỗ hợp lệ và ghi nhận phụ thuộc cần kiểm tra.
3. Thiết kế phương án đổi/hủy có người chịu trách nhiệm, bằng chứng chấp thuận, chỗ đích và điều kiện chống đặt trùng tại thời điểm cam kết.
4. Đối chiếu số nhu cầu gốc với ba lịch đổi, một lịch hủy, một hồ sơ tồn; tách trạng thái lịch, trạng thái công suất và trạng thái tiền.
5. Tính khoản đã thu, đã hoàn được xác nhận, khoản còn giữ và phần mỗi bên dự kiến chịu; xác định đúng điều kiện đóng sự kiện hoặc bàn giao nghĩa vụ tiền còn mở.

## 1. Bối cảnh và phạm vi

Khi công suất đã công bố bị giảm, sửa con số trên bảng năng lực chưa giải quyết được các cam kết đã có với người bệnh. Bài toán nghiệp vụ là xác định đúng lịch bị ảnh hưởng, ngăn phát sinh cam kết mới trên phần công suất không còn khả dụng, xử lý lựa chọn đổi hoặc hủy và đối chiếu cả lịch lẫn tiền.

Bài thuộc chương **Năng lực phục vụ**, tập trung vào phân tích vận hành cơ sở y tế. Kiến thức BA nền tảng không được trình bày lại. Sản phẩm học tập là hồ sơ tác động có thể giao việc và báo cáo giải thích được lịch còn tồn, lịch đã đổi, lịch đã hủy cùng khoản tiền đang giữ hoặc đã hoàn.

**Giới hạn:** toàn bộ số liệu, mã hồ sơ, dịch vụ, công suất và chính sách tiền dưới đây là giả lập. Các đơn vị công suất là dữ kiện được cung cấp cho bài tập, không phải khuyến nghị thời lượng phục vụ, số lượng nhân sự, bố trí thiết bị hoặc khả năng cung ứng y tế thực tế. Bài không thiết lập thứ tự ưu tiên lâm sàng, không hướng dẫn chẩn đoán hoặc điều trị. Điều kiện chuyên môn, nếu phát sinh, phải được chuyển tới người có thẩm quyền của cơ sở; BA chỉ ghi nhận đầu vào đã được phê duyệt, không tự suy ra từ bệnh, tuổi, mức phí hay loại bảo hiểm.

## 2. Xác định đúng đối tượng thay đổi

### 2.1. Những đối tượng không được nhập làm một

| Đối tượng | Câu hỏi nghiệp vụ | Tác động của giảm công suất |
|---|---|---|
| Hồ sơ người bệnh | Ai là người có lịch? Mã định danh nào được dùng? | Không tạo hồ sơ mới chỉ vì đổi lịch; không tự gộp hồ sơ có thông tin giống nhau |
| Lịch hẹn | Đã cam kết lần phục vụ nào, với những bên nào? | Có thể phải thương lượng lại, thay thế hoặc hủy có lý do |
| Kế hoạch năng lực | Phạm vi nào khả dụng, phiên bản nào có hiệu lực? | Cần lưu bản trước và sau thay đổi, không ghi đè mất căn cứ |
| Đơn vị đặt lịch/chỗ đặt | Lịch đang chiếm phần công suất cụ thể nào? | Phần không khả dụng phải bị chặn dù vẫn còn lịch chưa giải quyết |
| Lượt khám/lượt phục vụ | Người bệnh đã tới và quy trình thực hiện đã bắt đầu chưa? | Phải kiểm tra riêng; đổi lịch không tự tạo hoặc kết thúc lượt |
| Chỉ định/yêu cầu dịch vụ | Công việc nào đã được yêu cầu? | Không tự hủy toàn bộ chỉ định chỉ vì lịch hẹn bị hủy |
| Kết quả | Có sản phẩm nghiệp vụ đã phát hành chưa? | Không xóa hoặc ghi đè kết quả theo thao tác đổi lịch; nếu cần điều chỉnh phải có phiên bản và lưu vết riêng |
| Giao dịch tiền | Ai đã trả, khoản nào được giữ, chuyển hoặc hoàn? | Phải xử lý riêng, không suy ra “đã hoàn tiền” từ trạng thái lịch |

HL7 FHIR R4 phân biệt `Appointment` là thông tin đặt hẹn và `Schedule` là nơi tổ chức các khoảng khả dụng; `Slot` biểu diễn khoảng có thể được đặt. Cách tách này hữu ích khi phân tích cam kết với người bệnh khác với khả năng nhận đặt mới. [Appointment](https://hl7.org/fhir/R4/appointment.html), [Schedule](https://hl7.org/fhir/R4/schedule.html), [Slot](https://hl7.org/fhir/R4/slot.html).

### 2.2. Một bản ghi thay đổi công suất cần những gì?

Một sự kiện `CAP-RED-01` nên có tối thiểu:

- Phạm vi: cơ sở, nhóm nguồn lực, mã dịch vụ nghiệp vụ, kỳ lịch và các chỗ bị mất.
- Phiên bản công suất trước/sau, thời điểm bắt đầu hiệu lực và điều kiện kết thúc ảnh hưởng.
- Lý do vận hành được phép công bố, người xác nhận dữ kiện và người phê duyệt áp dụng.
- Số lượng công suất cũ, mới và đơn vị tính. Không cộng các đơn vị không tương đương.
- Thời điểm chụp danh sách lịch, phiên bản từng lịch và các kênh đặt lịch nằm trong phạm vi.
- Chủ hồ sơ điều phối, người phụ trách liên hệ, người kiểm tra phụ thuộc và người phụ trách tiền.
- Thời hạn xử lý nội bộ đã được phê duyệt và quy tắc chuyển cấp khi quá hạn. Không đặt một thời hạn y tế mặc định trong bài học.

Phân biệt **thời điểm ghi nhận sự kiện**, **thời điểm công suất giảm có hiệu lực** và **thời điểm một lịch được đổi thành công**. Ba thời điểm này thường khác nhau; gộp chúng thành một mốc sẽ làm sai báo cáo lịch chịu tác động.

## 3. Định lượng thiếu hụt trước khi chọn phương án

### 3.1. Công thức dùng trong mô hình đơn giản

Giả sử mọi lịch trong một phạm vi đều tiêu thụ đúng một đơn vị công suất đã được phê duyệt, không cho vượt công suất và không có giữ chỗ khác tại ảnh chụp:

```text
Mức giảm công suất = Công suất cũ - Công suất mới
Thiếu hụt tổng hợp = max(0, Số lịch đã xác nhận - Công suất mới)
Chỗ trống đích = max(0, Công suất đích - Lịch đã chiếm - Giữ chỗ còn hiệu lực)
```

“Thiếu hụt tổng hợp” chỉ là cảnh báo về lượng, không phải danh sách người phải đổi lịch. Danh sách thực tế được xác định bằng quan hệ giữa lịch và nguồn lực/khoảng khả dụng bị mất. Có thể tổng công suất còn đủ nhưng không đúng loại dịch vụ, địa điểm, điều kiện đã phê duyệt hoặc khoảng đã cam kết.

Nếu một lịch cần nhiều thành phần đồng thời, không cộng công suất các thành phần để ra số lịch nhận được. BA cần thu thập ma trận phụ thuộc, sau đó đối chiếu từng tổ hợp khả dụng được người có thẩm quyền xác nhận. Bài tập dưới đây cố ý dùng các nhóm độc lập, đơn vị đồng nhất để người học kiểm tra số liệu mà không thiết kế bố trí y tế.

### 3.2. Bộ dữ liệu giả lập

Kỳ `D0`, dịch vụ giả lập `DV-MO-PHONG`, có 12 lịch đã xác nhận. `D0`, `D1`, `D2` chỉ là nhãn kỳ trong bộ dữ liệu, không chỉ số ngày chờ phù hợp về chuyên môn. Hai nhóm A và B độc lập; mỗi chỗ nhận một lịch, không có lịch khác hoặc giữ chỗ ngoài danh sách.

| Phạm vi tại D0 | Chỗ cũ | Chỗ còn khả dụng sau thay đổi | Chỗ chuyển thành không khả dụng | Công suất cũ → mới |
|---|---|---|---|---:|
| Nhóm A | A1–A6 | A1, A2, A3 | A4, A5, A6 | 6 → 3 |
| Nhóm B | B1–B6 | B1, B2, B3, B4 | B5, B6 | 6 → 4 |
| Tổng | 12 | 7 | 5 | 12 → 7 |

Mức giảm là `5/12 = 41,67%` công suất cũ. Tỷ lệ thiếu hụt của số lịch đã xác nhận cũng bằng `5/12` trong riêng dữ liệu này vì 12 chỗ cũ đều đã được đặt. Không dùng hai tỷ lệ thay thế nhau trong mọi tình huống.

Ảnh chụp toàn bộ lịch gốc:

| Lịch gốc | Hồ sơ giả lập | Chỗ tại D0 | Tác động trực tiếp |
|---|---|---|---|
| AP001 | NB001 | A1 | Không |
| AP002 | NB002 | A2 | Không |
| AP003 | NB003 | A3 | Không |
| AP004 | NB004 | A4 | Có |
| AP005 | NB005 | A5 | Có |
| AP006 | NB006 | A6 | Có |
| AP007 | NB007 | B1 | Không |
| AP008 | NB008 | B2 | Không |
| AP009 | NB009 | B3 | Không |
| AP010 | NB010 | B4 | Không |
| AP011 | NB011 | B5 | Có |
| AP012 | NB012 | B6 | Có |

Tập chịu tác động trực tiếp là `{AP004, AP005, AP006, AP011, AP012}`. Bảy lịch còn lại giữ chỗ hợp lệ. Không chọn năm lịch “bất kỳ” để khớp phép tính và không dùng thứ tự mã lịch làm tiêu chí ưu tiên.

### 3.3. Đối chiếu khả năng tiếp nhận ở nơi đích

Bộ dữ liệu cung cấp sẵn ba chỗ đích đã được chủ thể có thẩm quyền xác nhận phù hợp về điều kiện nghiệp vụ cho các lựa chọn nêu ở phần 5:

| Phạm vi đích | Công suất đã duyệt | Lịch khác đã chiếm | Giữ chỗ lúc chụp | Chỗ trống thực tế |
|---|---:|---:|---:|---:|
| Nhóm X, kỳ D1 | 3 | 2 | 0 | 1: X3 |
| Nhóm Y, kỳ D2 | 4 | 2 | 0 | 2: Y3, Y4 |
| Tổng | 7 | 4 | 0 | 3 |

Ba chỗ đích không đủ để đổi cả năm lịch. Ngay cả khi cả ba chỗ đều được chấp thuận, vẫn có `5 - 3 = 2` lịch cần phương án khác. Đây là kết luận về công suất dữ liệu, không phải kết luận về việc một người bệnh nên chờ hay được phục vụ ở đâu.

## 4. Lập danh sách tác động có thể giao việc

### 4.1. Tác động trực tiếp và tác động phụ thuộc

Một danh sách chỉ có tên và số điện thoại chưa đủ để vận hành. Mỗi hồ sơ xử lý cần liên kết:

| Nhóm dữ liệu | Nội dung cần có | Mục đích |
|---|---|---|
| Định danh | Mã sự kiện giảm công suất, mã hồ sơ xử lý, mã lịch gốc, mã người bệnh | Không xử lý nhầm người hoặc xử lý lặp |
| Căn cứ | Chỗ bị mất, phiên bản công suất, phiên bản lịch, thời điểm đối chiếu | Giải thích vì sao lịch nằm trong danh sách |
| Phụ thuộc | Lượt đã mở, yêu cầu dịch vụ, dịch vụ liên quan, giao nhận hoặc kết quả đã có | Không hủy theo dây chuyền bằng suy đoán |
| Lựa chọn | Chỗ đích, điều kiện phù hợp đã được xác nhận, lựa chọn người bệnh | Chưa đồng ý thì chưa coi là đổi xong |
| Liên hệ | Kênh hợp lệ, người liên hệ, kết quả gửi, phản hồi và bằng chứng | Phân biệt đã gửi, đã nhận và đã chấp thuận |
| Tiền | Người trả, khoản đã thu, khoản dự kiến bên khác chịu, mã hoàn/chuyển tiền | Đối soát độc lập với lịch |
| Trách nhiệm | Chủ hồ sơ, người duyệt, việc kế tiếp, hạn nội bộ | Không để trạng thái chờ vô chủ |

Phải kiểm tra phụ thuộc cả với lịch không nằm trong năm chỗ bị đóng nếu chúng dùng chung một tài nguyên hoặc cam kết liên quan. Trong bộ dữ liệu này, đầu vào xác nhận không có phụ thuộc bổ sung; không tự mở rộng danh sách hay tạo thêm chỉ định/kết quả để làm tình huống phức tạp hơn.

Nếu một lịch đã có lượt đang thực hiện, dịch vụ đã ghi nhận thực hiện hoặc kết quả đã phát hành, tách sang nhánh ngoại lệ để chủ quy trình kiểm tra. Không tự đảo hoàn thành thành chưa thực hiện, không xóa kết quả và không mặc định được hoàn toàn bộ tiền. Nếu phát hiện hai mã người bệnh có vẻ trùng, giữ nguyên liên kết hiện hữu và chuyển quy trình xác minh/gộp hồ sơ có người duyệt cùng lưu vết; việc giảm công suất không phải quyền gộp hồ sơ.

### 4.2. Phân công và giới hạn truy cập

| Vai trò trong tình huống | Trách nhiệm | Giới hạn |
|---|---|---|
| Chủ năng lực | Xác nhận chỗ mất, phiên bản và phạm vi công suất còn lại | Không tự thay lựa chọn người bệnh hoặc ghi nhận hoàn tiền |
| Điều phối lịch | Lập danh sách, giữ chỗ đích, kiểm tra va chạm, thực hiện đổi/hủy theo phê duyệt | Chỉ xem thông tin nhận diện và điều kiện nghiệp vụ cần thiết |
| Người liên hệ | Thông báo tác động, ghi nhận lựa chọn và bằng chứng phản hồi | Không xem hồ sơ chuyên môn không cần thiết; không hứa quyền lợi tiền chưa được duyệt |
| Chủ quy trình liên quan | Xác nhận xử lý chỉ định/lượt/kết quả nếu có phụ thuộc | Không coi thay đổi lịch là quyết định chuyên môn |
| Thu ngân/kế toán | Kiểm tra người đã trả, chuyển khoản giữ, hoàn và đối chiếu chứng từ | Không tự nâng công suất hoặc xác nhận lịch thay người bệnh |
| Đầu mối quyền lợi bên chi trả | Kiểm tra lại điều kiện chi trả khi đổi kỳ/địa điểm | Không coi dự kiến chi trả là tiền đã thu |
| Người kiểm soát | Đối soát danh sách, công suất, chấp thuận và tiền trước khi đóng sự kiện | Truy cập nhật ký theo phân quyền, không sửa lịch sử để làm đẹp báo cáo |

Xuất danh sách tác động ra kênh liên hệ chỉ gồm phần dữ liệu cần thiết. Không gửi danh sách nhiều người bệnh cho một người bệnh. Nhật ký truy cập và thay đổi phải đủ truy nguyên; HL7 FHIR R4 `AuditEvent` mô tả bản ghi sự kiện phục vụ kiểm toán an ninh. Nhật ký nghiệp vụ đổi lịch và sổ tiền vẫn cần được thiết kế riêng theo hệ thống, không được mặc định rằng một bản ghi audit đã thay thế chúng. [AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 5. Quy trình xử lý và phương án giả lập

### 5.1. Luồng từ phát hiện tới đối soát

```mermaid
flowchart TD
    A[Nhận thay đổi công suất đã được duyệt] --> B[Chặn nhận mới trên đúng chỗ không khả dụng]
    B --> C[Chụp lịch và kiểm tra phiên bản]
    C --> D[Lập hồ sơ tác động và kiểm tra phụ thuộc]
    D --> E[Đề xuất lựa chọn đã kiểm chứng]
    E --> F{Phản hồi được xác thực}
    F -->|Đồng ý đổi| G[Giữ chỗ đích và kiểm tra lại công suất]
    G --> H[Cam kết đổi có liên kết lịch cũ và mới]
    F -->|Chọn hủy| I[Hủy có lý do và xử lý tiền riêng]
    F -->|Chưa phản hồi hoặc chưa có phương án| J[Giữ hồ sơ ngoại lệ có người phụ trách]
    H --> K[Đối soát lịch, công suất và tiền]
    I --> K
    J --> K
    K --> L{"Còn tồn lịch hoặc tiền chưa bàn giao hợp lệ"}
    L -->|Có| J
    L -->|Không| M[Người kiểm soát xác nhận đóng sự kiện]
```

**Chặn nhận mới** không đồng nghĩa tự xóa lịch đã xác nhận. Những chỗ bị mất phải được hiển thị là không khả dụng trên mọi kênh liên quan. Lịch cũ chưa xử lý vẫn cần được giữ để truy nguyên và chủ động giải quyết. Hệ thống không được hiển thị một lịch chịu tác động chưa có phương án như một cam kết vẫn chắc chắn thực hiện được.

### 5.2. Ba lựa chọn và điều kiện chuyển trạng thái

1. **Đổi sang chỗ đã xác nhận phù hợp:** nêu rõ kỳ/địa điểm, phần tiền và điều kiện còn cần kiểm tra; giữ chỗ có hạn theo chính sách giả lập đã phê duyệt; chỉ cam kết khi nhận phản hồi hợp lệ và kiểm tra lại phiên bản công suất.
2. **Hủy theo lựa chọn được ghi nhận:** lưu lý do cơ sở giảm công suất, bằng chứng người bệnh chọn hủy, tác động phụ thuộc và hồ sơ tiền. Không gán “không đến” cho việc cơ sở không cung cấp được chỗ đã cam kết.
3. **Chưa quyết định/chưa liên hệ được:** giữ hồ sơ mở, có người phụ trách và việc kế tiếp. Không coi im lặng là đồng ý đổi hoặc hủy. Không giữ chỗ đích vô thời hạn và không giả lập rằng lịch đã được giải quyết.

Trong thiết kế của bài, đổi lịch được ghi bằng lịch cũ `cancelled` có lý do **thay thế do giảm công suất**, lịch mới `booked` và quan hệ thay thế có mã hồ sơ xử lý. Đây là lựa chọn thiết kế cho bài tập, không phải yêu cầu mọi hệ thống bắt buộc dùng hai mã lịch. HL7 FHIR R4 cũng mô tả một luồng thay thế lịch trong đó lịch mới được đặt và lịch cũ bị hủy sau khi người bệnh chọn chỗ khác. [Appointment](https://hl7.org/fhir/R4/appointment.html).

Tên trạng thái `affected-pending`, `waiting-money` hoặc cờ `operationallyExecutable` nếu sử dụng là thuộc hồ sơ điều phối nội bộ, **không phải** mã trạng thái chuẩn của `Appointment` trong FHIR. Không chèn chúng vào trường chuẩn khi chưa có thiết kế ánh xạ.

### 5.3. Danh sách phương án có kết quả tại điểm kiểm tra T1

Đầu vào mô phỏng xác nhận cả năm lịch chưa mở lượt, chưa thực hiện dịch vụ, chưa có chỉ định phụ thuộc và chưa có kết quả. Phản hồi sau được cung cấp làm dữ liệu học tập, không đại diện quy tắc phân bổ ưu tiên:

| Hồ sơ xử lý | Lịch gốc | Lựa chọn đã được ghi nhận | Kết quả lịch tại T1 | Người theo dõi |
|---|---|---|---|---|
| CASE004 | AP004 | NB004 chấp thuận X3, kỳ D1 | AP004 hủy do thay thế; AP104 xác nhận tại X3 | Điều phối 01 |
| CASE005 | AP005 | NB005 chấp thuận Y3, kỳ D2 | AP005 hủy do thay thế; AP105 xác nhận tại Y3 | Điều phối 01 |
| CASE006 | AP006 | NB006 chọn hủy và hoàn khoản đã nộp | AP006 hủy không có lịch thay thế | Điều phối 02, kế toán 01 |
| CASE011 | AP011 | NB011 chấp thuận Y4, kỳ D2 | AP011 hủy do thay thế; AP111 xác nhận tại Y4 | Điều phối 02 |
| CASE012 | AP012 | Chưa có phản hồi được xác thực | Lịch gốc còn lưu `booked` nhưng chịu tác động, không thực thi được; hồ sơ điều phối mở | Điều phối 03 |

AP012 là ngoại lệ chưa giải quyết, không phải chỗ thứ tám được phép nhận tại D0. Cờ không thực thi được phải hiện rõ với điều phối và các kênh tra cứu phù hợp. Việc giữ trạng thái lịch gốc để chờ xử lý là trạng thái chuyển tiếp có kiểm soát, không phải trạng thái vận hành bình thường được phép kéo dài hoặc che khỏi báo cáo. Chưa được đóng sự kiện giảm công suất tại T1.

Khi chấp thuận đổi, cần ghi nhận thời điểm, người xác thực phản hồi, phương án nào được đồng ý và phiên bản phương án. Phản hồi “đồng ý” cho đề xuất đã hết hạn hoặc đã đổi địa điểm không đủ để cam kết phương án mới.

## 6. Ràng buộc chống đặt trùng và cập nhật dở dang

### 6.1. Điều kiện cam kết một lần đổi lịch

Trước khi chuyển một hồ sơ sang “đã đổi”, phải đồng thời chứng minh:

- Lịch gốc vẫn là phiên bản đã kiểm tra, chưa bị một nhân viên khác hủy hoặc đổi.
- Chỗ đích vẫn phù hợp theo đầu vào đã được phê duyệt và còn quyền đặt cho hồ sơ này.
- Giữ chỗ chưa hết hạn; tổng chiếm chỗ đã xác nhận cộng giữ chỗ còn hiệu lực không vượt công suất đích.
- Người bệnh đúng định danh đã chấp thuận đúng phương án; không có va chạm lịch liên quan trong phạm vi hệ thống kiểm tra.
- Có quan hệ lịch cũ–mới, lý do, người thực hiện và mã yêu cầu dùng để chống xử lý lặp.

Cập nhật trong một hệ thống cần bảo đảm không để trạng thái cuối có hai cam kết thực hiện cho cùng một lần đổi, cũng không để hủy mất lịch gốc khi lịch đích chưa được bảo đảm. Nếu nhiều hệ thống không hỗ trợ cập nhật nguyên khối, thiết kế trạng thái trung gian, giữ chỗ và cơ chế bù trừ phải có người chịu trách nhiệm, có thời hạn xử lý và có đối soát. Không báo “đổi thành công” khi một phần hệ thống chưa xác nhận.

### 6.2. Những ngoại lệ phải thể hiện trong yêu cầu

| Ngoại lệ | Xử lý nghiệp vụ cần quy định |
|---|---|
| Hai điều phối cùng chọn X3 | Chỉ một giữ chỗ hợp lệ thắng; người còn lại phải lấy khả dụng mới, không xác nhận lịch trùng |
| Công suất giảm lần hai khi đang liên hệ | Tăng phiên bản sự kiện, đánh dấu phương án bị lỗi thời, kiểm tra lại cả lịch đã đổi vào vùng bị ảnh hưởng mới |
| Đã gửi thông báo nhưng kênh trả lỗi | Ghi gửi thất bại, không ghi “đã thông báo”; giao việc liên hệ bằng kênh được phép |
| Người bệnh phản hồi sau khi giữ chỗ hết hạn | Kiểm tra lại chỗ và xin xác nhận lại nếu phương án đã thay đổi; không đặt đè |
| Kênh ngoài vẫn nhận lịch trên chỗ đóng | Đưa lịch mới vào danh sách bổ sung có căn cứ; khắc phục đồng bộ; không bỏ qua vì ảnh chụp ban đầu chưa có |
| Thao tác hủy nhận lại cùng yêu cầu | Trả về kết quả đã có, không sinh lần hủy hay hoàn tiền thứ hai |
| Lịch đã được thay thế nhưng thông báo cũ còn chờ gửi | Chặn thông báo lỗi thời bằng phiên bản lịch/phương án; gửi thông tin cuối đã được duyệt |
| Công suất khôi phục | Không tự kéo lịch đã đổi về D0; mở lại phần được phê duyệt và xử lý lựa chọn mới theo quy trình |

Đặc biệt, hủy một lịch ở A4 không làm A4 trở lại khả dụng: nguyên nhân đóng chỗ là giảm công suất, không phải lịch đang chiếm chỗ. Phải tách **lý do không khả dụng** với **quan hệ chiếm chỗ**. FHIR R4 `Slot` có trạng thái `busy-unavailable`; nguồn này không tự quyết định chính sách phục hồi chỗ hoặc hoàn tiền của cơ sở. [Slot](https://hl7.org/fhir/R4/slot.html).

## 7. Tiền, trách nhiệm từng bên và đối soát

### 7.1. Chính sách giả lập riêng cho năm lịch bị ảnh hưởng

Mỗi lịch có giá dự kiến **600.000 đồng**, trong đó người bệnh dự kiến chịu **200.000 đồng**, bên chi trả mô phỏng dự kiến chịu **400.000 đồng**. Mỗi người bệnh đã nộp **200.000 đồng tiền giữ trước**; bên chi trả chưa nộp tiền, chưa chấp thuận yêu cầu thanh toán. Chưa xuất hóa đơn dịch vụ và chưa ghi nhận dịch vụ thực hiện.

Chính sách nội bộ **chỉ dùng cho bài tập**:

- Ba trường hợp đổi giữ nguyên giá, không thu thêm và không mất phí. Chuyển liên kết khoản giữ trước tới lịch thay thế, không tạo giao dịch thu tiền mới.
- Trường hợp AP006 hủy do giảm công suất được hoàn đủ 200.000 đồng; ở T1 có bằng chứng hoàn thành công, không chỉ có lệnh hoàn.
- AP012 chưa có quyết định nên khoản giữ trước 200.000 đồng vẫn theo hồ sơ mở. Không ghi đã hoàn, đã sử dụng dịch vụ hoặc đã mất khoản nộp.
- Phần bên chi trả dự kiến chịu phải được kiểm tra lại khi đổi kỳ/địa điểm. Tại T1, dữ liệu mô phỏng xác nhận điều kiện dự kiến của ba lịch đổi vẫn được giữ, nhưng chưa có khoản thu hoặc khoản phải thu đã được chấp thuận.

Không áp dụng chính sách này như quy định viện phí, bảo hiểm, hóa đơn hoặc kế toán ngoài bài tập. Triển khai thật phải có đầu mối tài chính xác nhận chính sách và quy định liên quan.

### 7.2. Sổ đối chiếu theo hồ sơ xử lý

| Lịch gốc | Giá dự kiến ban đầu | NB đã nộp | Tiền hoàn thành công | Khoản giữ còn lại | Gắn với đối tượng nào tại T1? | Phần bên chi trả dự kiến còn chờ dịch vụ |
|---|---:|---:|---:|---:|---|---:|
| AP004 | 600.000 | 200.000 | 0 | 200.000 | AP104 | 400.000 |
| AP005 | 600.000 | 200.000 | 0 | 200.000 | AP105 | 400.000 |
| AP006 | 600.000 | 200.000 | 200.000 | 0 | Hồ sơ hoàn RF006 đã hoàn tất | 0 |
| AP011 | 600.000 | 200.000 | 0 | 200.000 | AP111 | 400.000 |
| AP012 | 600.000 | 200.000 | 0 | 200.000 | CASE012 chưa giải quyết | 400.000 |
| **Tổng** | **3.000.000** | **1.000.000** | **200.000** | **800.000** | Ba lịch thay thế và một hồ sơ mở | **1.600.000** |

Cần phân biệt ba phép đối chiếu:

```text
Tiền đã thu - Tiền đã hoàn thành công
= 1.000.000 - 200.000 = 800.000 đồng

Khoản giữ còn lại
= 3 × 200.000 gắn lịch thay thế + 1 × 200.000 gắn hồ sơ mở
= 800.000 đồng

Giá dự kiến còn theo dõi sau một trường hợp hủy
= 4 × 600.000 = 2.400.000 đồng
= 800.000 phần NB dự kiến chịu + 1.600.000 phần bên chi trả dự kiến chịu
```

**2.400.000 đồng không phải doanh thu đã thực hiện; 1.600.000 đồng không phải tiền đã thu và cũng không được tự ghi thành công nợ bảo hiểm.** Bốn trường hợp vẫn chưa thực hiện dịch vụ, trong đó một trường hợp chưa có lịch khả thi. Khoản giữ 800.000 đồng được trình bày là tiền còn giữ trước theo tình huống, không phải xác nhận đủ điều kiện ghi nhận doanh thu.

Phạm vi sổ tiền này chỉ gồm năm lịch chịu tác động. Tiền của bảy lịch không chịu tác động không được cộng thêm khi chưa có dữ liệu. Chuyển liên kết 600.000 đồng sang ba lịch mới chỉ là chuyển phân bổ, không làm tăng tiền mặt.

Nếu lệnh hoàn RF006 đang chờ hoặc thất bại, số hoàn thành công phải là 0 và khoản đang giữ vẫn là 1.000.000 đồng; có 200.000 đồng thuộc nghĩa vụ hoàn đang mở. Lịch có thể đã hủy nhưng hồ sơ tiền chưa được đóng. Khi nhận thông báo hoàn lặp, đối soát theo mã giao dịch và mã yêu cầu để tránh hoàn hai lần. Việc xác thực người nhận, phương thức hoàn và phê duyệt thực hiện theo chính sách đã được cơ sở xác nhận, không lấy số liên hệ mới do một tin nhắn chưa xác minh cung cấp.

## 8. Đối soát công suất và định nghĩa “đã xử lý”

### 8.1. Kiểm đếm theo nhu cầu gốc, không cộng lịch cũ và mới

Tại T1, mỗi nhu cầu gốc chỉ nằm trong đúng một nhóm kết quả:

```text
12 nhu cầu gốc
= 7 giữ nguyên có chỗ hợp lệ
+ 3 đổi thành công
+ 1 hủy không có lịch thay thế
+ 1 chưa giải quyết

5 lịch bị ảnh hưởng
= 3 đổi thành công + 1 hủy + 1 chưa giải quyết
```

Tỷ lệ giải quyết về lịch của nhóm bị ảnh hưởng là `4/5 = 80%`, không phải 100%. Chỉ được gọi là giải quyết khi lịch đã đổi thành công hoặc đã hủy với bằng chứng phù hợp. “Đã gửi thông báo”, “đang giữ chỗ” và “không liên hệ được” không thuộc tử số.

### 8.2. Ba cách đếm phải hiển thị riêng

| Góc nhìn tại T1 | Giá trị | Ý nghĩa |
|---|---:|---|
| Lịch gốc D0 còn mang trạng thái `booked` | 8 | Bảy lịch hợp lệ và AP012 chịu tác động chưa xử lý |
| Lịch thực thi được tại D0 | 7 | Khớp công suất mới 7; không tính AP012 |
| Lịch đã được cam kết ở đích cho nhóm tác động | 3 | AP104, AP105, AP111 |
| Lịch gốc bị hủy | 4 | Ba do thay thế, một hủy không thay thế |
| Nhu cầu chưa có phương án thực thi | 1 | AP012, không được biến mất khỏi báo cáo |

Đếm `booked` thuần túy sẽ thấy tám lịch gốc mà không giải thích được ngoại lệ. Chỉ đếm bảy lịch thực thi được rồi bỏ AP012 lại che đi nghĩa vụ chưa xử lý. Báo cáo cần có cả hai cùng định nghĩa rõ.

Ở đích, X có `2 + 1 = 3` lịch chiếm trên công suất 3, Y có `2 + 2 = 4` trên công suất 4; không còn chỗ trống và không còn giữ chỗ tạm của ba ca đã cam kết. Bốn lịch khác có sẵn ở đích chỉ phục vụ đối chiếu công suất, không được cộng vào 12 nhu cầu gốc của sự kiện D0.

### 8.3. Điều kiện đóng sự kiện

Sự kiện chỉ được người kiểm soát xác nhận đóng khi:

- Mọi lịch trong phạm vi ảnh hưởng, kể cả lịch phát sinh trong cửa sổ đồng bộ, đều có kết quả xử lý cuối và căn cứ.
- Không còn cam kết chưa giải quyết trên phần công suất không khả dụng; không còn giữ chỗ mồ côi hoặc đặt trùng tại đích.
- Chấp thuận, thông báo và phiên bản lựa chọn khớp với lịch cuối.
- Các phụ thuộc nếu có đã được chủ quy trình liên quan xử lý, không có chỉ định/kết quả bị xóa ngầm.
- Khoản thu, phân bổ lại, khoản hoàn và nghĩa vụ còn lại được đối chiếu; hoặc hồ sơ tài chính chưa hoàn tất được bàn giao tách biệt theo chính sách đóng đã duyệt và vẫn hiển thị là còn mở.
- Có người chịu trách nhiệm và bằng chứng đối soát cho phần việc còn được bàn giao, không dùng “đã đóng lịch” để suy ra “đã xong tiền”.

Tại T1 của bài, CASE012 vẫn mở nên sự kiện **chưa đủ điều kiện đóng về lịch**. Báo cáo cần ghi “4/5 đã giải quyết lịch; 1 chưa có phản hồi; tiền đã hoàn 200.000 đồng; khoản giữ còn lại 800.000 đồng”, thay vì “giảm công suất đã xử lý xong”.

## 9. Sản phẩm mẫu: hồ sơ tác động CAP-RED-01 tại T1

### 9.1. Từ đầu vào đến bộ kết quả giao việc

**Bối cảnh:** chủ năng lực đã phê duyệt giảm D0 từ 12 xuống 7 đơn vị. Đầu vào là ảnh chụp 12 lịch ở mục 3.2, ba chỗ đích ở mục 3.3 và phản hồi đã xác thực ở mục 5.3. Không có lượt, chỉ định hoặc kết quả phụ thuộc; không có chỗ hay tiền ngoài dữ liệu đã công bố. Luồng đầu-cuối trong sản phẩm này đi từ khóa phần công suất mất, lập danh sách, ghi nhận lựa chọn đến đối soát tại T1. Kết quả đúng của luồng vẫn có thể là **sự kiện còn mở**, không ép đủ điều kiện đóng.

**Bộ bàn giao hoàn chỉnh** gồm danh sách có căn cứ ở mục 3.2, năm hồ sơ có người theo dõi ở mục 5.3, liên kết khoản giữ/hoàn ở mục 7.2 và phiếu kết luận sau. Các mục này được đối chiếu theo cùng mã sự kiện, lịch gốc và điểm chụp T1:

```text
Sự kiện: CAP-RED-01; phạm vi: DV-MO-PHONG, kỳ D0, nhóm A/B
Công suất: 12 -> 7; chỗ không khả dụng: A4, A5, A6, B5, B6
Tập tác động: AP004, AP005, AP006, AP011, AP012
CASE004: AP004 -> AP104 tại X3/D1; đổi thành công; khoản giữ 200.000 đồng
CASE005: AP005 -> AP105 tại Y3/D2; đổi thành công; khoản giữ 200.000 đồng
CASE006: AP006 hủy không thay thế; RF006 hoàn thành công 200.000 đồng
CASE011: AP011 -> AP111 tại Y4/D2; đổi thành công; khoản giữ 200.000 đồng
CASE012: AP012/B6 chưa giải quyết; chưa có lịch đích; khoản giữ 200.000 đồng
Đối soát nhu cầu: 12 = 7 giữ nguyên + 3 đổi + 1 hủy + 1 tồn
D0: 8 lịch gốc booked, trong đó 7 thực thi được và AP012 không thực thi được
Đích: X chiếm 3/3; Y chiếm 4/4; không còn giữ chỗ tạm của ba lịch đã đổi
Giải quyết về lịch: 4/5 = 80%; không tính lịch mới thành nhu cầu mới
Tiền của nhóm tác động: thu 1.000.000 - hoàn 200.000 = còn giữ 800.000 đồng
Phân bổ còn giữ: 600.000 đồng ở ba lịch thay thế + 200.000 đồng ở CASE012
Giá dự kiến còn theo dõi: 2.400.000 = NB 800.000 + bên chi trả 1.600.000 đồng
Kết luận tại T1: chưa đóng sự kiện; CASE012 do Điều phối 03 theo dõi
Việc kế tiếp CASE012: liên hệ theo kênh/hạn nội bộ đã duyệt, chuyển cấp khi cần
```

Phiếu không chứa thông tin bệnh, số điện thoại hay dữ liệu thanh toán thực. Bằng chứng chấp thuận, kết quả thông báo và xác nhận giao dịch phải được lưu trong hồ sơ đúng quyền truy cập, có phiên bản và người ghi nhận; phiếu tổng hợp không thay thế các bằng chứng đó. Số tiền của bên chi trả vẫn là **dự kiến**, không được đưa vào cột đã thu hoặc tự ghi thành công nợ.

### 9.2. Tiêu chí chấp nhận kiểm thử nghiệp vụ

| Mã | Given: điều kiện đã có | When: hành động | Then: kết quả phải chứng minh |
|---|---|---|---|
| AC01 | Bản công suất sau thay đổi và ảnh chụp 12 lịch đã được kiểm tra | Lập phạm vi tác động | Danh sách đúng AP004, AP005, AP006, AP011, AP012; bảy lịch còn lại không bị chuyển chỉ để khớp số lượng |
| AC02 | A4–A6 và B5–B6 bị đóng do giảm công suất | AP004 hủy do thay thế | A4 vẫn không khả dụng; yêu cầu đặt mới tại A4 không được xác nhận |
| AC03 | NB004 chấp thuận đúng X3/D1, giữ chỗ và phiên bản còn hợp lệ | Cam kết CASE004 | AP004 hủy có lý do, AP104 được xác nhận, liên kết lịch cũ–mới có lưu vết; chuyển liên kết 200.000 đồng mà không thu mới |
| AC04 | NB006 chọn hủy, RF006 có bằng chứng hoàn thành công | Đối soát CASE006 | AP006 hủy không thay thế; ghi hoàn đúng một lần 200.000 đồng; yêu cầu lặp trả kết quả cũ |
| AC05 | AP012 chưa có phản hồi được xác thực | Tổng hợp T1 hoặc yêu cầu đóng sự kiện | Giữ CASE012 mở, đánh dấu AP012 không thực thi được; báo 4/5 giải quyết về lịch và từ chối đóng sự kiện |
| AC06 | Chỉ còn một chỗ đích, hai yêu cầu giữ chỗ đến cạnh tranh | Hệ thống xét nhận giữ chỗ | Tối đa một giữ chỗ hợp lệ; hồ sơ không nhận được chỗ vẫn mở, không được báo đổi thành công; lựa chọn xử lý tiếp theo cần thẩm quyền phù hợp |
| AC07 | RF006 ở nhánh thay thế chưa có bằng chứng hoàn thành công | Tổng hợp tiền đã xác nhận | Hoàn được xác nhận bằng 0, còn giữ 1.000.000 đồng, nghĩa vụ hoàn mở 200.000 đồng; không cộng nhánh này vào ảnh chụp T1 gốc |

### 9.3. Vì sao chọn thiết kế này?

1. **Một hồ sơ cho một nhu cầu gốc:** CASE004 nối AP004 với AP104, giúp giữ lịch sử mà không đếm người bệnh hai lần. Danh sách tác động dựa vào chỗ mất, không tự tạo quy tắc ưu tiên theo bệnh hoặc mức đóng tiền.
2. **Tách khả dụng khỏi cam kết cũ:** AP012 vẫn truy nguyên được nhưng không được dùng làm bằng chứng có chỗ thứ tám. Lý do đóng chỗ tồn tại độc lập với việc lịch cũ được hủy, nhờ đó tránh nhận lịch mới sai công suất.
3. **Tách xử lý lịch khỏi tiền:** lựa chọn hủy và xác nhận hoàn là hai mốc khác nhau. Nhánh RF006 chưa xác minh phải để nghĩa vụ hoàn mở; không sửa thành đã hoàn chỉ để đóng báo cáo.
4. **Cam kết theo phiên bản và giữ chỗ có hạn:** phản hồi đến muộn hoặc hai điều phối cùng chọn chỗ phải được kiểm tra lại. Hồ sơ không lấy được chỗ tiếp tục có người phụ trách; không giành thêm công suất hoặc suy ra phương án chuyên môn.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa yêu cầu |
|---|---|---|
| Chỉ tính 12 − 7 mà không nối lịch với chỗ bị đóng | Đổi nhầm lịch không bị ảnh hưởng | Xuất danh sách có mã chỗ và phiên bản làm căn cứ |
| Coi chỗ trống đích là cam kết chắc chắn | Người bệnh đồng ý nhưng chỗ đã bị người khác đặt | Giữ chỗ có hạn và kiểm tra lại lúc cam kết |
| Hủy lịch rồi tự mở chỗ cũ | Nhận lịch mới vào công suất không tồn tại | Giữ lý do không khả dụng độc lập với lịch |
| Ghi “không đến” khi cơ sở đã giảm công suất | Sai nguyên nhân, sai chỉ số và có thể sai xử lý tiền | Dùng lý do tác động do cơ sở và lưu lựa chọn thực tế |
| Đếm cả lịch gốc hủy do thay thế và lịch mới như hai nhu cầu | Phóng đại số người được xử lý | Kiểm đếm theo mã nhu cầu/hồ sơ xử lý gốc |
| Hủy lịch được coi là hủy chỉ định và xóa kết quả | Mất liên kết và lịch sử nghiệp vụ | Tách kiểm tra phụ thuộc, cần chủ quy trình xác nhận |
| Coi phần dự kiến bên khác chịu là tiền đã nhận | Sai đối soát, che khoản chưa được chấp thuận | Tách dự kiến, phê duyệt, phải thu và đã thu |
| Không có người theo dõi trường hợp chưa phản hồi | Lịch còn cam kết nhưng không thực thi được | Chủ hồ sơ, việc kế tiếp, hạn nội bộ và chuyển cấp rõ ràng |
| Đưa bệnh hoặc mức đóng tiền vào công thức chọn người bị chuyển | Tự đặt quy tắc ưu tiên ngoài thẩm quyền | Chỉ xác định tác động bằng chỗ bị mất; mọi quyết định ngoài dữ kiện phải chuyển đúng người có thẩm quyền |

## Bài thực hành

Bốn bài là các yêu cầu độc lập; giải từng bài với đầu vào riêng, không cộng dồn thay đổi giữa các bài. Không bổ sung công suất, không coi im lặng là đồng ý và không tự đặt tiêu chí ưu tiên chuyên môn.

1. **Bản ghi một hồ sơ tồn.** Đầu vào: CAP-RED-01 làm B6 không khả dụng; AP012 của NB012 vẫn `booked`, chưa mở lượt/chỉ định/kết quả, chưa có phản hồi được xác thực, đã giữ trước 200.000 đồng; Điều phối 03 chịu trách nhiệm. Bảy lịch khác tại D0 có chỗ hợp lệ trên công suất mới 7. Lập bản ghi CASE012 gồm căn cứ và phiên bản cần gắn, trạng thái lịch/khả năng thực thi, trạng thái tiền, chủ hồ sơ, việc kế tiếp và điều kiện chuyển cấp. Giải thích vì sao không thể đóng CASE012 chỉ nhờ số lịch thực thi được đã khớp công suất.
2. **Ngoại lệ đối soát tiền.** Đầu vào riêng: năm hồ sơ có tổng đã thu 1.000.000 đồng; ba lịch đổi giữ 200.000 đồng mỗi lịch; CASE012 giữ 200.000 đồng; AP006 đã hủy, có nghĩa vụ hoàn 200.000 đồng nhưng RF006 chuyển sang “chưa xác minh”, chưa có bằng chứng tiền đã rời tài khoản. Tính hoàn được xác nhận, tiền còn giữ và nghĩa vụ hoàn mở; lập phép đối chiếu đủ ba nhóm giữ tiền. Nêu trạng thái lịch có cần đảo lại hay không và căn cứ đóng hồ sơ tiền.
3. **Cạnh tranh giữ chỗ.** Đầu vào là nhánh trước khi tạo AP111: nhóm Y có công suất 4, hai lịch khác và AP105 đã chiếm 3 chỗ, không có giữ chỗ còn hiệu lực; Y4 trống đúng một đơn vị. Hai điều phối đồng thời đề nghị giữ Y4 cho AP011 và AP012, cả hai thuộc tập bị tác động và điều kiện nghiệp vụ đích đã được phê duyệt. Viết tối thiểu ba điều kiện kiểm soát để chỉ một giữ chỗ hợp lệ tồn tại và mô tả phản hồi cho hồ sơ không nhận được chỗ. Phân biệt giữ chỗ với đổi thành công; không tự chọn ai được ưu tiên.
4. **Thiết kế báo cáo nghiệm thu.** Đầu vào T1 độc lập: công suất D0 từ 12 còn 7; 12 nhu cầu gốc gồm 7 giữ nguyên, 3 đổi, 1 hủy không thay thế, 1 chưa giải quyết; lịch gốc `booked` còn 8, nhưng chỉ 7 thực thi được. Nhóm X chiếm 3/3, Y chiếm 4/4. Năm hồ sơ đã thu tổng 1.000.000 đồng, RF006 đã hoàn thành công 200.000 đồng; bốn khoản giữ còn lại mỗi khoản 200.000 đồng, bên chi trả còn dự kiến 1.600.000 đồng, chưa thu. Lập báo cáo có công suất, số đếm theo kết quả, công thức/mẫu số tỷ lệ, đối chiếu tiền và kết luận đóng hay chưa; phân biệt lịch hủy gốc do thay thế với hủy nhu cầu thực sự.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **CASE012:** gắn CAP-RED-01, AP012/NB012, chỗ B6, phiên bản công suất trước/sau và phiên bản AP012 được kiểm tra. Trạng thái nội bộ là còn mở; AP012 vẫn `booked` trong ảnh chụp nhưng đánh dấu không thực thi được, chưa có lịch thay thế. Tiền giữ 200.000 đồng vẫn theo CASE012, chưa hoàn và chưa dùng cho dịch vụ. Điều phối 03 tiếp tục liên hệ qua kênh được phép theo hạn nội bộ đã duyệt; đến điều kiện quá hạn thì chuyển cấp theo chính sách, không tự đặt số giờ/ngày. Chưa được tự hủy hoặc tạo lịch thay thế vì chưa có lựa chọn xác thực. Bảy lịch hợp lệ chỉ chứng minh công suất thực thi tại D0 đã khớp, không chứng minh nghĩa vụ với AP012 đã xong.
2. **RF006 chưa xác minh:** hoàn được xác nhận = 0; tiền thu trừ hoàn được xác nhận = 1.000.000 − 0 = 1.000.000 đồng. Phân bổ: 600.000 đồng ở ba lịch thay thế + 200.000 đồng ở CASE012 + 200.000 đồng thuộc nghĩa vụ hoàn RF006 còn mở. AP006 vẫn có thể ở trạng thái hủy, không đảo lịch thành chưa hủy chỉ vì hoàn tiền chưa được xác minh. Hồ sơ tiền chưa đóng; cần kiểm tra trạng thái với nguồn giao dịch, đối chiếu mã hoàn và chỉ ghi hoàn thành công khi có bằng chứng. Nhánh này thay ảnh chụp tiền T1 gốc, không cộng thêm vào khoản hoàn 200.000 đồng của nhánh gốc.
3. **Y4 cạnh tranh:** kiểm tra công suất/phiên bản mới nhất; nhận giữ chỗ có kiểm soát đồng thời sao cho `3 lịch đã chiếm + giữ chỗ còn hiệu lực ≤ 4`; mỗi giữ chỗ có chủ hồ sơ, mã yêu cầu chống lặp và hạn hiệu lực. Sau một giữ chỗ hợp lệ, khả dụng Y4 bằng 0; yêu cầu kia phải nhận kết quả không giữ được chỗ và lấy lại khả dụng mới, không chiếm đơn vị thứ hai. Hồ sơ đó vẫn mở với người phụ trách/việc kế tiếp. Ngay cả hồ sơ giữ được chỗ cũng chưa được ghi đổi xong: phải có phản hồi xác thực đúng phương án, kiểm tra lại giữ chỗ/phiên bản, xử lý lịch cũ–mới và xác nhận kết quả. Các kiểm soát này bảo vệ công suất, không đặt ra thứ tự ưu tiên cho hai người bệnh.
4. **Báo cáo T1:** ghi công suất `12 → 7`, giảm `5/12 = 41,67%`; tập tác động AP004, AP005, AP006, AP011, AP012; kết quả `5 = 3 đổi + 1 hủy + 1 tồn`, giải quyết lịch `4/5 = 80%`, tồn `1/5 = 20%`. Đối chiếu nhu cầu `12 = 7 + 3 + 1 + 1`; lịch gốc hủy là 4 gồm 3 do thay thế và 1 hủy không thay thế. Phân biệt 8 lịch gốc `booked` với 7 thực thi tại D0; X `3/3 = 100%`, Y `4/4 = 100%`, ba lịch đích thuộc sự kiện và bốn lịch đích có sẵn không cộng vào 12 nhu cầu gốc. Tiền: `1.000.000 − 200.000 = 800.000`, gồm 600.000 ở ba lịch thay thế và 200.000 ở CASE012. Phần bên chi trả 1.600.000 đồng là dự kiến chưa thu; giá dự kiến còn theo dõi là 800.000 + 1.600.000 = 2.400.000 đồng, chưa phải doanh thu đã thực hiện. Kết luận chưa đóng do CASE012 còn mở; không ghép tỷ lệ giảm công suất với tỷ lệ liên hệ hay giải quyết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `max(0, số lịch đã xác nhận − công suất mới)` không đủ để chỉ ra những lịch phải xử lý?
2. Hủy một lịch đang gắn chỗ bị đóng có làm chỗ đó trở lại khả dụng không? Cần giữ hai loại thông tin nào tách biệt?
3. Người bệnh trả lời đồng ý sau khi giữ chỗ hết hạn. Vì sao chưa thể dùng phản hồi đó để báo đổi lịch thành công?
4. Nếu công suất D0 được khôi phục, hệ thống có được tự kéo ba lịch thay thế về D0 không?
5. Người liên hệ cần gửi thông báo cho NB004. Có được gửi toàn bộ danh sách năm người bệnh và truy cập hồ sơ chuyên môn chỉ vì họ cùng bị tác động không?
6. Tại sao phần dự kiến bên chi trả chịu chưa được coi là đã thu hoặc tự ghi thành khoản phải thu đã được chấp thuận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Công thức chỉ cho biết thiếu hụt tổng hợp trong giả định đơn vị đồng nhất. Phải nối từng lịch với chỗ/nguồn lực mất và phiên bản hiệu lực để xác định tác động; tổng còn đủ vẫn có thể sai địa điểm, loại dịch vụ hoặc khoảng đã cam kết.
2. Không. Quan hệ lịch chiếm chỗ và lý do chỗ không khả dụng phải tách biệt. A4 bị đóng vì giảm công suất nên AP004 hủy cũng không tạo khả năng nhận lịch mới ở A4.
3. Giữ chỗ hết hạn không còn bảo đảm công suất. Phải kiểm tra lại khả dụng và phiên bản, lấy lại giữ chỗ nếu hợp lệ, xin xác nhận lại nếu phương án đổi, rồi mới cam kết lịch cũ–mới; không đặt đè lịch khác hoặc coi phản hồi cũ là đồng ý với phương án mới.
4. Không. Ba lịch mới đã là cam kết với người bệnh; phục hồi công suất chỉ cho phép mở lại phần được phê duyệt. Thay đổi tiếp cần lựa chọn mới và kiểm tra lại theo quy trình, không tự đảo cam kết đã có.
5. Không. Chỉ dùng dữ liệu nhận diện/liên hệ và thông tin tác động cần thiết trong quyền được giao, gửi thông tin riêng cho đúng người. Quyền xem khả dụng hoặc danh sách điều phối không tự mở rộng thành quyền xem dữ liệu chuyên môn hay danh sách của người khác; việc truy cập/thay đổi phải lưu vết.
6. Đó mới là phân bổ dự kiến theo tình huống; điều kiện chi trả có thể phải kiểm tra lại khi đổi kỳ/địa điểm. Bài xác nhận chưa có tiền từ bên chi trả và chưa có yêu cầu thanh toán được chấp thuận, nên phải tách dự kiến, phê duyệt, phải thu và đã thu để không làm sai sổ đối chiếu.

</details>

## Checklist trước khi xuất bản

- [ ] Lưu được phạm vi/phiên bản công suất cũ–mới, đơn vị tính và thời điểm hiệu lực; kiểm tra `12 − 7 = 5` và mẫu số `5/12`.
- [ ] Danh sách tác động khớp đúng AP004, AP005, AP006, AP011, AP012 với A4, A5, A6, B5, B6; không chọn người theo mức phí hoặc dữ kiện lâm sàng.
- [ ] Phần công suất mất bị chặn trên các kênh liên quan; hủy lịch không tự mở chỗ; có đối chiếu lịch phát sinh trong cửa sổ đồng bộ.
- [ ] Ba lần đổi có chấp thuận đúng phương án, giữ chỗ còn hiệu lực, kiểm tra phiên bản và liên kết lịch cũ–mới; yêu cầu lặp/cạnh tranh không tạo thêm cam kết.
- [ ] Báo cáo tách `12 = 7 + 3 + 1 + 1`, `5 = 3 + 1 + 1`, tỷ lệ giải quyết `4/5`, tám lịch gốc `booked` và bảy lịch thực thi được tại D0.
- [ ] X khớp 3/3, Y khớp 4/4 sau cam kết; không cộng bốn lịch có sẵn tại đích vào nhu cầu gốc và không để giữ chỗ tạm mồ côi.
- [ ] Đối chiếu thu 1.000.000, hoàn thành công 200.000, còn giữ 800.000 đồng; phân bổ 600.000/200.000 và không ghi thu mới khi chỉ chuyển liên kết.
- [ ] Phân biệt tiền dự kiến mỗi bên chịu với đã thu/doanh thu; thử nhánh RF006 chưa xác minh, nghĩa vụ hoàn mở và thông báo hoàn lặp.
- [ ] CASE012 còn chủ hồ sơ, việc kế tiếp và cơ chế chuyển cấp; chặn đóng sự kiện khi còn tồn lịch, tách mọi hồ sơ tiền bàn giao theo chính sách được duyệt.
- [ ] Kiểm tra lượt/chỉ định/kết quả theo quy trình riêng, không xóa lịch sử hoặc tự gộp hồ sơ; xuất/gửi đúng dữ liệu tối thiểu theo quyền và có nhật ký truy nguyên.

## Tài liệu tham khảo

Các trang dưới đây đã được mở để đối chiếu khái niệm; bài cố định tham chiếu FHIR **R4, v4.0.1**, không trộn tên trường của phiên bản khác:

- [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): đối tượng đặt hẹn, phản hồi các bên và ví dụ thay thế lịch. Không quy định chính sách hoàn tiền hoặc thứ tự ưu tiên của cơ sở.
- [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html): tổ chức khả dụng và tách khỏi dữ liệu lịch hẹn, giúp phân tích quyền xem công suất khác với quyền xem người có lịch.
- [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html): mô tả khoảng đặt, trạng thái khả dụng và dấu hiệu vượt đặt. Một trường đánh dấu không cấp quyền vượt công suất.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham chiếu thiết kế nhật ký an ninh, truy cập và thao tác; không thay thế toàn bộ lịch sử nghiệp vụ hay sổ tiền.

Danh sách trường nội bộ, cách liên kết lịch thay thế, quy trình xử lý ngoại lệ và toàn bộ chính sách tài chính trong bài là mô hình thiết kế giả lập để luyện phân tích nghiệp vụ. Khi triển khai, cần xác nhận quy trình, thẩm quyền, chính sách tiền, điều kiện bên chi trả và ánh xạ tích hợp của chính cơ sở.

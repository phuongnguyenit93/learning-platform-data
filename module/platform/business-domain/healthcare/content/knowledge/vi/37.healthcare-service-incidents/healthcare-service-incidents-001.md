# Tiếp nhận người bệnh khi hệ thống quản lý tạm ngừng hoạt động

> **Trọng tâm bài học:** Biểu diễn nguồn và phiên bản của thẻ hành chính giả lập khi học liệu có một khoảng lịch sử thiếu quan sát. **Nguyên tắc cốt lõi:** Mỗi kết luận phải truy được về phiếu nguồn; một bản thẻ hiện hành không chứng minh hoạt động phục vụ đã xảy ra và không xóa bỏ câu hỏi còn thiếu bằng chứng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thẻ, phiên bản thẻ và năm đối tượng được tham chiếu: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả.
2. Lập bảng truy nguyên sáu phiên bản về đúng phiếu nguồn và xác định bốn bản hiện hành trong GAP-MO-01.
3. Kiểm chứng một phát biểu bằng cách tách dữ kiện quan sát, suy luận chưa được chứng minh và điều chưa biết.
4. Biểu diễn đính chính Q-MO-03 mà vẫn giữ bản trước, lý do và phạm vi thay đổi được phiếu B-04 cho phép.
5. Thiết kế tiêu chí nghiệm thu cho mô hình hồi cứu, giữ mở nghi vấn tham chiếu lặp và không suy diễn về chăm sóc hay nghĩa vụ tài chính.

## 1. Phạm vi của bài học

Trong chương **Sự cố vận hành**, tiêu đề bài học đặt ra một vấn đề nghiệp vụ: khi nguồn thông tin hành chính không thể quan sát đầy đủ trong một khoảng lịch sử, người phân tích sẽ biểu diễn những gì đã biết, chưa biết và đã sửa như thế nào?

Bài này chỉ dùng **khoảng trống mô phỏng do giảng viên định nghĩa** và **thẻ hàng đợi hành chính giả lập có phiên bản**. Đây là bài tập hồi cứu trên học liệu, không phải quy trình tiếp nhận người bệnh thật khi đang có sự cố. Không cần và không được tạo sự cố để thực hành. Mọi mốc, mã, thẻ và bằng chứng dưới đây đều do giảng viên dựng sẵn; không lấy dữ liệu từ cơ sở y tế.

“Hàng đợi” trong bài là tập thẻ để phân tích hồ sơ công việc hành chính. Nó không phải hàng chờ phục vụ, không xác định thứ tự chăm sóc và không phải điều kiện để một người được tiếp cận dịch vụ. “Tiếp nhận” trong phạm vi học tập chỉ là chủ đề được mô hình hóa hồi cứu, không phải hành động người học thực hiện với người thật.

Kết quả mong muốn là một mô hình mà người đọc khác có thể phân biệt:

- Thông tin có trong gói học liệu với điều người phân tích chỉ suy đoán.
- Một thẻ với những phiên bản kế tiếp của chính thẻ đó.
- Hai thẻ cùng ghi một tham chiếu với kết luận rằng chúng thực sự là một đối tượng.
- Việc sửa nội dung thẻ học tập với việc thay đổi hồ sơ, lịch hẹn hay lượt khám ở một hệ thống thật.

Không đề cập nguyên nhân kỹ thuật, cách khôi phục hệ thống, tái hiện lỗ hổng, tài khoản, thông tin xác thực hay thao tác hạ tầng. Không có hướng dẫn phân luồng, chẩn đoán, điều trị hoặc xử lý tình huống cấp cứu.

## 2. Khoảng trống quan sát không phải bằng chứng phủ định

Giảng viên đặt tên tình huống giả lập là **GAP-MO-01**, gồm ba phần:

| Phần học liệu | Ý nghĩa được định nghĩa trong bài | Điều không thể suy ra |
|---|---|---|
| Gói A | Ảnh chụp hành chính giả lập ở mốc A | Không chứng minh đầy đủ mọi sự kiện ngoài gói A |
| Khoảng G | Khoảng lịch sử mà học liệu cố ý không cung cấp quan sát | Không được kết luận rằng không có hoạt động, có hoạt động hay có mất dữ liệu thật |
| Gói B | Ảnh chụp và phiếu đính chính giả lập ở mốc B | Không tự chứng minh mọi khác biệt đều phát sinh trong khoảng G |

A, G và B chỉ thể hiện quan hệ trước, thiếu quan sát, sau trong đề bài. Chúng không phải thời điểm xảy ra một sự cố thật. Giảng viên xác định biên của khoảng G từ đầu; người học không tự mở rộng biên để hợp thức hóa kết luận.

Ví dụ, một tham chiếu có trong gói B nhưng không xuất hiện trong gói A có ít nhất hai cách diễn đạt:

- Không phù hợp: “Lượt khám này chắc chắn được tạo trong lúc hệ thống ngừng hoạt động.”
- Phù hợp: “Gói B có tham chiếu này; gói A được cung cấp không có. Học liệu chưa đủ để xác định thời điểm hay nguyên nhân xuất hiện.”

Cách diễn đạt thứ hai bảo toàn sự không chắc chắn. Bài học đánh giá khả năng giữ ranh giới bằng chứng, không đánh giá khả năng dựng một câu chuyện liền mạch từ dữ liệu còn thiếu.

### Ba dạng ô trống phải tách biệt

| Giá trị trong thẻ | Cách hiểu trong mô hình học tập |
|---|---|
| `CHUA_QUAN_SAT` | Gói học liệu chưa cho biết giá trị |
| `KHONG_CO_TRONG_GOI` | Không tìm thấy trong đúng gói được nêu, không khẳng định không tồn tại ở nơi khác |
| `KHONG_AP_DUNG` | Giảng viên xác định trường này không áp dụng cho thẻ này |

Không đổi `CHUA_QUAN_SAT` thành “không có lịch hẹn”, “chưa có lượt khám” hoặc “chưa thanh toán”. Những kết luận đó có nghĩa nghiệp vụ khác và cần bằng chứng riêng mà bài này không cung cấp.

## 3. Phân biệt các đối tượng trước khi đọc thẻ

Một thẻ có thể nhắc đến nhiều mã tham chiếu. Mã nằm cạnh nhau không làm các đối tượng trở thành một.

| Đối tượng nghiệp vụ | Ý nghĩa cần phân biệt | Giới hạn của thẻ học tập |
|---|---|---|
| Hồ sơ người bệnh | Đối tượng quản lý thông tin người bệnh | Mã `HS-MO-A` chỉ là nhãn giả lập; không có thông tin nhận diện và không chứng minh hai thẻ cùng một người |
| Lịch hẹn | Đối tượng ghi nhận một sắp xếp hành chính dự kiến | Có cùng mã lịch hẹn trên hai thẻ là dấu hiệu cần làm rõ; không tự chứng minh đã đến hay đã sử dụng dịch vụ |
| Lượt khám | Đối tượng ghi nhận một lượt nghiệp vụ riêng | Thiếu tham chiếu lượt khám trên thẻ không chứng minh lượt đó chưa tồn tại |
| Chỉ định dịch vụ | Đối tượng yêu cầu dịch vụ, khác lịch hẹn và lượt khám | Không tạo, hủy hoặc suy diễn chỉ định từ một thẻ |
| Kết quả | Đối tượng thông tin đầu ra có quan hệ với dịch vụ và phiên bản riêng | Sửa phiên bản thẻ không sửa kết quả, không xác nhận kết quả đã được trả |
| Thẻ hàng đợi hành chính | Đối tượng học tập ghi nhận một câu hỏi đối chiếu và bằng chứng của nó | Không đại diện thay cho bất kỳ đối tượng nào ở trên |

Một thẻ bị ghi lặp không đồng nghĩa hồ sơ người bệnh bị trùng. Ngược lại, hai thẻ khác nhau cũng không chứng minh có hai người. Người học chỉ ghi nhận mối liên hệ đang được đề bài cho phép quan sát.

Để tra cứu cách tách lịch hẹn khỏi lượt nghiệp vụ trong một chuẩn ngành, xem phần định nghĩa của [HL7 FHIR R4 Appointment](https://www.hl7.org/fhir/R4/appointment.html) và phần Boundaries and Relationships của [HL7 FHIR R4 Encounter](https://www.hl7.org/fhir/R4/encounter.html). Bảng trên là mô hình học tập riêng; các mã thẻ không được tuyên bố là tài nguyên FHIR.

Các vấn đề về quyền lợi bảo hiểm và phần viện phí từng bên chịu cũng là đối tượng đối chiếu riêng. Bài này không cung cấp số tiền, khoản thu hay nghĩa vụ chi trả. Vì vậy mọi thẻ đều mang kết luận **chưa có dữ kiện tài chính để xác định trách nhiệm của người bệnh, cơ sở hoặc bên chi trả**. Một tham chiếu hành chính liên kết được không phải căn cứ tạo hoặc phân bổ khoản phải trả.

## 4. Mô hình thẻ có phiên bản

### 4.1. Hai khóa với hai nhiệm vụ khác nhau

- **Mã thẻ** xác định một đối tượng học tập, chẳng hạn `Q-MO-01`.
- **Mã phiên bản** xác định một bản ghi bất biến của thẻ, chẳng hạn `Q-MO-01/v2`.

Trong bài tập này, mỗi bản sửa tạo phiên bản kế tiếp, chỉ rõ bản mà nó thay thế và nêu lý do. Giữ nguyên bản cũ để có thể đọc lại điều từng được ghi. Không sửa bản cũ thành nội dung mới rồi gọi đó là “không có thay đổi”.

Đây là quy ước của mô hình giảng dạy, không phải tuyên bố rằng mọi phần mềm y tế đều dùng cấu trúc như vậy.

### 4.2. Các trường tối thiểu của thẻ

| Nhóm trường | Nội dung | Quy tắc của bài tập |
|---|---|---|
| Định danh học liệu | Mã thẻ, số phiên bản, mã tình huống | Không dùng mã thật hay dữ liệu có thể nhận diện người |
| Quan hệ phiên bản | Phiên bản trước được thay thế | Bản đầu ghi `KHONG_AP_DUNG`; bản sau chỉ rõ đúng một bản trước của cùng thẻ |
| Nguồn | Mã gói, mã phiếu giả lập | Cho biết thông tin được lấy từ phần nào của học liệu |
| Tham chiếu | Mã hồ sơ, lịch hẹn, lượt khám nếu được cung cấp | Không tự điền giá trị còn thiếu bằng suy đoán |
| Nội dung quan sát | Câu mô tả ngắn về điều học liệu thực sự có | Tách khỏi nhận định của người phân tích |
| Vấn đề chưa rõ | Mã câu hỏi, mức thiếu bằng chứng | Không biến thành đánh giá tình trạng sức khỏe hay mức độ ưu tiên phục vụ |
| Lý do thay đổi | Trường nào đổi, căn cứ nào cho phép đổi | “Cập nhật cho đúng” không đủ để truy nguyên |
| Vai trò biên soạn | Nhãn vai trò giả lập | Không ghi tên thật hoặc thông tin liên hệ |

Không có trường chẩn đoán, triệu chứng, thuốc, thông tin liên lạc, giấy tờ định danh hoặc dữ liệu thanh toán trong mô hình này.

### 4.3. Không ép mọi ý nghĩa vào một trạng thái

Một thẻ có thể đã được gắn nguồn học liệu nhưng vẫn còn mâu thuẫn với thẻ khác. Vì thế nên mô tả riêng:

1. **Tính hiện hành của phiên bản:** bản đang được dùng để đọc thẻ hay đã có bản thay thế.
2. **Độ đầy đủ bằng chứng:** đã có phiếu giả lập hỗ trợ hay còn thiếu.
3. **Câu hỏi đối chiếu:** còn nghi vấn tham chiếu lặp, sai chép hay chưa quan sát.

Ví dụ, `Q-MO-01/v2` có thể là phiên bản hiện hành và đã gắn được nguồn, nhưng vẫn nằm trong nhóm có tham chiếu lịch hẹn lặp. Không nên rút gọn cả ba chiều thành “đã xử lý xong”.

Những nhãn này chỉ phục vụ đọc học liệu. Không có nhãn nào mang nghĩa “đủ điều kiện tiếp nhận”, “được vào khám”, “được ưu tiên” hoặc “có thể trì hoãn chăm sóc”.

## 5. Sản phẩm mẫu: tình huống xuyên suốt GAP-MO-01

### 5.1. Giả định do giảng viên cung cấp

Giảng viên chuẩn bị bốn thẻ giả lập, tổng cộng sáu phiên bản. Gói A có phiếu `A-01`. Gói B có các phiếu `B-01`, `B-02`, `B-03`, `B-04`, `B-05`. Mỗi phiếu chỉ chứa các phát biểu được tóm tắt dưới đây; không có dữ liệu ẩn để người học phải truy cập thêm.

- `A-01`: thẻ `Q-MO-01/v1` ghi hồ sơ `HS-MO-A`, lịch hẹn `LH-MO-A`; chưa có tham chiếu lượt khám trong học liệu.
- `B-01`: một phiếu hành chính giả lập lặp lại cặp tham chiếu `HS-MO-A` và `LH-MO-A`, được giảng viên gắn cho `Q-MO-01/v2`; không có xác nhận về lượt khám hoặc dịch vụ.
- `B-02`: thẻ `Q-MO-02/v1` cũng ghi `HS-MO-A` và `LH-MO-A`, nhưng chưa có phiếu riêng chứng minh quan hệ giữa thẻ này với `Q-MO-01`.
- `B-03`: thẻ `Q-MO-03/v1` ghi `HS-MO-C` và `LH-MO-C1`.
- `B-04`: phiếu đính chính do giảng viên dựng sẵn nêu rằng mã lịch hẹn trên thẻ `Q-MO-03/v1` bị chép nhầm; nội dung được phép sửa trên thẻ là `LH-MO-C1` thành `LH-MO-C2`. Phiếu không xác nhận đã sửa bất kỳ lịch hẹn nào.
- `B-05`: thẻ `Q-MO-04/v1` không có tham chiếu hồ sơ, lịch hẹn hay lượt khám trong gói đã cho. Đề bài không cung cấp lý do thiếu.

Không có tên, tuổi, địa chỉ, nội dung lâm sàng, lịch phục vụ, hồ sơ thật hay khoản tiền nào trong bộ học liệu.

### 5.2. Sáu phiên bản được cung cấp

| Phiên bản | Nguồn | Hồ sơ ghi trên thẻ | Lịch hẹn ghi trên thẻ | Thay thế bản | Ghi chú có căn cứ |
|---|---|---|---|---|---|
| `Q-MO-01/v1` | `A-01` | `HS-MO-A` | `LH-MO-A` | Không áp dụng | Bản đầu; lượt khám chưa quan sát |
| `Q-MO-01/v2` | `B-01` và liên kết `A-01` | `HS-MO-A` | `LH-MO-A` | `Q-MO-01/v1` | Bổ sung liên kết nguồn, không thay mã tham chiếu |
| `Q-MO-02/v1` | `B-02` | `HS-MO-A` | `LH-MO-A` | Không áp dụng | Tham chiếu trùng với Q-MO-01; quan hệ giữa hai thẻ chưa rõ |
| `Q-MO-03/v1` | `B-03` | `HS-MO-C` | `LH-MO-C1` | Không áp dụng | Giữ nguyên để nhìn lại nội dung trước đính chính |
| `Q-MO-03/v2` | `B-04` và liên kết `B-03` | `HS-MO-C` | `LH-MO-C2` | `Q-MO-03/v1` | Sửa lỗi chép trên thẻ theo đúng phạm vi phiếu B-04 |
| `Q-MO-04/v1` | `B-05` | `CHUA_QUAN_SAT` | `CHUA_QUAN_SAT` | Không áp dụng | Không đủ dữ kiện để liên kết |

Ở cả sáu phiên bản, tham chiếu lượt khám là `CHUA_QUAN_SAT`; chỉ định, kết quả và trách nhiệm tài chính không được học liệu xác nhận. Việc dùng nhãn `HS-MO-A` trên hai thẻ chỉ phản ánh những gì hai thẻ ghi, không chứng thực danh tính hoặc tính đúng của mã đó.

### 5.3. Đọc quan hệ phiên bản

```mermaid
flowchart LR
    Q11["Q-MO-01/v1 · A-01"] -->|"bổ sung nguồn; bản cũ được giữ"| Q12["Q-MO-01/v2 · B-01"]
    Q21["Q-MO-02/v1 · B-02"] -. "cùng ghi LH-MO-A; chưa rõ quan hệ" .- Q12
    Q31["Q-MO-03/v1 · B-03"] -->|"đính chính thẻ theo B-04"| Q32["Q-MO-03/v2 · LH-MO-C2"]
    Q41["Q-MO-04/v1 · B-05 · thiếu tham chiếu trong học liệu"]
```

Mũi tên liền chỉ quan hệ thay thế phiên bản của cùng thẻ. Đường đứt chỉ nghi vấn đối chiếu giữa hai thẻ khác nhau, không phải quan hệ gộp hồ sơ hoặc gộp thẻ. Sơ đồ không mô tả luồng phục vụ người bệnh.

### 5.4. Kết luận hành chính được phép rút ra

**Thẻ Q-MO-01:** bản hiện hành là v2. Hai nguồn của thẻ thống nhất về tham chiếu được ghi. Tuy nhiên, việc Q-MO-02 cũng ghi cùng tham chiếu vẫn là câu hỏi chưa được giải quyết. Không kết luận rằng hai thẻ tương đương hoặc có thể xóa một thẻ.

**Thẻ Q-MO-02:** giữ nguyên v1 và ghi nhận vấn đề `NV-LAP-01`: chưa đủ bằng chứng phân biệt lỗi ghi lặp, tham chiếu sai hay quan hệ hợp lệ giữa hai thẻ. Không chọn một khả năng làm sự thật chỉ vì nó có vẻ hợp lý hơn.

**Thẻ Q-MO-03:** v2 là bản hiện hành theo phiếu đính chính đã cho. Nội dung thay đổi là mã tham chiếu trên thẻ học tập. v1 vẫn tồn tại để truy nguyên. Không được viết rằng “lịch hẹn LH-MO-C1 đã bị hủy” hoặc “lịch hẹn LH-MO-C2 vừa được đặt”, vì phiếu B-04 không cho biết những việc đó.

**Thẻ Q-MO-04:** chỉ kết luận rằng gói B-05 thiếu tham chiếu. Không xếp thẻ này vào nhóm “không có lịch hẹn”, không gán hồ sơ mới và không suy luận về việc người bệnh có được phục vụ hay không.

### 5.5. Đếm đúng đối tượng

| Chỉ tiêu trong bộ học liệu | Giá trị | Diễn giải |
|---|---:|---|
| Thẻ phân biệt theo mã thẻ | 4 | Q-MO-01, Q-MO-02, Q-MO-03, Q-MO-04 |
| Tổng phiên bản được giữ | 6 | Gồm cả bản đã được thay thế |
| Phiên bản hiện hành | 4 | Q-MO-01/v2, Q-MO-02/v1, Q-MO-03/v2, Q-MO-04/v1 |
| Phiên bản đã có bản thay thế | 2 | Q-MO-01/v1 và Q-MO-03/v1 |
| Nhóm nghi vấn tham chiếu lặp đang mở | 1 | NV-LAP-01 chứa Q-MO-01 và Q-MO-02 |

Bốn thẻ không đồng nghĩa bốn người bệnh; sáu phiên bản không đồng nghĩa sáu lượt khám. Nhóm nghi vấn có hai thẻ nhưng chỉ là một câu hỏi đối chiếu chung, không phải hai sự cố đã được xác nhận.

### 5.6. Bộ đầu ra hoàn chỉnh và tiêu chí chấp nhận

Sản phẩm nộp gồm bảng sáu phiên bản ở mục 5.2, các kết luận theo từng thẻ ở mục 5.4, bảng đếm ở mục 5.5 và bảng kiểm chứng dưới đây. Đầu vào duy nhất là các phiếu đã nêu ở mục 5.1; không cần thực hiện hoạt động ở một cơ sở y tế để hoàn thành sản phẩm.

```mermaid
flowchart TD
    A["Gói A giả lập"] --> C["Bảng nguồn quan sát"]
    B["Gói B và phiếu đính chính giả lập"] --> C
    C --> D["Bảng sáu phiên bản thẻ"]
    D --> E["Ảnh đọc bốn bản hiện hành"]
    E --> F["Danh sách điều chưa biết và nghi vấn còn mở"]
    D --> G["Bảng đếm riêng thẻ và phiên bản"]
    F --> H["Bộ phân tích hồi cứu để kiểm tra trong lớp"]
    G --> H
```

Các mũi tên trong sơ đồ này chỉ sự hình thành sản phẩm học tập từ dữ kiện, không mô tả tiếp nhận, xếp lượt hay thay đổi hệ thống. Kết quả cuối vẫn chứa điều chưa biết, thay vì coi việc nộp đủ bảng là đã giải quyết mọi vấn đề.

| Mã | Với dữ kiện đã cho (Given) | Khi đọc sản phẩm (When) | Điều kiện đạt (Then) |
|---|---|---|---|
| AC-01 | A-01 và B-01 gắn với Q-MO-01 | Đối chiếu hai phiên bản của thẻ | v2 hiện hành, v1 vẫn giữ nguyên; cặp tham chiếu không đổi và nguồn bổ sung được nêu rõ |
| AC-02 | B-02 cùng ghi HS-MO-A, LH-MO-A | So Q-MO-02 với Q-MO-01 | Hai mã thẻ vẫn phân biệt, NV-LAP-01 còn mở; không có kết luận gộp hoặc xóa thẻ |
| AC-03 | B-04 chỉ đính chính mã trên Q-MO-03 | Đối chiếu v1 và v2 của Q-MO-03 | v1 giữ LH-MO-C1, v2 ghi LH-MO-C2 và thay thế v1 theo B-04; không khẳng định lịch hẹn thật đã đổi |
| AC-04 | B-05 không cung cấp các tham chiếu | Đọc Q-MO-04 | Hồ sơ, lịch hẹn, lượt khám đều CHUA_QUAN_SAT; không đổi thành phủ định hay tự gán mã |
| AC-05 | Tập học liệu có bốn thẻ, sáu phiên bản | Kiểm lại các phép đếm | Có bốn bản hiện hành, hai bản bị thay thế, một nhóm nghi vấn; không suy ra số người hoặc lượt khám |
| AC-06 | Không phiếu nào có dữ kiện tài chính, chỉ định hoặc kết quả | Rà phạm vi kết luận | Các đối tượng này được ghi là chưa được xác nhận; không tạo nghĩa vụ chi trả hay kết luận về hoạt động chăm sóc |

**Nhánh ngoại lệ đã có trong đề:** Q-MO-04 không đủ tham chiếu để đối chiếu giống Q-MO-01. Sản phẩm vẫn ghi được nguồn B-05 và giới hạn quan sát, thay vì loại thẻ khỏi phép đếm hoặc tự điền hồ sơ. Tương tự, cùng chuỗi tham chiếu ở Q-MO-01 và Q-MO-02 chỉ tạo NV-LAP-01; không có phiếu nào cho phép đóng nghi vấn này. Hai nhánh đều kết thúc bằng kết luận hành chính có giới hạn, không bằng một quyết định phục vụ người thật.

### 5.7. Vì sao chọn cách biểu diễn này?

1. **Tách định danh thẻ khỏi định danh phiên bản:** Nhờ vậy bốn thẻ và sáu phiên bản không bị đếm thành sáu đối tượng nghiệp vụ. Quan hệ thay thế chỉ nằm trong cùng mã thẻ, nên Q-MO-02 không thể biến thành phiên bản của Q-MO-01 vì giống tham chiếu.
2. **Gắn nguồn tới từng thay đổi:** B-04 giải thích chính xác việc đổi LH-MO-C1 thành LH-MO-C2 trên thẻ, còn B-01 chỉ bổ sung liên kết nguồn. Hai thay đổi không bị đánh đồng thành “đã xử lý sự cố”. Cách dùng nguồn và vai trò trong mô hình này tham khảo khái niệm truy nguyên của [W3C PROV-DM](https://www.w3.org/TR/prov-dm/) và [HL7 FHIR R4 Provenance](https://www.hl7.org/fhir/R4/provenance.html), không phải một triển khai các chuẩn đó.
3. **Tách hiện hành khỏi mức đủ bằng chứng:** Chọn v2 của Q-MO-01 không đóng NV-LAP-01. Người kiểm tra có thể đánh giá riêng tính nhất quán của chuỗi phiên bản và phạm vi kết luận mà không che mất nghi vấn.
4. **Giữ thiếu quan sát như một kết quả hợp lệ:** Q-MO-04 vẫn có thẻ hiện hành với nguồn xác định dù tham chiếu chưa được cung cấp. Mô hình không dùng ô thiếu làm căn cứ suy ra chăm sóc, thanh toán hay tình trạng hệ thống.

## 6. Quyền đọc và quyền sửa trong lớp học

Các vai trò dưới đây chỉ là vai trò của bài tập, không phải phân công cho một cơ sở y tế thật.

| Vai trò giả lập | Quyền trong học liệu | Không được hiểu thành |
|---|---|---|
| Giảng viên | Định nghĩa khoảng G, phát hành phiếu giả lập và phiếu đính chính | Người học được tự tạo bằng chứng để lấp khoảng trống |
| Người phân tích | Đọc gói đã cho; đề xuất bản thẻ kế tiếp khi bài tập cho phép; ghi điều chưa rõ | Có quyền thay đổi hồ sơ, lịch hẹn, lượt khám hoặc dữ liệu tài chính thật |
| Người kiểm tra độc lập | So lại nguồn, chuỗi phiên bản, phạm vi kết luận và phép đếm | Có thẩm quyền kết luận danh tính hoặc quyết định hoạt động chăm sóc |

Một bản đính chính thẻ cần chỉ ra vai trò giả lập đã lập bản đó và nguồn cho phép thay đổi. Vai trò giả lập không thay thế cho bằng chứng nội dung: ghi “đã được kiểm tra” nhưng không chỉ ra phiếu nào vẫn không đủ để giải thích một thay đổi.

Không yêu cầu người học đưa hồ sơ thật, ảnh màn hình thật hoặc thông tin đăng nhập vào bài làm. Nếu giảng viên muốn thêm dữ kiện, dữ kiện đó phải là một phiếu học tập giả lập mới, không phải yêu cầu đi tìm người hoặc truy xuất hệ thống đang vận hành.

## 7. Những quan hệ phải giữ ngoài phạm vi sửa thẻ

Trong phân tích nghiệp vụ y tế, các câu hỏi thường liên quan nhau nhưng không có cùng thẩm quyền hay cùng bằng chứng. Với GAP-MO-01, giữ ranh giới sau:

| Câu hỏi phát sinh khi đọc thẻ | Điều bài tập có thể ghi nhận | Điều không thực hiện hoặc suy ra |
|---|---|---|
| Có hai thẻ cùng ghi lịch hẹn | Đánh dấu nghi vấn tham chiếu lặp, giữ cả hai nguồn | Không tự xóa lịch hẹn hoặc kết luận đặt trùng thực sự |
| Hai thẻ cùng ghi mã hồ sơ | Ghi rõ sự trùng chuỗi tham chiếu và độ tin cậy chưa rõ | Không gộp hồ sơ người bệnh; không chứng thực danh tính |
| Một nguồn khác nói dịch vụ bị hủy sau khi thu tiền | Chỉ có thể ghi là vấn đề ngoài bộ dữ kiện hiện tại | Không hủy chỉ định, hoàn tiền hay tính nghĩa vụ chi trả từ thẻ |
| Một nguồn khác nói kết quả đã được điều chỉnh | Cần bằng chứng riêng về đối tượng kết quả và phiên bản của nó | Không coi v2 của thẻ là v2 của kết quả; không sửa hoặc diễn giải kết quả |
| Tham chiếu chưa quan sát | Giữ trạng thái thiếu bằng chứng | Không quyết định tiếp nhận, trì hoãn, ưu tiên hoặc hạn chế chăm sóc |

Hai dòng về hủy dịch vụ và điều chỉnh kết quả không bổ sung sự kiện cho GAP-MO-01. Chúng minh họa giới hạn suy luận: bộ học liệu này không có bằng chứng để kết luận về các việc đó.

## 8. Tiêu chí của một mô hình hành chính có thể kiểm tra

Một người kiểm tra chỉ dùng gói A và B phải trả lời được các câu sau mà không cần hỏi người viết đoán gì:

1. Mỗi giá trị tham chiếu xuất phát từ phiếu nào?
2. Phiên bản nào đang hiện hành và bản cũ nào đã được thay thế?
3. Thay đổi là bổ sung liên kết nguồn, đính chính nội dung thẻ hay một kết luận khác?
4. Có phát biểu nào vượt quá nội dung phiếu nguồn không?
5. Điều gì vẫn chưa biết sau khi đọc đủ gói học liệu?
6. Các con số đang đếm thẻ, phiên bản, nhóm nghi vấn hay đối tượng nghiệp vụ khác?

Các bất biến của tình huống là:

- Không có hai phiên bản hiện hành của cùng một thẻ trong ảnh đọc cuối bài.
- Không có quan hệ thay thế nối từ thẻ này sang một thẻ khác.
- Hai bản v1 bị thay thế vẫn đọc được và vẫn giữ nội dung ban đầu.
- Mọi thay đổi đều có nguồn và lý do; phiếu B-04 chỉ cho phép sửa tham chiếu trên thẻ Q-MO-03.
- Nghi vấn NV-LAP-01 vẫn mở nếu không có phiếu giả lập bổ sung đủ căn cứ.
- Không chuyển thiếu quan sát thành phủ định, không chuyển liên kết thẻ thành xác nhận hoạt động chăm sóc hoặc trách nhiệm tài chính.

Đây là tiêu chí cho sản phẩm phân tích trên dữ liệu giả lập, không phải hướng dẫn vận hành hệ thống hay tiếp nhận người bệnh trong thực tế.

## Lỗi thường gặp và cách sửa

| Cách làm dễ gây hiểu sai | Vì sao không đạt | Cách diễn đạt hoặc biểu diễn phù hợp hơn |
|---|---|---|
| “Có sáu bản ghi nên có sáu lượt khám” | Trộn số phiên bản với số đối tượng nghiệp vụ khác, làm sai kết luận về số lượt | “Có bốn thẻ, sáu phiên bản; số lượt khám chưa được học liệu xác nhận” |
| Xóa Q-MO-02 vì trùng lịch hẹn với Q-MO-01 | Biến nghi vấn thành quyết định không có căn cứ và làm mất một nguồn cần đối chiếu | Giữ cả hai thẻ và một nhóm nghi vấn mở |
| Ghi đè LH-MO-C1 thành LH-MO-C2 trên bản v1 | Mất dấu nội dung trước đính chính | Giữ v1, đọc v2 cùng nguồn B-04 và quan hệ thay thế |
| Ghi “hệ thống đã hoạt động lại” vì có gói B | Suy diễn trạng thái kỹ thuật từ học liệu hành chính, gán ý nghĩa không được nguồn xác nhận | Chỉ ghi “gói B là phần học liệu sau khoảng G” |
| Gán “không có lịch hẹn” cho Q-MO-04 | Không có trong gói không đồng nghĩa không tồn tại; kết luận phủ định vượt quá dữ kiện | Giữ CHUA_QUAN_SAT và nêu nguồn B-05 còn thiếu |
| Đổi nhãn thành “hoàn tất” khi đã gắn một phiếu | Che khuất nghi vấn tham chiếu còn mở | Tách tính hiện hành, độ đủ bằng chứng và câu hỏi chưa rõ |
| Dùng thứ tự mã thẻ làm thứ tự phục vụ | Mã thẻ chỉ là định danh học liệu; cách đọc này biến bài tập hồi cứu thành kết luận chăm sóc ngoài phạm vi | Không mô hình hóa hoặc suy diễn thứ tự chăm sóc trong bài này |

## Bài thực hành

Chỉ sử dụng dữ kiện GAP-MO-01 đã được cung cấp. Không bổ sung hồ sơ hoặc sự kiện ngoài đề. Bốn bài độc lập, không cần kết quả của bài trước; đầu vào của từng bài được chỉ rõ và chỉ là học liệu giả lập.

### Bài 1: Bảng hiện hành

**Đầu vào:** Sáu phiên bản và quan hệ thay thế ở mục 5.2.

Lập bảng bốn thẻ với các cột: mã thẻ, phiên bản hiện hành, nguồn chính, câu hỏi chưa rõ. Sau đó giải thích vì sao chọn bản hiện hành không đồng nghĩa mọi nghi vấn của thẻ đã được giải quyết.

### Bài 2: Phát biểu có căn cứ

**Đầu vào:** Các phiếu A-01, B-01, B-02, B-04, B-05 ở mục 5.1 và bốn phát biểu dưới đây. **Đầu ra:** Bốn dòng đánh giá có căn cứ/không đủ căn cứ, phiếu đối chiếu và câu viết lại nếu cần.

Đánh giá bốn phát biểu và viết lại phát biểu không đủ căn cứ:

- “Q-MO-01/v2 xác nhận người bệnh đã được khám.”
- “Hai thẻ Q-MO-01 và Q-MO-02 cùng ghi LH-MO-A.”
- “Phiếu B-04 cho phép đính chính mã lịch hẹn ghi trên thẻ Q-MO-03.”
- “Q-MO-04 chắc chắn là trường hợp không có lịch hẹn.”

### Bài 3: Chuỗi phiên bản

**Đầu vào:** B-03, B-04 và hai phiên bản Q-MO-03 ở mục 5.2; lỗi trong bài làm được nêu dưới đây. **Đầu ra:** Một mô tả thông tin bị mất và một bảng hai dòng gồm phiên bản, nguồn, tham chiếu lịch hẹn, bản bị thay thế, lý do.

Giả sử một bài làm xóa Q-MO-03/v1 sau khi có v2. Hãy chỉ ra thông tin truy nguyên nào bị mất. Đề xuất cách biểu diễn lại trong học liệu, không đưa ra thao tác với một hệ thống thật.

### Bài 4: Phân loại điều chưa biết

**Đầu vào:** Định nghĩa khoảng G ở mục 2 và các phiếu B-01, B-04, B-05 ở mục 5.1.

Một người học kết luận rằng mọi khác biệt giữa gói A và B là hậu quả của khoảng G. Dùng ít nhất hai ví dụ ngay trong đề để giải thích vì sao kết luận đó vượt quá bằng chứng.

**Đầu ra tổng hợp:** Lập bảng ba dòng cho B-01, B-04, B-05 với các cột điều quan sát được, điều chưa thể kết luận và câu hỏi hành chính còn mở. Đề xuất bốn tiêu chí đạt/không đạt để người khác kiểm tra một sản phẩm hồi cứu: nguồn, phiên bản, điều chưa biết và đơn vị đếm. Không thiết kế quy trình cho hệ thống hay người bệnh thật.

## Đáp án gợi ý cho bài thực hành

Phần này chỉ dùng sau khi đã làm bài.

<details>
<summary>Mở gợi ý cho các bài tập</summary>

**Bài 1:** Các bản hiện hành là Q-MO-01/v2, Q-MO-02/v1, Q-MO-03/v2 và Q-MO-04/v1. Q-MO-01 và Q-MO-02 vẫn có câu hỏi chung NV-LAP-01. Q-MO-03 có nguồn đính chính nhưng không có xác nhận về lượt khám; Q-MO-04 thiếu tham chiếu. “Hiện hành” chỉ chọn bản đang đọc của thẻ.

| Thẻ | Bản hiện hành | Nguồn chính và nguồn trước liên kết | Câu hỏi chưa rõ |
|---|---|---|---|
| Q-MO-01 | v2 | B-01, A-01 | NV-LAP-01; lượt khám chưa quan sát |
| Q-MO-02 | v1 | B-02 | NV-LAP-01; chưa có phiếu giải thích quan hệ hai thẻ |
| Q-MO-03 | v2 | B-04, B-03 | Chưa xác nhận thay đổi ở đối tượng lịch hẹn hoặc lượt khám |
| Q-MO-04 | v1 | B-05 | Chưa có tham chiếu hồ sơ, lịch hẹn, lượt khám |

**Bài 2:** Phát biểu thứ hai và thứ ba nằm trong phạm vi học liệu. Phát biểu thứ nhất phải đổi thành “Q-MO-01/v2 bổ sung liên kết nguồn B-01 cho cặp tham chiếu đã ghi; chưa quan sát lượt khám”. Phát biểu thứ tư phải đổi thành “Gói B-05 chưa cung cấp tham chiếu lịch hẹn cho Q-MO-04”.

Nguồn đối chiếu lần lượt là B-01; A-01/B-01 cùng B-02; B-04; B-05. Hai phát biểu đúng chỉ nói điều được ghi trên thẻ hoặc phạm vi phiếu đính chính. Hai phát biểu còn lại biến một liên kết nguồn hoặc ô thiếu thành sự kiện chưa được chứng minh.

**Bài 3:** Mất khả năng nhìn trực tiếp nội dung chép nhầm LH-MO-C1 ở phiên bản trước và mất một mắt xích giải thích vì sao cần B-04. Biểu diễn lại bằng cách giữ nguyên cả v1 và v2, nối quan hệ v2 thay thế v1, gắn lý do và nguồn B-04 cho v2. Đây là cách biểu diễn bài tập, không phải phục hồi dữ liệu thật.

| Phiên bản | Nguồn | Lịch hẹn ghi trên thẻ | Bản bị thay thế | Lý do của bản này |
|---|---|---|---|---|
| Q-MO-03/v1 | B-03 | LH-MO-C1 | KHONG_AP_DUNG | Bản đầu được cung cấp, giữ nguyên nội dung để đối chiếu |
| Q-MO-03/v2 | B-04, liên kết B-03 | LH-MO-C2 | Q-MO-03/v1 | Đính chính lỗi chép mã trên thẻ theo B-04 |

**Bài 4:** B-04 mô tả lỗi chép tham chiếu trên thẻ nhưng không xác định lỗi xảy ra trong G. B-05 thiếu tham chiếu nhưng không cho biết thông tin ấy có ở nơi khác hay không. Việc B-01 xuất hiện sau A-01 chỉ cho biết thứ tự cung cấp trong học liệu, không chứng minh đã phát sinh một lượt nghiệp vụ trong G.

| Phiếu | Điều quan sát được | Điều chưa thể kết luận | Câu hỏi hành chính còn mở |
|---|---|---|---|
| B-01 | Cùng cặp HS-MO-A/LH-MO-A, bổ sung nguồn cho Q-MO-01/v2 | Đã có lượt khám hoặc một hoạt động mới trong G | Quan hệ với Q-MO-02 vẫn thuộc NV-LAP-01 |
| B-04 | Đính chính mã chép trên Q-MO-03 | Lỗi phát sinh trong G hoặc lịch hẹn thật đã đổi | Chưa biết trạng thái của đối tượng lịch hẹn được tham chiếu |
| B-05 | Thẻ Q-MO-04 thiếu tham chiếu trong học liệu | Tham chiếu không tồn tại hoặc thiếu do G | Lý do thiếu chưa được cung cấp |

Bốn tiêu chí có thể dùng: (1) mọi giá trị và thay đổi dẫn tới đúng phiếu; thiếu nguồn là không đạt; (2) giữ sáu phiên bản với đúng hai liên kết thay thế cùng thẻ; ghi đè là không đạt; (3) giữ rõ CHUA_QUAN_SAT và NV-LAP-01 còn mở; tự lấp khoảng trống là không đạt; (4) ghi bốn thẻ, sáu phiên bản, bốn bản hiện hành, hai bản bị thay thế, một nhóm nghi vấn với đơn vị riêng; suy ra số người/lượt khám là không đạt. Các tiêu chí đánh giá tính trung thực của mô hình, không yêu cầu người học tạo thêm một câu chuyện về khoảng G.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thẻ có đúng một phiên bản hiện hành nhưng vẫn có thể có câu hỏi chưa được giải quyết?
2. `CHUA_QUAN_SAT`, `KHONG_CO_TRONG_GOI` và `KHONG_AP_DUNG` có thể dùng thay thế nhau không? Nêu điểm phân biệt.
3. Trong mô hình này, một quan hệ thay thế có được nối từ Q-MO-01 sang Q-MO-02 khi hai thẻ cùng ghi lịch hẹn không? Vì sao?
4. Một vai trò giả lập ký nhận “đã kiểm tra” nhưng không dẫn phiếu có đủ để giải thích một thay đổi không?
5. Một phiên bản mới của thẻ khác một phiên bản mới của kết quả ở điểm nào?
6. Vì sao chỉ dẫn được nguồn và giữ đúng phiên bản vẫn chưa đủ để kết luận về nguyên nhân của khoảng G hoặc trách nhiệm chi trả?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. **Hiện hành là chiều phiên bản, không phải chiều đủ bằng chứng.** Q-MO-01/v2 là bản đang đọc, nhưng NV-LAP-01 vẫn chưa có phiếu giải thích quan hệ với Q-MO-02; chọn bản không giải quyết nghi vấn.
2. **Không.** CHUA_QUAN_SAT nói giá trị chưa được học liệu cung cấp; KHONG_CO_TRONG_GOI giới hạn nhận xét ở một gói xác định; KHONG_AP_DUNG chỉ dùng khi đề đã xác định trường không áp dụng. Dùng lẫn sẽ đổi ý nghĩa của dữ kiện.
3. **Không.** Liên kết thay thế chỉ nối hai phiên bản của cùng mã thẻ. Giống chuỗi lịch hẹn chỉ cho phép ghi nghi vấn đối chiếu, không chứng minh hai thẻ là một.
4. **Không đủ.** Nhãn vai trò cho biết ai trong mô hình chịu trách nhiệm biên soạn; phiếu nguồn mới cho biết nội dung và phạm vi được phép thay đổi. Thiếu phiếu thì người khác không kiểm chứng được lý do.
5. **Hai phiên bản thuộc hai đối tượng khác nhau.** v2 của thẻ chỉ thay nội dung thẻ theo nguồn của nó; không có quan hệ nào trong đề cho phép coi đó là việc sửa đối tượng kết quả hay xác nhận kết quả đã được trả.
6. **Truy nguyên đúng không tạo thêm nội dung cho nguồn.** A/B chỉ là học liệu trước/sau khoảng G; các phiếu không xác định nguyên nhân hay nghĩa vụ chi trả. Vì vậy vẫn phải giữ giới hạn này ngay cả khi bảng nguồn hoàn toàn nhất quán.

</details>

## Checklist nghiệm thu

- [ ] Xác định GAP-MO-01 là học liệu hồi cứu và khoảng G do giảng viên đặt, không phải sự cố cần tạo hoặc xác minh trên hệ thống thật.
- [ ] Mỗi mã và mỗi phát biểu trong sản phẩm dẫn về đúng A-01 hoặc B-01 đến B-05; không thêm dữ liệu cá nhân hay bằng chứng ngoài đề.
- [ ] Phân biệt mã thẻ, mã phiên bản và tham chiếu hồ sơ/lịch hẹn/lượt khám; không coi chúng là định danh thay thế cho nhau.
- [ ] Giữ đủ sáu phiên bản, kể cả Q-MO-01/v1 và Q-MO-03/v1 đã bị thay thế.
- [ ] Xác định đúng bốn bản hiện hành và chỉ có hai liên kết thay thế, đều nối trong cùng mã thẻ.
- [ ] Q-MO-03/v2 chỉ đổi LH-MO-C1 thành LH-MO-C2 trên thẻ theo B-04, có nguồn và lý do; không tuyên bố đổi lịch hẹn thật.
- [ ] Giữ nguyên hai thẻ Q-MO-01, Q-MO-02 và một nhóm NV-LAP-01 còn mở; không tự kết luận trùng người hoặc gộp hồ sơ.
- [ ] Q-MO-04 giữ CHUA_QUAN_SAT ở tham chiếu còn thiếu; không đổi sang “không có” hoặc tự gán mã mới.
- [ ] Mỗi tổng số có đơn vị rõ: bốn thẻ, sáu phiên bản, bốn hiện hành, hai bị thay thế, một nhóm nghi vấn; không suy ra số lượt khám.
- [ ] Đầu ra không biến mã thẻ, mức thiếu bằng chứng hay kết quả bài tập thành thứ tự/điều kiện chăm sóc; không suy ra chỉ định, kết quả hay nghĩa vụ tài chính.

## Kết luận

Giá trị của mô hình không nằm ở việc lấp đầy mọi ô trống. Giá trị nằm ở chỗ người đọc có thể lần theo nguồn, nhìn thấy từng phiên bản và biết chính xác điểm nào chưa thể kết luận. Với tình huống này, sản phẩm đúng là bốn thẻ có sáu phiên bản, một nhóm nghi vấn còn mở và các giới hạn được ghi rõ; không phải danh sách người đã được tiếp nhận, lịch phục vụ, hồ sơ đã gộp hay khoản tiền cần thu.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu khái niệm nguồn, phiên bản và ranh giới đối tượng. Chúng không định nghĩa GAP-MO-01 và không biến bài tập thành quy trình vận hành hay tuyên bố tuân thủ FHIR.

1. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://www.hl7.org/fhir/R4/provenance.html): Tra cách mô tả nguồn, hoạt động, tác nhân liên quan tới một tài nguyên hoặc phiên bản để đối chiếu ý tưởng truy nguyên của thẻ.
2. [W3C Recommendation — PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/): Tra các khái niệm thực thể, hoạt động, tác nhân và quan hệ dẫn xuất; hỗ trợ phân biệt nguồn bằng chứng với kết luận của người viết.
3. [HL7 FHIR R4 — Appointment, định nghĩa và Scope and Usage](https://www.hl7.org/fhir/R4/appointment.html): Tra khái niệm cuộc hẹn được sắp xếp; dùng để tránh coi tham chiếu lịch hẹn trên thẻ là bằng chứng đã diễn ra một lượt khám.
4. [HL7 FHIR R4 — Encounter, Boundaries and Relationships](https://www.hl7.org/fhir/R4/encounter.html): Tra ranh giới giữa Encounter và Appointment; dùng để kiểm tra việc tách đối tượng được nhắc tới trong học liệu.

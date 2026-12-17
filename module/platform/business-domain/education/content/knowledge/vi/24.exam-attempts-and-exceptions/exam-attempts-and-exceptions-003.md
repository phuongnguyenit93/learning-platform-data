# Vắng thi có lý do và vắng thi không lý do

> **Trọng tâm bài học:** Phân loại vắng thi dựa trên sự kiện đã xác minh, hồ sơ và quyết định học vụ có hiệu lực, không chỉ dựa vào dấu vắng trên danh sách. **Nguyên tắc cốt lõi:** Tách kết luận vắng khỏi điểm, quyền thi bù và tín chỉ; mọi hệ quả phải theo đúng cơ sở đào tạo, chương trình của khóa và phiên bản chính sách.

## Mục tiêu học tập

- Phân biệt sự kiện vắng, hồ sơ xét lý do và quyết định có hiệu lực cho đúng lần thi.
- Kiểm chứng nghĩa vụ dự thi, hạn nộp, hạn bổ sung và thẩm quyền theo chính sách của cơ sở.
- Thiết kế bộ kết luận nhất quán về điểm, quyền thi bù và lịch sử điều chỉnh, kể cả khi xử lý lặp hoặc đồng thời.
- Tính điểm được phép tính, đồng thời chặn việc coi điểm chưa có là 0 hoặc coi chờ thi bù là đã đạt tiên quyết.
- Xử lý trùng lịch, công nhận tín chỉ và yêu cầu sửa kết luận mà không nhầm với học lại hoặc phúc khảo.

## 1. Vấn đề nghiệp vụ cần giải quyết

Cùng một dấu vắng trên danh sách phòng thi có thể dẫn đến những kết quả rất khác nhau: được bố trí thi bù, bị ghi điểm theo quy định, chờ xét hồ sơ, hoặc được xác nhận rằng người học vốn không có nghĩa vụ dự thi. Nếu hệ thống lập tức biến mọi dấu vắng thành điểm 0, hồ sơ học tập và điều kiện đăng ký học phần tiếp theo có thể bị sai.

Bài học này tập trung vào phân tích nghiệp vụ giáo dục trong module **BUSINESS_DOMAIN_EDUCATION**: xác định đúng đối tượng vắng thi, thẩm quyền kết luận, tác động đến lần thi, điểm và quyền học tập. Không nhắc lại kỹ thuật BA cơ bản và không coi một quy chế cụ thể là quy tắc chung cho mọi trường.

Sau bài này, người học cần phân biệt được:

- Sự kiện không có mặt với quyết định công nhận lý do vắng thi.
- Vắng có lý do với được phép thi bù, được miễn thi và được công nhận tín chỉ.
- Một bản ghi lần thi với một lần bị tính vào hạn mức quyền thi.
- Hồ sơ đang chờ xử lý với quyết định vắng không lý do đã có hiệu lực.
- Sửa dữ liệu điểm do kết luận vắng thi sai với phúc khảo một bài thi đã làm.

## 2. Khóa đúng các đối tượng trước khi kết luận

### 2.1. Không gộp học phần, lớp học phần và lần thi

| Đối tượng | Ví dụ | Ý nghĩa trong bài toán |
|---|---|---|
| Học phần | CSDL210, Cơ sở dữ liệu, 3 tín chỉ | Đơn vị kiến thức trong chương trình; không phải một buổi thi |
| Chương trình áp dụng cho khóa | CT-CNTT-K2025-v2 | Xác định yêu cầu tích lũy và quan hệ tiên quyết của người học |
| Kỳ học | HK1-2026-2027 | Bối cảnh mở lớp, đăng ký và tổ chức đánh giá |
| Lớp học phần | CSDL210-261-02 | Lớp triển khai học phần trong kỳ học cụ thể |
| Lần đăng ký | DK-LINH-CSDL210-01 | Quan hệ học của một sinh viên với lớp học phần; chứa kết quả quá trình của lần học đó |
| Lần thi | LT-LINH-CHINH-01 | Một cơ hội dự thi cá nhân, gắn với lần đăng ký và một đợt/buổi thi |
| Buổi thi | BT-CSDL210-1012 | Sự kiện có lịch, địa điểm, danh sách dự thi và biên bản |
| Hồ sơ xét vắng | VX-LINH-01 | Yêu cầu, minh chứng và quyết định liên quan đến lần thi bị vắng |

Một buổi thi có nhiều lần thi của nhiều người học. Một lần đăng ký có thể liên quan đến nhiều lần thi theo quy chế. Người học học lại học phần sẽ có **lần đăng ký khác**, không ghi đè lần đăng ký cũ.

Nếu được thi bù cho lần thi chính, lần thi chính vẫn lưu dấu vắng và quyết định xử lý. Lần thi bù có mã riêng, liên kết với lần thi chính và hồ sơ cho phép thi bù. Không tạo lần đăng ký học phần mới chỉ vì sinh viên được thi bù.

### 2.2. Khi nào mới có một trường hợp vắng thi?

Trước khi phân loại lý do, cần xác nhận đồng thời:

1. Buổi thi thực sự diễn ra, không bị hủy hoặc chuyển lịch hợp lệ.
2. Người học có nghĩa vụ và đủ điều kiện dự thi tại buổi đó theo danh sách có hiệu lực.
3. Người học không được ghi nhận tham dự theo bằng chứng được cơ sở đào tạo chấp nhận.
4. Không có quyết định khác làm mất nghĩa vụ dự thi, chẳng hạn miễn đánh giá hoặc công nhận tín chỉ có hiệu lực trước buổi thi.

Danh sách chưa đồng bộ không chứng minh người học vắng. Mất dữ liệu điểm danh cũng không chứng minh người học không đến thi.

Ví dụ, sinh viên bị xác định không đủ điều kiện dự thi vì thiếu điều kiện học tập phải được xử lý theo nghiệp vụ **điều kiện dự thi**. Không lấy việc họ không xuất hiện trong phòng thi để thay thế quyết định đó bằng “vắng không lý do”. Tương tự, bỏ thi giữa chừng, bị đình chỉ thi hoặc không xác minh được danh tính có thể cần quy trình riêng, không mặc nhiên gộp vào vắng thi.

## 3. Quy chế phải có phạm vi và phiên bản

Không tồn tại một công thức chung rằng “có giấy xác nhận thì luôn được thi bù” hoặc “vắng thi luôn bị 0”. Mỗi quy tắc cần gắn với:

- Cơ sở đào tạo và đơn vị/cơ sở áp dụng.
- Bậc học, loại hình đào tạo, nhóm người học.
- Khóa và chương trình đào tạo đang áp dụng.
- Loại đánh giá: thi kết thúc học phần, đánh giá giữa kỳ, thực hành, bảo vệ hoặc loại khác.
- Thời gian hiệu lực, phiên bản quy chế và điều khoản chuyển tiếp.
- Cơ quan có thẩm quyền giải thích, xét duyệt và giải quyết kiến nghị.

### Bộ quy tắc giả định xuyên suốt bài

Tất cả mã, tên trường và quy định dưới đây là **dữ liệu học tập hư cấu**, không phải hướng dẫn áp dụng cho một trường thực tế.

| Nội dung | Quy tắc của tình huống |
|---|---|
| Cơ sở đào tạo | Trường Đại học Minh Hải, cơ sở CS1 |
| Phạm vi | Đại học chính quy, khóa 2025, CT-CNTT-K2025-v2, HK1-2026-2027 |
| Chính sách | HV-CS1-2026.1, áp dụng cho thi kết thúc học phần trong kỳ nêu trên |
| Điều kiện vào luồng xét vắng | Có nghĩa vụ dự thi và đủ điều kiện dự thi tại buổi thi có hiệu lực |
| Hạn nộp yêu cầu | 17:00 ngày thứ ba theo lịch, tính ngày sau ngày thi là ngày thứ nhất; dùng múi giờ Asia/Ho_Chi_Minh |
| Bổ sung hồ sơ | Nếu được yêu cầu bổ sung cho hồ sơ nộp đúng hạn, có 48 giờ kể từ thời điểm gửi yêu cầu bổ sung |
| Thẩm quyền | Phòng Đào tạo quyết định; cán bộ coi thi chỉ ghi nhận sự kiện, giảng viên cung cấp dữ liệu học tập |
| Lý do được xét | Bất khả kháng hoặc tình trạng sức khỏe có ảnh hưởng trực tiếp đến việc dự thi, với minh chứng được xác minh theo chính sách |
| Hồ sơ quá hạn | Chuyển xét ngoại lệ thời hạn; không tự duyệt và không tự lùi thời điểm nộp |
| Vắng có lý do được duyệt | Lần thi bị vắng không có điểm số, không tiêu hao quyền thi; được xét bố trí thi bù theo quyết định |
| Vắng không lý do đã kết luận | Ghi điểm thi kết thúc học phần bằng 0, tiêu hao một quyền thi theo chính sách này |
| Điều kiện kết luận không lý do | Đã xác minh sự kiện vắng và hết hạn mà không có yêu cầu hợp lệ đang mở, hoặc đã có quyết định từ chối có hiệu lực |
| Điểm học phần | 40% điểm quá trình + 60% điểm thi; đạt nếu tổng từ 5,0 và điểm thi từ 3,0 |
| Trong khi chờ giải quyết | Chưa chốt điểm học phần; không dùng một kết luận vắng không lý do tạm suy đoán |

Một chứng từ y tế không tự động tạo quyền thi bù. Cần xét thời gian ảnh hưởng, quan hệ với buổi thi, tính hợp lệ và đúng thẩm quyền. Trường hợp được duyệt lý do nhưng chưa có lịch thi bù vẫn là **chưa hoàn thành đánh giá**, không phải đã đạt học phần.

Nếu sau đó có HV-CS1-2027.1, không được tự động xét lại toàn bộ hồ sơ cũ theo bản mới. Cần biết quy định chuyển tiếp có cho áp dụng hay không. Hồ sơ phải lưu chính sách đã dùng cho quyết định ban đầu và chính sách/căn cứ của quyết định sửa đổi, nếu có.

## 4. Tách sự kiện, hồ sơ và kết luận

Một trường trạng thái duy nhất như `ABSENT` không đủ biểu diễn nghiệp vụ. Nên phân biệt ít nhất các trục sau:

| Trục thông tin | Giá trị nghiệp vụ minh họa | Câu hỏi được trả lời |
|---|---|---|
| Nghĩa vụ dự thi | Có / Không / Chưa xác minh | Người học có phải tham dự buổi thi này không? |
| Điều kiện dự thi | Đủ / Không đủ / Chưa xác minh | Có được phép dự thi không? |
| Sự kiện tham dự | Có mặt / Vắng / Chưa xác minh | Điều gì thực sự xảy ra? |
| Hồ sơ lý do | Chưa nộp / Đã nộp / Đang xét / Chờ bổ sung / Đã rút / Đã quyết định | Yêu cầu đang ở đâu? |
| Phân loại vắng | Chờ kết luận / Có lý do / Không lý do / Không áp dụng | Quyết định học vụ là gì? |
| Quyền thi bù | Chưa xác định / Được duyệt / Đã bố trí / Đã sử dụng / Hết hiệu lực | Người học có thể làm gì tiếp? |
| Kết quả đánh giá | Chưa có điểm / Có điểm / Đang chờ điều chỉnh | Có thể tính và công bố kết quả chưa? |

**Chưa nộp hồ sơ không đồng nghĩa ngay với không có lý do.** Trước hạn nộp, người học vẫn còn quyền gửi yêu cầu. Sau khi đã nộp đúng hạn, việc trường xử lý chậm không được tự biến thành lỗi quá hạn của người học.

**“Chờ bổ sung” cũng không phải “đã duyệt”.** Dữ liệu điểm cần giữ chưa hoàn tất đến khi có kết luận có hiệu lực. Nếu đơn vị có cơ chế ghi kết quả tạm thời, phải nêu rõ đó là tạm thời và chặn việc dùng nó như kết quả cuối.

### Luồng nghiệp vụ rút gọn

```mermaid
flowchart TD
    A["Danh sách và biên bản buổi thi"] --> B{"Buổi thi có hiệu lực, có nghĩa vụ và đủ điều kiện dự thi?"}
    B -- Không --> C["Điều chỉnh dữ liệu hoặc xử lý nghiệp vụ khác"]
    B -- Có --> D{"Sự kiện vắng đã được xác minh?"}
    D -- Chưa --> E["Đối soát, chưa kết luận"]
    D -- Rồi --> F{"Có hồ sơ hoặc ngoại lệ đang chờ xử lý?"}
    F -- Có --> G["Xét lý do, thời hạn và minh chứng"]
    G --> H{"Quyết định có hiệu lực"}
    H -- Chấp thuận --> I["Vắng có lý do, xác định quyền thi bù"]
    H -- Từ chối --> J["Vắng không lý do theo chính sách"]
    F -- Không --> K{"Đã hết hạn nộp?"}
    K -- Chưa --> L["Chờ trong thời hạn"]
    K -- Rồi --> J
```

Sơ đồ không thay thế các nhánh kiến nghị hoặc sửa sai. Quyết định mới phải có lịch sử thay thế quyết định cũ, không xóa dấu vắng và hồ sơ ban đầu.

## 5. Hồ sơ xét lý do và điểm kiểm soát

### 5.1. Tiếp nhận đúng một sự kiện vắng

Mỗi yêu cầu phải định danh được người học, lần đăng ký, lần thi bị vắng và buổi thi. Không chỉ ghi “xin hoãn thi môn Cơ sở dữ liệu”, vì cùng người học có thể từng học lại môn đó hoặc có nhiều loại đánh giá.

Thông tin tiếp nhận tối thiểu:

- Mã hồ sơ, người nộp và thời điểm hệ thống tiếp nhận.
- Lần thi bị vắng, thời điểm thi và phiên bản danh sách dự thi.
- Nhóm lý do, thời gian chịu ảnh hưởng và mô tả cần thiết.
- Tham chiếu minh chứng, nguồn tiếp nhận và trạng thái xác minh.
- Hạn nộp, cách tính hạn, chính sách áp dụng và các lần được yêu cầu bổ sung.
- Đề nghị của người học, tách biệt với quyết định của nhà trường.

Hệ thống có thể cảnh báo yêu cầu trùng, nhưng không nên làm mất nội dung bổ sung. Nếu người học gửi lại cùng hồ sơ, cần cập nhật hoặc liên kết bản bổ sung thay vì tạo hai quyết định có hiệu lực cho cùng một lần thi.

### 5.2. Kiểm tra thời hạn độc lập với kiểm tra lý do

Có hai câu hỏi khác nhau:

1. Lý do và minh chứng có đáp ứng điều kiện được công nhận không?
2. Việc nộp hồ sơ có đúng thời hạn hoặc được chấp thuận ngoại lệ thời hạn không?

Một lý do thuyết phục chưa đủ để bỏ qua hạn nộp. Ngược lại, hồ sơ nộp đúng hạn chưa chứng minh lý do hợp lệ.

Ví dụ, buổi thi ngày **10/12/2026** có hạn nộp theo chính sách giả định là **17:00 ngày 13/12/2026**:

- Gửi lúc 16:55 ngày 13/12: đúng hạn.
- Gửi lúc 17:04 ngày 13/12: quá hạn, chuyển luồng xét ngoại lệ thời hạn.
- Hồ sơ đúng hạn được yêu cầu bổ sung lúc 09:00 ngày 14/12: hạn bổ sung là 09:00 ngày 16/12.
- Tại 15/12, hồ sơ đang trong thời hạn bổ sung: không được kết luận không lý do chỉ vì chứng từ chưa đầy đủ.

Cần lưu thời điểm tiếp nhận được cơ sở đào tạo công nhận, không chỉ thời gian thiết bị cá nhân. Nếu cổng nộp lỗi, đối chiếu sự cố và kênh dự phòng theo chính sách. Không tự sửa giờ nhận thành sớm hơn để hợp thức hóa hồ sơ.

### 5.3. Xét duyệt và phát hành quyết định

Quyết định cần thể hiện rõ:

- Sự kiện nào đã được xác minh.
- Chấp thuận hay từ chối lý do, với căn cứ và người có thẩm quyền.
- Chấp thuận hay từ chối ngoại lệ thời hạn nếu có.
- Kết luận có hiệu lực lúc nào, cho lần thi nào.
- Có được thi bù không, trong đợt nào hoặc theo cơ chế bố trí nào.
- Có tiêu hao quyền thi không; có phát sinh nghĩa vụ tài chính nào theo chính sách riêng không.
- Cách nhận quyết định, thời hạn và kênh kiến nghị nếu được quy định.

Không để cán bộ điểm danh vô tình quyết định cả lý do và quyền thi. Cũng không cho phép một người sửa trực tiếp điểm thi về 0 mà thiếu quyết định học vụ tương ứng.

Nếu hết hạn mà chưa có hồ sơ, cơ sở có thể kết luận theo luồng không lý do của chính sách giả định. Trước khi chốt vẫn phải kiểm tra các kênh tiếp nhận được công nhận để tránh bỏ sót hồ sơ giấy hoặc hồ sơ được nhập chậm.

## 6. Hệ quả khác nhau của hai loại vắng

| Khía cạnh | Vắng có lý do được duyệt trong tình huống | Vắng không lý do đã kết luận trong tình huống |
|---|---|---|
| Dấu vắng ở lần thi gốc | Giữ nguyên | Giữ nguyên |
| Điểm thi gốc | Không có điểm số | 0 theo HV-CS1-2026.1 |
| Quyền thi đã tiêu hao | Không | Có, một quyền |
| Kết quả học phần | Chờ đánh giá thay thế, chưa kết luận đạt | Tính theo công thức và điều kiện đạt của chính sách |
| Thi bù | Phải có quyền được duyệt và được bố trí | Không tự phát sinh quyền thi bù |
| Học lại | Không tự tạo lần đăng ký mới | Xét theo kết quả và quyền học/thi còn lại, không tự đăng ký |
| Tín chỉ tích lũy | Chưa được ghi nhận chỉ vì lý do đã duyệt | Không được ghi nhận nếu chưa đạt |
| Lịch sử | Lưu hồ sơ, quyết định và liên kết lần thi bù | Lưu căn cứ kết luận và điểm được ghi |

Các hệ quả này chỉ đúng với **bộ quy tắc giả định**. Ở một cơ sở khác, vắng không lý do có thể có mã kết quả hoặc cách tính quyền thi khác. Không mã hóa “vắng = 0” thành quy tắc cố định cho toàn nền tảng.

### Ví dụ tính điểm

Cùng lần đăng ký CSDL210, điểm quá trình là 7,5:

- Vắng không lý do đã chốt: điểm thi 0; tổng là `7,5 × 40% + 0 × 60% = 3,0`. Không đạt cả ngưỡng tổng 5,0 lẫn ngưỡng điểm thi 3,0.
- Vắng có lý do đang chờ thi bù: chưa có điểm thi; **không tính thiếu điểm thành 0**, không kết luận tổng 3,0.
- Thi bù hợp lệ đạt 6,5: tổng là `7,5 × 40% + 6,5 × 60% = 6,9`; đạt cả hai điều kiện trong chính sách giả định.

Việc lấy điểm quá trình 7,5 sang lần thi bù chỉ đúng vì lần thi bù thuộc chính lần đăng ký này và chính sách cho giữ kết quả quá trình. Nếu người học phải học lại, phải xét quy tắc của lần đăng ký mới, không mặc nhiên sao chép điểm cũ.

### Một bản ghi không nhất thiết là một quyền thi đã dùng

Lần thi chính bị vắng có lý do vẫn tồn tại để truy vết, nhưng theo tình huống không tiêu hao quyền thi. Lần thi bù được tổ chức là bản ghi khác. Vì vậy, đếm số dòng lần thi để suy ra số quyền đã dùng sẽ sai.

Nên lưu riêng kết luận vắng, kết quả đánh giá và hệ quả sử dụng quyền thi, kèm chính sách giải thích chúng. Nếu người học tiếp tục vắng ở buổi thi bù, phải xác định sự kiện và xử lý hồ sơ mới theo quy định áp dụng; quyết định của lần vắng trước không tự miễn trách nhiệm cho lần vắng sau.

## 7. Liên hệ với chương trình của khóa và các nghiệp vụ kế tiếp

### 7.1. Điều kiện tiên quyết và công nhận tín chỉ

Trong CT-CNTT-K2025-v2, giả định học phần CSDL310 yêu cầu **đã đạt CSDL210** trước khi được đăng ký.

- Đang chờ xét lý do hoặc chờ thi bù không đồng nghĩa đã đạt CSDL210.
- Hệ thống không được dùng điểm 0 tạm suy đoán để ghi nhận một lần trượt chính thức.
- Nếu chưa có kết quả đạt trước hạn kiểm tra tiên quyết, phải xử lý theo quy định đăng ký có điều kiện của trường, nếu có; không tự cho qua.
- Nếu đã có quyết định công nhận tín chỉ tương đương CSDL210, phải kiểm tra phạm vi và ngày hiệu lực của quyết định, thay vì yêu cầu người học thi bù không cần thiết.

Công nhận lý do vắng chỉ xử lý ngoại lệ đánh giá. **Công nhận tín chỉ** là nghiệp vụ khác và cần quyết định riêng.

### 7.2. Trùng lịch khi bố trí thi bù

Một quyết định cho thi bù chưa đảm bảo buổi thi bù được xếp hợp lệ. Trước khi phát hành lịch, cần kiểm tra người học, giám thị, phòng và các xung đột thuộc quy định cơ sở.

Nếu lịch thi bù do trường bố trí trùng một buổi thi bắt buộc khác, cần giải quyết xung đột và thông báo lịch được duyệt. Không khuyến khích sinh viên bỏ một buổi rồi tự suy rằng buổi đó chắc chắn được công nhận có lý do.

Lưu phiên bản lịch đã thông báo, thời điểm thông báo và xác nhận thay đổi. Khi lịch đổi mà danh sách phòng thi cũ vẫn được dùng, cần sửa dữ liệu sự kiện trước khi xét lỗi của người học.

### 7.3. Suất thi không phải suất đăng ký lớp học phần

Thi bù cho một lần đăng ký hiện hữu không phải một yêu cầu giành suất cuối hoặc tham gia danh sách chờ của lớp học phần học kỳ sau.

- Sức chứa phòng thi bù là ràng buộc tổ chức thi.
- Chỉ tiêu lớp học phần là ràng buộc đăng ký học.
- Nếu sau kết luận học vụ người học phải học lại, họ tham gia một lần đăng ký mới và chịu kiểm tra tiên quyết, trùng lịch, suất còn lại và danh sách chờ theo chính sách đăng ký tương ứng.

Không tự đưa người được thi bù vào lớp học lại, cũng không cấp vượt chỉ tiêu lớp học lại vì một hồ sơ vắng thi đã được duyệt.

### 7.4. Học phí, học lại và phúc khảo

Một kết luận vắng thi có thể ảnh hưởng đến phí thi hoặc học phí học lại, nhưng bài học này **không giả định tự động thu hay miễn khoản phí nào**. Cần tra đúng chính sách tài chính và quyền phê duyệt tương ứng; không suy “có lý do” nghĩa là miễn mọi phí.

Phân biệt ba yêu cầu:

1. **Kiến nghị kết luận vắng:** Người học cho rằng lý do bị từ chối sai hoặc trường đã bỏ sót hồ sơ.
2. **Đề nghị sửa dữ liệu:** Người học thực tế có dự thi nhưng bị ghi vắng, hoặc hệ thống ghi sai điểm theo quyết định.
3. **Phúc khảo bài thi:** Có bài thi đã làm và yêu cầu xem lại kết quả chấm theo quy định.

Một sinh viên không dự thi không có bài thi để phúc khảo cho buổi đó. Khi đổi kết luận vắng không lý do thành có lý do, phải điều chỉnh điểm đã phát sinh từ kết luận cũ, không tạo “điểm phúc khảo” giả.

## 8. Dữ liệu cần giữ và những điều không được đánh đổi

### 8.1. Hồ sơ truy vết tối thiểu

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Định danh học tập | Người học, khóa, chương trình áp dụng, học phần, lớp học phần, kỳ học, lần đăng ký |
| Định danh đánh giá | Lần thi, buổi thi, loại thi, liên kết lần thi gốc/thi bù |
| Bằng chứng sự kiện | Danh sách dự thi có phiên bản, biên bản điểm danh, nguồn xác nhận, người nhập |
| Hồ sơ lý do | Thời điểm nhận, loại lý do, tham chiếu minh chứng, bổ sung, kết quả xác minh |
| Chính sách | Mã/phiên bản, phạm vi áp dụng, hạn tính được, căn cứ ngoại lệ |
| Quyết định | Người có thẩm quyền, kết luận, hiệu lực, quyền thi bù và hệ quả điểm/quyền thi |
| Điều chỉnh | Quyết định bị thay thế, lý do sửa, người sửa, thời điểm, các kết quả đã được tính lại |
| Thông báo | Nội dung phù hợp với người nhận, kênh, thời điểm gửi và trạng thái giao nhận |

Không lưu toàn bộ bệnh án nếu chỉ cần chứng từ xác nhận thời gian không thể dự thi. Minh chứng nhạy cảm phải có quyền truy cập hạn chế. Danh sách phòng thi bù chỉ cần thể hiện người được dự thi và thông tin tổ chức, không công khai chẩn đoán hoặc lý do cá nhân.

### 8.2. Các bất biến nghiệp vụ

- Mỗi kết luận phải trỏ đến đúng một lần thi bị vắng; không áp dụng mơ hồ cho cả học phần.
- Tại một thời điểm, một lần thi chỉ có một kết luận vắng hiện hành; quyết định cũ vẫn được truy vết.
- Có hồ sơ hợp lệ đang mở thì không đồng thời chốt không lý do bằng tác vụ hết hạn.
- Thi bù phải có quyết định còn hiệu lực và nghĩa vụ đánh giá chưa được hoàn thành hoặc miễn bằng một quyết định khác.
- Không tự cộng thêm một lần tiêu hao quyền thi chỉ vì nhận lại cùng sự kiện hoặc xử lý lại quyết định.
- Nếu sửa kết luận, phải đồng bộ lại điểm, quyền thi, điều kiện tiên quyết và các danh sách bị ảnh hưởng; chỉ sửa nhãn hiển thị là chưa đủ.
- Thông báo thành công không thay thế quyết định hợp lệ; quyết định hợp lệ cũng không chứng minh người học đã nhận được lịch thi mới.

Ví dụ có hai cán bộ xử lý cùng hồ sơ: một người đang duyệt có lý do trong khi tác vụ hết hạn chuẩn bị ghi không lý do. Khi chốt, phải kiểm tra hồ sơ và quyết định hiện hành để chỉ một kết quả có hiệu lực. Không phát hành hai thông báo trái ngược rồi yêu cầu sinh viên tự biết thông báo nào đúng.

## 9. Những tình huống dễ phân loại sai

| Tình huống | Cách phân tích phù hợp |
|---|---|
| Sinh viên không có dấu điểm danh, dữ liệu máy quét bị lỗi | Chưa xác minh, đối soát biên bản và bằng chứng được công nhận |
| Vắng đã xác minh, chưa tới hạn nộp | Chờ thời hạn, không ghi ngay điểm 0 cuối cùng |
| Hồ sơ đúng hạn đang chờ trường xét | Giữ chờ kết luận, không phạt vì thời gian xử lý của trường |
| Có giấy xác nhận nhưng thời gian không liên quan buổi thi | Đánh giá tính liên quan; không duyệt chỉ vì có tài liệu |
| Hồ sơ quá hạn có lý do thuyết phục | Xét riêng ngoại lệ thời hạn và lý do, đúng thẩm quyền |
| Buổi thi bị hủy do sự cố cơ sở vật chất | Sự kiện tổ chức thi bị hủy, không phải toàn bộ sinh viên vắng có lý do |
| Sinh viên đã được công nhận tín chỉ trước buổi thi | Kiểm tra và sửa nghĩa vụ dự thi nếu danh sách chưa cập nhật |
| Quyết định có lý do bị nhập nhầm thành không lý do | Ban hành/sử dụng căn cứ sửa đúng thẩm quyền, điều chỉnh hệ quả; giữ lịch sử |
| Bị từ chối lý do, đang kiến nghị | Xác định quyết định cũ còn hiệu lực hay bị tạm dừng theo chính sách; không tự hiểu kiến nghị là đã được chấp thuận |
| Giấy phép thi bù đã hết hiệu lực | Không tự mở lại; xét gia hạn hoặc ngoại lệ theo chính sách áp dụng |

## Sản phẩm mẫu: hồ sơ vắng thi của Linh từ tiếp nhận đến hoàn tất

### Đầu vào và diễn tiến

Linh học CSDL210 tại CS1, lớp CSDL210-261-02, HK1-2026-2027, lần đăng ký DK-LINH-CSDL210-01; chương trình CT-CNTT-K2025-v2 và chính sách HV-CS1-2026.1 áp dụng. Điểm quá trình là 7,5. Lần thi LT-LINH-CHINH-01 thuộc buổi BT-CSDL210-1012 ngày 10/12/2026; nghĩa vụ dự thi, điều kiện dự thi và sự kiện vắng đều đã được xác minh.

Hồ sơ VX-LINH-01 được nhận ngày 12/12, trước hạn 17:00 ngày 13/12. Minh chứng hợp lệ, ảnh hưởng trực tiếp buổi thi; Phòng Đào tạo duyệt có lý do và quyền được bố trí thi bù sáng 15/12. Để hoàn tất riêng ví dụ này, bổ sung dữ kiện giả định: quyết định QD-LINH-15 cho bố trí một lần thi bù trước 31/12/2026, giữ điểm quá trình thuộc lần đăng ký trên. Lịch dự kiến 22/12 trùng một buổi thi bắt buộc khác, nên chưa phát hành. Lịch sửa ngày 23/12 được xác minh không xung đột, duyệt và thông báo; Linh dự thi hợp lệ, đạt 6,5, kết quả có hiệu lực ngày 24/12.

### Đầu ra hoàn chỉnh: bản kết luận và tiêu chí nghiệm thu

| Thành phần hồ sơ | Giá trị đầu ra sau khi hoàn tất |
|---|---|
| Khóa học tập | CS1 / CT-CNTT-K2025-v2 / HK1-2026-2027 / CSDL210-261-02 / DK-LINH-CSDL210-01 |
| Căn cứ | HV-CS1-2026.1; VX-LINH-01; QD-LINH-15 của Phòng Đào tạo, có hiệu lực sáng 15/12 |
| Lần thi gốc LT-LINH-CHINH-01 | Vắng đã xác minh; kết luận có lý do; không có điểm số; không tiêu hao quyền thi từ lần vắng này |
| Quyền thi bù | Đã được duyệt và đã sử dụng đúng phạm vi QD-LINH-15; không tạo lần đăng ký học mới |
| Lần thi bù LT-LINH-BU-01 | Thuộc DK-LINH-CSDL210-01; liên kết LT-LINH-CHINH-01 và QD-LINH-15; thi ngày 23/12; điểm 6,5 có hiệu lực ngày 24/12 |
| Lịch | Lưu dự kiến 22/12 không được phát hành và lý do trùng; bản lịch 23/12 đã duyệt, có dấu vết thông báo |
| Kết quả học phần | 7,5 × 40% + 6,5 × 60% = 6,9; điểm thi 6,5 ≥ 3,0, tổng 6,9 ≥ 5,0: đạt theo chính sách giả định |
| Kết quả phụ thuộc | Chỉ sau hiệu lực kết quả mới cập nhật tích lũy; kiểm tra lại điều kiện đã đạt CSDL210 cho CSDL310 theo đúng chương trình, không tự cấp suất lớp |
| Bảo mật và lịch sử | Minh chứng ở hồ sơ hạn chế quyền xem; danh sách thi bù không chứa lý do sức khỏe; giữ dấu vắng và lịch sử quyết định |

Các tiêu chí nghiệm thu cho hồ sơ này:

| Mã | Given – Điều kiện | When – Sự kiện | Then – Kết quả bắt buộc |
|---|---|---|---|
| AC1 | Hồ sơ đúng hạn đang chờ xét ngày 14/12 | Tác vụ kiểm tra quá hạn chạy | Không chốt không lý do và không ghi điểm 0, vì yêu cầu hợp lệ còn mở |
| AC2 | QD-LINH-15 có hiệu lực | Cập nhật kết luận cho lần thi gốc | Giữ dấu vắng, không có điểm số, không tiêu hao quyền từ lần vắng; ghi quyền bố trí thi bù |
| AC3 | Quyền thi bù có hiệu lực nhưng lịch 22/12 bị trùng | Cán bộ đề nghị phát hành lịch | Chặn phát hành lịch xung đột; giữ nguyên quyết định có lý do, chuyển bố trí lại |
| AC4 | Lần thi bù hợp lệ đạt 6,5, kết quả có hiệu lực ngày 24/12 | Chốt kết quả học phần | Tổng 6,9 và đạt; liên kết đúng lần đăng ký, không ghi đè điểm 6,5 vào lần thi gốc |
| AC5 | Kết quả 6,5 đã được xử lý | Nhận lại cùng thông báo kết quả | Không tạo thêm lần thi, lần đăng ký hoặc hệ quả tiêu hao quyền trùng lặp |

### Vì sao thiết kế như vậy?

1. **Giữ riêng sự kiện và kết luận:** vắng vẫn là sự thật của ngày 10/12, dù lý do được duyệt. Giữ mã lần thi gốc giúp giải thích vì sao bản ghi không có điểm số mà không mất dấu vết.
2. **Quyền thi bù độc lập với lịch thi:** QD-LINH-15 xác lập quyền, còn lịch 23/12 là kết quả tổ chức. Nhánh trùng lịch 22/12 không hủy quyền học vụ hoặc tự biến thành lỗi mới của Linh.
3. **Điểm chỉ thuộc đúng lần đăng ký và có hiệu lực:** giữ điểm quá trình 7,5 theo phạm vi quyết định, dùng điểm 6,5 của lần thi bù để hoàn tất đánh giá. Trước ngày 24/12 không xác nhận đạt tiên quyết chỉ vì đã duyệt lý do.
4. **Giới hạn tác động dây chuyền:** đạt CSDL210 chỉ đáp ứng điều kiện liên quan, không đồng nghĩa được đăng ký CSDL310. Vẫn cần kiểm tra lịch, chỉ tiêu, tranh suất cuối và danh sách chờ theo chính sách đăng ký; trường hợp phải học lại cần lần đăng ký khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Ghi điểm 0 ngay khi thấy dấu vắng | Gộp sự kiện điểm danh với quyết định; Linh có thể bị tính trượt và chặn tiên quyết sai | “Vắng → 0” → xác minh nghĩa vụ, sự kiện, thời hạn và kết luận hiệu lực trước khi suy ra điểm |
| Hồ sơ nộp đúng hạn nhưng trường xử lý chậm bị chuyển quá hạn | Dùng ngày duyệt thay ngày nhận; người học mất quyền vì lỗi xử lý của trường | So hạn bằng ngày duyệt → lưu thời điểm tiếp nhận được công nhận và hạn bổ sung riêng; giữ hồ sơ An đang mở |
| Có chứng từ là tự cho thi bù, kể cả nộp muộn | Bỏ qua tính liên quan, xác minh và thẩm quyền; Huy được cấp quyền khi ngoại lệ chưa được duyệt | “Có giấy → duyệt” → kiểm tra lý do và ngoại lệ thời hạn độc lập, chỉ bố trí khi có quyết định hiệu lực |
| Xóa lần thi gốc hoặc tạo lần đăng ký mới cho thi bù | Nhầm lần thi với lần học; mất lịch sử hoặc phát sinh học phí học lại không có căn cứ | Xóa LT-LINH-CHINH-01 → giữ bản ghi gốc, tạo mã lần thi bù liên kết cùng DK-LINH-CSDL210-01 |
| Coi chờ thi bù là đã đạt, hoặc tính điểm thiếu thành 0 | Không phân biệt chưa hoàn tất và không đạt; sai tín chỉ, tiên quyết và cảnh báo học vụ | Một trạng thái “đã xử lý” → giữ riêng kết luận vắng, trạng thái điểm và hiệu lực kết quả; chỉ tính khi đủ dữ liệu |
| Chỉ đổi nhãn không lý do thành có lý do | Bỏ qua hệ quả đã sinh; điểm 0, quyền thi bị trừ và danh sách đăng ký vẫn sai | Sửa nhãn → lưu quyết định thay thế, điều chỉnh điểm/quyền đã ghi theo căn cứ cũ và đánh giá lại dữ liệu phụ thuộc |
| Dùng phúc khảo để xử lý một lần không có bài thi | Nhầm tranh chấp quyết định với chấm lại bài; sinh “điểm phúc khảo” không có bài làm | Mở phúc khảo cho lần vắng → phân luồng kiến nghị kết luận hoặc sửa dữ liệu; phúc khảo chỉ xử lý bài đã làm theo quy chế |

## Bài thực hành

### Dữ kiện chung

CSDL210 có buổi thi chính BT-CSDL210-1012 ngày 10/12/2026. Áp dụng đúng HV-CS1-2026.1 và CT-CNTT-K2025-v2 đã mô tả. Mỗi người học dưới đây có một lần đăng ký riêng; không cộng dồn hồ sơ hay quyền thi giữa các người học.

Thời điểm quan sát là **12:00 ngày 15/12/2026**. Điểm quá trình của Linh và Minh đều là 7,5. Năm bài dưới đây độc lập, tăng dần từ kết luận cơ bản đến thiết kế xử lý tổng hợp. Không sử dụng diễn biến thi bù sau 15/12 trong Sản phẩm mẫu để kết luận sớm tại thời điểm quan sát.

1. **Bài 1 — Minh, kết luận đã có hiệu lực:** Đủ điều kiện, vắng đã xác minh. Không có yêu cầu trên bất kỳ kênh tiếp nhận được công nhận nào. Ngày 14/12 đã có kết luận không lý do có hiệu lực. **Đầu ra riêng:** tính điểm thi, tổng điểm, điều kiện đạt và hệ quả quyền thi; chỉ ra vì sao không tự cấp quyền thi bù.
2. **Bài 2 — An, thời hạn bổ sung:** Đủ điều kiện, vắng đã xác minh. Nộp lúc 16:55 ngày 13/12 nhưng thiếu minh chứng. Yêu cầu bổ sung được gửi lúc 09:00 ngày 14/12; chưa có quyết định và chưa hết hạn bổ sung. **Đầu ra riêng:** tính hạn bổ sung và quyết định tác vụ hết hạn có được chốt điểm 0 tại thời điểm quan sát không.
3. **Bài 3 — Huy, ngoại lệ thời hạn:** Đủ điều kiện, vắng đã xác minh. Cổng ghi nhận hồ sơ lúc 17:04 ngày 13/12. Huy nói cổng nộp lỗi nhưng chưa được xác minh và chưa có quyết định về ngoại lệ thời hạn. **Đầu ra riêng:** nêu hai nội dung cần quyết định độc lập, bằng chứng cần đối soát và trạng thái chưa được phép tự khẳng định.
4. **Bài 4 — Bình, điều chỉnh nghĩa vụ:** Có quyết định công nhận đủ tín chỉ tương đương CSDL210, được phê duyệt và có hiệu lực từ 09/12. Danh sách phòng thi ngày 10/12 chưa cập nhật nên ghi Bình vắng. **Đầu ra riêng:** lập danh sách dữ liệu cần sửa và căn cứ dùng kiểm tra tiên quyết, không tạo điểm thi giả.
5. **Bài 5 — Linh, xử lý tổng hợp:** Đủ điều kiện, vắng đã xác minh. Nộp hồ sơ ngày 12/12; minh chứng được xác minh có ảnh hưởng trực tiếp đến buổi thi. Phòng Đào tạo đã duyệt có lý do sáng 15/12 và cho bố trí thi bù. Lịch dự kiến ngày 22/12 trùng một buổi thi bắt buộc khác của Linh. **Đầu ra riêng:** lập chuỗi trạng thái từ quyết định đến lịch hợp lệ và kết quả; nêu điểm nào chưa được tính. Nếu sau đó được bố trí hợp lệ, thi bù đạt 6,5 và kết quả có hiệu lực, tính tổng và tác động đến tiên quyết.

### Yêu cầu

Với từng trường hợp, hãy xác định:

- Có thuộc luồng xét vắng thi hay cần sửa nghĩa vụ dự thi?
- Phân loại vắng và tình trạng điểm tại thời điểm quan sát.
- Quyền hoặc công việc tiếp theo đã được xác lập đến đâu?
- Có được dùng kết quả hiện tại để xác nhận đã đạt CSDL210 cho tiên quyết CSDL310 không?

Với Bài 5, thêm tiêu chí chống tạo trùng khi kết quả thi bù được gửi lại và kiểm soát thông tin nhạy cảm trên danh sách phòng thi.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1 — Minh

Thuộc luồng vắng thi; kết luận không lý do đã có hiệu lực. Điểm thi 0, tổng `7,5 × 40% + 0 × 60% = 3,0`, không đạt cả ngưỡng tổng 5,0 và ngưỡng điểm thi 3,0. Ghi một quyền thi tiêu hao theo HV-CS1-2026.1; không cấp thi bù vì không có quyết định tạo quyền đó. Việc thi tiếp hoặc học lại phải tra quy định liên quan; chưa thể xác nhận đạt CSDL210 cho CSDL310.

### Bài 2 — An

Thuộc luồng vắng thi, hồ sơ nộp đúng hạn và đang chờ bổ sung. Hạn bổ sung là **09:00 ngày 16/12/2026** vì tính 48 giờ từ 09:00 ngày 14/12, theo cùng múi giờ của chính sách. Tại trưa 15/12 chưa hết hạn nên không được chốt không lý do hoặc điểm 0. Chưa có quyền thi bù đã duyệt và chưa đạt tiên quyết; tiếp tục nhận bổ sung rồi xét nội dung.

### Bài 3 — Huy

Thuộc luồng vắng thi; giờ nhận 17:04 là quá hạn bốn phút so với hạn nêu trong chính sách, nhưng ngoại lệ và lý do đều chưa được quyết định. Cần xét riêng **ngoại lệ thời hạn** và **lý do vắng có minh chứng ảnh hưởng buổi thi**. Đối soát ghi nhận sự cố cổng, thời điểm tiếp nhận và kênh dự phòng được công nhận; không tự sửa giờ nhận. Chưa được khẳng định đã có lý do, đã được thi bù hoặc đã có điểm 0 cuối cùng khi hồ sơ ngoại lệ còn đang xét theo dữ kiện; cũng chưa có cơ sở xác nhận đạt tiên quyết.

### Bài 4 — Bình

Kiểm tra phạm vi công nhận tín chỉ theo CT-CNTT-K2025-v2 và hiệu lực từ 09/12. Nếu quyết định đúng người học, học phần tương đương và thay thế đủ nghĩa vụ đánh giá, đây là **sửa nghĩa vụ dự thi**, không phải duyệt vắng có lý do. Sửa danh sách có hiệu lực/quan hệ nghĩa vụ, đánh dấu kết luận vắng không áp dụng, điều chỉnh điểm hoặc quyền thi sai nếu đã phát sinh và giữ lịch sử vì sao danh sách cũ ghi vắng. Dùng quyết định công nhận và quan hệ tương đương để xét tiên quyết; không tạo điểm thi ảo hoặc yêu cầu thi bù chỉ để khớp danh sách cũ.

### Bài 5 — Linh

Chuỗi phù hợp là: vắng được xác minh → hồ sơ đúng hạn → quyết định có lý do và quyền bố trí thi bù → xử lý lịch dự kiến bị trùng → duyệt, thông báo lịch hợp lệ → dự thi bù → kết quả có hiệu lực. Tại 12:00 ngày 15/12, chưa có điểm thi nên chưa tính tổng, chưa xác nhận đạt tiên quyết và không tạo lần đăng ký mới. Sau khi thi bù hợp lệ đạt 6,5 và kết quả có hiệu lực, tổng là **6,9**, đạt cả hai ngưỡng; khi đó mới cập nhật tích lũy và kiểm tra lại điều kiện phụ thuộc. Giữ lần thi gốc không có điểm và tạo lần thi bù liên kết. Nhận lại cùng kết quả không tạo thêm bản ghi hoặc hệ quả quyền thi; danh sách thi chỉ cần thông tin dự thi, không công khai minh chứng sức khỏe.

### Bảng đối chiếu nhanh

| Người học | Kết luận tại thời điểm quan sát | Xử lý tiếp theo |
|---|---|---|
| Linh | Vắng có lý do; chưa có điểm thi, chưa chốt điểm học phần | Giải quyết trùng lịch rồi phát hành lịch thi bù hợp lệ; không tạo lần đăng ký mới |
| Minh | Vắng không lý do có hiệu lực; điểm thi 0; tổng 3,0 và không đạt | Ghi hệ quả quyền thi theo chính sách; xác định quyền thi tiếp/học lại bằng quy định liên quan, không tự cấp thi bù |
| An | Chờ bổ sung, chưa kết luận; hạn bổ sung là 09:00 ngày 16/12 | Chờ trong hạn và tiếp tục xét; không chốt 0 ngày 15/12 |
| Bình | Không xử lý như vắng có lý do; nghĩa vụ dự thi cần được điều chỉnh theo quyết định công nhận tín chỉ | Sửa danh sách/kết quả bị kéo theo, giữ dấu vết nguyên nhân |
| Huy | Hồ sơ quá hạn, ngoại lệ và lý do chưa được quyết định | Xác minh sự cố và xét ngoại lệ đúng thẩm quyền; không tự lùi giờ nhận hoặc tự duyệt |

Tại thời điểm quan sát, Linh, An và Huy chưa có cơ sở xác nhận đã đạt CSDL210 chỉ từ hồ sơ vắng. Minh không đạt. Bình cần dùng quyết định công nhận tín chỉ và quan hệ tương đương đúng chương trình để kiểm tra tiên quyết, không cần tạo điểm thi giả.

Không được tính điểm học phần của Linh bằng cách coi điểm thiếu là 0. Nếu Linh thi bù hợp lệ được 6,5 thì tổng là **6,9**, đạt theo bộ quy tắc giả định; chỉ khi kết quả có hiệu lực mới cập nhật tích lũy và đánh giá lại các điều kiện phụ thuộc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng một trạng thái `ABSENT` để đại diện cả sự kiện vắng, lý do và kết quả điểm?
2. Quyết định cho thi bù khác gì với lịch thi bù đã được phát hành?
3. Một lần thi gốc vắng có lý do và một lần thi bù có đồng nghĩa đã tiêu hao hai quyền thi không? Vì sao?
4. Điều gì phải kiểm tra nếu hai cán bộ cùng chốt hai kết luận trái ngược cho một lần thi?
5. Khi kết luận không lý do bị sửa thành có lý do, vì sao chỉ đổi nhãn hiển thị là chưa đủ?
6. Phúc khảo bài thi khác gì với kiến nghị kết luận vắng và đề nghị sửa dữ liệu điểm danh?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `ABSENT` chỉ phản ánh tham dự; hồ sơ có thể còn trong hạn, đang xét hoặc bị từ chối. Tách các trục giúp chưa có quyết định thì không sinh điểm hay quyền học vụ cuối cùng sai.
2. Quyết định xác lập quyền và phạm vi hiệu lực, còn lịch xác định thời gian, địa điểm sau kiểm tra xung đột và nguồn lực. Có quyền không chứng minh đã có lịch hợp lệ hoặc người học đã nhận thông báo.
3. Không. Số bản ghi phục vụ truy vết khác số quyền bị tính; trong HV-CS1-2026.1, lần vắng có lý do không tiêu hao quyền. Hệ quả của mỗi lần phải căn cứ chính sách và quyết định, không đếm số dòng.
4. Kiểm tra phiên bản hồ sơ và quyết định hiện hành tại lúc chốt, quyền của người quyết định và trạng thái các hồ sơ còn mở. Chỉ một kết luận được có hiệu lực cho cùng lần thi; lần xử lý bị xung đột phải đọc lại hoặc chuyển giải quyết, không phát hành hai kết quả cuối.
5. Kết luận cũ có thể đã sinh điểm 0, tiêu hao quyền, kết quả không đạt và chặn tiên quyết. Quyết định thay thế phải có căn cứ, lịch sử và điều chỉnh nhất quán các hệ quả đó; chưa được suy rằng sửa lý do nghĩa là đã đạt.
6. Phúc khảo xem lại việc chấm một bài đã làm; kiến nghị kết luận vắng tranh luận quyết định học vụ; sửa dữ liệu điểm danh khắc phục ghi nhận sự kiện sai. Chọn đúng luồng để không tạo một điểm phúc khảo cho bài thi không tồn tại.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Đối chiếu đúng người học, lần đăng ký, lần thi và phiên bản lịch; không chỉ khóa bằng mã học phần.
- [ ] Xác minh nghĩa vụ và điều kiện dự thi tại thời điểm buổi thi; tách trường hợp hủy lịch hoặc đã được công nhận tín chỉ.
- [ ] Có bằng chứng vắng được công nhận; thiếu dữ liệu máy quét chưa được coi là kết luận.
- [ ] Gắn quyết định với đúng CS1, khóa, CT-CNTT-K2025-v2 và HV-CS1-2026.1 trong tình huống; không tự áp bản mới.
- [ ] Đối soát các kênh tiếp nhận; tính đúng hạn nộp, hạn bổ sung và ngoại lệ theo thời điểm, múi giờ chính sách.
- [ ] Kiểm tra thẩm quyền, căn cứ và hiệu lực; chỉ một kết luận hiện hành cho một lần thi khi xử lý đồng thời.
- [ ] Kiểm tra điểm, quyền thi và quyền thi bù nhất quán; không biến điểm thiếu thành 0 hoặc đếm số lần thi thành quyền đã dùng.
- [ ] Lịch thi bù không xung đột, nằm trong phạm vi quyết định, được duyệt và có dấu vết thông báo.
- [ ] Khi sửa sai, giữ lịch sử quyết định và tính lại điểm, quyền thi, tiên quyết, tín chỉ, danh sách liên quan.
- [ ] Giới hạn quyền xem minh chứng nhạy cảm; danh sách phòng thi không chứa lý do cá nhân.
- [ ] Thử gửi lại cùng kết quả/quyết định để xác nhận không sinh lần thi hoặc hệ quả học vụ trùng.
- [ ] Phân luồng kiến nghị, sửa dữ liệu và phúc khảo đúng đối tượng; không tự tạo học lại, miễn phí hoặc cấp vượt suất lớp.

**Nguyên tắc cốt lõi:** dấu vắng là một sự kiện; có lý do hay không là một kết luận học vụ; điểm, quyền thi và tín chỉ là các hệ quả phải được suy ra bằng đúng chính sách. Giữ ba lớp này tách biệt giúp xử lý ngoại lệ mà không làm sai lịch sử học tập.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng để tra văn bản gốc và đối chiếu phạm vi đào tạo, không thay thế quy chế cơ sở hoặc xác nhận tình trạng hiệu lực tại lúc triển khai. Bộ mã và thời hạn HV-CS1-2026.1 trong bài là giả định, không phải nội dung được trích từ các văn bản này; khi áp dụng thực tế cần kiểm tra bản sửa đổi, quy định chuyển tiếp và quy chế trường có hiệu lực.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, ban hành Quy chế đào tạo trình độ đại học.** Tra phần đánh giá kết quả học tập, trường hợp vắng đánh giá và trách nhiệm cụ thể hóa quy chế tại cơ sở. Cổng chính thức để tìm theo số văn bản: [Bộ GDĐT](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo — Thông tư 23/2021/TT-BGDĐT, ban hành Quy chế tuyển sinh và đào tạo trình độ thạc sĩ.** Tra yêu cầu đánh giá, tổ chức đào tạo và quy chế cơ sở khi phân tích hồ sơ thuộc bậc thạc sĩ; không lấy quy tắc của bậc này gán cho tình huống đại học trong bài. Cổng tra cứu chính thức: [Bộ GDĐT](https://moet.gov.vn/).
3. **Bộ Lao động – Thương binh và Xã hội — Thông tư 04/2022/TT-BLĐTBXH, quy định việc tổ chức đào tạo trình độ trung cấp, trình độ cao đẳng theo niên chế hoặc theo phương thức tích lũy mô-đun hoặc tín chỉ.** Tra điều kiện dự thi, tổ chức thi kết thúc và thi lại để đối chiếu một phạm vi đào tạo khác; phải kiểm tra văn bản hiện hành trước khi thiết lập quy tắc vắng. Tìm theo số văn bản tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).

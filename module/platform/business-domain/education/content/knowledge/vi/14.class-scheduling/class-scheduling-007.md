# Phát hiện trùng lịch sinh viên giữa các lớp đã đăng ký

> **Trọng tâm bài học:** Xác định các buổi học mà sinh viên thực sự có nghĩa vụ tham gia và chỉ ra bằng chứng giao nhau giữa từng cặp buổi. **Nguyên tắc cốt lõi:** Chỉ kết luận trên lịch thực tế, trạng thái đăng ký và phiên bản chính sách của đúng cơ sở đào tạo; “chưa đủ dữ liệu” không đồng nghĩa với “không trùng lịch”.

## Mục tiêu học tập

Phát hiện trùng lịch sinh viên là xác định liệu một sinh viên có phải tham gia hai hoạt động học tập không thể thực hiện đồng thời hay không. Kết quả phải chỉ rõ **hai lần đăng ký, hai lớp học phần, hai buổi học thực tế, khoảng thời gian giao nhau và quy định dùng để kết luận**.

Sau bài này, người học có thể:

- Chọn đúng tập lớp đang tạo nghĩa vụ tham gia cho một sinh viên.
- Chuyển lịch tuần, tuần học và ngoại lệ thành các buổi có ngày giờ cụ thể.
- Phân biệt trùng giờ thật, thiếu thời gian di chuyển và dữ liệu chưa đủ để kết luận.
- Phân tích kiểm tra khi đăng ký mới, đổi lớp, duyệt danh sách chờ và thay đổi lịch sau đăng ký.
- Viết yêu cầu và tình huống kiểm chứng có bằng chứng, thay vì chỉ trả về “trùng lịch”.

### Phạm vi

Bài thuộc nghiệp vụ giáo dục và đào tạo trong phạm vi `BUSINESS_DOMAIN_EDUCATION`. Các bước tuyển sinh, nhập học và xây dựng chương trình cung cấp bối cảnh sinh viên, khóa và chương trình áp dụng. Trọng tâm ở đây là quan hệ giữa **đăng ký học phần và lịch học**; không phân tích lại phương pháp BA cơ bản, thuật toán tối ưu thời khóa biểu, xung đột phòng hay xung đột giảng viên.

> Các mã, mốc thời gian và chính sách trong ví dụ đều là dữ liệu học tập giả định. Chúng không đại diện cho quy chế chung của mọi trường hay quy định của một cơ quan quản lý.

## 2. Xác định đúng đối tượng cần so sánh

| Khái niệm | Ý nghĩa trong bài | Nhầm lẫn cần tránh |
| --- | --- | --- |
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ Cơ sở dữ liệu | Mã học phần không cho biết sinh viên học vào buổi nào |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có lịch, giảng viên, sĩ số và kỳ học | Hai lớp của cùng học phần có thể có lịch khác nhau |
| Kỳ học | Bối cảnh quản lý đợt tổ chức đào tạo | Hai kỳ khác mã vẫn có thể có ngày học giao nhau |
| Lần đăng ký | Quan hệ có định danh và trạng thái giữa một sinh viên và lớp học phần | Một sinh viên có thể từng hủy rồi đăng ký lại; không gộp các lần này thành một |
| Nhóm thực hành hoặc thảo luận | Thành phần lịch thuộc lớp hoặc được liên kết với lớp lý thuyết | Không bắt sinh viên chịu đồng thời lịch của mọi nhóm lựa chọn |
| Buổi học thực tế | Một hoạt động có ngày, giờ bắt đầu và kết thúc cụ thể sau khi áp dụng ngoại lệ | Dòng lịch “thứ Hai, tiết 1–3” chưa đủ để so sánh nếu thiếu tuần và ngoại lệ |
| Lần thi | Một lần sinh viên dự thi hoặc được bố trí dự thi cho học phần | Không lấy lịch thi làm lịch học, hoặc mặc định lần thi gắn một-một với lần đăng ký mới nhất |

Một lớp học phần có thể gồm lịch lý thuyết chung và lịch thực hành theo nhóm. Tập lịch của sinh viên là:

**Lịch lý thuyết phải tham gia + lịch của nhóm thực hành đã được phân cho sinh viên + các hoạt động bắt buộc khác thuộc phạm vi chính sách.**

Nếu lớp có ba nhóm thực hành để chọn một, chỉ đưa nhóm đã chọn vào lịch cam kết. Nếu chưa phân nhóm, cần biểu thị phần lịch chưa xác định, không tự chọn nhóm đầu tiên để cho kết quả “không trùng”.

Khi học lại, sinh viên tạo nghĩa vụ học theo lớp và lần đăng ký hiện hành. Việc đã có một lần học hoặc một lần thi trước đó không tự loại bỏ nghĩa vụ này. Ngược lại, kết quả công nhận tín chỉ đã được duyệt có thể làm sinh viên không cần đăng ký học phần nữa; đó là quyết định học vụ riêng, không phải cơ chế tự động bỏ qua xung đột giờ học.

## 3. Gắn phép kiểm tra với cơ sở đào tạo và phiên bản quy định

### 3.1. Bộ quy tắc minh họa

Giả sử Cơ sở Đào tạo Minh Hà, mã `MH`, dùng:

- Chương trình `CNTT-K2026-v1` cho sinh viên ngành CNTT, khóa 2026.
- Kỳ `HK2-2026-2027`.
- Chính sách xếp lịch `MH-XLICH-v3`, hiệu lực từ ngày 01/02/2027 cho phạm vi được trường công bố.
- Múi giờ lịch học `Asia/Ho_Chi_Minh`.
- Các buổi đồng bộ bắt buộc tham gia bị chặn khi giao nhau dù chỉ một phần.
- Khoảng học được biểu diễn theo dạng `[bắt đầu, kết thúc)`: gồm thời điểm bắt đầu, không gồm thời điểm kết thúc.
- Hai buổi tiếp giáp giờ không bị gán nhãn trùng giờ. Nếu chuyển giữa hai cơ sở cần tối thiểu 30 phút, thiếu khoảng này tạo cảnh báo di chuyển.
- Đăng ký chính thức mới tạo lịch cam kết. Đang chờ suất không tạo lịch cam kết.
- Thiếu lịch hoặc thiếu nhóm bắt buộc khiến kết quả là “chưa đủ dữ liệu”; theo chính sách minh họa này, chưa được xác nhận đăng ký cho đến khi xử lý xong.
- Ngoại lệ trùng giờ chỉ được xem xét khi chính sách có điều khoản cho phép và có phê duyệt đúng thẩm quyền. Phê duyệt không xóa sự thật rằng hai buổi giao nhau.

Các giá trị trên dùng để giải bài. Khi phân tích cho trường thật, cần thay bằng văn bản được cơ sở đào tạo xác nhận.

### 3.2. Hai loại phiên bản không được trộn

**Phiên bản chương trình** trả lời sinh viên phải học gì, học phần nào tương đương, điều kiện tiên quyết nào áp dụng cho khóa đó. **Phiên bản chính sách xếp lịch** trả lời hoạt động nào phải kiểm tra, thế nào là xung đột, mức chặn/cảnh báo và quyền xử lý ngoại lệ.

Ví dụ, `CNTT-K2026-v1` quy định sinh viên phải đạt học phần A trước học phần B. Một lần thi lại hoặc yêu cầu phúc khảo đang chờ xử lý chưa tự làm điều kiện tiên quyết của B trở thành đã đạt. Dù đủ tiên quyết, B vẫn phải qua kiểm tra lịch. Dù không trùng lịch, sinh viên vẫn có thể chưa đủ điều kiện đăng ký B.

Không mặc định bản chính sách mới nhất áp dụng cho mọi sinh viên và mọi quyết định cũ. Bản ghi đánh giá cần lưu cơ sở đào tạo, khóa/chương trình liên quan, mã chính sách, phiên bản và thời điểm kiểm tra. Khi có quy định chuyển tiếp, phải thể hiện phạm vi áp dụng và căn cứ chọn phiên bản.

Sinh viên học hai chương trình có thể có hai chương trình áp dụng, nhưng vẫn chỉ có một quỹ thời gian. Những nghĩa vụ học đã biết của cùng sinh viên phải được đưa vào phạm vi kiểm tra theo thỏa thuận giữa các đơn vị; không bỏ lớp của chương trình thứ hai chỉ vì khác khoa hoặc khác mã kỳ.

## 4. Chọn tập lần đăng ký có hiệu lực

Trước khi so giờ, phải trả lời: “Tại thời điểm ra quyết định, sinh viên thực sự đang cam kết tham gia những lớp nào?”

| Trạng thái nghiệp vụ minh họa | Đưa vào lịch cam kết? | Cách xử lý |
| --- | --- | --- |
| Đã xác nhận, còn hiệu lực | Có | Lấy các buổi thuộc thời gian đăng ký có hiệu lực |
| Yêu cầu rút đang chờ duyệt | Vẫn có, nếu chính sách chưa chấm dứt hiệu lực | Không loại lịch chỉ vì đã bấm gửi yêu cầu |
| Đã rút hoặc đã hủy có hiệu lực | Không cho những buổi sau khi chấm dứt nghĩa vụ | Giữ lịch sử để giải thích các kết quả kiểm tra trước đó |
| Danh sách chờ | Không | Kiểm tra dự kiến khi vào hàng chờ nếu cần; bắt buộc kiểm tra lại khi được cấp suất |
| Đang xử lý hoặc giữ chỗ tạm | Tùy chính sách giao dịch | Không gọi là đăng ký chính thức; làm rõ thời hạn và khả năng tạo nghĩa vụ |
| Bị từ chối hoặc yêu cầu hết hạn | Không | Không dùng làm lý do chặn một đăng ký khác |
| Đã hoàn tất học từ trước | Không tạo nghĩa vụ học mới | Không nhầm hồ sơ kết quả với lịch học sắp tới |

Tên trạng thái trong từng hệ thống có thể khác. Yêu cầu nghiệp vụ phải mô tả **hiệu lực nghĩa vụ**, không chỉ ghi tên một cột trạng thái.

Các nguyên tắc quan trọng:

1. Dùng định danh sinh viên thống nhất trong phạm vi dữ liệu được phép truy cập. Hai mã hồ sơ của cùng người có thể làm bỏ sót lịch nếu chưa được đối soát.
2. Không lọc đơn thuần theo mã kỳ. Lớp kéo dài, học bù, học phần ngắn hạn hoặc kỳ phụ có thể giao ngày với kỳ chính.
3. Khi đánh giá đăng ký mới, so các buổi còn liên quan đến quyết định. Khi kiểm toán quyết định quá khứ, dùng trạng thái và lịch có hiệu lực ở thời điểm đó.
4. Không so một lần đăng ký với chính nó. Nếu dữ liệu chứa hai lần đăng ký chính thức cho cùng lớp, phải chỉ ra bất thường đăng ký trùng, không chỉ sinh hàng loạt cảnh báo lịch giống nhau.
5. Một buổi chung được dùng cho nhiều bản ghi thành phần phải có định danh hoặc quan hệ buổi chung để tránh đếm lặp. Không tự gộp chỉ vì hai dòng có giờ và phòng giống nhau.

## 5. Biến lịch công bố thành các buổi phải tham gia

### 5.1. Dữ liệu tối thiểu

| Nhóm dữ liệu | Thông tin cần có |
| --- | --- |
| Đăng ký | Mã lần đăng ký, sinh viên, lớp học phần, trạng thái, thời gian hiệu lực |
| Cấu trúc lớp | Thành phần lý thuyết/thực hành, nhóm đã chọn, liên kết giữa các thành phần |
| Lịch gốc | Khoảng ngày áp dụng, thứ, tuần học hoặc tập ngày, giờ bắt đầu/kết thúc |
| Quy ước thời gian | Múi giờ; nếu dùng tiết, bảng quy đổi tiết của cơ sở và phiên bản |
| Ngoại lệ | Buổi nghỉ, buổi hủy, đổi ngày/giờ, học bù; buổi gốc được thay thế |
| Tính chất tham gia | Đồng bộ hay không đồng bộ, bắt buộc hay tùy chọn, trực tiếp hay trực tuyến |
| Quản lý thay đổi | Phiên bản lịch, trạng thái đã công bố, thời điểm có hiệu lực |

Một dòng “tiết 1–3” có thể được diễn giải khác nhau giữa hai cơ sở. Chỉ đổi sang giờ khi biết bảng tiết nào áp dụng. Nếu ba tiết có khoảng nghỉ mà sinh viên vẫn phải hiện diện xuyên suốt, mô hình nghĩa vụ có thể là một khoảng liên tục. Nếu chính sách cho phép tách, phải chỉ rõ từng khoảng thực sự phải tham gia; không tự suy từ số tiết.

### 5.2. Trình tự chuẩn hóa

1. Xác định đúng lịch đã được công bố hoặc bản dự kiến đang cần đánh giá.
2. Sinh các ngày theo lịch tuần và tập tuần áp dụng.
3. Loại những buổi đã hủy.
4. Với buổi dời, kết thúc hiệu lực của buổi cũ và thêm buổi thay thế có liên kết nguồn.
5. Thêm buổi học bù và hoạt động bắt buộc phát sinh.
6. Chọn thành phần và nhóm sinh viên phải tham gia.
7. Chuyển giờ sang một biểu diễn thời gian thống nhất, giữ lại múi giờ để hiển thị.
8. Giữ định danh buổi và phiên bản lịch làm bằng chứng.

Không đồng thời giữ buổi cũ và buổi dời như hai nghĩa vụ nếu quyết định đã thay thế buổi cũ. Nếu bản cập nhật là thêm buổi, không được tự hiểu là thay thế.

```mermaid
flowchart TD
    A["Chọn cơ sở, chương trình và chính sách có hiệu lực"] --> B["Lấy các lần đăng ký tạo nghĩa vụ hiện tại"]
    B --> C["Sinh buổi thực tế sau hủy, dời và học bù"]
    C --> D["Chọn đúng thành phần và nhóm sinh viên"]
    D --> E{"Dữ liệu buổi đã đầy đủ?"}
    E -->|Chưa| F["Ghi phần thiếu và giữ các buổi đủ dữ liệu"]
    E -->|Đủ| G["So từng cặp thời điểm của nghĩa vụ khác nhau"]
    F --> G
    G --> H["Tách xung đột giờ, di chuyển và ngoại lệ"]
    H --> I["Lập kết quả gồm bằng chứng và độ đầy đủ"]
    I --> J{"Phiên bản và tập đăng ký còn hiện hành?"}
    J -->|Không| B
    J -->|Có| K["Chốt quyết định theo chính sách và lưu căn cứ"]
```

Nhánh thiếu dữ liệu vẫn so các cặp đã xác định được, nhưng mang dấu thiếu đến kết quả cuối. Nút chốt không có nghĩa luôn được đăng ký: theo `MH-XLICH-v3`, xung đột chưa được xử lý hoặc lịch bắt buộc còn thiếu đều không cho xác nhận.

### 5.3. Những tình huống dễ tạo kết luận sai

- Hai lớp cùng thứ và cùng tiết nhưng học ở hai tập tuần không giao nhau: không trùng.
- Hai lịch tuần không giao nhau nhưng có một buổi học bù trùng: vẫn có xung đột ở buổi bù.
- Một lớp trực tuyến trực tiếp vào giờ cố định và một lớp tại phòng học: vẫn có thể trùng giờ; “trực tuyến” không có nghĩa là rảnh lịch.
- Học liệu tự học không đồng bộ, không yêu cầu hiện diện trong khoảng cố định: không tạo xung đột hiện diện theo bộ quy tắc minh họa.
- Hạn nộp bài có thể gây áp lực học tập nhưng không tự trở thành một buổi học phải hiện diện.
- Lịch thi phải được kiểm tra bằng nghĩa vụ dự thi và phạm vi chính sách thi. Không lấy tất cả lần thi cũ của học phần đưa vào lịch học.
- Nếu có hoạt động qua nửa đêm, phải lưu cả ngày kết thúc. Chỉ so chuỗi “23:00” với “01:00” sẽ sai.
- Nếu kiểm tra học trực tuyến có nhiều múi giờ, phải so thời điểm thống nhất trước khi hiển thị theo giờ địa phương.

## 6. Quy tắc xác định giao nhau

Với hai buổi A và B có thời điểm bắt đầu, kết thúc hợp lệ:

```text
Trùng giờ khi:
    A.start < B.end
và B.start < A.end

Khoảng giao:
    [max(A.start, B.start), min(A.end, B.end))

Thời lượng giao:
    min(A.end, B.end) - max(A.start, B.start)
    chỉ có ý nghĩa là xung đột khi giá trị lớn hơn 0.
```

Phải kiểm tra `start < end` trước khi áp dụng. Thiếu giờ, khoảng âm hoặc không xác định ngày là lỗi dữ liệu, không phải kết quả “không trùng”.

### 6.1. Bảng quyết định theo chính sách minh họa

| Trường hợp | Kết quả |
| --- | --- |
| Hai nghĩa vụ đồng bộ bắt buộc có khoảng giao lớn hơn 0 | Xung đột giờ, chặn xác nhận nếu chưa có ngoại lệ hợp lệ |
| Hai khoảng chỉ tiếp giáp | Không trùng giờ; kiểm tra di chuyển nếu có yêu cầu |
| Có ngày giờ giống nhau nhưng không có ngày thực tế chung | Không trùng |
| Một hoạt động thực sự không đồng bộ | Không trùng hiện diện với hoạt động đó |
| Một lớp còn thiếu lịch bắt buộc hoặc thiếu nhóm đã phân | Chưa đủ dữ liệu để kết luận toàn bộ lịch |
| Có phê duyệt ngoại lệ đúng phạm vi | Vẫn ghi nhận xung đột, ghi riêng quyết định cho phép và căn cứ |

Ví dụ cùng ngày:

- A học 08:00–09:30, B học 09:00–10:00: giao 09:00–09:30, trùng 30 phút.
- A học 08:00–09:30, C học 09:30–11:00: không trùng giờ.
- A học 08:00–11:00, D học 09:00–10:00: D nằm trong A, vẫn trùng một giờ.
- A và E cùng 08:00–09:30 nhưng ở hai ngày khác nhau: không trùng.

Cần so **thời điểm đủ ngày giờ**, không chỉ giờ trong ngày. Công thức trên kiểm tra cả giao một phần, bao chứa và trùng hoàn toàn.

### 6.2. Tách xung đột giờ và di chuyển

Giả sử hai buổi cùng ngày:

- A tại cơ sở Bắc, kết thúc 09:30.
- C tại cơ sở Nam, bắt đầu 09:45.
- Chính sách yêu cầu tối thiểu 30 phút chuyển giữa hai cơ sở.

Hai buổi không giao nhau, nhưng khoảng chuyển chỉ có 15 phút. Kết quả đúng là **cảnh báo thiếu 15 phút di chuyển**, không ghi “trùng 15 phút”.

Bảng thời gian di chuyển phải có cơ sở, chiều di chuyển nếu cần, thời gian hiệu lực và phiên bản. Không tự bịa khoảng đệm cho mọi cặp lớp. Nếu dữ liệu cơ sở hoặc quy tắc chuyển địa điểm chưa đủ, ghi phần kiểm tra di chuyển chưa xác định thay vì sửa giờ học để tạo một xung đột giả.

## Sản phẩm mẫu: rà soát lịch và xét cấp suất

### 7.1. Dữ kiện

Sinh viên `SV-026` theo `CNTT-K2026-v1`, đang ở `HK2-2026-2027`. Áp dụng `MH-XLICH-v3` đã mô tả ở mục 3. Tất cả giờ dưới đây là giờ `Asia/Ho_Chi_Minh`.

| Lần đăng ký | Học phần / lớp | Trạng thái | Nghĩa vụ đã chuẩn hóa |
| --- | --- | --- | --- |
| DK-A | Cơ sở dữ liệu / CSDL-01 | Đã xác nhận | Thứ Hai 08:00–09:30, các ngày 08/03, 15/03 và 22/03/2027 |
| DK-B | Mạng máy tính / MMT-02 | Đã xác nhận | Lịch gốc thứ Hai 09:30–11:00, cùng ba ngày trên |
| DK-C | Lập trình nâng cao / LTNC-03 | Danh sách chờ | Thứ Hai 09:00–10:30, cùng ba ngày trên |
| DK-D | Kỹ năng số / KNS-01 | Đã xác nhận | Học liệu không đồng bộ, không có buổi hiện diện cố định |

Thay đổi đã công bố của `MMT-02`, phiên bản lịch `MMT-v2`:

- Buổi ngày 15/03/2027 từ 09:30–11:00 được dời thành 09:00–10:30 cùng ngày.
- Hai ngày 08/03 và 22/03 giữ nguyên.
- Buổi cũ ngày 15/03 bị thay thế, không được tính thêm lần nữa.

Giả sử không có yêu cầu di chuyển giữa các lớp trong ca này. Để tập trung vào lịch, các điều kiện tiên quyết, học phí và giới hạn tín chỉ liên quan đã được kiểm tra bằng chương trình/chính sách áp dụng; kết luận này không dùng thay cho kiểm tra lịch.

### 7.2. Kết quả với các lớp đã đăng ký

Tập lịch cam kết gồm DK-A, DK-B và DK-D. DK-C chưa được cấp suất nên không dùng để chặn lịch cam kết hiện tại.

| Ngày | CSDL-01 | MMT-02 sau ngoại lệ | Kết luận |
| --- | --- | --- | --- |
| 08/03/2027 | 08:00–09:30 | 09:30–11:00 | Không trùng giờ |
| 15/03/2027 | 08:00–09:30 | 09:00–10:30 | Trùng 09:00–09:30, tổng 30 phút |
| 22/03/2027 | 08:00–09:30 | 09:30–11:00 | Không trùng giờ |

DK-D không tạo khoảng hiện diện để so trong bộ quy tắc này. Nó vẫn là đăng ký có thật, không bị xóa khỏi danh sách học phần.

Kết quả phải nói rõ xung đột phát sinh vì `MMT-v2`, ở đúng một buổi. Không kết luận rằng hai lớp trùng mọi tuần, cũng không tự hủy DK-A hoặc DK-B.

### 7.3. Khi DK-C được đề nghị cấp suất

Tại thời điểm xét lên chính thức, cần so lịch DK-C với tập cam kết mới nhất:

- Với DK-A: giao 09:00–09:30 ở cả ba ngày.
- Với DK-B: giao 09:30–10:30 vào 08/03 và 22/03; giao 09:00–10:30 vào 15/03.
- Với DK-D: không có giao hiện diện theo dữ kiện đã cho.

Như vậy, một suất vừa trống không đủ để xác nhận DK-C. Điều kiện chỗ học và điều kiện lịch là hai điều kiện riêng. Hệ thống phải giữ trạng thái hàng chờ hoặc xử lý theo quy định được công bố, không tự cấp suất rồi để sinh viên tự giải quyết xung đột.

Kết quả kiểm tra khi vào hàng chờ trước đó chỉ có giá trị tham khảo tại thời điểm ấy. Lịch, các đăng ký khác và chính sách áp dụng có thể đã thay đổi.

### 7.4. Phiếu quyết định hoàn chỉnh và tiêu chí chấp nhận

Đầu ra dưới đây dùng đúng dữ kiện ở mục 7.1–7.3. Bổ sung tên phiên bản để truy vết cho ca giả định: lịch CSDL là `CSDL-v1`, LTNC là `LTNC-v1`, học liệu KNS là `KNS-v1`. Phạm vi rà soát là ba ngày 08/03, 15/03 và 22/03/2027, ngay sau khi `MMT-v2` được công bố; không có ngoại lệ được duyệt.

| Trường của phiếu | Kết quả hoàn chỉnh |
| --- | --- |
| Sinh viên / chương trình / kỳ | `SV-026` / `CNTT-K2026-v1` / `HK2-2026-2027` |
| Cơ sở / quy tắc / múi giờ | `MH` / `MH-XLICH-v3` / `Asia/Ho_Chi_Minh` |
| Nguồn hiện hành | `CSDL-v1`, `MMT-v2`, `KNS-v1`; thêm `LTNC-v1` khi xét DK-C |
| Rà soát lịch cam kết | DK-A, DK-B, DK-D; đủ dữ liệu trong phạm vi; có một cặp buổi trùng ngày 15/03/2027, DK-A/CSDL và DK-B/MMT, 09:00–09:30, 30 phút |
| Xử lý lịch cam kết | Giữ nguyên hai đăng ký có hiệu lực; ghi việc cần giải quyết cho đơn vị đào tạo. Kết quả rà soát không tự hủy lớp hoặc tự miễn tham gia |
| Đánh giá cấp suất DK-C | Đủ dữ liệu; có sáu cặp buổi mới xung đột: C–A ở cả ba ngày, mỗi ngày 09:00–09:30; C–B ở 08/03 và 22/03 là 09:30–10:30, ở 15/03 là 09:00–10:30 |
| Quyết định cấp suất | Không xác nhận DK-C theo v3; giữ yêu cầu ở trạng thái chờ xử lý theo quy trình của MH, không tự bỏ qua người chờ hoặc tự cấp suất. Xung đột A–B có sẵn được ghi riêng, không quy thành xung đột do DK-C tạo ra |
| Giới hạn và kiểm tra lại | Không suy quyết định học phí, tiên quyết hoặc lần thi từ phiếu này. Nếu lịch, đăng ký hoặc căn cứ chính sách thay đổi trước khi chốt thì đánh giá lại trên tập hiện hành |

Các tiêu chí chấp nhận đầu-cuối:

1. **Given** DK-A và DK-B đã xác nhận, **When** rà soát sau công bố `MMT-v2`, **Then** chỉ ghi một xung đột A–B ngày 15/03 và không dùng thêm buổi MMT cũ 09:30–11:00 của ngày đó.
2. **Given** DK-C vẫn đang chờ, **When** hiển thị lịch cam kết, **Then** DK-C không tạo nghĩa vụ hiện tại; khi đề nghị cấp suất phải chạy phép kiểm tra dự kiến riêng với cả ba ngày.
3. **Given** còn một suất và các điều kiện ngoài lịch đã đạt, **When** xét DK-C với sáu cặp giao nói trên, **Then** không xác nhận, trả bằng chứng ngày/giờ và giữ xung đột hiện tại A–B trong kết quả rà soát riêng.
4. **Given** lần thử trước dùng `MMT-v1`, **When** `MMT-v2` đã có hiệu lực trước quyết định, **Then** không dùng kết luận cũ để xác nhận; phải kiểm tra lại và lưu phiên bản thực sự được dùng.

Ba lựa chọn thiết kế đáng chú ý:

- **Ghi theo cặp buổi thay vì theo mã học phần:** phân biệt một ngày dời lịch với toàn kỳ, giúp đơn vị đào tạo biết chính xác buổi cần xử lý.
- **Tách lịch cam kết và lịch dự kiến:** hàng chờ không chặn lịch hiện tại, nhưng cũng không được hưởng bảo đảm từ kết quả kiểm tra cũ khi được cấp suất.
- **Tách bằng chứng, độ đầy đủ và quyết định:** có suất, không trùng giờ, đủ tiên quyết là các điều kiện khác nhau; một giá trị đúng/sai không đủ giải thích hoặc kiểm toán quyết định.

Nhánh biên ở tiêu chí 4 cho thấy vì sao cần kiểm tra lại phiên bản ngay trước chốt. Nếu việc đổi lịch tạo thêm xung đột sau khi đã đăng ký, chuyển sang quy trình giải quyết thay đổi lịch; không âm thầm hồi tố một lần đăng ký hợp lệ thành yêu cầu chưa từng được xác nhận.

## 8. Kiểm tra tại các điểm ra quyết định

### 8.1. Hiển thị lịch và thử đăng ký

Khi sinh viên xem lớp hoặc chọn vào giỏ:

- Có thể trả kết quả dự kiến để giúp chọn lớp.
- Phải ghi thời điểm và phiên bản lịch đã kiểm tra.
- Không gọi kết quả dự kiến là bảo đảm được đăng ký hoặc bảo đảm có suất.

Trước xác nhận chính thức, kiểm tra lại với trạng thái hiện hành. Hai thao tác chọn lớp từ hai cửa sổ cùng lúc không được cùng thông qua bằng cách đều đọc lịch cũ.

### 8.2. Đổi lớp

Ví dụ sinh viên chuyển từ `MMT-02` sang `MMT-05`. Nếu cơ sở hỗ trợ đổi lớp nguyên khối, tập lịch để kiểm tra sau đổi là:

```text
Tập sau đổi =
    các đăng ký đang có hiệu lực
    bỏ đúng lần đăng ký MMT-02 sẽ kết thúc
    thêm lần đăng ký MMT-05 dự kiến
```

Không so lớp mới với lớp cũ rồi chặn một giao dịch mà khi hoàn tất lớp cũ sẽ không còn nghĩa vụ. Nhưng cũng không bỏ tất cả lớp cùng học phần hoặc bỏ một lần đăng ký khác ngoài yêu cầu đổi.

Việc bỏ lớp cũ và nhận lớp mới chỉ được coi là cùng một quyết định nếu nghiệp vụ thật sự bảo đảm toàn bộ thành công hoặc toàn bộ không thay đổi. Nếu hệ thống chỉ hỗ trợ rút trước rồi đăng ký mới, cần nói rõ nguy cơ mất chỗ; không mô tả như đổi lớp an toàn.

### 8.3. Tranh suất cuối và xác nhận đồng thời

Hai loại tranh chấp cần tách:

- Hai sinh viên tranh suất cuối của cùng lớp: kiểm tra sĩ số và phân bổ suất.
- Một sinh viên đăng ký đồng thời hai lớp trùng lịch: kiểm tra tính nhất quán tập lịch của sinh viên.

Một cơ chế chống vượt sĩ số chưa chắc đã ngăn được đăng ký hai lớp trùng giờ. Yêu cầu nghiệp vụ phải bảo đảm rằng ngay lúc chốt kết quả, **suất, đăng ký hiện hành và phiên bản lịch** vẫn phù hợp. Nếu dữ liệu đã đổi, phải kiểm tra lại hoặc trả kết quả cần thử lại, không dùng bản kiểm tra đã hết hiệu lực.

Không cần quy định chi tiết kỹ thuật khóa dữ liệu trong tài liệu nghiệp vụ này; điều cần kiểm chứng là không thể kết thúc với hai đăng ký trái chính sách chỉ vì xử lý đồng thời.

### 8.4. Đổi lịch sau khi đã đăng ký

Khi đơn vị đào tạo sửa giờ hoặc thêm buổi:

1. Tạo bản lịch dự kiến, xác định buổi bị thay thế hoặc thêm mới.
2. Lấy danh sách sinh viên có nghĩa vụ với các buổi bị ảnh hưởng.
3. Đánh giá mỗi người với các lớp còn lại, kể cả lớp ở kỳ khác có ngày giao nhau.
4. Tách xung đột đã tồn tại, xung đột mới phát sinh và xung đột được giải quyết.
5. Trình phương án xử lý cho đơn vị có thẩm quyền theo chính sách.
6. Nếu được công bố, lưu phiên bản, cập nhật kết quả và thông tin cho người bị ảnh hưởng theo quy trình của trường.

Kết quả kiểm tra là đầu vào để quyết định công bố, không tự tạo quyền hủy đăng ký của sinh viên. Nếu quy trình cho phép công bố trước khi giải quyết hết xung đột, phải có người phụ trách và trạng thái xử lý rõ ràng, không làm biến mất cảnh báo.

## 9. Hình dạng kết quả nghiệp vụ

Không nên chỉ có một giá trị `hasConflict = true/false`. Một kết quả có thể đồng thời chứa xung đột đã xác định và một phần lịch còn thiếu.

### 9.1. Thông tin toàn lần kiểm tra

- Sinh viên và mục đích: xem lịch, xác nhận mới, đổi lớp, cấp suất hay đánh giá thay đổi lịch.
- Thời điểm kiểm tra, phạm vi ngày và phạm vi nghĩa vụ được bao phủ.
- Các lần đăng ký, thành phần và nhóm được đưa vào.
- Phiên bản lịch, cơ sở đào tạo, mã và phiên bản chính sách.
- Trạng thái độ đầy đủ: đủ dữ liệu hay còn thiếu.
- Quyết định: đạt, không đạt hoặc chưa thể quyết định theo chính sách.
- Danh sách xung đột, cảnh báo và lỗi dữ liệu tách biệt.

### 9.2. Thông tin từng cặp xung đột

Ví dụ rút gọn từ ca minh họa:

```text
Sinh viên: SV-026
Mục đích: rà soát sau thay đổi lịch
Cơ sở đào tạo: MH
Chính sách: MH-XLICH-v3

Bên A: DK-A / CSDL-01 / buổi CSDL-20270315
Bên B: DK-B / MMT-02  / buổi MMT-20270315
Ngày: 15/03/2027
Giờ A: 08:00–09:30
Giờ B: 09:00–10:30
Khoảng giao: 09:00–09:30, 30 phút
Múi giờ: Asia/Ho_Chi_Minh
Loại: trùng giờ hiện diện bắt buộc
Nguồn thay đổi: lịch MMT-v2, thay thế buổi cũ
Xử lý: cần đơn vị đào tạo giải quyết; chưa có phê duyệt ngoại lệ
```

Một cặp lớp có thể trùng ở nhiều buổi. Có thể nhóm để hiển thị “3 buổi trùng”, nhưng phải cho xem danh sách ngày và khoảng giao làm bằng chứng. Không cộng tất cả thời lượng của một sinh viên thành chỉ số duy nhất nếu chưa loại trùng: ba lớp cùng một khoảng sẽ tạo nhiều cặp giao, và tổng theo cặp không phải tổng thời gian sinh viên bị vướng.

Chỉ hiển thị dữ liệu cần thiết. Sinh viên cần thấy lịch của mình, không cần thấy hồ sơ cá nhân của người khác. Danh sách xử lý cấp đơn vị chỉ dành cho vai trò có quyền trong phạm vi được giao.

## 10. Ngoại lệ và giới hạn kết luận

### 10.1. Phê duyệt ngoại lệ

Nếu chính sách của trường cho phép, một ngoại lệ nên chỉ rõ:

- Sinh viên, lần đăng ký và các buổi nằm trong phạm vi phê duyệt.
- Căn cứ điều khoản, người có thẩm quyền và thời gian hiệu lực.
- Nghĩa vụ thay thế nếu có.
- Điều kiện khiến phải đánh giá lại khi lịch đổi.

Phê duyệt “cho phép học đồng thời hai học phần” chưa chắc là phê duyệt “cho phép trùng buổi học”. Không tự mở rộng phạm vi. Nếu lịch đổi làm phát sinh ngày trùng mới ngoài phạm vi duyệt, cần xử lý lại.

Nếu một quyết định hợp lệ thay nghĩa vụ hiện diện bằng một hoạt động khác, phải cập nhật nghĩa vụ theo quyết định đó rồi đánh giá. Không sửa giờ học chung của lớp để che xung đột riêng của một sinh viên.

### 10.2. Những điều kết quả không chứng minh

“Không trùng lịch” chỉ nói rằng các nghĩa vụ đã biết trong phạm vi kiểm tra không vi phạm quy tắc thời gian được áp dụng. Nó không chứng minh rằng:

- Sinh viên đủ tiên quyết hoặc đã được công nhận tín chỉ.
- Sinh viên được phép học lại, học cải thiện hay vượt tín chỉ.
- Đăng ký đã thanh toán hoặc không bị hạn chế học vụ.
- Có suất cuối hoặc có quyền ưu tiên hơn người trong danh sách chờ.
- Lịch thi của từng lần thi đã hợp lệ.
- Kết quả phúc khảo đã được duyệt và có hiệu lực.

Các kiểm tra này có thể là điều kiện chung của xác nhận đăng ký, nhưng cần giữ kết quả và căn cứ riêng. Khi công nhận tín chỉ hoặc phúc khảo thay đổi điều kiện đăng ký, đánh giá lại những điều kiện bị ảnh hưởng theo chương trình áp dụng cho khóa; không tự suy rằng xung đột giờ đã được miễn.

## 11. Tình huống kiểm chứng cốt lõi

Các kỳ vọng dưới đây dựa trên `MH-XLICH-v3`, không phải quy tắc mặc định cho mọi trường.

| Mã | Dữ kiện | Kết quả mong đợi |
| --- | --- | --- |
| XL-01 | Hai buổi bắt buộc cùng ngày, 08:00–09:30 và 09:00–10:00 | Ghi cặp buổi, giao 09:00–09:30, chặn xác nhận nếu không có ngoại lệ |
| XL-02 | Hai buổi cùng ngày, 08:00–09:30 và 09:30–11:00, không cần di chuyển | Không trùng giờ |
| XL-03 | Cùng thứ và giờ nhưng các ngày thực tế không giao nhau | Không trùng |
| XL-04 | Lịch gốc không trùng, một buổi học bù giao với lớp khác | Báo đúng buổi học bù |
| XL-05 | Buổi cũ được dời sang giờ khác | Chỉ dùng buổi thay thế trong lịch hiện hành; vẫn truy được lịch sử |
| XL-06 | Lớp có ba nhóm, sinh viên chỉ thuộc nhóm 2 | Chỉ so nhóm 2 cùng các thành phần bắt buộc chung |
| XL-07 | Chưa phân nhóm thực hành bắt buộc | Không xác nhận toàn lịch là an toàn; báo dữ liệu còn thiếu |
| XL-08 | Một lớp đang ở danh sách chờ | Không đưa vào lịch cam kết; đánh giá lại khi cấp suất |
| XL-09 | Sinh viên xin rút nhưng chưa được duyệt, nghĩa vụ còn hiệu lực | Vẫn so lịch của lớp xin rút |
| XL-10 | Hai kỳ khác mã nhưng có buổi cùng ngày và giờ giao nhau | Phát hiện xung đột, không bỏ qua do khác kỳ |
| XL-11 | Hai cơ sở khác nhau, có 15 phút chuyển trong khi cần 30 phút | Không gọi là trùng giờ; cảnh báo thiếu 15 phút di chuyển |
| XL-12 | Một buổi trực tuyến trực tiếp trùng một buổi học tại lớp | Vẫn phát hiện xung đột hiện diện |
| XL-13 | Một học phần hoàn toàn tự học không đồng bộ | Không tạo xung đột hiện diện từ học liệu đó |
| XL-14 | Đổi lớp nguyên khối, lớp cũ bị thay thế đúng trong giao dịch | Kiểm tra tập sau đổi; không chặn chỉ vì lớp cũ giao với lớp mới |
| XL-15 | Hai yêu cầu đăng ký cùng sinh viên chạy đồng thời, hai lớp trùng giờ | Không để cả hai được xác nhận trái chính sách |
| XL-16 | Phiên bản lịch đổi giữa lúc kiểm tra và chốt đăng ký | Kiểm tra lại hoặc yêu cầu thử lại; không chốt dựa trên lịch cũ |
| XL-17 | Có xung đột đã biết và một lớp khác thiếu giờ kết thúc | Vẫn giữ xung đột đã biết, đồng thời báo đánh giá chưa đầy đủ |
| XL-18 | Có ngoại lệ chỉ cho một ngày, lịch mới thêm ngày trùng khác | Không tự áp dụng ngoại lệ sang ngày mới |
| XL-19 | Ba lớp cùng giao ở một khoảng | Ghi đủ các cặp cần xử lý, không hiểu tổng thời lượng theo cặp là thời gian thực duy nhất |
| XL-20 | Lần học cũ, lần thi lại và lần đăng ký học lại cùng tồn tại | Chỉ lấy đúng nghĩa vụ của từng loại; không gộp thành một lịch theo mã học phần |

Khi nghiệm thu, mỗi tình huống cần đối chiếu cả kết luận, bằng chứng buổi học, phiên bản chính sách và hành vi xác nhận. Kiểm thử chỉ nhìn thông báo trên màn hình có thể bỏ sót việc hệ thống vẫn ghi đăng ký trái quy định ở phía sau.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| So hai dòng “thứ Hai, tiết 1–3” rồi chặn ngay | Bỏ tuần học và ngày thực tế nên báo trùng các lớp học ở các đợt khác nhau | Sinh danh sách buổi sau ngoại lệ; hai lớp cùng giờ nhưng chỉ học 08/03 và 15/03 riêng rẽ thì không giao |
| Giữ cả buổi cũ lẫn buổi dời | Hiểu thay thế thành thêm mới, gây cảnh báo kép và đếm sai nghĩa vụ | Liên kết buổi thay thế với buổi gốc; với MMT ngày 15/03 chỉ so 09:00–10:30 của v2 |
| Đưa mọi nhóm thực hành hoặc mọi yêu cầu chờ vào lịch cam kết | Nhầm lựa chọn/ý định với nghĩa vụ có hiệu lực, chặn sinh viên dù không phải dự những buổi đó | Chỉ chọn nhóm đã phân và lần đăng ký có hiệu lực; đánh giá hàng chờ ở luồng cấp suất riêng |
| Thiếu giờ kết thúc nhưng trả “không trùng” | Không sinh được cặp so bị hiểu là chứng minh an toàn; có thể xác nhận một lịch chưa đánh giá được | Trả phần thiếu cùng xung đột đã biết; theo `MH-XLICH-v3` chưa xác nhận khi lịch bắt buộc còn thiếu. Không dùng 00:00 làm giờ mặc định |
| Gọi hai lớp 09:30 kết thúc và 09:45 bắt đầu là “trùng 15 phút” | Trộn giao thời gian với nhu cầu di chuyển, làm sai bằng chứng giờ học | Giữ hai khoảng gốc; nếu quy tắc yêu cầu 30 phút thì ghi cảnh báo thiếu 15 phút di chuyển, không sửa giờ để tạo giao giả |
| Chống vượt sĩ số rồi cho rằng đã an toàn khi đăng ký đồng thời | Hai yêu cầu của cùng sinh viên cùng đọc tập lịch cũ, dù mỗi lớp đều còn chỗ vẫn có thể nhận hai lớp trùng giờ | Tại chốt phải bảo đảm tập đăng ký hiện hành và phiên bản lịch còn hợp lệ; nếu đã đổi thì kiểm tra lại hoặc yêu cầu thử lại, kiểm chứng cả hai yêu cầu không cùng thành công trái quy tắc |
| Miễn mọi buổi trùng sau khi có một quyết định ngoại lệ | Bỏ phạm vi ngày/lần đăng ký của phê duyệt; lịch mới có thể phát sinh xung đột chưa được duyệt | Gắn ngoại lệ với sinh viên, hai nghĩa vụ, ngày và phiên bản; ngoại lệ ngày 15/03 không tự bao phủ ngày 22/03 |

## Bài thực hành

Bốn bài độc lập dưới đây dùng cơ sở `MH`, chương trình `CNTT-K2026-v1`, chính sách `MH-XLICH-v3`, múi giờ `Asia/Ho_Chi_Minh`; không cộng dồn đăng ký giữa các sinh viên. Trừ khi đề nói khác, không có quy tắc di chuyển, ngoại lệ hay dữ liệu lịch còn thiếu.

### Bài 1 — Tính giao của các buổi đã xác nhận

Sinh viên `SV-101` có DK-E, lớp E đã xác nhận 08:00–09:30 vào 08/03 và 15/03/2027. DK-F, lớp F đã xác nhận 09:30–11:00 ngày 08/03 và 09:15–10:15 ngày 15/03/2027. Mọi buổi đều bắt buộc, không có thay đổi lịch.

Đầu ra: bảng hai ngày, từng cặp buổi, khoảng giao và kết luận theo chính sách; giải thích cách xử lý thời điểm 09:30 tiếp giáp ở ngày đầu. Không cần đề xuất rút lớp vì đây là rà soát lịch đã xác nhận.

### Bài 2 — Nhóm thực hành, học lại và phạm vi ngoại lệ

Sinh viên `SV-102` học lại qua DK-TH đang có hiệu lực, nhóm G2 ngày 22/03/2027 từ 13:00–15:00. Nhóm G1 của cùng lớp ngày đó là 09:00–11:00, nhưng sinh viên chưa được phân vào G1. DK-VH đã xác nhận 09:30–10:30 cùng ngày. Lần đăng ký học cũ năm 2026 đã hoàn tất, không có buổi sắp tới. Có phê duyệt cho phép trùng DK-TH/DK-VH **chỉ ngày 15/03/2027**. Sinh viên đề nghị đổi từ G2 sang G1; việc đổi nhóm được bảo đảm nguyên khối.

Đầu ra: xác định tập lịch trước đổi, tập dự kiến sau đổi, khoảng giao và quyết định; nêu vì sao lần học cũ và ngoại lệ ngày 15/03 không giải quyết yêu cầu này. Các điều kiện học lại theo chương trình đã được xác nhận, không cần tự xét lại kết quả năm 2026.

### Bài 3 — Danh sách chờ và lịch chưa đầy đủ

Tiếp tục dùng cơ sở `MH`, chương trình `CNTT-K2026-v1` và chính sách `MH-XLICH-v3`. Sinh viên `SV-041` có:

| Mã | Trạng thái và hoạt động |
| --- | --- |
| DK-P | Đã xác nhận, lớp P: thứ Hai 08:00–09:30 ngày 08/03 và 15/03/2027; buổi 15/03 đã hủy, không có học bù |
| DK-Q | Đã xác nhận, lớp Q: thứ Hai 09:00–10:00 ngày 15/03 và 22/03/2027 |
| DK-R | Đang ở danh sách chờ, lớp R: thứ Hai 09:15–10:15 ngày 08/03 và 15/03/2027 |
| DK-S | Đã xác nhận, lớp S: thực hành bắt buộc ngày 22/03/2027; chưa công bố giờ bắt đầu và kết thúc |

Không có quy tắc di chuyển cần áp dụng. Không có phê duyệt ngoại lệ. Các điều kiện đăng ký ngoài lịch của R đều đã đạt. Khi xét cấp suất R, lớp S vẫn chưa có giờ.

Yêu cầu:

1. Lập tập buổi có thể so và phần dữ liệu còn thiếu của lịch cam kết hiện tại.
2. Kết luận P và Q có trùng không.
3. Đánh giá R khi được đề nghị cấp suất, ghi từng khoảng giao đã xác định.
4. Giải thích vì sao không được trả về “toàn bộ lịch hợp lệ” dù chỉ xét các buổi đã đủ giờ.
5. Nếu giờ của S được bổ sung sau đó, cần đánh giá lại phạm vi nào?
6. Đề xuất một thông báo ngắn để sinh viên hiểu quyết định cấp suất R.

### Bài 4 — Tiêu chí chấp nhận cho xác nhận đồng thời và đổi lớp

Sinh viên `SV-104` đang có DK-X đã xác nhận, học ngày 29/03/2027 từ 08:00–09:00. Lớp Y-v1 học 09:00–10:00 cùng ngày và chỉ còn một suất; lớp Z-v1 học 09:30–10:30 và còn chỗ. Mọi điều kiện ngoài lịch của các yêu cầu đều đạt. Mỗi nhánh sau là một lần kiểm chứng độc lập, bắt đầu lại từ trạng thái chỉ có DK-X:

1. SV-104 gửi hai yêu cầu mới tới Y-v1 và Z-v1 đồng thời.
2. SV-104 và SV-105 cùng xin suất cuối của Y-v1; SV-105 không có nghĩa vụ nào trùng Y.
3. SV-104 thử đăng ký Y khi xem lịch Y-v1; trước chốt, Y-v2 thay toàn bộ buổi thành 08:45–09:45.
4. SV-104 xin **đổi nguyên khối** DK-X sang Y-v2; lớp X chấm dứt nghĩa vụ chỉ khi toàn bộ lần đổi thành công. Kiểm chứng thêm trường hợp suất cuối Y đã được người khác nhận trước khi chốt.

Đầu ra: bốn tiêu chí Given–When–Then, nêu tập lịch dùng để quyết định, điều kiện thành công/thất bại và trạng thái cuối cần bảo đảm. Không yêu cầu chọn công nghệ khóa dữ liệu; cần kiểm chứng được cả dữ liệu lưu, không chỉ thông báo.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

### Bài 1

| Ngày | Cặp buổi | Khoảng giao | Kết luận |
| --- | --- | --- | --- |
| 08/03/2027 | E 08:00–09:30 / F 09:30–11:00 | Rỗng, 0 phút | Không trùng; khoảng nửa mở không tính 09:30 là thời điểm cùng phải tham gia |
| 15/03/2027 | E 08:00–09:30 / F 09:15–10:15 | 09:15–09:30, 15 phút | Xung đột giờ; chuyển xử lý theo `MH-XLICH-v3`, không tự hủy đăng ký |

Không áp dụng cảnh báo di chuyển vì đề không có yêu cầu đó. Kết luận này chỉ là kết quả kiểm tra lịch, không thay quyết định học vụ khác.

### Bài 2

Trước đổi: DK-TH/G2 13:00–15:00 và DK-VH 09:30–10:30 ngày 22/03, không trùng. Không đưa G1 hoặc lần học cũ năm 2026 vào tập hiện tại vì chúng không tạo nghĩa vụ hiện diện của SV-102 vào ngày này.

Sau đổi dự kiến: bỏ đúng nhóm G2 của DK-TH, thêm G1 09:00–11:00, giữ DK-VH. G1 giao DK-VH toàn bộ 09:30–10:30, dài 60 phút. Ngoại lệ ngày 15/03 không bao phủ 22/03, nên chưa được xác nhận đổi theo v3; do đổi nguyên khối, giữ nguyên G2 và DK-VH nếu yêu cầu không thành công. Học lại không tự miễn nghĩa vụ dự buổi thực hành.

### Bài 3

**Câu 1:** Tập buổi đủ dữ liệu gồm P ngày 08/03 từ 08:00 đến 09:30; Q ngày 15/03 và 22/03 từ 09:00 đến 10:00. Không còn buổi P ngày 15/03. S vẫn là đăng ký có hiệu lực nhưng phần lịch ngày 22/03 chưa đủ giờ. R chưa thuộc lịch cam kết.

**Câu 2:** P và Q không có buổi cùng ngày sau khi áp dụng hủy buổi, nên không trùng theo dữ liệu đã biết. So riêng các dòng lịch thứ Hai mà bỏ ngoại lệ sẽ báo sai vào 15/03.

**Câu 3:** Khi đánh giá R dự kiến:

- Ngày 08/03: R giao với P từ 09:15 đến 09:30, dài 15 phút.
- Ngày 15/03: R giao với Q từ 09:15 đến 10:00, dài 45 phút.
- R không có buổi ngày 22/03 trong đề, nên không có cặp buổi cùng ngày giữa R và S. Dù chưa biết giờ S, vẫn xác định được hai xung đột trên.

R chưa được cấp suất theo chính sách minh họa vì có xung đột giờ chưa được xử lý.

**Câu 4:** Kết quả cần tách hai ý: đã có hai xung đột chắc chắn của R, và toàn lịch cam kết của sinh viên chưa được đánh giá đầy đủ do thiếu giờ S. Thiếu dữ liệu không xóa bằng chứng đã có; cũng không cho phép khẳng định mọi cặp lớp hiện tại đều an toàn.

**Câu 5:** Khi có giờ S, so buổi S ngày 22/03 với các nghĩa vụ cùng khoảng ngày có liên quan của sinh viên, trong đề là buổi Q ngày 22/03. Nếu dữ liệu đăng ký hoặc lịch các lớp khác thay đổi trong thời gian chờ, lấy tập hiện hành chứ không tái dùng nguyên kết quả cũ. Không tự tạo thêm buổi cho R.

**Câu 6:** Có thể thông báo: “Chưa thể xác nhận lớp R: trùng lớp P ngày 08/03 từ 09:15–09:30 và lớp Q ngày 15/03 từ 09:15–10:00. Lịch lớp S ngày 22/03 cũng đang chờ bổ sung giờ để rà soát toàn bộ thời khóa biểu.”

### Bài 4

1. **Given** chỉ có DK-X và hai yêu cầu cùng đọc lịch ban đầu, **When** chốt Y-v1 và Z-v1, **Then** tối đa một yêu cầu mới được xác nhận nếu chưa có ngoại lệ; Y và Z giao 09:30–10:00. Yêu cầu chốt sau phải đánh giá tập đã có yêu cầu thành công trước, không được lưu cả hai chỉ vì cả hai từng xem trước là đạt.
2. **Given** Y-v1 còn một suất và hai sinh viên đều đủ điều kiện, **When** xét đồng thời, **Then** tối đa một người nhận suất, sĩ số không vượt giới hạn; người còn lại nhận trạng thái chờ/từ chối theo quy trình MH. Đề không cho quy tắc ưu tiên nên không tự chọn người thắng. Chống vượt sĩ số là điều kiện riêng với không trùng lịch.
3. **Given** kết quả dự kiến dùng Y-v1, **When** Y-v2 có hiệu lực trước chốt, **Then** đánh giá lại với DK-X hiện hành và không xác nhận vì giao 08:45–09:00, 15 phút; lưu nguồn Y-v2 thay vì viện dẫn bản v1 hết hiệu lực. Tập cuối vẫn chỉ có DK-X.
4. **Given** đổi DK-X sang Y-v2 nguyên khối và chưa có đăng ký Z, **When** kiểm tra tập sau đổi chỉ gồm Y-v2, **Then** không chặn vì Y giao với X sẽ bị thay thế; có thể hoàn tất nếu suất và mọi điều kiện còn đạt tại chốt. Nếu suất đã hết thì toàn bộ lần đổi thất bại, DK-X giữ hiệu lực, không xuất hiện đăng ký Y chính thức. Như vậy không đánh đổi xung đột giả lấy nguy cơ mất lớp cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao định danh học phần không đủ để lưu bằng chứng một xung đột của sinh viên?
2. Vì sao một buổi trực tuyến trực tiếp vẫn có thể trùng lớp tại phòng học, còn học liệu tự học thì không nhất thiết?
3. Hai buổi tiếp giáp không trùng giờ, nhưng vì sao vẫn cần một kết quả khác về di chuyển?
4. Nếu phát hiện một xung đột chắc chắn đồng thời còn thiếu giờ của lớp khác, có thể dùng duy nhất `hasConflict = true` để mô tả đầy đủ không?
5. Kết quả phúc khảo hoặc công nhận tín chỉ làm thay đổi điều kiện đăng ký: vì sao vẫn không được xem đó là phê duyệt miễn trùng giờ?
6. Có ngoại lệ theo chính sách v3 cho một cặp buổi; sau đổi lịch hoặc khi có v4, vì sao không tự dùng lại ngoại lệ cho mọi lần kiểm tra?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Học phần là đơn vị chương trình, không chỉ rõ lớp và lần tham gia. Bằng chứng phải truy được sinh viên, hai lần đăng ký, lớp/nhóm, hai buổi thực tế, thời gian giao và phiên bản lịch/chính sách; nếu không sẽ nhầm lần học cũ với lần học lại.
2. Yếu tố quyết định là nghĩa vụ hiện diện đồng bộ, không phải kênh trực tuyến hay tại phòng. Học liệu không đồng bộ không đòi hiện diện cùng giờ, còn buổi trực tiếp qua mạng vẫn dùng quỹ thời gian của sinh viên.
3. Khoảng nửa mở chỉ xác định giao thời gian. Khoảng chuyển địa điểm là điều kiện khác dựa trên chính sách có hiệu lực; một buổi bắt đầu đúng lúc buổi kia kết thúc có thể thiếu thời gian di chuyển dù giao bằng 0.
4. Không. Giá trị đúng giữ được việc có xung đột nhưng che mất phần chưa đánh giá được; cần danh sách cặp giao, lỗi/thiếu dữ liệu, độ đầy đủ và quyết định theo chính sách. Không được biến phần lịch chưa biết thành an toàn.
5. Hai quyết định đó tác động kết quả học tập hoặc nghĩa vụ học theo chương trình áp dụng cho khóa. Chỉ quyết định có hiệu lực mới thay đổi điều kiện liên quan; miễn xung đột cần căn cứ riêng và phạm vi phê duyệt đúng, không suy từ việc đạt tiên quyết.
6. Ngoại lệ có đối tượng, buổi, thời hạn và căn cứ thẩm quyền cụ thể. Lịch mới có thể thêm ngày ngoài phạm vi; v4 có thể có điều khoản chuyển tiếp khác, nên phải xác định bản áp dụng và đánh giá lại thay vì mặc định bản mới nhất hoặc miễn toàn bộ.

</details>

## Checklist nghiệm thu

- [ ] Đã phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, nhóm và lần thi.
- [ ] Đã xác định chương trình áp dụng cho khóa; không lấy kiểm tra lịch thay kiểm tra tiên quyết.
- [ ] Có cơ sở đào tạo, phiên bản quy định và phạm vi hiệu lực được xác nhận.
- [ ] Biết trạng thái nào thực sự tạo nghĩa vụ học và khi nào nghĩa vụ kết thúc.
- [ ] Bao phủ lớp ở kỳ khác nếu ngày thực tế có thể giao nhau.
- [ ] Lịch được chuẩn hóa đến từng buổi; tuần, nghỉ, dời và học bù đã được áp dụng.
- [ ] Có quy ước giờ, múi giờ, bảng tiết và cách hiểu thời điểm tiếp giáp.
- [ ] Tách trùng giờ, cảnh báo di chuyển, ngoại lệ được duyệt và dữ liệu chưa đủ.
- [ ] Đã xét đổi lớp, danh sách chờ, tranh suất cuối và xác nhận đồng thời.
- [ ] Có cơ chế rà soát sinh viên bị ảnh hưởng khi công bố lịch mới.
- [ ] Kết quả truy được hai buổi, hai lần đăng ký và các phiên bản đã dùng.
- [ ] Không tự hủy đăng ký, miễn nghĩa vụ hoặc mở rộng ngoại lệ ngoài thẩm quyền.
- [ ] Đã kiểm chứng bằng tình huống đủ dữ liệu và tình huống thiếu dữ liệu.

## Kết luận

Phát hiện trùng lịch sinh viên bắt đầu từ **nghĩa vụ tham gia có hiệu lực**, không bắt đầu từ việc so mã học phần hoặc các dòng thứ–tiết. Một kết luận đáng tin cậy cần lịch thực tế sau ngoại lệ, nhóm đúng của sinh viên, thời gian được chuẩn hóa và chính sách của đúng cơ sở đào tạo.

Ba câu hỏi luôn phải trả lời được là: **Sinh viên đang phải tham gia buổi nào? Hai buổi giao ở đâu? Theo phiên bản quy định nào thì kết quả đó chặn, cảnh báo hay cần xử lý thêm?**

## Tài liệu tham khảo

- **IETF — RFC 5545: Internet Calendaring and Scheduling Core Object Specification (iCalendar).** Tra cứu `DTSTART`, `DTEND`, `RRULE`, `EXDATE`, `RECURRENCE-ID` và múi giờ để đặc tả buổi lặp, buổi loại trừ và buổi thay thế nhất quán. [Bản RFC chính thức](https://www.rfc-editor.org/rfc/rfc5545).
- **IETF — RFC 5546: iCalendar Transport-Independent Interoperability Protocol (iTIP).** Tra cứu cập nhật, hủy và phiên bản thông tin sự kiện khi trao đổi lịch; dùng để làm rõ việc một thay đổi phải được nhận diện, không giữ buổi cũ như nghĩa vụ bổ sung. [Bản RFC chính thức](https://www.rfc-editor.org/rfc/rfc5546).
- **UniTime — University Timetabling, tài liệu Student Scheduling.** Tra cứu nghiệp vụ yêu cầu lớp, kiểm tra xung đột và xếp lịch cho sinh viên trong hệ thống lập thời khóa biểu đại học; đối chiếu phạm vi xung đột và cách hiển thị kết quả. [Trang chính thức và mục Documentation](https://www.unitime.org/).

Các nguồn trên hỗ trợ mô hình thời gian và hệ thống xếp lịch, không ban hành quy định học vụ cho MH hoặc trường đang triển khai. Khi áp dụng thực tế, bổ sung quy chế của đúng cơ sở, chương trình áp dụng cho khóa và phiên bản chính sách đã được xác nhận; bộ `MH-XLICH-v3` trong bài chỉ là dữ liệu học tập.


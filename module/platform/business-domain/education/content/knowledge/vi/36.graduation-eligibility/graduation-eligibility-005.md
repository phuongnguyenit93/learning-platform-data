# Đối chiếu chuẩn đầu ra và minh chứng còn hiệu lực

> **Trọng tâm bài học:** Đối chiếu từng chuẩn đầu ra với minh chứng được phép sử dụng, đúng chương trình theo khóa và đúng mốc xét của cơ sở đào tạo. **Nguyên tắc cốt lõi:** Chỉ kết luận đạt khi có ít nhất một phương án đáp ứng đầy đủ điều kiện, đồng thời giữ được phiên bản chính sách, kết quả xác minh và căn cứ thời gian đã dùng.

## Mục tiêu học tập

- Phân biệt chuẩn đầu ra, tín chỉ học phần, trạng thái minh chứng và kết quả đối chiếu của đợt xét.
- Thiết kế điều kiện chấp nhận minh chứng theo bộ chuẩn của chương trình áp dụng cho từng khóa.
- Kiểm chứng hiệu lực tại ngày chốt, hạn tiếp nhận và ngày xác minh, kể cả trường hợp trùng ngày hết hạn.
- Xử lý nhiều minh chứng, phúc khảo và công nhận tương đương mà không tự suy ra sinh viên đã đủ mọi điều kiện tốt nghiệp.
- Lập hồ sơ đối chiếu có mã lý do, lịch sử phiên bản và tiêu chí chặn chốt khi dữ liệu thay đổi.

## 1. Vấn đề nghiệp vụ trong một đợt xét tốt nghiệp

Một sinh viên đã tích lũy đủ học phần chưa chắc đã hoàn thành mọi chuẩn đầu ra. Ngược lại, việc hệ thống đang thiếu một tệp chứng chỉ cũng chưa chứng minh sinh viên chưa đạt năng lực: minh chứng có thể đang được xác minh, đã có kết quả nội bộ hợp lệ hoặc đã được công nhận theo một quyết định khác.

Trong nghiệp vụ xét tốt nghiệp, cần trả lời riêng ba câu hỏi:

1. Sinh viên phải đáp ứng những chuẩn nào theo chương trình, khóa tuyển sinh và chính sách áp dụng?
2. Minh chứng nào được phép dùng cho từng chuẩn, và minh chứng đó có hợp lệ tại mốc xét được quy định không?
3. Kết quả đối chiếu đã đủ căn cứ để đưa vào hồ sơ xét tốt nghiệp, hay còn lý do phải chờ?

Bài học tập trung vào phân tích nghiệp vụ giáo dục và đào tạo, không trình bày lại các kỹ thuật BA cơ bản. Các mã trường, chính sách, ngưỡng và thời hạn trong ví dụ dưới đây là **giả định phục vụ học tập**, không phải quy định chung của các cơ sở đào tạo.

Kết quả của bước này là kết luận về **nhóm điều kiện chuẩn đầu ra**. Nó không thay thế kết luận xét tốt nghiệp toàn bộ, vốn còn có thể gồm tích lũy tín chỉ, học phần bắt buộc, thời gian đào tạo, nghĩa vụ học phí và các điều kiện khác theo chính sách của cơ sở.

## 2. Phân biệt đối tượng trước khi đối chiếu

### 2.1. Chuẩn đầu ra không đồng nhất với một học phần

Chuẩn đầu ra mô tả năng lực hoặc kết quả người học phải đạt. Học phần có thể đóng góp minh chứng cho một hoặc nhiều chuẩn, nhưng không mặc nhiên chứng minh toàn bộ chuẩn đó.

Ví dụ, học phần đồ án có điểm tổng kết đạt nhưng tiêu chí trình bày chuyên môn chưa đạt ngưỡng của bảng tiêu chí đánh giá. Nếu chính sách yêu cầu từng tiêu chí đạt riêng, điểm tổng kết không đủ để kết luận đạt chuẩn.

Cũng cần phân biệt:

| Đối tượng | Ý nghĩa trong đối chiếu |
|---|---|
| Chương trình áp dụng cho khóa | Xác định bộ chuẩn, cấu trúc học phần và quy tắc công nhận áp dụng cho sinh viên |
| Chuẩn đầu ra cấp chương trình | Điều kiện cần chứng minh, có mã và phiên bản để truy vết |
| Học phần | Đơn vị kiến thức trong chương trình, không phải một lần tổ chức dạy |
| Lớp học phần | Lần mở giảng dạy của học phần trong một kỳ học |
| Kỳ học | Khoảng tổ chức đào tạo; không tự quyết định một minh chứng có còn hiệu lực hay không |
| Lần đăng ký | Việc một sinh viên đăng ký một lớp học phần; có thể bị hủy, rút hoặc học lại |
| Lần thi/đánh giá | Một lần sinh viên dự thi hoặc được đánh giá; có kết quả, trạng thái công bố và khả năng điều chỉnh riêng |
| Minh chứng | Bản ghi kết quả, chứng chỉ, quyết định công nhận hoặc hồ sơ được chính sách chấp nhận |
| Kết quả đối chiếu | Kết luận có lý do, dựa trên chuẩn và minh chứng được chọn tại một mốc xác định |

Một sinh viên có hai lần đăng ký học lại và nhiều lần thi không có nghĩa là có hai lần hoàn thành chuẩn. Hệ thống phải chọn kết quả được phép sử dụng theo quy tắc của chương trình và chính sách, không cộng số lần đăng ký hoặc tự lấy điểm cao nhất.

### 2.2. Ba lớp cấu hình không được trộn lẫn

Đối chiếu cần tách ít nhất ba lớp:

- **Bộ chuẩn của chương trình áp dụng:** sinh viên thuộc chương trình nào, khóa nào, đã chuyển ngành hoặc chuyển chương trình theo quyết định nào.
- **Quy tắc chứng minh chuẩn:** loại minh chứng, mức tối thiểu, tổ chức cấp được chấp nhận, cách kết hợp các thành phần và quy tắc tương đương.
- **Quy tắc của đợt xét:** ngày chốt dữ liệu, hạn tiếp nhận, cách xử lý hồ sơ đang phúc khảo, người có quyền xác nhận và điều kiện chốt kết quả.

Một chính sách mới ban hành không tự động thay thế chính sách đang áp dụng cho mọi khóa. Phải có phạm vi áp dụng hoặc quyết định chuyển tiếp rõ ràng. Nếu không xác định được phiên bản áp dụng, đó là lỗi cấu hình cần xử lý, không phải lỗi học vụ của sinh viên.

## 3. Xác định đúng bộ chuẩn và phiên bản chính sách

### 3.1. Hồ sơ áp dụng phải có căn cứ

Trước khi kiểm tra chứng chỉ hay điểm, cần xác định được một ngữ cảnh đối chiếu duy nhất:

| Thành phần | Dữ liệu cần xác định |
|---|---|
| Cơ sở đào tạo | Mã cơ sở, đơn vị tổ chức xét và thẩm quyền xác nhận |
| Sinh viên | Định danh nội bộ; không chỉ dựa vào họ tên trên chứng chỉ |
| Chương trình | Mã và phiên bản chương trình áp dụng |
| Khóa tuyển sinh | Khóa quản lý học vụ, kèm lịch sử chuyển tiếp nếu có |
| Bộ chuẩn đầu ra | Mã phiên bản, ngày hiệu lực và phạm vi áp dụng |
| Chính sách minh chứng | Mã phiên bản, danh mục tương đương và ngoại lệ được phép |
| Đợt xét | Mã đợt, ngày chốt, quy tắc thời điểm và hạn xử lý |
| Quyết định cá biệt | Miễn, công nhận, chuyển ngành hoặc chuyển chương trình có ảnh hưởng |

Không nên suy ra chương trình chỉ từ năm nhập học. Một sinh viên tuyển sinh năm 2022 có thể đã chuyển sang chương trình khác theo quyết định riêng. Quyết định đó phải chỉ ra bộ chuẩn nào được giữ, chuẩn nào cần đối chiếu lại và từ thời điểm nào.

### 3.2. Ánh xạ giữa chương trình và minh chứng

Mỗi chuẩn cần mô tả được:

- Mã chuẩn và nội dung năng lực.
- Đối tượng áp dụng; trường hợp không áp dụng phải có căn cứ.
- Một hay nhiều con đường đáp ứng: kết quả nội bộ, chứng chỉ bên ngoài, quyết định công nhận tương đương.
- Từng tiêu chí bắt buộc, ngưỡng và đơn vị đo.
- Cách kết hợp: tất cả điều kiện cùng đạt hay chỉ cần một trong các phương án.
- Hạn chế dùng lại minh chứng, nếu cơ sở có quy định.
- Quy tắc chọn kết quả khi có học lại, thi lại, phúc khảo hoặc nhiều chứng chỉ.
- Mốc và cách tính hiệu lực.

Ví dụ giả định:

> Chuẩn ngoại ngữ NL-02 được đáp ứng bởi kết quả đánh giá nội bộ đã công bố chính thức **hoặc** chứng chỉ thuộc danh mục được chấp nhận, đạt mức quy định, đã xác minh và còn hiệu lực tại ngày chốt xét.

Đây là quan hệ “một trong hai phương án”, không phải yêu cầu sinh viên nộp cả hai. Trong mỗi phương án vẫn có thể có nhiều điều kiện phải cùng đạt.

Một quyết định công nhận tín chỉ học phần không mặc nhiên là quyết định công nhận mọi chuẩn đầu ra có liên quan. Nếu muốn dùng kết quả đã công nhận để chứng minh chuẩn, phải có ánh xạ hoặc điều khoản chấp nhận cụ thể cho đúng chương trình áp dụng.

## 4. Minh chứng hợp lệ gồm nhiều điều kiện độc lập

Không nên rút toàn bộ kiểm tra về một cờ `hasCertificate = true`.

| Chiều kiểm tra | Câu hỏi nghiệp vụ |
|---|---|
| Đúng người | Minh chứng thuộc sinh viên nào? Chênh lệch họ tên đã được xử lý bằng căn cứ gì? |
| Đúng nguồn | Đơn vị cấp hoặc hệ thống phát sinh có được cơ sở chấp nhận không? |
| Đúng loại | Loại chứng chỉ, kết quả nội bộ hoặc quyết định này có được dùng cho chuẩn đang xét không? |
| Đúng mức | Điểm, mức năng lực và các thành phần bắt buộc có đạt ngưỡng không? |
| Đúng phiên bản quy đổi | Đã dùng bảng tương đương có phạm vi áp dụng phù hợp chưa? |
| Đủ tính chính thức | Kết quả đã công bố, phê duyệt hoặc xác minh xong chưa? |
| Đúng thời điểm | Minh chứng đã được cấp, được chấp nhận và còn hiệu lực tại mốc cần kiểm tra chưa? |
| Không bị vô hiệu | Có bị thu hồi, hủy, thay thế hoặc phát hiện không xác thực không? |
| Đủ thẩm quyền | Quyết định miễn/công nhận do đúng người hoặc đơn vị có quyền ban hành chưa? |

Tệp PDF tải lên chỉ là một tài liệu đính kèm. Tính xác thực, mức đạt và khả năng sử dụng trong đợt xét phải được ghi nhận bằng trạng thái và căn cứ nghiệp vụ riêng.

### 4.1. Trạng thái minh chứng và kết quả đối chiếu là hai thứ khác nhau

Một vòng đời minh chứng có thể là:

```text
Đã tiếp nhận → Chờ xác minh → Đã xác minh
                         ↘ Không xác thực
Đã xác minh → Bị thu hồi / Được thay thế
```

“Đã xác minh” chỉ khẳng định nội dung và nguồn đã được kiểm tra theo quy trình của cơ sở. Minh chứng đó vẫn có thể không đủ mức, đã hết hạn hoặc không nằm trong danh mục áp dụng cho chuẩn đang xét.

Tương tự, “được thay thế” không có nghĩa là được xóa khỏi lịch sử. Bản cũ vẫn cần lưu quan hệ với bản thay thế để giải thích các kết quả đối chiếu trước đó.

### 4.2. Miễn hoặc công nhận không phải là bỏ kiểm tra

Nếu chính sách cho phép miễn một yêu cầu, hồ sơ vẫn cần quyết định và phạm vi miễn. Không để cán bộ tùy ý đánh dấu “đạt” chỉ vì trường hợp được xem là hợp lý.

Một quyết định hợp lệ cần thể hiện, tùy quy định của cơ sở:

- Sinh viên và chương trình được áp dụng.
- Chuẩn hoặc thành phần được miễn/công nhận.
- Căn cứ, người phê duyệt, ngày hiệu lực.
- Điều kiện bổ sung và giới hạn, nếu có.
- Quan hệ với quyết định bị thay thế hoặc thu hồi.

Kết quả nên ghi “Đạt theo quyết định công nhận …” hoặc “Không áp dụng theo điều khoản …”, thay vì tạo một chứng chỉ giả để làm đẹp dữ liệu.

## 5. “Còn hiệu lực” phải gắn với mốc nào?

### 5.1. Có nhiều loại thời điểm

Phải tách riêng ít nhất:

- Ngày đánh giá năng lực hoặc ngày thi.
- Ngày cấp minh chứng.
- Ngày hết hiệu lực do đơn vị cấp ghi nhận.
- Ngày cơ sở tiếp nhận và hoàn tất xác minh.
- Ngày chốt dữ liệu của đợt xét.
- Ngày hội đồng xem xét hoặc ngày quyết định tốt nghiệp.

Chính sách phải nói rõ dùng thời điểm nào. Không thể tự chọn ngày nộp hồ sơ vì nó thuận tiện hơn ngày chốt xét.

Ví dụ giả định, cùng một chứng chỉ hết hiệu lực ngày 31/07/2026:

| Quy tắc của cơ sở | Xét ngày chốt 01/07/2026, quyết định ngày 15/08/2026 |
|---|---|
| Cần còn hiệu lực tại ngày chốt | Có thể đạt điều kiện thời gian nếu các điều kiện khác đạt |
| Cần còn hiệu lực tại ngày quyết định | Không đạt điều kiện thời gian ở ngày 15/08/2026 |
| Cần còn hiệu lực ở cả hai mốc | Phải kiểm tra cả hai, không chỉ ngày chốt |
| Chấp nhận kết quả đã được công nhận trước khi hết hạn | Phải kiểm tra quyết định công nhận và điều khoản bảo lưu, không chỉ ngày trên chứng chỉ |

Đây là các lựa chọn chính sách để phân tích, không phải bốn quy định đang cùng có hiệu lực.

### 5.2. Biên thời gian và dữ liệu chưa rõ

Nếu hệ thống lưu ngày, cần xác định ngày cuối có được tính là còn hiệu lực hay không. Nếu lưu thời điểm, phải thống nhất múi giờ của cơ sở và độ chính xác.

Ví dụ giả định:

```text
Mốc đánh giá: ngày 01/07/2026 theo giờ của cơ sở đào tạo.
Ngày hết hiệu lực: 01/07/2026.
Chính sách: có giá trị đến hết ngày hết hiệu lực, bao gồm ngày đó.
Kết luận riêng về thời gian: còn hiệu lực tại mốc đánh giá.
```

Không lấy “ngày cấp cộng 24 tháng” làm mặc định. Nếu cơ sở quy định thời hạn như vậy, phải chỉ rõ lấy từ ngày thi hay ngày cấp, cách cộng theo lịch và xử lý ngày không tồn tại trong tháng đích.

Cũng không tự hiểu ô ngày hết hạn trống là “không bao giờ hết hạn”. Có thể đó là:

- Loại minh chứng được chính sách xác nhận không có thời hạn.
- Minh chứng có thời hạn nhưng thiếu dữ liệu.
- Một hồ sơ đang chờ xác minh.

Ba trường hợp phải dẫn đến cách xử lý khác nhau.

### 5.3. Thời hạn tiếp nhận không phải thời hạn hiệu lực

Một chứng chỉ còn hiệu lực có thể được nộp sau hạn của đợt xét. Ngược lại, một chứng chỉ nộp đúng hạn có thể đã hết hiệu lực ở ngày chốt.

Kết quả cần nêu đúng lý do: “nộp sau hạn tiếp nhận” khác “hết hiệu lực”. Nếu có cơ chế bổ sung hồ sơ hoặc chuyển sang đợt sau, đó là quy trình được chính sách cho phép, không phải tự sửa ngày nộp.

## 6. Quy trình đối chiếu có thể giải thích được

### Bước 1: Chốt ngữ cảnh áp dụng

Xác định sinh viên, chương trình theo khóa, phiên bản chuẩn và chính sách của cơ sở. Nếu có hai phiên bản cùng khớp hoặc không phiên bản nào khớp, dừng kết luận và báo lỗi cấu hình.

### Bước 2: Lập danh sách chuẩn bắt buộc

Mở rộng bộ chuẩn thành các điều kiện cụ thể, bao gồm quan hệ giữa các phương án. Không coi chuẩn không xuất hiện trên màn hình là chuẩn đã được miễn.

### Bước 3: Thu thập các minh chứng có khả năng đáp ứng

Lấy dữ liệu từ nguồn có thẩm quyền: kết quả học tập chính thức, hệ thống khảo thí, hồ sơ chứng chỉ hoặc quyết định công nhận. Giữ liên kết đến lần đăng ký, lần thi và lần điều chỉnh liên quan.

### Bước 4: Kiểm tra từng ứng viên minh chứng

Kiểm tra các chiều độc lập ở mục 4 và thời điểm ở mục 5. Không chọn chứng chỉ mới nhất chỉ vì nó mới hơn; chứng chỉ mới có thể thuộc loại chưa được chấp nhận.

### Bước 5: Chọn phương án được chính sách cho phép

Nếu một chuẩn có nhiều ứng viên hợp lệ, chọn theo quy tắc có thể giải thích và lưu ứng viên thực tế đã dùng. Một minh chứng không hợp lệ không làm chuẩn thất bại nếu đã có phương án thay thế hợp lệ được phép sử dụng.

Nếu chưa có ứng viên nào đáp ứng đầy đủ, phân biệt thiếu điều kiện với đang chờ xác minh. Không đánh dấu “đạt có điều kiện” thành “đạt” để đưa vào danh sách chính thức.

### Bước 6: Tổng hợp và xử lý ngoại lệ

Ghi kết quả từng chuẩn, điều kiện chưa đáp ứng, người cần xử lý và hạn xử lý. Trường hợp ngoại lệ phải có quyết định đúng thẩm quyền, không có nút bỏ qua không ghi lý do.

### Bước 7: Lưu ảnh chụp dữ liệu xét và phát hành kết quả

Lưu một phiên bản hồ sơ đối chiếu tại thời điểm xét: quy tắc đã dùng, bản dữ liệu minh chứng, kết quả và người xác nhận. Khi có thay đổi sau đó, tạo lần đối chiếu mới thay vì ghi đè lịch sử.

```mermaid
flowchart TD
    A["Sinh viên, chương trình theo khóa và đợt xét"] --> B{"Xác định duy nhất bộ chuẩn và chính sách?"}
    B -->|Không| C["Lỗi cấu hình: chưa kết luận cho sinh viên"]
    B -->|Có| D["Liệt kê chuẩn bắt buộc và phương án chứng minh"]
    D --> E["Thu thập minh chứng cùng quyết định công nhận"]
    E --> F["Kiểm tra chủ thể, loại, mức, xác minh và mốc hiệu lực"]
    F --> G{"Có phương án đáp ứng đầy đủ?"}
    G -->|Có| H["Ghi đạt cùng minh chứng đã chọn"]
    G -->|Không| I{"Còn hồ sơ chờ có thể đổi kết luận?"}
    I -->|Có| J["Ghi chờ xử lý và người phụ trách"]
    I -->|Không| K["Ghi chưa đạt cùng điều kiện thiếu"]
    H --> L["Tổng hợp từng chuẩn và lưu phiên bản đối chiếu"]
    J --> L
    K --> L
    L --> M{"Dữ liệu có đổi trước lúc chốt?"}
    M -->|Có| E
    M -->|Không| N["Phát hành kết quả nhóm chuẩn theo thẩm quyền"]
```

Nhánh sơ đồ áp dụng cho chuẩn đã xác định là bắt buộc. Chuẩn được loại khỏi phạm vi phải lưu căn cứ KHÔNG ÁP DỤNG riêng; thiếu hồ sơ không được đi theo nhánh này.

## 7. Thiết kế kết quả đối chiếu và mã lý do

Có thể sử dụng bộ trạng thái sau nếu được cơ sở thống nhất:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| ĐẠT | Có phương án đáp ứng đầy đủ điều kiện | Chứng chỉ đúng loại, đúng mức, còn hiệu lực và đã xác minh |
| CHƯA ĐẠT | Có căn cứ xác định chưa đáp ứng, hoặc thiếu minh chứng bắt buộc và không có hồ sơ chờ xử lý | Mức năng lực dưới ngưỡng; tất cả minh chứng đã hết hạn |
| CHỜ XỬ LÝ | Chưa đủ căn cứ kết luận vì đang có quy trình được tiếp nhận hợp lệ | Chờ xác minh, chờ công bố kết quả phúc khảo |
| KHÔNG ÁP DỤNG | Có điều khoản hoặc quyết định loại chuẩn khỏi phạm vi của sinh viên | Chuẩn chỉ áp dụng cho chương trình khác |
| LỖI CẤU HÌNH | Không xác định được quy tắc áp dụng đáng tin cậy | Thiếu phiên bản chuẩn cho chương trình đã chuyển |

Không dùng “KHÔNG ÁP DỤNG” để che một chứng chỉ bị thiếu. Không dùng “CHƯA ĐẠT” để đẩy lỗi cấu hình sang sinh viên.

Với từng chuẩn bắt buộc đã xác định đúng:

- Chỉ kết luận ĐẠT khi toàn bộ điều kiện của ít nhất một phương án hợp lệ được thỏa mãn.
- Nếu chưa có phương án đạt nhưng có một phương án còn đang xử lý có thể làm thay đổi kết luận, giữ CHỜ XỬ LÝ.
- Nếu không có phương án đạt và không còn quy trình chờ có khả năng thay đổi kết luận, ghi CHƯA ĐẠT.

Ở cấp nhóm chuẩn đầu ra, nên giữ cả danh sách điều kiện chưa đạt và danh sách đang chờ, không nén chúng thành một lý do duy nhất. Chỉ cho kết luận “Đủ chuẩn đầu ra” khi mọi chuẩn bắt buộc đạt hoặc có căn cứ không áp dụng hợp lệ, đồng thời không có lỗi cấu hình.

Ví dụ mã lý do:

```text
EVIDENCE_EXPIRED_AT_REFERENCE_DATE
EVIDENCE_IDENTITY_NOT_CONFIRMED
EVIDENCE_VERIFICATION_PENDING
RESULT_APPEAL_PENDING
RECOGNITION_SCOPE_NOT_COVERING_OUTCOME
OUTCOME_POLICY_VERSION_UNRESOLVED
```

Mã phục vụ xử lý; thông báo cho sinh viên cần dễ hiểu và có bước tiếp theo. Ví dụ: “Chứng chỉ NN-104 hết hiệu lực ngày 30/06/2026, trước ngày chốt xét 01/07/2026. Hồ sơ bổ sung NN-209 đang chờ xác minh, nên chuẩn NL-02 chưa được kết luận.”

## 8. Sản phẩm mẫu: xét cho sinh viên có nhiều nguồn minh chứng

### 8.1. Dữ kiện và chính sách giả định

Cơ sở đào tạo Minh Lộ mở đợt xét TN-2026-07, chốt dữ liệu ngày 01/07/2026. Sinh viên SV22017 thuộc khóa 2022, chương trình CNTT-K22-v2, không có quyết định chuyển chương trình.

Bộ chuẩn áp dụng là CDR-CNTT-K22-v2. Chính sách QD-MC-2025.2 của chính cơ sở này quy định cho chương trình trên:

1. **NL-01: Năng lực thực hiện đồ án.** Kết quả đồ án và từng tiêu chí bắt buộc đều từ 5,0/10 trở lên; kết quả đã công bố chính thức. Nếu phúc khảo còn mở tại ngày chốt, chuẩn dùng kết quả đó ở trạng thái CHỜ XỬ LÝ.
2. **NL-02: Ngoại ngữ.** Chấp nhận đánh giá nội bộ chính thức đạt mức B1-ML, hoặc chứng chỉ thuộc danh mục DM-NN-2025.2 đạt mức tương đương. Chứng chỉ phải được xác minh trước hoặc trong ngày chốt và còn hiệu lực tại ngày chốt, tính cả ngày hết hiệu lực.
3. **NL-03: Năng lực số.** Chấp nhận kết quả bài đánh giá nội bộ từ 70/100, hoặc quyết định công nhận kết quả tương đương có nêu rõ NL-03. Kết quả nội bộ đã công bố chính thức không có thời hạn theo chính sách này.

Hạn tiếp nhận hồ sơ của đợt là hết ngày 30/06/2026. Các minh chứng dưới đây đều được tiếp nhận trước hạn. Không có minh chứng nào bị thu hồi. Các thông tin khác về chủ thể, nguồn cấp và danh mục chấp nhận đã được xác nhận phù hợp; chỉ các điều kiện nêu trong bảng còn cần phân tích.

| Mã | Minh chứng tại ngày chốt |
|---|---|
| DA-01 | Đồ án thuộc học phần DA401, lớp DA401-01 kỳ HK2-2025, lần đăng ký DK-01. Điểm chính thức 6,0/10; các tiêu chí bắt buộc đều đạt từ 5,0. Yêu cầu phúc khảo PK-01 vẫn đang mở |
| NN-104 | Chứng chỉ đúng loại và đủ mức; đã xác minh, hết hiệu lực ngày 30/06/2026 |
| NN-209 | Chứng chỉ thay thế đúng loại và đủ mức, hết hiệu lực ngày 01/07/2026; tiếp nhận ngày 29/06/2026 nhưng chưa xác minh xong tại ngày chốt |
| CN-03 | Quyết định công nhận 3 tín chỉ của học phần tin học; văn bản không nêu NL-03, không có ánh xạ khác cho phép dùng quyết định này để chứng minh NL-03 |
| SO-07 | Bài đánh giá năng lực số nội bộ đạt 76/100, đã công bố chính thức ngày 20/06/2026, đúng sinh viên và đúng loại đánh giá |

Đủ tín chỉ, học phí và các điều kiện tốt nghiệp khác không được cung cấp. Không tự kết luận các nhóm điều kiện đó.

### 8.2. Nhiệm vụ cho người học

1. Xác định trạng thái của từng chuẩn tại ngày chốt.
2. Nêu minh chứng được dùng và lý do không dùng các minh chứng còn lại.
3. Phân biệt ảnh hưởng của phúc khảo đồ án với hiệu lực của chứng chỉ ngoại ngữ.
4. Cho biết nhóm chuẩn đầu ra đã đủ để đưa vào kết luận đạt hay chưa.
5. Nếu NN-209 được xác minh vào ngày 02/07/2026, có được tự sửa kết quả của hồ sơ chốt ngày 01/07 không?

### 8.3. Tự đối chiếu

<details>
<summary>Xem kết quả và giải thích của tình huống xuyên suốt</summary>

| Chuẩn | Kết quả tại ngày chốt | Giải thích |
|---|---|---|
| NL-01 | CHỜ XỬ LÝ | Các ngưỡng đã đạt, nhưng PK-01 chưa đóng. Chính sách giả định không cho chốt chuẩn bằng kết quả còn phúc khảo |
| NL-02 | CHỜ XỬ LÝ | NN-104 đã hết hiệu lực. NN-209 còn hiệu lực trong ngày 01/07 nhưng chưa xác minh xong, nên chưa có phương án đạt |
| NL-03 | ĐẠT | Dùng SO-07 đã công bố, đạt 76/100 và không có thời hạn theo chính sách áp dụng. CN-03 không đủ phạm vi để chứng minh chuẩn |

Nhóm chuẩn đầu ra **chưa được kết luận đủ**, vì còn NL-01 và NL-02 đang xử lý. Không ghi sinh viên đã đủ điều kiện tốt nghiệp, cũng không mô tả cả ba chuẩn là không đạt.

Việc NN-209 được xác minh ngày 02/07 không tự làm nó đáp ứng yêu cầu “xác minh trước hoặc trong ngày chốt 01/07”. Muốn dùng kết quả bổ sung cần có quy trình mở lại hồ sơ, điều khoản tiếp nhận bổ sung hoặc đợt xét khác cho phép. Khi chuyển sang đợt khác, phải đánh giá lại hiệu lực theo mốc của đợt đó; NN-209 đã hết hiệu lực sau ngày 01/07 nếu không có điều khoản bảo lưu.

Nếu cơ sở cho mở lại đợt và điều chỉnh ngày chốt, phải lưu căn cứ, phiên bản đối chiếu mới và các trường hợp bị ảnh hưởng. Không lùi ngày xác minh để hồ sơ trông như đã hoàn tất đúng hạn.

</details>

### 8.4. Hồ sơ đầu ra hoàn chỉnh và lý do thiết kế

Sản phẩm của lần đối chiếu là **phiếu DC-SV22017-01**, không phải quyết định tốt nghiệp. Phiếu cần đủ thông tin để một cán bộ khác tái lập kết luận mà không phải dùng dữ liệu hiện tại thay dữ liệu đã chốt:

| Trường của phiếu | Giá trị trong ví dụ |
|---|---|
| Cơ sở / người học | Minh Lộ / SV22017 |
| Chương trình / bộ chuẩn | CNTT-K22-v2 / CDR-CNTT-K22-v2 |
| Chính sách / danh mục tương đương | QD-MC-2025.2 / DM-NN-2025.2 |
| Đợt / hạn tiếp nhận / ngày chốt | TN-2026-07 / hết 30/06/2026 / 01/07/2026 theo giờ cơ sở |
| Phiên bản đối chiếu / nguồn | DC-SV22017-01 v1 / ảnh chụp hồ sơ của đợt tại ngày chốt |
| NL-01 | CHỜ XỬ LÝ; DA-01; lý do RESULT_APPEAL_PENDING; liên kết PK-01 |
| NL-02 | CHỜ XỬ LÝ; NN-104 bị loại do hết hiệu lực, NN-209 chờ xác minh; lý do EVIDENCE_VERIFICATION_PENDING |
| NL-03 | ĐẠT bằng SO-07, 76/100; CN-03 không được dùng do thiếu ánh xạ NL-03 |
| Kết luận nhóm / giới hạn | Chưa đủ căn cứ kết luận đủ nhóm chuẩn; chưa đánh giá tín chỉ, học phí hoặc toàn bộ điều kiện tốt nghiệp |
| Việc cần xử lý | Bộ phận khảo thí theo dõi PK-01; bộ phận xác minh chứng chỉ hoàn tất NN-209 và chuyển kết quả cho đơn vị quản lý đợt |
| Điều kiện chạy lại | Có kết quả phúc khảo hoặc xác minh mới và có căn cứ tiếp nhận bổ sung/mở lại; tạo v2, không ghi đè v1 |

Ba lựa chọn thiết kế quan trọng:

1. **Lưu kết quả từng chuẩn cùng ứng viên bị loại.** NL-03 vẫn đạt bằng SO-07 dù CN-03 không dùng được; nếu chỉ lưu một cờ chung cho tất cả minh chứng, hồ sơ có thể bị loại nhầm.
2. **Tách ngày tiếp nhận, ngày xác minh và ngày hết hiệu lực.** NN-209 nộp đúng hạn và còn hiệu lực trong ngày chốt nhưng vẫn thiếu xác minh. Việc xác minh ngày 02/07 không được biến thành sự kiện đã xảy ra ngày 01/07.
3. **Tách kết luận nhóm chuẩn khỏi kết luận tốt nghiệp và khóa phiên bản nguồn.** Phiếu chỉ chịu trách nhiệm về NL-01 đến NL-03. Khi điểm hoặc chứng chỉ thay đổi, liên kết v1 với lần chạy lại giúp giải thích cả kết quả cũ lẫn mới.

Nhánh ngoại lệ phải được nghiệm thu bằng quy tắc đầu-cuối sau:

| Given | When | Then |
|---|---|---|
| Phiếu v1 đang dùng DA-01; PK-01 chưa đóng | Cán bộ yêu cầu chốt nhóm là đủ chuẩn | Từ chối chốt, chỉ ra NL-01 và NL-02 đang chờ; không tự loại NL-03 đã đạt |
| NN-209 được xác minh ngày 02/07, không có điều khoản bổ sung hoặc quyết định mở lại | Người xử lý chạy lại hồ sơ ngày chốt 01/07 | Không tự chuyển NL-02 thành ĐẠT; giữ sự kiện xác minh đúng ngày và chuyển đến quy trình được phép |
| Đợt được mở lại theo quyết định hợp lệ, mốc mới sau 01/07 và không có bảo lưu | Người xử lý xét lại NN-209 | Đánh giá lại thời gian, ghi ứng viên đã hết hiệu lực; lưu v2 cùng căn cứ và không sửa v1 |
| Trước lúc xác nhận, SO-07 bị điều chỉnh sang phiên bản khác | Người xử lý xác nhận phiếu đang mở | Chặn xác nhận bằng kết quả cũ, đối chiếu lại phiên bản mới và trình đúng thẩm quyền |

## 9. Các biến động cần kiểm soát

### 9.1. Học lại và nhiều lần thi

Lần đăng ký học lại tạo một ngữ cảnh kết quả mới. Cần biết kết quả nào được phép dùng để chứng minh chuẩn: lần mới nhất, lần đạt hoặc cách khác do cơ sở quy định. Không tự áp dụng quy tắc chọn điểm của bảng điểm sang chuẩn đầu ra nếu hai chính sách khác nhau.

Một lần thi bị hủy hoặc kết quả chưa công bố không được coi như một minh chứng chính thức chỉ vì có điểm trong hệ thống.

### 9.2. Phúc khảo sau khi đã lập danh sách

Kết quả phúc khảo có thể thay đổi mức đạt, trạng thái chính thức hoặc thời điểm có căn cứ kết luận. Hệ thống phải truy ra các hồ sơ xét đã dùng kết quả cũ và chuyển chúng đến đúng bước xem xét.

Nếu quyết định tốt nghiệp đã ban hành, không tự sửa trạng thái tốt nghiệp. Việc điều chỉnh thuộc quy trình và thẩm quyền riêng của cơ sở; hệ thống cần cảnh báo, giữ lịch sử và ghi nhận quyết định xử lý.

### 9.3. Công nhận tín chỉ và chuyển chương trình

Phải đối chiếu phạm vi công nhận với chương trình đích. Một học phần đã được công nhận trong chương trình cũ có thể chỉ đáp ứng tín chỉ tự chọn, chưa đáp ứng minh chứng của chuẩn chuyên môn trong chương trình mới.

Cần lưu liên kết từ quyết định công nhận đến chuẩn và phiên bản chương trình, thay vì đánh dấu chung “đã học môn tương đương”.

### 9.4. Đăng ký, danh sách chờ và tranh suất cuối

Các trạng thái này quyết định sinh viên có được học một lớp học phần hay chưa, không chứng minh sinh viên đạt chuẩn.

- Đang ở danh sách chờ không phải đã đăng ký thành công.
- Giành được suất cuối không phải hoàn thành học phần.
- Đã đăng ký hợp lệ, không trùng lịch và thỏa điều kiện tiên quyết chỉ là điều kiện tham gia học.
- Hoàn thành một lớp học phần vẫn cần kết quả và ánh xạ hợp lệ để chứng minh chuẩn.

Khi truy vết một minh chứng từ học tập, chương trình áp dụng cho khóa phải được dùng để kiểm tra điều kiện tiên quyết và phạm vi công nhận; dữ liệu lớp học phần, lịch học và đăng ký phản ánh việc tổ chức học. Không sửa ngược lịch sử đăng ký để hợp thức hóa một minh chứng. Nếu phát hiện đăng ký sai điều kiện, cần chuyển xử lý theo chính sách của cơ sở, không tự quyết định rằng mọi kết quả sau đó đều vô hiệu.

### 9.5. Thu hồi minh chứng và thay đổi danh mục

Phải phân biệt:

- Quy định mới chỉ áp dụng cho tương lai.
- Quyết định không chấp nhận một loại minh chứng từ mốc xác định.
- Thu hồi một minh chứng cụ thể do không xác thực.
- Điều chỉnh hồi tố theo quyết định có thẩm quyền.

Chúng không có cùng tác động đến hồ sơ đã chốt. Không dùng danh mục “mới nhất” để tính lại toàn bộ lịch sử mà bỏ qua điều khoản chuyển tiếp.

## 10. Dữ liệu cần lưu để giải trình và vận hành

Một dòng kết quả đối chiếu nên truy vết được:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Phạm vi | Sinh viên, cơ sở, chương trình/khóa, đợt xét |
| Quy tắc | Bộ chuẩn, phiên bản chính sách, điều khoản và phương án đã dùng |
| Minh chứng | Mã minh chứng, phiên bản dữ liệu, nguồn, mức đạt, trạng thái xác minh |
| Thời gian | Ngày cấp/thi, ngày hết hiệu lực, ngày tiếp nhận/xác minh, mốc đối chiếu |
| Kết luận | Trạng thái, mã lý do, điều kiện chưa đáp ứng |
| Trách nhiệm | Đơn vị hoặc người xác minh, người phê duyệt, thời điểm xử lý |
| Lịch sử | Lần đối chiếu trước, nguyên nhân chạy lại, quyết định mở lại hoặc thay thế |

Không chỉ lưu đường dẫn tệp có thể bị thay nội dung. Cần giữ phiên bản dữ liệu đã sử dụng và lịch sử hiệu chỉnh phù hợp với chính sách lưu trữ của cơ sở.

Phân quyền theo vai trò: người tiếp nhận có thể tải hồ sơ; người xác minh ghi kết quả kiểm tra; người có thẩm quyền quyết định công nhận hoặc chốt kết quả. Việc xem chứng chỉ và thông tin định danh phải giới hạn cho người cần xử lý. Danh sách công khai không nên kèm ảnh chứng chỉ hoặc dữ liệu định danh không cần thiết.

## 11. Tình huống nghiệm thu nghiệp vụ

Các tình huống dưới đây dùng để kiểm tra quy tắc đã được diễn đạt đủ rõ, không phải một quy định học vụ độc lập:

| Tình huống | Kết quả mong đợi cần làm rõ |
|---|---|
| Chứng chỉ hết hiệu lực đúng ngày chốt | Dùng quy tắc biên đã công bố; không so sánh ngày theo mặc định kỹ thuật |
| Ngày hết hiệu lực trống | Phân biệt loại không thời hạn với dữ liệu thiếu |
| Hai minh chứng, một hết hạn và một hợp lệ | Dùng phương án hợp lệ nếu chính sách cho phép; không thất bại vì ứng viên cũ |
| Minh chứng đúng mức nhưng chưa xác minh | Không cho đạt chỉ từ tệp tải lên |
| Minh chứng thật nhưng không đủ mức | CHƯA ĐẠT, không gộp với “không xác thực” |
| Có quyết định công nhận tín chỉ, thiếu ánh xạ chuẩn | Không suy ra đạt chuẩn đầu ra |
| Điểm học phần đạt, tiêu chí bắt buộc dưới ngưỡng | Đối chiếu theo cấu trúc chuẩn, không chỉ điểm tổng kết |
| Phúc khảo làm thay đổi kết quả đã dùng | Tìm hồ sơ bị ảnh hưởng và tạo lần đánh giá lại theo thẩm quyền |
| Chương trình của sinh viên đổi sau chuyển ngành | Chọn bộ chuẩn đích theo quyết định chuyển tiếp |
| Danh mục tương đương đổi phiên bản | Giữ kết quả cũ có thể giải trình, chỉ tính lại theo phạm vi cho phép |
| Hai cán bộ cùng cập nhật hồ sơ | Không chốt bằng dữ liệu đã bị thay đổi mà không phát hiện; yêu cầu đối chiếu lại phiên bản mới |
| Đợt xét mở lại sau hạn | Lưu căn cứ và mốc mới; đánh giá lại các điều kiện thời gian chịu ảnh hưởng |

Một yêu cầu quan trọng: ngay trước khi chốt, hệ thống phải kiểm tra xem điểm, tình trạng phúc khảo, quyết định công nhận hoặc trạng thái thu hồi có thay đổi kể từ lần đối chiếu hay không. Nếu thay đổi, kết quả cũ cần được đánh giá lại; không chốt dựa trên màn hình đã mở từ trước.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Có tệp chứng chỉ là đánh dấu chuẩn ĐẠT | Đồng nhất tài liệu tải lên với kết quả xác minh; tệp sai người hoặc chưa được chấp nhận vẫn lọt danh sách | Lưu riêng nguồn, chủ thể, loại, mức và trạng thái xác minh; chỉ chọn minh chứng khi mọi điều kiện của phương án cùng đạt |
| Lấy chứng chỉ mới nhất và bỏ qua ứng viên cũ | Sắp xếp theo ngày cấp thay cho quy tắc chấp nhận; bản mới có thể sai loại trong khi bản cũ còn hợp lệ | Kiểm tra toàn bộ ứng viên phù hợp trước, sau đó chọn theo quy tắc được cơ sở phê duyệt và lưu lý do chọn/loại |
| So hiệu lực với ngày nộp dù chính sách yêu cầu ngày chốt | Dùng nhầm mốc khiến minh chứng đã hết hiệu lực lúc xét vẫn được chấp nhận | Tách trường ngày nộp, ngày xác minh và mốc kiểm tra hiệu lực; viết ca thử trước, đúng và sau ngày hết hiệu lực |
| Ngày hết hạn trống luôn được hiểu là vô thời hạn | Không phân biệt dữ liệu thiếu với loại không thời hạn; hồ sơ chưa đủ căn cứ lại thành ĐẠT | Chỉ dùng nhánh không thời hạn khi có quy tắc áp dụng rõ; còn lại yêu cầu bổ sung/xác minh và ghi trạng thái đúng quy trình |
| Công nhận 3 tín chỉ tin học được dùng ngay cho chuẩn năng lực số | Thiếu ánh xạ phạm vi công nhận; hoàn thành khối lượng học bị nhầm với đạt năng lực | Kiểm tra quyết định có bao phủ đúng mã chuẩn và phiên bản chương trình không; nếu không, tìm nguồn đánh giá hoặc quyết định khác hợp lệ |
| Xác minh muộn rồi sửa lại ngày xác minh hoặc ghi đè phiếu cũ | Muốn hợp thức hóa đợt đã chốt làm mất sự thật lịch sử và không giải trình được khiếu nại | Giữ ngày sự kiện thực, dùng quy trình bổ sung/mở lại được phép, tạo phiên bản phiếu mới liên kết phiếu trước |
| Phiếu cũ vẫn được chốt khi điểm, phúc khảo hoặc thu hồi đã thay đổi | Không kiểm tra phiên bản tại bước xác nhận; kết quả trên màn hình không còn đáng tin | Đối chiếu lại phiên bản nguồn ngay trước xác nhận; nếu thay đổi thì chặn, đánh giá lại và lưu kết luận mới theo thẩm quyền |

## Bài thực hành

Các tình huống dưới đây **độc lập**, dùng chính sách giả định nêu trong từng bài. Không cộng dồn dữ kiện hoặc mang thời hạn của cơ sở Minh Lộ sang các bài này.

### Bài 1. Chọn minh chứng ở biên ngày hết hiệu lực

Cơ sở An Hòa xét chuẩn NN-K23 cho sinh viên AH2308 thuộc CT-K23-v1, chốt ngày 30/09/2026 theo giờ cơ sở. Quy tắc NN-2026.1 chấp nhận chứng chỉ loại L1 mức từ B1, đã xác minh trước hoặc trong ngày chốt, chưa bị thu hồi, còn hiệu lực **đến hết ngày ghi trên chứng chỉ**. Tất cả hồ sơ đã tiếp nhận đúng hạn, thuộc đúng sinh viên và nguồn cấp được chấp nhận.

| Minh chứng | Loại / mức | Đã xác minh | Hết hiệu lực | Thu hồi |
|---|---|---|---|---|
| AH-E1 | L1 / B2 | 20/09/2026 | 29/09/2026 | Không |
| AH-E2 | L1 / B1 | 29/09/2026 | 30/09/2026 | Không |
| AH-E3 | L2 / B2 | 25/09/2026 | 31/12/2026 | Không |

**Đầu ra:** lập bảng chọn/loại từng minh chứng với lý do, kết luận riêng NN-K23, và viết một tiêu chí Given–When–Then cho trường hợp ngày chốt chuyển sang 01/10/2026 mà không có bảo lưu. Không kết luận tốt nghiệp toàn bộ.

### Bài 2. Phân loại ba hồ sơ có ngày hết hiệu lực trống

Cơ sở Bình Minh xét NL-SO cho ba sinh viên độc lập, cùng thuộc BM-K24-v1, chốt ngày 15/10/2026. Quy tắc SO-2026.2 chấp nhận đánh giá nội bộ chính thức từ 70/100 và xác nhận loại đó không thời hạn; hoặc chứng chỉ S1 từ 70/100 đã xác minh, có ngày hết hiệu lực và còn hiệu lực tại ngày chốt. Hồ sơ thiếu dữ liệu đang trong quy trình bổ sung đã được tiếp nhận hợp lệ phải để CHỜ XỬ LÝ. Không có minh chứng thay thế.

| Người học / minh chứng | Dữ liệu tại ngày chốt |
|---|---|
| BM01 / SO-A | Đánh giá nội bộ 75/100 đã công bố chính thức; đúng người; loại không thời hạn được cấu hình đúng |
| BM02 / SO-B | Chứng chỉ S1 80/100 đã xác minh chủ thể và điểm; thiếu ngày hết hiệu lực, yêu cầu bổ sung đang mở |
| BM03 / SO-C | Chứng chỉ S1 85/100 đã tiếp nhận, chưa xác minh nguồn và ngày hết hiệu lực, hồ sơ xác minh đang mở |

**Đầu ra:** kết luận NL-SO cho từng sinh viên, dữ liệu/căn cứ còn thiếu và hành động tiếp theo. Giải thích vì sao không được dùng cùng một quy tắc cho mọi ô ngày trống.

### Bài 3. Công nhận tín chỉ, chuyển chương trình và phúc khảo

Sinh viên CP2406 của cơ sở Cẩm Phong đã có quyết định áp dụng CT-K24-v2. Đợt CP-2026-11 chốt ngày 01/11/2026; chuẩn PM-02 của v2 bắt buộc mức điểm tổng từ 5,0/10 **và** tiêu chí trình bày từ 5,0/10. Có thể dùng quyết định công nhận nếu nêu rõ PM-02/v2. Quy tắc CP-MC-2026.1 yêu cầu để CHỜ XỬ LÝ khi kết quả có yêu cầu phúc khảo đang mở, kể cả điểm hiện tại dưới ngưỡng; không còn quy trình chờ và không phương án đạt thì CHƯA ĐẠT.

- R1: quyết định công nhận 3 tín chỉ của học phần PM301, không nêu chuẩn và không có ánh xạ bổ sung.
- R2: quyết định công nhận PM-02 nhưng chỉ cho CT-K24-v1; quyết định chuyển chương trình không bảo lưu nó sang v2.
- D3: kết quả đồ án học phần PM401, lớp PM401-02 kỳ HK1-2026, lần đăng ký DK-CP-02, lần đánh giá DG-01; đã công bố tổng điểm 6,0, tiêu chí trình bày 4,5; phúc khảo PK-CP-03 đang mở. Đây là nguồn nội bộ đúng phạm vi PM-02/v2, không bị hủy.

Các hồ sơ đúng người, đúng nguồn, đúng hạn; không có minh chứng khác.

**Đầu ra:** giải thích khả năng sử dụng R1, R2, D3; kết luận chuẩn tại ngày chốt; nêu kết luận ở lần xét mới được phép sau khi phúc khảo đóng mà điểm vẫn giữ nguyên. Chỉ rõ quan hệ với học phần, lớp và lần đánh giá cần lưu để truy vết.

### Bài 4. Chặn chốt khi minh chứng bị thu hồi

Cơ sở Đại Lâm xét DL2509 theo DL-K25-v1, bộ chuẩn DL-CDR-v1, chính sách DL-MC-2026.3 cho đợt DL-2026-12 chốt ngày 01/12/2026. Tại lần đối chiếu DC-DL-01 v1, NL-A đạt bằng A-11 phiên bản 2 và NL-B đạt bằng B-12 phiên bản 7; cả hai đúng loại, đủ mức, chính thức, còn hiệu lực và đã xác minh. Không có nguồn thay thế. Hệ thống chuẩn bị xác nhận nhóm chuẩn vào ngày 02/12/2026; trước thao tác đó, nguồn có thẩm quyền đã phát hành B-12 phiên bản 8 với quyết định thu hồi hiệu lực từ 01/12/2026, xác định B-12 không được dùng cho đợt này. Chính sách yêu cầu kiểm tra phiên bản trước xác nhận, giữ lịch sử và đánh giá lại khi có thu hồi.

**Đầu ra:** viết ít nhất ba tiêu chí Given–When–Then, một dòng kết quả cho NL-B sau đánh giá lại, và danh sách tối thiểu sáu trường cần lưu trong phiếu mới. Giải thích xử lý yêu cầu xác nhận lại từ màn hình vẫn đang mở v1 và phạm vi kết luận được phép phát hành.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án Bài 1–4</summary>

**Bài 1:** AH-E1 bị loại vì đã hết hiệu lực trước 30/09; AH-E2 được chọn vì đúng loại L1, đạt B1, đã xác minh và quy tắc tính cả ngày cuối; AH-E3 bị loại vì L2 không nằm trong loại được chấp nhận dù mức B2 và hạn dài hơn. NN-K23 ĐẠT bằng AH-E2 tại mốc đã nêu. Given ngày chốt là 01/10 và bộ ứng viên không đổi, không có bảo lưu; When đối chiếu lại NN-K23; Then CHƯA ĐẠT vì E1/E2 đều hết hiệu lực, E3 sai loại và không có hồ sơ chờ. Chỉ kết luận chuẩn này, chưa có dữ kiện để xét các điều kiện tốt nghiệp khác.

**Bài 2:** BM01 ĐẠT bằng SO-A vì đánh giá nội bộ chính thức 75 ≥ 70, đúng loại không thời hạn. BM02 CHỜ XỬ LÝ vì chưa có ngày hết hiệu lực để kiểm tra, dù đã xác minh chủ thể và điểm; đơn vị tiếp nhận phải hoàn tất yêu cầu bổ sung rồi đối chiếu mốc 15/10. BM03 CHỜ XỬ LÝ vì nguồn và hiệu lực chưa được xác minh; bộ phận xác minh cần ghi kết quả cùng ngày sự kiện thực. Không suy ô trống của B/C thành không thời hạn, cũng không suy ngay thành hết hạn. Căn cứ riêng của loại A làm nó khác B/C; mọi kết luận chỉ thuộc NL-SO của từng người.

**Bài 3:** R1 không đủ phạm vi chứng minh PM-02, vì công nhận khối lượng tín chỉ chưa xác nhận năng lực. R2 chỉ bao phủ v1 nên không được dùng cho v2 nếu thiếu bảo lưu/ánh xạ đúng thẩm quyền. D3 là ứng viên đúng phạm vi nhưng tiêu chí trình bày chưa đạt và phúc khảo đang mở. Theo quy tắc đã cho, PM-02 CHỜ XỬ LÝ tại ngày chốt, không chọn điểm tổng 6,0 để bỏ qua ngưỡng thành phần. Trong lần xét mới được phép, nếu phúc khảo đóng giữ nguyên 4,5 và không thêm phương án khác thì PM-02 CHƯA ĐẠT. Cần nối PM401 → lớp PM401-02/HK1-2026 → DK-CP-02 → DG-01 → PK-CP-03 cùng phiên bản kết quả, không dùng mã học phần thay cho định danh lần đánh giá.

**Bài 4:** Có thể nghiệm thu bằng ba tiêu chí sau:

| Given | When | Then |
|---|---|---|
| Màn hình dùng DC-DL-01 v1 và B-12 v7, nguồn đã là v8 | Cán bộ xác nhận | Chặn xác nhận kết quả cũ, thông báo có thu hồi và yêu cầu đối chiếu lại |
| B-12 v8 bị thu hồi cho mốc 01/12, không có nguồn thay thế hoặc quy trình chờ | Hệ thống đánh giá lại theo DL-MC-2026.3 | NL-B CHƯA ĐẠT, lý do minh chứng bị thu hồi; NL-A vẫn lưu kết quả từ A-11 nếu nguồn đó không đổi |
| Phiếu mới đã phản ánh quyết định thu hồi, người xử lý mở lại phiếu v1 | Người đó gửi yêu cầu xác nhận v1 lần nữa | Không xác nhận phiếu lỗi thời; dẫn đến phiên bản mới và giữ v1 để giải trình |

Dòng NL-B phải lưu CHƯA ĐẠT, B-12 v8, mã quyết định thu hồi của nguồn, mốc hiệu lực 01/12, mã lý do nghiệp vụ như EVIDENCE_REVOKED và liên kết v1. Phiếu mới tối thiểu có sinh viên, chương trình, bộ chuẩn, chính sách, mã đợt/mốc chốt, mã phiên bản phiếu, phiên bản A-11/B-12, căn cứ thu hồi, kết quả từng chuẩn, người xử lý và quan hệ thay thế. Mã quyết định thực phải lấy từ nguồn, không tự đặt để điền hồ sơ. Kết luận nhóm là chưa đủ chuẩn vì NL-B chưa đạt, không phải tuyên bố sinh viên bị hủy tốt nghiệp hoặc không đạt các điều kiện chưa được xét.

</details>

## Câu hỏi tự kiểm tra

1. Trạng thái “đã xác minh” của minh chứng khác trạng thái “đạt chuẩn” ở điểm nào?
2. Vì sao cùng một sinh viên và cùng một chứng chỉ có thể cho kết quả khác nhau ở hai đợt xét?
3. Cần lưu gì để phân biệt quan hệ “một trong các phương án” với “đủ mọi điều kiện của một phương án”?
4. Vì sao thiếu phiên bản bộ chuẩn không được kết luận thành sinh viên CHƯA ĐẠT?
5. Điều gì xảy ra khi chứng chỉ bị thu hồi sau lúc lập phiếu nhưng trước lúc xác nhận?
6. Một quyết định công nhận tín chỉ cần thêm căn cứ gì nếu muốn dùng để chứng minh chuẩn đầu ra của chương trình đích?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Xem đáp án Câu 1–6</summary>

1. Đã xác minh nói về thông tin và nguồn theo quy trình xác minh; đạt chuẩn còn đòi đúng loại, mức, phạm vi và thời điểm của phương án. Vì vậy chứng chỉ thật nhưng dưới ngưỡng vẫn không tạo kết quả đạt.
2. Mốc thời gian, chính sách áp dụng hoặc trạng thái nguồn có thể đổi. Phải giải thích bằng ngữ cảnh từng đợt; chỉ khác ngày chạy hệ thống mà mọi ngữ cảnh không đổi thì không tự ý tạo kết luận khác.
3. Lưu danh sách các phương án thay thế và tập điều kiện bắt buộc trong từng phương án, kèm phiên bản quy tắc. Đạt một phương án đầy đủ là đủ cho chuẩn đó, còn đạt rời rạc mỗi điều kiện ở các phương án không cho phép trộn thì không đủ.
4. Chưa biết quy tắc để đánh giá là LỖI CẤU HÌNH, không phải có căn cứ rằng sinh viên thiếu năng lực. Đơn vị quản lý bộ chuẩn phải giải quyết phạm vi/phiên bản rồi mới đối chiếu.
5. Chặn sử dụng phiếu lỗi thời và đánh giá tác động theo hiệu lực của quyết định thu hồi, phạm vi đợt và chính sách. Không xóa lịch sử, không mặc định mọi quyết định thu hồi đều có cùng phạm vi hồi tố.
6. Cần điều khoản hoặc ánh xạ được phê duyệt bao phủ mã chuẩn, phiên bản chương trình đích và các điều kiện cần thiết, cùng thẩm quyền/hiệu lực của quyết định. Số tín chỉ hoặc tên môn tương tự chưa chứng minh phạm vi đó.

</details>

## Checklist nghiệm thu

- [ ] Xác định duy nhất sinh viên, cơ sở, chương trình theo khóa và bộ chuẩn áp dụng, kể cả quyết định chuyển chương trình.
- [ ] Ghi mã phiên bản chính sách, danh mục tương đương, phạm vi áp dụng và căn cứ cho chuẩn không áp dụng.
- [ ] Phân biệt các phương án thay thế với các điều kiện phải cùng đạt trong từng phương án.
- [ ] Kiểm tra độc lập đúng người, đúng nguồn, đúng loại, đủ mức, trạng thái chính thức/xác minh và thu hồi.
- [ ] Tách hạn tiếp nhận, ngày xác minh, ngày hết hiệu lực và mốc đánh giá; có ca thử trước/đúng/sau ngày cuối.
- [ ] Phân biệt loại không thời hạn với minh chứng thiếu ngày hết hiệu lực hoặc chưa xác minh.
- [ ] Lưu ứng viên được chọn, ứng viên bị loại, mã lý do và nguồn quyết định cho từng chuẩn.
- [ ] Có quy tắc xử lý phúc khảo, học lại, công nhận tín chỉ và phạm vi chuyển chương trình mà không sửa ngược lịch sử đăng ký.
- [ ] Kiểm tra phiên bản nguồn trước xác nhận; chặn phiếu lỗi thời khi điểm hoặc trạng thái minh chứng thay đổi.
- [ ] Chỉ phát hành kết luận trong phạm vi nhóm chuẩn được xét, bảo vệ dữ liệu minh chứng và lưu lần chạy lại cùng căn cứ/thẩm quyền.

## Kết luận

Đối chiếu chuẩn đầu ra là việc nối **đúng sinh viên và chương trình theo khóa** với **đúng bộ chuẩn, đúng chính sách của cơ sở và đúng minh chứng tại mốc xét**.

Một kết quả đáng tin cậy không chỉ nói “đạt” hay “không đạt”. Nó phải giải thích được chuẩn nào, dùng minh chứng nào, vì sao minh chứng được chấp nhận, hiệu lực được xét ở đâu và còn việc gì đang chờ xử lý. Khi có thay đổi, cơ sở phải giữ được lịch sử kết luận và căn cứ điều chỉnh, thay vì làm cho dữ liệu hiện tại xóa mất sự thật của đợt xét trước.

## Tài liệu tham khảo

1. **European Commission, ECTS Users’ Guide 2015**: tra các phần về chuẩn đầu ra, đánh giá, trao tín chỉ và công nhận để phân biệt tích lũy khối lượng với minh chứng kết quả học tập. [Ấn phẩm chính thức của EU](https://op.europa.eu/en/publication-detail/-/publication/da7467e6-8450-11e5-b8b7-01aa75ed71a1).
2. **Europass, European Learning Model for Stakeholders**: tra quan hệ giữa thành tích học tập, hoạt động, đánh giá và chuẩn đầu ra khi thiết kế liên kết từ minh chứng đến năng lực cần chứng minh. [Tài liệu chính thức của Europass](https://europass.europa.eu/en/european-learning-model-stakeholders).
3. **W3C, Verifiable Credentials Data Model v2.0, mục 4.9 Validity Period, 4.10 Status và 5.6 Evidence**: tra cách tách thời hạn, trạng thái và bằng chứng trong hồ sơ chứng nhận số; không dùng kiểm tra kỹ thuật của chứng nhận để thay cho quyết định chấp nhận học vụ. [Đặc tả W3C](https://www.w3.org/TR/vc-data-model-2.0/).

Các nguồn trên là tài liệu đối chiếu mô hình và nguyên tắc, không đặt ra hạn chứng chỉ hay điều kiện tốt nghiệp chung cho Việt Nam. Khi triển khai, phải lấy quy chế, bộ chuẩn, danh mục minh chứng và phiên bản chính sách thực sự áp dụng tại cơ sở, chương trình và đợt xét; mọi ngưỡng, mã và thời hạn trong các ví dụ của bài đều là giả định.


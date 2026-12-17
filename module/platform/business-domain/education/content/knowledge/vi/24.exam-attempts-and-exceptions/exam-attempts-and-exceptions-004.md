# Hoãn thi và chuyển nghĩa vụ sang đợt thi sau

> **Trọng tâm bài học:** Phân tích việc chuyển một nghĩa vụ đánh giá được hoãn sang cơ hội thi phù hợp mà vẫn truy về đúng lần đăng ký nguồn. **Nguyên tắc cốt lõi:** Duyệt hoãn, cấp chỗ thi và công nhận kết quả là ba quyết định khác nhau; mỗi quyết định phải có căn cứ của đúng cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách.

## Mục tiêu học tập

- Phân biệt nghĩa vụ thi, hồ sơ lần thi và lượt thi đã tiêu hao với học phần, lớp học phần, kỳ học và lần đăng ký.
- Xác định phạm vi bảo lưu điểm, điều kiện dự thi, thời hạn và phiên bản chính sách của một quyết định hoãn.
- Thiết kế chuỗi trạng thái từ tiếp nhận yêu cầu đến phân bổ ca đích, ghi điểm và đóng nghĩa vụ có căn cứ.
- Kiểm chứng ca đích theo chương trình của khóa, tính tương thích đánh giá, trùng lịch, sức chứa và danh sách chờ.
- Xử lý ca bị hủy, hết hạn, học lại, phúc khảo hoặc công nhận tín chỉ mà không tạo trùng quyền dự thi.
- Tính điểm tổng hợp về đúng lần đăng ký nguồn và viết tiêu chí nghiệm thu cho các nhánh bình thường, ngoại lệ.

## 1. Hoãn thi giải quyết điều gì?

Hoãn thi là một ngoại lệ học vụ: người học chưa thực hiện một nghĩa vụ đánh giá theo lịch đã được giao và được xem xét thực hiện nghĩa vụ đó ở một cơ hội phù hợp sau này. Hoãn thi không mặc nhiên là miễn thi, thi lại, học lại hay đăng ký lại học phần.

Điểm khó không chỉ nằm ở việc duyệt đơn. Sau khi chấp thuận, cơ sở đào tạo phải còn trả lời được:

- Người học đang nợ thành phần đánh giá nào, của lần đăng ký nào?
- Lịch cũ được xử lý thế nào để không ghi nhận nhầm là vắng thi?
- Đợt sau có phù hợp về nội dung, điều kiện dự thi, sức chứa và thời hạn hay không?
- Kết quả quá trình, số lượt thi được phép và học phí nào được giữ nguyên?
- Nếu chưa có đợt thi phù hợp, ai chịu trách nhiệm theo dõi nghĩa vụ còn mở?
- Khi kết quả đến ở kỳ học sau, kết quả đó thuộc hồ sơ học tập nào?

Mục tiêu phân tích là bảo toàn chuỗi nghĩa vụ và quyền lợi có căn cứ, đồng thời không tạo thêm quyền dự thi ngoài chính sách.

> Các tên cơ sở đào tạo, mã hồ sơ, thời hạn và quy tắc trong tình huống dưới đây đều là dữ liệu giả định để học phân tích nghiệp vụ. Khi triển khai thực tế, phải thay bằng chính sách của đúng cơ sở đào tạo, chương trình, khóa và phiên bản có hiệu lực. Không có một quy tắc hoãn thi chung áp dụng cho mọi trường.

## 2. Những khái niệm phải tách riêng

| Khái niệm | Ý nghĩa trong nghiệp vụ | Không được đồng nhất với |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục đào tạo, ví dụ Cấu trúc dữ liệu | Một lớp được mở hoặc một lần người học học môn đó |
| Lớp học phần | Lớp triển khai học phần cho một nhóm người học, có lịch và giảng viên | Đợt thi hoặc lần thi cá nhân |
| Kỳ học | Khoảng tổ chức hoạt động học tập, đánh giá | Nguồn sở hữu của mọi kết quả phát sinh trong khoảng đó |
| Lần đăng ký học phần | Việc một người học đăng ký một học phần trong một bối cảnh cụ thể | Tất cả các lần học cùng mã học phần |
| Thành phần đánh giá | Phần phải hoàn thành, như thi cuối kỳ hoặc thực hành | Toàn bộ điểm học phần |
| Đợt thi, ca thi | Cơ hội tổ chức đánh giá và lịch thực hiện cụ thể | Lần thi của từng người học |
| Hồ sơ lần thi | Hồ sơ cá nhân gắn người học với một cơ hội đánh giá, có trạng thái và kết quả | Số lượt thi đã tiêu hao theo chính sách |
| Nghĩa vụ thi | Thành phần đánh giá còn phải thực hiện, có nguồn gốc, hạn và điều kiện | Một chỗ ngồi đã được bảo đảm |
| Yêu cầu hoãn thi | Đề nghị xem xét thay đổi thời điểm thực hiện nghĩa vụ | Quyết định đã được chấp thuận |

Trong một hệ thống, hồ sơ lần thi có thể được tạo từ lúc phân ca. Vì vậy, có mã lần thi không có nghĩa là người học đã sử dụng một lượt thi. Chỉ số lượt đã sử dụng phải được xác định từ trạng thái và quy tắc đếm của chính sách.

Một lần đăng ký có thể phát sinh nhiều hồ sơ lần thi. Một đợt thi có thể phục vụ người học từ nhiều lớp học phần hoặc nhiều kỳ học, nếu cơ sở đào tạo cho phép. Ngược lại, hai người cùng dự một ca không nhất thiết có cùng loại quyền dự thi: một người thi lần đầu, người khác thực hiện nghĩa vụ được hoãn.

### 2.1. Phân biệt với các tình huống gần giống

| Tình huống | Bản chất cần xác minh |
|---|---|
| Hoãn thi được duyệt | Chuyển thời điểm thực hiện một nghĩa vụ còn hợp lệ |
| Vắng thi chưa được duyệt | Một sự kiện vắng mặt cần xử lý; chưa đủ căn cứ coi là hoãn hợp lệ |
| Thi lại sau kết quả không đạt | Cơ hội khác sau một kết quả đã được xác lập, theo quy định thi lại |
| Học lại | Một lần học hoặc đăng ký mới, thường có yêu cầu học tập và đánh giá riêng |
| Đổi ca trong cùng đợt | Điều chỉnh lịch; có thể không phải hoãn sang đợt khác |
| Miễn thi, công nhận tín chỉ | Thay đổi hoặc chấm dứt nghĩa vụ theo một quyết định khác, không phải dời lịch |
| Cơ sở đào tạo hủy ca thi | Sự cố tổ chức; không tự động được quy thành lỗi hay đơn hoãn của người học |

Tên gọi trên màn hình không đủ để kết luận bản chất. Cần kiểm tra đối tượng, nguyên nhân, quyền được giữ và nghĩa vụ phát sinh sau quyết định.

## 3. Gắn quyết định với đúng chính sách và chương trình

Một điều kiện như “được thi ở đợt kế tiếp” chưa đủ để thực hiện. Đợt kế tiếp theo lịch có thể không đánh giá đúng nội dung hoặc không còn phù hợp với chương trình của người học.

Mỗi hồ sơ cần xác định tối thiểu:

- Cơ sở đào tạo và đơn vị có thẩm quyền quyết định.
- Trình độ, hình thức đào tạo và phạm vi người học được áp dụng.
- Khóa tuyển sinh, chương trình áp dụng cho khóa và phiên bản chương trình.
- Lần đăng ký nguồn, lớp học phần nguồn và kỳ học nguồn.
- Mã học phần, đề cương hoặc phương án đánh giá áp dụng.
- Mã chính sách hoãn thi, phiên bản, thời điểm hiệu lực và điều khoản chuyển tiếp.
- Chính sách liên quan: điều kiện dự thi, bảo lưu điểm thành phần, số lượt thi, học phí, học vụ và xét tốt nghiệp.

Không tự chọn phiên bản chính sách theo ngày duyệt đơn. Cơ sở đào tạo có thể quy định căn cứ là ngày đăng ký học phần, ngày phát sinh sự kiện hoặc một mốc khác. Nếu chính sách đổi giữa ngày thi và ngày giải quyết đơn, điều khoản chuyển tiếp phải cho biết phiên bản nào điều chỉnh.

Đặc biệt, cần tách:

1. **Căn cứ chấp thuận hoãn:** vì sao người học được chuyển nghĩa vụ.
2. **Căn cứ xếp vào ca đích:** ca đó có đáp ứng yêu cầu chuyên môn và tổ chức hay không.
3. **Căn cứ tính kết quả:** điểm thành phần nào được dùng, cách tính và số lượt nào được ghi nhận.

Các căn cứ này có thể tham chiếu những văn bản khác nhau. Hồ sơ phải lưu được quan hệ giữa chúng, không thay một mã chính sách duy nhất rồi coi mọi vấn đề đã được giải quyết.

### Các câu hỏi cần chốt với đơn vị đào tạo

- Lý do nào được chấp nhận và ai xác minh?
- Có được nộp sau ngày thi khi có tình huống khẩn cấp không? Hạn nào áp dụng?
- Trong thời gian chờ duyệt, vắng thi được ghi nhận tạm thời thế nào?
- Hoãn có làm tiêu hao lượt thi không? Điều gì xảy ra nếu đơn bị từ chối?
- Điểm quá trình được bảo lưu đến thời điểm nào? Hạn đó có độc lập với hạn hoàn thành nghĩa vụ không?
- Có phải đăng ký dự thi lại, có phí hay không, và có cần đăng ký lại học phần không?
- Nếu cơ sở đào tạo không tổ chức được ca phù hợp trước hạn, ai được quyền gia hạn?
- Ai phê duyệt việc dùng đề thi của đề cương mới cho nghĩa vụ thuộc đề cương cũ?
- Kết quả chờ thi ảnh hưởng gì tới tiên quyết, cảnh báo học vụ và xét tốt nghiệp?

Câu trả lời phải trở thành quy tắc có phạm vi áp dụng và căn cứ, không chỉ là thói quen của người xử lý hồ sơ.

## 4. Bảo toàn chuỗi nghĩa vụ thay vì sao chép danh sách thi

Một mô hình nghiệp vụ tối thiểu có thể biểu diễn như sau:

```mermaid
flowchart TD
    NH["Người học"] --> DK["Lần đăng ký học phần nguồn"]
    DK --> KQ["Kết quả thành phần đã hoàn thành"]
    DK --> NV["Nghĩa vụ thi cuối kỳ"]
    NV --> NG["Hồ sơ lần thi nguồn được hoãn"]
    NV --> YC["Yêu cầu hoãn"]
    YC --> QD["Quyết định và chính sách có phiên bản"]
    QD --> NV
    NV --> PB["Phân bổ đợt và ca đích"]
    PB --> LT["Hồ sơ lần thi thực hiện sau"]
    LT --> KM["Kết quả có hiệu lực"]
    KM --> DK
```

Điểm quan trọng là giữ **một nghĩa vụ gốc có thể truy vết**, không tạo một nghĩa vụ độc lập chỉ vì lịch thi chuyển sang kỳ khác.

| Nhóm dữ liệu | Thông tin cần giữ |
|---|---|
| Nguồn nghĩa vụ | Người học, lần đăng ký, học phần, thành phần đánh giá, chương trình và kỳ học nguồn |
| Hồ sơ nguồn | Đợt/ca nguồn, trạng thái trước và sau xử lý, sự kiện có mặt hoặc vắng mặt thực tế |
| Đơn và minh chứng | Thời điểm nộp, lý do, tình trạng xác minh, thời hạn bổ sung, tham chiếu tài liệu |
| Quyết định | Kết quả, người có thẩm quyền, ngày hiệu lực, chính sách, điều kiện kèm theo và lịch sử sửa đổi |
| Phạm vi được bảo lưu | Điểm thành phần, điều kiện dự thi, lượt thi chưa sử dụng, thời hạn riêng của từng quyền |
| Nghĩa vụ còn mở | Hạn hoàn thành, đơn vị phụ trách, yêu cầu nội dung tương đương, tình trạng chờ xếp |
| Phân bổ đích | Đợt/ca, phòng, sức chứa, kết quả kiểm tra xung đột, xác nhận của người học |
| Hoàn tất | Kết quả thi, quyết định điểm có hiệu lực, tác động đến điểm học phần, trạng thái đóng nghĩa vụ |

Không sao chép minh chứng nhạy cảm vào danh sách phòng thi. Cán bộ coi thi thường chỉ cần biết người học được phép dự thi và các bố trí đã được phê duyệt, không cần biết toàn bộ lý do cá nhân hay hồ sơ sức khỏe.

## 5. Hai vòng đời liên quan nhưng không thay thế nhau

### 5.1. Vòng đời yêu cầu hoãn

```mermaid
flowchart LR
    N["Đã nộp"] --> X["Chờ xác minh"]
    X --> B["Chờ bổ sung"]
    B --> X
    X --> D["Chấp thuận"]
    X --> T["Từ chối"]
    N --> R["Rút yêu cầu nếu được phép"]
    X --> R
```

Nếu có đề nghị xem xét lại, phải giữ được quyết định ban đầu và kết quả giải quyết sau đó. Không sửa lịch sử “từ chối” thành “chấp thuận” mà mất dấu ai đã quyết định, dựa trên căn cứ nào và khi nào.

### 5.2. Vòng đời nghĩa vụ thi sau khi được hoãn

```mermaid
flowchart TD
    C["Chờ xếp đợt sau"] --> P["Đã phân bổ hợp lệ"]
    P --> E["Đủ điều kiện thực hiện"]
    E --> T["Đã thực hiện, chờ kết quả"]
    T --> K["Đã có kết quả có hiệu lực"]
    K --> D["Đã hoàn thành nghĩa vụ"]
    P -->|"Ca bị hủy"| C
    C -->|"Chưa có ca tương thích"| C
    P --> X["Cần kiểm tra lại hoặc quyết định ngoại lệ"]
    E --> V["Vắng ca đích, chờ xử lý"]
    V --> X
    C --> H["Quá hạn, chờ quyết định"]
    H --> Q["Kết thúc theo chính sách hoặc xử lý gia hạn"]
    C --> M["Có quyết định miễn hoặc công nhận tín chỉ"]
    M --> O["Đối soát phạm vi và đóng theo căn cứ riêng"]
```

Sơ đồ nghĩa vụ thể hiện các nhánh chính; việc gia hạn chỉ quay về chờ xếp sau khi có quyết định hợp lệ. Quyết định miễn hoặc công nhận có thể xuất hiện cả khi đã giữ chỗ, nên phải đối soát và giải phóng phân bổ đang có trước khi đóng theo căn cứ riêng.

“Đơn được duyệt” không đồng nghĩa “đã xếp lịch”, “đã xếp lịch” không đồng nghĩa “đã thi”, và “đã thi” chưa đồng nghĩa “đã chốt điểm”.

Một nghĩa vụ có thể hoàn thành dù điểm thi không đạt: người học đã thực hiện lần thi được hoãn nhưng kết quả học phần không đạt. Nếu có quyền thi lại, quyền đó phải được hình thành theo chính sách thi lại, không kéo dài vô hạn hồ sơ hoãn cũ.

## 6. Luồng nghiệp vụ từ đề nghị đến đợt thi đích

### Bước 1. Xác định chính xác đối tượng yêu cầu

Người học chọn thành phần đánh giá và hồ sơ lần thi nguồn, không chỉ gõ tên học phần. Hệ thống hoặc cán bộ kiểm tra:

- Lần đăng ký có thuộc người học và còn giá trị không?
- Người học đã đủ điều kiện dự thi nguồn hay chưa?
- Thành phần đó đã có kết quả có hiệu lực chưa?
- Có yêu cầu hoãn đang xử lý hoặc quyết định khác cho cùng nghĩa vụ không?
- Có bản ghi điểm tạm, biên bản vắng thi hoặc quyết định kỷ luật cần đối soát không?

Một người thiếu điều kiện dự thi không tự có quyền bảo lưu điều kiện thông qua hoãn. Nếu cơ sở đào tạo cho phép ngoại lệ, cần quyết định riêng nêu rõ điều kiện nào được miễn hoặc bổ sung.

### Bước 2. Tiếp nhận và bảo vệ trạng thái trong thời gian chờ

Ghi nhận thời điểm nộp thực tế, phiên bản hồ sơ và tình trạng minh chứng. Với hồ sơ cần bổ sung, xác định hạn và người chịu trách nhiệm nhắc hoặc xử lý.

Việc nộp đơn có tạm dừng ghi nhận vắng không phải mặc định. Phân tích cần nêu rõ một trong các cơ chế được cơ sở đào tạo chọn, chẳng hạn:

- Ghi nhận sự kiện vắng mặt thực tế nhưng treo kết luận học vụ cho đến khi có quyết định.
- Cho phép ghi trạng thái tạm thời riêng, sau đó đối soát có kiểm soát.
- Không tạm dừng; nếu đơn được duyệt muộn thì phải dùng quy trình điều chỉnh kết quả.

Dù chọn cơ chế nào, không được xóa dấu vết người học thực tế đã vắng hoặc che mất điểm đã từng được công bố.

### Bước 3. Thẩm định và ra quyết định

Đơn vị có thẩm quyền xem xét lý do, tính hợp lệ của minh chứng, thời hạn, điều kiện nguồn và phiên bản chính sách. Quyết định chấp thuận cần làm rõ:

- Thành phần nào được hoãn.
- Có tiêu hao lượt thi hay không.
- Những điểm và điều kiện nào được bảo lưu, đến hạn nào.
- Hạn hoàn thành nghĩa vụ.
- Cách tìm đợt sau và trách nhiệm đăng ký hoặc xác nhận của người học.
- Phí áp dụng, nếu có, theo chính sách phí cụ thể.
- Cách xử lý khi không có đợt phù hợp hoặc người học tiếp tục vắng.

Quyết định từ chối cũng cần có lý do và hậu quả học vụ cụ thể. Không tự suy từ “không được hoãn” sang “điểm 0” nếu chưa có quy tắc điều chỉnh tình huống đó.

### Bước 4. Chuyển nghĩa vụ và đối soát hồ sơ nguồn

Sau khi quyết định có hiệu lực:

1. Đánh dấu hồ sơ lần thi nguồn là được hoãn theo quyết định.
2. Loại người học khỏi các tác vụ không còn phù hợp của ca nguồn, như danh sách phải chấm.
3. Điều chỉnh kết luận vắng hoặc điểm tạm nếu quyết định cho phép và đúng thẩm quyền.
4. Mở nghĩa vụ chờ đợt sau, giữ liên kết với lần đăng ký nguồn.
5. Bảo đảm chưa có kết quả có hiệu lực mâu thuẫn với việc chuyển nghĩa vụ.

Nếu danh sách thi đã phát hành, cần thông báo bản thay thế hoặc danh sách điều chỉnh tới đơn vị tổ chức theo quy trình của cơ sở đào tạo. Không chỉ đổi dữ liệu trong hồ sơ cá nhân rồi để phòng thi dùng bản cũ.

### Bước 5. Tìm và phân bổ một cơ hội thi phù hợp

Mỗi ca đích phải được kiểm tra:

- Có phục vụ loại nghĩa vụ này không?
- Nội dung, hình thức thi, chuẩn đầu ra và cách tính điểm có tương thích không?
- Có đáp ứng chương trình áp dụng cho khóa của người học không?
- Có nằm trong hạn bảo lưu và hạn hoàn thành không?
- Có trùng ca thi khác, lịch học bắt buộc hoặc bố trí cá nhân đã được phê duyệt không?
- Còn sức chứa, chỗ ngồi và điều kiện tổ chức hay không?
- Người học còn đáp ứng các điều kiện phải kiểm tra lại không?

Được duyệt hoãn không cho phép bỏ qua những kiểm tra này. Nếu chưa có ca hợp lệ, giữ trạng thái chờ và trách nhiệm xử lý; không phân bổ tạm vào một ca sai nội dung chỉ để hồ sơ trông như đã được giải quyết.

### Bước 6. Xác nhận, tổ chức và ghi nhận kết quả

Trước khi khóa danh sách, xác nhận quyền dự thi, lịch chính thức và các thay đổi cuối cùng. Khi tổ chức thi, phân biệt có mặt, vắng, sự cố và vi phạm; không dùng chung một mã “không có điểm”.

Kết quả đợt sau phải quay về đúng thành phần của lần đăng ký nguồn. Chỉ đóng nghĩa vụ khi có căn cứ hoàn tất theo chính sách. Nếu điểm đang chờ xác minh, bị hủy hoặc còn quyết định điều chỉnh, phải thể hiện đúng tình trạng thay vì đóng hồ sơ chỉ vì đã nhập một con số.

## 7. Sản phẩm mẫu: hoãn sang kỳ sau nhưng không học lại

### 7.1. Dữ kiện

Cơ sở đào tạo Minh Hải là cơ sở giả định, có bộ quy định sau:

| Nội dung | Dữ kiện dùng trong bài |
|---|---|
| Khóa và chương trình | Khóa K25, chương trình CT-KTPM-K25-v1 |
| Kỳ học nguồn | HK1 năm học 2027–2028 |
| Học phần và lớp | CTDL-201, lớp CTDL-201-HK1-A |
| Người học, lần đăng ký | NH-02517, đăng ký DK-731 |
| Đánh giá áp dụng | Đề cương CTDL-201-v3: quá trình 40%, thi cuối kỳ 60% |
| Điểm quá trình | 7,5/10; đã đáp ứng điều kiện dự thi nguồn |
| Ca nguồn, hồ sơ lần thi | CA-1201 ngày 12/12/2027; LT-731-01 |
| Chính sách | QCT-MH-2027.1, có hiệu lực từ 01/08/2027, áp dụng cho đăng ký nguồn này |
| Ngoại lệ minh họa | Lý do được xác minh; đơn khẩn cấp được nhận trong 3 ngày làm việc sau ca thi |
| Quyền khi được duyệt | Không tiêu hao lượt thi ở ca nguồn; bảo lưu điểm quá trình đến hết 31/05/2028 |
| Hạn nghĩa vụ | Hoàn thành chậm nhất 31/05/2028; không có ca phù hợp phải trình quyết định gia hạn trước hạn |
| Phí | Theo CS-PHI-MH-2027.1, ca hoãn được duyệt trong tình huống này không thu phí |
| Phân bổ đích | Đăng ký dự thi và xác nhận lịch; không yêu cầu tạo lần đăng ký học phần mới |

Bộ quy tắc giả định còn quy định rằng với ca đích không bị hủy, lượt thi được tính khi người học thực sự dự thi hoặc vắng không có ngoại lệ được chấp thuận. Hồ sơ vắng đang được xem xét chưa bị chốt tiêu hao lượt. Hạn khẩn cấp dùng lịch ngày làm việc do cơ sở đào tạo ban hành; trong tình huống này đơn đã được xác nhận là đúng hạn.

Ngày 13/12/2027, NH-02517 nộp đơn DT-188 và minh chứng cho sự kiện đã xảy ra trước ca nguồn. Ngày 16/12/2027, quyết định QD-204 chấp thuận hoãn thi cuối kỳ. Không có dữ kiện về đề nghị miễn thi hoặc học lại.

### 7.2. Kết quả đúng ngay sau quyết định

- DK-731 vẫn là lần đăng ký nguồn; không tạo DK mới chỉ để giữ chỗ thi.
- LT-731-01 chuyển sang trạng thái được hoãn, gắn QD-204; không coi là một lượt đã dùng.
- Điểm quá trình 7,5 được giữ trong phạm vi và thời hạn của QD-204.
- Nghĩa vụ NV-731-CK được mở cho thành phần thi cuối kỳ.
- Chưa có điểm thi cuối kỳ, nên chưa kết luận học phần đạt và chưa công nhận tín chỉ.
- Nếu CTDL-201 là tiên quyết của một học phần khác trong CT-KTPM-K25-v1, người học chưa được coi là đã đáp ứng điều kiện “đạt CTDL-201”. Một ngoại lệ đăng ký học phần sau, nếu có, phải theo chính sách và thẩm quyền riêng.

### 7.3. Lựa chọn đợt sau

Có hai cơ hội được xem xét:

| Ca | Điều kiện | Kết luận |
|---|---|---|
| CA-0208 ngày 08/02/2028 | Dùng phương án đánh giá v3, nhưng trùng một ca thi bắt buộc đã xác nhận của NH-02517 | Không phân bổ khi xung đột chưa được giải quyết hợp lệ |
| CA-0315 ngày 15/03/2028 | Đơn vị chuyên môn xác nhận phù hợp v3, không trùng lịch, còn một chỗ | Có thể phân bổ, nhưng phải giữ chỗ thành công và xác nhận theo quy trình |

Hai người học cùng yêu cầu chỗ cuối ở CA-0315. Quy tắc giả định là ưu tiên theo thời điểm xác nhận hợp lệ; hệ thống không được để cả hai cùng chiếm một chỗ. NH-02517 xác nhận hợp lệ trước và được giữ chỗ; người còn lại vào danh sách chờ.

Danh sách chờ không đồng nghĩa đã có quyền vào phòng thi. Nếu NH-02517 hủy trong giai đoạn được phép, chỗ trống được cấp lại theo quy tắc danh sách chờ; không tự chuyển cho bất kỳ người nào mà cán bộ tình cờ mở hồ sơ trước.

### 7.4. Hoàn tất và ghi điểm

NH-02517 dự ca CA-0315, được 6,0/10 và kết quả có hiệu lực. Theo phương án đánh giá v3:

```text
Điểm học phần của DK-731
= 7,5 × 40% + 6,0 × 60%
= 3,0 + 3,6
= 6,6/10
```

Việc làm tròn, chuyển thang điểm và kết luận đạt thực hiện theo quy định điểm áp dụng; ví dụ này chỉ tính điểm tổng hợp thô. Không dùng công thức của lớp đang mở trong HK2 nếu công thức đó khác phương án đã được phê duyệt cho DK-731.

Kết quả thi xảy ra ở HK2 nhưng thuộc thành phần đánh giá của DK-731 ở HK1. Bảng điểm tích lũy được cập nhật theo quy trình; việc có tính lại điểm trung bình kỳ nguồn, mở lại kết quả học vụ hay chỉ áp dụng cho đợt xét tiếp theo cần theo chính sách báo cáo và học vụ riêng. Không tự di chuyển toàn bộ học phần sang HK2 để thuận tiện tổng hợp.

### 7.5. Bộ hồ sơ đầu ra hoàn chỉnh

Sản phẩm phân tích bàn giao cho đơn vị đào tạo và tổ chức thi gồm các kết luận dưới đây, sau khi kết quả CA-0315 có hiệu lực. Đây là một hồ sơ đã hoàn tất nghĩa vụ thi hoãn, không phải quyết định học phần đạt khi chưa có quy tắc đạt.

| Đối tượng đầu ra | Nội dung được chốt trong kịch bản |
|---|---|
| Đăng ký nguồn | DK-731 thuộc NH-02517, CTDL-201-HK1-A, HK1 năm học 2027–2028, CT-KTPM-K25-v1; giữ nguyên định danh |
| Đơn và quyết định | DT-188 được QD-204 chấp thuận; lưu căn cứ QCT-MH-2027.1, phạm vi thi cuối kỳ và lịch sử xác minh |
| Hồ sơ lần thi nguồn | LT-731-01 tại CA-1201: được hoãn; không tiêu hao lượt; không giữ đồng thời kết luận vắng có hiệu lực trái quyết định |
| Nghĩa vụ | NV-731-CK truy về DK-731 và thành phần cuối kỳ; quyền bảo lưu đến 31/05/2028; đóng vì đã thực hiện và có kết quả có hiệu lực |
| Kiểm tra ca đích | CA-0208 bị loại vì trùng lịch; CA-0315 có xác nhận tương thích v3, nằm trong hạn, không trùng lịch |
| Phân bổ và hồ sơ thực hiện | Một chỗ CA-0315 được xác nhận cho NH-02517; hồ sơ lần thi thực hiện sau liên kết NV-731-CK, ghi có mặt và kết quả 6,0/10 |
| Lượt thi | LT-731-01 không bị tính; lần thực hiện tại CA-0315 được tính một lượt theo quy tắc Minh Hải ở mục 7.1 |
| Điểm và học vụ | Giữ điểm quá trình 7,5; ghi điểm thi 6,0 về DK-731; tổng hợp thô 6,6; chỉ kết luận đạt và kiểm tra tiên quyết sau khi áp dụng quy tắc điểm có hiệu lực |
| Phí và thông báo | Không thu phí theo CS-PHI-MH-2027.1; thông báo kết quả, nguồn đăng ký và cách tra cứu hồ sơ; ở bước cấp chỗ, người tranh chỗ còn lại nhận trạng thái chờ, không có quyền vào phòng thi |

**Các lựa chọn thiết kế và lý do:**

1. Giữ DK-731 và NV-731-CK làm nguồn truy vết vì kỳ tổ chức thi không thay đổi chủ thể sở hữu kết quả. Cách này tránh ghi hai lần điểm và tránh tạo học phí của một lần học mới không tồn tại.
2. Tách quyết định hoãn khỏi phân bổ ca vì QD-204 chỉ tạo quyền được xem xét thực hiện nghĩa vụ, không tạo thêm sức chứa hay loại bỏ trùng lịch. Danh sách chờ phải giữ rõ trách nhiệm tìm cơ hội thay thế.
3. Lưu phiên bản đề cương và phạm vi bảo lưu vì cùng mã CTDL-201 không chứng minh công thức v4 tương thích với điểm quá trình v3. Việc ghép điểm phải có xác nhận chuyên môn, không chỉ phép tính đủ 100%.
4. Chỉ có một kết quả cấp chỗ cuối có hiệu lực vì ưu tiên xác nhận hợp lệ phải áp dụng nhất quán cho mọi người học. Sau quyết định cấp chỗ, người thua tranh chỗ được báo chờ thay vì nhận xác nhận thành công rồi bị thu hồi âm thầm.

### 7.6. Tiêu chí nghiệm thu Given–When–Then

Các tiêu chí dưới đây là đầu ra kiểm chứng cho đúng tình huống Minh Hải; các nhánh là độc lập, không cộng dồn vào diễn biến đã hoàn tất ở mục 7.4.

| Mã | Given: dữ kiện đã có | When: sự kiện | Then: kết quả phải quan sát được |
|---|---|---|---|
| HT-01 | DT-188 đã được tiếp nhận, chưa có yêu cầu khác cùng nghĩa vụ | Người học gửi lại do mạng chậm | Trả cùng kết quả tiếp nhận, không nhân đôi đơn nghiệp vụ hoặc mở hai nghĩa vụ |
| HT-02 | QD-204 có hiệu lực, DK-731 đủ điều kiện nguồn | Cán bộ hoàn tất chuyển nghĩa vụ | LT-731-01 được hoãn, NV-731-CK chờ xếp, điểm quá trình được bảo lưu đúng hạn; không tạo đăng ký học phần mới |
| HT-03 | NV-731-CK đang mở, CA-0208 tương thích nhưng trùng ca bắt buộc đã xác nhận | Đề nghị phân bổ CA-0208 | Không xác nhận chỗ khi chưa có cách giải quyết hợp lệ; ghi nguyên nhân và chuyển lại người phụ trách |
| HT-04 | CA-0315 còn một chỗ, hai yêu cầu đều hợp lệ | NH-02517 xác nhận hợp lệ trước | Chỉ NH-02517 giữ chỗ; yêu cầu còn lại vào hàng chờ theo quy tắc, tổng chỗ không vượt sức chứa |
| HT-05 | NH-02517 đã giữ chỗ CA-0315 | Cơ sở đào tạo hủy ca | Hủy phân bổ, không ghi vắng hoặc tính lượt; NV-731-CK về chờ xếp và được theo dõi trước hạn |
| HT-06 | Điểm quá trình 7,5 còn được bảo lưu, ca thực hiện phù hợp v3 | Điểm thi 6,0 tại CA-0315 có hiệu lực | Ghi đúng DK-731, tổng hợp thô 6,6, tính lượt ca đích và đóng NV-731-CK; không tự công nhận tín chỉ khi chưa áp dụng quy tắc đạt |
| HT-07 | Chỉ có ca phù hợp ngày 10/06/2028, chưa gia hạn | Đề nghị xác nhận dự thi bằng quyền cũ | Chưa xác nhận vì vượt 31/05/2028; trình quyết định về hạn nghĩa vụ và bảo lưu điểm, không tự đổi hạn |
| HT-08 | Đang giữ chỗ, xuất hiện quyết định công nhận tín chỉ chưa đối soát phạm vi | Cán bộ xử lý quyết định | Chưa tự hủy chỗ hoặc đóng nghĩa vụ; chỉ cập nhật sau khi xác nhận quyết định thay thế đúng nghĩa vụ của DK-731 |

## 8. Các ngoại lệ cần mô tả đến hậu quả cuối cùng

### 8.1. Duyệt sau khi ca nguồn đã chốt vắng hoặc đã công bố điểm

Phải phân biệt sự kiện vắng mặt và kết luận học vụ của sự kiện đó. Nếu quyết định mới làm thay đổi kết luận:

- Giữ lịch sử bản ghi cũ và lý do thay đổi.
- Xác định ai được điều chỉnh điểm hoặc tình trạng dự thi đã công bố.
- Tìm các kết quả phụ thuộc, như học vụ, học bổng, tiên quyết và xét tốt nghiệp, để xử lý đúng phạm vi.
- Thông báo kết quả điều chỉnh theo quy trình, tránh để các đơn vị dùng đồng thời hai kết luận.

Không cho phép vừa giữ điểm vắng có hiệu lực vừa mở nghĩa vụ hoãn như thể người học chưa được đánh giá, trừ khi chính sách có một trạng thái tạm thời thể hiện rõ tình trạng đang xử lý.

### 8.2. Cơ sở đào tạo hủy ca đích

Hủy phân bổ ca đích, nhưng không tự hủy quyết định hoãn hoặc ghi người học vắng thi. Nghĩa vụ quay về chờ xếp. Nếu thời hạn bị đe dọa, trình đơn vị có thẩm quyền xử lý gia hạn hoặc phương án thay thế.

Không tự động kéo dài hạn chỉ vì không tìm thấy ca. Cũng không kết luận người học đã mất quyền khi chính sách quy định cơ sở đào tạo phải có quyết định xử lý trước hạn.

### 8.3. Đề cương hoặc học phần thay đổi

Cùng mã học phần không bảo đảm tương đương. Nếu đợt mới dùng đề cương v4, phải có đánh giá chuyên môn về:

- Phạm vi kiến thức và chuẩn đầu ra.
- Hình thức thi, thang điểm và trọng số thành phần.
- Điều kiện thực hành hoặc chuyên cần.
- Cách ghép kết quả mới với điểm quá trình đã bảo lưu.

Các phương án có thể gồm tổ chức đánh giá theo v3, dùng phương án tương đương được phê duyệt hoặc áp dụng lộ trình khác theo quy định. Không tự lấy 60% điểm thi của v4 ghép với 40% quá trình v3 chỉ vì phép cộng ra 100%.

### 8.4. Hết hạn bảo lưu trước ca đích

Hạn bảo lưu điểm và hạn hoàn thành nghĩa vụ có thể khác nhau. Nếu điểm quá trình hết hạn trước ca đích, chưa thể kết luận chỉ cần người học đến thi.

Cần xác định có cơ chế gia hạn, đánh giá bổ sung hoặc chuyển sang học lại hay không. Nếu chuyển sang học lại, phải tạo và quản lý lần đăng ký mới theo quy trình học lại; không đổi tên DK cũ để che việc phát sinh nghĩa vụ mới.

### 8.5. Người học tiếp tục xin hoãn hoặc vắng ở ca đích

Yêu cầu lần sau phải liên kết với chuỗi nghĩa vụ hiện có nhưng được thẩm định riêng. Được duyệt một lần không mặc nhiên được duyệt các lần sau.

Nếu vắng, cần xác định có đơn đang xử lý không, có ngoại lệ hợp lệ không, có tiêu hao lượt không và nghĩa vụ còn được thực hiện tiếp không. Chỉ ghi hậu quả sau khi áp dụng đúng quy tắc cho ca đích. Không tăng số lượt dự thi chỉ vì đã tạo thêm một lịch phân bổ.

### 8.6. Đã thi rồi mới có yêu cầu hoãn

Khi có bằng chứng người học đã thực hiện bài thi, không dùng quy trình hoãn để đơn giản xóa một kết quả không mong muốn. Sự cố trong buổi thi, hủy kết quả hoặc tổ chức đánh giá lại phải theo quy trình có thẩm quyền tương ứng.

Nếu dữ liệu điểm và quyết định hoãn mâu thuẫn do xử lý đồng thời, cần chặn chốt hồ sơ, đối chiếu biên bản và quyết định. Không chọn bản ghi mới nhất làm “sự thật” mà bỏ qua căn cứ nghiệp vụ.

### 8.7. Công nhận tín chỉ hoặc kết quả phúc khảo xuất hiện khi đang chờ thi

Quyết định công nhận tín chỉ có thể làm nghĩa vụ không còn cần thiết, nhưng phải xác định đúng học phần, phiên bản chương trình và lần đăng ký chịu tác động. Sau đó mới giải phóng chỗ đích, xử lý phí và đóng nghĩa vụ bằng căn cứ công nhận.

Phúc khảo thường liên quan một bài thi đã có để xem xét lại. Nếu kết quả phúc khảo của một lần thi khác làm thay đổi quyền thi lại hoặc nhu cầu dự ca đích, phải đối soát trước khi hủy chỗ. Không coi đơn phúc khảo đang xử lý là kết quả đã thay đổi.

### 8.8. Chờ tốt nghiệp hoặc đăng ký học phần tiên quyết

Nghĩa vụ chưa hoàn tất không phải tín chỉ đã đạt. Hồ sơ xét tốt nghiệp cần thể hiện điều kiện còn thiếu và mốc xét có liên quan.

Nếu chính sách cho phép dự xét có điều kiện hoặc đăng ký có điều kiện, phải có trạng thái và căn cứ riêng. Không thay “chờ thi do hoãn hợp lệ” bằng “đã đạt” để vượt một kiểm tra tự động.

## 9. Các bất biến và tiêu chí nghiệm thu nghiệp vụ

Những bất biến dưới đây cần được cụ thể hóa theo chính sách cơ sở đào tạo:

1. Mỗi nghĩa vụ phải truy về một lần đăng ký nguồn và một thành phần đánh giá xác định.
2. Chấp thuận hoãn không tự tạo một lần đăng ký học phần mới.
3. Hồ sơ nguồn không bị xóa; mọi thay đổi có căn cứ và lịch sử.
4. Mỗi nghĩa vụ chỉ có tối đa một phân bổ đích đang giữ chỗ có hiệu lực tại một thời điểm trong mô hình của bài này.
5. Sức chứa không bị vượt khi nhiều người tranh chỗ cuối.
6. Một yêu cầu gửi lặp không tạo thêm nghĩa vụ, quyết định hoặc chỗ ngồi.
7. Kết quả chỉ được tính một lần vào thành phần tương ứng; không có hai kết quả mâu thuẫn cùng có hiệu lực.
8. Không có ca phù hợp phải được thể hiện là tồn đọng cần xử lý, không phải đã hoàn thành.
9. Mọi gia hạn và ngoại lệ ngoài quy tắc chuẩn có người có thẩm quyền, phạm vi và lý do.
10. Người học và các đơn vị liên quan nhận được trạng thái đủ rõ để biết ai cần làm gì tiếp theo.

| Tình huống kiểm chứng | Kết quả mong đợi |
|---|---|
| Gửi DT-188 hai lần do mạng chậm | Một yêu cầu nghiệp vụ được ghi nhận; không sinh hai NV-731-CK |
| Đơn được duyệt nhưng chưa có lịch | Hiển thị chờ xếp và hạn xử lý; không hiển thị đã đăng ký thi thành công |
| Ca phù hợp chuyên môn nhưng trùng lịch | Không xác nhận phân bổ nếu chưa có cách giải quyết hợp lệ |
| Hai người xác nhận chỗ cuối cùng lúc | Chỉ một người giữ chỗ; người còn lại nhận kết quả và thứ tự chờ rõ ràng |
| Người học bỏ chỗ để đổi ca | Chuyển chỗ có kiểm soát; không vô tình giữ hai chỗ hoặc mất nghĩa vụ |
| Cơ sở đào tạo hủy CA-0315 | Không ghi vắng; nghĩa vụ còn mở và được đưa lại vào danh sách chờ xếp |
| Điểm quá trình hết hạn trước ca đích | Chặn ghép điểm tự động, chuyển xử lý theo chính sách |
| Kết quả được nhập ở HK2 | Cập nhật đúng DK-731, không tạo kết quả cho một đăng ký HK2 không tồn tại |
| Quyết định đến sau khi chốt vắng | Có quy trình điều chỉnh, lịch sử và đánh giá các kết quả phụ thuộc |
| Người học đã thi nhưng hồ sơ hoãn cũng được duyệt | Đưa vào đối soát, không vừa có kết quả thi vừa cấp thêm quyền vô căn cứ |
| Học phần được công nhận tín chỉ khi đang giữ chỗ | Chỉ đóng nghĩa vụ và giải phóng chỗ sau khi đối soát quyết định có hiệu lực |
| Ca đích có kết quả không đạt | Đóng nghĩa vụ đã thực hiện; xét quyền thi lại hoặc học lại theo căn cứ riêng |

Ngoài kết quả đúng, cần kiểm tra thông báo có thể hành động được. “Đã duyệt” là thiếu nếu người học vẫn phải đăng ký ca đích trước một hạn cụ thể.

## 10. Theo dõi tồn đọng và trách nhiệm xử lý

Danh sách người được hoãn nhưng chưa có lịch phải là một danh sách vận hành, không chỉ là báo cáo lưu trữ. Mỗi hồ sơ cần có đơn vị phụ trách và hành động kế tiếp.

Các nhóm theo dõi hữu ích:

- Đơn gần hết hạn bổ sung hoặc đang chờ quyết định.
- Quyết định đã duyệt nhưng chưa mở nghĩa vụ do đối soát nguồn chưa xong.
- Nghĩa vụ chưa có ca tương thích.
- Người học ở danh sách chờ, nhất là gần hết hạn bảo lưu.
- Chỗ đã cấp nhưng chưa được xác nhận trong thời hạn.
- Đã thi nhưng chưa có kết quả có hiệu lực.
- Kết quả đã có nhưng chưa cập nhật đúng lần đăng ký nguồn.
- Nghĩa vụ quá hạn đang chờ quyết định, tách nguyên nhân từ phía người học và từ phía tổ chức.

Có thể đo thời gian từ duyệt đến phân bổ, số nghĩa vụ gần hết hạn và số ca hủy gây phải xếp lại. Không dùng riêng tỷ lệ duyệt đơn để đánh giá chất lượng: đơn được duyệt nhanh nhưng người học không có cơ hội thi phù hợp vẫn là vấn đề chưa giải quyết.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Duyệt DT-188 xong liền ghi “đã đăng ký thi thành công” | Trộn quyền hoãn với quyền giữ chỗ; người học đến ca chưa có tên hoặc vượt sức chứa | Sai: duyệt đơn = có chỗ. Đúng: mở NV-731-CK chờ xếp; chỉ xác nhận sau kiểm tra ca và giữ chỗ thành công |
| Tạo đăng ký HK2 mới để nhập điểm thi hoãn | Dùng kỳ xảy ra kết quả thay cho lần đăng ký sở hữu; sinh điểm hoặc phí học lại không có căn cứ | Giữ DK-731 nguồn; liên kết hồ sơ lần thi mới vào thành phần cuối kỳ của DK-731. Chỉ tạo đăng ký mới nếu có căn cứ học lại riêng |
| Đếm mọi hồ sơ lần thi thành lượt đã dùng | Nhầm định danh hồ sơ với sự kiện tiêu hao quyền; LT-731-01 được hoãn vẫn làm hết lượt | Lập quy tắc đếm theo QCT-MH-2027.1: ca nguồn hoãn không tính, ca đích thực sự dự thi tính; vắng đang xem xét chưa chốt |
| Ghép 7,5 của v3 với thi v4 chỉ vì cùng mã học phần | Bỏ qua khác biệt chuẩn đầu ra, trọng số và phạm vi bảo lưu; tổng điểm không có giá trị chuyên môn | Chặn ghép tự động; yêu cầu xác nhận tương đương hoặc phương án đánh giá riêng được duyệt cho CT-KTPM-K25-v1 |
| Hai người cùng được báo giữ chỗ cuối, hoặc chọn người từ hàng chờ tùy ý | Áp dụng ưu tiên không nhất quán; vượt sức chứa, mất quyền người đến trước | Một kết quả cấp chỗ có hiệu lực; người còn lại nhận trạng thái chờ. Chỗ giải phóng phải cấp theo thứ tự và điều kiện xác nhận đã công bố |
| Cơ sở đào tạo hủy ca nhưng ghi người học vắng và tính lượt | Gộp sự cố tổ chức vào hành vi cá nhân; trừ quyền thi hoặc phí sai | Hủy phân bổ, trả nghĩa vụ về chờ xếp, giữ dấu vết hủy; trình xử lý trước hạn nếu chưa có ca thay thế |
| Chấp nhận ca 10/06 chỉ bằng cách sửa hạn trên màn hình | Đồng nhất hạn nghĩa vụ với hạn bảo lưu; điểm quá trình có thể đã hết hiệu lực | Tách hai hạn, xin đúng quyết định gia hạn và quyền được giữ; chưa xác nhận theo quyền cũ khi chưa đủ căn cứ |
| Có đơn phúc khảo hoặc bản ghi công nhận là lập tức đóng nghĩa vụ | Nhầm yêu cầu đang xử lý với quyết định có hiệu lực đúng phạm vi; giải phóng nhầm chỗ và mất cơ hội thi | Đối soát kết quả cuối cùng, CT-KTPM-K25-v1, DK-731 và nghĩa vụ chịu tác động; cập nhật điểm, chỗ và phí trong cùng đợt đối soát có lịch sử |

## Bài thực hành

Dùng dữ kiện Minh Hải ở mục 7. Xét độc lập từng nhánh sau, không cộng dồn:

1. **Nhận diện quyền dự thi:** CA-0315 vẫn mở nhưng NH-02517 ở danh sách chờ, chưa được cấp chỗ. Lập một dòng hồ sơ nêu trạng thái nghĩa vụ, trạng thái phân bổ, có được vào phòng thi không và ai theo dõi ca thay thế.
2. **Xử lý hủy ca:** NH-02517 đã giữ chỗ nhưng CA-0315 bị cơ sở đào tạo hủy trước ngày thi, chưa có ca thay thế. Viết bảng trước/sau cho phân bổ, nghĩa vụ và lượt thi; soạn nội dung thông báo cần gửi cho người học và việc đơn vị tổ chức phải làm tiếp.
3. **Kiểm tra biên thời hạn:** Có một ca thay thế ngày 10/06/2028, phù hợp về đề cương nhưng chưa có quyết định gia hạn. Lập quyết định “xác nhận / chưa xác nhận”, chỉ ra riêng từng hạn bị vượt và nội dung cần phê duyệt để xử lý hồ sơ hợp lệ.
4. **Đối soát kết quả:** NH-02517 đã dự CA-0315 và có điểm 4,0 thay vì 6,0; kết quả đã có hiệu lực, chưa có dữ kiện về quy tắc đạt và quyền thi lại. Tính điểm tổng hợp thô và lập bảng kết luận cho hoàn thành nghĩa vụ, học phần đạt, quyền thi lại, lần đăng ký chứa kết quả.
5. **Thiết kế xử lý liên đơn vị:** Trước CA-0315, một quyết định công nhận tín chỉ được nhập nhưng chưa xác minh quyết định đó có thay thế đúng nghĩa vụ của DK-731 không. Viết hai nhánh xử lý nếu quyết định thay thế đúng / không thay thế nghĩa vụ, gồm căn cứ đối soát, trạng thái chỗ, phí và thông báo; phân công bước tiếp theo cho đơn vị có thẩm quyền.

Với mỗi nhánh, xác định:

- Trạng thái của nghĩa vụ và phân bổ ca.
- Có được coi là hoàn thành, vắng không hợp lệ hay mất quyền không?
- Có phải tạo lần đăng ký học phần mới không?
- Căn cứ hoặc quyết định nào còn thiếu?
- Ai cần thực hiện bước tiếp theo?

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 5 bài thực hành</summary>

1. **Danh sách chờ:** NV-731-CK còn mở, chờ được phân bổ; không có phân bổ giữ chỗ có hiệu lực và chưa có quyền vào phòng CA-0315. Không ghi vắng ở ca chưa được cấp. Đơn vị tổ chức thi theo dõi hàng chờ hoặc ca khác trước 31/05/2028, báo rõ người học phải xác nhận khi được mời; không tạo đăng ký học lại vì chờ chỗ không làm phát sinh lần học mới.
2. **Hủy ca:** Phân bổ đổi từ đã xác nhận sang hủy do tổ chức, nghĩa vụ từ đã phân bổ về chờ xếp, lượt ở ca hủy không tính. Thông báo phải nêu CA-0315 không còn tổ chức, quyền hoãn theo QD-204 chưa bị hủy, hiện chưa có lịch thay thế và đơn vị phụ trách sẽ xử lý trước hạn. Đơn vị tổ chức tìm ca tương thích, trình gia hạn nếu cần; không kết luận mất quyền hoặc tạo đăng ký mới vì nguyên nhân là sự cố tổ chức.
3. **Vượt hạn:** Chưa xác nhận ca 10/06 bằng quyền cũ vì vượt cả hạn bảo lưu điểm quá trình lẫn hạn hoàn thành nghĩa vụ 31/05. Cần quyết định của người có thẩm quyền về thời hạn nghĩa vụ và việc tiếp tục dùng điểm 7,5, điều kiện dự thi được giữ hoặc bổ sung; không chỉ sửa ngày trên lịch. Đơn vị đào tạo và chuyên môn đề xuất phương án, thẩm quyền theo chính sách quyết định; không tự chuyển sang học lại khi chưa có căn cứ.
4. **Kết quả không đủ dữ kiện kết luận đạt:** Điểm tổng hợp thô = 7,5 × 40% + 4,0 × 60% = 5,4. Phân bổ ghi đã thực hiện, ca đích tính một lượt theo mục 7.1, không ghi vắng. Đóng NV-731-CK vì đã thực hiện và có kết quả có hiệu lực; ghi vào DK-731, không tạo đăng ký HK2. Chưa kết luận học phần đạt hay không đạt, cũng chưa cấp quyền thi lại, vì còn thiếu ngưỡng đạt, điều kiện điểm thành phần và quy tắc số lượt áp dụng. Đơn vị quản lý điểm đối chiếu đúng quy tắc trước khi cập nhật các kết luận này.
5. **Công nhận tín chỉ:** Khi chưa đối soát, giữ trạng thái thực tế của nghĩa vụ và chỗ, giao đơn vị có thẩm quyền xác minh quyết định có hiệu lực, người học, học phần, CT-KTPM-K25-v1 và phạm vi thay thế DK-731. Nếu thay thế đúng nghĩa vụ, đóng theo căn cứ công nhận, giải phóng chỗ qua quy trình hàng chờ, cập nhật kết quả và thông báo không cần dự ca; không ghi đã thi. Nếu không thay thế nghĩa vụ, giữ quyền hoãn và phân bổ hiện có, tiếp tục nhắc dự thi. Theo CS-PHI-MH-2027.1 ca này không thu phí nên không có khoản phí ca hoãn để hoàn; các khoản khác chỉ xử lý nếu có căn cứ riêng. Không tạo lần đăng ký mới trong cả hai nhánh chỉ vì xuất hiện quyết định công nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hồ sơ lần thi đã có mã không chứng minh người học đã tiêu hao một lượt thi?
2. Đơn hoãn được chấp thuận nhưng chưa có ca đích thì người học có những quyền nào, còn thiếu điều gì?
3. Vì sao cùng mã học phần ở HK2 chưa đủ để ghép điểm thi mới với điểm quá trình bảo lưu?
4. Điều gì sai nếu dùng ngày duyệt đơn để tự chọn phiên bản chính sách mới nhất?
5. Hoàn thành nghĩa vụ thi hoãn khác với học phần đạt và đủ điều kiện tiên quyết như thế nào?
6. Tại sao không đưa toàn bộ minh chứng lý do hoãn lên danh sách phòng thi?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Mã hồ sơ có thể được tạo ngay khi phân ca, trước khi có mặt hoặc vắng; chỉ trạng thái và quy tắc đếm của chính sách mới xác định tiêu hao. Ở Minh Hải, LT-731-01 được hoãn không tính lượt dù hồ sơ vẫn tồn tại.
2. Người học có quyền bảo lưu và được xem xét thực hiện nghĩa vụ trong phạm vi quyết định; chưa có chỗ hay quyền vào một ca cụ thể. Còn cần kiểm tra tương thích, hạn, trùng lịch, sức chứa và xác nhận theo quy trình.
3. Mã danh mục không bảo đảm cùng chuẩn đầu ra, đề cương, hình thức thi hay trọng số. Phải đối chiếu phiên bản áp dụng cho đăng ký nguồn và có xác nhận tương đương hoặc phương án riêng trước khi ghép để kết quả có căn cứ chuyên môn.
4. Mốc áp dụng có thể là ngày đăng ký, ngày phát sinh sự kiện hoặc mốc chuyển tiếp do cơ sở đào tạo quy định. Chọn theo ngày duyệt có thể làm mất quyền cũ hoặc cấp quyền mới sai phạm vi; phải tra điều khoản áp dụng và chuyển tiếp.
5. Hoàn thành nghĩa vụ nghĩa là đã thực hiện đánh giá và có căn cứ đóng; điểm đó có thể không đạt. Học phần đạt phải qua quy tắc điểm; tiên quyết còn phải kiểm chứng theo CT-KTPM-K25-v1 và chính sách đăng ký học phần sau, không thể thay bằng trạng thái đã thi.
6. Danh sách phòng thi cần quyền được dự và bố trí đã phê duyệt, không cần toàn bộ thông tin sức khỏe hay lý do cá nhân. Tách hồ sơ minh chứng theo quyền truy cập giúp tránh lộ dữ liệu mà vẫn tổ chức thi đúng quyết định.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ xác định đúng cơ sở đào tạo, khóa, phiên bản chương trình và chính sách áp dụng, kể cả quy tắc chuyển tiếp.
- [ ] Nghĩa vụ truy về người học, học phần, lớp nguồn, kỳ nguồn, lần đăng ký và thành phần đánh giá cụ thể.
- [ ] Yêu cầu, quyết định, phân bổ ca và kết quả có trạng thái riêng; duyệt đơn không hiển thị thành đã có chỗ.
- [ ] Quyết định ghi rõ điều kiện được giữ, phí, hạn bảo lưu điểm và hạn hoàn thành nghĩa vụ; không nhập hai hạn làm một.
- [ ] Ca đích được xác nhận tương thích đề cương và cách ghép điểm cho chương trình của khóa, không chỉ trùng mã học phần.
- [ ] Kiểm tra trùng lịch và sức chứa thực tế trước khi xác nhận, gồm ca thi bắt buộc hoặc lịch đã được phê duyệt.
- [ ] Kiểm thử tranh chỗ cuối chỉ cho một người giữ chỗ; người còn lại có thứ tự chờ và quy tắc mời xác nhận rõ ràng.
- [ ] Gửi lặp yêu cầu không tạo trùng nghĩa vụ hoặc chỗ; tại một thời điểm không giữ hai ca đích cho cùng nghĩa vụ trong mô hình này.
- [ ] Ca bị tổ chức hủy không ghi vắng hoặc tính lượt; hồ sơ chưa có ca thay thế có người phụ trách và bước xử lý trước hạn.
- [ ] Điểm, lượt thi và kết luận vắng được đối soát theo quyết định, có lịch sử điều chỉnh; kết quả quay về đúng đăng ký nguồn chỉ một lần.
- [ ] Học lại, phúc khảo và công nhận tín chỉ được đối soát theo căn cứ riêng trước khi đổi nghĩa vụ, giải phóng chỗ hoặc xét tiên quyết, tốt nghiệp.
- [ ] Danh sách phòng thi chỉ chứa dữ liệu cần thiết; thông báo nêu rõ trạng thái, hạn và hành động tiếp theo của người học.

## Kết luận

Hoãn thi là việc quản lý một nghĩa vụ đánh giá qua thời gian, không phải thao tác đổi ngày. Phân tích tốt phải giữ nguyên nguồn của nghĩa vụ, làm rõ quyền được bảo lưu, tìm được cơ hội thi thực sự phù hợp và đưa kết quả về đúng lần đăng ký.

Ba câu hỏi dùng để rà soát mọi phương án là: **đang nợ điều gì, được thực hiện theo căn cứ nào, và bằng chứng nào cho phép đóng nghĩa vụ?** Nếu một câu chưa có đáp án, hồ sơ chưa thể được coi là hoàn tất.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học, Điều 9 về đánh giá và tính điểm học phần** — Tra căn cứ đánh giá, xử lý vắng đánh giá và việc cơ sở đào tạo cụ thể hóa quy định; đối chiếu phiên bản, văn bản sửa đổi và quy chế trường khi áp dụng. Cổng chính thức để tra theo số văn bản: [Bộ GDĐT](https://moet.gov.vn/).
2. **UCL Academic Manual, mục Extenuating Circumstances** — Tham khảo cách phân biệt đề nghị xem xét hoàn cảnh ngoại lệ, quyết định và phương án đánh giá được hoãn; phải tra phiên bản năm học áp dụng của UCL, không dùng làm quy tắc cho Minh Hải. Cổng chính thức: [UCL Academic Manual](https://www.ucl.ac.uk/academic-manual/).
3. **University of Edinburgh, Special Circumstances Policy và hướng dẫn về Assessment Support** — Tham khảo quản lý minh chứng, thẩm quyền xử lý và hậu quả đánh giá của hoàn cảnh đặc biệt; tra theo tên chính sách và năm học trên cổng trường, không suy thành quyền hoãn tự động tại cơ sở khác. Cổng chính thức: [University of Edinburgh](https://www.ed.ac.uk/).

Các nguồn ngoài Việt Nam chỉ phục vụ đối chiếu cách tổ chức nghiệp vụ. Bộ quy tắc QCT-MH-2027.1 và CS-PHI-MH-2027.1 trong bài là giả định, không phải bản sao hoặc kết luận về hiệu lực của những chính sách được dẫn.

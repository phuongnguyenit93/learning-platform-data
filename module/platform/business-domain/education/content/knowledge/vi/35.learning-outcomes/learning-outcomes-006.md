# Thời hạn chứng chỉ tại mốc xét đầu ra

> **Trọng tâm bài học:** đánh giá thời hạn chứng chỉ theo đúng mốc xét, chương trình áp dụng cho khóa và phiên bản chính sách của cơ sở đào tạo. **Nguyên tắc cốt lõi:** tách hiệu lực chứng chỉ khỏi hạn nhận, hạn xác minh hồ sơ và quyết định công nhận; mọi kết luận phải tái hiện được bằng đúng dữ liệu và quy tắc đã dùng.

## Mục tiêu học tập

- Phân biệt ngày thi, ngày cấp, khoảng hiệu lực, cửa sổ chấp nhận và các hạn xử lý của một đợt xét.
- Xác định chính sách và mốc tham chiếu phù hợp với chương trình, khóa và điều khoản chuyển tiếp.
- Kiểm chứng điều kiện thời gian ở ngày cuối hiệu lực, khi thiếu hạn và khi nguồn sử dụng độ chính xác khác nhau.
- Thiết kế kết quả đánh giá có mã lý do, phiên bản dữ liệu và căn cứ phê duyệt để truy lại quyết định cũ.
- Xử lý việc đổi ngày xét, xác minh muộn và đính chính chứng chỉ mà không sửa mất lịch sử.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một chứng chỉ còn hạn khi sinh viên nộp hồ sơ chưa chắc còn hạn vào ngày cơ sở đào tạo xét chuẩn đầu ra. Ngược lại, chứng chỉ đã hết hạn vào ngày cán bộ mở lại hồ sơ không có nghĩa kết luận trước đó sai, nếu kết luận được lập theo đúng mốc xét và đúng chính sách khi ấy.

Trong quản lý đào tạo, cần tách ba câu hỏi:

1. **Chứng chỉ có thật và được chấp nhận không?** Đúng người sở hữu, đơn vị cấp, loại chứng chỉ, mức điểm và cách xác minh.
2. **Chứng chỉ có hiệu lực tại mốc nào?** Ngày thi, ngày cấp, hạn do bên cấp công bố và cửa sổ chấp nhận riêng của cơ sở đào tạo.
3. **Hồ sơ có đủ điều kiện tham gia đợt xét không?** Nộp đúng hạn, xác minh kịp hạn, thuộc đúng chương trình áp dụng cho khóa và không có trạng thái ngăn xét.

Bài này tập trung vào câu hỏi thứ hai và quan hệ của nó với hai câu còn lại. Không coi một ngày hết hạn là toàn bộ quy tắc chuẩn đầu ra.

> Mọi mã cơ sở, chương trình, chính sách, chứng chỉ, sinh viên và ngày tháng trong ví dụ dưới đây đều là dữ liệu giả định phục vụ học tập. Chúng không mô tả quy chế của một trường hay quy định pháp luật hiện hành.

Sau bài học, người học cần phân tích được mốc tham chiếu, điều kiện biên, phiên bản chính sách và cách xử lý hồ sơ thay đổi; đồng thời chỉ ra dữ liệu cần lưu để giải thích được một kết luận xét đầu ra trong quá khứ.

## 2. Phân biệt các loại thời hạn

| Khái niệm | Ý nghĩa nghiệp vụ | Không được nhầm với |
|---|---|---|
| Ngày thi hoặc ngày đánh giá | Ngày sinh viên thực hiện bài đánh giá của đơn vị cấp | Ngày chứng chỉ bắt đầu được chấp nhận |
| Ngày cấp | Ngày chứng chỉ được phát hành; có thể là căn cứ bắt đầu hiệu lực nếu chính sách quy định | Ngày nộp bản scan |
| Thời điểm bắt đầu hiệu lực | Điểm đầu của khoảng hiệu lực theo nguồn được chính sách lựa chọn | Mặc định luôn bằng ngày thi |
| Hạn của bên cấp | Ngày hoặc thời điểm cuối mà bên cấp xác định chứng chỉ còn hiệu lực, nếu có | Hạn nhận hồ sơ tại trường |
| Cửa sổ chấp nhận của cơ sở đào tạo | Khoảng thời gian cơ sở cho phép dùng chứng chỉ để đáp ứng một chuẩn đầu ra cụ thể | Tuyên bố chứng chỉ hết giá trị ở mọi nơi |
| Hạn nộp minh chứng | Mốc cuối để hồ sơ được nhận vào một đợt xét | Mốc dùng để kiểm tra chứng chỉ còn hạn |
| Hạn xác minh | Mốc cuối để hoàn tất kiểm tra minh chứng trong quy trình của đợt | Ngày cấp hoặc ngày hết hạn |
| Mốc xét hiệu lực | Ngày hoặc thời điểm được chính sách chỉ định để đánh giá còn hạn | Ngày máy chủ chạy tác vụ |
| Thời điểm ghi nhận kết quả | Lúc kết quả được lưu, phê duyệt hoặc sửa đổi | Mốc xét hiệu lực |

Một chứng chỉ không ghi ngày hết hạn vẫn có thể nằm ngoài cửa sổ chấp nhận của cơ sở đào tạo. Ngược lại, nếu chính sách không đặt cửa sổ riêng thì không tự thêm thời hạn chỉ vì hệ thống có sẵn trường “số tháng hiệu lực”.

Cần phân biệt dữ liệu **không có hạn** với dữ liệu **chưa biết hạn**:

- `NO_EXPIRY_CONFIRMED`: nguồn đã được xác minh xác nhận không có hạn của bên cấp.
- `EXPIRY_KNOWN`: có ngày hoặc thời điểm hết hạn được xác minh.
- `EXPIRY_UNKNOWN`: chưa xác định được; không được hiểu thành hiệu lực vô thời hạn.

Các mã này là gợi ý mô hình, không phải bộ mã dùng chung cho mọi cơ sở.

## 3. Chọn đúng chính sách trước khi tính thời hạn

### 3.1. Chính sách phải có phạm vi áp dụng

Quy tắc “chứng chỉ còn hạn tại ngày xét” chỉ đầy đủ khi biết **ai xét, xét chuẩn nào, cho sinh viên thuộc chương trình nào và theo văn bản phiên bản nào**.

Bộ ngữ cảnh tối thiểu gồm:

- Cơ sở đào tạo và đơn vị có thẩm quyền ban hành.
- Chương trình đào tạo, trình độ, hình thức đào tạo nếu có phân biệt.
- Khóa tuyển sinh hoặc nhóm đối tượng được áp dụng.
- Mã chuẩn đầu ra cần đáp ứng.
- Mã và phiên bản chính sách, căn cứ phê duyệt, ngày có hiệu lực.
- Điều khoản chuyển tiếp, ngoại lệ được phê duyệt và phạm vi ngoại lệ.
- Đợt xét và loại mốc được chọn làm ngày tham chiếu.

**Ngày văn bản có hiệu lực không tự quyết định mọi sinh viên phải chuyển sang văn bản mới.** Có thể tồn tại quy định chuyển tiếp giữ chính sách cũ cho một khóa. Khi dữ liệu phạm vi chồng lấn mà không có thứ tự ưu tiên được phê duyệt, hồ sơ cần được làm rõ thay vì tự lấy phiên bản mới nhất.

### 3.2. Ví dụ hai chính sách cùng tồn tại

Cơ sở đào tạo giả định **An Hòa** có hai cấu hình:

| Thuộc tính | Chính sách AH-OUT-K23/v1 | Chính sách AH-OUT-K24/v2 |
|---|---|---|
| Chương trình áp dụng | CT-CNTT-K23/2023.1 | CT-CNTT-K24/2024.2 |
| Khóa thuộc phạm vi | K2023 | K2024 |
| Chuẩn minh họa | Ngoại ngữ đầu ra | Ngoại ngữ đầu ra |
| Mốc kiểm tra còn hạn | Ngày xét ghi trong quyết định mở đợt | Ngày chốt nhận minh chứng của đợt |
| Ngày cuối hiệu lực có được tính không? | Có, nếu nguồn ghi hạn theo ngày | Có, nếu nguồn ghi hạn theo ngày |
| Chứng chỉ không có hạn của bên cấp | Chỉ nhận trong 24 tháng lịch kể từ ngày cấp, theo quy tắc tính đã phê duyệt | Không đặt cửa sổ riêng cho danh mục được v2 chấp nhận |
| Trạng thái chính sách | Được giữ cho K2023 theo điều khoản chuyển tiếp giả định | Áp dụng cho K2024 |

Các dòng này chỉ minh họa sự khác nhau; không tạo thành một chính sách đủ để triển khai. Danh mục chứng chỉ, ngưỡng điểm, phương pháp quy đổi và quyền xử lý ngoại lệ phải được cơ sở định nghĩa riêng.

Một chứng chỉ hết hạn ngày 01/07/2028 có thể đạt điều kiện thời gian của K2024 nếu mốc chốt minh chứng là 30/06/2028, nhưng không đạt điều kiện thời gian của K2023 nếu ngày xét là 15/07/2028. Không cho phép sinh viên K2023 mượn quy tắc có lợi của K2024.

### 3.3. Giữ liên hệ với hồ sơ đào tạo

Chính sách chuẩn đầu ra được tra theo chương trình áp dụng cho sinh viên, không chỉ theo tên ngành hiện tại trên danh mục. Khi chuyển ngành, bảo lưu, quay lại học hoặc điều chỉnh chương trình, cần có quyết định cho biết chương trình và chính sách nào được dùng.

Ngoài ra:

- **Học phần** là đơn vị kiến thức trong chương trình.
- **Lớp học phần** là lần mở để tổ chức dạy học.
- **Kỳ học** là khoảng thời gian tổ chức hoạt động học vụ.
- **Lần đăng ký** gắn sinh viên với một lượt học lớp học phần.
- **Lần thi** là một lần đánh giá có kết quả riêng.

Chứng chỉ bên ngoài là một loại minh chứng khác. Đạt chứng chỉ không tự tạo điểm đạt cho một lần thi, không tự xóa lần học lại và không tự công nhận tín chỉ. Nếu trường cho phép chứng chỉ dùng để miễn học, công nhận tín chỉ hoặc đáp ứng điều kiện tiên quyết, mỗi tác dụng đó cần căn cứ và quyết định nghiệp vụ riêng. Kết quả chuẩn đầu ra cũng không thay thế việc kiểm tra trùng lịch, suất cuối hoặc danh sách chờ của quy trình đăng ký học phần.

## 4. Định nghĩa “còn hạn tại mốc xét” đủ rõ để kiểm chứng

### 4.1. Đầu vào và điều kiện

Gọi:

- `A`: mốc kiểm tra hiệu lực được xác định từ đợt xét và chính sách.
- `S`: điểm bắt đầu hiệu lực theo căn cứ được chính sách chấp nhận.
- `E_issuer`: điểm cuối hiệu lực của bên cấp, nếu có và đã xác minh.
- `E_school`: điểm cuối cửa sổ chấp nhận của cơ sở đào tạo, nếu chính sách có đặt ra.

Với dữ liệu chỉ có **ngày**, nếu chính sách cho tính cả ngày cuối, điều kiện thời gian minh họa là:

```text
S <= A
và (không có E_issuer một cách đã xác minh, hoặc A <= E_issuer)
và (chính sách không đặt E_school, hoặc A <= E_school)
```

Nếu cả hai giới hạn cuối đều tồn tại, phải đồng thời đạt cả hai. Có thể diễn đạt là dùng giới hạn sớm hơn sau khi đã chuẩn hóa cùng ý nghĩa và độ chính xác.

Không áp dụng công thức này khi chưa biết ngày bắt đầu, chưa xác định được hạn, hoặc một nguồn dùng thời điểm còn nguồn khác chỉ dùng ngày mà chưa có quy tắc chuyển đổi. Kết quả khi đó là **chưa đủ dữ liệu kết luận**, không tự coi là đạt.

Điều kiện trên chỉ trả lời về thời gian. Kết luận cuối vẫn cần loại chứng chỉ được chấp nhận, mức điểm, xác minh, trạng thái thu hồi và điều kiện quy trình.

### 4.2. Ngày và thời điểm không phải một kiểu dữ liệu

Giả sử bên cấp ghi “có hiệu lực đến hết ngày 15/07/2028” và chính sách An Hòa chấp nhận cả ngày cuối:

- Mốc xét 15/07/2028: đạt điều kiện hạn cuối.
- Mốc xét 16/07/2028: không đạt.
- Không diễn giải ngày 15/07 thành 00:00 rồi loại hồ sơ trong chính ngày đó.

Nếu nguồn ghi “hết hiệu lực từ 10:00 ngày 15/07/2028, UTC+07:00”, khoảng hiệu lực có cận cuối loại trừ. Xét lúc 10:00 thì chứng chỉ đã hết hiệu lực theo mô tả nguồn đó. Phải giữ thời điểm, múi giờ và quy tắc cận cuối; không cắt bỏ phần giờ để dùng phép so sánh ngày.

Trong ví dụ An Hòa, các hạn chỉ theo ngày được diễn giải theo ngày địa phương **Asia/Ho_Chi_Minh**. Đây là cấu hình giả định của cơ sở, không phải mặc định bắt buộc cho mọi trường. Nếu mốc xét chỉ có ngày nhưng chứng chỉ có hạn theo giờ, cần chính sách quy định thời điểm đại diện hoặc cách xác định tính hợp lệ trong ngày; thiếu quy tắc thì chuyển làm rõ.

### 4.3. Không tự thay “24 tháng” bằng số ngày cố định

Nếu chính sách đặt cửa sổ 24 tháng lịch từ ngày cấp, cần ghi rõ:

- Ngày cấp có được tính là ngày đầu không?
- Ngày kỷ niệm sau 24 tháng có được tính là ngày cuối không?
- Ngày 29/02 hoặc ngày không tồn tại trong tháng đích được xử lý thế nào?
- Nếu bên cấp có hạn rõ ràng thì có dùng đồng thời hai giới hạn không?

Trong ví dụ, chứng chỉ không có hạn của bên cấp, cấp ngày **16/07/2025**, được chính sách K23 chấp nhận **đến hết 16/07/2027**. Mốc xét 15/07/2028 nằm ngoài cửa sổ này.

Không suy ra trường hợp 29/02 từ ví dụ ngày 16/07. Không quy đổi 24 tháng thành 730 ngày nếu văn bản không quy định như vậy. Khi chứng chỉ có ngày hết hạn được xác minh, không tự ghi đè bằng một phép cộng “hai năm” theo trí nhớ.

## 5. Bảng quyết định và tình huống đợt xét

### 5.1. Bảng quyết định về thời gian

| Tình trạng tại mốc A | Kết luận thời gian | Xử lý phù hợp |
|---|---|---|
| A trước điểm bắt đầu hiệu lực | Không đạt | Nêu rõ chưa có hiệu lực tại mốc xét |
| A nằm trong mọi khoảng bắt buộc, đủ dữ liệu | Đạt | Tiếp tục kiểm tra điều kiện khác |
| A sau hạn của bên cấp | Không đạt | Nêu ngày hết hạn và mốc xét |
| A còn trong hạn bên cấp nhưng ngoài cửa sổ trường | Không đạt | Nêu điều khoản cửa sổ chấp nhận của trường |
| A đúng ngày cuối, chính sách cho tính cả ngày cuối | Đạt về cận cuối | Không loại chỉ vì bằng ngày hết hạn |
| Không xác định được A hoặc quy tắc cận cuối | Chưa kết luận | Bổ sung cấu hình chính sách hoặc đợt |
| Hạn chưa biết, không có xác nhận “không có hạn” | Chưa kết luận | Yêu cầu xác minh nguồn, không thay bằng vô hạn |

Một chứng chỉ bị thu hồi hoặc không xác thực có thể không được chấp nhận dù phép kiểm tra khoảng thời gian trả về đạt. Vì vậy cần giữ riêng kết quả “đạt về thời gian” và “được dùng để công nhận chuẩn đầu ra”.

### 5.2. Dữ liệu đợt AH-2028-07

Đợt giả định dành cho chương trình K2023 có cấu hình:

- Chính sách: AH-OUT-K23/v1.
- Ngày xét hiệu lực: **15/07/2028**, chỉ theo ngày, tính cả ngày cuối.
- Hạn nộp minh chứng: **hết 12/07/2028**.
- Hạn hoàn tất xác minh: **hết 14/07/2028**.
- Chỉ phê duyệt hồ sơ đã nộp và xác minh đúng hạn. Hồ sơ còn chờ xác minh không được phê duyệt trong đợt nếu chưa có quyết định ngoại lệ theo thẩm quyền.
- Các chứng chỉ dưới đây đều đúng chủ sở hữu, đủ mức điểm và thuộc danh mục được nhận, trừ vấn đề nêu tại từng dòng.

| Sinh viên | Minh chứng | Dữ kiện | Kết quả cần ghi |
|---|---|---|---|
| SV01 | CC01 | Cấp 15/07/2026, có hiệu lực ngay ngày cấp, hết hạn cuối 15/07/2028; nộp 10/07, xác minh 11/07 | Đạt điều kiện thời gian và tiến độ hồ sơ |
| SV02 | CC02 | Có hiệu lực từ 14/07/2026, hết hạn cuối 14/07/2028; nộp 10/07, xác minh 11/07 | Không đạt thời gian tại ngày xét, dù nộp trước khi hết hạn |
| SV03 | Phiếu kết quả tạm | Thi 30/06/2028, phiếu tạm nộp 11/07; chứng chỉ chỉ được cấp và có hiệu lực từ 16/07/2028 | Không dùng ngày thi thay ngày hiệu lực; v1 giả định không nhận phiếu tạm |
| SV04 | CC04 | Không có hạn bên cấp đã xác minh; cấp 16/07/2025, cửa sổ trường kết thúc 16/07/2027; nộp 10/07, xác minh 11/07 | Không đạt cửa sổ chấp nhận của K23 |
| SV05 | CC05 | Có hiệu lực từ 15/07/2026, hết hạn cuối 15/07/2028; nộp 12/07 nhưng đến 16/07 mới xác minh xong | Đạt thời gian chứng chỉ; không đủ trạng thái xác minh đúng hạn để phê duyệt đợt này |

SV03 không nên bị ghi chung là “hết hạn”: vấn đề là chưa có chứng chỉ được chấp nhận có hiệu lực tại mốc xét. SV05 cũng không nên bị gắn lý do “chứng chỉ hết hạn”, vì như vậy hệ thống hướng dẫn sai cách khắc phục.

Các kết quả trên chưa khẳng định đủ điều kiện tốt nghiệp. Sinh viên vẫn cần đáp ứng các chuẩn khác, khối lượng và cấu trúc tín chỉ theo chương trình, cùng các điều kiện của đợt xét tốt nghiệp được cơ sở quy định.

### 5.3. Sản phẩm mẫu: hồ sơ công nhận chuẩn đầu ra có thể truy vết

**Kịch bản đầu-cuối.** SV01 thuộc CT-CNTT-K23/2023.1 nộp CC01 ngày 10/07/2028; cán bộ xác minh hoàn tất 11/07/2028. Dùng đúng cấu hình AH-OUT-K23/v1 và AH-2028-07 ở trên. Bổ sung giả định riêng cho kịch bản: CC01 không bị thu hồi, danh tính và loại chứng chỉ đã được chấp nhận; ngày 15/07/2028, cán bộ CB01 có thẩm quyền phê duyệt kết quả chuẩn ngoại ngữ cho đợt này. Không có ngoại lệ và không có thay đổi dữ liệu giữa đánh giá và phê duyệt.

Từ hồ sơ tiếp nhận, người xử lý chọn đúng chính sách, đánh giá hai nhóm điều kiện độc lập, rồi trình duyệt trên cùng bộ phiên bản. Sản phẩm đầu ra hoàn chỉnh là bản kết quả và quyết định liên kết sau:

| Trường của bản kết quả DG01 | Giá trị được lưu |
|---|---|
| Đối tượng và chuẩn | SV01; ngoại ngữ đầu ra; CT-CNTT-K23/2023.1 |
| Căn cứ | Cơ sở An Hòa; AH-OUT-K23/v1; cấu hình đợt AH-2028-07 bản r1 |
| Minh chứng đã dùng | CC01 bản e1; có hiệu lực từ 15/07/2026 đến hết 15/07/2028; hạn theo ngày |
| Tiếp nhận và xác minh | Nộp 10/07/2028; xác minh 11/07/2028; trạng thái VERIFIED |
| Mốc so sánh | 15/07/2028; tính cả ngày cuối; ngày địa phương Asia/Ho_Chi_Minh |
| Kết quả thời gian | PASS: mốc xét không trước ngày bắt đầu, không sau hạn bên cấp; không có cửa sổ trường bổ sung cho loại có hạn trong cấu hình minh họa này |
| Điều kiện đợt | ELIGIBLE: nộp không sau 12/07 và xác minh không sau 14/07; đủ điều kiện trình duyệt chuẩn này |
| Quyết định QD01 | APPROVED cho chuẩn ngoại ngữ tại AH-2028-07; CB01 phê duyệt ngày 15/07/2028, tham chiếu DG01 và các bản r1/e1/v1 |
| Giới hạn kết luận | Không phải quyết định tốt nghiệp, không tự tạo điểm học phần hay quyết định công nhận tín chỉ |

Các mã r1, e1, DG01, QD01 và CB01 là định danh giả định của sản phẩm mẫu, không phải yêu cầu đặt mã chung cho mọi cơ sở. Khi người xử lý xem QD01 ngày 20/07/2028, hệ thống vẫn hiển thị mốc đã dùng là 15/07, không tự đổi QD01 thành không đạt chỉ vì ngày xem đã sau hạn.

**Bộ tiêu chí nghiệm thu cho luồng và nhánh biên:**

| Mã | Given: tiền đề | When: tác động | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC01 | Hồ sơ SV01 và cấu hình r1/e1/v1 như trên | Đánh giá tại mốc 15/07/2028 | DG01 ghi PASS và ELIGIBLE, kèm phép so sánh và các phiên bản |
| AC02 | DG01 còn khớp dữ liệu; CB01 đủ thẩm quyền | Phê duyệt chuẩn ngoại ngữ | Lưu QD01 liên kết DG01; không ghi sinh viên đã tốt nghiệp |
| AC03 | SV02 nộp và xác minh đúng hạn nhưng CC02 hết hạn 14/07/2028 | Đánh giá với mốc 15/07/2028 | Ghi FAIL, lý do EXPIRED_BEFORE_REFERENCE_DATE; không cho nộp sớm thay điều kiện thời gian |
| AC04 | SV05 còn hạn tại 15/07 nhưng đến 16/07 mới xác minh xong, chưa có ngoại lệ | Xử lý hồ sơ của đợt AH-2028-07 | Ghi rõ thời gian đạt nhưng không đủ điều kiện phê duyệt đợt; lý do VERIFICATION_CUTOFF_MISSED |
| AC05 | Đợt đổi sang 16/07/2028 sau khi lập DG01 nhưng trước phê duyệt | Cán bộ định dùng DG01 cũ để duyệt | Chặn phê duyệt, yêu cầu đánh giá lại; CC01 không đạt thời gian ở mốc mới và kết quả nháp cũ được liên kết thay thế |

**Ba lựa chọn thiết kế và lý do:**

1. Lưu mốc xét cùng bản cấu hình đợt thay vì gọi ngày hiện tại, vì cùng một chứng chỉ có thể có kết luận khác nhau ở hai đợt mà không kết luận nào sai.
2. Giữ riêng kết quả thời gian, điều kiện tham gia đợt và quyết định công nhận, vì SV02 cần minh chứng còn hạn còn SV05 cần xử lý xác minh muộn theo thẩm quyền; hai người không có cùng cách khắc phục.
3. Khóa căn cứ của quyết định bằng liên kết phiên bản và kiểm tra lại trước duyệt, vì sửa ngày hết hạn hoặc đổi mốc trong lúc chờ duyệt có thể làm kết quả nháp không còn phù hợp.

Nhánh AC04 không được giải quyết bằng cách lùi ngày xác minh. Nếu người có thẩm quyền cho ngoại lệ về hạn xác minh, phải thêm quyết định ngoại lệ và đánh giá lại điều kiện đợt; ngoại lệ đó không kéo dài hiệu lực chứng chỉ.

## 6. Mô hình thông tin để tái hiện một kết luận

### 6.1. Các nhóm dữ liệu cần giữ riêng

| Nhóm | Dữ liệu quan trọng |
|---|---|
| Hồ sơ áp dụng | Sinh viên, khóa, chương trình áp dụng, lịch sử quyết định chuyển chương trình |
| Chính sách | Cơ sở, mã/phiên bản, phạm vi khóa/chương trình, chuẩn đầu ra, quy tắc mốc xét và cận thời gian |
| Chứng chỉ | Mã chứng chỉ, bên cấp, người sở hữu, loại, điểm, ngày thi, ngày cấp, bắt đầu hiệu lực, hạn và độ chính xác ngày/giờ |
| Minh chứng | Tệp hoặc tham chiếu, phiên bản, thời điểm nộp, nguồn xác minh, trạng thái xác minh, lịch sử sửa thông tin |
| Đợt xét | Mã đợt, ngày tham chiếu chính thức, hạn nộp, hạn xác minh, trạng thái đợt |
| Kết quả đánh giá | Sinh viên, chuẩn, chứng chỉ/phiên bản được dùng, chính sách/phiên bản, mốc xét đã dùng, lý do, người hoặc tác vụ đánh giá |
| Quyết định | Người có thẩm quyền, thời điểm phê duyệt, căn cứ ngoại lệ nếu có, kết quả thay thế hoặc bị thay thế |

Một sinh viên có thể nộp nhiều chứng chỉ cho cùng chuẩn. Kết quả cần chỉ rõ dùng chứng chỉ nào; không gộp ngày cấp của chứng chỉ này với ngày hết hạn hoặc điểm của chứng chỉ khác.

Để xử lý minh chứng trùng, có thể dùng bên cấp, mã chứng chỉ và danh tính chủ sở hữu để phát hiện, nhưng không coi tên tệp hoặc số lần tải lên là danh tính chứng chỉ. Quy tắc đối chiếu phải phù hợp đặc điểm mã của từng bên cấp.

### 6.2. Lưu cả thời gian nghiệp vụ và thời gian hệ thống biết sự kiện

Ví dụ CC01 có ngày hết hạn đúng là 15/07/2028, nhưng cán bộ nhập nhầm 15/07/2027 và sửa ngày 20/07/2028:

- **Ngày hết hạn có hiệu lực theo nguồn** là dữ kiện nghiệp vụ của chứng chỉ.
- **Ngày 20/07/2028** là thời điểm hệ thống nhận bản sửa.
- **Ngày 15/07/2028** vẫn là mốc xét của đợt cũ.

Để giải thích quyết định trước khi sửa, cần truy được phiên bản dữ liệu đã dùng. Để xem xét lại theo nguồn đã đính chính, cần tạo một kết quả đánh giá mới gắn với cùng mốc xét cũ và quy trình mở lại được cho phép. Không xóa bản cũ rồi coi như hệ thống luôn biết dữ liệu đúng.

### 6.3. Tách trạng thái để không mất ý nghĩa

Không dùng một cờ `isValid` để đại diện cho toàn bộ hồ sơ. Có thể tách:

```text
verificationStatus: PENDING | VERIFIED | REJECTED
temporalResult: PASS | FAIL | UNDETERMINED
roundEligibility: ELIGIBLE | INELIGIBLE | PENDING
recognitionDecision: NOT_DECIDED | APPROVED | NOT_APPROVED | SUPERSEDED
```

Mỗi cơ sở cần định nghĩa rõ cách chuyển trạng thái và mã lý do. “Không đạt” phải được dùng cùng căn cứ cụ thể, ví dụ:

- `EXPIRED_BEFORE_REFERENCE_DATE`
- `OUTSIDE_INSTITUTION_ACCEPTANCE_WINDOW`
- `NOT_YET_EFFECTIVE_AT_REFERENCE_DATE`
- `EXPIRY_NOT_VERIFIED`
- `VERIFICATION_CUTOFF_MISSED`
- `POLICY_SCOPE_UNRESOLVED`

Không cung cấp tùy chọn sửa ngày hết hạn chỉ để chuyển trạng thái hồ sơ sang đạt.

## 7. Luồng đánh giá và xử lý thay đổi

### 7.1. Luồng cơ bản

```mermaid
flowchart TD
    A["Xác định sinh viên và chương trình áp dụng"] --> B{"Chọn được chính sách đúng phạm vi?"}
    B -->|Chưa| C["Chờ làm rõ phạm vi chính sách"]
    B -->|Có| D["Lấy mốc tham chiếu từ đợt xét"]
    D --> E["Chọn phiên bản minh chứng và kiểm tra xác minh"]
    E --> F{"Đủ dữ liệu để tính khoảng hiệu lực?"}
    F -->|Chưa| G["Ghi chưa kết luận và yêu cầu bổ sung"]
    F -->|Đủ| H["Tính riêng thời gian và điều kiện đợt"]
    H --> I{"Đủ mọi điều kiện trình duyệt?"}
    I -->|Không| J["Ghi từng lý do và xử lý theo chính sách"]
    I -->|Có| K{"Các phiên bản còn khớp lúc duyệt?"}
    K -->|Không| L["Chặn duyệt và đánh giá lại"]
    L --> A
    K -->|Có| M["Người có thẩm quyền phê duyệt và lưu căn cứ"]
```

Nhánh đủ dữ liệu để tính không đồng nghĩa đã xác minh đạt. Bước H vẫn phải kiểm tra xác minh, tiến độ hồ sơ, loại chứng chỉ và các điều kiện còn lại; chỉ nhánh đủ mọi điều kiện mới được trình duyệt. Sơ đồ không tự phê duyệt ngoại lệ ở nhánh J.

1. Xác định sinh viên, chuẩn cần xét và chương trình áp dụng.
2. Chọn đúng chính sách theo phạm vi và điều khoản chuyển tiếp.
3. Lấy mốc tham chiếu từ cấu hình đợt, không lấy ngày hiện tại của máy.
4. Chọn phiên bản minh chứng được phép sử dụng; kiểm tra đúng hạn nộp và xác minh.
5. Kiểm tra loại chứng chỉ, mức điểm, danh tính, nguồn xác minh và trạng thái ngăn sử dụng.
6. Tính riêng kết quả thời gian với quy tắc cận và độ chính xác được phê duyệt.
7. Lập kết quả, nêu các lý do độc lập và chuyển người có thẩm quyền quyết định.
8. Khi phê duyệt, bảo đảm phiên bản đợt, chính sách, minh chứng vẫn là các phiên bản đã đánh giá.

Có thể tiếp tục tính kết quả thời gian cho một hồ sơ đang chờ xác minh để hỗ trợ xử lý, nhưng phải thể hiện đó là kết quả dự kiến từ dữ liệu chưa xác minh, không phải kết luận đủ điều kiện.

### 7.2. Các thay đổi cần đánh giá lại có kiểm soát

| Sự kiện | Ảnh hưởng cần phân tích |
|---|---|
| Đổi ngày xét từ 15/07 sang 16/07/2028 | Nếu v1 lấy ngày xét làm mốc, CC01 có thể đổi từ đạt sang không đạt; cần đánh giá lại và thay thế kết quả nháp |
| Cán bộ xem hồ sơ ngày 20/07 | Không tự thay mốc 15/07 bằng ngày xem; kết luận cũ được hiển thị theo ngữ cảnh cũ |
| Mở đợt mới ngày 15/08 | Tạo đánh giá theo đợt mới; không tự sao chép cờ đạt từ đợt tháng 7 |
| Ban hành chính sách mới | Kiểm tra phạm vi và chuyển tiếp trước khi áp dụng; không sửa lịch sử bằng chính sách hiện tại |
| Sinh viên nộp chứng chỉ mới | Thêm minh chứng và đánh giá theo quy tắc nhận bổ sung; không đổi ngày của chứng chỉ cũ |
| Bên cấp đính chính hạn | Xác minh, tạo phiên bản dữ liệu mới, xác định kết quả nào được phép mở lại |
| Bên cấp thông báo thu hồi | Xác định phạm vi, thời điểm tác dụng và quy trình xem xét của trường; không tự suy ra hủy mọi quyết định đã ban hành |

Nếu ngày xét chính thức chưa chốt, hệ thống chỉ nên đưa kết quả dự kiến cùng ngày giả định. Không công bố “đã đạt” như quyết định chính thức dựa trên một mốc dự kiến có thể đổi.

Khi có sửa dữ liệu hoặc đổi ngày trong lúc cán bộ phê duyệt, cần chặn việc dùng bản đánh giá cũ để phê duyệt bản dữ liệu mới. Thông báo phù hợp là “Đợt xét hoặc minh chứng đã thay đổi; cần đánh giá lại”, không âm thầm chấp thuận kết quả cũ.

### 7.3. Công nhận rồi có phải nộp lại không?

Cần hỏi cơ sở đào tạo đang quản lý một trong hai cơ chế nào:

- **Kiểm tra lại tại từng đợt:** mỗi đợt dùng mốc riêng và kiểm tra lại chứng chỉ.
- **Công nhận chuẩn đầu ra một lần:** quyết định công nhận tiếp tục có giá trị theo phạm vi chính sách, trừ các trường hợp mở lại được quy định.

Hai cơ chế cho kết quả khác nhau khi chứng chỉ hết hạn sau lần công nhận. Không suy ra “chứng chỉ hết hạn thì tự động mất chuẩn đầu ra” hoặc “đạt một lần thì có giá trị mãi”. Đây là điều khoản phải xác nhận theo cơ sở và phiên bản chính sách.

Cũng không đồng nhất quyết định công nhận chuẩn với quyết định công nhận tín chỉ. Một quyết định về tín chỉ đã tích lũy phải được xử lý theo quy trình riêng; không tự xóa tín chỉ khi hạn chứng chỉ thay đổi.

## 8. Phúc khảo, đính chính và ngoại lệ

Trong phạm vi bài này, sinh viên có thể đề nghị xem xét kết quả xét đầu ra; việc đó khác với phúc khảo điểm của một lần thi học phần.

### 8.1. Đính chính dữ liệu

Nếu hồ sơ bị loại do nhập sai hạn, việc sửa phải có nguồn đối chiếu. Sau sửa:

- Giữ lịch sử giá trị trước/sau và người xác nhận.
- Dùng đúng mốc của đợt đang được xem xét lại.
- Tạo kết quả thay thế có liên kết tới kết quả cũ.
- Áp dụng quy trình chấp nhận khiếu nại hoặc mở lại hồ sơ của cơ sở.

Nếu đợt cũ không cho mở lại, hệ thống phải phản ánh quyết định xử lý của người có thẩm quyền, không tự đổi mốc sang đợt mới để làm hồ sơ đạt.

### 8.2. Kết quả thi được điều chỉnh

Giả sử bên cấp sửa điểm hoặc cấp lại chứng chỉ sau phúc khảo. Cần phân biệt:

- Sửa lỗi trên chứng chỉ gốc nhưng vẫn giữ thời gian hiệu lực gốc.
- Chứng chỉ thay thế có ngày cấp mới nhưng không kéo dài hạn.
- Một chứng chỉ mới với khoảng hiệu lực mới được nguồn xác minh xác nhận.

Không mặc định cấp lại đồng nghĩa được tính lại thời hạn. Nếu chính sách trường dùng ngày cấp để tính cửa sổ riêng, phải quy định dùng ngày cấp gốc hay ngày cấp lại trong từng trường hợp, tránh việc cấp lại tạo ra một cửa sổ mới ngoài ý định chính sách.

### 8.3. Ngoại lệ được phê duyệt

Ngoại lệ cần ghi rõ:

- Áp dụng cho sinh viên, chuẩn và đợt nào.
- Bỏ qua điều kiện nào, ví dụ hạn nộp, chứ không mặc nhiên bỏ qua hạn chứng chỉ.
- Người phê duyệt và căn cứ thẩm quyền.
- Thời điểm hiệu lực và giới hạn áp dụng.

Không biến một ngoại lệ cá nhân thành quy tắc chung cho toàn khóa. Ngoại lệ cho SV05 được xác minh muộn cũng không làm CC02 của SV02 trở lại còn hạn.

## 9. Thông tin cần hiển thị cho người xử lý và sinh viên

Một màn hình có ích cần đưa các mốc cạnh nhau:

```text
Chuẩn: Ngoại ngữ đầu ra
Chương trình: CT-CNTT-K23/2023.1
Chính sách: AH-OUT-K23/v1
Đợt: AH-2028-07
Mốc kiểm tra hiệu lực: 15/07/2028
Chứng chỉ: CC02
Có hiệu lực đến hết: 14/07/2028
Xác minh: Hoàn tất 11/07/2028
Kết luận thời gian: Không đạt
Lý do: Chứng chỉ hết hạn trước ngày xét.
```

Thông báo hướng tới cách khắc phục hợp lệ: xem đợt khác, bổ sung chứng chỉ phù hợp trong thời hạn cho phép hoặc yêu cầu đính chính khi dữ liệu sai. Không hứa “nộp lại bản scan là được” khi chứng chỉ thực sự đã quá hạn.

Với SV05, thông báo phải chỉ ra vấn đề xác minh sau hạn, không dùng thông báo của CC02. Với dữ liệu chưa rõ, nên ghi “Chưa đủ dữ liệu để kết luận hạn hiệu lực” và việc cần bổ sung, thay vì “Không đạt ngoại ngữ”.

Cảnh báo sắp hết hạn cũng nên tính theo mốc xét dự kiến hoặc chính thức. Chỉ báo “còn 20 ngày tính từ hôm nay” có thể bỏ sót việc ngày xét nằm sau hạn chứng chỉ. Cảnh báo không phải quyết định công nhận.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng ngày nộp để kết luận CC02 còn hạn | Nhầm hạn tiếp nhận với mốc xét; hồ sơ nộp sớm được thông qua sai | Sai: so hạn với 10/07. Đúng: v1 lấy 15/07 nên CC02 hết hạn 14/07 bị loại về thời gian |
| Đánh dấu mọi chứng chỉ không ghi hạn là vô thời hạn | Gộp dữ liệu chưa biết với không có hạn đã xác minh; bỏ sót cửa sổ trường | Tách EXPIRY_UNKNOWN và NO_EXPIRY_CONFIRMED; xác minh nguồn trước rồi mới áp dụng cửa sổ K23 |
| Đổi ngày hết hạn theo ngày cấp lại | Mặc định phát hành lại đồng nghĩa hiệu lực mới; kéo dài cửa sổ sai | Lưu ngày cấp gốc, ngày cấp lại và xác nhận hiệu lực riêng; chỉ thay hạn khi có căn cứ của nguồn và chính sách |
| Áp v2 cho mọi sinh viên khi văn bản mới có hiệu lực | Bỏ qua phạm vi khóa và chuyển tiếp; K2023 bị xét bằng mốc của K2024 | Chọn chính sách bằng chương trình áp dụng và quyết định chuyển tiếp; chồng lấn chưa rõ thì chờ làm rõ |
| Tính lại quyết định cũ bằng ngày cán bộ mở màn hình | Không lưu mốc tham chiếu; kết luận lịch sử tự biến đổi | Giữ mốc 15/07 và bộ phiên bản trong QD01; đánh giá theo đợt mới phải tạo kết quả riêng |
| Ghi SV05 “chứng chỉ hết hạn” hoặc sửa ngày xác minh cho kịp hạn | Gộp điều kiện thời gian với tiến độ hồ sơ; hướng dẫn sai và mất tính trung thực của lịch sử | Ghi riêng temporalResult và mã VERIFICATION_CUTOFF_MISSED; xử lý ngoại lệ có thẩm quyền hoặc đợt khác |
| Duyệt kết quả nháp dù đợt đã đổi ngày | Không kiểm tra phiên bản lúc phê duyệt; quyết định dựa trên căn cứ cũ | So bản đợt, minh chứng và chính sách với đánh giá; lệch bất kỳ bản nào phải đánh giá lại trước duyệt |

## Bài thực hành

Năm bài sau là năm ca độc lập, không cộng dồn thay đổi giữa các bài. Mỗi bài dùng cơ sở An Hòa, chương trình CT-CNTT-K23/2023.1, chính sách AH-OUT-K23/v1; mốc gốc 15/07/2028, hạn nộp hết 12/07, hạn xác minh hết 14/07, tính cả ngày cuối. Trừ dữ kiện được nêu riêng, chứng chỉ đúng người, đủ điểm, thuộc danh mục, không bị thu hồi và không có ngoại lệ.

### Bài 1. So sánh hai cận cuối

**Đầu vào:** CC01 có hiệu lực 15/07/2026–15/07/2028; CC02 có hiệu lực 14/07/2026–14/07/2028. Cả hai hạn theo ngày, nộp 10/07/2028 và xác minh 11/07/2028.

**Đầu ra:** lập hai dòng gồm phép so sánh với mốc xét, kết quả thời gian, điều kiện đợt và thông báo lý do. Giải thích vì sao nộp trước hạn không làm hai kết quả giống nhau.

### Bài 2. Đổi mốc ngay trước phê duyệt

**Đầu vào:** CC01 có hiệu lực từ 15/07/2026 đến hết 15/07/2028, nộp ngày 10/07/2028, xác minh ngày 11/07/2028; đã có đánh giá nháp PASS tại mốc 15/07/2028. Trước phê duyệt, đợt đổi mốc chính thức sang 16/07/2028; hạn nộp và hạn xác minh giữ nguyên.

**Đầu ra:** xác định kết quả mới của CC01, cách xử lý bản nháp và điều kiện chặn duyệt. Nêu nhóm hồ sơ cần rà soát khi mốc thay đổi, không tự sửa hạn chứng chỉ.

### Bài 3. Xác minh muộn nhưng chứng chỉ còn hạn

**Đầu vào:** SV05 nộp CC05 ngày 12/07/2028, chứng chỉ có hiệu lực 15/07/2026–15/07/2028, nhưng hoàn tất xác minh ngày 16/07/2028. Mốc đợt vẫn là 15/07, chưa có ngoại lệ được duyệt.

**Đầu ra:** ghi riêng kết quả thời gian, điều kiện đợt, mã lý do và thông báo cho sinh viên; đề xuất đường xử lý hợp lệ mà không thay đổi thời điểm xác minh thực tế.

### Bài 4. Thiếu dữ liệu về hạn

**Đầu vào:** SV06 nộp bản scan chứng chỉ ngày 10/07/2028; ngày cấp 01/06/2027, có hiệu lực từ ngày cấp, ô ngày hết hạn để trống, chưa xác minh được bên cấp có quy định hạn hay không. v1 chỉ đặt cửa sổ 24 tháng cho loại đã xác minh không có hạn bên cấp.

**Đầu ra:** chọn trạng thái hạn và kết quả thời gian phù hợp; liệt kê dữ liệu cần bổ sung trước khi tính cửa sổ trường. Viết thông báo không đánh đồng thiếu dữ liệu với không đạt ngoại ngữ.

### Bài 5. Thiết kế hồ sơ đánh giá lại sau đính chính

**Đầu vào:** ngày 20/07/2028, nguồn đã xác minh đính chính hạn CC02 từ 14/07 thành hết 14/08/2028; ngày bắt đầu vẫn 14/07/2026. Hồ sơ gốc đã nộp 10/07 và xác minh 11/07. Cơ sở cho phép mở lại đợt AH-2028-07 với mốc gốc 15/07/2028 và chấp nhận bản đính chính cho hồ sơ này; các điều kiện khác giữ nguyên.

**Đầu ra:** thiết kế một bản ghi đánh giá thay thế gồm mốc, bản minh chứng cũ/mới, chính sách, căn cứ mở lại, kết quả mới và quan hệ với bản cũ. Nêu việc cần làm nếu đính chính xuất hiện trong lúc cán bộ đang phê duyệt.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** CC01 có 15/07/2026 ≤ 15/07/2028 ≤ 15/07/2028 nên PASS; nộp và xác minh đúng hạn nên đủ điều kiện trình duyệt chuẩn. CC02 có mốc 15/07/2028 > hạn 14/07/2028 nên FAIL về thời gian dù tiến độ hồ sơ đạt. Thông báo CC02 phải nêu EXPIRED_BEFORE_REFERENCE_DATE. v1 dùng ngày xét, không dùng ngày nộp để quyết định còn hạn.
2. **Bài 2:** đánh giá mới của CC01 là FAIL vì 16/07 sau 15/07. Không giữ cờ đạt cũ hoặc sửa hạn; đánh dấu bản nháp bị thay thế và liên kết bản mới. Chặn duyệt do phiên bản đợt không khớp với bản đánh giá. Rà soát toàn bộ hồ sơ thuộc phạm vi thay mốc để tính lại hoặc xác nhận không đổi, đặc biệt hồ sơ có cận hiệu lực giữa hai mốc; không chỉ tính lại người chủ động hỏi.
3. **Bài 3:** theo dữ kiện hạn được cung cấp, temporalResult là PASS tại 15/07, nhưng không đủ điều kiện phê duyệt đợt vì hoàn tất xác minh sau 14/07; trước khi xác minh xong, kết quả thời gian chỉ là dự kiến. Ghi VERIFICATION_CUTOFF_MISSED, không ghi hết hạn chứng chỉ. Có thể xin xử lý hồ sơ muộn theo thẩm quyền hoặc tham gia đợt khác và đánh giá lại; không tự sửa ngày xác minh, không mặc định chắc chắn được ngoại lệ.
4. **Bài 4:** dùng EXPIRY_UNKNOWN và temporalResult UNDETERMINED. Cần xác minh danh tính chứng chỉ, quy tắc bắt đầu/hết hiệu lực của nguồn, hoặc xác nhận không có hạn, cùng độ chính xác ngày/giờ. Không thể lấy ô trống làm NO_EXPIRY_CONFIRMED để tự tính cửa sổ. Thông báo: “Chưa đủ dữ liệu xác định hạn; cần xác minh quy định của bên cấp trước khi kết luận”, vì chưa đủ căn cứ không đồng nghĩa sinh viên không đạt năng lực.
5. **Bài 5:** bản mới dùng 15/07/2028, không dùng ngày sửa 20/07. Lưu CC02 bản trước hạn 14/07 và bản sau hạn 14/08, nguồn đính chính, thời điểm tiếp nhận sửa, AH-OUT-K23/v1, phiên bản đợt gốc, căn cứ cho phép mở lại và liên kết kết quả cũ bị thay thế. Kết quả thời gian mới PASS; hồ sơ được xử lý tiếp theo quy trình mở lại, không giả định lần xác minh bản đính chính đã diễn ra ngày 11/07. Nếu có sửa đồng thời lúc phê duyệt, chặn duyệt bản đánh giá cũ, lập lại đánh giá trên bản mới rồi trình người có thẩm quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng thông tin “chứng chỉ còn hạn” vẫn chưa đủ kết luận sinh viên được công nhận chuẩn đầu ra?
2. Hạn do bên cấp và cửa sổ chấp nhận của trường khác nhau ở ý nghĩa nào?
3. Vì sao không được tự chuyển “hết hiệu lực từ 10:00” thành “còn hạn đến hết ngày”?
4. Một sinh viên K2024 viện dẫn AH-OUT-K24/v2 để đề nghị áp dụng cho bạn K2023. Phải kiểm tra gì trước khi đổi chính sách?
5. Sau khi chuẩn đã được công nhận, chứng chỉ hết hạn. Những điều khoản nào quyết định có phải xét lại không?
6. Tại sao cấp lại chứng chỉ sau phúc khảo không tự tạo một cửa sổ chấp nhận mới?
7. Công nhận chuẩn đầu ra bằng chứng chỉ có tự xóa lần học lại hoặc cộng tín chỉ cho sinh viên không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Còn hạn chỉ là một điều kiện. Còn phải kiểm tra đúng chủ sở hữu, loại và điểm được nhận, nguồn xác minh, trạng thái thu hồi, điều kiện đợt và quyết định đúng thẩm quyền; một kết quả PASS về thời gian không thay các bước đó.
2. Hạn bên cấp mô tả hiệu lực theo nguồn phát hành; cửa sổ trường giới hạn việc sử dụng cho một chuẩn tại cơ sở và chính sách cụ thể. Chứng chỉ ngoài cửa sổ trường không có nghĩa đã hết giá trị ở mọi nơi.
3. Nguồn theo giờ có cận cuối và múi giờ cụ thể; cắt bỏ giờ có thể kéo dài hiệu lực sai. Phải giữ độ chính xác và quy tắc cận, hoặc làm rõ cách so sánh với mốc xét chỉ có ngày trước khi kết luận.
4. Kiểm tra chương trình áp dụng, phạm vi khóa, điều khoản chuyển tiếp và quyết định chuyển chương trình/chính sách nếu có. Không đổi chỉ vì v2 mới hơn hoặc cho kết quả có lợi hơn.
5. Cần biết cơ chế xét lại từng đợt hay công nhận một lần, phạm vi giá trị quyết định, điều kiện mở lại hoặc thu hồi. Hết hạn sau công nhận không tự trả lời được có phải nộp lại hay không.
6. Cấp lại có thể chỉ là thay bản in hoặc sửa điểm với hiệu lực gốc được giữ nguyên. Phải xác nhận hiệu lực thực và quy định dùng ngày cấp gốc/cấp lại của trường, nếu không sẽ vô tình gia hạn ngoài ý định chính sách.
7. Không. Chứng chỉ là minh chứng cho một chuẩn; lần đăng ký, lần thi và công nhận tín chỉ là đối tượng/quyết định khác. Chỉ xử lý miễn học hoặc công nhận tín chỉ nếu có căn cứ, phạm vi và quyết định riêng theo chương trình áp dụng.

</details>

## Checklist nghiệm thu

Trước khi coi quy tắc thời hạn đủ rõ để triển khai, cần trả lời được:

- [ ] Đã xác định cơ sở, chuẩn đầu ra, chương trình áp dụng, khóa và phiên bản chính sách chưa?
- [ ] Có quy tắc chọn chính sách khi chuyển chương trình hoặc có điều khoản chuyển tiếp không?
- [ ] Mốc kiểm tra là mốc nào, lấy từ đâu, đã chính thức hay chỉ dự kiến?
- [ ] Ngày thi, ngày cấp, ngày bắt đầu hiệu lực có được phân biệt không?
- [ ] Hạn bên cấp và cửa sổ chấp nhận của trường có được kiểm tra riêng không?
- [ ] Đã định nghĩa tính cả ngày cuối, tháng lịch, năm nhuận, độ chính xác và múi giờ chưa?
- [ ] Đã tách “không có hạn được xác minh” khỏi “chưa biết hạn” chưa?
- [ ] Hạn nộp và hạn xác minh có ảnh hưởng gì tới đợt xét?
- [ ] Có thể tái hiện kết quả bằng đúng phiên bản minh chứng, chính sách và đợt đã dùng không?
- [ ] Đổi ngày xét, sửa hạn, cấp lại hoặc thu hồi chứng chỉ sẽ kích hoạt quy trình nào?
- [ ] Có cơ chế ngăn phê duyệt bản đánh giá đã lỗi thời không?
- [ ] Thông báo nêu đúng lý do, không gộp hết thành “chứng chỉ hết hạn” chưa?
- [ ] Đã làm rõ công nhận một lần hay xét lại từng đợt, và tách riêng với công nhận tín chỉ chưa?

**Điểm cốt lõi:** hạn chứng chỉ chỉ có ý nghĩa khi gắn với đúng mốc xét, đúng chương trình và đúng phiên bản chính sách của cơ sở đào tạo. Kết luận cần giữ được căn cứ tại thời điểm ra quyết định, thay vì phụ thuộc ngày người xử lý mở hồ sơ.

## Tài liệu tham khảo

- **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học** ([cổng thông tin Bộ](https://moet.gov.vn)). Tra cứu nội dung công nhận tốt nghiệp, công nhận kết quả học tập và chuyển đổi tín chỉ để phân biệt quyết định đầu ra với quyết định về tín chỉ; đối chiếu văn bản sửa đổi, tình trạng hiệu lực và quy chế cụ thể của cơ sở khi áp dụng thực tế.
- **Bộ Giáo dục và Đào tạo — Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo** ([Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn)). Tra cứu yêu cầu về chuẩn đầu ra và chương trình đào tạo; nguồn này không thay thế điều khoản riêng của trường về hạn chứng chỉ hoặc mốc xét cho từng khóa.
- **ETS — TOEFL iBT, thông tin chính thức về kết quả và hiệu lực điểm** ([ETS TOEFL](https://www.ets.org/toefl.html)). Tra cứu mục về thời gian hiệu lực và việc sử dụng/báo cáo điểm của bên cấp khi phân tích minh chứng; quy tắc bên cấp không tự quyết định cửa sổ chấp nhận của cơ sở đào tạo.

Các nguồn trên phục vụ tra cứu loại quy định và đối chiếu bản chính thức; không nguồn nào xác lập chính sách giả định AH-OUT-K23/v1. Khi triển khai, phải bổ sung văn bản được cơ sở phê duyệt, danh mục chứng chỉ chấp nhận và điều khoản chuyển tiếp đúng phạm vi khóa.

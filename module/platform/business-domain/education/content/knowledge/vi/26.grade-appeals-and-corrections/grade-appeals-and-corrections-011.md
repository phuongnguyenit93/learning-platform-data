# Nghiệm thu sửa điểm sau khi đã cấp bảng điểm xác nhận

> **Trọng tâm bài học:** Nghiệm thu đồng thời kết quả học tập đã sửa, chuỗi bảng điểm đã cấp và việc xử lý các nơi đã dùng dữ liệu cũ. **Nguyên tắc cốt lõi:** Chỉ chấp nhận từng phần khi có bằng chứng đúng cơ sở đào tạo, chương trình của khóa và phiên bản chính sách; điểm nguồn đúng không đồng nghĩa tài liệu thay thế và mọi tác động đã hoàn tất.

## Mục tiêu học tập

- Xác định đúng học phần, lớp học phần, kỳ học, lần đăng ký và lần thi thuộc quyết định sửa điểm.
- Tính lại điểm học phần, tín chỉ đạt và trung bình theo chính sách áp dụng, không cộng trùng các nguồn đáp ứng cùng yêu cầu chương trình.
- Thiết kế tiêu chí đối chiếu giữa dữ liệu học vụ, bảng điểm thay thế, sổ cấp và kết quả tra cứu.
- Phân loại tác động lên học tiếp, học lại, công nhận tín chỉ và các quyết định đã sử dụng điểm cũ mà không mở rộng thẩm quyền sửa điểm.
- Lập kết luận nghiệm thu theo từng mức, kèm bằng chứng, ngoại lệ và phần việc còn mở.

## 1. Bài toán: sửa đúng điểm chưa có nghĩa là xử lý xong bảng điểm

Một điểm học phần đã được dùng để cấp bảng điểm xác nhận không còn chỉ là dữ liệu trong sổ điểm. Nó đã đi vào một tài liệu có số phát hành, người xác nhận, thời điểm cấp và có thể đã được sinh viên dùng để nộp hồ sơ học tiếp, xin học bổng hoặc chứng minh kết quả học tập.

Vì vậy, nghiệm thu sửa điểm phải chứng minh đồng thời:

1. Điểm mới đúng quyết định được phê duyệt và đúng đối tượng học vụ.
2. Kết quả học tập và các chỉ số phụ thuộc được tính lại đúng chính sách áp dụng.
3. Bảng điểm đã cấp vẫn truy vết được nguyên trạng; tài liệu thay thế có quan hệ rõ ràng với bản cũ.
4. Người tra cứu, người xử lý hồ sơ và các hệ thống nhận dữ liệu không tiếp tục hiểu nhầm bản cũ là bản đang có hiệu lực.
5. Các tác động chưa xử lý xong được ghi nhận, giao trách nhiệm và không bị che bởi trạng thái “hoàn thành”.

Đây là bài học về nghiệp vụ giáo dục của mô-đun **BUSINESS_DOMAIN_EDUCATION**, không phải quy trình kiểm thử phần mềm chung. Trọng tâm là quyết định học vụ, hồ sơ điểm, tín chỉ, bảng điểm xác nhận và bằng chứng nghiệm thu.

> Mọi mã cơ sở đào tạo, chính sách, ngưỡng điểm và số liệu dưới đây đều là giả định của **Cơ sở đào tạo Minh Hòa**, mã **MH**. Khi áp dụng thực tế phải thay bằng quy chế của cơ sở đào tạo, đúng phiên bản, phạm vi chương trình, khóa và thời điểm hiệu lực. Không coi các ngưỡng ví dụ là quy định chung của ngành giáo dục.

## 2. Những đối tượng phải phân biệt trước khi nghiệm thu

| Đối tượng | Ý nghĩa trong nghiệp vụ | Sai lầm phải tránh |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục, có mã, số tín chỉ và cách đánh giá theo phiên bản | Sửa điểm cho mọi người học cùng mã học phần |
| Lớp học phần | Một lần tổ chức dạy học phần trong một kỳ, có giảng viên, lịch và danh sách học | Nhầm lớp học phần của kỳ trước hoặc lớp song song |
| Kỳ học | Khung thời gian tổ chức học và tổng hợp kết quả | Gắn ngày sửa điểm vào kỳ hiện tại rồi làm lệch kết quả kỳ gốc |
| Lần đăng ký học phần | Quan hệ của sinh viên với một lượt học cụ thể, gồm học lần đầu hoặc học lại | Biến sửa điểm thành một lần đăng ký mới |
| Lần thi | Một lượt dự thi thuộc lần đăng ký, có thể có nhiều lượt theo chính sách | Ghi đè điểm thi lại khi quyết định chỉ sửa lần thi đầu |
| Kết quả học phần | Kết quả tổng hợp từ các thành phần và lần thi hợp lệ của một lần đăng ký | Nhầm điểm thành phần với điểm tổng kết |
| Kết quả được chọn tính | Kết quả được chính sách chọn để tính tích lũy, điểm trung bình hoặc xét điều kiện | Cộng cả lần học cũ và lần học lại thành hai lần có tín chỉ |
| Bảng điểm xác nhận | Tài liệu đã được cấp, có phạm vi dữ liệu và thông tin phát hành | Coi bản PDF đã ký như màn hình có thể sửa tại chỗ |
| Quyết định sửa điểm | Căn cứ có thẩm quyền cho phép thay đổi đối tượng, giá trị và lý do cụ thể | Coi yêu cầu của sinh viên hay bảng tính của giảng viên là quyết định cuối cùng |

Một yêu cầu chỉ có “sửa điểm Cấu trúc dữ liệu cho sinh viên A” là chưa đủ. Cần xác định ít nhất cơ sở đào tạo, hồ sơ học tập/chương trình của sinh viên, mã học phần, kỳ học, lớp học phần, lần đăng ký, lần thi hoặc thành phần điểm và quyết định cho phép sửa.

Nếu sinh viên học hai chương trình, cùng một kết quả có thể tham gia hai cách đối sánh khác nhau. Nghiệm thu phải kiểm tra từng hồ sơ chương trình chịu ảnh hưởng, không suy rằng sửa đúng một bảng điểm là tất cả bảng điểm của sinh viên đều đúng.

## 3. Chốt phiên bản chính sách và phạm vi tác động

### 3.1. Không dùng một “quy chế hiện hành” cho mọi quyết định

Một hồ sơ sửa điểm có thể cần nhiều phiên bản khác nhau:

| Nhóm chính sách | Câu hỏi cần trả lời |
|---|---|
| Chương trình áp dụng cho khóa | Học phần này đáp ứng yêu cầu nào, bao nhiêu tín chỉ, có được dùng làm điều kiện tiên quyết không? |
| Đánh giá học phần | Trọng số, điều kiện đạt, làm tròn và cách chọn lần thi là gì? |
| Học lại, học cải thiện | Khi có nhiều lần đăng ký, kết quả nào được tính và tín chỉ được ghi nhận mấy lần? |
| Phúc khảo, sửa sai | Ai được phê duyệt, căn cứ nào hợp lệ, có được điều chỉnh sau chốt điểm hay sau cấp bảng điểm không? |
| Cấp và thay thế bảng điểm | Tài liệu cũ được đánh dấu thế nào, ai ký lại, khi nào cấp bản thay thế? |
| Sử dụng kết quả | Điều kiện học tiếp, học bổng, cảnh báo học vụ, học phí hoặc xét tốt nghiệp dùng dữ liệu ở mốc nào? |

Ngày nhập lại điểm không tự động quyết định phiên bản đánh giá phải dùng. Ví dụ, một kết quả của kỳ cũ có thể vẫn phải tính theo trọng số đã áp dụng ở kỳ đó; thủ tục phát hành bảng điểm thay thế lại dùng quy trình phát hành đang có hiệu lực. Nếu có quy định hồi tố, phải chỉ ra điều khoản chuyển tiếp và quyết định áp dụng, không tự chọn quy tắc thuận lợi hơn.

### 3.2. Hồ sơ phiên bản cho tình huống Minh Hòa

- Hồ sơ sinh viên: **SV-24017**, chương trình **Kỹ thuật phần mềm**, khóa **K2024**.
- Chương trình áp dụng: **CT-KTPM-2024.1**.
- Quy tắc đánh giá và chọn kết quả: **MH-DG-2026.1**, áp dụng cho kỳ **2026-HK1**.
- Quy trình sửa sai và phê duyệt: **MH-SD-2026.2**, áp dụng cho hồ sơ xử lý từ ngày 01/09/2026.
- Quy trình cấp, thay thế và tra cứu bảng điểm: **MH-BD-2026.1**.
- Trường hợp được phê duyệt là sửa lỗi nhập điểm từ chứng từ gốc, không phải mở thêm một lần thi và không phải công nhận tín chỉ từ cơ sở khác.

Trong hồ sơ nghiệm thu phải lưu mã phiên bản và căn cứ áp dụng của từng chính sách. Việc chỉ ghi tên một văn bản mà không biết phiên bản nào đã dùng sẽ khiến người đối chiếu không tái lập được kết quả.

## 4. Sản phẩm mẫu: nghiệm thu bảng điểm đã được dùng trước khi phát hiện sai điểm

### 4.1. Dữ liệu trước thay đổi

| Thuộc tính | Giá trị |
|---|---|
| Học phần | **CTDL-201**, Cấu trúc dữ liệu, 3 tín chỉ |
| Lớp học phần | **LHP-CTDL-261-02** |
| Kỳ học | **2026-HK1** |
| Lần đăng ký | **DK-24017-CTDL-01**, học lần đầu |
| Lần thi cần sửa | **THI-DK01-L1** |
| Điểm quá trình | 6,0 |
| Điểm thi đang lưu | 3,0 |
| Điểm thi đúng theo chứng từ và quyết định | 5,0 |
| Quyết định sửa điểm | **SD-2026-042**, đã được người có thẩm quyền phê duyệt |
| Bảng điểm đã cấp | **BD-24017-008**, phiên bản dữ liệu **V1**, cấp ngày 20/09/2026 |
| Phạm vi bảng điểm | Kết quả tích lũy của chương trình Kỹ thuật phần mềm đến hết 2026-HK1 |

Theo chính sách giả định **MH-DG-2026.1**:

- Điểm tổng kết = 40% điểm quá trình + 60% điểm thi hợp lệ.
- Tính từ dữ liệu gốc rồi làm tròn điểm học phần đến một chữ số thập phân.
- Đạt khi điểm tổng kết từ 5,0 và điểm thi từ 4,0 trở lên.
- Điểm trung bình ví dụ dùng thang 10, có trọng số tín chỉ; hiển thị hai chữ số thập phân.
- Một lần học không đạt vẫn nằm trong mẫu số tính trung bình theo phạm vi ví dụ này.
- Chỉ cộng tín chỉ đạt một lần cho cùng yêu cầu chương trình.
- Tình huống chính chưa có lần học lại, miễn học hoặc công nhận tín chỉ cho CTDL-201.

Bảng điểm V1 đã được sinh viên tải về. Hồ sơ cấp phát ghi nhận đã gửi một bản qua kênh xác nhận của trường cho đơn vị nhận **R-01**. Ngoài kênh đó, trường chưa biết sinh viên có tự chuyển tiếp tài liệu cho ai khác hay không.

Ngày 02/10/2026, trường phê duyệt SD-2026-042 sau khi đối chiếu phiếu điểm gốc. Quyết định chỉ cho sửa điểm của **THI-DK01-L1** từ 3,0 thành 5,0, rồi tính lại kết quả của lần đăng ký tương ứng.

### 4.2. Kết quả kỳ vọng có thể tính độc lập

Điểm học phần trước sửa:

```text
6,0 × 40% + 3,0 × 60% = 4,2
Kết quả: không đạt; tín chỉ đạt của học phần = 0.
```

Điểm học phần sau sửa:

```text
6,0 × 40% + 5,0 × 60% = 5,4
Điểm thi 5,0 ≥ 4,0 và tổng kết 5,4 ≥ 5,0.
Kết quả: đạt; tín chỉ đạt của học phần = 3.
```

Các học phần khác trong phạm vi bảng điểm có tổng **15 tín chỉ**, đều đạt, với tổng tích “điểm học phần × tín chỉ” bằng **105,0**. Mẫu số trung bình là 18 tín chỉ, gồm cả CTDL-201:

| Chỉ số | Trước sửa | Sau sửa |
|---|---:|---:|
| Tổng tích điểm có trọng số | 105,0 + 4,2 × 3 = 117,6 | 105,0 + 5,4 × 3 = 121,2 |
| Tín chỉ trong mẫu số trung bình | 18 | 18 |
| Điểm trung bình chưa làm tròn | 6,5333… | 6,7333… |
| Điểm trung bình hiển thị | 6,53 | 6,73 |
| Tổng tín chỉ đạt | 15 | 18 |

Không suy ra điểm trung bình thang 4 bằng cách lấy 6,73 chia cho 2,5. Nếu bảng điểm có thang 4, phải tính riêng theo bảng quy đổi và quy tắc chọn kết quả của đúng phiên bản chính sách.

Các số trên là giá trị kỳ vọng của tình huống chính. Không cộng thêm dữ liệu của các biến thể học lại ở phần sau.

### 4.3. Bộ tiêu chí đầu-cuối và kết luận nghiệm thu mẫu

Đầu vào là quyết định SD-2026-042, chứng từ của THI-DK01-L1, dữ liệu trước sửa, V1 nguyên trạng và hồ sơ cấp phát đã nêu. Đầu ra nghiệp vụ là bộ tiêu chí chấp nhận dưới đây, dùng để nghiệm thu từ quyết định đến thay thế tài liệu và đóng tác động; không phải lệnh cho hệ thống tự sửa điểm hoặc tự liên hệ R-01.

| Mã | Cho trước | Khi đối chiếu | Kết quả bắt buộc và bằng chứng |
|---|---|---|---|
| AC-01 | Quyết định đã duyệt, dữ liệu đang là 3,0 | Kiểm tra cơ sở MH, SV-24017, CT-KTPM-2024.1, kỳ, lớp, DK-01 và THI-DK01-L1 | Khớp toàn bộ định danh và phiên bản chính sách; lưu quyết định, chứng từ, dữ liệu trước sửa; không thay lần thi khác |
| AC-02 | Chứng từ cho phép điểm thi 5,0, quá trình vẫn 6,0 | Tính theo MH-DG-2026.1 | Tổng kết 5,4, đạt; trung bình 6,73 và 18 tín chỉ đạt; có phép tính độc lập và lịch sử trước–sau |
| AC-03 | Kết quả nguồn đã được người có trách nhiệm chấp nhận | Lập và xác nhận BD-24017-009 V2 | V2 đúng chương trình, phạm vi đến 2026-HK1, điểm 5,4, trung bình 6,73, 18 tín chỉ đạt; có ngày cấp mới và tham chiếu BD-24017-008 V1 |
| AC-04 | V2 đã phát hành thành công | So sánh tệp nhận được, sổ cấp và cổng tra cứu | V1 còn nguyên trạng nhưng được ghi đã bị thay thế; V2 hiện hành trong chuỗi này; mã V1 cho biết quan hệ thay thế, không âm thầm đổi tệp |
| AC-05 | Sinh viên và R-01 là các lượt cấp phát đã xác định, có căn cứ chia sẻ | Chuyển thông tin thay thế qua kênh được phép và đối soát | Có bằng chứng gửi, tiếp nhận và xác nhận thay thế của R-01 nếu MH-BD-2026.1 yêu cầu; không ghi đã nhận khi chỉ có bằng chứng gửi |
| AC-06 | CTDL-201 nay đạt theo CT-KTPM-2024.1 | Rà soát danh sách tác động và bàn giao đúng đơn vị | Bộ kiểm tra tiên quyết nhận kết quả đúng; không tự đăng ký GTNC-301, vượt suất, bỏ trùng lịch, hủy học lại, hoàn phí hoặc đảo quyết định học bổng |
| AC-07 | Đã hoàn tất đối soát các tác động xác định trong phạm vi hồ sơ | Người nghiệm thu xem bằng chứng và ngoại lệ | Kết luận riêng cho dữ liệu, tài liệu và tác động; ghi giới hạn chưa biết các bản sinh viên tự chuyển tiếp, không tuyên bố thu hồi mọi bản sao |

**Kết luận mẫu cho nhánh thành công:** Mức A đạt khi AC-01–02 và kiểm tra không đổi ngoài phạm vi đã đủ bằng chứng. Mức B đạt khi AC-03–05, sổ cấp và tra cứu nhất quán, sinh viên nhận hướng dẫn. Mức C đạt khi AC-06–07 chứng minh không còn đầu việc bắt buộc chưa giải quyết trong danh sách tác động đã xác định. Mỗi kết luận phải gắn người chấp nhận, thời điểm và tham chiếu bằng chứng; chưa có bằng chứng thì để chờ, không ký kết luận mẫu như sự kiện đã xảy ra. Ba mức được giải thích chi tiết ở phần 14.

Ba lựa chọn thiết kế cần bảo vệ:

1. **Tách lần thi khỏi lần đăng ký:** Quyết định sửa THI-DK01-L1, rồi mới tính lại DK-01; nhờ vậy không biến sửa sai thành thi lại hoặc học lại và không làm mất lịch sử học tập.
2. **Tách dữ liệu hiện tại khỏi tài liệu đã phát hành:** Bảo toàn V1 và phát hành V2 có quan hệ thay thế để người xác minh biết bản nào đã từng được cấp, bản nào đang dùng, thay vì sửa lén bản đã ký.
3. **Tách hoàn thành thành ba mức:** Có thể chấp nhận điểm đúng trước khi đối soát nơi nhận xong; cách này vừa không giữ điểm sai, vừa không che việc thay thế tài liệu hoặc xử lý quyền lợi còn mở.

**Nhánh ngoại lệ:** Nếu AC-02 đạt nhưng phát hành V2 thất bại, giữ kết quả nguồn đúng và lịch sử sửa, ghi mức A đạt nếu đủ các bằng chứng khác; mức B chờ phát hành, mức C chưa đóng. Không đánh dấu V1 đã được thay thế bởi một V2 chưa phát hành, không tiếp tục cấp V1 như bình thường và không hoàn nguyên điểm về 3,0 chỉ để làm cho PDF cũ khớp. Khi xử lý lại phải kiểm tra đã có V2 hợp lệ hay chưa để tránh cấp trùng.

## 5. Đóng băng bằng chứng cũ, không đóng băng quyền sửa sai

Trước khi áp dụng điểm mới, cần giữ đủ dữ liệu để giải thích “đã cấp gì” và “vì sao thay đổi”:

- Dữ liệu điểm trước sửa, điểm thành phần, kết quả tổng hợp và lịch sử chốt điểm.
- Quyết định SD-2026-042 cùng chứng từ gốc, phạm vi phê duyệt và người phê duyệt.
- Bản tài liệu BD-24017-008 V1 đúng như đã phát hành, không tạo lại từ dữ liệu hiện tại.
- Số phát hành, thời điểm, người ký/xác nhận, phạm vi kết quả, mã tra cứu và bằng chứng toàn vẹn của V1.
- Thông tin cấp phát cho sinh viên và R-01 đã được trường ghi nhận.
- Danh sách các kết quả phụ thuộc đã biết, thời điểm dữ liệu được sử dụng và đơn vị chịu trách nhiệm xử lý.

Một bản chụp màn hình điểm cũ không thay thế được bản bảng điểm đã cấp. Màn hình có thể không thể hiện chữ ký, số phát hành, phạm vi chương trình hoặc các chú thích của tài liệu gốc.

Ngược lại, giữ nguyên V1 để lưu vết không có nghĩa là tiếp tục công nhận V1 như bản hiện hành. **Lưu trữ lịch sử** và **trạng thái sử dụng của tài liệu** là hai việc khác nhau.

## 6. Ranh giới phê duyệt và trách nhiệm nghiệm thu

| Vai trò nghiệp vụ | Trách nhiệm chính | Không được mặc nhiên làm |
|---|---|---|
| Đơn vị quản lý điểm/khoa | Xác nhận chứng từ và đúng lần thi, cung cấp căn cứ sửa | Tự đổi nội dung quyết định đã phê duyệt |
| Người có thẩm quyền học vụ | Phê duyệt phạm vi và giá trị sửa theo chính sách MH-SD-2026.2 | Phê duyệt ngoài phạm vi thẩm quyền |
| Đơn vị quản lý đào tạo | Kiểm tra tính lại kết quả, tín chỉ, điều kiện chương trình | Coi điểm tăng là tự động đủ tốt nghiệp |
| Đơn vị cấp bảng điểm | Đối chiếu nội dung, cấp bản thay thế và quản lý quan hệ V1–V2 | Sửa tệp đã phát hành dưới cùng một phiên bản |
| Đơn vị vận hành hồ sơ | Đối soát các nơi nhận dữ liệu và theo dõi việc thay thế | Tuyên bố đã thu hồi mọi bản sao khi không có bằng chứng |
| Người nghiệm thu được phân công | Đối chiếu bằng chứng và chốt các mức hoàn thành | Chấp nhận kết quả chỉ vì tác vụ kỹ thuật báo thành công |

Cách phân công và yêu cầu tách người nhập với người duyệt phụ thuộc mô hình của cơ sở đào tạo. Trong ví dụ MH, người nhập điểm sửa không đồng thời là người chấp nhận cuối cùng.

Yêu cầu của sinh viên có thể khởi tạo hồ sơ, nhưng không tự cấp quyền sửa. Tương tự, một thư báo “điểm đã sửa” không đủ làm căn cứ cấp bảng điểm thay thế khi thiếu quyết định có thẩm quyền.

## 7. Luồng nghiệm thu từ quyết định đến bản thay thế

```mermaid
flowchart TD
    A[Quyết định sửa điểm hợp lệ] --> B[Chốt phạm vi và lưu bằng chứng V1]
    B --> C[Sửa đúng lần thi và tính lại lần đăng ký]
    C --> D[Đối chiếu kết quả chương trình và các tác động]
    D --> E{Kết quả nguồn đã được chấp nhận?}
    E -->|Chưa| F[Dừng phát hành và làm rõ sai lệch]
    E -->|Rồi| G[Lập bảng điểm thay thế V2 từ dữ liệu đã chốt]
    G --> H[Kiểm tra, xác nhận và phát hành V2]
    H --> I[Cập nhật trạng thái V1 và quan hệ thay thế]
    I --> J[Thông báo, chuyển bản đúng qua kênh được phép]
    J --> K[Đối soát nơi nhận và đóng hồ sơ theo từng mức]
```

### 7.1. Nhận quyết định và kiểm tra điều kiện đầu vào

Chỉ chuyển sang sửa khi xác định được:

- Quyết định thuộc cơ sở MH và hồ sơ SV-24017.
- Trạng thái quyết định đã có hiệu lực, không bị hủy hoặc thay thế.
- Nội dung chỉ rõ THI-DK01-L1, điểm cũ 3,0, điểm mới 5,0 và căn cứ sửa.
- Quyền sửa sau chốt điểm, sau phát hành bảng điểm đã được chính sách và thẩm quyền bao phủ.
- Không có một hồ sơ sửa khác đang ghi vào cùng kết quả mà chưa được phân xử.
- Chứng từ, dữ liệu đang lưu và phiên bản dự kiến sửa khớp nhau.

Nếu dữ liệu đang là 4,0 trong khi quyết định yêu cầu đổi từ 3,0 sang 5,0, không được coi đó là sai lệch nhỏ rồi ghi đè. Có thể một quyết định khác đã được áp dụng. Phải đối chiếu chuỗi thay đổi trước khi tiếp tục.

### 7.2. Sửa đúng kết quả nguồn

Sau thao tác phải thấy:

- Điểm của THI-DK01-L1 là 5,0.
- Điểm quá trình 6,0 không thay đổi.
- Kết quả DK-24017-CTDL-01 là 5,4 và đạt.
- Lớp, kỳ, lần đăng ký, lần thi vẫn giữ nguyên định danh.
- Điểm của sinh viên khác, lớp khác và các lần thi khác không đổi.
- Giá trị cũ vẫn truy vết được, gắn với quyết định và thời điểm sửa.

Việc mở khóa sổ điểm nếu cần phải có phạm vi và đóng lại sau xử lý. Không chấp nhận mở khóa cả kỳ rồi để các điểm ngoài hồ sơ có thể tiếp tục thay đổi mà không kiểm soát.

### 7.3. Tính lại và kiểm tra phạm vi chương trình

Đối chiếu 5,4, 18 tín chỉ đạt và trung bình 6,73 với phép tính độc lập ở phần 4. Đồng thời kiểm tra học phần vẫn khớp CT-KTPM-2024.1, không tự thay bằng phiên bản danh mục hoặc số tín chỉ mới của khóa khác.

Nếu có nhiều kết quả cùng đáp ứng một yêu cầu chương trình, cần xác định kết quả được chọn theo chính sách. Sửa dữ liệu nguồn không đồng nghĩa kết quả vừa sửa chắc chắn trở thành kết quả được dùng cho mọi chỉ số.

### 7.4. Lập, xác nhận và phát hành bản thay thế

Theo quy trình giả định MH-BD-2026.1:

- V2 có định danh phát hành riêng **BD-24017-009**, tham chiếu thay thế **BD-24017-008 V1**.
- V2 ghi thời điểm cấp mới, không dùng lại ngày cấp V1 để làm như chưa từng có thay đổi.
- Phạm vi vẫn là chương trình Kỹ thuật phần mềm đến hết 2026-HK1.
- V2 thể hiện điểm 5,4, kết quả đạt, tín chỉ và trung bình đã tính lại.
- V2 chỉ được phát hành sau khi người có trách nhiệm xác nhận nội dung.
- Sau khi V2 phát hành thành công, V1 được ghi nhận là **đã bị thay thế** trong sổ cấp và kết quả tra cứu; tệp V1 gốc vẫn được bảo toàn.

Một cơ sở khác có thể dùng chứng nhận điều chỉnh hoặc thủ tục khác. Khi đó, tiêu chí nghiệm thu phải theo thủ tục được cơ sở ấy cho phép, không áp dụng máy móc cách đánh số V2 của ví dụ.

## 8. Tính nhất quán của bảng điểm đã phát hành

### 8.1. Ba thứ phải khớp nhau

1. **Dữ liệu học vụ được chấp nhận:** kết quả nguồn và các chỉ số đã chốt.
2. **Nội dung tài liệu:** bảng điểm mà sinh viên nhận và người có thẩm quyền xác nhận.
3. **Sổ cấp và tra cứu:** trạng thái tài liệu, số phát hành và quan hệ thay thế.

Không chấp nhận các trạng thái lệch như:

- Màn hình sinh viên hiển thị 5,4 nhưng PDF V2 vẫn ghi 4,2.
- PDF ghi 6,73 nhưng màn hình tra cứu của chính V2 vẫn ghi 6,53.
- V1 và V2 cùng hiện là bản hiện hành của cùng một chuỗi thay thế.
- Mã tra cứu của V1 âm thầm mở tệp V2 và làm mất khả năng kiểm chứng bản đã cấp.
- V2 có điểm mới nhưng vẫn giữ tổng tín chỉ đạt 15.
- Tài liệu V2 lấy thêm kết quả kỳ sau, dù yêu cầu chỉ thay bảng điểm đến hết 2026-HK1.

Nếu có các bảng điểm độc lập với phạm vi khác nhau, không buộc mọi bảng điểm của sinh viên cùng chung một trạng thái. Chỉ những tài liệu thực sự chứa dữ liệu chịu ảnh hưởng mới nằm trong chuỗi thay thế của hồ sơ này.

### 8.2. Chữ ký hợp lệ không đồng nghĩa nội dung còn hiện hành

Tệp V1 có thể vẫn chứng minh được rằng nó đúng là tài liệu trường đã cấp tại thời điểm trước sửa. Điều đó không tự làm V1 trở thành bản hiện hành sau khi V2 thay thế.

Nghiệm thu cần phân biệt:

- Bằng chứng về nguồn phát hành và tính toàn vẹn của tệp.
- Trạng thái sử dụng của tài liệu trong sổ cấp của trường.
- Bản nào được dùng cho hồ sơ đang được đối chiếu.

Không sửa nội dung tệp V1 đã ký rồi giữ nguyên danh tính tài liệu. V2 phải có bước xác nhận/phát hành riêng phù hợp quy trình. Nếu cần xử lý chữ ký hoặc chứng thư, đó là một phạm vi riêng có thẩm quyền; không suy rằng mọi sửa điểm đều kéo theo việc thu hồi chứng thư của người ký.

### 8.3. Khoảng chuyển tiếp phải có cách ứng xử rõ

Trong lúc điểm nguồn đã sửa nhưng V2 chưa phát hành:

- Không tiếp tục cấp thêm V1 như thể không có hồ sơ điều chỉnh.
- Cơ chế tra cứu và nhân sự trả lời xác minh phải nhận biết hồ sơ đang xử lý theo chính sách MH.
- Nếu chưa có bản thay thế hợp lệ, không thông báo rằng sinh viên đã có V2.
- Khi phát hành V2 lỗi, giữ hồ sơ ở trạng thái chờ xử lý, không đánh dấu hoàn tất chỉ vì tính lại điểm đã thành công.

Nếu V2 đã phát hành mà việc cập nhật tra cứu hoặc sổ cấp thất bại, đây là sự cố cần khắc phục và đối soát. Không xóa V2 khỏi lịch sử để che việc phát hành đã xảy ra.

## 9. Kiểm chứng tác động học vụ, không tự động mở rộng quyết định

| Phạm vi tác động | Điều cần nghiệm thu | Điều không được tự suy ra |
|---|---|---|
| Điều kiện tiên quyết | CT-KTPM-2024.1 ghi CTDL-201 đạt là một điều kiện vào GTNC-301; kết quả mới phải được bộ kiểm tra nhận diện đúng | Có quyền tự ghi danh vào mọi lớp GTNC-301 |
| Lịch và chỉ tiêu lớp | Nếu sau sửa có yêu cầu đăng ký mới, vẫn kiểm tra lịch, hạn đăng ký, suất và danh sách chờ | Điểm sửa tạo một suất học ưu tiên hoặc cho vượt lịch |
| Học lại | Kiểm tra lựa chọn kết quả giữa các lần đăng ký theo chính sách | Xóa lần học lại hoặc đổi điểm của lần đó |
| Công nhận tín chỉ | Kiểm tra kết quả được công nhận đã đáp ứng cùng yêu cầu nào, có trùng tín chỉ không | Tự hủy quyết định công nhận hay cộng thêm 3 tín chỉ lần nữa |
| Cảnh báo học vụ, học bổng | Xác định lần xét và mốc dữ liệu nào sử dụng V1 hoặc kết quả cũ | Tự đảo quyết định đã ban hành mà không có quy trình cho phép |
| Học phí | Xác định khoản thu nào thực sự phụ thuộc vào trạng thái học lại hoặc đăng ký | Điểm tăng đương nhiên được hoàn học phí |
| Xét tốt nghiệp | Chạy lại các điều kiện trong phạm vi được giao và lập danh sách chênh lệch | Đạt một học phần là tự động đủ tốt nghiệp hoặc tự thay bằng |
| Báo cáo và trao đổi dữ liệu | Xác định nơi nhận điểm cũ và việc cập nhật đã được chấp nhận hay chưa | Tác vụ gửi thành công nghĩa là bên nhận đã thay dữ liệu |

### Ví dụ về điều kiện học tiếp

Sau sửa, SV-24017 đạt CTDL-201 nên vượt qua điều kiện tiên quyết này đối với GTNC-301 theo CT-KTPM-2024.1. Tuy nhiên, việc đăng ký một lớp GTNC-301 ở 2026-HK2 vẫn là giao dịch nghiệp vụ khác.

Nếu có hai sinh viên tranh suất cuối, kết quả sửa điểm không cho phép nhận cả hai. Nếu lớp đã đầy, việc vào danh sách chờ và chuyển lên khi có suất phải theo chính sách xếp hàng của MH. Nếu trùng lịch, phải có cách xử lý đúng quy định; không bỏ kiểm tra vì sinh viên vừa được sửa điểm.

Nghiệm thu hồ sơ sửa điểm chỉ cần chứng minh dữ liệu điều kiện học tiếp đã đúng và các tác động được chuyển xử lý đúng nơi. Chỉ thực hiện đăng ký, hủy học hoặc hoàn phí nếu có thẩm quyền và phạm vi công việc riêng cho hành động đó.

### Ví dụ về một quyết định đã sử dụng dữ liệu cũ

Nếu sinh viên đã bị loại khỏi một đợt học bổng trên cơ sở dữ liệu trước sửa, hồ sơ phải ghi nhận đợt xét đó là tác động cần đánh giá. Đơn vị học bổng xác định khả năng xét lại theo chính sách của đợt.

Điểm nguồn có thể đã được nghiệm thu trong khi việc xét lại học bổng còn chờ. Không nên vì vậy quay điểm về sai; cũng không được tuyên bố mọi quyền lợi đã được khôi phục.

## 10. Trường hợp biến thể: học lại và công nhận tín chỉ

Các ca dưới đây độc lập với số liệu của tình huống chính, dùng để kiểm tra ranh giới nghiệp vụ.

### 10.1. Đã có một lần đăng ký học lại

Giả sử cùng sinh viên còn có **DK-24017-CTDL-02** ở kỳ sau, điểm tổng kết 6,0, đạt. Chính sách giả định cho ca này chọn kết quả đủ điều kiện cao nhất để tính tích lũy.

Khi sửa DK-01 từ 4,2 thành 5,4:

- DK-01 phải thể hiện lịch sử sửa và kết quả 5,4.
- DK-02 vẫn là 6,0, không được đổi thành 5,4.
- Kết quả được chọn tính tích lũy vẫn là DK-02, nếu không có điều kiện loại trừ khác.
- Tín chỉ của yêu cầu CTDL-201 vẫn chỉ được tính một lần.
- Một bảng điểm chỉ ghi kết quả được chọn có thể không đổi con số; một bảng điểm liệt kê từng lần học có thể phải cập nhật dòng DK-01.

Vì vậy, phải tìm bảng điểm bị ảnh hưởng theo **nội dung và phạm vi đã cấp**, không chỉ theo việc trung bình tích lũy có thay đổi hay không.

### 10.2. Đã có kết quả công nhận tín chỉ

Giả sử trước đó đã có quyết định **CN-117** công nhận 3 tín chỉ tương đương CTDL-201. Không cộng tín chỉ đạt thành 6 chỉ vì nay DK-01 cũng đạt.

Cần kiểm tra quyết định công nhận, ánh xạ vào CT-KTPM-2024.1 và quy tắc chọn kết quả được dùng. Việc điểm nội bộ được sửa không tự hủy CN-117. Nếu chính sách yêu cầu chọn lại nguồn đáp ứng hoặc sửa bảng điểm, phải có bằng chứng và thẩm quyền tương ứng.

### 10.3. Điểm sửa giảm thay vì tăng

Bộ nghiệm thu cũng cần ca điểm giảm. Không chỉ kiểm tra trường hợp có lợi cho sinh viên.

Nếu điểm mới làm mất điều kiện đạt, phải xác định lại tín chỉ, điều kiện học tiếp và các quyết định đã dùng kết quả cũ. Việc hủy một đăng ký đã được chấp nhận hay xử lý một quyết định tốt nghiệp không được thực hiện ngầm qua bước tính lại điểm. Phải tách tác động tự tính theo quy chế với quyết định hành chính cần thẩm quyền và thông báo riêng.

## 11. Ma trận ca nghiệm thu tối thiểu

| Mã | Tình huống và thao tác | Kết quả cần có |
|---|---|---|
| NT-01 | Áp dụng SD-2026-042 cho đúng THI-DK01-L1 | Điểm thi 5,0; DK-01 tổng kết 5,4, đạt; các định danh không đổi |
| NT-02 | Đối chiếu số liệu tình huống chính | Trung bình 6,73; 18 tín chỉ đạt; không dùng cách quy đổi thang 4 tùy ý |
| NT-03 | Kiểm tra sinh viên, lớp và lần thi lân cận | Không có thay đổi ngoài phạm vi quyết định |
| NT-04 | Dữ liệu điểm hiện tại khác điểm cũ trong quyết định | Chặn hoặc chuyển đối chiếu; không ghi đè mù |
| NT-05 | Hai hồ sơ cùng sửa một kết quả | Phát hiện xung đột phiên bản, chỉ áp dụng sau khi xác định quyết định có hiệu lực |
| NT-06 | Gửi lại cùng một yêu cầu đã áp dụng | Không sinh lần đăng ký, lần thi, lịch sử áp dụng hay tài liệu thay thế trùng không cần thiết |
| NT-07 | Xem lại V1 sau phát hành V2 | Tệp gốc còn nguyên; tra cứu ghi đã bị thay thế và chỉ rõ bản thay thế theo quyền xem |
| NT-08 | Đối chiếu V2 và sổ cấp | Đúng sinh viên, chương trình, phạm vi đến 2026-HK1, điểm và chỉ số; số phát hành mới, ngày cấp mới |
| NT-09 | Tạo V2 từ dữ liệu nguồn đã đổi tiếp sau lúc duyệt | Phát hiện lệch phiên bản; không phát hành tài liệu khác dữ liệu đã được xác nhận |
| NT-10 | Phát hành V2 lỗi sau khi sửa điểm | Điểm đúng được bảo toàn; hồ sơ chưa hoàn tất; không báo V2 đã cấp |
| NT-11 | V2 đã cấp nhưng tra cứu còn V1 hiện hành | Ghi nhận sự cố, chặn hoàn thành phát hành, đối soát đến khi nhất quán |
| NT-12 | Thông báo cho R-01 thất bại | Có tác vụ xử lý lại và bằng chứng lỗi; không ghi đã nhận hoặc đã thay thế |
| NT-13 | Có DK-02 điểm 6,0 theo ca học lại độc lập | DK-02 không đổi; chọn kết quả đúng chính sách; không cộng trùng tín chỉ |
| NT-14 | Có CN-117 theo ca công nhận độc lập | Không tự hủy quyết định; không cộng tín chỉ kép cho cùng yêu cầu |
| NT-15 | Điểm giảm làm mất điều kiện đã sử dụng | Có danh sách tác động và hồ sơ xử lý có thẩm quyền, không âm thầm hủy các quyết định liên quan |
| NT-16 | Bản sao ngoài kênh cấp phát chưa xác định được người nhận | Ghi rõ giới hạn kiểm soát; không kết luận đã thu hồi toàn bộ bản sao |
| NT-17 | Người không có thẩm quyền yêu cầu sửa hoặc xem chứng từ | Không sửa, không lộ hồ sơ; yêu cầu được chuyển đúng quy trình |
| NT-18 | Tác động lên tiên quyết và yêu cầu đăng ký lớp đầy/trùng lịch | Nhận diện điểm mới nhưng vẫn giữ kiểm tra lịch, suất và danh sách chờ |

Chạy lại một yêu cầu không có nghĩa là phát hành lại tài liệu lần nữa. Nếu cần cấp thêm bản sao hợp lệ của V2, đó phải là nghiệp vụ cấp bản sao được quản lý riêng, không phải một V3 giả tạo do tác vụ sửa điểm bị lặp.

## 12. Bằng chứng nào đủ để chấp nhận?

Không chỉ ghi “PASS” trong danh sách. Mỗi nhóm tiêu chí cần đối chiếu được:

| Nhóm | Bằng chứng cần lưu trong hồ sơ nghiệm thu |
|---|---|
| Đúng căn cứ | Quyết định, chứng từ, thẩm quyền, phiên bản chính sách và phạm vi sửa |
| Đúng kết quả | Dữ liệu trước–sau, phép tính độc lập, kết quả chọn lần học/lần thi |
| Đúng phạm vi | Danh sách đối tượng thay đổi và xác nhận không tác động ngoài phạm vi |
| Đúng bảng điểm | V1 nguyên trạng, V2 đã xác nhận, sổ cấp và kết quả tra cứu đối chiếu |
| Đúng tác động | Danh sách quyết định/hệ thống phụ thuộc, trạng thái xử lý, người phụ trách |
| Đúng cấp phát | Kênh gửi, người nhận có căn cứ, tài liệu đã gửi, bằng chứng gửi/nhận và việc xử lý thất bại |
| Đúng đóng hồ sơ | Người chấp nhận, thời điểm, ngoại lệ còn mở và quyết định cho phép đóng từng mức |

Bằng chứng “tác vụ chạy không lỗi” chỉ chứng minh thao tác đã chạy. Bằng chứng “email đã gửi” chưa chứng minh người nhận đã thay tài liệu trong hồ sơ của họ. Một dấu thời gian xử lý hàng đợi cũng chưa chứng minh hệ thống học bổng đã nạp kết quả mới.

Khi chia sẻ chứng từ, chỉ cung cấp phần cần cho vai trò nhận. Đơn vị xác minh bảng điểm không nhất thiết được xem toàn bộ bài thi, lý do phúc khảo hoặc dữ liệu cá nhân khác của sinh viên.

## 13. Thông báo và đối soát bản đã cấp

### 13.1. Với sinh viên

Theo quy trình MH, sinh viên được thông báo qua kênh xác thực của trường về:

- Kết quả nào đã sửa và căn cứ quyết định.
- Bảng điểm V1 đã bị thay thế bằng V2.
- Cách nhận bản hợp lệ và cách xác minh.
- Cách đề nghị trường xử lý các nơi đã nhận V1.
- Những tác động học vụ còn đang được xem xét, nếu có.

Không yêu cầu sinh viên tự sửa con số trên bản PDF cũ. Không dùng lời nhắn “cứ dùng bản cũ cũng được” trong khi tài liệu đã bị thay thế.

### 13.2. Với đơn vị đã nhận tài liệu

Hồ sơ R-01 cần phân biệt ít nhất:

```text
Đã xác định người nhận
→ Đã có căn cứ và thẩm quyền chuyển bản thay thế
→ Đã gửi V2 cùng thông tin thay thế phù hợp
→ Đã có bằng chứng người nhận tiếp nhận
→ Đã xác nhận thay thế trong hồ sơ, nếu quy trình yêu cầu
```

Không liên hệ một bên thứ ba mới chỉ vì có thể họ đã từng nhận bảng điểm. Trước khi gửi dữ liệu, phải xác định mục đích, người nhận, thẩm quyền và phạm vi chia sẻ theo chính sách của cơ sở đào tạo và yêu cầu của sinh viên.

Trường kiểm soát được sổ cấp, cổng tra cứu và kênh phát hành của mình, nhưng không thể chứng minh mọi bản giấy hoặc bản sao sinh viên tự chuyển tiếp đã biến mất. Biên bản phải ghi đúng giới hạn ấy. Khi biết thêm nơi nhận cần xử lý, cập nhật hồ sơ tác động thay vì khẳng định sai rằng việc thu hồi đã tuyệt đối hoàn tất.

## 14. Các mức hoàn thành và điều kiện dừng nghiệm thu

Một trạng thái duy nhất “đã sửa” dễ che khuất công việc còn lại. Với hồ sơ này, nên phân biệt ba kết quả:

### Mức A: Đã chấp nhận sửa kết quả học tập

Đạt khi quyết định hợp lệ, điểm nguồn và tính lại đã đúng, có bằng chứng trước–sau, đúng phạm vi. Việc đạt mức A chưa nói rằng V2 đã phát hành.

### Mức B: Đã hoàn tất thay thế tài liệu trong phạm vi trường kiểm soát

Đạt khi V2 đã xác nhận và phát hành, V1 được đánh dấu theo đúng chính sách, sổ cấp/tra cứu khớp, sinh viên nhận được hướng dẫn và các lượt cấp qua kênh trường đã được đối soát hoặc xử lý ngoại lệ có thẩm quyền.

Chỉ chấp nhận ngoại lệ khi quy trình cho phép và người có thẩm quyền ghi rõ lý do. Không dùng ngoại lệ để hợp thức hóa V1 và V2 cùng hiện hành hay V2 còn sai điểm.

### Mức C: Đã đóng toàn bộ tác động được xác định

Đạt khi các đơn vị phụ thuộc đã hoàn tất phần việc của mình hoặc có quyết định xử lý cuối cùng, và không còn đầu việc bắt buộc chưa được giải quyết trong phạm vi hồ sơ.

Nếu R-01 chưa xác nhận cập nhật, có thể mức A đã xong, mức B đang chờ đối soát hoặc được chấp nhận ngoại lệ theo chính sách, còn mức C chưa xong. Phải báo đúng trạng thái, người phụ trách và bước tiếp theo.

**Dừng nghiệm thu phần tương ứng** khi có một trong các lỗi:

- Không xác định được lần đăng ký/lần thi hoặc phiên bản chính sách.
- Thiếu thẩm quyền, chứng từ mâu thuẫn hoặc quyết định bị thay thế.
- Kết quả tính lại sai, làm tròn sai hoặc trùng tín chỉ.
- Tài liệu phát hành không khớp dữ liệu đã được chấp nhận.
- Mất bản gốc V1 hoặc không truy vết được quan hệ thay thế.
- Còn chênh lệch sổ cấp/tra cứu làm người dùng hiểu nhầm tài liệu hiện hành.
- Ghi nhận đã thông báo, đã nhận hoặc đã thu hồi mà không có bằng chứng phù hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ tìm theo mã CTDL-201 rồi cập nhật mọi kết quả của sinh viên | Không phân biệt lần đăng ký và lần thi; có thể đổi cả lần học lại không nằm trong quyết định | Sai: sửa mọi CTDL-201 → Đúng: khóa phạm vi MH, hồ sơ chương trình, kỳ, lớp, DK-01 và THI-DK01-L1; đối chiếu các lần lân cận không đổi |
| Dùng trọng số mới của khóa khác vì đó là quy chế mới nhất | Ngày xử lý bị nhầm với căn cứ áp dụng; không tái lập được kết quả kỳ gốc | Chốt CT-KTPM-2024.1 và MH-DG-2026.1 cho phép tính; chỉ đổi khi có điều khoản chuyển tiếp và phê duyệt phù hợp |
| Sửa trực tiếp PDF V1 hoặc dùng lại số/ngày cấp cũ cho V2 | Mất bằng chứng tài liệu từng phát hành, làm mơ hồ xác nhận và quan hệ thay thế | Giữ tệp V1 nguyên trạng, lập BD-24017-009 V2, xác nhận mới, cập nhật sổ cấp và tra cứu theo MH-BD-2026.1 |
| Chấp nhận V2 vì dòng điểm 5,4 đúng dù tổng tín chỉ vẫn 15 | Chỉ kiểm tra một ô điểm, bỏ qua phần tổng hợp và phạm vi tài liệu | Đối chiếu cả điểm, đạt, 18 tín chỉ, 6,73, chương trình và kỳ kết thúc; dừng chấp nhận tài liệu nếu còn chênh lệch |
| Cộng 3 tín chỉ của lần sửa với 3 tín chỉ học lại hoặc CN-117 | Nhầm số nguồn kết quả với số yêu cầu chương trình được đáp ứng | Tách từng nguồn, áp dụng chính sách chọn kết quả, chỉ ghi nhận một lần cho cùng yêu cầu; không tự xóa học lại hoặc quyết định công nhận |
| Đóng hồ sơ vì tác vụ gửi V2 báo thành công hoặc vì điểm đã đúng | Đánh đồng gửi với nhận và dữ liệu với toàn bộ tác động; nơi nhận có thể còn dùng V1 | Ghi trạng thái theo từng mức A/B/C, lưu bằng chứng tiếp nhận/thay thế theo chính sách, giao người xử lý và hạn đối soát cho đầu việc còn mở |
| Tự ghi danh lớp đầy hoặc bỏ kiểm tra trùng lịch sau sửa điểm | Nhầm đạt tiên quyết với quyền đăng ký; có thể chiếm suất của người khác | Chỉ cập nhật điều kiện học tiếp; mọi giao dịch đăng ký phải kiểm tra hạn, lịch, suất cuối và danh sách chờ theo chính sách riêng |

## Bài thực hành

Các bài độc lập; không cộng dữ liệu của bài này vào bài khác hoặc vào tình huống chính. Chính sách và dữ kiện bổ sung dưới đây đều thuộc ca giả định MH.

### Bài 1. Tính và xác định phạm vi sửa

SV-24018, khóa K2024, CT-KTPM-2024.1 có lần đăng ký DK-24018-CTDL-01, lớp LHP-CTDL-261-02, kỳ 2026-HK1. Quyết định SD-2026-043 chỉ sửa THI-DK18-L1 từ 2,0 thành 4,0; quá trình 7,0 không đổi. Dùng trọng số, cách làm tròn và hai điều kiện đạt của MH-DG-2026.1 ở phần 4. Không có lần học lại hoặc công nhận tín chỉ trong ca này.

Đầu ra: bảng điểm thi/tổng kết/đạt/tín chỉ đạt trước–sau cho học phần 3 tín chỉ; liệt kê định danh phải giữ nguyên và bằng chứng chứng minh không sửa ngoài phạm vi. Không yêu cầu tính trung bình toàn chương trình vì chưa có dữ liệu các học phần khác.

### Bài 2. Chặn xung đột trước khi sửa

Một hồ sơ độc lập của SV-24019 có quyết định SD-2026-044 yêu cầu sửa THI-DK19-L1 từ 3,0 thành 5,0. Khi đối chiếu, điểm hiện tại là 4,0 và lịch sử cho thấy có hồ sơ SD-2026-040 nhưng chưa xác định được quyết định này còn hiệu lực hay đã bị thay thế. V1 của sinh viên đã cấp từ trước.

Đầu ra: kết luận cho phép sửa hay dừng, ba nhóm bằng chứng cần làm rõ và điều kiện để được tiếp tục; nêu cách quản lý V1 trong lúc chờ mà không tự phát hành bản thay thế.

### Bài 3. Nghiệm thu bản thay thế khi dữ liệu đổi tiếp

Một hồ sơ độc lập đã được xác nhận dữ liệu tổng kết 5,4, trung bình 6,73, 18 tín chỉ đạt, phạm vi đến 2026-HK1 theo các phiên bản MH ở phần 3. Bản nháp V2 ghi 5,4 nhưng chỉ 15 tín chỉ đạt. Trước phát hành, một quyết định khác vừa làm tổng kết nguồn thành 5,8; chưa có xác nhận mới cho dữ liệu sau thay đổi. V2 chưa từng phát hành, V1 đang lưu nguyên trạng.

Đầu ra: liệt kê hai lỗi độc lập, quyết định có được phát hành nháp hay không và trình tự cần có để tạo tài liệu khớp dữ liệu được chấp nhận. Không suy ra trung bình mới từ 5,8 khi thiếu bộ dữ liệu và quyết định áp dụng đầy đủ.

### Bài 4. Kết luận nghiệm thu tổng hợp

Dùng đúng dữ liệu SV-24017 ở phần 4. Không đưa DK-02 hoặc CN-117 của các ca biến thể vào phép tính chính.

Sau xử lý, nhóm vận hành báo:

1. Điểm thi THI-DK01-L1 đã là 5,0; kết quả DK-01 là 5,4 và đạt.
2. Màn hình tích lũy hiển thị 18 tín chỉ đạt, điểm trung bình 6,73.
3. PDF V2 ghi điểm 5,4 nhưng tổng tín chỉ đạt vẫn là 15.
4. Đường dẫn tra cứu V1 mở trực tiếp V2 mà không cho biết V1 đã bị thay thế.
5. Tác vụ gửi V2 đến R-01 bị lỗi; hồ sơ vẫn ghi “người nhận đã cập nhật”.
6. CTDL-201 đã được nhận diện là đạt trong bộ kiểm tra tiên quyết. Một tác vụ khác tự đăng ký sinh viên vào lớp GTNC-301 đang đầy.
7. Người vận hành đề nghị đóng toàn bộ hồ sơ vì điểm nguồn đã đúng.

Hãy:

- Tách các kết luận về sửa điểm, tài liệu và xử lý tác động.
- Xác định lỗi nào ngăn chấp nhận từng mức.
- Nêu bằng chứng và hành động cần có trước khi đóng hồ sơ.
- Giải thích vì sao không được sửa trực tiếp tệp V1 để tránh cấp lại.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Trước sửa: điểm thi 2,0, tổng kết = 7,0 × 40% + 2,0 × 60% = 4,0, không đạt, 0 tín chỉ đạt. Sau sửa: điểm thi 4,0, tổng kết = 7,0 × 40% + 4,0 × 60% = 5,2; đạt vì đồng thời thi từ 4,0 và tổng kết từ 5,0; 3 tín chỉ đạt. Giữ nguyên SV-24018, hồ sơ CT-KTPM-2024.1, học phần, lớp, kỳ, DK-24018-CTDL-01 và THI-DK18-L1. Lưu quyết định, chứng từ, đối chiếu trước–sau và kết quả kiểm tra các lần thi/sinh viên khác không đổi: đó là bằng chứng sửa sai đúng đối tượng, không phải tạo lượt học mới.

**Bài 2.** Dừng áp dụng, không ghi đè 4,0 thành 5,0. Cần (1) toàn văn, thẩm quyền và hiệu lực của SD-2026-040/044; (2) lịch sử điểm, chứng từ và thứ tự áp dụng thực tế; (3) đúng định danh, chính sách và phiên bản dữ liệu mà quyết định được phê duyệt nhắm tới. Chỉ tiếp tục khi đơn vị có thẩm quyền phân xử căn cứ, chốt giá trị nguồn được phép sửa và loại trừ xung đột. Giữ V1 nguyên trạng, ghi hồ sơ đang đối chiếu theo MH-BD-2026.1, không cấp thêm V1 như bình thường hay tuyên bố đã có V2. Bất đồng giữa điểm hiện tại và điểm cũ trong quyết định có thể là một thay đổi hợp lệ, không phải bằng chứng để bỏ qua kiểm tra.

**Bài 3.** Lỗi thứ nhất là tổng hợp tín chỉ trên nháp không khớp dữ liệu đã xác nhận; lỗi thứ hai là dữ liệu nguồn đã đổi tiếp nên nháp 5,4 không còn bám đúng phiên bản cần xem xét. Không phát hành. Đối chiếu hiệu lực/phạm vi quyết định mới, chốt lại dữ liệu nguồn và các chỉ số theo chính sách, xác nhận lại, tạo nháp đúng phiên bản, đối chiếu toàn bộ nội dung rồi mới phát hành và cập nhật quan hệ thay thế. Nháp chưa phát hành không phải bảng điểm hiện hành; không cần tạo một V3 chỉ để che lỗi nháp. Giữ V1 nguyên trạng và thông tin hồ sơ đang xử lý. Không thể chấp nhận nháp chỉ bằng việc sửa 15 thành 18 vì còn lệch phiên bản nguồn.

**Bài 4.** Kết luận theo các mức A/B/C và giữ riêng các phần chưa hoàn tất:

- Các số liệu nguồn ở mục 1 và 2 khớp phép tính kỳ vọng, nhưng chỉ đủ cho phần dữ liệu nếu căn cứ, phạm vi và lịch sử sửa cũng đã được kiểm chứng.
- Mục 3 là lỗi nội dung V2. Không thể chấp nhận tài liệu thay thế chỉ vì dòng điểm riêng lẻ đúng.
- Mục 4 làm mất phân biệt giữa bản đã cấp và bản thay thế. Cần giữ V1 nguyên trạng và có trạng thái, quan hệ tra cứu rõ ràng.
- Mục 5 là cả lỗi chuyển giao và lỗi ghi nhận bằng chứng. Phải sửa trạng thái sai, xử lý gửi lại theo thẩm quyền và đối soát kết quả.
- Mục 6 vượt phạm vi sửa điểm và vi phạm ràng buộc suất lớp trong giả định. Cần dừng tác động sai và chuyển xử lý đăng ký theo chính sách, không lấy việc đạt tiên quyết để hợp thức hóa vượt chỉ tiêu.
- Không chấp nhận đề nghị ở mục 7. Có thể xác nhận phần sửa kết quả đã đạt sau khi đủ bằng chứng, nhưng phần tài liệu và tác động chưa hoàn tất.
- V1 là bằng chứng của việc phát hành trước đó. Sửa ngay tệp ấy làm sai lịch sử, gây mơ hồ về chữ ký/xác nhận và không giải quyết các bản đã được chuyển ra ngoài.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ngày xử lý sửa điểm không đủ để chọn quy chế đánh giá áp dụng cho kết quả kỳ cũ?
2. Một tệp V1 vẫn xác minh được chữ ký sau khi V2 phát hành có đồng nghĩa V1 vẫn là bản hiện hành không?
3. Vì sao phải tìm bảng điểm bị ảnh hưởng ngay cả khi kết quả được chọn tính trung bình vẫn là lần học lại và trung bình không đổi?
4. Phúc khảo dẫn đến sửa kết quả của một lần thi có tự tạo thêm lần thi hay lần đăng ký không? Điều gì phải làm rõ trong quyết định?
5. Có thể kết luận đã thu hồi mọi bản sao nếu các nơi nhận qua kênh trường đã xác nhận thay thế nhưng sinh viên có thể đã tự gửi V1 cho nơi khác không?
6. Vì sao kết quả nay đạt tiên quyết vẫn không cho phép nhận đồng thời hai sinh viên tranh một suất cuối hoặc bỏ qua danh sách chờ?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Quy chế đánh giá gắn với kỳ, chương trình/khóa và điều khoản áp dụng, trong khi thủ tục sửa và cấp lại có thể dùng phiên bản khác. Chỉ ngày nhập lại không chứng minh được quyền hồi tố trọng số hoặc điều kiện đạt.
2. Không. Chữ ký có thể chứng minh nguồn phát hành và toàn vẹn của bản lịch sử; trạng thái hiện hành phải đối chiếu sổ cấp và quan hệ thay thế theo chính sách của cơ sở đào tạo.
3. Một bảng điểm có thể liệt kê từng lần học hoặc điểm thành phần đã sửa, dù chỉ số tích lũy không đổi. Phạm vi thay thế phụ thuộc nội dung đã cấp, không chỉ chênh lệch trung bình.
4. Không. Phải phân biệt thủ tục phúc khảo với lần dự thi thực tế; quyết định chỉ rõ lần thi, thành phần, giá trị và phạm vi được sửa. Nếu có một lượt thi mới thật sự thì đó là nghiệp vụ khác có căn cứ riêng, không sinh ra chỉ vì sửa kết quả.
5. Không. Trường chỉ kết luận trong phạm vi nơi nhận và kênh đã kiểm soát, ghi rõ giới hạn các bản tự chuyển tiếp chưa biết. Nếu biết thêm nơi nhận thì bổ sung tác động và xác định thẩm quyền chia sẻ, không mặc nhiên liên hệ mọi bên thứ ba.
6. Đạt tiên quyết chỉ là một điều kiện đăng ký. Chỉ tiêu, lịch, thời hạn, quyền ưu tiên và thứ tự danh sách chờ vẫn độc lập; suất cuối chỉ được cấp theo chính sách đăng ký của MH, không theo việc ai vừa được sửa điểm.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu cơ sở đào tạo, hồ sơ chương trình/khóa, học phần, lớp, kỳ, lần đăng ký và lần thi với quyết định có hiệu lực.
- [ ] Lưu phiên bản chính sách đánh giá, sửa sai, chương trình và cấp bảng điểm cùng căn cứ áp dụng; phân xử xung đột trước khi sửa.
- [ ] Kiểm tra chứng từ và dữ liệu trước–sau; kết quả ngoài phạm vi quyết định không đổi và các lần học/lần thi không bị tạo trùng.
- [ ] Tính độc lập điểm, điều kiện đạt, làm tròn và chỉ số tổng hợp; không dùng số liệu biến thể vào tình huống chính.
- [ ] Kiểm tra học lại/công nhận tín chỉ theo đúng yêu cầu chương trình, không cộng tín chỉ kép hoặc tự hủy nguồn kết quả khác.
- [ ] Bảo toàn tệp V1 như đã cấp và thông tin phát hành; không thay nội dung dưới cùng danh tính tài liệu.
- [ ] Đối chiếu V2 với phiên bản nguồn đã xác nhận, phạm vi kỳ, điểm và chỉ số; xác nhận lại nếu nguồn đổi trước phát hành.
- [ ] Kiểm chứng số/ngày cấp V2, trạng thái V1, sổ cấp và tra cứu nhất quán; không ghi thay thế hoàn tất nếu V2 chưa phát hành.
- [ ] Lưu bằng chứng gửi, nhận và thay thế theo yêu cầu; lỗi gửi R-01 không được ghi là đã nhận; chỉ chia sẻ đúng người và đúng phạm vi.
- [ ] Ghi danh sách tác động lên học tiếp, lịch, suất/danh sách chờ, học phí và các quyết định liên quan; không tự thực hiện giao dịch ngoài thẩm quyền sửa điểm.
- [ ] Kết luận riêng mức A/B/C với người chấp nhận, thời điểm, tham chiếu bằng chứng và ngoại lệ được phép; chỉ đóng phần đủ điều kiện.
- [ ] Ghi rõ phần việc còn mở, người phụ trách, hạn đối soát và giới hạn các bản sao ngoài kênh trường; không tuyên bố đã thu hồi toàn bộ khi thiếu căn cứ.

## 16. Ghi nhớ

Nghiệm thu sửa điểm sau cấp bảng điểm xác nhận là nghiệm thu **một chuỗi quyết định và hồ sơ**, không chỉ một ô điểm.

Ba câu hỏi cuối cùng phải trả lời được là: **điểm nào đã sửa theo căn cứ nào; bảng điểm nào đang được dùng thay cho bản nào; các nơi đã dùng dữ liệu cũ đã được xử lý đến đâu**. Nếu chưa trả lời rõ cả ba, không nên ghi hồ sơ “hoàn tất” mà không phân biệt phần đã xong và phần còn mở.

## Tài liệu tham khảo

Các nguồn sau dùng để tra khung đào tạo, nội dung bảng điểm và cấu trúc hồ sơ kết quả. Không nguồn nào thay cho việc kiểm tra quy chế và quyết định có hiệu lực của chính cơ sở đào tạo; các mã MH trong bài là giả định, không phải văn bản của những tổ chức này.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra các nội dung về đánh giá kết quả học tập, tích lũy tín chỉ, công nhận kết quả và trách nhiệm quy định chi tiết của cơ sở đào tạo; phải kiểm tra văn bản áp dụng và các sửa đổi tại thời điểm xử lý thực tế. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **European Commission — ECTS Users’ Guide 2015, mục Transcript of Records và credit recognition.** Tra thông tin kết quả, tín chỉ và thang điểm cần diễn giải khi đối chiếu bảng điểm hoặc công nhận kết quả; đây là khung tham khảo, không tự trở thành quy chế sửa điểm của MH. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech — Comprehensive Learner Record Standard, Version 2.0.** Tra mô hình biểu diễn kết quả người học, đơn vị cấp và dữ liệu chứng nhận khi đối soát hồ sơ điện tử giữa các bên; tiêu chuẩn trao đổi không quyết định thẩm quyền sửa điểm hay thời hạn phúc khảo. Cổng chính thức: [1EdTech Consortium](https://www.1edtech.org/).

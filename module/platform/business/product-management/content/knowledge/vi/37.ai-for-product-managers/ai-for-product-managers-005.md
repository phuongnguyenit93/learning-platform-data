# Rà bản nháp PRD để tìm luồng ngoại lệ bị thiếu và chỉ số không đo được

> **Trọng tâm bài học:** rà bản nháp PRD để phát hiện thiếu luồng ngoại lệ, khôi phục, khả năng tiếp cận và định nghĩa phép đo. **Nguyên tắc cốt lõi:** mỗi yêu cầu phải truy được nguồn và kiểm chứng được; AI chỉ gợi ý câu hỏi từ đầu vào được phép, con người xác nhận dữ kiện và duyệt quyết định.

## Mục tiêu học tập

- Phân biệt phát biểu có nguồn, suy luận và quyết định sản phẩm trong bản nháp AI.
- Chuyển mô tả chỉ có luồng thành công thành yêu cầu có ngoại lệ, khôi phục và khả năng tiếp cận.
- Viết định nghĩa chỉ số có mẫu số, đơn vị đếm, thứ tự sự kiện và biên thời gian rõ ràng.
- Tính và đối chiếu chỉ số theo từng tài khoản, kể cả xác nhận lặp, sai thứ tự và qua nửa đêm.
- Chuẩn bị hồ sơ duyệt PRD, tách dữ liệu giả lập khỏi kết quả thử nghiệm và quyết định ra mắt.

Một bản PRD (Product Requirements Document, tài liệu yêu cầu sản phẩm) có thể viết trôi chảy mà vẫn chưa đủ để đội phát triển xây đúng hoặc đội phân tích đo đúng. Hai câu “khi thành công thì hiện hộp thoại” và “mục tiêu là phản hồi nhanh hơn” chưa nói được điều gì xảy ra khi mất phản hồi, người dùng nhấn lại, hay một sự kiện xác nhận đến sau thời hạn đo.

Trong công việc Product Management, rà PRD là nối vấn đề người dùng với phạm vi giải pháp, cách kiểm chứng và quyết định tiếp theo. AI có thể giúp đặt câu hỏi hoặc gợi ý các trường hợp bị bỏ quên. Product Manager vẫn phải xác minh bằng chứng, quyết định phạm vi, ưu tiên công việc, chuẩn bị điều kiện ra mắt và cùng người phụ trách phân tích chốt phép đo. Một nhận xét do AI tạo ra không tự trở thành yêu cầu đã được duyệt.

Bài này dùng tình huống giả lập `nghien-cuu-va-do-luong-q01`. Trọng tâm là phát hiện khoảng trống trong PRD, không phải thao tác trên một công cụ quản lý tài liệu cụ thể hay viết thiết kế kỹ thuật cấp thưởng.

## 1. Rà khả năng ra quyết định, không chỉ rà câu chữ

PRD hữu ích khi những người khác nhau có thể đọc cùng tài liệu và thống nhất được ba điều: điều gì cần xây, khi nào được coi là đúng và dữ liệu nào đủ để đánh giá kết quả. Chỉnh một câu cho ngắn hơn không giải quyết được ba khoảng trống này.

| Lớp cần rà | Câu hỏi kiểm tra | Dấu hiệu chưa đủ |
|---|---|---|
| Vấn đề và bằng chứng | Người dùng gặp khó khăn gì? Nhận định dựa trên nguồn nào? | “Mọi người đều muốn…” nhưng không có nguồn tương ứng |
| Phạm vi giải pháp | Hành vi nào bắt buộc? Điều gì vẫn là phương án cần thử? | Một hình thức giao diện bị coi là nhu cầu đã xác nhận |
| Trạng thái và ngoại lệ | Nếu luồng bị gián đoạn, người dùng đang ở đâu và có thể làm gì? | Chỉ mô tả “thành công” và một thông báo lỗi chung |
| Đo lường | Ai được tính, theo thứ tự nào, trong bao lâu? | Có tên chỉ số nhưng không có mẫu số hoặc quy tắc đếm |
| Nghiệm thu | Có thể dựng ca kiểm tra cho từng yêu cầu không? | Những từ như “nhanh”, “mượt”, “dễ hiểu” đứng một mình |
| Quyền quyết định | Ai duyệt phạm vi, ai xác nhận phép đo? | Bản AI đề xuất được chuyển thẳng thành việc triển khai |

Nên giữ riêng ba loại nội dung ngay trong bản rà:

- **Dữ kiện:** một câu trích dẫn, một sự kiện hoặc một kết quả kiểm tra đã có nguồn.
- **Suy luận/giả thuyết:** cách giải thích dữ kiện, còn cần kiểm chứng.
- **Đề xuất/quyết định:** điều nên làm và điều đã được người có trách nhiệm chấp thuận. Hai trạng thái này không đồng nghĩa.

Ví dụ, “muốn xem số vàng đã cộng” là nhu cầu quan sát được trong một câu phỏng vấn. “Phải mở hộp thoại chặn màn hình sau mọi lần nhận” là một lựa chọn thiết kế. Không được dùng câu thứ nhất làm bằng chứng đủ cho câu thứ hai.

## 2. Giới hạn đầu vào AI trước khi bắt đầu rà

Trong tình huống Q01, chỉ các câu phỏng vấn đã ẩn danh và mã PV được phép đưa vào công cụ AI. Tên, địa chỉ liên hệ, bản ghi âm và mã tài khoản phải bị loại khỏi đầu vào. Không đưa cả hồ sơ nghiên cứu hay cả PRD nội bộ vào chỉ vì một phần trong đó có thể chia sẻ.

Quy trình có ba làn độc lập:

| Làn | Đầu vào được dùng | Việc thực hiện | Giới hạn |
|---|---|---|---|
| AI hỗ trợ | Chỉ mã PV và câu trích dẫn đã ẩn danh | Đề xuất nhu cầu, mâu thuẫn và câu hỏi kiểm tra PRD; dẫn mã cho từng ý | Không được nhận GD01, mã tài khoản, nhật ký sự kiện hoặc tự nối người trả lời với giao dịch |
| Người rà soát | Bản PRD, dữ kiện nghiên cứu được phép truy cập và GD01 được giữ riêng | Kiểm tra từng nhận định, đối chiếu nghiệp vụ, sửa phạm vi và yêu cầu | Không coi suy luận của AI là dữ kiện mới |
| Người phụ trách phân tích và kiểm thử | Bộ sự kiện gốc và bản ứng dụng thử nghiệm trong phạm vi được phép | Tính lại chỉ số, kiểm tra biên và thử luồng thực tế | Không dùng lời mô tả của AI thay cho kết quả phép tính hay kiểm thử khả năng tiếp cận |

Trong bài tập này, AI giúp tạo câu hỏi rà soát từ PV, còn con người áp dụng các câu hỏi đó vào PRD. Không nới phạm vi đầu vào thành “gửi PRD và toàn bộ dữ liệu để AI tự kiểm tra”. Việc giữ dữ liệu ở làn khác nhau cũng ngăn công cụ suy diễn một liên kết không tồn tại giữa người phỏng vấn và một tài khoản thử.

### Mẫu yêu cầu AI trong phạm vi cho phép

Khối dưới đây chỉ chứa chỉ dẫn xử lý cùng mã và câu trích dẫn đã được phép dùng. Các nhận xét nhận lại vẫn phải qua người rà soát.

```text
Từ các câu trích dẫn dưới đây, hãy lập bảng:
- Mã nguồn.
- Nhu cầu có thể rút ra trực tiếp.
- Điều chưa thể kết luận.
- Câu hỏi cần kiểm tra khi rà tài liệu yêu cầu sản phẩm.

Mỗi ý phải dẫn mã nguồn. Giữ nguyên sự khác biệt giữa các ý kiến.
Tách suy luận khỏi trích dẫn. Không tự thêm dữ kiện, tỷ lệ, kết quả thử nghiệm
hoặc liên kết người trả lời với dữ liệu khác. Không biến một nhu cầu thành
một thiết kế bắt buộc nếu câu nguồn chưa đủ để kết luận.

PV01: “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.”
PV02: “Tôi muốn xem số vàng đã cộng trước khi thoát màn.”
PV03: “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.”
PV04: “Tôi cần chỗ xem lại lần nhận gần nhất.”
PV05: “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.”
```

Không yêu cầu AI “xác nhận đã cấp thưởng đúng” bằng những câu phỏng vấn này. Không có dữ liệu cấp thưởng trong đầu vào được phép nên một câu trả lời khẳng định như vậy phải bị loại bỏ, không phải được xem là một phát hiện.

## 3. Quy trình rà một bản nháp có thể kiểm chứng

Sơ đồ đặt cổng kiểm chứng trước khi chuyển yêu cầu cho đội phát triển. Nhánh trả lại có thể xuất hiện dù câu chữ đã đầy đủ: mục tiêu chưa duyệt hoặc dữ liệu chưa đủ vẫn là lý do dừng bàn giao.

```mermaid
flowchart TD
    A["Cố định bản nháp và giới hạn đầu vào"] --> B["AI gợi ý câu hỏi từ mã PV và câu ẩn danh"]
    B --> C["Người rà đối chiếu nguồn và GD01 giữ riêng"]
    C --> D["Bổ sung trạng thái, khôi phục và tiếp cận"]
    D --> E["Người phân tích đối chiếu hợp đồng phép đo"]
    E --> F{"Đủ căn cứ để duyệt phạm vi?"}
    F -->|Chưa| G["Ghi quyết định còn mở và bổ sung bằng chứng"]
    G --> C
    F -->|Có| H["PM duyệt phạm vi và người phân tích xác nhận phép đo"]
    H --> I["Chuyển đội phát triển kèm ca nghiệm thu"]
```

### Bước 1: Cố định bản nháp và mở danh sách vấn đề

Ghi phiên bản PRD đang rà, phạm vi tính năng và người duyệt. Mỗi vấn đề cần có vị trí trong PRD, loại thiếu sót, nguồn đối chiếu, hậu quả và đề xuất xử lý. Đừng sửa âm thầm đến mức không còn phân biệt phần AI đề xuất với phần con người đã sửa.

Một cấu trúc đơn giản:

```text
Vấn đề: [mã dùng trong lần rà]
Vị trí: [mục/câu của phiên bản PRD]
Loại: nguồn / ngoại lệ / khôi phục / tiếp cận / phép đo / phạm vi
Nhận xét: [điểm chưa xác định hoặc mâu thuẫn]
Nguồn đối chiếu: [mã bằng chứng hoặc quy ước phép đo]
Đề xuất sửa: [hành vi hay quyết định cần bổ sung]
Người xử lý và trạng thái duyệt: [chưa duyệt / đã duyệt / cần bổ sung dữ kiện]
```

Đây là khuôn ghi nhận, không phải một danh sách việc đã được giao. Tên người và hạn thực hiện chỉ được điền khi đã xác nhận.

### Bước 2: Tách yêu cầu khỏi phương án giao diện

Với mỗi câu dùng từ “phải”, hỏi xem đó là quy tắc nghiệp vụ, điều kiện tiếp cận hay một phương án đang muốn thử. Cấp đúng quyền lợi không phải hạng mục có thể bỏ để đổi lấy tốc độ. Hình thức thông báo có thể có nhiều lựa chọn miễn đáp ứng nhu cầu và không vi phạm những yêu cầu bắt buộc.

Đối với một hành vi nhận thưởng, cần mô tả ít nhất:

1. Điều kiện tài khoản được nhận.
2. Hành động hoặc sự kiện làm bắt đầu luồng.
3. Thông tin đủ tin cậy để xác nhận kết quả.
4. Trạng thái khi chưa biết kết quả.
5. Cách tìm lại hoặc khôi phục kết quả sau gián đoạn.
6. Cách người dùng nhận biết trạng thái mà không chỉ dựa vào nhìn hoặc màu sắc.

### Bước 3: Dựng bảng chuyển trạng thái

Không có phản hồi không chứng minh thao tác đã thất bại. Có thể giao dịch đã hoàn thành nhưng phản hồi không đến được ứng dụng. Nếu PRD chỉ có “thành công” và “lỗi”, người triển khai có thể vô tình biến “chưa biết” thành “thử cấp lại”.

Bảng chuyển trạng thái nên ghi điều hệ thống biết, điều người dùng được thông báo và hành động tiếp theo. PRD mô tả hành vi quan sát được; cơ chế lưu trữ, chống lặp và giao tiếp máy chủ cần được đội kỹ thuật thiết kế, không nên được AI tự chọn rồi ghi thành việc đã duyệt.

### Bước 4: Đóng hợp đồng phép đo

Trước khi đặt phần trăm mục tiêu, hãy viết một câu mà người phân tích có thể chuyển thành phép tính duy nhất:

> Trong tập **[đơn vị đủ điều kiện]**, đếm duy nhất **[đơn vị đạt điều kiện kết quả]**, theo **[mốc bắt đầu, thứ tự sự kiện, cửa sổ và biên]**, chia cho **[mẫu số và quy tắc loại trừ]**, dùng dữ liệu đủ đến **[mốc chốt]**.

Nếu thay một lựa chọn trong câu này có thể đổi kết quả thì lựa chọn đó phải có trong PRD hoặc tài liệu phép đo được dẫn chiếu. Tên chỉ số trên công cụ không thay thế định nghĩa nghiệp vụ.

### Bước 5: Chuyển khoảng trống thành ca nghiệm thu

Một yêu cầu tốt có thể được kiểm tra ở các lớp phù hợp:

- Kiểm tra dữ liệu để phát hiện sai thứ tự, lặp sự kiện và biên thời gian.
- Kiểm tra ứng dụng khi mất mạng, thoát và mở lại.
- Kiểm tra cấp thưởng bằng bằng chứng nghiệp vụ có thẩm quyền.
- Kiểm tra bằng trình đọc màn hình trên bản ứng dụng thực tế.

Không dùng một lớp làm bằng chứng thay cho lớp khác. Tỷ lệ xác nhận không chứng minh không cấp trùng; một ảnh thiết kế có nhãn trạng thái không chứng minh trình đọc màn hình đã đọc được.

## 4. Tình huống đầu vào: rà PRD luồng nhận Q01

Phần này cố định dữ kiện cho sản phẩm mẫu ở các mục 5–9. Bảng truy nguồn, PRD sửa, hợp đồng phép đo, ca nghiệm thu và hồ sơ bàn giao bên dưới hợp thành một ví dụ đầu-cuối; tất cả vẫn là bản nháp minh họa chưa được duyệt.

### 4.1. Phạm vi và dữ kiện

Hành Trình Sao thử cách hiển thị trạng thái sau khi mất phản hồi. Trong mùa M01, mỗi tài khoản đủ điều kiện chỉ nhận Q01 một lần, trị giá **100 vàng**. Dữ liệu là giả lập. Mẫu năm tài khoản dưới đây chỉ dùng thử cách đo, độc lập với hai đợt thử nghiệm ra mắt. Không có kết quả của hai đợt ra mắt để suy ra tính hiệu quả của một phương án.

| Mã | Hoàn cảnh | Câu gốc |
|---|---|---|
| PV01 | Kết nối bị ngắt | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” |
| PV02 | Vừa thắng trận | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| PV03 | Chơi các trận liên tiếp | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” |
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” |
| PV05 | Dùng trình đọc màn hình | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” |

Hoàn cảnh trong bảng giúp người rà soát hiểu tình huống. Khi dùng công cụ AI, chỉ đưa mã và câu gốc như mẫu ở mục 2, không tự mở rộng bộ đầu vào.

**Dữ kiện người rà soát giữ riêng, không đưa vào AI:** GD01 cho biết trong dữ liệu thử của P01, hai yêu cầu cho cùng Q01 trỏ tới **một bút toán cộng 100 vàng**. Không có khóa nối người trả lời phỏng vấn với P01.

Bản tóm tắt AI cần rà:

> “Cả năm người đều muốn xem hộp thoại bắt buộc. PV02 nói ‘Tôi bị trừ mất vàng’. GD01 xác nhận đã cộng hai lần cho người trả lời PV01. Có thể bỏ thông báo âm thanh.”

Bản PRD do AI đề xuất:

> “Khi thành công thì hiện hộp thoại, mục tiêu là phản hồi nhanh hơn.”

Các trích đoạn trên là đối tượng kiểm tra có lỗi, không phải thông tin đã được xác nhận. Không tái sử dụng nguyên văn chúng như kết luận nghiên cứu.

### 4.2. Dữ liệu phép đo do người phụ trách phân tích kiểm tra riêng

Các mốc dưới đây giữ đúng sự kiện liên quan đến chỉ số chính của bộ dữ liệu gốc. Giờ địa phương **UTC+7**; dữ liệu đầy đủ đến **hết ngày 13/04/2027**. Mỗi tài khoản được phân nhóm và đủ điều kiện ngay tại `eligible`.

| Tài khoản | `eligible` | Các sự kiện khác, theo thời gian địa phương |
|---|---|---|
| U01 | 12/04/2027 09:00:00 | `tap` 12/04 09:00:05; `confirmed` 12/04 09:00:30; `confirmed` 12/04 09:00:35 |
| U02 | 12/04/2027 09:02:00 | `tap` 12/04 09:02:50; `confirmed` 12/04 09:03:01 |
| U03 | 12/04/2027 09:04:00 | `confirmed` 12/04 09:05:00 |
| U04 | 12/04/2027 09:06:00 | `confirmed` 12/04 09:05:59, trước `eligible` |
| U05 | 12/04/2027 23:59:30 | `tap` 12/04 23:59:40; `confirmed` 13/04 00:00:10 |

Quy ước bắt buộc của đề: xác nhận hợp lệ phải xuất hiện **sau** khi đủ điều kiện và cách mốc đó **tối đa 60 giây**. Không bắt buộc có `tap` trong chỉ số chính vì ứng dụng có thể hiển thị lại kết quả cũ. Cho phép sự kiện xen giữa `eligible` và `confirmed`.

Bảng này dành cho đối chiếu của con người, không phải đầu vào AI trong bài tập. Những sự kiện mở lại ứng dụng phục vụ chỉ số khác không cần được chèn vào phép đo chính này.

### 4.3. Đầu ra cần có của hồ sơ mẫu

1. Lập bảng kiểm tra từng nhận định trong bản tóm tắt. Phân biệt câu sai, câu không có nguồn và đề xuất chưa được duyệt.
2. Chỉ ra các thiếu sót khiến bản PRD chưa thể giao triển khai: mẫu số, thứ tự, biên thời gian, ngoại lệ, khôi phục và tiếp cận.
3. Viết lại phần yêu cầu hành vi và định nghĩa chỉ số. Giữ riêng điều đã biết với lựa chọn giao diện hoặc mục tiêu còn phải duyệt.
4. Viết điều kiện chấp nhận cho nhấn lại, mất phản hồi, thoát ứng dụng và thay đổi trạng thái bằng trình đọc màn hình.
5. Tính chỉ số chính theo từng tài khoản bằng dữ liệu gốc. Giải thích tác động nếu bắt buộc thêm `tap`, nếu đếm từng sự kiện và nếu cắt dữ liệu ở nửa đêm 12/04.
6. Lập nhật ký phần AI đề xuất, phần con người sửa và các quyết định còn mở. Không bịa tỷ lệ cải thiện, kết quả pilot hoặc người đã phê duyệt.

## 5. Tự đối chiếu: kiểm tra nguồn trước khi sửa yêu cầu

| Nhận định đang rà | Kết luận của người rà soát | Cách ghi lại có căn cứ |
|---|---|---|
| “Cả năm người đều muốn xem hộp thoại bắt buộc” | Không có căn cứ cho kết luận đồng thuận; PV03 phản đối việc phải đóng thêm hộp thoại | PV02 cần xem số vàng; PV03 cần tiếp tục chơi mà không bị chặn; hình thức đáp ứng còn phải thử |
| “PV02 nói ‘Tôi bị trừ mất vàng’” | Trích dẫn bị bịa, không có trong câu gốc | Giữ đúng câu PV02 muốn xem số vàng đã cộng trước khi thoát màn |
| “GD01 xác nhận đã cộng hai lần” | Sai với bằng chứng người rà soát giữ riêng | GD01: hai yêu cầu cho cùng Q01 trỏ tới một bút toán cộng 100 vàng trong dữ liệu thử của P01 |
| “cho người trả lời PV01” | Liên kết không có nguồn | Không có khóa nối PV01 với P01; không xác định danh tính bằng cách suy đoán |
| “Có thể bỏ thông báo âm thanh” | Đề xuất không được dữ kiện hỗ trợ, bỏ qua PV05 | Bổ sung yêu cầu phản hồi trạng thái có thể nhận biết bằng trình đọc màn hình và kiểm thử thực tế |

GD01 chỉ là một bằng chứng thử riêng. Nó bác bỏ cách diễn đạt “đã cộng hai lần” trong trường hợp được nêu, không chứng minh toàn bộ hệ thống không bao giờ có lỗi cấp trùng. Tương tự, năm câu phỏng vấn không cho biết tỷ lệ nhu cầu trong toàn bộ người chơi.

PV05 không bị giảm ưu tiên chỉ vì có một người nhắc đến. Khả năng tiếp cận cần được giữ như yêu cầu bắt buộc và kiểm tra độc lập. Không đánh đồng “thông báo âm thanh” với việc bắt buộc phát một tiếng báo: điều cần xác nhận ở đây là người dùng trình đọc màn hình nhận biết được thay đổi trạng thái, bao gồm kết quả sau trạng thái chờ.

## 6. Sản phẩm mẫu: bản sửa PRD hoàn chỉnh để trình duyệt

Sản phẩm đầu ra gồm bảng kiểm chứng nguồn ở mục 5, bản sửa PRD tại đây, hợp đồng phép đo ở mục 7, ca chấp nhận ở mục 8 và nhật ký bàn giao ở mục 9. Phần này minh họa độ rõ cần đạt. Các hành vi bổ sung là **đề xuất để duyệt**, không phải tính năng đã tồn tại hoặc kết quả đã kiểm thử. Mẫu định nghĩa chỉ số tuân thủ quy ước bài tập; chưa có mục tiêu cải thiện hay ngưỡng ra mắt được duyệt.

### 6.1. Vấn đề, mục tiêu và phạm vi

**Vấn đề:** sau gián đoạn, người dùng có thể không biết Q01 đã được ghi nhận hay chưa. Có nhu cầu thấy kết quả ngay và nhu cầu tra cứu lại; giải pháp không nên mặc định chặn người muốn tiếp tục chơi. Người dùng trình đọc màn hình cần nhận biết cả kết quả sau khi chờ.

**Mục tiêu hành vi:** giúp người dùng hiểu trạng thái nhận Q01 và tìm lại kết quả sau gián đoạn, đồng thời bảo toàn quy tắc mỗi tài khoản đủ điều kiện chỉ nhận Q01 một lần trong M01, trị giá 100 vàng.

**Trong phạm vi đề xuất:** trạng thái trong luồng nhận; cách xem kết quả gần nhất sau gián đoạn; xử lý nhấn lại và mở lại ứng dụng; thông báo trạng thái có thể tiếp cận; đo xác nhận theo quy ước ở mục 7.

**Ngoài phạm vi của bản sửa này:** thay đổi giá trị phần thưởng, mở thêm quyền nhận, kết luận hiệu quả của hai đợt ra mắt hoặc quyết định phương án giao diện chiến thắng. Chưa có dữ liệu để làm các việc đó.

### 6.2. Bảng hành vi và khôi phục đề xuất

| Trạng thái/tình huống | Hành vi người dùng cần quan sát được | Đường tiếp tục hoặc khôi phục |
|---|---|---|
| Đủ điều kiện, chưa khởi tạo nhận | Hiểu mình đang có quyền nhận, thao tác có nhãn rõ | Bắt đầu luồng nhận theo phương án giao diện được duyệt |
| Đang chờ kết quả | Có trạng thái chờ rõ; không hứa đã cộng vàng khi chưa có xác nhận | Có thể tiếp tục phần được phép của trải nghiệm; cơ chế nhấn lại phải được định nghĩa, không tạo quyền nhận mới |
| Đã xác nhận | Hiểu đã nhận Q01 và giá trị 100 vàng của lần nhận; thông tin khớp kết quả nghiệp vụ | Tiếp tục chơi; có cách xem lại kết quả gần nhất |
| Mất phản hồi, chưa biết kết quả | Không gắn nhãn “nhận thất bại” hoặc “đã nhận” khi chưa đủ căn cứ | Cho biết trạng thái chưa xác định và cách kiểm tra lại; khi kết nối trở lại, lấy lại kết quả có thẩm quyền |
| Nhấn lại trước hoặc sau khi có xác nhận | Hiểu thao tác có được tiếp nhận hay đang xem lại kết quả | Kết quả cho cùng quyền nhận phải nhất quán, không cấp thêm 100 vàng do nhấn lại |
| Ứng dụng bị đóng rồi mở lại | Không coi việc mở lại là một quyền nhận mới | Truy xuất kết quả nhận gần nhất; nếu chưa lấy được thì giữ trạng thái chưa xác định và đường thử lại |
| Có phản hồi từ chối hợp lệ | Phân biệt từ chối với mất phản hồi; không hiển thị thành công | Nêu nguyên nhân mà hệ thống thực sự xác định được và bước tiếp theo phù hợp; trường hợp chưa có đặc tả phải được chốt trước triển khai |
| Người dùng không nhìn được trạng thái | Có thể nghe/đọc được nhãn thao tác và thay đổi từ chờ sang kết quả hoặc chưa xác định | Kiểm tra thông báo qua trình đọc màn hình trên bản ứng dụng, không chỉ trong bản thiết kế |

“Lấy lại kết quả có thẩm quyền” là yêu cầu về tính nhất quán nghiệp vụ. PRD cần dẫn đến thiết kế kỹ thuật tương ứng nhưng không tự tuyên bố đã có cơ chế chống lặp hoặc đã sửa lỗi. Thời gian giao diện chuyển sang thông báo “chưa xác định” cũng phải được đội sản phẩm và kỹ thuật chốt; không mặc định lấy 60 giây của phép đo làm thời gian chờ giao diện.

### 6.3. Các điểm cần chốt, không được tự điền

- Chọn hình thức xác nhận và vị trí xem lại sau khi thử hai luồng phù hợp với PV02, PV03 và PV04. Chưa có kết quả thử nên không kết luận hộp thoại hay lịch sử là phương án tốt nhất.
- Chốt nguồn trạng thái có thẩm quyền, cách hiển thị khi chưa truy xuất được và các lý do từ chối thuộc phạm vi.
- Chốt ngưỡng thời gian phản hồi giao diện cùng thông điệp khi vượt ngưỡng. Quy tắc đo 60 giây không trả lời câu hỏi này.
- Chốt mục tiêu sản phẩm, kỳ quan sát, quy tắc phân nhóm khi áp dụng ngoài bộ giả lập và điều kiện ra mắt.
- Xác nhận người chịu trách nhiệm thực tế. Product Manager duyệt phạm vi; người phụ trách phân tích xác nhận phép đo trước khi chuyển đội phát triển.

### 6.4. Vì sao thiết kế bản PRD theo cách này?

1. **Tách nhu cầu khỏi giao diện:** PV02 cần thấy kết quả, PV03 muốn tiếp tục chơi, PV04 cần xem lại. Giữ các nhu cầu này cùng lúc giúp thử xác nhận trong màn chơi và tra cứu sau gián đoạn mà không kết luận hộp thoại bắt buộc đã thắng.
2. **Giữ trạng thái chưa xác định:** mất phản hồi chỉ cho biết ứng dụng chưa biết kết quả. Đường tra cứu từ nguồn có thẩm quyền bảo vệ quy tắc một Q01/M01 cho mỗi tài khoản, thay vì biến nhấn lại hoặc mở ứng dụng thành quyền nhận mới.
3. **Tách ba lớp bằng chứng:** hợp đồng sự kiện kiểm chứng cách đo; đối chiếu nghiệp vụ kiểm chứng cấp đúng 100 vàng; kiểm thử trên ứng dụng kiểm chứng trình đọc màn hình. Một lớp đạt không che lấp lớp còn thiếu.
4. **Không tự đặt ngưỡng ra mắt:** kết quả giả lập 3/5 chỉ kiểm tra phép tính. Chưa có mục tiêu sản phẩm, kỳ quan sát hay kết quả thử giao diện nên bộ hồ sơ vẫn phải nêu các quyết định còn mở.

## 7. Định nghĩa chỉ số để hai người tính ra cùng một kết quả

### 7.1. Hợp đồng phép đo chính của bài tập

Tên chỉ số: **Tỷ lệ tài khoản đủ điều kiện có xác nhận hợp lệ trong tối đa 60 giây**.

| Thành phần | Định nghĩa |
|---|---|
| Phạm vi | Q01 trong M01; mẫu giả lập năm tài khoản được cung cấp |
| Đơn vị đếm | Tài khoản duy nhất, không phải lượt nhấn, yêu cầu cấp thưởng hay dòng sự kiện |
| Mốc bắt đầu `t0` | Thời điểm `eligible` của tài khoản trong dữ liệu đề; đây cũng là mốc phân nhóm |
| Mẫu số | Số tài khoản đủ điều kiện có `eligible` trong tập cần đánh giá: U01–U05 |
| Tử số | Số tài khoản trong mẫu số có ít nhất một `confirmed` hợp lệ |
| Thứ tự | `confirmed` phải sau `eligible` của cùng tài khoản và cùng phạm vi Q01/M01; cho phép sự kiện xen giữa |
| Cửa sổ | `0 < t_confirmed - t0 <= 60 giây` |
| Biên | Đúng 60 giây được tính; 61 giây không được tính; trước hoặc trùng thời điểm `eligible` không thỏa điều kiện “sau” |
| Khử trùng | Một tài khoản chỉ đóng góp một lần vào tử số, dù có nhiều xác nhận hợp lệ |
| Vai trò của `tap` | Không phải bước bắt buộc của chỉ số chính |
| Múi giờ và ngày | UTC+7 theo dữ liệu đề; ngày xác nhận không buộc trùng ngày đủ điều kiện |
| Mốc chốt dữ liệu | Đầy đủ đến hết 13/04/2027, đủ để hoàn tất cửa sổ 60 giây của cả năm tài khoản |

Công thức:

```text
E = tập tài khoản đủ điều kiện trong phạm vi đánh giá
C = {u thuộc E: tồn tại confirmed của u với 0 < thời_điểm(confirmed) - t0(u) <= 60 giây}
Tỷ lệ xác nhận hợp lệ = số phần tử C / số phần tử E
```

Nếu không có tài khoản đủ điều kiện, tỷ lệ phải được ghi là không xác định/không có mẫu, không tự gán 0%. Trong dữ liệu đề, mỗi tài khoản có một `eligible`; nếu triển khai thật có nhiều sự kiện đủ điều kiện thì phải chốt quy tắc nhận diện quyền nhận và sự kiện gốc trước khi mở rộng phép tính. Không tự chọn một `eligible` thuận lợi nhất để cải thiện kết quả.

### 7.2. Những gì định nghĩa này chưa chứng minh

- Chỉ số xác nhận không phải tỷ lệ cấp thưởng chính xác. Dòng `confirmed` lặp có thể là lặp ghi nhận; nó không tự chứng minh có nhiều bút toán cộng vàng.
- Chỉ số không đòi `tap`, nên không được gắn tên “chuyển đổi sau khi nhấn” nếu vẫn dùng định nghĩa trên.
- `3/5` của dữ liệu kiểm tra không phải đường cơ sở sản xuất, kết quả pilot hay ngưỡng ra mắt.
- Cửa sổ 60 giây là quy ước phép đo của bài. Nó không tự đặt mục tiêu trải nghiệm “phải đợi 60 giây” và không chứng minh sản phẩm đã nhanh hơn trước.
- Khả năng tiếp cận cần điều kiện nghiệm thu và kiểm thử riêng; tỷ lệ xác nhận cao không cho phép bỏ kiểm thử này.

Khi đưa phép đo vào sản phẩm thật, cần xác nhận ý nghĩa nghiệp vụ của `eligible` và `confirmed`, nguồn thời gian, phạm vi mùa/phần thưởng và cách đối chiếu sự kiện với kết quả nghiệp vụ. Đây là hợp đồng dữ liệu phải được con người duyệt. Không gửi dữ liệu tài khoản sang AI để lấp các câu hỏi còn mở.

### 7.3. Tự đối chiếu từng tài khoản

| Tài khoản | Đối chiếu từ `eligible` đến `confirmed` | Đạt chỉ số chính? | Lý do |
|---|---|---|---|
| U01 | 30 giây và 35 giây | Có, tính một tài khoản | Có xác nhận hợp lệ; không đếm hai dòng thành hai người đạt |
| U02 | 61 giây | Không | Vượt biên trên một giây |
| U03 | 60 giây | Có | Biên 60 giây được tính; không cần có `tap` |
| U04 | -1 giây | Không | Xác nhận trước thời điểm đủ điều kiện, sai thứ tự |
| U05 | 40 giây | Có | Xác nhận qua nửa đêm nhưng vẫn trong cửa sổ hợp lệ |

Kết quả đúng là **3/5 = 60%**, tập đạt gồm **U01, U03, U05**. Đây chỉ là kết quả đối chiếu dữ liệu giả lập.

Ba sửa đổi tưởng nhỏ sẽ đổi câu hỏi:

1. **Thêm `tap` thành bước bắt buộc:** chỉ còn U01 và U05 trong tập đạt, thành 2/5. Đây là một phễu khác, không phải bản tính đúng hơn của chỉ số chính.
2. **Đếm dòng xác nhận thay vì tài khoản:** riêng U01 đã bị đếm hai lần. Tử số sai đơn vị và không còn so sánh được với mẫu số tài khoản.
3. **Cắt kết quả ở hết ngày 12/04:** cửa sổ của U05 chưa kết thúc và xác nhận hợp lệ nằm ở ngày 13/04. Không được công bố phép đo hoàn tất ở mốc cắt đó. Cần chờ đủ cửa sổ hoặc ghi rõ dữ liệu chưa trưởng thành theo quy tắc đã chốt.

Nếu công cụ phân tích có cách xử lý biên thời gian khác, cần đối chiếu bằng dữ liệu gốc, đặc biệt U02, U03 và U04. Không thay quy ước đề bài cho khớp một con số hiện trên công cụ.

## 8. Điều kiện chấp nhận cho ngoại lệ và khả năng tiếp cận

Bảng dưới là đề xuất kiểm thử cho bản PRD sửa. “Kết quả mong đợi” mô tả điều cần kiểm chứng, không phải kết quả đã chạy thành công.

| Ca | Cho trước / Khi | Kết quả mong đợi và bằng chứng cần có |
|---|---|---|
| Nhấn lại khi đang chờ | Tài khoản đủ điều kiện đã bắt đầu nhận Q01, chưa thấy kết quả; người dùng nhấn lại | Người dùng hiểu trạng thái hiện tại; cùng quyền nhận không tạo thêm phần thưởng. Đối chiếu kết quả nghiệp vụ của lần nhận, không chỉ nhìn số sự kiện giao diện |
| Nhấn lại sau xác nhận | Q01 trong M01 đã được xác nhận; người dùng thực hiện lại thao tác | Hiển thị kết quả nhất quán, không cấp thêm 100 vàng. Không diễn giải lần hiển thị lại là quyền nhận mới |
| Mất phản hồi | Phản hồi không tới ứng dụng, kết quả cấp thưởng có thể đã tồn tại | Hiển thị chưa xác định/đang kiểm tra theo thiết kế được duyệt; không khẳng định thất bại. Khi tra cứu được, cập nhật đúng kết quả thực tế |
| Thoát rồi mở lại | Ứng dụng bị đóng trong khi chờ; sau đó mở lại | Có đường tìm lại trạng thái lần nhận gần nhất. Nếu chưa lấy được dữ liệu thì cho biết điều đó và bước tiếp tục; không tự cấp lại chỉ vì mở ứng dụng |
| Đọc thay đổi trạng thái | Trình đọc màn hình đang bật; trạng thái đi từ chờ sang xác nhận, từ chối hoặc chưa xác định | Người dùng nhận biết được trạng thái mới và hành động có thể làm; không chỉ nghe thông báo chờ rồi im lặng |
| Tiếp tục thao tác bằng trình đọc màn hình | Người dùng muốn kiểm tra lại kết quả hoặc tiếp tục chơi | Nhãn thao tác có nghĩa, thứ tự điều hướng hợp lý, không mất vị trí thao tác vô cớ; kiểm thử trên ứng dụng thực tế |
| Phản hồi lặp | Cùng kết quả được nhận/hiển thị lại | Nội dung nhất quán; không gây hiểu nhầm đã nhận thêm thưởng hoặc tạo thông báo lặp gây cản trở. Cách thông báo lặp phải được chốt và thử |
| Kiểm tra biên phép đo | Dùng bộ sự kiện kiểm tra với mốc 60, 61 giây, sai thứ tự và qua nửa đêm | Kết quả khớp từng dòng ở mục 7.3; phép đếm theo tài khoản và không bắt buộc `tap` |

Khi kiểm thử phần đọc trạng thái, ghi rõ phiên bản ứng dụng, thiết bị/nền tảng và trình đọc màn hình được dùng, đường thao tác, trạng thái dự kiến và điều thực sự nghe được. Nếu chưa chạy thì để “chưa kiểm thử”, không đánh dấu đạt từ bản thiết kế hoặc đoạn văn do AI viết.

Đối với nghiệp vụ, ghi riêng yêu cầu đúng: một tài khoản đủ điều kiện chỉ nhận Q01 một lần trong M01 với giá trị 100 vàng. GD01 có ích để kiểm tra cách diễn giải một trường hợp, nhưng cần bộ ca phù hợp để nghiệm thu những ngoại lệ khác. Không suy rộng một bút toán thử thành bằng chứng đã hoàn tất toàn bộ kiểm thử chống cấp trùng.

## 9. Bàn giao bản rà và ra quyết định

Một bản PRD sửa xong câu chữ chưa đủ để được coi là sẵn sàng triển khai. Hồ sơ bàn giao cần cho người duyệt thấy điều gì đã rõ, điều gì mới là đề xuất và điều gì còn chặn việc chốt yêu cầu.

| Thành phần bàn giao | Nội dung tối thiểu |
|---|---|
| Bảng truy nguồn | Từng nhận định, mã nguồn, phần suy luận và phần đã bị loại; giữ rõ giới hạn GD01 và việc không nối được PV01 với P01 |
| Bản PRD có phiên bản | Vấn đề, phạm vi, yêu cầu hành vi, ngoại lệ, khôi phục, tiếp cận và những lựa chọn còn mở |
| Hợp đồng phép đo | Mẫu số, tử số, đơn vị, thứ tự, biên, múi giờ, mốc chốt; bộ đối chiếu năm tài khoản do người phụ trách phân tích kiểm tra |
| Điều kiện nghiệm thu | Ca nhấn lại, mất phản hồi, mở lại ứng dụng, tiếp cận; phân biệt ca đề xuất và ca đã chạy |
| Nhật ký thay đổi | Phần AI đề xuất, phần con người sửa, nguồn và lý do sửa; phiên bản và trạng thái duyệt |
| Quyết định còn mở | Phương án giao diện, mục tiêu sản phẩm, ngưỡng thời gian giao diện và điều kiện ra mắt chưa được duyệt |

Ví dụ nhật ký, với mã chỉ dùng để tham chiếu trong bài:

| Mục sửa | Phần AI đề xuất | Phần con người sửa | Căn cứ / trạng thái |
|---|---|---|---|
| Nguồn nghiên cứu | Năm người đều muốn hộp thoại | Loại kết luận đồng thuận; giữ khác biệt giữa xem kết quả và tiếp tục chơi | PV02, PV03; đề xuất sửa có nguồn, vẫn cần duyệt phạm vi |
| Ngoại lệ | Chỉ có thành công | Thêm chưa xác định, tra cứu lại và nhấn lại không tạo quyền nhận mới | PV01, PV04 và quy tắc Q01/M01; ca kiểm thử chưa chạy |
| Tiếp cận | Bỏ thông báo âm thanh | Yêu cầu người dùng trình đọc màn hình nhận biết kết quả sau chờ | PV05; phải xác nhận trên ứng dụng thực tế |
| Phép đo | “Phản hồi nhanh hơn” | Định nghĩa tài khoản đạt `0 < độ trễ <= 60 giây`, mẫu số là tài khoản đủ điều kiện | Quy ước dữ liệu; đối chiếu giả lập 3/5, không phải kết quả ra mắt |

Product Manager duyệt phạm vi và cách giải quyết các mâu thuẫn nhu cầu. Người phụ trách phân tích xác nhận phép đo trước khi chuyển cho đội phát triển. Đội kỹ thuật và kiểm thử cần cùng làm rõ tính khả thi, nguồn trạng thái và bằng chứng nghiệm thu; không nên nhận một yêu cầu còn thiếu định nghĩa như thể mọi quyết định đã xong.

Không thể từ bài tập này kết luận đã ra mắt thành công, đã cải thiện tốc độ, hay nên chọn ngay một giao diện. Điều có thể bàn giao là bản nháp tốt hơn: nguồn đáng tin hơn, ngoại lệ có đường xử lý, chỉ số tính được và các quyết định chưa có căn cứ được ghi đúng là còn mở.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ nói “khi thành công” | Không biết xử lý kết quả đang chờ, chưa xác định hay bị từ chối | Danh sách trạng thái, nguồn xác nhận và thông tin hiển thị ở mỗi trạng thái |
| Không mô tả nhấn lại | Có thể hiểu mỗi lần nhấn là quyền nhận mới | Nhấn lại không làm cấp thêm Q01 cho cùng tài khoản trong M01; kiểm tra kết quả nghiệp vụ riêng |
| Không mô tả mất phản hồi | Giao diện có thể báo thất bại dù phần thưởng đã được ghi nhận | Phân biệt chưa biết với từ chối; có đường tra cứu/khôi phục khi kết nối trở lại |
| Không mô tả thoát và mở lại | Người dùng không có cách biết lần nhận gần nhất | Cách tìm lại trạng thái kết quả và hành vi khi dữ liệu chưa tải được |
| Bắt buộc hộp thoại ngay từ đầu | Đóng sớm không gian giải pháp; xung đột với PV03 | Thử xác nhận trong màn chơi và tra cứu sau gián đoạn; chưa coi phương án nào thắng |
| Không có tiếp cận | Người dùng nghe “đang chờ” rồi mất thông tin kết quả | Yêu cầu thông báo chuyển trạng thái bằng trình đọc màn hình và ca kiểm thử trên ứng dụng |
| “Phản hồi nhanh hơn” | Không biết nhanh hơn ai, từ lúc nào đến lúc nào | Định nghĩa tử số, mẫu số, đơn vị, thứ tự, cửa sổ, biên và mốc chốt |
| Không nói cách ra quyết định | Có số đo nhưng không biết có nên ra mắt không | Mục tiêu và điều kiện ra mắt phải được duyệt, tách khỏi dữ liệu giả lập |

Sai nguồn cần được sửa trước khi dùng để quyết định phạm vi. Rủi ro cấp thưởng sai hoặc người dùng không thể nhận biết kết quả là vấn đề phải giải quyết trước khi cho rằng luồng đã đủ điều kiện nghiệm thu. Thiếu mục tiêu kinh doanh phải được ghi là quyết định còn mở, không lấp bằng một con số AI tự chọn.

## Bài thực hành

Bốn bài dưới đây độc lập và tăng dần từ kiểm tra nguồn đến rà điều kiện bàn giao. Người học làm phép tính và đối chiếu dữ liệu ở làn người rà soát; không gửi GD01, mã tài khoản, sự kiện hoặc PRD vào AI. Chỉ khi dùng AI cho câu hỏi từ phỏng vấn mới sử dụng đúng mã PV và câu đã ẩn danh.

### Bài 1. Khoanh giới đầu vào và sửa nhận định

**Đầu vào:** PV02: “Tôi muốn xem số vàng đã cộng trước khi thoát màn.”; PV03: “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.”; PV05: “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” Người rà soát giữ riêng GD01: hai yêu cầu cho cùng Q01 của P01 trỏ tới một bút toán cộng 100 vàng; không có khóa nối người phỏng vấn với P01.

Ba nhận định cần rà là: (a) cả ba người đều muốn hộp thoại bắt buộc; (b) GD01 chứng minh mọi lần nhấn lại đều an toàn; (c) chỉ một người nói đến trình đọc màn hình nên có thể bỏ yêu cầu này.

**Đầu ra:** lập bảng ba dòng gồm kết luận, căn cứ và câu sửa; soạn một yêu cầu AI chỉ chứa dữ liệu được phép để gợi ý câu hỏi rà PRD. Nêu rõ dữ liệu nào giữ ngoài yêu cầu đó.

### Bài 2. Viết điều kiện chấp nhận cho luồng bị gián đoạn

**Đầu vào:** quy tắc một tài khoản đủ điều kiện chỉ nhận Q01 một lần trong M01, trị giá 100 vàng. Phản hồi nhận thưởng bị mất; chưa biết kết quả nghiệp vụ. Người dùng nhấn lại, đóng ứng dụng rồi mở lại khi mạng chưa phục hồi, sau đó kết nối trở lại. Trình đọc màn hình đang bật. Chưa có bản ứng dụng để chạy thử, chưa chốt thời gian chuyển từ chờ sang chưa xác định.

**Đầu ra:** viết bốn ca Given–When–Then riêng cho nhấn lại, mở lại khi chưa có mạng, tra cứu khi mạng trở lại và thay đổi trạng thái bằng trình đọc màn hình. Với mỗi ca, chỉ rõ bằng chứng cần thu. Không tự gán thất bại, không đặt thời gian chờ giao diện bằng 60 giây, không ghi ca nào đã đạt.

### Bài 3. Chốt hợp đồng phép đo và kiểm tra biên

**Đầu vào:** đúng năm tài khoản và mốc thời gian ở bảng 4.2; UTC+7, dữ liệu đủ đến hết 13/04/2027. Mỗi tài khoản có một `eligible`. Xác nhận phải sau mốc đó tối đa 60 giây, được có sự kiện xen giữa, không bắt buộc `tap`, một tài khoản chỉ đếm một lần.

**Đầu ra:** ghi tử số, mẫu số, đơn vị, mốc bắt đầu, thứ tự, biên, mốc chốt; lập bảng đạt/không đạt cho từng tài khoản và tính tỷ lệ. Tính riêng nếu thêm `tap` bắt buộc và nêu cách báo cáo khi mẫu số bằng 0. Giải thích vì sao không lấy tỷ lệ này làm điều kiện ra mắt.

### Bài 4. Rà độ đầy đủ dữ liệu trước khi bàn giao

**Đầu vào:** tập đủ điều kiện E = U01–U05, mỗi tài khoản đủ điều kiện ngày 12/04/2027; tập đạt phép đo chính C = {U01, U03, U05}, chỉ là đối chiếu giả lập. Mốc `eligible` của U01 là 09:00:00, U02 là 09:02:00, U03 là 09:04:00, U04 là 09:06:00, U05 là 23:59:30. Mọi thời điểm đều UTC+7. Dữ liệu đầy đủ đến hết 13/04/2027; các lần `app_open` được cho là:

| Tài khoản | Thời điểm mở lại |
|---|---|
| U01 | 13/04/2027 08:30:00 |
| U02 | 13/04/2027 09:00:00 |
| U05 | 13/04/2027 10:00:00 và 10:05:00 |

Bản bàn giao đang ghi: “Chỉ số xác nhận đạt 60%; cả hai lần mở lại của U05 đều tính vào người quay lại; như vậy có thể duyệt ra mắt.” Chưa có mục tiêu, kết quả kiểm thử ứng dụng hay chữ ký duyệt.

**Đầu ra:** sửa phép đo quay lại ngày lịch ngay sau ngày `eligible` với mẫu số C rồi E; đối chiếu với cửa sổ `[24 giờ, 48 giờ)` tính từ `eligible`. Ghi cụ thể phần thời gian chưa quan sát đủ và viết ghi chú bàn giao gồm điều đã biết, việc chưa thể kết luận, vai trò cần duyệt. Không biến dữ liệu năm tài khoản thành kết quả ra mắt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Nhận định | Kết luận và căn cứ | Câu sửa có thể dùng |
|---|---|---|
| (a) Cùng muốn hộp thoại | Sai với PV03; PV02 chỉ nói nhu cầu xem số vàng | PV02 cần thấy kết quả, PV03 muốn tiếp tục chơi; phải thử phương án đáp ứng cả hai |
| (b) Mọi lần nhấn lại an toàn | Suy rộng ngoài GD01; một bút toán thử không nghiệm thu toàn hệ thống | GD01 chỉ cho thấy hai yêu cầu cùng Q01 trỏ tới một bút toán 100 vàng trong ca P01; cần kiểm thử các ngoại lệ khác |
| (c) Có thể bỏ tiếp cận | Không có căn cứ; PV05 chỉ ra người dùng chưa nhận biết kết quả sau chờ | Giữ điều kiện đọc thay đổi trạng thái và kiểm thử trên ứng dụng, không bỏ vì tần suất ý kiến thấp |

Yêu cầu AI hợp lệ: “Từ các câu dưới đây, đề xuất câu hỏi rà PRD về nhu cầu có thể xung đột và việc nhận biết trạng thái. Mỗi ý dẫn mã PV; phân biệt điều câu gốc cho biết với điều chưa thể kết luận.” Sau đó chèn **chỉ ba mã PV và nguyên văn ba câu ở đề**. Giữ GD01, P01, hoàn cảnh bổ sung, dữ liệu sự kiện và bản PRD ở làn người rà soát. Không hỏi AI xác nhận cấp thưởng vì đầu vào không có bằng chứng đó.

**Bài 2.** Bốn ca gợi ý đều mang trạng thái **đề xuất, chưa kiểm thử**:

| Ca | Given–When–Then rút gọn | Bằng chứng cần thu |
|---|---|---|
| Nhấn lại | Cho trước cùng quyền nhận đang chờ và mất phản hồi; khi nhấn lại; thì phản ánh trạng thái thực sự biết, không tạo thêm quyền nhận hoặc thêm 100 vàng | Đường thao tác trên bản ứng dụng và đối chiếu kết quả nghiệp vụ có thẩm quyền |
| Mở lại chưa có mạng | Cho trước đã đóng khi chưa biết kết quả; khi mở lại nhưng chưa tra cứu được; thì cho biết chưa xác định và có đường kiểm tra lại, không báo thất bại hay cấp lại | Trạng thái hiển thị, hành động tiếp theo và nội dung được trình đọc màn hình đọc |
| Mạng phục hồi | Cho trước trạng thái chưa xác định; khi tra cứu được kết quả có thẩm quyền; thì cập nhật đúng kết quả và cho xem lại, không tự coi mất phản hồi trước đó là từ chối | Đối chiếu kết quả tra cứu với thông tin người dùng nhận được và quy tắc một Q01/M01 |
| Đọc thay đổi trạng thái | Cho trước trình đọc màn hình bật và đang chờ; khi kết quả đổi sang xác nhận, từ chối hợp lệ hoặc chưa xác định; thì người dùng nhận biết được trạng thái mới và hành động tiếp tục, không mất vị trí vô cớ | Phiên bản ứng dụng, thiết bị, trình đọc màn hình, đường thao tác và điều thực sự nghe được |

Chỉ thời điểm chuyển trạng thái giao diện còn mở, không vì vậy bỏ mô tả hành vi khôi phục. Biên 60 giây thuộc phép đo, không phải quyết định thời gian chờ giao diện.

**Bài 3.** Mẫu số là 5 tài khoản có `eligible`; tử số là số tài khoản trong mẫu đó có ít nhất một `confirmed` cùng Q01/M01 thỏa `0 < t_confirmed - t_eligible <= 60 giây`. Đơn vị là tài khoản duy nhất; mốc bắt đầu và phân nhóm là `eligible`, thứ tự bắt buộc nhưng cho phép xen sự kiện khác; mốc chốt hết 13/04/2027 đủ cho cửa sổ của cả năm tài khoản.

| Tài khoản | Độ trễ | Kết luận |
|---|---|---|
| U01 | 30 và 35 giây | Đạt, chỉ một tài khoản dù hai dòng xác nhận |
| U02 | 61 giây | Không đạt vì quá hạn |
| U03 | 60 giây | Đạt vì biên trên bao gồm 60 giây, không cần `tap` |
| U04 | -1 giây | Không đạt vì xác nhận trước `eligible` |
| U05 | 40 giây | Đạt dù qua nửa đêm |

Kết quả chính là **3/5 = 60%**. Phễu khác có thêm `tap` chỉ còn U01 và U05, tức **2/5 = 40%**; không sửa định nghĩa chính để hợp kết quả công cụ. Khi mẫu số 0, báo không có mẫu/không xác định. Các tỷ lệ này chỉ kiểm tra bộ dữ liệu giả lập, không có đường cơ sở sản xuất, mục tiêu hoặc bằng chứng ra mắt.

**Bài 4.** Ngày gốc là ngày lịch của `eligible` tại UTC+7, không phải ngày xác nhận hay ngày mở lại. Ngày kế tiếp là 13/04 cho cả năm tài khoản. Trong C, U01 và U05 mở lại nên **2/3**; trong E, U01, U02 và U05 mở lại nên **3/5**. Hai sự kiện của U05 chỉ là một tài khoản. Hai tỷ lệ trả lời hai câu hỏi khác nhau, không được đổi mẫu số mà giữ nguyên tên chỉ số.

Cửa sổ từ 24 giờ đến dưới 48 giờ là `[t0 + 24 giờ, t0 + 48 giờ)`, khác ngày lịch kế tiếp. Mọi lần mở được cho đều sớm hơn 24 giờ kể từ `eligible`. Tuy vậy chưa được chốt tỷ lệ 0: dữ liệu sau hết 13/04 còn thiếu tới trước 09:00, 09:02, 09:04, 09:06 ngày 14/04 lần lượt cho U01–U04; U05 còn thiếu tới trước **23:59:30 ngày 14/04**. Nếu chỉ xét C vẫn thiếu phần đuôi cửa sổ của U01, U03, U05. Cần quan sát đầy đủ hoặc áp dụng quy tắc dữ liệu chưa trưởng thành được duyệt, không tự loại tài khoản để ra số đẹp.

Ghi chú bàn giao: “Đã đối chiếu phép tính trên dữ liệu giả lập; tỷ lệ xác nhận 3/5, quay lại ngày kế tiếp là 2/3 trong C và 3/5 trong E. Chưa đủ dữ liệu cửa sổ 24–48 giờ; chưa có bằng chứng kiểm thử ngoại lệ/tiếp cận hoặc mục tiêu ra mắt. PM cần duyệt phạm vi và mục tiêu; người phụ trách phân tích xác nhận hợp đồng phép đo và mốc dữ liệu; đội kỹ thuật/kiểm thử cung cấp kết quả ca nghiệm thu trước khi xem xét điều kiện ra mắt.” Đây là hồ sơ chờ hoàn thiện, không phải xác nhận đã có các chữ ký.

</details>

## Câu hỏi tự kiểm tra

1. “Chưa xác định kết quả” khác “bị từ chối hợp lệ” ở bằng chứng và hành động tiếp theo như thế nào?
2. Vì sao không lấy cửa sổ đo 60 giây làm thời gian chờ giao diện mặc định?
3. GD01 đủ để bác bỏ điều gì, và không đủ để xác nhận điều gì về chất lượng hệ thống?
4. Trong một phễu yêu cầu đúng thứ tự nhưng cho phép sự kiện xen giữa, có nên dùng lựa chọn “Exact order” thay cho “This order” không?
5. Vì sao nhiều dòng `confirmed` không tự chứng minh đã cấp nhiều lần 100 vàng?
6. Khi AI viết PRD có đủ mục, ai vẫn phải quyết định phạm vi và ai xác nhận phép đo trước khi chuyển cho đội phát triển?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa xác định** nghĩa là chưa lấy được kết quả có thẩm quyền, cần đường kiểm tra/khôi phục; **từ chối** cần phản hồi hợp lệ xác định không chấp nhận, kèm nguyên nhân thực sự biết và bước tiếp tục. Gắn hai trạng thái làm một có thể khiến người dùng thử cấp lại khi phần thưởng đã tồn tại.
2. 60 giây là quy ước tính chỉ số của bài. Thời gian phản hồi giao diện và cách chuyển sang chưa xác định cần được thiết kế, thử và duyệt riêng; phép đo không chứng minh chờ lâu như vậy là trải nghiệm phù hợp.
3. GD01 bác bỏ nhận định đã cộng hai lần trong ca P01 vì chỉ có một bút toán 100 vàng. Nó không chứng minh mọi tài khoản đều không cấp trùng và không cho phép nối PV01 với P01 khi thiếu khóa nối.
4. Không. Theo tài liệu Amplitude, “This order” cho phép sự kiện khác xen giữa, còn “Exact order” loại các đường có sự kiện xen giữa. Chọn nhầm sẽ đổi tập chuyển đổi và sai câu hỏi nghiệp vụ. Tra cứu [Build a funnel analysis](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-build).
5. Sự kiện xác nhận có thể được ghi hoặc hiển thị lại, còn bút toán cấp thưởng là bằng chứng nghiệp vụ khác. Cần đối chiếu nguồn có thẩm quyền cho cùng tài khoản/Q01/M01 trước khi kết luận cấp trùng.
6. PM duyệt phạm vi, người phụ trách phân tích xác nhận phép đo; đội kỹ thuật và kiểm thử làm rõ tính khả thi và bằng chứng nghiệm thu. Có đủ tiêu đề không thay thế trách nhiệm này, cũng không chứng minh ra mắt được phép.

</details>

## Checklist nghiệm thu

- [ ] Đầu vào AI chỉ có mã PV và câu ẩn danh được phép; GD01, mã tài khoản, bản ghi âm, liên hệ, sự kiện và PRD được giữ ngoài.
- [ ] Từng nhận định có nguồn hoặc nhãn suy luận/đề xuất; không còn trích dẫn bịa, đồng thuận giả hay liên kết PV01–P01.
- [ ] Phạm vi giữ đúng một lần nhận Q01/M01 cho tài khoản đủ điều kiện, giá trị 100 vàng; hình thức hộp thoại chưa bị coi là bắt buộc từ câu PV02.
- [ ] PRD phân biệt chờ, đã xác nhận, từ chối hợp lệ và chưa xác định; mỗi trạng thái có thông tin người dùng nhận biết và hành động tiếp theo.
- [ ] Có ca nhấn lại, mất phản hồi, đóng/mở lại và khôi phục từ nguồn có thẩm quyền; không coi thao tác lại là quyền nhận mới.
- [ ] Có ca trình đọc màn hình cho thay đổi từ chờ sang kết quả; hồ sơ ghi thiết bị, phiên bản, thao tác và kết quả thực tế, hoặc ghi rõ chưa kiểm thử.
- [ ] Hợp đồng chỉ số nêu tài khoản duy nhất, mẫu số đủ điều kiện, tử số, `eligible` làm mốc, đúng thứ tự, cho phép xen sự kiện và không bắt buộc `tap`.
- [ ] Quy tắc `0 < độ trễ <= 60 giây` đã được đối chiếu ở 60, 61 giây, sai thứ tự, lặp xác nhận và qua nửa đêm; tỷ lệ không có mẫu không bị gán 0%.
- [ ] Múi giờ UTC+7, mốc chốt và độ trưởng thành cửa sổ được ghi rõ; chỉ số ngày lịch không bị đánh đồng với cửa sổ 24–48 giờ.
- [ ] Hồ sơ tách kết quả giả lập khỏi đường cơ sở, pilot và ngưỡng ra mắt; ghi phiên bản PRD, phần AI đề xuất, phần con người sửa, quyết định còn mở và các vai trò duyệt.

## Kết luận

Khi rà PRD có AI hỗ trợ, hãy kiểm tra nguồn trước, dựng đầy đủ hành vi khi chưa biết kết quả, rồi đóng định nghĩa phép đo và ca nghiệm thu. Trong Q01, các chi tiết quyết định là mẫu số tài khoản đủ điều kiện, thứ tự `eligible → confirmed`, biên tối đa 60 giây, nhấn lại không cấp thêm thưởng, khôi phục sau gián đoạn và khả năng nhận biết trạng thái bằng trình đọc màn hình. AI gợi ý nơi cần hỏi; con người chịu trách nhiệm đối chiếu dữ kiện và phê duyệt yêu cầu.

## Tài liệu tham khảo

- [NIST AI 600-1: Generative Artificial Intelligence Profile](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence): Tra cứu rủi ro AI tạo sinh, đặc biệt nội dung bịa và vai trò kiểm chứng của con người; dùng làm nền cho việc không coi câu AI là bằng chứng.
- [Amplitude Docs: Build a funnel analysis](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-build): Tra cứu điểm bắt đầu, tập người dùng và khác biệt giữa “This order”, “Any order”, “Exact order”; đối chiếu riêng biên 60 giây bằng dữ liệu gốc theo hợp đồng bài tập.
- [W3C WAI: Understanding SC 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): Tra cứu cách bảo đảm công nghệ hỗ trợ nhận biết thay đổi trạng thái mà không ngắt tác vụ không cần thiết. Đây là hướng dẫn cho nội dung web, dùng làm căn cứ rà yêu cầu; ứng dụng vẫn cần kiểm thử với trình đọc màn hình trên nền tảng thực tế.

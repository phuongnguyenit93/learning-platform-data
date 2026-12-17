# Mã người học dùng chung cho nhiều hồ sơ đào tạo

> **Trọng tâm bài học:** Dùng một định danh đã xác minh để liên kết các hồ sơ của cùng người, nhưng vẫn phân tích điều kiện học vụ theo từng hồ sơ và chương trình áp dụng cho khóa. **Nguyên tắc cốt lõi:** Mã chung không hợp nhất điểm, học phí hay quyền truy cập; mọi quyết định phải truy được hồ sơ đích, căn cứ và phiên bản chính sách của cơ sở đào tạo.

## Mục tiêu học tập

- Phân biệt mã người học, mã hồ sơ đào tạo, mã sinh viên hiển thị và mã tài khoản trong cùng một tình huống.
- Thiết kế liên kết một người với nhiều hồ sơ mà vẫn giữ riêng chương trình theo khóa, trạng thái và nghĩa vụ.
- Kiểm chứng tiên quyết, trùng lịch và tranh suất cuối bằng đúng phạm vi người học hoặc hồ sơ theo chính sách Minh An.
- Xác định chuỗi liên kết cần giữ khi học lại, thi lại, phúc khảo hoặc công nhận tín chỉ giữa các hồ sơ.
- Đề xuất quy trình gộp, tách định danh có căn cứ, lịch sử và kiểm tra lại quyền truy cập.

## 1. Bài toán: một người không đồng nghĩa với một hồ sơ đào tạo

Một người có thể dự tuyển nhiều đợt, học hai chương trình, quay lại học văn bằng khác hoặc tiếp tục học sau khi đã tốt nghiệp. Nếu hệ thống tạo một người học mới cho mỗi lần nhập học, lịch sử bị phân mảnh. Nếu hệ thống gom mọi lần học thành một hồ sơ duy nhất, chương trình áp dụng, điểm, học phí và điều kiện tốt nghiệp lại dễ bị trộn lẫn.

Cần tách hai câu hỏi:

- **Đây là ai?** Trả lời bằng định danh người học trong một phạm vi quản lý đã xác định.
- **Người này đang hoặc đã học theo cam kết đào tạo nào?** Trả lời bằng từng hồ sơ đào tạo.

**Mã người học dùng chung giúp nối các hồ sơ của cùng một người; nó không làm các hồ sơ đó có cùng quyền lợi, nghĩa vụ hay kết quả học tập.**

Trong bài, “hồ sơ đào tạo” là bản ghi nghiệp vụ đại diện cho một lần tiếp nhận người học vào một chương trình trong bối cảnh cơ sở đào tạo, khóa và chương trình áp dụng cụ thể. Đây là quy ước mô hình để phân tích; khi triển khai phải đối chiếu cách gọi và cách mở hồ sơ của cơ sở thực tế.

## 2. Phân biệt các loại định danh

| Khái niệm | Trả lời câu hỏi | Phạm vi và lưu ý |
|---|---|---|
| Mã người học | Người nào đang được quản lý? | Duy nhất trong phạm vi định danh do đơn vị quản lý xác lập |
| Mã hồ sơ dự tuyển | Lần dự tuyển nào? | Một người có thể có nhiều hồ sơ theo đợt, ngành hoặc phương thức |
| Mã hồ sơ đào tạo | Lần theo học chương trình nào? | Gắn với người học, cơ sở đào tạo, khóa, chương trình áp dụng và quyết định tiếp nhận |
| Mã sinh viên/học viên hiển thị | Nhà trường dùng mã nào để giao dịch với người học? | Có thể là mã chung hoặc mã riêng theo hồ sơ, tùy chính sách |
| Mã tài khoản đăng nhập | Ai đang được xác thực vào hệ thống? | Không thay thế mã người học; tài khoản có thể khóa hoặc đổi cách đăng nhập |
| Định danh từ hệ thống ngoài | Bản ghi nào ở hệ thống nguồn? | Phải kèm hệ thống nguồn và phạm vi; không dùng một giá trị trần để nối dữ liệu |

Ví dụ, một người có mã người học `NH-000042`, hai mã hồ sơ đào tạo `DT-042-01`, `DT-042-02` và một tài khoản cổng học tập. Việc khóa tài khoản do mất thiết bị không làm hai hồ sơ đào tạo mất hiệu lực. Việc kết thúc `DT-042-01` không tự động kết thúc `DT-042-02`.

### Mã sinh viên có phải mã người học không?

Không thể quyết định chỉ qua tên trường dữ liệu. Có cơ sở dùng mã sinh viên ổn định qua nhiều chương trình; có cơ sở cấp mã mới khi mở hồ sơ mới. Khi khảo sát, cần xác định:

1. Mã được cấp lúc dự tuyển hay khi có quyết định nhập học?
2. Người học chương trình thứ hai giữ mã cũ hay được cấp mã khác?
3. Mã có duy nhất trong toàn cơ sở hay chỉ trong từng đơn vị, bậc học, khóa?
4. Khi mã bị nhập sai hoặc thay đổi, hệ thống còn tra cứu mã cũ không?
5. Mã nào xuất hiện trên bảng điểm, nghĩa vụ học phí và văn bằng?

Đừng lấy chuỗi có nhãn `student_id` làm khóa liên kết chung trước khi trả lời các câu hỏi này.

## 3. Phạm vi dùng chung phải được công bố

Một mã chỉ có ý nghĩa duy nhất trong phạm vi do bên có thẩm quyền quản lý mã đó quy định.

Ví dụ:

- Cơ sở Minh An quản lý chung định danh cho các khoa của mình.
- Một hệ thống có nhiều trường thành viên có thể dùng định danh riêng của từng trường và một lớp đối chiếu ở cấp hệ thống.
- Hai trường cùng dùng `000042` không có nghĩa là cùng một người.
- Cùng một người học ở hai trường không mặc nhiên cho phép trường này xem hồ sơ của trường kia.

Khóa đối chiếu phải đủ ngữ cảnh, chẳng hạn:

```text
(phạm_vi_định_danh = MINH_AN, mã_người_học = NH-000042)

(hệ_thống_nguồn = SIS_MA, cơ_sở = MA, mã_nguồn = SV240042)
    -> NH-000042
```

Nếu các cơ sở chưa có thỏa thuận quản trị định danh và quyền sử dụng dữ liệu, không nên tự hợp nhất chỉ vì cùng họ tên, số điện thoại hoặc giấy tờ. Có thể duy trì liên kết đối chiếu có kiểm soát thay vì biến mọi hồ sơ thành một bản ghi chung.

### Mã ổn định và mã dễ đọc

Mô hình thường có lợi khi tách:

- **Khóa nội bộ ổn định:** dùng để tham chiếu và không tái cấp cho người khác.
- **Mã giao dịch hiển thị:** phù hợp biểu mẫu, quy trình nhà trường, có lịch sử nếu thay đổi.

Không nên đưa ngành, khóa hoặc trạng thái học vào ý nghĩa bắt buộc của khóa người học. Những thuộc tính này có thể khác nhau giữa các hồ sơ. Nếu mã hiển thị đã có cấu trúc như vậy, không suy ngành hiện tại bằng cách tách chuỗi mã; hãy đọc từ hồ sơ đào tạo có hiệu lực.

## 4. Mô hình quan hệ tối thiểu

```mermaid
flowchart TD
    P[Người học trong phạm vi định danh] --> A1[Hồ sơ dự tuyển 1]
    P --> A2[Hồ sơ dự tuyển 2]
    P --> R1[Hồ sơ đào tạo 1]
    P --> R2[Hồ sơ đào tạo 2]
    R1 --> C1[Chương trình áp dụng cho khóa 1]
    R2 --> C2[Chương trình áp dụng cho khóa 2]
    R1 --> D1[Lần đăng ký học phần]
    D1 --> S[Lớp học phần]
    S --> T[Kỳ học]
    S --> H[Học phần được tổ chức giảng dạy]
    D1 --> E1[Lần thi 1]
    D1 --> E2[Lần thi 2]
    R2 --> N[Quyết định công nhận tín chỉ cho hồ sơ 2]
    N --> B[Minh chứng kết quả từ hồ sơ 1]
```

Sơ đồ chỉ biểu diễn quan hệ nghiệp vụ chính, không phải toàn bộ cấu trúc lưu trữ.

### 4.1. Những gì thuộc người học

Có thể đặt ở lớp định danh chung:

- Mã người học và phạm vi quản lý mã.
- Thông tin nhận diện cùng lịch sử đính chính.
- Liên kết tài khoản và các mã nguồn đã xác minh.
- Trạng thái xác minh định danh, nghi vấn trùng hoặc liên kết sai.

Một số thông tin liên hệ có thể dùng chung, nhưng địa chỉ nhận thông báo, người liên hệ hoặc yêu cầu xuất chứng từ vẫn có thể khác theo từng hồ sơ. Cần xác định mục đích của từng trường, không gom chỉ vì tên trường giống nhau.

### 4.2. Những gì thuộc hồ sơ đào tạo

Mỗi hồ sơ cần xác định tối thiểu:

- Người học sở hữu hồ sơ.
- Cơ sở đào tạo và đơn vị quản lý.
- Chương trình/ngành, bậc và hình thức đào tạo nếu có.
- Khóa tuyển sinh và chương trình áp dụng cho khóa đó.
- Quyết định nhập học hoặc căn cứ tiếp nhận.
- Trạng thái đào tạo và lịch sử hiệu lực.
- Các phiên bản chính sách liên quan tới từng quyết định học vụ.
- Liên kết đến đăng ký học phần, kết quả, công nhận tín chỉ, nghĩa vụ tài chính và xét tốt nghiệp.

Một người có thể có hồ sơ đã tốt nghiệp và hồ sơ khác đang học. Vì vậy, “đã tốt nghiệp” không nên là trạng thái duy nhất trên người học khiến toàn bộ hồ sơ khác bị đóng.

### 4.3. Không gắn mọi kết quả trực tiếp vào mã người học

Cần phân biệt rõ:

| Đối tượng | Ý nghĩa | Liên kết cần giữ |
|---|---|---|
| Học phần | Đơn vị học thuật trong danh mục, có phiên bản khi cần | Nội dung, tín chỉ, điều kiện theo bối cảnh chương trình |
| Lớp học phần | Một lần tổ chức giảng dạy học phần | Kỳ học, lịch, giảng viên, sức chứa, cơ sở tổ chức |
| Kỳ học | Khoảng thời gian học vụ có mã và lịch áp dụng | Cơ sở và lịch năm học tương ứng |
| Lần đăng ký | Việc một hồ sơ xin/được học một lớp học phần | Hồ sơ đào tạo, lớp học phần, trạng thái, thời điểm và căn cứ kiểm tra |
| Lần thi | Một lần dự thi/đánh giá thuộc quá trình học đã xác định | Lần đăng ký, thành phần đánh giá, đợt thi và lần thử |
| Quyết định công nhận tín chỉ | Việc chấp nhận minh chứng cho yêu cầu của hồ sơ đích | Hồ sơ đích, yêu cầu được đáp ứng, minh chứng và chính sách công nhận |

Chỉ lưu `mã_người_học + mã_học_phần + điểm` sẽ không giải thích được điểm thuộc chương trình nào, học ở lớp nào, học lại bao nhiêu lần, thi lại hay đã được công nhận ra sao.

## 5. Tình huống xuyên suốt tại cơ sở Minh An

**Toàn bộ tên, mã, ngưỡng và quy định dưới đây là dữ liệu giả định để học phân tích, không phải quy định chung cho các cơ sở đào tạo.**

Phạm vi định danh là `MA`. Người học có mã `NH-000042` sở hữu hai hồ sơ:

| Thuộc tính | DT-042-01 | DT-042-02 |
|---|---|---|
| Cơ sở đào tạo | Minh An | Minh An |
| Chương trình | Công nghệ thông tin | Kinh doanh số |
| Khóa | K2024 | K2026 |
| Chương trình áp dụng | CT-CNTT-K24/v1 | CT-KDS-K26/v2 |
| Trạng thái | Đang học | Đang học |
| Căn cứ tiếp nhận | QD-NH-2024-042 | QD-NH-2026-018 |

Các chính sách giả định dùng trong bài:

| Mã chính sách | Phạm vi và nội dung được dùng |
|---|---|
| MA-DINHDANH/v2 | Áp dụng trong Minh An cho việc định danh, đối chiếu và điều chỉnh từ 01/01/2026; một người có một mã hiện hành trong phạm vi MA |
| MA-DKHP/v3 | Áp dụng đăng ký kỳ 2026-HK1; một người chỉ được giữ một suất đăng ký đang hiệu lực trong cùng một lớp học phần |
| MA-TIENQUYET/v2 | Áp dụng kiểm tra đăng ký kỳ 2026-HK1; chỉ dùng kết quả hợp lệ của hồ sơ đang xét hoặc kết quả đã được công nhận cho hồ sơ đó |
| MA-CONGNHAN/v2 | Áp dụng hồ sơ đề nghị công nhận tiếp nhận từ 01/01/2026; yêu cầu quyết định theo từng hồ sơ đích và yêu cầu chương trình |
| MA-KETQUA/v2 | Áp dụng kết quả kỳ 2026-HK1; quy định cách dùng kết quả học lại, thi lại và xử lý phúc khảo của các lớp trong kỳ |

Trong dữ liệu bài tập, kết quả tiên quyết có trạng thái đạt khi đã chốt và điểm đạt ngưỡng 5,0 theo căn cứ đánh giá tương ứng. Đây chỉ là ngưỡng giả định, không dùng thay chính sách của cơ sở khác.

### Dữ liệu liên quan tới đăng ký

- Hồ sơ `DT-042-01` có kết quả `LT101` đã chốt: 6,0, đạt.
- Theo `CT-CNTT-K24/v1`, đăng ký `CSDL201` cần đạt `LT101`.
- Theo `CT-KDS-K26/v2`, yêu cầu nền tảng `YC-NENTANG` phải được đáp ứng trước khi đăng ký `CSDL201`.
- `LT101` là minh chứng có thể nộp xét `YC-NENTANG`, nhưng chưa có quyết định công nhận cho `DT-042-02`.
- Lớp `CSDL201-26A` thuộc kỳ `2026-HK1`, thứ Hai 08:00–10:00, sức chứa 30, hiện có 29 suất còn hiệu lực.
- Một đăng ký của `DT-042-02` ở lớp `TK101-26B` đã được xác nhận, cũng thứ Hai 08:00–10:00 trong cùng các tuần học.
- Một người khác là `NH-000099`, hồ sơ `DT-099-01`, đủ điều kiện, cũng muốn suất cuối của `CSDL201-26A`.

Khi nhận yêu cầu của `NH-000042`, hệ thống phải biết người này đang đăng ký **bằng hồ sơ nào**. Chỉ biết mã người học là chưa đủ để kiểm tra điều kiện.

## 6. Quy trình tạo và dùng định danh chung

### 6.1. Từ dự tuyển đến nhập học

Một luồng hợp lý trong phạm vi Minh An:

1. Tiếp nhận hồ sơ dự tuyển và giữ mã hồ sơ dự tuyển riêng.
2. Tìm ứng viên định danh đã có bằng các bằng chứng được chính sách cho phép.
3. Phân loại: khớp đã xác minh, nghi trùng, chưa tìm thấy hoặc có mâu thuẫn.
4. Nếu khớp đã xác minh, liên kết với người học hiện hữu.
5. Nếu chưa đủ bằng chứng, chuyển xử lý xác minh; không tự gộp chỉ để tránh sinh mã mới.
6. Khi đủ điều kiện theo quy trình tiếp nhận, tạo hồ sơ đào tạo với mã riêng và liên kết mã người học.
7. Ghi lại căn cứ liên kết, người/quy trình xác nhận, thời điểm và phiên bản chính sách.

Kết quả hai lần trúng tuyển không nhất thiết là hai người học. Ngược lại, hai người có cùng tên và ngày sinh không được xem là một người chỉ vì hệ thống tìm được bản ghi giống.

Việc có cấp mã người học từ giai đoạn dự tuyển hay chỉ sau nhập học là quyết định riêng của cơ sở. Trong mọi trường hợp, mã hồ sơ dự tuyển và quyết định nhập học vẫn phải được giữ để truy vết.

### 6.2. Khi người học quay lại

Khi cựu sinh viên nộp hồ sơ học chương trình mới:

- Tra cứu và xác minh định danh cũ.
- Giữ lịch sử chương trình đã hoàn thành.
- Mở hồ sơ đào tạo mới nếu chính sách tiếp nhận yêu cầu.
- Áp dụng khóa, chương trình và quy định của hồ sơ mới.
- Chỉ mang kết quả cũ sang dưới dạng minh chứng, rồi xét công nhận theo chính sách hồ sơ đích.

“Đã từng học ở trường” là căn cứ tra cứu, không phải quyết định miễn học phần.

### 6.3. Khi chuyển ngành hoặc đổi chương trình

Không mặc định mọi thay đổi đều tạo hồ sơ mới, cũng không mặc định chỉ sửa tên ngành trên hồ sơ cũ. Cơ sở phải quy định trường hợp:

- Giữ hồ sơ nhưng thêm một giai đoạn chương trình áp dụng.
- Kết thúc hồ sơ cũ và mở hồ sơ mới.
- Chỉ điều chỉnh dữ liệu nhập sai, không phát sinh một lần đào tạo khác.

Dù chọn cách nào, cần lưu căn cứ, thời điểm hiệu lực và chương trình đã dùng cho các quyết định trước đó. Không thay chương trình hiện tại rồi tính lại toàn bộ lịch sử như thể nó luôn có hiệu lực từ đầu.

## 7. Mã chung ảnh hưởng tới kiểm tra học vụ như thế nào?

### 7.1. Điều kiện tiên quyết: xét đúng hồ sơ đích

Với yêu cầu từ `DT-042-01`, kết quả `LT101` có thể được dùng vì đã hợp lệ và đúng yêu cầu của `CT-CNTT-K24/v1`.

Với yêu cầu từ `DT-042-02`, cùng kết quả đó chưa đủ. Cần có quyết định công nhận đáp ứng `YC-NENTANG` theo `MA-CONGNHAN/v2` và chương trình đích.

Do đó:

```text
Cùng người học
    không suy ra cùng chương trình áp dụng
    không suy ra cùng yêu cầu tiên quyết
    không suy ra kết quả được tự động dùng chéo
```

Bằng chứng kiểm tra nên ghi hồ sơ đích, chương trình áp dụng, yêu cầu tiên quyết, kết quả/ quyết định đã dùng, thời điểm và chính sách. Nhờ đó có thể giải thích vì sao cùng một người được chấp nhận ở hồ sơ này nhưng bị từ chối ở hồ sơ kia.

### 7.2. Trùng lịch: có trường hợp phải nhìn xuyên hồ sơ

Người học chỉ có một quỹ thời gian, dù có nhiều hồ sơ. Nếu Minh An không cho phép học hai lớp đồng thời, kiểm tra lịch cần xét các đăng ký đang hiệu lực của người đó trong phạm vi dữ liệu được phép dùng.

Trong tình huống trên, đăng ký `CSDL201-26A` bằng `DT-042-01` đạt điều kiện tiên quyết nhưng vẫn trùng lịch `TK101-26B` của `DT-042-02`. Không được bỏ qua chỉ vì mã hồ sơ khác nhau.

Cần so cả ngày, giờ, các tuần/ngày thực học và múi giờ nếu có, không chỉ nhãn “thứ Hai”. Cách xử lý học trực tuyến không đồng bộ, lớp được phép trùng hoặc ngoại lệ có phê duyệt phải dựa trên chính sách cụ thể. Với dữ liệu từ cơ sở khác chưa tích hợp, hệ thống cần nói rõ phần lịch chưa kiểm tra thay vì kết luận chắc chắn không trùng.

Thông báo cho người học có thể chỉ cần nêu “trùng với một lớp đã đăng ký ở chương trình khác”. Cán bộ không được phân quyền xem hồ sơ kia không vì thế mà được xem toàn bộ nội dung của nó.

### 7.3. Tranh suất cuối: kiểm soát ở cả người học và lớp học phần

Để xét riêng bài toán suất, giả sử người học đã đổi `TK101-26B` sang lịch không trùng và `DT-042-02` đã có quyết định công nhận hợp lệ.

Khi hai hồ sơ của `NH-000042` cùng gửi yêu cầu vào `CSDL201-26A`:

- Hai yêu cầu có thể khác mã yêu cầu, nhưng vẫn là cùng người vào cùng lớp.
- Theo `MA-DKHP/v3`, tối đa một yêu cầu được giữ suất đang hiệu lực.
- Phải xác định rõ hồ sơ sở hữu lần đăng ký được nhận.
- Hồ sơ còn lại không tự có một lần học đã hoàn thành; việc sử dụng kết quả cho hồ sơ đó đi qua công nhận nếu chính sách cho phép.

Nếu `NH-000099` tranh cùng suất cuối, ràng buộc sức chứa phải được bảo đảm tại lúc xác nhận, không chỉ lúc mở màn hình. Hệ thống cần xử lý việc kiểm tra và giữ suất như một quyết định nhất quán, tránh hai yêu cầu cùng đọc “còn 1” rồi đều được chấp nhận.

Các kết quả hợp lệ có thể khác nhau theo thứ tự chấp nhận yêu cầu; không được khẳng định người nào thắng khi đề chưa cho dữ liệu thứ tự. Các điều phải giữ là: không vượt 30 suất và `NH-000042` không có hai suất trong cùng lớp.

### 7.4. Danh sách chờ: không để nhiều hồ sơ thành nhiều vé ưu tiên

Nếu chính sách danh sách chờ chỉ cho một vị trí trên mỗi người trong cùng lớp, cần đối chiếu theo mã người học, đồng thời giữ hồ sơ đích dùng xét điều kiện.

Ví dụ một người gửi lại yêu cầu bằng hồ sơ khác:

- Không tự tăng cơ hội bằng cách tạo vị trí chờ thứ hai.
- Không tự đổi hồ sơ đích nếu chương trình, điều kiện hoặc nghĩa vụ học phí thay đổi.
- Ghi nhận yêu cầu đổi hồ sơ và kiểm tra lại theo quy định.
- Khi được mời nhận suất, kiểm tra lại điều kiện còn hiệu lực, trùng lịch và hạn phản hồi.

Nếu phát hiện hai mã người học thực ra cùng một người đang giữ hai vị trí chờ, phải xử lý thứ tự theo chính sách đã công bố và lưu dấu quyết định. Không xóa ngẫu nhiên một vị trí hoặc tự chọn vị trí có lợi nhất sau khi gộp.

### 7.5. Học lại, thi lại và phúc khảo: giữ đúng chuỗi sự kiện

- **Học lại:** tạo lần đăng ký mới vào lớp học phần phù hợp; không sửa lớp hoặc kỳ của lần đăng ký cũ.
- **Thi lại:** tạo lần thi theo quy định của lần đăng ký liên quan; không tự biến thành một lần đăng ký học mới.
- **Phúc khảo:** gắn với kết quả/lần thi cụ thể, có trạng thái tiếp nhận, xử lý và quyết định. Điểm thay đổi phải có lịch sử.
- **Cách chọn kết quả dùng tính tích lũy:** theo chương trình và chính sách áp dụng cho hồ sơ, không mặc định luôn chọn điểm cao nhất hoặc lần gần nhất.

Nếu kết quả ở `DT-042-01` đã được dùng làm minh chứng cho quyết định công nhận ở `DT-042-02`, một quyết định phúc khảo làm thay đổi kết quả nguồn phải kích hoạt rà soát các quyết định phụ thuộc theo chính sách. Không âm thầm ghi đè điểm của hồ sơ đích và không xóa quyết định công nhận cũ.

### 7.6. Học phí và tốt nghiệp: cùng người, khác nghĩa vụ

Mã chung cho phép tổng hợp thông tin, nhưng không xác định thay chủ thể của nghĩa vụ:

- Khoản thu cần truy về hồ sơ/lần đăng ký hoặc căn cứ thu cụ thể.
- Khoản đã nộp phải có quy tắc phân bổ, không tự bù giữa hai chương trình.
- Học bổng, miễn giảm và điều kiện nợ phí phải xét đúng phạm vi chính sách.
- Xét tốt nghiệp phải dùng chương trình áp dụng và kết quả hợp lệ của từng hồ sơ.

Một hồ sơ có nợ không mặc nhiên khóa toàn bộ hồ sơ khác. Nếu cơ sở áp dụng hạn chế liên hồ sơ, phạm vi, căn cứ và thời điểm hiệu lực phải rõ ràng. Tương tự, tốt nghiệp chương trình thứ nhất không tự làm chương trình thứ hai đủ tín chỉ.

## 8. Xử lý trùng định danh và liên kết nhầm

### 8.1. Hai dạng sai khác nhau

| Dạng sai | Ví dụ | Rủi ro |
|---|---|---|
| Một người bị cấp hai mã | NH-000042 và NH-009842 đều là cùng người | Bỏ sót trùng lịch, giữ hai suất, phân mảnh kết quả |
| Hai người bị gộp thành một | Hai người cùng tên bị nối chung hồ sơ | Lộ dữ liệu, nhận nhầm điểm, thu nhầm phí, xét học vụ sai |

Không nên chữa dạng thứ nhất bằng cách làm tăng nguy cơ dạng thứ hai. Email, số điện thoại, tên hoặc giấy tờ đều cần được hiểu trong ngữ cảnh: có thể thay đổi, nhập sai, dùng chung hoặc đang được đính chính.

### 8.2. Gộp định danh không phải gộp hồ sơ đào tạo

Với hai mã đã được xác minh thuộc cùng người:

1. Xác định mã hiện hành theo `MA-DINHDANH/v2`.
2. Kiểm kê các hồ sơ và mã nguồn đang liên kết.
3. Phát hiện xung đột: hai suất cùng lớp, nhiều vị trí chờ, khoản thu có nguy cơ ghi nhận trùng hoặc thông tin nhân thân mâu thuẫn.
4. Phê duyệt xử lý định danh và các xung đột theo đúng thẩm quyền.
5. Duy trì mã cũ dưới dạng mã đã thay thế để còn tra cứu và đối soát.
6. Giữ nguyên các mã hồ sơ đào tạo và lịch sử nghiệp vụ.
7. Thông báo thay đổi cho các hệ thống tích hợp theo phạm vi đã cho phép.
8. Ghi nhật ký đủ để kiểm toán và khôi phục liên kết khi phát hiện sai.

Không xóa một hồ sơ đào tạo chỉ vì người học bị trùng mã. Hai lần học có thể đều hợp lệ.

### 8.3. Tách khi đã gộp nhầm

Cần quy trình riêng để xác định hồ sơ, kết quả, khoản thu, tài khoản và mã nguồn thực sự thuộc người nào. Không chỉ cấp thêm một mã mới rồi để nguyên tất cả liên kết cũ.

Trong thời gian xử lý:

- Hạn chế các quyết định có nguy cơ dựa trên dữ liệu lẫn, theo phạm vi được phê duyệt.
- Bảo vệ các hồ sơ không bị ảnh hưởng để tránh đình trệ không cần thiết.
- Đánh giá lại quyết định học vụ đã dùng dữ liệu sai.
- Kiểm tra quyền tài khoản và khả năng truy cập sau khi tách.
- Lưu căn cứ sửa, không sửa lịch sử như thể sai sót chưa từng xảy ra.

Khả năng truy vết này là một phần của nghiệp vụ định danh, không phải thao tác “dọn dữ liệu” thuần túy.

## 9. Quy tắc cần chốt trong phân tích

Các quy tắc dưới đây là những quyết định cần được cơ sở đào tạo xác nhận, không phải chuẩn bắt buộc chung:

| Mã quy tắc đề xuất | Quyết định cần làm rõ |
|---|---|
| ID-01 | Phạm vi duy nhất của mã người học và đơn vị chịu trách nhiệm cấp mã |
| ID-02 | Bằng chứng nào đủ để nối hồ sơ mới với người đã có; trường hợp nào cần xác minh thủ công |
| ID-03 | Khi nào mở hồ sơ đào tạo mới, khi nào thêm giai đoạn chương trình áp dụng |
| ID-04 | Mã cũ được giữ, chuyển hướng tra cứu và đối soát ra sao; không cấp lại mã cho người khác |
| ID-05 | Chính sách nào xét trong một hồ sơ, chính sách nào xét xuyên các hồ sơ của cùng người |
| ID-06 | Một người có được giữ nhiều suất/vị trí chờ trong cùng lớp học phần không |
| ID-07 | Điều kiện công nhận tín chỉ giữa các hồ sơ, kể cả cùng người và cùng cơ sở |
| ID-08 | Thẩm quyền gộp, tách và xử lý tác động tới điểm, học phí, đăng ký, văn bằng |
| ID-09 | Cách phân quyền xem/sửa thông tin chung và thông tin riêng từng hồ sơ |
| ID-10 | Hiệu lực, chuyển tiếp và căn cứ chọn phiên bản chính sách cho từng quyết định |

Đối với dữ liệu lịch sử, chỉ lưu “phiên bản hiện hành” là chưa đủ. Một quyết định cần biết đã dùng chính sách nào, chương trình nào, dữ liệu đầu vào nào và có bị điều chỉnh bởi quyết định sau đó không.

## 10. Giao tiếp giữa các hệ thống và quyền truy cập

### 10.1. Tích hợp không nên chỉ gửi mã người học

Một yêu cầu ghi điểm chỉ có `NH-000042` và `CSDL201` là thiếu ngữ cảnh. Tùy loại nghiệp vụ, thông điệp cần chỉ rõ:

```text
phạm vi định danh: MA
người học: NH-000042
hồ sơ đào tạo: DT-042-01
kỳ học: 2026-HK1
lớp học phần: CSDL201-26A
lần đăng ký: DK-2026-00421
lần thi: THI-2026-00421-01
nguồn gửi và mã sự kiện nguồn: xác định được, chống ghi nhận lặp
```

Đây là ví dụ trường dữ liệu, không phải giao thức bắt buộc. Mỗi tác vụ chỉ truyền dữ liệu cần thiết; đăng ký học phần không cần mang toàn bộ giấy tờ định danh.

Nếu hệ thống nguồn dùng mã sinh viên riêng theo chương trình, bảng đối chiếu phải giữ cả ngữ cảnh hồ sơ. Khi nhận lại cùng một sự kiện, hệ thống không được tạo thêm người học, lần đăng ký hoặc khoản thu.

Trường hợp không tìm được mã nguồn, đã thay mã hoặc có nhiều kết quả đối chiếu cần được đưa vào hàng chờ xử lý, không tự chọn bản ghi đầu tiên.

### 10.2. Liên kết được không có nghĩa là xem được

Các nhóm quyền cần phân biệt:

- Người học xem các hồ sơ đã xác minh thuộc mình.
- Cán bộ chương trình xem dữ liệu thuộc phạm vi công việc được giao.
- Bộ phận định danh được xử lý liên kết nhưng không mặc nhiên có quyền sửa điểm.
- Bộ phận tài chính xem nghĩa vụ và chứng từ cần thiết, không nhất thiết xem toàn bộ hồ sơ dự tuyển.
- Tác vụ kiểm tra trùng lịch có thể cần kết quả “có xung đột” mà không cần tiết lộ chi tiết chương trình khác.

Không dùng mã người học trong đường dẫn hay giao diện làm bằng chứng phân quyền. Việc một tài khoản biết mã của người khác không cho phép mở hồ sơ của người đó. Thời hạn lưu dữ liệu, quyền sửa và chia sẻ phải được xác định theo cơ sở, mục đích và quy định áp dụng, không tự đặt một thời hạn chung cho mọi loại hồ sơ.

## 11. Các tình huống kiểm chứng

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Người học trở lại học chương trình mới | Giữ định danh đã xác minh; tạo/tiếp nhận hồ sơ theo đúng quy tắc; không sao chép trạng thái tốt nghiệp |
| Hai người trùng tên và ngày sinh | Không tự gộp; có luồng xác minh |
| Một người đổi email | Không tạo người học mới, không làm đứt lịch sử hồ sơ |
| Cùng mã số từ hai trường | Không nối nếu thiếu phạm vi và căn cứ |
| Một hồ sơ đủ tiên quyết, hồ sơ khác chưa được công nhận | Kết quả xét khác nhau và giải thích được |
| Hai hồ sơ của cùng người trùng lịch | Phát hiện đúng phạm vi lịch có quyền kiểm tra |
| Hai hồ sơ cùng tranh một lớp còn một suất | Không vượt sức chứa, không giữ hai suất trái chính sách |
| Gửi lại cùng yêu cầu đăng ký | Không sinh thêm lần đăng ký hoặc nghĩa vụ thu trùng |
| Một người nằm trong danh sách chờ bằng hai mã trùng | Có quyết định xử lý vị trí theo chính sách; còn lịch sử |
| Học lại hoặc thi lại | Giữ lần đăng ký và lần thi cũ, thêm đúng đối tượng mới |
| Phúc khảo làm đổi kết quả đã dùng để công nhận | Truy được hồ sơ đích và phát sinh rà soát đúng quy định |
| Gộp nhầm rồi tách | Hồ sơ, tài khoản và quyền xem được sửa đúng chủ; quyết định bị ảnh hưởng được rà soát |
| Một hồ sơ tốt nghiệp, hồ sơ khác đang học | Hai trạng thái vẫn độc lập |
| Chính sách mới thay chính sách cũ | Giải thích được quyết định lịch sử và quy tắc chuyển tiếp |

Các kiểm chứng nên kiểm tra cả **kết quả** lẫn **dấu vết căn cứ**. Một đăng ký bị từ chối đúng nhưng không truy được hồ sơ và chính sách đã dùng vẫn chưa đủ để giải quyết khiếu nại.

## Sản phẩm mẫu: gói quyết định dùng chung định danh, tách riêng hồ sơ

### Bối cảnh và dữ kiện đầu vào

Dùng dữ liệu Minh An ở mục 5, với một nhánh xử lý đầu-cuối được xác định như sau. Đây vẫn là dữ liệu giả định, không phải quy tắc dùng chung cho mọi cơ sở:

- Định danh `MA/NH-000042` đã được xác minh; `DT-042-01` và `DT-042-02` đều thuộc người này, giữ nguyên hai quyết định tiếp nhận và hai chương trình theo khóa.
- Minh An áp dụng quy tắc không chấp nhận trùng các buổi học đồng bộ trong `MA-DKHP/v3` cho nhánh này. Ban đầu lịch hai lớp vẫn trùng như mục 5.
- Kết quả `LT101` đã chốt 6,0 ở `DT-042-01` được lập thành minh chứng `MC-LT101-042`, có liên kết về bản ghi kết quả và lần học nguồn. Ban đầu hồ sơ đích chưa được công nhận.
- Sau bước từ chối ban đầu, cơ quan có thẩm quyền ban hành `QD-CN-042-02-01`, công nhận minh chứng này đáp ứng `YC-NENTANG` cho `DT-042-02` theo `CT-KDS-K26/v2` và `MA-CONGNHAN/v2`. Đăng ký `TK101-26B` cũng được chuyển lịch hợp lệ, không còn buổi nào trùng `CSDL201-26A`.
- Tại lần kiểm tra xác nhận, lớp vẫn có 29/30 suất. Thứ tự tiếp nhận đã được xác định: yêu cầu `YC-DK-02` của `DT-042-02` được xử lý trước, kế tiếp là `YC-DK-01` của `DT-042-01`, rồi yêu cầu của `NH-000099`. Không có yêu cầu khác làm thay đổi sức chứa trong nhánh này.

### Luồng xử lý và bộ kết quả hoàn chỉnh

| Bước | Kiểm tra hoặc quyết định | Đầu ra nghiệp vụ phải giữ |
|---|---|---|
| 1. Xác định chủ hồ sơ | Tra `MA/NH-000042`, xác minh cả hai hồ sơ | Một mã người học hiện hành; hai hồ sơ `DT-042-01` và `DT-042-02` không bị hợp nhất, không cấp mã mới vì học thêm chương trình |
| 2. Kiểm tra lần đầu bằng `DT-042-02` | Theo `MA-TIENQUYET/v2`, chưa có công nhận cho `YC-NENTANG`; lịch còn trùng theo `MA-DKHP/v3` | Quyết định từ chối với hai lý do riêng, hồ sơ đích `DT-042-02`, chương trình `CT-KDS-K26/v2`, các phiên bản chính sách và thời điểm kiểm tra; chưa giữ suất |
| 3. Hoàn thiện căn cứ | Tiếp nhận `QD-CN-042-02-01` và lịch điều chỉnh đã có hiệu lực | Liên kết `MC-LT101-042` → quyết định công nhận → yêu cầu `YC-NENTANG` của hồ sơ đích; giữ nguyên kết quả và lần học nguồn |
| 4. Kiểm tra lại yêu cầu `YC-DK-02` | Xác minh quyền dùng hồ sơ; tiên quyết đạt qua công nhận; không trùng lịch; cùng người chưa có suất; lớp còn 1 suất | Xác nhận lần đăng ký `DK-MAU-042-02` cho `DT-042-02`, lớp `CSDL201-26A`, kỳ `2026-HK1`; số suất đang hiệu lực chuyển từ 29 lên 30 trong cùng quyết định nhất quán |
| 5. Xử lý hai yêu cầu kế tiếp | `YC-DK-01` thuộc cùng người đã giữ suất; người `NH-000099` không còn suất | `YC-DK-01` không tạo lần đăng ký thứ hai; yêu cầu của `NH-000099` không được xác nhận do đầy lớp. Không tự tạo vị trí chờ vì nhánh này chưa quy định chính sách chờ |
| 6. Trả kết quả và đối soát | Đối chiếu yêu cầu, lần đăng ký và căn cứ | Người học nhận xác nhận cho đúng hồ sơ; cán bộ chỉ thấy dữ liệu được phân quyền. Khi gửi lại `YC-DK-02`, trả kết quả đã ghi nhận, không tăng suất hoặc phát sinh nghĩa vụ thu trùng |

**Tập bản ghi kết quả cần nghiệm thu:**

| Đối tượng | Giá trị hoặc liên kết chốt trong nhánh mẫu |
|---|---|
| Định danh hiện hành | `MA/NH-000042`; hai hồ sơ đào tạo vẫn giữ mã riêng |
| Hồ sơ sở hữu lần đăng ký mới | `DT-042-02`, khóa `K2026`, chương trình `CT-KDS-K26/v2`, căn cứ tiếp nhận `QD-NH-2026-018` |
| Công nhận tiên quyết | `QD-CN-042-02-01`: đích `DT-042-02/YC-NENTANG`, nguồn `MC-LT101-042` thuộc `DT-042-01`, chính sách `MA-CONGNHAN/v2` |
| Lần đăng ký được xác nhận | `DK-MAU-042-02`, từ yêu cầu `YC-DK-02`, lớp `CSDL201-26A`, học phần `CSDL201`, kỳ `2026-HK1`, trạng thái đã xác nhận |
| Căn cứ kiểm tra đăng ký | `MA-DKHP/v3`, `MA-TIENQUYET/v2`, chương trình đích, quyết định công nhận, lịch có hiệu lực và sức chứa tại thời điểm xác nhận |
| Số suất sau xử lý | 30/30; `NH-000042` giữ đúng 1 suất trong lớp; `DT-042-01` không tự có thêm lần học `CSDL201` |
| Dấu vết | Mã yêu cầu nguồn, thời điểm từng quyết định, người/quy trình xử lý, trạng thái trước/sau; không xóa quyết định từ chối ban đầu |

Không tạo lần thi ngay từ việc được nhận vào lớp. Lần thi sẽ phát sinh theo quá trình tổ chức đánh giá của lần đăng ký này, không được lấy lần thi nguồn của `LT101` làm lần thi `CSDL201`.

### Ba điểm phân tích thiết kế

1. **Chọn hai phạm vi xét khác nhau:** tiên quyết dùng hồ sơ đích và chương trình của khóa; trùng lịch và giới hạn một suất cùng lớp dùng người học chung theo `MA-DKHP/v3`. Nếu chỉ dùng một khóa cho mọi kiểm tra, hoặc sẽ nhận nhầm tiên quyết, hoặc bỏ sót xung đột giữa hai hồ sơ.
2. **Công nhận là quyết định có nguồn và đích:** `QD-CN-042-02-01` đáp ứng một yêu cầu của `DT-042-02`, không chuyển quyền sở hữu điểm `LT101` hay nhân đôi lần học. Thiết kế này giữ được đường đi để rà soát khi nguồn bị đính chính/phúc khảo.
3. **Xác nhận suất gắn với một lần đăng ký và mã yêu cầu:** kiểm tra sức chứa và giới hạn cùng người phải còn đúng tại lúc xác nhận. Gửi lại cùng yêu cầu chỉ đọc kết quả đã có; một yêu cầu mới từ hồ sơ khác vẫn bị kiểm tra giới hạn cùng người, chứ không được xem như một người khác.

### Nhánh ngoại lệ và tiêu chí chấp nhận

Nếu mới có hồ sơ đề nghị công nhận nhưng **chưa có** `QD-CN-042-02-01` hợp lệ, việc đã hết trùng lịch vẫn không đủ để nhận `YC-DK-02`: tiên quyết của hồ sơ đích chưa đạt. Nếu tại bước 4 suất cuối đã thuộc một yêu cầu hợp lệ khác, không được giữ kết quả “còn 1” từ lần kiểm tra trước để xác nhận vượt 30. Muốn chuyển sang danh sách chờ phải bổ sung chính sách của Minh An về phạm vi duy nhất, thứ tự, hồ sơ đích và thời hạn nhận suất, không tự suy từ mã người học.

| Mã | Given | When | Then |
|---|---|---|---|
| AC-01 | Người và hai hồ sơ đã xác minh như đầu vào | Mở cổng học tập cho người học | Hiển thị hai hồ sơ được quyền xem dưới cùng định danh, không gộp chương trình hoặc trạng thái |
| AC-02 | `DT-042-02` chưa được công nhận và lịch còn trùng | Gửi yêu cầu đăng ký lần đầu | Không xác nhận, không giữ suất; lưu đủ hai căn cứ từ chối |
| AC-03 | Công nhận và lịch điều chỉnh có hiệu lực, lớp còn 1 suất | Xử lý `YC-DK-02` trước hai yêu cầu còn lại | Tạo đúng một lần đăng ký như bảng kết quả, nâng số suất lên 30 |
| AC-04 | `DK-MAU-042-02` đã xác nhận | Nhận lại `YC-DK-02` hoặc nhận `YC-DK-01` từ hồ sơ kia | Yêu cầu lặp trả kết quả cũ; yêu cầu khác không tạo thêm suất cho cùng người |
| AC-05 | Chỉ có đề nghị công nhận, chưa có quyết định hợp lệ | Kiểm tra hồ sơ đích dù lịch đã hết trùng | Từ chối vì thiếu tiên quyết, không dùng điểm nguồn chỉ vì trùng mã người học |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể (Sai → Đúng) |
|---|---|---|
| Đặt trạng thái tốt nghiệp duy nhất trên người học rồi đóng mọi hồ sơ | Đồng nhất người với lần học, khiến hồ sơ chương trình thứ hai mất khả năng đăng ký | `NH-000042 = tốt nghiệp` cho mọi tác vụ → giữ trạng thái trên từng hồ sơ; xét `DT-042-02` độc lập theo chương trình và căn cứ của nó |
| Tự nối hai bản ghi vì trùng tên/email hoặc cùng chuỗi `000042` | Thiếu phạm vi và bằng chứng, có thể gộp hai người khác nhau, lộ điểm và khoản thu | Khớp chuỗi → ứng viên cần xác minh; chỉ chốt liên kết có phạm vi cơ sở, mã nguồn và căn cứ theo `MA-DINHDANH/v2` |
| Dùng ngay điểm ở `DT-042-01` để cho `DT-042-02` đạt tiên quyết | Nhầm cùng người với cùng quyền sử dụng kết quả, bỏ qua chương trình theo khóa | Sao chép điểm → quyết định công nhận gắn hồ sơ đích, `YC-NENTANG`, minh chứng và `MA-CONGNHAN/v2`; chưa có quyết định thì chưa đạt |
| Chỉ tìm lịch trong hồ sơ đang gửi yêu cầu | Khóa tra cứu quá hẹp, cho phép một người vào hai lớp đồng thời | Lọc chỉ `DT-042-01` → kiểm tra các lịch có hiệu lực thuộc cùng người trong phạm vi được phép; chỉ trả thông tin xung đột cần thiết |
| Mỗi hồ sơ đều được nhận vì màn hình cùng báo còn một suất | Kiểm tra trước nhưng không bảo đảm tại lúc xác nhận; mã yêu cầu khác bị nhầm là người khác | Hai hồ sơ = hai suất → kiểm tra đồng thời giới hạn người/lớp và sức chứa khi xác nhận; yêu cầu lặp không tăng suất, yêu cầu mới vẫn kiểm tra cùng người |
| Xóa một hồ sơ, các mã cũ hoặc toàn bộ liên kết sau khi gộp trùng | Nhầm gộp định danh với gộp lịch sử học, làm mất dấu nguồn và có thể để sai quyền tài khoản | Xóa cho sạch → giữ mã thay thế, hai hồ sơ hợp lệ, căn cứ gộp/tách; đối soát đăng ký, công nhận, học phí và quyền truy cập sau sửa |

## Bài thực hành

Sáu bài dưới đây là **những nhánh độc lập** trên cơ sở giả định Minh An; không cộng dồn thay đổi giữa các bài. Dùng các phiên bản chính sách ở mục 5. Với các bài cần kiểm tra lịch, giả định `MA-DKHP/v3` của Minh An không cho phép trùng các buổi học đồng bộ như nhánh mẫu.

1. **Xét hồ sơ đúng phạm vi.** Đầu vào: `DT-042-01` dùng `CT-CNTT-K24/v1`, có `LT101` chốt 6,0; `CSDL201-26A` thứ Hai 08:00–10:00, còn 1/30 suất; `DT-042-02` của cùng người có đăng ký `TK101-26B` trùng toàn bộ giờ và tuần học. Yêu cầu: lập bảng kết quả tiên quyết, lịch và quyết định có/không xác nhận; ghi đối tượng dùng cho từng phép kiểm tra.
2. **Đổi hồ sơ nhưng chưa đổi căn cứ.** Đầu vào: giữ dữ liệu trùng lịch như bài 1; yêu cầu mới dùng `DT-042-02`, `CT-KDS-K26/v2` đòi `YC-NENTANG`; điểm `LT101` nằm ở `DT-042-01` và chưa có công nhận cho hồ sơ đích. Yêu cầu: trả hai lý do từ chối và liệt kê hai thay đổi nghiệp vụ cần có trước lần kiểm tra lại, không dùng việc đổi hồ sơ làm cách né lịch.
3. **Tranh suất cuối.** Đầu vào: đã hết trùng lịch, hai hồ sơ của `NH-000042` đều đủ tiên quyết bằng căn cứ hợp lệ riêng; `NH-000099` cũng đủ điều kiện; lớp có 29/30 suất; không có dữ liệu thứ tự xác nhận. Yêu cầu: nêu ba bất biến cần giữ và hai dạng kết quả hợp lệ tùy người được nhận trước; chỉ rõ điều chưa thể kết luận. Không tự thêm cơ chế danh sách chờ.
4. **Dùng kết quả cho chương trình thứ hai.** Đầu vào: `DT-042-01` đã hoàn thành `CSDL201` với điểm chốt 7,0 và lần đăng ký/lần thi nguồn xác định được; `DT-042-02` cần yêu cầu `YC-CSDL` nhưng chưa có công nhận. Giả định `MA-CONGNHAN/v2` cho phép xét minh chứng này sau thẩm định, không tự động chấp nhận. Yêu cầu: thiết kế bản ghi đề nghị/quyết định công nhận tối thiểu, tách trạng thái chưa duyệt và đã duyệt; viết một tiêu chí Given–When–Then để ngăn sao chép lần học.
5. **Gộp mã trùng mà không mất hồ sơ.** Đầu vào: đã xác minh `MA/NH-009842` và `MA/NH-000042` là cùng người; hồ sơ `DT-042-01` đang gắn mã thứ nhất và `DT-042-02` gắn mã thứ hai. Cơ quan có thẩm quyền chọn `NH-000042` làm mã hiện hành theo `MA-DINHDANH/v2`. Yêu cầu: đưa ra ít nhất năm bước thực hiện, nêu các đối tượng không được xóa và cách kiểm tra quyền tài khoản sau gộp.
6. **Phúc khảo ảnh hưởng công nhận.** Đầu vào: kết quả nguồn `KQ-LT101-042` của `DT-042-01` đổi từ 6,0 xuống 4,0 sau quyết định phúc khảo hợp lệ theo `MA-KETQUA/v2`; ngưỡng đạt là 5,0. `QD-CN-042-02-01` đã dùng kết quả này để đáp ứng `YC-NENTANG` ở `DT-042-02`; một đăng ký và một hồ sơ xét tốt nghiệp đang dùng quyết định công nhận đó. Trong nhánh này, `MA-CONGNHAN/v2` yêu cầu rà soát khi nguồn không còn đạt, nhưng chưa có quyết định thu hồi/điều chỉnh công nhận. Yêu cầu: vẽ chuỗi phụ thuộc bằng văn bản và lập ba nhóm: dữ liệu giữ lịch sử, quyết định cần rà soát, hành động chưa được tự thực hiện.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Tiên quyết đạt:** xét `DT-042-01` với `CT-CNTT-K24/v1`, dùng kết quả `LT101` hợp lệ của chính hồ sơ. **Lịch không đạt:** xét lịch có hiệu lực của `NH-000042`, bao gồm `TK101-26B` ở hồ sơ kia. **Chưa xác nhận:** còn suất không bù được điều kiện lịch, vì cùng một người không thể tham dự hai buổi đồng bộ bị cấm trùng theo giả định chính sách.
2. Hai lý do là **chưa đáp ứng `YC-NENTANG` ở hồ sơ đích** và **trùng lịch cùng người**. Trước khi kiểm tra lại cần có quyết định công nhận hợp lệ cho `DT-042-02` và thay đổi lịch/đăng ký hợp lệ để hết xung đột. Không chuyển điều kiện đạt của hồ sơ này sang hồ sơ kia chỉ bằng mã chung; nộp đề nghị công nhận chưa tương đương được duyệt.
3. Ba bất biến: không vượt **30 suất**; `NH-000042` không giữ hai suất đang hiệu lực trong cùng lớp; mỗi lần đăng ký được nhận có **một hồ sơ sở hữu xác định**. Nếu người 042 được nhận trước, chỉ một trong hai hồ sơ của họ có suất và người 099 không được xác nhận. Nếu người 099 được nhận trước, cả hai yêu cầu của 042 không được xác nhận vì hết suất. Chưa biết ai thắng hoặc hồ sơ nào của 042 được nhận do thiếu thứ tự xác nhận; không thể tự kết luận có vị trí chờ.
4. Bản ghi tối thiểu gồm mã đề nghị/quyết định, người học, hồ sơ đích `DT-042-02`, `CT-KDS-K26/v2`, yêu cầu `YC-CSDL`, hồ sơ nguồn `DT-042-01`, mã kết quả và lần đăng ký/lần thi nguồn, phạm vi được công nhận, `MA-CONGNHAN/v2`, trạng thái, thẩm quyền và thời điểm hiệu lực. Khi chưa duyệt, minh chứng chưa đáp ứng yêu cầu đích; khi được duyệt, quyết định tạo liên kết đáp ứng chứ không sinh lần đăng ký/lần thi mới. **Given** chỉ có đề nghị chưa duyệt, **When** xét `YC-CSDL` ở hồ sơ đích, **Then** chưa tính đạt và không sao chép lần học nguồn. Nếu không tách hai trạng thái, một đề nghị bị từ chối cũng có thể bị tính nhầm vào tích lũy.
5. Một trình tự đạt: (a) lưu căn cứ xác minh và phê duyệt chọn mã hiện hành; (b) kiểm kê hồ sơ, mã nguồn, tài khoản và quyết định liên quan; (c) phát hiện/xử lý xung đột suất, chờ, khoản thu theo đúng chính sách; (d) cập nhật liên kết định danh về `NH-000042`, giữ `NH-009842` là mã đã thay thế, không tái cấp; (e) giữ cả hai hồ sơ, lần học, kết quả, chứng từ và quyết định; (f) đối soát tích hợp và quyền tài khoản bằng kiểm tra được xem đúng hai hồ sơ của chủ thể nhưng không xem được hồ sơ người khác. Không xóa hồ sơ để chữa trùng vì hai lần theo học vẫn là hai cam kết đào tạo hợp lệ.
6. Chuỗi: **lần thi/kết quả nguồn `KQ-LT101-042` → minh chứng → `QD-CN-042-02-01` → `DT-042-02/YC-NENTANG` → đăng ký và hồ sơ xét tốt nghiệp phụ thuộc**. Giữ lịch sử điểm 6,0, điểm 4,0, quyết định phúc khảo và căn cứ công nhận ban đầu. Rà soát công nhận, tiên quyết của đăng ký và căn cứ xét tốt nghiệp vì nguồn không còn đạt. Chưa được tự xóa quyết định công nhận, ghi đè điểm đích hoặc hủy hàng loạt đăng ký/xét tốt nghiệp khi chưa có quyết định đúng thẩm quyền; đánh dấu cần rà soát và áp dụng hạn chế tạm thời chỉ trong phạm vi chính sách cho phép.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa tài khoản đăng nhập không đồng nghĩa chấm dứt hồ sơ đào tạo?
2. Một người tốt nghiệp chương trình thứ nhất nhưng vẫn học chương trình thứ hai: trạng thái tốt nghiệp nên đặt ở đâu và vì sao?
3. Vì sao hai giá trị `000042` từ hai trường không đủ làm căn cứ nối người học?
4. Công nhận tín chỉ cho hồ sơ đích khác gì với tạo một lần đăng ký và lần thi mới?
5. Tác vụ kiểm tra lịch xuyên hồ sơ có cần cho cán bộ xem toàn bộ điểm và khoản thu của hồ sơ còn lại không?
6. Khi cơ sở ban hành chương trình hoặc chính sách mới, vì sao không được thay phiên bản hiện tại rồi áp lại cho mọi quyết định lịch sử?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tài khoản phục vụ xác thực và truy cập, còn hồ sơ đào tạo thể hiện việc theo học theo quyết định tiếp nhận. Khóa tài khoản để xử lý mất thiết bị không phải quyết định thôi học, nên không tự đổi trạng thái hồ sơ.
2. Đặt trạng thái trên từng hồ sơ hoặc quyết định đào tạo tương ứng. Hồ sơ kia vẫn có chương trình, nghĩa vụ và điều kiện riêng; trạng thái duy nhất trên người học sẽ đóng nhầm quyền đăng ký.
3. Mã chỉ duy nhất trong phạm vi do nơi cấp quản lý. Cần hệ thống/cơ sở nguồn và bằng chứng xác minh chủ thể, vì hai trường có thể độc lập cấp cùng một chuỗi cho hai người khác nhau.
4. Công nhận là quyết định dùng minh chứng để đáp ứng yêu cầu của chương trình đích. Nó không có nghĩa người học lại tham gia một lớp hoặc dự thi thêm lần nữa, nên tạo bản sao lần học sẽ làm sai lịch sử và có thể phát sinh nghĩa vụ thu nhầm.
5. Không. Tác vụ có thể chỉ trả kết quả xung đột và thông tin buổi học tối thiểu được phép. Nhu cầu kiểm tra một điều kiện không trao quyền đọc mọi dữ liệu học vụ/tài chính liên quan.
6. Quyết định quá khứ phải giải thích được theo căn cứ có hiệu lực lúc xét và quy tắc chuyển tiếp tương ứng. Chỉ lưu phiên bản mới sẽ làm mất khả năng giải thích tại sao cùng một điều kiện từng được chấp nhận; việc xét lại cần căn cứ và lịch sử điều chỉnh riêng.

</details>

## Checklist nghiệm thu

- [ ] Khóa người học có phạm vi định danh rõ ràng, không được tái cấp cho người khác; mã cũ vẫn đối chiếu được khi thay mã.
- [ ] Mỗi hồ sơ gắn đúng người, cơ sở, khóa, chương trình áp dụng và căn cứ tiếp nhận; hai trạng thái đào tạo không ghi đè nhau.
- [ ] Học phần, lớp học phần, kỳ học, lần đăng ký và lần thi có liên kết riêng, không rút gọn thành người học cộng mã học phần cộng điểm.
- [ ] Mã từ nguồn ngoài có hệ thống/cơ sở nguồn và căn cứ xác minh; trường hợp nhiều ứng viên không tự nối bản ghi đầu tiên.
- [ ] Tiên quyết được xét theo hồ sơ đích và chương trình theo khóa; dùng chéo kết quả chỉ khi có công nhận hợp lệ.
- [ ] Kiểm tra lịch xét các buổi/tuần có hiệu lực xuyên hồ sơ theo phạm vi được phép; báo rõ phần dữ liệu chưa kiểm tra được.
- [ ] Kiểm thử suất cuối giữ đồng thời sức chứa và giới hạn cùng người/cùng lớp; gửi lại yêu cầu không tạo suất hoặc nghĩa vụ thu trùng.
- [ ] Nếu có danh sách chờ, ghi rõ chính sách phiên bản, giới hạn cùng người, hồ sơ đích, thứ tự và cách xử lý mã trùng khi gộp.
- [ ] Học lại và thi lại thêm đúng đối tượng mới; phúc khảo truy được quyết định công nhận và các quyết định đích cần rà soát.
- [ ] Gộp/tách có thẩm quyền, căn cứ, lịch sử liên kết và đối soát quyền; không xóa các hồ sơ đào tạo hợp lệ để chữa trùng người.
- [ ] Khoản thu và xét tốt nghiệp truy được hồ sơ, căn cứ áp dụng và phiên bản chính sách; không tự bù phí hay cộng tín chỉ xuyên hồ sơ.
- [ ] Thử truy cập bằng mã biết được không mở được hồ sơ người khác; kiểm tra xuyên hồ sơ không tiết lộ dữ liệu vượt quyền.

## Kết luận

Thiết kế đúng không chỉ là “thêm một mã dùng chung”. Cần giữ đồng thời ba tầng:

1. **Một người học được nhận diện đúng trong phạm vi đã công bố.**
2. **Mỗi hồ sơ đào tạo giữ chương trình áp dụng, trạng thái, quyền và nghĩa vụ riêng.**
3. **Mỗi quyết định học vụ truy được lần đăng ký, lần thi, minh chứng và phiên bản chính sách liên quan.**

Mã chung giúp nhìn thấy mối liên hệ giữa các lần học. Ranh giới hồ sơ và căn cứ chính sách giúp bảo đảm mối liên hệ đó không biến thành trộn lẫn điểm, học phí, quyền truy cập hoặc điều kiện tốt nghiệp.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu thuật ngữ và mô hình trao đổi dữ liệu, **không thay thế** chính sách định danh, công nhận hoặc học vụ theo phiên bản của cơ sở. Các mã `MA-*` trong bài chỉ là chính sách giả định. Dẫn trang gốc chính thức để tra đúng tài liệu và phiên bản cần dùng.

1. **1EdTech, OneRoster Specification: Users và Enrollments** — [1EdTech](https://www.1edtech.org/). Tra cách chuẩn tách người dùng, lớp và liên kết tham gia; không đồng nhất một enrollment trong chuẩn với toàn bộ hồ sơ đào tạo theo chương trình của nhà trường.
2. **Common Education Data Standards (CEDS), Data Elements và Data Model** — [CEDS, U.S. Department of Education](https://ceds.ed.gov/). Tra định nghĩa, định danh cá nhân và bối cảnh tham gia giáo dục để đối chiếu dữ liệu chung với dữ liệu thuộc từng quan hệ đào tạo.
3. **PESC, College Transcript Standard** — [PESC](https://pesc.org/). Tra cấu trúc trao đổi hồ sơ kết quả học tập, bối cảnh cơ sở và thành tích học thuật để giữ nguồn minh chứng khi liên kết nhiều hồ sơ; trao đổi được kết quả không đồng nghĩa tự động được công nhận.

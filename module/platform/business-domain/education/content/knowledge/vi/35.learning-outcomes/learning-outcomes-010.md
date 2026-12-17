# Nghiệm thu chứng chỉ hết hạn giữa ngày nộp và ngày xét

> **Trọng tâm bài học:** nghiệm thu việc chấp nhận chứng chỉ hết hạn giữa ngày nộp và ngày xét bằng mốc tham chiếu của đúng cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách. **Nguyên tắc cốt lõi:** tách tiếp nhận, xác minh, đánh giá và phê duyệt; nộp khi còn hạn không tự bảo đảm được công nhận và ngày chạy đánh giá không được thay mốc chính sách đã chọn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chỉ ra những mốc thời gian và phiên bản chính sách quyết định kết quả.
2. Mô hình hóa riêng chứng chỉ, lần nộp, lần xác minh và quyết định công nhận.
3. Viết bảng quyết định, điều kiện nghiệm thu và dữ liệu kiểm thử cho trường hợp hết hạn giữa hai mốc.
4. Xử lý xét lại, bổ sung chứng chỉ mới và khiếu nại mà vẫn giải thích được quyết định cũ.

## 1. Tình huống cần giải quyết

Một sinh viên nộp chứng chỉ ngoại ngữ khi chứng chỉ còn hiệu lực. Đến ngày nhà trường xét chuẩn đầu ra, chứng chỉ đã hết hạn. Hồ sơ có được công nhận không?

Không thể kết luận chỉ bằng câu “đã nộp trước khi hết hạn”. Kết quả phụ thuộc vào **mốc thời gian mà quy định của cơ sở đào tạo yêu cầu chứng chỉ phải còn hiệu lực**, phiên bản quy định áp dụng cho sinh viên và tính xác thực của chứng chỉ.

Trong bài này, “nghiệm thu” là kiểm tra khả năng chấp nhận một hồ sơ chứng chỉ theo tiêu chí đã thống nhất, đồng thời thiết kế các ca nghiệm thu hệ thống. Cần tách ba kết quả:

- **Tiếp nhận hồ sơ:** hệ thống ghi nhận sinh viên đã nộp tài liệu.
- **Công nhận đạt chuẩn đầu ra:** đơn vị có thẩm quyền ra quyết định cho một yêu cầu cụ thể.
- **Đủ điều kiện tốt nghiệp:** kết quả tổng hợp nhiều yêu cầu, còn có học phần, tín chỉ, học phí và những điều kiện khác theo quy định áp dụng.

Biên nhận nộp hồ sơ không phải quyết định công nhận. Công nhận một chuẩn đầu ra cũng không tự động cho phép tốt nghiệp.

## 2. Sản phẩm mẫu: nghiệm thu hồ sơ HS-901 đầu-cuối

### Phạm vi và dữ kiện đầu vào

Toàn bộ mã, ngày và quy định dưới đây là **dữ liệu giả lập phục vụ học tập**, không mô tả quy định chung của các trường hay của một tổ chức cấp chứng chỉ.

Cơ sở đào tạo **GD-01** có chương trình **CNTT-K24, phiên bản 1**, áp dụng cho khóa tuyển sinh 2024. Chương trình yêu cầu chuẩn đầu ra ngoại ngữ **NN-01**.

| Thành phần | Dữ kiện giả lập |
|---|---|
| Chính sách áp dụng | GD-01/CDR-NN/2030-v2 |
| Đối tượng | Sinh viên CNTT-K24 phiên bản 1 thuộc phạm vi chính sách |
| Loại chứng chỉ | Chỉ chấp nhận các loại trong danh mục của chính sách |
| Mức yêu cầu | Chứng chỉ CX, điểm từ 600 trở lên |
| Mốc kiểm tra hiệu lực | Ngày tham chiếu của đợt xét được phê duyệt |
| Múi giờ nghiệp vụ | Asia/Ho_Chi_Minh |
| Quy ước ngày hết hạn | Có hiệu lực hết ngày ghi trên chứng chỉ; so sánh theo ngày tại múi giờ nghiệp vụ |
| Hạn nộp của đợt DX-07 | 17:00 ngày 28/06/2030 |
| Ngày tham chiếu DX-07 | 05/07/2030 |
| Ngoại lệ hết hạn | Không có cơ chế tự động gia hạn hoặc miễn kiểm tra |

Hồ sơ chính:

- Sinh viên **SV-24017** thuộc chương trình trên.
- Chứng chỉ **CC-7781**, loại CX, điểm 650.
- Có hiệu lực từ 01/07/2028, hết hạn ngày 30/06/2030.
- Nộp hồ sơ **HS-901** lúc 10:00 ngày 28/06/2030.
- Xác minh nguồn cấp ngày 02/07/2030: đúng người, đúng điểm, chưa ghi nhận thu hồi.
- Đưa vào đợt xét DX-07 có ngày tham chiếu 05/07/2030.

**Kết luận theo đúng chính sách giả lập:** hồ sơ nộp đúng hạn và chứng chỉ xác thực, nhưng không đạt điều kiện còn hiệu lực tại ngày tham chiếu. Hệ thống ghi lý do riêng **hết hạn tại ngày tham chiếu**, không ghi “nộp trễ”, “chứng chỉ giả” hoặc “không đạt điểm”.

Nếu một cơ sở khác quy định hiệu lực được kiểm tra tại ngày nộp hợp lệ, kết quả có thể khác. Không được dùng quy định của cơ sở đó để xử lý hồ sơ GD-01.

### Đầu ra hoàn chỉnh của lần đánh giá

Sau khi nhận HS-901, xác minh CC-7781 và chốt căn cứ của DX-07, bộ kết quả mẫu cần lưu như sau. Đây là bản ghi nghiệp vụ giả lập, không phải quyết định công nhận đã ký.

| Nhóm dữ liệu | Kết quả của HS-901 |
|---|---|
| Phạm vi | GD-01; SV-24017; CNTT-K24 phiên bản 1; chuẩn NN-01; đợt DX-07 |
| Minh chứng được dùng | CC-7781; lần nộp HS-901 lúc 10:00 ngày 28/06/2030; bản dữ liệu đã dùng và tham chiếu tài liệu gốc có kiểm soát truy cập |
| Xác minh | Nguồn cấp xác nhận ngày 02/07/2030; đúng chủ sở hữu, loại CX, điểm 650; chưa ghi nhận thu hồi |
| Căn cứ thời gian | GD-01/CDR-NN/2030-v2; tham chiếu 05/07/2030; hiệu lực 01/07/2028–30/06/2030, bao gồm ngày cuối |
| Điều kiện tiếp nhận | Đạt: nộp trước 17:00 ngày 28/06/2030 |
| Điều kiện loại và điểm | Đạt: CX thuộc danh mục giả lập; 650 ≥ 600 |
| Điều kiện thời gian | Không đạt: 05/07/2030 sau 30/06/2030 |
| Kết quả đánh giá | Chưa đủ điều kiện đề nghị công nhận NN-01 trong DX-07; lý do: hết hạn tại ngày tham chiếu |
| Bước xử lý tiếp theo | Chuyển kết quả cho người có thẩm quyền kết luận theo quy trình; không tự sinh quyết định công nhận, điểm học phần hoặc kết quả tốt nghiệp |
| Đầu ra thông báo và lưu vết | Thông báo riêng rằng hồ sơ đúng hạn nhưng chứng chỉ hết hạn tại mốc xét; liên kết kết quả với người đánh giá, thời điểm chạy và căn cứ được dùng |

**Ba quyết định thiết kế cần kiểm chứng:**

1. **Lưu kết quả từng điều kiện thay vì một cờ “hồ sơ lỗi”:** sinh viên thấy đúng vấn đề cần xử lý; nộp đúng hạn và đủ điểm không bị mất khi điều kiện thời gian không đạt.
2. **Gắn lần đánh giá với bản dữ liệu và chính sách đã dùng:** khi đánh giá lại hoặc chuyển ngày họp, có thể tái dựng vì sao kết quả cũ được đưa ra. Không đọc ngầm giá trị mới nhất của mọi bản ghi để giải thích quyết định quá khứ.
3. **Tách đề nghị công nhận khỏi quyết định có thẩm quyền:** kiểm tra đủ điều kiện chỉ tạo đầu vào phê duyệt; công nhận NN-01 không lan sang công nhận tín chỉ hay hoàn thành học phần nếu chưa có quy tắc riêng.

**Nhánh ngoại lệ:** nếu ngày hết hạn chưa được xác minh hoặc nguồn cấp và bản nộp mâu thuẫn, thay kết quả thời gian bằng “chưa đủ dữ liệu”, chuyển chờ xác minh và chỉ rõ dữ liệu cần làm rõ. Không phát hành kết luận hết hạn hoặc gian lận từ thông tin chưa xác thực. Nếu bổ sung chứng chỉ mới sau hạn nộp, dùng nhánh AC-04 ở mục 8, không ghi đè CC-7781.

Các mục 6–11 triển khai bảng quyết định, luồng xử lý, tiêu chí nghiệm thu và thông báo tương ứng với sản phẩm mẫu này.

## 3. Xác định đúng quy định trước khi chốt kết quả

### 3.1. Đơn vị nào và phiên bản nào?

Một quy tắc nghiệp vụ có thể biểu diễn bằng tổ hợp:

> Cơ sở đào tạo + chương trình áp dụng cho khóa + đối tượng + yêu cầu chuẩn đầu ra + phiên bản chính sách + đợt xét.

Không chỉ lưu một tham số toàn hệ thống như `certificateValidAt = TODAY`. Khi có nhiều chương trình hoặc quy định chuyển tiếp, cách này làm một hồ sơ cũ đổi kết quả chỉ vì nhân viên mở màn hình vào ngày khác.

Cần làm rõ với đơn vị quản lý đào tạo:

- Quyết định/quy định nào làm căn cứ? Ai có quyền xác nhận cách hiểu?
- Áp dụng cho khóa nào, chương trình nào, hệ đào tạo nào?
- Tính hiệu lực tại ngày nộp ban đầu, ngày nộp đủ hồ sơ, hạn nộp, ngày tham chiếu hay ngày ký quyết định?
- Ngày tham chiếu có phải ngày họp thực tế không? Ai được thay đổi?
- Ngày hết hạn là ngày cuối cùng được chấp nhận hay thời điểm bắt đầu không còn hiệu lực?
- Có danh mục loại chứng chỉ, mức điểm và quy tắc quy đổi riêng không?
- Chứng chỉ bị thu hồi hoặc kết quả xác minh về muộn được xử lý thế nào?
- Có quy định chuyển tiếp, bảo lưu kết quả công nhận hoặc thẩm quyền ngoại lệ không?

Nếu văn bản chỉ nói “chứng chỉ còn giá trị” nhưng không xác định mốc, đó là **điểm chưa đủ căn cứ để tự động quyết định**. Hồ sơ cần trạng thái chờ làm rõ, người chịu trách nhiệm và thời hạn xử lý. BA không tự chọn mốc có lợi nhất cho sinh viên hoặc thuận tiện nhất cho lập trình.

### 3.2. Phân biệt thời gian hiệu lực của quy định và thời gian hiệu lực của chứng chỉ

- Chính sách có thời gian áp dụng và phạm vi đối tượng.
- Chứng chỉ có khoảng hiệu lực riêng.
- Đợt xét có ngày tham chiếu riêng.
- Quyết định công nhận có ngày ban hành và phạm vi công nhận riêng.

Một chính sách mới có hiệu lực trước ngày xét không mặc nhiên áp dụng cho mọi khóa cũ. Cần dùng điều khoản chuyển tiếp được cơ sở đào tạo phê duyệt để xác định phiên bản. Tương tự, chứng chỉ hết hạn sau ngày công nhận không tự động làm mất hiệu lực quyết định đã ban hành, trừ khi quy định áp dụng yêu cầu đánh giá lại hoặc có căn cứ thu hồi.

## 4. Các mốc thời gian không được gộp làm một

| Mốc | Ý nghĩa nghiệp vụ | Sai lầm thường gặp |
|---|---|---|
| Ngày cấp | Thời điểm đơn vị cấp phát hành chứng chỉ | Lấy ngày cấp cộng một số năm mặc định cho mọi loại |
| Ngày bắt đầu hiệu lực | Ngày chứng chỉ bắt đầu đáp ứng điều kiện thời gian | Mặc định luôn bằng ngày cấp |
| Ngày hết hạn | Ngày hoặc thời điểm cuối khoảng hiệu lực | Cắt mất cả ngày cuối vì quy đổi về 00:00 |
| Thời điểm tải bản nháp | Sinh viên lưu tệp, chưa chắc đã nộp | Xem bản nháp như biên nhận |
| Thời điểm nộp | Hệ thống nhận lần nộp chính thức | Dùng thời gian trên máy sinh viên |
| Thời điểm hồ sơ đầy đủ | Hoàn tất các thành phần bắt buộc | Tự động lấy lần nộp đầu dù thiếu giấy tờ |
| Thời điểm xác minh | Nhân viên/nguồn cấp kiểm tra thông tin | Dùng ngày xác minh làm mốc hiệu lực dù chính sách không nói vậy |
| Hạn nộp | Mốc xét hồ sơ có đúng hạn không | Đồng nhất với ngày chứng chỉ phải còn hạn |
| Ngày tham chiếu | Mốc chính sách chọn để đánh giá hiệu lực | Thay bằng ngày chạy tác vụ |
| Ngày ban hành quyết định | Thời điểm quyết định được ký | Đổi kết quả do ký muộn dù ngày tham chiếu giữ nguyên |

Chính sách giả lập GD-01 quy định so sánh theo ngày:

```text
validFromDate <= referenceDate <= expiryDate
```

Với CC-7781: `01/07/2028 <= 05/07/2030 <= 30/06/2030` là sai. Chứng chỉ hết hạn tại mốc cần kiểm tra.

Nếu ngày tham chiếu là 30/06/2030, chứng chỉ vẫn còn hiệu lực theo quy ước bao gồm ngày cuối. Đây là một ca biên phải nghiệm thu riêng.

Nếu nguồn cấp chỉ trả một ngày hết hạn, phải lưu dữ liệu gốc và quy ước diễn giải; không tự bịa giờ hết hạn. Nếu nguồn cấp trả thời điểm có múi giờ, cần quy tắc so sánh thời điểm được phê duyệt. Không âm thầm bỏ phần giờ để biến dữ liệu thời điểm thành dữ liệu ngày.

## 5. Mô hình hồ sơ đủ để giải thích và xét lại

### 5.1. Các đối tượng nghiệp vụ

| Đối tượng | Dữ liệu quan trọng |
|---|---|
| Chương trình áp dụng cho sinh viên | Cơ sở, mã chương trình, khóa, phiên bản, lịch sử chuyển chương trình nếu có |
| Yêu cầu chuẩn đầu ra | Mã chuẩn, mức yêu cầu, cách đáp ứng, phạm vi áp dụng |
| Chứng chỉ | Đơn vị cấp, số chứng chỉ, người sở hữu, loại, điểm, ngày hiệu lực, ngày hết hạn |
| Lần nộp hồ sơ | Người nộp, thời điểm nhận chính thức, tài liệu, phiên bản hồ sơ, đợt đề nghị |
| Lần xác minh | Nguồn, thời điểm kiểm tra, kết quả, chứng cứ, trạng thái thu hồi biết được |
| Đợt xét | Hạn nộp, ngày tham chiếu, trạng thái phê duyệt, phạm vi sinh viên |
| Lần đánh giá | Hồ sơ được xét, ảnh chụp dữ liệu đầu vào, chính sách, ngày tham chiếu, kết quả từng điều kiện |
| Quyết định công nhận | Người/thẩm quyền phê duyệt, thời điểm, phạm vi công nhận, liên kết lần đánh giá |
| Yêu cầu xem xét lại | Quyết định bị đề nghị xem lại, lý do, chứng cứ bổ sung, kết quả xử lý |

Một chứng chỉ có thể được dùng trong nhiều lần nộp hoặc nhiều đợt xét. Một lần nộp có thể được xác minh nhiều lần. Không nên ghi đè một cột “đạt/không đạt” duy nhất trên chứng chỉ để đại diện cho tất cả sinh viên, chương trình và đợt xét.

### 5.2. Không đánh đồng với kết quả học phần

Trong nghiệp vụ giáo dục:

- **Học phần** là đơn vị kiến thức trong chương trình.
- **Lớp học phần** là lần tổ chức giảng dạy học phần trong một kỳ học.
- **Kỳ học** là khoảng tổ chức học tập.
- **Lần đăng ký** ghi việc sinh viên đăng ký một lớp học phần.
- **Lần thi** là một lần dự đánh giá, có thể phát sinh trong quá trình học hoặc học lại.

Chứng chỉ ngoại ngữ bên ngoài là một loại minh chứng. Việc chấp nhận chứng chỉ cho chuẩn NN-01 không tự tạo lần đăng ký, lần thi hay điểm cho học phần ngoại ngữ. Nếu trường cho công nhận tín chỉ hoặc miễn học phần, cần một quy tắc và quyết định tương ứng, đối chiếu chương trình áp dụng cho khóa. Không được suy từ “đạt chuẩn đầu ra” thành “đã hoàn thành mọi học phần ngoại ngữ”.

Thi lại ở đơn vị cấp có thể tạo chứng chỉ mới với thời hạn mới. Đó không phải lý do để sửa ngày hết hạn của chứng chỉ cũ.

## 6. Bảng quyết định cho tình huống hết hạn

Các hàng sau áp dụng cho GD-01/CDR-NN/2030-v2. Khi nhiều điều kiện không đạt, hệ thống lưu đủ lý do; không dùng thứ tự hàng để che các lỗi còn lại.

| Điều kiện | Kết quả xử lý | Lý do/căn cứ phải giữ |
|---|---|---|
| Không xác định được chính sách hoặc chương trình áp dụng | Chờ làm rõ | Thiếu căn cứ, chưa kết luận đạt/không đạt |
| Chưa xác minh đủ dữ liệu | Chờ xác minh | Dữ liệu nào chưa được kiểm chứng |
| Nguồn cấp xác nhận sai người, sai nội dung hoặc thu hồi có hiệu lực tại mốc liên quan | Không đạt hoặc chuyển xử lý theo quy trình của trường | Kết quả xác minh và căn cứ xử lý |
| Nộp sau hạn, không có cơ chế nhận muộn được phê duyệt | Không tiếp nhận vào đợt hiện tại | Nộp trễ; không thay bằng lý do hết hạn |
| Loại chứng chỉ không được chấp nhận hoặc điểm dưới yêu cầu | Không đạt yêu cầu tương ứng | Danh mục và ngưỡng theo chính sách |
| Ngày tham chiếu trước ngày bắt đầu hiệu lực | Không đạt điều kiện thời gian | Chưa có hiệu lực tại mốc xét |
| Ngày tham chiếu sau ngày hết hạn | Không đạt điều kiện thời gian | Hết hạn tại mốc xét |
| Nộp đúng hạn, xác minh đạt, loại/điểm đạt, ngày tham chiếu nằm trong khoảng hiệu lực | Đủ điều kiện đề nghị công nhận NN-01 | Chưa thay thế bước phê duyệt có thẩm quyền |

“Chờ xác minh” không tương đương “không đạt”. “Đủ điều kiện đề nghị công nhận” cũng không tương đương quyết định đã ban hành.

### So sánh hai chính sách để tránh suy diễn

Giữ nguyên hồ sơ HS-901 nhưng xét hai nhánh giả lập độc lập:

| Nhánh | Quy định chọn mốc | Mốc dùng | Kết quả điều kiện thời gian |
|---|---|---|---|
| A: GD-01/CDR-NN/2030-v2 | Ngày tham chiếu đợt xét | 05/07/2030 | Không đạt |
| B: chính sách giả lập khác, chỉ dùng để so sánh | Ngày nộp hợp lệ | 28/06/2030 | Đạt |

Kết quả nhánh B chỉ đúng nếu chính sách đó thực sự áp dụng và các điều kiện khác đều đạt. Không cho người xử lý chọn A hoặc B tùy từng hồ sơ. Hai nhánh không phải hai lựa chọn cấp cho sinh viên GD-01.

## 7. Luồng xử lý từ nộp đến quyết định

1. **Xác định yêu cầu:** lấy NN-01 từ chương trình áp dụng cho SV-24017, không lấy cấu hình của khóa mới nhất.
2. **Tiếp nhận:** ghi lần nộp HS-901, giờ nhận phía hệ thống, tệp gốc và biên nhận.
3. **Kiểm tra đợt:** xác định hạn nộp, phạm vi đợt và hồ sơ có đủ thành phần theo quy định không.
4. **Xác minh:** kiểm tra chủ sở hữu, số chứng chỉ, đơn vị cấp, loại, điểm, hiệu lực và thông tin thu hồi.
5. **Chọn căn cứ:** gắn đúng chính sách với ngày tham chiếu đã được phê duyệt.
6. **Đánh giá:** lưu kết quả từng điều kiện, không chỉ kết quả tổng.
7. **Phê duyệt:** người có thẩm quyền xem xét kết quả và các trường hợp cần xử lý riêng.
8. **Thông báo:** nêu kết luận, lý do, mốc được dùng và hướng bổ sung/xem xét lại phù hợp chính sách.
9. **Lưu dấu vết:** giữ dữ liệu đủ để tái dựng lần xét, kể cả khi chứng chỉ hoặc chính sách được cập nhật sau đó.

Một sơ đồ luồng đánh giá khả dụng:

```mermaid
flowchart TD
    A["Bản nháp"] --> B["Đã nộp chính thức"]
    B --> C{"Đúng hạn và đủ thành phần?"}
    C -->|Không| D["Không tiếp nhận hoặc chờ bổ sung theo quy định"]
    C -->|Có| E["Xác minh chứng chỉ và chọn căn cứ"]
    E --> F{"Đủ dữ liệu và rõ chính sách?"}
    F -->|Không| G["Chờ xác minh hoặc làm rõ chính sách"]
    G -->|Có kết quả làm rõ| E
    F -->|Có| H["Đánh giá từng điều kiện tại ngày tham chiếu"]
    H --> I{"Đáp ứng tất cả điều kiện?"}
    I -->|Không| J["Ghi lý do chưa đủ điều kiện"]
    I -->|Có| K["Đủ điều kiện đề nghị công nhận"]
    J --> L["Xử lý và kết luận theo thẩm quyền"]
    K --> L
    L --> M["Thông báo và lưu dấu vết quyết định"]
```

Đây là gợi ý mô hình, không thay thế quy trình đã được trường phê duyệt. Bổ sung hồ sơ tạo phiên bản mới hoặc sự kiện bổ sung có liên kết; không đưa lịch sử lần nộp cũ trở về như chưa từng tồn tại.

## 8. Tiêu chí nghiệm thu cụ thể

### AC-01: Hết hạn giữa ngày nộp và ngày tham chiếu

**Cho trước:** HS-901 nộp đúng hạn, CC-7781 xác thực, đạt loại và điểm, chính sách GD-01/CDR-NN/2030-v2 áp dụng.

**Khi:** đánh giá cho DX-07 với ngày tham chiếu 05/07/2030.

**Thì:**

- Kết quả điều kiện thời gian là không đạt.
- Lý do hiển thị là “Chứng chỉ hết hạn tại ngày tham chiếu của đợt xét”.
- Hệ thống giữ ngày hết hạn 30/06/2030, ngày tham chiếu 05/07/2030, mã chính sách và mã chương trình.
- Không đổi trạng thái nộp hồ sơ thành “nộp trễ”.
- Không tự công nhận chuẩn NN-01.

### AC-02: Chạy đánh giá muộn không làm đổi mốc

**Cho trước:** một hồ sơ đã được đánh giá theo ngày tham chiếu cố định của đợt.

**Khi:** nhân viên chạy lại đánh giá vào một ngày khác mà dữ liệu, chính sách và ngày tham chiếu không đổi.

**Thì:** kết quả điều kiện thời gian không đổi chỉ vì ngày chạy đã thay đổi. Lần chạy có thời điểm riêng, nhưng không thay thế ngày tham chiếu.

### AC-03: Ngày cuối cùng còn hiệu lực

**Cho trước:** chứng chỉ hết hạn 30/06/2030 và chính sách bao gồm ngày hết hạn.

**Khi:** ngày tham chiếu là 30/06/2030.

**Thì:** điều kiện thời gian đạt. Nếu là 01/07/2030 thì không đạt. Những điều kiện khác vẫn được kiểm tra độc lập.

### AC-04: Bổ sung chứng chỉ mới

**Cho trước:** HS-901 không đạt do CC-7781 hết hạn.

**Khi:** sinh viên bổ sung CC-8820, có hiệu lực từ 03/07/2030 đến 02/07/2032.

**Thì:** hệ thống lưu CC-8820 là minh chứng mới, không sửa ngày hết hạn của CC-7781. Khả năng dùng CC-8820 cho DX-07 phụ thuộc quy định nhận bổ sung. Với giả định đợt không nhận bổ sung sau 28/06 và không có phê duyệt ngoại lệ, CC-8820 không được tự động đưa vào kết quả DX-07 dù còn hiệu lực ngày 05/07.

### AC-05: Thiếu dữ liệu hoặc căn cứ

**Cho trước:** không xác định được ngày hết hạn từ nguồn tin cậy hoặc có mâu thuẫn giữa bản nộp và nguồn cấp.

**Khi:** nhân viên yêu cầu đánh giá.

**Thì:** hồ sơ chuyển chờ làm rõ/xác minh, thể hiện dữ liệu đang thiếu và người xử lý. Hệ thống không tự coi ngày hết hạn trống là “vô thời hạn”, cũng không kết luận sinh viên đã nộp chứng chỉ giả khi chưa đủ căn cứ.

## 9. Ma trận ca kiểm thử nghiệp vụ

Trừ dữ kiện thay đổi nêu trong từng hàng, các điều kiện khác đều thỏa mãn; các ca là độc lập. “Đạt” trong bảng chỉ nói về điều kiện được kiểm thử, không phải tự động công nhận tốt nghiệp.

| Mã | Dữ kiện thay đổi | Kỳ vọng |
|---|---|---|
| T01 | Hồ sơ gốc, ngày tham chiếu 05/07, hết hạn 30/06 | Không đạt điều kiện thời gian |
| T02 | Ngày tham chiếu 30/06, hết hạn 30/06 | Đạt điều kiện thời gian |
| T03 | Ngày tham chiếu 01/07, hết hạn 30/06 | Không đạt điều kiện thời gian |
| T04 | Chứng chỉ có hiệu lực từ 06/07, tham chiếu 05/07 | Chưa có hiệu lực tại mốc xét |
| T05 | Chứng chỉ còn hạn 05/07 nhưng điểm 599 | Không đạt ngưỡng điểm 600 |
| T06 | Điểm đúng 600, đúng loại và còn hạn | Đạt ngưỡng điểm |
| T07 | Nộp lúc 17:01 ngày 28/06, không cho nhận muộn | Không tiếp nhận vào DX-07; giữ lý do nộp trễ |
| T08 | Nộp bản nháp trước 17:00, nộp chính thức sau 17:00 | Không lấy thời gian lưu nháp để tính đúng hạn |
| T09 | Ngày hết hạn chưa rõ, đang chờ nguồn cấp xác nhận | Chờ xác minh, không tự cho đạt |
| T10 | Xác minh sai chủ sở hữu dù chứng chỉ còn hạn | Không đạt điều kiện chủ sở hữu; không dùng lý do hết hạn |
| T11 | Dữ liệu được xác minh ngày 08/07, ngày tham chiếu vẫn 05/07 | Dùng 05/07 cho hiệu lực; việc chấp nhận xác minh muộn theo quy trình đợt |
| T12 | Chạy lại ngày 20/07, giữ nguyên toàn bộ đầu vào và mốc xét | Không đổi kết quả chỉ do ngày chạy |
| T13 | Bổ sung chứng chỉ mới sau hạn, không cho bổ sung | Không tự đưa chứng chỉ mới vào DX-07 |
| T14 | Hồ sơ thuộc khóa khác có chính sách chọn ngày nộp hợp lệ | Dùng đúng chính sách khóa đó, không dùng v2 của K24 |
| T15 | Hai lần gửi yêu cầu xử lý cùng một phiên bản hồ sơ | Không sinh hai quyết định công nhận cho cùng phạm vi |
| T16 | Sửa lỗi nhập ngày hết hạn từ 30/06 thành 30/07, có chứng cứ nguồn cấp | Tạo sửa đổi có dấu vết và lần đánh giá mới; giữ kết quả cũ |
| T17 | Có thông tin thu hồi về sau, cho biết hiệu lực thu hồi liên quan mốc xét | Mở quy trình xem xét theo chính sách; không chỉ kiểm tra còn hạn |
| T18 | Không tìm thấy chính sách phù hợp chương trình của sinh viên | Chờ làm rõ chính sách, không dùng cấu hình mặc định của khóa mới |

Cần thêm ca đúng hạn tại 17:00 nếu văn bản chưa nói rõ biên hạn nộp có được bao gồm. Không nên tự chốt cách hiểu chỉ để hoàn thành ca kiểm thử.

## 10. Đổi lịch, sửa dữ liệu và xem xét lại

### 10.1. Đổi ngày họp không nhất thiết đổi ngày tham chiếu

Giả sử cuộc họp DX-07 chuyển từ 05/07 sang 10/07:

- Nếu văn bản phê duyệt chỉ đổi lịch họp, giữ ngày tham chiếu 05/07, việc kiểm tra hiệu lực vẫn dùng 05/07.
- Nếu người có thẩm quyền phê duyệt đổi ngày tham chiếu sang 10/07 theo quy trình, phải ghi phiên bản đợt xét, lý do và phạm vi hồ sơ bị ảnh hưởng rồi đánh giá lại.
- Không tự cập nhật hàng loạt ngày tham chiếu bằng ngày hiện tại hoặc ngày ký quyết định.

Một chứng chỉ hết hạn ngày 07/07 giúp phát hiện lỗi này: đạt tại 05/07 nhưng không đạt tại 10/07. Chính vì có thể ảnh hưởng quyền lợi, thay đổi mốc cần được giải thích và thông báo theo quy trình của cơ sở đào tạo.

### 10.2. Sửa sai dữ liệu khác với thay đổi chính sách

Nếu nguồn cấp chứng minh ngày hết hạn thực tế là 30/07 nhưng nhân viên đã nhập nhầm thành 30/06, cần sửa bằng chứng cứ, lưu trước/sau, người sửa và lý do. Một lần đánh giá mới có thể thay đổi kết luận; đây là tình huống sửa dữ liệu của ca T16.

Nếu ngày hết hạn thực sự là 30/06 nhưng sinh viên đề nghị trường lấy ngày nộp thay ngày xét, đó là yêu cầu xem xét cách áp dụng quy định hoặc ngoại lệ, không phải sửa lỗi dữ liệu.

Nếu trường ban hành chính sách mới, phải xác định phạm vi và điều khoản chuyển tiếp. Không dùng chức năng sửa dữ liệu để che việc thay đổi căn cứ xét.

### 10.3. Khiếu nại, phúc khảo và công nhận tín chỉ là các luồng khác nhau

- Xem xét lại quyết định công nhận chứng chỉ xử lý tranh chấp về minh chứng, mốc thời gian hoặc cách áp dụng quy định.
- Phúc khảo một lần thi xử lý kết quả đánh giá học tập theo quy trình thi.
- Công nhận tín chỉ xử lý việc dùng kết quả học tập/minh chứng để thay thế một phần chương trình nếu quy định cho phép.

Nếu phúc khảo tại đơn vị cấp làm thay đổi điểm hoặc phát hành chứng chỉ điều chỉnh, hồ sơ cần bản điều chỉnh và kết quả xác minh. Không suy ra rằng ngày hết hạn được gia hạn, ngày nộp được lùi lại hoặc tín chỉ đã được công nhận.

## 11. Dấu vết quyết định và thông báo cho sinh viên

Một lần đánh giá phải trả lời được:

- Ai được xét, cho chuẩn nào, thuộc chương trình và khóa nào?
- Dùng chứng chỉ và phiên bản hồ sơ nào?
- Chính sách nào áp dụng, vì sao áp dụng?
- Mốc tham chiếu là gì, do đâu xác định?
- Những điều kiện nào đạt, không đạt hoặc chưa đủ dữ liệu?
- Ai xác minh, ai phê duyệt, vào thời điểm nào?
- Nếu kết quả thay đổi, thay đổi do dữ liệu, mốc đợt, chính sách hay quyết định xem xét lại?

Nên giữ bản dữ liệu đã dùng cùng tham chiếu đến chứng cứ, thay vì chỉ giữ liên kết tới một bản ghi đang được cập nhật. Phân quyền xem tài liệu cá nhân; nhật ký không cần sao chép toàn bộ giấy tờ nhạy cảm nếu mã hồ sơ và tham chiếu kiểm soát truy cập đã đủ.

Ví dụ thông báo phù hợp cho HS-901:

> Hồ sơ HS-901 đã được tiếp nhận đúng hạn. Chứng chỉ CC-7781 có ngày hết hạn 30/06/2030. Theo GD-01/CDR-NN/2030-v2 áp dụng cho chương trình CNTT-K24 phiên bản 1, chứng chỉ phải còn hiệu lực tại ngày tham chiếu 05/07/2030 của đợt DX-07. Hồ sơ chưa đáp ứng điều kiện thời gian để đề nghị công nhận chuẩn NN-01 trong đợt này. Bạn có thể bổ sung minh chứng cho đợt phù hợp hoặc gửi yêu cầu xem xét lại theo quy trình được công bố của GD-01.

Thông báo không hứa chắc một đợt bổ sung, quyền ngoại lệ hay thời hạn xử lý nếu chưa có quy định tương ứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Nộp ngày 28/06 còn hạn nên HS-901 phải đạt” | Đồng nhất mốc nộp với mốc chính sách; công nhận sai NN-01 khi chứng chỉ đã hết hạn tại 05/07 | Sai: kiểm tra ngày nộp. Đúng: dùng 05/07 theo GD-01/CDR-NN/2030-v2, vẫn giữ kết quả nộp đúng hạn |
| Mỗi lần mở màn hình dùng ngày hiện tại để xét | Không lưu ngày tham chiếu đợt; cùng đầu vào nhưng kết quả đổi theo ngày chạy | Khóa căn cứ và ngày tham chiếu trong bản lần đánh giá; chạy lại khác ngày phải cho cùng kết quả nếu đầu vào không đổi |
| Chứng chỉ hết hạn 30/06 bị coi hết hạn từ đầu ngày 30/06 | Tự thêm giờ 00:00 vào dữ liệu ngày; tước ngày hiệu lực cuối của sinh viên | Với quy ước giả lập, so sánh ngày bao gồm hai đầu; nghiệm thu riêng 30/06 đạt và 01/07 không đạt |
| Ngày hết hạn trống được hiểu là vô thời hạn hoặc chứng chỉ giả | Trộn thiếu dữ liệu với một kết luận xác định; hồ sơ được duyệt sai hoặc bị quy kết thiếu căn cứ | Chuyển chờ xác minh, ghi trường thiếu và nguồn cần đối chiếu; chỉ kết luận khi có đủ chứng cứ |
| Ghi đè ngày hết hạn cũ bằng ngày của chứng chỉ mới | Gộp minh chứng và lần nộp; mất khả năng giải thích kết quả DX-07 | Tạo minh chứng mới liên kết lần bổ sung; kiểm tra quyền bổ sung của đợt, không sửa CC-7781 |
| Áp quy định khóa mới nhất cho toàn bộ sinh viên | Bỏ qua phạm vi chương trình và điều khoản chuyển tiếp; hai khóa bị xét sai cùng một mốc | Chọn căn cứ bằng cơ sở, chương trình áp dụng cho khóa và phiên bản chính sách; không rõ thì chờ làm rõ |
| Đạt NN-01 tự sinh điểm học phần ngoại ngữ hoặc trạng thái tốt nghiệp | Nhầm chuẩn đầu ra với học phần, lần đăng ký và lần thi; gây sai bảng điểm và công nhận tín chỉ | Chỉ cập nhật phạm vi công nhận NN-01 sau phê duyệt; công nhận tín chỉ và tổng hợp tốt nghiệp đi theo quy tắc, quyết định riêng |

## Bài thực hành

Các bài độc lập, tăng dần từ so sánh ngày đến thiết kế đánh giá lại. Dùng cơ sở GD-01, chương trình CNTT-K24 phiên bản 1 và GD-01/CDR-NN/2030-v2; ngày hết hạn được bao gồm. Trừ dữ kiện khác được nêu, mỗi hồ sơ đã nộp đầy đủ đúng hạn, chứng chỉ có hiệu lực từ 01/07/2028, đúng loại CX, đúng người, đủ điểm và đã xác minh; ngày tham chiếu DX-07 là 05/07/2030.

### Bài 1 — Đúng ngày cuối hiệu lực

Hồ sơ A có chứng chỉ hết hạn 05/07/2030. Ghi kết quả điều kiện thời gian, khả năng đề nghị công nhận ở DX-07 và ít nhất bốn dữ liệu cần lưu để chứng minh kết quả. Phân biệt kết quả này với quyết định công nhận đã ký.

### Bài 2 — Hết hạn trước mốc một ngày

Hồ sơ B có chứng chỉ hết hạn 04/07/2030. Viết một hàng bảng quyết định gồm kết quả thời gian, khả năng dùng cho DX-07, lý do thông báo và dữ liệu chứng minh. Không thay kết quả nộp đúng hạn bằng “nộp trễ”.

### Bài 3 — Đổi lịch họp nhưng giữ ngày tham chiếu

Hồ sơ C có chứng chỉ hết hạn 07/07/2030. Cuộc họp chuyển sang 10/07 nhưng văn bản đổi lịch giữ ngày tham chiếu 05/07. Nêu kết quả và dữ liệu phải lưu; viết một tiêu chí nghiệm thu chứng minh chạy lại ngày 10/07 không dùng ngày chạy thay ngày tham chiếu.

### Bài 4 — Đổi hợp lệ mốc xét và tái dựng kết quả cũ

Hồ sơ D có chứng chỉ hết hạn 07/07/2030. Lần đánh giá đầu dùng mốc 05/07; sau đó người có thẩm quyền phê duyệt đổi ngày tham chiếu sang 10/07, áp dụng cho hồ sơ D. Thiết kế bảng trước/sau gồm kết quả, khả năng đề nghị công nhận, căn cứ thay đổi và dữ liệu lưu vết. Viết một tiêu chí nghiệm thu không ghi đè kết quả cũ.

### Bài 5 — Bổ sung minh chứng mới ngoài hạn

Hồ sơ E có chứng chỉ cũ hết hạn 30/06/2030. Ngày 04/07, sinh viên nộp chứng chỉ mới có hiệu lực từ 03/07/2030 đến 02/07/2032, đã xác minh và đủ loại/điểm. DX-07 không cho bổ sung sau hạn 17:00 ngày 28/06, không có ngoại lệ. Lập bảng tách kết quả thời gian của từng chứng chỉ, khả năng dùng trong đợt và kết quả hồ sơ; nêu dữ liệu cần lưu và hướng thông báo không hứa chắc được nhận đợt sau.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** A đạt điều kiện thời gian vì `01/07/2028 ≤ 05/07/2030 ≤ 05/07/2030`; với các điều kiện khác đã đạt, có thể đề nghị công nhận NN-01, chưa phải quyết định đã ký. Lưu ít nhất mã chứng chỉ, ngày bắt đầu/hết hạn, ngày tham chiếu, GD-01/CDR-NN/2030-v2, phạm vi chương trình và kết quả; ngày cuối được bao gồm nên không được loại A từ 00:00.
2. **Bài 2:** B không đạt thời gian, không đủ điều kiện đề nghị công nhận trong DX-07 bằng minh chứng này. Hàng quyết định ghi “hết hạn tại ngày tham chiếu”, giữ nguyên trạng thái nộp đúng hạn; lưu ngày hết hạn 04/07, ngày tham chiếu 05/07, căn cứ và phiên bản hồ sơ. Nộp đúng hạn chỉ thỏa điều kiện tiếp nhận, không kéo dài hiệu lực chứng chỉ.
3. **Bài 3:** C đạt thời gian tại 05/07 nên vẫn có thể đề nghị công nhận nếu các điều kiện khác đạt; ngày họp 10/07 không phải mốc mới. Lưu văn bản đổi lịch, mốc 05/07, hạn 07/07 và thời điểm từng lần chạy. **Cho trước** kết quả tại mốc 05/07, **khi** chạy lại ngày 10/07 với cùng dữ liệu và chính sách, **thì** điều kiện thời gian vẫn đạt, mốc vẫn 05/07; thời điểm chạy được lưu riêng. Đây là ca phát hiện dùng nhầm ngày hiện tại, vì ngày 10/07 đã sau hạn chứng chỉ.
4. **Bài 4:** Bảng trước/sau gồm: trước, mốc 05/07 ≤ hạn 07/07, đạt thời gian và có thể đề nghị; sau, mốc 10/07 > hạn 07/07, không đạt và chưa đủ điều kiện đề nghị. Lưu phiên bản đợt trước/sau, văn bản phê duyệt đổi mốc, phạm vi áp dụng D, người xử lý, lý do và hai lần đánh giá liên kết. **Cho trước** lần đánh giá cũ đã lưu, **khi** đánh giá lại theo mốc được đổi hợp lệ, **thì** tạo lần mới không đạt và giữ lần cũ đạt cùng căn cứ cũ. Kết quả thay đổi do mốc được phê duyệt đổi, không phải tự đổi theo ngày chạy; việc đã có quyết định công nhận cần quy trình xem xét riêng, không tự thu hồi.
5. **Bài 5:** Chứng chỉ cũ không đạt thời gian tại 05/07; chứng chỉ mới đạt thời gian vì 03/07/2030 ≤ 05/07/2030 ≤ 02/07/2032 nhưng không được dùng cho DX-07 do bổ sung ngoài hạn. Vì vậy E chưa đủ điều kiện đề nghị công nhận trong đợt này. Lưu riêng hai chứng chỉ, lần nộp cũ, thời điểm bổ sung 04/07, căn cứ không nhận bổ sung và kết quả từng điều kiện; không ghi đè chứng chỉ cũ. Thông báo việc tiếp nhận tài liệu bổ sung không đồng nghĩa chấp nhận vào DX-07; hướng dẫn tìm đợt phù hợp hoặc yêu cầu xem xét theo quy trình được công bố, không hứa có ngoại lệ hay chắc chắn đợt sau sẽ nhận.

</details>

## Câu hỏi tự kiểm tra

1. Biên nhận hồ sơ, kết quả đánh giá và quyết định công nhận khác nhau ở điểm nào?
2. Vì sao chỉ lưu một cờ “chứng chỉ hợp lệ” trên CC-7781 không đủ cho nhiều chương trình và đợt xét?
3. Điều gì cần làm nếu văn bản chỉ nói “còn giá trị” nhưng không xác định mốc kiểm tra?
4. Khi có kết quả phúc khảo từ đơn vị cấp làm thay đổi điểm, những điều kiện nào không được tự coi là đã thay đổi theo?
5. Vì sao chứng chỉ hết hạn sau ngày công nhận không tự động làm mất hiệu lực quyết định đã ban hành?
6. Công nhận NN-01 có thể thay thế lần thi hay lần đăng ký học phần ngoại ngữ không? Căn cứ nào còn cần nếu muốn công nhận tín chỉ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Biên nhận chứng minh lần nộp; đánh giá ghi các điều kiện đạt, không đạt hoặc chưa rõ; quyết định là kết luận theo thẩm quyền và có phạm vi riêng. Tách ba lớp tránh việc một lần tải tệp tạo ngay quyền được công nhận.
2. Tính hợp lệ phụ thuộc mốc tham chiếu, ngưỡng điểm, danh mục, chương trình và chính sách áp dụng, không chỉ riêng chứng chỉ. Cần lưu kết quả theo lần đánh giá để hồ sơ ở đợt khác không ghi đè lẫn nhau.
3. Chuyển chờ làm rõ chính sách, nêu câu hỏi về mốc và gửi tới người có thẩm quyền theo quy trình của trường. Không tự chọn ngày nộp hay ngày xét, vì lựa chọn đó quyết định quyền lợi sinh viên.
4. Không tự gia hạn ngày hết hạn, lùi thời điểm nộp, chấp nhận bổ sung muộn hay công nhận tín chỉ. Xác minh minh chứng điều chỉnh và đánh giá lại từng điều kiện theo chính sách, vì điểm thay đổi không làm mọi điều kiện khác cùng đạt.
5. Hiệu lực của chứng chỉ tại mốc được xét và hiệu lực của quyết định công nhận là hai đối tượng khác nhau. Chỉ mở đánh giá lại hoặc thu hồi theo căn cứ và thẩm quyền mà quy định áp dụng cho phép, không tự hủy quyết định bằng tác vụ kiểm tra hạn hằng ngày.
6. Không. Học phần, lớp học phần, kỳ học, lần đăng ký và lần thi phản ánh tổ chức học tập, còn NN-01 là yêu cầu chuẩn đầu ra. Muốn dùng minh chứng để công nhận tín chỉ cần quy tắc tương đương, phạm vi chương trình áp dụng cho khóa và quyết định tương ứng, không sinh điểm hay lịch sử dự thi giả.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Có cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách cụ thể.
- [ ] Mốc kiểm tra hiệu lực đã được phê duyệt, không lấy ngầm ngày hiện tại.
- [ ] Tách thời gian nộp, thời gian hồ sơ đầy đủ, xác minh, tham chiếu và ký quyết định.
- [ ] Có quy ước ngày hết hạn, múi giờ và ca biên ngày cuối.
- [ ] Hết hạn, nộp trễ, thiếu xác minh, sai người và thiếu điểm có lý do riêng.
- [ ] Chứng chỉ bổ sung không ghi đè chứng chỉ cũ hoặc lịch sử lần nộp.
- [ ] Thay ngày tham chiếu, sửa dữ liệu và đổi chính sách tạo được dấu vết đánh giá lại.
- [ ] Tiếp nhận hồ sơ, đề nghị công nhận, quyết định công nhận và đủ điều kiện tốt nghiệp là các kết quả riêng.
- [ ] Không tự tạo điểm, lần thi hoặc công nhận tín chỉ từ một quyết định đạt chuẩn.
- [ ] Người xử lý và sinh viên đọc được căn cứ kết luận cùng hướng xử lý tiếp theo phù hợp quy định.

Điểm quyết định của tình huống là **chứng chỉ phải hợp lệ tại mốc nào theo đúng chính sách áp dụng**, chứ không chỉ là chứng chỉ còn hạn vào lúc tệp được tải lên.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu khung quản lý và cách công bố thông tin chứng chỉ, không phải căn cứ xác nhận GD-01/CDR-NN/2030-v2 hay chứng chỉ CX giả lập. Khi áp dụng thực tế, đối chiếu văn bản còn áp dụng cho đúng cơ sở, khóa và chương trình; không suy một quy tắc hết hạn chung từ các nguồn này.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học**, mục công nhận tốt nghiệp và cấp bằng: tra cứu khung điều kiện tốt nghiệp và trách nhiệm quy định cụ thể của cơ sở đào tạo; đối chiếu văn bản sửa đổi và quy định của trường khi dùng. Tra theo số văn bản tại [Cổng thông tin Bộ GDĐT](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo — Thông tư 17/2021/TT-BGDĐT, quy định về chuẩn chương trình đào tạo**, phần chuẩn đầu ra: tra cứu cách gắn yêu cầu đầu ra với chương trình, làm nền cho việc phân biệt đạt chuẩn với hoàn thành học phần. Tra theo số văn bản tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
3. **IELTS — thông tin chính thức về kết quả và thời hạn sử dụng kết quả**: đối chiếu thông tin từ đơn vị cấp với yêu cầu của tổ chức tiếp nhận; không lấy thông tin IELTS làm quy tắc tự động cho mọi loại chứng chỉ. Tra mục kết quả thi tại [IELTS chính thức](https://ielts.org/).


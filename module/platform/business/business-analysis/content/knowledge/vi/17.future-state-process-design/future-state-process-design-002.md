# Thiết kế quy trình To-Be gắn với kết quả kinh doanh

Một quy trình To-Be không chỉ là sơ đồ hiện tại được vẽ gọn hơn hoặc thêm một số bước tự động. Nó cần giải thích việc thay đổi sẽ giúp người sử dụng và hoạt động kinh doanh đạt kết quả gì, bằng cơ chế nào, trong điều kiện nào và được kiểm chứng ra sao.

Với Business Analyst (BA), nhiệm vụ là nối vấn đề đã quan sát với thiết kế tương lai, yêu cầu triển khai và cách đo giá trị sau thay đổi. Bài học sử dụng quy trình duyệt phiếu đề nghị chi để thực hành. Các số liệu nền, chỉ tiêu thử nghiệm và cách tổ chức giải pháp được nêu trong bài là dữ liệu giả lập có nhãn, không phải kết quả thực tế hoặc chính sách của một doanh nghiệp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt kết quả kinh doanh, đầu ra dự án, năng lực hỗ trợ và thay đổi quy trình.
- Chuyển một mục tiêu chung thành kết quả quan sát được với phạm vi và chỉ số rõ ràng.
- Thiết kế To-Be dựa trên giả thuyết cải tiến và giữ các quy tắc nghiệp vụ bắt buộc.
- Liên kết kết quả với hoạt động, trách nhiệm, dữ liệu, yêu cầu và tiêu chí nghiệm thu.
- Xây dựng kế hoạch thử nghiệm và đo lợi ích có xét phiếu còn tồn.
- Nhận diện phần thiết kế đã có căn cứ và giả định còn cần xác nhận.

## 2. Bắt đầu từ kết quả cần đạt

### 2.1. Phân biệt bốn lớp của một đề xuất

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Kết quả kinh doanh | Hoạt động của người dùng hoặc doanh nghiệp sẽ tốt hơn như thế nào? | Người đề nghị nhận được quyết định đúng cấp với thời gian chờ nhất quán hơn |
| Kết quả quy trình | Hành vi nào trong quy trình cần thay đổi? | Phiếu đủ điều kiện đến đúng hàng đợi, giảm chuyển sai và trả qua lại |
| Năng lực hỗ trợ | Quy trình cần có khả năng gì? | Kiểm tra đầu vào, xác định cấp theo quy tắc, theo dõi trách nhiệm và thời điểm |
| Đầu ra dự án | Nhóm triển khai tạo ra thứ gì? | Biểu mẫu, luồng xử lý, bảng quy tắc, hướng dẫn và báo cáo |

“Có một biểu mẫu mới” là đầu ra. Nó chưa chứng minh người đề nghị ít phải bổ sung hơn. “Đã tự động hóa phân công” là năng lực hoặc thay đổi cách thực hiện; vẫn cần chứng minh việc đó làm giảm sai cấp hoặc thời gian chờ.

Cùng một kết quả có thể đạt bằng nhiều giải pháp. Nếu bắt đầu từ tên một công cụ rồi mới tìm lợi ích để giải thích, BA dễ bỏ qua phương án tổ chức công việc đơn giản hơn hoặc nguồn vấn đề nằm ở nơi khác.

### 2.2. Viết kết quả bằng hành vi có thể quan sát

Một phát biểu hữu ích có thể gồm:

- Đối tượng được hưởng lợi.
- Kết quả họ cần nhận.
- Phạm vi công việc.
- Chỉ số và thời điểm quan sát.
- Các điều kiện chất lượng phải giữ.

Ví dụ định hướng:

> Người đề nghị được nhận quyết định từ đúng cấp duyệt trong phạm vi xử lý phiếu đề nghị chi; giảm chờ sau khi đủ điều kiện và không làm tăng tồn đọng hoặc bỏ qua chứng từ.

Phát biểu này chưa phải một cam kết số phút. Muốn đặt chỉ tiêu cần dữ liệu nền, năng lực và xác nhận của bên có trách nhiệm.

Việc có quyết định về phiếu cũng chưa đồng nghĩa đã thanh toán hoặc đã tạo ra doanh thu. Không mở rộng lợi ích sang các kết quả ngoài phạm vi mà chưa có bằng chứng.

## 3. Dùng chuỗi giả thuyết để nối thiết kế với giá trị

Một chuỗi thiết kế có thể được diễn đạt:

```text
Vấn đề có bằng chứng
  -> Nguyên nhân/giả thuyết cần kiểm chứng
  -> Thay đổi quy trình
  -> Hành vi kỳ vọng
  -> Kết quả cần đo
  -> Cách xác minh sau thay đổi
```

Đây là sơ đồ quan hệ lập luận, không phải sơ đồ BPMN.

Ví dụ:

| Thành phần | Nội dung giả lập |
|---|---|
| Quan sát | Có phiếu đủ điều kiện bị chuyển sai cấp |
| Giả thuyết | Cách chọn cấp bằng thao tác thủ công hoặc hướng dẫn chưa rõ có thể gây sai |
| Thay đổi | Diễn đạt quy tắc rõ tại điểm phân công, có thể được hệ thống hỗ trợ |
| Hành vi kỳ vọng | Lần phân công đầu khớp ngưỡng và chỉ xảy ra sau khi đủ điều kiện |
| Kết quả | Giảm sai cấp và giảm chuyển lại vì sai cấp |
| Kiểm chứng | Đối chiếu dữ liệu tại phân công lần đầu, lịch sử sửa và thời gian chờ |

Quan sát sai cấp chưa tự chứng minh nguyên nhân là thao tác thủ công. Có thể quy tắc được cấu hình sai hoặc dữ liệu dùng là bản cũ. Thiết kế cần dựa trên nguyên nhân đã được xác minh hoặc ghi rõ đây là giả thuyết thử nghiệm.

Không viết “tự động hóa sẽ chắc chắn giảm 50% thời gian” khi chưa có dữ liệu hoặc thử nghiệm hỗ trợ mức đó.

## 4. Giữ rõ phạm vi và các điều kiện bắt buộc

### 4.1. Phạm vi quy trình trong bài

Phạm vi To-Be là từ khi người đề nghị gửi phiếu lần đầu đến khi cấp phù hợp hoàn tất quyết định và kết quả được ghi nhận. Bài chưa thiết kế thanh toán, hạch toán, ủy quyền hoặc lựa chọn nhà cung cấp.

Đơn vị theo dõi là một mã phiếu. Bổ sung hoặc gửi lại vẫn thuộc cùng phiếu, có phiên bản/lần gửi riêng để truy vết.

### 4.2. Các quy tắc không được thay đổi để đạt chỉ số

Dữ kiện nghiệp vụ bắt buộc:

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, kể cả đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chỉ định nơi có trách nhiệm xem xét, không tự động chấp thuận khoản chi. Không đạt mục tiêu nhanh bằng cách để phiếu thiếu chứng từ vào hàng đợi duyệt hoặc cho cấp không phù hợp ra quyết định.

### 4.3. Giả định tổ chức của thiết kế thực hành

Để mô tả cụ thể, bài dùng các giả định:

- Người đề nghị lập, sửa và bổ sung phiếu.
- Kế toán tiếp nhận chịu trách nhiệm xác nhận điều kiện đầu vào và theo dõi các trường hợp cần làm rõ.
- Hệ thống hỗ trợ có thể kiểm tra số tiền và xác định cấp theo quy tắc sau khi đủ điều kiện.
- Trưởng bộ phận và giám đốc thực hiện xem xét, quyết định theo nhánh tương ứng.
- Phiếu sai số tiền được trả sửa; sau sửa hoặc bổ sung phải kiểm tra lại dữ liệu hiện tại.
- Kết quả quyết định được thông báo hoặc cung cấp để người đề nghị theo dõi.

Đây là lựa chọn thiết kế thực hành, chưa phải mô tả tổ chức đã được xác nhận.

Danh mục chứng từ, chính sách tự duyệt, ủy quyền, lịch làm việc và SLA chưa được cung cấp. Bài sử dụng kết quả đủ/thiếu như dữ kiện thực hành, không tự định nghĩa thêm loại tài liệu bắt buộc.

## 5. Thiết lập hồ sơ kết quả và chỉ số

Có thể quản lý mỗi kết quả như một mục có chủ sở hữu, chỉ số, dữ liệu nền và kế hoạch kiểm chứng.

| Kết quả định hướng | Dấu hiệu thành công | Chỉ số chính | Điều kiện giữ chất lượng |
|---|---|---|---|
| O1 — Quyết định đến người đề nghị kịp thời hơn | Giảm chờ và tăng số phiếu kết thúc trong cùng phạm vi quan sát | Chờ duyệt, tỷ lệ hoàn thành cohort, tuổi hồ sơ còn mở | Không làm chậm hoặc bỏ quên nhóm còn tồn |
| O2 — Phiếu đi đúng cấp ngay lần đầu | Ít chuyển lại vì chọn sai ngưỡng | Tỷ lệ sai cấp lần đầu | Chỉ phân công khi đủ điều kiện |
| O3 — Người đề nghị hiểu việc cần bổ sung | Giảm trả nhiều lần vì yêu cầu chưa rõ | Phiếu bị trả, số lượt theo phiếu, phản hồi của người dùng | Giữ kiểm tra chứng từ và dữ liệu hiện tại |
| O4 — Các bên biết việc tiếp theo thuộc ai | Theo dõi được trạng thái và trách nhiệm | Trường hợp chưa rõ nơi nhận, dữ liệu phân công thiếu | Không đồng nhất người điều phối với người có quyền quyết định |

Các chỉ số là một bộ liên quan, không phải số nào tốt lên cũng chứng minh mọi kết quả đã đạt. Chờ trung bình giảm trong khi các phiếu còn tồn chờ lâu hơn cần được giải thích.

Chủ sở hữu kết quả kinh doanh nên là vai trò có khả năng theo dõi và điều chỉnh vận hành. BA hỗ trợ định nghĩa, thu thập và phân tích; không mặc nhiên là người chịu trách nhiệm toàn bộ giá trị sau triển khai.

## 6. Định nghĩa phép đo trước khi đặt mục tiêu

### 6.1. Thời gian chờ

Quy ước thực hành:

```text
Chờ tại hàng đợi duyệt
  = Thời điểm thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa phiếu vào hàng đợi
```

Thời điểm hoàn tất quyết định không thay mốc bắt đầu xem xét. Thời gian chuẩn bị hoặc bổ sung chứng từ ngoài hàng đợi được đo riêng nếu cần.

Phiếu chưa bắt đầu tại mốc chốt cần báo số lượng và tuổi hàng đợi. Không gán thời gian chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là thiếu dữ liệu, khác với chưa bắt đầu.

### 6.2. Tỷ lệ sai cấp

```text
Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ tại lúc phân công. Sửa cấp về sau không xóa lỗi lần đầu. Phiếu chưa đủ điều kiện nhưng đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số này. Mẫu số bằng 0 thì chưa xác định.

### 6.3. Hoàn thành và tồn đọng

Một cohort là nhóm mã phiếu được chọn theo một điều kiện chung, chẳng hạn gửi lần đầu trong một cửa sổ thời gian.

```text
Tỷ lệ hoàn thành cohort tại mốc chốt
  = Số phiếu của cohort đã có quyết định hợp lệ tại hoặc trước mốc chốt
    / Tổng mã phiếu duy nhất trong cohort
    × 100%
```

Phiếu chờ sửa đầu vào vẫn thuộc cohort gửi ban đầu. Không tạo một mã mới cho lần bổ sung để đặt lại thời gian hoặc thay mẫu số.

Quyết định cuối không nhất thiết là đồng ý chi; cần phân biệt tỷ lệ hoàn thành với tỷ lệ chấp thuận. Trong bài chưa có phiếu hủy/rút; nếu thực tế có, phải định nghĩa cách báo cáo trước khi so sánh.

## 7. Dữ liệu nền và mục tiêu thử nghiệm giả lập

### 7.1. Hồ sơ nền B0

Dữ liệu sau được tạo riêng cho bài học, không phải kết quả khảo sát thực tế.

Cohort B0 gồm 12 mã phiếu gửi lần đầu trong khoảng **[09:00, 11:00)** của một ngày, chốt lúc **13:00** cùng ngày. Tính thời gian theo giờ lịch.

- 10 phiếu đã đủ điều kiện và được phân công lần đầu.
- Trong 10 phiếu đó, 2 phiếu sai cấp lần đầu.
- 8 phiếu đã bắt đầu xem xét, có đủ hai mốc để tính chờ.
- Thời gian chờ của 8 phiếu: 10, 20, 30, 40, 50, 60, 70, 80 phút.
- 2 phiếu đủ điều kiện vẫn chưa bắt đầu, tuổi hàng đợi tại chốt là 90 và 120 phút.
- Có 6 phiếu trong toàn cohort đã hoàn tất quyết định; 2 phiếu đã bắt đầu nhưng chưa hoàn tất.
- 2 phiếu còn lại chưa đủ điều kiện và chưa được phân công.
- Không có phiếu chưa đủ điều kiện bị phân công trong dữ liệu này.

Dữ liệu nền cho thấy sai cấp và chờ có thể là vấn đề cần cải tiến. Nó chưa chỉ ra nguyên nhân, chưa xác định năng lực tối đa và chưa chứng minh công cụ nào là giải pháp phù hợp.

### 7.2. Chỉ tiêu minh họa để thảo luận

Giả sử nhóm đề xuất các chỉ tiêu thử nghiệm sau:

| Nội dung | Mức đề xuất để thực hành |
|---|---|
| Chờ trung bình của nhóm đã bắt đầu, có đủ dữ liệu | Không quá 30 phút |
| Sai cấp lần đầu trên phiếu đủ điều kiện đã phân công | Không ghi nhận trường hợp sai trong pilot |
| Hoàn thành cohort cùng quy tắc theo dõi | Ít nhất 8/12 phiếu |
| Tuổi lớn nhất của hai phiếu đủ điều kiện chưa bắt đầu | Không cao hơn mức nền 120 phút trong phép so sánh thực hành |
| Kiểm soát đầu vào | Không chọn hoặc phân công cấp cho phiếu chưa đủ điều kiện |

Các số 30 phút, 8/12 và 120 phút là **chỉ tiêu giả định cần thảo luận**, không phải SLA hoặc yêu cầu đã được xác nhận. Điều kiện nghiệp vụ đúng ngưỡng và đủ chứng từ vẫn bắt buộc, không chỉ là mục tiêu thống kê.

Mục tiêu trung bình 30 phút không có nghĩa mỗi phiếu đều phải hoàn tất trong 30 phút. Nó cũng không tạo ra quy tắc tự chuyển cấp hoặc tự phê duyệt khi đủ 30 phút.

Không có sai lệch trong một mẫu nhỏ chưa chứng minh sai lệch đã bị loại bỏ hoàn toàn. Cần tiếp tục quan sát và kiểm tra hành vi ở các trường hợp biên.

## 8. Thiết kế luồng To-Be

### 8.1. Nguyên tắc thiết kế

Thiết kế đề xuất dựa trên các nguyên tắc:

- Kiểm tra tại điểm dữ liệu cần được xác nhận, với kết quả rõ ràng.
- Chỉ tạo cấp duyệt sau khi đủ điều kiện.
- Gắn mọi xử lý với cùng mã phiếu và đúng phiên bản.
- Phản hồi bổ sung phải giúp người đề nghị biết cần làm gì.
- Mỗi trạng thái đang mở phải có việc tiếp theo và vai trò chịu trách nhiệm rõ.
- Giữ lịch sử lần phân công đầu, kể cả khi sửa.
- Ghi nhận dữ liệu phục vụ đo kết quả ngay tại sự kiện nghiệp vụ liên quan.

Một nguyên tắc vẫn cần được chuyển thành hành vi cụ thể. “Minh bạch” nên dẫn đến thông tin trạng thái, vai trò và kết quả có thể theo dõi; không chỉ xuất hiện như một khẩu hiệu trên sơ đồ.

### 8.2. Các bước chính

| Bước | Vai trò thực hiện theo thiết kế giả định | Đầu vào và xử lý | Kết quả/đường tiếp |
|---|---|---|---|
| T1 — Lập và gửi phiếu | Người đề nghị | Số tiền, dữ liệu phiếu, chứng từ hiện có | Tạo lần gửi gắn cùng mã phiếu |
| T2 — Kiểm tra số tiền | Hệ thống hỗ trợ theo hợp đồng đầu vào đã chốt | Xác định số nguyên dương, không tự làm tròn | Không hợp lệ: phản hồi để sửa; hợp lệ: đến T3 |
| T3 — Xác nhận chứng từ | Kế toán tiếp nhận | Đối chiếu hồ sơ với tiêu chí được nghiệp vụ xác nhận | Thiếu: trả bổ sung; đủ: xác nhận đủ điều kiện |
| T4 — Xác định cấp | Hệ thống hỗ trợ hoặc thao tác có kiểm soát theo phương án chọn | Dữ liệu đã đủ điều kiện và số tiền hiện tại | Dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc |
| T5 — Phân công | Cơ chế phân công đã được thống nhất | Mã phiếu, phiên bản, cấp theo quy tắc | Ghi cấp thực nhận, thời điểm và lịch sử |
| T6 — Xem xét và quyết định | Cấp đúng thẩm quyền | Phiếu, chứng từ và căn cứ liên quan | Ghi mốc bắt đầu, kết quả và mốc hoàn tất |
| T7 — Cung cấp kết quả | Cơ chế thông báo/theo dõi theo thiết kế | Quyết định đã ghi nhận | Người đề nghị biết kết quả và trạng thái |

Hệ thống hỗ trợ ở T2 không tự xác nhận tính đúng đắn của mọi chứng từ. T3 vẫn cần cơ chế đánh giá được nghiệp vụ xác nhận. Nếu tiêu chí hoặc kết quả chưa rõ, việc tiếp theo là làm rõ đầu vào, chưa phải chọn cấp.

Tại T4, không điền trước một cấp “dự kiến” cho phiếu thiếu chứng từ nếu việc đó đã mang ý nghĩa chọn cấp trong quy trình. Yêu cầu bắt buộc là bổ sung trước khi chọn.

### 8.3. Phác thảo luồng

Sơ đồ chữ sau minh họa logic, **không phải bản vẽ đầy đủ ký pháp BPMN**:

```text
Gửi phiếu
   -> Kiểm tra số tiền
      -> Không hợp lệ: phản hồi sửa -> gửi lại
      -> Hợp lệ: kiểm tra chứng từ
         -> Thiếu: trả bổ sung -> gửi lại
         -> Đủ: xác nhận đủ điều kiện
            -> Chọn cấp theo ngưỡng
               -> Dưới 20 triệu: trưởng bộ phận xem xét
               -> Từ 20 triệu: giám đốc xem xét
            -> Ghi nhận quyết định
            -> Cung cấp kết quả cho người đề nghị
```

Các lần gửi lại quay về kiểm tra dữ liệu hiện tại từ số tiền trước. Nếu dựng BPMN với các vai trò nội bộ trong cùng pool, dùng lane và sequence flow phù hợp. Gateway ngưỡng là độc quyền vì một phiếu chỉ chọn một cấp theo quy tắc, không kích hoạt cả hai cấp.

Không thêm ngân hàng hoặc quy trình thanh toán chỉ vì đối tượng có số tiền.

## 9. Thiết kế tình huống ngoài đường đi thuận lợi

| Tình huống | Hành vi cần mô tả |
|---|---|
| Số tiền 0, âm hoặc có phần thập phân | Không vượt kiểm tra, chưa chọn cấp, phản hồi để sửa theo giả định bài học |
| Đúng 20 triệu và đủ chứng từ | Chuyển giám đốc |
| Đúng 20 triệu nhưng thiếu chứng từ | Trả bổ sung, chưa chọn hoặc tạo phân công giám đốc |
| Chứng từ chưa thể kết luận đủ/thiếu | Giao việc làm rõ cho vai trò được xác nhận, chưa coi là đủ |
| Phiếu sửa số tiền khi gửi lại | Kiểm tra giá trị hiện tại và xác định cấp sau khi đủ điều kiện |
| Phân công sai được phát hiện | Sửa có lịch sử, không ghi đè lần đầu |
| Người nhận chưa bắt đầu | Giữ trạng thái chờ và tuổi hàng đợi, không đánh dấu đã làm |
| Đã bắt đầu nhưng thiếu dấu thời gian | Ghi nhận lỗi dữ liệu và bổ sung căn cứ, không gán bằng 0 |

Các vấn đề như ủy quyền khi vắng mặt, tự duyệt hoặc thay đổi sau khi đã ra quyết định cần được khảo sát riêng. Không dùng một ngoại lệ chưa xác nhận để làm sơ đồ To-Be có vẻ đầy đủ.

Thiết kế cũng cần phân biệt phiếu bị trả vì đầu vào chưa đạt với quyết định không chấp thuận sau xem xét. Hai trường hợp có ý nghĩa và kết quả khác nhau.

## 10. Liên kết kết quả với yêu cầu và nghiệm thu

Một bảng truy vết ngắn giúp thấy mỗi thay đổi phục vụ kết quả nào:

| Kết quả | Thay đổi quy trình | Yêu cầu minh họa | Cách kiểm tra |
|---|---|---|---|
| O1 — Giảm chờ có kiểm chứng | Ghi nhận vào hàng đợi và bắt đầu thực tế | R1: giữ đủ hai mốc và trạng thái chưa bắt đầu/đã bắt đầu | Tính lại một phiếu và báo tuổi các phiếu đang chờ |
| O2 — Đúng cấp lần đầu | Chỉ định tuyến sau đủ điều kiện, dùng ngưỡng rõ | R2: dưới 20 triệu đến trưởng bộ phận, từ 20 triệu đến giám đốc | Các ca ngay dưới và đúng ngưỡng |
| O2 — Giữ kiểm soát | Chặn việc chọn cấp khi thiếu đầu vào | R3: số tiền không hợp lệ hoặc chứng từ thiếu chưa có cấp duyệt | Kiểm tra số 0, thập phân và phiếu đúng ngưỡng nhưng thiếu chứng từ |
| O3 — Giảm bổ sung không rõ | Phản hồi gắn với phiếu và phần thiếu | R4: lưu yêu cầu bổ sung cùng phiên bản và việc cần làm | Người dùng theo dõi được yêu cầu và bản đáp ứng |
| O4 — Rõ trách nhiệm | Trạng thái gắn vai trò và hành động tiếp theo | R5: thể hiện nơi nhận và lịch sử thay đổi | Lần theo phiếu gửi lại hoặc chuyển sai cấp |

Các mã R1–R5 là quy ước ví dụ. Một yêu cầu nên có nguồn, phạm vi và điều kiện đủ rõ để triển khai, không chỉ ghi tên tính năng.

### Ví dụ tiêu chí nghiệm thu

- Với số tiền 19.999.999 đồng và đủ chứng từ, cấp được chọn là trưởng bộ phận.
- Với số tiền 20.000.000 đồng và đủ chứng từ, cấp được chọn là giám đốc.
- Với số tiền 20.000.000 đồng và thiếu chứng từ, phiếu đi bổ sung, chưa chọn cấp.
- Với số tiền 0 hoặc có phần thập phân, không tiếp tục đến chọn cấp.
- Khi sửa phân công, dữ liệu lần đầu vẫn còn để tính sai cấp.
- Với phiếu đã phân công nhưng chưa bắt đầu tại mốc chốt, báo tuổi hàng đợi thay vì chờ kết thúc bằng 0.

Nghiệm thu hành vi đúng chưa thay thế đánh giá kết quả kinh doanh. Luồng có thể đúng ngưỡng nhưng vẫn chờ lâu vì thiếu năng lực ở cấp duyệt. Vì vậy, cần cả kiểm tra chức năng và đo kết quả vận hành.

## 11. Cân nhắc mức thay đổi phù hợp

Có thể xem xét hai phương án thiết kế hợp lệ trước khi quyết định mức hỗ trợ công nghệ:

| Khía cạnh | Chuẩn hóa cách làm và dữ liệu | Hỗ trợ kiểm tra, định tuyến bằng hệ thống |
|---|---|---|
| Thay đổi chính | Rõ trách nhiệm, biểu mẫu, phản hồi và cách ghi nhận | Thêm khả năng kiểm tra và áp dụng ngưỡng nhất quán |
| Khả năng triển khai | Cần thống nhất vận hành và hướng dẫn | Cần thêm thiết kế, triển khai và dữ liệu tích hợp phù hợp |
| Rủi ro cần kiểm tra | Thao tác không nhất quán, thiếu ghi nhận | Quy tắc cấu hình sai, dữ liệu cũ, phụ thuộc hệ thống |
| Cách đánh giá | Quan sát bàn giao, lịch sử và chỉ số | Kiểm tra hành vi cùng chỉ số vận hành |
| Điều kiện giữ nguyên | Đúng thứ tự và thẩm quyền | Đúng thứ tự và thẩm quyền |

Đây là lựa chọn mức thiết kế To-Be, không phải bài Fit-Gap CRM hoặc chấm nhà cung cấp.

Nếu nguyên nhân chính là nguồn lực cấp duyệt không khả dụng, tự động phân công có thể chưa giải quyết đủ thời gian chờ. Nếu phản hồi chứng từ mơ hồ, thêm một màn hình không tự bảo đảm giảm bổ sung. Cần giữ liên hệ giữa nguyên nhân và thay đổi.

Không cần chọn phương án nhiều tính năng hơn nếu chưa chứng minh lợi ích cần có. Cũng không bỏ năng lực ghi nhận vì muốn triển khai ít bước; thiếu dữ liệu sẽ làm kết quả sau thay đổi khó kiểm chứng.

## 12. Chuẩn bị chuyển đổi và thử nghiệm

### 12.1. Làm rõ phiếu đang mở khi chuyển quy trình

Một kế hoạch chuyển đổi cần trả lời:

- Phiếu đang ở từng trạng thái sẽ tiếp tục như thế nào?
- Phiên bản dữ liệu và kết quả kiểm tra nào được dùng?
- Lịch sử lần phân công đầu được giữ ra sao?
- Người dùng biết trách nhiệm tiếp theo qua đâu?
- Có cách xử lý tạm thời nếu cơ chế hỗ trợ gặp lỗi không?

Không tự đặt lại ngày gửi hoặc xóa lần phân công cũ khi chuyển sang To-Be. Nếu quy tắc nghiệp vụ không thay đổi, cách làm tạm thời vẫn phải áp dụng đúng thứ tự và ngưỡng đã có.

Một phương án xử lý tạm thời cần đầu mối và cách ghi nhận được thống nhất. Việc quay lại thao tác thủ công không đồng nghĩa cho phép bỏ kiểm tra hoặc duyệt sai cấp.

### 12.2. Xác định trách nhiệm đối với kết quả

| Vai trò cần thống nhất | Trách nhiệm trong kế hoạch |
|---|---|
| Chủ sở hữu quy trình/kết quả | Xác nhận mục tiêu, theo dõi vận hành và quyết định điều chỉnh |
| Người có thẩm quyền nghiệp vụ | Xác nhận quy tắc và phần còn chưa rõ |
| BA | Liên kết vấn đề, thiết kế, yêu cầu, chỉ số và phân tích kết quả |
| Nhóm triển khai | Thực hiện hành vi và ghi nhận dữ liệu theo đặc tả |
| Các vai trò vận hành | Thử tình huống, thực hiện và phản hồi vướng mắc |
| Người phân tích dữ liệu được giao | Tính lại chỉ số và báo phạm vi, dữ liệu thiếu |

Tên người cụ thể và thẩm quyền quyết định phải được tổ chức xác nhận. Bảng này là mô hình trách nhiệm đề xuất.

### 12.3. Lập kế hoạch đo lợi ích

Trước pilot, chốt:

1. Cohort, mốc chốt và lịch tính thời gian.
2. Những chỉ số dùng cùng các số đếm gốc.
3. Cách giữ lịch sử và xử lý dữ liệu thiếu.
4. Các yếu tố có thể làm hai nhóm khác nhau: khối lượng, loại phiếu, mức thiếu chứng từ, lịch nguồn lực.
5. Điều kiện chất lượng và dấu hiệu cần điều chỉnh.
6. Thời điểm xem lại giả thuyết và người chịu trách nhiệm.

Một nhóm sau thay đổi nhỏ hơn hoặc dễ hơn có thể cho thời gian tốt hơn mà chưa chứng minh thiết kế tạo ra toàn bộ khác biệt. Cần ghi giới hạn và kiểm tra thêm khi phù hợp.

## 13. Thực hành

Phần này chỉ chứa đề bài. Hãy tự hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Viết chuỗi thiết kế

Dùng tình huống duyệt chi:

1. Viết một kết quả kinh doanh trong phạm vi từ gửi phiếu đến quyết định.
2. Nêu một giả thuyết nguyên nhân và bằng chứng cần thêm.
3. Đề xuất hai thay đổi quy trình gắn với giả thuyết.
4. Với mỗi thay đổi, nêu chỉ số, vai trò chịu trách nhiệm và điều kiện chất lượng.
5. Phân biệt ít nhất một đầu ra dự án với kết quả cần đạt.

Không thêm thanh toán, ủy quyền hoặc danh mục chứng từ chưa được cung cấp.

### Bài 2. Dựng đường đi To-Be cho trường hợp biên

Nêu đường đi, việc tiếp theo và cấp duyệt nếu đã được phép chọn:

| Mã | Số tiền, đồng | Chứng từ |
|---|---:|---|
| C01 | 0 | Đủ |
| C02 | 19.500.000,5 | Đủ |
| C03 | 19.999.999 | Đủ |
| C04 | 20.000.000 | Đủ |
| C05 | 20.000.000 | Thiếu |

Giải thích vì sao C05 chưa được tạo trước cấp giám đốc dù biết số tiền bằng ngưỡng đó.

### Bài 3. Đánh giá một pilot giả lập

So với B0 ở mục 7, cohort pilot P1 gồm 12 phiếu gửi lần đầu trong cùng khung [09:00, 11:00) của một ngày khác, chốt 13:00 cùng ngày. Cách đếm và công thức giữ nguyên. Dữ liệu P1:

- 10 phiếu đủ điều kiện đã được phân công, không có sai cấp lần đầu.
- Không có phiếu chưa đủ điều kiện bị chọn hoặc phân công cấp.
- 8 phiếu đã bắt đầu, đủ dấu thời gian; chờ lần lượt 5, 10, 15, 20, 20, 25, 30, 35 phút.
- 2 phiếu đủ điều kiện chưa bắt đầu, tuổi hàng đợi 130 và 160 phút.
- 6 phiếu đã hoàn tất quyết định; 2 phiếu đã bắt đầu còn đang xem xét.
- 2 phiếu chưa đủ điều kiện và chưa phân công.

Yêu cầu:

1. Tính các chỉ số nền và pilot.
2. Đối chiếu với các chỉ tiêu minh họa ở mục 7.2.
3. Có thể kết luận To-Be đã đạt toàn bộ kết quả O1 và O2 không?
4. Nêu điều cần khảo sát tiếp thay vì chỉ báo một con số trung bình tốt hơn.
5. Nêu giới hạn khi quy toàn bộ chênh lệch cho thiết kế mới.

## 14. Tự đối chiếu

### Đối chiếu Bài 1

Một phương án là kết quả “người đề nghị nhận quyết định đúng cấp với chờ ít hơn, không tăng tồn đọng”. Giả thuyết có thể là chọn cấp chưa nhất quán tạo chuyển lại; cần dữ liệu đầu vào, quy tắc áp dụng và lịch sử phân công để xác minh.

Hai thay đổi có thể là xác định cấp tại điểm đủ điều kiện bằng quy tắc rõ và gắn trạng thái với nơi nhận/việc tiếp theo. Đo sai cấp lần đầu, chờ, tuổi hàng đợi và tỷ lệ hoàn thành cohort. Giữ kiểm tra đầu vào và thẩm quyền duyệt.

Chủ sở hữu quy trình theo dõi kết quả, người có thẩm quyền xác nhận quy tắc, BA hỗ trợ phân tích. “Bảng quy tắc và màn hình trạng thái” là đầu ra hỗ trợ; “giảm chuyển sai, nhận quyết định kịp thời hơn” mới là kết quả cần chứng minh.

Có thể chọn một giả thuyết khác nếu ghi rõ căn cứ và mối liên hệ với thay đổi, không dùng giải pháp có sẵn để thay cho phân tích.

### Đối chiếu Bài 2

| Mã | Kết quả và đường đi |
|---|---|
| C01 | Số tiền 0 không hợp lệ; phản hồi sửa theo giả định, chưa đến chọn cấp |
| C02 | Có phần thập phân, không hợp lệ; không làm tròn để chọn cấp |
| C03 | Số nguyên dương và đủ chứng từ; chọn trưởng bộ phận |
| C04 | Số nguyên dương, đủ chứng từ và đúng 20 triệu; chọn giám đốc |
| C05 | Số tiền hợp lệ nhưng thiếu chứng từ; trả bổ sung, chưa chọn cấp |

C05 phải qua bổ sung và kiểm tra lại trước khi chọn cấp. Điền sẵn giám đốc từ số tiền trong lúc hồ sơ thiếu không đáp ứng thứ tự đã cho. Sau khi đủ điều kiện, số tiền đúng 20 triệu thuộc giám đốc.

### Đối chiếu Bài 3

B0 có tổng chờ của 8 phiếu là 360 phút; P1 có tổng 160 phút.

| Chỉ số | B0 | P1 |
|---|---:|---:|
| Chờ trung bình, trên 8 phiếu đã bắt đầu có đủ dữ liệu | 45 phút | 20 phút |
| Sai cấp lần đầu | 2/10 = 20% | 0/10 = 0% |
| Hoàn thành cohort | 6/12 = 50% | 6/12 = 50% |
| Phiếu đủ điều kiện chưa bắt đầu | 2 | 2 |
| Tuổi hàng đợi lớn nhất trong nhóm đó | 120 phút | 160 phút |
| Phiếu chưa đủ điều kiện được chọn/phân công cấp | 0 | 0 |

P1 đạt mức chờ trung bình minh họa không quá 30 phút và không ghi nhận sai cấp. Nhưng chưa đạt mức ít nhất 8/12 phiếu hoàn tất. Tuổi hàng đợi lớn nhất tăng vượt 120 phút nên không đạt điều kiện minh họa về nhóm còn chờ.

Có bằng chứng tích cực cho O2 trong mẫu đã quan sát. Chưa đủ kết luận sai cấp đã được loại bỏ bền vững; mẫu chỉ có 10 phiếu đủ điều kiện được phân công.

O1 chưa thể coi là đạt toàn bộ. Nhóm đã bắt đầu có chờ tốt hơn, nhưng tỷ lệ hoàn thành không đổi và hai phiếu còn chờ có tuổi lớn hơn. Cần khảo sát năng lực nhận việc, thứ tự phục vụ, cơ cấu phiếu, lịch nguồn lực và nguyên nhân các phiếu chưa được bắt đầu. Không tự kết luận nguyên nhân chỉ từ hai số tuổi.

Cũng cần kiểm tra các nhóm có tương đồng về lịch đến, mức khó, tình trạng bổ sung và nguồn lực hay không. Cùng cửa sổ giờ và công thức giúp so sánh, nhưng chưa kiểm soát mọi khác biệt. Kết quả chưa đủ để quy toàn bộ chênh lệch cho To-Be.

## 15. Hoàn thiện đề xuất To-Be có thể đánh giá

Một đề xuất hoàn chỉnh nên chứa phạm vi, kết quả cần đạt, bằng chứng vấn đề, giả thuyết cải tiến, luồng thuận lợi, tình huống ngoài luồng, trách nhiệm, dữ liệu và cách đo. Các yêu cầu và tiêu chí nghiệm thu cần truy được về kết quả và quy tắc liên quan.

Khi có thêm bằng chứng, có thể điều chỉnh giải pháp hoặc mục tiêu đề xuất. Những quy tắc nghiệp vụ bắt buộc vẫn giữ nguyên cho đến khi có thay đổi được người có thẩm quyền xác nhận. Cách làm này giúp To-Be trở thành một thiết kế có thể triển khai và đánh giá giá trị, thay vì một sơ đồ đẹp nhưng không biết đã giải quyết vấn đề nào.

# Ghi nhận ngoại lệ, mức ưu tiên và thời gian hiệu lực

Một bảng quy tắc có ba dòng: “thực hiện theo cách thông thường”, “trường hợp đặc biệt được ưu tiên” và “áp dụng từ đầu tháng”. Nhóm triển khai phải tự đoán đặc biệt là gì, ưu tiên nghĩa là chọn kết quả hay xử lý trước, đầu tháng theo mốc nào và những phiếu đã nộp có đổi cách áp dụng không. Hai người có thể thực hiện khác nhau dù đều nghĩ mình làm đúng tài liệu.

BA cần biến các điểm đó thành nội dung có thể kiểm chứng: **ngoại lệ sửa phần nào của quy tắc gốc, nhiều quy tắc cùng phù hợp được giải quyết thế nào và phiên bản nào có hiệu lực với một trường hợp cụ thể**. Bài học hướng dẫn ghi nhận ba nội dung này cùng nguồn, quyền xác nhận, điều kiện ranh giới và dấu vết giải thích.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt ngoại lệ được quy định với lỗi, thiếu dữ liệu, cách xử lý vi phạm và thao tác vượt quy tắc chưa có căn cứ.
- Ghi ngoại lệ theo điều kiện, phạm vi tác động, quy tắc gốc và những điều kiện vẫn phải giữ.
- Làm rõ nghĩa của mức ưu tiên và cơ chế giải quyết khi nhiều quy tắc cùng phù hợp.
- Ghi thời điểm hiệu lực, mốc nghiệp vụ dùng để chọn phiên bản, múi giờ và ranh giới khoảng thời gian.
- Tách hiệu lực nghiệp vụ khỏi ngày phê duyệt, ngày ghi nhận và ngày triển khai.
- Chuẩn bị ca kiểm chứng ngoại lệ, chồng lấn, ranh giới thời gian và công việc đang xử lý dở.

Ví dụ chính dùng phiếu cần duyệt. Các quy tắc tiền, chứng từ và cấp là dữ kiện bắt buộc. Quy tắc kênh thông báo, số ưu tiên và ngày hiệu lực được bổ sung bên dưới là **giả định học tập**, không phải chính sách đã có của một tổ chức thật. Chúng minh họa cách ghi ngoại lệ mà không sửa các quy tắc bắt buộc.

## 2. Giữ rõ quy tắc nền trước khi nói về ngoại lệ

Tình huống giả lập quy định:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng **thiếu chứng từ thì trả bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: **dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc**.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Có thể ghi ngắn để đối chiếu:

| Mã | Điều kiện/quy tắc phải giữ |
|---|---|
| BR-01 | Tiền phải nguyên dương và được kiểm tra trước bước xét chứng từ/chọn cấp |
| BR-02 | Tiền hợp lệ, thiếu chứng từ: trả bổ sung, chưa chọn cấp |
| BR-03 | Tiền hợp lệ, chứng từ đủ, tiền < 20.000.000: chọn trưởng bộ phận |
| BR-04 | Tiền hợp lệ, chứng từ đủ, tiền ≥ 20.000.000: chọn giám đốc |

Đúng 20 triệu đồng thuộc giám đốc. Tiền có phần lẻ không được tự làm tròn để hợp lệ. Có tệp đính kèm không tự chứng minh chứng từ đủ; kết quả chưa rõ không mặc định là đủ. Chọn cấp khác phân công cá nhân và khác quyết định chấp thuận cuối cùng.

Trong phạm vi bài, không có ngoại lệ cho phép bỏ các điều kiện này. Câu “phiếu gấp được chuyển trước khi đủ chứng từ”, “đúng 20 triệu vẫn trưởng bộ phận nếu đang cao điểm” hoặc “quá hạn thì tự duyệt” không có nguồn từ dữ kiện. Gắn số ưu tiên cao hoặc ngày hiệu lực mới không làm các câu đó hợp lệ.

Nếu thực tế có đề nghị thay chính sách, cần quyền và cơ chế thay đổi riêng của tổ chức. Khi viết bài tập này, giữ nguyên BR-01 đến BR-04; không tạo một chính sách khác rồi gọi nó là ngoại lệ minh họa.

## 3. Ngoại lệ là một quy tắc có phạm vi

### 3.1. Ngoại lệ quy định điều gì khác trong trường hợp nào?

Một ngoại lệ hợp lệ mô tả trường hợp mà cách áp dụng một phần quy tắc gốc khác đi theo nguồn có thẩm quyền. Nó cần đủ rõ để người đọc biết mình có thuộc phạm vi không và kết quả nào thay đổi.

Business Rules Manifesto nêu ngoại lệ được diễn đạt bằng những quy tắc khác. Bài học vận dụng nguyên tắc đó bằng cách ghi ngoại lệ minh bạch, liên kết với quy tắc gốc thay vì dùng ghi chú “xử lý linh hoạt”. [Business Rules Group — Business Rules Manifesto, Điều 4.7](https://www.businessrulesgroup.org/brmanifesto.htm).

Ví dụ **bổ sung giả định**: cách thông báo thông thường là hiển thị trong ứng dụng; trường hợp người gửi có lựa chọn email đã được xác nhận thì kênh thông báo chính là email. Ngoại lệ chỉ thay thuộc tính kênh thông báo, không thay tiền hợp lệ, chứng từ, cấp duyệt hoặc quyền xem nội dung.

Không phải mọi nhánh là ngoại lệ. Hai nhánh dưới/từ 20 triệu là các trường hợp bình thường của cùng quy tắc phân cấp. Trả bổ sung khi thiếu chứng từ cũng là kết quả nghiệp vụ đã quy định, không phải sự cố bất ngờ.

### 3.2. Tách ngoại lệ khỏi những nội dung dễ nhầm

| Nội dung | Ví dụ | Cách ghi phù hợp |
|---|---|---|
| Ngoại lệ được quy định | Quy tắc kênh email trong phạm vi giả định đã được xác nhận | Có điều kiện, nguồn, hiệu lực và liên kết phần bị thay của quy tắc gốc |
| Vi phạm quy tắc | Phiếu thiếu chứng từ vẫn được chọn cấp | Ghi vấn đề/vi phạm và xử lý; không đổi nhãn thành ngoại lệ hợp lệ |
| Dữ liệu chưa xác định | Chưa biết chứng từ đủ hay không | Ghi trạng thái chưa rõ và cơ chế xác minh được chốt |
| Lỗi kỹ thuật | Gửi xong nhưng mất phản hồi | Ghi cách tra cứu, đối soát và phục hồi; không suy chưa có tác động |
| Cách xử lý vi phạm | Trả bổ sung cho phiếu thiếu chứng từ theo quy định | Quy tắc/hành vi đáp ứng điều kiện, không phải quyền bỏ điều kiện |
| Quyết định riêng một trường hợp | Người có quyền quyết định khác trong phạm vi cho phép của tổ chức | Ghi nguồn quyền, đối tượng, điều kiện, thời hạn; không tự mở rộng thành ngoại lệ chung |
| Đề nghị chưa được xác nhận | “Bộ phận này muốn bỏ kiểm tra vì gấp” | Ghi đề nghị và điểm mâu thuẫn, chưa coi là quy tắc hiệu lực |

Đặt tên “hàng chờ ngoại lệ” là cách tổ chức vận hành. Nó không chứng minh mọi phiếu trong hàng chờ được phép miễn quy tắc. Người xử lý cần biết lý do, thông tin và quyền cụ thể.

### 3.3. Ngoại lệ sửa một phần, không tự xóa cả quy tắc nền

Nếu ngoại lệ chỉ thay kênh thông báo, những điều kiện ngoài thuộc tính đó vẫn giữ. Nếu một chính sách hợp lệ cho phép thay người nhận trong cùng cấp, cũng cần nêu đúng quyền và phạm vi; không tự suy rằng được hạ cấp. Bài này chưa có chính sách thay người, vì vậy không dùng khả năng đó như dữ kiện đã được cho.

Nên ghi rõ:

> Ngoại lệ thay **thuộc tính X** của quy tắc **R**, trong **điều kiện C** và **khoảng hiệu lực T**. Các điều kiện **Y, Z** vẫn áp dụng.

“Áp dụng ngoại lệ” mà không nói phần bị thay khiến người triển khai dễ bỏ nhiều điều kiện hơn dự định.

### 3.4. Mẫu bản ghi ngoại lệ

```text
Mã ngoại lệ và quy tắc gốc liên quan:
Mục đích và lý do nghiệp vụ:
Điều kiện nhận diện, phạm vi đối tượng/kênh/đơn vị:
Bằng chứng cần để xác nhận điều kiện:
Kết quả thay thế/bổ sung và thuộc tính bị thay:
Những điều kiện bắt buộc vẫn giữ:
Quan hệ với các ngoại lệ khác và cách giải quyết chồng lấn:
Nguồn, người có quyền xác nhận, trạng thái:
Thời gian hiệu lực và mốc nghiệp vụ chọn phiên bản:
Điều kiện hết hạn, thu hồi, xem lại:
Dấu vết áp dụng và các ca kiểm chứng:
```

Lý do giúp hiểu mục đích, nhưng không thay điều kiện. “Hỗ trợ người gặp khó khăn” cần được cụ thể hóa thành cách nhận biết đủ thông tin để áp dụng; không yêu cầu thu thông tin nhạy cảm thừa chỉ để tạo nhãn. Cần chủ nghiệp vụ và các vai trò liên quan thống nhất dữ liệu phù hợp.

## 4. Làm rõ mức ưu tiên đang nói đến điều gì

Từ “ưu tiên” thường được dùng cho ít nhất bốn nội dung:

| Loại ưu tiên | Câu hỏi | Ví dụ |
|---|---|---|
| Ưu tiên chọn kết quả quy tắc | Nhiều quy tắc cùng phù hợp thì kết quả nào thắng/cách kết hợp nào áp dụng? | Một kênh thông báo chính được chọn trong ví dụ giả định |
| Thứ tự kiểm tra/điều kiện tiên quyết | Bước nào phải được xác nhận trước hành động khác? | Tiền trước chứng từ; đủ điều kiện trước chọn cấp |
| Ưu tiên hàng chờ | Công việc nào được người xử lý nhận trước? | Đề nghị xếp việc gấp trước, nếu có chính sách riêng được chốt |
| Ưu tiên triển khai yêu cầu | Thay đổi nào được đầu tư hoặc thực hiện trước? | Sửa cấu hình sai ngưỡng trước thêm tiện ích thông báo |

Bài học chủ yếu nói về loại đầu tiên, nhưng phải phân biệt cả bốn. Quy tắc ưu tiên hàng chờ không làm phiếu thiếu chứng từ đủ điều kiện. Yêu cầu ưu tiên cao trong danh sách dự án không tự ghi đè một quy tắc nghiệp vụ.

### 4.1. Số ưu tiên cần ngữ nghĩa và phạm vi so sánh

Một cột “priority = 100” cần trả lời:

- Số lớn thắng hay số nhỏ thắng?
- So sánh giữa quy tắc của cùng quyết định, cùng thuộc tính hay toàn hệ thống?
- Chỉ so các quy tắc đã đủ điều kiện áp dụng và đang hiệu lực phải không?
- Nhiều quy tắc cùng mức cho kết quả khác nhau được xử lý thế nào?
- Quy tắc không có mức ưu tiên được hiểu ra sao?
- Một kết quả thắng có thay toàn bộ bản ghi hay chỉ một thuộc tính?

Không tự coi dòng mới hơn, mã lớn hơn, quy tắc cụ thể hơn hoặc người ban hành có chức danh cao hơn là mặc định thắng. Nếu đó là cơ chế tổ chức muốn dùng, cần được diễn đạt và xác nhận, cùng giới hạn. Cột số không tự tạo thẩm quyền thay chính sách.

### 4.2. Không giải quyết mọi chồng lấn bằng “chọn dòng đầu”

Khi nhiều quy tắc cùng phù hợp, cần xác định mục tiêu quyết định:

- Có đúng một kết quả nên thiết kế điều kiện không chồng lấn không?
- Các kết quả trùng nhau có thể coi tương đương trong phạm vi không?
- Có một thứ tự ưu tiên kết quả được nghiệp vụ xác nhận không?
- Có cần kết hợp nhiều kết quả, chẳng hạn nhiều nghĩa vụ thông báo riêng biệt, không?
- Nếu mâu thuẫn chưa được chốt, cần ghi xung đột và chuyển đúng vai trò thay vì chọn ngầm không?

Trong DMN, chính sách **Priority** dùng thứ tự ưu tiên của các giá trị đầu ra; **First** dùng thứ tự dòng phù hợp. Hai cách có ý nghĩa khác nhau, và việc thêm cột số trong một bảng thường chưa làm nó tự thành bảng Priority chuẩn DMN. [OMG — DMN 1.5, mục 8.2.11](https://www.omg.org/spec/DMN/1.5/PDF).

Bài này dùng bảng phân tích và cơ chế ưu tiên đề xuất được giải thích bằng lời; chưa tuyên bố đó là một mô hình DMN thực thi hoàn chỉnh.

### 4.3. Ưu tiên không che lỗi trong bộ quy tắc

Hai điều kiện “≤ 20 triệu → trưởng bộ phận” và “≥ 20 triệu → giám đốc” chồng lấn tại 20 triệu. Với dữ kiện bài, cần sửa quy tắc đầu thành “< 20 triệu”, không thêm ưu tiên để che dấu sai nghĩa. Ngược lại, hai điều kiện “< 20 triệu” và “> 20 triệu” bỏ trống đúng ngưỡng; đổi thứ tự dòng không lấp được khoảng trống.

Cũng không dùng một dòng “còn lại → giám đốc” cho mọi đầu vào. Tiền sai hoặc chứng từ chưa rõ không được chuyển sang một cấp chỉ vì không phù hợp nhánh đầu.

## 5. Thời gian hiệu lực: dùng quy tắc nào cho trường hợp nào?

### 5.1. Phân biệt các mốc

| Mốc | Ý nghĩa | Ví dụ câu hỏi |
|---|---|---|
| Ngày/quyết định xác nhận | Khi nội dung được bên có quyền xác nhận | Quyết định đã có chưa? |
| Hiệu lực từ/đến | Khoảng thời gian nghiệp vụ quy tắc được áp dụng | Tại mốc nghiệp vụ t, quy tắc còn hiệu lực không? |
| Thời gian ghi nhận | Khi tài liệu/hệ thống biết hoặc lưu bản quy tắc này | Tại thời điểm trước đó tổ chức đã biết nội dung gì? |
| Thời gian triển khai | Khi cơ chế thực thi được đưa vào hoạt động | Công cụ có áp dụng kịp hiệu lực không? |
| Mốc nghiệp vụ của trường hợp | Thời điểm được chọn để xác định quy tắc áp dụng | Dựa vào lúc nộp, lúc chọn cấp, lúc tạo thông báo hay mốc khác? |
| Thời gian xử lý thực tế | Khi một hành động hay lần thử lại diễn ra | Xử lý muộn có làm đổi phiên bản áp dụng không? |

Mốc xác nhận trước không có nghĩa quy tắc áp dụng ngay. Triển khai muộn không tự dịch ngày hiệu lực. Một quy tắc được ghi nhận hôm nay có thể mô tả hiệu lực tương lai hoặc một điều chỉnh quá khứ, nhưng cần nguồn và cách xử lý tương ứng.

Tài liệu IBM về dữ liệu thời gian phân biệt thời gian hiệu lực theo nghiệp vụ với khoảng do hệ thống quản lý. Đây là ví dụ kỹ thuật giúp thấy cần giữ hai nghĩa thời gian; bài không yêu cầu chọn một sản phẩm cơ sở dữ liệu cụ thể. [IBM — BUSINESS_TIME period](https://www.ibm.com/docs/en/db2/12.1.x?topic=tables-business-time-period).

### 5.2. Chọn rõ mốc dùng để áp dụng

Câu “áp dụng từ ngày 1” chưa đủ nếu chưa biết ngày của sự kiện nào. Một phiếu được tạo trước ngày 1 nhưng bổ sung sau ngày 1 có thể đi qua nhiều mốc.

Cần một phát biểu dạng:

> Với quyết định **D**, chọn bộ quy tắc hiệu lực tại **mốc nghiệp vụ T**, trên **phiên bản thông tin V**, theo **nguồn xác nhận S**.

Mốc T do nghiệp vụ xác nhận theo quyết định, không mặc định giống nhau cho mọi việc. Trong ví dụ bổ sung của bài, kênh thông báo được chọn theo **thời điểm tạo nhiệm vụ thông báo**, vì đây là giả định chính sách được nêu rõ. Không lấy giả định đó để quyết định cách áp dụng thay đổi cấp duyệt hoặc xử lý phiếu cũ.

### 5.3. Ghi ranh giới khoảng thời gian và múi giờ

Một quy ước đề xuất dễ kiểm tra là khoảng **[từ, đến)**: gồm thời điểm bắt đầu, không gồm thời điểm kết thúc.

```text
Có hiệu lực tại t khi: từ ≤ t < đến.
```

Ví dụ `[2027-01-01T00:00:00+07:00, 2027-01-15T00:00:00+07:00)` có hiệu lực ngay đầu ngày 1, hết hiệu lực ngay đầu ngày 15 theo múi giờ ghi rõ. Không hiểu là áp dụng hết ngày 15. Ngày tháng trong bài viết theo năm-tháng-ngày để tránh nhầm.

Đây là quy ước minh họa cần được chốt, không phải mọi hệ thống đều tự dùng cùng nghĩa. Nếu nghiệp vụ nói “đến hết ngày 14”, có thể biểu diễn mốc kết thúc đầu ngày 15 theo quy ước trên. Không dùng 23:59:59 tùy tiện rồi bỏ sót phần nhỏ hơn một giây mà công cụ vẫn lưu.

Nếu chưa có ngày kết thúc, ghi rõ nghĩa của “chưa xác định kết thúc” hoặc “còn hiệu lực tới khi có quyết định thay thế”. Không coi ô trống là ngày hiện tại, ngày vô hạn hoặc quyền kéo dài ngoại lệ mà không có quy ước.

## 6. Ví dụ đầy đủ: ngoại lệ chỉ thay kênh thông báo chính

### 6.1. Dữ kiện bổ sung và ranh giới giả định

Để thực hành, **giả định chủ chính sách của tình huống đã xác nhận** một bộ quy tắc thông báo cho thí điểm. Đây là nội dung được tạo trong bài, không phải quy tắc bắt buộc từ dữ kiện ban đầu.

Quyết định đang xét: **chọn đúng một kênh thông báo chính cho một nhiệm vụ thông báo mới**. Phạm vi: bộ phận thí điểm BP-A, các nhiệm vụ thuộc bộ quy tắc NT-01 trong tháng 1 năm 2027. Dữ liệu gồm:

- `tạo_nhiệm_vụ_lúc`: mốc nghiệp vụ chọn quy tắc, có múi giờ.
- `email_đã_xác_nhận_và_đã_chọn`: đúng/sai, nghĩa là đủ điều kiện dùng email theo chính sách giả định.
- `cần_hỗ_trợ_thông_báo_đã_xác_nhận`: đúng/sai, nghĩa là nhu cầu hỗ trợ đã được xác nhận theo cơ chế thí điểm.
- Bộ phận và mã nhiệm vụ/phiên bản dữ liệu.

Hai cờ phải được biết đúng/sai để dùng bộ quy tắc ví dụ; nếu thiếu hoặc chưa rõ, cần làm rõ dữ liệu, không tự đổi thành sai rồi dùng mặc định. Cách xác nhận nhu cầu hỗ trợ cần dữ liệu phù hợp, tránh thu thông tin thừa. Ví dụ không tự tạo quyền xem hồ sơ hoặc gửi chứng từ qua một kênh chưa được cho phép.

Kết quả “nhân viên hỗ trợ thông báo” nghĩa là tạo nhiệm vụ cho vai trò hỗ trợ theo cơ chế được xác nhận, **không có nghĩa nhân viên đó thay người có thẩm quyền duyệt**. Chỉ thuộc tính kênh thông báo chính thay đổi; trạng thái nghiệp vụ, quyền, tiền, chứng từ và cấp duyệt vẫn giữ. Nội dung và quyền xem thông báo cần tuân theo chính sách liên quan của tình huống.

### 6.2. Bảng quy tắc minh họa

Tất cả thời điểm ở bảng này là 00:00:00, múi giờ `+07:00`; khoảng thời gian dùng `[từ, đến)`:

| Mã | Điều kiện trong BP-A, NT-01 | Kênh thông báo chính | Ưu tiên | Hiệu lực từ | Hiệu lực đến |
|---|---|---|---:|---|---|
| NT-BASE-v1 | Đầu vào đã đầy đủ, thuộc phạm vi | Trong ứng dụng | 10 | 2027-01-01 | 2027-02-01 |
| NT-EMAIL-v1 | Email đã xác nhận và đã chọn = đúng | Email | 50 | 2027-01-05 | 2027-01-20 |
| NT-HELP-v1 | Cần hỗ trợ thông báo đã xác nhận = đúng | Nhân viên hỗ trợ thông báo | 100 | 2027-01-10 | 2027-01-15 |

Cơ chế ưu tiên **được giả định xác nhận cho ví dụ**:

1. Chỉ xét bộ phận, quyết định và đầu vào đúng phạm vi; các phiên bản phải có trạng thái được phép áp dụng và đủ điều kiện hiệu lực.
2. Lọc quy tắc theo mốc tạo nhiệm vụ: `từ ≤ mốc < đến`.
3. Trong các quy tắc còn phù hợp, **số lớn hơn thắng** để chọn một kênh chính.
4. Nếu nhiều quy tắc có mức cao nhất nhưng kết quả khác nhau, kết quả chọn kênh là **xung đột chưa giải quyết**; không lấy dòng đầu hoặc mặc định tùy ý.
5. Nếu nhiều quy tắc mức cao nhất cho cùng một kết quả, có thể dùng kết quả đó theo quy ước ví dụ, nhưng ghi được những quy tắc đã phù hợp.
6. Nếu không có quy tắc phù hợp, chưa có kết quả cho quyết định này; cần chủ tiếp nhận làm rõ, không tự kéo dài NT-BASE-v1.

Các số 10, 50, 100 không thể so với mức ưu tiên của quyết định chọn cấp hoặc của dự án khác. Bảng này là hồ sơ phân tích có ngữ nghĩa được nêu rõ, chưa phải bảng DMN chuẩn chỉ vì có cột ưu tiên.

### 6.3. Ngoại lệ ghi thành bản riêng

Một bản ghi rút gọn cho NT-HELP-v1:

```text
Ngoại lệ: NT-HELP-v1
Quy tắc nền liên quan: NT-BASE-v1; chồng lấn có chủ ý với NT-EMAIL-v1.
Mục đích: đáp ứng nhu cầu hỗ trợ thông báo đã được xác nhận trong thí điểm.
Phạm vi: BP-A, quyết định kênh chính NT-01, nhiệm vụ thông báo mới.
Điều kiện: đầu vào đầy đủ; cờ cần hỗ trợ đã xác nhận = đúng.
Phần thay: kênh thông báo chính = nhân viên hỗ trợ thông báo.
Phần giữ: tiền → chứng từ → cấp, quyền xem, trạng thái phiếu và người duyệt.
Ưu tiên: 100, số lớn thắng trong quyết định này.
Hiệu lực: [2027-01-10T00:00:00+07:00, 2027-01-15T00:00:00+07:00).
Mốc chọn: thời điểm tạo nhiệm vụ thông báo, không phải thời điểm thử gửi lại.
Nguồn/trạng thái: giả định đã được chủ chính sách xác nhận cho bài tập.
Dấu vết: đầu vào, bộ quy tắc/phiên bản, mốc, các dòng phù hợp, kết quả và lý do.
Hết hiệu lực: không tạo nhiệm vụ mới theo ngoại lệ này sau mốc kết thúc.
```

Để giải bài rõ, **bổ sung giả định vận hành**: nhiệm vụ đã được tạo hợp lệ tiếp tục có người chịu trách nhiệm theo ảnh chụp quyết định của nó; hết hiệu lực ngừng áp dụng cho nhiệm vụ mới, không tự hủy công việc hỗ trợ đang mở. Thay đổi người xử lý hoặc hủy một nhiệm vụ cần quy tắc khác, không suy từ ngày hết hạn.

### 6.4. Áp dụng theo thời gian và điều kiện

Các ca sau có đầu vào đầy đủ và thuộc BP-A, NT-01:

| Ca | Mốc tạo nhiệm vụ (`+07:00`) | Email đúng? | Hỗ trợ đúng? | Quy tắc phù hợp | Kết quả |
|---|---|---|---|---|---|
| N1 | 2027-01-04 12:00 | Đúng | Đúng | BASE | Trong ứng dụng; hai ngoại lệ chưa hiệu lực |
| N2 | 2027-01-05 00:00 | Đúng | Sai | BASE, EMAIL | Email; gồm mốc bắt đầu EMAIL |
| N3 | 2027-01-12 09:00 | Đúng | Đúng | BASE, EMAIL, HELP | Nhân viên hỗ trợ; 100 thắng 50 và 10 |
| N4 | 2027-01-15 00:00 | Đúng | Đúng | BASE, EMAIL | Email; HELP đã hết hiệu lực |
| N5 | 2027-01-20 00:00 | Đúng | Đúng | BASE | Trong ứng dụng; EMAIL cũng hết hiệu lực |
| N6 | 2027-02-01 00:00 | Sai | Sai | Không có | Chưa có quy tắc trong bộ minh họa cho mốc này |

N1 cho thấy ưu tiên 100 không làm một quy tắc chưa hiệu lực được áp dụng. N4 cho thấy ngoại lệ hết hạn không cần bị xóa khỏi lịch sử để ngừng áp dụng cho trường hợp mới. N6 cho thấy quy tắc nền của thí điểm cũng có giới hạn; không tự gia hạn vì tên là “mặc định”.

Nếu một nhiệm vụ ngày 12 có tiền phiếu 25 triệu đồng nhưng thiếu chứng từ, việc chọn kênh thông báo không cho phép chọn cấp giám đốc trước. Nội dung nghiệp vụ vẫn là trả bổ sung trước chọn cấp theo BR-02. Kênh chính hỗ trợ cách truyền đạt kết quả đó, không thay kết quả.

### 6.5. Xử lý chồng lấn và đồng mức

Giả sử có đề xuất NT-OTHER-v1 cùng phạm vi, hiệu lực ngày 12, mức 100 và kết quả “Email”, cũng khớp trường hợp N3.

- Nếu còn **dự thảo**, nó chưa phải ứng viên được áp dụng; không đưa vào bộ hiệu lực chỉ vì đã lưu một dòng.
- Nếu chưa được xác nhận quan hệ với HELP, cần làm rõ trước khi công nhận bộ quy tắc nhất quán.
- Nếu cả hai đều đủ trạng thái/hiệu lực theo hồ sơ và cùng khớp với mức cao nhất 100 nhưng kết quả khác, cơ chế ví dụ trả xung đột. Cần người có quyền xác nhận cách giải quyết; không tự đổi số ưu tiên.

Có thể giải quyết bằng sửa điều kiện để không chồng lấn, xác nhận một thứ tự kết quả, xác định phạm vi khác nhau hoặc rút đề xuất không phù hợp. Lựa chọn nào cần dựa trên ý định chính sách. “Quy tắc mới hơn thắng” không được ngầm bổ sung nếu bộ hiện tại chưa quy định.

Việc dừng xác định kênh thông báo do xung đột phải có chủ tiếp nhận và cách vận hành phù hợp. Không tự bỏ thông báo mà không theo dõi, không thay cấp duyệt để giải quyết một xung đột kênh.

## 7. Chọn phiên bản, không chỉ kiểm tra ngày

### 7.1. Mã quy tắc, phiên bản và bộ quy tắc có vai trò khác nhau

Một mã logic có thể có nhiều phiên bản theo thời gian. Bộ quy tắc chỉ ra những phiên bản được kết hợp để đưa ra một quyết định trong phạm vi.

| Nội dung | Mục đích |
|---|---|
| Mã quy tắc logic | Theo dõi cùng ý nghĩa nghiệp vụ qua các lần thay đổi |
| Mã phiên bản | Xác định đúng nội dung và điều kiện ở một lần ban hành |
| Mã bộ quy tắc/phiên bản bộ | Biết những dòng nào cùng được dùng và cơ chế ưu tiên nào áp dụng |
| Nguồn quyết định và trạng thái | Biết nội dung đã được xác nhận/cho phép áp dụng hay vẫn dự thảo |
| Khoảng hiệu lực | Biết khoảng nghiệp vụ phiên bản đó được dùng |
| Thời gian ghi nhận/thay đổi | Giải thích tại thời điểm trước đã biết/lưu nội dung gì |

Có phiên bản v2 không tự làm v1 hết hiệu lực ở mọi thời điểm. v2 có thể hiệu lực tương lai, khác phạm vi hoặc chỉ là dự thảo. Một ô “active = true” chung chung khó giải thích cho nhiều phạm vi và các quyết định quá khứ.

### 7.2. Kiểm tra khoảng giao nhau và khoảng trống

Giả sử NT-BASE-v1 hết ở `2027-02-01T00:00:00+07:00`, bản kế tiếp dự kiến bắt đầu đúng mốc đó. Theo quy ước `[từ, đến)`, không có một thời điểm cả hai cùng hiệu lực và không có khe hở **nếu cùng phạm vi, trạng thái và quan hệ kế tiếp đã được xác nhận**.

Nếu bản sau bắt đầu ngày 2, có khoảng trống từ đầu ngày 1 đến đầu ngày 2. Nếu bắt đầu ngày 31 tháng 1, có khoảng chồng lấn ngày cuối tháng. Chồng lấn không tự sai nếu hai bản thực sự khác phạm vi hoặc có cơ chế hợp lệ, nhưng cần được giải thích. Với hai phiên bản loại trừ nhau của cùng quy tắc/phạm vi, cần sửa hoặc chốt cách áp dụng, không để công cụ chọn ngẫu nhiên.

Ngày kết thúc phải sau ngày bắt đầu nếu dùng khoảng không rỗng như ví dụ. Một dòng từ ngày 15 đến ngày 10 là sai dữ liệu khoảng, không phải ngoại lệ có ưu tiên đặc biệt.

### 7.3. Thời gian ghi nhận không phải hiệu lực nghiệp vụ

Ví dụ **giả định**: ngoại lệ HELP được xác nhận ngày 2026-12-20, ghi vào danh mục ngày 2026-12-21 và cơ chế thực thi sẵn sàng ngày 2026-12-28; hiệu lực nghiệp vụ vẫn từ 2027-01-10 đến trước 2027-01-15. Nhiệm vụ ngày 4 tháng 1 không dùng HELP chỉ vì nó đã được triển khai.

Ví dụ khác: ngày 12 tháng 1 tổ chức mới nhận một quyết định có nội dung hiệu lực từ ngày 10. Cần giữ riêng hai sự thật:

- Quyết định mô tả hiệu lực nghiệp vụ từ ngày 10 theo nguồn đó.
- Hệ thống/tổ chức ghi nhận được nội dung vào ngày 12 theo bằng chứng đang có.

Chưa thể tự suy phải sửa mọi kết quả ngày 10–11. Cần xác minh nguồn quyền, quy tắc xử lý hồi tố, phạm vi ảnh hưởng và cách ghi quyết định hiệu chỉnh. Không sửa ngày ghi nhận thành ngày 10 để làm mất dấu thông tin đã đến muộn.

### 7.4. Hai câu hỏi lịch sử khác nhau

Khi đối soát, có thể cần trả lời:

1. Với mốc nghiệp vụ ngày 11, theo nội dung chính sách đã được xác nhận về hiệu lực, kết quả mục tiêu là gì?
2. Khi quyết định thực tế diễn ra ngày 11, hệ thống biết và dùng bộ quy tắc nào, đầu vào nào?

Hai câu hỏi có thể có câu trả lời khác khi có ghi nhận muộn hoặc sửa lỗi. Giữ được cả hai giúp giải thích sự việc, nhưng không tự kết luận có vi phạm hay ai chịu trách nhiệm trước khi xem đầy đủ nguồn và phạm vi.

Không dùng một trường “ngày cập nhật” để thay mọi mốc. Cũng không giả định chỉ cần lưu lịch sử kỹ thuật là đủ xác định chính sách hồi tố; đó là quyết định nghiệp vụ riêng.

## 8. Phiếu đang xử lý dở, nộp lại và gửi trùng

### 8.1. Cần quyết định chuyển tiếp riêng

Khi quy tắc thay đổi, BA cần nêu rõ cách xử lý cho ít nhất:

| Trạng thái | Câu hỏi cần xác nhận |
|---|---|
| Phiếu mới | Mốc nào chọn phiên bản và dữ liệu nào được dùng? |
| Phiếu đang bổ sung | Nộp lại cùng phiên bản hay có dữ liệu mới; có tái kiểm tra không? |
| Phiếu đã chọn cấp, đang chờ | Có giữ quyết định cũ hay tái đánh giá; ai có quyền quyết định chuyển? |
| Phiếu đã có kết quả | Có cần đối soát hoặc hiệu chỉnh; giữ lịch sử ra sao? |
| Thông điệp gửi lại | Là lần truyền lại cùng yêu cầu hay một hành động nghiệp vụ mới? |
| Yêu cầu tới muộn | Mốc nghiệp vụ hay mốc nhận được áp dụng; nguồn thời gian đáng tin nào? |

Bài không tự thêm một quy tắc chuyển tiếp chung cho mọi trạng thái. Với ví dụ thông báo, mốc tạo nhiệm vụ và cách giữ nhiệm vụ đang mở đã được giả định rõ. Với phiếu duyệt, vẫn cần chính sách tương ứng nếu phạm vi có thay đổi; không dùng ngày chạy lại để âm thầm đổi lịch sử.

### 8.2. Gửi lại không mặc nhiên là quyết định mới

Trong ví dụ giả định, nhiệm vụ thông báo được tạo lúc `2027-01-14T23:59:00+07:00`, cả email và hỗ trợ đều đúng, nên dùng HELP. Bản gửi lại cùng nhiệm vụ đến lúc `2027-01-15T00:01:00+07:00` không tự làm nhiệm vụ thành kết quả EMAIL.

Theo giả định đã nêu, lần truyền lại giữ mã nhiệm vụ, mốc tạo và ảnh chụp quyết định; không tạo nhiệm vụ hỗ trợ thứ hai hoặc đổi kết quả chỉ vì đồng hồ đã qua mốc. Nếu là nhiệm vụ mới thật sự lúc 00:01 với cùng cờ và đầy đủ đầu vào, HELP đã hết, kết quả sẽ là EMAIL. Cần có cách phân biệt hai trường hợp bằng mã, ý định và nội dung đã chốt.

Không gộp mọi thông báo cùng phiếu hoặc cùng nội dung. Hai nhiệm vụ nghiệp vụ độc lập có thể có nội dung giống nhau. Cùng mã nhưng nội dung khác là xung đột cần đối chiếu, không tự coi là bản trùng giống hệt.

### 8.3. Thu hồi, kết thúc và sửa lỗi không giống nhau

- **Hết hiệu lực đúng kế hoạch:** quy tắc không áp dụng cho các mốc mới ngoài khoảng; lịch sử vẫn cần giữ.
- **Thu hồi trước hạn:** cần nguồn và mốc thu hồi, phạm vi công việc đã tạo/đang mở và cách xử lý được xác nhận.
- **Sửa lỗi diễn đạt/cấu hình:** cần phân biệt nội dung chính sách đúng với thực thi sai; ghi phiên bản và phạm vi ảnh hưởng.
- **Thay chính sách:** cần quyết định nội dung và chuyển tiếp, không gọi là sửa lỗi để tránh việc xác nhận thay đổi.

Tạm dừng cơ chế thực thi cũng chưa tự thu hồi chính sách. Nếu chính sách vẫn hiệu lực nhưng công cụ chưa sẵn sàng, cần phương án vận hành được xác nhận; không tự dịch hiệu lực để khớp ngày triển khai.

## 9. Dấu vết cần có để giải thích một lần áp dụng

Một hồ sơ quyết định đề xuất nên cho biết:

```text
Mã đối tượng và mã lần quyết định/nhiệm vụ:
Phiên bản đầu vào và nguồn các điều kiện:
Mốc nghiệp vụ chọn hiệu lực + múi giờ:
Thời điểm xử lý/ghi nhận thực tế:
Bộ quy tắc và các phiên bản đã dùng:
Những quy tắc phù hợp; quy tắc bị loại do điều kiện/hiệu lực/trạng thái:
Cơ chế ưu tiên hoặc cách kết hợp:
Kết quả, ngoại lệ áp dụng và lý do:
Trường hợp không có kết quả/xung đột và chủ tiếp nhận:
Các lần sửa, đánh giá lại hoặc gửi lại và liên kết với lần trước:
```

Không phải mọi hệ thống đều phải lưu nguyên mọi dữ liệu vào cùng một nhật ký. Có thể liên kết tới nguồn được quản lý, nhưng phải đủ để giải thích và có quyền truy cập phù hợp. Xác định mục đích, người sử dụng và yêu cầu lưu giữ trước khi bổ sung dữ liệu.

Chỉ giữ kết quả hiện tại không giải thích vì sao quyết định cũ dùng một ngoại lệ đã hết hiệu lực. Chỉ giữ mã quy tắc mà không biết phiên bản cũng có thể dẫn người xem tới nội dung mới khác lúc áp dụng. Dấu vết đúng giúp phân biệt thực thi đúng chính sách cũ, lỗi ở thực thi và việc cần hiệu chỉnh theo quyết định mới.

## 10. Kiểm chứng ngoại lệ, ưu tiên và hiệu lực như một bộ

### 10.1. Lập ma trận thay vì chỉ thử từng dòng riêng

Mỗi quy tắc có thể đúng khi thử riêng nhưng bộ kết hợp vẫn sai. Ví dụ BASE và HELP đều trả đúng kênh khi chạy độc lập, nhưng khi cùng phù hợp thì phần mềm lấy dòng BASE trước mặc dù cơ chế đã xác nhận là số lớn thắng.

Một tập ca đề xuất:

| Nhóm ca | Câu hỏi cần kiểm chứng |
|---|---|
| Bình thường | Khi không có ngoại lệ phù hợp và bộ nền còn hiệu lực, kết quả nền có được dùng không? |
| Một ngoại lệ | Đúng điều kiện và còn hiệu lực thì chỉ phần được phép thay có đổi không? |
| Nhiều ngoại lệ | Cùng phù hợp thì cơ chế ưu tiên/kết hợp cho kết quả nào? |
| Đồng mức khác kết quả | Có phát hiện xung đột thay vì chọn ngầm không? |
| Trước/sau hiệu lực | Quy tắc chưa bắt đầu hoặc đã hết có bị loại không? |
| Đúng mốc | Bắt đầu được gồm, kết thúc bị loại theo quy ước đã chốt không? |
| Khác phạm vi | Quy tắc BP-A có bị áp sang BP-B không? |
| Thiếu điều kiện | Chưa biết cờ hoặc mốc có bị biến thành giá trị mặc định không? |
| Dự thảo/thu hồi | Có lọc đúng trạng thái và quyết định thu hồi có hiệu lực không? |
| Khoảng trống phiên bản | Không có ứng viên được ghi đúng là chưa có kết quả, có chủ tiếp nhận không? |
| Gửi lại/đánh giá lại | Cùng yêu cầu được phân biệt với quyết định mới và giữ dấu vết không? |
| Quy tắc nền bắt buộc | Ngoại lệ thông báo có vô tình bỏ điều kiện tiền/chứng từ/cấp không? |

Các kết quả mong đợi phải có cơ sở từ quy tắc đã xác nhận trong phạm vi bài hoặc nhãn giả định. Không dùng người kiểm thử tự đoán để hoàn thiện một chính sách còn trống.

### 10.2. Tách bốn loại chưa có kết quả

| Tình huống | Vì sao chưa có kết quả hợp lệ? | Việc cần làm rõ |
|---|---|---|
| Thiếu đầu vào | Chưa biết điều kiện hoặc mốc | Nguồn dữ liệu và cách xác minh |
| Không có ứng viên | Đã biết đầu vào nhưng không có quy tắc còn hiệu lực/phù hợp | Phạm vi, bộ quy tắc hoặc chính sách cho khoảng trống |
| Xung đột | Nhiều kết quả không thể phân định theo cơ chế đã chốt | Quyền và quyết định giải quyết mâu thuẫn |
| Thực thi chưa rõ | Chưa biết hành động đã có tác động hay chưa | Tra cứu/đối soát bằng mã và dấu vết trước khi hành động tiếp |

Không gom chúng thành một giá trị “không” rồi thực hiện cùng một hành vi. Chưa chọn được kênh không đồng nghĩa phiếu bị từ chối. Mất phản hồi không đồng nghĩa chưa gửi. Không có quy tắc tại ngày 1 tháng 2 trong bộ thí điểm không tự cho phép kéo dài ngoại lệ thêm một tháng.

Cần có chủ nhận, thông tin và quyền cho những trường hợp cần can thiệp. “Chuyển thủ công” mà không có người tiếp nhận và đầu ra cần có chưa giải quyết được vấn đề.

### 10.3. Kiểm tra ngoài phần bị thay

Ngoài xác nhận kênh HELP thắng EMAIL trong N3, cần giữ đúng những điều không thay:

- Phiếu tiền 0, âm hoặc phần lẻ vẫn xử lý tiền trước, không chọn cấp.
- Phiếu tiền hợp lệ nhưng thiếu chứng từ vẫn trả bổ sung trước chọn cấp.
- Phiếu đủ điều kiện 19.999.999 đồng vẫn trưởng bộ phận, đúng 20.000.000 đồng vẫn giám đốc.
- Nhân viên hỗ trợ không tự có quyền duyệt hoặc xem nội dung ngoài phạm vi.
- Hết hiệu lực ngoại lệ không làm mất chủ của nhiệm vụ đang mở theo giả định chuyển tiếp đã chốt.

Đây là cách chứng minh phạm vi ngoại lệ đúng với ý định. Một kết quả kênh đúng mà luồng nghiệp vụ bị thay ngoài phạm vi vẫn không đáp ứng bộ quy tắc.

## 11. Quản lý việc xác nhận và thay đổi

### 11.1. Phân biệt trạng thái nội dung và điều kiện hiệu lực

Một vòng đời hồ sơ đề xuất có thể gồm dự thảo, đã xác nhận, dự kiến hiệu lực, đang được áp dụng trong phạm vi, hết hiệu lực hoặc đã thu hồi. Tên trạng thái tùy tổ chức; cần định nghĩa rõ.

Không chỉ nhìn một nhãn để kết luận. “Đã xác nhận” có thể còn hiệu lực tương lai. “Đã triển khai” chưa chắc được phép áp dụng cho mọi thời điểm. “Hết hiệu lực” vẫn cần trong lịch sử. Một quy tắc được xác nhận riêng chưa bảo đảm bộ kết hợp không có xung đột.

Nên xem xét cùng nhau:

```text
Đúng phạm vi
+ Trạng thái và nguồn quyền cho phép áp dụng
+ Đúng khoảng hiệu lực theo mốc nghiệp vụ
+ Đủ điều kiện đầu vào
+ Cơ chế giải quyết nhiều quy tắc phù hợp
→ Kết quả có thể giải thích trong phạm vi.
```

Đây là cấu trúc phân tích, không phải biểu thức chạy trực tiếp của mọi công cụ. Cần cơ chế kỹ thuật thực thi và bằng chứng phù hợp.

### 11.2. Người xác nhận phải đúng nội dung

| Nội dung | Vai trò cần tham gia/xác nhận đề xuất |
|---|---|
| Ngoại lệ được phép thay gì và trong phạm vi nào | Chủ chính sách/người có thẩm quyền nghiệp vụ |
| Quan hệ ưu tiên, chồng lấn, điều kiện chuyển tiếp | Người có quyền quyết định chính sách cùng chủ quy trình liên quan |
| Cách nhận diện điều kiện và nhu cầu sử dụng | Chuyên gia nghiệp vụ, đại diện người sử dụng/vận hành |
| Mốc, nguồn và chất lượng thời gian/dữ liệu | Chủ dữ liệu cùng nghiệp vụ và kỹ thuật |
| Cơ chế chọn phiên bản, gửi lại, lưu lịch sử | Nhóm triển khai, chủ hệ thống và vận hành theo nhiệm vụ |
| Phân quyền, nội dung thông báo và dữ liệu được truy cập | Chủ dữ liệu và vai trò kiểm soát liên quan |
| Bằng chứng đo và diễn giải kết quả | Chủ chỉ số, chủ quy trình và người phân tích dữ liệu |

BA ghi nhận, diễn đạt và giữ liên kết; không tự cấp quyền ngoại lệ vì quy tắc đang khó triển khai. Quyền duyệt phiếu từ 20 triệu không tự là quyền thay chính sách thông báo, miễn chứng từ hoặc chấp nhận mọi rủi ro của quy trình.

### 11.3. Khi thay một ngoại lệ, rà những phần phụ thuộc

Thay NT-HELP từ ưu tiên 100 xuống 40 sẽ làm trường hợp cả EMAIL và HELP cùng đúng chuyển từ hỗ trợ sang email trong khoảng chồng lấn. Thay ngày kết thúc HELP từ ngày 15 sang ngày 20 sẽ ảnh hưởng các nhiệm vụ mới trong khoảng thêm, không chỉ thay một nhãn ngày.

Cần rà:

- Quy tắc nền, các ngoại lệ cùng thuộc tính và các điều kiện chồng lấn.
- Bộ quy tắc/phiên bản nào phải cập nhật cùng nhau.
- Ca kiểm chứng tại mốc cũ/mới, trường hợp nhiều ngoại lệ và khoảng trống.
- Nhiệm vụ đang mở, gửi lại, nguồn dữ liệu và cách giải thích lịch sử.
- Hướng dẫn người vận hành, quyền và công suất cần có.
- Báo cáo và cách phân đoạn theo phiên bản nếu dùng để so sánh kết quả.

Thay mức ưu tiên là thay nghĩa quyết định khi nhiều quy tắc khớp, không chỉ là sắp xếp cho dễ nhìn. Thay mốc chọn từ “lúc tạo nhiệm vụ” sang “lúc gửi” cũng có thể đổi kết quả khi xử lý trễ; cần được xem như thay chính sách và kiểm tra chuyển tiếp.

## 12. Đo chờ và sai cấp mà không che ngoại lệ

Dữ kiện yêu cầu đo chờ và sai cấp. Các công thức sau là **đề xuất định nghĩa**, cần xác nhận lịch tính, múi giờ, mã lượt, kỳ và nguồn sự kiện:

```text
Chờ của lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Nếu một phiếu có ngoại lệ về thông báo, cấp đúng vẫn theo BR-03/04 trong tình huống này. Không loại nó khỏi mẫu số chỉ vì nó có ngoại lệ kênh hoặc cần nhân viên hỗ trợ, trừ khi phạm vi phép đo đã được xác nhận có cơ sở riêng và được báo rõ.

Ví dụ bốn phiếu đủ điều kiện định tuyến lần đầu có một phiếu đúng 20 triệu chọn trưởng bộ phận: tỷ lệ là 25% trên tập đó. Sau sửa về giám đốc vẫn giữ sai cấp lần đầu. Một phiếu thiếu chứng từ vẫn bị chọn cấp là vi phạm điều kiện đầu vào báo riêng; không đưa vào mẫu số đủ điều kiện theo định nghĩa này. Mẫu số 0 thì chưa đánh giá được, không tự ghi 0%.

Ví dụ thời gian lịch cùng ngày/múi giờ: vào hàng chờ 09:00, bắt đầu 09:30 thì chờ 30 phút. Vào 09:10 nhưng chưa bắt đầu lúc 12:00 thì tuổi chờ 170 phút; không có chờ đã kết thúc và không ghi 0. Giờ quyết định cuối không thay mốc bắt đầu xử lý.

Nếu so các giai đoạn trước/sau thay ngoại lệ, cần biết bộ quy tắc, phạm vi, cơ cấu phiếu, nguồn lực và cách tính có tương thích không. Một mức chờ tăng có thể đi cùng thay đổi số người cần hỗ trợ; chưa đủ để kết luận ngoại lệ gây chậm nếu chưa phân tích bằng chứng. Không chỉ nhìn phiếu đã hoàn tất và bỏ công việc còn mở.

Nếu sau này có thay chính sách cấp được xác nhận ngoài phạm vi bài, phép đối chiếu cần dùng cấp đúng theo phiên bản áp dụng cho từng lần, thay vì áp quy tắc hiện tại cho mọi lịch sử. Trong bài này, ngưỡng và thứ tự bắt buộc không thay đổi; câu hỏi phiên bản được minh họa ở kênh thông báo.

## 13. Bộ hồ sơ BA có thể chuyển cho bước đặc tả

Một bộ đầu ra gọn có thể gồm:

1. Quy tắc nền, từ điển thuật ngữ và những điều kiện không bị ngoại lệ thay.
2. Danh mục ngoại lệ với điều kiện, phạm vi, nguồn và thuộc tính bị thay.
3. Cơ chế ưu tiên/kết hợp, định nghĩa số hoặc thứ tự, cách xử lý đồng mức/xung đột.
4. Danh mục phiên bản, trạng thái, hiệu lực, mốc chọn và múi giờ.
5. Quy tắc chuyển tiếp, gửi lại, thu hồi và cách giải thích dữ liệu quá khứ.
6. Ca kiểm chứng theo ma trận cùng kết quả mong đợi có nguồn.
7. Dấu vết quyết định cần giữ, vai trò tiếp nhận điểm chưa rõ và vấn đề còn mở.

Mẫu kết hợp cho một quy tắc:

```text
Mã logic / phiên bản / bộ quy tắc:
Phát biểu, mục đích, nhóm quyết định/thuộc tính:
Quy tắc nền và phần bị thay/bổ sung:
Điều kiện, dữ liệu cần, phạm vi và phần vẫn giữ:
Cơ chế ưu tiên, mức, hướng so sánh và phạm vi so sánh:
Cách xử lý chồng lấn, đồng mức và không có ứng viên:
Nguồn, người có quyền, trạng thái và ngày xác nhận:
Hiệu lực từ/đến, ranh giới, múi giờ, mốc nghiệp vụ chọn:
Thời gian ghi nhận và triển khai:
Chuyển tiếp, gửi lại, thu hồi/hiệu chỉnh:
Dấu vết, ca kiểm chứng và nội dung chờ xác nhận:
```

Không cần điền giả mọi trường để trông đầy đủ. Một ô chưa xác định phải đi kèm câu hỏi, vai trò cần xác nhận và ảnh hưởng. “Chưa rõ ai có quyền” hoặc “chưa chốt mốc áp dụng” có thể chặn việc công nhận bộ quy tắc sẵn sàng, dù câu điều kiện đã viết xong.

## 14. Bài tập thực hành

Làm bài trước khi đọc phần tự đối chiếu. Dữ kiện ngày, mức ưu tiên và kênh bên dưới đều thuộc ví dụ giả định của bài.

### Bài 1 — Nhận diện ngoại lệ có nguồn và điều bị suy rộng

Có bốn phát biểu:

1. “Phiếu gấp được chọn cấp trước khi bổ sung chứng từ.”
2. “Quy tắc HELP chỉ thay kênh thông báo chính khi nhu cầu hỗ trợ đã xác nhận; tiền, chứng từ và cấp vẫn giữ.”
3. “Không tìm thấy người nhận đúng cấp là một trường hợp chưa phân công, cần chủ tiếp nhận theo cơ chế được xác nhận.”
4. “Người vận hành từng hạ cấp một lần nên đó là ngoại lệ chung từ nay.”

Yêu cầu:

- Nêu phát biểu nào mô tả ngoại lệ giả định được xác định rõ, phát biểu nào là vấn đề/cách xử lý hoặc đề nghị không có cơ sở.
- Giải thích vì sao thêm mức ưu tiên 999 không làm phát biểu 1 phù hợp dữ kiện bắt buộc.
- Nêu ít nhất bốn thông tin cần có trước khi một ngoại lệ được công nhận đủ rõ để đặc tả.

### Bài 2 — Giải bộ quy tắc theo ưu tiên và thời gian

Dùng bộ NT-01 của bài, chỉ áp dụng BP-A, đầu vào đầy đủ và quy tắc có trạng thái được phép áp dụng. Tất cả mốc dùng `+07:00`, khoảng `[từ, đến)`:

- BASE: trong ứng dụng, ưu tiên 10, từ 2027-01-01 00:00 đến 2027-02-01 00:00.
- EMAIL: khi cờ email đúng, kênh email, ưu tiên 50, từ 2027-01-05 00:00 đến 2027-01-20 00:00.
- HELP: khi cờ hỗ trợ đúng, nhân viên hỗ trợ thông báo, ưu tiên 100, từ 2027-01-10 00:00 đến 2027-01-15 00:00.

Số lớn hơn thắng trong cùng quyết định, chỉ so các quy tắc còn hiệu lực và phù hợp. Cùng mức cao nhất khác kết quả là xung đột; không có dòng phù hợp là chưa có kết quả.

Xác định các quy tắc phù hợp và kết quả cho:

| Ca | Mốc tạo nhiệm vụ | Email | Hỗ trợ |
|---|---|---|---|
| A | 2027-01-09 23:59 | Đúng | Đúng |
| B | 2027-01-10 00:00 | Đúng | Đúng |
| C | 2027-01-15 00:00 | Đúng | Đúng |
| D | 2027-01-20 00:00 | Đúng | Sai |
| E | 2027-02-01 00:00 | Sai | Sai |

Nếu có quy tắc mới cùng phù hợp ở B, ưu tiên 100, kết quả email, hãy phân biệt khi nó còn dự thảo và khi nó đủ trạng thái/hiệu lực. Nếu cờ hỗ trợ chưa rõ, có được tự đổi thành sai để chọn EMAIL không?

### Bài 3 — Thời điểm ghi nhận, gửi lại và công việc đang mở

Giả định:

- Mốc chọn kênh là lúc tạo nhiệm vụ thông báo.
- Nhiệm vụ đã tạo tiếp tục theo ảnh chụp quyết định; hết hạn ngừng áp dụng cho nhiệm vụ mới, không tự hủy nhiệm vụ đang mở.
- Một nhiệm vụ BP-A tạo lúc 2027-01-14 23:59 `+07:00`, hai cờ đều đúng và đã chọn HELP.
- Bản gửi lại cùng mã, cùng nội dung của nhiệm vụ đến lúc 2027-01-15 00:01 `+07:00`.

Yêu cầu:

1. Bản gửi lại có tự đổi kết quả thành EMAIL hay tạo nhiệm vụ hỗ trợ mới không? Một nhiệm vụ mới thật sự lúc 00:01 có kết quả nào?
2. Ngày 15 còn nhiệm vụ hỗ trợ chưa xong, có tự mất chủ vì HELP hết hiệu lực không?
3. Nếu ngày 12 mới ghi nhận một văn bản nói hiệu lực từ ngày 10, cần giữ riêng hai mốc nào và có được tự sửa mọi quyết định ngày 10–11 không?
4. Nêu bốn trường dấu vết giúp giải thích nhiệm vụ đã chọn HELP sau khi ngoại lệ hết hạn.

### Bài 4 — Ngoại lệ không đổi phép đo và quy tắc nền

Một tập có bốn phiếu hợp lệ, đủ chứng từ định tuyến lần đầu, trong đó hai phiếu dùng HELP về thông báo. Một trong bốn phiếu đúng 20 triệu đồng bị chọn trưởng bộ phận rồi sửa về giám đốc. Có thêm một phiếu thiếu chứng từ vẫn được chọn cấp; người vận hành gọi đó là “ngoại lệ gấp”.

Có lượt Q1 vào hàng chờ 08:00, bắt đầu 08:30; Q2 vào 08:10, chưa bắt đầu ở mốc 11:00, cùng ngày/múi giờ, theo thời gian lịch.

Yêu cầu:

- Tính sai cấp lần đầu theo định nghĩa bài. Hai phiếu dùng HELP có bị loại khỏi tập đủ điều kiện chỉ vì ngoại lệ kênh không?
- Xác định cách báo phiếu thiếu chứng từ đã bị chọn cấp.
- Tính chờ Q1 và tuổi chờ Q2, giải thích vì sao chờ hoàn tất Q2 không bằng 0.
- Báo cáo ghi “quy tắc hiện tại đã sửa nên mọi lịch sử đúng”. Cần thêm thông tin gì để đối chiếu trung thực?

## 15. Gợi ý tự đối chiếu

### Bài 1

Phát biểu 2 là mô tả ngoại lệ trong ví dụ giả định, có thuộc tính bị thay và điều giữ lại. Nó vẫn cần các trường điều kiện, nguồn, hiệu lực và quan hệ ưu tiên như hồ sơ bài đã nêu. Phát biểu 3 mô tả trạng thái chưa phân công và yêu cầu tiếp nhận, chưa phải quyền miễn hoặc hạ cấp.

Phát biểu 1 mâu thuẫn quy tắc tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp. Phát biểu 4 lấy một hành vi xảy ra làm nguồn chính sách mà chưa có căn cứ quyền/phạm vi; cần ghi sự việc để đối chiếu, không tự tạo ngoại lệ chung.

Ưu tiên 999 chỉ có nghĩa nếu có cơ chế và phạm vi so sánh được xác nhận; nó không tạo quyền thay điều kiện bắt buộc. Một phương án vẫn vi phạm BR-02 dù được đặt ở đầu bảng hoặc có ngày hiệu lực mới.

Thông tin cần gồm quy tắc gốc, điều kiện/phạm vi, bằng chứng nhận diện, phần thay/kết quả, phần giữ, nguồn/quyền, ưu tiên/chồng lấn, hiệu lực/mốc chọn và cách xử lý đang dở. Không cần chỉ đúng bốn trường, nhưng phải đủ để áp dụng nhất quán.

### Bài 2

| Ca | Các quy tắc phù hợp | Kết quả |
|---|---|---|
| A | BASE, EMAIL | Email; HELP chưa bắt đầu |
| B | BASE, EMAIL, HELP | Nhân viên hỗ trợ; HELP bắt đầu đúng mốc và mức 100 cao nhất |
| C | BASE, EMAIL | Email; đúng mốc kết thúc HELP bị loại |
| D | BASE | Trong ứng dụng; đúng mốc kết thúc EMAIL bị loại |
| E | Không có | Chưa có kết quả trong bộ thí điểm; không tự gia hạn BASE |

Quy tắc mới còn dự thảo không được đưa vào ứng viên áp dụng. Khi nó đủ trạng thái/hiệu lực, cùng khớp và có mức 100 nhưng đầu ra email khác HELP, đây là xung đột theo cơ chế đã cho; cần quyết định chính sách, không chọn dòng đầu.

Cờ hỗ trợ chưa rõ làm thiếu đầu vào theo quy ước bộ ví dụ, không được tự đổi thành sai để rơi vào EMAIL. Cần làm rõ dữ liệu/cơ chế xử lý chưa xác định. Câu trả lời này chỉ thuộc bộ giả định đã nêu, không khẳng định mọi quyết định trên mọi hệ thống phải dừng theo cùng cách.

### Bài 3

Bản gửi lại cùng nhiệm vụ không tự đổi phiên bản/kết quả và không tạo thêm nhiệm vụ hỗ trợ. Mốc dùng là lúc tạo ban đầu theo giả định; cần giữ mã và dấu vết. Một nhiệm vụ mới thật sự lúc 00:01, đủ đầu vào và hai cờ đúng, sẽ dùng EMAIL vì HELP đã hết nhưng EMAIL còn hiệu lực.

Nhiệm vụ hỗ trợ đang mở vẫn có chủ trách nhiệm theo giả định chuyển tiếp. Hết hiệu lực ngừng tạo mới theo ngoại lệ, không tự hủy công việc cũ hoặc xóa chủ nhận.

Cần giữ hiệu lực nghiệp vụ từ ngày 10 và thời gian thực tế ghi nhận ngày 12. Không tự sửa mọi quyết định cũ; phải xác minh nguồn, quyền, chính sách hồi tố/chuyển tiếp, phạm vi ảnh hưởng và cách hiệu chỉnh có dấu vết.

Dấu vết có thể gồm mã nhiệm vụ/lần quyết định, mốc tạo với múi giờ, phiên bản hai cờ đầu vào, bộ/phiên bản quy tắc đã dùng, các dòng phù hợp, mức ưu tiên, kết quả và liên kết lần gửi lại. Chỉ mã HELP không đủ nếu nội dung của mã có thể được sửa thành phiên bản mới.

### Bài 4

Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%` trên tập bốn phiếu đủ điều kiện. HELP chỉ đổi kênh thông báo nên hai phiếu đó không tự bị loại khỏi mẫu số. Sửa cấp sau không xóa kết quả sai lần đầu.

Phiếu thiếu chứng từ bị chọn cấp là một vi phạm điều kiện đầu vào báo riêng; “ngoại lệ gấp” chưa có cơ sở và trái dữ kiện. Không đưa nó vào mẫu số phiếu đủ điều kiện theo định nghĩa để làm tỷ lệ nhỏ đi.

Q1 chờ 30 phút; Q2 còn mở, tuổi chờ 170 phút tại 11:00. Q2 chưa có mốc bắt đầu nên chưa có chờ đã kết thúc; ghi 0 sẽ sai nghĩa và có thể làm báo cáo đẹp giả.

Cần cấp thực tế lần đầu, đầu vào/phiên bản lúc đó, quy tắc có hiệu lực và mốc áp dụng, lịch sử sửa và phạm vi phép đo. Quy tắc hiện tại đúng không tự làm mọi lần thực thi trước đúng; giữ bằng chứng để giải thích thay vì ghi đè lịch sử.

## 16. Các lỗi cần tránh khi ghi nhận

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| “Trường hợp đặc biệt” không có điều kiện | Mỗi người áp dụng khác nhau | Ghi điều kiện, bằng chứng, phạm vi và nguồn |
| Ngoại lệ xóa cả quy tắc nền | Bỏ điều kiện ngoài ý định | Nêu thuộc tính bị thay và phần vẫn giữ |
| Nhầm ưu tiên với thứ tự kiểm tra/hàng chờ | Phiếu gấp được bỏ chứng từ | Tách nghĩa, giữ điều kiện tiên quyết |
| Mức ưu tiên không có hướng/phạm vi | Công cụ chọn kết quả khác tài liệu | Ghi số lớn/nhỏ, quyết định áp dụng và cách xử lý đồng mức |
| Chọn dòng đầu che mâu thuẫn | Tài liệu có vẻ chạy được nhưng sai chính sách | Sửa điều kiện hoặc xác nhận cơ chế chọn có nguồn |
| Dùng ngày ghi nhận làm ngày hiệu lực | Áp sớm/muộn hoặc sai lịch sử | Giữ riêng các mốc và chọn mốc nghiệp vụ rõ |
| Hết hiệu lực là xóa mọi công việc | Nhiệm vụ đang mở mất chủ | Ghi chuyển tiếp và trách nhiệm |
| Gửi lại là lấy quy tắc mới nhất | Cùng yêu cầu đổi kết quả hoặc tạo tác động trùng | Giữ nhận diện và ngữ cảnh quyết định theo chính sách đã chốt |
| Mặc định được kéo dài vô hạn | Áp quy tắc ngoài thời hạn | Kiểm tra khoảng và xử lý không có ứng viên |
| Lấy quy tắc hiện tại sửa lịch sử ngầm | Mất căn cứ đối chiếu sai cấp | Giữ phiên bản, kết quả lần đầu và dấu vết hiệu chỉnh |

Một bản ghi đầy đủ cần trả lời được ba điều cho mỗi trường hợp: ngoại lệ có thật sự áp dụng không, khi nhiều quy tắc phù hợp thì kết quả được chọn theo cơ chế nào và mốc nào quyết định phiên bản hiệu lực. Cùng với nguồn và dấu vết, ba câu trả lời đó giúp nhóm thiết kế, vận hành và đối chiếu theo cùng một cách hiểu.
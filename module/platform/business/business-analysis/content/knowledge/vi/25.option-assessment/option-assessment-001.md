# Xây dựng tiêu chí đánh giá gắn với mục tiêu và ràng buộc

Một bảng so sánh chỉ có ích khi các tiêu chí giải thích được vì sao một phương án đáp ứng nhu cầu tốt hơn phương án khác. Những nhãn như “hiện đại”, “mạnh”, “thân thiện” hoặc “rẻ” chưa đủ để ra quyết định: chúng thiếu đối tượng, cách quan sát và liên kết với kết quả cần đạt.

Trong Business Analysis, xây dựng tiêu chí là bước chuyển mục tiêu, quy tắc nghiệp vụ và ràng buộc thành những câu hỏi có thể kiểm chứng. BA cần làm rõ điều gì bắt buộc phải đáp ứng, điều gì có thể đánh đổi, bằng chứng nào đủ để kết luận và phần nào còn chưa được xác nhận. Điểm số chỉ có ý nghĩa sau khi những điều này đã rõ.

Bài học sử dụng quy trình duyệt phiếu giả lập làm ví dụ chính. Các mã tiêu chí, mẫu hồ sơ, phương án và dữ liệu thực hành bổ sung đều phục vụ học tập. Chúng không khẳng định cấu hình hệ thống, SLA, danh sách chứng từ, quyền phê duyệt mới hoặc mục tiêu định lượng của một tổ chức.

## 1. Tiêu chí phải trả lời một câu hỏi có ích cho quyết định

Tiêu chí đánh giá là một khía cạnh được định nghĩa đủ rõ để xem xét phương án theo cùng căn cứ. Mỗi tiêu chí nên cho biết:

- Nó gắn với mục tiêu, quy tắc hoặc ràng buộc nào.
- Đối tượng và phạm vi được đánh giá.
- Điều gì được quan sát hoặc đo.
- Chiều mong muốn hoặc điều kiện phải đáp ứng.
- Nguồn bằng chứng và mức độ đã xác minh.
- Cách diễn giải kết quả, kể cả khi chưa đủ dữ liệu.

Ví dụ, “đúng cấp” cần được cụ thể hóa thành câu hỏi: với phiếu có số tiền nguyên dương, đủ chứng từ, cấp thực tế được giao lần đầu có đúng quy tắc theo ngưỡng không?

Câu hỏi này khác với “mô hình có trả đúng mã cấp trong bản trình diễn không?”. Cả hai có thể cần kiểm tra, nhưng phản ánh các điểm khác nhau của luồng. Kết quả thô đúng vẫn có thể bị ánh xạ thành công việc sai.

Một tiêu chí có số đo chưa chắc đã tốt. “Số tính năng” đo được nhưng có thể không liên quan đến mục tiêu. “Thời gian từ lúc giao đến lúc bắt đầu” liên quan đến chờ, nhưng chỉ hữu ích khi có định nghĩa và dữ liệu phù hợp.

## 2. Phân loại đầu vào trước khi viết tiêu chí

Không đặt mục tiêu, quy tắc và giả định vào cùng một danh sách rồi chấm điểm tất cả.

| Loại đầu vào | Câu hỏi phân biệt | Cách dùng khi đánh giá |
|---|---|---|
| Mục tiêu | Muốn kết quả nào tốt hơn và ai được lợi? | Tạo tiêu chí kết quả và chỉ số theo dõi |
| Quy tắc nghiệp vụ | Cách xử lý nào đã được xác nhận là đúng? | Tạo nghĩa vụ kiểm chứng, có thể là điều kiện bắt buộc |
| Ràng buộc | Giới hạn nào phương án phải tôn trọng? | Kiểm tra điều kiện phù hợp trước khi đánh đổi |
| Ưu tiên | Giữa các kết quả phù hợp, khía cạnh nào quan trọng hơn? | Thảo luận mức đánh đổi hoặc trọng số có căn cứ |
| Giả định | Điều gì đang được tin là đúng nhưng chưa chứng minh? | Gắn việc kiểm chứng, không coi như sự thật |
| Mong muốn về giải pháp | Có ai đề nghị một công cụ hoặc tính năng cụ thể không? | Làm rõ nhu cầu đằng sau trước khi biến thành tiêu chí |

Ví dụ, “phải có sơ đồ kéo thả” có thể là một mong muốn về cách thao tác. Cần hỏi nó phục vụ việc gì: người duy trì quy tắc có thể đọc hiểu, sửa đúng và kiểm chứng thay đổi hay không? Nếu nhu cầu là khả năng duy trì, hãy đánh giá năng lực đó thay vì mặc định chỉ một kiểu giao diện mới đáp ứng.

Điều này không có nghĩa bỏ qua một ràng buộc công nghệ đã được xác nhận. Nếu có yêu cầu bắt buộc về nền tảng, quyền sử dụng hoặc môi trường triển khai, ghi nguồn và phạm vi rõ. Chưa được cung cấp thì không tự thêm.

### Cơ sở nghiệp vụ của ví dụ

| Mã | Nội dung đã xác nhận |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng |
| R4 | Với phiếu hợp lệ và đủ chứng từ, giám đốc duyệt từ 20.000.000 đồng |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có giá trị mục tiêu, SLA, ngân sách, số người dùng hoặc thời hạn triển khai được cung cấp. Không được tự chuyển những điều chưa có thành “ràng buộc bắt buộc” để loại một phương án.

R1–R4 không phải sở thích. Chúng tạo căn cứ kiểm tra độ đúng. Đo sai cấp và chờ là yêu cầu quan sát kết quả; cách định nghĩa đo cần được thống nhất, không lấy một con số tùy chọn làm đáp án.

## 3. Lần từ mục tiêu đến tiêu chí

Có thể dùng chuỗi:

```text
Nhu cầu hoặc quy tắc
    -> kết quả cần bảo vệ/cải thiện
    -> câu hỏi đánh giá
    -> định nghĩa quan sát
    -> bằng chứng
    -> cách kết luận.
```

Ví dụ:

| Nhu cầu/quy tắc | Câu hỏi đánh giá | Bằng chứng cần có |
|---|---|---|
| R1: kiểm tra tiền trước | Có loại số âm, 0, số phần lẻ trước khi quyết định tiếp không? | Ca kiểm thử và dấu vết/tác động theo đầu vào |
| R2: thiếu chứng từ trả trước chọn cấp | Có bước chọn cấp hoặc công việc duyệt nào trước khi trả lại không? | Dấu vết xử lý và đối soát công việc |
| R3–R4: ngưỡng 20 triệu | Đúng cấp ở dưới, tại và trên ngưỡng với phiếu đủ điều kiện không? | Đầu vào, kết quả thô và cấp thực tế |
| Đo sai cấp | Có tái dựng được cấp giao lần đầu, dữ kiện và quy tắc tương ứng không? | Lịch sử định danh/phiên bản/cấp thực tế |
| Đo thời gian chờ | Có liên kết được mốc giao và bắt đầu theo cùng lần giao không? | Nguồn sự kiện, thời gian và trạng thái đã xác minh |
| Duy trì quy tắc khi thay đổi | Người chịu trách nhiệm có thể cập nhật và kiểm chứng trong phạm vi được giao không? | Thử một nhiệm vụ thay đổi và xem bằng chứng kiểm tra |

Dòng cuối là một khía cạnh đánh giá đề xuất, không phải một chính sách phân quyền đã có. Muốn sử dụng phải xác định đối tượng và nhiệm vụ thực tế của dự án.

Mỗi tiêu chí phải truy được về một nhu cầu có căn cứ hoặc một câu hỏi quyết định được các bên chấp nhận. Tiêu chí không có liên kết rõ nên được làm rõ, gộp hoặc loại; không giữ chỉ vì thường thấy trong mẫu.

## 4. Tách điều kiện bắt buộc khỏi tiêu chí có thể đánh đổi

Hai loại có cách xử lý khác nhau:

| Loại | Ý nghĩa | Cách dùng |
|---|---|---|
| Điều kiện bắt buộc | Phương án phải có căn cứ đáp ứng trong phạm vi đã xác nhận | Kiểm tra trước khi xếp hạng các phương án phù hợp |
| Tiêu chí có thể đánh đổi | Các phương án phù hợp vẫn khác nhau về kết quả, công sức hoặc thuận tiện | So sánh theo mức độ và bằng chứng nhất quán |

Một phương án rẻ hoặc dễ dùng không được bù điểm cho việc giao trưởng bộ phận ở đúng 20 triệu, khi phiếu hợp lệ và đủ chứng từ. Một phản hồi cuối đẹp không bù cho việc chọn cấp trước khi trả lại phiếu thiếu chứng từ.

Ngược lại, không phải mọi mong muốn đều nên đặt thành điều kiện bắt buộc. Nếu biến tất cả ưu tiên thành ràng buộc, nhóm có thể loại hết phương án hoặc khóa vào một thiết kế mà chưa có lý do nghiệp vụ.

### Bốn trạng thái đánh giá điều kiện

| Trạng thái | Cách diễn giải |
|---|---|
| Có bằng chứng phù hợp | Bằng chứng hỗ trợ điều kiện trong môi trường, dữ liệu và phạm vi đã nêu |
| Có bằng chứng không phù hợp | Quan sát được một sai lệch so với điều kiện |
| Chưa chứng minh | Chưa có đủ bằng chứng; không tự coi là đạt |
| Ngoài phạm vi đang xét | Phải nêu lý do; nếu là nghĩa vụ bắt buộc của quyết định tổng thể thì phương án còn thiếu phạm vi |

“Có bằng chứng phù hợp” không có nghĩa đã chứng minh đúng với mọi đầu vào có thể có. Báo cáo cần giữ giới hạn của thử nghiệm và những việc còn phải kiểm tra trước triển khai.

“Chưa chứng minh” khác “đã chứng minh không phù hợp”, nhưng cả hai đều không phải căn cứ cho qua điều kiện. Cần một bước bổ sung bằng chứng hoặc sửa phương án, theo quy trình đánh giá đã thống nhất.

Một đề xuất khắc phục chưa phải kết quả khắc phục. Nếu cấu hình đang chọn sai cấp và bên thực hiện nói có thể sửa, ghi lời đề xuất cùng bước thử lại; chưa đánh dấu điều kiện đã đạt.

## 5. Viết từ điển tiêu chí để mọi người đánh giá cùng nghĩa

Một bảng tên tiêu chí chưa đủ. Mỗi tiêu chí quan trọng nên có một mô tả ngắn theo cấu trúc:

```text
Mã và tên:
Nhu cầu/quy tắc nguồn:
Loại: điều kiện bắt buộc hoặc tiêu chí đánh đổi.
Đối tượng, phạm vi và đơn vị:
Câu hỏi hoặc định nghĩa đo:
Chiều mong muốn / điều kiện cần đáp ứng:
Cách quan sát và nguồn bằng chứng:
Cách diễn giải các mức:
Dữ liệu thiếu hoặc mâu thuẫn được xử lý thế nào:
Trách nhiệm xác nhận và điểm còn cần thống nhất:
```

Các vai trò, quyền hạn và mốc xác nhận phải được dự án chốt. Mẫu không tự gán BA quyền phê duyệt kết quả hoặc thay đổi ràng buộc.

### Ví dụ K01 — Tuân thủ điều kiện và thứ tự

| Trường | Định nghĩa minh họa |
|---|---|
| Nguồn | R1, R2 |
| Loại | Điều kiện bắt buộc về độ đúng |
| Đối tượng | Lần đánh giá phiếu và tác động tạo công việc trong phạm vi kênh đã xác định |
| Câu hỏi | Tiền được kiểm tra nguyên dương trước; phiếu hợp lệ nhưng thiếu chứng từ có được trả trước chọn cấp không? |
| Bằng chứng | Dữ liệu đầu vào, kết quả, dấu vết cần thiết và đối soát công việc |
| Kết luận không phù hợp | Có ca bỏ qua điều kiện hoặc chọn cấp trước khi trả thiếu chứng từ |
| Dữ liệu thiếu | Chưa đủ căn cứ về thứ tự; không suy ra đạt từ phản hồi cuối |

Để phát hiện lỗi ưu tiên, phải có ca nhiều vấn đề cùng lúc. Ví dụ, số tiền 0 và thiếu chứng từ phải dừng ở kiểm tra tiền, không trả kết quả thiếu chứng từ trước.

### Ví dụ K02 — Đúng cấp và đúng tác động

| Trường | Định nghĩa minh họa |
|---|---|
| Nguồn | R3, R4 |
| Loại | Điều kiện bắt buộc về độ đúng |
| Đối tượng | Phiếu có số tiền nguyên dương, đủ chứng từ; kết quả và công việc thực tế |
| Câu hỏi | Dưới 20 triệu có cấp trưởng bộ phận; từ 20 triệu có cấp giám đốc không? |
| Điểm phân biệt | Kiểm tra 19.999.999, 20.000.000 và 20.000.001 đồng |
| Bằng chứng | Cấp từ mô hình/thành phần quyết định và cấp ở hệ thống tạo công việc |
| Dữ liệu thiếu | Không lấy kết quả thô để tự xác nhận công việc thực tế đã đúng |

K01 và K02 là hai nghĩa vụ khác nhau: quyết định có thể chọn đúng ngưỡng nhưng vẫn áp dụng khi chưa đủ điều kiện. Giữ chúng riêng giúp thấy kiểu sai lệch; không đếm hai lần cùng một lợi ích khi tổng hợp.

### Ví dụ K03 — Có khả năng quan sát hai chỉ số cần thiết

| Trường | Định nghĩa minh họa |
|---|---|
| Nguồn | Nhu cầu đo thời gian chờ và tỷ lệ sai cấp |
| Loại | Điều kiện đáp ứng yêu cầu đo; cách triển khai dữ liệu cần được thống nhất |
| Câu hỏi | Có tái dựng tập phiếu đủ điều kiện, cấp đầu và mốc giao/bắt đầu theo định nghĩa không? |
| Bằng chứng | Mẫu dữ liệu đối soát, định danh, lịch sử, đơn vị và múi giờ |
| Điểm cần phân biệt | Đã hoàn tất, xác nhận đang chờ, chưa biết do thiếu bằng chứng |
| Giới hạn | Có trường dữ liệu không tự chứng minh dữ liệu đầy đủ hoặc đúng |

Không bắt buộc mọi phương án dùng cùng định dạng nhật ký. Chúng cần cung cấp bằng chứng đủ trả lời cùng câu hỏi.

### Ví dụ K04 — Công sức sử dụng và làm lại

Đây là tiêu chí đánh đổi đề xuất để phản ánh giá trị sử dụng. Cần xác định nhóm người, nhiệm vụ và điều kiện thử tương đương.

Có thể quan sát thời gian thao tác, số lần cần trợ giúp, số lần quay lại sửa và nguyên nhân. Không chỉ hỏi người tham gia “có thích giao diện không”. Ý kiến chủ quan có giá trị, nhưng cần phân biệt với kết quả hoàn thành nhiệm vụ.

Chưa có mức tối đa được cung cấp nên không tự đặt một số phút thành ràng buộc. Nếu xây mức diễn giải, phải thống nhất nhiệm vụ và căn cứ trước khi chấm các phương án.

### Ví dụ K05 — Công sức thay đổi và duy trì

Cần nêu một nhiệm vụ thay đổi cụ thể: cập nhật quy tắc đã được xác nhận, kiểm chứng kết quả và lưu dấu vết phiên bản. Quan sát phần việc, trách nhiệm, phụ thuộc và bằng chứng sau thay đổi.

Không đánh giá cao chỉ vì “có giao diện cấu hình”. Một thay đổi có thể dễ nhập nhưng khó kiểm thử hoặc gây ảnh hưởng ở tích hợp. Ngược lại, không tự loại cách triển khai khác nếu người chịu trách nhiệm vẫn duy trì được đúng và có căn cứ.

### Ví dụ K06 — Chi phí cùng phạm vi và thời gian

Nếu chi phí được dùng làm tiêu chí, xác định cùng khoảng so sánh, khối lượng và phạm vi: thiết lập, tích hợp, kiểm chứng, vận hành, thay đổi và chuyển đổi khi ngừng dùng.

Chưa có báo giá hoặc ước lượng thì ghi chưa biết hoặc khoảng có nguồn, không ghi 0. Phí ban đầu thấp chưa chứng minh tổng chi phí thấp.

Chưa có ngân sách bắt buộc trong bài nên chi phí là một khía cạnh đề xuất để so sánh, không tự tạo ngưỡng loại phương án.

## 6. Chọn cách diễn giải phù hợp với loại tiêu chí

Không ép mọi tiêu chí thành điểm 1–5.

| Kiểu | Thích hợp khi | Cách ghi |
|---|---|---|
| Điều kiện | Có nghĩa vụ rõ, không được bù bằng ưu điểm khác | Có/không có bằng chứng phù hợp, chưa chứng minh |
| Số đo | Có đơn vị và định nghĩa ổn định | Giá trị, tập quan sát, thời điểm, độ đầy đủ |
| Mô tả theo mức | Khó quy về một đơn vị, nhưng có biểu hiện cụ thể | Mô tả điều quan sát ở từng mức trước khi chấm |
| Câu hỏi khám phá | Chưa đủ căn cứ cho tiêu chí hoặc đáp án | Câu hỏi, lý do cần biết và bước thu bằng chứng |

Ví dụ, “dễ duy trì” có thể dùng các mức mô tả về những công việc và phụ thuộc thực sự cần có. Không định nghĩa “tốt = dễ, trung bình = bình thường” vì người đánh giá vẫn phải tự đoán.

Nếu dùng điểm số sau đó, cần giữ giá trị gốc và cách đổi điểm. Điểm của chi phí, công sức hay thời gian không tự có cùng ý nghĩa chỉ vì đều nằm trên một thang.

Mức bằng chứng cũng nên ghi riêng. Hai phương án cùng được mô tả “thay đổi được quy tắc” nhưng một bên đã thử nhiệm vụ, một bên chỉ có lời giới thiệu không có độ chắc như nhau. Không tự cho điểm tốt nhất khi bằng chứng còn thiếu; cũng không dùng số 0 thay cho trạng thái chưa biết.

## 7. Định nghĩa rõ thời gian chờ và tỷ lệ sai cấp

Hai tên chỉ số giống nhau vẫn có thể che những cách tính khác nhau. Cần chốt định nghĩa trước khi dùng số liệu để đánh giá phương án.

### 7.1. Sai cấp lần đầu

Định nghĩa giả lập trong bài:

```text
Mẫu số:
  Số phiếu có số tiền nguyên dương, đủ chứng từ
  và đã xác minh được cấp thực tế giao lần đầu.

Tử số:
  Số phiếu trong mẫu số có cấp giao lần đầu
  khác cấp theo R3 hoặc R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Cần giữ cấp đầu dù đã sửa sau đó. Chỉ dùng cấp hiện tại sẽ làm mất dấu lỗi ban đầu.

Nếu có phiếu đủ điều kiện nhưng chưa xác minh được cấp, báo số lượng đó riêng. Tỷ lệ trên là kết quả của tập đủ bằng chứng, không tự đại diện cho toàn bộ phiếu.

Phiếu có số tiền không hợp lệ hoặc thiếu chứng từ nhưng đã bị phân cấp là vi phạm cần báo riêng. Không đưa tùy tiện vào mẫu số trên, nhưng cũng không bỏ qua vì nằm ngoài chỉ số.

Nếu không có mẫu số đủ điều kiện, báo chưa tính được theo phạm vi quan sát, không ghi 0% như bằng chứng không có lỗi.

### 7.2. Chờ từ giao đến bắt đầu

Định nghĩa giả lập:

```text
Khoảng chờ đã hoàn tất của lần giao đầu
  = thời điểm người nhận lần đầu bắt đầu
    - thời điểm giao lần đầu.
```

Đây không phải thời gian chạy mô hình, thời gian từ gửi phiếu đến phê duyệt cuối hay thời gian đến người có đúng thẩm quyền bắt đầu sau khi sửa cấp.

Cần tách:

| Tình trạng | Cách báo |
|---|---|
| Có đủ mốc giao và bắt đầu | Khoảng chờ đã hoàn tất |
| Xác nhận chưa bắt đầu tại mốc chốt | Tuổi chờ đang mở, báo riêng |
| Mốc hoặc trạng thái bắt đầu chưa xác minh | Dữ liệu chưa rõ, cần đối soát |
| Thời gian mâu thuẫn | Vấn đề dữ liệu; không lấy trị tuyệt đối để tạo khoảng chờ hợp lệ |

Thiếu dữ liệu không có nghĩa chờ 0 phút. Thiếu mốc bắt đầu cũng chưa chứng minh phiếu còn đang mở. Cần nguồn xác nhận.

Phải thống nhất định danh, ngày và múi giờ trước khi trừ thời điểm. Không lấy mốc chốt làm thời điểm bắt đầu để trộn hồ sơ đang mở vào trung bình đã hoàn tất.

Chưa có SLA hay mức cải thiện mục tiêu được cung cấp. Có thể mô tả giá trị và phân bố; chưa có căn cứ kết luận đạt hoặc vi phạm SLA.

### 7.3. Không dùng một đại lượng thay cho đại lượng khác

- Thời gian chạy quyết định ngắn chưa chứng minh người nhận bắt đầu sớm hơn.
- Thời gian chờ không phải thời gian một người trực tiếp làm việc với phiếu.
- Giảm số phiếu sửa cấp không tự chứng minh tổng công sức giảm nếu việc kiểm tra mới tốn nhiều thao tác hơn.
- Tỷ lệ tốt hơn chưa chứng minh phương án gây ra cải thiện nếu tập phiếu, kênh hoặc mức đầy đủ dữ liệu đã đổi.

Một tiêu chí tốt giữ được câu hỏi gốc thay vì chọn số dễ lấy nhất.

## 8. Rà tiêu chí để tránh thiên lệch và tính trùng

Trước khi dùng tiêu chí để đánh giá, kiểm tra các điểm sau:

### Tiêu chí có khóa vào một giải pháp không?

“Phải dùng công cụ X” cần một ràng buộc đã xác nhận. Nếu không, hãy chuyển về năng lực cần có và cách kiểm chứng. Điều này giúp so sánh nhiều cách đáp ứng thay vì chấm điểm theo mức giống một sản phẩm định sẵn.

### Có nhiều ý trong một tiêu chí không?

“Rẻ, nhanh và dễ dùng” gộp những đại lượng có thể khác chiều. Tách chúng để biết phương án mạnh/yếu ở đâu. Nhưng không chia một lợi ích thành nhiều tiêu chí chỉ để tăng ảnh hưởng của nó.

### Có tính cùng một tác động nhiều lần không?

“Giảm sai cấp”, “giảm sửa cấp” và “giảm thời gian sửa cấp” có thể liên quan đến cùng một chuỗi tác động. Có thể giữ để quan sát, nhưng phải phân biệt mức nghĩa vụ với lợi ích và tránh cộng lợi ích trùng khi tổng hợp.

### Các phương án có cùng phạm vi không?

Một phương án chỉ bao phủ màn hình không thể được chấm như đã bao phủ cả API nếu API thuộc phạm vi quyết định. Một phương án chưa tính tích hợp không thể được so chi phí trực tiếp với phương án đã tính toàn bộ luồng mà không điều chỉnh.

### Bằng chứng có cùng câu hỏi không?

Một bên trình diễn ca thuận lợi, một bên bị thử giá trị biên và ngoại lệ là cách đánh giá thiếu nhất quán. Dùng bộ ca cốt lõi và nghĩa vụ giống nhau; vẫn ghi riêng những khác biệt cấu hình và môi trường.

### Ngưỡng có nguồn không?

Không tự đặt “tự động hóa 100%”, “phản hồi dưới 2 giây” hoặc “triển khai trong một tháng” thành ràng buộc nếu chưa có căn cứ. Có thể đề xuất để thảo luận, nhưng phải gắn trạng thái đề xuất và lý do.

### Có đủ khả năng phân biệt không?

Một câu hỏi chung như “có quản lý phiếu không” có thể không phân biệt các phương án và còn quá mơ hồ. Thêm phạm vi: có truy lại cấp đầu, giữ lịch sử sau sửa và liên kết dữ kiện đã dùng không? Độ cụ thể phải phục vụ nhu cầu, không thêm chi tiết vô ích.

## 9. Ví dụ độc lập: cổng điều kiện cho ba hồ sơ nhà cung cấp

Đây là ví dụ giả lập riêng về lựa chọn nhà cung cấp, gồm **ba hồ sơ độc lập với bài Fit-Gap so sánh hai phương án CRM**. Không dùng tên, điểm hoặc dữ liệu của CRM để suy ra khả năng của ba nhà cung cấp.

Trong ví dụ học tập, cổng đánh giá yêu cầu bằng chứng cho các điều kiện bắt buộc về R1–R4 trong phạm vi thử đã nêu. Không có thêm điều kiện pháp lý, chứng chỉ, tài chính hoặc danh sách đủ điều kiện nào được cung cấp; không tự tạo chúng.

| Hồ sơ giả lập | Bằng chứng nhận được | Kết luận tại cổng |
|---|---|---|
| NCC-A | Có kết quả và dấu vết mô phỏng phù hợp cho ca tiền sai, thiếu chứng từ và ba điểm quanh ngưỡng; cần giữ giới hạn phạm vi thử | Có thể tiếp tục bước đánh giá tương ứng trong phạm vi bằng chứng; chưa phải quyết định mua |
| NCC-B | Có lời giới thiệu “đáp ứng đầy đủ”; chưa có bằng chứng thứ tự xử lý phiếu thiếu chứng từ | Chưa chứng minh điều kiện; loại khỏi tập chấm điểm hiện tại |
| NCC-C | Có bằng chứng ca 20 triệu, đủ chứng từ, lại chọn trưởng bộ phận | Không phù hợp ở bằng chứng hiện có; loại khỏi tập chấm điểm hiện tại |

NCC-B không được cho điểm 0 rồi vẫn tham gia bảng tổng điểm cùng NCC-A. Nó chưa đủ điều kiện để chấm các tiêu chí đánh đổi. Nếu sau đó bổ sung chứng minh theo cơ chế được thống nhất, phải đánh giá lại cổng trước khi đưa vào tập chấm.

NCC-C có thể đề xuất khắc phục, nhưng lời đề xuất chưa thay thế kết quả thử lại. Không dùng giá thấp hoặc giao diện thuận tiện để bù điều kiện sai cấp.

Chỉ một hồ sơ được qua cổng không có nghĩa tự động chọn hồ sơ đó. Vẫn phải xem phạm vi còn thiếu, các tiêu chí cần thiết và thẩm quyền ra quyết định thực tế. Bảng chỉ minh họa cách sử dụng tiêu chí bắt buộc, không chứng minh một nhà cung cấp thật đã đạt.

Cổng điều kiện cần được xác định trước, có lý do và cách kiểm chứng nhất quán. Không sửa cổng sau khi biết điểm để ưu tiên một hồ sơ.

## 10. Thực hành: sửa bộ tiêu chí trước khi chấm phương án

### 10.1. Bản tiêu chí nháp

Nhóm đang xem hai cách cải tiến luồng duyệt phiếu, chưa chọn cách triển khai. Một người đưa ra danh sách sau:

| Mã nháp | Nội dung |
|---|---|
| N01 | Có công nghệ hiện đại |
| N02 | Mọi phiếu đều được chọn cấp tự động |
| N03 | Dưới hoặc bằng 20 triệu thì trưởng bộ phận, trên 20 triệu thì giám đốc |
| N04 | Rất dễ dùng và chi phí rẻ |
| N05 | Phản hồi trong 2 giây là điều kiện bắt buộc |
| N06 | Thời gian chờ trung bình thấp |
| N07 | Có nhật ký và sau khi sửa thì báo cáo không còn lỗi |
| N08 | Nếu chưa có bằng chứng thì cho 0 điểm, vẫn cộng vào tổng |

Không có căn cứ bổ sung cho ngưỡng 2 giây, ngân sách hoặc tên công nghệ bắt buộc. Các mục trên cố ý viết thiếu hoặc sai để thực hành.

### 10.2. Dữ liệu quan sát giả lập

Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00. Các lượt độc lập. Đây là dữ liệu học tập, chưa phải kết quả thực thi trên một engine hay hệ thống thật.

| Phiếu | Số tiền, đồng | Chứng từ | Hành vi thực tế lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| Q01 | 19.000.000 | Đủ | Giao trưởng bộ phận | 09:00 | 09:10 |
| Q02 | 20.000.000 | Đủ | Giao trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| Q03 | 25.000.000 | Đủ | Giao giám đốc; xác nhận chưa bắt đầu tại 10:00 | 09:10 | Chưa bắt đầu |
| Q04 | 18.000.000 | Đủ | Giao trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:20 | Chưa biết |
| Q05 | 0 | Thiếu | Kiểm tra chứng từ trước rồi trả lại; chưa chọn cấp | — | — |
| Q06 | 25.000.000 | Thiếu | Chọn giám đốc, tạo công việc rồi mới trả lại bổ sung | — | — |
| Q07 | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | — | — |

Bằng chứng và giới hạn:

- Số tiền, trạng thái chứng từ và cấp thực tế lần đầu đã được xác minh như bảng.
- Q01–Q04 có dấu vết kiểm tra tiền và chứng từ trước chọn cấp. Cấp đầu của Q04 đã rõ dù mốc bắt đầu chưa rõ.
- Q02 chưa có thời điểm người nhận đúng cấp bắt đầu sau khi sửa; chưa có phê duyệt cuối.
- Q06 đã thực sự tạo công việc trước khi trả lại, không chỉ hiển thị tạm một mã cấp.
- Dấu gạch ở Q05–Q07 không phải thời gian chờ bằng 0. Các phiếu này không thuộc tập đủ điều kiện của chỉ số chờ đang xét.
- Chưa có SLA, mục tiêu tỷ lệ sai cấp hoặc dữ liệu công sức lao động.

### 10.3. Nhiệm vụ

1. Với mỗi mục nháp, nêu vấn đề và cách xử lý: viết lại, tách, bỏ hoặc đưa vào danh sách cần làm rõ.
2. Viết ba tiêu chí có từ điển ngắn: tuân thủ R1–R2, đúng cấp R3–R4 và khả năng đo.
3. Xác định tiêu chí bắt buộc, tiêu chí có thể đánh đổi và phần chưa có căn cứ.
4. Tính tỷ lệ sai cấp lần đầu, trung bình chờ đã hoàn tất và tuổi chờ đang mở đã xác nhận.
5. Nêu sai lệch nào không được thể hiện hết bằng tỷ lệ sai cấp đã định nghĩa.
6. Viết một nhận xét ngắn cho người ra quyết định, phân biệt kết quả đã xác minh và dữ liệu còn thiếu.

### 10.4. Tự đối chiếu: sửa tiêu chí nháp

| Mã | Vấn đề | Hướng sửa |
|---|---|---|
| N01 | Không có định nghĩa, dễ thiên về công nghệ | Truy nhu cầu đằng sau như khả năng thay đổi, tích hợp hoặc quan sát; chỉ giữ tiêu chí có căn cứ |
| N02 | Đòi chọn cấp cho cả phiếu chưa đủ điều kiện | Chỉ chọn cấp khi tiền hợp lệ và đủ chứng từ; các nhánh còn lại theo R1–R2 |
| N03 | Đặt sai điểm bằng 20 triệu | Dưới 20 triệu là trưởng bộ phận; từ 20 triệu là giám đốc, sau khi đủ điều kiện |
| N04 | Gộp hai khía cạnh và không có cách đo | Tách công sức sử dụng với chi phí; xác định nhiệm vụ, phạm vi và thời gian so sánh |
| N05 | Ngưỡng bắt buộc chưa có nguồn | Ghi là câu hỏi/đề xuất cần xác nhận, chưa dùng để loại phương án |
| N06 | Thiếu tập quan sát và hai mốc | Dùng định nghĩa giao lần đầu đến bắt đầu; tách hoàn tất, đang mở và chưa xác minh |
| N07 | Có nhật ký chưa chắc đủ; xóa lỗi lịch sử sau sửa | Yêu cầu bằng chứng cụ thể, giữ cấp đầu và lịch sử khắc phục |
| N08 | Nhầm chưa biết với mức chất lượng thấp; bỏ qua cổng điều kiện | Ghi chưa chứng minh; điều kiện bắt buộc chưa đủ chứng cứ thì chưa vào tập chấm |

Có thể viết ba tiêu chí theo K01–K03 của bài, nhưng phải giữ đầy đủ: câu hỏi, phạm vi, bằng chứng và cách xử lý thiếu dữ liệu. Không chỉ đổi tên “đúng” thành “chính xác cao”.

Những điều được xác nhận ở R1–R4 tạo điều kiện bắt buộc. Việc có dữ liệu đo là nghĩa vụ cần đáp ứng theo nhu cầu đã cho, với cách đo được thống nhất. Công sức sử dụng, chi phí và duy trì là các khía cạnh có thể đề xuất để đánh đổi; chưa có ngân sách hay thời hạn bắt buộc để tự tạo cổng loại.

### 10.5. Tự đối chiếu: sai lệch và chỉ số

Q02 sai cấp lần đầu: đúng 20 triệu, hợp lệ và đủ chứng từ, phải giao giám đốc.

Q05 vi phạm thứ tự R1: số tiền 0 phải được kiểm tra và dừng trước bước xử lý chứng từ. Q06 vi phạm R2: đã chọn cấp và tạo công việc trước khi trả lại. Q07 vi phạm R1: số tiền có phần lẻ không hợp lệ, không được dùng ngưỡng để chọn giám đốc.

Tập đủ điều kiện và đã xác minh cấp đầu gồm Q01–Q04: 4 phiếu. Trong tập có một phiếu sai cấp là Q02.

```text
Tỷ lệ sai cấp lần đầu = 1 / 4 × 100% = 25%.
```

Không dùng số bốn sai lệch Q02, Q05, Q06, Q07 làm tử số của chỉ số trên. Ba phiếu sau thuộc nhóm điều kiện/thứ tự, cần được báo riêng. Chỉ số sai cấp không thay thế toàn bộ tiêu chí tuân thủ.

Hai khoảng chờ đã hoàn tất:

```text
Q01: 09:10 - 09:00 = 10 phút.
Q02: 09:25 - 09:05 = 20 phút.

Trung bình của 2 khoảng chờ đã hoàn tất
= (10 + 20) / 2
= 15 phút.
```

Q03 có tuổi chờ đang mở được xác nhận là `10:00 - 09:10 = 50 phút`. Báo riêng, không trộn 50 phút vào trung bình hoàn tất.

Q04 chưa xác minh được mốc bắt đầu. Không gán 0; cũng không khẳng định đang mở 40 phút chỉ từ việc thiếu bản ghi. Q04 vẫn thuộc mẫu số sai cấp vì cấp đầu đã được xác minh.

Khoảng 20 phút của Q02 thuộc người nhận lần đầu. Chưa đủ căn cứ tính chờ đến khi người có đúng thẩm quyền bắt đầu sau khi sửa, thời gian phê duyệt cuối hoặc tuân thủ SLA.

### 10.6. Tự đối chiếu: nhận xét cho người ra quyết định

Một cách trình bày phù hợp:

> Bộ dữ liệu giả lập xác nhận sai cấp lần đầu ở Q02 và ba sai lệch điều kiện/thứ tự ở Q05–Q07. Tỷ lệ sai cấp trên bốn phiếu đủ điều kiện đã xác minh là 25%; chỉ số này không bao phủ ba sai lệch còn lại. Hai khoảng chờ hoàn tất có trung bình 15 phút; Q03 đang mở 50 phút tại mốc chốt, còn Q04 chưa xác minh được mốc bắt đầu. Cần giữ các điều kiện R1–R4 tách khỏi tiêu chí đánh đổi và bổ sung bằng chứng cho những mục chưa rõ trước khi xếp hạng phương án. Chưa có căn cứ áp dụng ngưỡng phản hồi 2 giây hoặc kết luận về SLA.

Nhận xét không chọn phương án vì đề bài chưa cung cấp kết quả đánh giá đầy đủ của từng phương án. Nó giúp sửa cơ sở ra quyết định trước khi dùng điểm.

## 11. Thống nhất và quản lý thay đổi bộ tiêu chí

Trước khi chấm, cần thống nhất:

- Nguồn của mục tiêu, quy tắc và ràng buộc.
- Cách hiểu từng tiêu chí cùng phạm vi và cách đo.
- Điều kiện bắt buộc và cách xử lý chưa đủ bằng chứng.
- Cách thu bằng chứng tương đương cho các phương án.
- Người hoặc vai trò xác nhận trong dự án thực tế.
- Những phần còn mở và quyết định nào chưa thể đưa ra.

Có thể thử áp dụng bộ tiêu chí trên một lượng bằng chứng nhỏ để phát hiện từ ngữ mơ hồ hoặc hai người hiểu khác nhau. Mục đích là làm rõ tiêu chí, không sửa tiêu chí để phương án được ưa thích có điểm cao hơn.

Nếu phát hiện mục tiêu hoặc ràng buộc thay đổi hợp lệ, cần cập nhật phiên bản, lý do và đánh giá lại các phương án bị ảnh hưởng theo cùng căn cứ. Không giữ điểm cũ khi định nghĩa đo đã khác; không âm thầm đổi mẫu số để kết quả đẹp hơn.

Bộ tiêu chí cần đủ gọn để dùng được và đủ rõ để truy lại từ kết luận về nhu cầu cùng bằng chứng. Nó tạo một nền tảng chung cho việc so sánh, nghiệm thu và theo dõi giá trị sau thay đổi, thay vì chỉ tạo ra một bảng điểm trông chính xác.

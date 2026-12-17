# Mô tả biến thể theo đơn vị, sản phẩm, kênh hoặc phân khúc

Một sơ đồ duy nhất có thể không phản ánh đủ cách công việc diễn ra ở các đơn vị, kênh hoặc nhóm người dùng. Người gửi qua màn hình nhận hướng dẫn ngay, còn người gọi API phải dùng thông tin trong phản hồi. Một đơn vị có bước chuẩn bị hỗ trợ, đơn vị khác tự phục vụ. Những khác biệt này có thể hợp lệ hoặc có thể che một kiểm soát chưa được thực thi.

BA cần mô tả biến thể theo điều kiện có ý nghĩa: phần nào dùng chung, điều gì kích hoạt đường đi khác, khác ở hành vi nào và căn cứ nào cho phép. Không được biến mọi khác biệt thành chính sách hợp lệ chỉ vì đang xảy ra, cũng không ép các đơn vị giống nhau trước khi hiểu nhu cầu cùng ràng buộc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện các chiều có thể làm quy trình khác nhau và giữ đúng đơn vị phân tích.
- Phân biệt biến thể có căn cứ, khác biệt trải nghiệm, sai lệch và phần chưa biết.
- Lập ma trận biến thể để tìm phần chung, điểm khác cùng phạm vi bằng chứng.
- Chọn cách vẽ một luồng chung, nhánh hoặc sơ đồ riêng mà không tạo quá nhiều bản không nhất quán.
- So sánh chỉ số theo nhóm với mẫu số và điều kiện phù hợp, tránh kết luận nhân quả từ chênh lệch đơn giản.

## 1. Biến thể cần có điều kiện và khác biệt cụ thể

Trong bài, biến thể là một cách thực hiện khác của cùng mục tiêu/quy trình trong những điều kiện được nhận diện. Một mô tả cần nêu:

```text
Mục tiêu hoặc phần quy trình dùng chung:
Điều kiện/chiều phân biệt:
Phần hành vi, trách nhiệm hoặc dữ liệu khác:
Nguồn/căn cứ cho khác biệt:
Đầu vào, điểm bắt đầu/kết thúc và kết quả phải giữ:
Phạm vi, thời điểm, phiên bản cùng bằng chứng:
Sai lệch, giả định hoặc câu hỏi chưa rõ:
```

“Đơn vị B làm khác A” chưa đủ. Cần biết khác loại phiếu, kênh, vai trò, công cụ, tải hay nguồn quy tắc. Nếu có nhiều yếu tố cùng đổi, chưa thể gán khác biệt cho một chiều duy nhất.

### Các chiều thường gặp

| Chiều | Câu hỏi khảo sát | Điều cần tránh |
|---|---|---|
| Đơn vị/tổ chức | Quyền, đầu mối, danh mục hoặc lịch vận hành có khác không? | Suy một phòng ban có chính sách riêng chỉ vì dùng cách khác. |
| Sản phẩm/loại giao dịch | Đối tượng, vòng đời, điều kiện và chứng từ khác ở đâu? | Dùng tên khác làm bằng chứng quy tắc khác khi chưa đối chiếu. |
| Kênh | Màn hình, API, tệp hoặc cách tiếp nhận thật sự có trong phạm vi khác thế nào? | Cho rằng API được bỏ quy tắc vì không có người nhìn giao diện. |
| Phân khúc/tình huống người dùng | Tần suất, khả năng tự phục vụ, phối hợp hoặc điều kiện tiếp cận khác gì? | Gán khả năng hoặc động cơ từ tuổi, chức danh hay tần suất thiếu căn cứ. |
| Thời gian/phiên bản | Quy tắc hoặc cách thực thi có thay đổi theo hiệu lực/bản không? | Ghép dữ liệu khác phiên bản thành một biến thể hiện hành. |
| Mức rủi ro/điều kiện nghiệp vụ | Giá trị, trạng thái, loại ngoại lệ nào làm đổi đường đi? | Nhầm phân loại giao dịch với phân khúc khách hàng. |

Một người ít dùng vẫn có thể gửi nhiều loại phiếu. Một đơn vị có thể dùng hai kênh. Một sản phẩm có thể phục vụ nhiều phân khúc. Cần giữ các chiều riêng trước khi tìm quan hệ, không tạo nhóm gộp rồi không biết điều kiện nào làm khác.

## 2. Phân biệt bốn loại khác biệt

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| Biến thể có căn cứ | Một loại giao dịch có danh mục chứng từ riêng được người đúng quyền xác nhận. | Ghi điều kiện, nguồn, hiệu lực và hành vi khác. |
| Khác cách phục vụ nhưng giữ kết quả | Người ít dùng có hướng dẫn tại chỗ, API có tài liệu/phản hồi theo giao tiếp. | Kiểm tra cả hai giữ điều kiện và kết quả nghiệp vụ. |
| Sai lệch so với quy tắc chung | Cùng điều kiện đủ, đúng ngưỡng nhưng một kênh phân sai. | Ghi hiện trạng sai có bằng chứng, điều tra/sửa; không gọi thành ngoại lệ được phép. |
| Chưa đủ dữ kiện để phân loại | Một đơn vị kể có thể bỏ chứng từ, chưa có nguồn quyền. | Giữ câu hỏi, tìm nguồn; chưa hợp thức hóa hoặc kết luận động cơ. |

Không chọn cách phổ biến nhất làm chuẩn chỉ vì nhiều người đang dùng. Nếu nó trái điều kiện bắt buộc, cần xử lý sai lệch. Cũng không chọn cách của đơn vị có quyền lực hơn làm mô hình chung khi các đơn vị khác có nhu cầu/quy định khác hợp lệ.

Tên “ngoại lệ” không tự cấp quyền bỏ kiểm soát. Một bảng riêng hoặc thao tác thủ công có thể hỗ trợ hợp lệ, nhưng cần biết mục đích, trách nhiệm, nguồn cùng cách đối soát; chưa đủ căn cứ thì ghi đúng trạng thái quan sát được.

## 3. Chọn phạm vi cùng phần quy tắc dùng chung

Trước khi so, xác định cùng mục tiêu và ranh giới. Không so thời gian chuẩn bị của nhóm này với hàng chờ người duyệt của nhóm kia rồi gọi là tốc độ quy trình.

Cần biết:

- Đơn vị, loại giao dịch, kênh và nhóm nào thuộc khảo sát.
- Quy tắc nào áp dụng chung, quy tắc nào được phép khác theo nguồn.
- Đối tượng/mốc đầu cuối có cùng nghĩa không.
- Các phiên bản, kỳ và lịch làm việc đang được dùng.
- Đâu là bằng chứng thực tế, lời kể hoặc giả định.

Có thể tạo danh mục quy tắc dùng chung có mã và phiên bản, rồi để biến thể tham chiếu. Tránh sao chép ngưỡng, định nghĩa hoặc công thức vào nhiều tài liệu khiến mỗi nơi sửa một cách.

### Dữ liệu phân loại phải có nguồn

Nếu phân nhóm theo “ít dùng”, cần tiêu chí và kỳ, không tự gắn nhãn từ cảm nhận của người phỏng vấn. Nếu dùng “phiếu phức tạp”, cần biết phức tạp về số chứng từ, số đầu mối hay một điều kiện khác. Nhãn mơ hồ làm so sánh thiếu ý nghĩa.

Không cần thu thập mọi thông tin cá nhân. Chọn dữ liệu có ích cho câu hỏi cùng quyền sử dụng, giảm chi tiết nhận diện khi đủ. Hồ sơ phân khúc không phải bảng đoán tính cách để giải thích sai lệch.

## 4. Lập ma trận biến thể trước khi vẽ nhiều sơ đồ

| Cột | Nội dung cần ghi |
|---|---|
| Mã biến thể/nhóm điều kiện | Đơn vị, sản phẩm, kênh, phân khúc, phiên bản liên quan. |
| Mục tiêu và phần chung | Kết quả nào vẫn phải giữ, quy tắc dùng chung nào áp dụng. |
| Khác biệt theo bước | Tiếp nhận, chuẩn bị, kiểm tra, phân công, xem xét, phản hồi, đối soát. |
| Vai trò/nguồn | Ai làm, ai xác nhận, dữ liệu từ đâu. |
| Kết quả cùng dấu vết | Hành vi, đầu ra, lịch sử và các mốc có ý nghĩa. |
| Bằng chứng/phạm vi | Ca, kỳ, tài liệu và mức đại diện. |
| Phân loại khác biệt | Có căn cứ, khác cách phục vụ, sai lệch hoặc chưa rõ. |
| Câu hỏi/tác động | Điều phải kiểm tra trước chuẩn hóa hoặc thay đổi. |

Một ô trống phải có nghĩa rõ: chưa khảo sát, không có bước, ngoài phạm vi hay không áp dụng. Không tự điền cách của nhóm khác vào ô trống để có bảng hoàn chỉnh.

### Không cần khảo sát mọi tổ hợp không tồn tại

Hai đơn vị × ba kênh × bốn loại phiếu × ba phân khúc có thể tạo nhiều tổ hợp trên giấy, nhưng không phải tổ hợp nào cũng có thực. Xác định tổ hợp thực tế và chọn ca theo rủi ro/độ khác biệt. Giữ câu hỏi về phần chưa biết; không tạo một bộ quy trình giả cho mọi phép nhân.

Có thể ưu tiên ca thuận lợi, đúng điều kiện biên, đầu vào lỗi và chỗ chuyển trách nhiệm. Một ca cho mỗi ô giúp phát hiện khoảng trống, nhưng chưa đủ suy tần suất hoặc chứng minh mọi trường hợp của ô đều như vậy.

## 5. Chọn cách biểu diễn sau khi hiểu khác biệt

| Cách | Phù hợp khi | Rủi ro cần quản lý |
|---|---|---|
| Một luồng chung cùng điều kiện/nhánh. | Mục tiêu và phần lớn trình tự giống, điểm khác ít và rõ. | Quá nhiều nhánh làm mất khả năng đọc; không dùng nhánh để cho phép sai quy tắc. |
| Luồng chung cùng bảng biến thể. | Phần cốt lõi ổn định, khác dữ liệu, vai trò hoặc cách phục vụ. | Bảng và sơ đồ phải liên kết/đồng bộ; người đọc cần tìm được điều kiện. |
| Sơ đồ riêng theo nhóm. | Trình tự, trách nhiệm hoặc điểm bắt đầu/kết thúc khác đáng kể. | Nhiều bản sao quy tắc dễ mâu thuẫn; giữ nguồn chung và phạm vi rõ. |
| Bản hiện trạng riêng và bản mục tiêu riêng. | Có sai lệch cần phản ánh, đồng thời cần mô hình đúng theo căn cứ/đề xuất. | Trộn hai lớp làm người thực hiện tưởng hành vi sai là được phép. |

Sơ đồ mức ngữ cảnh cho biết trao đổi, chưa mô tả đủ trình tự. BPMN hoặc luồng công việc có thể thể hiện trách nhiệm/nhánh; bảng quyết định giúp điều kiện; mô hình dữ liệu giữ định danh/lịch sử. Chọn cách phục vụ câu hỏi, không yêu cầu một loại sơ đồ trả lời mọi thứ.

Đánh dấu phạm vi, phiên bản, nguồn cùng trạng thái mô hình. Nếu nội dung là đề xuất, ghi rõ; đừng vẽ một bước mới vào “hiện trạng đã xác minh” vì nhóm muốn nó tồn tại.

## 6. Căn cứ duyệt phiếu: thay cách phục vụ, giữ quy tắc chung

Dữ liệu giả lập của mô-đun, tiền tính bằng đồng Việt Nam:

1. Trong luồng nghiệp vụ, trước tiên tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ hoặc đổi 0. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công không tự chấp thuận khoản chi.

Các quy tắc trên áp dụng mọi ca duyệt phiếu trong bài. Chưa có nguồn cho phép một đơn vị hoặc kênh đổi ngưỡng/bỏ chứng từ. Nếu thực tế khác, đó là sai lệch hoặc câu hỏi cần xác minh, chưa phải chính sách biến thể hợp lệ.

### Những khác biệt có thể khảo sát mà chưa đổi quy tắc

| Chiều | Ví dụ câu hỏi/cách phục vụ đề xuất | Điều phải giữ |
|---|---|---|
| Đơn vị | Đầu mối hỗ trợ và trách nhiệm chuẩn bị có khác không? | Không tự đổi quyền/ngưỡng; nguồn chính sách phải rõ. |
| Loại phiếu | Danh mục chứng từ có khác theo loại không? | Phải có căn cứ xác nhận danh mục; thiếu vẫn trả trước phân cấp. |
| Kênh | Màn hình báo tại chỗ, API phản hồi theo hợp đồng; nơi thực thi kiểm tra có đồng nhất không? | Tiền nguyên dương, chứng từ rồi cấp ở mọi kênh thuộc phạm vi. |
| Nhóm sử dụng | Người ít dùng cần ví dụ, người thường xuyên cần giảm nhập lại có an toàn không? | Không bỏ kiểm tra vì đã quen hoặc để kịp thao tác. |

Đây là câu hỏi/giả thuyết phục vụ khảo sát, chưa là bằng chứng tổ chức đã có các biến thể đó. Một hướng dẫn khác nhau về hình thức có thể hợp lý; một API cho tiền lẻ đi tiếp không được gọi là cách phục vụ riêng hợp lệ.

## 7. So sánh số liệu mà không gán nhầm nguyên nhân

Trong bài dùng:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ; mỗi phiếu tính lần phân đầu, sửa lại không xóa sai. Mẫu số bằng 0 thì chưa xác định tỷ lệ; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu còn chờ cần số lượng/tuổi ở mốc chốt, không gán chờ 0; đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác. Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung ngoài hàng đợi cần nguồn riêng nếu đo toàn hành trình.

### Các điều kiện cần đối chiếu trước khi so nhóm

- Cùng mốc, đơn vị thời gian, kỳ, lịch và cách chọn dữ liệu không?
- Cùng định nghĩa đủ điều kiện, lần phân đầu và xử lý sửa lại không?
- Cơ cấu số tiền, loại việc, chứng từ, tải và năng lực duyệt có khác không?
- Một người hoặc phiếu có nằm nhiều nhóm, khiến tổng bị đếm trùng không?
- Có nhóm thiếu mốc hoặc nhiều phiếu chưa xong hơn không?

Chênh lệch quan sát được có thể đáng điều tra, nhưng chưa chứng minh nguyên nhân là kênh hoặc đơn vị. Ví dụ, API có chờ cao hơn có thể vì gửi nhiều ca vào giờ tải lớn, không phải bản thân API làm người duyệt chậm.

Khi tổng hợp, dùng tổng tử số/tổng mẫu số phù hợp, không trung bình đơn giản các tỷ lệ có số phiếu khác nhau. Thời gian trung bình toàn bộ cần tổng thời gian chia tổng phiếu hoặc trọng số đúng. Cùng dữ liệu có thể được nhìn theo hai chiều, nhưng không cộng hai lần nhóm theo đơn vị và nhóm theo kênh như hai bộ phiếu độc lập.

Một ô chỉ có hai phiếu đủ điều kiện không đủ để xếp hạng bền vững. Giữ cả số lượng, phạm vi, cách chọn và dữ liệu còn thiếu. Điều kiện bắt buộc bị vi phạm vẫn cần xử lý dù ô có số liệu trung bình nhanh.

## 8. Chuẩn hóa sau khi hiểu: không xóa khác biệt cần thiết

Có thể thống nhất phần quy tắc/cách thực thi chung, giữ biến thể hợp lệ về phục vụ hoặc dữ liệu. Nếu đề nghị loại bỏ một cách làm địa phương, cần biết nó giải quyết nhu cầu nào và thay bằng gì, ai chịu tác động.

Một trình tự:

1. Xác minh phần chung và các khác biệt bằng nguồn theo phạm vi.
2. Phân loại hợp lệ, chưa rõ và sai lệch; tách lời kể/giả thuyết.
3. Đánh giá tác động, rủi ro, công sức và khả năng dùng của từng nhóm.
4. Đề xuất cấu trúc chung cùng phần biến thể cần giữ hoặc sửa.
5. Đưa quyết định đến đúng chủ quy trình/cơ chế quản trị.
6. Cập nhật mô hình, quy tắc, hướng dẫn, quyền, dữ liệu và tiêu chí liên quan.
7. Kiểm tra theo các biến thể quan trọng rồi đo sau áp dụng.

Không chọn cách nhanh nhất trong mẫu làm mục tiêu cho tất cả khi chưa xét khả năng và điều kiện bảo vệ. Không chuẩn hóa bằng cách bỏ kiểm soát ở mọi nơi vì một kênh đang làm vậy.

Bằng chứng rà mô hình giúp thống nhất cách hiểu. Hành vi trên bản/môi trường cụ thể cần kết quả chạy; phát hành cần điều kiện sẵn sàng theo tổ chức; giá trị cần kỳ đo sau dùng. Một danh mục biến thể đầy đủ ô không tự chứng minh mọi kênh đã được kiểm tra hoặc mọi nhóm đã được đại diện.

## 9. Những biến thể tích hợp cần giữ định danh

Bối cảnh độc lập: đơn giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập thành công một lần và bản gửi lại không tạo khoản mới, tổng đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Các kênh hoặc phiên bản có thể diễn đạt thông báo khác, nhưng không được biến bản gửi lại thành yêu cầu hoàn độc lập. Cần mã, phạm vi, nội dung, nguồn kết quả và cách xử lý đồng thời/xung đột. Không khử trùng theo số tiền, không gộp khách/đơn vì cùng tên hoặc giá trị.

Với API giao hàng, đối soát theo mã vận đơn và mã sự kiện khi thông báo sai thứ tự, trùng hoặc thất lạc. Nếu hai phiên bản dùng tên trường khác nhưng cùng ý nghĩa được xác nhận, phải giữ định danh khi ánh xạ; chưa có căn cứ thì ghi câu hỏi. Tách thời điểm xảy ra/nhận và nguồn tham chiếu, không lùi trạng thái chỉ theo bản đến sau hoặc tạo thông báo giả cho sự kiện thiếu.

Các bối cảnh giữ quy tắc và dữ liệu riêng, không cộng số liệu hoặc áp ngưỡng duyệt phiếu sang hoàn/giao hàng. Cách phân tích biến thể giúp tìm phần khác về biểu diễn/kênh mà vẫn bảo vệ ý nghĩa nghiệp vụ dùng chung.

## 10. Bài thực hành: khác đơn vị hay khác kênh?

### Đề bài và phạm vi giả lập

Có hai đơn vị A, B, mỗi đơn vị có màn hình và API. Tất cả 12 ca dưới đây thuộc cùng loại **phiếu chi hoạt động**, cùng bản B07 và kỳ D1. Quy tắc mục 6 áp dụng chung; chưa có biến thể chính sách được cho phép theo đơn vị/kênh.

Mẫu chọn để khám phá khác biệt, chưa đại diện toàn bộ hoạt động. Không có dữ liệu về sản phẩm khác hoặc phân khúc người đề nghị nên không được suy kết luận cho các chiều đó. Không có đủ thông tin để coi tải, nhân sự, loại khoản chi hoặc giờ gửi hoàn toàn tương đương.

Tiền là giá trị số gốc, chứng từ là tại lần xử lý/phân đầu. Các kết quả đã đối chiếu đúng mã/kênh. Chờ là theo đúng hai mốc của mục 7; chỉ ghi cho tám phiếu đủ điều kiện đã phân lần đầu, tất cả đã bắt đầu xem xét, cùng ngày/múi giờ và đủ mốc:

| Phiếu | Đơn vị | Kênh | Tiền (đồng) | Chứng từ | Kết quả thực tế | Chờ (phút) |
|---|---|---|---:|---|---|---:|
| P01 | A | Màn hình | `19000000` | Đủ | Trưởng bộ phận. | 20 |
| P02 | A | Màn hình | `20000000` | Đủ | Trưởng bộ phận. | 40 |
| P03 | A | Màn hình | `25000000` | Thiếu | Trả bổ sung trước phân cấp. | — |
| P04 | A | API | `19000000` | Đủ | Trưởng bộ phận. | 30 |
| P05 | A | API | `20000000` | Đủ | Giám đốc. | 50 |
| P06 | A | API | `25000000` | Thiếu | Phân giám đốc. | — |
| P07 | B | Màn hình | `19000000` | Đủ | Trưởng bộ phận. | 60 |
| P08 | B | Màn hình | `20000000` | Đủ | Giám đốc. | 80 |
| P09 | B | Màn hình | `0` | Đủ | Báo tiền không hợp lệ, chưa phân cấp. | — |
| P10 | B | API | `19000000` | Đủ | Trưởng bộ phận. | 100 |
| P11 | B | API | `20000000` | Đủ | Giám đốc. | 120 |
| P12 | B | API | `1000.5` | Đủ | Làm tròn tiền rồi phân trưởng bộ phận. | — |

Dấu chấm ở `1000.5` là phần thập phân. Dấu `—` nghĩa không thuộc bộ đo chờ chính, không phải 0 phút, chưa chắc chưa bắt đầu xem xét hoặc không có sai lệch. Đề không cung cấp mốc chờ đủ nghĩa của các ca này.

Một báo cáo nháp kết luận: “A có quy tắc riêng đúng 20 triệu do trưởng bộ phận. API được bỏ chứng từ và làm tròn. B chậm hơn chỉ vì nhân viên ít kinh nghiệm. Màn hình luôn đúng và mọi sản phẩm/nhóm người dùng đều giống nhau. Chọn cách của A để chuẩn hóa toàn tổ chức”.

Thực hiện:

1. Lập ma trận 2 × 2 theo đơn vị/kênh, nêu phần chung và sai lệch từng ô; tách căn cứ dùng chung khỏi cách làm thực tế.
2. Phân loại khác biệt trong báo cáo nháp, chỉ ra suy luận nào chưa có bằng chứng hoặc trái quy tắc.
3. Tính chờ trung bình và tỷ lệ sai cấp từng ô, theo đơn vị, theo kênh và toàn bộ nhóm đủ điều kiện. Không đếm các lát nhìn thành nhiều bộ phiếu.
4. Báo riêng lỗi lọt đầu vào cùng các ca bị chặn/trả đúng; giải thích mẫu số sai cấp.
5. Đề xuất cách biểu diễn hiện trạng cùng mô hình mục tiêu; không dùng sai lệch làm nhánh được phép.
6. Lập kế hoạch khảo sát tiếp theo về nguyên nhân, sản phẩm và phân khúc; nêu dữ liệu còn thiếu trước chuẩn hóa hoặc xếp hạng.

Hãy tự lập ma trận trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Phần chung và phát hiện theo ô**

A/màn hình có một ca dưới ngưỡng đúng, P02 đúng 20 triệu sai cấp và P03 thiếu chứng từ được trả đúng. A/API có hai phiếu đủ điều kiện đúng cấp, P06 thiếu chứng từ vẫn phân là lỗi đầu vào. B/màn hình có hai ca đúng cấp và P09 chặn tiền 0 đúng. B/API có hai ca đủ điều kiện đúng cấp nhưng P12 làm tròn phần lẻ rồi phân là lỗi tiền/đầu vào.

Không có căn cứ cho quy tắc A khác hoặc API được bỏ điều kiện. P02 là sai lệch theo nguồn chung, chưa là chính sách địa phương. Màn hình không luôn đúng vì có P02; API không luôn sai vì có các ca phù hợp. P09 đúng với 0 chưa chứng minh mọi tiền âm/phần lẻ đều bị chặn ở mọi kênh.

**2. Các phép tính trong phạm vi**

| Ô đơn vị/kênh | Phiếu đủ điều kiện đã phân | Sai cấp | Tỷ lệ sai cấp | Chờ trung bình |
|---|---:|---:|---:|---:|
| A/màn hình | 2 | 1 | 50% | (20 + 40)/2 = 30 phút. |
| A/API | 2 | 0 | 0% | (30 + 50)/2 = 40 phút. |
| B/màn hình | 2 | 0 | 0% | (60 + 80)/2 = 70 phút. |
| B/API | 2 | 0 | 0% | (100 + 120)/2 = 110 phút. |

```text
Theo đơn vị:
  A: chờ (20 + 40 + 30 + 50)/4 = 35 phút; sai cấp 1/4 = 25%
  B: chờ (60 + 80 + 100 + 120)/4 = 90 phút; sai cấp 0/4 = 0%

Theo kênh:
  Màn hình: chờ (20 + 40 + 60 + 80)/4 = 50 phút; sai cấp 1/4 = 25%
  API: chờ (30 + 50 + 100 + 120)/4 = 75 phút; sai cấp 0/4 = 0%

Toàn bộ tám phiếu đủ điều kiện đã phân:
  tổng chờ = 500 phút
  trung bình = 500/8 = 62,5 phút
  sai cấp = 1/8 × 100 = 12,5%
```

Các lát theo đơn vị và theo kênh cùng dùng tám phiếu đó, không cộng thành 16 phiếu. Số phiếu mỗi ô bằng nhau nên một số trung bình đơn giản tình cờ khớp; khi quy mô khác phải dùng tổng/trọng số phù hợp, không giữ thói quen trung bình các tỷ lệ.

0% trong hai hoặc bốn phiếu chỉ có nghĩa không quan sát sai cấp trong nhóm đó; không bảo đảm mọi giao dịch hoặc mọi kiểm soát đã đúng. API có sai đầu vào P06/P12 dù sai cấp trên nhóm đủ điều kiện là 0%.

**3. Các lỗi và ca đúng ngoài mẫu số chính**

P06 tiền nguyên dương nhưng thiếu chứng từ đáng lẽ trả bổ sung trước chọn cấp; P12 phần lẻ không hợp lệ, không được tự làm tròn. Cả hai chưa đủ điều kiện lúc phân, báo riêng lỗi đầu vào, không gọi là đúng cấp để thêm vào mẫu số.

P03 trả bổ sung đúng, P09 chặn 0 đúng; chưa có chờ hàng đợi chính trong dữ liệu. Không gán 0 để tính trung bình tất cả 12 phiếu. Nếu muốn biết thời gian chuẩn bị, bổ sung hoặc công sức người dùng, cần nguồn riêng.

**4. Giới hạn nguyên nhân và cách biểu diễn**

B có chờ cao hơn trong mẫu không chứng minh do kinh nghiệm. Không có dữ liệu về tải, nhân sự, cơ cấu, giờ gửi hoặc cách ưu tiên; các ô chỉ hai phiếu. Cũng không có dữ liệu cho sản phẩm khác hoặc phân khúc, nên không thể kết luận đều giống.

Có thể giữ luồng kỳ vọng dùng chung tiền → chứng từ → cấp và bảng biến thể hiện trạng theo bốn ô, chú thích P02/P06/P12 là sai lệch. Nếu điều tra thấy trình tự/trách nhiệm khác đáng kể, lập sơ đồ riêng có phạm vi cùng nguồn, vẫn tham chiếu quy tắc chung. Mô hình mục tiêu không chứa nhánh “API được làm tròn” hoặc “A tự đổi ngưỡng”.

**5. Khảo sát tiếp và quyết định chuẩn hóa**

Kiểm tra nguồn/cấu hình trên đúng kênh/bản cho ngưỡng và đầu vào, bổ sung ca âm/phần lẻ, thiếu chứng từ, sát/đúng ngưỡng. Lấy dữ liệu kỳ phù hợp, mốc cùng nghĩa, số phiếu chưa xong, tải và năng lực để giải thích chênh lệch chờ. Tìm phần hỗ trợ/hướng dẫn/nhập lại cùng trách nhiệm ở mỗi nhóm, không chỉ bảng tốc độ.

Nếu phạm vi cần sản phẩm hoặc phân khúc, xác định loại thật sự tồn tại, tiêu chí nhóm và tình huống khác nhau; chọn người/ca theo câu hỏi và quyền dữ liệu. Không tạo mọi tổ hợp trên giấy hoặc gán nhãn từ suy đoán.

Trước chuẩn hóa, xác nhận phần chung, biến thể hợp lệ, rủi ro và tác động tới người chịu công việc; đưa lựa chọn đến đúng thẩm quyền. Không lấy cách nhanh nhất trong mẫu làm chuẩn cho toàn tổ chức khi chưa biết nó có giữ kiểm soát hoặc đủ năng lực. Mô tả biến thể đạt mục đích khi nhóm hiểu chính xác cái gì khác, trong điều kiện nào, vì sao cần giữ hoặc sửa và bằng chứng nào còn thiếu trước quyết định đó.
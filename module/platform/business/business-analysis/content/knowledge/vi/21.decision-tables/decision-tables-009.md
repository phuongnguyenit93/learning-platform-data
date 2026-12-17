# Xử lý giá trị biên, dữ liệu thiếu và trường hợp mặc định

Một bảng quyết định thường được đọc bằng các trường hợp thuận lợi: số tiền rõ, hồ sơ đủ và có một dòng khớp. Sai lệch lại dễ xuất hiện ở đúng mốc ngưỡng, khi dữ liệu chưa có hoặc khi một nhánh mặc định được dùng để giữ luồng chạy. BA cần thiết kế rõ những trường hợp này trước khi coi bảng là đầy đủ.

Giá trị 0 không giống giá trị chưa biết. Không có dòng khớp không giống lỗi đọc dữ liệu. Một mốc bắt đầu chưa xảy ra không giống log bị thất lạc. Nếu gộp chúng thành một giá trị mặc định, hệ thống có thể tạo kết luận nghiệp vụ không có căn cứ và báo cáo có thể trông tốt hơn thực tế.

Bài học dùng quy trình phân luồng phiếu giả lập. Mã trạng thái, cấu trúc phản hồi và các ca thời gian là ví dụ học tập, không phải hợp đồng API hoặc chính sách tổ chức thực tế.

## 1. Tách ba câu hỏi trước khi xử lý ngoại lệ

| Câu hỏi | Ví dụ | Ý nghĩa |
|---|---|---|
| Có dữ liệu đúng nghĩa/kiểu để đánh giá chưa? | Số tiền vắng hoặc là chuỗi chưa có quy tắc đọc | Cần xử lý hợp đồng/nguồn dữ liệu trước kết luận |
| Dữ liệu có thuộc miền được phép hỏi quyết định không? | Tiền hợp lệ nhưng chứng từ thiếu | Chưa được gọi bảng cấp như lượt đủ điều kiện |
| Trong miền đó, có dòng nào khớp? | Đúng 20 triệu bị bỏ giữa `<20` và `>20` | Bảng có khoảng bỏ sót cần xem lại |

Không dùng một nhánh “khác” để che cả ba vấn đề. Mỗi trường hợp có căn cứ và hành vi khác nhau.

Có thể giữ kết quả kỹ thuật/đánh giá riêng như chưa đánh giá, ngoài miền, không khớp hoặc lỗi đánh giá theo thiết kế. Các nhãn đó không tự là một cấp duyệt, một kết quả từ chối phiếu hoặc quyền bỏ qua điều kiện.

## 2. Căn cứ phải giữ trong ví dụ

Quy tắc giả lập:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Không tự dùng mặc định để bổ sung những chính sách này.

Ví dụ không tự chọn trưởng bộ phận khi chưa tìm được người đúng cấp. Không coi tra cứu chứng từ lỗi là đủ. Không chọn giám đốc trước cho phiếu 25 triệu thiếu chứng từ rồi ghi “chờ bổ sung”.

Kết quả bảng cấp là cấp yêu cầu, chưa phải đã duyệt hoặc thanh toán.

## 3. Xác định biên theo miền giá trị

Đối với tiền, có hai loại biên quan trọng:

- Biên tính hợp lệ: số tiền phải nguyên và lớn hơn 0.
- Biên phân cấp: dưới 20 triệu và từ 20 triệu, chỉ sau khi đủ điều kiện.

| Giá trị số, đơn vị đồng | Cách đánh giá |
|---:|---|
| -1 | Không dương |
| 0 | Không dương |
| 0,5 | Dương nhưng không nguyên |
| 1 | Nguyên dương, giá trị nhỏ nhất theo đơn vị nguyên của bài |
| 19.999.999 | Nguyên dương, dưới ngưỡng |
| 20.000.000 | Nguyên dương, đúng ngưỡng thuộc giám đốc khi đủ chứng từ |
| 20.000.001 | Nguyên dương, trên ngưỡng |
| 20.000.000,5 | Dương nhưng không nguyên, không được vào bảng cấp như tiền hợp lệ |

Dấu phẩy ở đây chỉ giá trị số thập phân trong bài, không phải quy tắc phân tích chuỗi nhập. Một số hiển thị `20000000.0` vẫn có giá trị nguyên; không tự cấm vì có phần `.0` nếu chưa có quy tắc định dạng riêng.

Với miền nguyên, ca dưới/đúng/trên mốc có thể dùng chênh một đồng. Với miền liên tục hoặc kiểu khác, cần chọn ca phù hợp. Không gọi 20.000.000,5 là một phiếu hợp lệ sát ngưỡng khi bài đã yêu cầu nguyên.

## 4. Phát hiện lỗi biên bằng bảng nhỏ

Trong miền tiền hợp lệ, chứng từ đủ:

| Hai điều kiện | Vấn đề tại 20 triệu |
|---|---|
| `<20 triệu` và `>20 triệu` | Không có dòng khớp |
| `<=20 triệu` và `>=20 triệu` | Hai dòng cùng khớp, có thể khác cấp |
| `<=20 triệu` và `>20 triệu` | Có một dòng khớp nhưng sai căn cứ nếu dòng đầu cho trưởng bộ phận |
| `<20 triệu` và `>=20 triệu` | Phù hợp căn cứ dưới/từ của bài |

Không chồng lấn/bỏ sót là kiểm tra cấu trúc; kết quả vẫn phải đúng nghiệp vụ. Một bảng U có thể sai mốc dù mỗi đầu vào chỉ khớp một dòng. Một bảng F có thể che chồng lấn bằng thứ tự nhưng không sửa ý nghĩa sai.

Nếu đúng 20 triệu không khớp, cách xử lý có căn cứ là sửa điều kiện theo quy tắc. Không tự thêm mặc định trưởng bộ phận. Mặc định giám đốc có thể làm ca đó ra đúng nhưng vẫn che việc bảng bị bỏ mốc; cần xác định logic rõ thay vì dùng mặc định để vá không có nguồn.

## 5. Phân loại dữ liệu vắng trước khi thay giá trị

| Dạng dữ liệu | Có thể có nghĩa gì? | Không tự làm gì? |
|---|---|---|
| Không có trường bắt buộc | Chưa cung cấp hoặc trích xuất thiếu | Không biến thành 0/false |
| `null` | Chưa có giá trị theo hợp đồng hoặc một trạng thái đánh giá | Không mặc định là đủ/không có lỗi |
| Chuỗi rỗng | Giá trị nhập rỗng hoặc quy ước nguồn | Không coi luôn là số 0 hoặc một nhãn hợp lệ |
| Boolean `false` | Kết quả âm nếu nghĩa đã được xác định | Không dùng cho mọi trạng thái chưa biết |
| Không có kết quả chứng từ sau tiền sai | Bước chưa cần thực hiện | Không tự kết luận log bị mất |
| Không có mốc bắt đầu, được xác nhận chưa bắt đầu | Công việc còn chờ | Không điền chờ bằng 0 |
| Không có mốc bắt đầu nhưng nguồn chưa xác minh | Chưa biết có bắt đầu hay mất log | Không tự coi chắc chắn còn chờ hoặc đã hoàn tất |

Một ô trống không có cùng nghĩa ở mọi trạng thái. Hợp đồng dữ liệu cần nói trường nào bắt buộc khi nào và nguồn nào giúp phân biệt nguyên nhân vắng.

Nếu số tiền là chuỗi `"20.000.000"` hoặc `"20 triệu"`, bài chưa cung cấp quy tắc đọc/chuyển đổi. Không xóa dấu hoặc thêm đơn vị theo đoán. Cần giữ dữ liệu gốc và xác nhận cách hiểu trước khi dùng như giá trị số.

## 6. Thiếu chứng từ khác thiếu dữ liệu về chứng từ

Có thể dùng các trạng thái minh họa:

| Trạng thái | Điều đã biết | Hướng trước chọn cấp |
|---|---|---|
| Đủ | Đã xác minh đáp ứng danh mục áp dụng | Nếu tiền hợp lệ, được đi tới bảng cấp |
| Thiếu | Đã xác minh cần bổ sung | Trả bổ sung trước chọn cấp |
| Chưa xác minh | Chưa có căn cứ kết luận đủ/thiếu | Chưa đủ căn cứ chọn cấp; hành vi cụ thể cần xác nhận |
| Chưa cần kiểm tra do tiền sai | Điều kiện tiền đã chặn trước đó | Không đi tiếp như lượt hợp lệ |

Không coi nguồn tra cứu không hoạt động là thiếu chứng từ. Cũng không coi nó là đủ để giữ quy trình chạy. Hai cách đều biến thiếu thông tin thành một kết luận nghiệp vụ chưa có căn cứ.

Danh mục chứng từ cụ thể chưa được cung cấp. Vì vậy thiết kế có thể nêu các trạng thái cần phân biệt, còn tiêu chí xác minh và trách nhiệm phải được xác nhận trong thực tế.

## 7. Phân biệt mặc định đầu ra với dòng bao phủ

Một default output được xét khi không có quy tắc khớp theo ngữ nghĩa quyết định. Một dòng có điều kiện bao phủ rộng vẫn là quy tắc tham gia khớp cùng các dòng khác.

Theo ngữ nghĩa decision table invocation nêu trong DMN 1.5, không có rule hit thì dùng đầu ra mặc định nếu được khai báo; nếu không có thì kết quả là `null`. [OMG DMN, decision table invocation](https://www.omg.org/spec/DMN/1.5/PDF#page=127).

| Nội dung | Khi nào có tác dụng? | Ảnh hưởng cần xem |
|---|---|---|
| Default output | Khi không có quy tắc khớp theo hợp đồng/ngữ nghĩa tương ứng | Không tự là cách xử lý lỗi hoặc sai kiểu |
| Dòng bao phủ mọi giá trị hợp lệ trong miền | Dòng vẫn có thể khớp cùng các dòng khác | Có thể tạo chồng lấn dưới U, phụ thuộc vị trí dưới F hoặc thêm đóng góp dưới C |
| Giá trị hiển thị thay cho ô rỗng | Phục vụ trình bày | Không được ghi thành kết quả nghiệp vụ nếu chưa có căn cứ |

Không dùng một dòng luôn khớp như thể hoàn toàn tương đương default. Ví dụ trong C, thêm dòng trả 0 còn có thể tăng số đầu ra đếm được hoặc làm thay min; trong U, dòng bao phủ có thể chồng với mọi dòng bình thường.

Cũng không giả định default xử lý mọi lỗi engine hoặc thiếu đầu vào. Không khớp sau đánh giá khác với không có dữ liệu/không đánh giá được. Hành vi công cụ và lớp bao cần được kiểm chứng trong phiên bản sử dụng.

## 8. Khi nào có thể có mặc định hợp lệ?

Mặc định cần có nghĩa và căn cứ như các kết quả khác. Trước khi dùng, hãy xác định:

- Miền được phép gọi bảng là gì?
- Phần không khớp gồm những giá trị nào?
- Các giá trị đó có chung một kết quả đã được xác nhận không?
- Có giá trị sai kiểu/thiếu/chưa biết bị trộn vào không?
- Đầu ra mặc định có đúng kiểu và ý nghĩa kết quả không?
- Bên sử dụng phân biệt được mặc định có căn cứ với vấn đề dữ liệu không?

Trong bảng cấp của bài, miền đủ điều kiện được chia bởi `<20 triệu`/`>=20 triệu`. Không cần một cấp mặc định để xử lý phiếu thiếu chứng từ hoặc tiền sai vì chúng không được đi tới bảng như lượt hợp lệ.

Một nhãn chẩn đoán “chưa đủ căn cứ chọn cấp” có thể được thiết kế ở lớp bao hoặc kết quả kiểm tra riêng, nhưng không phải cấp thứ ba. Ví dụ JSON minh họa:

```json
{
  "evaluationStatus": "NOT_EVALUATED",
  "requiredLevel": null,
  "reasonCode": "DOCS_UNVERIFIED"
}
```

Đây là đề xuất biểu diễn thông tin đánh giá, không phải cú pháp FEEL, file DMN hoặc một chính sách xử lý cuối cùng đã có. Nó không tự quy định phải trả, giữ hay chuyển người nào khi chưa xác minh.

Không thay `requiredLevel` bằng `HEAD` chỉ để trường không rỗng. Giá trị hợp lệ về kiểu nhưng không có căn cứ vẫn là kết luận sai.

## 9. Đặc tả cách gọi theo từng tình huống

| Tình huống | Phần được đánh giá | Điều không được tạo mặc định |
|---|---|---|
| Tiền là số 0/âm/không nguyên | Điều kiện tiền trước | Không chọn một cấp để đi tiếp |
| Tiền chưa đọc được | Hợp đồng/nguồn dữ liệu cần làm rõ | Không coi là 0 rồi dùng nhánh tiền hoặc ngưỡng theo đoán |
| Tiền hợp lệ, chứng từ thiếu | Nhánh bổ sung | Không chọn sẵn giám đốc/trưởng bộ phận |
| Tiền hợp lệ, chứng từ chưa xác minh | Trạng thái chưa đủ căn cứ | Không ép thành đủ hoặc thiếu |
| Tiền hợp lệ, chứng từ đủ | Bảng ngưỡng | Phải có logic rõ cho đúng mốc 20 triệu |
| Không tìm được người theo cấp | Phân công/ánh xạ và ngoại lệ cần xác nhận | Không tự chuyển cho cấp khác hoặc tạo quyền duyệt thay |

Một mô tả process giữ thứ tự là:

```text
Kiểm tra tiền trước
  → Chỉ khi hợp lệ: kiểm tra chứng từ
      Thiếu: trả bổ sung trước chọn cấp
      Chưa xác minh: chưa đủ căn cứ chọn cấp
      Đủ: chọn cấp bằng <20 triệu / >=20 triệu
```

Đây là logic phân tích, chưa phải sơ đồ thực thi đầy đủ. Vị trí dòng hoặc default trong bảng không thay thế thứ tự công việc.

## 10. Biên thời gian và mốc chưa xảy ra

Khi đo chờ, cần định nghĩa mốc chốt và quy ước đưa sự kiện vào kỳ. Ví dụ độc lập: giả định báo cáo tính các sự kiện có thời điểm xảy ra không muộn hơn 10:00.

| Dữ kiện | Cách đọc theo giả định này |
|---|---|
| Phân công 09:20, bắt đầu 09:35 | Chờ hoàn tất 15 phút |
| Phân công 09:20, bắt đầu đúng 10:00 | Có bắt đầu tại mốc chốt, chờ hoàn tất 40 phút |
| Phân công 09:20, được xác nhận chưa bắt đầu tại 10:00 | Tuổi chờ mở 40 phút |
| Phân công 09:20, mốc bắt đầu vắng và nguồn chưa xác minh | Chưa đủ dữ liệu kết luận chờ hoàn tất hoặc còn mở |

Quy ước bao gồm sự kiện đúng mốc ở ví dụ là giả định báo cáo, không phải SLA. Một hệ thống dùng cửa sổ thời gian khác cần định nghĩa rõ, không áp dụng ngầm.

Nếu bắt đầu thực tế 09:50 nhưng event chỉ được nhận lúc 10:05, báo cáo tạo lúc 10:00 có thể chưa nhìn thấy. Cần phân biệt thời điểm hành vi, thời điểm nhận và độ đầy đủ nguồn trước khi khẳng định còn chưa bắt đầu.

Không lấy mốc chốt làm lúc bắt đầu, không đặt một ngày giả hoặc giá trị 0 để phép trừ chạy được. Khoảng chờ 0 chỉ có nghĩa nếu thực tế bắt đầu ngay lúc phân công theo độ phân giải dữ liệu đã xác nhận.

## 11. Ví dụ độc lập về thiếu, trùng và thứ tự dữ liệu

### Hoàn tiền

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Giả định cả hai yêu cầu duy nhất đã thực hiện thành công và không có giao dịch khác, tổng hoàn đúng là 500.000 đồng, còn 400.000 đồng.

Không coi bản gửi lại là khoản hoàn thứ ba. Không coi mọi lần hoàn cùng đơn là trùng. Nếu bản trích thiếu giá trị/trạng thái của yêu cầu thứ hai, cần đối soát với dữ kiện nguồn, không tự điền 0 rồi tính một số còn lại khác như thể đã xác minh.

### API giao hàng

Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Đối soát theo mã vận đơn + mã sự kiện. Cùng cặp khóa khác nội dung cần đối soát; khác vận đơn không gộp chỉ vì cùng mã event.

Bản tin đến muộn không tự là trạng thái mới nhất, số trong mã event không tự là thứ tự thời gian. Thiếu bản tin chưa chứng minh hoạt động nghiệp vụ không xảy ra. Một giá trị mặc định trạng thái không được tự thay thế phần lịch sử chưa xác minh.

Hai ví dụ độc lập với quy trình phiếu và chỉ số dưới đây. Chúng cho thấy việc điền giá trị mặc định có thể làm mất khả năng phân biệt thiếu dữ liệu với kết quả thật.

## 12. Bộ ca kiểm chứng biên, thiếu và mặc định

| Ca | Dữ kiện | Kết quả cần chứng minh |
|---|---|---|
| T01 | 0, số âm | Không đạt tiền, không đi tới chọn cấp |
| T02 | Số dương không nguyên | Không chọn cấp như lượt hợp lệ |
| T03 | 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| T04 | 20.000.000 đồng, đủ chứng từ | Giám đốc |
| T05 | 20.000.001 đồng, đủ chứng từ | Giám đốc |
| T06 | 25 triệu, thiếu chứng từ | Trả bổ sung trước chọn cấp |
| T07 | Tiền hợp lệ, chứng từ chưa xác minh | Chưa tạo cấp; hành vi tiếp theo cần căn cứ xác nhận |
| T08 | Tiền vắng/sai kiểu/chưa đọc được | Không biến thành một giá trị hợp lệ/cấp mặc định |
| T09 | Đầu vào thuộc miền nhưng không có dòng khớp | Phát hiện khoảng thiếu hoặc xử lý mặc định có căn cứ, không coi đương nhiên đạt |
| T10 | Mốc bắt đầu vắng | Phân biệt còn mở đã xác nhận với chưa biết do dữ liệu thiếu |

Cần kiểm tra cả có default và không có default khi thiết kế sử dụng nó, cùng kiểu đầu ra và nơi tiêu thụ. Nếu đổi default hoặc thêm dòng bao phủ, xem lại số dòng khớp và các policy liên quan.

Một bộ ca chạy trên mô hình nháp không chứng minh phiên bản thực thi đã đúng. Cần ghi phiên bản, dữ liệu và phạm vi kiểm chứng; không lấy kết quả đúng của bảng mục tiêu thay dữ liệu lịch sử.

## 13. Bài thực hành phần A: sửa bản nháp

### Đề bài

Bản nháp giả lập có các nội dung:

1. Tiền `<20 triệu` cho trưởng bộ phận, `>20 triệu` cho giám đốc.
2. Không có dòng khớp thì mặc định trưởng bộ phận.
3. Không có số tiền thì điền 0.
4. Chứng từ không có dữ liệu thì coi là đủ.
5. Chọn cấp trước, nếu sau đó thiếu thì trả bổ sung.
6. Mốc bắt đầu trống thì điền bằng thời điểm chốt để tính chờ.
7. Thêm dòng bao phủ như một default mà không xem policy.

Hãy chỉ ra từng lỗi, viết lại miền/thứ tự và ca để phát hiện. Phân biệt lỗi nghĩa nghiệp vụ với lỗi hợp đồng dữ liệu và lỗi cách đo.

### Gợi ý tự đối chiếu

Hai dòng bỏ đúng 20 triệu; sửa về dưới/từ theo căn cứ. Mặc định trưởng bộ phận che khoảng thiếu và có thể cho kết quả sai. Tiền chưa có không đồng nghĩa 0; số 0 là dữ liệu biết rõ nhưng không hợp lệ. Chứng từ chưa biết không phải đủ. Thiếu phải trả trước chọn cấp, không chọn rồi sửa cuối.

Điền mốc chốt thành bắt đầu tạo event không có thật và trộn tuổi chờ mở với chờ hoàn tất. Dòng bao phủ vẫn tham gia khớp nên có thể ảnh hưởng U/F/C khác default đầu ra. Cần các ca đúng biên, sai kiểu, chưa xác minh, còn mở và không khớp để kiểm chứng.

Không tự tạo hành vi từ chối vĩnh viễn, quyền duyệt thay hoặc thời hạn khi sửa. Những phần đó chưa có căn cứ trong đề bài.

## 14. Bài thực hành phần B: dữ liệu thiếu theo từng chỉ số

### Đề bài

Có tám lượt giả lập khác nhau. Số tiền là giá trị số, đơn vị đồng; các thời điểm cùng ngày và múi giờ; mốc chốt 10:00. Tiền/chứng từ tại phân công và cấp đầu tiên của các lượt đã phân công được giả định đủ để đối chiếu cấp. Riêng mốc bắt đầu T08 chưa đủ nguồn xác minh. Dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| T01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| T02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| T03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| T04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| T05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| T06 | 18.000.000 | Đủ; xác nhận còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | Chưa bắt đầu, đã xác nhận |
| T07 | 25.000.000 | Chưa xác minh chứng từ; chưa chọn cấp | Chưa chọn | — | — |
| T08 | 19.000.000 | Đủ; nguồn mốc bắt đầu còn thiếu | Trưởng bộ phận | 09:30 | Chưa rõ, không được mặc định |

Không có thời điểm đúng cấp bắt đầu sau chuyển lại của T02. Bảng chưa có ai đã duyệt cuối cùng.

Thực hiện:

- Xác định mẫu số tỷ lệ sai cấp lần đầu: lượt hợp lệ, đủ chứng từ có phân công đầu tiên đã xác minh.
- Tính tỷ lệ và giải thích vì sao T08 vẫn dùng được cho câu hỏi cấp nhưng chưa dùng được cho kết luận chờ.
- Tính chờ trung bình nhóm có mốc bắt đầu, tuổi chờ mở đã xác nhận và báo nhóm chưa đủ dữ liệu.
- Giải thích vì sao không gọi T08 chắc chắn đang chờ 30 phút chỉ từ ô vắng.
- Phân biệt T03, T06, T07, T08 theo nguyên nhân chưa có giá trị.
- Nêu điều chưa kết luận được về SLA, đúng cấp bắt đầu và quyền duyệt cuối cùng.

### Gợi ý tự đối chiếu

**Sai cấp.** T01/T02/T05/T06/T08 là năm lượt tiền hợp lệ, đủ chứng từ có phân công đầu tiên đã biết. T02 sai; tỷ lệ 1/5 = 20%. T08 có đủ căn cứ đối chiếu cấp dù thiếu mốc bắt đầu. T03/T04/T07 không thuộc mẫu số này. Sửa sau không xóa sai lần đầu.

**Chờ.** Có ba lượt có mốc bắt đầu: T01 10 phút, T02 20 phút ở người nhận lần đầu, T05 30 phút; trung bình 20 phút. T06 có tuổi chờ mở 40 phút đã xác nhận tại 10:00. T08 chưa rõ có bắt đầu hay mất log, nên báo một lượt chưa đủ dữ liệu về chờ, không điền 0, không coi chắc chắn mở 30 phút và không đưa vào trung bình hoàn tất.

**Nghĩa dữ liệu vắng.** T03 chưa cần kiểm tra chứng từ/không phân công vì tiền sai. T06 có xác nhận công việc chưa bắt đầu. T07 là trạng thái chưa xác minh chứng từ nên chưa có căn cứ chọn cấp. T08 đã đủ điều kiện và phân công đúng cấp nhưng thiếu bằng chứng mốc bắt đầu. Một cách điền mặc định chung sẽ làm mất các khác biệt này.

**Giới hạn.** Chưa có SLA để kết luận 40 phút vi phạm thời hạn. Chưa có mốc đúng cấp bắt đầu sau chuyển cho T02. Chưa có hành vi/danh tính/quyền lúc duyệt để kết luận ai đã phê duyệt hoặc phê duyệt có đủ quyền. Báo cáo cần ghi số đã bắt đầu, còn mở đã xác nhận và chưa đủ dữ liệu, không chỉ một trung bình.

## 15. Giữ ngoại lệ có nghĩa và có thể đối soát

Trước khi dùng bảng, BA nên làm rõ:

- Miền hợp lệ và các giá trị biên, gồm đúng mốc và phần lẻ bị loại.
- Kiểu/đơn vị, quy tắc chuyển đổi và phần chưa có giá trị.
- Thiếu chứng từ, chưa xác minh và chưa cần kiểm tra theo quy trình.
- Không khớp, ngoài miền và lỗi/thiếu dữ liệu đánh giá.
- Default đầu ra, dòng bao phủ và giá trị thay cho hiển thị.
- Mốc đã xảy ra, mốc chưa xảy ra và mốc mất/chưa xác minh.
- Dữ liệu nào đủ cho chỉ số nào, cùng số trường hợp phải báo riêng.

Khi sửa một biên hoặc default, xem lại bảng, điểm gọi, ca và báo cáo liên quan. Giữ phiên bản và lịch sử, không dùng giá trị mới để viết lại kết quả cũ hoặc làm mất trường hợp khó.

Xử lý biên và thiếu dữ liệu tốt là giữ đúng nghĩa của điều đã biết, chưa biết và không áp dụng. Mặc định chỉ có ích khi nó có căn cứ và phạm vi rõ, thay vì làm một ô có giá trị để che phần quyết định còn thiếu.
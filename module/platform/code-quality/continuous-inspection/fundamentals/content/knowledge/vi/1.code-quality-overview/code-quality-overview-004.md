# Phân biệt phân tích tĩnh, kiểm thử tự động và đánh giá mã thủ công

Trong quy trình phát triển phần mềm, một thay đổi có thể biên dịch thành công nhưng vẫn chứa lỗi logic, làm giảm khả năng bảo trì hoặc vi phạm yêu cầu nghiệp vụ. Vì vậy, đánh giá chất lượng mã liên tục cần nhiều cách kiểm tra bổ trợ cho nhau. Ba cách thường gặp là **phân tích tĩnh**, **kiểm thử tự động** và **đánh giá mã thủ công**.

Chúng khác nhau ở đối tượng quan sát, cách thực hiện và loại bằng chứng tạo ra:

- Phân tích tĩnh kiểm tra cấu trúc và đặc điểm của mã nguồn mà không cần chạy chương trình.
- Kiểm thử tự động thực thi chương trình hoặc một phần chương trình với dữ liệu xác định, rồi so sánh kết quả thực tế với kết quả mong đợi.
- Đánh giá mã thủ công để con người đọc thay đổi, xem xét ngữ cảnh và đánh giá những quyết định mà công cụ khó hiểu đầy đủ.

Một quy trình kiểm tra chất lượng liên tục kết hợp cả ba cách này trong commit, pull request (PR) và CI để phát hiện vấn đề sớm, cung cấp phản hồi có thể hành động và giữ chất lượng mã mới ổn định theo thời gian.

## 1. Phân tích tĩnh là gì?

**Phân tích tĩnh (static analysis)** là quá trình kiểm tra mã nguồn hoặc cấu trúc chương trình mà không thực thi luồng xử lý của ứng dụng. Công cụ có thể phân tích cú pháp, cây cú pháp trừu tượng (AST), kiểu dữ liệu, luồng điều khiển, luồng dữ liệu và các mẫu mã để đối chiếu với một tập quy tắc.

Tùy công cụ và cấu hình, phân tích tĩnh có thể phát hiện:

- Lỗi tiềm ẩn như biến chưa được khởi tạo, nhánh điều kiện không thể chạy, xử lý giá trị null không an toàn hoặc tài nguyên không được giải phóng.
- Vấn đề bảo mật có thể nhận diện từ mã, chẳng hạn dữ liệu đầu vào không đáng tin cậy đi tới một thao tác nhạy cảm mà thiếu kiểm soát phù hợp.
- Vi phạm quy ước lập trình, định dạng, quy tắc đặt tên hoặc cách sử dụng API.
- Dấu hiệu làm mã khó bảo trì, như hàm quá phức tạp, cấu trúc lồng nhau sâu hoặc đoạn mã trùng lặp.
- Một số vấn đề về kiểu dữ liệu hoặc hợp đồng giữa các thành phần, nếu công cụ có hỗ trợ kiểm tra kiểu và phân tích liên thủ tục.

Kết quả thường là danh sách phát hiện gắn với vị trí trong mã, quy tắc bị vi phạm, mức độ nghiêm trọng và gợi ý xử lý. Người phát triển có thể dùng kết quả đó để sửa lỗi trước khi thay đổi được hợp nhất.

### Công cụ và cấu hình

Linter, formatter có khả năng kiểm tra, bộ kiểm tra kiểu, công cụ phân tích bảo mật mã nguồn (SAST) và nền tảng phân tích chất lượng mã đều có thể tham gia vào hoạt động phân tích tĩnh. Không phải công cụ nào cũng kiểm tra cùng một loại vấn đề: formatter chủ yếu chuẩn hóa cách trình bày, linter kiểm tra quy tắc mã, còn SAST tập trung vào các mẫu rủi ro bảo mật.

Trong các nền tảng quản lý chất lượng mã, **quality profile** (hồ sơ chất lượng) xác định tập quy tắc áp dụng cho một ngôn ngữ hoặc phạm vi mã. Nhóm phát triển có thể bật, tắt hoặc cấu hình quy tắc phù hợp với tiêu chuẩn dự án. Một hồ sơ quá lỏng có thể bỏ sót vấn đề; hồ sơ quá nghiêm hoặc thiếu nhất quán có thể tạo nhiều cảnh báo ít giá trị và làm giảm niềm tin của đội ngũ.

Phân tích tĩnh không chứng minh chương trình đúng với yêu cầu nghiệp vụ. Công cụ có thể không biết một mức phí, quyền truy cập hay thứ tự xử lý có phù hợp với quy định sản phẩm hay không. Một số cảnh báo cũng có thể là dương tính giả (false positive), tức công cụ báo vấn đề nhưng ngữ cảnh thực tế cho thấy mã không mắc lỗi đó. Cần kiểm tra bằng chứng, đánh giá tác động và ghi nhận lý do khi một phát hiện được xác định là không áp dụng; không nên tắt hàng loạt quy tắc chỉ để làm sạch bảng cảnh báo.

## 2. Kiểm thử tự động là gì?

**Kiểm thử tự động (automated testing)** là việc chạy chương trình hoặc thành phần của chương trình với các đầu vào đã xác định, sau đó so sánh kết quả thực tế với kết quả mong đợi bằng các assertion hoặc cơ chế xác minh tương đương.

Khác với phân tích tĩnh, kiểm thử quan sát hành vi khi mã được thực thi. Một bài kiểm thử có thể phát hiện lỗi chỉ xuất hiện với một dữ liệu cụ thể, một trạng thái nhất định hoặc sự tương tác giữa nhiều thành phần.

Các cấp độ kiểm thử phổ biến gồm:

- **Unit test (kiểm thử đơn vị):** kiểm tra một hàm, lớp hoặc đơn vị nhỏ trong phạm vi cô lập. Loại này thường chạy nhanh và giúp xác định gần đúng nơi phát sinh lỗi.
- **Integration test (kiểm thử tích hợp):** kiểm tra cách nhiều thành phần phối hợp, chẳng hạn dịch vụ gọi cơ sở dữ liệu hoặc một API trao đổi dữ liệu với thành phần khác.
- **End-to-end test (kiểm thử đầu cuối):** kiểm tra một luồng sử dụng xuyên qua nhiều lớp của hệ thống, gần với cách người dùng hoặc hệ thống bên ngoài tương tác.
- **Regression test (kiểm thử hồi quy):** chạy lại các trường hợp đã có để xác nhận thay đổi mới không làm hỏng hành vi trước đây.

Kiểm thử tự động tạo ra bằng chứng trực tiếp về những tình huống đã chạy và kết quả đạt hay không đạt. Khi kiểm thử thất bại, log, thông báo assertion và dữ liệu tái hiện giúp nhóm điều tra nguyên nhân. Tuy vậy, một bộ kiểm thử chỉ kiểm tra những tình huống mà người viết đã nghĩ tới và đưa vào bộ kiểm thử. Nếu thiếu trường hợp biên hoặc assertion quá yếu, lỗi vẫn có thể lọt qua.

### Hiểu đúng về coverage

**Test coverage (độ bao phủ kiểm thử)** là nhóm chỉ số cho biết phần nào của mã đã được thực thi trong một lần chạy kiểm thử. Tùy công cụ, có thể đo line coverage (dòng lệnh), statement coverage (câu lệnh), branch coverage (nhánh điều kiện) hoặc mức bao phủ khác.

Coverage giúp nhận diện khu vực chưa được kiểm tra, nhưng không đo trực tiếp chất lượng assertion hay tính đầy đủ của yêu cầu được kiểm thử. Ví dụ, một bài kiểm thử có thể chạy qua một dòng mã và làm coverage tăng, nhưng không xác nhận kết quả của dòng đó là đúng. Vì vậy, coverage cao không đồng nghĩa với việc chương trình không có lỗi. Hãy dùng chỉ số này để tìm khoảng trống kiểm thử, đồng thời xem xét dữ liệu đầu vào, kết quả mong đợi và các trường hợp biên.

## 3. Đánh giá mã thủ công là gì?

**Đánh giá mã thủ công (manual code review)** là quá trình một hoặc nhiều thành viên đọc phần mã thay đổi và các ngữ cảnh liên quan để xác định thay đổi có đáp ứng mục tiêu, dễ hiểu, an toàn và phù hợp với kiến trúc hệ thống hay không.

Hoạt động này thường diễn ra trong PR. Người đánh giá xem xét diff, mô tả yêu cầu, thiết kế liên quan, kiểm thử đi kèm và ảnh hưởng tới các thành phần gọi hoặc phụ thuộc vào mã mới.

Con người có thể đánh giá những khía cạnh khó được biểu diễn đầy đủ thành quy tắc tự động, ví dụ:

- Logic có phản ánh đúng quy tắc nghiệp vụ và các ngoại lệ đã thống nhất không?
- Thay đổi có đặt trách nhiệm ở đúng lớp hoặc đúng thành phần không?
- Tên biến, tên hàm, cấu trúc và cách tổ chức có giúp người khác hiểu ý định không?
- Các trường hợp lỗi, quyền truy cập, dữ liệu nhạy cảm và tác động vận hành đã được xử lý hợp lý chưa?
- Bộ kiểm thử có kiểm tra đúng hành vi quan trọng, hay chỉ làm cho mã mới được thực thi?
- Thay đổi có tạo ra độ phức tạp hoặc phụ thuộc không cần thiết cho những lần sửa sau không?

Đánh giá thủ công cũng có giới hạn. Người đánh giá có thể bỏ sót lỗi, chịu ảnh hưởng bởi kinh nghiệm cá nhân hoặc không có đủ ngữ cảnh. Một PR quá lớn làm tăng tải nhận thức và khiến việc xem xét hời hợt hơn. Do đó, nên chia thay đổi thành phần nhỏ có mục đích rõ ràng, cung cấp mô tả và liên kết tới yêu cầu, đồng thời dùng kết quả phân tích tĩnh và kiểm thử để tập trung thời gian review vào các quyết định cần phán đoán.

## 4. So sánh ba cách đánh giá

| Tiêu chí | Phân tích tĩnh | Kiểm thử tự động | Đánh giá mã thủ công |
|---|---|---|---|
| Đối tượng chính | Mã nguồn, cấu trúc, luồng điều khiển và quy tắc | Hành vi khi chương trình thực thi | Thay đổi mã trong ngữ cảnh sản phẩm và kiến trúc |
| Cách thực hiện | Công cụ phân tích mã mà không chạy luồng ứng dụng | Chạy chương trình với đầu vào và xác minh kết quả | Con người đọc diff, yêu cầu, thiết kế và kiểm thử |
| Phát hiện tốt | Vi phạm quy tắc, lỗi tiềm ẩn, vấn đề bảo mật theo mẫu, duplication, complexity | Lỗi hành vi trong các trường hợp đã kiểm thử, lỗi tích hợp và hồi quy | Sai lệch nghiệp vụ, vấn đề thiết kế, thiếu ngữ cảnh, khả năng hiểu và bảo trì |
| Bằng chứng đầu ra | Phát hiện gắn với quy tắc và vị trí mã, cùng các chỉ số phân tích | Kết quả pass/fail, log, assertion và coverage | Nhận xét, câu hỏi, yêu cầu chỉnh sửa và quyết định phê duyệt |
| Điểm mù chính | Không xác nhận đầy đủ hành vi thực tế hoặc ý nghĩa nghiệp vụ | Không bao phủ mọi đầu vào và trạng thái có thể xảy ra | Tốn thời gian, phụ thuộc vào kiến thức và sự chú ý của người review |
| Thời điểm phù hợp | Khi lưu/commit, khi mở hoặc cập nhật PR, trong CI | Khi commit/PR và ở các giai đoạn CI phù hợp với thời gian chạy | Trong quá trình review PR, sau khi có đủ ngữ cảnh và kết quả kiểm tra |

Ba hoạt động có thể phát hiện cùng một vấn đề từ các góc nhìn khác nhau. Chẳng hạn, một nhánh điều kiện phức tạp có thể được công cụ phân tích đánh dấu; bài kiểm thử có thể phát hiện một nhánh cho kết quả sai; người review có thể nhận ra chính sách nghiệp vụ được mã hóa trong nhánh đó đã lỗi thời. Việc có nhiều góc nhìn làm tăng khả năng phát hiện vấn đề và giúp xác định cách sửa phù hợp.

## 5. Ví dụ: kiểm tra một hàm xử lý rút tiền

Giả sử hệ thống có hàm kiểm tra số tiền người dùng muốn rút:

```javascript
function canWithdraw(balance, amount) {
  return amount <= balance;
}
```

Hàm trên có cú pháp hợp lệ và có thể vượt qua các quy tắc định dạng cơ bản. Tuy nhiên, nếu nghiệp vụ yêu cầu số tiền rút phải lớn hơn 0, hàm vẫn trả về `true` khi `amount` là số âm.

Ba cách đánh giá có thể đóng góp như sau:

1. **Phân tích tĩnh:** kiểm tra kiểu dữ liệu, quy tắc mã và các dấu hiệu lỗi mà bộ quy tắc hỗ trợ. Một cấu hình thông thường có thể không biết rằng số tiền âm bị cấm theo nghiệp vụ, nên không nhất thiết phát hiện được vấn đề này.
2. **Kiểm thử tự động:** thêm trường hợp `canWithdraw(500, -100)` phải trả về `false`. Bài kiểm thử sẽ thất bại với phần cài đặt hiện tại, qua đó chỉ ra hành vi sai ở đầu vào cụ thể.
3. **Đánh giá mã thủ công:** người review đối chiếu hàm với quy tắc rút tiền, nhận ra điều kiện số tiền dương chưa được kiểm tra và đề nghị bổ sung cả xử lý lẫn kiểm thử cho số âm, số 0 và số tiền vượt số dư.

Sau khi sửa, có thể viết lại hàm như sau:

```javascript
function canWithdraw(balance, amount) {
  return amount > 0 && amount <= balance;
}
```

Ví dụ này cho thấy một lỗi nghiệp vụ có thể không bị công cụ tĩnh nhận diện, nhưng được phát hiện bởi kiểm thử có trường hợp phù hợp hoặc bởi người review hiểu yêu cầu. Ngược lại, phân tích tĩnh vẫn rất hữu ích để phát hiện các lỗi phổ biến và vấn đề cấu trúc trên diện rộng mà không cần viết một bài kiểm thử riêng cho từng quy tắc.

## 6. Kết hợp trong commit, pull request và CI

Một luồng kiểm tra liên tục có thể tổ chức theo các bước sau:

1. **Khi phát triển và trước commit:** chạy formatter, linter, kiểm tra kiểu và unit test nhanh. Phản hồi sớm giúp tác giả sửa vấn đề ngay tại máy của mình.
2. **Khi mở hoặc cập nhật PR:** CI chạy các kiểm tra tĩnh và bộ kiểm thử phù hợp. Công cụ phân tích chất lượng thu thập các phát hiện cùng chỉ số như coverage, duplication và complexity.
3. **Đánh giá quality gate:** quality gate tổng hợp các điều kiện chất lượng đã cấu hình để xác định thay đổi có đạt ngưỡng chấp nhận hay không. Nhóm nên ưu tiên điều kiện cho mã mới để tránh biến toàn bộ nợ kỹ thuật cũ thành rào cản cho mọi thay đổi, đồng thời có kế hoạch xử lý phần tồn đọng.
4. **Review thủ công:** người review xem xét yêu cầu, thiết kế, tác động và chất lượng kiểm thử. Kết quả CI giúp họ tập trung vào những điểm cần phán đoán và những phát hiện chưa được giải quyết.
5. **Trước khi hợp nhất:** xác nhận các kiểm tra bắt buộc đã đạt, các nhận xét cần xử lý đã được giải quyết và trạng thái PR đáp ứng chính sách của nhóm.

Trong quy trình này, **quality profile** và **quality gate** có vai trò khác nhau. Quality profile xác định những quy tắc phân tích nào được áp dụng; quality gate xác định tập điều kiện hoặc ngưỡng nào phải đạt để đánh giá chất lượng. Ví dụ, profile có thể bật quy tắc phát hiện lỗi tiềm ẩn và code smell, trong khi gate đặt ngưỡng cho tỷ lệ coverage trên mã mới hoặc tỷ lệ duplication. Cả hai cần được cấu hình minh bạch, thống nhất với tiêu chuẩn nhóm và điều chỉnh có kiểm soát.

Các chỉ số cần được diễn giải đúng phạm vi:

- **Coverage** phản ánh mức độ mã được thực thi trong bộ kiểm thử đã chạy; hãy xem cùng chất lượng assertion và các trường hợp biên.
- **Duplication** cho biết phần mã có cấu trúc lặp lại theo cách công cụ nhận diện; một số đoạn lặp có chủ ý vẫn có thể hợp lý, vì vậy cần xem ngữ cảnh trước khi trích xuất thành phần dùng chung.
- **Complexity** phản ánh độ phức tạp cấu trúc, chẳng hạn số đường đi hoặc nhánh quyết định; chỉ số cao có thể gợi ý hàm khó hiểu và khó kiểm thử, nhưng không tự động chứng minh mã sai.

Không nên tối ưu một chỉ số riêng lẻ bằng cách làm giảm giá trị thực của mã. Chẳng hạn, thêm assertion hời hợt chỉ để tăng coverage hoặc gom mã không liên quan vào một hàm dùng chung để giảm duplication có thể làm chất lượng tổng thể kém đi. Hãy kết hợp chỉ số với phát hiện cụ thể, yêu cầu sản phẩm và nhận định của người review.

## 7. Cách xử lý phát hiện và cảnh báo

Khi hệ thống báo vấn đề, nhóm cần xử lý theo bằng chứng và mức độ ảnh hưởng:

1. **Xác minh:** đọc vị trí mã, quy tắc, đường đi dữ liệu hoặc kết quả kiểm thử để hiểu điều kiện gây ra cảnh báo.
2. **Đánh giá tác động:** xác định khả năng xảy ra, hậu quả đối với người dùng, dữ liệu, bảo mật, vận hành và phạm vi ảnh hưởng.
3. **Chọn hành động:** sửa mã, bổ sung kiểm thử, thay đổi thiết kế hoặc ghi nhận ngoại lệ có lý do nếu phát hiện không áp dụng.
4. **Kiểm tra lại:** chạy lại kiểm tra liên quan và xác nhận cảnh báo đã được giải quyết mà không tạo lỗi hồi quy.
5. **Theo dõi xu hướng:** xem chất lượng mã mới qua các PR và các lần chạy CI để phát hiện vấn đề lặp lại, quy tắc chưa phù hợp hoặc khu vực cần cải thiện.

Không phải mọi cảnh báo đều có cùng mức ưu tiên. Lỗi có khả năng gây sai dữ liệu hoặc lỗ hổng bảo mật thường cần được xử lý trước vấn đề định dạng nhỏ. Tuy nhiên, không nên chỉ dựa vào nhãn mức độ nghiêm trọng do công cụ gán; cần xét thêm bối cảnh triển khai và tác động thực tế. Với kiểm thử thất bại, hãy tìm nguyên nhân gốc thay vì bỏ qua hoặc làm yếu assertion để pipeline chuyển sang trạng thái đạt.

## 8. Checklist áp dụng cho một pull request

- [ ] Các kiểm tra tĩnh bắt buộc đã chạy với quality profile phù hợp.
- [ ] Phát hiện nghiêm trọng đã được xác minh và xử lý hoặc có ngoại lệ được giải thích, phê duyệt theo quy trình.
- [ ] Kiểm thử tự động bao gồm hành vi chính, trường hợp biên và tình huống lỗi quan trọng.
- [ ] Coverage được đọc cùng với chất lượng assertion, không dùng riêng lẻ làm bằng chứng rằng tính năng đã được kiểm thử đầy đủ.
- [ ] Duplication và complexity được xem xét trong ngữ cảnh của phần mã thay đổi.
- [ ] Mô tả PR nêu mục tiêu, ảnh hưởng và cách kiểm chứng thay đổi.
- [ ] Người review đã xem xét logic nghiệp vụ, thiết kế, khả năng bảo trì và tác động vận hành.
- [ ] Quality gate và các kiểm tra bắt buộc đạt trước khi hợp nhất.

## Kết luận

Phân tích tĩnh trả lời câu hỏi **mã có vi phạm quy tắc hoặc chứa dấu hiệu rủi ro nào có thể nhận diện từ cấu trúc hay không**. Kiểm thử tự động trả lời **chương trình có hành xử đúng trong những tình huống đã kiểm tra hay không**. Đánh giá mã thủ công xem xét **thay đổi có đúng mục tiêu, hợp lý trong ngữ cảnh và dễ tiếp tục phát triển hay không**.

Khi phối hợp ba cách trong commit, PR và CI, nhóm có thể phát hiện vấn đề sớm, sử dụng quality profile và quality gate nhất quán, diễn giải đúng các chỉ số coverage, duplication, complexity và đưa ra quyết định hợp nhất dựa trên nhiều loại bằng chứng.

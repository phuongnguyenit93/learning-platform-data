# Hoàn tất kiểm thử, lưu đầu ra và ghi nhận bài học

Một đợt kiểm thử không kết thúc chỉ vì nhóm đã chạy hết các test case trong danh sách. Trước khi đóng hoạt động kiểm thử, nhóm cần xác nhận mục tiêu và tiêu chí hoàn tất, đánh giá kết quả thực tế, xử lý hoặc công khai các lỗi còn mở, ghi nhận rủi ro chưa được kiểm soát, lưu lại bằng chứng cần thiết và chia sẻ những điều đã học được. Những công việc này giúp người ra quyết định hiểu sản phẩm đã được kiểm tra đến đâu, giới hạn của kết luận là gì và nhóm cần cải thiện điều gì ở lần tiếp theo.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào giai đoạn hoàn tất: tổng hợp đầu ra, bảo quản testware, báo cáo kết quả và chuyển kinh nghiệm thành hành động cải tiến.

Sau bài học, người học có thể:

- Phân biệt hoàn tất thực thi kiểm thử với đóng hoạt động kiểm thử và xác định tiêu chí kết thúc phù hợp.
- Đánh giá trạng thái test case, mức bao phủ, defect và rủi ro còn lại dựa trên bằng chứng.
- Chuẩn bị báo cáo tổng kết kiểm thử có phạm vi, kết quả, giới hạn và khuyến nghị rõ ràng.
- Lưu trữ testware và bằng chứng có phiên bản, có thể tìm lại, tái lập và bảo vệ.
- Tổ chức buổi tổng kết, phân tích nguyên nhân và ghi nhận bài học không đổ lỗi.
- Chuyển phát hiện thành hành động cải tiến có người phụ trách, thời hạn và cách đo kết quả.

## 1. Vì sao phải hoàn tất kiểm thử có chủ đích?

Kết quả kiểm thử là một phần của thông tin ra quyết định về chất lượng và rủi ro. Một bảng có 98% test case Pass không tự chứng minh bản phát hành an toàn nếu 2% còn lại là các trường hợp bảo mật hoặc thanh toán quan trọng. Ngược lại, một số test case chưa chạy vì không thuộc phạm vi của bản phát hành có thể không phải là vấn đề nếu lý do và tác động đã được đánh giá, phê duyệt.

Hoàn tất kiểm thử có chủ đích giúp trả lời các câu hỏi:

- Nhóm đã kiểm tra những yêu cầu, chức năng, cấp độ và đặc tính chất lượng nào?
- Những gì đã chạy, chưa chạy, bị chặn hoặc không còn áp dụng?
- Kết quả có đáp ứng tiêu chí hoàn tất đã thống nhất không?
- Defect nào đã sửa và xác nhận lại, defect nào còn mở hoặc được chấp nhận tạm thời?
- Rủi ro nào vẫn tồn tại và ai có thẩm quyền chấp nhận rủi ro đó?
- Bằng chứng nào cần giữ để điều tra, kiểm toán, bảo trì hoặc tái kiểm thử?
- Nhóm đã học được điều gì và hành động cải tiến tiếp theo là gì?

Nếu không tổng kết, thông tin thường nằm rải rác trong công cụ quản lý test, hệ thống theo dõi lỗi, log, tin nhắn và trí nhớ của từng người. Khi có sự cố sau phát hành, nhóm khó xác định phiên bản nào đã được kiểm thử, môi trường nào được dùng và vì sao một rủi ro đã được chấp nhận.

## 2. Phân biệt hoàn tất kiểm thử và đóng hoạt động kiểm thử

Hai khái niệm này có liên quan nhưng không đồng nghĩa:

- **Hoàn tất thực thi kiểm thử (test completion):** đánh giá công việc kiểm thử đã thực hiện so với kế hoạch và tiêu chí kết thúc. Nhóm xác định mức độ hoàn thành, kết quả, sai lệch và rủi ro.
- **Đóng hoạt động kiểm thử (test closure):** thực hiện các công việc sau khi kiểm thử kết thúc, chẳng hạn tổng hợp báo cáo, lưu trữ testware, bàn giao thông tin, ghi nhận bài học và giải phóng môi trường hoặc tài nguyên theo quy trình.

Một hoạt động có thể đạt tiêu chí hoàn tất nhưng vẫn cần thời gian để lưu hồ sơ và tổ chức retrospective. Ngược lại, việc đã lưu báo cáo không có nghĩa hoạt động kiểm thử đã đạt tiêu chí hoàn tất.

### 2.1. Xác định tiêu chí hoàn tất từ đầu

Tiêu chí kết thúc kiểm thử (exit criteria) nên được thống nhất khi lập kế hoạch, không đợi đến ngày phát hành mới nghĩ ra. Tiêu chí cần phù hợp với mục tiêu, cấp độ kiểm thử, mức rủi ro và điều kiện dự án.

Ví dụ tiêu chí cho một đợt kiểm thử hệ thống:

- Tất cả yêu cầu ưu tiên cao trong phạm vi phát hành đã có test case và kết quả thực thi.
- Các kịch bản rủi ro rất cao đã được kiểm tra trong môi trường và dữ liệu đại diện.
- Không còn defect ở mức nghiêm trọng bị chặn phát hành theo chính sách của tổ chức; defect còn mở có quyết định xử lý và người chấp nhận rõ ràng.
- Các bản sửa liên quan đã được kiểm thử xác nhận và các vùng có nguy cơ hồi quy đã được kiểm tra.
- Các chỉ số hiệu năng, bảo mật hoặc độ tin cậy thuộc phạm vi đạt ngưỡng đã thống nhất, hoặc sai lệch có đánh giá rủi ro được phê duyệt.
- Các trường hợp bị chặn hoặc chưa chạy đều có lý do, tác động và kế hoạch xử lý.
- Bằng chứng, báo cáo và liên kết truy vết cần thiết đã sẵn sàng.

Không phải dự án nào cũng cần tất cả tiêu chí trên. Một thay đổi nhỏ trong thư viện nội bộ có thể có phạm vi kiểm thử khác với hệ thống xử lý dữ liệu nhạy cảm. Điều quan trọng là tiêu chí phải đo được, được thống nhất trước và có thể giải thích khi có ngoại lệ.

### 2.2. Tiêu chí bắt đầu và tiêu chí kết thúc

Tiêu chí bắt đầu (entry criteria) xác định điều kiện tối thiểu để bắt đầu một hoạt động kiểm thử, ví dụ build đã triển khai, môi trường sẵn sàng, dữ liệu đã chuẩn bị và yêu cầu đủ rõ. Tiêu chí kết thúc xác định điều kiện để kết luận hoạt động đã hoàn thành ở mức chấp nhận được.

| Loại tiêu chí | Ví dụ | Khi không đạt |
| --- | --- | --- |
| Bắt đầu | Build đúng phiên bản đã bàn giao và có thể triển khai. | Tạm hoãn, ghi nhận blocker và người xử lý. |
| Bắt đầu | Dữ liệu, tài khoản và quyền kiểm thử đã sẵn sàng. | Bổ sung dữ liệu hoặc sửa cấu hình trước khi chạy. |
| Kết thúc | Tất cả kịch bản rủi ro cao đã có kết quả. | Chạy bổ sung hoặc ghi rõ rủi ro chưa có bằng chứng. |
| Kết thúc | Defect nghiêm trọng đã được xử lý theo chính sách. | Không tự kết luận đạt; chuyển quyết định tới người có thẩm quyền. |
| Kết thúc | Kết quả, sai lệch và bằng chứng đã được báo cáo. | Hoàn thiện hồ sơ và readback các đầu ra quan trọng. |

Tiêu chí kết thúc không phải lời hứa rằng sản phẩm hoàn toàn không còn lỗi. Kiểm thử chỉ cung cấp bằng chứng trong phạm vi và điều kiện đã thực hiện. Báo cáo cần nêu rõ giới hạn đó.

## 3. Chốt trạng thái thực thi và kết quả

Trước khi tổng hợp, người phụ trách cần kiểm tra trạng thái từng test case hoặc lần chạy. Các trạng thái phổ biến gồm:

| Trạng thái | Ý nghĩa | Cách xử lý khi tổng kết |
| --- | --- | --- |
| **Pass** | Kết quả thực tế phù hợp với kết quả mong đợi trong điều kiện đã ghi. | Lưu bằng chứng và phiên bản chạy. |
| **Fail** | Có khác biệt được xác nhận giữa kết quả thực tế và mong đợi. | Tạo hoặc liên kết defect; ghi mức ảnh hưởng và bằng chứng. |
| **Blocked** | Không thể thực hiện hoặc kết luận do phụ thuộc, môi trường, dữ liệu hay lỗi chặn. | Ghi nguyên nhân, tác động, người xử lý và điều kiện chạy lại. |
| **Not run** | Chưa thực hiện trong đợt kiểm thử này. | Ghi lý do và đánh giá rủi ro của phần chưa chạy. |
| **Not applicable** | Trường hợp không áp dụng cho phạm vi hoặc cấu hình hiện tại. | Ghi căn cứ loại trừ và người xác nhận khi cần. |
| **Inconclusive** | Đã thực hiện nhưng bằng chứng chưa đủ để kết luận. | Điều tra, bổ sung oracle hoặc chạy lại với điều kiện được kiểm soát. |

Tên trạng thái có thể khác nhau giữa các công cụ. Nhóm cần có quy ước chung để tránh việc cùng một trạng thái được hiểu khác nhau.

### 3.1. Phân biệt test case, test run và defect

Một test case mô tả điều cần kiểm tra. Một test run là lần thực thi test case trên một phiên bản, môi trường và bộ dữ liệu cụ thể. Một test case có thể Pass trong build này và Fail trong build khác; vì vậy không nên ghi đè lịch sử lần chạy trước bằng kết quả mới.

Defect là một hồ sơ về khiếm khuyết được phát hiện hoặc nghi ngờ. Một defect có thể được phát hiện bởi nhiều test run, và một test run có thể liên quan đến nhiều defect. Liên kết hai chiều giúp người đọc hiểu phạm vi ảnh hưởng và trạng thái xác nhận.

Khi test case Fail, hãy xác minh rằng test basis, test data, môi trường và cách thực hiện đều đúng trước khi kết luận sản phẩm có defect. Nếu chính dữ liệu hoặc môi trường sai, kết quả có thể là lỗi thiết lập kiểm thử. Nếu oracle chưa rõ, trạng thái phù hợp có thể là Inconclusive cho đến khi được làm rõ.

### 3.2. Xử lý test không ổn định

Test không ổn định (flaky test) cho kết quả khác nhau khi chạy lại trong điều kiện tưởng như tương đương. Nguyên nhân có thể là race condition, phụ thuộc thời gian, dữ liệu dùng chung, mạng, thứ tự thực thi hoặc đồng bộ không đầy đủ.

Không nên tự động chạy lại cho đến khi thấy Pass rồi ghi nhận Pass như thể lần đầu thành công. Cần giữ lịch sử các lần chạy, ghi số lần thử, điều kiện, tỷ lệ tái hiện và cách xử lý. Nếu nhóm quyết định tạm loại test khỏi cổng phát hành, phải ghi lý do, rủi ro và người chấp thuận; sau đó tạo hành động sửa test hoặc sản phẩm.

## 4. Tổng hợp đầu ra kiểm thử

Đầu ra kiểm thử (test outputs/testware) là các sản phẩm được tạo ra hoặc cập nhật trong quá trình kiểm thử. Tùy dự án, chúng có thể gồm:

| Nhóm đầu ra | Ví dụ | Giá trị khi đóng kiểm thử |
| --- | --- | --- |
| Kế hoạch và phạm vi | Test plan, lịch, phạm vi, tiêu chí bắt đầu/kết thúc, phân công. | Cho biết mục tiêu ban đầu và các thay đổi đã được thống nhất. |
| Cơ sở kiểm thử | Yêu cầu, user story, quy tắc nghiệp vụ, tiêu chí chấp nhận, hợp đồng API. | Giải thích test case dựa trên điều gì. |
| Thiết kế kiểm thử | Test condition, test case, test data, test procedure, test charter. | Cho biết nhóm dự định kiểm tra điều gì và bằng cách nào. |
| Tài sản tự động hóa | Mã test, cấu hình pipeline, fixture, script tạo dữ liệu, báo cáo chạy. | Hỗ trợ tái sử dụng và kiểm thử hồi quy. |
| Môi trường và cấu hình | Phiên bản build, cấu hình dịch vụ, trình duyệt, thiết bị, sơ đồ tích hợp. | Giúp tái lập điều kiện đã kiểm tra. |
| Kết quả thực thi | Trạng thái từng test run, log, ảnh, video, trace, số đo. | Cung cấp bằng chứng cho kết luận. |
| Quản lý defect | Báo cáo lỗi, liên kết test run, trạng thái sửa và xác nhận. | Theo dõi khiếm khuyết và tác động còn lại. |
| Báo cáo và quyết định | Test summary report, đánh giá rủi ro, biên bản chấp nhận rủi ro. | Hỗ trợ quyết định phát hành hoặc tiếp tục xử lý. |
| Cải tiến | Retrospective, bài học, hành động cải tiến. | Giúp quy trình sau tốt hơn. |

Không phải mọi dự án đều cần lưu mọi loại tài liệu. Hãy lưu những gì có giá trị để giải thích quyết định, tái hiện kết quả, đáp ứng quy định và hỗ trợ bảo trì. Tránh tạo hồ sơ chỉ để đủ số lượng nếu không ai biết cách dùng hoặc duy trì chúng.

### 4.1. Thông tin tối thiểu của một bằng chứng

Một ảnh chụp màn hình hoặc log đứng riêng thường không đủ để giải thích một kết quả. Khi lưu bằng chứng, hãy ghi kèm metadata phù hợp:

- Mã yêu cầu, test case, test run và defect liên quan.
- Phiên bản ứng dụng, commit hoặc build đã kiểm tra.
- Ngày giờ, múi giờ và người hoặc hệ thống thực thi.
- Môi trường, cấu hình, thiết bị, trình duyệt và phiên bản phụ thuộc liên quan.
- Dữ liệu và tiền điều kiện; dữ liệu nhạy cảm phải được che hoặc thay bằng dữ liệu giả lập.
- Kết quả mong đợi, kết quả thực tế và trạng thái.
- Tệp bằng chứng, log hoặc trace cùng cách truy cập.
- Ghi chú về sai lệch, giới hạn và lần chạy lại nếu có.

Ví dụ, “ảnh màn hình lỗi đăng ký” không cho biết lỗi xảy ra trên build nào, với tài khoản ở trạng thái gì hay thao tác nào đã được thực hiện. Một bản ghi có đủ metadata cho phép đồng nghiệp tái hiện và điều tra.

## 5. Viết báo cáo tổng kết kiểm thử

Báo cáo tổng kết kiểm thử (test summary report) truyền đạt kết quả của một đợt hoặc cấp độ kiểm thử cho người cần ra quyết định. Báo cáo nên ngắn gọn ở phần điều hành, nhưng phải có đủ liên kết và chi tiết để người đọc kiểm tra khi cần.

### 5.1. Cấu trúc báo cáo

Một báo cáo thực dụng có thể gồm:

1. **Thông tin chung:** sản phẩm, phiên bản, đợt kiểm thử, cấp độ, thời gian, người phụ trách và môi trường.
2. **Mục tiêu và phạm vi:** chức năng, yêu cầu, đặc tính chất lượng và khu vực được kiểm tra.
3. **Phạm vi thay đổi:** nội dung đã thêm, bỏ, hoãn hoặc thay đổi so với kế hoạch; nêu lý do.
4. **Phương pháp:** loại kiểm thử, kỹ thuật, công cụ, dữ liệu và điều kiện thực thi quan trọng.
5. **Kết quả:** số lượng và trạng thái test case, mức bao phủ, kết quả đo và xu hướng nếu có.
6. **Defect:** lỗi theo mức độ nghiêm trọng, trạng thái, vùng ảnh hưởng và những lỗi còn mở.
7. **Rủi ro còn lại:** trường hợp chưa chạy, giới hạn môi trường, vấn đề chưa giải quyết và tác động dự kiến.
8. **Sai lệch so với kế hoạch:** lịch, nguồn lực, phạm vi, môi trường hoặc tiêu chí đã thay đổi.
9. **Khuyến nghị và quyết định cần có:** điều kiện để tiếp tục, phát hành, hoãn hoặc chấp nhận rủi ro.
10. **Liên kết bằng chứng:** dashboard, test run, defect, log, báo cáo hiệu năng và kho testware.

### 5.2. Ví dụ số liệu và cách diễn giải

Giả sử một đợt kiểm thử có 120 test case trong phạm vi:

| Trạng thái | Số lượng |
| --- | ---: |
| Pass | 104 |
| Fail | 6 |
| Blocked | 4 |
| Not run | 3 |
| Not applicable | 3 |
| **Tổng** | **120** |

Tỷ lệ thực thi có thể được tính theo số test case đã thực thi chia cho số test case áp dụng trong phạm vi. Nếu Pass, Fail, Blocked và Inconclusive được xem là đã có lần thực thi, cần nêu rõ quy ước. Không nên tự động tính Not applicable hoặc Not run vào cùng mẫu số mà không giải thích.

Ví dụ, nếu 3 trường hợp Not applicable đã được phê duyệt loại khỏi mẫu số thì có 117 trường hợp áp dụng. Trong đó 114 đã được thực thi (104 Pass + 6 Fail + 4 Blocked), tỷ lệ thực thi là khoảng 97,4%. Tuy nhiên, chỉ 104 trường hợp Pass; các trường hợp Fail và Blocked vẫn cần được đánh giá. Một tỷ lệ thực thi cao không đồng nghĩa đạt chất lượng.

Khi báo cáo, hãy ghi cả tử số và mẫu số, quy tắc tính, phạm vi và trạng thái bị loại trừ. Một con số phần trăm không có định nghĩa dễ gây hiểu nhầm.

### 5.3. Mẫu báo cáo tổng kết

Mẫu dưới đây có thể điều chỉnh theo quy trình của tổ chức:

```text
BÁO CÁO TỔNG KẾT KIỂM THỬ

Sản phẩm / phiên bản:
Đợt kiểm thử / cấp độ:
Thời gian:
Môi trường:
Người phụ trách:

1. Mục tiêu và phạm vi
- Mục tiêu:
- Yêu cầu / rủi ro trong phạm vi:
- Nội dung ngoài phạm vi và lý do:

2. Phương pháp và điều kiện
- Loại kiểm thử, kỹ thuật:
- Công cụ và phiên bản:
- Dữ liệu, cấu hình và điều kiện tải:

3. Kết quả thực thi
- Tổng số test case áp dụng:
- Pass / Fail / Blocked / Not run / Inconclusive:
- Quy tắc tính tỷ lệ:
- Yêu cầu và rủi ro chưa có bằng chứng:

4. Defect
- Mức nghiêm trọng và trạng thái:
- Defect đã sửa và xác nhận:
- Defect còn mở / được hoãn:

5. Sai lệch và giới hạn
- Sai lệch so với kế hoạch:
- Giới hạn môi trường / dữ liệu / công cụ:
- Ảnh hưởng đến kết luận:

6. Rủi ro còn lại và quyết định
- Rủi ro:
- Tác động / khả năng xảy ra:
- Biện pháp giảm thiểu:
- Người chấp nhận và thời hạn xem xét:

7. Khuyến nghị
- Điều kiện cần hoàn thành:
- Quyết định cần người có thẩm quyền:

8. Liên kết hồ sơ
- Kế hoạch / test run / dashboard:
- Defect:
- Bằng chứng / kho testware:
- Bài học / hành động cải tiến:
```

### 5.4. Viết kết luận có giới hạn rõ ràng

Tránh các câu như “đã kiểm thử đầy đủ”, “không còn lỗi” hoặc “sản phẩm chắc chắn an toàn” nếu bằng chứng không thể hỗ trợ kết luận đó. Thay vào đó, hãy nêu phạm vi và điều kiện:

> Trong build `release-2026.12.1`, 117 yêu cầu/test condition áp dụng thuộc phạm vi đã được đối chiếu. Có 114 trường hợp đã thực thi, gồm 104 Pass, 6 Fail và 4 Blocked. Các kịch bản rủi ro cao về phân quyền và sức chứa đã chạy trên môi trường staging theo cấu hình được ghi trong hồ sơ. Còn hai defect mức trung bình đang mở và một kịch bản tích hợp bị Blocked do dịch vụ thanh toán thử nghiệm không khả dụng. Khuyến nghị phát hành phụ thuộc vào quyết định xử lý các defect và chấp nhận rõ ràng rủi ro tích hợp chưa có bằng chứng.

Ví dụ này giúp người đọc hiểu kết quả, giới hạn và quyết định cần có. Số liệu chỉ là giả định minh họa, không phải ngưỡng chung cho mọi dự án.

## 6. Đánh giá defect và rủi ro còn lại

Đóng một đợt kiểm thử không có nghĩa mọi defect phải được sửa ngay. Một số defect có thể được hoãn hoặc chấp nhận theo quy trình quản lý rủi ro. Tuy nhiên, mỗi defect còn mở cần được đánh giá và ghi nhận rõ.

### 6.1. Rà soát trạng thái defect

Các câu hỏi cần đặt ra:

- Defect đã được tái hiện và xác nhận chưa?
- Bản sửa đã được triển khai trên đúng build cần đánh giá chưa?
- Kiểm thử xác nhận (confirmation testing/retesting) đã chứng minh lỗi được sửa chưa?
- Kiểm thử hồi quy đã kiểm tra các vùng có thể bị ảnh hưởng chưa?
- Defect đã được đóng, mở lại, hoãn, chấp nhận hay chuyển giao cho nhóm khác?
- Có defect trùng, thiếu bằng chứng hoặc chưa xác định nguyên nhân không?
- Ai chịu trách nhiệm cho bước tiếp theo và khi nào cần xem xét lại?

Severity mô tả mức độ nghiêm trọng của tác động; priority mô tả thứ tự cần xử lý. Hai thuộc tính này không thay thế nhau. Một lỗi có severity cao cần được xem xét nghiêm túc ngay cả khi chỉ xuất hiện hiếm; một lỗi có priority cao có thể cần xử lý sớm vì sắp đến một mốc nghiệp vụ quan trọng.

### 6.2. Ghi nhận rủi ro tồn dư

Rủi ro tồn dư (residual risk) là phần rủi ro còn lại sau khi đã áp dụng biện pháp kiểm soát và kiểm thử. Ví dụ:

- Một luồng thanh toán phụ thuộc nhà cung cấp thử nghiệm chưa hoạt động nên chưa có bằng chứng tích hợp đầy đủ.
- Một trình duyệt ít người dùng trong ma trận hỗ trợ chưa được kiểm tra trên build mới.
- Một defect mức trung bình được hoãn vì có phương án thao tác thay thế.
- Một kiểm tra tải lớn chưa chạy do môi trường không đủ năng lực.

Mỗi rủi ro nên ghi ít nhất: mô tả, nguyên nhân hoặc điều kiện, khả năng xảy ra, tác động, phạm vi bị ảnh hưởng, bằng chứng hiện có, biện pháp giảm thiểu, chủ sở hữu và thời điểm đánh giá lại.

Người kiểm thử có trách nhiệm cung cấp thông tin và khuyến nghị dựa trên bằng chứng. Việc chấp nhận rủi ro phát hành phải do vai trò có thẩm quyền theo quy trình của tổ chức quyết định. Không được biến “test đã xong” thành quyết định chấp nhận rủi ro thay cho chủ sở hữu sản phẩm.

### 6.3. Rủi ro chưa kiểm thử không phải rủi ro bằng không

Nếu một test case chưa chạy, nhóm chưa có bằng chứng về hành vi trong điều kiện đó. Không được suy ra sản phẩm sẽ thất bại, nhưng cũng không được coi là đã đạt. Hãy ghi rõ vì sao chưa kiểm thử, xác suất và hậu quả tiềm tàng, các biện pháp thay thế và điều kiện cần để bổ sung bằng chứng.

## 7. Đánh giá độ bao phủ và chỉ số kiểm thử

Chỉ số giúp tóm tắt thông tin nhưng cần được diễn giải theo mục tiêu và rủi ro. Một số chỉ số thường dùng:

| Chỉ số | Cách hiểu | Giới hạn cần lưu ý |
| --- | --- | --- |
| Bao phủ yêu cầu | Tỷ lệ yêu cầu trong phạm vi có test case hoặc bằng chứng tương ứng. | Yêu cầu có test case chưa chắc test case đã chạy hoặc kiểm tra đúng. |
| Bao phủ rủi ro | Tỷ lệ rủi ro đã có hoạt động kiểm thử phù hợp và bằng chứng. | Phụ thuộc cách nhận diện, chấm điểm và trọng số rủi ro. |
| Tỷ lệ thực thi | Số trường hợp đã thực thi so với số trường hợp áp dụng theo quy ước. | Không phản ánh kết quả Pass hay chất lượng của oracle. |
| Tỷ lệ Pass | Số trường hợp Pass chia cho mẫu số được định nghĩa. | Có thể cao dù test quan trọng chưa chạy hoặc bị loại khỏi mẫu số. |
| Defect theo mức nghiêm trọng | Số defect theo severity và trạng thái. | Số lượng phụ thuộc phạm vi, khả năng phát hiện và cách phân loại. |
| Tỷ lệ tái mở defect | Số defect đã đóng nhưng mở lại so với mẫu số đã thống nhất. | Cần xem nguyên nhân, loại lỗi và cách xác nhận sửa. |
| Bao phủ cấu trúc | Mức câu lệnh, nhánh hoặc điều kiện đã được thực thi. | Mã được thực thi không chứng minh kết quả đúng hoặc yêu cầu đầy đủ. |

### 7.1. Công thức cần ghi rõ mẫu số

Ví dụ, tỷ lệ Pass có thể được tính như sau:

\[
\text{Tỷ lệ Pass} = \frac{\text{Số test case Pass}}{\text{Số test case đã có kết quả kết luận}} \times 100\%
\]

Nếu nhóm loại Blocked, Not run hoặc Not applicable khỏi mẫu số, cần nêu điều đó trong báo cáo. Không nên so sánh tỷ lệ giữa hai đợt kiểm thử khi định nghĩa mẫu số khác nhau.

Bao phủ yêu cầu có thể tính:

\[
\text{Bao phủ yêu cầu} = \frac{\text{Số yêu cầu có bằng chứng kiểm thử}}{\text{Tổng số yêu cầu áp dụng trong phạm vi}} \times 100\%
\]

Định nghĩa “có bằng chứng” cần được thống nhất. Một test case mới được viết nhưng chưa chạy không tương đương với một yêu cầu đã được kiểm chứng trên build cụ thể.

### 7.2. Bao phủ theo rủi ro

Để tránh coi mọi yêu cầu có trọng số như nhau, nhóm có thể dùng trọng số rủi ro. Ví dụ:

\[
\text{Bao phủ rủi ro} = \frac{\sum \text{trọng số rủi ro của mục đã có bằng chứng phù hợp}}{\sum \text{trọng số rủi ro của mọi mục trong phạm vi}} \times 100\%
\]

Giả sử ba rủi ro có trọng số 5, 3 và 1. Hai rủi ro đầu đã được kiểm thử phù hợp; rủi ro cuối chưa có bằng chứng. Bao phủ rủi ro theo cách tính này là `(5 + 3) / (5 + 3 + 1)`, xấp xỉ 88,9%. Con số này không có nghĩa sản phẩm đạt 88,9% chất lượng. Nó chỉ tóm tắt tỷ trọng rủi ro đã có bằng chứng theo mô hình đã chọn.

Khi dùng trọng số, cần ghi cách chấm điểm, người xác nhận và thời điểm đánh giá. Thay đổi phạm vi hoặc mức tác động có thể làm thay đổi kết quả. Không nên dùng một chỉ số duy nhất để tự động quyết định phát hành.

### 7.3. Dùng chỉ số để tìm câu hỏi, không để che vấn đề

Một dashboard tốt giúp người đọc phát hiện vùng cần điều tra. Ví dụ, tỷ lệ Pass tăng nhưng số test bị Blocked cũng tăng có thể cho thấy môi trường chưa ổn định. Defect giảm có thể do sản phẩm tốt hơn, nhưng cũng có thể do phạm vi kiểm thử nhỏ hơn. Bao phủ mã cao có thể đi cùng chất lượng oracle thấp.

Hãy kết hợp chỉ số với ví dụ cụ thể, xu hướng, phạm vi, mức rủi ro và bằng chứng. Không dùng số lượng defect để xếp hạng năng suất cá nhân; cách làm đó có thể khiến người kiểm thử ngại báo lỗi hoặc tạo động cơ ghi nhận thiếu trung thực.

## 8. Lưu trữ testware và bằng chứng

Lưu trữ giúp nhóm tìm lại, tái sử dụng và tái lập kết quả. Việc lưu cần được thực hiện có tổ chức, theo quyền truy cập và thời hạn lưu của tổ chức.

### 8.1. Chọn những gì cần lưu

Thông thường nên giữ các tài sản có giá trị cho:

- Giải thích quyết định chất lượng và phát hành.
- Tái hiện một failure hoặc điều tra incident.
- Chạy lại kiểm thử xác nhận và hồi quy.
- Bảo trì hệ thống sau khi nhóm hoặc nhà cung cấp thay đổi.
- Đáp ứng yêu cầu kiểm toán, hợp đồng hoặc quy định.
- Đào tạo và cải thiện quy trình.

Không phải mọi file tạm đều cần lưu dài hạn. Các log dung lượng lớn, dữ liệu tạm và ảnh trùng lặp có thể được quản lý theo chính sách vòng đời. Hãy xác định rõ loại hồ sơ nào là bản chính thức, loại nào chỉ là dữ liệu tạm và khi nào được phép xóa.

### 8.2. Cấu trúc và quy ước đặt tên

Một cách tổ chức dễ tìm là phân nhóm theo sản phẩm, phiên bản, đợt kiểm thử và loại đầu ra. Ví dụ:

```text
test-archive/
  course-platform/
    release-2026.12.1/
      test-plan/
      test-cases/
      execution-results/
      defects/
      performance/
      security/
      environment/
      summary-report/
      lessons-learned/
```

Đây là cấu trúc minh họa. Dự án nên dùng kho lưu trữ được tổ chức hỗ trợ, quyền truy cập phù hợp và liên kết ổn định. Không lưu hồ sơ nhạy cảm vào thư mục chia sẻ công khai hoặc thiết bị cá nhân không được quản lý.

Tên file nên có thông tin đủ phân biệt, chẳng hạn sản phẩm, build, loại kiểm thử, ngày hoặc mã run. Tránh tên chung như `final-report-new-v2-final.docx` khiến người đọc không biết bản nào là chính thức.

### 8.3. Phiên bản và khả năng tái lập

Khi lưu testware, ghi rõ phiên bản và quan hệ giữa các thành phần:

- Test case hoặc script thuộc phiên bản nào?
- Build nào đã được kiểm tra?
- Dữ liệu được tạo bằng script hay chuẩn bị thủ công?
- Cấu hình môi trường và phiên bản dịch vụ phụ thuộc là gì?
- Kết quả này tương ứng với lần chạy nào?
- Bằng chứng có được tạo lại sau khi sửa lỗi không?

Nếu test script thay đổi sau khi thực thi, cần giữ liên kết đến revision đã dùng cho lần chạy trước. Nếu chỉ giữ bản mới nhất, nhóm có thể không tái tạo được kết quả cũ.

### 8.4. Bảo vệ dữ liệu và quyền truy cập

Log, ảnh chụp, video, request/response và dữ liệu kiểm thử có thể chứa thông tin cá nhân, token, mật khẩu, khóa API hoặc dữ liệu kinh doanh. Trước khi lưu hoặc chia sẻ:

- Dùng dữ liệu tổng hợp hoặc đã ẩn danh khi có thể.
- Che bí mật và thông tin cá nhân không cần thiết.
- Hạn chế quyền đọc theo vai trò và mục đích.
- Mã hóa theo chính sách lưu trữ và truyền dữ liệu của tổ chức.
- Ghi nhận thời hạn lưu, quy trình xóa và yêu cầu pháp lý liên quan.
- Không đưa bí mật vào tên file, commit, báo cáo hoặc ảnh chụp.

Không nên giữ toàn bộ dữ liệu sản xuất chỉ vì nó tiện cho việc tái hiện. Chỉ lưu dữ liệu tối thiểu cần thiết và có căn cứ cho phép.

## 9. Bàn giao và giải phóng môi trường

Sau khi tổng kết, nhóm cần bàn giao thông tin cho các bên tiếp tục chịu trách nhiệm: nhóm phát triển, vận hành, hỗ trợ, quản lý sản phẩm hoặc nhóm kiểm thử bảo trì.

Thông tin bàn giao có thể gồm:

- Phiên bản đã kiểm tra và kết luận có phạm vi.
- Các defect còn mở, người phụ trách và cách giảm thiểu tạm thời.
- Rủi ro đã được chấp nhận, người chấp nhận và ngày xem xét lại.
- Những kịch bản cần chạy sau triển khai hoặc trong giai đoạn theo dõi.
- Dashboard, log, runbook và liên kết tới kho testware.
- Cấu hình đặc biệt hoặc giới hạn môi trường có thể ảnh hưởng kết quả.

Nếu môi trường kiểm thử cần được giải phóng, hãy xác nhận trước khi xóa dữ liệu hoặc tắt dịch vụ:

1. Bằng chứng và dữ liệu cần giữ đã được lưu.
2. Các nhóm phụ thuộc đã biết thời điểm môi trường ngừng hoạt động.
3. Bí mật, tài khoản tạm và quyền truy cập không còn cần thiết đã được thu hồi theo quy trình.
4. Tài nguyên dùng chung không bị ảnh hưởng ngoài dự kiến.
5. Có cách tái tạo môi trường nếu cần điều tra hoặc chạy lại.

Không xóa môi trường hoặc dữ liệu trước khi xác định chúng không còn cần cho điều tra, kiểm toán hoặc kiểm thử tiếp theo. Việc giải phóng nên theo quyền và quy trình vận hành của tổ chức.

## 10. Ghi nhận bài học và cải tiến liên tục

Bài học kinh nghiệm (lessons learned) là những phát hiện có thể giúp nhóm làm tốt hơn ở dự án hoặc chu kỳ tiếp theo. Chúng nên được ghi nhận trong suốt quá trình, sau đó tổng hợp khi kết thúc một mốc, một đợt kiểm thử hoặc một dự án.

Mục tiêu là cải thiện hệ thống làm việc, không tìm người để quy trách nhiệm. Một defect có thể xuất phát từ yêu cầu mơ hồ, thiết kế thiếu trường hợp biên, môi trường không đại diện, dữ liệu không phù hợp, thiếu quan sát hoặc một giả định không được xác nhận. Chỉ sửa dòng mã có thể không ngăn được lỗi cùng loại xuất hiện ở nơi khác.

### 10.1. Thu thập bài học từ nhiều nguồn

Nhóm có thể ghi nhận phát hiện từ:

- Review yêu cầu và thiết kế: thuật ngữ mơ hồ, quy tắc thiếu hoặc mâu thuẫn.
- Thiết kế test: kỹ thuật nào phát hiện được lỗi, trường hợp nào bị bỏ sót.
- Chuẩn bị dữ liệu: dữ liệu thiếu, khó tái tạo hoặc chứa trạng thái không đại diện.
- Môi trường: khác biệt giữa staging và production, phụ thuộc không ổn định.
- Thực thi: test chậm, flaky, thiếu log hoặc khó xác định kết quả mong đợi.
- Quản lý defect: báo cáo khó tái hiện, phân loại không nhất quán hoặc bản sửa gây hồi quy.
- Phối hợp: quyết định chậm, thiếu người xác nhận hoặc thông tin bàn giao không rõ.
- Phát hành và vận hành: lỗi thực tế mà kiểm thử trước phát hành chưa phát hiện.

Nên ghi nhận ngay khi sự kiện còn mới, kèm ví dụ và bằng chứng. Nếu đợi đến buổi tổng kết cuối dự án, nhiều chi tiết sẽ bị quên hoặc bị diễn giải lại.

### 10.2. Tổ chức buổi retrospective

Retrospective là buổi nhìn lại cách nhóm làm việc để tìm điều nên duy trì, thay đổi hoặc thử nghiệm. Có thể dùng các câu hỏi:

- Điều gì đã diễn ra tốt và nên tiếp tục?
- Điều gì làm chậm hoặc giảm độ tin cậy của kiểm thử?
- Defect nào được phát hiện muộn và dấu hiệu nào có thể nhận ra sớm hơn?
- Yêu cầu hoặc tiêu chí nào gây nhiều cách hiểu khác nhau?
- Dữ liệu, môi trường và công cụ nào gây trở ngại?
- Hoạt động nào tiêu tốn nhiều thời gian nhưng ít giá trị phát hiện?
- Rủi ro nào nhóm chưa có cách kiểm chứng tốt?
- Một thay đổi nhỏ nào có thể thử ngay ở chu kỳ tới?

Một trình tự đơn giản:

1. Thống nhất mục tiêu và nguyên tắc trao đổi tôn trọng, tập trung vào sự kiện.
2. Thu thập quan sát độc lập trước khi thảo luận để tránh một ý kiến chi phối cả nhóm.
3. Gom nhóm chủ đề và xác định bằng chứng hoặc ví dụ cụ thể.
4. Tìm nguyên nhân hệ thống, không dừng ở câu “do bất cẩn”.
5. Chọn một số hành động có tác động cao và khả thi.
6. Giao người phụ trách, thời hạn, cách đo và thời điểm xem lại.
7. Theo dõi hành động ở buổi tiếp theo và đánh giá xem thay đổi có hiệu quả không.

### 10.3. Phân tích nguyên nhân

Khi một vấn đề xuất hiện, có thể dùng kỹ thuật “5 Whys” hoặc sơ đồ xương cá để tìm nguyên nhân có thể tác động. Đây là công cụ hỗ trợ thảo luận, không phải bằng chứng rằng luôn có đúng năm nguyên nhân hay một nguyên nhân duy nhất.

Ví dụ: một defect về đăng ký trùng lọt tới môi trường phát hành.

```text
Hiện tượng: Người học bị tạo hai lượt đăng ký khi gửi lại yêu cầu.

Vì sao 1? API xử lý yêu cầu gửi lại như một giao dịch mới.
Vì sao 2? Luồng xử lý chưa kiểm tra khóa idempotency.
Vì sao 3? Tiêu chí chấp nhận chỉ mô tả một lần gửi thành công.
Vì sao 4? Review yêu cầu chưa xem xét timeout và retry.
Vì sao 5? Checklist phân tích luồng chưa có tình huống gửi lại.

Hành động có thể xem xét:
- Bổ sung quy tắc idempotency vào yêu cầu và hợp đồng API.
- Thêm ví dụ gửi lại sau timeout vào review và test design.
- Tạo test hồi quy tự động cho yêu cầu lặp.
- Bổ sung quan sát để phát hiện bản ghi trùng.
```

Phân tích này chỉ là giả thuyết minh họa. Nhóm cần xác minh bằng log, mã, lịch sử yêu cầu và trao đổi với các bên trước khi kết luận nguyên nhân. Nhiều yếu tố có thể cùng góp phần tạo ra vấn đề.

### 10.4. Biến bài học thành hành động cụ thể

Một bài học chỉ có giá trị cải tiến khi dẫn đến hành động có thể theo dõi. Mỗi hành động nên có:

- Mô tả thay đổi cụ thể.
- Người hoặc vai trò chịu trách nhiệm.
- Thời hạn hoặc mốc cần hoàn thành.
- Phạm vi áp dụng.
- Cách xác định thành công.
- Ngày xem lại kết quả.

Ví dụ:

| Phát hiện | Hành động cải tiến | Người phụ trách | Cách đo |
| --- | --- | --- | --- |
| Nhiều test bị Blocked vì dữ liệu không đồng nhất. | Tạo script seed dữ liệu có phiên bản và bước kiểm tra trước khi chạy. | Người phụ trách test data | Tỷ lệ test bị Blocked do dữ liệu giảm trong hai sprint tiếp theo. |
| Yêu cầu thường thiếu trường hợp biên thời gian. | Bổ sung câu hỏi về biên và múi giờ vào checklist review yêu cầu. | Business Analyst và QA lead | Tỷ lệ defect liên quan quy tắc thời gian phát hiện sau phát hành giảm. |
| Báo cáo defect thiếu bước tái hiện. | Thêm mẫu báo cáo với môi trường, dữ liệu, kết quả mong đợi/thực tế và bằng chứng. | QA lead | Tỷ lệ defect bị trả lại vì thiếu thông tin giảm. |
| Test tự động không ổn định. | Phân loại flaky test, xác định nguyên nhân và đặt ngưỡng theo dõi. | Automation engineer | Số lần chạy lại không cần thiết và tỷ lệ flaky giảm. |

Không nên đặt mục tiêu chỉ để đạt một con số đẹp. Chỉ số cần phản ánh vấn đề thật và được xem cùng tác động phụ. Ví dụ, giảm số defect được báo cáo không phải cải tiến nếu nhóm đơn giản là ngừng ghi nhận defect.

## 11. Quy trình đóng kiểm thử từ đầu đến cuối

Có thể dùng quy trình sau cho một đợt kiểm thử hoặc một mốc phát hành:

1. **Đối chiếu kế hoạch và phạm vi:** xác nhận phiên bản, mục tiêu, yêu cầu, loại kiểm thử, môi trường và các thay đổi đã được phê duyệt.
2. **Chốt kết quả từng lần chạy:** rà soát Pass, Fail, Blocked, Not run, Not applicable và Inconclusive; kiểm tra test flaky và lần chạy lại.
3. **Rà soát defect và kiểm thử lại:** liên kết failure với defect, xác nhận bản sửa, chạy hồi quy và ghi rõ lỗi còn mở.
4. **Đánh giá bao phủ và rủi ro:** đối chiếu yêu cầu, rủi ro và tiêu chí kết thúc; nêu vùng chưa có bằng chứng và giới hạn.
5. **Lập báo cáo tổng kết:** tổng hợp phương pháp, số liệu, defect, sai lệch, rủi ro tồn dư và khuyến nghị.
6. **Lưu trữ và bàn giao:** lưu testware có phiên bản, bảo vệ dữ liệu và cung cấp liên kết cho nhóm tiếp nhận.
7. **Ghi nhận bài học và hành động:** tổ chức retrospective, xác minh nguyên nhân và giao các hành động cải tiến.
8. **Đóng hoạt động và giải phóng tài nguyên:** xác nhận các đầu ra đã sẵn sàng, quyết định đã được ghi nhận và môi trường được xử lý theo quy trình.

Trình tự có thể thay đổi tùy quy trình tổ chức. Ví dụ, bài học nên được ghi trong suốt quá trình chứ không chỉ ở bước cuối. Danh sách trên là cách bảo đảm không bỏ quên các công việc cần thiết khi kết thúc.

## 12. Ví dụ tổng hợp: đóng đợt kiểm thử chức năng đăng ký khóa học

Giả sử nhóm chuẩn bị phát hành một phiên bản có thay đổi luồng đăng ký. Phạm vi gồm:

- Chức năng: đăng ký khi đủ tiên quyết, còn chỗ và trong thời gian mở.
- Chức năng: ngăn đăng ký trùng và xử lý hai người cùng tranh chỗ cuối.
- Bảo mật: học viên chỉ xem được thông tin đăng ký thuộc quyền của mình.
- Hiệu năng: thao tác đăng ký đáp ứng ngưỡng p95 đã thống nhất trong hồ sơ dự án.
- Độ tin cậy: lỗi dịch vụ thông báo không làm mất giao dịch đã xác nhận.

Khi kết thúc, người phụ trách kiểm thử thực hiện các bước:

1. Xác nhận đúng build, môi trường staging, dữ liệu, cấu hình tải và ma trận trình duyệt đã dùng.
2. Đối chiếu từng yêu cầu với test case và kết quả. Ghi rõ test case chưa chạy do phụ thuộc dịch vụ thông báo thử nghiệm.
3. Kiểm tra các test Fail và defect liên quan; chạy xác nhận bản sửa và hồi quy ở luồng đăng ký, số chỗ và phân quyền.
4. Tổng hợp kết quả hiệu năng theo p95, thông lượng và tỷ lệ lỗi, kèm mô hình tải và cấu hình máy.
5. Kiểm tra bằng chứng của tình huống đồng thời bằng trạng thái dữ liệu sau khi các yêu cầu hoàn tất.
6. Ghi defect còn mở, mức severity/priority, biện pháp giảm thiểu và người chịu trách nhiệm.
7. Đánh giá rủi ro của phần tích hợp thông báo chưa có bằng chứng; chuyển quyết định chấp nhận hoặc hoãn cho vai trò có thẩm quyền.
8. Lưu test plan, test case, script, test data đã làm sạch, cấu hình, báo cáo, log đã che bí mật và liên kết defect theo build.
9. Tổ chức retrospective. Nhóm phát hiện dữ liệu kiểm thử ban đầu không mô phỏng đúng các yêu cầu đồng thời; tạo hành động bổ sung bộ dữ liệu và kịch bản tranh chỗ cuối.
10. Bàn giao defect và rủi ro tồn dư cho nhóm tiếp nhận, sau đó giải phóng môi trường theo quy trình.

Kết luận phù hợp không chỉ là “đạt” hoặc “không đạt”. Báo cáo cần cho biết những phần đã có bằng chứng, những phần chưa được kiểm tra, lỗi còn mở và quyết định cần thiết. Người ra quyết định có thể dựa vào đó để phát hành, hoãn hoặc chấp nhận rủi ro theo thẩm quyền.

## 13. Những sai lầm thường gặp khi đóng kiểm thử

- **Đồng nhất chạy hết test với hoàn tất:** test có thể đã chạy nhưng chưa đánh giá defect, rủi ro và tiêu chí kết thúc.
- **Báo tỷ lệ Pass mà không nêu mẫu số:** người đọc không biết trường hợp nào bị loại hoặc chưa chạy.
- **Xóa lịch sử test run:** làm mất khả năng so sánh giữa các build và hiểu vì sao trạng thái thay đổi.
- **Coi test Blocked là Pass:** không có bằng chứng không đồng nghĩa với kết quả đạt.
- **Đóng defect chỉ vì đã có bản sửa:** cần kiểm thử xác nhận và hồi quy phù hợp.
- **Giấu rủi ro tồn dư:** khiến người quyết định tưởng rằng mọi vùng đều đã được kiểm chứng.
- **Lưu bằng chứng thiếu metadata:** khó tái hiện và không biết kết quả thuộc phiên bản nào.
- **Lưu dữ liệu nhạy cảm không kiểm soát:** tạo rủi ro riêng trong kho testware.
- **Tổ chức retrospective để tìm người chịu lỗi:** làm giảm sự cởi mở và bỏ qua nguyên nhân hệ thống.
- **Ghi bài học nhưng không giao hành động:** cùng vấn đề tiếp tục lặp lại ở chu kỳ sau.
- **Giải phóng môi trường quá sớm:** làm mất dữ liệu hoặc điều kiện cần cho điều tra.

## 14. Checklist hoàn tất và đóng kiểm thử

Trước khi xác nhận đóng một đợt kiểm thử, hãy kiểm tra:

- [ ] Phạm vi, phiên bản, môi trường và tiêu chí kết thúc được xác định rõ.
- [ ] Mọi test run có trạng thái kết luận hoặc lý do chưa thể kết luận.
- [ ] Các trường hợp Fail, Blocked, Not run và Inconclusive được đánh giá.
- [ ] Defect đã được liên kết, phân loại và có trạng thái xử lý rõ ràng.
- [ ] Bản sửa quan trọng đã được kiểm thử xác nhận và hồi quy phù hợp.
- [ ] Bao phủ yêu cầu và rủi ro được báo cáo cùng định nghĩa, mẫu số và giới hạn.
- [ ] Rủi ro tồn dư có chủ sở hữu, biện pháp giảm thiểu và quyết định chấp nhận phù hợp.
- [ ] Báo cáo tổng kết nêu mục tiêu, phương pháp, kết quả, sai lệch, khuyến nghị và liên kết bằng chứng.
- [ ] Testware và bằng chứng có phiên bản, metadata, quyền truy cập và thời hạn lưu phù hợp.
- [ ] Dữ liệu nhạy cảm đã được loại bỏ, che hoặc bảo vệ theo chính sách.
- [ ] Hồ sơ và rủi ro đã được bàn giao cho nhóm tiếp nhận.
- [ ] Bài học được ghi nhận và chuyển thành hành động có người phụ trách, thời hạn và cách đo.
- [ ] Môi trường, tài khoản và tài nguyên được giải phóng theo quy trình sau khi xác nhận không còn nhu cầu sử dụng.

## Kết luận

Hoàn tất kiểm thử là một quyết định dựa trên tiêu chí và bằng chứng: nhóm đối chiếu phạm vi đã thực hiện, trạng thái test, defect, độ bao phủ và rủi ro tồn dư. Đóng hoạt động kiểm thử còn bao gồm tổng kết, lưu trữ testware, bàn giao và giải phóng tài nguyên. Báo cáo tốt phải cho biết điều gì đã được kiểm chứng, điều gì chưa có bằng chứng và quyết định nào còn cần người có thẩm quyền. Cuối cùng, retrospective chỉ tạo ra cải tiến khi bài học được xác minh và chuyển thành hành động cụ thể có người phụ trách, thời hạn và cách đánh giá hiệu quả.

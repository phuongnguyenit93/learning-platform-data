# Lựa chọn tập test khi giới hạn thời gian hoặc tài nguyên

Trong một vòng kiểm thử, nhóm hiếm khi có đủ thời gian, môi trường, dữ liệu và nhân lực để chạy mọi test case. Khi đó, câu hỏi quan trọng là: **những test nào cần chạy để giảm rủi ro đáng kể nhất trong giới hạn hiện có?** Việc lựa chọn phải dựa trên mục tiêu phát hành, mức độ ảnh hưởng của lỗi, phạm vi thay đổi, độ bao phủ và chi phí thực thi.

Ưu tiên test không đơn giản là chạy các test có điểm cao trước. Nhóm cần chọn một tập test đủ bao phủ những rủi ro và yêu cầu quan trọng, xét cả sự phụ thuộc giữa test, khả năng sẵn sàng của môi trường và thời gian cần để nhận kết quả. Bài học này trình bày cách lập tập test có thể giải thích, thực thi và điều chỉnh khi điều kiện thay đổi.

## 1. Xác định mục tiêu và giới hạn của vòng kiểm thử

Trước khi chọn test, hãy xác định quyết định mà kết quả kiểm thử cần hỗ trợ. Mục tiêu có thể là:

- Đánh giá một bản build có đủ điều kiện triển khai hay không.
- Xác nhận một thay đổi cụ thể đã hoạt động đúng.
- Giảm rủi ro hồi quy ở các luồng nghiệp vụ quan trọng.
- Kiểm tra một tích hợp trước khi bật tính năng.
- Thu thập bằng chứng cho một tiêu chí chấp nhận hoặc yêu cầu tuân thủ.
- Tìm lỗi nghiêm trọng sớm trong khoảng thời gian ngắn.

Mục tiêu khác nhau dẫn đến tập test khác nhau. Một vòng smoke test nhằm phát hiện nhanh lỗi chặn luồng chính; một vòng kiểm thử trước phát hành cần bằng chứng rộng hơn về chức năng, dữ liệu, bảo mật, hiệu năng và tương thích.

### Ghi rõ các giới hạn

Các giới hạn thường gặp gồm:

| Loại giới hạn | Ví dụ | Ảnh hưởng đến lựa chọn |
|---|---|---|
| Thời gian | Chỉ có 4 giờ trước khi đóng cửa sổ phát hành | Cần ước lượng thời lượng và ưu tiên kết quả sớm |
| Nhân lực | Một tester có quyền truy cập môi trường | Hạn chế số luồng có thể chạy song song |
| Môi trường | Chỉ có một thiết bị hoặc một sandbox | Các test dùng chung môi trường phải xếp lịch |
| Dữ liệu | Không có dữ liệu khách hàng thử nghiệm cho một phân khúc | Một số test bị chặn hoặc cần tạo dữ liệu thay thế |
| Phụ thuộc | Dịch vụ thanh toán thử nghiệm không ổn định | Cần tính thời gian chờ, retry và phương án kiểm tra thay thế |
| Thiết bị / giấy phép | Chỉ có một thiết bị iOS hoặc một tài khoản công cụ | Cần chia sẻ tài nguyên và tránh xung đột |
| Chi phí rủi ro | Test có thể gửi thông báo thật hoặc tạo giao dịch | Cần sandbox, dữ liệu giả lập và quyền kiểm soát tác động |

Hãy ghi giới hạn dưới dạng con số hoặc điều kiện có thể xác minh khi có thể. Ví dụ, “4 giờ thực thi, một môi trường tích hợp, hai người kiểm thử, không chạy test tạo giao dịch thật”. Điều này giúp người đánh giá hiểu tập test được chọn trong bối cảnh nào.

## 2. Xác định rủi ro cần giảm

Rủi ro sản phẩm là khả năng một lỗi trong sản phẩm gây ra hậu quả không mong muốn. Khi chọn test, hãy xem xét cả khả năng xảy ra và mức độ ảnh hưởng.

Một cách đánh giá đơn giản:

\[
Risk\ Exposure = Likelihood \times Impact
\]

Mỗi yếu tố có thể dùng thang 1–5, với định nghĩa cụ thể cho từng mức. Ví dụ mức ảnh hưởng có thể xét mất dữ liệu, sai tiền, gián đoạn dịch vụ, vi phạm quyền truy cập, ảnh hưởng người dùng và chi phí khôi phục.

| Điểm | Khả năng xảy ra (ví dụ) | Mức độ ảnh hưởng (ví dụ) |
|---:|---|---|
| 1 | Hiếm gặp, ít dấu hiệu xảy ra | Không đáng kể, dễ khôi phục |
| 2 | Ít có khả năng | Ảnh hưởng nhỏ, có cách xử lý đơn giản |
| 3 | Có thể xảy ra | Ảnh hưởng một nhóm người dùng hoặc một chức năng |
| 4 | Có khả năng cao | Ảnh hưởng lớn, gián đoạn quy trình quan trọng |
| 5 | Đã xảy ra thường xuyên hoặc có dấu hiệu rõ | Hậu quả nghiêm trọng, mất dữ liệu hoặc tổn thất lớn |

Các định nghĩa cần được điều chỉnh theo sản phẩm. Điểm số hỗ trợ so sánh và trao đổi, không phải xác suất khoa học nếu không có dữ liệu thống kê phù hợp.

### Phân tích rủi ro theo chức năng và luồng nghiệp vụ

Không chỉ đánh giá từng màn hình. Hãy nhìn vào luồng đầu cuối và các thành phần dùng chung. Ví dụ một thay đổi ở dịch vụ định giá có thể ảnh hưởng đến giỏ hàng, thanh toán, hóa đơn và báo cáo. Dù màn hình báo cáo ít thay đổi, dữ liệu đầu vào của nó vẫn có thể bị sai.

Các tín hiệu giúp nhận diện rủi ro:

- Chức năng có tác động tài chính, pháp lý, bảo mật hoặc vận hành lớn.
- Khu vực vừa thay đổi nhiều hoặc có logic phức tạp.
- Lỗi tương tự đã từng xảy ra.
- Thành phần có nhiều tích hợp hoặc dữ liệu dùng chung.
- Luồng được sử dụng thường xuyên hoặc bởi nhiều người dùng.
- Quy tắc có nhiều nhánh, trạng thái hoặc điều kiện biên.
- Khả năng phát hiện lỗi sau khi phát hành thấp hoặc chi phí sửa lỗi cao.

Một ma trận rủi ro minh họa:

| Khu vực | Khả năng | Ảnh hưởng | Mức ưu tiên |
|---|---:|---:|---|
| Tính số tiền phải thanh toán | 4 | 5 | Rất cao |
| Phân quyền xem hồ sơ | 3 | 5 | Cao |
| Gửi email xác nhận | 3 | 2 | Trung bình |
| Căn chỉnh biểu tượng trang trợ giúp | 2 | 1 | Thấp |

Mức ưu tiên phải xét chính sách của tổ chức. Một rủi ro có khả năng thấp nhưng hậu quả không thể chấp nhận vẫn có thể là điều kiện bắt buộc phải kiểm tra.

## 3. Chuyển rủi ro thành mục tiêu bao phủ

Điểm rủi ro chỉ hữu ích khi liên kết được với điều cần kiểm tra. Với mỗi rủi ro, hãy xác định:

1. Sự kiện lỗi có thể xảy ra là gì?
2. Điều kiện nào làm lỗi xuất hiện?
3. Kết quả hoặc tác động nào cần quan sát?
4. Test case nào có khả năng phát hiện lỗi?
5. Bằng chứng nào cho thấy rủi ro đã được kiểm tra?

Ví dụ:

| Risk ID | Tình huống lỗi | Mục tiêu kiểm tra | Bằng chứng |
|---|---|---|---|
| R-PAY-01 | Thanh toán thành công nhưng đơn vẫn Pending | Kiểm tra đồng bộ trạng thái sau callback thành công | Trạng thái đơn, giao dịch và log callback |
| R-PAY-02 | Callback lặp làm thu tiền hai lần | Kiểm tra tính idempotent khi nhận cùng sự kiện nhiều lần | Chỉ một giao dịch được ghi nhận |
| R-PRICE-01 | Làm tròn sai ở giá trị biên | Kiểm tra số tiền ở sát ngưỡng và kết quả tính cuối | Chi tiết phép tính và tổng tiền |
| R-AUTH-01 | Người dùng xem được hồ sơ ngoài phạm vi | Kiểm tra quyền trên API và giao diện | Mã phản hồi, dữ liệu trả về và audit log |

Một rủi ro có thể cần nhiều test case để kiểm tra luồng thành công, thất bại, thử lại và dữ liệu bất thường. Ngược lại, một test tích hợp có thể cung cấp bằng chứng cho nhiều rủi ro nếu các kết quả quan sát được đủ rõ.

## 4. Ước lượng chi phí của từng test

Khi thời gian có hạn, cần biết chi phí thực tế để hoàn thành test, không chỉ thời gian bấm các bước.

Chi phí của một test case có thể gồm:

- Chuẩn bị tài khoản, quyền và dữ liệu.
- Thiết lập môi trường hoặc mock dịch vụ.
- Thực hiện các bước kiểm thử.
- Chờ tác vụ bất đồng bộ hoặc dịch vụ ngoài.
- Thu thập và kiểm tra bằng chứng.
- Dọn dữ liệu và khôi phục trạng thái môi trường.
- Điều tra nếu test thất bại do môi trường hoặc sản phẩm.

Ước lượng nên dựa trên thời gian chạy thực tế của các lần trước nếu có. Với test mới, hãy ghi ước lượng ban đầu và cập nhật sau lần chạy đầu tiên.

| Test | Chuẩn bị | Thực thi | Xác minh và dọn dẹp | Tổng ước lượng |
|---|---:|---:|---:|---:|
| Kiểm tra API tính giá | 5 phút | 3 phút | 2 phút | 10 phút |
| Luồng thanh toán sandbox | 10 phút | 8 phút | 7 phút | 25 phút |
| Kiểm tra phân quyền theo nhiều vai trò | 15 phút | 15 phút | 5 phút | 35 phút |
| Hồi quy giao diện trên nhiều thiết bị | 10 phút | 40 phút | 10 phút | 60 phút |

Các số liệu trên chỉ minh họa. Hãy dùng dữ liệu thực tế của dự án, cộng thêm thời gian dự phòng cho phụ thuộc không ổn định và các lần chạy lại cần thiết.

### Phân biệt chi phí và thời lượng lịch

Một test cần 30 phút công sức nhưng có thể mất 2 giờ theo thời gian lịch nếu phải chờ môi trường hoặc người phê duyệt. Khi xếp lịch, cần phân biệt:

- **Effort:** tổng thời gian nhân lực thực hiện.
- **Elapsed time:** thời gian từ lúc bắt đầu đến khi có kết quả.
- **Resource occupancy:** khoảng thời gian một tài nguyên độc quyền bị chiếm dụng.

Ba đại lượng này ảnh hưởng khác nhau đến khả năng chạy song song. Test dùng chung một thiết bị không thể chạy đồng thời trên thiết bị đó, dù effort nhỏ.

## 5. Xếp hạng test case theo giá trị và chi phí

Một test case có giá trị cao khi nó có khả năng phát hiện lỗi quan trọng, bao phủ phần thay đổi hoặc cung cấp bằng chứng cần thiết cho quyết định. Chi phí thấp giúp test dễ được chọn hơn khi nguồn lực hạn chế.

Có thể dùng các yếu tố sau để xếp hạng:

| Yếu tố | Câu hỏi |
|---|---|
| Risk coverage | Test giúp giảm rủi ro nào và mức độ quan trọng ra sao? |
| Change relevance | Test có trực tiếp kiểm tra phần vừa thay đổi không? |
| Coverage contribution | Test bổ sung yêu cầu, nhánh, lớp dữ liệu hoặc chuyển trạng thái nào? |
| Defect history | Khu vực này có lịch sử lỗi hoặc lỗi tái diễn không? |
| Usage / exposure | Chức năng được dùng thường xuyên hoặc ảnh hưởng bao nhiêu người? |
| Detection value | Test có khả năng phát hiện lỗi trước khi lỗi đến người dùng không? |
| Execution cost | Cần bao nhiêu effort, thời gian lịch và tài nguyên độc quyền? |
| Readiness | Dữ liệu, môi trường và quyền đã sẵn sàng chưa? |

Một chỉ số hỗ trợ có thể là:

\[
Priority\ Index = \frac{Risk\ Value \times Coverage\ Contribution}{Execution\ Cost}
\]

Chỉ số này giúp sắp xếp sơ bộ, nhưng không nên dùng như quy tắc tự động duy nhất. Nếu mẫu số nhỏ, điểm có thể tăng quá cao; nếu test bao phủ nhiều rủi ro có quan hệ với nhau, phép nhân có thể đếm trùng giá trị. Các yêu cầu bắt buộc, test có phụ thuộc và điều kiện phát hành cần được xử lý riêng.

### Ví dụ xếp hạng

Giả sử nhóm có bốn test và chỉ còn 60 phút thực thi:

| Test | Giá trị rủi ro (1–5) | Đóng góp bao phủ (1–5) | Chi phí (phút) | Nhận xét |
|---|---:|---:|---:|---|
| T1: Tính tổng đơn hàng | 5 | 4 | 10 | Trực tiếp liên quan thay đổi giá |
| T2: Callback thanh toán lặp | 5 | 5 | 25 | Kiểm tra rủi ro thu tiền trùng |
| T3: Nhãn trợ giúp | 1 | 1 | 5 | Tác động thấp |
| T4: Phân quyền API | 4 | 4 | 30 | Rủi ro bảo mật cao |

Không thể chỉ chọn theo điểm chia chi phí. T1, T2 và T4 cần tổng 65 phút nên vượt giới hạn 60 phút. Nhóm cần xem xét test nào là bắt buộc, có thể rút ngắn chuẩn bị hay chia phạm vi test mà vẫn giữ bằng chứng có ý nghĩa. T3 có thể để lại nếu không có yêu cầu phát hành bắt buộc liên quan.

## 6. Chọn tập test thay vì chỉ xếp thứ tự

Xếp hạng trả lời test nào có vẻ quan trọng hơn. Chọn tập test (*test suite selection*) trả lời test nào kết hợp với nhau để đáp ứng mục tiêu trong giới hạn.

Giả sử mỗi test bao phủ một hoặc nhiều mục tiêu. Ta cần chọn tập test sao cho:

- Bao phủ tất cả tiêu chí bắt buộc.
- Bao phủ rủi ro cao nhất có thể.
- Không vượt ngân sách thời gian hoặc tài nguyên.
- Tôn trọng các phụ thuộc và điều kiện thực thi.

Đây là một bài toán tối ưu hóa tổ hợp. Trong thực tế, không cần giải bằng thuật toán phức tạp cho mọi dự án. Một bảng coverage-cost thường đủ để nhóm thảo luận và đưa ra quyết định minh bạch.

### Ma trận test và mục tiêu bao phủ

| Test | R-PAY-01 | R-PAY-02 | R-PRICE-01 | R-AUTH-01 | Thời gian |
|---|:---:|:---:|:---:|:---:|---:|
| T1: Tạo đơn và tính tổng |  |  | ✓ |  | 10 phút |
| T2: Callback thành công | ✓ |  |  |  | 15 phút |
| T3: Callback lặp |  | ✓ |  |  | 20 phút |
| T4: Truy cập API theo vai trò |  |  |  | ✓ | 25 phút |
| T5: Luồng đơn hàng đầu cuối | ✓ | ✓ | ✓ |  | 35 phút |

Nếu ngân sách là 50 phút, T5 + T4 cần 60 phút và không phù hợp. T1 + T2 + T3 + T4 cần 70 phút. Một lựa chọn có thể là T1 + T2 + T3 = 45 phút, nhưng khi đó rủi ro phân quyền chưa được kiểm tra. Nếu R-AUTH-01 là điều kiện bắt buộc, cần chọn T4 và xem xét cách giảm thời gian của các test khác hoặc tăng ngân sách. Nếu không thể, báo cáo phải nêu rõ rủi ro chưa được kiểm tra để người ra quyết định chấp nhận hoặc hoãn phát hành.

### Mô hình chọn test theo ngân sách

Có thể mô tả bài toán bằng biến lựa chọn `x_i`, trong đó `x_i = 1` nếu chọn test `i`, và `0` nếu không chọn:

\[
\sum_i cost_i x_i \le Budget
\]

Mục tiêu là tối đa hóa giá trị bao phủ, đồng thời thỏa các điều kiện bắt buộc. Nếu một test cần test khác chạy trước, phải có ràng buộc phụ thuộc. Nếu hai test cần cùng một thiết bị độc quyền, cần xếp lịch thay vì coi tổng effort là toàn bộ thời gian lịch.

Mô hình toán học giúp diễn đạt giới hạn, nhưng chất lượng lựa chọn phụ thuộc vào cách chấm giá trị và dữ liệu đầu vào. Không nên tạo cảm giác chính xác giả bằng các điểm số không có định nghĩa.

## 7. Bảo đảm các tiêu chí bắt buộc được bao phủ

Một số test không nên bị loại chỉ vì chi phí cao hoặc điểm xếp hạng thấp. Ví dụ:

- Kiểm tra điều kiện chấp nhận bắt buộc của hợp đồng.
- Kiểm tra luồng thanh toán, dữ liệu tài chính hoặc quyền truy cập quan trọng.
- Kiểm tra yêu cầu pháp lý, bảo mật hoặc an toàn đã được xác định.
- Kiểm tra các rủi ro mà tổ chức quy định không được chấp nhận.
- Smoke test xác nhận build có thể khởi động và thực hiện luồng chính.

Hãy đánh dấu các mục này là *mandatory* trước khi tối ưu phần còn lại. Nếu một test bắt buộc không thể chạy do môi trường hoặc dữ liệu, đó là blocker cần báo cáo. Không nên âm thầm thay bằng một test ít tương đương hơn mà vẫn tuyên bố đã đáp ứng tiêu chí.

### Bao phủ có mức độ

Không phải mục tiêu nào cũng cần cùng mức sâu trong mọi vòng. Có thể phân biệt:

- **Bắt buộc:** phải có bằng chứng đạt trước khi quyết định phát hành.
- **Ưu tiên cao:** cần chạy nếu nguồn lực cho phép; nếu bỏ, phải ghi rủi ro còn lại.
- **Bổ sung:** có thể hoãn khi giới hạn nghiêm ngặt, nhưng nên lên lịch cho vòng sau.

Phân loại này phải được thống nhất với người chịu trách nhiệm sản phẩm và phát hành. Tester có thể đề xuất phạm vi, cung cấp bằng chứng và nêu rủi ro; quyết định chấp nhận rủi ro kinh doanh thuộc người có thẩm quyền.

## 8. Xét phụ thuộc và khả năng sẵn sàng khi lập lịch

Một test có thể có điểm ưu tiên cao nhưng chưa thể chạy vì thiếu dữ liệu, quyền hoặc dịch vụ phụ thuộc. Cần phân biệt *độ ưu tiên* với *độ sẵn sàng*.

| Trạng thái sẵn sàng | Ý nghĩa | Hành động |
|---|---|---|
| Ready | Đủ môi trường, dữ liệu, quyền và phụ thuộc | Có thể đưa vào lịch chạy |
| Blocked | Thiếu điều kiện cần thiết | Ghi blocker, người xử lý và thời điểm dự kiến |
| Conditional | Có thể chạy khi điều kiện cụ thể được đáp ứng | Xác định điều kiện và người chịu trách nhiệm |
| Alternative available | Có cách kiểm tra thay thế đã được chấp thuận | Ghi rõ giới hạn bằng chứng của phương án thay thế |

Ví dụ test thanh toán có thể cần tài khoản sandbox, callback URL và dữ liệu đơn hàng. Nếu callback service chưa sẵn sàng, test có thể bị chặn. Một kiểm tra unit hoặc contract mock có thể cung cấp bằng chứng cho một phần logic, nhưng không thay thế hoàn toàn kiểm tra tích hợp thật.

### Lập đồ thị phụ thuộc

Một số test phải chạy theo thứ tự:

```mermaid
flowchart LR
    A[Tạo dữ liệu khách hàng] --> B[Tạo đơn hàng]
    B --> C[Khởi tạo thanh toán]
    C --> D[Nhận callback]
    D --> E[Xác minh trạng thái đơn]
    E --> F[Kiểm tra hóa đơn]
```

Nếu test tạo đơn thất bại, các test phía sau có thể không có dữ liệu để chạy. Hãy xác định test setup dùng chung, điều kiện tiên quyết và cách xử lý khi một bước bị chặn.

Khi có thể, tách test phụ thuộc dữ liệu khỏi nhau bằng fixture độc lập hoặc API setup. Tuy nhiên, không nên làm giả luồng tích hợp nếu mục tiêu chính là kiểm tra luồng thực tế.

## 9. Sắp xếp thứ tự thực thi để nhận phản hồi sớm

Sau khi chọn tập test, thứ tự chạy ảnh hưởng đến tốc độ phát hiện lỗi và khả năng sử dụng tài nguyên.

Một thứ tự thường hữu ích:

1. Kiểm tra build, cấu hình và khả năng truy cập môi trường.
2. Chạy smoke test ngắn để xác định hệ thống có thể sử dụng.
3. Chạy test rủi ro cao, liên quan trực tiếp đến thay đổi và có thời gian thực thi hợp lý.
4. Chạy test tích hợp hoặc test có phụ thuộc khi các thành phần sẵn sàng.
5. Chạy hồi quy mở rộng và kiểm tra bổ sung.
6. Thu thập, đối chiếu bằng chứng và cập nhật trạng thái từng mục tiêu bao phủ.

Thứ tự này cần điều chỉnh theo dependency. Một test dài nhưng có khả năng phát hiện lỗi nghiêm trọng sớm có thể được chạy trước các test ngắn ít giá trị. Ngược lại, nếu test nhanh có thể xác nhận build bị hỏng trong vài phút, chạy nó trước giúp tránh lãng phí thời gian cho một môi trường không dùng được.

### Chạy song song có kiểm soát

Có thể chạy song song khi test không tranh chấp dữ liệu, môi trường hoặc tài nguyên độc quyền. Trước khi song song hóa, kiểm tra:

- Test có dùng chung tài khoản hoặc bản ghi không?
- Có thể ghi đè dữ liệu hoặc thay đổi trạng thái của nhau không?
- Có giới hạn số request, phiên hoặc thiết bị không?
- Log và bằng chứng có thể phân biệt theo test run không?
- Khi một test thất bại, có ảnh hưởng đến test khác không?

Nếu hai test cùng cập nhật một đơn hàng, chạy song song có thể tạo kết quả không xác định. Hãy dùng dữ liệu riêng, khóa tài nguyên hoặc xếp lịch tuần tự.

## 10. Theo dõi tiến độ và điều chỉnh khi có biến động

Trong khi thực thi, các giả định ban đầu có thể thay đổi: test lâu hơn dự kiến, môi trường mất ổn định, một lỗi nghiêm trọng xuất hiện hoặc có thêm thời gian. Cần cập nhật tập test theo thông tin mới.

Theo dõi tối thiểu:

| Chỉ số | Ý nghĩa |
|---|---|
| Planned tests | Số test đã chọn cho vòng này |
| Executed tests | Số test đã thực thi |
| Passed / Failed | Số test đạt và không đạt |
| Blocked / Not run | Số test bị chặn hoặc chưa chạy |
| Mandatory coverage | Tình trạng các tiêu chí bắt buộc |
| High-risk coverage | Rủi ro cao đã có bằng chứng và rủi ro còn lại |
| Actual effort / elapsed time | Thời gian thực tế so với ước lượng |
| Defects by severity | Lỗi phát hiện theo mức độ nghiêm trọng |

Khi có biến động, hãy đánh giá lại:

- Test nào đã hoàn tất và cung cấp bằng chứng đủ dùng?
- Rủi ro nào vừa tăng do lỗi mới hoặc thay đổi mới?
- Test nào bị chặn và có phương án thay thế được chấp thuận không?
- Có thể giảm phạm vi test ít quan trọng nào mà không bỏ điều kiện bắt buộc?
- Có cần bổ sung test hồi quy cho lỗi vừa phát hiện không?
- Người ra quyết định đã được thông báo về rủi ro chưa kiểm tra chưa?

Không nên tiếp tục theo danh sách ban đầu nếu bằng chứng mới cho thấy ưu tiên đã thay đổi. Mọi thay đổi phạm vi cần được ghi lại để báo cáo cuối vòng phản ánh đúng những gì thực sự được kiểm tra.

## 11. Xác định điều kiện dừng và báo cáo rủi ro còn lại

Vòng kiểm thử cần có điều kiện dừng (*exit criteria*) trước khi bắt đầu. Ví dụ:

- Tất cả test bắt buộc đã chạy và đạt.
- Không còn lỗi nghiêm trọng chưa được xử lý hoặc chấp nhận theo quy trình.
- Các rủi ro cao có bằng chứng phù hợp hoặc được người có thẩm quyền chấp nhận rõ ràng.
- Môi trường và build được ghi nhận đầy đủ.
- Những test bị chặn hoặc chưa chạy đã có lý do và tác động.
- Kết quả, bằng chứng và defect đã được liên kết với test case.

Không nên dùng một tỷ lệ pass chung làm điều kiện duy nhất. Ví dụ 98% test đạt vẫn có thể không đủ nếu 2% còn lại bao gồm kiểm tra phân quyền hoặc thanh toán bắt buộc.

### Báo cáo rủi ro chưa được kiểm tra

Khi một test không được chạy, hãy ghi:

| Trường | Nội dung |
|---|---|
| Test / Risk ID | Định danh test và rủi ro liên quan |
| Lý do chưa chạy | Thiếu môi trường, thời gian, dữ liệu hoặc phụ thuộc |
| Ảnh hưởng | Hành vi nào chưa có bằng chứng |
| Phương án thay thế | Nếu có, mô tả phạm vi và giới hạn của nó |
| Mức rủi ro còn lại | Đánh giá sau các kiểm tra đã thực hiện |
| Người quyết định | Người chấp nhận hoặc yêu cầu xử lý rủi ro |
| Hành động tiếp theo | Bổ sung test, khôi phục môi trường hoặc theo dõi sau phát hành |

Việc một test bị bỏ qua không tự động đồng nghĩa phát hành phải dừng. Tuy nhiên, quyết định tiếp tục cần dựa trên mức rủi ro còn lại và thẩm quyền chấp nhận rủi ro, với thông tin rõ ràng.

## 12. Ví dụ thực hành: chọn test cho bản phát hành thanh toán

Giả sử bản phát hành có thay đổi cách xử lý callback thanh toán. Nhóm có 90 phút, một môi trường sandbox, một tài khoản merchant thử nghiệm và hai tester. Mục tiêu là xác nhận luồng thanh toán không gây sai trạng thái hoặc thu tiền trùng.

### Rủi ro và test đề xuất

| Risk ID | Rủi ro | Mức ưu tiên |
|---|---|---|
| R1 | Thanh toán thành công nhưng đơn không được cập nhật | Rất cao |
| R2 | Callback lặp ghi nhận nhiều giao dịch | Rất cao |
| R3 | Callback thất bại nhưng đơn được đánh dấu Paid | Cao |
| R4 | Tổng tiền trong đơn khác số tiền gửi cổng thanh toán | Cao |
| R5 | Nội dung email xác nhận sai | Trung bình |

| Test ID | Mục tiêu | Effort ước lượng | Phụ thuộc |
|---|---|---:|---|
| PAY-01 | Thanh toán thành công, xác minh trạng thái và giao dịch | 20 phút | Sandbox, đơn hợp lệ |
| PAY-02 | Gửi cùng callback thành công hai lần | 20 phút | PAY-01 hoặc dữ liệu giao dịch riêng |
| PAY-03 | Callback thất bại, đơn không được đánh dấu Paid | 15 phút | Sandbox |
| PAY-04 | Đối chiếu số tiền đơn và số tiền gửi cổng | 15 phút | Dữ liệu giá và phí |
| PAY-05 | Kiểm tra email xác nhận | 15 phút | Hộp thư thử nghiệm |
| PAY-06 | Kiểm tra callback sai chữ ký | 20 phút | Cấu hình khóa thử nghiệm |

Tổng effort là 105 phút nếu chạy tuần tự, vượt giới hạn 90 phút. Nhóm có thể chọn PAY-01, PAY-02, PAY-03 và PAY-04 với tổng 70 phút. PAY-06 cũng có thể là test bắt buộc nếu thay đổi chạm xác thực chữ ký; khi đó cần xem xét tăng thời gian, chuẩn bị dữ liệu song song hoặc giảm một phần phạm vi ít quan trọng hơn sau khi đánh giá rủi ro. PAY-05 có thể hoãn nếu email không thuộc phạm vi thay đổi và không phải tiêu chí phát hành bắt buộc.

### Lịch thực thi minh họa

| Thời gian | Công việc | Kết quả cần có |
|---|---|---|
| 0–10 phút | Xác minh build, sandbox và tài khoản | Môi trường sẵn sàng |
| 10–30 phút | PAY-01 | Bằng chứng callback thành công và trạng thái đơn |
| 30–50 phút | PAY-02 | Bằng chứng callback lặp không tạo giao dịch trùng |
| 50–65 phút | PAY-03 | Bằng chứng callback thất bại không đánh dấu Paid |
| 65–80 phút | PAY-04 | Bằng chứng đối chiếu số tiền |
| 80–90 phút | Tổng hợp kết quả, rà soát blocker và rủi ro còn lại | Báo cáo vòng kiểm thử |

Lịch này giả định các bước chuẩn bị dữ liệu nằm trong thời lượng đã ước lượng và không có thời gian chờ ngoài dự kiến. Nếu sandbox chậm hoặc callback không đến, nhóm cần cập nhật kế hoạch, ghi trạng thái Blocked và thông báo rủi ro chưa có bằng chứng.

### Cách báo cáo sau vòng test

Một báo cáo tốt cần nêu rõ:

- Build và môi trường đã kiểm tra.
- Mục tiêu bao phủ và test bắt buộc.
- Test đã chạy, kết quả và bằng chứng.
- Test không chạy hoặc bị chặn, kèm lý do.
- Lỗi phát hiện, mức độ nghiêm trọng và tác động.
- Rủi ro còn lại và người có thẩm quyền quyết định.
- Các hành động tiếp theo và thời điểm cần hoàn tất.

Nếu PAY-06 chưa chạy, báo cáo không được tuyên bố đã xác minh xác thực callback. Có thể nêu PAY-01 đến PAY-04 đạt, đồng thời chỉ rõ rủi ro chữ ký còn chưa được kiểm tra và quyết định xử lý tương ứng.

## 13. Những sai lầm thường gặp khi chọn tập test

- **Chọn theo số lượng:** cố chạy càng nhiều test càng tốt nhưng bỏ sót một rủi ro nghiêm trọng.
- **Chỉ dựa vào điểm rủi ro:** bỏ qua phụ thuộc, tiêu chí bắt buộc và độ sẵn sàng.
- **Ước lượng thiếu chi phí chuẩn bị:** kế hoạch chỉ tính thời gian thao tác, không tính dữ liệu, chờ đợi và dọn dẹp.
- **Bỏ test khó chạy:** loại test có chi phí cao dù nó kiểm tra rủi ro lớn, mà không ghi nhận rủi ro còn lại.
- **Nhầm thứ tự với lựa chọn:** xếp hạng test nhưng không kiểm tra tổng thời gian và tranh chấp tài nguyên.
- **Dùng test thay thế quá mức:** unit test hoặc mock được coi như bằng chứng đầy đủ cho tích hợp thật.
- **Không cập nhật khi có lỗi mới:** tiếp tục chạy kế hoạch cũ dù ưu tiên đã thay đổi.
- **Báo cáo tỷ lệ pass thiếu ngữ cảnh:** không nêu mẫu số, test bị chặn hoặc tiêu chí bắt buộc.
- **Không lưu quyết định:** vòng sau không biết vì sao một test đã bị bỏ hoặc rủi ro được chấp nhận.

## 14. Quy trình thực hành

Khi phải chọn tập test dưới giới hạn nguồn lực, hãy làm theo trình tự:

1. Xác định mục tiêu của vòng kiểm thử và quyết định cần hỗ trợ.
2. Ghi thời gian, nhân lực, môi trường, dữ liệu và phụ thuộc hiện có.
3. Xác định rủi ro sản phẩm, yêu cầu và tiêu chí bao phủ bắt buộc.
4. Liên kết rủi ro với test condition, test case và bằng chứng dự kiến.
5. Ước lượng effort, thời lượng lịch và tài nguyên độc quyền của từng test.
6. Đánh dấu test bắt buộc, đánh giá độ sẵn sàng và các phụ thuộc.
7. Chọn tập test tối đa hóa giá trị bao phủ trong giới hạn, có xét các tổ hợp và điều kiện thực thi.
8. Xếp lịch để có phản hồi sớm, chạy song song khi an toàn và tránh tranh chấp tài nguyên.
9. Theo dõi kết quả thực tế, điều chỉnh ưu tiên khi xuất hiện thông tin mới.
10. Đối chiếu điều kiện dừng, lưu bằng chứng và báo cáo rõ rủi ro chưa được kiểm tra.

Một tập test phù hợp với giới hạn nguồn lực phải cho thấy nhóm đã kiểm tra điều gì, vì sao chọn những test đó, tiêu chí nào chưa được bao phủ và ai chịu trách nhiệm với rủi ro còn lại. Cách lựa chọn có căn cứ giúp nhóm sử dụng thời gian hiệu quả và giúp người ra quyết định hiểu chính xác mức độ tin cậy của bản phát hành.

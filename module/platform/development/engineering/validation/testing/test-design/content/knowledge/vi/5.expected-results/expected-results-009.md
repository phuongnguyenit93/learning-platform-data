# Kết quả không xác định hoặc không có đáp án duy nhất

Không phải test case nào cũng có một kết quả đầu ra cố định để so sánh từng ký tự hoặc từng giá trị. Trong hệ thống bất đồng bộ, phân tán, có yếu tố ngẫu nhiên hoặc xử lý dữ liệu phức tạp, cùng một đầu vào có thể tạo ra nhiều kết quả hợp lệ. Một số yêu cầu chỉ quy định tính chất mà kết quả phải thỏa mãn, chẳng hạn tổng tiền nằm trong sai số cho phép, trạng thái cuối cùng phải nhất quán hoặc một tác vụ phải hoàn tất trong một khoảng thời gian.

Trong thiết kế test, thách thức là xác định được **điều kiện nào làm một kết quả được xem là đúng** khi không thể nêu trước một đáp án duy nhất. Người kiểm thử cần một oracle đủ rõ để phân biệt kết quả hợp lệ, kết quả vi phạm yêu cầu và trường hợp chưa đủ bằng chứng. Nếu oracle quá chặt, test có thể báo lỗi giả với một kết quả hợp lệ. Nếu oracle quá rộng, test có thể chấp nhận cả lỗi thật.

## 1. Hiểu vì sao kết quả không có một đáp án cố định

Trước khi thiết kế oracle, hãy xác định nguyên nhân khiến kết quả thay đổi. Các trường hợp thường gặp không giống nhau và cần cách xử lý riêng.

| Tình huống | Vì sao không có một kết quả duy nhất? | Ví dụ |
|---|---|---|
| Yêu cầu chưa đặc tả đủ | Quy tắc chưa nói rõ cách chọn hoặc cách xử lý | Hai kết quả tìm kiếm có cùng điểm xếp hạng nhưng chưa quy định thứ tự |
| Nhiều kết quả đều hợp lệ | Đặc tả cho phép nhiều cách thể hiện cùng một ý nghĩa | Một bộ lọc có thể trả các phần tử bằng nhau theo thứ tự bất kỳ |
| Thực thi không xác định | Lịch chạy, luồng hoặc thông điệp đến theo thứ tự khác nhau | Hai yêu cầu cập nhật cùng một tài khoản đồng thời |
| Xử lý bất đồng bộ | Kết quả xuất hiện sau một khoảng thời gian thay đổi | Trạng thái đơn được cập nhật sau callback |
| Có yếu tố ngẫu nhiên | Thuật toán dùng seed hoặc lấy mẫu | Sinh mã, phân bổ thử nghiệm hoặc mô hình sinh nội dung |
| Phụ thuộc môi trường | Kết quả phụ thuộc thời gian, múi giờ, cấu hình hoặc dịch vụ ngoài | Giá chuyển đổi lấy từ nguồn tỷ giá tại thời điểm truy vấn |
| Tính toán gần đúng | Kết quả chịu sai số số học hoặc thuật toán | Số thực, tối ưu hóa, mô phỏng hoặc mô hình học máy |

Điểm quan trọng là phân biệt **không xác định theo thiết kế** với **không rõ vì thiếu yêu cầu**. Nếu hệ thống được phép trả về một trong nhiều kết quả, tập kết quả hợp lệ phải được mô tả. Nếu chưa ai quyết định kết quả nào là đúng, đó là khoảng trống đặc tả cần được làm rõ; không nên tự biến mọi kết quả quan sát được thành kết quả hợp lệ.

### Phân biệt bốn dạng kỳ vọng

1. **Kỳ vọng chính xác:** một đầu vào phải cho một kết quả xác định, ví dụ `2 + 3 = 5`.
2. **Kỳ vọng thuộc một tập:** đầu ra có thể là một trong nhiều giá trị được phép, ví dụ một trong các mã trạng thái đã định nghĩa.
3. **Kỳ vọng theo tính chất:** đầu ra có thể khác nhau nhưng phải thỏa một hoặc nhiều điều kiện, ví dụ danh sách không chứa bản ghi trùng.
4. **Kỳ vọng theo thống kê hoặc sai số:** kết quả được đánh giá qua phân phối, tỷ lệ, khoảng sai số hoặc ngưỡng chất lượng đã quy định.

Một test có thể kết hợp nhiều dạng. Ví dụ API tìm kiếm cần trả đúng schema, có đủ các bản ghi thỏa bộ lọc, không có bản ghi trùng và sắp xếp đúng theo thứ tự ưu tiên. Chỉ phần thứ tự giữa các bản ghi đồng hạng có thể được phép thay đổi.

## 2. Xác định test oracle phù hợp

Test oracle là cơ sở để quyết định kết quả quan sát có đáp ứng yêu cầu hay không. Oracle không nhất thiết là một giá trị mẫu duy nhất. Nó có thể là tập giá trị, biểu thức kiểm tra, bất biến, quan hệ giữa nhiều lần chạy hoặc tiêu chí thống kê.

Trước khi chọn oracle, hãy trả lời:

- Đặc tả có nói rõ kết quả chính xác hay cho phép nhiều kết quả không?
- Những thuộc tính nào bắt buộc phải đúng trong mọi lần chạy?
- Thuộc tính nào có thể thay đổi và giới hạn thay đổi là gì?
- Có thể kiểm tra bằng dữ liệu độc lập, công thức hoặc hợp đồng khác không?
- Cần quan sát trong khoảng thời gian hoặc số lần chạy nào?
- Có yếu tố môi trường nào cần cố định hoặc ghi lại để tái hiện?

### Không tự suy đoán khi yêu cầu còn mơ hồ

Ví dụ yêu cầu ghi “hiển thị các kết quả phù hợp nhất” nhưng không định nghĩa cách xếp hạng, cách xử lý kết quả đồng điểm hoặc tiêu chí liên quan. Có thể xác minh rằng kết quả phù hợp với từ khóa, nhưng chưa thể kết luận thứ tự cụ thể là đúng hay sai.

Hãy ghi vấn đề cần xác nhận, chẳng hạn:

| Vấn đề | Câu hỏi cần làm rõ | Ảnh hưởng đến test |
|---|---|---|
| Kết quả đồng điểm | Có cần thứ tự ổn định theo ngày tạo hoặc mã bản ghi không? | Xác định oracle cho thứ tự |
| Điểm phù hợp bằng nhau | Có chấp nhận mọi thứ tự giữa các phần tử đồng hạng không? | Xác định tập kết quả hợp lệ |
| Không có kết quả | Trả danh sách rỗng hay thông báo riêng? | Xác định đầu ra chính xác |
| Điểm phù hợp gần bằng nhau | Có quy tắc làm tròn hoặc ngưỡng phân biệt không? | Xác định độ chính xác và cách so sánh |

Trong khi chờ xác nhận, có thể thiết kế phần test đã rõ và đánh dấu phần phụ thuộc là chưa thể kết luận. Nếu cần dùng giả định để tiếp tục, phải ghi giả định, người xác nhận và phạm vi áp dụng. Không được trình bày giả định như yêu cầu đã phê duyệt.

## 3. Biểu diễn kết quả hợp lệ bằng tập giá trị

Khi đặc tả cho phép một số kết quả cụ thể, hãy mô tả tập kết quả hợp lệ (*allowed outcome set*). Test đạt khi kết quả thực tế thuộc tập đó và các điều kiện khác cũng được thỏa mãn.

Ví dụ một dịch vụ có thể trả về một trong ba trạng thái hợp lệ:

```text
allowed_status = {ACCEPTED, PENDING_REVIEW, REJECTED}
```

Kiểm tra thuộc tính `status` thuộc tập này là cần thiết nhưng chưa đủ. Cần kiểm tra trạng thái phù hợp với điều kiện đầu vào. Ví dụ, yêu cầu thiếu thông tin bắt buộc không được trả `ACCEPTED` nếu quy tắc yêu cầu phải từ chối hoặc chờ bổ sung.

Với dữ liệu dạng danh sách, có thể cho phép nhiều thứ tự nhưng vẫn yêu cầu cùng tập phần tử:

```text
expected_members = {A, B, C}
actual_members   = {C, A, B}
```

Nếu thứ tự không thuộc hợp đồng, hai danh sách trên có thể tương đương về nội dung. Tuy nhiên, nếu API cam kết sắp xếp tăng dần theo thời gian, thứ tự vẫn phải được kiểm tra.

### Phân biệt tập hợp và danh sách

- **Tập hợp:** thứ tự không quan trọng và mỗi phần tử chỉ xuất hiện một lần.
- **Danh sách:** thứ tự có ý nghĩa; phần tử trùng có thể được phép hoặc bị cấm theo hợp đồng.
- **Đa tập:** thứ tự không quan trọng nhưng số lần xuất hiện của từng phần tử có ý nghĩa.

Chọn cách so sánh đúng với ngữ nghĩa của dữ liệu. Nếu dùng phép so sánh tập hợp cho một API phải trả kết quả theo thứ tự, test có thể bỏ sót lỗi sắp xếp. Nếu dùng so sánh chuỗi chính xác cho một tập hợp không có thứ tự, test có thể tạo báo lỗi giả.

## 4. Kiểm tra bằng điều kiện và bất biến

Khi không biết chính xác đầu ra, có thể kiểm tra các điều kiện mà mọi đầu ra hợp lệ đều phải thỏa. Những điều kiện này thường được gọi là thuộc tính (*property*) hoặc bất biến (*invariant*).

Ví dụ với danh sách kết quả tìm kiếm:

- Mọi phần tử đều thỏa bộ lọc.
- Không có mã bản ghi trùng.
- Số phần tử không vượt giới hạn trang.
- Các trường bắt buộc có kiểu và định dạng hợp lệ.
- Tổng số bản ghi không âm và chỉ số trang hợp lệ.
- Nếu hợp đồng yêu cầu sắp xếp, thứ tự phải tuân theo khóa đã nêu.

Ví dụ với đặt chỗ:

\[
0 \le child\_count \le party\_size
\]

Trạng thái có thể khác nhau giữa các lần chạy do lịch xử lý, nhưng bất biến dữ liệu phải đúng ở mọi trạng thái đã được công bố là ổn định.

### Kiểm tra quan hệ giữa đầu vào và đầu ra

Một số thuộc tính chỉ có thể kiểm tra khi so sánh kết quả với đầu vào:

- Số lượng phần tử trả về không vượt giới hạn `page_size`.
- Mọi mã sản phẩm được trả về đều thuộc danh sách mã được yêu cầu.
- Tổng các phần phân bổ bằng tổng cần phân bổ theo độ chính xác cho phép.
- Sau thao tác tăng số lượng thêm 1, số lượng mới bằng số lượng cũ cộng 1 nếu không có quy tắc giới hạn nào ngăn cản.
- Một yêu cầu đọc không được làm thay đổi dữ liệu nghiệp vụ.

Oracle theo tính chất cần có điều kiện rõ ràng. “Dữ liệu hợp lý” không phải điều kiện đủ để kết luận đạt. Hãy viết thành biểu thức, tập ràng buộc hoặc câu kiểm tra có thể tự động hóa.

## 5. Dùng khoảng sai số cho kết quả gần đúng

Với số thực, phép tính gần đúng hoặc thuật toán tối ưu, so sánh bằng tuyệt đối có thể không phù hợp. Hãy định nghĩa sai số cho phép dựa trên yêu cầu, đơn vị và tác động nghiệp vụ.

### Sai số tuyệt đối

Sai số tuyệt đối là độ chênh giữa giá trị thực tế và giá trị tham chiếu:

\[
|actual - expected| \le \epsilon
\]

Ví dụ, hệ thống tính khoảng cách với sai số tối đa 0,01 km. Khi đó `actual = 10,004 km` có thể đạt nếu `expected = 10 km` và `ε = 0,01 km`.

### Sai số tương đối

Khi độ lớn của giá trị thay đổi nhiều, có thể dùng sai số tương đối:

\[
\frac{|actual - expected|}{|expected|} \le \delta
\]

Ví dụ sai số không vượt 0,1% so với giá trị tham chiếu. Cần xác định riêng cách xử lý khi giá trị tham chiếu bằng 0 hoặc rất gần 0; không được chia cho 0 hoặc tạo ngưỡng vô nghĩa.

### So sánh hỗn hợp

Một điều kiện hỗn hợp có thể dùng ngưỡng tuyệt đối cho giá trị nhỏ và ngưỡng tương đối cho giá trị lớn:

\[
|actual - expected| \le \max(\epsilon, \delta |expected|)
\]

Đây là mẫu toán học; giá trị `ε` và `δ` phải được quy định theo miền nghiệp vụ. Không nên chọn dung sai chỉ vì nó làm test hiện tại đạt.

### Xác định dung sai có ý nghĩa

Khi đặt dung sai, cần xét:

- Đơn vị và độ phân giải của dữ liệu.
- Sai số tích lũy qua nhiều phép tính.
- Quy tắc làm tròn và thời điểm làm tròn.
- Độ chính xác mà người dùng hoặc hệ thống tích hợp cần.
- Tác động tài chính hoặc vận hành nếu sai số vượt ngưỡng.

Với tiền tệ, không nên áp dụng dung sai tùy tiện. Nếu quy tắc yêu cầu chính xác đến đơn vị tiền nhỏ nhất, hãy kiểm tra chính xác theo đơn vị đó và mô hình hóa rõ cách làm tròn. Với tọa độ hoặc đo lường vật lý, dung sai có thể được xác định theo độ chính xác thiết bị.

## 6. Kiểm tra hệ thống bất đồng bộ và nhất quán cuối cùng

Trong hệ thống bất đồng bộ, một yêu cầu có thể được tiếp nhận trước khi kết quả cuối cùng sẵn sàng. Trạng thái trung gian như `PENDING` hoặc `PROCESSING` có thể là hợp lệ trong một khoảng thời gian.

Không nên kiểm tra bằng một khoảng `sleep` cố định rồi kết luận. Hãy xác định điều kiện hoàn tất và thời hạn chờ:

```text
deadline = now + 5 seconds

repeat until deadline:
    read current status
    if status == COMPLETED:
        assert final result is valid
        pass
    if status == FAILED:
        assert failure reason matches the contract
        stop
    wait for a short polling interval

if deadline reached:
    fail with timeout evidence
```

Đoạn mã là mô tả thuật toán. Khoảng 5 giây và chu kỳ polling chỉ là ví dụ; chúng phải xuất phát từ SLA hoặc hợp đồng thực tế. Nếu hệ thống có cơ chế sự kiện hoặc webhook, có thể chờ sự kiện với deadline thay vì polling liên tục.

### Định nghĩa các trạng thái quan sát được

Ví dụ một tác vụ xuất báo cáo:

| Thời điểm / trạng thái | Kết quả kỳ vọng |
|---|---|
| Ngay sau khi gửi yêu cầu | Trả mã tiếp nhận và mã tác vụ hợp lệ |
| Trong lúc xử lý | Có thể là `QUEUED` hoặc `RUNNING` |
| Trước deadline | Chuyển sang trạng thái kết thúc phù hợp với tính hợp lệ của đầu vào; dữ liệu hợp lệ phải hoàn tất, dữ liệu không hợp lệ phải trả lỗi đã định nghĩa |
| Khi `COMPLETED` | Có tệp kết quả đọc được và đúng cấu trúc |
| Khi `FAILED` | Có mã lỗi được định nghĩa, không tạo tệp hoàn chỉnh giả |
| Sau khi kết thúc | Trạng thái không quay về `RUNNING` nếu không có lần chạy mới |

Nếu yêu cầu cho phép một tác vụ chưa hoàn tất khi deadline kết thúc, kết quả có thể là timeout được phân loại riêng. Nếu SLA quy định phải hoàn tất trước deadline, timeout là lỗi. Phải phân biệt hai trường hợp này.

### Kiểm tra nhất quán cuối cùng

Một số hệ thống cho phép dữ liệu ở các thành phần được cập nhật lệch thời điểm. Khi đó, hãy xác định:

- Trạng thái nào được xem là đã hoàn tất.
- Những thành phần nào phải nhất quán tại thời điểm đó.
- Thời gian tối đa để bản sao hoặc chỉ mục được cập nhật.
- Có cho phép đọc dữ liệu cũ trong cửa sổ hội tụ không.
- Có bảo đảm dữ liệu chỉ tiến tới trạng thái mới, không quay lui không.

Ví dụ sau khi thanh toán thành công, bản ghi giao dịch có thể được ghi trước bản ghi hóa đơn. Nếu hợp đồng cho phép độ trễ tối đa 3 giây, test có thể xác minh cả hai bản ghi nhất quán trong khoảng thời gian đó. Nếu vượt deadline, cần lưu timestamp, ID giao dịch, trạng thái ở từng hệ thống và log tương quan.

## 7. Kiểm thử đồng thời khi thứ tự thực thi thay đổi

Khi nhiều yêu cầu chạy cùng lúc, thứ tự xử lý có thể khác nhau giữa các lần chạy. Một test không nên giả định một lịch thực thi cụ thể nếu hệ thống không cam kết lịch đó.

Ví dụ tồn kho còn một sản phẩm và hai khách hàng cùng đặt mua. Hệ thống có thể xử lý yêu cầu A trước hoặc B trước. Cả hai lịch đều hợp lệ nếu các bất biến sau được giữ:

- Chỉ một đơn được xác nhận thành công.
- Số lượng tồn không âm.
- Không tạo hai giao dịch trừ kho cho cùng một đơn.
- Yêu cầu còn lại nhận kết quả hết hàng hoặc trạng thái từ chối phù hợp.

Test nên kiểm tra các bất biến và kết quả cuối cùng, thay vì yêu cầu A luôn thắng B. Nếu nghiệp vụ quy định ưu tiên theo thời điểm nhận yêu cầu, cần có dấu thời gian hoặc cơ chế thứ tự có thể kiểm chứng để xác minh quy tắc đó.

### Kiểm tra tính idempotent

Với thao tác có thể được gửi lại, cùng một yêu cầu hoặc sự kiện lặp không được tạo tác động phụ trùng lặp nếu hợp đồng yêu cầu idempotent.

Ví dụ gửi cùng callback thanh toán hai lần:

| Điều cần kiểm tra | Kết quả kỳ vọng |
|---|---|
| Số giao dịch được ghi nhận | Chỉ một giao dịch cho cùng mã sự kiện |
| Trạng thái đơn | Không bị chuyển sai hoặc quay lui |
| Số tiền | Không bị cộng hoặc trừ hai lần |
| Phản hồi callback lặp | Theo hợp đồng, có thể trả thành công đã xử lý hoặc mã phản hồi lặp |
| Audit log | Có thể ghi nhận hai lần nhận nhưng phân biệt được một tác động nghiệp vụ |

Test có thể chạy nhiều lần hoặc đảo thứ tự thông điệp nếu môi trường cho phép. Cần lưu mã tương quan và dữ liệu ban đầu để xác định lỗi đến từ sản phẩm hay do test dùng chung dữ liệu.

## 8. Kiểm thử thuật toán ngẫu nhiên và kết quả xác suất

Một số thuật toán được thiết kế để tạo kết quả khác nhau giữa các lần chạy. Ví dụ chọn mẫu ngẫu nhiên, phân nhóm A/B hoặc mô hình đưa ra điểm dự đoán. So sánh với một đầu ra cố định có thể không phù hợp.

Có ba hướng kiểm tra thường dùng:

### Cố định seed khi cần tái hiện

Nếu thuật toán hỗ trợ seed, hãy cố định seed trong test nhằm tạo chuỗi kết quả có thể lặp lại. Ghi seed, phiên bản thuật toán và cấu hình vào bằng chứng. Cách này hữu ích cho unit test và điều tra lỗi.

Seed cố định không chứng minh chất lượng phân phối ngẫu nhiên trong mọi trường hợp. Cần có kiểm tra riêng với nhiều seed hoặc nhiều mẫu để đánh giá đặc tính thống kê.

### Kiểm tra thuộc tính thay vì một mẫu cụ thể

Ví dụ bộ chọn ngẫu nhiên cần bảo đảm:

- Mọi phần tử được chọn đều thuộc tập đầu vào.
- Không chọn trùng nếu yêu cầu lấy mẫu không hoàn lại.
- Số lượng phần tử trả về đúng yêu cầu.
- Không làm thay đổi tập dữ liệu nguồn.
- Phân phối đáp ứng tiêu chí đã được đặc tả khi kiểm tra thống kê.

### Kiểm tra phân phối bằng tiêu chí thống kê

Nếu yêu cầu nói mỗi nhóm có xác suất gần 50%, cần xác định số lần thử, ngưỡng sai lệch, phương pháp đánh giá và mức tin cậy. Không nên kết luận thuật toán sai chỉ vì một mẫu nhỏ không có đúng 50/50.

Một tiêu chí có thể dựa trên khoảng tin cậy hoặc kiểm định thống kê phù hợp. Cần lưu số mẫu, seed hoặc cách tạo mẫu, phiên bản thuật toán, thống kê quan sát và ngưỡng quyết định. Nếu có nhiều lần chạy, phải cân nhắc xác suất báo lỗi giả do kiểm tra lặp.

Với mô hình học máy hoặc hệ thống có đầu ra xác suất, có thể đánh giá:

- Chất lượng trên tập dữ liệu kiểm thử được cố định và gắn phiên bản.
- Các chỉ số như precision, recall, F1 hoặc sai số theo mục tiêu sản phẩm.
- Ngưỡng chấp nhận và cách xử lý các lớp hiếm.
- Độ ổn định giữa các lần chạy hoặc giữa các môi trường.
- Các nhóm dữ liệu mà chất lượng cần được theo dõi riêng.

Không nên yêu cầu mô hình trả cùng một câu chữ trong mọi lần chạy nếu hợp đồng cho phép diễn đạt khác nhau. Hãy kiểm tra cấu trúc, tính chất, giới hạn nội dung hoặc chỉ số chất lượng đã định nghĩa. Nếu nội dung có yêu cầu an toàn hoặc nghiệp vụ cụ thể, các điều kiện đó vẫn phải được kiểm tra rõ ràng.

## 9. Dùng kiểm thử quan hệ hoặc metamorphic testing

Khi không có kết quả tham chiếu chính xác, đôi khi ta vẫn biết quan hệ phải đúng giữa nhiều lần chạy. Kiểm thử biến đổi (*metamorphic testing*) tạo đầu vào mới từ đầu vào ban đầu và kiểm tra quan hệ giữa các kết quả.

Ví dụ:

| Hệ thống | Biến đổi đầu vào | Quan hệ kỳ vọng |
|---|---|---|
| Tìm kiếm | Thêm một điều kiện lọc hẹp hơn | Kết quả mới là tập con của kết quả trước |
| Sắp xếp | Đảo thứ tự dữ liệu đầu vào | Kết quả đã sắp xếp vẫn theo cùng khóa và thứ tự |
| Tính tổng | Chia một nhóm thành hai nhóm con rồi cộng kết quả | Tổng hai phần bằng tổng ban đầu theo quy tắc làm tròn |
| Nén và giải nén | Nén rồi giải nén dữ liệu | Nội dung sau giải nén bằng nội dung ban đầu |
| Phân trang | Ghép các trang liên tiếp | Không thiếu hoặc lặp bản ghi nếu dữ liệu không đổi trong lúc đọc |
| Chuẩn hóa | Áp dụng chuẩn hóa hai lần | Kết quả không đổi sau lần đầu nếu phép chuẩn hóa idempotent |

Quan hệ metamorphic cần dựa trên tính chất đúng của miền bài toán. Ví dụ thêm bộ lọc thường tạo tập con nếu bộ lọc có ngữ nghĩa giao; điều này không đúng nếu sản phẩm dùng logic mở rộng hoặc thay đổi xếp hạng theo ngữ cảnh. Hãy xác nhận giả định trước khi dùng quan hệ làm oracle.

### Ví dụ với tìm kiếm không có thứ tự duy nhất

Giả sử dịch vụ tìm kiếm trả về các sản phẩm phù hợp và cho phép mọi thứ tự giữa những sản phẩm có cùng điểm. Test có thể:

1. Gửi truy vấn với một tập dữ liệu cố định.
2. Kiểm tra mỗi sản phẩm trả về đều khớp điều kiện tìm kiếm.
3. Kiểm tra không có mã sản phẩm trùng.
4. Kiểm tra điểm phù hợp không tăng nếu hợp đồng yêu cầu sắp xếp giảm dần.
5. Với các sản phẩm đồng điểm, chấp nhận mọi thứ tự nếu đặc tả không yêu cầu khóa phụ.
6. Thêm bộ lọc danh mục và xác minh kết quả mới chỉ chứa sản phẩm thuộc danh mục đó.

Như vậy, test kiểm tra phần có thể xác định mà không áp đặt thứ tự chưa được đặc tả.

## 10. Kiểm soát biến thiên để test có thể tái hiện

Khi kết quả thay đổi theo môi trường hoặc thời điểm, cần ghi nhận và kiểm soát các yếu tố có thể ảnh hưởng.

Các yếu tố nên ghi lại:

- Phiên bản ứng dụng, build, cấu hình và feature flag.
- Thời điểm chạy và múi giờ.
- Seed ngẫu nhiên nếu có.
- Dữ liệu đầu vào, trạng thái ban đầu và mã tương quan.
- Phiên bản dịch vụ phụ thuộc hoặc mock đang dùng.
- Tải hệ thống hoặc điều kiện đồng thời nếu liên quan.
- Ngưỡng thời gian, sai số hoặc tiêu chí thống kê.

Các kỹ thuật giúp giảm biến thiên không cần thiết:

- Dùng clock có thể điều khiển trong unit test cho quy tắc phụ thuộc thời gian.
- Cố định dữ liệu và seed khi kiểm tra khả năng tái hiện.
- Tạo dữ liệu độc lập cho từng test để tránh tranh chấp.
- Dùng mock ở cấp phù hợp để cô lập logic, đồng thời vẫn có test tích hợp với dịch vụ thật.
- Chờ điều kiện hoàn tất với deadline thay vì chờ một khoảng thời gian tùy ý.
- Ghi log có mã tương quan để nối sự kiện giữa các dịch vụ.

Không nên cố định mọi yếu tố trong tất cả test. Nếu mục tiêu là kiểm tra hệ thống phân tán dưới điều kiện thực tế, cần giữ lại một mức biến thiên có chủ đích và kiểm tra bất biến trong các lịch thực thi khác nhau.

## 11. Viết test case khi kết quả không có đáp án duy nhất

Test case cần mô tả rõ oracle và giới hạn được phép. Ngoài các trường thông thường, nên bổ sung:

| Trường | Nội dung |
|---|---|
| Oracle type | Chính xác, tập giá trị, thuộc tính, khoảng sai số, thời gian hoặc thống kê |
| Allowed outcomes | Tập kết quả hoặc điều kiện được chấp nhận |
| Forbidden outcomes | Kết quả chắc chắn vi phạm yêu cầu |
| Tolerance / deadline | Sai số, thời gian chờ hoặc ngưỡng thống kê |
| Variability controls | Seed, clock, dữ liệu, môi trường hoặc tải được cố định |
| Repeat policy | Số lần chạy hoặc điều kiện chạy lại |
| Evidence | Giá trị quan sát, log, timestamp, seed, thống kê và mã tương quan |

Ví dụ test cho tác vụ bất đồng bộ:

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-REPORT-ASYNC-004 |
| Mục tiêu | Xác minh tác vụ xuất báo cáo hoàn tất trong thời hạn đã quy định |
| Tiền điều kiện | Dịch vụ báo cáo hoạt động; bộ dữ liệu kiểm thử đã được tạo và có mã định danh |
| Đầu vào | Yêu cầu xuất báo cáo cho bộ dữ liệu đã chuẩn bị |
| Oracle type | Trạng thái cuối cùng và deadline |
| Allowed outcomes | `COMPLETED` trước deadline với bộ dữ liệu hợp lệ đang dùng trong test này |
| Forbidden outcomes | `FAILED` với dữ liệu hợp lệ; trạng thái treo quá deadline; `COMPLETED` nhưng thiếu tệp; tệp sai cấu trúc |
| Deadline | 5 giây theo SLA của môi trường test, nếu SLA áp dụng mức này |
| Bước thực hiện | Gửi yêu cầu, lưu mã tác vụ, chờ trạng thái bằng polling có deadline, tải tệp khi hoàn tất |
| Kết quả kỳ vọng | Trạng thái cuối phù hợp; nếu `COMPLETED`, tệp đọc được và chứa đúng dữ liệu nguồn |
| Bằng chứng | Mã tác vụ, timestamp gửi/hoàn tất, phản hồi trạng thái, tệp và log tương quan |

Ví dụ này cần được điều chỉnh theo SLA và hợp đồng thực tế. Với test đang dùng dữ liệu hợp lệ, `FAILED` là kết quả không đạt. Nên có một test riêng cho đầu vào không hợp lệ để xác minh trạng thái `FAILED` và mã lỗi tương ứng.

### Viết điều kiện đạt có thể tự động hóa

Thay vì viết “kết quả hợp lý”, hãy viết điều kiện kiểm tra cụ thể, ví dụ:

```text
assert status in allowed_statuses
assert all(item.matches_filter for item in results)
assert unique(results.item_id)
assert results.count <= page_size
assert abs(actual_total - expected_total) <= currency_tolerance
assert completed_at <= deadline
```

Các biểu thức chỉ minh họa cách diễn đạt oracle. Tên trường, tập trạng thái, công thức và dung sai phải khớp hợp đồng sản phẩm.

## 12. Phân loại kết quả thực thi chính xác

Khi oracle không phải một giá trị duy nhất, việc phân loại kết quả càng cần rõ ràng.

| Trạng thái | Khi sử dụng |
|---|---|
| Pass | Kết quả thực tế thỏa toàn bộ điều kiện oracle |
| Fail | Có ít nhất một điều kiện bắt buộc bị vi phạm |
| Inconclusive | Chưa đủ dữ liệu hoặc oracle chưa được xác định để kết luận |
| Blocked | Không thể thực thi do môi trường, quyền, dữ liệu hoặc phụ thuộc |
| Not run | Chưa thực hiện trong vòng kiểm thử |

Ví dụ, nếu hai kết quả đều nằm trong tập hợp được phép, test có thể đạt dù thứ tự khác nhau. Nếu kết quả nằm ngoài tập hợp, test không đạt. Nếu đặc tả chưa xác định thứ tự giữa hai kết quả đồng hạng, không nên tự kết luận một thứ tự là lỗi; test cho phần thứ tự đó cần được đánh dấu chưa thể kết luận cho đến khi có quy tắc.

Không nên dùng trạng thái Pass để che giấu việc thiếu oracle. Cũng không nên dùng Inconclusive cho một kết quả đã vi phạm một điều kiện rõ ràng. Nếu một test có nhiều điều kiện, hãy báo cáo từng điều kiện để xác định chính xác phần nào đạt và phần nào không đạt.

## 13. Những sai lầm thường gặp

- **So sánh chính xác quá mức:** dùng một chuỗi đầu ra cố định cho hệ thống được phép tạo nhiều kết quả hợp lệ.
- **Chấp nhận quá rộng:** cho rằng mọi kết quả đều đúng vì hệ thống có yếu tố ngẫu nhiên.
- **Nhầm thiếu đặc tả với ngẫu nhiên:** không yêu cầu chủ sở hữu làm rõ quy tắc còn thiếu.
- **Đặt dung sai tùy tiện:** chọn ngưỡng lớn để test luôn đạt mà không có căn cứ nghiệp vụ.
- **Dùng sleep cố định:** kiểm tra bất đồng bộ bằng một khoảng chờ không gắn với điều kiện hoàn tất hoặc SLA.
- **Bỏ qua bất biến:** chỉ kiểm tra trạng thái cuối mà quên dữ liệu trùng, số dư âm hoặc tác động phụ.
- **Dùng seed cố định cho mọi mục tiêu:** có khả năng tái hiện nhưng không kiểm tra được đặc tính phân phối.
- **Không lưu yếu tố biến thiên:** thiếu seed, thời điểm, build hoặc dữ liệu khiến lỗi khó tái hiện.
- **Đồng nhất mock với tích hợp:** mock xác minh logic cục bộ nhưng không chứng minh dịch vụ thật đáp ứng hợp đồng.
- **Báo cáo kết luận quá mức:** một số test đạt không chứng minh mọi kết quả hợp lệ hoặc mọi lịch thực thi đều đúng.

## 14. Quy trình thiết kế oracle cho kết quả không xác định

Khi nhận một yêu cầu mà kết quả không có đáp án duy nhất, hãy làm theo trình tự:

1. Xác định nguyên nhân biến thiên: đặc tả chưa rõ, nhiều kết quả hợp lệ, đồng thời, bất đồng bộ, ngẫu nhiên, môi trường hay gần đúng.
2. Xác nhận với chủ sở hữu yêu cầu phần nào được phép thay đổi và phần nào bắt buộc phải đúng.
3. Chọn loại oracle phù hợp: giá trị chính xác, tập kết quả, thuộc tính, bất biến, khoảng sai số, deadline, thống kê hoặc quan hệ metamorphic.
4. Định nghĩa rõ kết quả được phép, kết quả bị cấm, dung sai và điều kiện thời gian.
5. Cố định hoặc ghi nhận seed, clock, dữ liệu, build và phụ thuộc khi cần tái hiện.
6. Thiết kế dữ liệu và lịch thực thi để kiểm tra cả trường hợp hợp lệ, biên và tình huống bất thường.
7. Xác định số lần chạy hoặc phương pháp lấy mẫu nếu oracle có yếu tố thống kê.
8. Viết test case với điều kiện đạt cụ thể và bằng chứng có thể thu thập.
9. Phân loại Pass, Fail, Inconclusive, Blocked hoặc Not run theo bằng chứng.
10. Cập nhật oracle khi yêu cầu hoặc hành vi được phê duyệt thay đổi; giữ lịch sử phiên bản và liên kết truy vết.

Kết quả không cần luôn giống hệt nhau để có thể kiểm thử. Điều cần có là một quy tắc rõ ràng để đánh giá mọi kết quả quan sát được. Khi oracle mô tả đúng tập kết quả hợp lệ, bất biến, giới hạn sai số và thời gian, nhóm có thể phát hiện lỗi mà không tạo báo lỗi giả hoặc bỏ qua những sai lệch quan trọng.

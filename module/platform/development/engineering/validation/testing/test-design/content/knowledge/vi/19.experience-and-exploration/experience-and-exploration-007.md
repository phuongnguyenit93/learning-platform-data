# Dùng phản chứng hoặc thay đổi một yếu tố để điều tra hành vi

Khi một quy tắc nghiệp vụ có vẻ đơn giản nhưng hệ thống xử lý khác với dự đoán, người kiểm thử cần tìm cách xác định điều kiện nào làm thay đổi kết quả. Hai kỹ thuật hữu ích là **tìm phản chứng (counterexample)** và **thay đổi một yếu tố tại một thời điểm (one-factor-at-a-time, OFAT)**. Phản chứng giúp bác bỏ một giả thuyết bằng một trường hợp cụ thể không thỏa quy tắc. OFAT giúp cô lập ảnh hưởng của một biến bằng cách giữ các điều kiện khác ổn định rồi chỉ thay đổi một yếu tố.

Hai kỹ thuật này phù hợp với kiểm thử khám phá và điều tra hành vi: người kiểm thử quan sát hệ thống, hình thành giả thuyết, chọn dữ liệu có chủ đích, thực hiện thử nghiệm và điều chỉnh giả thuyết theo bằng chứng. Chúng cũng bổ trợ cho các kỹ thuật thiết kế test có cấu trúc như phân lớp tương đương, giá trị biên, bảng quyết định và kiểm thử chuyển trạng thái.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là chuyển yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Bài viết này trình bày cách dùng phản chứng và OFAT để điều tra hành vi, cách tạo một test có thể tái lập từ phát hiện khám phá và cách tránh kết luận sai khi có nhiều yếu tố tương tác.

## 1. Hai kỹ thuật và mục đích sử dụng

| Kỹ thuật | Cách thực hiện | Câu hỏi chính | Kết quả mong đợi |
|---|---|---|---|
| Phản chứng (counterexample) | Tìm một đầu vào, trạng thái hoặc chuỗi sự kiện làm một giả thuyết không còn đúng | Có trường hợp cụ thể nào vi phạm quy tắc hoặc bất biến này không? | Một trường hợp bác bỏ giả thuyết, kèm bằng chứng và điều kiện tái lập |
| Thay đổi một yếu tố (OFAT) | Giữ baseline và thay đổi đúng một yếu tố trong mỗi lần thử | Yếu tố nào làm kết quả thay đổi? | Hiểu được ảnh hưởng riêng của yếu tố trong bối cảnh đã cố định |

Phản chứng thường bắt đầu từ một khẳng định có phạm vi rõ, chẳng hạn “tổng tiền hoàn không bao giờ vượt tổng tiền đã thu”. Chỉ cần một trường hợp hợp lệ làm tổng hoàn vượt số tiền đã thu là đủ bác bỏ khẳng định đó. OFAT thường bắt đầu từ một trường hợp baseline đã hiểu rõ, sau đó thay một yếu tố như loại khách, số tiền, vai trò hoặc trạng thái để quan sát khác biệt.

Hai kỹ thuật không thay thế nhau. OFAT giúp khoanh vùng yếu tố có ảnh hưởng; phản chứng giúp kiểm tra một giả thuyết hoặc bất biến có đứng vững trước trường hợp cụ thể hay không. Một chuỗi điều tra có thể dùng cả hai: thay từng yếu tố để tìm vùng bất thường, sau đó thu nhỏ trường hợp lỗi thành phản chứng tối thiểu.

## 2. Bắt đầu bằng giả thuyết có thể kiểm tra

Một giả thuyết tốt mô tả điều kiện và hành vi dự kiến đủ rõ để có thể xác nhận hoặc bác bỏ. Tránh các phát biểu mơ hồ như “hệ thống tính tiền đúng” hoặc “quyền hoạt động hợp lý”.

Ví dụ:

- “Với cùng giỏ hàng và cùng chính sách, chỉ thành viên mới được giảm 10% khi tổng tiền hàng đạt ít nhất 500.000 đồng.”
- “Tổng số tiền hoàn lũy kế của một giao dịch không vượt số tiền đã thu thành công.”
- “Một yêu cầu đã phê duyệt không thể được phê duyệt lần thứ hai bằng cùng một quyết định.”
- “Khi số lượng tăng từ 1 lên 2 và đơn giá giữ nguyên, thành tiền của dòng hàng tăng gấp đôi trước khi áp dụng các khoản giảm giá khác.”

Mỗi giả thuyết cần xác định:

1. **Phạm vi:** chức năng, loại giao dịch, actor hoặc trạng thái nào được xét?
2. **Điều kiện:** dữ liệu, tiền điều kiện và lịch sử nào phải đúng?
3. **Hành vi dự kiến:** hệ thống phải chấp nhận, từ chối, tính toán hoặc chuyển trạng thái ra sao?
4. **Ngoại lệ:** có điều kiện nào làm quy tắc không áp dụng không?
5. **Bằng chứng:** quan sát response, dữ liệu lưu, trạng thái, sự kiện hay side effect nào?

Một giả thuyết càng cụ thể thì test càng dễ có expected result. Nếu yêu cầu chưa đủ rõ để xác định kết quả, hãy ghi đó là điểm cần làm rõ thay vì tự chọn một kết quả thuận tiện.

## 3. Tìm phản chứng để kiểm tra quy tắc

Phản chứng là một trường hợp cụ thể cho thấy một khẳng định tổng quát không đúng trong phạm vi đã nêu. Nếu giả thuyết là “mọi giao dịch hoàn tiền đều có số tiền hoàn không lớn hơn số tiền đã thu”, phản chứng phải là một giao dịch thỏa điều kiện đầu vào nhưng có số tiền hoàn lũy kế lớn hơn số tiền đã thu.

### 3.1. Các bước tìm phản chứng

1. Viết quy tắc dưới dạng một khẳng định có thể kiểm tra.
2. Xác định miền dữ liệu, trạng thái và tiền điều kiện mà khẳng định áp dụng.
3. Tìm tình huống có khả năng làm quy tắc thất bại: giá trị biên, dữ liệu lặp, thứ tự sự kiện, actor khác nhau hoặc thao tác đồng thời.
4. Chạy thử và quan sát cả kết quả chính lẫn tác động phụ.
5. Nếu phát hiện sai lệch, giữ lại đầu vào, lịch sử, môi trường và bằng chứng cần thiết.
6. Thu nhỏ trường hợp để loại bỏ yếu tố không cần thiết mà vẫn giữ được lỗi.
7. Đối chiếu với yêu cầu để xác định đây là lỗi sản phẩm, giả định sai hay quy tắc chưa được đặc tả.

### 3.2. Ví dụ: giới hạn số tiền hoàn

Giả sử quy tắc quy định tổng tiền hoàn của một giao dịch không vượt quá số tiền đã thu thành công. Một giao dịch đã thu 100.000 đồng. Khách hàng đã được hoàn 70.000 đồng; yêu cầu hoàn tiếp 40.000 đồng được gửi sau đó.

| Thuộc tính | Giá trị |
|---|---:|
| Số tiền đã thu thành công | 100.000 đồng |
| Tổng tiền đã hoàn trước yêu cầu mới | 70.000 đồng |
| Số tiền yêu cầu hoàn tiếp | 40.000 đồng |
| Tổng tiền hoàn nếu chấp nhận | 110.000 đồng |

Nếu hệ thống chấp nhận yêu cầu mới và ghi nhận tổng hoàn 110.000 đồng, trường hợp này là phản chứng cho bất biến “tổng hoàn không vượt số tiền đã thu”. Test cần xác minh cả response, tổng tiền hoàn lưu trong hệ thống, trạng thái yêu cầu và giao dịch gửi tới nhà cung cấp thanh toán. Chỉ kiểm tra thông báo lỗi hoặc thành công trên giao diện là chưa đủ.

Test hồi quy sau khi xác nhận lỗi có thể được đặc tả như sau:

| Trường | Nội dung |
|---|---|
| Test ID | REFUND-LIMIT-NEG-01 |
| Tiền điều kiện | Giao dịch đã thu 100.000 đồng và đã hoàn 70.000 đồng |
| Đầu vào | Yêu cầu hoàn thêm 40.000 đồng cho cùng giao dịch |
| Hành động | Gửi yêu cầu hoàn tiền |
| Kết quả kỳ vọng | Từ chối do vượt số dư có thể hoàn; tổng hoàn vẫn là 70.000 đồng |
| Side effect | Không tạo lệnh hoàn 40.000 đồng mới ở nhà cung cấp |
| Bằng chứng | Response, bản ghi hoàn tiền, tổng số tiền hoàn và log tích hợp có correlation ID |

### 3.3. Phản chứng phải nằm trong phạm vi quy tắc

Một trường hợp không thỏa điều kiện áp dụng không nhất thiết bác bỏ quy tắc. Ví dụ, nếu chính sách chỉ áp dụng cho giao dịch đã thu thành công, một yêu cầu hoàn tiền cho giao dịch chưa từng thu tiền không phải phản chứng cho giới hạn tổng tiền hoàn của giao dịch đã thu. Nó là một negative test cho điều kiện tiền đề khác.

Trước khi kết luận, xác nhận:

- Đầu vào có thuộc miền mà quy tắc áp dụng không?
- Dữ liệu ban đầu có nhất quán và được chuẩn bị đúng không?
- Có ngoại lệ hoặc quyền đặc biệt được quy định không?
- Hành vi quan sát được có phải kết quả cuối cùng hay chỉ là trạng thái trung gian?
- Bằng chứng có gắn đúng đối tượng và lần chạy không?

## 4. Thay đổi một yếu tố tại một thời điểm (OFAT)

OFAT bắt đầu bằng một trường hợp baseline. Mỗi lần thử tiếp theo chỉ thay đổi một yếu tố; những yếu tố còn lại, bao gồm trạng thái ban đầu và điều kiện môi trường, được giữ ổn định trong phạm vi có thể.

Ví dụ, để điều tra chính sách giảm giá, cố định giỏ hàng, đơn giá, tiền tệ, khu vực giao hàng, thời điểm và cấu hình. Sau đó thay riêng loại khách hoặc tổng tiền để quan sát ảnh hưởng.

### 4.1. Chọn baseline

Baseline nên là một trường hợp hợp lệ, có kết quả đã biết hoặc được quy định rõ. Ghi lại toàn bộ dữ liệu và trạng thái cần thiết để lần chạy sau có thể tái lập.

Một baseline hữu ích có:

- Một actor và quyền cụ thể.
- Dữ liệu đầu vào đầy đủ, không có trường ngầm thay đổi giữa các lần thử.
- Trạng thái và lịch sử ban đầu đã biết.
- Cấu hình, đồng hồ và dịch vụ phụ thuộc được kiểm soát.
- Expected result được xác định từ yêu cầu.

Không dùng một trường hợp đã có dữ liệu không rõ nguồn gốc làm baseline, vì thay đổi quan sát được có thể đến từ trạng thái cũ chứ không phải yếu tố đang thử.

### 4.2. Chỉ thay một yếu tố

Giả sử quy tắc giảm 10% cho thành viên có đơn từ 500.000 đồng. Baseline là thành viên, tổng tiền 500.000 đồng. Các biến thể sau thay đổi một yếu tố mỗi lần:

| Test | Loại khách | Tổng tiền hàng | Yếu tố thay đổi so với baseline | Kết quả kỳ vọng |
|---|---|---:|---|---|
| OFAT-00 | MEMBER | 500.000 | Baseline | Được giảm 10% |
| OFAT-01 | GUEST | 500.000 | Chỉ loại khách | Không được giảm |
| OFAT-02 | MEMBER | 499.999 | Chỉ tổng tiền | Không được giảm nếu ngưỡng là 500.000 trở lên |
| OFAT-03 | MEMBER | 500.001 | Chỉ tổng tiền | Được giảm 10% |

OFAT-01 giúp cô lập ảnh hưởng của loại khách trong khi tổng tiền giữ nguyên. OFAT-02 và OFAT-03 khảo sát hai phía của ngưỡng, mỗi lần chỉ đổi tổng tiền so với baseline. Các test cần xác minh số tiền giảm thực tế và số tiền phải trả, không chỉ kiểm tra cờ `eligible`.

### 4.3. Ghi lại yếu tố đã thay đổi

Mỗi biến thể nên ghi rõ:

- Giá trị baseline.
- Giá trị mới.
- Những yếu tố được giữ nguyên.
- Kết quả kỳ vọng trước khi chạy.
- Kết quả thực tế sau khi chạy.
- Chênh lệch quan sát được và giả thuyết giải thích.

Việc ghi rõ yếu tố thay đổi giúp người khác kiểm tra tính hợp lệ của kết luận. Nếu đồng thời đổi loại khách, tổng tiền và mã khuyến mãi, không thể kết luận yếu tố nào tạo ra chênh lệch.

## 5. Các yếu tố thường được thay đổi

Không chỉ trường dữ liệu trong request mới là yếu tố thử nghiệm. Trong một quy trình nghiệp vụ, yếu tố có thể thuộc nhiều nhóm:

| Nhóm yếu tố | Ví dụ | Điều cần giữ ổn định |
|---|---|---|
| Giá trị đầu vào | Số tiền, số lượng, mã sản phẩm, ngày tháng | Các trường còn lại và định dạng request |
| Actor / quyền | Thành viên, khách, quản lý, người tạo hồ sơ | Dữ liệu nghiệp vụ và trạng thái đối tượng |
| Trạng thái | Nháp, chờ duyệt, đã duyệt, đã đóng | Lịch sử và tiền điều kiện khác |
| Lịch sử | Số lần thử, lần thanh toán trước, lần từ chối | Trạng thái hiện tại và dữ liệu đầu vào |
| Thời gian | Trước, đúng hoặc sau hạn chót | Đồng hồ, múi giờ và mốc tham chiếu |
| Cấu hình | Bật/tắt tính năng, hạn mức, chính sách | Build và dữ liệu fixture |
| Dịch vụ phụ thuộc | Thành công, timeout, từ chối, callback lặp | Request và trạng thái nghiệp vụ ban đầu |
| Thứ tự / chuỗi sự kiện | Gửi trước duyệt, callback trước/sau hủy | Nội dung sự kiện và định danh đối tượng |
| Môi trường | Locale, trình duyệt, phiên bản API | Các thành phần môi trường khác không liên quan |

Chọn yếu tố dựa trên giả thuyết và rủi ro. Không thay mọi yếu tố chỉ vì chúng có thể thay đổi; ưu tiên yếu tố có liên quan trực tiếp tới quy tắc đang điều tra.

## 6. Kết hợp OFAT với giá trị biên và phân lớp tương đương

OFAT có thể làm cho việc khảo sát các lớp và biên rõ ràng hơn. Với mỗi yếu tố số, giữ các yếu tố khác ở baseline rồi thử giá trị đại diện trong từng lớp hoặc sát hai phía của ngưỡng.

Ví dụ, hạn mức chuyển tiền mỗi ngày là 10.000.000 đồng:

| Test | Số tiền chuyển | Yếu tố thay đổi | Kết quả kỳ vọng |
|---|---:|---|---|
| LIM-01 | 9.999.999 | Baseline dưới ngưỡng | Chấp nhận nếu số dư và quyền hợp lệ |
| LIM-02 | 10.000.000 | Chỉ số tiền, đúng ngưỡng | Chấp nhận nếu quy tắc cho phép bằng ngưỡng |
| LIM-03 | 10.000.001 | Chỉ số tiền, vượt ngưỡng | Từ chối do vượt hạn mức |

Để kiểm tra hạn mức theo ngày, phải cố định lịch sử tổng chuyển trước đó. Nếu đã chuyển 9.000.000 đồng trong ngày, yêu cầu mới 2.000.000 đồng có thể bị từ chối dù riêng số tiền yêu cầu nhỏ hơn hạn mức. Lịch sử là một yếu tố khác; hãy tạo một nhóm thử nghiệm riêng để khảo sát nó, không vô tình thay đổi cùng lúc với số tiền.

Với trường enum hoặc phân lớp, chọn một giá trị đại diện mỗi lần. Ví dụ đổi `customerType` từ `MEMBER` sang `GUEST` trong khi giữ giỏ hàng, khu vực, thời gian và cấu hình không đổi.

## 7. Phản chứng từ bất biến và quan hệ giữa nhiều bước

Một số quy tắc phù hợp với cách tiếp cận phản chứng vì chúng phải luôn đúng qua nhiều thao tác:

- Tổng tiền hoàn không vượt số tiền đã thu.
- Một đơn không thể có hai giao dịch thanh toán thành công cho cùng một lần thanh toán.
- Người tạo không được tự phê duyệt yêu cầu nếu chính sách cấm.
- Một hồ sơ đã đóng không thể tiếp tục nhận cập nhật thông thường.
- Tổng số lượng tồn kho không được âm sau khi xác nhận đơn.
- Một sự kiện được xử lý lặp không được tạo side effect lặp.

Với mỗi bất biến, xác định phạm vi đối tượng, thời điểm kiểm tra và các ngoại lệ. Sau đó tìm chuỗi thao tác có khả năng làm bất biến bị vi phạm: gửi lặp, đồng thời, sự kiện đến muộn, thay đổi actor hoặc thực hiện hành động ở trạng thái không phù hợp.

Ví dụ, để kiểm tra “người tạo không được tự phê duyệt”, giữ nguyên hồ sơ và trạng thái `Chờ duyệt`, sau đó thay duy nhất actor phê duyệt:

| Test | Actor gửi yêu cầu | Actor phê duyệt | Kết quả kỳ vọng |
|---|---|---|---|
| AUTH-01 | Nhân viên A | Quản lý B có quyền | Chấp nhận nếu B quản lý đúng phạm vi |
| AUTH-02 | Nhân viên A | Nhân viên A | Từ chối; hồ sơ vẫn chờ duyệt; không ghi audit như một lần phê duyệt thành công |

Nếu AUTH-02 được chấp nhận, đó là phản chứng cho quy tắc phân tách nhiệm vụ. Bằng chứng cần bao gồm actor thực tế được lưu, trạng thái hồ sơ và lịch sử phê duyệt.

## 8. OFAT có giới hạn khi các yếu tố tương tác

OFAT hữu ích để cô lập ảnh hưởng riêng trong một baseline, nhưng không bảo đảm phát hiện mọi tương tác. Nếu kết quả phụ thuộc đồng thời vào hai yếu tố, thay từng yếu tố riêng từ một baseline không đủ điều kiện có thể không bao giờ kích hoạt nhánh cần kiểm tra.

Ví dụ, ưu đãi chỉ áp dụng khi **khách là thành viên VÀ tổng tiền đạt ngưỡng**. Nếu baseline là khách vãng lai với tổng tiền dưới ngưỡng:

- Chỉ đổi khách thành thành viên: vẫn dưới ngưỡng, không có ưu đãi.
- Chỉ đổi tổng tiền lên ngưỡng: vẫn là khách vãng lai, không có ưu đãi.
- Chỉ khi cả hai điều kiện cùng thay đổi thì ưu đãi mới xuất hiện.

Do đó, sau OFAT cần kiểm tra các tương tác đã biết bằng bảng quyết định, pairwise/t-way hoặc tổ hợp toàn phần cho quy tắc rủi ro cao.

| Kỹ thuật bổ sung | Khi nên dùng |
|---|---|
| Bảng quyết định | Kết quả phụ thuộc đồng thời vào nhiều điều kiện Boolean hoặc enum |
| Pairwise / t-way | Có nhiều tham số và cần bao phủ tương tác với số test hợp lý |
| Full factorial | Số yếu tố và số mức nhỏ, hoặc rủi ro yêu cầu kiểm tra mọi tổ hợp |
| Kiểm thử chuyển trạng thái | Kết quả phụ thuộc chuỗi sự kiện hoặc trạng thái trước đó |
| Property-based testing | Muốn sinh nhiều dữ liệu để kiểm tra một thuộc tính tổng quát |

OFAT nên được xem là kỹ thuật điều tra từng yếu tố, không phải chiến lược bao phủ tương tác hoàn chỉnh.

## 9. Thu nhỏ phản chứng để tìm nguyên nhân

Một phản chứng ban đầu có thể chứa nhiều trường, nhiều bước và nhiều yếu tố không cần thiết. Thu nhỏ (minimization hoặc delta debugging) giúp tìm phiên bản đơn giản nhất vẫn tái hiện được lỗi.

### 9.1. Những gì có thể thu nhỏ

- Loại bỏ trường đầu vào không ảnh hưởng tới lỗi.
- Giảm số lượng phần tử trong mảng hoặc danh sách.
- Giảm giá trị số về gần ngưỡng nhỏ nhất vẫn làm lỗi xuất hiện.
- Rút ngắn chuỗi sự kiện hoặc số bước thao tác.
- Loại bỏ actor, quyền hoặc cấu hình không liên quan.
- Thay dữ liệu phức tạp bằng dữ liệu đơn giản hơn nhưng vẫn hợp lệ.

### 9.2. Quy trình thu nhỏ

1. Lưu nguyên bản phản chứng và bằng chứng trước khi thay đổi.
2. Chia đầu vào hoặc chuỗi thao tác thành các phần có thể loại bỏ.
3. Bỏ một phần, chạy lại và kiểm tra lỗi có còn xuất hiện không.
4. Giữ thay đổi nếu lỗi vẫn tái hiện; hoàn nguyên nếu lỗi biến mất.
5. Lặp lại với phần còn lại cho đến khi không thể đơn giản hóa thêm trong phạm vi đã chọn.
6. Chạy lại trường hợp tối thiểu nhiều lần để xác nhận lỗi ổn định.

Ví dụ, một lỗi hoàn tiền ban đầu xảy ra với 20 giao dịch trong một batch. Sau khi thu nhỏ, chỉ còn một giao dịch đã thu 100.000 đồng, một lần hoàn 70.000 đồng và một yêu cầu hoàn 40.000 đồng. Trường hợp tối thiểu này dễ hiểu, dễ đưa vào regression suite và chỉ ra chính xác bất biến bị vi phạm.

Không được thu nhỏ bằng cách vô tình biến một trường hợp hợp lệ thành dữ liệu không hợp lệ nếu mục tiêu là kiểm tra quy tắc trong miền hợp lệ. Nếu đang điều tra validation hoặc dữ liệu lỗi, ghi rõ loại test và giữ nguyên đặc tính cần kiểm tra.

## 10. Oracle và quan hệ kiểm tra khi khó biết kết quả chính xác

Phản chứng chỉ có giá trị khi biết điều gì được xem là vi phạm. Khi expected result cụ thể khó tính hoặc không có oracle đầy đủ, có thể dùng bất biến và quan hệ biến đổi (metamorphic relation) được suy ra từ yêu cầu.

Ví dụ:

- **Tính đơn điệu:** nếu phí tăng theo trọng lượng và các yếu tố khác giữ nguyên, tăng trọng lượng không được làm phí giảm nếu chính sách quy định biểu phí đơn điệu.
- **Tính bất biến khi hoán vị:** đổi thứ tự các dòng hàng không làm thay đổi tổng tiền nếu thứ tự không có ý nghĩa nghiệp vụ và không có quy tắc ưu tiên.
- **Tính idempotent:** gửi lại cùng một yêu cầu với cùng idempotency key không tạo thêm giao dịch.
- **Quan hệ cộng gộp:** tổng tiền hóa đơn phải bằng tổng thành tiền các dòng cộng các khoản phí, trừ các khoản giảm theo công thức đã xác nhận.
- **Quan hệ giới hạn:** số tiền hoàn lũy kế không vượt số tiền có thể hoàn.

Metamorphic testing không cho phép tự đặt ra quan hệ chỉ vì nó có vẻ hợp lý. Mỗi quan hệ phải được hỗ trợ bởi yêu cầu, hợp đồng hoặc bất biến được phê duyệt. Ví dụ, hoán vị dòng hàng có thể ảnh hưởng giá ưu tiên hoặc chiết khấu theo thứ tự; chỉ áp dụng tính bất biến hoán vị khi quy tắc xác nhận thứ tự không có tác động.

## 11. Kiểm soát nhiễu và bảo đảm tái lập

Khi chỉ thay một yếu tố nhưng các điều kiện khác thay đổi ngầm, kết luận có thể sai. Những nguồn nhiễu thường gặp gồm:

- Dữ liệu dùng chung bị test khác sửa.
- Đồng hồ hệ thống, múi giờ hoặc hạn chót thay đổi giữa các lần chạy.
- Bộ đếm hoặc lịch sử không được reset.
- Cache, feature flag hoặc cấu hình môi trường thay đổi.
- Dịch vụ ngoài trả kết quả không ổn định.
- Sự kiện bất đồng bộ đến trễ hoặc theo thứ tự khác nhau.
- Dữ liệu ngẫu nhiên không lưu seed.

Để kiểm soát:

1. Dùng fixture riêng hoặc định danh đối tượng mới cho mỗi lần thử.
2. Cố định clock và timezone khi kiểm tra thời gian.
3. Reset trạng thái và lịch sử về baseline đã ghi nhận.
4. Stub hoặc sandbox dịch vụ ngoài khi cần kiểm soát kết quả.
5. Lưu seed, request, response, correlation ID và timestamp.
6. Chạy lại trường hợp phản chứng để xác nhận tính ổn định.
7. Ghi rõ yếu tố nào không kiểm soát được và ảnh hưởng của nó.

Nếu test chỉ thất bại không ổn định, đừng vội coi đó là phản chứng chắc chắn. Trước hết, điều tra race condition, dữ liệu dùng chung, thời gian và sự phụ thuộc môi trường. Một lỗi không ổn định vẫn có thể là lỗi thật, nhưng cần bằng chứng và cách tái lập phù hợp.

## 12. Ghi nhận kết quả khám phá thành test case có thể duy trì

Phát hiện trong phiên khám phá cần được chuyển thành test case rõ ràng để người khác có thể chạy lại. Một bản ghi tối thiểu nên có:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất và ổn định |
| Requirement / hypothesis ID | Quy tắc hoặc giả thuyết đang kiểm tra |
| Technique | Counterexample, OFAT, boundary, decision table hoặc kết hợp |
| Baseline | Dữ liệu và trạng thái gốc |
| Changed factor | Yếu tố thay đổi và giá trị trước/sau |
| Preconditions | Actor, quyền, lịch sử, cấu hình và môi trường |
| Steps | Hành động theo thứ tự |
| Expected result | Kết quả xác định từ yêu cầu hoặc bất biến |
| Actual result | Kết quả quan sát được |
| Evidence | Request/response, dữ liệu lưu, event, log và ảnh nếu cần |
| Reproducibility | Seed, clock, fixture, build và cách reset |
| Conclusion | Pass, fail, inconclusive hoặc cần làm rõ yêu cầu |

Nếu phát hiện lỗi, giữ phản chứng tối thiểu trong regression suite. Test hồi quy nên kiểm tra cả lỗi đã sửa và các hành vi lân cận có nguy cơ bị ảnh hưởng.

## 13. Ví dụ điều tra hoàn chỉnh bằng OFAT và phản chứng

Giả sử quy tắc là: “Thành viên được giảm 10% khi tổng tiền hàng từ 500.000 đồng trở lên; khách vãng lai không được giảm.” Nhóm nhận thấy một số đơn của khách vãng lai được giảm.

**Bước 1 — Đặt giả thuyết:** loại khách và tổng tiền quyết định quyền được giảm. Với khách vãng lai, discount phải bằng 0 bất kể tổng tiền.

**Bước 2 — Chọn baseline:** khách vãng lai, tổng tiền 500.000 đồng, một giỏ hàng cố định, không có coupon, cùng tiền tệ và cấu hình.

**Bước 3 — Thay một yếu tố:** đổi riêng tổng tiền xuống 499.999 đồng rồi lên 500.001 đồng; sau đó trở về baseline và đổi riêng loại khách sang thành viên.

**Bước 4 — Quan sát:** nếu khách vãng lai vẫn được giảm, ghi nhận đây là phản chứng cho giả thuyết “khách vãng lai không được giảm”. Nếu chỉ xảy ra khi có coupon, coupon trở thành một yếu tố cần điều tra riêng.

**Bước 5 — Kiểm tra tương tác:** dùng bảng quyết định để kiểm tra cả bốn tổ hợp loại khách và điều kiện đạt ngưỡng. Không dựa riêng vào OFAT để kết luận đã bao phủ điều kiện AND.

**Bước 6 — Thu nhỏ và lưu test:** giữ giỏ hàng tối thiểu, bỏ coupon nếu không cần, xác định actor và dữ liệu chính xác, rồi chuyển trường hợp lỗi thành regression test.

Ma trận test sau điều tra có thể là:

| Test ID | Loại khách | Tổng tiền | Coupon | Kết quả kỳ vọng |
|---|---|---:|---|---|
| EXP-01 | GUEST | 499.999 | Không | Không giảm |
| EXP-02 | GUEST | 500.000 | Không | Không giảm |
| EXP-03 | GUEST | 500.001 | Không | Không giảm |
| EXP-04 | MEMBER | 499.999 | Không | Không giảm |
| EXP-05 | MEMBER | 500.000 | Không | Giảm 10% |
| EXP-06 | MEMBER | 500.001 | Không | Giảm 10% |
| EXP-07 | GUEST | 500.000 | Có mã hợp lệ | Theo quy tắc coupon riêng; không tự áp dụng ưu đãi thành viên |

EXP-05 được đưa vào để điều tra tương tác coupon nếu chính sách có quy tắc kết hợp. Nếu coupon không thuộc phạm vi giả thuyết ban đầu, giữ nó thành test riêng thay vì trộn vào kết luận OFAT.

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Giả thuyết quá rộng hoặc mơ hồ | Không xác định được điều kiện bác bỏ | Viết rõ phạm vi, tiền điều kiện và kết quả kỳ vọng |
| Thay nhiều yếu tố cùng lúc nhưng gọi là OFAT | Không biết yếu tố nào làm kết quả thay đổi | Dùng baseline và chỉ đổi một yếu tố mỗi lần |
| Dùng OFAT để kết luận đã bao phủ tương tác | Bỏ sót quy tắc phụ thuộc đồng thời nhiều yếu tố | Bổ sung decision table hoặc combinatorial tests |
| Xem mọi trường hợp lạ là phản chứng | Có thể nhầm dữ liệu ngoài phạm vi hoặc môi trường lỗi | Kiểm tra tiền điều kiện và miền áp dụng của quy tắc |
| Không xác minh expected result trước khi chạy | Diễn giải kết quả theo cảm tính sau khi thấy output | Xác định oracle từ yêu cầu hoặc bất biến được phê duyệt |
| Giữ phản chứng quá phức tạp | Khó tái lập và khó tìm nguyên nhân | Thu nhỏ đầu vào và chuỗi thao tác |
| Thay đổi baseline ngầm giữa các lần chạy | Kết luận bị nhiễu | Cố định fixture, trạng thái, clock và cấu hình |
| Chỉ ghi lại lỗi mà không chuyển thành test | Lỗi có thể tái xuất hiện | Tạo regression test với ID và bằng chứng |
| Tự suy ra quan hệ metamorphic | Test có thể khẳng định sai hành vi hợp lệ | Truy vết từng quan hệ tới yêu cầu hoặc chính sách |

## 15. Quy trình và checklist áp dụng

1. **Chọn quy tắc cần điều tra:** ưu tiên quy tắc mới, phức tạp, có lịch sử lỗi hoặc tác động cao.
2. **Viết giả thuyết:** nêu điều kiện, phạm vi và hành vi dự kiến.
3. **Chọn baseline hợp lệ:** ghi actor, dữ liệu, trạng thái, lịch sử và cấu hình.
4. **Chọn yếu tố cần thay đổi:** xác định giá trị trước/sau và giữ các yếu tố khác ổn định.
5. **Thực hiện OFAT:** thay một yếu tố mỗi lần và ghi lại kết quả.
6. **Tìm phản chứng:** thử các biên, nhánh lỗi, chuỗi sự kiện và bất biến có rủi ro.
7. **Kiểm tra tương tác:** dùng bảng quyết định, pairwise/t-way hoặc full factorial khi cần.
8. **Thu nhỏ trường hợp lỗi:** giữ nguyên lỗi nhưng loại bỏ dữ liệu và bước không cần thiết.
9. **Xác minh bằng chứng:** kiểm tra response, trạng thái, dữ liệu lưu và side effect.
10. **Chuyển thành test hồi quy:** ghi test ID, requirement, baseline, yếu tố thay đổi, expected result và cách tái lập.

Trước khi kết thúc, hãy tự kiểm tra:

- Giả thuyết có thể được xác nhận hoặc bác bỏ bằng quan sát cụ thể không?
- Baseline có hợp lệ và có thể tái lập không?
- Mỗi lần OFAT chỉ thay đổi một yếu tố đã ghi nhận không?
- Các yếu tố khác có thực sự được giữ ổn định không?
- Có kiểm tra các tương tác mà OFAT không thể phát hiện không?
- Phản chứng có thuộc phạm vi áp dụng của quy tắc không?
- Expected result có nguồn từ yêu cầu hoặc bất biến được xác nhận không?
- Trường hợp lỗi đã được thu nhỏ và chạy lại chưa?
- Bằng chứng có đủ để truy vết và tái lập không?
- Phát hiện đã được chuyển thành regression test khi phù hợp chưa?

## 16. Kết luận

Phản chứng giúp kiểm tra một giả thuyết bằng cách tìm trường hợp cụ thể làm giả thuyết thất bại. OFAT giúp điều tra ảnh hưởng của từng yếu tố bằng cách giữ baseline ổn định và thay đổi một biến mỗi lần. Khi dùng đúng cách, hai kỹ thuật giúp khoanh vùng điều kiện gây ra hành vi, làm rõ quy tắc chưa được đặc tả và tìm lỗi trong các luồng nghiệp vụ.

OFAT không phát hiện đầy đủ mọi tương tác, còn phản chứng chỉ có giá trị khi trường hợp nằm trong phạm vi quy tắc và có oracle đáng tin cậy. Hãy kết hợp chúng với giá trị biên, bảng quyết định, kiểm thử trạng thái và kỹ thuật tổ hợp; thu nhỏ phát hiện thành test có thể tái lập; rồi liên kết test với yêu cầu, bằng chứng và kết quả thực thi. Nhờ đó, hoạt động khám phá tạo ra những test case có thể duy trì và có giá trị hồi quy.

# Phân tích giá đã gồm thuế và giá chưa gồm thuế theo thị trường

> **Trọng tâm:** Đặc tả cơ sở giá, ngữ cảnh thuế và thành phần tiền của từng dòng khi cửa hàng bán ở nhiều thị trường. **Nguyên tắc cốt lõi:** Giá đã gồm thuế không được cộng thuế lần hai; thay đổi trước cam kết cần một tổng được xác nhận đúng, còn hoàn từng phần phải bám phân bổ của giao dịch gốc và quy trình điều chỉnh đã duyệt.

## Mục tiêu học tập

- Phân biệt cơ sở khai báo giá, kết quả thuế của giao dịch và cách trình bày cho người xem.
- Tính và đối chiếu tiền trước thuế, thuế và tiền sau thuế theo hai cơ sở giá, kể cả sau phân bổ ưu đãi.
- Thiết kế đầu vào thị trường, mức chắc chắn của báo giá và hành vi khi địa chỉ hoặc tư cách người mua thay đổi.
- Kiểm chứng cấp làm tròn, phân bổ phần dư và giá trị được hoàn của từng lượng trả mà không vượt tổng gốc.
- Đặc tả tiêu chí nghiệm thu cho tranh chiếc cuối, yêu cầu gửi lại, kết quả tiền chưa rõ và thay đổi quy tắc sau mua.

Một chiếc áo hiện giá 330.000đ có thể mang ba ý nghĩa khác nhau: đây là toàn bộ tiền hàng khách phải trả; đây là giá chưa gồm thuế còn phải cộng thêm; hoặc đây chỉ là giá tham khảo cho một thị trường chưa được xác định. Nếu hệ thống chỉ lưu con số và ký hiệu tiền tệ, cả giao diện, giỏ hàng lẫn bước hoàn tiền đều có thể hiểu sai cùng một giá.

Bài học tập trung vào việc đặc tả **ý nghĩa của giá, ngữ cảnh thuế và quyền lợi tiền ở từng dòng mua**. Không thiết kế một bộ máy tuân thủ thuế thay cho kế toán. BA cần chuyển chính sách đã được người có trách nhiệm phê duyệt thành dữ liệu, quy tắc và kết quả có thể kiểm chứng.

**Phạm vi dữ kiện:** Tất cả thị trường A, B, C, mức thuế, ngày hiệu lực và chính sách ưu đãi trong bài đều là giả định học tập, không đại diện quy định đang áp dụng tại một quốc gia. Các phép tính dùng mô hình thuế tỷ lệ đơn giản, không có thuế chồng thuế. Trong dự án thật, cơ sở tính thuế, đối tượng được miễn, thời điểm áp dụng, chứng từ và cách làm tròn phải được xác nhận cho từng thị trường trước khi cấu hình.

## 1. Ba lớp phải tách: cơ sở giá, nghĩa vụ thuế và cách hiển thị

### 1.1. Cơ sở của con số được khai báo

**Giá đã gồm thuế** là con số đã chứa phần thuế thuộc phạm vi được nêu. Nếu một mặt hàng được khai báo 330.000đ gồm một loại thuế tỷ lệ 10%, thì không cộng thêm 33.000đ vào con số đó. Theo mô hình đơn giản của bài, giá trước thuế là 300.000đ và thuế là 30.000đ.

**Giá chưa gồm thuế** là con số chưa chứa khoản thuế phải tính thêm cho giao dịch. Với giá trước thuế 300.000đ và tỷ lệ 10%, thuế là 30.000đ, tiền hàng sau thuế là 330.000đ.

Hai cách khai báo có thể dẫn đến cùng kết quả, nhưng chỉ khi cùng loại hàng, tỷ lệ, phạm vi ưu đãi và chính sách làm tròn. Chúng không phải hai nhãn có thể hoán đổi mà giữ nguyên mọi con số.

### 1.2. Nghĩa vụ của giao dịch cụ thể

Một giá tham chiếu được khai báo gồm thuế không chứng minh mọi người mua đều chịu đúng phần thuế đã nhúng. Cần xét đề xuất bán, loại hàng, nơi nhận, người mua, kênh và thời điểm có liên quan. Tỷ lệ tham chiếu dùng để tạo bảng giá có thể khác tỷ lệ áp dụng cho giao dịch hiện tại.

Ngược lại, người mua cung cấp thông tin doanh nghiệp không tự động làm thuế bằng không. Tư cách, phạm vi áp dụng và bằng chứng hợp lệ phải được xác định theo chính sách thị trường đã được phê duyệt. Trạng thái **đang xác minh** khác với **đã được xác nhận áp dụng cách tính khác**.

### 1.3. Cách trình bày cho từng người xem

Giao diện có thể được yêu cầu hiển thị giá sau thuế, trước thuế kèm phần thuế, hoặc một mức ước tính khi chưa có địa chỉ. Đây là lớp trình bày, không phải quyền thay đổi số tiền phải thu.

| Lớp quyết định | Câu hỏi phải trả lời | Ví dụ sai cần chặn |
|---|---|---|
| Cơ sở giá | 300.000đ đang là trước thuế hay sau thuế? | Đọc giá đã gồm thuế thành giá chưa thuế rồi cộng tiếp |
| Thuế giao dịch | Dòng này chịu cách tính nào trong ngữ cảnh hiện tại? | Dùng tỷ lệ tham chiếu cho mọi địa chỉ |
| Hiển thị | Người xem cần thấy số nào, nhãn gì, mức chắc chắn nào? | Ẩn thuế ở giỏ nhưng vẫn gọi số trước thuế là tổng thanh toán |
| Thu tiền | Khách đã đồng ý tổng nào, nguồn nào đã thu? | Thu cao hơn tổng đã xác nhận vì thay nhãn ở bước cuối |
| Hủy/trả/hoàn | Phần nào của giao dịch gốc đang bị đảo? | Dùng thuế suất hiện tại để hoàn dòng mua từ trước |

**Kết luận cần ghi vào đặc tả:** “Giá niêm yết”, “giá tính thuế”, “tiền thuế” và “tiền hàng phải trả” là các khái niệm liên quan, không đồng nghĩa. Tên field hoặc nhãn giao diện phải thể hiện được sự khác nhau này.

## 2. Xác định thị trường từ dữ kiện có thẩm quyền

### 2.1. Thị trường không chỉ là ngôn ngữ hay tiền tệ

Một người dùng đọc tiếng Việt, thanh toán bằng đồng tiền X và nhận hàng tại khu vực Y chưa chắc thuộc cùng cấu hình thuế với người dùng đang ngồi tại Y. Ngôn ngữ, vị trí truy cập và tiền tệ có thể giúp chọn trải nghiệm ban đầu, nhưng không tự thay thế nguồn xác định giao dịch.

Với hàng vật lý trong phạm vi bài này, nơi nhận là một đầu vào quan trọng của nhiều cấu hình. Tuy nhiên BA không được khẳng định duy nhất địa chỉ giao luôn quyết định thuế ở mọi trường hợp. Cần ghi rõ quy tắc cho loại giao dịch mà dự án hỗ trợ, bao gồm trường hợp địa chỉ nhận, nơi thực hiện, nơi người bán hoạt động hoặc tư cách người mua có ảnh hưởng.

| Dữ kiện | Cấp áp dụng thường cần lưu | Cách xử lý khi chưa đủ |
|---|---|---|
| Thị trường bán và phiên bản bảng giá | Giỏ, đề xuất bán hoặc nhóm dòng | Dùng giá tham khảo có nhãn, chưa coi là báo giá chắc chắn |
| Người bán chịu trách nhiệm giao dịch | Chào bán và dòng đơn | Không lấy cấu hình thuế của nhà bán khác cho cùng SKU |
| Địa chỉ/miền tính thuế cần thiết | Nhóm giao hoặc dòng | Hỏi đủ phần địa chỉ cần thiết; không đoán bằng ngôn ngữ |
| Phân loại thuế của hàng | SKU/dòng, có phiên bản hiệu lực | Báo chưa tính được, không mặc định 0% khi dữ liệu lỗi |
| Tư cách người mua | Tài khoản hoặc giao dịch đã xác minh | Phân biệt chưa cung cấp, đang kiểm tra, hợp lệ và bị từ chối |
| Mốc áp dụng quy tắc | Sự kiện nghiệp vụ đã xác định | Không chọn tùy tiện thời điểm mở trang |
| Đồng tiền và đơn vị nhỏ nhất | Báo giá và giao dịch | Không làm tròn theo số chữ số giống nhau cho mọi tiền tệ |

Bảng này mô tả nhu cầu phân tích, không buộc mọi hệ thống phải dùng cùng tên field hoặc cùng cấp lưu trữ.

### 2.2. Một giỏ có thể có nhiều phạm vi tính

Giỏ có hai nhà bán hoặc hai nơi nhận không nhất thiết có một tỷ lệ thuế duy nhất. Dòng A có thể thuộc người bán S1 và nhóm giao G1, dòng B thuộc S2/G2. Phí giao có thể có cách xử lý riêng. Việc cộng tất cả tiền hàng rồi nhân một tỷ lệ chung chỉ hợp lệ nếu đã chứng minh các khoản thuộc cùng cơ sở và cùng quy tắc.

Khi đổi một địa chỉ, chỉ các khoản chịu ảnh hưởng mới cần đánh giá lại theo quan hệ phụ thuộc. Tuy nhiên tổng giỏ và ngưỡng ưu đãi liên quan vẫn phải được tính lại. Không được chỉ sửa nhãn “đã gồm thuế” mà giữ nguyên một báo giá đã mất ngữ cảnh.

### 2.3. Thiếu dữ kiện không có nghĩa là miễn thuế

Nên mô hình hóa kết quả như sau:

- **Đã tính được:** Có đầy đủ đầu vào bắt buộc và kết quả thuộc phiên bản quy tắc xác định.
- **Ước tính:** Đủ cho khám phá, chưa đủ để cam kết tổng thanh toán.
- **Cần bổ sung:** Thiếu địa chỉ, phân loại hoặc bằng chứng người mua.
- **Tạm không xác định:** Nguồn tính thuế không trả kết quả đáng tin cậy hoặc có xung đột.
- **Không áp dụng/0%/miễn theo cấu hình đã xác nhận:** Có căn cứ cụ thể; không gộp chung với lỗi hoặc thiếu đầu vào.

Chính sách có cho đặt đơn khi kết quả chưa chắc chắn hay không phải được chốt riêng. Nếu luồng yêu cầu xác nhận tổng chính xác trước thu tiền, không được đi tiếp bằng cách chèn thuế bằng không để qua kiểm tra.

## 3. Công thức đúng và những điều kiện đi kèm

### 3.1. Mô hình một loại thuế tỷ lệ

Trong phần này, đặt:

- `N`: tiền hàng trước thuế, sau các khoản giảm làm giảm cơ sở tính thuế.
- `T`: tiền thuế của phần hàng đang xét.
- `G`: tiền hàng sau thuế của cùng phần hàng.
- `r`: tỷ lệ dưới dạng số thập phân; 10% tương ứng 0,10.

Với mô hình đơn giản, trước làm tròn:

```text
Giá chưa gồm thuế: T = N × r; G = N + T
Giá đã gồm thuế:   N = G ÷ (1 + r); T = G − N
Quan hệ đối chiếu: N + T = G
```

Đối với giá đã gồm thuế, tính `T = G × r` là sai. Với G = 330.000đ và r = 0,10, cách sai cho 33.000đ; cách tách đúng cho 30.000đ. Dùng `G − T` khi T đã sai sẽ kéo theo sai doanh thu trước thuế và sai khoản hoàn.

Không áp dụng nguyên xi công thức trên cho nhiều loại thuế chồng nhau, khoản thu cố định hoặc trường hợp cơ sở tính khác tiền hàng. Những phạm vi ấy phải có mô hình đã phê duyệt riêng. Một công thức đúng cho ví dụ đơn giản không phải bộ quy tắc toàn cầu.

### 3.2. Cùng số hiển thị không có nghĩa cùng giá trị trước thuế

Giả sử một doanh nghiệp chủ động giữ giá sau thuế ở mức 330.000đ tại hai thị trường, dùng cùng đồng tiền chỉ để so sánh trong ví dụ:

| Chính sách giữ giá | Tỷ lệ giả định | Trước thuế | Thuế | Sau thuế |
|---|---:|---:|---:|---:|
| Giữ G = 330.000đ tại A | 10% | 300.000đ | 30.000đ | 330.000đ |
| Giữ G = 330.000đ tại C | 20% | 275.000đ | 55.000đ | 330.000đ |
| Giữ N = 300.000đ tại C | 20% | 300.000đ | 60.000đ | 360.000đ |

Hai hàng đầu bảo toàn số khách trả nhưng không bảo toàn giá trước thuế. Hàng cuối bảo toàn giá trước thuế nhưng làm số khách trả khác đi. BA cần hỏi **doanh nghiệp muốn giữ đại lượng nào** thay vì để phần mềm tự suy từ việc đổi tỷ lệ.

Đây là quyết định bảng giá có phê duyệt, không phải chỉ định rằng doanh nghiệp được tự thay đổi cách xử lý thuế. Trong mọi trường hợp kết quả vẫn phải phù hợp cấu hình thị trường và điều đã công bố cho khách.

### 3.3. Trường hợp người mua được xác nhận áp dụng thuế khác

Giả sử giá tham chiếu là 330.000đ gồm thuế 10%. Theo chính sách mẫu **bảo toàn giá trước thuế**, khách thuộc diện đã được xác nhận không chịu khoản thuế đó sẽ được tính N = 300.000đ, T = 0, G = 300.000đ.

Nếu doanh nghiệp lựa chọn một bảng giá khác cho nhóm đó, con số phải đến từ bảng giá có phạm vi rõ ràng. Không gọi khoản 30.000đ vẫn giữ trong giá là “thuế” khi giao dịch không phát sinh khoản thuế ấy. Không mặc định toàn bộ khách doanh nghiệp được giảm 30.000đ, và không dùng một cờ do trình duyệt tự gửi để xác lập quyền.

Cần kiểm thử cả trường hợp bằng chứng hết hiệu lực, kiểm tra chưa xong và thay người mua trước xác nhận. Thông tin nhạy cảm phục vụ xác minh chỉ được thu và lưu trong phạm vi cần thiết của quy trình đã duyệt.

## 4. Hợp đồng dữ liệu cho bảng giá và báo giá

Mục tiêu không phải lưu thật nhiều field mà là giải thích được: con số này từ đâu, chứa gì, áp cho ai, và tại sao tổng tiền lại như vậy.

| Nhóm | Thông tin cần biểu đạt | Vì sao cần |
|---|---|---|
| Định danh giá | Bảng giá, phiên bản, sản phẩm/biến thể/chào bán | Không trộn giá của các nhà bán hoặc biến thể |
| Cơ sở khai báo | Trước thuế hay gồm thuế, loại thuế tham chiếu nếu có | Tránh cộng thuế hai lần hoặc tách sai |
| Phạm vi | Thị trường, kênh, nhóm khách, lượng, thời gian | Không lấy giá ngoài quyền áp dụng |
| Tiền tệ | Mã tiền, độ chính xác tiền tệ, quy tắc quy đổi nếu có | Không so sánh hoặc cộng hai đồng tiền khác nhau |
| Thuế giao dịch | Mã phân loại, quy tắc/tỷ lệ áp dụng, căn cứ xác định | Giải thích kết quả và đối soát |
| Khoản giảm | Loại giảm, cơ sở trước/sau thuế, phạm vi dòng, cách phân bổ | Tính đúng ngưỡng, thuế và hoàn từng phần |
| Báo giá | Mã/phiên bản báo giá, dấu vết đầu vào, hạn hiệu lực | Phát hiện khách xác nhận một tổng cũ |
| Kết quả dòng | Lượng, tiền trước thuế, giảm, cơ sở chịu thuế, thuế, sau thuế | Không chỉ có tổng cuối để rồi không thể hoàn |
| Cam kết đơn | Giá và phân bổ đã chấp nhận, phiên bản quy tắc, tham chiếu tiền | Bảo toàn quyền lợi của giao dịch gốc |

Không dùng một trường `taxIncluded=true` làm toàn bộ hợp đồng. Nó không trả lời “gồm thuế nào”, “tham chiếu thị trường nào”, “có bao gồm phí nhập khẩu không” hay “giá này đã được tính cho địa chỉ mới chưa”.

Một báo giá cũng cần xác định **phần nào chưa nằm trong tổng**: phí giao đang chọn, thuế của phí giao, khoản thu khi nhập khẩu hoặc chi phí ngoài phạm vi cửa hàng thu. Khoản chưa xác định phải được biểu đạt rõ, không tự cộng bằng không và gọi tổng là cuối cùng.

Với chuyển đổi tiền tệ, phải chốt thứ tự quy đổi và tính/làm tròn, nguồn tỷ giá, phiên bản cùng đồng tiền thu thật. Không lấy tiền hoàn bằng ngoại tệ rồi tự nhân tỷ giá hiện tại để khẳng định khách chắc chắn nhận đúng số đã quy đổi lúc mua. Phạm vi bài chỉ tính các ca có một đồng tiền giao dịch, không có chênh lệch tỷ giá.

## 5. Ưu đãi, phí giao và nguồn thanh toán tác động khác nhau

### 5.1. Chốt ngưỡng bằng đại lượng nào

Câu “giảm 10% cho giỏ từ 800.000đ” thiếu ít nhất các điều kiện: tính trước hay sau thuế; trước hay sau các ưu đãi khác; chỉ hàng đủ điều kiện hay toàn giỏ; có phí giao hay không; và đồng tiền áp dụng.

Trong chính sách mẫu A ở mục 8, ngưỡng dùng **tiền hàng sau thuế trước giảm**, không gồm phí giao, chỉ cộng các dòng đủ điều kiện. Bởi vậy giỏ 880.000đ đạt ngưỡng 800.000đ. Không thể dùng cùng nhãn rồi ở kênh khác lại kiểm trên tiền trước thuế mà không công bố phạm vi khác.

Ưu đãi cần được đánh giá theo ngữ cảnh có thẩm quyền. Nếu thay địa chỉ làm tổng sau thuế thay đổi, ngưỡng tính trên tổng sau thuế có thể đổi kết quả; cần tính lại và yêu cầu xác nhận tổng mới trước cam kết. Sau khi đơn đã được chấp nhận, việc hủy/trả tuân chính sách của giao dịch gốc, không lấy giỏ hiện tại để hồi tố tùy tiện.

### 5.2. Phân bổ khoản giảm trước khi tính tiền của từng dòng

Một khoản giảm cho toàn giỏ phải đi xuống các dòng theo quy tắc xác định nếu muốn tính đúng thuế và hoàn một phần. Đặc tả phải làm rõ khoản giảm được khai báo trên cơ sở trước thuế hay sau thuế.

Ví dụ độc lập: P có N = 100.000đ chịu 10%; Q có N = 100.000đ chịu 5%. Cả hai đủ điều kiện nhận khoản giảm **20.000đ trước thuế**, chia đều vì cùng trọng số trước thuế. Kết quả:

| Dòng | Trước giảm, chưa thuế | Giảm chưa thuế | Cơ sở sau giảm | Thuế | Sau thuế |
|---|---:|---:|---:|---:|---:|
| P | 100.000đ | 10.000đ | 90.000đ | 9.000đ | 99.000đ |
| Q | 100.000đ | 10.000đ | 90.000đ | 4.500đ | 94.500đ |
| Tổng | 200.000đ | 20.000đ | 180.000đ | 13.500đ | 193.500đ |

Trước giảm, tổng sau thuế là 215.000đ. Khoản khách tiết kiệm là 21.500đ, không phải 20.000đ, vì cơ sở thuế cũng giảm theo chính sách giả định. Nếu doanh nghiệp muốn cam kết giảm đúng 20.000đ **sau thuế**, cần một hợp đồng phân bổ khác; không thay nhãn mà dùng lại kết quả này.

Khi có nhiều tỷ lệ, không lấy tổng tiền giảm chia một tỷ lệ thuế trung bình không rõ nguồn gốc. Kết quả phải đối chiếu được theo từng phạm vi và đúng quy tắc làm tròn.

### 5.3. Không đồng nhất khoản giảm và cách trả tiền

Trong một mô hình mẫu, voucher khuyến mãi làm giảm cơ sở tính thuế; thẻ quà tặng hoặc số dư thanh toán chỉ là nguồn trả tiền, không làm giảm giá trị hàng. Đây là phân loại cần được xác nhận theo sản phẩm và thị trường, không phải quy tắc pháp lý áp cho mọi voucher.

Ví dụ: nghĩa vụ tiền hàng sau thuế là 792.000đ, khách dùng 200.000đ từ một nguồn thanh toán nội bộ và trả 592.000đ qua cổng. Nếu nguồn nội bộ trong ca này chỉ là phương thức trả tiền, tiền trước thuế và thuế của hàng vẫn cộng thành 792.000đ. Không tính lại thuế trên 592.000đ chỉ vì đó là số chuyển qua cổng.

Tương tự, phí giao không mặc nhiên chịu cùng tỷ lệ với hàng. Phải có quy tắc riêng cho khoản phí, ưu đãi phí giao và hoàn phí khi trả hàng. Trong ca xuyên suốt dưới đây, phí giao bằng không để cô lập bài toán giá hàng; không suy rộng kết quả thành miễn phí giao của hệ thống thật.

## 6. Làm tròn là một quy tắc nghiệp vụ, không phải bước trang trí

### 6.1. Phải chốt cấp và thời điểm làm tròn

Các lựa chọn thường cần làm rõ gồm: làm tròn theo đơn vị, theo dòng, theo nhóm thuế hay toàn chứng từ; làm tròn khoản giảm trước hay sau phân bổ; số chữ số dùng cho tính trung gian; cách xử lý điểm giữa; quy tắc phân bổ phần dư. Dự án phải dùng cấu hình được chấp thuận, không chọn tùy tiện để đạt tổng đẹp.

Ví dụ giả định dùng đồng tiền có đơn vị nhỏ nhất 0,01 và làm tròn nửa lên. Một mặt hàng có N = 0,05 mỗi chiếc, lượng ba, thuế 10%:

| Cách tính trong ví dụ | Tiền trước thuế | Thuế làm tròn | Tiền sau thuế |
|---|---:|---:|---:|
| Tính từng chiếc | 0,05 × 3 = 0,15 | 0,005 → 0,01 mỗi chiếc; tổng 0,03 | 0,18 |
| Tính cả dòng | 0,15 | 0,015 → 0,02 cho dòng | 0,17 |

Hai số chênh nhau vì cấp làm tròn, không phải vì một bên quên tính thuế. Không được tùy ý dùng 0,18 trên giao diện và 0,17 trong lệnh thu. Kết quả phải nhất quán với chính sách đã chọn và có cách giải thích cho chứng từ.

### 6.2. Phần dư phải truy được tới lượng trả

Nếu chính sách mẫu chọn tính theo dòng, dòng ba chiếc có N = 0,15; T = 0,02; G = 0,17. Để phục vụ trả từng chiếc, có thể lưu phân bổ tiền theo thứ tự ổn định: thuế 0,01; 0,01; 0,00, tương ứng tiền sau thuế 0,06; 0,06; 0,05. Đây là một **phương án mẫu phải được phê duyệt**, không phải quy tắc bắt buộc cho mọi hệ thống.

Nếu quy tắc hoàn dùng phân bổ trên, ba lần hoàn hợp lệ lần lượt 0,06; 0,06; 0,05 mới cộng đúng 0,17. Hoàn 0,06 cho cả ba lần sẽ vượt thu 0,01. Sự kiện hoàn gửi lại không được tiêu thụ thêm một phần phân bổ.

Cũng có hệ thống quản lý phần còn lại theo dòng và tính phần cuối bằng phần dư. Dù chọn cách nào, các bất biến vẫn cần giữ: không hoàn quá lượng; không hoàn quá tiền có thể hoàn của thành phần; tổng phân bổ bằng tổng gốc; xử lý lặp không làm tăng tiền.

### 6.3. Không che sai lệch bằng sửa tay tổng đơn

Nếu tổng hiển thị không khớp tổng dòng do các cấp làm tròn khác nhau, không âm thầm thêm hoặc bớt một đồng vào “thuế” của một dòng ngẫu nhiên. Phải có quy tắc phần dư và dấu vết. Một khoản điều chỉnh thực sự, nếu được hỗ trợ, cần loại nghiệp vụ riêng thay vì mạo danh tiền thuế.

Kiểm thử tối thiểu gồm: số tiền rất nhỏ; lượng nhiều; nhiều tỷ lệ; khoản giảm không chia hết; hoàn nhiều đợt; hoàn phần cuối; và cùng bộ dữ liệu đi qua giao diện, đơn, chứng từ cùng đối soát.

## 7. Giữ ngữ nghĩa giá từ trang tìm kiếm tới điểm chấp nhận

### 7.1. Trang danh sách và chi tiết

Nhãn “từ 300.000đ” phải nói rõ cơ sở giá và phản ánh một biến thể/chào bán thật trong tập được phép xem. Không lấy giá trước thuế thấp nhất của biến thể A và tồn của biến thể B để tạo một lời hứa mua được giá rẻ.

Khi chưa biết địa chỉ, có thể có giá tham khảo theo thị trường mặc định nếu chính sách cho phép. Nhãn phải phân biệt đó là ước tính hay đã đầy đủ. Tại bước thu thập đủ dữ kiện, báo lại tổng và thành phần thay đổi. Không dùng chữ “đã gồm thuế” để ngụ ý gồm cả mọi khoản khi nhận hàng nếu cửa hàng chưa xác định các khoản ấy.

### 7.2. Giỏ hàng và báo giá

Một dòng giỏ cần gắn với đúng biến thể, chào bán, lượng và ngữ cảnh dùng tính giá. Thay lượng có thể đổi bậc giá; thay nhóm khách có thể đổi bảng giá; thay địa chỉ có thể đổi thuế; bỏ dòng có thể làm mất ưu đãi. Các quan hệ này phải được đánh giá như một lần tính tổng nhất quán.

Báo giá nên trả cả tổng trước thuế, thuế, tổng sau thuế và trạng thái chắc chắn theo phạm vi cần thiết. Phản hồi đến muộn của địa chỉ cũ không được ghi đè báo giá mới. Yêu cầu xác nhận cần chỉ đúng phiên bản báo giá; nếu có thay đổi quan trọng trước chấp nhận, hệ thống trả lại tổng mới và chờ khách đồng ý, không tự thu chênh lệch.

```mermaid
flowchart TD
    A["Khách chọn dòng hàng và ngữ cảnh mua"] --> B["Xác định thị trường, người bán và cơ sở giá"]
    B --> C{"Đủ dữ kiện tính thuế?"}
    C -- "Chưa đủ hoặc nguồn lỗi" --> D["Yêu cầu bổ sung hoặc báo chưa thể chốt tổng"]
    C -- "Đủ" --> E["Chọn giá, ưu đãi và quy tắc thuế hợp lệ"]
    E --> F["Phân bổ, làm tròn và lập phiên bản báo giá"]
    F --> G["Khách xác nhận tổng cùng phiên bản"]
    G --> H{"Đầu vào còn hợp lệ tại điểm chấp nhận?"}
    H -- "Không" --> I["Trả tổng hoặc điều kiện mới để xác nhận lại"]
    I --> F
    H -- "Có" --> J["Chấp nhận một lần và cam kết lượng được phép"]
    J --> K["Lưu dòng tiền gốc, thuế và bằng chứng quyết định"]
    K --> L["Theo dõi tiền, giao hàng và quyền hoàn riêng"]
```

Sơ đồ không quy định mọi thị trường lấy mốc thuế ở bước chấp nhận. “Còn hợp lệ” bao gồm việc đáp ứng mốc và quy tắc pháp lý đã cấu hình. Nếu sự kiện tính thuế bắt buộc nằm ở bước sau, phải có thiết kế xử lý tương ứng đã được chấp thuận, không giả vờ khóa một tỷ lệ trái quy tắc.

### 7.3. Cam kết tồn và tiền phải nhất quán

Một báo giá đúng không có nghĩa đã giữ được hàng. Khi hai người cùng mua đơn vị cuối, điểm chấp nhận có thẩm quyền phải bảo đảm tổng lượng được cam kết không vượt lượng hợp lệ. Chỉ yêu cầu thắng mới được tiếp tục như một đơn được nhận theo chính sách giao dịch; yêu cầu thua nhận thông tin mới, không bị thu như thể đã có hàng.

Nếu hệ thống cho thanh toán xảy ra trước khi chấp nhận cuối, cần nhánh xử lý tiền khi không nhận được hàng. Không dùng việc hoàn sẽ diễn ra sau làm lý do bỏ qua kiểm soát cam kết. Đặc tả phải phân biệt giữ quyền, đơn được nhận, tiền đang chờ, tiền đã thu và tiền phải xử lý lại.

Gửi lại cùng mã yêu cầu và cùng nội dung phải trả cùng giao dịch, không tạo thêm báo giá đã chấp nhận, đơn, giữ tồn hoặc lần thu. Cùng mã nhưng đổi địa chỉ, lượng hay phiên bản tổng là xung đột nội dung, không được coi đó là lần đặt mới hợp lệ một cách âm thầm.

## 8. Sản phẩm mẫu: cùng sản phẩm, hai thị trường, một lần hoàn

### 8.1. Dữ kiện và chính sách mẫu

Cửa hàng bán biến thể P và Q. Thị trường A dùng đồng VND và giá khai báo đã gồm một loại thuế tỷ lệ 10%. P giá 330.000đ/chiếc, Q giá 220.000đ/chiếc. Giỏ gồm hai P và một Q. Mọi dòng cùng người bán, cùng nơi nhận và cùng tỷ lệ; phí giao bằng không; không có phí nhập khẩu, thuế khác hay nguồn thanh toán phụ.

Chương trình A giảm 10% trên tiền hàng sau thuế trước giảm nếu tổng hàng đủ điều kiện ít nhất 800.000đ. P và Q đều đủ điều kiện. Khoản giảm được phân bổ theo giá trị gốc từng dòng và làm giảm cơ sở tính thuế theo mô hình đã phê duyệt của ca này. Khi trả một phần, ưu đãi của phần giữ lại được bảo lưu. P có đủ hai chiếc tại lúc đơn được chấp nhận.

Thị trường B là **ca độc lập**, không phải cùng đơn đổi tiền. B dùng tiền tệ giả định BCU, đơn vị nhỏ nhất 0,01; giá khai báo chưa gồm thuế: P là 30,00 BCU/chiếc, Q là 20,00 BCU/chiếc; tỷ lệ giả định 20%. B có chương trình riêng giảm 10% tiền hàng trước thuế khi tiền hàng trước thuế trước giảm ít nhất 80,00 BCU. Không suy tỷ giá hoặc so sánh sức mua giữa hai ca.

### 8.2. Tính giỏ A theo cơ sở đã gồm thuế

Trước giảm: hai P là 660.000đ, Q là 220.000đ, tổng 880.000đ. Giỏ đạt ngưỡng 800.000đ. Mức giảm là 88.000đ, phân bổ 66.000đ cho dòng P và 22.000đ cho dòng Q.

| Dòng | Lượng | Tiền gốc sau thuế | Giảm sau thuế | Sau giảm, trước thuế | Thuế | Phải trả sau thuế |
|---|---:|---:|---:|---:|---:|---:|
| P | 2 | 660.000đ | 66.000đ | 540.000đ | 54.000đ | 594.000đ |
| Q | 1 | 220.000đ | 22.000đ | 180.000đ | 18.000đ | 198.000đ |
| Tổng | 3 | 880.000đ | 88.000đ | 720.000đ | 72.000đ | 792.000đ |

Ở dòng P, sau giảm có G = 594.000đ; N = 594.000 / 1,10 = 540.000đ và T = 54.000đ. Vì hai P trong ca này cùng giá và chia hết, mỗi chiếc được phân bổ N = 270.000đ, T = 27.000đ, G = 297.000đ.

Màn hình có thể trình bày tổng tiền hàng sau giảm 792.000đ và ghi trong đó có thuế 72.000đ. Không cộng thêm 72.000đ lần nữa. Nếu trình bày theo cột trước thuế, phải giữ phép đối chiếu 720.000đ + 72.000đ = 792.000đ và nhãn không gây nhầm với số phải trả.

### 8.3. Tính giỏ B theo cơ sở chưa gồm thuế

Giỏ độc lập B có tiền trước thuế trước giảm là 2 × 30,00 + 20,00 = 80,00 BCU, đạt ngưỡng 80,00 BCU. Giảm trước thuế là 8,00 BCU, phân bổ 6,00 cho dòng P và 2,00 cho Q.

| Dòng | Trước thuế trước giảm | Giảm trước thuế | Cơ sở tính thuế | Thuế 20% | Phải trả |
|---|---:|---:|---:|---:|---:|
| P, lượng 2 | 60,00 | 6,00 | 54,00 | 10,80 | 64,80 |
| Q, lượng 1 | 20,00 | 2,00 | 18,00 | 3,60 | 21,60 |
| Tổng, BCU | 80,00 | 8,00 | 72,00 | 14,40 | 86,40 |

Nhãn “giảm 10%” không làm cho tổng danh nghĩa giữa hai thị trường trở nên trực tiếp so sánh được. B có đồng tiền, bảng giá, tỷ lệ và ngưỡng riêng. Nếu một chương trình được phép chuyển thị trường, cần quy tắc cụ thể về quyền sử dụng và cơ sở tiền, không dùng mã giảm của A như bằng chứng tự động đạt điều kiện ở B.

### 8.4. Chấp nhận đơn A và bảo toàn quyền lợi

Khách A xác nhận báo giá QA7 tổng 792.000đ. Tại điểm chấp nhận, nguồn có thẩm quyền xác nhận đúng ngữ cảnh, giá, ưu đãi, quy tắc và đủ lượng. Yêu cầu R1 trở thành đơn O1, giữ hoặc phân bổ hai P và một Q theo vòng đời tồn đã chọn. Khoản thu được xác nhận thành công đúng 792.000đ.

Cùng R1 và cùng nội dung gửi lại phải trả O1, không tạo đơn thứ hai. Thông báo thành công thanh toán gửi lại vẫn chỉ ghi một khoản thu. Những lần lặp này không làm tăng tiền thuế, lượng giữ hay số lần sử dụng ưu đãi.

Sau đó, toàn bộ hàng đã giao. Khách được chấp thuận trả một P theo chính sách của O1; Q và một P còn lại được giữ. Hệ thống dùng phân bổ gốc, không dùng giá niêm yết hay tỷ lệ mới:

| Phần | Trước thuế | Thuế | Sau thuế |
|---|---:|---:|---:|
| Một P được trả | 270.000đ | 27.000đ | 297.000đ |
| Một P giữ lại | 270.000đ | 27.000đ | 297.000đ |
| Q giữ lại | 180.000đ | 18.000đ | 198.000đ |
| Tổng giao dịch gốc | 720.000đ | 72.000đ | 792.000đ |

Nghĩa vụ hoàn cho một P là 297.000đ. Trước khi có kết quả xử lý tiền, chỉ ghi “phải hoàn” hoặc “đang hoàn” theo trạng thái thực. Khi khoản hoàn RF1 được xác nhận thành công, tiền thu ròng là 495.000đ; thành phần của phần giữ lại là N = 450.000đ, T = 45.000đ. Tổng đã hoàn 297.000đ cộng tiền của phần giữ lại 495.000đ bằng 792.000đ.

Không hoàn thêm 27.000đ thuế ngoài 297.000đ vì 297.000đ đã gồm thuế của chiếc trả. Không loại mã giảm rồi tính một P giữ lại bằng 330.000đ hoặc thu hồi ưu đãi của Q, vì chính sách ca này bảo lưu phân bổ lịch sử. Khi chứng từ thuế cần điều chỉnh, số liệu và tham chiếu phải chuyển tới quy trình đã phê duyệt, không thay thế bằng việc sửa bảng giá hiện tại.

### 8.5. Các nhánh độc lập không được cộng dồn

- **Đổi địa chỉ trước chấp nhận:** QA7 mất hiệu lực nếu đầu vào quyết định thuế thay đổi. Tính báo giá mới và chờ khách xác nhận; chưa lập O1 theo QA7.
- **Hết P tại điểm chấp nhận:** Yêu cầu không có quyền mua hai P như báo giá. Nếu khách chọn mua phần còn lại, tính lại ưu đãi/tổng và xác nhận mới; không tự tạo O1 theo tổng cũ.
- **Hủy một P sau thu tiền nhưng trước giao:** Nếu chính sách hủy cho phép và đã được chấp thuận, nghĩa vụ tiền của một P vẫn bám phân bổ 297.000đ. Đây là một ca thay thế nhánh trả sau giao, không cộng thêm vào khoản RF1 của nhánh trên.
- **Tỷ lệ tham chiếu bảng giá thay đổi sau mua:** Không sửa ngược tiền O1. Nếu quy tắc thuế bắt buộc yêu cầu xử lý tại sự kiện sau, chuyển theo quy trình riêng đã xác nhận; không tự thu thêm từ khách và không tự bịa một khoản hoàn theo giá mới.

### 8.6. Gói quy tắc và bằng chứng bàn giao đầu-cuối

Sản phẩm mẫu bàn giao gồm bảng tiền ở 8.2–8.4 cùng hợp đồng chuyển trạng thái sau. Các mã là định danh minh họa của ca A; ca B vẫn độc lập. Giả định luồng mẫu chỉ thu sau khi chấp nhận đơn, không có thanh toán một phần, và quyền giá còn hợp lệ tại điểm chấp nhận nếu dữ kiện không đổi.

| Quy tắc | Given — tiền điều kiện | When — sự kiện | Then — kết quả và bằng chứng |
|---|---|---|---|
| GT-01 — Báo giá | Giỏ hai P, một Q đủ ngữ cảnh A; hàng và chương trình hợp lệ | Lập QA7 | Tổng 792.000đ gồm N 720.000đ và T 72.000đ; lưu đầu vào, phạm vi và phiên bản; không thu thêm thuế |
| GT-02 — Đổi ngữ cảnh | QA7 dùng địa chỉ A; khách đã chuyển sang địa chỉ khác | Phản hồi cho A đến muộn hoặc khách xác nhận QA7 | Không ghi đè giỏ mới, không chấp nhận theo dữ kiện cũ; bổ sung đầu vào nếu thiếu, rồi lập báo giá mới để xác nhận |
| GT-03 — Chấp nhận | Khách xác nhận QA7, dữ kiện còn hợp lệ, đủ hai P và một Q | R1 được quyết định chấp nhận | Một O1 và một tác động giữ/phân bổ đúng lượng; lưu tiền từng dòng và căn cứ thuế; sau xác nhận thu thành công, ghi một khoản 792.000đ |
| GT-04 — Gửi lại | R1 đã tạo O1; bảng giá có thể đã đổi về sau | Cùng mã R1/cùng nội dung được gửi lại | Trả đúng giao dịch O1 và trạng thái thực, không tính giá mới cho giao dịch cũ, không thêm đơn/giữ/thu; cùng mã khác nội dung bị nhận diện xung đột |
| GT-05 — Trả một phần | O1 đã thu đủ và giao đủ; chấp thuận trả một P | Lập RF1 cho dòng P, lượng một | Một nghĩa vụ 297.000đ gồm N 270.000đ và T 27.000đ; một P và Q giữ lại tổng 495.000đ; chưa gọi là đã hoàn trước bằng chứng thành công |
| GT-06 — Kết quả hoàn | RF1 đang xử lý và chưa có kết quả thành công | Nhận xác nhận thành công rồi nhận lại cùng sự kiện | Lũy kế hoàn đúng 297.000đ một lần; thu ròng 495.000đ; không tiêu thụ thêm lượng trả hoặc tự ghi điều chỉnh thuế lần hai |

Bộ bằng chứng tối thiểu nối được QA7 → R1 → O1 → dòng P → RF1 → tham chiếu kết quả tiền. Nó gồm đầu vào có thẩm quyền, bản tính N/T/G, phiên bản quy tắc và dấu vết lượng; ảnh chụp màn hình chỉ là một phần, không thay thế các liên kết đó. Chứng từ hoặc bút toán thuế có tham chiếu nghiệp vụ riêng theo quy trình đã duyệt, không coi RF1 thành công là mọi nghĩa vụ chứng từ đều đã xong.

**Vì sao chọn thiết kế này?**

1. **Lưu cơ sở cùng phạm vi giá:** Cùng 330.000đ có thể mang nghĩa khác nhau; lưu chỉ con số hoặc chỉ cờ gồm thuế không đủ tái hiện QA7. Dữ liệu phải chỉ ra đúng P/Q, chào bán, thị trường và các khoản nằm trong tổng.
2. **Phân bổ trước khi nhận đơn:** Lưu N/T/G và khoản giảm đến từng dòng/lượng giúp tính một P là 297.000đ mà không phải chia tổng giỏ theo cách đoán lại sau mua. Với số không chia hết, áp quy tắc phần dư ở mục 6.
3. **Kiểm lại trước cam kết, bảo toàn sau cam kết:** Đổi địa chỉ trước O1 làm QA7 cần xét lại; đổi bảng giá sau O1 không tự viết lại tiền gốc. Việc bảo toàn bằng chứng vẫn đi cùng quy trình thuế bắt buộc nếu có sự kiện ở bước sau.
4. **Tách ba bằng chứng độc lập:** Đủ hàng, đã thu tiền và hoàn thành điều chỉnh thuế không chứng minh thay cho nhau. Nhờ tách trạng thái, một lần gửi lại không tạo thêm quyền giữ, khoản thu hay khoản hoàn.

**Nhánh ngoại lệ — nguồn thuế chưa xác định tại lúc nhận đơn:** Giả sử QA7 từng đủ dữ kiện nhưng một thay đổi đầu vào khiến kết quả cần tính lại; nguồn tính thuế hiện không trả kết quả đáng tin cậy. Theo chính sách chỉ nhận đơn khi tổng chính xác của ca này, yêu cầu dừng ở trạng thái chưa thể xác nhận, không dùng T = 0, không thu 792.000đ như thể tổng vẫn chắc chắn. Khách có thể giữ nội dung giỏ; hệ thống thông báo phần cần kiểm tra, lập báo giá mới sau khi có bằng chứng và chờ xác nhận lại. Nếu có giữ tồn tạm từ một bước riêng, việc hết hạn/giải phóng phải theo vòng đời của giữ đó, không treo vô hạn hoặc giải phóng lượng của đơn khác. Đây là nhánh thay thế, không cộng vào O1 đã thành công ở trên.

## 9. Vòng đời thuế không được đồng nhất với vòng đời thanh toán

Một dòng có thể đã được chấp nhận nhưng tiền chưa thu; tiền đã thu nhưng hàng chưa giao; một phần đã giao nhưng phần khác hủy; hoàn được chấp thuận nhưng kết quả cổng thanh toán chưa rõ. Các trạng thái này không phải một cờ “xong”.

### 9.1. Chọn rõ sự kiện hiệu lực

BA phải thu thập từ bộ phận có trách nhiệm: mốc nào quyết định quy tắc/tỷ lệ, khi nào phát hành hoặc điều chỉnh chứng từ, và nếu đơn đi qua ngày thay đổi chính sách thì xử lý thế nào. Có thể cần mốc khác cho ghi nhận giao dịch, xác định thuế và xuất chứng từ. Không được suy toàn bộ từ ngày tạo giỏ.

Đặc tả cần ghi hành vi với báo giá trước ngày đổi nhưng xác nhận sau; đơn chờ tiền; thanh toán đến muộn; giao nhiều đợt; và chứng từ điều chỉnh. Thông tin đã chấp nhận được giữ làm bằng chứng giao dịch, nhưng việc lưu bằng chứng không đồng nghĩa được bỏ qua nghĩa vụ thuế tại mốc bắt buộc.

### 9.2. Thu tiền và thuế cần đối chiếu, không ghi đè nhau

Khi cổng xác nhận số tiền khác báo giá đã chấp nhận, cần nhánh đối soát. Không thay tiền thuế để ép tổng khớp một khoản thu bất thường. Nếu nguồn tiền thu thiếu, thừa hoặc lặp, ghi đúng sự kiện thực tế và xử lý theo chính sách tiền riêng; không vì thế tự nhận thêm hàng hoặc tự thay nội dung đơn.

Một yêu cầu hoàn có thể chưa rõ kết quả. Không tạo yêu cầu hoàn thứ hai chỉ vì quá thời gian chờ phản hồi mà chưa tra tham chiếu cũ. Khóa chống lặp của đặt hàng không thay thế định danh của nghĩa vụ và lần xử lý hoàn.

### 9.3. Phân biệt hoàn hàng, hoàn tiền và điều chỉnh thuế

Hàng quay về kho không tự xác nhận đã hoàn tiền, cũng không tự đưa hàng trở lại tồn được bán. Khoản hoàn tiền có thể bao gồm hoặc không bao gồm phí giao theo chính sách đã chấp nhận; khoản điều chỉnh thuế/chứng từ phải bám nghiệp vụ liên quan. Mỗi vòng đời có trạng thái và bằng chứng riêng.

Với đơn nhiều nhà bán hoặc nhiều bên thu tiền, cần chốt ai xử lý từng khoản và ai cung cấp chứng từ. Không lấy tên website làm bằng chứng rằng toàn bộ nghĩa vụ thuộc một bên. Giới hạn phạm vi bài này ở việc đặc tả rõ trách nhiệm, không tự suy nghĩa vụ pháp lý của mô hình sàn.

## 10. Bộ ca nghiệm thu cho ý nghĩa giá theo thị trường

Các ca dưới đây chỉ sử dụng chính sách giả định trong bài. Mỗi ca độc lập trừ khi ghi rõ tiếp nối. Bằng chứng cần quan sát là nội dung báo giá/đơn, tiền thu thực, lượng cam kết và dấu vết quyết định; không chỉ ảnh chụp nhãn giá.

| Mã | Dữ kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| TAX-01 | A, một P giá gồm thuế 330.000đ, không giảm | N = 300.000đ, T = 30.000đ, G = 330.000đ; không cộng thuế lần hai |
| TAX-02 | B, một P giá chưa thuế 30,00 BCU, không giảm | N = 30,00; T = 6,00; G = 36,00 BCU; nhãn phân biệt giá trước thuế |
| TAX-03 | Chỉ đổi ngôn ngữ giao diện, không đổi ngữ cảnh quyết định | Không tự thay thị trường, tỷ lệ hoặc tiền giao dịch |
| TAX-04 | Địa chỉ hoặc phân loại thuế bắt buộc còn thiếu | Kết quả cần bổ sung/chưa xác định; không giả thuế 0 để chốt tổng |
| TAX-05 | Hai dòng thuộc các phạm vi thuế khác nhau | Từng dòng dùng đúng quy tắc; tổng thuế bằng tổng thành phần hợp lệ |
| TAX-06 | Giỏ A hai P và một Q theo mục 8 | Giảm 88.000đ; N = 720.000đ, T = 72.000đ, G = 792.000đ |
| TAX-07 | Giỏ B độc lập theo mục 8 | Giảm trước thuế 8,00; N = 72,00; T = 14,40; G = 86,40 BCU |
| TAX-08 | Đổi địa chỉ trước chấp nhận, phản hồi địa chỉ cũ đến muộn | Báo giá mới có phiên bản đúng; phản hồi cũ không ghi đè; tổng đổi cần xác nhận |
| TAX-09 | Cùng đầu vào nhưng tính dòng 0,15 theo cấp làm tròn mục 6 | T = 0,02; G = 0,17; giao diện, thu tiền và đơn thống nhất |
| TAX-10 | Người mua tự gửi cờ “được miễn” chưa có bằng chứng | Không tự áp cách tính được miễn; thể hiện trạng thái kiểm tra đúng |
| TAX-11 | Giá tham chiếu A 330.000đ, người mua đã được xác nhận và chính sách bảo toàn N | Theo giả định mục 3.3: N = 300.000đ, T = 0, G = 300.000đ; không giữ 30.000đ dưới nhãn thuế |
| TAX-12 | Hai khách cùng đặt đơn vị P cuối với báo giá còn hạn | Tổng lượng chấp nhận không vượt một; bên thua không có đơn/thu tiền như giao dịch đã nhận |
| TAX-13 | R1 thành công rồi cùng mã/cùng nội dung gửi lại | Một O1, một tác động giữ và một khoản thu; trả đúng kết quả đã có |
| TAX-14 | Dùng lại R1 nhưng đổi lượng, địa chỉ hoặc phiên bản tổng | Phát hiện xung đột; không nhận âm thầm như cùng giao dịch |
| TAX-15 | O1 đã thu 792.000đ; chấp thuận trả một P, RF1 thành công | Hoàn một lần 297.000đ gồm thuế 27.000đ; phần giữ lại 495.000đ |
| TAX-16 | Kết quả thành công RF1 gửi lại | Không tăng số tiền/lượng trả/điều chỉnh; cùng tham chiếu nghĩa vụ |
| TAX-17 | Ba lần trả một chiếc của dòng 0,17 theo phân bổ mẫu | Tổng hoàn không vượt 0,17; phần cuối bám phần dư, không thành 0,18 |
| TAX-18 | Sau O1, bảng giá tham chiếu đổi tỷ lệ | Không sửa lịch sử đơn hoặc tự thu thêm; xử lý mốc thuế sau nếu có theo quy trình đã duyệt |

Bộ ca cần được mở rộng bằng cấu hình thật trước phát hành. Đặc biệt kiểm thử phí giao có thuế khác hàng, nhiều người bán, nhiều điểm giao, ưu đãi có phạm vi loại trừ và sự kiện thuế qua ngày hiệu lực. Không dùng một bộ ca số học để thay cho việc phê duyệt quy tắc thị trường.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Hướng sửa |
|---|---|---|
| Coi giá đã gồm thuế là giá trước thuế | Cộng thuế hai lần, thu sai tổng khách đã thấy | Lưu cơ sở giá rõ và kiểm thử TAX-01 |
| Tách thuế bằng G × r | Thuế và tiền trước thuế đều sai | Dùng công thức phù hợp mô hình, rồi đối chiếu N + T = G |
| Suy thị trường từ ngôn ngữ hoặc tiền tệ | Áp sai ngữ cảnh, nhãn đúng nhưng tiền sai | Chốt nguồn xác định giao dịch và mức chắc chắn của giá |
| Giá tham chiếu gồm thuế nghĩa là mọi địa chỉ cùng tỷ lệ | Sai khi thay nơi nhận hoặc tư cách hợp lệ | Tách bảng giá tham chiếu và kết quả thuế của giao dịch |
| Thiếu phân loại thì gán 0% | Lỗi dữ liệu biến thành quyền lợi không có căn cứ | Có trạng thái chưa xác định và chặn cam kết theo chính sách |
| Mã giảm cố định không nêu trước/sau thuế | Ngưỡng, cơ sở thuế và số tiền khách tiết kiệm không khớp | Ghi phạm vi tiền, thứ tự tính và quy tắc phân bổ |
| Cổng thu bao nhiêu thì tính thuế trên bấy nhiêu | Nhầm nguồn thanh toán với giá hàng, nhất là có số dư | Tách nghĩa vụ tiền hàng và các khoản trả cho nghĩa vụ |
| Lấy tỷ lệ của một dòng cho toàn giỏ và phí giao | Sai thuế khi có nhiều nhóm hoặc khoản phí riêng | Tính theo phạm vi đã xác định rồi tổng hợp |
| Giao diện làm tròn từng chiếc, đơn làm tròn cả dòng | Tổng thay đổi giữa các bước, khó hoàn phần cuối | Dùng cùng hợp đồng làm tròn và phân bổ phần dư |
| Dùng thuế suất/giá hiện tại để hoàn đơn cũ | Hoàn sai thực trả, sai ưu đãi, có thể vượt thu | Bám dòng gốc, lượng, thành phần tiền và quy trình điều chỉnh đã duyệt |
| Hoàn G rồi cộng thêm T | Trả lại thuế hai lần | G đã bao gồm T; trình bày thành phần thay vì cộng lặp |
| Khóa giá ở giỏ nghĩa là không bao giờ xét lại | Chốt tổng cũ cho địa chỉ/quy tắc khác | Phân biệt giá tham khảo, báo giá có hạn và cam kết hợp lệ |
| Gửi yêu cầu hoàn là đã hoàn | Báo kết quả chưa tồn tại, dễ tạo lần hoàn mới | Theo dõi nghĩa vụ, yêu cầu và xác nhận tiền riêng |

## Bài thực hành

### Bài 1. Đọc cùng một con số theo hai cơ sở giá

Hai cấu hình độc lập dùng cùng đồng tiền giả định và tỷ lệ thuế 10%. Không ưu đãi, không phí, không làm tròn phát sinh. Cấu hình I khai báo giá 220.000đ **đã gồm thuế**; cấu hình E khai báo giá 220.000đ **chưa gồm thuế**. Khách mua hai chiếc trong mỗi ca.

1. Tính N, T, G cho từng ca.
2. Giải thích vì sao hai màn hình cùng ghi “220.000đ” chưa đủ để kết luận giá bằng nhau.
3. Viết kết quả mong đợi khi một phản hồi cũ cố ghi cơ sở E vào giỏ đã chọn I.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. I: G = 440.000đ; N = 400.000đ; T = 40.000đ. E: N = 440.000đ; T = 44.000đ; G = 484.000đ. Các số thuộc cùng lượng hai chiếc nhưng khác ý nghĩa giá khai báo.
2. Phải biết cơ sở giá và ngữ cảnh, không chỉ biết ký hiệu tiền. Nếu giao diện I gọi 220.000đ là giá phải trả mỗi chiếc, không được cộng thêm 22.000đ thuế; E cần nhãn chưa thuế và tổng sau thuế đúng trước xác nhận.
3. Phản hồi không khớp ngữ cảnh/phiên bản phải bị loại khỏi giỏ hiện hành. Nếu thật sự chuyển cấu hình, lập báo giá mới và yêu cầu xác nhận tổng thay đổi. Không chỉ sửa cờ rồi dùng số cũ.

</details>

### Bài 2. Phân bổ ưu đãi và hoàn đúng thành phần

Một ca độc lập khai báo giá trước thuế. Dòng M có tiền trước thuế trước giảm 200.000đ, chịu 10%; dòng N có tiền trước thuế trước giảm 100.000đ, chịu 5%. M gồm hai chiếc bằng giá. Chương trình giảm 30.000đ **trước thuế**, phân bổ theo giá trị trước thuế gốc; khoản giảm làm giảm cơ sở thuế. Không phí, không nguồn tiền phụ. Đơn đã được chấp nhận, thu đủ và giao đủ. Chính sách bảo lưu ưu đãi của phần giữ lại. Khách được chấp thuận trả một chiếc M.

1. Tính khoản giảm, cơ sở thuế, thuế và tiền sau thuế của từng dòng.
2. Tính nghĩa vụ hoàn cho một M và phần tiền của hàng giữ lại.
3. Tỷ lệ của M ở bảng giá mới đổi sau mua, và thông báo hoàn thành công bị gửi lại. Hai sự kiện này được tác động gì lên khoản hoàn?

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. Trọng số M:N = 2:1, giảm phân bổ M = 20.000đ, N = 10.000đ. M có cơ sở 180.000đ, thuế 18.000đ, sau thuế 198.000đ; N có cơ sở 90.000đ, thuế 4.500đ, sau thuế 94.500đ. Tổng N = 270.000đ, T = 22.500đ, G = 292.500đ.
2. Một M có thực trả trước thuế 90.000đ, thuế 9.000đ, sau thuế 99.000đ. Nghĩa vụ hoàn là 99.000đ, không phải 108.000đ. Hàng giữ lại có một M 99.000đ và N 94.500đ, tổng 193.500đ. Đối chiếu 99.000đ + 193.500đ = 292.500đ.
3. Không dùng tỷ lệ bảng giá mới để tính lại giao dịch gốc trong ca đã cho. Kết quả hoàn thành công gửi lại chỉ cập nhật/đối chiếu cùng tham chiếu, không tạo thêm nghĩa vụ, không tăng tiền hoàn hoặc lượng đã trả. Các bước điều chỉnh chứng từ nếu cần dùng quy trình thị trường đã phê duyệt.

</details>

### Bài 3. Đặc tả thay địa chỉ, chiếc cuối và số tiền chưa rõ

Trong ca này, cửa hàng yêu cầu đủ kết quả thuế trước khi chấp nhận đơn và chỉ thu sau khi chấp nhận. Khách K có báo giá Q1 theo địa chỉ A. Khách đổi sang B, Q2 được tính xong; sau đó phản hồi Q1 mới đến. Khách xác nhận Q2 đúng lúc một người khác tranh chiếc cuối. K gửi lại cùng yêu cầu R2 sau khi không nhận được phản hồi lần đầu. Ở một nhánh độc lập sau giao dịch thành công, khách được chấp thuận hoàn một dòng nhưng kết quả cổng chưa rõ.

1. Nêu kết quả mong đợi cho phản hồi Q1 và xác nhận Q2 nếu cấu hình B còn thiếu một dữ kiện thuế bắt buộc.
2. Nêu bất biến lượng và tiền khi hai khách tranh chiếc cuối. Phân biệt yêu cầu thua với giao dịch thắng được gửi lại.
3. Viết quy tắc cho R2 cùng nội dung và R2 đổi lượng/địa chỉ.
4. Ở nhánh hoàn độc lập, chỉ rõ được nói gì với khách và cần ngăn điều gì khi cổng chưa rõ kết quả.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. Q1 không được ghi đè ngữ cảnh B. Nếu Q2 thực chất còn thiếu dữ kiện bắt buộc, không được gắn kết quả thuế chắc chắn hoặc chấp nhận/thu theo chính sách đã nêu. Yêu cầu khách bổ sung đúng dữ kiện rồi lập phiên bản đủ điều kiện; không dùng 0% thay cho thiếu dữ kiện.
2. Tổng lượng chấp nhận không vượt một. Bên thua không có cam kết chiếc cuối và không bị thu trong luồng chỉ thu sau chấp nhận. Bên thắng được gửi lại không bị coi là tranh hàng lần nữa và không bị thu lần hai. Báo giá còn hạn không tự tạo quyền giữ hàng.
3. Cùng R2/cùng nội dung trả lại kết quả của lần quyết định đầu: đúng đơn nếu thắng, đúng kết quả từ chối nếu đã bị từ chối theo chính sách lưu kết quả. Thay lượng, địa chỉ hoặc báo giá với mã cũ phải bị nhận diện xung đột; nếu khách muốn giao dịch mới cần yêu cầu mới và kiểm tra đầy đủ.
4. Ghi đúng nghĩa vụ hoàn và trạng thái đang kiểm tra/đang xử lý cùng số tiền, tham chiếu đã có. Chưa nói đã hoàn thành công. Tra cứu/đối soát kết quả cũ trước khi tạo lần xử lý khác; không hoàn trùng, không lấy bảng giá hiện tại để sửa quyền lợi của dòng gốc.

</details>

### Bài 4. Thiết kế giá nhiều phạm vi, nguồn trả tiền và hoàn lịch sử

Một ca độc lập dùng VND, các số chia hết nên không phát sinh phần dư. Chính sách giả định đã được phê duyệt như sau:

- Dòng A thuộc nhà bán S1, lượng hai, giá khai báo **110.000đ/chiếc đã gồm thuế 10%**. Một ưu đãi giảm **20.000đ trước thuế** chỉ áp cho dòng A, chia đều cho hai chiếc và làm giảm cơ sở thuế.
- Dòng B thuộc S2, lượng một, giá khai báo **100.000đ chưa gồm thuế 20%**; B không hưởng ưu đãi trên.
- Phí giao riêng của ca là **10.000đ chưa gồm thuế 10%**, không hưởng ưu đãi; khi trả một A thì phí đã thực hiện không được hoàn theo chính sách mẫu. Không có khoản phí khác.
- Cửa hàng chỉ chấp nhận khi đủ ngữ cảnh thuế và đủ lượng. Khách dùng số dư thanh toán 100.000đ, phần còn lại qua cổng; số dư chỉ là nguồn trả tiền, không giảm giá hàng hay cơ sở thuế.
- Đơn được chấp nhận, thu đủ và giao đủ. Sau đó khách được chấp thuận trả một A; ưu đãi của phần giữ được bảo lưu. Bảng giá hiện hành đã đổi tỷ lệ của A thành 20%; không có sự kiện riêng yêu cầu tính lại giao dịch gốc trong ca này.

1. Lập bảng N/T/G sau giảm của A, B, phí giao và tổng; tính số cần trả qua cổng. Giải thích vì sao không dùng một tỷ lệ chung cho cả giỏ.
2. Tính N/T/G của một A được trả và tổng phần giữ lại. Chỉ rõ khoản nào không được cộng thêm vào nghĩa vụ hoàn và vì sao không tính lại bằng tỷ lệ 20% mới.
3. Ở **nhánh độc lập trước nhận đơn**, khách đổi địa chỉ, hệ thống còn thiếu dữ kiện bắt buộc của S2 nhưng đã tính được S1. Viết kết quả báo giá và hành vi thu tiền theo chính sách đã cho; không dùng tổng của nhánh đã thành công làm đáp án.
4. Viết hai tiêu chí Given–When–Then cho kết quả hoàn gửi lại và cho thay đổi người mua sau báo giá nhưng trước nhận đơn. Mỗi tiêu chí nêu bằng chứng cần giữ.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. A có tiền gốc N = 200.000đ, G = 220.000đ; sau giảm trước thuế 20.000đ còn N = 180.000đ, T = 18.000đ, G = 198.000đ. B có N = 100.000đ, T = 20.000đ, G = 120.000đ. Phí giao có N = 10.000đ, T = 1.000đ, G = 11.000đ. Tổng N = 290.000đ, T = 39.000đ, G = 329.000đ. Số dư trả 100.000đ nên cổng thu 229.000đ; cơ sở thuế không giảm xuống 229.000đ. Tỷ lệ chung sẽ sai vì A/phí giao và B thuộc các quy tắc khác nhau.
2. Một A được phân bổ N = 90.000đ, T = 9.000đ, G = 99.000đ. Nghĩa vụ hoàn tiền hàng là 99.000đ, không cộng thêm 9.000đ vì đã nằm trong G. Phần giữ gồm một A 99.000đ, B 120.000đ và phí giao 11.000đ, tổng 230.000đ; 99.000đ + 230.000đ = 329.000đ. Không hoàn phí giao trong chính sách đã nêu, không thu hồi ưu đãi phần giữ và không lấy tỷ lệ mới tính lại tiền gốc. Cách chia khoản hoàn về các nguồn tiền cần theo chính sách nguồn trả riêng; đề chưa cho nên không tự khẳng định chia theo tỷ lệ hoặc hoàn hết về cổng.
3. Kết quả từng phần của S1 có thể được trình bày với phạm vi rõ, nhưng tổng toàn giỏ ở trạng thái cần bổ sung/chưa xác định. Không gán thuế S2 bằng không, không gọi tổng cũ là cuối cùng, không chấp nhận hoặc thu theo luồng yêu cầu đủ kết quả trước nhận đơn. Sau khi bổ sung đúng dữ kiện, tính tổng nhất quán và lấy xác nhận mới. Nếu cho chọn chỉ mua A, đó là một phương án mới cần tính lại cả ưu đãi/phí và xác nhận, không tự bỏ B thay khách.
4. **Ca hoàn:** Given nghĩa vụ trả một A đã có tham chiếu và khoản hoàn 99.000đ đã thành công, When cùng kết quả thành công được gửi lại, Then tiền hoàn lũy kế vẫn 99.000đ, lượng trả vẫn một, không tạo yêu cầu hoặc điều chỉnh mới; giữ liên kết dòng/lượng, nghĩa vụ, tham chiếu cổng và dấu vết xử lý lặp. **Ca người mua:** Given báo giá gắn người mua và tư cách đã xác minh, When đổi sang người mua khác trước nhận đơn, Then đánh giá lại quyền áp giá/thuế theo nguồn có thẩm quyền, lập phiên bản mới và yêu cầu xác nhận nếu kết quả đổi; giữ dấu vết ngữ cảnh/phiên bản nhưng chỉ thu thông tin xác minh cần thiết. Cờ do giao diện gửi không thay bằng chứng quyền áp dụng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao G = 330.000đ gồm thuế 10% không có phần thuế bằng 33.000đ?
2. Một giá được khai báo gồm thuế có đủ để xác định tổng cuối cho mọi địa chỉ không? Cần tách những quyết định nào?
3. Vì sao “thiếu phân loại thuế” không được dùng chung trạng thái với “đã xác nhận 0%”?
4. Khi nào cùng chính sách tỷ lệ và cùng tiền trước thuế vẫn cho hai tổng khác nhau vì làm tròn?
5. Tại sao báo giá còn hạn không chứng minh khách đã giữ được chiếc cuối, và nhận lại yêu cầu thành công phải xử lý thế nào?
6. Khi hoàn tiền đã thành công, có thể coi hàng đã về kho và mọi chứng từ thuế đã điều chỉnh xong chưa?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. G đã chứa thuế. Với mô hình một thuế tỷ lệ, N = G/(1+r) = 300.000đ và T = G−N = 30.000đ; nhân G với 10% sẽ dùng sai cơ sở. Luôn đối chiếu N+T=G.
2. Chưa đủ. Cần tách cơ sở của bảng giá, quy tắc thuế cho giao dịch hiện tại và cách hiển thị; nơi nhận, loại hàng, người bán, tư cách người mua hoặc mốc áp dụng có thể làm thay kết quả. Phần chưa xác định phải có nhãn đúng, không tự xem là đã nằm trong tổng.
3. Trạng thái thiếu đầu vào chưa có bằng chứng để tính, còn 0% là một kết quả có căn cứ của cấu hình hợp lệ. Gộp chúng sẽ biến lỗi dữ liệu thành quyền chốt đơn sai tiền và làm mất dấu việc cần xử lý.
4. Khi cấp hoặc thời điểm làm tròn khác nhau. Ba chiếc N = 0,05 với 10% trong ví dụ: làm tròn thuế từng chiếc cho tổng 0,18, còn tính cả dòng rồi làm tròn cho 0,17. Đặc tả phải chọn một hợp đồng xuyên suốt và kiểm được phần dư khi trả từng chiếc.
5. Hạn báo giá chỉ nói về quyền dùng kết quả giá theo điều kiện, không tạo lượng tồn. Điểm chấp nhận phải bảo vệ tổng lượng; cùng mã/cùng nội dung đã thành công trả đúng giao dịch cũ, không tranh tồn lại và không giữ hoặc thu thêm.
6. Không. Kết quả hoàn chỉ chứng minh sự kiện tiền tương ứng. Nhận hàng trả, đánh giá hàng có bán lại được và điều chỉnh chứng từ/thuế có vòng đời và bằng chứng riêng; phải theo dõi đúng quy trình, không suy từ một cờ chung.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa cơ sở từng giá và loại khoản đã chứa; kiểm được ca gồm thuế không bị cộng lần hai.
- [ ] Kiểm thử N+T=G theo đúng mô hình và không dùng công thức đơn giản cho thuế chồng hoặc khoản cố định chưa đặc tả.
- [ ] Gắn nguồn xác định thị trường, người bán, nơi nhận, loại hàng và tư cách người mua vào đúng phạm vi quyết định.
- [ ] Phân biệt đầy đủ ước tính, thiếu dữ kiện, nguồn lỗi và kết quả 0%/miễn có bằng chứng; chặn cam kết đúng chính sách.
- [ ] Chốt cơ sở ngưỡng ưu đãi, tiền giảm trước/sau thuế, dòng đủ điều kiện và thứ tự phân bổ; tổng giảm đối chiếu từng dòng.
- [ ] Kiểm thử giỏ nhiều tỷ lệ, người bán và phí giao; không lấy một tỷ lệ hay một nguồn thanh toán áp chung sai phạm vi.
- [ ] Dùng thống nhất tiền tệ, cấp và thời điểm làm tròn giữa hiển thị, báo giá, đơn, lệnh thu và chứng từ.
- [ ] Hoàn nhiều đợt và phần cuối không vượt lượng/tiền gốc; phần dư có quy tắc ổn định và dấu vết.
- [ ] Đổi địa chỉ/người mua tạo ngữ cảnh mới; phản hồi cũ không ghi đè và tổng thay đổi cần xác nhận trước cam kết.
- [ ] Ca tranh chiếc cuối và gửi lại chứng minh không vượt lượng, không nhân đơn, giữ tồn, thu hoặc sử dụng ưu đãi.
- [ ] Hoàn từng phần bám N/T/G, giảm phân bổ và tiền lịch sử của đúng dòng/lượng; không cộng lại T bên ngoài G.
- [ ] Tách nhận hàng trả, nghĩa vụ hoàn, kết quả tiền và điều chỉnh thuế/chứng từ; có đầu mối đối soát khoản chưa rõ.

## 11. Gói bàn giao và kết luận

Một đặc tả giá theo thị trường có thể dùng được cần ít nhất: định nghĩa cơ sở giá; nguồn xác định thị trường và người mua; phân loại từng khoản hàng/phí; quy tắc chọn và hiệu lực thuế đã xác nhận; thứ tự ưu đãi; cấp làm tròn; đầu ra báo giá; điều kiện xác nhận lại; dữ liệu tiền gốc phục vụ hủy/trả/hoàn; cùng các ca kiểm thử có số liệu đối chiếu.

Điểm cốt lõi không phải chọn hiển thị trước thuế hay sau thuế cho đẹp. Điều cần bảo vệ là **cùng một dòng hàng, cùng ngữ cảnh và cùng thời điểm quyết định phải có một ý nghĩa tiền nhất quán**. Khách phải thấy đúng số đang được yêu cầu đồng ý; hệ thống chỉ cam kết lượng được phép; yêu cầu gửi lại không nhân đôi tiền; và hoàn một phần phải trả đúng giá trị lịch sử của phần được chấp thuận, bao gồm đúng thành phần thuế, không hơn cũng không kém vì cách gắn nhãn.


## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách mô hình hóa và các điểm cấu hình của từng nền tảng, không phải căn cứ để áp mức thuế của bài cho một quốc gia. Chính sách bảo lưu ưu đãi, phân bổ hoàn và các thị trường A/B/C vẫn là giả định đã nêu; không coi chúng là hành vi mặc định của mọi nền tảng.

1. [Stripe Tax — Specify product tax codes and tax behavior](https://docs.stripe.com/tax/products-prices-tax-codes-tax-behavior): Tra cách tách phân loại sản phẩm khỏi hành vi giá inclusive/exclusive và phạm vi giá dùng tính thuế.
2. [Shopify — Including taxes in product prices](https://help.shopify.com/en/manual/taxes/include-exclude-taxes): Đối chiếu công thức tách thuế đã nằm trong giá và những khác biệt cấu hình khi hiển thị giá gồm thuế.
3. [Shopify — Managing Basic Tax settings](https://help.shopify.com/en/manual/taxes/registration/manage): Tra các điểm cấu hình tính thuế, phí giao và mục Tax rounding để xác định cấp làm tròn cần kiểm chứng.
4. [Stripe API — The Tax Transaction object](https://docs.stripe.com/api/tax/transactions/object): Xem ví dụ biểu đạt ngữ cảnh khách hàng, tiền tệ, dòng hàng, phí giao, hành vi giá và tham chiếu giao dịch; dùng tham khảo hợp đồng dữ liệu, không sao chép thay đặc tả nghiệp vụ.

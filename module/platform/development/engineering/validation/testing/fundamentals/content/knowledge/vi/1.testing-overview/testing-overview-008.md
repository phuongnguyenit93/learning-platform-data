# Những giới hạn của một tập ca kiểm thử hữu hạn

## 1. Vấn đề cốt lõi: chạy hết test case không có nghĩa là hết lỗi

Hãy hình dung một nhóm đã thực thi 250 ca kiểm thử cho chức năng đăng ký tài khoản, cả 250 ca đều đạt. Báo cáo này có giá trị: trong **những điều kiện đã chuẩn bị, với dữ liệu đã chọn và các kết quả đã kiểm tra**, hệ thống hành xử đúng như mong đợi. Tuy nhiên, báo cáo chưa cho biết chuyện gì xảy ra với dữ liệu chưa thử, tổ hợp điều kiện chưa xét, thay đổi môi trường hoặc một luồng thao tác hoàn toàn khác.

Đó là giới hạn nền tảng của một **tập ca kiểm thử hữu hạn**: số ca kiểm thử mà một dự án có thể thiết kế, thực thi và đánh giá luôn bị giới hạn bởi thời gian, chi phí, tài nguyên và hiểu biết hiện có, trong khi không gian hành vi của phần mềm có thể lớn hơn rất nhiều.

Sau bài học này, người học có thể:

- Giải thích vì sao các ca kiểm thử đạt không chứng minh phần mềm không còn defect.
- Phân biệt giới hạn do **chưa thử đủ tình huống**, do **không biết kết quả đúng**, và do **môi trường thực thi**.
- Dùng phân vùng tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kết hợp điều kiện để chọn ca kiểm thử có giá trị.
- Đọc số liệu coverage và tỷ lệ pass một cách có điều kiện, tránh kết luận vượt quá bằng chứng.
- Ưu tiên kiểm thử dựa trên tác động, khả năng xảy ra và mức độ chưa chắc chắn; nêu rõ rủi ro còn lại khi báo cáo chất lượng.

### Ba khái niệm cần giữ tách biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Error (sai sót)** | Hành động hoặc nhận định sai của con người trong quá trình xây dựng phần mềm. | Người phát triển hiểu nhầm yêu cầu “từ đủ 18 tuổi” thành “trên 18 tuổi”. |
| **Defect / bug (khiếm khuyết)** | Vấn đề trong yêu cầu, thiết kế, mã, dữ liệu hoặc cấu hình có thể dẫn đến hành vi sai. | Mã dùng điều kiện tuổi > 18 thay vì tuổi >= 18. |
| **Failure (sự cố quan sát được)** | Hệ thống không thực hiện đúng hành vi mong đợi khi vận hành trong một điều kiện cụ thể. | Người đủ 18 tuổi bị từ chối đăng ký. |

Một defect có thể tồn tại rất lâu mà chưa tạo ra failure vì điều kiện kích hoạt chưa xuất hiện. Ngược lại, khi một test fail, người kiểm thử cần điều tra nguyên nhân: vấn đề có thể nằm ở sản phẩm, dữ liệu, môi trường, kỳ vọng của test hoặc chính mã kiểm thử. **Một test case pass không có nghĩa là không tồn tại defect; một test case fail cũng chưa tự động xác định được defect cụ thể.**

Kiểm thử hỗ trợ cả **verification** (“Sản phẩm có được xây dựng đúng theo đặc tả không?”) và **validation** (“Sản phẩm có thực sự đáp ứng nhu cầu người dùng không?”). Một tập test có thể bám rất sát đặc tả nhưng vẫn bỏ sót nhu cầu quan trọng nếu đặc tả ban đầu thiếu hoặc sai.

## 2. Vì sao không thể suy rộng từ vài lần thử ra mọi tình huống?

Giả sử:

- **S** là tập các tình huống hệ thống có thể gặp, bao gồm dữ liệu, trạng thái, trình tự thao tác và môi trường.
- **T** là tập tình huống được các ca kiểm thử thực sự thực thi, với T là một phần của S.
- **Pass** nghĩa là kết quả quan sát ở tình huống đó phù hợp với kết quả mong đợi theo bộ tiêu chí đánh giá đang dùng.

Khi mọi ca trong T đều pass, ta có bằng chứng cho các tình huống thuộc **T**. Nếu còn tình huống thuộc **S** mà chưa được kiểm tra, không thể suy ra tất cả tình huống trong **S** cũng pass. Ngay cả khi thử hết đầu vào của một hàm nhỏ, kết luận vẫn phụ thuộc vào việc *định nghĩa đúng kết quả*, *kiểm tra đúng kết quả*, *giả định môi trường phù hợp* và *hệ thống không đổi sau kiểm thử*.

Có thể tóm tắt lập luận bằng ký hiệu:

~~~text
Đã quan sát:  Với mọi t thuộc T, kết quả kiểm tra(t) = PASS.
Không suy ra: Với mọi s thuộc S, phần mềm vận hành đúng(s).

Lý do: T có thể nhỏ hơn S; oracle, dữ liệu và môi trường có thể chưa đầy đủ.
~~~

Trong đó, **test oracle** là căn cứ để quyết định kết quả nào là đúng: yêu cầu nghiệp vụ, quy tắc bảo mật, công thức độc lập, dữ liệu tham chiếu, hợp đồng API, đặc tính bất biến hoặc một chuyên gia có thẩm quyền. Nếu oracle không rõ, “pass” có thể chỉ là “khớp với một kỳ vọng sai”.

### 2.1. Số tổ hợp tăng rất nhanh

Xét hệ thống đăng ký tài khoản giả định. Một cách chia tình huống còn khá thô gồm:

| Chiều kiểm thử | Số nhóm minh họa | Các nhóm ví dụ |
| --- | ---: | --- |
| Tuổi người đăng ký | 3 | Dưới ngưỡng, đúng ngưỡng, trên ngưỡng |
| Email | 3 | Mới và hợp lệ, đã tồn tại, sai định dạng |
| OTP | 3 | Hợp lệ, sai, hết hạn |
| Trình duyệt | 4 | Bốn trình duyệt được hỗ trợ |
| Thiết bị | 3 | Máy tính, điện thoại, máy tính bảng |
| Kết nối mạng | 5 | Bình thường, chậm, mất mạng, mất kết nối giữa chừng, có kết nối lại |
| Số yêu cầu gửi | 2 | Một lần, lặp hoặc đồng thời |

Nếu kiểm tra **mọi tổ hợp** chỉ của các nhóm trên, số cấu hình đã là:

\[
3 \times 3 \times 3 \times 4 \times 3 \times 5 \times 2 = 3.240.
\]

Con số 3.240 chỉ là minh họa cho cách phân nhóm này, **không phải** ước lượng đầy đủ cho toàn bộ hệ thống. Mỗi nhóm còn chứa nhiều giá trị cụ thể. Chưa tính nhiều phiên đăng nhập, thời điểm khác nhau, dữ liệu Unicode, tải cao, thay đổi cấu hình hoặc thứ tự các thao tác. Thêm một chiều kiểm thử sẽ khiến số tổ hợp tăng theo phép nhân; thêm nhiều hành động nối tiếp nhau còn tạo ra nhiều **chuỗi trạng thái** khác nhau.

Không phải mọi tổ hợp đều khả thi hoặc có ý nghĩa, vì một số điều kiện xung đột nhau. Dù vậy, sự tăng trưởng của không gian đầu vào và trạng thái giải thích tại sao kiểm thử toàn bộ thường không thực tế.

### 2.2. Cùng dữ liệu, khác trạng thái có thể cho kết quả khác

Một yêu cầu “đăng ký với email A và OTP B” không đủ mô tả test case nếu thiếu trạng thái trước đó. OTP có thể chưa phát hành, còn hiệu lực, đã được sử dụng hoặc đã hết hạn; email có thể đã được tạo ở một phiên khác. Vì thế cần xem **chuỗi sự kiện** chứ không chỉ một lời gọi API riêng lẻ.

~~~mermaid
flowchart LR
    A["Chưa đăng ký"] -->|Nhập dữ liệu hợp lệ| B["Chờ xác minh OTP"]
    B -->|OTP đúng, còn hạn| C["Tạo tài khoản"]
    B -->|OTP sai| B
    B -->|OTP hết hạn| D["Yêu cầu OTP mới"]
    D -->|Phát hành OTP mới| B
    C -->|Gửi lại yêu cầu cũ| E["Không tạo bản ghi trùng"]
~~~

Sơ đồ trên mô tả một phần mô hình mong muốn. Nó chưa cho biết điều gì xảy ra nếu hai yêu cầu tạo tài khoản chạy đồng thời, đồng hồ hệ thống lệch nhau hoặc máy chủ đã lưu dữ liệu nhưng phản hồi bị mất. Những chỗ chưa được mô hình hóa chính là nơi cần đặt câu hỏi về phạm vi kiểm thử.

### 2.3. Không phải lúc nào cũng biết “đúng” là gì

Với quy tắc “tuổi tối thiểu 18”, oracle khá rõ. Nhưng với “ứng dụng phản hồi nhanh”, “kết quả tìm kiếm phù hợp”, hoặc “giao diện dễ dùng”, tester phải làm rõ tiêu chí trước khi kết luận.

Ví dụ, kết quả hiển thị trong 2 giây có đạt không? Cần xác định phân vị độ trễ, số người dùng đồng thời, thiết bị, mạng, khối lượng dữ liệu và ngưỡng chấp nhận. Một test đo thời gian có thể chạy chính xác nhưng kết luận vẫn sai nếu tiêu chí không phản ánh nhu cầu người dùng.

### 2.4. Môi trường, tính bất định và thay đổi liên tục

Một ca kiểm thử lặp lại vẫn có thể cho kết quả khác nhau do đồng hồ, bộ nhớ đệm, thứ tự xử lý, tải, mạng, tài nguyên dùng chung hoặc dữ liệu còn sót từ lần chạy trước. Đó là lý do phải phân biệt **test không ổn định (flaky test)** với một defect thực sự và với môi trường không đáng tin cậy.

Ngoài ra, bằng chứng thu được trên phiên bản X không tự động bảo đảm phiên bản X+1. Chỉnh sửa thư viện, cấu hình, dữ liệu hoặc hạ tầng có thể tạo ra đường đi mới. Kiểm thử hồi quy được sử dụng để đánh giá lại những rủi ro liên quan đến thay đổi, nhưng bản thân một bộ regression hữu hạn cũng có giới hạn.

## 3. Ví dụ xuyên suốt: chọn ca kiểm thử cho đăng ký tài khoản

Để làm rõ cách chọn ca kiểm thử, giả sử nhóm có **đặc tả minh họa** sau:

1. Người đăng ký phải có tuổi nguyên từ **18 trở lên**.
2. Email phải đúng định dạng và chưa tồn tại; hệ thống so trùng email không phân biệt chữ hoa/thường.
3. OTP dùng một lần, chỉ hợp lệ khi thời gian hiện tại **nhỏ hơn** thời điểm phát hành cộng 300 giây; ở đúng mốc 300 giây, OTP đã hết hạn.
4. Với một yêu cầu đăng ký hợp lệ, hệ thống tạo **đúng một** tài khoản, kể cả khi người dùng nhấn gửi hai lần hoặc máy khách gửi lại sau khi mất phản hồi.
5. Dữ liệu nhạy cảm, đặc biệt là OTP, không được hiển thị trong log ứng dụng ở môi trường được kiểm thử.

Đây là giả định để thực hành, không phải quy tắc áp dụng cho mọi sản phẩm. Nếu dự án chưa có đặc tả rõ về thời hạn OTP hoặc cơ chế tránh tạo trùng, cần xác nhận yêu cầu trước khi chốt expected result.

### 3.1. Tạo một tập test hữu hạn có lý do lựa chọn

Để các ca độc lập và có thể tái hiện, chuẩn bị dữ liệu: một email chưa đăng ký cho mỗi ca thành công, một email đã tồn tại, OTP phù hợp, đồng hồ có thể điều khiển, cơ sở dữ liệu được cô lập hoặc hoàn nguyên giữa các ca. Với các ca không nêu điều kiện riêng, giả định mạng ổn định, email mới, OTP đúng và còn hạn.

| ID | Tình huống / thao tác | Kết quả mong đợi theo đặc tả | Kỹ thuật, rủi ro hướng tới |
| --- | --- | --- | --- |
| TC-01 | Tuổi 17, các dữ liệu khác hợp lệ | Từ chối; không tạo tài khoản | Giá trị biên ngay dưới ngưỡng |
| TC-02 | Tuổi 18 | Chấp nhận; tạo đúng một tài khoản | Giá trị biên đúng ngưỡng |
| TC-03 | Tuổi 19 | Chấp nhận; tạo đúng một tài khoản | Giá trị biên ngay trên ngưỡng |
| TC-04 | Email sai định dạng | Từ chối, chỉ ra lỗi đầu vào | Phân vùng tương đương: email không hợp lệ |
| TC-05 | Email đã có trong DB, nhập lại với khác kiểu chữ | Từ chối; không tạo bản ghi trùng | Phân vùng tương đương và quy tắc so trùng |
| TC-06 | OTP sai nhưng chưa hết hạn | Từ chối, không tạo tài khoản | Bảng quyết định: điều kiện OTP |
| TC-07 | OTP đúng ở giây thứ 299 sau phát hành | Chấp nhận nếu các điều kiện khác đạt | Giá trị biên thời gian bên trong |
| TC-08 | OTP đúng tại đúng giây thứ 300 | Từ chối do hết hạn | Giá trị biên thời gian bên ngoài |
| TC-09 | Hai yêu cầu đăng ký cùng email đến gần như đồng thời | Chỉ một tài khoản được tạo | Tương tranh, tính toàn vẹn dữ liệu |
| TC-10 | Máy chủ đã tạo tài khoản, phản hồi bị mất; máy khách gửi lại yêu cầu | Vẫn chỉ một tài khoản; ứng dụng xử lý tình huống theo hợp đồng API | Phục hồi lỗi mạng, tránh trùng |
| TC-11 | Thử sử dụng lại OTP đã dùng thành công | Không chấp nhận OTP đã dùng | Chuyển trạng thái và tính dùng một lần |
| TC-12 | Hoàn tất một đăng ký trong môi trường test, kiểm tra log liên quan | Không có OTP dạng rõ trong log | Kiểm thử bảo mật và kiểm tra đầu ra gián tiếp |

Các bước của TC-09 và TC-10 cần chuẩn bị công cụ tạo điều kiện đồng thời hoặc chặn/giả lập phản hồi có kiểm soát. Không thể chỉ nhấn nút hai lần bằng tay rồi coi như đã bao phủ mọi race condition.

Điều đáng chú ý: ngay cả **12 ca có chủ đích** trên vẫn chưa kiểm tra hết các thiết bị, trình duyệt, kiểu dữ liệu, chuỗi hành động và cấu hình triển khai. Bộ test tốt là bộ test **nêu được lý do chọn từng ca và phạm vi bằng chứng của chúng**.

### 3.2. Vì sao ba ca tuổi 17, 18 và 19 tốt hơn ba tuổi ngẫu nhiên?

Giả sử người kiểm thử chỉ chọn 25, 30, 40: cả ba ca có thể đều pass ngay cả khi mã dùng điều kiện sai là “tuổi > 18”. Chọn **17, 18, 19** có khả năng phát hiện defect tại ngưỡng tốt hơn, vì mỗi ca chạm một vị trí mang ý nghĩa khác nhau.

Đó là sự kết hợp của:

- **Phân vùng tương đương:** chia dữ liệu thành nhóm dự kiến có cách xử lý giống nhau, ví dụ tuổi nhỏ hơn 18 và tuổi từ 18 trở lên.
- **Phân tích giá trị biên:** kiểm tra điểm ngay dưới, đúng tại và ngay trên ranh giới; tại biên là nơi lỗi so sánh, làm tròn và chuyển kiểu hay xuất hiện.

Tuy nhiên, nếu trường tuổi chấp nhận dữ liệu đầu vào dạng chuỗi, còn có các trường hợp như rỗng, chữ, số âm, số thực, số rất lớn và ký tự Unicode. Phân vùng chỉ hữu ích khi mô hình phân vùng đủ sát với cách dữ liệu đi qua hệ thống.

### 3.3. Một tình huống có thể cần nhiều cấp độ kiểm thử

Cùng rủi ro “tạo trùng tài khoản” có thể được kiểm tra ở nhiều cấp độ với mục tiêu khác nhau:

| Cấp độ | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Unit test | Quy tắc đơn lẻ có đúng? | Hàm kiểm tra tuổi trả về đúng tại 17/18/19. |
| Integration test | Các thành phần hợp tác có đảm bảo ràng buộc? | Dịch vụ đăng ký và DB cùng bảo vệ tính duy nhất của email. |
| System / end-to-end test | Luồng hoàn chỉnh của người dùng hoạt động ra sao? | Điền biểu mẫu → nhận OTP → xác minh → có một tài khoản. |
| Acceptance test | Luồng có đáp ứng yêu cầu nghiệp vụ được thống nhất? | Chủ sản phẩm xác nhận hành vi khi gửi lại yêu cầu và khi OTP hết hạn. |

Theo **loại kiểm thử**, ta còn cần chức năng, bảo mật, hiệu năng, khả năng sử dụng, khả năng tương thích hoặc độ tin cậy, tùy rủi ro. Mỗi cấp độ và loại kiểm thử cung cấp một góc nhìn; không cấp độ nào tự thay thế được tất cả cấp độ còn lại.

## 4. Những “điểm mù” thường gặp của bộ test hữu hạn

### Điểm mù A — Chỉ kiểm tra điều đã biết trong tài liệu

Nếu yêu cầu bỏ sót trường hợp email bị trùng qua khác biệt chữ hoa/thường, mọi test bám sát yêu cầu thiếu sót đó vẫn có thể pass. Đây là giới hạn của cả verification lẫn test oracle. Cách giảm rủi ro: thảo luận quy tắc nghiệp vụ, kiểm tra tình huống thực tế, thực hiện exploratory testing và xác nhận hành vi với người có trách nhiệm.

### Điểm mù B — Từng điều kiện đúng, tổ hợp vẫn sai

Hệ thống có thể xử lý OTP hết hạn đúng khi mạng ổn định và phục hồi mất mạng đúng khi OTP còn hạn, nhưng thất bại khi **OTP vừa hết hạn đúng lúc mạng kết nối lại**. Đây là lỗi tương tác giữa các chiều điều kiện.

**Pairwise testing** chọn một tập cấu hình sao cho mọi cặp giá trị của các chiều được xuất hiện ít nhất một lần, giúp giảm số tổ hợp so với thử toàn bộ. Tuy nhiên, pairwise **không bảo đảm** phát hiện lỗi chỉ xảy ra khi ba hoặc nhiều điều kiện trùng nhau. Với các kết hợp có hậu quả nghiêm trọng, cần ca kiểm thử chuyên biệt ngoài pairwise.

### Điểm mù C — Thiếu trạng thái, thứ tự và tương tranh

Cùng một API có thể đúng khi gọi một lần nhưng sai khi gọi lại, gọi song song, hoặc khi các yêu cầu đến không theo thứ tự dự kiến. Chuyển trạng thái, retry, timeout, đồng bộ hóa và giới hạn tài nguyên tạo ra các dạng rủi ro mà tập test chỉ kiểm tra “đầu vào → đầu ra” từng lần dễ bỏ qua.

### Điểm mù D — Test oracle sai hoặc chưa quan sát đủ

Một ca kiểm thử có thể chỉ xác minh thông báo “Đăng ký thành công”, trong khi cơ sở dữ liệu thực tế tạo hai bản ghi. UI pass nhưng yêu cầu “đúng một tài khoản” đã vi phạm. Để kiểm tra đúng, đôi khi cần quan sát cả thông điệp, trạng thái lưu trữ, sự kiện phát ra và các tác dụng phụ.

### Điểm mù E — Điều kiện thực thi không đại diện

Dữ liệu test quá sạch, mạng quá ổn định, cấu hình quyền khác sản xuất hoặc cơ chế giả lập che khuất lỗi tích hợp có thể khiến kết quả lạc quan. Môi trường production còn thay đổi theo thời gian. Kiểm thử trước phát hành cần đi cùng giám sát, log an toàn, cảnh báo và quy trình xử lý sự cố sau phát hành.

## 5. Độ bao phủ (coverage) đo được điều gì?

Coverage giúp phát hiện vùng chưa được quan sát, nhưng **độ bao phủ cao không phải là xác suất phần mềm không có lỗi**. Mỗi thước đo có một mẫu số và một định nghĩa riêng; chỉ so sánh số liệu khi biết chính xác chúng đo cái gì.

| Thước đo | Nó cho biết | Nó không chứng minh |
| --- | --- | --- |
| **Coverage yêu cầu** | Bao nhiêu yêu cầu đã được liên kết với ca kiểm thử (hoặc đã chạy, tùy định nghĩa). | Yêu cầu đã đầy đủ, test oracle đúng, mọi biến thể đều được thử. |
| **Statement/line coverage** | Những câu lệnh/dòng mã nào đã được chạy. | Mọi điều kiện logic và kết quả đều đúng. |
| **Branch coverage** | Những nhánh điều kiện nào đã được đi qua. | Mọi tổ hợp điều kiện, trạng thái hay dữ liệu đã đúng. |
| **Coverage giá trị biên / phân vùng** | Những nhóm dữ liệu và ngưỡng nào đã được kiểm tra. | Mọi giá trị trong nhóm thực sự tương đương. |
| **Coverage chuyển trạng thái** | Những trạng thái/chuyển tiếp được mô hình hóa nào đã được đi qua. | Không tồn tại trạng thái hoặc luồng ngoài mô hình. |
| **Pass rate** | Tỷ lệ ca đã thực thi đạt theo oracle hiện tại. | Mức độ hoàn thiện của bộ test hay sự vắng mặt của defect. |

Ví dụ, có 8 yêu cầu được xác định và cả 8 có ít nhất một ca kiểm thử, thì **coverage yêu cầu theo tiêu chí “có ca liên kết” = 8/8 = 100%**. Nếu chỉ chạy thành công 6 ca, không thể gọi đó là 100% coverage theo tiêu chí “đã chạy và đạt”. Ngay cả khi cả 8 ca đều pass, một yêu cầu có thể chứa nhiều nhánh, biên và trạng thái chưa được thử.

Tương tự, đoạn mã sau có thể đạt line coverage 100% với đúng một lời gọi nhưng vẫn có bug tại biên:

~~~python
def du_tuoi_dang_ky(tuoi):
    return tuoi > 18  # Sai nếu đặc tả cho phép đúng 18 tuổi.

# Chỉ gọi du_tuoi_dang_ky(20) sẽ chạy qua dòng return,
# nhưng không phát hiện lỗi ở giá trị tuổi = 18.
~~~

Vì thế, khi báo cáo coverage, hãy ghi thêm **phạm vi, tiêu chí đo, phiên bản, dữ liệu, môi trường và rủi ro chưa được kiểm tra**. Một con số phần trăm đứng riêng dễ gây hiểu nhầm.

## 6. Làm thế nào để sử dụng tốt số ca kiểm thử có hạn?

Mục tiêu không phải là tạo càng nhiều test case càng tốt, mà là chọn được các ca có **khả năng phát hiện vấn đề quan trọng**, có kết quả mong đợi rõ ràng, có thể thực thi và đủ tin cậy để làm căn cứ quyết định.

### Bước 1 — Mô tả yêu cầu thành điều kiện có thể quan sát

Với mỗi yêu cầu, viết rõ tiền điều kiện, dữ liệu vào, hành động, trạng thái sau khi thực hiện và nơi kiểm tra kết quả. Nếu chưa có oracle, ghi câu hỏi cần xác nhận. Ví dụ: “OTP hết hạn ở đúng 300 giây hay sau 300 giây?” phải được thống nhất trước khi xây ca kiểm thử giá trị biên.

### Bước 2 — Phân vùng dữ liệu và kiểm tra ranh giới

Chọn nhóm hợp lệ/không hợp lệ; dữ liệu rỗng, sai kiểu, cực nhỏ/cực lớn; các điểm thay đổi hành vi. Đặc biệt chú ý quy tắc làm tròn, thời gian, đơn vị đo, chuẩn hóa chuỗi và giới hạn độ dài.

### Bước 3 — Mô hình hóa quyết định và trạng thái

Dùng **bảng quyết định** cho các luật nhiều điều kiện; dùng **sơ đồ trạng thái** cho luồng có thời gian, thứ tự và lịch sử. Ví dụ:

| Email hợp lệ và mới? | Đủ tuổi? | OTP còn hạn và đúng? | Quyết định |
| --- | --- | --- | --- |
| Không | Bất kỳ | Bất kỳ | Từ chối |
| Có | Không | Bất kỳ | Từ chối |
| Có | Có | Không | Từ chối |
| Có | Có | Có | Cho phép tiếp tục tạo tài khoản |

“Cho phép tiếp tục” chưa đồng nghĩa tạo tài khoản thành công: còn cần kiểm tra lưu trữ, xử lý yêu cầu lặp và các ràng buộc khác. Bảng quyết định giúp minh bạch điều kiện, nhưng cần xem các quy tắc ưu tiên, trường hợp không khả thi và hành vi khi nhiều điều kiện cùng sai.

### Bước 4 — Đánh giá rủi ro trước khi chọn độ sâu

Có thể dùng thang điểm định tính **khả năng xảy ra × mức độ ảnh hưởng** để **xếp ưu tiên tương đối**, không coi tích số là xác suất chính xác. Xét thêm mức độ sử dụng, độ khó phát hiện ở môi trường thật và độ tin cậy của những test đã có.

| Rủi ro ví dụ | Ảnh hưởng nếu xảy ra | Hướng kiểm tra ưu tiên |
| --- | --- | --- |
| Một email tạo ra nhiều tài khoản khi gửi đồng thời | Cao: sai dữ liệu, gây khó xử lý giao dịch và hỗ trợ | Integration test cạnh tranh, ràng buộc DB, retry sau timeout |
| OTP hết hạn vẫn được chấp nhận | Cao: suy yếu xác minh tài khoản | Biên thời gian, trạng thái đã dùng, đồng hồ và luồng gửi lại |
| Sai thông báo khi nhập tuổi không hợp lệ | Thấp hơn: trải nghiệm và hỗ trợ người dùng | Ca chức năng, kiểm tra nội dung và khả năng truy cập |
| Giao diện lệch nhẹ trên một thiết bị ít dùng | Phụ thuộc mức độ ảnh hưởng và tần suất dùng | Kiểm thử tương thích theo thống kê người dùng và yêu cầu sản phẩm |

Không có danh sách ưu tiên cố định cho mọi hệ thống. Một ứng dụng phục vụ trẻ em, dịch vụ có yêu cầu pháp lý hoặc hệ thống quan trọng về an toàn có thể phải nâng mức ưu tiên cho những rủi ro tương ứng.

### Bước 5 — Phân bổ test giữa thủ công và tự động

**Tự động hóa** phù hợp với kiểm tra lặp lại thường xuyên, đầu vào và oracle rõ, kết quả ổn định: unit test, API contract, integration, kiểm tra hồi quy và một số tình huống hiệu năng. **Kiểm thử thủ công/thăm dò** phù hợp khi cần đánh giá trải nghiệm, khám phá đường đi chưa dự kiến hoặc đặt câu hỏi về tính hợp lý của yêu cầu. Hai cách bổ trợ nhau.

Một số kỹ thuật mở rộng hiệu quả:

- **Property-based testing:** sinh nhiều đầu vào rồi kiểm tra thuộc tính bất biến, chẳng hạn “không bao giờ có hai tài khoản cho cùng một email theo quy tắc chuẩn hóa”. Kết quả vẫn phụ thuộc chất lượng bộ sinh và thuộc tính.
- **Fuzz testing:** đưa dữ liệu bất thường/không dự đoán trước để tìm crash, treo, lỗi phân tích cú pháp hoặc vấn đề bảo mật; cần giới hạn thời gian và phân loại kết quả.
- **Mutation testing:** cố ý tạo thay đổi nhỏ trong mã để xem test có phát hiện được hay không; giúp đánh giá độ nhạy của test nhưng không chứng minh đủ tất cả tình huống.
- **Kiểm thử kết hợp:** dùng pairwise hoặc lựa chọn dựa trên rủi ro để giảm số cấu hình; bổ sung các tổ hợp ba chiều trở lên khi có lý do nghiệp vụ/kỹ thuật.
- **Metamorphic testing:** khi khó biết kết quả chính xác cho từng đầu vào, kiểm tra quan hệ phải giữ giữa nhiều lần chạy (chẳng hạn chuẩn hóa chữ hoa/thường của email phải dẫn đến cùng quy tắc trùng lặp). Quan hệ này cũng phải được xác nhận đúng với đặc tả.

### Bước 6 — Chuẩn bị dữ liệu, môi trường và khả năng tái hiện

Một test case không chỉ có “input/expected”. Cần ghi:

1. **Tiền điều kiện:** phiên bản phần mềm, cấu hình, trạng thái tài khoản/DB, phân quyền.
2. **Dữ liệu:** giá trị cụ thể, cách tạo và làm sạch; tránh sử dụng dữ liệu nhạy cảm thật khi không cần thiết.
3. **Cách thực thi:** thao tác hoặc request, thứ tự, số lần lặp; dùng đồng hồ giả lập cho kiểm thử thời hạn và công cụ gây trễ cho các luồng mạng.
4. **Oracle và điểm quan sát:** response, UI, DB, sự kiện, log hoặc chỉ số hệ thống; tiêu chí đạt/không đạt.
5. **Khả năng tái hiện:** cách đặt lại trạng thái, thu thập bằng chứng, kiểm soát tính ngẫu nhiên và xử lý test flaky.

Phải tránh để một ca kiểm thử để lại dữ liệu khiến ca sau pass/fail tùy vào thứ tự chạy. Với vấn đề đồng thời và thời gian, có thể cần chạy nhiều lần dưới các điều kiện kiểm soát khác nhau; việc lặp nhiều lần tăng bằng chứng nhưng vẫn không thể bao phủ mọi cách lập lịch thực thi.

## 7. Ghi nhận kết quả và quyết định khi nào là “đủ”

### Báo cáo lỗi phải nói rõ điều đã quan sát

Khi TC-09 tạo hai tài khoản dù đặc tả yêu cầu một, báo cáo defect nên ghi:

~~~text
Tiêu đề: Hai yêu cầu đăng ký đồng thời tạo hai tài khoản cho cùng email
Phiên bản / môi trường: Bản build đã kiểm thử, cấu hình DB và API liên quan
Tiền điều kiện: Email chưa tồn tại; hai yêu cầu hợp lệ dùng cùng email
Cách tái hiện: Gửi gần như đồng thời hai request, ghi nhận thời điểm và kết quả
Kỳ vọng: Chỉ một tài khoản được tạo
Thực tế: Có hai bản ghi cùng email sau khi hai request hoàn tất
Bằng chứng: Request ID đã ẩn thông tin nhạy cảm, phản hồi và truy vấn DB
Ảnh hưởng: Vi phạm tính duy nhất của dữ liệu; cần điều tra race condition
~~~

Không nên khẳng định ngay “do thiếu unique constraint” khi chưa điều tra: đó là **giả thuyết nguyên nhân**, còn hai bản ghi tồn tại là **failure đã quan sát**. Mức nghiêm trọng, độ ưu tiên và quyết định sửa cần dựa trên tác động thực tế.

### Không có một “số ca tối thiểu” đúng cho mọi dự án

Quyết định tạm dừng kiểm thử hoặc phát hành cần dựa trên **rủi ro còn lại và tiêu chí chấp nhận đã thỏa thuận**, chẳng hạn:

- Các luồng nghiệp vụ và yêu cầu quan trọng đã có bằng chứng ở cấp độ phù hợp.
- Những lỗi nghiêm trọng đã được xử lý, hoặc được người chịu trách nhiệm chấp nhận với biện pháp giảm thiểu rõ ràng.
- Những biên, trạng thái và tổ hợp rủi ro cao đã được xem xét, kể cả trường hợp chưa thể thực thi.
- Môi trường, phiên bản và dữ liệu test đủ đại diện để kết quả có ý nghĩa.
- Những hạn chế của coverage, test chưa chạy, test bị bỏ qua, flaky test và rủi ro tồn dư đã được ghi lại.
- Có phương án giám sát, cảnh báo, quay lui hoặc khắc phục khi một failure xuất hiện sau phát hành.

Một câu báo cáo tốt là: “Đã chạy 120/125 ca trên build X; 118 pass, 2 fail, 5 chưa chạy; các ca liên quan OTP hết hạn và retry đã được kiểm tra; còn rủi ro chưa xác minh về mất kết nối ở tải cao”. Câu này giúp người ra quyết định hiểu bằng chứng tốt hơn câu “Đã test xong 98%”. **Chỉ số phải có mẫu số và định nghĩa rõ ràng:** ví dụ trên, nếu tính pass rate trên ca đã chạy thì là 118/120, không phải 118/125.

## 8. Những kết luận sai cần tránh

| Phát biểu dễ gây hiểu nhầm | Cách hiểu chính xác hơn |
| --- | --- |
| “100% test case pass nên không còn bug.” | Mọi ca đã chạy đều đạt theo oracle và môi trường đã dùng; defect có thể nằm ngoài phạm vi đó. |
| “Có 100% line coverage nên test đã đầy đủ.” | Các dòng được chạy, nhưng giá trị biên, nhánh, trạng thái, tác dụng phụ và oracle có thể chưa được kiểm chứng. |
| “Đã chạy 1.000 test nên tốt hơn 100 test.” | Giá trị phụ thuộc khả năng phát hiện rủi ro, mức trùng lặp, tính độc lập và chất lượng oracle. |
| “Pairwise đủ để bao mọi lỗi tương tác.” | Pairwise bao các cặp theo mô hình đã chọn; lỗi phụ thuộc ba chiều trở lên vẫn có thể lọt. |
| “Không có bug report nghĩa là hệ thống đúng.” | Có thể chưa có điều kiện kích hoạt, chưa quan sát đúng chỗ hoặc chưa phát hiện và ghi nhận. |
| “Hễ test fail thì code sản phẩm sai.” | Cần phân biệt lỗi sản phẩm với dữ liệu, môi trường, test script và expected result chưa đúng. |
| “Bộ regression ổn định thì bản phát hành mới an toàn tuyệt đối.” | Regression giảm rủi ro trong phần đã được kiểm tra, nhưng thay đổi có thể mở ra hành vi chưa có test. |

## 9. Tự luyện tập

**Bài 1.** Một chức năng chấp nhận số lượng sản phẩm từ 1 đến 50 (bao gồm hai đầu mút). Nhóm đang có test với 10, 20, 30, 40; tất cả pass. Hãy đề xuất ít nhất sáu giá trị nên kiểm tra thêm và giải thích ý nghĩa của từng nhóm.

**Bài 2.** Một luồng thanh toán có ba phương thức, hai loại người dùng, hai tình trạng mạng và ba trạng thái mã ưu đãi. Có bao nhiêu tổ hợp nếu thử tất cả các nhóm? Nếu có đúng 12 ca pairwise, liệu có thể khẳng định mọi lỗi ba chiều sẽ được phát hiện?

**Bài 3.** Báo cáo ghi “100% requirement coverage, 100% pass rate”, nhưng chỉ đo phản hồi HTTP 200 khi gọi API đăng ký. Hãy nêu ba điều chưa được chứng minh và một cách cải thiện test oracle.

**Gợi ý trả lời**

1. Có thể chọn 0, 1, 2, 49, 50, 51 để kiểm tra ngay dưới/trên và đúng hai biên. Bổ sung số âm, giá trị rỗng hoặc kiểu không hợp lệ nếu hợp đồng đầu vào cho phép nhận và xử lý những kiểu dữ liệu đó.
2. Số tổ hợp minh họa là 3 × 2 × 2 × 3 = **36**. Không. Pairwise chỉ bảo đảm các cặp giá trị trong mô hình xuất hiện; lỗi đòi hỏi đồng thời ba điều kiện cụ thể vẫn có thể chưa được kích hoạt.
3. Chưa chứng minh dữ liệu DB được tạo đúng một lần, quyền truy cập/phân quyền đúng, và hệ thống xử lý đúng retry/timeout; cũng chưa chắc đặc tả hoàn chỉnh. Có thể cải thiện oracle bằng cách đối chiếu response với trạng thái DB, số sự kiện phát ra và yêu cầu nghiệp vụ, thay vì chỉ xem mã HTTP.

## 10. Ghi nhớ

Kiểm thử là **thu thập bằng chứng có chủ đích** về chất lượng và rủi ro, không phải lời hứa rằng mọi hành vi đều đúng. Một tập test hữu hạn vẫn rất có giá trị khi nó kiểm tra đúng biên, đúng trạng thái, đúng sự tương tác và những hậu quả quan trọng nhất; có oracle đáng tin; được chạy trên môi trường có kiểm soát; và được báo cáo với phạm vi rõ ràng.

Khi thiết kế hoặc đánh giá bộ test, hãy luôn tự hỏi: **“Những điều kiện nào đã được kiểm chứng, những giả định nào đang được dùng, và rủi ro quan trọng nào vẫn chưa có bằng chứng?”** Câu hỏi đó giúp chuyển trọng tâm từ số lượng test case sang chất lượng quyết định dựa trên kiểm thử.

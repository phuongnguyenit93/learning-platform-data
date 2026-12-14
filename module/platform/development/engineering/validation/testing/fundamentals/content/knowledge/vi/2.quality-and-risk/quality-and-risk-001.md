# Chất lượng phần mềm nhìn từ người dùng, nghiệp vụ và đội phát triển

> **Mục tiêu bài học:** Hiểu vì sao một sản phẩm phần mềm có thể đúng về mặt kỹ thuật nhưng vẫn chưa đạt chất lượng; nhận diện kỳ vọng của người dùng, nghiệp vụ và đội phát triển; biến các kỳ vọng đó thành tiêu chí có thể kiểm chứng; và dùng rủi ro để ưu tiên hoạt động kiểm thử.

Trong mô-đun **VALIDATION_TESTING_FUNDAMENTALS**, chúng ta xây dựng nền tảng kiểm thử từ việc phân biệt *error – defect – failure*, *verification – validation*, các cấp độ và loại kiểm thử đến thiết kế test case, dữ liệu, môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này đặt nền cho tất cả những kỹ thuật đó: **chất lượng là gì và chất lượng có ý nghĩa với ai?**

## 1. Chất lượng không chỉ là “phần mềm chạy đúng”

Hãy xét một ứng dụng đặt hàng trực tuyến:

- Hệ thống tính tổng tiền chính xác theo công thức đã lập trình.
- Người mua phải thao tác qua sáu màn hình khó hiểu mới hoàn tất đơn.
- Khi mạng chập chờn, người mua bấm “Thanh toán” hai lần và bị ghi nhận hai khoản thu.
- Mỗi lần sửa tính năng thanh toán, đội phát triển mất nhiều ngày kiểm thử lại vì mã nguồn khó thay đổi.

Ngay cả khi chức năng tính tiền vượt qua toàn bộ unit test, sản phẩm vẫn có vấn đề chất lượng nghiêm trọng. Công thức tính đúng chỉ giải quyết **một phần** nhu cầu: người mua còn cần một trải nghiệm dễ sử dụng và an toàn; doanh nghiệp cần đơn hàng và doanh thu được ghi nhận đáng tin cậy; đội phát triển cần duy trì hệ thống và xử lý sự cố hiệu quả.

**Chất lượng phần mềm** có thể hiểu theo cách thực dụng là mức độ một hệ thống đáp ứng các nhu cầu và kỳ vọng quan trọng của những bên liên quan **trong bối cảnh sử dụng thực tế**. Nhu cầu có thể được mô tả rõ bằng yêu cầu, quy định hoặc hợp đồng; cũng có thể là kỳ vọng ngầm như không mất dữ liệu, không lộ thông tin cá nhân và biết cách khôi phục khi thao tác thất bại.

Vì vậy, không nên hỏi duy nhất “phần mềm có bug không?”. Cần hỏi thêm:

1. Người sử dụng có đạt được mục tiêu một cách an toàn, dễ hiểu và tin cậy không?
2. Quy trình và kết quả nghiệp vụ có chính xác, tuân thủ các ràng buộc và mang lại giá trị không?
3. Đội phát triển có thể vận hành, quan sát, thay đổi và sửa lỗi hệ thống với rủi ro chấp nhận được không?

Ba câu hỏi này liên quan chặt chẽ nhưng không đồng nhất. Một tính năng có thể “pass test” theo đặc tả hiện tại mà vẫn giải quyết sai nhu cầu. Ngược lại, giao diện đẹp và được yêu thích chưa đủ nếu giao dịch tài chính có thể thất lạc.

## 2. Ba góc nhìn về chất lượng

| Góc nhìn | Câu hỏi cốt lõi | Dấu hiệu chất lượng tốt | Ví dụ rủi ro nếu bỏ qua |
|---|---|---|---|
| **Người dùng** | “Tôi có hoàn thành việc của mình thuận tiện, an toàn không?” | Tác vụ rõ ràng; phản hồi dễ hiểu; thời gian chờ hợp lý; hỗ trợ thiết bị và nhu cầu tiếp cận khác nhau; dữ liệu được bảo vệ. | Nút thanh toán không phản hồi, người dùng nhấn lại và lo lắng không biết đã trả tiền chưa. |
| **Nghiệp vụ/doanh nghiệp** | “Hệ thống có thực hiện đúng quy tắc, bảo vệ hoạt động và tạo ra kết quả mong muốn không?” | Tính giá và khuyến mãi đúng; đơn hàng, tồn kho, doanh thu nhất quán; có thể đối soát; đáp ứng yêu cầu pháp lý và chính sách áp dụng. | Một mã giảm giá bị áp dụng hai lần hoặc đơn đã thu tiền nhưng không được tạo. |
| **Đội phát triển/vận hành** | “Chúng ta có thể xây dựng, kiểm chứng, triển khai và sửa hệ thống đáng tin cậy không?” | Mã nguồn dễ hiểu; kiểm thử hồi quy đủ tin cậy; cấu hình nhất quán; có log, metric, cảnh báo; phục hồi và triển khai an toàn. | Không truy vết được giao dịch lỗi; thay đổi nhỏ gây lỗi dây chuyền và kéo dài thời gian khắc phục. |

Ba bên không phải lúc nào cũng muốn cùng một điều ngay lập tức. Người dùng muốn đăng ký nhanh; nghiệp vụ muốn thu thập đủ dữ liệu để đáp ứng quy trình; đội phát triển muốn hạn chế phụ thuộc phức tạp. **Quản lý chất lượng là làm rõ những đánh đổi đó bằng bằng chứng và mức rủi ro**, thay vì mặc định ưu tiên một bên.

### 2.1. Chất lượng nhìn từ người dùng: hoàn thành mục tiêu trong bối cảnh thực

Người dùng quan tâm đến *kết quả trải nghiệm*, không quan tâm hệ thống có bao nhiêu hàm đã được kiểm thử. Một luồng đăng nhập tốt thường cần:

- **Hiệu quả:** Đăng nhập thành công và đến đúng vị trí mong muốn.
- **Dễ sử dụng:** Biết nhập gì, biết vì sao thao tác thất bại và cách khắc phục.
- **Khả năng tiếp cận:** Có thể thao tác bằng bàn phím, trình đọc màn hình hoặc trên màn hình nhỏ khi phù hợp với đối tượng sử dụng.
- **Độ tin cậy:** Không mất phiên tùy tiện; tình trạng lỗi mạng được thông báo rõ; thao tác nhạy cảm có biện pháp bảo vệ.
- **Hiệu năng cảm nhận:** Có tín hiệu đang xử lý; không để người dùng chờ vô hạn mà không biết trạng thái.

Chất lượng có thể khác nhau theo bối cảnh: ứng dụng nội bộ trên máy tính cố định có yêu cầu khác ứng dụng khách hàng dùng qua mạng di động. Vì vậy phải xác định **ai sử dụng, dùng để làm gì, dùng trong điều kiện nào** trước khi đặt tiêu chí nghiệm thu.

### 2.2. Chất lượng nhìn từ nghiệp vụ: đúng quy tắc và đúng kết quả

Đối với một cửa hàng, việc “thanh toán thành công” không dừng ở thông báo trên màn hình. Quy trình cần bảo đảm các trạng thái liên quan được xử lý nhất quán: khoản thu, đơn hàng, tồn kho, biên nhận và đối soát. Ngoài các đường đi bình thường, nghiệp vụ còn quan tâm ngoại lệ: hết hàng trong lúc đặt, giao dịch bị từ chối, hoàn tiền, hủy đơn và yêu cầu hỗ trợ.

Một tính năng hợp lệ về kỹ thuật nhưng làm sai quy tắc kinh doanh vẫn là lỗi có tác động thực tế. Ví dụ, hệ thống cho áp dụng mã giảm giá sau ngày hết hạn dù xử lý API hoàn toàn “không crash”. Để kiểm thử đúng, người kiểm thử cần hiểu **quy tắc nghiệp vụ, điều kiện biên, ngoại lệ, tác động tài chính và các bên chịu trách nhiệm đối soát**.

### 2.3. Chất lượng nhìn từ đội phát triển: duy trì được sự tin cậy

Chất lượng nội tại của phần mềm thường khó nhìn thấy từ giao diện nhưng ảnh hưởng mạnh đến chất lượng tương lai:

- Thiết kế tách biệt trách nhiệm giúp thay đổi quy tắc giá mà ít gây tác dụng phụ.
- Test tự động ổn định giúp phát hiện hồi quy sớm, nhưng test hay báo sai sẽ làm đội mất niềm tin.
- Nhật ký có mã tương quan và metric theo luồng nghiệp vụ giúp xác định giao dịch nào bị lỗi.
- Hợp đồng giữa các dịch vụ được xác minh giúp hạn chế sai lệch khi triển khai độc lập.
- Quy trình phát hành và phục hồi rõ ràng giúp giới hạn mức ảnh hưởng của sự cố.

**Khả năng bảo trì không đồng nghĩa chỉ với “code đẹp”.** Nó bao gồm mức độ có thể hiểu, kiểm thử, thay đổi, quan sát và vận hành phần mềm trong thời gian dài.

## 3. Ghép các góc nhìn với những đặc tính chất lượng

Có thể dùng các nhóm đặc tính phổ biến của chất lượng phần mềm làm **bản đồ gợi ý câu hỏi**, thay vì coi đó là danh sách phải kiểm thử ngang nhau cho mọi sản phẩm:

| Đặc tính | Câu hỏi cần đặt | Bằng chứng/hoạt động kiểm chứng điển hình |
|---|---|---|
| **Phù hợp chức năng** | Tính năng có làm đúng và đủ việc cần làm? | Test quy tắc, ranh giới dữ liệu, luồng thành công và luồng lỗi, kiểm thử chấp nhận. |
| **Hiệu năng** | Hệ thống phản hồi và sử dụng tài nguyên thế nào dưới tải dự kiến? | Đo thời gian phản hồi theo phân vị, throughput, tải đồng thời và mức sử dụng tài nguyên. |
| **Khả dụng, dễ sử dụng và tiếp cận** | Người dùng có hiểu, thao tác và phục hồi sau lỗi không? | Quan sát người dùng thực hiện tác vụ, đánh giá khả năng tiếp cận, kiểm thử khám phá giao diện. |
| **Độ tin cậy** | Hệ thống có duy trì dịch vụ, giữ dữ liệu và phục hồi khi thành phần gặp sự cố? | Test timeout, retry, mất kết nối, khởi động lại, khôi phục dữ liệu, phân tích sự cố. |
| **Bảo mật và riêng tư** | Quyền truy cập và thông tin nhạy cảm được bảo vệ phù hợp? | Test phân quyền, kiểm soát đầu vào, kiểm tra log, rà soát luồng dữ liệu và trường hợp lạm dụng. |
| **Tương thích/tích hợp** | Các thiết bị, trình duyệt và hệ thống liên quan có làm việc cùng nhau? | Test API contract, phiên bản, cấu hình, thiết bị và trình duyệt trong phạm vi hỗ trợ. |
| **Khả năng bảo trì** | Có thể chẩn đoán, kiểm thử và sửa đổi với chi phí hợp lý? | Code review, chất lượng test hồi quy, khả năng quan sát, thời gian xác định nguyên nhân lỗi. |
| **Khả năng thích ứng khi triển khai** | Có thể cấu hình, chuyển môi trường hoặc triển khai đúng điều kiện mục tiêu? | Test cài đặt, cấu hình, migration, rollback và tính nhất quán giữa các môi trường. |

Những đặc tính này có liên hệ nhưng không thay thế nhau. Ví dụ, chạy nhanh không chứng minh an toàn; bao phủ code cao không chứng minh luồng mua hàng dễ dùng; không có lỗi ghi nhận trong một tuần không chứng minh hệ thống không còn lỗi.

## 4. Từ kỳ vọng mơ hồ đến tiêu chí có thể kiểm thử

Những nhận xét như “ứng dụng phải nhanh”, “thanh toán phải an toàn” hoặc “dễ bảo trì” mới là mong muốn ban đầu. Muốn kiểm chứng được, cần làm rõ:

1. **Bên liên quan và mục tiêu:** Ai cần điều gì và vì sao quan trọng?
2. **Ngữ cảnh và điều kiện:** Dữ liệu, thiết bị, tải, cấu hình, trạng thái hệ thống nào được xét?
3. **Hành vi/kết quả mong đợi:** Quan sát được điều gì khi thành công, thất bại và thử lại?
4. **Ngưỡng chấp nhận:** Đo bằng chỉ số, quy tắc hoặc tiêu chí nào, do ai thống nhất?
5. **Bằng chứng:** Test case, quan sát người dùng, log, báo cáo hay phép đo nào chứng minh kết quả?

Xét yêu cầu: **“Người mua không bị tính tiền hai lần khi thử thanh toán lại.”**

| Góc nhìn | Câu hỏi chuyển thành tiêu chí nghiệm thu |
|---|---|
| Người dùng | Khi gửi lại yêu cầu vì không thấy phản hồi, người mua nhận được trạng thái thanh toán rõ ràng và không bị thu trùng cho cùng một giao dịch. |
| Nghiệp vụ | Với cùng một yêu cầu thanh toán hợp lệ được thử lại, chỉ có một khoản thu thành công được ghi nhận và đối soát; ngoại lệ phải được xử lý theo quy trình đã thống nhất. |
| Đội phát triển | API xử lý yêu cầu lặp có cơ chế chống xử lý trùng phù hợp, trạng thái có thể truy vết bằng mã tương quan và test hồi quy được trong môi trường an toàn. |

Ví dụ tiêu chí theo dạng **Given – When – Then**:

~~~gherkin
Scenario: Gui lai cung mot yeu cau thanh toan khi phan hoi bi tre
  Given don hang A dang cho thanh toan
    And cong thanh toan thu nghiem ho tro idempotency key
  When hai yeu cau thanh toan hop le cung idempotency key duoc gui gan dong thoi
  Then chi mot giao dich thu tien thanh cong duoc tao
    And don hang A khong bi ghi nhan thanh toan hai lan
    And ket qua cuoi cung co the duoc truy vet va hien thi ro rang
~~~

Đây là **tình huống minh họa**, không phải cam kết rằng mọi nhà cung cấp thanh toán có cùng cơ chế. Với hệ thống thực tế, cần xác nhận hợp đồng API, trường hợp timeout, mã định danh giao dịch và cơ chế đối soát. Nếu sử dụng một cơ chế chống trùng khác, tiêu chí vẫn giữ nguyên mục tiêu nghiệp vụ nhưng cách thiết kế test sẽ thay đổi.

### Phân biệt verification và validation trong ví dụ

- **Verification – “Chúng ta xây đúng theo đặc tả chưa?”** Kiểm tra API từ chối hoặc hợp nhất yêu cầu lặp theo quy tắc đã thiết kế; các trường dữ liệu và chuyển trạng thái đúng với đặc tả.
- **Validation – “Đặc tả và sản phẩm có giải quyết đúng nhu cầu không?”** Xác nhận người dùng hiểu trạng thái giao dịch, bộ phận đối soát xử lý được trường hợp mập mờ và quy trình không dẫn đến thu tiền trùng.

Một hệ thống có thể vượt qua verification nhưng thất bại ở validation nếu đặc tả bỏ sót nhu cầu thực tế. Hai hoạt động bổ trợ nhau: validation giúp chọn đúng điều cần xây; verification giúp phát hiện sai lệch so với điều đã thống nhất.

## 5. Liên hệ giữa error, defect, failure và tác động chất lượng

Trong kiểm thử, cần tách ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ trong luồng thanh toán |
|---|---|---|
| **Error (sai sót của con người)** | Nhầm lẫn trong phân tích, thiết kế, lập trình hoặc vận hành. | Người thiết kế giả định người mua sẽ không bao giờ gửi hai yêu cầu cùng lúc. |
| **Defect/Fault (khiếm khuyết)** | Vấn đề tồn tại trong yêu cầu, thiết kế, mã hoặc cấu hình, có khả năng dẫn tới hành vi sai. | Dịch vụ không kiểm soát việc tạo khoản thu trùng cho cùng yêu cầu. |
| **Failure (sự cố/hành vi không đúng khi chạy)** | Hành vi quan sát được khác với yêu cầu hoặc kết quả mong đợi trong điều kiện thực thi. | Người mua thực sự bị thu tiền hai lần khi gửi lại yêu cầu. |

Một defect có thể chưa tạo ra failure cho đến khi gặp điều kiện kích hoạt. Một failure cũng có thể liên quan nhiều khiếm khuyết hoặc yếu tố môi trường. Vì thế **số defect tìm được** và **mức độ ảnh hưởng tới người dùng/nghiệp vụ** là hai loại thông tin khác nhau.

Đánh giá chất lượng phải quan tâm đồng thời đến khả năng xảy ra failure, mức thiệt hại, khả năng phát hiện và tốc độ khôi phục. Một lỗi dấu câu có thể xuất hiện thường xuyên nhưng tác động thấp; một lỗi thu tiền trùng có thể hiếm gặp nhưng không thể bỏ qua chỉ vì hiếm.

## 6. Dùng rủi ro để quyết định kiểm thử gì trước

Nguồn lực kiểm thử có hạn, vì vậy không thể kiểm mọi tổ hợp đầu vào, môi trường và hành vi. Cách hợp lý là bắt đầu từ những rủi ro có thể cản trở mục tiêu của các bên.

Một mô hình sơ bộ thường dùng:

**Mức ưu tiên rủi ro = Khả năng xảy ra × Mức tác động**

Có thể chấm mỗi chiều từ 1 (thấp) đến 3 (cao) để thảo luận. Đây là **thang điểm định tính phục vụ ưu tiên**, không phải xác suất hay phép đo chính xác.

| Tình huống | Khả năng (1–3) | Tác động (1–3) | Điểm | Hướng kiểm thử |
|---|---:|---:|---:|---|
| Một giao dịch bị thu tiền hai lần khi gửi lại | 2 | 3 | 6 | Ưu tiên cao: thử lại, gửi đồng thời, timeout, đối soát và xử lý lỗi. |
| Giỏ hàng bị mất sau khi phiên hết hạn | 2 | 2 | 4 | Kiểm tra quản lý phiên, khôi phục trạng thái, thông báo cho người dùng. |
| Nhãn phụ trên trang sản phẩm bị sai khoảng cách | 2 | 1 | 2 | Kiểm tra giao diện trong phạm vi hỗ trợ, sửa theo mức ưu tiên phù hợp. |
| Nhật ký lộ thông tin thanh toán nhạy cảm | 1 | 3 | 3 | Dù ít gặp vẫn cần kiểm soát bắt buộc theo chính sách bảo mật và quy định liên quan. |

Điểm số giúp đặt câu hỏi, **không thay thế phán đoán**. Có những rủi ro tác động đặc biệt lớn hoặc thuộc yêu cầu bảo mật, an toàn, tuân thủ cần được kiểm soát dù điểm nhân đơn giản không cao. Khi thay đổi kiến trúc, lưu lượng hoặc bối cảnh nghiệp vụ, cần đánh giá lại.

Các bước ưu tiên kiểm thử theo rủi ro:

1. **Liệt kê hành trình cốt lõi:** đăng nhập, tìm kiếm, đặt hàng, thanh toán, hoàn tiền, hỗ trợ.
2. **Xác định thất bại có ý nghĩa:** người dùng không hoàn thành tác vụ, doanh thu sai, dữ liệu mất, lộ quyền truy cập, không phục hồi được.
3. **Ước lượng khả năng và tác động cùng bên liên quan:** dựa trên sự cố trước đây, kiến trúc, mức thay đổi, giá trị giao dịch và lượng người chịu ảnh hưởng.
4. **Thiết kế tập kiểm thử có mục đích:** trường hợp bình thường, biên, ngoại lệ, gián đoạn, tương tranh, lạm dụng và hồi quy theo rủi ro.
5. **Ghi lại phần đã và chưa kiểm chứng:** nêu rõ rủi ro còn lại trước quyết định phát hành.

## 7. Từ ba góc nhìn tới chiến lược kiểm thử

Không có một loại test nào chứng minh được toàn bộ chất lượng. Mỗi mức kiểm thử và cách thức kiểm thử thu thập một kiểu bằng chứng:

| Hoạt động | Giá trị chính | Ví dụ áp dụng |
|---|---|---|
| **Review yêu cầu/thiết kế** | Phát hiện giả định sai trước khi viết mã. | Hỏi “nếu người dùng bấm thanh toán hai lần thì sao?” trước khi chọn hợp đồng API. |
| **Unit test** | Xác minh logic nhỏ, nhanh và ổn định. | Tính giá, quy tắc mã giảm giá, điều kiện trạng thái đơn hàng. |
| **Integration/contract test** | Kiểm tra tương tác giữa thành phần. | Dịch vụ đơn hàng giao tiếp đúng với cổng thanh toán và cơ sở dữ liệu. |
| **System/end-to-end test** | Kiểm tra hành trình hoàn chỉnh từ góc nhìn hệ thống/người dùng. | Tạo đơn, thanh toán thử, nhận biên nhận và đối chiếu trạng thái đơn. |
| **Acceptance test** | Xác nhận quy tắc và kết quả phù hợp nhu cầu của nghiệp vụ/người dùng. | Bộ phận vận hành đối soát trường hợp thanh toán thành công nhưng phản hồi chậm. |
| **Performance/reliability test** | Đánh giá hành vi trong điều kiện tải, trễ và lỗi hạ tầng. | Đo thời gian phản hồi, giả lập timeout và phục hồi sau mất kết nối. |
| **Security/accessibility/usability test** | Phát hiện rủi ro mà test chức năng thường không thấy. | Kiểm tra phân quyền, bàn phím, thông báo lỗi và khả năng hiểu luồng thanh toán. |

**Tự động hóa** phù hợp với phép kiểm lặp lại, kết quả mong đợi xác định được và môi trường có thể kiểm soát: unit test, API regression, kiểm tra quy tắc tính tiền. **Kiểm thử thủ công và khám phá** có giá trị khi cần quan sát khả năng hiểu, tính nhất quán của trải nghiệm, tình huống mới hoặc hành vi chưa được dự đoán. Hai cách hỗ trợ lẫn nhau; tự động hóa mọi thứ vừa tốn kém vừa không bảo đảm tìm ra vấn đề quan trọng.

Một quy trình phản hồi chất lượng có thể hình dung như sau:

~~~mermaid
flowchart LR
    A["Mục tiêu của người dùng, nghiệp vụ, đội phát triển"] --> B["Tiêu chí nghiệm thu và rủi ro"]
    B --> C["Thiết kế, review và kiểm thử"]
    C --> D["Bằng chứng: kết quả test, quan sát, số đo"]
    D --> E["Quyết định sửa lỗi, chấp nhận rủi ro hoặc phát hành"]
    E --> F["Theo dõi sử dụng thực tế và sự cố"]
    F --> B
~~~

### Ví dụ test case tích hợp các mục tiêu chất lượng

**TC-PAY-RETRY-01 — Gửi lại giao dịch khi phản hồi thanh toán bị trễ**

| Thành phần | Nội dung |
|---|---|
| Mục tiêu | Chứng minh không thu trùng, người dùng thấy trạng thái rõ ràng và có bằng chứng đối soát. |
| Tiền điều kiện | Tài khoản thử; đơn hàng chưa thanh toán; cổng thanh toán ở chế độ sandbox; cơ chế chống trùng đã cấu hình theo hợp đồng. |
| Dữ liệu | Mã đơn hàng riêng; số tiền thử; cùng khóa nhận diện yêu cầu cho các lần thử lại; mã theo dõi giao dịch. |
| Bước 1 | Tạo một yêu cầu thanh toán hợp lệ, mô phỏng việc phản hồi về phía khách hàng bị chậm hoặc mất. |
| Bước 2 | Gửi lại đúng yêu cầu theo chính sách retry; nếu thuộc phạm vi, thử hai yêu cầu gần như đồng thời. |
| Bước 3 | Kiểm tra giao diện/API, trạng thái đơn, các bản ghi giao dịch và báo cáo của sandbox. |
| Kết quả mong đợi | Không xuất hiện hai khoản thu thành công cho một ý định thanh toán; trạng thái đơn nhất quán; phản hồi không gây hiểu nhầm; có thể lần theo giao dịch bằng mã tương quan. |
| Bằng chứng | Kết quả trả về, ảnh chụp trạng thái, log đã che dữ liệu nhạy cảm, đối chiếu giao dịch sandbox. |

**Lưu ý môi trường:** Không chạy bài thử có khả năng tạo khoản thu thật bằng thẻ thật hoặc trên dữ liệu khách hàng. Dùng sandbox, tài khoản và dữ liệu thử, cấu hình có thể lặp lại, cơ chế dọn dữ liệu sau test. Bảo đảm điều kiện lỗi giả lập phản ánh được điều kiện thực tế cần kiểm chứng.

## 8. Đo chất lượng: chỉ số phải gắn với quyết định

Chỉ số hữu ích khi chỉ rõ **đang đo trải nghiệm/kết quả nào**, có cách thu thập đáng tin cậy và có người dùng kết quả để quyết định. Không có một “điểm chất lượng tổng” đơn giản đủ đại diện cho mọi bên.

| Góc nhìn | Ví dụ chỉ số hoặc bằng chứng | Cần thận trọng khi diễn giải |
|---|---|---|
| Người dùng | Tỷ lệ hoàn thành tác vụ, thời gian thực hiện, tỷ lệ bỏ dở, phản hồi hỗ trợ, kết quả thử nghiệm khả dụng. | Người dùng bỏ dở có thể vì giá bán, chưa chắc do lỗi giao diện. |
| Nghiệp vụ | Tỷ lệ đơn hoàn tất, tỷ lệ giao dịch cần đối soát thủ công, sai lệch tổng tiền, số sự cố ảnh hưởng doanh thu. | Tỷ lệ chuyển đổi còn chịu ảnh hưởng của sản phẩm, marketing và mùa vụ. |
| Đội phát triển | Thời gian phát hiện/khắc phục sự cố, tỷ lệ triển khai gây lỗi, thời gian chạy test, tỷ lệ test không ổn định, lỗi lọt đến sản xuất. | Có nhiều test hơn hoặc test chạy lâu hơn không tự động có nghĩa là chất lượng cao hơn. |
| Chất lượng dịch vụ | Tỷ lệ yêu cầu thành công, thời gian phản hồi p95/p99, độ sẵn sàng trong khoảng thời gian xác định. | Cần biết cách tính, cửa sổ đo, lượng lưu lượng và loại yêu cầu; trung bình có thể che nhóm người dùng bị chậm. |
| Mức bao phủ | Bao phủ yêu cầu, luồng nghiệp vụ, điều kiện biên, rủi ro; thêm code coverage nếu phù hợp. | Code coverage chỉ cho biết phần mã đã được thực thi, không chứng minh assertion đúng hay nhu cầu nghiệp vụ đã được kiểm chứng. |

Ví dụ một nhóm thống nhất tiêu chí **“p95 của API xác nhận đơn hàng dưới 2 giây ở mức tải thử 100 yêu cầu/giây trong môi trường quy định”**. Đây là **ngưỡng minh họa**, không phải chuẩn chung. Kết quả chỉ có ý nghĩa khi làm rõ cấu hình, dữ liệu, thời gian đo, cách xử lý lỗi và mức tải. Nếu người dùng chủ yếu truy cập qua mạng yếu, phép đo riêng tại máy chủ chưa phản ánh đầy đủ trải nghiệm cuối.

Các chỉ số đo trước phát hành (ví dụ kết quả test theo rủi ro, phép đo hiệu năng) giúp dự báo; các số đo sau phát hành (ví dụ tỷ lệ thất bại thực tế, khiếu nại) giúp kiểm tra giả định. Cần kết hợp **định lượng** với **quan sát định tính**, đồng thời ghi nhận những khoảng trống chưa đo được.

## 9. Ra quyết định khi các góc nhìn mâu thuẫn

Tình huống: đội sản phẩm muốn phát hành tính năng mua nhanh để kịp một chiến dịch. Kịch bản bình thường hoạt động tốt, nhưng thử nghiệm cho thấy khi mạng chập chờn có thể phát sinh khoản thu trùng.

- **Người dùng** cần mua hàng dễ dàng và được bảo vệ khỏi giao dịch sai.
- **Nghiệp vụ** muốn kịp chiến dịch, nhưng cũng có nghĩa vụ xử lý hoàn tiền, khiếu nại và đối soát.
- **Đội phát triển** cần đủ thời gian sửa cơ chế xử lý lặp, kiểm tra tương tác và chuẩn bị cách giám sát.

Một quyết định có trách nhiệm cần nêu bằng chứng lỗi, phạm vi ảnh hưởng, xác suất dự kiến, mức nghiêm trọng, phương án giảm thiểu và người chịu trách nhiệm chấp nhận rủi ro. Với rủi ro mất tiền hoặc vi phạm yêu cầu bắt buộc, không nên coi áp lực lịch phát hành là lý do đủ để bỏ qua. Với lỗi thẩm mỹ ảnh hưởng nhỏ, nhóm có thể ghi nhận và ưu tiên sau nếu các bên chấp thuận.

Ví dụ tiêu chí **go/no-go** dành cho một lần phát hành thanh toán:

1. Các hành trình thanh toán và hoàn/hủy trọng yếu đạt tiêu chí nghiệm thu đã thống nhất.
2. Không còn lỗi nghiêm trọng chưa kiểm soát về thu trùng, thất lạc đơn, sai số tiền hoặc phân quyền.
3. Kiểm thử tích hợp, hồi quy và các bài thử tải/khả năng phục hồi quan trọng có kết quả và bằng chứng.
4. Cơ chế quan sát, cảnh báo, đối soát, xử lý sự cố và rollback có người chịu trách nhiệm rõ ràng.
5. Rủi ro còn lại và những phạm vi chưa kiểm thử được ghi lại, đánh giá và chấp nhận bởi đúng bên có thẩm quyền.

Những tiêu chí trên là **mẫu để điều chỉnh theo sản phẩm**, không phải một quy trình cứng dùng cho mọi tổ chức. Điều quan trọng là quyết định phát hành được đưa ra dựa trên điều đã biết, điều chưa biết và hậu quả dự kiến.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng hơn |
|---|---|
| “Không tìm thấy bug nên sản phẩm có chất lượng tốt.” | Kết quả đó chỉ phản ánh phạm vi và khả năng phát hiện của các hoạt động đã thực hiện. |
| “Đã đúng đặc tả thì người dùng chắc chắn hài lòng.” | Đặc tả có thể thiếu nhu cầu hoặc giả định sai; cần validation với người dùng/nghiệp vụ. |
| “Chỉ QA/tester chịu trách nhiệm về chất lượng.” | Phân tích, thiết kế, phát triển, sản phẩm, vận hành và kiểm thử đều đóng góp; trách nhiệm cụ thể cần được phân công. |
| “Tự động hóa càng nhiều càng tốt.” | Ưu tiên test mang lại tín hiệu đáng tin cậy với chi phí duy trì hợp lý; vẫn cần khám phá, review và nghiên cứu người dùng. |
| “100% code coverage bảo đảm không có lỗi.” | Coverage không bảo đảm test đúng, đủ trường hợp, hay bảo đảm trải nghiệm, bảo mật và nghiệp vụ. |
| “Ưu tiên rủi ro chỉ cần lấy điểm số nhân hai cột.” | Điểm số là công cụ thảo luận; nghĩa vụ bắt buộc, tác động dây chuyền, mức không chắc chắn và khả năng khắc phục cũng cần xem xét. |
| “Đội phát triển quan tâm nội bộ nên không ảnh hưởng khách hàng.” | Mã khó thay đổi, test thiếu tin cậy và giám sát kém làm tăng nguy cơ lỗi và kéo dài thời gian gián đoạn cho khách hàng. |

## 11. Thực hành: đánh giá chất lượng một tính năng áp mã giảm giá

**Bối cảnh:** Ứng dụng cho phép nhập mã giảm giá khi thanh toán. Đặc tả nói: “Mã hợp lệ được giảm 10%”. Nhóm chuẩn bị viết test trước khi phát hành.

**Nhiệm vụ:** Viết ít nhất ba tiêu chí nghiệm thu và năm tình huống kiểm thử, đồng thời chỉ ra rủi ro ưu tiên cao. Hãy xem xét cả ba góc nhìn.

Gợi ý phân tích:

- **Người dùng:** Thông báo có giải thích mã hết hạn, không đủ điều kiện hoặc đã áp dụng không? Tổng tiền có cập nhật dễ hiểu không?
- **Nghiệp vụ:** “Hợp lệ” nghĩa là gì: thời hạn, sản phẩm áp dụng, số lượt sử dụng, đơn tối thiểu, cộng dồn ưu đãi, làm tròn tiền?
- **Đội phát triển:** Khi hai yêu cầu dùng cùng mã được gửi đồng thời, có vượt giới hạn lượt sử dụng không? Có log và test hồi quy cho quy tắc đã thống nhất không?

Một lời giải tham khảo:

| Tiêu chí nghiệm thu | Một tình huống test tương ứng |
|---|---|
| Mã đủ điều kiện giảm đúng 10% trên cơ sở tính đã được nghiệp vụ xác định, với quy tắc làm tròn rõ ràng. | Đơn đủ điều kiện có giá trị khiến phép giảm tạo phần thập phân; đối chiếu số tiền thực thu theo quy tắc làm tròn. |
| Mã hết hạn không thay đổi số tiền và trả thông báo người dùng hiểu được. | Dùng mã ngay trước, tại và sau mốc hết hạn theo múi giờ/quy tắc thời điểm đã thống nhất. |
| Mã giới hạn lượt sử dụng không được dùng vượt giới hạn ngay cả khi nhiều khách cùng gửi yêu cầu. | Hai tài khoản thử dùng lượt cuối đồng thời; kiểm tra tổng số lượt dùng và tổng tiền đơn. |
| Chỉ người có quyền phù hợp được áp dụng mã đúng phạm vi cho phép. | Dùng mã dành cho nhóm khách hàng khác và kiểm tra từ chối ở cả giao diện lẫn API. |
| Sự cố mạng hoặc thử lại không tạo thêm lần sử dụng mã hay khoản giảm trùng. | Giả lập timeout rồi gửi lại yêu cầu; kiểm tra số lượt và dữ liệu đơn. |

Rủi ro thường cần ưu tiên là **tính sai tiền, sử dụng ưu đãi vượt điều kiện, thao túng quyền áp dụng và lỗi tương tranh** vì có thể ảnh hưởng trực tiếp đến khách hàng, doanh thu và đối soát. Mức ưu tiên cuối cùng vẫn phụ thuộc sản phẩm và chính sách cụ thể.

### Câu hỏi tự kiểm tra

1. Vì sao một tính năng vượt qua toàn bộ unit test vẫn có thể bị đánh giá là chất lượng kém?
2. Ai có thể phát hiện vấn đề “khách hàng bị thu tiền hai lần” và mỗi bên cần loại bằng chứng gì?
3. Sự khác nhau giữa việc xác minh đúng đặc tả (verification) và xác nhận đúng nhu cầu (validation) là gì?
4. Vì sao code coverage không thể thay thế đánh giá mức bao phủ rủi ro?
5. Khi nguồn lực kiểm thử hạn chế, cần dựa trên điều gì để quyết định test trước?

**Định hướng trả lời:** (1) Unit test chỉ kiểm được phạm vi logic đã chỉ định; trải nghiệm, nghiệp vụ và vận hành có thể vẫn sai. (2) Người dùng thấy khoản thu, nghiệp vụ đối soát giao dịch, đội phát triển kiểm tra trạng thái và log; cần ghép bằng chứng. (3) Verification so với đặc tả, validation so với nhu cầu thật. (4) Mã được chạy qua không đồng nghĩa đã kiểm đúng hành vi và tác động. (5) Ưu tiên theo khả năng xảy ra, tác động, tính bắt buộc và mức không chắc chắn của các rủi ro.

---

**Ghi nhớ:** Chất lượng phần mềm là một kết quả được nhìn từ nhiều phía. Người dùng quan tâm **hoàn thành mục tiêu**; nghiệp vụ quan tâm **quy tắc và giá trị**; đội phát triển quan tâm **tính tin cậy và khả năng duy trì**. Kiểm thử tốt biến những kỳ vọng đó thành **tiêu chí quan sát được, bằng chứng kiểm chứng được và quyết định ưu tiên theo rủi ro**.

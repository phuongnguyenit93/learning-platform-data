# Điều kiện đầu vào, đối tượng và môi trường thay đổi theo cấp độ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **cấp độ kiểm thử (test level)**, **cơ sở kiểm thử (test basis)**, **đối tượng kiểm thử (test object)** và **môi trường kiểm thử (test environment)**.
2. Giải thích vì sao điều kiện đầu vào, phạm vi, dữ liệu, công cụ và điểm quan sát thay đổi giữa kiểm thử thành phần, tích hợp, hệ thống và chấp nhận.
3. Chọn đối tượng và môi trường phù hợp với câu hỏi kiểm thử, tránh dùng một môi trường cho mọi mục tiêu.
4. Chuẩn bị dữ liệu, cấu hình, phụ thuộc và điều kiện vào ở từng cấp độ.
5. Xác định giới hạn của test double, môi trường mô phỏng và bằng chứng thu được.
6. Lập kế hoạch kiểm thử theo rủi ro, có truy vết và tiêu chí kết thúc rõ ràng.

## 1. Vì sao cấp độ kiểm thử làm thay đổi cách chuẩn bị?

Một hệ thống bán hàng trực tuyến có thể gồm nhiều phần: tính giá giỏ hàng, áp dụng mã giảm giá, tính phí giao, tạo đơn, trừ tồn kho, thanh toán và gửi thông báo. Một ca kiểm thử tính đúng phép cộng không cần toàn bộ các dịch vụ này. Ngược lại, một ca kiểm tra hành trình mua hàng từ trình duyệt đến lúc nhận xác nhận phải đi qua nhiều thành phần và phụ thuộc.

Nếu dùng môi trường đầy đủ, dữ liệu thật và nhiều dịch vụ cho mọi ca nhỏ, việc chạy kiểm thử sẽ chậm, khó cô lập lỗi và tốn công bảo trì. Nếu chỉ kiểm tra từng hàm riêng lẻ, nhóm có thể bỏ sót lỗi ở giao diện tích hợp, hợp đồng API, cấu hình, giao dịch hoặc hành trình người dùng.

**Cấp độ kiểm thử** giúp xác định phạm vi và mục tiêu của hoạt động kiểm thử. Khi phạm vi thay đổi, những thứ cần chuẩn bị cũng thay đổi:

- **Cơ sở kiểm thử:** tài liệu hoặc thông tin dùng để suy ra điều gì cần kiểm tra.
- **Đối tượng kiểm thử:** thành phần, hệ thống hoặc giao diện được kiểm tra.
- **Điều kiện đầu vào:** trạng thái và điều kiện cần có để bắt đầu.
- **Dữ liệu kiểm thử:** dữ liệu đại diện cho tình huống cần xác minh.
- **Môi trường kiểm thử:** phần cứng, phần mềm, cấu hình, dịch vụ và công cụ để thực thi.
- **Điểm quan sát:** nơi lấy bằng chứng để xác định hành vi thực tế.

~~~mermaid
flowchart TD
    A["Cơ sở kiểm thử: yêu cầu, thiết kế, rủi ro"] --> B["Xác định cấp độ và mục tiêu"]
    B --> C["Chọn đối tượng và phạm vi"]
    C --> D["Xác định điều kiện vào và dữ liệu"]
    D --> E["Chuẩn bị môi trường, công cụ, phụ thuộc"]
    E --> F["Thực thi và thu thập bằng chứng"]
    F --> G["Đối chiếu kết quả, đánh giá rủi ro còn lại"]
~~~

Không có một bộ dữ liệu hay một môi trường duy nhất phù hợp cho mọi cấp độ. Một môi trường cô lập giúp kiểm tra nhanh một hàm; môi trường gần production giúp đánh giá luồng nghiệp vụ và phụ thuộc thực tế hơn. Lựa chọn phải dựa trên điều muốn chứng minh.

## 2. Bốn khái niệm cần phân biệt

### 2.1. Cấp độ kiểm thử (test level)

Cấp độ kiểm thử là một nhóm hoạt động kiểm thử được tổ chức quanh một phạm vi hoặc mục tiêu nhất định trong quá trình phát triển. Những cấp độ thường gặp:

1. **Kiểm thử thành phần (component testing / unit testing):** tập trung vào một thành phần riêng lẻ.
2. **Kiểm thử tích hợp thành phần (component integration testing):** kiểm tra tương tác giữa các thành phần hoặc mô-đun.
3. **Kiểm thử hệ thống (system testing):** đánh giá hệ thống hoàn chỉnh trong phạm vi đã xác định.
4. **Kiểm thử tích hợp hệ thống (system integration testing):** kiểm tra trao đổi giữa hệ thống đang xét và hệ thống/dịch vụ bên ngoài.
5. **Kiểm thử chấp nhận (acceptance testing):** đánh giá hệ thống có đáp ứng nhu cầu và tiêu chí chấp nhận của bên sử dụng hoặc bên có trách nhiệm hay không.

Tên gọi và cách phân chia có thể khác giữa tổ chức. Một số nhóm gộp các cấp độ tích hợp; điều quan trọng là nêu rõ **ranh giới đang kiểm tra** và các thành phần nào nằm ngoài ranh giới.

### 2.2. Cơ sở kiểm thử (test basis)

Cơ sở kiểm thử là nguồn thông tin để xác định hành vi cần kiểm tra và kết quả mong đợi. Ví dụ:

- Yêu cầu nghiệp vụ và user story.
- Tiêu chí chấp nhận.
- Thiết kế kiến trúc, thiết kế thành phần và sơ đồ luồng dữ liệu.
- Hợp đồng API, lược đồ dữ liệu và đặc tả giao thức.
- Quy tắc nghiệp vụ, quy định và tiêu chuẩn liên quan.
- Mã nguồn, cấu hình hoặc tài liệu vận hành khi phù hợp.

Ở cấp độ thành phần, cơ sở kiểm thử có thể là thiết kế hàm, điều kiện đầu vào và hợp đồng của mô-đun. Ở cấp độ hệ thống, cơ sở kiểm thử thường là yêu cầu chức năng, phi chức năng và luồng nghiệp vụ. Ở cấp độ chấp nhận, cơ sở kiểm thử thường gắn với mục tiêu người dùng, quy trình thực tế và tiêu chí do người sở hữu sản phẩm xác nhận.

Nếu cơ sở kiểm thử thiếu hoặc mâu thuẫn, nhóm cần làm rõ trước khi tự đặt expected result. Không lấy đầu ra hiện tại của chương trình làm nguồn duy nhất để quyết định chương trình có đúng hay không.

### 2.3. Đối tượng kiểm thử (test object)

Đối tượng kiểm thử là phần sản phẩm được kiểm tra ở một lần hoặc một hoạt động kiểm thử. Ví dụ:

- Một hàm tính tổng tiền.
- Một mô-đun tính phí giao hàng.
- Sự phối hợp giữa dịch vụ giỏ hàng và dịch vụ khuyến mãi.
- Ứng dụng bán hàng hoàn chỉnh.
- Giao diện giữa ứng dụng bán hàng và cổng thanh toán.
- Quy trình mua hàng của người dùng trong môi trường chấp nhận.

Đối tượng cần có ranh giới rõ. Khi một ca kiểm tra hàm tính phí, việc cổng thanh toán ngừng hoạt động không nên làm ca đó thất bại nếu cổng thanh toán nằm ngoài phạm vi. Khi kiểm tra hành trình mua hàng xuyên hệ thống, cổng thanh toán lại có thể là phụ thuộc thiết yếu.

### 2.4. Môi trường kiểm thử (test environment)

Môi trường kiểm thử là tập hợp phần cứng, phần mềm, cấu hình, dữ liệu, dịch vụ và công cụ cần để thực hiện kiểm thử. Nó có thể bao gồm:

- Hệ điều hành, máy chủ, thiết bị, trình duyệt hoặc nền tảng chạy.
- Cơ sở dữ liệu, hàng đợi, cache và dịch vụ phụ thuộc.
- Phiên bản ứng dụng, API, cấu hình và feature flag.
- Tài khoản, quyền truy cập, dữ liệu và trạng thái ban đầu.
- Công cụ tạo tải, giả lập thời gian, ghi log, trace và thu thập kết quả.
- Mạng, DNS, chứng thư, cổng kết nối và cấu hình bảo mật.

Môi trường không chỉ là một URL như staging. Hai môi trường cùng tên có thể khác phiên bản dịch vụ, dữ liệu, quyền hoặc cấu hình, dẫn tới kết quả khác nhau.

## 3. Tình huống xuyên suốt: kiểm thử luồng thanh toán đơn hàng

Ta dùng một cửa hàng trực tuyến giả định. Các quy tắc dưới đây là dữ kiện minh họa để thiết kế kiểm thử, không phải chính sách chung của mọi cửa hàng.

| Mã | Quy tắc nghiệp vụ |
| --- | --- |
| BR-01 | Tạm tính bằng tổng đơn giá nhân số lượng của từng dòng hàng hợp lệ. |
| BR-02 | Đơn có tạm tính từ 500.000 đồng trở lên được miễn phí giao; dưới ngưỡng chịu phí 30.000 đồng. |
| BR-03 | Tổng tiền bằng tạm tính cộng phí giao. |
| BR-04 | Chỉ tạo đơn thành công khi sản phẩm còn đủ tồn kho tại thời điểm xác nhận giao dịch. |
| BR-05 | Một yêu cầu thanh toán gửi lại với cùng mã nhận diện không tạo đơn hoặc giao dịch thanh toán trùng. |
| BR-06 | Sau khi thanh toán được xác nhận thành công, khách nhận mã đơn và trạng thái thanh toán nhất quán với dữ liệu lưu. |

Hệ thống giả định có các thành phần: giao diện web, dịch vụ giỏ hàng, dịch vụ khuyến mãi, dịch vụ đơn hàng, dịch vụ tồn kho, dịch vụ thanh toán và dịch vụ thông báo.

### 3.1. Ranh giới của từng cấp độ

~~~mermaid
flowchart TB
    subgraph Component["Thành phần"]
      A["Hàm tính tạm tính"]
      B["Hàm tính phí giao"]
    end
    subgraph Integration["Tích hợp thành phần"]
      C["Giỏ hàng"] <--> D["Khuyến mãi"]
      D <--> E["Đơn hàng"]
      E <--> F["Tồn kho"]
    end
    subgraph System["Hệ thống"]
      G["Web + API + dịch vụ nội bộ + dữ liệu"]
    end
    subgraph External["Tích hợp hệ thống"]
      G <--> H["Cổng thanh toán"]
      G <--> I["Dịch vụ thông báo"]
    end
    J["Người mua / nghiệp vụ"] --> K["Kiểm thử chấp nhận toàn hành trình"]
    K --> G
~~~

Sơ đồ chỉ minh họa ranh giới. Trong thực tế, kiến trúc có thể khác; nhóm cần dùng sơ đồ và hợp đồng của hệ thống đang kiểm tra.

## 4. Kiểm thử thành phần: phạm vi nhỏ, điều kiện được cô lập

### 4.1. Mục tiêu và đối tượng

Kiểm thử thành phần đánh giá một đơn vị hoặc thành phần riêng lẻ, thường tập trung vào logic, xử lý dữ liệu, nhánh điều kiện, lỗi đầu vào và các thuộc tính cục bộ.

Ví dụ đối tượng:

- Hàm tính tạm tính của giỏ hàng.
- Hàm tính phí giao theo ngưỡng.
- Bộ kiểm tra số lượng sản phẩm hợp lệ.
- Hàm chuyển đổi trạng thái đơn hàng.

Ở cấp độ này, nhóm có thể dùng mã nguồn, thiết kế hàm, hợp đồng thành phần và quy tắc nghiệp vụ làm cơ sở kiểm thử. Mục tiêu thường không phải chứng minh cả cửa hàng hoạt động, mà xác minh một phần nhỏ đúng với các đầu vào xác định.

### 4.2. Điều kiện đầu vào và dữ liệu

Tiền điều kiện nên đơn giản và được kiểm soát:

- Thành phần có thể được gọi độc lập hoặc qua test harness.
- Cấu hình cần thiết được đặt rõ.
- Dữ liệu đầu vào có giá trị xác định, không phụ thuộc trạng thái của hệ thống dùng chung.
- Các nhánh thành công, thất bại, rỗng, biên và không hợp lệ được xác định.
- Kết quả mong đợi được tính độc lập từ quy tắc.

Ví dụ cho hàm tính phí giao theo BR-02:

| Tạm tính | Kết quả mong đợi |
| ---: | ---: |
| 499.999 đồng | 30.000 đồng |
| 500.000 đồng | 0 đồng |
| 500.001 đồng | 0 đồng |
| 0 đồng | Cần xác định từ hợp đồng đầu vào: giỏ rỗng có được gọi hàm hay phải bị chặn trước đó? |

Giá trị đúng ngưỡng rất quan trọng vì lỗi có thể nằm ở điều kiện so sánh nhỏ hơn hay nhỏ hơn hoặc bằng. Với số tiền, cần xác định đơn vị và cách biểu diễn để tránh sai số số thực. Nếu tiền được lưu bằng số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal có quy ước, test data cần tuân theo hợp đồng đó.

### 4.3. Môi trường và công cụ

Môi trường thành phần thường nhẹ:

- Runtime hoặc môi trường chạy kiểm thử của ngôn ngữ.
- Test framework, assertion và công cụ tạo dữ liệu.
- Mock/stub cho phụ thuộc ngoài phạm vi.
- Bộ đo độ bao phủ hoặc phân tích mã khi cần.
- Không nhất thiết cần trình duyệt, dịch vụ thanh toán thật hay toàn bộ cơ sở dữ liệu.

Ví dụ, hàm tính phí giao có thể nhận một số tiền và trả về phí. Không cần gọi API cổng thanh toán để xác minh phép so sánh ngưỡng.

### 4.4. Giới hạn của kiểm thử thành phần

Một hàm có thể PASS mọi test nhưng hệ thống vẫn sai nếu:

- Dịch vụ gọi hàm truyền nhầm đơn vị tiền.
- API chuyển dữ liệu thiếu hoặc sai kiểu.
- Cấu hình ngưỡng trên môi trường khác với quy tắc.
- Giao dịch tồn kho và tạo đơn không nhất quán.

Vì vậy, kết quả thành phần chỉ hỗ trợ kết luận trong phạm vi thành phần và hợp đồng đã kiểm tra.

## 5. Kiểm thử tích hợp thành phần: kiểm tra giao tiếp giữa các phần

### 5.1. Mục tiêu và đối tượng

Kiểm thử tích hợp thành phần (component integration testing) tập trung vào giao tiếp và tương tác giữa các mô-đun hoặc thành phần bên trong một hệ thống. Các lỗi thường gặp:

- Gọi sai thứ tự hoặc truyền sai tham số.
- Không khớp kiểu dữ liệu, định dạng hoặc schema.
- Xử lý sai mã lỗi hoặc timeout.
- Không đồng bộ trạng thái giữa các thành phần.
- Lỗi giao dịch, retry hoặc xử lý thông điệp lặp.

Ví dụ, dịch vụ đơn hàng gọi dịch vụ tồn kho để giữ hàng. Hàm tính tổng tiền có thể đúng, nhưng nếu đơn hàng được tạo trước khi tồn kho xác nhận, hệ thống có thể lưu đơn cho mặt hàng đã hết.

### 5.2. Cơ sở và điều kiện đầu vào

Cơ sở kiểm thử có thể gồm:

- Thiết kế kiến trúc và sơ đồ phụ thuộc.
- Hợp đồng API nội bộ hoặc message schema.
- Quy tắc trạng thái giữa các thành phần.
- Chính sách timeout, retry, idempotency và xử lý lỗi.
- Các kịch bản tích hợp đã được xác định.

Điều kiện đầu vào cần xác định rõ các thành phần tham gia, phiên bản tương thích, dữ liệu dùng chung, cấu hình kết nối và trạng thái ban đầu. Nếu kiểm tra luồng giỏ hàng → đơn hàng → tồn kho, cần biết dữ liệu sản phẩm, tồn kho và đơn hàng có thể reset hoặc cô lập thế nào.

### 5.3. Môi trường và test double

Môi trường có thể gồm một số thành phần thật và một số phụ thuộc được thay bằng test double:

- **Stub:** trả phản hồi định trước để kiểm tra thành phần gọi.
- **Mock:** mô phỏng phụ thuộc và có thể xác minh cách thành phần được gọi.
- **Fake:** triển khai đơn giản có thể dùng thay thế trong test, ví dụ kho dữ liệu nhẹ trong bộ nhớ.
- **Service virtualization:** mô phỏng một dịch vụ hoặc API để tạo các tình huống phản hồi khác nhau.

Ví dụ, khi kiểm tra dịch vụ đơn hàng xử lý tồn kho, nhóm có thể dùng stub cho tình huống tồn kho đủ, hết hàng, timeout hoặc trả lỗi. Cách này giúp kiểm tra nhánh lỗi có kiểm soát và không phụ thuộc môi trường kho thật.

Nhưng test double chỉ mô phỏng hợp đồng đã lập trình. Nếu stub luôn trả đúng schema nhưng dịch vụ thật trả một trường khác tên, test tích hợp với stub vẫn PASS. Vì vậy, cần có một mức kiểm tra với dịch vụ thật hoặc sandbox/contract phù hợp để xác minh tương thích.

### 5.4. Ví dụ ca kiểm thử tích hợp

| Ca | Trạng thái đầu vào | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| CI-01 | Giỏ có sản phẩm còn đủ hàng | Dịch vụ đơn hàng yêu cầu giữ tồn kho | Tồn kho xác nhận; đơn được tạo theo hợp đồng. |
| CI-02 | Tồn kho không đủ | Gửi yêu cầu tạo đơn | Đơn không ở trạng thái đã xác nhận; trả lý do hết hàng. |
| CI-03 | Dịch vụ tồn kho timeout | Gửi yêu cầu tạo đơn | Xử lý theo chính sách timeout; không báo thành công giả hoặc tạo trạng thái dở dang trái quy tắc. |
| CI-04 | Cùng yêu cầu tạo đơn được gửi lại | Gửi cùng request ID | Không tạo đơn hoặc giữ tồn kho trùng. |

Các kết quả mong đợi phải được xác nhận từ hợp đồng và quy tắc thực tế. Ví dụ, việc giữ tồn kho có được commit trước khi tạo đơn hay không phụ thuộc thiết kế giao dịch; test basis cần nói rõ trạng thái cuối hợp lệ.

## 6. Kiểm thử hệ thống: đánh giá sản phẩm hoàn chỉnh

### 6.1. Mục tiêu và đối tượng

Kiểm thử hệ thống (system testing) đánh giá hệ thống tích hợp hoàn chỉnh so với các yêu cầu đã xác định. Đối tượng có thể gồm giao diện, API, dịch vụ nội bộ, dữ liệu, cấu hình và các thành phần nằm trong ranh giới sản phẩm.

Kiểm thử hệ thống có thể bao gồm:

- Chức năng: luồng mua hàng, đăng nhập, giỏ hàng, thanh toán, hủy đơn.
- Phi chức năng: hiệu năng, khả năng sử dụng, độ tin cậy, bảo mật, khả năng truy cập và tương thích.
- Luồng lỗi: hết hàng, thanh toán thất bại, timeout, retry và khôi phục.
- Quy trình đầu cuối: từ thao tác của người dùng tới trạng thái đơn và thông báo.

Ở cấp độ này, câu hỏi không chỉ là “hàm có đúng không?” mà là “hệ thống hoàn chỉnh có đáp ứng yêu cầu trong điều kiện sử dụng đã xác định không?”.

### 6.2. Điều kiện đầu vào

Ví dụ điều kiện vào cho kiểm thử hệ thống:

- Bản dựng tích hợp đã triển khai đúng phiên bản.
- Các thành phần trong phạm vi có thể khởi động và giao tiếp.
- Cấu hình môi trường phù hợp với kịch bản.
- Dữ liệu sản phẩm, tài khoản, tồn kho và đơn hàng đã chuẩn bị.
- Luồng chính có thể thực hiện ở mức cơ bản.
- Có cách quan sát trạng thái đơn, tồn kho và thanh toán.
- Các lỗi chặn nghiêm trọng của bản dựng đã được xử lý hoặc có quyết định rõ.

Điều kiện vào không có nghĩa mọi chức năng đều phải hoàn hảo. Nó xác định mức sẵn sàng tối thiểu để hoạt động kiểm thử hệ thống có thể tạo ra bằng chứng hữu ích.

### 6.3. Dữ liệu và môi trường

Môi trường hệ thống thường gần với cách sản phẩm được triển khai hơn:

- Giao diện và API được triển khai cùng các dịch vụ nội bộ.
- Cơ sở dữ liệu, cache, hàng đợi và cấu hình thực tế ở mức kiểm thử.
- Tài khoản có các vai trò và trạng thái khác nhau.
- Dữ liệu có nhiều dòng hàng, nhiều trạng thái tồn kho, đơn hàng và phương thức thanh toán.
- Trình duyệt, thiết bị và độ phân giải đại diện cho phạm vi hỗ trợ.
- Log, metric và trace đủ để điều tra các lỗi xuyên thành phần.

Không nên sao chép dữ liệu cá nhân thật vào môi trường kiểm thử nếu không có quy trình được phép. Có thể tạo dữ liệu tổng hợp hoặc dùng dữ liệu đã che định danh phù hợp.

### 6.4. Ví dụ luồng hệ thống đầu cuối

**SYS-01 — Mua một đơn hàng được miễn phí giao**

1. Chuẩn bị tài khoản người mua hợp lệ.
2. Chuẩn bị sản phẩm có tồn kho đủ và giá trị giỏ đạt đúng 500.000 đồng.
3. Mở cửa hàng bằng trình duyệt thuộc phạm vi hỗ trợ.
4. Thêm sản phẩm vào giỏ và đi tới bước thanh toán.
5. Xác minh tạm tính, phí giao và tổng tiền.
6. Hoàn tất thanh toán qua phụ thuộc thử nghiệm phù hợp.
7. Xác minh mã đơn, trạng thái thanh toán, tồn kho và thông báo.

Kết quả mong đợi theo BR-01 đến BR-06: phí giao 0 đồng; tổng tiền đúng 500.000 đồng; đơn được tạo một lần; tồn kho thay đổi theo quy tắc; mã đơn và trạng thái thanh toán nhất quán.

Một lần chạy có thể FAIL dù từng thành phần đã PASS, ví dụ giao diện gửi sai tổng tiền tới API hoặc đơn hàng lưu tổng khác với màn hình. Đây chính là giá trị của kiểm thử hệ thống.

## 7. Kiểm thử tích hợp hệ thống: kiểm tra ranh giới với bên ngoài

### 7.1. Khác gì với tích hợp thành phần?

Hai cấp độ cùng kiểm tra tương tác nhưng ranh giới khác nhau:

| Tiêu chí | Tích hợp thành phần | Tích hợp hệ thống |
| --- | --- | --- |
| Phạm vi | Mô-đun/thành phần bên trong một hệ thống. | Hệ thống đang xét trao đổi với hệ thống hoặc dịch vụ khác. |
| Ví dụ | Giỏ hàng gọi dịch vụ khuyến mãi. | Cửa hàng gọi cổng thanh toán hoặc dịch vụ vận chuyển bên ngoài. |
| Cơ sở | Hợp đồng nội bộ, interface, schema và luồng trạng thái. | API/giao thức, hợp đồng nhà cung cấp, webhook, bảo mật và thỏa thuận tích hợp. |
| Môi trường | Có thể dùng nhiều thành phần thật trong cùng môi trường test. | Thường cần sandbox, mock gateway, credential thử nghiệm hoặc kết nối kiểm soát. |
| Rủi ro nổi bật | Lệch interface, dữ liệu và trạng thái giữa mô-đun. | Lệch giao thức, xác thực, mạng, giới hạn nhà cung cấp, webhook và độ tin cậy bên ngoài. |

Tên gọi có thể thay đổi theo kiến trúc. Nếu một tổ chức có nhiều dịch vụ triển khai độc lập, nhóm cần định nghĩa ranh giới cụ thể để tránh gọi cùng một hoạt động bằng nhiều tên.

### 7.2. Cơ sở và điều kiện đầu vào

Cơ sở kiểm thử có thể gồm:

- Tài liệu API của nhà cung cấp.
- Hợp đồng webhook và cấu trúc sự kiện.
- Quy tắc xác thực, chữ ký, chứng thư và quyền truy cập.
- Chính sách timeout, retry, giới hạn tốc độ và xử lý lỗi.
- Quy trình đối soát hoặc phục hồi khi hai hệ thống không đồng bộ.

Điều kiện đầu vào thường gồm:

- Sandbox hoặc môi trường tích hợp đã được cấp quyền.
- Credential thử nghiệm hợp lệ và không dùng bí mật production.
- Endpoint, DNS, chứng thư và cấu hình mạng phù hợp.
- Dữ liệu thử được nhà cung cấp chấp nhận.
- Cách giả lập hoặc quan sát webhook, callback và phản hồi bất đồng bộ.
- Quy trình reset/đối soát dữ liệu sau thử nghiệm.

### 7.3. Ví dụ với cổng thanh toán

| Tình huống | Hành vi cần xác minh |
| --- | --- |
| Thanh toán được chấp nhận | Cửa hàng nhận đúng mã giao dịch và cập nhật đơn theo hợp đồng. |
| Thanh toán bị từ chối | Đơn không bị đánh dấu đã thanh toán; người dùng nhận trạng thái phù hợp. |
| Nhà cung cấp timeout | Hệ thống không tự kết luận thất bại hoặc thành công khi trạng thái chưa rõ; xử lý truy vấn/đối soát theo hợp đồng. |
| Webhook gửi lặp | Một giao dịch không tạo nhiều cập nhật nghiệp vụ trùng. |
| Chữ ký webhook không hợp lệ | Sự kiện bị từ chối hoặc cách ly theo chính sách bảo mật; không cập nhật đơn thành công. |
| Webhook đến trễ | Trạng thái được xử lý theo quy tắc thời gian và đối soát đã thống nhất. |

Sandbox không phải lúc nào cũng giống production về tải, dữ liệu, độ trễ hoặc toàn bộ hành vi. Kết quả từ sandbox chứng minh tích hợp trong điều kiện sandbox; không tự động chứng minh mọi tình huống production đã được kiểm chứng.

## 8. Kiểm thử chấp nhận: xác nhận hệ thống đáp ứng nhu cầu

### 8.1. Mục tiêu và đối tượng

Kiểm thử chấp nhận (acceptance testing) đánh giá mức độ hệ thống đáp ứng nhu cầu, quy trình và tiêu chí chấp nhận của người dùng hoặc bên có trách nhiệm. Các dạng thường gặp:

- **User acceptance testing (UAT):** người dùng hoặc đại diện nghiệp vụ xác nhận quy trình và mục tiêu sử dụng.
- **Operational acceptance testing:** đánh giá khả năng vận hành, giám sát, sao lưu, khôi phục, hỗ trợ và bảo trì.
- **Contractual/regulatory acceptance:** kiểm tra tiêu chí theo hợp đồng hoặc quy định khi áp dụng.
- **Alpha/beta testing:** đánh giá sản phẩm trong nhóm người dùng giới hạn hoặc môi trường sử dụng thực tế có kiểm soát.

Không phải dự án nào cũng cần mọi dạng. Chọn theo người sử dụng, loại sản phẩm, hợp đồng và rủi ro.

### 8.2. Cơ sở và điều kiện đầu vào

Cơ sở kiểm thử thường gồm:

- Mục tiêu kinh doanh và nhu cầu người dùng.
- Quy trình làm việc thực tế.
- Tiêu chí chấp nhận đã phê duyệt.
- Hợp đồng, chính sách hoặc yêu cầu vận hành.
- Kịch bản sử dụng và dữ liệu đại diện.

Điều kiện đầu vào có thể gồm:

- Hệ thống đã đạt mức ổn định cần thiết qua các cấp độ trước.
- Các luồng nghiệp vụ cốt lõi có thể thực hiện.
- Dữ liệu và tài khoản đại diện đã chuẩn bị.
- Người dùng hoặc đại diện nghiệp vụ có hướng dẫn và quyền cần thiết.
- Môi trường đủ gần với điều kiện dự kiến sử dụng.
- Tiêu chí chấp nhận, quy trình ghi nhận phản hồi và cách xử lý lỗi đã thống nhất.

Kiểm thử chấp nhận không nhất thiết do QA thực hiện một mình. Người dùng nghiệp vụ có thể trực tiếp thực hiện tác vụ; QA hỗ trợ kịch bản, dữ liệu và ghi nhận bằng chứng.

### 8.3. Môi trường và dữ liệu

Môi trường chấp nhận thường gần production về cấu hình, quy trình và tích hợp, nhưng dùng dữ liệu và tài khoản an toàn. Nhóm cần cân nhắc:

- Vai trò và quyền giống với người dùng thật.
- Dữ liệu đại diện cho quy trình thực tế nhưng không lộ thông tin cá nhân.
- Các tích hợp ngoài được dùng ở sandbox hoặc chế độ thử nghiệm phù hợp.
- Thiết bị, trình duyệt và khả năng truy cập thuộc phạm vi người dùng.
- Hướng dẫn hỗ trợ, thông báo, log và quy trình vận hành.

Mục tiêu là kiểm tra khả năng sử dụng và đáp ứng nhu cầu trong bối cảnh gần thực tế. Nếu người dùng phải thao tác theo một quy trình không giống công việc thực tế, kết quả UAT có thể không phản ánh trải nghiệm thật.

### 8.4. Ví dụ tiêu chí chấp nhận

Người mua có thể:

1. Tìm sản phẩm và thêm vào giỏ.
2. Nhìn thấy tạm tính, phí giao và tổng tiền rõ ràng.
3. Hoàn tất thanh toán qua phương thức được hỗ trợ.
4. Nhận mã đơn và biết trạng thái thanh toán.
5. Tra cứu đơn sau khi rời trang và quay lại.

Đại diện nghiệp vụ đánh giá luồng có đáp ứng công việc và chính sách không. Người dùng có thể phản hồi về cách hiểu thông tin và các bước gây nhầm lẫn. Một giao dịch kỹ thuật PASS ở system test chưa tự động có nghĩa người dùng hiểu và chấp nhận quy trình.

## 9. So sánh điều kiện đầu vào, đối tượng và môi trường theo cấp độ

| Cấp độ | Đối tượng chính | Cơ sở kiểm thử tiêu biểu | Điều kiện/dữ liệu đầu vào | Môi trường thường dùng |
| --- | --- | --- | --- | --- |
| Thành phần | Hàm, lớp, mô-đun riêng | Thiết kế, code, hợp đồng thành phần | Giá trị biên, dữ liệu hợp lệ/không hợp lệ, trạng thái cục bộ | Runtime nhẹ, test framework, mock/stub |
| Tích hợp thành phần | Tương tác giữa mô-đun nội bộ | Interface, API nội bộ, schema, luồng trạng thái | Dữ liệu xuyên mô-đun, phản hồi lỗi, timeout, retry | Các thành phần được chọn, service virtualization, DB test |
| Hệ thống | Sản phẩm hoàn chỉnh trong phạm vi | Yêu cầu chức năng/phi chức năng, luồng nghiệp vụ | Tài khoản, sản phẩm, tồn kho và hành trình người dùng | Môi trường triển khai tích hợp, dữ liệu tổng hợp gần thực tế |
| Tích hợp hệ thống | Kết nối với dịch vụ/hệ thống ngoài | API, giao thức, hợp đồng nhà cung cấp, webhook | Credential thử, dữ liệu sandbox, lỗi mạng và sự kiện lặp/trễ | Sandbox, endpoint thử nghiệm, cấu hình mạng/bảo mật |
| Chấp nhận | Quy trình và kết quả người dùng/nghiệp vụ | Nhu cầu, acceptance criteria, quy trình và hợp đồng | Dữ liệu đại diện, tài khoản vai trò thật, kịch bản công việc | Môi trường gần production, người dùng/đại diện nghiệp vụ |

Bảng này là hướng dẫn khái quát. Một cấp độ có thể dùng nhiều môi trường; một môi trường cũng có thể phục vụ nhiều cấp độ nếu ranh giới, dữ liệu và mục tiêu được xác định rõ.

## 10. Điều kiện vào, điều kiện kết thúc và sự phụ thuộc giữa các cấp độ

### 10.1. Điều kiện vào thay đổi theo mục tiêu

Ví dụ:

- **Thành phần:** mã và hợp đồng đã có; test harness chạy được; phụ thuộc ngoài được cô lập.
- **Tích hợp thành phần:** các mô-đun cần tích hợp đã có phiên bản tương thích; endpoint/schema và dữ liệu sẵn sàng.
- **Hệ thống:** bản dựng hoàn chỉnh đã triển khai; luồng cơ bản có thể khởi chạy; dịch vụ và dữ liệu cần thiết sẵn sàng.
- **Tích hợp hệ thống:** sandbox/endpoint, credential thử và hợp đồng tích hợp đã có.
- **Chấp nhận:** hệ thống đủ ổn định; tiêu chí chấp nhận đã được phê duyệt; người dùng và dữ liệu đại diện sẵn sàng.

Nếu một điều kiện quan trọng không đạt, ghi BLOCKED hoặc hoãn hoạt động với lý do. Không hạ thấp tiêu chí vào chỉ để báo rằng đã chạy.

### 10.2. Điều kiện kết thúc cũng không giống nhau

- **Thành phần:** logic và nhánh trong phạm vi đã được kiểm tra; lỗi quan trọng được xử lý hoặc ghi nhận.
- **Tích hợp thành phần:** hợp đồng và trạng thái giữa các mô-đun quan trọng đã được xác minh.
- **Hệ thống:** yêu cầu chức năng và phi chức năng trong phạm vi đã có bằng chứng; rủi ro còn lại được báo cáo.
- **Tích hợp hệ thống:** luồng trao đổi, lỗi, retry, bảo mật và đối soát đã được kiểm tra theo phạm vi.
- **Chấp nhận:** người có thẩm quyền đánh giá tiêu chí và quyết định chấp nhận hoặc ghi nhận rủi ro.

Không nên dùng một tỷ lệ PASS duy nhất làm điều kiện kết thúc cho mọi cấp độ. Một ca rủi ro cao còn FAIL có thể quan trọng hơn nhiều ca ít rủi ro đã PASS.

### 10.3. Các cấp độ không nhất thiết diễn ra thành hàng đợi cứng

Trong mô hình tuần tự, kiểm thử thành phần thường bắt đầu trước tích hợp, rồi đến hệ thống và chấp nhận. Trong phát triển liên tục hoặc kiến trúc nhiều dịch vụ, các hoạt động có thể diễn ra song song:

- Thành phần mới được kiểm thử ngay khi có mã.
- Contract test được chạy khi API thay đổi.
- Kiểm thử hệ thống chạy trên bản dựng tích hợp định kỳ.
- UAT được thực hiện trên một luồng đủ ổn định.

Dù tổ chức song song hay tuần tự, cần bảo đảm phụ thuộc đã sẵn sàng và kết quả có thể liên kết tới đúng phiên bản. Không được lấy kết quả của một thành phần ở build cũ để kết luận hệ thống ở build mới đã được kiểm tra.

## 11. Chọn môi trường theo độ trung thực và khả năng kiểm soát

### 11.1. Môi trường cô lập và môi trường gần thực tế

Môi trường cô lập giúp:

- Chạy nhanh và lặp lại được.
- Kiểm soát dữ liệu, thời gian và lỗi.
- Cô lập nguyên nhân khi một thành phần sai.
- Tránh phụ thuộc vào dịch vụ bên ngoài.

Môi trường gần production giúp:

- Kiểm tra cấu hình, tích hợp và hành vi xuyên hệ thống.
- Phát hiện vấn đề do mạng, quyền, chứng thư, dữ liệu hoặc phân phối tải.
- Đánh giá quy trình người dùng và vận hành thực tế hơn.

Đổi lại, môi trường gần production thường tốn chi phí, khó reset và ít kiểm soát hơn. Nhóm cần phối hợp cả hai loại thay vì cố chọn một loại cho mọi mục tiêu.

### 11.2. Những chiều cần so sánh khi đánh giá môi trường

| Chiều | Câu hỏi |
| --- | --- |
| Phiên bản | Các dịch vụ có đúng build và tương thích không? |
| Cấu hình | Feature flag, giới hạn, múi giờ và biến môi trường có giống điều kiện mục tiêu không? |
| Dữ liệu | Dữ liệu có đại diện và trạng thái ban đầu có thể xác minh không? |
| Tích hợp | Dịch vụ thật, sandbox hay mock? Những khác biệt nào được biết? |
| Bảo mật | Credential, quyền, chứng thư và chính sách truy cập có phù hợp không? |
| Tải và tài nguyên | CPU, bộ nhớ, mạng và giới hạn kết nối có đủ cho mục tiêu thử không? |
| Thời gian | Đồng hồ, múi giờ, lịch tác vụ và timeout có được kiểm soát không? |
| Quan sát | Log, metric, trace và dữ liệu trạng thái có sẵn để điều tra không? |
| Khôi phục | Có thể reset, rollback hoặc dọn dữ liệu sau khi chạy không? |

### 11.3. Ghi nhận khác biệt môi trường

Nếu staging dùng sandbox thanh toán nhưng production dùng nhà cung cấp thật, báo cáo cần ghi rõ. Nếu một ca chạy với mock tồn kho, kết luận chỉ xác nhận hành vi với hợp đồng mock; nhóm vẫn cần một hoạt động phù hợp để xác minh tích hợp với dịch vụ thật hoặc môi trường tương đương.

Không nên gọi hai môi trường là “giống production” chỉ vì cùng phiên bản ứng dụng. Độ trung thực phụ thuộc cấu hình, dữ liệu, topology, quyền, phụ thuộc và cách vận hành.

## 12. Dữ liệu kiểm thử theo cấp độ

### 12.1. Thành phần: dữ liệu nhỏ, chính xác và có tính phân biệt

Dữ liệu thường tập trung vào:

- Giá trị thông thường.
- Giá trị biên và ngay sát biên.
- Giá trị rỗng, thiếu, sai định dạng hoặc ngoài phạm vi.
- Tổ hợp làm đi qua từng nhánh điều kiện.
- Giá trị giúp phát hiện sai kiểu, sai đơn vị và làm tròn.

Ví dụ kiểm tra BR-02 cần có 499.999, 500.000 và 500.001 đồng. Không cần hàng nghìn tài khoản hoặc đơn hàng nếu chỉ kiểm tra một hàm tính phí.

### 12.2. Tích hợp: dữ liệu phải thể hiện quan hệ và trạng thái giữa thành phần

Ví dụ:

- Một sản phẩm có tồn kho đủ và một sản phẩm đã hết.
- Một giỏ có nhiều dòng hàng.
- Mã giảm giá hợp lệ, hết hạn và không áp dụng cho mặt hàng.
- Một request ID được gửi lại.
- Dịch vụ phụ thuộc trả timeout, lỗi hoặc dữ liệu sai schema.

Dữ liệu cần có khóa liên kết rõ để đối chiếu giữa giỏ, đơn, tồn kho và giao dịch.

### 12.3. Hệ thống: dữ liệu đại diện cho hành trình và phân quyền

Ví dụ:

- Tài khoản khách mới, khách cũ, tài khoản bị khóa.
- Giỏ hàng có một hoặc nhiều sản phẩm.
- Đơn ở trạng thái nháp, đã thanh toán, thất bại, hủy hoặc hoàn.
- Tồn kho thấp, đủ và thay đổi trong lúc mua.
- Thiết bị/trình duyệt khác nhau trong phạm vi hỗ trợ.

Nên có chiến lược tạo và dọn dữ liệu để các lần chạy không phụ thuộc vào thứ tự.

### 12.4. Tích hợp hệ thống và chấp nhận: dữ liệu có kiểm soát và an toàn

Ở cấp độ tích hợp ngoài, dữ liệu cần phù hợp sandbox, credential thử nghiệm và giới hạn nhà cung cấp. Ở cấp độ chấp nhận, dữ liệu cần phản ánh quy trình người dùng nhưng tránh lộ thông tin thật. Có thể dùng dữ liệu tổng hợp, dữ liệu giả lập hoặc dữ liệu đã che định danh theo chính sách.

Không dùng thẻ thanh toán, thông tin cá nhân, tài khoản hoặc bí mật production trong test nếu chưa có quy trình cho phép rõ ràng.

## 13. Chọn cấp độ phù hợp với rủi ro và câu hỏi

Trước khi thiết kế một ca, hãy hỏi:

1. Khẳng định nào cần được chứng minh?
2. Thành phần nào nằm trong ranh giới cần kiểm tra?
3. Lỗi có khả năng xuất hiện ở logic cục bộ, giao tiếp, toàn hệ thống hay tích hợp ngoài?
4. Điểm quan sát nào đủ tin cậy?
5. Môi trường tối thiểu nào có thể tái hiện rủi ro?
6. Có cần người dùng/nghiệp vụ tham gia đánh giá không?

Ví dụ:

| Rủi ro/câu hỏi | Cấp độ phù hợp đầu tiên | Bằng chứng bổ sung có thể cần |
| --- | --- | --- |
| Phí giao sai ở đúng ngưỡng | Thành phần | Kiểm tra lại trên UI/system để xác nhận dữ liệu truyền đúng. |
| Giỏ hàng truyền sai tổng sang đơn hàng | Tích hợp thành phần | Kiểm tra luồng hệ thống. |
| Người mua không thể hoàn tất hành trình trên trình duyệt | Hệ thống | UAT để đánh giá quy trình thực tế. |
| Cổng thanh toán gửi webhook lặp | Tích hợp hệ thống | System test để xác minh trạng thái đơn đầu cuối. |
| Quy trình hiển thị khó hiểu với người dùng | Chấp nhận | Quan sát tác vụ và phản hồi người dùng. |

Một rủi ro có thể cần bằng chứng ở nhiều cấp độ. Kiểm thử thành phần tìm lỗi logic nhanh; kiểm thử hệ thống xác minh tích hợp trong phạm vi sản phẩm; kiểm thử chấp nhận xác minh mục tiêu sử dụng. Không nên cố buộc mọi vấn đề vào một cấp độ duy nhất.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dùng toàn bộ môi trường hệ thống cho mọi test nhỏ | Chạy chậm, khó cô lập lỗi và tốn chi phí. | Chọn cấp độ và ranh giới phù hợp với câu hỏi. |
| Chỉ kiểm thử thành phần | Bỏ sót lỗi interface, cấu hình và luồng người dùng. | Bổ sung tích hợp, hệ thống và chấp nhận theo rủi ro. |
| Coi stub là bằng chứng tích hợp thật | Có thể bỏ sót khác biệt schema và hành vi nhà cung cấp. | Kiểm tra hợp đồng và có kiểm thử với sandbox/dịch vụ phù hợp. |
| Gọi staging là giống production mà không kiểm tra cấu hình | Kết luận không phản ánh điều kiện mục tiêu. | So sánh phiên bản, dữ liệu, phụ thuộc, quyền và topology. |
| Dùng dữ liệu dùng chung không reset | Kết quả phụ thuộc thứ tự chạy và gây flaky test. | Cô lập dữ liệu, định danh run và có quy trình dọn dẹp. |
| Lẫn tích hợp thành phần với tích hợp hệ thống | Bỏ sót ranh giới và trách nhiệm của phụ thuộc. | Ghi rõ thành phần nào nằm trong/ngoài đối tượng kiểm thử. |
| Cho rằng acceptance chỉ là chạy lại system test | Bỏ qua nhu cầu, quy trình và khả năng sử dụng. | Để người dùng/nghiệp vụ đánh giá tiêu chí trong bối cảnh thực tế. |
| Dùng một tỷ lệ PASS làm kết luận chất lượng | Che giấu rủi ro cao và khoảng trống chưa kiểm tra. | Báo cáo theo yêu cầu, rủi ro, cấp độ và bằng chứng. |

## 15. Bài tập thực hành

### Bài tập 1 — Chọn cấp độ

Bạn cần kiểm tra điều kiện miễn phí giao khi tạm tính bằng đúng 500.000 đồng. Hãy chọn cấp độ đầu tiên và nêu cơ sở, dữ liệu, môi trường cần chuẩn bị.

**Gợi ý tự đối chiếu:** Kiểm thử thành phần là lựa chọn đầu tiên nếu mục tiêu là xác minh hàm tính phí. Cơ sở là BR-02/hợp đồng hàm; dữ liệu gồm 499.999, 500.000 và 500.001; môi trường là runtime/test framework với phụ thuộc được cô lập. Sau đó có thể kiểm tra tích hợp để xác minh giá trị truyền vào đúng.

### Bài tập 2 — Phân biệt hai loại tích hợp

Giỏ hàng gọi dịch vụ khuyến mãi nội bộ; cửa hàng gọi một cổng thanh toán bên ngoài. Hãy phân loại hai hoạt động và nêu khác biệt về môi trường.

**Gợi ý tự đối chiếu:** Giỏ hàng với khuyến mãi là tích hợp thành phần nếu cả hai là mô-đun bên trong hệ thống đang xét. Cửa hàng với cổng thanh toán là tích hợp hệ thống; thường cần sandbox, credential thử, hợp đồng API/webhook và kiểm tra xác thực, timeout, retry.

### Bài tập 3 — Đánh giá bằng chứng từ stub

Test tích hợp dùng stub cổng thanh toán và tất cả ca đều PASS. Có thể kết luận kết nối nhà cung cấp thật hoạt động đúng không?

**Gợi ý tự đối chiếu:** Không. Kết quả chỉ chứng minh ứng dụng tương tác đúng với stub theo hợp đồng đã mô phỏng. Cần kiểm tra hợp đồng và chạy kiểm thử với sandbox hoặc môi trường tích hợp được cấp phép để xác minh tương thích thực tế.

### Bài tập 4 — Điều kiện vào

Một ca system test yêu cầu kiểm tra mua hàng nhưng dịch vụ tồn kho chưa triển khai bản dựng tương thích. Nên xử lý thế nào?

**Gợi ý tự đối chiếu:** Nếu tồn kho là phụ thuộc thiết yếu của ca, điều kiện vào chưa đạt; ghi BLOCKED hoặc hoãn, nêu phiên bản/phụ thuộc thiếu. Có thể tiếp tục kiểm thử một phần bằng stub nếu mục tiêu và giới hạn được ghi rõ, nhưng không gắn kết quả đó cho system test với dịch vụ thật.

### Bài tập 5 — Đánh giá phạm vi chấp nhận

Tất cả system test về thanh toán đều PASS, nhưng nhân viên nghiệp vụ không thể tra cứu đơn để hỗ trợ khách sau khi giao dịch hoàn tất. Điều này cho thấy khoảng trống ở đâu?

**Gợi ý tự đối chiếu:** Có thể thiếu tiêu chí vận hành và chấp nhận liên quan quy trình hỗ trợ. Cần xác định người dùng nghiệp vụ, quyền truy cập, khả năng tra cứu và dữ liệu cần thiết; bổ sung acceptance/operational acceptance test. PASS ở system test chưa chứng minh quy trình hỗ trợ đã đáp ứng nhu cầu.

## Ghi nhớ để áp dụng

Khi chọn cấp độ kiểm thử, hãy bắt đầu từ câu hỏi cần trả lời rồi xác định **cơ sở kiểm thử, đối tượng, điều kiện đầu vào, dữ liệu, môi trường và điểm quan sát**. Thành phần cần môi trường cô lập và dữ liệu chính xác; tích hợp cần hợp đồng và trạng thái giữa các phần; hệ thống cần luồng hoàn chỉnh; tích hợp hệ thống cần phụ thuộc ngoài; chấp nhận cần bối cảnh và người sử dụng thực tế.

Không có một cấp độ hoặc môi trường nào chứng minh mọi khía cạnh chất lượng. Kết hợp các cấp độ theo rủi ro, ghi rõ giới hạn của test double và môi trường, đồng thời liên kết kết quả với đúng phiên bản sẽ giúp nhóm hiểu điều đã được kiểm chứng và rủi ro còn lại.

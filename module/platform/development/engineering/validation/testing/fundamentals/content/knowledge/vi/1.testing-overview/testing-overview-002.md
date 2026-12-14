# Từ nhu cầu người dùng đến hành vi thực tế của sản phẩm

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một nhu cầu của người dùng chưa đủ để trực tiếp viết test case.
2. Chuyển một nhu cầu thành hành vi kỳ vọng, quy tắc nghiệp vụ, tiêu chí chấp nhận và các điều kiện có thể kiểm thử.
3. Thiết kế ca kiểm thử có dữ liệu đầu vào, kết quả mong đợi và cách quan sát kết quả thực tế.
4. Phân biệt **verification** (sản phẩm có đúng đặc tả hay không) với **validation** (sản phẩm có giải quyết đúng nhu cầu hay không).
5. Dùng bằng chứng kiểm thử để phát hiện sai lệch, ghi nhận defect và chỉ ra phần nhu cầu chưa được bao phủ.

## 1. Vì sao cần một chiếc cầu từ nhu cầu đến kiểm thử?

Người dùng thường diễn đạt điều họ muốn đạt được: “Tôi cần biết chính xác phải trả bao nhiêu trước khi đặt hàng”. Nhóm sản phẩm có thể chuyển nhu cầu ấy thành tính năng hiển thị tạm tính, phí giao hàng và tổng tiền. Lập trình viên triển khai các phép tính; người kiểm thử cần xác định **khi nào hệ thống được coi là làm đúng**.

Nếu bắt đầu bằng việc bấm thử giao diện mà chưa làm rõ kỳ vọng, một màn hình “có vẻ hoạt động” rất dễ được đánh giá là đạt. Nhưng số tiền có thể sai ở mức giá ranh giới, có thể thay đổi khi gửi đơn hoặc không khớp với dữ liệu đơn đã lưu. Ngược lại, một tính năng có thể tuân thủ tài liệu yêu cầu nhưng vẫn không giúp người dùng yên tâm ra quyết định.

Hành trình cần nhìn xuyên suốt:

~~~mermaid
flowchart LR
    A["Nhu cầu và bối cảnh người dùng"] --> B["Kết quả người dùng muốn đạt"]
    B --> C["Yêu cầu và quy tắc rõ ràng"]
    C --> D["Tiêu chí chấp nhận"]
    D --> E["Điều kiện và ca kiểm thử"]
    E --> F["Thực thi trong môi trường xác định"]
    F --> G["Hành vi thực tế và bằng chứng"]
    G --> H{"So với kỳ vọng"}
    H -->|"Khớp"| I["Ghi nhận đạt và mức bao phủ"]
    H -->|"Không khớp"| J["Điều tra, ghi nhận defect"]
    H -->|"Kỳ vọng còn mơ hồ"| K["Làm rõ yêu cầu"]
    J --> C
    K --> C
~~~

Sơ đồ không phải quy trình chỉ diễn ra một chiều. Kết quả kiểm thử có thể chỉ ra cả lỗi trong chương trình **lẫn** lỗ hổng của yêu cầu. Người kiểm thử cần phản hồi sớm, ngay từ lúc quy tắc còn trên tài liệu.

### Những khái niệm dễ bị trộn lẫn

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong quy trình đặt hàng |
| --- | --- | --- |
| **Nhu cầu (user need)** | Người dùng đang cố đạt mục tiêu gì? | Biết số tiền cuối cùng trước khi xác nhận mua. |
| **Yêu cầu (requirement)** | Hệ thống phải cung cấp điều gì? | Hiển thị tạm tính, phí giao và tổng tiền trước nút xác nhận. |
| **Quy tắc nghiệp vụ (business rule)** | Hệ thống phải tính hoặc xử lý theo điều kiện nào? | Miễn phí giao khi tạm tính từ 500.000đ trở lên. |
| **Tiêu chí chấp nhận (acceptance criterion)** | Bằng dấu hiệu quan sát nào có thể đồng ý tính năng đạt? | Với tạm tính 500.000đ, phí giao hiển thị 0đ, tổng tiền 500.000đ. |
| **Điều kiện kiểm thử (test condition)** | Tình huống hoặc quy tắc nào cần được kiểm tra? | Tạm tính đúng bằng ngưỡng miễn phí giao. |
| **Ca kiểm thử (test case)** | Dùng dữ liệu và thao tác gì, mong đợi điều gì? | Cho sản phẩm giá 250.000đ, số lượng 2; kiểm tra phí và tổng tiền. |
| **Kết quả thực tế (actual result)** | Sản phẩm thực sự đã phản hồi ra sao? | Giao diện hiển thị phí giao 30.000đ. |

Một **test case** là công cụ để kiểm tra một điều kiện; **test result** là điều quan sát được khi chạy ca ấy. Không nên coi việc đã viết test case là bằng chứng sản phẩm đã được kiểm thử.

## 2. Tình huống xuyên suốt: tính tổng tiền trước khi đặt hàng

Xét trang thanh toán của một cửa hàng bán hàng vật lý tại Việt Nam. Khách đã đăng nhập, chọn phương thức thanh toán khi nhận hàng (COD), và muốn kiểm tra số tiền phải trả trước khi xác nhận.

**Phạm vi giả định của ví dụ:** Giá tính bằng đồng Việt Nam (VND), là số nguyên; không có thuế, mã giảm giá hoặc phụ phí khác; mọi đơn đang xét dùng một mức phí giao cố định; mỗi dòng giỏ hàng có đơn giá và số lượng nguyên dương. Đây là các giả định để bài tập có một kết quả kỳ vọng duy nhất, không phải quy tắc mặc định của mọi hệ thống thương mại điện tử.

Nhóm sản phẩm thống nhất các quy tắc:

| Mã | Quy tắc có thể kiểm chứng |
| --- | --- |
| R1 | **Tạm tính** bằng tổng của (đơn giá × số lượng) trên mọi dòng hàng hợp lệ. |
| R2 | Nếu tạm tính **từ 500.000đ trở lên**, phí giao hàng bằng **0đ**; nếu dưới 500.000đ, phí giao bằng **30.000đ**. |
| R3 | **Tổng tiền = tạm tính + phí giao**; cả ba giá trị phải xuất hiện ở màn hình xác nhận trước khi tạo đơn. |
| R4 | Khi xác nhận, nếu tất cả sản phẩm còn đủ tồn kho, hệ thống tạo đơn với tổng tiền khớp giá trị đã xác nhận và trả về mã đơn. Nếu thiếu tồn kho, thông báo rõ và **không tạo đơn**. |
| R5 | Khi người dùng nhấn xác nhận liên tiếp trong lúc cùng một lần gửi yêu cầu đang xử lý, hệ thống không tạo đơn trùng lặp. |

Ví dụ này cho thấy chỗ cần hỏi lại trước khi kiểm thử: “500.000đ” được tính **trước hay sau giảm giá**? Phí giao có khác theo khu vực không? Người dùng nhìn thấy tổng tiền trước khi xác nhận hay chỉ sau khi đơn đã tạo? Nếu đặc tả thực tế chưa trả lời, đừng âm thầm tự chọn một cách hiểu và gọi đó là kết quả mong đợi.

### 2.1. Từ câu chuyện người dùng tới tiêu chí chấp nhận

Một cách mô tả bối cảnh:

> **Với vai trò** người mua hàng, **tôi muốn** thấy đầy đủ tạm tính, phí giao và tổng tiền trước khi xác nhận, **để** biết chính xác khoản tiền cần chuẩn bị và tránh đặt nhầm đơn.

Chuyển câu chuyện thành tiêu chí có thể kiểm tra:

**AC1 — Miễn phí giao tại ngưỡng:**

~~~gherkin
Given người mua có giỏ hàng hợp lệ, tạm tính là 500000 VND
And mọi sản phẩm còn đủ tồn kho
When người mua mở màn hình xác nhận đơn
Then hệ thống hiển thị tạm tính 500000 VND
And phí giao hàng 0 VND
And tổng tiền 500000 VND
And đơn hàng chưa được tạo
~~~

**AC2 — Từ chối khi thiếu hàng:**

~~~gherkin
Given giỏ hàng yêu cầu 3 sản phẩm A nhưng tồn kho khả dụng chỉ có 2
When người mua xác nhận đặt hàng
Then hệ thống thông báo không đủ hàng đối với sản phẩm A
And không tạo đơn hàng
~~~

**AC3 — Không tạo đơn trùng:**

~~~gherkin
Given giỏ hàng hợp lệ và chưa có đơn từ lần xác nhận hiện tại
When người mua nhấn xác nhận nhiều lần trước khi nhận phản hồi
Then chỉ có tối đa 1 đơn hàng được tạo cho lần xác nhận đó
And người mua nhận được kết quả tương ứng với đơn hàng ấy
~~~

Đặc tả Given–When–Then không bắt buộc dùng công cụ BDD. Giá trị của cách viết này là buộc nhóm làm rõ **bối cảnh ban đầu**, **hành động kích hoạt** và **điều phải quan sát được**. Một tiêu chí như “hệ thống hoạt động nhanh và ổn định” chưa đủ; cần thêm điều kiện đo, ngưỡng chấp nhận và môi trường áp dụng nếu muốn kiểm tra hiệu năng.

### 2.2. Tách điều kiện kiểm thử và chọn dữ liệu

Không thể thử mọi tổng tiền, mọi số lượng và mọi trạng thái kho. Ta chọn các nhóm đại diện theo quy tắc:

- **Phân hoạch tương đương:** tạm tính hợp lệ dưới 500.000đ và tạm tính từ 500.000đ trở lên.
- **Giá trị biên:** 499.999đ, **500.000đ**, 500.001đ để phân biệt nhánh nhỏ hơn, bằng và lớn hơn.
- **Tổ hợp có ý nghĩa:** nhiều dòng hàng, số lượng lớn hơn 1, tồn kho đủ hoặc thiếu.
- **Trạng thái và thao tác:** mới xem tổng tiền, đã nhấn xác nhận, nhấn lặp trước khi có phản hồi.
- **Dữ liệu không hợp lệ:** giỏ trống, số lượng bằng 0 hoặc âm nếu có thể gửi vào hệ thống qua API.

Bảng thiết kế ca kiểm thử ban đầu:

| ID | Dữ liệu hoặc tình huống | Kết quả mong đợi chính | Quy tắc |
| --- | --- | --- | --- |
| TC-01 | Một dòng hàng, tạm tính 499.999đ; kho đủ | Phí 30.000đ; tổng 529.999đ | R1–R3 |
| TC-02 | Một dòng hàng, tạm tính 500.000đ; kho đủ | Phí 0đ; tổng 500.000đ | R1–R3 |
| TC-03 | Một dòng hàng, tạm tính 500.001đ; kho đủ | Phí 0đ; tổng 500.001đ | R2–R3 |
| TC-04 | Đơn giá 250.000đ × số lượng 2; kho đủ | Tạm tính 500.000đ; phí 0đ; tổng 500.000đ | R1–R3 |
| TC-05 | Đặt 3 sản phẩm A; kho khả dụng 2 | Báo thiếu hàng; không phát sinh đơn | R4 |
| TC-06 | Giỏ hợp lệ; bấm xác nhận lặp trong lúc chờ | Chỉ một đơn được tạo; mã đơn và tổng tiền nhất quán | R4–R5 |
| TC-07 | Thử gửi số lượng 0 hoặc âm qua điểm vào có thể truy cập | Dữ liệu bị từ chối; không phát sinh đơn | R1 và ràng buộc đầu vào |

TC-07 kiểm tra sự chống chịu của hệ thống trước đầu vào sai; nhóm cần xác nhận chi tiết thông báo lỗi và mã phản hồi API trong tài liệu hợp đồng giao diện/API. Không tự suy rằng ứng dụng phải hiện một câu chữ hoặc một HTTP status cụ thể nếu chưa được thống nhất.

Các giá trị biên có ý nghĩa lớn: nếu mã tính phí dùng điều kiện “tạm tính **nhỏ hơn hoặc bằng** 500.000đ thì thu 30.000đ”, TC-01 và TC-03 vẫn đúng, chỉ TC-02 phát hiện sai lệch. Chỉ kiểm thử một “đơn nhỏ” và một “đơn lớn” có thể bỏ sót defect ở đúng ngưỡng.

### 2.3. Một test case đủ để người khác thực thi lại

**TC-02 — Kiểm tra miễn phí giao khi tạm tính đúng 500.000đ**

| Trường | Nội dung |
| --- | --- |
| Mục đích | Xác minh ngưỡng miễn phí giao được áp dụng bao gồm giá trị bằng ngưỡng. |
| Tiền điều kiện | Người dùng thử nghiệm đã đăng nhập; sản phẩm A còn ít nhất 1 đơn vị; giỏ chưa có sản phẩm khác; cấu hình phí giao theo R2. |
| Dữ liệu | Sản phẩm A: giá 500.000đ, số lượng 1; phương thức COD. |
| Các bước | (1) Thêm A vào giỏ; (2) đi tới màn hình xác nhận; (3) đọc tạm tính, phí giao và tổng tiền. |
| Kỳ vọng | Tạm tính 500.000đ; phí 0đ; tổng 500.000đ; **chưa tạo đơn** khi người dùng chưa xác nhận. |
| Điểm quan sát | Màn hình xác nhận; nếu kiểm tra việc chưa tạo đơn thì dùng API hoặc nguồn dữ liệu đơn hàng được cấp quyền. |
| Tiêu chuẩn đạt | Tất cả các kết quả cần kiểm tra khớp kỳ vọng; không có bất thường ảnh hưởng điều kiện này. |

Nếu mở rộng ca này để kiểm tra R4, thêm bước “xác nhận một lần”, rồi kiểm tra mã đơn, tổng tiền trong chi tiết đơn và dữ liệu lưu. **Không** dùng cùng một kết quả “màn hình hiển thị 500.000đ” để kết luận rằng backend đã lưu 500.000đ: đó là hai điểm quan sát khác nhau.

### 2.4. Cần một nguồn xác định kết quả đúng (test oracle)

**Test oracle** là nguồn hoặc nguyên tắc để xác định hành vi nào được coi là đúng: quy tắc đã được phê duyệt, tiêu chí chấp nhận, hợp đồng API, bảng tính đối soát độc lập, hoặc lời xác nhận của người có trách nhiệm về nghiệp vụ. Trong ví dụ, R1–R3 đóng vai trò oracle cho phép tính.

Với TC-01, người kiểm thử có thể tự tính: 499.999 + 30.000 = **529.999đ**. Nếu lấy ngay giá trị tổng tiền do ứng dụng xuất ra làm “kỳ vọng” thì kiểm thử không còn khả năng phát hiện tính sai. Cũng cần tránh viết chương trình tính kỳ vọng bằng đúng đoạn mã hoặc cùng hàm đang được kiểm thử, vì hai bên có thể cùng mắc một lỗi.

Với yêu cầu mang tính cảm nhận như “quy trình đặt hàng dễ hiểu”, oracle không thể chỉ là một con số. Cần thêm quan sát người dùng thực hiện tác vụ, mức độ hiểu thông tin hoặc tiêu chí khả dụng đã được thống nhất.

## 3. Từ thực thi đến hành vi thực tế: điều gì được quan sát?

Mỗi lần chạy có ít nhất bốn yếu tố: **đầu vào và trạng thái ban đầu**, **môi trường/phiên bản**, **kết quả mong đợi**, và **kết quả thực tế có bằng chứng**.

Ví dụ nhật ký thực thi TC-02:

| Trường | Giá trị minh họa |
| --- | --- |
| Phiên bản/môi trường | Bản kiểm thử 1.8.3, môi trường staging, trình duyệt Chrome |
| Đầu vào | Giá 500.000đ × 1, kho đủ, COD |
| Mong đợi | Phí 0đ; tổng 500.000đ |
| Thực tế giả định | Phí 30.000đ; tổng 530.000đ |
| Kết luận | **FAIL** cho TC-02; cần ghi nhận và điều tra defect |
| Bằng chứng | Ảnh màn hình vùng tổng tiền, dữ liệu giỏ và thời điểm chạy; thông tin request/response nếu có quyền truy cập |

Đây là **kết quả minh họa** cho bài học, không phải lỗi đã được ghi nhận trên một sản phẩm thật.

Một số trạng thái thường dùng khi báo cáo:

- **PASS:** Kết quả quan sát được khớp toàn bộ điều kiện cần kiểm tra.
- **FAIL:** Có sai lệch so với kỳ vọng đã xác định; cần ghi nhận bằng chứng và điều tra.
- **BLOCKED:** Không thể thực thi hoặc kết luận vì thiếu môi trường, dữ liệu, quyền truy cập hay phụ thuộc cần thiết.
- **NOT RUN:** Chưa thực thi; không được tính là đã kiểm chứng.

Không nên đánh đồng “đã bấm qua các bước” với “PASS”. Nếu môi trường trả về lỗi không liên quan khiến không đến được màn hình tổng tiền, đó có thể là **BLOCKED** đối với TC-02; đồng thời lỗi cản trở này vẫn cần được ghi nhận cho nhóm phù hợp.

### 3.1. Cùng một hành vi có nhiều lớp quan sát

Đối với trường hợp tạo đơn, các tín hiệu có thể khác nhau:

| Lớp quan sát | Ta biết được gì? | Điều chưa thể suy ra |
| --- | --- | --- |
| Giao diện (UI) | Người mua nhìn thấy tổng tiền, thông báo và mã đơn. | Chưa chứng minh giá trị lưu trong hệ thống đúng. |
| API | Yêu cầu và phản hồi, mã trạng thái, dữ liệu đơn trả về. | Chưa chắc dữ liệu đã được lưu bền vững hoặc UI hiển thị đúng. |
| Kho dữ liệu/đơn hàng | Số đơn được tạo, tổng tiền và trạng thái đơn đã lưu. | Chưa đảm bảo người dùng đã nhận thông tin dễ hiểu. |
| Quan sát người dùng | Người dùng có nhận ra và hiểu số tiền cần trả không. | Chưa chứng minh mọi nhánh quy tắc được xử lý chính xác. |

Cần chọn điểm quan sát tương ứng với khẳng định muốn đưa ra. Chẳng hạn, để chứng minh R5 “không tạo đơn trùng”, chỉ kiểm tra nút bị vô hiệu hóa trên giao diện là chưa đủ; cần quan sát số đơn được tạo hoặc cơ chế xác nhận tương đương ở API/tầng lưu trữ.

### 3.2. Error, defect và failure nằm ở đâu?

Ba thuật ngữ mô tả các mắt xích khác nhau:

1. **Error (sai sót của con người):** Người phát triển hiểu hoặc viết nhầm rằng giá trị đúng **500.000đ** vẫn phải chịu phí giao.
2. **Defect (khiếm khuyết trong tạo phẩm):** Điều kiện trong mã hoặc cấu hình tính phí dùng ngưỡng sai, ví dụ thu 30.000đ khi tạm tính *nhỏ hơn hoặc bằng* 500.000đ.
3. **Failure (biểu hiện sai khi vận hành):** Khi TC-02 được thực thi, người mua thực sự nhìn thấy tổng 530.000đ thay vì 500.000đ.

Một defect có thể tồn tại mà chưa tạo failure trong các lần thử đã chạy; một failure cũng có thể bắt nguồn từ cấu hình, dữ liệu hay hệ thống phụ thuộc, không nhất thiết từ chính đoạn mã đang nhìn thấy. Báo cáo cần phân biệt **điều đã quan sát** và **nguyên nhân đang giả định**.

### 3.3. Ghi nhận defect có thể tái hiện

Ví dụ báo cáo dựa trên kết quả giả định ở trên:

> **Tiêu đề:** [Checkout] Tạm tính đúng 500.000đ vẫn bị thu phí giao 30.000đ  
> **Môi trường:** Staging, bản kiểm thử 1.8.3, Chrome; cấu hình miễn phí giao từ 500.000đ  
> **Tiền điều kiện:** Đăng nhập; giỏ trống; sản phẩm A giá 500.000đ còn hàng  
> **Bước tái hiện:** (1) Thêm 1 sản phẩm A; (2) mở màn hình xác nhận đơn  
> **Mong đợi:** Tạm tính 500.000đ, phí giao 0đ, tổng 500.000đ  
> **Thực tế:** Tạm tính 500.000đ, phí giao 30.000đ, tổng 530.000đ  
> **Bằng chứng:** Ảnh màn hình, thời điểm, dữ liệu đầu vào và thông tin request liên quan  
> **Liên kết truy vết:** R2, AC1, TC-02

**Severity** mô tả mức độ ảnh hưởng của lỗi; **priority** mô tả mức độ cấp thiết trong kế hoạch xử lý. Việc xếp mức cụ thể phụ thuộc doanh nghiệp, tần suất gặp, số người bị ảnh hưởng và nguy cơ đặt sai đơn. Không gán nguyên nhân “lỗi dấu bằng trong mã” vào báo cáo như một sự thật trước khi điều tra.

## 4. Verification và validation: hai câu hỏi bổ sung nhau

**Verification — “Chúng ta có xây đúng theo quy định không?”**

- Đối chiếu công thức, điều kiện miễn phí giao và hành vi tạo đơn với R1–R5.
- Kiểm tra tài liệu, tiêu chí chấp nhận, bài test ở từng tầng và các kết quả đo được.
- Ví dụ: với tạm tính 500.000đ, hệ thống hiển thị phí giao 0đ như R2 yêu cầu.

**Validation — “Thứ được xây có thực sự giúp người mua hoàn thành mục tiêu không?”**

- Xem quy trình có làm người dùng hiểu rõ số tiền phải trả và tự tin xác nhận hay không.
- Quan sát người dùng trong bối cảnh gần thực tế, đánh giá nội dung hiển thị, thứ tự thông tin và thao tác.
- Ví dụ: phép tính đúng nhưng phí giao chỉ xuất hiện trong một vùng ẩn khó thấy; người mua có thể vẫn đặt hàng mà không nhận ra tổng tiền.

Một sản phẩm có thể **đạt verification nhưng kém validation**. Chiều ngược lại cũng có thể xảy ra: người dùng thử một đơn hàng thấy “ổn”, song hệ thống vẫn xử lý sai tại ngưỡng 500.000đ. Hai góc nhìn cần được kết hợp, không thay thế nhau.

## 5. Chọn cấp độ và loại kiểm thử theo câu hỏi cần trả lời

Thay vì mặc định rằng mọi điều kiện phải kiểm tra bằng thao tác trên giao diện, hãy chọn điểm kiểm tra tạo ra bằng chứng rõ nhất với chi phí hợp lý.

| Câu hỏi | Cấp độ/loại kiểm thử phù hợp | Ví dụ |
| --- | --- | --- |
| Hàm tính phí có đúng ở 499.999đ, 500.000đ, 500.001đ? | **Unit test**, kiểm thử chức năng, giá trị biên | Kiểm tra đầu ra của hàm phí giao với dữ liệu cố định. |
| Khi đặt đơn, dịch vụ thanh toán/đơn hàng có dùng đúng tổng tiền? | **Integration test**, kiểm tra hợp đồng và luồng dữ liệu | Gửi yêu cầu tạo đơn, đối chiếu API và dữ liệu lưu. |
| Người mua nhìn thấy gì từ giỏ đến màn hình xác nhận? | **System/end-to-end test** | Thực hiện luồng mua và đối chiếu số tiền qua các màn hình. |
| Quy trình có giúp người mua hiểu khoản tiền cần trả? | **Acceptance test**, quan sát tác vụ/người dùng | Người dùng thử tìm tổng tiền và giải thích số tiền đó. |
| Khi sửa công thức phí, các nhánh cũ còn hoạt động đúng? | **Regression test** | Chạy lại các ca rủi ro cao sau thay đổi. |
| Ở mạng chậm, nhấn lặp có tạo hai đơn không? | Kiểm thử trạng thái, tích hợp và độ tin cậy | Gây độ trễ có kiểm soát; xác minh số đơn và kết quả phản hồi. |

**Kiểm thử thủ công** hữu ích khi khám phá hành vi khó dự đoán, nội dung hiển thị và cách người dùng hiểu thông tin. **Kiểm thử tự động** hữu ích khi một quy tắc ổn định phải được lặp lại nhiều lần, nhất là kiểm tra ngưỡng và số liệu. Tự động hóa TC-01–TC-04 ở tầng hàm/API thường nhanh và dễ chẩn đoán hơn việc lặp toàn bộ bằng trình duyệt; vẫn nên duy trì một số kiểm tra luồng xuyên suốt để phát hiện lỗi nối giữa các thành phần.

Ngoài chức năng, nhu cầu người dùng có thể kéo theo các yêu cầu **phi chức năng** như thời gian phản hồi, khả năng truy cập bằng bàn phím, hiển thị trên màn hình nhỏ và an toàn dữ liệu. Chỉ đặt tiêu chuẩn PASS khi đã có giới hạn chấp nhận cụ thể; đừng tự suy rằng “nhanh” tương đương một mốc thời gian do người kiểm thử tự chọn.

## 6. Dữ liệu, môi trường và khả năng lặp lại

Một failure chỉ có ích để chẩn đoán khi người khác có thể tái hiện đủ gần điều kiện ban đầu:

1. **Dữ liệu:** sản phẩm, đơn giá, số lượng, tồn kho, tài khoản thử nghiệm, trạng thái giỏ và các đơn đã tồn tại. Với TC-06 cần xác định thế nào là “cùng một lần xác nhận”.
2. **Cấu hình:** ngưỡng 500.000đ, mức phí 30.000đ, phương thức COD, tính năng đang bật/tắt, múi giờ hoặc khu vực khi chúng ảnh hưởng quy tắc.
3. **Phiên bản:** bản dựng ứng dụng, phiên bản API, trình duyệt/thiết bị và môi trường (local, test, staging).
4. **Trạng thái hệ thống:** kho dữ liệu thử nghiệm, cache, hàng đợi xử lý đơn, dịch vụ giả lập hay dịch vụ tích hợp thật.
5. **Cô lập và dọn dẹp:** đặt lại dữ liệu trước mỗi lần thử để TC-02 không phụ thuộc vào một giỏ hoặc đơn của lần chạy trước.

Môi trường thử nghiệm không nhất thiết giống hệt production, nhưng khác biệt ảnh hưởng kết quả phải được ghi rõ. Tránh chạy thử tạo đơn thực hoặc sử dụng dữ liệu cá nhân thật khi không có quy trình cho phép. Với hệ thống xử lý bất đồng bộ, cần thống nhất thời điểm/điều kiện kết thúc để kiểm tra số đơn; đọc dữ liệu quá sớm có thể gây kết luận sai.

## 7. Truy vết nhu cầu và đánh giá bao phủ theo rủi ro

Một danh sách nhiều test case chưa chứng minh nhu cầu người dùng đã được kiểm tra đầy đủ. Cần **truy vết** từ mục tiêu tới bằng chứng và nhìn cả những điều chưa được thực thi.

| Nhu cầu/rủi ro | Quy tắc/tiêu chí | Ca kiểm thử | Bằng chứng cần có |
| --- | --- | --- | --- |
| Biết đúng tổng tiền trước khi mua | R1–R3, AC1 | TC-01–TC-04 | Ba giá trị trên màn hình và số học đối chiếu. |
| Không đặt được hàng không đủ tồn kho | R4, AC2 | TC-05 | Thông báo lỗi và xác nhận không có đơn được tạo. |
| Không phát sinh đơn trùng do thao tác lặp | R5, AC3 | TC-06 | Kết quả API và số bản ghi đơn tương ứng. |
| Không chấp nhận số lượng bất hợp lệ | R1, ràng buộc đầu vào | TC-07 | Phản hồi từ chối, không tạo đơn. |
| Người dùng hiểu rõ chi phí | Nhu cầu ban đầu | Kiểm tra chấp nhận/quan sát người dùng | Người dùng xác định đúng số tiền và giải thích phí giao. |

Đánh giá bao phủ nên hỏi: Quy tắc quan trọng nào chưa có ca? Ca nào mới được viết nhưng chưa chạy? Nhánh nào chỉ kiểm tra UI mà chưa kiểm tra trạng thái đơn? Các tình huống mạng chậm hoặc dữ liệu thay đổi giữa lúc xem và xác nhận đã được xem xét chưa?

**Ưu tiên theo rủi ro** thường dựa trên cả khả năng xảy ra và mức tác động. Tính sai tiền hoặc tạo đơn trùng có tác động tài chính trực tiếp nên cần tập trung sớm. Một lỗi căn chỉnh nhỏ ở phần mô tả giao hàng có thể ít cấp thiết hơn, nhưng vẫn cần cân nhắc khả năng làm người dùng hiểu sai. Không có một tỷ lệ “100% số test case đã chạy” nào tự động chứng minh toàn bộ chất lượng: con số đó không phản ánh những tình huống chưa được nghĩ tới.

## 8. Những lỗi tư duy thường gặp khi nối nhu cầu với kiểm thử

| Cách làm dễ dẫn tới bỏ sót | Cách cải thiện |
| --- | --- |
| Chỉ kiểm tra “nhấn nút có phản hồi” | Nêu rõ tác động nghiệp vụ: tổng tiền, đơn đã tạo hay chưa, trạng thái sau thao tác. |
| Chỉ chọn dữ liệu thuận lợi | Thêm phân hoạch hợp lệ/không hợp lệ, giá trị biên và thay đổi trạng thái có rủi ro. |
| Coi mô tả mơ hồ là tiêu chí PASS | Trao đổi để có quy tắc, ví dụ và dấu hiệu quan sát rõ ràng. |
| Lấy kết quả ứng dụng làm kỳ vọng | Tính độc lập từ yêu cầu/tiêu chí chấp nhận và kiểm tra nguồn oracle. |
| Thấy UI đúng thì suy ra toàn bộ hệ thống đúng | Chọn thêm điểm quan sát API/dữ liệu khi kết luận liên quan đến backend. |
| Đếm số ca kiểm thử mà không xét nhu cầu | Lập bảng truy vết, đánh giá rủi ro và chỉ rõ khoảng trống bao phủ. |
| Quy ngay mọi failure cho lập trình viên | Ghi nhận bằng chứng, tái hiện, xác minh yêu cầu, môi trường và dữ liệu trước khi kết luận nguyên nhân. |

## 9. Bài tập thực hành

**Bài tập 1 — Làm rõ yêu cầu.** Nhóm sản phẩm bổ sung câu: “Khách được miễn phí giao với đơn hàng đủ lớn”. Hãy chỉ ra ít nhất ba điều cần làm rõ để có thể kiểm thử và viết một tiêu chí chấp nhận cho giá trị tại ngưỡng.

**Gợi ý tự đối chiếu:** Cần biết ngưỡng cụ thể, “giá trị đơn” là tạm tính hay tổng sau giảm, khu vực/phương thức giao hàng được áp dụng. Khi đã thống nhất “tạm tính từ 500.000đ, áp dụng toàn quốc”, tiêu chí: với giỏ hợp lệ có tạm tính đúng 500.000đ, mở màn hình xác nhận phải hiển thị phí giao 0đ.

**Bài tập 2 — Thiết kế dữ liệu.** Với R2, hãy viết ba ca thể hiện hai nhóm tương đương và điểm biên; tính tổng tiền khi tạm tính lần lượt là 499.999đ, 500.000đ và 500.001đ.

**Đáp án đối chiếu:** Tổng tiền tương ứng **529.999đ**, **500.000đ**, **500.001đ**. Ca ở 500.000đ đặc biệt quan trọng vì phân biệt điều kiện “từ ngưỡng trở lên” với “lớn hơn ngưỡng”.

**Bài tập 3 — Đánh giá bằng chứng.** Sau khi chạy TC-06, màn hình hiển thị một mã đơn duy nhất. Có thể kết luận R5 đạt chưa? Cần quan sát thêm điều gì?

**Gợi ý tự đối chiếu:** Chưa đủ. Giao diện có thể chỉ hiển thị một mã trong khi backend đã ghi nhiều đơn. Cần kiểm tra số lần tạo đơn thực tế qua API hoặc dữ liệu đơn hàng, và liên hệ những bản ghi đó với cùng một lần xác nhận.

## Ghi nhớ để áp dụng

Một chuỗi kiểm thử có thể giải thích được luôn trả lời được: **Người dùng cần gì? → Quy tắc nào đại diện cho nhu cầu? → Dùng tình huống nào để kiểm tra? → Mong đợi điều gì? → Thực tế ra sao? → Bằng chứng nào hỗ trợ kết luận?**

Khi từng mắt xích rõ ràng, người kiểm thử vừa phát hiện được sai lệch kỹ thuật vừa hỗ trợ nhóm sản phẩm hiểu liệu tính năng có thực sự phục vụ mục tiêu của người dùng. Đây là nền tảng để thiết kế test case, chọn cấp độ kiểm thử, báo lỗi và ưu tiên mức bao phủ theo rủi ro ở các bài tiếp theo.

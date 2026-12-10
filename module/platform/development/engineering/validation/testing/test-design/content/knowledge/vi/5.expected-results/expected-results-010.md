# Phân biệt oracle yếu, oracle sai và hành vi chưa được đặc tả

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case chỉ đáng tin khi có thể xác định kết quả thực tế có đáp ứng yêu cầu hay không. Test oracle (nguồn hoặc phương pháp xác định kết quả đúng) giữ vai trò quyết định đó. Tuy nhiên, không phải oracle nào cũng đủ mạnh, chính xác hoặc có căn cứ. Một test có thể chạy xanh dù sản phẩm trả về dữ liệu sai; một test có thể báo lỗi dù sản phẩm đang làm đúng; hoặc nhóm có thể chưa có căn cứ để kết luận vì hành vi chưa được đặc tả.

Ba tình huống này cần được phân biệt:

- **Oracle yếu:** có expected result nhưng tiêu chí quá rộng hoặc không đủ khả năng phát hiện lỗi.
- **Oracle sai:** expected result hoặc phương pháp đánh giá mâu thuẫn với yêu cầu, quy tắc hay dữ liệu chuẩn có thẩm quyền.
- **Hành vi chưa được đặc tả:** yêu cầu chưa xác định đủ kết quả để đưa ra một expected result có căn cứ.

Nếu chẩn đoán nhầm, nhóm có thể sửa sản phẩm đúng thành sai, giữ lại lỗi nghiêm trọng vì test vẫn xanh, hoặc tự biến giả định của người viết test thành quy tắc nghiệp vụ. Bài học này hướng dẫn cách nhận diện từng loại, tìm nguồn xác minh và chuyển chúng thành hành động kiểm thử có thể truy vết.

## 1. Test oracle là gì và cần bảo đảm điều gì?

**Test oracle** là nguồn thông tin hoặc phương pháp dùng để xác định đầu ra, trạng thái hay tác động của hệ thống có đúng hay không. Oracle có thể là:

- Quy tắc nghiệp vụ hoặc công thức đã được phê duyệt.
- Yêu cầu chức năng và phi chức năng.
- Hợp đồng API, schema sự kiện hoặc tiêu chuẩn tích hợp.
- Mô hình trạng thái, bảng quyết định hoặc bất biến nghiệp vụ.
- Bộ dữ liệu tham chiếu đã được xác nhận.
- Một triển khai tham chiếu độc lập hoặc kết quả từ hệ thống khác đã được chứng minh phù hợp.
- Quan hệ giữa nhiều lần chạy, chẳng hạn tính chất metamorphic.
- Tiêu chí đánh giá do chuyên gia hoặc người dùng có trách nhiệm thống nhất.

Một oracle hữu ích cần có bốn thuộc tính:

1. **Có thẩm quyền:** expected result xuất phát từ nguồn được phép quyết định hành vi.
2. **Đúng:** quy tắc, dữ liệu và phép tính phản ánh chính xác yêu cầu.
3. **Đủ sức phân biệt:** tiêu chí có thể phát hiện các sai lệch quan trọng, không chỉ xác nhận rằng hệ thống có phản hồi.
4. **Có thể quan sát và lặp lại:** người khác có thể thu thập bằng chứng và đánh giá kết quả theo cùng tiêu chí.

Tính đúng và độ mạnh là hai câu hỏi khác nhau. Một oracle có thể đúng nhưng yếu: “phản hồi có trường total” là đúng về mặt cấu trúc, nhưng không chứng minh tổng tiền được tính đúng. Một oracle cũng có thể rất chặt nhưng sai: so sánh tổng tiền với một con số cố định được tính theo công thức sai vẫn sẽ từ chối kết quả hợp lệ.

## 2. Nhận diện oracle yếu

Oracle yếu có expected result, nhưng expected result không đủ cụ thể hoặc không đủ phân biệt giữa hành vi đúng và hành vi sai. Test thường vẫn chạy, có thể báo PASS, nhưng không phát hiện được lỗi thuộc phạm vi cần kiểm tra.

### Dấu hiệu thường gặp

- Chỉ kiểm tra phản hồi không rỗng hoặc có mã thành công.
- Chỉ xác minh một trường tồn tại mà không kiểm tra giá trị, kiểu dữ liệu hoặc quan hệ giữa các trường.
- Chỉ kiểm tra đối tượng đã được tạo mà không kiểm tra nội dung và trạng thái.
- Chỉ kiểm tra số lượng phần tử mà không kiểm tra phần tử nào được trả về.
- Chỉ kiểm tra một thông báo chung như “thành công” mà không kiểm tra tác động nghiệp vụ.
- Chấp nhận một khoảng giá trị rộng hơn giới hạn đã quy định.
- Kiểm tra trạng thái cuối nhưng bỏ qua tác dụng phụ trùng hoặc sai đối tượng.
- Dùng assertion không liên quan trực tiếp đến mục tiêu của test.

### Ví dụ: kiểm tra tổng tiền

Yêu cầu quy định tổng tiền của đơn bằng tổng giá trị các dòng hàng sau khi áp dụng giảm giá đã xác nhận. Test chỉ viết:

~~~text
assert response.total exists
assert response.total > 0
~~~

Oracle này yếu. Nếu ứng dụng trả về 1, 999999 hoặc một tổng tiền sai nhưng vẫn lớn hơn 0, test vẫn PASS.

Một oracle mạnh hơn cần tính expected total độc lập theo quy tắc nghiệp vụ, sau đó so sánh với giá trị thực tế theo độ chính xác và quy tắc làm tròn được quy định. Test cũng nên kiểm tra đơn vị tiền tệ và các trường liên quan nếu hợp đồng yêu cầu.

### Ví dụ: kiểm tra tạo đơn

Oracle yếu:

~~~text
assert createOrderResponse.status is success
~~~

Tiêu chí này chỉ chứng minh phản hồi được xem là thành công theo cách test đang hiểu. Nó không chứng minh:

- Mã đơn có thể tra cứu được.
- Đơn gắn với đúng người dùng.
- Các dòng hàng và số lượng đúng.
- Trạng thái ban đầu đúng.
- Hàng được giữ đúng một lần.
- Không có đơn trùng khi client thử lại.

Hãy bổ sung các assertion tương ứng với yêu cầu và mục tiêu của test. Không cần kiểm tra mọi chi tiết trong mọi test; cần bảo đảm tập test bao phủ được các hành vi và rủi ro quan trọng.

### Cách khắc phục oracle yếu

1. Xác định lỗi cụ thể mà test cần phát hiện.
2. Hỏi assertion hiện tại có thể vẫn PASS khi lỗi đó xảy ra không.
3. Bổ sung giá trị, điều kiện, quan hệ hoặc bất biến cần kiểm tra.
4. Kiểm tra cả trạng thái và tác dụng phụ quan trọng nếu thuộc phạm vi.
5. Chọn điểm quan sát đủ tin cậy và tránh phụ thuộc vào chi tiết nội bộ không liên quan.
6. Thử đưa một kết quả sai có chủ đích vào dữ liệu kiểm tra hoặc dùng mutation phù hợp để xem test có phát hiện được không.

Một cách đánh giá nhanh là đặt câu hỏi: **Nếu sản phẩm trả về một kết quả sai nhưng vẫn thỏa assertion hiện tại, test có báo lỗi không?** Nếu câu trả lời là không, oracle có thể quá yếu đối với mục tiêu đó.

## 3. Nhận diện oracle sai

Oracle sai xảy ra khi expected result, dữ liệu chuẩn hoặc cách tính kết quả không đúng với nguồn có thẩm quyền. Khi đó, test có thể:

- Báo FAIL dù sản phẩm đáp ứng đúng yêu cầu.
- Báo PASS vì expected result và sản phẩm cùng dùng một giả định sai.
- Tạo yêu cầu sửa sản phẩm theo một quy tắc chưa được phê duyệt.

### Nguồn gốc thường gặp

- Đọc sai yêu cầu hoặc bỏ qua một điều kiện.
- Dùng công thức tính toán sai thứ tự.
- Tự đặt giá trị biên hoặc quy tắc làm tròn.
- Dùng dữ liệu tham chiếu cũ hoặc chưa được xác nhận.
- Nhầm múi giờ, đơn vị đo hoặc độ chính xác.
- Lấy đầu ra của chính logic đang kiểm tra làm expected result.
- Dùng hành vi của bản triển khai hiện tại như một quy tắc nghiệp vụ.
- Không cập nhật expected result khi yêu cầu đã thay đổi.

### Ví dụ: thứ tự tính giảm giá và thuế

Giả sử quy tắc đã được phê duyệt quy định giảm giá trước rồi mới tính thuế trên giá trị sau giảm. Nếu test tính thuế trên giá ban đầu rồi mới trừ giảm giá, expected total sẽ sai. Khi sản phẩm làm đúng quy tắc, test lại báo FAIL.

Để chẩn đoán, cần:

1. Tìm nguồn quy định thứ tự áp dụng giảm giá và thuế.
2. Tính lại expected result độc lập bằng dữ liệu cụ thể.
3. So sánh với kết quả thực tế và xác định sai lệch nằm ở test hay sản phẩm.
4. Cập nhật oracle và ghi lại nguồn, phiên bản quy tắc cùng phép tính.

### Ví dụ: múi giờ và thời hạn

Yêu cầu quy định thời điểm hết hạn được tính theo UTC. Test chuyển timestamp sang múi giờ máy chạy test rồi so sánh trực tiếp với một chuỗi thời gian không có múi giờ. Kết quả có thể lệch giờ và tạo FAIL giả.

Oracle đúng phải xác định:

- Mốc thời gian nguồn và múi giờ.
- Quy tắc chuyển đổi.
- Độ chính xác được cam kết.
- Cách xử lý thời điểm biên.

Không sửa sản phẩm chỉ để khớp một expected result đang dùng sai múi giờ.

### Ví dụ: oracle dùng cùng logic với sản phẩm

Giả sử test lấy expected total bằng cách gọi lại chính hàm calculateTotal() của ứng dụng, rồi so sánh với response.total. Nếu hàm tính sai, hai giá trị vẫn có thể giống nhau và test PASS.

Đây là oracle có nguy cơ sai hoặc không độc lập. Hãy tính expected result từ quy tắc đã xác nhận bằng một cách độc lập, chẳng hạn dữ liệu chuẩn được tính trước hoặc một phép tính tham chiếu đơn giản được kiểm tra riêng.

### Cách xử lý oracle sai

1. Tạm dừng kết luận lỗi sản phẩm dựa trên assertion đang bị nghi ngờ.
2. Xác minh nguồn yêu cầu, phiên bản, quy tắc nghiệp vụ và dữ liệu tham chiếu.
3. Tính hoặc xác định expected result bằng phương pháp độc lập.
4. Phân biệt lỗi trong test với lỗi trong sản phẩm bằng bằng chứng thực tế.
5. Sửa oracle và cập nhật các test phụ thuộc vào cùng quy tắc.
6. Ghi lại nguyên nhân, phạm vi ảnh hưởng và lý do thay đổi để tránh tái diễn.

Không được âm thầm thay expected result cho đến khi test xanh. Mọi thay đổi phải có căn cứ và được truy vết.

## 4. Nhận diện hành vi chưa được đặc tả

Hành vi chưa được đặc tả là tình huống yêu cầu hoặc hợp đồng chưa nói rõ hệ thống phải làm gì trong một điều kiện cụ thể. Khi đó, nhóm chưa có đủ căn cứ để tạo expected result cho phần hành vi đó.

Đây không phải bằng chứng sản phẩm sai, cũng không nhất thiết là lỗi của test. Đó là một khoảng trống trong thông tin cần được làm rõ.

### Dấu hiệu thường gặp

- Yêu cầu dùng từ “nhanh”, “hợp lý”, “tối ưu”, “thân thiện” mà không có tiêu chí đo.
- Không nói rõ kết quả khi đầu vào nằm ngoài miền thông thường.
- Không xác định trạng thái sau khi một bước tích hợp thất bại.
- Không quy định sự kiện trùng hoặc đến sai thứ tự phải được xử lý ra sao.
- Không xác định thứ tự sắp xếp khi nhiều kết quả có cùng giá trị khóa.
- Không nêu cách làm tròn, độ chính xác, đơn vị hoặc múi giờ.
- Không xác định hành vi khi hai thao tác cạnh tranh cùng cập nhật một đối tượng.
- Các tài liệu có thẩm quyền mâu thuẫn nhau hoặc chưa chỉ rõ tài liệu nào được ưu tiên.

### Ví dụ: thứ tự kết quả tìm kiếm

Yêu cầu chỉ nói “trả về danh sách sản phẩm phù hợp từ khóa”. Test lại kỳ vọng danh sách được sắp xếp theo giá tăng dần.

Nếu không có yêu cầu về thứ tự, expected result này là giả định của người viết test. Hệ thống có thể trả về danh sách hợp lệ theo một thứ tự khác mà vẫn đáp ứng phần yêu cầu đã mô tả.

Nhóm cần hỏi chủ sở hữu:

- Thứ tự có phải là một phần của hợp đồng không?
- Nếu có, tiêu chí sắp xếp là gì?
- Nếu nhiều sản phẩm có cùng giá, quy tắc phụ để ổn định thứ tự là gì?
- Nếu không có yêu cầu thứ tự, test chỉ nên xác minh tập kết quả phù hợp hay còn điều kiện nào khác?

### Ví dụ: thanh toán đến sau khi đơn hết hạn

Mô hình quy định đơn có thể hết hạn khi chưa thanh toán. Nhưng tài liệu không nói rõ phải làm gì nếu xác nhận thanh toán đến sau thời điểm hết hạn.

Không nên tự quyết định rằng hệ thống phải tự động hoàn tiền, mở lại đơn hay bỏ qua sự kiện. Đây là hành vi cần được chủ sở hữu nghiệp vụ và tích hợp xác nhận, vì mỗi lựa chọn có hậu quả khác nhau.

Trong lúc chờ làm rõ, nhóm vẫn có thể kiểm tra những phần đã được đặc tả: đơn hết hạn đúng điều kiện, sự kiện được nhận diện là đến muộn nếu hợp đồng có quy định, và dữ liệu được ghi nhận qua kênh hỗ trợ. Phần quyết định nghiệp vụ cuối cùng cần được đánh dấu là chưa có expected result.

### Cách xử lý hành vi chưa được đặc tả

1. Ghi lại kịch bản cụ thể và phần yêu cầu còn thiếu.
2. Xác định ai có thẩm quyền quyết định hành vi: chủ sở hữu nghiệp vụ, quản lý sản phẩm, kiến trúc sư hoặc chủ hợp đồng tích hợp.
3. Đặt câu hỏi trung lập, nêu các tình huống và tác động có thể có.
4. Ghi quyết định vào nguồn đặc tả phù hợp, kèm ví dụ và điều kiện biên.
5. Cập nhật mô hình, expected result và test case sau khi quyết định được thống nhất.
6. Nếu quyết định chưa có, đánh dấu test bị chặn hoặc phạm vi chưa thể kết luận; không tự chọn một kết quả để làm test xanh.

Không phải mọi thứ đều cần đặc tả chi tiết. Nếu một chi tiết không ảnh hưởng đến hợp đồng, rủi ro hoặc khả năng sử dụng, nhóm có thể không cần kiểm tra nó. Điều quan trọng là không tạo một tiêu chí bắt buộc từ một giả định không có nguồn.

## 5. So sánh ba tình huống

| Tiêu chí | Oracle yếu | Oracle sai | Hành vi chưa được đặc tả |
|---|---|---|---|
| Có expected result? | Có | Có | Chưa có đủ căn cứ |
| Vấn đề chính | Tiêu chí không đủ sức phát hiện sai lệch | Tiêu chí mâu thuẫn với nguồn có thẩm quyền | Nguồn chưa xác định hành vi |
| Hệ quả thường gặp | Test PASS giả | FAIL giả hoặc PASS giả | Kết luận tùy tiện, tranh cãi |
| Cách xác minh | Thử đưa lỗi vào và xem assertion có phát hiện không | Đối chiếu yêu cầu và tính độc lập của phép tính | Rà soát tài liệu và hỏi chủ sở hữu |
| Hành động | Tăng độ phân biệt của oracle | Sửa expected result theo nguồn đúng | Làm rõ và bổ sung đặc tả |
| Có nên sửa sản phẩm ngay? | Chỉ khi có bằng chứng lỗi | Không trước khi xác minh oracle | Không dựa trên giả định chưa được phê duyệt |

Ba tình huống có thể liên quan nhưng không đồng nghĩa. Một hành vi chưa được đặc tả có thể khiến người viết test tự đoán expected result; khi giả định đó trái với quyết định sau này, oracle trở thành sai. Một oracle yếu có thể che giấu một lỗi mà nhóm chưa nhận ra. Vì vậy, hãy chẩn đoán nguyên nhân gốc trước khi thay đổi test hoặc sản phẩm.

## 6. Quy trình chẩn đoán khi test cho kết quả bất thường

Khi test báo FAIL hoặc PASS nhưng kết quả đáng ngờ, thực hiện theo trình tự:

### Bước 1: Xác nhận dữ liệu và điều kiện ban đầu

Kiểm tra test đã tạo đúng trạng thái ban đầu, dữ liệu, quyền, cấu hình, phiên bản và môi trường chưa. Dữ liệu sai có thể làm kết quả khác dự kiến dù oracle đúng.

### Bước 2: Tách kết quả thực tế khỏi kết luận

Ghi lại nguyên văn phản hồi, trạng thái quan sát được, dữ liệu liên quan, tác dụng phụ và thời điểm. Không chỉ ghi “expected X, actual Y”; cần lưu bằng chứng để người khác có thể kiểm tra độc lập.

### Bước 3: Xác minh nguồn expected result

Truy ngược từ assertion đến yêu cầu, quy tắc, hợp đồng hoặc mô hình. Kiểm tra phiên bản, phạm vi áp dụng, ngoại lệ và các quyết định mới hơn.

### Bước 4: Kiểm tra độ mạnh của assertion

Hỏi liệu một kết quả sai quan trọng có thể vẫn thỏa assertion hiện tại không. Nếu có, oracle yếu hoặc chưa kiểm tra đúng khía cạnh cần thiết.

### Bước 5: Kiểm tra tính đúng và độc lập

Tính lại expected result từ nguồn độc lập. Xác minh đơn vị, thứ tự phép tính, múi giờ, độ chính xác, dữ liệu tham chiếu và cách xử lý biên.

### Bước 6: Xác định khoảng trống đặc tả

Nếu không tìm thấy nguồn quyết định hành vi, ghi nhận câu hỏi chưa được trả lời. Đừng chọn cách ứng xử dựa trên mã nguồn hoặc ý kiến cá nhân.

### Bước 7: Phân loại và hành động

Phân loại kết quả thành lỗi sản phẩm, lỗi test/oracle, hành vi chưa được đặc tả, vấn đề dữ liệu/môi trường hoặc chưa đủ bằng chứng. Ghi người phụ trách và bước tiếp theo.

## 7. Ví dụ chẩn đoán tổng hợp

Giả sử test kiểm tra API tìm kiếm sản phẩm và nhận thấy danh sách trả về không theo thứ tự giá tăng dần.

**Trường hợp A — Oracle sai:** Tài liệu API đã quy định sắp xếp theo mức độ liên quan giảm dần, nhưng test lại kỳ vọng giá tăng dần. Cần sửa expected result theo hợp đồng; sản phẩm không sai vì thứ tự đó.

**Trường hợp B — Hành vi chưa được đặc tả:** Tài liệu chỉ quy định bộ lọc và nội dung kết quả, không quy định thứ tự. Test đang áp đặt một giả định. Cần hỏi chủ sở hữu xem thứ tự có phải yêu cầu hay không.

**Trường hợp C — Oracle yếu:** Test chỉ kiểm tra danh sách có ít nhất một phần tử. Nếu API trả về một sản phẩm không khớp từ khóa, test vẫn PASS. Cần kiểm tra mọi phần tử đáp ứng điều kiện lọc và kiểm tra số lượng/định danh theo yêu cầu.

Ba trường hợp có cùng biểu hiện ban đầu nhưng cần hành động khác nhau. Chỉ nhìn vào kết quả FAIL hoặc PASS không đủ để xác định ai cần sửa.

## 8. Kỹ thuật củng cố oracle

### Assertion theo hợp đồng

Kiểm tra các trường bắt buộc, kiểu dữ liệu, miền giá trị, mã phản hồi và quy tắc tương thích theo hợp đồng. Không chỉ kiểm tra schema có tồn tại; hãy kiểm tra giá trị và quan hệ giữa các trường nếu hợp đồng yêu cầu.

### Oracle dựa trên mô hình

Với đối tượng có vòng đời, xác định trạng thái nguồn, sự kiện, guard và trạng thái đích. Kiểm tra cả chuyển tiếp hợp lệ lẫn sự kiện bị chặn. Mô hình phải được xác nhận và phản ánh đúng phiên bản yêu cầu đang kiểm thử.

### Bất biến

Kiểm tra điều kiện phải luôn đúng, chẳng hạn tổng số lượng phân bổ không vượt tồn kho hoặc một giao dịch không được ghi nhận thành nhiều kết quả thanh toán. Bất biến hữu ích khi không cần liệt kê mọi giá trị đầu ra nhưng phải có nguồn hoặc lý do nghiệp vụ rõ ràng.

### Oracle tham chiếu độc lập

Dùng dữ liệu chuẩn hoặc phép tính tham chiếu được xác nhận. Tránh sao chép nguyên logic của sản phẩm vào test. Với dữ liệu lớn, ghi phiên bản bộ dữ liệu, cách tạo và cách kiểm soát thay đổi.

### Kiểm thử metamorphic

Khi khó biết chính xác đầu ra cho từng đầu vào, kiểm tra quan hệ phải giữ giữa nhiều lần chạy. Ví dụ:

- Nếu chỉ thay đổi thứ tự các dòng hàng và quy tắc không phụ thuộc thứ tự, tổng tiền phải giữ nguyên.
- Nếu tăng số lượng của một mặt hàng và các yếu tố khác giữ nguyên, tổng trước giảm giá phải thay đổi theo đơn giá và số lượng.
- Nếu thêm một điều kiện lọc chặt hơn, tập kết quả phải là tập con của kết quả trước đó.

Các quan hệ này chỉ hợp lệ khi giả định được nêu rõ và không mâu thuẫn với yêu cầu. Ví dụ, thay đổi thứ tự đầu vào có thể làm thay đổi kết quả nếu nghiệp vụ quy định ưu tiên theo thứ tự dòng.

### Mutation testing và kiểm tra khả năng phát hiện

Mutation testing thay đổi có chủ đích một phần logic hoặc kết quả để xem test có phát hiện sai lệch hay không. Nếu một thay đổi làm sai hành vi mà test vẫn PASS, có thể oracle hoặc phạm vi test còn yếu.

Mutation score không tự chứng minh chất lượng toàn bộ bộ test. Cần xem mutation nào có ý nghĩa nghiệp vụ, mutation nào không thể kích hoạt hoặc tương đương, và test đang kiểm tra đúng phạm vi nào.

## 9. Ghi nhận vấn đề oracle và truy vết

Khi phát hiện vấn đề, lưu thông tin đủ để người khác tiếp tục:

| Trường | Nội dung cần ghi |
|---|---|
| Issue ID | Mã duy nhất |
| Test ID | Test case bị ảnh hưởng |
| Phân loại | Oracle yếu, oracle sai, chưa đặc tả hoặc nguyên nhân khác |
| Kịch bản | Điều kiện và đầu vào làm xuất hiện vấn đề |
| Expected result hiện tại | Tiêu chí đang được dùng |
| Nguồn có thẩm quyền | Tài liệu, quy tắc, hợp đồng và phiên bản |
| Actual result | Kết quả thực tế cùng bằng chứng |
| Tác động | Rủi ro nếu giữ nguyên test hoặc đặc tả |
| Hành động | Tăng assertion, sửa oracle, làm rõ yêu cầu hoặc điều tra thêm |
| Chủ sở hữu | Người chịu trách nhiệm và trạng thái xử lý |

Ví dụ:

~~~text
Issue ID: ORACLE-SEARCH-01
Test ID: TC-SEARCH-007
Phân loại: Hành vi chưa được đặc tả
Kịch bản:
  Nhiều sản phẩm có cùng mức độ liên quan trong kết quả tìm kiếm.
Expected result hiện tại:
  Sắp xếp theo tên tăng dần.
Nguồn:
  API specification chỉ quy định relevance; không quy định tie-breaker.
Actual result:
  Các sản phẩm cùng mức liên quan có thứ tự khác nhau giữa các lần chạy.
Tác động:
  Test có thể báo lỗi giả; người dùng có thể thấy thứ tự không ổn định.
Hành động:
  Xác nhận có cần tie-breaker ổn định không; cập nhật hợp đồng và test sau quyết định.
~~~

Không dùng nhãn “test flaky” để che đi một oracle chưa rõ. Test flaky là test có kết quả không ổn định trong cùng điều kiện; nguyên nhân có thể là đồng bộ, dữ liệu, môi trường, thứ tự thực thi hoặc oracle. Cần tìm nguyên nhân cụ thể trước khi phân loại.

## 10. Phân biệt lỗi sản phẩm và lỗi kiểm thử

Khi test FAIL, chưa nên kết luận ngay sản phẩm có lỗi. Hãy kiểm tra:

- Yêu cầu có rõ và đúng phiên bản không?
- Expected result có được suy ra đúng không?
- Assertion có kiểm tra đúng đối tượng và đúng thời điểm không?
- Dữ liệu chuẩn bị có đúng và độc lập không?
- Môi trường có đáp ứng điều kiện test không?
- Kết quả thực tế có vi phạm hợp đồng hay chỉ khác một giả định của test?

Khi test PASS, cũng cần hỏi:

- Assertion có đủ sức phát hiện lỗi mục tiêu không?
- Có trường hợp sai nào vẫn thỏa điều kiện PASS không?
- Test có thực sự quan sát trạng thái và tác dụng phụ cần kiểm tra không?
- Oracle có lấy từ nguồn độc lập hay sao chép logic sản phẩm?

Một kết quả PASS chỉ có ý nghĩa trong phạm vi test, dữ liệu, môi trường và oracle đã sử dụng. Không suy rộng rằng mọi hành vi chưa được kiểm tra đều đúng.

## 11. Danh sách rà soát trước khi chốt expected result

- [ ] Expected result có nguồn và phiên bản rõ ràng.
- [ ] Quy tắc nghiệp vụ, đơn vị, độ chính xác và điều kiện biên đã được xác nhận.
- [ ] Assertion đủ mạnh để phát hiện các sai lệch quan trọng.
- [ ] Expected result được tính hoặc xác định độc lập với logic đang kiểm tra.
- [ ] Không có giả định chưa được phê duyệt được biến thành tiêu chí bắt buộc.
- [ ] Hành vi chưa được đặc tả đã được ghi thành câu hỏi hoặc khoảng trống.
- [ ] Kết quả thực tế và bằng chứng có thể quan sát, tái hiện.
- [ ] Đã kiểm tra cả trạng thái, dữ liệu và tác dụng phụ thuộc phạm vi.
- [ ] Các thay đổi oracle được truy vết đến quyết định hoặc nguồn mới.
- [ ] Test PASS không bị hiểu rộng hơn những gì assertion thực sự chứng minh.

## 12. Bài tập áp dụng

Một test đặt hàng có các assertion:

~~~text
assert response.status == 200
assert response.orderId is not null
assert response.total > 0
~~~

Yêu cầu nghiệp vụ hiện có nói rằng đơn chỉ được tạo khi người dùng có quyền, giỏ hàng hợp lệ và tất cả sản phẩm còn đủ hàng. Đơn mới phải có trạng thái chờ thanh toán và tổng tiền phải được tính theo bảng giá cùng chính sách giảm giá đã công bố.

Hãy thực hiện:

1. Xác định assertion nào đang yếu và giải thích lỗi nào vẫn có thể lọt qua.
2. Viết expected result mạnh hơn cho phản hồi, mã đơn, trạng thái, dòng hàng, tổng tiền và tồn kho.
3. Tính expected total độc lập từ dữ liệu và quy tắc đã công bố.
4. Đề xuất một tình huống mà oracle hiện tại có thể sai do dùng nhầm quy tắc giảm giá hoặc làm tròn.
5. Xác định một hành vi chưa được đặc tả, ví dụ cách xử lý khi yêu cầu đặt hàng được gửi lặp nhưng không có quy tắc idempotency.
6. Ghi câu hỏi cần gửi chủ sở hữu nghiệp vụ và xác định test nào có thể thực hiện trước khi nhận câu trả lời.

**Tiêu chí tự đánh giá:** Có thể giải thích rõ khác biệt giữa tiêu chí yếu, tiêu chí sai và thiếu đặc tả; mỗi expected result có nguồn; không tự đặt quy tắc; test có thể phát hiện kết quả sai quan trọng; phần chưa rõ được ghi nhận để người có thẩm quyền quyết định.

Phân biệt oracle yếu, oracle sai và hành vi chưa được đặc tả giúp nhóm tránh cả hai kiểu kết luận sai: bỏ lọt lỗi vì assertion quá lỏng và báo lỗi giả vì expected result không đúng. Khi nguồn kỳ vọng được xác minh, tiêu chí đủ sức phân biệt và khoảng trống đặc tả được xử lý minh bạch, test case sẽ tạo ra bằng chứng đáng tin cậy và có thể truy vết.

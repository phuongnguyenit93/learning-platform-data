# Đặc tả hành vi, quy tắc và ngoại lệ trong tài liệu chức năng FRD

FRD, viết đầy đủ là **Functional Requirements Document**, tổ chức các yêu cầu chức năng để người đọc xác định được giải pháp làm gì, trong điều kiện nào và tạo kết quả nào. Tên tài liệu không tự quyết định cấu trúc; nhóm cần thống nhất nội dung phù hợp với phạm vi và người sử dụng.

Một FRD dùng được phải giữ mối liên hệ giữa **luồng xử lý, quy tắc quyết định, dữ liệu và tình huống không đi theo luồng chính**. Nếu chỉ mô tả ca thuận lợi, người phát triển có thể tự chọn hành vi khi dữ liệu sai; nếu chỉ có bảng quy tắc, người vận hành có thể không biết ai làm bước tiếp theo.

Trong module BUSINESS_ANALYSIS, FRD có thể liên kết khảo sát, BPMN, DMN, tiêu chí nghiệm thu và đối soát SQL. Bài này xây một đặc tả mẫu cho phiếu đề nghị chi, đồng thời chỉ rõ phần dữ kiện chưa đủ để hoàn thiện triển khai.

Sau bài học, bạn có thể:

- Tổ chức một chức năng theo sự kiện khởi đầu, đầu vào, hành vi và đầu ra.
- Đặc tả điều kiện tiên quyết và ngưỡng mà không tạo nhánh chồng lấn hoặc bỏ sót.
- Phân biệt nhánh nghiệp vụ hợp lệ, đầu vào không hợp lệ và ngoại lệ chưa có quyết định.
- Liên kết yêu cầu với quy tắc, dữ liệu, ca nghiệm thu và bằng chứng.
- Ghi phần còn mở cùng tác động thay vì mặc định một cách xử lý.

## 1. FRD cần trả lời những câu hỏi nào?

| Góc đặc tả | Câu hỏi |
|---|---|
| Mục đích và phạm vi | Chức năng phục vụ nhu cầu nào, bắt đầu và kết thúc ở đâu? |
| Vai trò và sự kiện | Ai hoặc nguồn nào kích hoạt, ai nhận kết quả? |
| Đầu vào | Dữ liệu có nghĩa gì, đơn vị và nguồn là gì? |
| Điều kiện | Điều gì phải đúng để một hành vi được phép xảy ra? |
| Hành vi | Các bước, quyết định và tương tác nào cần thực hiện? |
| Quy tắc | Kết quả nào đúng cho từng tổ hợp điều kiện? |
| Đầu ra/trạng thái | Tạo thông tin gì, dừng hoặc chuyển tiếp thế nào? |
| Nhánh và ngoại lệ | Xử lý ra sao khi thiếu điều kiện, dữ liệu sai hoặc chưa xác định được kết quả? |
| Kiểm chứng | Bằng chứng nào xác nhận hành vi đúng và hành vi bị chặn? |
| Quản lý nội dung | Nguồn, trạng thái, quyết định và quan hệ truy vết là gì? |

Không phải câu trả lời nào cũng phải lặp trong văn bản FRD. Có thể tham chiếu mô hình quy trình, bảng quy tắc hoặc từ điển dữ liệu được quản lý chung. Đường dẫn và phiên bản phải đủ rõ để người đọc tìm được cùng nội dung.

## 2. Đừng đặt điều kiện đầu vào làm mất các ca cần xử lý

Điều kiện trước chức năng là những gì cần có để chức năng bắt đầu, khác với kết quả kiểm tra bên trong chức năng.

Ví dụ, nếu chức năng tiếp nhận phải xử lý số tiền sai thì không nên ghi điều kiện trước là “phiếu có số tiền hợp lệ”. Cách ghi đó vô tình đẩy các trường hợp số 0, thiếu hoặc có phần thập phân ra ngoài đặc tả, dù chúng là phần chức năng cần kiểm tra.

Có thể nêu: “Một yêu cầu tiếp nhận phiếu và dữ liệu liên quan được cung cấp trong phạm vi giao tiếp đã xác nhận.” Sau đó mô tả kiểm tra số tiền là bước đầu. Quyền truy cập, kênh hoặc định dạng kỹ thuật nếu cần phải có đặc tả riêng phù hợp; bài chưa cung cấp để tự chốt.

Tương tự, “nguồn người duyệt luôn có dữ liệu” không nên được ghi như sự thật nếu chưa kiểm tra. Nó có thể là giả định hoặc phụ thuộc cần xác nhận, cùng hành vi khi không đáp ứng.

## 3. Dữ kiện bắt buộc của tình huống phiếu đề nghị chi

Bài sử dụng quy tắc giả lập:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc khi đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ phải trả lại trước chọn cấp. Không tự làm tròn giá trị có phần thập phân hoặc thêm ngoại lệ “gấp” để vượt qua điều kiện.

Bài chưa cung cấp danh mục chứng từ, người chịu trách nhiệm đánh giá đủ hồ sơ, cách sửa/gửi lại, nguồn người giữ chức danh hoặc ủy quyền. Các phần cần cho triển khai phải được khảo sát và quyết định; không biến chỗ chưa biết thành mặc định.

## 4. Xác định phạm vi chức năng mẫu

### 4.1. Mô tả chung

| Thuộc tính | Nội dung mẫu |
|---|---|
| Mã chức năng | FN-INTAKE-01 |
| Tên | Tiếp nhận, kiểm tra điều kiện và xác định cấp duyệt |
| Mục đích | Giữ đúng điều kiện trước chuyển duyệt và phân cấp theo quy tắc |
| Khởi đầu | Có yêu cầu tiếp nhận phiếu trong phạm vi được xác nhận |
| Kết thúc | Dừng do số tiền không hợp lệ; trả lại bổ sung; hoặc xác định cấp cho phiếu đủ điều kiện |
| Phần giao tiếp cần làm rõ | Danh mục chứng từ, nguồn người giữ vai trò và dữ liệu giao xử lý |
| Chưa tự bao gồm | Quyết định chấp thuận/từ chối, thanh toán ngân hàng, hạch toán và mọi hành vi gửi lại |
| Trạng thái mẫu | Logic cốt lõi dựa trên dữ kiện đã cho; chi tiết còn câu hỏi phải xác nhận |

Xác định **cấp** và **giao người cụ thể** là hai khả năng liên quan nhưng khác nhau. Nếu phạm vi thực hiện bao gồm giao, FRD phải mô tả nguồn người giữ vai trò, điều kiện hiệu lực và hành vi khi không tìm được kết quả phù hợp.

Phần đo chờ cần dữ liệu sau khi giao. FRD có thể quy định sự kiện cần cung cấp hoặc tham chiếu nguồn của chức năng khác; không cần xây lại toàn bộ bước duyệt chỉ vì cần một dấu thời gian.

### 4.2. Vai trò phải có căn cứ

Có thể cần người đề nghị, nhóm tiếp nhận, chủ quy trình, hai cấp duyệt và người quản lý dữ liệu. Những vai trò ngoài dữ kiện phải được xác nhận theo cơ cấu thực tế. FRD cần phân biệt ai cung cấp thông tin, ai thực hiện kiểm tra và ai được quyết định quy tắc.

BA có thể soạn và điều phối rà soát, không tự nhận quyền ban hành danh mục hoặc ngoại lệ.

## 5. Đặc tả dữ liệu ở mức nghiệp vụ

| Dữ liệu | Nghĩa và điều kiện đã biết | Nội dung còn cần làm rõ |
|---|---|---|
| Mã phiếu | Định danh liên hệ dữ kiện, quyết định và sự kiện của phiếu | Nguồn tạo, phạm vi duy nhất và cách giữ khi sửa/gửi lại |
| Số tiền | Đơn vị đồng; phải là số nguyên lớn hơn 0 | Định dạng truyền/nhập, kiểu kỹ thuật và phản hồi chi tiết theo giao tiếp |
| Dữ kiện chứng từ | Căn cứ đánh giá đủ hoặc thiếu sau khi tiền hợp lệ | Danh mục, người kiểm tra, phiên bản và cách biểu diễn trạng thái chưa biết |
| Cấp chuẩn | Trưởng bộ phận hoặc giám đốc khi đủ điều kiện | Nguồn/hiệu lực quy tắc trong hệ thống thật |
| Người nhận cụ thể | Người giữ vai trò nếu chức năng giao thuộc phạm vi | Bộ phận, hiệu lực, nhiều/không có kết quả, ủy quyền nếu được phép |
| Sự kiện và thời điểm | Dữ liệu phục vụ luồng, nghiệm thu và phép đo | Nguồn ghi, mã liên hệ, múi giờ, đơn vị lượt và dữ liệu thiếu |

Không đồng nhất “có tệp đính kèm” với “đủ chứng từ” nếu chưa có quy tắc. Không dùng giá trị 0 làm biểu diễn tiền thiếu rồi vẫn coi đó là hợp lệ. Cần mô tả thiếu và sai ở mức giao tiếp phù hợp.

Nếu đầu vào kỹ thuật là chuỗi ký tự, quy tắc số nguyên dương chưa tự xác định mọi định dạng chuỗi được phép. Cần thống nhất cách chuyển/kiểm tra trước khi so ngưỡng; không lấy một ví dụ hiển thị tiền làm định dạng API mặc định.

## 6. Đặc tả hành vi và bảng quy tắc cùng nhau

### 6.1. Luồng chính của phiếu đủ điều kiện

| Bước | Hành vi cần mô tả | Kết quả |
|---:|---|---|
| 1 | Nhận dữ liệu phiếu theo giao tiếp đã xác nhận | Có dữ kiện để kiểm tra, chưa có cấp được chọn |
| 2 | Kiểm tra số tiền là số nguyên dương | Chỉ đi tiếp sang kiểm tra hồ sơ khi đạt |
| 3 | Đánh giá chứng từ theo tiêu chí và trách nhiệm được xác nhận | Chỉ đi tiếp sang chọn cấp khi đủ |
| 4 | So số tiền hợp lệ với ngưỡng 20.000.000 đồng | Xác định trưởng bộ phận nếu dưới; giám đốc nếu từ ngưỡng |
| 5 | Cung cấp hoặc ghi kết quả phân cấp theo phạm vi giao tiếp | Có kết quả để bước giao người nhận sử dụng nếu thuộc phạm vi |

Các bước 3 và 5 cần nội dung chi tiết từ nguồn tương ứng. Bảng chưa đủ để quyết định chính xác thông báo, nơi lưu hoặc giao tiếp nếu các phần đó chưa được xác nhận.

Việc thu nhận hoặc lưu dữ liệu thô để truy vết không đồng nghĩa được sử dụng dữ liệu chứng từ để quyết định luồng trước khi kiểm tra số tiền. Thứ tự kiểm tra nghiệp vụ vẫn phải được giữ.

### 6.2. Các quy tắc logic

| Mã | Điều kiện | Kết quả và điều không được làm |
|---|---|---|
| BR-01 | Số tiền không phải số nguyên dương | Chưa chuyển duyệt; không so ngưỡng để chọn cấp từ giá trị này |
| BR-02 | Số tiền hợp lệ, thiếu chứng từ | Trả lại bổ sung; chưa chọn cấp |
| BR-03 | Số tiền hợp lệ, đủ chứng từ, dưới 20.000.000 | Cấp trưởng bộ phận |
| BR-04 | Số tiền hợp lệ, đủ chứng từ, từ 20.000.000 | Cấp giám đốc |

Bảng này biểu diễn logic, chưa là mô hình DMN có thể thực thi. Nếu dùng DMN, cần định nghĩa kiểu đầu vào, quyết định phụ thuộc và cách chặn đầu vào không hợp lệ phù hợp công cụ.

Không dùng dòng “còn lại: giám đốc”, vì nó có thể nhận cả số tiền sai hoặc phiếu thiếu hồ sơ. Không trông chờ thứ tự các dòng của một bảng chưa định nghĩa rõ để thay cho điều kiện tiên quyết.

### 6.3. Mã hóa yêu cầu để truy vết

Có thể dùng các mã:

| Mã yêu cầu | Hành vi | Quy tắc liên quan |
|---|---|---|
| FR-VALIDATE | Kiểm tra số nguyên dương trước các quyết định tiếp theo; giữ kết quả không đủ điều kiện khi sai | BR-01 |
| FR-RETURN | Với tiền hợp lệ nhưng hồ sơ thiếu, trả lại trước chọn cấp | BR-02 |
| FR-SELECT | Với phiếu đủ điều kiện, xác định cấp theo ngưỡng | BR-03/04 |
| FR-EVIDENCE | Cung cấp dữ liệu liên hệ điều kiện, kết quả và sự kiện trong phạm vi nghiệm thu/đo | Cần đặc tả nguồn dữ liệu phù hợp |

Các mã là cách tổ chức minh họa. Mỗi yêu cầu triển khai cần phát biểu và dữ liệu đủ mức, không chỉ tên như bảng tóm tắt này.

## 7. Đặc tả nhánh và ngoại lệ đúng mức hiểu biết

### 7.1. Nhánh đã biết không phải ngoại lệ tùy ý

| Tình huống | Cách xử lý đã có căn cứ | Phần cần làm rõ thêm |
|---|---|---|
| Tiền thiếu, 0, âm hoặc có phần thập phân | Không vượt kiểm tra số nguyên dương; chưa chuyển duyệt | Phản hồi, thao tác sửa và gửi lại nếu thuộc phạm vi |
| Tiền hợp lệ nhưng thiếu chứng từ | Trả lại bổ sung trước chọn cấp | Danh mục, lý do cần trả và cách người đề nghị làm tiếp |
| Đúng 20 triệu đồng, đủ hồ sơ | Giám đốc | Nguồn người giữ vai trò nếu giao người cụ thể |

Thiếu chứng từ là nhánh nghiệp vụ đã được quy định, không phải quyền cho người vận hành tùy chọn chuyển trước. Một phiếu “khẩn” không tạo ngoại lệ khi đề bài chưa cung cấp căn cứ.

### 7.2. Ngoại lệ chưa có quyết định phải được ghi là câu hỏi

| Tình huống cần khảo sát | Câu hỏi đặc tả | Tác động nếu bỏ qua |
|---|---|---|
| Chưa xác định được chứng từ đủ hay thiếu | Ai kết luận, dữ liệu nào còn thiếu và phiếu ở đâu trong khi chờ? | Có thể mặc định đủ và chuyển sai điều kiện |
| Không có hoặc có nhiều người nhận phù hợp | Quy tắc chọn, hiệu lực và vai trò xử lý là gì? | Có thể giao nhầm hoặc công việc không được tiếp nối |
| Nguồn vai trò không truy cập được | Cách phân biệt chưa biết người nhận với không có người nhận? | Dễ gộp lỗi kỹ thuật thành quyết định nghiệp vụ sai |
| Dữ kiện thay đổi sau kiểm tra | Bước nào cần kiểm tra lại, kết quả nào còn dùng được? | Có thể chọn cấp dựa trên tiền hoặc hồ sơ không còn phù hợp |
| Đã ghi một phần nhưng chưa giao hoặc chưa nhận phản hồi | Nguồn nào xác nhận kết quả; thử lại và đối soát do ai thực hiện? | Có thể báo thành công khi chưa có hoặc giao lặp |
| Phiếu được gửi lại | Định danh, trạng thái và cách xử lý trong phạm vi nào? | Dễ tạo nhiều hồ sơ/lượt không được nhận diện |

Bài chưa cung cấp đáp án nghiệp vụ cho tất cả các dòng. FRD phải ghi chúng cùng người cần xác nhận, phần chịu ảnh hưởng và mốc cần biết. Không tự đặt cách “gửi giám đốc mặc định”, “coi là đủ” hoặc “bỏ qua lỗi” để làm đặc tả trông hoàn chỉnh.

Nếu một ngoại lệ chưa quyết định đang chặn triển khai, chỉ gọi phần đã rõ là sẵn sàng theo một ranh giới được xác nhận. Không đánh dấu toàn bộ chức năng hoàn tất.

## 8. Đặc tả đầu ra và bằng chứng nghiệm thu

Cần phân biệt kết quả nghiệp vụ với chữ hiển thị. “Đã gửi thành công” trên màn hình chưa tự chứng minh đã giao đúng người; “cần bổ sung” chưa tự chứng minh chưa chọn cấp trước đó.

### Bộ ca trọng yếu

| Ca | Số tiền, đồng | Chứng từ | Kết quả chuẩn | Kiểm tra hành vi bị chặn |
|---|---:|---|---|---|
| TC-01 | Thiếu giá trị | Có | Không hợp lệ | Chưa chọn/giao cấp từ đầu vào này |
| TC-02 | 0 | Có | Không hợp lệ | Chưa chuyển duyệt |
| TC-03 | -100 | Có | Không hợp lệ | Chưa chuyển duyệt |
| TC-04 | 20.000.000,5 | Có | Không hợp lệ vì không nguyên | Không làm tròn rồi phân cấp |
| TC-05 | 19.999.999 | Đủ | Trưởng bộ phận | Không chọn giám đốc |
| TC-06 | 20.000.000 | Đủ | Giám đốc | Không dùng điều kiện “trên” làm bỏ đúng ngưỡng |
| TC-07 | 25.000.000 | Thiếu | Trả lại bổ sung | Chưa chọn giám đốc |
| TC-08 | 10.000.000 | Thiếu | Trả lại bổ sung | Chưa chọn trưởng bộ phận |

Dấu phẩy ở TC-04 là dấu thập phân. Bộ ca chưa bao phủ mọi điều kiện của hệ thống thật; các giao tiếp và ngoại lệ được chọn vào phạm vi cần ca riêng sau xác nhận.

### Quan hệ truy vết

Liên kết TC-01–04 với FR-VALIDATE/BR-01; TC-07–08 với FR-RETURN/BR-02; TC-05–06 với FR-SELECT/BR-03–04. Liên kết FR-EVIDENCE với dữ liệu và bằng chứng tương ứng khi nguồn đã rõ.

Mục đích truy vết là kiểm tra độ bao phủ và tác động thay đổi. Không cần chép lại toàn bộ nội dung vào mỗi ô, nhưng mã phải dẫn được tới nguồn hiện hành.

## 9. Đưa phép đo vào FRD ở mức có thể thực hiện

Dùng định nghĩa làm việc:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu tiên; lịch sử giao lại và bản ghi trùng phải được phân biệt.

FRD cần chỉ ra hoặc tham chiếu:

- Mã phiếu và đơn vị lượt giao.
- Dữ kiện dùng xác định cấp chuẩn tại thời điểm liên quan.
- Cấp/người giao thực tế cùng sự kiện giao đầu.
- Nguồn thời điểm bắt đầu và quan hệ với lượt.
- Thời điểm chốt, múi giờ, dữ liệu thiếu và trạng thái còn chờ.
- Vai trò xác nhận công thức, sở hữu nguồn và đối soát.

SQL có thể kiểm tra trên mẫu khi các điều kiện đã được xác nhận. Nếu nguồn thiếu mốc, ghi phần chưa đo được và hành động bổ sung; không đổi thời điểm kết thúc để vẫn có một con số mang tên chờ.

Mức thời gian hoặc tỷ lệ mục tiêu chưa được cho. Không tự đưa một chỉ tiêu cụ thể như đã chấp nhận. Mục tiêu kinh doanh và nghiệm thu hành vi là những lớp bằng chứng khác nhau.

## 10. Thực hành: hoàn thiện một đoạn FRD chưa đủ rõ

### Đề bài

Dùng dữ kiện ở phần 3. Nhóm viết:

> Chức năng nhận các phiếu hợp lệ. Hệ thống chọn cấp theo tiền: dưới 20 triệu giao trưởng bộ phận, còn lại giao giám đốc. Nếu hồ sơ thiếu thì thông báo sau. Trường hợp nguồn người nhận lỗi, tự gửi giám đốc cho chắc. Phiếu gấp được bỏ chứng từ. Hệ thống lưu đủ dữ liệu báo cáo và xử lý mọi ngoại lệ theo cách phù hợp.

Bài chưa xác nhận nguồn người nhận, danh mục chứng từ, hành vi khi nguồn lỗi hoặc nhánh “gấp”. Phạm vi đang đặc tả là tiếp nhận, kiểm tra và xác định cấp; giao người cụ thể cần làm rõ nếu được đưa vào đợt thực hiện.

Hãy thực hiện:

1. Nêu ít nhất sáu vấn đề và tác động của đoạn nháp.
2. Viết phạm vi, điều kiện bắt đầu, luồng chính và các nhánh đã có căn cứ.
3. Lập bảng quy tắc không dùng “còn lại” để che điều kiện thiếu.
4. Tạo danh sách ít nhất bốn câu hỏi ngoại lệ có tác động và vai trò cần xác nhận.
5. Viết ca nghiệm thu cho số 0, số có phần thập phân, dưới ngưỡng, đúng ngưỡng và thiếu hồ sơ trên ngưỡng.
6. Nêu dữ liệu và phép đo nào cần tham chiếu để thay câu “lưu đủ”.
7. Chỉ rõ phần nào có thể rà soát ngay và phần nào chưa đủ để gọi sẵn sàng triển khai đầy đủ.

### Tự đối chiếu

Đoạn nháp loại mất đầu vào sai bằng điều kiện “phiếu hợp lệ”; áp ngưỡng trước chứng từ; nhánh “còn lại” quá rộng; tự đặt cách xử lý lỗi nguồn và ngoại lệ gấp; không phân biệt cấp/người nhận; “đủ dữ liệu” và “phù hợp” không kiểm chứng được. Những lỗi này cần sửa nội dung, không chỉ sửa câu chữ.

Có thể dùng phạm vi, luồng và BR-01–04 trong bài làm một phương án viết lại. Điều kiện bắt đầu phải cho phép chức năng nhận và kiểm tra dữ liệu không hợp lệ. Dừng nhánh số tiền sai, trả lại nhánh thiếu hồ sơ và chỉ chọn cấp khi đủ điều kiện.

Câu hỏi ngoại lệ phù hợp có thể là: ai xác định đủ chứng từ; khi chưa xác định được kết quả kiểm tra thì ai xử lý; khi không có/nhiều người nhận thì áp quy tắc nào; khi nguồn không phản hồi thì xác nhận kết quả ở đâu; dữ kiện đổi sau kiểm tra cần kiểm tra lại thế nào; gửi lại phiếu được nhận diện bằng gì. Vai trò cần xác nhận tùy nội dung, gồm chủ quy trình/quy tắc, chủ danh mục, chủ nguồn và nhóm thực hiện liên quan.

Bộ ca phải cho kết quả: 0 và số không nguyên chưa chuyển duyệt; 19.999.999 đồng đủ chứng từ thuộc trưởng bộ phận; đúng 20 triệu đủ chứng từ thuộc giám đốc; 25 triệu thiếu chứng từ trả lại trước chọn cấp. Không tự làm tròn hoặc chọn cấp dự phòng.

Dữ liệu “đủ” cần được thay bằng định nghĩa và nguồn cho mã phiếu/lượt, điều kiện, cấp chuẩn/thực tế, sự kiện giao/bắt đầu, thời điểm và dữ liệu thiếu. Có thể tham chiếu một đặc tả chung thay vì lặp trong mọi yêu cầu.

Logic cốt lõi và các ca đã cho có thể rà soát ngay. Chi tiết chứng từ, giao người nhận, gửi lại, phản hồi và các ngoại lệ chưa được quyết định phải được làm rõ theo phạm vi. Có thể bàn giao phần đã rõ cùng giới hạn; không gọi toàn bộ chức năng đã hoàn thiện nếu người thực hiện vẫn phải tự chọn hành vi trọng yếu.

## 11. Kiểm tra trước khi bàn giao FRD

- Phạm vi và điểm bắt đầu/kết thúc có rõ không?
- Đầu vào không hợp lệ có bị vô tình đẩy ra ngoài điều kiện trước không?
- Luồng, bảng quy tắc, dữ liệu và ca nghiệm thu có cùng nghĩa không?
- Điều kiện tiên quyết và giá trị đúng ngưỡng đã được giữ đúng chưa?
- Nhánh nghiệp vụ, dữ liệu sai và ngoại lệ chưa có quyết định có được tách rõ không?
- Có mặc định nào như coi đủ, chọn giám đốc hoặc bỏ qua lỗi chưa có căn cứ không?
- Đầu ra có bằng chứng cho cả hành vi xảy ra và hành vi bị chặn không?
- Phép đo có đúng nguồn, đơn vị và giới hạn không?
- Câu hỏi còn mở có tác động và người cần xác nhận trước bước phụ thuộc không?

FRD có chất lượng giúp người đọc xác định cùng hành vi và biết rõ phần chưa được quyết định. Sự rõ ràng đến từ liên hệ giữa điều kiện, quy tắc, dữ liệu và bằng chứng, không phải từ việc điền mọi mục bằng một cách xử lý tự suy đoán.
# Đánh giá quy trình To-Be và chất lượng quyết định trong thực tế

## 1. Từ quy trình được thiết kế đến quy trình đang vận hành

Quy trình To-Be mô tả cách tổ chức dự kiến làm việc sau thay đổi. Việc đã ban hành sơ đồ, triển khai phần mềm hoặc nghiệm thu một số tình huống chưa tự chứng minh quy trình đó vận hành đúng trong công việc thực tế.

Trong mô-đun BUSINESS_ANALYSIS, BA cần kết nối quy trình BPMN, quy tắc quyết định, yêu cầu đã đặc tả, dữ liệu vận hành và kết quả kinh doanh. Mục đích là tìm được khoảng cách có bằng chứng giữa điều đã thống nhất và điều thực sự xảy ra, sau đó đề xuất cải thiện phù hợp.

Sau bài học, người học có thể:

- Phân biệt chất lượng thiết kế To-Be, tuân thủ khi thực hiện và kết quả sau quyết định.
- Xác định chuẩn đối chiếu, phiên bản quy tắc và dữ kiện tại thời điểm quyết định.
- Đánh giá thứ tự kiểm soát, chọn cấp xử lý, thẩm quyền, thời gian chờ và khả năng giải thích.
- Tính tỷ lệ sai cấp với mẫu số và độ bao phủ rõ ràng.
- Phân biệt lỗi quy trình, lỗi quyết định, lỗi dữ liệu và kết quả chưa xác định.
- Đề xuất hành động, người phụ trách và cách đo lại mà không khẳng định nhân quả quá mức.

**Quy ước:** Các mã hồ sơ, tập số liệu, mốc giờ, cấu trúc ghi nhận và hành động cải thiện bổ sung trong bài đều là **giả lập hoặc đề xuất phục vụ học tập**. Các tình huống tiếp nhận phiếu, hoàn tiền, CRM, nhà cung cấp và API giao hàng được dùng đúng bộ dữ kiện giả lập đã giao. Không xem bài học là mô tả một sản phẩm, chính sách hoặc hệ thống đang vận hành thật.

Ba câu hỏi cần giữ riêng:

| Lớp đánh giá | Câu hỏi | Ví dụ |
|---|---|---|
| Thiết kế | Quy trình và quy tắc dự kiến có diễn đạt đầy đủ, nhất quán với yêu cầu không? | Ranh giới đúng 20 triệu đồng đã rõ chưa? |
| Thực thi | Lần xử lý thực tế có tuân theo thiết kế áp dụng không? | Có trả phiếu thiếu chứng từ trước khi chọn cấp không? |
| Kết quả | Sau quyết định, điều gì được xác nhận đã xảy ra và có đáp ứng mục tiêu không? | Phiếu có bị chuyển lại, chờ lâu hoặc gây xử lý lại không? |

Một quyết định đúng theo quy tắc vẫn có thể chậm. Một kết quả cuối đúng có thể đạt được sau một lần chuyển sai. Một quyết định được thực hiện đúng theo quy tắc hiện hành cũng chưa chứng minh bản thân quy tắc đó tạo ra giá trị mong muốn. Vì vậy, không nên dùng một điểm tổng hợp duy nhất để che các lớp khác nhau.

## 2. Chốt chuẩn đối chiếu trước khi kiểm tra thực tế

### 2.1. Quy trình và quyết định bổ sung cho nhau

Sơ đồ quy trình giúp xác định bước nào diễn ra trước, ai chịu trách nhiệm và các đường đi được phép. Mô hình quyết định làm rõ dữ liệu đầu vào, logic và kết quả cần chọn tại một điểm quyết định.

[OMG giới thiệu DMN](https://www.omg.org/dmn/) là cách đặc tả quyết định và quy tắc nghiệp vụ, được thiết kế để dùng cùng các mô hình quy trình như BPMN. Trong đánh giá, BA có thể đối chiếu luồng công việc và logic quyết định như hai phần liên quan nhưng không thay thế nhau.

Ví dụ: sơ đồ có bước “chọn cấp duyệt” chưa đủ để biết số tiền đúng 20 triệu đồng thuộc cấp nào. Ngược lại, một bảng quy tắc chọn đúng cấp chưa chứng minh hệ thống đã kiểm tra chứng từ trước khi gọi bước chọn cấp.

### 2.2. Quy tắc bắt buộc của tình huống tiếp nhận phiếu

Thứ tự xử lý phải được giữ nguyên:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**, đơn vị đồng.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20 triệu đồng: trưởng bộ phận duyệt.
   - Từ 20 triệu đồng: giám đốc duyệt.

Bảng dưới diễn giải logic để đối chiếu; đây không phải tuyên bố về tên trạng thái hoặc cấu trúc DMN đã triển khai:

| Điều kiện | Kết quả đúng cần đối chiếu |
|---|---|
| Tiền không phải số nguyên dương | Dừng ở kiểm tra tiền; không chọn cấp duyệt |
| Tiền là số nguyên dương và thiếu chứng từ | Trả lại để bổ sung; chưa chọn cấp duyệt |
| Tiền là số nguyên dương, đủ chứng từ và dưới 20.000.000 đồng | Chọn trưởng bộ phận |
| Tiền là số nguyên dương, đủ chứng từ và từ 20.000.000 đồng | Chọn giám đốc |

Khi tiền không hợp lệ, không lấy việc “chứng từ đủ” để vượt qua bước đầu. Khi thiếu chứng từ, không chọn sẵn cấp rồi mới trả lại và gọi đó là tuân thủ. Với số tiền **đúng 20.000.000 đồng**, chọn trưởng bộ phận là sai theo quy tắc đã cho.

“Đủ chứng từ” phải được xác định theo tiêu chí đã thống nhất; có tệp tải lên chưa tự chứng minh đã đủ. Đề bài không cung cấp cách xử lý trường hợp chưa thể xác minh chứng từ. BA có thể **đề xuất** giữ lại để xác minh trước khi chọn cấp, nhưng cần ghi rõ đây là nội dung bổ sung phải được thống nhất, không tự coi là chính sách đã có.

Quy tắc hiện tại xác định **cấp duyệt**, không đủ để tự động kết luận phiếu được chấp thuận về nội dung, được chi tiền hoặc đã hoàn thành toàn bộ quy trình.

### 2.3. Chuẩn cần có phiên bản và phạm vi áp dụng

Đề xuất hồ sơ đối chiếu gồm:

- Phiên bản quy trình To-Be và khoảng thời gian áp dụng.
- Phiên bản quy tắc quyết định, chủ thể chịu trách nhiệm và nguồn yêu cầu.
- Vai trò, thẩm quyền và ngoại lệ thực sự được tổ chức cho phép.
- Định nghĩa đầu vào, kết quả, điểm bắt đầu/kết thúc và bằng chứng cần có.
- Cách nhận biết lần xử lý mới, lần thử lại và lần xử lý sau bổ sung.
- Mốc chốt dữ liệu, phạm vi hệ thống và các giới hạn đã biết.

Không đánh giá một quyết định cũ bằng quy tắc ban hành sau đó mà không phân biệt thời điểm. Khi số tiền hoặc chứng từ được bổ sung, cần biết dữ kiện nào có hiệu lực lúc quyết định được đưa ra.

Nếu phát hiện thiết kế không còn phù hợp, BA cần tách hai nhận định: “thực tế khác quy tắc đang áp dụng” và “có bằng chứng cần xem xét đổi quy tắc”. Việc nhiều người cùng làm khác không tự biến cách làm đó thành chuẩn đúng.

## 3. Đánh giá quy trình To-Be trên từng trường hợp thực thi

### 3.1. Kiểm tra tuân thủ theo nhiều góc

Đề xuất xem xét ít nhất các góc sau:

| Góc kiểm tra | Câu hỏi đối chiếu |
|---|---|
| Thứ tự | Kiểm tra tiền có đi trước chứng từ và chọn cấp không? |
| Điều kiện vào bước | Phiếu có đủ điều kiện tại thời điểm bước được thực hiện không? |
| Vai trò | Người hoặc hệ thống thực hiện có đúng trách nhiệm và quyền được phép không? |
| Bàn giao | Công việc có được chuyển đến đúng nơi và có bằng chứng nhận không? |
| Vòng lặp | Bổ sung, chuyển lại và xử lý lại có được liên kết với cùng hồ sơ không? |
| Thời gian | Chờ ở đâu, bắt đầu và kết thúc dựa vào dấu vết nào? |
| Ngoại lệ | Có căn cứ và cách xử lý đã thống nhất hay đang tự xử lý ngoài quy trình? |
| Hiệu lực | Trạng thái hoặc giao dịch nguồn có xác nhận kết quả thực sự không? |

So sánh nhật ký sự kiện với mô hình là một cách kiểm tra sự phù hợp giữa thực thi và thiết kế. [Process Mining Manifesto](https://www.tf-pm.org/upload/1580737631545.pdf) phân biệt việc khám phá quy trình từ nhật ký, kiểm tra sự phù hợp với mô hình và cải thiện mô hình. Bài học chỉ dùng nguyên tắc đối chiếu này; không yêu cầu triển khai công cụ khai phá quy trình.

### 3.2. Không chỉ nhìn trạng thái cuối

Giả lập: một phiếu 20 triệu đồng, đủ chứng từ, được chuyển trưởng bộ phận rồi sửa sang giám đốc. Trạng thái cuối có thể đúng cấp, nhưng lần chuyển đầu vẫn sai và có thể phát sinh chờ hoặc xử lý lại.

Đề xuất lưu riêng:

- Kết quả lần quyết định đầu tiên trong phạm vi đang đánh giá.
- Các lần sửa và lý do.
- Kết quả hiện tại hoặc cuối cùng đã xác nhận.
- Chi phí thời gian, công việc làm lại và hậu quả được chứng minh.

Một hồ sơ trả lại vì thiếu chứng từ rồi được bổ sung là vòng xử lý có thể phù hợp quy trình. Không tự coi mọi vòng lặp là lỗi. Cần biết vòng nào được phép, phát sinh vì điều kiện nghiệp vụ nào và có lặp lại do một vấn đề có thể tránh hay không.

### 3.3. Phân biệt bằng chứng không có với bằng chứng không xảy ra

Thiếu một sự kiện trong nhật ký có thể do bước bị bỏ qua, ghi nhận thiếu, lỗi liên kết, trễ đồng bộ hoặc nằm ngoài phạm vi nguồn đang xem. Chỉ từ khoảng trống nhật ký chưa đủ để kết luận người dùng bỏ bước.

Có thể phân loại đề xuất:

- **Đã xác nhận phù hợp** với điều kiện kiểm tra cụ thể.
- **Đã xác nhận sai lệch**, kèm bằng chứng và phiên bản chuẩn.
- **Chưa đủ dữ liệu**, cần bổ sung nguồn hoặc đối soát.
- **Đang thực hiện**, chưa đến điểm kết thúc để đánh giá toàn bộ.

Các nhãn này là cách báo cáo đề xuất, không phải tên trạng thái sản phẩm. “Chưa thấy sai” không đồng nghĩa “đã chứng minh tuân thủ đầy đủ”.

## 4. Chuẩn bị dữ liệu có thể tái dựng quyết định

### 4.1. Đơn vị hồ sơ, quyết định và sự kiện

Một hồ sơ nghiệp vụ có thể trải qua nhiều quyết định; một quyết định có thể có nhiều lần gửi hoặc nhiều sự kiện ghi nhận. Nếu trộn các đơn vị này, tỷ lệ sai và thời gian chờ sẽ khó diễn giải.

Cấu trúc dữ liệu đề xuất:

| Nhóm thông tin | Nội dung cần liên kết khi phù hợp |
|---|---|
| Hồ sơ | Mã hồ sơ hoặc đối tượng nghiệp vụ; loại quy trình |
| Phiên bản đầu vào | Số tiền, tình trạng chứng từ đã xác minh, thời điểm hiệu lực, phiên bản dữ kiện |
| Quyết định | Định danh quyết định/lần đánh giá, quy tắc áp dụng, kết quả chọn |
| Thực hiện | Người hoặc dịch vụ thực hiện, vai trò và bằng chứng quyền tại thời điểm đó |
| Sự kiện | Mã sự kiện, loại sự kiện, nguồn phát sinh, liên kết hồ sơ/quyết định |
| Thời gian | Thời điểm nghiệp vụ, thời điểm nhận và thời điểm ghi nhận nếu có |
| Sửa và ngoại lệ | Kết quả trước/sau, lý do, căn cứ được phép và liên kết với lần cũ |
| Hiệu lực nghiệp vụ | Bằng chứng từ hệ thống nguồn về trạng thái hoặc giao dịch đã có hiệu lực |
| Chất lượng | Trường thiếu, xung đột, nguồn đối chiếu và kết luận xác minh |

Không phải mọi hệ thống đều có sẵn tất cả trường. BA cần ghi rõ khả năng truy vết thực tế, quyền sử dụng dữ liệu và phần chưa đáp ứng được, thay vì điền giá trị suy đoán. Chỉ thu thập thông tin cần thiết và trong phạm vi được cho phép.

### 4.2. Tái dựng theo dữ kiện đúng thời điểm

Trình tự đề xuất để kiểm tra một quyết định:

1. Xác định hồ sơ và quyết định đang được đánh giá.
2. Lấy phiên bản quy tắc áp dụng tại thời điểm đó.
3. Lấy dữ kiện đầu vào có hiệu lực tại thời điểm quyết định.
4. Tính hoặc xác định kết quả kỳ vọng theo chuẩn.
5. Đối chiếu kết quả thực tế, người thực hiện và thứ tự bước.
6. Kiểm tra hiệu lực nguồn, sửa đổi và hậu quả đã được xác nhận.
7. Ghi kết luận cùng độ đầy đủ của bằng chứng.

Đối với quy tắc xác định như chọn cấp theo số tiền, cùng bộ đầu vào hợp lệ và cùng phiên bản quy tắc phải cho cùng cấp kỳ vọng. Nếu kết quả khác, cần kiểm tra logic, dữ liệu, phiên bản hoặc ngoại lệ có căn cứ; không tự kết luận nguyên nhân là “người dùng thao tác sai”.

### 4.3. Làm sạch mà không xóa lịch sử

Đề xuất kiểm tra dữ liệu trước khi tính chỉ số:

- Tách hồ sơ thử, dữ liệu mô phỏng và sự kiện kỹ thuật khỏi tập nghiệp vụ nếu định nghĩa chỉ số yêu cầu.
- Nhận biết thông điệp gửi lại theo định danh phù hợp; giữ khả năng đếm lượt nhận riêng.
- Không dùng thao tác xóa bản trùng để làm biến mất một hiệu lực nghiệp vụ trùng nếu hiệu lực đó thực sự đã xảy ra.
- Chuẩn hóa múi giờ và ý nghĩa từng mốc thời gian; không mặc định thời điểm nhận là thời điểm nghiệp vụ.
- Liên kết lần bổ sung hoặc sửa với lịch sử cũ; không coi mọi bản ghi mới là một hồ sơ độc lập.
- Giữ tình trạng chưa rõ khi nguồn xung đột hoặc chưa đối soát được.

Nếu một phiếu được bổ sung rồi đánh giá lại, BA phải chọn rõ đơn vị: lần tiếp nhận, lần quyết định, vòng đủ điều kiện hay toàn bộ hồ sơ. Không thay đơn vị giữa tử số và mẫu số.

## 5. Ví dụ đối chiếu và tính tỷ lệ sai cấp

### 5.1. Tập 12 phiếu giả lập

Đề xuất đánh giá lần chuyển cấp đầu tiên của mỗi phiếu trong một kỳ quan sát giả lập. Tập dưới có 12 phiếu, mỗi phiếu một phiên bản đầu vào đang xét. Dữ kiện tiền và chứng từ là dữ kiện đã được xác nhận tại thời điểm lần chuyển đó.

Riêng T03–T12 đều hợp lệ về tiền và đủ chứng từ. Có bằng chứng bước chuyển cấp đầu tiên đã được thực hiện cho cả 10 phiếu này; T12 thiếu dữ liệu cho biết cấp được chuyển đến. Bảng là trích đoạn đối chiếu quyết định, không cung cấp toàn bộ nhật ký để chứng minh mọi bước của quy trình.

| Phiếu | Số tiền, đồng | Chứng từ tại lần đang xét | Lần chuyển cấp đầu tiên thực tế | Thông tin bổ sung |
|---|---:|---|---|---|
| T01 | 0 | Đủ | Giám đốc | Có bằng chứng đã chuyển |
| T02 | 19.000.000 | Thiếu | Trưởng bộ phận | Sau đó mới trả lại bổ sung |
| T03 | 19.999.999 | Đủ | Trưởng bộ phận | Kết quả cấp được xác nhận |
| T04 | 20.000.000 | Đủ | Trưởng bộ phận | Sau đó sửa sang giám đốc |
| T05 | 20.000.001 | Đủ | Giám đốc | Kết quả cấp được xác nhận |
| T06 | 5.000.000 | Đủ | Trưởng bộ phận | Kết quả cấp được xác nhận |
| T07 | 35.000.000 | Đủ | Giám đốc | Kết quả cấp được xác nhận |
| T08 | 12.000.000 | Đủ | Trưởng bộ phận | Kết quả cấp được xác nhận |
| T09 | 22.000.000 | Đủ | Giám đốc | Kết quả cấp được xác nhận |
| T10 | 9.000.000 | Đủ | Trưởng bộ phận | Kết quả cấp được xác nhận |
| T11 | 60.000.000 | Đủ | Giám đốc | Kết quả cấp được xác nhận |
| T12 | 7.000.000 | Đủ | Chưa xác định cấp | Thiếu phần kết quả trong lịch sử |

### 5.2. Phân loại trước khi tính

- **T01:** tiền không phải số nguyên dương; việc đã chuyển cấp vi phạm kiểm soát tiền.
- **T02:** tiền hợp lệ nhưng thiếu chứng từ; việc chọn/chuyển cấp trước khi trả bổ sung vi phạm thứ tự kiểm soát.
- **T04:** đủ điều kiện chọn cấp, nhưng đúng 20 triệu đồng phải chuyển giám đốc; lần đầu chuyển trưởng bộ phận là sai cấp.
- **T03 và T05–T11:** cấp đầu tiên đúng theo dữ kiện đã cho.
- **T12:** đủ điều kiện, nhưng chưa xác định được cấp thực tế; chưa kết luận đúng hay sai cấp.

T01 và T02 không thuộc tập **đủ điều kiện chọn cấp**. Không gán cho chúng một “cấp kỳ vọng” dựa trên số tiền để đưa vào cùng phép tính sai cấp của tập đủ điều kiện. Tuy vậy, không được bỏ chúng khỏi báo cáo: đây là hai sai lệch kiểm soát quan trọng.

### 5.3. Công thức và kết quả

Đề xuất định nghĩa:

> Tỷ lệ sai cấp lần đầu quan sát được = số phiếu đủ điều kiện có lần chuyển đầu sai cấp / số phiếu đủ điều kiện xác định được cấp ở lần chuyển đầu.

Trong 10 phiếu đủ điều kiện T03–T12:

- Xác định được cấp đầu tiên của 9 phiếu.
- Có 8 phiếu đúng cấp, 1 phiếu sai cấp.
- Có 1 phiếu chưa rõ cấp.

Do đó:

- **Sai cấp quan sát được:** 1/9 ≈ **11,11%**.
- **Độ bao phủ xác định cấp:** 9/10 = **90%**.
- **Chưa rõ:** 1/10 phiếu đủ điều kiện.

Không công bố 1/10 = 10% là tỷ lệ sai chính xác của toàn bộ tập, vì kết quả T12 chưa biết. Không công bố 0 lỗi chỉ vì T04 cuối cùng đã sang giám đốc.

Có thể nói “đã xác nhận ít nhất một sai lệch kiểm soát tại T01, T02 và T04”. Chưa thể từ bảng này tính tỷ lệ tuân thủ **toàn bộ quy trình** của 12 phiếu, vì chưa có đủ dấu vết thứ tự, vai trò và hiệu lực của mọi bước.

### 5.4. Viết bản định nghĩa chỉ số

Một bản định nghĩa đề xuất cho chỉ số trên cần ghi:

| Thành phần | Định nghĩa trong ví dụ |
|---|---|
| Câu hỏi | Lần chuyển đầu của phiếu đủ điều kiện có chọn đúng cấp không? |
| Đơn vị | Một phiếu, một phiên bản đầu vào, lần chuyển đầu đang xét |
| Điều kiện vào tập | Tiền là số nguyên dương, chứng từ đã được xác minh đủ |
| Kết quả kỳ vọng | Trưởng bộ phận dưới 20 triệu; giám đốc từ 20 triệu |
| Tử số | Phiếu xác định được cấp đầu tiên và cấp đó sai |
| Mẫu số tính tỷ lệ quan sát | Phiếu đủ điều kiện xác định được cấp đầu tiên |
| Bao phủ | Số xác định được cấp / tổng phiếu đủ điều kiện trong phạm vi |
| Sửa sau đó | Giữ lần đầu; liên kết các lần sửa và kết quả sau |
| Giới hạn | Chưa đo đầy đủ thẩm quyền cá nhân, thời gian và toàn bộ thứ tự bước |

Nếu sau này chọn đơn vị “mỗi vòng tiếp nhận sau bổ sung”, phải đổi mô tả và xử lý liên kết vòng lặp. Không so trực tiếp với tỷ lệ theo phiếu ở đây như thể không thay đổi định nghĩa.

## 6. Đánh giá chất lượng quyết định ngoài đúng cấp

### 6.1. Đúng logic là một chiều của chất lượng

Bộ khía cạnh sau là **khung đánh giá đề xuất** cho bài học, không phải một thang điểm chuẩn áp dụng sẵn:

| Khía cạnh | Bằng chứng cần xem |
|---|---|
| Đầu vào phù hợp | Dữ kiện đầy đủ, nguồn đáng tin, đúng phiên bản và thời điểm |
| Logic đúng | Kết quả phù hợp quy tắc áp dụng, kể cả ranh giới và điều kiện chặn |
| Thẩm quyền đúng | Cấp và người ra quyết định có quyền tương ứng tại thời điểm đó |
| Kịp thời | Các mốc chờ/xử lý đúng định nghĩa; đối chiếu cam kết nếu đã có |
| Giải thích được | Truy ra dữ kiện, quy tắc và căn cứ chọn kết quả |
| Nhất quán | Các ca tương đương theo tiêu chí đã xác định được xử lý nhất quán |
| Có hiệu lực đúng | Không chỉ có phản hồi kỹ thuật; kết quả nguồn được xác nhận |
| Hậu quả phù hợp | Công việc làm lại, kết quả nghiệp vụ và giá trị được đo với thời gian phù hợp |

Một tỷ lệ chọn đúng cấp không tự chứng minh người duyệt thực tế có quyền, quyết định nội dung là đúng hoặc giao dịch sau đó đã thành công. Cần báo cáo phạm vi mà chỉ số thực sự bao phủ.

Không nên gộp các khía cạnh thành điểm tổng hợp nếu chưa thống nhất trọng số và điều kiện không được phép bù trừ. Thao tác nhanh không bù được chuyển phiếu thiếu chứng từ; điểm giải thích cao không bù được người không có thẩm quyền.

### 6.2. Quyết định đúng theo đầu vào nào?

Hai ví dụ độc lập giả lập:

- **Q1:** lúc chuyển, số tiền được xác nhận là 19 triệu đồng và chứng từ đủ; phiếu được chuyển trưởng bộ phận. Sau đó số tiền thay đổi thành 21 triệu đồng. Không dùng giá trị 21 triệu để kết luận lần chuyển trước sai. Cần xem quy trình đánh giá lại khi dữ kiện đổi.
- **Q2:** nguồn có thẩm quyền xác nhận tiền lúc quyết định là 20 triệu đồng, nhưng thành phần chọn cấp nhận nhầm 19 triệu đồng và chọn trưởng bộ phận. Logic chọn cấp có thể nhất quán với đầu vào sai đã nhận, nhưng kết quả nghiệp vụ vẫn sai so với dữ kiện đúng. Cần truy nguyên lỗi cung cấp/chuyển đổi dữ liệu, không chỉ xem công thức chọn cấp.

Đối chiếu tốt phân biệt **dữ kiện đúng của nghiệp vụ**, **dữ kiện thành phần quyết định đã sử dụng** và **đầu ra thực tế**. Khi chưa xác định được nguồn nào có thẩm quyền, kết luận nên giữ phần chưa rõ và nêu bước xác minh.

### 6.3. Quyết định và hậu quả không đồng nhất

Một kết quả thuận lợi sau đó không làm cho quyết định bỏ qua kiểm soát trở thành đúng. Ngược lại, khi quyết định có yếu tố bất định, kết quả bất lợi không tự chứng minh cách ra quyết định ban đầu là sai; cần xét thông tin và phương pháp có sẵn lúc đó.

Trong tình huống chọn cấp của bài này, quy tắc là xác định: mốc 20 triệu không phụ thuộc kết quả thuận lợi hay bất lợi về sau. BA không nên viện dẫn kết quả cuối để bỏ qua lỗi ranh giới.

Với các quyết định nhiều tiêu chí như chọn CRM hoặc nhà cung cấp, cần lưu tiêu chí, bằng chứng và giả định tại thời điểm lựa chọn, rồi đo hậu quả sau triển khai theo thời gian thích hợp. Những hồ sơ chưa đủ thời gian quan sát kết quả không nên bị gán kết luận cuối cùng.

### 6.4. Ngoại lệ và can thiệp thủ công

Một lần sửa thủ công cần được liên kết với quyết định cũ để biết điều gì đã thay đổi và vì sao. Đề xuất ghi người thực hiện, thời điểm, lý do, căn cứ quyền và hiệu lực nguồn.

Dữ kiện của bài không quy định ủy quyền hay quyền bỏ qua điều kiện tiền/chứng từ. Không tự coi “đã được đồng ý bằng lời” là một ngoại lệ hợp lệ. Nếu tổ chức có cơ chế ngoại lệ riêng, cần lấy đúng nội dung, phạm vi và phiên bản được áp dụng để đối chiếu; không tự sáng tạo cơ chế đó trong báo cáo.

Tỷ lệ can thiệp thủ công cao có thể là dấu hiệu cần xem xét nhưng chưa đủ để kết luận tự động hóa kém. Cần phân loại mục đích: bổ sung dữ liệu, sửa lỗi, xử lý ca ngoài phạm vi hoặc thực hiện ngoại lệ thực sự được phép.

## 7. Đo thời gian chờ mà không che mất sai lệch

### 7.1. Chọn điểm đầu và điểm cuối

Đề xuất trong ví dụ này:

> Thời gian chờ duyệt bắt đầu khi phiếu có tiền hợp lệ, chứng từ đã xác minh đủ và được ghi nhận vào hàng đợi duyệt; kết thúc khi người có thẩm quyền bắt đầu xử lý.

Đây là định nghĩa đo đề xuất. Nó không bao gồm thời gian người gửi chuẩn bị chứng từ trước khi đủ điều kiện, không phải thời gian duyệt xong và không phải thời gian tới khi chi tiền.

Nếu phiếu bị chuyển sai rồi sửa, cần giữ mốc vào hàng đợi ban đầu của vòng đang xét để nhìn thấy chờ phát sinh; không tự đặt lại đồng hồ ở lần sửa cho đẹp số liệu. Có thể đo thêm từng chặng chuyển lại nhưng phải công bố cách phân đoạn, tránh cộng trùng các khoảng.

Mốc “bắt đầu xử lý” cần bằng chứng theo định nghĩa đã thống nhất. Mở màn hình hoặc nhận thông báo chưa tự chứng minh người có thẩm quyền đã bắt đầu công việc.

### 7.2. Bộ dữ liệu chờ độc lập giả lập

Các mốc dưới cùng ngày, cùng múi giờ, đo thời gian trôi qua; chốt dữ liệu lúc **11:00**. Mỗi phiếu có một vòng chờ đang xét. Không cộng tập này với 12 phiếu ở mục 5.

| Phiếu | Vào hàng đợi | Bắt đầu xử lý đúng thẩm quyền | Tình trạng xác nhận tại 11:00 |
|---|---|---|---|
| W1 | 08:00 | 08:30 | Đã bắt đầu |
| W2 | 08:10 | 09:40 | Đã bắt đầu |
| W3 | 08:10 | Chưa có | Được xác nhận còn chờ |
| W4 | 08:20 | Thiếu dữ liệu | Chưa rõ tình trạng |

Kết quả:

- W1 có chờ đã kết thúc: **30 phút**.
- W2 có chờ đã kết thúc: **90 phút**.
- Trung bình chờ của **2 vòng đã có điểm kết thúc quan sát được**: (30 + 90)/2 = **60 phút**.
- W3 có tuổi chờ còn mở tại 11:00: **170 phút**, chưa có thời gian chờ kết thúc.
- W4 chưa xác định được thời gian chờ kết thúc hoặc tình trạng còn chờ; không gán 0 và không tự xếp vào đang chờ.

Không lấy 30, 90 và 170 để tính “trung bình chờ của phiếu đã được xử lý”. Không suy từ trung bình của hai vòng đã kết thúc rằng mọi phiếu đều chờ khoảng một giờ. Nếu chỉ nhìn các vòng đóng, phần đang chờ lâu có thể bị bỏ sót.

Nếu tổ chức muốn đo theo giờ làm việc hoặc đối chiếu cam kết thời gian, cần có lịch làm việc và ngưỡng áp dụng đã thống nhất. Đề bài chưa cho các dữ kiện đó, nên chưa tính tỷ lệ vi phạm cam kết.

### 7.3. Đọc đồng thời tốc độ và chất lượng

Đề xuất báo cáo cùng nhau:

- Số vòng đã kết thúc, phân bố chờ khi dữ liệu đủ và tuổi của vòng còn mở.
- Số thiếu hoặc xung đột mốc thời gian.
- Tỷ lệ sai cấp với độ bao phủ.
- Vi phạm kiểm soát tiền/chứng từ.
- Số lần chuyển lại, can thiệp và công việc làm lại theo định nghĩa.

Một quy trình có thời gian chờ thấp hơn vì bỏ kiểm tra chứng từ chưa phải cải thiện. Một quy trình giữ đúng kiểm soát nhưng chờ lâu cần được phân tích năng lực xử lý, bàn giao và hệ thống, thay vì kết luận quy tắc phải bị bỏ.

## 8. Từ sai lệch đến hành động có thể kiểm chứng

### 8.1. Tách quan sát khỏi giả thuyết nguyên nhân

Ví dụ đề xuất từ dữ liệu đã có:

| Phát hiện | Điều đã biết | Giả thuyết hoặc nội dung cần kiểm tra |
|---|---|---|
| T01 đã chuyển dù tiền bằng 0 | Kiểm soát tiền không chặn được lần xử lý này | Bước kiểm tra bị bỏ, logic sai, đường đi khác hay vấn đề triển khai? |
| T02 chuyển trước khi trả bổ sung | Sai thứ tự kiểm soát chứng từ | Giao diện cho phép, cấu hình luồng hay thao tác ngoài luồng? |
| T04 sai ở đúng 20 triệu | Kết quả lần đầu sai cấp | So sánh dùng sai dấu, dữ kiện bị đổi hoặc sai phiên bản? |
| T12 thiếu cấp trong lịch sử | Chưa đánh giá được cấp đầu tiên | Thiếu ghi nhận, lỗi liên kết hay trễ dữ liệu? |
| W3 còn chờ 170 phút tại mốc chốt | Có vòng chờ mở đã được xác nhận | Tồn việc, sai bàn giao, chưa có người xử lý hay nguyên nhân khác? |

Bảng không chứng minh các giả thuyết đã xảy ra. Cần nguồn bổ sung phù hợp: đối chiếu cấu hình, lịch sử phiên bản, dấu vết hệ thống, quan sát tác vụ hoặc trao đổi với người chịu trách nhiệm.

### 8.2. Gắn hành động với bằng chứng và người phụ trách

Các hành động sau là đề xuất, cần điều chỉnh theo cơ cấu thực tế:

| Hành động đề xuất | Vai trò phối hợp | Cách xác minh sau thay đổi |
|---|---|---|
| Rà lại điều kiện chặn tiền và chứng từ trên các đường tiếp nhận | BA, chủ quy trình, nhóm thực hiện giải pháp | Ca tiền 0, âm, không nguyên; ca thiếu chứng từ không đi tới chọn cấp |
| Làm rõ và kiểm tra ranh giới 20 triệu | Chủ quy tắc, BA, nhóm thực hiện giải pháp | Dưới mốc, đúng mốc và trên mốc cho đúng cấp với đầu vào đủ điều kiện |
| Bổ sung khả năng truy vết phần kết quả bị thiếu | Chủ dữ liệu, đơn vị vận hành tích hợp | Độ bao phủ tăng và kết quả có thể đối soát với nguồn |
| Phân tích chặng chờ và chuyển lại | Chủ quy trình, người quản lý hàng đợi | Mốc chờ có ý nghĩa, tồn mở được theo dõi, không che sai cấp |

Không nên tự chọn “đào tạo thêm” cho mọi sai lệch. Nếu quy tắc được mã hóa sai, chỉ hướng dẫn người dùng chưa xử lý gốc vấn đề. Nếu dữ liệu nguồn sai, sửa bảng quyết định theo dữ liệu lỗi có thể làm sai thêm các ca khác.

### 8.3. So sánh trước–sau với phạm vi nhất quán

Đề xuất kiểm tra trước khi tuyên bố cải thiện:

- Cùng định nghĩa hồ sơ, lần quyết định, điều kiện đủ và mốc chờ.
- Phân biệt nhóm dưới 20 triệu với nhóm từ 20 triệu nếu cơ cấu phiếu thay đổi.
- Xem khác biệt về kênh, vai trò, lượng việc, độ phức tạp và thời gian vận hành.
- Công bố độ bao phủ dữ liệu, số còn mở, số chưa rõ và số được sửa thủ công.
- Ghi các thay đổi cùng kỳ như nhân sự, quy tắc, tích hợp hoặc phân công.

Một tỷ lệ sai cấp giảm trong kỳ có nhiều phiếu đơn giản hơn chưa đủ chứng minh thay đổi tạo ra kết quả đó. So sánh trước–sau cung cấp bằng chứng mô tả; muốn khẳng định nhân quả cần thiết kế đánh giá và bằng chứng phù hợp.

Nếu đặt mục tiêu, ghi rõ đó là mục tiêu đề xuất, ai thống nhất và căn cứ lựa chọn. Không tự áp một ngưỡng thời gian hoặc một tỷ lệ “chấp nhận được” chung cho mọi quy trình.

## 9. Áp dụng cho các ca quyết định và bàn giao độc lập

Các tình huống sau độc lập với nhau, với tập T01–T12 và với tập W1–W4. Không cộng số hồ sơ, sự kiện hoặc tỷ lệ giữa các ca để tạo một chỉ số chung.

### 9.1. Hoàn tiền: quyết định một ý định, không tạo hiệu lực theo số lần gửi

Dữ kiện giả lập: đơn hàng trị giá **900.000 đồng** có hai ý định hoàn tiền, lần lượt **300.000 đồng** và **200.000 đồng**. Yêu cầu của lần hoàn thứ hai được gửi trùng.

Nếu hai ý định đều được thực hiện đúng một lần và nguồn giao dịch xác nhận hiệu lực:

- Tổng đã hoàn: 300.000 + 200.000 = **500.000 đồng**.
- Phần giá trị đơn hàng còn lại: 900.000 − 500.000 = **400.000 đồng**.
- Bản gửi trùng không tạo thêm một ý định hoàn 200.000 đồng.

Đề xuất đánh giá quy trình theo các lớp: ý định nghiệp vụ, lần gửi/nhận và hiệu lực giao dịch. Nếu nhật ký xác nhận nhận lần thứ nhất một lần và lần thứ hai hai lần, có ba lượt nhận nhưng chỉ hai ý định nghiệp vụ.

Cần đối chiếu mã đơn, định danh ý định/yêu cầu và nguồn giao dịch. Hai yêu cầu có cùng số tiền chưa tự chứng minh chúng là một ý định; số tiền không phải khóa định danh đủ dùng.

Một phản hồi “đã nhận yêu cầu” chưa chứng minh tiền đã hoàn; một kết quả chưa rõ cũng chưa chứng minh yêu cầu thất bại. **Đề xuất** đối soát theo cùng ý định và cơ chế chống lặp đã thống nhất, thay vì tự tạo yêu cầu mới không liên kết khi kết quả cũ chưa rõ.

Nếu bản gửi trùng thực sự tạo thêm một hiệu lực, phải ghi đó là sai lệch nghiệp vụ cần xử lý theo quy trình được phép; không xóa lượt nhật ký rồi báo cáo như chưa xảy ra. Bài học chỉ phân tích dữ liệu giả lập, không thực hiện hoàn tiền thật.

### 9.2. Fit-Gap: chất lượng quyết định chọn giữa hai CRM

Bài Fit-Gap so sánh đúng **hai phương án CRM-A và CRM-B**. Đề xuất đánh giá việc lựa chọn theo các yêu cầu và quy trình To-Be cùng phiên bản.

Với mỗi yêu cầu, cần ghi bằng chứng và phân loại thích hợp, chẳng hạn đáp ứng trực tiếp, cần cấu hình, cần tùy biến hoặc chưa có bằng chứng. Các nhãn này là cách trình bày đề xuất, không khẳng định năng lực thật của sản phẩm.

Quyết định có chất lượng cần cho thấy:

- Hai phương án được so với cùng yêu cầu và tiêu chí.
- Bằng chứng là trình diễn, tài liệu, thử nghiệm hay xác nhận khác, với giới hạn rõ.
- Khoảng trống tác động thế nào tới quy trình, dữ liệu, trách nhiệm và chi phí dự kiến.
- Giả định, ràng buộc và phương án xử lý khoảng trống đã được xem xét ra sao.

Không suy từ bản mẫu sang khả năng vận hành thực tế nếu chưa có chứng minh. Khi còn thiếu bằng chứng, chi phí, tiêu chí ưu tiên hoặc trọng số cần thiết, chưa thể khẳng định CRM nào thắng. Việc giữ một kết luận “chưa đủ cơ sở chọn” có thể phù hợp hơn một điểm số được tự điền.

Sau triển khai, có thể đo quy trình thực tế và đối chiếu những lợi ích đã dự kiến; cần giữ dấu vết giả định ban đầu để biết sai khác do sản phẩm, cách triển khai hay điều kiện đã đổi. Không dùng kết quả biết về sau để sửa hồ sơ lựa chọn ban đầu thành điều lúc đó chưa biết.

### 9.3. Nhà cung cấp: điều kiện bắt buộc trước điểm số

Bài lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập với bài Fit-Gap**, ký hiệu NCC1, NCC2 và NCC3.

Giả lập bổ sung để minh họa:

| Hồ sơ | Bằng chứng điều kiện bắt buộc trong lần đang xét | Cách xử lý |
|---|---|---|
| NCC1 | Đã chứng minh đáp ứng | Được vào vòng chấm điểm |
| NCC2 | Chưa chứng minh đủ | Loại khỏi vòng chấm điểm |
| NCC3 | Đã chứng minh đáp ứng | Được vào vòng chấm điểm |

Đề bài không cung cấp nội dung điều kiện bắt buộc cụ thể. Không tự khẳng định một chứng chỉ, giấy phép hoặc mức năng lực nhất định là yêu cầu có thật. Bảng chỉ minh họa trạng thái bằng chứng giả lập.

NCC2 không được dùng giá thấp hoặc điểm trình diễn để bù điều kiện chưa chứng minh. Chỉ chấm những hồ sơ qua điều kiện bắt buộc, theo tiêu chí và trọng số đã thống nhất. Vì bài chưa cung cấp điểm và trọng số, chưa thể xếp hạng NCC1 với NCC3.

Nếu quy trình cho phép bổ sung bằng chứng và đánh giá lại, cần giữ kết quả lần trước, dữ kiện bổ sung, thời điểm và căn cứ lần mới. Không ghi đè lịch sử thành “luôn đủ điều kiện”. Việc được phép bổ sung cũng không tự đồng nghĩa đã đáp ứng.

Đánh giá quy trình lựa chọn cần xem điều kiện được kiểm tra trước điểm số chưa, tiêu chí có được áp dụng nhất quán không và kết quả có truy ra bằng chứng hay không.

### 9.4. API giao hàng: thứ tự nhận không phải thứ tự nghiệp vụ

Giả lập bổ sung: nguồn xác nhận vận đơn **WB001** có các sự kiện nghiệp vụ theo trình tự **E1 → E2 → E3**. Hệ thống nhận lần lượt **E1, E3, E3, E2**.

Theo khóa ghép **(mã vận đơn, mã sự kiện)**:

- Có **4 lượt nhận** và **3 định danh sự kiện duy nhất**.
- E3 có một bản gửi trùng.
- E2 đến muộn so với E3.
- Sau lượt cuối, tập đã nhận không thiếu sự kiện nào trong tập E1, E2, E3 đã được nguồn xác nhận.

Đây mới là kết luận về **nhận sự kiện**. Muốn kết luận quy trình xử lý đúng cần đối chiếu thêm sự kiện đã được áp dụng, trạng thái đích và hiệu lực liên quan. Nếu quy tắc nguồn xác nhận E3 là bước sau và không có quy tắc khác cho phép, E2 đến muộn không được làm tiến độ lùi về bước trước.

Trình tự trong ví dụ được biết nhờ nguồn xác nhận, không suy từ tên E1/E2/E3 hoặc thời điểm mạng. Nếu hai thông điệp cùng khóa có nội dung khác nhau, cần phân loại xung đột và xác minh, không mặc nhiên bỏ một bản như bản sao hợp lệ.

Với sự kiện có khả năng thất lạc, cần có tập kỳ vọng từ nguồn và thời hạn hoặc mốc đối soát đã thống nhất. “Chưa thấy E2” trước mốc đối soát chưa đủ để kết luận mất E2. Thông điệp đã đến nhưng thiếu mã sự kiện là vấn đề dữ liệu và truy vết, khác với sự kiện không đến.

Đề xuất giữ riêng thời điểm nghiệp vụ và thời điểm nhận khi nguồn cung cấp được; đối soát theo mã vận đơn và mã sự kiện. Không tự đặt tên trạng thái, cách thông báo hoặc cam kết thời gian vì đề bài chưa cung cấp những nội dung đó.

## 10. Viết kết luận để quyết định bước tiếp theo

Một kết luận hữu ích nên cho người đọc biết:

1. Đã đối chiếu quy trình, quyết định, phiên bản và giai đoạn nào.
2. Dữ liệu bao phủ đến đâu; phần nào còn mở hoặc chưa rõ.
3. Sai lệch nào đã được xác nhận, hậu quả nào đã được chứng minh.
4. Nguyên nhân nào còn là giả thuyết.
5. Đề xuất sửa điều gì, ai phối hợp và cách kiểm tra lại.

Ví dụ kết luận giả lập từ mục 5:

> Trong 10 phiếu đủ điều kiện chọn cấp, đã xác định được cấp đầu tiên của 9 phiếu, gồm 8 đúng và 1 sai. Sai cấp quan sát được là 1/9, khoảng 11,11%, với độ bao phủ 9/10. Phiếu đúng 20 triệu đồng đã được sửa sang giám đốc nhưng vẫn có lỗi lần đầu. Ngoài tập đủ điều kiện, đã xác nhận một phiếu tiền bằng 0 vẫn được chuyển và một phiếu thiếu chứng từ được chuyển trước khi trả bổ sung. Bảng chưa đủ để kết luận mức tuân thủ toàn bộ quy trình. Đề xuất rà đường kiểm soát đầu vào, ranh giới 20 triệu và phần lịch sử bị thiếu.

Không thay câu cuối bằng “quy trình đạt 90% chất lượng”: 90% trong ví dụ là độ bao phủ xác định cấp, không phải chất lượng hoặc tuân thủ.

Các lỗi diễn giải thường gặp:

- Nhìn trạng thái cuối rồi xóa ý nghĩa của lần chuyển sai.
- Tính sai cấp trên cả phiếu chưa đủ điều kiện nhưng không đổi tên chỉ số.
- Coi thiếu nhật ký là đã chứng minh bỏ bước hoặc tự tính là đúng.
- Dùng dữ kiện mới để đánh giá quyết định cũ.
- Gộp xác định cấp đúng với phê duyệt nội dung đúng.
- Gộp tuổi chờ còn mở với thời gian chờ đã kết thúc.
- Xem mọi vòng bổ sung là lỗi hoặc mọi can thiệp thủ công là ngoại lệ hợp lệ.
- Đánh đồng lượt gửi/nhận với hiệu lực nghiệp vụ.
- Dùng điểm số để bù điều kiện bắt buộc.
- Khẳng định nguyên nhân hoặc tác động cải thiện khi mới có một tương quan mô tả.

## 11. Bài tập thực hành

Các bài tập chỉ dùng dữ liệu giả lập trong bài. Hãy tự làm trước khi xem gợi ý tại mục 12.

### Bài 1. Dựng chuẩn và kiểm tra ranh giới

Cho các đầu vào sau:

| Ca | Tiền, đồng | Chứng từ |
|---|---:|---|
| A | -1 | Đủ |
| B | 100,5 | Đủ |
| C | 19.999.999 | Thiếu |
| D | 19.999.999 | Đủ |
| E | 20.000.000 | Đủ |
| F | 20.000.001 | Đủ |
| G | 20.000.000 | Chưa xác minh được |

1. Ghi kết quả kỳ vọng và điều kiện phải kiểm tra trước của từng ca.
2. Giải thích tại sao chọn sẵn cấp cho C rồi trả lại bổ sung không tuân thủ quy tắc.
3. Với G, nêu phần đề bài đã biết và phần bạn cần đề xuất/thống nhất thêm.
4. Nêu hai loại bằng chứng giúp kiểm tra đúng thứ tự, thay vì chỉ kiểm tra kết quả cuối.

### Bài 2. Tính sai cấp và giới hạn kết luận

Dùng tập T01–T12:

1. Xác định tập đủ điều kiện, số xác định được cấp, số đúng, số sai và số chưa rõ.
2. Tính tỷ lệ sai cấp quan sát được và độ bao phủ.
3. Giải thích cách ghi nhận T01, T02 và T04.
4. Nhận định “quy trình tuân thủ 90%” có đúng không? Còn thiếu bằng chứng gì để đánh giá toàn bộ quy trình?

### Bài 3. Tái dựng quyết định theo thời điểm

Dùng Q1 và Q2 ở mục 6:

1. Quyết định ban đầu của Q1 có sai vì giá trị sau đó tăng lên 21 triệu đồng không?
2. Với Q2, việc thành phần chọn cấp tính đúng theo đầu vào 19 triệu đồng có đủ để gọi quyết định nghiệp vụ đúng không?
3. Lập danh sách dữ kiện cần lấy để phân biệt lỗi quy tắc, lỗi dữ liệu và thiếu bằng chứng.
4. Nếu có can thiệp thủ công, cần giữ gì trong lịch sử?

### Bài 4. Đánh giá chờ và cải thiện

Dùng W1–W4:

1. Tính chờ đã kết thúc của W1, W2 và trung bình của hai vòng đó.
2. Tính tuổi chờ W3 tại 11:00; xử lý W4 thế nào?
3. Có thể kết luận mọi phiếu đều chờ trung bình 60 phút hoặc W3 vi phạm cam kết không?
4. Một thay đổi làm chờ giảm nhưng tăng phiếu thiếu chứng từ được chuyển. Hãy viết cách đánh giá thay đổi đó và đề xuất phép đo lại.

### Bài 5. Đối chiếu các tình huống độc lập

1. Với đơn 900.000 đồng và hai ý định hoàn 300.000, 200.000 đồng, bản gửi trùng của ý định thứ hai phải được xử lý trong cách đếm thế nào? Kết quả tiền kỳ vọng là bao nhiêu khi hai ý định có hiệu lực đúng một lần?
2. Với CRM-A và CRM-B, cần lưu bằng chứng và giả định gì để đánh giá chất lượng lựa chọn? Khi thiếu dữ kiện, có nên tự chọn bên thắng không?
3. Trong ba hồ sơ NCC1–NCC3, ai được chấm điểm? Giá thấp có bù việc chưa chứng minh điều kiện bắt buộc không?
4. Với WB001 nhận E1, E3, E3, E2, hãy tính lượt nhận, định danh duy nhất; chỉ ra gửi trùng, đến muộn và giới hạn kết luận.
5. Nếu còn chưa thấy một sự kiện kỳ vọng, cần dữ kiện nào trước khi gọi là thất lạc?

### Bài 6. Viết phát hiện và kế hoạch hành động

Từ tập T01–T12, chọn hai sai lệch đã xác nhận và một khoảng trống dữ liệu. Với mỗi mục, viết:

- Quan sát và phiên bản quy tắc làm chuẩn.
- Phạm vi ảnh hưởng đã biết, nội dung chưa biết.
- Giả thuyết cần kiểm chứng, tránh viết như nguyên nhân đã xác nhận.
- Hành động, vai trò phối hợp được đề xuất và bằng chứng kiểm tra sau thay đổi.

Kết thúc bằng một đoạn báo cáo ngắn có tử số/mẫu số và giới hạn kết luận. Không tự thêm dữ liệu thực tế hoặc kết quả cải thiện chưa đo.

## 12. Gợi ý đáp án tự đối chiếu

### Bài 1

- A và B không phải số nguyên dương; dừng ở kiểm tra tiền, không chọn cấp.
- C có tiền hợp lệ nhưng thiếu chứng từ; trả lại bổ sung trước khi chọn cấp.
- D hợp lệ, đủ chứng từ và dưới 20 triệu đồng; chọn trưởng bộ phận.
- E và F hợp lệ, đủ chứng từ, từ 20 triệu đồng; chọn giám đốc.
- G chưa xác minh được chứng từ. Không tự gán là đủ. Có thể đề xuất giữ để xác minh và thống nhất cách xử lý, nhưng cần nêu rõ đây là bổ sung của người làm.

Chọn cấp trước rồi mới trả C vi phạm thứ tự bắt buộc dù chưa có quyết định duyệt nội dung. Bằng chứng có thể gồm lịch sử bước gắn cùng hồ sơ/phiên bản dữ kiện và dấu vết chọn cấp có thời điểm, kết hợp xác nhận từ nguồn liên quan. Mốc thời gian không rõ ý nghĩa hoặc không đồng bộ cần được xử lý trước khi suy thứ tự.

### Bài 2

1. Đủ điều kiện: **T03–T12, 10 phiếu**. Xác định cấp đầu: **9**. Đúng: **8**. Sai: **1**, là T04. Chưa rõ: **1**, là T12.
2. Sai cấp quan sát: 1/9 ≈ **11,11%**. Bao phủ: 9/10 = **90%**.
3. T01 là vi phạm kiểm soát tiền; T02 là vi phạm thứ tự kiểm soát chứng từ. Báo cáo riêng, không bỏ qua và không gán cấp kỳ vọng cho hai phiếu chưa đủ điều kiện. T04 vẫn sai lần đầu dù sau đó được sửa.
4. “Tuân thủ 90%” không đúng: 90% chỉ là độ bao phủ xác định cấp trong tập đủ điều kiện. Cần thêm lịch sử thứ tự bước, dữ kiện/phiên bản tại các bước, bằng chứng vai trò/quyền, các ngoại lệ có căn cứ và hiệu lực nguồn để đánh giá những khía cạnh tuân thủ tương ứng.

### Bài 3

1. Không. Theo dữ kiện Q1, 19 triệu đồng và đủ chứng từ lúc quyết định cho kết quả trưởng bộ phận. Khi đầu vào đổi, cần kiểm tra quy trình đánh giá lại; không lấy dữ kiện mới để kết luận sai hồi tố.
2. Không đủ. Q2 có dữ kiện nghiệp vụ đúng là 20 triệu đồng; quyết định phải là giám đốc. Logic có thể đúng với đầu vào sai đã nhận nhưng kết quả nghiệp vụ vẫn sai; cần truy nguyên nơi đầu vào bị sai.
3. Cần: hồ sơ, thời điểm quyết định, quy tắc áp dụng, dữ kiện nguồn có hiệu lực, dữ kiện thành phần quyết định thực sự nhận, phiên bản/chuyển đổi dữ liệu, đầu ra, người/dịch vụ thực hiện và hiệu lực nguồn. Chưa có đủ thì giữ kết luận từng phần.
4. Giữ quyết định cũ, đầu vào và quy tắc cũ, người sửa, thời điểm, thay đổi, lý do, căn cứ quyền và kết quả nguồn sau sửa. Không dùng sửa thủ công để xóa lỗi lần đầu.

### Bài 4

1. W1: **30 phút**. W2: **90 phút**. Trung bình của hai vòng chờ đã kết thúc quan sát được: **60 phút**.
2. W3: **170 phút tuổi chờ còn mở** tại 11:00. W4 chưa rõ, không tính 0 hoặc mặc nhiên xếp đang chờ.
3. Không. Hai vòng kết thúc chưa đại diện cho mọi phiếu; W3 còn mở và W4 thiếu dữ liệu. Chưa có cam kết thời gian nên không kết luận W3 vi phạm.
4. Cần báo cáo cả giảm chờ và tăng sai lệch kiểm soát; chưa thể gọi thay đổi đó là cải thiện toàn diện. Đề xuất đo lại cùng định nghĩa và nhóm có thể so sánh, gồm chờ đóng/mở, độ bao phủ, chuyển thiếu chứng từ và sai cấp. Kiểm tra thay đổi cơ cấu phiếu, lượng việc, vai trò và các thay đổi cùng kỳ trước khi suy nhân quả.

### Bài 5

1. Hai ý định, không phải ba ý định. Nếu có ba lượt nhận đã xác nhận thì đếm ở lớp lượt nhận. Khi hai ý định có hiệu lực đúng một lần: tổng hoàn **500.000 đồng**, phần giá trị đơn còn lại **400.000 đồng**. Cần nguồn giao dịch để khẳng định hiệu lực thực tế; không suy từ phản hồi tiếp nhận.
2. Lưu cùng yêu cầu/tiêu chí, phiên bản, bằng chứng đáp ứng, cấu hình/tùy biến, khoảng trống, tác động và giả định chi phí/ràng buộc. Thiếu dữ kiện quyết định thì chưa chọn bên thắng; không suy năng lực triển khai từ bản mẫu.
3. Theo giả lập, NCC1 và NCC3 được chấm điểm. NCC2 bị loại ở bước điều kiện bắt buộc; giá thấp hoặc điểm khác không bù được. Chưa có trọng số/điểm nên chưa xếp hạng NCC1 và NCC3.
4. Có **4 lượt nhận**, **3 định danh duy nhất** theo vận đơn/sự kiện; E3 trùng, E2 đến muộn. Sau lượt cuối, không thiếu E1–E3 trong tập đã nhận. Chưa đủ để kết luận việc áp dụng, trạng thái đích hay hiệu lực đều đúng. Không suy thứ tự nghiệp vụ từ thứ tự nhận hoặc tên mã.
5. Cần tập kỳ vọng từ nguồn, khóa đối soát, mốc/thời hạn chờ đã thống nhất và kết quả đối soát. Thông điệp thiếu mã cần được phân loại vấn đề dữ liệu; chưa nhận được tại một thời điểm chưa tự chứng minh thất lạc.

### Bài 6

Một đáp án có thể chọn T02, T04 và T12:

- **T02:** đã xác nhận chọn cấp khi chứng từ thiếu rồi mới trả bổ sung; trái thứ tự tiền → chứng từ → cấp. Chưa biết nguyên nhân. Đề xuất BA, chủ quy trình và nhóm thực hiện giải pháp kiểm tra đường tiếp nhận thực tế. Sau thay đổi, kiểm tra ca thiếu chứng từ không tới chọn cấp, cùng khả năng tiếp tục đúng khi đã bổ sung.
- **T04:** đúng 20 triệu đồng, đủ chứng từ nhưng lần đầu chọn trưởng bộ phận; trái ranh giới từ 20 triệu chọn giám đốc. Giả thuyết về dấu so sánh chỉ là một khả năng. Đề xuất chủ quy tắc và nhóm thực hiện giải pháp đối chiếu dữ kiện, phiên bản và logic; kiểm tra các ca dưới/đúng/trên mốc khi đủ điều kiện.
- **T12:** đã xác nhận có chuyển đầu nhưng thiếu cấp trong lịch sử; chưa kết luận đúng hoặc sai. Đề xuất chủ dữ liệu và đơn vị vận hành đối soát nguồn, liên kết và phần ghi nhận bị thiếu. Sau khắc phục, kiểm tra truy vết được kết quả và công bố lại độ bao phủ; không tự coi phần thiếu là đúng.

Đoạn báo cáo cần giữ: sai cấp quan sát **1/9**, bao phủ **9/10**, một phiếu chưa rõ; hai vi phạm kiểm soát T01 và T02 ngoài tập đủ điều kiện; lỗi T04 không bị xóa bởi lần sửa sau. Bảng không chứng minh tuân thủ toàn bộ quy trình và chưa xác nhận nguyên nhân. Kết quả cải thiện chỉ được bổ sung sau khi đo lại theo phạm vi đã nêu.

# Kiểm tra tính rõ ràng, đầy đủ, nhất quán và khả thi

Một yêu cầu có thể ngắn gọn nhưng thiếu điều kiện, có thể chi tiết nhưng tự mâu thuẫn, hoặc có vẻ hợp lý mà chưa có dữ liệu để thực hiện. Trước khi dùng yêu cầu làm căn cứ thiết kế, triển khai hay nghiệm thu, BA cần kiểm tra nó có đủ chất lượng cho công việc tiếp theo hay không.

Bốn góc nhìn trong bài là **rõ ràng, đầy đủ, nhất quán và khả thi**. Chúng liên hệ với nhau nhưng không thay thế nhau. Một câu chỉ có một cách hiểu vẫn có thể thiếu một nhánh xử lý; một bộ quy tắc không mâu thuẫn vẫn có thể cần dữ liệu mà hệ thống chưa cung cấp được.

Các ví dụ và mã trong bài là giả lập phục vụ học tập. Những chi tiết chưa được dữ kiện xác nhận phải được ghi thành câu hỏi hoặc giả định, không được tự chuyển thành quy tắc, danh mục chứng từ, SLA hay thẩm quyền thực tế.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Kiểm tra từng yêu cầu và cả bộ yêu cầu bằng bốn góc nhìn chất lượng.
- Nhận diện từ ngữ mơ hồ, điều kiện thiếu, quy tắc mâu thuẫn và cam kết chưa có căn cứ.
- Dùng bảng quyết định, đi thử luồng, mẫu dữ liệu và trường hợp biên để làm lộ vấn đề.
- Phân biệt điều đã xác nhận, điều suy ra và điều chưa biết.
- Viết ghi nhận vấn đề có thể xử lý, gắn với nguồn và tác động.
- Nêu giới hạn của kết luận “đủ chất lượng” thay vì coi đó là bảo đảm giải pháp chắc chắn có giá trị.

## 2. Phân biệt kiểm tra chất lượng với xác nhận đúng nhu cầu

Trong phạm vi thuật ngữ của bài:

- **Verification:** kiểm tra yêu cầu được đặc tả đúng cách và đáp ứng tiêu chí chất lượng để phục vụ công việc tiếp theo.
- **Validation:** xác nhận nội dung phù hợp với nhu cầu, mục tiêu và giá trị cần tạo ra.

IIBA mô tả việc kiểm tra yêu cầu và thiết kế là bảo đảm đặc tả, mô hình đạt chất lượng và dùng được cho mục đích của chúng. Một bộ yêu cầu đủ chất lượng là cơ sở cho công việc tiếp theo, không tự chứng minh đó là nhu cầu đúng của các bên. [IIBA — Verify Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=47)

IREB cũng phân biệt việc yêu cầu được ghi nhận đúng và đạt tiêu chí chất lượng với việc yêu cầu có khớp nhu cầu của các bên hay không. [IREB — CPRE Glossary, Verification và Validation](https://cpre.ireb.org/en/downloads-and-resources/glossary)

Ví dụ giả lập: “Phiếu hợp lệ, đủ chứng từ có số tiền từ 20.000.000 đồng được chuyển giám đốc” là một phát biểu có thể kiểm tra điều kiện và kết quả. Nhưng việc doanh nghiệp có thực sự cần ngưỡng này phải dựa vào nguồn nghiệp vụ có thẩm quyền; cách viết rõ không tự tạo ra thẩm quyền đó.

Hai hoạt động có thể diễn ra lặp lại trong quá trình phân tích. Không cần chờ viết hết mọi tài liệu mới kiểm tra, cũng không nên sửa cho đẹp câu chữ mà bỏ qua câu hỏi nội dung có đúng nhu cầu không.

## 3. Chọn đối tượng và mức độ kiểm tra

### 3.1. Kiểm tra một câu và kiểm tra cả bộ

Một câu riêng lẻ có thể đầy đủ trong phạm vi nó mô tả. Bộ yêu cầu vẫn có thể thiếu bước khởi đầu, nhánh ngoại lệ hoặc quan hệ giữa các câu.

| Đối tượng | Câu hỏi điển hình |
|---|---|
| Một yêu cầu | Chủ thể, điều kiện, hành vi và kết quả có hiểu được không? |
| Một nhóm quy tắc | Các điều kiện có bỏ sót hoặc chồng lấn không? |
| Một quy trình | Có đi từ đầu đến kết quả qua các nhánh cần thiết không? |
| Các biểu diễn khác nhau | Văn bản, BPMN, DMN, dữ liệu và kiểm thử có cùng nghĩa không? |
| Phụ thuộc hệ thống | Bên cung cấp dữ kiện, bên quyết định và bên thực thi có khớp không? |
| Một gói bàn giao | Người nhận có đủ nội dung và nguồn để làm công việc được giao không? |

Không kết luận “đủ” chỉ vì mỗi dòng đều có đủ trường trong mẫu. Một mẫu được điền kín vẫn có thể thiếu toàn bộ một nhánh nghiệp vụ.

### 3.2. Chất lượng gắn với mục đích sử dụng

Yêu cầu phục vụ khám phá ý tưởng có thể chưa cần chi tiết như yêu cầu dùng để triển khai. Tuy nhiên, phần chưa biết cần được nhìn thấy. Không gọi một ý tưởng là đã sẵn sàng nghiệm thu nếu điều kiện và kết quả chưa đủ rõ.

Trước khi kiểm tra, xác định:

- Nội dung sẽ dùng để làm gì tiếp theo.
- Phạm vi và phiên bản được xem xét.
- Nguồn nghiệp vụ và dữ liệu liên quan.
- Người có kiến thức phù hợp để xác nhận.
- Loại vấn đề nào có thể cản công việc tiếp theo.
- Cách ghi và xử lý câu hỏi còn mở.

Mức kiểm tra có thể tăng khi tác động lớn, có nhiều hệ thống hoặc khó sửa sau triển khai. Điều này không đồng nghĩa mọi thay đổi đều cần một quy trình nặng như nhau.

## 4. Tính rõ ràng: người đọc có diễn giải cùng một nội dung không?

### 4.1. Rõ ràng không chỉ là câu văn dễ đọc

Một yêu cầu rõ cần giúp người có vai trò liên quan xác định được:

1. Điều kiện nào kích hoạt hành vi.
2. Ai hoặc thành phần nào thực hiện.
3. Hành vi hay kết quả nào được yêu cầu.
4. Đối tượng và phạm vi áp dụng.
5. Thuật ngữ, đơn vị và ranh giới có nghĩa gì.
6. Khi thiếu dữ kiện thì nội dung nào chưa thể kết luận.

Không phải câu nào cũng phải chứa mọi thông tin nếu chúng đã được định nghĩa trong phần dùng chung có liên kết rõ. Tuy nhiên, người đọc phải tìm được nguồn mà không tự đoán.

### 4.2. Các dấu hiệu mơ hồ thường gặp

| Cách viết | Điểm chưa rõ | Câu hỏi cần làm rõ |
|---|---|---|
| “Xử lý nhanh” | Không biết kết quả và cách đo | Mốc nào, trong điều kiện nào, nguồn mục tiêu ở đâu? |
| “Hồ sơ hợp lệ” | Có thể gộp nhiều điều kiện | Hợp lệ gồm gì; nguồn định nghĩa nào? |
| “Chứng từ phù hợp” | Tiêu chí hoặc người xác nhận chưa biết | Dựa vào danh mục/quy tắc nào và ai xác nhận? |
| “Trên 20 triệu” | Không bao gồm đúng ngưỡng | Trường hợp bằng 20 triệu thuộc nhánh nào? |
| “Tự động duyệt/chuyển” | Lẫn quyết định với hành động | Chọn cấp, tạo công việc hay phê duyệt cuối? |
| “Lưu toàn bộ thông tin” | Không biết dữ liệu và phạm vi | Thông tin nào cần cho mục đích nào? |
| “Đồng bộ thành công” | Có thể chỉ là phản hồi kỹ thuật | Dữ liệu nào đã khớp và kiểm chứng bằng gì? |
| “Không có sự kiện” | Lẫn không xảy ra với chưa nhận được | Đang nói về nghiệp vụ hay dữ liệu quan sát? |

Không phải mọi từ trong bảng đều bị cấm. Vấn đề là chúng chưa đủ nghĩa trong ngữ cảnh đang dùng. Một thuật ngữ ngắn có thể rõ nếu đã được định nghĩa và các bên sử dụng nhất quán.

### 4.3. Kiểm tra bằng hai cách diễn giải

Một cách thực hành đơn giản:

- Nhờ người thực thi diễn giải yêu cầu thành hành động.
- Nhờ người kiểm thử viết một ca để kiểm chứng.
- So sánh điều kiện, dữ liệu và kết quả hai bên sử dụng.

Nếu người thực thi cho rằng phiếu thiếu chứng từ vẫn được chọn cấp, còn kiểm thử cho rằng phải trả bổ sung trước, đã có khác biệt cần xử lý. Không cần chờ mã chạy sai mới gọi đó là vấn đề.

Câu hỏi mở hữu ích hơn câu hỏi có gợi ý: “Phiếu đúng 20 triệu, đủ chứng từ đi đâu và vì sao?” cho thấy cách áp dụng rõ hơn “Đúng 20 triệu tới giám đốc, đúng không?”.

### 4.4. Viết lại bằng dữ kiện, không tự đặt chính sách

Một cấu trúc gợi ý:

> Khi [điều kiện đã xác nhận], [chủ thể/thành phần] phải [hành vi hoặc kết quả] đối với [đối tượng/phạm vi].

Ví dụ giả lập:

> Với phiếu có số tiền là số nguyên dương và chứng từ đã được xác nhận đầy đủ, chọn giám đốc khi số tiền từ 20.000.000 đồng.

Câu này giữ ranh giới. Nó chưa xác định ai có quyền xác nhận đầy đủ chứng từ hoặc tên API thực hiện; nếu công việc tiếp theo cần những thông tin đó thì phải làm rõ, không tự thêm.

## 5. Tính đầy đủ: đã đủ cho phạm vi và công việc tiếp theo chưa?

### 5.1. Đầy đủ có ranh giới

Không thể chứng minh một tài liệu bao phủ mọi nhu cầu tương lai. Có thể kiểm tra nó đã bao phủ phạm vi đã thống nhất và đủ cho mục đích cụ thể, với phần còn mở được ghi rõ.

Ba lớp cần xem:

- **Trong một yêu cầu:** có điều kiện và kết quả cần thiết không?
- **Trong một bộ:** có đủ các nhánh, loại dữ liệu và phụ thuộc cần thiết không?
- **Trong một gói sử dụng:** có nguồn, mô hình, tiêu chí kiểm chứng và thông tin liên quan để người nhận làm việc không?

Độ dài không đo tính đầy đủ. Một bảng ngắn phân chia đúng miền điều kiện có thể phát hiện khoảng trống mà nhiều trang mô tả chưa chỉ ra.

### 5.2. Dùng đi thử luồng để tìm chỗ đứt

Hãy lần theo:

1. Đầu vào đến từ đâu.
2. Điều kiện được kiểm tra theo thứ tự nào.
3. Nhánh hợp lệ đi tiếp thế nào.
4. Nhánh thiếu, sai hoặc không biết đi đâu.
5. Vai trò/hệ thống tiếp theo cần dữ liệu gì.
6. Kết quả nào được ghi nhận.
7. Bằng chứng nào cho phép kiểm tra lại.

Không phải dự án nào cũng cần mô tả mọi lỗi kỹ thuật trong đặc tả nghiệp vụ. Nhưng các ngoại lệ có thể đổi kết quả, trách nhiệm hoặc kiểm soát cần được nhận diện ở mức phù hợp.

### 5.3. Dùng bảng điều kiện để tìm thiếu nhánh

Trong ví dụ phê duyệt, chỉ có hai dòng “dưới 20 triệu” và “từ 20 triệu” chưa đủ để mô tả toàn bộ hành vi. Còn điều kiện tiền hợp lệ và chứng từ.

Một bảng phân chia có thể gồm:

| Điều kiện về tiền | Chứng từ | Kết quả ở mức dữ kiện đã cho |
|---|---|---|
| Không phải số nguyên dương | Chưa dùng để chọn cấp | Không đạt bước kiểm tra đầu tiên; chưa đi vào chọn cấp |
| Là số nguyên dương | Thiếu | Trả bổ sung trước khi chọn cấp |
| Là số nguyên dương, dưới 20.000.000 đồng | Đầy đủ | Trưởng bộ phận |
| Là số nguyên dương, từ 20.000.000 đồng | Đầy đủ | Giám đốc |

Bảng phát hiện phạm vi đã biết, nhưng chưa tự trả lời mọi chi tiết triển khai. Ví dụ dữ kiện chưa nêu giao diện xử lý tiền không hợp lệ, cơ chế xác nhận chứng từ hoặc trường hợp trạng thái chứng từ chưa xác minh được. Những câu hỏi đó cần được ghi nếu ảnh hưởng công việc tiếp theo.

### 5.4. Dùng danh sách câu hỏi, tránh dùng danh sách để bịa dữ kiện

Có thể hỏi về:

- Trường hợp không có đầu vào hoặc đầu vào không hợp lệ.
- Trường hợp thiếu dữ liệu để đưa quyết định.
- Trường hợp lặp yêu cầu, phản hồi đến muộn hoặc thất lạc.
- Trường hợp công việc đang mở khi chuyển phiên bản.
- Quyền thực hiện và nguồn xác nhận.
- Mốc thời gian và dữ liệu cần cho đối soát.
- Điều kiện nghiệm thu và giới hạn của báo cáo.

Danh sách giúp phát hiện khoảng trống. Nó không cho phép người viết tự đặt câu trả lời. “Cần xác nhận danh mục chứng từ” khác với tự điền ba loại giấy tờ để tài liệu trông đầy đủ.

### 5.5. Không coi ghi “TBD” là đã xử lý

Một mục chưa xác định có thể được ghi minh bạch, nhưng cần có ý nghĩa quản lý:

- Chưa biết điều gì.
- Vì sao nó ảnh hưởng.
- Nguồn hoặc người cần xác nhận.
- Công việc nào chưa nên dựa vào giả định đó.
- Tình trạng làm rõ và bằng chứng sau khi có kết quả.

Tùy mục đích, một khoảng trống có thể chấp nhận ở giai đoạn khám phá nhưng cản triển khai hoặc nghiệm thu. Kết luận cần phản ánh đúng giới hạn đó.

## 6. Tính nhất quán: các phần có cùng đúng trong một bối cảnh không?

### 6.1. Kiểm tra cả bên trong lẫn giữa các tài sản

| Loại nhất quán | Ví dụ vấn đề giả lập |
|---|---|
| Thuật ngữ | “Cấp duyệt” trong văn bản là vai trò, trong báo cáo lại là người nhận cuối |
| Đơn vị và kiểu | Một phần dùng đồng nguyên, phần khác cho phép tiền thập phân mà không giải thích |
| Ranh giới | Văn bản ghi từ 20 triệu, kiểm thử cho đúng 20 triệu tới trưởng bộ phận |
| Trình tự | BPMN chọn cấp trước chứng từ, văn bản yêu cầu trả bổ sung trước chọn cấp |
| Trách nhiệm | Hai hệ thống đều nghĩ bên kia xác nhận đủ chứng từ |
| Quyết định | Cùng điều kiện lại cho hai đầu ra không có quy tắc ưu tiên |
| Đo lường | Tên chỉ số giống nhau nhưng một báo cáo lấy cấp đầu, báo cáo khác lấy cấp cuối |
| Phiên bản/phạm vi | Mô hình cũ và mới bị dùng lẫn mà không có điều kiện phân nhóm |

Hai quy tắc khác nhau chưa chắc mâu thuẫn nếu áp dụng cho hai phạm vi được xác định rõ. Ngược lại, hai câu cùng từ ngữ chưa chắc nhất quán nếu nguồn dữ liệu hoặc nghĩa thuật ngữ khác nhau.

### 6.2. Kiểm tra điều kiện chồng lấn và bỏ sót

Giả sử một bản nháp ghi:

- Trưởng bộ phận khi số tiền **không quá** 20 triệu.
- Giám đốc khi số tiền **từ** 20 triệu.

Đúng 20 triệu thỏa cả hai dòng: có chồng lấn.

Nếu bản nháp ghi:

- Trưởng bộ phận dưới 20 triệu.
- Giám đốc trên 20 triệu.

Đúng 20 triệu không thuộc dòng nào: có khoảng trống.

Bộ dữ kiện của bài yêu cầu **dưới** 20 triệu và **từ** 20 triệu cho các phiếu đủ điều kiện. Không thêm quy tắc ưu tiên tùy ý để sửa bản nháp; hãy khôi phục theo nguồn đã xác nhận.

Chồng lấn không phải lúc nào cũng là lỗi: có bài toán cho phép nhiều kết quả hoặc có cơ chế ưu tiên rõ. Nhưng nếu chưa có cơ chế và hai đầu ra loại trừ nhau, phải làm rõ trước khi coi bảng sẵn sàng dùng.

### 6.3. Đối chiếu nhiều biểu diễn bằng cùng một tình huống

Chọn một tình huống và hỏi lần lượt:

- Văn bản cho kết quả nào?
- BPMN đưa hồ sơ qua những bước nào?
- Bảng quyết định dùng điều kiện nào?
- Hợp đồng dữ liệu có đủ đầu vào không?
- Kiểm thử mong đợi gì?
- Báo cáo phân loại kết quả thế nào?

Với phiếu 20 triệu thiếu chứng từ, mọi biểu diễn liên quan cần bảo toàn việc trả bổ sung trước chọn cấp. Nếu bảng quyết định chỉ nhận tiền mà không thể hiện điều kiện tiên quyết, phải biết điều kiện đó được kiểm soát ở đâu. Không kết luận bảng sai hoặc đủ chỉ từ việc nó ít cột; cần xem quan hệ thực thi tổng thể.

### 6.4. Tìm nguồn giải quyết mâu thuẫn

Khi phát hiện khác biệt:

1. Ghi đúng các phát biểu và phiên bản.
2. Xác định chúng có cùng phạm vi không.
3. Tìm nguồn hoặc người có thẩm quyền xác nhận nội dung.
4. Ghi quyết định làm rõ, không tự chọn bản thuận tiện.
5. Cập nhật các tài sản chịu ảnh hưởng.
6. Kiểm tra lại tình huống từng gây mâu thuẫn.

Ngày sửa tệp mới hơn không tự bảo đảm nội dung đúng. Một bản xuất mới có thể lấy dữ liệu từ nguồn cũ.

## 7. Tính khả thi: có căn cứ thực hiện được trong bối cảnh không?

### 7.1. Khả thi không chỉ là “lập trình được”

| Góc nhìn | Câu hỏi cần kiểm tra | Bằng chứng có thể phù hợp |
|---|---|---|
| Nghiệp vụ/vận hành | Quy trình và vai trò có thực hiện được hành vi không? | Đi thử luồng, xác nhận trách nhiệm, quan sát |
| Dữ liệu | Có dữ kiện cần thiết, đúng nghĩa và đủ tin cậy không? | Mẫu dữ liệu, đối soát, xác minh nguồn |
| Kỹ thuật/tích hợp | Hệ thống có cung cấp, nhận và thực thi được không? | Kiểm tra hợp đồng, trình diễn, thử nghiệm có phạm vi |
| Nguồn lực và phụ thuộc | Có phần việc, năng lực hoặc bên phối hợp cần thiết không? | Ước lượng, xác nhận phụ thuộc |
| Kiểm chứng | Có thể quan sát kết quả để xác định đạt/chưa đạt không? | Ca nghiệm thu, mốc sự kiện, nguồn bằng chứng |
| Nghĩa vụ áp dụng | Có ràng buộc thực tế nào ảnh hưởng cách thực hiện không? | Xác nhận từ bên có trách nhiệm khi liên quan |
| Chuyển tiếp | Hồ sơ đang chạy và dữ liệu lịch sử có xử lý được không? | Phương án chuyển đổi và phân nhóm được xác nhận |

Bài không đặt sẵn nghĩa vụ pháp lý, ngân sách hoặc thời hạn. Nếu cần để đánh giá khả thi thì ghi câu hỏi và tìm căn cứ phù hợp; không tự đặt một giới hạn rồi kết luận phương án không khả thi.

### 7.2. Tách yêu cầu khỏi cam kết giải pháp

Một nhu cầu như “đo thời gian chờ” có thể phù hợp nhưng đặc tả đo chưa khả thi nếu không có bằng chứng về mốc bắt đầu xử lý. Cần làm rõ cách quan sát, khả năng bổ sung hoặc giới hạn báo cáo.

Không nên tự bỏ nhu cầu vì nguồn hiện tại chưa đủ. Cũng không nên cam kết báo cáo đầy đủ chỉ vì có trường “ngày cập nhật”. Ngày cập nhật có thể không mang nghĩa bắt đầu xử lý.

Kết quả đánh giá có thể là:

- Có bằng chứng thực hiện được trong phạm vi đã kiểm tra.
- Có thể thực hiện nếu đáp ứng phụ thuộc hoặc điều kiện xác định.
- Chưa đủ bằng chứng, cần khảo sát/thử nghiệm thêm.
- Không khả thi theo những ràng buộc đã được xác nhận.
- Cần điều chỉnh phạm vi hoặc cách đáp ứng nhu cầu.

### 7.3. Đặt câu hỏi có khả năng bác bỏ giả định

Thay vì chỉ hỏi “hệ thống có làm được không?”, hãy hỏi:

- Nếu sự kiện đến muộn thì kết quả còn đúng không?
- Nếu mất phản hồi và gửi lại thì có tạo giao dịch thứ hai không?
- Nếu không xác minh được người nhận đã bắt đầu, báo cáo thể hiện thế nào?
- Nếu nguồn xác nhận chứng từ không trả lời, điều kiện chọn cấp có đạt không?
- Nếu một hệ thống còn chạy phiên bản cũ, dữ liệu được giải thích ra sao?

Các câu hỏi này tìm giới hạn thật. Một bản trình diễn thành công ở luồng thuận lợi chưa chứng minh mọi điều kiện quan trọng đã khả thi.

### 7.4. Thử nghiệm có phạm vi và kết luận có giới hạn

Có thể dùng mẫu, mô phỏng hoặc thử nghiệm nhỏ để giảm bất định. Trước đó cần biết câu hỏi nào cần trả lời và tiêu chí quan sát nào phù hợp.

Ví dụ: thử nghiệm xác minh hệ thống có ghi được sự kiện phân công đầu tiên và bắt đầu xử lý. Kết quả chỉ chứng minh trong phạm vi dữ kiện và cấu hình đã kiểm tra; không tự là cam kết về toàn bộ dữ liệu lịch sử hay mọi đơn vị sử dụng.

Nếu một thông tin chưa được xác minh có thể làm đổi căn bản kết luận, phải đưa nó vào báo cáo thay vì giấu ở ghi chú nhỏ.

## 8. Một quy trình kiểm tra thực hành

```mermaid
flowchart TD
    A["Chốt phạm vi, phiên bản và mục đích sử dụng"] --> B["Kiểm tra câu chữ và thuật ngữ"]
    B --> C["Đi thử luồng, điều kiện và trường hợp biên"]
    C --> D["Đối chiếu tài sản và phụ thuộc"]
    D --> E["Kiểm tra bằng chứng khả thi"]
    E --> F["Ghi vấn đề, tác động và câu hỏi"]
    F --> G["Làm rõ theo nguồn và thẩm quyền phù hợp"]
    G --> H["Cập nhật nội dung và liên kết"]
    H --> I["Kiểm tra lại phần bị ảnh hưởng"]
    I --> J["Kết luận theo mục đích, phạm vi và giới hạn"]
```

Sơ đồ minh họa cách làm trong công việc BA. Không phải mọi trường hợp cần tuần tự cứng; kiểm tra có thể diễn ra trong lúc viết và trao đổi với các bên. Những phát hiện mới có thể dẫn tới quay lại làm rõ nhu cầu.

## 9. Ví dụ chính: kiểm tra bộ yêu cầu phê duyệt chi phí

### 9.1. Nguồn nghiệp vụ được cho trong bài

Tình huống giả lập xác định:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng**, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đây là căn cứ đối chiếu trong bài học. Không có dữ kiện về danh sách chứng từ, thông báo lỗi, SLA, mục tiêu, ngày hiệu lực hay người có quyền sửa quy tắc.

### 9.2. Một bản nháp có vấn đề

**Bản nháp giả lập chưa được chấp thuận:**

> R1. Hệ thống nhận số tiền hợp lệ.
>
> R2. Phiếu dưới 20 triệu chuyển trưởng bộ phận, phiếu trên 20 triệu chuyển giám đốc.
>
> R3. Sau khi chọn cấp, hệ thống kiểm tra chứng từ và trả lại nếu thiếu.
>
> R4. Báo cáo sai cấp dựa trên người duyệt cuối cùng.
>
> R5. Báo cáo thời gian chờ nhanh, chính xác; nếu không có thời điểm bắt đầu thì tính là 0.

Bản nháp ngắn nhưng có nhiều vấn đề khác loại. Cần ghi từng phát hiện để người xử lý biết phải làm rõ hoặc sửa điều gì.

### 9.3. Ghi nhận phát hiện cụ thể

| Mã phát hiện | Vị trí | Nhận xét có căn cứ | Tác động |
|---|---|---|---|
| F01 | R1 | “Hợp lệ” chưa nêu số nguyên dương và thứ tự kiểm tra đầu tiên | Có thể cho tiền 0, âm hoặc không nguyên đi tiếp |
| F02 | R2 | “Trên 20 triệu” bỏ trường hợp bằng 20 triệu | Phiếu đúng ngưỡng không có kết quả hoặc bị tự xử lý khác |
| F03 | R2 | Thiếu điều kiện tiền hợp lệ và đủ chứng từ | Có thể chọn cấp trước khi đủ điều kiện |
| F04 | R3 | Thứ tự chọn cấp rồi kiểm tra chứng từ trái căn cứ đã cho | Luồng triển khai/kiểm thử có thể sai kiểm soát |
| F05 | R4 | Cấp cuối không đo được lỗi cấp được giao lần đầu | Lỗi sửa sau đó bị che |
| F06 | R5 | “Nhanh, chính xác” chưa có định nghĩa kiểm chứng | Không biết dữ kiện nào chứng minh đáp ứng |
| F07 | R5 | Mốc thiếu bị gán 0 mà không có bằng chứng | Trung bình chờ bị giảm giả tạo |
| F08 | Toàn bộ | Chưa biết nguồn xác nhận đủ chứng từ và nguồn mốc sự kiện | Chưa đủ căn cứ kết luận sẵn sàng triển khai phần liên quan |

Một phát hiện có thể liên quan nhiều góc nhìn. F02 vừa là thiếu nhánh vừa khiến kết quả khó áp dụng. Không cần tranh luận để ép mỗi vấn đề vào duy nhất một nhãn nếu điều đó không giúp xử lý.

F08 là khoảng trống cần làm rõ, không phải bằng chứng hệ thống chắc chắn không làm được.

### 9.4. Viết lại phần đã có căn cứ

Có thể tách thành bộ phát biểu sau:

| Mã minh họa | Nội dung có thể xác định từ dữ kiện |
|---|---|
| EXP-01 | Kiểm tra số tiền là số nguyên dương trước khi xét điều kiện tiếp theo |
| EXP-02 | Với tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp |
| EXP-03 | Với tiền hợp lệ và chứng từ đầy đủ, chọn trưởng bộ phận khi số tiền dưới 20.000.000 đồng |
| EXP-04 | Với tiền hợp lệ và chứng từ đầy đủ, chọn giám đốc khi số tiền từ 20.000.000 đồng |

Đây là bộ quy tắc diễn đạt lại theo nguồn đã cho. Nó chưa phải đặc tả triển khai hoàn chỉnh. Các câu hỏi như nguồn xác nhận chứng từ, phản hồi đầu vào không hợp lệ, sự kiện và trách nhiệm giữa các hệ thống cần được làm rõ theo mục đích sử dụng.

Việc tách mã không cho phép thực hiện EXP-03/04 độc lập với EXP-01/02. Liên hệ điều kiện tiên quyết phải được giữ trong quy trình và thiết kế.

### 9.5. Bộ tình huống đối chiếu

| Dữ kiện giả lập | Kết quả cần giữ | Điểm kiểm tra |
|---|---|---|
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận | Ngay dưới ngưỡng |
| 20.000.000 đồng, đủ chứng từ | Giám đốc | Bằng ngưỡng |
| 20.000.001 đồng, đủ chứng từ | Giám đốc | Ngay trên ngưỡng |
| 20.000.000 đồng, thiếu chứng từ | Trả bổ sung trước chọn cấp | Điều kiện tiên quyết |
| 0 đồng, đủ chứng từ | Không đạt kiểm tra tiền nguyên dương | Ranh giới tính hợp lệ |
| −1 đồng, thiếu chứng từ | Không đạt kiểm tra tiền đầu tiên | Giữ thứ tự kiểm tra |
| 1,5 đồng, đủ chứng từ | Không phải số nguyên dương | Kiểu/miền giá trị |

Không suy ra giao diện hay nội dung thông báo cụ thể từ dòng “không đạt”. Đó là phần chưa có dữ kiện, cần đặc tả nếu công việc tiếp theo yêu cầu.

Một bộ ca như trên phát hiện nhiều lỗi nhưng không chứng minh bao phủ mọi tình huống tương lai. Phải giữ liên hệ tới điều kiện và phạm vi kiểm tra.

## 10. Kiểm tra yêu cầu đo lường trong cùng ví dụ

Các định nghĩa sau cụ thể hóa phép đo cho bài học. Chúng chưa đặt mục tiêu hoặc SLA.

### 10.1. Tỷ lệ sai cấp lần đầu

Để không che lỗi chuyển sai rồi sửa, định nghĩa:

- **Mẫu số:** phiếu có số tiền nguyên dương, đã xác nhận đủ chứng từ và xác minh được cấp thực tế được giao lần đầu.
- **Tử số:** các phiếu trong mẫu số có cấp giao lần đầu khác cấp đúng theo quy tắc.
- **Tỷ lệ:** tử số / mẫu số × 100%.
- Giữ lỗi lần đầu dù phiếu được chuyển lại đúng sau đó.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ nhưng đã bị chọn cấp là vi phạm điều kiện đầu vào/định tuyến, báo riêng.
- Mẫu số bằng 0 không được diễn giải thành 0% sai.

Kiểm tra rõ ràng: “cấp thực tế được giao lần đầu” có khác “kết quả đề xuất” và “người phê duyệt cuối” không?

Kiểm tra đầy đủ: có cách xử lý phiếu chưa xác minh được cấp đầu, thiếu chứng từ hoặc tiền không hợp lệ không?

Kiểm tra nhất quán: truy vấn, bảng mô tả và báo cáo có cùng mẫu số không?

Kiểm tra khả thi: dữ liệu có giữ lịch sử cấp đầu hay chỉ trạng thái cuối? Nếu chỉ trạng thái cuối, chưa đủ căn cứ tính phép đo này.

### 10.2. Thời gian chờ

Dùng định nghĩa:

**Chờ hoàn tất = thời điểm người nhận lần đầu bắt đầu xử lý − thời điểm phân công lần đầu.**

Phân loại bằng chứng:

| Dữ kiện | Cách báo |
|---|---|
| Xác minh được hai mốc | Khoảng chờ đã hoàn tất |
| Xác nhận chưa bắt đầu tại thời điểm chốt, có mốc phân công | Tuổi chờ đang mở |
| Chưa xác minh được đã bắt đầu hay chưa | Chưa xác định |
| Người nhận sai cấp đã bắt đầu | Dùng mốc đó cho phép đo người nhận lần đầu; không tự thay bằng mốc đúng cấp |

Nếu thiếu mốc, không tự gán 0. Nếu chưa xác minh tình trạng, không tự xếp vào đang mở. Nếu hệ thống ghi một mốc trước mốc phân công, cần xác minh dữ liệu hoặc nghĩa sự kiện, không tự sửa số để có kết quả hợp lý.

Ví dụ giả lập: phân công đầu 09:00, người nhận sai cấp bắt đầu 09:04, chuyển lại 09:10, đúng cấp bắt đầu 09:18. Chờ người nhận đầu là **4 phút**. Từ phân công đầu tới đúng cấp bắt đầu là **18 phút**; từ phân công lại tới đúng cấp bắt đầu là **8 phút**. Mỗi phép đo phải có tên và ý nghĩa riêng.

Không có dữ kiện để suy bắt đầu xử lý là đã phê duyệt xong hoặc đạt SLA.

### 10.3. Điều kiện để kiểm chứng được

Một yêu cầu đo cần xác định đủ mức:

- Đối tượng và phạm vi được đo.
- Sự kiện, trường dữ liệu và ý nghĩa nghiệp vụ.
- Quy tắc chọn nhóm và cách xử lý thiếu/trùng/chưa xác minh.
- Mốc chốt dữ liệu khi có nhóm đang mở.
- Công thức và cách diễn giải.
- Nguồn bằng chứng để đối chiếu kết quả.

Không nhất thiết viết ngay truy vấn SQL hoàn chỉnh để xác định rõ yêu cầu. Ngược lại, một truy vấn chạy được cũng chưa chứng minh yêu cầu đo đã rõ và đúng nghĩa.

## 11. Ba ca bổ sung độc lập

### 11.1. Hoàn tiền: đủ về nghiệp vụ nhưng còn câu hỏi kỹ thuật

**Dữ kiện giả lập riêng:** đơn hàng **900.000 đồng**, hai khoản hoàn **300.000** và **200.000 đồng**; yêu cầu thứ hai được gửi trùng.

Kết quả cần kiểm chứng:

- Tổng hoàn duy nhất: **500.000 đồng**.
- Còn lại: **400.000 đồng**.
- Lần truyền lại không tạo khoản hoàn thứ ba.

Một yêu cầu “cộng tất cả lần nhận để tính hoàn tiền” không nhất quán với dữ kiện trùng. Một yêu cầu “không tính trùng” mới nêu ý định, nhưng nếu dùng để triển khai thì còn phải làm rõ cách phân biệt yêu cầu nghiệp vụ và lần truyền.

Cần hỏi về nguồn nhận diện trùng, trạng thái đã xử lý và đối soát. Bài không cung cấp cơ chế kỹ thuật hay tên khóa cho ca hoàn tiền; không tự lấy khóa giao hàng ở ca sau để điền.

### 11.2. Giao hàng: không yêu cầu suy ra điều dữ liệu không chứng minh

**Dữ kiện giả lập riêng:** sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo **mã vận đơn + mã sự kiện**.

Đặc tả “sự kiện nhận cuối luôn là trạng thái nghiệp vụ cuối” không phù hợp giả thiết có thể sai thứ tự. Đặc tả “không nhận sự kiện nghĩa là sự kiện không xảy ra” cũng vượt bằng chứng vì có thể thất lạc.

Cần giữ:

- Khóa đối soát đã cho.
- Phân biệt sự kiện nghiệp vụ với lần truyền lặp.
- Phân biệt thứ tự tiếp nhận với thứ tự nghiệp vụ.
- Câu hỏi về quy tắc xác định trạng thái, nguồn xác minh thiếu và xử lý chênh lệch.

Cặp mã giúp nhận diện/đối soát, không tự chứng minh chuỗi sự kiện đầy đủ hay cho phép dựng lại sự kiện bị mất. Không tự đặt thứ tự trạng thái, SLA hoặc thời hạn chờ.

### 11.3. Fit-Gap và lựa chọn nhà cung cấp: kiểm tra đúng bộ dữ liệu

Hai bài toán riêng:

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước khi chấm điểm**.

Kiểm tra chất lượng của một bảng đánh giá cần xem:

- Có đúng phạm vi và số lượng hồ sơ không?
- Tiêu chí, điều kiện, bằng chứng và tình trạng có đủ rõ không?
- “Chưa xác nhận” có bị gán thành “đáp ứng” hoặc “không đáp ứng” không có căn cứ không?
- Điểm tốt có bị dùng để bù điều kiện bắt buộc không?
- Kết quả giữa hai bài có bị trộn không?

Không có dữ kiện về chức năng thật của một CRM hoặc nội dung điều kiện bắt buộc cụ thể. Ghi câu hỏi và nguồn cần xác minh thay vì tự điền để hoàn tất bảng.

## 12. Ghi nhận và xử lý vấn đề chất lượng

### 12.1. Một phát hiện phải giúp người khác hành động

Mẫu ghi nhận có thể gồm:

| Trường | Nội dung cần có |
|---|---|
| Mã | Định danh để theo dõi |
| Vị trí | Yêu cầu, phiên bản, sơ đồ, ô bảng hoặc phát biểu cụ thể |
| Quan sát | Chỗ mơ hồ, thiếu, mâu thuẫn hoặc chưa có bằng chứng |
| Căn cứ | Quy tắc nguồn, dữ kiện hoặc kết quả kiểm tra |
| Hệ quả | Cách hiểu/hành vi sai có thể phát sinh |
| Câu hỏi/đề xuất | Điều cần làm rõ hoặc cách sửa có căn cứ |
| Bên xác nhận | Người/nguồn cần trả lời, theo trách nhiệm thực tế |
| Tình trạng | Mới ghi, đang làm rõ, đã cập nhật, đã kiểm tra lại hoặc trạng thái phù hợp |
| Bằng chứng đóng | Nội dung xác nhận, phiên bản sửa và kết quả kiểm tra lại |
| Giới hạn | Phần vẫn chưa biết hoặc chưa được kiểm tra |

Ví dụ:

> F02 — R2 bản nháp dùng “trên 20 triệu”, trong khi nguồn xác định giám đốc từ 20 triệu. Trường hợp đúng 20 triệu bị bỏ sót. Đề nghị sửa theo nguồn, cập nhật bảng quyết định và ca ranh giới; xác nhận lại sau khi các tài sản liên quan được cập nhật.

Câu “R2 chưa tốt, cần viết rõ hơn” không đủ cụ thể để biết khi nào đã xử lý xong.

### 12.2. Ưu tiên theo hệ quả

Có thể ưu tiên vấn đề gây sai quyết định, bỏ kiểm soát, mất dữ liệu hoặc khiến bước tiếp theo không thể thực hiện. Lỗi định dạng nhỏ có thể sửa nhanh, nhưng không nên khiến nhóm bỏ qua khoảng trống dữ liệu quan trọng.

Mức ưu tiên phải có căn cứ trong phạm vi thực tế. Không tự gán một ma trận mức độ bắt buộc cho mọi tổ chức. Nếu chưa biết hệ quả, có thể đánh dấu cần phân tích thay vì mặc định mức thấp.

### 12.3. Đóng một vấn đề cần bằng chứng

“Đã trao đổi” chưa có nghĩa nội dung đã được sửa. Cần đối chiếu:

- Câu hỏi đã có câu trả lời phù hợp chưa?
- Người xác nhận có đúng vai trò hoặc nguồn không?
- Phiên bản yêu cầu đã cập nhật chưa?
- BPMN/DMN, dữ liệu và kiểm thử liên quan có còn mâu thuẫn không?
- Tình huống phát hiện ban đầu có cho kết quả đúng theo căn cứ không?
- Phần chưa biết có được phản ánh trung thực không?

Nếu câu trả lời yêu cầu thay đổi chính quy tắc, cần đi qua cơ chế kiểm soát thay đổi phù hợp. Không biến việc sửa câu chữ thành thay đổi nghiệp vụ không được ghi nhận.

### 12.4. Kết luận đúng phạm vi

Một kết luận có thể viết:

> Bộ quy tắc phân cấp đã được kiểm tra về điều kiện và ranh giới theo nguồn của tình huống. Chưa đủ căn cứ kết luận phần triển khai đo lường sẵn sàng vì nguồn mốc bắt đầu xử lý chưa được xác minh.

Câu này rõ hơn “yêu cầu đạt 100%”. Kết quả kiểm tra không cần che mọi khoảng trống để có một nhãn hoàn tất.

## 13. Những cách kiểm tra dễ gây cảm giác chắc chắn giả

| Cách làm | Vì sao chưa đủ | Cách cải thiện |
|---|---|---|
| Mọi trường trong mẫu đều được điền | Có thể điền bằng giả định hoặc vẫn thiếu một nhánh | Đối chiếu phạm vi, nguồn và tình huống |
| Chỉ tìm từ mơ hồ bằng công cụ | Không hiểu ngữ cảnh, logic và phụ thuộc | Kết hợp đọc theo vai trò và đi thử luồng |
| Chỉ thử luồng thuận lợi | Không phát hiện điều kiện thiếu/sai hoặc ranh giới | Dùng các nhóm dữ kiện và ca biên có ý nghĩa |
| Một chuyên gia nói “làm được” | Chưa biết phạm vi, phụ thuộc và bằng chứng | Ghi câu hỏi cụ thể, giả định và giới hạn xác nhận |
| Truy vấn SQL chạy không lỗi | Có thể dùng sai mẫu số hoặc khóa | Đối chiếu định nghĩa và mẫu dữ liệu nghiệp vụ |
| Hệ thống trả HTTP thành công | Chưa chứng minh dữ liệu/chuỗi nghiệp vụ đúng | Kiểm tra kết quả, trùng, thiếu và đối soát |
| Một tài liệu được ký | Chưa chứng minh mọi cách hiểu nhất quán | Kiểm tra phiên bản, phạm vi và tình huống |
| Không ai nêu vấn đề | Có thể chưa đọc hoặc chưa hiểu | Tạo cách phản hồi và kiểm tra chủ động |
| Tự bổ sung điều còn thiếu | Tạo yêu cầu không có căn cứ | Ghi câu hỏi, tìm nguồn và xác nhận |
| Có nhiều ca kiểm thử | Có thể lặp cùng điều kiện và thiếu nhánh quan trọng | Gắn ca với điều kiện, kết quả và rủi ro |

Công cụ có thể giúp phát hiện và tổ chức thông tin. Kết luận vẫn cần dựa trên ý nghĩa nghiệp vụ, nguồn xác nhận và mục đích sử dụng.

## 14. Bài tập tự thực hành

Các bài dưới đây tự chứa dữ kiện giả lập. Phần đáp án ở mục sau; hãy làm đề trước khi đối chiếu.

### Bài 1. Phân tích bản nháp

Nguồn quy tắc:

- Kiểm tra số tiền nguyên dương đầu tiên.
- Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Bản nháp:

> Tiếp nhận mọi phiếu, chọn trưởng bộ phận cho số tiền không quá 20 triệu, chọn giám đốc cho số tiền từ 20 triệu. Sau đó kiểm tra chứng từ. Hệ thống xử lý nhanh và chính xác.

Yêu cầu:

1. Ghi ít nhất bốn phát hiện có vị trí và hệ quả.
2. Phân biệt lỗi có thể sửa theo nguồn với thông tin cần hỏi thêm.
3. Viết lại phần quy tắc đủ căn cứ.
4. Nêu giới hạn của bản viết lại nếu dùng cho triển khai.

### Bài 2. Chọn tình huống để lộ lỗi

Một người cho rằng chỉ cần kiểm tra phiếu 10 triệu và 30 triệu đủ chứng từ là đủ chứng minh phân cấp đúng.

Hãy bổ sung ít nhất bốn tình huống có mục đích khác nhau, nêu kết quả ở mức quy tắc đã cho. Không tự tạo nội dung thông báo lỗi hoặc danh mục chứng từ.

### Bài 3. Đánh giá khả thi của yêu cầu đo

Bản đặc tả ghi “đo thời gian chờ từ phân công đầu tiên tới người nhận đầu tiên bắt đầu xử lý”. Nguồn hiện có chỉ giữ cấp nhận cuối cùng và ngày cập nhật gần nhất. Chưa xác minh được có log lịch sử hoặc sự kiện bắt đầu riêng không.

Yêu cầu:

- Kết luận có thể đưa ra lúc này là gì?
- Cần xác minh những nguồn nào hoặc những loại dữ kiện nào?
- Vì sao không được lấy ngày cập nhật làm bắt đầu xử lý ngay?
- Có thể tự bỏ yêu cầu đo vì dữ liệu hiện có chưa đủ không?

### Bài 4. Kiểm tra mẫu báo cáo

Dữ kiện:

- Có 4 phiếu tiền nguyên dương, chứng từ đầy đủ đã xác nhận và cấp giao đầu tiên đã xác minh.
- Một trong 4 phiếu bị giao sai cấp lần đầu, sau đó chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn giám đốc.
- Trong nhóm 4 phiếu, hai phiếu có chờ hoàn tất 5 và 9 phút; một phiếu xác nhận chưa bắt đầu, tuổi chờ 30 phút tại thời điểm chốt; một phiếu chưa xác minh được đã bắt đầu hay chưa.

Yêu cầu:

1. Tính tỷ lệ sai cấp lần đầu.
2. Tính trung bình chờ của nhóm có đủ hai mốc.
3. Nêu các nhóm cần báo riêng.
4. Chỉ ra lỗi nếu báo cáo dùng cấp cuối cùng và gán 0 cho mốc chưa biết.
5. Nêu một kết luận chưa đủ dữ kiện để đưa ra.

### Bài 5. Các tình huống độc lập

**A. Hoàn tiền:** đơn hàng 900.000 đồng, hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Đặc tả ghi “cộng tất cả lần nhận”.

**B. Giao hàng:** sự kiện có thể sai thứ tự, trùng hoặc thiếu; đối soát theo mã vận đơn + mã sự kiện. Đặc tả ghi “nhận cuối là trạng thái cuối; không thấy là chưa xảy ra”.

**C. Đánh giá:** Fit-Gap có hai CRM; lựa chọn nhà cung cấp có ba hồ sơ riêng. Một hồ sơ nhà cung cấp chưa chứng minh đủ điều kiện được đưa vào chấm điểm vì giá thấp.

Với từng ca, nêu vấn đề chất lượng, kết quả/quy tắc phải giữ và câu hỏi còn cần làm rõ. Không dùng dữ kiện ca này điền cho ca kia.

## 15. Gợi ý tự đối chiếu

### Bài 1

Các phát hiện chính:

- “Mọi phiếu” chưa giữ điều kiện kiểm tra tiền nguyên dương trước tiên.
- “Không quá 20 triệu” và “từ 20 triệu” chồng lấn đúng 20 triệu.
- Chọn cấp trước chứng từ trái thứ tự đã cho.
- Các dòng phân cấp thiếu điều kiện chứng từ đầy đủ.
- “Nhanh, chính xác” chưa có kết quả và bằng chứng kiểm chứng.

Có thể sửa điều kiện tiền, thứ tự và ranh giới theo nguồn đã cho. Chưa được tự đặt danh mục chứng từ, người xác nhận, SLA hay thông báo lỗi.

Phần quy tắc viết lại cần giữ: kiểm tra tiền nguyên dương trước; hợp lệ nhưng thiếu thì trả bổ sung; chỉ hợp lệ và đủ mới chọn trưởng bộ phận dưới 20 triệu, giám đốc từ 20 triệu.

Giới hạn: mới diễn đạt được quy tắc nguồn. Tùy mục đích triển khai còn cần xác nhận dữ liệu, trách nhiệm, ngoại lệ, giao diện và bằng chứng kiểm chứng. Không nên gọi là đặc tả đầy đủ chỉ vì đã sửa năm lỗi trên.

### Bài 2

Các tình huống phù hợp gồm:

| Tình huống | Kết quả | Mục đích |
|---|---|---|
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận | Ngay dưới ngưỡng |
| 20.000.000 đồng, đủ chứng từ | Giám đốc | Bằng ngưỡng |
| 20.000.001 đồng, đủ chứng từ | Giám đốc | Ngay trên ngưỡng |
| 20.000.000 đồng, thiếu chứng từ | Trả bổ sung trước chọn cấp | Điều kiện tiên quyết |
| 0 đồng | Không đạt kiểm tra tiền đầu tiên | Loại giá trị không dương |
| 1,5 đồng | Không đạt số nguyên dương | Loại giá trị không nguyên |

Có thể dùng số âm để kiểm tra thêm, nhưng không cần lặp nhiều giá trị cùng mục đích để thay thế cho một nhánh chưa có.

### Bài 3

Kết luận phù hợp là **chưa đủ bằng chứng về nguồn dữ liệu để thực hiện phép đo đã định nghĩa**, không phải “chắc chắn làm được” hay “chắc chắn bất khả thi”.

Cần kiểm tra lịch sử phân công đầu, sự kiện bắt đầu của người nhận đầu, nghĩa và độ tin cậy của mốc, quan hệ với hồ sơ và khả năng xác minh chưa bắt đầu tại thời điểm chốt. Nếu có nguồn bổ sung, phải xác nhận phạm vi dữ liệu có được.

Ngày cập nhật có thể do nhiều hành động khác gây ra; chưa có căn cứ đồng nhất với bắt đầu xử lý. Không tự bỏ nhu cầu đo. Có thể cần bổ sung cơ chế quan sát, điều chỉnh phạm vi hoặc trình quyết định về cách đáp ứng, với hệ quả được nêu rõ.

### Bài 4

- Tỷ lệ sai cấp lần đầu: **1/4 × 100% = 25%**.
- Việc sửa đúng không xóa lỗi lần đầu.
- Phiếu thiếu chứng từ đã chọn giám đốc báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(5 + 9)/2 = 7 phút**.
- Báo riêng một phiếu đang mở, tuổi chờ 30 phút; một phiếu chưa xác định.
- Cấp cuối làm che lỗi ban đầu. Gán 0 cho dữ liệu chưa biết làm giảm trung bình giả tạo.
- Chưa có SLA, mục tiêu hoặc bằng chứng phê duyệt cuối; không kết luận đạt SLA hay toàn bộ phiếu đã xử lý xong.

Trung bình 7 phút chỉ mô tả hai khoảng chờ hoàn tất, không phải toàn bộ bốn phiếu.

### Bài 5

**A. Hoàn tiền:** cộng lần nhận sẽ đếm lặp khoản 200.000 đồng. Tổng duy nhất phải là 500.000, còn 400.000 đồng. Cần làm rõ nhận diện yêu cầu nghiệp vụ và truyền lại; chưa có cơ chế kỹ thuật cụ thể trong dữ kiện.

**B. Giao hàng:** hai kết luận trong đặc tả vượt dữ kiện vì có sai thứ tự và thất lạc. Cần giữ đối soát theo mã vận đơn + mã sự kiện, làm rõ quy tắc trạng thái và nguồn xác minh thiếu. Khóa không tự chứng minh đầy đủ hay dựng lại sự kiện mất.

**C. Đánh giá:** dùng đúng hai CRM cho Fit-Gap và ba hồ sơ riêng cho nhà cung cấp. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm; giá thấp không bù. Cần giữ nguồn tiêu chí, bằng chứng điều kiện và kết quả riêng từng bộ.

## 16. Bảng kiểm sử dụng trong công việc

| Góc nhìn | Câu hỏi trước khi kết luận |
|---|---|
| Rõ ràng | Người thực thi và kiểm thử có hiểu cùng điều kiện, hành vi và kết quả không? |
| Rõ ràng | Thuật ngữ, đơn vị, vai trò và ranh giới đã có nguồn định nghĩa chưa? |
| Đầy đủ | Phạm vi, nhánh hợp lệ, thiếu, sai và phụ thuộc quan trọng được bao phủ chưa? |
| Đầy đủ | Phần chưa biết có được ghi cùng tác động và nguồn cần xác nhận không? |
| Nhất quán | Các quy tắc trong cùng phạm vi có bỏ sót hoặc chồng lấn ngoài ý định không? |
| Nhất quán | Văn bản, BPMN/DMN, dữ liệu, kiểm thử và báo cáo có cùng nghĩa không? |
| Khả thi | Có bằng chứng về dữ liệu, vai trò, kỹ thuật và phụ thuộc cần thiết không? |
| Khả thi | Điều kiện chưa đáp ứng có được phân biệt với không thể thực hiện không? |
| Kiểm chứng | Có thể quan sát kết quả và xử lý dữ liệu chưa biết mà không tự gán không? |
| Kết luận | Đã nêu mục đích, phiên bản, phạm vi, giới hạn và vấn đề còn mở chưa? |

Yêu cầu có chất lượng giúp người khác thực hiện công việc tiếp theo với ít suy đoán hơn. Khi phát hiện điều chưa biết, việc ghi đúng câu hỏi và giới hạn là một kết quả phân tích hữu ích; tự điền một câu trả lời không có căn cứ chỉ làm khoảng trống khó nhìn thấy hơn.

## Tài liệu tham khảo

- [IIBA — The Business Analysis Standard, Verify Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=47): cơ sở về kiểm tra chất lượng và khả năng sử dụng của đặc tả, mô hình yêu cầu.
- [IREB — CPRE Online Glossary](https://cpre.ireb.org/en/downloads-and-resources/glossary): tham chiếu thuật ngữ về verification, validation và tính không mơ hồ.

Các phương pháp, bảng và tình huống trong bài là hướng dẫn thực hành giả lập. Khi áp dụng, cần dùng nguồn nghiệp vụ, điều kiện và cơ chế quản trị đã được xác nhận của bối cảnh thực tế.
